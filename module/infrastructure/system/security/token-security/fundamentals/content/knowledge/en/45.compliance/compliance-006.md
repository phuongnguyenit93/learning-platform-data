# Pseudonymous Subjects

## Objectives

Security tokens need to identify a subject so APIs can enforce access permissions, record actions, and correlate requests within a permitted scope. However, placing email addresses, phone numbers, or customer IDs directly inside tokens increases the amount of personal data appearing in logs, traces, caches, analytics systems, and token-receiving services.

A **pseudonymous subject** represents the subject using a pseudonymous identifier—typically an opaque string that does not directly reveal real-world identity. This identifier lets systems recognize the same subject within a designed scope while reducing direct sharing of identifying data across components.

After this lesson, you can:

- Explain the role of the `sub` claim and its relationship to `iss` in JWT/OIDC.
- Distinguish public subjects and pairwise subjects in OpenID Connect.
- Design stable, PII-free subjects with clear usage boundaries.
- Distinguish pseudonymization from anonymization and understand compliance boundaries.
- Prevent cross-linking users across tenants, clients, or processing purposes.
- Protect mapping tables, HMAC keys, logs, metrics, traces, and audit data.
- Build tests for subject stability, collision resistance, scope boundaries, and privacy.

## 1. Why Should Subjects Be Pseudonymous Identifiers?

A JWT can contain the `sub` claim to identify the subject represented by the token. If a system puts an email address directly into `sub`, every resource server, log collector, or observability tool receiving the token can read that email. JWTs are typically only Base64URL-encoded and signed; signatures do not conceal payload contents.

Example to avoid:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "nguyen.van.a@example.test",
  "aud": "orders-api",
  "scope": "orders:read"
}
~~~

A better design uses an opaque subject:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "usr_7f91d2a4c8e64b1a",
  "aud": "orders-api",
  "scope": "orders:read"
}
~~~

A pseudonymous subject does not inherently reveal the user's email or name. The resource server uses this subject to look up permission relationships or data within its authorized scope.

Still, a pseudonymous subject can link activities of the same person. If a mapping table links the subject to a real account, or if auxiliary data enables re-identification, the subject remains data linkable to an individual. **Pseudonymization reduces direct identifiability; it does not automatically make data anonymous.**

### Which Questions Does Subject Answer?

| Component | Role | Should Not Be Confused With |
| --- | --- | --- |
| `sub` | Subject identifier within a defined issuer/profile scope | Email, username, or mandatory global ID |
| `iss` | Issuer identifier | Tenant ID |
| `aud` | Token recipient / resource server | Subject or logged-in client |
| `client_id` / `azp` | Client application identifier per profile | User subject |
| `tenant_id` / `tid` | Tenant context if defined by the issuer | Replacement for `sub` |
| `scope` / `roles` | Granted permissions or scopes | Subject identity |

In multi-issuer systems, never use `sub` alone as a global key. The `(iss, sub)` pair identifies the subject within the issuer's namespace. Two different issuers can issue the exact same `sub` string for two different people.

## 2. Public Subjects and Pairwise Subjects in OIDC

OpenID Connect defines two major subject identifier types:

- **Public subject:** the same user receives the same `sub` when signing in across clients belonging to the same issuer.
- **Pairwise subject:** the same user receives different subjects for clients belonging to different sectors. This reduces the ability of clients to independently correlate a user's activities across services.

Example:

| Real User | Client / Sector | Subject |
| --- | --- | --- |
| Account A | `shop.example.test` | `p_91a0...` |
| Account A | `support.example.test` | `p_4c82...` |
| Account A | `billing.example.test` | `p_7e10...` |

These applications can authenticate the same account yet cannot simply compare `sub` to tell it is the same person if the provider uses pairwise subjects. Linking across applications requires an authorized mechanism and permitted purpose, such as a backend identity service with proper access controls.

### Sector Identifier

In OIDC, pairwise subjects are computed by sector identifier. For web clients, the sector is typically determined from the host of registered redirect URIs; clients may use `sector_identifier_uri` per OIDC rules to group redirect URIs. Clients in the same sector can receive the same pairwise subject for a user, whereas clients in different sectors receive different values.

Do not treat a tenant hostname, API audience, or `client_id` as a sector identifier unless the OIDC configuration specifies it. Verify exactly how your Identity Provider implements public/pairwise subjects and sectors.

### Why Is Pairwise Useful?

Pairwise subjects limit token recipients from assembling user profiles across multiple applications on their own. For instance, an online store and a support system may have no need to know the same person uses both services. If both receive a global `sub`, joining datasets becomes easier than necessary.

Pairwise subjects do not prevent all forms of linkage. Other attributes such as email, phone number, IP address, device, timing, or custom claims can still expose connections. Privacy reviews must inspect the entire payload and observable telemetry, not `sub` alone.

## 3. Designing Pseudonymous Subjects for Access Tokens

A well-designed subject should have these properties:

1. **Opaque:** contains no email, name, phone number, employee ID, or guessable ID.
2. **Stable within the required scope:** the same principal receives the same subject within the same issuer/purpose/sector if the contract requires stability.
3. **Scoped:** do not reuse one global subject across all tenants, clients, and purposes when cross-linking is unnecessary.
4. **Non-reusable:** when an account is deleted or a subject is retired, never reassign that value to someone else.
5. **Hard to guess:** avoid sequential integers, plain email hashes, or encryption reversible with common keys.
6. **Issued by a trusted source:** resource servers use the subject only after verifying the token, issuer, and audience.
7. **Not changed arbitrarily:** changing subjects can break data relationships, audit trails, and permissions bound to the old subject.

For example, an internal API can store the relationship:

~~~text
(issuer_alias, subject, tenant_id) -> internal_principal_id
~~~

Relationship keys must reflect the identity model accurately. If `sub` is pairwise per client, the backend needs the issuer and sector/client context per contract before performing lookups. Never strip scope components and use `sub` alone as the key.

### Subjects in Access Tokens and ID Tokens

OIDC ID tokens assert login identity to the client; `sub` in an ID token is the subject identifier per issuer and subject type. Access tokens target resource servers and can carry `sub` per the corresponding profile/issuer.

Do not assume `sub` in every access token always equals `sub` in the ID token, especially with token exchange, delegation, service accounts, or dedicated profiles. Follow the authorization server contract. Resource servers should not infer a human user from `client_id` when the token represents an application or service principal.

## 4. Approaches for Generating Pseudonymous Subjects

### Approach A — Random Identifiers and a Mapping Table

The identity service generates a sufficiently strong random value—such as a random UUID or long random string—and stores the mapping:

~~~text
principal_id (internal) | issuer | sector | pseudonymous_sub
------------------------|--------|--------|-----------------
P-10042                 | idp-1  | shop   | p_a83f...
P-10042                 | idp-1  | support| p_71c2...
~~~

Advantages:

- Does not expose internal ID structures.
- Naturally produces distinct pairwise subjects per sector.
- Allows controlled revocation or mapping updates.
- Simplifies lifecycle management and account merges/splits.

Disadvantages:

- Requires storing and protecting mapping data.
- Must handle transactions, backups, recovery, and synchronization during issuance.
- The mapping table becomes a sensitive asset because it links pseudonyms to real identities.

This is often the most governable option when systems need pairwise subjects, multiple issuers/tenants, or complex identity change workflows.

### Approach B — Scoped HMAC

Deterministic pseudonyms can be derived using HMAC with a server-side secret key:

~~~text
subject = base64url(
    HMAC-SHA-256(
        K_scope,
        issuer || 0x00 || sector || 0x00 || internal_subject
    )
)
~~~

Where:

- `K_scope` is a securely managed secret key separated by scope or version.
- `issuer` and `sector` prevent the same internal ID from producing the same pseudonym across different scopes.
- `internal_subject` is a stable internal identifier, never arbitrary client-supplied input.
- Outputs are issued only by the identity service; never distribute the HMAC key to resource servers.

HMAC prevents guessing values if the key is strong and protected. However, HMAC does not encrypt the original data and provides no reverse decryption. If a principal must be looked up from a subject, the system needs a mapping or must recompute given the principal and key.

Never run plain SHA-256 directly over emails or phone numbers. Those inputs have low entropy and are vulnerable to dictionary attacks; public salts still fail to stop guessing common values. HMAC with a server-managed secret is better for deterministic pseudonyms, yet still requires linkability analysis and key governance.

### Comparing Approaches

| Criterion | Random + Mapping | Scoped HMAC |
| --- | --- | --- |
| Pairwise subject creation | Natural via per-sector mapping | Requires sector in HMAC input |
| Reverse lookup to principal | Yes, via protected mapping table | Requires mapping or recomputing with key and principal |
| Subject rotation | Can issue new values and manage aliases | Changing key/scope changes output |
| Storage dependency | Higher | Can be lower when only recomputation is needed |
| Key management | No pseudonym-derivation key needed, but mapping needs protection | Requires secrets, rotation, and versioning |
| Account merge/split handling | Flexible via mapping | Requires extra rules and mappings |
| Linkability risk | If shared mappings/IDs span multiple contexts | If same key and inputs span multiple scopes |

No approach automatically satisfies every requirement. Choose based on purpose, operational capabilities, required linking boundaries, and legal obligations.

## 5. Pseudonymization Is Not Anonymization

Pseudonymization replaces direct identifying information with another identifier. Whenever auxiliary data or keys exist to link back to an individual, the data can still be re-identified.

Examples:

- `sub = p_a83f...` does not directly state who the user is.
- A mapping table `p_a83f... -> account 10042` identifies the user.
- A log dataset containing subject, IP, timestamps, and detailed behavior may allow inferring identity even without a mapping table.
- If the same pseudonym spans multiple services, those services can link activity histories.

Therefore, a pseudonymous subject is a **data protection safeguard**, not an exemption from personal data protection obligations.

### Compliance Principles to Apply

Depending on applicable laws and organizational roles, evaluate principles such as:

- **Data minimization:** include only necessary claims in tokens.
- **Purpose limitation:** use subjects strictly for defined purposes; do not repurpose for out-of-scope tracking.
- **Storage limitation:** enforce retention periods on mappings, events, logs, and linked data.
- **Integrity and confidentiality:** restrict access, encrypt stored data, and protect keys.
- **Accountability:** maintain records of design, purpose, mapping access, and change decisions.
- **Privacy by design/default:** do not share direct identifiers or enable cross-linking by default unless necessary.

Under GDPR, pseudonymized data can still be personal data when attributable to a natural person via additional information. Organizations must assess processing bases, controller/processor roles, notice obligations, data subject rights, and impact assessment requirements where applicable. Specific requirements must be verified against applicable law and organizational legal counsel; never conclude that swapping an email for a random string alone achieves compliance.

## 6. Protecting Mapping Tables and Pseudonym Keys

If a system maintains mappings from pseudonymous subjects to internal principals, that data is highly sensitive.

Controls:

1. **Separation of privileges:** ordinary resource servers need only the verified subject; they do not need global mapping read permissions.
2. **Least privilege:** only the identity service or approved workflows may query mappings.
3. **Encryption at rest:** protect databases, backups, snapshots, and exports.
4. **Access auditing:** record who accessed mappings, purpose, timestamp, and outcome; avoid logging unnecessary sensitive data.
5. **Environment isolation:** never share keys or mappings across development, staging, and production.
6. **HMAC key protection:** store keys in KMS/HSM or an appropriate secret manager; restrict usage permissions and enforce rotation.
7. **Keep mappings out of tokens:** tokens carry only the pseudonymous subject, never internal principal IDs or linking tables.
8. **Intentional retention:** delete or restrict mappings when purposes end, while handling mandatory retention and audits per policy.

### Managing HMAC Key Rotation

If subjects are computed directly from HMAC, changing the key produces new pseudonyms. Key versions can be tracked:

~~~text
subject format: ps_v2_<base64url-hmac>
key version: v2
scope: issuer + sector
~~~

However, do not abruptly change every user's subject upon rotating keys. Determine:

- Must old subjects remain resolvable during a transition period?
- Can new subjects be recomputed from internal principals?
- How long do old tokens remain valid?
- Do databases and caches support old/new aliases?
- Do audit systems need old subjects to query historical events?
- Is there a risk of two key versions creating inconsistent mappings?

One pattern stores mappings across principal, sector, and subject version—issuing new subjects for new tokens, accepting old subjects during a bounded transition window, and retiring them on schedule. Keeping aliases must have a clear purpose and expiration, not become permanent uncontrolled linkage.

## 7. Using Subjects in Authorization and Multi-Tenant Systems

A pseudonymous subject identifies the principal within an issuer's scope; it does not establish tenant context or data permissions on its own.

An access decision may require these factors:

~~~text
verified issuer
+ verified subject
+ authenticated tenant context
+ resource ownership / membership
+ scope or role
+ requested action
~~~

Example token received and verified by an API:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "p_7f91d2a4c8e64b1a",
  "aud": ["orders-api"],
  "tenant_id": "tenant-acme",
  "scope": "orders:read"
}
~~~

The API must verify:

- Signature, issuer, audience, timestamps, and token profile are valid.
- `sub` is interpreted within `iss`'s namespace.
- `tenant_id` (if present) was issued by a trusted issuer and matches policy, or the tenant is resolved via server-side membership.
- The principal holds `orders:read` permission within that tenant.
- Data queries are scoped by the authenticated tenant context.

Never use subject as tenant ID. Never use tenant ID in place of subject. Never assume a user belongs to only one tenant. When the same user holds multiple tenant memberships, policy must establish the active tenant for each request.

### Avoiding Cross-Issuer Subject Collisions

Two issuers can issue the same `sub`, or one issuer can issue subjects per pairwise sector. Data keys should include a namespace:

~~~text
principal_key = (issuer_id, subject_type, subject_value)
~~~

If accounts must be linked across two issuers, do so via an authenticated account-linking workflow with appropriate consent/processing basis and auditing. Never merge two accounts merely because emails match or `sub` strings look identical.

## 8. Protecting Subjects in Logs, Metrics, and Traces

Pseudonymous subjects can still track a person's behavior over time. Therefore, do not send `sub` to every telemetry system by default.

| Channel | Recommendation |
| --- | --- |
| Application logs | Log only when needed for investigation; use scoped references with restricted access |
| Security audit events | Record pseudonymous subjects or necessary references, issuer alias, action, and outcome |
| Metrics | Never use `sub` as a label; use outcome, service, client class, and bounded enums |
| Distributed traces | Do not add `sub` to spans/baggage by default; use random request correlation IDs |
| Error responses | Never return subjects, mappings, or internal account info to clients |
| Analytics | Prefer aggregated data; limit cross-purpose linkability |

If investigations need a stable correlation ID, derive a dedicated audit reference rather than reusing global `sub`. That reference still requires access controls and retention limits. Never hash `sub` with SHA-256 and assume the output is anonymous; if inputs are guessable, hashes can be brute-forced and still allow linking.

## 9. Java Example: Generating Sector-Scoped HMAC Subjects

The example below illustrates HMAC-SHA-256 with a system-managed secret. In production, keys must come from KMS/HSM or a secret manager—never hardcoded in source code, committed config files, or tokens.

~~~java
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

final class PseudonymousSubjectFactory {

    private final SecretKey key;

    PseudonymousSubjectFactory(SecretKey key) {
        this.key = key;
    }

    String create(
        String issuer,
        String sector,
        String internalSubject
    ) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(key);

            String input = issuer + "\u0000"
                + sector + "\u0000"
                + internalSubject;

            byte[] digest = mac.doFinal(
                input.getBytes(StandardCharsets.UTF_8)
            );

            String encoded = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(digest);

            return "ps_v1_" + encoded;
        } catch (Exception ex) {
            throw new IllegalStateException(
                "Cannot create pseudonymous subject", ex
            );
        }
    }
}
~~~

The `\u0000` byte separates input components to prevent ambiguity during string concatenation. The `v1` prefix identifies the rule/key version. `internalSubject` must come from a trusted identity store, never from an unauthenticated request.

This snippet does not address key management, mappings, rotation, or data deletion—it only illustrates the computation. If using OIDC pairwise subjects, follow the specification and provider sector configuration; do not implement a custom algorithm and claim OIDC compliance without meeting all requirements.

## 10. Testing Pseudonymous Subjects

Tests must prove subjects are stable within their designed scope, distinct across separated scopes, and do not leak PII.

| Scenario | Expectation |
| --- | --- |
| Same issuer, sector, and principal generating subject twice | Stable output |
| Same principal across different sectors | Distinct subjects if pairwise policy requires |
| Same principal across different issuers | Namespaces/pseudonyms do not mix |
| Different principals in the same sector | Distinct subjects with negligible collision probability |
| Subject contains no email/name/phone | No direct PII leakage |
| Key version changes | New subjects managed per migration/alias policy |
| Untrusted token issuer | `sub` not used to look up principals |
| Matching subject string from different issuers | Not treated as the same principal |
| Client attempts to send `X-Subject` or `X-User-Id` | Does not override authenticated identity |
| Mapping service unavailable | Fails per policy; does not fall back to email or client-sent data |

### Unit Test Example

~~~java
import static org.junit.jupiter.api.Assertions.*;

import javax.crypto.spec.SecretKeySpec;
import java.util.Arrays;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;

class PseudonymousSubjectFactoryTest {

    private PseudonymousSubjectFactory factory;

    @BeforeEach
    void setUp() {
        byte[] testKey = new byte[32];
        Arrays.fill(testKey, (byte) 0x5A);
        factory = new PseudonymousSubjectFactory(
            new SecretKeySpec(testKey, "HmacSHA256")
        );
    }

    @Test
    void isStableWithinSameScope() {
        String first = factory.create(
            "issuer-a", "shop.example.test", "principal-42"
        );
        String second = factory.create(
            "issuer-a", "shop.example.test", "principal-42"
        );

        assertEquals(first, second);
    }

    @Test
    void differsAcrossSectors() {
        String shop = factory.create(
            "issuer-a", "shop.example.test", "principal-42"
        );
        String support = factory.create(
            "issuer-a", "support.example.test", "principal-42"
        );

        assertNotEquals(shop, support);
    }

    @Test
    void doesNotContainInternalIdentifier() {
        String subject = factory.create(
            "issuer-a", "shop.example.test",
            "principal-42"
        );

        assertFalse(subject.contains("principal-42"));
    }
}
~~~

The final test only shows that the output does not contain the input string literally; it does not prove the output cannot be re-identified or linked. Production test suites must use dedicated key fixtures and verify mapping authorization, key rotation, access controls, and log/metric leakage. Never use real personal data in tests.

### Testing Logs and Telemetry

- Capture logs during tests while access/refresh tokens are verified; verify no verbatim tokens appear.
- Verify the metric registry contains no `sub`, email, `user_id`, or family ID tags.
- Verify trace exporters receive no raw tokens or global subjects outside policy.
- Verify audit events contain only approved fields and properly scoped references.
- Verify a subject from issuer A cannot be queried under issuer B's namespace.
- Verify the mapping service enforces required permissions and audits sensitive accesses.

## 11. Account Lifecycle and Subjects

Subjects must be governed across the entire account lifecycle:

- **Account creation:** issue stable subjects per issuer/sector and store mappings if needed.
- **Email/name change:** never change subjects merely because profile attributes change.
- **Tenant or sector change:** determine whether a new subject is needed based on scope and purpose.
- **Account merge:** use an account-linking workflow; never overwrite an old subject with another account's subject without migration and auditing.
- **Account lock:** invalidate sessions/tokens per policy; subjects do not grant access.
- **Account deletion:** handle mappings, tokens, logs, and retained data per retention/legal holds; never reuse a deleted subject for someone else.
- **Account recovery:** verify the subject and decide whether to keep or re-issue the subject per policy; never rely on old email addresses as sole proof.

If a subject changes, existing tokens may still remain valid within their lifetimes. Revoke appropriate sessions or tokens, update caches, and refresh permission links to prevent two subjects from representing one principal during an uncontrolled transition window.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting email in `sub` | PII appears everywhere tokens travel | Use opaque subjects |
| Using `sub` without `iss` | Identifier collisions across issuers | Key by `(iss, sub)` |
| One global subject across all clients | Parties can easily correlate activities | Consider pairwise subjects |
| Plain hashing of emails | Vulnerable to dictionary attacks | HMAC with secret or random mappings |
| Treating pseudonyms as anonymous | Misjudges data protection obligations | Assess re-identifiability and auxiliary data |
| Using subject as tenant ID | Confuses identity and data boundaries | Separate subject, tenant, and authorization |
| Logging `sub` in all metric labels | High cardinality and user tracking | Use enum-only metric labels |
| Letting resource servers read global mappings | Increases re-identification risk | Isolate service and enforce least privilege |
| Unplanned HMAC key rotation | Mass subject changes breaking data links | Versioning, migration, and time-bound aliases |
| Reusing subjects after account deletion | Corrupts audit trails and historical references | Never reuse subjects |
| Trusting `sub` from requests/headers | Clients can spoof identities | Take subject only from verified tokens |

## 13. Design and Compliance Checklist

- [ ] `sub` contains no direct PII or guessable internal IDs.
- [ ] Subjects are interpreted within the `iss` namespace.
- [ ] Public/pairwise subjects are chosen based on genuine linking needs.
- [ ] Sector identifiers are configured accurately per the OIDC provider.
- [ ] Subjects are stable within required scopes and never reused.
- [ ] Pseudonymization is not mistaken for anonymization.
- [ ] Processing purposes, legal bases, and retention periods are clearly defined.
- [ ] Mappings and HMAC keys are protected, privilege-separated, and audited.
- [ ] Internal principal IDs and mappings are never issued inside tokens.
- [ ] Tenant, subject, audience, and scope are checked separately.
- [ ] Logs, metrics, and traces contain no tokens or unnecessary identifiers.
- [ ] Processes exist for key rotation, account linking, account deletion, and subject migration.
- [ ] Tests cover stability, pairwise scope, issuer namespacing, and PII leak prevention.
- [ ] Processes exist to handle data subject requests and mapping exposure incidents.

## Key Takeaways

- `sub` is an issuer-scoped subject identifier; always pair it with `iss`.
- Pairwise subjects help restrict independent RPs/sectors from linking users, though they do not prevent every form of identity inference.
- Pseudonymization reduces direct identifiability; data can still be personal data if re-identifiable.
- Random mappings and scoped HMAC are two common patterns, each with distinct operational requirements.
- Never use plain email hashes, raw subjects as metric labels, or uncontrolled global mappings.
- Subjects do not replace tenant context, scope, role, or authorization.
- Access to mapping tables and pseudonym keys must be protected as sensitive assets.

### Reference Standards

- **OpenID Connect Core 1.0:** Subject Identifier Types, public and pairwise subject identifiers.
- **RFC 7519 — JSON Web Token:** `sub` and `iss` claims.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** subject and claims in JWT access tokens.
- **GDPR, Article 4(5):** definition of pseudonymisation and keeping additional information separate.
- **GDPR, Articles 25 and 32:** data protection by design/default and security of processing.
- **NIST Privacy Framework:** managing privacy risks across the data lifecycle.
