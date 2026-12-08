# Building Representative Sample Data for Text, Time, and Missing Fields

Elasticsearch testing is only reliable when the dataset reflects the cases the application will encounter in production. A few identical documents with every field populated and only simple strings often fail to catch analyzer bugs, timezone mismatches, queries at time boundaries, or how Elasticsearch handles missing values.

This lesson belongs to the **Testing** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. We will build a small but intentional fixture set containing Vietnamese and English text, timestamps with different offsets, boundary points, and different field states: present with a value, absent field, null, empty string, and empty array. Afterward, we will use that same dataset to test mappings, full-text search, range queries, and `exists`.

## 1. Designing fixtures around the behaviors to verify

A fixture is controlled, prepared data so that tests can run repeatably and produce predictable results. Before creating documents, list the behaviors that tests need to prove.

| Data group | Cases to include | Bugs that can be caught |
|---|---|---|
| Text | Uppercase/lowercase, Vietnamese diacritics, punctuation, repeated words, phrases | Incorrect analyzer or full-text query |
| Time | UTC, non-UTC offset, interval start, interval end, missing date | Wrong timezone, wrong format, or wrong boundary condition |
| Optional field | Has value, undeclared, null, empty string | Confusing a missing field with an empty-valued field |
| Array | Non-empty elements and empty array | Misunderstanding array indexing behavior |
| Numeric value | Has value and undeclared | Wrong type mapping or wrong `exists` filter |

A good fixture has just enough documents so that each document represents one or more intentional scenarios. Avoid generating hundreds of random records if the goal is merely to test a time boundary or a null case. Oversized datasets make tests harder to read and make the root cause of failures harder to pinpoint.

Use fixed IDs, meaningful content, and absolute timestamps. Avoid generating dates from the current time, random strings, or per-run incrementing numbers unless the test specifically requires those factors.

## 2. Declaring an explicit mapping

The example uses an index named `testing-fixtures`. The mapping declares types for every field so test results do not depend on dynamic mapping inferred from the first document indexed.

```json
PUT /testing-fixtures
{
  "mappings": {
    "dynamic": "strict",
    "_meta": {
      "purpose": "integration-test-fixtures",
      "fixture_version": 1
    },
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "body": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "published_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "rating": {
        "type": "integer"
      },
      "tags": {
        "type": "keyword"
      },
      "optional_note": {
        "type": "keyword"
      },
      "note_state": {
        "type": "keyword"
      }
    }
  }
}
```

The fields are chosen based on testing goals:

- `title` is `text` to test full-text search. The multi-field `title.raw` is `keyword`, allowing exact-match verification across the entire title.
- `body` is `text`, used for content and phrase searches.
- `category` and `tags` are `keyword`, suitable for `term`, filters, and aggregations.
- `published_at` is `date`, accepting standard ISO date-time strings or epoch milliseconds.
- `rating` is an integer to test numeric mapping and missing-value cases.
- `optional_note` is `keyword` so that an empty string can be distinguished from an unindexed field.
- `note_state` is an auxiliary fixture field explicitly recording the expected state of `optional_note`.

`dynamic: strict` causes Elasticsearch to reject documents containing fields outside the mapping. This is useful for fixtures with a fixed structure because typos in field names are caught immediately when loading data. For applications requiring dynamic mapping, test that policy in a separate test suite.

The mapping does not declare `null_value` for `optional_note`. Therefore, null values are not replaced with a synthetic term during indexing. A later section uses this configuration to observe the default behavior of `exists`.

## 3. Creating the sample dataset

The dataset below has six documents. Each document is assigned a fixed ID and represents one or more intentional scenarios.

```json
POST /testing-fixtures/_bulk?refresh=wait_for
{"index":{"_id":"doc-001"}}
{"title":"Kiểm thử dữ liệu Elasticsearch","body":"Tập dữ liệu mẫu giúp kiểm thử tìm kiếm toàn văn và truy vấn ngày tháng.","category":"testing","published_at":"2025-01-10T09:30:00Z","rating":5,"tags":["fixture","text","date"],"optional_note":"Đã kiểm duyệt","note_state":"value"}
{"index":{"_id":"doc-002"}}
{"title":"Spring Data và Elasticsearch","body":"Spring Data Elasticsearch hỗ trợ repository và mapping document.","category":"integration","published_at":"2025-01-10T16:30:00+07:00","rating":4,"tags":["spring","integration"],"note_state":"absent"}
{"index":{"_id":"doc-003"}}
{"title":"Tìm kiếm văn bản tiếng Việt","body":"Dữ liệu có dấu, chữ hoa, dấu câu và từ lặp lại.","category":"testing","published_at":"2025-01-11T00:00:00Z","rating":3,"tags":[],"optional_note":null,"note_state":"null"}
{"index":{"_id":"doc-004"}}
{"title":"Kiểm thử biên thời gian","body":"Document nằm ngay trước thời điểm bắt đầu năm mới.","category":"boundary","published_at":"2024-12-31T23:59:59Z","rating":1,"tags":["boundary"],"optional_note":"","note_state":"empty"}
{"index":{"_id":"doc-005"}}
{"title":"Document thiếu ngày phát hành","body":"Fixture này cố ý bỏ qua published_at và rating.","category":"incomplete","tags":["missing"],"optional_note":"Chờ duyệt","note_state":"value"}
{"index":{"_id":"doc-006"}}
{"title":"Lặp từ khóa search","body":"Search search search; punctuation: search, SEARCH!","category":"text","published_at":"2025-01-10T00:00:00Z","rating":2,"tags":["text"],"optional_note":"Nội dung mẫu","note_state":"value"}
```

The Bulk API command uses two lines per document: the first line describes the action and ID, and the second line is the document payload. Each line must be a separate JSON object, and the request must end with a newline. The `refresh=wait_for` parameter waits for a refresh so the data is immediately searchable after the bulk request completes.

The first two documents have timestamps representing the exact same instant:

- `doc-001`: `2025-01-10T09:30:00Z`.
- `doc-002`: `2025-01-10T16:30:00+07:00`.

Elasticsearch normalizes these two values to the same point in time when indexing a date field. This is a useful pair for detecting timezone conversion bugs in the application.

Other documents establish clear boundaries for verification:

- `doc-004` falls before the 2025-01-10 range.
- `doc-006` falls right at the start of 2025-01-10.
- `doc-003` falls right at the start of 2025-01-11.
- `doc-005` has neither `published_at` nor `rating`.

If you re-run the fixture against an existing index, the `index` action overwrites documents with the same ID but does not automatically delete old documents removed from the fixture set. In tests, delete and recreate the index before loading data, or use a dedicated index per test run.

After loading, verify that the Bulk API response has `errors: false`. If `errors` is `true`, iterate through each element in `items` to find the failed document; a successful HTTP response does not mean every operation in the bulk request succeeded.

## 4. Testing text content

A `text` field is broken into tokens by an analyzer. Therefore, a `match` query tests searching by analyzed tokens, while `match_phrase` tests token ordering within a phrase.

Search for content related to a Vietnamese phrase:

```json
POST /testing-fixtures/_search
{
  "query": {
    "match_phrase": {
      "body": "tìm kiếm toàn văn"
    }
  },
  "_source": ["title", "body"]
}
```

With the current fixture, `doc-001` contains the exact phrase in `body`. The test can assert that this ID is in the result set. When you need to inspect a specific analyzer, view the generated tokens using the Analyze API:

```json
POST /testing-fixtures/_analyze
{
  "field": "body",
  "text": "Dữ liệu Elasticsearch, SEARCH và tìm kiếm!"
}
```

The Analyze API output shows how text is tokenized by the analyzer attached to the field. This helps distinguish issues caused by input data, mapping, or the query.

To test repeated words, letter casing, and punctuation, use `doc-006`:

```json
POST /testing-fixtures/_search
{
  "query": {
    "match": {
      "body": "SEARCH"
    }
  },
  "_source": ["title", "body"]
}
```

The default analyzer typically normalizes casing and strips punctuation. However, do not assume the default analyzer removes Vietnamese diacritics, performs stemming, or handles language-specific compound words. If the application uses a custom analyzer, synonyms, or a dedicated tokenizer, the fixture must include examples testing those exact rules.

To test exact matching on the full title, query the keyword multi-field:

```json
POST /testing-fixtures/_search
{
  "query": {
    "term": {
      "title.raw": "Kiểm thử dữ liệu Elasticsearch"
    }
  }
}
```

Do not use `term` on a `text` field for ordinary natural-language search. `term` matches indexed terms literally, whereas `match` analyzes the query text using the field's analyzer.

In assertions, verify the set of IDs or ordering according to a declared criterion. Do not lock tests to a specific `_score` value: BM25 scores depend on dataset statistics, shard configuration, and the corpus. If testing relevance, design a fixed dataset, confirm the required documents appear, and only assert ordering when ordering is a requirement of the test.

## 5. Testing time ranges and timezones

For `date` fields, Elasticsearch stores time as an internal numeric value and interprets input strings according to the mapping format. An ISO 8601 string with `Z` denotes UTC; a string with an offset like `+07:00` denotes local time along with its offset from UTC.

To retrieve documents belonging to 2025-01-10 in UTC, use a half-open interval: include the start of the day and exclude the start of the next day.

```json
POST /testing-fixtures/_search
{
  "query": {
    "range": {
      "published_at": {
        "gte": "2025-01-10T00:00:00Z",
        "lt": "2025-01-11T00:00:00Z"
      }
    }
  },
  "_source": ["title", "published_at"]
}
```

Expected results include `doc-001`, `doc-002`, and `doc-006`. Combining `gte` with `lt` expresses the `[start, end)` interval, preventing a document right at the start of the next day from appearing in two adjacent daily ranges.

To verify two strings with different offsets representing the same instant, query a one-minute window around 09:30 UTC:

```json
POST /testing-fixtures/_search
{
  "query": {
    "range": {
      "published_at": {
        "gte": "2025-01-10T09:30:00Z",
        "lt": "2025-01-10T09:31:00Z"
      }
    }
  }
}
```

Expected results include `doc-001` and `doc-002`. If the application manually shifts hours before sending the query, this test helps catch double-offset addition or subtraction bugs.

Principles when building time fixtures:

- Use ISO 8601 with `Z` or an explicit offset instead of date-time strings without a timezone.
- Fix instants in tests; do not generate data based on `now` unless specifically testing real-time behavior.
- Test values right at `gte` and right at `lt` to catch off-by-one boundary inclusion bugs.
- Use a consistent timezone convention for both data and queries, usually UTC.
- If nanosecond precision is needed, declare and test a `date_nanos` field; standard `date` fields have millisecond precision.

Queries using date math such as `now-7d` can change results depending on when they run. For repeatable tests, compute time bounds from a fixed `Clock` in the application and pass absolute timestamps into the query. If the goal is to test Elasticsearch's date math itself, anchor assertions around a controllable time reference and avoid depending on arbitrary execution times.

## 6. Distinguishing valued, missing, null, and empty fields

Four states are commonly confused in JSON data:

| Document | `optional_note` in `_source` | `note_state` | Meaning |
|---|---|---|---|
| doc-001 | "Đã kiểm duyệt" | value | Has value |
| doc-002 | Field omitted | absent | Field omitted |
| doc-003 | null | null | Field declared with null value |
| doc-004 | Empty string | empty | Empty string |
| doc-005 | "Chờ duyệt" | value | Has value, but missing date and rating |
| doc-006 | "Nội dung mẫu" | value | Has value |

With the current `keyword` mapping and no `null_value` declared, `exists` finds documents that have an indexed value for the field:

```json
POST /testing-fixtures/_search
{
  "query": {
    "exists": {
      "field": "optional_note"
    }
  },
  "_source": ["optional_note", "note_state"]
}
```

Expected results include `doc-001`, `doc-004`, `doc-005`, and `doc-006`. An empty string `""` is still a value for a `keyword` field, so `doc-004` counts as existing. `null` and omitted fields produce no indexed value, so they do not appear in the results.

Query documents that have no indexed value for `optional_note`:

```json
POST /testing-fixtures/_search
{
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "optional_note"
          }
        }
      ]
    }
  },
  "_source": ["optional_note", "note_state"]
}
```

Expected results include `doc-002` and `doc-003`. These two documents have different states in `_source`, yet `exists` does not distinguish an undeclared field from a field with value `null`. To distinguish those two states, inspect `_source` or store an auxiliary state field such as `note_state` in the fixture.

You can inspect fixture states with a `term` query on the auxiliary field:

```json
POST /testing-fixtures/_search
{
  "query": {
    "term": {
      "note_state": "null"
    }
  }
}
```

`note_state` is only metadata to help tests express scenarios. In real business data, only add a similar field if the application actually needs to store that state.

### Special cases of `exists`

The behavior of `exists` depends on the mapping and whether a value gets indexed:

- Field absent from the document: no value for `exists` to find.
- `null` value: by default produces no term to search.
- Empty array `[]`: no elements to index, so it is treated as having no value.
- Empty string on a `keyword` field: is an indexed value and is considered existing.
- Field with `null_value`: null values are replaced with the configured value at index time, so `exists` may return true.
- Value ignored due to `ignore_above` or `ignore_malformed`: may not be indexed and not found by `exists`.

For a `text` field, the analyzer determines which tokens are generated; content that produces no tokens may not be found by `match` as expected. However, whether a value produces tokens and whether `exists` considers the field present are two different questions. Verify both the Analyze API and `exists` against the application's actual mapping rather than inferring one result from the other.

If you need to test `null_value`, create a separate index with the mapping:

```json
{
  "properties": {
    "optional_note": {
      "type": "keyword",
      "null_value": "__NULL__"
    }
  }
}
```

With this mapping, a document with `optional_note: null` is indexed using the `__NULL__` sentinel, while `_source` retains the null value. Dedicate a separate index to this test so you do not alter the semantics of the base fixture. The sentinel must be a clearly agreed value that cannot collide with valid business data.

## 7. Checking missing date and numeric fields

`doc-005` intentionally omits `published_at` and `rating`. You can use `exists` to confirm these two fields are not indexed:

```json
POST /testing-fixtures/_search
{
  "query": {
    "bool": {
      "must_not": [
        { "exists": { "field": "published_at" } }
      ]
    }
  },
  "_source": ["title", "published_at", "rating"]
}
```

The expected result is `doc-005`. A similar test can be written for `rating`. This case is useful when the application uses optional fields and must distinguish a document lacking data from a document with a default value such as `0`.

Do not automatically replace missing fields with `0`, an empty string, or a default date during fixture preparation. Doing so eliminates the scenario under test and can cause tests to miss application serialization bugs.

## 8. Loading fixtures in Spring tests

If the goal is to test mapping and how Spring Data serializes objects, you can use `ElasticsearchOperations` to create the index, save fixtures, and refresh the index:

```java
@BeforeEach
void loadFixtures() {
    IndexOperations index = operations.indexOps(FixtureDocument.class);

    if (index.exists()) {
        index.delete();
    }

    index.createWithMapping();
    operations.saveAll(fixtureDocuments);
    index.refresh();
}
```

This approach suits verifying the data path through Spring Data. However, if a test needs to compare an undeclared field against a field explicitly set to `null`, inspect the actual `_source` after writing. How the serializer handles null properties can depend on the mapping converter configuration and the application's model.

For tests requiring exact control over the source JSON structure, you can load the defined NDJSON lines via the Bulk API as shown earlier. In that case, the test verifies Elasticsearch's behavior on directly submitted documents. Both approaches serve different purposes and can coexist in an integration test suite.

After loading data, refresh the index before search queries if the test does not use `refresh=wait_for`. Elasticsearch is a near-real-time system; a successful write does not guarantee the document immediately appears in search results.

## 9. Writing meaningful assertions

A fixture is only useful when the test has clear expectations. With the dataset above, you can build a result matrix like this:

| Test condition | Expected IDs |
|---|---|
| `category = testing` | doc-001, doc-003 |
| UTC date in `[2025-01-10, 2025-01-11)` | doc-001, doc-002, doc-006 |
| Instant in `[09:30Z, 09:31Z)` on 2025-01-10 | doc-001, doc-002 |
| `optional_note` exists | doc-001, doc-004, doc-005, doc-006 |
| `optional_note` does not exist according to `exists` | doc-002, doc-003 |
| `published_at` does not exist | doc-005 |
| `note_state = empty` | doc-004 |
| `note_state = null` | doc-003 |
| `note_state = absent` | doc-002 |

When writing assertions in Java, convert results into a set of IDs if ordering is not a requirement of the test. If testing sorting, declare an explicit sort and add a tie-breaker criterion to handle equal values. Do not let tests rely on Elasticsearch's default ordering.

For date ranges, always include at least one document at the exact start of the interval and one at the exact end boundary. For missing fields, always include a document with a value, a document omitting the field, and a document declaring `null`. For full-text search, create sufficiently distinct data so tests prove the analyzer and query work as intended.

## 10. Keeping fixtures stable across runs

A reliable fixture set needs a consistent initialization and cleanup workflow:

1. Create the index with a fixed mapping before loading documents.
2. Use fixed IDs and timestamp values so results are predictable.
3. Delete the old index or create a uniquely named index per test run.
4. Check `errors` in the Bulk API response.
5. Refresh the index before queries that need to see newly written data.
6. Do not let tests depend on execution order or data from other tests.
7. When modifying fixtures, update the ID matrix and corresponding expectations as well.

When running tests in parallel, do not share a fixed index among tests that delete and reload data. Each test class or test run should use its own index, or tests sharing a fixture must manage its lifecycle and prevent overwriting each other.

Do not use real-time clocks, random data, or default result ordering in assertions unless the goal is specifically to test those factors. When generated data is needed, fix the generator's seed and document the generation rules so failures can be reproduced.

## 11. Common mistakes when building sample data

| Symptom | Common cause | Resolution |
|---|---|---|
| `term` query fails to find text | Using `term` on a `text` field or mismatched keyword casing | Use `match` for full-text or `keyword` for exact matching |
| Documents shifted by several hours | Date strings missing offset or wrong timezone conversion in app | Use ISO 8601 with `Z`/offset and query in UTC |
| Range test misses boundary documents | Using `lte` for adjacent ranges or wrong end bound | Prefer half-open intervals with `gte`/`lt` |
| `exists` returns unexpected results | `null_value`, `ignore_above`, `ignore_malformed`, or field type alters indexability | Inspect mapping and document `_source` |
| Cannot distinguish `null` from missing field | Neither produces an indexed value under default mapping | Inspect `_source` or use a dedicated state field |
| Bulk response has errors despite HTTP success | One or more items rejected by mapping or validation | Check `errors` and per-item details |
| Test passes on first run, fails on subsequent runs | Old documents remain in index or fixture not cleaned up | Delete/recreate index and use fixed IDs |
| Full-text test depends on `_score` values | Corpus, shard, or relevance settings change | Assert by ID and behavior; check ordering only when required |

When a test fails, inspect in this order: actual mapping, document in `_source`, tokens from Analyze API, Bulk API response, and the sent query DSL. These steps help pinpoint whether the bug lies in the data, indexing process, or query.

## 12. Practical workflow

You can build a test fixture suite following this sequence:

1. Write down the list of scenarios to verify for text, time, and optional fields.
2. Declare an explicit mapping, especially for `text`, `keyword`, `date`, and numeric types.
3. Create documents with fixed IDs, covering normal data and boundary cases.
4. Load fixtures via Bulk API or `ElasticsearchOperations` depending on the data path under test.
5. Verify the document count and ingestion response.
6. Write queries for full-text, `term`, `range`, and `exists`.
7. Compare returned ID sets against the expected matrix.
8. Re-run the tests after deleting and recreating the index to confirm results do not depend on stale state.

Sample datasets must clarify the distinctions the application has to handle: how text tokens are analyzed, whether two timestamps with different offsets represent the same instant, whether time ranges include the exact boundary points, and whether a `null` field differs from an omitted field in `_source`. When every scenario has a representative document and concrete assertions, integration tests become easier to read, more stable, and better at catching real bugs.
