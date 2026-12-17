# Xây dựng bảng tổng hợp và dữ liệu chuẩn bị sẵn theo nhu cầu

## 1. Vì sao kho dữ liệu cần bảng tổng hợp?

Trong **Business Intelligence (BI)**, cùng một dữ liệu giao dịch có thể phục vụ nhiều quyết định: giám đốc xem doanh thu toàn chuỗi theo tháng, trưởng vùng so sánh cửa hàng theo ngày, bộ phận thương mại kiểm tra doanh số theo kênh, còn nhân viên phân tích cần mở đến từng đơn để giải thích biến động. Một mô hình chỉ có các bảng giao dịch chi tiết có thể đáp ứng về mặt logic, nhưng truy vấn lặp đi lặp lại trên hàng triệu dòng sẽ tốn thời gian và tài nguyên. Ngược lại, chỉ lưu tổng doanh thu theo tháng sẽ không còn dữ liệu để phân tích sâu hoặc kiểm tra sai lệch.

**Bảng tổng hợp** (*aggregate table*) là bảng lưu trước các phép tổng hợp được sử dụng thường xuyên, theo một mức chi tiết xác định. **Dữ liệu chuẩn bị sẵn** (*prepared/serving data*) là tập dữ liệu đã được chuẩn hóa, đối soát, mô hình hóa và sắp xếp phù hợp với một nhóm nhu cầu báo cáo. Bảng tổng hợp là một dạng dữ liệu chuẩn bị sẵn, nhưng không phải mọi bảng chuẩn bị sẵn đều cần rút gọn số dòng: một bảng giao dịch đã làm sạch để người dùng truy vấn chi tiết cũng là dữ liệu sẵn sàng phục vụ.

Chủ đề thuộc chương **Kho dữ liệu** trong học phần **BUSINESS_INTELLIGENCE**: chuẩn hóa chỉ số, lập mô hình dữ liệu và vận hành báo cáo trên Excel, Power BI, Tableau hoặc Looker. Mục tiêu là **giữ số liệu đúng nghĩa, có thể truy vết, đồng thời giảm chi phí truy vấn và tăng tốc hiển thị**.

Sau bài học, người học có thể:

1. Chuyển nhu cầu dashboard thành thiết kế **grain**, khóa và phép đo của bảng tổng hợp.
2. Phân biệt bảng fact chi tiết, bảng snapshot, bảng tổng hợp, data mart và semantic layer.
3. Xác định phép đo nào **cộng được, cộng có điều kiện hoặc không cộng được**.
4. Xây bảng tổng hợp theo ngày/cửa hàng/kênh, bao gồm nhóm **chỉ có hoàn tiền mà không có bán mới**.
5. Thiết kế cập nhật tăng dần, tái tính kỳ cũ, kiểm soát chất lượng, lịch làm mới và truy vấn chi tiết.
6. Đánh giá khi nào bảng tổng hợp làm tăng giá trị và khi nào nó tạo ra rủi ro sai số hoặc phức tạp không cần thiết.

## 2. Từ nhu cầu người dùng tới danh mục dữ liệu phục vụ

Đừng bắt đầu bằng câu hỏi “tổng hợp theo những cột nào cho tiện”. Hãy lập **ma trận nhu cầu truy vấn** trước:

| Người dùng và quyết định | Chỉ số cần xem | Chiều và kỳ thường lọc | Độ chi tiết thấp nhất cần mở tới | Độ mới mục tiêu |
|---|---|---|---|---|
| Ban điều hành: theo dõi hiệu quả toàn chuỗi | Doanh thu thuần, số đơn, tăng trưởng | Tháng, vùng, kênh | Tháng × vùng × kênh; có đường xem đến cửa hàng | Hằng ngày |
| Trưởng vùng: phát hiện cửa hàng giảm doanh thu | Doanh thu thuần, đơn hoàn tất, giá trị đơn trung bình | Ngày, cửa hàng, kênh | Ngày × cửa hàng × kênh | Trước 08:00 ngày sau |
| Trưởng ngành hàng: điều chỉnh cơ cấu bán | Doanh thu, số lượng, nhóm sản phẩm | Ngày, sản phẩm, cửa hàng | Dòng hàng giao dịch khi cần đối soát | Hằng ngày |
| Tài chính: kiểm tra số liệu | Gộp, giảm giá, hoàn tiền, chênh đối soát | Kỳ, chứng từ, nguồn | Đơn/dòng hàng và sự kiện hoàn | Theo kỳ chốt |
| Quản trị dữ liệu: theo dõi độ đầy đủ | Số nguồn, số dòng lỗi, tiền ở quarantine | Batch, nguồn, ngày, cửa hàng | Batch × nguồn và danh sách ngoại lệ | Mỗi lần chạy |

Từ ma trận, ta có thể đề xuất **một bảng chi tiết chuẩn**, **một bảng tổng hợp ngày × cửa hàng × kênh**, và chỉ thêm bảng tổng hợp tháng × vùng khi số lần truy vấn, tốc độ và quy tắc lịch sử thực sự đòi hỏi. Không cần dựng mọi tổ hợp ngày/tuần/tháng × cửa hàng/vùng/sản phẩm/kênh từ ngày đầu: chi phí lưu trữ và rủi ro các bảng bất đồng có thể tăng rất nhanh.

Một **hợp đồng đầu ra** cho bảng tổng hợp nên ghi: đối tượng sử dụng, quyết định/KPI, công thức, grain, khóa duy nhất, chiều hỗ trợ, nguồn, kỳ dữ liệu, lịch cập nhật, quyền truy cập, cách xử lý giá trị thiếu, tiêu chí đối soát và người phê duyệt.

## 3. Phân biệt các lớp dữ liệu để không tổng hợp sai chỗ

```mermaid
flowchart LR
    A[POS / WEB / ERP / Excel] --> B[Raw: lưu dấu nguồn]
    B --> C[Staging: kiểu, mã, thời gian, lỗi]
    C --> D[Curated: fact giao dịch và dimension]
    D --> E[Serving aggregate: ngày x cửa hàng x kênh]
    D --> F[Drill-through: dữ liệu chi tiết đã kiểm tra]
    E --> G[Semantic: KPI và phân quyền]
    F --> G
    G --> H[Excel / Power BI / Tableau / Looker]
    C --> Q[Quarantine và nhật ký chất lượng]
    E --> V[Kiểm tra đối soát]
    D --> V
```

| Loại dữ liệu | Mục đích | Ví dụ grain | Có thay thế fact chi tiết không? |
|---|---|---|---|
| **Fact giao dịch** (*transaction fact*) | Ghi lại sự kiện để kiểm toán và phân tích chi tiết | Một dòng sản phẩm của một đơn bán | Không |
| **Fact snapshot định kỳ** (*periodic snapshot*) | Ghi trạng thái tại những thời điểm chốt | Một ngày × cửa hàng × SKU tại cuối ngày | Không; là một loại fact với quy tắc tổng hợp riêng |
| **Bảng aggregate** | Lưu trước phép cộng, đếm và các thành phần KPI theo grain thường hỏi | Một ngày × cửa hàng × kênh | Không, vì mất chi tiết không nằm trong grain |
| **Data mart/serving layer** | Tổ chức tập dữ liệu theo nhóm nghiệp vụ | Bảng tổng hợp, chi tiết và dimension cho kinh doanh | Thường tái dùng dữ liệu chi tiết chuẩn |
| **Semantic layer** | Định nghĩa measure, quan hệ, quyền và nhãn cho báo cáo | Measure doanh thu thuần, số đơn, AOV | Không phải bảng dữ liệu vật lý bắt buộc |

**Một nguồn sự thật cho định nghĩa KPI** không có nghĩa chỉ được có một bảng vật lý. Có thể có nhiều bảng tối ưu hóa cho các mức truy vấn khác nhau, nhưng chúng phải có **cùng công thức, cùng thời điểm hiệu lực và cùng cách đối soát** với dữ liệu chi tiết chuẩn.

## 4. Grain quyết định bảng tổng hợp trả lời được điều gì

Giả sử bảng `mart_sales_daily_store_channel` có grain:

> **Một dòng duy nhất cho một ngày kinh doanh theo giờ Việt Nam × một cửa hàng × một kênh bán**, bao gồm cả trường hợp ngày đó chỉ phát sinh hoàn tiền.

Khóa duy nhất là (`business_date`, `store_id`, `channel_id`) trong **một phiên bản dữ liệu đã công bố**. Nếu lưu nhiều phiên bản snapshot của cùng ngày, cần thêm `snapshot_version` hoặc dùng mô hình lịch sử riêng; không thể vừa lưu nhiều phiên bản vừa bắt ba cột trên duy nhất.

| Trường | Ý nghĩa | Kiểu gợi ý |
|---|---|---|
| `business_date` | Ngày sự kiện theo `Asia/Ho_Chi_Minh` | DATE |
| `store_id` | Mã thực thể cửa hàng chuẩn và ổn định | STRING |
| `channel_id` | Mã kênh được chuẩn hóa | STRING |
| `gross_sales_vnd` | Tổng gộp các dòng bán hoàn tất trong ngày | DECIMAL chính xác |
| `discount_vnd` | Tổng giảm giá của dòng bán hoàn tất | DECIMAL chính xác |
| `refund_approved_vnd` | Tổng hoàn được duyệt theo **ngày sự kiện hoàn** | DECIMAL chính xác |
| `net_sales_vnd` | `gross_sales_vnd - discount_vnd - refund_approved_vnd` | DECIMAL chính xác |
| `units_sold` | Số lượng của các dòng bán hoàn tất | INTEGER hoặc DECIMAL theo đơn vị |
| `completed_orders` | Số đơn bán hoàn tất duy nhất ở grain đã thống nhất | INTEGER |
| `quality_status` | Đã đối soát/đang chờ/không đủ nguồn | STRING |
| `data_version` / `refreshed_at_utc` | Phiên bản công bố và thời điểm cập nhật | STRING / TIMESTAMP |

**Các giả định bắt buộc trong ví dụ:** mỗi đơn bán hoàn tất thuộc đúng một ngày, một cửa hàng và một kênh; hoàn tiền được ghi riêng theo ngày hoàn nhưng quy thuộc về **cửa hàng và kênh của đơn gốc**; tiền là VND chưa VAT; trường hợp giao dịch nhiều cửa hàng/kênh phải có quy tắc phân bổ riêng. Nếu một đơn có nhiều ngày/kênh, `completed_orders` không còn cộng đơn giản qua mọi nhóm và thiết kế phải thay đổi.

### Grain thấp và cao: đánh đổi không thể tránh

| Grain | Trả lời tốt | Không trả lời được nếu chỉ có bảng này |
|---|---|---|
| Dòng hàng bán | SKU, đơn, giá, giảm giá, đối soát từng giao dịch | Có thể chậm nếu mọi thẻ KPI truy vấn lại hàng triệu dòng |
| Ngày × cửa hàng × kênh | Doanh thu và đơn theo ngày, so sánh cửa hàng, tổng tháng nếu measure cộng được | Phân tích SKU hoặc nhóm khách hàng nếu không lưu thêm các chiều đó |
| Tháng × vùng | Tổng quan dài hạn và một số phân tích chiến lược | Đào đến ngày/cửa hàng nếu bảng không giữ được thông tin |

Một bảng tổng hợp **không thể tái tạo chi tiết đã loại bỏ**. Vì vậy phải giữ đường truy cập tới fact chi tiết cho người được phân quyền khi cần drill-through, giải thích chênh lệch hoặc tạo chỉ số mới.

## 5. Phân loại phép đo trước khi thực hiện SUM

Đây là bước quyết định chất lượng bảng tổng hợp. **Không phải cột số nào cũng được SUM qua mọi chiều và mọi kỳ.**

### 5.1. Phép đo cộng được (*additive*)

Các giá trị như doanh thu gộp, giảm giá, số tiền hoàn và số lượng dòng hàng bán thường cộng được **qua thời gian, cửa hàng, kênh** nếu dữ liệu có grain đúng, quy tắc dấu thống nhất và không có bản trùng.

Ví dụ tổng hoàn trong tháng có thể bằng tổng hoàn từng ngày nếu mỗi sự kiện hoàn được đếm đúng một lần, kỳ theo ngày hoàn và đơn vị tiền đã thống nhất.

### 5.2. Phép đo cộng có điều kiện (*semi-additive*)

**Tồn kho cuối ngày**, số dư tài khoản hoặc số khách hàng hoạt động *tại một thời điểm* có thể cộng qua sản phẩm/cửa hàng **tại cùng thời điểm**, nhưng không cộng qua nhiều ngày.

Ví dụ ngày 10/12 tồn cuối ngày của một SKU tại cửa hàng A là **10 chiếc**, ngày 11/12 là **8 chiếc**. Tổng `10 + 8 = 18` **không phải tồn kho hai ngày**. Nếu hỏi “tồn kho cuối kỳ” nên lấy trạng thái **tại mốc cuối kỳ**, trong khi “tồn kho bình quân ngày” có thể là `(10 + 8) / 2 = 9` chiếc nếu đúng hai ngày cần phân tích và đủ snapshot.

### 5.3. Phép đo không cộng được (*non-additive*)

Tỷ lệ chuyển đổi, biên lợi nhuận %, giá bán bình quân, AOV, mức tăng trưởng %, tỷ lệ hoàn và một số phép **distinct count** thường **không được SUM hoặc lấy trung bình đơn giản trên các giá trị đã tổng hợp**.

| Chỉ số | Cách lưu/khôi phục đúng | Lỗi thường gặp |
|---|---|---|
| Doanh thu thuần | Lưu `gross`, `discount`, `refund` và tính hiệu | Cộng doanh thu hai bảng có grain khác trước khi xử lý join |
| AOV theo đơn hoàn tất | `SUM(sales_after_discount) / SUM(completed_orders)` | Trung bình AOV từng cửa hàng không có trọng số |
| Tỷ lệ hoàn theo giá trị | `SUM(refund_amount) / SUM(sales_after_discount)` theo quy ước kỳ được duyệt | Trung bình tỷ lệ hoàn từng ngày |
| Conversion rate | `SUM(conversions) / SUM(eligible_sessions)` khi các nhóm không chồng lấn | Trung bình số % của các kênh |
| Biên lợi nhuận | `SUM(profit_amount) / SUM(revenue_amount)` | Trung bình biên lợi nhuận % từng SKU |
| Khách hàng duy nhất | Đếm distinct từ tập định danh có thể gộp qua kỳ, hoặc dùng cấu trúc/sketch được thiết kế phù hợp | Cộng số khách hàng duy nhất từng ngày rồi gọi là khách tháng |
| Tồn cuối tháng | Lấy snapshot cuối kỳ theo đúng phạm vi | Cộng tồn từ mọi ngày |

**Lưu tử số và mẫu số, chưa làm tròn khi tính ở tầng dữ liệu.** Chẳng hạn hai cửa hàng có AOV lần lượt **100.000 VND** với **1 đơn** và **500.000 VND** với **9 đơn**. Trung bình hai AOV là **300.000 VND**, nhưng AOV chung đúng là `(100.000 × 1 + 500.000 × 9) / (1 + 9) = 460.000 VND`. Chỉ nên làm tròn ở lớp trình bày theo chính sách.

**Distinct count qua kỳ:** khách A mua cả ngày 10 và 11 thì tổng số khách duy nhất của hai ngày phải đếm A **một lần**. Nếu chỉ lưu `daily_distinct_customers`, cộng các ngày sẽ đếm A hai lần. Hãy giữ tập ID có quyền kiểm soát, dùng bảng khách/ngày có thể tính lại distinct, hoặc công nghệ gần đúng được phê duyệt với sai số công bố rõ ràng.

## 6. Ví dụ xuyên suốt: từ dòng hàng đến tổng hợp ngày × cửa hàng × kênh

Toàn bộ dữ liệu trong phần này là **giả định phục vụ học tập**, không phải số liệu thực. Doanh nghiệp có hai cửa hàng `ST-01`, `ST-02`; hai kênh `POS`, `WEB`. Thời gian là **ngày nghiệp vụ Việt Nam**; tiền là **VND chưa VAT**; chỉ có các dòng bán trạng thái **completed** và hoàn trạng thái **approved**. Một đơn có thể có nhiều dòng sản phẩm, nhưng chỉ một ngày hoàn tất, một cửa hàng và một kênh.

### 6.1. Fact bán hàng chi tiết

| Dòng | Ngày bán | Cửa hàng | Kênh | Mã đơn | Mã dòng | Gộp | Giảm giá | Số lượng |
|---:|---|---|---|---|---|---:|---:|---:|
| 1 | 2026-12-10 | ST-01 | POS | P-101 | 1 | 1.000.000 | 100.000 | 2 |
| 2 | 2026-12-10 | ST-01 | POS | P-101 | 2 | 400.000 | 0 | 1 |
| 3 | 2026-12-10 | ST-01 | WEB | W-201 | 1 | 600.000 | 50.000 | 1 |
| 4 | 2026-12-10 | ST-02 | POS | P-102 | 1 | 800.000 | 80.000 | 2 |
| 5 | 2026-12-11 | ST-01 | POS | P-103 | 1 | 300.000 | 0 | 1 |
| 6 | 2026-12-11 | ST-02 | WEB | W-202 | 1 | 500.000 | 0 | 1 |
| 7 | 2026-12-11 | ST-02 | WEB | W-203 | 1 | 200.000 | 0 | 1 |
| **Tổng** | | | | | | **3.800.000** | **230.000** | **9** |

Có **7 dòng hàng** nhưng chỉ **6 đơn bán hoàn tất**: đơn `P-101` có hai dòng hàng. Giá trị bán sau giảm giá toàn bộ là `3.800.000 - 230.000 = 3.570.000 VND`. Nếu tính `COUNT(*)` của bảng dòng hàng và gọi là số đơn, sẽ sai từ 6 thành 7.

### 6.2. Fact hoàn tiền độc lập

| refund_id | Ngày hoàn | Cửa hàng quy thuộc | Kênh đơn gốc | Đơn gốc | Hoàn được duyệt |
|---|---|---|---|---|---:|
| R-01 | 2026-12-11 | ST-01 | POS | P-101 | 200.000 |
| R-02 | 2026-12-11 | ST-02 | POS | P-102 | 100.000 |
| **Tổng** | | | | | **300.000** |

Không có dòng bán mới nào của `ST-02 × POS` ngày 11/12, nhưng vẫn có hoàn tiền 100.000 VND. Nếu chỉ `LEFT JOIN` tiền hoàn vào **những nhóm có bán cùng ngày**, khoản hoàn này sẽ bị bỏ mất. Nếu nối hoàn của một đơn trực tiếp vào từng dòng hàng trước khi cộng, hoàn `R-01` có thể bị nhân **hai lần** vì đơn `P-101` có hai dòng.

### 6.3. Bảng tổng hợp mong đợi

| Ngày | Cửa hàng | Kênh | Gộp | Giảm giá | Hoàn | Thuần | Số đơn |
|---|---|---|---:|---:|---:|---:|---:|
| 2026-12-10 | ST-01 | POS | 1.400.000 | 100.000 | 0 | **1.300.000** | 1 |
| 2026-12-10 | ST-01 | WEB | 600.000 | 50.000 | 0 | **550.000** | 1 |
| 2026-12-10 | ST-02 | POS | 800.000 | 80.000 | 0 | **720.000** | 1 |
| 2026-12-11 | ST-01 | POS | 300.000 | 0 | 200.000 | **100.000** | 1 |
| 2026-12-11 | ST-02 | POS | 0 | 0 | 100.000 | **−100.000** | 0 |
| 2026-12-11 | ST-02 | WEB | 700.000 | 0 | 0 | **700.000** | 2 |
| **Tổng** | | | **3.800.000** | **230.000** | **300.000** | **3.270.000** | **6** |

Kiểm tra theo ngày:

- **10/12:** gộp 2.800.000, giảm giá 230.000, không có hoàn ⇒ thuần **2.570.000 VND**.
- **11/12:** gộp 1.000.000, giảm giá 0, hoàn 300.000 ⇒ thuần **700.000 VND**.
- **Cả hai ngày:** `2.570.000 + 700.000 = 3.270.000 VND`, khớp `3.800.000 - 230.000 - 300.000 = 3.270.000 VND`.

Ngày 11/12 có **một nhóm thuần âm** nhưng điều đó có thể hoàn toàn đúng theo quy tắc *hoàn ghi vào ngày hoàn*. Không tự xóa nhóm âm hoặc đổi ngày hoàn về ngày bán nếu nghiệp vụ chưa duyệt.

### 6.4. Giá trị đơn hàng bình quân và điều kiện phân tích

Nếu định nghĩa **AOV của các đơn bán hoàn tất trước ảnh hưởng hoàn tiền phát sinh theo ngày khác** là:

```text
AOV_sales = (Tổng doanh thu gộp - Tổng giảm giá) / Số đơn bán hoàn tất
          = 3.570.000 / 6
          = 595.000 VND/đơn
```

Ta tính từ **tử số và mẫu số tổng**, không lấy trung bình AOV của 6 nhóm. Không nên đặt tên `net_aov` nếu số tử chưa trừ hoàn theo quy tắc được duyệt. Nếu muốn AOV sau hoàn, phải xác nhận cách quy thuộc hoàn về đơn/kỳ, đặc biệt khi hoàn xuất hiện nhiều ngày sau đơn bán.

## 7. Xây bảng tổng hợp bằng SQL mà không làm nhân dòng

Thiết kế an toàn là **tổng hợp từng fact độc lập ở đúng grain**, rồi hợp nhất theo các khóa nhóm đã chuẩn. Trường hợp chỉ có hoàn tiền vẫn phải xuất hiện trong bảng đầu ra.

SQL sau đây là ví dụ có thể điều chỉnh theo hệ quản trị; giả định:

- `fact_sales_line` có mỗi **dòng hàng duy nhất**, đã dedupe và đã kiểm tra; `source_system`, `source_order_id` định danh đơn duy nhất trong phạm vi nguồn.
- Một đơn có đúng một `business_date`, `store_id` và `channel_id`, dù có nhiều dòng.
- `fact_refund_event` có mỗi sự kiện hoàn duy nhất, đã duyệt và quy thuộc đúng cửa hàng/kênh đơn gốc.
- Mọi tiền là DECIMAL chính xác cùng VND chưa VAT; dữ liệu ngày được xác định theo cùng timezone nghiệp vụ.

```sql
WITH sales_per_order AS (
    -- Gom dòng hàng thành một đơn để không đếm dòng thành đơn.
    SELECT
        business_date,
        store_id,
        channel_id,
        source_system,
        source_order_id,
        SUM(gross_amount_vnd) AS order_gross_vnd,
        SUM(discount_amount_vnd) AS order_discount_vnd,
        SUM(quantity_sold) AS order_units
    FROM fact_sales_line
    WHERE sale_status = 'completed'
    GROUP BY
        business_date, store_id, channel_id,
        source_system, source_order_id
),
sales_daily AS (
    SELECT
        business_date,
        store_id,
        channel_id,
        SUM(order_gross_vnd) AS gross_sales_vnd,
        SUM(order_discount_vnd) AS discount_vnd,
        SUM(order_units) AS units_sold,
        COUNT(*) AS completed_orders
    FROM sales_per_order
    GROUP BY business_date, store_id, channel_id
),
refund_daily AS (
    SELECT
        refund_business_date AS business_date,
        store_id,
        channel_id,
        SUM(refund_amount_vnd) AS refund_approved_vnd
    FROM fact_refund_event
    WHERE refund_status = 'approved'
    GROUP BY refund_business_date, store_id, channel_id
),
all_groups AS (
    -- UNION lấy cả các nhóm chỉ có hoàn, không chỉ nhóm có bán.
    SELECT business_date, store_id, channel_id FROM sales_daily
    UNION
    SELECT business_date, store_id, channel_id FROM refund_daily
)
SELECT
    g.business_date,
    g.store_id,
    g.channel_id,
    COALESCE(s.gross_sales_vnd, 0) AS gross_sales_vnd,
    COALESCE(s.discount_vnd, 0) AS discount_vnd,
    COALESCE(r.refund_approved_vnd, 0) AS refund_approved_vnd,
    COALESCE(s.gross_sales_vnd, 0)
      - COALESCE(s.discount_vnd, 0)
      - COALESCE(r.refund_approved_vnd, 0) AS net_sales_vnd,
    COALESCE(s.units_sold, 0) AS units_sold,
    COALESCE(s.completed_orders, 0) AS completed_orders
FROM all_groups AS g
LEFT JOIN sales_daily AS s
    ON g.business_date = s.business_date
   AND g.store_id = s.store_id
   AND g.channel_id = s.channel_id
LEFT JOIN refund_daily AS r
    ON g.business_date = r.business_date
   AND g.store_id = r.store_id
   AND g.channel_id = r.channel_id;
```

### Những tiền đề không được bỏ qua

1. **Grain cùng mức khi kết hợp:** mỗi CTE `sales_daily` và `refund_daily` phải có tối đa một dòng trên mỗi bộ (`business_date`, `store_id`, `channel_id`); nếu không, join vẫn có thể nhân dòng.
2. **Ngày bán khác ngày hoàn:** công thức trên phản ánh dòng tiền theo **ngày sự kiện**, không tự chuyển hoàn về ngày đơn gốc.
3. **COUNT đơn:** `COUNT(*)` ở `sales_daily` chỉ đúng vì `sales_per_order` có đúng một dòng trên mỗi đơn trong ngày/cửa hàng/kênh. Nếu một đơn xuất hiện ở nhiều nhóm, số đơn cộng qua nhóm có thể trùng.
4. **COALESCE có điều kiện:** trong câu truy vấn này, số 0 là **không có sự kiện thuộc một loại trong nhóm đã có ít nhất một sự kiện**, với giả định cả nguồn bán/hoàn đều **đầy đủ và đã kiểm tra**. Nếu nguyên một nguồn/batch chưa đến, không được dùng COALESCE để biến thiếu nguồn thành 0.
5. **Mỗi sự kiện đúng một lần:** SQL không tự loại retry, refund bị hủy duyệt hoặc dòng bán được sửa. Các bước chuẩn hóa và kiểm tra trước đó phải bảo đảm tính duy nhất.

Nếu yêu cầu thêm **nhóm sản phẩm**, việc hoàn tiền có thể không biết SKU được hoàn. Khi đó không tự chia số hoàn theo nhóm sản phẩm hoặc nhân nó lên tất cả nhóm; cần nguồn tham chiếu dòng hoàn và chính sách phân bổ được phê duyệt. Thiếu dữ liệu phân bổ là giới hạn chính thức của grain có thể cung cấp.

## 8. Bảng vật lý, materialized view hay tổng hợp trong semantic layer?

Có nhiều cách cung cấp kết quả tương đương về nghiệp vụ:

| Cách triển khai | Ưu điểm | Hạn chế | Khi cân nhắc |
|---|---|---|---|
| **VIEW SQL** | Một định nghĩa tập trung, thường luôn truy vấn dữ liệu nguồn cập nhật | Có thể tính lại toàn bộ ở mỗi lần đọc; phụ thuộc bộ tối ưu hóa | Truy vấn chưa nặng, ít người dùng, dễ thay đổi |
| **Bảng aggregate vật lý** | Có thể lập chỉ mục/partition, truy vấn nhanh, kiểm soát thời điểm công bố | Phải thiết kế làm mới, xử lý dữ liệu cũ và kiểm tra sai lệch | Dashboard được đọc lặp lại, phạm vi ổn định |
| **Materialized view** | Hệ quản trị có thể lưu kết quả và hỗ trợ cơ chế refresh | Cách refresh/giới hạn cập nhật tăng dần khác nhau theo nền tảng | Kho dữ liệu hỗ trợ và workload phù hợp |
| **Aggregation trong mô hình BI** | Giảm tính toán lại trong một số truy vấn; có thể giữ chi tiết để drill | Phụ thuộc cấu hình, dung lượng và quy tắc sử dụng aggregate của công cụ | Bộ dữ liệu được dùng chủ yếu trong một semantic model |
| **Bảng chuẩn bị sẵn cho nhóm nghiệp vụ** | Dữ liệu, nhãn và KPI phù hợp người dùng; đơn giản hóa self-service | Dễ nhân bản logic hoặc lộ dữ liệu nếu tạo quá nhiều mart riêng | Nhóm nghiệp vụ cần self-service có kiểm soát |

**Tốc độ phải được đo, không suy đoán.** Một view với kho cột tối ưu có thể đủ nhanh; một bảng aggregate không có khóa, partition hoặc lịch refresh đúng vẫn có thể chậm hay sai.

Quyết định nên dựa trên: số dòng nguồn, số truy vấn và mức đồng thời, độ trễ được phép, yêu cầu cập nhật kỳ cũ, quyền truy cập, chi phí xử lý/lưu trữ, khả năng duy trì và mức chi tiết cần drill.

## 9. Khi nào tạo nhiều mức aggregate?

Ví dụ có bảng ngày × cửa hàng × kênh và dashboard lãnh đạo chủ yếu xem **tháng × vùng**. Có thể:

1. **Chỉ giữ aggregate theo ngày:** khi số dòng đã nhỏ, tổng hợp theo tháng bằng semantic measure không tốn kém.
2. **Thêm aggregate tháng × vùng:** khi số truy vấn lớn và thực sự cần cải thiện hiệu năng; định nghĩa rõ cách xác định vùng (vùng tại thời điểm giao dịch hay vùng hiện hành).
3. **Giữ bảng chi tiết và dùng cơ chế tự chuyển mức tổng hợp:** nếu nền tảng cho phép, bảo đảm engine chỉ dùng bảng aggregate khi các chiều/measure của truy vấn được hỗ trợ chính xác.

Một aggregate phục vụ câu hỏi vùng cần xử lý **lịch sử tổ chức**. Ví dụ cửa hàng chuyển vùng từ tháng 7:

- “Doanh thu theo vùng **tại thời điểm bán**”: xác định `region_id` dựa trên phiên bản dimension hiệu lực ở ngày giao dịch.
- “Doanh thu theo vùng **hiện hành**”: gắn vào cấu trúc tổ chức ở thời điểm xem báo cáo.

Không thể tự động coi hai cách phân vùng là tương đương. Nếu một aggregate đã lưu sẵn `region_id` và tổ chức đổi cơ cấu, cần biết **có phải tái tính** hay không, và bản báo cáo đã công bố cần lưu phiên bản như thế nào.

### Lưới tổng hợp (*aggregation lattice*) cần tiết chế

Nếu có 4 chiều (ngày, cửa hàng, kênh, sản phẩm), lý thuyết có nhiều tổ hợp cấp độ. Nhưng **không cần tạo một bảng cho mọi tổ hợp**; hãy ưu tiên truy vấn có lợi ích thực, chọn mức grain đủ linh hoạt, tránh tạo bảng bị dùng rất ít hoặc chứa tỷ lệ không thể tổng hợp lại.

Việc thêm chiều mới vào aggregate có thể làm **tăng cardinality** và số dòng đáng kể. Để xem theo sản phẩm từ bảng chỉ có ngày × cửa hàng × kênh, không thể tự phân bổ doanh thu về sản phẩm nếu không trở về fact chi tiết hoặc tạo aggregate khác có sản phẩm ở grain.

## 10. Cập nhật bảng tổng hợp mà không mất số liệu đến muộn

Bảng aggregate là **dữ liệu dẫn xuất**, không phải nguồn gốc. Khi fact bán, hoàn hoặc dimension liên quan thay đổi, các nhóm tổng hợp chịu ảnh hưởng phải được tính lại. Có ba cách vận hành thông dụng:

### 10.1. Tính lại toàn bộ (*full rebuild*)

Đọc toàn bộ dữ liệu chuẩn, tính lại bảng aggregate rồi công bố sau khi kiểm tra. Dễ suy luận và phù hợp dữ liệu nhỏ/trung bình, nhưng chi phí có thể cao. Nên xây bản mới ở staging và **chuyển phiên công bố có kiểm soát** thay vì để dashboard đọc bảng đang xóa/nạp dở.

### 10.2. Tính lại các phân vùng bị ảnh hưởng (*partition rebuild*)

Khi nguồn cung cấp thông tin về bản ghi mới/sửa và ngày sự kiện liên quan, xác định **các ngày/cửa hàng/kênh bị ảnh hưởng**, sau đó tính lại từ fact chuẩn cho các phân vùng ấy. Đây thường là cách an toàn hơn việc cộng phần chênh thiếu kiểm soát.

Ví dụ ngày 12/12 nhận khoản hoàn muộn **100.000 VND** thực tế có `refund_business_date = 2026-12-11`. Dù batch nhận lúc 12/12, nhóm ngày **11/12** phải được tính lại; nếu chỉ xây nhóm ngày nạp 12/12, báo cáo theo ngày sự kiện sẽ sai.

### 10.3. Cập nhật chênh lệch (*delta/incremental maintenance*)

Có thể cộng/chỉnh phần delta vào aggregate nếu có **danh sách thay đổi đáng tin, event ID duy nhất, khả năng rollback, xử lý upsert/delete và sửa dữ liệu cũ**. Một đơn được sửa từ 300.000 thành 250.000 VND **không có nghĩa cộng thêm 250.000**; phải trừ giá trị cũ hoặc tái tính nhóm nguồn liên quan. Nếu đơn chuyển ngày/cửa hàng/kênh, cần cập nhật **cả nhóm cũ và nhóm mới**.

| Tình huống | Phân vùng tối thiểu cần xem lại |
|---|---|
| Thêm đơn bán ngày D | Ngày bán D × cửa hàng × kênh |
| Hoàn muộn ngày R nhưng nạp ngày N | Ngày hoàn R, không mặc định ngày nạp N |
| Sửa gộp/giảm giá đơn cũ | Ngày bán gốc và nhóm liên quan |
| Đổi thuộc tính cửa hàng trong SCD Type 2 | Các aggregate có lưu thuộc tính/vùng theo phiên bản bị tác động |
| Nguồn phát hiện retry đã nạp hai lần | Nhóm chứa bản bị trùng và các kỳ liên quan |
| Đổi định nghĩa KPI | Tất cả kỳ và nhóm trong phạm vi phiên bản KPI cần tái tính |

### Ví dụ thao tác công bố theo phân vùng

```text
1. Chốt danh sách ngày và khóa nhóm bị ảnh hưởng từ dữ liệu thay đổi.
2. Tái tính kết quả từ fact chuẩn vào bảng staging có run_id riêng.
3. Kiểm tra tính duy nhất khóa, phép đo, số nhóm và đối soát theo ngày.
4. Thay thế phân vùng/bản dữ liệu công bố trong giao dịch an toàn nếu hỗ trợ.
5. Chỉ ghi watermark/run SUCCESS khi toàn bộ công bố hoàn tất.
6. Cập nhật metadata: refreshed_at, data_version, kỳ đã tái tính.
7. Nếu lỗi: giữ bản đã duyệt trước, hiển thị trạng thái dữ liệu cũ và cảnh báo.
```

Tuyệt đối không ghi thêm các dòng aggregate mới vào bảng đã có khóa trùng mà không thay thế/upsert theo bản công bố. **Một pipeline chạy lại phải cho cùng kết quả** (*idempotency*) trên cùng dữ liệu nguồn và cùng phiên bản quy tắc.

## 11. Chất lượng và đối soát từ fact đến aggregate

Khi tổng hợp, lỗi có thể phát sinh ngay cả khi fact đầu vào đã sạch: `JOIN` nhân dòng, nhóm hoàn-only bị mất, một tháng thiếu ngày, một nguồn chưa chốt bị coi là 0, hoặc nhóm theo kênh nguồn khác với chuẩn KPI.

Thiết kế nên có ít nhất các phép kiểm sau:

| Kiểm soát | Cách kiểm tra | Dấu hiệu không đạt |
|---|---|---|
| **Khóa duy nhất của aggregate** | Mỗi (`business_date`, `store_id`, `channel_id`) một dòng trong bản công bố | Trùng nhóm sau merge/retry |
| **Tổng tiền xuyên lớp** | `SUM(gross)`, `SUM(discount)`, `SUM(refund)` và `SUM(net)` khớp fact theo cùng kỳ/phạm vi | Sai giá trị hoặc dấu hoàn |
| **Đơn hàng, không phải dòng hàng** | Số đơn theo định nghĩa hợp lệ và thống nhất giữa fact–aggregate | `COUNT(lines)` bị coi là `COUNT(orders)` |
| **Không mất nhóm chỉ có hoàn** | Kiểm tra tập khóa của fact hoàn trừ tập khóa bán | Nhóm hoàn không xuất hiện trong aggregate |
| **Bao phủ ngày và đơn vị** | So expected calendar/active stores/sources với batch đầy đủ | Thiếu hẳn cửa hàng hoặc ngày mà tổng vẫn nhìn bình thường |
| **Kiểu và trạng thái** | Tiền DECIMAL, ngày/currency/loại giao dịch nhất quán | NULL giả 0, trộn VAT, trộn ngoại tệ |
| **Mô hình join** | Tổng/số dòng trước và sau gắn dimension; kiểm tra lịch sử | Nhân doanh thu do SCD2 hoặc many-to-many |
| **Tỷ lệ và distinct** | Tính lại từ tử/mẫu và ID ở grain phù hợp | AOV trung bình sai, số khách trùng khi cộng ngày |
| **Độ mới** | Có giờ nguồn chốt, giờ batch, giờ semantic refresh | Dashboard đang hiển thị batch chưa đủ |
| **Quyền** | Người dùng chỉ được truy cập đúng cửa hàng/vùng | Aggregate tổng toàn chuỗi vô tình vượt quyền |

**Ví dụ đối soát từ bộ dữ liệu ở phần 6:**

```text
Fact sale lines:
  gross = 3.800.000 VND
  discount = 230.000 VND
  completed orders = 6 (distinct ở grain đơn)

Fact refund events:
  approved refunds = 300.000 VND

Aggregate daily-store-channel:
  gross = 3.800.000 VND
  discount = 230.000 VND
  approved refunds = 300.000 VND
  net = 3.270.000 VND
  completed orders = 6
  groups = 6 (gồm 1 nhóm chỉ có hoàn)
```

Chênh lệch **0** ở bộ mẫu là mục tiêu kiểm tra kỹ thuật của ví dụ, không mặc định mọi doanh nghiệp phải có dữ liệu hoàn hảo ở mọi thời điểm. Với dữ liệu thực, tiêu chí chấp nhận chênh lệch cần do **chủ KPI và chủ dữ liệu** phê duyệt, đồng thời không bỏ qua lỗi nghiêm trọng về nhóm/tiền/đơn vị ngay cả khi tỷ lệ chênh nhỏ.

### Phân biệt “0 thực tế” với “thiếu nguồn”

Không có dòng bán trong một nhóm đã được kiểm tra đầy đủ **có thể** cho phép 0 ở thành phần bán. Nhưng khi thiếu trọn nguồn POS hoặc dữ liệu hoàn, không thể dùng `COALESCE(...,0)` để kết luận không phát sinh. Bảng serving nên có `quality_status` và bảng kiểm soát bao phủ theo nguồn × kỳ × đơn vị; nếu nhóm chưa đủ, **chặn xuất bản KPI chính thức hoặc gắn trạng thái chưa chốt** theo chính sách.

## 12. Lịch sử, ngày hiệu lực và thiết kế snapshot

Bảng tổng hợp theo dòng giao dịch và bảng snapshot trạng thái là hai sản phẩm khác nhau.

### 12.1. Doanh thu: dữ liệu dòng chảy

Doanh thu là chỉ số luồng trong một khoảng thời gian. Nếu đã xử lý đúng trạng thái, currency và trùng, doanh thu tháng có thể là tổng doanh thu theo ngày. Khi có điều chỉnh kỳ cũ, chạy lại partition bị ảnh hưởng và ghi phiên bản dữ liệu.

### 12.2. Tồn kho: dữ liệu tại một thời điểm

Tồn kho cuối ngày cần bảng `fact_inventory_daily_snapshot` có grain (`business_date`, `store_id`, `product_id`) và giá trị `closing_qty`. Ví dụ:

| Ngày | Cửa hàng | SKU | closing_qty |
|---|---|---|---:|
| 2026-12-10 | ST-01 | SKU-A | 10 |
| 2026-12-11 | ST-01 | SKU-A | 8 |

Tồn cuối kỳ 11/12 = **8**, không phải `10 + 8 = 18`. Nếu cần bình quân 2 ngày, có thể tính **9** theo đúng phạm vi và số ngày có dữ liệu. Nếu thiếu snapshot 11/12 thì **không tự lấy 10 làm tồn cuối kỳ** trừ khi chính sách ước lượng/forward-fill được công bố rõ và tách khỏi số thực tế.

### 12.3. Dimension lịch sử và thay đổi cơ cấu

Nếu bảng store-region có SCD Type 2, hợp đồng aggregate phải nói rõ đang dùng:

- **Vùng tại thời điểm giao dịch:** dùng phiên bản dimension khớp ngày sự kiện.
- **Vùng hiện hành:** có thể khác với vùng lịch sử; nếu materialize sẵn theo vùng hiện hành, thay đổi cơ cấu có thể buộc tái tính lịch sử aggregate theo cách nhìn mới.

Không gắn mã vùng hiện hành vào bảng aggregate lịch sử rồi tuyên bố đây là số liệu “theo vùng lúc bán”. Thời điểm nghiệp vụ, ngày nạp và ngày công bố phải phân biệt để giải thích các con số thay đổi.

## 13. Tối ưu hiệu năng: giảm dữ liệu đọc, không đánh đổi tính đúng

Các kỹ thuật cần đánh giá theo nền tảng và đặc tính truy vấn:

| Kỹ thuật | Khi hữu ích | Cẩn trọng |
|---|---|---|
| **Partition theo ngày/tháng** | Truy vấn và làm mới thường lọc theo thời gian | Phân vùng quá nhỏ gây chi phí metadata/điều phối |
| **Clustering/sort/index** | Truy vấn hay lọc theo cửa hàng, kênh hoặc nhóm | Khác nhau theo SQL engine và cách lưu cột/hàng |
| **Materialization** | Cùng phép tổng hợp được hỏi lặp lại | Freshness và cơ chế refresh/rebuild |
| **Incremental refresh** | Dữ liệu lớn, đa số kỳ cũ ổn định | Không bỏ sót hoàn/sửa nguồn đến muộn |
| **Aggregate awareness** | Công cụ có thể chọn aggregate hay fact tùy truy vấn | Measure/chiều không hỗ trợ phải quay về fact, tránh tổng sai |
| **Cache phù hợp** | Nhiều người đọc kết quả tương tự | Cache cũ sau khi KPI/dữ liệu thay đổi |
| **Giảm cardinality của grain** | Dashboard chỉ cần cấp ngày/cửa hàng/kênh | Không làm mất chiều bắt buộc cho quyết định |

**Đánh giá với workload đại diện**: đo thời gian truy vấn ở p50/p95, số dòng/quét và chi phí, thời gian refresh, tỉ lệ truy vấn dùng aggregate và số lỗi đối soát. Một bảng có ít dòng hơn không bảo đảm nhanh hơn nếu phép nối, lọc hoặc truy cập mạng mới là nút thắt.

Không vì hiệu năng mà bỏ những nhóm có tiền âm, khách “unknown”, sự kiện hoàn đến muộn hoặc nguồn chưa đủ. Tối ưu là **tái tổ chức công việc tính toán** chứ không phải **thay đổi ý nghĩa kinh doanh** của số liệu.

## 14. Cách sử dụng bảng chuẩn bị sẵn trong Excel, Power BI, Tableau và Looker

| Công cụ | Cách sử dụng hữu ích | Lưu ý bảo toàn kết quả |
|---|---|---|
| **Excel / Power Query / PivotTable** | Tải bảng ngày × cửa hàng × kênh đã chuẩn để lập báo cáo; mở chi tiết khi có quyền | Không tạo thêm bản tính KPI khác nghĩa; mã cửa hàng kiểu Text, dữ liệu ngày và tiền đúng kiểu; refresh có kiểm soát |
| **Power BI** | Tạo semantic model với fact aggregate ở grain rõ và dimension ngày/cửa hàng/kênh; dùng measure để tính tỷ lệ từ tử/mẫu | Kiểm tra quan hệ một–nhiều, RLS, dòng hoàn-only, refresh và mức chi tiết drill-through |
| **Tableau** | Dùng nguồn aggregate phù hợp dashboard, liên kết tới dữ liệu chi tiết có phân quyền; khai báo calculation đúng | Phân biệt tỷ lệ tính lại với trung bình tỷ lệ; tránh join nhân dòng |
| **Looker** | Dùng bảng chuẩn và LookML/measure có grain/khóa rõ; khi có bảng aggregate phải bảo đảm chỉ chọn cho truy vấn tương thích | Kiểm thử số liệu khi drill, distinct, kết hợp chiều khác mức và quyền Explore |

**Không có bảng tổng hợp nào tự bảo đảm quyền truy cập.** Một trưởng vùng có thể được phép xem tổng vùng của mình, nhưng không được xem doanh thu cửa hàng khác khi drill. Dữ liệu tổng đã chuẩn và dữ liệu chi tiết cần có quy tắc phân quyền tương thích; không cung cấp file Excel toàn chuỗi chỉ vì dashboard gốc có RLS.

**Tài liệu ngữ nghĩa** nên chỉ rõ nguồn của mỗi measure: `net_sales_vnd = SUM(mart.net_sales_vnd)` khi grain/phạm vi phù hợp; `AOV_sales = SUM(mart.gross_sales_vnd - mart.discount_vnd) / SUM(mart.completed_orders)`; còn khách hàng duy nhất xuyên kỳ phải truy vấn cấu trúc giữ ID hoặc giải pháp distinct chuyên dụng, không chỉ `SUM(daily_unique_customers)`.

## 15. Quy trình triển khai và nghiệm thu từng bước

Một chu kỳ thực tế có thể gồm tám bước:

1. **Thu thập 5–10 truy vấn quan trọng nhất:** người dùng, KPI, kỳ, bộ lọc, drill-through và mục tiêu tốc độ. Ghi lại baseline hiệu năng của fact chi tiết.
2. **Chốt hợp đồng bảng:** grain, khóa, danh sách chiều, các phép đo gốc, cờ trạng thái, nguồn, ngày hiệu lực và quyền.
3. **Xác minh tính cộng được:** phân loại từng measure, định nghĩa tỷ lệ bằng tử/mẫu, kiểm tra distinct và snapshot.
4. **Triển khai nguồn chuẩn:** fact bán/hoàn được dedupe, đối soát, ánh xạ mã/thời gian/currency; không biến lỗi nguồn thành 0.
5. **Tạo serving view/bảng:** sử dụng phép biến đổi duy nhất, hỗ trợ nhóm chỉ hoàn; giữ đường tới fact chi tiết và bảng kiểm soát chất lượng.
6. **Kiểm tra ở nhiều cấp:** theo ngày/cửa hàng/kênh, theo tháng, tổng toàn chuỗi, ca biên hoàn muộn, thiếu nguồn, cửa hàng đổi vùng và sự kiện hủy/sửa.
7. **Đo workload và chi phí:** thời gian truy vấn, thời gian refresh, dung lượng, độ ổn định; chỉ materialize hoặc tạo cấp tổng hợp bổ sung khi có căn cứ.
8. **Vận hành và quản trị thay đổi:** job có run log, lịch chốt, xử lý backfill, cảnh báo, phiên bản KPI, chủ sở hữu và thông báo sửa dữ liệu lịch sử.

Một bản **Definition of Done** cho bảng tổng hợp: truy vấn yêu cầu chạy đúng, khóa duy nhất, tiền/count khớp nguồn, không mất nhóm, xử lý kỳ cũ, có cơ chế khi nguồn thiếu, đáp ứng quyền và được chủ KPI nghiệm thu. “Chạy SQL không lỗi” chưa đủ điều kiện phát hành.

### Vai trò và điểm quyết định

| Vai trò | Quyết định/trách nhiệm |
|---|---|
| **Chủ KPI nghiệp vụ** | Phê duyệt công thức, ngày ghi nhận, phạm vi, khả năng so sánh số liệu |
| **Data owner** | Xác nhận nguồn, lịch chốt, chất lượng và mapping |
| **Data engineer** | Pipeline, bảng vật lý, tính lại partition, idempotency, đối soát |
| **BI developer / semantic owner** | Measure, bộ lọc, drill, quyền và trạng thái trên dashboard |
| **Vận hành dữ liệu/IT** | Lịch refresh, giám sát, cảnh báo, chi phí và khôi phục |
| **Người dùng nghiệm thu** | Kiểm tra kết quả, tốc độ và cách diễn giải theo tình huống thực tế |

## 16. Bài thực hành: đề xuất aggregate cho báo cáo bán hàng

**Tình huống độc lập, không cộng chung với ví dụ ở phần 6.** Một công ty có hai cửa hàng `S1` và `S2`, hai kênh `POS`/`WEB`. Báo cáo cần hiển thị **doanh thu thuần theo ngày sự kiện × cửa hàng × kênh**. Đơn chỉ có một ngày/cửa hàng/kênh; mỗi dòng bán là một dòng hàng; hoàn tiền đã duyệt gán vào ngày hoàn và kênh của đơn gốc. Mọi giá trị **VND chưa VAT**, không có ngoại tệ; nguồn đã đối soát và dữ liệu đầy đủ trong hai ngày.

### Bảng bán chi tiết

| Ngày | Cửa hàng | Kênh | Đơn | Dòng | Gộp | Giảm giá |
|---|---|---|---|---|---:|---:|
| 2026-12-14 | S1 | POS | A-01 | 1 | 500.000 | 50.000 |
| 2026-12-14 | S1 | POS | A-01 | 2 | 300.000 | 0 |
| 2026-12-14 | S1 | WEB | B-01 | 1 | 400.000 | 0 |
| 2026-12-14 | S2 | POS | A-02 | 1 | 600.000 | 60.000 |
| 2026-12-15 | S2 | WEB | B-02 | 1 | 200.000 | 0 |

### Bảng hoàn tiền

| refund_id | Ngày hoàn | Cửa hàng | Kênh của đơn gốc | Số hoàn |
|---|---|---|---|---:|
| RF-01 | 2026-12-15 | S1 | POS | 100.000 |
| RF-02 | 2026-12-15 | S2 | POS | 50.000 |

**Nhiệm vụ:**

1. Đề xuất grain, khóa duy nhất, trường và công thức cho bảng tổng hợp phục vụ dashboard.
2. Tính các nhóm ngày × cửa hàng × kênh, **không làm mất hai nhóm chỉ có hoàn**.
3. Tính tổng gộp, giảm giá, hoàn, thuần theo từng ngày và toàn kỳ. Đếm đúng số đơn thay vì số dòng hàng.
4. Tính **AOV của đơn bán hoàn tất trước ảnh hưởng hoàn tiền**, sử dụng tử số và mẫu số thích hợp.
5. Đề xuất ít nhất **sáu kiểm tra dữ liệu** và chỉ ra vì sao không thể lấy `AVG(net_sales_vnd)` làm “AOV”.
6. Giả sử ngày 16/12 một sự kiện hoàn **30.000 VND** mới tới, nhưng `refund_business_date` thực tế là 15/12 và thuộc `S2 × WEB`. Xác định những phân vùng/nhóm cần tính lại, cách kiểm tra và tổng thuần toàn kỳ mới. Không cộng khoản hoàn vào ngày nạp 16/12.
7. Nêu hai tình huống nên dùng **bảng view thay vì materialize**, và hai tình huống có thể cần bảng tổng hợp vật lý.

### Gợi ý tự đối chiếu

**Sau khi tổng hợp lần đầu:**

| Ngày | Cửa hàng | Kênh | Gộp | Giảm giá | Hoàn | Thuần | Số đơn |
|---|---|---|---:|---:|---:|---:|---:|
| 2026-12-14 | S1 | POS | 800.000 | 50.000 | 0 | **750.000** | 1 |
| 2026-12-14 | S1 | WEB | 400.000 | 0 | 0 | **400.000** | 1 |
| 2026-12-14 | S2 | POS | 600.000 | 60.000 | 0 | **540.000** | 1 |
| 2026-12-15 | S1 | POS | 0 | 0 | 100.000 | **−100.000** | 0 |
| 2026-12-15 | S2 | POS | 0 | 0 | 50.000 | **−50.000** | 0 |
| 2026-12-15 | S2 | WEB | 200.000 | 0 | 0 | **200.000** | 1 |
| **Tổng** | | | **2.000.000** | **110.000** | **150.000** | **1.740.000** | **4** |

- Ngày 14/12: thuần **1.690.000 VND** (`1.800.000 - 110.000`); ngày 15/12: thuần **50.000 VND** (`200.000 - 150.000`); cả kỳ **1.740.000 VND**.
- Số đơn hoàn tất = **4**, không phải 5 dòng hàng. AOV bán trước hoàn = `(2.000.000 - 110.000) / 4 = 472.500 VND/đơn`.
- Hoàn mới 30.000 VND thuộc **15/12 × S2 × WEB**, vì thế tổng thuần của nhóm này còn **170.000 VND**, ngày 15/12 còn **20.000 VND**, toàn kỳ còn **1.710.000 VND**. Trước khi công bố lại, kiểm tra `refund_id` duy nhất, fact hoàn đã đối soát và nhóm bị ảnh hưởng được thay thế an toàn.
- Các kiểm tra cốt lõi: khóa nhóm không trùng; fact bán được dedupe theo dòng; số đơn distinct đúng grain; nhóm refund-only tồn tại; gộp/giảm/hoàn/thuần khớp fact; nguồn đủ ngày/cửa hàng; kỳ và tiền tệ đúng; phân quyền và rerun không nhân số.

## 17. Checklist trước khi công bố dữ liệu tổng hợp

- [ ] Có **câu hỏi kinh doanh, KPI, mức chi tiết cần xem và mức drill-through** được chốt.
- [ ] Grain của fact chi tiết, fact hoàn, snapshot và aggregate được mô tả rõ bằng một câu cho mỗi bảng.
- [ ] Khóa duy nhất được xác định theo grain và **đã kiểm thử**.
- [ ] Phép đo được phân loại **additive, semi-additive, non-additive** trước khi viết SUM, AVG hoặc distinct.
- [ ] Các tỷ lệ có **tử số/mẫu số**, chính sách làm tròn và phạm vi có thể cộng phù hợp.
- [ ] Bảng tổng hợp giữ được **nhóm chỉ có hoàn**, số âm hợp lệ và sự kiện đến muộn.
- [ ] Lịch sử dimension và lựa chọn **cơ cấu tại thời điểm vs hiện hành** được nêu minh bạch.
- [ ] Nguồn chưa đầy đủ không bị thay bằng 0; có **bảng bao phủ, trạng thái chất lượng và chính sách chặn/phát hành**.
- [ ] Đối soát fact → aggregate theo **cùng kỳ, cùng phạm vi, cùng trạng thái và cùng đơn vị**, gồm số dòng, số đơn và số tiền.
- [ ] Lịch refresh, watermark, xử lý **partition rebuild, retry, backfill** và phiên bản dữ liệu rõ ràng.
- [ ] Có **đường truy cập dữ liệu chi tiết được phân quyền** khi người dùng cần giải thích chênh lệch.
- [ ] Hiệu năng được đo bằng workload thực tế, không dựa vào số dòng giảm trên lý thuyết.
- [ ] Các bảng Excel, Power BI, Tableau và Looker dùng **cùng định nghĩa KPI, quyền xem và nhãn thời điểm dữ liệu**.
- [ ] Có chủ KPI, data owner, người vận hành, bằng chứng kiểm thử và quy trình phê duyệt khi thay đổi logic.

Một bảng tổng hợp tốt không chỉ làm dashboard mở nhanh hơn; nó biến một định nghĩa nghiệp vụ thành **sản phẩm dữ liệu có grain, điều kiện cộng, chất lượng, lịch cập nhật và trách nhiệm rõ ràng**. Bằng cách giữ dữ liệu chi tiết để đối soát, chuẩn bị sẵn đúng cấp độ thường hỏi và tính lại an toàn khi nguồn đổi, kho dữ liệu trở thành nền tảng đáng tin cho quyết định kinh doanh thay vì một tập bảng chứa những tổng số khó giải thích.
