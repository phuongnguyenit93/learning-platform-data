# Never Return Raw Secrets

## Learning Objectives

After this lesson, you will be able to:

1. Explain **encapsulation** (wrapping/hiding internal details) from a security perspective: a component needing to perform an action does not inherently need to know the **raw secret value** used to perform that action.
2. Identify raw secrets and places where they commonly leak inadvertently: JSON responses, DTOs, logs, exceptions, message queues, events, config files, build artifacts, telemetry, caches, and debug interfaces.
3. Design **purpose-bound secret-using APIs** such as `sign()`, `verify()`, `encrypt()`, and `sendNotification()` instead of returning `getSecret()` or handing out admin credentials to consumers.
4. Distinguish **Secret Manager, KMS, HSM, non-exportable private keys, key references, bearer credentials, and service invocation permissions**; avoid mistaking renaming a secret to a handle for adequate security.
5. Constrain identity, action, resource, tenant, environment, and time; prevent a service from being abused as a **signing oracle**, privilege proxy, or global decryption tool.
6. Test secret confidentiality and revocation when a consumer, worker, or dependency fails, while assessing situations that **require issuing a new secret**.
7. Document architectural decisions, checklists, and negative tests for secret boundaries prior to deployment.

## 1. Scenario: Valid Feature, Dangerous Return Data

A SaaS platform lets customers export approved documents. The **Export API** needs to sign a download URL so the client can access the file briefly. An engineer writes a helper:

```ts
// Anti-pattern: exposing the signing secret outside the key-owning module.
async function getSigningConfig() {
  return {
    keyId: "export-signing-key",
    privateKey: process.env.EXPORT_SIGNING_PRIVATE_KEY
  };
}

// A controller may accidentally JSON-serialize the whole configuration.
app.get("/internal/export/signing-config", async (_req, res) => {
  res.json(await getSigningConfig());
});
```

From a requirement to **sign a URL**, the design turned into **reading and distributing the private key**. Even if the endpoint carries the `/internal` prefix, any consumer allowed to call it or any log/cache storing the response can create a copy of the key.

Once a private key is leaked, an attacker can sign messages outside authorization workflows until verifiers stop accepting that key. Even after the application patches the endpoint, **stolen copies of the key remain in circulation**.

A better design lets the authoritative component **perform the signing action**, while consumers receive only the **signed result scoped to the authorized resource, lifetime, and permissions**.

> **Core question:** Does component B need to **know A's secret**, or does it only need **A to perform an authorized operation** using that secret?

This is a direct application of **encapsulation** combined with **least privilege, need-to-know, complete mediation, and compartmentalization**.

## 2. What Is a Raw Secret, and What Does "Never Return It" Precisely Mean?

A **raw secret** is secret material in a form that can directly use or reconstruct authority: private keys, API keys, refresh tokens, passwords, database credentials, MAC signing secrets, session secrets, or decryption keys. It differs from a reference name or the result of an authorized operation.

| Information Type | Example | Is It a Raw Secret? | Notes |
| --- | --- | --- | --- |
| Private signing key | Key for signing tokens | **Yes** | Never hand to API consumers that only need a signature |
| Provider API key | Credential for calling email service | **Yes** | Consumers typically only need to request sending an email |
| Database password | Credential to access database | **Yes** | Never share across frontend, workers, and analytics |
| Refresh token | Credential to obtain new access tokens | **Yes** | Never put in logs, events, or resource APIs |
| Bearer access token | Token usable within granted permissions | **Yes, as a credential** | Scope and lifetime may be narrow, yet still must be protected |
| HMAC signing secret | Secret used to create/verify MACs | **Yes** | Never expose to services that only verify via API |
| KMS key ID | Key identifier | **Usually not the key value** | May still be sensitive metadata; the ID alone does not grant access |
| Public verification key | Public key for verifying signatures | **No** | May be distributed per design; authenticity must be ensured |
| Secret reference | `secret://notification/provider` | **Not necessarily** | References can leak metadata; resolvers must enforce permissions |
| Signed URL | URL with signature and expiry | **A bearer capability** | Though not a private key, anyone holding the link holds its granted access |
| Hashed password | Output of proper password hashing | **Not the raw password** | Still sensitive authentication material; never disclose arbitrarily |
| `sign()` output | Digital signature over approved message | **Not the private key** | Output can still be a dangerous capability if arbitrary signing is allowed |

### 2.1. Not "Secrets Never Appear Anywhere"

Certain workflows **require** credential distribution at specific moments:

- A user generates a new **API token** and must receive the value once to store in their tooling.
- An Identity Provider issues an **access token** to an authorized client.
- A workload must use a **third-party credential** when the provider does not support delegation or brokered invocation.
- An application may need a **plaintext data key** to encrypt content locally in an envelope encryption design.

You cannot claim "no secret byte ever leaves a process" if business workflows require such distribution. A more accurate goal is:

**Never return raw secrets to consumers that do not need to hold or directly use them; for every exception, explicitly define the recipient, purpose, scope, transmission channel, lifetime, storage, and revocation.**

### 2.2. Encapsulation Does Not Mean Encryption or Hiding Fields in the UI

Hiding a "Show secret" button helps nothing if the API still returns `secretValue` in JSON. Renaming a field to `_privateKey` or marking it `private` in TypeScript also fails to prevent leaks via serialization, debugging, or code running in the same process.

Encryption at rest and in transit is a necessary layer, yet **any recipient with the key or decryption permission** can still view plaintext. Protecting via encryption does not replace deciding **who is permitted to receive plaintext**.

## 3. From Information Hiding to Security Boundaries

Encapsulation in general software design hides state and implementation behind a small interface. In secure design, this principle is especially vital when the hidden state is a **credential or high-privilege capability**.

### 3.1. Two Styles of API

| Interface | What Consumer Receives | Risk |
| --- | --- | --- |
| `getRawSigningKey()` | Copy of private key | Consumer can sign anything outside the contract |
| `signApprovedExport(jobId)` | Signature/link scoped to job | Permissions evaluated where the key resides |
| `getProviderApiKey()` | Credential to call provider | Caller can bypass system quotas and auditing |
| `sendApprovedNotification(jobId)` | Delivery status and request ID | Provider key remains inside controlled gateway |
| `getDbAdminPassword()` | Broad DB query access | Can bypass business rules and tenant boundaries |
| `getDocumentForAuthorizedJob(grant)` | Resource/tenant-scoped DTO | Data and purpose enforced by Data API |
| `getMasterEncryptionKey()` | Root key able to decrypt broad data | Spreads risk to consumer |
| `kms.encrypt(keyId, plaintext)` | Ciphertext per key policy | Key material stays in KMS/HSM, though plaintext exists in caller |

Do not turn `useSecret()` into a thin wrapper around `getSecret()`. If a service accepts `sign(arbitraryBytes)` without restrictions, callers can still forge dangerous signatures. **Using a key is itself a capability that requires authorization**.

### 3.2. Source-Code Boundaries vs. Execution Boundaries

A class with private fields exposing only `sign()` is a better API than a getter. Yet if untrusted code executes **in the same process** as the key and achieves arbitrary execution (RCE), it can abuse process capabilities, hook the environment, or read key locations accessible to that process.

To defend against a compromised consumer, use appropriate **out-of-process boundaries**:

- A service holding secrets with its own **workload identity**.
- HSM/KMS enforcing key-usage policies inside the key service.
- Network policies restricting allowed communication destinations.
- Consumers lacking credentials or IAM permissions to read raw secrets.
- APIs checking action, audience, tenant, resource, purpose, and TTL before using secrets.

**A narrow interface reduces design mistakes; an independent permission boundary limits impact when code execution is compromised.**

## 4. Diagram: Keeping Secrets Where Authority Lives

Suppose a platform needs to sign file export links and send notifications through a provider.

```mermaid
flowchart LR
    USER["User / Browser<br/>untrusted"]
    API["Document API<br/>authn + AuthZ"]
    EXPORT["Export Worker<br/>narrow job identity"]
    SIGN["Signing Service<br/>per-job policy"]
    KMS["KMS / HSM<br/>non-exportable signing key"]
    SEND["Notification Gateway<br/>checks recipient/purpose"]
    SEC["Secret Manager<br/>provider credential"]
    PROVIDER["Provider API<br/>different trust zone"]
    AUD[("Audit Store<br/>stores no raw secrets")]

    USER -->|"Request export"| API
    API -->|"Approved job"| EXPORT
    EXPORT -->|"Sign approved job"| SIGN
    SIGN -->|"Sign with key per policy"| KMS
    API -->|"Send approved notification"| SEND
    SEND -->|"Read credential by workload"| SEC
    SEND -->|"Call provider"| PROVIDER
    SIGN -. "Signing action event" .-> AUD
    SEND -. "Send event" .-> AUD
```

In this example:

1. The browser only requests a document export; it receives no signing key or provider key.
2. Document API verifies user, tenant, resource, and job-creation permissions.
3. Export Worker holds a narrow job grant and has no `kms:GetKeyMaterial` or provider secret access.
4. Signing Service uses its own identity, signing only **approved artifacts**, with quotas and auditing.
5. Notification Gateway is authorized to retrieve provider credentials but never exports them to callers.
6. KMS/HSM can hold **non-exportable private keys** if the technology and key type support it; never assume every KMS API guarantees non-extractability for every secret type.
7. Audit logs record actor, executor, job, key ID, action, and outcome—**never keys or tokens**.

**Critical condition:** If Signing Service lets workers pass an arbitrary `payload` and signs without validation, the architecture still creates a **signing oracle**. Restrict **what is signed and what the signature means**, rather than only hiding the private key.

## 5. Classifying Secrets and Choosing Purpose-Fit Interfaces

| Real Need | Do Not Grant by Default | Interface to Consider |
| --- | --- | --- |
| Verify a signed JWT | Private signing key | Verifier using issuer metadata/public key for right audience |
| Issue JWT for valid service | Raw key material to all services | Policy-checking token issuer scoped by audience/scope |
| Sign a single-file download URL | System-wide private signing key | `issueDownloadUrl(resource, grant, ttl)` |
| Send email via provider | Provider API key to every consumer | `sendNotification(authorizedJob)` |
| Encrypt a piece of data | Master encryption key | `encrypt(authorizedKeyRef, plaintext)` per KMS/policy |
| Decrypt data | Master encryption key | `decrypt(authorizedCiphertext)` only for exact workload/resource |
| Connect to database | Shared DB admin password | Minimal workload identity/role, scoped data service |
| Process payments | Payment-provider secret to browser | Backend payment orchestration with business logic and audit |
| Read job documents | DB credential reading all tenants | Data API `readForJob` enforcing tenant/resource/action |

**Ask first:** What **data, evidence, or outcome** does the consumer need to complete its task? Can we return the outcome instead of granting raw credentials?

### 5.1. A Secret Reference Is Not Access Permission

A key ID or reference such as `secret://prod/payments/provider-key` separates the name from the value. Yet if a consumer has permission to `read any secret by path`, it can pass another system's reference into the API and retrieve its secret.

At the resolver, check:

- **Caller identity** originating from a verified channel/trust domain.
- **Action** (`use/sign` vs. `read-secret`) without conflating them.
- **Resource/key ID** permitted for that workload and function.
- **Environment/tenant/purpose** match.
- **Validity, quota, key state, rotation/revocation**.
- **Audit** of secret usage.

Never let users or workers specify an arbitrary raw `secretPath` resolved under an admin role that can read every secret.

## 6. Preventing Secret Leaks via HTTP/API and Serialization

### 6.1. Entities Are Not DTOs

A configuration record might contain:

```ts
type ProviderConfigurationRow = {
  providerId: string;
  tenantId: string;
  displayName: string;
  endpoint: string;
  apiKeyCiphertext: string;
  secretReference: string;
  updatedAt: Date;
};
```

If a controller returns the raw ORM entity, the response can leak ciphertext, metadata, secret references, or sensitive columns added later. **Never merely delete a few dangerous fields and spread the rest.**

### 6.2. DTO Allowlisting

```ts
type ProviderConfigurationView = {
  providerId: string;
  displayName: string;
  configured: boolean;
  updatedAt: string;
};

function toProviderView(row: ProviderConfigurationRow):
  ProviderConfigurationView {
  return {
    providerId: row.providerId,
    displayName: row.displayName,
    configured: Boolean(row.secretReference),
    updatedAt: row.updatedAt.toISOString()
  };
}

// Controller returns response only after tenant/resource AuthZ.
const view = toProviderView(authorizedProviderRow);
res.json(view);
```

**Limitations:** DTOs do not replace AuthZ. The caller must still be authorized to view the tenant's provider configuration. Even `configured` can reveal the existence of an integration; deciding which fields to expose must fit the use case.

### 6.3. Commonly Missed Serialization Paths

- Returning `res.json(entity)`, `return {...config}`, or framework auto-serializers.
- GraphQL schemas/resolvers exposing full internal models.
- REST `GET /settings` returning configuration objects containing credentials.
- Exceptions or validation errors embedding `request.body` or config objects.
- Debug endpoints, health checks, actuators, or metrics labels printing environment/config.
- OpenAPI/SDK generators accidentally referencing internal types containing secret fields.
- Caches storing responses with raw secrets and serving them to other callers.
- Server-sent events, WebSockets, or gRPC streams transmitting over-populated objects.

**Review the contract from the recipient's side:** use integration tests making real HTTP calls and inspect serialized payloads, rather than relying solely on source-level types/interfaces.

## 7. TypeScript Pattern: Permitted Action Without Returning Signing Keys

This is **architectural pseudocode**, not a production token issuer or cryptographic implementation. Interfaces assume authoritative backing with real authentication/authorization and supported cryptographic libraries.

```ts
type VerifiedWorkload = {
  workloadId: string;
  environment: "production" | "staging";
};

type VerifiedExportGrant = {
  grantId: string;
  actorId: string;
  tenantId: string;
  documentId: string;
  action: "download-url:issue";
  expiresAtMs: number;
};

type DownloadUrlResult = {
  url: string;          // Bearer capability with TTL, must be protected!
  expiresAt: string;
};

class ExportLinkIssuer {
  constructor(
    private readonly policy: ExportPolicy,
    private readonly keyService: ProtectedKeyService,
    private readonly audit: SecurityAudit
  ) {}

  async issue(
    caller: VerifiedWorkload,
    grant: VerifiedExportGrant
  ): Promise<DownloadUrlResult> {
    if (caller.environment !== "production" ||
        caller.workloadId !== "export-worker-prod" ||
        grant.action !== "download-url:issue" ||
        !grant.tenantId || !grant.documentId ||
        Date.now() >= grant.expiresAtMs) {
      throw new ForbiddenError();
    }

    // Real policy must verify grant/issuer/audience/subject
    // and authoritative job state; never trust self-created objects.
    const approved = await this.policy.verifyActiveGrant(caller, grant);
    if (!approved) {
      throw new ForbiddenError();
    }

    // URL/object key must come from verified job data.
    const request = await this.policy.createScopedLinkRequest({
      grantId: grant.grantId,
      tenantId: grant.tenantId,
      documentId: grant.documentId,
      maxTtlSeconds: 120
    });

    // Key service signs only per approved policy and link format.
    const result = await this.keyService.issueApprovedDownloadLink(request);

    await this.audit.record({
      action: "download-url:issue",
      actorId: grant.actorId,
      executorId: caller.workloadId,
      grantId: grant.grantId,
      documentId: grant.documentId,
      outcome: "ISSUED"
      // Never log URL/token/private key.
    });
    return result;
  }
}
```

Strengths of this structure:

1. The caller receives only a URL **scoped to the exact resource and lifetime**, never the signing key.
2. Link issuance represents a **specific business operation** rather than `sign(anyBytes)`.
3. Key Service has its own identity, IAM policy, and key store.
4. The job grant is narrowly scoped; authority must be enforced outside the worker at an authoritative source.
5. Audit records capture **the action**, rather than becoming a credential archive.

### 7.1. What the Example Code Does Not Guarantee

- `VerifiedExportGrant` and `VerifiedWorkload` are merely types; they do not prove runtime inputs are trustworthy. Only layers that verify real tokens/certificates may instantiate them.
- A KMS/key service can sign exactly what a consumer asks while the request itself is fraudulent; the key holder must control **the format and purpose** of signatures.
- An issued signed URL is itself a new credential; never place it in logs, uncontrolled referrers, telemetry, or broadcast events.
- Once a client downloads a file, revoking the URL cannot revoke already-downloaded copies.
- The system needs appropriate timeouts, rate limits, replay/idempotency, revocation, and audit-outage handling.

### 7.2. Secure APIs Also Govern Where Outputs Are Used

Returning `url` to an authorized user may be valid, whereas posting that URL to a broadcast email or multi-tenant message queue is not. An output authorized for recipient A is not automatically authorized for distribution to B.

**Encapsulation protects the raw key; authorization and data handling protect the capabilities produced by using that key.**

## 8. KMS, HSM, and Secret Manager: Do Not Confuse Terms

| Component | Typically Provides | Caveat to Remember |
| --- | --- | --- |
| **Secret Manager** | Stores, distributes, versions, and rotates secrets for authorized workloads | A `GetSecretValue` API still returns the **raw secret** if the caller is permitted; access policy is the critical boundary |
| **KMS** | Manages keys and runs cryptographic operations per policy | Whether plaintext is returned depends on the operation; does not automatically ensure all secrets stay inside KMS |
| **HSM** | Protects keys and performs crypto within hardware/policy boundaries | Protection quality depends on design, configuration, key attributes, and operations |
| **Signing service** | Issues signatures only for approved business operations | Can become a signing oracle if it accepts arbitrary payloads |
| **Integration gateway** | Holds provider credentials, lets consumers invoke allowed operations | Can become a confused deputy if callers pick targets or content too freely |
| **Workload identity** | Proves service/pod/job identity during access | Does not grant access to all secrets; requires resource-specific policies |

### 8.1. Avoid False Assumptions About Envelope Encryption

Some envelope encryption designs require:

1. Using KMS to protect a **key-encryption key (KEK)**.
2. Generating a **data-encryption key (DEK)** for a dataset per policy.
3. Allowing the application to receive the plaintext DEK to encrypt data locally, while storing the KEK-wrapped DEK.
4. On decryption, letting authorized callers ask KMS to unwrap the DEK and decrypt data within the application.

In that model, **the plaintext DEK has left KMS**. This is not "automatically wrong," but you must acknowledge that application memory/processes hold the secret and assess privilege limits, lifetimes, logs, crash dumps, and revocation.

If the goal is that a private signing key **never leaves for consumers**, use key types and crypto APIs supporting **non-exportable signing** in KMS/HSM or dedicated environments, and verify actual provider behavior.

### 8.2. Non-Exportable Keys Can Still Be Abused

If a compromised workload holds `kms:Sign` on a system-wide key, an attacker can generate valid signatures via KMS **without extracting the private key**. Therefore:

- Do not grant `Sign` to every workload.
- Constrain keys, actions, purposes, contexts, and audiences using platform-supported policies.
- For signatures carrying business meaning, place a **signing service** to validate requests before calling KMS.
- Maintain rate limits, audits, anomaly detection, and key disablement/revocation.
- Never roll custom signing protocols or let clients choose arbitrary algorithms/token formats.

**You cannot replace business verification with an admin checkbox saying "non-exportable key."**

## 9. Secrets Entering a Process: Limiting Scope and Lifecycle

In many systems, a workload must receive a raw secret to call an API that lacks workload federation or delegation. The goal then is to **narrow where the secret is visible**, rather than pretending it never existed in memory.

### 9.1. Path to Inventory

```text
Secret created
  ↓
Secret Manager / KMS / Identity Provider
  ↓  (only authorized principals)
Authenticated workload
  ↓
Memory / consuming library
  ↓
Intended target request / permitted operation
  ↓
Rotation, revocation, cleanup of copies per policy
```

At each step, ask:

- **Who** can read or dump the raw bytes?
- Does the secret need to live across multiple requests/jobs?
- Could it be copied into child processes, environment variables, `argv`, temp files, core dumps, or telemetry?
- Could it leak across staging and production, or across multiple tenants?
- Can the secret be rotated without restarting every service and without losing safety?
- If the process suffers RCE, which secrets fall into the blast radius?

### 9.2. Environment Variables and Config Files

Putting secrets in environment variables or mounted files may be a platform deployment choice, yet it is not "impenetrable":

- Authorized processes can generally read the values they need to use.
- Child processes may inherit environment variables unless restricted.
- Process dumps, debuggers, or error reporters can capture environment/config depending on permissions and setup.
- Secrets can leak via config-dump commands, `env` tools, startup logs, or shell history.
- A container mounted with all secrets in a namespace holds broader read access than its task requires.

Provide secrets only to workloads that need them; consider platform-supported distribution/rotation mechanisms; restrict process/file permissions and debug access. Avoid placing secrets in **container build arguments, image layers, or client bundles**, where copies can outlive runtime.

### 9.3. Memory and "Wiping Secrets from RAM"

In managed-memory runtimes such as JavaScript, Java, or .NET, do not claim that `secret = ""` erases all copies from memory. Strings may have been copied, reside in the heap, snapshots, logs, or internal libraries; garbage collection is not a deterministic secret-destruction mechanism.

When crypto libraries support overwritable buffers, follow documented secure APIs; yet zeroizing a buffer only mitigates part of the risk and does not guarantee all copies vanish. Stronger measures are typically:

- **Avoid receiving raw keys** when non-exportable operations can be used.
- Restrict the **scope of processes** permitted to receive secrets.
- Never copy secrets into shared objects or across unnecessary callbacks.
- Shorten secret retention where feasible; avoid indefinite caching.
- Restrict dumps/diagnostics and operational procedures allowed to inspect memory.
- Revoke/rotate credentials on suspected exposure rather than treating variable cleanup as revocation.

## 10. Logs, Exceptions, and Telemetry: Unintended Exfiltration Channels

A codebase may expose no `GET /secret` API yet still leak secrets via error messages, distributed tracing, or debug features.

### 10.1. Common Anti-patterns

```ts
// UNSAFE: these examples must not run in production.
logger.info("Provider config", providerConfig);
logger.debug("HTTP request headers", request.headers);
logger.error("Provider rejected credential", {
  error,
  apiKey: providerConfig.apiKey
});

// Risk: exceptions can embed request/response bodies and headers.
throw new Error("Provider failed: " + JSON.stringify(providerResponse));
```

Even logging a whole `error` object can sometimes include URLs, headers, cookies, tokens, payloads, or serialized configs attached by third-party libraries. Do not rely solely on `apiKey` being absent from the logger call.

### 10.2. Allowlist Logging

```ts
type ProviderCallAudit = {
  providerId: string;
  operation: "send-email";
  jobId: string;
  result: "success" | "rejected" | "retryable-error";
  providerRequestId?: string;
};

function logProviderCall(event: ProviderCallAudit): void {
  logger.info("provider_call", {
    providerId: event.providerId,
    operation: event.operation,
    jobId: event.jobId,
    result: event.result,
    providerRequestId: event.providerRequestId
  });
}
```

**Validate log inputs**: `providerRequestId` may come from a third party; constrain length/format to prevent log injection or unexpected data. Even if the provider returns a trusted request ID per contract, never use that ID as proof of identity.

### 10.3. Leak Points Outside the Application Logger

| Location | Commonly Leaked Unintentionally | Controls |
| --- | --- | --- |
| Gateway/reverse proxy | Query strings with tokens, `Authorization` headers | Avoid bearer secrets in query strings where possible; configure log allowlists |
| APM / distributed tracing | Request/response bodies, URLs, sensitive headers | Disable capture of sensitive fields, apply sampling and access limits |
| Error reporting | Stack traces, environment, local variables | Redaction/allowlists and access policies |
| Metrics | Credentials or emails in high-cardinality labels | Allowlisted identifier labels only; never secrets |
| CI/CD logs | Tokens, env, configs, script output | Never echo secrets; minimize runner privileges and set log retention |
| Message broker/DLQ | Full payloads, serialized errors | Minimal schemas, retention, consumer ACLs, redaction |
| Client-side telemetry | Tokens from `localStorage` or config responses | Never send raw secrets to clients; audit telemetry SDKs |
| Debug/admin endpoints | Decrypted configs, environment variables | Disable or protect independently; never expose raw values |
| Database audits | Query literals containing secrets | Parameter binding and proper audit configuration |

**Redaction at the log collector is only a compensating layer.** Once a secret is shipped to a third-party telemetry platform, deleting the string on a dashboard does not prove all copies were purged. Prevent emission at the **log-creation source**.

### 10.4. Inspect Responses and Logs Together

An endpoint returning a clean DTO may still log the full ORM entity before mapping. A worker hiding a provider key from responses may still have a trace recorder capturing full outbound requests. During reviews, trace the **entire data flow**, not only the final user response object.

## 11. Browsers and Mobile: Places Never Meant to Hold Server Secrets

Browsers and mobile apps are environments substantially controlled by end users. Never embed database passwords, private signing keys, high-privilege provider API keys, or cloud root credentials in JavaScript bundles, mobile binaries, or source maps.

### 11.1. Build Environment Variables Do Not Make Frontend Secrets Safe

```ts
// UNSAFE if the value is bundled into the client bundle:
const providerAdminKey = clientBuildEnv.PROVIDER_ADMIN_KEY;
await fetch("https://provider.example.invalid/admin/send", {
  headers: { Authorization: "Bearer " + providerAdminKey }
});
```

Variable names containing `ENV`, `PRIVATE`, or `SECRET` do not prevent them from being bundled into code downloaded by the browser. If the frontend needs provider functionality, build a backend/proxy that checks AuthN/AuthZ and performs the specific operation.

### 11.2. Browsers Still Hold Their Own Credentials

Many applications issue session cookies or access tokens to browsers. This can be valid per authentication design, yet those tokens remain **credentials**:

- Session cookies should use `HttpOnly`, `Secure`, and appropriate `SameSite` attributes to reduce certain exposure and cross-site request paths.
- `HttpOnly` prevents JavaScript from reading the cookie, **not** from malicious JavaScript issuing requests within an active session; XSS defenses and AuthZ remain essential.
- `SameSite` helps reduce certain CSRF risks, **and should not be the sole CSRF defense** when the threat model requires additional protections.
- If using bearer tokens in client memory, assess XSS, exfiltration, refresh/rotation, and permission scope risks.
- Never store private server keys or credentials for other services on the client simply because the browser holds a session.

### 11.3. Public Keys and Public Configuration

Not every configuration value must be kept secret. Public signature-verification keys, public client IDs, or public endpoints may be sent to the frontend when required by design.

However, **a public client ID is not a client secret**. OAuth/OIDC systems must distinguish public clients from confidential clients based on actual secret-holding capability; never let a browser pretend to be a confidential backend by embedding a `client_secret` in the bundle.

## 12. Queues, Events, and Workers: Never Ship Credentials Inside Messages

Workers sometimes need to call providers or object stores. An anti-pattern is having the API embed credentials in the message:

```json
{
  "jobId": "job-271",
  "tenantId": "tenant-A",
  "documentId": "doc-901",
  "providerApiKey": "DO_NOT_SEND_RAW_SECRET_IN_EVENT",
  "databasePassword": "DO_NOT_SEND_RAW_SECRET_IN_EVENT"
}
```

Even if the queue is encrypted at rest and in transit, authorized subscribers, broker admins, DLQs, retry processors, and debug logs can receive copies. Messages can also be replayed long after the original need ended.

### 12.1. Minimal Message Design

```json
{
  "eventType": "document.export.requested.v1",
  "eventId": "evt-320",
  "jobId": "job-271"
}
```

The worker uses its workload identity to request the approved scope from the **Job Service**. Data API/Storage verifies grants by job/tenant/document/action/TTL. The worker invokes only required **capability services**, without receiving administrative keys.

### 12.2. Hiding Secrets Does Not Mean Skipping Authorization

| Layer | Required Checks | Pitfalls to Avoid |
| --- | --- | --- |
| Producer | Authorized to create job and publish event? | Every service publishing with shared admin credentials |
| Broker | Proper topic ACLs for producers/consumers? | Topics carrying excess data and allowing free replay |
| Job Service | Does job exist, match tenant/actor, remain valid? | Trusting `role`/`tenantId` from queue JSON |
| Worker | Proper identity, lease/job, and action? | Reusing job A's grant for job B |
| Data API | Resource, tenant, TTL, and action bound? | Trusting internal worker and returning every record |
| Secret/Key Service | Caller authorized to **use** exact key for exact purpose? | Returning raw keys or signing arbitrary payloads |
| Storage | Authorized to read/write exact object for job? | Granting bucket admin permissions to worker |
| Audit | Logs decision and outcome without secrets? | Logging full messages/tokens |

### 12.3. When Webhooks Need Verification Secrets

A receiver may need to verify a provider's HMAC signature. Do not distribute the webhook secret to every worker or place it in queue payloads. An ingress service verifies the **raw request body** per provider protocol (plus timestamp/replay checks where needed), then forwards the verified event as **minimal metadata**.

Downstream consumers still validate jobs and business permissions. A message whose origin was verified by ingress does not by itself prove a user may read a document or pay an invoice.

### 12.4. Shared Provider Credentials

If a provider supports only one API key for the entire organization, an **Integration Gateway** can hold that key. Internal services use their own identities to call `sendApprovedMessage(jobId)` under quotas and policies. The provider may still see only the shared API key; internal audits must link actor/workload/job to the provider request ID, without claiming the provider itself attributes individual actors.

If the raw provider key was previously known to consumers or attackers, adding a gateway does not invalidate leaked copies. **Rotate/revoke at the provider** when migrating the architecture.

## 13. When Issuing New Credentials Is Mandatory: Controlled Exceptions

The topic "never return raw secrets" **must not become a blanket ban on issuing tokens**. What must be controlled is **the authorized recipient** and **the privilege level of the new token**.

### 13.1. Example: Generating an API Key for an Account Owner

A typical flow includes:

1. The actor is signed in, strongly authenticated commensurate with risk, and authorized to **create keys** for the target tenant/account.
2. The server generates a high-entropy secret using a trusted cryptographic random generator; never use timestamps, predictable IDs, or `Math.random()` for security tokens.
3. The key has a management ID/prefix, **scope, resource, owner, expiration date, and status**.
4. The server stores a **verifier** rather than necessarily storing the plaintext key, when the protocol allows (e.g., cryptographic hash of a high-entropy API key).
5. Return the raw key **once** in the response over a protected channel to the exact authorized actor. Do not let history pages call a "re-read" endpoint for raw keys.
6. Never write the raw key to application logs, telemetry, analytics, emails, or events.
7. Provide rotation/revocation, displaying only safe metadata such as prefix, creation date, scope, and last-used time per policy.

**Note on hashing:** high-entropy API keys may use an appropriate verifier hash so plaintext need not be stored for comparison; human-chosen passwords typically require **salted, appropriately costed password hashing**, never a simple fast hash. If the API needs a key to call another provider, storing only a hash is **not enough to reconstruct the key**; use a vault/secret manager with properly scoped read permissions or proxy/federation options.

### 13.2. A "Show-Once" Response Is Still an Exported Secret

```json
{
  "keyId": "ak-741",
  "scope": ["documents:read"],
  "expiresAt": "2027-01-01T00:00:00Z",
  "secretValue": "ONLY_RETURN_ON_CREATION_TO_AUTHORIZED_OWNER"
}
```

This payload only illustrates the interface. `secretValue` is **not a real key** and should never be copied into production code. Implementations must control browser caching, response logs, key-creation authorization, masking, CSRF if cookies are used, anti-automation, and advise users to store it safely.

If a user loses a newly issued secret, **create/rotate a new key** instead of trying to read the old raw value from the system. If the system chose to store a plaintext key to call downstream services, showing it once in the UI **does not mean the backend cannot read the key**; describe actual properties honestly.

### 13.3. Password Reset Must Not Return the Old Password

A system storing password verifiers properly does not know the plaintext old password to authenticate or recover. Password reset should be a **flow to set a new password** after subject verification, never emailing back the old password.

Never put passwords, reset tokens, or session tokens in logs/debug output. A reset link/token is itself a bearer capability; enforce lifetime and single-use limits per design.

### 13.4. Bootstrap and Break-Glass

Certain initial events require handing over administrative credentials or recovery secrets. That must be an **independently protected exception procedure**, not a permanent `GET /admin/raw-secret` API:

- Identify authorized recipients and approvers where required.
- Use a suitable delivery channel and minimize unnecessary copies.
- Define lifetime, storage location, access controls, and rotation/revocation mechanisms.
- Audit **who received it, when, and for what purpose**, without logging the secret value.
- Handle cases where credential holders leave the organization or lose a device.

## 14. Kubernetes, Cloud IAM, and Per-Workload Secret Provisioning Rules

Putting a secret into Kubernetes or a cloud vault does not automatically ensure workloads see only what they need.

### 14.1. Kubernetes Secrets Are Not a Complete Encryption Boundary

In Kubernetes, Secret manifests typically store `data` values **base64-encoded**, which does not automatically encrypt them securely just by using base64. Platforms provide encryption-at-rest mechanisms depending on configuration and cloud provider, yet applications granted mount/read permissions can still receive plaintext.

Things to evaluate:

- Does RBAC allow workloads/listeners to view `Secret` objects or patch Pods to mount secrets?
- Do service accounts and Pod identities hold permissions beyond their tasks?
- Is encryption at rest / KMS integration enabled and verified appropriately?
- Are secrets mounted as environment variables or files, and which processes can read them?
- Are secrets copied into `kubectl describe`, controller/CI logs, or backups?
- Who is authorized to swap images, inject sidecars, or debug processes holding secrets?
- Is there a rotation/rollout mechanism that keeps raw secrets out of Git?

### 14.2. Workload Configuration Without a Kubernetes API Token

```yaml
# Illustrates a worker calling Signing Service, WITHOUT mounting the raw signing key.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: export-worker
  namespace: documents
spec:
  replicas: 2
  selector:
    matchLabels:
      app: export-worker
  template:
    metadata:
      labels:
        app: export-worker
    spec:
      serviceAccountName: export-worker
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: worker
          image: example.invalid/export-worker:reviewed
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
          env:
            - name: SIGNING_SERVICE_URL
              value: "https://signing-service.documents.svc"
```

**This is an illustration, not a complete production manifest.** The Signing Service address is not a secret. This configuration does not yet show workload identity for Signing Service communication, TLS, `NetworkPolicy`, job quotas, or temporary output handling. `automountServiceAccountToken: false` only disables mounting the default Kubernetes API token; other workload identity mechanisms that provision tokens separately must be designed and verified accordingly.

### 14.3. Switching from `secretKeyRef` to a Vault Is Not Enough

If a worker lacks `secretKeyRef` yet holds permission to fetch any secret from the vault, it still has a path to read the raw signing key. Inspect the **effective IAM policy** of the identity and `get/read` permissions, not just the Pod spec.

Similarly, if Signing Service runs in the same pod as an untrusted worker and two containers share volumes, process namespaces, or credentials, the protective boundary may be weaker than intended. Define execution boundaries based on the threat model.

## 15. Tenant, Environment, and Key Purpose

Secrets in a multi-tenant system should be partitioned along meaningful risk dimensions:

| Dimension | Scoping Example | Risk of Overbroad Sharing |
| --- | --- | --- |
| **Environment** | Production signing key separate from staging | Compromising staging can forge production outputs |
| **Function** | Link-signing key separate from session/token signing key | One leaked key forges multiple capability types |
| **Service** | Provider credential inside Notification Gateway only | Compromised worker can send arbitrary provider requests |
| **Tenant / customer** | Per-tenant key context/grants or storage policies where fit | One leaked credential impacts multiple customers |
| **Action** | `kms:Sign` separate from `kms:Decrypt` and `getSecretValue` | Caller holds unnecessary permissions |
| **Resource** | Sign exact object/job, not arbitrary download paths | Creating links for out-of-scope documents |
| **Time** | Short-lived grants / controlled key rotation | Credentials stay valid long after need ends |
| **Admin privilege** | Runtime cannot alter key policy/IAM | RCE grants itself raw key read access |

Separating keys per tenant is not always mandatory or optimal; cost, KMS limits, latency, rotation, and operations must be weighed. Yet if multiple tenants share a key, verify that **resource authorization and cryptographic context** are truly enforced rather than treating a shared key as permission to read everything.

### 15.1. Distinguishing Key IDs from Ownership

A caller knowing `keyId` does not mean it may use the key. The resource server/KMS must enforce IAM/resource policies. Conversely, if a caller holds `Sign` permission on any key, **hiding the key ID** is not a trustworthy authorization mechanism.

### 15.2. Key Rotation Alone Does Not Fix Already-Leaked Data

Rotating a signing key stops old tokens/links from verifying **only once verifiers stop trusting the old key** per policy. If the old key remains trusted indefinitely for verification, previously signed credentials remain valid until their TTL expires or longer depending on format.

Rotating an encryption key does not necessarily re-encrypt all existing data immediately. Distinguish **key versioning, unwrap/decrypt permissions, rewrapping, and data that was already output in plaintext**. Revoking a key can also render legitimate data undecryptable unless an approved recovery plan exists.

## 16. Threat Model: Secret Not Leaked Yet Capability Still Abused

Suppose Notification Gateway holds the provider API key and Document Signing Service holds the private key; consumers can only call functional APIs. When a consumer suffers RCE, still assess:

| Scenario | What Attacker Attempts | Required Blocking Boundary |
| --- | --- | --- |
| Compromised worker | Calls `sign()` for another tenant's file | Signing Service verifies job, actor, tenant, resource, and TTL |
| Compromised token service | Issues `admin` token with arbitrary claims | Fixed issuer policy, narrow grant permissions, separate audit and control plane |
| Compromised notification service | Sends millions of emails or sensitive data externally | Recipient/payload validation, per-tenant quotas, egress, and audit |
| Modified `SecretRef` | Passes `secret://prod/admin` instead of provider secret | Secret resolver IAM/purpose policy; disallow arbitrary paths |
| Forged queue message | Includes someone else's job ID/tenant ID | Producer ACLs; independent verification by Job Service and Data API |
| Controller returns raw entity | Secrets/ciphertexts JSON-serialized | DTO allowlist, schema, and tests |
| Faulty logger | Prints full environment or headers | Logging allowlist, redaction, and restricted audit access |
| Compromised CI | Embeds keys in artifacts, alters permissions to read vault | Build/deploy/IAM separation, artifact reviews, and policy gates |
| Compromised KMS principal | Calls `Decrypt` or `Sign` outside task | Key policy, IAM conditions, audit, scope, and anomaly detection |
| Compromised Integration Gateway | Uses provider key directly | Runtime/network boundaries, provider quotas, revocation capability |
| Compromised control plane | Attaches signing key to new workload | Separation of duties, approvals, independent audit, drift monitoring |
| Accessed backups/debug | Reads secret copies or process dumps | Access policies, retention, encryption, and monitoring |

### 16.1. Conclusion from Assuming a Component Is Compromised

Encapsulation **does not eliminate a component's legitimate capabilities**. A properly designed Signing Service can still sign valid jobs; Notification Gateway can still send permitted notifications. The objective when a consumer is compromised is that:

1. It **cannot extract the raw key** to use elsewhere.
2. It **cannot request out-of-scope operations**, or those attempts are denied at an independent enforcement point.
3. It faces **quotas and lifetimes** to limit impact.
4. Audits can attribute job/actor/workload/action without storing raw secrets.
5. The organization can **revoke grants/credentials**, isolate workloads, and investigate as needed.

If a KMS signer signs arbitrary bytes without content-level authorization, a non-exportable key solves only **key exfiltration** and not **misuse of signing authority**. This is a critical distinction during secure design reviews.

## 17. Fail-Secure Error Handling and Privilege Changes

A system with a small interface yet returning raw configs or granting admin credentials "temporarily to stay up" when errors happen still fails the security goal.

| Failure | Safe Behavior | Dangerous Anti-pattern |
| --- | --- | --- |
| Secret Manager temporarily unavailable | Reject tasks needing fresh secrets, or use valid cached versions per approved policy | Hardcode master key as fallback |
| KMS `Sign` returns permission error | Log minimal error category, deny or perform bounded retry | Call `GetSecretValue` to sign in consumer |
| Caller lacks AuthN/AuthZ | Issue no signature or provider request | Allow because endpoint is `/internal` |
| Grant expired or revoked | Deny new operations; handle job per policy | Reuse an old job's grant |
| Signing Service overloaded | Rate limit, bounded retries, backpressure | Disable policy checks to increase throughput |
| Provider API auth error | Isolate, rotate/revoke on signs of leak; never print secret | Log full `Authorization` header |
| DTO serialization error | Return safe error and proper audit | Return raw ORM object to "debug" |
| Policy/audit service timeout | Do not grant sensitive access when required checks are unverified | `catch { return true; }` |
| Rotation failure | Controlled roll-forward/rollback to a still-safe key state | Restore a credential confirmed compromised |
| Export job cancelled | Stop issuing new links and apply expiry/revocation | Signed URL lives indefinitely |

**Fail securely does not mean every request must always fail.** Public features needing no secrets can continue; previously authorized operations with still-valid grants may follow explicit policies. What is never allowed is creating **new, broader permissions** solely because a security dependency failed.

### 17.1. Are Cached Secrets Appropriate?

In-memory caching can improve availability, yet increases where secrets reside. When used:

- Restrict **processes and identities** permitted to read the cache.
- Never place secrets in caches shared across multiple modules/tenants.
- Define TTL, reload behavior, and revocation/rotation policies.
- Verify that once an old credential is revoked, clients actually stop using it.
- Never use caching as an excuse for indefinite privilege retention.

For non-exportable private keys, prefer **operation-performing APIs** over copying keys into application caches. For provider secrets required at runtime, balance cache risk vs. performance and document actual boundaries.

### 17.2. Audit Both Requests and Outcomes

A `sign.requested` event proves only that a request arrived, not that a signature was issued. A `policy.allowed` event does not prove execution succeeded. Audits should distinguish:

- Verified caller and actor.
- Operation, non-overly-sensitive key/resource identifier, job/tenant, policy version.
- `ALLOW`/`DENY` decision.
- `ISSUED`/`FAILED`/`REVOKED` outcome and timestamp.
- Policy-generated or controlled correlation ID.

Do not log **sensitive raw signature payloads** containing private data, bearer tokens/links, or private keys. Audit stores must sit outside the edit/delete permissions of monitored consumers.

## 18. Migration: Removing Raw-Secret Getters in Legacy Systems

A long-lived application may already have methods like `getDbPassword()`, `getSigningKey()`, and `getEmailProviderKey()`. Do not simply rename them to `getCredentialHandle()` while preserving the same raw data and usage power.

### 18.1. Step-by-Step Roadmap

**Step 1 — Inventory:** Identify where each secret is created, which consumers receive it, transport paths, logs, caches, backups, versions, permissions, and revocation mechanisms. Account for **already-issued copies**, not just vault entries.

**Step 2 — Classify by purpose:** For each consumer, ask whether it genuinely needs raw bytes. Separate needs into `sign`, `verify`, `send`, `decrypt-for-purpose`, `read-for-job`, and mandatory credential-issuance exceptions.

**Step 3 — Build capability services:** Provide narrow APIs with AuthN/AuthZ, resource/action/tenant scoping, quotas, timeouts, audits, and failure policies. Provide no `getRawKey` fallback.

**Step 4 — Separate identities and permissions:** Remove `read secret` from migrated consumers; grant dedicated narrow identities to signing/integration gateways. Verify effective IAM permissions, not just code imports.

**Step 5 — Migrate consumers:** Prioritize high-exposure consumers such as parsers, workers, and client integrations; back new contracts with positive and negative tests.

**Step 6 — Audit side channels:** HTTP responses, serializers, logs, tracing, DLQs, CI artifacts, crash dumps, and backups. Perform policy-appropriate scans/checks without relying solely on regexes.

**Step 7 — Rotate/revoke old raw secrets:** Once valid consumers have migrated, invalidate old credentials at **the credential-accepting points**. If a key is suspected compromised, prioritize incident response over migration schedules.

**Step 8 — Remove old paths:** Delete legacy getters, debug routes/endpoints, and excess secret-read permissions. CI/admission gates and API contract tests must block regressions.

**Step 9 — Monitor drift:** Inspect runtime identities, vault/KMS policies, secret mounts, dependency graphs, and actual requests. Assign owners to any remaining exceptions.

### 18.2. Note on Parallel Transition Paths

While both the old raw-key API and the new Signing Service coexist temporarily, **the risk is not yet eliminated**. Restrict legacy callers, set retirement deadlines, audit usage, and phase out permissions in stages.

Never leave a raw-key endpoint active indefinitely just because one legacy consumer has not been updated. Meanwhile, narrow access/origins and track formally approved risk exceptions.

### 18.3. Rollbacks Must Preserve Security Invariants

If Signing Service fails after deployment, rolling back to an app version that reads the master key directly may restore functionality yet break the newly built boundary. Prepare:

- Pre-rollout compatibility testing.
- Key/version rotation with controlled overlap periods.
- Ability to scale/restart Signing Service and restore key stores.
- Rules denying sensitive operations when the system cannot verify authorization.

A rollback must never reuse a key confirmed compromised or reopen `secrets:readAll` to all workloads.

## 19. Negative Testing: Proving Raw Secrets Cannot Be Obtained

A test verifying only that `getSigningKey()` was not called on the happy path is **insufficient**. You must verify both response contracts and **effective permissions** of consumer identities.

| Test Path | Scenario | Expected Result |
| --- | --- | --- |
| **HTTP serialization** | Call provider config endpoint as read-only viewer | No `apiKey`, `privateKey`, `secretValue`, sensitive ciphertext, or raw vault response |
| **Mass assignment** | Client attempts setting `signingKey`/`providerSecret` in update body | Field rejected or handled per policy; never saved/leaked |
| **GraphQL/SDK** | Query fields exposed by schema | No resolver/field returns raw credentials |
| **Logging** | Trigger provider AuthN, schema, KMS, and HTTP timeout errors | No `Authorization` headers or raw tokens logged |
| **Tracing/APM** | Run export flow with bearer signed URL | Traces contain no private keys or signed URLs |
| **Queue/DLQ** | Fail job and inspect payload/event/DLQ with test privileges | Contains no raw provider API key, DB password, or token |
| **Worker IAM** | Use real Export Worker identity to request signing key from vault | Denied by Secret Manager/IAM |
| **KMS permission** | Worker directly invokes operation outside its task | Denied by key/resource policy |
| **Signing oracle** | Use job A grant to request link signature for document B | Rejected by Signing Service |
| **Wrong audience** | Use Document API token to call Signing Service | Denied |
| **Wrong tenant** | Tenant A caller requests link for tenant B | Denied without disclosing resource |
| **Expired grant** | Use expired or revoked grant | No new signature or link issued |
| **Arbitrary payload** | Caller sends out-of-contract message/signing algorithm | Denied; no arbitrary signature generated |
| **Provider proxy** | Consumer picks arbitrary URL/HTTP method/credential name | Gateway refuses to act as unrestricted proxy |
| **Production separation** | Staging workload calls production signing key | Denied by IAM/service policy |
| **Kubernetes mount** | Worker manifest attempts mounting admin secret against policy | Denied by admission/IAM |
| **CI boundary** | Build job attempts reading raw production secrets or editing key policies | Denied |
| **Audit tampering** | Consumer attempts modifying/deleting Signing Service audit logs | Denied |
| **Cache** | Differently privileged user requests cached config response | Returns no out-of-scope data or secrets |
| **Rotation** | Attempt using old credential after revocation at provider | Old credential rejected at point of use |
| **Failure mode** | KMS/policy/vault unavailable | Does not fail-open or fall back to raw admin keys |
| **Schema evolution** | Add secret field to entity/database model | DTO/events do not automatically expose new field |

### 19.1. Positive Testing

Do not let security controls block legitimate business operations. Verify:

1. Export Worker with a valid grant produces a signed URL for the exact document and TTL **without permission to read the private key**.
2. Notification Service sends emails via the gateway **without knowing the provider API key**.
3. Users authorized to view config receive `configured=true` and permitted metadata, without raw secrets.
4. Newly created API keys are returned **once** to the verified account owner; admin pages afterward show only metadata and revocation controls.
5. After rotation, consumers use new credentials or service operations per policy without restoring broad old permissions.

### 19.2. Test with Real Permissions, Not Just Mocks

A mocked `vault.getSecret()` returning `Forbidden` does not prove production cloud policies block the worker. In authorized integration/security tests:

- Use **real workload identities** or test equivalents bound to the same policies.
- Call resource APIs, KMS/vault, brokers, and storage with configured valid and invalid permissions.
- Verify both **source-code contracts** and **deployed permissions**.
- Correlate request/job/actor in audit logs without printing raw tokens.
- Test API boundaries from real caller entry points, not just unit tests on a helper.

### 19.3. Mutation Testing: Forcing the Test Suite to Catch Leaks

In an authorized test environment, perform controlled trials:

1. Add `privateKey` to a source entity structure: HTTP/schema tests must fail if the field leaks.
2. Temporarily grant `read-secret` to a worker: IAM policy tests or drift detection must flag it.
3. Have Signing Service skip the `documentId` check: negative tests must fail.
4. Enable tracing of request/response headers: telemetry inspection must detect sensitive values.
5. Put a raw provider key into a message: queue/schema tests must reject it.

The purpose is confirming that tests catch **security invariants**, never running experiments against unauthorized systems.

## 20. Hands-On Exercise: Refactoring a System That Leaks Signing Keys

### 20.1. Current Architecture

```text
Browser → Document API → Export Queue → PDF Worker → Object Storage
               |                |                |
               v                v                v
         Secret Manager    Shared Logging     Cloud KMS

Document API:
  - /internal/config returns full ProviderConfigurationRow
  - /export/signing-key returns raw privateKey
  - JWT signing key is also stored in a shared utilities package

Export Worker:
  - Has permission to read all secrets in the production namespace
  - Shares database admin credentials with Document API
  - Message queue carries raw providerApiKey and signedUrl
  - Allowed to call KMS Sign with arbitrary bytes

Observability:
  - Logger prints request.headers, config, and provider response on error
  - DLQ stores full events and stack traces

Frontend:
  - High-privilege provider API key embedded in build-time environment

CI:
  - Build token can read production secrets and modify IAM key policies
```

### 20.2. Tasks

1. Identify at least **eight paths** where raw secrets can be read, propagated, or used beyond authority.
2. Map **data flows and trust boundaries** for link issuance and notifications; identify secret owners and which consumers only need capabilities.
3. Design the public API for **Signing Service**: action, resource, job, tenant, TTL, caller identity, and audit. Why is `sign(arbitraryBytes)` insufficient?
4. Design **Notification Gateway** holding provider credentials, defining authorized callers, minimal payloads, and quotas.
5. Create a `ProviderConfigurationView` DTO without secrets/ciphertexts and write a schema-evolution test.
6. Update workload, KMS/Secret Manager, CI, and Kubernetes permissions so the worker has no path to read the private signing key.
7. Establish a **rotation/revocation** procedure for keys potentially exposed in logs, queues, and build artifacts.
8. Describe the **valid exception** when a user creates a new API key: who receives it, when, how the verifier is stored, why there is no re-read endpoint, and how revocation works.
9. Write at least **eight negative tests**, three positive tests, and one worker-RCE tabletop/drill.
10. Write an ADR documenting choices, trade-offs, effectiveness metrics, and residual risks.

### 20.3. Solution Hints

**Leak paths:** API returning raw signing key; config DTO returning credentials/ciphertexts; shared package holding key; worker with broad vault permissions; queue/DLQ storing raw keys; APM/logger capturing configs/headers; frontend bundle containing provider admin key; CI reading production secrets; KMS `Sign` on arbitrary bytes enabling misuse even without key export.

**Replacement architecture:** Browser calls only Document API. API checks actor/tenant/resource permissions and creates a job. Export Worker holds only its workload identity and per-job grant; Signing Service issues document-scoped links using keys protected in KMS/HSM. Notification Gateway validates jobs and calls providers; only the gateway can access provider keys when federation is unavailable.

**Testing:** Worker cannot call `GetSecretValue` for the signing key and cannot sign documents outside its grant; config endpoint omits secrets; logs/DLQ contain no tokens; CI cannot pull vault keys; staging cannot use production keys; expired jobs are denied; valid users can still export files, send emails, and create a new key once.

**Residual risks:** A worker holding a valid grant can still request operations within that grant; if compromised, it can abuse that scope within the TTL. Signing Service and Integration Gateway concentrate capability and need strict policies, quotas, runtime isolation, independent audits, and key-disablement controls. Raw provider keys may still exist inside the gateway; document this limit honestly rather than claiming "secrets never enter memory."

## 21. Sample Architecture Decision Record (ADR)

```text
ADR-084: Encapsulate signing keys and provider credentials

Context:
- Export/Notification needs secrets to sign URLs and call providers.
- Several APIs, workers, and events can currently receive raw secrets.
- If a consumer is compromised, secrets can be copied outside the boundary
  and abused uncontrollably even after patching the application.

Decision:
- Provide no endpoint returning private signing keys, DB admin credentials,
  or provider secrets to consumers that only need a business operation.
- Signing Service exposes issueApprovedDownloadLink bound to verified job/tenant/
  document/action/TTL and workload identity.
- Keys are held and used via KMS/HSM with proper policies; do not grant
  GetSecret/ExportKey to workers unless genuinely required.
- Notification Gateway owns provider keys when the provider lacks delegation,
  accepting only approved jobs/payloads.
- All API responses use DTO allowlists; never auto-serialize raw ORM entities.
- Never place raw secrets/tokens in queues, DLQs, logs, traces, metrics,
  exception responses, frontend bundles, or CI artifacts.
- Secrets/keys/references are authorized by workload, environment, purpose,
  resource, and time; runtime cannot alter key policies or IAM.
- For newly issued user API tokens, show the value once through an authorized
  channel, store verifiers where protocol permits, support rotation/revocation,
  and audit without raw values.
- Enforce policy at point of use, monitor drift, and test from real identities;
  never fail-open on vault/KMS/policy errors.

Alternatives not chosen:
- Continuing to let workers call getRawSigningKey or return config entities.
- Hiding fields only in UI or relying on TypeScript private modifiers.
- Allowing all services to call KMS Sign arbitrarily because keys are non-exportable.

Trade-offs:
- Additional API service, IAM, quotas, audits, latency, and operational overhead.
- Must handle outages, key rotation, grant limits, and retries appropriately.
- Gateway holding provider secrets creates a high-value risk point needing isolation.

Acceptance tests:
- HTTP/GraphQL/queue/DLQ/log/trace contain no raw secrets outside the
  contracted one-time credential-issuance exception to authorized owners.
- Worker/CI using real identities cannot read private signing keys.
- Signing Service rejects wrong tenant, job, resource, action, TTL, audience,
  and arbitrary signing payloads.
- Provider Gateway enforces recipients, quotas, scopes, and audits.
- Rotation/revocation blocks old credentials at acceptance points.
- Legitimate exports/notifications still succeed with narrow permissions.

Residual risks:
- Compromised consumer with an active grant can invoke tasks within that scope.
- Keys/credentials required inside gateways still reside in process memory.
- Signing Service/KMS/IdP/control plane are sensitive dependencies needing
  independent protection, monitoring, and incident response procedures.
```

## 22. Pre-Deployment Review Checklist

- [ ] Classified secrets, tokens, public keys, key IDs/references, ciphertexts, and issued bearer capabilities.
- [ ] For each consumer, documented why it needs to **use** a secret vs. genuinely needing **raw bytes**.
- [ ] No unnecessary `getRawSigningKey`, `getDbPassword`, or `getProviderSecret` endpoints exist.
- [ ] Functional APIs bind action/purpose/resource/tenant/TTL; Signing Service is never an arbitrary signing oracle.
- [ ] KMS/HSM/Secret Manager selected per real capabilities without assuming every key is always non-exportable.
- [ ] Workload identities and IAM separate `Sign`, `Decrypt`, `GetSecretValue`, policy administration, and other permissions.
- [ ] Key IDs/secret references are never treated as proof of authorization.
- [ ] Frontend/mobile apps contain no server signing keys, provider admin keys, DB passwords, or cloud root credentials.
- [ ] API/GraphQL/gRPC layers use DTO/schema allowlists; never serialize raw entities/configs/exceptions.
- [ ] Secrets or privilege fields cannot be mass-assigned from untrusted input.
- [ ] Queues/events/DLQs contain no unnecessary raw provider keys, passwords, private keys, or bearer tokens.
- [ ] Logs/metrics/traces/error reporting never record raw secrets, session cookies, `Authorization` headers, or sensitive signed URLs.
- [ ] Secrets in env/file mounts are scoped to exact processes, workloads, volumes, and lifetimes.
- [ ] Vault credentials or signing keys are never mounted into parsers/workers that only call capability APIs.
- [ ] Appropriate safeguards exist for dumps, child processes, debugging, and copies in memory/backups.
- [ ] Newly issued API tokens go only to authorized actors, display once per design, and support revocation/rotation.
- [ ] Password resets never return old passwords; password verifiers use appropriate hashing mechanisms.
- [ ] Keys/secrets are partitioned by environment, tenant, service, and purpose per threat model.
- [ ] Signing/Provider Gateways verify caller, grant, destination, and quotas without self-expanding privilege.
- [ ] Workloads cannot alter IAM, key policies, trust relationships, or admission controls protecting them.
- [ ] When mandatory KMS/vault/policy/audit fails, never fall back to raw master keys or fail-open.
- [ ] Plans exist for rotation, enforcement-point revocation, and handling copies previously leaked in CI/logs/queues.
- [ ] Actually tested API responses, logs, tracing, DLQs, and outbound channels.
- [ ] Negative-tested using real workload identities against KMS/vault/data APIs and wrong resources/tenants/jobs.
- [ ] Positive-path tests verify URL signing, notifications, one-time API key issuance, and valid rotation.
- [ ] Conducted a compromised-worker drill proving blast radius is constrained.
- [ ] Recorded exceptions, owners, trade-offs, residual risks, and legacy endpoint retirement deadlines in an ADR.

## 23. Self-Assessment Questions

1. Why is `getRawSigningKey()` more dangerous than an `issueApprovedDownloadLink(jobId)` API?
2. How far does in-process encapsulation protect when a dependency suffers RCE?
3. Why does marking a `privateKey` field `private` in TypeScript fail to create a strong security boundary?
4. Does Secret Manager prevent a caller granted `GetSecretValue` from seeing the raw secret?
5. Which risk does a KMS non-exportable key solve, and why must arbitrary `Sign` still be blocked?
6. When envelope encryption uses plaintext DEKs in the application, how must secret boundaries be managed?
7. How does a key ID differ from a raw key? Can a key ID be used to grant access?
8. Is a signed URL a private signing key? Why must it still be protected?
9. Why is returning an allowlist DTO better than deleting a few fields from an ORM entity and returning the rest?
10. Why is hiding a raw secret in the UI insufficient if GraphQL or REST still returns that field?
11. Which log/trace/DLQ paths can distribute tokens even when an endpoint returns a safe response?
12. When may a browser receive a bearer token, and why must it never receive a provider admin key?
13. Under what conditions may a newly created API key be shown once? Should an endpoint exist to re-read the raw key?
14. What is the difference between a verifier hash for a high-entropy API key and a password hash for a human password?
15. Why should message queues carry a job ID rather than raw provider keys or DB passwords?
16. How can a Signing Service accepting `sign(arbitraryBytes)` become a confused deputy?
17. Why does omitting `secretKeyRef` from a Pod spec not prove a worker cannot read raw vault secrets?
18. Does rotating a secret in a vault invalidate an already-leaked credential copy at an external provider?
19. When KMS fails to respond, which fallback behaviors must the system avoid?
20. What tests are needed to prove a compromised workload cannot read the signing key even while generating links for valid jobs?

**Remember:** **Never returning raw secrets** means keeping secret material inside the boundary that truly needs to hold it and exposing only the **smallest permitted operation** consumers may request. Hiding fields, renaming getters, or encrypting in transit alone is not enough. Combine DTO allowlists, workload identities, controlled KMS/HSM or gateways, authorization at point of use, key purpose/tenant/TTL scoping, safe logging, rotation, and testing under real runtime permissions. When issuing a credential is unavoidable, treat it as a documented exception with clear recipient, scope, and lifecycle. A system becomes truly safer only when consumers can neither **extract the raw key** nor **abuse key-usage authority** outside their assigned task.
