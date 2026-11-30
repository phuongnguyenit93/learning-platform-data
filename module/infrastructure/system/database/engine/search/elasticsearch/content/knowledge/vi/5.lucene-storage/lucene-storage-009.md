# Quan sát ảnh hưởng của refresh và merge bằng thí nghiệm

## 1. Mục tiêu và bối cảnh

**Elasticsearch** sử dụng **Apache Lucene** để lưu cấu trúc tìm kiếm trong từng shard. Khi một document được ghi, nó không nhất thiết xuất hiện ngay trong kết quả `_search`; sau một lần **refresh**, các thay đổi mới trở nên có thể tìm kiếm. Theo thời gian, quá trình ghi và refresh tạo ra nhiều **Lucene segment**; Lucene thực hiện **segment merge** để hợp nhất các segment, cải thiện cấu trúc tìm kiếm và thu hồi dung lượng của document đã bị xóa hoặc thay thế.

Bài thực hành thuộc chương **Lucene và lưu trữ** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Việc trực tiếp quan sát refresh và merge giúp hiểu nền tảng của indexing, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search và tối ưu truy vấn. Nó cũng giúp tránh chọn sai `refresh_interval`, ép refresh trong từng request hoặc chạy force merge tùy tiện khi vận hành shard. Các lệnh REST API có thể được gọi trực tiếp bằng `curl` hoặc từ Java/Spring Data Elasticsearch.

Sau bài học, bạn sẽ:

1. Tách bạch **ghi thành công**, **GET theo ID**, **document tìm thấy trong search**, **Lucene commit** và **durability**.
2. Quan sát được độ trễ hiển thị document trước/sau `_refresh` bằng thao tác có thể lặp lại.
3. Quan sát sự thay đổi của `segments.count`, `refresh.total`, `merges.total`, dung lượng segment và số document đã xóa.
4. Tự so sánh **refresh thường xuyên** với **ghi thành lô rồi refresh**, chỉ ra tác động lên tốc độ ghi, số segment và chi phí merge.
5. Thử `_forcemerge` có kiểm soát để phân biệt **merge tự động** với **force merge thủ công**.
6. Đề xuất cấu hình refresh phù hợp với yêu cầu về indexing throughput và khả năng tìm thấy document của một ứng dụng thực tế.

> **Điều kiện thí nghiệm:** Chạy trên Elasticsearch tự quản lý hoặc Elastic Cloud Hosted, trên một index lab riêng mà bạn được phép tạo/xóa và có quyền giám sát. Không chạy `_forcemerge` trên index production còn ghi dữ liệu. Elastic Cloud Serverless hỗ trợ khái niệm refresh nhưng có giới hạn setting/API khác nhau và **không cung cấp Force Merge API**.

## 2. Bản chất của refresh, flush và merge

### 2.1. Một vòng đời ghi đơn giản

~~~mermaid
flowchart TD
    A["Ứng dụng gửi Index / Bulk API"] --> B["Shard tiếp nhận thao tác ghi"]
    B --> C["Indexing buffer + translog"]
    C --> D["Refresh mở searcher trên dữ liệu mới"]
    D --> E["Các segment mới có thể được tìm kiếm"]
    E --> F["Nhiều segment nhỏ tích lũy theo thời gian"]
    F --> G["Lucene background merge"]
    G --> H["Ít segment lớn hơn, thu hồi một phần tombstone/deletes"]
    C -. "Flush / Lucene commit" .-> I["Điểm commit, translog có thể được dọn phù hợp"]
~~~

Sơ đồ trên chỉ thể hiện luồng khái niệm; việc ghi, refresh, flush và merge được Elasticsearch/Lucene thực hiện với nhiều cơ chế đồng thời và chi tiết phụ thuộc phiên bản. Điều quan trọng là **mỗi khâu giải quyết một bài toán khác nhau**.

| Cơ chế | Mục tiêu chính | Ảnh hưởng quan sát được | Không nên hiểu là |
|---|---|---|---|
| **Index request thành công** | Chấp nhận xử lý thao tác ghi với các cơ chế xác nhận/durability đang cấu hình | Có response `201` hoặc `200`; GET theo ID thường có thể thấy bản mới | Mọi search đã nhìn thấy dữ liệu |
| **Refresh** | Làm những thay đổi gần đây có thể được tìm bằng search | Search/`_count` thấy document mới; `refresh.total` tăng; segment có thể xuất hiện | Một lệnh flush/commit bảo đảm durability |
| **Flush** | Tạo Lucene commit và quản lý vòng đời translog | Chỉ số `flush`, `translog`, trạng thái committed segment thay đổi | Điều kiện bắt buộc để document search được |
| **Merge** | Hợp nhất segment, loại bỏ phần dữ liệu không còn sống khi thích hợp | Segment count có thể giảm; `merges.total` tăng; `docs.deleted` có thể giảm | Cần gọi thủ công sau mỗi lần ghi |
| **Force merge** | Yêu cầu hợp nhất chủ động trên shard | Giảm mạnh số segment, có thể phát sinh nhiều I/O và không gian tạm | Công cụ tăng tốc tùy tiện cho index đang ghi |

**Refresh là sự kiện mở khả năng tìm kiếm (search visibility).** **Flush** liên quan tới commit/translog. **Merge** thay đổi cấu trúc segment. Ba khái niệm có thể diễn ra gần nhau nhưng không đồng nghĩa.

### 2.2. GET theo ID và Search nhìn dữ liệu qua hai cơ chế khác nhau

Giả sử vừa ghi `PUT /orders/_doc/42`:

- `GET /orders/_doc/42` mặc định là **realtime GET**: có thể đọc bản mới trước refresh.
- `POST /orders/_search` và `GET /orders/_count` hoạt động trên trạng thái index đã có thể tìm kiếm, nên có thể chưa thấy bản mới nếu chưa refresh.
- `GET /orders/_doc/42?realtime=false` dùng cơ chế đọc không realtime; với trạng thái chưa refresh, có thể phản ánh snapshot tìm kiếm cũ.

Đó là lý do một ứng dụng có thể báo “ghi thành công, GET thấy document, nhưng truy vấn `match` vẫn chưa trả kết quả”. Hiện tượng này là hành vi **near real-time** bình thường, không nhất thiết do shard lỗi, replication chậm hay Query DSL viết sai.

### 2.3. Segment không phải shard

Một **primary shard** là một Lucene index logic và có thể chứa **nhiều segment**. Replica shard giữ dữ liệu sao chép tương ứng. Một segment chứa các cấu trúc phục vụ tìm kiếm, ví dụ inverted index, doc values hoặc dữ liệu phục vụ lưu/khôi phục document; chi tiết phụ thuộc mapping và tính năng Lucene.

~~~text
Index: lab_refresh_merge_009
└── Shard 0 (primary)
    ├── Segment _0  (các document cũ)
    ├── Segment _1  (đợt ghi và refresh tiếp theo)
    ├── Segment _2  (đợt ghi và refresh tiếp theo)
    └── ... background merge có thể hợp nhất một số segment
~~~

Một lần refresh **có thể** tạo hoặc làm lộ diện segment mới, nhưng không có quan hệ một-một bắt buộc giữa **số lần refresh** và **số segment**. Lucene còn tự hợp nhất segment ở nền. Vì vậy cần đọc số đo thực tế thay vì đoán từ số lệnh đã gửi.

## 3. Công cụ quan sát và cách đọc metrics

Dùng các endpoint sau trong bài lab:

| API | Dữ liệu cần xem | Mục đích |
|---|---|---|
| `GET /{index}/_count` | `count` | Thấy bao nhiêu document có thể tìm kiếm |
| `GET /{index}/_doc/{id}` | `found`, `_source` | So sánh GET realtime với search |
| `POST /{index}/_refresh` | HTTP status, `_shards` | Chủ động làm dữ liệu mới có thể tìm kiếm |
| `GET /{index}/_stats/refresh,merge,segments,docs` | `refresh.total`, `merges.total`, `segments.count`, `docs.count`, `docs.deleted` | Theo dõi thay đổi qua từng pha |
| `GET /{index}/_segments` | Tên segment, `num_docs`, `deleted_docs`, `size_in_bytes`, `committed`, `search` | Xem chi tiết Lucene segment |
| `GET /_cat/segments/{index}` | `segment`, `docs.count`, `docs.deleted`, `size`, `searchable` | Quan sát nhanh trong terminal |
| `POST /{index}/_forcemerge` | Hoàn thành/lỗi của yêu cầu | Kiểm chứng merge thủ công trên index đã dừng ghi |

**Lưu ý quyền:** các API giám sát, đặc biệt `_segments` và `_cat/segments`, cần quyền `monitor` hoặc quyền tương đương; CAT segments có thể cần quyền giám sát cluster. CAT API phục vụ con người khi thao tác terminal; trong chương trình thu thập metrics tự động, ưu tiên JSON API.

### 3.1. Những trường statistics dễ đọc sai

Trong `_stats`, thường thấy:

~~~json
{
  "indices": {
    "lab_refresh_merge_009": {
      "primaries": {
        "docs": { "count": 126, "deleted": 75 },
        "refresh": { "total": 10, "total_time_in_millis": 14 },
        "merges": { "total": 2, "total_time_in_millis": 23 },
        "segments": { "count": 5 }
      }
    }
  }
}
~~~

**Toàn bộ con số chỉ là ví dụ giả định**, không phải output cam kết của lab.

- `primaries` là thống kê **chỉ primary shard**; `total` thường cộng cả primary và replica. Nếu có replica, đừng so sánh nhầm hai phạm vi.
- `docs.count` là số document Lucene không bị xóa trong các segment, không phải luôn đúng với số document nghiệp vụ khi mapping có `nested` hoặc cấu trúc đặc biệt.
- `docs.deleted` là số Lucene document đã đánh dấu xóa nhưng chưa được thu hồi trên những segment được thống kê. Số này **có thể khác** số lệnh DELETE do update, soft deletes, merge và triển khai nội bộ.
- `refresh.total`, `merges.total` là các **counter**; cần lấy chênh lệch giữa hai mốc trên cùng một phạm vi đo. Counter có thể reset khi shard chuyển node hoặc dịch vụ khởi động lại.
- `segments.count` là **ảnh chụp trạng thái**, không phải counter. Có thể tăng rồi giảm khi background merge chạy; không nhất thiết tăng đúng một đơn vị sau từng refresh.
- `merges.current` (nếu có) là số merge đang chạy; `merges.total` phản ánh số thao tác merge đã hoàn tất theo thống kê hiện hành.

### 3.2. Các câu hỏi đo lường

Tại mỗi mốc, lưu:

| Mốc | `_count` | `refresh.total` | `segments.count` | `merges.total` | `docs.deleted` | Ghi chú |
|---|---:|---:|---:|---:|---:|---|
| T0: index vừa tạo | | | | | | Baseline |
| T1: ghi xong, chưa refresh | | | | | | GET so với search |
| T2: gọi `_refresh` | | | | | | Document mới search được |
| T3: ghi 8 đợt, refresh sau mỗi đợt | | | | | | Quan sát segment |
| T4: xóa một phần document | | | | | | Tombstone/deletes |
| T5: force merge khi dừng ghi | | | | | | Giảm segment/deleted |
| T6: dọn index | | | | | | Không tính vào so sánh |

Khi số liệu khác mong đợi, hãy ghi nhận nguyên nhân có thể: background merge, refresh tự phát, giới hạn API, quãng thời gian đo, trạng thái shard và phiên bản. Không “sửa” số liệu để khớp bảng minh họa.

## 4. Chuẩn bị môi trường lab

Bài lab dùng **Bash + curl**. Với Windows PowerShell, cần điều chỉnh cú pháp biến môi trường và vòng lặp hoặc chạy từ Git Bash/WSL. Các lệnh giả định `curl` hỗ trợ `--fail-with-body`.

Các ví dụ chỉ dùng **index lab được tạo riêng**. Không cần tắt bảo mật Elasticsearch, không thay settings toàn cluster và không cần dừng node.

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_refresh_merge_009"
~~~

Dùng API key có **quyền tối thiểu phù hợp** cho tạo index, ghi/đọc, quản lý setting, đọc statistics và force merge trong môi trường lab. Không đưa key thật vào mã nguồn, Git, hình chụp, log chia sẻ hay bài nộp.

### 4.1. Tạo một primary shard và tắt refresh định kỳ

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "refresh_interval": "-1"
    },
    "mappings": {
      "properties": {
        "message": { "type": "text" },
        "kind":    { "type": "keyword" },
        "value":   { "type": "long" }
      }
    }
  }'
~~~

**Vì sao cấu hình như vậy?**

- **Một primary shard**: tránh biến động do phân phối nhiều shard và dễ theo dõi `primaries`.
- **Không có replica**: không nhân đôi số segment ở các bản sao và tránh nhiễu. Đây chỉ là cấu hình thử nghiệm; không phù hợp production cần chịu lỗi.
- **`refresh_interval: "-1"`**: vô hiệu hóa **refresh định kỳ** để dễ phân biệt trước/sau lệnh `_refresh`. Nó không cấm mọi cơ chế refresh khác; vì thế kết quả trước refresh có thể khác nếu có tác nhân khác trong cluster.
- **Mapping cố định**: tránh dynamic mapping làm thay đổi cấu trúc dữ liệu trong lúc đo.

**Cẩn thận với `refresh=wait_for`:** khi `refresh_interval=-1`, một request có `refresh=wait_for` có thể chờ vô thời hạn nếu không có thao tác nào khác kích hoạt refresh. Trong lab này, dùng `refresh=false` khi ghi và gọi `_refresh` chủ động ở thời điểm đo.

Không xóa một index cùng tên đã tồn tại chỉ để chạy lab lại. Nếu index đã tồn tại, hãy dừng và kiểm tra hoặc chọn một tên lab khác đã được kiểm soát.

### 4.2. Đo baseline T0

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_stats/refresh,merge,segments,docs?filter_path=indices.*.primaries.refresh,indices.*.primaries.merges,indices.*.primaries.segments,indices.*.primaries.docs" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_segments?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Ghi lại baseline **T0**. Vừa tạo index, số segment có thể bằng 0, và counter có thể đã có giá trị ban đầu do tác vụ hệ thống; việc đếm **delta** so với T0 hữu ích hơn kỳ vọng tất cả số liệu đều bằng 0.

## 5. Thí nghiệm A — ghi thành công nhưng chưa tìm thấy trên search

### Bước A1. Ghi một document mà không ép refresh

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/seed-1?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "message": "Document chua refresh",
    "kind": "seed",
    "value": 1
  }'
~~~

Kết quả dự kiến có `result: "created"` và xác nhận thành công. Tuy nhiên tại thời điểm nhận response, search **chưa bắt buộc** nhìn thấy document.

### Bước A2. So sánh GET theo ID và `_count`

~~~bash
# Realtime GET: có khả năng thấy document ngay
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_doc/seed-1?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

# Search visibility: chưa chắc đã thấy khi chưa refresh
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

# Đọc không realtime để đối chiếu với GET mặc định
curl -i --silent --show-error \
  "$ES_URL/$INDEX/_doc/seed-1?realtime=false" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

**Kỳ vọng điển hình khi chưa xảy ra refresh nào khác:**

| Phép thử | Kết quả |
|---|---|
| PUT document | Thành công |
| Realtime GET `/_doc/seed-1` | `found: true` |
| `_count` | `count: 0` |
| Non-realtime GET `realtime=false` | Có thể trả `found: false` |

Elasticsearch có các cơ chế refresh khác ngoài lịch định kỳ; vì vậy nếu `_count` đã bằng 1, kiểm tra xem có request nào dùng `refresh=true`, `_refresh`, hoặc hoạt động nền đã tạo refresh hay không. Đừng khẳng định `refresh_interval=-1` bảo đảm search không bao giờ thấy dữ liệu.

### Bước A3. Gọi Refresh API

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_stats/refresh,merge,segments,docs?filter_path=indices.*.primaries.refresh,indices.*.primaries.merges,indices.*.primaries.segments,indices.*.primaries.docs" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Kỳ vọng sau một refresh thành công: `_count` bằng **1** (nếu không có thao tác nào khác), và `refresh.total` tăng so với T0. `segments.count` thường có thêm segment chứa document; tuy nhiên không được coi đó là quy luật chính xác một lần refresh bằng một segment.

### Kết luận nhỏ từ thí nghiệm A

**Visibility khác durability.** Refresh làm dữ liệu mới có thể tìm kiếm; durability phụ thuộc cơ chế ghi nhận, translog, replication và cấu hình hệ thống. Không dùng `_refresh` để thay thế backup, flush hoặc cơ chế bảo vệ dữ liệu. Việc GET thấy bản mới trước refresh không chứng minh rằng mọi loại truy vấn đều sẽ thấy bản mới.

## 6. Thí nghiệm B — nhiều lần refresh và số lượng segment

Mục tiêu là tạo **8 đợt ghi**, mỗi đợt 25 document, và gọi refresh sau mỗi đợt. Nếu các đợt nhỏ liên tục được refresh, Lucene có thể tạo ra nhiều segment nhỏ. Background merge có thể chạy đồng thời và làm số segment giảm.

### Bước B1. Ghi 200 document bằng Bulk API

Ví dụ Bash sau tạo NDJSON trên **standard input**, không cần ghi file phụ. `--data-binary @-` giữ nguyên xuống dòng, bao gồm newline cuối bắt buộc của Bulk API.

~~~bash
for batch in $(seq 1 8); do
  if [ "$batch" -ge 6 ]; then
    kind="obsolete"
  else
    kind="active"
  fi

  {
    for i in $(seq 1 25); do
      doc_id=$((batch * 1000 + i))
      printf '{"index":{"_id":"%s"}}\n' "$doc_id"
      printf '{"message":"Segment lab batch %s item %s","kind":"%s","value":%s}\n' \
        "$batch" "$i" "$kind" "$i"
    done
  } | curl --fail-with-body --silent --show-error \
    -X POST "$ES_URL/$INDEX/_bulk?refresh=false&filter_path=errors,took,items.*.error" \
    -H "Authorization: ApiKey $ES_API_KEY" \
    -H "Content-Type: application/x-ndjson" \
    --data-binary @-

  curl --fail-with-body --silent --show-error \
    -X POST "$ES_URL/$INDEX/_refresh" \
    -H "Authorization: ApiKey $ES_API_KEY"

  curl --fail-with-body --silent --show-error \
    "$ES_URL/$INDEX/_stats/refresh,merge,segments,docs?filter_path=indices.*.primaries.refresh,indices.*.primaries.merges,indices.*.primaries.segments,indices.*.primaries.docs" \
    -H "Authorization: ApiKey $ES_API_KEY"
done
~~~

**Cần kiểm tra output của từng Bulk request**: nếu `errors=true`, phải điều tra từng item thất bại trước khi coi dữ liệu đã ghi đủ. URL dùng `filter_path` để response ngắn hơn, nhưng nếu cần chẩn đoán, hãy chạy lại trên dữ liệu lab với full response. Không tự động chạy tiếp bài phân tích khi một Bulk batch có lỗi.

Kết quả kỳ vọng nếu toàn bộ thành công: sau 8 đợt và 1 document seed, `_count` khoảng **201**. Vì lab không dùng nested document và không có thao tác khác, con số chuẩn tại thời điểm đó là 201.

### Bước B2. Quan sát chi tiết segment

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_cat/segments?v=true&h=index,shard,prirep,segment,docs.count,docs.deleted,size,committed,searchable" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_segments?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Trên `_cat/segments`, quan sát các tên như `_0`, `_1`, `_a` (thay đổi theo phiên bản và quá trình ghi); mỗi tên đại diện cho một segment. Trên `_segments`, xem:

- `num_docs`: số Lucene document sống trong segment.
- `deleted_docs`: số document được đánh dấu xóa trong segment.
- `size_in_bytes`: dung lượng của segment.
- `committed`: segment có nằm trong Lucene commit đã được đồng bộ hay không.
- `search`: segment có thể được sử dụng cho tìm kiếm hay chưa.

**`committed` và `search` là hai thuộc tính khác nhau.** Một segment có thể dùng để tìm kiếm trước khi được commit theo cơ chế của Lucene/Elasticsearch. Đây là minh họa rõ ràng cho việc **refresh ≠ flush**.

### Bước B3. Cách giải thích chỉ số

Sau mỗi batch:

1. `refresh.total` thường tăng do bạn đã yêu cầu refresh.
2. `segments.count` có thể tăng nếu xuất hiện segment mới.
3. `merges.total` có thể tăng bất kỳ lúc nào nếu merge nền được kích hoạt.
4. Nếu `segments.count` không tăng liên tục hoặc giảm ở một vòng, đó có thể là kết quả **background merge**; không phải bằng chứng refresh không hoạt động.
5. Nếu `_count` đã đạt 201 nhưng số segment chỉ 2–3, không có mâu thuẫn: **một segment chứa nhiều document**.

Với dữ liệu nhỏ chỉ 200 document, Lucene có thể không cần nhiều merge; `merges.total` có thể vẫn bằng 0. Đừng tăng dữ liệu vô giới hạn để “ép” kết quả. Quan sát `_segments` và phần force merge tiếp theo vẫn đủ để kiểm chứng các khái niệm.

## 7. Thí nghiệm C — xóa document và quan sát dữ liệu chưa được thu hồi

Lucene thường không chỉnh sửa nội dung của một segment đã ghi theo kiểu in-place. Khi một document bị xóa hoặc được thay thế, phiên bản cũ được đánh dấu không còn sống theo cơ chế tương ứng; dữ liệu vật lý có thể chỉ được thu hồi khi segment được merge.

### Bước C1. Xóa nhóm `kind=obsolete`

Trong thí nghiệm B, batch 6–8 gắn `kind=obsolete`: tổng cộng **75 document**. Dùng Delete By Query API với filter chính xác:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_delete_by_query?refresh=true&wait_for_completion=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {
        "kind": "obsolete"
      }
    }
  }'
~~~

Đọc các trường `deleted`, `failures`, `version_conflicts` và thông tin shard/response. Nếu có lỗi hoặc xung đột, phân tích trước khi tiếp tục; không mặc định xóa đủ chỉ dựa trên HTTP 200.

### Bước C2. Đo trước/sau

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_stats/refresh,merge,segments,docs?filter_path=indices.*.primaries.refresh,indices.*.primaries.merges,indices.*.primaries.segments,indices.*.primaries.docs" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_cat/segments?v=true&h=index,shard,segment,docs.count,docs.deleted,size,searchable" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Nếu 201 document đã ghi và xóa đúng 75 document, `_count` còn **126**. Cột `docs.deleted` có thể tăng vì Lucene giữ dấu xóa cho tới lúc merge phù hợp; nhưng nó **không nhất thiết đúng 75** và thậm chí có thể bằng 0 nếu merge nền đã kịp thu hồi. Một số phiên bản dùng soft deletes và metadata nội bộ khiến số liệu không tương đương số document nghiệp vụ.

**Điểm cần thấy:** sự giảm của số document **có thể tìm kiếm** có thể xảy ra **trước khi** dung lượng lưu trữ trên disk được thu hồi. Đừng lấy kích thước folder/index tức thời để kết luận việc xóa đã hoặc chưa thành công.

## 8. Thí nghiệm D — force merge khi index đã dừng ghi

Elasticsearch tự động merge segment theo chính sách của Lucene; bình thường ứng dụng **không phải** gọi Force Merge API. Để minh họa sự thay đổi segment rõ hơn, ta chủ động force merge **duy nhất trên index lab đã dừng ghi**.

### Bước D1. Chặn thao tác ghi mới

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_settings" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "index": {
      "blocks.write": true
    }
  }'
~~~

Thiết lập write block chỉ áp dụng cho **index lab**. Xác nhận không có pipeline hay người dùng khác đang ghi vào index. Đặt write block giúp tránh vô ý ghi trong khi minh họa force merge; nó không có nghĩa toàn cluster bị khóa.

### Bước D2. Yêu cầu merge về tối đa một segment trên mỗi shard

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_forcemerge?max_num_segments=1&wait_for_completion=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Với index lab chỉ có một primary shard và không có replica, mục tiêu là hợp nhất các segment của shard đó về **tối đa một segment** khi hoàn tất. `wait_for_completion=true` để trả kết quả sau khi công việc đã kết thúc; yêu cầu có thể tốn I/O và thời gian trên index lớn.

**Cảnh báo vận hành thực tế:** chỉ nên force merge index đã dừng ghi; trên index lớn, thao tác có thể đòi hỏi **dung lượng disk tạm rất lớn** (trong trường hợp force merge về 1 segment có thể tới khoảng ba lần dung lượng shard), tạo segment rất lớn và ảnh hưởng việc merge tiếp theo. Không chạy một lệnh force merge trên wildcard toàn cluster để “dọn dẹp” định kỳ. Nếu dịch vụ không hỗ trợ API này, **bỏ qua bước D** và dùng số liệu background merge tự động.

### Bước D3. Đo lại

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_stats/refresh,merge,segments,docs?filter_path=indices.*.primaries.refresh,indices.*.primaries.merges,indices.*.primaries.segments,indices.*.primaries.docs" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_cat/segments?v=true&h=index,shard,segment,docs.count,docs.deleted,size,committed,searchable" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Kỳ vọng **định tính**:

- `segments.count` giảm nếu trước đó có nhiều segment; sau force merge có thể còn 1.
- `merges.total` tăng **nếu thực sự xảy ra merge**; nếu index đã có một segment sạch, không nhất thiết xuất hiện thao tác merge mới.
- `docs.deleted` thường giảm khi merge thu hồi dữ liệu đánh dấu xóa.
- `_count` vẫn là **126** nếu không có lỗi hoặc dữ liệu mới. Merge không “khôi phục” hay “xóa thêm” document nghiệp vụ.
- Kích thước index có thể thay đổi không đơn điệu trong và ngay sau merge do file cũ và mới cùng tồn tại trong một khoảng thời gian.

**Không dùng kết quả force merge làm đại diện cho tốc độ background merge trong production.** Lệnh thủ công thay đổi điều kiện vận hành, có thể tạo rất ít segment trong khi production cần duy trì quá trình ghi liên tục.

## 9. Thí nghiệm E — so sánh chính sách refresh

Thí nghiệm A–D đã thể hiện sự thay đổi của visibility và segment. Để đánh giá **ảnh hưởng hiệu năng**, cần so sánh các workload giống nhau theo hai chế độ. Không nên đo chỉ một request rồi suy ra throughput thực tế.

### 9.1. Hai kịch bản cần so sánh

| Kịch bản | Cách chạy | Tác động dự kiến |
|---|---|---|
| A: Refresh liên tục | Nhiều batch nhỏ; mỗi batch gọi `_refresh` hoặc request có `refresh=true` | Document search được sớm hơn nhưng tạo nhiều công việc refresh/segment nhỏ |
| B: Refresh theo đợt | Ghi cùng tổng số document bằng Bulk API với `refresh=false` và `refresh_interval=-1`; chỉ refresh sau khi xong toàn bộ | Thường tối ưu ingest hơn, ít refresh hơn; document chưa search được cho đến refresh |
| C: Refresh định kỳ thực tế | `refresh_interval` phù hợp (ví dụ `1s` trong Stack hoặc `5s` ở Serverless); Bulk mặc định không ép refresh | Cân bằng độ mới và chi phí tài nguyên tùy tần suất ghi/tìm kiếm |

**Thiết kế đo công bằng:** tạo hai index lab mới có mapping và số shard giống nhau; nạp cùng một bộ document với số batch, kích thước document, mức song song và máy client giống nhau. Một index chạy A, index còn lại chạy B. Chạy thử đủ lần và hoán đổi thứ tự, bởi cache/JIT/background work có thể làm lần đầu chậm hơn.

### 9.2. Thu thập những số liệu nào?

| Metrics | Đơn vị | Ý nghĩa |
|---|---|---|
| Indexing throughput | documents/giây | Ghi được bao nhiêu document trong một giây |
| Write latency | p50, p95, p99 ms | Độ trễ ở phía ứng dụng, gồm chờ refresh nếu có |
| Visibility latency | ms từ ghi đến lúc document xuất hiện trong search | Đo mức độ “mới” của dữ liệu nhìn qua Query DSL |
| `refresh.total` delta | lần | Cường độ refresh |
| `segments.count` | segment tại mốc | Độ phân mảnh Lucene tại thời điểm đo |
| `merges.total` delta | lần | Công việc merge đã hoàn thành |
| `merges.total_time_in_millis` delta | ms | Thời gian tích lũy dành cho merge trong phạm vi đo |
| CPU/I/O/disk | %, bytes/giây, bytes | Chi phí tài nguyên thực tế |
| Search p95/p99 | ms | Ảnh hưởng của số segment và tranh chấp tài nguyên tới truy vấn |

Ví dụ bảng kết quả để **điền sau khi chạy**, không phải số đo sẵn:

| Kịch bản | Docs/giây | Visibility p95 | `Δrefresh.total` | Segments cuối | `Δmerges.total` | Search p95 |
|---|---:|---:|---:|---:|---:|---:|
| A: refresh sau mỗi batch | … | … | … | … | … | … |
| B: refresh một lần sau toàn bộ batch | … | … | … | … | … | … |
| C: refresh định kỳ | … | … | … | … | … | … |

**Nhận định cần kiểm chứng:** refresh quá thường xuyên có thể làm tăng số segment nhỏ, chi phí tìm kiếm và công việc merge. Nhưng kết quả còn phụ thuộc kích thước batch, lượng dữ liệu, analyzer, mapping, JVM/heap, storage, tải song song, cache và chính sách merge. Không có một mức `refresh_interval` tối ưu cho mọi workload.

### 9.3. Những bẫy của `refresh=wait_for`

Index/Update/Delete/Bulk hỗ trợ tham số refresh:

- **`refresh=false`**: mặc định; không yêu cầu hành động refresh riêng vì request.
- **`refresh=true`**: yêu cầu refresh ngay các shard liên quan sau thao tác; thường tiêu tốn tài nguyên nếu dùng trên mỗi document.
- **`refresh=wait_for`**: đợi có refresh làm thay đổi nhìn thấy được; thường **không tự ép refresh tức thì**, nên có thể tăng latency nhưng tiết kiệm công việc so với `true` khi đang có lịch refresh.

Nếu `index.refresh_interval=-1` mà không có yêu cầu khác kích hoạt refresh, **`refresh=wait_for` có thể chờ rất lâu hoặc vô thời hạn**. Đây là lỗi cấu hình thí nghiệm thường gặp. Khi cần tối ưu ghi nhiều document, hãy dùng Bulk và chọn một chiến lược refresh có chủ đích.

## 10. Vì sao flush và translog không phải điều kiện để search thấy dữ liệu?

Lucene/Elasticsearch có hai khái niệm dễ bị đánh đồng:

1. **Refresh** mở lại searcher để thay đổi có thể tìm kiếm theo cơ chế gần thời gian thực.
2. **Flush** liên quan tới Lucene commit và quản lý translog; dữ liệu của những segment chưa commit có thể được bảo vệ bởi translog theo cơ chế durability tương ứng.

Nhìn vào `_segments`:

~~~json
{
  "num_committed_segments": 1,
  "num_search_segments": 2,
  "segments": {
    "_0": {
      "committed": true,
      "search": true,
      "num_docs": 50,
      "deleted_docs": 0
    },
    "_1": {
      "committed": false,
      "search": true,
      "num_docs": 25,
      "deleted_docs": 0
    }
  }
}
~~~

JSON trên **minh họa cấu trúc**, không phải bản sao output đầy đủ. Nó cho thấy có thể có segment **searchable** dù **chưa committed**. Từ đó:

- Không ép **flush** sau mọi thao tác ghi để “thấy dữ liệu trong search”.
- Không suy ra dữ liệu “không bền vững” chỉ từ cờ `committed=false`; còn có cơ chế translog/durability.
- Không suy ra có bao nhiêu translog operation dựa trên `segments.count`.
- Muốn đánh giá khả năng mất dữ liệu, phải xem cấu hình durability/replica, hạ tầng, cách ghi nhận response và chiến lược backup, chứ không chỉ từ một lần refresh.

Trong môi trường production, phục hồi shard, snapshot và replication là chủ đề vận hành riêng; một lệnh `_refresh`, `_flush` hoặc `_forcemerge` **không thay thế snapshot/backup**.

## 11. Liên hệ với mapping, Query DSL, aggregation và vector search

### 11.1. Mapping và analyzer ảnh hưởng chi phí refresh/merge

Khi document có các trường `text`, Lucene lưu term, posting list và những cấu trúc liên quan để truy vấn full-text. Mapping còn có thể tạo doc values, stored fields hoặc cấu trúc phục vụ các loại index/vector. Vì vậy chi phí ghi, kích thước segment và merge phụ thuộc **schema thực tế**, không chỉ số document.

Ví dụ hai index cùng 100.000 document có thể có kích thước và merge time rất khác nếu một index chỉ chứa `keyword` và số nguyên, còn index kia có text dài, nested object, nhiều analyzer hoặc vector.

### 11.2. Query DSL và aggregation nhìn thấy snapshot sau refresh

Sau khi PUT một document có `message="bluetooth headphones"`, truy vấn:

~~~http
POST /lab_refresh_merge_009/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "message": "bluetooth"
    }
  }
}
~~~

sẽ cần document đã trở thành **searchable**. Tương tự, một **terms aggregation** hoặc `_count` không nhất thiết phản ánh lần ghi mới nhất trước refresh. Đây là khía cạnh **read-after-write qua search**, không phải bằng chứng analyzer hay relevance sai.

### 11.3. Vector search cũng phụ thuộc khả năng hiển thị của Lucene

Với field vector, dữ liệu và cấu trúc index phục vụ kNN có những chi phí ghi/merge riêng. Không nên dùng con số segment/merge của bài lab text đơn giản để suy ra chi phí của vector index. Khi chuyển sang vector search, hãy đo lại với đúng **số chiều embedding, phương pháp index, số lượng vector, độ chọn lọc filter và query concurrency**.

## 12. Tối ưu vận hành: chọn refresh interval theo SLA

| Nhu cầu ứng dụng | Điểm xuất phát để đánh giá | Điều phải đo |
|---|---|---|
| Search tương tác sau khi cập nhật sản phẩm | Refresh định kỳ mặc định và cân nhắc `wait_for` ở luồng thật sự cần đọc ngay | Độ trễ nhìn thấy giá/tồn kho, p95 search/index |
| Ingest log liên tục, độ mới vài giây chấp nhận được | Refresh interval lớn hơn khi phù hợp | Throughput, p95 search, số segment, heap/I/O |
| Nạp dữ liệu ban đầu hàng triệu document | Có thể tạm đặt `refresh_interval=-1`, Bulk theo batch rồi khôi phục setting | Tổng thời gian nạp, disk, chi phí merge, khả năng truy vấn sau nhập |
| Analytics theo giờ/ngày | Tập trung throughput và lifecycle | Thời gian batch, tốc độ hồi phục, tài nguyên |
| Index read-only sau rollover | Để background merge hoặc cân nhắc force merge nếu dịch vụ hỗ trợ và có lợi | Disk tạm, số segment, chi phí merge, search performance |
| Elasticsearch Serverless | Tuân thủ refresh interval tối thiểu và API được phép | Usage/chi phí, độ mới dữ liệu, giới hạn dịch vụ |

Theo tài liệu Elastic, `index.refresh_interval` mặc định ở **Elastic Stack** thường là **`1s`** (có tối ưu cho search-idle shards nếu setting không được khai báo rõ), còn **Elastic Cloud Serverless** thường mặc định **`5s`**, và interval dương nhỏ hơn 5 giây không được hỗ trợ. Cả hai mô hình có thể hỗ trợ `-1` để tắt lịch refresh, nhưng vẫn có những nguồn kích hoạt refresh khác. Hãy kiểm tra chính xác phiên bản và loại deployment đang dùng.

Nếu tạm đổi refresh interval để nạp dữ liệu, cần **khôi phục cấu hình sau khi kết thúc**. Ví dụ trên một index lab còn ghi, không có write block:

~~~http
PUT /your-index/_settings
Content-Type: application/json

{
  "index": {
    "refresh_interval": "1s"
  }
}
~~~

Thay `"1s"` bằng giá trị phù hợp với deployment và yêu cầu kinh doanh. Với Elasticsearch Serverless, cần tôn trọng mức tối thiểu 5 giây. Đừng mặc định reset về 1 giây ở mọi môi trường.

## 13. Sự cố thường gặp khi chạy thí nghiệm

| Hiện tượng | Giải thích có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| PUT thành công, GET thấy nhưng search không thấy | Chưa refresh | So sánh realtime GET, `_count`; gọi `_refresh` trên index lab |
| `refresh_interval=-1` nhưng search vẫn thấy dữ liệu | Có tác nhân khác kích hoạt refresh | Kiểm tra refresh stats, request `refresh=true`, hoạt động hệ thống |
| Lệnh `refresh=wait_for` không kết thúc | Không có refresh chủ động/định kỳ | Kiểm tra interval; trong lab gọi `_refresh` từ request khác |
| Segment count không tăng sau mỗi refresh | Segment có thể không được tạo hoặc đã merge | Đọc `_segments`, `merges.total` và thời gian đo |
| Segment count giảm khi không gọi force merge | Lucene background merge | Kiểm tra merge counters và metrics I/O |
| `docs.deleted` không bằng số document đã xóa | Soft deletes, merge tự động, update và chỉ số Lucene nội bộ | Dùng `_count` cho số document tìm kiếm; xem `_segments` |
| Disk không giảm ngay sau xóa | Segment cũ còn dữ liệu, merge chưa thu hồi hoặc đang ghi segment mới | Đo sau khi hệ thống ổn định; không force merge production |
| `_forcemerge` bị từ chối | Thiếu quyền, dịch vụ không hỗ trợ hoặc index không phù hợp | Kiểm tra quyền, loại deployment và trạng thái index |
| Bulk API trả 200 nhưng thiếu document | Có item lỗi trong Bulk response | Kiểm tra `errors`, `items[*].status/error` |
| Chỉ số `merges.total` giảm bất ngờ | Shard đã chuyển node/reset stats hoặc đổi phạm vi đo | Kiểm tra allocation, primary/total, thời điểm và node |
| Mỗi lần benchmark ra số khác | Cache, merge nền, disk, network, tải khác nhau | Chạy nhiều lần, giữ workload cố định, ghi percentile và môi trường |

## 14. Dọn lab và kiểm tra an toàn

Đến đây index đang có `index.blocks.write=true` từ bước force merge. Không cần gỡ write block nếu chỉ định xóa **đúng index lab**; tuy nhiên hãy xác nhận tên index trước khi xóa.

~~~bash
# Xác nhận tên index lab trước khi thực hiện thao tác xóa
printf 'Lab index: %s\n' "$INDEX"

# Chỉ xóa index do bài lab này tạo và không còn cần đến
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Lệnh `DELETE /{index}` xóa cả index và tất cả document bên trong, nên không dùng với index nghiệp vụ. Nếu chỉ muốn giữ kết quả lab để nghiên cứu thêm, bỏ qua bước dọn và ghi rõ index đang bị write-block.

## 15. Câu hỏi tự kiểm tra

1. Vì sao GET một document theo `_id` có thể trả về bản mới trong khi `_search` chưa nhìn thấy?
2. `refresh`, `flush` và `merge` khác nhau về mục đích và metrics quan sát ra sao?
3. Vì sao `refresh_interval=-1` giúp thí nghiệm dễ kiểm soát hơn nhưng **không tuyệt đối bảo đảm** search không thấy dữ liệu?
4. Khi `refresh_interval=-1`, vì sao `refresh=wait_for` có thể chờ vô thời hạn?
5. Sau 8 batch với 8 refresh, vì sao số segment không bắt buộc bằng 8?
6. `docs.deleted` là gì? Vì sao nó có thể khác số lượng document mà `_delete_by_query` vừa xóa?
7. Khi đã có 126 document sống sau bước xóa, việc force merge có được phép làm thay đổi `_count` không?
8. Vì sao không nên force merge định kỳ mọi index production đang có thao tác ghi?
9. Chỉ ra cách đo công bằng giữa một luồng ghi có `refresh=true` và một luồng ghi Bulk có `refresh=false`.
10. Bạn sẽ chọn chiến lược refresh thế nào cho ứng dụng thương mại điện tử cần tìm kiếm nhanh sản phẩm, nhưng ingest hàng nghìn cập nhật giá mỗi giây?

## 16. Tài liệu tham khảo chính thức

- [Elasticsearch — Refresh API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-refresh): chức năng, tính đồng bộ và chi phí của refresh.
- [Elasticsearch — Refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter): so sánh `false`, `true`, `wait_for` và tác động lên segment.
- [Elasticsearch — General index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules): `index.refresh_interval` và giới hạn của các loại deployment.
- [Elasticsearch — Index statistics](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-stats): chỉ số docs, refresh, merge, segments và phạm vi primaries/total.
- [Elasticsearch — Index segments](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-segments): xem từng Lucene segment, `committed` và `search`.
- [Elasticsearch — CAT segments](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-segments): quan sát segment bằng terminal.
- [Elasticsearch — Force merge API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-forcemerge): tác động và giới hạn khi merge index đã dừng ghi.
- [Elasticsearch — Tune for indexing speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed): ứng dụng refresh interval và Bulk trong bài toán ingest.

**Ghi nhớ:** **refresh** quyết định thời điểm thay đổi được tìm thấy qua search; **merge** hợp nhất Lucene segment và có thể thu hồi dữ liệu đã xóa; **flush** là hoạt động commit/translog khác với cả hai. Hãy xác nhận bằng `_count`, `_segments` và chênh lệch thống kê `_stats`, đồng thời đo throughput/latency trên workload đại diện trước khi điều chỉnh hệ thống thật.
