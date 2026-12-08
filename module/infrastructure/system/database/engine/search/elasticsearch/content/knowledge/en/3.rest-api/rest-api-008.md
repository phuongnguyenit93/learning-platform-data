# Organizing Repeatable API Scripts and Cleaning Up Test Data

## 1. Lesson Objectives

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, the REST API serves as the interface for indexing documents, manipulating mappings/analyzers, running Query DSL, verifying relevance scoring, aggregations, vector search, and administering indices or shards. When practicing or running Java/Spring Data Elasticsearch integration tests, sending requests manually one by one easily leads to skipped steps, wrong indices, incomplete assertions, or leftover data polluting subsequent exercises.

The topic **REST API — Organizing Repeatable API Scripts and Cleaning Up Test Data** shows how to turn those requests into a reproducible exercise workflow. After this lesson, learners will be able to:

1. Split a request suite into `setup → run → verify → cleanup` stages.
2. Keep connection configuration and request payloads separated from the orchestration script.
3. Send requests using `curl`, handle HTTP errors, and inspect item-level errors in the Bulk API.
4. Re-run data ingestion without accidentally creating duplicate documents.
5. Safely clean up test indices with ownership verification and explicit delete confirmation.
6. Apply the same workflow to automated tests or CI environments.

Examples use **Bash, curl, and jq** on Linux, macOS, or Windows via WSL2. Elasticsearch may run natively or in Docker; to stay consistent with the local learning setup, examples assume the REST API is at `http://127.0.0.1:9200` with basic authentication enabled. Adjust the examples if your node uses HTTPS/TLS or another authentication mechanism.

## 2. What Makes a Script Repeatable?

A **repeatable/reproducible** script must explicitly declare inputs, produce a predictable data state, assert outputs using machine-readable checks, and provide a safe cleanup path.

| Stage | Representative APIs | Purpose | Re-run requirement |
| --- | --- | --- | --- |
| `setup` | `HEAD /{index}`, `PUT /{index}`, `GET /{index}/_mapping` | Prepare index/mapping | If the exact lesson index already exists, keep it; reject indices not belonging to the lesson. |
| `run` | `POST /{index}/_bulk` | Write sample documents | Identical IDs and content yield the same final data state. |
| `verify` | `GET /{index}/_count`, `POST /{index}/_search` | Validate data and queries | Assert specific counts and contents; return a non-zero exit code on failure. |
| `cleanup` | `DELETE /{index}` | Delete lab data | Delete only indices matching prefix, marker, and confirmation; treat missing index as already clean. |

```mermaid
flowchart TD
    A["setup: create index or verify marker"] --> B["run: bulk index with fixed IDs"]
    B --> C["verify: count and search with assertions"]
    C --> D{"Cleanup confirmed?"}
    D -- "Yes" --> E["Verify marker then DELETE lab index"]
    D -- "No" --> F["Retain data for debugging"]
    E --> G["Ready for a fresh run"]
    F --> G
```

**Distinguish two kinds of repeatability:**

- *Repeatable requests:* use identical URLs, methods, payloads, and parameters; avoid relying on manual steps that can be forgotten.
- *Repeatable data state:* use fixed document IDs, deterministic mappings, and output verification. Re-sending an `index` request can increment internal `_version`/`_seq_no` even though document content and count stay unchanged; in this lesson we verify business data state.

For shared scripts, never hardcode `products`, `logs-*`, or application-owned names. The examples below operate solely on an isolated index `lab_rest_api_replay_008`.

## 3. Prerequisites and Lab Directory Structure

Prepare:

- An Elasticsearch node reachable over the REST API from your learning machine and an account authorized to create, write, read, inspect mappings, and delete the **lab index**. The `elastic` account works for local labs, whereas real applications should use least-privilege roles.
- Bash, `curl` version **7.76+** (for `--fail-with-body`), and `jq`. Verify with `bash --version`, `curl --version`, and `jq --version`.
- Password for the REST API account. Never write real passwords into Git-tracked files.

Create a directory **outside Elasticsearch's data directory**:

```text
rest-api-lab/
├── lab.sh
├── requests/
│   ├── create-index.json
│   ├── documents.ndjson
│   └── search.json
└── .secrets/
    └── elastic.netrc       # do not commit to Git
```

Inside that directory, run:

```bash
mkdir -p requests .secrets
```

Create a `.gitignore` file for your study project and add `.secrets/` to prevent pushing credentials to a repository. All request file paths in the script below are resolved relative to `lab.sh`, so execution does not depend on your current working directory.

### Configuring Credentials

Create `.secrets/elastic.netrc` in an editor:

```text
machine 127.0.0.1
  login elastic
  password REPLACE_WITH_YOUR_PASSWORD
```

On Linux/macOS/WSL2:

```bash
chmod 600 .secrets/elastic.netrc
```

`curl --netrc-file` looks up credentials by the URL's **hostname**. If you use `localhost` instead of `127.0.0.1`, update the `machine` entry accordingly. A netrc file stores a plaintext password: use it only for practice in an appropriately protected environment, never commit it, never print it to logs, and never share it. In real deployments, use a secret manager or infrastructure-provided credential mechanism.

> This lesson restricts URLs to loopback HTTP to prevent accidentally transmitting credentials over plain HTTP to remote hosts. For remote servers, use HTTPS, configure CA trust, and adjust the script's URL guard deliberately.

## 4. Declaring Requests as Independent Data Files

### 4.1. Defining Index Mapping

File `requests/create-index.json`:

```json
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "_meta": {
      "lesson": "rest-api-008",
      "purpose": "disposable-rest-api-lab"
    },
    "properties": {
      "lesson_id": { "type": "keyword" },
      "title": { "type": "text" },
      "tags": { "type": "keyword" },
      "duration_minutes": { "type": "integer" }
    }
  }
}
```

We use `keyword` for IDs/tags to enable exact filtering, `text` for titles to test full-text search, and `integer` for duration. On a single-node cluster, `number_of_replicas: 0` avoids waiting on unassigned replicas so the index becomes `green`. Production applications must configure replicas for fault tolerance.

`mappings._meta.lesson` acts as an **ownership marker identifying this exercise's data**, checked by the script before reusing or deleting the index. `_meta` is application-level metadata, not indexed like regular documents and not a replacement for Elasticsearch authorization.

### 4.2. Creating a Valid NDJSON File for the Bulk API

File `requests/documents.ndjson`:

```ndjson
{"index":{"_id":"lesson-1"}}
{"lesson_id":"lesson-1","title":"Thực hành REST API Elasticsearch","tags":["rest","api"],"duration_minutes":25}
{"index":{"_id":"lesson-2"}}
{"lesson_id":"lesson-2","title":"Truy vấn bằng Query DSL","tags":["rest","query"],"duration_minutes":30}
```

**NDJSON** consists of independent JSON lines, each `index` action paired with one document line; the file must end with a newline after the **final line**. Because the script posts to `POST /{index}/_bulk`, per-action metadata only needs `_id` without repeating `_index`.

Both documents use fixed IDs `lesson-1` and `lesson-2`. Re-running the same payload lets `index` overwrite documents by ID instead of generating random IDs, keeping total document count at two. If you want to demonstrate create-only behavior, you can use `create`, though subsequent runs would hit `409` conflicts—so `index` is chosen for this repeatable lab.

### 4.3. Separating the Verification Query from the Script

File `requests/search.json`:

```json
{
  "size": 10,
  "query": {
    "term": {
      "tags": "rest"
    }
  },
  "sort": [
    { "lesson_id": { "order": "asc" } }
  ]
}
```

Both documents carry the `rest` tag. Because `lesson_id` is mapped as `keyword`, sorting by code is deterministic; expected order is `lesson-1`, `lesson-2`. This style of assertion fits REST API verification; later advanced lessons can swap the search file for more complex Query DSL and aggregations.

## 5. Complete Orchestration Script

Create the following `lab.sh` file. The script has four subcommands: `setup`, `run`, `verify`, and `cleanup`. `set -euo pipefail` stops execution on command errors, unset variables, or failed pipelines.

```bash
#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ES_URL="${ES_URL:-http://127.0.0.1:9200}"
ES_INDEX="${ES_INDEX:-lab_rest_api_replay_008}"
NETRC_FILE="${NETRC_FILE:-$BASE_DIR/.secrets/elastic.netrc}"

die() {
  printf 'ERROR: %s\n' "$1" >&2
  exit 1
}

# This lab allows calling Elasticsearch only on loopback HTTP.
[[ "$ES_URL" =~ ^http://(127[.]0[.]0[.]1|localhost):[0-9]+$ ]] ||
  die "ES_URL must be an HTTP loopback address with an explicit port"

# Do not operate on shared or arbitrary index names.
[[ "$ES_INDEX" =~ ^lab_rest_api_[a-z0-9_-]+$ ]] ||
  die "ES_INDEX must start with lab_rest_api_ and have a valid suffix"
[[ -f "$NETRC_FILE" ]] ||
  die "NETRC_FILE not found: $NETRC_FILE"

es() {
  curl --silent --show-error --fail-with-body \
    --netrc-file "$NETRC_FILE" "$@"
}

# HEAD /{index}: 200 means exists, 404 means absent.
index_exists() {
  local http_status
  http_status="$(curl --silent --show-error \
    --output /dev/null --write-out '%{http_code}' \
    --netrc-file "$NETRC_FILE" --head "$ES_URL/$ES_INDEX")" ||
    die "Unable to connect to Elasticsearch"

  case "$http_status" in
    200) return 0 ;;
    404) return 1 ;;
    *) die "HEAD /$ES_INDEX returned HTTP $http_status" ;;
  esac
}

# Require verifying the mapping marker before reusing/deleting the index.
assert_ours() {
  local mapping
  mapping="$(es "$ES_URL/$ES_INDEX/_mapping")"
  jq -e --arg name "$ES_INDEX" \
    '.[$name].mappings._meta.lesson == "rest-api-008"' \
    <<< "$mapping" >/dev/null ||
    die "Index exists but lacks the rest-api-008 marker"
}

setup() {
  if index_exists; then
    assert_ours
    printf 'Index %s already exists with valid marker; skipping creation.\n' "$ES_INDEX"
    return
  fi

  es -X PUT "$ES_URL/$ES_INDEX" \
    -H "Content-Type: application/json" \
    --data-binary "@$BASE_DIR/requests/create-index.json" |
    jq -e '.acknowledged == true' >/dev/null
  printf 'Created index %s.\n' "$ES_INDEX"
}

run() {
  index_exists || die "Index does not exist; run setup first"
  assert_ours

  local response
  response="$(es -X POST "$ES_URL/$ES_INDEX/_bulk?refresh=wait_for" \
    -H "Content-Type: application/x-ndjson" \
    --data-binary "@$BASE_DIR/requests/documents.ndjson")" || {
    printf 'Bulk request failed; server response:\n%s\n' "$response" >&2
    return 1
  }

  # _bulk can return HTTP 200 even when individual items fail.
  if ! jq -e '.errors == false and (.items | length) == 2' \
      <<< "$response" >/dev/null; then
    printf 'Bulk API reported item errors or mismatched item count:\n' >&2
    jq '.' <<< "$response" >&2
    exit 1
  fi
  printf 'Loaded two fixed documents into %s.\n' "$ES_INDEX"
}

verify() {
  index_exists || die "No index to verify"
  assert_ours

  local count result
  count="$(es "$ES_URL/$ES_INDEX/_count" | jq -er '.count')"
  [[ "$count" == "2" ]] ||
    die "Expected 2 documents, found $count"

  result="$(es -X POST "$ES_URL/$ES_INDEX/_search" \
    -H "Content-Type: application/json" \
    --data-binary "@$BASE_DIR/requests/search.json")"
  jq -e '
    .hits.total.value == 2 and
    (.hits.hits | length) == 2 and
    .hits.hits[0]._id == "lesson-1" and
    .hits.hits[1]._id == "lesson-2"
  ' <<< "$result" >/dev/null ||
    die "Search results did not match expected data"

  printf 'PASS — count=2 and query returned expected ID order.\n'
  jq '{total: .hits.total.value, ids: [.hits.hits[]._id]}' <<< "$result"
}

cleanup() {
  [[ "${CONFIRM_DELETE:-}" == "$ES_INDEX" ]] ||
    die "CONFIRM_DELETE must be set equal to ES_INDEX to delete"

  if ! index_exists; then
    printf 'Index %s does not exist; nothing to clean up.\n' "$ES_INDEX"
    return
  fi

  assert_ours
  es -X DELETE "$ES_URL/$ES_INDEX" |
    jq -e '.acknowledged == true' >/dev/null
  printf 'Deleted test index %s.\n' "$ES_INDEX"
}

case "${1:-}" in
  setup) setup ;;
  run) run ;;
  verify) verify ;;
  cleanup) cleanup ;;
  *)
    printf 'Usage: bash lab.sh {setup|run|verify|cleanup}\n' >&2
    exit 2
    ;;
esac
```

After saving, you can run `chmod +x lab.sh` and execute `./lab.sh`, or simply run `bash lab.sh` on Linux/macOS/WSL2.

**Notable error-handling mechanisms:**

- `--fail-with-body` makes `curl` exit non-zero on HTTP 4xx/5xx while retaining Elasticsearch's error body for diagnostics. `--silent --show-error` keeps output clean for scripting.
- `index_exists` checks **HTTP status**, separating `200`, `404`, and auth errors like `401/403`. The script does not treat every access failure as “index does not exist.”
- `assert_ours` verifies index ownership via `mappings._meta.lesson` before reusing or deleting. Name prefix and marker combine as two safeguards against touching the wrong resource.
- `run` checks both `errors == false` and an item count of two. **HTTP 200 from `_bulk` does not mean every sub-operation succeeded.**
- `verify` uses `_count` and assertions on `_search`, ensuring the script exits non-zero when data state is wrong.
- `cleanup` requires `CONFIRM_DELETE` to match the **exact** index name and succeeds idempotently if the index was already removed.

This is a learning example with safety guards to reduce accidental damage. Markers and index names are not security controls: the Elasticsearch account must still be granted least-privilege permissions.

## 6. Running the Full Workflow and Observing Output

From the `rest-api-lab` directory:

```bash
# 1. Create the index with an explicit mapping
bash lab.sh setup

# 2. Load 2 documents via the Bulk API
bash lab.sh run

# 3. Verify document count and search results
bash lab.sh verify

# 4. Re-run run and verify to prove documents are not duplicated
bash lab.sh run
bash lab.sh verify

# 5. Delete only the lesson index when finished
CONFIRM_DELETE=lab_rest_api_replay_008 bash lab.sh cleanup

# 6. A second cleanup succeeds without errors or deleting extra data
CONFIRM_DELETE=lab_rest_api_replay_008 bash lab.sh cleanup
```

Expected verification output:

```json
{
  "total": 2,
  "ids": ["lesson-1", "lesson-2"]
}
```

To start a fresh cycle after cleanup, re-run `setup`, `run`, `verify`. If you manually insert extra documents into the same index, `verify` detects the count mismatch; use confirmed cleanup to reset, or choose a separate lab index name. Never weaken assertions to ignore unexpected data.

You can override the lab index via an environment variable so different exercises do not collide:

```bash
ES_INDEX=lab_rest_api_team_a bash lab.sh setup
ES_INDEX=lab_rest_api_team_a bash lab.sh run
ES_INDEX=lab_rest_api_team_a bash lab.sh verify
ES_INDEX=lab_rest_api_team_a CONFIRM_DELETE=lab_rest_api_team_a bash lab.sh cleanup
```

When switching the URL to `http://localhost:9200`, update the `machine` entry in netrc to `localhost` or point `NETRC_FILE` to another netrc file. Never embed credentials inside URLs like `http://user:password@host:9200`, as they can leak into command history and logs.

## 7. When to Reset Data vs. Simply Re-Ingest?

| Scenario | Action | Reason |
| --- | --- | --- |
| Re-running with the same two documents | `run`, `verify` | Fixed `_id`s prevent creating a third document. |
| Updating title/duration of sample documents | Edit `documents.ndjson`, run `run` and `verify` | Bulk `index` rewrites `_source` for existing IDs. |
| Incompatible mapping change on existing index | Confirmed `cleanup`, then `setup` | Many field type changes cannot be applied in place to existing fields. |
| Extra documents added manually during a run | Use a new lab index or `cleanup` → `setup` → `run` | Prevents leftover data from breaking assertions. |
| Only reading results without altering data | `verify` | No need to re-ingest documents. |
| End of lab session or CI job | `cleanup` | Frees indices, shards, and test resources. |

`DELETE /{index}` removes the **entire index** including mappings and documents; it does not just delete the two sample documents. Therefore, every lesson or CI job should use its own clearly prefixed index. To keep mappings and delete only certain documents, use `DELETE /{index}/_doc/{id}` per ID or `_delete_by_query` with controlled filters; these operations have different semantics and costs from deleting an index.

## 8. Integrating into Automated Tests or CI

For tests running against a dedicated local Elasticsearch instance on localhost, embed a run-unique identifier in the index name so concurrent jobs never write to or delete the same index:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Use CI_JOB_ID if set; otherwise fall back to current PID for illustration.
export ES_INDEX="lab_rest_api_ci_${CI_JOB_ID:-$$}"

# Ensure cleanup runs whether the job succeeds or fails.
trap 'CONFIRM_DELETE="$ES_INDEX" bash lab.sh cleanup' EXIT

bash lab.sh setup
bash lab.sh run
bash lab.sh verify
```

Each job needs a valid hostname and credentials in `NETRC_FILE`, and secrets should only be exposed to authorized jobs. A CI environment using Docker networking may require a container-name URL instead of loopback; to support that, deliberately update the URL allowlist, enforce TLS over the network, and grant scoped index privileges. Index names only need to be unique within a shared cluster; a bare PID is not unique across machines, so real CI should use a sufficiently distinct job/run identifier.

Never use `curl --insecure` to bypass certificate verification in remote environments. A trustworthy test suite catches certificate and authentication errors instead of hiding them.

### Keeping Data Around When Debugging

During manual debugging, you can run `setup`, `run`, `verify` and **skip** `cleanup`. Once investigation finishes, invoke `cleanup` with confirmation. In CI, `trap ... EXIT` guarantees cleanup even when assertions fail. If you need logs or test outputs, collect artifacts **before** cleanup runs, taking care not to write passwords or tokens into artifacts.

## 9. Common Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `curl: (7) Failed to connect` | Elasticsearch not running or wrong URL/port | Check Docker/container, `ES_URL`, and port `9200`. |
| HTTP `401` | Wrong credentials or netrc hostname mismatch | Match `machine 127.0.0.1` with URL, check netrc permissions and password. |
| HTTP `403` | Account lacks index privileges | Grant privileges scoped to lab indices; avoid expanding blindly to `*`. |
| HTTP `400` on `PUT /{index}` | Invalid JSON mapping or index settings | Inspect `create-index.json`, response body, and Elasticsearch version. |
| HTTP `200` on `_bulk` yet script fails | One or more items in `items` reported an `error` | Inspect the error output printed by the script; check mappings, types, and write permissions. |
| Bulk API parse error | Missing trailing newline, JSON array payload, or `-d` mangled newlines | Ensure valid NDJSON one JSON per line and use `--data-binary @file`. |
| `verify` reports fewer than two docs | Not all items loaded, index modified, or not yet searchable | Check `_bulk.items` and `_count`; `refresh=wait_for` waits for refresh before searching. |
| `verify` finds more than two docs | Old documents or another process sharing the index | Use an isolated index name and reset via confirmed cleanup. |
| `cleanup` refuses to delete | Wrong `CONFIRM_DELETE`, marker mismatch, or invalid index name | Check environment variables and mapping; never bypass guards on unknown resources. |
| `jq: command not found` | jq is not installed | Install jq and verify `jq --version`; avoid replacing JSON assertions with grep. |

**For quick troubleshooting**, try a read-only request with `curl --netrc-file .secrets/elastic.netrc http://127.0.0.1:9200`. When debugging scripted API calls, inspect the error body printed via `--fail-with-body` and the exit code first, then examine the index mapping and actual documents.

## 10. Practice Exercises and Evaluation Criteria

1. **Data repeatability:** run `run` five times and verify `_count` remains 2. Explain why document `_version` can increase even though document count stays unchanged.
2. **Detecting Bulk errors:** change `duration_minutes` of one document to an invalid string; execute `run`, inspect `items[].error`, then restore the file and re-run.
3. **Isolating runs:** create two indices `lab_rest_api_team_a` and `lab_rest_api_team_b`. Clean up the first index and verify the second remains intact.
4. **Cleanup safeguards:** try running `cleanup` without `CONFIRM_DELETE`, and try setting `ES_INDEX` to a name without the prefix; explain why the script refuses.
5. **Adding assertions:** add a `term` query on `tags: "query"` and verify that only document `lesson-2` appears in the result.

**Completion criteria:** request payloads are separated from the orchestration script, the workflow runs end-to-end with a few commands, outputs are verified automatically, re-ingestion does not duplicate documents, and cleanup deletes only the index created for the lesson. Learners also understand that a test index, a data volume, and a snapshot are three distinct concepts: `cleanup` deletes an index via the API; it does not delete Docker volumes or create data backups.

## 11. References

- [Elasticsearch REST APIs](https://www.elastic.co/docs/api/doc/elasticsearch/)
- [Create an index](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-create)
- [Bulk index or delete documents](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk)
- [Count documents](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-count)
- [Search](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search)
- [Delete an index](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-delete)
- [Mapping metadata field `_meta`](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-meta-field)
