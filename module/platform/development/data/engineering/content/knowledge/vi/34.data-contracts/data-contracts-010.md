# Duy trì contract cùng mã nguồn, tài liệu và kiểm thử

Một nhóm kỹ thuật có thể viết hợp đồng dữ liệu rất đầy đủ nhưng vẫn gặp sự cố khi triển khai: pipeline đã đổi kiểu cột, mô hình dbt còn giả định kiểu cũ, tài liệu trên wiki chưa cập nhật và bài kiểm tra chất lượng vẫn chạy theo quy tắc của tháng trước. Khi đó **hợp đồng tồn tại trên giấy nhưng không phản ánh dữ liệu thực tế**.

Để tránh tình trạng này, hãy quản lý **data contract như một thành phần có phiên bản của sản phẩm dữ liệu**, thay đổi cùng mã nguồn, tài liệu và kiểm thử. Cách tiếp cận thường được gọi là **contract as code**: hợp đồng có định dạng máy đọc được, được review và kiểm tra trong quy trình phát triển phần mềm, đồng thời có cơ chế giám sát khi hệ thống đang chạy.

Trong module **DATA_ENGINEERING**, bài học áp dụng cho kho dữ liệu và lakehouse, pipeline batch/streaming, dbt, Spark, hệ thống điều phối và quy trình DataOps. Chủ đề thuộc chương **Hợp đồng dữ liệu**, tập trung vào **cách duy trì một hợp đồng đã được thống nhất trong suốt vòng đời thay đổi**.

## 1. Mục tiêu và các khái niệm

Sau bài học, bạn có thể:

1. Tổ chức contract, mã pipeline, tài liệu và bài kiểm tra theo các phiên bản có thể truy vết.
2. Phân biệt **nguồn định nghĩa chuẩn**, **bộ thực thi**, **bộ kiểm tra** và **tài liệu công bố**.
3. Thiết kế quy trình pull request (PR), CI/CD, đánh giá tương thích và phát hành contract.
4. Phát hiện **drift** giữa hợp đồng, mã nguồn và dữ liệu production.
5. Xử lý thay đổi schema, ý nghĩa nghiệp vụ hoặc cam kết cung cấp dữ liệu có ảnh hưởng đến consumer.

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Contract** | Quy định cấu trúc, ý nghĩa, chất lượng, phân phối, chủ sở hữu và cách thay đổi. | Trường **amount_vnd** có nghĩa là tiền sau giảm giá, trước hoàn tiền. |
| **Producer code** | Triển khai logic sinh và công bố dữ liệu đáp ứng contract. | Spark tạo bảng **shared.orders_daily**. |
| **Consumer code** | Sử dụng giao diện dữ liệu đã cam kết. | Model dbt tính doanh thu theo ngày. |
| **Tests/checks** | Đưa từng cam kết kiểm chứng được thành phép kiểm tra và ngưỡng chấp nhận. | Kiểm tra null, khóa trùng, trạng thái hợp lệ, thời hạn giao. |
| **Documentation** | Giải thích cách sử dụng, ví dụ, owner, lịch thay đổi và giới hạn nghiệp vụ. | Trang hướng dẫn báo cáo doanh thu, sơ đồ lineage. |
| **Release metadata** | Gắn contract và code với bản dữ liệu thực tế. | Contract **1.3.0**, commit Git, run ID, phiên bản bảng. |

**Contract as code không có nghĩa chỉ cần một tệp YAML.** Một hợp đồng chỉ trở nên đáng tin khi có người sở hữu, được phê duyệt ở đúng ranh giới dữ liệu, có kiểm thử thực thi và có bằng chứng phiên bản đã dùng để tạo kết quả.

## 2. Chọn một nguồn định nghĩa chuẩn và liên kết các thành phần

Giả sử nhóm Giao dịch là **producer** của **prod.shared.orders_daily** và nhóm Phân tích doanh thu là **consumer**. Nhóm Nền tảng dữ liệu vận hành lakehouse, catalog và các công cụ kiểm tra.

Nên có **một bản contract chuẩn có kiểm soát phiên bản** cho tài sản này. Mọi thành phần còn lại dẫn chiếu đến ID và phiên bản đó:

~~~mermaid
flowchart TD
    A["Contract được quản lý trong Git"] --> B["Producer pipeline: Spark/SQL"]
    A --> C["Kiểm tra schema và chất lượng"]
    A --> D["Tài liệu công bố / catalog"]
    A --> E["Consumer: dbt / báo cáo"]
    B --> F["Dataset production"]
    C --> G["CI và kiểm tra lúc xuất bản"]
    F --> G
    G --> H["Kết quả kiểm tra, version, run metadata"]
    H --> I["Giám sát drift / thông báo thay đổi"]
    D --> I
~~~

Hướng mũi tên ở đây thể hiện **quan hệ phải đồng bộ và kiểm tra**; không hàm ý công cụ tự động sinh được toàn bộ SQL, mô hình nghiệp vụ hoặc lời giải thích chỉ từ YAML.

Một quy tắc hữu ích là:

- **Contract chuẩn** quyết định *giao diện được hứa hẹn*; producer code quyết định *cách tạo giao diện đó*.
- **Tests** xác minh sự phù hợp với contract; không tự định nghĩa lại các ngưỡng một cách mâu thuẫn.
- **Docs** diễn giải ngữ nghĩa và cách sử dụng, đồng thời thể hiện đúng phiên bản contract đang có hiệu lực.
- **Consumer** kiểm thử các giả định sử dụng của mình; producer không thể chịu trách nhiệm thay cho mọi phép join hoặc công thức downstream.

Nếu repository tách riêng, không nhất thiết đặt tất cả cùng một thư mục. Điều cần giữ là **liên kết phiên bản không mơ hồ**: producer PR thay đổi contract phải cho biết mã nào triển khai nó; tài liệu và kiểm thử nào được cập nhật; consumer nào bị ảnh hưởng.

## 3. Bố trí tệp và quản lý quyền sở hữu

Một ví dụ cấu trúc repository của producer:

~~~text
orders-data-product/
├── contracts/
│   └── orders_daily.yml
├── src/
│   └── publish_orders_daily.sql
├── tests/
│   ├── test_orders_daily_schema.sql
│   └── test_orders_daily_quality.sql
├── docs/
│   ├── orders_daily.md
│   └── changelog.md
└── .github/
    └── workflows/
        └── validate-data-contract.yml
~~~

Đây là **cấu trúc minh họa**, không bắt buộc dùng GitHub hay đúng tên thư mục. Đội dùng GitLab, Jenkins hoặc hệ thống CI nội bộ có thể áp dụng cùng nguyên tắc.

Nên xác định quyền sở hữu tương ứng:

| Tài sản | Người đề xuất/sửa | Bên cần review |
| --- | --- | --- |
| Contract về schema và ngữ nghĩa | Producer, cùng chuyên gia nghiệp vụ | Consumer liên quan và data steward nếu có chính sách dữ liệu |
| SQL/Spark xuất bản | Kỹ sư producer | Chủ sở hữu pipeline và reviewer kỹ thuật |
| Bài kiểm tra ở ranh giới xuất bản | Producer | Consumer xác nhận tiêu chí chấp nhận quan trọng |
| Mô hình/kiểm thử downstream | Consumer | Producer được tham vấn khi cần xác nhận ngữ nghĩa |
| Hạ tầng CI, quyền truy cập, giám sát | Platform theo phạm vi dịch vụ | Producer, consumer và bộ phận quản trị liên quan |
| Tài liệu và changelog contract | Producer chủ trì | Consumer xác nhận các thay đổi ảnh hưởng cách dùng |

Có thể dùng **CODEOWNERS**, quy định phê duyệt PR hoặc chính sách branch để bắt buộc đúng người review. Tránh ghi owner là một tên cá nhân duy nhất không có nhóm thay thế; người chuyển vai trò sẽ làm đứt trách nhiệm bảo trì.

## 4. Ví dụ một contract có thể quản lý bằng Git

Tình huống: bảng **shared.orders_daily** công bố một snapshot của từng đơn theo **business_date**, với tiền tính bằng VND. Dữ liệu ngày D phải được công bố trước **07:00 ngày D+1** theo múi giờ **Asia/Ho_Chi_Minh**. Trường **amount_vnd** được hiểu là giá trị sau giảm giá, **trước hoàn tiền**.

~~~yaml
# contracts/orders_daily.yml
# Cấu trúc minh họa của nhóm phát triển, không phải schema chuẩn
# của một sản phẩm hoặc tiêu chuẩn data contract cụ thể.
contract_id: orders-daily
contract_version: 1.3.0
asset:
  namespace: prod
  name: shared.orders_daily
  format: delta
  grain: one_row_per_order_id_per_business_date
producer:
  team: transactions-data
  support_channel: transactions-data-support
consumers:
  - team: revenue-analytics
    purpose: daily_revenue_dashboard
schema:
  - {name: business_date, type: date, nullable: false}
  - {name: order_id, type: string, nullable: false}
  - {name: amount_vnd, type: "decimal(18,2)", nullable: false}
  - {name: status, type: string, nullable: false}
  - {name: published_at, type: timestamp, nullable: false}
logical_key: [business_date, order_id]
semantics:
  business_date: "Ngày kinh doanh theo Asia/Ho_Chi_Minh"
  amount_vnd: "Số tiền sau giảm giá, trước hoàn tiền; đơn vị VND"
  status: "Trạng thái hiện tại của đơn tại thời điểm snapshot"
quality:
  required_not_null: [business_date, order_id, amount_vnd, status, published_at]
  unique_by: [business_date, order_id]
  allowed_status: [PAID, CANCELLED, REFUNDED]
  paid_amount_nonnegative: true
delivery:
  schedule: daily
  deadline: "07:00 D+1 Asia/Ho_Chi_Minh"
  success_criteria: "Partition có thể đọc và kiểm tra chất lượng PASS"
  late_correction: "Công bố lại với publication_id mới và thông báo consumer"
change_policy:
  breaking: "Cần đánh giá tác động và kế hoạch chuyển phiên bản"
  compatibility_check: required
~~~

Đây là **mẫu thỏa thuận**, chưa phải mã thực thi. Tùy công cụ, cấu trúc hợp đồng có thể dựa trên **Open Data Contract Standard**, một format nội bộ hoặc schema registry. Nếu chọn một chuẩn, cần tuân theo schema và bộ validator tương ứng thay vì sao chép nguyên ví dụ trên.

Đối với snapshot theo ngày, khóa **(business_date, order_id)** chỉ bảo đảm **một đơn xuất hiện tối đa một lần trong từng ngày**. Nó không chứng minh một đơn chỉ xuất hiện trong một ngày, cũng không chứng minh toàn bộ đơn từ nguồn đã được chuyển sang. Nếu producer công bố lịch sử đính chính, cần quy định **publication_id**, cách chọn bản mới nhất và phạm vi dữ liệu có thể thay đổi.

### 4.1. Không để các giá trị lặp lại trở thành “nhiều sự thật”

Ví dụ, nếu contract ghi trạng thái cho phép là **PAID, CANCELLED, REFUNDED**, còn kiểm thử SQL cho phép thêm **PENDING**, hai tệp đang mô tả **hai giao diện khác nhau**.

Một chiến lược là đọc danh sách trạng thái từ contract để sinh cấu hình kiểm tra tự động. Nếu công cụ chưa hỗ trợ, hãy đặt bài kiểm tra đối chiếu trong CI để báo lỗi khi giá trị trong code/test lệch với contract. Với thuộc tính khó kiểm tra tự động (chẳng hạn cách định nghĩa “trước hoàn tiền”), bắt buộc có **kiểm thử nghiệp vụ bằng ví dụ đối chiếu** và reviewer hiểu nghiệp vụ.

Giá trị **contract_version** khác với **Git SHA**. Version cho biết giao diện được công bố; SHA chỉ ra chính xác nội dung và mã nguồn. Hai commit khác nhau có thể sửa tài liệu mà không thay đổi hợp đồng; một lần phát hành hợp đồng phải có dấu vết của bản commit đã được phê duyệt.

## 5. Gắn hợp đồng với mã nguồn và kiểm thử

Hợp đồng không nên là phần chú thích tách rời pipeline. Hãy lập bản đồ mỗi quy tắc trong hợp đồng tới **nơi thực thi và nơi kiểm chứng**.

| Cam kết trong contract | Nơi thực thi | Bằng chứng kiểm chứng |
| --- | --- | --- |
| Schema, kiểu và nullability | Spark SQL hoặc bước ghi bảng | Schema validation trước publish, kiểm tra schema thực tế sau ghi |
| Khóa logic duy nhất | Job chuẩn hóa/deduplicate | Kiểm thử khóa trùng trên partition mới |
| Enum trạng thái | Logic domain ở producer | Kiểm thử allowed values; kiểm thử trạng thái mới trong CI |
| Ý nghĩa **amount_vnd** | Công thức tiền trong producer code | Bộ ví dụ nghiệp vụ đã duyệt, kiểm thử đối chiếu với nguồn |
| Deadline 07:00 D+1 | Lịch điều phối và công bố | Metadata lần publish và phép đo SLO |
| Thông báo đính chính | Workflow backfill/republication | ID lần công bố, log thay đổi và kết quả thông báo |
| Quyền truy cập | IAM/catalog/lakehouse | Kiểm tra quyền thực tế trong môi trường triển khai |

### 5.1. Kiểm tra bằng SQL ở ranh giới producer

Giả sử bảng **shared.orders_daily** đã được ghi vào vùng staging để kiểm tra trước khi công bố. Các truy vấn sau minh họa **vi phạm**: nếu trả về bất kỳ dòng nào thì cần xử lý. Cú pháp cần điều chỉnh theo SQL engine và quy ước bảng staging thực tế.

~~~sql
-- test_orders_daily_quality.sql
-- Kiểm tra partition ngày 2026-12-15 trong vùng chuẩn bị xuất bản.

-- 1. Trùng khóa logic
SELECT business_date, order_id, COUNT(*) AS row_count
FROM staging.orders_daily_candidate
WHERE business_date = DATE '2026-12-15'
GROUP BY business_date, order_id
HAVING COUNT(*) > 1;

-- 2. Giá trị sai quy tắc nghiệp vụ
SELECT order_id, amount_vnd, status
FROM staging.orders_daily_candidate
WHERE business_date = DATE '2026-12-15'
  AND (
    amount_vnd IS NULL
    OR status IS NULL
    OR status NOT IN ('PAID', 'CANCELLED', 'REFUNDED')
    OR (status = 'PAID' AND amount_vnd < 0)
  );
~~~

Ngoài các truy vấn trên, cần kiểm tra null ở **mọi cột bắt buộc**, schema thực tế, độ đầy đủ so với nguồn, dữ liệu ngoài partition dự kiến và bằng chứng đúng hạn. Đặc biệt, lọc theo **business_date** sẽ **không phát hiện được dòng có business_date IS NULL**; kiểm thử này phải chạy trên toàn bộ batch đầu vào trước khi chia partition.

Trong thực tế, validator nên lấy điều kiện từ hợp đồng hoặc kiểm tra sự trùng khớp giữa hợp đồng và SQL test. Không đưa ngưỡng chất lượng ở riêng file cấu hình CI mà không biết nó áp dụng cho phiên bản contract nào.

### 5.2. Cần cả unit test, integration test và kiểm tra production

**Unit test** dùng tập dữ liệu nhỏ để xác nhận logic. Chẳng hạn với quy tắc “tiền trước hoàn tiền”, hãy tạo:

| Đơn | Trước giảm giá | Giảm giá | Hoàn tiền | Giá trị kỳ vọng của **amount_vnd** |
| --- | ---: | ---: | ---: | ---: |
| O101 | 500.000 | 50.000 | 0 | 450.000 VND |
| O102 | 300.000 | 20.000 | 100.000 | 280.000 VND |

Hai dòng này xác minh rằng **amount_vnd = tiền trước giảm giá − giảm giá**, không trừ hoàn tiền. Nếu code mới xuất ra O102 = **180.000 VND**, test phát hiện thay đổi ngữ nghĩa dù **decimal(18,2)** vẫn đúng.

**Integration test** kiểm tra kết quả của pipeline trên môi trường kiểm thử: schema đọc/ghi thực tế, kiểu decimal, quyền truy cập, partition và tính tương thích với model downstream. Với dbt, có thể kiểm tra model nguồn và các phép join/ngữ nghĩa dùng trong báo cáo bằng **generic tests** hoặc **singular SQL tests**. Ví dụ một singular test của consumer:

~~~sql
-- tests/no_negative_paid_revenue.sql
-- Ví dụ trong dự án dbt của consumer.
SELECT business_date, order_id, amount_vnd
FROM {{ source('shared', 'orders_daily') }}
WHERE status = 'PAID'
  AND amount_vnd < 0
~~~

Test này phải trả **0 dòng vi phạm**. Cú pháp **source('shared', 'orders_daily')** chỉ hoạt động khi dự án dbt đã khai báo source tương ứng và kết nối tới dataset được thử nghiệm. Các **model contracts** của dbt có thể giúp kiểm soát schema model đầu ra; mức thực thi constraints phụ thuộc adapter và vật lý lưu trữ, nên không được coi chúng là giải pháp đầy đủ cho tất cả tiêu chí nghiệp vụ.

**Kiểm tra production** cần chạy tại thời điểm xuất bản và liên tục sau đó: so schema, độ mới, trạng thái, chất lượng, sự hiện diện của partition và phiên bản contract. Việc CI chạy xanh trên dữ liệu mẫu không bảo đảm mọi bản ghi của ngày tiếp theo đều hợp lệ.

## 6. Thay đổi contract phải đi cùng thay đổi mã nguồn

Nguyên tắc là **một thay đổi giao diện phải có một bộ thay đổi nhất quán**. Ví dụ nếu producer thêm trạng thái **PARTIALLY_REFUNDED**, cần xem đồng thời:

1. **Contract:** tập giá trị của **status**, định nghĩa trạng thái mới và phiên bản.
2. **Producer code:** ánh xạ sự kiện nghiệp vụ thành trạng thái mới.
3. **Quality tests:** kiểm thử cho phép trạng thái mới nhưng vẫn từ chối giá trị không hợp lệ.
4. **Docs:** cách tính doanh thu và cách hiểu trạng thái hoàn một phần.
5. **Consumer code/tests:** các trường hợp lọc/nhóm của dashboard, khả năng xử lý trạng thái chưa biết.
6. **Release:** thay đổi có làm consumer hiện tại hiểu sai hoặc lỗi không; kế hoạch chuyển đổi tương ứng.

### 6.1. Phân loại thay đổi theo tác động

| Thay đổi | Mức độ ảnh hưởng thường gặp | Điều kiện chấp nhận |
| --- | --- | --- |
| Sửa lỗi chính tả tài liệu, không đổi nghĩa | Không đổi giao diện | Review tài liệu; có thể giữ nguyên contract version theo quy ước dự án. |
| Thêm cột nullable | Có thể tương thích nhưng parser chặt hoặc **SELECT \*** vẫn có rủi ro | Kiểm thử consumer thực tế và công bố field mới. |
| Thêm một giá trị enum | Consumer dùng nhánh xử lý đóng có thể lỗi hoặc phân loại sai | Review logic consumer, định nghĩa nghĩa mới và kiểm thử. |
| Đổi kiểu, xóa/đổi tên cột bắt buộc | Thường phá vỡ tương thích | Phát hành phiên bản mới, chuẩn bị đường di trú và thời hạn hỗ trợ. |
| Giữ kiểu nhưng đổi định nghĩa **amount_vnd** | Phá vỡ ngữ nghĩa báo cáo | Đánh giá như breaking change, cần đối chiếu nghiệp vụ. |
| Đổi hạn công bố từ 07:00 thành 09:00 | Thay đổi SLO có thể làm chậm dashboard 08:00 | Cần producer/consumer thống nhất lại kế hoạch. |
| Thay đổi cách backfill hoặc xóa dữ liệu | Có thể đổi kết quả lịch sử | Quy định phiên bản, idempotency, thông báo và làm mới downstream. |

Nếu tổ chức dùng **Semantic Versioning**, có thể quy ước **MAJOR** cho thay đổi breaking, **MINOR** cho chức năng mở rộng đã xác minh tương thích, **PATCH** cho sửa đổi không ảnh hưởng giao diện. Tuy nhiên **SemVer không tự phân loại được tác động ngữ nghĩa hoặc độ mới**: phải đánh giá consumer và chính sách đã thỏa thuận. Không mặc định mọi thay đổi “thêm cột” là an toàn.

### 6.2. Quy trình PR và CI/CD đề xuất

~~~mermaid
flowchart TD
    A["PR thay đổi contract + code + tests + docs"] --> B["Validate cú pháp và cấu trúc contract"]
    B --> C["So diff với bản contract đã phát hành"]
    C --> D["Đánh giá tương thích và consumer bị ảnh hưởng"]
    D --> E["Chạy unit / integration / quality tests"]
    E --> F{"Các cổng kiểm tra và review đều đạt?"}
    F -- "Chưa" --> G["Bổ sung định nghĩa, sửa code, test hoặc kế hoạch di trú"]
    G --> A
    F -- "Đạt" --> H["Merge; gắn commit, contract version và artifact"]
    H --> I["Triển khai/công bố theo thứ tự an toàn"]
    I --> J["Kiểm tra lại schema, chất lượng và SLO production"]
    J --> K["Cập nhật catalog, docs, changelog và theo dõi drift"]
~~~

Nội dung CI cần được thiết kế để phát hiện **mismatch**, không chỉ lint file:

- **Parse/validate:** file contract đúng schema và có owner, ID, version, tên trường hợp lệ.
- **Diff:** xác định cột, nullability, enum, ngữ nghĩa và SLO bị thay đổi; đánh dấu các mục cần review thủ công.
- **Compatibility:** so với contract đang được consumer sử dụng, bao gồm thử dữ liệu hoặc ứng dụng tiêu thụ đại diện.
- **Execution:** chạy build producer, unit test, kiểm thử chất lượng, test dbt và smoke test trên môi trường kiểm thử.
- **Documentation:** sinh phần có thể sinh tự động và phát hiện mục tài liệu chưa cập nhật; phần diễn giải ngữ nghĩa vẫn cần reviewer.
- **Governance:** bắt buộc reviewer theo owner và consumer bị ảnh hưởng; kiểm soát quyền merge/phát hành.

Có thể dùng các công cụ CI khác nhau; các “bước kiểm tra” trên là **chức năng cần xây**, không phải tên lệnh CLI mặc định được mọi công cụ data contract hỗ trợ.

## 7. Giữ tài liệu cùng nhịp với hợp đồng

Tài liệu cần nói rõ **hợp đồng nào đang có hiệu lực, phiên bản nào, và người dùng phải làm gì khi nó thay đổi**. Một trang catalog hoặc Markdown nên chứa:

- **Data product:** asset ID, mô tả, người sở hữu, người hỗ trợ, consumer đã biết.
- **Schema và grain:** các trường, kiểu, khóa logic, ví dụ bản ghi.
- **Ngữ nghĩa:** đơn vị đo, timezone, ngoại lệ, trạng thái, các giới hạn sử dụng.
- **Cam kết vận hành:** thời gian xuất bản, cơ chế cập nhật muộn, độ tin cậy, cách báo lỗi.
- **Cách truy cập và sử dụng:** nguồn trong dbt, ví dụ truy vấn và chính sách quyền.
- **Changelog:** phiên bản, ngày phát hành, mô tả thay đổi, yêu cầu di trú và phiên bản cũ được hỗ trợ đến khi nào.
- **Bằng chứng:** liên kết tới Git commit/tag, kết quả kiểm tra hợp đồng và báo cáo giám sát.

Ví dụ changelog ngắn:

~~~markdown
## orders-daily 1.3.0
- Làm rõ amount_vnd là tiền sau giảm giá, trước hoàn tiền.
- Bổ sung kiểm thử giá trị âm cho đơn PAID.
- Không đổi schema vật lý; cần đối chiếu số liệu nếu consumer
  trước đây đã trừ hoàn tiền trong định nghĩa doanh thu.

## orders-daily 2.0.0 (dự kiến)
- Đề xuất cột refund_amount_vnd tách biệt.
- Có kế hoạch di trú, consumer và thời gian hỗ trợ song song.
~~~

Ví dụ trên chỉ mô tả một lịch sử **giả định**. Trong một dự án thực tế, không tuyên bố phiên bản đã phát hành nếu chưa có commit, phê duyệt và dữ liệu tương ứng.

Với các thông tin có cấu trúc như schema, có thể **sinh docs từ contract** để tránh nhập tay hai lần. Với kiến thức nghiệp vụ cần giải thích dài, hãy duy trì phần viết tay và liên kết nó với phiên bản contract. Cần kiểm tra rằng trang tài liệu được publish thành công; việc build docs trong CI không chứng minh URL mà consumer dùng đã được cập nhật.

## 8. Quản lý triển khai và phát hiện drift trong production

**Drift** là sự khác biệt giữa giao diện đã cam kết và hành vi/dữ liệu thực tế. Cần phân biệt ít nhất bốn dạng:

| Dạng drift | Ví dụ | Cách phát hiện |
| --- | --- | --- |
| **Schema drift** | Cột **amount_vnd** thành **string** trong bảng production. | So schema bảng/topic với contract đang hiệu lực. |
| **Semantic drift** | Vẫn **decimal**, nhưng producer bắt đầu trừ hoàn tiền. | Kiểm thử ví dụ nghiệp vụ, đối soát nguồn và phân tích bất thường. |
| **Quality drift** | Xuất hiện giá trị status mới hoặc khóa trùng. | Kiểm tra giá trị, uniqueness, completeness lúc publish và theo lịch. |
| **Delivery drift** | Partition giao muộn dù schema và nội dung hợp lệ. | Đo thời điểm dữ liệu sẵn sàng và quality gate PASS so với SLO. |

### 8.1. Mỗi lần publish nên mang dấu vết phiên bản

Đối với từng partition, snapshot hoặc batch, lưu metadata đủ để truy vết:

~~~json
{
  "asset": "prod.shared.orders_daily",
  "business_date": "2026-12-15",
  "publication_id": "orders-2026-12-15-r1",
  "contract_id": "orders-daily",
  "contract_version": "1.3.0",
  "source_commit": "8d21abc",
  "pipeline_run_id": "publish-orders-2026-12-16-01",
  "published_at": "2026-12-16T06:52:00+07:00",
  "quality_status": "PASS",
  "row_count": 12500
}
~~~

Các mã và số lượng trên đều **giả định**. Với lakehouse có versioning, nên lưu thêm table version/snapshot ID; với stream nên lưu topic, schema ID, các offset hoặc checkpoint phù hợp. Không được ghi bản ghi “PASS” nếu kiểm tra thất bại hoặc chưa chạy.

Nếu một job chạy lại với cùng **business_date** nhưng code hoặc dữ liệu đầu vào khác, hãy tạo **publication_id** mới và ghi mối liên hệ với bản bị thay thế. Consumer phải có quy tắc rõ dùng bản nào; tránh để dashboard đọc xen kẽ hai phiên bản mà không biết.

### 8.2. Lúc nào cần chặn publish?

Tùy mức rủi ro, chia lỗi thành:

1. **Blocking:** sai schema bắt buộc, vi phạm khóa, thiếu kiểm tra chất lượng thiết yếu, không có contract version, lỗi phân quyền nghiêm trọng hoặc thay đổi breaking chưa được duyệt.
2. **Alert và điều tra:** biến động bất thường chưa chắc vi phạm, độ trễ tăng nhưng chưa quá SLO, dấu hiệu giảm completeness trong mức cảnh báo.
3. **Thông tin:** thay đổi tài liệu hoặc bổ sung metadata không ảnh hưởng giao diện dữ liệu.

Không nên tự ý “sửa” dữ liệu để qua test rồi xóa dấu vết lỗi. Một bản phát hành bị chặn cần lưu **run ID, lý do, kết quả kiểm tra và trách nhiệm xử lý**. Với streaming có yêu cầu liên tục, cần quy định riêng chiến lược quarantine, dead-letter, tiếp tục xử lý phần hợp lệ và giới hạn dữ liệu có thể xuất bản; không ép mọi stream phải dừng toàn bộ vì một event không hợp lệ.

## 9. Phối hợp producer, consumer và platform khi hợp đồng thay đổi

Giả sử producer muốn thêm trạng thái **PARTIALLY_REFUNDED** vì quy trình hoàn tiền mới. Đây là thay đổi **có nguy cơ phá vỡ consumer** nếu dashboard chỉ xử lý ba trạng thái cũ.

Quy trình phối hợp tối thiểu:

1. **Producer mở PR:** sửa contract, enum, định nghĩa nghiệp vụ và mã chuyển đổi; thêm dữ liệu test gồm trạng thái mới.
2. **Đối chiếu lineage/catalog:** tìm các consumer và model đọc cột **status**; mời reviewer đúng vai trò.
3. **Consumer kiểm tra:** xem logic lọc và tổng hợp, kiểm thử trường hợp mới; thống nhất liệu cần mở rộng trạng thái hay xuất bản phiên bản khác.
4. **Platform kiểm tra cơ chế phát hành:** có thể đưa hai schema/phiên bản vào catalog, truy cập và giám sát đúng không.
5. **Phê duyệt và triển khai:** ưu tiên giai đoạn tương thích hoặc song song khi cần; cập nhật docs và phát thông báo kèm ngày hiệu lực.
6. **Xác minh production:** kiểm tra dữ liệu phát hành, metadata phiên bản, chỉ số và cảnh báo; thu hồi hỗ trợ phiên bản cũ đúng quy trình.

Không có quy tắc rằng **mọi người đều phải phê duyệt mọi PR**. Một sửa lỗi văn bản nhỏ có thể chỉ cần owner review; thay đổi ngữ nghĩa ảnh hưởng báo cáo tài chính cần sự tham gia của consumer và chủ sở hữu nghiệp vụ. Quyền phê duyệt phải phản ánh phạm vi trách nhiệm và mức độ ảnh hưởng.

### 9.1. Checklist review một PR contract

| Câu hỏi cần trả lời | Dấu hiệu hoàn thành |
| --- | --- |
| Thay đổi gì và vì sao? | Có diff contract và mô tả nghiệp vụ rõ ràng. |
| Có ảnh hưởng downstream? | Danh sách consumer, mức tương thích và bằng chứng kiểm tra. |
| Code tạo dữ liệu có khớp? | SQL/Spark cùng PR hoặc commit được liên kết, test đã chạy. |
| Docs có phản ánh phiên bản mới? | Trang schema/semantics/changelog được cập nhật hoặc được sinh lại và xác nhận. |
| Có phép kiểm tra cụ thể cho từng cam kết? | Test ánh xạ với điều khoản, kết quả và ngưỡng rõ ràng. |
| Có kế hoạch phát hành và rollback? | Mốc di trú, khả năng duy trì v1/v2, quy trình phục hồi/backfill. |
| Production có thể truy vết? | Contract version, source commit, run ID và publication ID được ghi. |

## 10. Bài thực hành: một PR thay đổi hợp đồng bị lệch

**Bối cảnh:** producer đang công bố **prod.shared.orders_daily** theo contract **1.3.0** như mục 4. Consumer dùng dbt để tính doanh thu. Dữ liệu ngày D phải sẵn sàng trước **07:00 D+1** theo giờ Việt Nam. Mỗi tình huống sau là **một ca độc lập**, không cộng dồn:

**Ca A — enum thay đổi:** producer thêm trạng thái **PARTIALLY_REFUNDED** vào pipeline và thử publish. Contract, tài liệu và quality test vẫn chỉ cho phép **PAID, CANCELLED, REFUNDED**. Consumer có một CASE SQL phân loại ba trạng thái cũ và đưa trạng thái khác vào **UNKNOWN**.

**Ca B — đổi nghĩa không đổi schema:** producer thay cách tính **amount_vnd** để trừ cả hoàn tiền. Cột vẫn là **decimal(18,2)**. Với đơn O102, tiền trước giảm giá là **300.000 VND**, giảm giá **20.000 VND**, hoàn tiền **100.000 VND**.

**Ca C — giao trễ:** partition ngày **2026-12-15** đạt mọi kiểm tra schema/chất lượng nhưng chỉ đọc được lúc **07:25 ngày 2026-12-16** theo giờ Việt Nam.

**Yêu cầu:**

1. Với từng ca, nêu **điều khoản vi phạm hoặc rủi ro**, bài kiểm tra/giám sát cần phát hiện và quyết định chặn hay cảnh báo.
2. Với A, liệt kê các tệp/thành phần phải thay đổi trong PR trước khi phát hành hợp lệ, và nêu cách xác minh tương thích với consumer.
3. Với B, tính giá trị đúng của **amount_vnd** theo hợp đồng 1.3.0, giá trị do code mới tạo và giải thích vì sao schema test không đủ.
4. Với C, phân biệt **PASS chất lượng dữ liệu** và **vi phạm cam kết giao dữ liệu**; mô tả metadata cần ghi.
5. Đề xuất một checklist phát hành ngắn để không lặp lại ba lỗi trên.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Câu 1.** A vi phạm tập trạng thái hợp lệ đang cam kết; enum test phải trả lỗi và chặn publish theo hợp đồng 1.3.0. B vi phạm định nghĩa nghiệp vụ; unit test bằng trường hợp có hoàn tiền và đối soát nguồn phải phát hiện; chặn hoặc phát hành theo một contract mới đã thống nhất. C vi phạm deadline; hệ thống giám sát SLO phải ghi trễ, cảnh báo và xử lý theo runbook, dù quality gate của partition có thể PASS. Quyết định tiếp tục phục vụ dữ liệu trễ phải tuân theo chính sách công bố, không được ghi rằng đã đúng hạn.

**Câu 2.** A cần sửa **contracts/orders_daily.yml**, logic mapping producer, quality test về allowed values, ví dụ/test nghiệp vụ, docs/changelog, phiên bản và kế hoạch rollout. Consumer phải xem lại CASE SQL, kiểm thử **PARTIALLY_REFUNDED** và chứng minh dashboard không gộp nhầm trạng thái mới vào UNKNOWN trước khi chấp nhận.

**Câu 3.** Theo 1.3.0: **300.000 − 20.000 = 280.000 VND**. Code mới cho **300.000 − 20.000 − 100.000 = 180.000 VND**. Cả hai đều có thể là số hợp lệ kiểu decimal; chỉ kiểm thử ngữ nghĩa mới bắt được sai lệch.

**Câu 4.** C có thể đạt kiểm tra schema/chất lượng nhưng trễ **25 phút** so với 07:00. Lưu **contract_version**, **business_date**, **publication_id**, **pipeline_run_id**, **published_at**, thời điểm có thể truy vấn, **quality_status** và kết quả phép đo deadline; tạo sự kiện cảnh báo và đánh giá tác động dashboard.

**Câu 5.** Kiểm tra contract diff + schema + semantic tests + quality rules + SLO; review tác động với consumer; gắn contract/code/docs/tests vào cùng commit hoặc tập commit có liên kết; bắt buộc quality gate và review trước deploy; xác minh dữ liệu và metadata production sau publish.

</details>

## 11. Ghi nhớ khi triển khai DataOps

**Duy trì hợp đồng dữ liệu là một hoạt động liên tục**, bắt đầu từ lúc viết mã, qua review/CI, triển khai và kéo dài đến khi người tiêu thụ sử dụng dữ liệu trong production. Mỗi thay đổi cần để lại câu trả lời rõ: *contract phiên bản nào đã được phê duyệt, mã nào tạo dữ liệu, test nào chứng minh cam kết được giữ, tài liệu nào giải thích và consumer nào chịu ảnh hưởng?*

Trong lakehouse hoặc hệ thống batch/streaming có nhiều đội cùng làm việc, kiểm soát phiên bản, kiểm thử tự động, lineage và giám sát drift giúp biến contract thành **giao diện dữ liệu có thể tin cậy và truy vết**, thay vì một tài liệu nhanh chóng lỗi thời.
