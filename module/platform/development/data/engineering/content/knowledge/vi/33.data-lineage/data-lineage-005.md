# Theo dõi phép biến đổi, phụ thuộc và các bước thủ công

Trong một nền tảng dữ liệu, kết quả trên dashboard hiếm khi đến trực tiếp từ một bảng nguồn. Dữ liệu có thể được đồng bộ từ ứng dụng, chuẩn hóa bằng Spark, kết hợp bằng mô hình dbt, lọc theo quy tắc nghiệp vụ, rồi được một người rà soát hoặc phê duyệt trước khi công bố. Khi con số cuối cùng sai, người vận hành cần trả lời được: **dữ liệu đã đi qua những đâu, đã bị biến đổi như thế nào, phụ thuộc vào những đầu vào nào và ai đã can thiệp thủ công ở bước nào?**

Đó là mục tiêu của **data lineage (theo dõi nguồn gốc và dòng chảy dữ liệu)**. Trong kỹ thuật dữ liệu, lineage còn phục vụ đánh giá tác động trước khi thay đổi pipeline, truy tìm nguyên nhân sự cố, kiểm toán và chứng minh khả năng tái lập kết quả.

## 1. Mục tiêu học tập và các khái niệm cốt lõi

Sau bài này, bạn có thể:

1. Mô hình hóa đường đi của dữ liệu thành một đồ thị gồm tài sản dữ liệu và thao tác xử lý.
2. Phân biệt **phép biến đổi**, **phụ thuộc dữ liệu**, **phụ thuộc điều phối** và **can thiệp thủ công**.
3. Ghi nhận lineage ở cấp tập dữ liệu, cột và lần chạy; hiểu giới hạn của từng cấp.
4. Bổ sung chứng cứ cho các thao tác bên ngoài Airflow, dbt, Spark hoặc công cụ ELT.
5. Dùng lineage để phân tích tác động, tìm nguyên nhân lỗi và đề xuất kiểm soát DataOps.

| Khái niệm | Ý nghĩa | Câu hỏi có thể trả lời |
| --- | --- | --- |
| **Data asset** (tài sản dữ liệu) | Bảng, tệp, topic, view, model, báo cáo hoặc một phân vùng/snapshot xác định. | Kết quả nằm ở đâu? |
| **Transformation** (phép biến đổi) | Công việc đọc đầu vào, áp dụng logic và tạo hoặc cập nhật đầu ra: lọc, join, tính toán, tổng hợp, làm sạch... | Kết quả được tính bằng quy tắc nào? |
| **Data dependency** (phụ thuộc dữ liệu) | Đầu ra cần một hoặc nhiều đầu vào để xác định giá trị hay thành phần bản ghi. | Nếu đầu vào đổi, tài sản nào có thể bị ảnh hưởng? |
| **Orchestration dependency** (phụ thuộc điều phối) | Một tác vụ chỉ được chạy sau tác vụ khác theo workflow, dù không nhất thiết đọc dữ liệu của tác vụ đó. | Vì sao tác vụ đang chờ? |
| **Manual step** (bước thủ công) | Con người nhập, sửa, đối soát, phê duyệt hoặc chuyển dữ liệu bên ngoài luồng tự động. | Ai thực hiện, dựa trên chứng cứ nào, lúc nào? |
| **Run lineage** (lineage theo lần chạy) | Đồ thị gắn với một lần thực thi cụ thể, đầu vào phiên bản nào, thời điểm nào, thành công hay thất bại. | Kết quả ngày hôm đó thực sự dùng dữ liệu nào? |

**Phân biệt quan trọng:** DAG của bộ điều phối cho biết thứ tự và điều kiện chạy; **đồ thị lineage** cho biết quan hệ dữ liệu thực tế. Việc tác vụ B chạy sau A không tự chứng minh B đã đọc đầu ra của A. Ngược lại, một script ngoài bộ điều phối vẫn có thể tạo quan hệ lineage dù DAG không thể hiện nó.

Lineage cũng không đồng nghĩa với **audit log** hoặc **data quality**. Audit log chứng minh hành động nào đã xảy ra; kiểm tra chất lượng xác nhận dữ liệu có đạt tiêu chí hay không; lineage nối các hành động và tài sản để giải thích một kết quả cụ thể. Ba loại bằng chứng cần hỗ trợ lẫn nhau.

## 2. Đọc một đồ thị lineage hoàn chỉnh

Xét hệ thống theo dõi doanh thu đơn hàng. Dữ liệu đơn hàng từ ứng dụng, thông tin quốc gia khách hàng từ CRM và danh sách đơn bị loại do bộ phận vận hành phê duyệt cùng tham gia tính chỉ số doanh thu.

~~~mermaid
flowchart LR
    A["app.orders"] --> B(["ingest_orders"])
    B --> C["lake.raw_orders"]
    C --> D(["normalize_orders"])
    D --> E["stg.orders"]

    F["crm.customers"] --> G(["sync_customers"])
    G --> H["stg.customers"]

    I["ops.case_tickets"] --> J(["Nhân sự rà soát và phê duyệt"])
    J --> K["ops/order_exclusions_2026-12-15.csv"]
    K --> L(["validate_and_load_exclusions"])
    L --> M["control.approved_exclusions"]

    E --> N(["compute_daily_revenue"])
    H --> N
    M --> N
    N --> O["mart.daily_revenue"]
    O --> P(["refresh_dashboard"])
    P --> Q["bi.revenue_dashboard"]
~~~

**Quy ước:** hình chữ nhật là tài sản dữ liệu; nút bo tròn là công việc hoặc thao tác. Mũi tên đi từ **đầu vào → công việc → đầu ra**. Mỗi mũi tên nên đi kèm thông tin đủ để lần ngược về phiên bản đầu vào thực tế.

Đọc ngược từ **bi.revenue_dashboard** sẽ thấy số liệu được lấy từ **mart.daily_revenue**. Bảng mart phụ thuộc đồng thời vào **stg.orders**, **stg.customers** và **control.approved_exclusions**. Nhánh loại trừ đơn có điểm bắt đầu là ticket và quyết định của con người: nếu chỉ quét các truy vấn SQL, ta có thể phát hiện file CSV nhưng bỏ sót **ai đã duyệt** và **vì sao loại đơn**.

Ở mức vận hành, nên phân biệt thêm:

- **Đồ thị thiết kế**: khai báo thông thường rằng mô hình doanh thu đọc ba đầu vào trên; hữu ích cho phân tích tác động trước khi triển khai.
- **Đồ thị thực thi**: lần chạy sáng 15/12 đã đọc snapshot nào, tệp CSV phiên bản nào, chạy commit mã nào và xuất phân vùng nào; cần để giải thích kết quả lịch sử.
- **Đồ thị cấp cột**: cột doanh thu đầu ra dùng cột tiền ở đầu vào; điều kiện lọc và khóa join có thể ảnh hưởng bản ghi được đưa vào tổng hợp, dù không được sao chép thành giá trị đầu ra.

## 3. Theo dõi chính xác phép biến đổi

Một cạnh **stg.orders → mart.daily_revenue** là chưa đủ để giải thích số liệu. Cần ghi nhận **công việc tạo ra cạnh**, **logic thực thi** và **phiên bản logic**.

### 3.1. Ví dụ SQL và lineage cấp cột

Giả sử **stg.orders** có các trường **order_id**, **customer_id**, **order_date_vn**, **amount_vnd**, **status**; **stg.customers** có **customer_id**, **country_code**; **control.approved_exclusions** chứa **order_id** của các trường hợp đã được duyệt loại. Truy vấn minh họa:

~~~sql
WITH eligible_orders AS (
    SELECT
        o.order_date_vn,
        c.country_code,
        o.order_id,
        o.amount_vnd
    FROM stg.orders AS o
    JOIN stg.customers AS c
      ON o.customer_id = c.customer_id
    WHERE o.status = 'PAID'
      AND NOT EXISTS (
          SELECT 1
          FROM control.approved_exclusions AS e
          WHERE e.order_id = o.order_id
      )
)
SELECT
    order_date_vn,
    country_code,
    SUM(amount_vnd) AS revenue_vnd,
    COUNT(*) AS paid_order_count
FROM eligible_orders
GROUP BY order_date_vn, country_code;
~~~

Trong ví dụ này, **order_date_vn** đã được chuẩn hóa về ngày kinh doanh theo múi giờ **Asia/Ho_Chi_Minh** ở bước staging; mọi giá trị **amount_vnd** đều là VND. Nếu hệ thống nguồn lưu UTC hoặc nhiều loại tiền tệ, logic chuyển múi giờ và tỷ giá phải được ghi riêng vào lineage trước khi tính tổng.

| Cột đầu ra | Nguồn tạo giá trị trực tiếp | Điều kiện/phụ thuộc có ảnh hưởng đến kết quả |
| --- | --- | --- |
| **order_date_vn** | **stg.orders.order_date_vn** | Chỉ các đơn PAID không thuộc danh sách loại trừ. |
| **country_code** | **stg.customers.country_code** | Join theo **customer_id** quyết định quốc gia của đơn; khách hàng không khớp bị loại do INNER JOIN. |
| **revenue_vnd** | Tổng **stg.orders.amount_vnd** | Nhóm theo ngày/quốc gia; **status**, khóa join và danh sách loại trừ quyết định những hàng được cộng. |
| **paid_order_count** | Đếm các hàng đủ điều kiện từ **stg.orders** | Các điều kiện lọc, join và anti-join tương tự doanh thu. |

Lưu ý: một công cụ phân tích SQL có thể đánh dấu **amount_vnd → revenue_vnd** là phụ thuộc cấp cột trực tiếp. Nhưng **approved_exclusions.order_id** và **orders.status** cũng có ảnh hưởng *gián tiếp* đến giá trị doanh thu thông qua việc chọn hàng. Khi xây tính năng phân tích tác động, cần ghi rõ bạn đang xét **nguồn giá trị trực tiếp** hay cả **phụ thuộc về ngữ nghĩa/điều kiện lọc**.

### 3.2. Những phép biến đổi cần mô tả

| Loại phép biến đổi | Thông tin cần lưu để truy vết |
| --- | --- |
| Ingest/CDC | Hệ thống nguồn, bảng/topic, vị trí offset hoặc watermark, thời điểm trích xuất, chế độ upsert/delete. |
| Chuẩn hóa | Quy tắc kiểu dữ liệu, múi giờ, đơn vị, giá trị thiếu, ánh xạ tên cột và phiên bản mã. |
| Filter/deduplicate | Biểu thức điều kiện, khóa nhận diện trùng, quy tắc ưu tiên bản ghi, phạm vi thời gian. |
| Join/lookup | Nguồn của hai phía, khóa nối, loại join, xử lý trường hợp không khớp và nguy cơ nhân bản ghi. |
| Aggregate | Nhóm theo cột nào, hàm tổng hợp, cửa sổ thời gian, xử lý dữ liệu đến muộn. |
| UDF/ML/external API | Tên và phiên bản hàm/mô hình, tham số, nguồn tham chiếu; nếu không phân tích được logic thì ghi nhận là phép biến đổi opaque. |
| Sửa/backfill thủ công | Dữ liệu trước và sau, phạm vi bản ghi, lý do, người phê duyệt, bằng chứng và lần chạy lại. |

Nên lưu **ID ổn định của job**, **phiên bản code hoặc SQL**, **tham số**, **schema input/output**, **đầu vào thật sự đã đọc** và **đầu ra thật sự đã ghi**. Một đoạn SQL được lưu trong Git chỉ thể hiện phiên bản thiết kế; để kết luận lần chạy hôm qua đã dùng logic nào, cần liên kết tới commit hoặc artifact được triển khai tại lần chạy đó.

## 4. Đưa các bước thủ công vào lineage

Đây là phần dễ bị đứt nhất. Ví dụ nhân viên nhận ticket về một đơn bị ghi nhận hai lần, xác minh chứng từ, nhập **order_id** vào CSV rồi tải lên vùng nhận dữ liệu. Hệ thống tự động chỉ nhìn thấy file đã được tải; nếu không ghi nhận quyết định trước đó, đồ thị vẫn thiếu một đoạn quan trọng.

### 4.1. Mô hình hóa bước thủ công như một công việc có đầu vào và đầu ra

Hãy coi bước này là một **job có người thực hiện**:

1. **Input:** ticket, báo cáo đối soát, bảng nguồn hoặc file dùng để ra quyết định.
2. **Action:** đối chiếu, thêm/bỏ mã đơn, sửa giá trị, chấp thuận hay từ chối.
3. **Output:** file hoặc phiên bản bảng được chốt; không chỉ là tin nhắn “đã xử lý”.
4. **Actor và quyền duyệt:** ID người thực hiện, ID người phê duyệt (nếu quy trình yêu cầu tách vai trò).
5. **Thời điểm và phạm vi hiệu lực:** tạo lúc nào, được duyệt lúc nào, áp dụng cho ngày/đợt dữ liệu nào.
6. **Bằng chứng:** mã ticket, phiên bản file, checksum, số hàng, schema, trạng thái kiểm tra và lịch sử sửa đổi.

Ví dụ bản ghi metadata **minh họa**, không phải chuẩn JSON/YAML bắt buộc của một công cụ:

~~~yaml
manual_step_id: REV-2026-12-15-01
step_type: approve_order_exclusions
input_references:
  - ops.case_tickets/OPS-204
performed_by: operations_user_17
approved_by: finance_reviewer_04
approved_at: "2026-12-15T08:20:00+07:00"
effective_business_date: "2026-12-15"
output_artifact: ops/order_exclusions_2026-12-15.csv
artifact_version: v3
sha256: "<gia-tri-hash-SHA-256-cua-file-v3>"
schema: [order_id, reason_code, ticket_id]
row_count: 1
quality_status: PASSED
~~~

Giá trị hash ở trên là **chỗ giữ chỗ**, khi vận hành phải thay bằng checksum được tính từ đúng byte của file đã duyệt. Tệp v4 dù cùng tên nhưng khác nội dung phải được xem là **phiên bản khác**; liên kết tới file v3 và quyết định phê duyệt v3 không tự động có hiệu lực cho v4.

### 4.2. Kiểm soát ranh giới thủ công – tự động

Khi tải file CSV vào **control.approved_exclusions**, bước **validate_and_load_exclusions** cần xác minh:

- Tệp đúng phiên bản đã phê duyệt, checksum khớp, schema đúng và **order_id** không bị rỗng hoặc trùng ngoài quy tắc cho phép.
- Ngày hiệu lực đúng với kỳ tính; số hàng và ticket tham chiếu được lưu để đối chiếu.
- Chỉ tài khoản/quy trình được ủy quyền mới có quyền thay bản chốt; mọi lần thay đổi đều tạo bằng chứng mới.
- Pipeline phân biệt rõ **danh sách đã duyệt nhưng rỗng** với **không tìm thấy file hoặc chưa được duyệt**. Trong tình huống này, đầu vào thủ công là bắt buộc: thiếu phê duyệt thì chặn xuất bản mart và phát cảnh báo, không âm thầm coi là “không có đơn bị loại”.

Nếu người vận hành trực tiếp sửa bảng bằng câu lệnh UPDATE, cần lưu **phiên bản trước/sau**, câu lệnh hoặc mã thay đổi, tập hàng bị ảnh hưởng, ticket, người thực thi và người duyệt. Tránh để thay đổi chỉ tồn tại trong lịch sử terminal hoặc email vì những dấu vết đó khó liên kết chắc chắn với một snapshot dữ liệu.

**Nguyên tắc:** mỗi lần “copy Excel, sửa tay rồi tải lên” phải có một tài sản đầu vào, một hành động có danh tính và một tài sản đầu ra được định danh. Với thông tin nhạy cảm, lưu metadata và tham chiếu đến bằng chứng có phân quyền thay vì chép nội dung cá nhân vào catalog.

## 5. Theo dõi phụ thuộc ở thời điểm thiết kế và thời điểm chạy

### 5.1. Không đồng nhất đường đi có thể xảy ra với đường đi đã xảy ra

Giả sử pipeline tính doanh thu có thể dùng bảng **control.approved_exclusions**, nhưng một phiên bản code cũ chưa áp dụng bộ lọc loại trừ. Đồ thị “thiết kế hiện tại” sẽ không giải thích chính xác kết quả của lần chạy cũ.

Vì vậy, một **lần chạy** nên được gắn với:

| Trường | Ví dụ và lý do |
| --- | --- |
| **run_id** | Mã duy nhất phân biệt các lần chạy thường lệ và lần backfill. |
| **job_id / code_version** | **compute_daily_revenue** và commit Git triển khai; tránh gán nhầm logic hiện tại cho lịch sử. |
| **inputs** | Tập dữ liệu cùng snapshot/partition, watermark, tệp CSV v3 và mã phê duyệt tương ứng. |
| **outputs** | Bảng và phân vùng được ghi; nếu overwrite thì ghi nhận phiên bản hoặc thời điểm snapshot kết quả. |
| **started_at / ended_at / status** | Khi nào chạy, có hoàn tất, thất bại hoặc chạy lại không. |
| **checks** | Kết quả kiểm tra schema, uniqueness, đối soát số hàng, freshness hoặc kiểm tra nghiệp vụ. |

Một bản ghi sự kiện lineage nội bộ có thể trông như sau (chỉ là cấu trúc minh họa):

~~~json
{
  "run_id": "revenue-2026-12-15-r2",
  "job_id": "compute_daily_revenue",
  "code_version": "git:8d21abc",
  "inputs": [
    {"asset": "stg.orders", "snapshot": "2026-12-15T08:55:00+07:00"},
    {"asset": "stg.customers", "snapshot": "2026-12-15T08:55:00+07:00"},
    {"asset": "control.approved_exclusions", "manual_step_id": "REV-2026-12-15-01", "artifact_version": "v3"}
  ],
  "outputs": [
    {"asset": "mart.daily_revenue", "partition": "2026-12-15"}
  ],
  "status": "COMPLETE"
}
~~~

Nếu dữ liệu đầu nguồn cập nhật sau khi chạy, catalog không được tự thay snapshot lịch sử bằng “bản mới nhất”. Với dữ liệu CDC, offset hoặc watermark giúp nhận biết tập thay đổi đã tiêu thụ. Với lakehouse, phiên bản bảng/commit snapshot cho phép đối chiếu dữ liệu được đọc. Với xử lý theo lô, cần ghi partition và phiên bản file.

### 5.2. Phân tích phụ thuộc để tìm ảnh hưởng

Có hai kiểu truy vấn đồ thị thường dùng:

- **Upstream (đi ngược):** từ **mart.daily_revenue.revenue_vnd**, lần về nguồn tiền, điều kiện lọc, country mapping và danh sách loại trừ; tiếp tục đến các job, lần chạy và bằng chứng thủ công.
- **Downstream (đi xuôi):** trước khi đổi **stg.orders.amount_vnd** từ VND sang đơn vị khác, tìm mọi model, dashboard, API hoặc kiểm soát đọc trường này để lên kế hoạch thay đổi và kiểm thử.

Ảnh hưởng không chỉ là một đường mũi tên. Hãy kiểm tra **loại thay đổi** (đổi tên cột, thay kiểu, đổi nghiệp vụ, đổi lịch tải), **độ chi tiết** (bảng hay cột), **các nhánh điều kiện** và **phiên bản code đang chạy**. Ví dụ thay đổi nội dung **approved_exclusions** có thể làm doanh thu khác đi ngay cả khi schema không hề đổi.

## 6. Thu thập lineage trong môi trường dbt, Spark và DataOps

Một thiết kế khả thi chia thành ba lớp:

1. **Thu thập:** lấy metadata từ các lần chạy pipeline, manifest/compiled SQL của dbt, kế hoạch thực thi hoặc connector Spark, công cụ ingest và biên bản phê duyệt thủ công. Với hệ thống hỗ trợ, có thể phát sự kiện theo mô hình **OpenLineage** gồm job, run, input và output.
2. **Chuẩn hóa và lưu trữ:** thống nhất namespace, tên tài sản, ID job, phiên bản, múi giờ và quan hệ giữa các node. Lưu đồ thị lineage trong catalog hoặc hệ thống metadata có thể truy vấn; dùng tham chiếu tới logs/artifacts để kiểm chứng.
3. **Khai thác:** hiển thị upstream/downstream, kết nối với cảnh báo chất lượng/freshness, hỗ trợ tìm nguyên nhân gốc và phân tích tác động trước khi triển khai.

**dbt** có thể cung cấp phụ thuộc giữa các model/source thông qua tham chiếu và artifact; **Spark** có thể cung cấp thông tin job và dữ liệu đọc/ghi thông qua tích hợp phù hợp; **Airflow** giúp theo dõi orchestration, kết quả task và lịch chạy. Mức độ thu thập lineage cấp cột phụ thuộc phiên bản, cấu hình, adapter, SQL động, UDF và khả năng của connector. Không nên mặc định rằng cài một agent sẽ suy ra đầy đủ mọi biểu thức và thao tác tay.

Với bước thủ công, nên tạo một **sự kiện/đối tượng lineage riêng** lúc chốt bản phê duyệt và tham chiếu ID của nó khi job tự động nạp file. Như vậy đồ thị không bị ngắt tại đường dẫn CSV. Trong thực hành DataOps, có thể kết hợp catalog, kho đối tượng có versioning, quy trình approval và hệ thống ticket.

Để tránh “cùng một bảng nhưng thành hai node”, hãy đặt quy tắc định danh rõ ràng, chẳng hạn **namespace + tên tài sản + môi trường**. Bảng **prod.mart.daily_revenue** phải phân biệt với bản ở **dev**; cùng một tên file trong hai bucket cũng phải là hai tài sản khác nhau. Tên hiển thị có thể thân thiện, nhưng ID dùng để nối đồ thị phải nhất quán và không phụ thuộc vào cách người dùng gõ.

## 7. Quy trình điều tra khi kết quả không đúng

Giả sử bộ phận tài chính báo rằng dashboard doanh thu ngày **15/12/2026** thấp hơn tổng tiền nhìn thấy ở hệ thống đơn hàng. Một quy trình truy vết có thể là:

1. **Xác định đúng kết quả:** dashboard nào, bộ lọc quốc gia và ngày kinh doanh, thời điểm refresh, định nghĩa “doanh thu”, phiên bản dashboard. Tránh so con số của hai định nghĩa khác nhau.
2. **Lần ngược đến mart:** tìm lần chạy đã tạo **mart.daily_revenue** cho ngày 15/12, commit mã, thời gian chạy và snapshot đầu vào; kiểm tra kết quả chất lượng.
3. **Kiểm tra phép biến đổi:** đọc logic **PAID**, quy tắc join CRM, anti-join danh sách loại trừ, chuyển đổi múi giờ và đơn vị tiền.
4. **Rẽ nhánh theo các phụ thuộc:** nếu số đơn giảm, kiểm tra bản ghi bị loại bởi filter, join hoặc ngoại lệ; nếu tiền giảm nhưng số đơn đúng, kiểm tra chuẩn hóa số tiền và tổng hợp.
5. **Kiểm tra đoạn thủ công:** tra **manual_step_id**, ticket, người duyệt, file version và checksum, thời điểm hiệu lực; chứng minh file thực tế được nạp đúng là file đã duyệt.
6. **Khoanh vùng và sửa:** xác định lỗi ở nguồn, biến đổi, ngoại lệ, lịch chạy hay dashboard. Nếu backfill, tạo **run_id** mới và lưu liên kết giữa bản cũ/bản mới; đối soát trước khi công bố lại.

Nếu chỉ nhìn DAG xanh (các job chạy thành công), ta chưa biết số liệu có đúng quy tắc nghiệp vụ. Nếu chỉ nhìn SQL hiện tại, ta cũng chưa chắc nó là SQL đã chạy để tạo báo cáo đang bị khiếu nại.

## 8. Kiểm soát chất lượng của chính metadata lineage

Lineage chỉ có giá trị khi các liên kết đáng tin cậy. Một số kiểm tra thiết thực:

| Kiểm tra | Mục tiêu | Ví dụ cảnh báo |
| --- | --- | --- |
| Độ phủ | Mỗi bảng mart quan trọng có job tạo và nguồn đầu vào xác định. | Một bảng mart chỉ xuất hiện như node đứng riêng. |
| Tính liên tục | Bước đọc/ghi của một job nối được đúng ID đầu vào/đầu ra. | Tên bảng thay đổi giữa Spark và catalog làm đứt cạnh. |
| Tính gắn kết theo run | Output có run ID, code version, snapshot input và trạng thái. | Một backfill bị gán nhầm phiên bản code mới nhất. |
| Tính đầy đủ của bước tay | File/bảng sửa thủ công có người duyệt, phiên bản, checksum và nguồn quyết định. | File bị thay nội dung mà không có ticket mới. |
| Freshness và kiểm tra nghiệp vụ | Đầu vào đủ mới, chất lượng đạt trước khi công bố. | Dashboard refresh thành công dù danh sách ngoại lệ chưa được duyệt. |
| Phân quyền | Người dùng thấy quan hệ cần thiết, còn nội dung nhạy cảm được bảo vệ. | Metadata công khai làm lộ dữ liệu cá nhân trong câu SQL mẫu. |

Khi thay đổi schema, nguồn, logic hoặc lịch chạy, nên cập nhật lineage trong cùng chu kỳ triển khai. Với UDF, SQL động, thao tác trên notebook hoặc API bên ngoài mà công cụ chưa phân tích được, ghi rõ đây là **đoạn chưa quan sát đầy đủ**; bổ sung khai báo đầu vào/đầu ra có kiểm chứng thay vì vẽ cạnh suy đoán như một sự thật.

## 9. Bài thực hành: truy vết số doanh thu và thay đổi thủ công

Sử dụng pipeline ở mục 2 và câu SQL ở mục 3. Giả sử mọi đơn nằm trong ngày kinh doanh **2026-12-15**, cột tiền đã chuẩn hóa thành VND, các bảng không có dòng trùng:

**stg.orders**

| order_id | customer_id | amount_vnd | status |
| --- | --- | ---: | --- |
| O101 | C01 | 500.000 | PAID |
| O102 | C02 | 300.000 | PAID |
| O103 | C01 | 200.000 | CANCELLED |
| O104 | C03 | 150.000 | PAID |

**stg.customers**

| customer_id | country_code |
| --- | --- |
| C01 | VN |
| C02 | VN |
| C03 | SG |

Ticket **OPS-204** xác nhận **O104** là trường hợp cần loại khỏi báo cáo. Nhân sự vận hành tạo file **ops/order_exclusions_2026-12-15.csv** bản **v3** với một dòng **O104**, được phê duyệt trong **REV-2026-12-15-01**. Job kiểm tra và nạp file thành công vào **control.approved_exclusions** trước khi job tính doanh thu chạy.

**Yêu cầu:**

1. Tính **revenue_vnd** và **paid_order_count** theo quốc gia sau khi áp dụng đầy đủ điều kiện của SQL.
2. Vẽ hoặc liệt kê đường đi từ **OPS-204** đến **bi.revenue_dashboard**. Ở ranh giới thủ công, cần lưu những bằng chứng nào?
3. Nếu file ngoại lệ bất ngờ thành **v4** nhưng record phê duyệt vẫn trỏ **v3**, pipeline có nên tiếp tục? Giải thích theo cơ chế kiểm soát ở mục 4.
4. Nếu thay đổi công thức **amount_vnd** ở bước chuẩn hóa, hãy liệt kê các tài sản và kiểm thử downstream cần xem xét.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Câu 1.** Đơn O103 bị loại vì **CANCELLED**; O104 bị loại vì có trong **approved_exclusions**. Hai đơn còn lại đều thuộc **VN** nên đầu ra có một nhóm **(2026-12-15, VN)**, **revenue_vnd = 800.000** và **paid_order_count = 2**. Không có nhóm **SG** vì không còn hàng đủ điều kiện; không tự sinh một hàng doanh thu bằng 0 nếu truy vấn không quy định.

**Câu 2.** **OPS-204 → rà soát/phê duyệt REV-2026-12-15-01 → file CSV v3 → validate_and_load_exclusions → control.approved_exclusions → compute_daily_revenue → mart.daily_revenue → refresh_dashboard → bi.revenue_dashboard**. Cần mã ticket, người thực hiện/duyệt, thời điểm, ngày hiệu lực, phiên bản file, checksum, schema, số hàng và kết quả xác minh.

**Câu 3.** **Không**. v4 là artifact khác v3; chưa có bằng chứng v4 đã được duyệt. Bước nạp phải dừng hoặc từ chối phiên bản sai và cảnh báo, thay vì mặc định v4 hợp lệ.

**Câu 4.** Đi từ **normalize_orders** đến **stg.orders.amount_vnd**, **compute_daily_revenue**, **mart.daily_revenue.revenue_vnd** và **bi.revenue_dashboard**, đồng thời kiểm tra các nhánh downstream khác do catalog trả về. Kiểm thử đơn vị tiền, độ chính xác số học, tổng đối soát, regression và tác động lên các phân vùng cần backfill.

</details>

## 10. Ghi nhớ để vận dụng

Một lineage đáng tin cậy cần mô tả đủ **nguồn → phép biến đổi → đích**, bổ sung **phiên bản và lần chạy thực tế**, rồi nối tiếp cả các bước do **con người** thực hiện. Đồ thị dependency hỗ trợ trả lời “thay đổi này ảnh hưởng đến đâu”; lịch sử thực thi và bằng chứng phê duyệt giúp trả lời “vì sao kết quả cụ thể đã được tạo ra như vậy”. Trong kiến trúc lakehouse và hệ thống batch/streaming, nên thiết kế việc thu thập những metadata đó như một phần của pipeline và quy trình DataOps ngay từ đầu.
