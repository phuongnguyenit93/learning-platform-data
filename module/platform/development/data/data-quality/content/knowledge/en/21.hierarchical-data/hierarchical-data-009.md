# Measuring Metrics When a Single Document Contains Multiple Evaluable Objects

An API emits six JSON documents. Each document may contain multiple orders; each order in turn contains multiple line items. If you count only "valid JSON documents", a defective line item can slip through unseen. If you explode every line and run `COUNT(*)` to count documents, documents with many lines get counted repeatedly. If a document is syntactically broken, it **produces no lines to measure**; dropping it from every denominator inflates reported quality while hiding lost data.

The lesson **"Measuring Metrics When a Single Document Contains Multiple Evaluable Objects"** belongs to the **Hierarchical Data** chapter of the **DATA_QUALITY** module, explaining how to define **evaluation grain, denominators, coverage, and aggregation policies** across **document → order → line** hierarchies. A trustworthy result must clarify: **what arrived, what was expected, which entities were observed, which entities were eligible for checks, how parent-layer defects cascade, and which exact ratio is being reported**.

The running example has **6 raw documents**, of which **5 parse cleanly**, **4 have validly typed orders arrays**, **9 observed orders**, and **12 observed line items**. There are **4/9 PASS orders** and **11/12 type/domain-valid lines**, yet only **1/6 documents pass all hard gates**. An independent source manifest expects **12 orders**, making extraction coverage **9/12**—distinct from the order PASS rate. Learners practice with **PostgreSQL `jsonb`** and **Java 17**, comparing micro/macro metrics, rule dependencies, eligibility gates, and worked exercises.

Within **DATA_QUALITY**, quality encompasses **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, not just format checks. Every metric must record **grain, source, version, as-of timestamp, numerator, denominator, evaluation eligibility, and unknown handling**.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Define grain across documents, nested objects, array elements, rule evaluations, findings, and publication scopes.
2. Distinguish **raw count, parsed count, navigable document count, observed child count, expected child count, and evaluable count**.
3. Avoid treating malformed/structurally broken documents as "0 valid objects" while omitting unobserved counts from reports.
4. Count accurately at each level using `jsonb_array_elements`, `LATERAL`, and `WITH ORDINALITY`; never duplicate documents via joins.
5. Compute **micro rates**, **macro rates**, **document-all-pass**, **conditional order pass**, and **expected-order pass coverage**.
6. Distinguish **line field validity**, **within-order unique lineNo**, **customer completeness**, **order total consistency**, and **document readiness**.
7. Apply `ALL/ANY/at least K`, handle empty arrays, and avoid **vacuous truth** where all elements of an empty set "pass".
8. Model rule dependencies and emit `PASS/FAIL/UNKNOWN/NOT_EVALUATED/NOT_APPLICABLE`.
9. Reconcile expected-vs-observed against an authoritative source manifest instead of inferring expected counts from received payload lengths.
10. Write PostgreSQL queries validating multi-level trees, emitting statuses/findings, and reconciling 6/9/12 counts cleanly.
11. Write Java 17 code parsing nested JSON, guarding types, using exact monetary arithmetic, and reporting per-grain KPIs.
12. Design dashboards segmented by source/tenant/schema version, choose appropriate weighting, and guard against Simpson's paradox.
13. Test defects including **empty arrays, nulls, wrong types, duplicate IDs, unavailable references, retries, and late corrections**.
14. Persist numerators/denominators, rule versions, evidence, lineage, and downstream impact assessments.
15. Solve exercises comparing disparate quality ratios over the same document set.

## 2. One Document Is Not One Single Object

Example:

~~~json
{
  "documentId": "D1",
  "orders": [
    {
      "orderId": "O101",
      "customerId": "C101",
      "lines": [
        {"lineNo": 1, "sku": "A", "qty": 2, "unitPrice": 100000},
        {"lineNo": 2, "sku": "B", "qty": 1, "unitPrice": 50000}
      ],
      "totalAmount": 250000
    },
    {
      "orderId": "O102",
      "customerId": "C102",
      "lines": [
        {"lineNo": 1, "sku": "C", "qty": 1, "unitPrice": 200000}
      ],
      "totalAmount": 200000
    }
  ]
}
~~~

This holds **1 document**, **2 orders**, **3 lines**, two `totalAmount` reconciliations, one document-level quality verdict, and multiple rule checks across levels. A single bad quantity at `$.orders[0].lines[1].qty` can hold **line → order → document** from publication; yet one root finding **must not be multiplied by three when counting root causes**.

~~~mermaid
flowchart TD
  A["Raw document: source_record_id"] --> B{"Parse/root OK?"}
  B -- "No" --> X["Document FAIL; children NOT_EVALUATED"]
  B -- "Yes" --> C{"orders is array?"}
  C -- "No" --> Y["Document FAIL; child grain UNOBSERVED"]
  C -- "Yes" --> D["Observed orders: (raw_id, order_index)"]
  D --> E{"lines is array?"}
  E -- "No/empty" --> F["Order FAIL; line rules skipped"]
  E -- "Has elements" --> G["Observed lines: (raw_id, order_index, line_index)"]
  G --> H["Line validity + within-order uniqueness"]
  H --> I["Order customer + arithmetic checks"]
  I --> J["Document ALL/ANY gate + metrics"]
  X --> K["Coverage/audit"]
  Y --> K
  J --> K
~~~

### 2.1. Exact Grain for Every Count

| Level | Observation/logical key | Metric | Common pitfall |
|---|---|---|---|
| Raw arrival | `source_record_id` | All received messages/files | Dropping malformed from denominator |
| Logical document | `(source,tenant,documentId,version)` | Source/tenant uniqueness | Conflating retries with corrections |
| Observed order | `(raw_id,order_index)` | Order pass, order coverage | Keying only on `orderId` when null/duplicated |
| Logical order | `(source,tenant,orderId,version)` | Business duplicates | Mixing IDs across tenants |
| Observed line | `(raw_id,order_index,line_index)` | Line type/domain validity | Using `lineNo` as path when duplicated |
| Logical line | `(orderKey,lineNo)` | Within-order uniqueness | Losing duplicate rows after `GROUP BY` |
| Rule evaluation | `(entity,ruleId,policyVersion,runId)` | Rule coverage/pass/fail | Treating absent rule results as PASS |
| Finding | `(evaluationId,path,reasonCode)` | Root causes/defects | Multiplying one defect across three levels |

**`order_index`/`line_index` are normally 0-based**, while `lineNo` is a business attribute. When two lines share `lineNo=1`, both still occupy distinct slots and must remain tracked for reconciliation.

## 3. Six Denominator Types That Are Easily Conflated

1. **Received:** all raw documents actually ingested.
2. **Parsed:** documents that parse as valid JSON.
3. **Navigable:** documents whose parent containers match traversal expectations, e.g., `orders` is an array.
4. **Observed:** child objects/elements actually read, including defective ones.
5. **Eligible/evaluable:** entities meeting all prerequisites **for a specific rule**.
6. **Expected:** entities required per an **independent manifest or source contract**.

Notation:

\[
D=\#\mathrm{rawDocs},\quad D_p=\#\mathrm{parsedDocs},
\quad D_a=\#\mathrm{documentsWithOrdersArray}.
\]

\[
O_{\mathrm{obs}}=\sum_{d\in D_a}\#\mathrm{orders}(d),\quad
O_{\mathrm{exp}}=\sum_{d\in D}\mathrm{expectedOrders}(d).
\]

\[
L_{\mathrm{obs}}=\sum_{o:\,\mathrm{linesIsArray}(o)}
\#\mathrm{lines}(o).
\]

**Never silently set \(\#lines=0\) when a parent fails to parse.** For observed-yield summaries, 0 elements were extracted from that document, yet the status must be **UNOBSERVED/NOT_EVALUATED**, never "parent has a valid empty array".

### 3.1. Empty, Missing, Null, and Malformed Differ

| Input | Child array observable? | Interpretation |
|---|---|---|
| `"orders":[]` | Yes, length=0 | Empty array; may FAIL minItems |
| `"orders":{}` | No | Wrong type; child checks NOT_EVALUATED |
| Missing `orders` | No | Missing required property |
| `"orders":null` | No | JSON null, not an array |
| Malformed JSON syntax | No | No tree to traverse |
| `orders:[null,{}]` | Yes, 2 slots | Two observed elements; one invalid shape |

Watch out in PostgreSQL: **JSON null** is `'null'::jsonb`, distinct from **SQL NULL**. Calling `->>` too early erases the missing-vs-null boundary.

## 4. Running Dataset: Six Raw Documents

Source `SALES/T1` submits six documents, each carrying `expected_orders` from an **independently verified envelope/manifest**, scoped to business date **2026-12-09**. Expected counts **must not be inferred** from `orders.length` of the payload under test.

| Raw ID | Parse? | `orders` array? | Expected orders | Observed orders | Observed lines | Key defects |
|---|---|---|---:|---:|---:|---|
| **D1** | Yes | Yes | 2 | **2** | **3** | None |
| **D2** | Yes | Yes | 3 | **3** | **5** | O202 null qty, O203 total mismatch |
| **D3** | Yes | Yes | 2 | **2** | **2** | O301 empty lines, O302 duplicate lineNo |
| **D4** | Yes | Yes | 2 | **2** | **2** | O402 missing customerId |
| **D5** | Yes | No (`orders` is object) | 2 | Unnavigable | Unnavigable | ORDERS_NOT_ARRAY |
| **D6** | No (malformed) | Not evaluated | 1 | Unnavigable | Unnavigable | JSON_SYNTAX |
| **Total** | **5/6** | **4/6** | **12** | **9** | **12** | |

Never convert "unnavigable" into "every child failed type checks"; we know only that those children are **unobserved**. Within source scope, we report **9 observed orders / 12 expected**, accompanied by **2 unextracted documents** explaining the shortfall.

### 4.1. Nine Observed Orders and Their Outcomes

| Doc | Order | Customer | Lines | Line type validity | Calculated total | Declared total | Order outcome |
|---|---|---|---:|---|---:|---:|---|
| D1 | **O101** | C101 | 2 | 2/2 | **250,000** | 250,000 | **PASS** |
| D1 | **O102** | C102 | 1 | 1/1 | **200,000** | 200,000 | **PASS** |
| D2 | **O201** | C201 | 2 | 2/2 | **180,000** | 180,000 | **PASS** |
| D2 | **O202** | C202 | 2 | **1/2**: qty null | Missing prerequisites | 125,000 | **FAIL_LINE_INVALID** |
| D2 | **O203** | C203 | 1 | 1/1 | **100,000** | **110,000** | **FAIL_TOTAL_MISMATCH** |
| D3 | **O301** | C301 | **0** | No line denominator | Not evaluated | 0 | **FAIL_LINES_EMPTY** |
| D3 | **O302** | C302 | 2 | 2/2 typed, `lineNo=1` twice | **100,000** | 100,000 | **FAIL_DUPLICATE_LINE_NO** |
| D4 | **O401** | C401 | 1 | 1/1 | **50,000** | 50,000 | **PASS** |
| D4 | **O402** | **Missing** | 1 | 1/1 | **80,000** | 80,000 | **FAIL_CUSTOMER_ID** |

Illustrative policy `DQ-HIER-V1`: an order needs nonblank `orderId` and `customerId`; `lines` must be an array with **at least one element**; each line must be an object with a positive integer `lineNo` unique within the order, nonblank `sku`, positive integer `qty`, and non-negative integer VND `unitPrice`; `totalAmount` must be a non-negative integer equaling \(\sum qty\times unitPrice\) when prerequisites hold. **A document PASSES when parsing/shape succeed, at least one order exists, and every order PASSES.**

### 4.2. Twelve Observed Line Elements

| Order | Lines | Valid / observed lines |
|---|---|---:|
| O101 | (1,A,2,100000); (2,B,1,50000) | **2/2** |
| O102 | (1,C,1,200000) | **1/1** |
| O201 | (1,D,1,100000); (2,E,2,40000) | **2/2** |
| O202 | (1,F,**null**,75000); (2,G,1,125000) | **1/2** |
| O203 | (1,H,1,100000) | **1/1** |
| O301 | `lines=[]` | **N/A, not 0/0 PASS** |
| O302 | (1,I,2,30000); (**1**,J,1,40000) | **2/2 by type** |
| O401 | (1,K,1,50000) | **1/1** |
| O402 | (1,L,1,80000) | **1/1** |
| **Total** | | **11/12** |

O302 has two validly typed lines yet fails an **order-level uniqueness rule**. Never turn duplicate `lineNo` into "line type invalid" when reporting type validity.

## 5. Ratios That Must Be Reported Separately

### 5.1. Parsing and Navigability

\[
\mathrm{parseRate}=\frac56=\boxed{83.33\%};
\qquad
\mathrm{navigableDocRate}=\frac46=\boxed{66.67\%}.
\]

Among parsed documents, \(\mathrm{navigableGivenParsed}=4/5=80\%\). State explicitly that this is a **conditional** rate, never substituting for `4/6`.

### 5.2. Coverage Against Manifest

\[
\mathrm{orderObservationCoverage}
=\frac{9}{12}
=\boxed{75\%}.
\]

Coverage is meaningful only when `expected_orders` comes from an independent authoritative source at the same grain. If expected counts are unverified, mark expected coverage **UNKNOWN** instead of publishing a meaningless percentage.

### 5.3. Observed-Order Pass Rate

\[
\mathrm{observedOrderPassRate}
=\frac{4}{9}
\approx\boxed{44.44\%}.
\]

Five orders FAIL: O202, O203, O301, O302, O402. This rate covers **observed orders only** and says nothing about the 3 unobserved expected orders.

### 5.4. Line Field Validity

\[
\mathrm{lineValidityRate}
=\frac{11}{12}
\approx\boxed{91.67\%}.
\]

This metric evaluates **field/type/domain checks on observed line elements**, not every order-level invariant. O302 has two validly typed lines yet duplicates the business key `lineNo`.

### 5.5. Conditional Total-Amount Rule

Only **7/9 orders** have complete prerequisites to check totals: O101, O102, O201, O203, O302, O401, O402. Two orders lack prerequisites: **O202 null qty** and **O301 empty lines**. Among the 7 evaluated orders, **6 PASS** and **1 FAILS (`TOTAL_MISMATCH` on O203)**.

\[
\mathrm{totalRuleCoverage}=\frac79
=\boxed{77.78\%};
\quad
\mathrm{totalPassGivenEvaluable}=\frac67
=\boxed{85.71\%}.
\]

\[
\mathrm{totalMismatchGivenEvaluable}=\frac17
=\boxed{14.29\%}.
\]

Never mark O202's **125,000 total valid** merely because surviving lines sum to it: one line has null qty, leaving insufficient evidence.

### 5.6. Document-All-Pass and Expected-Order Pass Coverage

Only **D1** satisfies every hard rule:

\[
\mathrm{documentAllPassRate}=\frac16
=\boxed{16.67\%}.
\]

Meanwhile, the share of expected orders **both observed and PASSING** is:

\[
\mathrm{expectedOrderPassCoverage}
=\frac4{12}
=\boxed{33.33\%}.
\]

This is an **end-to-end metric combining observation and quality**, not a replacement for `4/9`. Report `9/12`, `4/9`, and `4/12` side by side to diagnose root causes.

## 6. Micro vs. Macro: Two Weighting Schemes

**Micro** line validity weights every line equally:

\[
R_{\mathrm{micro}}
=\frac{\sum_o\mathrm{validLines}(o)}
{\sum_o\mathrm{observedLines}(o)}
=\frac{11}{12}
=\boxed{91.67\%}.
\]

**Macro** weighting assigns each **order with at least one line** equal weight. **7 orders hit 100% line validity**, O202 hits 1/2=50%, and O301 has an empty array so it is **N/A** (never counted as 0/0=100%):

\[
R_{\mathrm{macro}}
=\frac{7\times100\%+50\%}{8}
=\boxed{93.75\%}.
\]

| Metric | Unit with one vote | Question answered |
|---|---|---|
| Micro line rate | Each observed line | Is a randomly picked line valid in type/domain? |
| Macro line rate by order | Each order with lines | What is the valid-line ratio of a typical order? |
| Order pass rate | Each observed order | How many orders clear every hard rule? |
| Document-all-pass | Each raw document | How many documents are completely ready? |
| Expected-order coverage | Each manifest expected order | How many expected orders were observed? |

**Macro needs a companion metric for empty groups.** Excluding O301 from the macro line rate denominator is mathematically sound because it has zero elements, yet you must also report `emptyLinesOrders=1`; otherwise, unmeasured gaps artificially flatter quality.

### 6.1. Macro Order Pass Rate by Document

Across the four documents with an orders array:

| Doc | PASS / observed orders | Rate |
|---|---|---:|
| D1 | 2/2 | **100%** |
| D2 | 1/3 | **33.33%** |
| D3 | 0/2 | **0%** |
| D4 | 1/2 | **50%** |

Unweighted mean:

\[
\frac{100\%+33.33\%+0\%+50\%}{4}
\approx\boxed{45.83\%}.
\]

Compare with micro order pass \(4/9=44.44\%\). Never force D5/D6 into this average by inventing **0/0=0% or 100%**: those are **document-level failures** whose child rates are **unobserved**.

### 6.2. Simpson's Paradox and Mixed-Size Sources

Suppose Source A sends 100 lines with 99 PASS, while Source B sends 2 lines with 1 PASS. Equal-weighted macro mean is \((99\%+50\%)/2=74.5\%\), whereas micro is \(100/102\approx98.04\%\). Neither is inherently wrong; they answer different questions. When source shares shift over time, an aggregate ratio can rise even as every cohort degrades. Persist **numerators, denominators, and cohort weights** rather than percentages alone.

## 7. ALL, ANY, K, and the Empty-Array Trap

| Gate | Meaning | Example |
|---|---|---|
| **ALL lines valid** | Every line is valid **and at least one line exists** | O101 PASS, O202 FAIL |
| **ANY line valid** | At least one line is valid | O202 TRUE yet order **still FAILS** |
| **At least K** | At least K valid lines | Contract-specific |
| **No critical finding** | Zero CRITICALs **and required checks completed** | Never PASS when rules are missing |
| **ALL orders PASS** | Document has at least one order and every order PASSES | D1 PASS |
| **ANY order PASS** | At least one order passes | D1, D2, D4; **not** document-all-pass |

In formal logic, \(\forall x\in\varnothing:P(x)\) is vacuously true. In Java, `emptyList.stream().allMatch(...)` returns `true`. Yet an order with zero line items **FAILS `minItems`**. Business **ALL PASS** gates must therefore enforce **nonempty, shape, and evaluation-coverage guards**.

A document with 999/1000 PASS orders has `orderPassRate=99.9%`, yet hard gate **document-all-pass=FAIL**. Conversely, a document with one PASS order offers too small a sample to infer trends. **Metric, quality gate, business impact, and coverage are separate concepts.**

## 8. Rule Dependencies: Never Multiply One Defect Into Many

| Case | Evidenced defect | Rules unable to execute |
|---|---|---|
| D6 malformed JSON | `JSON_SYNTAX` at document | Orders and lines `NOT_EVALUATED` |
| D5 wrong-type orders | `ORDERS_NOT_ARRAY` | Child extraction `NOT_EVALUATED` |
| O301 empty lines | `LINES_EMPTY` at order | Total reconciliation `NOT_EVALUATED` |
| O202 JSON null qty | `LINE_QTY_INVALID` at line | Total reconciliation `NOT_EVALUATED` |
| O203 total mismatch | `TOTAL_MISMATCH` at order | No missing prerequisites |
| Customer master outage | Reference state unknown | `CUSTOMER_REFERENCE UNKNOWN` |
| Validation job timeout | Incomplete rule execution | `EVALUATION_INCOMPLETE UNKNOWN` |

One root finding at **`$.orders[1].lines[0].qty`** can trigger **order O202 FAIL** and **document D2 FAIL**. Do not triple-count root causes across three levels. Scoring rule-level KPIs requires explicit **evaluated/pass/fail/unknown/not_evaluated counts**; an absent finding never equals PASS.

## 9. The `COUNT(*)` Trap After Multi-Level Expansion

Joining documents → orders → lines creates **one row per line**, not per document. Inner joins also erase malformed documents and empty-line orders.

~~~sql
-- Anti-pattern; NEVER use as a document count.
SELECT COUNT(*) AS wrongly_called_documents
FROM raw_documents d
JOIN order_rows o ON o.raw_id=d.raw_id
JOIN line_rows l ON l.raw_id=o.raw_id
                AND l.order_index=o.order_index;
~~~

Solution: **one view per grain**, aggregating child counts before `LEFT JOIN`ing upward. Include a **`parent_navigable`** flag alongside child counts: `NULL` means unnavigable, `0` means genuinely empty array. Never run `COALESCE(NULL,0)` and claim the two cases are equivalent.

## 10. PostgreSQL: Raw Manifest and Six JSON Documents

Examples execute within a **single PostgreSQL session** using `TEMP TABLE`/`VIEW`, leaving production untouched. Each raw row carries `expected_orders` from an **independent envelope or manifest**.

~~~sql
CREATE TEMP TABLE dq_hier_raw (
  raw_id TEXT PRIMARY KEY,
  source_system TEXT NOT NULL DEFAULT 'SALES',
  tenant_id TEXT NOT NULL DEFAULT 'T1',
  expected_orders INTEGER NOT NULL CHECK (expected_orders>=0),
  raw_json TEXT NOT NULL
);

INSERT INTO dq_hier_raw(raw_id,expected_orders,raw_json)
VALUES
('D1',2,$j$ {
 "documentId":"D1","orders":[
 {"orderId":"O101","customerId":"C101","lines":[
   {"lineNo":1,"sku":"A","qty":2,"unitPrice":100000},
   {"lineNo":2,"sku":"B","qty":1,"unitPrice":50000}],
  "totalAmount":250000},
 {"orderId":"O102","customerId":"C102","lines":[
   {"lineNo":1,"sku":"C","qty":1,"unitPrice":200000}],
  "totalAmount":200000}
 ]}$j$),

('D2',3,$j$ {
 "documentId":"D2","orders":[
 {"orderId":"O201","customerId":"C201","lines":[
   {"lineNo":1,"sku":"D","qty":1,"unitPrice":100000},
   {"lineNo":2,"sku":"E","qty":2,"unitPrice":40000}],
  "totalAmount":180000},
 {"orderId":"O202","customerId":"C202","lines":[
   {"lineNo":1,"sku":"F","qty":null,"unitPrice":75000},
   {"lineNo":2,"sku":"G","qty":1,"unitPrice":125000}],
  "totalAmount":125000},
 {"orderId":"O203","customerId":"C203","lines":[
   {"lineNo":1,"sku":"H","qty":1,"unitPrice":100000}],
  "totalAmount":110000}
 ]}$j$),

('D3',2,$j$ {
 "documentId":"D3","orders":[
 {"orderId":"O301","customerId":"C301",
  "lines":[],"totalAmount":0},
 {"orderId":"O302","customerId":"C302","lines":[
   {"lineNo":1,"sku":"I","qty":2,"unitPrice":30000},
   {"lineNo":1,"sku":"J","qty":1,"unitPrice":40000}],
  "totalAmount":100000}
 ]}$j$),

('D4',2,$j$ {
 "documentId":"D4","orders":[
 {"orderId":"O401","customerId":"C401","lines":[
   {"lineNo":1,"sku":"K","qty":1,"unitPrice":50000}],
  "totalAmount":50000},
 {"orderId":"O402","lines":[
   {"lineNo":1,"sku":"L","qty":1,"unitPrice":80000}],
  "totalAmount":80000}
 ]}$j$),

('D5',2,$j$ {
 "documentId":"D5",
 "orders":{"orderId":"O501","customerId":"C501"}
}$j$),

('D6',1,$j$ {
 "documentId":"D6",
 "orders":[{"orderId":"O601","customerId":"C601"}
$j$);
~~~

D5 is valid JSON yet `orders` is an object. D6 lacks closing array and root braces. Production systems also need **payload hash, source/tenant, schema version, offsets, received_at, and parser error classes** for auditability.

### 10.1. Parsing Each Raw Record Without Failing the Batch

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.hier_try_jsonb(
  p_raw TEXT
) RETURNS JSONB LANGUAGE plpgsql AS $fn$
BEGIN
  RETURN p_raw::jsonb;
EXCEPTION WHEN invalid_text_representation THEN
  RETURN NULL;
END
$fn$;

CREATE TEMP VIEW dq_hier_documents AS
SELECT raw_id,source_system,tenant_id,expected_orders,
       pg_temp.hier_try_jsonb(raw_json) AS doc
FROM dq_hier_raw;

SELECT COUNT(*) AS raw_docs,
       COUNT(doc) AS parsed_docs,
       COUNT(*) FILTER (
         WHERE jsonb_typeof(doc->'orders')='array'
       ) AS navigable_docs,
       SUM(expected_orders) AS expected_orders
FROM dq_hier_documents;
~~~

Results: **6 raw, 5 parsed, 4 navigable, 12 expected orders**. This demo helper catches only JSON syntax `SQLSTATE 22P02` and does not replace numeric, depth, or byte limits. JSON literal `null` **parses cleanly** yet fails the root-object gate.

## 11. PostgreSQL: Safely Extracting Orders and Lines

Invoke `jsonb_array_elements` only on confirmed arrays. **`WITH ORDINALITY`** generates 1-based positions; subtract 1 for 0-based JSON array paths.

~~~sql
CREATE TEMP VIEW dq_hier_orders AS
SELECT
  d.raw_id,d.source_system,d.tenant_id,
  o.ordinality::INTEGER-1 AS order_index,
  o.order_node
FROM dq_hier_documents d
CROSS JOIN LATERAL jsonb_array_elements(
  CASE
    WHEN jsonb_typeof(d.doc->'orders')='array'
      THEN d.doc->'orders'
    ELSE '[]'::jsonb
  END
) WITH ORDINALITY AS o(order_node,ordinality);

CREATE TEMP VIEW dq_hier_lines AS
SELECT
  o.raw_id,o.order_index,
  l.ordinality::INTEGER-1 AS line_index,
  l.line_node
FROM dq_hier_orders o
CROSS JOIN LATERAL jsonb_array_elements(
  CASE
    WHEN jsonb_typeof(o.order_node->'lines')='array'
      THEN o.order_node->'lines'
    ELSE '[]'::jsonb
  END
) WITH ORDINALITY AS l(line_node,ordinality);

SELECT
  (SELECT COUNT(*) FROM dq_hier_orders) AS observed_orders,
  (SELECT COUNT(*) FROM dq_hier_lines) AS observed_lines;
~~~

Output: **9 orders, 12 lines**. Never use the line view to count orders: O301 exists in the order view yet yields zero lines due to an empty array.

### 11.1. Distinguishing NULL Observed Counts From Zero

~~~sql
WITH order_counts AS (
  SELECT raw_id,COUNT(*) AS observed_orders
  FROM dq_hier_orders GROUP BY raw_id
)
SELECT
  d.raw_id,d.expected_orders,
  CASE
    WHEN d.doc IS NULL THEN 'JSON_SYNTAX'
    WHEN jsonb_typeof(d.doc)<>'object'
      THEN 'ROOT_NOT_OBJECT'
    WHEN jsonb_typeof(d.doc->'orders')<>'array'
      THEN 'ORDERS_NOT_ARRAY'
    ELSE 'NAVIGABLE'
  END AS extraction_status,
  CASE
    WHEN jsonb_typeof(d.doc->'orders')='array'
      THEN COALESCE(c.observed_orders,0)
    ELSE NULL
  END AS observed_orders
FROM dq_hier_documents d
LEFT JOIN order_counts c ON c.raw_id=d.raw_id
ORDER BY d.raw_id;
~~~

D5/D6 carry **`observed_orders=NULL`**, not confirmed zero. In **scope extraction yield**, extracted elements across navigable parents still total **9/12 expected**. Both representations serve distinct analytical purposes.

## 12. PostgreSQL: Checking Each Line Using `NUMERIC`

JSON number `2` is numeric; JSON string `"2"` or `null` must not silently coerce to `2`. Helpers use `NUMERIC` to avoid floating-point errors when calculating VND amounts.

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.hier_pos_int(v JSONB)
RETURNS BOOLEAN LANGUAGE SQL IMMUTABLE AS $fn$
  SELECT CASE
    WHEN jsonb_typeof(v)='number' THEN
      (v::text)::numeric>0
      AND (v::text)::numeric=trunc((v::text)::numeric)
    ELSE FALSE
  END;
$fn$;

CREATE OR REPLACE FUNCTION pg_temp.hier_nonneg_int(v JSONB)
RETURNS BOOLEAN LANGUAGE SQL IMMUTABLE AS $fn$
  SELECT CASE
    WHEN jsonb_typeof(v)='number' THEN
      (v::text)::numeric>=0
      AND (v::text)::numeric=trunc((v::text)::numeric)
    ELSE FALSE
  END;
$fn$;
~~~

### 12.1. Line Evaluation View

~~~sql
CREATE TEMP VIEW dq_hier_line_results AS
SELECT
  l.raw_id,l.order_index,l.line_index,l.line_node,
  COALESCE(
    jsonb_typeof(l.line_node)='object'
    AND pg_temp.hier_pos_int(l.line_node->'lineNo')
    AND jsonb_typeof(l.line_node->'sku')='string'
    AND btrim(l.line_node->>'sku')<>''
    AND pg_temp.hier_pos_int(l.line_node->'qty')
    AND pg_temp.hier_nonneg_int(l.line_node->'unitPrice'),
    FALSE
  ) AS line_valid,
  CASE
    WHEN pg_temp.hier_pos_int(l.line_node->'qty')
     AND pg_temp.hier_nonneg_int(l.line_node->'unitPrice')
    THEN
      (l.line_node->>'qty')::numeric
      * (l.line_node->>'unitPrice')::numeric
    ELSE NULL
  END AS line_amount_vnd
FROM dq_hier_lines l;
~~~

Result: **12 line elements, 11 `line_valid=TRUE`**; the single invalid line sits at **D2 / order_index=1 / line_index=0** (O202, JSON null qty). Multiplication inside `CASE` runs only after prerequisites hold—never blindly `CAST` strings, objects, or nulls.

~~~sql
SELECT raw_id,order_index,line_index,line_valid,
       line_amount_vnd
FROM dq_hier_line_results
ORDER BY raw_id,order_index,line_index;
~~~

**Line validity checks per-element type/domain only**, not cross-line uniqueness. Both lines of O302 therefore have `line_valid=TRUE`, even though the order FAILS `DUPLICATE_LINE_NO` at order level.

### 12.2. Counting Lines and Valid Lines Per Order

~~~sql
CREATE TEMP VIEW dq_hier_line_stats AS
SELECT
  raw_id,order_index,
  COUNT(*) AS observed_lines,
  COUNT(*) FILTER (WHERE line_valid) AS valid_lines,
  COALESCE(SUM(line_amount_vnd),0) AS sum_line_amount
FROM dq_hier_line_results
GROUP BY raw_id,order_index;
~~~

Order O301 has no group in this view. When `LEFT JOIN`ing back to the order view, `COALESCE(count,0)` is valid **only after confirming `lines` is an array**. Never coerce wrong-type `lines` into a valid empty array.

### 12.3. Detecting Duplicate `lineNo` Within an Order

~~~sql
CREATE TEMP VIEW dq_hier_line_dups AS
WITH valid_keys AS (
  SELECT raw_id,order_index,
         (line_node->>'lineNo')::numeric AS line_no
  FROM dq_hier_lines
  WHERE pg_temp.hier_pos_int(line_node->'lineNo')
),
duplicate_groups AS (
  SELECT raw_id,order_index,line_no,COUNT(*) AS n
  FROM valid_keys
  GROUP BY raw_id,order_index,line_no
  HAVING COUNT(*)>1
)
SELECT raw_id,order_index,
       COUNT(*) AS duplicate_line_no_groups
FROM duplicate_groups
GROUP BY raw_id,order_index;
~~~

D3/O302 shows **1 duplicate group** (`lineNo=1` appearing twice). If a line has an invalid `lineNo` type, record `NOT_EVALUATED` for uniqueness on that slot while retaining the type finding separately; never coerce nulls into synthetic duplicate keys.

## 13. PostgreSQL: Scoring Orders After Child Stats Are Ready

Build a view at exact grain **`(raw_id,order_index)`**, yielding **one status per order**. The condition ordering below prioritizes upstream structural prerequisites to assign a single **`primary_outcome`**; production should persist **all independent findings** and treat `primary_outcome` strictly as a summary rather than a substitute for audit logs.

~~~sql
CREATE TEMP VIEW dq_hier_order_results AS
SELECT
  o.raw_id,o.order_index,
  o.order_node->>'orderId' AS order_id,
  COALESCE(s.observed_lines,0) AS observed_lines,
  COALESCE(s.valid_lines,0) AS valid_lines,
  COALESCE(d.duplicate_line_no_groups,0)
    AS duplicate_line_no_groups,
  CASE
    WHEN jsonb_typeof(o.order_node->'lines')='array'
     AND COALESCE(s.observed_lines,0)>0
     AND COALESCE(s.observed_lines,0)=COALESCE(s.valid_lines,0)
     AND pg_temp.hier_nonneg_int(
       o.order_node->'totalAmount'
     )
    THEN TRUE
    ELSE FALSE
  END AS total_rule_evaluable,
  CASE
    WHEN jsonb_typeof(o.order_node)<>'object'
      THEN 'ORDER_NOT_OBJECT'
    WHEN NOT COALESCE(
       jsonb_typeof(o.order_node->'orderId')='string'
       AND btrim(o.order_node->>'orderId')<>'',
       FALSE
    ) THEN 'ORDER_ID_INVALID'
    WHEN NOT COALESCE(
       jsonb_typeof(o.order_node->'customerId')='string'
       AND btrim(o.order_node->>'customerId')<>'',
       FALSE
    ) THEN 'CUSTOMER_ID_INVALID'
    WHEN jsonb_typeof(o.order_node->'lines') IS DISTINCT FROM 'array'
      THEN 'LINES_NOT_ARRAY'
    WHEN COALESCE(s.observed_lines,0)=0
      THEN 'LINES_EMPTY'
    WHEN COALESCE(s.valid_lines,0)<>COALESCE(s.observed_lines,0)
      THEN 'LINE_INVALID'
    WHEN COALESCE(d.duplicate_line_no_groups,0)>0
      THEN 'DUPLICATE_LINE_NO'
    WHEN NOT pg_temp.hier_nonneg_int(
       o.order_node->'totalAmount'
    ) THEN 'TOTAL_AMOUNT_INVALID'
    WHEN s.sum_line_amount <>
       (o.order_node->>'totalAmount')::numeric
      THEN 'TOTAL_MISMATCH'
    ELSE 'PASS'
  END AS primary_outcome
FROM dq_hier_orders o
LEFT JOIN dq_hier_line_stats s
  ON s.raw_id=o.raw_id AND s.order_index=o.order_index
LEFT JOIN dq_hier_line_dups d
  ON d.raw_id=o.raw_id AND d.order_index=o.order_index;
~~~

**Why doesn't the total-amount CAST crash SQL on O202?** `CASE` evaluates the total branch only after clearing the line-validity check; O202 short-circuits to `LINE_INVALID`. In production, decouple **type validation** further from **numeric computation** rather than relying on branch ordering.

### 13.1. Per-Order Results

~~~sql
SELECT raw_id,order_id,
       observed_lines,valid_lines,
       duplicate_line_no_groups,
       total_rule_evaluable,primary_outcome
FROM dq_hier_order_results
ORDER BY raw_id,order_index;
~~~

| Order | Total evaluable? | Primary outcome |
|---|---|---|
| O101 | TRUE | PASS |
| O102 | TRUE | PASS |
| O201 | TRUE | PASS |
| O202 | **FALSE** | **LINE_INVALID** |
| O203 | TRUE | **TOTAL_MISMATCH** |
| O301 | **FALSE** | **LINES_EMPTY** |
| O302 | TRUE | **DUPLICATE_LINE_NO** |
| O401 | TRUE | PASS |
| O402 | TRUE | **CUSTOMER_ID_INVALID** |

Totals: **4 PASS, 5 FAIL**, **7/9 totals evaluable**, **12 lines with 11 valid lines**.

**Note:** O302's total rule remains `TRUE` for evaluability because arithmetic is well-defined, even though duplicate `lineNo` fails a separate rule. If business policy stipulates duplicate `lineNo` invalidates **any total computation**, add uniqueness to the total prerequisites, increment the policy version, and recompute coverage rather than altering definitions silently.

## 14. PostgreSQL: Re-Aggregating at Document Level Without Losing Parents

A document PASSES when **parsing succeeds, root is a valid object, `orders` is a non-empty array matching manifest count, and every observed order PASSES**. That is a **hard gate**, not an arithmetic mean of order scores.

~~~sql
CREATE TEMP VIEW dq_hier_document_results AS
WITH order_stats AS (
  SELECT
    raw_id,
    COUNT(*) AS observed_orders,
    COUNT(*) FILTER (
      WHERE primary_outcome='PASS'
    ) AS passed_orders
  FROM dq_hier_order_results
  GROUP BY raw_id
)
SELECT
  d.raw_id,d.expected_orders,
  d.doc IS NOT NULL AS parsed,
  (jsonb_typeof(d.doc->'orders')='array')
    AS navigable,
  CASE
    WHEN jsonb_typeof(d.doc->'orders')='array'
      THEN COALESCE(s.observed_orders,0)
    ELSE NULL
  END AS observed_orders,
  COALESCE(s.passed_orders,0) AS passed_orders,
  CASE
    WHEN d.doc IS NULL THEN 'JSON_SYNTAX'
    WHEN jsonb_typeof(d.doc) IS DISTINCT FROM 'object'
      THEN 'ROOT_NOT_OBJECT'
    WHEN jsonb_typeof(d.doc->'orders') IS DISTINCT FROM 'array'
      THEN 'ORDERS_NOT_ARRAY'
    WHEN COALESCE(s.observed_orders,0)=0
      THEN 'ORDERS_EMPTY'
    WHEN COALESCE(s.observed_orders,0)<>d.expected_orders
      THEN 'ORDER_COUNT_MISMATCH'
    WHEN s.passed_orders<>s.observed_orders
      THEN 'FAIL_CHILD_ORDER'
    ELSE 'PASS'
  END AS document_outcome
FROM dq_hier_documents d
LEFT JOIN order_stats s
  ON s.raw_id=d.raw_id;
~~~

~~~sql
SELECT raw_id,parsed,navigable,
       expected_orders,observed_orders,
       passed_orders,document_outcome
FROM dq_hier_document_results
ORDER BY raw_id;
~~~

| Doc | Parsed | Navigable | Observed / expected | Passed orders | Document |
|---|---|---|---|---:|---|
| D1 | TRUE | TRUE | 2/2 | 2 | **PASS** |
| D2 | TRUE | TRUE | 3/3 | 1 | **FAIL_CHILD_ORDER** |
| D3 | TRUE | TRUE | 2/2 | 0 | **FAIL_CHILD_ORDER** |
| D4 | TRUE | TRUE | 2/2 | 1 | **FAIL_CHILD_ORDER** |
| D5 | TRUE | FALSE | N/A / 2 | 0 | **ORDERS_NOT_ARRAY** |
| D6 | FALSE | unknown | N/A / 1 | 0 | **JSON_SYNTAX** |

**Read carefully:** `passed_orders=0` on D5/D6 means **zero PASS orders were observed**; it does **not** mean **the two/one expected orders were evaluated and FAILED**. Never substitute `passed_orders` alone for coverage.

### 14.1. When a Document Has an Empty Array or Missing `orders`

The aggregation checks **parent shape** first. A document with empty `orders` returns `ORDERS_EMPTY`, avoiding vacuous PASS when no order FAILS. Missing `orders` returns `ORDERS_NOT_ARRAY` in this compact rule set; if your taxonomy separates **`MISSING_ORDERS`** from **`JSON_NULL_ORDERS`**, check key presence and `jsonb_typeof` prior to the array check. **Never equate missing, JSON null, and empty arrays.**

## 15. PostgreSQL: Computing Metrics From Clear-Grain Counters

Instead of joining all three levels in one `SELECT` to count, each query below selects strictly from its target grain.

### 15.1. Document Status and Expected Observation Coverage

~~~sql
SELECT
  COUNT(*) AS raw_docs,
  COUNT(*) FILTER (WHERE parsed) AS parsed_docs,
  COUNT(*) FILTER (
    WHERE navigable IS TRUE
  ) AS navigable_docs,
  COUNT(*) FILTER (
    WHERE document_outcome='PASS'
  ) AS passed_docs,
  SUM(expected_orders) AS expected_orders,
  SUM(observed_orders) AS observed_orders,
  SUM(passed_orders) AS passed_orders
FROM dq_hier_document_results;
~~~

Output: **6, 5, 4, 1, 12, 9, 4** across columns.

In PostgreSQL, `SUM` ignores `NULL`s—useful for **observed yield**, yet D5/D6 must remain explicitly tracked as unnavigable rather than confused with empty arrays.

### 15.2. Order Metrics

~~~sql
SELECT
  COUNT(*) AS observed_orders,
  COUNT(*) FILTER (
    WHERE primary_outcome='PASS'
  ) AS passed_orders,
  COUNT(*) FILTER (
    WHERE primary_outcome<>'PASS'
  ) AS failed_orders,
  COUNT(*) FILTER (
    WHERE total_rule_evaluable
  ) AS total_evaluable,
  ROUND(
    100.0 * COUNT(*) FILTER (
      WHERE primary_outcome='PASS'
    ) / NULLIF(COUNT(*),0),2
  ) AS observed_order_pass_pct
FROM dq_hier_order_results;
~~~

Output: **9 observed, 4 PASS, 5 FAIL, 7 total evaluable, 44.44% observed order PASS**.

### 15.3. Independent Total Rule, Never Inferred From Order PASS

~~~sql
CREATE TEMP VIEW dq_hier_total_rule_results AS
SELECT
  o.raw_id,o.order_index,
  o.total_rule_evaluable,
  CASE
    WHEN NOT o.total_rule_evaluable THEN 'NOT_EVALUATED'
    WHEN s.sum_line_amount =
       (q.order_node->>'totalAmount')::numeric
      THEN 'PASS'
    ELSE 'FAIL'
  END AS total_rule_outcome
FROM dq_hier_order_results o
JOIN dq_hier_orders q
  ON q.raw_id=o.raw_id AND q.order_index=o.order_index
LEFT JOIN dq_hier_line_stats s
  ON s.raw_id=o.raw_id AND s.order_index=o.order_index;
~~~

~~~sql
SELECT
  COUNT(*) AS orders,
  COUNT(*) FILTER (
    WHERE total_rule_evaluable
  ) AS evaluated,
  COUNT(*) FILTER (
    WHERE total_rule_outcome='PASS'
  ) AS passed,
  COUNT(*) FILTER (
    WHERE total_rule_outcome='FAIL'
  ) AS failed,
  COUNT(*) FILTER (
    WHERE total_rule_outcome='NOT_EVALUATED'
  ) AS skipped
FROM dq_hier_total_rule_results;
~~~

Output: **9 orders, 7 evaluated, 6 PASS, 1 FAIL, 2 NOT_EVALUATED**. O302's **total PASSES** arithmetically even though the order FAILS duplicate `lineNo`; O402's **total PASSES** even though the order FAILS missing customer ID.

### 15.4. Line-Level Micro and Order-Level Macro

~~~sql
SELECT
  COUNT(*) AS observed_lines,
  COUNT(*) FILTER (
    WHERE line_valid
  ) AS valid_lines,
  ROUND(
    100.0 * COUNT(*) FILTER (
      WHERE line_valid
    ) / NULLIF(COUNT(*),0),2
  ) AS line_micro_pct
FROM dq_hier_line_results;

SELECT ROUND(
  100.0 * AVG(
    valid_lines::numeric / NULLIF(observed_lines,0)
  ),2
) AS line_macro_by_order_pct
FROM dq_hier_order_results
WHERE observed_lines>0;
~~~

Output: **12 lines, 11 valid, micro=91.67%, macro=93.75%**. O301 has no line denominator, so it is excluded from macro averaging while still reporting **`FAIL_LINES_EMPTY`** in order-level outcomes.

### 15.5. Macro Order PASS Rate by Document

~~~sql
SELECT ROUND(
  100.0 * AVG(
    passed_orders::numeric / NULLIF(observed_orders,0)
  ),2
) AS order_pass_macro_by_document_pct
FROM dq_hier_document_results
WHERE navigable IS TRUE AND observed_orders>0;
~~~

Output: **45.83%** vs. micro order PASS **44.44%**. Never invent 0/0 values for D5/D6 inside the macro average; report them in **document parse/shape coverage**.

### 15.6. Summary of End-to-End Ratios in One Explanatory Table

| Metric ID | Numerator | Denominator | Result |
|---|---:|---:|---:|
| `raw_parse_success` | 5 | 6 | **83.33%** |
| `raw_orders_navigable` | 4 | 6 | **66.67%** |
| `order_observation_coverage` | 9 | 12 | **75.00%** |
| `observed_order_pass` | 4 | 9 | **44.44%** |
| `expected_order_pass_coverage` | 4 | 12 | **33.33%** |
| `line_type_valid_micro` | 11 | 12 | **91.67%** |
| `line_type_valid_macro_by_order` | Mean of 8 ratios | 8 orders with lines | **93.75%** |
| `total_rule_coverage` | 7 | 9 | **77.78%** |
| `total_pass_given_evaluable` | 6 | 7 | **85.71%** |
| `document_all_pass` | 1 | 6 | **16.67%** |

**Never collapse all of these metrics under a single generic "Quality Score" label.** Each measures a distinct dimension with its own denominator and purpose.

## 16. Findings at Exact Paths, Derived Statuses at Parent Levels

Illustrative primary root-cause findings:

| Raw | JSON path | Rule | Grain |
|---|---|---|---|
| D2 | `$.orders[1].lines[0].qty` | `LINE_QTY_INVALID` | LINE |
| D2 | `$.orders[2].totalAmount` | `TOTAL_MISMATCH` | ORDER |
| D3 | `$.orders[0].lines` | `LINES_EMPTY` | ORDER |
| D3 | `$.orders[1].lines` | `DUPLICATE_LINE_NO` | ORDER |
| D4 | `$.orders[1].customerId` | `CUSTOMER_ID_INVALID` | ORDER |
| D5 | `$.orders` | `ORDERS_NOT_ARRAY` | DOCUMENT |
| D6 | `$` | `JSON_SYNTAX` | DOCUMENT |

There are **7 illustrative root findings across 5 affected documents**, alongside **5 failed observed orders** and **5 failed documents**. One document can harbor multiple findings yet remain **one affected document**; one document-level structural fault can block observation of multiple orders without generating **bogus order-level findings**.

This is an **illustrative taxonomy**; production entities may fail multiple independent rules simultaneously, requiring severity/deduplication rules rather than deleting findings to force counts to one per record.

### 16.1. Recommended Audit Record

~~~text
validation_run_id = dq-20261210-001
raw_id = D2
entity_grain = LINE
entity_path = $.orders[1].lines[0]
rule_id = LINE_QTY_POSITIVE_INTEGER
outcome = FAIL
reason_code = JSON_NULL_NOT_ALLOWED
source_manifest_version = manifest-v1
schema_version = order-nested-v1
policy_version = DQ-HIER-V1
reference_snapshot_id = none
evaluated_at = 2026-12-10T10:00:00+07:00
parent_order_key = (D2,1)
parent_order_outcome = FAIL_LINE_INVALID
~~~

Keep customer names, raw PII, and complete broken payloads out of analytical logs unless strictly required. Use **paths, reason codes, raw hashes, and access-controlled references** for traceability and security.

## 17. Java 17: Measuring Multi-Level Metrics on a JSON Tree

**Java 17 lacks a built-in standard JSON tree parser in the core JDK.** The example uses **Jackson 2.x** to preserve JSON types accurately and proactively detect duplicate object keys while building the tree. The Maven dependency below is illustrative; production systems should pick an organization-approved version managed via BOM/dependency locking and security review workflows.

~~~xml
<dependency>
  <groupId>com.fasterxml.jackson.core</groupId>
  <artifactId>jackson-databind</artifactId>
  <version>2.17.3</version>
</dependency>
~~~

The program below is a self-contained Java class requiring Jackson on the classpath. It reconstructs the exact 6 raw documents from **fixture strings** and keeps **`Raw`, `DocumentResult`, and `OrderResult`** distinct. Real production data must be generated via proper serializers or raw bytes—**never concatenate JSON from untrusted strings** as done in the demo helper.

### 17.1. `HierarchicalQualityMetricsDemo.java` Program

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class HierarchicalQualityMetricsDemo {
    static final ObjectMapper MAPPER = new ObjectMapper(
        JsonFactory.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build()
    );

    static {
        MAPPER.enable(
            DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
    }

    record Raw(
        String rawId, int expectedOrders, String json
    ) {}

    record OrderResult(
        String orderId,
        int observedLines,
        int validLines,
        boolean totalEvaluable,
        boolean totalMatched,
        String outcome
    ) {}

    record DocumentResult(
        String rawId,
        int expectedOrders,
        boolean parsed,
        boolean navigable,
        List<OrderResult> orders,
        String outcome
    ) {
        DocumentResult {
            orders = List.copyOf(orders);
        }
    }

    static BigInteger integerOrNull(JsonNode n) {
        if (n == null || !n.isNumber()) {
            return null;
        }

        try {
            return n.decimalValue().toBigIntegerExact();
        } catch (ArithmeticException ex) {
            return null;
        }
    }

    static boolean positive(JsonNode n) {
        BigInteger x = integerOrNull(n);
        return x != null && x.signum() > 0;
    }

    static boolean nonnegative(JsonNode n) {
        BigInteger x = integerOrNull(n);
        return x != null && x.signum() >= 0;
    }

    static boolean requiredString(JsonNode n) {
        return n != null && n.isTextual()
            && !n.asText().isBlank();
    }

    static OrderResult evaluateOrder(JsonNode order) {
        if (order == null || !order.isObject()) {
            return new OrderResult(
                "[invalid]",0,0,false,false,
                "ORDER_NOT_OBJECT");
        }

        JsonNode lines = order.get("lines");
        boolean linesArray = lines != null && lines.isArray();
        int count = 0;
        int validCount = 0;
        BigInteger computed = BigInteger.ZERO;
        Set<BigInteger> seenLineNos = new HashSet<>();
        boolean duplicateLineNo = false;

        if (linesArray) {
            for (JsonNode line : lines) {
                count++;

                if (line == null || !line.isObject()) {
                    continue;
                }

                JsonNode lineNo = line.get("lineNo");
                JsonNode sku = line.get("sku");
                JsonNode qty = line.get("qty");
                JsonNode unitPrice = line.get("unitPrice");

                boolean lineNoOK = positive(lineNo);
                boolean qtyOK = positive(qty);
                boolean priceOK = nonnegative(unitPrice);

                if (lineNoOK && !seenLineNos.add(
                        integerOrNull(lineNo))) {
                    duplicateLineNo = true;
                }

                boolean lineValid = lineNoOK
                    && requiredString(sku)
                    && qtyOK && priceOK;

                if (lineValid) {
                    validCount++;
                }

                // Sums can compute over properly typed lines,
                // yet total is not evaluated if any required
                // line is invalid.
                if (qtyOK && priceOK) {
                    computed = computed.add(
                        integerOrNull(qty).multiply(
                            integerOrNull(unitPrice)));
                }
            }
        }

        JsonNode declaredNode = order.get("totalAmount");
        boolean totalEvaluable = linesArray
            && count > 0
            && validCount == count
            && nonnegative(declaredNode);

        boolean totalMatched = totalEvaluable
            && computed.equals(integerOrNull(declaredNode));

        String result;

        if (!requiredString(order.get("orderId"))) {
            result = "ORDER_ID_INVALID";
        } else if (!requiredString(order.get("customerId"))) {
            result = "CUSTOMER_ID_INVALID";
        } else if (!linesArray) {
            result = "LINES_NOT_ARRAY";
        } else if (count == 0) {
            result = "LINES_EMPTY";
        } else if (validCount != count) {
            result = "LINE_INVALID";
        } else if (duplicateLineNo) {
            result = "DUPLICATE_LINE_NO";
        } else if (!nonnegative(declaredNode)) {
            result = "TOTAL_AMOUNT_INVALID";
        } else if (!totalMatched) {
            result = "TOTAL_MISMATCH";
        } else {
            result = "PASS";
        }

        return new OrderResult(
            order.path("orderId").asText("[invalid]"),
            count,validCount,
            totalEvaluable,totalMatched,result);
    }

    static DocumentResult evaluateDocument(Raw raw) {
        JsonNode root;

        try {
            root = MAPPER.readTree(raw.json());
        } catch (JsonProcessingException ex) {
            return new DocumentResult(
                raw.rawId(),raw.expectedOrders(),
                false,false,List.of(),"JSON_SYNTAX");
        }

        if (root == null || !root.isObject()) {
            return new DocumentResult(
                raw.rawId(),raw.expectedOrders(),
                root != null,false,List.of(),
                "ROOT_NOT_OBJECT");
        }

        JsonNode ordersNode = root.get("orders");

        if (ordersNode == null || !ordersNode.isArray()) {
            return new DocumentResult(
                raw.rawId(),raw.expectedOrders(),
                true,false,List.of(),"ORDERS_NOT_ARRAY");
        }

        List<OrderResult> orders = new ArrayList<>();

        for (JsonNode node : ordersNode) {
            orders.add(evaluateOrder(node));
        }

        String outcome;

        if (orders.isEmpty()) {
            outcome = "ORDERS_EMPTY";
        } else if (orders.size() != raw.expectedOrders()) {
            outcome = "ORDER_COUNT_MISMATCH";
        } else if (orders.stream().anyMatch(
                o -> !"PASS".equals(o.outcome()))) {
            outcome = "FAIL_CHILD_ORDER";
        } else {
            outcome = "PASS";
        }

        return new DocumentResult(
            raw.rawId(),raw.expectedOrders(),
            true,true,orders,outcome);
    }

    // Fixture helpers: concatenate known constants only.
    static String line(
        int lineNo,String sku,String qtyJson,long price
    ) {
        return "{\"lineNo\":" + lineNo
            + ",\"sku\":\"" + sku
            + "\",\"qty\":" + qtyJson
            + ",\"unitPrice\":" + price + "}";
    }

    static String array(String... nodes) {
        return "[" + String.join(",",nodes) + "]";
    }

    static String order(
        String id,String customerId,
        String linesJson,long total
    ) {
        String customer = customerId == null ? ""
            : ",\"customerId\":\"" + customerId + "\"";

        return "{\"orderId\":\"" + id + "\""
            + customer + ",\"lines\":" + linesJson
            + ",\"totalAmount\":" + total + "}";
    }

    static String document(
        String id,String ordersJson
    ) {
        return "{\"documentId\":\"" + id
            + "\",\"orders\":" + ordersJson + "}";
    }

    static List<Raw> fixtures() {
        return List.of(
            new Raw("D1",2,document("D1",array(
                order("O101","C101",array(
                    line(1,"A","2",100000),
                    line(2,"B","1",50000)
                ),250000),
                order("O102","C102",array(
                    line(1,"C","1",200000)
                ),200000)
            ))),

            new Raw("D2",3,document("D2",array(
                order("O201","C201",array(
                    line(1,"D","1",100000),
                    line(2,"E","2",40000)
                ),180000),
                order("O202","C202",array(
                    line(1,"F","null",75000),
                    line(2,"G","1",125000)
                ),125000),
                order("O203","C203",array(
                    line(1,"H","1",100000)
                ),110000)
            ))),

            new Raw("D3",2,document("D3",array(
                order("O301","C301",array(),0),
                order("O302","C302",array(
                    line(1,"I","2",30000),
                    line(1,"J","1",40000)
                ),100000)
            ))),

            new Raw("D4",2,document("D4",array(
                order("O401","C401",array(
                    line(1,"K","1",50000)
                ),50000),
                order("O402",null,array(
                    line(1,"L","1",80000)
                ),80000)
            ))),

            new Raw("D5",2,document("D5",
                "{\"orderId\":\"O501\"," +
                "\"customerId\":\"C501\"}")),

            // Raw JSON intentionally missing closing ] and } for root.
            new Raw("D6",1,
                "{\"documentId\":\"D6\"," +
                "\"orders\":[{\"orderId\":\"O601\"," +
                "\"customerId\":\"C601\"}")
        );
    }

    public static void main(String[] args) {
        List<DocumentResult> results = fixtures().stream()
            .map(HierarchicalQualityMetricsDemo::evaluateDocument)
            .toList();

        int rawCount = results.size();
        int parsed = 0,navigable = 0,docPass = 0;
        int expectedOrders = 0,observedOrders = 0;
        int passedOrders = 0,observedLines = 0,validLines = 0;
        int totalEvaluable = 0,totalMatched = 0;
        int macroLineN = 0,macroOrderN = 0;
        double macroLineSum = 0,macroOrderSum = 0;

        for (DocumentResult d : results) {
            expectedOrders += d.expectedOrders();
            if (d.parsed()) parsed++;
            if (d.navigable()) navigable++;
            if ("PASS".equals(d.outcome())) docPass++;

            int localPass = 0;

            System.out.println(
                d.rawId() + " document=" + d.outcome());

            for (OrderResult o : d.orders()) {
                observedOrders++;
                observedLines += o.observedLines();
                validLines += o.validLines();

                if ("PASS".equals(o.outcome())) {
                    passedOrders++;
                    localPass++;
                }
                if (o.totalEvaluable()) totalEvaluable++;
                if (o.totalMatched()) totalMatched++;

                if (o.observedLines() > 0) {
                    macroLineN++;
                    macroLineSum += (double) o.validLines()
                        / o.observedLines();
                }

                System.out.println(
                    "  " + o.orderId()
                    + " lines=" + o.validLines()
                    + "/" + o.observedLines()
                    + " total_evaluable=" + o.totalEvaluable()
                    + " outcome=" + o.outcome());
            }

            if (d.navigable() && !d.orders().isEmpty()) {
                macroOrderN++;
                macroOrderSum += (double) localPass
                    / d.orders().size();
            }
        }

        System.out.printf(Locale.ROOT,
            "raw=%d parsed=%d navigable=%d " +
            "expected_orders=%d observed_orders=%d " +
            "passed_orders=%d observed_lines=%d " +
            "valid_lines=%d total_evaluable=%d " +
            "total_matched=%d document_pass=%d%n",
            rawCount,parsed,navigable,
            expectedOrders,observedOrders,passedOrders,
            observedLines,validLines,totalEvaluable,
            totalMatched,docPass);

        System.out.printf(Locale.ROOT,
            "order_micro=%.2f%% line_micro=%.2f%% " +
            "line_macro=%.2f%% order_macro=%.2f%% " +
            "document_pass=%.2f%%%n",
            100.0 * passedOrders / observedOrders,
            100.0 * validLines / observedLines,
            100.0 * macroLineSum / macroLineN,
            100.0 * macroOrderSum / macroOrderN,
            100.0 * docPass / rawCount);
    }
}
~~~

### 17.2. Expected Output

~~~text
D1 document=PASS
  O101 lines=2/2 total_evaluable=true outcome=PASS
  O102 lines=1/1 total_evaluable=true outcome=PASS
D2 document=FAIL_CHILD_ORDER
  O201 lines=2/2 total_evaluable=true outcome=PASS
  O202 lines=1/2 total_evaluable=false outcome=LINE_INVALID
  O203 lines=1/1 total_evaluable=true outcome=TOTAL_MISMATCH
D3 document=FAIL_CHILD_ORDER
  O301 lines=0/0 total_evaluable=false outcome=LINES_EMPTY
  O302 lines=2/2 total_evaluable=true outcome=DUPLICATE_LINE_NO
D4 document=FAIL_CHILD_ORDER
  O401 lines=1/1 total_evaluable=true outcome=PASS
  O402 lines=1/1 total_evaluable=true outcome=CUSTOMER_ID_INVALID
D5 document=ORDERS_NOT_ARRAY
D6 document=JSON_SYNTAX
raw=6 parsed=5 navigable=4 expected_orders=12 observed_orders=9 passed_orders=4 observed_lines=12 valid_lines=11 total_evaluable=7 total_matched=6 document_pass=1
order_micro=44.44% line_micro=91.67% line_macro=93.75% order_macro=45.83% document_pass=16.67%
~~~

When reporting results, remember **`O301 lines=0/0`** in logs represents two counts, not a valid ratio; Java only adds to macro when **`observedLines>0`**.

### 17.3. Limitations of the Java Example

- **Jackson is an external library**; do not claim this example runs on pure dependency-free JDK.
- The demo constructs JSON from fixed literals; for untrusted sources, **use a proper serializer** instead of string concatenation.
- Local `Map/Set` structures cannot guarantee business order ID uniqueness across workers; namespaces, idempotent sinks, and grain-level unique constraints are required.
- Strict parsing catches duplicate object fields, yet this demo folds parser errors into `JSON_SYNTAX`; production should separate **`DUPLICATE_JSON_KEY, SYNTAX, LIMIT_EXCEEDED`**.
- Reference/customer masters, schema registries, late-arrival windows, and retry/transaction logic are omitted; emit **`UNKNOWN`** statuses and versioning beyond these minimal rules.
- **Arithmetic uses `BigInteger`**, never `double` for money; `double` appears only when formatting KPI percentages, never for financial calculations.
- Every observed order in the fixture is a JSON object; if an array contains null/scalar entries, `evaluateOrder` emits `ORDER_NOT_OBJECT` while still preserving an observed slot.
- Production must enforce **max bytes/depth/elements/numeric digit caps** to guard against resource-exhausting JSON inputs.

### 17.4. Extending Tests on the Java Logic

After reproducing the output above, add a fixture order with **`lines=[]`** checked via `allMatch`: verify it **does not auto-PASS**. Add a three-line order whose second element is JSON null: verify **`observedLines=3, validLines=2`** without dropping the bad element from the denominator. Switch D5 to an empty `orders` array: the document shifts from **`ORDERS_NOT_ARRAY`** to **`ORDERS_EMPTY`**, neither of which PASSES.

## 18. Choosing Denominators According to Business Decisions

A question like "what percentage of orders pass quality checks?" can mean different things:

- **Observed-order quality:** parsed PASS orders / observed orders, i.e., `4/9`.
- **Expected-order pass coverage:** observed PASS orders / manifest-expected orders, i.e., `4/12`.
- **Document release readiness:** documents meeting all requirements / total raw documents, i.e., `1/6`.

There is no "one true ratio." Choose based on the **business question** and always show both coverage and conditional-quality components. If expected counts lack independent authority, mark expected coverage **UNKNOWN** rather than assuming expected=observed to fabricate 100%.

### 18.1. When the Denominator Is Zero

If an order has **`lines=[]`**, its line-level rate is **N/A**, not an invented 100% or 0%. At the same time, **`LINES_EMPTY=FAIL`** triggers at order level if the contract demands at least one line. When a parent fails to parse, child rules are **`NOT_EVALUATED`** rather than a batch of fake FAILs. If a rule times out, **absence of findings does not equal PASS**.

### 18.2. Weighting by Monetary Value

A financial error on a high-value order can matter far more than dozens of minor errors. You can track **`failed_value_exposure/evaluable_value_exposure`**, provided the entity's value is trustworthy. O202 has null qty: you cannot claim full exposure by summing valid lines and skipping the missing line. When values remain incomplete, report **`unknown exposure count/value`** separately.

## 19. Uniqueness Across Multiple Scopes: Never Miscount

| Scope | Example | Measurement |
|---|---|---|
| Duplicate object key in raw JSON | Two `qty` properties on one object | Strict parser prior to JSONB |
| Duplicate `lineNo` inside one order | O302 has two `lineNo=1` lines | Group by `(order key, lineNo)` |
| Duplicate logical order inside one document | Two slots share an `orderId` | Group by order identity; retain both slots |
| Duplicate logical order across documents | Two documents from same source/tenant repeat an `orderId` | Key namespace, version, and source authority |
| Duplicate delivery | Broker redelivers the same message ID | Idempotency via event ID / payload hash |

If two elements share an `orderId`, there can be **2 observed slots**, **1 distinct ID**, **1 excess occurrence**, **2 involved records**, and **1 duplicate group**. All five numbers measure distinct properties. Never run `DISTINCT` to collapse rows prior to profiling, as that hides source conflicts.

**Raw arrival** differs from **logical document**: a message-ID retry is not a new business document; a correction reusing a document ID under a new valid version is not automatically a bad duplicate. Track source event ID, schema version, document version, payload hash, and ordering contracts.

## 20. Late Data, Corrections, and Report Versioning

Suppose D5/v1 failed because `orders` had the wrong type. A corrected **D5/v2** arrives containing two valid orders, both PASSING. If the source manifest still expects 12 orders, we observe two additional orders and report:

- **Current observation coverage:** improves from `9/12` to **`11/12`**.
- **Current observed-order PASS rate:** improves from `4/9` to **`6/11`** if both new orders PASS.
- **Historical as-of view:** retains D5/v1 and prior numbers to reproduce historical reports.

This is a **hypothetical correction scenario**, not output from the SQL queries run above. Keeping both D5/v1 and D5/v2 in the current denominator simultaneously double-counts entities.

### 20.1. Metadata Requiring Versioning

| Metadata | Purpose |
|---|---|
| `source/tenant` | Entity namespace |
| `raw_id` and `source_message_id` | Distinguish raw arrivals |
| `documentId/documentVersion` | Identify logical documents |
| `raw_payload_hash` | Prove exact evaluated input |
| `source_manifest_version` | Reproduce expected denominator |
| `schema_version` | Select right structure |
| `policy_version` and `run_id` | Reproduce rule outcomes |
| `reference_snapshot_id` | As-of accuracy truth |
| `evaluation_as_of` | Timestamp answering when KPI applied |
| `publication_generation` | Identify active canonical version |
| `correction_reason/supersedes` | Trace replacement chain |
| `reviewer/approval` | Govern source corrections |
| `consumer_ack/lineage` | Verify downstream picked up revisions |

Never `UPDATE` old quality outcomes in place without evaluation versioning: last month's dashboard must remain reproducible **with exact figures and matching evidence**.

### 20.2. Missing Does Not Automatically Mean Permanently Absent

If a stream watermark has not closed or a source batch remains open, unreceived orders may be **`PENDING/UNKNOWN`**. Only after source closure/cutoff do shortfalls against manifest become completeness findings per contract. Never confuse **ingestion time** with business event time when events arrive out of order.

## 21. Publication Gates Are Not Quality Scores

A **whole-document** publication gate might require:

~~~text
raw_parse=PASS
root_shape=PASS
orders_array=PASS
orders_nonempty=TRUE
expected_order_count_matched=TRUE
all_order_required_fields=PASS
all_line_types=PASS
all_within_order_lineNo_unique=PASS
all_evaluable_totals_match=PASS
all_required_references=PASS
no_blocking_UNKNOWN=TRUE
evaluation_coverage=COMPLETE
~~~

A document with 999/1000 PASS orders is still blocked under an **ALL PASS** hard gate. If business rules allow order-by-order release, implement **per-order release**, explicitly flagging document status as **`PARTIAL/FAIL`**, quarantining defective orders, and preserving coverage evidence. Never disguise a partial release as a fully valid document.

**Passing schema or internal arithmetic checks does not prove source accuracy.** Customer, SKU, and prices must reconcile against authoritative masters/ledgers as-of effective date. When references are unavailable, rules emit **`UNKNOWN`** and publication gates can hold release.

## 22. Dashboards: Measure "How Much Was Checked" Before "How Much Passed"

| KPI | Grain | Risk if omitted |
|---|---|---|
| Raw arrival count | Message/file | Source outages go unnoticed |
| Parse success | Raw document | Malformed documents vanish from denominator |
| Navigable document share | Raw document | Schema drift goes unseen |
| Expected order coverage | Source manifest/order | Missing children from broken parents |
| Observed order pass rate | Observed order | Quality over visible subset unknown |
| Expected order PASS coverage | Expected order | End-to-end yield unknown |
| Line validity micro/macro | Line/order | Misleading weighting |
| Empty lines/order count | Order | Vacuous `ALL` passes |
| Total rule evaluability | Order | Artificially inflated conditional pass |
| Duplicate logical order/line groups | Key scope | Uniqueness failures masked |
| Reference UNKNOWN count | Rule | Master outages mistaken for PASS |
| Document-all-pass | Raw document | Release readiness unknown |
| Evaluation coverage | Entity × rule | Unexecuted rules unnoticed |
| Quarantine age/time-to-repair | Affected entity | Error backlog accumulates |
| Correction/restatement count | Report version | Silent rewriting of history |

Alerts must track **absolute counts, numerators/denominators, minimum sample sizes, severities, cohorts, and baselines**—not raw percentages alone. Line validity climbing to 99% while order observation coverage plunges to 30% may simply mean **harder documents vanished from the denominator**, not higher data quality.

### 22.1. Tracking Distributions and Performance

Monitor P50/P95/P99 of **orders/document**, **lines/order**, JSON payload size, nesting depth, broken-parent rates, and shifts across sources, tenants, and schema versions. Deep JSON trees can fan out into millions of rows; enforce **max bytes, max depth, max children, max numeric digits, timeouts, and safe quarantine**. When budgets trigger, emit **`LIMIT_EXCEEDED/UNKNOWN`**—never auto-PASS due to absent findings.

## 23. Mandatory Test Matrix for Hierarchical Data

| Scenario | Condition | Expected outcome |
|---|---|---|
| Malformed raw JSON | D6 fails parsing | Document `FAIL_SYNTAX`, child rules `NOT_EVALUATED` |
| Root JSON null/scalar | Parses yet root is not object | `ROOT_NOT_OBJECT`, skip order traversal |
| `orders` omitted | Property absent | `ORDERS_REQUIRED/NOT_ARRAY`, do not emit 0 PASS |
| `orders` JSON null | Parent field is null | `WRONG_TYPE/NULL_NOT_ALLOWED` |
| `orders` is object | D5 | `ORDERS_NOT_ARRAY`, retain manifest expected count |
| Empty `orders` array | `[]` | Observed=0, document `FAIL_MIN_COUNT` if contract requires |
| `orders` contains null | One null slot | Retain slot, `ORDER_NOT_OBJECT` |
| Empty `lines` array | O301 | Order `FAIL_LINES_EMPTY`, line rate N/A |
| Line `qty=null` | O202 | `LINE_INVALID`; `TOTAL_NOT_EVALUATED` |
| Line `qty="2"` | JSON string instead of number | `TYPE_FAIL`; no silent coerce to 2 |
| Duplicate `lineNo` | O302 | Both observed lines retained, one duplicate group |
| Total mismatch | O203 | `TOTAL_MISMATCH` once prerequisites clear |
| `customerId` omitted | O402 | `CUSTOMER_ID_INVALID` |
| External master unavailable | Customer/SKU reference outage | `UNKNOWN`, never auto-PASS |
| Duplicate raw delivery | Identical event/payload hash | Raw arrivals ≠ logical documents; idempotent handling |
| Cross-doc duplicate `orderId` | Same logical key across two documents | Distinguish conflict/correction/version |
| Manifest lacks expected count | Insufficient authority | Expected coverage `UNKNOWN` |
| Manifest expected count updates | New source version | Version denominator and KPIs |
| Oversized JSON array | Resource caps tripped | `LIMIT_EXCEEDED`, quarantine/alert |
| Late correction | New snapshot of D5 | Versioned update; never sum v1 and v2 concurrently |
| Child findings absent on timeout | Evaluation incomplete | `UNKNOWN/INCOMPLETE`, never PASS |
| `INNER JOIN` onto lines | Drops O301 and D5/D6 | Tests compare row counts across levels |
| Dashboard queries span versions | Publication shifts mid-load | Pin snapshot/report generation |
| `ALL` on empty array | Vacuous truth | Mandatory `minItems` guard |

**Tests must assert both numerators and denominators.** A pipeline showing 100% line validity while retaining only 1/100 expected orders is a severe bug that pass-rate-only unit tests miss.

## 24. Hands-On Exercise: Five Documents, Three Levels

A new source sends **5 raw documents**, each with manifest expected orders:

| Raw | Expected orders | Parse? | Orders array? | Observed orders | Details |
|---|---:|---|---|---:|---|
| **X1** | 3 | Yes | Yes | **3** | Q101, Q102, Q103 all valid |
| **X2** | 2 | Yes | Yes | **2** | Q201 has one null qty; Q202 has `lines=[]` |
| **X3** | 1 | Yes | Yes | **1** | Q301 lines valid by type yet total mismatches |
| **X4** | 2 | Yes | **No** (object) | Unnavigable | Shape error |
| **X5** | 1 | **No** | Not evaluated | Unnavigable | Malformed JSON |

Line details:

| Order | Lines and values | Declared total | State |
|---|---|---:|---|
| **Q101** | line1 qty2 × 10,000; line2 qty1 × 20,000 | **40,000** | Valid |
| **Q102** | line1 qty1 × 50,000 | **50,000** | Valid |
| **Q103** | line1 qty2 × 15,000; line2 qty1 × 10,000 | **40,000** | Valid |
| **Q201** | line1 qty=null × 30,000; line2 qty1 × 20,000 | **20,000** | One bad line |
| **Q202** | `lines=[]` | 0 | Zero items |
| **Q301** | line1 qty2 × 30,000; line2 qty1 × 40,000 | **90,000** | Total mismatch |

Assume all other order/line fields are valid, order IDs are unique, no master outage occurred, all documents arrived before cutoff, and all required rules finished.

### 24.1. Questions

1. How many raw documents, parseable documents, and navigable documents are there?
2. How many expected orders, observed orders, and unobserved orders exist?
3. Calculate parse success rate and navigable/raw rate.
4. How many orders PASS and FAIL? Calculate observed-order pass rate.
5. Calculate expected-order pass coverage.
6. How many observed lines, valid lines, and micro line field-validity rate exist?
7. Calculate macro line-valid rate across orders containing lines.
8. Why must Q202 not enter the macro line rate as 100%?
9. How many orders meet prerequisites for total checking, and how many are `TOTAL_MATCH` PASS/FAIL and `NOT_EVALUATED`?
10. Calculate total-rule evaluability coverage and conditional total pass rate.
11. Count fully PASSING raw documents and document-all-pass rate.
12. Calculate macro order-pass rate across navigable documents having orders.
13. Why can X4/X5 not be recorded as "all two/one orders PASS" or "all FAIL qty"?
14. What is the difference between `orders=[]` and `orders={}`?
15. If X5's source manifest were missing, should an exact expected coverage percentage be published?
16. Q201 has `totalAmount=20,000`, matching line 2's total; why does `TOTAL_MATCH` not PASS?
17. Sketch SQL counting observed orders without dropping malformed raw documents from raw reporting.
18. Write the formulas for micro line rate and macro by-order rate, explaining why they differ.
19. If X4 is corrected in version 2 to two valid orders, how do current KPIs change?
20. List at least 12 metadata fields needed to reproduce historical metrics and decisions.
21. Name five scenarios requiring `UNKNOWN` or `NOT_EVALUATED` rather than defaulting to PASS.
22. Propose five tests preventing **denominator inflation or denominator disappearance**.
23. If Source Y adds many documents containing one line each, how might micro/macro metrics shift?
24. When should **atomic document gates** be used vs. **per-order release**?
25. Why does internal `SUM(qty * unitPrice)` reconciliation not prove prices match invoices?

### 24.2. Answers and Calculations

**Question 1.** **5 raw**, **4 parseable** (X1–X4), **3 navigable** (X1–X3). Parse rate **4/5=80%**; navigable/raw **3/5=60%**; navigable conditional on parsed **3/4=75%**.

**Question 2.** Total expected = \(3+2+1+2+1=\boxed{9}\). Total observed = \(3+2+1=\boxed{6}\). **3 expected-order positions remain unobserved**, and individual order IDs/validities inside X4/X5 are **unknown**. Coverage \(6/9\approx66.67\%\).

**Question 3.** Parse success \(4/5=80\%\). Navigable/raw \(3/5=60\%\). Never replace 60% with conditional 75% when measuring end-to-end raw quality.

**Question 4.** Q101, Q102, Q103 PASS = **3 orders**. Q201 (`LINE_INVALID`), Q202 (`LINES_EMPTY`), Q301 (`TOTAL_MISMATCH`) = **3 FAIL orders**. Observed-order pass rate \(3/6=\boxed{50\%}\).

**Question 5.** Expected-order pass coverage \(3/9=\boxed{33.33\%}\). It differs from 50% because three expected orders remain unobserved.

**Question 6.** Lines in X1: \(2+1+2=5\); X2: \(2+0=2\); X3: 2. Total **9 line elements**, where only Q201 line 1 has null qty; **8 valid**. Micro \(8/9=\boxed{88.89\%}\).

**Question 7.** **5 orders have at least one line**: Q101, Q102, Q103, Q201, Q301. Four hit 100% line validity; Q201 hits 1/2=50%. Macro \((4\times100\%+50\%)/5=\boxed{90\%}\).

**Question 8.** Q202 has `lines=[]`, giving a line denominator of 0; \(0/0\) **has no defined ratio**. Never treat `allMatch` over an empty array as business PASS; this order raises `FAIL_LINES_EMPTY`.

**Question 9.** Q101, Q102, Q103, and Q301 have all lines type/domain-valid and valid `totalAmount`: **4 evaluable orders**. Q101/Q102/Q103 match = **3 PASS**; Q301 computes \(2\times30000+1\times40000=100000\) vs declared 90000 ⇒ **1 `TOTAL_MISMATCH`**, delta **10,000 VND**. Q201 and Q202 lack prerequisites ⇒ **2 `NOT_EVALUATED`**.

**Question 10.** Total rule coverage \(4/6=\boxed{66.67\%}\). Conditional total PASS \(3/4=\boxed{75\%}\), conditional mismatch \(1/4=\boxed{25\%}\). Never use 3/6 in place of 3/4 without stating exact metric names.

**Question 11.** Only **X1 PASSES completely**, as all three orders PASS with complete shape/manifest. Document-all-pass \(1/5=\boxed{20\%}\). X2 and X3 have child errors; X4 fails parent shape; X5 is malformed.

**Question 12.** Among three navigable documents: X1 passes \(3/3=100\%\), X2 \(0/2=0\%\), X3 \(0/1=0\%\). Macro by document \((100\%+0\%+0\%)/3=\boxed{33.33\%}\), distinct from 50% order micro.

**Question 13.** X4 has wrong-type `orders` and X5 failed parsing; child entries are **unobserved**, leaving zero evidence to run customer/qty/total rules. Report parent errors, retain manifest expectations, and mark child rules `NOT_EVALUATED/UNKNOWN` appropriately.

**Question 14.** `orders=[]` is a **genuine length-0 array** that may FAIL `minItems` while still yielding measurable counts. `orders={}` has the wrong type with no array to traverse, blocking child checks.

**Question 15.** No. Without X5's verified expected count, total expected denominator 9 is **uncertain**; report `UNKNOWN` or restrict to the manifested subset alongside manifest coverage rather than presenting \(6/8\) as the whole source.

**Question 16.** Q201 has null qty on line 1; summing line 2 does not verify the total of the **entire order**. The total rule outcome is **`NOT_EVALUATED`**, while the line qty rule is **`FAIL`**.

**Question 17.** Sketch:

~~~sql
WITH observed_orders AS (
    SELECT d.raw_id,
           COUNT(o.value) AS observed
    FROM raw_documents d
    LEFT JOIN LATERAL jsonb_array_elements(
       CASE WHEN jsonb_typeof(d.doc->'orders')='array'
            THEN d.doc->'orders'
            ELSE '[]'::jsonb END
    ) AS o(value) ON TRUE
    GROUP BY d.raw_id
)
SELECT d.raw_id,d.parse_status,
       d.expected_orders,
       CASE WHEN d.parse_status='PARSED'
             AND jsonb_typeof(d.doc->'orders')='array'
            THEN x.observed ELSE NULL END AS observed_orders
FROM raw_documents d
LEFT JOIN observed_orders x
  ON x.raw_id=d.raw_id;
~~~

This is a **sketch referencing `raw_documents`**; full SQL on demo tables is in Sections 10–15. `parse_status` must originate from the parser/evaluation rather than treating JSON literal `null` (`doc IS NULL`) as a parse failure.

**Question 18.** Micro \(\sum validLines/\sum observedLines=8/9\). Macro by order \(avg(validLines(o)/observedLines(o))\) across five nonempty orders \(=90\%\). Micro weights by line volume, macro weights each order equally.

**Question 19.** If X4/v2 introduces two valid observed orders that both PASS, selecting canonical current versions raises observed from 6 to **8**, coverage from `6/9` to **`8/9≈88.89%`**, passed orders from 3 to **5**, and observed-order PASS from `3/6` to **`5/8=62.5%`**. Keep X4/v1 in history without summing v1 and v2 concurrently in current denominators.

**Question 20.** Examples: `source_system`, `tenant_id`, `raw_id`, `source_event_id`, `documentId`, `documentVersion`, `raw_payload_hash`, `source_manifest_version`, `expected_orders`, `parsed_count`, `observed_orders`, `schema_version`, `rule_policy_version`, `evaluation_run_id`, `evaluation_as_of`, `entity_grain`, `entity_path`, `rule_id`, `outcome`, `reason`, `reference_snapshot_id`, `approval`, `publish_generation`, `supersedes_version`, `downstream_ack`.

**Question 21.** Examples: malformed JSON leaving child rules `NOT_EVALUATED`; `orders` not an array; `lines=[]` leaving total `NOT_EVALUATED`; bad `qty` type leaving total `NOT_EVALUATED`; unavailable reference master leaving accuracy `UNKNOWN`; validation timeout leaving evaluation `UNKNOWN`; unclosed source window leaving completeness `PENDING/UNKNOWN`.

**Question 22.** Suggestions: assert malformed docs still increment `raw_count`; wrong-type parents never map to length-0 arrays; inner joins never drop empty-line orders; duplicate deliveries never multiply logical orders; current reports never double-count document v1 and v2; line-grain `GROUP BY` never uses `COUNT(*)` as order denominator; verify golden 5/4/3/9/6/9 counts.

**Question 23.** A new source emitting many single-line documents shifts **document, order, and line** weights unevenly. Micro weights by line count while order/source macro weights entities evenly. Compare cohorts separately and retain numerators/denominators instead of blended percentages.

**Question 24.** Use **atomic document gates** when all orders must stay consistent and publish together. Use **per-order release** when business allows independent order publication, quarantines broken orders, and transparently discloses partial/missing document coverage, idempotency, and lineage.

**Question 25.** Summing line amounts proves **internal arithmetic consistency only**; proving accuracy requires verifying prices/quantities against invoices, price history, taxes, discounts, currencies, as-of references, and source authority. An internally consistent sum can still derive from two wrong numbers.

## 25. Implementation Checklist

- [ ] Define **raw, document, order, line, rule, and finding grains**.
- [ ] Separate **raw arrivals** from logical business entities and versions.
- [ ] Maintain an **independent source manifest**, expected counts, and close/as-of policies.
- [ ] Retain malformed raw inputs without dropping them from denominators.
- [ ] Distinguish **parse success** from **parent navigability**.
- [ ] Distinguish **`NULL` (unnavigable)** from **genuinely empty arrays**.
- [ ] Expand JSON arrays safely using **`WITH ORDINALITY`**.
- [ ] Preserve **`order_index` and `line_index`** even when logical keys are missing/duplicated.
- [ ] Ensure **line-grain** counts are never used as document/order denominators.
- [ ] Enforce **`nonempty/minItems`** checks before `ALL` gates.
- [ ] Validate per-item types/ranges and uniqueness within proper scope.
- [ ] Use exact **`NUMERIC`/`BigInteger`** arithmetic, never `double`, for money.
- [ ] Evaluate totals only when all rule dependencies are satisfied.
- [ ] Persist **`UNKNOWN/NOT_EVALUATED/NOT_APPLICABLE`** transparently.
- [ ] Compute and name **conditional quality vs. observation coverage** separately.
- [ ] Specify **micro/macro/weighted averages** alongside sample sizes.
- [ ] Report **document-all-pass** separately from line/order pass rates.
- [ ] Segment KPIs by source, tenant, schema, policy, and time.
- [ ] Check references as-of effective date across all required quality dimensions.
- [ ] Preserve root-cause findings without multiplying errors across hierarchy levels.
- [ ] Check duplicate object keys, `lineNo`, `orderId`, and redeliveries within their proper scopes.
- [ ] Enforce JSON byte/depth/array-cardinality limits and safe quarantine.
- [ ] Version raw inputs, manifests, evaluations, and publications.
- [ ] Support replays, late corrections, restatements, and downstream reconciliation.
- [ ] Alert on unusual drops in **parse coverage or observation coverage**.
- [ ] Test empty, missing, null, malformed, duplicate, and correction scenarios.
- [ ] Persist numerators, denominators, and coverage reasons for every summary metric.

## 26. Key Takeaways

- Because one document contains multiple orders and lines, **document count, order count, line count, and finding count** each inhabit a different grain.
- **Unobserved** does not mean data does not exist or every child failed; maintain manifests and explicit `NOT_EVALUATED` states.
- **6 raw → 5 parsed → 4 navigable → 9 observed orders → 12 observed lines** form distinct populations governed by separate rules.
- The running example yields **4/9 observed orders PASS**, **11/12 observed lines valid**, yet only **1/6 raw documents passing completely**.
- When the manifest expects **12 orders**, observation coverage is **9/12** while expected-order PASS coverage is **4/12**.
- **7/9 orders** satisfy total-rule prerequisites with **6/7** matching totals; never score O202's total when `qty` is null.
- **Micro line rate 91.67%** and **macro by-order 93.75%** answer different questions; document weights rather than blending them.
- Empty arrays need **`minItems` guards**: `ALL` over an empty set is logically true yet fails business rules.
- Duplicate **JSON keys, `lineNo`, `orderId`, and message deliveries** are four distinct problems.
- **One root finding** can fail multiple parent statuses yet must not be counted as multiple root causes.
- **Current metrics** read active canonical versions only; correction history relies on evaluation versions and as-of timestamps.
- Only **coverage + conditional quality + sample size + severity** support sound conclusions; reporting one high PASS rate alone masks unevaluated data.

In **DATA_QUALITY**, measuring metrics across multi-object documents means **defining populations and evidenced sets cleanly** before writing any division. When pipelines preserve raw inputs, extract each grain without losing parents, compute named-denominator ratios, separate rule dependencies, and version everything, organizations measure **completeness, validity, accuracy, consistency, uniqueness, and timeliness** in hierarchical data without artificially inflating metrics via dropped arrays, type mistakes, or misweighted averages.
