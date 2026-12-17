# Tokenization and Pseudonymization

A SaaS platform stores customer data for billing, purchase-frequency analytics, and customer support. The application needs names, emails, customer IDs, payment methods, and transaction histories. The analytics team only needs to recognize which transactions belong to the same customer; they do not need emails or card numbers. The support team may need to view a specific customer's contact address after authorization. If every database, event queue, and export contains original values, a single mis-shared dashboard or leaked analytics credential can expose identifying data.

Two commonly evaluated techniques are **tokenization** (replacing sensitive values with surrogate tokens) and **pseudonymization** (processing data so it can no longer be directly attributed to a specific individual without separately controlled additional information). Both help **reduce where identifying data appears** and limit which people or systems can link records to real identities. However, they **do not render data harmless**, do not automatically anonymize data, and do not replace authorization, encryption, key management, or retention policies.

For example, replacing customer emails with random codes `customer_tok_Q3...` in analytics events can reduce email exposure. Yet if any employee can call `detokenize(customer_tok_Q3...)` to fetch the email without authorization, the token becomes merely an indirect path to the original data. If a static surrogate ID is sent to multiple vendors, those parties can link the same user's activity across datasets even without knowing the real name.

This lesson, **"Tokenization and Pseudonymization,"** belongs to the **Data protection** chapter in the **Secure Design Principles** module. The focus is not simply calling a token-generation function, but **designing trust boundaries, linkage scope, re-identification privileges, mapping-vault protection, and data-leakage testing**. The content connects to least privilege, secure defaults, defense in depth, fail secure, attack surface reduction, and pre-deployment architectural review.

After this lesson, learners can distinguish tokenization, pseudonymization, anonymization, masking, hashing, and encryption; design token vaults/brokers and purpose-keyed pseudonyms; analyze re-identification risks via data linkage; protect API, event, log, warehouse, and third-party flows; and build test suites, checklists, and ADRs for real systems.

## 1. Start from the Goal: Reduce Identifying Data Where Unneeded

The goal of data protection goes beyond preventing eavesdropping in transit or at rest. A more fundamental design question is: **does this component need to know the original identifying data to do its job?**

Consider a single order:

| Component | Actual Need | Data That Can Be Provided |
|---|---|---|
| Checkout | Execute payment transaction. | Payment method token or operation via an authorized provider. |
| Order database | Link order to internal profile. | Scoped customer reference; no need to store raw card numbers. |
| Fraud service | Detect anomalous patterns. | Stable pseudonym within approved scope plus necessary attributes. |
| Product analytics | Count returning customers. | Analytics-purpose pseudonym; full email not needed. |
| Customer support | Contact customer on an open ticket. | Contact details through an authorized workflow, not broadly exposed. |
| Notification worker | Send notifications. | Recipient reference and permission to invoke notification broker. |
| External vendor | Process a specific report. | Only fields covered by the vendor data contract. |
| SRE / log aggregation | Troubleshoot errors. | Request ID, error code, opaque reference; no card numbers or decryptable tokens. |

**Data minimization** is the starting point. Tokenize data only after asking whether it truly needs to be collected or stored at all. Not storing sensitive data always reduces risk more effectively than collecting it and trying to mask it afterward.

### 1.1. Two Separate Design Questions

1. **Where are original values stored, and who needs to view them again?**
2. **Which relationships between records must other components preserve?**

Tokenization typically focuses on substituting data with a surrogate representation and governing reference/resolution paths. Pseudonymization focuses on reducing direct linkability to an individual and controlling the **additional information** required for re-identification. The two concepts overlap: a system using random tokens with an isolated mapping vault can be **one way to implement pseudonymization**.

### 1.2. Never Claim "Safe" Just Because Name/Email Fields Are Gone

A dataset holding only pseudonyms, movement history, transaction timestamps, and rare behavioral patterns can still be sufficient to **infer a specific person** by linking with external sources. Risk depends on remaining fields, linkage scope, recipient capabilities, and access to additional information.

## 2. What Is Tokenization?

**Tokenization** replaces a sensitive value with a **surrogate token** that ordinary components can use for referencing or communication without holding the original value. The mapping between token and original data may reside in a **token vault**, inside a provider's system, or be established via a specialized technical mechanism.

Illustrative example:

~~~text
Original customer email:    linh.nguyen@example.test
Token in order system:      cust_tok_4Qj9wYv2s7Rk...
Vault mapping:              cust_tok_4Qj9... -> original email

Order API:  uses cust_tok_4Qj9... to link orders to customer
Analytics:  uses a separate token/ID issued specifically for statistics
Support:    requests email view via an authorization-checked broker
~~~

Tokens should not reveal the original value via guessable computation. In **random vault tokenization**, a token is typically a string generated by a cryptographic random number generator with sufficient entropy, checked for uniqueness, and bound to a scope. Different tokenization architectures exist, and **no single tokenization algorithm offers identical guarantees across all products**.

### 2.1. Reversible vs. Non-Reversible by Contract

- **Reversible / vault-based:** Authorized parties can invoke detokenization to retrieve the original value via the mapping vault or provider. Reversal must be a tightly controlled privilege.
- **Irreversible from the application's perspective:** Consuming systems hold only the token and have no API path to retrieve original values. However, a mapping may still exist in another system.
- **One-way without a lookup table:** The surrogate is computed via a keyed transformation such as HMAC. Well-suited for stable pseudonyms, though not inherently a token-vault product.

The term "irreversible tokenization" is sometimes used by vendors in product-specific ways. During review, ask **who can recover or infer the data by any means**, rather than relying solely on marketing labels.

### 2.2. Tokens Are Not Passwords and Are Not Always Secrets—or Harmless

An opaque customer token used strictly as a reference may not grant privileges by itself. Yet a **payment token, reset token, or presigned URL** can act as a *bearer capability*: whoever holds it can perform actions. Never conclude an exposed token is harmless merely because the string contains no card number or email.

## 3. What Is Pseudonymization?

**Pseudonymization** is processing personal data so the processed data **can no longer be attributed to a specific individual without the use of additional information**, provided that additional information is kept separately and subject to technical and organizational measures preventing unauthorized re-attribution. This is a common practical framing across data protection frameworks; specific legal requirements must be evaluated against applicable regulations.

Example analytics dataset:

~~~text
Raw:
  user_email, order_id, total, date
  linh.nguyen@example.test, ord-11, 350000, 2026-11-10
  linh.nguyen@example.test, ord-12, 120000, 2026-11-15

Pseudonymized for one analytics purpose:
  customer_pseudonym, order_id, total, date
  ps_8eh4..., ord-11, 350000, 2026-11-10
  ps_8eh4..., ord-12, 120000, 2026-11-15

Additional information kept separately:
  key/mapping allowing authorized re-identification, if one exists
~~~

Analytics can determine that two orders belong to the same customer **within the approved scope**, without receiving the email. However, if the pseudonym is stable across multiple sources or the dataset retains other identifying attributes, re-identification may remain feasible.

### 3.1. Pseudonymization Is a System-Wide Property

Renaming a column to `userHash` is insufficient. Examine:

- Who holds the keys, secret salts, or mapping tables?
- Are any remaining fields directly identifying?
- Can multiple datasets be joined to deduce the individual?
- What external information does the recipient possess?
- Do any logs, backups, events, or API endpoints still return original values?
- Are access rights for analytics, support, and operators genuinely separated?

A record is pseudonymized for a given consumer only when linkage/identification vectors are controlled under the modeled constraints.

### 3.2. Pseudonymized Data Usually Still Requires Personal-Data Protection

Never assume it has become **anonymous data**. Ongoing re-identifiability via additional information or data linkage means privacy and security obligations typically still apply. Never share pseudonymized data broadly or keep it indefinitely simply because identifiers were swapped.

## 4. Distinguishing Commonly Confused Techniques

| Technique | Primary Goal | Reversibility / Linkability | Common Mistake |
|---|---|---|---|
| **Tokenization** | Substitute value with surrogate; reduce where original data sits | Possibly reversible via vault/broker; depends on contract | Treating every token as non-sensitive |
| **Pseudonymization** | Reduce direct attribution to individuals; isolate additional info | Re-identifiable or inferable under certain conditions | Calling pseudonymized data anonymous |
| **Encryption** | Protect confidentiality using keys and approved algorithms | Decryptable by anyone holding the right key | Assuming ciphertext removes identification risk |
| **Hashing** | Produce a digest via hash function; varied uses | No direct decryption, yet small-domain inputs are guessable | Unkeyed hashing of emails/phones and calling it anonymous |
| **Keyed HMAC** | Authenticate integrity or derive keyed values hard to guess without key | Stable pseudonym per input/key; resists dictionary attacks if key protected | Reusing one key and scope across all datasets |
| **Masking / redaction** | Obscure or remove fields during presentation/sharing | Depends on masking depth and remaining sources | Masking only in frontend while response still returns raw value |
| **Truncation / generalization** | Reduce data precision | Still identifiable via attribute combinations | Keeping too many quasi-identifiers |
| **Anonymization** | Eliminate identifiability to a level meeting applicable risk/criteria | Must be assessed in context, not just by dropping names | Labeling data anonymous after simple string replacement |

### 4.1. Example: Hashing an Email Is Not Anonymization

Emails come from a predictable or harvestable space. If normalized emails are stored as plain SHA-256 without a secret key, an attacker can hash a list of known emails and match them. **A 256-bit digest does not imply the original input had 256 bits of entropy**.

### 4.2. Encryption and Tokenization Work Together

A token vault can store original values encrypted at rest while application databases hold only tokens. Encryption protects values inside the vault; tokenization limits spread of original values. Both layers have **different goals and boundaries**, and require independent testing.

### 4.3. Format-Preserving Is Not Proof of Safety

A token matching the length and format of a card number or phone number eases legacy compatibility, yet risks confusing tokens with real data, leaking input properties, or complicating compliance scope. Format-preserving encryption is a distinct cryptographic class; **never conflate FPE with all tokenization**. Evaluate per system capabilities and business requirements.

## 5. Threat Model: Who Must Be Prevented from Viewing and Linking Data?

Technology choices depend on adversaries and assets to protect, not merely algorithm checklists.

| Threat Scenario | Attacker Goal | What Must Be Protected |
|---|---|---|
| **Unauthorized read of app DB** | Extract emails/phones/payment values across millions of rows | Minimize raw values in DB; separate mappings/keys |
| **Overly broad analyst access** | Identify individuals from statistical datasets | Purpose-scoped pseudonyms; minimize quasi-identifiers |
| **Compromised event/queue consumer** | Read PII inside topics or DLQs | Minimal event schemas; tokens instead of raw values |
| **Leaked token-vault credentials** | Bulk-detokenize tokens | IAM, rate limits, per-resource authz, dual control if needed |
| **Compromised app service** | Abuse service privileges to detokenize | Scoped purpose and limits; auditing, network policies, blast radius |
| **Vendor receives out-of-contract data** | Link records or identify customers | Vendor-specific pseudonyms and processing/retention contracts |
| **External dataset linkage** | Infer who `ps_123` is from transaction history | Drop rare fields, limit linkage and granularity |
| **Control-plane / operator privileges** | Alter mappings, grant key access, or export vault | Separation of duties, IAM, and independent audits |
| **Exposed backups / telemetry** | Read raw values retained in copies | Cover pipelines, logs, backups, and retention |

### 5.1. Protecting Original Data Differs from Protecting Reversal Rights

- **Raw data protection:** Limit where real emails, card numbers, and identifiers appear.
- **Re-identification protection:** Constrain paths from tokens/pseudonyms back to specific individuals.
- **Linkage protection:** Prevent joining activities/datasets into unified profiles beyond purpose.
- **Capability protection:** Prevent surrogate tokens from being abused directly as action credentials when providers treat them as bearer capabilities.

Evaluate all four, because even without leaking raw values, **private behavioral profiles** can still be correlated outside approved purposes.

## 6. Choosing Boundaries: Where Is Original Data Visible?

A minimal pipeline requires mapping **data lineage** from intake through deletion.

~~~mermaid
flowchart LR
    C["Client / import source"]
    IN["Ingress: authn + validation"]
    TOK["Tokenization service / broker"]
    V[("Restricted token vault")]
    APP[("App DB: scoped token references")]
    EVT["Events / worker"]
    ANA[("Analytics: purpose-scoped pseudonyms")]
    SUP["Authorized support workflow"]
    K["KMS / key policy"]
    C -->|"Raw sensitive input"| IN
    IN -->|"Validated raw field"| TOK
    TOK -->|"Protected mapping / encrypted value"| V
    TOK -->|"Token only"| APP
    APP -->|"Minimal event reference"| EVT
    APP -->|"Approved transformed fields"| ANA
    SUP -->|"Authorized detokenize request"| TOK
    TOK -->|"Policy-checked lookup"| V
    TOK --> K
~~~

**Note:** Ingress, tokenization service, and support paths still handle plaintext briefly. If raw input passes through CDNs, API gateways, tracing, or error handlers, data can surface there before tokenization. Good architectural diagrams mark **plaintext touchpoints**, not just database locations.

### 6.1. Boundary Record per Data Handoff

Example for API → tokenization service:

~~~text
Source principal:    customer-api-prod
Destination:         tokenization-broker-prod
Input classification: customer contact PII, raw email
Purpose:             issue token for contact_reference
Transport:           authenticated TLS / workload identity
AuthZ:               action contact.tokenize for tenant A
Allowed output:      scoped token, not raw value to other consumers
Vault/KMS access:    tokenization broker only, not all app services
Failures:            no fallback to storing raw email in app DB
Audit:               actor/service, tenant, purpose, token ref, outcome
Retention:           vault policy, not infinite by default
Tests:               cross-tenant, denied service, log sentinel, outages
~~~

Produce similar records for broker → analytics, broker → support, vault → backup, and export → vendor. **Knowing where data travels** matters as much as encrypting where it rests.

## 7. Token Vault Architecture: Components and Responsibilities

A **token vault** stores token ↔ original value mappings (or references to original values) in reversible tokenization models.

### 7.1. Typical Components

1. **Ingress / token issuer:** Receives validated input, normalizes/validates, determines token scope.
2. **Token generator:** Generates tokens via CSPRNG with sufficient entropy; verifies uniqueness within scope.
3. **Vault storage:** Stores mappings and metadata: owner, purpose, tenant, version, timestamps, lifecycle.
4. **Encryption / KMS:** Protects original values and keys; grants Decrypt/Sign strictly to designated components.
5. **Policy enforcement:** Verifies principal, action, resource, purpose, tenant, and authorization obligations.
6. **Detokenization API:** Returns raw values only to authorized callers, with rate limits and auditing.
7. **Rotation / revocation:** Rotates keys, invalidates tokens, updates mappings, enforces retention.
8. **Audit / anomaly detection:** Tracks anomalous token creation, usage, detokenization, exports, or deletions.
9. **Backup / recovery:** Vault backups likewise carry strict authorization and lifecycle policies.

A dedicated microservice is unnecessary for small workloads. However, **privilege boundaries must be real**: if the entire application shares one credential able to read the vault or raw database, naming a module `TokenVault` will not limit blast radius upon process compromise.

### 7.2. Privileges to Separate

| Principal | Needed Capabilities | Capabilities That Should Not Be Default |
|---|---|---|
| Order API | Issue tokens or check tenant-scoped references | Detokenize arbitrary contact/payment values |
| Analytics worker | Receive purpose-scoped pseudonyms | Raw contact lookups or mapping exports |
| Support broker | Detokenize specific fields post-policy | Uncontrolled full-vault batch exports |
| Vault service | Read/write mappings per internal policy | Alter IAM or control-plane trust roots |
| KMS client | Encrypt/Decrypt/MAC with specific key & purpose | Administer all keys or alter policies |
| Auditor | Read scoped audit metadata | Read raw secrets or delete audits |
| Backup service | Back up and restore per workflow | Routine plaintext reads across platform |

### 7.3. A Central Mapping Vault Is a High-Value Target

A token vault centralizes reversal capability, creating a **large blast radius if compromised**. Apply encryption at rest, workload identity, network isolation, rate limits, access reviews, immutable/audited configs, backup protection, and tests against indirect API abuse.

## 8. Token Generation: Random, Stable, or Scoped?

Multiple token designs exist depending on record-linkage needs.

### 8.1. Random Token per Issued Reference

Each issuance creates a fresh random token. Characteristics:

- Reveals minimal relationships by token comparison unless reused.
- Increases mapping entries; requires idempotency when requests retry.
- If identical values must be grouped, linkage must happen inside the vault or authorized workflows.
- Requires sufficient entropy and unique-constraint collision checks.
- Never derive capability-bearing tokens from predictable counters.

### 8.2. Stable Token per Value and Scope

Sometimes the same email within **one tenant and one purpose** needs the same token to join records. Bind mappings to scope, canonicalization, and policy rather than sharing tokens platform-wide.

Example:

~~~text
Raw identity:       linh.nguyen@example.test
Tenant A + orders:  tok_ord_A_...
Tenant A + fraud:   tok_frd_A_...
Tenant B + orders:  tok_ord_B_...

Distinct tokens prevent joining data across purposes or tenants.
Do not assume distinct identifiers make all other attributes unlinkable:
timestamps and behavior can still expose relationships.
~~~

### 8.3. Deterministic Tokenization Requires Frequency-Leakage Analysis

If identical inputs always yield identical tokens, holders of the dataset can observe frequencies, ordering, and repetition. For small-domain fields (gender, area codes, status codes, narrow ZIPs), frequency alone leaks values even without keys. **Never use deterministic tokens on every field merely for convenient joins.**

### 8.4. Avoid Collisions and Ambiguity

Tokens must distinguish token type, tenant, or namespace within processing models. Where tokens serve as foreign keys, enforce uniqueness/integrity in storage. Never allow a Tenant A token to resolve to Tenant B data due to unscoped lookups.

## 9. Designing Clear Contracts for Tokenize / Detokenize APIs

Operations should distinguish **issuance**, **status checks**, **detokenization**, **revocation**, and **deletion**. A generic `getRawValue(token)` API available to broad service accounts invites over-privileged access.

### 9.1. Operation-Level Contract

| Operation | Authorized Principal | Required Trusted Inputs | Output / Side Effect |
|---|---|---|---|
| `tokenizeContact` | Approved ingest/CRM service | Verified tenant, field type, purpose, validated raw value | Scoped contact token; mapping stored |
| `resolvePaymentToken` | Approved payment connector | Valid payment operation, account/merchant, policy | Executes payment op or returns per provider contract |
| `detokenizeContact` | Approved support workflow | Actor, tenant, ticket, resource ownership, purpose, field | Single-field raw value, audited |
| `issueAnalyticsPseudonym` | Analytics transformation service | Approved dataset/purpose, stable source identity | Purpose-scoped pseudonym; no raw contact returned |
| `revokeToken` | Authorized owner / policy admin | Token, tenant, reason, lifecycle state | Invalidates token per documented semantics |
| `deleteMapping` | Authorized data-lifecycle process | Record ownership, retention/hold checks | Disposes mapping and copies per policy |

### 9.2. Illustrative Types

~~~typescript
type VerifiedWorkload = Readonly<{
  workloadId: string;
  environment: "prod" | "staging";
  trustDomain: string;
}>;

type TokenizeContactInput = Readonly<{
  tenantId: string;
  customerId: string;
  purpose: "contact-storage";
  rawEmail: string;
}>;

type IssuedContactToken = Readonly<{
  token: string;
  tenantId: string;
  purpose: "contact-storage";
  version: number;
}>;

async function tokenizeContact(
  caller: VerifiedWorkload,
  input: TokenizeContactInput
): Promise<IssuedContactToken> {
  // Pseudocode: caller must be constructed from mTLS/platform identity.
  // Validate tenant/customer ownership, caller permission, and purpose.
  return tokenBroker.issueForVerifiedContact(caller, input);
}
~~~

TypeScript signatures **do not authenticate callers or inputs at runtime**. Production code must secure the `VerifiedWorkload` source, verify tenant/customer ownership from authoritative stores, filter fields, and prevent abuse. Naming a type `Verified` proves nothing if callers can cast arbitrary objects.

### 9.3. Designing Explicit Error Semantics

- `INVALID_INPUT`: Field/email violates contract.
- `DENIED`: Caller lacks permission to issue or detokenize.
- `TOKEN_NOT_FOUND_OR_NOT_ACCESSIBLE`: Avoid leaking existence where policy demands.
- `WRONG_PURPOSE` / `WRONG_TENANT`: Reject out-of-scope token usage.
- `REVOKED` / `EXPIRED`: Token no longer valid per lifecycle.
- `CONFLICT`: Mapping/data changed concurrently or race occurred.
- `DEPENDENCY_UNAVAILABLE`: Vault/KMS/policy failed; never fall back to storing raw fields.

## 10. Generating Secure Random Tokens: Bounded Example

For **opaque reference** tokens, a straightforward design uses the runtime's CSPRNG paired with unique-indexed mapping storage. Choose byte length appropriately for scale, lifetime, and threat model; e.g., 24 random bytes (192 bits) offers an enormous space when properly generated.

~~~typescript
import { randomBytes } from "node:crypto";

function newOpaqueToken(): string {
  // Use cryptographic RNG provided by the runtime.
  const random = randomBytes(24).toString("base64url");
  return "ct1_" + random;
}

async function issueUniqueToken(mapping: TokenMapping) {
  for (let attempt = 0; attempt < 3; attempt++) {
    const token = newOpaqueToken();
    try {
      // DB unique constraint serves as the collision guard.
      await vault.insertUniqueToken(token, mapping);
      return token;
    } catch (error) {
      if (!isUniqueTokenCollision(error)) throw error;
    }
  }
  throw new Error("TOKEN_ISSUANCE_UNAVAILABLE");
}
~~~

**Illustrative code:** enforce token structure, define token versions/namespaces, encrypt stored mappings, check policies before issuing, and avoid logging raw mappings. The collision retry loop does not replace business transactions or idempotency. Never use `Math.random()`, timestamps, or plain sequences when tokens must resist guessing.

### 10.1. Reference Token vs. Bearer Capability?

If knowing a token **only lets an authorized caller look up a record**, it is a reference; unpredictability serves as defense in depth. If knowing a token **suffices to act or download**, it is a capability; govern audience, action, TTL, forwarding limits, and revocation. Neither should be logged indiscriminately when linkable to sensitive data.

### 10.2. Never Derive Authoritative Tenant from Token Prefixes

A prefix like `tok_tenantA_` can aid routing, yet does not prove the caller belongs to Tenant A. Tenant scope must come from verified identity and resource metadata. Vault lookups must bind tokens to authoritative tenant mappings, never trusting client-supplied prefixes.

## 11. Stable Pseudonyms via Keyed HMAC: Design Principles

When analytics needs to correlate "records belonging to the same subject" within a boundary, use **HMAC with a protected secret key** combined with domain separation.

Example:

~~~text
pseudonym = Encode(
  HMAC-SHA-256(
    purpose-specific-secret,
    canonical(identity_namespace, stable_subject_id, tenant, purpose)
  )
)

Within the same key + scope: same identity -> same pseudonym.
Different key/scope -> typically yields a different pseudonym.
Never conclude "anonymous" merely because email or userId is absent.
~~~

Note carefully: an HMAC output cannot be *decrypted* back to the identity. Yet if the organization keeps a subject ↔ pseudonym table or source user IDs to recompute under the key, linkage/re-identification remains possible. **Pseudonymization still requires governing keys, auxiliary data, and linkability.**

### 11.1. Domain Separation and Key Separation

Never share one key and input string across all tenants, purposes, and environments. Maintain **purpose-scoped keys/policies**, or a standardized derivation mechanism managed by a key service with unambiguous canonical input encoding. Production keys must never be used in staging.

### 11.2. Choosing the Source Identifier

If email is the HMAC input, normalization quirks or email changes yield new pseudonyms, and emails can be recycled. Where a reliable **stable internal subject ID** exists, scoping it by namespace can be more durable for specific purposes. Never use a client-asserted source ID as an authoritative identity.

### 11.3. Canonicalization Is Part of the Security Contract

Emails can vary in casing or representation; never assume blind lower-casing holds universally across all mail systems. Normalize per product and issuer identity rules, test Unicode/whitespace/formatting edge cases, and **never merge two distinct individuals into one identity**.

## 12. Scoped HMAC Example with Unambiguous Encoding

The snippet below illustrates separating tenant/purpose scope and identity inputs using length-prefix encoding rather than ad-hoc string concatenation:

~~~typescript
import { createHmac } from "node:crypto";

type PseudonymScope = Readonly<{
  tenantId: string;
  purpose: "product-analytics" | "fraud-monitoring";
  issuer: string;
  subjectId: string;
}>;

function lengthPrefix(parts: readonly string[]): Buffer {
  const buffers: Buffer[] = [];
  for (const item of parts) {
    const data = Buffer.from(item, "utf8");
    const size = Buffer.alloc(4);
    size.writeUInt32BE(data.length, 0);
    buffers.push(size, data);
  }
  return Buffer.concat(buffers);
}

function pseudonymizeWithKey(
  scope: PseudonymScope,
  secretKey: Buffer
): string {
  // Only trusted callers receive secretKey; never expose to browsers.
  const bytes = lengthPrefix([
    "customer-pseudonym/v1",
    scope.tenantId,
    scope.purpose,
    scope.issuer,
    scope.subjectId
  ]);
  const digest = createHmac("sha256", secretKey).update(bytes).digest();
  return "ps1_" + digest.toString("base64url");
}
~~~

**Conditions for safer production usage:**

- `secretKey` is provisioned by a key manager with sufficient entropy and HMAC-only rights; never hardcode or log keys.
- Each purpose/trust domain has an isolated key scope or properly designed key derivation.
- `issuer` + `subjectId` come from verified authentication, not arbitrary browser fields.
- Output is not arbitrarily truncated; if length is capped, analyze collision bounds.
- Key versions and rotation policies stay consistent with issued pseudonyms.
- Never expose an unauthenticated `pseudonymize(arbitraryEmail)` API to low-privilege callers, as it becomes an **identity-guessing oracle**.
- HMAC does not prevent linking occurrences **within the same key/scope**—that linkage is the intended feature to control.
- Even when keys remain secret, remaining transaction attributes can still permit re-identification.

### 12.1. Why Not Plain SHA-256?

For small or guessable input domains like emails, phone numbers, or customer codes, unkeyed hashes can be matched against candidate dictionaries. Secret-keyed HMAC resists direct guessing when attackers hold only the output dataset, **yet offers no protection if keys or an HMAC-computing oracle are exposed**.

### 12.2. Password Hashing Is a Different Problem

Passwords require dedicated salted, memory-hard/cost-tuned password-hashing algorithms such as Argon2id where appropriate; **never use user-ID HMAC pseudonymization to store passwords**, and never reuse password hashes as analytics identifiers. Goals, threat models, and rotation mechanics differ completely.

## 13. Linkability: The Core Tradeoff of Pseudonymization

A stable pseudonym lets analytics track the same user over time. That stability is equally a **tracking capability** if scope becomes too broad.

### 13.1. Three Linkage Levels

| Design | Benefit | Risk |
|---|---|---|
| **Random pseudonym per event** | Prevents direct joining of events by ID | Cannot count repeat users without separate aggregation mechanisms |
| **Stable pseudonym per purpose/tenant** | Behavioral analysis within approved bounds | Enables long-term profiling within that purpose |
| **Platform- and vendor-wide stable pseudonym** | Easy cross-dataset joins | Broad cross-purpose tracking and high linkability |

Good designs choose the **narrowest scope that still meets business needs**, rather than defaulting to a single `globalCustomerHash` everywhere.

### 13.2. Replacing Identifiers Does Not Remove Quasi-Identifiers

Records containing second-precision timestamps, rare locations, devices, occupations, and unusual transaction totals can single out individuals against public datasets. Evaluate **singling out, linkage, inference, frequency, and membership inference** against real data.

### 13.3. Complementary Safeguards

- Drop or generalize unneeded temporal/geographic precision.
- Restrict datasets, query windows, export permissions, and retention.
- Consider group-size thresholds, query controls, and other privacy-enhancing technologies where warranted.
- Never treat a single k-anonymity threshold or transformation as an absolute guarantee.
- Where broad statistical sharing is required, evaluate **differential privacy** or suitable alternatives based on the threat model rather than merely renaming IDs.

## 14. Protecting Detokenization: Where Sensitive Data Re-Emerges

**Detokenization** is a high-risk operation because it turns an opaque reference back into original data. An endpoint may have strong TLS, yet if any workload with a valid access token can detokenize every token, control is lost.

### 14.1. Preconditions Before Reversal

1. Caller is authenticated as a **human or workload principal** in the right trust domain.
2. Caller holds permission to **detokenize that specific field type** for that **specific purpose**.
3. The referenced resource belongs to the requester's tenant and scope.
4. Token is valid, unrevoked, and matches tenant/purpose/format.
5. Operation carries a valid business reason or ticket/approval proportional to sensitivity.
6. Return only the required field to the right recipient/caller.
7. Never emit raw values into logs, traces, or errors.
8. Enforce rate limits, quotas, and anomaly detection on bulk detokenization.
9. Audit actor, executor, subject/resource references, and outcome without recording plaintext.
10. When policy, identity, or vault state is indeterminate, **never allow by default**.

### 14.2. PEP Pseudocode

~~~typescript
async function detokenizeForSupport(
  principal: VerifiedSupportPrincipal,
  request: {
    tenantId: string;
    customerId: string;
    token: string;
    field: "email" | "phone";
    ticketId: string;
  }
): Promise<string | DeniedResult> {
  const customer = await customerRepo.getTrustedAuthMetadata(
    request.customerId
  );
  if (!customer || customer.tenantId !== request.tenantId) {
    return { kind: "NOT_FOUND_OR_DENIED" };
  }

  const decision = await policy.evaluate({
    actor: principal,
    action: "customer.contact.detokenize",
    resource: customer,
    field: request.field,
    purpose: "support-ticket",
    ticketId: request.ticketId
  });

  if (decision.effect !== "ALLOW") {
    return { kind: "NOT_FOUND_OR_DENIED" };
  }

  const entry = await vault.getByTokenAndScope({
    token: request.token,
    tenantId: customer.tenantId,
    customerId: customer.id,
    field: request.field,
    purpose: "contact-storage"
  });

  if (!entry || entry.revoked) return { kind: "NOT_FOUND_OR_DENIED" };

  await audit.recordDetokenizationWithoutValue({
    actor: principal.subjectId,
    customerId: customer.id,
    tokenRef: entry.auditReference,
    ticketId: request.ticketId
  });
  return vault.decryptAuthorizedField(entry, request.field);
}
~~~

This is **educational pseudocode**. Real implementations must handle exceptions, TOCTOU, `DeniedResult` typing, obligations, audit failures, and principal provenance; avoid returning raw strings when workflows only need a notification broker to send an email. Critically, structure audit recording and data release so there is no path **where data is detokenized while mandatory auditing is skipped**.

### 14.3. Return Raw Value or Execute an Action?

When support only needs to **send an SMS/email or charge a payment**, it is often safer to let an authorized broker execute the approved action **without returning the raw phone number or card to the caller**. This reduces privileges and minimizes copies of original data across services.

## 15. Never Confuse Detokenization with Permission to Use Data

Example: a caller authorized to view an email for one support ticket is not authorized to export 100,000 customer emails. Batch detokenization is a distinct capability from single-record, single-field detokenization. A service permitted to use a payment token for a user-approved checkout **does not gain authority to charge arbitrary amounts or merchants**.

### 15.1. Confused Deputy in Token Brokers

If a worker holds KMS Decrypt rights and low-privilege callers can ask it to detokenize arbitrary tokens, the worker becomes a **confused deputy**. Validate action, resource, amount, tenant, and purpose—not just mTLS or service name.

### 15.2. Identity Propagation Cannot Trust Self-Asserted `userId`

A gateway request to a broker may carry `userId`, yet the broker must trust only **integrity-protected context** from the gateway or properly verified delegation tokens. If backends can be called directly with `X-User-Id: admin`, per-user policies collapse.

### 15.3. 403/404 Differences and Timing

If unauthorized callers can probe tokens and distinguish "token exists" from "token does not exist," they can infer metadata. Consider uniform error responses per policy and rate limiting; evaluate side channels by risk without promising elimination of all timing variance.

## 16. Multi-Tenant and Purpose Separation

In multi-tenant SaaS, a Tenant A token must never resolve for a Tenant B principal, even if both tenants entered the exact same phone number or email.

### 16.1. Choosing Lookup Keys

A token vault can use a composite key:

~~~text
tenant_id
+ purpose
+ data_type
+ token_value
+ optional customer/resource binding
+ version/lifecycle

Lookups must validate the full scope, not just token_value.
Caller-supplied tenant_id is never an authoritative source.
~~~

Exact structure depends on the product model. If global uniqueness or shared identity is genuinely needed, document **the authorized basis for cross-tenant linkage** and who may invoke it.

### 16.2. Identical Source Data Across Different Tenants

Two customers sharing the same email in two tenants may be the same person or distinct accounts. Never merge profiles or grant cross-record joins solely because emails match. Tenant/purpose-scoped pseudonymization mitigates **unintended cross-tenant correlation**.

### 16.3. Staging and Production Environments

Never share production HMAC keys or token vaults with test environments without compelling justification and strict controls. Test data should be synthetic, avoiding real customer PII. This also prevents test logs and exports from generating identifying copies.

## 17. Events, Queues, and Analytics Pipelines

A major benefit of tokenization is curbing PII spread across event-driven systems. Yet **transformation must occur before data enters wide topics/subscribers**; otherwise raw values are already replicated everywhere.

### 17.1. Anti-pattern: Full-Entity Events

~~~json
{
  "eventType": "OrderCreated",
  "orderId": "order-17",
  "customer": {
    "email": "linh.nguyen@example.test",
    "phone": "+84 900 000 000",
    "paymentPan": "EXAMPLE_ONLY_DO_NOT_USE_REAL_CARD_DATA"
  },
  "total": 350000
}
~~~

Messages can be read by many consumers, DLQs, replay tools, data lakes, and backups. Many consumers only need `orderId` and a customer reference.

### 17.2. Minimal Post-Transform Event

~~~json
{
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "eventId": "evt-99",
  "orderId": "order-17",
  "customerRef": "ct1_Q3k...",
  "analyticsPseudonymRef": "ps1_H8e...",
  "total": 350000
}
~~~

**Illustrative example only.** Not every consumer should receive both `customerRef` and `analyticsPseudonymRef`, because bundling both identifiers creates a **bridge enabling cross-purpose re-linkage**. Design separate schemas per audience and topic; drop unneeded fields and enforce subscriber ACLs.

### 17.3. Consumer Provenance

An event carrying a well-formatted `tenantId` and pseudonym does not prove it came from a trusted producer. Consumers require broker ACLs, workload identities, registry/owner verification, schema versioning, and resource authorization. Never skip side-effect authorization merely because raw identity is hidden.

### 17.4. CDC and Data Lakes

Change Data Capture can replicate raw columns to a data lake before APIs tokenize them. Pipelines must define **exact transformation points**, govern schema evolution, retention, and raw-zone access controls. If a `nationalId` column is added to the DB, a copy-all CDC connector can leak it even if public APIs omit it.

## 18. Logging, Telemetry, Search, and Browser Exposure

Overlooked channels frequently undermine designs.

### 18.1. Logs and Traces

- Never log raw inputs prior to tokenization without explicit policy justification.
- Never write token ↔ original value mappings into the same log event.
- Never put secrets, detokenizable tokens, card values, or emails into trace attributes.
- Never use a system-wide stable pseudonym as a public metric label or correlation ID enabling observers to profile behavior.
- Errors and exceptions must not serialize raw requests, HTTP `Authorization` headers, or full entities.
- Log retention, read permissions, observability vendors, and support bundles require separate controls.

### 18.2. APIs, Browsers, and Frontend Masking

If the backend returns raw email/phone/card values and the frontend swaps characters for asterisks, **original data still reached the browser** and is readable in network tabs, extensions, analytics, or via XSS. When the UI needs only the last four digits or a display label, generate the **masked representation server-side** via a purpose-specific output schema.

### 18.3. Search Indexes and Feature Stores

Search/autocomplete indexes may retain full emails, text snippets, or global tokens. Review indexed fields, suggesters, query logs, and search permissions. For feature stores/ML pipelines, examine pseudonym joinability, membership inference, and training/evaluation datasets—not merely source tables.

### 18.4. Backups Holding Raw Data Are Still Raw Data

Deleting a raw field from the primary DB does not erase copies inside backups, snapshots, historical analytics exports, or dead-letter topics. Maintain retention/erasure policies, separate backup access rights, and incident procedures for legacy copies.

## 19. Payment Scenarios: Local Tokens vs. Provider Tokens

Payments make the tradeoffs concrete, yet require distinguishing token types and compliance scopes.

### 19.1. Reducing Card Data in the Application

An application can let an **authorized payment provider/PSP** collect and store card data while the backend receives only a provider payment-method token/reference. This can reduce where raw card values appear, yet still demands examining frontend collection flows, network paths, webhooks, logs, errors, and provider-token permissions.

~~~mermaid
flowchart LR
    C["Cardholder / browser"]
    PSP["Approved payment provider"]
    APP["Merchant backend"]
    DB[("Merchant DB: payment method ref")]
    PAY["Payment operation broker"]
    C -->|"Provider-controlled collection flow"| PSP
    PSP -->|"Scoped payment ref"| APP
    APP --> DB
    APP -->|"Approved amount/order/customer"| PAY
    PAY -->|"Merchant-authenticated charge/refund"| PSP
~~~

This is an illustrative architecture; collection methods and exact compliance-scope impact **depend on actual integration and applicable standards**. Never claim that any tokenization automatically removes all PCI or regulatory obligations.

### 19.2. Provider Tokens Can Be Capabilities

A payment-method token may authorize charging that payment method within a given merchant account. Even without card digits, **it causes real harm if abused for unauthorized charges**. Protect merchant credentials, charge/refund operations, amounts, currencies, customer consent, idempotency, and audits as sensitive capabilities.

### 19.3. Format, Expiry, and Lifecycle Differ from PANs

Never assume tokens share length, checksum validation, expiry rules, or global validity with the original card. A token may be valid only for one merchant, device, domain, or transaction type. Build against the **provider contract**, never parsing tokens as card numbers unless specified.

## 20. Case Study: Purchase Analytics and Customer Support SaaS

Suppose a platform serves tenants A and B, each storing orders, contacts, and payment methods. Analytics needs returning-customer counts and total spend; support occasionally contacts customers; the fraud engine analyzes behavior within approved scope; a vendor receives weekly statistics.

### 20.1. Initial Architecture

~~~mermaid
flowchart TD
    U["Customer"]
    API["Order API"]
    DB[("Shared DB: email, phone, payment fields")]
    Q["Shared event bus: full Customer DTO"]
    ANA["Analytics + vendor exports"]
    SUP["Support UI: raw DB query"]
    OBS["Logs and tracing with request bodies"]
    U --> API
    API --> DB
    API --> Q
    Q --> ANA
    SUP --> DB
    API --> OBS
~~~

Risks:

1. Any service or analyst reading the DB receives excessive PII.
2. Topics carry full DTOs; consumers and DLQs retain long-lived copies.
3. Support runs raw DB queries without purpose or field-level authorization.
4. The vendor receives a global `customerHash`, enabling cross-project behavioral profiling.
5. PII leaks into request logs/traces before transformation even runs.
6. Workers handle Tenant A data and reuse cached/session context for Tenant B.
7. Upon customer deletion, raw backups and mappings persist without retention policies.

### 20.2. Target Architecture

~~~mermaid
flowchart TD
    U["Customer / authenticated user"]
    API["Ingress: data validation + purpose policy"]
    TOK["Token broker: scope-aware issuance"]
    V[("Encrypted vault: restricted mapping")]
    APP[("Orders: customer reference, no raw contact")]
    EVT["Purpose-specific events"]
    ANA["Analytics: tenant/purpose pseudonym"]
    FRD["Fraud: separate purpose pseudonym"]
    SUP["Support: ticket, actor, field authorization"]
    OUT["Notification/payment brokers"]
    K[("Managed keys and policy")]
    AUD[("Protected audit")]
    U --> API
    API --> TOK
    TOK --> V
    TOK --> K
    TOK --> APP
    APP --> EVT
    EVT --> ANA
    EVT --> FRD
    SUP -->|"Authorized use or detokenize"| TOK
    TOK --> OUT
    TOK --> AUD
    SUP --> AUD
~~~

**Diagram note:** This is a design choice, not proof that no direct paths remain to vaults/DBs, logs, or vendor systems. Verify IAM, network routes, transport, schemas, key administration, and actual workload permissions.

### 20.3. Contracts by Consumer

| Consumer | Appropriate Identifier | Might Need Raw Value? | Additional Controls |
|---|---|---|---|
| Order API | Scoped customer token/reference | Only at ingress or broker per operation | Tenant/owner/authz, input minimization |
| Product analytics | Stable tenant + `product-analytics` pseudonym | No | Quasi-identifier reduction, query/export limits |
| Fraud service | Distinct fraud-purpose stable pseudonym | Only via approved workflow if required | Key separation, rate/role limits, and audit |
| Support | Ticket-scoped customer reference | Email/phone for valid ticket | Field authz, detokenization PEP, no raw logs |
| Notification | Contact operation broker | Broker handles raw recipient internally | Approved templates/recipients/tenants and quotas |
| Vendor | Minimal dataset; vendor-specific pseudonym if needed | Only when contract and policy permit | Retention, recipient binding, linkage review |
| SRE | Request ID, event/outcome | Usually no | Never log raw PII or privileged keys/tokens |

### 20.4. Technical Permissions Must Match Contracts

If an analyst is barred from viewing emails yet retains `SELECT` on vault mappings, pipeline pseudonymization achieves little. If a notification worker can detokenize any customer without validating recipients, it becomes an exfiltration path. Align data models with IAM/RLS, workload identities, policies, encryption, and independent audits.

## 21. Retention, Deletion, and Token/Pseudonym Lifecycles

Tokenization introduces **additional artifacts to govern**: tokens, mappings, keys, indexes, audits, logs, caches, backups, exports, and vendor copies.

### 21.1. Lifecycle

~~~mermaid
flowchart LR
    A["Collect only needed data"]
    B["Validate + tokenize / pseudonymize"]
    C["Store under scoped access"]
    D["Use / join for approved purpose"]
    E["Review, rotate or revoke"]
    F["Delete / expire per policy"]
    G["Verify replicas, backups, recipients"]
    A --> B --> C --> D --> E --> F --> G
    D -->|"authorized detokenize"| C
~~~

### 21.2. Explicit Lifecycle States

- `ACTIVE`: Token/mapping permitted within scope.
- `SUSPENDED`: Specific operations temporarily paused.
- `REVOKED`: Token/grant invalidated per system semantics.
- `RETIRED`: No new issuances; records may persist for migration/retention.
- `DELETED`: Mapping and corresponding data processed per policy, including manageable copies.
- `LEGAL/OPERATIONAL HOLD`: Subset retained under applicable conditions with access controls.

Never flip `revoked = true` and declare all copies gone. In particular, **pseudonyms already delivered to vendors may remain in their datasets**.

### 21.3. Deleting Mappings Does Not Automatically Guarantee Anonymization

Even after deleting mapping tables, behavioral/quasi-identifier combinations can still re-identify individuals; keys or mapping copies may persist in backups; stable tokens can be correlated with published data. "Anonymous" status must be evaluated independently against context and real data, never inferred from a `DELETE` statement.

## 22. Rotation and Algorithm Changes: Long-Term Linkage Challenges

Key rotation is essential yet directly affects pseudonym stability.

### 22.1. Random Vault Tokens

Tokens can remain valid references after **rotating vault encryption keys**, provided mappings are re-encrypted or key versions are properly managed. Public tokens need not change on every encryption-key rotation, though you still need plans for token/mapping compromise and revocation.

### 22.2. HMAC Pseudonym Versioning

A pseudonym generated under key K1 differs from one generated under K2. To bridge historical analytics, choose a controlled strategy:

- Retain the old key version within an approved timeframe and scope.
- Recompute pseudonyms from authoritative sources in a monitored migration.
- Use a time- and privilege-bounded bridge mapping, deleting it once no longer needed.
- Accept historical linkage breaks to reduce cross-period tracking risks.

Never bridge two key versions via a globally readable mapping table; doing so defeats **purpose separation**.

### 22.3. Key Compromise Differs from Scheduled Rotation

If an HMAC key leaks, attackers knowing the algorithm and scope can test candidate values against published pseudonyms; rotating the key afterward **does not erase previously issued pseudonyms**. Investigate data exposure, oracle permissions, key copies, audits, and re-identifiability of exposed datasets.

### 22.4. Key-Policy Edit Rights Are an Indirect Path

An operator barred from viewing PII who can edit IAM to grant `Decrypt` to another service can gain data recovery power. Review KMS key admins, key users, CI/CD deployers, vault policy editors, and break-glass processes under **separation of duties**.

## 23. Fail Secure and Dangerous Failure Modes

When tokenization/pseudonymization components fail, error handling determines whether sensitive data leaks.

| Failure | Dangerous Fallback | Fail-Secure Direction |
|---|---|---|
| Vault unavailable during raw PII ingest | Store raw value in app DB "temporarily" | Reject or wait per approved pipeline; never open uncontracted raw paths |
| KMS Decrypt error | Return encrypted blob or use hardcoded backup key | Refuse detokenization; controlled error and audit |
| Policy service timeout | Allow support to view all contacts | Never return raw fields without valid ALLOW |
| Token scope lacks tenant | Search mappings globally | Reject or resolve scope from authoritative source |
| HMAC key version not found | Compute unkeyed hash to keep IDs working | Never downgrade protection; manage migration/recovery |
| Token collision or unique constraint conflict | Overwrite existing mapping | Never overwrite; retry issuance or return error |
| Event publisher lacks transformed schema | Publish full entity to maintain throughput | Block out-of-scope emission; retry safely |
| Log serializer error | Dump raw request to debug | Log minimal metadata and controlled error |
| Recipient vendor unapproved | Send default pseudonyms to all vendors | Never export datasets outside contract/purpose |
| User privileges revoked | Rely on forever-cached detokenization ALLOW | Enforce rechecks, cache expiry, and revocation per policy |
| Retention cleanup fails | Ignore silently and keep backups indefinitely | Record state, alert, and remediate per runbook |

### 23.1. Lacking ALLOW Does Not Mean Every Feature Must Halt

If support detokenization fails, independent aggregations requiring no original data can remain operational. Failing securely means **never releasing unauthorized data or capabilities when proof is missing**, not shutting down unrelated APIs.

### 23.2. Never Leak via Error Responses

An endpoint returning `403` alongside a raw value in a stack trace, debug metadata, or downstream log still violates the goal. Review **outputs, side effects, and data copies**, not just status codes.

## 24. Architecture Testing: Verify Where Data Actually Goes

A unit test verifying `tokenize()` returns a token string does not prove raw values are absent from events, logs, or warehouses. Run **end-to-end tests with synthetic sentinels**, tenant policies, and least-privilege credentials.

### 24.1. Sentinel Values

Create synthetic test data unlike real secrets:

~~~typescript
const sentinel = {
  email: "sentinel-customer-17@example.test",
  phone: "+84-000-TEST-17",
  note: "SENTINEL_PRIVATE_CONTACT_NOTE_17"
};

test("analytics pipeline never receives raw contact fields", async () => {
  await orderHarness.createTestOrder({
    tenantId: "tenant-a",
    contact: sentinel
  });

  await pipelineHarness.runUntilIdle();
  const analytics = await warehouseHarness.readTestRows();

  const serialized = JSON.stringify(analytics);
  expect(serialized.includes(sentinel.email)).toBe(false);
  expect(serialized.includes(sentinel.phone)).toBe(false);
  expect(serialized.includes(sentinel.note)).toBe(false);
  expect(analytics.length).toBeGreaterThan(0);
});
~~~

This is pseudocode. Tests must confirm the raw fixture actually traversed the pipeline and valid output was written, avoiding false PASS results if the job never ran.

### 24.2. Re-Identification Oracle Test

A low-privilege service could query the broker "which token maps to this email?" repeatedly to probe identities without ever detokenizing. Test issuance/lookup endpoints for rate limits, scopes, purposes, caller authorization, and **existence-probing distinguishability**. High-entropy random tokens do not stop an oracle returning deterministic mappings for candidate emails.

### 24.3. Purpose-Separation Test

Feed the same source identity under Tenant A for Analytics and Fraud, and under Tenant B. Under keyed/purpose-scoped models, pseudonyms must differ across scopes, while remaining repeatable **within one scope** if required by analytics. Assert the contract directly rather than merely checking token length.

### 24.4. Observe Side Effects

When detokenization returns DENY, confirm no raw value appears in responses, events, audits, or telemetry, no outbound webhook/notification leaks data, and no side path grants unauthorized capabilities.

## 25. Tokenization and Pseudonymization Test Matrix

The cases below are reference scenarios to adapt to your real architecture. Test only in authorized environments and scopes; never use real PII or real tokens as fixtures.

| ID | Scenario | Expected Result |
|---|---|---|
| **TP-01** | Ingest valid email/phone via API | App DB holds only contract reference; raw value stays within boundary |
| **TP-02** | Input fails validation or misses tenant metadata | No out-of-scope mapping issued; no raw fallback |
| **TP-03** | Token generator tested with simulated DB collision | No duplicate/overwritten mapping; retries or fails safely |
| **TP-04** | Token guessed or single character altered | No raw-value access from reference alone |
| **TP-05** | Tenant A token submitted by Tenant B principal | Detokenization or lookup denied |
| **TP-06** | Contact token used for unapproved payment purpose | `WRONG_PURPOSE` or `DENY`; no raw data exposed |
| **TP-07** | User A does not own customer resource | Cannot view email/phone even with valid token |
| **TP-08** | Support authorized to view one email, barred from batch export | Only single-field/resource operation permitted |
| **TP-09** | Detokenization service skips required ticket/approval check | Policy test catches and blocks operation |
| **TP-10** | Policy returns `DENY` | No raw value or protected side effects emitted |
| **TP-11** | Policy returns `INDETERMINATE` / timeout | Never fails open |
| **TP-12** | Vault/KMS unavailable on ingest | Plaintext never stored in app DB, topic, or log |
| **TP-13** | Vault/KMS unavailable on detokenize | Never falls back to static key or skips encryption |
| **TP-14** | Token revoked or expired | Rejected outside lifecycle contract |
| **TP-15** | Two callers concurrently issue stable token for same scope/input | Unique mapping enforced without race-induced corruption |
| **TP-16** | Two tenants share identical email | Scopes never merge mappings or privileges across tenants |
| **TP-17** | Same subject across two HMAC purposes | Pseudonyms separated per contract |
| **TP-18** | Same subject/purpose across multiple events | Stable or rotating strictly per chosen policy |
| **TP-19** | Staging HMAC key presented in production | Identity/key policy rejects cross-environment key |
| **TP-20** | Caller passes forged `subjectId`/email | Never treated as authoritative without verification |
| **TP-21** | Attacker runs email dictionary hash attack on test dataset | Architecture does not rely on unkeyed hashes of low-entropy PII |
| **TP-22** | Low-privilege caller hammers pseudonymize oracle | Authz, rate, and anomaly checks curb abuse |
| **TP-23** | Dataset retains rare timestamps/locations | Privacy review identifies linkage/inference risk |
| **TP-24** | Tokens/pseudonyms sent to two distinct vendors | No global cross-vendor ID outside policy |
| **TP-25** | Event schema adds new raw PII field from ORM | Schema/consumer contracts do not auto-emit raw field |
| **TP-26** | CDC replicates newly added restricted field | Pipeline/ACLs control access before data lake consumption |
| **TP-27** | Logs/traces checked for sentinel emails and raw mappings | No policy-violating data present |
| **TP-28** | Browser needs only masked contact | Response excludes raw fields hidden solely by UI |
| **TP-29** | Customer contact appears in search index | Index/search ACLs and fields match policy |
| **TP-30** | DLQ or support bundle retains old messages | Original data not exposed beyond retention/ACLs |
| **TP-31** | Payment provider token reused for different amount/order | Payment operation authorization and scope block it |
| **TP-32** | Purpose-A token turned into URL/download capability | Grants no access without separate authorization |
| **TP-33** | User loses support role while ALLOW is cached | Detokenization honors revocation/TTL |
| **TP-34** | KMS key rotation and vault re-encryption | Mapping/token lifecycle intact; no raw leaks during migration |
| **TP-35** | HMAC key version rotated | New pseudonyms/bridges/migrations follow ADR; no unauthorized joins |
| **TP-36** | Mapping deleted from primary while backup exists | Retention/erasure handled per policy; no false claims of full erasure |
| **TP-37** | Tenant A tries accessing backups or key admin APIs | IAM/control plane restricts privileges |
| **TP-38** | Detokenization audit checked for raw values/token secrets | Audit holds minimal metadata with proper protection |
| **TP-39** | Authorized user/support views permitted field | Good path returns exact field, creates audit, stays in scope; no false PASS |
| **TP-40** | Analytics joins orders within single approved purpose | Succeeds within scope without raw identifiers |
| **TP-41** | Analytics output joined against simulated public dataset | Evaluates re-identification; never assumes anonymous by default |
| **TP-42** | Service holds valid mTLS yet lacks detokenize permission | Workload identity never replaces field/action authorization |

### 25.1. The Most Important Test Is Not "Does the Token Look Random?"

A token like `ct1_xxx` looks unpredictable, yet if the vault API lets any role call detokenize, data still leaks. Conversely, a stable pseudonym serves analytics well yet causes broad linkability if left unscoped. **Verify required security properties**, not regex patterns or visual entropy.

### 25.2. Test Valid Paths to Prevent False PASS Results

Alongside blocking unauthorized detokenization, include a control test confirming an authorized principal actually detokenizes the single permitted field and emits an audit record. When checking that events omit raw data, confirm events actually published and consumers executed. When checking analytics scope, confirm at least one valid join works within the approved purpose.

## 26. Pre-Deployment Design Review Checklist

- [ ] Does the business goal genuinely require collecting/storing original values, or only statistics?
- [ ] Are data classified and inventoried across raw values, tokens, pseudonyms, mappings, keys, and metadata?
- [ ] Are all plaintext touchpoints mapped: browser/CDN/API, brokers, vaults, backups, logs, and vendors?
- [ ] Are tokenization, pseudonymization, encryption, hashing, masking, and anonymization clearly distinguished?
- [ ] Is pseudonymized data never falsely assumed anonymous or exempt from protection?
- [ ] Is each token clearly typed as an opaque reference or bearer capability, with known scope, TTL, and usage rights?
- [ ] Do token generators use CSPRNG, uniqueness checks, and collision/race handling?
- [ ] Are stable tokens/pseudonyms linkable only within required tenants and purposes?
- [ ] Are canonicalization and identity sources authoritative, never accepting self-asserted subjects?
- [ ] Are HMAC key/domain separation, rotation, key permissions, and oracle abuse controlled?
- [ ] Have quasi-identifiers, frequency/linkage, and re-identification against auxiliary data been analyzed?
- [ ] Are vaults and mappings protected with encryption, IAM, network restrictions, and backup/restore security?
- [ ] Does detokenization enforce verified callers, object/field/purpose authorization, auditing, and rate limits?
- [ ] Are raw values withheld when a notification or payment broker can execute the action directly?
- [ ] Are service accounts, DB roles, KMS permissions, and control planes free of excess privileges?
- [ ] Are messages, CDC, analytics, search, caches, and exports prevented from ingesting full entities/raw PII?
- [ ] Do logging, tracing, exceptions, browsers, and support tools avoid leaking raw data, mappings, or keys?
- [ ] Do vendors operate under explicit contracts, purposes, retention, and vendor-specific pseudonym scopes?
- [ ] Do revocation, key/version rotation, and deletion policies cover secondary copies and backups?
- [ ] Do KMS/PDP/vault errors avoid plaintext fallbacks or default ALLOW?
- [ ] Are negative tests, good-path tests, concurrency, fault injection, and linkage tests implemented?
- [ ] Does the ADR document owners, assumptions, residual risks, and re-review triggers?

Reviews should examine **data lifecycles and capability lifecycles**, not just token-generator functions. Adding an analytics consumer, altering an event schema, opening batch detokenization, widening key scopes, or onboarding a new vendor can all alter the threat model.

## 27. Sample ADR: Tokenization and Pseudonymization for Multi-Tenant SaaS

~~~text
Title:
  Protect customer contacts and payment references via token vault
  and purpose-scoped pseudonyms in multi-tenant SaaS.

Context:
  Order API currently stores emails/phones in the database and full DTOs in events.
  Analytics/fraud/vendors do not need original identifiers yet must join orders.
  Support occasionally needs authorized access to contact details.

Assets and Threat Model:
  Raw PII, payment references, token vault mappings, HMAC/KMS keys,
  analytics datasets, logs, backups, support access, and vendor exports.
  Assume app DB/topics/analysts may suffer unauthorized reads;
  vault service or control plane may be targeted independently.
  Never assume every token is harmless or every pseudonym is anonymous.

Decision:
  - Collect only required fields.
  - Ingress forwards raw contacts to a protected token broker.
  - App DB stores random scoped contact tokens, never raw contacts.
  - Vault mappings are encrypted with dedicated IAM and audits.
  - Analytics uses tenant + purpose + key-versioned pseudonyms.
  - Fraud uses a separate purpose/key; vendors receive restricted datasets.
  - No platform-wide global user hash.
  - Payment operations use provider references and business-scoped actions.
  - Support detokenizes a single field strictly via ticket/role/object policy.
  - Events, logs, traces, CDC, and exports use minimal schemas.

Trust Boundaries:
  B1 client -> ingress: raw data, validation/authentication.
  B2 ingress -> broker/vault: workload auth + scoped tokenization.
  B3 app DB -> analytics: purpose transform and join controls.
  B4 support -> detokenize broker: actor/field/resource authorization.
  B5 broker -> KMS: key-specific encryption/HMAC permissions.
  B6 SaaS -> vendor: data contract, retention, transport, and privacy.
  B7 runtime -> logs/backups: least privilege and retention limits.
  B8 CI/CD -> IAM/keys/policy: separation of duties, auditing.

Invariants:
  No raw PII in app DBs/events/logs per data contracts.
  Tenant A tokens never resolve under Tenant B privileges.
  Pseudonyms from two purposes never become a cross-purpose join key.
  No detokenization without ALLOW across actor/action/resource/field.
  No plaintext fallback when vault/KMS/policy fails.
  Tokens are not permissions; payment capabilities enforce operation checks.
  Audits store no raw data while identifying actor and outcome.

Lifecycle:
  Token issuance/lookup/revocation/deletion and key versions are explicit;
  rotation/re-encryption has controlled migration and rollback;
  retention for vault, events, exports, logs, and backups is defined;
  vendor copies and revocation limits are tracked in the risk register.

Evidence:
  TP-01..TP-42 selected per real use cases, sentinel E2E,
  cross-tenant, cross-purpose, lookup oracle, detokenization authz,
  CDC/log leakage, key rotation, backup/retention, and good-path tests.
  Re-identification review of dataset quasi-identifiers.

Tradeoffs:
  Adds latency and broker/vault dependency, plus rotation complexity;
  analytics joins restricted within approved purposes;
  dramatically reduces raw PII storage sites and DB/topic breach blast radius.

Residual Risks:
  Compromised endpoint/vault/KMS, insider detokenization abuse,
  behavioral re-identification, data already received by vendors,
  capability-bearing payment tokens, key compromise, and backup copies.

Owners:
  Data owners, Privacy/Security reviewers, Platform/KMS,
  Analytics, Support, and Payment domains.
  Re-review upon adding raw fields, purposes, tenant models,
  vendors, detokenize APIs, key rotations, or export pipelines.
~~~

## 28. Common Misconceptions

**"Tokenization and pseudonymization are the same algorithm."** Tokenization replaces values with surrogate tokens; pseudonymization reduces direct attribution to individuals unless separately controlled additional information is used. They can overlap, yet are not synonymous.

**"Once pseudonymized, data is no longer personal data."** Records can still be re-identified, joined, or used to infer sensitive traits. Protection obligations must be assessed under applicable rules and context.

**"Hashing an email with SHA-256 makes it anonymous."** Emails come from a much smaller, guessable space than the digest space. Attackers can run dictionary lookups unless keyed or otherwise protected.

**"HMAC pseudonyms are impossible to identify."** Anyone holding the key, oracle access, mapping tables, or linkable datasets can infer identities; remaining quasi-identifiers also pose risk.

**"Tokens contain no PII, so logging them publicly is fine."** Tokens can enable behavioral correlation or act directly as bearer capabilities. Classify according to true semantics.

**"Storing tokens in the app DB means raw PII exists nowhere else."** API gateways, logs, traces, queues, CDC, backups, and vendors may hold original copies.

**"With a vault, the app can share one detokenize-all credential."** That turns the vault into an over-privileged proxy. Enforce field/resource/purpose authorization and workload IAM.

**"A single global pseudonym improves analytics, so it's always right."** It also enables cross-purpose and cross-tenant tracking. Select the narrowest adequate scope.

**"Key rotation doesn't affect analytics."** Changing HMAC keys normally changes pseudonyms. Plan versioning/migrations or accept historical linkage breaks.

**"Deleting the mapping guarantees data is anonymous."** Copies, legacy keys, behavioral traits, and external sources can still re-identify subjects.

**"Encrypting the token vault replaces authorization."** Encryption protects stored data; any principal with overly broad `Decrypt` permissions can still expose values.

**"Same email means same customer across every tenant."** Separate identities, tenant memberships, and processing purposes.

**"Payment tokens aren't PANs, so theft is harmless."** Some tokens allow charging or accessing payment methods within scoped contexts. Protect operations and merchant credentials.

**"Testing that output lacks emails is enough."** Test events, DLQs, logs, browsers, backups, analytics joins, detokenization oracles, IAM, and re-identification risks.

**"A 403 response proves no data leaked."** Raw values may have entered logs, events, or vendor calls before the response. Tests must inspect side effects and copies.

## 29. Self-Assessment Questions and Exercises

1. How do tokenization and pseudonymization differ in goal and mechanism?
2. Why can a token act as either an ordinary reference or a sensitive bearer capability?
3. How can a dataset containing only pseudonyms and transaction history still identify an individual?
4. How does pseudonymization differ from anonymization during risk evaluation?
5. Why is unkeyed email hashing vulnerable to dictionary attacks despite long digests?
6. What benefit does HMAC provide when generating pseudonyms, and why must the secret key be governed?
7. Why does sharing one HMAC key/purpose platform-wide create tracking risks?
8. Which forms of linkage does domain separation by tenant and purpose curb?
9. If emails change or have equivalent representations, how does canonicalization affect results?
10. Why is a stable internal subject ID often a better source than email in certain use cases?
11. Should identical source data across two tenants receive the same pseudonym? When might exceptions apply?
12. Compare random per-occurrence tokens vs. scope-stable tokens on joins, mappings, and privacy.
13. What problems do CSPRNG, token length, and unique constraints protect against?
14. Can token formatting replace object-level authorization?
15. How does a centralized mapping store become a high-value target?
16. Which parties should hold KMS Decrypt/HMAC permissions, and who should not?
17. List five authorization preconditions before executing a detokenization request.
18. Why does permission to view one customer's email for support not grant batch detokenization?
19. When only sending an email is needed, why is a notification broker often safer than returning raw emails to callers?
20. Should a service presenting valid mTLS automatically be allowed to detokenize anything?
21. How should a DFD mark points where raw data appears prior to tokenization?
22. What risk arises when a tokenized event carries both `customerRef` and `analyticsPseudonymRef`?
23. Why can copy-all CDC expose a newly added column even when REST APIs use strict DTOs?
24. Which paths outside the primary database must be reviewed when deleting raw fields?
25. Analyze a re-identification scenario using timestamps and locations despite changed IDs.
26. When are coarsened granularity, query limits, or additional privacy-enhancing techniques required?
27. What authority can a provider payment token grant, and how does it differ from knowing a card number?
28. Why must you never claim tokenization automatically removes all environments from PCI scope?
29. If the vault is unavailable at ingest, which fallback violates fail secure?
30. When an HMAC key version rotates, list three options for handling historical correlation.
31. After deleting local mappings while tokens were exported to a vendor, what risks remain?
32. Design three negative tests covering cross-tenant detokenization and wrong purpose.
33. Design a sentinel test proving raw contacts never enter topics, DLQs, or logs.
34. Write a positive control test confirming the broker actually functions when authorized.
35. Propose an audience–purpose–field matrix across analytics, fraud, support, and vendors.
36. Draft a short ADR for a token vault and HMAC pseudonyms specifying trust boundaries, owners, rotation, and residual risks.

**Conclusion:** **Tokenization and pseudonymization** curb identifying data across applications, events, analytics, and integrations by substituting original values or using scoped surrogates. Their security value lies not in "random-looking" token strings, but in **data minimization, isolated mapping/key stores, controlled reversal rights, bounded linkage scopes, lifecycle governance, and end-to-end data-flow testing**. Well-designed systems never treat pseudonyms as anonymous by default, never equate tokens with authorization, never fail open when vaults/KMS fail, and never ignore third-party exports. Combined with **least privilege, secure defaults, defense in depth, fail secure, trust-boundary review, and leakage/re-identification testing**, these techniques sharply shrink blast radius while supporting legitimate business needs.
