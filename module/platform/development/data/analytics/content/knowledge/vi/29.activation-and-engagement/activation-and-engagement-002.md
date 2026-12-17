# Định nghĩa tỷ lệ kích hoạt theo nhóm đăng ký và thời hạn hoàn thành

> **Chương:** Kích hoạt và tương tác  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** xác định hành vi đạt giá trị đầu tiên (*activation*), đơn vị người/tài khoản, mốc đăng ký, nhóm đăng ký (*signup cohort*) và thời hạn hoàn thành; tính tử số/mẫu số chính xác khi có nhóm chưa đủ theo dõi; xử lý sự kiện trùng, đến muộn, trước đăng ký, sát ranh giới và thay đổi định nghĩa; trình bày kết quả theo cohort bằng Python/R/SQL, phân biệt tỷ lệ kích hoạt với thời gian đạt giá trị và đánh giá giới hạn khi ra quyết định sản phẩm.

## 1. Câu hỏi kinh doanh: “Người đăng ký có thực sự nhận được giá trị không?”

Một ứng dụng quản lý lịch hẹn muốn cải thiện hành trình của người mới. Đăng ký tài khoản chỉ là **điểm bắt đầu**; người dùng được coi là nhận **giá trị đầu tiên** khi có **lịch hẹn đầu tiên được xác nhận thành công**. Nhóm sản phẩm hỏi:

> “Trong số tài khoản mới đăng ký mỗi tuần, bao nhiêu phần trăm xác nhận được lịch hẹn đầu tiên trong bảy ngày? Cohort gần đây có tốt lên hay xấu đi?”

Nếu chỉ vẽ “số lịch hẹn được xác nhận trong tuần”, ta chưa trả lời câu hỏi. Những lịch hẹn ấy có thể do **tài khoản cũ** tạo ra. Nếu lấy **số tài khoản đã xác nhận lịch hẹn / toàn bộ tài khoản từng đăng ký**, ta cũng không phân biệt được các lứa đăng ký và thời gian họ có để hoàn thành.

Một chỉ số activation đáng tin cần thống nhất **năm thành phần**:

1. **Ai:** đơn vị là tài khoản mới đủ điều kiện, không phải lượt truy cập, số event hay thiết bị.
2. **Bắt đầu lúc nào:** `signup_at` từ nguồn đăng ký được xác nhận.
3. **Hành vi nào:** `booking_confirmed` của lịch hẹn hợp lệ đầu tiên là mốc đạt giá trị; `booking_started` chưa đủ.
4. **Thời hạn bao lâu:** trong **bảy khoảng 24 giờ liên tục** từ thời điểm đăng ký.
5. **Đã quan sát đủ chưa:** người đăng ký gần đây có thể chưa đi hết bảy ngày, và sự kiện có thể được nạp chậm vào hệ thống.

**Luận điểm quan trọng:** người **chưa kích hoạt nhưng chưa hết hạn** không phải là một trường hợp thất bại kích hoạt đã kết luận được. Việc đưa họ vào mẫu số cuối cùng quá sớm có thể tạo ra **ảo giác activation đang giảm** ở các cohort mới.

## 2. Từ ý niệm activation tới định nghĩa đo được

### 2.1. Activation không đồng nghĩa đăng ký, mở ứng dụng hay mua lần đầu trong mọi sản phẩm

**Activation event** là một mốc hành vi cho thấy người dùng đã bắt đầu nhận giá trị từ sản phẩm. Ví dụ:

| Loại sản phẩm | Ứng viên mốc activation | Cần xác minh điều gì? |
|:--|:--|:--|
| Công cụ quản lý lịch hẹn | **Lịch hẹn đầu tiên được xác nhận thành công** | Xác nhận thật, không phải nút “Tạo lịch” hoặc bản nháp. |
| Phần mềm cộng tác | Dự án đầu tiên được chia sẻ và có người nhận | Chia sẻ phải thành công, tránh tính event gửi lặp. |
| Công cụ phân tích | Báo cáo đầu tiên chạy được với dữ liệu hợp lệ | Có kết quả mang giá trị, không phải mở màn hình hướng dẫn. |
| Ứng dụng học tập | Hoàn thành bài đầu tiên đạt điều kiện | Bài đủ tiêu chí, không đếm chỉ truy cập. |
| Marketplace | Giao dịch đầu tiên hoàn tất hợp lệ | Xác định rõ buyer/seller, hủy/hoàn, thời điểm ghi nhận. |

Không có một mốc “chuẩn” áp dụng cho mọi sản phẩm. Việc chọn `booking_confirmed` trong bài là **giả định thiết kế chỉ số minh họa**, không phải kết luận rằng lịch hẹn xác nhận luôn đại diện hoàn hảo cho giá trị thực của người dùng.

Mốc activation tốt nên **có ý nghĩa kinh doanh, được thu thập ổn định, xảy ra sau đăng ký và có định nghĩa kiểm toán được**. Nhóm có thể đánh giá xem người đạt mốc có liên quan đến retention, sử dụng lặp lại hoặc doanh thu tốt hơn; nhưng tương quan không tự chứng minh mốc activation **gây ra** retention.

### 2.2. Chốt một định nghĩa có thể triển khai

Trong ví dụ, tài khoản `u` được coi là **activated within 7 days** nếu có **ít nhất một** sự kiện `booking_confirmed` hợp lệ xảy ra trong khoảng:

\[
[\text{signup\_at}_u,\;\text{signup\_at}_u+7\text{ ngày}).
\]

Viết dưới dạng chỉ báo:

\[
A_u^{(7)}=
\mathbf{1}\left\{
\exists e:\;
\begin{array}{l}
e.\text{user\_id}=u,\\
e.\text{name}=\texttt{booking\_confirmed},\\
\text{signup\_at}_u\le e.\text{event\_at}
<\text{signup\_at}_u+7\text{ ngày},\\
e\text{ hợp lệ theo quy tắc nghiệp vụ}
\end{array}
\right\}.
\]

**Quy tắc biên:** tại `signup_at + 7 ngày` **đúng bằng thời hạn**, event **không** được tính theo khoảng nửa mở `[t_0,t_0+7d)`. Nếu nhóm sản phẩm muốn tính cả thời điểm đúng hạn, phải quyết định dùng `≤` **trước khi phân tích** và áp dụng nhất quán; không đổi dấu dựa trên kết quả.

Ví dụ một người đăng ký **25/11 lúc 12:00 UTC**:

```text
Mốc bắt đầu: 25/11 12:00 UTC.
Thời hạn: 02/12 12:00 UTC (7×24 giờ sau).

Booking confirmed 02/12 11:59:59 → đúng hạn.
Booking confirmed 02/12 12:00:00 → không đúng hạn theo quy tắc [ , ).
Booking confirmed 02/12 12:01:00 → quá hạn.
```

### 2.3. Phân biệt ba cách hiểu “trong bảy ngày”

Đây là nguồn sai lệch thường gặp:

| Cách định nghĩa | Ví dụ đăng ký 25/11 lúc 12:00 UTC | Có thể khác nhau không? |
|:--|:--|:--|
| **7×24 giờ** | Đến trước 02/12 12:00 UTC | **Đây là định nghĩa bài dùng.** |
| **Trong các ngày lịch D0–D6** | Từ 00:00 ngày 25/11 đến trước 00:00 ngày 02/12 theo múi giờ đã chốt | Có; người đăng ký giữa ngày có ít hơn 168 giờ. |
| **Đến hết ngày lịch D7** | Đến cuối ngày 02/12 theo múi giờ đã chốt | Có; dài hơn cửa sổ 168 giờ trong ví dụ. |

Đừng gọi cả ba là “D7 activation” mà không giải thích. **Múi giờ, ngày bắt đầu, giới hạn trên và mức chính xác timestamp** phải là một phần của metric contract.

## 3. Nhóm đăng ký (*signup cohort*) là gì?

**Signup cohort** là nhóm tài khoản có thời điểm đăng ký nằm trong cùng một khoảng định trước, ví dụ tuần bắt đầu vào thứ Hai. Bài sử dụng **tuần theo UTC**, từ **00:00 thứ Hai đến trước 00:00 thứ Hai tiếp theo**.

Ví dụ:

- Đăng ký **23–29/11/2026 UTC** → cohort **2026-11-23**.
- Đăng ký **30/11–06/12/2026 UTC** → cohort **2026-11-30**.
- Đăng ký **07–13/12/2026 UTC** → cohort **2026-12-07**.
- Đăng ký **14–20/12/2026 UTC** → cohort **2026-12-14**; vào thời điểm báo cáo **15/12** thì cohort này còn đang được tuyển.

Chỉ số 7 ngày được tính **từ signup_at riêng của từng tài khoản**, **không** tính từ ngày đầu tuần của cohort. Một người đăng ký Chủ nhật 29/11 lúc 20:00 vẫn có thời hạn đến 06/12 lúc 20:00, không bị buộc hoàn thành trước nửa đêm Chủ nhật của tuần đăng ký.

### 3.1. Cohort theo tuần, phân khúc theo thuộc tính lúc đăng ký

Trong thực tế có thể bổ sung:

- `signup_channel`: Organic, Paid, Referral;
- `signup_platform`: Web, iOS, Android;
- `signup_country` hoặc vùng hoạt động;
- `signup_plan`: Free, Trial, Paid;
- `signup_experiment_arm` nếu người dùng được ngẫu nhiên hóa hợp lệ.

Những thuộc tính này phải có **định nghĩa tại thời điểm đăng ký**. Nếu phân khúc theo “đã chọn gói trả tiền sau một tuần”, đó là biến **sau khi người dùng tương tác**, có thể làm sai so sánh nhóm ban đầu.

**Không trộn cohort và segment:** cohort nói về **mốc gia nhập theo thời gian**; segment nói về **đặc điểm của người/tài khoản**. Một báo cáo có thể có cả hai chiều, nhưng mẫu số luôn phải theo **đơn vị tài khoản đủ điều kiện** trong từng ô.

## 4. Mẫu số và người chưa hết thời hạn: vấn đề right-censoring

Đặt:

- `S_c`: tập tài khoản đăng ký hợp lệ thuộc cohort `c`;
- `N_c=|S_c|`: tổng số tài khoản đăng ký trong cohort;
- `A_u^{(7)}`: 1 nếu tài khoản có `booking_confirmed` đúng hạn; 0 nếu **đã quan sát đủ** mà không có;
- `m_u`: chỉ báo dữ liệu của người `u` **đã đủ thời gian theo dõi** và hoàn tất theo chính sách nạp dữ liệu.

Tỷ lệ cuối cùng của một cohort **đã hoàn tất theo dõi**:

\[
\widehat{\mathrm{AR}}_{7,c}
=\frac{\sum_{u\in S_c}A_u^{(7)}}{N_c},
\quad\text{khi tất cả }u\in S_c\text{ có }m_u=1.
\]

**Cohort chưa hoàn tất** không nên được báo bằng cùng nhãn “AR7 cuối cùng”. Tại thời điểm hiện tại chỉ có thể báo:

- **Số người đã đăng ký** trong cohort hiện có;
- **Số người đã đủ thời hạn theo dõi**;
- **Số người đã kích hoạt được quan sát** tính tới snapshot;
- **Tỷ lệ trên nhóm đã đủ theo dõi**, nếu cần cho chẩn đoán, **nhưng không gọi là tỷ lệ cuối cùng của cohort**;
- **Trạng thái** `FINAL`, `PRELIMINARY`, hoặc `PENDING`.

### 4.1. Vì sao không được ép người mới đăng ký thành 0?

Ngày 15/12, một người đăng ký sáng 14/12 chưa đặt lịch. Dữ liệu hiện tại là:

```text
Đã thấy activated? Chưa.
Đã hết 7×24h kể từ signup? Chưa.
Có thể kích hoạt trong thời gian còn lại? Có.

Không thể điền "activation_7d = 0" như kết luận cuối cùng.
```

Đây là một dạng **right-censoring**: thời gian quan sát bị cắt ở thời điểm báo cáo, trước khi biết kết cục trong toàn bộ cửa sổ. Dùng số **0** để thay chỗ “chưa biết” sẽ tạo **thiên lệch theo độ mới của cohort**, đặc biệt khi đưa vào dashboard hàng ngày.

### 4.2. Cần cả thời gian theo dõi lẫn độ trễ dữ liệu

Trong ví dụ, lấy:

- **Thời điểm snapshot:** `2026-12-15 12:00 UTC`;
- **Cửa sổ activation:** `7×24 giờ`;
- **Độ trễ tối đa chờ nạp event giả định:** `24 giờ` sau khi cửa sổ kết thúc.

Một người được coi là **matured/finalized** nếu:

\[
\text{signup\_at}_u+7\text{ ngày}+1\text{ ngày}
\;\le\;\text{snapshot\_at}.
\]

**Quan trọng:** `1 ngày` ở đây là **giả định đảm bảo dữ liệu đến muộn đã được chốt trong bài học**, không phải định luật chung của tracking. Với sản phẩm thật, phải đo độ trễ từ `event_at` tới `ingested_at`, kiểm tra source đã hoàn tất đến watermark, xử lý event backfill và chính sách sửa dữ liệu lịch sử.

Một event đến sau snapshot nhưng có `event_at` nằm trong bảy ngày có thể **làm thay đổi kết quả đã xuất**. Nếu không bảo đảm độ trễ được khống chế, trạng thái FINAL chỉ là *final theo watermark được công bố*, và cần quy trình cập nhật lại.

### 4.3. Giao diện báo cáo nên dùng trạng thái

| Trạng thái | Điều kiện trong bài | Hiển thị tỷ lệ AR7 cuối? |
|:--|:--|:--|
| **FINAL** | Mọi tài khoản cohort đã qua `signup_at+7d+24h` và dữ liệu nguồn hoàn tất | **Có.** |
| **PRELIMINARY** | Một số tài khoản đã đủ, một số còn chờ | **Không**, có thể báo mẫu đã đủ theo dõi với nhãn rõ. |
| **PENDING** | Chưa tài khoản nào đủ, hoặc cohort vẫn đang hình thành | **Không**, hiện “Chưa đủ dữ liệu”. |
| **DATA_ISSUE** | Thiếu signup ID, tracking lỗi, watermark không đáng tin | **Không**, cần đối soát trước. |

**“Không có dữ liệu đủ chín” không có nghĩa activation 0%.** Vẽ đường bắt đầu từ 0% cho cohort PENDING là một lỗi trực quan rất dễ tạo cảnh báo giả.

## 5. Ví dụ chính: 20 tài khoản đăng ký trong bốn tuần

**Bộ số liệu giả định độc lập, không phải dữ liệu khách hàng thực.** Dữ liệu được chốt theo UTC tới **15/12/2026 12:00**; nguồn booking hoàn tất theo giả định 24 giờ độ trễ nêu ở trên. Mọi tài khoản được đăng ký đúng một lần, có `user_id` duy nhất; mỗi sự kiện booking xác nhận được gắn đúng tài khoản.

Mốc kích hoạt là **`booking_confirmed` đầu tiên đúng hạn**. Một số người có xác nhận **quá bảy ngày**, một người có sự kiện **trước đăng ký**, một số chỉ có `booking_started`. Các trường hợp đó được giữ trong phần kiểm tra log nhưng **không** được đánh dấu activation đúng hạn.

### 5.1. Bảng tài khoản và event xác nhận được quan sát

| Tài khoản | `signup_at` UTC | Tuần cohort | Event booking xác nhận quan sát | Đúng hạn 7×24h? | Đã đủ theo dõi 7d+24h lúc snapshot? |
|:--|:--|:--|:--|:--|:--|
| A01 | 23/11 09:00 | **23/11** | **23/11 15:00** | **Có** | **Có** |
| A02 | 24/11 10:00 | 23/11 | **30/11 09:00** | **Có** | Có |
| A03 | 25/11 12:00 | 23/11 | **02/12 12:00** — đúng mốc +7d | **Không** | Có |
| A04 | 26/11 14:00 | 23/11 | Không có | **Không** | Có |
| A05 | 29/11 20:00 | 23/11 | **07/12 19:00** — quá 7d | **Không** | Có |
| B01 | 30/11 09:00 | **30/11** | **02/12 11:00** | **Có** | **Có** |
| B02 | 01/12 10:00 | 30/11 | **06/12 08:00** | **Có** | Có |
| B03 | 03/12 12:00 | 30/11 | **05/12 13:00** | **Có** | Có |
| B04 | 04/12 17:00 | 30/11 | **12/12 17:00** — +8d | **Không** | Có |
| B05 | 06/12 08:00 | 30/11 | **05/12 10:00** — trước đăng ký | **Không** | Có |
| C01 | 07/12 08:00 | **07/12** | **11/12 10:00** | **Có** | **Có** |
| C02 | 07/12 10:00 | 07/12 | Không có | Chưa | **Có** |
| C03 | 07/12 18:00 | 07/12 | **10/12 09:00** | **Có** | **Chưa** |
| C04 | 08/12 08:00 | 07/12 | Chỉ có `booking_started` | Chưa | **Chưa** |
| C05 | 09/12 10:00 | 07/12 | Không có | Chưa | Chưa |
| D01 | 14/12 08:00 | **14/12** | **14/12 10:00** | **Có** | **Chưa** |
| D02 | 14/12 09:00 | 14/12 | Không có | Chưa | Chưa |
| D03 | 14/12 11:00 | 14/12 | Chỉ có `booking_started` | Chưa | Chưa |
| D04 | 14/12 14:00 | 14/12 | Không có | Chưa | Chưa |
| D05 | 15/12 08:00 | 14/12 | Không có | Chưa | Chưa |

**Cột “Đúng hạn”** dùng dấu “Chưa” cho người chưa đủ dữ liệu và chưa ghi nhận xác nhận, nhưng không biến họ thành `activation_7d=0`. Với C03 và D01, đã ghi nhận thành công đúng hạn **dù chưa chín toàn bộ cửa sổ**; điều này có thể dùng để báo “đã quan sát kích hoạt”, nhưng **không cho phép đóng toàn bộ tỷ lệ cohort**.

### 5.2. Những sự kiện cần loại khỏi tử số đúng hạn

- **A03:** xác nhận đúng `signup_at+7d` nên **không** nằm trong khoảng `[t_0,t_0+7d)` đã chốt.
- **A05:** xác nhận sau hạn, dù là khách có giá trị ở giai đoạn sau; không được tính cho **AR7**.
- **B04:** tương tự, xác nhận ở ngày thứ tám.
- **B05:** sự kiện trước `signup_at`, không thể là activation **sau đăng ký**; có thể là lỗi mapping/timestamp hoặc đơn phát sinh trước tài khoản, cần kiểm tra.
- **C04/D03:** `booking_started` là hành vi phụ, **không phải** `booking_confirmed`.
- **A01:** một event xác nhận bị **gửi lặp cùng `event_id`** trong nguồn thô; phải dedupe, không tạo hai tài khoản activated.

**Nhiều sự kiện xác nhận của cùng tài khoản sau khi đã kích hoạt** vẫn chỉ đóng góp **một** vào tử số activation. Đây là metric **tài khoản được kích hoạt**, không phải metric **số booking**.

## 6. Tính bảng cohort đúng khi có nhóm chưa đủ hạn

Từ bảng 20 tài khoản, kết quả:

| Tuần cohort (UTC) | Tài khoản đăng ký | Đã đủ theo dõi | Kích hoạt trong số đã đủ | Kích hoạt đã thấy tính đến snapshot | Trạng thái | **AR7 cuối cùng** |
|:--|--:|--:|--:|--:|:--|--:|
| **23/11** | **5** | **5** | **2** | **2** | **FINAL** | **40,00%** |
| **30/11** | **5** | **5** | **3** | **3** | **FINAL** | **60,00%** |
| **07/12** | **5** | **2** | **1** | **2** | **PRELIMINARY** | **Chưa có** |
| **14/12** | **5** | **0** | **0** | **1** | **PENDING** | **Chưa có** |
| **Toàn bộ** | **20** | **12** | **6** | **8** | Không cùng độ chín | **Không gộp thành “AR7 toàn kỳ”** |

### 6.1. Hai cohort đủ điều kiện so sánh

**Cohort 23/11:** `2/5=40\%`. **Cohort 30/11:** `3/5=60\%`.

```text
Chênh lệch tỷ lệ giữa hai cohort FINAL:
  60% − 40% = +20 điểm phần trăm (pp).

Tỷ lệ gộp riêng hai cohort FINAL:
  (2+3)/(5+5) = 5/10 = 50%.
```

Chênh **+20 pp** là **so sánh mô tả**, **không phải tác động nhân quả** của một chiến dịch. Hai cohort có thể khác cơ cấu nguồn đăng ký, thị trường, seasonality hoặc cách triển khai sản phẩm. **Cỡ mẫu mỗi cohort chỉ có 5** nên ước lượng rất thiếu chính xác; không nên đưa ra quyết định lớn dựa riêng vào những tỷ lệ này.

### 6.2. Cohort 07/12: có hai người đã chín nhưng cohort chưa chín

```text
Cohort 07/12 có 5 tài khoản.
Đã đủ theo dõi: C01, C02 → 2 người.
Trong số đó đã kích hoạt: C01 → 1 người.
Tỷ lệ của phần đã đủ theo dõi: 1/2 = 50%.

Đã nhìn thấy kích hoạt ở toàn cohort: C01, C03 → 2/5 = 40%.
Nhưng 3/5 tài khoản chưa đủ theo dõi.
→ KHÔNG báo 40% hoặc 50% như AR7 cuối cùng của cohort.
```

Ngay cả tỷ lệ `1/2=50\%` của **nhóm đã chín** cũng không tự đại diện cho toàn cohort. Hai người đăng ký sớm nhất trong tuần có thể khác ba người đăng ký muộn hơn về nguồn thu hút và thời điểm sử dụng sản phẩm.

### 6.3. Cohort 14/12: “đã thấy 20%” không có nghĩa AR7=20%

```text
Cohort 14/12 đã có 5 signup được quan sát trước snapshot.
D01 đã booking_confirmed đúng hạn → 1 sự kiện thành công quan sát.
1/5 = 20% là tỷ lệ đã THẤY thành công tính đến snapshot.
0/5 người đã đủ theo dõi.
→ AR7 cuối cùng: chưa xác định.
```

Cohort này còn đang mở tuyển vì snapshot là **thứ Ba 15/12**, trong khi tuần cohort kéo dài tới trước **thứ Hai 21/12**. Ngoài việc chưa hết 7 ngày của người đã đăng ký, **mẫu số của cả cohort theo tuần cũng chưa đầy đủ**.

### 6.4. Vì sao một tỷ lệ tổng thể ngây thơ có thể gây hiểu sai?

Lấy mọi signup hiện thấy làm mẫu số và mọi activation đã thấy làm tử số:

```text
Tỷ lệ quan sát ngây thơ tại snapshot:
  8/20 = 40%.

Tỷ lệ trên 12 người đã có đủ dữ liệu:
  6/12 = 50%.

Tỷ lệ riêng hai cohort đã FINAL:
  5/10 = 50%.
```

Hai con số **40% và 50%** là **khác định nghĩa quần thể và độ chín dữ liệu**, không nhất thiết chứng tỏ activation thực sự đã giảm 10 pp. Ngay cả `6/12` cũng chỉ mô tả **những người đã chín tính tới thời điểm đó**; có thể bị lệch về người đăng ký sớm hơn. Một dashboard so sánh cohort công bằng nên ưu tiên **các cohort FINAL** hoặc một phương pháp phân tích thời gian được thiết kế cho dữ liệu censored.

## 7. Quan hệ giữa độ chín của cohort và tính đúng của mẫu số

```mermaid
flowchart TD
    A["Một tài khoản đăng ký hợp lệ"] --> B["Chốt signup_at UTC và signup cohort"]
    B --> C{"booking_confirmed trong [signup_at, signup_at+7d)?"}
    C -->|"Có, đã quan sát"| D["Activated observed = 1"]
    C -->|"Chưa thấy"| E["Activated observed = 0 đến snapshot"]
    D --> F{"signup_at+7d+ingestion grace ≤ snapshot?"}
    E --> F
    F -->|"Có"| G["Outcome 7 ngày hoàn tất: 1 hoặc 0"]
    F -->|"Chưa"| H["Cohort chưa đủ theo dõi; outcome cuối còn chờ"]
    G --> I["Tổng hợp theo tuần đăng ký"]
    H --> I
    I --> J{"Mọi người trong cohort đều hoàn tất?"}
    J -->|"Có"| K["Báo AR7 FINAL"]
    J -->|"Không"| L["PRELIMINARY/PENDING; ẩn final rate"]
```

Trong triển khai thực tế, nếu **đã quan sát sự kiện kích hoạt hợp lệ** trước khi cửa sổ kết thúc, ta biết người đó **sẽ có `A_u^{(7)}=1`** theo định nghĩa (trừ khi sự kiện bị thu hồi/sửa hợp lệ). Tuy nhiên, để tỷ lệ cohort so sánh đầy đủ và nguồn dữ liệu đáng tin, bài chỉ đóng chỉ số cuối khi cả **thời gian theo dõi và grace/watermark** hoàn tất.

### 7.1. Thay đổi định nghĩa mẫu số làm đổi KPI

| Phương án mẫu số | Câu hỏi được trả lời | Có phải AR7 của toàn cohort đăng ký không? |
|:--|:--|:--|
| **Tất cả signup hợp lệ của cohort FINAL** | Trong người đăng ký cohort đó, bao nhiêu người kích hoạt đúng hạn? | **Có.** |
| Chỉ người đã mở ứng dụng lần thứ hai | Trong nhóm quay lại, bao nhiêu người kích hoạt? | **Không**, đã lọc hành vi sau signup. |
| Chỉ tài khoản có `booking_started` | Trong người bắt đầu booking, bao nhiêu người xác nhận? | **Không**, là bước funnel khác. |
| Chỉ người đã đủ 7 ngày ở cohort chưa FINAL | Trong nhóm đăng ký sớm hơn và đã chín, bao nhiêu người kích hoạt? | **Không tự đại diện** cho toàn cohort. |
| Tất cả signup gần nhất, cả người chưa đủ hạn | Có bao nhiêu activation **đã quan sát** trên số signup hiện có? | **Không**, là tỷ lệ snapshot chưa chín. |
| Chỉ người có event tracking đầy đủ | Tỷ lệ trong nhóm dữ liệu thu thập tốt | Có thể **selection bias**, cần điều tra thiếu dữ liệu. |

Không nên chọn mẫu số cho ra tỷ lệ cao nhất. Mẫu số phải xuất phát từ **câu hỏi kinh doanh và quy tắc được chốt trước**.

## 8. Khác biệt giữa activation rate, activation speed và engagement

Đôi khi activation 7 ngày không đổi, nhưng người dùng đạt giá trị **nhanh hơn**. Do đó có thể đo thêm:

### 8.1. Thời gian tới kích hoạt (*time to activate*)

Với người có sự kiện đúng hạn:

\[
T_u=\min\{e.\text{event\_at}\}-\text{signup\_at}_u.
\]

Trong ví dụ:

```text
A01: 23/11 09:00 → 23/11 15:00 = 6 giờ.
A02: 24/11 10:00 → 30/11 09:00 = 5 ngày 23 giờ.
B01: 30/11 09:00 → 02/12 11:00 = 2 ngày 2 giờ.
B02: 01/12 10:00 → 06/12 08:00 = 4 ngày 22 giờ.
B03: 03/12 12:00 → 05/12 13:00 = 2 ngày 1 giờ.
```

Trung vị thời gian trên **những người đã kích hoạt** là một số mô tả có điều kiện; **không** nên so trung vị đó giữa các cohort khi những người chưa kích hoạt bị loại ra. Nếu một thay đổi làm chỉ còn vài người rất nhanh kích hoạt, thời gian trung vị **của nhóm activated** có thể giảm dù **toàn bộ sản phẩm trở nên kém hơn**.

Nếu muốn ước lượng phân phối thời gian đạt activation khi có **right-censoring**, cân nhắc **survival analysis** (Kaplan–Meier, mô hình hazard thích hợp), ghi rõ mốc quan sát và giả định censoring không gây thông tin lệch. Không được tự diễn giải `1-\hat S(7)` là “activation đã đo trọn vẹn của cohort” khi censoring có thông tin hoặc có competing events chưa xử lý.

### 8.2. Activation khác retention và engagement

| Chỉ số | Nội dung | Ví dụ |
|:--|:--|:--|
| **Activation 7 ngày** | Có đạt mốc giá trị đầu tiên trong 7 ngày sau signup? | Có ≥1 `booking_confirmed` hợp lệ trong cửa sổ. |
| **Time to activation** | Mất bao lâu để đạt mốc giá trị? | Giờ/ngày từ signup tới booking đầu tiên. |
| **Retention D7/W1** | Có quay lại/hành vi hợp lệ trong cửa sổ giữ chân đã định? | Sử dụng lại sau signup; phải chốt lịch D7 hay rolling. |
| **Engagement depth** | Mức độ sử dụng hoặc số tương tác trong giai đoạn | Số booking/người, số ngày có hoạt động, thời lượng hợp lệ. |
| **Conversion to paid** | Có chuyển sang trả phí theo điều kiện kinh doanh? | Trial→Paid; không nhất thiết trùng activation. |

Không cộng gộp “số booking” với “số người đã booking”; một người có 10 booking vẫn chỉ đóng **1** vào activation nhị phân.

## 9. Công thức tổng hợp và kiểm tra biên

### 9.1. Công thức cohort đầy đủ

Với cohort đã chín:

\[
\mathrm{AR7}_c=
\frac{
\#\{u\in S_c:
\text{first\_qualifying\_booking\_at}_u
\in[\text{signup\_at}_u,\text{signup\_at}_u+7d)\}
}{
\#\{u\in S_c\}
}.
\]

Tử số là **số tài khoản duy nhất**, không phải **số event**. Với cùng một tài khoản xác nhận ba booking trong bảy ngày, kết quả vẫn là `A_u^{(7)}=1`.

### 9.2. Quy tắc với sự kiện lỗi và sự kiện không hợp lệ

| Tình huống | Quy tắc của bài | Vì sao? |
|:--|:--|:--|
| Hai log cùng `event_id` | Dedup sau khi kiểm xung đột dữ liệu cùng ID | Retry không tạo thêm hành vi. |
| Nhiều booking được xác nhận | Lấy xác nhận hợp lệ đầu tiên trong cửa sổ, gán 1 | KPI theo tài khoản. |
| Event đến **trước `signup_at`** | Không tính activation đúng hạn | Sai thứ tự nghiệp vụ hoặc mapping; cần kiểm tra. |
| Event đúng **`signup_at+7d`** | Không tính theo khoảng `[ , )` | Giữ quy tắc biên ổn định. |
| Event sau bảy ngày | Không tính AR7, có thể dùng AR14/AR30 riêng | Không thay đổi deadline sau khi nhìn dữ liệu. |
| Chỉ có `booking_started` | Không tính | Chưa đạt mốc giá trị đã chốt. |
| Signup xảy ra nhiều lần trong raw log | Chốt tài khoản duy nhất và signup gốc hợp lệ | Không để duplicate làm phình mẫu số. |
| Event booking của tài khoản khác trên máy dùng chung | Không gán chéo dựa trên cookie | Bảo vệ định danh và tử số. |
| Người chưa đủ hạn, chưa có event | Giữ outcome cuối **pending**, không ép 0 | Tránh bias do right-censoring. |
| Tài khoản test/bot được xác định theo quy tắc hợp lệ trước outcome | Loại nhất quán theo kế hoạch | Không chọn lọc nhóm thất bại sau phân tích. |

### 9.3. Khi event có thể bị hủy hoặc sửa

Nếu `booking_confirmed` sau đó bị hủy vì lỗi hệ thống, định nghĩa activation cần chọn rõ: **“đã từng xác nhận”** hay **“có xác nhận hợp lệ sau khi kết thúc thời gian đối soát”**. Hai KPI khác nhau. Bài mặc định sự kiện trong bảng đã được xác minh hợp lệ và không bị thu hồi. Trong sản phẩm thực tế, cần quy định nguồn trạng thái cuối cùng, quy tắc bù trừ/hoàn tác và mốc chốt dữ liệu.

## 10. Python/pandas: tạo đúng bảng cohort và chặn cohort chưa chín

Ví dụ Python sau **tự chứa 20 signup và 16 dòng sự kiện thô**, trong đó có **15 `event_id` duy nhất** vì `e01` bị gửi lặp giống hệt. Các sự kiện bao gồm booking đúng hạn, booking ở ranh giới +7 ngày, booking trễ, booking trước signup và event chưa đủ điều kiện.

Đây là **mã để người học tự chạy**, không phải tuyên bố code đã được thực thi trong lúc viết. Cần `pandas` và `numpy`; dữ liệu được dựng trong bộ nhớ. Timestamp là UTC.

```python
import numpy as np
import pandas as pd

SNAPSHOT = pd.Timestamp("2026-12-15 12:00:00", tz="UTC")
WINDOW = pd.Timedelta(days=7)
INGESTION_GRACE = pd.Timedelta(hours=24)

# 1. Một dòng cho mỗi tài khoản mới hợp lệ.
signup_rows = [
    ("A01", "2026-11-23 09:00"),
    ("A02", "2026-11-24 10:00"),
    ("A03", "2026-11-25 12:00"),
    ("A04", "2026-11-26 14:00"),
    ("A05", "2026-11-29 20:00"),
    ("B01", "2026-11-30 09:00"),
    ("B02", "2026-12-01 10:00"),
    ("B03", "2026-12-03 12:00"),
    ("B04", "2026-12-04 17:00"),
    ("B05", "2026-12-06 08:00"),
    ("C01", "2026-12-07 08:00"),
    ("C02", "2026-12-07 10:00"),
    ("C03", "2026-12-07 18:00"),
    ("C04", "2026-12-08 08:00"),
    ("C05", "2026-12-09 10:00"),
    ("D01", "2026-12-14 08:00"),
    ("D02", "2026-12-14 09:00"),
    ("D03", "2026-12-14 11:00"),
    ("D04", "2026-12-14 14:00"),
    ("D05", "2026-12-15 08:00"),
]
signups = pd.DataFrame(
    signup_rows, columns=["user_id", "signup_at"]
)
signups["signup_at"] = pd.to_datetime(
    signups["signup_at"], utc=True
)
assert len(signups) == 20
assert signups["user_id"].is_unique
assert signups["signup_at"].notna().all()
assert (signups["signup_at"] <= SNAPSHOT).all()

# Tuần bắt đầu vào thứ Hai theo UTC, không theo timezone của máy.
signups["signup_week"] = (
    signups["signup_at"].dt.normalize()
    - pd.to_timedelta(
        signups["signup_at"].dt.weekday, unit="D"
    )
).dt.strftime("%Y-%m-%d")
assert signups["signup_week"].value_counts().sort_index().tolist() == [
    5, 5, 5, 5
]

# 2. Event thô: e01 xuất hiện 2 lần cùng nội dung do retry.
event_rows = [
    ("e01", "A01", "booking_confirmed", "2026-11-23 15:00"),
    ("e01", "A01", "booking_confirmed", "2026-11-23 15:00"),
    ("e02", "A01", "booking_confirmed", "2026-12-01 10:00"),
    ("e03", "A02", "booking_confirmed", "2026-11-30 09:00"),
    ("e04", "A03", "booking_confirmed", "2026-12-02 12:00"),
    ("e05", "A05", "booking_confirmed", "2026-12-07 19:00"),
    ("e06", "B01", "booking_confirmed", "2026-12-02 11:00"),
    ("e07", "B02", "booking_confirmed", "2026-12-06 08:00"),
    ("e08", "B03", "booking_confirmed", "2026-12-05 13:00"),
    ("e09", "B04", "booking_confirmed", "2026-12-12 17:00"),
    ("e10", "B05", "booking_confirmed", "2026-12-05 10:00"),
    ("e11", "C01", "booking_confirmed", "2026-12-11 10:00"),
    ("e12", "C03", "booking_confirmed", "2026-12-10 09:00"),
    ("e13", "D01", "booking_confirmed", "2026-12-14 10:00"),
    ("e14", "C04", "booking_started",   "2026-12-09 08:00"),
    ("e15", "D03", "booking_started",   "2026-12-15 11:00"),
]
events = pd.DataFrame(
    event_rows,
    columns=["event_id", "user_id", "event_name", "event_at"],
)
events["event_at"] = pd.to_datetime(events["event_at"], utc=True)

# Không im lặng gộp event_id nếu thông tin của cùng ID mâu thuẫn.
duplicates = events.loc[
    events.duplicated("event_id", keep=False)
]
if not duplicates.empty:
    per_id_distinct = (
        duplicates.groupby("event_id")[
            ["user_id", "event_name", "event_at"]
        ]
        .nunique(dropna=False)
    )
    assert per_id_distinct.le(1).all().all()

assert len(events) == 16
events = events.drop_duplicates(
    subset=["event_id"], keep="first"
).copy()
assert len(events) == 15
assert events["event_id"].is_unique
assert events["event_at"].le(SNAPSHOT).all()

# 3. Join event với 1 dòng signup / người, không nhân mẫu số.
ev = events.merge(
    signups[["user_id", "signup_at"]],
    on="user_id", how="left", validate="many_to_one",
)
assert ev["signup_at"].notna().all()  # Không có event của ID lạ.
is_booking = ev["event_name"].eq("booking_confirmed")
in_time_window = (
    ev["event_at"].ge(ev["signup_at"])
    & ev["event_at"].lt(ev["signup_at"] + WINDOW)
    & ev["event_at"].le(SNAPSHOT)
)
qualifying = ev.loc[is_booking & in_time_window].copy()

# 13 event booking_confirmed duy nhất trong log,
# nhưng chỉ 8 event hợp lệ về thời gian.
assert int(is_booking.sum()) == 13
assert len(qualifying) == 8
assert qualifying["user_id"].nunique() == 8

# 4. Tìm lần activation hợp lệ đầu tiên, không đếm lặp booking.
first_valid = qualifying.groupby("user_id")["event_at"].min()
signups["first_activation_at"] = (
    signups["user_id"].map(first_valid)
)
signups["observed_activated"] = (
    signups["first_activation_at"].notna()
)

# 5. Maturity: đúng 7×24h + 24h grace trước SNAPSHOT.
signups["matured_at"] = (
    signups["signup_at"] + WINDOW + INGESTION_GRACE
)
signups["matured"] = signups["matured_at"].le(SNAPSHOT)

# Kết quả cuối của user:
# NaN nếu chưa đủ hạn, kể cả khi đã thấy event (mức cohort chưa chín).
signups["activation_7d_final"] = np.where(
    signups["matured"],
    signups["observed_activated"].astype(int),
    np.nan,
)
signups["matured_activated"] = (
    signups["matured"] & signups["observed_activated"]
).astype(int)

assert int(signups["matured"].sum()) == 12
assert int(signups["observed_activated"].sum()) == 8
assert int(signups["matured_activated"].sum()) == 6
assert signups.loc[
    signups["user_id"].eq("A03"), "observed_activated"
].eq(False).all()
assert signups.loc[
    signups["user_id"].eq("B05"), "observed_activated"
].eq(False).all()

# 6. Tổng hợp cohort. Chỉ hiển thị AR7 FINAL khi tất cả signup đã chín.
cohorts = (
    signups.groupby("signup_week", sort=True)
    .agg(
        signups=("user_id", "nunique"),
        matured=("matured", "sum"),
        activated_observed=("observed_activated", "sum"),
        activated_matured=("matured_activated", "sum"),
    )
)
cohorts["status"] = np.select(
    [
        cohorts["matured"].eq(cohorts["signups"]),
        cohorts["matured"].eq(0),
    ],
    ["FINAL", "PENDING"],
    default="PRELIMINARY",
)
cohorts["rate_matured_subset"] = np.where(
    cohorts["matured"].gt(0),
    cohorts["activated_matured"] / cohorts["matured"].replace(0, np.nan),
    np.nan,
)
cohorts["activation_7d_final_rate"] = np.where(
    cohorts["status"].eq("FINAL"),
    cohorts["activated_matured"] / cohorts["signups"],
    np.nan,
)

assert cohorts["signups"].tolist() == [5, 5, 5, 5]
assert cohorts["matured"].tolist() == [5, 5, 2, 0]
assert cohorts["activated_observed"].tolist() == [2, 3, 2, 1]
assert cohorts["activated_matured"].tolist() == [2, 3, 1, 0]
assert cohorts["status"].tolist() == [
    "FINAL", "FINAL", "PRELIMINARY", "PENDING"
]
assert np.isclose(
    cohorts.loc["2026-11-23", "activation_7d_final_rate"], 0.40
)
assert np.isclose(
    cohorts.loc["2026-11-30", "activation_7d_final_rate"], 0.60
)
assert np.isnan(
    cohorts.loc["2026-12-07", "activation_7d_final_rate"]
)
assert np.isnan(
    cohorts.loc["2026-12-14", "activation_7d_final_rate"]
)

# Chỉ dùng để so sánh tại snapshot, KHÔNG báo là AR7 toàn kỳ.
naive_snapshot_fraction = signups["observed_activated"].mean()
matured_subset_fraction = signups.loc[
    signups["matured"], "observed_activated"
].mean()
assert np.isclose(naive_snapshot_fraction, 8/20)
assert np.isclose(matured_subset_fraction, 6/12)

print("Snapshot UTC:", SNAPSHOT)
print("Bảng cohort:\n", cohorts)
print("Observed / all signups:", naive_snapshot_fraction)
print("Activated / matured subset:", matured_subset_fraction)
```

### 10.1. Điều code minh họa đúng và chưa bao quát

**Đúng trong giả định bài:** một dòng mỗi signup, event ID được dedupe, phân nhóm theo tuần UTC, xác định milestone và giới hạn 7×24h, kiểm tra sự kiện đúng bằng deadline, chốt outcome theo maturity + grace, **không xuất tỷ lệ cuối cùng cho cohort còn pending**.

**Chưa phải pipeline production:** bảng nguồn thật cần có `ingested_at`, nguồn xác thực booking hợp lệ, kiểm tra user bị xóa/merge account, completeness theo watermark, chính sách hủy booking, multi-tenant ID, timezone theo hợp đồng và quyền riêng tư. Trong một hệ thống thật, `matured_at <= SNAPSHOT` là **điều kiện thời gian cần**, nhưng **không tự chứng minh** pipeline đã nhận đủ dữ liệu đúng hạn.

**Quan trọng:** `np.where(..., np.nan)` trong ví dụ dùng để giữ nhãn cuối “chưa xác định” cho người chưa đủ hạn. Dữ liệu `observed_activated` vẫn giữ **1** nếu đã quan sát thành công sớm; nó không đồng nhất với `activation_7d_final`.

## 11. SQL: bảo vệ mẫu số từ bảng đăng ký trước khi nối event

Đây là **SQL minh họa theo cú pháp PostgreSQL**; tên bảng và tham số giả định. Trong thực tế phải kiểm định `signups` là một dòng duy nhất cho mỗi tài khoản thuộc cohort cần phân tích, và `booking_confirmed` có nguồn/định nghĩa hợp lệ. Không tự áp dụng nguyên văn cho một engine khác mà không kiểm tra hàm thời gian và timestamp.

```sql
-- :snapshot_utc là tham số TIMESTAMPTZ do pipeline cấp,
-- ví dụ '2026-12-15 12:00:00+00'.
-- Nguồn signups phải có một signup gốc hợp lệ / user_id.
WITH canonical_signups AS (
    SELECT
        user_id,
        signup_at
    FROM valid_user_signups
    WHERE signup_at <= :snapshot_utc
),
deduped_events AS (
    SELECT event_id, user_id, event_name, event_at
    FROM (
        SELECT
            e.event_id, e.user_id, e.event_name, e.event_at,
            ROW_NUMBER() OVER (
                PARTITION BY e.event_id
                ORDER BY e.ingested_at ASC, e.event_id
            ) AS rn
        FROM valid_product_events e
        WHERE e.event_at <= :snapshot_utc
    ) x
    WHERE rn = 1
),
per_user AS (
    SELECT
        s.user_id,
        DATE_TRUNC(
            'week', s.signup_at AT TIME ZONE 'UTC'
        )::date AS signup_week_utc,
        (
            s.signup_at
            + INTERVAL '7 days'
            + INTERVAL '24 hours'
        ) <= :snapshot_utc AS matured,
        EXISTS (
            SELECT 1
            FROM deduped_events e
            WHERE e.user_id = s.user_id
              AND e.event_name = 'booking_confirmed'
              AND e.event_at >= s.signup_at
              AND e.event_at < s.signup_at + INTERVAL '7 days'
        ) AS activated_observed
    FROM canonical_signups s
)
SELECT
    signup_week_utc,
    COUNT(*) AS signup_users,
    COUNT(*) FILTER (WHERE matured) AS matured_users,
    COUNT(*) FILTER (WHERE activated_observed) AS observed_activated_users,
    COUNT(*) FILTER (
        WHERE matured AND activated_observed
    ) AS matured_activated_users,
    CASE
        WHEN BOOL_AND(matured) THEN
            COUNT(*) FILTER (WHERE activated_observed)::numeric
            / NULLIF(COUNT(*), 0)
        ELSE NULL
    END AS activation_7d_final_rate
FROM per_user
GROUP BY signup_week_utc
ORDER BY signup_week_utc;
```

### 11.1. Vì sao không dùng `INNER JOIN` rồi `COUNT(*)`?

Một câu SQL sai thường:

```sql
-- PHẢN VÍ DỤ: mẫu số bị thu nhỏ và số event có thể đếm trùng.
SELECT DATE_TRUNC('week', s.signup_at) AS signup_week,
       COUNT(*) AS "users",
       COUNT(e.event_id) AS "activated"
FROM valid_user_signups s
JOIN valid_product_events e ON e.user_id = s.user_id
WHERE e.event_name = 'booking_confirmed'
GROUP BY 1;
```

Vì `INNER JOIN` với bảng event chỉ giữ người có event, những người **không kích hoạt** biến mất. Với nhiều booking/event một người, `COUNT(*)` cũng **không phải số tài khoản đăng ký**.

Cách đúng là **giữ tập signup làm mẫu số**, lấy `EXISTS`/`MIN(event_at)` hoặc tiền tổng hợp về **một dòng mỗi tài khoản** rồi mới tính cohort. Nếu dùng `LEFT JOIN`, nhớ đặt các điều kiện booking ở `ON` hoặc trong `CASE` thích hợp; đặt trong `WHERE` có thể vô tình biến `LEFT JOIN` thành `INNER JOIN`.

### 11.2. Lưu ý về tính đầy đủ của nguồn

`deduped_events` ở đây ưu tiên sự kiện có `ingested_at` sớm nhất khi cùng `event_id`. Trong sản xuất phải **kiểm tra các dòng cùng ID có mâu thuẫn** và có chính sách sửa sự kiện/version, không chọn một dòng chỉ vì SQL chạy được.

Tương tự, `canonical_signups` giả định upstream đã làm sạch đúng. Nếu có nhiều dòng đăng ký cho một `user_id`, cần chọn mốc đăng ký gốc theo quy tắc nghiệp vụ **trước khi nhìn activation**. Nếu gộp/tách tài khoản sau đăng ký, phải chốt cách xử lý để không thay đổi mẫu số tùy tiện.

## 12. R cơ bản: tính cohort với ranh giới và thời hạn

Đoạn `base R` tái tạo **cùng 20 signup, 16 dòng event thô**. Nó đối chiếu kết quả `5/5/2/0` người đã chín và `2/3/2/1` activation đã quan sát theo cohort. **Mã được trình bày để học viên tự chạy, chưa thực thi trong lúc viết bài.**

```r
signup_id <- c(
  paste0("A0", 1:5),
  paste0("B0", 1:5),
  paste0("C0", 1:5),
  paste0("D0", 1:5)
)
signup_text <- c(
  "2026-11-23 09:00","2026-11-24 10:00",
  "2026-11-25 12:00","2026-11-26 14:00",
  "2026-11-29 20:00","2026-11-30 09:00",
  "2026-12-01 10:00","2026-12-03 12:00",
  "2026-12-04 17:00","2026-12-06 08:00",
  "2026-12-07 08:00","2026-12-07 10:00",
  "2026-12-07 18:00","2026-12-08 08:00",
  "2026-12-09 10:00","2026-12-14 08:00",
  "2026-12-14 09:00","2026-12-14 11:00",
  "2026-12-14 14:00","2026-12-15 08:00"
)
users <- data.frame(
  user_id = signup_id,
  signup_at = as.POSIXct(
    signup_text, format="%Y-%m-%d %H:%M", tz="UTC"
  ),
  stringsAsFactors=FALSE
)
snapshot <- as.POSIXct(
  "2026-12-15 12:00", format="%Y-%m-%d %H:%M", tz="UTC"
)

event_id <- c(
  "e01","e01","e02","e03","e04","e05",
  "e06","e07","e08","e09","e10","e11",
  "e12","e13","e14","e15"
)
event_user <- c(
  "A01","A01","A01","A02","A03","A05",
  "B01","B02","B03","B04","B05","C01",
  "C03","D01","C04","D03"
)
event_time <- c(
  "2026-11-23 15:00","2026-11-23 15:00",
  "2026-12-01 10:00","2026-11-30 09:00",
  "2026-12-02 12:00","2026-12-07 19:00",
  "2026-12-02 11:00","2026-12-06 08:00",
  "2026-12-05 13:00","2026-12-12 17:00",
  "2026-12-05 10:00","2026-12-11 10:00",
  "2026-12-10 09:00","2026-12-14 10:00",
  "2026-12-09 08:00","2026-12-15 11:00"
)
events <- data.frame(
  event_id=event_id,
  user_id=event_user,
  event_name=c(
    rep("booking_confirmed", 14),
    "booking_started","booking_started"
  ),
  event_at=as.POSIXct(
    event_time, format="%Y-%m-%d %H:%M", tz="UTC"
  ),
  stringsAsFactors=FALSE
)

stopifnot(
  nrow(users)==20, !anyDuplicated(users$user_id),
  nrow(events)==16,
  length(unique(events$event_id))==15
)

# Kiểm tra duplicate event_id của ví dụ là cùng nội dung.
same_e01 <- events[events$event_id == "e01", ]
stopifnot(
  nrow(same_e01)==2,
  length(unique(same_e01$user_id))==1,
  length(unique(same_e01$event_name))==1,
  length(unique(same_e01$event_at))==1
)
events <- events[!duplicated(events$event_id), ]
stopifnot(nrow(events)==15)

# Tuần UTC: POSIXlt$wday = 0 cho Chủ nhật.
wday <- as.POSIXlt(users$signup_at, tz="UTC")$wday
days_from_monday <- (wday + 6) %% 7
users$signup_week <- as.character(
  as.Date(users$signup_at, tz="UTC") - days_from_monday
)

users$matured <- (
  users$signup_at + 7*24*3600 + 24*3600 <= snapshot
)
users$observed_activated <- FALSE
users$first_activation_at <- as.POSIXct(
  rep(NA_real_, nrow(users)),
  origin="1970-01-01", tz="UTC"
)

for (i in seq_len(nrow(users))) {
  candidate <- which(
    events$user_id == users$user_id[i] &
    events$event_name == "booking_confirmed" &
    events$event_at >= users$signup_at[i] &
    events$event_at < users$signup_at[i] + 7*24*3600 &
    events$event_at <= snapshot
  )
  if (length(candidate) > 0) {
    first <- min(events$event_at[candidate])
    users$first_activation_at[i] <- first
    users$observed_activated[i] <- TRUE
  }
}
users$matured_activated <- (
  users$matured & users$observed_activated
)

cohorts <- do.call(rbind, lapply(
  split(users, users$signup_week), function(z) {
    n <- nrow(z)
    mature <- sum(z$matured)
    a <- sum(z$observed_activated)
    am <- sum(z$matured_activated)
    status <- if (mature==n) {
      "FINAL"
    } else if (mature==0) {
      "PENDING"
    } else {
      "PRELIMINARY"
    }
    data.frame(
      signups=n, matured=mature,
      activated_observed=a,
      activated_matured=am,
      status=status,
      activation_7d_final_rate=if (status=="FINAL") am/n else NA_real_
    )
  }
))

stopifnot(
  identical(cohorts$signups, c(5L,5L,5L,5L)),
  identical(cohorts$matured, c(5L,5L,2L,0L)),
  identical(cohorts$activated_observed, c(2L,3L,2L,1L)),
  identical(cohorts$activated_matured, c(2L,3L,1L,0L)),
  abs(cohorts$activation_7d_final_rate[1]-0.4) < 1e-12,
  abs(cohorts$activation_7d_final_rate[2]-0.6) < 1e-12,
  is.na(cohorts$activation_7d_final_rate[3]),
  is.na(cohorts$activation_7d_final_rate[4]),
  sum(users$observed_activated)==8,
  sum(users$matured)==12,
  sum(users$matured_activated)==6
)
print(cohorts)
```

### 12.1. Một số lưu ý về R và SQL

- `Date` và `POSIXct` khác nhau: dùng `as.Date(signup_at)` để lập cohort tuần, nhưng **giữ `POSIXct` có giờ/phút** để tính cửa sổ 7×24h.
- Ví dụ cộng `7*24*3600` giây theo UTC để giữ rõ **168 giờ liên tục**. Nếu dùng “7 ngày lịch” trên một múi giờ có chuyển giờ mùa hè, kết quả có thể khác khi vượt ngày DST.
- `first_activation_at` thiếu (`NA`) **không tự là thất bại cuối cùng**. Cần xem `matured`.
- SQL `DATE_TRUNC('week')`, `TIMESTAMP WITH TIME ZONE` và cách định nghĩa ngày/tuần có thể khác theo engine; phải **kiểm tra bằng case biên** trước sản xuất.

## 13. Khi so sánh cohort và phân khúc, tránh kết luận quá mức

### 13.1. Cohort mới có thể khác về chất lượng nguồn đăng ký

Giả sử trong một tháng nhóm marketing tăng quảng cáo trả phí. Cohort mới có thể chứa tỷ trọng người “tò mò đăng ký” cao hơn, chưa sẵn sàng xác nhận lịch. Khi đó tỷ lệ activation có thể thay đổi vì:

- Nguồn thu hút khách hàng hoặc thông điệp quảng cáo;
- Loại thiết bị, khu vực, gói sản phẩm, chiến dịch;
- Khác biệt mức độ sử dụng theo ngày trong tuần;
- Thay đổi trải nghiệm onboarding, chính sách, giá;
- Lỗi tracking, thay đổi cách xác nhận booking.

So `60\%` của cohort 30/11 với `40\%` của 23/11 **không tự chứng minh onboarding mới tạo cải thiện +20 pp**. Nếu cần biết thay đổi sản phẩm **gây ra** bao nhiêu, nên lập A/B test có randomization, eligibility và thời hạn outcome đồng nhất, tính SE/CI phù hợp.

### 13.2. Khi gộp Organic và Paid

Với mỗi cohort đã hoàn tất, nếu phân tích hai kênh `signup_channel`:

\[
\mathrm{AR7}_{c,k}
=\frac{\text{số account activated đúng hạn của cohort }c,\text{ kênh }k}
{\text{số account signup hợp lệ cohort }c,\text{ kênh }k}.
\]

**Tỷ lệ tổng của cohort** phải là **tổng tử số chia tổng mẫu số**, không phải trung bình giản đơn của tỷ lệ Organic và Paid nếu hai kênh có số signup khác nhau.

Đặc biệt, nếu tỷ trọng Organic/Paid thay đổi theo tuần, chênh lệch toàn cohort có thể bị chi phối bởi **cơ cấu kênh** thay vì thay đổi trong từng kênh. Khi cần, báo **tỷ lệ theo kênh** và tỷ lệ **chuẩn hóa theo cơ cấu tham chiếu** đã chốt; không dùng chuẩn hóa như cách “tô đẹp” kết quả.

### 13.3. Khoảng bất định

Với mẫu rất nhỏ, một thay đổi **một tài khoản** từ không kích hoạt thành kích hoạt có thể làm tỷ lệ từ `2/5=40\%` thành `3/5=60\%` — tăng **20 pp** chỉ vì một account. Khi báo trước lãnh đạo, nên:

- Cho thấy **số lượng thực tế** kèm tỷ lệ;
- Thêm khoảng tin cậy cho tỷ lệ (ví dụ **Wilson interval**), hoặc mô hình phù hợp cho dữ liệu/proportion;
- Phân biệt **độ bất định lấy mẫu** với lỗi tracking/censoring;
- Không đọc một điểm tỷ lệ duy nhất như “sự thật chính xác về tất cả người dùng tương lai”.

Nếu cohort được quan sát hoàn toàn như một tổng thể vận hành trong kỳ, CI có thể vẫn hữu ích khi suy rộng sang **dòng tài khoản tương lai** hoặc quá trình tạo ra cohort, nhưng phải nói rõ quần thể suy luận và giả định. CI không tự giải quyết thiếu theo dõi.

## 14. Bảng dashboard khuyến nghị

Một dashboard tốt không ép mọi điểm vào cùng một đường “activation 7 ngày”:

| Cột | Ý nghĩa | Đề xuất hiển thị |
|:--|:--|:--|
| `signup_week_utc` | Tuần signup bắt đầu thứ Hai | Nhãn tuần có múi giờ. |
| `signup_users` | Số tài khoản mới hợp lệ, duy nhất | Luôn đi kèm tỷ lệ. |
| `matured_users` | Số account đã qua hạn 7d + grace | Mô tả độ bao phủ dữ liệu. |
| `maturity_coverage` | `matured_users/signup_users` | Nhận biết cohort mới. |
| `activated_observed` | Đã thấy activation đúng hạn tính tới snapshot | Không mặc định là final rate. |
| `activated_matured` | Trong người đã đủ hạn, có activation đúng hạn | Dùng đối soát. |
| `activation_7d_final_rate` | Tỷ lệ cuối cùng nếu mọi người đã chín | **NULL** nếu không FINAL. |
| `status` | FINAL, PRELIMINARY, PENDING, DATA_ISSUE | Luôn hiển thị. |
| `snapshot_at` / `watermark_at` | Mốc thời gian báo cáo và độ hoàn tất nguồn | Cho phép tái kiểm toán/backfill. |
| `metric_version` | Định nghĩa milestone và deadline | Tránh trộn series khác quy tắc. |

Trong biểu đồ đường theo tuần:

- Vẽ đường tỷ lệ **chỉ cho cohort FINAL**;
- Cohort PRELIMINARY/PENDING đặt **khoảng trống** hoặc nhãn “Chưa đủ dữ liệu”;
- Có thể bổ sung cột **maturity coverage** bên dưới để nhóm sản phẩm biết khi nào kỳ mới được báo;
- Tránh gán 0% cho giá trị `NULL` vì hệ thống vẽ chart có thể hiểu là một điểm thật.

### 14.1. Có nên dùng tỷ lệ dự báo cho cohort chưa chín?

Có thể dự báo AR7 của cohort mới bằng **mô hình thời gian tới activation**, mô hình phân khúc hoặc đường cong tích lũy từ các cohort cũ. Nhưng đó là **forecast/nowcast**, không phải chỉ số đo đã hoàn tất.

Nếu có dự báo, cần:

1. Đánh nhãn **dự báo** riêng, không nối liền vô hình với series quan sát FINAL;
2. Báo khoảng bất định và giả định model;
3. Backtest theo lịch snapshot để phát hiện bias;
4. Xử lý thay đổi acquisition mix/seasonality;
5. Không dùng dữ liệu tương lai đã biết để đánh giá mô hình giả lập tại thời điểm quá khứ.

Không cần làm forecast khi mục tiêu chỉ là một báo cáo cohort đơn giản; hiển thị **PENDING** đúng nghĩa thường tốt hơn một con số suy đoán giả chính xác.

## 15. Những lỗi thường gặp và quy trình kiểm tra

| Lỗi | Tác hại | Hành động phù hợp |
|:--|:--|:--|
| Dùng ngày cuối tuần cohort làm deadline cho mọi người | Người đăng ký Chủ nhật bị thiếu thời gian | Tính `signup_at+7×24h` **theo từng account**. |
| Tính `booking_started` như `booking_confirmed` | Tăng ảo activation | Chốt milestone đủ giá trị và nguồn event. |
| Dùng `COUNT(event_id)` làm tử số | Một người nhiều booking tăng ảo KPI | Lấy tài khoản duy nhất có ≥1 event hợp lệ. |
| Dùng `INNER JOIN` giữa signup và event | Người không activate biến mất khỏi mẫu số | Giữ signup làm tập gốc; `LEFT JOIN`/`EXISTS`. |
| Gộp tỷ lệ tuần bằng trung bình đơn giản | Sai khi các tuần khác kích thước | Tổng activated / tổng signup đúng quần thể. |
| Dùng cohort tháng 12 chưa đủ D7 làm điểm 0% | Tạo ảo giác sụt giảm | `NULL` final rate, báo status và maturity. |
| Đếm sự kiện trước signup | Gán nhầm lịch sử cũ hoặc mapping sai | Kiểm timestamp và account liên kết. |
| Tính event đúng bằng `t+7d` nhưng quy tắc yêu cầu `<` | KPI không nhất quán ở ranh giới | Test timestamp biên và chốt dấu toán tử. |
| Không tính độ trễ nạp event | Có thể đóng outcome quá sớm | Dùng watermark/ingestion grace theo dữ liệu thật. |
| Lấy signup ngày cũ nhưng event còn lỗi pipeline | Tưởng đủ maturity nhưng thiếu kết quả | Kiểm completeness theo nguồn, dashboard DATA_ISSUE. |
| Dùng cookie/thiết bị làm một account | Gộp nhầm người trên máy dùng chung | Chọn account ID đã xác thực, tách identity rule. |
| Thay mốc activation giữa các tuần mà không version | Xu hướng không thể so sánh | Lưu `metric_version` và tái tính lịch sử thích hợp. |
| Chỉ giữ người có event tracking đầy đủ | Có thể selection bias | Điều tra missing theo nhóm, không lọc tùy tiện. |
| Lấy tỷ lệ một cohort làm bằng chứng nhân quả | Seasonality/acquisition mix có thể thay đổi | Thiết kế A/B/đối chứng khi cần kết luận nhân quả. |
| Báo tỷ lệ 60% của 3/5 như xu hướng chắc chắn | Độ bất định cao | Báo count, CI/độ nhạy, tích lũy thêm cohort. |
| Tính retention D7 bằng activation D7 | Hai hành vi và thời hạn khác nhau | Định nghĩa riêng retention và activation. |

**Quy trình thực hành 10 bước:**

1. Chốt **giá trị đầu tiên** cần đo bằng event/điều kiện nghiệp vụ rõ ràng.
2. Chốt **mốc signup gốc**, tài khoản đủ điều kiện và quy tắc loại trùng.
3. Chốt **đơn vị thời gian**, timezone và khoảng `[signup, signup+7d)`.
4. Dùng **event-time** của booking, không thay bằng ingestion-time.
5. Dedupe sự kiện; kiểm event hợp lệ, tài khoản đúng, timestamp trước/ngoài hạn.
6. Tạo **một dòng mỗi tài khoản**, xác định lần activation đầu đúng hạn.
7. Tính **maturity theo từng signup + deadline + watermark/grace**, không theo ngày bắt đầu cohort.
8. Tổng hợp theo cohort và gắn status; **ẩn final rate** nếu chưa chín.
9. Kiểm đối soát người, số event, tử số/mẫu số, nguồn trễ, phân khúc và độ bất định.
10. Phát hành dashboard có **định nghĩa, snapshot, watermark, phiên bản metric và những giới hạn suy luận**.

## 16. Bài tập tự kiểm tra

**Tình huống độc lập với bộ 20 tài khoản:** một ứng dụng đặt lịch khác có **12 tài khoản** từ ba cohort (4 mỗi cohort). Mốc activation là `booking_confirmed` đầu tiên trong **7×24 giờ từ signup**, khoảng `[t_0,t_0+7d)`. Snapshot là **15/12/2026 12:00 UTC**, grace nạp sự kiện **24 giờ** như quy tắc bài. Tất cả event trong bảng giả định đã ghi nhận theo timestamp UTC và hợp lệ; dấu “—” nghĩa là chưa quan sát được.

| Tài khoản | `signup_at` UTC | `booking_confirmed_at` UTC |
|:--|:--|:--|
| P01 | **30/11 09:00** | **02/12 10:00** |
| P02 | **01/12 09:00** | **08/12 09:00** (đúng +7d) |
| P03 | **02/12 09:00** | — |
| P04 | **06/12 09:00** | **07/12 10:00** |
| Q01 | **07/12 07:00** | **11/12 08:00** |
| Q02 | **07/12 11:00** | — |
| Q03 | **07/12 18:00** | **09/12 09:00** |
| Q04 | **09/12 09:00** | — |
| R01 | **14/12 08:00** | **14/12 12:00** |
| R02 | **14/12 09:00** | — |
| R03 | **14/12 10:00** | — |
| R04 | **15/12 08:00** | — |

**Yêu cầu — tự làm trước khi xem đáp án:**

1. Xác định tuần signup (thứ Hai theo UTC) của P, Q, R.
2. Mỗi cohort có bao nhiêu signup? Những sự kiện nào **đúng hạn**? Tại sao sự kiện của P02 không tính?
3. Người nào đã chín dữ liệu theo `signup_at+8d≤snapshot`? Tính số người đã chín trong từng cohort.
4. Tính số người đã kích hoạt **quan sát được**, số đã kích hoạt **trong nhóm đã chín**, và status của từng cohort.
5. Cohort nào được báo **AR7 FINAL**? Tỷ lệ là bao nhiêu? Vì sao không báo AR7=50% cho cohort Q dù đã thấy 2/4 người đặt lịch?
6. Tính tỷ lệ quan sát ngây thơ `observed activated / all current signups` và tỷ lệ trong mẫu **đã chín**. Chúng có trả lời cùng câu hỏi không?
7. Nếu có một event `booking_confirmed` của R02 lúc **22/12 08:00** trong tương lai so với snapshot, có được dùng để chốt kết quả vào **15/12** không? Còn khi lập báo cáo mới sau 23/12 thì cần làm gì?
8. Nêu ít nhất ba kiểm tra chất lượng để bảo vệ KPI này.

### 16.1. Đáp án tự đối chiếu

**1. Cohort tuần UTC:** P → **2026-11-30**, Q → **2026-12-07**, R → **2026-12-14**.

**2. Số signup và sự kiện đúng hạn:**

```text
Mỗi cohort có 4 tài khoản; tổng 12.

P: P01 và P04 activation đúng hạn → 2.
P02: 01/12 09:00 → 08/12 09:00 đúng +7d → LOẠI theo [ , ).
P03: chưa có booking.

Q: Q01 và Q03 activation đúng hạn → 2.
R: R01 activation đúng hạn đã quan sát → 1.
```

**3. Maturity:** snapshot 15/12 12:00, yêu cầu `signup+8 ngày≤snapshot`.

```text
P01..P04: đều đã qua signup+8d → 4 mature.

Q01: 07/12 07:00 + 8d = 15/12 07:00 → mature.
Q02: 07/12 11:00 + 8d = 15/12 11:00 → mature.
Q03: 07/12 18:00 + 8d = 15/12 18:00 → chưa mature.
Q04: 09/12 09:00 + 8d = 17/12 09:00 → chưa mature.
→ Q: 2 mature.

R01..R04: chưa mature → 0 mature.
Tổng người mature = 4+2+0 = 6.
```

**4–5. Bảng cohort:**

| Cohort | Signup | Matured | Activated observed | Activated trong matured | Status | AR7 cuối |
|:--|--:|--:|--:|--:|:--|--:|
| **30/11** | **4** | **4** | **2** | **2** | **FINAL** | **2/4=50%** |
| **07/12** | **4** | **2** | **2** | **1** | **PRELIMINARY** | **Chưa có** |
| **14/12** | **4** | **0** | **1** | **0** | **PENDING** | **Chưa có** |

Q có **2/4** activation đã quan sát và **1/2** trong người mature. Nhưng Q03 và Q04 chưa hết thời gian hoàn thành (Q03 đã thành công, Q04 vẫn có thể thành công); nhóm người mature không nhất thiết đại diện cả cohort, và cohort **chưa có tỷ lệ cuối**.

**6. Hai mẫu số khác nhau:**

```text
Observed activated toàn bảng = 2 + 2 + 1 = 5.
Signup toàn bảng = 12.
Observed/current fraction = 5/12 ≈ 41,67%.

Activated among matured = 2 + 1 = 3.
Matured users = 4 + 2 = 6.
Matured subset fraction = 3/6 = 50%.
```

**41,67% không phải AR7 toàn kỳ cuối cùng**. `50%` của những người matured là tỷ lệ trong một quần thể **đã chín**, không phải tỷ lệ cuối của ba cohort. Cohort duy nhất có thể đóng AR7 là **30/11 với 50%**.

**7. Sự kiện tương lai:** ngày 15/12 không thể dùng event xảy ra 22/12 để tính KPI **as-of 15/12**. Khi tạo báo cáo mới, phải đối chiếu **mốc deadline của R02**: signup 14/12 09:00, hạn là **21/12 09:00**; event 22/12 08:00 **quá hạn**, nên không tính AR7 của R02 dù có thể tính cho metric có cửa sổ dài hơn. Cần đảm bảo cohort đủ maturity và dữ liệu booking đã nạp hoàn tất trước khi báo FINAL.

**8. Ba kiểm tra tối thiểu:** khóa tài khoản signup duy nhất, event ID không lặp/mapping đúng account, booking hợp lệ sau signup và trước `signup+7d`, timezone UTC, maturity/watermark theo account, phát hiện sự kiện đến muộn và phân biệt booking started với confirmed.

### 16.2. Python ngắn để tự đối chiếu bài tập

```python
import pandas as pd

rows = [
    ("P01", "2026-11-30 09:00", "2026-12-02 10:00"),
    ("P02", "2026-12-01 09:00", "2026-12-08 09:00"),
    ("P03", "2026-12-02 09:00", None),
    ("P04", "2026-12-06 09:00", "2026-12-07 10:00"),
    ("Q01", "2026-12-07 07:00", "2026-12-11 08:00"),
    ("Q02", "2026-12-07 11:00", None),
    ("Q03", "2026-12-07 18:00", "2026-12-09 09:00"),
    ("Q04", "2026-12-09 09:00", None),
    ("R01", "2026-12-14 08:00", "2026-12-14 12:00"),
    ("R02", "2026-12-14 09:00", None),
    ("R03", "2026-12-14 10:00", None),
    ("R04", "2026-12-15 08:00", None),
]
df = pd.DataFrame(
    rows, columns=["user_id", "signup_at", "booking_confirmed_at"]
)
df["signup_at"] = pd.to_datetime(df["signup_at"], utc=True)
df["booking_confirmed_at"] = pd.to_datetime(
    df["booking_confirmed_at"], utc=True
)
snapshot = pd.Timestamp("2026-12-15 12:00", tz="UTC")

assert df["user_id"].is_unique
df["week"] = (
    df["signup_at"].dt.normalize()
    - pd.to_timedelta(df["signup_at"].dt.weekday, unit="D")
).dt.strftime("%Y-%m-%d")
df["matured"] = (
    df["signup_at"] + pd.Timedelta(days=8) <= snapshot
)
df["activated_observed"] = (
    df["booking_confirmed_at"].notna()
    & df["booking_confirmed_at"].ge(df["signup_at"])
    & df["booking_confirmed_at"].lt(
        df["signup_at"] + pd.Timedelta(days=7)
    )
    & df["booking_confirmed_at"].le(snapshot)
)
df["activated_matured"] = (
    df["matured"] & df["activated_observed"]
)
cohorts = df.groupby("week").agg(
    signup_users=("user_id", "nunique"),
    matured_users=("matured", "sum"),
    activated_observed=("activated_observed", "sum"),
    activated_matured=("activated_matured", "sum"),
)

assert cohorts["signup_users"].tolist() == [4, 4, 4]
assert cohorts["matured_users"].tolist() == [4, 2, 0]
assert cohorts["activated_observed"].tolist() == [2, 2, 1]
assert cohorts["activated_matured"].tolist() == [2, 1, 0]
assert df["activated_observed"].sum() == 5
assert df["matured"].sum() == 6
print(cohorts)
print("Observed / all:", 5/12)
print("Activated / matured subset:", 3/6)
```

## 17. Checklist trước khi công bố activation theo signup cohort

- [ ] **Activation milestone** được chốt theo hành vi có giá trị, không nhầm `booking_started` với `booking_confirmed`.
- [ ] Đã xác định **đơn vị tài khoản/người** và nguồn `user_id` đáng tin; không dùng cookie/thiết bị làm đại diện người một cách tùy tiện.
- [ ] `signup_at` là mốc đăng ký **gốc hợp lệ**; một tài khoản chỉ tính một lần trong mẫu số đã định.
- [ ] Cohort tuần/tháng có quy ước **múi giờ, đầu tuần và ranh giới ngày** rõ ràng.
- [ ] Cửa sổ **7×24h** hay **7 ngày lịch** đã được phân biệt và chốt trước; dấu `<`/`≤` ở deadline có test.
- [ ] Tử số là **số tài khoản có ≥1 event hợp lệ đúng hạn**, không phải số sự kiện.
- [ ] Đã loại/cảnh báo event **trước signup, quá hạn, sai loại, trùng event_id hoặc mapping sai account**.
- [ ] Đã tính **maturity theo từng tài khoản** bằng `signup_at+deadline+ingestion grace`, kèm kiểm tra watermark nguồn.
- [ ] Kết quả của người **chưa đủ hạn** là pending, không bị ép thành 0 trong chỉ số cuối.
- [ ] Chỉ báo **AR7 FINAL** cho cohort có toàn bộ tài khoản đủ theo dõi và dữ liệu hoàn tất; cohort mới có status rõ.
- [ ] Dashboard có **tử số, mẫu số, matured count, observed count, snapshot, metric version**; không vẽ `NULL` như 0%.
- [ ] Mọi phép gộp/so sánh tỷ lệ dùng **đúng tổng tử số/tổng mẫu số**, không trung bình vô điều kiện các tỷ lệ nhóm khác size.
- [ ] So sánh theo source/channel/plan có **quy tắc phân khúc tại signup**, tránh dùng điều kiện phát sinh sau kết quả.
- [ ] Không kết luận **nhân quả** chỉ từ đường tỷ lệ cohort; nếu cần đánh giá thay đổi onboarding thì dùng thiết kế có đối chứng.
- [ ] Đã xem **cỡ mẫu và độ bất định**, đặc biệt với cohort chỉ vài người.
- [ ] Có chính sách **backfill/điều chỉnh dữ liệu đến muộn, đổi metric version và lưu snapshot** để tái lập.

**Ghi nhớ:** Tỷ lệ kích hoạt theo nhóm đăng ký là **tỷ lệ tài khoản mới đạt một mốc giá trị xác định trong thời hạn tính riêng từ `signup_at`**. Định nghĩa chỉ số phải nêu rõ **milestone, đơn vị, mẫu số, tuần cohort, cửa sổ thời gian và độ hoàn tất dữ liệu**. Cohort chưa đi hết thời hạn **không phải cohort thất bại**: hãy giữ trạng thái PRELIMINARY/PENDING thay vì điền 0% hoặc tự gọi tỷ lệ quan sát là kết quả cuối. Với DATA_ANALYTICS, một báo cáo activation có căn cứ bắt đầu từ dữ liệu đúng, cohort cùng độ chín và cách diễn giải không vượt quá bằng chứng.
