# Quản lý thời hạn lưu giữ và chính sách xóa dữ liệu

Trong chương **Vòng đời và riêng tư** của module **DATA_ENGINEERING**, quản lý thời hạn lưu giữ (*data retention*) và chính sách xóa (*data deletion*) là năng lực thiết yếu khi xây dựng kho dữ liệu, lakehouse và pipeline batch/streaming. Dữ liệu có thể được sao chép từ nguồn vào raw/bronze, biến đổi bằng Spark hoặc dbt, phân phối sang BI, feature store và backup. Nếu chỉ xóa một bảng mà bỏ sót phiên bản lịch sử hoặc hệ thống tiêu thụ, yêu cầu xóa có thể chưa được thực hiện đầy đủ.

Bài này hướng dẫn cách thiết kế chính sách lưu giữ có căn cứ, tự động hóa thời điểm hết hạn, thực hiện yêu cầu xóa theo phạm vi, xử lý ngoại lệ (*legal hold*), ngăn dữ liệu xuất hiện trở lại khi replay và xác minh việc xóa qua các lớp lưu trữ. Các mốc thời gian trong ví dụ là **giả định học tập**, không đại diện cho thời hạn pháp lý áp dụng cho mọi tổ chức. Khi triển khai thực tế, thời hạn và ngoại lệ phải được phê duyệt theo mục đích sử dụng, hợp đồng, quy định và chính sách nội bộ có hiệu lực.

**Sau bài học, người học có thể:**

- Phân biệt lưu giữ, hết hạn, xóa logic, xóa vật lý, ẩn danh và lưu trữ lạnh.
- Thiết lập bảng chính sách theo loại dữ liệu, nguồn gốc, chủ sở hữu, thời điểm bắt đầu và thời hạn lưu giữ.
- Triển khai xóa theo tuổi dữ liệu và xóa theo chủ thể trong pipeline dbt/Spark, lakehouse và luồng streaming.
- Xác định những bản sao cần xử lý: raw, silver, mart, snapshot, backup, cache, log, dữ liệu xuất và ML.
- Chứng minh mức độ hoàn tất, xử lý ngoại lệ, cảnh báo và khôi phục an toàn sau sự cố.

## 1. Những khái niệm phải phân biệt

| Khái niệm | Ý nghĩa vận hành | Điều chưa được bảo đảm |
| --- | --- | --- |
| **Retention period** | Khoảng thời gian dữ liệu được phép/cần lưu, dựa trên một mốc tính cụ thể | Không tự động xóa dữ liệu khi hết hạn |
| **Expiration** | Thời điểm bản ghi hoặc dataset hết thời hạn lưu giữ thông thường | Không có nghĩa dữ liệu đã biến mất khỏi mọi hệ thống |
| **Logical deletion** | Dữ liệu bị đánh dấu xóa hoặc không còn thấy qua truy vấn ứng dụng | Bytes vẫn có thể ở file cũ, snapshot, backup và cache |
| **Physical deletion/purge** | Loại bỏ dữ liệu trên những lớp lưu trữ thuộc phạm vi yêu cầu | Có thể còn bản sao tạm thời/backup bị ràng buộc bởi chính sách riêng |
| **Soft delete/tombstone** | Bản ghi đánh dấu đối tượng đã bị xóa, giúp đồng bộ hoặc chặn khôi phục ngoài ý muốn | Không thay thế bước purge vật lý |
| **Archival** | Chuyển dữ liệu sang tầng lưu trữ ít dùng/có chi phí thấp hơn | Lưu trữ lạnh vẫn là **lưu giữ**, không phải xóa |
| **Anonymization** | Biến đổi dữ liệu để không còn khả năng nhận diện theo tiêu chí và bối cảnh đánh giá | Chỉ hash/pseudonymize ID thường chưa đủ để coi là ẩn danh |
| **Legal hold** | Đình chỉ một số hoạt động xóa vì nghĩa vụ lưu giữ cụ thể đã được phê duyệt | Không hợp thức hóa việc giữ mọi dữ liệu vô thời hạn |
| **Deletion request** | Yêu cầu xử lý/xóa dữ liệu theo phạm vi và căn cứ đã xác minh | Không mặc nhiên dẫn tới xóa ngay mọi dữ liệu nếu có ngoại lệ hợp lệ |

**Ba đồng hồ thời gian khác nhau** phải được ghi rõ:

1. **Event time:** thời điểm sự kiện nghiệp vụ xảy ra; phù hợp với một số chính sách theo thời gian phát sinh dữ liệu.
2. **Ingestion time:** thời điểm hệ thống nhận dữ liệu; hữu ích để quản lý vùng đệm, log và file tạm, nhưng dữ liệu đến muộn có thể có tuổi nghiệp vụ lớn hơn tuổi ingestion.
3. **Retention anchor:** mốc bắt đầu theo chính sách được duyệt, chẳng hạn khi hoàn thành giao dịch, kết thúc hợp đồng, đóng hồ sơ hoặc nhận được sự kiện xóa. Mốc này **không bắt buộc trùng** event time hay ingestion time.

Ví dụ: một giao dịch hoàn thành ngày 1/1 nhưng tới lakehouse ngày 10/1. Chính sách “giữ 90 ngày tính từ hoàn tất giao dịch” và “giữ 90 ngày từ khi tiếp nhận” cho kết quả khác nhau. Pipeline phải dùng đúng mốc của chính sách, lưu timezone nhất quán (thường chuẩn hóa UTC), và xác định cách xử lý trường ngày bị thiếu hoặc sai.

Không nhầm **thời gian phục vụ truy vấn time travel** của lakehouse với thời hạn lưu dữ liệu nghiệp vụ. Một bảng có retention 90 ngày vẫn có thể chứa dữ liệu cũ trong snapshot hoặc file không còn được truy vấn nếu chưa chạy bước dọn dẹp tương ứng.

## 2. Thiết kế chính sách lưu giữ có thể thực thi

### 2.1. Các trường cần có của một policy

Một tài liệu retention policy có thể có các trường sau:

| Trường | Câu hỏi kiểm soát |
| --- | --- |
| `policy_id`, `version`, trạng thái | Chính sách nào đang có hiệu lực? Ai duyệt và từ ngày nào? |
| `data_asset`, `classification` | Dataset/field nào, mức nhạy cảm ra sao? Có PII hay dữ liệu tài chính không? |
| `purpose` và căn cứ | Dữ liệu được giữ để phục vụ mục đích, nghĩa vụ hoặc hợp đồng gì? |
| `owner`, `steward`, `processor` | Ai quyết định thời hạn? Ai vận hành việc xóa? Ai nhận sự cố? |
| `retention_anchor` | Tính thời hạn từ sự kiện nào, timezone nào và có ngoại lệ dữ liệu trễ không? |
| `retention_duration` | Giữ bao lâu trước khi đủ điều kiện xử lý hết hạn? |
| `action` | Xóa bản ghi, xóa partition, ẩn danh có kiểm chứng hay chuyển trạng thái? |
| `scope` | Raw, bronze, silver, gold, backup, exports, logs, feature store, hệ thống đối tác nào? |
| `exception` | Legal hold, hồ sơ tranh chấp, dữ liệu buộc lưu và thẩm quyền phê duyệt |
| `deletion_sla`, `verification` | Khi nào xử lý, kiểm tra ra sao, bằng chứng nào được giữ lại? |
| `restore_replay_policy` | Làm sao tránh dữ liệu bị xóa được nạp lại khi restore, CDC hoặc backfill? |

Không có một thời hạn dùng chung cho mọi lớp lưu trữ. Hãy xây **retention matrix** theo lớp và loại dữ liệu. Bảng dưới là ví dụ tự đặt cho một hệ thống phân tích đơn hàng; cần sửa theo chính sách và căn cứ thực tế:

| Nhóm dữ liệu | Vị trí | Thời hạn minh họa | Mốc tính | Hành động khi hết hạn |
| --- | --- | --- | --- | --- |
| Payload sự kiện thô | `bronze.order_events` | 90 ngày | Event time đã xác minh | Loại bản ghi/file đủ điều kiện, sau đó dọn bản sao vật lý |
| Bảng đơn hàng đã chuẩn hóa | `silver.orders` | 365 ngày | Ngày đóng đơn | Xóa/ẩn danh theo chính sách và tình trạng hold |
| Log kỹ thuật có khả năng chứa định danh | Logging service | 30 ngày | Thời điểm ghi log | Hết hạn theo cơ chế retention của log service |
| File tạm trung gian | Staging bucket | 7 ngày | Thời điểm tạo file | Dọn file đã hoàn thành và không còn được tham chiếu |
| Bản sao phục hồi | Backup store | 30 ngày | Thời điểm tạo backup | Hết hạn theo lịch backup, có kiểm soát khả năng restore |
| Bảng tổng hợp đã ẩn danh thật sự | `gold.daily_revenue` | Theo policy riêng | Mốc nghiệp vụ | Đánh giá lại rủi ro tái nhận diện và yêu cầu giữ |

**Điểm cần phân biệt:** thời hạn “365 ngày” của `silver.orders` không khiến `bronze.order_events` bắt buộc phải giữ 365 ngày. Tuy nhiên, nếu silver còn cần tái dựng từ bronze sau 90 ngày, phải thiết kế cơ chế phục hồi khác hoặc chấp nhận giới hạn replay. Các thời hạn khác nhau phải nhất quán với khả năng phục hồi, quy định và mục đích sử dụng.

### 2.2. Quy tắc ưu tiên, ngoại lệ và phiên bản

Một mô hình quyết định đơn giản:

```text
Nếu bản ghi thuộc phạm vi legal hold đang có hiệu lực:
    Không thực hiện xóa bị hold cấm; giới hạn truy cập và ghi lý do.
Ngược lại, nếu có yêu cầu xóa hợp lệ phải được xử lý:
    Xác định tất cả bản sao liên quan và lịch xử lý theo nghĩa vụ.
Ngược lại, nếu retention_anchor + duration <= thời điểm đánh giá:
    Đưa vào kế hoạch xóa theo hạn.
Ngược lại:
    Tiếp tục giữ trong đúng mục đích và quyền cho phép.
```

Đây là logic **minh họa**, không thay thế đánh giá pháp lý. Một yêu cầu có thể chỉ áp dụng cho một phần trường hoặc mục đích, và legal hold chỉ áp dụng trong phạm vi có căn cứ. Không thiết kế cờ `legal_hold = true` vô thời hạn mà không có owner, lý do, thời gian rà soát và quy trình giải trừ.

Policy phải có **version**. Khi tổ chức đổi thời hạn từ 365 xuống 180 ngày, không tự động chạy xóa toàn bộ ngay mà không đánh giá dữ liệu hiện có, ngoại lệ, hệ thống tiêu thụ, khả năng rollback và lịch rollout. Cần lưu thời điểm hiệu lực và quyết định cách áp dụng cho dữ liệu lịch sử.

## 3. Quản lý toàn bộ vòng đời bằng catalog và lineage

Một đối tượng dữ liệu có thể xuất hiện ở nhiều tầng:

```mermaid
flowchart LR
    A["Ứng dụng / CDC"] --> B["Raw / Bronze"]
    B --> C["Silver: chuẩn hóa"]
    C --> D["Gold / BI"]
    C --> E["Feature store / ML"]
    B --> F["Backfill / replay"]
    F --> C
    B --> G["Snapshots / backups"]
    C --> G
    D --> H["Exports / cache"]
    P["Policy registry"] -.-> B
    P -.-> C
    P -.-> D
    P -.-> E
    P -.-> G
    P -.-> H
    R["Deletion ledger"] -.-> F
    R -.-> C
```

**Lineage** hỗ trợ tìm downstream chịu ảnh hưởng khi xóa. Nhưng lineage tự động có thể bỏ sót truy vấn ad hoc, tập CSV được xuất ra, file tạm, dashboard cache, snapshot ngoài hệ thống, dữ liệu đã gửi đối tác hoặc feature store. Bởi vậy, chỉ đánh dấu “đã xóa silver” là chưa đủ.

Duy trì một **asset inventory** liên kết:

- Dataset và cột chứa dữ liệu cá nhân/nhạy cảm, mức phân loại và chủ sở hữu.
- Hệ thống nguồn, downstream, người tiêu thụ và mục đích xử lý.
- Lớp lưu trữ, cơ chế snapshot/time travel, chính sách backup, mã hóa và object lifecycle.
- Khả năng xóa theo **hàng**, **partition**, **toàn bảng** hoặc **khóa mã hóa**; giới hạn của mỗi cách.
- Kho lưu trữ phát sinh ngoài data lake: BI extract, cache, search index, feature store, notebook, export và đối tác.
- Thời hạn, ngoại lệ và trạng thái hoàn tất xử lý trên từng đích.

Có thể xem policy registry là **control plane** (định nghĩa phải làm gì); job dbt, Spark, storage lifecycle và ticket xử lý yêu cầu là **data plane** (thực hiện); còn audit/verification là lớp chứng minh. Cần gắn mỗi lượt thực thi với `policy_id`, `policy_version` và `run_id` để truy vết.

## 4. Triển khai tự động xóa theo thời hạn

### 4.1. Chu trình vận hành có kiểm soát

1. Chụp **thời điểm đánh giá** (`as_of_utc`) và version policy để một lượt chạy có kết quả ổn định.
2. Đọc policy, xác minh nguồn thời gian, trạng thái hold và các dataset nằm trong phạm vi.
3. Chạy **dry run**: đếm bản ghi/partition dự kiến xóa, đo dung lượng và xác định consumer bị ảnh hưởng.
4. Kiểm tra ngưỡng an toàn, quyền và phê duyệt cho tác vụ nhạy cảm.
5. Thực hiện xóa logic/row-level/partition theo khả năng của storage engine, ghi kết quả từng bước.
6. Hoàn tất các bước làm sạch vật lý tương ứng với engine và chính sách snapshot/backup.
7. Kiểm tra lại cả dữ liệu được truy vấn lẫn bản sao có thể phục hồi; ghi bằng chứng và sự cố còn tồn.
8. Phát metric/alert, xử lý lại lỗi theo cơ chế idempotent và cập nhật trạng thái policy run.

Một job được chạy mỗi ngày không có nghĩa **mọi đối tượng hết hạn đều được xóa đúng ngày**. Cần quy định cửa sổ xử lý và đo `oldest_expired_age`, đặc biệt khi lịch chạy bị trễ hoặc dữ liệu chưa có anchor hợp lệ.

### 4.2. Ví dụ SQL loại bản ghi hết hạn

Giả sử `silver.orders` có `retention_expires_at` đã tính theo policy hiện hành và `customer_id`; bảng `governance.active_holds` chứa các đối tượng đang được bảo vệ. Sau dry run và kiểm tra duyệt, có thể sử dụng cú pháp SQL minh họa:

```sql
-- Ví dụ logic SQL; DELETE alias/subquery có thể khác theo engine.
-- :as_of_utc là tham số thời gian cố định cho cả lượt chạy.

SELECT COUNT(*) AS candidate_rows
FROM silver.orders AS o
WHERE o.retention_expires_at <= :as_of_utc
  AND NOT EXISTS (
    SELECT 1
    FROM governance.active_holds AS h
    WHERE h.customer_id = o.customer_id
      AND h.scope = 'orders'
      AND h.is_active = TRUE
  );

-- Sau khi xác nhận candidate_rows và điều kiện an toàn:
DELETE FROM silver.orders AS o
WHERE o.retention_expires_at <= :as_of_utc
  AND NOT EXISTS (
    SELECT 1
    FROM governance.active_holds AS h
    WHERE h.customer_id = o.customer_id
      AND h.scope = 'orders'
      AND h.is_active = TRUE
  );
```

Đoạn này **không thể** được chạy nguyên xi ở mọi warehouse/lakehouse. Trong production cần xác minh dialect, quyền, mức cô lập giao dịch, thời điểm cập nhật hold, concurrency giữa ghi mới và xóa, và rằng `retention_expires_at` được tính đúng theo policy. **Không** dùng `DROP PARTITION` cho cả phân vùng nếu trong đó vẫn có bản ghi phải giữ do legal hold hoặc vì chưa đến hạn.

Nếu data lake lưu file bất biến hoặc bảng kiểu copy-on-write, một lệnh `DELETE` có thể chỉ cập nhật metadata hoặc viết file mới. Để giải phóng bytes vật lý, cần dọn file/snapshot cũ theo cơ chế của định dạng bảng; không được suy diễn rằng xóa SQL đã đáp ứng việc xóa trên mọi bản sao.

### 4.3. Sử dụng Spark/dbt đúng vai trò

- **Spark batch:** có thể phân loại bản ghi hết hạn rồi ghi lại bảng có transaction/merge/delete theo định dạng được hỗ trợ. Khi thay thế dữ liệu, cần xuất bản nguyên tử và xử lý phân vùng đang được ghi; **không** tự lọc dòng rồi ghi đè đường dẫn đang phục vụ đọc nếu không có cơ chế an toàn.
- **Spark Structured Streaming:** cập nhật bản ghi đến từ nguồn; muốn thực thi xóa cần một nhánh xử lý tombstone/CDC delete hoặc job bảo trì định kỳ với khóa ổn định. Watermark phục vụ giới hạn trạng thái xử lý event-time **không phải** quy tắc xóa dữ liệu ở mọi sink.
- **dbt:** định nghĩa model/tests để phát hiện dữ liệu quá hạn và ngăn downstream sử dụng nó; materialization hoặc incremental model không mặc nhiên xóa những hàng cũ khi source biến mất. Xử lý purge ở storage cần cơ chế delete/merge/maintenance thích hợp, có audit.
- **Airflow/Dagster và DataOps:** điều phối tính candidate, duyệt, xóa, dọn snapshot, kiểm chứng, thông báo và retry. Dùng `run_id` + policy version, timeout, kiểm tra chéo và ngưỡng dừng khi số lượng xóa tăng bất thường.

Ví dụ kiểm thử chất lượng ở tầng phân tích sau purge:

```sql
-- Phải trả về 0 đối với các hàng không còn được phép truy vấn.
SELECT COUNT(*) AS expired_visible_rows
FROM silver.orders AS o
WHERE o.retention_expires_at <= :as_of_utc
  AND NOT EXISTS (
    SELECT 1
    FROM governance.active_holds AS h
    WHERE h.customer_id = o.customer_id
      AND h.scope = 'orders'
      AND h.is_active = TRUE
  );
```

Trong triển khai thực tế, khóa so khớp và phạm vi hold phải được xác minh; dữ liệu cần giữ vì ngoại lệ khác không được báo sai là vi phạm. Đối chiếu dữ liệu mới ghi và nguồn CDC để bảo đảm bản ghi đã xóa không xuất hiện trở lại sau khi câu lệnh kiểm thử chạy.

## 5. Xóa theo yêu cầu của chủ thể dữ liệu

Xóa theo hạn (`time-based expiration`) khác với yêu cầu xóa một chủ thể hoặc tài khoản. Một yêu cầu có thể đến khi dữ liệu còn trong thời hạn lưu giữ thông thường. Cần luồng xử lý riêng để kiểm tra danh tính, căn cứ và phạm vi áp dụng trước khi thao tác.

```mermaid
flowchart TD
    A["Yêu cầu xóa được tiếp nhận"] --> B["Xác minh danh tính / thẩm quyền"]
    B --> C["Đối chiếu policy, mục đích và ngoại lệ"]
    C --> D{"Phần nào được xóa?"}
    D --> E["Lập danh sách bản sao nhờ lineage + inventory"]
    D --> F["Phần có hold hợp lệ: hạn chế sử dụng, theo dõi"]
    E --> G["Ghi nhận deletion request / tombstone"]
    G --> H["Xóa tại source, lakehouse và downstream"]
    H --> I["Dọn snapshot, cache, export, backup theo policy"]
    I --> J["Đối soát từng đích và ghi bằng chứng"]
    F --> J
    J --> K["Thông báo kết quả, ngoại lệ, phần còn tồn"]
```

Quy trình cần:

1. **Kiểm tra danh tính và quyền yêu cầu** qua kênh được phê duyệt; không để bất kỳ ai gửi email tự xưng là chủ thể rồi tự động xóa.
2. **Xác định scope:** ID nào đại diện cho chủ thể trong các hệ thống, dữ liệu nào có liên hệ, purpose nào và các đối tượng liên quan như đơn hàng đồng sở hữu.
3. **Đánh giá quyền/ngoại lệ:** nghĩa vụ lưu giữ, yêu cầu giải quyết tranh chấp, giao dịch cần tiếp tục thực hiện. Ghi căn cứ, reviewer, khoảng thời gian rà soát và hạn chế truy cập cho dữ liệu còn được giữ.
4. **Đóng đường ghi mới:** cập nhật nguồn hoặc cơ chế suppression theo policy để sự kiện trễ, CDC, replay và restore không tái tạo dữ liệu đã bị xóa.
5. **Xóa từng bản sao theo phụ thuộc:** từ nguồn và các tầng lưu trữ tới marts, cache, exports, feature store, search index và đối tác trong phạm vi quản lý/hợp đồng.
6. **Theo dõi trạng thái:** `PENDING → IN_PROGRESS → VERIFIED` hoặc `PARTIAL/EXCEPTION/FAILED`, không chuyển `VERIFIED` khi còn đích chưa xác nhận.
7. **Trả kết quả:** báo đúng phạm vi và giới hạn đã xử lý. Thời hạn phản hồi phụ thuộc chế độ áp dụng; không tự lấy một SLA minh họa làm cam kết pháp lý.

**Vấn đề nhận diện:** cùng một khách hàng có thể có nhiều ID qua CRM, đơn hàng và thiết bị. Đừng chỉ xóa trên một `customer_id` nếu lineage cho thấy còn email, số điện thoại, mã thiết bị, bảng ánh xạ hoặc định danh trong văn bản tự do. Việc đối chiếu cần được kiểm soát và hạn chế truy cập để không tạo thêm kho PII không cần thiết.

## 6. Lakehouse, snapshot, backup và nguy cơ “dữ liệu sống lại”

### 6.1. Xóa logic khác với dọn bytes vật lý

Với Delta Lake, Apache Iceberg, Apache Hudi hoặc hệ lưu trữ bảng có phiên bản, cú pháp và hành vi phụ thuộc **engine, version, cấu hình và chế độ cập nhật**. Khi một câu lệnh xóa làm dữ liệu không còn xuất hiện ở snapshot hiện tại, các bản copy-on-write, delete file, log giao dịch, manifest hoặc snapshot cũ có thể vẫn tồn tại trong thời gian được cấu hình.

| Lớp | Cần xác minh khi xóa |
| --- | --- |
| **Snapshot/time travel** | Phiên bản cũ còn đọc được không? Cơ chế hết hạn snapshot và giới hạn giữ lịch sử là gì? |
| **Data files/delete vectors** | Lệnh xóa đã loại bỏ bytes khỏi file thực tế chưa, hay chỉ đánh dấu để reader bỏ qua? |
| **Table maintenance** | Đã chạy rewrite/compaction/cleanup tương thích để không còn file mồ côi hoặc file cũ đủ điều kiện không? |
| **Object storage** | Versioning, object lock, lifecycle, replication và thùng rác có giữ bản sao không? |
| **Backup/DR** | Backup còn mang dữ liệu, thời hạn backup bao lâu, restore cần áp lại yêu cầu xóa như thế nào? |
| **BI cache/export** | Extract, báo cáo gửi email, file tải xuống và cache còn chứa giá trị không? |
| **ML/feature store** | Online/offline feature, artifact, snapshot train và phiên bản mô hình có phụ thuộc không? |
| **Logs/checkpoints** | Event payload hoặc định danh có nằm trong log, state, dead-letter queue và checkpoint không? |

Các thao tác như `VACUUM` (ở một số triển khai Delta), expire snapshots/rewrite/remove orphan files (Iceberg) và cơ chế cleaner (Hudi) **không đồng nghĩa nhau**. Không dùng một lệnh dọn chung áp cho mọi định dạng. Phải xem tài liệu chính xác của công cụ đang dùng để biết cách làm mất khả năng truy xuất snapshot cũ, lúc nào bytes được dọn và những ràng buộc tối thiểu phục vụ reader/streaming.

**Nguyên tắc an toàn:** giảm thời hạn giữ file/snapshot quá mức mà không xem xét active readers, recovery, long-running queries và streaming có thể phá hỏng khả năng đọc hoặc khôi phục. Ngược lại, thời hạn snapshot quá dài có thể làm dữ liệu cần xóa tiếp tục tồn tại. Chọn cấu hình với cả owner bảo mật, nền tảng dữ liệu và recovery.

### 6.2. Backup, kho bất biến và phục hồi

Không nên hứa “xóa ngay khỏi mọi backup” nếu nền tảng backup không thể chỉnh sửa từng bản ghi hoặc bị giữ theo chính sách khôi phục/hold. Cần xác định:

- Liệu backup có hỗ trợ purge riêng, hết hạn theo lịch hoặc kỹ thuật hủy khóa mã hóa độc lập (*crypto-erasure*) hay không. Crypto-erasure chỉ phù hợp nếu **mọi bản sao liên quan thật sự phụ thuộc vào khóa được hủy**, cơ chế quản lý khóa đáng tin và không còn dữ liệu rõ ở nơi khác.
- Backup được cô lập, giới hạn quyền đọc và chỉ giữ đúng thời hạn đã phê duyệt.
- Khi restore, **áp lại deletion ledger/tombstone trước khi mở hệ thống cho truy vấn hoặc consumer**.
- Lưu bằng chứng thời điểm backup hết hạn và kiểm tra các bản sao khác như replica, snapshot và export.

Với kho WORM hoặc legal hold, hệ thống có thể không cho xóa vật lý ngay. Trạng thái phải phản ánh `EXCEPTION/DEFERRED` cùng căn cứ và ngày xem xét; không báo hoàn tất toàn phần nếu vẫn còn dữ liệu thuộc phạm vi.

### 6.3. Ngăn tái tạo dữ liệu đã xóa khi replay, CDC hoặc backfill

Một lỗi thường gặp: xóa `customer_id = 'CUS-042'` khỏi silver, hôm sau job backfill đọc raw cũ và chèn lại. Hoặc restored backup chưa chứa dấu xóa, rồi CDC phát lại sự kiện `INSERT`.

Hệ thống cần **deletion ledger** có khả năng idempotent:

| Trường mẫu | Vai trò |
| --- | --- |
| `request_id` | Định danh thao tác xóa đã được duyệt |
| `subject_key_ref` | Tham chiếu/khóa được bảo vệ để so khớp; giảm tối đa dữ liệu nhận diện |
| `scope` | Dataset/hệ thống/mục đích nằm trong phạm vi |
| `requested_at`, `effective_at` | Mốc dùng để giải quyết ordering và áp dụng |
| `policy_version` | Căn cứ và quy tắc tại thời điểm xử lý |
| `status`, `last_verified_at` | Tiến độ, ngoại lệ, lần kiểm chứng |
| `replay_guard_until` | Thời điểm có thể đánh giá kết thúc chặn replay nếu đủ điều kiện |

Deletion ledger cũng là dữ liệu nhạy cảm. Dùng quyền riêng, mã hóa, audit và thời hạn lưu **đủ để ngăn hồi sinh trong mọi cửa sổ replay/backup/restore còn tồn**. Không xóa tombstone theo TTL tùy ý nếu vẫn có thể backfill lại dữ liệu cũ. Hash định danh không có salt/không được bảo vệ vẫn có thể bị liên kết trở lại, nên không được coi mặc nhiên là ẩn danh.

Cơ chế suppression có thể được diễn đạt bằng *anti-join* với tập xóa khi dựng dữ liệu tin cậy:

```sql
-- Truy vấn minh họa: loại đối tượng phải được xóa khỏi
-- những lần nạp lại hoặc replay vào trusted.
SELECT s.*
FROM staging.orders AS s
WHERE NOT EXISTS (
  SELECT 1
  FROM governance.active_deletion_guards AS d
  WHERE d.subject_key = s.customer_id
    AND d.scope = 'orders'
    AND d.is_effective = TRUE
);
```

Đây là **bước ngăn nạp trở lại**, không thay thế purge đã có từ trước. Thiết kế thực tế cần xử lý các dấu xóa và sự kiện CDC theo thứ tự, quyền xử lý từng trường hợp, late event, snapshot cũ và việc khách hàng tạo tài khoản mới nếu chính sách cho phép. Nếu ingestion cho phép insert lại trước khi guard có hiệu lực thì phải phối hợp gate/transaction hoặc khóa theo khóa nghiệp vụ để tránh race condition.

## 7. Xác minh xóa và lưu bằng chứng DataOps

Chỉ số “job completed” đo thành công kỹ thuật của tác vụ, **không chứng minh** dữ liệu không còn ở mọi nơi. Hãy chia xác minh theo ba mức:

1. **Mức truy vấn hiện tại:** không còn bản ghi được phép phải xóa trong nguồn, bronze, silver, mart và consumer liên quan; không ảnh hưởng bản ghi nằm trong hold.
2. **Mức lịch sử/lưu trữ:** snapshot, file vật lý, object version, backup và cache đã được dọn hoặc ghi ngoại lệ cụ thể với mốc hết hạn.
3. **Mức vận hành tiếp diễn:** không có insert lại do replay/CDC/restore; monitor kiểm tra định kỳ và chạy restore drill trong môi trường được bảo vệ.

Một phiếu bằng chứng tối thiểu:

| Trường | Ví dụ/thông tin |
| --- | --- |
| `request_id` / `policy_run_id` | ID không chứa PII trực tiếp |
| Policy, version, thời điểm | `retention-orders-v3`, `as_of_utc` |
| Phạm vi và owner | Những asset/consumer cần xử lý và người xác nhận |
| Số lượng dự kiến/đã xử lý | Candidate rows, deleted rows, số partition và tổng byte được báo cáo có căn cứ |
| Kiểm tra trước/sau | Query có version, kết quả truy vấn, chênh lệch đã giải thích |
| Snapshot và backup | Trạng thái cleanup, hạn dự kiến hết backup, ngoại lệ |
| Replay guard | Tình trạng suppression và thời hạn duy trì |
| Lỗi/ngoại lệ | Loại, lý do, người xử lý, thời hạn kiểm tra lại |
| Quyết định đóng | `VERIFIED`, `PARTIAL`, `DEFERRED` hoặc `FAILED` theo phạm vi thực tế |

Không đưa raw PII, email, số tài khoản hoặc payload chứa bí mật vào log kiểm toán chỉ để chứng minh đã xóa. Có thể lưu ID nội bộ được bảo vệ, số đếm, checksum được tính theo cách an toàn, thời điểm, phiên bản policy, kết quả truy vấn và tham chiếu tới bằng chứng hạn chế quyền.

**Metric nên giám sát:**

- `expired_rows_backlog` và `oldest_expired_age_hours`: dữ liệu hết hạn chưa xử lý, tuổi bản ghi lâu nhất.
- `retention_jobs_failed_total`, `deletion_runs_succeeded_total`: sức khỏe tác vụ theo policy và asset.
- `deletion_request_age_hours`, `deletion_requests_overdue`: khả năng đáp ứng thời hạn yêu cầu đã cam kết.
- `partial_deletion_requests`, `hold_exceptions_active`: phần còn tồn và ngoại lệ.
- `resurrected_records_total`: bản ghi đã xóa xuất hiện trở lại sau replay/restore.
- `snapshot_cleanup_lag_hours` và `backup_expiry_lag_days`: độ trễ dọn bản sao lịch sử so với kế hoạch.

Định nghĩa rõ mẫu số, thời điểm đo và phạm vi của từng metric. Ví dụ số dòng xóa ở silver có thể khác raw do chuẩn hóa, dedup hoặc dữ liệu thuộc nhiều bảng; không kết luận sai chỉ vì tổng bằng nhau hay khác nhau. Đối soát theo khóa, lineage và kết quả nghiệp vụ phù hợp.

### 7.1. Điều kiện dừng và khôi phục

Trước khi chạy purge diện rộng, định nghĩa **ngưỡng bảo vệ**: candidate rows vượt nhiều lần baseline, bảng sai tên, hold chưa đồng bộ, dữ liệu bị định danh nhầm, snapshot cleaner định xóa file của active query, hoặc thiếu khả năng audit. Khi phát hiện, dừng job, giữ log không chứa PII và báo owner. Một lỗi purge có thể không đảo ngược được; cần review trước khi chạy với dữ liệu quan trọng.

Nếu phải khôi phục vì xóa nhầm, phục hồi chỉ hợp lệ khi không vi phạm yêu cầu xóa/retention đã có. Luồng restore phải đối chiếu policy, legal hold và deletion ledger hiện hành, rồi **áp lại mọi xóa bắt buộc trước khi công bố dữ liệu**. “Rollback về snapshot hôm qua” không tự động là phương án an toàn về quyền riêng tư.

## 8. Những sai lầm phổ biến

| Hiểu sai | Điều cần làm đúng |
| --- | --- |
| “Đã cấu hình TTL cho bucket thì mọi bản ghi đều được xóa đúng hạn” | Kiểm tra TTL tính theo object time hay event time, file chứa nhiều mốc, versioning, replication và snapshot |
| “Xóa SQL là xóa hoàn toàn” | Kiểm tra file cũ, snapshot/time travel, backup, cache và cơ chế purge theo engine |
| “Chỉ xóa PII khỏi bảng gold” | Lần theo source, raw, silver, BI extract, feature store, logs và exports |
| “Hash ID là ẩn danh” | Đánh giá khả năng liên kết/tái nhận diện với dữ liệu khác và bối cảnh sử dụng |
| “Mọi yêu cầu xóa đều được thực hiện ngay, bất kể ngoại lệ” | Xác minh danh tính, phạm vi, căn cứ, hold và chính sách áp dụng |
| “Có legal hold thì giữ toàn bộ hệ thống vô hạn” | Hold phải có scope, owner, lý do và lần rà soát; giới hạn mục đích và quyền |
| “Đã xóa thì backfill cũng sẽ tự bỏ qua” | Duy trì deletion guard, xử lý CDC tombstone và kiểm thử restore/replay |
| “Đã hết retention thì phải dọn snapshot ngay, không cần kiểm tra” | Cân bằng xóa đúng hạn với yêu cầu reader, streaming, recovery và quy tắc của engine |
| “Job báo SUCCESS nghĩa là compliance đã xong” | Đối soát từng bản sao, giữ trạng thái PARTIAL khi còn ngoại lệ chưa xử lý |

## 9. Bài tập thực hành: retention trong lakehouse đơn hàng

Một hệ thống phân tích đơn hàng có các thành phần sau. Đây là dữ kiện giả định cho bài tập:

| Thành phần | Chính sách/đặc điểm |
| --- | --- |
| `bronze.order_events` | Giữ sự kiện 90 ngày từ `occurred_at` |
| `silver.orders` | Giữ đơn hàng 365 ngày từ `closed_at`, trừ ngoại lệ được duyệt |
| `gold.customer_dashboard` | Mart theo từng khách hàng, lấy từ silver |
| Feature store | Có feature theo `customer_id` phục vụ ML |
| Snapshot time travel | Có thể đọc phiên bản lịch sử trong tối đa 7 ngày theo cấu hình ví dụ |
| Backup | Giữ bản sao phục hồi tối đa 30 ngày kể từ lúc tạo |
| Streaming CDC | Có thể replay sự kiện nguồn tối đa 60 ngày |
| Legal hold | Có một hold hợp lệ với phạm vi `orders` cho `CUS-056`; phải được rà soát khi kết thúc căn cứ |

Tại ngày đánh giá, khách hàng `CUS-042` gửi yêu cầu xóa đã được xác minh; nhiều đơn hàng của người này mới hoàn thành cách đây 80 ngày. Một số event còn trong bronze; silver, mart và feature store cũng chứa dữ liệu của khách hàng. Hệ thống phải xử lý yêu cầu theo chính sách và ngoại lệ có hiệu lực; không giả định yêu cầu xóa cho phép bỏ qua nghĩa vụ lưu trữ bắt buộc.

**Yêu cầu:**

1. Xác định vì sao TTL 90 ngày ở bronze và 365 ngày ở silver **chưa đủ** để đáp ứng yêu cầu theo chủ thể của `CUS-042`.
2. Liệt kê ít nhất sáu vị trí/cơ chế cần kiểm tra, bao gồm time travel, backup, mart/feature store và replay.
3. Vẽ thứ tự xử lý để `CUS-042` không xuất hiện trở lại khi CDC phát lại dữ liệu 60 ngày trước. Cần lưu dấu xóa trong bao lâu?
4. Giải thích cách xử lý `CUS-056` có legal hold, cách giới hạn phạm vi hold và trạng thái báo cáo.
5. Đề xuất bốn phép xác minh và hai metric vận hành. Có thể tuyên bố “đã xóa vật lý khỏi mọi nơi” ngay sau khi câu lệnh SQL `DELETE` thành công hay không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- TTL thông thường phụ thuộc mốc thời gian và không tự xử lý yêu cầu xóa đang áp dụng cho dữ liệu chưa hết hạn. `CUS-042` có đơn 80 ngày tuổi nên vẫn có thể nằm ở cả bronze và silver.
- Tối thiểu phải kiểm tra source/CDC, bronze, silver, gold, feature store, snapshot/time travel, backup/replica, cache/exports và các log chứa dữ liệu nhận diện. Lineage có thể bỏ sót nơi xuất dữ liệu thủ công.
- Xác minh yêu cầu và ngoại lệ; ghi deletion guard/tombstone có phạm vi; chặn/reconcile dữ liệu đến mới; xóa tại các bản đang phục vụ; dọn lịch sử và backup theo khả năng/chính sách; đối soát; kiểm thử replay/restore. Tombstone phải tồn tại **ít nhất trong khoảng mà dữ liệu có thể xuất hiện trở lại**, bao gồm cửa sổ replay 60 ngày và mọi đường restore/backup còn khả dụng, cộng điều kiện vận hành liên quan; không suy ra đủ chỉ từ một con số cố định.
- `CUS-056` thuộc hold `orders`: hoãn việc xóa dữ liệu **trong phạm vi hold**, hạn chế truy cập và ghi căn cứ/owner/ngày rà soát. Không vì vậy giữ vô thời hạn mọi dữ liệu khác của khách hàng. Báo `EXCEPTION/DEFERRED` cho phần còn hold, không tuyên bố đã xóa hoàn toàn.
- Kiểm thử dữ liệu `CUS-042` không còn trong các bảng được phép truy vấn, mart/feature đã cập nhật, snapshot/file và backup có trạng thái cleanup hoặc ngoại lệ minh bạch, replay/restore không làm sống lại. Theo dõi `deletion_requests_overdue`, `resurrected_records_total`, `snapshot_cleanup_lag_hours` hoặc `oldest_expired_age_hours`. `DELETE` thành công mới chứng minh thay đổi trên tầng truy vấn theo semantics của engine, chưa chứng minh bytes ở mọi bản sao đã bị loại.

</details>

## 10. Checklist triển khai chính sách lưu giữ và xóa dữ liệu

- [ ] Mỗi dataset/nhóm dữ liệu có owner, mục đích, phân loại, policy/version, retention anchor và thời hạn được phê duyệt.
- [ ] Phân biệt rõ expiration theo hạn, yêu cầu xóa theo chủ thể, ẩn danh, archival, hold và hành động thực thi.
- [ ] Asset inventory và lineage bao phủ source, raw, silver, mart, BI, ML, log, snapshot, backup, export và đối tác liên quan.
- [ ] Có quy tắc xử lý event time/ingestion time, timezone, dữ liệu đến muộn, giá trị thời gian thiếu và lịch sử.
- [ ] Job xóa có dry run, quyền tối thiểu, ngưỡng an toàn, idempotency, audit và xử lý ngoại lệ.
- [ ] Chính sách purge phù hợp với Delta/Iceberg/Hudi hoặc engine thực tế; không ngầm coi xóa logic là xóa bytes vật lý.
- [ ] Legal hold có scope, căn cứ, reviewer, hạn rà soát và được tính trước khi thực hiện xóa.
- [ ] Yêu cầu xóa có xác minh thẩm quyền, phạm vi, trạng thái từng đích và quy trình trả kết quả chính xác.
- [ ] Có deletion guard chống hồi sinh khi CDC, backfill, retry, restore và replay.
- [ ] Backup/replica/versioning có thời hạn và quy trình phục hồi áp lại xóa đã có.
- [ ] Có đối soát trước/sau ở truy vấn, file/snapshot và downstream; metric phát hiện overdue, partial và resurrection.
- [ ] Chỉ đóng `VERIFIED` khi có bằng chứng cho từng phạm vi; các bản sao chưa dọn được ghi ngoại lệ và mốc xử lý.

**Thông điệp chính:** quản lý vòng đời dữ liệu là việc phối hợp chính sách nghiệp vụ với khả năng thực thi của storage, pipeline và hệ thống tiêu thụ. Việc xóa chỉ đáng tin cậy khi đúng dữ liệu được chọn, các ngoại lệ hợp lệ được tôn trọng, bản sao cần xử lý được theo dõi, và dữ liệu không tự xuất hiện lại sau replay hoặc khôi phục.
