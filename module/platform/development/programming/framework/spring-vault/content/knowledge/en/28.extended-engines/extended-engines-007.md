# VaultTransformOperations and Enterprise Feature Requirements

## Lesson Objectives

In **Spring Vault**, Java applications use `VaultTemplate` to interact with HashiCorp Vault, authenticate with a workload identity, and obey Vault ACL policies. Beyond KV secrets, tokens/leases, Transit encryption, and PKI, Spring Vault also provides `VaultTransformOperations` to call the **Transform secrets engine**. This is an extended engine designed for sensitive data that must preserve a specific format, such as payment card numbers, identifiers, or masked fields displayed to support staff.

**Prerequisites:** The Transform secrets engine is a commercial feature requiring **Vault Enterprise licensed for Advanced Data Protection Transform (ADP-Transform)** or an **HCP Vault Dedicated** environment with the appropriate entitlement. Adding the Spring Vault dependency **does not automatically provide** the engine or license. Standard Vault Community/OSS cannot run a Transform lab simply by calling `opsForTransform()`.

After this lesson, you will be able to:

- Explain `VaultTransformOperations` and distinguish it from `VaultTransitOperations`.
- Differentiate **FPE**, **masking**, and **tokenization**, especially regarding data recoverability.
- Understand Transform **role**, **transformation**, **template**, **alphabet**, entitlement, and policy configuration.
- Use Spring Vault to `encode`, `decode`, select transformations, and handle batches.
- Write integration tests, handle errors, and choose alternatives when the environment lacks Transform.

## 1. Choosing the Right Engine: Transform vs. Transit

**Transit** primarily provides centralized encryption/decryption, signing, and HMAC. Transit ciphertexts typically take the form `vault:vN:...`, which does not preserve the input format. **Transform** addresses scenarios where external data must preserve a specific structure or be replaced by a token.

| Criterion | Transit | Transform |
|---|---|---|
| Goal | Encryption as a Service, signing, HMAC | FPE, masking, tokenization |
| Returned data | Ciphertext in Transit format | FPE preserves configured structure; masking obscures characters; tokenization returns a token |
| Spring Vault API | `VaultTransitOperations` | `VaultTransformOperations` |
| Call path | `transit/encrypt/<key>`, `transit/decrypt/<key>` | `transform/encode/<role>`, `transform/decode/<role>` |
| Configuration | Transit key and ACL | Role, transformation, template/alphabet, token store, and ACL |
| Product requirement | Included in Vault OSS as appropriate | Requires Vault Enterprise ADP-Transform entitlement or appropriate HCP Vault Dedicated tier |

### Three Types of Transformations

| Type | Mechanism | Recover Original Value? | Notes |
|---|---|---|---|
| **FPE** (Format-Preserving Encryption) | Encrypts while preserving length and character set per template; FF1 used for new transformations in Vault 2.2+ | **Yes**, via decode if the required key/tweak are retained | Preserving format does not guarantee preserving checksums/Luhn or all business rules |
| **Masking** | Replaces matched characters with a mask character (`*`, `X`, ...) | **No**, no decode recovery | Suitable for display, not reversible encryption |
| **Tokenization** | Associates sensitive values with tokens that do not directly contain the original data | **Yes via Vault decode** while the mapping remains valid and the token has permission | Stateful; tokens may differ in format and length from the original value |

Saying "the token cannot be reversed from the token string itself" **does not mean** Vault cannot detokenize: Vault maintains the mapping state needed for `decode`. If the mapping/token expires or is lost, recovery may no longer be possible.

For example, a test number `4111111111111111` can be transformed by FPE into another digit string of the same length, tokenization produces a token of a different type, and masking covers most digits. These are **conceptual descriptions**, not actual runtime outputs or deterministic ciphertexts.

```mermaid
flowchart LR
    A["Java application"] -->|opsForTransform| B["Vault Transform engine"]
    B --> C["Role: payments"]
    C --> D["Transformation: card-fpe"]
    D --> E["Template / alphabet"]
    E --> F["Encode or decode"]
    I["Workload auth + ACL"] -->|Controls API| B
    L["Enterprise entitlement"] -->|Enables engine| B
```

## 2. Enterprise Prerequisites and Mandatory Configuration

For `VaultTransformOperations` to actually work, **four independent conditions** must be met:

1. **Product entitlement:** the server/cluster is licensed to use Transform (Vault Enterprise ADP-Transform or appropriate HCP Vault Dedicated).
2. **Secrets engine mount:** an operator has enabled the engine at the expected path, e.g., `transform/`. Having the entitlement without mounting the engine still prevents calling `encode`.
3. **Transform configuration:** the corresponding role and transformation exist; FPE/masking have matching templates/alphabets, and tokenization has an appropriate state store.
4. **Workload identity + ACL:** the application token is authorized to call the exact `encode/<role>` or `decode/<role>` endpoint.

```mermaid
flowchart TD
    A["Spring Vault has VaultTransformOperations"] --> B{"Cluster has Transform entitlement?"}
    B -->|No| X["Cannot use Transform on this cluster"]
    B -->|Yes| C{"Mount / role / transformation ready?"}
    C -->|No| Y["Operator configures engine"]
    C -->|Yes| D{"Workload token has ACL?"}
    D -->|No| Z["Fix auth/policy for the role"]
    D -->|Yes| E["encode/decode per permissions"]
```

### A Role Is Not an ACL Policy

- **Transform role** (e.g., `payments`) lists the transformations permitted for use. If a role allows multiple transformations, the client must explicitly select the target transformation.
- **Transformation** (e.g., `card-fpe`) defines the processing type `fpe`, `masking`, or `tokenization`, template, tweak source, and `allowed_roles`.
- **Template** defines how to match/restore data regions; **alphabet** defines the input/output character set for FPE.
- **Vault ACL policy** restricts which **tokens** can call `transform/encode/payments` or `transform/decode/payments`.

Having a role exist does not grant API permissions to a token. A token permitted to call the endpoint also cannot arbitrarily use transformations outside the role or write administrative configs without a separate ACL.

## 3. Preparing the Practice Environment: For Operators

The examples below require **Vault Enterprise/HCP with Transform**, using an appropriate operator token. The Java application's token must never be used to enable the engine or create roles.

```bash
# Enable the engine if the transform mount does not yet exist
vault secrets enable -path=transform transform

# Role payments is permitted to use transformation card-fpe
vault write transform/role/payments transformations=card-fpe

# Create transformation using a built-in template
vault write transform/transformations/fpe/card-fpe \
  template=builtin/creditcardnumber \
  tweak_source=internal \
  allowed_roles=payments

# Send a test number (never use a real PAN in a lab)
vault write transform/encode/payments value=4111111111111111
```

Read the actual `encoded_value` from the response and pass it to the decode endpoint:

```bash
vault write transform/decode/payments value="<received_encoded_value>"
```

This is a minimal configuration to illustrate the API. `tweak_source=internal` avoids passing a tweak, but you must evaluate correlation risks on duplicate values and security requirements for your data characteristics. Production may require `supplied`/`generated` with corresponding tweak management workflows.

**Do not skip data validation after FPE:** a value whose length/character set is preserved can still fail an external system's checksum. Formats with Luhn checks such as card numbers are a classic example.

### Minimal ACL for Applications

If an application only writes transformed values, grant only encode:

```hcl
path "transform/encode/payments" {
  capabilities = ["update"]
}
```

Add decode only when the business logic is authorized to inspect the original value:

```hcl
path "transform/decode/payments" {
  capabilities = ["update"]
}
```

Do not grant normal workloads access to `transform/role/*`, `transform/transformations/*`, `transform/template/*`, `transform/alphabet/*`, or token store administration. Workloads should authenticate via Kubernetes Auth, AppRole, or an organization-approved mechanism using short-lived tokens and minimal ACLs.

### HTTP Protocol Uses the `value` Field

Transform calls send text values in the `value` field:

```http
POST /v1/transform/encode/payments HTTP/1.1
X-Vault-Token: <workload-token>
Content-Type: application/json

{"value":"4111111111111111"}
```

A successful response contains `data.encoded_value`; decode calls `POST /v1/transform/decode/payments` with JSON `{"value":"<encoded_value>"}` and returns `data.decoded_value` if the transformation supports decoding. Unlike raw HTTP Transit encrypt/decrypt, **do not Base64-encode `value` out of Transit habit**.

## 4. Integrating `VaultTransformOperations` in Spring Vault

Spring Vault has provided `VaultTransformOperations` since version **2.3**. `VaultTemplate`/`VaultOperations` exposes:

| Method | Function |
|---|---|
| `opsForTransform()` | Obtains the API for the default `transform` mount |
| `opsForTransform(String path)` | Obtains the API when the engine is mounted at a different path |
| `encode(String roleName, String plaintext)` | Encodes a string value under the role |
| `decode(String roleName, String ciphertext)` | Decodes a value if the transformation supports it |
| `encode(String roleName, TransformPlaintext value)` | Encodes with context, allowing transformation/tweak selection |
| `decode(String roleName, TransformCiphertext value)` | Decodes using a value object and context |
| `encode(String roleName, List<TransformPlaintext> items)` | Batch encode, returning `List<VaultTransformEncodeResult>` |
| `decode(String roleName, List<TransformCiphertext> items)` | Batch decode, returning `List<VaultTransformDecodeResult>` |

### Java Example: FPE Encode/Decode of a Single Value

With the `payments` role bound only to `card-fpe` as configured, the application can use the concise string API. Java 17+ and Spring Boot example with an auto-configured `VaultTemplate` bean:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.VaultTransformOperations;

@Service
public class CardTransformService {

    private static final String ROLE = "payments";
    private final VaultTransformOperations transform;

    public CardTransformService(VaultTemplate vaultTemplate) {
        // Role and transformation are pre-created by a Vault operator.
        this.transform = vaultTemplate.opsForTransform("transform");
    }

    public String encodeTestCard(String pan) {
        // 16-digit check is for lab illustration only; production needs full validation.
        if (pan == null || !pan.matches("[0-9]{16}")) {
            throw new IllegalArgumentException("Expected 16 digits");
        }
        return transform.encode(ROLE, pan);
    }

    public String decodeAuthorizedCard(String encoded) {
        // Call only in use cases authorized to read the original data.
        if (encoded == null || encoded.isBlank()) {
            throw new IllegalArgumentException("Missing encoded value");
        }
        return transform.decode(ROLE, encoded);
    }
}
```

This code calls Vault from the server using the **workload's Vault token** configured at the application layer. Never create or modify roles here; never write root tokens into Java, YAML files, or logs. If the workload only has an encode policy, `decodeAuthorizedCard()` must be denied by Vault; that is the **intended result of least privilege**.

When using `String`, Spring Vault handles payload conversion for the API call; for data containing special characters or byte sources, prefer explicit value objects with `StandardCharsets.UTF_8`.

### Selecting a Transformation with `VaultTransformContext`

If a role allows multiple transformations, supply the transformation name to use. For example, if `payments` allows both `card-fpe` and another transformation, the application must select `card-fpe` for card data:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.vault.support.TransformCiphertext;
import org.springframework.vault.support.TransformPlaintext;
import org.springframework.vault.support.VaultTransformContext;

VaultTransformContext ctx =
    VaultTransformContext.fromTransformation("card-fpe");

TransformPlaintext input =
    TransformPlaintext.of("4111111111111111", StandardCharsets.UTF_8)
                      .with(ctx);

TransformCiphertext encoded = transform.encode("payments", input);
String encodedText = encoded.getCiphertext();

TransformPlaintext recovered =
    transform.decode("payments", encoded.with(ctx));
String original = recovered.asString(StandardCharsets.UTF_8);
```

`transform` in this example comes from `VaultTransformOperations` in the service above. This is a **code snippet** that must be placed inside a method using an injected field and proper exception handling. Spring Vault's `VaultTransformContext` provides `builder()`, `fromTransformation(...)`, and `fromTweak(...)`. With FPE `tweak_source=supplied`, the client must also provide the **exact same tweak** during both encode and decode. Tweak data is a cryptographic parameter and must not be randomly regenerated on each decode.

Example building a context when the operator requires a client-supplied tweak:

```java
byte[] tweak = "tenant1".getBytes(StandardCharsets.UTF_8);
VaultTransformContext ctxWithTweak = VaultTransformContext.builder()
    .transformation("card-fpe")
    .tweak(tweak)
    .build();
```

Valid tweak lengths depend on the FPE algorithm and Vault configuration; for instance, `tenant1` is **7 bytes** long, fitting legacy FF3-1 constraints, **not a general rule for FF1**. In Vault 2.2+, new FPE transformations use FF1 where `max_tweak_len` governs the limit; always verify the version and operator's configuration contract.

If using `tweak_source=generated`, Vault generates a tweak and returns it alongside the encoded result. To decode later, the application must store the tweak alongside the encoded record and pass the exact same value back; check how your Spring Vault version exposes the tweak in the result, or use a controlled HTTP call when metadata not exposed by the high-level API is needed. Never attempt to decode without the tweak.

## 5. Batch Processing and Per-Item Error Handling

Spring Vault supports batches of `List<TransformPlaintext>` and `List<TransformCiphertext>`. Batching reduces round trips to Vault, but the application must still attach a **business ID** to each item, verify count/ordering, and distinguish per-item errors from whole-HTTP-request errors.

Example encoding three test card numbers that have passed validation:

```java
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.ArrayList;
import org.springframework.vault.VaultException;
import org.springframework.vault.support.TransformPlaintext;
import org.springframework.vault.support.VaultTransformContext;
import org.springframework.vault.support.VaultTransformEncodeResult;

record CardInput(String id, String testPan) {}
record CardOutput(String id, String encoded, String error) {}

List<CardInput> cards = List.of(
    new CardInput("card-101", "4111111111111111"),
    new CardInput("card-102", "5555555555554444"),
    new CardInput("card-103", "4000000000000002")
);

List<TransformPlaintext> request = cards.stream()
    .map(card -> TransformPlaintext.of(
            card.testPan(), StandardCharsets.UTF_8)
        .with(VaultTransformContext.builder()
            .transformation("card-fpe")
            .reference(card.id())
            .build()))
    .toList();

List<VaultTransformEncodeResult> results;
try {
    results = transform.encode("payments", request);
} catch (VaultException ex) {
    // Request-level failure: auth, policy, engine, network...
    // Never mark individual items as succeeded.
    throw new IllegalStateException("Transform batch is unavailable", ex);
}

if (results == null || results.size() != cards.size()) {
    throw new IllegalStateException("Unexpected Transform batch size");
}

List<CardOutput> output = new ArrayList<>();
for (int i = 0; i < cards.size(); i++) {
    String id = cards.get(i).id();
    VaultTransformEncodeResult item = results.get(i);
    if (item.isSuccessful()) {
        String encoded = item.get().getCiphertext();
        output.add(new CardOutput(id, encoded, null));
    } else {
        // item.getCause() can be inspected for sanitized telemetry.
        output.add(new CardOutput(id, null, "TRANSFORM_ITEM_FAILED"));
    }
}
```

This Java snippet is **illustrative for integration**, meant to sit inside a service with `transform` initialized as before. `VaultTransformContext.builder().reference(...)` is available in newer Spring Vault API lines (consult your version's Javadoc); on older versions, correlate IDs at the application layer by item index.

Batch results match input order, so they can be correlated by index **after verifying the item count**. `isSuccessful()` checks success of **an individual received result**, `getCause()` can provide the failure cause, and `get()`/`getAsString()` may throw if the item failed. If Vault returns an HTTP error before the client parses the body, the application may only see a request-level exception: never treat that as proof that every item failed or succeeded.

For batch decode, pass `List<TransformCiphertext>` and receive `List<VaultTransformDecodeResult>`; check `isSuccessful()` before calling `get().asString(StandardCharsets.UTF_8)`. Never mix items targeting different roles in a single batch; the role is a shared parameter of the call. When using multiple transformations within the same role, each item requires the right context.

### Retrying When a Request Lacks a Reliable Response

Retrying FPE with a `generated` tweak may produce a different ciphertext/tweak, and non-convergent tokenization may issue a new token. Therefore, persist `itemId`, processing state, and required metadata (such as tweak/expiration/role/transformation), and reconcile before retrying. Never rely on ciphertext or token determinism for idempotency.

## 6. Operational Differences Between FPE, Masking, and Tokenization

### FPE: Understanding Tweaks, Keys, and Formats

FPE strives to preserve the syntactic format of data within a template/alphabet, making it useful when a column accepts only fixed-length digits. However:

- The **input domain size** must be large enough to reduce guessing risks. Short PINs may not meet algorithmic bounds; preserving format does not make a low-entropy value secure in all scenarios.
- `tweak` participates in the transformation. With `supplied` or `generated`, a missing or wrong tweak can cause decode to fail or fail to recover the original data.
- FPE is **not** a system that guarantees Luhn checksums, application-level uniqueness, foreign key constraints, or legacy system data type rules.
- If upgrading Vault, check the active algorithm and migration plan. Per Vault 2.2+ documentation, **FF3-1 is deprecated for new creation** and new FPE transformations use **FF1**; legacy data requires a compatibility/migration plan, using Transform's dedicated `rewrap` endpoint.

If someone chooses FPE solely to "keep 16 digits", also assess information leakage risks, input constraints, and compliance requirements. **FPE alone does not guarantee PCI DSS compliance or eliminate all payment data risks**; the system must enforce additional controls.

### Masking: No Decode Path

Example where an operator creates a dedicated transformation to mask data for a customer support system:

```bash
vault write transform/role/support-view transformations=card-mask
vault write transform/transformations/masking/card-mask \
  template=builtin/creditcardnumber \
  masking_character=X \
  allowed_roles=support-view

vault write transform/encode/support-view value=4111111111111111
```

The masked output contains mask characters per the template and config; `decode` cannot be called to recover the original number. If the business still needs the original value, store it in a protected source or choose another mechanism. Services that only display masked data **do not need decode permissions**.

### Tokenization: Stateful, Token Expiration, and Recovery Permissions

With tokenization, Vault generates a replacement token; the output format need not resemble the input and depends on the transform configuration. Tokenization **must store mappings/state** to support decoding; state can live in Vault's backend or a supported external store. Operators are responsible for configuring token expiration, storage, backup/restore, and authorization.

Example where an operator creates a separate tokenization role/transformation:

```bash
vault write transform/role/customer-tokens transformations=customer-token
vault write transform/transformations/tokenization/customer-token \
  allowed_roles=customer-tokens

vault write transform/encode/customer-tokens value="customer-id-782"
```

With a valid token, `transform/decode/customer-tokens` can return the original input. Grant decode permissions only to workloads with a controlled need; services writing tokens for reference typically need only encode. Never treat tokens as "strictly anonymous" if any principal holds decode permission, other metadata can correlate identities, or the token itself acts as a sensitive lookup key.

Tokenization supports a **convergent** configuration under certain conditions: the same plaintext and expiration can yield the same token. This mode introduces security/privacy trade-offs because equality between values becomes observable. Never enable convergent mode merely as a shortcut for idempotency; use business IDs and explicit data policies instead.

### How Much Does the Spring Vault API Cover?

`VaultTransformOperations` focuses on Transform engine **encode/decode** using strings, value objects, and batches. It does not replace role/transformation admin APIs, nor does it expose separate Java methods named `tokenize`, `detokenize`, or `mask`. Applications still invoke `encode` and (when supported) `decode` against a **role configured with the corresponding transformation type**. Extended operations such as reading token metadata, checking token existence, rewrapping/migrating, or administering transformations may require controlled HTTP API calls via `VaultTemplate`/HTTP client and dedicated policies after verifying your Vault version.

## 7. Common Errors and What to Conclude

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Attempting `vault secrets enable transform` fails as engine is unavailable | Environment lacks Transform entitlement, or incompatible config/version | Operator checks license/entitlement and product capability; do not assume adding Spring Vault solves it |
| `404` or "unsupported path" on encode | Wrong mount, engine not enabled, or nonexistent path | Confirm mount with operator; check path in `opsForTransform(...)` |
| `403` | Token lacks ACL, wrong auth mapping, or enterprise/namespace policy | Verify identity, namespace, and exact endpoint policy; never use a root token |
| Role or transformation not found | Missing config, misspelled role, or transformation disallowed on role | Operator checks `transform/role/*`, `allowed_roles`, and config |
| HTTP 400 on input/tweak/template | Input fails template, exceeds FPE bounds, wrong tweak, or wrong transformation | Fix input/context per config contract; do not retry blindly |
| FPE decode succeeds but downstream reports format error | FPE does not preserve checksums or business rules outside the template | Verify schema and check digits; consider tokenization or token references |
| Decoding a masked value | Masking has no reversible mechanism | Redesign architecture; do not request extra permissions to try decoding |
| Token decode fails | Token expired, mapping purged, or missing permission | Classify error; review state retention and expiration policies |
| `429`/`5xx`/timeout | Vault overload, network drop, infrastructure issue | Bounded retries with backoff and jitter; preserve unconfirmed state |
| Spring throws exception before batch results arrive | Client received no valid body or Vault rejected the request | Do not misclassify individual item states; investigate cause and reconcile |

For `403` and configuration errors, repeated retries will not resolve the root cause. For timeouts after sending a request, consider idempotency: if the operation is tokenization, a new mapping may already have been created even though the client never received the token. Persist an `UNKNOWN` state and reconcile or handle per business strategy rather than assuming the request never ran.

### Without Vault Enterprise: Choosing the Right Development Path

On a local machine or CI running only Vault OSS, mocked unit tests cannot serve as proof that Transform works in reality. Three distinct implementation paths exist:

1. **Business strictly requires FPE/tokenization:** request a test environment with Transform entitlement, provision a minimal dedicated config, and run real integration tests against it. When the engine is absent, startup configuration should clearly report the missing capability.
2. **Business only needs encryption/decryption:** consider `VaultTransitOperations` on Vault OSS if ciphertexts do not need to preserve format; evaluate impacts on schemas, searchability, migrations, and decode authorization.
3. **Business only needs to mask displayed values:** apply masking at the application layer after proper authentication/authorization. Masking does not provide the guarantees of FPE or tokenization and must never be used as an "equivalent replacement" where cryptographic protection is required.

Avoid automatically falling back from FPE to Base64, ad-hoc hashes, or a weak algorithm just to "keep the app running." Choosing an alternative is an architectural and data-governance decision that must be reviewed against security/compliance requirements.

## 8. Security, Monitoring, and Data Lifecycle

**Encoding does not automatically hide data from every party.** The application still holds plaintext before sending it; users with decode permission or key/state admin access may be able to recover it. Designs must separate permissions and data flows from the start.

Recommended operational practices:

- **Authorization:** grant `encode` to writer services and `decode` to the few services that genuinely need plaintext; separate operators managing roles/transformations, and govern Vault namespaces and workload auth.
- **State management:** for FPE with client/Vault-generated tweaks, store required tweaks alongside protected data explicitly; for tokenization, establish expiration, backup, restore, and token-store migration policies.
- **Keep configs compatible:** changing keys, deleting transformations, modifying templates/alphabets, or switching algorithms can render previously encoded data undecodable. Test migrations on test data and keep rollback/restore paths ready before changing configs.
- **Never log sensitive data:** never log plaintext, Vault tokens, original PANs, tokenization tokens, or full ciphertexts in metrics/logs/traces. Use normalized `operation`, `roleAlias`, `errorCode`, and correlation IDs.
- **Measure performance:** track encode/decode success rates, errors by role and transformation type, p50/p95/p99 latency, batch sizes, and separate auth/license/config failures.
- **Bound load:** size batches appropriately, cap concurrency/timeouts, test under Vault latency, and apply appropriate circuit breakers. Never broaden decode permissions solely for observability or debugging.

## 9. Practice Exercise and Integration Testing

Build a test matrix on **Vault with ADP-Transform entitlement**, a `transform` mount, and test roles. Never use real card numbers or real personal data.

| Test Case | Outcome to Verify |
|---|---|
| FPE encode then decode a valid value | Round-trip yields exact original string; encoded format matches template |
| Role has multiple transformations but request omits name | Clear request error, followed by selecting via `VaultTransformContext.fromTransformation(...)` |
| Input violates template or is too short for FPE | Rejected/handled per contract; app persists no invalid data |
| `tweak_source=supplied`: correct tweak then wrong tweak | Only the matching context recovers the original value per algorithm contract |
| Batch of three valid items | Output count matches input; ID correlation and ordering are preserved |
| Batch with invalid item, request error, or mixed results | Confirmed successes are preserved; item/request errors are handled distinctly |
| Masking encode and attempted decode | Encode produces masked output; decode is rejected as a recovery operation |
| Tokenization encode/decode and expiration check | Token does not reveal plaintext; decode depends on permissions and active mapping |
| Token with only `transform/encode/payments` calls decode | Vault returns permission error; no plaintext exposed |
| App token attempts to write role/transformation | ACL blocks it; engine remains unmodified |
| Run from Vault OSS machine/CI | Unit tests for error-handling code pass; Transform integration tests are marked as requiring Enterprise |
| Timeout/429/503 during encode | Bounded retries; logs expose no data; unconfirmed states are handled explicitly |

If your organization only has Vault OSS in CI, you can **mock `VaultTransformOperations`** to verify that controllers/services enforce authorization and error classification; however, that test does not validate Transform algorithms, roles/templates, entitlements, or Vault ACLs. Those paths require end-to-end tests on a licensed cluster.

### Self-Check Questions

1. Why does successfully creating a `VaultTransformOperations` bean not prove the server supports Transform?
   *Because instantiating the Java object is independent of Vault's license, mount, roles, and ACLs.*
2. Why should a service that only needs to store tokens not be granted decode permissions?
   *Because decode allows recovering the original value from a token while the mapping remains valid.*
3. When FPE preserves 16 digits, is the encoded card number guaranteed to pass a Luhn check?
   *No. FPE enforces configured format properties and does not automatically preserve checksums outside the template.*
4. Why can't Vault OSS run "simulated" Transform integration tests using `VaultTransitOperations`?
   *The two secrets engines have different APIs and capabilities, notably FPE/tokenization and entitlement requirements.*

## 10. Key Takeaways

- Spring Vault's `VaultTransformOperations` supports `encode`, `decode`, and batches via the Transform engine, **but the engine requires the corresponding Enterprise/HCP entitlement**.
- FPE is reversible and preserves format within bounds; masking is irreversible; tokenization can be decoded via Vault while mappings remain valid.
- Role/transformation/template/alphabet are engine configs; ACLs control **who** can call `encode`/`decode`. Java applications should only consume operator-managed roles.
- Tweaks, decode permissions, token stores, and configuration changes determine long-term data recoverability; plan them upfront.
- Mocked unit tests do not replace integration tests on a Transform-enabled Vault; when entitlements are absent, clearly surface the missing capability and choose an architecture aligned with real requirements.

## Official References

1. [HashiCorp Vault — Transform secrets engine](https://developer.hashicorp.com/vault/docs/secrets/transform): Enterprise/ADP-Transform entitlement, FPE, masking, tokenization models, roles/templates/alphabets.
2. [HashiCorp Vault — Transform HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/transform): role, transformation, `encode`, `decode`, batch, and advanced endpoints.
3. [Spring Vault — `VaultTransformOperations` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTransformOperations.html): `encode`/`decode` signatures, context and batch overloads.
4. [Spring Vault — `VaultTransformContext` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultTransformContext.html): transformation selection, tweak, reference.
5. [Spring Vault — `TransformPlaintext`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/TransformPlaintext.html) and [`TransformCiphertext`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/TransformCiphertext.html): value objects and encoding.
6. [Spring Vault — `VaultTransformEncodeResult`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultTransformEncodeResult.html) and [`VaultTransformDecodeResult`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultTransformDecodeResult.html): per-item batch success/failure results.
