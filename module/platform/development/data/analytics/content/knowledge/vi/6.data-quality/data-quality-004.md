# Đối soát tổng số, tổng giá trị và quan hệ giữa các bảng

Trong **DATA_ANALYTICS**, trước khi dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc hay dự báo, người phân tích cần biết các con số **có phản ánh cùng một thực tế kinh doanh hay không**. Một báo cáo có thể chạy không lỗi, biểu đồ có thể trông hợp lý, nhưng tổng số yêu cầu, tổng tiền hoặc quan hệ giữa các bảng vẫn sai vì trùng bản ghi, thiếu dữ liệu, khác định nghĩa hay phép nối không đúng.

**Đối soát dữ liệu (data reconciliation)** là quá trình kiểm tra có hệ thống xem số lượng, giá trị và quan hệ giữa các nguồn có tuân theo những quy tắc đã xác định hay không. Bài thuộc chương **Chất lượng dữ liệu** này hướng dẫn ba hướng đối soát cốt lõi: **tổng số**, **tổng giá trị** và **tính toàn vẹn quan hệ**, cách truy nguyên sai lệch và cách công bố mức độ đáng tin của dữ liệu.

> **Thông điệp chính:** Không phải mọi tổng số đều phải bằng nhau. Chỉ đối chiếu bằng dấu `=` khi hai vế có **cùng đối tượng, đơn vị đo, trạng thái, thời gian, tiền tệ và quy tắc nghiệp vụ**. Nếu không, điều cần kiểm tra là một **quy tắc chuyển đổi** được giải thích rõ ràng, chứ không phải ép hai con số trùng nhau.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **grain** — một dòng đại diện cho một người dùng, yêu cầu, lần thanh toán hay lần hoàn tiền.
2. Phân biệt **tổng số bản ghi**, **số thực thể duy nhất** và **số bản ghi ở trạng thái nghiệp vụ cụ thể**.
3. Viết phương trình đối soát tổng giá trị có xét trạng thái, hoàn tiền, đơn vị tiền tệ và thời điểm chốt.
4. Phát hiện khóa trùng, khóa mồ côi, sai quan hệ một-nhiều và hiện tượng **fan-out** do `JOIN`.
5. Dùng SQL và pandas để tổng hợp về cùng grain trước khi so sánh, lưu bằng chứng và danh sách sai lệch.
6. Đặt ngưỡng kiểm tra, xác định mức ảnh hưởng đến KPI và xử lý sai lệch mà không tự động loại bỏ dữ liệu.

## 2. Đối soát là gì, khác gì với làm sạch?

**Làm sạch dữ liệu (data cleaning)** xử lý hoặc gắn cờ lỗi của bản ghi: định dạng ngày sai, ký tự thiếu, dòng lặp, giá trị ngoài miền. **Đối soát** xem một hoặc nhiều tập dữ liệu, sau các bước xử lý, còn **nhất quán với nhau và với quy tắc nghiệp vụ** hay không. Hai hoạt động liên quan chặt chẽ nhưng không thay thế nhau.

Ví dụ, một bảng thanh toán không có `payment_id` trùng và mọi số tiền đều không âm vẫn có thể sai nếu:

- Một khoản thanh toán bị **thiếu** so với hệ thống giao dịch nguồn.
- Thanh toán **thất bại** bị tính nhầm là tiền đã thu.
- Hai khoản thanh toán hợp lệ của cùng một yêu cầu bị **nối với hai dòng hoàn tiền**, khiến tổng tiền bị nhân đôi.
- Kỳ báo cáo lọc theo ngày **tạo yêu cầu**, còn kỳ tham chiếu lọc theo ngày **thanh toán**, khiến hai tập không tương đương.
- Giá trị được so sánh là **giá trị yêu cầu**, **tiền đã thu** và **doanh thu kế toán** dù ba khái niệm không đồng nhất.

Đối soát cần diễn ra theo trình tự: **định nghĩa kỳ vọng → tính từng phía độc lập → so sánh → khoanh vùng sai lệch → đánh giá ảnh hưởng → quyết định xử lý → ghi bằng chứng**. Việc phát hiện chênh lệch chưa đủ để kết luận bên nào sai.

## 3. Tình huống xuyên suốt: yêu cầu, thanh toán và hoàn tiền

Giả sử một nền tảng cho thuê **giả định** có bốn tập dữ liệu. Tất cả mã, trạng thái, thời điểm và số tiền bên dưới chỉ dùng để minh họa; chúng **không khẳng định cấu trúc hay số liệu thực của bất kỳ sản phẩm nào**.

Để tập trung vào logic đối soát, ta giả định:

- Dữ liệu được chốt tại **cùng mốc thời gian T** và toàn bộ giao dịch liên quan đã được nạp đầy đủ.
- Mọi giá trị là **VND**, lưu dưới dạng **số nguyên đồng**, không có chênh lệch tỷ giá hay phí thanh toán.
- Yêu cầu `confirmed` đã được thu đủ **giá trị gộp**; yêu cầu `cancelled` không có khoản thu thành công. Đây là **quy tắc đơn giản cho ví dụ**, không phải quy luật luôn đúng của ngành cho thuê.
- Khoản `refunds` ở trạng thái `completed` được hoàn từ khoản đã thu, không phải một khoản thu âm trong `payments`.
- Một yêu cầu có thể có **nhiều lần thu tiền**, và có thể có **nhiều lần hoàn tiền**; một người dùng cũng có thể có nhiều yêu cầu.

### 3.1. Bảng người dùng — một dòng mỗi người

| user_id | segment |
| --- | --- |
| u01 | returning |
| u02 | new |
| u03 | new |

Grain của `users` là **một người dùng (`user_id`)**. Có **3 người dùng** trong ví dụ.

### 3.2. Bảng yêu cầu — một dòng mỗi yêu cầu

| request_id | user_id | status | request_amount_vnd |
| --- | --- | --- | ---: |
| r101 | u01 | confirmed | 1.200.000 |
| r102 | u02 | confirmed | 800.000 |
| r103 | u01 | cancelled | 500.000 |
| r104 | u03 | confirmed | 1.000.000 |

Grain của `rental_requests` là **một yêu cầu (`request_id`)**. Có **4 yêu cầu**, trong đó **3 confirmed** và **1 cancelled**; tổng số tiền được ghi trên tất cả yêu cầu là **3.500.000 VND**, còn **tổng giá trị yêu cầu confirmed** là **3.000.000 VND**.

### 3.3. Bảng thanh toán — một dòng mỗi giao dịch thanh toán

| payment_id | request_id | status | amount_vnd |
| --- | --- | --- | ---: |
| p01 | r101 | captured | 700.000 |
| p02 | r101 | captured | 500.000 |
| p03 | r102 | captured | 800.000 |
| p04 | r104 | captured | 1.000.000 |
| p05 | r103 | failed | 500.000 |

Grain của `payments` là **một giao dịch (`payment_id`)**. Có **5 giao dịch**, nhưng chỉ **4 giao dịch captured**, thuộc **3 yêu cầu**. Tổng tiền **captured** là:

\[
700.000 + 500.000 + 800.000 + 1.000.000 = 3.000.000\ \text{VND}.
\]

Tổng số tiền trong **cả 5 dòng**, nếu cộng cả giao dịch `failed`, là **3.500.000 VND**; con số này **không phải tiền đã thu**. `r101` có **2 giao dịch captured** nhưng chỉ là **1 yêu cầu**: số giao dịch và số yêu cầu được thanh toán không bắt buộc bằng nhau.

### 3.4. Bảng hoàn tiền — một dòng mỗi giao dịch hoàn tiền

| refund_id | request_id | status | amount_vnd |
| --- | --- | --- | ---: |
| f01 | r101 | completed | 200.000 |

Grain của `refunds` là **một lần hoàn tiền (`refund_id`)**. Có **1 lần completed**, tổng hoàn **200.000 VND**. Trong ví dụ, `r101` vẫn `confirmed` dù có hoàn một phần; trạng thái yêu cầu và trạng thái thanh toán/hoàn tiền là hai khía cạnh cần đối chiếu bằng **quy tắc nghiệp vụ**.

### 3.5. Bộ số liệu chuẩn của ví dụ

| Phép đo | Kết quả | Điều kiện tính |
| --- | ---: | --- |
| Người dùng duy nhất | 3 | `users.user_id` |
| Tổng yêu cầu | 4 | Tất cả `rental_requests` |
| Yêu cầu confirmed | 3 | `rental_requests.status = 'confirmed'` |
| Tổng tiền trên mọi yêu cầu | 3.500.000 VND | Bao gồm cả yêu cầu cancelled |
| Giá trị gộp confirmed | **3.000.000 VND** | Chỉ yêu cầu confirmed |
| Tổng giao dịch thanh toán | 5 | Kể cả failed |
| Giao dịch captured | 4 | `payments.status = 'captured'` |
| Yêu cầu có captured | 3 | `COUNT(DISTINCT request_id)` trên captured |
| Tổng tiền captured | **3.000.000 VND** | Chỉ captured |
| Tổng tiền đã hoàn | **200.000 VND** | Chỉ refund completed |
| Tiền thu ròng sau hoàn | **2.800.000 VND** | Captured trừ completed refund |

Các bảng được thiết kế để **tổng gộp confirmed bằng tổng captured** theo giả định của ví dụ. Nhưng **3 yêu cầu confirmed không bằng 4 giao dịch captured**, và **giá trị confirmed 3.000.000 không bằng tiền ròng 2.800.000**. Đó là những **chênh lệch hợp lý**, không phải lỗi dữ liệu.

## 4. Bước đầu tiên: xác định phạm vi và grain của phép đối soát

Trước mỗi kiểm tra, hãy viết một **hợp đồng đối soát (reconciliation contract)** ngắn.

| Thành phần | Câu hỏi bắt buộc | Ví dụ trong bài |
| --- | --- | --- |
| **Đối tượng** | Đối soát người dùng, yêu cầu hay giao dịch? | Yêu cầu tại `request_id` |
| **Nguồn chuẩn** | Nguồn nào có trách nhiệm ghi nhận điều gì? | `rental_requests` quản lý trạng thái yêu cầu; `payments` ghi khoản captured; `refunds` ghi hoàn tiền |
| **Kỳ và thời điểm** | Theo ngày tạo, ngày ghi sổ, hay cohort? Dữ liệu chốt lúc nào? | Cùng tập yêu cầu được chọn và trạng thái as-of T; các thanh toán/hoàn liên quan đã nạp đến T |
| **Bộ lọc** | Bao gồm trạng thái nào, loại trừ thử nghiệm/bot thế nào? | Yêu cầu confirmed cho giá trị gộp; captured cho tiền thu; completed cho hoàn |
| **Đơn vị đo** | Dòng, ID duy nhất, VND, USD hay tỷ lệ? | VND nguyên đồng |
| **Quy tắc kỳ vọng** | Hai vế có thật sự phải bằng nhau? | Giá trị confirmed = captured **chỉ theo giả định thu đủ** của tình huống |
| **Ngưỡng và hành động** | Chênh lệch bao nhiêu thì chặn sử dụng? Ai xử lý? | Số nguyên VND và nguồn hoàn chỉnh: kỳ vọng chênh lệch 0; lệch phải tra soát |

**Grain** phải được xác định ở **mọi giai đoạn**:

- `users`: một người dùng.
- `rental_requests`: một yêu cầu.
- `payments`: một giao dịch thanh toán.
- `refunds`: một giao dịch hoàn tiền.
- Bảng đối soát cuối: **một dòng mỗi yêu cầu** sau khi tổng hợp tiền theo `request_id`.

Nếu mục tiêu là kiểm tra **giá trị thanh toán theo yêu cầu**, phải đưa thanh toán và hoàn tiền về cùng grain yêu cầu **trước khi nối**. Nếu mục tiêu là kiểm tra dòng tiền theo **ngày ghi nhận giao dịch**, cần một báo cáo khác với cửa sổ thời gian phù hợp; không được lấy số liệu cohort yêu cầu rồi so trực tiếp với tổng giao dịch phát sinh trong cùng ngày lịch.

## 5. Đối soát tổng số: đếm dòng, đếm khóa và đếm trạng thái

### 5.1. Ba phép đếm không thay thế nhau

| Phép đếm | Ý nghĩa | Với dữ liệu ví dụ |
| --- | --- | --- |
| `COUNT(*)` trên `rental_requests` | Số dòng yêu cầu | 4 |
| `COUNT(DISTINCT user_id)` trên `rental_requests` | Số người **có yêu cầu** | 3 |
| `COUNT(*)` trên `payments` với `status='captured'` | Số giao dịch thu thành công | 4 |
| `COUNT(DISTINCT request_id)` trong captured | Số yêu cầu có ít nhất một khoản thu | 3 |

Về nguyên tắc, số bản ghi **không tự bằng số thực thể**:

\[
\text{Số lần thanh toán thành công}\geq\text{Số yêu cầu có ít nhất một lần thanh toán thành công}
\]

trong tập thanh toán có `request_id` hợp lệ. Dấu `>` có thể là **hành vi chia thanh toán thành nhiều lần**; không nên tự xóa các dòng chỉ vì nhiều giao dịch cùng một yêu cầu.

**Đếm theo trạng thái** giúp giải thích chênh lệch. Ví dụ: 5 dòng thanh toán = 4 `captured` + 1 `failed`. Nếu một dashboard báo “5 khoản đã thanh toán”, cần điều tra **định nghĩa trạng thái**, chứ chưa nên sửa số ở dashboard bằng tay.

### 5.2. Đối soát đếm độc lập giữa nguồn và đích

Trong pipeline ETL/ELT, cùng một tập bản ghi có thể xuất hiện ở **nguồn giao dịch**, **staging** và **mô hình phân tích**. Với mỗi lần chuyển:

1. Chọn cùng phạm vi theo thời điểm phù hợp và **watermark** nạp dữ liệu.
2. Đếm bản ghi và ID duy nhất tại nguồn, staging, đích.
3. Đếm các dòng bị loại, trùng, lỗi định dạng, sửa đổi hoặc cập nhật.
4. Ghi giải thích: **số đầu vào − số bị loại + số được bổ sung/khôi phục ± ảnh hưởng cập nhật = số đầu ra**, với quy tắc đếm được định nghĩa nhất quán.
5. So sánh theo **phân vùng ngày, trạng thái, phiên bản hoặc kênh** để phát hiện sai lệch bị che bởi tổng gộp.

Ví dụ nếu 1.000 event thô có 20 bản ghi gửi lặp lại cùng `event_id` và 5 bản ghi bị cách ly do sai định dạng, dự kiến staging **975 ID hợp lệ duy nhất** *chỉ khi* không có yếu tố khác, 20 dòng lặp là những bản sao thừa, và 5 dòng lỗi độc lập với 20 dòng lặp. Nếu hai nhóm chồng lấn, không được dùng phép trừ đơn giản. Nhật ký loại bỏ phải lưu **quy tắc và ID liên quan**, không chỉ một số tổng.

## 6. Đối soát tổng giá trị: đừng đồng nhất giá trị yêu cầu với tiền thu

### 6.1. Các thước đo thường bị gọi chung là “doanh thu”

Với tình huống minh họa:

\[
\begin{aligned}
\text{Confirmed gross}
&=\sum_{r:\ \text{status}_r=\text{confirmed}}\text{request\_amount}_r
=3.000.000,\\
\text{Captured amount}
&=\sum_{p:\ \text{status}_p=\text{captured}}\text{amount}_p
=3.000.000,\\
\text{Completed refunds}
&=\sum_{f:\ \text{status}_f=\text{completed}}\text{amount}_f
=200.000,\\
\text{Net collected}
&=\text{Captured amount}-\text{Completed refunds}
=2.800.000\ \text{VND}.
\end{aligned}
\]

Đây là các **chỉ số nghiệp vụ riêng biệt**. `Net collected` trong ví dụ **không tự đồng nghĩa** với doanh thu ghi nhận theo chuẩn kế toán: thuế, hoa hồng, phí dịch vụ, nghĩa vụ cung cấp dịch vụ, thời điểm ghi nhận, chargeback và nghiệp vụ khác có thể làm kết quả kế toán khác.

**Mối quan hệ kỳ vọng của ví dụ:** nếu mỗi yêu cầu confirmed đã được thu đủ và không yêu cầu cancelled nào có captured, tổng captured bằng tổng confirmed gross. Nếu hệ thống cho phép trả góp, thu cọc, thu muộn, chuyển trạng thái hoặc hủy sau thu, quan hệ này **không còn mặc nhiên đúng**. Khi đó cần đối soát số **đến hạn thanh toán**, **còn phải thu**, **đang xử lý**, **đã thu** và **đã hoàn** theo thiết kế thực tế.

### 6.2. Chênh lệch có ý nghĩa gì?

Đặt **chênh lệch có dấu** theo một quy ước rõ ràng:

\[
\Delta_{\text{gross},r}
=\text{Captured}_r-\text{ExpectedCaptured}_r.
\]

Trong ví dụ, `ExpectedCaptured` bằng giá trị yêu cầu nếu `confirmed`, bằng 0 nếu `cancelled`:

| Yêu cầu | ExpectedCaptured | Captured | Refund | Net collected | Chênh lệch gross |
| --- | ---: | ---: | ---: | ---: | ---: |
| r101 | 1.200.000 | 1.200.000 | 200.000 | 1.000.000 | 0 |
| r102 | 800.000 | 800.000 | 0 | 800.000 | 0 |
| r103 | 0 | 0 | 0 | 0 | 0 |
| r104 | 1.000.000 | 1.000.000 | 0 | 1.000.000 | 0 |
| **Tổng** | **3.000.000** | **3.000.000** | **200.000** | **2.800.000** | **0** |

Chỉ khi **định nghĩa và thời điểm đã đồng nhất**, `Δ=0` mới là tín hiệu phù hợp với kỳ vọng. Kết quả bằng 0 **không chứng minh từng bản ghi đúng**: có thể một yêu cầu thiếu 200.000 VND và một yêu cầu khác thừa 200.000 VND, khiến sai số triệt tiêu ở mức tổng.

Vì thế cần báo cả:

- **Sai lệch ròng có dấu:** `SUM(Δ_r)`.
- **Tổng độ lệch tuyệt đối:** `SUM(ABS(Δ_r))`.
- **Số yêu cầu có sai lệch:** `COUNT(request_id WHERE Δ_r != 0)`.
- **Phân bố sai lệch:** theo ngày, trạng thái, kênh, hệ thống nguồn và mức tiền.

Ví dụ hai yêu cầu có `Δ=+200.000` và `Δ=-200.000` thì **sai lệch ròng = 0**, nhưng **độ lệch tuyệt đối = 400.000 VND** và **2 yêu cầu sai**. Đó là lý do chỉ so sánh tổng tiền chung là chưa đủ.

### 6.3. Tiền tệ, số thập phân và mốc ghi nhận

Với tiền tệ, ưu tiên **số nguyên đơn vị nhỏ nhất** (chẳng hạn đồng) hoặc `DECIMAL/NUMERIC` với độ chính xác phù hợp. Không dùng kiểu số thực nhị phân `FLOAT` để quyết định chênh lệch tài chính có vượt ngưỡng hay không, vì có thể phát sinh sai số biểu diễn.

Trước khi so sánh các tổng, cần kiểm tra:

- **Đơn vị và đồng tiền:** VND với VND, hoặc quy đổi theo tỷ giá và thời điểm đã định; không cộng VND và USD như cùng đơn vị.
- **Giá trị âm/dương:** khoản hoàn tiền có thể lưu trong bảng riêng là số dương hoặc ghi trong sổ cái là bút toán âm; tránh trừ hai lần.
- **Phí, thuế, chiết khấu:** giá niêm yết, giá yêu cầu, giá thanh toán, khoản được phân bổ và tiền về tài khoản có thể khác nhau.
- **Trạng thái:** `pending`, `authorized`, `captured`, `failed`, `refunded`, `charged_back` mang ý nghĩa khác nhau; phải đối chiếu định nghĩa thật.
- **Thời điểm:** tạo yêu cầu, thu thành công, hoàn, ghi nhận sổ cái là các sự kiện có thể ở những ngày khác nhau.
- **Snapshot:** nếu so trạng thái “hiện tại” với tổng giao dịch của tháng trước, các khoản hoàn phát sinh sau kỳ sẽ làm kết quả khác.

Ngưỡng sai lệch **0 VND** có thể hợp lý khi đối soát cùng tiền tệ, cùng bộ giao dịch hoàn chỉnh, sử dụng số nguyên và yêu cầu phải khớp chính xác. Với quy đổi tỷ giá/làm tròn hay tổng hợp từ nhiều nguồn bất đồng bộ, ngưỡng phải được **xác nhận theo quy tắc nghiệp vụ và mức rủi ro**, không tự đặt một mức phần trăm cố định cho mọi trường hợp.

## 7. Đối soát quan hệ: khóa, cardinality và phép nối

### 7.1. Mô hình quan hệ của ví dụ

~~~mermaid
erDiagram
    USERS ||--o{ RENTAL_REQUESTS : creates
    RENTAL_REQUESTS ||--o{ PAYMENTS : has
    RENTAL_REQUESTS ||--o{ REFUNDS : has
    USERS {
        string user_id PK
    }
    RENTAL_REQUESTS {
        string request_id PK
        string user_id FK
        string status
        bigint request_amount_vnd
    }
    PAYMENTS {
        string payment_id PK
        string request_id FK
        string status
        bigint amount_vnd
    }
    REFUNDS {
        string refund_id PK
        string request_id FK
        string status
        bigint amount_vnd
    }
~~~

Ký hiệu **một-nhiều** thể hiện: một người có nhiều yêu cầu; một yêu cầu có thể có nhiều thanh toán, nhiều hoàn tiền. Các bảng con vẫn có **khóa chính riêng**: `payment_id` và `refund_id`, không phải `request_id` duy nhất.

Ba nhóm kiểm tra cần làm:

1. **Uniqueness:** `users.user_id`, `rental_requests.request_id`, `payments.payment_id`, `refunds.refund_id` có duy nhất theo phạm vi được chốt không? Nếu hệ thống lưu nhiều phiên bản lịch sử của một ID, cần lọc/định nghĩa bản ghi hiệu lực trước.
2. **Referential integrity:** mọi `rental_requests.user_id` có thuộc `users` không? Mỗi `payments.request_id` và `refunds.request_id` có tồn tại trong tập yêu cầu **tương ứng cùng phạm vi** không? Quan hệ thiếu có thể là thật, chậm đồng bộ hoặc bị lọc mất do khác kỳ.
3. **Cardinality:** quan hệ kỳ vọng một-một, một-nhiều hay nhiều-nhiều? Có bao nhiêu dòng mới sinh sau phép nối? Một dòng bị nhân bản có làm tăng tổng tiền hoặc số người dùng không?

### 7.2. Fan-out: phép JOIN không sai cú pháp nhưng sai số liệu

Xét phép nối trực tiếp:

~~~sql
-- KHÔNG dùng để SUM tổng tiền khi chưa xét grain.
SELECT r.request_id, r.request_amount_vnd,
       p.payment_id, p.amount_vnd AS payment_amount_vnd,
       f.refund_id, f.amount_vnd AS refund_amount_vnd
FROM rental_requests AS r
LEFT JOIN payments AS p ON p.request_id = r.request_id
LEFT JOIN refunds AS f ON f.request_id = r.request_id;
~~~

Đối với `r101`, có **2 payments** và **1 refund**, nên phép nối tạo **2 hàng**:

| request_id | request_amount_vnd | payment_id | refund_id |
| --- | ---: | --- | --- |
| r101 | 1.200.000 | p01 | f01 |
| r101 | 1.200.000 | p02 | f01 |

Nếu sau đó `SUM(request_amount_vnd)` trên kết quả nối, giá trị `r101` bị nhân đôi thành **2.400.000** thay vì 1.200.000. `SUM(refund_amount_vnd)` cũng thành **400.000** thay vì 200.000. Nếu một yêu cầu có 2 thanh toán và 3 hoàn tiền thì phép nối theo `request_id` có thể tạo **2 × 3 = 6 hàng** cho yêu cầu đó.

**Nguyên tắc sửa:** tổng hợp từng bảng con về **một hàng cho mỗi `request_id`**, sau đó mới nối vào bảng yêu cầu. Dùng `COUNT(DISTINCT request_id)` để sửa một bảng bị nhân bản đôi khi giúp **đếm số yêu cầu**, nhưng **không tự sửa các tổng tiền**; khử trùng lặp tùy tiện cũng có thể làm mất các giao dịch hợp lệ.

### 7.3. Kiểm tra mồ côi (orphan) và bản ghi chưa khớp

Một `payment.request_id` không tìm thấy trong `rental_requests` là một **bản ghi không khớp theo phạm vi đang kiểm tra**. Đừng lập tức xóa: có thể yêu cầu đã được lưu trữ ở partition khác, giao dịch đến trước đồng bộ yêu cầu hoặc khóa bị sai.

Phân biệt:

- **Orphan thật:** khóa liên kết sai hoặc đối tượng cha không tồn tại trong hệ thống nguồn.
- **Orphan do phạm vi:** bản ghi con thuộc ngày khác hoặc yêu cầu ngoài cohort được trích.
- **Orphan tạm thời:** hệ thống gửi sự kiện/giao dịch trước, bảng yêu cầu được nạp sau.
- **Thực thể bị thiếu trong phép LEFT JOIN:** có thể hợp lệ nếu quan hệ là 0..n; ví dụ yêu cầu chưa thanh toán không nhất thiết là lỗi.

Phân tích orphan cần theo **số dòng, tổng giá trị liên quan, tỷ lệ ảnh hưởng và độ tuổi tồn tại**. Với dữ liệu streaming/bất đồng bộ, có thể quy định cửa sổ chờ; hết cửa sổ vẫn chưa khớp thì chuyển thành sự cố cần xử lý.

## 8. Thực hành SQL: đối soát mà không nhân bản tổng tiền

Các truy vấn dưới đây minh họa logic SQL phổ biến. Cần chỉnh tên bảng, trường, kiểu số, cách lọc thời điểm, trạng thái và cú pháp của hệ quản trị thực tế. Giả định đầu vào chính là **bốn bảng ví dụ ở mục 3** đã được chuẩn hóa và chốt cùng mốc T.

### 8.1. Kiểm tra khóa và số dòng

~~~sql
-- Một yêu cầu phải có một dòng trong snapshot đang phân tích.
SELECT request_id, COUNT(*) AS row_count
FROM rental_requests
GROUP BY request_id
HAVING COUNT(*) > 1;

-- Giao dịch thanh toán trùng ID; không được đánh đồng
-- nhiều payment_id của cùng request_id với dữ liệu trùng.
SELECT payment_id, COUNT(*) AS row_count
FROM payments
GROUP BY payment_id
HAVING COUNT(*) > 1;

-- Tổng dòng, số yêu cầu duy nhất, số yêu cầu confirmed.
SELECT
    COUNT(*) AS request_rows,
    COUNT(DISTINCT request_id) AS distinct_requests,
    SUM(CASE WHEN status = 'confirmed' THEN 1 ELSE 0 END)
        AS confirmed_requests,
    SUM(CASE WHEN status = 'confirmed'
             THEN request_amount_vnd ELSE 0 END)
        AS confirmed_gross_vnd
FROM rental_requests;
-- Dự kiến: 4 | 4 | 3 | 3000000
~~~

**Lưu ý:** `COUNT(DISTINCT request_id)` không đếm giá trị `NULL` trong nhiều hệ quản trị; kiểm tra `request_id IS NULL` riêng. Tương tự, cần rà soát những khóa có thay đổi định dạng hoặc có dấu cách để tránh coi các cách biểu diễn của một ID là những thực thể khác nhau.

### 8.2. Đối soát tổng tiền tại grain yêu cầu

~~~sql
WITH captured_by_request AS (
    SELECT
        request_id,
        COUNT(*) AS captured_transactions,
        SUM(amount_vnd) AS captured_vnd
    FROM payments
    WHERE status = 'captured'
    GROUP BY request_id
),
refunded_by_request AS (
    SELECT
        request_id,
        COUNT(*) AS completed_refunds,
        SUM(amount_vnd) AS refunded_vnd
    FROM refunds
    WHERE status = 'completed'
    GROUP BY request_id
),
per_request AS (
    SELECT
        r.request_id,
        r.status AS request_status,
        CASE
            WHEN r.status = 'confirmed'
            THEN r.request_amount_vnd
            ELSE 0
        END AS expected_capture_vnd,
        COALESCE(p.captured_transactions, 0) AS captured_transactions,
        COALESCE(p.captured_vnd, 0) AS captured_vnd,
        COALESCE(f.refunded_vnd, 0) AS refunded_vnd
    FROM rental_requests AS r
    LEFT JOIN captured_by_request AS p
        ON p.request_id = r.request_id
    LEFT JOIN refunded_by_request AS f
        ON f.request_id = r.request_id
)
SELECT
    request_id,
    request_status,
    expected_capture_vnd,
    captured_transactions,
    captured_vnd,
    refunded_vnd,
    captured_vnd - refunded_vnd AS net_collected_vnd,
    captured_vnd - expected_capture_vnd AS gross_gap_vnd
FROM per_request
ORDER BY request_id;
~~~

Vì mỗi CTE `captured_by_request` và `refunded_by_request` chỉ còn **một dòng mỗi yêu cầu**, `LEFT JOIN` không nhân bản `rental_requests`. Trên dữ liệu ví dụ, ta kỳ vọng **4 hàng**, toàn bộ `gross_gap_vnd = 0`, tổng `captured_vnd = 3.000.000`, `refunded_vnd = 200.000`, `net_collected_vnd = 2.800.000`.

Nếu `rental_requests` bị trùng `request_id` từ đầu, ngay cả truy vấn đã tổng hợp bảng con vẫn có thể tạo **hai dòng cho cùng yêu cầu**. Vì vậy phải **kiểm tra uniqueness bảng cha trước**; không coi CTE là giải pháp cho mọi vấn đề.

### 8.3. Đối chiếu orphan và số tiền không có yêu cầu khớp

~~~sql
-- Payment không tìm được yêu cầu cha trong tập nguồn đã chọn.
SELECT
    p.payment_id,
    p.request_id,
    p.status,
    p.amount_vnd
FROM payments AS p
LEFT JOIN rental_requests AS r
    ON r.request_id = p.request_id
WHERE r.request_id IS NULL;

-- Refund không có yêu cầu cha trong cùng phạm vi.
SELECT
    f.refund_id,
    f.request_id,
    f.amount_vnd
FROM refunds AS f
LEFT JOIN rental_requests AS r
    ON r.request_id = f.request_id
WHERE r.request_id IS NULL;
~~~

Hai truy vấn này **đúng là kiểm tra khả năng ghép trong phạm vi truy vấn**, chứ chưa chứng minh dữ liệu nguồn thật sự mất. Nếu bảng cha đã bị lọc theo kỳ mà bảng con chưa lọc tương ứng, hãy xem lại phạm vi trước khi kết luận orphan.

### 8.4. Tự kiểm tra tổng sau khi xuất báo cáo

Tại cùng snapshot, lưu một dòng **control totals** độc lập từ bảng gốc: tổng yêu cầu, tổng confirmed gross, tổng captured, tổng refunds; so sánh chúng với tổng sau chuyển đổi và tổng sau nối. **Không lấy tổng từ hai bảng đều phát sinh từ cùng một phép nối sai rồi kết luận “khớp”**. Nên giữ cả một bộ kiểm tra ở **tầng nguồn**, một bộ ở **tầng mô hình** và nếu có thì so với **hệ thống quản lý giao dịch hoặc sổ cái được phép sử dụng**.

## 9. Thực hành Python/pandas: một bảng đối soát có kiểm tra tự động

Ví dụ sau dùng dữ liệu **nhân tạo** đúng như mục 3. Mục tiêu là minh họa kiểm tra grain, tổng hợp trước khi `merge` và tạo cột sai lệch. Trong sản phẩm thật, dữ liệu phải đến từ các nguồn hợp lệ và đã đối chiếu schema, quyền, thời điểm chốt.

~~~python
import pandas as pd

requests = pd.DataFrame(
    [
        ("r101", "u01", "confirmed", 1_200_000),
        ("r102", "u02", "confirmed", 800_000),
        ("r103", "u01", "cancelled", 500_000),
        ("r104", "u03", "confirmed", 1_000_000),
    ],
    columns=["request_id", "user_id", "status", "request_amount_vnd"],
)

payments = pd.DataFrame(
    [
        ("p01", "r101", "captured", 700_000),
        ("p02", "r101", "captured", 500_000),
        ("p03", "r102", "captured", 800_000),
        ("p04", "r104", "captured", 1_000_000),
        ("p05", "r103", "failed", 500_000),
    ],
    columns=["payment_id", "request_id", "status", "amount_vnd"],
)

refunds = pd.DataFrame(
    [("f01", "r101", "completed", 200_000)],
    columns=["refund_id", "request_id", "status", "amount_vnd"],
)

# 1. Kiểm tra khóa từng bảng ở grain kỳ vọng.
assert requests["request_id"].notna().all()
assert requests["request_id"].is_unique
assert payments["payment_id"].is_unique
assert refunds["refund_id"].is_unique

# 2. Kiểm tra quan hệ (có thể thay assert bằng bảng lỗi cần triage).
known_requests = set(requests["request_id"])
assert set(payments["request_id"]).issubset(known_requests)
assert set(refunds["request_id"]).issubset(known_requests)

# 3. Tổng hợp các bảng con về 1 dòng mỗi request_id.
paid = (
    payments.loc[payments["status"].eq("captured")]
    .groupby("request_id", as_index=False)
    .agg(
        captured_transactions=("payment_id", "count"),
        captured_vnd=("amount_vnd", "sum"),
    )
)
returned = (
    refunds.loc[refunds["status"].eq("completed")]
    .groupby("request_id", as_index=False)
    .agg(refunded_vnd=("amount_vnd", "sum"))
)

# 4. Validate JOIN: cả hai tập đã là one-to-one theo request_id.
recon = (
    requests.merge(paid, on="request_id", how="left", validate="one_to_one")
    .merge(returned, on="request_id", how="left", validate="one_to_one")
)
assert len(recon) == len(requests)

for col in ["captured_transactions", "captured_vnd", "refunded_vnd"]:
    recon[col] = recon[col].fillna(0).astype("int64")

recon["expected_capture_vnd"] = recon["request_amount_vnd"].where(
    recon["status"].eq("confirmed"), 0
)
recon["gross_gap_vnd"] = (
    recon["captured_vnd"] - recon["expected_capture_vnd"]
)
recon["net_collected_vnd"] = (
    recon["captured_vnd"] - recon["refunded_vnd"]
)

# 5. Control totals của ví dụ; số đúng được quy định theo kịch bản.
assert len(requests) == 4
assert len(payments) == 5
assert len(refunds) == 1
assert int(recon["expected_capture_vnd"].sum()) == 3_000_000
assert int(recon["captured_vnd"].sum()) == 3_000_000
assert int(recon["refunded_vnd"].sum()) == 200_000
assert int(recon["net_collected_vnd"].sum()) == 2_800_000
assert int(recon["gross_gap_vnd"].abs().sum()) == 0

print(recon[[
    "request_id", "expected_capture_vnd", "captured_vnd",
    "refunded_vnd", "gross_gap_vnd"
]].to_string(index=False))
~~~

**Hai điểm cần chuyển từ ví dụ sang môi trường thật:**

1. Không nên chỉ dùng `assert` rồi dừng pipeline không lưu dấu vết. Nên xuất **bảng ngoại lệ** với `request_id`/`payment_id`, loại vi phạm, trị số chênh lệch, ngày phát hiện và trạng thái xử lý; có cơ chế thông báo cho người sở hữu nguồn.
2. Không mã hóa cố định các **tổng 3.000.000/200.000** trong quy trình vận hành. Thay vào đó, lấy **control totals độc lập từ nguồn, cùng snapshot và cùng hợp đồng đối soát**; so sánh động theo từng partition và ngưỡng đã được phê duyệt.

**R** có thể áp dụng cùng logic với `dplyr::group_by(request_id)`, `summarise()`, kiểm tra `n_distinct()` và `left_join()` sau khi bảo đảm khóa duy nhất. Ngôn ngữ không thay đổi nguyên tắc: **xác nhận grain, tổng hợp trước khi nối, so sánh từng khóa và giữ bằng chứng sai lệch**.

## 10. Trường hợp tổng đúng mà chi tiết vẫn sai

Giả sử ngoài dữ liệu ví dụ, hai yêu cầu xuất hiện sai lệch:

| request_id | ExpectedCaptured | Captured | Δ (captured − expected) |
| --- | ---: | ---: | ---: |
| r101 | 1.200.000 | 1.400.000 | **+200.000** |
| r102 | 800.000 | 600.000 | **−200.000** |

Tổng kỳ vọng hai yêu cầu là **2.000.000**, tổng captured cũng **2.000.000**: **control total cấp tổng PASS**. Nhưng có **2 yêu cầu không khớp** và **400.000 VND sai lệch tuyệt đối**. Nếu chuyển sang phân khúc hoặc phân tích số tiền theo người dùng, r101 bị thổi phồng và r102 bị đánh giá thấp.

Vì vậy một bộ kiểm tra nên có **nhiều cấp**:

- **Cấp dữ liệu nguồn:** khóa, null, kiểu, trạng thái, thời gian.
- **Cấp từng ID:** mỗi yêu cầu có tiền captured/hoàn như kỳ vọng theo quy tắc.
- **Cấp phân đoạn:** ngày, kênh, sản phẩm, currency, trạng thái, phiên bản hệ thống.
- **Cấp toàn bộ kỳ:** tổng số, tổng giá trị, xu hướng và độ lệch so với snapshot trước.

Đối soát sâu đến cấp giao dịch đặc biệt quan trọng khi tiền hoặc quyết định cá nhân phụ thuộc vào kết quả.

## 11. Phân loại sai lệch và quy trình điều tra

Khi đối soát thất bại, đừng vội sửa dữ liệu ở tầng báo cáo. Có thể dùng bảng hướng dẫn sau:

| Dấu hiệu | Giả thuyết cần kiểm tra | Bằng chứng cần lấy | Hành động phù hợp |
| --- | --- | --- | --- |
| Số dòng sau `JOIN` tăng | Quan hệ một-nhiều hoặc nhiều-nhiều, khóa cha trùng | Grain trước/sau nối; đếm số dòng theo ID | Tổng hợp đúng grain, dùng `validate`, sửa phép nối |
| Captured lớn hơn confirmed gross | Giao dịch trùng, nhầm trạng thái, cohort khác kỳ, ứng trước | Danh sách request có `Δ > 0`, ID giao dịch, trạng thái và thời gian | Phân loại lỗi đo/ghi nhận hay nghiệp vụ hợp lệ; không tự trừ |
| Captured nhỏ hơn confirmed gross | Thu một phần, còn công nợ, dữ liệu đến muộn, giao dịch thiếu | Request có `Δ < 0`, lịch nạp, trạng thái thanh toán | Chọn quy tắc khoản phải thu; chờ/đối soát nếu dữ liệu muộn |
| Có payment không ghép được request | Khóa sai, partition khác, lưu trữ lâu dài hoặc chưa đồng bộ | ID, thời điểm, nguồn chuẩn, lịch sử cập nhật | Kiểm tra lại phạm vi và độ trễ; xử lý orphan thật |
| Net collected lệch | Bỏ sót refund, refund đếm hai lần, hoàn đang pending, dùng sai dấu | Refund ID, trạng thái, tham chiếu giao dịch nguồn | Chỉ lấy refund đủ điều kiện, kiểm tra ghi nhận trùng |
| Một ngày đột ngột thiếu 80% | Pipeline chậm hoặc trục trặc ghi nhận, thay đổi kỳ/múi giờ | Watermark, log ingestion, dữ liệu theo từng giờ/phiên bản | Cách ly kỳ chưa hoàn chỉnh, báo mức ảnh hưởng |
| Tổng tiền khớp nhưng nhiều ID sai | Sai lệch bù trừ nhau hoặc ghép nhầm khóa | `SUM(ABS(Δ))`, số request lệch, chi tiết từng ID | Chặn sử dụng số theo phân khúc cho tới khi xác minh |

Một chu trình điều tra có trách nhiệm:

1. **Đóng băng ngữ cảnh:** lưu thời điểm chốt, phiên bản truy vấn và nguồn, bộ lọc, ngưỡng, người chạy.
2. **Xác minh hợp đồng:** cùng grain, currency, trạng thái và kỳ chưa? Có khoản pending hoặc sự kiện đến trễ không?
3. **Khoanh vùng:** phân loại chênh lệch theo nguồn, partition và từng ID; ước lượng số tiền và số thực thể bị ảnh hưởng.
4. **Đối chiếu bằng chứng độc lập:** đọc ID giao dịch/log hệ thống nguồn, không chỉ nhìn hai dashboard cùng dùng một dataset sai.
5. **Xác định nguyên nhân:** lỗi trích xuất, chuẩn hóa, join, định nghĩa nghiệp vụ hay giao dịch thật đang chờ.
6. **Sửa đúng tầng:** nguồn/ETL/mô hình/quy tắc kiểm tra; cân nhắc backfill có kiểm soát, kiểm tra không đếm hai lần khi chạy lại.
7. **Chạy lại và ghi kết quả:** kiểm tra toàn bộ ID đã ảnh hưởng, so sánh trước-sau, lưu quyết định của chủ sở hữu dữ liệu.

**Không** được âm thầm bỏ các bản ghi có chênh lệch rồi phát hành KPI như thể đầy đủ. Nếu còn sai lệch không giải thích được, báo rõ **phạm vi dữ liệu tin cậy**, **các chỉ số bị ảnh hưởng** và **quyết định nên hoãn**.

## 12. Đặt quy tắc nghiệm thu và theo dõi theo thời gian

Kết quả đối soát nên có trạng thái như **PASS**, **PASS_WITH_LIMITATIONS**, **FAIL/BLOCKED**, kèm người xác nhận. Ngưỡng phải phù hợp mức rủi ro và khả năng quan sát của từng nguồn; không tồn tại một bộ ngưỡng đúng cho mọi công ty.

| Kiểm tra | Ví dụ kỳ vọng | Khi không đạt |
| --- | --- | --- |
| Khóa chính ở bảng snapshot | Không có trùng/khóa rỗng trong tập được cam kết | Ghi ID lỗi; không dùng làm bảng cha trước khi xử lý |
| Quan hệ ID thanh toán → yêu cầu | Không có orphan quá thời gian đồng bộ cho phép | Tách lỗi phạm vi với orphan thật; ưu tiên giao dịch có giá trị cao |
| Tổng số nguồn → mô hình | Chênh lệch bằng số bản ghi được loại/cập nhật có chứng từ | Đối chiếu bản ghi theo partition và log ETL |
| Gross theo yêu cầu ↔ captured | Chỉ bằng nhau nếu quy tắc thu đủ của ví dụ áp dụng | Tính `Δ` từng yêu cầu; xem ứng trước, trả góp, hủy và thời điểm |
| Captured − completed refund | Bằng net collected theo **định nghĩa này** | Kiểm tra trạng thái hoàn và dấu số tiền; không coi net collected là doanh thu |
| Phân khúc và kỳ | Không có một nhóm lệch lớn bị tổng gộp che mất | Gắn cờ nhóm, chặn quyết định dựa trên nhóm đó |

**Ví dụ record kiểm soát** nên lưu:

~~~text
check_id: captured_vs_expected_by_request
snapshot_as_of: T đã được xác nhận
grain: request_id
currency: VND
expected_status_rule: confirmed -> request_amount, cancelled -> 0
total_expected_vnd: 3000000
total_captured_vnd: 3000000
gross_signed_gap_vnd: 0
gross_absolute_gap_vnd: 0
mismatched_requests: 0
result: PASS (chỉ theo giả định của dữ liệu minh họa)
owner: vai trò người phụ trách dữ liệu
~~~

Trong vận hành, nên ghi **thời điểm thực tế, phiên bản quy tắc, truy vấn và nơi lưu kết quả** thay vì chỉ chữ T. Với nhiều ngày dữ liệu, theo dõi cả **tần suất FAIL**, số tiền ảnh hưởng, thời gian phát hiện và thời gian giải quyết. Đường xu hướng tỷ lệ orphan hoặc số tiền chênh lệch giúp phát hiện pipeline xuống cấp trước khi KPI bị lệch nghiêm trọng.

## 13. Sử dụng đối soát để bảo vệ kết luận phân tích

Một analyst có thể thấy **tỷ lệ chuyển đổi tăng từ 4% lên 5%**, nhưng trước khi đưa ra khuyến nghị, phải kiểm tra:

- Mẫu số “người dùng/phiên đủ điều kiện” có đầy đủ và cùng định nghĩa giữa hai kỳ không?
- Tử số “yêu cầu hợp lệ” lấy từ `rental_requests` hay từ event `contact_submitted`? Hai nguồn có tương ứng theo cùng khóa và thời gian không?
- Nếu một người gửi ba yêu cầu, KPI đang tính **ba yêu cầu** hay **một người chuyển đổi**?
- Có yêu cầu bị hủy, trùng, cập nhật muộn hoặc bị loại trong một nguồn nhưng không trong nguồn còn lại không?
- Cơ cấu nguồn truy cập, nền tảng hoặc mốc thời gian thay đổi có gây sai khác giả không?

Đối soát **không tự chứng minh quan hệ nhân quả**. Nó giúp đảm bảo nền tảng đo lường đủ tin để tiến hành mô tả, kiểm định, A/B test hoặc mô hình dự báo; sau đó vẫn cần phương pháp thống kê phù hợp, báo bất định và giới hạn suy luận. Tương tự, **đối soát tiền khớp** không bảo đảm công thức chi phí hay cách ghi nhận doanh thu là đúng nếu định nghĩa nghiệp vụ ban đầu sai.

Khi báo cáo cho người ra quyết định, nên phân biệt ba câu:

> **Dữ liệu nào đã được xác minh?** “Theo snapshot T, 3 yêu cầu confirmed có tổng giá trị 3.000.000 VND; 4 giao dịch captured thu tổng 3.000.000 VND và 1 refund completed trị giá 200.000 VND.”  
> **Quy tắc nào giúp các tổng khớp?** “Trong ví dụ giả định thu đủ, captured bằng gross confirmed; net collected sau hoàn là 2.800.000 VND.”  
> **Còn điều gì chưa được chứng minh?** “Các tổng này không đại diện mặc nhiên cho doanh thu kế toán hoặc tác động của một chiến dịch; kết luận đó cần dữ liệu và phương pháp riêng.”

## 14. Bài tập thực hành

Hãy tính độc lập trước khi xem phần tự đối chiếu. Sử dụng **đúng dữ liệu giả định ở mục 3**, không thay quy tắc thu đủ, trạng thái hay đơn vị tiền.

### Bài 1 — Đếm những gì thực sự có

Tính (a) tổng yêu cầu, (b) số người có yêu cầu, (c) số yêu cầu confirmed, (d) số giao dịch captured, (e) số yêu cầu có captured. Vì sao (c) và (d) không nhất thiết bằng nhau dù hệ thống đúng?

### Bài 2 — Hai tổng cùng con số nhưng khác ý nghĩa

Tính (a) tổng tiền tất cả yêu cầu, (b) confirmed gross, (c) tổng thanh toán trên **mọi giao dịch, kể cả failed**, (d) captured, (e) completed refunds, (f) net collected. Phát biểu nào trong các phát biểu sau là sai hoặc thiếu điều kiện?

- “Tổng tiền ghi trên các yêu cầu bằng tổng tiền đã thu.”
- “Tổng captured bằng confirmed gross trong tình huống giả định này.”
- “Tiền ròng sau hoàn là 2.800.000 VND, vì vậy doanh thu kế toán chắc chắn là 2.800.000 VND.”

### Bài 3 — JOIN làm phình tiền

Nối `rental_requests` với `payments` và `refunds` **trực tiếp theo** `request_id`, không tổng hợp trước. `r101` sinh mấy hàng? Nếu cộng `request_amount_vnd` và `refunds.amount_vnd` trên riêng các hàng `r101` của kết quả nối, mỗi tổng sẽ thành bao nhiêu? Đề xuất phép nối sửa đúng.

### Bài 4 — Tổng khớp nhưng chưa thể nghiệm thu

Giả sử `r101` bị ghi nhận captured **1.400.000** (thừa 200.000), `r102` captured chỉ **600.000** (thiếu 200.000). Tổng captured của hai yêu cầu vẫn khớp tổng expected. Hãy tính sai lệch ròng, tổng trị tuyệt đối, số yêu cầu sai và nêu một ngưỡng kiểm tra giúp phát hiện vấn đề.

### Bài 5 — Cùng dữ liệu, khác kỳ đo

Yêu cầu `r105` tạo ngày 30-11, được xác nhận ngày 30-11, nhưng khoản thanh toán captured xảy ra ngày 01-12. Nếu báo cáo “yêu cầu confirmed tạo trong tháng 11” và báo cáo “tiền captured có thời điểm thanh toán trong tháng 11” khác nhau, đây đã là lỗi dữ liệu chưa? Bạn cần chốt lại những định nghĩa nào trước khi đối soát?

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** (a) 4 yêu cầu; (b) 3 người có yêu cầu (`u01` xuất hiện ở hai yêu cầu); (c) 3 confirmed; (d) 4 giao dịch captured; (e) 3 yêu cầu có captured. `r101` thu bằng hai giao dịch, nên **số giao dịch không phải số yêu cầu**.

**Bài 2:** (a) 3.500.000; (b) 3.000.000; (c) 3.500.000, vì gồm giao dịch `failed` 500.000; (d) 3.000.000; (e) 200.000; (f) 2.800.000 VND. Phát biểu thứ nhất sai: 3.500.000 không bằng tiền thu 3.000.000 (số tiền giao dịch failed không được tính là captured). Phát biểu thứ hai đúng **chỉ theo các giả định ví dụ**. Phát biểu thứ ba vượt phạm vi: `net collected` chưa được đồng nhất với doanh thu ghi nhận.

**Bài 3:** `r101` có 2 payments × 1 refund nên **2 hàng**. `SUM(request_amount_vnd)` trên hai hàng là 2.400.000; `SUM(refund amount)` là 400.000, đều sai. Phải `GROUP BY request_id` và `SUM(amount_vnd)` độc lập trên `payments` đã lọc captured, `refunds` đã lọc completed; sau đó nối từng bảng tổng hợp một dòng/yêu cầu với `rental_requests`.

**Bài 4:** Sai lệch có dấu `+200.000` và `−200.000`, tổng ròng bằng **0**, tổng trị tuyệt đối là **400.000**, có **2 yêu cầu lệch**. Kiểm tra “số yêu cầu có `Δ ≠ 0` phải bằng 0” hoặc “tổng `ABS(Δ)` phải bằng 0” sẽ phát hiện dù tổng hai phía khớp.

**Bài 5:** Chưa đủ căn cứ nói lỗi: một vế đo theo **ngày tạo yêu cầu**, vế kia theo **ngày captured**; giao dịch của yêu cầu tháng 11 có thể nằm ở tháng 12. Cần chốt cohort/kỳ theo ngày nào, mốc as-of, độ trễ và trạng thái nào được tính, có đối soát **theo yêu cầu gốc qua toàn bộ vòng đời** hay **theo dòng tiền trong từng kỳ** không, và các khoản còn phải thu được xử lý ra sao.

</details>

## 15. Checklist trước khi dùng dữ liệu cho phân tích

- [ ] Xác định rõ **mục đích đối soát**, nguồn chuẩn, kỳ, mốc chốt và người chịu trách nhiệm.
- [ ] Ghi **grain của từng bảng** và **khóa chính**; kiểm tra null/trùng khóa ở bảng cha và bảng con.
- [ ] Phân biệt **số dòng**, **số ID duy nhất**, **số theo trạng thái**; không đòi chúng bằng nhau nếu quan hệ là một-nhiều.
- [ ] Kiểm tra **khóa ngoại mồ côi**, phân biệt lỗi thật với khác phạm vi hay dữ liệu đến trễ.
- [ ] Kiểm tra số hàng trước/sau phép nối, **tổng hợp bảng con về cùng grain trước JOIN**.
- [ ] Định nghĩa chính xác **gross, captured, refunded, net** và **trạng thái nào được tính**.
- [ ] Chốt **đồng tiền, đơn vị, số thập phân, múi giờ và thời điểm ghi nhận** trước khi so tổng tiền.
- [ ] Tính cả **sai lệch ròng, tổng trị tuyệt đối, số khóa lệch và phân đoạn bị ảnh hưởng**.
- [ ] Lưu **bảng ngoại lệ, kết quả từng check, nguồn kiểm chứng và giải thích chênh lệch hợp lệ**.
- [ ] Chỉ phát hành KPI khi kết quả kiểm tra phù hợp với **mức rủi ro và tiêu chí nghiệm thu đã duyệt**; ghi rõ mọi giới hạn còn tồn tại.

## 16. Ghi nhớ

**Đối soát tổng số** kiểm tra tập thực thể nào đang được đếm; **đối soát tổng giá trị** kiểm tra số tiền thuộc trạng thái và kỳ nào; **đối soát quan hệ** kiểm tra các ID có ghép đúng và phép nối có bảo toàn grain hay không. Cả ba phải đi cùng nhau, vì **tổng khớp vẫn có thể che các sai lệch bù trừ**, còn số dòng khác nhau đôi khi là hệ quả hoàn toàn hợp lệ của quan hệ một-nhiều.

Để biến dữ liệu thành khuyến nghị có căn cứ, hãy ưu tiên câu hỏi: **“Con số này được tạo từ đơn vị nào, bằng quy tắc gì và đã được đối chiếu độc lập ra sao?”**. Chỉ khi trả lời minh bạch, kết quả khám phá, kiểm định, phân khúc, thử nghiệm và dự báo trên Python/R mới có nền tảng dữ liệu đủ đáng tin để hỗ trợ quyết định.
