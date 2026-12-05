# Combining Language, Version, and Document Scope Filters

Vector search typically finds passages whose content is close to a question, yet semantic similarity does not tell you whether a passage is in the right language, the right version, or within the scope the requester is allowed to view. A Vietnamese query may match English documents; a question about a current procedure may pull an expired edition; or a user may receive passages belonging to another tenant or project if metadata is not filtered properly.

In Spring AI, `SearchRequest` lets you pass metadata filter conditions alongside the vector query. For accurate results, the application must attach consistent metadata at indexing time and construct server-side filters based on access policies at query time. Language, version, and document scope should be treated as independent filter dimensions, then combined with tenant, permission groups, and publication status when required by the system.

## 1. Why Filter Before Ranking Results?

Vector similarity measures closeness between the question embedding and chunk embeddings. It does not inherently know whether a chunk was retracted, written for another product, or restricted to an internal group. If a query finds `topK` first and filters out unsuitable results afterward, many top slots may already be occupied by out-of-scope documents. The final result then both has less evidence and risks passing unauthorized content into downstream steps.

Filtering metadata directly inside the query lets the vector store constrain the candidate pool before or during search, depending on the implementation. This is the preferred way to reduce out-of-scope results and protect data. The application can still re-verify permissions before assembling context or opening sources, especially when permissions change rapidly or the provider lacks full filter support.

The three core dimensions of this lesson:

| Filter Dimension | Question to Answer | Common Metadata |
|---|---|---|
| Language | Which language does the user need content in? | `language`, `locale` |
| Version | Which document or index version is currently effective? | `document_version`, `index_version`, `is_current`, `status` |
| Document scope | Which organization, project, product, or area does the document belong to? | `tenant_id`, `project_id`, `product_id`, `document_scope` |

In multi-tenant systems or systems with restricted documents, add access-control fields such as `access_group` or `classification`. Those conditions are typically mandatory and must be combined with the three dimensions above.

## 2. Designing Consistent Metadata at Indexing Time

Filters work reliably only when metadata follows clear conventions. Each chunk should inherit classification and permission attributes from its parent document. If a document has multiple versions or multiple languages, each indexed representation must carry the corresponding values.

Example metadata on a chunk:

```java
Map<String, Object> metadata = Map.of(
    "tenant_id", "tenant-42",
    "document_id", "refund-policy",
    "language", "vi",
    "document_version", "2026-03",
    "index_version", "rag-index-v3",
    "status", "published",
    "document_scope", "support",
    "project_id", "customer-portal",
    "access_group", "support-team"
);
```

This is an example metadata schema, not a list of mandatory fields for every application. Store only attributes that are genuinely meaningful in your domain. Field names, data types, and value formatting must be consistent between ingestion and retrieval.

Key design rules:

- Use standard language codes like `vi`, `en`, `ja` or well-defined locales like `pt-BR`; do not mix `Vietnamese`, `vn`, and `vi-VN` in the same field without normalization.
- Store document versions as IDs or well-ordered values; do not rely on arbitrary string comparison to determine the latest edition.
- Distinguish `document_version` from `index_version`. Document version reflects source content; index version reflects embedding model, metadata schema, or chunking strategy.
- Use scope fields with stable values such as tenant, project, product, or visibility. Avoid cramming multiple meanings into an unstructured free-text string that is hard to filter.
- Access-permission metadata must be consistently copied or linked to every chunk derived from the document.
- If metadata lacks a value, define explicitly whether to omit the field, use a dedicated status, or mark `unknown`; never assume missing metadata means a public document.

## 3. Filtering by Language

A knowledge base may hold multiple translations of the same document. When a user asks in Vietnamese, the system usually prioritizes `language = vi` chunks; when asking in English, it prioritizes `en`. Filtering by language prevents mixing terminology, units, field names, or phrasing across translations.

### Language Normalization

Language should come from source metadata or a controlled detection step during document ingestion. Do not infer language solely from filenames unless naming conventions are strictly guaranteed. If using BCP 47 codes, standardize locale storage and fallback rules. For instance, `pt-BR` might fall back to `pt`, but only if the product permits general Portuguese content.

Query language can come from user UI selection, profile settings, or a language detection step. With automatic detection, use confidence thresholds and rules for short queries, mixed-language queries, or queries heavy with technical codes.

### Fallback Policy

Do not automatically drop the language filter the instant zero results are found. Define a fallback order appropriate for the product:

1. Search in the user-selected or detected language.
2. If evidence is insufficient, try an allowed fallback language, such as the organization's default language.
3. Keep all mandatory filters for tenant, permissions, version, and scope unchanged across every attempt.
4. Note when results come from another language and communicate that clearly to the user if it affects comprehension.
5. If no suitable source exists, report missing data rather than silently expanding to all languages.

Fallbacks must never weaken authorization rules. For example, retrieving English documents instead of Vietnamese may be acceptable; retrieving another tenant's documents is never acceptable.

## 4. Filtering by Document Version and Index Version

Documents can be updated, superseded, or retracted. If every version resides in the vector store and queries lack a version filter, the model can receive both old and new rules. This is especially hazardous for policies, operational procedures, contract clauses, or security guidelines.

Distinguish between:

| Field | Meaning | Example |
|---|---|---|
| `document_version` | Content version managed by the source system | `2026-03`, revision ID |
| `status` | Business lifecycle status of the document | `draft`, `published`, `retired` |
| `valid_from`, `valid_to` | Effective timeframe if specified by the source | Start and end dates |
| `index_version` | Pipeline or vector schema version | `rag-index-v3` |
| `embedding_model` | Model that generated the vectors | Model name and version |

The latest `document_version` is not necessarily the active version. A newly created draft may carry a newer timestamp while remaining unapproved. Therefore, a `published` status or an authoritative `active_version` pointer managed at the source is usually more reliable than picking the largest version string.

For time-bounded documents, queries can filter `valid_from` and `valid_to` against the target lookup timestamp. If a user asks about rules in effect on a past date, use that date as a business parameter rather than always filtering by today's date. Date comparison syntax and date metadata types must be verified against the vector store.

`index_version` is a separate dimension. When changing the embedding model or chunking rules, never mix vectors generated from incompatible embedding spaces. Build a new index, validate it, and then switch the active version pointer. Query filters should restrict searches to the currently serving index version.

## 5. Filtering by Document Scope

Document scope captures the context in which content applies or may be searched. A multi-organization RAG application may partition by tenant; an internal system may partition by project, department, product, region, or visibility level.

Examples:

| Field | Example Value | Meaning |
|---|---|---|
| `tenant_id` | `tenant-42` | Owning organization |
| `project_id` | `customer-portal` | Project to which the document applies |
| `product_id` | `billing` | Related product |
| `document_scope` | `support` | Business usage scope |
| `classification` | `internal` | Information classification level |
| `access_group` | `support-team` | Group authorized to read |

A question about the Billing product in the Customer Portal project may need filters on both `project_id` and `product_id`. If the user belongs to the Support team, permission conditions must restrict results to documents that team may read. Field names and values must come from the application's canonical catalog; never extract arbitrary strings from the question to construct filters.

### Distinguishing Applicability Scope from Read Permission

`document_scope` describes which context a document applies to; `access_group` describes who is allowed to read it. These two concepts are not identical. A document might apply to all projects yet be readable only by the Security team; another document might be company-wide yet apply only to a single product.

Do not overload one generic `scope` field to represent project, permissions, and document type simultaneously. Separating fields makes queries easier to audit and prevents accidentally widening permissions when a business attribute changes.

## 6. Combining Multiple Conditions in SearchRequest

Spring AI allows passing a filter expression into `SearchRequest`. The example below uses illustrative scalar comparisons:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .similarityThreshold(0.70)
    .filterExpression(
        "tenant_id == 'tenant-42' && " +
        "language == 'vi' && " +
        "status == 'published' && " +
        "index_version == 'rag-index-v3' && " +
        "project_id == 'customer-portal'"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

This illustrates filter syntax under Spring AI's abstraction. Operators, string representation, dates, arrays, and nested metadata can differ across vector stores and integration versions. Check your implementation's documentation and test conditions on real data before release. `similarityThreshold` also needs calibration for the embedding model and provider score scale.

In real applications, do not hardcode tenant or permission groups as in the example. Pull tenant, identity, and permissions from the authenticated security context; determine language from query policy; and read the active index version from configuration or an authoritative registry. A service can be responsible for constructing the filter:

```java
public SearchRequest buildRequest(
        String question,
        AuthenticatedPrincipal principal,
        RetrievalPolicy policy) {

    String trustedFilter = filterFactory.forPrincipalAndPolicy(
        principal,
        policy
    );

    return SearchRequest.builder()
        .query(question)
        .topK(policy.topK())
        .filterExpression(trustedFilter)
        .build();
}
```

`AuthenticatedPrincipal`, `RetrievalPolicy`, and `filterFactory` are application-defined components. `filterFactory` must validate permissions, normalize values, and emit an expression matching the vector store's dialect. Never accept a raw filter expression from the client and never concatenate raw user input into the expression; doing so risks syntax errors or unintended condition expansion.

If a user belongs to multiple permission groups, the expression may need an OR condition across permitted groups, combined via AND with tenant and status. How lists, `IN` operators, or OR branches are expressed must be verified per provider. For providers lacking array filtering or complex expressions, you can normalize permission relationships into suitable metadata records, use separate collections, or add an ID-based permission check before building context. Every option must preserve the invariant of never returning unauthorized content.

## 7. Building Query Policy from Identity and Context

A complete filter is typically assembled from multiple trusted sources:

| Filter Component | Value Source | Can Client Decide Directly? |
|---|---|---|
| `tenant_id` | Authenticated token or security context | No |
| `access_group` | Server-verified permissions | No |
| `language` | User selection or rule-checked detection | Selectable within supported list |
| `index_version` | Deployment registry/configuration | No |
| `status` | Retrieval policy, typically `published` only | No |
| `project_id`, `product_id` | Verified business context | Only within user-permitted scope |
| `valid_at` | Requested business timestamp | Past dates allowed if policy permits |

Do not let clients submit an arbitrary metadata object and use it directly as a filter. A client could tamper with `tenant_id`, `access_group`, or `status` to probe other documents. The server must validate every parameter against identity, roles, and business context.

For questions asking about current data, policy usually filters `status = published` and the active index version. For historical questions, the service may allow selecting a specific `document_version` or `valid_at`, but only after verifying the user is authorized to view that version.

## 8. Order of Filtering, Fallback, and Permission Checks

A retrieval flow can follow this sequence:

1. Authenticate the user and obtain tenant, permission groups, and business scope on the server.
2. Determine query language and the active document/index version.
3. Build mandatory filters for tenant, permissions, status, and document scope.
4. Add language and timestamp/version conditions per policy.
5. Call `VectorStore.similaritySearch` with the filtered `SearchRequest`.
6. Re-check permissions and source version if the system requires defense-in-depth controls.
7. Deduplicate, rank, and build context within token limits.
8. Retain source metadata so the answer can cite and link to the exact document.

If searching in the preferred language yields insufficient results, run a fallback query. Every attempt must preserve mandatory constraints for tenant, ACL, scope, status, and index version. Never fall back by stripping all filters and picking the nearest matches.

Post-retrieval permission checking is a defense-in-depth layer. It does not replace filtering in the vector store: if you fetch `topK` globally and then discard unauthorized items, valid results may be squeezed out because top slots were taken. On large corpora, that approach also wastes queries and can leak metadata via logs or timing.

## 9. Evaluating Filter Effectiveness

Overly broad filters can return documents in the wrong language or scope. Overly narrow filters can exclude needed evidence. Thus, evaluate both permission correctness and retrieval quality.

| Check | Evaluation Method | Expected Outcome |
|---|---|---|
| Language | Run the same question with `vi` and `en` | Returns only the requested language or approved fallback |
| Version | Store draft, published, and retired editions | Normal queries return only the active edition |
| Scope | Create documents for multiple projects/products | Results belong strictly to the requested business scope |
| Tenant | Run the same question under two different tenant identities | Zero chunks from the other tenant appear |
| ACL | Test users inside and outside the access group | Unauthorized users receive no sensitive content or metadata |
| Fallback | Zero results in the preferred language | Fallback preserves tenant, ACL, version, and scope |
| Missing metadata | Create a chunk missing a required field | Chunk is excluded or routed for review, never treated as public by default |
| Citations | Open citations from results | Links point to the right version and user is authorized to view |

Track metrics such as post-filter empty-result rate, fallback rate, result distribution by language, chunks dropped due to status or scope, filter latency, and Evidence Recall@k on a labeled question set. Logs should use controlled IDs and statuses, avoiding sensitive document text.

## 10. Common Issues and Resolutions

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No documents found even though they exist in store | Unnormalized metadata values or wrong filter data type | Inspect schema, types, and actual stored chunk values |
| Results mix Vietnamese and English | Missing language filter or inconsistent locale codes | Normalize language codes and define explicit fallback |
| Stale editions retrieved | Missing status/version filter or old editions not retired | Use authoritative publication status and active version |
| Results from another project appear | Missing project/product scope or broken metadata inheritance | Add scope filters and verify metadata inheritance |
| Users receive unauthorized documents | ACL filter taken from client or not applied at retrieval | Build permission conditions from server security context |
| Fallback returns cross-tenant results | Fallback branch dropped mandatory conditions | Share mandatory policy across all retry attempts |
| Filter works in one environment but fails on another provider | Incompatible dialect or metadata type | Test filters per vector store implementation |
| Too few results after adding multiple filters | Overly tight filter or missing metadata | Analyze each condition; relax only optional conditions per policy |

When investigating empty queries, test each condition on a controlled test dataset. Never fix empty results by automatically dropping security or tenant filters. If metadata was wrong at ingestion, fix the data source and re-index through the proper pipeline; never mask classification bugs with a wide-open query.

## 11. Adoption Workflow in a Spring AI Application

When designing retrieval, define the metadata schema before ingesting documents. Identify supported languages, version publishing lifecycle, business scopes, and the permission model. Attach that metadata to every chunk, then build a `RetrievalPolicy` to translate identity and validated options into a filter expression. Use `SearchRequest` to pass the filter alongside `query`, `topK`, and the calibrated threshold.

In a test environment, create documents with identical content across different languages, versions, projects, and tenants. Run queries using multiple principals and verify zero out-of-scope results appear. Add test cases for missing metadata, language fallbacks, historical questions, and retracted documents. Finally, evaluate Evidence Recall@k and citation correctness to verify filters do not drop valid evidence.

When language, version, and document scope filters are combined properly, Spring AI vector retrieval returns passages that are both semantically close to the question and aligned with context and access permissions. That provides the foundation for RAG to deliver answers with the right version, the right audience, and verifiable citations.
