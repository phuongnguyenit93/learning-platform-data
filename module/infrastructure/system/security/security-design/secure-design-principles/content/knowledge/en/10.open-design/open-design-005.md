# Reducing Security by Obscurity

A development team builds a customer-data export feature. They place the API at `/private/x9Z8K-export`, omit any UI links, and write no public documentation. The team assumes outsiders will never guess the URL, so per-user permission checks can wait. Later, the path appears in logs, operational docs, or an older app release. Anyone who knows the URL can now call the API.

The mistake here is not picking a hard-to-guess path. The mistake is **using unpredictability as an excuse to skip essential security controls**.

In the **Open design** chapter, **Reducing security by obscurity** targets a foundational requirement of secure design: **the system must still protect assets when an attacker understands how it works, knows endpoint names, sees data formats, or reads non-secret design details**. What may stay hidden are *intentional secrets* such as encryption keys, access tokens, and credentials managed under explicit lifecycles and policies—not vague assumptions that "nobody probably knows this path."

This principle works alongside **least privilege, secure defaults, defense in depth, fail-secure error handling, explicit trust boundaries**, and **attack surface reduction**. When reviewing an architecture before deployment, we must distinguish which mechanism genuinely stops unauthorized behavior and which merely makes it harder to notice.

## 1. What Is Security by Obscurity?

**Security by obscurity** is relying on how a system operates **remaining unknown** to avoid attacks. Those details might include URLs, network ports, API names, file layouts, custom rules, endpoint call sequences, or library behavior.

Common examples:

- Hiding an admin endpoint under an unusual URL with no authorization check.
- Allowing data retrieval if a request carries a fixed "secret" header that can leak or be copied.
- Believing long, hard-to-guess resource IDs prevent users from accessing other people's records.
- Writing a custom encryption algorithm on the assumption nobody knows it, so data stays safe.
- Changing service ports or leaving an API undocumented while skipping authentication, TLS, or network limits.
- Hiding detailed error messages from users while still allowing the dangerous operation to proceed.

If someone discovers the hidden detail, **what protection remains?** If the answer is "nothing," the design relies dangerously on obscurity.

### Three Concepts to Keep Distinct

| Concept | Purpose | Example | Can It Replace Authorization? |
| --- | --- | --- | --- |
| **Hiding implementation details** | Curb unnecessary exposure or reduce noise | Omitting stack traces, omitting version banners on public pages | **No** |
| **Using managed secrets** | Prove credential ownership or protect data cryptographically | Private keys, high-entropy session tokens, individually provisioned API keys | Can be part of authN/authZ, yet still needs scoping and appropriate policy |
| **Relying on design secrecy** | Assume adversaries do not know how the system works | "Only those who know this URL can export all data" | **No** — once the detail leaks, control is lost |

"Reducing security by obscurity" must not be misread as **publishing everything**. Legitimate secrets need protection, and sensitive operational details such as keys, production configs, detailed internal network maps, or privilege-recovery playbooks need not be published. The crux is **security must never depend on non-credential details remaining undiscovered forever**.

## 2. Open Design and Kerckhoffs's Mindset

In cryptography, a well-known principle states: **a cryptosystem must remain secure even if its method of operation is known, provided the secret key remains protected**. This is commonly called *Kerckhoffs's principle*.

At the application architecture level, this translates into a practical rule:

> Assume an attacker knows the flow diagrams, API conventions, role names, request formats, permission-checking logic, and how data is stored; the system must still deny unauthorized actions.

This mindset does not force publishing every design doc. It demands that **security conditions be explainable and verifiable without invoking the attacker's ignorance**.

A design is generally stronger when:

1. Authentication, authorization, and cryptography rely on well-understood, broadly evaluated principles.
2. **Allow/deny** decisions can be expressed in terms of subject, action, resource, and context.
3. **True secrets** are managed independently from program logic: generated with sufficient randomness, stored safely, rotated, and revoked.
4. Maintainers, reviewers, and testers can understand security assumptions, spot edge cases, and verify trust boundaries.

### "Open Design" Does Not Mean "Open Source"

A closed-source product can adhere to open design if its architecture does not depend on hiding the source code. Conversely, an open-source project is not automatically secure: overly broad permissions, misconfigurations, or poor key management still cause vulnerabilities.

Publishing protocol specs, user docs, or source code enables independent inspection, yet is **insufficient proof** that a system is secure. Real assurance still requires threat modeling, testing, authorization, and sound operations.

## 3. Why Obscurity Is Not a Trust Boundary

Suppose a service returns data whenever a request carries `X-Trusted-Client: yes`. If that header arrives from the Internet, senders can forge it themselves; it proves neither identity nor permission.

Similarly:

- A **hidden URL** does not prove the caller is an administrator.
- An **internal IP** does not prove a process is allowed to read all data; internal hosts can be compromised.
- A **hard-to-guess subdomain** does not prove a connection is authorized.
- An **unpredictable UUID** may slow down ID enumeration, yet does not prove the caller may read a given record.
- An **obfuscated mobile app** is not a completely safe place for long-lived secret keys; client code owned by users can be reverse-engineered.
- A **proprietary protocol** does not guarantee confidentiality or data integrity.

Those signals may act as **supporting data**, never as replacements for verifying identity and permissions at trusted enforcement points.

### Boundary Diagram

```mermaid
flowchart LR
    C[Untrusted client / outsider] -->|Untrusted URL, headers, IDs| E[Edge / API Gateway]
    E --> S[Business service]
    S --> P{Policy: actor + action + resource}
    P -->|Deny / Unknown| X[Reject, no side effects]
    P -->|Allow| D[(Permission-scoped data)]
    K[Trusted identity / key service] -->|Verified proof| S
```

What needs protecting is **the decision inside the service and data layer**, not keeping a route secret before requests reach the gateway. The edge can block anomalous traffic, verify tokens, or throttle connections; the service must still check resource-appropriate permissions, and the data layer must bound workload privileges.

## 4. Example 1: Admin Endpoint with a Secret Name

### 4.1. Anti-Pattern: A "Private" URL Is the Permit Condition

```ts
// Intentionally insecure example — do not use in production.
app.post("/manage/9f6b2c42/rebuild-index", async (_req, res) => {
  await searchAdmin.rebuildAllIndexes();
  res.sendStatus(204);
});
```

If this function can alter or delete data, the sole barrier stopping outsiders from calling it is **not knowing the path**. Once the URL leaks in logs, browser history, docs, client code, or internal notes, protection vanishes.

Changing the URL to a longer string does not fix the root cause; strings can be copied or leaked in the exact same places.

### 4.2. Redesign: Permissions Enforced Independently of the URL

```ts
// Illustrative pseudocode: authn, authz, and audit must be truly implemented.
app.post("/admin/search/rebuild-index", async (req, res) => {
  const actor = await requireVerifiedPrincipal(req);

  if (!actor) return res.sendStatus(401);

  const permitted = await authorization.can({
    actor,
    action: "search.index.rebuild",
    resource: { type: "search-index", scope: "tenant" },
    context: { tenantId: actor.tenantId }
  });

  if (permitted !== true) {
    return res.sendStatus(403);
  }

  // Protected handler must use bounded workload privileges,
  // log audit events per policy, and guard against unintended duplicate runs.
  const operation = await searchAdmin.requestRebuild({
    tenantId: actor.tenantId,
    requestedBy: actor.id
  });

  return res.status(202).json({ operationId: operation.id });
});
```

In this design:

- Whether the route name is public or known **does not alter who is allowed to call it**.
- Identity is verified; `actor` is never taken from a role header supplied by the client.
- Permission `search.index.rebuild` is checked against the **exact scope**. A tenant administrator does not automatically hold rights to rebuild indexes across all tenants.
- Resource-intensive actions require rate limits, duplicate-execution guards, auditing, and appropriately scoped workload privileges.
- If the authorization component cannot determine an outcome, the system **does not execute** the task.

You can further restrict the endpoint via an administrative network or VPN, stronger authentication, rate limiting, and approved operational tooling. That is **defense in depth**, not a substitute for authorization.

### 4.3. Lessons from the Comparison

| Criterion | Relying Only on a Secret URL | Open Design Approach |
| --- | --- | --- |
| When the URL leaks | Anyone knowing the URL can trigger the action | The URL is not proof of permission |
| Per-user and per-resource authz | None | Evaluates principal, action, resource, and policy |
| Revoking one person's access | Must change the URL or lock the feature for everyone | Revoke that person's credential or role |
| Auditing | Hard to tell who acted | Ties requests to a verified identity |
| When policy errors | No underlying condition left to protect | Fails closed safely |
| Residual risk | URL exposure is a critical incident | Still must protect credentials, authz logic, and bypass paths |

## 5. Example 2: Hard-to-Guess IDs Do Not Replace Resource Authorization

A profile-reading API exposes `GET /documents/:id`. Every document has a long random ID. The team assumes users cannot guess another document's ID, so they skip owner and tenant checks.

This situation can lead to **Broken Object Level Authorization (BOLA/IDOR)**: once a valid ID is shared, logged, or leaked via referrers, history, or another source, callers can view out-of-scope documents.

**Wrong:**

```ts
// Wrong: a random ID is not an access license.
async function getDocument(req, res) {
  const doc = await documents.findById(req.params.id);
  if (!doc) return res.sendStatus(404);
  return res.json(doc);
}
```

**Better design:**

```ts
async function getDocument(req, res) {
  const actor = await requireVerifiedPrincipal(req);
  if (!actor) return res.sendStatus(401);

  // Query scoped by tenant verified from server-side identity.
  const doc = await documents.findInTenant(
    req.params.id, actor.tenantId
  );
  if (!doc) return res.sendStatus(404);

  const permitted = await authorization.can({
    actor, action: "document.read", resource: doc
  });
  if (permitted !== true) return res.sendStatus(404);

  return res.json(documentPresenter.allowedFields(doc, actor));
}
```

**Note:** returning `404` on denial can be chosen to avoid revealing record existence; apply a consistent policy. Authorization must also be checked on **exports, previews, attachment downloads, background jobs, caches, and object storage**—not only in the illustrative handler.

### When Do Unpredictable IDs Still Add Value?

Non-sequential, hard-to-guess IDs help prevent **bulk resource enumeration by incrementing IDs**. This is a useful extra layer, especially if sequential IDs previously leaked object counts. Yet it never removes the need for permission checks.

On the other hand, a **capability URL** or share link carrying a strong random token is an intentional delegation model: possessing the token can serve as proof of **the permission granted through that token**. When using this pattern, the token must be treated as a **credential** and managed accordingly: narrow scope, reasonable expiration, revocation support where needed, high entropy, protection from logs or referrers, and avoidance for data whose policy forbids bearer-style sharing. This differs fundamentally from assuming "nobody knows the ID."

## 6. Example 3: Cryptography Needs Secret Keys, Not Secret Algorithms

A system builds a custom encryption format by swapping byte order, substituting characters, and appending a string known only to the dev team. They assume attackers cannot decrypt without knowing the scrambling rules.

This is a **design-level failure**. An unreviewed scheme can suffer severe flaws in confidentiality, integrity, nonce handling, key usage, or anti-forgery. Hiding how it works does not supply these cryptographic properties.

A better approach:

1. Select standardized cryptographic mechanisms and reputable libraries matching the threat model and product needs.
2. Use **authenticated encryption (AEAD)** or integrity-protected schemes whenever encrypted data must resist tampering.
3. Generate and manage keys per security requirements; keep keys separate from source code, public configs, and application images.
4. Define key-usage permissions, lifecycles, rotation, backups, and recovery plans; avoid sharing one credential across all tenants and environments unnecessarily.
5. Verify behavior when ciphertext authentication fails: never decrypt or process it further as valid data.

A conceptual API contract:

```text
encrypt(data, keyReference, authenticatedContext) -> ciphertext
decrypt(ciphertext, keyReference, authenticatedContext) -> plaintext | error

Security comes from:
  vetted cryptography + managed secret keys
  + proper nonce/IV rules + authentication tag checks + key-usage permissions

NOT from:
  "outsiders don't know our format or how we scramble data"
```

Never implement your own cipher or attempt "enhanced encryption" via secret transforms. Nor should you think using a popular algorithm alone suffices: **a key sitting in a repository or overly broad KMS rights still breaks security**.

## 7. Separating Publishable Details from Secrets That Need Protection

A common question: "If we don't rely on obscurity, must we make the system public?" The answer is no. Apply **information classification** by role.

| Information | Handling Principle | Rationale |
| --- | --- | --- |
| Cryptographic algorithms, protocols, and design-level authorization rules | Independently inspectable; must not require secrecy to be safe | Enables scrutiny and correctness verification |
| API documentation for authorized consumers | Clearly describe contracts, errors, limits, and auth schemes | Helps clients integrate cleanly and avoids misuse paths |
| List of public endpoints | Never treat names/paths as credentials | Knowing a URL must not imply permission |
| Access tokens, session secrets, private keys, API keys | Protect as credentials; restrict access, rotate, revoke | Exposure can grant unauthorized access |
| Detailed production network maps, credential locations | Share on need-to-know basis, never broadcast unconditionally | Could aid attacks or expose operational data |
| Error details / stack traces | Minimal public details; controlled internal logs | Prevents leaking secrets or sensitive data |
| Enforcement policy configurations | Reviewable by authorized staff; protect integrity and change control | Must not depend on outsiders not knowing the policy |
| Unpatched vulnerability reports | Coordinated intake, triage, and disclosure workflow | Avoids needlessly exposing active risks |

**Open design targets the soundness of mechanisms**, not disclosing operational secrets. Withholding sensitive logs, secrets, internal addresses, or harmful details is good security practice, provided the system **never makes that concealment its sole control**.

## 8. Evaluating Trust Boundaries After Removing Obscurity

Instead of asking "will outsiders know the call path?", determine **what actors can genuinely reach** and **where each step obtains its authorization decision**.

### Step 1 — Identify Critical Assets and Actions

For example:

- Assets: invoices, user accounts, financial reports, tokens, secret keys.
- Actions: read, export, delete, assign roles, run jobs, modify configurations.
- Subjects: users, tenant admins, services, workers, integration partners.

### Step 2 — Map Data Flows and Trust Boundaries

```mermaid
flowchart TD
    U[Untrusted client] --> E[Edge: TLS / quota / routing]
    E --> A[Service authenticating principal]
    A --> Z{Authorization: actor + action + resource}
    Z -->|Deny / Unknown| N[Reject]
    Z -->|Allow| B[Business service]
    B --> D[(Least-privilege DB)]
    B --> O[Scoped object storage]
    B --> K[Permission-scoped key service]
    W[Worker / queue] -->|Separate path requiring auth| B
```

At each boundary, examine which data is untrusted:

- Requests can carry forged URLs, tenant IDs, roles, headers, and bodies.
- Tokens may be expired, have wrong issuer/audience, or be revoked depending on the model.
- Background jobs may be triggered from untrusted messages or unauthorized producers.
- Databases and object storage may allow direct read paths bypassing the API.
- Key services and secret managers hold valid credentials, yet call rights must bind to the right workload.

### Step 3 — Apply the "Assume Exposure" Question

For every control, test the hypothesis:

> An attacker already knows routes, resource names, request formats, documented business rules, and component layout. They **lack** valid credentials or required permissions. What stops the unauthorized action?

If a step answers only "nobody knows this name," that is an obscurity dependency to fix. If the answer is "the system verifies the token, checks scope and object policy, and the data layer bounds privileges," those are explicit, testable controls.

### Step 4 — Consider Compromised Credentials

Open design does not assume adversaries can never obtain any secret. Include the scenario of **one compromised credential** to evaluate defense in depth:

- Does the token enforce proper **audience, scope, lifetime**, and revocation?
- Can an API key for service A call administrative APIs on service B?
- If a tenant A account is hijacked, can it read tenant B data?
- Can a compromised service fetch all encryption keys or export every tenant's data?

This is where **least privilege, data isolation, secret management, and auditing** contain damage even after one barrier falls.

## 9. When Is Hiding Information Still Useful?

Do not swing to the extreme of thinking every form of exposure reduction is pointless. Some measures carry **supporting value**, provided they never replace mandatory controls.

### 9.1. Reducing Error Exposure and Fingerprinting

User-facing error responses can return only necessary messages plus a correlation ID, sending stack traces to secure logs. Limiting exposure of software versions, filesystem paths, or internal structures reduces reconnaissance data available to attackers. Nonetheless, unauthorized actions must remain blocked even once those details are known.

### 9.2. Renaming or Restricting Admin Paths

Placing admin endpoints on a dedicated domain/network behind strong authentication and appropriate network policies shrinks the reachable surface. **The real protection lies in access controls and permissions**, not a hard-to-guess domain name. Changing path names may cut down automated scanner noise, yet must never be treated as proof of authorization.

### 9.3. Unpredictable IDs and Temporary Links

Random IDs hinder enumeration. Share links with random tokens can act as valid capabilities if engineered as credentials. In both cases, assess scope, lifecycle, token exposure surfaces, and transferred rights.

### 9.4. Genuine Attack Surface Reduction

Not deploying debug features to production, keeping admin ports off the Internet, and omitting unneeded tools **eliminate exploitation paths** rather than merely hiding them. That is far more effective than leaving dangerous features active and hoping nobody finds them.

**Rule of thumb:** hiding a detail can reduce convenience for adversaries, yet must never justify omitting authentication, authorization, data protection, or network restrictions.

## 10. Anti-Patterns to Examine Carefully During Review

| Statement in Review | Hidden Risk | Replacement Question |
| --- | --- | --- |
| "This endpoint isn't in public docs, so it's safe." | URL can leak or be called directly | Given the endpoint is known, who is authorized to run the action? |
| "Only internal networks can call it, so no auth needed." | An internal host or proxy path can be abused | Where are workload identity and API permissions verified? |
| "IDs are UUIDs so they can't be guessed." | IDs can leak; proves no ownership | Even knowing the ID, is the actor allowed to read this specific object? |
| "The token is a shared secret header for all partners." | One partner leaking the secret compromises everyone | Are credentials per-partner, scoped, time-bound, and revocable? |
| "Encryption is built in-house so it's secure." | Mechanism can be flawed even before disclosure | Are standard crypto, vetted libraries, and proper key management used? |
| "Mobile app is obfuscated; nobody can extract secrets." | Clients can be analyzed or extracted | Must long-lived trusted secrets reside on the client at all? |
| "The WAF blocks unusual requests." | WAFs do not protect full business logic | Does the service block unauthorized actions if the WAF misses one? |
| "If auth fails, allow users holding the special URL." | Fail-open via fallback path | Do we maintain deny-by-default when permissions cannot be verified? |
| "Only admins know how to invoke this endpoint." | Operational knowledge confused with authorization | Is there a verified principal and audited action? |

A strong API key or capability token **can** be a valid authentication/authorization control when designed and governed well. The problem lies in using **static, unscoped, non-expiring strings backed by "nobody knows" assumptions** instead of real controls.

## 11. Process for Remediating a System Dependent on Obscurity

### Step 1 — Inventory "Outsiders Don't Know" Assumptions

Audit design docs, code reviews, route tables, configs, mobile clients, cron jobs, networks, and internal services. Look for statements like:

- "This endpoint is internal-only, so it doesn't check permissions."
- "The API name is very hard to guess."
- "The header is hardcoded in the app, so only real clients send it."
- "Encrypted data has a custom format, so complex key management isn't needed."
- "Users can't guess someone else's ID."
- "Only one partner knows how to call this."

Document each assumption along with the protected asset, exposure risk, owner, and existing protective layers.

### Step 2 — Define Invariants Independent of Secrecy

For example:

> A user in tenant A cannot export private data belonging to tenant B, even knowing every endpoint, ID, and request format.

Or:

> The admin API executes tasks only when a verified principal holds the matching permission on the exact resource; any indeterminate authorization state denies access.

These are **testable criteria** independent of whether an attacker discovers an endpoint.

### Step 3 — Replace Assumptions with Accountable Controls

| Legacy Dependency | Control to Design |
| --- | --- |
| Hidden URL protecting an action | Authentication, action/resource authorization, network restrictions, auditing |
| Unguessable ID restricting reads | Query scoped to verified tenant, object-level authorization |
| Shared secret string inside client | Client-appropriate identity and credentials; scope, expiry, permission limits; keep long-lived trusted secrets off public clients |
| Custom encryption protocol | Vetted cryptographic libraries and mechanisms, key management |
| IP or header checks alone | Origin authentication and workload authorization; network policies as supporting layer |
| Unpublished API documentation | Auth/authz contracts, negative testing, rate limiting, monitoring |
| Obscure debug mode | Omit from production unless needed; if needed, guard with identity, privileges, and isolated ops path |

### Step 4 — Deploy Controls Before Removing Old Paths

For live services, plan for **compatibility and behavioral shifts**. For example, moving an API from a shared secret to per-partner credentials may require key issuance, transition deadlines, caller tracking, and revoking the old string.

Avoid accidentally creating a window where both the legacy and new mechanisms grant unconditional access. Legacy paths need strict deadlines, owners, and compensating controls. For severe risks, consider retiring legacy paths early via formal communication.

### Step 5 — Reduce Attack Surface and Manage Secrets

Remove unneeded routes and debug features, restrict network ingress/egress, revoke shared credentials, scrub secrets from logs and clients, tighten DB/service privileges, and isolate environments. A system incapable of running dangerous unneeded actions is easier to defend than one that keeps them active behind hidden endpoints.

### Step 6 — Test Under the "Design Is Known" Assumption

Simulate an adversary knowing:

- All URLs and HTTP methods.
- Request formats and field names.
- ID structures and state flows.
- Documented roles and business rules.
- Internal APIs or workers reachable from an authorized test vantage point.

Then verify that **without credentials or sufficient permissions**, protected actions cannot run—even through secondary paths.

## 12. Test Matrix and Acceptance Criteria

| Test Case | Expected Outcome |
| --- | --- |
| Outsider knows exact admin URL but lacks token | Admin function does not execute |
| User holds valid token lacking admin permission | Denied, zero side effects |
| User A knows tenant B document ID | Cannot read/export tenant B data |
| Client sends `X-Role: admin` header | Header is never treated as verified identity |
| Internal service calls admin API without scope | Denied even from internal network |
| Expired or wrong-audience token | Rejected per authentication policy |
| Revoked or expired share token | Access via that capability stops |
| WAF lets test request pass through | Service and data layers still block unauthorized action |
| Policy service times out or lacks rule | Does not grant access |
| Encrypted content tampered or unauthenticated | Plaintext not processed as valid |
| Legacy API disabled after migration | No legacy privilege bypass remains |
| Error logs and responses | Never leak tokens, private keys, sensitive data, or excessive operational info |

### Given–When–Then Criteria

```gherkin
Scenario: Knowing admin path is insufficient to execute
  Given the admin endpoint is fully known
  And the client lacks valid identity or permission
  When the client calls the endpoint with a well-formed request
  Then the server rejects the action
  And no administrative changes occur

Scenario: Random ID does not replace ownership rights
  Given user A belongs to tenant A
  And A knows a valid document ID belonging to tenant B
  When A calls the API to read or export that document
  Then the system returns no content belonging to tenant B

Scenario: Internal requests still require authorization
  Given workload X has network connectivity to service Y
  And X lacks scope to invoke Y.admin operations
  When X calls Y's admin API
  Then Y rejects without executing the task

Scenario: Fail securely when permissions cannot be verified
  Given the policy-verification component is unresponsive
  When a request with valid URL and structure calls a sensitive operation
  Then the system disallows the operation
  And the error is recorded per security observability policy
```

Beyond contract HTTP status codes `401`/`403`/`404`, check for **absence of side effects**: no data exported, no state changed, no jobs created, no tokens issued, and no data copies leaked. An API returning an error after executing the dangerous action still fails the criterion.

## 13. Evaluating a Design with an ADR

A concise **Architecture Decision Record (ADR)** on eliminating security by obscurity can include:

1. **Context:** assets and business need, e.g., a partner data-export endpoint.
2. **Old assumption:** partner knows a private URL; no per-partner or data-type checks.
3. **Threats:** URL leakage, partner compromise, client spoofing, or direct calls to internal APIs.
4. **Invariant:** no partner can export data outside approved scope and tenant.
5. **Approach:** per-partner credentials, origin authentication, resource-level policies, quotas, auditing; restricted DB privileges.
6. **Managed secrets:** where tokens are issued, scope, lifecycle, revocation; strictly no admin keys embedded in public apps.
7. **Boundaries and bypass paths:** gateway, service, export worker, object storage, CDN, and data stores.
8. **Error handling:** unverified tokens or policy failures export no data; appropriate error reporting.
9. **Verification:** tests for known endpoints, bad roles, cross-tenant access, expired credentials, policy errors, and secondary export paths.
10. **Trade-offs:** credential provisioning cost, policy latency, operational overhead, migrating partners off legacy APIs.

This structure forces teams to prove **protection still works when design details are known**, rather than merely claiming "our internal system is hidden enough."

## 14. Common Misconceptions

**"Open design requires making source code public."** No. The principle requires mechanisms not to rely on design secrecy; it dictates neither licensing nor source-publication models.

**"Every secret is security by obscurity."** No. Cryptographic keys, tokens, and credentials are designed to stay secret with clear entropy, privilege, and lifecycle rules. The error lies in treating a route name or internal format as sufficient security.

**"Renaming endpoints does nothing."** It can cut automated scanning noise or needless exposure, yet that effect is auxiliary and never replaces access controls.

**"Encryption makes data safe even with the key in client code."** Strong algorithms cannot help when keys leak or every user can extract the same key. Design key permissions and real secrecy properly.

**"Without API docs, nobody can exploit it."** Clients, traffic, logs, SDKs, or binaries reveal protocols. Sound protection must withstand valid requests crafted by unauthorized callers.

**"UUIDs are secrets."** Ordinary identifier UUIDs are not credentials. If a random value is deliberately used as a bearer capability, design and protect it as a credential—never confuse the two.

**"A private network authenticates every workload."** Network location does not prove business permissions. Enforce service-to-service auth and scope IAM/network rights to each task.

**"Just publishing the algorithm gives strong security."** Public visibility aids evaluation, yet actual security still depends on implementation, keys, configuration, authorization, and patching.

## 15. Self-Practice Scenarios

### Scenario A — Password Reset Links

An app generates a long random reset link and emails it to the user. Someone claims this is "security by obscurity" and wants to drop the token and verify only the email address.

*Hint:* a reset token can be a **valid temporary credential** if sufficiently random, single-use, time-bound, bound to the exact account/action, and properly transmitted and stored. Merely knowing an email address does not prove authority to reset. Distinguish capability tokens from unauthenticated hidden admin URLs.

### Scenario B — Unpublished Admin API

An endpoint exporting all invoices uses a hard-to-guess path called only by an internal script. The service neither authenticates the script nor scopes data.

*Hint:* anyone who learns the URL or reaches the internal network can call it. Require workload identity, export permissions, tenant scope, rate limits, auditing, and restricted data privileges; if unneeded, remove the path altogether.

### Scenario C — Custom Format Encryption

A team XORs data with a fixed string, Base64-encodes it, and calls it "internal encryption." Nobody outside the team knows the formula.

*Hint:* this is not reliable encryption. Replace it with standard cryptography using appropriate libraries, integrity protection where needed, and key management; never rely on algorithm secrecy.

### Scenario D — Client Knows Every API

A tester obtains the mobile app's source code and learns all endpoints. Using a normal user account, they send a request to assign themselves the admin role.

*Hint:* being logged in never grants permission to change roles. The server must check permissions, actor provenance, tenant scope, approval conditions, and IAM rights; hiding requests inside the app provides zero authorization value.

### Scenario E — Object IDs and Sharing Capability

A system storing private records uses random IDs while also generating single-use view links. The owner asks why IDs are not treated as secrets whereas link tokens can grant access.

*Hint:* normal IDs only locate resources and carry no authorization; a bearer capability is minted through an intentional sharing decision with scope, entropy, expiration, and revocation. Do not use share tokens for data whose policy mandates recipient authentication.

## 16. Pre-Deployment Evaluation Checklist

1. Is any feature protected solely because **its URL, filename, port, header, or processing rule is unpublished**?
2. If outsiders know the full API structure and business flows, does the system still authenticate and authorize properly?
3. Do all sensitive operations check **principal, action, resource, tenant, and required business state**?
4. Are identities and claims from clients, queues, or headers verified at trust boundaries?
5. Do genuine secrets have sufficient entropy, minimal scope, expiration, secure storage, and revocation?
6. Are any privileged credentials, keys, or API keys embedded in client apps or repositories?
7. Does cryptography use vetted mechanisms and libraries with integrity verification and proper key management?
8. Do internal APIs, workers, object storage, caches, CDNs, and direct DB connections enforce controls independent of "few people knowing"?
9. When policy or authentication fails, does the system **preserve default deny** for privileged actions?
10. Can unnecessary dangerous features be **removed from runtime** rather than merely hidden?
11. Have tests been run assuming endpoints/formats/IDs are known, probing bypass paths?
12. Are ADRs, threat models, required assumptions, and evidence of zero unauthorized side effects recorded?
13. Are sensitive operational details and secrets protected without becoming the "sole security mechanism"?
14. Is there a process to intake and resolve vulnerability reports so the design improves over time?

## Key Takeaways

- **Open design** calls for mechanisms that stay secure **even when attackers understand how they work**; it does not require publishing all secrets or source code.
- **Security by obscurity** turns dangerous when an unknown detail is the **only protective condition**.
- **Keys, credentials, and capability tokens** are intentional secrets; generate, scope, store, rotate, and revoke them properly.
- A **hard-to-guess URL, UUID, special header, unusual port, or custom protocol** never replaces authentication, authorization, and trust-boundary enforcement.
- Design with **secure defaults, least privilege, and defense in depth**, paired with tests assuming adversaries know the full processing path.

When reviewing an architecture, ask: **"If tomorrow the system's diagrams, endpoint names, and request formats were published, which controls would still stop unauthorized users from reading or altering assets?"** The answer must be explainable, testable, operational controls—never "nobody will find it."
