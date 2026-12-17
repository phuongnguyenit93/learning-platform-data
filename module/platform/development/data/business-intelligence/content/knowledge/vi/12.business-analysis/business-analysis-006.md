# Phân tích cohort, giữ chân và hành vi quay lại

## Mục tiêu bài học

Trong **Business Intelligence (BI)**, biết tổng số khách hàng mua hàng trong tháng là cần thiết nhưng chưa đủ để đánh giá doanh nghiệp đang phát triển bền vững hay chỉ liên tục thu hút khách mới. Một dashboard có thể báo **số đơn tăng** trong khi những khách đã mua ở các tháng trước lại ít quay lại hơn. Phân tích **cohort**, **retention** và **hành vi mua lại** giúp phân biệt hai hiện tượng này.

Bài học thuộc chủ đề **Phân tích kinh doanh** và liên hệ trực tiếp tới việc chuẩn hóa chỉ số, mô hình dữ liệu, xây báo cáo và kiểm tra kết quả trên Excel, Power BI, Tableau hoặc Looker.

Sau bài học, bạn có thể:

- Xác định đúng một **cohort** theo sự kiện gốc, chu kỳ thời gian và đối tượng phân tích.
- Tính **tỷ lệ giữ chân theo kỳ (period retention)**, **tỷ lệ khách mua lại**, số đơn mua lại và tỷ lệ quay lại trong một cửa sổ thời gian cố định.
- Đọc **cohort matrix** theo M0, M1, M2... mà không nhầm tháng lịch với tuổi của cohort.
- Phân biệt khách **mới**, **tiếp tục hoạt động**, **gián đoạn** và **quay lại sau gián đoạn (reactivated)**.
- Xử lý các kỳ chưa quan sát đủ, dữ liệu đến muộn, khách bị trùng ID và sự khác biệt giữa mua hàng, đăng ký, truy cập.
- Thiết kế mô hình và truy vấn SQL minh họa, đối soát số liệu trước khi phát hành dashboard.
- Đưa ra nhận định kinh doanh thận trọng, không biến tương quan trong cohort thành kết luận nhân quả.

> **Dữ liệu trong bài hoàn toàn giả định phục vụ học tập.** Các ngày, đơn hàng, giá trị và quy tắc mua hàng không đại diện cho doanh nghiệp thực tế. Khi áp dụng, phải theo định nghĩa KPI, thời điểm ghi nhận và trạng thái nguồn được người sở hữu nghiệp vụ phê duyệt.

## 1. Vì sao nhìn số khách hoạt động toàn bộ chưa đủ?

Giả sử hai tháng liên tiếp có cùng **100 khách mua hàng**:

- Tháng A: 80 khách cũ quay lại, 20 khách mới.
- Tháng B: 20 khách cũ quay lại, 80 khách mới.

Cả hai đều có **100 khách mua**, nhưng câu chuyện về **khả năng duy trì khách hàng** rất khác. Tháng B có thể đang phụ thuộc vào việc liên tục thu hút người mua mới, trong khi tháng A cho thấy cơ sở khách hàng cũ hoạt động nhiều hơn.

Tuy nhiên, hai con số đó vẫn chưa đủ để kết luận tháng nào “tốt hơn”: phải biết **quy mô tập khách đủ điều kiện**, **khoảng thời gian đã quan sát** và **chi phí thu hút/giữ chân** nếu muốn đánh giá hiệu quả kinh doanh.

**Cohort analysis** giải quyết một phần vấn đề bằng cách theo dõi **những nhóm khách có cùng điểm bắt đầu** qua các kỳ tiếp theo.

~~~mermaid
flowchart LR
    A["Sự kiện đầu tiên đủ điều kiện"] --> B["Gán khách vào cohort"]
    B --> C["Theo dõi từng kỳ sau cohort"]
    C --> D["Khách hoạt động / mua lại"]
    D --> E["Cohort matrix và KPI"]
    E --> F["Giả thuyết về hành vi và hành động"]
    G["Định nghĩa sự kiện, khách, kỳ, dữ liệu"] --> B
    G --> C
~~~

Điểm cốt lõi: **Không chỉ hỏi “tháng này có bao nhiêu khách?” mà hỏi “những khách bắt đầu ở kỳ nào đã tiếp tục làm gì trong các kỳ sau?”**

## 2. Từ điển khái niệm cần thống nhất

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Cohort** | Tập đối tượng có chung sự kiện hoặc đặc tính xác định trong cùng kỳ | Khách có **đơn mua hợp lệ đầu tiên** trong tháng 01/2026 |
| **Cohort period** | Kỳ dùng để tạo nhóm | Tháng của lần mua đầu |
| **Observation period** | Kỳ đang đo hành vi sau khi tạo nhóm | Tháng 02, 03, 04/2026 |
| **Cohort age / month index** | Số kỳ từ lúc gia nhập cohort | M0 = tháng đầu, M1 = tháng kế |
| **Active customer** | Khách có sự kiện hoạt động đáp ứng định nghĩa trong kỳ | Có ít nhất một đơn hoàn tất hợp lệ trong tháng |
| **Period retention** | Tỷ lệ thành viên cohort hoạt động trong một kỳ cụ thể | Khách của cohort tháng 1 hoạt động trong tháng 2 / tổng cohort tháng 1 |
| **Repeat purchaser** | Khách có **ít nhất hai giao dịch mua hợp lệ** theo phạm vi đo | Mua lần thứ hai trong tháng đầu hoặc tháng sau |
| **Repeat purchase rate** | Tỷ lệ khách đã thực hiện mua lại trong một tập xác định | Số khách mua từ hai lần trở lên / số khách thuộc cohort |
| **Reactivation / resurrection** | Khách hoạt động trở lại sau ít nhất một kỳ không hoạt động, theo quy tắc | Mua tháng 1, không mua tháng 2, lại mua tháng 3 |
| **Churn** | Khách được xác định là rời bỏ theo một định nghĩa quan sát | Không mua trong 90 ngày sau lần mua cuối, nếu đó là quy tắc đã duyệt |

**Retention**, **repeat purchase** và **reactivation** không phải ba tên của một chỉ số. Một khách mua hai lần **trong tháng đầu** được tính là **repeat purchaser** nhưng chưa chắc xuất hiện trong **retention M1**. Một khách bỏ M1 rồi mua lại ở M2 thuộc **reactivation M2** và đồng thời **active ở M2**.

### 2.1. Không có một định nghĩa “active” áp dụng cho mọi sản phẩm

- **Thương mại điện tử:** Khách có đơn hoàn tất/được thanh toán đủ điều kiện.
- **Ứng dụng:** Người dùng thực hiện hành động cốt lõi (không nhất thiết chỉ mở ứng dụng).
- **Dịch vụ đăng ký:** Tài khoản còn quyền sử dụng có thể là **subscribed**, nhưng không tự đồng nghĩa với **active usage**.
- **B2B:** Tổ chức có giao dịch, đăng nhập hoặc sử dụng tính năng quan trọng; đơn vị quan sát có thể là **account**, không phải cá nhân.

Nếu dùng truy cập website làm “retention mua hàng” thì kết luận sai: khách có thể truy cập nhưng không mua. Trong phần thực hành này, **active = có ít nhất một đơn mua đủ điều kiện trong kỳ**.

## 3. Chọn đúng sự kiện gốc và đơn vị phân tích

### 3.1. Cohort theo đăng ký hay theo lần mua đầu tiên?

Hai cohort khác nhau:

- **Signup cohort:** Nhóm người đăng ký lần đầu trong một tháng, phù hợp nghiên cứu kích hoạt sử dụng hoặc chuyển đổi.
- **First-purchase cohort:** Nhóm khách có **đơn mua hợp lệ đầu tiên** trong một tháng, phù hợp nghiên cứu mua lại.

Ví dụ khách đăng ký ngày 20/12/2025 nhưng mua đơn đầu tiên ngày 05/01/2026:

- Cohort đăng ký: **12/2025**.
- Cohort mua đầu: **01/2026**.

Không được ghi “cohort tháng 1” mà không nói cohort được tạo từ **đăng ký, mua hàng, kích hoạt hay một sự kiện khác**.

### 3.2. Đối tượng theo dõi là ai?

Có thể chọn **customer_id**, **account_id**, **household_id**, **organization_id** hoặc ID người dùng ứng dụng. Mẫu số phải dựa trên một khóa ổn định và được định nghĩa rõ.

Rủi ro cần kiểm tra:

- Một khách có hai tài khoản hoặc đổi ID.
- Khách dùng nhiều thiết bị, đăng nhập và không đăng nhập.
- Dữ liệu khách bị hợp nhất sau này.
- Một tài khoản B2B có nhiều người sử dụng.
- Nguồn thiếu customer_id hoặc chỉ có email/số điện thoại chưa được phép sử dụng.

**Không nên tự gộp khách theo tên hoặc thông tin nhận dạng nhạy cảm** nếu không có quy trình và quyền hợp lệ. Những khách chưa xác định danh tính cần được thống kê riêng; cách loại hay phân bổ phải theo quy tắc chỉ số.

### 3.3. Giao dịch hợp lệ phải có hợp đồng nghiệp vụ

Đối với bài này, một đơn được tính khi:

1. Đơn có **order_id duy nhất** và customer_id hợp lệ.
2. Đơn có trạng thái **COMPLETED** theo quy ước giả định.
3. Đơn **không bị hoàn toàn bộ** và không phải đơn thử nghiệm.
4. Có thời điểm hoàn tất hợp lệ.
5. Các dòng lịch sử cùng order_id được xử lý để **một đơn chỉ đếm một lần**.

Điều kiện này là **giả định để luyện tập**, không phải chuẩn chung cho mọi ngành. Nếu doanh nghiệp tính đơn **PAID** thay vì **COMPLETED**, cohort và retention có thể thay đổi.

**Lưu ý về hoàn tiền:** Một đơn mua hợp lệ sau đó hoàn toàn bộ có thể cần được loại hoặc điều chỉnh theo chính sách; phải xác định cả **thời điểm xét điều kiện** và cách tái tính báo cáo kỳ đã chốt.

## 4. Chọn chu kỳ thời gian và cách đánh chỉ số cohort

Ví dụ dùng **cohort theo tháng dương lịch** tại **Asia/Ho_Chi_Minh**, không phải khoảng 30 ngày từ lần mua đầu.

| Cohort | M0 | M1 | M2 | M3 |
|---|---|---|---|---|
| Khách mua đầu tháng 01/2026 | Tháng 01 | Tháng 02 | Tháng 03 | Tháng 04 |
| Khách mua đầu tháng 02/2026 | Tháng 02 | Tháng 03 | Tháng 04 | Tháng 05 |
| Khách mua đầu tháng 03/2026 | Tháng 03 | Tháng 04 | Tháng 05 | Tháng 06 |

**M0, M1, M2 là tuổi của cohort**, không phải tên tháng cố định:

- Cohort tháng 1 ở **M1** được đo vào tháng 2.
- Cohort tháng 2 ở **M1** được đo vào tháng 3.
- Cohort tháng 3 ở **M1** được đo vào tháng 4.

Không so cohort tháng 1 M1 với cohort tháng 2 ở tháng 2: tháng 2 là **M0** của cohort tháng 2.

### 4.1. Mốc thời gian và múi giờ

Trong ví dụ, kỳ bắt đầu lúc **00:00 giờ Việt Nam ngày đầu tháng** và kết thúc ngay trước **00:00 ngày đầu tháng kế tiếp**. Có thể mô tả bằng **khoảng nửa mở**:

~~~text
Tháng 04/2026:
[2026-04-01 00:00:00 Asia/Ho_Chi_Minh,
 2026-05-01 00:00:00 Asia/Ho_Chi_Minh)
~~~

Nếu timestamp lưu bằng UTC, phải quy đổi về múi giờ nghiệp vụ **trước khi** xác định tháng. Giao dịch sát 00:00 có thể thuộc tháng khác nếu lấy trực tiếp ngày UTC.

### 4.2. Cohort tháng khác cửa sổ 30 ngày

Một khách mua ngày **12/01/2026** rồi mua ngày **17/02/2026**:

- Có hoạt động ở **M1 của cohort tháng 1**.
- Khoảng cách giữa hai đơn là **36 ngày**, nên **không** phải mua lại trong 30 ngày tính từ lần đầu.

Do đó, **M1 retention không đồng nghĩa với “mua lại trong vòng 30 ngày”**. Nếu cần đo 30 ngày, phải dùng cửa sổ ngày tính từ sự kiện gốc của từng khách.

## 5. Bộ dữ liệu minh họa gồm 12 khách hàng

Giả sử đã nhận đầy đủ dữ liệu giao dịch đủ điều kiện đến hết **30/04/2026** theo giờ Việt Nam. Không có khách nào trong 12 người này có đơn đủ điều kiện trước **01/01/2026**. Giá trị giao dịch trong bảng tính bằng **nghìn VND**; ngày ghi theo **dd/MM/2026**.

Bảng dưới gộp giao dịch theo khách **để dễ đọc**. Trong bảng fact thực tế, **mỗi thời điểm mua tương ứng một dòng đơn có order_id riêng**.

| Khách | Các đơn COMPLETED hợp lệ (ngày: giá trị nghìn VND) | Cohort |
|---|---|---|
| C01 | 05/01: 100; 03/02: 120; 20/02: 80; 10/04: 150 | 01/2026 |
| C02 | 12/01: 200; 17/02: 90; 08/03: 110 | 01/2026 |
| C03 | 21/01: 150; 12/03: 100 | 01/2026 |
| C04 | 28/01: 80; 15/04: 100 | 01/2026 |
| C05 | 04/02: 120; 11/03: 90; 08/04: 160 | 02/2026 |
| C06 | 09/02: 100; 09/04: 50 | 02/2026 |
| C07 | 16/02: 140; 20/03: 60; 25/03: 40 | 02/2026 |
| C08 | 26/02: 70 | 02/2026 |
| C09 | 02/03: 200; 01/04: 100 | 03/2026 |
| C10 | 05/03: 150; 28/04: 180 | 03/2026 |
| C11 | 16/03: 90; 22/03: 110 | 03/2026 |
| C12 | 24/03: 160 | 03/2026 |

Có thêm hai bản ghi **không đủ điều kiện**, chỉ dùng để minh họa bước làm sạch:

- C04 có một đơn **CANCELLED** ngày 10/02, giá trị 999 nghìn VND. Đơn này **không** khiến C04 hoạt động ở tháng 2.
- C08 có một đơn **đã hoàn tiền toàn bộ** ngày 15/03, giá trị 200 nghìn VND. Đơn này **không** khiến C08 hoạt động ở tháng 3.

**Quy ước dữ liệu mẫu:** 27 đơn trong bảng chính đã hoàn tất và không hoàn toàn bộ; hai đơn ngoại lệ nằm ngoài bảng chính, không tham gia số lượng, tiền hay retention. Mỗi khách có cùng ID xuyên suốt. Mốc dữ liệu 30/04 được coi là đầy đủ cho tất cả giao dịch từ tháng 1 đến tháng 4, trừ khi nêu tình huống dữ liệu muộn riêng.

### 5.1. Đối soát số đơn và giá trị theo cohort

| Cohort | Số khách ban đầu | Số đơn hợp lệ đến 30/04 | Tổng giá trị (nghìn VND) |
|---|---:|---:|---:|
| 01/2026 | 4 | 11 | 1.280 |
| 02/2026 | 4 | 9 | 830 |
| 03/2026 | 4 | 7 | 990 |
| **Tổng** | **12** | **27** | **3.100** |

Giá trị **3.100 nghìn VND = 3.100.000 VND**. Không cộng hai đơn hủy/hoàn toàn bộ vào kết quả này.

### 5.2. Đối soát theo tháng lịch

| Tháng lịch | Số đơn hợp lệ | Giá trị hợp lệ (nghìn VND) |
|---|---:|---:|
| 01/2026 | 4 | 530 |
| 02/2026 | 7 | 720 |
| 03/2026 | 10 | 1.110 |
| 04/2026 | 6 | 740 |
| **Tổng** | **27** | **3.100** |

Kiểm tra:

~~~text
Số đơn: 4 + 7 + 10 + 6 = 27
Giá trị: 530 + 720 + 1.110 + 740 = 3.100 nghìn VND

Tổng theo tháng lịch = Tổng theo cohort
                      = 3.100 nghìn VND
~~~

Khi tổng theo cohort không khớp tổng theo tháng lịch trên cùng tập giao dịch, cần tìm lỗi **gán cohort, chuyển kỳ, JOIN hoặc lọc trạng thái** trước khi phân tích xu hướng.

## 6. Tính cohort size và monthly retention

### 6.1. Công thức

Với cohort C có N khách ban đầu và tháng tuổi M_k:

~~~text
Monthly Retention(C, M_k)
= Số khách khác nhau thuộc C có >= 1 đơn hợp lệ trong M_k
  / Số khách ban đầu của C
  × 100%
~~~

Ở đây:

- Mẫu số **N không thay đổi** khi k tăng.
- Mỗi khách được tính **tối đa một lần trong mỗi tháng**, dù mua nhiều đơn.
- M0 = 100% theo chính định nghĩa **first-purchase cohort**, vì mỗi người có ít nhất đơn đầu trong tháng gia nhập.
- Không dùng số **đơn hàng** làm tử số nếu KPI tên là tỷ lệ **khách** giữ chân.

### 6.2. Tính cohort 01/2026

Cohort tháng 1 có **C01–C04**, tức **4 khách**.

- **M0 (tháng 1):** C01, C02, C03, C04 → 4/4 = **100%**.
- **M1 (tháng 2):** C01 và C02 mua. C01 có **hai đơn** nhưng chỉ tính **một khách** → 2/4 = **50%**.
- **M2 (tháng 3):** C02 và C03 mua → 2/4 = **50%**.
- **M3 (tháng 4):** C01 và C04 mua → 2/4 = **50%**.

Không được hiểu “50% ở M3” là “chỉ còn hai khách từng quay lại” — thực tế **cả bốn khách của cohort tháng 1 đều đã mua lại ít nhất một lần** tính đến 30/04.

### 6.3. Tính cohort 02/2026

Cohort tháng 2 có **C05–C08**, tức **4 khách**.

- **M0 (tháng 2):** cả bốn khách → **100%**.
- **M1 (tháng 3):** C05, C07 → 2/4 = **50%**. C07 có hai đơn tháng 3 nhưng chỉ là một khách active.
- **M2 (tháng 4):** C05, C06 → 2/4 = **50%**.
- **M3 (tháng 5):** Chưa nằm trong khoảng quan sát đến hết tháng 4 → **chưa có dữ liệu quan sát**, không ghi 0%.

### 6.4. Tính cohort 03/2026

Cohort tháng 3 có **C09–C12**, tức **4 khách**.

- **M0 (tháng 3):** cả bốn khách → **100%**. C11 mua thêm trong M0 không làm số khách thành 5.
- **M1 (tháng 4):** C09, C10 → 2/4 = **50%**.
- **M2 (tháng 5), M3 (tháng 6):** Chưa quan sát đủ → **N/A**, không phải 0%.

## 7. Đọc ma trận cohort chính xác

### 7.1. Ma trận số khách active

| First-purchase cohort | Cohort size | M0 | M1 | M2 | M3 |
|---|---:|---:|---:|---:|---:|
| 01/2026 | 4 | 4 | 2 | 2 | 2 |
| 02/2026 | 4 | 4 | 2 | 2 | — |
| 03/2026 | 4 | 4 | 2 | — | — |

Dấu **—** có nghĩa **kỳ chưa đủ thời gian quan sát** tại thời điểm chốt dữ liệu, không phải không có ai mua.

### 7.2. Ma trận retention theo phần trăm

| First-purchase cohort | Cohort size | M0 | M1 | M2 | M3 |
|---|---:|---:|---:|---:|---:|
| 01/2026 | 4 | 100% | 50% | 50% | 50% |
| 02/2026 | 4 | 100% | 50% | 50% | — |
| 03/2026 | 4 | 100% | 50% | — | — |

Bảng trên **không** chứng minh các cohort luôn giữ chân đúng 50% ở mọi tháng tương lai; nó chỉ mô tả **những kỳ đã có dữ liệu** của 12 khách giả định.

### 7.3. Không đưa ô chưa quan sát vào mẫu số

Nếu muốn tổng hợp retention M2 từ những cohort đã đủ độ trưởng thành:

~~~text
Cohort 01/2026 M2: 2 / 4
Cohort 02/2026 M2: 2 / 4
Cohort 03/2026 M2: N/A (chưa quan sát)

Retention M2 gộp theo khách, với hai cohort đã trưởng thành:
(2 + 2) / (4 + 4)
= 4/8 = 50%
~~~

**Sai:** (2 + 2 + 0) / 12 = 33,33% nếu coi cohort tháng 3 M2 là 0 khi thực tế chưa tới tháng 5.

Cần công bố rõ cohort nào đã được tính cho mỗi tuổi M_k, đặc biệt nếu ma trận có nhiều kỳ và kích thước cohort khác nhau.

### 7.4. Tại sao retention theo tháng có thể tăng lại?

Với **period retention**, một khách có thể không mua ở M1 rồi quay lại M2. Vì vậy chuỗi tỷ lệ **có thể tăng, giảm hoặc giữ nguyên** theo từng kỳ.

Chẳng hạn:

- C03 của cohort tháng 1 **không** mua tháng 2 nhưng có mua tháng 3.
- C04 không mua tháng 2 và tháng 3 nhưng mua tháng 4.

Nếu biểu đồ được định nghĩa là **“tỷ lệ khách chưa từng rời bỏ theo tháng”**, đó là một metric khác và thường có cách tính khác. Không ép period retention thành một đường bắt buộc giảm đều.

## 8. Mua lại: phân biệt khách, đơn và thời gian

### 8.1. Khách mua lại ít nhất một lần

Với cohort xác định từ **đơn hợp lệ đầu tiên**, khách được gọi là **repeat purchaser** nếu có **ít nhất hai đơn hợp lệ**, không nhất thiết khác tháng.

~~~text
Repeat Purchase Rate (tính đến ngày chốt)
= Số khách có >= 2 đơn hợp lệ trong cửa sổ quan sát
  / Số khách trong tập cohort tương ứng
  × 100%
~~~

Tính đến hết 30/04:

- Cohort tháng 1: C01, C02, C03, C04 đều mua ít nhất hai lần → **4/4 = 100%**.
- Cohort tháng 2: C05, C06, C07 mua lại; C08 chưa → **3/4 = 75%**.
- Cohort tháng 3: C09, C10, C11 mua lại; C12 chưa → **3/4 = 75%**.

Toàn bộ 12 khách có **10 người từng mua lại**:

~~~text
Tỷ lệ khách từng mua lại trong mẫu = 10/12 × 100%
                                 ≈ 83,33%
~~~

**Thận trọng:** Cohort tháng 1 có tối đa gần bốn tháng theo dõi, còn cohort tháng 3 mới có gần hai tháng. So sánh **100% với 75%** ở cùng ngày chốt không chứng minh cohort tháng 1 “tốt hơn”, vì **cơ hội được quan sát mua lại khác nhau**.

### 8.2. Số đơn mua lại khác số khách mua lại

Mỗi khách có một đơn đầu tiên; trong tập ví dụ có **12 đơn đầu** và **27 đơn hợp lệ** tất cả.

~~~text
Số đơn sau đơn đầu = 27 - 12 = 15 đơn

Khách có ít nhất một đơn sau đơn đầu = 10 khách
~~~

Không gọi **15/27 ≈ 55,56%** là tỷ lệ khách mua lại. Đây là **tỷ trọng số đơn không phải đơn đầu trong tổng đơn**; mẫu số của nó là **đơn**, không phải khách.

Tương tự, một khách như C01 có nhiều đơn hơn người khác; nếu đếm số đơn thay vì khách, họ có thể làm kết quả bị lệch về nhóm mua thường xuyên.

### 8.3. Mua lại ngay trong tháng đầu

C11 mua ngày **16/03** và **22/03**:

- Là **repeat purchaser** ngay trong **M0**.
- Được tính **một khách active M0**, không phải hai.
- **Không active M1** vì không có đơn hợp lệ trong tháng 4.

Đây là ví dụ trực tiếp giải thích vì sao **tỷ lệ khách mua lại** khác **M1 retention**.

## 9. Đo mua lại trong cửa sổ cố định, ví dụ 30 ngày

Để so sánh các cohort có thời gian theo dõi khác nhau, có thể dùng chỉ số **mua lại trong vòng 30 ngày kể từ đơn đầu**.

Định nghĩa minh họa:

- Mốc đầu: **thời điểm hoàn tất đơn hợp lệ đầu tiên** của từng khách.
- Tìm **đơn hợp lệ thứ hai trở đi** xảy ra **sau mốc đầu** và **không quá 30 × 24 giờ** kể từ mốc đầu.
- Mỗi khách chỉ được tính một lần ở tử số.
- Mỗi khách trong mẫu số phải đã có **đủ 30 ngày quan sát** sau lần mua đầu; nếu không, loại khỏi mẫu đủ trưởng thành hoặc trình bày trạng thái chưa đủ quan sát.

Nếu chỉ có DATE mà thiếu giờ, cần quy ước có tính ngày thứ 30 hay không; kết quả có thể khác so với cửa sổ chính xác theo giờ. Bộ ví dụ dưới đây dùng ngày để minh họa với quy ước **tính đến hết ngày thứ 30**, vì không có giờ chi tiết.

Từ dữ liệu đã cho:

| Cohort | Khách mua lại trong 30 ngày (theo ngày minh họa) | Số đủ điều kiện theo dõi | Tỷ lệ |
|---|---|---:|---:|
| 01/2026 | C01 (05/01 → 03/02: 29 ngày) | 4 | 25% |
| 02/2026 | Không có khách nào | 4 | 0% |
| 03/2026 | C09 (02/03 → 01/04: 30 ngày), C11 (16/03 → 22/03: 6 ngày) | 4 | 50% |

C02 mua lại tháng 2 nhưng **36 ngày** sau lần đầu; do đó xuất hiện trong **M1 retention** mà **không** nằm trong chỉ số mua lại 30 ngày.

Vì bộ dữ liệu được coi là đầy đủ đến hết 30/04 và khách mua lần đầu muộn nhất là 24/03, **tất cả 12 khách đều có đủ 30 ngày quan sát**. Với nguồn thật có trễ đồng bộ, phải kiểm tra dữ liệu đã đến đủ trước khi coi cửa sổ trưởng thành.

**Lưu ý:** Chỉ số mua lại 30 ngày theo ngày lịch của ví dụ không đồng nghĩa với “M1 retention”. Không trình bày hai tỷ lệ trong cùng biểu đồ mà thiếu tên và định nghĩa.

## 10. Hành vi quay lại sau gián đoạn và định nghĩa churn

### 10.1. Bốn trạng thái đơn giản theo tháng

Một cách phân nhóm hành vi ở từng kỳ:

- **NEW:** Lần đầu có giao dịch hợp lệ ở tháng hiện tại (M0).
- **CONTINUING:** Active tháng hiện tại và **cũng active tháng ngay trước**, không phải khách mới.
- **REACTIVATED:** Active tháng hiện tại, **không active ít nhất một tháng giữa hai lần hoạt động**, và từng active trước đó.
- **INACTIVE THIS MONTH:** Từng có giao dịch nhưng không có giao dịch đủ điều kiện ở tháng đang xét.

Nhóm **INACTIVE THIS MONTH** không tự đồng nghĩa **khách đã rời bỏ vĩnh viễn**. Khách có thể mua theo chu kỳ dài hoặc quay lại sau nhiều tháng.

### 10.2. Ví dụ reactivation từ dữ liệu

Các hành vi minh họa:

| Khách | Tháng có giao dịch hợp lệ | Diễn giải |
|---|---|---|
| C01 | 01, 02, 04 | Quay lại ở **04** sau một tháng 03 không hoạt động |
| C02 | 01, 02, 03 | Hoạt động liên tiếp trong ba tháng |
| C03 | 01, 03 | Quay lại ở **03** sau tháng 02 không hoạt động |
| C04 | 01, 04 | Quay lại ở **04** sau tháng 02 và 03 không hoạt động |
| C06 | 02, 04 | Quay lại ở **04** sau tháng 03 không hoạt động |
| C11 | 03, 03 | Hai đơn cùng tháng; không phải reactivation ở tháng sau |

Theo quy tắc **ít nhất một tháng trống nằm giữa hai tháng có giao dịch**, có **4 lần quay lại sau gián đoạn** trong dữ liệu: C01 ở tháng 4, C03 ở tháng 3, C04 ở tháng 4 và C06 ở tháng 4.

**Reactivation theo tháng** là một quan sát khác với tỷ lệ mua lại bất kỳ lúc nào. Ví dụ C11 có mua lại nhưng không có sự kiện reactivation theo tháng.

### 10.3. Churn phụ thuộc mô hình kinh doanh

Không nên định nghĩa “churn” là **không mua trong một tháng** một cách máy móc:

- Với siêu thị, khách không mua trong 30 ngày có thể cần theo dõi.
- Với sản phẩm mua mỗi sáu tháng, không mua trong 30 ngày là bình thường.
- Với thuê bao, churn có thể là **hủy gói/không gia hạn**, khác với không sử dụng ứng dụng trong một tháng.
- Với B2B có hợp đồng, thời điểm không gia hạn và trạng thái hợp đồng có thể quan trọng hơn lịch truy cập.

Nếu doanh nghiệp chọn churn = “không có giao dịch hợp lệ trong 90 ngày sau lần mua cuối”, cần viết rõ **cửa sổ**, **sự kiện** và **trạng thái lịch sử**. Khách chưa đủ 90 ngày kể từ lần mua cuối **không được đánh dấu churn chỉ vì chưa có thêm đơn**.

## 11. Giá trị mua hàng theo cohort: đừng nhầm tiền với retention

Cohort analysis có thể theo dõi **số khách**, **số đơn** và **giá trị giao dịch** qua tuổi cohort. Mỗi số có mẫu số và ý nghĩa khác nhau.

### 11.1. Giá trị theo tuổi cohort

Với đơn vị **nghìn VND**:

| Cohort | M0 | M1 | M2 | M3 | Tổng đến 30/04 |
|---|---:|---:|---:|---:|---:|
| 01/2026 | 530 | 290 | 210 | 250 | 1.280 |
| 02/2026 | 430 | 190 | 210 | — | 830 |
| 03/2026 | 710 | 280 | — | — | 990 |

**Cohort tháng 3 M0 = 710** gồm các đơn đầu của bốn khách (**600 nghìn VND**) cộng đơn thứ hai của C11 (**110 nghìn VND**) ngay trong tháng 3. M0 retention vẫn là 4/4 = 100% vì đo **khách**, không đo số đơn hay tiền.

### 11.2. Giá trị trung bình tích lũy mỗi khách trong cohort

Một KPI khác có thể là **giá trị mua hợp lệ tích lũy trên mỗi khách ban đầu**:

~~~text
Cumulative Value per Original Cohort Customer
= Tổng giá trị đơn hợp lệ của cohort từ M0 đến M_k
  / Số khách ban đầu của cohort
~~~

Ví dụ cohort 01/2026 đến hết M3:

~~~text
(530 + 290 + 210 + 250) nghìn VND / 4 khách
= 1.280 / 4
= 320 nghìn VND/khách ban đầu
~~~

Đây là **giá trị giao dịch tích lũy**, **không phải lợi nhuận**, và cũng **không tự động là customer lifetime value (CLV)** theo nghĩa kinh tế nếu chưa trừ chi phí và chưa có mô hình dòng tiền, thời gian sống, chiết khấu phù hợp.

### 11.3. Không nhầm tỷ trọng tiền với tỷ lệ khách

Một cohort có thể chỉ **50% khách hoạt động** ở M1 nhưng những khách còn lại mua đơn lớn; số tiền M1 có thể cao hoặc thấp hơn M0. Vì vậy, nên theo dõi song song:

- Số khách trong cohort ban đầu.
- Số khách active và retention.
- Số đơn hợp lệ.
- Giá trị đơn hợp lệ, tách tiền tệ nếu có nhiều loại tiền.
- Giá trị mua trên mỗi khách active và trên mỗi khách gốc, gọi đúng tên.
- Chất lượng dữ liệu, phạm vi và kỳ đang xét.

**Không cộng lẫn VND với USD** trong bảng giá trị cohort; nếu muốn báo cáo một đơn vị tiền, cần tỷ giá, ngày tỷ giá và chính sách được phê duyệt.

## 12. Thiết kế dữ liệu phục vụ cohort trong BI

### 12.1. Fact giao dịch

Một bảng giao dịch có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| order_id | Khóa duy nhất mỗi đơn sau khi xử lý trùng |
| customer_id | Khách được theo dõi |
| completed_at_utc | Thời điểm hoàn tất đủ điều kiện |
| local_order_date | Ngày sự kiện theo múi giờ báo cáo |
| order_month | Đầu tháng của ngày sự kiện |
| order_status | Trạng thái nghiệp vụ |
| is_full_refund | Cờ hoàn toàn bộ, theo quy tắc nguồn |
| is_test | Cờ dữ liệu thử nghiệm |
| valid_amount_vnd | Giá trị đơn đã chuẩn hóa và đủ điều kiện |
| source_updated_at_utc | Truy vết dữ liệu nguồn cập nhật |

**Grain:** Một dòng trên **một đơn được định danh** sau xử lý trùng. Nếu dữ liệu nguồn là **dòng mặt hàng**, **sự kiện trạng thái** hoặc **lịch sử snapshot**, cần đưa về grain đơn hoặc COUNT DISTINCT hợp lệ trước khi suy cohort.

### 12.2. Bảng cohort khách hàng

Có thể tạo **dim_customer_cohort**:

| Trường | Ý nghĩa |
|---|---|
| customer_id | Khóa khách |
| first_valid_order_at | Mốc mua đầu được duyệt |
| first_valid_order_month | Cohort tháng đầu |
| acquisition_channel_at_first_order | Kênh của đơn đầu |
| cohort_rule_version | Phiên bản quy tắc cohort |
| cohort_data_as_of | Thời điểm dữ liệu đã xác minh |

**Không gán cohort bằng tháng của đơn đang được báo cáo**. Cohort của một khách thường được quyết định bằng **sự kiện đầu đủ điều kiện** và giữ ổn định theo định nghĩa. Nếu có đơn cũ đến muộn hoặc thay đổi trạng thái hoàn trả, cohort có thể cần tính lại có kiểm soát.

### 12.3. Bảng hoạt động khách–tháng

Để đếm active customer, nên tạo bảng trung gian:

**Một dòng = một customer_id trong một tháng có ít nhất một giao dịch đủ điều kiện.**

Ví dụ C01 có hai đơn tháng 2, nhưng bảng hoạt động chỉ có **một dòng (C01, 02/2026)**.

| customer_id | cohort_month | activity_month | month_index |
|---|---|---|---:|
| C01 | 01/2026 | 01/2026 | 0 |
| C01 | 01/2026 | 02/2026 | 1 |
| C01 | 01/2026 | 04/2026 | 3 |
| C03 | 01/2026 | 01/2026 | 0 |
| C03 | 01/2026 | 03/2026 | 2 |

Từ bảng này:

- **COUNT DISTINCT customer_id** theo cohort và month_index cho active customers.
- Mẫu số lấy từ **bảng kích thước cohort**, không lấy từ số active ở M0 sau khi lọc bỏ dòng lỗi.
- Kỳ không active nhưng **đã quan sát đủ** phải được hiển thị thành **0** nếu cần ma trận đầy đủ.
- Kỳ **chưa quan sát đủ** phải được giữ **N/A**, không tự sinh 0.

### 12.4. Mô hình sao minh họa

~~~mermaid
flowchart LR
    A["FactOrders: một đơn"] --> B["CustomerCohort: một khách"]
    A --> C["DimDate: vai trò ngày hoàn tất"]
    A --> D["DimChannel: kênh nguồn"]
    A --> E["Quality/Status rule"]
    B --> F["Cohort size"]
    A --> G["Customer-month activity"]
    G --> H["Retention matrix"]
    F --> H
    I["Maturity calendar & data watermark"] --> H
    H --> J["Dashboard / phân tích"]
~~~

Khi phân tích theo **kênh thu hút ban đầu**, lấy kênh của **đơn đầu đủ điều kiện** thay vì kênh mua hiện tại. Nếu không, một khách chuyển từ WEB sang STORE có thể bị phân loại lại giữa các cohort, làm biến dạng nhận định về nguồn khách.

## 13. SQL tính retention theo tháng

Đoạn SQL bên dưới là **minh họa cho PostgreSQL** (vì sử dụng **TIMESTAMPTZ**, **AT TIME ZONE**, **DATE_TRUNC** và **generate_series**). Cần thay tên bảng/cột phù hợp và xác nhận chính sách trạng thái, hoàn tiền của hệ thống thật.

Giả định bảng **fact_orders** có:

- order_id duy nhất, customer_id xác định.
- **completed_at_utc TIMESTAMPTZ**.
- **order_status** với giá trị COMPLETED cho giao dịch đủ điều kiện.
- **is_fully_refunded BOOLEAN**, **is_test BOOLEAN**.
- Dữ liệu được xác minh đầy đủ đến hết **30/04/2026 giờ Việt Nam**.

### 13.1. Từ giao dịch đến ma trận đã đủ kỳ quan sát

~~~sql
WITH qualified_orders AS (
    SELECT
        order_id,
        customer_id,
        DATE_TRUNC(
            'month',
            completed_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS order_month
    FROM fact_orders
    WHERE order_status = 'COMPLETED'
      AND COALESCE(is_fully_refunded, FALSE) = FALSE
      AND COALESCE(is_test, FALSE) = FALSE
      AND customer_id IS NOT NULL
      AND completed_at_utc IS NOT NULL
      AND completed_at_utc < TIMESTAMPTZ '2026-05-01 00:00:00+07'
),
first_purchase AS (
    SELECT
        customer_id,
        MIN(order_month) AS cohort_month
    FROM qualified_orders
    GROUP BY customer_id
),
cohort_sizes AS (
    SELECT
        cohort_month,
        COUNT(*) AS cohort_size
    FROM first_purchase
    GROUP BY cohort_month
),
monthly_activity AS (
    SELECT DISTINCT
        f.cohort_month,
        q.customer_id,
        q.order_month
    FROM first_purchase AS f
    JOIN qualified_orders AS q
      ON q.customer_id = f.customer_id
),
observed_months AS (
    SELECT
        s.cohort_month,
        s.cohort_size,
        periods.period_start::date AS activity_month
    FROM cohort_sizes AS s
    CROSS JOIN LATERAL generate_series(
        s.cohort_month::timestamp,
        TIMESTAMP '2026-04-01 00:00:00',
        INTERVAL '1 month'
    ) AS periods(period_start)
)
SELECT
    o.cohort_month,
    (
        (EXTRACT(YEAR FROM o.activity_month)
          - EXTRACT(YEAR FROM o.cohort_month)) * 12
        + EXTRACT(MONTH FROM o.activity_month)
          - EXTRACT(MONTH FROM o.cohort_month)
    )::integer AS month_index,
    o.cohort_size,
    COUNT(a.customer_id) AS active_customers,
    ROUND(
        100.0 * COUNT(a.customer_id)
        / NULLIF(o.cohort_size, 0),
        2
    ) AS retention_pct
FROM observed_months AS o
LEFT JOIN monthly_activity AS a
  ON a.cohort_month = o.cohort_month
 AND a.order_month = o.activity_month
GROUP BY o.cohort_month, o.activity_month, o.cohort_size
ORDER BY o.cohort_month, month_index;
~~~

Ý nghĩa từng bước:

1. **qualified_orders:** Chọn đơn đủ điều kiện **trước thời điểm cắt dữ liệu**, chuẩn hóa tháng theo giờ Việt Nam.
2. **first_purchase:** Mỗi khách được gán **tháng của đơn đủ điều kiện sớm nhất**.
3. **cohort_sizes:** Đếm khách ban đầu, **một khách một lần**.
4. **monthly_activity:** Dùng **DISTINCT** để khách có nhiều đơn trong cùng tháng vẫn chỉ xuất hiện một lần.
5. **observed_months:** Sinh các tháng **đã đủ phạm vi quan sát**, tránh tự tạo tháng 5/6 với tỷ lệ 0.
6. **LEFT JOIN:** Với tháng đã quan sát mà không có giao dịch của cohort, COUNT trả **0**, không bỏ trống hàng.
7. **month_index:** Dùng hiệu năm/tháng để tính tuổi cohort; không chia số ngày cho 30.

Kết quả mong đợi từ bộ dữ liệu mẫu có **3 cohort × số tháng đã quan sát**: bốn hàng cho tháng 1, ba hàng cho tháng 2, hai hàng cho tháng 3. Các tỷ lệ đúng như ma trận ở mục 7.

**Giới hạn cần hiểu:** Truy vấn dùng thời điểm cắt **30/04** cố định để giải thích. Trong hệ thống thật cần thay bằng **data watermark** hoặc ngày chốt được phê duyệt, và chỉ sinh kỳ đã **đủ dữ liệu**. Đừng mặc định mỗi tháng đã kết thúc trên lịch là dữ liệu nguồn đã đến đầy đủ.

### 13.2. Kiểm tra khách mua lại

Nếu fact có một dòng mỗi đơn hợp lệ, truy vấn đếm khách mua lại như sau:

~~~sql
WITH qualified_orders AS (
    SELECT
        customer_id,
        order_id
    FROM fact_orders
    WHERE order_status = 'COMPLETED'
      AND COALESCE(is_fully_refunded, FALSE) = FALSE
      AND COALESCE(is_test, FALSE) = FALSE
      AND customer_id IS NOT NULL
      AND completed_at_utc < TIMESTAMPTZ '2026-05-01 00:00:00+07'
),
customer_order_counts AS (
    SELECT
        customer_id,
        COUNT(DISTINCT order_id) AS valid_orders
    FROM qualified_orders
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS customers_with_purchase,
    SUM(CASE WHEN valid_orders >= 2 THEN 1 ELSE 0 END)
        AS repeat_customers,
    ROUND(
        100.0 * SUM(CASE WHEN valid_orders >= 2 THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0),
        2
    ) AS repeat_purchase_pct
FROM customer_order_counts;
~~~

Với giả định toàn bộ lịch sử mua hợp lệ và 12 khách minh họa, kết quả là **12 khách từng mua**, **10 khách mua từ hai lần trở lên**, tỷ lệ **83,33%**.

**Cảnh báo quan trọng:** Truy vấn này đo mua lại tính đến thời điểm cắt, **không chuẩn hóa cùng một khoảng theo dõi** cho các cohort. Nếu cần so sánh hiệu quả cohort công bằng hơn, hãy tính chỉ số **mua lại trong vòng 30 ngày** và loại khỏi mẫu số những khách chưa đủ 30 ngày quan sát.

### 13.3. Kiểm tra kỹ thuật trước khi tin kết quả

~~~sql
SELECT order_id, COUNT(*) AS row_count
FROM fact_orders
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Với bảng fact được cam kết **một dòng/order_id**, truy vấn phải không trả hàng. Nếu nguồn lưu sự kiện hoặc snapshot, cần xây lại grain trước khi dùng truy vấn cohort.

Ngoài ra kiểm tra:

- Khách được gán **đúng một cohort** trong một phiên bản quy tắc.
- Dòng giao dịch của khách không bị JOIN nhân đôi khi thêm kênh/cửa hàng.
- Ngày hoàn tất hợp lệ và múi giờ đúng.
- Đơn hủy, hoàn toàn bộ, thử nghiệm có được loại thống nhất không.
- Tổng đơn hợp lệ, tổng giá trị và số khách khớp dữ liệu nguồn.
- Số khách active một tháng không lớn hơn cohort size, trừ khi đã thay đổi định nghĩa tập khách.

## 14. Trình bày ma trận cohort trên Excel và công cụ BI

### 14.1. Excel / Power Query / PivotTable

Có thể triển khai theo các bước:

1. Nạp fact đã kiểm tra với **customer_id, order_id, ngày hoàn tất, trạng thái**.
2. Xác định tháng mua đầu **cohort_month** cho từng customer_id.
3. Gắn cohort_month trở lại các đơn của khách.
4. Tính **month_index** bằng chênh lệch năm/tháng, không dùng số ngày chia 30.
5. Tạo bảng **customer_id–cohort_month–month_index duy nhất** cho active.
6. Tính cohort size từ tập khách ban đầu, tách khỏi số active theo tháng.
7. Dựng PivotTable: dòng = cohort_month, cột = month_index, giá trị = số khách active hoặc retention.
8. Hiển thị ô **chưa trưởng thành bằng trống/N/A**, không tự điền 0.
9. Có bảng kiểm tra tổng khách và số đơn để đối soát.

Nếu PivotTable đếm **order_id** từ fact có nhiều đơn/khách/tháng, ma trận sẽ phản ánh **số đơn**, không phải retention khách. Cần dùng tập khách–tháng đã loại trùng hoặc distinct count được hỗ trợ.

### 14.2. Power BI

Một mô hình Power BI có thể có:

- **FactOrders** theo đơn.
- **DimCustomerCohort** với tháng mua đầu.
- **DimDate** theo ngày hoàn tất, có vai trò thời gian rõ.
- Bảng hỗ trợ **MonthIndex** để hiển thị M0, M1, M2...
- Measure **Cohort Size**, **Active Customers**, **Retention %** đúng ngữ cảnh lọc.

Matrix: hàng **cohort_month**, cột **month_index**, giá trị **Retention %**, kèm tooltip **cohort size** và **active customers**. Measure cần kiểm soát **kỳ chưa đủ dữ liệu** để trả **BLANK** thay vì 0.

Không chỉ viết một công thức chia đơn giản nếu slicer ngày, kênh hoặc trạng thái có thể khiến **cohort size bị lọc theo tháng hoạt động**, làm mẫu số thay đổi sai. Phải xác định ngữ cảnh lọc của mẫu số và thử nghiệm với dữ liệu 12 khách.

### 14.3. Tableau và Looker

Có thể tổ chức:

- Cohort month làm chiều hàng.
- Tháng tuổi làm chiều cột.
- Active customers và cohort size làm measure được định nghĩa trước.
- Retention % = active / cohort size với định dạng %.
- Bộ lọc theo kênh thu hút ban đầu hoặc phân khúc có mục đích.
- Điều kiện maturity và data watermark để ngăn hiển thị 0 khi chưa đủ kỳ.

Mỗi công cụ có kỹ thuật tính distinct, phép tính mức chi tiết và ngữ cảnh lọc khác nhau. Vì vậy, cần **đối soát cùng một bộ dữ liệu mẫu** trước khi chuyển giữa Excel, Power BI, Tableau và Looker; cùng tên KPI chưa bảo đảm cùng công thức.

### 14.4. Thiết kế dashboard dễ đọc

Một dashboard cohort nên có:

- **Phạm vi và định nghĩa:** First-purchase cohort; active = có đơn COMPLETED hợp lệ.
- **Đơn vị thời gian:** Cohort tháng dương lịch theo giờ Việt Nam.
- **Thời điểm dữ liệu:** Đã cập nhật/đã xác minh đến ngày nào.
- **Ma trận retention:** Số khách và phần trăm, khác nhau về nội dung.
- **Cỡ cohort:** Hiển thị ngay trên từng hàng; 50% của 4 khách khác 50% của 4.000 khách.
- **Ô chưa trưởng thành:** Trống hoặc ký hiệu riêng, có chú giải.
- **Phân tích phụ:** Mua lại 30 ngày, số đơn trên khách, giá trị theo tuổi cohort nếu có.
- **Lưu ý giới hạn:** Dữ liệu hoàn trả, độ trễ, khách chưa có ID, chính sách lịch.

Có thể dùng màu để thấy xu hướng, nhưng màu **không thay thế tỷ lệ và mẫu số**. Các ô 0% của kỳ đã quan sát và ô N/A của kỳ tương lai cần phân biệt được kể cả không nhìn màu.

## 15. Sai lệch thường gặp và cách tránh

### 15.1. Dùng số đơn thay số khách

C01 có **hai đơn ở tháng 2**, nhưng chỉ là **một khách M1**. Nếu COUNT(*) trực tiếp trên fact, retention có thể vượt 100% khi khách mua nhiều đơn. Hãy COUNT DISTINCT customer_id hoặc chuẩn hóa về grain khách–tháng.

### 15.2. Gán lại cohort theo tháng hiện tại

C01 thuộc cohort 01/2026 xuyên suốt, dù mua tiếp ở tháng 2 và tháng 4. Không được biến khách thành **cohort 02/2026** chỉ vì họ phát sinh giao dịch tháng 2.

### 15.3. Dùng signup cohort nhưng gọi first-purchase cohort

Nếu người đăng ký chưa mua, M0 retention theo sự kiện mua có thể thấp hơn 100%. Với first-purchase cohort, M0 mua hàng là 100% **theo cách chọn tập cohort**. Gọi sai loại cohort làm người đọc hiểu nhầm hành vi kích hoạt.

### 15.4. Coi cohort chưa trưởng thành là mất khách

Cohort tháng 3 M2 thuộc tháng 5, ngoài phạm vi dữ liệu đến 30/04. Ghi 0% ở M2 sẽ tạo xu hướng giảm giả. Phải trả N/A và chỉ gộp các cohort đủ điều kiện quan sát.

### 15.5. Coi không mua ở M1 là churn vĩnh viễn

C03 và C04 không mua tháng 2 nhưng quay lại các tháng sau. Để đo churn phải có ngưỡng thời gian và tiêu chí hợp lệ riêng.

### 15.6. So sánh tỷ lệ mua lại tích lũy của cohort khác độ tuổi

Cohort tháng 1 có nhiều thời gian được mua lại hơn cohort tháng 3. Hãy so **cùng cửa sổ 30 ngày**, cùng M_k đã trưởng thành hoặc báo rõ mức tuổi quan sát.

### 15.7. Lấy trung bình đơn giản retention nhiều cohort

Nếu hai cohort có kích thước 10 và 1.000 khách, lấy trung bình hai tỷ lệ **không** bằng retention chung theo khách. Phải tính **tổng active / tổng cohort size** của các cohort đủ tuổi, nếu cần KPI gộp.

### 15.8. Bỏ qua dữ liệu hoàn, đơn hủy, trùng sự kiện

Đơn CANCELLED của C04 hoặc hoàn toàn bộ của C08 sẽ làm retention sai nếu quy tắc nói loại trừ. Nếu một order_id xuất hiện nhiều sự kiện trạng thái, không được đếm thành nhiều đơn.

### 15.9. Không có đủ lịch sử để tìm lần mua đầu

Nếu nguồn chỉ chứa giao dịch từ tháng 1/2026 nhưng một khách thực sự đã mua từ 2025, việc coi tháng 1/2026 là cohort đầu có thể sai. Cần **lookback/history coverage** hoặc ghi chú dữ liệu trước thời điểm bắt đầu chưa đầy đủ.

### 15.10. Tự suy hành động nhân quả

Một cohort có retention thấp không chứng minh giá cao, trải nghiệm xấu hay một chiến dịch nhất định là nguyên nhân. Cần đánh giá **kênh khách, sản phẩm, mùa vụ, giá, vòng đời mua, thay đổi chính sách và chất lượng dữ liệu**, sau đó kiểm chứng giả thuyết bằng phân tích phù hợp hoặc thí nghiệm khi có thể.

## 16. Diễn giải kết quả để ra quyết định kinh doanh

### 16.1. Đi từ mô tả đến giả thuyết

Nếu M1 retention giảm trong những cohort mới:

1. Kiểm tra **số khách và kỳ trưởng thành** trước: có phải các ô chưa đủ dữ liệu?
2. Kiểm tra **định nghĩa active/cohort** có thay đổi theo nguồn hoặc quy tắc hoàn tiền?
3. Phân tích theo **kênh thu hút ban đầu**, danh mục sản phẩm, khu vực và loại khách, nếu có dữ liệu được phép sử dụng.
4. Xem lại **chu kỳ mua tự nhiên** của ngành: mua lại sau 30 ngày có thực sự là tiêu chí phù hợp?
5. Quan sát thêm **giá trị đơn**, **số đơn/khách** và chi phí để tránh tối ưu số lượt quay lại nhưng giảm hiệu quả kinh tế.
6. Đề xuất giả thuyết và phương án kiểm chứng; không kết luận nguyên nhân chỉ từ bảng cohort.

### 16.2. Câu hỏi phân tích nên đặt

- Nhóm khách mua đầu từ kênh WEB có **M1 retention** khác nhóm từ MARKETPLACE không khi so cùng kỳ trưởng thành?
- Khách có **đơn đầu thuộc danh mục tiêu dùng thường xuyên** quay lại sớm hơn khách mua sản phẩm bền lâu không?
- Những khách **mua lại ngay trong M0** có hành vi khác những khách chỉ mua lại ở M1/M2?
- Tỷ lệ **reactivated** có tăng sau khi tiếp cận lại khách cũ không, và có nhóm đối chứng hợp lý để đánh giá tác động không?
- Những cohort có **giá trị mua tích lũy** cao có thật sự mang lại lợi ích sau khi tính chi phí hoặc hoàn trả không?

### 16.3. Giới hạn mẫu nhỏ

Trong ví dụ này mỗi cohort có **4 khách**; một khách thay đổi hành vi sẽ làm retention biến động **25 điểm phần trăm**. Không nên suy rộng từ mẫu 12 khách ra toàn bộ khách hàng. Dùng ví dụ để hiểu công thức, rồi đánh giá **quy mô mẫu, độ tin cậy và yếu tố nhiễu** khi áp dụng thực tế.

## 17. Checklist kiểm tra trước khi xuất bản báo cáo cohort

| Kiểm tra | Tiêu chí |
|---|---|
| **Cohort definition** | Ghi rõ signup, first-purchase hay hoạt động đầu |
| **Customer identity** | Dùng khóa khách ổn định; kiểm tra trùng và khách thiếu ID |
| **Qualified event** | Trạng thái đơn, hoàn tiền và dữ liệu thử được xử lý thống nhất |
| **Grain** | Một đơn một dòng; khách–tháng duy nhất khi tính active |
| **Time zone / calendar** | Tháng theo múi giờ và lịch đã công bố |
| **First event** | Có đủ lịch sử để xác định lần đầu; không gán sai khách cũ thành mới |
| **Cohort size** | Mẫu số cố định trong mỗi hàng retention |
| **Maturity** | Kỳ đã quan sát đủ khác kỳ chưa đủ; ô N/A không thành 0 |
| **Retention vs repeat** | Định nghĩa khách active M_k khác khách mua lần hai |
| **Reactivation** | Có quy tắc số kỳ gián đoạn cụ thể |
| **Currency** | Giá trị mua theo đúng đơn vị hoặc quy đổi có chính sách |
| **Reconciliation** | Tổng khách, đơn, giá trị theo cohort khớp số nguồn trong cùng phạm vi |
| **Data freshness** | Có thời điểm dữ liệu hoàn tất và độ trễ nguồn |
| **Filter behavior** | Lọc kênh/sản phẩm không làm mẫu số đổi ngoài định nghĩa |
| **Reporting** | Hiển thị cỡ cohort và chú giải; không suy nhân quả khi chưa có kiểm chứng |

**Các mốc kiểm tra bộ dữ liệu ví dụ:**

~~~text
12 khách, 27 đơn COMPLETED hợp lệ
3 cohort, mỗi cohort 4 khách
Tổng giá trị hợp lệ = 3.100 nghìn VND
M1 retention mỗi cohort = 2/4 = 50%
M2 có đủ quan sát: cohort 01 và 02
Khách từng mua lại = 10/12 ≈ 83,33%
Đơn sau đơn đầu = 27 - 12 = 15 đơn
Bản ghi loại trừ bổ sung = 2 (không tính vào các tổng trên)
~~~

## 18. Bài tập thực hành

Sử dụng **toàn bộ dữ liệu và quy tắc ở mục 5**, mốc chốt **30/04/2026**. Tách đề bài khỏi phần tự đối chiếu và **không tự bổ sung khách hay giao dịch**.

### Bài 1 — Xác định cohort

1. C01, C05, C09 lần lượt thuộc cohort nào?
2. C11 có hai đơn trong tháng 3; cohort size tháng 3 tăng thành 5 không?
3. Đơn CANCELLED của C04 vào tháng 2 có làm C04 active M1 không?

### Bài 2 — Monthly retention

1. Tính M0, M1, M2, M3 của cohort 01/2026.
2. Tính M1 và M2 của cohort 02/2026.
3. M2 của cohort 03/2026 phải hiển thị 0% hay N/A? Giải thích.
4. Tính retention M2 gộp trên các cohort **đã đủ trưởng thành**.

### Bài 3 — Mua lại và reactivation

1. Có bao nhiêu khách từng mua lại ít nhất một lần đến 30/04?
2. Có bao nhiêu đơn **sau đơn đầu tiên**?
3. C11 thuộc repeat purchaser không? Có được tính trong M1 retention không?
4. Liệt kê các khách và tháng xuất hiện **reactivation** theo định nghĩa có ít nhất một tháng trống giữa hai tháng hoạt động.

### Bài 4 — Cửa sổ 30 ngày

1. C02 có mua lại trong 30 ngày đầu không? Vì sao dù có M1 retention?
2. C09 có mua lại trong 30 ngày theo quy ước ngày minh họa không?
3. Tính tỷ lệ mua lại trong 30 ngày cho cohort 01, 02 và 03.
4. Nếu cohort mới chỉ có 10 ngày theo dõi, có nên ghi khách không mua lại là thất bại ở chỉ số 30 ngày không?

### Bài 5 — Đối soát giá trị và số đơn

1. Tính tổng số đơn hợp lệ theo tháng lịch.
2. Tính tổng giá trị cohort 01 theo M0–M3.
3. Vì sao giá trị M0 của cohort tháng 3 là 710 nghìn VND chứ không phải 600?
4. Tổng giá trị tất cả cohort phải bằng bao nhiêu nghìn VND?

### Bài 6 — Thiết kế báo cáo

Một dashboard hiển thị ma trận cohort nhưng:

- Dùng **COUNT(order_id)** làm số khách active.
- Điền **0%** cho mọi ô tương lai.
- Lọc kênh bán **theo đơn gần nhất**, làm khách đổi nhóm kênh qua các tháng.
- Đặt tên **“Tỷ lệ mua lại”** cho tỷ lệ khách hoạt động đúng M1.

Hãy nêu **bốn lỗi** và đề xuất cách sửa, kèm một phép đối soát cho từng lỗi nếu có thể.

### Gợi ý tự đối chiếu

**Bài 1:** C01 thuộc **01/2026**, C05 thuộc **02/2026**, C09 thuộc **03/2026**. C11 có hai đơn cùng tháng nhưng chỉ **một khách**, nên cohort tháng 3 vẫn có **4 khách**. Đơn CANCELLED của C04 không đủ điều kiện nên **không** khiến C04 active M1.

**Bài 2:** Cohort 01: **M0 100%, M1 50%, M2 50%, M3 50%**. Cohort 02: **M1 50%, M2 50%**. Cohort 03 **M2 = N/A** vì tháng 5 chưa được quan sát. Retention M2 gộp từ cohort 01 và 02 là **(2+2)/(4+4) = 50%**.

**Bài 3:** **10 khách** từng mua lại; **15 đơn** sau đơn đầu. C11 có mua lại trong M0 nhưng **không** active M1. Có **4 lần reactivation** theo tháng: **C03 vào tháng 3**, **C01, C04 và C06 vào tháng 4**.

**Bài 4:** C02 mua lại sau **36 ngày** nên không nằm trong 30 ngày, dù có hoạt động M1. C09 quay lại sau **30 ngày**, được tính theo quy ước có tính ngày thứ 30. Tỷ lệ 30 ngày: **01/2026 = 1/4 = 25%**, **02/2026 = 0/4 = 0%**, **03/2026 = 2/4 = 50%**. Cohort chưa đủ 30 ngày **chưa đủ trưởng thành**, không gán thất bại sớm.

**Bài 5:** Số đơn theo tháng lịch **4, 7, 10, 6**; tổng **27**. Cohort 01 theo M0–M3: **530 + 290 + 210 + 250 = 1.280 nghìn VND**. Cohort 03 M0 = **600 nghìn** tiền đơn đầu của bốn khách + **110 nghìn** của đơn thứ hai từ C11. Tổng các cohort = **3.100 nghìn VND**.

**Bài 6:** (1) COUNT đơn thành COUNT DISTINCT khách hoặc bảng khách–tháng; kiểm tra C01 M1 chỉ tính một khách. (2) Ô chưa đủ quan sát phải **N/A**, kiểm tra cohort tháng 3 M2 không hiện 0. (3) Dùng **kênh ở đơn đầu** nếu phân tích theo kênh thu hút, không dùng kênh gần nhất; kiểm tra một khách đổi kênh không đổi cohort gốc. (4) Đặt đúng tên **“M1 retention theo giao dịch mua hợp lệ”**; nếu muốn đo mua lại, định nghĩa rõ **ít nhất hai đơn**, cửa sổ thời gian và mẫu số.

## Ghi nhớ để áp dụng

**Cohort analysis** giúp theo dõi hành vi theo **nhóm có cùng điểm bắt đầu**. **Retention theo kỳ** đo khách hoạt động ở từng M_k; **repeat purchase** đo người đã có đơn thứ hai; **reactivation** đo người quay lại sau gián đoạn. Ba câu hỏi cần ba định nghĩa khác nhau.

Trước khi ra quyết định từ bảng cohort, hãy hỏi: **“Ai được tính là khách? Sự kiện nào tạo cohort? Thế nào là active? Kỳ đã quan sát đủ chưa? Chỉ số đang đếm khách hay đếm đơn? Tổng đã đối soát với dữ liệu nguồn chưa?”**. Khi các điều kiện này được chuẩn hóa, báo cáo trên Excel, Power BI, Tableau hoặc Looker mới có thể hỗ trợ phân tích hành vi quay lại một cách đáng tin cậy.
