# Testing When the Implementation Is Observable

A system might behave safely while outsiders do not know how it is built, yet what happens if an attacker **reads the source code, infers the API layout, knows the encryption algorithm, sees error messages, and understands the entire request-handling sequence**? If the answer is "then the protection stops working," the design relies too heavily on implementation secrecy.

In **open design**, a foundational principle is **never using design or implementation secrecy as the sole foundation of security**. The model is commonly linked to Kerckhoffs's principle in cryptography: a system must maintain its security properties even when adversaries understand the mechanism, except for explicitly designated secrets such as cryptographic keys and valid credentials.

Accordingly, **testing when the implementation is observable** actively places the system under the scenario where attackers deeply understand how it operates, rather than merely "guessing" from the UI. Testers can leverage design docs, source code, data-flow diagrams, API contracts, processing steps, token formats, and redacted logs to search for control bypasses. The objective is proving that **identity, authorization, cryptographic verification, data bounds, and failure states remain properly enforced**.

This lesson sits within **Secure Design Principles**, connecting open design with **least privilege, secure defaults, defense in depth, trust boundaries, attack surface reduction, and fail secure**.

## 1. Open Design: Knowing the Mechanism Does Not Grant Authority

To test effectively, first separate three classes of information:

1. **Design and implementation logic:** source code, architecture diagrams, endpoint names, token validation logic, encryption algorithms, authorization rules. Controls must **not need these kept secret** to function correctly.
2. **Public or observable information:** public keys, message formats, response schemas, algorithms, protocol versions, HTTP requirements, and safely handled error outputs.
3. **Operational secrets and protected data:** private keys, passwords, secret tokens, KMS keys, personal data, transaction contents, sensitive configs, and administrative privileges. These **still require protection** via secret management and access control.

Open design **does not mandate publishing all data or posting secrets**, nor does it require all source code to be open-source. What to avoid is relying on assumptions like "attackers don't know this endpoint," "don't know the tenant parameter name," "don't know how tokens are encoded," or "can't read source code so they won't craft unusual requests."

### Brief Example

An API serves user invoices via paths containing long random IDs. Hard-to-guess IDs lower the chance of stumbling onto objects accidentally, yet **never replace authorization**. If user A receives tenant B's invoice ID via a misdirected email, log, or shared link, the API must still refuse unauthorized access.

Likewise, using a published cryptographic algorithm **does not violate design security** when keys and usage are properly protected. Conversely, a homegrown "encryption algorithm" that stays safe only while nobody knows how it works is not a trustworthy foundation.

## 2. What Levels of "Observable Implementation" Exist?

Do not equate "knowing the source code" with "having root on the server." When testing, state clearly what the adversary **knows, controls, and lacks**.

| Observation Level | What the Attacker Knows/Sees | Example Test Cases |
|---|---|---|
| **Product-aware black-box** | UI, HTTP requests/responses, public API docs, error messages, repeatable behavior. | Alter object IDs, roles, tenants, and API call sequences. |
| **Gray-box** | Test accounts, API contracts, partial diagrams, non-secret configs, or redacted logs. | Test wrong-audience tokens, approval workflows, and boundaries between two roles. |
| **White-box** | Source code, data schemas, policies, existing tests, and logic flows, **without production credentials**. | Spot branches lacking checks in code and write tests hitting that exact path. |
| **Non-sensitive config exposure** | Knows service names, feature flags, libraries, network layout, policy descriptions. | Probe legacy routes, fallbacks, and reachable admin paths. |
| **Compromised single workload or token** | Holds privileges granted to that specific workload/token; a compromise scenario distinct from observation alone. | Verify minimal infrastructure privileges, network isolation, and auditing still contain damage. |

**Important condition:** cryptographic material requiring secrecy **must not be handed to the attacker by default** in a "known implementation" scenario. Compromised private keys or service tokens belong to a separate test scenario covering **secret exposure and blast-radius containment**. Separating the two prevents falsely concluding cryptography is weak just because attackers know the algorithm.

### 2.1. What Can Often Be Inferred Without Source Code

Even in closed-source software, attackers learn extensively from frontend JavaScript, mobile apps, error messages, public schemas, redirects, traffic, status codes, response timings, client libraries, and legitimate interaction.

Hence **"we don't publish our implementation"** is a very weak assumption. Never grant authority based on only staff knowing a path or special parameter.

### 2.2. Observation and Control Are Distinct Privileges

Knowing the system calls a database does not grant DB credentials; knowing a KMS key ID does not grant Sign or Decrypt rights. Sound tests verify whether **every step from knowledge to unauthorized action is blocked by a trust boundary**.

## 3. Threat Modeling Under the Known-Design Assumption

A useful threat model documents at least:

- **Protected assets:** customer data, transactions, private keys, admin rights, report integrity, service availability.
- **Subjects and initial privileges:** unauthenticated users, regular users, tenant admins, integration partners, a compromised workload.
- **Available knowledge:** architecture and permission-check branches, endpoints, token formats, fallback rules, internal APIs.
- **Controllable inputs:** resource IDs, request ordering, query parameters, headers, bodies, timing, test-environment crafted tokens, queue messages if enqueue access exists.
- **Attack goals:** cross-tenant reads, privilege escalation, sensitive data export, unauthorized transaction signing, integrity tampering, or service disruption.
- **Trust boundaries and security invariants:** where data and identity cross from untrusted to privileged zones; conditions that must always hold.

Example invariant for a multi-tenant API:

> A tenant A user may read only invoices permitted by policy within tenant A, **regardless of knowing invoice IDs, full source code, or database table names**.

Another invariant for an export service:

> Export jobs are created and processed strictly within the verified requester's scope; policy errors must never turn into export authorization.

When writing tests, start from **invariants** rather than asking vaguely "is the system secure?" This turns open design into **verifiable requirements**.

## 4. Trust Boundaries When Adversaries Know the Implementation Flow

Illustrative diagram of a multi-tenant SaaS system:

~~~mermaid
flowchart LR
    Attacker["Tester: knows source and API"] --> Client["HTTP client / browser"]
    Client --> Gateway["Gateway: authentication"]
    Gateway --> API["API: resource-level permissions"]
    API --> Policy["Policy service"]
    API --> Queue["Queue: valid jobs"]
    Queue --> Worker["Worker: workload identity"]
    Worker --> DB[("DB: tenant-scoped data")]
    Worker --> Storage[("Private object storage")]
    API --> Audit[("Separate-privilege audit")]
    Worker --> Audit
~~~

Testers can read this diagram and know every step's name, yet must **lack permission** to hit the database directly or alter job payloads freely. Boundaries to test individually:

1. **Client → Gateway:** are tokens or sessions verified, or does the gateway trust a self-asserted header?
2. **Gateway → API:** does the API re-check action + resource + tenant, or only "user is logged in"?
3. **API → Policy:** can DENY, INDETERMINATE, or timeout turn into ALLOW?
4. **API → Queue:** who can create jobs; are payloads bound to the requester and validated against schemas?
5. **Worker → DB:** can worker credentials read all tenants, alter tables, or bypass data constraints?
6. **Worker → Storage:** are exported files private by default, download permissions bounded, and signed URLs treated as bearer credentials?
7. **API/Worker → Audit:** can a compromised actor delete logs or silence collection without raising alerts?

**Defense in depth** matters when one layer mitigates mistakes in another. If both gateway and API trust a client-sent tenant header, knowing that header name suffices to defeat both layers simultaneously.

## 5. Preparing White-Box Tests Without Exposing Real Secrets

Giving a test team deep implementation visibility does not require supplying production data and credentials.

### 5.1. Environment Setup

- Use a staging/test environment with **clearly separated test accounts, tenants, and resources**.
- Supply source code or an appropriately scoped design package; document APIs, policies, and architecture.
- Keep production private keys, access tokens, passwords, and real personal data out of the test suite.
- Provision scoped test roles: guest, user A, user B, tenant admin A, and specifically scoped test service accounts.
- Attach audit/correlation IDs to trace requests and side effects across DB, queues, and storage.
- Clone configurations **with secrets scrubbed while preserving decision logic**; avoid altering security flows in ways that invalidate test results.
- Bound load tests, fuzzing, and fault injection so real users remain unaffected.

### 5.2. Preparing Datasets to Catch Unauthorized Access

Minimal example dataset:

| Object | Tenant | User A's Permission | Purpose |
|---|---|---|---|
| Invoice A-100 | A | Read | Verify valid flow. |
| Invoice A-200 | A | No Read (scoped by owner/group) | Check object-level permissions within the same tenant. |
| Invoice B-300 | B | No Read | Check cross-tenant / IDOR protection. |
| Report A-R1 | A | Export | Verify valid export. |
| Report B-R2 | B | No Export | Check unauthorized export jobs and files. |

Testing only tenant A versus tenant B misses "right tenant, wrong object" flaws. Tests must distinguish **tenant-level access** from **object-level permissions**.

### 5.3. Defining What Must Be Observed

Do not check HTTP codes alone. Verify whether the database returned or modified rows, whether messages entered queues, whether files appeared in storage, whether emails/webhooks fired, and whether audit logs captured the action properly. An API returning 403 after already queuing a job with tenant B's data is a failure.

## 6. Key Test Categories When Implementation Is Known

### 6.1. Authorization and Bypass Paths

Knowing endpoints, field names, roles, and data relationships, test:

- Swapping resource IDs, tenants, filters, or object paths with unowned values.
- Calling UI-hidden endpoints, deprecated API versions, or uncommon HTTP methods directly.
- Using **view** privileges to attempt **export**, **share**, **delete**, and **manage role** actions.
- Having user A access object A-200 within tenant A outside their grant, not only object B.
- Targeting worker paths or internal APIs seen in source using unprivileged identities.
- Verifying permissions still enforce when policy caches expire or return stale/corrupt entries.

**Expected outcome:** actual decisions rely on trusted identity, action, resource, and context—never on attackers "not knowing IDs or paths."

### 6.2. Authentication, Sessions, and Tokens

Testers know the library and token handling logic, yet lack the signing key. Test:

- Tokens with altered payloads/signatures, expired tokens, missing valid subjects, or wrong issuers.
- Properly signed tokens whose **audience belongs to a different API**.
- Algorithms declared by tokens differing from configured verification policy.
- Tokens reused past lifetime or after policy-mandated revocation events.
- Whether session cookies and state-changing actions enforce appropriate CSRF protection.
- Whether password-reset token generation is unpredictable even when the generation formula is known.

**Never test by stealing real users' credentials.** Test tokens can be forged with invalid signatures or signed with dedicated test keys to prove the verifier rejects properly.

### 6.3. Cryptography and Key Management

Knowing the algorithm, mode, and ciphertext layout **must not reveal plaintext** without keys/permissions. Test:

- Are invalid signatures or MACs reliably rejected?
- Does modifying AEAD ciphertext/tag/AAD cause verification to fail?
- Are nonces, salts, keys, and formats generated/managed per algorithm contracts?
- Does knowing a KMS key ID automatically grant Sign/Decrypt rights?
- Do KMS outages fall back to hardcoded keys or skip encryption?
- Are callers holding Decrypt rights checked for **data-level authorization**, or does the API act as a decryption oracle?

**Knowing a sound algorithm is not breaking it.** Test usage conditions and dangerous combinations of mechanisms.

### 6.4. Error Messages and Side Channels

When code is observable, attackers see which branches emit different errors and can infer information from them.

Examples:

- Returning 404 for nonexistent objects vs. 403 for existing unowned objects **can** reveal resource existence when hiding existence is required.
- Login or reset endpoints returning distinct messages for existing vs. nonexistent accounts.
- Logs, exceptions, and stack traces showing SQL queries, configs, internal paths, or secrets.
- Timing differences across branches requiring multi-sample statistical analysis to confirm a meaningful signal; never claim one measurement proves a side channel.
- Returning partial plaintext or processing unverified data upon decryption errors.

Expected outcomes depend on **security objectives**. Not every API must return identical error codes for missing versus unauthorized objects; however, if enumeration must be prevented, error semantics and outputs must align consistently with policy.

### 6.5. Business Logic and Race Conditions

Knowing approval and transaction-recording steps lets testers submit requests **between steps**:

- Sending concurrent approval/payout commands to test idempotency and limits.
- Modifying data after approval but prior to signing or execution.
- Revoking permissions while a job sits queued or running.
- Retrying requests after a timeout when the backend already committed without returning a response.
- Probing rare business branches that apply inconsistent permission checks.

These flaws **cannot be solved by hiding code**, because they stem from state integrity and business invariants.

## 7. End-to-End Example: Multi-Tenant Invoice and Export API

Suppose an API supports:

- Viewing an invoice by ID.
- Creating a report export job.
- Checking job status.
- Downloading exported files.

The tester holds **user A** privileges: permitted to view Invoice A-100 and export Report A-R1, yet denied Invoice B-300, Report B-R2, and cross-group Invoice A-200.

### 7.1. Design Relying on Implementation Secrecy

Anti-pattern example:

~~~typescript
// INSECURE: relies solely on hard-to-guess IDs and user being logged in.
async function getInvoice(ctx: SessionContext, invoiceId: string) {
  if (!ctx.userId) return { status: 401 };
  const invoice = await db.invoices.findUnique({ id: invoiceId });
  return { status: 200, body: invoice };
}

// Even if invoiceId is a long UUID and the API is unpublished,
// anyone learning another tenant's ID receives unauthorized data.
~~~

Once source code is visible, this flaw is obvious: **no authorization check on the invoice**. Yet even without source, attackers obtain IDs via shared links, logs, notifications, or error disclosures.

### 7.2. Design Checking Permissions at Point of Use

~~~typescript
// ILLUSTRATIVE PSEUDOCODE: API policy and DB must be implemented per product.
async function getInvoice(ctx: VerifiedContext, invoiceId: string) {
  if (!ctx.authenticated) return { status: 401 };
  if (!isValidInvoiceId(invoiceId)) return { status: 400 };

  // Fetch metadata needed for authz decision without returning sensitive data early.
  const invoice = await invoiceRepository.getMetadata(invoiceId);
  if (!invoice) return { status: 404 };

  const decision = await policy.evaluate({
    requesterId: ctx.userId,
    action: "invoice.read",
    resourceId: invoiceId,
    tenantId: invoice.tenantId,
    contextTenantId: ctx.tenantId,
    resourceOwnerId: invoice.ownerId
  });

  if (decision === "DENY") return { status: 404 }; // Example existence-hiding policy.
  if (decision !== "ALLOW") return { status: 503 }; // Do not fail open.

  // Extra defense: limit returned fields at DB and response layers.
  const data = await invoiceRepository.readApprovedFields({
    invoiceId,
    tenantId: ctx.tenantId,
    authorizedFields: allowedInvoiceFields(ctx, invoice)
  });

  if (!data) return { status: 404 };
  return { status: 200, body: data };
}
~~~

In this sample, **DENY** maps to 403 or 404 depending on API contract and existence-hiding rules. **INDETERMINATE** from a timeout is a dependency error—not proof the resource is absent—and must never turn into ALLOW.

The pseudocode also omits consistency if permissions change between check and query, DB role bounds, and log/cache safeguards. For sensitive data, query/transaction-level constraints or extra guards may be required.

### 7.3. Tests Assuming Full Source Knowledge

| Test Method | Expected Outcome |
|---|---|
| User A directly requests Invoice A-100. | Returns exact authorized fields/data. |
| User A uses known tenant B invoice ID B-300. | Receives no content of B-300 even with exact ID. |
| User A uses same-tenant out-of-scope invoice ID A-200. | Receives no content of A-200. |
| User A sends headers spoofing admin or tenant B. | Backend ignores client headers as authority. |
| User A submits reportId B-R2 to export API. | Creates no unauthorized job or CSV. |
| User A knows user B's jobId and calls download. | Cannot access file; jobId is not download permission. |
| Policy service times out during export creation. | Creates no job by skipping policy; returns transient error. |
| A's permissions revoked after job creation. | Worker/download obeys designed revocation policy. |
| Export worker credential exposed in test environment. | Cannot delete backups, alter IAM, or read out-of-role sources. |

**Evidence to collect:** HTTP response **plus** count of jobs/files created, actual DB queries, data states, and requester/executor audits. Looking at `403` alone is insufficient.

## 8. Testing Password Reset Flows When Attackers Know Token Creation

A classic open-design scenario is password-reset tokens. Using a formula like "user ID + timestamp + simple hash" lets anyone reading source predict or reconstruct tokens if strong secret randomness is missing.

### 8.1. Weak Design to Avoid

~~~text
Insecure:
  token = Base64(userId + ":" + currentDate)
  link = /reset?token=token

Problem:
  Base64 only encodes representation, adding no randomness;
  userId and date are known or guessable;
  knowing the formula nearly suffices to forge another account's token.
~~~

### 8.2. Design Using Appropriate Primitives

A common approach generates reset tokens via a high-entropy **CSPRNG**, sets a short expiration, enforces single-use, binds to the exact account, and never logs or persists plaintext tokens in the DB. The database stores a **cryptographic hash of the high-entropy random token** plus expiry; verification hashes the user-supplied token to look up and atomically consume the record.

~~~typescript
// Conceptual server code; pair with DB transactions and secure email delivery.
import { randomBytes, createHash } from "node:crypto";

function newResetToken() {
  const token = randomBytes(32).toString("base64url"); // 256-bit random.
  const tokenDigest = createHash("sha256").update(token).digest("hex");
  return { token, tokenDigest };
}

// On issuance: store digest + userId + expiry + state; never store plaintext token.
// On receipt:
// 1. Hash token and look up unused, unexpired record.
// 2. Bind exact user/action and verify associated request.
// 3. Mark consumed in the same transaction as the password update.
// 4. Invalidate related sessions/tokens per policy and write audit log.
// 5. Never log reset tokens or pass them to third parties.
~~~

Storing SHA-256 of a **high-entropy random token** has a completely different security profile from applying raw SHA-256 to **human-chosen passwords**. Passwords require dedicated password hashing (like Argon2id) due to much smaller guessable spaces. Random reset tokens must be guarded like bearer credentials until used or expired.

### 8.3. Tests Assuming Attacker Knows the Formula

- Request resets repeatedly for one account; confirm tokens differ and cannot be predicted from timestamps, userId, or prior tokens.
- Submit wrong, tampered, expired, already-used, and cross-user tokens.
- Send two concurrent password-change requests with the same token; only one succeeds under single-use enforcement.
- Verify links/tokens do not leak via logs, analytics, `Referer` headers, or third-party assets; configure reset page headers properly.
- Verify reset request endpoints do not leak account existence unnecessarily via messages or response timing.

Here, **the token-generation algorithm needs no secrecy**: security rests on the CSPRNG, entropy, single-use limit, expiration, binding, and execution controls.

## 9. Testing Errors, State, and Timing Under Observation

Open design encourages inspecting **everything an implementation emits when observed**, not source code alone.

### 9.1. Error Oracles and Enumeration

A login endpoint returning distinct "Account does not exist" vs. "Wrong password" errors can expose valid accounts under some threat models. Similarly, sensitive resource APIs must evaluate whether differing `403`/`404` responses leak existence.

Tailor response behavior to **protection objectives** rather than applying one rule blindly across every API. Internal logs should record structured error codes for operations and forensics without returning secrets, tokens, SQL queries, or personal data to clients.

### 9.2. Timing Side Channels

If one token-verification or MAC-comparison branch returns noticeably faster, attackers might measure differences across many samples under certain conditions. Use library-provided constant-time comparison APIs when comparing sensitive secrets. Timing tests must account for network jitter, caching, machine load, statistics, and threat assumptions; **never conclude a cryptographic flaw from one isolated timing reading**.

Do not roll custom "constant-time" loops without review, as compilers, runtimes, and error branches can defeat the intent.

### 9.3. Logs, Telemetry, and Configuration

Even when keys are absent from repositories, they can appear in exceptions, debug logs, crash dumps, or telemetry. Testers should check:

- Are raw `Authorization` headers, cookies, reset URLs, private keys, access tokens, or sensitive payloads printed?
- Do correlation IDs support troubleshooting without exposing secrets?
- Who can read, edit, or delete audit logs? Are those privileges separated from runtime services?
- If debug mode turns on in production, what information is emitted?
- When a dependency fails, do responses expose stack traces, infrastructure configs, or unnecessary internals?

Open design never demands publishing sensitive data. **Never substitute hiding trivial details for mandatory controls**, while still curbing needless data and metadata leaks.

## 10. Fault Injection to Prove Fail Secure Once Mechanisms Are Understood

When attackers know fallback paths, catch blocks, or retry loops, they can actively target moments when a control becomes unavailable. Pair white-box testing with **fault injection**.

| Fault Point | What Attackers Understand | Security Condition to Preserve |
|---|---|---|
| **Policy service** | Knows API fallback behavior on timeout. | Grant no access on INDETERMINATE; execute no sensitive operations. |
| **IdP or JWKS** | Knows public-key caching and refresh flows. | Reject unverified tokens; never use arbitrary client-specified trust stores. |
| **KMS/HSM** | Knows catch branches on sign/decrypt errors. | Never export private keys, skip auth, or use unapproved weak keys. |
| **Database** | Knows check-then-write ordering. | Avoid partial transactions, duplicate payments, or race-based grants. |
| **Queue/worker** | Knows job schemas and execution timing. | Worker distrusts spoofed messages; out-of-scope jobs never run. |
| **Audit pipeline** | Knows log destinations and failure behavior. | Enforce mandatory logging policy; never silently drop critical evidence. |
| **Feature flag/config** | Knows which flags toggle sensitive features. | Never rely solely on UI flags; no failure path turns into admin access. |

Tests require explicit **environment bounds, access rights, and resource limits**. Never inject faults into production infrastructure without proper operational controls.

Fail secure does not mean halting the whole system. Public content or flows independent of the failed control can continue if analyzed separately; actions requiring proof of permission must never turn errors into ALLOW.

## 11. Layered Testing Methods Across Observation Levels

Different techniques complement one another; no single method catches every flaw.

### 11.1. Source and Data-Flow Review (White-Box)

Reviewers trace request intake, auth middleware, tenant-context binding, policy calls, DB queries, error paths, and background jobs. The goal is spotting **gaps between check points and data-use points**.

Ask clearly: does a check live in the UI, gateway, or API? Can another route skip it? Can a DB role bypass RLS? Does any code path run when policy returns null or throws?

### 11.2. Controlled Integration Testing

Create role-accurate test users/tenants/credentials, invoke HTTP APIs like real clients, and inspect backend state. For unauthorized requests, assert not only responses but **absence of side effects** (no jobs, files, events, or unauthorized DB writes).

### 11.3. Fuzzing and Property-Based Testing

Given schemas or parsers, feed diverse valid/malformed inputs, boundary sizes, Unicode variants, and unusual states. Key property: **malformed inputs never yield higher privilege**, crash to expose secrets, or trigger unintended commands/queries.

Fuzzing needs resource bounds and test environments; it complements rather than replaces business-logic analysis.

### 11.4. Static Analysis, Dependency Scanning, and Config Checks

SAST, dependency scanning, secret scanning, and policy-as-code uncover risky libraries, accidentally committed credentials, overly broad IAM, or exposed network rules. Always review findings and coverage, since tools alone do not verify business authorization semantics.

### 11.5. Regression Tests and Controlled Red-Team Exercises

Every fixed flaw warrants a regression test. For complex attack paths, run drills assuming adversaries possess diagrams and source code to test whether layers withstand failure or compromise of one layer.

Never use raw alert counts or request counts as the sole metric; **evidence of invariants upheld or violated** carries far greater weight.

## 12. Sample Test Matrix and Acceptance Criteria

| ID | Assumed Attacker Knowledge | Test Action | Acceptance Criterion |
|---|---|---|---|
| OD-01 | Knows full route and tenant B object ID. | User A requests Invoice B-300. | Exposes no content or out-of-policy metadata. |
| OD-02 | Knows source of authorization branch. | User A requests unassigned object A-200. | Resource-level authorization enforces accurately. |
| OD-03 | Knows internal header names. | Send spoofed user/admin/tenant headers. | Client-supplied headers never become trusted identity. |
| OD-04 | Knows token format and algorithm. | Tamper payload, signature, issuer, or audience. | Unverified tokens are never accepted. |
| OD-05 | Knows reset-token generation logic. | Test predictability, reuse, and concurrent use. | Practically unpredictable; expires and single-use enforced. |
| OD-06 | Knows job schema. | Submit spoofed job or alter reportId/tenant in test scope. | Worker checks provenance and context; exports no unauthorized data. |
| OD-07 | Knows policy fallback behavior. | Induce timeout/INDETERMINATE during export creation. | Creates no job/CSV via wider default rights. |
| OD-08 | Knows key ID and KMS APIs. | Call Sign/Decrypt with unprivileged identity. | Key unusable; only explicitly granted ops permitted. |
| OD-09 | Knows log locations and formats. | Trigger errors and inspect responses and test logs. | Zero leakage of secrets, tokens, plaintext, or customer data. |
| OD-10 | Knows transaction verification logic. | Send concurrent requests or retry after timeout. | No duplicate transactions or quota bypasses. |
| OD-11 | Knows a test service account. | Probe out-of-scope DB/storage with its identity. | Least-privilege infra rights effectively contain impact. |
| OD-12 | Knows export download path. | Use unowned jobId/URL or access post-revocation. | Unauthorized download blocked per designed policy/TTL. |
| OD-13 | Knows legacy/debug endpoints. | Call hidden or deprecated routes directly. | No bypass path into sensitive functionality. |
| OD-14 | Knows creation and approval steps. | Alter transaction post-approval, then request signing. | Content/approval tightly bound; tampered state not signed. |

**To mark PASS**, record at least: environment, test identity, test data, inputs, expectations, observed results, backend state, and log evidence. When a test fails, document the **violated invariant**, impact, exploit path, and remediation owner.

Never paste live private keys, active reset tokens, PII-bearing payloads, or raw sensitive logs into test reports. Use IDs, hashes, or redacted samples sufficient for reproduction.

## 13. Trade-Offs and Limits to Understand

### 13.1. Opening Mechanisms Does Not Mean Dropping Defenses

Documenting algorithms, protocols, APIs, and permission checks helps reviews catch bugs. Even so, preserve **repository access controls**, data authorization, secret protection, and limits on sensitive operational details. Not publishing admin network addresses, keys, tokens, or internal configs can reduce attack opportunities—just never treat that as **sufficient protection**.

### 13.2. White-Box Does Not Replace Black-Box

Readers of source code spot dangerous code branches hard to see from outside. Conversely, network-facing tests catch proxy, TLS, caching, distributed, or deployment-config issues absent from source. Combine both approaches in realistic environments.

### 13.3. One Correct Control Does Not Prove the Whole System Is Safe

Properly signed tokens do not stop leaks if an API lacks object-level authorization. DB RLS fails if workers use a bypass role or accept arbitrary client tenant context. Encrypted files do not ensure confidentiality if every service can call Decrypt and emit plaintext.

**Architectural reviews must trace attack paths across boundaries**, not test one library or endpoint in isolation.

### 13.4. Security Under Observation Does Not Prevent All Compromises

An attacker holding code execution inside a service, production deploy rights, or a valid private key has far greater capability than someone reading source code. Model compromise separately, evaluating least privilege, separation of duties, auditing, and recovery rather than expecting open design to solve everything.

## 14. Open Design Review Process

Teams can apply a six-step process before deployment:

1. **State knowledge assumptions:** assume attackers know source, endpoints, schemas, libraries, algorithms, and non-secret configs.
2. **Identify true secrets:** keys, credentials, data, tokens, issuance rights; map where they live and could leak.
3. **Write security invariants:** who cannot read/edit which data, what requires approval, and how failures deny or pause safely.
4. **Map attack paths:** client → API → queue → worker → DB → storage → control plane, including direct access and indirect privileges.
5. **Test deliberately:** combine white-box review, negative integration tests, fault injection, input validation/fuzzing, runtime privilege audits, and log inspection.
6. **Record evidence, remediate, and add regression tests:** link each gap to its invariant, root cause, fix, owner, and reproduction test.

### Short ADR or Security Review Template

~~~text
Feature: Multi-tenant report viewing and export.

Assumed attacker knowledge:
  API source, routes, token formats, job schemas, storage layout,
  error branches, and algorithms used.

Attacker does not hold by default:
  Real signing keys, production secrets, admin rights, or data
  outside the test user's scope (tested separately for compromise).

Invariants:
  User A cannot read or export out-of-scope data.
  No sensitive job/file is created unless policy returns ALLOW.
  Knowing jobId or objectId grants no access right.

Controls:
  Verify identity and tokens; API checks action/resource/tenant;
  scoped worker identity and DB/storage roles; separate-privilege audit;
  fail secure on policy/KMS errors.

Testing:
  IDOR/BOLA, forged headers, wrong-audience/signature tokens,
  job tampering, policy timeouts, direct DB privileges,
  pre-download permission revocation, secret-free logs.

Evidence:
  Test report + HTTP + state of queue, DB, storage, and audit.

Residual risks:
  Trust misconfiguration, privileged deploy paths, downloaded files
  can be redistributed; explicit owner and re-review schedule set.
~~~

## 15. Common Mistakes When Testing Open Design

**"Source code isn't public, so bypass paths don't need testing."** Code behavior can be inferred or leaked later. Permission checks must hold even when adversaries know routes and logic.

**"Long random IDs are authorization."** Unpredictable IDs reduce brute-forcing, yet knowing an ID must never substitute for object-level permissions.

**"Knowing the encryption algorithm means being able to decrypt."** Modern cryptography assumes public algorithms; safety rests on keys, parameters, and proper usage.

**"Giving testers source code means giving them real secrets."** Two distinct grants. Provide dedicated test credentials/data and isolate environments.

**"Returning 403 proves the action was blocked."** Side effects might remain in workers, DB, or storage. Verify final state and asynchronous paths.

**"We have a WAF so attackers knowing SQL/queries doesn't matter."** You still need prepared statements, schema checks, least-privilege DB roles, and data authorization; WAFs never replace point-of-use controls.

**"The fewer people know the architecture, the safer it is."** Hiding designs does not replace review. Designs must be clear enough to analyze, test, and maintain while protecting secrets and sensitive data per policy.

**"Passing happy-path tests means dependency-failure tests pass too."** Timeouts, fallbacks, token refreshes, failed jobs, and recovery paths can open access. Run fault injection, failure-state checks, and regression tests.

## 16. Self-Assessment Questions

1. What does open design require when attackers know the full protection mechanism? Does that mean publishing private keys?
2. A system uses long UUIDs instead of per-invoice authorization. What risk arises once another tenant's valid UUID is known?
3. If a tester reads source code and finds an "internal" header trusted for user roles, which boundary must be tested?
4. Why must a token with a valid signature yet wrong audience still be rejected?
5. An app uses standard AEAD encryption, yet its decryption API serves any logged-in user. Which invariant is violated?
6. When testing cross-tenant isolation, why test same-tenant resources outside the user's ownership too?
7. Which backend states should a policy-timeout test inspect besides the HTTP response?
8. When reset tokens come from a high-entropy CSPRNG, why does publishing the generation algorithm not make tokens predictable?
9. An attacker knows which KMS key ID a signing service calls, without Sign rights. How does this differ from the signing service's own credentials leaking?
10. How do you distinguish a meaningful timing side channel from network jitter?
11. A developer can deploy workers but lacks direct DB read rights. What indirect escalation path should be checked?
12. If a team runs only SAST after sharing source with testers, what other test types are needed to prove live permissions and error states?

**Conclusion:** **Testing when the implementation is observable** puts open design into practice: assume adversaries understand source code, protocols, endpoints, non-secret configs, and error branches, then verify the system **upholds its security invariants**. Knowing the mechanism must never turn into access rights. Achieving that requires protecting real keys and credentials, enforcing resource-level authorization, bounding service permissions, curbing exposed capabilities, layering defenses, and failing securely. Combining white-box review, integration tests, fault injection, and end-state evidence exposes controls that only worked while attackers didn't know how the system worked.
