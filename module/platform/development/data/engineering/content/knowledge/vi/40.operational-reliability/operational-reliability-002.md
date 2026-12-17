# Quản lý transaction, công bố nguyên tử và dữ liệu chưa hoàn tất

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **transaction**, các thuộc tính ACID và sự khác biệt giữa **ghi dữ liệu thành công**, **commit thành công** và **công bố dữ liệu cho người tiêu thụ**.
2. Thiết kế quy trình **staging → kiểm tra → commit → publish** để tránh người dùng nhìn thấy kết quả mới chỉ được ghi một phần.
3. Phân biệt ranh giới giao dịch của **một bảng**, **nhiều bảng** và **nhiều hệ thống**, đặc biệt trong warehouse, lakehouse, Spark và streaming.
4. Đề xuất cơ chế **idempotency, retry, kiểm soát ghi đồng thời, rollback/forward recovery và dọn dữ liệu chưa hoàn tất**.
5. Sử dụng log, run lineage, snapshot/commit ID và kiểm thử lỗi có chủ đích để xác minh tính tin cậy khi vận hành.

Bài nằm trong chương **Độ tin cậy vận hành** của module **DATA_ENGINEERING**. Khi thiết kế kho dữ liệu và kiến trúc lakehouse, xây dựng luồng thu thập/biến đổi theo lô hoặc thời gian thực, điều phối bằng scheduler, xử lý bằng dbt/Spark và triển khai DataOps, rủi ro thường không nằm ở một phép `SUM` sai, mà ở **khoảnh khắc dữ liệu mới được ghi, kiểm tra và trở nên hiển thị**. Kỹ sư cần trả lời được câu hỏi: *Nếu tiến trình dừng ở bất kỳ thời điểm nào, consumer sẽ đọc bản dữ liệu nào, và có dữ liệu chưa hoàn tất nào bị để lại?*

## 1. Vấn đề: pipeline ghi được một phần rồi thất bại

Giả sử job `build_daily_revenue` chạy mỗi ngày, nhận đơn hàng và thanh toán của ngày nghiệp vụ `2026-12-15` rồi công bố bảng `mart.daily_revenue`. Bảng nguồn là `raw.orders` và `raw.payments`; bộ kiểm tra chất lượng xác nhận khóa đơn, trạng thái thanh toán và tổng tiền trước khi báo cáo được sử dụng.

Trong ví dụ giả định, dữ liệu hợp lệ gồm:

| `order_id` | Trạng thái thanh toán | `amount_vnd` | Có vào doanh thu? |
| --- | --- | ---: | --- |
| `O-101` | `SETTLED` | 250.000 | Có |
| `O-102` | `SETTLED` | 175.000 | Có |
| `O-103` | `PENDING` | 90.000 | Không |

Nếu mỗi đơn có đúng một dòng thanh toán đã quyết toán, giá trị kỳ vọng là **425.000 VND** và **2 đơn được tính**. Dữ liệu thực tế có thể phức tạp hơn (thanh toán nhiều lần, hoàn tiền, ngoại tệ, đơn chỉnh sửa), nhưng ví dụ cố định giả định trên để tập trung vào transaction và publish.

Một cách triển khai thiếu an toàn:

1. Xóa toàn bộ phân vùng ngày `2026-12-15` ở bảng báo cáo.
2. Ghi các dòng tổng hợp mới trực tiếp vào bảng mà dashboard đang đọc.
3. Nếu ghi dở, job thất bại.
4. Retry sau đó ghi lại phần còn thiếu.

Trong khoảng giữa bước 1 và bước 4, dashboard có thể thấy **phân vùng rỗng hoặc chỉ một phần doanh thu**, tùy cơ chế ghi và engine. Nếu retry không idempotent, những dòng đã ghi từ lần trước có thể bị cộng/nhân đôi. Một thông báo “task succeeded” ở một bước cũng không chứng minh cả kết quả cuối đã được commit.

Kết quả mong muốn đối với người đọc là:

> Trước khi công bố, consumer vẫn đọc **bản doanh thu đã công bố trước đó**. Sau khi công bố thành công, consumer đọc **bản mới đã được kiểm tra**. Consumer không nhìn thấy trạng thái trung gian chưa hoàn tất.

Đó là mục tiêu của **công bố nguyên tử (atomic publication)** ở ranh giới đã được xác định.

## 2. Transaction và ACID: bảo đảm ở phạm vi nào?

**Transaction** là một đơn vị thao tác có ranh giới commit/rollback được hệ thống quản lý. Bốn thuộc tính ACID thường được mô tả như sau:

| Thuộc tính | Ý nghĩa vận hành | Ví dụ |
| --- | --- | --- |
| **Atomicity** | Các thay đổi thuộc transaction được commit như một đơn vị; nếu không thành công, chúng không xuất hiện như một transaction đã commit | Không để lộ nửa số hàng của bản doanh thu mới |
| **Consistency** | Transaction chuyển dữ liệu giữa các trạng thái thỏa các ràng buộc đã được định nghĩa và thực thi | Khóa duy nhất, ràng buộc schema; **không tự động chứng minh nghiệp vụ đúng** |
| **Isolation** | Các transaction đồng thời được quan sát theo mức cô lập mà engine hỗ trợ | Reader không đọc dữ liệu chưa commit; writer cạnh tranh có quy tắc xử lý |
| **Durability** | Sau commit được xác nhận, trạng thái giao dịch được giữ bền theo cam kết của hệ thống | Một lần restart không tự làm biến mất commit đã xác nhận |

**Mấu chốt:** ACID là bảo đảm theo **phạm vi transaction và mức isolation cụ thể**, không phải lời hứa rằng toàn bộ pipeline chạy qua Spark, warehouse, object store, Kafka và API đối tác sẽ cùng commit một lúc.

Một số phạm vi khác nhau:

| Ranh giới | Thường có thể bảo đảm điều gì? | Không nên tự suy ra |
| --- | --- | --- |
| Một transaction trên một database hỗ trợ DML giao dịch | Commit/rollback các thao tác trong phạm vi transaction theo khả năng engine | Mọi DDL, mọi hệ thống ngoài database cũng rollback |
| Một commit bảng lakehouse có snapshot/transaction log | Consumer tuân thủ giao thức bảng thấy snapshot đã commit của **bảng đó** | Nhiều bảng riêng biệt cùng đổi một cách nguyên tử |
| Một lần ghi file vào object storage | File hoặc object riêng được ghi theo semantics của storage | Hàng chục file/partition trở thành một dataset mới nguyên tử |
| Một job Spark/dbt đã kết thúc | Runtime đã báo kết quả tác vụ theo quy tắc của nó | Data quality đạt, mọi output đã publish hoặc hệ khác đã nhận dữ liệu |
| Một lần ghi DB rồi gửi message | Có thể mỗi thao tác thành công riêng | Hai thao tác luôn cùng commit nếu không có thiết kế giao dịch/phối hợp phù hợp |

**Không đồng nhất transaction với kiểm thử chất lượng.** Một transaction có thể commit nguyên tử **một giá trị sai**, ví dụ doanh thu 515.000 VND do join nhân đôi. Data quality gate và đối soát nghiệp vụ phải được thiết kế bổ sung.

### 2.1. Ba trạng thái cần tách rời

1. **Written/staged:** dữ liệu đã được ghi vào vùng chờ; có thể chưa được kiểm tra và chưa phải bản chính thức.
2. **Committed:** một engine/storage đã xác nhận thay đổi ở ranh giới giao dịch cụ thể.
3. **Published/ready:** bản đã commit được **consumer** trỏ đến, qua các kiểm tra và điều kiện công bố đã định.

Một bảng shadow có thể đã commit vào schema thử nghiệm nhưng vẫn **chưa publish**. Ngược lại, nếu consumer đọc trực tiếp bảng sản xuất mà Spark vừa ghi, publish có thể xảy ra ngay cùng commit của bảng, *trước* bước data-quality chạy sau đó. Vì vậy phải chọn kiến trúc để gate chất lượng nằm **trước điểm hiển thị chính thức**.

## 3. Mẫu cơ bản: staging, kiểm tra, commit, công bố

Một quy trình đáng tin cậy nên có điểm phân định rõ ràng giữa dữ liệu đang xử lý và dữ liệu được phép đọc.

~~~mermaid
flowchart LR
    IN["Nguồn: orders + payments<br/>snapshot đã định"] --> ST["Staging riêng theo run"]
    ST --> VAL["Kiểm tra schema,<br/>độ đầy đủ, nghiệp vụ"]
    VAL -->|PASS| COM["Commit phiên bản dữ liệu"]
    VAL -->|FAIL| ISO["Cô lập bản lỗi<br/>không publish"]
    COM --> PUB["Chuyển con trỏ/bản chính thức<br/>sang phiên bản mới"]
    PUB --> READ["Consumer đọc bản<br/>đã công bố"]
    ST -. "artifact chưa dùng" .-> CLEAN["Dọn sau khi an toàn"]
~~~

Các bước cụ thể:

**Bước 1 — Xác định đầu vào và định danh lần chạy.** Tạo `run_id` duy nhất, ghi `business_date`, phiên bản code, các input snapshot/partition nếu có. Tách `run_id` khỏi `business_date`: cùng một ngày có thể cần backfill nhiều lần.

**Bước 2 — Ghi vào vùng staging riêng.** Ví dụ `staging.daily_revenue/run_id=run-20261216-a1`. Không viết trực tiếp vào bảng hoặc đường dẫn mà dashboard xem là đã công bố. Vùng này phải có quyền truy cập, mã hóa và retention phù hợp.

**Bước 3 — Kiểm tra chất lượng.** Kiểm tra schema, key, số dòng, độ đầy đủ, chỉ tiêu nghiệp vụ, hợp đồng dữ liệu và điều kiện không bị trùng. Nếu một test bắt buộc thất bại, đánh dấu staging chưa đạt, giữ bản báo cáo hiện tại cho consumer.

**Bước 4 — Tạo commit hợp lệ ở storage/warehouse.** Chỉ commit sau khi biết đúng phạm vi dữ liệu. Với table format có transaction log, đây là thời điểm snapshot mới của bảng được chấp nhận. Với database, có thể là `COMMIT` của một transaction.

**Bước 5 — Publish tới consumer.** Nếu staging được commit trong một bảng riêng, chuyển **con trỏ dữ liệu chính thức** (view, manifest hoặc alias có cơ chế cập nhật nguyên tử được xác nhận) sang bản mới. Bước này cần có quyết định khi gặp concurrent publication. Trong một số thiết kế, commit của bảng chính đã là điểm publish; cần bảo đảm test chạy trước commit đó.

**Bước 6 — Theo dõi và dọn dẹp.** Ghi run, commit/snapshot ID, thời điểm và kết quả publish. Chỉ dọn staging hoặc snapshot không còn được tham chiếu khi chắc chắn chúng không cần cho consumer, rollback, retry, audit hoặc chính sách giữ dữ liệu.

### 3.1. Bất biến quan trọng

Một thiết kế nên duy trì các bất biến sau:

- **Không có bản chưa kiểm tra được xem là bản chính thức.**
- Mỗi `business_date` đang phục vụ consumer trỏ tới một phiên bản đã publish rõ ràng.
- Mỗi lần publish có thể truy ngược `run_id`, code revision, input snapshot và output commit.
- Retry cùng ý định xử lý không làm nhân đôi dữ liệu hoặc tạo ra hai bản chính thức cùng thời điểm.
- Nếu publisher mất kết nối trong lúc commit, trước khi thử lại phải kiểm tra **commit thực sự xảy ra hay chưa**.
- Mỗi bản staging/temporary có owner, run, thời điểm tạo, trạng thái và quy tắc thu gom.

## 4. Warehouse: dùng transaction DML đúng phạm vi

Trong warehouse/relational database hỗ trợ DML giao dịch, có thể kiểm tra dữ liệu trong bảng staging, rồi cập nhật bảng đích bằng **một transaction**.

Ví dụ SQL **mang tính mô tả**: cú pháp tạo staging, quản lý khóa, isolation, DDL và DML khác nhau tùy hệ quản trị. Giả định bảng `staging.daily_revenue_candidates` đã chứa **một kết quả đã kiểm tra** cho `run_id` và `business_date`. Giả định bảng đích có khóa duy nhất theo ngày, dữ liệu của các ngày không bị thay đổi bởi transaction này.

~~~sql
-- Pseudocode SQL: chỉ áp dụng nguyên lý trên engine có DML transaction.
-- Các kiểm tra dữ liệu/staging đã PASS trước khi bắt đầu.
BEGIN TRANSACTION;

DELETE FROM mart.daily_revenue
WHERE business_date = DATE '2026-12-15';

INSERT INTO mart.daily_revenue (
    business_date,
    revenue_vnd,
    paid_orders
)
SELECT
    business_date,
    revenue_vnd,
    paid_orders
FROM staging.daily_revenue_candidates
WHERE run_id = 'run-20261216-a1'
  AND business_date = DATE '2026-12-15';

-- Nếu một lỗi bất kỳ xảy ra, ứng dụng phải ROLLBACK.
COMMIT;
~~~

Trong engine **thực sự bảo đảm** các thao tác trên cùng một transaction, reader không thấy một trạng thái “DELETE đã commit nhưng INSERT chưa commit” do cùng transaction tạo ra. Tuy nhiên:

- Mức isolation và cách reader/blocking diễn ra khác nhau; ví dụ không bảo đảm snapshot nhất quán xuyên nhiều truy vấn riêng lẻ nếu consumer không pin transaction/snapshot.
- Một số warehouse hoặc câu lệnh DDL có semantics transaction khác; không copy-paste mẫu mà chưa kiểm tra nền tảng.
- Nếu pipeline còn thao tác trên nhiều hệ thống, transaction của database **không** bao trùm những bước đó.
- Dữ liệu staging phải được kiểm tra đủ: nếu `SELECT` trả 0 dòng do lỗi filter, transaction vẫn có thể commit, khiến phân vùng bị xóa. Kiểm tra tiền điều kiện hoặc đưa assertion phù hợp vào transaction và bảo đảm lỗi thật sự kích hoạt rollback.
- Nếu hai publisher cùng cập nhật ngày `2026-12-15`, cần isolation/lock hoặc cơ chế kiểm soát phiên bản thích hợp. Atomicity của mỗi transaction không tự quyết định phiên bản nào nên thắng về mặt nghiệp vụ.

### 4.1. Khi dùng dbt

dbt giúp tổ chức SQL models, tests và dependency graph, nhưng **một lệnh `dbt build` không mặc nhiên là một transaction nguyên tử cho tất cả models và tests**. Một model có thể đã materialize thành công trong khi model khác hoặc một test thất bại.

Đối với dữ liệu quan trọng:

1. Chạy mô hình ứng viên trong **schema hoặc relation cách ly** theo `run_id`/phiên bản.
2. Chạy dbt tests và đối soát phù hợp trên chính bản ứng viên.
3. Khi đạt gate, publish bằng cơ chế atomic/swap được engine hỗ trợ và đã kiểm tra; nếu không có, dùng bước chuyển đổi tương thích và điều phối consumer.
4. Ghi lại artifact của invocation, test results, query/run ID và phiên bản công bố.
5. Tránh giả định `full-refresh`, `insert_overwrite` hay `merge` có cùng semantics trên mọi adapter/warehouse.

Một số materialization/dbt adapter có cơ chế thay thế relation theo cách riêng. **Kiểm tra hợp đồng chính xác của adapter và engine** trước khi tuyên bố thao tác là atomic hoặc có thể rollback.

## 5. Lakehouse và object storage: commit snapshot, không “đổi tên thư mục”

Trong kiến trúc lakehouse, file dữ liệu thường lưu trên object storage, còn định dạng bảng như Delta Lake, Apache Iceberg hoặc Apache Hudi cung cấp cơ chế metadata/transaction phù hợp từng định dạng. Điều quan trọng là **consumer phải đọc qua giao thức của bảng** và tôn trọng snapshot/commit được công bố.

### 5.1. Vì sao ghi file trực tiếp có thể lộ dữ liệu dở?

Một job Spark có thể tạo hàng trăm file Parquet. Nếu consumer đọc trực tiếp một prefix như `s3://bucket/mart/revenue/2026-12-15/` trong lúc các file được tải lên, consumer có thể gặp tập file chưa đầy đủ hoặc không nhất quán tùy cách ghi và list. **Thao tác rename/copy cả thư mục trên object storage không nên được coi là primitive giao dịch nguyên tử**.

Với table format có giao thức commit, data files có thể được ghi trước, nhưng snapshot mới chỉ hiển thị khi metadata/transaction log commit thành công. Hình dung:

~~~mermaid
sequenceDiagram
    participant Job as Spark writer
    participant Store as Object storage
    participant Meta as Catalog/transaction log
    participant Reader as Table reader

    Job->>Store: Ghi data files của snapshot ứng viên
    Job->>Job: Kiểm tra điều kiện dữ liệu
    Job->>Meta: Đề nghị commit metadata (base version + thay đổi)
    alt Commit thành công
        Meta-->>Job: Snapshot/commit ID mới
        Reader->>Meta: Lấy snapshot đã commit
        Reader->>Store: Đọc đúng files thuộc snapshot đó
    else Xung đột hoặc commit không thành công
        Meta-->>Job: Reject / kết quả chưa xác định
        Job->>Meta: Đối soát trạng thái trước retry
    end
~~~

Sơ đồ mô tả **nguyên lý**, không phải một giao thức cụ thể của mọi engine. Kiểm tra version, cách commit, xử lý xung đột và độ bền phụ thuộc format, catalog, runtime và cấu hình.

### 5.2. Snapshot isolation và đọc nhất quán

Khi reader pin snapshot `revenue-v10`, nó có thể đọc đúng tập file của snapshot đó dù writer đang tạo `revenue-v11`. Sau commit, reader bắt đầu một truy vấn mới có thể nhìn thấy `v11` theo semantics cache/metadata refresh của hệ thống. Việc hai truy vấn độc lập tự động dùng cùng snapshot **không được bảo đảm** nếu không pin rõ phiên bản hoặc dùng transaction/session phù hợp.

Ví dụ hai bảng:

- `mart.daily_revenue` đã commit `revenue-v11`.
- `mart.daily_orders` vẫn đang ở `orders-v10`.

Mỗi commit **có thể nguyên tử trong chính bảng đó**, nhưng dashboard join hai bảng có thể nhìn thấy **hai phiên bản không cùng kỳ**. Nếu sản phẩm dữ liệu cần phát hành đồng bộ nhiều bảng, cần thiết kế một **đơn vị công bố tổng thể** (ví dụ release manifest/con trỏ cùng phiên bản, catalog transaction khi hỗ trợ) để consumer chọn bộ snapshot tương thích.

### 5.3. Orphan files và bản staging không thành công

Nếu Spark ghi file nhưng job chết trước commit metadata, các file này có thể trở thành **orphan files**: tồn tại trong storage nhưng không thuộc snapshot đã commit. Chúng tiêu tốn chi phí và có thể chứa dữ liệu nhạy cảm, nhưng **không nên xóa tùy tiện tất cả file “chưa thấy trong snapshot mới nhất”**.

Một file có thể đang:

- Được writer khác ghi và chuẩn bị commit.
- Được snapshot cũ hoặc tag/branch sử dụng.
- Nằm trong vùng phục hồi/backfill còn hạn sử dụng.
- Được tham chiếu từ metadata chưa được hệ thống kiểm kê xử lý xong.

Cần dùng **cơ chế quản lý orphan/retention của table format**, kiểm tra references, tuổi file, transaction đang chạy và chính sách phục hồi. Với phiên bản bảng cũ, loại bỏ metadata/snapshot và xóa file vật lý còn phải xét time travel, backup, replica và chính sách riêng tư.

### 5.4. Bảng so sánh ranh giới

| Thao tác | Có thể nguyên tử ở đâu? | Phần cần kiểm tra thêm |
| --- | --- | --- |
| Ghi một bảng theo cơ chế transaction của table format | Snapshot/commit của một bảng | Reader có đọc qua table protocol không? |
| Ghi 10 file Parquet vào prefix chung | Không suy ra được toàn bộ dataset nguyên tử chỉ từ file writes | Cách manifest/công bố, file chưa hoàn tất |
| Commit hai bảng lakehouse liên tiếp | Thường riêng từng bảng, tùy hệ hỗ trợ | Đồng bộ phiên bản giữa các bảng |
| Thay alias/view trỏ sang bảng phiên bản mới | Có thể là một thao tác metadata nguyên tử **nếu engine bảo đảm** | Cache, quyền, consumer pin snapshot, kiểm tra đồng thời |
| Dọn snapshot/file cũ | Tuân theo tính năng GC/retention của nền tảng | Phục hồi, audit, backup, writer đang chạy |

## 6. Publish nhiều bảng hoặc nhiều hệ thống

### 6.1. “Một lần phát hành” có thể chứa nhiều transaction

Giả sử báo cáo quản trị đọc đồng thời:

- `mart.daily_revenue`: tổng doanh thu.
- `mart.daily_orders`: số đơn.
- `mart.daily_refunds`: hoàn tiền.

Ba bảng được tạo từ cùng ngày nghiệp vụ và cùng phiên bản logic. Nếu publish lần lượt, khi bảng đầu đã chuyển sang ngày mới mà hai bảng sau chưa chuyển, dashboard có thể nhìn thấy số liệu **lệch kỳ**, dù mỗi bảng tự có commit nguyên tử.

Một cách tiếp cận là **release manifest** xác định cả bộ phiên bản:

~~~json
{
  "release_id": "finance-20261215-r3",
  "business_date": "2026-12-15",
  "producer_run_id": "run-20261216-a1",
  "status": "READY",
  "datasets": [
    {"dataset_id": "mart.daily_revenue", "snapshot": "revenue-v11"},
    {"dataset_id": "mart.daily_orders", "snapshot": "orders-v11"},
    {"dataset_id": "mart.daily_refunds", "snapshot": "refunds-v11"}
  ],
  "quality_gate": "PASS"
}
~~~

Manifest trên **chỉ là dữ liệu minh họa**. Cần tách manifest ứng viên với **con trỏ release đang hoạt động**:

1. Mọi bảng ứng viên đã commit riêng và được xác minh.
2. Manifest được đánh dấu `READY` khi tất cả nguồn và test đạt.
3. Một thao tác **compare-and-swap/transactional update** được hệ thống bảo đảm cập nhật `active_release_id` từ bản cũ sang bản mới.
4. Consumer đọc `active_release_id` **một lần tại đầu phiên truy vấn/logic đọc**, rồi pin snapshot của các bảng theo manifest đã chọn.
5. Khi publish lỗi hoặc manifest chưa sẵn sàng, con trỏ vẫn giữ bản cũ.

**Giới hạn:** Nếu consumer bỏ qua manifest và đọc bảng vật lý ở version mới nhất, chiến lược này **không tạo được tính nguyên tử xuyên bảng**. Nếu một consumer đọc con trỏ nhiều lần trong cùng phiên, con trỏ có thể đổi giữa chừng. Nếu nền tảng không hỗ trợ pin snapshot/đọc bộ phiên bản tương thích, cần chọn cơ chế phát hành khác hoặc nêu rõ giới hạn.

### 6.2. Giao dịch xuyên database, message broker và API

Một pipeline có thể cần:

- Ghi bảng warehouse.
- Phát message “dữ liệu mới đã sẵn sàng”.
- Gọi API của đối tác.
- Đánh dấu run thành công trong scheduler.

Không được giả định các hành động này nằm trong **một distributed transaction**. Nếu publish bảng thành công nhưng gửi thông báo thất bại, dữ liệu đã thay đổi nhưng consumer chưa nhận sự kiện. Nếu thông báo gửi trước commit, consumer có thể đọc một phiên bản chưa sẵn sàng.

Một số cách thiết kế:

- **Outbox pattern:** với database hỗ trợ transaction, ghi thay đổi nghiệp vụ và sự kiện outbox trong **cùng transaction của database**; một dispatcher gửi sự kiện ra ngoài sau. Subscriber vẫn cần idempotency vì message có thể được gửi lại.
- **Publish sau commit với retry:** ghi kết quả commit và một bản ghi “chưa thông báo”; hệ thống reconciliation gửi/đối soát cho đến khi consumer xác nhận.
- **Saga/compensation:** với nhiều thao tác không thể rollback cùng lúc, xác định bước bù và trạng thái từng hệ thống. Bước bù **không đồng nghĩa rollback nguyên tử** và có thể không xóa được tác động mà người dùng đã quan sát.
- **Consumer pin release manifest:** giảm rủi ro đọc bộ bảng không đồng bộ nếu tất cả consumer tuân theo hợp đồng release.

Không có một lựa chọn phù hợp cho mọi hệ thống; cần xuất phát từ consistency requirement, khả năng giao dịch của nền tảng và hậu quả của trạng thái trung gian.

## 7. Quản lý dữ liệu chưa hoàn tất bằng state machine

Một job có thể ở các trạng thái khác nhau trước và sau commit. Để vận hành nhất quán, nên có **trạng thái ứng viên** và **trạng thái bản công bố** với ranh giới rõ.

### 7.1. State machine minh họa

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> WRITING
    WRITING --> VALIDATING: staged files đã ghi
    WRITING --> FAILED: lỗi ghi
    VALIDATING --> READY: toàn bộ gate đạt
    VALIDATING --> QUARANTINED: gate thất bại
    READY --> PUBLISHING
    PUBLISHING --> PUBLISHED: commit/pointer xác nhận
    PUBLISHING --> RECONCILING: kết quả commit chưa rõ
    RECONCILING --> PUBLISHED: tìm thấy commit hợp lệ
    RECONCILING --> FAILED: xác nhận chưa commit và kết thúc
    FAILED --> [*]
    QUARANTINED --> [*]
    PUBLISHED --> [*]
~~~

Đây là state machine **logic cho một candidate/release**, không phải tên trạng thái bắt buộc của engine. Trong sản phẩm thật, cần thêm chính sách retry, superseded, expired, rollback/forward-fix nếu phù hợp.

Điểm khó nhất là `PUBLISHING → RECONCILING`: client mất kết nối hoặc timeout **không chứng minh** commit thất bại. Commit có thể đã thành công ở storage nhưng kết quả phản hồi bị mất. Nếu retry bằng một write không idempotent, có thể ghi trùng.

### 7.2. Ledger theo run và release

Ví dụ record trạng thái ứng viên:

~~~json
{
  "run_id": "run-20261216-a1",
  "candidate_id": "daily_revenue-20261215-c1",
  "business_date": "2026-12-15",
  "owner": "team-data-platform",
  "created_at_utc": "2026-12-16T01:00:00Z",
  "staging_location_ref": "private-staging-ref-c1",
  "state": "READY",
  "input_snapshots": [
    {"dataset": "raw.orders", "version": "orders-v201"},
    {"dataset": "raw.payments", "version": "payments-v88"}
  ],
  "checks": {
    "schema": "PASS",
    "settled_payment_uniqueness": "PASS",
    "revenue_reconciliation": "PASS"
  },
  "publish": {
    "idempotency_key": "daily_revenue:2026-12-15:release-c1",
    "expected_previous_release": "daily_revenue-r10",
    "new_release": "daily_revenue-r11",
    "state": "NOT_STARTED"
  }
}
~~~

Trong record này, `READY` **không có nghĩa consumer đã thấy dữ liệu**. Khi publish thành công, cần ghi `output_commit_id`, thời điểm xác nhận và `active_release_id` đã đối chiếu. Không lưu thẳng dữ liệu cá nhân, mật khẩu hoặc token vào ledger/metrics; đây là metadata vận hành có quyền truy cập.

Ledger cũng cần được duy trì đáng tin cậy. Nếu trạng thái ledger và table commit ở hai hệ thống không có giao dịch chung, **ledger có thể ghi chậm hơn sự thật**. Đừng dùng riêng `state=FAILED` trong ledger để kết luận không có commit; ưu tiên đối chiếu với nguồn sự thật của transaction và con trỏ công bố.

### 7.3. TTL và dọn staging

Một cơ chế thu gom an toàn nên:

1. Xác định candidate đã hết hạn, không còn liên kết với run đang hoạt động.
2. Kiểm tra lease/heartbeat, trạng thái writer, cửa sổ retry/backfill và các metadata reference.
3. Bảo đảm candidate không nằm trong snapshot hoặc release đang được consumer dùng.
4. Tôn trọng retention, recovery, audit, legal hold hoặc chính sách dữ liệu liên quan.
5. Dọn staging theo cơ chế storage/table format phù hợp và ghi kết quả dọn vào audit log.
6. Phát cảnh báo cho những candidate không thể dọn thay vì xóa cưỡng bức.

Một **TTL 24 giờ** có thể hợp lý cho file test ngắn hạn nhưng phá hủy một backfill cuối tuần hoặc việc tái lập kết quả đang được kiểm toán. TTL phải xuất phát từ nhu cầu hệ thống và policy, không sao chép một con số bất kỳ.

## 8. Idempotency, retry và ghi đồng thời

### 8.1. Retry phải an toàn khi không biết lần trước đã commit hay chưa

**Idempotent** nghĩa là lặp lại cùng một ý định xử lý không làm thay đổi kết quả cuối ngoài điều đã dự kiến. Trong pipeline dữ liệu, có thể thiết kế theo:

- **Khóa nghiệp vụ:** `(business_date, metric_id)` hoặc `order_id` phù hợp với dữ liệu; đừng dựa vào thứ tự dòng.
- **Khóa idempotency:** gắn `run intent`/`candidate_id` vào yêu cầu publish để nhận diện retry của cùng một ý định.
- **Upsert/MERGE có điều kiện:** cập nhật trạng thái theo khóa và phiên bản, kiểm tra điều kiện chống ghi trùng.
- **Đối soát commit trước retry:** nếu `release-c1` đã thành active release, ghi nhận đã thành công và không publish lại.
- **Bảo toàn input và code:** retry để phục hồi cùng bản dữ liệu nên dùng cùng snapshot/logic nếu yêu cầu kết quả tái lập.

Ví dụ một pseudo-algorithm không gắn vào API cụ thể:

~~~text
function publish(candidate):
    assert candidate.quality_gate == PASS

    current = get_active_release(candidate.business_date)

    if current.id == candidate.target_release_id:
        return ALREADY_PUBLISHED

    if current.id != candidate.expected_previous_release:
        return CONFLICT_REQUIRES_RECONCILIATION

    result = compare_and_swap_active_release(
        business_date = candidate.business_date,
        expected = candidate.expected_previous_release,
        next = candidate.target_release_id
    )

    if result == CONFIRMED:
        return PUBLISHED

    # Timeout hoặc mất kết nối: chưa biết commit đã xảy ra chưa.
    observed = get_active_release(candidate.business_date)

    if observed.id == candidate.target_release_id:
        return PUBLISHED
    if observed.id != candidate.expected_previous_release:
        return CONFLICT_REQUIRES_RECONCILIATION

    return RETRYABLE_AFTER_RECHECK
~~~

**Giả định bắt buộc:** `compare_and_swap_active_release` là thao tác nguyên tử do metadata store thực sự hỗ trợ, các ID được quản trị đúng và việc đọc lại trạng thái có mức nhất quán đủ mạnh. Đây là pseudocode mô tả ý tưởng, không phải hàm có sẵn trong dbt/Spark.

### 8.2. Hai publisher cùng chạy một ngày

Giả sử:

- Run `A` đã kiểm tra candidate từ `orders-v201`, dự định publish `r11`.
- Run `B` được khởi động để sửa dữ liệu nguồn, đã kiểm tra candidate từ `orders-v202`, dự định publish `r12`.
- Cả hai đều thấy release đang hoạt động `r10`.

Nếu cả hai có quyền ghi `active_release` không điều kiện, run A có thể **ghi đè kết quả mới hơn của B** do thứ tự đến muộn. Cơ chế cần có:

1. **Phát hiện xung đột** bằng expected version/compare-and-swap/transaction lock phù hợp.
2. **Quy tắc chọn phiên bản thắng** theo policy: thứ tự phê duyệt, lineage/source revision, ưu tiên backfill hoặc một scheduler duy nhất. Không mặc định “job đến sau” nghĩa là kết quả đúng hơn.
3. **Chính sách xử lý loser**: đánh dấu `SUPERSEDED` hoặc `CONFLICT`, giữ hoặc dọn candidate theo retention; không tự retry ghi đè.
4. **Thông báo consumer** khi release chính thức thay đổi, có version và kết quả đối soát.

Ngay cả khi một định dạng lakehouse hỗ trợ optimistic concurrency, khả năng phát hiện xung đột khác nhau theo kiểu thao tác và isolation level. Hai transaction không xung đột vật lý vẫn có thể tạo **xung đột nghiệp vụ** (ví dụ cùng ngày nhưng khác tham số tính); cần kiểm soát ở tầng publish.

### 8.3. Backfill và rerun

Một backfill có thể xử lý nhiều ngày. Không cần coi toàn bộ 365 phân vùng là một transaction nếu nền tảng không hỗ trợ, nhưng phải quyết định **đơn vị công bố**:

- Publish từng ngày hoàn chỉnh với trạng thái rõ ràng, consumer được thông báo rằng một phần kỳ đã được cập nhật; hoặc
- Tạo release mới chứa **tập phiên bản 365 ngày** và chỉ đổi con trỏ sau khi toàn bộ kỳ đã được kiểm tra.

Cách chọn phụ thuộc hợp đồng dữ liệu, SLO và nhu cầu nhất quán của consumer. Không nên nói “backfill thành công” khi mới commit một số ngày còn ngày khác thất bại mà báo cáo cuối kỳ yêu cầu đồng bộ toàn bộ.

## 9. Streaming: checkpoint, offset, sink và exactly-once

Với streaming, transaction không chỉ liên quan file output mà còn **vị trí đã đọc** và **trạng thái xử lý**.

Một micro-batch có thể trải qua:

1. Nhận khoảng offset `[start, end)` từ nguồn.
2. Tính toán và cập nhật state.
3. Ghi output tới sink.
4. Xác nhận commit/checkpoint để có thể tiếp tục từ offset kế tiếp.

Nếu job chết sau bước 3 nhưng trước khi checkpoint xác nhận, cùng dữ liệu có thể được xử lý lại sau restart. Nếu sink chấp nhận write lặp không idempotent, kết quả có thể trùng.

### 9.1. “Exactly-once” phải nói rõ phạm vi

Một nền tảng streaming có thể cung cấp khả năng xử lý/chuyển trạng thái với semantics rất mạnh trong phạm vi engine hoặc sink hỗ trợ. Nhưng **không tự suy ra exactly-once end-to-end** khi luồng có:

- API ngoài với side effect không hỗ trợ idempotency.
- Warehouse write không dùng khóa/transaction thích hợp.
- Message broker và database không nằm cùng một giao dịch.
- Source được replay và sink chỉ append các kết quả trùng.

Cần xác định cụ thể source, engine, checkpoint, state store và sink hỗ trợ điều gì.

### 9.2. Ví dụ dùng micro-batch ID

Giả sử Spark Structured Streaming xử lý mỗi micro-batch và ghi bằng `foreachBatch`. Mỗi batch có `batch_id`, nhưng việc có ID **không tự tạo đúng một lần ghi**. Chiến lược khái niệm:

~~~python
# Minh họa ý tưởng; các hàm ghi/check commit là adapter do hệ thống triển khai.
def publish_batch(batch_df, batch_id: int) -> None:
    batch_key = f"orders_stream:{batch_id}"

    if committed_batch_exists(batch_key):
        return

    candidate = write_to_private_staging(
        batch_df, idempotency_key=batch_key
    )
    validate_candidate(candidate)

    # Sink cần hỗ trợ commit idempotent/transaction phù hợp
    # và kiểm tra trạng thái nếu phản hồi commit bị mất.
    publish_idempotently(candidate, batch_key)
~~~

**Giới hạn:** `batch_id` chỉ có ý nghĩa trong ngữ cảnh checkpoint/query phù hợp. Nếu checkpoint bị xóa, query được tạo lại hoặc topology thay đổi, ID có thể được tái sử dụng theo ngữ cảnh mới. Vì vậy khóa idempotency thực tế thường cần namespace của stream/checkpoint/release generation và có hợp đồng rõ về vòng đời. Cũng cần kiểm tra hàm publish có an toàn khi được gọi đồng thời hay không.

### 9.3. Không dọn checkpoint như file tạm thông thường

Checkpoint có thể chứa offset, tiến độ commit, trạng thái và dữ liệu phục vụ phục hồi. Dọn checkpoint “vì run đã ghi xong file” có thể làm nguồn bị đọc lại hoặc mất khả năng xử lý chính xác. Tách:

- **Staging không còn được tham chiếu:** ứng viên dọn sau khi kiểm tra.
- **Checkpoint/state còn hiệu lực:** quản lý theo cơ chế streaming engine và retention được thiết kế.
- **DLQ/quarantine:** dữ liệu lỗi cần hạn truy cập, mã hóa, TTL và quy trình reprocess.
- **Output đã publish:** quản lý bằng snapshot/commit và chính sách vòng đời riêng.

## 10. Kịch bản lỗi: phát hiện, xử lý và bảo đảm quan sát

Thiết kế transaction tốt cần được kiểm thử ở **điểm thất bại**, không chỉ theo luồng thành công.

| Điểm lỗi | Có thể còn lại gì? | Consumer nên thấy gì? | Phản ứng vận hành |
| --- | --- | --- | --- |
| Trước khi bắt đầu ghi staging | Chỉ metadata run | Bản đã publish trước | Mark failed; không publish |
| Đang ghi staging | File/row ứng viên chưa đủ | Bản cũ | Cô lập candidate; cleanup sau khi an toàn |
| Sau khi ghi staging, trước quality check | Ứng viên có vẻ đầy đủ nhưng chưa kiểm chứng | Bản cũ | Chạy lại gate hoặc hủy |
| Quality check thất bại | Candidate bị loại | Bản cũ | Quarantine; report nguyên nhân |
| Sau quality PASS, trước commit | Candidate `READY` | Bản cũ | Có thể retry publish với idempotency |
| Commit thành công nhưng client timeout | Snapshot hoặc active pointer có thể đã đổi | Bản cũ **hoặc** bản mới hoàn chỉnh, không bản dở | Đối soát commit rồi mới retry |
| Commit xong nhưng log/ledger lỗi | Bản mới đã publish, metadata cập nhật chậm | Bản mới nếu commit thật | Reconcile từ commit record; cập nhật ledger |
| Một trong nhiều bảng chưa commit | Một số bảng phiên bản mới | Bộ cũ nếu consumer pin release manifest | Giữ con trỏ cũ, sửa bảng chưa đạt |
| Consumer cache vẫn giữ bản cũ | Dữ liệu đã commit nhưng client chưa refresh | Bản cũ tạm thời theo semantics cache | Theo dõi propagation; không tuyên bố mọi consumer đã thấy mới |
| Retry/backfill đồng thời | Hai candidate hợp lệ cạnh tranh | Bản đã chọn theo release policy | CAS/lock, đánh dấu conflict/superseded |

### 10.1. Reconciliation sau trạng thái “không chắc commit”

Một run `PUBLISHING` bị timeout phải đi theo chuỗi:

1. Đọc **nguồn sự thật** của transaction: commit log/table snapshot/catalog pointer.
2. So sánh `candidate_id`, `release_id`, `expected_previous_release` và metadata bất biến khác.
3. Nếu commit đã diễn ra, ghi trạng thái `PUBLISHED`/`ALREADY_PUBLISHED` và **không ghi lại**.
4. Nếu chắc chắn chưa diễn ra và expected base vẫn đúng, có thể retry theo hợp đồng.
5. Nếu xuất hiện release khác, dừng và đưa vào `CONFLICT_REQUIRES_RECONCILIATION`, tránh tự ghi đè.
6. Nếu metadata store chưa đủ nhất quán để quyết định, ghi `UNKNOWN` và chuyển cho quy trình phục hồi; không báo `FAILED` hoặc `SUCCEEDED` theo cảm tính.

### 10.2. Runbook khi bản chưa hoàn tất bị consumer nhìn thấy

Nếu dashboard đã đọc bản dữ liệu chỉ ghi một phần:

- Xác định dataset/partition, các snapshot/commit đã publish, phiên chạy, code và consumer bị ảnh hưởng.
- **Ngừng mở rộng hoặc publish tiếp**, chuyển consumer về bản đã xác minh khi nền tảng cho phép và việc phục hồi không vi phạm chính sách khác.
- Thông báo đầu mối dữ liệu/consumer, ghi mốc bắt đầu và kết thúc ảnh hưởng; đánh giá chất lượng dữ liệu và các quyết định đã dựa trên bản sai.
- Cô lập ứng viên lỗi, không xóa bằng chứng trước khi triage.
- Sửa nguyên nhân: thiếu transaction, check sau publish, retry append trùng, cache hoặc đồng bộ nhiều bảng.
- Chạy lại có kiểm soát, xác minh snapshot/phân vùng và đưa test canary vào quy trình.
- Hoàn tất postmortem với thay đổi kiểm soát và owner.

Rollback code **không tự rollback dữ liệu** đã materialize hay message/API đã gửi. Việc khôi phục dữ liệu cần một thao tác có quan sát, đối soát và phê duyệt thích hợp.

## 11. Observability và SLO cho công bố dữ liệu

Đừng chỉ theo dõi trạng thái scheduler. Nên phân biệt số liệu của **run**, **candidate**, **commit** và **release**.

| Metric/event | Ý nghĩa | Câu hỏi vận hành |
| --- | --- | --- |
| `staging_candidates_total{state}` | Số candidate theo trạng thái | Có bao nhiêu bản `READY` lâu chưa publish? |
| `publish_attempts_total{result}` | Kết quả các lần cố gắng publish | Có nhiều xung đột/timeout/unknown không? |
| `active_release_age_seconds` | Tuổi của bản đang phục vụ | Báo cáo có trễ SLO không? |
| `candidate_validation_duration_seconds` | Độ trễ kiểm tra trước publish | Gate chất lượng có là nút thắt? |
| `orphan_candidate_bytes` | Dung lượng ứng viên bị bỏ/không tham chiếu đã xác minh | Có rác storage và rủi ro dữ liệu tạm không? |
| `incomplete_cleanup_failures_total` | Số lần cleanup thất bại | Dữ liệu tạm có đang tích tụ? |
| `release_reconciliation_pending` | Số publish timeout chưa xác định trạng thái | Có nguy cơ retry không an toàn? |
| `data_quality_gate_result` | PASS/FAIL theo run/dataset/snapshot | Bản nào đã đạt điều kiện công bố? |
| `consumer_read_version` | Snapshot/release được consumer quan sát khi có telemetry | Consumer đã chuyển sang bản mới chưa? |

Với metrics, tránh đưa `run_id`/`customer_id` vào label có cardinality cao. Giữ các ID chi tiết trong **log, traces, lineage và metadata store**; metric tổng hợp chỉ nên dùng nhãn ổn định như `pipeline_id`, `environment`, `state`, `error_category`.

Một sự kiện publish có cấu trúc (giả định):

~~~json
{
  "event_type": "PUBLISH_COMPLETED",
  "event_time_utc": "2026-12-16T01:08:44Z",
  "pipeline_id": "build_daily_revenue",
  "run_id": "run-20261216-a1",
  "business_date": "2026-12-15",
  "candidate_id": "daily_revenue-20261215-c1",
  "dataset_id": "mart.daily_revenue",
  "output_commit_id": "revenue-v11",
  "active_release_id": "daily_revenue-r11",
  "quality_gate": "PASS",
  "publish_status": "CONFIRMED"
}
~~~

Sự kiện này phải được phát **sau khi xác nhận** điểm commit/publish tương ứng. Nếu event bị thất lạc, hệ thống reconciliation vẫn phải có khả năng đọc release từ nguồn sự thật. Nếu event xuất hiện mà commit log không có bản tương ứng, cần điều tra instrumentation, không coi log là bằng chứng đủ.

### 11.1. Ví dụ SLO

Một hợp đồng dữ liệu có thể quy định: “`mart.daily_revenue` cho ngày D phải được công bố trước 07:00 ngày D+1 theo múi giờ Asia/Ho_Chi_Minh; kết quả phải vượt qua các kiểm tra bắt buộc.”

Để đo SLO:

1. Xác định **mốc publish thực tế đã xác minh**, không lấy thời điểm job bắt đầu hoặc upload file đầu tiên.
2. Đối chiếu `business_date` và timezone; nhiều ngày backfill phải có cách tính riêng.
3. Chỉ tính bản có gate chất lượng PASS và thực sự sẵn sàng cho consumer.
4. Báo riêng nguyên nhân trễ: nguồn, staging, validation, commit, publish, cache propagation.
5. Nếu không có bằng chứng commit hoặc trạng thái `UNKNOWN`, không tự đánh dấu SLO đạt.

## 12. Bài thực hành tự kiểm tra

### Tình huống

Pipeline `build_daily_revenue` sử dụng Spark để tạo phân vùng doanh thu ngày `2026-12-15` trong lakehouse. Bảng gốc trước khi chạy có bản công bố `daily_revenue-r10` với doanh thu **400.000 VND** (bản cũ đang được sử dụng). Sau khi nguồn cập nhật, kết quả đúng theo ba đơn ở mục 1 là **425.000 VND** và **2 đơn**.

Các sự kiện diễn ra:

- 01:00 — Run `A` đọc `orders-v201` và `payments-v88`, tạo candidate `c1` trong staging.
- 01:04 — Quality check của `c1` PASS.
- 01:05 — Run `A` gửi yêu cầu publish `r11`, client timeout trước khi nhận kết quả.
- 01:06 — Run `B` chạy lại cùng ngày nhưng sử dụng `orders-v202` do có bản ghi chỉnh sửa; tạo candidate `c2`.
- 01:07 — Một dashboard báo chỉ thấy **250.000 VND** thay vì 400.000 hoặc 425.000; giả sử dashboard được cấu hình đọc trực tiếp một prefix file đang được ghi.
- 01:08 — Ops phát hiện staging có file của `c1` và `c2`, đồng thời có một số file không thuộc snapshot mới nhất.

**Câu hỏi:**

1. Giá trị dashboard 250.000 VND chứng minh kiến trúc publish hiện tại có rủi ro gì?
2. Khi run A timeout, có được kết luận `r11` thất bại và gọi ghi lại ngay không? Những bằng chứng nào cần kiểm tra?
3. Hai run A và B có cùng `business_date`. Vì sao phải có `run_id` và cơ chế kiểm soát cạnh tranh riêng?
4. Nếu dùng bảng lakehouse với commit snapshot nguyên tử cho từng bảng, điều đó có tự bảo đảm dashboard join ba bảng cùng phiên bản không?
5. Có nên xóa ngay mọi file không xuất hiện trong snapshot mới nhất? Hãy nêu ít nhất ba điều cần kiểm tra trước.
6. Thiết kế một phương án publish bảo đảm dashboard thấy bản cũ hoàn chỉnh hoặc bản mới đã đạt quality gate. Nêu bước xử lý khi `publish` trả về trạng thái không rõ.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Dashboard đã quan sát **tập dữ liệu chưa hoàn tất**. Đọc trực tiếp file prefix đang được writer cập nhật không cung cấp điểm công bố nguyên tử cho cả tập dữ liệu.
2. **Không.** Timeout có thể xảy ra sau commit. Phải đọc commit/transaction log, catalog pointer, active release và đối chiếu `candidate_id`/release ID. Nếu `r11` đã active, coi thao tác là thành công và không ghi lại; nếu trạng thái chưa rõ, giữ `RECONCILING`.
3. Hai run có thể dùng **snapshot nguồn khác**, cho kết quả khác; retry, backfill và cạnh tranh writer cần identity riêng. Dùng expected base version/CAS hoặc lock và quy tắc ưu tiên release được phê duyệt.
4. **Không.** Snapshot transaction của một bảng thường không tự tạo transaction đa bảng. Cần pin bộ snapshot qua release manifest hoặc cơ chế đồng bộ khác được nền tảng hỗ trợ.
5. Chưa được xóa tùy tiện: file có thể thuộc snapshot cũ còn trong retention, writer đang chạy, branch/tag, backfill hoặc cần cho recovery. Phải kiểm tra references, trạng thái writer, GC policy, retention/privacy.
6. Tạo candidate riêng; validation; commit có snapshot rõ; chuyển active pointer nguyên tử khi đã có cơ chế hỗ trợ; dashboard đọc pinned release. Nếu kết quả publish không chắc, reconcile qua nguồn sự thật trước retry.

</details>

### Bài bổ sung: chọn mức bảo đảm cần thiết

Một job export dữ liệu sang hệ thống đối tác cần vừa ghi bảng warehouse vừa gọi API. Hãy giải thích vì sao `BEGIN/COMMIT` của warehouse không rollback được lệnh API đã gửi, và đề xuất cách theo dõi trạng thái `PENDING_EXTERNAL_ACK` cùng idempotency key hoặc quy trình bù nếu đối tác hỗ trợ.

<details>
<summary>Gợi ý bổ sung</summary>

Transaction database chỉ quản lý thay đổi trong database theo hợp đồng của nó. API là side effect riêng nên cần chiến lược phát sự kiện sau commit, outbox/dispatcher khi phù hợp, retry idempotent và lưu xác nhận. Nếu đối tác chưa ack, không tuyên bố mọi bước liên hệ thống đã hoàn tất. Bước bù (nếu có) phải được thiết kế và kiểm chứng riêng.

</details>

## 13. Checklist thiết kế và vận hành

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Có định nghĩa rõ điểm commit và điểm publish? | Sơ đồ trạng thái và hợp đồng đọc |
| Có phân biệt staging, committed, published? | Candidate/release metadata và sự kiện tương ứng |
| Quality gate chạy **trước** khi consumer nhìn thấy bản mới? | Test trên candidate và publish gate |
| Engine/storage bảo đảm atomicity ở ranh giới nào? | Tài liệu và thử nghiệm thực tế trên runtime sử dụng |
| Có tránh đọc trực tiếp file prefix đang được ghi? | Consumer đọc snapshot/manifest chính thức |
| Có xử lý nhiều bảng/phân vùng nhất quán khi hợp đồng yêu cầu? | Release manifest hoặc cơ chế tương đương |
| Có khóa `run_id`, `candidate_id`, `release_id` và input snapshot? | Metadata truy vết đầy đủ |
| Retry sau timeout có bước xác minh commit? | Reconciliation logic và test |
| Có chặn publish cạnh tranh/ghi đè phiên bản sai? | CAS/lock và rule lựa chọn release |
| Có idempotency trong retry, backfill và streaming sink? | Duplicate/retry tests |
| Orphan/staging cleanup tôn trọng retention và writer đang chạy? | Runbook GC và bằng chứng không còn references |
| Có quan sát publish lag, trạng thái UNKNOWN và cleanup failure? | Metrics, alert và runbook |
| Có kiểm thử crash tại nhiều điểm của luồng? | Failure injection/chaos test có kết quả |
| Có bảo vệ dữ liệu nhạy cảm trong staging, log, checkpoint? | ACL, encryption, retention, review |

**Ghi nhớ:** Transaction bảo vệ các thao tác **trong ranh giới mà engine thực sự cam kết**. Để sản phẩm dữ liệu đáng tin cậy, cần **ghi ứng viên tách biệt, kiểm tra trước publish, commit theo giao thức có bảo đảm, chuyển phiên bản chính thức bằng cơ chế được xác minh**, đồng thời xử lý timeout, retry, writer đồng thời và dữ liệu chưa hoàn tất. Một job thành công hoặc vài file đã được ghi không phải bằng chứng bản dữ liệu đã được công bố đầy đủ cho consumer.

