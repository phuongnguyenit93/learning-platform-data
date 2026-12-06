# Transform Encode, Decode, and Server-Side Role Configuration

## 1. The Problem: Controlled Sensitive Data Transformation via Vault

In Java applications using **Spring Vault** to access **HashiCorp Vault**, sensitive data is not limited to passwords, API keys, or certificates. Some systems also process business values with fixed formats such as customer IDs, identification numbers, delimited strings, or values used when integrating with legacy systems. An application may need to store or transmit **a transformed representation**, with only an authorized service able to recover the original value.

The **Vault Transform secrets engine** provides `encode` and `decode` APIs to perform several data transformations on the Vault server side. The key is that **roles and transformations are configured on the server**: the application only calls an authorized role, while Vault determines the algorithm, format, and access permissions for the transformation.

For example, an ingestion service stores a value formatted as `1111-2222-3333-4444` after applying **Format-Preserving Encryption (FPE)**. The result retains the shape of four digit groups, staying compatible with a fixed-format storage system. Another service granted `decode` permission can decrypt it when there is a valid business need.

> **Deployment requirement:** Transform is a licensed feature of HashiCorp Vault (Vault Enterprise with the Advanced Data Protection Transform module, or an HCP Vault Dedicated tier with the corresponding feature). Vault Community or Vault dev without this license may not be able to mount `transform`. Verify your edition and license before running the practice exercises.

In the **Extended Engines** chapter of the **SPRING_VAULT** module, this lesson connects Transform with `VaultOperations`/`VaultTemplate` calls, workload authentication, Vault ACLs, error handling, monitoring, and integration testing. KV secrets, tokens/leases, Transit encryption, and PKI remain separate components in the Vault architecture; do not try to replace all of their functions with Transform.

After studying this lesson, you will:

- Distinguish **FPE**, **masking**, and **tokenization**; know which types allow data recovery.
- Understand the relationship between **role**, **transformation**, **template**, and **alphabet** administered in Vault.
- Configure roles on the server side and then call `transform/encode/<role>` and `transform/decode/<role>`.
- Integrate encode/decode into Java via Spring Vault, reading and validating API responses safely.
- Design separate permissions for encode-only services and decode-authorized services, write tests, and manage the data lifecycle.

## 2. How Does Transform Process Data?

An application typically only needs to know its **assigned role name**, the input data shape, and the policy for handling results. Vault stores the transformation, template, alphabet, and corresponding cryptographic material on the server side.

```mermaid
sequenceDiagram
    participant Admin as Vault Administrator
    participant App as Spring Vault / Java
    participant Vault as Vault Transform
    participant Store as Database

    Admin->>Vault: Configure template, role, transformation, and ACL
    App->>Vault: POST transform/encode/payments<br/>value = original data
    Vault->>Vault: Authenticate workload, check ACL and role
    Vault->>Vault: Apply permitted transformation
    Vault-->>App: data.encoded_value
    App->>Store: Store transformed value
    Note over App,Vault: When business permission and ACL allow decode
    App->>Store: Read transformed value
    App->>Vault: POST transform/decode/payments<br/>value = transformed data
    Vault-->>App: data.decoded_value
    App->>App: Use original data only within required scope
```

Distinguish Transform's `encode` from Base64:

- **Transform `encode`** calls the engine to perform a configured transformation, such as FPE or tokenization.
- **Base64 encoding** only changes byte representation; anyone can Base64-decode, so Base64 itself provides no secret protection.
- **Transit `encrypt`** takes Base64-encoded data per the Transit contract and returns a versioned ciphertext like `vault:vN:...`. Transform `encode` typically takes `value` as the **raw string matching the transformation's format**, without requiring the app to Base64-encode the whole `value` as Transit does.

### 2.1. Three Core Transformation Types

| Type | Meaning | Recoverable? | Output Characteristics |
| --- | --- | --- | --- |
| **FPE** (Format-Preserving Encryption) | Encrypts data while maintaining shape according to the chosen template/alphabet. | Yes, while Vault retains the matching transformation and decode permission is held. | Typically preserves length/format of the transformed portion; does not guarantee preserving all business rules. |
| **Masking** | Replaces matched characters with a mask character (e.g., `*`). | **No**; obscures the original data. | Useful for displaying or sharing redacted data. |
| **Tokenization** | Replaces a sensitive value with a token unrelated in format; Vault manages the mapping. | Recoverable via `decode` with valid permissions and active token state. | Stateful; typically Base58 tokens that do not preserve original format or length. |

**Note:** Calling all three "encryption" is misleading. Masking has no decode path to recover the original value. Tokenization depends on maintaining the mapping/token store. FPE is structured encryption; preserving format does not ensure data still passes every validation rule such as Luhn checksums, check digits, value ranges, or referential integrity.

## 3. Server-Side Role Configuration

Transform uses four conceptual layers:

| Resource | Role | Example |
| --- | --- | --- |
| **Role** | High-level name the app calls in `encode`/`decode` paths; binds a list of transformations. | `payments` |
| **Transformation** | Defines transformation type, template used, tweak, and list of allowed roles. | `ccn-fpe` |
| **Template** | Rules for recognizing and formatting the data region to transform. | `ccn` with four groups of 4 digits |
| **Alphabet** | Valid character set for the FPE-encrypted portion of data. | `builtin/numeric` (digits 0–9) |

Two important rules:

1. **The role declares which transformations it can use.** If a role has multiple transformations, the app must specify `transformation` in the request.
2. **The transformation declares `allowed_roles`.** The role must be permitted to use that transformation; configuring only one side without the other can cause `encode`/`decode` to be rejected.

This is a **Transform role**, distinct from **AppRole**, Kubernetes Auth, or other authentication roles. Vault ACL permissions on the API endpoint remain an independent control layer.

### 3.1. Prerequisites

Assume the Vault cluster has the Transform feature, the administrator has a token with engine configuration rights, and wants to mount at `transform/`. Run the following commands in a properly licensed test environment:

```bash
# Executed only by an administrator or Vault configuration pipeline.
vault secrets enable -path=transform transform
```

If the engine is already mounted, do not re-run enable; inspect the existing mount/path and adjust paths in the examples below. In production, configuration should be managed via IaC or reviewed pipelines.

### 3.2. Declaring a Template for Numeric Data

Create a template for four groups of four digits, separated by hyphens or spaces:

```bash
vault write transform/template/ccn \
  type=regex \
  pattern='(\d{4})[- ](\d{4})[- ](\d{4})[- ](\d{4})' \
  encode_format='$1-$2-$3-$4' \
  alphabet=builtin/numeric
```

Explanation:

- `type=regex`: uses a regular expression to capture data segments.
- Capture groups `(\d{4})`: select the exact digits that will be transformed.
- Non-captured `[- ]`: describes delimiters; the template can preserve or reformat them.
- `encode_format='$1-$2-$3-$4'`: normalizes the output representation to hyphenated form.
- `alphabet=builtin/numeric`: characters participating in FPE belong to Vault's built-in numeric alphabet.

This represents a **value shape for demonstration**, not an assertion that this is a valid payment card number. In real systems, check additional business constraints and sensitive data regulations. Regex only checks character patterns; a format-matching string is not necessarily a valid identifier.

### 3.3. Creating the Role and FPE Transformation

```bash
# Role that applications will call; the transformations list can be expanded.
vault write transform/role/payments transformations=ccn-fpe

# Create the FPE transformation and allow only the payments role to use it.
vault write transform/transformations/fpe/ccn-fpe \
  template=ccn \
  tweak_source=internal \
  allowed_roles=payments
```

In some versions, the API validates resource references in configuration order; when using pipelines, provision the template first and verify state after creating each resource type. The command above uses `tweak_source=internal` so the encode/decode exercise does not have to pass an extra tweak through the app.

**What is a tweak?** FPE uses an additional parameter called a *tweak* alongside encryption. A tweak is not a password, but must be handled consistently between encode and decode:

| `tweak_source` | On Encode | On Decode | Notes |
| --- | --- | --- | --- |
| `internal` | Vault maintains an internal tweak for the transformation. | Vault uses the matching tweak. | Convenient; repeated transforms of the same input/config can reveal equality. |
| `generated` | Vault generates and returns a tweak on encode. | The app must supply the received tweak. | Must store **the tweak with the encoded result**; losing the tweak may make decoding impossible. |
| `supplied` | The app provides a tweak in Vault's expected format. | Supply the **exact same tweak** again. | In the API, tweak is a Base64 string of tweak bytes; check length/algorithm per Vault version. |

When using `generated` or `supplied`, design your data model to store **the encoded value, transformation name, tweak, and any required configuration version/context**. Losing part of that metadata can render stored data unrecoverable. With `internal`, the app does not send a separate tweak, yet must still manage the transformation's lifecycle.

### 3.4. Reading Back Vault Configuration

```bash
vault read transform/role/payments
vault read transform/transformation/ccn-fpe
vault read transform/template/ccn
```

Verify that the role includes `ccn-fpe`, the transformation is of type `fpe` referencing template `ccn`, `allowed_roles` includes `payments`, and `tweak_source=internal`. The read path for a transformation (`transform/transformation/<name>`) can differ from the type-specific creation path (`transform/transformations/fpe/<name>`); do not assume a single endpoint path across all admin operations.

Resources may vary across Vault versions. When expanding to multiple transformations, review the API for your exact version and minimal organization-approved settings.

## 4. Practicing Encode and Decode via a Role

### 4.1. Encoding an Original Value

After granting permissions to the calling identity:

```bash
vault write transform/encode/payments \
  value=1111-2222-3333-4444 \
  transformation=ccn-fpe
```

An illustrative response looks like:

```text
Key              Value
---              -----
encoded_value    9300-3376-4943-8903
```

The value in this illustration **is not a fixed output**. Never write unit tests expecting ciphertext to match a string copied from documentation.

In the HTTP request, the path and request body take the form:

```http
POST /v1/transform/encode/payments
Content-Type: application/json
X-Vault-Token: <WORKLOAD_TOKEN>

{
  "value": "1111-2222-3333-4444",
  "transformation": "ccn-fpe"
}
```

The response `data.encoded_value` is the transformed string. The `transformation` field can be omitted **if the role binds only one transformation**; in this example, specifying it explicitly makes the domain contract easy to verify.

### 4.2. Decoding with the Same Role and Transformation

Use the **exact `encoded_value` returned by Vault during encode**; never modify it manually or pass illustrative documentation strings as real data:

```bash
vault write transform/decode/payments \
  value='<ENCODED_VALUE_FROM_VAULT>' \
  transformation=ccn-fpe
```

When the transformation and metadata match, the output looks like:

```text
Key              Value
---              -----
decoded_value    1111-2222-3333-4444
```

With certain templates, Vault also supports configuring a **decode format** to return only a partial formatted view, such as only the last four digits. The path takes the form `transform/decode/<role>/<decode_format>`; the format must be predefined in the template. Do not confuse partial decoding for display with preventing callers from recovering full data: decode authorization must be enforced at the role/ACL and service logic layers.

### 4.3. Round-Trip Principle

```text
plaintext
   └── encode(role, transformation, matching tweak)
            └── encoded_value
                     └── decode(same required configuration)
                              └── plaintext
```

With `tweak_source=internal`, no tweak needs to be carried per request. With `generated` or `supplied`, round-tripping must reuse the exact tweak. Round-tripping is not guaranteed if the transformation is deleted, the role loses access, the tweak is missing, or the data has been altered into an invalid value.

## 5. Authorization: Encode and Decode Are Distinct Capabilities

A well-secured setup typically involves two workloads:

- **Ingestion service**: receives the original value, encodes it, and stores the transformed value; needs only encode permission.
- **Authorized reader**: decodes only when business logic authorizes viewing original data; typically requires end-user authorization checks in the application in addition to Vault ACLs.

Example policy for an **encode-only** application:

```hcl
path "transform/encode/payments" {
  capabilities = ["update"]
}
```

Policy for a service **permitted to decode**:

```hcl
path "transform/decode/payments" {
  capabilities = ["update"]
}
```

If the same service performs both tasks, both paths may be granted after a risk assessment. Never grant `transform/role/*`, `transform/transformations/*`, `transform/template/*`, or engine admin permissions to routine data-processing applications. Workload identities should obtain Vault tokens via Kubernetes Auth, AppRole, or an equivalent workload auth mechanism; Spring Vault manages token lifecycles without embedding tokens in source code.

**Both permission layers must succeed simultaneously:**

1. The token/workload has the right ACL for the `encode` or `decode` endpoint.
2. The Transform role includes the requested transformation, and the transformation allows that role via `allowed_roles`.

Withholding `decode` permission is central to the data protection model. Business queries reading stored records must not arbitrarily invoke decode merely because they have database read access.

## 6. Spring Vault Integration with VaultOperations

Spring Vault provides the generic `VaultOperations.write(...)` API (backed by `VaultTemplate` when configured) to call engine paths. For Transform, a clean approach is writing a small service class that uses the governed role name and centralizes response handling.

The following example targets modern Java, assuming a `VaultOperations` bean is already configured with the Vault endpoint, TLS CA, workload authentication, and appropriate permissions:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class VaultTransformService {
    private static final String ROLE = "payments";
    private static final String TRANSFORMATION = "ccn-fpe";
    private static final String ENCODE_PATH = "transform/encode/" + ROLE;
    private static final String DECODE_PATH = "transform/decode/" + ROLE;

    private final VaultOperations vault;

    public VaultTransformService(VaultOperations vault) {
        this.vault = vault;
    }

    public String encode(String plaintext) {
        return transform(ENCODE_PATH, "encoded_value", plaintext);
    }

    public String decode(String encodedValue) {
        return transform(DECODE_PATH, "decoded_value", encodedValue);
    }

    private String transform(
            String path, String responseField, String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Value must not be blank");
        }

        VaultResponse response = vault.write(path, Map.of(
                "value", value,
                "transformation", TRANSFORMATION));

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Vault Transform returned no response data");
        }

        Object result = response.getData().get(responseField);
        if (!(result instanceof String text) || text.isBlank()) {
            throw new IllegalStateException(
                    "Vault Transform response missing " + responseField);
        }

        return text;
    }
}
```

Usage in a business layer:

```java
String input = "1111-2222-3333-4444";

String encoded = transformService.encode(input);
// Persist only encoded in the database per data protection policy.

String decoded = transformService.decode(encoded);

if (!input.equals(decoded)) {
    throw new IllegalStateException("Transform round-trip mismatch");
}
```

**API takeaways:**

- Requests use `value`, and encode/decode responses read `data.encoded_value` and `data.decoded_value`, respectively.
- `Map.of` with `value` and `transformation` forms the Vault request body and contains no secret keys or role configuration.
- Adjust `transform/encode/payments` and `transform/decode/payments` if the engine is mounted at a different path.
- Never turn every `vault.write` error into `null` or the original plaintext. Authentication failures, missing ACLs, invalid formats, or Vault unavailability must be handled explicitly.
- This code assumes `tweak_source=internal`. If switching to `generated`/`supplied`, update request/response handling to send, store, and reuse the **tweak**; never copy this prototype blindly.
- For sensitive data, avoid printing `plaintext`, `decoded`, or request/response bodies to logs. Java `String` instances are hard to scrub from memory; when policy demands higher protection, evaluate data handling designs and minimize plaintext lifetime.

### 6.1. Avoiding Decode Permissions Where Unneeded

Architectural example:

```mermaid
flowchart LR
    A[Ingestion API] --> B[Ingestion Service: encode]
    B --> C[(Database: encoded value)]
    C --> D[Reader Service: business policy]
    D --> E{Caller authorized?}
    E -->|Yes| F[Vault Transform: decode]
    E -->|No| G[Deny]
    F --> H[Return data as needed]
```

An end user allowed to read a database record is not necessarily allowed to see the original value. Vault ACL checks **have no visibility into** end users if the service uses a single workload token; the application must bind decode calls to business-level authorization and auditing.

## 7. Technical Details to Check When Choosing FPE

### 7.1. Format Preservation Differs from Business Validity

An FPE value looks like the original data because it uses a matching alphabet/template. However, encrypted output does not necessarily preserve:

- Check digits/checksums (such as Luhn).
- Membership in an already-issued set of identifiers.
- Ordering or numerical relationships.
- Organizational identifier validity rules beyond regex syntax.

If an external system validates checksums or exact value domains, evaluate this before storing or transmitting FPE outputs. Never treat "format preservation" as proof that data is normalized or usable in place of real numbers across every system.

### 7.2. Length and Alphabet

For FPE, inputs must satisfy algorithmic length and domain-size requirements. For FF1, beyond API constraints, the input domain must be large enough (for instance, at least 1,000,000 possible elements). Overly short strings or overly narrow alphabets can be rejected or offer inadequate security.

For example, the four-digit-group template in this lesson works better than a single-digit string. If data contains Vietnamese characters, mixed alphanumeric text, or special characters, design a **valid alphabet/template** and test Unicode/normalization in the target system.

### 7.3. Choosing Algorithm and Vault Version

Vault Transform FPE algorithms depend on Vault version. HashiCorp documentation notes that **FF3-1 has been deprecated since Vault 2.2.0**, while new FPE transformations use **FF1**. When upgrading or migrating data encrypted under legacy algorithms, consider Transform's `rewrap` API for your version to convert between supported FPE transformations without exposing plaintext to applications.

Before making configuration changes that affect stored data, create a migration plan, verify legacy decoding capability, check backups, and deploy with rollback capability. Never delete transformations holding keys or mappings still needed for historical data.

## 8. Do Masking and Tokenization Use Encode/Decode Like FPE?

**Masking:** Can use encode to obscure part or all of a value according to a template. Because character masking is lossy, there is no `decode` flow to recover the original value. Suitable when only redacted display is required with no recovery.

**Tokenization:** Some use cases require a token decoupled from the original data's format/length. Vault maintains a stateful mapping, and decoding depends on that mapping, access permissions, and token expiration if configured. Tokens can serve as internal references in place of real values, provided you monitor storage capacity and tokenized state lifecycle.

| Criterion | FPE | Masking | Tokenization |
| --- | --- | --- | --- |
| Encode API | Yes | Yes | Yes |
| Decode API for recovery | Yes, subject to config conditions | No | Yes, while mapping/token remains valid |
| Depends on template and alphabet | Yes | Usually uses a template | Does not transform input via template/alphabet |
| Preserves original format | Aims to preserve format | Value is masked | Normally no |
| Depends on stored mapping state | Not via a token store | No | Yes |
| Suitable scenario | Legacy system requires fixed-format fields | Redacted display | Exchanging reference/token instead of real values |

Do not treat FPE, masking, and tokenization as directly interchangeable settings. Choose based on reversibility requirements, format constraints, storage capabilities, and access control models.

## 9. Common Errors and Operations

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Cannot enable Transform engine | Missing license/feature or wrong deployment type | Verify cluster entitlement and capability before configuring |
| HTTP 403 on encode/decode | Vault token lacks `update` on endpoint, or auth policy mismatch | Check workload identity, token policy, and exact endpoint |
| Invalid role/transformation | Role omits transformation, `allowed_roles` omits role, wrong name or mount | Re-read server-side role and transformation config |
| HTTP 400 on format | Input violates template/alphabet, missing transformation when role has multiple, or wrong tweak | Fix request/schema; never silently alter input data |
| Decode fails to return original data | Wrong transformation, lost/wrong tweak, mutated data, expired tokenization mapping, or deleted transformation | Inspect metadata, data source, and per-type lifecycle |
| HTTP 429/5xx or timeout | Vault overloaded or network/infra disruption | Bounded retries with backoff and latency metrics; never leak plaintext in errors/logs |
| FPE output rejected by another system | Checksum/business domain invalid after encoding | Evaluate data rules before substituting FPE outputs as identifiers |

Spring Vault can throw exceptions on 4xx/5xx responses; distinguish **unauthorized** from **bad data** and **transient failures**. Never fall back to writing plaintext to the database or returning it to users when encode fails just to "keep business flowing."

In operations, monitor:

- `encode`/`decode` call counts and latency by role and workload.
- Authorization denial rates, format errors, missing tweaks, network errors, and timeouts.
- Unusual decode frequencies relative to normal traffic; decode events typically warrant stricter auditing.
- Changes to roles/transformations/templates/`allowed_roles` via administrative systems.
- Recoverability of stored data after upgrades, migrations, or config updates.

Audit logs should capture workload identity, request/correlation ID, role name, operation type, error code, and timestamp. **Never log plaintext, decoded values, Vault tokens, or full sensitive payloads**; review HTTP logging configs across applications and gateways.

## 10. Spring Vault Integration Testing with Transform

Because Transform requires appropriate licensing/features, end-to-end tests must run against a **Vault instance that actually supports Transform**. Do not assume Vault dev or Community containers include the engine. Unit tests mocking `VaultOperations` only verify that Java classes send/read the right fields; they do not prove Vault can actually encode/decode.

An integration test suite should cover:

1. **Correct configuration:** role `payments` binds `ccn-fpe`, transformation lists `allowed_roles=payments`, matching template/alphabet.
2. **FPE round-trip:** encode a properly formatted sample string, decode with the same role/transformation, assert exact equality with input.
3. **Invalid template input:** strings with bad characters or wrong digit counts are rejected per Vault contract.
4. **Encode-only:** a workload granted `transform/encode/payments` can encode but cannot call decode.
5. **Wrong role:** calling a role lacking the transformation or missing from `allowed_roles` is denied.
6. **Multiple transformations:** calling a multi-transformation role without specifying `transformation` triggers proper error handling.
7. **Tweak:** with `generated` or `supplied`, test decode with missing/wrong tweak versus reusing the right tweak.
8. **Vault errors:** simulate expired token, network timeout, or 5xx; app fails cleanly and never persists plaintext as encoded value.
9. **Response schema:** test null `VaultResponse` or missing `data.encoded_value`/`data.decoded_value`, ensuring the service rejects them.
10. **Config changes:** test in staging against previously encoded data before upgrades/migrations to verify historical decryption.

An advanced exercise: design two microservices `ingestion` and `authorized-reader` with separate Kubernetes Auth identities. `ingestion` only calls encode; `authorized-reader` only decodes after enforcing end-user authorization at the business layer. Write tests proving persisted records contain only `encoded_value`, logs contain no plaintext, and changing `allowed_roles` visibly affects server enforcement.

## 11. Deployment Checklist

- [ ] Confirm Vault supports/is licensed for Transform and verify exact mount path.
- [ ] Choose FPE, masking, or tokenization based on recovery and format requirements.
- [ ] Configure template/alphabet, transformation, role, and `allowed_roles` in Vault using an admin identity.
- [ ] Read back role/transformation configs; avoid granting admin permissions to applications.
- [ ] Separate `encode` and `decode` ACLs, using workload-based Vault authentication.
- [ ] Send properly formatted `value`, specifying `transformation` when required.
- [ ] For FPE, manage tweaks/metadata and evaluate checksums, length, and business validity.
- [ ] Validate `encoded_value`/`decoded_value` responses and handle Vault failures fail-closed.
- [ ] Monitor decode calls, scrub sensitive data from logs, and test round-trips and permissions.
- [ ] Establish a migration/backup strategy before modifying or deleting active transformations.

**Key Takeaway:** `transform/encode/<role>` and `transform/decode/<role>` are the application interface to a server-managed transformation. **Role + transformation + template/alphabet + policy** together govern what is allowed and how data is transformed. With Spring Vault, applications should know only their assigned role and request contract, keeping decode permissions strictly where genuinely required.

### References

- HashiCorp Vault — Transform secrets engine: https://developer.hashicorp.com/vault/docs/secrets/transform
- HashiCorp Vault — Transform HTTP API: https://developer.hashicorp.com/vault/api-docs/secret/transform
