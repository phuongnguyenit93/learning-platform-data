# Structured, Semi-Structured, and Unstructured Data

An e-commerce system may store **orders** in database tables, receive **delivery events** as JSON, and accept **photos of damaged products** from customers. All three are data, yet how they are represented, quality-checked, searched, and analyzed differs greatly. That is why we need to distinguish **structured data**, **semi-structured data**, and **unstructured data**.

This lesson belongs to the **Data Models** chapter in **DATABASE_FUNDAMENTALS**. Understanding these three data categories helps learners design tables, pick data types and constraints, evaluate relational or non-relational models, write queries, build indexes, and decide how to connect, store, and operate data stores.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the criteria for classifying data based on **schema clarity, stability, and enforceability**.
2. Identify characteristics, advantages, limitations, and real-world examples of each group.
3. Distinguish **data**, **file format**, **data model**, and **DBMS type**; avoid equating JSON with NoSQL or SQL with all structured data.
4. Describe how to validate, query, index, and handle schema changes for each category.
5. Propose how to store and combine relational tables, JSON documents, and image/audio files within a concrete system.

## 2. Classification Basis: How Explicitly Does a Schema Describe the Data?

A **schema** is a description of fields, value types, relationships, and validity rules of data. A schema can be enforced by a DBMS, defined in API specifications, described via JSON Schema/XSD, or established by convention in application code.

For instance, defining "every order has a unique order ID, customer ID, creation timestamp, and non-negative total amount" is a schema. With a schema, the system knows what data is valid, how records link together, and how to query them.

The three categories are distinguished by **organizational form and schema explicitness**:

- **Structured:** records conform to a relatively well-defined and stable schema; fields, data types, and rules can usually be checked directly.
- **Semi-structured:** has organizational markers such as keys, tags, attributes, trees, or nested arrays, yet shape may vary across records or rules may only be declared externally.
- **Unstructured:** the primary content is not pre-represented as consistent business fields ready for direct querying; decoding, signal processing, or information extraction is needed to surface concepts like "customer is complaining" or "image region showing broken item."

This is a **spectrum of traits**, not three rigid boxes. A JSON message strictly constrained by JSON Schema can come very close to structured data; a SQL table with image or JSON columns can hold multiple data forms at once.

### Quick Comparison

| Criterion | Structured | Semi-Structured | Unstructured |
|---|---|---|---|
| **Organization** | Tables/columns or records with defined fields and types | Key–value pairs, tags, trees, nested arrays; records can differ in shape | Free-form text, images, audio, video, and rich media content |
| **Schema** | Usually declared upfront, checkable at storage layer | Has local structure; flexible schema, either declared or inferred | No uniform business-field schema covering the entire content |
| **Typical queries** | Filtering, table joins, column aggregations | Path lookup, attribute filtering, unpacking/flattening | Full-text search, OCR, speech/image recognition, semantic retrieval |
| **Examples** | Order tables, normalized payment data | JSON from APIs, event XML, logs with flexible fields | Complaint photos, call recordings, videos, free-text documents |
| **Strengths** | Easy to validate constraints and analyze consistently | Mirrors diverse data, easy to add attributes | Preserves context-rich content and natural expression |
| **Challenges** | Schema changes may require data migrations | Version drift, missing fields, inconsistent types | Hard to search and extract exact facts before processing |

> **Core point:** "structured" describes how data is defined, **not** "stored in SQL"; "unstructured" does **not** mean a file is just random bytes or impossible to analyze.

## 3. Structured Data

### 3.1. Characteristics and Examples

Structured data typically consists of many records adhering to the same set of fields. Each field has a clear meaning and value type, for example:

| order_id | customer_id | created_at | total_amount | status |
|---:|---:|---|---:|---|
| 1042 | 27 | 2026-12-01 09:30:00+07 | 450000.00 | PAID |
| 1043 | 31 | 2026-12-01 10:02:00+07 | 120000.00 | PENDING |
| 1044 | 27 | 2026-12-02 14:15:00+07 | 89000.00 | PAID |

Columns `order_id`, `customer_id`, `created_at`, `total_amount`, and `status` express a schema shared across all rows. Relational databases commonly store this form and support **primary keys**, **foreign keys**, **NOT NULL**, **CHECK**, **UNIQUE**, indexes, and transactions.

Example partial table definition in **PostgreSQL**:

~~~sql
CREATE TABLE orders (
    order_id     BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL CHECK (total_amount >= 0),
    status       VARCHAR(20) NOT NULL
                 CHECK (status IN ('PENDING', 'PAID', 'CANCELLED'))
);

INSERT INTO orders
    (order_id, customer_id, created_at, total_amount, status)
VALUES
    (1042, 27, '2026-12-01 09:30:00+07', 450000, 'PAID'),
    (1043, 31, '2026-12-01 10:02:00+07', 120000, 'PENDING'),
    (1044, 27, '2026-12-02 14:15:00+07', 89000, 'PAID');
~~~

A SQL query can filter, group, and sum based on defined columns:

~~~sql
SELECT customer_id, COUNT(*) AS paid_orders,
       SUM(total_amount) AS paid_amount
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
ORDER BY paid_amount DESC;
~~~

In the example, customer `27` has **2** paid orders totaling **539,000** currency units. In a real system, you must also define and store the **currency** if multiple currencies are supported; never sum different currencies blindly.

### 3.2. Why Does Structured Data Suit a DBMS Well?

- **Early validation:** the DBMS can reject negative totals or out-of-list statuses before saving data.
- **Clear relationships:** keys link orders with customers, products, and payments while maintaining referential integrity.
- **Efficient queries:** B-tree indexes on suitable columns speed up lookups, filtering, and sorting; query optimizers have statistics for plan selection.
- **Reliable reporting:** when column definitions and entry rules are uniform, aggregates are easy to compare across periods.

In return, adding fields, changing types, or splitting tables may require **schema migrations**, transforming existing data, and updating applications. Data can also still be **semantically wrong** despite passing type checks: a non-negative `total_amount` does not prove discounts were calculated accurately.

### 3.3. Are CSV and Parquet Structured Data?

**CSV** is a row-and-column text format. CSV usually **represents structured data** when column count, headers, types, and meanings are well agreed upon; CSV itself does not enforce data types or constraints and usually needs an external schema to import accurately.

**Parquet** is a columnar storage format carrying an embedded schema and data types, including nested types. Data organized by a schema in Parquet is generally considered structured, even if some fields are complex or carry embedded payloads. A file extension is only a clue, not the sole classification criterion.

## 4. Semi-Structured Data

### 4.1. Self-Describing Structure and Flexible Fields

Semi-structured data typically marks elements using **keys, tags, attributes, or paths**, allowing machines to parse basic organization without requiring every record to look identical.

Example of two JSON messages from a shipping carrier:

~~~json
{
  "event_id": "evt_8001",
  "event_type": "delivery.updated",
  "order_id": 1042,
  "occurred_at": "2026-12-01T11:30:00+07:00",
  "delivery": {
    "status": "IN_TRANSIT",
    "carrier": "Express A"
  }
}
~~~

~~~json
{
  "event_id": "evt_8002",
  "event_type": "delivery.updated",
  "order_id": 1042,
  "occurred_at": "2026-12-02T08:10:00+07:00",
  "delivery": {
    "status": "DELAYED",
    "carrier": "Express A",
    "delay_reason": "weather"
  },
  "tags": ["priority", "contact_customer"]
}
~~~

Both messages share fields like `event_id`, `order_id`, and `delivery.status`, yet the second message adds `delay_reason` and a `tags` array. This is an advantage when upstream sources continually add attributes. However, the receiving system must know **which fields are mandatory**, what value types may appear, what missing fields mean, and how to handle new versions.

In JSON, timestamps are strings formatted per ISO 8601 conventions; core JSON has **no** dedicated date/time type. Applications or DBMSs must parse strings into timestamp types for exact comparisons. Similarly, `"1042"` is a string while `1042` is a number; do not assume they are interchangeable.

### 4.2. Common Formats

| Format / Source | Structural Elements | Notes |
|---|---|---|
| **JSON** | Objects, keys, arrays, nested values | Ubiquitous in REST APIs and events; can be constrained with JSON Schema. |
| **XML** | Tags, attributes, element trees | Can use XSD for strict schemas; can also remain flexible. |
| **NDJSON / JSON Lines** | Each line is an independent JSON object | Convenient for storing and streaming events; requires record-by-record handling. |
| **Structured logs** | Severity, timestamp, request ID, varying body fields | Easy to filter by common keys if standardized; free-text message bodies may be unstructured. |
| **HTML** | Tag and attribute tree | Has markup structure, though content and layout vary; extracting business data usually needs custom rules. |

JSON/XML are **not required** to be semi-structured. With a tightly defined and strictly validated schema, they can represent strongly structured records as well. What matters is the **actual data contract**, not just `.json` or `.xml` extensions.

### 4.3. Storing JSON in a Relational Database

Modern relational DBMSs can also store and query semi-structured data. Continuing with the `orders` table from Section 3, we can store variable delivery info in a `JSONB` column (PostgreSQL syntax):

~~~sql
ALTER TABLE orders
ADD COLUMN shipping_details JSONB
NOT NULL DEFAULT '{}'::jsonb
CHECK (jsonb_typeof(shipping_details) = 'object');

UPDATE orders
SET shipping_details = '{
  "city": "Ha Noi",
  "method": "express",
  "note": "Giao sau 18 gio"
}'::jsonb
WHERE order_id = 1042;

SELECT order_id,
       shipping_details ->> 'city' AS city
FROM orders
WHERE shipping_details ->> 'method' = 'express';
~~~

The `->>` operator extracts a JSON value as text. Filtering on `shipping_details ->> 'method'` may need an **expression index** to remain efficient on large datasets. Another approach is using JSON containment queries with a GIN index:

~~~sql
CREATE INDEX idx_orders_shipping_gin
ON orders USING GIN (shipping_details);

SELECT order_id
FROM orders
WHERE shipping_details @> '{"method":"express"}'::jsonb;
~~~

The GIN index can accelerate the `@>` operator in the example; the optimizer still decides whether to use the index based on estimated cost. Putting certain fields in JSONB does **not** eliminate the need for constraints and validation: `method` could be missing or hold unexpected values unless checked further via the application, JSON Schema, or appropriate constraints.

**A useful hybrid pattern:** keep core fields that are frequently filtered, joined, and require high integrity in typed columns; use JSONB for variable attributes of small cardinality with a clear purpose. When a JSON attribute becomes central to reporting or entity relationships, consider normalizing it into its own column or table.

### 4.4. Common Issues

- **Missing fields vs. null fields:** an absent key differs in representation from a key set to `null`; processing logic must define what each case means.
- **Inconsistent types:** the same `order_id` key should not flip between string and number if used for linking.
- **Deep nesting:** querying and flattening into tables for analytics gets complex; large arrays can multiply row counts when unnested.
- **Version changes:** specify required fields, optional fields, `schema_version` where appropriate, and backward-compatibility policies for consumers.

## 5. Unstructured Data

### 5.1. No Uniform Business-Field Schema

Imagine a customer submits a photo of a package, an audio complaint recording, and a short description:

> The box is dented, and two items inside are broken. I want a replacement this week.

The paragraph has grammar, the image file has pixel formats, and the audio file has signal patterns; **all of them have internal structure**. What they lack is a fixed set of business columns like `product_id`, `damage_type`, `urgency`, and `requested_action` so a DBMS can filter and aggregate accurately right out of the box.

Common examples:

- **Free text:** customer emails, long-form feedback, articles, PDF body text.
- **Images:** photos, scans, diagnostic scans, or product pictures.
- **Audio:** customer-support calls, meeting recordings.
- **Video:** camera clips, tutorial videos, inspection footage.

File formats such as PDF or video can contain metadata and some structured parts; classification should follow **the content being extracted**. A machine-readable invoice PDF with tables is closer to structured data than a scanned PDF containing an image of text.

### 5.2. Storage and Search

When handling unstructured data, systems typically separate:

1. **Raw content:** image/audio/video or text files, stored in object storage, filesystems, document stores, or large binary columns depending on needs.
2. **Structured metadata:** document ID, order ID, uploader, MIME type, timestamp, size, URI, checksum, and permissions; stored in tables or indexes for management.
3. **Extracted information and search indexes:** OCR text, transcripts, keywords, image labels, semantic embedding vectors, or verified results.

Example metadata table pointing to images in object storage:

~~~sql
CREATE TABLE order_attachments (
    attachment_id BIGINT PRIMARY KEY,
    order_id      BIGINT NOT NULL REFERENCES orders(order_id),
    object_key    TEXT NOT NULL,
    mime_type     TEXT NOT NULL,
    uploaded_at   TIMESTAMPTZ NOT NULL,
    sha256_hex    CHAR(64)
);
~~~

Here **the metadata table is structured data**, while **the raw image payload is unstructured**. A SQL DBMS can easily manage metadata or even store binary blobs directly; storage location alone does not determine the nature of the data.

### 5.3. Turning Content into Queryable Data

| Source | Typical Processing | Queryable Output |
|---|---|---|
| Invoice / document photo | OCR and field verification | Invoice number, date, total amount, recognized text |
| Call recording | Speech recognition, segmentation, review | Transcript, timestamps, topics |
| Complaint email | Classification, entity extraction, text analysis | Incident type, order ID, priority, customer request |
| Damaged-goods photo | Recognition or human-reviewed labeling | Damage tags, relevant image regions |
| Inspection video | Frame/event extraction, recognition | Timestamps and event descriptions |

**Extraction is never guaranteed 100% accurate.** OCR can misread digits, speech-to-text can garble proper names, and vision models can miss defects. For tasks with financial or legal impact, preserve the raw source, confidence scores, traceability, and human verification mechanisms.

Full-text search fits when exact words or phrases are needed; vector search can assist with semantic similarity, though result quality, index updates, and data protection policies must be evaluated. Not all unstructured data needs AI: simple rules or manual tagging may be more suitable.

## 6. Distinguishing Data, Format, and DBMS

A common mistake is classifying data purely by the technology storing it. In reality:

| Observation | Accurate Conclusion |
|---|---|
| Data sits in PostgreSQL or MySQL | Could be structured columns, semi-structured JSON, or BLOBs holding images. |
| Data is stored in MongoDB | Documents can be flexible or strictly schema-validated; not every collection is "unstructured." |
| A file ends in `.json` | Has objects and arrays; inspect schema and governance to judge degree of structure. |
| A file is `.csv` | Usually tabular data, though types and rules may only live outside the file. |
| A file is `.parquet` | Contains an embedded schema and types; still inspect inner fields and their semantics. |
| An image file sits in cloud object storage | The image payload is typically unstructured; its metadata can be highly structured. |

The **relational model** describes organizing entities, tables, keys, and relationships; the **document model** organizes data as documents; **data structure type** is a separate dimension. Nor should *NoSQL* be equated with having no schema: many NoSQL systems have explicit document validation rules and data types.

## 7. Schema-on-Write and Schema-on-Read

These two strategies clarify where and when data is checked:

| Strategy | Approach | Benefits | Risks to Manage |
|---|---|---|---|
| **Schema-on-write** | Validate/transform data against a schema before or while writing to the target store. | Consistent data quality, easier querying and reporting. | Schema changes can force updates to pipelines, apps, and existing records. |
| **Schema-on-read** | Keep ingested data flexible, applying a schema when reading, interpreting, or analyzing. | Fast ingestion of heterogeneous sources; retains raw data for reprocessing. | Queries may fail or return wrong results if fields are missing, mistyped, or reformatted. |

These are **processing strategies**, not a rule saying "structured always writes, semi-structured always reads." A JSON API can be strictly validated at write time; structured CSV files can also be landed into a raw zone and have schemas applied on read.

### 7.1. Example of Event Schema Evolution

Initially, a shipping provider emits:

~~~json
{ "order_id": 1042, "status": "IN_TRANSIT" }
~~~

Later, a delay reason is added:

~~~json
{
  "order_id": 1042,
  "status": "DELAYED",
  "delay_reason": "weather"
}
~~~

The receiver must decide: is `delay_reason` optional? Are older messages still accepted? When status is `DELAYED`, is the reason field required? Should a schema version be added to avoid misinterpretation?

A resilient pipeline typically stores **raw data**, validates **input contracts**, normalizes into the target model, and **quarantines invalid records** for investigation. Never silently turn invalid strings into `0` or `NULL` and pretend the data is clean.

## 8. Designing a System Combining All Three Data Types

Suppose customer support needs to answer: **"Which orders are delayed, have photos of damaged items, and need priority handling?"** A system might combine:

- **Relational tables:** `orders` and `order_attachments`, holding order IDs, customers, statuses, timestamps, keys, and constraints.
- **JSON events:** delivery status updates sent by carriers, carrying varying details per event.
- **Photos / audio / feedback:** raw content files tagged with `order_id`, labeled when needed, and verifiable by staff.

~~~mermaid
flowchart TD
    A["Ordering app<br/>Structured data stream"] --> D["Transactional tables / Relational DB"]
    B["Shipping webhook<br/>Semi-structured JSON"] --> E["Schema validation<br/>Clean & normalize"]
    E --> F["Normalized events<br/>Tables / analytics store"]
    C["Photos, emails, audio<br/>Unstructured"] --> G["Store raw files<br/>Object storage"]
    G --> H["OCR / transcript / labels<br/>Verifiable outputs"]
    D --> I["Link via order_id"]
    F --> I
    H --> I
    I --> J["Reports, search<br/>Prioritize complaint handling"]
~~~

### 8.1. Design Decisions

**Linking keys.** Maintain a stable identifier (e.g., `order_id`) across metadata and events to join matching objects accurately. If external systems use their own IDs, maintain mapping tables and handle duplicate messages.

**Raw vs. normalized data.** Retain raw records for auditing or reprocessing. Normalized records serve filtering, `JOIN`s, and reporting; both need clear lineage links.

**Reliability.** Validate types, keys, units, time zones, and allowed values; detect missing records, replayed events, and mismatched versions; set guardrails for OCR or model extraction.

**Queries and indexes.** Relational columns typically use B-tree indexes for matching filters. JSON may need expression or path indexes. Text may use full-text indexes; images/audio typically rely on metadata indexes and dedicated retrieval systems. Every index carries storage and update costs.

**Security and lifecycle.** Enforce user/group access controls, appropriate encryption, minimize personal data in logs, define retention periods, backup/recovery plans, and deletion workflows for valid requests. Extracting data from images or audio can surface new sensitive information, so metadata and extracted outputs must be protected too.

### 8.2. Choosing Storage Based on Needs

| Primary Need | Often Suitable Choice | What to Evaluate |
|---|---|---|
| Order transactions, balances, strong keys and constraints | Relational DBMS | ACID, integrity, isolation levels, keys, and indexes. |
| API events with extensible attributes | Document store or JSON columns in an RDBMS | Schema validation, query paths, indexing, and versioning. |
| Storing millions of images/audio/video files | Object storage + metadata table | Capacity, bandwidth, permissions, lifecycle, retrieval, and verification. |
| Large-scale statistics across multiple sources | Data warehouse/lakehouse with analytical model | Type normalization, ETL/ELT, columnar layout, quality, and scan cost. |
| Finding passages or documents with similar topics | Full-text search / semantic retrieval system | Index updates, relevance, data permissions, error rates, and evaluation. |

A specific choice always depends on **access patterns**, volume, acceptable latency, transaction needs, governance level, and operational capability. Small systems should usually start simple before adding multiple storage technologies.

## 9. Easily Confused Scenarios and How to Recognize Them

**Scenario A — A SQL table with a BLOB `image` column.** The table and metadata are structured, yet image contents do not automatically become columns like "color" or "item condition"; the payload remains unstructured data for analytical purposes.

**Scenario B — JSON logs where every message has a fixed field set.** Logs can be structured enough to validate and analyze like table rows. A `.json` extension does not force everything into a single bucket.

**Scenario C — A PDF file exported from an invoicing system.** If invoice fields are machine-readable and well defined, they can be extracted as structured data. If it is a scanned image, OCR and verification are needed before reliable analysis.

**Scenario D — A SQL table containing an `attributes JSONB` column.** Each row has both a fixed structured part (keys, timestamps) and flexible attributes. Clearly state **which part** of the object belongs to which category.

**Scenario E — Tabular data where rows swap column positions.** Table-like formatting does not guarantee well-structured data; schemas, conventions, and consistency checks are required.

## 10. Self-Check

**Question 1.** A system has a `payments(payment_id, order_id, amount, paid_at)` table, JSON payment events, and receipt photos. Classify each component and explain why.

*Hint:* the table has explicit fields and types; JSON may contain optional fields; receipt image payloads require extraction to obtain amount, date, or transaction ID. Inspect the JSON's actual schema before making an absolute classification.

**Question 2.** An API changes `order_id` from a number to a string and adds `schema_version`. What should the consumer do?

*Hint:* review the API contract, define type-conversion rules, test compatibility, and handle messages from both old and new versions; avoid blind automatic casting without validation.

**Question 3.** Why does storing an image inside a relational table not mean the entire image content is structured data?

*Hint:* distinguish metadata fields from pixel contents and unextracted business concepts.

**Question 4.** A frequent requirement finds all orders with status `PAID` and sums total amounts per customer. Which model should be prioritized, and why?

*Hint:* fields are well defined, consistently validated, and easily indexed/aggregated with SQL. Do not dump everything into free-form JSON just for flexibility.

**Question 5.** A system needs to filter damaged-item photos by order ID and find cases of "dented box." What should be stored and indexed?

*Hint:* keep raw files, metadata with order ID, queryable tags or extracted results; store verification provenance and error tracking.

## 11. Key Takeaways

1. **Structured:** clear schema, checkable fields and types, suited to transactions and reports requiring consistency.
2. **Semi-structured:** has keys, tags, and nested data while schemas can be flexible; requires version and field-quality management.
3. **Unstructured:** content such as free text, images, audio, or video not yet split into stable business fields; requires metadata and proper extraction/search steps.
4. **SQL/NoSQL, JSON/CSV/Parquet, database/object storage** are technologies or formats; do not equate them with the three data categories.
5. Real systems often **combine all three**: preserve raw data, normalize queryable parts, link via stable identifiers, enforce constraints, and protect data throughout its lifecycle.
