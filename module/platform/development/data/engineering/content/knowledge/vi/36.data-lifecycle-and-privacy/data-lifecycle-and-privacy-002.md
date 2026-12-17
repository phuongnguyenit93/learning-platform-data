# Áp dụng giảm thiểu dữ liệu trong thiết kế thu thập và xử lý

## 1. Giảm thiểu dữ liệu là một quyết định kiến trúc

Trong một hệ thống Data Engineering, dữ liệu có thể đi qua ứng dụng nguồn, kết nối CDC, luồng sự kiện, tầng bronze của lakehouse, tác vụ Spark, mô hình dbt, warehouse, dashboard và hệ thống quan sát DataOps. Mỗi lần dữ liệu được nhân bản đều làm tăng số nơi lưu trữ, số người có thể truy cập và nguy cơ thông tin được giữ lâu hơn mục đích ban đầu.

**Giảm thiểu dữ liệu (data minimization)** là nguyên tắc chỉ thu thập, sử dụng và lưu dữ liệu **cần thiết, phù hợp, tương xứng với mục đích đã xác định**. Câu hỏi chính không phải “nguồn có những cột nào?” mà là **“đầu ra cụ thể cần thông tin gì, chi tiết đến đâu, trong bao lâu?”**. Một pipeline được xem là giảm thiểu tốt khi phạm vi dữ liệu ở mỗi bước được giải trình và kiểm soát, từ ingestion theo lô/thời gian thực đến biến đổi, kiểm tra chất lượng, catalog, lineage và vận hành.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân tích tính cần thiết của trường, bản ghi, độ chi tiết, thời gian lưu và phạm vi truy cập theo từng mục đích nghiệp vụ.
2. Thiết kế data contract, ingestion và bảng lakehouse/warehouse theo nguyên tắc chỉ nhận và công bố thông tin phù hợp.
3. Thực hiện giới hạn cột với Spark và dbt, đồng thời giữ tính đúng của việc đối soát, tổng hợp và xử lý dữ liệu đến muộn.
4. Bảo vệ cả log, vùng lỗi, cache, checkpoint, bản sao thử nghiệm và backup; thiết kế kiểm tra DataOps có thể xác minh.

## 2. Giảm thiểu ở năm chiều

| Chiều | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Thuộc tính** | Có cần trường này không? | Báo cáo doanh thu theo vùng không cần số điện thoại hay địa chỉ giao hàng. |
| **Bản ghi và phạm vi** | Cần những đối tượng, sự kiện, giai đoạn nào? | Chỉ xử lý giao dịch thuộc thị trường và thời kỳ báo cáo đã xác định. |
| **Độ chi tiết** | Cần độ chính xác nào? | Chỉ cần ngày nghiệp vụ thay vì timestamp đến mili giây; cần vùng thay vì GPS chính xác. |
| **Thời gian** | Cần giữ trong bao lâu tại từng lớp? | Khóa sự kiện chống trùng có thể có thời hạn ngắn hơn bảng thống kê tổng hợp. |
| **Lan truyền và tiếp cận** | Ai cần dữ liệu gốc, bản sao nào cần tồn tại? | Chỉ vùng đối soát có khóa nối đơn hàng; dashboard đọc bảng tổng hợp. |

Giảm thiểu không đồng nghĩa xóa tùy ý càng nhiều càng tốt. Nếu loại bỏ một khóa làm sai phép đối soát hoàn tiền, phá vỡ khả năng xử lý lỗi hoặc không đáp ứng nghĩa vụ lưu giữ hợp lệ, thiết kế đó chưa đúng. Giữ **phần tối thiểu phục vụ yêu cầu có thật**, tại **nơi phù hợp**, trong **thời gian phù hợp**.

### Phân biệt với các biện pháp bảo vệ khác

- **Giảm thiểu dữ liệu:** quyết định có cần lấy và giữ thông tin ngay từ đầu hay không.
- **Mã hóa và phân quyền:** bảo vệ dữ liệu đã được quyết định cần xử lý; một cột thừa dù được mã hóa vẫn là cột thừa.
- **Giả danh hóa (pseudonymization):** thay định danh trực tiếp bằng mã hoặc token để giảm khả năng liên hệ trực tiếp. Dữ liệu vẫn có thể liên kết hoặc nhận diện lại với thông tin bổ sung, nên không tự động được coi là ẩn danh.
- **Ẩn danh hóa:** chỉ có thể kết luận trên cơ sở đánh giá rủi ro nhận diện lại trong hoàn cảnh sử dụng. Xóa tên hoặc băm email không khóa không đủ để bảo đảm ẩn danh.
- **Giới hạn lưu giữ và xóa:** kết thúc vòng đời dữ liệu sau khi mục đích đã hoàn thành và các nghĩa vụ lưu trữ liên quan được giải quyết.

## 3. Xác định mục đích trước khi thiết kế schema

Giả sử một ứng dụng giao hàng phát sinh sự kiện đơn hàng. Nhóm Finance cần **doanh thu ròng VND và số đơn theo ngày, khu vực thương nhân**. Đội hỗ trợ khách hàng cần tra cứu liên hệ theo từng đơn. Data Engineering cần chống trùng và đối soát các sự kiện hoàn tiền. Ba mục đích này có tập dữ liệu tối thiểu khác nhau.

| Trường nguồn | Có cần trong báo cáo ngày/vùng? | Cách xử lý phù hợp |
|---|---|---|
| **order_id** | Không cần ở bảng tổng hợp; có thể cần trong bước đối soát | Giữ trong vùng xử lý hạn chế quyền, loại khỏi gold. |
| **customer_name** | Không | Không thu thập vào luồng báo cáo doanh thu. |
| **phone_number** | Không | Hệ thống giao hàng/hỗ trợ có thể xử lý riêng nếu có mục đích phù hợp. |
| **delivery_address**, **gps_lat**, **gps_lon** | Không | Không chuyển địa chỉ hay tọa độ chi tiết vào analytics; tạo mã vùng khi cần. |
| **merchant_region** | Có | Giữ mã vùng được chuẩn hóa. |
| **paid_at** | Có, nhưng chỉ cần ngày nghiệp vụ | Chuyển về ngày theo múi giờ đã thống nhất; không công bố timestamp nếu không cần. |
| **gross_amount_vnd**, **refund_amount_vnd** | Có trong khâu tính | Tính doanh thu ròng sau đối soát; chỉ công bố chỉ số cần dùng. |
| **device_id**, **ip_address** | Không | Không sao chép vào data product doanh thu. |
| **event_id** | Có thể cần để chống trùng | Chỉ dùng trong phạm vi/thời hạn cần chống trùng, loại khỏi bảng gold. |
| **order_status** | Có thể cần để chọn đơn hợp lệ | Lọc, kiểm chứng rồi không công bố nếu đầu ra không cần trạng thái. |

Việc một trường được xử lý tại ứng dụng nguồn để giao hàng **không đồng nghĩa** trường đó cần được nhân bản sang phân tích tài chính. Mục đích sử dụng quyết định tập trường, độ chi tiết và thời gian lưu giữ.

### Lập ma trận mục đích – dữ liệu – nơi xử lý

| Mục đích | Trường/độ chi tiết cần | Nơi xử lý | Quyết định vòng đời |
|---|---|---|---|
| Báo cáo doanh thu | Ngày, vùng, số đơn hợp lệ, doanh thu ròng | Gold/warehouse | Owner tài chính xác nhận nhu cầu lưu và lịch rà soát. |
| Đối soát hoàn tiền | Khóa nối đơn hàng được kiểm soát, số tiền, trạng thái | Vùng đối soát hạn chế quyền | Có thời hạn và ngoại lệ được phê duyệt theo nhu cầu đối soát/nghĩa vụ lưu trữ. |
| Chăm sóc khách hàng | Mã đơn, liên hệ cần thiết cho yêu cầu hỗ trợ | Hệ thống nghiệp vụ chuyên trách | Không nhân bản tự động sang analytics. |
| Giám sát pipeline | Mã job, số bản ghi, độ trễ, lỗi kỹ thuật | Hệ thống monitoring/DataOps | Không log payload người dùng nếu không cần. |

Một nhu cầu mới, ví dụ phân tích gian lận theo thiết bị, là **mục đích mới cần được đánh giá riêng**. Không lặng lẽ thêm device ID vào luồng doanh thu chỉ vì đã có sẵn trong ứng dụng.

## 4. Quy trình sáu bước để giảm thiểu ngay từ thiết kế

### Bước 1 – Định nghĩa đầu ra và tiêu chí chấp nhận

Phát biểu rõ người sử dụng, số liệu, mức chi tiết, chất lượng và thời điểm sẵn sàng. Ví dụ: “Finance cần tổng doanh thu ròng VND và số đơn hoàn tất theo **ngày tại Asia/Ho_Chi_Minh** và **merchant_region**, sẵn sàng trước 08:30”. Mục tiêu cụ thể giúp loại các cột không liên quan trước khi viết mã.

### Bước 2 – Phân loại và giải trình từng trường

Với mỗi trường, ghi **mục đích**, người phê duyệt, nguồn, mức nhạy cảm, nơi cần sử dụng, có cần lưu bền vững hay chỉ tính tạm thời, thời hạn và quyền truy cập. Kiểm tra cả dữ liệu định danh gián tiếp: mã đơn hàng, vị trí, thời gian, thiết bị hoặc tổ hợp trường tưởng chừng vô hại vẫn có thể liên kết một người.

Đặt bốn câu hỏi: Nếu bỏ trường thì điều gì hỏng? Có thể dùng độ chi tiết thấp hơn không? Có thể tính tại nguồn hoặc trong bộ nhớ thay vì lưu không? Bao giờ nhu cầu kết thúc?

### Bước 3 – Thu hẹp dữ liệu càng sớm càng phù hợp

Ưu tiên **projection/allowlist** ngay từ truy vấn nguồn, hợp đồng sự kiện hoặc connector ingestion. Với batch, nêu rõ cột và điều kiện lọc bản ghi; với stream, tạo event chuyên cho mục đích phân tích. Tránh để sự kiện có đủ tên, điện thoại, địa chỉ đi qua hàng đợi chỉ để sau đó loại ở gold.

Nếu CDC hoặc hệ thống nguồn buộc chuyển một bản ghi rộng, đó là ngoại lệ cần quản lý: cô lập vùng nhận, giới hạn quyền, mã hóa, đặt retention ngắn và loại bỏ các trường thừa ở bước đầu tiên có thể. Chỉ loại dữ liệu tại gold **không giải quyết** bản sao đầy đủ đã lưu lâu dài trong bronze.

### Bước 4 – Kiểm soát mọi bản sao và phép biến đổi

Vẽ dòng dữ liệu qua nguồn, topic, file tạm, staging, bronze, silver, gold, cache, checkpoint, dead-letter queue, notebook, log, backup và export downstream. Với từng điểm, xác định trường được ghi, người có quyền truy cập và cơ chế kết thúc vòng đời.

### Bước 5 – Kiểm thử cả dữ liệu không được phép xuất hiện

So sánh schema đầu ra với allowlist; cố tình thêm trường nhạy cảm vào bản ghi thử và xác nhận nó **không** lọt tới bảng, log hay vùng lỗi. Song song, kiểm tra tính đúng của chỉ số sau khi lọc cột, chuẩn hóa ngày, chống trùng và xử lý hoàn tiền.

### Bước 6 – Rà soát khi dữ liệu hoặc mục đích thay đổi

Thêm trường nguồn, đổi data product, chia sẻ với đối tác, mở môi trường mới, huấn luyện mô hình ML hoặc sửa retention đều có thể làm thay đổi đánh giá cần thiết. Gắn bước review với data contract, pull request, thay đổi pipeline, quyền truy cập và quá trình phê duyệt catalog.

## 5. Áp dụng trên batch, stream và từng lớp lakehouse

~~~mermaid
flowchart LR
    A["Nguồn đơn hàng"] --> B["Contract doanh thu: allowlist"]
    B --> C["Ingestion batch / stream"]
    C --> D["Vùng đối soát hạn chế quyền"]
    D --> E["Spark / dbt: làm sạch, tính toán"]
    E --> F["Gold: ngày, vùng, số đơn, doanh thu"]
    F --> G["Dashboard Finance"]
    C -.-> H["Giám sát kỹ thuật không lưu payload"]
    D -.-> I["Retention, lineage, catalog"]
    F -.-> I
~~~

### 5.1. Thu thập theo lô

Khi đọc cơ sở dữ liệu hoặc file nguồn, dùng danh sách cột tường minh thay cho **SELECT \***. Lọc khoảng thời gian và nghiệp vụ theo yêu cầu, nhưng phải tính đến bản ghi đến muộn, cập nhật và hoàn tiền. Vùng file tạm cần phân quyền và lịch thu dọn. Đối với môi trường thử nghiệm, dùng dữ liệu giả lập hoặc dữ liệu đã giảm thiểu; không mặc định sao chép production toàn bộ.

Ví dụ một truy vấn trích xuất sơ bộ cho khâu đối soát:

~~~sql
SELECT
    event_id,
    order_id,
    paid_at,
    merchant_region,
    gross_amount_vnd,
    refund_amount_vnd,
    order_status
FROM source_order_events
WHERE paid_at >= :window_start
  AND paid_at < :window_end
~~~

Khoảng thời gian và cú pháp tham số là **minh họa**; khi triển khai cần xử lý timezone, dữ liệu sửa lại/đến muộn và incremental watermark để không mất giao dịch. Truy vấn cố tình không lấy tên, số điện thoại, địa chỉ hay thiết bị.

### 5.2. Thu thập thời gian thực

Thay vì phát toàn bộ đối tượng người dùng lên một topic analytics, thiết kế sự kiện chuyên cho mục đích đã xác định:

~~~json
{
  "event_type": "order_finance_recorded",
  "event_id": "EVT-991",
  "event_time": "2026-12-15T11:30:00+07:00",
  "order_join_key": "tok_example_871",
  "merchant_region": "HCM",
  "gross_amount_vnd": 350000,
  "refund_amount_vnd": 50000,
  "order_status": "completed"
}
~~~

Đây là hợp đồng giả định. **order_join_key** là khóa nối được cấp bởi dịch vụ có kiểm soát để đối soát hoàn tiền, **không mặc nhiên là dữ liệu ẩn danh**. Nếu phép đối soát có thể thực hiện ở nguồn và chỉ xuất kết quả ròng thì không cần đưa khóa nối vào analytics. Trong mọi trường hợp, không thêm trường liên hệ hoặc GPS cho mục đích tính doanh thu.

Schema Registry/contract cần mô tả kiểu, đơn vị VND, múi giờ, phiên bản, trường bắt buộc, trường cho phép và cách xử lý thay đổi. Tương thích schema **không tự chứng minh** trường mới có mục đích phù hợp. Khi producer thêm trường, consumer cần tiếp tục chỉ lấy allowlist đã được duyệt.

**Chú ý với streaming:** retention ở topic, replay buffer, checkpoint, trạng thái chống trùng, dead-letter queue và tracing cũng là lưu dữ liệu. Thiết kế watermark, xử lý sự kiện đến muộn và TTL để cân bằng tính đúng với lượng thông tin cần giữ.

### 5.3. Ba lớp lakehouse

| Lớp | Cách giảm thiểu | Kiểm soát cần có |
|---|---|---|
| **Bronze hoặc restricted landing** | Nhận đúng trường cần cho ingestion, phục hồi/đối soát. Không giả định bronze phải giữ mọi trường nguồn. | Allowlist, quyền truy cập tối thiểu, retention và xử lý ngoại lệ rõ ràng. |
| **Silver** | Chuẩn hóa dữ liệu, loại chi tiết dư thừa, giữ khóa nối được bảo vệ khi còn cần, kiểm thử chất lượng. | Phân quyền vùng đối soát, lineage, kiểm tra tính toàn vẹn và chấm dứt lưu. |
| **Gold** | Chỉ công bố số liệu tổng hợp theo ngày/vùng, không mang theo định danh đơn hoặc khách hàng. | Schema contract, kiểm soát nhóm thống kê quá nhỏ và chính sách truy cập. |

Ngay cả dữ liệu tổng hợp cũng có thể tiết lộ thông tin nếu một nhóm chỉ có một giao dịch hoặc người dùng có kiến thức bên ngoài. Tùy bối cảnh cần gộp ngày/vùng, đặt ngưỡng công bố hoặc hạn chế người xem. Không có một ngưỡng “an toàn tuyệt đối” dùng được cho mọi dữ liệu.

## 6. Hiện thực với Spark và dbt

### 6.1. Spark: chỉ chọn trường cần trong DataFrame

Ví dụ sau giả định đầu vào **incoming_events** đã được cấp quyền và chuẩn hóa, mỗi **event_id** đại diện một đơn hợp lệ duy nhất; số tiền hoàn đã được ghi nhận tương ứng. Đây là ví dụ batch để thấy sự thu hẹp schema, không phải pipeline hoàn tiền hoàn chỉnh.

~~~python
from pyspark.sql import functions as F

minimal = incoming_events.select(
    "event_id",
    "event_time",
    "merchant_region",
    "gross_amount_vnd",
    "refund_amount_vnd",
)

deduplicated = minimal.dropDuplicates(["event_id"])

finance_rows = deduplicated.select(
    F.to_date(
        F.from_utc_timestamp("event_time", "Asia/Ho_Chi_Minh")
    ).alias("revenue_date"),
    F.col("merchant_region"),
    (
        F.col("gross_amount_vnd") - F.col("refund_amount_vnd")
    ).alias("net_revenue_vnd"),
)

daily = finance_rows.groupBy(
    "revenue_date", "merchant_region"
).agg(
    F.count("*").alias("order_count"),
    F.sum("net_revenue_vnd").alias("net_revenue_vnd"),
)

# Chỉ daily được ghi ra vùng phục vụ báo cáo.
~~~

Giả định thời gian: **event_time** là timestamp UTC được phân tích nhất quán; phải kiểm chứng lại cấu hình múi giờ phiên Spark và cách nguồn biểu diễn timestamp để tránh chuyển hai lần. Ở bài toán thực, việc khớp refund, cập nhật trạng thái, xử lý late event và tính số đơn cần được xác nhận riêng. Với Spark Structured Streaming, phép chống trùng có state; cần giới hạn phù hợp bằng watermark, checkpoint an toàn và kiểm thử dữ liệu đến muộn.

Điểm giảm thiểu quan trọng: **event_id** chỉ được sử dụng để chống trùng, không xuất hiện trong **daily**. Không dùng cách ghi mọi cột theo mặc định rồi hy vọng dashboard sẽ chỉ hiển thị cột phù hợp.

### 6.2. dbt: mart chỉ công bố mức chi tiết cần thiết

Giả sử model trung gian **int_orders_for_revenue** đã được phép xử lý và đã đối soát hoàn tiền, kiểm tra trạng thái đơn. Model gold:

~~~sql
-- models/marts/finance/fct_revenue_daily.sql
SELECT
    revenue_date,
    merchant_region,
    COUNT(*) AS order_count,
    SUM(net_revenue_vnd) AS net_revenue_vnd
FROM {{ ref('int_orders_for_revenue') }}
WHERE is_valid_revenue_order = TRUE
GROUP BY revenue_date, merchant_region
~~~

Đây là SQL minh họa, không thể thay cho định nghĩa doanh thu được Owner nghiệp vụ phê duyệt. dbt không tự bảo đảm giảm thiểu: phải quản lý cả upstream model, seed, snapshot, test-failure tables, query history, artifacts và preview environment.

Metadata trong model có thể ghi rõ mục đích và trách nhiệm:

~~~yaml
version: 2

models:
  - name: fct_revenue_daily
    description: "Doanh thu ròng và số đơn theo ngày, vùng."
    config:
      meta:
        purpose: finance_daily_reporting
        owner_group: finance-data-owners
        output_granularity: day_region
        data_minimization_reviewed: true
    columns:
      - name: revenue_date
        description: "Ngày nghiệp vụ tại Asia/Ho_Chi_Minh."
      - name: merchant_region
        description: "Mã vùng được chuẩn hóa."
      - name: order_count
        description: "Số đơn hợp lệ."
      - name: net_revenue_vnd
        description: "Doanh thu ròng, đơn vị VND."
~~~

Các khóa bên trong **meta** là quy ước tổ chức tự định nghĩa. Giá trị **data_minimization_reviewed: true** không tự động là bằng chứng tuân thủ; cần review thực tế, người duyệt, thời điểm và kiểm tra dữ liệu đã xuất bản.

### 6.3. Khóa nối, token và ranh giới truy cập

Đối soát hoàn tiền có thể cần khóa đơn hàng ổn định, nhưng bảng phục vụ dashboard thường không cần khóa ấy. Nếu sử dụng token để thay định danh, cần quản lý dịch vụ sinh token, khóa, vùng ánh xạ và người có quyền truy cập. **Không coi hash không khóa của email/số điện thoại là biện pháp ẩn danh** vì các giá trị có thể bị đoán hoặc liên kết với dữ liệu khác. Vùng đối soát hạn chế quyền có chính sách lưu riêng; chỉ xuất kết quả tổng hợp sau khi đối soát.

## 7. Những nơi dễ giữ dữ liệu ngoài ý muốn

| Thành phần | Rủi ro | Thiết kế đề xuất |
|---|---|---|
| **Log và tracing** | Ghi nguyên request, payload hoặc tham số chứa thông tin cá nhân | Ghi mã lỗi, số bản ghi, độ trễ và mã tương quan kỹ thuật; lọc giá trị nhạy cảm trước khi ghi. |
| **Dead-letter queue/quarantine** | Bản ghi lỗi có toàn bộ payload và tồn tại vô hạn | Giảm trường, hạn chế quyền, mã hóa, TTL và quy trình điều tra/xóa. |
| **Checkpoint, cache, replay** | Lưu trạng thái hoặc khóa liên kết lâu hơn mong muốn | Kiểm tra nội dung thực và retention, không chỉ dữ liệu trong bảng chính. |
| **Snapshot, time travel, backup** | Xóa bản hiện tại nhưng phiên bản cũ vẫn tồn tại | Định nghĩa dọn file và bản sao theo khả năng công nghệ, nghĩa vụ lưu giữ và kiểm chứng. |
| **Dev/test, notebook và mẫu debug** | Sao chép toàn bộ production vào máy hoặc dự án thử nghiệm | Dùng dữ liệu giả lập/tổng hợp hoặc mẫu đã được giảm thiểu và phê duyệt. |
| **Metadata, catalog và lineage** | Nhãn, giá trị mẫu hay truy vấn có thể chứa dữ liệu nhạy cảm | Lưu định danh kỹ thuật, loại dữ liệu, mô tả và thống kê an toàn; giới hạn quyền xem metadata cần thiết. |
| **Chia sẻ downstream** | Người nhận có bản sao nằm ngoài vòng đời ban đầu | Ràng buộc mục đích, tập trường, quyền, retention và ngừng chia sẻ theo thỏa thuận. |

### Giới hạn lưu giữ phải có cách thực thi

Mỗi lớp cần xác định **điểm bắt đầu tính thời hạn**, **điều kiện hết hạn**, **trách nhiệm phê duyệt**, **phương thức xóa** và **bằng chứng kiểm tra**. Ví dụ giả định có thể chọn quarantine tối đa **7 ngày**, dữ liệu chống trùng **30 ngày**, bảng tổng hợp có thời hạn dài hơn theo nhu cầu Finance. Đây là số liệu minh họa, **không phải khuyến nghị pháp lý hay thời hạn mặc định**; thời hạn thực tế phải theo mục đích, nghĩa vụ lưu giữ và yêu cầu áp dụng của tổ chức.

Trong lakehouse, lệnh xóa logic có thể không xóa ngay dữ liệu khỏi file vật lý, snapshot hoặc backup. Cần phối hợp cơ chế retention/time travel của table format, dọn file, backup và quy trình khôi phục. Không bật dọn xóa trước khi kiểm tra ảnh hưởng tới replay, kiểm toán, cập nhật đến muộn hoặc xử lý sự cố.

Với yêu cầu xóa/hạn chế xử lý, lineage giúp **tìm nơi dữ liệu có thể đã đi qua**, còn hệ thống xử lý phải có kế hoạch thực thi và kiểm chứng riêng. Cần xác định phạm vi hệ thống, các bản sao, các ngoại lệ lưu giữ hợp lệ và khả năng sửa dữ liệu suy ra. Lineage không tự xóa dữ liệu thay cho pipeline.

## 8. Kiểm soát tự động và vận hành DataOps

Giảm thiểu phải được kiểm chứng tại thời điểm triển khai và tiếp tục quan sát:

1. **Data contract có allowlist:** chỉ các trường được duyệt mới được nạp và công bố. Schema evolution không tự động cho phép sao chép trường mới.
2. **Kiểm thử schema trong CI/CD:** so sánh schema thực tế với danh sách cho phép, báo lỗi khi có cột ngoài phạm vi.
3. **Kiểm thử âm tính:** producer thử bổ sung **customer_email**; xác minh trường không vào gold, bản export, log hoặc DLQ. Kiểm tra tên cột chỉ hỗ trợ, cần xét cả JSON/struct và nội dung thực.
4. **Kiểm thử chất lượng dữ liệu:** đối chiếu số đơn/doanh thu trước và sau phép chiếu; thử trùng bản ghi, đơn hoàn tiền, thay đổi trạng thái và ranh giới múi giờ.
5. **Kiểm soát retention:** giám sát dữ liệu quá hạn ở bảng, quarantine, checkpoint, snapshot; quản lý ngoại lệ có thời hạn.
6. **Catalog và lineage:** công bố mục đích, phân loại, Owner, TTL, phạm vi truy cập và nguồn/đích; phát hiện data product sử dụng lại ngoài mục đích đã duyệt.
7. **Review khi có thay đổi:** yêu cầu người phụ trách dữ liệu phê duyệt khi thêm trường, mở quyền, đổi nguồn, thay đổi độ chi tiết hoặc thời hạn lưu.

Ví dụ kiểm thử schema bằng mã giả:

~~~python
allowed_columns = {
    "revenue_date",
    "merchant_region",
    "order_count",
    "net_revenue_vnd",
}

actual_columns = set(read_output_schema("gold.revenue_daily"))
unexpected_columns = actual_columns - allowed_columns

assert not unexpected_columns, (
    f"Schema có trường ngoài phạm vi: {sorted(unexpected_columns)}"
)
~~~

**read_output_schema** là hàm minh họa, cần thay bằng thao tác đọc schema thực tế từ warehouse/catalog. Kiểm thử trên bảng gold không thay thế việc kiểm tra tất cả lớp trung gian, log, bản sao hoặc quyền truy cập.

### Đo lường hiệu quả mà không đánh đồng với tuân thủ

| Chỉ số | Điều chỉ số thể hiện | Giới hạn |
|---|---|---|
| Số trường nguồn và số trường đầu ra | Mức thu hẹp schema | Một cột JSON vẫn có thể chứa nhiều dữ liệu nhạy cảm. |
| Tỷ lệ tài sản có mục đích và TTL được xác nhận | Độ phủ quản trị | Có metadata không chắc metadata đúng. |
| Số lần schema drift bị chặn | Hiệu lực hàng rào thay đổi | Cần phân tích nguyên nhân và xử lý trường hợp hợp lệ. |
| Số tập dữ liệu quá hạn lưu | Rủi ro kéo dài vòng đời | Phải tính cả log, checkpoint, snapshot và bản sao. |
| Số phát hiện dữ liệu ngoài phạm vi | Việc pipeline đi chệch hợp đồng | Không đưa giá trị cá nhân phát hiện được vào chính báo cáo vi phạm. |

Ví dụ minh họa về dung lượng: nếu có **2 triệu sự kiện/ngày**, payload gốc trung bình **12 KB** và payload cho analytics chỉ **1,2 KB**, lượng dữ liệu thô giảm từ **24 GB/ngày** xuống **2,4 GB/ngày**, tương ứng **90%** theo đơn vị thập phân, chưa tính nén và overhead. Tiết kiệm dung lượng có ích nhưng **không đủ chứng minh** việc xử lý phù hợp mục đích.

## 9. Sai lầm phổ biến và cách khắc phục

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Nạp nguyên bảng vào bronze, chỉ bỏ dữ liệu cá nhân ở gold | Bronze và các bản sao tiếp tục chứa dữ liệu ngoài mục đích | Giới hạn cột ở nguồn/ingestion; cô lập dữ liệu bắt buộc phải nhận tạm thời. |
| Dùng SELECT * xuyên nhiều pipeline | Trường mới tự đi vào downstream khi upstream đổi schema | Dùng allowlist, contract và kiểm thử schema drift. |
| Mã hóa mọi cột nhưng vẫn sao chép tất cả | Mã hóa không trả lời câu hỏi có cần trường đó không | Loại cột không phục vụ mục đích trước khi lưu. |
| Hash email/số điện thoại không khóa và gọi là “ẩn danh” | Có thể suy đoán hoặc liên kết lại | Không lấy trường nếu không cần; nếu cần nối, dùng cơ chế token có quản lý và hạn chế quyền. |
| Dùng một dataset cho tài chính, marketing, hỗ trợ, ML | Trộn mục đích và tăng người có thể truy cập | Chia data product theo mục đích và quyền hạn phù hợp. |
| Chỉ đặt TTL bảng chính | DLQ, backup và checkpoint vẫn chứa dữ liệu cũ | Lập danh mục toàn bộ nơi dữ liệu tồn tại và cơ chế dọn/xác minh. |
| Cho rằng số liệu tổng hợp luôn vô hại | Nhóm thống kê quá nhỏ vẫn có nguy cơ suy luận | Gộp nhóm, hạn chế công bố hoặc áp dụng kiểm soát theo rủi ro. |
| Xóa khóa đối soát quá sớm | Tính sai hoàn tiền hoặc không xử lý được sự kiện trễ | Giữ tối thiểu trong vùng hạn chế và dừng lưu khi hết nhu cầu hợp lệ. |

## 10. Bài thực hành: thiết kế luồng doanh thu theo nguyên tắc giảm thiểu

**Bối cảnh giả định:** Finance cần tổng doanh thu ròng VND và số đơn hoàn tất theo **ngày tại Asia/Ho_Chi_Minh** và **merchant_region**. Data Engineering sử dụng Spark để xử lý sự kiện, đối soát hoàn tiền và dbt để công bố **gold.revenue_daily**. Danh sách trường nguồn:

~~~text
event_id, order_id, customer_name, phone_number,
delivery_address, gps_lat, gps_lon, device_id,
merchant_region, paid_at, gross_amount_vnd,
refund_amount_vnd, order_status
~~~

Giả định: hoàn tiền được ghép với đơn bằng **order_id**; đầu ra không cần tra cứu cá nhân; hệ thống giao hàng quản lý thông tin liên hệ riêng; chưa có thời hạn lưu được phê duyệt cho vùng đối soát.

**Yêu cầu tự giải:**

1. Vẽ đường đi từ nguồn → ingestion → vùng đối soát hạn chế quyền → gold. Liệt kê từng trường nên giữ tại mỗi điểm và lý do.
2. Đề xuất data contract của bảng gold; giải thích vì sao tên, số điện thoại, vị trí, **order_id** và **event_id** không nên xuất hiện ở đó.
3. Nêu hai tình huống giảm cột sai cách có thể làm sai doanh thu, cùng cách kiểm thử để phát hiện.
4. Nêu ba biện pháp DataOps bảo đảm khi nguồn thêm **customer_email**, trường này không đi vào sản phẩm doanh thu.
5. Trước khi chọn TTL cho vùng đối soát, cần hỏi những câu nào về hoàn tiền, sự kiện trễ, nghĩa vụ lưu giữ, backup và quyền phê duyệt?

### Gợi ý tự đối chiếu

Ở nguồn, thông tin liên hệ có thể cần cho giao hàng nhưng không thuộc mục đích doanh thu. Ingestion cho Finance chỉ nhận khóa chống trùng, khóa đối soát, ngày/giờ, vùng, số tiền và trạng thái cần thiết. Vùng đối soát hạn chế quyền giữ khóa nối khi còn cần. Gold chỉ cần **revenue_date, merchant_region, order_count, net_revenue_vnd**.

Nếu xóa **order_id** trước khi ghép hoàn tiền, số liệu ròng có thể sai. Nếu xác định ngày theo UTC thay vì giờ Việt Nam, giao dịch sát nửa đêm có thể bị tính sang kỳ khác. Dùng dữ liệu kiểm thử có refund, duplicate, late event và timestamp gần ranh giới ngày để xác minh. Ba biện pháp DataOps khả thi là **schema allowlist** ở ingestion, **kiểm tra schema** tại CI/CD và **kiểm thử âm tính** với trường mới trong cả bảng, log và vùng lỗi.

TTL phải dựa trên thời gian đối soát thực tế, mức trễ của sự kiện, nhu cầu replay/khôi phục, nghĩa vụ lưu giữ, khả năng xóa snapshot/backup và người có thẩm quyền phê duyệt. Không tự chọn thời hạn chỉ vì hệ thống hỗ trợ cấu hình số ngày.

## 11. Checklist triển khai

- [ ] Mỗi pipeline và dataset có **mục đích, người sở hữu, phạm vi sử dụng** xác định.
- [ ] Mỗi trường, bản ghi, độ chi tiết và thời gian lưu đều có **lý do cần thiết**.
- [ ] Đã giới hạn dữ liệu ở nguồn hoặc bước ingestion sớm nhất có thể.
- [ ] Contract phân biệt vùng xử lý cần khóa nối và vùng công bố chỉ cần tổng hợp.
- [ ] Batch, stream, Spark, dbt và schema evolution không tự mang theo trường ngoài phạm vi.
- [ ] Log, DLQ, cache, checkpoint, bản sao thử nghiệm, snapshot và backup đều có kiểm soát riêng.
- [ ] Chất lượng số liệu vẫn đúng với trường hợp trùng, hoàn tiền, dữ liệu trễ và múi giờ.
- [ ] Catalog và lineage thể hiện mục đích, phân loại, Owner, TTL, nguồn và đầu ra.
- [ ] CI/CD có kiểm thử schema, trường không được phép và giám sát retention.
- [ ] Khi mục đích hoặc kiến trúc thay đổi, quy trình có **bước đánh giá lại**.

**Điểm cốt lõi:** giảm thiểu dữ liệu là một chuỗi quyết định xuyên suốt vòng đời, bắt đầu từ mục đích sử dụng, được thực thi tại từng ranh giới xử lý và được chứng minh bằng hợp đồng, kiểm thử và DataOps. Một pipeline tốt cung cấp **đủ dữ liệu để trả lời đúng câu hỏi** trong khi hạn chế thông tin không phục vụ câu hỏi ấy.
