# Thiết kế data mart, bảng tổng hợp và dataset phục vụ phân tích

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **data warehouse/lakehouse**, **data mart**, **bảng fact/dimension**, **bảng tổng hợp (aggregate)** và **dataset hoặc semantic model** mà công cụ BI/ứng dụng phân tích trực tiếp sử dụng.
2. Đi từ câu hỏi nghiệp vụ đến **grain**, khóa, quan hệ, thước đo, chiều phân tích và ngữ nghĩa thời gian trước khi viết SQL.
3. Thiết kế mô hình **star schema** và các bảng tổng hợp có thể đối soát, tránh đếm trùng khi JOIN và cộng sai các chỉ số không có tính cộng.
4. Xây ví dụ phục vụ phân tích bằng **SQL/dbt** trên các bảng Silver–Gold của lakehouse, kèm kiểm thử chất lượng và hợp đồng dữ liệu.
5. Lựa chọn cách materialize, làm mới và phát hành dataset theo mức độ trễ, khối lượng, chi phí, quyền truy cập và cách BI đọc dữ liệu.
6. Thiết kế cơ chế vận hành DataOps để phát hiện dữ liệu đến muộn, cập nhật CDC, thay đổi schema và tác động đến người tiêu dùng.

Trong **Data Engineering**, dữ liệu đi từ nguồn/CDC và batch ingestion qua Bronze, Spark hoặc SQL biến đổi thành Silver, rồi được chuẩn bị cho báo cáo, khám phá và tự phục vụ phân tích. Không phải mọi bảng Silver đều nên đưa thẳng cho BI: dữ liệu có thể đang ở grain nghiệp vụ quá chi tiết, có khóa kỹ thuật, giữ nhiều phiên bản cập nhật và chưa có định nghĩa thống nhất cho “đơn hàng”, “khách mua” hay “doanh số”. Bài học này tập trung vào **lớp cung cấp dữ liệu**: tổ chức data mart, thiết kế bảng Gold và xuất bản dataset có ngữ nghĩa, chất lượng và quyền truy cập rõ ràng.

> Các bảng, trạng thái đơn, số tiền và mẫu SQL/YAML dưới đây là **ví dụ giả định**. Cú pháp tạo bảng, xử lý SCD2, `MERGE`, materialization và các loại test khác nhau theo Spark SQL, dbt adapter, warehouse và định dạng lakehouse. Nội dung trình bày cách thiết kế, không ngầm coi mọi đoạn mã đều chạy nguyên xi trên mọi nền tảng.

## 1. Từ dữ liệu có sẵn đến sản phẩm phân tích

### 1.1. Phân biệt các lớp

| Thành phần | Vai trò | Ví dụ trong hệ thống bán hàng |
| --- | --- | --- |
| **Bronze / raw zone** | Giữ dữ liệu gần nguồn, metadata ingest, CDC events và khả năng truy vết | `bronze.order_events`, `bronze.product_changes` |
| **Silver / curated layer** | Chuẩn hóa kiểu, khóa, dedup, xử lý lỗi, đưa về dữ liệu nghiệp vụ nhất quán | `silver.orders`, `silver.order_items`, `silver.products_history` |
| **Data warehouse / lakehouse** | Nền tảng lưu trữ, tính toán, quản trị và truy vấn dữ liệu phân tích | Bảng Silver/Gold trong lakehouse hoặc warehouse |
| **Data mart** | Tập mô hình theo **miền nghiệp vụ/nhóm nhu cầu sử dụng**, có chủ sở hữu và định nghĩa thống nhất | Mart `sales` gồm fact, dim, aggregate và dataset cho kinh doanh |
| **Fact table** | Ghi sự kiện/đo lường ở một **grain đã công bố** | Mỗi dòng là một dòng hàng đã bán |
| **Dimension table** | Thuộc tính để nhóm/lọc/diễn giải fact | Sản phẩm, cửa hàng, ngày, khách hàng, kênh |
| **Aggregate table** | Tiền tính chỉ số theo một grain cao hơn để giảm khối lượng truy vấn | Doanh số theo ngày và danh mục |
| **Serving dataset / semantic model** | Hợp đồng đọc cho BI, notebook, ứng dụng: metric, filter, quyền, độ mới | `sales_daily_v1` có chỉ số/doanh thu được mô tả rõ |

**Data mart** không đồng nghĩa một bảng tổng hợp, và **dataset** cũng không đồng nghĩa bản sao toàn bộ mart. Một mart có thể có nhiều fact, dimension, bảng aggregate và nhiều dataset riêng cho từng nhóm consumer. Dataset có thể là view SQL, bảng vật lý, materialized view, semantic layer hoặc mô hình do BI quản lý, nhưng luôn cần **ngữ nghĩa và ranh giới ổn định**.

### 1.2. Sơ đồ triển khai tham khảo

~~~mermaid
flowchart LR
    A["Nguồn Orders / Products<br/>CDC + batch"] --> B["Bronze<br/>lịch sử ingest"]
    B --> C["Silver<br/>chuẩn hóa + dedup"]
    C --> D["Gold sales mart<br/>fact_order_items"]
    C --> E["Gold sales mart<br/>dim_product / dim_customer"]
    D --> F["agg_daily_category_sales"]
    E -.-> F
    D --> G["agg_daily_sales"]
    F --> H["Serving datasets<br/>BI / SQL / API"]
    G --> H
    I["Data contract + catalog<br/>lineage + tests + IAM"] -.-> D
    I -.-> F
    I -.-> H
~~~

Một mô hình khác cũng hợp lệ: các fact/dimension là bảng Gold, còn aggregate và serving dataset là view/semantic layer trên Gold. Tên lớp không quan trọng bằng **định nghĩa grain, quyền truy cập, khả năng tái tính và bảo đảm chất lượng**.

## 2. Bắt đầu từ câu hỏi và quyết định của người dùng

Trước khi quyết định số lượng bảng, phỏng vấn người tiêu dùng dữ liệu:

| Câu hỏi cần hỏi | Vì sao quan trọng? | Ví dụ câu trả lời |
| --- | --- | --- |
| Người dùng cần quyết định gì? | Chọn đúng mục tiêu của mart | Theo dõi doanh số theo ngày/danh mục để điều chỉnh khuyến mãi |
| Chỉ số nào và định nghĩa chính xác ra sao? | Tránh cùng tên nhưng khác công thức | “Giá trị bán sau giảm giá, trước hoàn tiền” |
| Cần xem theo chiều nào? | Quyết định dimension và mức tổng hợp | Ngày Việt Nam, danh mục khi bán, cửa hàng, kênh |
| Cần phân tích sâu đến đâu? | Quyết định grain của fact | Từ doanh số theo ngày drill-down về dòng hàng |
| Khi nào dữ liệu phải sẵn sàng? | Thiết kế SLA/SLO và materialization | Báo cáo ngày D có trước 08:00 ngày D+1 |
| Lịch sử có cần phản ánh thuộc tính cũ không? | Quyết định SCD và thời điểm join | Xem danh mục sản phẩm **tại lúc bán** |
| Ai được xem dữ liệu gì? | Thiết kế dataset, row/column access | Nhà quản lý vùng chỉ xem cửa hàng thuộc vùng |
| Có thể chấp nhận dữ liệu cập nhật lại không? | Quyết định xử lý CDC/late event | Chấp nhận correction trong 7 ngày, có version |

**Danh sách câu hỏi nghiệp vụ minh họa:** “Ngày 15/12 có bao nhiêu đơn đủ điều kiện?”, “Nhóm sản phẩm nào đóng góp nhiều nhất?”, “Số khách mua thực sự là bao nhiêu?”, “Giá trị đơn trung bình tính trên những đơn nào?”. Nếu không trả lời được bằng định nghĩa kiểm chứng, dashboard có thể hiển thị con số trông hợp lý nhưng không dùng được.

### 2.1. Viết hợp đồng metric trước khi xây bảng

| Metric | Công thức và phạm vi trong ví dụ | Grain báo cáo | Cần lưu ý |
| --- | --- | --- | --- |
| `gross_sales_vnd` | Tổng giá trị dòng hàng trước giảm giá của đơn hợp lệ | Có thể cộng theo dòng hàng | Chưa trừ discount, hoàn tiền |
| `discount_amount_vnd` | Tổng chiết khấu gắn với dòng hàng hợp lệ | Có thể cộng theo dòng hàng | Chiết khấu cấp đơn phải phân bổ nhất quán nếu cần báo theo sản phẩm |
| `booked_net_sales_vnd` | Gross − discount, **trước hoàn tiền** | Có thể cộng theo dòng hàng | Không mặc định là doanh thu kế toán |
| `sold_quantity` | Tổng số lượng sản phẩm ở các dòng được tính | Có thể cộng nếu cùng đơn vị | Không cộng các đơn vị đo khác nhau một cách mù quáng |
| `paid_order_count` | Số `order_id` phân biệt trong tập đơn hợp lệ | Không cộng ngang mọi nhóm sản phẩm | Một đơn có thể chứa nhiều danh mục |
| `unique_buyer_count` | Số `customer_id` phân biệt trong phạm vi đã chọn | Không cộng qua danh mục/thời gian | Một khách có thể mua nhiều lần |
| `average_order_value_vnd` | `booked_net_sales_vnd / paid_order_count` | Tính lại sau tổng hợp | Không lấy trung bình đơn giản các AOV nhóm |

Ở ví dụ này, “đơn hợp lệ” là đơn có trạng thái `PAID` hoặc `COMPLETED` tại snapshot đang xét; đơn `CANCELLED` không tham gia metric. Chính sách thực tế về hủy, hoàn tiền, thuế, phí vận chuyển và ghi nhận doanh thu phải được **business owner** quyết định và ghi vào contract. Không nên tự chọn cách tính chỉ dựa trên tên cột của nguồn.

## 3. Chọn grain trước khi chọn khóa và phép tổng hợp

**Grain** là câu trả lời cho câu hỏi: *một dòng biểu diễn chính xác một điều gì?* Nó quyết định phép JOIN, phép COUNT, tính duy nhất và khả năng drill-down.

### 3.1. Bốn grain phổ biến trong mart bán hàng

| Bảng | Một dòng biểu diễn | Khóa logic gợi ý |
| --- | --- | --- |
| `fact_order_items` | **Một dòng hàng** của một đơn đủ điều kiện tại phiên bản snapshot được phục vụ | `order_item_id` |
| `fact_orders` | **Một đơn hàng** với thuộc tính/metric ở cấp đơn | `order_id` |
| `agg_daily_category_sales` | Một **ngày nghiệp vụ × danh mục tại lúc bán** | `business_date, category_id_at_sale` |
| `agg_daily_sales` | Một **ngày nghiệp vụ** trên toàn phạm vi cửa hàng/kênh của mart | `business_date` |

**Không thể JOIN fact_orders với fact_order_items rồi `SUM(order_total)` tùy ý:** mỗi đơn bị nhân thành số dòng hàng. Nếu một đơn có hai item, `order_total` lặp hai lần sau join. Hãy dùng metric đúng grain hoặc tổng hợp từng nhánh trước khi kết hợp.

### 3.2. Ví dụ fanout khi JOIN

Giả sử đơn O101 có hai dòng, giá trị sau giảm lần lượt 360.000 và 300.000 VND. Bảng `fact_orders` có đúng một dòng `order_total_vnd = 660.000`. JOIN `fact_orders` với `fact_order_items` tạo hai dòng:

| order_id | order_total_vnd | item_id | item_net_vnd |
| --- | ---: | --- | ---: |
| O101 | 660.000 | I1 | 360.000 |
| O101 | 660.000 | I2 | 300.000 |

Nếu `SUM(order_total_vnd)` trên kết quả JOIN sẽ ra **1.320.000**, sai gấp đôi. Trong khi `SUM(item_net_vnd)` ra **660.000**, đúng vì metric này thuộc grain dòng hàng.

### 3.3. Phân loại thước đo theo tính cộng

- **Additive:** có thể cộng theo các chiều phù hợp, chẳng hạn giá trị bán của dòng hàng theo danh mục/ngày/cửa hàng khi không đếm trùng giao dịch.
- **Semi-additive:** chỉ cộng theo một số chiều, ví dụ số dư tồn kho tại cuối ngày có thể cộng theo cửa hàng nhưng **không cộng tồn kho ngày 1 với ngày 2** để nói tổng tồn kho.
- **Non-additive:** tỷ lệ chuyển đổi, AOV, distinct customer/order count qua các tập giao nhau; phải tính lại từ tử số/mẫu số hoặc tập khóa đúng grain.

Khi thiết kế aggregate, nên lưu **thành phần có tính cộng** (gross, discount, net, quantity, có thể có numerator/denominator) để semantic layer tính tỷ lệ theo phạm vi chọn. Với distinct count, không thể cộng các số đếm theo nhóm khi thành viên xuất hiện trong nhiều nhóm; muốn roll-up chính xác phải quay về dữ liệu có khóa gốc, tập hợp đã xây đúng hoặc dùng cấu trúc ước lượng có kiểm soát và ghi rõ sai số.

## 4. Thiết kế star schema và dimension nhất quán

### 4.1. Fact và dimension

Mart bán hàng có thể dùng mô hình hình sao:

~~~mermaid
erDiagram
    DIM_PRODUCT ||--o{ FACT_ORDER_ITEMS : "product_sk"
    DIM_CUSTOMER ||--o{ FACT_ORDER_ITEMS : "customer_sk"
    DIM_DATE ||--o{ FACT_ORDER_ITEMS : "business_date_key"
    DIM_STORE ||--o{ FACT_ORDER_ITEMS : "store_sk"
    FACT_ORDER_ITEMS {
      string order_item_id PK
      string order_id
      string product_sk FK
      string customer_sk FK
      string store_sk FK
      int business_date_key FK
      int quantity
      decimal gross_amount_vnd
      decimal discount_amount_vnd
      decimal booked_net_sales_vnd
    }
    DIM_PRODUCT {
      string product_sk PK
      string product_id
      string category_id
      timestamp valid_from_utc
      timestamp valid_to_utc
    }
    DIM_CUSTOMER {
      string customer_sk PK
      string customer_id
      string segment_at_sale
    }
    DIM_DATE {
      int business_date_key PK
      date business_date
      int month_number
    }
    DIM_STORE {
      string store_sk PK
      string store_id
      string region_id
    }
~~~

Đây là mô hình ý tưởng. Không nhất thiết mọi mart phải có cả bốn dimension: một `DATE` có thể lưu trực tiếp ở fact; các bảng nhỏ có thể dùng thông tin ít chuẩn hóa hơn để giảm JOIN. Nhưng phải giữ định nghĩa nhất quán khi nhiều fact/dataset dùng chung cùng một chiều.

**Conformed dimensions** là các chiều có khóa và định nghĩa dùng chung giữa nhiều mart; ví dụ cùng một `store_id`, mã vùng và quy tắc thời gian hiệu lực để so sánh bán hàng với tồn kho. Nếu mỗi team tự đặt vùng “Miền Nam” theo tiêu chí khác nhau, việc JOIN/reporting xuyên mart sẽ gây sai lệch dù cả hai pipeline đều chạy thành công.

### 4.2. Khóa tự nhiên và khóa thay thế

| Loại | Ví dụ | Công dụng |
| --- | --- | --- |
| Natural/business key | `product_id = P-A` | Nhận diện sản phẩm ở nguồn và nối các sự kiện |
| Surrogate key | `product_sk = P-A-v2` | Nhận diện **một phiên bản thuộc tính** của sản phẩm trong dimension lịch sử |
| Fact unique key | `order_item_id = I-1` | Chống trùng tại grain dòng hàng |
| Compound aggregate key | `business_date + category_id_at_sale` | Chứng minh duy nhất mỗi nhóm/ngày |

Surrogate key đặc biệt hữu ích khi thuộc tính sản phẩm thay đổi theo thời gian. Không được JOIN fact vào dimension SCD2 chỉ bằng `product_id` nếu dimension có nhiều dòng lịch sử: một fact có thể khớp nhiều dòng và bị nhân số tiền.

### 4.3. SCD Type 1 và SCD Type 2

- **SCD Type 1:** ghi đè thuộc tính cũ. Phù hợp khi chỉ cần thông tin hiện tại hoặc sửa lỗi thuộc tính mà không giữ lịch sử.
- **SCD Type 2 (SCD2):** tạo phiên bản mới với khoảng hiệu lực `[valid_from_utc, valid_to_utc)`, giữ phiên bản trước. Phù hợp khi báo cáo cần danh mục/vùng/segment **tại thời điểm giao dịch**.

Trong một **ví dụ SCD2 độc lập** với bộ số liệu bán hàng ở Mục 5, sản phẩm P-X được chuyển danh mục từ `DEV` sang `HOME` vào 12/12/2026 00:00 UTC:

| product_sk | product_id | category_id | valid_from_utc | valid_to_utc |
| --- | --- | --- | --- | --- |
| PX-v1 | P-X | DEV | 2026-01-01 00:00 | 2026-12-12 00:00 |
| PX-v2 | P-X | HOME | 2026-12-12 00:00 | NULL |

Một đơn mua P-X ngày 10/12 dùng `PX-v1`, còn đơn ngày 15/12 dùng `PX-v2`, nếu metric được định nghĩa “theo danh mục tại lúc bán”. Một dashboard khác có thể muốn **phân loại hiện tại** cho toàn bộ doanh số lịch sử; đó là **metric/dataset ngữ nghĩa khác**, cần ghi tên và đường JOIN khác. Không được thay ngữ nghĩa âm thầm khi cập nhật dimension.

### 4.4. Lookup SCD2 phải tránh chồng lấn

Với timestamp `ordered_at_utc`, tìm phiên bản hợp lệ:

~~~sql
-- SQL minh họa: sử dụng điều kiện khoảng hiệu lực nửa mở.
SELECT
    i.order_item_id,
    d.product_sk,
    d.category_id
FROM silver.order_items AS i
JOIN silver.orders AS o
  ON o.order_id = i.order_id
LEFT JOIN gold.dim_product_scd2 AS d
  ON d.product_id = i.product_id
 AND o.ordered_at_utc >= d.valid_from_utc
 AND (o.ordered_at_utc < d.valid_to_utc OR d.valid_to_utc IS NULL);
~~~

Trước khi phục vụ, test mỗi `product_id` **không có khoảng hiệu lực chồng nhau** và mỗi fact khớp **tối đa một** phiên bản. Nếu không có phiên bản phù hợp, đưa vào danh sách lỗi/unknown dimension theo policy; không chọn đại một phiên bản. Nếu dimension đến muộn hoặc được sửa ngược lịch sử, cần kế hoạch cập nhật fact/aggregate có kiểm soát.

## 5. Tình huống số liệu xuyên suốt: doanh số ngày 15/12

Để thực hành, ta xét các đơn có `business_date = 2026-12-15` theo **Asia/Ho_Chi_Minh**, đã chuẩn hóa thành Silver. Một dòng `order_items` là một sản phẩm trong đơn. Các dòng sau là giả định:

| order_id | status | customer_id | item_id | product_id | category_at_sale | quantity | gross VND | discount VND | net VND |
| --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| O101 | PAID | C01 | I1 | P-A | DEV | 2 | 400.000 | 40.000 | 360.000 |
| O101 | PAID | C01 | I2 | P-B | ACC | 1 | 300.000 | 0 | 300.000 |
| O102 | COMPLETED | C02 | I3 | P-A | DEV | 1 | 200.000 | 20.000 | 180.000 |
| O103 | CANCELLED | C03 | I4 | P-B | ACC | 1 | 500.000 | 0 | 500.000 |
| O104 | PAID | C01 | I5 | P-B | ACC | 1 | 100.000 | 10.000 | 90.000 |

**Quy ước quan trọng:** loại đơn `CANCELLED` O103 ra khỏi **booked sales** của ví dụ, không coi 500.000 VND là doanh số. Chưa có thuế, vận chuyển, hoàn tiền, đổi trả hay đơn vị tiền tệ khác trong bộ dữ liệu. Bản ghi giữ trạng thái của snapshot được kiểm chứng; thay đổi trạng thái về sau có thể dẫn đến bản sửa kết quả lịch sử.

Tập hợp dòng hợp lệ: I1, I2, I3, I5. Kết quả tính được:

| Metric | Kết quả | Cách tính |
| --- | ---: | --- |
| Gross sales hợp lệ | **1.000.000 VND** | 400.000 + 300.000 + 200.000 + 100.000 |
| Discount | **70.000 VND** | 40.000 + 0 + 20.000 + 10.000 |
| Booked net sales | **930.000 VND** | 1.000.000 − 70.000 |
| Sold quantity | **5 sản phẩm** | 2 + 1 + 1 + 1 |
| Paid/completed orders | **3 đơn** | O101, O102, O104 |
| Unique buyers | **2 khách** | C01, C02 |
| Average order value | **310.000 VND/đơn** | 930.000 / 3 |

### 5.1. Bảng tổng hợp theo danh mục

| Ngày | Danh mục | Gross VND | Discount VND | Booked net VND | Units | Distinct orders | Distinct buyers |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 15/12 | DEV | 600.000 | 60.000 | **540.000** | 3 | 2 | 2 |
| 15/12 | ACC | 400.000 | 10.000 | **390.000** | 2 | 2 | 1 |
| **Tổng cộng đúng** | | **1.000.000** | **70.000** | **930.000** | **5** | **3** | **2** |

**Bẫy rất quan trọng:** cộng hai ô `Distinct orders` cho DEV và ACC sẽ ra 2 + 2 = **4**, trong khi toàn mart chỉ có **3 đơn**. O101 chứa cả hai danh mục nên được tính ở mỗi nhóm nhưng chỉ một lần ở cấp toàn bộ ngày. `Distinct buyers` có tổng theo nhóm 2 + 1 = **3**, nhưng toàn ngày chỉ có C01 và C02, tức **2 khách**.

Vì thế:

- Được cộng `gross`, `discount`, `booked_net` và `units` theo danh mục **khi các nhóm không trùng nhau ở grain dòng hàng**.
- Không cộng `distinct_order_count` hoặc `distinct_buyer_count` theo danh mục để dựng tổng ngày.
- Nên tạo **bảng aggregate ngày riêng** từ `fact_order_items`, hoặc cho semantic layer quay về tập dữ liệu có khóa để tính distinct đúng phạm vi.
- AOV toàn ngày = 930.000 / 3; không cộng hay lấy trung bình giản đơn AOV theo danh mục để tạo AOV toàn ngày.

### 5.2. Ngữ nghĩa ngày và khóa thời gian

`business_date` trong ví dụ được tính theo múi giờ Việt Nam, **không phải** ngày UTC của sự kiện. Một đơn tạo lúc 00:15 ngày 16/12 giờ Việt Nam tương đương 17:15 UTC ngày 15/12, nhưng thuộc **ngày nghiệp vụ 16/12**. Nếu dùng `DATE(ordered_at_utc)` ở session UTC để group, doanh số có thể bị chuyển nhầm sang ngày trước.

Tốt nhất là chuẩn hóa `business_date` ở Silver với định nghĩa, timezone và test rõ ràng, rồi dùng cùng cột này ở fact/aggregate. Nếu doanh nghiệp có nhiều vùng giờ, phải xác định **timezone theo cửa hàng, theo thị trường hay theo báo cáo tổng**; không trộn các định nghĩa trong một bảng tổng hợp.

## 6. Từ Silver sang fact và dimension bằng dbt

Giả sử các model Silver đã được xử lý dedup, có khóa ổn định, kiểu tiền thập phân và timestamps thống nhất. Một kiến trúc dbt tham khảo:

~~~text
Silver / staging models
    stg_orders             (1 row / order_id trong snapshot hiện hành)
    stg_order_items        (1 row / order_item_id trong snapshot hiện hành)
    dim_product_scd2       (1 row / product version)
           │
           ▼
Gold sales mart
    fact_sales_items
       ├── agg_daily_category_sales
       └── agg_daily_sales
              └── serving_sales_daily_v1
~~~

Nếu dùng Spark để tạo Silver và dbt để tạo Gold, metadata của cả hai tầng cần được kết nối qua catalog/lineage và những phép kiểm tra khi publish. **Chưa nên** dùng `materialized='incremental'` ngay khi chưa làm rõ tác động của trạng thái đơn đổi từ PAID sang CANCELLED, item correction và product dimension SCD2 được sửa ngược thời gian.

### 6.1. Model fact ở grain dòng hàng

Mẫu `models/marts/sales/fact_sales_items.sql` (dbt SQL/Jinja minh họa):

~~~sql
{{ config(materialized='table') }}

WITH eligible_orders AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        ordered_at_utc,
        business_date
    FROM {{ ref('stg_orders') }}
    WHERE order_status IN ('PAID', 'COMPLETED')
),
eligible_items AS (
    SELECT
        order_item_id,
        order_id,
        product_id,
        quantity,
        gross_amount_vnd,
        discount_amount_vnd
    FROM {{ ref('stg_order_items') }}
)
SELECT
    i.order_item_id,
    o.order_id,
    o.customer_id,
    o.store_id,
    o.business_date,
    o.ordered_at_utc,
    i.product_id,
    p.product_sk,
    p.category_id AS category_id_at_sale,
    i.quantity,
    i.gross_amount_vnd,
    i.discount_amount_vnd,
    i.gross_amount_vnd - i.discount_amount_vnd
      AS booked_net_sales_vnd
FROM eligible_items AS i
JOIN eligible_orders AS o
  ON i.order_id = o.order_id
LEFT JOIN {{ ref('dim_product_scd2') }} AS p
  ON i.product_id = p.product_id
 AND o.ordered_at_utc >= p.valid_from_utc
 AND (
      o.ordered_at_utc < p.valid_to_utc
      OR p.valid_to_utc IS NULL
 )
~~~

Để tập trung vào phép tính doanh số, đoạn dbt SQL này **rút gọn**: giữ `customer_id` và `store_id` thay vì ghép tiếp `dim_customer` và `dim_store` như star schema đầy đủ. Khi bổ sung các khóa thay thế `customer_sk`/`store_sk`, phải áp dụng cùng quy tắc grain, thời điểm hiệu lực và kiểm thử quan hệ.

Mục đích của `LEFT JOIN` là **không lặng lẽ làm rơi dòng hàng** nếu chưa tìm được dimension hợp lệ. Tuy nhiên, nếu thiếu `product_sk` hoặc `category_id_at_sale`, quality gate phải xử lý (ví dụ fail publish hoặc đưa vào nhóm unknown được chấp nhận rõ ràng). Một `LEFT JOIN` với các khoảng SCD2 **chồng lấn vẫn nhân dòng**; cần test `order_item_id` unique sau join, kiểm tra quy tắc “mỗi item đúng một phiên bản sản phẩm” và quyết định policy khi không khớp.

Với **đơn có nhiều mức giảm** (giảm cấp item, giảm cấp đơn, voucher, phí...) phải định nghĩa rõ trường nào đã được phân bổ ở Silver. Nếu chiết khấu cấp đơn chưa phân bổ, việc tính net theo danh mục sẽ thiếu/nhân chiết khấu. Không đếm cùng một voucher ở cả bảng dòng và bảng đơn.

### 6.2. Aggregate ngày × danh mục

Ví dụ `models/marts/sales/agg_daily_category_sales.sql`:

~~~sql
{{ config(materialized='table') }}

SELECT
    business_date,
    category_id_at_sale,
    SUM(gross_amount_vnd) AS gross_sales_vnd,
    SUM(discount_amount_vnd) AS discount_amount_vnd,
    SUM(booked_net_sales_vnd) AS booked_net_sales_vnd,
    SUM(quantity) AS sold_quantity,
    COUNT(DISTINCT order_id) AS category_order_count,
    COUNT(DISTINCT customer_id) AS category_unique_buyer_count
FROM {{ ref('fact_sales_items') }}
GROUP BY
    business_date,
    category_id_at_sale
~~~

Kết quả có grain **một dòng cho ngày × danh mục tại lúc bán**. Cột `category_order_count` được đặt tên có từ “category” để người đọc không nhầm với số đơn toàn ngày. Khi tổng hợp nhiều danh mục, không `SUM(category_order_count)` để lấy tổng số đơn; điều này cần được ghi vào mô tả dataset và/hoặc chặn ở semantic layer.

### 6.3. Aggregate ngày trên toàn mart

Ví dụ `models/marts/sales/agg_daily_sales.sql`:

~~~sql
{{ config(materialized='table') }}

WITH daily AS (
    SELECT
        business_date,
        SUM(gross_amount_vnd) AS gross_sales_vnd,
        SUM(discount_amount_vnd) AS discount_amount_vnd,
        SUM(booked_net_sales_vnd) AS booked_net_sales_vnd,
        SUM(quantity) AS sold_quantity,
        COUNT(DISTINCT order_id) AS paid_order_count,
        COUNT(DISTINCT customer_id) AS unique_buyer_count
    FROM {{ ref('fact_sales_items') }}
    GROUP BY business_date
)
SELECT
    business_date,
    gross_sales_vnd,
    discount_amount_vnd,
    booked_net_sales_vnd,
    sold_quantity,
    paid_order_count,
    unique_buyer_count,
    booked_net_sales_vnd / NULLIF(paid_order_count, 0)
      AS average_order_value_vnd
FROM daily
~~~

Phép `NULLIF(paid_order_count, 0)` tránh chia 0; một ngày không có đơn nên được mô tả là `NULL` hoặc theo quy tắc nghiệp vụ, **không tự coi AOV bằng 0** nếu đó là trạng thái chưa có quan sát. Kiểu kết quả chia decimal/scale phụ thuộc engine, nên cần `CAST`/precision theo adapter khi triển khai. Với `customer_id` thiếu, `COUNT(DISTINCT customer_id)` bỏ qua NULL; cần test nguồn và ghi rõ cách xử lý khách ẩn danh, tránh hiểu đây là số khách đầy đủ.

### 6.4. Dataset phục vụ báo cáo

Một serving view mỏng giúp người dùng không phụ thuộc trực tiếp tên cột nội bộ:

~~~sql
-- SQL minh họa; quyền SELECT chỉ cấp qua serving schema/view.
CREATE VIEW serving.sales_daily_v1 AS
SELECT
    business_date,
    gross_sales_vnd,
    discount_amount_vnd,
    booked_net_sales_vnd,
    paid_order_count,
    unique_buyer_count,
    sold_quantity,
    average_order_value_vnd
FROM gold.agg_daily_sales;
~~~

Nếu triển khai bằng dbt, có thể dùng `{{ config(materialized='view') }}` và `{{ ref('agg_daily_sales') }}`, với tên relation thực tế do cấu hình schema/alias của dbt quyết định. **Đừng giả định** `gold.agg_daily_sales` luôn đúng khi chạy nhiều target/adapter khác nhau.

Serving dataset cần có ít nhất: **grain công bố, danh sách metric và định nghĩa, độ mới, timezone, currency, thông tin quyền, owner, version, quality checks và chính sách thay đổi**. Một view có thể rẻ để bảo trì nhưng không tự giải quyết nhu cầu caching, query concurrency và BI refresh.

## 7. Data contract, chất lượng và khả năng tái lập

### 7.1. Một hợp đồng dataset minh họa

~~~yaml
# Định dạng minh họa độc lập nhà cung cấp; không phải dbt schema.yml.
datasetId: serving.sales_daily_v1
owner: sales-data-platform
consumerTeams: [analytics, finance-reporting]
environment: prod
version: "1.0.0"
grain:
  - business_date
timezone: Asia/Ho_Chi_Minh
currency: VND
source:
  mart: sales
  model: gold.agg_daily_sales
measures:
  booked_net_sales_vnd:
    definition: "Gross minus discount, before refunds and tax"
    aggregation: sum_over_disjoint_dates
  paid_order_count:
    definition: "Distinct eligible order_id per business date"
    aggregation: recompute_for_other_dimensions
  unique_buyer_count:
    definition: "Distinct non-null customer_id for the requested scope"
    aggregation: non_additive_across_dates
  average_order_value_vnd:
    definition: "Booked net sales divided by distinct eligible orders"
    aggregation: recompute_numerator_over_denominator
freshness:
  target: "D ready before 08:00 on D+1 local time"
  clock: Asia/Ho_Chi_Minh
qualityGates:
  - unique_business_date
  - complete_expected_business_dates
  - null_and_amount_validation
  - source_to_fact_reconciliation
  - fact_to_aggregate_reconciliation
access:
  classification: internal
  consumerRole: sales-analytics-reader
changePolicy:
  breakingChangesRequireNewVersion: true
~~~

Trường `aggregation: sum_over_disjoint_dates` là **mô tả ngữ nghĩa** cho phạm vi đo tiền; không có nghĩa mọi công cụ tự động thực thi. Với `paid_order_count` đã tính theo ngày, có thể cộng theo **những ngày rời nhau** nếu mỗi đơn thuộc đúng một business_date; nhưng không thể cộng theo danh mục khi một đơn xuất hiện ở nhiều nhóm. Một hợp đồng tốt phải chỉ ra **những chiều nào an toàn khi roll-up**.

### 7.2. Kiểm thử dbt trên fact và aggregate

Ví dụ một phần `models/marts/sales/schema.yml`:

~~~yaml
version: 2

models:
  - name: fact_sales_items
    description: "One eligible order line in the verified serving snapshot"
    columns:
      - name: order_item_id
        description: "Unique business line identifier"
        data_tests:
          - not_null
          - unique
      - name: order_id
        data_tests:
          - not_null
      - name: business_date
        data_tests:
          - not_null
      - name: product_sk
        data_tests:
          - not_null
          - relationships:
              arguments:
                to: ref('dim_product_scd2')
                field: product_sk
  - name: agg_daily_sales
    description: "One row per Vietnam business date"
    columns:
      - name: business_date
        data_tests:
          - not_null
          - unique
      - name: booked_net_sales_vnd
        data_tests:
          - not_null
~~~

Đây là **cú pháp minh họa theo dạng `data_tests` và `arguments`**, tính tương thích phụ thuộc phiên bản dbt và adapter; có thể phải điều chỉnh để chạy trong môi trường cụ thể. Test khóa tổng hợp của `agg_daily_category_sales` có thể dùng package test cho tổ hợp cột hoặc một **singular SQL test**:

~~~sql
-- Kiểm tra key (business_date, category_id_at_sale) duy nhất.
-- Test trả ra dòng nếu có vi phạm.
SELECT
    business_date,
    category_id_at_sale,
    COUNT(*) AS duplicate_rows
FROM {{ ref('agg_daily_category_sales') }}
GROUP BY business_date, category_id_at_sale
HAVING COUNT(*) > 1
~~~

### 7.3. Kiểm tra tổng tiền và các giả định

Các test quan trọng hơn chỉ kiểm tra schema:

| Kiểm tra | Ý nghĩa | Cách xử lý khi lỗi |
| --- | --- | --- |
| `order_item_id` unique | Không nhân dòng do JOIN, CDC hoặc SCD2 | Chặn publish, kiểm tra khóa và khoảng hiệu lực |
| `gross >= discount >= 0` | Tiền và giảm giá nằm trong phạm vi nghiệp vụ đã duyệt | Quarantine hoặc sửa nguồn; kiểm tra trường hợp giảm vượt giá |
| `net = gross - discount` | Công thức nhất quán với contract | Chặn hoặc ghi ngoại lệ có người duyệt |
| Không có item của đơn CANCELLED trong fact | Chỉ lấy đơn hợp lệ | Kiểm tra trạng thái CDC và logic JOIN |
| Fact → daily aggregate reconciliation | Tổng tiền/quantity theo ngày khớp | Chặn dataset Gold và khoanh vùng ngày |
| Calendar coverage | Không mất ngày phải xuất bản | Phân biệt ngày không có đơn với ngày pipeline lỗi |
| Uniqueness dimension as-of | Mỗi item khớp tối đa một phiên bản dimension | Sửa SCD2 trước khi phát hành |
| Consumer schema/semantic contract | BI đọc được cột đúng kiểu, grain, timezone và metric | Giữ phiên bản cũ, không cutover |

Ví dụ một singular test đối soát **metric có tính cộng**:

~~~sql
-- Trả dòng khi tổng net tại fact khác tổng net tại daily aggregate.
-- Để rõ khác biệt NULL/no-data, yêu cầu kiểm tra đầy đủ calendar riêng.
WITH fact_totals AS (
    SELECT business_date,
           SUM(booked_net_sales_vnd) AS net_from_fact
    FROM {{ ref('fact_sales_items') }}
    GROUP BY business_date
),
agg_totals AS (
    SELECT business_date,
           booked_net_sales_vnd AS net_from_agg
    FROM {{ ref('agg_daily_sales') }}
)
SELECT
    f.business_date,
    f.net_from_fact,
    a.net_from_agg
FROM fact_totals AS f
LEFT JOIN agg_totals AS a
  ON f.business_date = a.business_date
WHERE a.business_date IS NULL
   OR f.net_from_fact <> a.net_from_agg
~~~

Tùy engine, nếu tiền là DECIMAL có scale chính xác, so sánh trực tiếp có thể phù hợp; với phép tính xấp xỉ, dùng tolerance đã duyệt và giải thích cách làm tròn. Để bắt cả **ngày chỉ có trong aggregate nhưng không có ở fact**, cần `FULL OUTER JOIN` hoặc test coverage chiều ngược; ví dụ trên chỉ kiểm tra các ngày có trong fact.

### 7.4. Quy định release gate

Một `dbt run` thành công không đồng nghĩa dataset sẵn sàng. Chỉ publish phiên bản Gold khi:

1. Input snapshot/window và code/contract version được ghi nhận.
2. Test schema, grain, uniqueness, dimension join, metric reconciliation và calendar coverage đạt.
3. Không có sự cố chưa được giải thích trong số dòng bị dedup/quarantine/missing.
4. Serving view/semantic layer đọc được phiên bản mới, role consumer được kiểm thử.
5. Freshness/điểm đọc BI hoặc API đáp ứng SLO đã công bố.

Với nhiều bảng phụ thuộc, nên sử dụng **snapshot/version pointer hoặc release manifest** để tránh consumer nhìn thấy tập dữ liệu vừa đổi một nửa. Một vài engine hỗ trợ transaction xuyên bảng; nhiều engine không có. Khi đó phải thiết kế publish theo phiên bản và gate tương ứng.

## 8. Tái xử lý, CDC và late-arriving data ảnh hưởng đến data mart

### 8.1. Sự kiện thay đổi sau khi báo cáo đã xuất bản

Trong hệ thống nguồn, đơn O102 có thể chuyển từ `PAID` sang `CANCELLED` sau khi daily aggregate được phát hành. Nếu fact chỉ `INSERT` dòng mới nhưng không thu hồi dòng cũ, mart sẽ tiếp tục cộng doanh số không hợp lệ. Cũng có thể thay đổi giá/chiết khấu của item hoặc dimension được sửa ngược thời gian.

Với pipeline dùng Spark/dbt incremental, cần phân biệt:

| Thay đổi nguồn | Hành động với fact | Hành động với aggregate |
| --- | --- | --- |
| Đơn mới hợp lệ | Upsert item mới theo khóa | Cập nhật ngày/danh mục liên quan |
| Dòng hàng được sửa | Upsert giá/discount với source version mới | Tính lại nhóm cũ và mới nếu category/ngày thay đổi |
| PAID → CANCELLED | Loại hoặc đánh dấu các item không còn hợp lệ theo mô hình | Tính lại nhóm/ngày để trừ đóng góp cũ |
| CANCELLED → PAID | Thêm lại đóng góp theo trạng thái mới | Tính lại các nhóm liên quan |
| Product đổi danh mục theo SCD2 | Xác định nghĩa “at-sale”/“current” và hiệu lực | Chỉ sửa lịch sử khi policy yêu cầu, có phiên bản |
| Late event hoặc backfill | Đưa vào đúng cửa sổ theo event/business time | Công bố correction hoặc final theo chính sách |

**Không chỉ đọc item có `updated_at` mới:** nếu trạng thái đơn đổi nhưng item không đổi, một bộ lọc incremental dựa riêng `order_items.updated_at` sẽ bỏ sót. Cần xây **tập khóa ảnh hưởng** từ CDC của orders *và* order_items, bổ sung dimension retroactive change khi phù hợp; sau đó tính lại đúng các fact/aggregate bị ảnh hưởng.

### 8.2. Chiến lược incremental an toàn

~~~text
1. Đọc CDC/manifest, chốt watermark và source snapshots.
2. Tìm changed_order_ids từ thay đổi orders và order_items.
3. Tìm tất cả order_item_ids liên quan, kể cả dòng cần thu hồi.
4. Tạo candidate fact mới bằng trạng thái nguồn đã đối soát.
5. MERGE/replace theo khóa; xử lý deletions/retractions, không chỉ upsert.
6. Xác định cả nhóm aggregate CŨ và MỚI chịu tác động
   (business_date, category_at_sale, store, ...).
7. Tính lại trọn nhóm bị ảnh hưởng từ fact hiện hành đã commit.
8. Chạy DQ/reconciliation, publish snapshot và lineage.
~~~

Với metric `COUNT(DISTINCT)`, việc **trừ 1 đơn từ một aggregate** có thể sai nếu cùng `order_id` vẫn còn item hợp lệ khác trong nhóm. Cách đơn giản và đáng tin hơn ở mức ngày/danh mục là **tính lại trọn nhóm bị ảnh hưởng** từ fact, rồi cập nhật theo transaction/version có kiểm soát.

Nếu chạy đồng thời incremental thường ngày và backfill lịch sử, cần cơ chế tránh overwrite dữ liệu có source version mới hơn, snapshot isolation/optimistic concurrency khi hỗ trợ và run manifest thể hiện rõ phạm vi. Một lần chạy lại phải **idempotent**: cùng input/version và quy tắc tạo cùng trạng thái cuối, không cộng thêm doanh số lần thứ hai.

### 8.3. Khoảng sửa dữ liệu và tính cuối cùng

Trong vận hành có thể công bố:

- **INITIAL:** kết quả ngày đã có trước deadline nhưng còn chấp nhận sự kiện/correction đến muộn.
- **CORRECTED:** có thay đổi được giải thích, version mới và thông tin nhóm ảnh hưởng.
- **FINAL:** kết quả sau cửa sổ sửa đã chốt theo policy, trừ các ngoại lệ/phải sửa sau này theo quy trình.

Đừng để consumer đoán rằng số ngày D bất biến sau 08:00 nếu các đơn hủy/hoàn trả vẫn có thể đến sau. Nếu thực tế có nghĩa vụ sửa kết quả đã công bố, lưu `published_at`, `data_as_of`, `snapshot_id` và `correction_reason` trong catalog/manifest hoặc metadata phát hành.

## 9. Thiết kế vật lý và cách phục vụ phù hợp

### 9.1. Chọn cách materialize

| Cách cung cấp | Ưu điểm | Khi nên cân nhắc | Rủi ro/chi phí |
| --- | --- | --- | --- |
| **SQL view** | Logic đọc không cần sao chép bảng đầu ra | Dataset nhỏ, truy vấn đơn giản, consumer cần dữ liệu hiện hành | Mỗi lần đọc có thể chạy JOIN/scan đắt; hiệu năng phụ thuộc nguồn |
| **Table đã tính trước** | Query ổn định, dùng partition/index/cluster phù hợp | Fact/mart Gold và aggregate có nhiều consumer | Lưu trữ, refresh, corrections, backfill |
| **Materialized view** | Tối ưu truy vấn lặp, hệ thống có thể quản lý refresh | Engine hỗ trợ và ngữ nghĩa refresh đáp ứng SLO | Hạn chế về SQL, refresh delay và semantics tùy engine |
| **Semantic model/BI dataset** | Metric/filter thống nhất, RBAC và trải nghiệm self-service | Có nhiều dashboard hỏi cùng chỉ số | Cần quản lý cache, version và quan hệ BI với Gold |
| **Serving API/cache** | Độ trễ thấp cho ứng dụng sản phẩm | Workload có truy vấn định sẵn và QPS cao | Cache invalidation, phân quyền, consistency, vận hành API |

Không nên tạo aggregate ở mọi tổ hợp ngày × giờ × cửa hàng × sản phẩm × danh mục × khách hàng. Số bảng và storage sẽ tăng rất nhanh, thời gian refresh khó kiểm soát và dễ sinh định nghĩa metric khác nhau. Hãy dựa vào **truy vấn thực tế, cardinality, latency budget và giá compute/storage** để chọn một số aggregate có giá trị.

### 9.2. Partition, clustering và file layout

- Với fact lớn, `business_date` thường là ứng viên partition vì nhiều truy vấn lọc theo thời gian; chọn theo **số ngày, khối lượng mỗi partition và yêu cầu correction**.
- Với các truy vấn lọc theo `store_id`, `category_id`, có thể cân nhắc clustering/sort/index tương ứng với engine; đừng partition theo khóa có cardinality cao khiến sinh rất nhiều partition nhỏ.
- Trong lakehouse, nhiều file nhỏ làm tăng metadata/listing overhead và planning latency. Lập lịch compaction/optimization khi phù hợp, nhưng cân nhắc chi phí rewrite và retention/time travel.
- Dùng file format cột và query pushdown khi nền tảng hỗ trợ; chỉ select các cột cần thiết, tránh `SELECT *` từ fact lớn vào BI.
- Giám sát **bytes scanned, query runtime p50/p95, concurrent queries, queue time, memory/shuffle, refresh lag và chi phí trên một lượt đọc**.

Định nghĩa “tối ưu” không chỉ là query nhanh: một aggregate refresh 30 phút và tốn gấp nhiều lần có thể không đáng so với view chạy 3 giây khi người dùng chỉ truy vấn một lần/ngày.

### 9.3. Semantic layer tránh logic phân tán

Nếu ba dashboard đều tự viết:

~~~text
booked_net_sales = gross - discount
average_order_value = booked_net_sales / count(distinct order_id)
eligible_status = PAID or COMPLETED
~~~

nhưng một dashboard bỏ `COMPLETED` hoặc nhầm timezone, kết quả sẽ khác. Semantic layer hoặc serving model cần công bố **một bộ metric được kiểm thử**, với grain/filter/currency/timezone/version. Dashboard chỉ chọn chiều, bộ lọc và metric đã định nghĩa, không viết lại phép tính nhạy cảm trong từng biểu đồ nếu có thể tránh.

Tuy vậy, một semantic layer **không sửa được bản ghi gốc sai** hoặc việc fact đã nhân dòng do JOIN. Nó làm rõ và tái sử dụng ngữ nghĩa, còn data quality/lineage ở pipeline vẫn là điều kiện bắt buộc.

## 10. Phân quyền, riêng tư và hợp đồng truy cập

Mart bán hàng có thể chứa `customer_id`, `store_id`, địa chỉ, số tiền và dữ liệu nhạy cảm theo tổ chức. Không nên cấp trực tiếp `SELECT *` trên `fact_sales_items` cho mọi người dùng BI.

| Cấp dữ liệu | Đối tượng sử dụng | Kiểm soát gợi ý |
| --- | --- | --- |
| Fact dòng hàng | Nhóm vận hành/analytics được duyệt | Quyền chi tiết, masking/tokenization khi cần; audit truy vấn |
| Aggregate theo ngày/danh mục | Quản lý kinh doanh | Chỉ cột phục vụ báo cáo; không lộ khóa khách không cần thiết |
| Mart theo cửa hàng/vùng | Quản lý chi nhánh | Row-level security hoặc filtered view theo quyền |
| Dataset xuất ra đối tác | Hệ thống bên ngoài | Data sharing contract, lọc phạm vi, kiểm tra dữ liệu nhạy cảm, audit export |
| BI semantic layer | Người dùng tự phục vụ | Metric được chứng nhận, quyền theo vai trò và kiểm soát download |

**Aggregate không đồng nghĩa ẩn danh.** Một nhóm ít khách hoặc chỉ một đơn có thể tiết lộ thông tin khi kết hợp với dữ liệu khác; cần xem xét ngưỡng kích thước nhóm, chính sách suppress/bucketing và rủi ro tái nhận dạng tùy mục đích.

Phân quyền theo schema/view và quyền BI cần **thực thi ở tầng dữ liệu** nếu consumer có đường truy cập SQL khác. Chỉ ẩn cột trong giao diện dashboard không đủ nếu tài khoản vẫn truy vấn được bảng gốc. Cần mã hóa khi truyền/lưu, identity cho workload, giám sát export, quản lý thời hạn giữ dữ liệu và lineage của bản sao.

## 11. SLO, observability và vận hành DataOps cho serving

### 11.1. Các SLI/SLO nên định nghĩa

| SLI | Ví dụ mục tiêu nội bộ | Cách kiểm chứng |
| --- | --- | --- |
| **Freshness** | Báo cáo ngày D sẵn sàng trước 08:00 ngày D+1, giờ Việt Nam | Snapshot Gold + quality report + thời điểm BI nhìn thấy |
| **Completeness** | 100% partition/ngày phải có dữ liệu hoặc được đánh dấu “không có phát sinh” | Calendar/source manifest ↔ fact |
| **Correctness** | Không có vi phạm khóa, đơn hợp lệ, công thức tiền, reconciliation | dbt tests và kiểm tra độc lập |
| **Availability** | Tỷ lệ truy vấn dataset/API thành công trong kỳ | BI/query/API metrics |
| **Query latency** | P95 dưới ngưỡng được owner phê duyệt | Query history từ consumer |
| **Cost** | Chi phí refresh và truy vấn trong ngân sách | Billing + tài nguyên phân bổ |
| **Change safety** | Không phá consumer khi đổi version | Contract tests, deprecation và rollback plan |

**SLO là mục tiêu được thống nhất**, còn baseline là số liệu đã quan sát. `dbt run SUCCESS` không chứng minh freshness nếu BI đang giữ cache cũ; bảng Gold query nhanh không chứng minh completeness nếu thiếu đơn nguồn.

### 11.2. Run metadata và dấu vết phát hành

Một bản ghi phát hành minh họa:

~~~json
{
  "data_product": "serving.sales_daily_v1",
  "business_date": "2026-12-15",
  "environment": "prod",
  "code_version": "git:example-commit",
  "contract_version": "1.0.0",
  "spark_run_id": "spark-orders-421",
  "dbt_invocation_id": "dbt-sales-133",
  "silver_snapshot_id": "silver-orders-208",
  "gold_snapshot_id": "gold-sales-219",
  "quality_gate": "passed",
  "fact_valid_line_count": 4,
  "aggregate_paid_order_count": 3,
  "aggregate_net_sales_vnd": 930000,
  "published_at_utc": "2026-12-16T00:45:00Z",
  "consumer_visible_at_utc": "2026-12-16T00:50:00Z",
  "status": "initial_published"
}
~~~

Số liệu trên ứng với **bộ dữ liệu mẫu** của bài. `00:50 UTC = 07:50 Asia/Ho_Chi_Minh`, tức sản phẩm xuất hiện trước 08:00 trong ví dụ. Trạng thái `initial_published` nhắc rằng correction theo chính sách có thể xảy ra, không có nghĩa mọi số liệu đã bất biến.

Nên lưu source watermark, danh sách partition, test artifact refs, input/output snapshots, owner và version ở nơi có phân quyền phù hợp. Không đưa trực tiếp PII vào log giám sát. Nếu dữ liệu không còn được xác minh do collector lỗi, trạng thái nên là **UNKNOWN/PENDING**, không phải PASS.

### 11.3. Cảnh báo và đường điều tra

~~~mermaid
flowchart TD
    A["BI báo sai hoặc stale"] --> B{"Serving version mới nhất?"}
    B -->|Không| C["Kiểm tra BI cache, publish pointer, quyền"]
    B -->|Có| D{"Gold quality/reconciliation đạt?"}
    D -->|Không| E["dbt SQL/tests, aggregate grain, distinct metrics"]
    D -->|Có| F{"Fact đối soát Silver và source?"}
    F -->|Không| G["Spark, CDC, late event, dedup, dimension SCD2"]
    F -->|Có| H["Kiểm tra filter/timezone/metric consumer"]
    C --> I["Sửa và verify tại điểm đọc consumer"]
    E --> I
    G --> I
    H --> I
~~~

Một sự cố phục vụ dữ liệu chỉ thực sự được giải quyết khi **kết quả trên dataset đang được consumer sử dụng** đã được đối chiếu, không chỉ khi Spark/dbt job chuyển sang xanh. Nếu correction làm thay đổi con số của kỳ đã công bố, cần ghi phạm vi, version, nguyên nhân, trạng thái dữ liệu và thông báo cho consumer bị ảnh hưởng.

## 12. Thay đổi schema và phát hành dataset không làm gãy BI

Chiến lược an toàn:

1. **Expand:** bổ sung cột/dataset mới mà vẫn giữ cột và nghĩa cũ; các consumer hiện hành tiếp tục hoạt động.
2. **Validate:** chạy dbt/contract tests, so với dữ liệu mẫu và kịch bản BI, đánh giá phụ thuộc bằng lineage.
3. **Migrate:** cho consumer chọn dataset mới hoặc semantic model mới; theo dõi adoption, quyền và query.
4. **Cutover:** công bố version mới sau khi đã có snapshot/quality gate và kế hoạch rollback.
5. **Contract/deprecate:** chỉ bỏ đường cũ sau khi đã xác minh không còn consumer hoặc đã thông báo/đồng ý thời hạn hỗ trợ.

**Đổi ngữ nghĩa là breaking change ngay cả khi schema không đổi.** Ví dụ giữ tên `net_sales_vnd` nhưng bắt đầu trừ cả hoàn tiền sẽ làm dashboard lịch sử đổi ý nghĩa. Tốt hơn là tạo metric/version mới (ví dụ `booked_net_sales_vnd` so với `net_sales_after_refunds_vnd`) và ghi định nghĩa. Rollback code không tự hoàn tác dữ liệu Gold đã ghi; cần snapshot/restore hoặc tính lại lịch sử có kiểm soát.

## 13. Bài tập thực hành

### Đề bài

Nhóm Data Engineering có Silver `orders`, `order_items` và dimension sản phẩm. Team kinh doanh muốn mart bán hàng phục vụ báo cáo:

- Doanh số **sau giảm giá, trước hoàn tiền**, theo ngày Việt Nam và danh mục **tại lúc bán**.
- Tổng số đơn `PAID` hoặc `COMPLETED` và số khách mua phân biệt theo ngày.
- Giá trị đơn trung bình (AOV) theo ngày.
- Drill-down tới dòng hàng cho nhóm được cấp quyền; dashboard thông thường chỉ xem số liệu aggregate.
- Dataset ngày D phải xuất hiện trên BI trước **08:00 ngày D+1**, giờ Việt Nam; việc sửa dữ liệu đến muộn được phép nhưng phải ghi rõ version/correction.

Sử dụng bộ dữ liệu giả định ở **Mục 5**: O101 có I1 và I2; O102 có I3; O103 đã hủy; O104 có I5. Product P-A thuộc DEV và P-B thuộc ACC trong thời điểm bán; danh sách và số tiền đã được cung cấp đầy đủ ở bảng.

Yêu cầu:

1. Đề xuất tên và grain của ít nhất **một fact, hai dimension, hai aggregate** và **một serving dataset**. Nêu khóa logic và những câu hỏi mỗi bảng có thể trả lời.
2. Tính `gross_sales_vnd`, `discount_amount_vnd`, `booked_net_sales_vnd`, `paid_order_count`, `unique_buyer_count`, `sold_quantity`, `average_order_value_vnd` cho ngày 15/12/2026.
3. Tính `booked_net_sales_vnd`, số đơn và số khách của DEV và ACC; giải thích vì sao **không** cộng distinct order/customer của hai danh mục để lấy tổng ngày.
4. Nếu `dim_product_scd2` có hai bản ghi trùng khoảng hiệu lực cho P-A, dự đoán điều gì xảy ra khi JOIN vào fact; nêu hai test để chặn lỗi.
5. Giả sử O102 chuyển từ `COMPLETED` sang `CANCELLED` sau publish. Hãy tính lại booked net và số đơn/khách trong snapshot đã correction; mô tả cách sửa fact và aggregate mà không cộng/trừ sai.
6. Thiết kế ba quality gates, một quy tắc row-level access và ba dấu vết observability cần có trước khi cho BI dùng dataset.

### Gợi ý tự đối chiếu

**1. Mô hình:** `fact_sales_items` có grain `order_item_id`; `dim_product_scd2` có grain `product_sk`/mỗi khoảng hiệu lực; `dim_customer` có một phiên bản theo chính sách đã duyệt; `agg_daily_category_sales` khóa `(business_date, category_id_at_sale)`; `agg_daily_sales` khóa `business_date`; `serving.sales_daily_v1` có grain một ngày. Có thể thêm `dim_date`, `dim_store` nếu hợp yêu cầu. Không tự JOIN `fact_orders.order_total` xuống item rồi SUM.

**2. Tổng ngày ban đầu:** gross **1.000.000 VND**; discount **70.000**; booked net **930.000**; paid/completed orders **3**; unique buyers **2**; sold quantity **5**; AOV **310.000 VND/đơn**.

**3. Theo danh mục:** DEV net **540.000**, distinct orders **2**, buyers **2**; ACC net **390.000**, orders **2**, buyers **1**. Hai nhóm có O101 và C01 giao nhau nên tổng distinct orders là **3**, buyers là **2**, không phải 4 và 3.

**4. Trùng khoảng SCD2:** một item của P-A có thể khớp hai dòng dimension, làm nhân metric. Kiểm tra **non-overlapping effective intervals** trên `product_id`; test `order_item_id` duy nhất ở output fact, đồng thời kiểm tra mỗi item khớp tối đa một dimension version.

**5. O102 bị hủy:** loại I3 có net 180.000, gross 200.000, discount 20.000 và quantity 1. Kết quả corrected: booked net **750.000 VND**, gross **800.000**, discount **50.000**, sold quantity **4**, paid orders **2** (O101, O104), unique buyers **1** (C01). AOV = **750.000 / 2 = 375.000 VND/đơn**. DEV còn I1 net **360.000**; ACC giữ **390.000**. Nên xử lý changed order ID, cập nhật/loại fact theo trạng thái hiện hành và **tính lại trọn các nhóm bị ảnh hưởng**, có snapshot và reconciliation mới; không trừ một order count từ mọi aggregate một cách tùy tiện.

**6. Gates và truy vết:** test khóa duy nhất, dimension as-of không trùng, công thức net và fact→aggregate reconciliation, đúng business date; role BI chỉ đọc serving aggregate theo cửa hàng/vùng được cấp; lưu Spark run, dbt invocation, input/output snapshot và consumer-visible timestamp. Nếu BI chưa refresh trước deadline thì vi phạm SLO dù dbt đã thành công.

## 14. Checklist thiết kế trước khi phát hành

1. **Business purpose:** người dùng nào cần quyết định gì và metric nào được chủ sở hữu nghiệp vụ duyệt?
2. **Grain:** một dòng trong fact/dimension/aggregate/dataset có nghĩa chính xác là gì?
3. **Keys:** đã có khóa duy nhất và kiểm soát fanout khi JOIN, SCD2 overlap hoặc many-to-many?
4. **Metric semantics:** đã phân biệt tiền trước/sau discount, thuế, hoàn tiền, tiền tệ, trạng thái đơn và AOV chưa?
5. **Time:** đã xác định event time, business date, timezone, lịch publish và cửa sổ correction?
6. **Aggregation:** đã biết chỉ số nào cộng được, chỉ số nào phải tính lại theo tập khóa, và dimension nào an toàn khi roll-up?
7. **Physical design:** materialization, partition/clustering, storage, refresh, BI cache, query p95 và chi phí có phù hợp với workload?
8. **Quality:** có test schema, unique, completeness, SCD2, fact→aggregate, calendar coverage và consumer contract?
9. **DataOps:** có chạy lại an toàn khi CDC status đổi, late event, dimension backdate và backfill lịch sử?
10. **Serving governance:** có owner, version, catalog/lineage, quyền truy cập, audit, data classification và quy tắc thay đổi?
11. **Consumer SLO:** đã kiểm chứng snapshot Gold **và** phiên bản dataset thực sự được BI/API nhìn thấy?

**Kết luận:** Thiết kế data mart và dataset phục vụ phân tích là quá trình **chuyển dữ liệu kỹ thuật thành khái niệm nghiệp vụ có thể tin cậy**. Bắt đầu từ câu hỏi và grain, tổ chức fact–dimension với khóa và lịch sử phù hợp, tính aggregate đúng bản chất metric, rồi công bố serving dataset có hợp đồng, quyền, chất lượng, độ mới và lineage. Khi các lớp Bronze–Silver–Gold được vận hành bằng Spark, dbt, orchestration và DataOps với quy trình kiểm chứng rõ ràng, người dùng mới có thể phân tích nhanh, tự phục vụ mà không phải đoán dữ liệu đang có nghĩa gì.
