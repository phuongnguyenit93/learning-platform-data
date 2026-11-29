# Định nghĩa công việc, lần chạy và tập dữ liệu đầu vào

## 1. Vì sao phải phân biệt công việc với lần chạy?

Trong **DATA_PROCESSING**, một pipeline thường đọc dữ liệu, chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections, Stream API hoặc một nền tảng xử lý dữ liệu. Khi xử lý **theo lô (batch processing)**, pipeline làm việc với một **tập đầu vào có ranh giới** để tạo ra đầu ra cho một kỳ báo cáo, một lần đồng bộ hoặc một đợt xử lý đã xác định.

Giả sử cửa hàng muốn tổng hợp số đơn và doanh thu theo khu vực **mỗi ngày**. Công thức và logic không thay đổi hằng ngày, nhưng dữ liệu đầu vào và thời điểm thực hiện thay đổi. Đêm 29/11 hệ thống chạy một lần; nếu sink lỗi, nó chạy lại; sau một tuần, nhóm vận hành muốn tính lại số liệu ngày 29/11 khi nhận được một bản sửa dữ liệu nguồn.

Nếu không phân biệt rõ ba khái niệm, rất dễ xảy ra các lỗi sau:

- Gọi một **job** mới chỉ vì cùng một công việc được retry, khiến hệ thống lưu nhiều bản kết quả trùng.
- Lấy “mọi dòng hiện có lúc job đọc” làm input, nên lần chạy lại nhìn thấy những dòng vừa được bổ sung, dù tên kỳ báo cáo không đổi.
- Dùng `runId` ngẫu nhiên làm khóa dữ liệu nghiệp vụ; retry lại ghi thêm một bộ kết quả thay vì thay thế kết quả cũ.
- Giả định job chạy lúc 00:00 thì đầu vào chính là tất cả sự kiện xảy ra trước 00:00, dù dữ liệu có thể đến muộn.
- Không biết đầu ra được tính từ **snapshot nào**, phiên bản quy tắc nào, hoặc danh mục tham chiếu nào nên không thể đối soát.

Để thiết kế batch có thể kiểm chứng, phải định nghĩa tường minh:

1. **Công việc (job definition)**: *phải làm phép xử lý gì*.
2. **Lần chạy (job run)**: *đã yêu cầu thực hiện công việc ấy cho phạm vi nào*.
3. **Tập dữ liệu đầu vào (input dataset/snapshot)**: *chính xác dữ liệu nào thuộc phạm vi được xử lý*.

Đây là ba đối tượng có **vòng đời và định danh khác nhau**. Chúng liên kết với nhau, nhưng không thể thay thế cho nhau.

## 2. Ba đối tượng cốt lõi và quan hệ của chúng

| Đối tượng | Trả lời câu hỏi | Ví dụ định danh | Nội dung chính |
| --- | --- | --- | --- |
| **Job definition** | Công việc xử lý **như thế nào**? | `daily-order-summary@v3` | Bước xử lý, rule version, schema đầu vào/đầu ra, tham số, mục tiêu, điều kiện lỗi |
| **Logical job run** | Công việc áp dụng cho **kỳ và input nào**? | `orders-2026-11-29-cut-01` | Kỳ nghiệp vụ, snapshot/cut, phiên bản quy tắc, đầu ra dự kiến |
| **Run attempt** | Một lần **thực thi cụ thể** của logical run diễn ra ra sao? | `attempt-1`, `attempt-2` | Thời gian bắt đầu/kết thúc, trạng thái, worker, lỗi, checkpoint |
| **Input dataset** | **Những bản ghi nào** được đưa vào? | `orders-snapshot-2026-11-29-01` | Manifest, vị trí nguồn, file/partition, schema, checksum, ranh giới thời gian |

Một **job definition** có thể được chạy nhiều lần. Một **logical run** có thể phải thử thực thi nhiều lần (*attempts*) vì lỗi kỹ thuật. Một **input dataset** có thể được sử dụng lại khi cần so sánh hai phiên bản thuật toán. Không phải mọi hệ thống orchestration đều dùng cùng tên đối tượng, nên khi thiết kế hãy chọn thuật ngữ nhất quán và ghi nghĩa của từng định danh.

~~~mermaid
flowchart TD
    J["Job definition: logic + rule version"] --> R["Logical run: kỳ + input + tham số"]
    D["Input snapshot / manifest đã chốt"] --> R
    R --> A1["Attempt 1"]
    R --> A2["Attempt 2 sau lỗi hoặc retry"]
    A1 --> S1["Kết quả tạm / trạng thái FAILED"]
    A2 --> S2["Kết quả đã kiểm chứng / COMMITTED"]
    S2 --> O["Đầu ra công bố theo khóa kết quả ổn định"]
~~~

**Điểm quan trọng:** attempt 2 không nhất thiết là “một báo cáo mới”. Nếu vẫn cùng logical run, cùng đầu vào và cùng phiên bản quy tắc, nó thường là **thử lại** để hoàn tất kết quả ban đầu.

## 3. Job definition: hợp đồng xử lý, không phải một tiến trình đang chạy

Một **job definition** là bản mô tả có thể tái sử dụng về cách biến đổi một tập dữ liệu đầu vào thành đầu ra. Trong chương trình Java đơn giản, nó có thể được mô tả bằng code và cấu hình; trong hệ thống có scheduler, nó thường gắn với một DAG hoặc pipeline gồm nhiều bước.

Ví dụ job **`daily-order-summary`**:

1. Đọc các đơn thuộc một kỳ ngày nghiệp vụ và một nguồn/snapshot đã chốt.
2. Kiểm tra schema, mã đơn, khu vực, tiền tệ và trạng thái.
3. Chọn **một trạng thái có thẩm quyền trên mỗi orderId** nếu nguồn có nhiều revision.
4. Bỏ đơn hủy theo chỉ số đã định nghĩa; đưa bản ghi lỗi vào quarantine theo hợp đồng.
5. Join danh mục khu vực đúng phiên bản hoặc thời điểm hiệu lực.
6. Nhóm theo region, tính **`sumAmount` và `eligibleOrderCount`**.
7. Kiểm tra bất biến; ghi ra đầu ra versioned và công bố sau khi hoàn tất.

### 3.1. Các thành phần nên có

| Thành phần | Ví dụ | Vì sao quan trọng |
| --- | --- | --- |
| `jobName` | `daily-order-summary` | Định danh chức năng |
| `jobVersion` / `ruleVersion` | `v3` | Có thể lặp đúng luật cũ |
| `inputContract` | `order-canonical-v2` | Ràng buộc kiểu, đơn vị, khóa và null |
| `outputContract` | `region-summary-v1` | Ràng buộc grain và schema đầu ra |
| `businessTimeZone` | `Asia/Ho_Chi_Minh` | Xác định ranh giới ngày nghiệp vụ |
| `eligibilityRule` | Valid, không hủy, một orderId một lần | Tử số và mẫu số thống nhất |
| `referenceVersion` | `regions-v5` | Join dữ liệu tham chiếu có thể tái lập |
| `errorPolicy` | Quarantine có lý do; lỗi nghiêm trọng thì dừng | Không bỏ bản ghi lỗi im lặng |
| `resourcePolicy` | Kích thước batch, số worker, giới hạn bộ nhớ | Không làm pipeline quá tải |
| `publicationPolicy` | Stage → validate → atomic publish/upsert | Tránh đầu ra dở dang hoặc trùng khi retry |

Job definition không nên được ghi lại bằng cách sửa trực tiếp một vài tham số tùy ý cho mỗi attempt mà không lưu lịch sử. Nếu thay điều kiện lọc, cách quy đổi tiền hay cách xử lý đơn hủy, **đó là thay đổi quy tắc**; cần đánh dấu phiên bản và quyết định rõ có backfill các kỳ đã công bố hay không.

### 3.2. Tham số công việc không phải lúc nào cũng là metadata

Tham số có thể thay đổi ngữ nghĩa kết quả:

- `businessDate` chọn kỳ dữ liệu.
- `inputSnapshotId` hoặc khoảng offset chọn **tập bản ghi**.
- `referenceDataVersion` chọn bản danh mục tham chiếu cho join.
- `roundingMode`, `currency`, `ruleVersion` quyết định phép tính.
- `regionFilter` có thể thay đổi mẫu số tổng hợp.

Nếu các giá trị này khác nhau, hai lần chạy có thể trả kết quả khác nhau **một cách hợp lệ**. Không được yêu cầu cùng kết quả chỉ vì job name giống nhau.

Ngược lại, số worker hoặc kích thước batch thường là **tham số triển khai**, không được làm đổi kết quả nghiệp vụ khi phép xử lý được thiết kế tái lập. Tuy nhiên, sử dụng `double` trong tổng hợp song song có thể tạo sai số khác nhau theo thứ tự gộp; nếu cần kết quả khớp từng đơn vị tiền, nên dùng số học chính xác.

## 4. Logical run, attempt và retry

### 4.1. Định danh lần chạy phải có ngữ nghĩa

Một hệ thống có thể gán:

~~~text
jobName        = daily-order-summary
ruleVersion    = v3
businessDate   = 2026-11-29
timeZone       = Asia/Ho_Chi_Minh
snapshotId     = orders-snapshot-2026-11-29-cut-01

logicalRunId   = daily-order-summary/2026-11-29/cut-01/v3
attemptId      = attempt-02
~~~

`logicalRunId` nêu **mục tiêu xử lý**; `attemptId` là định danh **một lần thử**. Một lần thử mới của cùng logical run có thể chạy trên worker khác hoặc lúc khác, nhưng vẫn phải sử dụng đầu vào và quy tắc đã chốt của logical run.

Không phải mọi hệ thống đều có cấu trúc ID như trên. Điều bắt buộc là xác định:

- Cái gì khiến hai yêu cầu được xem là **cùng logical run**?
- Khi nào một lần chạy khác phải tạo **logical run mới** (ví dụ đầu vào mới, version luật mới)?
- Đầu ra được **thay thế/upsert** theo khóa logic nào?
- Nếu hai attempt cùng chạy, ai được quyền **công bố** kết quả?

### 4.2. Vòng đời tham khảo

Một lần chạy có thể đi qua những trạng thái:

~~~mermaid
flowchart LR
    P["PLANNED"] --> Q["INPUT_FROZEN"]
    Q --> R["RUNNING"]
    R --> V["VALIDATING"]
    V --> C["COMMITTED"]
    R --> F["FAILED"]
    V --> F
    F --> T["RETRYING / attempt mới"]
    T --> R
    R --> X["CANCELLED"]
~~~

Đây là **một state machine minh họa**, không phải định dạng bắt buộc. Cần định nghĩa trạng thái nào thuộc **logical run** và trạng thái nào thuộc **attempt**. Ví dụ attempt 1 có thể FAILED, attempt 2 COMMITTED, còn logical run cuối cùng là SUCCEEDED.

Đặc biệt, trạng thái `RUNNING` hoặc “đã xử lý 100% record” chưa đồng nghĩa dữ liệu đã **công bố bền vững**. Một bước validate output, commit giao dịch hoặc chuyển con trỏ kết quả vẫn có thể chưa hoàn tất.

### 4.3. Retry khác backfill

| Tình huống | Input và rule | Tên gọi phù hợp | Đầu ra |
| --- | --- | --- | --- |
| Lỗi network, chạy lại cùng nguồn | **Giống nhau** | Retry cùng logical run | Hoàn tất cùng kết quả kỳ vọng |
| Tăng số worker rồi chạy lại cùng snapshot | Giống nhau | Rerun/retry kỹ thuật | Kết quả nghiệp vụ tương đương |
| Nguồn nhận thêm sửa đổi cho ngày cũ | **Input cut mới** | Recompute/backfill | Phiên bản kết quả mới, đối soát phần chênh |
| Đổi cách lọc đơn hủy | **Rule version mới** | Reprocessing/backfill | Phát hành kết quả theo rule mới |
| Chạy cho ngày 30/11 | **Kỳ mới** | Logical run mới | Kết quả của kỳ khác |

Nếu một bài kiểm tra hỏi “chạy lại cùng ngày có phải retry không?”, câu trả lời **phụ thuộc snapshot và rule version**. Chỉ cùng ngày chưa đủ xác định cùng lần chạy logic.

## 5. Tập đầu vào: tập có ranh giới, không phải “mọi thứ đang thấy”

Trong batch, input có thể là file, bảng database, một snapshot object storage, manifest nhiều phân vùng, hoặc khoảng thay đổi của một change log. Điểm chung là cần biết **tập nào được tính**.

### 5.1. Bốn cách đóng ranh giới thường gặp

| Loại đầu vào | Cách chốt phạm vi | Điều kiện quan trọng |
| --- | --- | --- |
| **Snapshot bất biến** | `snapshotId` hoặc phiên bản bảng | Không đổi trong lúc job đọc; có thể truy lại |
| **Manifest file** | Danh sách file + phiên bản/size/checksum | Không tự nhận file mới ngoài manifest |
| **Khoảng change log** | `(lastCommitted, highWater]` theo partition/nguồn | Vị trí theo thứ tự commit có thẩm quyền, retention đủ |
| **Truy vấn theo thời gian** | `[start, end)` kết hợp snapshot/cut | Timestamp có nghĩa đúng; xử lý đến muộn và commit lệch thời gian |

Một truy vấn như “`WHERE created_at < NOW()`” có thể cho tập khác nhau giữa hai lần thực thi, dù cùng run ID. Để chạy lại kết quả ổn định, phải **đóng băng thời điểm/cut** hoặc dùng snapshot có thể truy cập được.

### 5.2. Ranh giới thời gian: ngày nghiệp vụ và ngày máy chạy

Với ngày `2026-11-29` ở múi giờ `Asia/Ho_Chi_Minh`, khoảng ngày nghiệp vụ là:

~~~text
[2026-11-29T00:00:00+07:00,
 2026-11-30T00:00:00+07:00)
~~~

Khi chuyển các đầu mút này thành `Instant` UTC, ta nhận:

~~~text
[2026-11-28T17:00:00Z,
 2026-11-29T17:00:00Z)
~~~

Dùng **khoảng nửa mở** `[start, end)` giúp một sự kiện đúng tại `end` thuộc ngày tiếp theo, không thuộc hai ngày. Nhưng phải chốt trường thời gian đang lọc là **`eventTime`, `createdAt`, `updatedAt` hay `ingestionTime`**. Một event xảy ra trong ngày nhưng được nhận sau giờ chốt có thể không nằm trong snapshot của lần chạy đầu tiên.

**Ngày job bắt đầu** không tự xác định đầu vào. Một job chạy lúc 02:00 ngày 30/11 có thể tính kỳ 29/11, với snapshot chốt lúc 01:30; nếu nguồn đến muộn sau 01:30, cần chính sách **late-data correction/backfill**.

### 5.3. Snapshot hay change log?

- **Snapshot hiện hành:** phù hợp báo cáo “trạng thái đơn tại thời điểm chốt”. Nó có thể chứa một dòng mỗi đơn sau khi chọn revision.
- **Append-only change log:** phù hợp đồng bộ cập nhật, dựng lịch sử và phát hiện xóa nếu log chứa tombstone/CDC.
- **Tập sự kiện trong một cửa sổ:** phù hợp đếm sự kiện xảy ra trong kỳ; cần định nghĩa event time, nguồn và chính sách đến muộn.

Nếu báo cáo muốn **giá trị đơn hàng hiện hành**, cộng tất cả event cập nhật trong change log sẽ nhân giá trị của cùng đơn. Phải dựng trạng thái hiện hành (giữ revision có thẩm quyền, xử lý xóa) trước khi tổng hợp. Nếu báo cáo muốn **số lần thay đổi trạng thái**, việc khử trùng theo orderId lại làm mất các sự kiện hợp lệ.

**Tập đầu vào và grain đầu ra là hai hợp đồng liên quan nhưng không đồng nhất.**

## 6. Manifest: ghi lại chính xác những gì job được phép đọc

Một manifest có thể chứa danh sách file/partition, checkpoint nguồn, schema version và checksum. Ví dụ mô hình:

~~~yaml
input_dataset:
  snapshot_id: orders-2026-11-29-cut-01
  source_system: order-service
  source_generation: gen-7
  business_date: "2026-11-29"
  business_time_zone: Asia/Ho_Chi_Minh
  event_time_interval:
    start_inclusive: "2026-11-28T17:00:00Z"
    end_exclusive: "2026-11-29T17:00:00Z"
  snapshot_cut: "2026-11-30T01:30:00+07:00"
  schema_version: order-canonical-v2
  currency: VND
  reference_data:
    region_catalog_version: regions-v5
  parts:
    - uri: "s3://example-bucket/orders/2026-11-29/part-0001.parquet"
      object_version: "ver-001"
      records: 10000
      checksum_sha256: "<sha256-of-original-file>"
    - uri: "s3://example-bucket/orders/2026-11-29/part-0002.parquet"
      object_version: "ver-002"
      records: 8000
      checksum_sha256: "<sha256-of-original-file>"
  expected_physical_rows: 18000
~~~

Các đường dẫn, phiên bản và checksum trên là **giả lập**, không đại diện một nguồn dữ liệu có thật. Manifest cần phù hợp cách hệ thống lưu trữ bảo đảm **immutability**. Chỉ liệt kê đường dẫn không đủ nếu nội dung tại đường dẫn có thể bị ghi đè. Với object storage có versioning, nên dùng object version; với snapshot database, cần snapshot/transaction ID; với change log, cần topic/partition và mốc offset.

### 6.1. Metadata cần ghi để đối soát

**Tối thiểu cần biết:**

1. `snapshotId` hoặc các source positions đã chốt.
2. Danh tính nguồn và `generation/epoch` nếu có thể xây lại nguồn.
3. Danh sách phần dữ liệu và khả năng kiểm tra không thay đổi.
4. Schema version, encoding, định dạng số, đơn vị tiền, thời gian.
5. Định nghĩa khoảng thời gian và mốc “as of”.
6. Phiên bản dimension/tham chiếu dùng cho join.
7. Số dòng/kích thước/chỉ số kiểm tra phù hợp nguồn.
8. Chính sách dữ liệu lỗi, duplicate, tombstone và bản đến muộn.

Nếu nguồn không cho snapshot có thể tái lập, phải **nêu giới hạn tái lập** rõ trong hợp đồng. Không thể đảm bảo hai lần chạy sẽ thấy cùng dữ liệu chỉ bằng cách lưu thời điểm bắt đầu và ghi log.

### 6.2. Nhiều nguồn: phải chốt lát cắt nhất quán

Một batch có thể join:

- Đơn hàng tại một source cut.
- Bảng khách hàng tại một snapshot khác.
- Bảng tỷ giá theo ngày hiệu lực.
- Danh mục khu vực theo phiên bản.

Nếu retry chỉ giữ snapshot đơn hàng mà đọc khách hàng “mới nhất”, kết quả theo hạng khách hoặc khu vực có thể đổi giữa hai attempt. Input dataset của **toàn pipeline** phải định nghĩa **tập các nguồn và phiên bản** hoặc quy tắc join theo thời điểm hiệu lực, không chỉ ID của file fact chính.

Không phải hệ thống nhiều nguồn nào cũng có transaction toàn cục; khi không thể chụp đồng thời, cần chiến lược **as-of join**, versioned reference, hoặc công bố rõ snapshot của từng nguồn và quy tắc nhất quán được chấp nhận.

## 7. Ví dụ xuyên suốt: tổng hợp đơn theo khu vực

Giả sử công việc `daily-order-summary@v1` tổng hợp từ một snapshot đã xác thực rằng **mỗi orderId là một đơn hiện hành duy nhất**. Đơn có trạng thái hủy được giữ trong snapshot để đối soát, nhưng không đóng góp vào doanh thu hợp lệ.

**Tập đầu vào đã chốt**:

| orderId | region | amount (VND theo ví dụ có scale 2) | status |
| --- | --- | ---: | --- |
| DH01 | HCM | 100.00 | CONFIRMED |
| DH02 | HCM | 50.00 | CONFIRMED |
| DH03 | HN | 200.00 | CONFIRMED |
| DH04 | HN | 80.00 | CANCELED |
| DH05 | DN | 0.00 | CONFIRMED |

Cùng một input snapshot gồm **5 đơn**, chỉ **4 đơn đủ điều kiện** để tính doanh thu. Kết quả đúng:

| region | Tổng S | Số đơn hợp lệ N | Trung bình S/N |
| --- | ---: | ---: | ---: |
| HCM | 150.00 | 2 | 75.00 |
| HN | 200.00 | 1 | 200.00 |
| DN | 0.00 | 1 | 0.00 |
| **Toàn bộ** | **350.00** | **4** | **87.50** |

Lưu ý **DN có một đơn số tiền bằng 0** nên `count = 1`, khác nhóm không có đơn nào (`count = 0`, trung bình không xác định). Nếu bản ghi DH04 bị hủy, nó không đóng góp vào **cả tổng và số lượng**, chứ không phải trừ tiền khỏi tổng nhưng vẫn giữ nó trong mẫu số.

### 7.1. Chạy lần hai có được thay đổi đầu ra?

- **Cùng job definition + cùng snapshot + cùng rule version:** kết quả theo các trường nghiệp vụ phải giống nhau, dù `attemptId` và thời điểm chạy khác.
- **Snapshot mới nhận bổ sung/sửa DH03:** đó là một tập đầu vào mới; tổng mới có thể khác và cần công bố như **phiên bản kết quả mới**.
- **Đổi quy tắc loại đơn hủy:** đó là phiên bản tính toán khác; không gọi kết quả mới là kết quả retry cùng hợp đồng.
- **Tự ý thay số lượng worker:** về nguyên tắc không được làm đổi S và N khi tính bằng số học chính xác và cùng dữ liệu; nếu dùng floating point thì cần định nghĩa mức sai số.

## 8. Java 17: mô hình hóa job, attempt và input snapshot

Đoạn mã dưới đây tập trung vào **phân chia trách nhiệm**. Nó nhận một `InputSnapshot` chứa dữ liệu hữu hạn, kiểm tra bất biến của snapshot, lọc và tổng hợp qua Java Stream API. Lần chạy tạo `BatchResult` theo dữ liệu nghiệp vụ **không chứa attemptId**, do đó hai attempt trên cùng input/rule tạo kết quả bằng nhau.

Giả định:

- Input đã được parse thành Java objects, đã chuẩn hóa `region` và loại trừ sự mơ hồ về đơn vị tiền.
- Trong snapshot này, `orderId` là duy nhất toàn hệ thống; nếu thực tế có nhiều tenant thì phải dùng khóa ghép `(tenantId, orderId)`.
- Số tiền hợp lệ không âm, scale 2, và có trạng thái `CONFIRMED` hoặc `CANCELED`.
- Ví dụ **không thực hiện** I/O đến nguồn, storage hay sink và **không giả vờ bảo đảm exactly-once** qua mất điện.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.*;
import java.util.stream.Collectors;

public final class BatchJobExample {
    private BatchJobExample() {}

    enum Status { CONFIRMED, CANCELED }

    public record Order(
            String orderId, String region,
            BigDecimal amount, Status status) {}

    public record JobDefinition(
            String name, String ruleVersion,
            LocalDate businessDate, ZoneId businessZone) {
        public JobDefinition {
            Objects.requireNonNull(name, "name");
            Objects.requireNonNull(ruleVersion, "ruleVersion");
            Objects.requireNonNull(businessDate, "businessDate");
            Objects.requireNonNull(businessZone, "businessZone");
            if (name.isBlank() || ruleVersion.isBlank()) {
                throw new IllegalArgumentException("Blank job identity");
            }
        }
    }

    public record InputSnapshot(
            String snapshotId, List<Order> rows) {
        public InputSnapshot {
            if (snapshotId == null || snapshotId.isBlank()) {
                throw new IllegalArgumentException("Blank snapshotId");
            }
            rows = List.copyOf(Objects.requireNonNull(rows, "rows"));
        }
    }

    // Một logical run có thể có nhiều attemptNumber.
    public record RunAttempt(
            String logicalRunId,
            int attemptNumber,
            String expectedSnapshotId) {
        public RunAttempt {
            if (logicalRunId == null || logicalRunId.isBlank()
                    || expectedSnapshotId == null
                    || expectedSnapshotId.isBlank()
                    || attemptNumber <= 0) {
                throw new IllegalArgumentException("Invalid run attempt");
            }
        }
    }

    public record Totals(BigDecimal sum, long count) {
        public Totals {
            Objects.requireNonNull(sum, "sum");
            if (count < 0) {
                throw new IllegalArgumentException("Negative count");
            }
        }

        public Totals plus(Totals other) {
            return new Totals(
                    sum.add(other.sum()),
                    Math.addExact(count, other.count()));
        }

        public Optional<BigDecimal> average() {
            if (count == 0L) return Optional.empty();
            return Optional.of(sum.divide(
                    BigDecimal.valueOf(count),
                    2, RoundingMode.HALF_UP));
        }
    }

    public record BatchResult(
            String jobName, String ruleVersion,
            LocalDate businessDate, String snapshotId,
            int inputCount, int eligibleCount,
            SortedMap<String, Totals> byRegion) {}

    private static final Set<String> REGIONS =
            Set.of("HCM", "HN", "DN");

    private static Order validated(Order raw) {
        Objects.requireNonNull(raw, "order");
        if (raw.orderId() == null || raw.orderId().isBlank()
                || raw.region() == null || !REGIONS.contains(raw.region())
                || raw.amount() == null || raw.status() == null) {
            throw new IllegalArgumentException("Invalid order: " + raw);
        }
        BigDecimal value = raw.amount()
                .setScale(2, RoundingMode.UNNECESSARY);
        if (value.signum() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        return new Order(raw.orderId(), raw.region(), value, raw.status());
    }

    public static BatchResult execute(
            JobDefinition job,
            InputSnapshot input,
            RunAttempt attempt) {
        Objects.requireNonNull(job, "job");
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(attempt, "attempt");

        // Một attempt không được đổi snapshot của logical run.
        if (!input.snapshotId().equals(attempt.expectedSnapshotId())) {
            throw new IllegalArgumentException("Wrong input snapshot");
        }

        Set<String> seenIds = new HashSet<>();
        List<Order> clean = new ArrayList<>(input.rows().size());

        for (Order raw : input.rows()) {
            Order row = validated(raw);
            if (!seenIds.add(row.orderId())) {
                throw new IllegalArgumentException(
                        "Duplicate orderId: " + row.orderId());
            }
            clean.add(row);
        }

        // Một bản ghi chỉ đóng góp vào S và N nếu CONFIRMED.
        List<Order> eligible = clean.stream()
                .filter(o -> o.status() == Status.CONFIRMED)
                .toList();

        Totals zero = new Totals(
                BigDecimal.ZERO.setScale(2), 0L);

        SortedMap<String, Totals> grouped = eligible.stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        TreeMap::new,
                        Collectors.reducing(
                                zero,
                                (Order o) -> new Totals(o.amount(), 1L),
                                Totals::plus)));

        return new BatchResult(
                job.name(),
                job.ruleVersion(),
                job.businessDate(),
                input.snapshotId(),
                input.rows().size(),
                eligible.size(),
                Collections.unmodifiableSortedMap(
                        new TreeMap<>(grouped)));
    }

    public static void main(String[] args) {
        JobDefinition job = new JobDefinition(
                "daily-order-summary",
                "v1",
                LocalDate.of(2026, 11, 29),
                ZoneId.of("Asia/Ho_Chi_Minh"));

        InputSnapshot snapshot = new InputSnapshot(
                "orders-2026-11-29-cut-01",
                List.of(
                        new Order("DH01", "HCM",
                                new BigDecimal("100.00"), Status.CONFIRMED),
                        new Order("DH02", "HCM",
                                new BigDecimal("50.00"), Status.CONFIRMED),
                        new Order("DH03", "HN",
                                new BigDecimal("200.00"), Status.CONFIRMED),
                        new Order("DH04", "HN",
                                new BigDecimal("80.00"), Status.CANCELED),
                        new Order("DH05", "DN",
                                new BigDecimal("0.00"), Status.CONFIRMED)));

        String logicalRun = "daily-order-summary/2026-11-29/cut-01/v1";
        BatchResult first = execute(
                job, snapshot,
                new RunAttempt(logicalRun, 1, snapshot.snapshotId()));
        BatchResult retry = execute(
                job, snapshot,
                new RunAttempt(logicalRun, 2, snapshot.snapshotId()));

        System.out.println(first.equals(retry)); // true
        System.out.println(first.inputCount());   // 5
        System.out.println(first.eligibleCount()); // 4
        System.out.println(first.byRegion());      // DN/HCM/HN theo khóa

        Totals all = first.byRegion().values().stream()
                .reduce(new Totals(BigDecimal.ZERO.setScale(2), 0L),
                        Totals::plus);

        System.out.println(all.sum().toPlainString()); // 350.00
        System.out.println(all.count());               // 4
        System.out.println(all.average().orElseThrow()
                .toPlainString());                    // 87.50
    }
}
~~~

### 8.1. Đọc kết quả và giới hạn

Đoạn mã cho thấy **định nghĩa job** tồn tại độc lập với **số attempt**. Hai attempt có cùng `logicalRunId`, `snapshotId` và rule version sẽ tạo `BatchResult` bằng nhau trong điều kiện dữ liệu/luật cố định. `attemptNumber` vẫn hữu ích để log và theo dõi retry, nhưng không được trộn vào giá trị doanh thu.

`InputSnapshot` sử dụng `List.copyOf` để tránh caller sửa danh sách qua tham chiếu ban đầu. Đây **không phải** một snapshot nguồn bền vững; nó chỉ là mô phỏng tập đã chốt trong RAM. Trong hệ thống thực, cần manifest, version/checksum và nguồn bất biến.

Bộ đếm có thể đi qua nhiều worker/partition: `Totals.plus` cộng hai trạng thái tổng và số lượng bằng `BigDecimal` và `Math.addExact`. Việc gộp các nhóm không giao nhau phải cho cùng **giá trị số học** khi không làm tròn giữa chừng. Nếu báo cáo yêu cầu JSON/byte tương đương, cần chuẩn hóa scale/schema đầu ra và thứ tự ghi.

Ví dụ chủ động **từ chối dữ liệu sai hoặc duplicate** để tránh làm sai phép tổng hợp. Hệ thống ingestion thực có thể chuyển bản lỗi vào quarantine, nhưng chỉ được coi là đã giải quyết khi trạng thái lỗi được lưu có dấu vết. Việc giữ bản revision nào phải được xác định ở bước xử lý nguồn, không được để `List` đầu vào tình cờ quyết định.

Code chưa tự kiểm tra rằng năm record trong `snapshot` thực sự thuộc `businessDate`; đó là trách nhiệm của khâu tạo snapshot/manifest và xác nhận `eventTime`, `sourceCut` đã được thực hiện đúng. Không thể thay thế kiểm tra provenance này bằng cách truyền một ngày vào `JobDefinition`.

## 9. Thiết kế đọc, xử lý và công bố kết quả cho một run

Một batch run đáng tin cậy thường có các pha:

~~~mermaid
flowchart TD
    A["Chọn job definition và tham số kỳ"] --> B["Đóng băng input snapshot/manifest"]
    B --> C["Tạo logical run + attempt"]
    C --> D["Đọc từng part/batch và validate"]
    D --> E["Normalize / dedup / join / aggregate"]
    E --> F["Ghi staging theo attempt"]
    F --> G["Đối soát kết quả + kiểm tra chất lượng"]
    G --> H{"PASS?"}
    H -- "Không" --> I["FAILED / quarantine / sửa nguồn có kiểm soát"]
    H -- "Có" --> J["Commit / publish đầu ra có khóa ổn định"]
    I --> K["Retry cùng input hoặc tạo phiên bản input mới"]
    K --> C
~~~

Cần phân biệt **dữ liệu trung gian đã được ghi** và **kết quả đã công bố**. Một consumer đọc báo cáo không nên nhìn thấy nửa số partition đã xong và nửa số partition còn chạy.

### 9.1. Staging và atomic publication

Một chiến lược phổ biến:

1. Mỗi attempt ghi output vào vùng **staging** riêng, chưa được người dùng coi là kết quả chính thức.
2. Validate số dòng, tổng tiền, phân nhóm, schema và metadata.
3. Sau khi PASS, công bố bằng cơ chế nguyên tử phù hợp: transaction, atomic pointer/manifest, snapshot commit hoặc upsert theo khóa kết quả.
4. Đánh dấu logical run đã thành công và liên kết output với `snapshotId`, `ruleVersion`.
5. Dọn staging thất bại theo retention đã chốt.

**Không mặc định** lệnh rename file giữa mọi hệ thống lưu trữ là atomic, hoặc ghi một object xong đồng nghĩa cả bộ output nhiều file đã commit. Cần hiểu ngữ nghĩa kho lưu trữ thực tế và cơ chế đọc “chỉ bản đã commit”.

### 9.2. Khóa idempotency cho đầu ra

Ví dụ bảng kết quả báo cáo có thể dùng khóa logic:

~~~text
(jobName, businessDate, ruleVersion, snapshotId, region)
~~~

Một attempt mới của **cùng logical run** ghi vào cùng khóa đầu ra, thay thế hoặc xác nhận giá trị tương đương, thay vì chèn thêm một dòng chỉ vì có `attemptId` mới. Với backfill tạo snapshot mới, đầu ra có thể có version mới; cần chính sách chọn **bản chính thức đang được hiển thị** để tránh người dùng cộng cả kết quả cũ lẫn mới.

`attemptId` vẫn cần lưu trong audit để biết worker nào ghi và thời điểm nào. Nó **không nên** mặc nhiên là khóa phân biệt thực thể kết quả nghiệp vụ.

### 9.3. Hai attempt chạy chồng nhau

Giả sử attempt 1 chậm, bộ điều phối khởi động attempt 2. Attempt 2 hoàn thành trước và công bố kết quả; sau đó attempt 1 mới tiếp tục.

Nếu không có **quyền ghi (lease/fencing token)** hoặc kiểm tra phiên bản commit, attempt 1 có thể ghi đè công bố mới. Cần xác định chỉ một attempt hợp lệ được phép commit ở một thời điểm, hoặc cơ chế so sánh phiên bản/phép ghi có điều kiện, tùy kiến trúc.

Không thể giải quyết lỗi này chỉ bằng cách tạo thêm `runId`, bởi hai attempt vẫn có thể cùng tạo ra side effects hoặc cùng ghi vào đầu ra.

## 10. Checkpoint bên trong batch và khôi phục an toàn

Batch **không bắt buộc** phải xử lý lại toàn bộ input sau lỗi. Với tập rất lớn, một run có thể tạo checkpoint từng partition hoặc từng chunk. Tuy nhiên, checkpoint phải ghi nhận **phần đầu ra/state đã được commit**, không phải chỉ “đã đọc đến dòng nào”.

Giả sử input manifest có ba part:

| Part | Số dòng | Trạng thái |
| --- | ---: | --- |
| `part-0001` | 10.000 | Đã đọc, xử lý và commit thành công |
| `part-0002` | 8.000 | Đã xử lý trong RAM, sink chưa commit |
| `part-0003` | 12.000 | Chưa xử lý |

Sau crash, nếu thiết kế cho phép khôi phục theo part, có thể bỏ qua `part-0001` **chỉ khi** checkpoint/state và kết quả của part đã bền vững. `part-0002` cần xử lý lại hoặc phục hồi theo cơ chế giao dịch phù hợp. `part-0003` chưa thể coi là hoàn thành.

Với phép tổng hợp `sum/count`:

- Nếu lưu **tổng từng part** vào staging theo khóa `(logicalRunId, partId)` và có trạng thái commit, có thể merge đúng một lần các part đã hoàn thành.
- Nếu mỗi lần retry lại **cộng** kết quả của part vào cùng accumulator bền vững mà không biết part đã cộng hay chưa, số liệu sẽ bị nhân đôi.
- Nếu thay input manifest trong lúc resume, checkpoint của part cũ có thể không còn hợp lệ. Phải gắn checkpoint với **manifest fingerprint/snapshotId**.

Ví dụ cơ chế logic:

~~~text
if partResult(partId, snapshotId, ruleVersion) was COMMITTED:
    reuse exactly that result
else:
    process part
    stage/validate part output
    commit part result exactly once under its stable key

after all required parts committed:
    combine committed part results
    validate global invariants
    publish logical run
~~~

Đây là **mô hình xử lý**, không phải một cơ chế exactly-once tự phát sinh từ việc ghi `if`. Kho lưu state/output phải hỗ trợ điều kiện cập nhật hoặc transaction tương ứng; nếu không, cần thiết kế idempotent sink và xử lý retry.

## 11. Batch và dữ liệu đến muộn, cập nhật, xóa

“Đã chốt input cho run” **không** đồng nghĩa “dữ liệu nguồn sẽ không bao giờ có thêm thay đổi cho kỳ đó”.

### 11.1. Dữ liệu đến muộn

Một đơn xảy ra lúc 23:55 ngày 29/11 nhưng chỉ vào hệ thống lúc 02:00 ngày 30/11, sau source cut 01:30:

- Nó **không thuộc snapshot đầu tiên** đã chốt lúc 01:30.
- Cần chính sách late data: đưa vào một lần backfill, cập nhật phiên bản báo cáo hoặc giữ kết quả tạm rồi chốt sau khoảng trễ.
- Không được bí mật bổ sung nó vào input của attempt 2 vốn có cùng snapshot ID như attempt 1.

Một cách làm là công bố `status = PRELIMINARY` khi chưa hết hạn chờ dữ liệu đến muộn, rồi `FINAL` theo luật được duyệt. Nhưng **FINAL cũng là một cam kết nghiệp vụ**, không bảo đảm sự kiện không còn được sửa; hệ thống có thể cần đính chính có phiên bản.

### 11.2. Bản sửa đổi và xóa

Nếu nguồn có một dòng mỗi đơn hiện hành thì snapshot v2 có thể chứa tiền mới của DH03. Nếu nguồn là CDC change log, phải áp toàn bộ các thay đổi đến source cut để dựng trạng thái, kể cả **tombstone**.

Với báo cáo “giá trị đơn hiện hành”:

- Bản revision mới thay bản cũ, không cộng thêm toàn bộ số tiền như đơn mới.
- Tombstone hoặc trạng thái hủy được áp theo luật, không lọc tombstone trước rồi làm “sống lại” bản cũ.
- Nếu đơn chuyển khu vực, phần đóng góp ở khu vực cũ phải được rút rồi áp sang khu vực mới khi cập nhật kết quả tăng dần.

Một lần tính lại toàn phần từ **snapshot mới** có thể đơn giản hơn việc áp delta nếu chi phí/độ phức tạp cho phép. Lựa chọn batch toàn phần hay incremental phải dựa vào tính đúng, khả năng tái lập, thời gian xử lý và chi phí tài nguyên.

### 11.3. Kết quả có phiên bản

Có thể công bố:

~~~text
businessDate=2026-11-29
resultVersion=1
sourceSnapshot=cut-01
status=PRELIMINARY

businessDate=2026-11-29
resultVersion=2
sourceSnapshot=cut-02
status=REVISED
supersedesVersion=1
~~~

Consumer phải biết nên đọc **phiên bản nào**, không cộng hai phiên bản của cùng ngày với nhau. Metadata công bố cần liên kết từ output đến job definition, input snapshot và quyết định điều chỉnh.

## 12. Tổ chức tài nguyên: batch size, bộ nhớ và xử lý song song

### 12.1. Batch size không đồng nghĩa số dòng cả job

Một job có thể xử lý 10 triệu dòng nhưng **mỗi lần đọc** chỉ 5.000 dòng. Batch size là đơn vị lập lịch/buffer, không phải ranh giới toàn bộ logical input.

- Batch nhỏ: ít dữ liệu chờ trong RAM, checkpoint có thể thường xuyên hơn; chi phí gọi sink và điều phối có thể cao.
- Batch lớn: I/O hiệu quả hơn nhưng tăng RAM, độ trễ chốt và lượng việc phải làm lại sau lỗi.
- Chunk theo file/partition: hữu ích để phân công worker, nhưng cần tránh **trùng hoặc bỏ sót ranh giới** giữa chunk.

Giả sử 5.000 bản ghi, payload trung bình 2 KiB, riêng dữ liệu thô khoảng `5000 × 2 KiB ≈ 9.77 MiB`. RAM thực còn có object overhead, bản sao sau parse/normalize, index, queue và cấu trúc aggregate. Không thể kết luận kích thước heap chỉ từ payload trung bình.

### 12.2. Phân vùng song song

Trong xử lý phân tán, mỗi worker có thể xử lý một tập input **không chồng lặp** từ manifest, tạo trạng thái tổng hợp cục bộ, rồi merge.

~~~text
part A -> (sumHCM=100, countHCM=1)
part B -> (sumHCM=250, countHCM=2)
merge  -> (sumHCM=350, countHCM=3)
~~~

Điều này đúng nếu các phần không tính trùng đơn, cùng currency/rule version và phép tổng hợp cho phép kết hợp. Với tiền, dùng `BigDecimal` hoặc số nguyên đơn vị nhỏ nhất để tránh sai số không mong muốn khi đổi thứ tự merge. Với `double`, thứ tự cộng thay đổi có thể làm kết quả khác vài bit.

**Không phải phép xử lý nào cũng có thể chia tùy ý**. Ví dụ dedup toàn cục theo orderId hoặc join theo tenant cần dữ liệu cùng khóa được phân vùng/đối soát đúng. Nếu mỗi worker tự lấy bản “đầu tiên” theo thứ tự nhận, kết quả có thể phụ thuộc lịch chạy; cần thứ tự nguồn hoặc version có thẩm quyền.

### 12.3. Backpressure và giới hạn nguồn

Đọc nguồn nhanh hơn khả năng ghi sink sẽ làm queue/buffer tăng. Dùng bounded queue, giới hạn số batch đang xử lý, giảm tốc reader hoặc spill có kiểm soát. **Không ghi nhận một chunk hoàn tất khi nó chỉ đang chờ trong RAM.**

Với batch đọc từ database, cần lưu ý ảnh hưởng lên hệ thống sản xuất: truy vấn quá lớn, index scan, locks, snapshot retention và tải I/O. Một batch “không realtime” vẫn phải có chính sách bảo vệ tài nguyên và khung giờ vận hành phù hợp.

## 13. Quan sát một lần chạy: metric, log và audit

Một hệ thống có thể theo dõi mỗi run/attempt bằng:

| Trường hoặc metric | Ý nghĩa |
| --- | --- |
| `jobName`, `jobVersion` | Logic xử lý nào được thực thi |
| `logicalRunId`, `attemptId` | Công việc logic và lần thử cụ thể |
| `businessDate` / `timeWindow` | Kỳ nghiệp vụ |
| `snapshotId`, `manifestHash` | Đầu vào đã chốt |
| `sourceCut` / `offsetRange` | Phạm vi nguồn đã xử lý |
| `recordsRead`, `bytesRead` | Khối lượng vật lý được đọc |
| `recordsValid`, `recordsRejected` | Chất lượng đầu vào |
| `recordsDuplicate`, `recordsEligible` | Khử trùng và số đơn vị quan sát hợp lệ |
| `partsPlanned`, `partsCommitted` | Tiến độ thực tế theo part |
| `sumAmount` / `count` / `groupCount` | Bất biến tổng hợp |
| `sinkCommitId` / `publicationVersion` | Dấu vết bản kết quả được công bố |
| `runStatus` / `failureStage` | Thành công/thất bại ở bước nào |
| `duration` / `peakMemory` / `retryCount` | Hiệu năng và độ ổn định |

**Không chỉ lưu log “run thành công”.** Nếu tổng số tiền trong output sai, cần xác định nó đến từ snapshot nào, bao nhiêu dòng bị loại, phần nào bị replay, có join nhân bản và phiên bản luật/dimension nào được dùng.

Có thể theo dõi các bất biến:

\[
N_{\mathrm{raw}} = N_{\mathrm{valid}} + N_{\mathrm{rejected}}
\]

nếu định nghĩa `valid` và `rejected` là hai phân loại **không giao nhau, bao phủ mọi dòng vật lý** sau bước kiểm tra chất lượng. Sau đó, từ tập valid có thể khử duplicate và lọc canceled để có số `eligible`; **không** được coi `N_raw = N_eligible + N_rejected` là đúng khi có bản sao hoặc dòng hợp lệ nhưng bị loại theo nghiệp vụ.

Với bảng ví dụ:

~~~text
inputPhysicalRows=5
validRows=5
rejectedRows=0
duplicateRows=0
confirmedEligibleRows=4
canceledRows=1
outputRegions=3
totalAmount=350.00
~~~

Nếu file nguồn có bản sao của DH02, số vật lý và số duplicate tăng; nhưng nếu pipeline khử trùng đúng, số đơn đủ điều kiện và kết quả doanh thu **không tăng**.

## 14. Kiểm thử định nghĩa job, run và input

### 14.1. Ma trận tình huống

| Tình huống | Kỳ vọng |
| --- | --- |
| Cùng job, snapshot, rule, nhưng attempt mới | Cùng kết quả nghiệp vụ |
| Cùng ngày nhưng snapshot mới có sửa đổi | Kết quả có thể đổi; phải ghi version input/output mới |
| Cùng snapshot nhưng rule version đổi | Được nhận diện là phép tính khác |
| Thêm file sau khi manifest đã chốt | Không tự đưa file mới vào retry cùng snapshot |
| File trong manifest bị thay nội dung | Phát hiện object version/checksum không khớp |
| Không thể truy lại snapshot cũ | Nêu giới hạn replay; không giả vờ kết quả tái lập được |
| Dòng có eventTime đúng cận end | Thuộc cửa sổ kế tiếp theo quy tắc `[start,end)` |
| Sự kiện đến muộn sau source cut | Theo chính sách backfill/đính chính, không sửa input cũ âm thầm |
| Retry khi sink đã ghi nhưng chưa xác nhận | Không tạo duplicate output |
| Attempt 1 và attempt 2 chạy chồng | Không có attempt cũ ghi đè công bố mới |
| Worker lỗi giữa hai part | Part đã commit được tái sử dụng an toàn, part chưa commit chạy lại |
| Thay batch size hoặc worker count | Kết quả theo khóa/grain tương đương |
| Đơn bị hủy | Không góp vào S hoặc N nếu luật loại đơn hủy |
| Đơn hợp lệ có amount=0 | Count tăng một, sum không đổi |
| Join dimension có nhiều phiên bản | Chọn đúng as-of/reference version; không nhân dòng |
| Khóa orderId trùng ở hai tenant | Không gộp nhầm; dùng khóa ghép nếu cần |
| Output đã công bố một phần | Reader không xem staging là bản chính thức |
| Nhóm rỗng | Trung bình không xác định khi count=0 |
| Checkpoint part không khớp manifest | Từ chối resume sai phạm vi |

### 14.2. Kiểm thử tính chất

Với job có các phép tổng hợp có tính kết hợp và dữ liệu không chồng lặp, nên kiểm tra:

- **Hoán vị:** đảo thứ tự danh sách nguồn không làm đổi kết quả `sum/count` nếu hợp đồng không phụ thuộc thứ tự; trường hợp chọn bản đầu/cuối phải có thứ tự nguồn có thẩm quyền.
- **Phân lô:** xử lý một lượt toàn tập hoặc chia nhiều chunk rồi gộp trạng thái đúng quy tắc cho cùng kết quả.
- **Retry:** thực thi lại cùng logical run không làm thay đổi trạng thái công bố hoặc ghi trùng.
- **Tập nguồn bất biến:** source manifest/checksum không đổi giữa các attempt của cùng run.
- **Input–output lineage:** mọi dòng kết quả truy được job version, snapshot, kỳ và quy tắc tham chiếu.
- **Bất biến số lượng:** các dòng hợp lệ, lỗi, khử trùng, bị lọc và được tính có thể đối soát ở từng ranh giới theo grain đã chốt.

### 14.3. Kiểm thử minh họa với Java

~~~java
// Đặt trong phương thức kiểm thử có job và snapshot ở ví dụ phần 8.
var first = BatchJobExample.execute(
        job, snapshot,
        new BatchJobExample.RunAttempt("run-2026-11-29", 1,
                snapshot.snapshotId()));
var second = BatchJobExample.execute(
        job, snapshot,
        new BatchJobExample.RunAttempt("run-2026-11-29", 2,
                snapshot.snapshotId()));

if (!first.equals(second)) {
    throw new AssertionError("Retry changed business result");
}
if (first.inputCount() != 5 || first.eligibleCount() != 4) {
    throw new AssertionError("Wrong data eligibility");
}
if (first.byRegion().get("DN").count() != 1L
        || first.byRegion().get("DN").sum()
                 .compareTo(java.math.BigDecimal.ZERO) != 0) {
    throw new AssertionError("Zero amount was treated as missing");
}
~~~

Đoạn test chỉ kiểm tra **hàm xử lý thuần trong RAM**. Nó không chứng minh transaction, permission, snapshot isolation, commit từ object storage hoặc exactly-once trong hệ phân tán. Với triển khai thật, cần test crash trước/sau sink commit, file nguồn bị thay, mất một part, retry chồng nhau, lỗi dữ liệu đầu vào và quy trình backfill.

## 15. Các lỗi thiết kế thường gặp

**1. Dùng ngày chạy làm định danh duy nhất của input.** Cùng ngày có nhiều source cut hoặc backfill; cần `snapshotId`/manifest/offset.

**2. Coi attempt ID là khóa kết quả nghiệp vụ.** Retry sinh output trùng; cần khóa publication ổn định theo logical result/version.

**3. Ghi mốc đọc ngay khi enqueue.** Buffer chưa commit mà checkpoint đã tiến; crash có thể mất dữ liệu.

**4. Đọc danh mục “mới nhất” trong retry.** Đầu ra đổi dù fact snapshot giữ nguyên; phải chốt reference version hoặc as-of rule.

**5. Cộng mọi revision của một đơn trong batch.** Doanh thu bị phình; phải xác định grain và quy tắc state hiện hành/sự kiện.

**6. Chỉ đếm số dòng đầu ra.** Tổng số dòng có thể đúng trong khi số tiền hoặc mapping region sai; cần đối soát cả khóa, S, N và lineage.

**7. Gộp output của attempt lỗi với attempt mới.** Có thể đếm đôi; staging/commit phải phân biệt bản nháp và bản công bố.

**8. Không phân biệt batch size với phạm vi logical input.** Đổi batch size không được tự đổi tập dữ liệu được nhận.

**9. Coi `COMPLETED` của scheduler là bằng chứng số liệu đã đúng.** Cần quality gates, invariants và phương pháp công bố có transaction hoặc snapshot hợp lệ.

**10. Không có chiến lược cho late data và backfill.** Báo cáo lịch sử bị sửa ngầm, không biết vì sao chênh lệch với kỳ đã công bố.

## 16. Bài thực hành: thiết kế một run cho báo cáo ngày

Một doanh nghiệp muốn tính **giá trị đơn hàng trung bình theo khu vực của ngày 29/11/2026**, múi giờ Việt Nam. Nguồn đơn hàng có revision, nguồn khách hàng có hạng thành viên thay đổi theo thời gian. Job chạy lúc 02:00 ngày 30/11, nhưng ngày 01/12 có thêm một sự kiện đính chính của đơn ngày 29/11.

**Câu hỏi 1.** Job definition bao gồm gì? — Quy tắc chọn trạng thái đơn có thẩm quyền, xác định ngày theo `Asia/Ho_Chi_Minh`, điều kiện loại đơn hủy, cách join hạng khách theo phiên bản/as-of, cách nhóm và tính `sum/count`, quy tắc xử lý lỗi và công bố.

**Câu hỏi 2.** Logical run lần đầu cần chốt gì? — `businessDate`, `sourceSnapshot/cut`, schema/rule version, reference version, output contract và tập các nguồn; không chỉ lưu “chạy lúc 02:00”.

**Câu hỏi 3.** Attempt 1 bị timeout lúc ghi sink, attempt 2 chạy lại: có nên đọc thêm sự kiện đính chính mới đến ngày 01/12 không? — **Không**, nếu đây là retry của **cùng logical run và cùng input snapshot**. Phải xử lý lại theo input đã chốt. Sự kiện mới thuộc đợt tính lại/backfill có input version mới.

**Câu hỏi 4.** Nếu attempt 1 ghi được hai trong bốn partition rồi lỗi, làm sao tránh một báo cáo chỉ có hai partition? — Ghi staging theo attempt/partition, đối soát đủ part, và chỉ công bố toàn bộ khi tất cả phần cần thiết đã commit. Có thể tái sử dụng part đã commit theo khóa ổn định nếu storage hỗ trợ.

**Câu hỏi 5.** Một đơn được sửa số tiền từ 100.00 sang 130.00, phải cộng cả hai giá trị khi dựng báo cáo trạng thái hiện hành không? — **Không**. Chọn revision có thẩm quyền tại source cut; snapshot mới có thể thay 100.00 bằng 130.00. Nếu dùng cập nhật tăng dần, cần rút đóng góp cũ trước khi áp mới.

**Câu hỏi 6.** Tại sao phải lưu cả `sum` và `count` của từng vùng, thay vì chỉ trung bình? — Để đối soát và gộp đúng các phần có số lượng khác nhau; không được lấy trung bình đơn giản của các trung bình partition.

**Câu hỏi 7.** Sau backfill có bản báo cáo mới, consumer có được cộng cả kết quả cũ và mới không? — **Không**. Đó là hai phiên bản của **cùng kỳ và mục tiêu nghiệp vụ**; consumer phải chọn phiên bản chính thức theo policy hoặc xem chênh lệch, không xem cả hai là hai kỳ doanh thu.

**Câu hỏi 8.** Job đã ghi đủ file nhưng chưa commit manifest công bố thì `status` nào phản ánh chính xác? — Chưa được coi là **COMMITTED/PUBLISHED** theo mô hình này. Phải hoàn tất validation và bước công bố theo hợp đồng trước khi ghi nhận thành công cho consumer.

## 17. Checklist trước khi đưa batch job vào vận hành

- **Job:** Có định nghĩa input/output contract, rule version, grain, bước lọc/join/tổng hợp và chính sách lỗi?
- **Run:** Có phân biệt logical run và attempt, chỉ rõ tham số nào tạo run mới?
- **Input:** Có snapshot/manifest/offset, source generation, ranh giới thời gian, checksum và dữ liệu tham chiếu được chốt?
- **Replay:** Có thể truy lại input cũ? Nếu không, đã công bố giới hạn tái lập?
- **Correctness:** Có đối soát physical/valid/duplicate/eligible, tổng và count theo grain?
- **Resources:** Có batch size, concurrency, bộ nhớ, backpressure và khả năng tiếp tục sau part lỗi?
- **Publication:** Có staging, quality gate, output key idempotent, commit/version và ngăn attempt cũ công bố sai?
- **Late data:** Có quy trình đính chính/backfill và quy tắc consumer chọn bản chính thức?
- **Observability:** Có `jobName`, `logicalRunId`, `attemptId`, `snapshotId`, `ruleVersion`, source cut, log lỗi và trạng thái commit?

**Kết luận:** Trong **xử lý theo lô**, *job definition* mô tả **cách xử lý**, *logical run/attempt* mô tả **một mục tiêu thực hiện và các lần thử**, còn *input dataset/snapshot* quy định **chính xác dữ liệu được xử lý**. Chỉ khi ba đối tượng này được gắn kết bằng định danh, phiên bản và ranh giới commit rõ ràng, pipeline Java Collections/Stream API hoặc hệ thống batch phân tán mới có thể chạy lại, đối soát, khôi phục và công bố kết quả mà không âm thầm bỏ sót hoặc tính trùng dữ liệu.
