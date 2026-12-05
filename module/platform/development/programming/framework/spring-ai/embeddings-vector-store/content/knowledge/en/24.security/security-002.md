# Controlling Sensitive Data Before Sending to Embedding Services

In a Spring AI architecture, document content and search queries are typically passed to an `EmbeddingModel` to generate vectors. If the model runs through an external service, input data can leave the application's infrastructure boundary. Therefore, sensitive data must be classified and processed before calling the model, while also controlling metadata, logs, the vector store, and all data copies.

Embeddings are not an anonymization mechanism. Vectors generated from text can still carry information about individuals, trade secrets, or internal data. Removing a name from a paragraph is not enough if email addresses, customer IDs, street addresses, access tokens, or metadata remain intact. A secure workflow must protect document content, query content, and accompanying data throughout the entire retrieval lifecycle.

## 1. Why Process Data Before Generating Embeddings?

A typical RAG pipeline has two flows that feed text into an embedding model:

- **Ingestion:** reading source documents, normalizing, chunking, generating embeddings, and storing them in a vector store.
- **Query:** receiving a question, generating a query embedding, finding relevant documents, and passing context to the answer-generation step.

If you only protect ingestion and skip queries, users can still send personal emails, account numbers, medical record IDs, or secrets in their questions. Conversely, sanitizing only queries while storing raw documents in the vector store does not resolve the risk either.

Common data categories:

| Data category | Examples | Risk when sent to an embedding service |
|---|---|---|
| Personally identifiable information (PII) | Full name, email, phone number, address | Identity disclosure or record linkage |
| Sensitive identifiers | Government ID numbers, patient IDs, account numbers | Exposure of information usable for impersonation or unauthorized access |
| Authentication secrets | API keys, access tokens, passwords, private keys | Service or account takeover |
| Financial data | Transactions, balances, payment details | Exposure of financial activity and status |
| HR data | Salaries, performance reviews, recruiting records | Privacy and employment-relations impact |
| Health data | Diagnoses, prescriptions, medical visit records | Exposure of highly sensitive health information |
| Trade secrets | Internal pricing, contracts, product roadmaps | Loss of competitive advantage or breach of confidentiality obligations |
| System data | Internal hosts, topology, incident logs | Exposure of attack surface and internal configuration |

The scope requiring protection is determined by the organization's data classification policy, contractual obligations, and applicable regulations. Do not treat all data fields as having the same sensitivity level.

## 2. Data Flow Model and Security Boundaries

Processing must occur before data is sent to the embedding provider. When using an external embedding service, the model invocation point is a data-transfer boundary that must be controlled.

~~~mermaid
flowchart TD
    A[Source document / query] --> B[Ingest within trusted zone]
    B --> C[Classify and detect sensitive data]
    C --> D{Per policy}
    D -->|Allow| E[Redact / pseudonymize / tokenize]
    D -->|Needs review| F[Quarantine and review]
    D -->|Prohibit sending| G[Block and write audit]
    E --> H[Re-check content and metadata]
    H --> I[Chunking / query preparation]
    I --> J[EmbeddingModel]
    J --> K[VectorStore]
    K --> L[Access-controlled retrieval]
~~~

Core principles:

1. Process data inside the trusted zone before calling the model.
2. Send only the minimum content needed for search objectives.
3. Apply the same policy across ingestion, queries, retries, and re-indexing.
4. Inspect metadata and filenames because they can also contain sensitive information.
5. Never write original text or secrets into logs, traces, exceptions, or metrics.
6. If the detector or data-control service is unavailable, do not automatically bypass protection and keep sending data.

## 3. Classifying Data Before Processing

Before choosing how to transform content, determine the data class and permitted actions.

Example of a simple policy:

| Classification | Examples | Action before embedding |
|---|---|---|
| Public | Approved public documentation | Allowed per policy |
| Internal | Internal guides without restricted data | Send only to approved endpoints |
| Confidential | Contracts, internal pricing, customer information | Redact/pseudonymize or use a model inside the trusted zone |
| Restricted | Secrets, sensitive identifiers, restricted health data | Block, remove, or process only through a separately approved workflow |

Classification can be based on:

- Labels and access permissions of the source document.
- The originating system or data repository type.
- Data owner and intended purpose.
- Detectors for PII, credentials, secrets, and business data patterns.
- Metadata such as tenant, classification, and retention class.

Do not rely solely on filenames or a single regex. Documents can contain sensitive data in tables, OCR images, code blocks, logs, email headers, or metadata. For complex sources, use detectors suited to each format.

## 4. Detecting Sensitive Data

### 4.1. Combining Multiple Techniques

An effective detector typically combines:

- **Patterns/rules:** recognizing emails, phone numbers, structured card numbers, token prefixes, and private key headers.
- **Dictionaries:** dictionaries of field names, identifiers, internal terminology, or known sensitive values.
- **DLP scanners:** data loss prevention engines aligned with organizational policy.
- **NER/classifiers:** recognizing person names, organizations, locations, and entity types in context.
- **Secret scanners:** detecting API keys, credentials, private keys, connection strings, and tokens in source code/logs.
- **Source classification:** using security labels and source permissions to decide the handling level.

Regex works well for certain structured patterns, but easily misses malformed data, multilingual data, or values appearing in unusual contexts. NER can identify entities, yet also produces false positives and false negatives. No single detector guarantees finding all sensitive data.

### 4.2. Normalizing Before Scanning

Before running detectors, consider:

- Normalizing Unicode while preserving necessary content.
- Normalizing line endings and whitespace.
- Decoding input formats according to strict rules.
- Handling HTML entities and OCR output.
- Inspecting content inside tables, headers, footers, and code blocks.
- Preserving source offsets for reconciliation without logging sensitive values.

Do not normalize in ways that alter the meaning of identifiers or prevent detectors from matching. Store the original in a protected source store and pass only the sanitized version through the embedding pipeline.

### 4.3. Secret Detection Needs Separate Rules

Secrets generally require stricter handling than PII:

- Never send passwords, access tokens, API keys, or private keys to an embedding provider.
- Do not replace a secret with a similar-looking string or preserve most of its value.
- If a secret appears in code/logs, replace the entire value with a typed placeholder, such as `[API_KEY]`.
- If a secret may have already been sent, treat it as a credential incident: revoke/rotate it and investigate the scope of exposure.

Redacting a document does not replace revoking an exposed credential.

## 5. Choosing a Handling Method: Redaction, Pseudonymization, or Tokenization

These three techniques serve different goals:

| Technique | Approach | When appropriate | Key considerations |
|---|---|---|---|
| Redaction | Replace or remove sensitive values | Original value never needs recovery | May lose some semantic context |
| Pseudonymization | Replace identifiers with stable pseudonyms | Need to correlate occurrences without sending real identities | Pseudonyms remain linkable data |
| Tokenization | Replace values with tokens and store mapping in a separate vault | Need to recover values in an authorized workflow | Vault and mapping access must be strictly protected |

### 5.1. Redaction

Redaction replaces sensitive content with descriptive labels:

~~~text
Before:
Customer Nguyen Van A, email a@example.com, requested account lock.

After:
Customer [PERSON], email [EMAIL], requested account lock.
~~~

Typed placeholders preserve partial context so the embedding model understands the topic. Avoid replacing an entire paragraph with `[REDACTED]` if the remaining information is needed for search.

For secrets:

~~~text
Before:
Authorization: Bearer eyJhbGciOi...

After:
Authorization: Bearer [ACCESS_TOKEN]
~~~

Do not keep token prefixes or suffixes unless there is an assessed and approved business reason.

### 5.2. Pseudonymization

Pseudonymization replaces an identifier with a pseudonym that can remain consistent within a chosen scope:

~~~text
Before:
Customer Nguyen Van A submitted a request on 12/05.

After:
Customer PERSON_7F3 submitted a request on 12/05.
~~~

If stable pseudonyms are needed, use HMAC with a secret key managed in KMS/HSM rather than an unkeyed hash. Plain hashes of email addresses or phone numbers are vulnerable to dictionary attacks because the value space is predictable.

Conceptual example:

~~~java
String pseudonym = hmacSha256(tenantScopedKey, normalizedIdentifier);
~~~

Deterministic HMAC still allows linking records that share the same identifier within the key's scope. Therefore:

- Scope keys by tenant or processing purpose when cross-correlation must be reduced.
- Never send the key or mapping to the embedding provider.
- Restrict which users and services can generate or look up pseudonyms.
- Version keys to support rotation and reprocessing.
- Never treat pseudonyms as absolutely anonymous data.

### 5.3. Tokenization

Tokenization replaces values with random tokens or reference IDs, keeping the mapping in a separate vault:

~~~text
Before:
Contract number HD-2026-000184 belongs to customer Nguyen Van A.

After:
Contract number [CONTRACT_REF_8C2A] belongs to customer [PERSON_REF_1F90].
~~~

Only an authorized service may look up tokens in the vault to restore the original values. The embedding pipeline receives only the tokens and has no access to the vault.

Tokenization is suitable when the system must recover values in another business workflow, but it adds an extra component to operate and secure. Audit every mapping lookup, restrict purpose, and enforce retention limits.

## 6. Preserving Semantics After Sanitization

Overly broad redaction can strip documents of information needed for search. For example, removing every date, number, and product code can make technical guides indistinguishable.

Distinguish between:

- Direct identifying values that must be removed.
- Business values that may remain if non-sensitive and permitted.
- Values that can be generalized, such as exact dates to month/quarter or street addresses to region.
- Secrets that must be removed completely.
- Identifiers that can be pseudonymized/tokenized if correlation is needed.

Example:

~~~text
Before:
Employee 0909123456 accessed the system at 09:31 on 18/10/2026 from IP 10.20.4.18.

After (depending on search purpose):
User [PHONE] accessed the system in the morning of 10/2026 from the internal network.
~~~

If business queries need to search by IP or timestamp for incident investigation, classified and permitted technical data can be kept in an access-restricted index. There is no universal rule that every number or address must be deleted.

### 6.1. Avoiding Damage to Important Entities

When redacting:

- Keep public product names, error codes, and technical terms if they are not secrets.
- Preserve relationships across sentences when replacing entities with placeholders.
- Avoid using the same generic placeholder for different types of data.
- Consider keeping generalized formats such as `[DATE]`, `[AMOUNT_RANGE]`, `[REGION]`.
- Test retrieval on sanitized documents to catch quality degradation.

## 7. Placement of the Protection Step in the Ingestion Pipeline

Recommended processing order:

1. Ingest the file or record inside the trusted zone.
2. Check source, access permissions, and classification.
3. Parse content, run OCR, or extract structure.
4. Normalize text and metadata.
5. Detect PII, secrets, and restricted data.
6. Apply policy: allow, redact, pseudonymize, tokenize, quarantine, or block.
7. Re-scan processed content and metadata.
8. Safely chunk the text.
9. Call `EmbeddingModel`.
10. Store vectors, sanitized content, and allowlisted metadata in `VectorStore`.

Detect and sanitize before chunking so detectors can recognize patterns spanning chunk boundaries. When streaming very large sources, detectors need overlap or state so patterns split across segments are not missed.

### 7.1. DocumentTransformer Example in Spring AI

You can package the sanitization step as a `DocumentTransformer` placed before embedding generation:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.DocumentTransformer;
import org.springframework.stereotype.Component;

@Component
public class SensitiveDataDocumentTransformer implements DocumentTransformer {

    private static final Set<String> ALLOWED_METADATA_KEYS = Set.of(
            "sourceId", "documentType", "tenantId",
            "classification", "version", "language"
    );

    private final SensitiveDataSanitizer sanitizer;

    public SensitiveDataDocumentTransformer(SensitiveDataSanitizer sanitizer) {
        this.sanitizer = sanitizer;
    }

    @Override
    public List<Document> apply(List<Document> documents) {
        return documents.stream()
                .map(document -> {
                    SanitizationResult result =
                            sanitizer.sanitize(document.getText());

                    if (result.blocked()) {
                        throw new IllegalStateException(
                                "Document blocked by sensitive-data policy");
                    }

                    Map<String, Object> safeMetadata =
                            document.getMetadata().entrySet().stream()
                                    .filter(entry -> ALLOWED_METADATA_KEYS
                                            .contains(entry.getKey()))
                                    .collect(Collectors.toMap(
                                            Map.Entry::getKey,
                                            Map.Entry::getValue
                                    ));

                    return Document.builder()
                            .id(document.getId())
                            .text(result.safeText())
                            .metadata(safeMetadata)
                            .build();
                })
                .toList();
    }
}
~~~

`SensitiveDataSanitizer` and `SanitizationResult` are application-defined abstractions; they must return safe text and an explicit policy status. In a real implementation, never throw exceptions containing raw text or sensitive values. You can route blocked documents into a separate quarantine instead of halting the entire batch, provided checkpoints and error states are recorded safely.

The example above uses a metadata allowlist to avoid accidentally sending unreviewed fields such as `ownerEmail`, `rawPath`, `authorization`, or `originalFilename`. Allowlisted fields must also have their values inspected; filtering by key name alone is insufficient if a value contains PII.

### 7.2. Minimal Sanitizer Example

The example below illustrates replacing a few common patterns. This is not a complete DLP engine and is insufficient for protecting production data:

~~~java
import java.util.regex.Pattern;

public class BasicSensitiveDataSanitizer {

    private static final Pattern EMAIL = Pattern.compile(
            "(?i)\\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}\\b");

    private static final Pattern BEARER_TOKEN = Pattern.compile(
            "(?i)\\bBearer\\s+[A-Z0-9._~+/=-]{12,}");

    public String sanitize(String text) {
        if (text == null || text.isBlank()) {
            return text;
        }

        String safe = BEARER_TOKEN.matcher(text)
                .replaceAll("Bearer [ACCESS_TOKEN]");

        safe = EMAIL.matcher(safe)
                .replaceAll("[EMAIL]");

        return safe;
    }
}
~~~

In production, add detectors by data type and language, integrate a secret scanner, tune false positives/false negatives, handle regional phone numbers and identifiers, scan metadata, and test encoding/obfuscation variants. Never use this regex snippet as proof that text has been anonymized.

## 8. Protecting Metadata, IDs, and Source Names

Text content is not the only place where sensitive data resides. The following fields must also be inspected:

- `Document.id`.
- Metadata fields `source`, `owner`, `author`, `email`, `department`.
- File paths containing usernames or customer names.
- Bucket names, database names, tenant keys, or ticket IDs.
- Headers, labels, filenames, and OCR metadata.
- Error messages or stack traces stored alongside documents.

Metadata design:

| Metadata | Recommendation |
|---|---|
| `sourceId` | Use a non-identifying internal ID whenever possible |
| `tenantId` | Keep for access filtering if needed, populated only from a trusted source |
| `classification` | Keep a standardized classification label |
| `documentType` | Keep document type if it contains no sensitive data |
| `ownerEmail` | Remove or replace with a controlled principal ID |
| `originalFilename` | Store only if inspected; may contain personal names or case numbers |
| `rawContent` | Never copy original content into metadata |
| `secret` / `authorization` | Never store in vector store metadata |

Document IDs should be stable to support retries and re-indexing, but should not directly encode email addresses or account numbers. Use UUIDs or randomly generated internal IDs.

## 9. Handling Sensitive Data in Queries

Queries must also be inspected before calling the embedding model. For example, a user enters:

~~~text
Find records for Nguyen Van A, email a@example.com, customer ID CUS-9182.
~~~

If the system only needs to look up the customer record handling procedure, it can transform this into:

~~~text
Find records for [PERSON], email [EMAIL], customer ID [CUSTOMER_REF].
~~~

If the customer ID is a required lookup condition, use an internal token or a controlled metadata query in the database rather than sending the raw identifier to the embedding provider.

Safe query flow:

1. Authenticate the user and determine tenant/permissions.
2. Classify the query content.
3. Detect PII, secrets, and restricted information.
4. Redact/pseudonymize or block per policy.
5. Generate the query embedding from the sanitized content.
6. Search using server-generated authorization filters.
7. Return only results the user is permitted to view.

Never write the raw query into application logs, tracing spans, or telemetry. If needed for troubleshooting, log only the request ID, policy version, detector type, and action—never sensitive values.

## 10. Controlling the Embedding Provider and Transport

Redaction is one layer of defense. Before selecting an embedding service, evaluate:

- Data processing terms and the provider's role.
- The provider's retention, deletion, and backup policies.
- Whether data is used to train or improve models.
- Data processing regions and data residency requirements.
- Access permissions of provider personnel and contractors.
- TLS encryption in transit and encryption at rest.
- Private networking or dedicated endpoints where available.
- API key management, rotation, and least-privilege controls.
- Request/response logging and the ability to disable or minimize log content.
- Incident response procedures and data deletion requests.

Do not send Restricted data simply because an endpoint uses TLS or the provider promises encryption. Encryption protects transport and storage, but does not make data anonymous to a service capable of decrypting and processing it.

For data that must not leave the environment, consider a self-hosted embedding model or an approved private deployment. Even when running internally, you still need access controls, log hygiene, vector store security, backup protection, and operator governance.

## 11. Embeddings Are Not Anonymous Data

Vector embeddings are usually not directly human-readable like plain text, but you should not assume they contain no sensitive information. Depending on the model, data, and context, embeddings can retain signals about input entities or content. Research and attack techniques can exploit embeddings to infer or partially reconstruct information.

Therefore:

- Apply classification and retention policies to vectors as derived data.
- Never expose the vector store publicly or allow unrestricted queries.
- Enforce authorization and tenant filters on every retrieval path.
- Encrypt the database, backups, and connections.
- Restrict vector exports and direct table read access.
- Never put vectors or sensitive content in logs or traces.
- When deleting source data, account for related vectors, caches, replicas, and backups.

Pre-embedding redaction reduces the sensitive data encoded into vectors, but does not by itself replace the controls above.

## 12. Handling Blocked or Uncertain Documents

A detector may return low-confidence results or fail to recognize a format. You should not default to letting everything pass through.

You can design three policy outcomes:

| Outcome | Action |
|---|---|
| `ALLOW` | Content is permitted for sending per classification and provider policy |
| `SANITIZE` | Content has been redacted/pseudonymized/tokenized and passed re-verification |
| `BLOCK` / `QUARANTINE` | Do not call embedding; hold for manual handling or a separate workflow |

Examples of cases requiring quarantine:

- The detector cannot parse the file or OCR output is corrupted.
- A private key or credential with an unrecognized structure is detected.
- The document has a higher classification than the target endpoint permits.
- Metadata contains sensitive values that cannot be safely sanitized.
- The DLP service times out or is unavailable.
- The policy version is unknown or incompatible.

A fail-closed workflow must record the status and reason without including sensitive data. Retries may occur after the detector recovers, but checks must never be automatically skipped.

## 13. Re-Indexing When Sensitive Data Has Been Embedded

If you discover that raw documents were sent to an embedding provider or stored as vectors, fixing only the source file is not enough. You must trace all copies and the data lifecycle:

1. Identify document IDs, chunk IDs, tenant, model, and ingestion timestamp.
2. Pause the pipeline or block queries against the affected data scope if needed.
3. Assess whether credentials need revocation/rotation.
4. Delete the associated vectors and content from the vector store by verified IDs or filters.
5. Handle caches, replicas, exports, backups, and downstream copies per retention policy.
6. Check deletion/retention capabilities at the embedding provider under your contract.
7. Sanitize the source inside the trusted zone.
8. Regenerate chunks and embeddings from the sanitized content.
9. Verify queries no longer return old data.
10. Save an audit record and close the incident per procedure.

If the backend uses eventual consistency or backup retention, deletion may not take effect immediately across all replicas. Determine propagation windows and appropriate deletion evidence.

## 14. Secure Logging, Tracing, and Auditing

Observability must not become a secondary data-leakage channel.

Do log:

- Request/correlation ID.
- Internal document ID or sanitized reference ID.
- Policy version.
- Detection counts by data type, without recording values.
- Action taken: `ALLOW`, `SANITIZE`, `BLOCK`, or `QUARANTINE`.
- Processing duration and detector status.
- Model/provider identifier per policy.

Do not log:

- Raw document text or raw queries.
- API keys, tokens, passwords, or private keys.
- Mappings between tokens and original values.
- Full metadata that has not passed the allowlist.
- Exceptions containing payloads or request bodies.

If audit evidence must be retained, use a separately controlled audit store with access controls, retention policies, and integrity protection. Never turn general application logs into a repository for sensitive originals.

## 15. Testing Policies Before Deployment

### 15.1. Unit Tests for Detectors and Sanitizers

Build a synthetic dataset covering:

- Emails, phone numbers, and identifiers in multiple formats.
- Secrets with common prefixes and secrets inside code blocks.
- Values with diacritics, Unicode, whitespace, or unusual delimiters.
- Multilingual content.
- PII inside tables, headers, footers, and metadata.
- Patterns sitting across chunk boundaries.
- Valid content prone to false positives.

Test both false negatives (leaking sensitive data) and false positives (erroneously removing needed content).

### 15.2. Pipeline Integration Tests

Key test cases:

1. Documents containing secrets are blocked or sanitized before calling `EmbeddingModel`.
2. Queries containing PII are processed before generating query embeddings.
3. Metadata outside the allowlist is not sent to the vector store.
4. Detector errors or timeouts cause the pipeline to fail closed.
5. Retries do not re-send raw content.
6. Quarantine does not leak content into logs.
7. Re-indexing deletes old chunks/vectors for the exact document.
8. Tenant A cannot retrieve data belonging to Tenant B.

You can use a fake embedding model to capture the inputs passed by the pipeline and verify those inputs no longer contain sensitive values. Never use real secrets or real personal records as test fixtures.

### 15.3. Checking Retrieval Quality

Redaction can alter semantics. After applying policies, measure:

- Recall@K and Precision@K on a sanitized query set.
- Empty-result rate.
- Ability to search by pseudonym/token when required by business workflows.
- Ability to distinguish documents when multiple entities are replaced by `[PERSON]`.
- Answer quality and source attribution.

If quality drops, consider using more specific typed placeholders, keeping permitted generalized information, or using stable tokens within a safe scope. Never restore sensitive data into prompts just to improve recall.

## 16. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Sanitizing only documents, ignoring queries | PII in questions still gets sent externally | Apply policy to both ingestion and queries |
| Assuming embeddings are anonymous | Underestimates information inference risks | Protect vectors as sensitive derived data |
| Relying on regex alone | Misses differently formatted or contextual data | Combine DLP, secret scanners, NER, and rules |
| Redacting after chunking | Patterns crossing chunk boundaries may be missed | Sanitize before chunking or use streaming detectors with overlap |
| Filtering only content while keeping raw metadata | PII still enters the vector store | Use a metadata allowlist and inspect values |
| Plain hashing emails for pseudonymization | Vulnerable to dictionary attacks | Use managed HMAC keys with appropriate scope |
| Sending token mappings to the provider | Enables identity recovery | Keep the vault in the trusted zone with separate access controls |
| Writing raw text to traces | Creates additional copies of sensitive data | Log status/policy IDs, not payloads |
| Letting data pass when the detector fails | Unchecked data still gets embedded | Fail closed or quarantine |
| Deleting sources while keeping old vectors | Retrieval can still return sensitive content | Delete/re-index vectors, caches, and related copies |
| Testing detectors only on simple samples | Misses bypasses and false positives | Test multilingual text, obfuscation, chunk boundaries, and metadata |

## 17. Recommended Implementation Workflow

1. **Inventory data:** identify sources, owners, classifications, and embedding purposes.
2. **Select provider:** approve retention, region, training-use, network, and access policies.
3. **Define policy:** specify what data types are allowed, sanitized, quarantined, or blocked.
4. **Integrate detectors:** combine patterns, DLP, secret scanning, and NER per source.
5. **Sanitize content:** apply redaction, pseudonymization, or tokenization before chunking.
6. **Filter metadata:** allowlist keys and inspect values, IDs, and filenames.
7. **Protect queries:** apply the same policy before query embedding.
8. **Re-verify:** scan outputs and block if unpermitted data remains.
9. **Control VectorStore:** enforce permissions, tenant isolation, encryption, retention, and deletion.
10. **Protect observability:** strip payloads from logs/traces and create secure audit records.
11. **Test:** verify false negatives/positives, fail-closed behavior, re-indexing, retrieval quality, and tenant isolation.
12. **Monitor:** track block/sanitize rates, detector errors, and policy changes without logging raw values.

## 18. Production Checklist

- [ ] Data is classified and sources permitted for embedding are identified.
- [ ] Clear policies exist for `ALLOW`, `SANITIZE`, `BLOCK`, and `QUARANTINE`.
- [ ] PII and secrets are detected before calling `EmbeddingModel`.
- [ ] Secrets are completely removed; potentially exposed credentials are revoked/rotated.
- [ ] Both ingestion and queries pass through the control step.
- [ ] Redaction runs before chunking, or detectors handle chunk boundaries.
- [ ] Pseudonymization uses appropriate HMAC/key management or a token vault, not plain hashes for predictable identifiers.
- [ ] Token mappings never leave the trusted zone and access is audited.
- [ ] Metadata uses an allowlist and values are also inspected.
- [ ] The provider has been evaluated on retention, training use, region, networking, and deletion.
- [ ] Vectors are protected as derived data with appropriate permissions and retention.
- [ ] On detector errors, the pipeline fails closed or quarantines.
- [ ] Logs/traces contain no raw text, queries, secrets, or token mappings.
- [ ] A deletion/re-indexing procedure exists for cases where sensitive data was ingested.
- [ ] Unit/integration tests cover false positives, false negatives, chunk boundaries, and fail-closed behavior.
- [ ] Retrieval quality is re-measured after redaction.

## 19. Key Takeaways

- Sensitive data must be controlled before content is sent to embedding services.
- Protect ingested documents, queries, metadata, IDs, and source names alike.
- Embeddings are not an anonymization mechanism; vectors still require authorization, encryption, and retention policies.
- Redaction removes values; pseudonymization substitutes linkable pseudonyms; tokenization keeps mappings in a separate vault.
- Never send authentication secrets to embedding providers; if credentials were exposed, evaluate revocation/rotation.
- Detectors should combine rules, DLP, secret scanning, and NER; regex alone is not enough.
- Sanitizing before chunking reduces the risk of patterns being split across chunk boundaries.
- Metadata allowlists, fail-closed handling, safe logging, and re-indexing procedures are all parts of the same control.
- After sanitization, re-evaluate retrieval quality to balance data protection and search effectiveness.

Controlling data prior to embedding is a security boundary for the entire RAG system. When data is properly classified, sensitive data is detected and handled before calling the model, and metadata, the vector store, and logs are protected, a Spring AI application can reduce information disclosure risks while preserving sufficient context for semantic search.
