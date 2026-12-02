# Tổ chức tập lệnh gọi API có thể chạy lại và dọn dữ liệu thử nghiệm

## 1. Mục tiêu bài học

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, REST API là giao diện để lập chỉ mục document, thao tác mapping/analyzer, chạy Query DSL, kiểm tra relevance scoring, aggregation, vector search và quản trị index hoặc shard. Khi thực hành hoặc kiểm thử tích hợp Java/Spring Data Elasticsearch, việc gửi từng request thủ công dễ dẫn đến quên bước, dùng sai index, kiểm tra thiếu kết quả hay để lại dữ liệu làm ảnh hưởng bài sau.

Chủ đề **REST API — Tổ chức tập lệnh gọi API có thể chạy lại và dọn dữ liệu thử nghiệm** hướng dẫn biến các request đó thành một bài thực hành lặp lại được. Sau bài học, người học có thể:

1. Chia tập request thành các giai đoạn `setup → run → verify → cleanup`.
2. Giữ cấu hình kết nối và dữ liệu request tách khỏi tập lệnh điều phối.
3. Gửi request bằng `curl`, xử lý lỗi HTTP và kiểm tra cả lỗi theo từng item của Bulk API.
4. Chạy lại việc nạp dữ liệu mà không vô tình tạo document trùng.
5. Dọn đúng index thử nghiệm, có bước xác minh quyền sở hữu và xác nhận xóa.
6. Áp dụng quy trình tương tự vào kiểm thử tự động hoặc môi trường CI.

Ví dụ dùng **Bash, curl và jq** trên Linux, macOS hoặc Windows qua WSL2. Elasticsearch có thể chạy trực tiếp hoặc bằng Docker; để nối tiếp môi trường học tập local, giả định REST API ở `http://127.0.0.1:9200` và bật xác thực cơ bản. Các ví dụ cần được điều chỉnh nếu node dùng HTTPS/TLS hoặc cơ chế xác thực khác.

## 2. Một tập lệnh có thể chạy lại cần đáp ứng điều gì?

Một tập lệnh có tính lặp lại (**repeatable/reproducible**) phải nêu rõ đầu vào, tạo trạng thái dữ liệu có thể dự đoán, kiểm tra đầu ra bằng điều kiện máy đọc được và có đường dọn dữ liệu rõ ràng.

| Giai đoạn | API tiêu biểu | Mục đích | Yêu cầu khi chạy lại |
| --- | --- | --- | --- |
| `setup` | `HEAD /{index}`, `PUT /{index}`, `GET /{index}/_mapping` | Chuẩn bị index/mapping | Nếu index đúng bài đã tồn tại thì giữ lại; từ chối index không thuộc bài. |
| `run` | `POST /{index}/_bulk` | Ghi document mẫu | Cùng ID và nội dung thì kết quả dữ liệu cuối cùng như nhau. |
| `verify` | `GET /{index}/_count`, `POST /{index}/_search` | Xác nhận dữ liệu và truy vấn | Đánh giá qua số lượng và nội dung cụ thể, lỗi thì trả exit code khác 0. |
| `cleanup` | `DELETE /{index}` | Xóa dữ liệu bài tập | Chỉ xóa index có prefix, marker và xác nhận phù hợp; không tồn tại thì xử lý như đã dọn. |

```mermaid
flowchart TD
    A["setup: tạo index hoặc kiểm tra marker"] --> B["run: bulk index với ID cố định"]
    B --> C["verify: count và search có assertion"]
    C --> D{"Đã xác nhận cleanup?"}
    D -- "Có" --> E["Kiểm tra marker rồi DELETE index lab"]
    D -- "Chưa" --> F["Giữ lại dữ liệu để debug"]
    E --> G["Có thể bắt đầu lượt chạy mới"]
    F --> G
```

**Phân biệt hai loại lặp lại:**

- *Request lặp lại được:* dùng cùng URL, method, payload và thông số; tránh phụ thuộc thao tác thủ công bị quên.
- *Trạng thái dữ liệu lặp lại được:* dùng document ID cố định, mapping xác định và kiểm tra dữ liệu đầu ra. Gửi lại request `index` có thể làm thay đổi `_version`/`_seq_no` nội bộ dù nội dung document và số lượng không đổi; trong bài này ta xác minh trạng thái dữ liệu nghiệp vụ.

Với script dùng chung, không hard-code index là `products`, `logs-*` hoặc các tên đang được ứng dụng sử dụng. Ví dụ dưới đây chỉ thao tác index riêng `lab_rest_api_replay_008`.

## 3. Điều kiện và cấu trúc thư mục thực hành

Chuẩn bị:

- Một node Elasticsearch có thể truy cập từ máy học qua REST API và tài khoản có quyền tạo, ghi, đọc, xem mapping và xóa **index lab**. Tài khoản `elastic` có thể dùng cho bài lab cục bộ, nhưng khi ứng dụng thực tế cần dùng vai trò với quyền tối thiểu.
- Bash, `curl` phiên bản **7.76+** (để sử dụng `--fail-with-body`) và `jq`. Kiểm tra bằng `bash --version`, `curl --version`, `jq --version`.
- Mật khẩu của tài khoản REST API. Không ghi mật khẩu thật vào các file có theo dõi Git.

Tạo một thư mục **ngoài dữ liệu của Elasticsearch**:

```text
rest-api-lab/
├── lab.sh
├── requests/
│   ├── create-index.json
│   ├── documents.ndjson
│   └── search.json
└── .secrets/
    └── elastic.netrc       # không commit vào Git
```

Trong thư mục đó, chạy:

```bash
mkdir -p requests .secrets
```

Nên tạo file `.gitignore` của dự án học tập và thêm dòng `.secrets/` để tránh đẩy thông tin đăng nhập lên repository. Mọi đường dẫn file request trong script bên dưới được tính từ vị trí `lab.sh`, nên không phụ thuộc nơi người học đang đứng khi gọi script.

### Cấu hình thông tin đăng nhập

Tạo `.secrets/elastic.netrc` bằng editor:

```text
machine 127.0.0.1
  login elastic
  password THAY_BANG_MAT_KHAU_CUA_BAN
```

Trên Linux/macOS/WSL2:

```bash
chmod 600 .secrets/elastic.netrc
```

`curl --netrc-file` sẽ tìm thông tin đăng nhập theo **hostname** của URL. Nếu dùng `localhost` thay vì `127.0.0.1`, phải đổi trường `machine` tương ứng. File netrc chứa mật khẩu dạng văn bản thuần: chỉ dùng để thực hành trong môi trường bảo vệ phù hợp, không commit, không in nội dung trong log và không chia sẻ. Khi triển khai thực tế, dùng secret manager hoặc phương án cung cấp thông tin xác thực tương ứng với hạ tầng.

> Bài này giới hạn URL ở loopback HTTP để tránh vô tình gửi thông tin đăng nhập qua HTTP tới máy khác. Với server từ xa, phải dùng HTTPS, cấu hình CA và điều chỉnh ràng buộc URL trong script một cách có chủ đích.

## 4. Khai báo request thành dữ liệu độc lập

### 4.1. Định nghĩa mapping của index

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

Ta dùng `keyword` cho mã/tags để lọc chính xác, `text` cho tiêu đề để có thể thử full-text search, và `integer` cho thời lượng. Với cluster một node, cấu hình `number_of_replicas: 0` giúp không cần chờ replica phân bổ để thấy index `green`. Trong ứng dụng thực tế phải thiết kế replica theo yêu cầu chịu lỗi.

Trường `mappings._meta.lesson` là **marker nhận diện dữ liệu của bài tập**, được script kiểm tra trước khi dùng lại hoặc xóa index. `_meta` là metadata dành cho ứng dụng, không được lập chỉ mục như document thông thường và không thay thế phân quyền Elasticsearch.

### 4.2. Tạo tệp Bulk API đúng định dạng NDJSON

File `requests/documents.ndjson`:

```ndjson
{"index":{"_id":"lesson-1"}}
{"lesson_id":"lesson-1","title":"Thực hành REST API Elasticsearch","tags":["rest","api"],"duration_minutes":25}
{"index":{"_id":"lesson-2"}}
{"lesson_id":"lesson-2","title":"Truy vấn bằng Query DSL","tags":["rest","query"],"duration_minutes":30}
```

**NDJSON** gồm từng dòng JSON độc lập, mỗi thao tác `index` đi cùng một dòng document; file phải có ký tự xuống dòng sau **dòng cuối cùng**. Script gọi endpoint `POST /{index}/_bulk`, nên metadata từng thao tác chỉ cần `_id` mà không phải lặp `_index`.

Hai document dùng ID cố định `lesson-1` và `lesson-2`. Nếu gọi lại cùng payload, `index` ghi đè document theo ID thay vì sinh ID ngẫu nhiên; tổng số document vẫn là hai. Nếu muốn demo hành vi chỉ được tạo mới, có thể dùng thao tác `create` nhưng lần chạy tiếp theo sẽ gặp xung đột `409`, do đó không chọn cho bài tập chạy lại này.

### 4.3. Tách truy vấn kiểm tra khỏi script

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

Hai document đều có tag `rest`. Trường `lesson_id` thuộc kiểu `keyword` nên sắp xếp theo mã ổn định; thứ tự mong đợi là `lesson-1`, `lesson-2`. Kiểu kiểm thử này phù hợp để kiểm tra việc gọi REST API; những bài học chuyên sâu sau có thể thay file search bằng Query DSL và aggregation phức tạp hơn.

## 5. Script điều phối hoàn chỉnh

Tạo file `lab.sh` sau. Script có bốn lệnh con `setup`, `run`, `verify` và `cleanup`. Dòng `set -euo pipefail` giúp dừng khi lệnh lỗi, truy cập biến chưa khởi tạo hoặc pipeline thất bại.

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

# Bài lab này chỉ được phép gọi Elasticsearch trên loopback HTTP.
[[ "$ES_URL" =~ ^http://(127[.]0[.]0[.]1|localhost):[0-9]+$ ]] ||
  die "ES_URL phải là địa chỉ HTTP loopback và cổng cụ thể"

# Không thao tác chỉ mục chung hoặc tên chỉ mục tùy ý.
[[ "$ES_INDEX" =~ ^lab_rest_api_[a-z0-9_-]+$ ]] ||
  die "ES_INDEX phải bắt đầu bằng lab_rest_api_ và có suffix hợp lệ"
[[ -f "$NETRC_FILE" ]] ||
  die "Không tìm thấy NETRC_FILE: $NETRC_FILE"

es() {
  curl --silent --show-error --fail-with-body \
    --netrc-file "$NETRC_FILE" "$@"
}

# HEAD /{index}: 200 là tồn tại, 404 là chưa có.
index_exists() {
  local http_status
  http_status="$(curl --silent --show-error \
    --output /dev/null --write-out '%{http_code}' \
    --netrc-file "$NETRC_FILE" --head "$ES_URL/$ES_INDEX")" ||
    die "Không kết nối được Elasticsearch"

  case "$http_status" in
    200) return 0 ;;
    404) return 1 ;;
    *) die "HEAD /$ES_INDEX trả HTTP $http_status" ;;
  esac
}

# Bắt buộc xác minh marker ở mapping trước khi dùng lại/xóa index.
assert_ours() {
  local mapping
  mapping="$(es "$ES_URL/$ES_INDEX/_mapping")"
  jq -e --arg name "$ES_INDEX" \
    '.[$name].mappings._meta.lesson == "rest-api-008"' \
    <<< "$mapping" >/dev/null ||
    die "Index đã tồn tại nhưng không có marker rest-api-008"
}

setup() {
  if index_exists; then
    assert_ours
    printf 'Index %s đã tồn tại và đúng marker; bỏ qua tạo mới.\n' "$ES_INDEX"
    return
  fi

  es -X PUT "$ES_URL/$ES_INDEX" \
    -H "Content-Type: application/json" \
    --data-binary "@$BASE_DIR/requests/create-index.json" |
    jq -e '.acknowledged == true' >/dev/null
  printf 'Đã tạo index %s.\n' "$ES_INDEX"
}

run() {
  index_exists || die "Chưa có index, hãy chạy setup trước"
  assert_ours

  local response
  response="$(es -X POST "$ES_URL/$ES_INDEX/_bulk?refresh=wait_for" \
    -H "Content-Type: application/x-ndjson" \
    --data-binary "@$BASE_DIR/requests/documents.ndjson")" || {
    printf 'Bulk request thất bại; phản hồi server:\n%s\n' "$response" >&2
    return 1
  }

  # _bulk có thể HTTP 200 nhưng từng item bị lỗi.
  if ! jq -e '.errors == false and (.items | length) == 2' \
      <<< "$response" >/dev/null; then
    printf 'Bulk API có item lỗi hoặc số thao tác không khớp:\n' >&2
    jq '.' <<< "$response" >&2
    exit 1
  fi
  printf 'Nạp thành công hai document cố định vào %s.\n' "$ES_INDEX"
}

verify() {
  index_exists || die "Chưa có index để kiểm tra"
  assert_ours

  local count result
  count="$(es "$ES_URL/$ES_INDEX/_count" | jq -er '.count')"
  [[ "$count" == "2" ]] ||
    die "Mong đợi 2 document, thực tế có $count"

  result="$(es -X POST "$ES_URL/$ES_INDEX/_search" \
    -H "Content-Type: application/json" \
    --data-binary "@$BASE_DIR/requests/search.json")"
  jq -e '
    .hits.total.value == 2 and
    (.hits.hits | length) == 2 and
    .hits.hits[0]._id == "lesson-1" and
    .hits.hits[1]._id == "lesson-2"
  ' <<< "$result" >/dev/null ||
    die "Kết quả tìm kiếm không khớp dữ liệu kỳ vọng"

  printf 'PASS — count=2 và truy vấn trả đúng thứ tự ID.\n'
  jq '{total: .hits.total.value, ids: [.hits.hits[]._id]}' <<< "$result"
}

cleanup() {
  [[ "${CONFIRM_DELETE:-}" == "$ES_INDEX" ]] ||
    die "Cần đặt CONFIRM_DELETE đúng bằng tên ES_INDEX để xóa"

  if ! index_exists; then
    printf 'Index %s không tồn tại; không cần dọn.\n' "$ES_INDEX"
    return
  fi

  assert_ours
  es -X DELETE "$ES_URL/$ES_INDEX" |
    jq -e '.acknowledged == true' >/dev/null
  printf 'Đã xóa index thử nghiệm %s.\n' "$ES_INDEX"
}

case "${1:-}" in
  setup) setup ;;
  run) run ;;
  verify) verify ;;
  cleanup) cleanup ;;
  *)
    printf 'Cách dùng: bash lab.sh {setup|run|verify|cleanup}\n' >&2
    exit 2
    ;;
esac
```

Sau khi lưu file, có thể chạy `chmod +x lab.sh` rồi gọi `./lab.sh`, hoặc đơn giản gọi `bash lab.sh` trên cả Linux/macOS/WSL2.

**Cơ chế xử lý lỗi đáng chú ý:**

- `--fail-with-body` làm `curl` trả mã lỗi khi HTTP là 4xx/5xx, đồng thời giữ nội dung body lỗi của Elasticsearch để chẩn đoán. `--silent --show-error` làm output phù hợp chạy script.
- `index_exists` đọc **HTTP status**; phân biệt `200`, `404` và lỗi xác thực như `401/403`. Script không coi mọi trường hợp truy cập thất bại là index chưa tồn tại.
- `assert_ours` xác nhận index thuộc bài bằng `mappings._meta.lesson` trước khi dùng lại hoặc xóa. Prefix trong tên và marker kết hợp tạo hai hàng rào tránh chọn nhầm tài nguyên.
- `run` kiểm tra cả `errors == false` và đúng hai item. **HTTP 200 của `_bulk` không có nghĩa tất cả thao tác con đều thành công.**
- `verify` dùng `_count` và điều kiện trên `_search`, khiến bài thực hành trả exit code khác 0 khi trạng thái dữ liệu sai.
- `cleanup` yêu cầu `CONFIRM_DELETE` khớp **chính xác** tên index và trả thành công nếu index đã được dọn trước đó.

Đây là ví dụ học tập có guard để giảm rủi ro thao tác sai. Marker và tên index không phải cơ chế bảo mật: tài khoản Elasticsearch vẫn phải được cấp quyền phù hợp.

## 6. Chạy trọn quy trình và quan sát đầu ra

Từ thư mục `rest-api-lab`:

```bash
# 1. Tạo index có mapping xác định
bash lab.sh setup

# 2. Nạp 2 document bằng Bulk API
bash lab.sh run

# 3. Xác minh số lượng và kết quả tìm kiếm
bash lab.sh verify

# 4. Chạy lại run và verify để chứng minh không nhân đôi số document
bash lab.sh run
bash lab.sh verify

# 5. Chỉ xóa index của bài khi đã hoàn thành
CONFIRM_DELETE=lab_rest_api_replay_008 bash lab.sh cleanup

# 6. Dọn lần hai không gây lỗi và không xóa thêm dữ liệu
CONFIRM_DELETE=lab_rest_api_replay_008 bash lab.sh cleanup
```

Kết quả kiểm tra kỳ vọng:

```json
{
  "total": 2,
  "ids": ["lesson-1", "lesson-2"]
}
```

Để bắt đầu một vòng mới sau cleanup, chạy lại `setup`, `run`, `verify`. Nếu người học tự thêm document vào cùng index, `verify` sẽ phát hiện số lượng khác hai; dùng quy trình cleanup có xác nhận để trở về trạng thái ban đầu, hoặc tạo tên index lab khác. Không sửa assertion để bỏ qua dữ liệu ngoài dự kiến.

Có thể thay đổi index thực hành qua biến môi trường, ví dụ để các bài lab khác không đè lên nhau:

```bash
ES_INDEX=lab_rest_api_team_a bash lab.sh setup
ES_INDEX=lab_rest_api_team_a bash lab.sh run
ES_INDEX=lab_rest_api_team_a bash lab.sh verify
ES_INDEX=lab_rest_api_team_a CONFIRM_DELETE=lab_rest_api_team_a bash lab.sh cleanup
```

Khi thay URL sang `http://localhost:9200`, phải thay dòng `machine` trong netrc thành `localhost` hoặc chỉ rõ một file netrc khác qua `NETRC_FILE`. Không đặt credentials vào URL, ví dụ `http://user:password@host:9200`, vì chúng có thể bị lộ trong lịch sử lệnh và log.

## 7. Khi nào cần reset dữ liệu, khi nào chỉ nạp lại?

| Tình huống | Cách xử lý | Lý do |
| --- | --- | --- |
| Chạy lại cùng hai document | `run`, `verify` | Các `_id` cố định nên không tạo document thứ ba. |
| Đổi tiêu đề/thời lượng của document mẫu | Sửa `documents.ndjson`, chạy `run` và `verify` | Bulk `index` ghi lại `_source` cho ID đã có. |
| Đổi mapping không tương thích với index đang có | `cleanup` có xác nhận, rồi `setup` | Nhiều thay đổi kiểu field không thể áp dụng trực tiếp vào field đã tồn tại. |
| Một lần chạy có thêm document thủ công | Dùng index lab mới hoặc `cleanup` → `setup` → `run` | Tránh để dữ liệu dư làm sai assertion. |
| Chỉ muốn đọc kết quả, không thay đổi dữ liệu | `verify` | Không cần nạp lại document. |
| Kết thúc buổi học hoặc job CI | `cleanup` | Giải phóng index, shard và tài nguyên thử nghiệm. |

Lệnh `DELETE /{index}` xóa **toàn bộ index** gồm mappings và documents; không phải chỉ xóa hai document mẫu. Vì vậy, mỗi bài hoặc mỗi job CI nên dùng index riêng, prefix rõ ràng. Nếu cần giữ mapping và chỉ xóa một số document, có thể dùng `DELETE /{index}/_doc/{id}` cho từng ID hoặc `_delete_by_query` với bộ lọc được kiểm soát; các thao tác này có ngữ nghĩa và chi phí khác với xóa index.

## 8. Đưa vào kiểm thử tự động hoặc CI

Đối với bài kiểm thử có Elasticsearch riêng và URL localhost, nên dùng tên index mang dấu ấn lượt chạy để tránh hai job ghi/xóa cùng một index:

```bash
#!/usr/bin/env bash
set -euo pipefail

# CI_JOB_ID nếu có; nếu không, dùng PID hiện tại để minh họa.
export ES_INDEX="lab_rest_api_ci_${CI_JOB_ID:-$$}"

# Đảm bảo cleanup chạy khi job thành công hoặc thất bại.
trap 'CONFIRM_DELETE="$ES_INDEX" bash lab.sh cleanup' EXIT

bash lab.sh setup
bash lab.sh run
bash lab.sh verify
```

Mỗi job cần có hostname và thông tin xác thực hợp lệ trong `NETRC_FILE`, đồng thời secret chỉ được cấp cho job được phép sử dụng. Một môi trường CI dùng Docker network có thể cần URL theo tên container thay vì loopback; muốn dùng cấu hình đó phải sửa whitelist URL có chủ đích, dùng TLS khi truyền qua mạng và cấp quyền index có giới hạn. Tên index chỉ cần duy nhất trong phạm vi cluster chung; PID đơn lẻ không bảo đảm duy nhất giữa các máy, nên CI thực tế cần định danh job/run đủ phân biệt.

Đừng dùng `curl --insecure` để bỏ qua kiểm tra certificate trên môi trường từ xa. Một bài test đáng tin cần phát hiện lỗi chứng chỉ và xác thực thay vì che giấu chúng.

### Chạy mà vẫn giữ dữ liệu khi cần debug

Trong lần debug, có thể chạy thủ công `setup`, `run`, `verify` và **chưa** gọi `cleanup`. Sau khi điều tra, gọi `cleanup` với xác nhận. Trong CI, `trap ... EXIT` giúp dọn sau cả trường hợp assertion thất bại. Nếu cần thu thập log hay kết quả test, hãy lưu artifacts **trước** khi cleanup; tránh ghi mật khẩu hoặc token vào artifacts.

## 9. Sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `curl: (7) Failed to connect` | Elasticsearch chưa khởi động hoặc sai URL/cổng | Kiểm tra Docker/container, `ES_URL` và cổng `9200`. |
| HTTP `401` | Thông tin đăng nhập sai, netrc chưa khớp hostname | Kiểm tra `machine 127.0.0.1` với URL, quyền đọc file netrc và mật khẩu. |
| HTTP `403` | Tài khoản thiếu quyền trên index | Cấp quyền đúng phạm vi index lab; không tự ý mở rộng sang `*`. |
| HTTP `400` ở `PUT /{index}` | JSON mapping sai hoặc index setting không hợp lệ | Kiểm tra `create-index.json`, response body và phiên bản Elasticsearch. |
| HTTP `200` ở `_bulk` nhưng script báo lỗi | Một hoặc nhiều item trong `items` có `error` | Đọc body in ra ở nhánh lỗi, kiểm tra mapping, kiểu dữ liệu và quyền ghi. |
| Lỗi parse Bulk API | Thiếu dòng newline cuối, tệp chứa JSON array hoặc dùng `-d` làm biến đổi dữ liệu | Đảm bảo NDJSON mỗi dòng một JSON và dùng `--data-binary @file`. |
| `verify` báo không đủ hai document | Không nạp được cả hai item, index bị thay đổi, hoặc tìm kiếm chưa thấy dữ liệu | Xem `_bulk.items`, `_count`; `refresh=wait_for` trong bài giúp chờ refresh trước khi tìm kiếm. |
| `verify` thấy hơn hai document | Có document cũ hoặc tác vụ khác dùng chung index | Dùng tên index riêng và dọn/khởi tạo lại có xác nhận. |
| `cleanup` từ chối xóa | Sai `CONFIRM_DELETE`, marker không khớp hoặc tên index không hợp lệ | Đối chiếu biến môi trường và mapping; không bỏ qua guard để xóa tài nguyên không rõ nguồn gốc. |
| `jq: command not found` | Chưa cài jq | Cài jq và kiểm tra `jq --version`; tránh thay assertion bằng grep trên JSON. |

**Khi cần tìm lỗi nhanh**, có thể gọi thử request read-only bằng `curl --netrc-file .secrets/elastic.netrc http://127.0.0.1:9200`. Với các câu lệnh gọi API từ script, ưu tiên xem body lỗi do `--fail-with-body` và exit code, sau đó kiểm tra index mapping và dữ liệu thực tế.

## 10. Bài tập thực hành và tiêu chí đánh giá

1. **Lặp lại dữ liệu:** chạy `run` năm lần, xác nhận `_count` vẫn bằng 2. Giải thích vì sao document `_version` có thể tăng dù số document không đổi.
2. **Phát hiện lỗi Bulk:** sửa `duration_minutes` của một document thành một chuỗi không hợp lệ; chạy `run`, đọc `items[].error`, sau đó phục hồi file và chạy lại.
3. **Tách dữ liệu theo lượt:** tạo hai index `lab_rest_api_team_a` và `lab_rest_api_team_b`. Dọn index thứ nhất rồi xác nhận index thứ hai vẫn còn.
4. **Bảo vệ cleanup:** thử chạy `cleanup` thiếu `CONFIRM_DELETE`, và thử đổi `ES_INDEX` thành một tên không có prefix; giải thích vì sao script từ chối.
5. **Thêm assertion:** bổ sung truy vấn `term` trên `tags: "query"` và kiểm tra chỉ có document `lesson-2` trong kết quả.

**Tiêu chí hoàn thành:** tập request được tách khỏi script, có thể chạy từ đầu đến cuối bằng vài lệnh, xác minh đầu ra tự động, không nhân đôi dữ liệu khi nạp lại và xóa đúng index được tạo cho bài. Người học cũng biết rằng index thử nghiệm, data volume và bản snapshot là ba khái niệm khác nhau: `cleanup` xóa index qua API; nó không đồng nghĩa xóa Docker volume hoặc tạo bản sao lưu dữ liệu.

## 11. Tài liệu tham khảo

- [Elasticsearch REST APIs](https://www.elastic.co/docs/api/doc/elasticsearch/)
- [Create an index](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-create)
- [Bulk index or delete documents](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk)
- [Count documents](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-count)
- [Search](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search)
- [Delete an index](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-delete)
- [Mapping metadata field `_meta`](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-meta-field)
