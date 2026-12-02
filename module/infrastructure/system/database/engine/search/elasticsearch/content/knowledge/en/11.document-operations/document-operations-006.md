# _seq_no, _primary_term và kiểm soát cập nhật đồng thời trong Elasticsearch

Khi nhiều người dùng hoặc nhiều tiến trình đồng thời chỉnh sửa cùng một document, một request gửi muộn có thể vô tình ghi đè kết quả của request gửi trước. Elasticsearch là hệ thống phân tán, nên việc sao chép document giữa primary shard và replica, failover, xử lý hàng đợi và retry càng khiến thứ tự thời gian tại client không đủ để xác định phiên bản nào mới nhất. Hai metadata **`_seq_no`** và **`_primary_term`** cho phép ứng dụng kiểm tra rằng một document **chưa bị ai thay đổi kể từ khi mình đọc nó**, trước khi ghi cập nhật.

Bài thuộc chương **Thao tác document** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Đây là phần thiết yếu khi lập chỉ mục và sửa document trong Java/Spring Boot, đồng thời liên hệ với mapping, Query DSL, refresh, shard replication, hiệu năng, bảo mật, sao lưu và thiết kế tìm kiếm nhất quán.

Sau bài học, bạn có thể:

1. Giải thích lost update, optimistic concurrency control (OCC), `_seq_no` và `_primary_term`.
2. Dùng Get API và Search API lấy **token phiên bản**, rồi gửi request Index/Update/Delete có `if_seq_no` và `if_primary_term`.
3. Thực hành tạo xung đột HTTP **409**, phân biệt lỗi xung đột với lỗi mapping, xác thực hoặc shard unavailable.
4. Chọn chính sách khi có conflict: báo người dùng, đọc lại/merge, thử lại có giới hạn, dùng script hoặc thiết kế idempotency.
5. Hiểu `retry_on_conflict` của Update API khác với retry của client, external versioning và các tác vụ `_update_by_query`/`_bulk`.
6. Áp dụng OCC vào ứng dụng Java/Spring Data Elasticsearch mà không nhầm nó với giao dịch nhiều document.

> **Phạm vi phiên bản:** Ví dụ sử dụng các REST API phổ biến trong Elasticsearch 8.19/9.x và giả định index có hỗ trợ sequence numbers. Từ các bản Elasticsearch 9.4+ và một số loại triển khai Serverless có tùy chọn thử nghiệm `index.disable_sequence_numbers`; nếu tùy chọn đó bật, các thao tác OCC bằng `if_seq_no`/`if_primary_term` không khả dụng. Luôn kiểm tra cấu hình và tài liệu của cluster đang dùng.

## 1. Bài toán thực tế: lost update

Giả sử index chứa hồ sơ một khóa học:

```json
{
  "course_id": "java-core",
  "title": "Java Core",
  "description": "Lập trình Java căn bản",
  "status": "DRAFT",
  "editor": "system"
}
```

Hai người cùng mở giao diện chỉnh sửa:

```text
Thời điểm      Người A                             Người B
-----------    ---------------------------------   ----------------------------------
t0             GET course                          GET course
               title="Java Core"                   title="Java Core"
               status="DRAFT"                      status="DRAFT"

t1             Đổi title thành "Java Nền tảng"

t2                                                 Đổi status thành "PUBLISHED"

t3             Ghi toàn bộ document                (chưa ghi)

t4                                                 Ghi toàn bộ document từ bản cũ

Kết quả cuối nếu không kiểm soát:
title="Java Core"   <-- Thay đổi của A bị ghi đè!
status="PUBLISHED"
```

Đây là **lost update**: cả hai client đều thao tác hợp lệ trên dữ liệu mà họ nhìn thấy, nhưng request B được xây từ bản cũ và thay thế toàn bộ document sau khi A vừa cập nhật.

Một số hệ thống dùng **last write wins** theo ý muốn, ví dụ trạng thái telemetry chỉ cần giá trị cuối cùng. Tuy nhiên, với nội dung bài học, số lượng tồn kho, quyền truy cập hoặc trạng thái quy trình, mất cập nhật là lỗi nghiệp vụ nghiêm trọng.

### 1.1. Ba cách tiếp cận khác nhau

| Chiến lược | Cách hoạt động | Khi thích hợp | Rủi ro |
|---|---|---|---|
| **Last write wins** | Ghi mới nhất được chấp nhận, không kiểm tra snapshot đã đọc | Dữ liệu có thể thay thế an toàn, không cần merge | Lost update |
| **Optimistic concurrency control (OCC)** | Đọc token, chỉ ghi nếu document chưa thay đổi | Nhiều người/tiến trình sửa cùng document, xung đột không quá thường xuyên | Cần xử lý HTTP 409 và quyết định của nghiệp vụ |
| **Cập nhật server-side có script** | Chạy phép biến đổi trên giá trị hiện tại trong Update API | Tăng bộ đếm, thêm phần tử hoặc thay một trường có quy tắc xác định | Retry/idempotency và invariants vẫn phải được thiết kế |

OCC không khóa document trong suốt thời gian người dùng mở form. Nó hoạt động theo kiểu **compare-and-set**: khi commit, server so token client gửi với phiên bản hiện tại; không trùng thì từ chối thay vì âm thầm ghi đè.

## 2. Ý nghĩa của `_seq_no` và `_primary_term`

### 2.1. `_seq_no`: thứ tự thao tác trên primary shard

Mỗi thao tác ghi document được primary shard phụ trách gán một **sequence number**. Sequence numbers tăng theo thứ tự thao tác tại shard để Elasticsearch biết bản cập nhật nào mới hơn và không cho một thao tác cũ ghi đè bản mới khi các thay đổi đến replica không cùng thứ tự.

Điều cần nhớ:

- `_seq_no` là **số thứ tự thao tác ở phạm vi shard**, **không** phải bộ đếm riêng của một document.
- Hai lần chỉnh sửa cùng một document có thể nhận sequence numbers cách nhau xa vì shard còn xử lý thao tác cho những document khác.
- `_seq_no` không nên được dùng làm ID nghiệp vụ, thứ tự thời gian toàn cluster hay giá trị tăng liền nhau cho mỗi document.
- Nó có thể xuất hiện trong phản hồi Index/Get/Update/Delete và, nếu yêu cầu, trong từng search hit.

### 2.2. `_primary_term`: thế hệ lãnh đạo của primary shard

`_primary_term` là số nguyên biểu thị **thế hệ primary shard**. Khi Elasticsearch bầu/promote primary mới sau sự cố hoặc thay đổi vai trò, primary term của shard có thể tăng. Nó giúp phân biệt thao tác thuộc thế hệ primary cũ với thế hệ mới.

Điều cần nhớ:

- Không phải mỗi lần sửa document đều làm tăng `_primary_term`.
- Nhiều document cùng shard có thể có cùng primary term nhưng sequence numbers khác nhau.
- Sau failover, primary term mới là tín hiệu quan trọng khi các thao tác từ primary cũ xuất hiện muộn.
- `_primary_term` không phải số replica, không phải `_version` và cũng không phải “lần edit thứ N của document”.

### 2.3. Vì sao phải dùng cả hai?

**Cặp (`_seq_no`, `_primary_term`)** được Elasticsearch sử dụng để xác định trạng thái sửa đổi mà client đã đọc và áp điều kiện **nếu chưa có thay đổi thì ghi**.

```text
                      CLIENT A
                        |
     GET /courses/_doc/java-core
                        |
              Nhận _source + token
               (_seq_no = S,
                _primary_term = T)
                        |
        Chỉnh sửa và gửi PUT/POST/DELETE
     if_seq_no=S & if_primary_term=T
                        |
                        v
                  PRIMARY SHARD
                        |
              +---------+---------+
              |                   |
        Token khớp           Token đã cũ
              |                   |
       Ghi cập nhật       HTTP 409 Conflict
       Token mới           Không ghi đè
              |                   |
              v                   v
       Trả kết quả      Ứng dụng quyết định:
                        đọc lại, merge hoặc báo lỗi
```

Ở thời điểm thực thi lệnh ghi, nếu metadata của document hiện tại không khớp điều kiện, Elasticsearch trả **HTTP 409** kèm lỗi loại version conflict. Cơ chế này bảo vệ ở **một document**; nó không thực hiện giao dịch nguyên tử xuyên nhiều document, index hoặc hệ thống ngoài Elasticsearch.

### 2.4. So sánh với `_version`

| Metadata | Có ý nghĩa gì? | Nơi thường dùng |
|---|---|---|
| `_seq_no` | Thứ tự thao tác tại shard; có thể không liên tục theo document | OCC hiện đại, replication |
| `_primary_term` | Thế hệ primary shard; gắn với failover/lãnh đạo shard | Kết hợp `_seq_no` cho OCC |
| `_version` | Version của document, có thể dùng internal/external versioning theo API | Tích hợp hệ thống có version bên ngoài, theo dõi version |
| `_id` | Định danh document trong index | Get/Index/Update/Delete; **không** tự ngăn lost update |
| `_index` | Index cụ thể chứa document | Phân biệt nơi lưu, quan trọng khi alias chuyển đích |

Elasticsearch vẫn hỗ trợ các trường hợp dùng `version` và `version_type=external`. Nhưng khi ứng dụng muốn “chỉ sửa nếu document vẫn như lúc đọc”, **`if_seq_no` kết hợp `if_primary_term`** là cách OCC được tài liệu khuyến nghị. Đừng coi `_version` là một tên khác của `_seq_no`.

## 3. API nào trả về token OCC?

### 3.1. Get API — lựa chọn chính khi biết ID

```http
GET /courses/_doc/java-core
```

Phản hồi **minh họa**:

```json
{
  "_index": "courses",
  "_id": "java-core",
  "_version": 4,
  "_seq_no": 18,
  "_primary_term": 2,
  "found": true,
  "_source": {
    "course_id": "java-core",
    "title": "Java Core",
    "description": "Lập trình Java căn bản",
    "status": "DRAFT",
    "editor": "system"
  }
}
```

Hai con số `18` và `2` chỉ minh họa; **không được hard-code** trong ứng dụng. `GET /{index}/_doc/{id}` có chế độ **realtime mặc định**, có thể nhìn thấy lần ghi đã thành công dù `_search` vẫn chưa refresh. Đây là đặc điểm hữu ích của vòng đọc-sửa-ghi. Khi có custom routing, Get/Update/Delete phải sử dụng routing nhất quán để đến đúng shard.

### 3.2. Search API — cần bật `seq_no_primary_term`

```http
GET /courses/_search?seq_no_primary_term=true
{
  "query": {
    "term": {
      "status": "DRAFT"
    }
  },
  "size": 10
}
```

Khi bật tham số này, mỗi hit có thể chứa `_seq_no` và `_primary_term` tương ứng với lần sửa đổi của document. Không bật thì đừng giả định chúng luôn có trong search hits.

**Phân biệt quan trọng:** Search là **near-real-time**; nếu document vừa sửa mà index chưa refresh, kết quả tìm kiếm có thể chưa thể hiện bản mới. Trong workflow sửa một document đã biết `_id`, dùng Get API để lấy tình trạng mới nhất thường rõ ràng hơn. Dù token lấy từ Search đã cũ, OCC vẫn có thể từ chối ghi bằng 409, nhưng UX có thể phải đọc lại.

## 4. Ba API ghi hỗ trợ điều kiện OCC

| API | Mục đích | Cách gắn token OCC |
|---|---|---|
| `PUT /{index}/_doc/{id}` | Index/thay thế toàn bộ document theo ID | `?if_seq_no=S&if_primary_term=T` |
| `POST /{index}/_update/{id}` | Cập nhật một phần hoặc chạy script trên `_source` hiện tại | `?if_seq_no=S&if_primary_term=T` |
| `DELETE /{index}/_doc/{id}` | Xóa document nếu trạng thái còn như lúc đọc | `?if_seq_no=S&if_primary_term=T` |

S và T là **số thực tế** nhận từ Get/Search/response ghi. Cần truyền **cả hai** để biểu diễn một điều kiện rõ ràng, chứ không gửi một token đơn lẻ rồi kỳ vọng Elasticsearch suy ra phần còn lại.

### 4.1. Index API: thay thế toàn bộ document

```http
PUT /courses/_doc/java-core?if_seq_no=18&if_primary_term=2
{
  "course_id": "java-core",
  "title": "Java nền tảng",
  "description": "Lập trình Java căn bản",
  "status": "DRAFT",
  "editor": "alice"
}
```

**Chỉ chạy ví dụ trên khi Get thật cho ra chính xác 18 và 2.** Nếu token khác, sửa URL theo response thật. Với Index API, JSON body được dùng làm **toàn bộ `_source` mới**; field cũ không có trong body có thể bị mất, ngay cả khi OCC thành công. OCC ngăn ghi đè **bản sửa mới của người khác**, không ngăn chính ứng dụng gửi một bản document thiếu field.

### 4.2. Update API: partial update

```http
POST /courses/_update/java-core?if_seq_no=18&if_primary_term=2
{
  "doc": {
    "title": "Java nền tảng",
    "editor": "alice"
  }
}
```

Nếu điều kiện còn đúng, `_update` merge partial `doc` vào source hiện tại, thay vì phải gửi toàn bộ document. Tuy nhiên, Update API nội bộ vẫn **lấy document, áp thay đổi và index lại kết quả**; nó không phải thao tác sửa in-place trên một ô của index Lucene. `_source` phải khả dụng cho Update API.

### 4.3. Delete API: xóa có điều kiện

```http
DELETE /courses/_doc/java-core?if_seq_no=18&if_primary_term=2
```

Chỉ xóa nếu document còn khớp token. Với màn hình duyệt xóa hoặc workflow phê duyệt, điều này giúp tránh xóa nhầm bản mà một người khác vừa sửa. Đây là thao tác **phá hủy document**, nên ví dụ trong phần này chỉ để hiểu cú pháp; lab bên dưới có một ID khác dành riêng cho xóa.

## 5. Lab chính: hai client cùng sửa một document

**Môi trường:** Kibana Dev Tools → Console, Elasticsearch 8.19/9.x, tài khoản có quyền tạo index, ghi, đọc và xóa document ở **index lab riêng**. Lab cố ý tạo request lỗi HTTP 409; đó là **kết quả mong đợi**, không phải lỗi bài học. Không chạy trên index production.

### Bước 1 — Tạo index và dữ liệu ban đầu

```http
PUT /occ_lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "course_id": {"type": "keyword"},
      "title": {"type": "text"},
      "description": {"type": "text"},
      "status": {"type": "keyword"},
      "editor": {"type": "keyword"},
      "revision_note": {"type": "keyword"}
    }
  }
}

PUT /occ_lab/_doc/course-1?refresh=wait_for
{
  "course_id": "course-1",
  "title": "Java Core",
  "description": "Lập trình Java căn bản",
  "status": "DRAFT",
  "editor": "system",
  "revision_note": "initial"
}
```

Phản hồi tạo document có `result: "created"`, `_seq_no`, `_primary_term` và `_version`. Những con số này tùy trạng thái cluster và thứ tự thao tác. Trong lab chỉ một primary, số `_seq_no` đầu tiên thường là 0, nhưng **không được mặc định** điều đó.

`number_of_replicas: 0` chỉ để chạy lab đơn node mà không có replica unassigned; production cần thiết kế chịu lỗi và backup phù hợp.

### Bước 2 — Cả Client A và Client B cùng đọc

```http
GET /occ_lab/_doc/course-1
```

Giả sử response là:

```json
{
  "_index": "occ_lab",
  "_id": "course-1",
  "_version": 1,
  "_seq_no": 0,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "course_id": "course-1",
    "title": "Java Core",
    "description": "Lập trình Java căn bản",
    "status": "DRAFT",
    "editor": "system",
    "revision_note": "initial"
  }
}
```

**Đây chỉ là ví dụ.** Hãy ghi lại **S = giá trị `_seq_no` thực tế** và **T = giá trị `_primary_term` thực tế** từ response của chính bạn. Giả sử A và B đều đã nhận được cùng S, T.

### Bước 3 — Client A ghi cập nhật với token ban đầu

Trong URL sau, **thay `<S>` và `<T>` bằng các số vừa đọc**, ví dụ `0` và `1` nếu đúng trên cluster của bạn:

```http
POST /occ_lab/_update/course-1?if_seq_no=<S>&if_primary_term=<T>
{
  "doc": {
    "title": "Java nền tảng",
    "editor": "alice",
    "revision_note": "client-A"
  }
}
```

Đây là cú pháp **template để thay số bằng tay**, chưa phải request chạy nguyên văn. Khi token đúng, A thành công với `result: "updated"`; server trả token **mới**. Đọc lại:

```http
GET /occ_lab/_doc/course-1
```

Lúc này `title` là “Java nền tảng”; `status` vẫn `DRAFT`. `_seq_no` thường tăng, `_primary_term` có thể giữ nguyên nếu không có primary failover. Ghi lại token mới **S2, T2**.

### Bước 4 — Client B ghi bằng token **cũ S, T**

B đang giữ snapshot cũ và muốn đổi `status`:

```http
POST /occ_lab/_update/course-1?if_seq_no=<S>&if_primary_term=<T>
{
  "doc": {
    "status": "PUBLISHED",
    "editor": "bob",
    "revision_note": "client-B-stale"
  }
}
```

Lưu ý vẫn dùng **S, T của bước 2**, không dùng S2, T2. Elasticsearch phải từ chối với **HTTP 409** và lỗi kiểu `version_conflict_engine_exception` vì document đã bị A sửa. Một phản hồi minh họa:

```json
{
  "error": {
    "type": "version_conflict_engine_exception",
    "reason": "version conflict, required seqNo [0], primary term [1] ..."
  },
  "status": 409
}
```

Chuỗi `reason` thực tế thay đổi theo phiên bản và tình trạng shard; không viết parser phụ thuộc vào nguyên văn thông điệp. Kết quả mong đợi là **B không ghi đè thay đổi của A**.

### Bước 5 — B giải quyết xung đột một cách có ý thức

B cần quyết định theo quy tắc nghiệp vụ: liệu `status=PUBLISHED` còn hợp lệ sau khi A đổi tiêu đề không? Giả sử có.

1. B chạy `GET /occ_lab/_doc/course-1` để đọc bản hiện tại.
2. B so với snapshot cũ, xác định field nào thay đổi và điều kiện phê duyệt có còn đúng.
3. B áp patch `status` lên bản mới **sau khi người dùng/quy tắc nghiệp vụ chấp nhận**.
4. B gửi request có token **S2, T2** của bản mới.
5. Nếu lại 409, giới hạn số lần retry, báo xung đột hoặc yêu cầu người dùng tải lại.

```http
POST /occ_lab/_update/course-1?if_seq_no=<S2>&if_primary_term=<T2>
{
  "doc": {
    "status": "PUBLISHED",
    "editor": "bob",
    "revision_note": "client-B-merged"
  }
}
```

Nếu vẫn không có thay đổi cạnh tranh khác, response thành công. Kiểm tra:

```http
GET /occ_lab/_doc/course-1
```

Kết quả kỳ vọng: `title` của A được giữ và `status` của B được áp. OCC bảo vệ cơ sở cho **quyết định merge**, không tự quyết định field nào là đúng.

### Bước 6 — Thử xóa có điều kiện trên một document riêng

```http
PUT /occ_lab/_doc/temp-1?refresh=wait_for
{
  "course_id": "temp-1",
  "title": "Tài liệu tạm",
  "description": "Dùng để thử delete",
  "status": "DRAFT",
  "editor": "system",
  "revision_note": "temp"
}

GET /occ_lab/_doc/temp-1
```

Ghi S3, T3 từ Get. Sau đó:

```http
DELETE /occ_lab/_doc/temp-1?if_seq_no=<S3>&if_primary_term=<T3>
```

Nếu chưa có ghi xen vào, xóa thành công. Nếu người khác vừa sửa `temp-1`, request xóa bị từ chối 409. Với custom routing, nhớ gửi cùng `routing` đã dùng lúc tạo.

### Bước 7 — Dọn index lab

```http
DELETE /occ_lab
```

Chỉ xóa index do bạn tạo cho bài học, sau khi không còn cần dữ liệu. **Không** chạy lệnh này trên production hoặc tài nguyên dùng chung.

## 6. `retry_on_conflict` khác với CAS và retry của client

Update API có tham số `retry_on_conflict`, ví dụ:

```http
POST /occ_lab/_update/course-1?retry_on_conflict=3
{
  "doc": {
    "editor": "automation"
  }
}
```

Trong ví dụ trên, nếu Update API gặp conflict nội bộ khi đọc/sửa/index document, Elasticsearch có thể **đọc lại bản hiện tại và thử áp update** tối đa theo số lần cấu hình. Tham số mặc định là 0. Nó hữu ích khi phép cập nhật đơn giản có thể áp lại lên source mới mà không làm sai nghiệp vụ.

**Điểm khác biệt:**

| Phương pháp | Elasticsearch có thể tự đọc lại/đánh giá update? | Dành cho |
|---|---|---|
| `if_seq_no` + `if_primary_term` | Chỉ chấp nhận khi token **cụ thể** khớp; stale token bị 409 | Ghi trên snapshot mà client đã kiểm tra |
| `retry_on_conflict` của Update API | Có thể thử lại việc update trong server khi gặp conflict | Partial update/script chấp nhận áp lên bản source mới |
| Client retry cùng request CAS sau HTTP 409 | **Không có ích** nếu vẫn dùng token cũ | Phải GET lại, merge/recompute và tạo token mới |
| Client retry sau timeout/network error | Phụ thuộc request đã được áp chưa và thao tác có idempotent không | Cần chính sách retry + idempotency rõ ràng |

Không lấy `retry_on_conflict=10` làm giải pháp chung cho việc **hai người dùng cùng sửa một form**: nó không hỏi người dùng về xung đột giữa các ý định chỉnh sửa. Nếu B gửi partial `doc` chứa giá trị cũ cho cùng field mà A vừa sửa, retry có thể dẫn tới **last write wins** trên field đó.

### 6.1. Script update: tránh vòng GET rồi ghi ở client cho phép cộng

Khi nhiều sự kiện làm tăng bộ đếm, tránh quy trình mỗi client GET count rồi PUT count+1 từ snapshot cũ:

```http
POST /occ_lab/_update/course-1?retry_on_conflict=3
{
  "script": {
    "source": "ctx._source.view_count = (ctx._source.view_count == null ? 0 : ctx._source.view_count) + params.inc",
    "lang": "painless",
    "params": {
      "inc": 1
    }
  }
}
```

Với trường `view_count` chưa khai báo trong mapping lab, Elasticsearch có thể dynamic-map số này thành numeric tùy thiết lập; trên production nên **khai báo mapping** và giữ type nhất quán trước. Script được chạy dựa trên source hiện tại của lần update và có thể được chạy lại trong retry nội bộ. Nó giúp tránh lost update do đọc count trên client rồi đặt bằng một giá trị cũ.

**Cảnh báo idempotency:** phép cộng `+1` không **idempotent** nếu client gửi lại cùng một event sau khi request trước đã được server áp nhưng phản hồi bị mất. `retry_on_conflict` không cấp bảo đảm exactly-once đối với event trùng lặp. Khi cần đếm chính xác tác vụ hoặc thanh toán, thiết kế **event ID**, deduplication, transaction/outbox tại nguồn dữ liệu phù hợp thay vì tin vào retry.

### 6.2. `detect_noop`

`_update` có mặc định `detect_noop: true` cho partial update: nếu patch không đổi giá trị, API có thể trả `result: "noop"`. `noop` là tín hiệu về việc không có thay đổi được ghi, **không** phải bằng chứng rằng request ban đầu chưa từng được nhận. Đừng tự suy diễn sequence number luôn tăng sau mọi lệnh `_update`.

## 7. Index API, Update API và thao tác tạo mới có điều kiện

| Nhu cầu | API phù hợp | Điều cần chú ý |
|---|---|---|
| **Tạo duy nhất một lần** theo ID | `PUT /{index}/_create/{id}` hoặc `PUT /{index}/_doc/{id}?op_type=create` | Nếu ID đã tồn tại, conflict; không cần GET trước để tránh race |
| Ghi/ghi đè **toàn bộ** source | `PUT /{index}/_doc/{id}` | Không OCC thì có thể overwrite thay đổi đồng thời |
| Ghi đè khi đúng snapshot vừa đọc | Index API + `if_seq_no`/`if_primary_term` | Server kiểm tra trước khi thay source |
| Cập nhật một vài field | `POST /{index}/_update/{id}` với `doc` | Partial merge, nội bộ reindex; cần `_source` |
| Tăng bộ đếm dựa trên giá trị hiện tại | `_update` với Painless script | Cân nhắc `retry_on_conflict` và event idempotency |
| Xóa khi đúng snapshot đã duyệt | Delete API + cặp token | Nếu vừa bị sửa, 409 thay vì xóa âm thầm |
| Nạp nhiều thao tác | `POST /_bulk` | Mỗi item có thể thành công/thất bại độc lập |

### 7.1. Tạo document mới bằng `op_type=create`

Nếu hai client cùng tạo `course-2`, một request `_create` có thể thành công; request kia nhận conflict thay vì ghi đè. Đây là cách ngăn **duplicate ID** khi cần “chỉ tạo nếu chưa có”.

```http
PUT /occ_lab/_create/course-2
{
  "course_id": "course-2",
  "title": "Spring Boot căn bản",
  "description": "Giới thiệu Spring Boot",
  "status": "DRAFT",
  "editor": "system",
  "revision_note": "created"
}
```

Lặp lại chính request trên sẽ báo conflict nếu document còn tồn tại. Đây là kiểm soát điều kiện **tồn tại**, khác với kiểm soát **snapshot đã đọc** qua `if_seq_no`/`if_primary_term`. Trong data stream, thao tác index trực tiếp thường chỉ cho phép **create**; Update/Delete cần nhắm đến backing index phù hợp theo tài liệu API.

### 7.2. `refresh` không thay thế OCC

Elasticsearch phân biệt:

- **Write success/acknowledgement:** thao tác ghi được chấp nhận, phản hồi chứa token mới.
- **Search visibility:** document trở nên nhìn thấy bởi `_search` sau refresh (near-real-time).
- **Get realtime:** Get theo ID mặc định có thể thấy thay đổi trước lúc search refresh.
- **Concurrent write protection:** điều kiện `if_seq_no`/`if_primary_term`.

`refresh=wait_for` có thể chờ search visibility, nhưng **không ngăn lost update** nếu client ghi đè không kèm token. Ngược lại, OCC có thể hoạt động đúng dù ngay sau ghi Search chưa thấy bản mới. Không trộn khái niệm consistency/visibility này với replica count hoặc tính bền vững của snapshot.

## 8. OCC trong Bulk API và Update by Query

### 8.1. Bulk API: kiểm soát tại từng item

Bulk nhận **NDJSON** (newline-delimited JSON), mỗi dòng metadata xác định thao tác, tiếp theo là dòng source/update payload nếu thao tác cần body. Có thể đặt `if_seq_no`/`if_primary_term` trên metadata của từng action phù hợp.

Ví dụ **minh họa** hai thao tác Index và Update:

```http
POST /_bulk
{"index":{"_index":"occ_lab","_id":"course-1","if_seq_no":12,"if_primary_term":1}}
{"course_id":"course-1","title":"Java mở rộng","description":"Nâng cao","status":"DRAFT","editor":"bulk","revision_note":"bulk-index"}
{"update":{"_index":"occ_lab","_id":"course-2","if_seq_no":13,"if_primary_term":1}}
{"doc":{"editor":"bulk"}}
```

**Số 12/1 và 13/1 chỉ là ví dụ; phải dùng token thật từ từng document nếu chạy.** Bulk response có trường `errors` tổng và `items` chi tiết. HTTP 200 cho **toàn bulk** không bảo đảm mọi item đều thành công; một item có thể trả `status:409` trong khi item khác thành công. Ứng dụng cần phân loại và xử lý **theo từng item**.

Đối với bulk `update`, metadata còn có thể hỗ trợ `retry_on_conflict`. Không nên bật retry mù trên các update yêu cầu bảo toàn snapshot của người dùng. Với bulk index/delete, kiểm tra API đúng phiên bản về thuộc tính điều kiện và permission.

### 8.2. Update by Query: xung đột theo snapshot khi quét nhiều document

`POST /{index}/_update_by_query` truy vấn các document khớp một điều kiện, lấy snapshot ban đầu rồi cập nhật thành nhiều batch. Nếu document bị thay đổi sau khi snapshot được lấy, thao tác với document đó có thể gặp version conflict.

```http
POST /occ_lab/_update_by_query?conflicts=proceed&wait_for_completion=true
{
  "query": {
    "term": {
      "status": "DRAFT"
    }
  },
  "script": {
    "source": "ctx._source.revision_note = params.note",
    "lang": "painless",
    "params": {
      "note": "batch-reviewed"
    }
  }
}
```

`conflicts=proceed` nghĩa là **đếm và bỏ qua document xung đột, tiếp tục xử lý document khác**, không phải ép ghi đè hoặc tự merge. Response chứa `version_conflicts`, `updated`, `failures`. Dù một batch gặp lỗi sau đó, các document đã update thành công **không được rollback tập thể**. Đây không phải transaction nhiều document.

Khi dùng `conflicts=abort` (mặc định), tác vụ dừng khi gặp version conflict theo quy tắc API. Các thao tác đã thành công trước đó vẫn giữ kết quả. Cần báo cáo tỉ lệ conflict và quyết định có cần chạy lại theo danh sách document còn thiếu.

### 8.3. Delete by Query và Reindex

Các tác vụ `_delete_by_query` và `_reindex` cũng có xử lý conflict và kết quả theo batch, nhưng mục đích khác nhau. `_delete_by_query` có thể xóa nhiều document đã khớp query; phải giới hạn mục tiêu cẩn thận. `_reindex` sao chép dữ liệu từ source sang destination và có quy tắc external versioning riêng.

Không suy rằng `conflicts=proceed` biến mọi tác vụ thành an toàn; nó có thể **bỏ qua phần dữ liệu đang bị sửa**, tạo kết quả chưa đầy đủ. Khi migrate mapping/analyzer/vector fields, phải kiểm tra số document, tính nhất quán của dữ liệu và những ghi phát sinh trong lúc reindex, trước khi đổi alias.

## 9. External versioning: tình huống khác OCC bằng token Elasticsearch

Một hệ thống có **database nguồn** và Elasticsearch chỉ là search index có thể muốn dùng **revision/sequence từ nguồn** để bỏ qua sự kiện đến sai thứ tự. Ví dụ DB phát ra event phiên bản 7 và 8; vì network, event 8 đến Elasticsearch trước event 7. Nếu cứ Index thông thường, event 7 đến sau sẽ ghi đè dữ liệu mới.

Index API hỗ trợ:

```http
PUT /occ_lab/_doc/course-3?version=8&version_type=external
{
  "course_id": "course-3",
  "title": "Java phiên bản 8",
  "description": "Đồng bộ từ database",
  "status": "PUBLISHED",
  "editor": "db-sync",
  "revision_note": "source-rev-8"
}
```

Với `version_type=external`, Elasticsearch chỉ chấp nhận nếu version được cung cấp **lớn hơn** version của document hiện tại (hoặc document chưa tồn tại theo quy tắc API). Nếu event revision 7 đến sau, nó bị từ chối conflict.

```http
PUT /occ_lab/_doc/course-3?version=7&version_type=external
{
  "course_id": "course-3",
  "title": "Java phiên bản 7",
  "description": "Dữ liệu cũ",
  "status": "DRAFT",
  "editor": "db-sync",
  "revision_note": "source-rev-7"
}
```

**Dự kiến:** 409 vì version 7 thấp hơn version đã lưu là 8. Cần quản lý version tăng đơn điệu **theo document** tại nguồn. External versioning không thể được sử dụng tùy tiện cùng với một hệ thống ghi trực tiếp khác không theo cùng quy ước revision.

| Khía cạnh | OCC `if_seq_no`/`if_primary_term` | `version_type=external` |
|---|---|---|
| Ai sinh token/version? | Elasticsearch | Nguồn bên ngoài (DB, CDC, event log…) |
| Mục đích chính | Kiểm tra document chưa thay đổi kể từ lần đọc | Từ chối các bản snapshot/event cũ tới không đúng thứ tự |
| Có cần GET trước không? | Thường cần để lấy token | Không bắt buộc nếu nguồn đã sinh version |
| Điều kiện thành công | Token cặp khớp bản hiện tại | Version mới **lớn hơn** version hiện tại |
| Dùng cho mọi Update API script? | Cặp token hỗ trợ Update API | External versioning chủ yếu trên Index/Bulk index theo hợp đồng API; không mặc định dùng cho `_update` |
| Cần quản lý xóa và tái tạo? | Có, theo trạng thái document hiện tại | Có, phải quản lý tombstone/version của nguồn và cửa sổ giữ thông tin xóa |

Chế độ `external_gte` cho phép version **bằng hoặc cao hơn**, nhưng tài liệu Elastic cảnh báo rằng dùng sai có thể gây **mất dữ liệu**: hai payload khác nhau với cùng version có thể ghi đè nhau. Chỉ dùng khi điều kiện idempotency và nguồn dữ liệu được xác minh nghiêm ngặt.

## 10. Failure, failover và phạm vi bảo đảm

### 10.1. Vì sao primary term quan trọng trong cluster phân tán?

```text
Client X ----> Primary P (term T) ----> Replica R
                  |
               Node lỗi
                  v
              Replica R được promote
              làm primary mới (term T+1)
                  |
Client Y ----> Primary mới ----> ghi thao tác tiếp theo
```

Khi primary thay đổi, term mới giúp phân biệt thế hệ primary. Một request chứa token cũ từ phiên bản document trước failover không được mặc nhiên áp lên document đã sửa ở thế hệ mới. Elasticsearch phối hợp `_seq_no` và `_primary_term` để tránh cập nhật lỗi thời.

**Không lấy `_primary_term` làm bằng chứng node nào đang là primary** hoặc thời điểm chính xác node fail; đây là metadata nội bộ của phiên bản thao tác. Số term có thể lớn hơn 1 trong lab lâu chạy hoặc sau failover, vì vậy không đoán giá trị.

### 10.2. OCC bảo vệ điều gì và không bảo vệ điều gì?

OCC giúp **phát hiện stale write trên một document** khi có token và metadata phù hợp. Nó không:

- Cấp khóa trên document cho đến khi người dùng nhấn Lưu.
- Bảo đảm mỗi yêu cầu HTTP được xử lý **đúng một lần** nếu retry sau mất kết nối.
- Cung cấp ACID transaction xuyên nhiều document, index, DB, message queue hoặc API ngoài.
- Tự giải quyết **business invariants** như “không được bán quá số lượng tồn kho” trên nhiều document.
- Thay thế phân quyền, TLS, backup/snapshot, replica và kiểm thử restore.
- Bảo đảm `_search` ngay lập tức nhìn thấy document mới trước refresh.
- Tự merge những thay đổi xung đột trên cùng field.

Một phương án “đọc A, đọc B, rồi cập nhật cả hai nếu đủ điều kiện” cần điều phối ngoài Elasticsearch nếu invariant phải đúng **nguyên tử** giữa hai tài nguyên. Với dữ liệu tài chính/đơn hàng, database nguồn có transaction và Elasticsearch là read model thường là kiến trúc dễ kiểm soát hơn.

### 10.3. Index alias và custom routing

Cặp token OCC có ý nghĩa trong **phạm vi document thực tế**. Nếu ứng dụng đọc từ alias trỏ `courses-v1` rồi alias được chuyển sang `courses-v2` trước khi ghi, không được giả định token cũ an toàn cho index mới. Tên index cụ thể, ID và routing (nếu dùng) cần được liên kết với snapshot được đọc. Khi có migration alias, ứng dụng phải có quy tắc xử lý request đang mở hoặc đọc lại trên index đích trước khi ghi.

Nếu custom routing được dùng khi index, thì Get/Update/Delete phải mang **đúng routing**; nếu không, có thể truy cập sai shard hoặc nhận 404 và làm sai quy trình OCC. Đừng hiểu lỗi 404 do routing như bằng chứng document thực sự không tồn tại ở mọi shard.

## 11. Chiến lược xử lý HTTP 409 trong Java/Spring Boot

Khi một REST API của ứng dụng nhận yêu cầu lưu document, có thể triển khai quy trình:

```text
GET /courses/{id} từ Elasticsearch
        |
 Trả form + token (seqNo, primaryTerm)
        |
 Người dùng sửa dữ liệu
        |
 PUT /api/courses/{id} cùng token
        |
 Backend validate quyền + body
        |
 Gửi Update/Index có cặp token
        |
  +-----+---------------------------+
  |                                 |
 Success                           HTTP 409
  |                                 |
 Trả document/token mới        GET bản mới, so diff
                                    |
                       +------------+-------------+
                       |                          |
                 Merge được theo quy tắc      Cùng field/ý định xung đột
                       |                          |
                 Retry token mới            Trả 409 cho frontend
                       |                    và dữ liệu hiện tại
                       v                          |
                Thành công                  Người dùng quyết định
```

### 11.1. Dữ liệu request cần mang theo

Ví dụ REST DTO do ứng dụng tự định nghĩa:

```json
{
  "title": "Java Nền tảng",
  "status": "DRAFT",
  "expectedSeqNo": 18,
  "expectedPrimaryTerm": 2
}
```

Hai trường `expected*` là **metadata kiểm soát concurrency của ứng dụng**, không phải field cần lưu vào `_source`. Backend phải kiểm tra quyền sửa, giá trị field và danh tính tài khoản. Không cho người dùng sửa tùy tiện trường `editor`/`owner` chỉ bằng cách gửi trong body. OCC không phải lớp xác thực/ủy quyền.

### 11.2. Java API Client: Get rồi Update có điều kiện

Một ví dụ Java định hướng sử dụng **Elasticsearch Java API Client** (bỏ qua khởi tạo client, dependency và lớp `Course`):

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.GetResponse;
import co.elastic.clients.elasticsearch.core.UpdateResponse;
import co.elastic.clients.elasticsearch._types.ElasticsearchException;

GetResponse<Course> current = client.get(
    g -> g.index("occ_lab").id("course-1"),
    Course.class
);

if (!current.found()) {
    throw new IllegalStateException("Course not found");
}

long seqNo = current.seqNo();
long primaryTerm = current.primaryTerm();

try {
    UpdateResponse<Course> updated = client.update(
        u -> u.index("occ_lab")
              .id("course-1")
              .ifSeqNo(seqNo)
              .ifPrimaryTerm(primaryTerm)
              .doc(new CoursePatch("Java nền tảng")),
        Course.class
    );
    // Dùng updated.seqNo()/updated.primaryTerm() nếu cần tiếp tục cập nhật.
} catch (ElasticsearchException e) {
    if (e.status() == 409) {
        // Đọc lại, so sánh thay đổi, báo conflict hoặc merge theo nghiệp vụ.
    } else {
        throw e;
    }
}
```

**Điểm cần kiểm tra khi biên dịch:** API getters, xử lý nullable metadata và serializer của `CoursePatch` có thể khác theo phiên bản client; đoạn trên thể hiện ý tưởng, **không phải chương trình độc lập**. Trong hệ thống thật, với form gửi token đã đọc **từ lần render trang trước đó**, backend phải dùng token do frontend gửi, **không GET lại ngay trước Update rồi lấy token mới một cách vô điều kiện**, vì làm vậy bỏ qua việc phát hiện form đã cũ.

Nên có hai luồng tách biệt:

1. **Lúc mở form:** GET source + token và trả cho người dùng.
2. **Lúc lưu:** kiểm tra token form; gửi conditional Update; nếu 409 thì trả conflict/merge, **không tự thay token bằng giá trị mới rồi ghi đè**.

### 11.3. Spring Data Elasticsearch

Với Spring Data Elasticsearch, có thể dùng `ElasticsearchOperations`, các lớp metadata/versioning hoặc gọi Java API Client cho thao tác cần tham số `if_seq_no`/`if_primary_term` chính xác. API cụ thể phụ thuộc release train Spring Data và phiên bản Elasticsearch, nên kiểm thử integration thay vì suy ra `@Version` luôn tương đương hoàn toàn với cơ chế cặp token.

Nếu ứng dụng dùng `@Version` và cơ chế optimistic locking của Spring Data, hãy phân biệt **version field theo abstraction của framework** với token Elasticsearch trong REST API. Nếu yêu cầu bảo toàn form theo snapshot từ Get API, cần xác minh ORM/SDK có truyền đúng điều kiện mà bạn mong đợi.

Một controller ứng dụng có thể trả HTTP **409 Conflict** với body được thiết kế rõ:

```json
{
  "code": "COURSE_CONCURRENT_MODIFICATION",
  "message": "Tài liệu đã được cập nhật bởi một người khác.",
  "current": {
    "title": "Java nền tảng",
    "status": "DRAFT"
  }
}
```

Không trả nguyên văn thông báo lỗi nội bộ Elasticsearch chứa hạ tầng hoặc dữ liệu nhạy cảm cho người dùng cuối. Chỉ trả dữ liệu hiện tại mà tài khoản có quyền nhìn thấy.

### 11.4. Retry có giới hạn

Nếu tự retry sau conflict vì nghiệp vụ cho phép tự merge:

- Giới hạn số lần (ví dụ 2–3 lần, tùy workload).
- Mỗi lần **đọc lại**, kiểm tra lại business rule, lấy token mới, xây request mới.
- Đo và log tỷ lệ conflict, số lần retry, latency p95/p99 và lỗi cuối cùng.
- Khi conflict lặp lại, trả trạng thái để người dùng quyết định thay vì retry vô hạn.
- Với retry do HTTP 429/503/network timeout, phân loại riêng và kiểm tra **idempotency**; không gom tất cả lỗi thành version conflict.

## 12. Giám sát và troubleshooting

| Biểu hiện | Cách hiểu khả dĩ | Bước kiểm tra |
|---|---|---|
| `HTTP 409` + `version_conflict_engine_exception` | Token hoặc version gửi không còn khớp trạng thái hiện tại | GET bằng đúng index/ID/routing; so token và nguồn đã thay đổi |
| `HTTP 404` từ GET/Update/Delete | Không có document ở index/shard được target hoặc routing/alias sai | Kiểm tra ID, index alias, backing index, custom routing và quyền |
| `HTTP 400` do mapping/script | Payload, mapping hoặc Painless script sai | Đọc `error.type`/`error.reason`, kiểm tra field/kiểu |
| `HTTP 401/403` | Chưa xác thực hoặc thiếu đặc quyền đọc/ghi/xóa | Kiểm tra API key, role và index privileges |
| `HTTP 429` hoặc queue/rejection cao | Cluster bị giới hạn tài nguyên, quá nhiều request đồng thời | Theo dõi thread pool, heap/CPU/I/O; backoff hợp lý |
| Update thành công nhưng Search chưa thấy thay đổi | Chưa refresh; Get realtime có thể thấy ngay | Kiểm tra Get, refresh interval; `refresh=wait_for` khi thật sự cần |
| Bulk HTTP 200 nhưng một số document không cập nhật | Item-level 409/400/429 | Xem `errors` và `items[*].status/error`, retry có chọn lọc |
| `_update_by_query` báo `version_conflicts > 0` | Document bị sửa trong quá trình chạy batch | Xem `conflicts`, log số lượng bỏ qua; chạy lại theo chiến lược |
| Sau failover term khác trước | Thế hệ primary thay đổi | Đọc token mới, kiểm tra shard health và quyền ghi |
| OCC params bị reject dù đúng cú pháp | Index có thể tắt sequence numbers trong phiên bản hỗ trợ tùy chọn này | Đọc `index.disable_sequence_numbers` và version/triển khai |
| Retry script tăng số đếm hai lần | Request trước thành công nhưng phản hồi mất; client gửi lại | Thiết kế event ID/dedup/idempotent command |
| Token cũ từ alias áp lên index khác | Alias đã được chuyển khi người dùng giữ form | Liên kết token với concrete index/epoch, đọc lại sau migration |

### 12.1. Phân biệt HTTP 409 với lỗi hạ tầng

409 phản ánh **xung đột về phiên bản/trạng thái** trong những API hỗ trợ OCC. Nó không nhất thiết là “cluster lỗi”. Server có thể vận hành bình thường và từ chối stale write đúng thiết kế. Ngược lại, 503 hoặc lỗi shard unavailable là sự cố cần xử lý availability, không thể tự biến thành “thử lại với token mới” mà bỏ qua tính nhất quán.

Theo dõi các chỉ số:

| Chỉ số | Vì sao hữu ích |
|---|---|
| OCC conflict rate | Nhiều người/worker cùng sửa một ID hay không? |
| Retry per update | Có contention liên tục hoặc vòng retry sai? |
| Bulk item failures by status | Có bỏ sót item conflict dù bulk HTTP thành công? |
| p95/p99 request latency | Retry và conflict có làm chậm trải nghiệm lưu không? |
| Document write QPS theo ID/domain | Hot document có phải điểm nghẽn không? |
| Node search/index thread pool rejected | Cluster có bị quá tải ngoài xung đột logic? |
| Version từ DB nguồn | Event có đến sai thứ tự, bị replay hoặc trùng ID không? |

Elasticsearch cung cấp các API quan sát:

```http
GET /_cluster/health
GET /_cat/shards/occ_lab?v=true
GET /occ_lab/_stats
GET /_nodes/stats/indices,thread_pool
```

Các API này phục vụ chẩn đoán; chúng **không thay thế** log ứng dụng ghi lại expected token, document ID đã được mã hóa/ẩn thông tin nhạy cảm, trạng thái 409 và quyết định retry. Tránh log nguyên `_source` nếu chứa dữ liệu cá nhân.

## 13. Những nhầm lẫn nên tránh

1. **“`_seq_no` là số lần sửa riêng của document.”** Sai: số thứ tự thao tác ở phạm vi **primary shard**, nên không liên tục theo document.
2. **“Chỉ cần `_seq_no`, không cần `_primary_term`.”** Không đầy đủ: OCC dựa trên **cặp token**; term phân biệt thế hệ primary.
3. **“`_primary_term` tăng sau mỗi lần ghi.”** Sai: nó liên quan thế hệ primary, thường chỉ thay đổi khi đổi lãnh đạo shard.
4. **“Có `refresh=wait_for` thì không mất cập nhật.”** Sai: refresh chỉ ảnh hưởng khả năng search nhìn thấy dữ liệu, không kiểm tra snapshot.
5. **“`retry_on_conflict` tự merge mọi xung đột người dùng.”** Sai: nó thử lại cập nhật theo logic server, không hiểu ý định nghiệp vụ.
6. **“`_update` sửa tại chỗ nên không có conflict.”** Sai: update nội bộ đọc source và index lại kết quả; có thể gặp conflict.
7. **“Bulk trả HTTP 200 nghĩa là mọi item đều thành công.”** Sai: phải đọc `errors` và kết quả từng item.
8. **“GET document mới nhất rồi luôn ghi, như vậy đã làm OCC.”** Sai nếu snapshot người dùng đã cũ: phải kiểm tra token **từ lúc người dùng đọc dữ liệu**.
9. **“Có OCC thì request chỉ chạy một lần.”** Sai: nó không giải quyết exactly-once khi client retry sau timeout.
10. **“OCC đảm bảo nguyên tử giữa hai document.”** Sai: điều kiện áp dụng cho từng document, không phải transaction đa tài nguyên.
11. **“Có thể áp token index v1 sang index v2 sau khi đổi alias.”** Không an toàn; token phải gắn với đúng logical document được đọc.
12. **“Mọi index Elasticsearch 9.x đều bắt buộc có sequence numbers.”** Không còn đúng trong một số bản/triển khai hỗ trợ `index.disable_sequence_numbers`.

## 14. Bài tập tự kiểm tra

**Câu 1.** Hai client đọc cùng `_seq_no=7`, `_primary_term=1`. A ghi thành công và server trả `_seq_no=8`. B dùng 7/1 để ghi thì điều gì xảy ra?  
*Đáp án:* B bị HTTP 409 do token cũ. B cần đọc lại, giải quyết conflict rồi gửi token mới nếu còn hợp lệ.

**Câu 2.** Index có một shard. Cập nhật document A từ `_seq_no=20`; giữa hai lần cập nhật A có ba thao tác trên document B. Lần cập nhật mới của A có nhất thiết `_seq_no=21` không?  
*Đáp án:* Không. Sequence numbers gắn với các thao tác ở **shard**, có thể nhảy nhiều số giữa hai lần sửa A.

**Câu 3.** Tại sao không thể chỉ dùng `_primary_term` để phát hiện hai người cùng sửa document khi không có failover?  
*Đáp án:* Term có thể giữ nguyên dù rất nhiều thao tác trên shard; cần cả `_seq_no`.

**Câu 4.** Backend nhận form có token cũ, nhưng trước khi ghi nó GET lại token mới rồi bỏ qua token form. OCC có còn bảo vệ thay đổi đang giữ trên màn hình không?  
*Đáp án:* Không theo ý định form. Backend phải đối chiếu với snapshot lúc user đọc, hoặc merge/validation rõ ràng.

**Câu 5.** Khi nào nên dùng `retry_on_conflict`?  
*Đáp án:* Khi Update API có logic có thể áp lại trên source mới và chấp nhận kết quả, ví dụ một số script increment; không thay thế quyết định người dùng ở xung đột form.

**Câu 6.** Cộng `view_count += 1` qua script có an toàn nếu client gửi lại event vì mất phản hồi không?  
*Đáp án:* Không tự động. Cần event idempotency/dedup để tránh tăng hai lần.

**Câu 7.** Bulk có 100 item, response HTTP 200 và `errors=true`, có thể coi 100 item thành công không?  
*Đáp án:* Không. Phải kiểm tra từng `items[*].status`/`error`; xử lý 409 riêng với lỗi hạ tầng.

**Câu 8.** Database phát event version 10 rồi 9 đến Elasticsearch theo thứ tự ngược. Cơ chế nào giúp tránh event 9 ghi đè event 10?  
*Đáp án:* External versioning với version tăng từ nguồn theo đúng quy ước và Index API.

**Câu 9.** Nếu `_search` chưa nhìn thấy lần cập nhật nhưng GET theo ID đã thấy, có phải OCC hỏng không?  
*Đáp án:* Không. Đây thường là khác biệt refresh/near-real-time search so với realtime Get.

**Câu 10.** Một thao tác yêu cầu cập nhật hai document cùng lúc sao cho hoặc cả hai thành công hoặc không cái nào được đổi. OCC của Elasticsearch có đáp ứng trực tiếp không?  
*Đáp án:* Không. Cần kiến trúc transaction/điều phối ở hệ thống phù hợp.

## 15. Tài liệu tham khảo chính thức

1. [Elasticsearch — Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control).
2. [Get document API — realtime và metadata `_seq_no`/`_primary_term`](https://www.elastic.co/docs/api/elasticsearch/operation/operation-get).
3. [Index API — conditional index và external versioning](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index).
4. [Update API — partial update, script, `retry_on_conflict`, conditional update](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update).
5. [Delete API — conditional delete](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete).
6. [Search API — `seq_no_primary_term=true`](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search).
7. [Bulk API — NDJSON, conditional metadata, item errors](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk).
8. [Update by Query API — snapshot, version conflict, `conflicts=proceed`](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update-by-query).
9. [Delete by Query API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete-by-query) và [Reindex API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-reindex).
10. [General index settings — `index.disable_sequence_numbers` ở một số bản mới](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules).
11. [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) và [Spring Data Elasticsearch Reference](https://docs.spring.io/spring-data/elasticsearch/reference/).
12. [Elasticsearch security privileges](https://www.elastic.co/docs/reference/elasticsearch/security-privileges).
13. [Near real-time search và refresh](https://www.elastic.co/docs/manage-data/data-store/near-real-time-search).

**Tổng kết:** Khi người dùng hoặc nhiều worker cùng sửa document, hãy lưu **cặp token từ thời điểm đọc**, truyền nó vào điều kiện `if_seq_no`/`if_primary_term` và xử lý 409 theo nghiệp vụ. Dùng `retry_on_conflict` cho những biến đổi server-side được phép thử lại và `external versioning` khi nguồn khác quản lý thứ tự sự kiện. Không dùng một trong những cơ chế đó để thay thế transaction nhiều tài nguyên hoặc idempotency của request.
