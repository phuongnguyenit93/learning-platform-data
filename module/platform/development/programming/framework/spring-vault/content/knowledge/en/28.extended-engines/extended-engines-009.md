# Distinguishing Tokenization, Data Masking, and Format-Preserving Encryption

> **Spring Vault — Extended Engines.** When protecting card numbers, customer identifiers, phone numbers, or identifying data in a Java application, three mechanisms are often loosely grouped together as "encryption": **tokenization**, **data masking**, and **format-preserving encryption (FPE)**. They address very different requirements for data recovery, formatting, state storage, access control, and operations. In HashiCorp Vault, all three are transformation types of the **Transform secrets engine**. Choosing the right mechanism before writing Spring Vault code helps prevent data loss, broken indexing, or accidental exposure of sensitive information.

## 1. Lesson Objectives and Prerequisites

After this lesson, you will be able to explain and practice:

1. How tokenization differs from a **Vault authentication token**, hashing, and standard encryption.
2. How display-oriented data masking differs from recoverable data transformations.
3. How FPE preserves **length, character set, and display pattern**, and why it does not guarantee business validation rules such as Luhn.
4. How to choose among the three mechanisms for payment data, PII, legacy systems with fixed-length columns, and customer support UIs.
5. The roles of **Vault Transform role, transformation, template, alphabet, and tweak**; API configuration per Vault version.
6. Using **Spring Vault** to encode/decode via `VaultOperations.opsForTransform()`, separating encode and decode permissions by workload.
7. Designing integration tests with synthetic data, verifying ACL permissions, tokenization lifecycles, and key/algorithm migration impacts.

**Important prerequisite:** The HashiCorp Vault **Transform secrets engine requires Vault Enterprise with Advanced Data Protection Transform or an eligible HCP Vault Dedicated tier**. Vault Community Edition cannot be assumed to include this engine. Commands like `vault secrets enable transform` in this lesson only run on a **lab cluster with appropriate entitlement/licensing**; mocked unit tests do not prove an environment has Transform.

This lesson uses **Vault 2.x** when discussing newer FPE algorithm changes and notes how to verify older systems. The Spring Vault version is the **Java library** version, independent of the Vault server version.

## 2. Comparing the Three Approaches on the Same Data

Suppose the illustrative input data is:

```text
4111-1111-1111-1111  (synthetic string for illustration only)
```

Three outputs might look like:

| Approach | Illustrative Output | Original Value Recoverable? | Preserves 4-4-4-4 Pattern? | Requires Per-Value Mapping State? |
|---|---|---|---|---|
| **Tokenization** | `5Pq...Hk9` (opaque token) | **Yes, via an authorized lookup service** | **No** in default Transform tokenization | **Yes**: token ↔ data mapping record |
| **Masking** | `XXXX-XXXX-XXXX-1111` (display mask per policy) | **No** from the masked result | Can preserve some delimiters or partial characters | **No** |
| **FPE** | `8302-4570-6129-7755` (hypothetical ciphertext) | **Yes**, by decoding with the right key, transformation, and tweak when required | **Yes** per template/alphabet | **No per-value mapping**, but must retain key/configuration |
| **Transit encrypt** (for contrast) | `vault:v1:...` | **Yes**, via Transit decrypt with right key/policy | **No** | No per-plaintext mapping needed |

**Strings in the table are illustrative only, not actual outputs computed by Vault.** With Vault Transform, masking uses templates to choose characters to obscure; for instance, keeping the last 4 digits is a **policy/template design or UI requirement**, not an automatic behavior of every masking transformation.

### Three Questions to Choose an Approach

- **Do you need to recover the original value?** If **no**, masking for display is the simplest choice. If **yes**, consider tokenization or FPE with isolated decode permissions.
- **Must the output match the legacy data pattern?** If not, tokenization is usually preferred to replace the value with a meaningless surrogate. If exact length/character sets are required by a legacy schema, FPE is built for that case.
- **Are you willing to maintain mapping state in Vault?** Tokenization requires storing and managing state; FPE performs a cryptographic transformation using a key, transform config, and tweak rather than creating per-value mappings.

```mermaid
flowchart TD
    A["Need to protect a data field"] --> B{"Must original value be recovered from output?"}
    B -->|"No"| C["Masking for UI/logs/public views"]
    B -->|"Yes"| D{"Must preserve legacy schema length and characters?"}
    D -->|"No"| E["Tokenization: lookup via authorized mapping"]
    D -->|"Yes"| F["FPE: decode with key/transform/tweak"]
    C --> G["Check remaining exposed portion"]
    E --> H["Check TTL, storage, mapping recovery"]
    F --> I["Check domain strength, tweak, and business validation"]
```

## 3. Tokenization: Replacing Sensitive Data with an Independent Token

**Tokenization** takes a sensitive value and replaces it with a token bearing no direct mathematical relationship to the original value. In Vault Transform, the token is a structured random string signed/verified by the engine; tokenization is **stateful**: Vault stores encrypted mapping records in a tokenization store.

Lifecycle example:

```mermaid
sequenceDiagram
    participant J as Java Payment Service
    participant V as Vault Transform
    participant S as Tokenization Store
    participant D as Database
    J->>V: encode(payment-token, PAN)
    V->>S: Store token-to-protected-data mapping
    V-->>J: encoded_value = opaque token
    J->>D: Persist opaque token, never plaintext PAN
    Note over J,D: Later, only a decode-authorized service retrieves PAN
    J->>V: decode(payment-token, opaque token)
    V->>S: Verify token and look up mapping
    V-->>J: decoded_value = PAN
```

Calling tokenization **"irreversible"** must be understood accurately: **you cannot derive the plaintext from the token string alone via decryption like a ciphertext**. However, an authorized principal can still **detokenize** through Vault by looking up the mapping. That is the difference between algorithmic non-reversibility and controlled domain retrieval via a service.

### 3.1. Do Not Confuse with Vault Tokens or JWTs

- **Vault authentication token**: authenticates requests to Vault; has policies, TTL, and can be renewed/revoked. Never use it as a PAN surrogate.
- **Tokenization token**: a **data value** replacing PAN/PII in a database. Grants no access to the Vault API.
- **JWT/access token**: carries or references claims for authentication/authorization in another flow; not a PII replacement store managed by Vault Transform.
- **HMAC/digest**: produces a fingerprint for comparison; has no detokenize operation to retrieve plaintext. For small-domain inputs, hashing/HMAC carries different risks.

Never call tokenization "encrypting a PAN into a short string": recovery relies on **mapping service/state**, not decrypting the token itself.

### 3.2. Randomness, Convergence, and Linkability

By default, encoding the same plaintext multiple times produces **different tokens**. This reduces cross-record correlation across issuances. Vault Transform offers a **convergent tokenization** option so the same plaintext and expiration attributes yield the same token per engine rules, at the cost of making identical records observable.

Examples:

| Requirement | Appropriate Choice |
|---|---|
| Each transaction needs an independent token, hard to link across systems | Non-convergent tokenization (default) |
| Need to join two events on the same identifier under controlled scope | Consider convergent mode; evaluate linkability/leakage risks |
| Need a stable token used as a primary key | Design lifecycle, TTL, re-issuance, and uniqueness explicitly; do not infer from default tokenization |
| Need to return original data to an authorized system | Tokenization decode with an isolated policy |

Tokenization returns an **opaque Base58 string** and **does not preserve PAN format**. If a database column is restricted to `VARCHAR(19)` with digits and hyphens only, update the schema or choose another solution rather than trying to force tokenization into 16 digits.

### 3.3. Storage, TTL, and Recovery Permissions

Vault can store tokenization state in an internal store or a configured external store depending on product support. Each token can have a `ttl`/`expiration`; plan retention and tidying accordingly. Once a token expires or its mapping is purged, detokenization may **no longer be possible**.

- **`mapping_mode=default`** is recommended by HashiCorp for stronger protection: the mapping store does not hold tokens directly exportable for bulk plaintext recovery.
- **`mapping_mode=exportable`** serves cases requiring emergency export of decoded values, increasing the attack surface; choose only with approved requirements.
- **`convergent=false`** is the default to reduce linkability. This setting cannot simply be toggled arbitrarily after transformation creation.
- The tokenization store is an **operational dependency**: backup/restore, replication, latency, capacity, tidying, and loss of access must be part of DR design.
- Tokenization on highly sensitive data should follow retention aligned with the source data. Do not issue indefinite tokens merely because the API permits it.

**Risk scope:** a stolen token is still sensitive data; it may suffice to invoke internal services that accept the token as an identifier. Downstream authorization must avoid treating "possessing a token" as "authorized to decode".

## 4. Data Masking: Obscuring Data for Display or Publication

**Masking** replaces template-matched characters with a mask character such as `X` or `*`. Vault Transform masking **has no decode operation to recover the original value**.

Customer support UI design example:

```text
Sensitive source : 4111-1111-1111-1111
Minimal display  : XXXX-XXXX-XXXX-1111
Or fully masked  : XXXX-XXXX-XXXX-XXXX
```

Here `XXXX-XXXX-XXXX-1111` is the **desired display pattern**. Achieving it requires explicitly designing which portions are retained in the template/application flow. Each Vault masking config may mask different **matched capture groups**; never assume from the name "masking" that it automatically keeps the last 4 digits.

### When Masking Is Appropriate

1. A transaction page only needs users to confirm the right account via the last few characters.
2. A support dashboard shows contact numbers only to the extent required for staff roles.
3. Third-party exports need only rough identification, not full PII.
4. Logs or audit payloads need data **minimization**; in practice, it is best to avoid logging sensitive fields altogether.

### Masking Is **Not** Encryption of Source Data

- If the database still stores plaintext PANs and the API only masks on read, masking **does not protect** records if the database is breached.
- If original data is **permanently** replaced with a masked string, there is no way to "decode" the lost content.
- Masking can leak prefixes/suffixes, length, structure, or patterns; for low-entropy PII, a few trailing characters combined with other metadata may suffice for re-identification.
- Never feed a masked string into a workflow requiring the original PAN expecting to recover it later.

**Guidance:** masking **limits what viewers see**, whereas tokenization and FPE replace values when a system must store/transmit them in protected form with a controlled recovery path.

## 5. FPE: Ciphertext Matching the Original Data Format

**Format-preserving encryption** is reversible encryption aimed at preserving format properties defined by a template: **length** and **character set**; delimiters, character groups, or display shapes can be kept per the template. Not all encryption preserves format: for instance, Transit produces ciphertexts prefixed with `vault:v1:`.

Example:

```text
Input     : 1111-2222-3333-4444
FPE output: 9300-3376-4943-8903   # example from Vault docs
Decoded   : 1111-2222-3333-4444
```

Exact output depends on the key, FPE algorithm, template, alphabet, and **tweak**. Never hardcode exact outputs in tests unless all of those factors are pinned.

### 5.1. Preserving Format Does Not Guarantee Business Validity

A 16-digit string with `-` in the right spots **can still fail a Luhn checksum**, fail BIN/IIN rules, and not represent an issued card number. Vault notes that FPE outputs may violate business rules outside the template.

Therefore distinguish:

- **Valid structure:** regex `^[0-9]{4}(-[0-9]{4}){3}$` may PASS.
- **Valid checksum:** Luhn may FAIL.
- **Valid semantics:** whether the ID exists in the system or carries permissions is a separate question.
- **Original data:** known only after `decode` with proper permissions and configuration.

If a database has triggers or check constraints validating Luhn, FPE values may be rejected even though they remain 16 digits. Plan storage/validation strategies before picking a solution.

### 5.2. Tweaks and Data Correlation Risks

FPE uses a **tweak** (a cryptographically non-secret parameter by definition) alongside the key; the tweak differentiates transformations under the same key.

| `tweak_source` | Behavior | Operational Notes |
|---|---|---|
| `internal` | Vault maintains a transformation-level internal tweak and reuses it | Simple, but identical inputs under the same key/tweak yield identical ciphertexts, leaking equality; evaluate uniqueness |
| `generated` | Vault generates a tweak on encode and returns it for the caller to store | Must store tweak alongside encoded data; pass exact tweak back on decode |
| `supplied` | Caller supplies the tweak on both encode and decode | Must consistently manage/store/retrieve the tweak; wrong tweak breaks or corrupts decode |

API tweak values are Base64-encoded in HTTP requests; Spring Vault provides helpers to convert from `byte[]`. For **FF3-1**, tweaks are **7 bytes**; for **FF1**, length limits follow the transformation's `max_tweak_len`. This rule depends on **server version and algorithm**; do not force a 7-byte rule onto all modern Vault FPE setups.

### 5.3. FPE Algorithm Versions

HashiCorp announced an important change:

- **Vault prior to 2.2.0:** historical FPE transformations may use **FF3-1**.
- **From Vault 2.2.0 onward:** **FF3-1 is deprecated; new FPE transformations use FF1**. One reason is updated NIST security recommendations regarding FF3-1's tweak schedule.
- **Legacy data:** still needs decryption via the old transformation during migration. Vault provides the **`/transform/rewrap/:role_name`** endpoint to re-encrypt FF3-1 ciphertexts to FF1 under permitted configurations without exposing plaintext outside Vault.

Confirm your **Vault server version** and actual transformation config before selecting a strategy; never assume every installation runs FF3-1 or FF1.

### 5.4. FPE Has Domain-Size Security Limits

Domains that are too small—such as 4-digit PINs, gender, a handful of branch codes, or booleans—are unsuitable for assuming "encryption makes it safe." FPE must satisfy alphabet-size and length minimums. Frequency analysis and guessing risks can be high for low-entropy fields.

**Practical decision:** if you only need to hide UI info, use masking; if you need token substitution without preserving format, tokenization is usually better suited than FPE for small-domain fields.

## 6. Core Components of the Vault Transform Engine

For the `transform/` mount model:

```mermaid
flowchart TB
    A["Spring Vault / Java workload"] --> B["Vault auth + ACL"]
    B --> C["Transform role: payment-fpe"]
    C --> D["Transformation: pan-fpe (type=fpe)"]
    D --> E["Template: builtin/creditcardnumber"]
    E --> F["Alphabet / regex / encode format"]
    D --> G["Key + tweak policy"]
    C2["Role: payment-token"] --> D2["Transformation: pan-token"]
    D2 --> H["Tokenization store / TTL / mapping mode"]
    C3["Role: payment-mask"] --> D3["Transformation: pan-mask"]
    D3 --> I["Mask character + template"]
```

| Component | Role | Common Pitfall |
|---|---|---|
| **Mount** | Where Transform is mounted, typically `transform/` | Mount path differs from transformation name |
| **Role** | Set of transformations permitted when calling encode/decode | Transform role is not a Vault auth role/AppRole |
| **Transformation** | Selects `fpe`, `masking`, or `tokenization` plus key/config | One role can allow multiple transformations |
| **Template** | Defines captured input parts and output formatting for FPE/masking | Not used to preserve format for tokenization |
| **Alphabet** | Valid character set for FPE, e.g., digits `0-9` | Does not automatically enforce checksums/business validity |
| **Tweak** | Auxiliary FPE parameter, independent of tokenization | Not an API token or private key |
| **Token store** | Persists tokenization mappings | Not stateless; requires backups/HA |

If a role binds **multiple transformations**, encode/decode requests must explicitly specify `transformation`. If a role has only one transformation, Vault can select it automatically.

From the Spring Vault perspective, the **SPRING_VAULT** module accesses the engine via `VaultTemplate` or `VaultOperations`, using workload authentication and least-privilege policies. Never use a root token or embed real card details in application configs.

## 7. Lab Configuration: Three Transformations, Three Roles

The following commands are **examples run on a licensed Vault Enterprise/HCP Dedicated instance**, authenticated with an administrative identity and using **synthetic data**. Never run them against production Vault. Each role contains one transformation to clearly isolate behavior.

### 7.1. Enabling the Engine and Declaring FPE

```bash
# Requires operator permissions and a Vault tier supporting Transform.
vault secrets enable -path=transform transform

vault write transform/role/payment-fpe \
  transformations=pan-fpe

vault write transform/transformations/fpe/pan-fpe \
  template=builtin/creditcardnumber \
  tweak_source=internal \
  allowed_roles=payment-fpe
```

`builtin/creditcardnumber` is a built-in template; if the input does not match the template pattern, the call fails or fails to transform the desired segment. On Vault 2.2+, new FPE transformations use FF1; on older versions, check which algorithm is created.

Test:

```bash
vault write transform/encode/payment-fpe \
  value=1111-2222-3333-4444

# Replace <actual-encoded-value> with the real encoded_value returned.
vault write transform/decode/payment-fpe \
  value="<actual-encoded-value>"
```

The decoded output must equal the **original input**. Encoded output differs across environments; it does not have to start with `"9300..."` from the earlier illustration.

### 7.2. Configuring Masking for Display Data

```bash
vault write transform/role/payment-mask \
  transformations=pan-mask

vault write transform/transformations/masking/pan-mask \
  template=builtin/creditcardnumber \
  masking_character=X \
  allowed_roles=payment-mask

vault write transform/encode/payment-mask \
  value=1111-2222-3333-4444
```

The response returns **`encoded_value` with template-matched characters masked**. Do not call `transform/decode/payment-mask`: masking has no plaintext recovery path. When required to retain the last 4 digits, design a custom template and verify the output with tests rather than assuming the built-in template performs partial masking.

### 7.3. Configuring Time-Bounded Tokenization

```bash
vault write transform/role/payment-token \
  transformations=pan-token

vault write transform/transformations/tokenization/pan-token \
  allowed_roles=payment-token \
  mapping_mode=default \
  convergent=false \
  max_ttl=24h

vault write transform/encode/payment-token \
  value=1111-2222-3333-4444 \
  ttl=1h
```

The result is an opaque token; this is **tokenization output**, not a Vault auth token. For tokenization, `max_ttl` caps the transformation, while `ttl` can be passed at encode time. Without TTL/expiration settings, tokenized mappings can persist long-term under default policies; review retention and tidying.

```bash
# The encoded token is the value returned in data.encoded_value.
vault write transform/decode/payment-token \
  value="<actual-tokenized-value>"

# Check whether a token is still valid:
vault write transform/validate/payment-token \
  value="<actual-tokenized-value>"
```

Do not call `decode` when you only need validity verification; `validate` serves that use case and can be granted under a narrower policy.

### 7.4. Common HTTP API for Encode/Decode

Vault CLI `vault write` sends POST. If an application calls HTTP directly:

```http
POST /v1/transform/encode/payment-fpe HTTP/1.1
Host: vault.example.internal
X-Vault-Token: <workload-token>
Content-Type: application/json

{"value":"1111-2222-3333-4444"}
```

Abbreviated response:

```json
{"data":{"encoded_value":"<encoded-value-from-vault>"}}
```

Decode:

```http
POST /v1/transform/decode/payment-fpe HTTP/1.1
Host: vault.example.internal
X-Vault-Token: <authorized-decode-token>
Content-Type: application/json

{"value":"<encoded-value-from-vault>"}
```

Response:

```json
{"data":{"decoded_value":"1111-2222-3333-4444"}}
```

Never put real card numbers into shell history, request logging, or telemetry dashboards. Mount paths may differ from `transform`: adjust the path in requests accordingly.

## 8. Calling Transform from Spring Vault

**Spring Vault 2.3+** provides `VaultTransformOperations` and `VaultOperations.opsForTransform()` or `opsForTransform("custom-mount")`. This API works with **Transform roles** already configured by an operator in Vault; it does not create roles or transformations.

### 8.1. Simple Typed API: FPE Encode/Decode

Assume the application has configured `VaultOperations` with workload authentication and Vault has role `payment-fpe` under mount `transform`:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTransformOperations;

@Service
public class PaymentProtectionService {

    private final VaultTransformOperations transform;

    public PaymentProtectionService(VaultOperations operations) {
        this.transform = operations.opsForTransform("transform");
    }

    public String protectForLegacySchema(String pan) {
        // Before calling: validate input and keep sensitivity in mind.
        return transform.encode("payment-fpe", pan);
    }

    public String recoverForAuthorizedUse(String encoded) {
        // Decode calls must sit behind business authorization checks.
        return transform.decode("payment-fpe", encoded);
    }
}
```

Here `opsForTransform("transform")` takes the **mount path**, while `payment-fpe` is the **Transform role**. Do not pass `transform/encode/payment-fpe` into `opsForTransform(...)`.

**Authorization responsibility:** the workload's Vault ACL only controls whether it may call the API; the application must still verify **the user, action, and business purpose** before allowing decode. Never expose `recoverForAuthorizedUse` directly as a public REST endpoint.

### 8.2. A Role Containing Multiple Transformations

If role `payments` includes both `pan-fpe` and `pan-mask`, use a context to specify which transformation to run:

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTransformOperations;
import org.springframework.vault.support.TransformCiphertext;
import org.springframework.vault.support.TransformPlaintext;
import org.springframework.vault.support.VaultTransformContext;

public final class MultiTransformExample {

    private final VaultTransformOperations transform;

    public MultiTransformExample(VaultOperations operations) {
        this.transform = operations.opsForTransform();
    }

    public void runWithSyntheticValue() {
        String input = "1111-2222-3333-4444";

        VaultTransformContext fpeContext =
                VaultTransformContext.fromTransformation("pan-fpe");

        TransformCiphertext encoded = transform.encode(
                "payments",
                TransformPlaintext.of(input).with(fpeContext));

        TransformPlaintext decoded =
                transform.decode("payments", encoded);

        if (!input.equals(decoded.asString())) {
            throw new IllegalStateException("FPE round-trip failed");
        }

        VaultTransformContext maskContext =
                VaultTransformContext.fromTransformation("pan-mask");

        TransformCiphertext masked = transform.encode(
                "payments",
                TransformPlaintext.of(input).with(maskContext));

        // masked contains output intended for display.
        // Never call decode with a masking transformation.
    }
}
```

This example only runs if an operator created a `payments` role **allowed to use both** `pan-fpe` and `pan-mask`; the lab roles in section 7 are separate roles, so **do not run this snippet directly against that lab** without adding the combined role config.

When FPE uses `tweak_source=supplied` or `generated`, pass a `VaultTransformContext` carrying the **matching tweak** through decode, store required context alongside ciphertext, and understand how library helpers align with server algorithm requirements.

### 8.3. Calling Specialized APIs with `VaultOperations.write`

`VaultTransformOperations` covers standard encode/decode. For specialized endpoints such as tokenization's `transform/validate/<role>`, use `VaultOperations.write(path, body)` to POST JSON:

```java
import java.util.Map;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class TokenValidityClient {

    private final VaultOperations vault;

    public TokenValidityClient(VaultOperations vault) {
        this.vault = vault;
    }

    public boolean isActiveToken(String opaqueToken) {
        VaultResponse response = vault.write(
                "transform/validate/payment-token",
                Map.of("value", opaqueToken));

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault returned empty response");
        }

        Object valid = response.getData().get("valid");
        if (!(valid instanceof Boolean)) {
            throw new IllegalStateException(
                    "Unexpected transform validation response");
        }

        return (Boolean) valid;
    }
}
```

Cross-check the `validate` response schema against your **running Vault server version**. If the server returns a different structure or permissions are missing, the method must throw an error rather than defaulting to `false`. In real deployments, keep tokenization tokens out of URLs and logs even though they are not Vault auth tokens.

### 8.4. Transform vs. Transit in the Same Application

| Scenario | Suitable Spring Vault API / Engine |
|---|---|
| Protect sensitive values without needing format preservation | `VaultOperations.opsForTransit(...)` if `vault:vN:...` ciphertexts are acceptable |
| Replace PAN with a surrogate backed by store/TTL | `VaultOperations.opsForTransform(...)` with tokenization |
| Encrypt data in a `CHAR(16)` / fixed-pattern schema | Transform FPE, while also evaluating Luhn/validation |
| Only obscure info for display | Transform masking or UI layer with equivalent policy |
| Retrieve app secrets and configuration | `VaultTemplate` KV operations; do not replace KV with Transform |
| Issue workload TLS certificates | Vault PKI, not Transform |

**One application can use multiple engines**, each with its own mount, roles, and policies. Never treat encode permission as implicitly granting decode permission.

## 9. Policies: Encode and Decode Are Separate Business Capabilities

In Vault ACLs, both encode and decode are HTTP POST requests and typically require the **`update`** capability on the corresponding path. Grant **only the exact paths genuinely needed**:

```hcl
# Workload writes protected data and cannot recover original PANs.
path "transform/encode/payment-fpe" {
  capabilities = ["update"]
}
path "transform/encode/payment-token" {
  capabilities = ["update"]
}

# Workload displays masked data.
path "transform/encode/payment-mask" {
  capabilities = ["update"]
}
```

Workloads authorized to decode receive a separate identity and policy:

```hcl
path "transform/decode/payment-fpe" {
  capabilities = ["update"]
}
path "transform/decode/payment-token" {
  capabilities = ["update"]
}
```

**Policy granularity limit:** `transform/encode/<role>` paths are scoped by **role**, not by transformation. If one role allows both FPE and masking, granting access to that encode role lets the app request either depending on configuration. Therefore, **use separate roles** when you need strict permission boundaries.

Administrative actions such as `transform/role/*`, `transform/transformations/*`, key rotation/rewrap, and tokenization store management must use separate admin identities. For tokenization, if a workload only verifies whether a token is still valid, grant only `transform/validate/payment-token` instead of `decode` when supported.

Beyond Vault ACLs, operators must manage:
- Workload authentication (Kubernetes/JWT/AppRole/IAM), token TTL, and renewal/re-authentication.
- TLS verification for Vault servers, network egress, namespaces, and mount isolation.
- Least-privilege approval for decode access, auditing who requested plaintext and why.
- Never logging `value`, `decoded_value`, policy-sensitive tweaks, or full response bodies.
- Retention policies for tokenization mappings, disaster recovery, backups, rotation, and recoverability.

## 10. Choosing a Mechanism for Four Real-World Scenarios

| Scenario | Goal | Recommendation | Additional Checks |
|---|---|---|---|
| Payment service stores PAN for reconciliation; new system accepts opaque tokens | Reduce sensitive data in primary DB | **Tokenization** | Store/TTL, detokenize access, retention, and PCI scope |
| Legacy system has only a 16-digit column and integrations rely on format | Keep schema during transition | **FPE** | Value domain, Luhn, tweak, key rotation, migration |
| Support staff view only the last 4 digits of a card | Minimal PII/PAN exposure | **Masking** | Policy on retained digits and view/log testing |
| Internal JSON payload needs encryption before storage; new schema is flexible | Reversible confidentiality without format preservation | **Transit encryption** | Key policy, context, ciphertext length, renewal |

### 10.1. A Sensible Combined Design

An organization can store a **tokenization token** in the transactional DB and allow only an audited back-office service to detokenize. The support API does not need to detokenize just to render card numbers: if showing the last 4 digits is required, **last-four** can be stored as a separate display attribute governed by policy and exposed only within strict scope.

This reduces decode calls, shrinks frontend service privileges, and lowers the risk of plaintext leaking into logs. Note that last-four combined with other attributes remains sensitive enough to warrant assessment—never treat it as automatically harmless.

### 10.2. When FPE Should Not Be the Default

FPE is valuable for legacy systems, yet brings trade-offs: outputs retain structure, potentially revealing **data type, length, and delimiters**; with internal tweaks or repeated inputs, it can also leak equality. Low-entropy domains and non-format validation rules make FPE harder than standard encryption.

If the system allows schema evolution, consider tokenization or Transit before accepting FPE's constraints.

## 11. Error Handling and Operational Observability

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Engine not enabled / `404` | Cluster runs Community Edition, unsupported license, wrong mount | Check entitlement, `vault secrets list`, and exact namespace |
| `403 permission denied` | Workload has encode but lacks decode, wrong role path, policy deny | Match HTTP path and `update` capability; never grant root |
| `400` on FPE encode | Input violates template/alphabet, unsupported length, missing tweak | Inspect regex, alphabet, `tweak_source`, and server version |
| FPE output fails Luhn | Format preserved, but business checksum is not | Separate format validation from business validation |
| Masking `decode` fails | Masking is **irreversible** | Do not call decode; obtain original data from a protected source if required |
| Tokenization decode not found | Token expired, mapping purged/tidied, wrong store/role/environment | Check TTL, mapping backup/restore, role, and audit logs |
| Tokenization produces different tokens for the same PAN | `convergent=false` by default | Compare logically by meaning; never assume stable tokens |
| FPE decode does not match input | Wrong tweak, wrong key/transformation, faulty migration | Check metadata stored with ciphertext and algorithm per version |
| Sudden latency spike | Vault HA/network, tokenization storage, batch size, throttling | Measure p95/p99, timeouts, request rate, and errors by role |
| Plaintext/`decoded_value` appears in logs | HTTP debug logging, controller logs, tracing, or exceptions | Scrub sensitive fields at logging and audit config layers |

Measure key metrics: **encode/decode success rate**, response latency, errors by HTTP status and role, expiring token counts, validation failure rates, storage consumption rate, and token renewal failures. If a workload retries tokenization encode after a timeout, it may generate **a new token** for the same plaintext (non-convergent by default). Design business-layer idempotency to avoid accumulating orphan tokens or unintended mappings.

Never log plaintext parameters for "debugging"; use non-sensitive request/correlation IDs and approved metric labels.

## 12. Integration Testing Against a Real Vault

Unit tests can verify method selection, validation, and exception handling. **Transform features must be tested against a Vault Enterprise/HCP Dedicated test instance** with licensing, roles, transformations, policies, and synthetic test PII. Keep live-Vault integration tests separate from mocked unit tests.

### 12.1. JUnit 5 — FPE Encode/Decode Round-Trip

The snippet below uses a Spring Boot test context with `VaultOperations` pointed at the lab environment; the `payment-fpe` role was created by an operator per section 7:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTransformOperations;

@SpringBootTest
class TransformFpeIT {

    @Autowired VaultOperations vaultOperations;

    @Test
    void fpePreservesShapeAndCanRecoverOriginal() {
        VaultTransformOperations transform =
                vaultOperations.opsForTransform("transform");

        String original = "1111-2222-3333-4444";
        String encoded = transform.encode("payment-fpe", original);
        String decoded = transform.decode("payment-fpe", encoded);

        assertNotNull(encoded);
        assertTrue(encoded.matches("[0-9]{4}(-[0-9]{4}){3}"));
        assertEquals(original.length(), encoded.length());
        assertEquals(original, decoded);

        // Do not assert a hardcoded output, as it depends on key/algorithm/tweak.
        // Do not assert Luhn PASS: FPE only guarantees template format.
    }
}
```

### 12.2. JUnit 5 — Irreversible Masking

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultOperations;

@SpringBootTest
class TransformMaskIT {

    @Autowired VaultOperations vaultOperations;

    @Test
    void maskDoesNotExposeOriginalDigits() {
        String input = "1111-2222-3333-4444";
        String masked = vaultOperations.opsForTransform("transform")
                .encode("payment-mask", input);

        assertNotNull(masked);
        assertNotEquals(input, masked);
        assertTrue(masked.contains("X"),
                "Template/role should apply the configured mask");
    }
}
```

The test verifies only encode behavior and masked characters. **There is no need to call decode to prove masking is irreversible** in production test suites; if verifying the error contract, do so in an isolated test accepting the server version's HTTP error.

### 12.3. Comprehensive Test Matrix

| ID | Case | Assertion |
|---|---|---|
| T01 | Default tokenization called twice on the same plaintext | Each token differs; both decode to exact plaintext before TTL expires |
| T02 | Expired tokenization token | `validate`/decode no longer accepts after TTL; do not assume mapping persists |
| T03 | Tokenization mapping purged/tidied | Recovery fails per policy; never fall back to secretly cached plaintext |
| T04 | Convergent tokenization (separate fixture) | Same plaintext/expiration yields the same token per contract |
| M01 | Masking with deterministic template | Only expected characters are masked; no excess data leaks |
| M02 | Masking input that fails template match | Never silently return raw PII on public APIs; application layer fails closed |
| F01 | FPE round-trip | Output matches format and decode matches input |
| F02 | FPE supplied/generated tweak | Passing exact tweak succeeds; wrong/missing tweak is never treated as success |
| F03 | FPE input domain too small | Server rejects or application policy blocks sending to FPE |
| F04 | FPE business checksum | Test format separately from Luhn; avoid conflating the two concepts |
| F05 | Legacy FF3-1 → modern FF1 | Test `rewrap` workflow on an eligible Vault version |
| A01 | Workload permitted only `encode` | `encode` PASS, `decode` returns `403` |
| A02 | Role with multiple transformations | Must specify `transformation`; invalid role is rejected |
| A03 | Wrong mount/license | Clear error, never treated as empty data |
| O01 | Timeout during tokenization encode | Retry/idempotency design avoids duplicating mappings unintentionally |

### 12.4. Avoiding "False Green" Tests

- Never mock `VaultTransformOperations` and claim to have tested FPE encryption or the tokenization store.
- Never test permissions with a Vault root token; root bypasses restrictions that real workloads face.
- Never assert only `encoded != plaintext`: FPE must also validate format and decoding; masking must verify non-disclosure; tokenization must verify mapping/TTL.
- Never assert a fixed ciphertext unless the fixture pins exact key, algorithm, template, tweak, and version.
- Never put real PAN/PII into test fixtures, test reports, CI logs, mock HTTP recordings, or debug screens.
- Never delete shared transformations/mappings on a shared cluster to clean up tests. Use dedicated test mounts/namespaces/roles and safe teardown scripts.
- Never treat passing technical checks as sufficient to claim PCI/GDPR compliance: data scope, access control, auditing, retention, and organizational processes still require independent evaluation.

## 13. Architecture Decision Exercise

**Context:** a Java payment system is migrating several sensitive fields to Vault Transform. Three flows must be handled: a transactional DB, a customer support page, and a legacy reporting system with a 16-digit column limit.

1. The new DB can store arbitrary-length tokens; the payment service occasionally needs to recover PANs. Which mechanism do you choose and where do you place decode permissions?
2. The support page only needs to display the last 4 digits. Is it necessary to detokenize every time to construct `XXXX-XXXX-XXXX-1111`? Propose a least-privilege design.
3. The legacy reporting system has an exact 16-digit numeric field, yet validates Luhn. Why might FPE still cause the `INSERT` step to fail?
4. After a client calls `encode` twice on the same PAN, it receives two different tokens. Is this a tokenization bug?
5. An FPE transformation uses `tweak_source=generated`. What happens if the app persists only the ciphertext and drops the tweak?
6. Upgrading Vault to 2.2+ with existing FF3-1 data. Outline how to migrate to FF1 without routing plaintext through the application.
7. State the difference between the **Vault token** in `X-Vault-Token` and the **tokenization token** in `data.encoded_value`.
8. A service only needs to call `transform/encode/payment-fpe`. If its policy also grants `transform/decode/payment-fpe`, what is the risk?

**Hints:** (1) tokenization + TTL-governed mapping state and an isolated detokenize service; (2) store/display minimal policy-approved info to eliminate decode calls; (3) FPE preserves format, not checksum validity; (4) no, non-convergent is the default; (5) cannot decode reliably per contract; (6) `transform/rewrap` FF3-1 → FF1; (7) one authenticates Vault requests, the other is a data surrogate; (8) a compromised service could recover sensitive plaintext.

## 14. Official Documentation and Deployment Checklist

Cross-check documentation against your deployed **Vault server version and Spring Vault version**:

- [HashiCorp Vault — Transform secrets engine](https://developer.hashicorp.com/vault/docs/secrets/transform): Enterprise/ADP, FPE, masking, tokenization, roles/templates/alphabets, tweaks, and FF1 changes.
- [HashiCorp Vault — Transform HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/transform): `encode`, `decode`, `validate`, transformation config, tokenization store, and `rewrap`.
- [HashiCorp Vault — Tokenization transform](https://developer.hashicorp.com/vault/docs/secrets/transform/tokenization): mapping modes, convergent tokenization, TTL, store, and security trade-offs.
- [HashiCorp Vault — Transit and Transform comparison](https://developer.hashicorp.com/validated-designs/vault/user-guide/transit-and-transform): use cases for choosing Transit vs. Transform.
- [Spring Vault — VaultTransformOperations Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTransformOperations.html): `encode`, `decode`, batch overloads (Since: 2.3).
- [Spring Vault — VaultTransformContext Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultTransformContext.html): transformation selection and tweak supply.
- [Spring Vault — VaultOperations Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html): `opsForTransform()` and `write(String, Object)`.

Pre-production checklist: **Transform entitlement verified**, workload auth and minimal policies, verified templates/alphabets/tweaks, metadata retention for decoding, tokenization TTL and DR, restricted disclosure in masking, separate encode/decode permission tests, key/algorithm migration plan, logs/metrics free of original values, and integration tests on a real Vault.

> **Key Takeaway:** **tokenization** replaces data with an **opaque mapped token**; **masking** obscures data so it is **irreversible from the masked output**; **FPE** performs reversible encryption while **preserving configured shape**, without guaranteeing checksums or business semantics. Choose based on **recoverability**, **format**, and **state/access governance**.
