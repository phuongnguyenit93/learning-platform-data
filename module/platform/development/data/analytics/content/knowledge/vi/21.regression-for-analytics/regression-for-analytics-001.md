# Lựa chọn biến mục tiêu, biến giải thích và đơn vị quan sát

Một nhóm vận hành hỏi: **“Yếu tố nào liên quan đến khả năng một đơn thuê được thanh toán trong bảy ngày sau khi tạo, và chúng ta có thể dự báo khả năng đó ngay khi đơn xuất hiện không?”** Nhóm phân tích có bảng `bookings`, bảng `payments`, lịch sử khách hàng và bảng dòng thiết bị. Nếu nối tất cả rồi chạy hồi quy ngay, ba sai lầm dễ xảy ra: **một đơn bị nhân thành nhiều dòng**, dữ liệu sau thời điểm tạo đơn vô tình được dùng để dự đoán tương lai, và cột “đã thanh toán” được định nghĩa không thống nhất về thời hạn.

Trước khi chọn LinearRegression, LogisticRegression hoặc một thuật toán phức tạp hơn, người phân tích phải xác định **mỗi dòng đang đại diện cho ai/cái gì, biến nào là kết quả cần giải thích, biến nào có thể dùng để giải thích và từng giá trị đã tồn tại vào lúc nào**. Đây là nền móng của hồi quy có ý nghĩa nghiệp vụ.

Bài thuộc chương **Hồi quy cho phân tích** của học phần **DATA_ANALYTICS**. Học phần hướng đến việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài này tập trung vào **thiết kế dữ liệu và câu hỏi trước khi ước lượng hệ số**: chọn **biến mục tiêu (target/dependent variable)**, **biến giải thích (explanatory variables/features)** và **đơn vị quan sát (unit of observation/grain)**, có ví dụ pandas và một mô hình logistic tối giản để thấy vì sao các lựa chọn này quan trọng.

**Thông điệp chính:** một mô hình có điểm đánh giá cao vẫn có thể trả lời **sai câu hỏi** nếu nhãn được tạo sai, đơn vị quan sát bị nhân bản hoặc biến giải thích chứa thông tin **chỉ biết sau khi kết quả xảy ra**. Cần chốt **câu hỏi – estimand – grain – mốc thời gian – quy tắc nhãn – danh sách biến ứng viên** trước khi so mô hình.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển câu hỏi kinh doanh thành **mục tiêu phân tích** cụ thể: mô tả liên hệ, dự báo hay tìm hiểu nhân quả.
2. Xác định **đơn vị quan sát** và **khóa của một dòng**, phân biệt cấp người dùng, phiên truy cập, đơn thuê, dòng thiết bị, đơn-ngày và khách-tháng.
3. Chọn **biến mục tiêu Y** theo đúng đại lượng, đơn vị, cửa sổ quan sát, loại dữ liệu và điều kiện đủ để gắn nhãn.
4. Chọn **biến giải thích X** dựa trên thời điểm khả dụng, ngữ nghĩa nghiệp vụ và rủi ro rò rỉ thông tin; phân biệt `customer_id` với đặc trưng lịch sử khách được tổng hợp đúng thời điểm.
5. Phân biệt biến **định lượng, phân loại, nhị phân, thời gian, đếm và định danh**, cùng ảnh hưởng tới loại hồi quy và phép mã hóa.
6. Nhận diện **trùng dòng do join một-nhiều**, pseudo-replication, phụ thuộc giữa các đơn của một khách và trọng số ngầm khi đổi grain.
7. Xây một bảng modeling ở cấp đơn thuê bằng pandas; kiểm tra khóa, dữ liệu thiếu, cửa sổ nhãn, danh mục và tính nhất quán.
8. Thực hiện phép chia tập huấn luyện/đánh giá theo thời gian và một mô hình logistic chỉ mang tính **minh họa kỹ thuật**, không phóng đại kết luận từ mẫu nhỏ.
9. Viết một **data/modeling contract** giúp người khác kiểm tra được target, features, thời điểm, quy tắc loại trừ và phạm vi sử dụng.
10. Trình bày giới hạn giữa **liên hệ thống kê, dự báo và tác động nhân quả** để không diễn giải hệ số sai.

## 2. Ba quyết định phải chốt **trước** khi viết công thức hồi quy

Một phương trình như:

\[
Y_i=\beta_0+\beta_1X_{i1}+\cdots+\beta_pX_{ip}+\varepsilon_i
\]

chỉ có ý nghĩa khi `i`, `Y_i` và `X_ij` được định nghĩa.

| Quyết định | Câu hỏi bắt buộc | Ví dụ trong bài |
|---|---|---|
| **Đơn vị quan sát (i)** | Một hàng tương ứng điều gì? Khóa nào xác nhận duy nhất? | **Một đơn thuê**, khóa `booking_id` |
| **Biến mục tiêu (Y)** | Kết quả nào, đo vào thời điểm nào, 0/1 nghĩa là gì? | Có thanh toán hợp lệ **trong bảy ngày kể từ khi tạo đơn** |
| **Biến giải thích (X)** | Những thông tin nào có sẵn **khi vừa tạo đơn**, trước khi biết Y? | Kênh tạo, loại thiết bị, ngày thuê dự kiến, giá niêm yết, lịch sử thanh toán trước đó |

**Không thể tách ba quyết định này.** Nếu chuyển từ một dòng/một đơn sang một dòng/một khách, target “đơn được thanh toán trong 7 ngày” không còn xác định duy nhất khi khách có nhiều đơn. Ngược lại, nếu mô hình đo một khách có quay lại trong 30 ngày không, `booking_id` không còn là khóa tự nhiên cho một dòng.

### 2.1. Hồi quy nhằm trả lời loại câu hỏi nào?

| Mục đích | Câu hỏi | Việc cần lưu ý |
|---|---|---|
| **Mô tả liên hệ** | Đơn giá cao có đi kèm xác suất thanh toán thấp hơn trong dữ liệu đã ghi nhận? | Hệ số mô tả **liên hệ có điều kiện** theo các biến đưa vào |
| **Dự báo** | Tại thời điểm đơn được tạo, xác suất thanh toán trong 7 ngày là bao nhiêu? | Mọi feature phải có sẵn **ngay lúc dự báo**, đánh giá trên dữ liệu tương lai |
| **Suy luận nhân quả** | Nếu chủ động giảm giá niêm yết, xác suất thanh toán sẽ tăng bao nhiêu? | Cần thiết kế thử nghiệm hoặc lập luận nhân quả; hồi quy quan sát không đủ |

Cùng một cột `daily_rate_vnd` có thể hợp lệ cho dự báo nhưng **không được tự diễn giải hệ số là hiệu ứng của việc giảm giá**. Giá liên quan tới loại thiết bị, khu vực, khuyến mãi và nhóm khách; các yếu tố không đo được có thể gây nhiễu.

### 2.2. Luồng tư duy

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh"] --> B{"Mục tiêu là gì?"}
    B -- "Dự báo" --> C["Chốt thời điểm dự báo và cửa sổ Y"]
    B -- "Giải thích liên hệ" --> D["Chốt quần thể và điều kiện phân tích"]
    B -- "Nhân quả" --> E["Thiết kế can thiệp/đồ thị nhân quả"]
    C --> F["Chốt đơn vị quan sát và khóa"]
    D --> F
    E --> F
    F --> G["Định nghĩa Y, điều kiện nhãn đã trưởng thành"]
    G --> H["Audit X theo thời điểm, ngữ nghĩa, missing"]
    H --> I["Join đúng grain và đối soát"]
    I --> J["Chia tập, tiền xử lý, ước lượng"]
    J --> K["Đánh giá, diễn giải có giới hạn, theo dõi"]
~~~

## 3. Đơn vị quan sát (*grain*): một dòng đại diện cho ai/cái gì?

**Grain** là mức chi tiết của từng bản ghi. Không phải chỉ là việc đếm dòng; grain quy định **ý nghĩa của tất cả biến, mẫu số của thống kê và tính độc lập của quan sát**.

### 3.1. Cùng một nghiệp vụ có nhiều grain

| Grain | Một hàng là | Khóa ví dụ | Target phù hợp có thể là |
|---|---|---|---|
| **Lượt truy cập (session)** | Một phiên truy cập | `session_id` | Có tạo đơn trong 24 giờ sau phiên |
| **Đơn thuê (booking)** | Một đơn được tạo | `booking_id` | Có thanh toán trong 7 ngày sau tạo |
| **Dòng thiết bị của đơn** | Một sản phẩm trong đơn | `(booking_id,item_line_id)` | Số lượng thiết bị hoặc trạng thái dòng |
| **Khách hàng** | Một khách tại một snapshot | `(customer_id,as_of_date)` | Có quay lại trong 30 ngày tiếp theo |
| **Khách-tháng** | Một khách trong một tháng | `(customer_id,month)` | Tổng số đơn trong tháng tiếp theo |
| **Thiết bị-ngày** | Một loại thiết bị trong một ngày | `(device_type,date)` | Số yêu cầu thuê/ngày |
| **Đơn-ngày** | Một đơn tại một ngày theo dõi | `(booking_id,day)` | Sự kiện thanh toán ở ngày tiếp theo, mô hình hazard |

Các hàng khác grain **không thể dùng thay nhau chỉ bằng đổi tên cột**. Một đơn có ba dòng thiết bị không phải ba đơn. Một khách tạo hai đơn không phải hai khách. Một dòng `booking_id` trong bảng lịch sử trạng thái có thể xuất hiện nhiều lần hợp lệ nhưng không còn là snapshot một hàng/đơn.

### 3.2. Chọn grain theo hành động muốn dự đoán

Đặt câu hỏi: **“Ai sẽ nhận dự báo, vào thời điểm nào và sẽ có một dự báo cho mỗi đối tượng nào?”**

- Nếu cần gắn điểm rủi ro **cho mỗi đơn mới**, grain hợp lý là **một hàng/đơn tại thời điểm tạo**.
- Nếu cần quyết định gửi ưu đãi **cho mỗi khách vào đầu tháng**, grain là **một hàng/khách tại snapshot tháng**.
- Nếu cần bố trí nhân sự theo giờ, grain có thể là **một hàng/kênh-giờ**, với target số yêu cầu hỗ trợ và biến exposure.
- Nếu phân tích từng ngày đến khi khách thanh toán, grain có thể là **đơn-ngày**, cần mô hình hóa việc theo dõi lặp và kiểm duyệt.

**Không chỉ chọn grain vì bảng nguồn có sẵn.** Hãy bắt đầu từ **đơn vị quyết định**; sau đó chuyển đổi nguồn thành bảng đúng grain.

### 3.3. Grain và “một hàng độc lập” không đồng nghĩa

Bảng **một dòng/đơn** vẫn có thể có nhiều đơn thuộc **cùng một khách**, thiết bị hoặc chi nhánh. Vì vậy:

- `booking_id` duy nhất **không chứng minh** các quan sát độc lập thống kê.
- Nếu cùng khách tạo nhiều đơn, sai số của những dòng này có thể **tương quan**.
- Khi muốn suy luận hệ số, có thể cần SE robust theo **cụm khách/chi nhánh** hoặc mô hình phân cấp.
- Khi đánh giá mô hình, có thể cần chia theo **khách** nếu mục tiêu là dự báo khách **chưa từng xuất hiện**, để tránh việc một khách nằm ở cả train/test.

Hãy phân biệt **khóa duy nhất của dòng** với **đơn vị độc lập cần dùng cho suy luận và đánh giá**.

## 4. Chọn biến mục tiêu Y: đúng vấn đề, đúng thang đo, đúng thời gian

### 4.1. Biến mục tiêu là gì?

**Target/outcome/dependent variable** là kết quả cần dự báo hoặc giải thích. Trong bài này:

\[
Y_i=
\begin{cases}
1, & \text{nếu đơn }i\text{ được thanh toán hợp lệ trong 7 ngày kể từ lúc tạo};\\
0, & \text{nếu sau đủ 7 ngày theo dõi không có thanh toán hợp lệ};\\
\text{chưa biết}, & \text{nếu chưa đủ thời gian theo dõi hoặc dữ liệu thiếu}.
\end{cases}
\]

Y là **nhị phân**, có đơn vị quan sát **mỗi đơn**. Vì vậy **hồi quy logistic** là một ứng viên phù hợp khi mục tiêu là mô hình hóa **xác suất có điều kiện** `P(Y=1|X)`.

**Chú ý:** `Y=0` không đồng nghĩa “đơn bị hủy”; một đơn có thể thanh toán **sau 7 ngày**. “Không thanh toán trong 7 ngày” và “không bao giờ thanh toán” là hai biến mục tiêu khác nhau.

### 4.2. Cấu trúc hợp đồng đo nhãn

| Thuộc tính | Định nghĩa giả định |
|---|---|
| **Đối tượng** | Đơn thuê được tạo trong hệ thống |
| **Khóa** | `booking_id` duy nhất ở snapshot |
| **Thời điểm tham chiếu** | `created_at`, timestamp UTC của lúc đơn vừa được tạo |
| **Sự kiện dương** | Thanh toán hợp lệ, được ghi tại `payment_completed_at` |
| **Cửa sổ** | Từ `created_at` đến hết `created_at + 7 ngày` |
| **Kết quả 1** | Có thanh toán với timestamp thuộc cửa sổ |
| **Kết quả 0** | Đã qua đủ cửa sổ 7 ngày mà không có thanh toán thuộc cửa sổ |
| **Chưa đủ nhãn** | Snapshot chưa đạt `created_at+7 ngày` |
| **Nguồn nhãn** | Lịch sử thanh toán đã đối soát; cột timestamp trong bài chỉ mô phỏng |
| **Bất định nghiệp vụ** | Nếu có hủy, hoàn tiền, trả chậm, giao dịch bị đảo, cần quy tắc riêng |

Hợp đồng này là **giả định học tập**, không phải định nghĩa thanh toán hoặc KPI chính thức của Rental App. Để vận hành thật, phải xác định rõ giao dịch **thành công**, **hoàn lại**, **giữ tiền tạm**, **đã capture** và các trạng thái thanh toán với đội phụ trách.

### 4.3. Thời điểm dự báo và thời điểm đủ nhãn là hai mốc khác nhau

Có hai mốc:

- **Prediction time / feature cutoff `t0`:** thời điểm đơn vừa được tạo; chỉ dùng những gì biết đến `t0`.
- **Label horizon `t0 + 7 ngày`:** mốc sau đó để kiểm tra đã thanh toán hay chưa.

Nếu snapshot dữ liệu là `2026-10-20 00:00 UTC`, những đơn tạo vào **15 hoặc 17/10** chưa đi qua đủ bảy ngày; không được coi **chưa thấy thanh toán** là **0**. Thậm chí nếu đơn tạo ngày 15/10 đã thanh toán ngay ngày 16/10, một quy tắc xây cohort sạch có thể **loại toàn bộ đơn chưa đủ cửa sổ**, tránh thiên lệch do chỉ giữ những thành công sớm.

### 4.4. Các loại target và họ hồi quy thường gặp

| Target | Ví dụ kinh doanh | Mô hình ứng viên | Những điều kiện cần kiểm tra |
|---|---|---|---|
| **Liên tục** | Thời gian hoàn tất đơn (giây) | Linear regression, robust regression, GAM | Độ lệch, thiếu, đuôi, tính tuyến tính theo thiết kế |
| **Nhị phân** | Có thanh toán trong 7 ngày không | Logistic regression | Nhãn 0/1, mất cân bằng lớp, calibration, horizon |
| **Số đếm** | Số yêu cầu hỗ trợ mỗi giờ | Poisson/negative binomial regression | Exposure, overdispersion, phụ thuộc thời gian |
| **Tỷ lệ có mẫu số** | Lượt chuyển đổi / lượt đủ điều kiện | Binomial GLM hoặc mô hình phù hợp | Số thử, độc lập/cluster, định nghĩa mẫu số |
| **Giá trị tiền dương** | Chi phí giao mỗi đơn có phát sinh | Gamma/log-link hoặc mô hình khác | Có giá trị 0 không, đuôi, đơn vị tiền |
| **Thời gian tới sự kiện** | Số ngày từ tạo đến thanh toán | Survival/hazard model | Kiểm duyệt, ngày chốt, biến thay đổi theo thời gian |
| **Nhiều lớp** | Lý do hủy đơn | Multinomial classification | Tập nhãn và thiếu/không xác định |

Tên “regression” không có nghĩa target bắt buộc là số liên tục. **Logistic regression** dùng biến mục tiêu nhị phân để mô hình hóa xác suất; còn nếu cố dùng OLS với nhãn 0/1, dự báo có thể nằm ngoài `[0,1]` và mô hình phương sai có thể không phù hợp.

### 4.5. Target phải có ý nghĩa nghiệp vụ, không chỉ dễ lấy

Một target có thể dễ truy xuất nhưng **không phục vụ quyết định**:

- `final_status = completed` ở snapshot có thể phản ánh những đơn cũ có thời gian theo dõi dài hơn, tạo thiên lệch so với đơn mới.
- `total_paid_vnd` có thể cần phân biệt **đã thu, đã hoàn, tạm giữ hoặc ghi nhận**.
- `actual_rental_days` chỉ có ở đơn trả thành công; dùng trên đơn hoàn tất sẽ đo **nhóm được chọn**.
- `clicked_payment_button` là hành vi khác **thanh toán thành công**.

Luôn hỏi **“nếu mô hình dự báo Y tốt, nhóm vận hành sẽ làm gì?”**. Nếu không có hành động hoặc quyết định rõ, cần quay lại định nghĩa target.

## 5. Bộ dữ liệu minh họa: một dòng/một đơn thuê

Bộ dữ liệu sau là **hoàn toàn giả định**, tự chứa để thực hành, không phải dữ liệu doanh nghiệp. Một dòng là một **booking** có khóa duy nhất. Mọi thời điểm ghi theo **UTC** và đều có giờ `09:00` lúc tạo.

| booking_id | customer_id | created_at UTC | channel | device_type | planned_days | daily_rate_vnd | prior_paid_30d_asof | payment_completed_at UTC |
|---|---|---|---|---|---:|---:|---:|---|
| B001 | C01 | 01/10/2026 09:00 | app | phone | 2 | 120000 | 0 | 02/10/2026 10:00 |
| B002 | C02 | 02/10/2026 09:00 | web | camera | 1 | 220000 | 0 | *thiếu* |
| B003 | C01 | 03/10/2026 09:00 | app | phone | 3 | 130000 | 1 | 09/10/2026 08:00 |
| B004 | C03 | 04/10/2026 09:00 | partner | camera | 4 | 250000 | 0 | **13/10/2026 10:00** |
| B005 | C04 | 05/10/2026 09:00 | web | laptop | 2 | 300000 | 0 | 07/10/2026 11:00 |
| B006 | C05 | 06/10/2026 09:00 | app | phone | 1 | 110000 | 0 | *thiếu* |
| B007 | C02 | 07/10/2026 09:00 | web | laptop | 3 | 280000 | 0 | 08/10/2026 11:00 |
| B008 | C06 | 08/10/2026 09:00 | partner | camera | 2 | 240000 | 0 | 09/10/2026 11:00 |
| B009 | C07 | 09/10/2026 09:00 | app | laptop | 5 | 340000 | 0 | *thiếu* |
| B010 | C03 | 10/10/2026 09:00 | partner | phone | 2 | 135000 | 0 | 11/10/2026 11:00 |
| B011 | C08 | 15/10/2026 09:00 | app | laptop | 1 | 360000 | 0 | 16/10/2026 11:00 |
| B012 | C09 | 17/10/2026 09:00 | web | camera | 3 | 230000 | 0 | *thiếu* |

**Các giả định làm rõ:**

- `created_at` là thời điểm **mốc dự báo**, không phải thời gian thanh toán.
- `daily_rate_vnd` là **giá niêm yết theo VND/ngày biết khi tạo đơn**, chưa phải doanh thu đã thu.
- `planned_days` là **số ngày dự kiến lúc tạo**, khác `actual_rental_days` có thể chỉ biết sau khi trả thiết bị.
- `prior_paid_30d_asof` là số lần thanh toán **trước chính thời điểm tạo đơn** trong 30 ngày trước đó; được chuẩn bị từ lịch sử point-in-time, **không** được tính bằng cách nhìn các đơn tương lai trong bảng.
- `payment_completed_at` chỉ dùng để **tạo Y về sau** và kiểm tra cửa sổ, **không được làm X ở thời điểm tạo đơn**.
- Giá trị `payment_completed_at` trống giả định nghĩa là **không có sự kiện thanh toán đã ghi nhận tới snapshot**, không tự chứng minh giao dịch chưa từng xảy ra nếu hệ thống nguồn lỗi.
- Một khách có thể xuất hiện nhiều đơn: `C01`, `C02` và `C03` đều có hai dòng. **Không được `drop_duplicates("customer_id")`** trên bảng booking.

### 5.1. Các trường hợp thiết kế cần chú ý

**B003:** Khách C01 đã thanh toán B001 vào ngày 02/10, nên tại ngày 03/10 đặc trưng `prior_paid_30d_asof=1` có thể biết hợp lệ từ lịch sử.

**B004:** Tạo ngày 04/10 và thanh toán ngày 13/10, **sau hơn bảy ngày**. Vì vậy Y của B004 là **0** dù `payment_completed_at` không trống. Đây là khác biệt giữa *“đã bao giờ thanh toán”* và *“thanh toán trong 7 ngày”*.

**B010:** Khách C03 cũng sở hữu B004, nhưng khoản thanh toán B004 chỉ phát sinh **13/10**, tức **sau** lúc B010 được tạo ngày 10/10; do đó `prior_paid_30d_asof` của B010 vẫn là **0**, không phải 1. Tính lịch sử bằng toàn bộ file tháng 10 sẽ tạo **rò rỉ tương lai**.

**B011:** Thanh toán ngày 16/10, nhưng từ 15/10 tới snapshot 20/10 **chưa đủ 7 ngày**. Quy tắc cohort trong bài **không đưa B011 vào tập gắn nhãn**, dù hiện đã biết kết quả dương; nếu chỉ giữ những thành công sớm của cohort mới, mô hình có thể bị lệch.

**B012:** Chưa có thanh toán và chưa đủ cửa sổ; nhãn phải là **NA**, **không phải 0**.

## 6. Tạo dữ liệu và xây nhãn thời gian bằng pandas

### 6.1. Tạo DataFrame với kiểu logic rõ ràng

Đoạn code sau chạy độc lập bằng Python đã có pandas/NumPy, không cần đọc CSV hoặc dùng dữ liệu bên ngoài.

~~~python
import numpy as np
import pandas as pd

rows = [
    ("B001", "C01", "2026-10-01T09:00:00Z",
     "app", "phone", 2, 120000, 0, "2026-10-02T10:00:00Z"),
    ("B002", "C02", "2026-10-02T09:00:00Z",
     "web", "camera", 1, 220000, 0, None),
    ("B003", "C01", "2026-10-03T09:00:00Z",
     "app", "phone", 3, 130000, 1, "2026-10-09T08:00:00Z"),
    ("B004", "C03", "2026-10-04T09:00:00Z",
     "partner", "camera", 4, 250000, 0, "2026-10-13T10:00:00Z"),
    ("B005", "C04", "2026-10-05T09:00:00Z",
     "web", "laptop", 2, 300000, 0, "2026-10-07T11:00:00Z"),
    ("B006", "C05", "2026-10-06T09:00:00Z",
     "app", "phone", 1, 110000, 0, None),
    ("B007", "C02", "2026-10-07T09:00:00Z",
     "web", "laptop", 3, 280000, 0, "2026-10-08T11:00:00Z"),
    ("B008", "C06", "2026-10-08T09:00:00Z",
     "partner", "camera", 2, 240000, 0, "2026-10-09T11:00:00Z"),
    ("B009", "C07", "2026-10-09T09:00:00Z",
     "app", "laptop", 5, 340000, 0, None),
    ("B010", "C03", "2026-10-10T09:00:00Z",
     "partner", "phone", 2, 135000, 0, "2026-10-11T11:00:00Z"),
    ("B011", "C08", "2026-10-15T09:00:00Z",
     "app", "laptop", 1, 360000, 0, "2026-10-16T11:00:00Z"),
    ("B012", "C09", "2026-10-17T09:00:00Z",
     "web", "camera", 3, 230000, 0, None),
]

df = pd.DataFrame(
    rows,
    columns=[
        "booking_id", "customer_id", "created_at",
        "channel", "device_type", "planned_days",
        "daily_rate_vnd", "prior_paid_30d_asof",
        "payment_completed_at",
    ],
)

for col in ["booking_id", "customer_id",
            "channel", "device_type"]:
    df[col] = df[col].astype("string")

for col in ["planned_days", "daily_rate_vnd",
            "prior_paid_30d_asof"]:
    df[col] = df[col].astype("Int64")

df["created_at"] = pd.to_datetime(df["created_at"], utc=True)
df["payment_completed_at"] = pd.to_datetime(
    df["payment_completed_at"], utc=True
)

assert df.shape == (12, 9)
assert df["booking_id"].is_unique
assert df["created_at"].notna().all()
assert (df["planned_days"] > 0).all()
assert (df["daily_rate_vnd"] >= 0).all()

print(df.dtypes)
~~~

**Không dùng `booking_id` hoặc `customer_id` như biến số** chỉ vì chúng chứa chữ số. Đó là khóa định danh. Chuyển `B001` thành số 1 không tạo ra một trật tự có ý nghĩa về hành vi thanh toán.

### 6.2. Chốt snapshot và cửa sổ trưởng thành

Snapshot phân tích **cố định**:

\[
t_\mathrm{snapshot}=\text{2026-10-20 00:00 UTC}.
\]

Cửa sổ nhãn:

\[
[t_0,\ t_0 + 7\text{ ngày}].
\]

Chỉ coi nhãn là **đủ trưởng thành (label-ready)** nếu:

\[
t_0 + 7\text{ ngày}\ \le\ t_\mathrm{snapshot}.
\]

~~~python
snapshot = pd.Timestamp("2026-10-20T00:00:00Z")
horizon = pd.Timedelta(days=7)

df["label_ready"] = (
    df["created_at"] + horizon <= snapshot
)

paid_in_window = (
    df["payment_completed_at"].notna()
    & df["payment_completed_at"].ge(df["created_at"])
    & df["payment_completed_at"].le(df["created_at"] + horizon)
    & df["payment_completed_at"].le(snapshot)
)

# Tạo nhãn nullable: đơn chưa đủ theo dõi vẫn là NA.
df["paid_within_7d"] = pd.Series(
    pd.NA, index=df.index, dtype="Int64"
)
ready = df["label_ready"]

df.loc[ready, "paid_within_7d"] = (
    paid_in_window.loc[ready].astype("Int64")
)

assert df["label_ready"].sum() == 10
assert df["paid_within_7d"].count() == 10
assert df["paid_within_7d"].sum() == 6
assert df.loc[
    df["booking_id"].eq("B004"), "paid_within_7d"
].iloc[0] == 0
assert pd.isna(df.loc[
    df["booking_id"].eq("B011"), "paid_within_7d"
].iloc[0])
assert pd.isna(df.loc[
    df["booking_id"].eq("B012"), "paid_within_7d"
].iloc[0])
~~~

**Quan trọng về nguồn:** trong ví dụ, `payment_completed_at` là timestamp duy nhất tượng trưng cho một giao dịch thanh toán hợp lệ. Hệ thống thật có thể có nhiều sự kiện, thanh toán từng phần, hoàn/đảo giao dịch và cập nhật muộn. Phải định nghĩa và đối soát **sự kiện dương** trước khi áp logic này. Điều kiện thời gian trong code không thể tự chứng minh nguồn đã đầy đủ.

### 6.3. Bảng nhãn kiểm tra

| booking_id | Cửa sổ 7 ngày đã đủ đến snapshot? | Có thanh toán trong cửa sổ? | Y |
|---|---|---|---:|
| B001 | Có | Có | **1** |
| B002 | Có | Không | **0** |
| B003 | Có | Có | **1** |
| B004 | Có | **Không; thanh toán muộn hơn 7 ngày** | **0** |
| B005 | Có | Có | **1** |
| B006 | Có | Không | **0** |
| B007 | Có | Có | **1** |
| B008 | Có | Có | **1** |
| B009 | Có | Không | **0** |
| B010 | Có | Có | **1** |
| B011 | **Chưa** | Có thanh toán sớm, nhưng cohort chưa đủ kỳ | **NA** |
| B012 | **Chưa** | Chưa quan sát được | **NA** |

Trong 10 đơn đã đủ thời gian theo dõi, có **6 đơn có Y=1** và **4 đơn có Y=0**. Tỷ lệ mô tả trên cohort đủ nhãn là `6/10=60%`. **Không báo 6/12=50%** bằng cách coi hai nhãn NA như thất bại.

Đó mới là **thống kê về mẫu giả định**, chưa phải ước lượng đáng tin của tỷ lệ toàn nền tảng.

## 7. Chọn X: biến giải thích phải biết **đúng lúc dự báo**

Trong mục tiêu **dự báo tại thời điểm tạo đơn**, mỗi feature cần thỏa:

1. **Có nghĩa kinh doanh**, liên quan hợp lý tới hành vi hoặc bối cảnh đang nghiên cứu.
2. **Có mặt vào `created_at`**, không được xây từ sự kiện tương lai.
3. **Đúng grain**, hoặc được tổng hợp từ grain khác mà không làm nhân dòng.
4. **Được đo nhất quán** về đơn vị, danh mục, quy tắc missing.
5. **Không lộ nhãn**, kể cả qua cách tính/cấu trúc join.
6. **Có thể tính lại trong hệ thống dự báo thật** theo cùng công thức/nguồn/độ trễ.

### 7.1. Bảng audit feature trong ví dụ

| Biến | Kiểu logic | Có sẵn khi tạo đơn? | Dùng cho X? | Lý do |
|---|---|---|---|---|
| `channel` | Danh mục | Giả định có | **Có** | Kênh tạo được xác định tại `t0` |
| `device_type` | Danh mục | Có | **Có** | Loại thiết bị đã chọn |
| `planned_days` | Số nguyên | Có | **Có** | Thời lượng dự kiến lúc tạo |
| `daily_rate_vnd` | Giá VND/ngày | Có | **Có** | Giá niêm yết hiện tại, không phải doanh thu |
| `prior_paid_30d_asof` | Số đếm lịch sử | Có **nếu tính point-in-time đúng** | **Có, có điều kiện** | Chỉ sự kiện thật sự trước `t0` |
| `created_at` | Thời gian | Có | **Có thể** dùng đặc trưng thời gian trước dự báo | Cần xét mùa vụ và cách triển khai |
| `customer_id` | ID | Có | **Không dùng trực tiếp như số** | Dùng cho join, group, kiểm rò rỉ; có thể phát sinh đặc trưng lịch sử |
| `booking_id` | ID | Có | **Không** | Khóa, có thể mã hóa thứ tự tạo dẫn đến học quy luật giả |
| `payment_completed_at` | Kết quả tương lai | **Chưa** | **Không** | Dùng tạo nhãn; đưa vào X là target leakage |
| `final_status_at_snapshot` | Trạng thái nhìn từ tương lai | Chưa | **Không** | Chứa dấu hiệu của kết quả |
| `refund_amount_after_7d` | Kết quả hậu kỳ | Chưa | **Không** | Chỉ phát sinh sau giao dịch |
| `actual_rental_days` | Kết quả sau sử dụng | Chưa | **Không** | Không biết lúc mới tạo đơn |

Phần tử **khả dụng** và **ổn định tại `t0`** quan trọng hơn mức độ tương quan đo được giữa cột và Y. Một cột trạng thái thanh toán cuối kỳ gần như dự đoán nhãn hoàn hảo là **dấu hiệu cảnh báo rò rỉ**, không phải lý do đưa nó vào mô hình.

### 7.2. Phân biệt đặc trưng lịch sử hợp lệ với rò rỉ tương lai

Ví dụ `prior_paid_30d_asof`:

\[
\mathrm{priorPaid}_{i}
=\#\{\text{thanh toán của khách }i
\text{ có thời điểm }<t_{0,i},
\ \ge t_{0,i}-30\text{ ngày}\}.
\]

Cần:

- Định danh khách đúng và không đưa **chính đơn hiện tại** vào lịch sử.
- Dùng thời điểm **sự kiện có thể biết được**, không chỉ ngày được ghi vào bảng hôm nay.
- Nếu dữ liệu có **ingestion delay**, có thể cần cut theo `known_at` thay vì `event_at` để tái hiện thông tin thực sự có vào thời điểm dự báo.
- Không dùng thanh toán xảy ra **sau `created_at`** dù vẫn trong cùng tháng hoặc trước ngày chạy notebook.

**B010 là ca kiểm thử:** thanh toán B004 vào ngày 13/10 phải **không** được tính vào lịch sử của B010 tạo ngày 10/10.

### 7.3. Các biến “nghe có vẻ liên quan” nhưng nên cảnh giác

- `last_agent_reply_time`: nếu chỉ phát sinh sau khi đơn được tạo, không thể dùng cho dự báo ngay lúc tạo.
- `final_total_paid`: lấy từ thanh toán, có thể là biến hậu kết quả.
- `coupon_used`: nếu coupon áp dụng **trước khi tạo đơn**, có thể hợp lệ; nếu coupon được cấp **để cứu đơn có nguy cơ không thanh toán**, nó có thể là biến sau quyết định và gây sai lệch khi suy nhân quả.
- `predicted_risk_score_previous_model`: nếu dùng, cần biết phiên bản, thời điểm sinh, đầu vào và tác động can thiệp do điểm rủi ro gây ra.
- `booking_sequence_number`: có thể mang thông tin thời gian/cơ chế hệ thống nhưng không được xem là mối quan hệ tuyến tính tự nhiên.

Trong nghiên cứu **liên hệ tại một thời điểm** (không dự báo), một số biến sau sự kiện có thể được phân tích như outcome hoặc mediator; nhưng phải **nêu rõ câu hỏi đã đổi**, không gọi đó là feature dự báo tại `t0`.

## 8. Loại biến và mã hóa: dtype không tự quyết định ý nghĩa

### 8.1. Bảng phân loại biến

| Biến | Thang đo | Tiền xử lý hợp lý | Sai lầm thường gặp |
|---|---|---|---|
| `planned_days` | Định lượng rời rạc | Kiểm miền, đôi khi scale | Ép về category mà không có lý do |
| `daily_rate_vnd` | Định lượng theo đơn vị tiền | Đảm bảo cùng đơn vị, xem phân phối, scale | Nhầm VND với nghìn VND |
| `prior_paid_30d_asof` | Số đếm không âm | Tính point-in-time, kiểm ngoại lệ | Tính từ toàn bộ tương lai |
| `channel` | Phân loại danh nghĩa | One-hot encoding/reference category | Gán app=1, web=2, partner=3 rồi giả có thứ tự |
| `device_type` | Phân loại danh nghĩa | One-hot; xử lý nhãn mới | Dùng mã số category như khoảng cách tuyến tính |
| `created_at` | Timestamp | Tạo weekday, tháng, giờ với timezone đúng nếu hợp lý | Cho timestamp tương lai hoặc ID thời gian nguyên vào mô hình |
| `customer_id` | Định danh | Join/kiểm nhóm; thường không dùng trực tiếp | Tính trung bình hoặc coi mã khách là số liên tục |
| `paid_within_7d` | Nhị phân Y | Chỉ giá trị 0/1 khi trưởng thành | `fillna(0)` cho đơn chưa đủ 7 ngày |

### 8.2. Category không đồng nghĩa ordinal

Một cột `device_type` có ba nhãn `phone`, `camera`, `laptop`. Việc gán **0/1/2** rồi dùng như một cột số giả định đổi từ `phone` sang `camera` tương đương về tác động với đổi `camera` sang `laptop`, điều thường **không có cơ sở**.

Với hồi quy tuyến tính/logistic truyền thống, **one-hot** hoặc mã hóa phù hợp tạo hệ số so với **nhóm tham chiếu** rõ ràng hơn. Khi có danh mục mới ở tập đánh giá, quy tắc `handle_unknown` phải được xác định trước.

### 8.3. Biến tương tác và biến đổi phải có ý nghĩa

Cấu trúc ví dụ:

\[
\mathrm{logit}\,P(Y=1\mid X)
=
\beta_0
+\beta_1\cdot\mathrm{plannedDays}
+\beta_2\cdot\mathrm{dailyRate}
+\gamma_{\mathrm{channel}}
+\eta_{\mathrm{deviceType}}
+\beta_3\cdot\mathrm{priorPaid}.
\]

Đây là **một mô hình ứng viên**, không phải tuyên bố mối quan hệ tuyến tính trên log-odds chắc đúng.

Có thể xem thêm:

- `listed_total_vnd = daily_rate_vnd × planned_days` nếu **thực sự là tổng giá được biết khi tạo**, không lẫn phí phát sinh.
- Tương tác `planned_days × device_type` nếu mỗi loại có chính sách thuê khác.
- Biến thời gian/mùa vụ nếu mô hình được triển khai qua nhiều kỳ.

Tuy nhiên, đưa cùng lúc `daily_rate`, `planned_days` và `listed_total` vào một mô hình nhỏ có thể tăng tương quan giữa features hoặc làm khó diễn giải. Thêm tương tác phải có **dữ liệu đủ** và tiêu chí đánh giá ngoài mẫu, không chỉ tìm p-value đẹp.

## 9. Join nhiều bảng: giữ đúng một dòng/một đơn

### 9.1. Vì sao join một-nhiều làm sai grain?

Giả sử bảng dòng thiết bị có:

| booking_id | item_line_id |
|---|---|
| B001 | I01 |
| B001 | I02 |
| B002 | I03 |

Trong khi bảng `bookings` có **một dòng B001**. Nếu `LEFT JOIN` bảng item trực tiếp, B001 trở thành **hai dòng**. Khi đó Y của B001 cũng được lặp, khiến đơn nhiều thiết bị có **trọng số lớn hơn** trong hồi quy dù điều đó không được quyết định từ câu hỏi kinh doanh.

~~~python
item_lines = pd.DataFrame({
    "booking_id": ["B001", "B001", "B002"],
    "item_line_id": ["I01", "I02", "I03"],
})

matured = df.loc[df["label_ready"]].copy()

expanded = matured[[
    "booking_id", "paid_within_7d"
]].merge(
    item_lines,
    on="booking_id",
    how="left",
    validate="one_to_many",
)

print("Dòng đơn đúng grain:", len(matured))   # 10
print("Dòng sau join item:", len(expanded))   # 11
print("B001 xuất hiện:", expanded[
    "booking_id"
].eq("B001").sum())                       # 2

assert len(matured) == 10
assert len(expanded) == 11
~~~

Nếu muốn biến `item_count` ở cấp đơn, **tổng hợp bảng item trước** rồi mới join:

~~~python
items_per_booking = (
    item_lines.groupby("booking_id", as_index=False)
    .agg(item_count=("item_line_id", "count"))
)

joined = matured.merge(
    items_per_booking,
    on="booking_id",
    how="left",
    validate="one_to_one",
)

assert joined["booking_id"].is_unique
assert len(joined) == len(matured)

print(joined[["booking_id", "item_count"]])
~~~

Trong ví dụ, đơn không có dòng item trong bảng nhỏ này sẽ có `item_count=NA`; **không tự điền 0** nếu bảng item chỉ là một phần trích xuất. Chỉ khi nguồn item **đầy đủ** và quy tắc nghiệp vụ cho phép, NA sau join mới có thể tương đương “không có item”.

### 9.2. Kiểm tra bản ghi trùng trước và sau join

~~~python
assert df["booking_id"].notna().all()
assert df["booking_id"].is_unique

# Mỗi hàng sau chuẩn hóa vẫn phải có một mã đơn.
assert joined["booking_id"].notna().all()
assert joined["booking_id"].is_unique

# Kết quả không được nhân bản hoặc mất dòng ngoài kế hoạch.
assert set(joined["booking_id"]) == set(matured["booking_id"])
~~~

`validate="one_to_one"` trong pandas giúp bắt lỗi quan hệ join không đúng kỳ vọng. Trong SQL, có thể kiểm `COUNT(*)`, `COUNT(DISTINCT booking_id)`, độ phủ khóa và số lần xuất hiện trước/sau join. **Không chỉ nhìn vài dòng `head()`**: một lỗi nhân dòng hiếm vẫn có thể làm sai chỉ số.

### 9.3. Join theo thời gian: tránh “điền lịch sử bằng tương lai”

Với bảng lịch sử người dùng, không chỉ join theo `customer_id`. Cần lọc:

\[
\text{event\_time}<\text{booking.created\_at}
\]

và nếu dữ liệu nguồn đến trễ, có thể phải kiểm thêm `known_at≤created_at`. Đối với đặc trưng 30 ngày, cũng cần `event_time≥created_at−30 ngày`.

Khi dùng SQL window, `rolling`, `merge_asof` hoặc feature store, phải viết **unit test** cho đơn ở ranh giới thời gian và **đơn hiện tại**, tránh đếm một sự kiện xảy ra sau thời điểm dự báo. Không chỉ so ngày (date) nếu cùng ngày có nhiều sự kiện khác nhau về giờ.

## 10. Xây bảng modeling: dùng đúng target và features

### 10.1. Định nghĩa danh sách biến

~~~python
target_col = "paid_within_7d"

categorical_features = ["channel", "device_type"]
numeric_features = [
    "planned_days",
    "daily_rate_vnd",
    "prior_paid_30d_asof",
]
feature_cols = categorical_features + numeric_features

# payment_completed_at không được ở trong feature_cols.
for forbidden in [
    "payment_completed_at",
    "paid_within_7d",
    "booking_id",
    "customer_id",
]:
    assert forbidden not in feature_cols
~~~

`booking_id` và `customer_id` vẫn phải được **giữ trong bảng metadata** để truy vết, chia nhóm, ghép với nhãn và đối soát, nhưng **không có mặt trong X trực tiếp** của ví dụ.

### 10.2. Tạo cohort đủ nhãn và audit missing

~~~python
model_df = (
    df.loc[df["label_ready"]]
      .sort_values(["created_at", "booking_id"])
      .copy()
)

assert len(model_df) == 10
assert model_df["booking_id"].is_unique
assert model_df[target_col].notna().all()
assert set(
    model_df[target_col].astype(int).unique()
) == {0, 1}
assert model_df[target_col].sum() == 6
assert model_df[feature_cols].notna().all().all()

# Kiểm miền logic trên tập thực sự dùng.
assert (model_df["planned_days"] > 0).all()
assert (model_df["daily_rate_vnd"] >= 0).all()
assert (model_df["prior_paid_30d_asof"] >= 0).all()

print(model_df[[
    "booking_id", "customer_id", "created_at",
    *feature_cols, target_col,
]].to_string(index=False))
~~~

Trên dữ liệu thật, `assert model_df[feature_cols].notna().all().all()` thường **không đạt**. Đây là tín hiệu cần thiết kế chính sách thiếu dữ liệu theo từng feature, không phải lệnh xóa tất cả dòng thiếu:

- **Thiếu vì không áp dụng** khác **thiếu do tracking**.
- Imputation phải được fit **trên train** rồi áp cho validation/test, tránh nhìn phân phối tương lai.
- Có thể dùng cờ missing nếu ý nghĩa dự báo và triển khai thực tế phù hợp.
- Khi một cột thiếu nhiều ở một kênh, việc loại dòng có thể đổi **quần thể đích**.
- Không impute nhãn Y chưa trưởng thành thành 0.

### 10.3. Tóm tắt Y theo phân khúc trước khi fit

~~~python
summary = (
    model_df.groupby("channel", dropna=False)
    .agg(
        bookings=("booking_id", "size"),
        paid_in_7d=(target_col, "sum"),
    )
)
summary["observed_rate"] = (
    summary["paid_in_7d"] / summary["bookings"]
)

print(summary)
~~~

| channel | Đơn đủ nhãn | Y=1 | Tỷ lệ quan sát |
|---|---:|---:|---:|
| **app** | 4 | 2 | **50%** |
| **web** | 3 | 2 | **66,67%** |
| **partner** | 3 | 2 | **66,67%** |
| **Tổng** | **10** | **6** | **60%** |

**Không kết luận web hoặc partner tốt hơn app** vì nhóm chỉ có 3–4 đơn và thiếu ngẫu nhiên hóa hoặc kiểm soát đặc điểm nhóm. Tỷ lệ này là **mô tả về cohort giả định**, không phải kết quả phân tích nhân quả.

## 11. Chia tập theo thời gian và đơn vị: tránh rò rỉ đánh giá

### 11.1. Hai kiểu chia trả lời hai câu hỏi khác nhau

| Thiết kế validation | Câu hỏi khả dụng | Rủi ro cần kiểm |
|---|---|---|
| **Chia theo thời gian** | Mô hình học dữ liệu cũ có dự báo được đơn tạo **sau** không? | Có lịch sử label/training đủ trưởng thành vào thời điểm train không? |
| **Chia theo nhóm khách** | Mô hình có hoạt động với **khách chưa từng gặp** không? | Nhiều đơn của cùng khách không nằm cả train và test |
| **Chia cả thời gian và khách** | Dự báo khách mới trong kỳ tương lai ra sao? | Cần dữ liệu lớn hơn, cohort và quy tắc định danh đủ tốt |
| **Chia ngẫu nhiên theo dòng** | Một thử nghiệm kỹ thuật nhất định | Dễ rò rỉ qua cùng khách/thời gian, không phản ánh triển khai tương lai |

Không có một kiểu split đúng cho mọi câu hỏi. Nếu hệ thống thực tế dự báo **đơn tương lai của cả khách cũ lẫn khách mới**, chia theo thời gian có thể phù hợp, nhưng cần audit việc một khách xuất hiện hai tập và các biến lịch sử được phép biết. Nếu khẳng định khả năng **generalize cho khách hoàn toàn mới**, phải có đánh giá không chia khách qua hai tập.

### 11.2. Ví dụ chia 8 đơn train và 2 đơn validation

Trong 10 đơn đủ nhãn, ta đặt mốc:

\[
\text{train: created\_at}<\text{2026-10-09 00:00 UTC}.
\]

~~~python
split_at = pd.Timestamp("2026-10-09T00:00:00Z")

train_df = model_df.loc[
    model_df["created_at"] < split_at
].copy()

valid_df = model_df.loc[
    model_df["created_at"] >= split_at
].copy()

assert train_df["booking_id"].tolist() == [
    "B001", "B002", "B003", "B004",
    "B005", "B006", "B007", "B008",
]
assert valid_df["booking_id"].tolist() == [
    "B009", "B010",
]

assert len(train_df) == 8
assert len(valid_df) == 2
assert train_df[target_col].sum() == 5
assert valid_df[target_col].sum() == 1
~~~

**Quan trọng về thời điểm dùng nhãn:** minh họa được phân tích tại snapshot 20/10, khi cả 10 nhãn đã đủ kỳ. Nếu mô phỏng việc **huấn luyện tại đúng ngày 09/10**, các nhãn của đơn tạo từ 02–08/10 chưa chắc đã trưởng thành; không được lấy chúng từ dữ liệu 20/10 rồi tuyên bố mô hình đã có thể train ngày 09/10. Trong backtest thực tế, phải tách **mốc huấn luyện** và đảm bảo từng nhãn dùng để train đã biết **trước mốc huấn luyện**. Ví dụ hiện tại chỉ là **holdout theo ngày tạo, được đánh giá sau khi nhãn đủ**.

### 11.3. Trùng khách giữa train và validation

`C03` có **B004 ở train** và **B010 ở validation**. Với mục tiêu dự báo những đơn tương lai (có thể của khách cũ), điều này không nhất thiết sai nếu feature lịch sử và vận hành thực tế cho phép. Tuy nhiên:

- Không được chuyển bất kỳ **nhãn hoặc feature hậu kỳ** của B010 vào train B004.
- Không được suy kết quả này là hiệu năng trên **khách hoàn toàn mới**.
- Không báo sai số/CI của hệ số như thể các đơn độc lập nếu cụm khách ảnh hưởng.
- Nếu model có khả năng “ghi nhớ” khách qua ID hoặc target encoding, rủi ro leakage càng cao; cần thiết kế split phù hợp.

Trong nghiên cứu thật, cần nhiều kỳ và nhiều khách để làm **rolling-origin/temporal validation** đáng tin.

## 12. Mô hình logistic tối giản: mục đích là kiểm tra cấu trúc dữ liệu

### 12.1. Vì sao logistic là ứng viên?

Với `Y∈{0,1}`, logistic regression đặt:

\[
p_i=P(Y_i=1\mid X_i),
\]

\[
\log\left(\frac{p_i}{1-p_i}\right)
=\beta_0+\beta_1X_{i1}+\cdots+\beta_pX_{ip},
\]

và suy ra:

\[
p_i=\frac{1}{1+\exp(-(\beta_0+\beta^\top X_i))}.
\]

Mô hình dự báo xác suất trong **[0,1]**, nhưng một dự báo nằm trong [0,1] **không bảo đảm được hiệu chỉnh tốt (calibrated)**. Kiểm tra calibration và đánh giá trên dữ liệu đủ lớn là bước khác.

**Hệ số `β` là thay đổi log-odds có điều kiện khi biến thay đổi một đơn vị và các biến khác giữ nguyên trong mô hình**, không phải thay đổi xác suất cố định, càng không tự là tác động nhân quả. Với một thuộc tính giá, phải ghi rõ đơn vị: tăng 1 VND và tăng 100.000 VND có cách diễn giải hệ số khác nhau.

### 12.2. Pipeline pandas + scikit-learn có thể chạy độc lập

Bộ dữ liệu chỉ có **8 đơn train và 2 đơn validation**. Code dưới đây **chỉ minh họa kỹ thuật tiền xử lý đúng vị trí**, không đưa ra hệ số hay chất lượng mô hình có giá trị suy rộng.

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.metrics import brier_score_loss

# Đảm bảo kiểu số tương thích với sklearn.
X_train = train_df[feature_cols].copy()
X_valid = valid_df[feature_cols].copy()

for col in numeric_features:
    X_train[col] = X_train[col].astype("float64")
    X_valid[col] = X_valid[col].astype("float64")

# Các cột phân loại trong ví dụ không thiếu.
for col in categorical_features:
    X_train[col] = X_train[col].astype(str)
    X_valid[col] = X_valid[col].astype(str)

y_train = train_df[target_col].astype(int)
y_valid = valid_df[target_col].astype(int)

preprocess = ColumnTransformer(
    transformers=[
        ("numeric", StandardScaler(), numeric_features),
        ("category", OneHotEncoder(
            handle_unknown="ignore"
        ), categorical_features),
    ]
)

pipeline = Pipeline([
    ("preprocess", preprocess),
    ("model", LogisticRegression(
        max_iter=1000,
        random_state=42,
    )),
])

# Chỉ fit trên train: scaler, encoder và model không nhìn vào valid.
pipeline.fit(X_train, y_train)

p_valid = pipeline.predict_proba(X_valid)[:, 1]

print("Nhãn valid:", y_valid.to_list())   # [0, 1]
print("Xác suất minh họa:", p_valid)
print("Brier mẫu valid:", brier_score_loss(y_valid, p_valid))
~~~

Nếu dữ liệu thật thiếu X, hãy thêm **SimpleImputer vào pipeline** theo từng nhóm biến, rồi fit **chỉ trên train**. Đừng chạy `fillna(df.mean())` trên toàn tập trước khi split. Nếu category chứa nhãn chưa gặp, `handle_unknown="ignore"` cho phép biến đổi đầu vào, nhưng **không tạo ra năng lực hiểu nhóm mới**; cần theo dõi drift và độ bao phủ của tập mã.

### 12.3. So với baseline, không chỉ nhìn một điểm số

Baseline đơn giản là dùng **tỷ lệ nhãn dương trong train** cho mọi đơn validation:

\[
\hat p_{\mathrm{baseline}}=\frac{5}{8}=0.625.
\]

Với hai nhãn validation `[0,1]`, **Brier score** của baseline:

\[
\frac{(0-0.625)^2+(1-0.625)^2}{2}
=\boxed{0.265625}.
\]

~~~python
baseline_p = float(y_train.mean())
baseline_predictions = np.repeat(
    baseline_p, len(y_valid)
)
baseline_brier = brier_score_loss(
    y_valid, baseline_predictions
)

print("Baseline p:", baseline_p)       # 0.625
print("Baseline Brier:", baseline_brier)  # 0.265625

assert np.isclose(baseline_p, 5/8)
assert np.isclose(baseline_brier, .265625)
~~~

**Không kết luận mô hình tốt/xấu từ hai dòng valid.** Brier có thể thay đổi rất mạnh chỉ với một kết quả. Trong vận hành thật nên đánh giá **log loss, Brier, calibration, precision/recall và chi phí quyết định** tùy mục tiêu, với dữ liệu ngoài mẫu đủ lớn, các phân khúc và khoảng thời gian khác nhau.

### 12.4. Kiểm tra mục tiêu dự báo và triển khai có khớp không

Một pipeline có thể chạy không lỗi nhưng thất bại khi triển khai vì:

- Feature `prior_paid_30d_asof` chỉ được cập nhật **cuối ngày**, không có sẵn khi booking vừa tạo.
- Giá niêm yết ở train là **giá khi tạo**, nhưng production đọc **giá hiện tại** sau khuyến mãi.
- Trên web, `channel` được ghi sau thanh toán, không có ở `t0`.
- Một category `device_type` mới chưa từng xuất hiện trong train.
- Nhãn production dùng **thanh toán trong 24 giờ**, trong khi training Y là **7 ngày**.

Vì vậy cần kiểm thử **feature parity** giữa offline và online, không chỉ kiểm tra code fit thành công.

## 13. Thiết kế X cho **giải thích liên hệ** khác X cho **suy luận nhân quả**

### 13.1. Hệ số “giá” có thể bị nhiễu

Giả sử quan sát được: đơn có `daily_rate_vnd` cao hơn ít được thanh toán trong 7 ngày. Những khả năng khác nhau:

- Giá cao làm người dùng chần chừ (**tác động có thể có**, chưa chứng minh).
- Thiết bị đắt tiền có chính sách đặt cọc và quy trình duyệt lâu hơn.
- Kênh partner thường xử lý thanh toán ngoài giờ.
- Người thuê dài hạn có kỳ thanh toán khác.
- Khách mới và khách quay lại khác nhu cầu và khả năng thanh toán.

Một hệ số hồi quy có điều kiện có thể thay đổi khi thêm `device_type`, `channel` hoặc `planned_days`. Điều đó không tự chứng minh hệ số mới đã không bị nhiễu: có thể còn biến không quan sát được.

### 13.2. Vai trò nhân quả của biến

Khi câu hỏi là **“giảm giá có làm tăng thanh toán không?”**, cần phân loại các biến:

| Vai trò | Ví dụ tình huống | Rủi ro nếu xử lý sai |
|---|---|---|
| **Exposure/treatment** | Giá được gán hoặc mức giảm giá | Không định nghĩa can thiệp khả thi |
| **Confounder** | Nhu cầu, loại thiết bị, lịch sử khách ảnh hưởng cả giá và thanh toán | Bỏ sót làm lệch ước lượng |
| **Mediator** | Thông báo nhắc thanh toán được kích hoạt sau khi đặt | Điều chỉnh có thể chặn một phần tác động |
| **Collider** | Chỉ lấy đơn đã hoàn tất nếu cả giá và mức sẵn sàng thanh toán ảnh hưởng hoàn tất | Điều kiện chọn mẫu có thể tạo liên hệ giả |
| **Outcome** | Có thanh toán trong 7 ngày | Đưa outcome/hậu quả vào X là leakage |

Những vai trò này **phụ thuộc câu hỏi và cơ chế nghiệp vụ**, không có biến nào luôn là confounder hoặc mediator trong mọi mô hình. Nếu muốn ước lượng nhân quả, nên lập **đồ thị nhân quả (DAG)**, kiểm điều kiện thời gian, thiết kế ngẫu nhiên hóa hoặc phương pháp có giả định minh bạch.

### 13.3. Không dùng dự báo tốt để khẳng định “tác động của feature”

Một mô hình dự báo có thể dùng proxy như **kênh** hoặc **thời điểm tạo đơn** mà không cần biết cơ chế nhân quả. Cải thiện thuật toán từ AUC 0.70 lên 0.75, nếu đo trên dữ liệu thật phù hợp, **không chứng minh thay đổi kênh làm thay đổi xác suất thanh toán**.

Dùng từ **“liên quan tới”**, **“được mô hình dùng để dự báo”** khi chưa có thiết kế nhân quả. Chỉ dùng **“gây ra”, “làm tăng”, “giảm do”** khi phương pháp suy luận và giả định cho phép.

## 14. Chọn biến theo thời gian: bẫy target leakage và label leakage

### 14.1. Các loại rò rỉ thường gặp

| Loại | Ví dụ | Vì sao sai? |
|---|---|---|
| **Future feature** | `payment_completed_at` trong X | Chỉ biết sau thời điểm cần dự báo |
| **Target proxy** | `final_payment_status`, `refund_after_7d` | Có thể mã hóa trực tiếp hậu quả của Y |
| **Temporal leakage** | Tính `prior_paid_30d` từ bảng thanh toán sau `created_at` | Lịch sử chứa tương lai |
| **Preprocessing leakage** | Fit scaler/encoder/imputer trên cả train + test | Tiền xử lý nhìn thấy tập đánh giá |
| **Group leakage** | Một khách có 20 đơn phân ngẫu nhiên qua cả hai tập và đưa ID vào X | Mô hình có thể nhớ khách, điểm số bị thổi phồng |
| **Aggregation leakage** | Tính tỷ lệ thanh toán của kênh từ **toàn kỳ** rồi gắn cho từng đơn | Feature chứa nhãn của chính tập test |
| **Duplicate leakage** | Một booking bị nhân dòng do join rồi chia train/test theo dòng | Cùng đơn/nhãn xuất hiện ở cả hai tập |

Rò rỉ không phải lúc nào cũng là “cột payment_at”. Nó có thể nằm trong **cách tổng hợp, thời điểm chốt snapshot, phép nối bảng hoặc thiết kế chia tập**.

### 14.2. Cách audit “as-of” cho mỗi biến

Với từng feature, ghi:

1. **Nguồn gốc:** bảng/sự kiện/phiên bản nào.
2. **Event time:** thời điểm sự kiện thật xảy ra.
3. **Known/ingestion time:** thời điểm thông tin **có thể đọc được** trên hệ thống.
4. **Effective time:** thời điểm quy tắc/giá có hiệu lực.
5. **Feature cutoff:** mốc tính feature so với `t0`.
6. **Độ trễ online:** lúc triển khai có lấy được trước khi quyết định không?
7. **Phương pháp tổng hợp:** cửa sổ rolling, điều kiện `<t0` hay `≤t0`, khóa join.

Một đặc trưng có **event_time trước t0 nhưng đến hệ thống sau t0** có thể vẫn gây leakage khi backtest nếu production không thể biết nó vào lúc dự báo.

### 14.3. Kiểm tra điều kiện cắt mốc bằng tình huống ranh giới

- Sự kiện thanh toán lúc **09:01 UTC**, đơn được tạo lúc **09:00** → **không** được tính là lịch sử trước đơn.
- Thanh toán B004 ngày **13/10**, đơn B010 tạo **10/10** → **không** tính vào B010.
- Một đặc trưng nguồn tính số đơn “đã từng hoàn tất” bằng trạng thái tại **20/10** → có thể lộ dữ liệu thanh toán sau các đơn trước đó.
- Tỷ lệ conversion theo kênh tính trên **cùng kỳ validation** → không phải feature đã biết ở thời điểm dự báo validation.

Hãy viết test trên các trường hợp này, không chỉ tin vào tên cột có chữ `prior` hoặc `historical`.

## 15. Đổi grain làm đổi estimand và cách diễn giải hệ số

### 15.1. Từ booking sang customer-month

Nếu nhóm muốn hỏi: **“Có bao nhiêu đơn thanh toán của mỗi khách trong tháng kế tiếp?”**, grain có thể chuyển sang `(customer_id,month_start)`. Khi đó:

- Y là **số đơn thanh toán trong tháng tiếp theo**, có thể là số đếm 0,1,2...
- X là lịch sử **trước đầu tháng**, không phải lịch sử sau khi đã biết số đơn.
- Một khách có nhiều dòng qua nhiều tháng; cần xét phụ thuộc theo khách và chuỗi thời gian.
- Có thể cần **exposure** nếu khách tham gia ở số ngày khác nhau trong kỳ.

Không thể dùng `paid_within_7d` của một booking rồi gọi đó là kết quả của cả khách-tháng.

### 15.2. Từ booking sang booking-day

Nếu muốn mô hình hóa **xác suất thanh toán ở ngày d khi đơn chưa thanh toán trước đó**, một dòng có thể là `(booking_id,day_since_creation)`. Một đơn có thể đóng góp nhiều dòng cho tới lúc thanh toán hoặc kết thúc theo dõi.

Cần:

- Xác định tập các **ngày còn rủi ro** (*risk set*).
- Không ghi ngày sau khi sự kiện đã xảy ra như còn chờ thanh toán.
- Biến thời gian thay đổi phải được biết **trước ngày đang dự báo**.
- Kiểm **phụ thuộc trong booking** và dùng mô hình hazard/survival phù hợp.

Đây là một **bài toán khác** với logistic “có thanh toán trong 7 ngày ngay lúc tạo”, dù xuất phát cùng nguồn.

### 15.3. Từ booking sang device-day

Khi dự báo nhu cầu thiết bị mỗi ngày, Y có thể là số lượt yêu cầu thuê theo loại/ngày, grain `(device_type,date)`, không còn cấp booking. `channel` nếu vẫn đưa vào phải được gắn vào grain mới một cách rõ ràng, chẳng hạn số lượt app và web ở cùng ngày, chứ không chọn tùy tiện một kênh từ một đơn.

Số yêu cầu trong ngày 0 **có nghĩa** nếu hệ thống logging đầy đủ; trái lại, **không có bản ghi ngày** có thể là 0 thật hoặc ngày chưa ingest. Cần dựng trục ngày và đối soát độ phủ.

## 16. Những kiểm tra chất lượng trước khi fit

### 16.1. Checklist kỹ thuật trên bảng modeling

~~~python
# Giả sử model_df, feature_cols, target_col đã tạo ở trên.
assert model_df["booking_id"].is_unique
assert model_df["created_at"].notna().all()
assert model_df[target_col].isin([0, 1]).all()
assert model_df[target_col].notna().all()

# Kiểm dương/không âm và danh mục.
assert (model_df["planned_days"] > 0).all()
assert (model_df["daily_rate_vnd"] >= 0).all()
assert set(model_df["channel"].dropna()) <= {
    "app", "web", "partner"
}
assert set(model_df["device_type"].dropna()) <= {
    "phone", "camera", "laptop"
}

# Không để tương lai lọt vào feature set.
assert "payment_completed_at" not in feature_cols
assert "paid_within_7d" not in feature_cols

# Độ trưởng thành nhãn.
assert (
    model_df["created_at"] + horizon <= snapshot
).all()
~~~

Các lệnh kiểm tra này xác minh **tính nhất quán theo quy tắc đã đặt**, không xác nhận dữ liệu phản ánh đúng thực tế. Một mức giá sai nhưng dương vẫn qua được kiểm tra miền. Một timestamp sai nguồn có thể làm nhãn sai mà code không phát hiện. Cần kết hợp **đối soát nguồn, data lineage và kiểm tra nghiệp vụ**.

### 16.2. Kiểm tra sự cân bằng và độ bao phủ

Trước phân tích theo nhóm, kiểm:

- Số quan sát theo `channel`, `device_type`, ngày tạo và phân khúc khách.
- Số dương/âm của Y ở từng nhóm; nhóm có **rất ít trường hợp** cần thận trọng khi ước lượng.
- Tỷ lệ feature missing theo nhóm và theo thời gian.
- Độ lệch phân phối ngày thuê/giá giữa train và validation.
- Mã mới trong validation chưa thấy trong train.
- Tỷ lệ nhãn chưa trưởng thành theo ngày tạo.
- Số khách có nhiều đơn và số cụm độc lập.

**Dữ liệu ví dụ chỉ có 10 đơn đủ nhãn**, không thể dùng để kết luận hệ số, ý nghĩa thống kê hoặc hiệu năng triển khai. Mục đích của ví dụ là **thiết kế bảng và hiểu cấu trúc câu hỏi**, không đánh giá chính sách kinh doanh.

### 16.3. Số dòng lớn chưa chắc đủ thông tin

Giả sử có 1 triệu đơn nhưng chỉ thuộc 100 chi nhánh, mỗi chi nhánh có một chương trình giá riêng. Nếu outcome chịu tác động mạnh của chi nhánh, số **cụm độc lập** có thể quan trọng hơn số dòng cho suy luận một chính sách ở cấp chi nhánh.

Tương tự, nếu chỉ có 200 thanh toán dương giữa hàng triệu đơn, một mô hình có hàng trăm biến và tương tác sẽ dễ **không ổn định**, dù `len(df)` trông lớn. Cần xem **số sự kiện, mức độ đầy đủ, số cụm, số tham số và validation đúng thiết kế**.

## 17. Mẫu data/modeling contract trước khi bàn giao

| Trường hợp đồng | Đặc tả mẫu cho bài này |
|---|---|
| **Business question** | Dự báo khả năng thanh toán hợp lệ trong 7 ngày từ lúc tạo đơn |
| **Use case** | Ưu tiên hỗ trợ/giám sát đơn mới; không tự động quyết định từ chối khách |
| **Prediction unit** | Một `booking_id`, một dự báo lúc `created_at` |
| **Population** | Đơn tạo trên kênh số hợp lệ theo quy tắc nguồn được xác nhận |
| **Target** | `paid_within_7d`: 1/0/NA, cửa sổ `[created_at, created_at+7d]` |
| **Label-ready** | `created_at+7d≤snapshot`, nguồn thanh toán đầy đủ |
| **Feature cutoff** | Ngay lúc tạo đơn, mọi X phải **có thể biết vào lúc ấy** |
| **Candidate X** | Kênh, loại thiết bị, ngày dự kiến, giá niêm yết, lịch sử đã xảy ra trước tạo |
| **Excluded X** | Timestamp thanh toán, trạng thái tương lai, hậu quả phát sinh sau đơn, ID số học |
| **Primary key** | `booking_id` duy nhất |
| **Group key** | `customer_id` dùng để kiểm phụ thuộc và chia nhóm khi cần |
| **Time keys** | `created_at` UTC, timestamp sự kiện và timestamp ingestion |
| **Data contract** | Kiểu, đơn vị, miền, tập category, missing và độ trễ từng nguồn |
| **Join contract** | Aggregation về một dòng/booking trước khi merge; `validate` |
| **Split** | Theo thời gian; xác minh label ở train đã trưởng thành vào mốc train |
| **Evaluation** | Xác suất dự báo; calibration, Brier/log loss, phân khúc, baseline |
| **Limitations** | Nhãn 7 ngày ≠ thanh toán bất kỳ lúc nào; nhóm khách lặp; causal chưa chứng minh |
| **Owner** | Nhóm sản phẩm/nguồn thanh toán phê duyệt Y và ngưỡng hành động |

Trong một dự án thật, ghi thêm **phiên bản quy tắc, ngày có hiệu lực, owner, mức quyền truy cập, cách xử lý backfill và cơ chế giám sát**. Có thể lưu hợp đồng trong quy trình quản lý dữ liệu của nhóm; không cần tạo file mới cho bài học này.

### 17.1. Cách báo kết quả có trách nhiệm

Một báo cáo sau mô hình, nếu dữ liệu thật và kiểm định đầy đủ, nên nêu:

1. **Quần thể và đơn vị**: 1 dòng/đơn mới, thời điểm tạo.
2. **Target và horizon**: thanh toán hợp lệ trong 7 ngày, chính sách matured cohort.
3. **Thời gian dữ liệu** và mốc chia train/validation.
4. **Đặc trưng chỉ có trước dự báo**, kiểm tra leakage.
5. **N, tỷ lệ missing, số sự kiện dương, số khách/cụm**, và sự thay đổi theo nhóm.
6. **Kết quả ngoài mẫu** kèm baseline và độ bất định khi phù hợp.
7. **Giới hạn**: dự báo không đồng nghĩa tác động, chính sách thanh toán có thể thay đổi, mô hình phải theo dõi drift.

**Không viết:** “Giá cao làm giảm thanh toán” chỉ vì hệ số của giá âm hoặc vì một mô hình nhỏ cho xác suất thấp ở đơn giá lớn. Chỉ viết “Trong dữ liệu và mô hình đã chỉ rõ, đơn giá có **liên hệ** với nhãn”, nếu phân tích thực sự hỗ trợ và có kiểm soát các giới hạn.

## 18. Sai lầm thường gặp khi chọn Y, X và grain

| Sai lầm | Vì sao nguy hiểm? | Cách phòng tránh |
|---|---|---|
| Bắt đầu bằng `df.corr()` rồi chọn Y | Dễ chọn thứ có số liệu hơn thứ phục vụ quyết định | Bắt đầu từ câu hỏi kinh doanh và estimand |
| Dùng `final_status` của snapshot cho mọi đơn | Đơn mới/cũ có thời gian theo dõi khác | Chốt horizon và label-ready |
| Gán đơn chưa đủ 7 ngày thành Y=0 | Thiên lệch do chưa trưởng thành | Giữ NA và chính sách cohort |
| Chỉ giữ thành công sớm của cohort mới | Selection bias | Dùng quy tắc trưởng thành nhất quán |
| Dùng `payment_completed_at` làm X | Lộ nhãn hậu kỳ | Audit thời điểm khả dụng |
| Tính `prior_paid` từ toàn bộ lịch sử đến hôm nay | Lấy thanh toán tương lai làm feature | Point-in-time join với mốc sự kiện và ingestion |
| Đưa `booking_id` vào regression như số | Học thứ tự ID giả | Để ID làm khóa, không là biến liên tục |
| Gán `app=1,web=2,partner=3` | Tạo thứ bậc không có cơ sở | One-hot/reference category |
| Nhầm giá niêm yết với số tiền đã thu | Sai ngữ nghĩa biến | Ghi đơn vị và thời điểm |
| Một đơn có ba item → ba dòng training | Đơn nhiều item bị trọng số gấp ba | Tổng hợp item trước join, kiểm khóa |
| `drop_duplicates(customer_id)` | Xóa đơn hợp lệ của khách lặp | Xác định grain booking và group khách riêng |
| Chia train/test ngẫu nhiên theo dòng mà bỏ khách trùng | Đánh giá có thể quá lạc quan | Chia theo khách nếu mục tiêu là khách mới |
| Chia theo ngày tạo nhưng dùng label chưa chín tại lúc train | Look-ahead bias | Chốt mốc label availability cho từng lần backtest |
| Fit imputer/scaler trên toàn bộ dữ liệu | Nhìn phân phối validation/test | Fit preprocessing trong pipeline trên train |
| Dùng logistic mà Y là số đơn không có trần | Sai mô hình xác suất | Chọn Poisson/NB/count phù hợp |
| Dùng OLS cho thời lượng chỉ ở đơn hoàn tất | Có thể bị thiên lệch do chỉ quan sát người hoàn tất | Chốt population và xử lý censoring/selection |
| Coi điểm mô hình cao là quan hệ nhân quả | Dự báo không loại confounding | Thiết kế thử nghiệm/phương pháp nhân quả |
| Đếm tổng dòng là số người độc lập | Người/chi nhánh lặp | Xem cụm và đơn vị randomize |
| Chọn hàng trăm X từ 10 đơn | Overfit và hệ số không ổn định | Tăng dữ liệu, đơn giản hóa model, kiểm ngoài mẫu |
| Báo conversion mà không ghi mẫu số | Lẫn lượt, khách, đơn | Ghi numerator/denominator/horizon |
| Không xem drift và parity offline–online | Model không tính được feature lúc triển khai | Monitor feature freshness, schema và latency |

## 19. Bài tập thực hành

### Đề bài

Dùng **đúng dữ liệu giả định 12 đơn tại mục 5**. Trong phần lập nhãn, dùng snapshot **2026-10-20 00:00 UTC** và horizon **7 ngày**. Không cần đọc tệp ngoài.

1. Chỉ ra **đơn vị quan sát, khóa duy nhất, khóa nhóm** và vì sao `C01` có hai đơn không phải dữ liệu trùng cần xóa.
2. Với câu hỏi dự báo thanh toán trong 7 ngày, hãy định nghĩa Y=1, Y=0 và Y chưa đủ thông tin.
3. Trong 12 đơn, có bao nhiêu đơn **đủ kỳ theo dõi**? Bao nhiêu Y=1/Y=0, tỷ lệ dương trên tập đủ kỳ?
4. Vì sao B004 có `payment_completed_at` nhưng Y vẫn bằng **0**?
5. Vì sao B011 không được đưa vào tập huấn luyện của ví dụ dù đã thanh toán ngày 16/10?
6. Vì sao không được đưa `payment_completed_at`, `final_status_at_snapshot` hoặc `actual_rental_days` vào X dự báo **ngay khi đơn tạo**?
7. Xét `prior_paid_30d_asof` của B003 và B010. Vì sao B003 là 1 còn B010 là 0?
8. Phân loại `channel`, `device_type`, `planned_days`, `daily_rate_vnd`, `booking_id` và `paid_within_7d` theo loại biến.
9. Nếu bảng item có B001 hai dòng và B002 một dòng, `LEFT JOIN` trực tiếp vào 10 booking đủ nhãn tạo bao nhiêu dòng? Vì sao như vậy nguy hiểm?
10. Viết cách lấy `item_count` đúng grain một booking và lệnh `merge(...,validate="one_to_one")`.
11. Mô tả sự khác nhau giữa **phân tích liên hệ** và **dự báo** khi chọn X, với ví dụ về giá niêm yết.
12. Nếu mục tiêu chuyển thành dự báo **số đơn mỗi khách trong tháng kế tiếp**, grain, khóa và họ mô hình ứng viên thay đổi ra sao?
13. Tại sao không nên coi mã kênh app=1, web=2, partner=3 là biến số tuyến tính?
14. Nếu một khách có 5 đơn, tại sao `booking_id` duy nhất chưa đủ để giả định 5 dòng độc lập?
15. Tính số đơn dương/trên tổng theo từng kênh trong tập đủ nhãn. Có kết luận partner tốt hơn app không?
16. Với mốc chia train `created_at<2026-10-09`, các booking nào thuộc train/validation? Tính tỷ lệ Y=1 từng phần.
17. Nếu mô phỏng huấn luyện ngay ngày 09/10, có thể dùng nhãn của mọi đơn tạo từ 01–08/10 không? Vì sao?
18. Tính Brier score của dự báo baseline bằng tỷ lệ dương train trên hai đơn validation có nhãn 0 và 1.
19. Nêu ít nhất ba kiểm tra **offline–online parity** để bảo đảm model thực sự dùng được lúc đơn vừa được tạo.
20. Viết một đoạn 4–6 câu gồm **mục tiêu, Y, grain, danh sách X hợp lệ, giới hạn dữ liệu và bước tiếp theo**. Không suy nhân quả từ một mô hình dự báo.

### Gợi ý tự đối chiếu

1. Grain là **một hàng/booking**; khóa duy nhất `booking_id`, khóa nhóm `customer_id`. C01 có B001/B003 là hai đơn khác nhau; không xóa một đơn vì khách lặp.
2. Y=1 nếu có thanh toán hợp lệ từ lúc tạo đến hết 7 ngày; Y=0 nếu đã đủ 7 ngày và không có sự kiện trong cửa sổ; Y=NA nếu chưa đủ cửa sổ hoặc nguồn không đủ để xác nhận.
3. **10** đơn trưởng thành: **6 Y=1**, **4 Y=0**, tỷ lệ mẫu **60%**.
4. Thanh toán B004 xảy ra ngày 13/10, sau hơn 7 ngày từ 04/10 09:00; mục tiêu là **trong bảy ngày**, không phải “đã thanh toán bất kỳ lúc nào”.
5. Đến snapshot 20/10, B011 tạo 15/10 chưa đủ 7 ngày. Loại **toàn cohort chưa trưởng thành** giúp tránh chỉ chọn những trường hợp thành công sớm.
6. Chúng chứa thông tin chỉ biết sau `t0`, hoặc là hậu quả của tiến trình; dùng làm X tạo **target leakage**.
7. B003 tạo 03/10 và B001 thanh toán 02/10 nên biết lịch sử =1; B010 tạo 10/10 nhưng B004 chỉ thanh toán 13/10 nên chưa thể biết =1 tại 10/10.
8. `channel/device_type`: danh mục danh nghĩa; `planned_days`: số nguyên định lượng; `daily_rate_vnd`: số tiền VND/ngày định lượng; `booking_id`: định danh; `paid_within_7d`: biến nhị phân target.
9. **11 dòng** vì B001 nhân đôi. Nếu đưa thẳng vào hồi quy cấp booking, B001 bị tăng trọng số vô ý.
10. `item_lines.groupby("booking_id",as_index=False).agg(item_count=("item_line_id","count"))` rồi `matured.merge(...,on="booking_id",how="left",validate="one_to_one")`; kiểm `booking_id` duy nhất sau join.
11. Phân tích liên hệ ước lượng kết hợp có điều kiện trong dữ liệu; dự báo yêu cầu X **biết vào t0** và đánh giá trên tương lai. Dù cùng dùng giá niêm yết, hệ số không tự là tác động nhân quả.
12. Grain **khách-tháng**, khóa `(customer_id,month)`, target **số đơn tháng sau**; thử mô hình số đếm Poisson/negative binomial hoặc mô hình khác sau khi xét exposure/dispersion.
13. Kênh không có thứ tự khoảng cách tự nhiên; one-hot với nhóm tham chiếu phù hợp hơn.
14. Kết quả của cùng khách có thể tương quan vì nhu cầu, giá, vị trí; cần xét clustering/group split khi phù hợp.
15. App **2/4=50%**, web **2/3≈66.67%**, partner **2/3≈66.67%**. Nhóm quá nhỏ và không ngẫu nhiên hóa để kết luận nguyên nhân.
16. Train B001–B008, **5/8=62,5%** dương; validation B009–B010, **1/2=50%**.
17. **Không.** Các đơn 02–08/10 có nhãn bảy ngày chưa chắc trưởng thành vào 09/10; bài chỉ đánh giá sau snapshot 20/10. Backtest phải đóng băng mốc huấn luyện và label readiness.
18. Baseline `p=5/8=0.625`; Brier của `[0,1]` là `((0−.625)^2+(1−.625)^2)/2=0.265625`.
19. Ví dụ: kiểm `channel` và giá đã có lúc tạo; tính `prior_paid_30d` dựa vào lịch sử đã ingest trước `t0`; thống nhất schema/categorical encodings/missing; đảm bảo không dùng giá cập nhật sau; latency feature đủ nhanh.
20. Ví dụ: “Mục tiêu là dự báo đơn thanh toán hợp lệ trong 7 ngày sau tạo. Một dòng là một booking duy nhất với Y nhị phân, nhãn chỉ xác định sau đủ 7 ngày. X gồm kênh, loại thiết bị, ngày thuê dự kiến, giá niêm yết và lịch sử thanh toán point-in-time; không dùng trạng thái thanh toán tương lai. Bộ mẫu 12 đơn chỉ có 10 nhãn đủ kỳ, quá ít để đánh giá mô hình hay suy rộng. Cần mở rộng dữ liệu nhiều kỳ, đối soát nguồn và xây temporal backtest trước khi quyết định triển khai”.

## 20. Checklist trước khi đưa bảng dữ liệu vào hồi quy

- [ ] Đã xác định rõ câu hỏi là **dự báo, mô tả liên hệ hay suy luận nhân quả**.
- [ ] Đã chốt **quần thể, estimand, đơn vị quyết định** và grain của mỗi dòng.
- [ ] Có **khóa duy nhất theo grain**, đã kiểm tra trùng và thiếu khóa.
- [ ] Đã định nghĩa biến mục tiêu Y, **đơn vị, loại biến, cửa sổ và điều kiện nhãn trưởng thành**.
- [ ] Không gán missing/nhãn chưa trưởng thành thành **0** theo mặc định.
- [ ] Đã kiểm tra khác biệt giữa **thanh toán trong 7 ngày** và **thanh toán bất kỳ lúc nào**.
- [ ] Danh sách X được xét theo **thời điểm khả dụng**, không chỉ tương quan với Y.
- [ ] Không đưa payment timestamp, trạng thái cuối kỳ hoặc hậu quả sau giao dịch vào X.
- [ ] Feature lịch sử dùng **point-in-time join**, xét cả timestamp sự kiện và timestamp ingestion.
- [ ] Category được mã hóa phù hợp, ID không bị coi là số đo liên tục.
- [ ] Đã thống nhất đơn vị ngày, VND/ngày, timezone và cách hiểu giá dự kiến.
- [ ] Mọi bảng một-nhiều đã được **tổng hợp về grain cần thiết** trước khi merge.
- [ ] Đã đối soát `COUNT(*)`, khóa duy nhất, số dòng và tổng nhãn trước/sau join.
- [ ] Đã xem tỷ lệ Y, missing, danh mục và độ phủ theo kênh/ngày/khách.
- [ ] Đã nhận diện **cụm khách, thiết bị, chi nhánh và ngày** ảnh hưởng độc lập.
- [ ] Split theo thời gian/nhóm phù hợp với **câu hỏi triển khai thực tế**.
- [ ] Ở mỗi mốc train, chỉ dùng **nhãn đã trưởng thành** và dữ liệu có sẵn tại thời điểm đó.
- [ ] Encoder, scaler và imputer được fit **chỉ trên train**, không trên validation/test.
- [ ] Đã nêu baseline và metric phù hợp cho loại target, không chỉ báo accuracy.
- [ ] Đã kiểm tra tính nhất quán **offline–online**, thời điểm cập nhật và drift dữ liệu.
- [ ] Không diễn giải hệ số dự báo thành tác động nhân quả.
- [ ] Có dữ liệu đủ lớn, thiết kế đánh giá và độ bất định hợp lý **trước khi ra quyết định thực tế**.
- [ ] Ghi lại data/modeling contract, giả định, phiên bản và nguồn để tái lập.

**Ghi nhớ:** trước khi chọn thuật toán hồi quy, hãy xác định **một hàng là gì (grain)**, **mình muốn giải thích/dự báo điều gì (Y)** và **những thông tin nào thực sự có sẵn, có ý nghĩa, đúng thời điểm (X)**. Chọn sai một trong ba thứ đó có thể khiến mô hình tính toán hoàn hảo nhưng không trả lời được câu hỏi kinh doanh. Phân tích có căn cứ bắt đầu từ **định nghĩa rõ ràng, dữ liệu đúng mức chi tiết, thời gian nhất quán và giới hạn kết luận được công bố minh bạch**.
