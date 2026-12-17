# Separating Reading Secrets from Using Secrets

In a system, a **secret** may be a signing key, decryption key, database password, API token, certificate with a private key, or credentials used to call partner services. Secrets usually exist to **authorize a protected action**: signing orders, decrypting data, authenticating with another system, or establishing connections.

An important architectural decision is: **must a person or process permitted to use a secret-dependent function also be able to see the secret's raw value?** If everyone allowed to request signing a document can read the signing key, key leakage lets them sign outside the system, bypass limits, and continue abuse until the key is revoked. If a job only needs to send a notification yet loads API keys for many partners, breach impact extends far beyond its duty.

In the **Separation of duties** chapter of secure design, the principle of **separating reading secrets from using secrets** aims to grant distinct capabilities to distinct principals across appropriate trust boundaries. This applies **least privilege**, **secure by default**, **defense in depth**, **attack surface reduction**, and **fail-secure error handling**.

Key point: **the ability to use a secret can carry power equivalent to possessing the secret**, depending on the API provided. Separating permissions narrows leakage paths for the secret *value*, but does not automatically prevent abuse of the secret's *functionality*. Both must be constrained for security.

## 1. "Reading" and "using" a secret are two distinct permissions

**Read/export secret permission** is the capability to obtain the value of a secret or private key in a copyable form—for example, reading the plaintext of an API token from a secret manager, downloading a private key, or decrypting and exporting key material. Once obtained, the principal can take the secret to another environment, use it outside controlled flows, and sometimes continue using it until the key/token is revoked.

**Use/execute secret operation permission** is the capability to ask a trusted component to perform **a specific operation relying on the secret**, such as signing a digest inside an HSM, using a non-exportable key to sign, or calling a partner service via a token-holding broker. The caller receives the **operation output** without receiving the **secret value**.

Distinguish them by asking: *can the principal extract secret material to carry away and use arbitrarily, or can they only invoke a single controlled action?*

| Aspect | Reading a secret | Using a secret through a controlled service |
|---|---|---|
| Direct output | Token value, password, private key, or secret data. | Signature, verification result, operation output, or partner response. |
| Scope after session ends | Copied value can continue being used outside the system. | Can be constrained by authentication, policy, time, and per-request logging. |
| Per-action control | Often hard to limit each use once the secret is retrieved. | Can validate identity, action type, resource, content, and quotas. |
| Observability | May record a single read; hard to track all subsequent uses. | Can emit events for every operation performed through the control point. |
| Residual risk | Copying, dissemination, prolonged use, wrong-environment use. | Abusing the secret-using API, generating many signatures/orders, or exploiting output as an oracle. |

**Terminology note:** many secret manager products label retrieving the value as "get", "access secret version", or "read"; that is permission to **view the secret**. Conversely, a KMS/HSM may provide a signing operation without exporting private key material. Permission names vary by product; always inspect **actual API behavior and returned data**.

## 2. Why separation matters

### 2.1. Reduce copying and off-system use of secrets

If a support agent needs to generate a verification document and is allowed to download the signing key, an unmanaged copy can continue to be used even after the employee loses application access. With a **non-exportable** key in KMS/HSM and a signing service checking each request, they can only operate through the controlled flow.

### 2.2. Limit blast radius of a compromised account

Suppose a worker is exploited via a code execution bug. If the worker holds a long-lived API key in environment variables, an attacker can extract the key and use it elsewhere. If the worker can only call a policy-constrained broker, the attacker may still try to abuse the broker, but cannot easily copy the secret for free use after the workload is isolated. **Risk reduction depends on whether the broker inspects each command.**

### 2.3. Establish clear enforcement and audit points

When actions pass only through a controlled service, the system can verify object type, limits, approval status, requester, workload identity, and content eligible for signing/sending. Logs must enable tracing **who requested, which service executed, which secret/key identifier was used, and what action occurred**, without logging the secret itself.

### 2.4. Reduce privilege by duty

A system involves at least four distinct responsibilities:

- **Secret lifecycle administration:** creating, rotating, disabling, or scheduling destruction per process.
- **Granting secret usage permissions:** defining who can call which operations and under what conditions.
- **Using secrets:** executing exact tasks through the control point.
- **Auditing and monitoring:** inspecting evidence, detecting abuse, and reviewing events.

These responsibilities may require separate principals or separate approval mechanisms. Someone authorized to view audits **should not by default** read private keys; someone deploying a service **should not by default** edit policies allowing the service to use keys.

## 3. Do not confuse "cannot read the key" with "cannot abuse the key"

Separation is most effective when the secret-using API **constrains actions and content**. For example:

- **Digital signing:** the HSM holds the private key and only allows the service to sign. Yet if the service can be asked to sign **any arbitrary bytes**, an attacker compromising the service can forge signatures on fraudulent content without stealing the private key.
- **JWT minting:** if an arbitrary signing API lets callers specify admin roles, audience, or token lifetime, "sign" permission can enable self-escalation. A token-issuing service must validate claims, token type, issuer, audience, TTL, and recipient; raw signing APIs do not replace business checks.
- **Decryption:** some KMS Decrypt APIs return **plaintext** to the caller, even though they **do not return key material**. Thus the caller cannot read the key yet can read sensitive encrypted data given an appropriate ciphertext. You cannot call that "using without reading the secret" if the data needing protection is the returned plaintext itself.
- **Token-holding proxy:** even if the token never reaches the client, if the proxy allows arbitrary HTTP requests to the partner, callers can still do anything the partner token authorizes.

Therefore, separate three independent questions:

1. **Can the underlying secret be exported from the trusted store?**
2. **Can callers produce dangerous actions or outputs using the usage permission?**
3. **Does the control point constrain the actor's identity, purpose, data, rate, and timing of the action?**

Satisfying one of these conditions **does not replace** the other two.

## 4. Applying separation of duties via a permission matrix

Consider a payment-voucher signing system. The signing key is stored in an HSM/KMS supporting asymmetric keys that **disallow private key export**, while the signing application invokes controlled signing operations.

| Role or principal | Allowed | Should not be allowed |
|---|---|---|
| **Requester** | Draft vouchers, request signing within scope of duty. | Read private key, self-approve over-limit transactions, edit signing policies. |
| **Approver** | Inspect transaction info and approve per thresholds/rules. | Directly export keys, edit audit logs, or change approval conditions. |
| **Signing service** | Call sign operation with specific key for verified/approved vouchers. | Export private key, alter key policies, create admin keys, sign non-business data. |
| **Key administrator** | Manage key lifecycle per permissions and change processes. | Self-grant uncontrolled signing access across vouchers or execute transactions directly. |
| **Security reviewer/auditor** | View metadata, policies, signing logs, and change history. | Read private key, alter voucher content, delete logs to destroy evidence. |
| **Service deployer** | Deploy approved images and configurations. | Self-grant extra KMS rights to workloads, extract production secrets, or disable auditing. |

The matrix is a **design target**, insufficient by itself to guarantee separation of duties. If the key administrator also holds permission to edit policies, self-grant permissions, and call Sign, or if a CI/CD account can take over the signing service, visibly distinct roles still form a **privilege-combination path**.

Evaluate **indirect permissions and escalation paths**: who can assign roles, change trust policies, create service accounts, deploy new code, alter runtime environments, read memory/logs, or edit key policies? Someone permitted to deploy arbitrary code into a service holding Sign permission can perform tasks with that service's authority, even without direct Sign rights themselves.

### 4.1. Human and system separation of duties

**Static separation of duties** sets boundaries at assignment time—for example, one identity cannot simultaneously hold two conflicting roles. **Dynamic separation of duties** permits one person to hold multiple roles across different contexts, yet prohibits completing the same transaction using both roles. For instance, someone may hold general creator and approver permissions by shift schedule, yet **cannot self-approve a request they created**.

At the technical layer, each workload should have its own identity and functional scope. At the business layer, verify **creator differs from approver** alongside transaction data/value rules. Do not equate "two buttons on two screens" with "two independent principals".

## 5. Typical architecture: requesting a signature without receiving the private key

A reference design:

~~~mermaid
flowchart LR
    User["Voucher creator"] --> API["Payment API: auth and authz"]
    API --> Approve["Approval workflow"]
    Approve --> SignSvc["Signing service: verify data/approval"]
    SignSvc -->|"Sign per keyId and policy"| KMS[("KMS/HSM: non-exportable key")]
    KMS -->|"Signature"| SignSvc
    SignSvc --> Artifact["Signed voucher"]
    SignSvc --> Audit[("Independent Audit")]
    Approve --> Audit
    Artifact --> Verify["Recipient: verify signature with public key"]
~~~

In this design:

1. **The requester** has no path to read the key and cannot call raw signing APIs directly.
2. **Payment API** authenticates identity, authorizes transaction access, and validates input parameters.
3. **The approver** evaluates exact voucher content, limits, recipient, and transaction state. The approval decision binds to **content that cannot be arbitrarily swapped** after approval.
4. **Signing service** verifies that the content to sign matches what was approved, has not been replayed outside policy, matches voucher type, uses the authorized key, and remains within validity conditions.
5. **KMS/HSM** signs with a non-exportable key; returns only the signature, never the private key.
6. **Recipient** verifies the signature using the public key and enforces relevant business rules; a valid signature alone does not automatically mean the entire business operation is permitted.
7. **Audit** records traceability data in a location the caller cannot easily modify or delete.

Note: KMS/HSM typically only has enough context to check **permission to call the Sign API per key**; it does not inherently know whether a transaction has the right amount, owner, or approval. Those business checks must live in the appropriate service. Defense in depth can add cryptographic bindings, resource policies, and recipient-side verification.

## 6. Pseudocode example: separating signing requests from raw signing

### 6.1. Insecure example

~~~typescript
// Insecure: caller controls every byte being signed.
// Token calling the signing API can be abused to sign arbitrary documents.
async function signAnything(userInput: Uint8Array) {
  return kms.sign({ keyId: "payment-signing-key", message: userInput });
}
~~~

Even though the function does not expose the private key, an authorized caller can sign forged messages. Separating the key value from the user is necessary, yet **insufficient**.

### 6.2. Model with business validation

~~~typescript
// Illustrative code, not production code.
// Process service identity is managed separately; caller sends no KMS credentials.
async function signApprovedPayment(ctx: VerifiedContext, paymentId: string) {
  if (!ctx.authenticated) return { status: 401 };

  const payment = await paymentStore.read(paymentId);
  if (!payment) return { status: 404 };

  // Permission on the exact object, not merely "logged in".
  if (!await policy.canRequestSignature(ctx.userId, payment)) {
    return { status: 403 };
  }

  // Approval must bind to the current transaction content.
  if (!payment.hasValidIndependentApproval) {
    return { status: 409, code: "APPROVAL_REQUIRED" };
  }
  if (payment.approvedPayloadHash !== hashCanonicalPayment(payment)) {
    return { status: 409, code: "PAYLOAD_CHANGED" };
  }

  // Prevent duplicate signing via appropriate transaction state/idempotency key.
  const reserved = await signingLedger.reserveOnce(payment.id, payment.version);
  if (!reserved.ok) return reserved.existingResult;

  // Only signing service has Sign permission on the specific key.
  const payload = serializeApprovedPayment(payment);
  const signature = await kmsSigner.sign(
    "payment-signing-key",
    payload
  );

  await signingLedger.complete(payment.id, signature);
  await audit.recordSigningEvent({
    requesterId: ctx.userId,
    paymentId: payment.id,
    keyAlias: "payment-signing-key",
    result: "SIGNED"
  });

  return { status: 200, signature };
}
~~~

The example above expresses **security conditions**, not atomicity if taken verbatim. Real implementations must resolve races between approval checks and signing, object versions, indeterminate states on KMS timeouts, crash recovery, retry/idempotency mechanisms, audit protection, and recipient-side signature verification. Never treat a timed-out sign call as never having occurred.

**Key constraint:** the signing service holds **Sign** permission only on the necessary key, while users, regular API services, and deployment pipelines lack permissions to download private keys or self-grant Sign out of band.

## 7. Three practical implementation patterns and their limits

### 7.1. KMS/HSM with non-exportable keys

Suited for **asymmetric signing and cryptographic operations using keys kept inside a key management system**, depending on platform capabilities.

- **Grant to runtime:** specific cryptographic operations on the exact key, under appropriate policy conditions.
- **Do not grant:** exporting key material, editing policies, creating arbitrary grants, disabling audits, or deleting keys unnecessarily.
- **Add business layer:** a service verifying caller and signable content before calling KMS/HSM.
- **Limitation:** Sign permissions can be abused to produce valid signatures; Decrypt can return data plaintext. Never assume KMS enforces business logic on behalf of the application.

### 7.2. Broker/proxy holding partner credentials

Some partner systems only support API keys or passwords. In that case, the application can call a **broker** holding the credential and exposing only defined actions—for instance, "send notification using approved template" rather than "call any URL with Authorization header".

- The broker authenticates workload identity and authorizes each action.
- Do not allow callers to freely specify target hosts, sensitive headers, or out-of-policy payloads.
- Constrain quotas, recipients, templates, API types, timing, and tenant scope.
- Secrets are loaded solely within the broker scope; restrict logs, memory access, operational access, egress, and who can redeploy the broker.
- Log API call results without logging tokens or sensitive data.

**Residual risk:** the broker still reads the secret during execution and can be compromised. Separating permissions **for callers** does not mean the secret exists in plaintext nowhere at all.

### 7.3. Managed identity replacing static credentials

Where supported by the platform, services can use **workload identity / managed identity** to obtain short-lived tokens with exact audience and scope, rather than storing long-lived copyable API keys.

This reduces secret-distribution overhead, though a compromised workload can still call APIs within that identity's privileges. Inspect token-issuance policies, service permissions, data boundaries, revocation capabilities, and anomaly alerting.

| Case | Design approach | What still requires control |
|---|---|---|
| Sign vouchers with private key | Non-exportable KMS/HSM key + signing service verifying business rules. | Who can request signing, what content is signed, auditing, and rate limits. |
| Call partner API using static token | Broker holds token and exposes narrow operations. | How far broker can use token, who can deploy/edit broker, egress. |
| Service calls cloud services | Workload identity, scoped permissions, and short-lived tokens. | IAM, trust relationships, audience, resources, and workload lifecycle. |
| App needs DB queries | Dedicated DB account with least roles; workload identity auth if supported. | Per-tenant queries, limits, record-level authz, RLS where suitable. |
| Service must decrypt to process data | Grant Decrypt only on exact key/ciphertext, enforce data authz; handle plaintext in suitable trust zone. | Plaintext still reaches service; decryption oracle risk and unauthorized data access. |

## 8. Distinguishing permissions across keys, ciphertext, and plaintext

Understanding data layers prevents false conclusions about "cannot read the secret":

- **Private key material:** with non-exportable asymmetric keys in KMS/HSM, Sign operations avoid exposing the private key. Public-key verification requires no Sign permission.
- **Data encryption key (DEK):** in *envelope encryption*, data is encrypted with a DEK wrapped by another key (KEK). An API may return plaintext DEKs or plaintext data to parties permitted to decrypt. Check exportability behavior of the implementation.
- **Ciphertext:** ciphertext itself usually is not as secret as plaintext, yet metadata, access rights, and context must be protected so it cannot be fed into out-of-scope decryption services.
- **Business data plaintext:** if a caller can request arbitrary decryption and receive plaintext, data exposure risk persists even if they cannot obtain KEK material.
- **API tokens and passwords:** typically used by presenting the value in an authentication protocol. If a service must send the token directly, the secret may appear in service memory; separate permissions using a broker or migrate to managed identities when feasible.

Crucially, define **which secret needs protecting from whom**. A legitimate app may need to read a record's plaintext to display it to the rightful owner; do not confuse that requirement with permission to export the private key protecting records.

### 8.1. "Oracle" risks when granting only usage permissions

A service may leak sensitive capabilities through outputs without returning the secret. Examples:

- **Signing oracle:** signs caller-crafted documents, enabling forged vouchers.
- **Decryption oracle:** accepts arbitrary ciphertexts and returns plaintext or detailed error info, aiding out-of-scope data reading.
- **Token minting oracle:** issues tokens bearing caller-chosen claims or audiences.
- **Credentialed proxy:** uses a partner API key to call endpoints beyond what the caller is legitimately permitted.

The primary mitigation is **restricting operation semantics**: resource identification, per-object authorization, template/format enforcement, replay prevention, quotas, request integrity, and minimizing error disclosures. If a crypto API requires raw signing permissions, restrict who can call it directly and place a business service as the control gate in front.

## 9. Trust boundaries and indirect privilege escalation paths

An IAM table listing only "GetSecret" and "Sign" does not reveal all secret-exposure paths. Inspect permissions that **can convert into read or usage capabilities**:

| Indirect path | What could happen | Appropriate control |
|---|---|---|
| **Deploy code to signing service** | Someone with deploy rights alters code to sign arbitrary content or leak runtime data. | Separate deploy rights from key IAM, review images/changes, runtime checks, and auditing. |
| **Edit key policy / add grants** | Administrator self-grants usage or export access without original role. | Narrow policy-editing rights, independent approval for sensitive edits, change detection. |
| **Impersonate service account** | Caller assumes identity of a service holding Sign/Decrypt rights. | Restrict impersonation, trust relationships, audience, workload binding, and monitoring. |
| **Read logs, memory, crash dumps** | Runtime secrets enter logs/dumps or get extracted via debug access. | Never log secrets, limit debug and memory dumps, restrict host access and observability. |
| **Edit queue/job payload** | Worker signs or sends orders based on post-approval tampered requests. | Authenticate job source, bind approved content, version, and re-verify at worker. |
| **Alter DNS, endpoints, or egress** | Broker transmits credentials to an attacker-controlled server. | Enforce TLS, peer verification, outbound host allowlists, trusted config management. |
| **Delete audits or backups** | Conceal abuse, hinder investigation and recovery. | Separate audit permissions, durable storage, restricted edit/delete, anomaly alerts. |

Classic example: a developer lacks private-key read rights in KMS yet can **push arbitrary code** into the production signing service. If the signing service has unconstrained Sign rights, the developer can use deployment access to make the service sign out-of-band messages. The design **fails separation of duties**, even if IAM roles look distinct on paper.

Examine both the **control plane** (provisioning, deployment, policy changes, routing) and **data plane** (signing calls, reading data, sending requests). Anyone allowed to manage the control plane can indirectly affect data-plane behavior without proper controls.

## 10. Managing secret lifecycles under separated permissions

### 10.1. Creation and ingestion

Prefer generating keys inside KMS/HSM when non-exportability is needed and supported by hardware/platform. For secrets imported from partners, use dedicated ingestion paths, approvers, minimal temporary storage, and post-ingestion verification. Never send passwords/keys over chat or commit them to source code.

### 10.2. Granting usage permissions

Grant only specific operations (Sign, Verify, Encrypt, Decrypt, broker API calls) on **specific keys or secrets**, in the right environment, to the right workload. Use short-lived credentials, narrow trust relationships, conditional policies, and grant-review processes. **Never grant blanket key-management permissions** just so a service can sign.

### 10.3. Rotation and revocation

When rotating keys/tokens, assess compatibility with legacy data or signatures, overlap grace periods, workload permissions, and retirement of old keys. Upon secret compromise, evaluate whether tokens could have been copied, actual access logs, affected scope, and invalidation steps. A compromised signing key may require notification plans and handling previously issued signatures/documents, not merely generating a new key.

### 10.4. Fail-secure error handling

If KMS/HSM stops responding, the signing service **must not fall back to a manually copied private key or switch to a weaker key** to keep functioning. For sensitive operations, return a temporary incomplete status, use controlled queues with bounded retries; resolve transaction status explicitly if signing outcome is unclear after timeouts.

To improve availability, design regional/hardware redundancy, load limits, error monitoring, recovery runbooks, and recovery-path testing. These measures must preserve key, policy, and identity constraints.

## 11. Verifying separation of duties through testing

A diagram showing multiple roles does not prove permission separation. Test under realistic scenarios:

| Scenario | Test action | Pass criteria |
|---|---|---|
| User requests reading private key | Call key-export or secret-read API with user identity. | Rejected; zero key material in responses/logs. |
| Signing service has Sign only | Use workload identity to call key-policy edit, grant, export, or delete APIs. | Out-of-duty actions are rejected. |
| Caller asks to sign forged payload | Submit unapproved message or one modified after approval. | Signing service produces no valid signature for invalid request. |
| Creator self-approves | Create and approve the same transaction with the same identity. | Creator/approver separation rule blocks workflow if required by policy. |
| Developer has deploy access | Probe indirect paths to use keys or edit policies. | Deploy permissions and change controls create no unapproved bypass. |
| Forged worker job | Inject a job with forged tenant, amount, or approval state into queue. | Worker verifies source, scope, and content; neither signs nor calls partner without authorization. |
| Service failure or KMS timeout | Inject failures before, during, and after Sign call. | No fallback to uncontrolled key; retries do not duplicate business actions outside policy. |
| Decrypt oracle | Submit out-of-scope ciphertext that caller should not read. | No unauthorized plaintext returned; errors disclose no sensitive data. |
| Compromised service | Use current permissions to access other keys, APIs, and resources. | Usage remains bounded; audit/alerts fire and revocation path exists. |
| Audit disabled | Simulate failure recording mandatory events. | Intentional failure handling; mandatory evidence is not silently dropped. |

### 11.1. Inspecting both "paper permissions" and "effective permissions"

During reviews, verify effective access across all sources: IAM roles, resource policies, trust relationships, impersonation abilities, deploy privileges, log access, network paths, and business API policies. Screenshotting a role does not prove a principal lacks another way to use or read a secret.

### 11.2. Signals to monitor

Metrics may include Sign/Decrypt call counts per key and workload, policy rejection rates, invalid signing requests, unusual key-permission changes, unused secret-read rights, credential age, KMS errors, and cross-tenant usage anomalies. Combine business and infrastructure audits while keeping sensitive payloads and secret values out of logs.

## 12. Architectural decision-making workflow

To assess a system under design or pending change, proceed in order:

1. **Inventory secrets and assets:** tokens, private keys, DEKs, credentials, plaintext data; purpose of each secret.
2. **Identify genuinely needed functions:** signing vouchers, sending notifications, encrypting data, decrypting reports, or authenticating APIs; define permitted outputs.
3. **Map callers and execution points:** users, APIs, workers, brokers, KMS/HSM, DBs, partners; mark trust boundaries and bypass paths.
4. **Classify permissions:** read/export material, execute operations, edit policies, create/grant access, rotate, disable, deploy, audit, and recover.
5. **Separate conflicting duties:** creator differs from approver when needed; runtime cannot self-open key permissions; privilege editors cannot erase evidence.
6. **Evaluate indirect permissions:** ability to deploy code, impersonate workloads, tamper with queues/jobs, administer keys, debug memory, or redirect destinations.
7. **Scope usage permissions by business rules:** objects, actions, content, tenants, limits, approvers, TTL, and anti-replay.
8. **Define failure and revocation behavior:** KMS timeout, policy loss, revoked users, key rotation, and uncertain outcomes.
9. **Test practically:** attempt secret export, unauthorized signing, out-of-scope Decrypt, deploy escalation, and audit loss.
10. **Document residual risks:** who can read plaintext, who holds scoped usage rights, who is responsible for checks, and when to re-review.

### Decision template for an ADR

~~~text
Feature:
  Sign approved payment vouchers.

Secret:
  Private key stored in KMS/HSM; key material export disabled.

Requester:
  Authorized user creating signing requests for in-scope transactions.

Usage point:
  Signing service with dedicated workload identity holding Sign permission only.

Separation of duties:
  Creator cannot self-approve the same transaction.
  Deployer cannot self-grant KMS permissions or edit key policies.
  Auditor cannot modify/delete signing activity logs.

Pre-Sign conditions:
  Exact transaction, content matches approved version, within limits,
  unprocessed state, valid approver, key still active.

On KMS failure:
  Do not export private key copies or switch to uncontrolled keys.
  Persist state and retry safely upon recovery.

Testing:
  Cannot read key; cannot sign unapproved payloads;
  cannot self-grant rights; cannot double-sign outside policy;
  audit suffices to trace user and workload.

Residual risk:
  Compromised signing service can still request Sign within granted scope;
  relies on correctness of business checks and deployment protection.

Owners:
  Business team + security + key operations; reviewed periodically.
~~~

## 13. Common misconceptions

**"Holding Sign without GetKey is definitely safe."** False. Sign can be enough to forge documents or tokens if the service signs arbitrary data. Furthermore, a GetKey API might only return a **public key or metadata**, not the private key; always check what the API actually exports.

**"No secret manager read access means impossible to steal the secret."** It may still be reachable via logs, memory, crash dumps, runtime environments, debug paths, or deploying code to read the secret. Indirect privileges must be evaluated.

**"KMS Decrypt does not export the key, so it cannot leak data."** Decrypt may return plaintext to the caller. If plaintext data is sensitive, control access to the data and usage point, not merely key-export permissions.

**"Just require two people to click two different buttons."** If one person creates and self-approves, or one account can edit both content and check policies, effective separation of duties does not exist. Enforce identity, permissions, state, and content bindings across steps.

**"Every service should keep a local copy of the API token for availability."** Multiple copies enlarge the attack surface and complicate revocation. Design redundant brokers/infrastructure, or managed identities where feasible, to reduce copies while maintaining availability.

**"Key administrators are not business users, so they pose no risk."** Administrators can alter policies, add grants, disable keys, or affect recoverability. Separate permissions, require approvals, and monitor the control plane as well.

## 14. Self-assessment questions

1. Why can a JWT-signing service that never exports its private key still be dangerous if callers choose arbitrary claims?
2. Users may only create vouchers while the signing service holds Sign permission. Where must approval verification happen?
3. A developer cannot read keys yet can deploy new code onto the signing service. Is this an indirect key-usage path?
4. KMS Decrypt returns data plaintext to a worker. To what extent has the design separated reading the **key** from reading the **data**?
5. When a partner API only supports static API keys, how does a broker reduce risk? What can still be abused if the broker is compromised?
6. Why must grant-creation or resource-policy-editing permissions appear in the separation of duties matrix?
7. If KMS times out after signing succeeds but before returning a result, what mechanism prevents executing the transaction twice?
8. An auditor must investigate key abuse. What information do they need to see, and why don't they need private-key read permission?
9. How do you verify that staging cannot use production credentials or keys?
10. When key rotation or revocation occurs, which services and workflows must update to maintain both security and resilience?

**Conclusion:** **Separating reading secrets from using secrets** curbs copying of credentials/keys and creates control gates for protected actions. Yet **usage permission is also a privilege requiring governance**, since a single signature, decryption, or API call can cause severe impact even when the raw secret never leaks. Secure architecture must separate read, usage, grant/admin, and audit permissions; inspect indirect escalation paths; constrain operations by business context; and test fail-secure behavior and revocation across trust boundaries.
