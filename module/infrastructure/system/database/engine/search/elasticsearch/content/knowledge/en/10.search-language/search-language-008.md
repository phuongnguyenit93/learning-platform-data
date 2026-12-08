# Designing a Tokenization Test Suite for Vietnamese and Mixed-Content Data

## 1. Why Test Tokenization Before Deploying Search?

An e-commerce application has product titles like **“Điện thoại Samsung Galaxy S24 5G”**, **“Cà phê rang xay 500g”**, and **“Tai nghe Bluetooth chống ồn ANC”**. Users may enter `dien thoai`, `điện thoại`, `Galaxy S24`, `500 g`, or even emoji and SKUs. If a tokenizer or token filter handles diacritics, whitespace, special characters, or casing differently from expectations, a `match` query can miss valid results or return floods of irrelevant ones.

Elasticsearch builds inverted index terms via **Lucene**. Text analysis runs through **character filter → tokenizer → token filter**, turning a single input string into multiple tokens. A tokenization test suite must answer verifiable questions:

- Where is text split, which tokens are kept, and which are dropped?
- After lowercasing or folding, are accented and unaccented spellings genuinely treated as equivalent?
- What order, positions (`position`), and offsets (`start_offset`, `end_offset`) do tokens have?
- How are Vietnamese compound words like `học máy`, `điện thoại`, and `bất động sản` handled?
- Do mixed strings containing Vietnamese, English, SKUs, numbers, punctuation, URLs, emails, hashtags, emoji, and CJK still search accurately?
- When upgrading Elasticsearch/Lucene, changing analyzers, or swapping plugins, which results are allowed to change and which must stay stable?

This lesson belongs to the **Search Language** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module: a practical track spanning mappings, analyzers, Query DSL, and relevance scoring through aggregations, vector search, shard monitoring, performance, and Java/Spring Data Elasticsearch integration. **The objective is to design a repeatable test suite**, not to claim a single universal analyzer is optimal for all Vietnamese text.

### Required Outputs of the Test Suite

1. **A fixture suite** recording input, data category, language, expectations, and severity.
2. **Analyzer specifications** pinned in version control alongside mappings/index templates.
3. **Golden tests** comparing ordered token lists, plus positions and offsets when appropriate.
4. **Invariant tests** (*invariant/metamorphic tests*) across variations of the same query.
5. **Integration tests** (index → refresh → search) proving tokens actually make queries work.
6. **Regression reports** classifying intentional changes, quality regressions, and version differences.

## 2. Three Concepts That Must Be Distinguished

| Concept | Meaning | Example |
|---|---|---|
| **Tokenization** | Rules splitting text into tokens | Splitting `Cà phê sữa` into units per tokenizer |
| **Token normalization** | Transforming already-split tokens | `CÀ` → `cà`; `cà` → `ca` under appropriate folding |
| **Linguistic word segmentation** | Identifying boundaries of **meaningful words** in a language | `học máy` may need treatment as one lexical unit in some strategies |

The `standard` tokenizer relies on Unicode text segmentation rules. It works well across many languages, yet **does not guarantee Vietnamese compound word segmentation like a dedicated segmenter**. The `whitespace` tokenizer splits on whitespace: predictable, but absolutely not equivalent to understanding compound words or smart punctuation handling. <sup>[Elastic Docs: Standard tokenizer](https://www.elastic.co/docs/reference/text-analysis/analysis-standard-tokenizer)</sup>

Example sentence:

~~~text
Input: "Học máy trên Elasticsearch"

whitespace tokenizer + lowercase:
  ["học", "máy", "trên", "elasticsearch"]

A dictionary-backed linguistic segmentation strategy:
  may treat "học máy" as one semantic unit,
  though exact token representation depends on the segmenter.
~~~

**Do not author golden expected tokens for an unspecified Vietnamese tokenizer.** First choose the exact analyzer/plugin, configuration, and version, run `_analyze`, review results on real data, and only then approve snapshots. Outputs can vary across libraries, Unicode versions, and compound-word algorithms.

### 2.1. Fields to Compare

The Elasticsearch Analyze API returns tokens with metadata:

~~~json
{
  "tokens": [
    {
      "token": "học",
      "start_offset": 0,
      "end_offset": 3,
      "type": "<ALPHANUM>",
      "position": 0
    },
    {
      "token": "máy",
      "start_offset": 4,
      "end_offset": 7,
      "type": "<ALPHANUM>",
      "position": 1
    }
  ]
}
~~~

This is an **illustrative example for input `Học máy` using a whitespace tokenizer followed by lowercase**. With other analyzers/plugins, `type`, offsets, and positions may differ.

What to compare:

- **`token`**: the value normalized by the analyzer.
- **`position`**: position used by phrase/proximity queries; multiple tokens at the same position can represent variants/synonyms.
- **`start_offset`, `end_offset`**: token character offsets per engine convention; pay attention to Unicode encoding and char filters.
- **`type`**: token type assigned by the tokenizer; snapshot only when meaningful to your system.
- **`positionLength`** or other token attributes: useful for synonym graphs and multi-position tokens, though presence depends on analyzer and API.

**Preserve token order.** Never sort token arrays before comparing: reversed token order breaks phrase queries while still passing set-only comparisons.

## 3. Test Matrix for Vietnamese and Mixed Content

Inputs should come from two sources:

1. **Synthetic fixtures**: crafted inputs containing no personal data, deliberately isolating one technical phenomenon.
2. **Anonymized production-like samples**: query failures, category names, terminology, and realistic distributions; strip all sensitive information and comply with data retention policies.

Every category needs **positive tests**, **negative tests**, and *boundary cases*, rather than a handful of simple Vietnamese phrases.

### 3.1. Vietnamese Test Group

| ID | Sample input | Phenomenon under test | Expected requirement form |
|---|---|---|---|
| VI-01 | `Học máy và trí tuệ nhân tạo` | Multi-syllable compound words | Record token boundaries and positions for the chosen analyzer |
| VI-02 | `Cà phê sữa đá` | Vietnamese diacritics | Accented/unaccented behavior must follow approved policy |
| VI-03 | `CÀ PHÊ SỮA ĐÁ` | Uppercase | Lowercasing analyzer must match VI-02 tokens |
| VI-04 | `Ca phe sua da` | Unaccented query | Folded analyzer aids recall while measuring false positives |
| VI-05 | `Đà Nẵng`, `Da Nang` | Letter **đ** and diacritics | Test explicitly; do not assume ASCII folding handles all chars |
| VI-06 | `ma`, `má`, `mà`, `mã`, `mạ` | Meaning shifts by tone mark | In diacritic-preserving fields, key forms must not collide accidentally |
| VI-07 | `quốc gia`, `quốc gia` | Unicode NFC and combining marks | Analyze equivalence/differences and offsets |
| VI-08 | `TP.HCM`, `TP HCM`, `TP-HCM` | Dots/hyphens, abbreviations | Define clearly which variants must match |
| VI-09 | `bất động sản` | Compound word boundaries | Do not assume whitespace tokenizer treats `bất động sản` as one word |
| VI-10 | `điện-thoại`, `điện thoại` | Hyphenated syllables | Compare tokenization and phrase queries |
| VI-11 | Empty string, whitespace only | Zero tokens | Must not error in client/system; empty queries handled cleanly |
| VI-12 | Multiple spaces, tabs, newlines | Whitespace variants | Must not emit empty tokens outside policy |
| VI-13 | `cà phê` + invisible/zero-width chars | Invisible characters, dirty input | Flag or normalize per policy rather than silently failing |
| VI-14 | Very long words, thousands of repeated chars | Token length and limits | No resource exhaustion; test limits and reasonable payloads |

**Combining Unicode case:** use JSON escapes to express encoding differences clearly. For instance, precomposed `"quốc"` and `"quo\u0302\u0301c"` can look identical in an editor yet differ in code points. Evaluate only via explicit byte/Unicode comparisons; never type a string manually assuming it is NFC or NFD.

### 3.2. Mixed-Language and Structured Data Group

| ID | Sample input | Risk | Test requirement |
|---|---|---|---|
| MIX-01 | `Tai nghe Bluetooth ANC` | Vietnamese + English + acronym | Do not drop `bluetooth`, `anc` when searchable |
| MIX-02 | `Samsung Galaxy S24 Ultra 5G` | Brand/model/numbers | `S24` and `5G` remain searchable as expected |
| MIX-03 | `SKU-000123` | Hyphens, leading zeros | **Exact `keyword` field** preserves verbatim value |
| MIX-04 | `Wi-Fi 6E, USB-C, RTX 4070` | Technical notation | Check segmentation; do not guess hyphen splitting |
| MIX-05 | `iphone15`, `iPhone 15` | CamelCase / joined digits | Define expected equivalence if product requires it |
| MIX-06 | `C++`, `C#`, `Node.js` | Meaningful `+`, `#`, `.` | Ensure the three technologies are not conflated in search |
| MIX-07 | `user+test@example.com` | Email | Use `keyword` for exact lookup; never store real emails in fixtures |
| MIX-08 | `https://example.test/a-b` | URL path | URL search and exact lookup are separate use cases |
| MIX-09 | `#Sale2026 @ShopABC` | Hashtag/mention | Decide whether `#`/`@` should be kept or stripped |
| MIX-10 | `iphone 📱 5G 🚀` | Emoji and supplementary code points | Verify no errors; track UTF-16 positions/offsets if needed |
| MIX-11 | `Điện thoại 日本語 中国语` | Mixed-script/CJK | Do not assume `standard` tokenizer deeply segments CJK |
| MIX-12 | `cafe & trà sữa 50%` | Punctuation, symbols | Document intentionally kept vs. dropped tokens |
| MIX-13 | `abc_def`, `abc-def` | Underscore/hyphen | Verify exact lookup vs. tokenization |
| MIX-14 | `Apple`, `apple`, `APPLE` | Common word vs. brand name | Lowercasing helps general text, but check exact SKU/brand needs |
| MIX-15 | `<b>Hà Nội</b>` | HTML markup | Expect tag stripping only if `html_strip` is configured |
| MIX-16 | `nghỉ phép, NOT available` | Negation/bilingual terms | Stop/stem filters must not invert negation meaning |
| MIX-17 | Multi-value text array | Position gap across values | Verify phrases do not bridge end/start of adjacent array items |
| MIX-18 | JSON string with backslashes, quotes, `/` | Escaping | Build requests with a JSON serializer, not raw concatenation |

Not all groups require **hardcoded exact tokens**. Complex Unicode, emoji, and CJK cases should have **baselines captured on the exact analyzer/version**, then manually reviewed before entering the golden set.

## 4. Fixture Structure Design and Approval Rules

A test case should capture both **semantics** and **technical assertions**. Language-agnostic example structure:

~~~yaml
id: VI-02
group: vietnamese_accents
analyzer: vi_ws_fold
input: "Cà phê sữa đá"
expected:
  tokens: ["ca", "phe", "sua", "da"]
  assert_order: true
  assert_positions: false
  assert_offsets: false
quality:
  expected_queries: ["Ca phe sua da"]
  must_not_match: []
severity: high
rationale: "Whitespace tokenizer + lowercase + asciifolding; tests folding, not compound word segmentation."
~~~

**This is an illustrative fixture**, not an instruction to create files outside authorized paths. In real test repositories, teams store YAML/JSON manifests and suites in designated directories. In the lab below, we run commands directly without creating local files.

### 4.1. Tiering Expected Results

| Test tier | Target | How to compare | Stability |
|---|---|---|---|
| **L0 — Smoke** | `_analyze` returns HTTP 200 without config errors | Schema, field presence, token array | High |
| **L1 — Exact tokens** | Simple pipelines with frozen configs | **Ordered** `tokens[*].token` array | High when analyzer is fixed |
| **L2 — Token graph** | Stop/synonym/phrase/position | `token`, `position`, `positionLength`; offsets if strictly needed | Depends on tokenizer/version |
| **L3 — Search semantics** | `match`, `match_phrase`, `term` | Required/forbidden IDs in hits; never lock scores alone | Depends on mapping and corpus |
| **L4 — Relevance** | Real product search | Precision@k, Recall@k, NDCG, MRR | Requires golden labels |
| **L5 — Performance** | Bulk ingest, query load | p95/p99 latency, throughput, index size | Environment-dependent; avoid exact equality |

Do not snapshot the entire `_analyze?explain=true` JSON response as an immutable contract; internal detail structures can vary across versions. Normalize only the fields you genuinely need to assert.

### 4.2. Fixture Lifecycle

A sound lifecycle:

~~~mermaid
flowchart LR
    A["Search bug report / new edge case"] --> B["Write fixture + business expectation"]
    B --> C["Run _analyze on target configuration"]
    C --> D["Compare against current snapshot"]
    D --> E{"Any change?"}
    E -->|No| F["PASS"]
    E -->|Yes| G["Review token & search behavior changes"]
    G --> H{"Approved?"}
    H -->|Yes| I["Update golden with rationale and version"]
    H -->|No| J["FAIL and fix analyzer/mapping"]
~~~

**Rule:** output changes caused by version upgrades **must never be blindly resolved via “accept all snapshots”**. Reviewers must inspect affected high-value queries, especially accented/unaccented Vietnamese, compound words, proper nouns, SKUs, and domain terms.

## 5. Selecting Baseline and Candidate Analyzers

Meaningful testing compares a **baseline** against a **candidate**.

- **`standard`**: baseline built on Unicode text segmentation. Do not treat it as a complete Vietnamese lexical solution.
- **`whitespace + lowercase`**: simple, predictable model ideal for verifying basic lowercasing behavior.
- **`whitespace + lowercase + asciifolding`**: simple model isolating accent-insensitive matching; **does not segment compound words**.
- **Dedicated Vietnamese analyzer** (if a vetted plugin/solution exists): candidate to benchmark on word boundaries, dictionaries, brands, and domain corpora.
- **ICU analysis plugin** (if supported by environment): handles Unicode and several Asian languages well, **does not guarantee complete Vietnamese word segmentation**. Verify installation, version compatibility, and deployment support.
- **`keyword` / normalizer**: for codes, labels, and atomic values; never substitute a full-text analyzer.

Elastic documentation describes the ICU tokenizer and folding while warning that ICU upgrades can alter Unicode outputs. This is one reason to run **version-aware regression tests** rather than relying on memory. See [ICU analysis plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu) and [ICU tokenizer](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-tokenizer).

### 5.1. Do Not Blindly Attach English Stop Words and Stemmers to Vietnamese

A `lowercase → asciifolding → english_stop → english_stem` pipeline built for English fails on Vietnamese segmentation. It can strip meaningful tokens or produce nonsensical stems in Vietnamese. For mixed-language data, pick analyzers by **field/language** or use multi-fields to retain both exact and expanded paths.

### 5.2. Handling Unicode and Character Positions

- **NFC/NFD:** accented characters can be encoded as single precomposed code points or base + combining mark sequences.
- **UTF-8 bytes differ from characters:** byte `length` of a Unicode string does not equal visible character count.
- **Lucene offsets** measure UTF-16 character units along the token stream; supplementary emoji outside the BMP occupy **two code units**.
- **Zero-width joiners, variation selectors, and bidi controls** can alter tokenization or rendering subtly.
- When **character filters** are present, offsets are adjusted to map back to the original string per Lucene mechanics.

Therefore, when asserting offsets, document the **encoding, JDK/Lucene version, and input construction**. Start with tokens + positions; assert offsets only when highlighting or annotations genuinely depend on them.

## 6. Lab: Creating a Test Index with Explicit Mapping

This lab uses **Bash, curl**, and optionally **jq** for reading/comparing JSON. Equivalent Kibana Dev Tools commands work as well. Never run against production indices or real PII data.

### 6.1. Connection Setup

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_search_language_008"
~~~

`ES_URL` is your Elasticsearch HTTPS endpoint; `ES_API_KEY` is a placeholder. Never commit secrets, embed keys in URLs, or print logs containing `Authorization`. If an index with that name already exists, **do not delete or overwrite it**; pick a distinct lab name you control.

### 6.2. Creating an Index with Subfields for Comparison

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "analysis": {
        "analyzer": {
          "vi_ws_lower": {
            "type": "custom",
            "tokenizer": "whitespace",
            "filter": ["lowercase"]
          },
          "vi_ws_fold": {
            "type": "custom",
            "tokenizer": "whitespace",
            "filter": ["lowercase", "asciifolding"]
          },
          "vi_std_fold": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase", "asciifolding"]
          }
        }
      }
    },
    "mappings": {
      "properties": {
        "title": {
          "type": "text",
          "analyzer": "standard",
          "fields": {
            "ws_lower": {
              "type": "text",
              "analyzer": "vi_ws_lower"
            },
            "ws_fold": {
              "type": "text",
              "analyzer": "vi_ws_fold"
            },
            "std_fold": {
              "type": "text",
              "analyzer": "vi_std_fold"
            },
            "exact": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "sku": { "type": "keyword" },
        "lang": { "type": "keyword" },
        "category": { "type": "keyword" }
      }
    }
  }'
~~~

**Explanation:**

| Field | Analyzer / type | Used to compare |
|---|---|---|
| `title` | `standard` | Baseline Unicode tokenizer |
| `title.ws_lower` | `whitespace + lowercase` | Isolates space splitting and casing |
| `title.ws_fold` | `whitespace + lowercase + asciifolding` | Isolates unaccented matching |
| `title.std_fold` | `standard + lowercase + asciifolding` | Compares Unicode tokenizer vs. whitespace |
| `title.exact` | `keyword` | Full exact title lookup |
| `sku` | `keyword` | Preserves codes like `SKU-000123` |

**Note:** the example uses `whitespace` to establish easily verifiable assertions. It is **not a production recommendation** for Vietnamese: compound words consist of multiple space-separated syllables requiring dedicated segmentation strategies.

### 6.3. Calling the Analyze API on Each Analyzer

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "vi_ws_lower",
    "text": "CÀ phê Hà NỘI"
  }'
~~~

With the configuration above, `tokens[*].token` is expected to be:

~~~json
["cà", "phê", "hà", "nội"]
~~~

Switching to the folding analyzer:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "vi_ws_fold",
    "text": "CÀ phê Hà NỘI"
  }'
~~~

Expected tokens:

~~~json
["ca", "phe", "ha", "noi"]
~~~

These are **expected results based on the declared pipeline**, to be verified against live Elasticsearch in your lab rather than treated as recorded runs from a learner cluster.

### 6.4. Comparing `standard` and `whitespace` on Punctuation

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "vi_ws_lower",
    "text": "Wi-Fi 6E, USB-C"
  }'

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "vi_std_fold",
    "text": "Wi-Fi 6E, USB-C"
  }'
~~~

With `whitespace`, tokens retain attached punctuation between spaces, e.g., `wi-fi`, `6e,`, `usb-c`. With `standard`, punctuation boundaries follow Unicode rules; **record actual outputs directly** rather than relying on guesses across Lucene versions.

### 6.5. Comparing NFC/NFD and `đ`

~~~bash
# Precomposed Unicode, e.g., "Cà phê"
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"analyzer":"vi_ws_fold","text":"Cà phê"}'

# String with combining marks, written via JSON escapes
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"analyzer":"vi_ws_fold","text":"Ca\u0300 phe\u0302"}'

# Test đ explicitly instead of assuming equivalence with d
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"analyzer":"vi_ws_fold","text":"Đà Nẵng / Da Nang"}'
~~~

Inspect `tokens[*].token`, `position`, `start_offset`, and `end_offset` specifically. For Vietnamese, diacritics and proper nouns have **semantic consequences**, so never approve any diacritic-stripping equivalence without testing false positives.

### 6.6. Inspecting Processing Stages with `explain`

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "vi_std_fold",
    "text": "Điện thoại S24 5G",
    "explain": true
  }'
~~~

With `explain=true`, the response includes **`detail`** showing intermediate tokens per tokenizer and token filter. This is valuable when diagnosing where a token vanished, **but never lock the entire `detail` schema as a CI contract**, as internal metadata can change across versions. <sup>[Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze)</sup>

## 7. Automated Golden Tests with Bash, curl, and jq

To build a small repeatable smoke/regression suite, ensure `jq` is available on the runner. Execute after creating `lab_search_language_008` per Section 6.

### 7.1. Ordered Token Assertion Function

~~~bash
set -euo pipefail

check_tokens() {
  local case_id="$1"
  local analyzer="$2"
  local input="$3"
  local expected="$4"
  local request response actual

  # jq handles JSON escaping safely; avoid raw string concatenation.
  request="$(jq -cn \
    --arg analyzer "$analyzer" \
    --arg value "$input" \
    '{analyzer:$analyzer,text:$value}')"

  response="$(curl --fail-with-body --silent --show-error \
    -X POST "$ES_URL/$INDEX/_analyze" \
    -H "Authorization: ApiKey $ES_API_KEY" \
    -H "Content-Type: application/json" \
    --data-binary "$request")"

  actual="$(printf '%s' "$response" \
    | jq -ce '[.tokens[].token]')"

  if [ "$actual" = "$expected" ]; then
    printf 'PASS %-8s %s\n' "$case_id" "$actual"
  else
    printf 'FAIL %-8s\n  expected: %s\n  actual:   %s\n' \
      "$case_id" "$expected" "$actual" >&2
    return 1
  fi
}

check_tokens \
  "VI-01" "vi_ws_lower" "CÀ phê Hà NỘI" \
  '["cà","phê","hà","nội"]'

check_tokens \
  "VI-02" "vi_ws_fold" "CÀ phê Hà NỘI" \
  '["ca","phe","ha","noi"]'

check_tokens \
  "MIX-01" "vi_ws_lower" "Wi-Fi iPhone15 5G" \
  '["wi-fi","iphone15","5g"]'

check_tokens \
  "BOUND-01" "vi_ws_lower" "" \
  '[]'
~~~

**Suite characteristics:**

- Passes inputs via `jq --arg` for safe JSON escaping.
- Compares **ordered token arrays**, never converting to sets.
- HTTP 4xx/5xx fails curl; malformed JSON fails jq.
- A failing test aborts the script under `set -e` in this invocation.
- Every case has an ID linking to tickets/fixtures for regression tracking.

**Limitations:** this snippet does not yet assert `position` and `offset`; it performs **L1 exact-token tests**. Add L2 assertions for phrase/highlighting requirements. Expectations above reflect the declared `whitespace` + filter pipeline; do not reuse them verbatim for a different Vietnamese analyzer.

### 7.2. Selective Position and Offset Verification

A handy `jq` expression:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"analyzer":"vi_ws_lower","text":"Học máy"}' \
| jq -c '[.tokens[] | {
    token,
    position,
    start_offset,
    end_offset
  }]'
~~~

When inspecting positions, keep in mind:

- **Stop** token filters can create position gaps.
- **Synonym graphs** can emit multiple tokens at one position or tokens with `positionLength != 1`.
- Analyzers like shingle/n-gram multiply token counts.
- Offsets are technical indices for highlighting, **not UTF-8 byte offsets**.

Never synthesize fixture offsets by counting string lengths in JavaScript or Python under a different rule unless Unicode conventions are explicitly verified.

### 7.3. Running Full Suites and Aggregating Results

In real CI, upgrade the runner to record `case_id`, `analyzer_version`, `expected`, `actual`, and `status`, while **running all cases and exiting non-zero if any FAIL**. Never log API keys or requests containing user data.

A minimal contract:

~~~json
{
  "suite": "vi-mixed-tokenization",
  "analyzer_config_version": "1.0.0",
  "engine": "Elasticsearch",
  "cases": [
    {
      "id": "VI-02",
      "analyzer": "vi_ws_fold",
      "input": "CÀ phê Hà NỘI",
      "expected_tokens": ["ca", "phe", "ha", "noi"],
      "severity": "high"
    },
    {
      "id": "MIX-01",
      "analyzer": "vi_ws_lower",
      "input": "Wi-Fi iPhone15 5G",
      "expected_tokens": ["wi-fi", "iphone15", "5g"],
      "severity": "medium"
    }
  ]
}
~~~

Once your system adopts a dedicated Vietnamese analyzer, add word-boundary fixtures for `học máy`, `điện thoại`, and `bất động sản` after confirming that analyzer's **canonical token representation**. Keep negative cases that **must not merge** to guard against over-segmentation.

## 8. Integration Testing: Right Tokens Alone Do Not Guarantee Right Search

`_analyze` shows which tokens an analyzer emits. It **does not prove** `match`, `match_phrase`, `term`, and relevance work properly. You must also test against indexed documents.

### 8.1. Indexing a Small Corpus

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p1?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Cà phê sữa đá",
    "sku": "CP-0001",
    "category": "beverage",
    "lang": "vi"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p2?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Ca phe sua da",
    "sku": "CP-0002",
    "category": "beverage",
    "lang": "vi"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p3?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Tai nghe Bluetooth 5G",
    "sku": "TN-0003",
    "category": "electronics",
    "lang": "mixed"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p4?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Cà phê rang xay",
    "sku": "CP-0004",
    "category": "beverage",
    "lang": "vi"
  }'

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

`refresh` is used here strictly for the lab so search sees new documents immediately. When measuring ingest performance, avoid forcing refreshes per document.

### 8.2. Verifying Accented and Unaccented Queries

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title.ws_fold": {
          "query": "ca phe sua da",
          "operator": "and"
        }
      }
    },
    "_source": ["title", "sku"],
    "size": 10
  }'
~~~

**Expected hits `p1` and `p2`**: under whitespace + lowercase + folding, both produce `ca`, `phe`, `sua`, `da`; `p4` lacks `sua` and `da`, so it does not match under `operator=and`. Using the default `or` allows partial matches that can obscure test failures.

Add a **negative control** on the non-folded field:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title.ws_lower": {
          "query": "ca phe sua da",
          "operator": "and"
        }
      }
    },
    "_source": ["title"],
    "size": 10
  }'
~~~

On the lab corpus, **`p2` matches while `p1` does not** on `title.ws_lower`, because accented and unaccented tokens differ. This test pair catches accidentally omitted `asciifolding` or misapplied field configurations.

### 8.3. Verifying Exact SKUs Are Not Broken by Tokenization

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {
        "sku": "CP-0001"
      }
    },
    "size": 10
  }'
~~~

Expected: only **`p1`**. Changing the term to `CP-1` must not match, since `sku` is `keyword`, preserving both hyphens and leading zeros. This check warns against **subjecting identifiers to the same full-text analyzer as titles**.

### 8.4. Verifying Phrase Search with Token Positions

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match_phrase": {
        "title.ws_fold": "ca phe sua da"
      }
    },
    "_source": ["title"],
    "size": 10
  }'
~~~

On the lab data, `p1` and `p2` are expected to match the phrase due to four consecutive tokens in order. When other analyzers include stop words or synonyms, phrase matching also depends on token positions and graphs; never extrapolate whitespace-analyzer expectations to every analyzer.

### 8.5. Checking Hit Sets Without Pinning `_score`

In a regression suite, store:

~~~json
{
  "query_id": "SEARCH-VI-01",
  "field": "title.ws_fold",
  "query": "ca phe sua da",
  "required_hit_ids": ["p1", "p2"],
  "forbidden_hit_ids": ["p3", "p4"],
  "notes": "match + operator=and; checks recall and negative control"
}
~~~

Never assert exact BM25 ranks or scores via rigid snapshots unless a test **is specifically designed for relevance**, uses a frozen corpus/index settings, and runs in the same environment. Scores shift as document counts, similarity settings, analyzers, or index statistics change.

## 9. Invariant (Metamorphic) Tests for Input Variations

Golden tokens fit known outputs. For open-ended corpora, test **expected relationships between pairs of inputs** rather than hardcoding every token upfront.

### 9.1. Case Invariance

If an analyzer includes lowercasing, two variants:

~~~text
A = "Cà phê Hà Nội"
B = "CÀ PHÊ HÀ NỘI"
~~~

should yield **the exact same lowercased term sequence** on `vi_ws_lower`, barring special linguistic or Unicode factors. Tests can compare the two token arrays directly without manual transcription.

### 9.2. Conditional Diacritic Invariance

On `vi_ws_fold`, pairs defined as equivalent by folding, such as `Cà phê` and `Ca phe`, are expected to emit identical term sequences.

However, that **does not establish a global semantic contract** that all accented/unaccented Vietnamese pairs are equivalent. Words like `ma`, `má`, `mà`, and `mã` carry distinct meanings; technically folding collapses them, so relevance benchmarks must measure the precision damage.

### 9.3. Whitespace Invariance

With the `whitespace` tokenizer, these strings typically emit identical token strings **when comparing token strings alone**:

~~~text
"Học máy"
"Học    máy"
"Học\tmáy"
"Học\nmáy"
~~~

**Offsets differ**, and multi-value fields enforce separate position-gap rules. Thus this invariant applies only to **token values**, not offsets by default.

### 9.4. Verbatim Code Invariance

On `keyword` `sku`, `CP-0001` and `CP-001` **must remain distinct** per exact lookup rules. Never apply leading-zero-stripping normalizers to identifiers unless business contracts explicitly allow it.

### 9.5. Warnings About Invalid Metamorphic Assertions

Never assert unfounded rules such as:

- “All accented and unaccented strings must match equally.”
- “All Unicode characters can be ignored.”
- “Emoji always stay single tokens.”
- “`standard` always handles `C++` and `C#` as programming languages.”
- “Stripping diacritics never hurts precision.”
- “Every Vietnamese compound word must always become one token.”

Such rules require **explicit product and analyzer specifications**. Otherwise, tests force the system toward baseless behavior.

## 10. Vietnamese Plugins, ICU, and Compatibility Testing

Elasticsearch does not ship a single universal Vietnamese analyzer that works by default across all deployment types. When linguistic word segmentation is needed, evaluate plugin/solution **availability**, Elasticsearch version compatibility, and managed-environment support.

| Option | Strengths | Risks / checks required |
|---|---|---|
| Built-in `standard` | No plugin needed; follows Unicode text segmentation | Does not fully recognize Vietnamese compound words |
| `whitespace` + filters | Predictable, good for token regression baselines | Does not split compounds; retains attached punctuation |
| ICU analysis plugin | Unicode normalization/folding, stronger support for several Asian languages | Verify installation, version, cloud support; does not guarantee full Vietnamese compound segmentation |
| Dedicated Vietnamese plugin / preprocessor | Can segment compounds and linguistic terms | Dictionaries, quality, licensing, availability, and version compatibility |
| Strict/folded multi-fields | Preserves accented query path while adding unaccented path | Increases index size, write cost; requires boost tuning |
| Exact `keyword` | Preserves SKUs, codes, labels | Unsuitable for full-text search on long titles |

If a plugin emits tokens like `hoc_may` or keeps `học` + `máy` via custom conventions, document the plugin's **vocabulary and representation rules** clearly. Never swap whitespace examples from this lesson directly into predicted plugin outputs.

### 10.1. Version Upgrades Require Re-Testing

Store alongside every test run:

~~~json
{
  "elasticsearch_version": "<version-from-cluster>",
  "lucene_version": "<version-from-cluster-if-available>",
  "analysis_plugin_versions": ["<name-and-version-if-used>"],
  "index_template_version": "search-language-v1",
  "analyzer_config_hash": "<hash-config>",
  "fixture_version": "vi-mixed-v1",
  "run_environment": "test-cluster"
}
~~~

Strings in `<...>` are **metadata placeholders**, not literal JSON sent to Elasticsearch. Changing Unicode libraries or tokenizers can change output even when analyzer names stay identical. For indices already holding documents, changing an **index-time analyzer** typically requires creating a new index and reindexing to rebuild terms; swapping an alias or search-time analyzer alone does not rewrite existing data.

### 10.2. Comparing Two Candidate Analyzers

Run the same fixture set against Analyzer A and Analyzer B, then generate a comparison report:

| Metric | Analyzer A | Analyzer B | Decision criterion |
|---|---|---|---|
| Golden tests PASS | Passing count | Passing count | Zero critical regressions |
| Accurate compound words | Expert-labeled rate | Comparable rate | Favor accuracy on target corpus |
| Diacritics variants | Recall/precision | Recall/precision | Balance false-meaning collisions |
| Exact SKU | Must preserve via `keyword` | Must preserve via `keyword` | Zero compromise on identifiers |
| Phrase queries | Pass rate | Pass rate | Check positions/offsets |
| Search p95/p99 | ms | ms | Measure on comparable dataset |
| Index size/ingest | GB, docs/s | GB, docs/s | Weigh added cost |
| Unsupported input | Errors/timeouts | Errors/timeouts | Must remain stable |

Look beyond token count: an analyzer emitting more tokens can **boost recall** while also inflating false positives, index size, and scoring complexity.

## 11. Designing Post-Tokenization Search Quality Tests

A thorough test pipeline has multiple stages:

~~~mermaid
flowchart TD
  A["L1/L2: Analyze tests"] --> B["L3: Search semantics"]
  B --> C["L4: Human-rated relevance"]
  C --> D["L5: Performance & SLO"]
  D --> E["CI gate & deployment approval"]
~~~

### 11.1. Measuring Precision, Recall, and Zero-Result Rate

On a query set with labeled relevant documents:

- **Precision@k:** within the top `k`, how many results are genuinely relevant?
- **Recall@k:** out of all labeled relevant items, how many appear in the top `k`?
- **NDCG@k/MRR:** rank-aware metrics useful when search returns multiple hits.
- **Zero-result rate:** fraction of queries returning no hits.
- **False-positive rate from folding:** queries with distinct meanings incorrectly merging after losing diacritics.

For example, `điện thoại`, `dien thoai`, `đt`, and `smartphone` may share one intent in certain contexts, yet **folding alone does not solve abbreviations or synonyms**. You need an intentional synonym/query-normalization layer and its own tests.

### 11.2. Phrase and Highlighting Tests

Phrase matching relies on **token positions**, not just token strings. Highlighting relies on **offsets** and returned field content. Therefore:

1. Pick at least 10 phrase fixtures containing spaces, punctuation, and compound words.
2. Compare token positions and `match_phrase` results.
3. For text containing emoji or Unicode combining marks, test highlighting and confirm characters are not split mid-sequence in the UI.
4. When using synonym graphs, check `positionLength` rather than flattening token graphs and assuming equivalence.
5. When segmenting Vietnamese via a plugin, test proper names, compound entities, and polysemous words.

### 11.3. Filters and Aggregations Do Not Replace Full-Text Analysis

`category`, `lang`, and `sku` are **`keyword`** fields for filtering, grouping, and sorting. Title analyzers should be evaluated with `match` or `multi_match`, never by pointing `term` at a `keyword` field to claim a Vietnamese tokenizer works well.

In vector search, embeddings and kNN operate differently. An embedding model's tokenization can **differ completely from Lucene analyzers**. This suite tests **lexical search** in Elasticsearch; never infer vector search quality from `_analyze` output.

## 12. Integrating the Suite into CI/CD and Java/Spring Deployments

### 12.1. Proposed CI Pipeline

1. **Validate configuration:** parse index settings and mappings; confirm analyzer/plugin names exist.
2. **Provision test index:** isolated name, fixed config, least-privilege credentials.
3. **Run Analyze API L0–L2:** store normalized outputs, fail fast on HTTP/schema errors.
4. **Index synthetic corpus:** fixed IDs, single refresh, run L3 search tests.
5. **Run relevance suite:** evaluate on controlled labeled set against approved baseline.
6. **Produce diff report:** case ID, input, expected/actual, regression type, engine/plugin versions.
7. **Run performance smoke:** in an appropriate environment; avoid asserting strict millisecond thresholds on noisy shared CI runners.
8. **Approve or reject:** analyzer changes affecting index-time terms require new index, reindex, alias cutover, and rollback planning.

**Deployment failure triggers:** critical tokens disappear, SKUs lose exactness, required hits drop out, Unicode/JSON errors, or relevance regressions exceed agreed thresholds. Approved changes must update fixtures with documented rationale.

### 12.2. Connecting with Java/Spring Data Elasticsearch

In Java, use the Elasticsearch Java API Client to call the Analyze API and read token lists. Each case can be modeled as:

~~~java
public record TokenCase(
    String id,
    String analyzer,
    String input,
    java.util.List<String> expectedTokens
) {}
~~~

Java/JUnit test flow (pseudocode for client invocation to stay independent of specific API versions):

~~~java
for (TokenCase c : cases) {
    // Call POST /<test-index>/_analyze via Elasticsearch Java API Client.
    // Use the JSON serializer/client supported by your runtime version.
    var actualTokens = analyzeTokens(c.analyzer(), c.input());

    // Compare ordered lists; DO NOT sort.
    org.junit.jupiter.api.Assertions.assertEquals(
        c.expectedTokens(),
        actualTokens,
        "Token regression: " + c.id()
    );
}
~~~

`analyzeTokens` is an **adapter method you implement**, not a guaranteed built-in method across every client version. In Spring Data Elasticsearch, make sure the adapter hits the live index analyzer rather than treating `String.toLowerCase()` or an unrelated Java library as the **source of truth** for Elasticsearch behavior.

If using `@Field` annotations or automatic index templates, inspect `GET /{index}/_mapping` and `GET /{index}/_settings` after deployment. Identical field names with mismatched analyzers still break golden tests; testing against the real **deployment artifact** matters more than Java compilation alone.

### 12.3. Changing Analyzers in a Live System

An index-time analyzer change is a search schema migration:

~~~text
products-v1 (current analyzer)
      |
      +--> create products-v2 (new mapping/analyzer)
      +--> reindex from authoritative source
      +--> run full token + search regression suite
      +--> compare missing/false-positive rates and p95 latency
      +--> controlled read-alias cutover
      +--> monitor with rollback plan ready
~~~

Never edit the analyzer on a `text` field holding millions of documents expecting old terms to update automatically. Upgrading word-segmentation plugins or Lucene Unicode rules may similarly warrant reindexing depending on impact.

## 13. Common Errors and Troubleshooting

| Symptom | Typical cause | Check |
|---|---|---|
| `_analyze` returns 400 | Missing analyzer/plugin or invalid settings | Inspect index settings, permissions, plugins |
| Unaccented query misses accented docs | Field lacks folding or query-time analyzer differs | Compare `_analyze` on index and search fields |
| Two distinct Vietnamese words collide | Folding removed diacritic distinctions | Golden negative tests, precision metrics |
| Phrase query fails despite identical token strings | Different positions/graphs, stop/synonym filters | Inspect `position`, `positionLength`, `match_phrase` |
| SKU drops leading zeros | Mapped as numeric or wrongly normalized | `keyword` field, test exact `term` |
| `C++`, `C#` are indistinguishable | Tokenizer stripped special symbols | Add exact field or specialized analyzer |
| Changed analyzer but old hits stay unchanged | Old terms were indexed with previous analyzer | Build new index/reindex, check mapping |
| Unicode NFC/NFD yields different output | Missing matching normalization or tokenizer changed | Check code points/char filters; snapshots |
| Emoji breaks UI offsets | Measuring UTF-8 bytes or JS code units incorrectly | Align with UTF-16/Unicode conventions |
| Plugin works in dev but fails in cloud | Version mismatch or unsupported service tier | Verify plugin availability and deployment rules |
| CI flakes on relevance scores | Corpus drift, shard counts, tie-breaking | Assert ID sets/labels instead of rigid scores |
| L1 token tests pass yet search fails | Wrong field, missing refresh, Query DSL, or filter | Inspect mapping, `_count`, `_search`, query analyzer |

### Ordered Diagnostic Steps

1. Confirm the **target index and version**.
2. Read `_settings` and `_mapping`; never guess analyzers from field names.
3. Call `_analyze` with the actual **`field`** to inspect tokens.
4. If tokens look wrong, pass `explain` to isolate the tokenizer/filter responsible.
5. If tokens are right but search fails, examine `match`, `term`, `operator`, `minimum_should_match`, phrases, filters, and refresh.
6. Check corpus, versions, and false positives using targeted test IDs.
7. Update golden snapshots only after review, documented rationale, and accepted business impact.

## 14. Security, Performance, and Suite Boundaries

- **Never put real personal data** into fixtures; emails/URLs/IDs must be synthetic.
- Never leak API keys or sensitive payloads into CI artifacts.
- Bound runtime and input sizes for fuzz/long-token tests to avoid accidental cluster overload.
- Use isolated test indices; `_analyze` can run frequently, while heavy benchmarks need dedicated quotas and environments.
- Separate **tokenization regression** from **speed benchmarking**. Token snapshots are deterministic; throughput/latency require statistical evaluation and thresholds.
- When using external plugins, audit provenance, licensing, security, and exact Elasticsearch version compatibility.
- Elasticsearch `filter_path` only trims response payloads; it is **not** an authorization mechanism.
- In multi-tenant search, routing or Query DSL filters **do not replace authorization** enforced by a trusted backend.

### 14.1. Cleaning Up the Lab Index

Only after confirming the index is `lab_search_language_008` **created by you** and holds no data you need to retain:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

`DELETE /{index}` deletes the **entire index**, not a single document. If keeping the index to compare golden baselines across upgrades, skip this command.

## 15. Self-Check Exercises

1. Why can `Học máy` yield different token counts between the whitespace tokenizer and a Vietnamese word segmenter?
2. Distinguish golden exact-token tests, invariant tests, and search integration tests; what bugs does each catch?
3. Under `vi_ws_lower`, determine the tokens of `CÀ phê Hà NỘI`. If `asciifolding` is added, how do expected tokens change?
4. Explain why sorting tokens before comparing would hide an important class of regressions.
5. Why must `đ` and NFC/NFD sequences be tested explicitly rather than testing `café` once?
6. When input contains emoji, why must offsets not be interpreted as UTF-8 byte offsets?
7. An SKU is `SP-000123`. What mapping and query guarantee `SP-123` will not match?
8. Why is `term` on `text` unsuitable for evaluating natural-language query analysis?
9. Write a fixture for `C++` and `C#`, specifying expected behavior for exact lookup vs. full-text search.
10. `_analyze` looks reasonable, yet `match_phrase` search fails: which components should you inspect?
11. Write an invariant test for `Cà phê` and `CÀ PHÊ`, then explain why the same invariance rule should not blindly apply to every accented/unaccented pair.
12. When swapping a Vietnamese word-segmentation plugin in Elasticsearch, list the regression checklist before cutting over an alias to the new index.
13. A system stores Vietnamese titles and English brand names in one field; propose two designs (multi-fields vs. language routing) and compare costs.
14. Design CI gates for token regression, query-level correctness, relevance metrics, and p95 latency. Which must fail hard, and which require statistical evaluation?
15. Explain why a tokenization test suite alone cannot prove hybrid lexical + vector search quality.

## 16. Test Suite Completion Checklist

- [ ] Fixture catalog covers accented/unaccented Vietnamese, Unicode NFC/NFD, compound words, abbreviations, punctuation, and mixed content.
- [ ] Includes positive, negative, and boundary cases; contains no real sensitive data.
- [ ] Analyzer settings, mappings, plugin versions, and engine version are pinned.
- [ ] Tokenizers, token filters, normalizers, and `text`/`keyword` fields are clearly separated.
- [ ] `_analyze` was executed against the **actual index field**, not just a similarly named analyzer.
- [ ] L1 tests assert ordered token values.
- [ ] L2 assertions cover positions/offsets/graphs where needed for phrases, synonyms, and highlighting.
- [ ] L3 index/search integration tests assert expected hit IDs and forbidden hit IDs.
- [ ] Relevance dataset measures precision/recall/NDCG for diacritic folding and word segmentation impacts.
- [ ] Indexing/search performance and multi-field overhead have been evaluated.
- [ ] Plugin/ICU support on the target deployment environment has been verified.
- [ ] Review rules require documented rationale before updating golden snapshots.
- [ ] Reindex, alias cutover, and rollback procedures exist for index-time analyzer changes.
- [ ] CI reporting hides credentials and never auto-updates failing snapshots.

## 17. Official Documentation References

- [Elasticsearch — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze): `analyzer`, `field`, `text`, `explain`, tokens, and metadata.
- [Elasticsearch — Standard tokenizer](https://www.elastic.co/docs/reference/text-analysis/analysis-standard-tokenizer): segmentation based on Unicode Text Segmentation.
- [Elasticsearch — Whitespace tokenizer](https://www.elastic.co/docs/reference/text-analysis/analysis-whitespace-tokenizer): whitespace-splitting baseline.
- [Elasticsearch — Custom analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-custom-analyzer): tokenizers, char filters, token filters, and declaration syntax.
- [Elasticsearch — ASCII folding token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-asciifolding-tokenfilter): folding rules and `preserve_original`.
- [Elasticsearch — ICU analysis plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu): extended Unicode handling and compatibility notes.
- [Elasticsearch — ICU tokenizer](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-tokenizer): Asian language support scope of the tokenizer.
- [Elasticsearch — Multi-fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/multi-fields): indexing one value through multiple analyzers.

**Remember:** a tokenization test suite for Vietnamese and mixed data is not just a list of strings printed as tokens. It requires **explicitly identified analyzers, grounded expected behavior, golden tokens/positions, negative cases, integration queries, relevance metrics, and regression governance**. Separating technical assertions from semantic decisions lets you swap analyzers or upgrade Elasticsearch while keeping search quality firmly under control.
