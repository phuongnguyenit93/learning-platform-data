# Distinguishing Embedded Content from Storage-Only Metadata

When ingesting documents into a vector store in Spring AI, each Document typically carries two groups of data with different purposes: the text content serving as input to the embedding model and the metadata describing the document for storage, filtering, authorization, or traceability. Understanding this boundary helps the system generate meaningful vectors, search within the right scope, and manage data cleanly.

Embedded content determines what a vector represents. Metadata provides structural and contextual information for the application to manage records. Metadata does not automatically become part of the embedded text simply by residing in the same Document. If an attribute needs to influence the vector's meaning, the application must intentionally include that information in the embedded content.

In the SPRING_AI_EMBEDDINGS_VECTOR_STORE module, this distinction is especially important when processing documents, chunking, attributing sources, filtering by tenant or document type, integrating PGvector, and evaluating retrieval quality.

## 1. Two Data Groups in a Document

A document used for vector search typically contains:

- **Content (text):** sentences, paragraphs, or chunks carrying information users may want to find. This is usually the input for EmbeddingModel to generate vectors.
- **Metadata:** attributes describing or managing content, such as document ID, source, page number, document type, language, tenant, update timestamp, or processing status.

Example of an excerpt from a policy document:

~~~text
Content:
Customers may request a refund within seven days of receiving the goods,
provided the product is in original condition and accompanied by a purchase receipt.

Metadata:
documentId = "policy-2026"
source = "refund-policy.pdf"
page = 3
section = "Refund Conditions"
language = "vi"
tenantId = "tenant-a"
documentType = "policy"
~~~

The content section describes the refund rule. Metadata identifies which document the excerpt came from, on which page, what document type it belongs to, and which tenant's data scope it sits in. A query such as "How many days do I have to get my money back?" needs to be compared against the content describing the refund window. Source and tenant attributes typically serve filtering, access control, or result display.

## 2. What Content Should Be Included in Embeddings?

Include information that carries semantic value for the questions the system must answer. The goal is for the vector to represent the meaning of the document excerpt clearly enough.

Elements that should usually be present in embedded content:

- Sentences or explanatory paragraphs containing the core information.
- Headings or section titles needed to understand the paragraph when separated from the source document.
- Subjects, targets, conditions, and scope of applicability if they do not appear explicitly in the paragraph itself.
- Definitions or expansions of abbreviations when omitting them makes the passage unclear.
- Brief context that disambiguates a term with multiple meanings.

For example, a chunk containing only the sentence "The deadline is seven days from receipt" may lack context in isolation. You can prepend the heading to the embedded text:

~~~text
Refund Policy - Request Deadline:
Customers may request a refund within seven days of receiving the goods.
~~~

The heading helps the model recognize that this sentence is about refunds. If the heading is stored only in metadata, the vector generated from the sentence may not clearly capture that topic.

Do not stuff every administrative attribute into embedded text. Random record IDs, internal file paths, ingestion timestamps, or technical status flags generally do not help the model understand content meaning. Those values belong in metadata.

### 2.1. When Should an Attribute Be Put in Both Places?

An attribute can serve both as filterable metadata and as useful semantic context for search. For example, a product name, service name, chapter title, or policy name may need to appear in embedded content so users can search by that name.

Suppose a document has the metadata:

~~~json
{
  "productName": "Water Purifier A",
  "category": "Home Appliances",
  "sku": "WF-2048"
}
~~~

If users frequently ask "Can Water Purifier A have its filter replaced?", the product name should appear in the embedded content of the passage describing filter replacement. The `productName` metadata remains useful for filtering by product or displaying structured details. The SKU can be kept in metadata for exact matching, and can also be included in content if users often search by SKU code and the application wants vector search to assist with that case. For exact identifiers, also consider adding keyword search or metadata filters.

The practical rule is: if an attribute needs to influence the meaning represented by the vector, include it in embedded content in a controlled way; if the attribute serves filtering, identification, sorting, authorization, or traceability, store it in metadata. Both can be used when both purposes are needed.

## 3. Metadata Is Not Automatically Embedded

In Spring AI, Document separates text content and metadata into distinct fields. When EmbeddingModel receives a string, the model processes only that string. In the standard VectorStore workflow, embeddings are generated from the Document's text content; metadata is stored alongside the document to support retrieval and other operations.

Example:

~~~java
Document document = Document.builder()
    .id("policy-2026-page-3-chunk-1")
    .text("""
        Refund Policy - Request Deadline:
        Customers may request a refund within seven days of receiving the goods.
        """)
    .metadata(Map.of(
        "source", "refund-policy.pdf",
        "page", 3,
        "language", "vi",
        "tenantId", "tenant-a",
        "documentType", "policy"
    ))
    .build();

vectorStore.add(List.of(document));
~~~

In this example, the text formed by combining the heading and main sentence is the content passed to embedding. The values `source`, `page`, `language`, `tenantId`, and `documentType` are accompanying metadata. VectorStore persists the document using the backend's mechanism and uses the configured EmbeddingModel to generate the vector.

If called directly:

~~~java
float[] vector = embeddingModel.embed(
    "Customers may request a refund within seven days."
);
~~~

then the model receives only the exact string passed in. It has no awareness of the `source`, `page`, or `tenantId` metadata of another Document. For any information to influence the vector, it must be included in the input string or text structure intentionally constructed by the application.

Note: this example uses the Document builder to illustrate the API in modern Spring AI versions. Check the Document instantiation methods and signatures matching the version managed by your project's BOM.

## 4. What Is Metadata Used For?

Metadata provides substantial value even when excluded from embeddings. It enables the application to manage document lifecycles and restrict candidate sets before or during retrieval.

### 4.1. Source Traceability

Metadata such as `source`, `documentId`, `page`, `section`, or `chunkIndex` helps identify where a result originated. When a RAG system answers a user, the application can use these fields to display the document name, page number, or a link back to the source.

Do not store only chunk text and discard provenance. Without identifiers and document positions, verifying answers, correcting content, or deleting stale data becomes difficult.

### 4.2. Filtering by Data Scope

Metadata enables searching within a relevant subset, for example:

- Search only Vietnamese documents.
- Search only policy documents.
- Search only documents belonging to a specific tenant.
- Search only records that are currently active or permitted for use.
- Restrict by source type or document version.

Conceptual search query example:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("What are the conditions for a refund?")
    .topK(5)
    .filterExpression("tenantId == 'tenant-a' && documentType == 'policy'")
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Exact filter expressions and supported operators depend on the Spring AI version and the vector store backend. Check the filter expression syntax supported by PGvector or the vector store in use. If the backend does not support a condition, the application should choose an appropriate strategy rather than assuming every metadata field is filterable.

### 4.3. Authorization and Tenant Isolation

Metadata can store `tenantId`, classification, or access-scope attributes. However, storing those fields alone is not enough to protect data. The application must construct filter conditions from the authenticated identity and server-determined permissions.

Never accept `tenantId` or `accessScope` from query input and use it directly as the basis for authorization. Users must not be able to select another tenant by altering a value in the request. Filter conditions must be built server-side and enforced across every retrieval path, including vector queries, hybrid search, and document-by-ID lookup endpoints.

Metadata is also stored in the vector store and may appear in returned results. Do not store passwords, tokens, API keys, or operational secrets in metadata. If metadata contains sensitive information, enforce appropriate access controls and retention policies.

## 5. Designing Consistent Metadata

Metadata should use clear field names, stable data types, and consistent semantics across documents. A reference schema:

| Field | Suggested Data Type | Purpose |
|---|---|---|
| documentId | String | Identify the source document |
| chunkIndex | Number | Chunk position within the document |
| source | String | Source name or identifier |
| page | Number | Page number if the source is paginated |
| section | String | Section name or heading |
| language | String | Content language |
| documentType | String | Document category/type |
| tenantId | String | Tenant scope |
| version | String or Number | Source data version |
| updatedAt | Timestamp or standardized string | Last update time |

Not every document needs every field. Add only metadata with a clear purpose. Avoid creating near-duplicate keys like `tenant`, `tenant_id`, and `tenantId` for the same concept; inconsistency complicates filter expressions, reporting, and update logic.

Choose appropriate data types. If you need to filter or compare page numbers, store `page` as a number rather than a string. If you need timestamp comparisons, use a consistent time format supported by the backend. Do not convert every value to a string purely for convenience during ingestion.

### 5.1. Distinguishing Source Data, Chunk Content, and Metadata

A source document can be split into multiple chunks. Each chunk has its own text to embed, while referencing the same `documentId` and `source`.

Example:

| Chunk | Embedded Content | Metadata |
|---|---|---|
| 0 | Heading "Refund Policy" and paragraph specifying the deadline | documentId=policy-2026, chunkIndex=0, page=3 |
| 1 | Heading "Refund Policy" and paragraph specifying product conditions | documentId=policy-2026, chunkIndex=1, page=3 |
| 2 | Heading "Refund Policy" and paragraph explaining how to submit a request | documentId=policy-2026, chunkIndex=2, page=4 |

Each vector represents the content of a single chunk. Metadata allows grouping chunks back to the source document, locating positions, and handling versioning. If a long document is embedded as a single vector, results may fail to focus on the exact detail a question asks for.

## 6. Constructing Embedded Content from Structured Data

Do not concatenate every column of a record into one string and send it to the model. Identify which fields carry semantic information and construct structured, readable text.

Suppose product data looks like:

~~~json
{
  "id": "P-2048",
  "name": "Water Purifier A",
  "description": "Water filtration device for household use.",
  "features": ["periodic filter replacement", "filter lifespan alert"],
  "category": "Home Appliances",
  "warehouseId": "WH-02",
  "createdAt": "2026-10-12T09:30:00Z"
}
~~~

One way to construct the embedded content:

~~~java
String embeddingText = """
    Product Name: Water Purifier A.
    Category: Home Appliances.
    Description: Water filtration device for household use.
    Features: periodic filter replacement; filter lifespan alert.
    """;

Document productDocument = Document.builder()
    .id("product-P-2048")
    .text(embeddingText)
    .metadata(Map.of(
        "productId", "P-2048",
        "category", "Home Appliances",
        "warehouseId", "WH-02",
        "createdAt", "2026-10-12T09:30:00Z"
    ))
    .build();
~~~

Name, description, and features are placed in the text because they help answer questions about the product. Product ID, warehouse, and creation timestamp are stored as metadata for identification, filtering, or traceability. Category appears in both places because it aids semantic search and also serves as a filter condition.

Including field labels in the text helps the model distinguish values. For example, "Category: Home Appliances" is clearer than an unlabeled concatenated string like "Water Purifier A Home Appliances Water filtration device for household use". However, the text template should suit the model, language, and real query patterns; there is no single template that fits every data type.

## 7. Common Design Mistakes

### 7.1. Assuming Metadata Is Already Included in Vectors

An application stores `title` or `category` in metadata while embedding only the body text. Later, users search by title and retrieval underperforms expectations. Decide whether that attribute has semantic meaning or is strictly a filter condition. If users search by its meaning, include it in embedded content; if exact matching is needed, consider metadata filters or keyword search.

### 7.2. Putting Too Many Technical Fields into Text

Concatenating random IDs, storage paths, timestamps, hostnames, and internal flags into embeddings can add noise to the representation. Keep those fields in metadata unless users genuinely search for them as content.

### 7.3. Chunks Lacking Context

A passage like "It can be replaced after six months" is hard to interpret when detached from preceding text. Add the heading, subject name, or a short clarifying sentence to the chunk text so the vector carries sufficient context. Metadata can store section and position for traceability.

### 7.4. Inconsistent Metadata

One document uses `documentType`, another uses `type`; one place stores `page` as a number, another as a string. Filter conditions can silently miss records. Standardize the schema and validate data during ingestion.

### 7.5. Using Metadata as the Sole Authorization Mechanism

If clients supply tenant filters directly or the backend fails to enforce filters on every retrieval path, cross-tenant data leakage can occur. Construct filters from server-side authentication context and verify permissions before returning content.

### 7.6. Changing How Embeddings Are Generated While Keeping Old Vectors

If you change the content template, add semantic fields, or switch embedding models, new vectors may no longer be semantically compatible with old vectors. Version the embedding pipeline and plan vector regeneration for affected documents.

## 8. Validating Content and Metadata Before Storing

A good ingestion pipeline should validate each Document before sending it to VectorStore:

1. Content is non-empty and does not consist solely of formatting characters or technical data.
2. Content retains enough subject and context to stand on its own after chunking.
3. Fields that need to influence semantics are included in the embedded text.
4. Required metadata such as `documentId`, `source`, `tenantId`, and `version` are present with the correct types.
5. Metadata contains no secrets or unnecessary data.
6. Tenant and access-control values are derived from trusted sources.
7. Chunks have stable identifiers so they can be updated or deleted when source documents change.

You can record the template version and embedding model in metadata, such as `embeddingModel` and `embeddingSchemaVersion`. These fields identify which pipeline produced each vector, support ingestion reproducibility, and aid planning data regeneration when structures change.

## 9. Evaluating the Impact of Content and Metadata on Retrieval

Do not evaluate your design merely by checking whether vectors persist successfully. Build a representative set of questions and test results across different scenarios:

- Questions using synonyms or phrasing different from the documents.
- Questions mentioning titles, product names, or policy names.
- Questions requiring filtering by tenant, language, or document type.
- Questions asking for an exact identifier.
- Questions sharing similar keywords but belonging to a different document or scope.

Compare approaches: embedding only the body; embedding body plus title; embedding additional semantic fields; and combining vector search with metadata filters. Measure top-k recall of relevant documents, ranking, result precision, and latency.

Metadata filters and embeddings answer two different questions. Embeddings rank content close to the query's meaning. Filters restrict which records are permitted or eligible to participate in search. An accurate filter does not make poor embedded content better; a high-similarity vector does not replace authorization rules.

## 10. Principles to Apply in Spring AI

When designing Documents for EmbeddingModel and VectorStore, apply these principles:

1. Treat text as semantic content used to generate vectors and metadata as descriptive, management, or filtering data.
2. Include titles, entity names, and key context in text when users search by that information.
3. Keep IDs, source, page numbers, chunk index, tenant, and status in metadata when they serve traceability or management.
4. Place an attribute in both text and metadata when both semantic search and structured filtering are required.
5. Standardize field names, data types, and ingestion rules across documents.
6. Build metadata filters from server-verified identity and permissions.
7. Record model and template versions to support evaluation, updates, or re-embedding.
8. Measure retrieval quality with real queries before locking down content construction rules.

In Spring AI, Document packages text and metadata in a single object for VectorStore persistence and retrieval. Placing both data groups in their proper roles enables EmbeddingModel to represent the intended search meaning while metadata continues to support filtering, authorization, source attribution, and document lifecycle management.
