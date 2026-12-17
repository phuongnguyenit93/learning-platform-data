# Truyền tham số và metadata thay vì truyền dataset lớn qua bộ điều phối

## 1. Bộ điều phối cần biết chạy gì, dữ liệu cần có nơi lưu riêng

Một task đọc vài trăm triệu rows rồi `return dataframe` cho task sau khiến bộ điều phối trở thành nơi vận chuyển dữ liệu. Dataset có thể bị serialize, ghi vào metadata database hoặc backend trung gian, đọc lại nhiều lần khi retry và kéo về worker downstream chỉ để tiếp tục ghi sang hệ khác.

Cách bàn giao nên là:

```text
Task A:
  đọc/ghi dữ liệu trong data storage
  hoàn tất artifact hoặc table version
  trả một message nhỏ mô tả kết quả đã công bố

Task B:
  nhận message nhỏ
  xác minh contract
  đọc dữ liệu trực tiếp từ data storage bằng quyền của task
```

Trong module **DATA_ENGINEERING**, pattern này áp dụng cho luồng thu thập, kho dữ liệu/lakehouse, Spark jobs, dbt models, quality checks và tác vụ DataOps. Nó giúp tách năng lực tính toán/lưu trữ dữ liệu khỏi metadata dùng để điều phối.

“Truyền đường dẫn” mới là bước đầu. Một đường dẫn sai, chưa ghi xong, trỏ vào dữ liệu thay đổi hoặc chỉ tồn tại trên ổ cục bộ của worker vẫn làm pipeline thiếu tin cậy. Cần thiết kế **contract tham chiếu dữ liệu**: identity, vị trí, phiên bản, phạm vi input, trạng thái công bố, schema và cách xác minh.

Các tên bucket, dataset, ngày và số liệu trong bài đều là ví dụ học tập, không là tài nguyên thật của tổ chức. Lab dùng Python thuần với object store giả lập trong bộ nhớ; mẫu Airflow/Spark/dbt là sơ đồ tích hợp. Chưa thực thi các chương trình khi soạn tài liệu.

## 2. Những gì nên đi qua ranh giới task

### 2.1. Bốn loại thông tin

| Loại | Ví dụ | Mục đích |
|---|---|---|
| Tham số yêu cầu | Dataset orders, khoảng dữ liệu UTC, transform version | Chỉ định công việc cần làm |
| Tham chiếu input | Manifest URI + checksum, table snapshot/version | Chốt dữ liệu phải đọc |
| Metadata kết quả | Artifact ID, row count, schema version, trạng thái | Xác minh và điều phối bước sau |
| Identity vận hành | Logical run, task/attempt, external job ID | Trace, retry, reconcile |

Dataset rows, file bytes, Spark DataFrame, pandas DataFrame hoặc một list chứa hàng triệu records không thuộc message bàn giao này.

Một scalar nhỏ có thể là output hợp lệ nếu contract quy định, chẳng hạn `row_count=3` hoặc `quality_status="passed"`. Không phải mọi giá trị nhỏ đều được phép lộ: tổng doanh thu, min/max hoặc sample rows có thể nhạy cảm dù chỉ vài bytes.

### 2.2. Tham số khác kết quả đã quan sát

```text
Request:
  muốn xử lý interval [2026-01-01T00:00:00Z,
                        2026-01-02T00:00:00Z)

Observed metadata:
  artifact có 3 rows
  producer đọc source snapshot source_v7
  manifest checksum là một giá trị xác định
```

Một `expected_row_count` từ người gọi là điều kiện kiểm tra, không là số rows thật producer đã ghi. Không copy nó sang `actual_row_count` rồi gọi là quality check.

Tương tự, `format="parquet"` trong request không chứng minh bytes ghi ra thật là Parquet. Producer và consumer phải xác minh theo trách nhiệm của mình.

### 2.3. Dataset lớn không chỉ là một file lớn

Có ít nhất ba cách làm message quá lớn:

1. Nhét toàn bộ records vào một object.
2. Truyền danh sách hàng triệu file URIs.
3. Mỗi task trả metadata nhỏ nhưng fan-out tạo hàng triệu task messages.

Vì vậy cần giới hạn cả **bytes mỗi message**, **số messages/tasks** và **kích thước metadata được resolve**. Chuyển rows sang list paths chưa chắc giải quyết được vấn đề cardinality.

Không có một giới hạn “an toàn cho mọi orchestrator” cố định theo MB. Chọn budget theo deployment và đo serialize time, metadata load, UI/readback, scheduler và retry behavior.

## 3. Tình huống học tập: chuyển giao một partition orders

### 3.1. Công việc logic

Giả sử pipeline cần xử lý partition dữ liệu:

```text
dataset: orders
partition: event_date=2026-01-01
interval_start: 2026-01-01T00:00:00Z
interval_end:   2026-01-02T00:00:00Z
source_snapshot: source_v7
output_generation: g3
producer_code_version: toy_v1
```

Ngày là dữ kiện minh họa, không là thời điểm chạy hiện tại. Interval nửa mở gồm đầu và loại cuối. Partition key là cách tổ chức dữ liệu của ví dụ; không mặc định mọi nguồn đều partition theo UTC ngày.

Công việc logic giữ nguyên snapshot/generation khi retry. Attempt ID có thể đổi, nhưng nó không thay source snapshot một cách âm thầm.

### 3.2. Dataset nhỏ để nhìn thấy kết quả

Lab dùng ba rows:

| order_id | amount |
|---|---:|
| O1 | 30 |
| O2 | 40 |
| O3 | 50 |

Amount chỉ là đơn vị giá trị của fixture, không tự gán loại tiền. Có ba IDs duy nhất và tổng amount 120.

Chia làm hai data objects:

```text
object A: O1, O2 → 2 rows
object B: O3     → 1 row
```

Lab dùng JSON Lines UTF-8 để có thể kiểm tra bằng thư viện chuẩn. Production có thể dùng Parquet, table snapshots hoặc warehouse tables theo workload; không lấy định dạng lab làm khuyến nghị lưu mọi dataset bằng JSON.

### 3.3. Bàn giao sai

```python
# Anti-pattern: minh họa, không phải code cần chạy.
@task
def extract():
    dataframe = read_everything()
    return dataframe


@task
def transform(dataframe):
    return dataframe.groupby(...).sum()
```

Vấn đề nằm ở ranh giới bàn giao: DataFrame trở thành payload của orchestrator. Việc DataFrame hoạt động trên laptop nhỏ không chứng minh cách đó phù hợp khi tăng số rows, workers hoặc retries.

Một anti-pattern khác:

```python
return {"path": "/tmp/orders.csv"}
```

Task downstream có thể chạy trên máy/container khác. Ngay cả cùng máy, file có thể đã bị cleanup, ghi đè hoặc mất khi worker restart.

### 3.4. Bàn giao đúng về cấu trúc

```text
extract/materialize
    → data objects ở storage dùng chung
    → immutable manifest
    → published DatasetRef nhỏ
    → quality/transform task resolve DatasetRef
    → đọc data objects trực tiếp
```

DatasetRef là tên contract do bài đặt, không là một class built-in chung cho mọi hệ điều phối.

Một reference tốt không cần chứa credentials. Consumer dùng service identity/connection được cấp đúng quyền để đọc URI. Message cũng không cần mang toàn bộ file list nếu manifest đã quản lý danh sách.

## 4. Thiết kế contract tham chiếu dữ liệu

### 4.1. Trường tối thiểu theo nhu cầu

Một hình dạng minh họa, các checksum là placeholders nên JSON sau **không phải payload để chạy validator**:

```json
{
  "contract_version": 1,
  "kind": "dataset_ref",
  "artifact_id": "sha256:<manifest-digest>",
  "dataset": "orders",
  "generation": "g3",
  "source_snapshot": "source_v7",
  "partition": {
    "event_date": "2026-01-01"
  },
  "interval": {
    "start": "2026-01-01T00:00:00Z",
    "end": "2026-01-02T00:00:00Z"
  },
  "format": "jsonl",
  "schema_version": 1,
  "manifest_uri": "mem://training-lake/orders/g3/manifests/<digest>.json",
  "manifest_sha256": "<manifest-digest>",
  "row_count": 3
}
```

Trong lab, checksum thật được tính từ bytes thay vì chép placeholders này.

| Field | Giúp trả lời |
|---|---|
| contract_version | Consumer hiểu cấu trúc envelope nào? |
| artifact_id | Artifact nào, có trùng identity đã xử lý không? |
| dataset/partition/interval | Phạm vi dữ liệu là gì? |
| source_snapshot | Đã đọc phiên bản nguồn nào? |
| generation | Đầu ra của lần xây dựng nào? |
| format/schema_version | Reader và contract schema nào được dùng? |
| manifest_uri + digest | Tìm manifest và phát hiện bytes thay đổi bằng cách nào? |
| row_count | Metadata kiểm tra quy mô, không thay việc validate nội dung |
| producer/code/run lineage | Ai tạo từ code/input nào? Có thể ở manifest/registry |

Không bắt mọi hệ dùng đúng mọi field của ví dụ. Một warehouse table reference có thể dùng catalog/schema/table plus snapshot/version/query ID và interval filter, không có manifest file.

### 4.2. URI không tự là snapshot

```text
.../orders/latest/
.../orders/current.parquet
SELECT * FROM orders
```

Các tham chiếu này có thể đọc nội dung khác sau vài phút. Khi retry, cùng task name có thể nhận dataset khác.

Một reference tái lập được cần pin phiên bản: immutable object path/version ID, manifest có digest, table snapshot hoặc transaction/version được storage engine bảo đảm.

Partition cụ thể vẫn có thể bị overwrite. `event_date=2026-01-01` chưa đủ chốt nội dung nếu producer khác đang thay partition đó. Cần thêm snapshot/generation/version theo cơ chế hệ đích.

### 4.3. Manifest tách file list khỏi task message

Manifest có thể chứa:

```text
contract/schema version
dataset, generation, source snapshot
partition/interval
schema mô tả cột
file entries:
  URI
  byte length
  row count
  checksum
optional quality/lineage metadata theo chính sách
```

Task message chỉ mang một manifest reference nhỏ. Consumer đọc manifest tại runtime rồi dữ liệu, không yêu cầu scheduler giữ mọi file entries.

Manifest cũng có thể lớn. Với hàng triệu files cần partition/shard manifests hoặc table metadata được thiết kế cho quy mô đó; không kéo một manifest khổng lồ vào process chỉ để tạo task cho từng file.

### 4.4. Checksum bảo vệ điều gì?

Hash manifest phát hiện bytes manifest khác với digest đã chốt. Hash từng data object giúp phát hiện data bytes khác với thông tin manifest. Byte length/row count là kiểm tra bổ sung.

Checksum không chứng minh:

- Dữ liệu phản ánh đúng nghiệp vụ.
- Producer đáng tin hoặc đã có quyền công bố.
- Metadata digest chưa bị kẻ có quyền sửa thay cùng payload.
- Mọi business key đều unique.
- Schema hợp lệ chỉ vì bytes không đổi.

Cần trust boundary, quyền truy cập và quality contract riêng. Nếu cần authenticity vượt kiểm tra toàn vẹn, dùng cơ chế ký/registry/chính sách xác thực phù hợp; không gọi SHA-256 một mình là chữ ký.

Không mặc định object-store ETag luôn là MD5/SHA-256 nội dung. Semantics còn phụ thuộc storage và cách upload; dùng checksum/version được contract xác định.


## 5. Công bố artifact trước, gửi reference sau

### 5.1. Thứ tự bàn giao

Một protocol producer cần có các bước rõ:

1. Chốt input snapshot, parameters và output generation của công việc logic.
2. Ghi data objects vào vị trí riêng/immutable theo cơ chế storage.
3. Xác nhận các writes đã hoàn tất; thu metadata thực tế.
4. Tạo và ghi manifest phiên bản xác định.
5. Validate các điều kiện cần để artifact được consumer dùng.
6. Công bố reference bằng commit/catalog/registry protocol phù hợp.
7. Trả reference nhỏ cho orchestrator.

Không gửi reference khi upload vẫn chạy trong background hoặc khi manifest mới liệt kê một phần files. `Task success` nên có nghĩa output đã đủ điều kiện theo contract, không chỉ “đã gửi lệnh upload”.

Với bảng transactional, các bước file/manifest có thể do table engine quản lý. Task trả table snapshot/version đã commit thay vì tự dựng file protocol bên ngoài mà không hiểu snapshot semantics.

### 5.2. Storage bytes tồn tại chưa có nghĩa đã publish

Có thể phân biệt:

```text
WRITING → MATERIALIZED → VALIDATED → PUBLISHED
                      ↘ FAILED/QUARANTINED
```

Tên states là thiết kế minh họa. Published có thể là “được phép cho quality consumer đọc”, còn business report chỉ được công bố sau quality checks downstream; phải ghi rõ loại publication.

Chỉ thấy một prefix có vài objects không chứng minh artifact hoàn tất. Một marker tên `_SUCCESS` cũng chỉ có nghĩa theo protocol producer đã định; consumer cần biết nó xác nhận điều gì.

Manifest immutable là một bản mô tả artifact. Registry/catalog pointer quyết định artifact nào đã được chấp nhận cho logical output. Không tự dùng “file mới nhất theo mtime” để thay registry.

### 5.3. Retry sau khi upload nhưng trước khi return

Tình huống thường gặp:

```text
producer ghi dữ liệu và publish artifact thành công
    → worker chết trước khi orchestrator nhận return value
    → task được retry
```

Producer retry cần nhận diện cùng logical operation/input/generation và tìm lại publication đã hoàn tất. Nếu artifact đúng contract, có thể trả lại cùng reference.

Không append cùng rows thêm lần nữa và không đọc `latest` để tạo một kết quả khác rồi vẫn gọi đó là cùng operation.

Một operation key có thể gồm:

```text
dataset + partition/interval + input_snapshot
        + transform_version + output_generation
```

Attempt ID dùng trace/staging, không tự làm thay key của cùng tác động. Nếu muốn thay input hoặc code, tạo version/generation mới có chủ đích.

### 5.4. Concurrent attempts cần publication conflict handling

Hai attempts có thể cùng materialize nhưng chỉ một publication được công nhận cho logical output. Registry cần unique operation key, compare-and-set, transaction hoặc cơ chế commit của hệ lưu trữ.

Các quy tắc có thể là:

```text
cùng operation key + cùng artifact identity:
    retry idempotent, trả reference đã có

cùng operation key + artifact identity khác:
    conflict, không chọn bản tới sau một cách mù

publication revision cũ:
    không đè revision mới

generation mới:
    kiểm tra rồi cutover theo protocol riêng
```

Content-addressed file paths giúp nhận diện bytes trùng, nhưng không tự giải quyết quyền công bố hoặc cạnh tranh giữa hai kết quả khác nhau.

Nếu attempt cũ còn ghi sau khi lease hết, cần fencing/version hoặc commit protocol tương đương. Lock trong orchestrator không tự chặn mọi writer ngoài hệ.

### 5.5. XCom/task message không là transaction log của dataset

Orchestrator có thể clear/retry task, đổi retention hoặc dọn messages. Dataset publication cần có nơi ghi nhận bền vững phù hợp yêu cầu recovery/lineage, thay vì chỉ tồn tại trong payload tạm của task.

Task message thường là cách chuyển reference tới consumer hiện tại. Registry/catalog hoặc commit metadata là nơi xác nhận logical output đã được công nhận.

Hai nơi này cần được đối soát khi có crash ở giữa. Một dòng “task returned reference” không thay thế commit evidence ở data storage.

## 6. Consumer phải xác minh trước khi đọc dữ liệu

### 6.1. Kiểm tra envelope và policy

Trước khi resolve:

- Envelope là kiểu JSON/contract được hỗ trợ, không quá message budget.
- Dataset, generation, interval/partition và input snapshot khớp công việc được phép.
- URI thuộc scheme/bucket/prefix hoặc catalog được cấp quyền.
- Không mang credentials, signed query token hoặc path ngoài scope.
- Schema/format/version được consumer hỗ trợ.
- Reference đã được công bố theo registry/commit protocol.

Không nhận một URI tùy ý từ runtime Params rồi cho worker có quyền rộng đọc bất kỳ nơi nào. Schema validation kiểm tra hình dạng; authorization kiểm tra caller/task có được phép dùng tài nguyên đó hay không. Cần cả hai khi ranh giới tin cậy yêu cầu.

Với SQL/table names, dùng identifier allowlist/cách quote của engine; với values/filter, dùng binding hoặc API phù hợp. Một chuỗi metadata đã đi qua orchestrator chưa vì thế trở thành SQL an toàn.

### 6.2. Kiểm tra manifest và data objects

Sau khi lấy manifest:

```text
manifest bytes khớp digest đã pin
AND manifest identity/phạm vi khớp envelope
AND schema/format được hỗ trợ
AND file list không trùng/ngoài scope
AND files có đúng version/bytes theo contract
AND actual row/content checks đạt yêu cầu
```

Không chỉ kiểm tra URI tồn tại rồi bỏ qua checksum/version. Cũng không chỉ kiểm tra manifest checksum mà để file paths bên trong trỏ ra tài nguyên không được phép.

Với dữ liệu rất lớn, full-byte checksum/row scan có chi phí. Phân công kiểm tra giữa writer, storage/table engine và reader theo contract; dùng trusted storage checksums/versioning hoặc validation job khi phù hợp. Không tuyên bố consumer scan toàn bộ mỗi lần là miễn phí.

### 6.3. Missing, empty và skipped khác nhau

| Trường hợp | Ý nghĩa |
|---|---|
| Artifact hợp lệ có row_count=0 | Dataset rỗng được công bố có chủ đích |
| Manifest/file không tồn tại | Dependency mất/chưa hoàn tất/retention không đúng |
| Task bị skip | Control-flow decision, cần contract downstream |
| Permission denied | Task không có quyền truy cập |
| Corrupt checksum | Bytes không khớp identity đã công nhận |
| Schema không tương thích | Reader contract không đáp ứng |

Không bắt mọi lỗi rồi trả empty DataFrame. Làm vậy có thể biến mất dữ liệu thành một partition “không có giao dịch” và cho publish thành công.

Nếu không có rows là kết quả hợp lệ, producer vẫn tạo một artifact/manifest rỗng theo contract. Nó không tương đương “không tìm thấy file”.

### 6.4. Consumer fail không tự cho phép sửa input

Nếu digest mismatch, consumer không tự cập nhật checksum bằng bytes mới rồi tiếp tục. Nếu missing, không tự đọc `latest` thay phiên bản đã pin. Nếu schema đổi, không tự bỏ cột để làm job xanh.

Cần phân loại lỗi và reconcile với producer/registry. Một transient read failure có thể retry an toàn; integrity conflict hoặc unsupported schema cần xử lý theo contract thay vì đổi nghĩa input.

## 7. Tham số, thời gian và version phải tái lập được

### 7.1. Interval dữ liệu khác thời điểm thực thi

Một job chạy ngày hôm nay có thể xử lý partition lịch sử. Retry ngày mai vẫn phải xử lý cùng interval nếu là cùng logical run.

```text
Không ổn định:
  đọc data của datetime.now().date()
  chọn folder mới nhất

Ổn định hơn:
  đọc interval_start/interval_end đã resolve cho run
  dùng source_snapshot đã chốt
  ghi output generation của run
```

Không lẫn event-time interval của dataset với processing timestamp dùng log. `created_at`/attempt start có thể đổi; scope dữ liệu không được đổi âm thầm.

### 7.2. Các loại version trả lời các câu hỏi khác nhau

| Version | Câu hỏi |
|---|---|
| contract_version | Envelope/manifest có cấu trúc nào? |
| schema_version | Các cột/kiểu/ý nghĩa dữ liệu là gì? |
| source_snapshot | Nội dung nguồn được đọc ở phiên bản nào? |
| code/transform_version | Logic tạo output là gì? |
| output generation/snapshot | Kết quả vật lý/logical nào được công bố? |
| publication revision | Bản nào được consumer hiện tại công nhận? |

Không dùng mỗi schema version để hứa tái lập toàn bộ dataset. Cùng schema nhưng source snapshot khác có thể cho rows khác.

Không dùng mỗi Airflow run ID làm artifact identity xuyên mọi môi trường nếu nó không encode contract và không có registry mapping rõ.

### 7.3. Tương thích khi nâng contract

Consumer cần biết nó hỗ trợ phiên bản nào và các trường bắt buộc. Có thể cho phép optional metadata mới trong một minor evolution nếu contract định nghĩa; breaking changes cần version/routing rõ.

Đừng deserialize một custom class Python rồi phụ thuộc đường dẫn module của producer. Một JSON envelope có types/version rõ thường dễ tích hợp giữa Python task, Spark job và SQL workload hơn.

Nếu dùng schema fingerprint, định nghĩa phép canonicalization trước khi hash. Thứ tự cột, nullability, precision/timezone và semantic types có thể ảnh hưởng contract; không chỉ hash một chuỗi in ra tùy tiện của DataFrame.

### 7.4. Chốt Params thành run request

Runtime Params là input của điều phối, không là bằng chứng về output. Sau khi validate, resolve thành một request ổn định gắn với run/operation key.

Không dùng global Variable thay đổi giữa hai tasks làm nơi truyền `current_output_uri` cho một run. Một run khác có thể ghi đè giá trị giữa chừng. Global configuration và per-run handoff có lifecycle khác nhau.

Credentials dùng connection/secret mechanism, không đóng gói cùng request. Có thể truyền connection ID nếu policy cho phép; giá trị secret được task resolve trong môi trường thực thi.

## 8. Lifecycle và chi phí khi dữ liệu ở storage riêng

### 8.1. Retention phải phục vụ consumer và replay

Giữ manifest nhưng xóa files trước khi consumer retry sẽ làm reference vô dụng. Giữ files mà mất catalog/identity mapping cũng làm recovery khó.

Retention cần xét:

```text
thời gian downstream chậm nhất được hỗ trợ
+ retry/backfill/replay window
+ yêu cầu audit/lineage
+ dependency giữa các snapshots/artifacts
```

Không GC chỉ dựa vào task producer đã success. Cần xác nhận artifact không còn được references/consumer contracts yêu cầu, có grace period và registry/retention policy phù hợp.

Dọn orphan staging khác dọn published artifact. Việc revoke credential cũng có thể làm một reference còn tồn tại nhưng consumer không đọc được; đó là vấn đề access lifecycle cần quan sát.

### 8.2. Tránh presigned URL làm identity bền vững

Một URL có chữ ký hết hạn có thể giúp tải tạm thời theo một protocol cụ thể, nhưng không là artifact identity ổn định cho replay nhiều ngày sau.

Ưu tiên lưu URI/version không chứa secret trong contract; task dùng service identity để xin quyền hoặc tạo access token ngắn hạn lúc đọc nếu cần. Không đưa token vào logs/XCom/UI để mọi người xem được.

Dataset names, partitions và statistics cũng có thể nhạy cảm. Metadata nhỏ không đồng nghĩa được phép công khai.

### 8.3. So chi phí đúng phạm vi

Giả sử 100 task outputs, mỗi dataset 600 MiB:

```text
100 × 600 MiB = 60.000 MiB ≈ 58,6 GiB
```

Đây chỉ là một lần biểu diễn bulk payload, chưa tính serialization overhead hoặc các lần copy/read/retry.

Nếu mỗi task handoff giới hạn 2 KiB:

```text
100 × 2 KiB = 200 KiB
```

200 KiB là envelope messages theo giả định, không là tổng dữ liệu pipeline. 58,6 GiB dữ liệu vẫn phải được lưu/đọc trong data storage và xử lý bởi compute.

Pattern giúp tránh đẩy bulk payload qua metadata channel; nó không làm chi phí storage/network của dữ liệu biến mất. Data locality, format, partition pruning, file sizing và compute placement vẫn cần thiết kế.


## 9. Lab Python: truyền reference, đọc dữ liệu qua manifest

### 9.1. Phạm vi và điều kiện

Lab tự chứa, chỉ dùng thư viện chuẩn Python. Object store và registry là dictionaries trong bộ nhớ; không gọi mạng, không ghi filesystem, không cần Airflow.

Các budget **do lab tự chọn**:

```text
reference tối đa: 2 KiB JSON UTF-8
manifest tối đa: 64 KiB
tối đa 128 file entries trong manifest lab
```

Đây không là giới hạn mặc định của Airflow/XCom hay object storage.

Lab materialize ba rows trong bộ nhớ để dễ đọc. Với dataset lớn, producer/reader phải stream hoặc dùng compute engine phù hợp, không gom mọi rows vào list như fixture.

### 9.2. Helpers, store và publication registry giả lập

```python
import copy
import hashlib
import json
import re

MAX_REF_BYTES = 2 * 1024
MAX_MANIFEST_BYTES = 64 * 1024
MAX_FILES = 128

PARTITION = {"event_date": "2026-01-01"}
INTERVAL = {
    "start": "2026-01-01T00:00:00Z",
    "end": "2026-01-02T00:00:00Z",
}
SCHEMA = {"order_id": "string", "amount": "integer"}

EXPECTED = {
    "dataset": "orders",
    "generation": "g3",
    "source_snapshot": "source_v7",
    "partition": PARTITION,
    "interval": INTERVAL,
}

ROWS = [
    {"order_id": "O1", "amount": 30},
    {"order_id": "O2", "amount": 40},
    {"order_id": "O3", "amount": 50},
]


def encode_json(value):
    # Quy tắc bytes ổn định của lab, không là chuẩn canonical JSON toàn cầu.
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


class MemoryStore:
    def __init__(self):
        self.objects = {}

    def put_immutable(self, uri, payload):
        if uri in self.objects and self.objects[uri] != payload:
            raise ValueError("Immutable object conflict")
        self.objects[uri] = payload

    def get(self, uri):
        if uri not in self.objects:
            raise FileNotFoundError(uri)
        return self.objects[uri]


class MemoryRegistry:
    def __init__(self):
        self.publications = {}

    def key(self, ref):
        return (
            ref["dataset"],
            ref["partition"]["event_date"],
            ref["generation"],
        )

    def publish_once(self, ref):
        key = self.key(ref)
        previous = self.publications.get(key)
        if previous is not None and previous != ref:
            raise ValueError("Publication conflict")
        self.publications[key] = copy.deepcopy(ref)

    def require_published(self, ref):
        if self.publications.get(self.key(ref)) != ref:
            raise ValueError("Reference is not the accepted publication")
```

Registry ở đây không transactional và không an toàn cho concurrent workers; nó chỉ mô phỏng quy tắc same ref → no-op, different ref cùng key → conflict. Production cần transaction/CAS/unique constraint hoặc commit protocol thật.

Key registry theo dataset/partition/generation cố ý chỉ cho một publication trong generation đó. Đổi snapshot/code mà muốn công bố output mới phải đổi generation hoặc dùng một revision protocol rõ, không overwrite âm thầm.

### 9.3. Producer tạo data objects rồi manifest

```python
def materialize(store, rows):
    prefix = "mem://training-lake/orders/g3"
    entries = []

    # Chỉ là sharding của fixture ba rows.
    for chunk in (rows[:2], rows[2:]):
        if not chunk:
            continue

        payload = b"".join(
            encode_json(row) + b"\n"
            for row in chunk
        )
        checksum = digest(payload)
        uri = f"{prefix}/data/{checksum}.jsonl"
        store.put_immutable(uri, payload)
        entries.append({
            "uri": uri,
            "sha256": checksum,
            "size_bytes": len(payload),
            "row_count": len(chunk),
        })

    manifest = {
        "contract_version": 1,
        "dataset": "orders",
        "generation": "g3",
        "source_snapshot": "source_v7",
        "partition": copy.deepcopy(PARTITION),
        "interval": copy.deepcopy(INTERVAL),
        "format": "jsonl",
        "schema_version": 1,
        "schema": SCHEMA,
        "producer_code_version": "toy_v1",
        "files": entries,
        "row_count": len(rows),
    }
    manifest_bytes = encode_json(manifest)
    if len(manifest_bytes) > MAX_MANIFEST_BYTES:
        raise ValueError("Manifest exceeds lab budget")

    manifest_hash = digest(manifest_bytes)
    manifest_uri = (
        f"{prefix}/manifests/{manifest_hash}.json"
    )
    store.put_immutable(manifest_uri, manifest_bytes)

    ref = {
        "contract_version": 1,
        "kind": "dataset_ref",
        "artifact_id": f"sha256:{manifest_hash}",
        "dataset": "orders",
        "generation": "g3",
        "source_snapshot": "source_v7",
        "partition": copy.deepcopy(PARTITION),
        "interval": copy.deepcopy(INTERVAL),
        "format": "jsonl",
        "schema_version": 1,
        "manifest_uri": manifest_uri,
        "manifest_sha256": manifest_hash,
        "row_count": len(rows),
    }
    if len(encode_json(ref)) > MAX_REF_BYTES:
        raise ValueError("Reference exceeds lab budget")
    return ref
```

Hàm này tạo bytes và reference nhưng **chưa** publish registry. Một output đã materialize có thể chưa được chấp nhận. Main ở phần sau sẽ validate trước khi publication.

Manifest không chứa attempt timestamp ngẫu nhiên nên retry cùng fixture tạo cùng bytes/hash. Đây là tính xác định của lab; thực tế cần thiết kế riêng nếu file ordering, compression hoặc writer metadata khiến bytes khác giữa lần chạy.

Không bắt buộc mọi production output phải byte-for-byte deterministic để có retry an toàn. Khi bytes có thể khác nhưng cùng logical operation, registry/commit protocol vẫn phải xác định output được công nhận và phát hiện conflict phù hợp.

### 9.4. Validator và consumer

```python
def require_allowed_uri(uri, ref, object_kind):
    if not isinstance(uri, str):
        raise ValueError("URI must be text")
    if object_kind == "manifest":
        folder, suffix = "manifests", "json"
    elif object_kind == "data":
        folder, suffix = "data", "jsonl"
    else:
        raise ValueError("Unknown object kind")

    pattern = (
        r"mem://training-lake/"
        + re.escape(ref["dataset"])
        + "/"
        + re.escape(ref["generation"])
        + "/"
        + folder
        + r"/[0-9a-f]{64}\."
        + suffix
    )
    if re.fullmatch(pattern, uri) is None:
        raise ValueError("URI is outside the lab allowlist")


def validate_envelope(ref):
    required = {
        "contract_version", "kind", "artifact_id",
        "dataset", "generation", "source_snapshot",
        "partition", "interval", "format", "schema_version",
        "manifest_uri", "manifest_sha256", "row_count",
    }
    if not isinstance(ref, dict) or set(ref) != required:
        raise ValueError("Invalid reference fields")
    if len(encode_json(ref)) > MAX_REF_BYTES:
        raise ValueError("Reference exceeds lab budget")
    if ref["contract_version"] != 1 or ref["kind"] != "dataset_ref":
        raise ValueError("Unsupported envelope")
    if ref["format"] != "jsonl" or ref["schema_version"] != 1:
        raise ValueError("Unsupported format/schema")
    for field, expected_value in EXPECTED.items():
        if ref[field] != expected_value:
            raise ValueError(f"Unexpected {field}")
    if type(ref["row_count"]) is not int or ref["row_count"] < 0:
        raise ValueError("Invalid row count")
    checksum = ref["manifest_sha256"]
    if (
        not isinstance(checksum, str)
        or re.fullmatch(r"[0-9a-f]{64}", checksum) is None
    ):
        raise ValueError("Invalid manifest digest")
    if ref["artifact_id"] != f"sha256:{checksum}":
        raise ValueError("Artifact identity mismatch")
    require_allowed_uri(ref["manifest_uri"], ref, "manifest")
    if not ref["manifest_uri"].endswith(checksum + ".json"):
        raise ValueError("Manifest path/digest mismatch")


def read_and_validate(store, ref):
    validate_envelope(ref)
    raw_manifest = store.get(ref["manifest_uri"])
    if len(raw_manifest) > MAX_MANIFEST_BYTES:
        raise ValueError("Manifest exceeds lab budget")
    if digest(raw_manifest) != ref["manifest_sha256"]:
        raise ValueError("Manifest checksum mismatch")

    manifest = json.loads(raw_manifest)
    for field in (
        "contract_version", "dataset", "generation",
        "source_snapshot", "partition", "interval",
        "format", "schema_version", "row_count",
    ):
        if manifest.get(field) != ref[field]:
            raise ValueError(f"Manifest mismatch: {field}")
    if manifest.get("schema") != SCHEMA:
        raise ValueError("Unsupported data schema")
    if manifest.get("producer_code_version") != "toy_v1":
        raise ValueError("Unexpected producer version")

    files = manifest.get("files")
    if not isinstance(files, list) or len(files) > MAX_FILES:
        raise ValueError("Invalid file list")

    all_rows = []
    seen_uris = set()
    for entry in files:
        if not isinstance(entry, dict) or set(entry) != {
            "uri", "sha256", "size_bytes", "row_count"
        }:
            raise ValueError("Invalid file entry")

        uri = entry["uri"]
        require_allowed_uri(uri, ref, "data")
        if uri in seen_uris:
            raise ValueError("Duplicate file entry")
        seen_uris.add(uri)

        for field in ("size_bytes", "row_count"):
            if type(entry[field]) is not int or entry[field] < 0:
                raise ValueError("Invalid file counters")
        file_hash = entry["sha256"]
        if (
            not isinstance(file_hash, str)
            or re.fullmatch(r"[0-9a-f]{64}", file_hash) is None
            or not uri.endswith(file_hash + ".jsonl")
        ):
            raise ValueError("Invalid data digest")

        payload = store.get(uri)
        if len(payload) != entry["size_bytes"]:
            raise ValueError("Data byte length mismatch")
        if digest(payload) != file_hash:
            raise ValueError("Data checksum mismatch")

        file_rows = [
            json.loads(line)
            for line in payload.decode("utf-8").splitlines()
        ]
        if len(file_rows) != entry["row_count"]:
            raise ValueError("File row count mismatch")
        all_rows.extend(file_rows)

    if len(all_rows) != ref["row_count"]:
        raise ValueError("Total row count mismatch")

    seen_ids = set()
    for row in all_rows:
        if not isinstance(row, dict) or set(row) != {
            "order_id", "amount"
        }:
            raise ValueError("Invalid row schema")
        if not isinstance(row["order_id"], str) or not row["order_id"]:
            raise ValueError("Invalid order ID")
        if type(row["amount"]) is not int:
            raise ValueError("Invalid amount type")
        if row["order_id"] in seen_ids:
            raise ValueError("Duplicate business key")
        seen_ids.add(row["order_id"])

    return all_rows


def consume(store, registry, ref):
    validate_envelope(ref)
    registry.require_published(ref)
    rows = read_and_validate(store, ref)

    # Bounded scalar summary của fixture được contract cho phép.
    # Không return rows/DataFrame qua ranh giới task.
    return {
        "status": "validated",
        "input_artifact_id": ref["artifact_id"],
        "row_count": len(rows),
        "amount_total": sum(row["amount"] for row in rows),
    }
```

`read_and_validate` gom rows vào list chỉ vì fixture có ba rows. Production reader cần streaming/distributed scan và giới hạn tài nguyên riêng; các budget reference/manifest chưa giới hạn bộ nhớ data scan.

Allowlist lab chỉ nhận chính xác URI content-addressed ở dataset/generation mong đợi. Nó không phải một URL authorization framework tổng quát. Task production vẫn cần IAM/connection policy và validation theo storage engine.

`amount_total` là scalar nghiệp vụ nhỏ được bài cho phép trả trong toy summary. Với dữ liệu nhạy cảm hoặc summary lớn hơn, ghi output artifact/table và return reference tương ứng.

### 9.5. Kịch bản thành công, retry và lỗi

```python
def must_reject(label, action):
    try:
        action()
    except (ValueError, FileNotFoundError):
        print("REJECTED", label)
    else:
        raise AssertionError(f"Unexpected acceptance: {label}")


if __name__ == "__main__":
    store = MemoryStore()
    registry = MemoryRegistry()

    ref = materialize(store, ROWS)

    # Có bytes nhưng chưa publication: consumer phải từ chối.
    must_reject(
        "not-published",
        lambda: consume(store, registry, ref),
    )

    # Producer quality/contract check trước publication.
    assert read_and_validate(store, ref) == ROWS
    registry.publish_once(ref)

    # Chỉ JSON reference nhỏ đi qua boundary.
    message = encode_json(ref)
    assert len(message) <= MAX_REF_BYTES
    wire_ref = json.loads(message)
    summary = consume(store, registry, wire_ref)
    assert summary["row_count"] == 3
    assert summary["amount_total"] == 120

    # Retry cùng operation/fixture: cùng reference, không thêm object.
    before_count = len(store.objects)
    retried_ref = materialize(store, ROWS)
    assert retried_ref == ref
    registry.publish_once(retried_ref)
    assert len(store.objects) == before_count

    wrong_generation = copy.deepcopy(ref)
    wrong_generation["generation"] = "g4"
    must_reject(
        "wrong-generation",
        lambda: consume(store, registry, wrong_generation),
    )

    extra_payload = copy.deepcopy(ref)
    extra_payload["rows"] = ROWS
    must_reject(
        "dataset-in-envelope",
        lambda: consume(store, registry, extra_payload),
    )

    manifest = json.loads(store.get(ref["manifest_uri"]))
    first_uri = manifest["files"][0]["uri"]

    # Cố ý phá fake store để test lỗi; không phải API ghi production.
    damaged_store = copy.deepcopy(store)
    damaged_store.objects[first_uri] = b"corrupted-data"
    must_reject(
        "corrupted-data",
        lambda: consume(damaged_store, registry, ref),
    )

    missing_store = copy.deepcopy(store)
    del missing_store.objects[first_uri]
    must_reject(
        "missing-object",
        lambda: consume(missing_store, registry, ref),
    )

    changed_rows = copy.deepcopy(ROWS)
    changed_rows[0]["amount"] = 31
    changed_ref = materialize(store, changed_rows)
    must_reject(
        "different-output-same-generation",
        lambda: registry.publish_once(changed_ref),
    )

    empty_store = MemoryStore()
    empty_registry = MemoryRegistry()
    empty_ref = materialize(empty_store, [])
    assert read_and_validate(empty_store, empty_ref) == []
    empty_registry.publish_once(empty_ref)
    empty_summary = consume(empty_store, empty_registry, empty_ref)
    assert empty_summary["row_count"] == 0
    assert empty_summary["amount_total"] == 0

    print("REFERENCE_BYTES", len(message))
    print("SUMMARY", summary)
```

Ca empty dùng store/registry mới như một thí nghiệm độc lập, không thay publication ba rows trong registry ban đầu.

Các kết quả cần tự quan sát: summary ba rows/tổng 120, retry trả cùng reference, các ca lỗi bị từ chối và empty artifact hợp lệ. `REFERENCE_BYTES` là kích thước JSON envelope được tính khi tự chạy; bài không ghi một số bytes giả như đã đo.

### 9.6. Lab chứng minh gì và chưa chứng minh gì?

Lab cho thấy có thể chuyển giao một JSON reference nhỏ rồi xác minh bytes/identity/phạm vi trước khi đọc dữ liệu. Nó cũng phân biệt materialized/published và empty/missing.

Lab chưa chứng minh atomic publication phân tán, concurrent writers, storage availability, distributed quality scan, permissions, garbage collection hoặc performance của orchestrator. Muốn đưa vào production cần thay fake store/registry bằng implementations phù hợp, kiểm tra failure modes ở ranh giới commit và giữ nguyên contract cần thiết.


## 10. Ánh xạ vào Apache Airflow

### 10.1. XCom là message channel cho lượng dữ liệu nhỏ

Phạm vi ví dụ là **Airflow 2.10.5**, không là tuyên bố phiên bản mới nhất. XCom dùng để trao đổi giá trị giữa tasks; TaskFlow returns và nhiều operator có thể tự push vào `return_value`. Tài liệu khuyến cáo dùng lượng dữ liệu nhỏ, không chuyển DataFrames lớn. [XComs Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/xcoms.html).

Do đó một task return một dict không có nghĩa dict ấy nhỏ. Dict có `rows` chứa toàn bộ dataset vẫn là bulk payload.

XCom tốt cho DatasetRef, job ID hoặc một quality status có contract/budget rõ. Không xem nó là data lake hay publication registry bền vững.

### 10.2. TaskFlow: downstream nhận ref ở runtime

Đoạn sau là **mẫu cấu trúc trong DAG của dự án**, chưa chạy độc lập. Module `project_artifacts` là adapter giả định cần triển khai; không phải thư viện được cài sẵn hoặc mã trong lab.

```python
from airflow.decorators import task
from airflow.operators.python import get_current_context


@task(multiple_outputs=False)
def build_request():
    from project_artifacts import validate_request

    context = get_current_context()
    request = {
        "dataset": context["params"]["dataset"],
        "generation": context["params"]["generation"],
        "source_snapshot": context["params"]["source_snapshot"],
        "interval": {
            "start": context["data_interval_start"].isoformat(),
            "end": context["data_interval_end"].isoformat(),
        },
    }
    return validate_request(request)


@task(multiple_outputs=False)
def materialize_orders(request):
    from project_artifacts import materialize_and_publish

    # Adapter dùng storage/registry thật bằng service identity.
    # Output chỉ là DatasetRef có contract/budget đã kiểm tra.
    return materialize_and_publish(request)


@task(multiple_outputs=False)
def validate_orders(ref):
    from project_artifacts import validate_published_artifact

    # Đọc dữ liệu từ storage; báo cáo chi tiết cũng lưu ngoài XCom.
    return validate_published_artifact(ref)


@task(multiple_outputs=False)
def transform_orders(ref, quality_ref):
    from project_artifacts import transform_and_publish

    return transform_and_publish(ref, quality_ref)


# Các lời gọi này phải nằm trong DAG context của dự án.
request_arg = build_request()
orders_ref_arg = materialize_orders(request_arg)
quality_ref_arg = validate_orders(orders_ref_arg)
result_ref_arg = transform_orders(orders_ref_arg, quality_ref_arg)
```

Các biến có hậu tố `_arg` ở lúc định nghĩa DAG là dependency/value references của TaskFlow, không là dataset đã đọc xong tại parse time. Consumer function nhận resolved value khi task chạy.

`multiple_outputs=False` giữ envelope như một output thay vì chủ đích tách từng key thành outputs riêng. Nó không tự giới hạn kích thước; adapter vẫn phải kiểm tra.

Không dùng object store/registry trong bộ nhớ của lab làm state chia sẻ cho các Airflow workers. Task thực có thể chạy ở processes/máy khác nhau, cần storage và publication metadata dùng chung.

### 10.3. Params có validation, nhưng không thay authorization

DAG có thể định nghĩa Params như sau:

```python
from airflow.models.param import Param

dag_params = {
    "dataset": Param("orders", enum=["orders"]),
    "generation": Param(
        "g3",
        type="string",
        pattern=r"^g[0-9]+$",
    ),
    "source_snapshot": Param(
        "source_v7",
        type="string",
        pattern=r"^source_v[0-9]+$",
    ),
}
```

Đây là phần cấu hình để truyền vào DAG, không phải DAG hoàn chỉnh. JSON Schema validation của Param giúp kiểm tra input hình dạng/giá trị. Runtime context mới chứa Params đã resolve cho run; đọc default trên DAG object ở parse time không thay input runtime. [Params Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/params.html).

Một chuỗi `g3` đúng regex chưa chứng minh generation đó được phép ghi. Một snapshot ID đúng pattern chưa chứng minh tồn tại hoặc thuộc orders. Adapter cần resolve/authorize theo registry và chốt request.

Cấu hình Params mặc định trong ví dụ chỉ minh họa validation, không tự cấp một generation mới cho mỗi run. Production cần quy tắc cấp generation/operation key để hai công việc không vô tình tranh publication.

### 10.4. Data interval khác ngày task thật sự chạy

Airflow gắn data interval với DAG run; logical date không là actual start timestamp của worker. [DAG runs và data interval](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/dag-run.html#data-interval).

Mẫu `build_request` lấy interval từ context cho DAG có timetable/schedule thích hợp. Với manual/backfill job cần interval tùy chọn, khai báo và validate request rõ; không giả mọi manual run tự có phạm vi dữ liệu mong muốn.

Dù lấy interval từ schedule hay Params, downstream cần nhận cùng resolved scope khi retry. Không gọi `now()` để chọn partition khác sau nửa đêm.

Source snapshot cần được chốt riêng; interval xác định filter/phạm vi thời gian, không tự freeze nội dung nguồn có thể được sửa lại.

### 10.5. File local và top-level code

Không tải dataset ở top-level của file DAG rồi dùng biến đó trong tasks. Parse DAG cần xây graph, không thực hiện bulk IO/compute.

File ở `/tmp` của producer cũng không phải contract chia sẻ giữa workers. Airflow best practices nêu việc dùng storage dùng chung cho dữ liệu lớn, trao message nhỏ và tránh phụ thuộc local file giữa tasks. [Communication và top-level code](https://airflow.apache.org/docs/apache-airflow/2.10.5/best-practices.html#communication).

Một local scratch file vẫn có thể dùng **bên trong một task** để xử lý/upload, nếu lifecycle được kiểm soát. Điều cần đổi là handoff: downstream nhận durable reference sau publication, không nhận path scratch có thể mất.

### 10.6. Object Storage XCom Backend không thay artifact contract

Backend object storage có thể offload các XCom values vượt threshold sang object storage, giữ reference ở database. Đó là cơ chế lưu/đọc message của backend; không tự tạo schema, immutable snapshot, quality contract hay publication protocol của dataset.

Mã backend provider cho thấy serialize giá trị và deserialize lại từ storage; việc offload không biến bulk return value thành một DatasetRef semantic do ứng dụng quản lý. [Object Storage XCom Backend](https://airflow.apache.org/docs/apache-airflow-providers-common-io/stable/xcom_backend.html), [mã backend](https://airflow.apache.org/docs/apache-airflow-providers-common-io/stable/_modules/airflow/providers/common/io/xcom/backend.html).

Các trang provider trên đang ở scope 1.11.2 khi tra cứu; bài không hướng dẫn cài phiên bản đó cùng Airflow 2.10.5. Nếu chọn backend, cần pin provider/core tương thích và kiểm tra configuration/semantics của deployment.

Backend offload có thể giải quyết áp lực metadata storage trong một thiết kế, nhưng không là lý do return DataFrame khổng lồ tùy ý. Vẫn cần giới hạn message/cardinality và lifecycle của artifact nghiệp vụ.

## 11. Spark, dbt và warehouse đọc trực tiếp từ data storage

### 11.1. Spark job nhận request/ref, không nhận DataFrame serialized

Một lệnh submit khái niệm có thể nhận:

```text
input_artifact_id
manifest URI/version
expected dataset/schema/interval
output generation
transform version
connection/catalog identifiers theo policy
```

Driver/engine được cấp quyền resolve đúng reference rồi đọc files/table snapshot trực tiếp. Orchestrator theo dõi external job ID và result reference, không kéo dataset về chỉ để gửi sang cluster.

Nếu manifest liệt kê files của một table format có transaction metadata, ưu tiên reader/snapshot semantics của table engine. Tự lấy mọi files dưới table prefix có thể đọc cả files không thuộc snapshot hoặc chưa commit.

Một task submit Spark thành công chưa chứng minh output ready. Cần theo dõi job hoàn tất, kiểm tra commit và trả result reference đã công nhận.

### 11.2. dbt nhận phạm vi/phiên bản thông qua adapter phù hợp

Có thể truyền dataset/table identity, interval và generation làm tham số/model configuration theo cơ chế dự án. dbt model đọc dữ liệu từ warehouse/lakehouse bằng connection của nó, không nhận toàn bộ rows qua orchestrator.

Ví dụ contract khái niệm:

```json
{
  "input_relation": "staging.orders_generation_g3",
  "input_artifact_id": "artifact-do-registry-xac-nhan",
  "interval_start": "2026-01-01T00:00:00Z",
  "interval_end": "2026-01-02T00:00:00Z",
  "output_generation": "g4",
  "model_version": "orders_daily_v2"
}
```

Tên relation chỉ là minh họa, không là query đã được chạy. Adapter/model cần support snapshot hoặc relation contract cụ thể; truyền một field tên artifact_id không tự khiến SQL engine pin snapshot.

Không string-concatenate Params không tin cậy vào identifiers hoặc SQL predicates. Bind values/validate identifiers theo adapter và permissions đang dùng.

### 11.3. Quality report cũng có thể là artifact

Một quality task có thể kiểm tra hàng triệu violations. Return toàn bộ failed rows lại gây cùng vấn đề payload lớn.

Thay vào đó:

```text
task message:
  status, check suite version, input artifact ID,
  bounded counts, quality report reference

quality storage:
  detailed metrics, violations theo access policy,
  samples nếu được phép
```

Contract cần quy định report nói về **đúng artifact** nào. Quality pass của g2 không được dùng làm gate cho g3 chỉ vì cùng dataset/partition.

Status `passed` cần dựa vào checks thực thi và kết quả đã ghi nhận, không chỉ echo expected counts từ producer.

## 12. Fan-out, observability và kiểm thử ở quy mô lớn

### 12.1. Map theo unit công việc đủ lớn

Airflow Dynamic Task Mapping có thể tạo tasks từ list/dict metadata ở runtime. Nhưng list đó vẫn là input metadata có kích thước và số phần tử cần giới hạn; reduce/lazy output bị ép thành list có thể gây load lớn. [Dynamic Task Mapping 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/authoring-and-scheduling/dynamic-task-mapping.html).

Không tạo một mapped task cho mỗi row của dataset lớn. Cũng không mặc nhiên tạo một task cho mỗi tiny file.

Có thể map theo partition/shard/batch reference có giới hạn, rồi compute engine xử lý song song nội bộ phù hợp. Nếu plan có quá nhiều units, lưu plan manifest và dùng một tầng lập lịch/batching được thiết kế cho quy mô đó.

Một manifest URI đơn lẻ không tự khiến `expand` map theo file entries bên trong. Task planner phải resolve thành một tập units được phép hoặc dùng adapter riêng. Chọn cách đó có chủ đích, không tải metadata vô hạn ở parse time.

### 12.2. Log nhỏ nhưng đủ truy nguyên

Nên log:

```text
run/task/attempt identity
logical operation key
dataset/partition/interval
input snapshot/artifact IDs
output generation/artifact ID
manifest version/digest theo policy
schema/code versions
publication/quality status
reference byte size và manifest cardinality
```

Không log toàn bộ rows, tokens hoặc một manifest khổng lồ. Có thể log report/reference ID để truy cập bằng quyền phù hợp.

Orchestrator metrics nên gồm payload bytes, serialization latency, message count, metadata DB/backend latency, map cardinality và số lỗi resolve. Data metrics gồm objects/bytes/rows, scan time, checksum/schema failures và quality state. Hai nhóm cần liên kết qua artifact/run IDs nhưng không lẫn grain.

### 12.3. Failure modes cần kiểm tra

| Ca test | Kết quả mong muốn |
|---|---|
| Producer chết giữa upload | Không publish reference chưa hoàn tất |
| Producer publish rồi mất response | Retry tìm/return cùng publication, không ghi trùng |
| Consumer chạy worker khác | Đọc được storage dùng chung bằng quyền phù hợp |
| Missing object | Fail/reconcile, không tự coi empty |
| Digest mismatch | Từ chối bytes khác snapshot |
| Sai generation/interval | Từ chối dùng nhầm phạm vi |
| Consumer không hiểu schema version | Fail với lý do rõ, không âm thầm bỏ dữ liệu |
| Empty artifact hợp lệ | Xử lý empty đúng contract |
| Hai producers cùng logical key | Same artifact idempotent; khác artifact conflict |
| Reference quá budget | Chặn trước khi gửi và báo nơi cần shard/thu nhỏ |
| Credential bị revoke/hết access | Lỗi quyền được phân biệt khỏi missing/empty |
| Cleanup xóa artifact còn được tham chiếu | Test retention/GC phát hiện vi phạm lifecycle |

Checksum đúng nhưng business key trùng cần quality test riêng; checksum sai và schema sai cũng là hai loại bằng chứng khác nhau.

### 12.4. Migration từ return dataset sang return ref

Một lộ trình cụ thể:

1. Định nghĩa contract/ref và output storage/registry.
2. Producer ghi artifact rồi return ref thay vì rows.
3. Consumer resolve/validate/read storage trực tiếp.
4. Pin input scope/version và thêm retry/publication handling.
5. Chuyển quality report lớn sang artifact.
6. Kiểm tra payload bytes, map cardinality và access trên workers khác nhau.
7. Kiểm tra replay/retention rồi mới dọn đường bàn giao cũ theo kế hoạch dự án.

Không chỉ đổi `return dataframe` thành `return path` mà bỏ qua commit, version và quyền truy cập. Thành công của migration là dữ liệu vẫn đúng, tái lập được và message channel giữ đúng vai trò.


## 13. Bài tập tự làm

Dùng tình huống orders ba rows và các giả định trong bài. Không tự coi các URI ví dụ là tài nguyên thật.

### Bài 1 — Chọn nội dung được bàn giao

Phân loại mỗi mục thành: tham số yêu cầu, reference/metadata có thể bàn giao theo contract, bulk dataset cần để ở storage, hoặc secret không đưa vào message.

- Interval UTC của partition.
- pandas DataFrame 600 MiB.
- Manifest URI có version/digest.
- API access token.
- Source snapshot ID.
- Một list chứa toàn bộ ba rows của fixture, sau đó tăng lên hàng triệu rows.
- Row count đã đo và quality report reference.
- Một URL signed hết hạn sau năm phút dùng làm identity replay lâu dài.
- External Spark job ID.

Nêu vì sao “serialize được” chưa đủ quyết định nên truyền.

### Bài 2 — Sửa một reference thiếu contract

Producer return:

```json
{
  "path": "/tmp/orders.csv",
  "date": "today",
  "status": "ok"
}
```

Thiết kế lại handoff cho orders/event_date=2026-01-01, source_v7, generation g3. Nêu tối thiểu các trường/đảm bảo cần có và nơi lưu bulk data.

Phân biệt contract version, schema version và source snapshot.

### Bài 3 — Crash trước hoặc sau publication

Xét hai ca:

1. Producer mới ghi object A, chưa ghi object B/manifest thì worker chết.
2. Producer ghi đầy đủ, registry chấp nhận publication nhưng response về orchestrator bị mất.

Consumer có được chạy với output ca1 không? Retry ở ca2 nên làm gì? Nếu attempt mới tạo một artifact khác cho cùng logical output g3 thì xử lý thế nào?

### Bài 4 — Empty khác missing và corrupt

Dùng lab:

- Ref row_count=3 nhưng object A mất.
- Bytes object A bị sửa.
- Ref generation bị đổi thành g4.
- Artifact rỗng có manifest hợp lệ và được registry mới chấp nhận.
- Quality pass của một artifact khác được gửi kèm orders ref.

Nêu quyết định của consumer cho từng ca, cùng metadata giúp phát hiện lỗi. Có nên fallback sang latest hoặc empty DataFrame không?

### Bài 5 — Tính quy mô message

Giả sử 100 outputs, mỗi dataset 600 MiB và mỗi reference tối đa 2 KiB.

1. Tính một lần biểu diễn bulk payload và tổng envelope budget.
2. Con số reference có phải tổng network/storage của pipeline không?
3. Nếu mỗi file URI 200 bytes và có 1.000.000 files, riêng chuỗi URIs đã khoảng bao nhiêu bytes/MiB chưa tính JSON overhead?
4. Vì sao chuyển dataset thành list URIs chưa tự giải quyết metadata scale?

### Bài 6 — Đọc mẫu Airflow

Cho biết:

- Khi định nghĩa DAG, `orders_ref_arg` có phải dataset đã materialize không?
- `multiple_outputs=False` có tự giới hạn bytes không?
- Vì sao downstream không nên đọc `/tmp` của producer?
- Params hợp lệ có chứng minh caller được phép đọc mọi URI không?
- Data interval có tự freeze source data không?
- Backend object-storage XCom có tự tạo immutable artifact/schema/quality contract không?

### Bài 7 — Fan-out và lifecycle

Một planner định return một triệu file paths để tạo một mapped task mỗi file.

Thiết kế cách giảm cardinality bằng partition/shard/batch references hoặc compute engine. Nêu nơi lưu plan metadata và cách giới hạn số units, thay vì load không giới hạn ở parse time.

Sau khi producer success, có thể GC files ngay không? Nêu các consumer/replay/retention facts cần biết.

### Bài 8 — Lineage, quality và replay

Một quality report status passed nói về artifact g2. Transform nhận input orders g3 nhưng chỉ kiểm tra dataset name và status passed.

Chỉ ra lỗi contract. Thiết kế một bộ metadata đủ để pin input, gate quality và công bố output mới.

Chọn ba failure-injection tests quan trọng khi chuyển từ `return dataframe` sang `return ref`; nêu bằng chứng cần xem ngoài task success.

## 14. Tự đối chiếu

### Đáp án 1

| Mục | Phân loại |
|---|---|
| Interval UTC | Tham số scope, cần resolve ổn định |
| DataFrame 600 MiB | Bulk dataset, lưu/đọc qua data storage |
| Manifest URI + version/digest | Reference phù hợp khi đã publish/authorize |
| API access token | Secret, resolve bằng identity/connection phù hợp |
| Source snapshot ID | Metadata pin nội dung nguồn |
| List rows tăng lên hàng triệu | Bulk dataset, không là handoff có scale |
| Actual row count + report ref | Metadata nhỏ theo policy |
| Signed URL năm phút | Access mechanism tạm thời, không là durable identity |
| External Spark job ID | Metadata vận hành để poll/reattach/reconcile |

Serialize được chỉ là khả năng biểu diễn giá trị. Cần xét bytes, cardinality, lifecycle, deserialization cost, quyền, retry và semantics dữ liệu.

Ba rows trong toy test có thể fit một message, nhưng mục tiêu của pipeline lớn vẫn là giữ ranh giới contract: không biến cùng interface thành nơi truyền toàn bộ rows khi workload tăng.

### Đáp án 2

Bulk data nằm ở storage dùng chung hoặc table engine, có identity/version được công nhận. Handoff có thể gồm dataset orders, partition event_date=2026-01-01, interval UTC đã chốt, source_v7, generation g3, format/schema version, manifest URI/digest, artifact ID và actual row count.

Producer chỉ return reference sau khi materialization/validation/publication theo protocol hoàn tất. Consumer có quyền đọc và biết cách xác minh đúng phiên bản.

`/tmp` không dùng làm shared reference. `today` không xác định một scope tái lập khi retry khác ngày. `status="ok"` chưa nói bytes nào đã commit hoặc checks nào đã chạy.

Contract version mô tả envelope/manifest; schema version mô tả dữ liệu; source snapshot chốt nội dung nguồn. Ba trường không thay thế nhau.

### Đáp án 3

Ca1 chưa có artifact hoàn tất và chưa publication; consumer không được coi object A như dataset đủ. Retry có thể tiếp tục/rebuild staging theo ownership/commit contract, nhưng không publish danh sách thiếu B.

Ca2 cần tìm publication của cùng operation/input/generation. Nếu đúng artifact đã được chấp nhận, trả lại cùng ref. Không append dữ liệu thêm lần nữa hoặc chọn input latest mới.

Hai artifacts khác nhau cho cùng output g3 là conflict theo registry lab. Hệ thật cần unique key/CAS/transaction hoặc revision policy rõ; không tự nhận bản cuối tới sau. Nếu muốn input/code mới, tạo generation mới có chủ đích.

XCom return bị mất không có nghĩa dataset publication bị mất. Publication registry/commit evidence cho phép reconcile trạng thái đó.

### Đáp án 4

| Ca | Quyết định |
|---|---|
| Object A mất | Missing dependency, fail/reconcile theo policy |
| Object A bị sửa | Byte length/checksum mismatch, từ chối |
| Ref đổi sang g4 | Scope/generation khác expected, từ chối |
| Empty manifest hợp lệ, registry độc lập | Chấp nhận empty theo contract, rows 0/total 0 |
| Quality pass của artifact khác | Không dùng làm gate cho input hiện tại |

Metadata cần gồm scope/version/digests, actual counters và input artifact ID của quality report. Checksum không thay business quality; status passed không thay identity.

Không fallback sang latest hoặc empty khi lỗi. Làm vậy đổi input hoặc biến sự cố thành kết quả “không có dữ liệu”. Empty artifact hợp lệ là một publication có bằng chứng riêng.

### Đáp án 5

Một lần biểu diễn bulk payload:

```text
100 × 600 MiB = 60.000 MiB ≈ 58,6 GiB
```

Envelope budget:

```text
100 × 2 KiB = 200 KiB
```

Bulk dữ liệu vẫn được ghi/đọc trong storage và compute; 200 KiB không là toàn bộ network/storage. Việc tránh bulk qua orchestrator không loại bỏ data IO.

Riêng một triệu URI 200 bytes:

```text
1.000.000 × 200 = 200.000.000 bytes
200.000.000 / 1.048.576 ≈ 190,7 MiB
```

Chưa tính JSON brackets, quotes, separators, other fields hoặc copies. Một list file paths vẫn có thể làm message/scheduler/worker quá tải. Dùng manifest/table metadata và sharding/planning có bounds phù hợp.

Các kích thước là giả định bài, không là giới hạn backend thực tế.

### Đáp án 6

`orders_ref_arg` ở parse time là dependency/value reference của TaskFlow, không là dataset đã chạy xong. Resolved DatasetRef tới callable downstream ở runtime.

`multiple_outputs=False` chỉ điều khiển cách output dict được chia, không tự kiểm tra byte budget. Adapter cần validate bytes/schema/authorization.

File scratch producer có thể không tồn tại trên worker downstream hoặc mất khi retry/restart. Data storage dùng chung cùng version/publication contract mới là handoff.

Params validation không thay authorization. Data interval không freeze nguồn; cần pin snapshot/version riêng. Object-storage backend của XCom offload serialized messages, không tự cung cấp semantics artifact nghiệp vụ, schema, quality gate hoặc durable publication registry.

### Đáp án 7

Có thể lưu plan manifest ở storage, chia theo partitions/shards/batches có cardinality được giới hạn. Orchestrator map một tập units đủ lớn và bounded; compute engine xử lý files bên trong unit. Nếu số units vẫn quá lớn, cần tầng batching/admission phù hợp thay vì tăng message vô hạn.

Planner resolve metadata ở runtime, không quét storage/tạo dataset tại DAG parse time. Một URI plan không tự được `expand` hiểu thành tasks; cần planner/adapter rõ.

Producer success chưa đủ để GC. Cần biết downstream nào còn cần data, thời gian retry/replay/backfill được hỗ trợ, snapshot/reference dependencies và audit retention. Dọn orphan staging theo ownership khác với xóa published artifacts đang được tham chiếu.

### Đáp án 8

Report g2 không chứng minh input g3 đạt quality. Gate phải so đúng artifact ID/snapshot/manifest digest, scope và check-suite version, không chỉ dataset name và status.

Metadata cần pin:

```text
resolved input request:
  dataset/partition/interval
  source snapshot
  artifact ID + version/digest
  schema/contract version

quality result:
  input artifact ID
  check-suite version
  observed counts/status
  detailed report ref

output publication:
  output generation/artifact ID
  exact input artifact lineage
  transform/code version
  accepted publication identity/revision
```

Ba tests quan trọng có thể chọn:

1. Producer chết sau publication nhưng trước return: retry tìm cùng output, không tạo duplicate/conflict âm thầm.
2. Consumer chạy worker khác và object bị mất/corrupt: quyền/storage resolution hoạt động, lỗi bị phát hiện và không fallback empty/latest.
3. Hai producers cùng key hoặc quality report sai artifact: registry/gate từ chối conflict/sai phiên bản, current output không nhận nhầm.

Bằng chứng cần xem data storage/manifest/registry, quality report identity, object counts/versions và message bytes. Task success chỉ là một phần của kết luận.
