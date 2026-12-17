# Protecting Secrets in the Right Places

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **open design** principle: security must not rest on hiding algorithms, architectures, or endpoint names; true secrets must still be protected.
2. Distinguish **secrets**, public identifiers, sensitive data, and operational details; identify who genuinely needs to know or use each type.
3. Map secret data flows, identify trust boundaries, and design secret lifecycles from generation, provisioning, usage, and rotation through revocation.
4. Keep secrets out of unsafe locations: source code, repositories, CI/CD, container images, frontend/mobile apps, URLs, logs, telemetry, and unprotected backups.
5. Apply secret managers, KMS, and workload identities alongside least privilege, default deny, and defense in depth.
6. Verify designs with negative tests and secret-exposure scenarios prior to deployment.

## 1. Open Design: Secure Even When Others Understand the Mechanism

The **open design** principle states that a system's security should not depend on keeping its design and how protective mechanisms work secret. This echoes Kerckhoffs's principle in cryptography: even if the encryption method is published, the system must uphold its security guarantees **so long as keys intended to remain secret are not exposed**.

For instance, an API does not become secure simply because its admin path is `/secret-admin-panel-8492`. If anyone knowing the URL can modify accounts, the system lacks real authorization controls.

A sound design can publish its APIs and use standard protocols and algorithms while staying secure by:

- Verifying true identities and authorizing by action and resource.
- Provisioning secrets, keys, and credentials only to subjects that need them.
- Bounding lifetimes and permission scopes, backed by revocation and auditing.
- Protecting data in transit, at rest, and during processing.
- Denying sensitive actions rather than skipping checks whenever security conditions cannot be verified.

> **Core Idea:** Others may know **the mechanism**; unauthorized parties must never know or use **the secret**. Never treat hiding algorithms, URLs, or variable names as an access control layer.

Open design does not compel publishing all source code or production diagrams. Asset inventories, infrastructure layouts, and operational procedures can be sensitive and deserve restricted access. Nevertheless, their confidentiality should be a supporting measure, never the sole condition making the system secure.

### 1.1. Distinguishing Concealment from Protection

| Scenario | Relying on Concealment | Real Security Control |
| --- | --- | --- |
| Admin API | Renaming endpoints to hard-to-guess strings | Strong authentication, authorization, network restrictions, auditing |
| Encryption protocol | Using an unpublished custom algorithm | Vetted primitives, key management, ciphertext integrity |
| API tokens | Base64-encoded user ID plus timestamp | Unforgeable tokens, issuer/audience/scope/expiry checks |
| Database | Hiding port numbers, omitting from docs | Network boundaries, IAM/DB roles, data permissions |
| Internal services | Assuming only network insiders know endpoints | Workload identity, mTLS or appropriate auth, AuthZ |
| Config secrets | "Nobody knows the environment variable name" | Secret management, restricted read access, rotation, revocation |

An obscure endpoint name may cut random scanning noise, yet offers no protection once the URL leaks in logs, app errors, or documentation.

## 2. What Truly Counts as a Secret?

A **secret** is information whose exposure could let an unauthorized party authenticate, sign, decrypt, call APIs, or act on resources. Examples: service passwords, private keys, access tokens, session cookies, database credentials, and privileged API keys.

Conversely, not everything labeled `key`, `token`, or `id` requires secrecy.

| Information Type | Examples | Handling Rule |
| --- | --- | --- |
| **True secrets** | Private keys, DB passwords, privileged API keys, signing keys | Protect both value and usage rights; minimize where copies exist |
| **Temporary credentials** | Access tokens, refresh tokens, session cookies, signed URLs | Protect throughout active lifetime; enforce scope, expiry, revocation |
| **Public-by-design data** | Public keys, OAuth client IDs, app IDs | May be exposed; never treat as sufficient proof to grant privileges |
| **Configuration details** | Algorithms used, protocol names, port numbers | Never rely on secrecy as the sole protection |
| **Sensitive operational info** | Network maps, inventories, backup schedules | Restrict distribution appropriately while keeping independent controls |
| **Sensitive business data** | Invoices, contracts, customer records | Protect per data policies and resource authorization |

**Public keys** used for signature verification may be shared publicly; corresponding **private keys** must be protected. An OAuth `client_id` is not a secret—especially in browser or mobile apps—and must never serve as sole proof to trust a request.

### 2.1. Secrets in Hard-to-Spot Forms

- Password-reset URLs carrying active tokens.
- Signed download links that act as bearer credentials for anyone holding them.
- Webhook secrets or origin-verification keys.
- Access tokens logged inside HTTP headers in proxy logs.
- Configuration files holding passwords or keys baked into build artifacts.

If **merely possessing a value** grants capability to do something, treat that value as a credential—whether it is a URL, cookie, or header string.

## 3. Placing Secrets at the Right Trust Boundaries

Consider a multi-tenant document platform comprising browsers, a Document API, workers, and a secret management system.

```mermaid
flowchart LR
    U["Browser / user<br/>untrusted environment"]
    EDGE["Public API / BFF<br/>authenticates requests"]
    APP["Document Service<br/>workload identity"]
    W["Preview Worker<br/>per-job permissions"]
    SM["Secret Manager / KMS<br/>purpose-scoped access"]
    DB[("Data Store<br/>tenant-scoped access")]
    AUD[("Dedicated Audit<br/>contains no secrets")]

    U -->|"HTTPS, no backend API keys"| EDGE
    EDGE -->|"Verified context"| APP
    APP -->|"Workload identity"| SM
    APP -->|"Resource authz"| DB
    APP -->|"Scoped job"| W
    W -->|"Task-scoped credential"| SM
    W -->|"Read/write exact job"| DB
    APP -.->|"Usage events"| AUD
    SM -.->|"Secret access audit"| AUD
```

**Boundary 1 — Client and server.** Browsers/mobile apps may hold **the user's own** session credentials under appropriate mechanisms, never shared long-lived backend secrets. Bundles can be inspected even when minified or obfuscated.

**Boundary 2 — Server and secret manager.** Backends prove workload identity to request specific secrets or permitted KMS operations. Reaching the vault must never grant a service read access to every secret.

**Boundary 3 — Backend and data.** A valid DB credential must not automatically allow reading all tenants. The data layer should still enforce resource permissions or reliable tenant constraints.

**Boundary 4 — Worker and control plane.** Workers processing untrusted files must never hold rights to read signing keys, admin keys, alter IAM, or delete logs.

**Boundary 5 — Application and audit.** Logs should capture who used a secret, for what purpose, and the outcome—never the **value** of the secret itself.

Boundaries hold only when enforced by target services or independent components. An `allowedTenantId` variable set by a compromised worker will not stop that worker from abusing an overly broad DB credential.

## 4. Secret Lifecycle: From Issuance to Invalidation

A secret kept in a vault can still leak during builds, runtime usage, logging, or backup restores. Manage the **entire lifecycle**.

```mermaid
flowchart LR
    A["Generate secret<br/>trusted source"]
    B["Store / version<br/>restricted access"]
    C["Grant usage<br/>per workload"]
    D["Runtime usage<br/>avoid extra copies"]
    E["Rotation / Revocation<br/>verified"]
    F["Destroy per policy<br/>and audit"]
    A --> B --> C --> D --> E --> F
    E -. "New version" .-> B
```

| Stage | Security Question | Common Mistake |
| --- | --- | --- |
| **Creation** | Uses cryptographic randomness or proper issuance flow? | Deriving from timestamps, usernames, or predictable strings |
| **Storage** | Protected with permissions, versioning, backups, and audits? | Hardcoding, committing `.env` files, pasting in public wikis |
| **Provisioning** | Who reads raw secrets vs. invoking sign/decrypt ops? | Granting every service `getAllSecrets` |
| **Usage** | Can secrets appear in logs, memory dumps, subprocesses, or URLs? | Dumping full environment on errors |
| **Rotation** | Is there a version rollover plan for consumers? | Updating the vault while apps keep using stale values |
| **Revocation** | Have providers/IdPs/APIs genuinely rejected old credentials? | Deleting a record from secret manager only |
| **Destruction** | Accounted for artifacts, repo history, logs, and backups? | Assuming deleting one file erases every copy |

### 4.1. Minimizing Distribution of Secrets

Well-designed systems **minimize how many components hold raw secrets**:

- Resource APIs verify signatures with public keys instead of holding private signing keys.
- Workloads invoke KMS for permitted operations rather than embedding root keys in every container.
- Workers use dedicated identities to fetch short-lived job credentials instead of non-expiring shared passwords.
- Backends proxy calls to API-key-protected providers on behalf of browsers; browsers never receive server credentials.

Restricting raw key extraction does not automatically limit usage authority. If every workload can ask KMS to sign admin tokens, high risk remains. Protect the **capability** to sign or decrypt, not only raw key material.

## 5. Places Never to Treat as Secret Vaults

### 5.1. Source Code, Git, and History

Putting passwords, API keys, or private keys as literals in code, committed configs, live test fixtures, or IaC is hazardous. Repositories get cloned, forked, cached, backed up, and reviewed; removing a line in a new commit **does not erase earlier commits**.

```ts
// Wrong: never hardcode credentials, even in private repositories.
const providerKey = "THIS_IS_ONLY_A_PLACEHOLDER_NOT_A_REAL_KEY";
```

If a live secret is committed, treat it as an incident: identify exposure scope, revoke the credential at the provider, issue a replacement, audit anomalous usage, and clean history/artifacts per policy. Secret scanning catches many mistakes, yet does not guarantee finding every secret.

### 5.2. Frontend and Mobile

Never embed server API keys in JavaScript bundles, mobile binaries, asset files, or publicly exported build variables (such as `NEXT_PUBLIC_` variables in frameworks using that convention). Users can inspect both code and network traffic.

If a provider supplies a client-intended "public key," confirm it is legitimately safe for public distribution per provider design; pair with quotas, restricted scopes, and target-service controls under the threat model.

### 5.3. Build Artifacts and Container Images

Secrets can linger in image layers, build caches, command histories, metadata, or copied files. Deleting a file in a later layer rarely removes it from prior layers.

When builds need registry or dependency credentials, use platform-supported build secret mounts or short-lived scoped build credentials. Never bake production credentials into images merely to save a runtime fetch step.

### 5.4. CI/CD, Logs, and Telemetry

Debug commands printing full environments, logged request headers, exceptions dumping HTTP client configs, memory snapshots, and tracing attributes can leak secrets. CI masking helps mitigate leaks yet **never guarantees complete redaction**.

Log via field allowlists: event type, timestamp, safe principal/resource IDs, correlation ID, and status. Avoid serializing raw requests, responses, or runtime environments. Never write passwords, tokens, private keys, or active signed URLs to logs.

### 5.5. URLs and Query Strings

Never put session tokens, API keys, or long-lived credentials in URLs; URLs land in browser history, referrers, proxy logs, and analytics. For signed URLs acting as bearer credentials, bound TTL, action, resource, intended recipient where supported, and control where they can be recorded.

TLS protects data **over properly configured connections**, yet cannot stop secrets from leaking at receiving apps or proxy logs. Evaluate everywhere data rests **after** the connection closes.

## 6. What Secret Managers and KMS Solve

**Secret Managers** handle storage, versioning, access control, auditing, and secret distribution. **KMS/HSM** services manage keys and can execute signing/decryption under policy without exporting raw private keys, depending on the product and API.

| Asset | Approach | Risk to Evaluate |
| --- | --- | --- |
| DB credentials | Dynamic/short-lived credentials where possible; otherwise vault + rotation | One DB account reading every tenant |
| Provider API keys | Secret Manager + provider-side scope/quota limits | Sharing one key across environments |
| Signing keys | Signing service or KMS with per-action/identity policy | Workers signing admin tokens under overly broad policy |
| Data encryption keys | KMS/envelope encryption via supported APIs | APIs decrypting out-of-scope data |
| Public verification keys | Trusted public key distribution source | Allowing clients/tokens to pick arbitrary keys |
| Workload credentials | Workload identity + least privilege + TTL | Overly broad base rights despite short lifetimes |

**Insufficient:** moving `MASTER_KEY` from `.env` into a vault and then granting every microservice read permission on it. You changed where the key lives while leaving a single wide blast-radius failure point.

### 6.1. Isolating Environments and Purposes

Never share credentials across production, staging, and development. Never reuse a single key across unrelated purposes such as admin token signing, document encryption, and webhook verification.

Depending on your threat model, partition secrets by service, environment, tenant, or tenant tier. Excessive fragmentation raises operational overhead and misconfiguration risk, so capture trade-offs and verification plans in an ADR.

## 7. Backend Example: Using Secrets at Runtime Without Exposing to Frontends

The TypeScript snippet below is **pseudocode illustrating permission boundaries**, not complete production code. User identity must be verified server-side, and the API must check report permissions before invoking the external provider with backend credentials.

```ts
type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
};

interface SecretProvider {
  getSecret(name: string): Promise<string>;
}

async function exportReport(
  principal: VerifiedPrincipal,
  reportId: string,
  secrets: SecretProvider
): Promise<ReportExportResult> {
  if (!principal.userId || !principal.tenantId) {
    throw new UnauthorizedError();
  }

  const report = await reportRepository.findByIdAndTenant(
    reportId,
    principal.tenantId
  );
  if (!report || !(await reportPolicy.canExport(principal, report))) {
    throw new ForbiddenError();
  }

  let credential: string;
  try {
    // Workload identity holds permission solely for report-exporter secrets.
    credential = await secrets.getSecret("prod/report-exporter/provider-key");
  } catch {
    // Never log raw error objects or request configs that might carry secrets.
    recordSecurityDependencyFailure("report-export", "secret-unavailable");
    throw new ServiceUnavailableError();
  }

  // Provider client must guard credentials and keep them out of URLs/logs.
  return trustedProviderClient.exportReport({
    credential,
    reportId: report.id,
    tenantId: principal.tenantId
  });
}
```

Beyond the snippet, real deployments require independent workload-identity verification, provider-side API key scoping, timeouts/quotas, rotation/cache handling, and egress limits. In JavaScript runtimes, you cannot reliably scrub strings from memory immediately after use; focus on minimizing lifetime and accessible copies.

### 7.1. Two Anti-Patterns

```ts
// Wrong: endpoint returns server secret to any caller.
async function unsafeGetSecret() {
  return { key: await secrets.getSecret("prod/provider-key") };
}

// Wrong: when vault fails, fall back to a hardcoded shared key.
async function unsafeFallback() {
  try {
    return await secrets.getSecret("prod/provider-key");
  } catch {
    return "PLACEHOLDER_HARDCODED_BACKUP_NOT_A_VALID_SECRET";
  }
}
```

Values in these snippets are placeholders, not real credentials. If an emergency access path is genuinely needed, engineer it separately: verified principal, explicit scope and expiry, auditing, alerting, and revocation—never hardcoded backup keys in source code.

## 8. Kubernetes: Secret Objects Alone Do Not Solve Security

Kubernetes `Secret` objects store workload data, yet `Secret` `data` fields are typically **Base64-encoded**, not encrypted protection. Govern read/list/watch RBAC on Secrets, permissions to modify workloads that mount Secrets, control-plane security, backups, and encryption at rest.

A `Deployment` can reference a Secret provisioned via a separate managed workflow:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-exporter
  namespace: reports
spec:
  replicas: 1
  selector:
    matchLabels:
      app: report-exporter
  template:
    metadata:
      labels:
        app: report-exporter
    spec:
      automountServiceAccountToken: false
      containers:
        - name: worker
          image: example.invalid/report-exporter@sha256:<verified-digest>
          env:
            - name: PROVIDER_TOKEN
              valueFrom:
                secretKeyRef:
                  name: report-provider-credential
                  key: token
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
```

This is an **illustrative manifest**; digests and operational controls must be completed per deployment. Injecting secrets via **environment variables** does not make them completely safe:

- Values can leak through debug dumps, crash dumps, or process-environment inspection; compromised processes still read their env.
- Updating a Secret does not automatically refresh env vars in running containers; handle reloads/restarts explicitly.
- Mounting Secrets as files supports some update patterns, yet still requires strict file permissions, mount paths, and usage limits.
- Identities allowed to create pods or edit Deployments can often read Secrets indirectly via workloads; audit **effective privileges**, not only RBAC `get secret`.
- Where workload identities or dynamic credential issuers exist, eliminate static raw secret distribution when unnecessary.

Do not mount Kubernetes API tokens into every pod by default. When workloads do not call the Kubernetes API, disabling automount as shown shrinks attack surface; when API calls are required, use dedicated service accounts and tight RBAC.

## 9. Rotation, Revocation, and Deletion Are Not the Same

| Action | Objective | What Must Be Verified |
| --- | --- | --- |
| **Rotation** | Move to a new key/credential | Consumers switched over; new version works |
| **Revocation** | Terminate validity of old credential/session | Provider, IdP, or target service actively rejects old value |
| **Deletion** | Remove copy from storage | Does not imply target-side revocation or removal from logs/history |

For example, deleting `PAYMENT_API_KEY` from a vault does not stop attackers from using stolen copies if the provider still accepts that key. You must revoke or disable it **at the provider**, then issue a replacement over a trusted path.

### 9.1. Incident Workflow When Secret Exposure Is Suspected

1. Identify which secret, environment, permissions, assets, and tenants may be affected.
2. Contain exposure and **disable the credential at the enforcement point** where feasible.
3. Re-issue through managed secret tooling—never paste manually in chat or public files.
4. Roll consumers cleanly to the new version; for single-active-key services, prepare cutover and rollback plans.
5. Investigate key usage and anomalies, especially admin rights, decryption, and data access.
6. Purge copies from source, artifacts, logs, and pipelines; fix the root process gap.
7. Test that the old credential fails and that the new credential carries only needed scope.

**Critical limit:** you cannot "revoke" data already read or decrypted. Rotating keys does not undo plaintext exposure. When a data-encryption private key may have leaked, evaluate historical data, re-encryption strategies, and recovery—do not treat scheduled rotation as sufficient.

## 10. Defense in Depth When One Component Is Compromised

A PDF-processing worker may be compromised via a file-parsing bug. If that worker can read all secrets, invoke master keys, alter IAM, and erase audit logs, it becomes a **single point of complete compromise**.

Designs should constrain:

- **Identity:** dedicated workload identity with zero admin rights.
- **Resources:** read secrets scoped to its job/service only—never list/get across the whole vault.
- **Time:** bounded credential and grant lifetimes; controlled re-issuance.
- **Network:** egress restricted to required destinations; no open paths to the control plane.
- **Data:** APIs/data stores enforce tenant/job authorization; workers never self-assert scope.
- **Auditing:** compromised components cannot delete their own logs or backups.
- **Recovery:** revoke access, isolate the worker, and re-issue credentials without breaking the whole platform.

A credential with a 5-minute TTL that grants read access across all tenants can still cause massive damage in 5 minutes. **Short lifetimes do not replace action and resource scoping.**

Never mistake "multiple layers" for layers all sharing one common secret. If the same key signs admin tokens, decrypts all data, and validates webhooks, leaking that single key collapses multiple layers at once.

## 11. Error Handling: Never Fall Back to Easier-to-Obtain Secrets

| Failure or Situation | Safe Response | Dangerous Anti-Pattern |
| --- | --- | --- |
| Secret Manager timeout | Return transient error, bounded retry; optionally use policy-compliant valid cache | Fetch fallback key hardcoded in code |
| Workload lacks permission | Reject and investigate IAM | Switch to shared admin credential |
| Secret missing or malformed | Fail startup or cleanly disable sensitive feature | Treat empty string as "skip auth" |
| KMS cannot decrypt | Return no plaintext; log error safely | Read unencrypted file from temp directory |
| Token/secret expired | Reject, re-issue per policy | Extend lifetime unconditionally |
| Suspected compromised credential | Revoke at provider, investigate, re-issue | Delete from Git HEAD only |
| Error logging exposes sensitive data | Allowlist/redact fields, log minimal events | Serialize full error/request/env objects |
| Unsynchronized rotation | Follow controlled transition/rollback plan | Disable signature verification to keep running |

**Fail securely** does not require halting the entire system. Features independent of the failing secret can continue. Yet whenever evidence is lacking for signing, decryption, or sensitive export, the system must not open access.

## 12. Secret Flow Review Before Deployment

Before deploying changes involving secrets, walk through nine questions:

1. **Asset:** which data or capability does the secret protect; what is the impact if lost?
2. **Origin:** who generates it, under what standard/API, and where is it stored?
3. **Principals:** who uses it; do they genuinely need the raw value or only a sign/decrypt call?
4. **Path:** how does it flow across source, build, CI, images, runtime, logs, caches, backups, and clients?
5. **Scope:** which actions, resources, tenants, and environments does the credential authorize?
6. **Lifetime:** when does it expire; are rotation and early revocation supported?
7. **Authorization:** is the final enforcement point independent of potentially compromised consumer code and identities?
8. **Failure:** if secret manager/KMS fails or misconfigures, are sensitive operations denied?
9. **Evidence:** do negative tests, runtime checks, and audits prove these boundaries?

### 12.1. Secret Allocation Table for the Document Platform

| Secret | Authorized Consumer | Must Never Appear In | Supporting Controls |
| --- | --- | --- | --- |
| Signing private key | Token issuer or authorized KMS op | Browser, preview worker, verifiers | Verify issuer/audience/expiry; narrow signing rights |
| Public verification key | Gateway and resource servers | Need not be treated as secret | Trusted key-distribution source |
| DB credential | Appropriate Document API | Frontend, images, logs | DB privileges and tenant scope |
| Provider API key | Authorized integration backend | JS bundles, client responses | Quotas, scope, auditing |
| Session identifier | Browser/server session per model | URLs, telemetry, debug logs | Cookie/session policies, TTL, CSRF where needed |
| Per-job document read grant | Worker and document store | Other jobs, logs, public queues | Object scope, TTL, revocation |
| Recovery credential | Authorized emergency path | Source, public chat, shared accounts | Approval, time bounds, monitoring |

## 13. Testing Behavior Instead of Merely Checking a Vault Exists

| Scenario | How to Test in Authorized Environment | Expected Outcome |
| --- | --- | --- |
| Frontend artifact | Inspect distributed bundle/config | Contains zero backend secrets |
| CI/build | Secret scanning and log/artifact inspection | Prints/stores no real credentials |
| Low-privilege worker | Use worker identity to read admin secrets | Denied by secret manager |
| Cross-tenant API | Valid token requesting another tenant's data | Denied by resource API/DB |
| Wrong KMS rights | Use another identity to request sign or decrypt | Denied |
| Secret Manager failure | Simulate timeout/unavailable | No bypass or hardcoded fallback used |
| Rotation | Provision new version, switch consumers | Consumers operate cleanly on new version |
| Revocation | Revoke at provider, then replay old key | Old key rejected |
| Error logging | Trigger login, export, and decrypt errors; inspect logs | No raw tokens, passwords, or private keys |
| Kubernetes | Audit RBAC and ability to edit pods mounting secrets | Unprivileged identities cannot extract secrets indirectly |
| Data recovery | Restore backups and valid key-usage permissions | Restores neither widen access nor lose keys |

Confirming a secret sits in a vault is **insufficient**. If any worker holds `list` and `get` permissions across all secrets, the control fails to contain a compromised component.

### 13.1. Testing Under a Compromised Worker Assumption

Assume an attacker executes code inside the preview worker with the worker's live identity and permissions. Verify:

- The worker cannot read/list signing keys, DB credentials, or out-of-scope secrets.
- It cannot modify IAM/RBAC, deploy privileged workloads, or disable auditing.
- It cannot use a tenant A grant to read tenant B documents.
- It cannot arbitrarily extend credentials or reuse revoked ones.
- Unauthorized attempts are logged without exposing raw secrets.

These exercises measure the **blast radius** of compromise instead of trusting policy names or tidy diagrams.

## 14. Practice Scenario

A multi-tenant billing system has the following setup:

```text
Frontend:
  API_KEY_PROVIDER is bundled into JavaScript.
  Admin URL is very hard to guess and lacks role checks.

Backend:
  MASTER_SECRET both signs tokens and decrypts all invoices.
  Both API and worker receive MASTER_SECRET via environment variables.
  When vault errors, the app uses a hardcoded backup key.

CI/CD:
  Pipeline prints full environment when deployments fail.
  Production .env file is copied into the container image.

Runtime:
  One role can read all production secrets.
  Compromised secrets are only deleted from the vault, not revoked at the provider.
```

**Tasks:**

1. Classify at least six issues violating open design, least privilege, or fail-secure handling.
2. Identify what is a true secret versus public implementation details or protected business data.
3. Draw the proper path of each secret from issuer to authorized server/worker, bypassing frontends and logs.
4. Design separated permissions for token signing, invoice decryption, and provider calls; note independent enforcement points.
5. Propose three negative tests proving frontend, worker, and CI cannot obtain out-of-scope secrets.
6. Describe the response plan if `MASTER_SECRET` is suspected compromised: data assessment, revocation, re-issuance, testing, and copy cleanup.

### Solution Hints

Backend API keys must never be embedded in frontends regardless of bundle obfuscation. Admin URLs require authentication and authorization. Never share a single `MASTER_SECRET` across unrelated purposes and all workloads. Replace hardcoded fallback keys with controlled errors. Keep CI from printing environments; keep secrets out of images. Every workload uses a dedicated identity to access **only its needed secret** and enforce separate data permissions.

When a root key may have leaked, assess every capability it granted: token forgery, data decryption, backup access, and anomalous prior activity. Rotation alone never undoes unauthorized data reads.

## 15. Sample Architecture Decision Record

```text
ADR-041: Workload-Scoped Secret Allocation Without Relying on Mechanism Secrecy

Context:
- System spans public frontend, Document API, preview worker,
  token issuer, and external provider.
- One leaked credential can affect multiple tenants and environments.

Decision:
- Never substitute secret URLs/algorithms for authentication and authorization.
- Keep backend secrets out of frontends, source, images, CI logs, and URLs.
- Workload identities may read/use only secrets needed for their task.
- Separate token signing, data decryption, and external provider calls.
- Each secret has an explicit owner, scope, version, rotation, and revocation.
- Restrict secret read/list rights, identity attachment, and policy edits.
- Secret Manager/KMS failures must never open permissions or release data.
- Audit secret usage without logging raw secret values.

Rejected option:
- One MASTER_SECRET shared across all containers with hidden usage logic.

Rationale:
- A single key or worker compromise creates platform-wide exposure.
- Obscuring mechanisms is not an independent control.

Trade-offs:
- More identities/policies, rotations, and KMS rights to manage.
- Secret provider dependency requires fault and recovery testing.

Verification:
- Frontend/images/CI logs contain no server secrets.
- Worker cannot read signing keys or out-of-scope secrets.
- API cannot read another tenant's data solely by holding valid credentials.
- Old keys rejected by provider after revocation.
- When vault/KMS fails, sensitive operations fail closed.

Residual risks:
- A compromised worker holding an active grant can still abuse its current
  scope; mitigate with narrow scope, short TTL, network controls, and monitoring.
- Secret manager/KMS admins remain a high-privilege boundary,
  requiring separation of duties and dedicated protection.
```

## 16. Pre-Deployment Checklist

- [ ] Design does not rest primarily on hiding algorithms, URLs, or endpoint names.
- [ ] Secrets, public identifiers, and sensitive data/operational details are classified.
- [ ] Every secret has an owner, purpose, protected asset, and authorized consumer.
- [ ] Secret flows are mapped across build, CI, runtime, caches, logs, and backups.
- [ ] Zero backend secrets reside in frontends/mobile apps, repositories, or container images.
- [ ] Passwords, tokens, private keys, and sensitive signed URLs are excluded from logs/telemetry.
- [ ] Secrets are generated properly—never merely by joining timestamps and identifiers.
- [ ] Secret Manager/KMS permissions are scoped by workload, environment, action, and purpose.
- [ ] No untrusted worker can list/read all secrets.
- [ ] Prefer controlled sign/decrypt operations over exporting raw keys where feasible.
- [ ] Signing keys, encryption keys, provider credentials, and admin rights are separated.
- [ ] Credentials carry appropriate scope/TTL, with rotation and enforcement-point revocation.
- [ ] IAM, secret-mount, and workload-identity changes are checked at deploy and runtime.
- [ ] Secret retrieval/verification failures never lead to auth bypass or unsafe fallbacks.
- [ ] Negative tests cover clients, workers, pipelines, and cross-tenant attempts.
- [ ] Key-leak drills, revocation, and old-credential rejection are verified.
- [ ] Recovery plans cover encrypted data and backups without unreasonably widening privileges.
- [ ] Decisions, trade-offs, shared dependencies, and residual risks are captured in an ADR.

## 17. Self-Assessment Questions

1. Does open design require publishing production source code or full network diagrams to the Internet? Why or why not?
2. Can a hard-to-guess admin URL replace AuthN and AuthZ?
3. How do public keys and OAuth client IDs differ from private keys or access tokens?
4. Why can storing secrets in a vault still lead to widespread compromise?
5. Why must backend API keys stay out of frontends even when builds are minified?
6. When removing a secret from Git HEAD, why must you check history and revoke at the provider?
7. Is Base64 in a Kubernetes Secret cryptographic encryption?
8. Does an API using KMS automatically prevent decrypting another tenant's data?
9. Why is minimizing places holding raw private keys often better than trying to hide them in every container?
10. When Secret Manager fails, how should the system respond to key-dependent operations?
11. How do rotation, revocation, and deletion differ?
12. How do you prove a compromised worker cannot read administrative secrets?

**Key takeaway:** **Open design does not demand publishing secrets; it demands that systems never depend on mechanism secrecy for safety.** Protecting secrets in the right places means minimizing copies and raw secret possession, enforcing access at boundaries, scoping by subject–action–resource–time, and managing the full lifecycle. Combine default deny, defense in depth, fail-secure error handling, and negative testing so knowing the design or compromising one workload never escalates into control over the whole platform.
