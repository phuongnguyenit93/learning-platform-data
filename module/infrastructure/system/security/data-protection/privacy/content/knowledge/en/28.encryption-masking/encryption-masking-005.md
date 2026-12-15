# Tokenization: Replacing Sensitive Data with Tokens

## 1. What Problem Does Tokenization Solve?

In a multi-service system, personal data is often copied from the collection point to transactional databases, analytics systems, customer support services, and integration partners. Every copy increases the number of places where data can be exposed. However, many services only need a **stable reference to a person or value**, not the original value itself.

**Tokenization** is a technique that replaces a sensitive value with a representative value called a **token**. Systems continue processing, storing, or transmitting the token wherever the original data is not needed. When a legitimate need and authorization exist, a dedicated component can **detokenize** to retrieve the original value.

Illustrative example:

| Field | Value before tokenization | Value used in order service |
| --- | --- | --- |
| Customer email | `lan.nguyen@example.test` | `tok_email_W8sP2qvM6nY4` |
| Phone number | `+84 901 234 567` | `tok_phone_B4eR9mK2vQ7x` |
| Internal customer ID | `CUS-48291` | `tok_customer_C7nQ5rT8sP2z` |

The tokens above are examples only, not outputs of a specific cryptographic algorithm. The order service can link records using tokens without storing emails or phone numbers. The notification service, when permitted, requests the tokenization system to retrieve the original email right when sending is needed.

In the context of **data protection and privacy**, the goal of tokenization is to **reduce the spread of personal data, limit where original data is visible, and narrow the impact of a data breach**. This technique supports *Privacy by Design*, though it does not replace requirements for specifying processing purposes, establishing a valid processing basis, being transparent with data subjects, or fulfilling their rights.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain how tokenization works and distinguish tokens from original data.
2. Select a token type suited to the usage purpose and threat model.
3. Distinguish tokenization from encryption, hashing, masking, and anonymization.
4. Design tokenization/detokenization flows with access controls and audit logs.
5. Integrate tokenization into personal data collection, sharing, retention, and deletion workflows.

## 2. Components and Operating Principles

In a **vault-based tokenization** model, key components include:

- **Original data (plaintext/sensitive value):** the real value needing protection, such as an email or account number.
- **Token:** a surrogate identifier generated for use in place of the original data. Secure tokens are typically generated using a cryptographically secure random number generator (CSPRNG), making them hard to guess and hard to enumerate.
- **Tokenization service:** the service receiving tokenization or detokenization requests and enforcing access policies.
- **Token vault:** the store holding the `token → original data` mapping along with context such as organization, purpose, and retention period. Original values in the vault still need encryption and protection.
- **Policy engine and audit log:** components that decide who may tokenize/detokenize under what conditions, and record events for auditing.

Example of a *conceptual* mapping record:

```json
{
  "token": "tok_email_W8sP2qvM6nY4",
  "tenant_id": "org_42",
  "purpose": "order_notification",
  "value_encrypted": "<ciphertext managed by vault>",
  "expires_at": "2027-06-30T00:00:00Z"
}
```

The `value_encrypted` attribute indicates that the original value is encrypted before storage. Real implementations also require cryptographic metadata, key management configuration, and appropriate access conditions. Never place plaintext or encryption keys into business service messages or logs.

### Typical Processing Flow

```mermaid
sequenceDiagram
    actor U as Data Subject
    participant A as Collection App
    participant T as Tokenization Service
    participant V as Token Vault
    participant O as Order Service
    participant N as Notification Service

    U->>A: Provides email for stated purpose
    A->>T: Tokenize(email, purpose, context)
    T->>T: Check permissions and policies
    T->>V: Store mapping securely
    V-->>T: Confirm
    T-->>A: Return token
    A->>O: Store token with order
    O->>N: Request notification using token
    N->>T: Detokenize(token, send purpose)
    T->>T: Authenticate, authorize, record audit
    T->>V: Read original value per permission
    V-->>T: Protected value
    T-->>N: Original email over secure channel
    N-->>U: Send notification
```

Key point to note: **a token is not an obfuscation that can be reversed simply by looking at the token string**. In a vault-based model, retrieving the original value depends on the mapping vault and service usage permissions. At the same time, the email still appears transiently at the collection application and the notification service; both points are also within the scope requiring protection.

## 3. Tokenization Variants

### 3.1. Random Tokens vs. Consistent Tokens

| Type | How it works | Benefit | Trade-off |
| --- | --- | --- | --- |
| **Random, one token per call** | The same original value can receive a different token on each call | Limits inferring that two records contain the same value | Requires a separate linking mechanism if the business needs reconciliation or grouping |
| **Consistent within a scope** | Within a defined scope, the same value receives the same token | Supports exact search, reconciliation, and record linking | Reveals duplicate patterns; if shared broadly, allows tracking a person across systems |
| **Consistent per purpose/partner** | The same value receives different tokens across purposes or partners | Reduces data linkability between parties | Increases mapping count and management complexity |

For example, a customer can be assigned `tok_crm_...` in the customer care service and `tok_analytics_...` in the analytics warehouse. Without access to the mapping service, the two sides cannot easily join records on the same token. Token generation rules must rely on **genuinely needed usage scope**, not defaulting to a single enterprise-wide token.

For consistent tokens, never generate tokens by taking part of the original data directly, Base64 encoding, or prepending prefixes to identifying numbers. Those methods produce predictable surrogates and fail to provide the desired level of protection.

### 3.2. Vault-Based vs. Vaultless

**Vault-based:** the token is a surrogate identifier while the original value is kept in a secure mapping vault. This separates original data from business systems, enables mapping revocation, and enforces centralized access policies. In return, the vault must be strictly protected, kept highly available, and scaled with load.

**Vaultless:** some solutions generate replacement values via key-based reversible cryptographic transformations without maintaining individual mapping pairs. They may use techniques like Format-Preserving Encryption (FPE). The term "vaultless tokenization" varies by vendor; technically, many solutions fall under reversible encryption. Examine the specific algorithms, key management, and access policies rather than assuming every product labeled "tokenization" has identical security properties.

### 3.3. Format-Preserving Tokens

Sometimes legacy systems only accept fixed-length numeric strings or a specific format. Format-preserving tokens ease integration, yet **preserving format does not preserve confidentiality**. Small value domains, check-digit validation rules, and retaining a few characters of the original data can leak information to attackers. Unless business needs require it, prefer tokens carrying no characteristics of the original value.

## 4. Distinguishing Data Protection Techniques

| Technique | Mechanism | Can original data be retrieved? | Key points to note |
| --- | --- | --- | --- |
| **Tokenization** | Replaces value with a token using a vault or controlled transformation | Potentially, if design supports it and permission exists | Protection depends on vault/keys, detokenization permissions, and linking scope |
| **Encryption** | Transforms data using cryptographic algorithms and keys | Yes, with the appropriate key | Protects data at rest/in transit; decryption points still see original data |
| **Hashing** | Generates a hash digest from data | No direct un-hash operation | Low-entropy values like phone numbers are vulnerable to dictionary attacks if hashed simply; salt or HMAC depends on the problem |
| **Masking** | Hides part or all of a value on display | Displayed version usually cannot be fully recovered; original may remain elsewhere | Suitable for UIs, reports, and logs, but does not protect the underlying data store |
| **Anonymization** | Eliminates or reduces personal identifiability to meet applicable criteria | Not expected to be re-identified by reasonable means within the assessment context | Hard to achieve if data remains linkable to other sources; requires re-identification risk assessment |

Tokenization is often a form of **pseudonymization** when a way to link the token back to a specific person still exists. Therefore, **a token can still be personal data** if it can identify or link to a data subject directly or indirectly. Never assume a dataset containing tokens is anonymous or exempt from privacy protection obligations.

A common point of confusion: a JSON Web Token (JWT) used in authentication is also called a "token", but usually carries authentication claims and its payload can be decoded using standard Base64URL; **a JWT is not automatically a token for substituting personal data**. Never place secret personal data inside a JWT just because the string looks hard to read.

## 5. Placing Tokenization in the Personal Data Lifecycle

Tokenization is most effective when designed upfront under **Privacy by Design** principles. It must serve a specific processing purpose while working alongside data minimization, access limitation, retention periods, and enabling data subject rights.

| Stage | Design decision | Role of tokenization |
| --- | --- | --- |
| **Purpose specification** | Clarify why email, phone number, or identifier is needed; who truly needs to read it | Choose fields to tokenize, token scope, and who can detokenize |
| **Collection** | Request only necessary fields and give clear notice of use | Tokenize as early as reasonable after valid collection |
| **Storage** | Determine where originals reside and where only surrogates reside | Keep originals in a protected vault; other systems store tokens |
| **Use** | Open original data only for needed tasks and moments | Controlled detokenization by permission, purpose, and context |
| **Sharing** | Assess each partner's needs and data linkability risks | Issue tokens per partner or purpose; restrict detokenization permissions |
| **Retention** | Set distinct periods for originals, mappings, and logs | When purpose ends, revoke/delete mappings and copies per policy |
| **Data rights requests** | Verify requests for access, correction, deletion, or processing restriction | Maintain a way to find all tokens related to a subject and fulfill requests within proper scope |

Two particularly important principles:

1. **Collection minimization precedes tokenization.** If a data field is unnecessary, do not collect it; do not over-collect simply because it can be tokenized.
2. **Deleting a mapping does not mean every copy has vanished.** If the original email remains in logs, queues, backups, caches, or partner systems, those locations must be handled per applicable policy.

## 6. Designing APIs and Detokenization Policies

Example of a controlled tokenization API (illustrating contract only, not a mandatory standard):

```http
POST /v1/tokens
Authorization: Bearer <short-lived-service-credential>
Content-Type: application/json

{
  "field_type": "email",
  "value": "lan.nguyen@example.test",
  "purpose": "order_notification",
  "tenant_id": "org_42"
}
```

Successful response:

```json
{
  "token": "tok_email_W8sP2qvM6nY4",
  "scope": "org_42:order_notification"
}
```

Detokenization is a higher-risk operation: it brings original data back into a system. Therefore, requests must carry service identity, organization scope, business reason, and target token; never let a service declare "I have permission" in the request body and trust it blindly. Access policies must derive from authenticated identities and independently managed configurations.

```http
POST /v1/tokens/resolve
Authorization: Bearer <short-lived-service-credential>
Content-Type: application/json

{
  "token": "tok_email_W8sP2qvM6nY4",
  "purpose": "send_order_notification",
  "request_id": "req_8127"
}
```

Minimum internal service flow:

```text
tokenize(value, requester, purpose, tenant):
    assert authenticated(requester)
    assert policy.allows_collect_and_tokenize(requester, purpose, tenant)
    assert input_valid_for_field(value)
    token = "tok_" + cryptographically_secure_random_identifier()
    vault.store_unique(token, encrypt(value), tenant, purpose, retention_rule)
    audit.record("tokenize", requester, tenant, purpose, outcome="allowed")
    return token

detokenize(token, requester, purpose, tenant):
    assert authenticated(requester)
    record = vault.lookup_in_tenant(token, tenant)
    assert record.exists_and_not_expired()
    assert policy.allows_detokenize(requester, record, purpose)
    audit.record("detokenize", requester, tenant, purpose, outcome="allowed")
    return decrypt_in_protected_environment(record.encrypted_value)
```

This is **pseudocode describing enforcement checkpoints**, not a production-ready library. Real systems must also fail closed on errors, log denied access attempts, prevent token guessing, monitor anomalies, protect concurrent accesses, and meet encryption/key management requirements. Avoid returning overly detailed error messages distinguishing between "token exists" and "which subject owns the token," as this can create a data probing side channel.

### Practical Authorization Rules

- **Service-to-service authentication:** use service identities and short-lived credentials; never share a system-wide API key.
- **Least privilege:** reporting services reading only tokens cannot detokenize; notification services can only detokenize information types needed for sending.
- **ABAC/RBAC:** combine roles with contextual attributes such as tenant, environment, purpose, field type, caller origin, and time window.
- **Separation of duties:** separate application admin, vault admin, and key admin; privileged tasks require approval where appropriate.
- **Audit:** record who, when, protected token or reference ID, purpose, outcome, and request ID; never log plaintext or access secrets.
- **Rate limiting and anomaly detection:** restrict bulk token probing or sudden spikes in detokenization requests.

## 7. Secure Tokenization Does Not Stop at Generating Tokens

### 7.1. Sufficiently Random and Unpredictable

Sequential tokens like `USER-000001`, tokens computed from phone numbers, or tokens created with standard random functions can be easily enumerated. Generate tokens with sufficient randomness for the threat model—typically at least around **128 bits of entropy** for high-security random identifiers—using a CSPRNG; enforce uniqueness constraints in the vault to control collisions. Descriptive prefixes (such as `tok_email_`) can help operations but must not contain parts of original personal data.

### 7.2. Trust Boundary Separation

Business services, analytics warehouses, and the token vault should reside in separate permission domains. If a single technical account can read the business database and dump the entire vault, tokenization loses nearly all benefit when that account is compromised.

Data transmission must go over appropriate secure channels; original data must be encrypted at rest in the vault; keys must be managed separately with rotation and recovery mechanisms per policy. Vault backups are also sensitive assets. A vault outage can deprive the system of detokenization capability, so a tested availability and recovery plan is essential.

### 7.3. Preventing Unintended Linkability

Consistent tokens can turn into tracking identifiers. If two partners both receive `tok_customer_AAA` for the same person, they can join datasets even without knowing the real name. Hence, consider scoping tokens by tenant, partner, or purpose. Avoid exposing global tokens in URLs, analytics tools, telemetry, and advertising systems.

### 7.4. Preventing Leaks at Entry and Exit Points

Tokenization does not hide plaintext where it is freshly entered, where it is detokenized, or in memory while applications process it. Controls must span browsers, backends, queues, caches, background jobs, emails, logs, APM, and customer support tools. Staff screens should show masked data whenever viewing the full value is unnecessary.

## 8. Risks and Mitigations

| Scenario | Why it can happen | Recommended mitigation |
| --- | --- | --- |
| Attacker reads order table containing tokens | Business service is compromised | Unpredictable random tokens, isolated vault, no original data in the same table |
| Service account calls `detokenize` in bulk | Overly broad permissions or leaked service credential | Scope limits by purpose/field/tenant, rate limits, alerts, and permission revocation |
| Two parties join profiles using the same token | Consistent token used cross-system | Scope-bound tokenization and data linkability risk assessment |
| Tokens appear in URLs, logs, or third-party tools | Uncontrolled logging and telemetry rules | Avoid placing sensitive tokens in URLs, sanitize logs, limit third-party transmission |
| Mapping vault or keys are compromised | Vault is not isolated or misoperated | Encrypt at rest, independent key management, authorization, monitoring, restore testing |
| Original data still lingers in caches and backups | Failure to inventory the full data lifecycle | Data flow mapping, TTL policies, deletion workflows, and backup handling |
| Token has a predictable structure | Sequential generation or retaining too much original data | CSPRNG, collision checks, format review, and enumeration testing |
| Vault experiences an outage | Detokenization depends on a central point | HA design, blast radius limits, disaster recovery, fallback plan when unavailable |

Do not evaluate effectiveness merely by saying "the table no longer contains emails." Check **what permissions a hypothetical attacker holds**, what data remains at endpoints, which data sources tokens can link across, and which paths lead to detokenization.

## 9. Design Example: Ordering and Delivery Notifications

Suppose a retail platform needs to store orders, allow customers to view purchase histories, and send delivery notifications. Only the notification service is allowed to use email addresses; the analytics warehouse only needs order counts by customer segment.

**Design without data minimization:** the orders table holds full email, phone number, and address; this information is copied to analytics, support systems, and numerous reports. Every copy must be protected at a commensurate level.

**Design with tokenization:**

1. The application collects only required info, displays an appropriate data processing notice, and sends sensitive fields to the tokenization service over a protected channel.
2. The vault holds mappings and processing scope metadata. The order service receives only `customer_token`, `email_token`, and necessary transaction attributes.
3. The analytics system uses analytics-scoped tokens alongside aggregated or reduced-detail data where feasible. It has no detokenization permissions.
4. When a notification must be sent, the authenticated notification service requests detokenization of `email_token` within the order scope; the result is used solely for the sending task.
5. When retention expires or a valid data subject request arrives, data governance workflows locate related records, apply retention conditions, and process mappings, original data, copies, and tokens within the required scope.

Business table example:

```sql
CREATE TABLE orders (
    order_id         VARCHAR(40) PRIMARY KEY,
    customer_token   VARCHAR(120) NOT NULL,
    email_token      VARCHAR(120),
    created_at       TIMESTAMP NOT NULL,
    order_status     VARCHAR(30) NOT NULL
);

-- Order service queries only by token, storing no original email.
SELECT order_id, order_status
FROM orders
WHERE customer_token = :authorized_customer_token;
```

Note: the token in the query is an input already checked against the requester's permissions, not an arbitrary value trusted just because it matches token format. The database still needs account- and record-level access controls. If the problem requires searching by email, the design must establish an authorized lookup point rather than letting every service access the vault.

**Value achieved:** an exposure of the `orders` table reveals order info and relationships inferable from tokens, yet does not directly expose original emails from tokenized columns. Actual risk reduction depends on vault isolation, detokenization permissions, and auxiliary data remaining in the table.

## 10. Sharing Data with Third Parties

When providing data to shipping, payment, audit, or analytics partners, distinguish three cases:

- **Partner does not need to identify individuals:** prefer aggregated or appropriately anonymized data instead of providing tokens usable to track individuals.
- **Partner needs to link records without needing original values:** partner-specific tokens can be issued, limiting usage scope and granting no detokenization permissions.
- **Partner must perform a task requiring original values:** provide only necessary fields via a protected flow, binding purpose, access permissions, processing duration, retention, and deletion.

Never treat sending tokens as inherently safe for unrestricted sharing. A fixed token combined with timestamps, locations, transaction histories, or external data sources can still re-identify a subject. For payment services, use tokenization mechanisms operated by compliant payment providers where appropriate instead of building your own payment card vault without commensurate need and control capability.

## 11. Retention, Revocation, Rectification, and Data Deletion

Because tokens are references, changing original data must be handled via authorized, auditable workflows. For example, changing an email can update the existing mapping or issue a new token depending on business purpose, scope rules, and linkability risk. If a token has been shared across multiple systems, changing or revoking it requires synchronization workflows to prevent continued use of stale values.

Distinguish three actions:

| Action | Effect | What to verify |
| --- | --- | --- |
| **Token deactivation** | Rejects detokenization or token usage in new flows | Whether old token copies could still be abused as identifiers |
| **Deleting mapping in vault** | Eliminates lookup path to original value via deleted mapping | Whether original value remains in other sources, backups, or caches |
| **Deleting subject-related data** | Applies deletion request across in-scope systems and copies | Valid retention obligations, proof of handling, and partner workflows |

A token that can no longer be detokenized may still appear in transaction records and remain capable of linking information. Hence, retention and deletion policies must address **both tokens and original data**. For backups that cannot be modified immediately, define retention periods, isolation methods, safeguards preventing deleted data from being restored into live systems, and handling procedures during recovery. Never promise "complete erasure" based solely on deleting a single mapping row.

## 12. Selection and Implementation Criteria

Before implementation, product, security, and data governance teams should align on:

1. **Fields and purpose:** which values genuinely need tokenization; which should be dropped from collection or aggregated from the start?
2. **Linking scope:** does the token need to be consistent within a session, a purpose, a tenant, or a partner?
3. **Detokenization needs:** which services are allowed to view original values, when, and to perform what action?
4. **Security boundaries:** which points does original data pass through; how are the vault, keys, logs, caches, and backups protected?
5. **Performance and availability:** tokenization/detokenization frequency, latency, scalability, vault outages, and recovery options?
6. **Lifecycle and individual rights:** how to find, provide, correct, revoke, and delete data linked to a subject upon valid request?
7. **Privacy impact assessment:** do tokens create data linkability risks, behavioral inference, or out-of-purpose sharing; are mitigating controls sufficient?

For existing systems, map data and access flows first, then migrate field groups to tokenization using controlled compatibility mechanisms. Check services directly reading original data, data exported to reports, and data lingering in logs; otherwise, converting new columns to tokens may leave sensitive copies in legacy systems.

### Design Self-Assessment Scenarios

A product team proposes using the same `customer_token` across CRM, orders, advertising, and partner reporting because joining data will be easier. This is a signal to re-evaluate linking purposes and permissions: **a global token increases the ability to merge personal profiles across systems**. A better approach is assessing each reconciliation need, issuing scoped tokens, and allowing only authorized services to perform joins with proper basis and permission.

Another scenario: the engineering team replaced phone numbers in the database with tokens, yet API logs still save requests containing raw numbers. The accurate conclusion is that tokenization **has not achieved commensurate risk reduction across the whole data flow**. Sensitive fields must be masked or stripped from logs, old log records handled per policy, and caches, queues, error trackers, and backups inspected further.

## 13. Conclusion

Tokenization is a way to **replace sensitive data with managed references**, enabling systems that do not need original values to keep operating without holding extra plaintext copies. Protective effectiveness comes from combining unpredictable tokens, secure mapping vaults/keys, detokenization permission limits, and controlled data linking scope.

In a privacy protection strategy, use tokenization alongside **collection minimization, transparent notice, sharing controls, time-bounded retention, exercising data subject rights, and privacy impact assessment**. A token is a useful risk-reduction tool; by itself, it does not prove that data is anonymous or that all data protection obligations have been met.
