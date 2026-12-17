# Đánh giá ảnh hưởng của cửa sổ sau nhấp và sau xem đến số chuyển đổi

Một chiến dịch quảng cáo cho nền tảng thuê thiết bị có vẻ tạo **24 chuyển đổi được quy gán** khi dùng **7 ngày sau nhấp + 1 ngày sau xem**, nhưng bảng điều khiển lại ghi **28 chuyển đổi được quy gán** nếu mở rộng cửa sổ sau xem thành **7 ngày**. Có phải chiến dịch vừa tạo thêm bốn booking? **Không.** Cùng 30 booking được xác nhận trong cùng dữ liệu có thể được **gắn công cho nhiều điểm chạm hơn** khi thay đổi quy tắc nhìn ngược thời gian. Việc đổi cửa sổ đo **không tự thay đổi hành vi của người dùng**, nên không được báo số quy gán tăng là “hiệu quả marketing tăng”.

Bài **“Đánh giá ảnh hưởng của cửa sổ sau nhấp và sau xem đến số chuyển đổi”** thuộc chương **Quy gán và đánh giá chiến dịch**, học phần **DATA_ANALYTICS**. Học phần chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Bài này hướng dẫn **định nghĩa conversion và touch, so sánh cửa sổ sau nhấp/sau xem, tránh đếm trùng, đánh giá sai lệch theo chiến dịch và phân biệt quy gán với tác động gia tăng**.

**Toàn bộ tên chiến dịch, booking ID, user ID, ngày, chi phí và số liệu dưới đây là dữ liệu mô phỏng để học, không phải dữ liệu, cài đặt attribution hoặc hiệu quả chiến dịch thực tế của Rental App.** Bộ bài thực hành gồm **30 booking xác nhận, 56 điểm chạm gốc**, từ ba kênh giả định `search_ads`, `display_ads`, `social_ads`. Có sáu cấu hình cửa sổ, cùng quy tắc **ưu tiên nhấp trước xem** để số booking được tính tối đa một lần trong bảng quy gán chung.

**Ý chính:** attribution window là một **quy tắc đo credit**; attribution credit **không đồng nghĩa** booking tăng thêm do quảng cáo. Khi thay cấu hình, luôn so **cùng conversion universe, cùng identity, cùng data snapshot, cùng touch eligibility và cùng thuật toán phân xử**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **conversion thực**, **eligible ad touch**, **attributed conversion**, **view-through conversion** và **incremental conversion**.
2. Mô tả cửa sổ **post-click** và **post-view** bằng mốc thời gian chính xác, kể cả biên đúng 1 hoặc 7 ngày.
3. Phân biệt **nhìn ngược từ conversion** với **theo dõi cohort quảng cáo về phía trước** và điều kiện dữ liệu đủ trưởng thành.
4. Tính bằng tay số booking được credit ở các cấu hình `C1_V0`, `C7_V0`, `C1_V1`, `C7_V1`, `C1_V7`, `C7_V7`.
5. Áp dụng quy tắc **click-eligible trước view-eligible; trong cùng loại chọn điểm chạm gần conversion nhất**.
6. Chứng minh vì sao mở rộng lookback có thể tăng tổng booking **được quy gán** nhưng không đổi tổng booking **thực**.
7. Nhận biết trường hợp tăng cửa sổ click làm **booking chuyển credit từ view sang click**, và từ kênh này sang kênh khác.
8. Xác định các conversion **unattributed**, booking mất dấu và conversion bị nhiều nền tảng nhận công trùng.
9. Thiết kế dữ liệu ở grain **một conversion_id**, kiểm trùng event, thời gian, trạng thái booking và identity.
10. Tạo bài thực hành pandas từ raw touch/conversion logs để so độ nhạy theo cấu hình.
11. Phác thảo SQL chọn **last eligible click**, nếu không có thì **last eligible view**, không nhân bản booking.
12. Phân biệt báo cáo **last touch**, **click-priority**, **view-through**, **multi-touch** và self-attribution của nền tảng.
13. Kiểm sai lệch vì **click/view definition, viewability, fraud, consent, cross-device, attribution delay và right censoring**.
14. So số lượng và tỷ trọng quy gán theo kênh, nêu rõ giới hạn của ROAS/CPA theo attribution.
15. Đề xuất một kế hoạch **incrementality holdout/lift study**, phân biệt hiệu quả nhân quả với quy tắc gán công.
16. Viết memo/dashboard nói rõ **điều chỉnh cách đo**, không “tạo thêm chuyển đổi”.

## 2. Ba tầng “chuyển đổi” rất dễ bị lẫn

### 2.1. Conversion là một sự kiện nghiệp vụ, không phải một con số trên dashboard quảng cáo

Trong bài, một conversion hợp lệ là:

- Booking có `conversion_id` duy nhất.
- Trạng thái `confirmed`, do nguồn server đủ thẩm quyền ghi nhận.
- Có `user_id` được phép dùng để nối với touch.
- Có `converted_at` là thời điểm booking được xác nhận.
- Thuộc population, thời gian, nguồn và chính sách dedupe đã chốt.
- Chưa bị loại theo policy hủy/refund/duplicate/order correction nếu KPI yêu cầu.

**30 booking xác nhận** trong ví dụ là **30 conversion thực được phép phân tích**. Chúng **không tăng lên 31** khi mở rộng cửa sổ.

### 2.2. Attributed conversion là booking được một quy tắc cấp credit

Với mô hình **single-credit**, booking B03 có thể:

- **Không được ghi công cho click** nếu click cũ hơn 1 ngày.
- **Được ghi công cho Display view** nếu có view trong 1 ngày và không có eligible click.
- **Được ghi công cho Search click** khi cho phép lookback click 7 ngày.

Booking **vẫn chỉ có một ID và một giá trị nghiệp vụ**. Thay đổi là *người nhận công*, không phải booking được tạo ra thêm.

### 2.3. Incremental conversion là câu hỏi phản thực tế khác

“Bao nhiêu booking được quy gán cho quảng cáo?” khác câu hỏi:

> “Nếu không chạy quảng cáo / không cho nhóm này thấy quảng cáo, sẽ có bao nhiêu booking ít hơn?”

Chênh lệch **do can thiệp thực sự tạo ra** là estimand nhân quả. Click/view attribution **không tự xác định phản thực tế**, vì người đã định đặt thuê có thể chủ động tìm kiếm, nhấp quảng cáo hoặc thấy quảng cáo rồi đặt ngay cả khi không có quảng cáo.

| Tầng | Đơn vị | Có thể biết từ ví dụ? | Không được đánh đồng |
|---|---|---|---|
| **Confirmed bookings** | Conversion IDs từ backend | **30** | Không đồng nghĩa incremental |
| **Attributed bookings** | Conversion IDs có eligible credit theo cấu hình | **8 đến 28** tùy cửa sổ | Không đồng nghĩa thêm booking |
| **View-through bookings** | Conversion được credit cho view vì không có eligible click | **0 đến 19** trong sáu cấu hình | Không chứng minh người đã nhìn/thích quảng cáo |
| **Incremental bookings** | Chênh lệch tiềm năng dưới quảng cáo so với đối chứng | **Không xác định từ dữ liệu này** | Cần experiment/quasi-experiment |

Một bộ attribution có thể **đối soát đúng 100% số học**, nhưng vẫn không trả lời câu hỏi marketing có **gây ra** chuyển đổi.

## 3. Điểm chạm và khái niệm “đủ điều kiện”

Một touch quảng cáo có tối thiểu:

| Trường | Ý nghĩa | Cần kiểm |
|---|---|---|
| `touch_id` | ID của logical exposure/click | Retry có thể gửi lại cùng ID |
| `user_id` | Định danh dùng được để nối conversion | Cross-device, anonymous consent và account linking |
| `touch_type` | `click` hoặc `view` | Không lẫn “all interactions” với outbound click |
| `channel` | search_ads/display_ads/social_ads | Mapping ổn định campaign/channel |
| `occurred_at` | Timestamp touch theo event time | Timezone/clock skew, không lạm dụng received_at |
| `received_at` | Timestamp hệ thống nhận touch | Ingestion lag, offline retry |
| `viewable` | Cờ hợp lệ cho **view** theo contract bài | Served impression chưa chắc viewable |
| `environment` | production/staging | Không trộn test traffic |
| `touch_valid` | QA fraud/permission/filter | Không để invalid view tự nhận credit |

Trong mô phỏng, mọi click production đều được giả định hợp lệ; một **view không được đánh dấu viewable** sẽ bị loại. Đây là **quy tắc đơn giản hóa riêng của bài**, không phải phát biểu rằng tất cả nền tảng dùng cùng tiêu chuẩn viewability hay cookie/identity.

**“View” trong bài** là một quảng cáo được ghi nhận hiển thị **và qua kiểm đủ điều kiện viewable của hợp đồng dữ liệu này**. Nếu chỉ có `impression_served`, không được tự đổi tên thành “người dùng đã nhìn thấy quảng cáo”.

### 3.1. Conversion và touch phải đúng phạm vi identity

Phép nối `user_id` có thể thiếu khi:

- Người dùng nhấp trên mobile nhưng đặt trên desktop.
- Trình duyệt hạn chế cookies; khách chưa đăng nhập khi click.
- User ID thay đổi do merge/split account.
- Consent không cho phép tracking hoặc attribution.
- Conversion xảy ra trên ứng dụng nhưng touch ở browser khác.

**Thiếu match không đồng nghĩa quảng cáo vô tác dụng**; nhưng không được bịa match hoặc cố liên kết danh tính ngoài quyền đã được cấp. Báo **coverage, unknown identity và policy** khi diễn giải unattributed.

## 4. Cửa sổ “sau nhấp” và “sau xem” được tính thế nào?

Một cách phát biểu chính xác là **lookback từ booking**:

- Click tại thời điểm \(t_c\).
- View tại thời điểm \(t_v\).
- Conversion tại \(t_y\).
- Cửa sổ click \(L_c\) ngày.
- Cửa sổ view \(L_v\) ngày.

Touch được xét khi:

\[
0 < t_y-t_{\mathrm{touch}}\le L_{\mathrm{type}}\times24\text{ giờ}.
\]

Nghĩa tương đương:

\[
t_y-L_{\mathrm{type}} \le t_{\mathrm{touch}} < t_y.
\]

Bài chọn **bao gồm đúng biên cũ nhất** (ví dụ đúng 7 ngày) và **loại touch ở cùng hoặc sau thời điểm conversion**. Quy tắc thực tế có thể khác (inclusive/exclusive, calendar days, timezone). Luôn kiểm contract và viết test đúng boundary thay vì đoán từ cụm “7-day click”.

### 4.1. Ví dụ cho booking lúc 12:00 ngày 15/11/2026

| Touch giả định | Khi lookback click=1 ngày | Khi lookback click=7 ngày |
|---|---|---|
| Click 14/11 lúc 12:00 (**đúng 1 ngày**) | **Đủ điều kiện** | Đủ điều kiện |
| Click 13/11 lúc 12:00 (**2 ngày**) | Không | **Đủ điều kiện** |
| Click 08/11 lúc 12:00 (**đúng 7 ngày**) | Không | **Đủ điều kiện** |
| Click 08/11 lúc 11:59 (**7 ngày + 1 phút**) | Không | Không |
| Click 15/11 lúc 12:01 (**sau booking**) | Không | Không |

Cửa sổ view 1/7 ngày hoạt động theo công thức tương tự nhưng trên **view hợp lệ**. Cấu hình `V0` nghĩa là **không gán công cho view** — không có chuyện view 0 ngày.

### 4.2. Không đồng nhất click window và view window

Một click thường là tín hiệu tương tác có chủ đích mạnh hơn một view, nên có những hệ thống dùng **cửa sổ click dài hơn view** và/hoặc ưu tiên click. Nhưng **đó là lựa chọn đo lường**, không phải chân lý về tác động. Một impression được thấy ngay trước booking có thể chỉ là trùng hợp do retargeting vào người vốn sắp mua.

Trong bài, ta **chủ động dùng các cấu hình 1/7 ngày cho cả hai loại** để làm sensitivity analysis; không khẳng định bất kỳ cài đặt nào là mặc định của một nền tảng quảng cáo cụ thể.

### 4.3. Trục thời gian

~~~mermaid
flowchart LR
    A["View hợp lệ\n6 ngày trước booking"] --> B["Click\n2 ngày trước booking"]
    B --> C["View hợp lệ\n3 giờ trước booking"]
    C --> D["Booking confirmed\nconversion_id duy nhất"]
    D --> E["Ingest/settlement\nsnapshot đầy đủ"]
~~~

Với **C7_V1**, click cách 2 ngày đủ điều kiện và được **ưu tiên**, dù view cách 3 giờ gần booking hơn. Với **C1_V1**, click cách 2 ngày không đủ điều kiện, view 3 giờ được credit. Với **C1_V0**, booking không được credit theo mô hình này. **Không có booking mới nào được tạo ra bởi thay đổi quy tắc.**

## 5. Cần khóa mô hình phân xử trước khi so cửa sổ

Bài chọn một chính sách **last eligible click, else last eligible view**:

1. Lọc conversion `confirmed` hợp lệ.
2. Tìm tất cả touch **trước conversion** của cùng người, production, hợp lệ và trong phạm vi chính sách identity.
3. Trong `L_c`: nếu có một hoặc nhiều click hợp lệ, **chọn click gần conversion nhất**.
4. Nếu **không có eligible click**, trong `L_v`: chọn **view hợp lệ gần conversion nhất**.
5. Nếu không có touch đủ điều kiện: gắn `unattributed`.
6. Mỗi `conversion_id` chỉ nhận **một winner**. Tie-break timestamp bằng `touch_id` nếu cần.
7. Lưu cả `touch_type`, `channel`, `touch_id` nhận credit và `attribution_config_id`.

**Ưu tiên click là quyết định chính sách ví dụ**, không phải tiêu chuẩn duy nhất. Nền tảng thực có thể dùng last touch, last paid click, view-through ưu tiên khác, viewable impressions, fractional credit, data-driven models hoặc tự nhận công theo ad-platform logic. **Không so kết quả hai mô hình khác nhau như thể chỉ thay đổi cửa sổ.**

### 5.1. Vì sao “số chuyển đổi sau xem” có thể giảm khi mở rộng click window?

Giả sử booking B03 có:

- Search click cách **1,5 ngày**.
- Display view cách **0,3 ngày**.

Với `C1_V1`: click **quá hạn**, Display view được credit.

Với `C7_V1`: Search click **đủ điều kiện**, vì **click được ưu tiên**, booking chuyển sang **Search click credit**. View-through **giảm một** dù không xóa view, không xóa booking và không giảm xem quảng cáo.

Đây là một trong những lý do **không thể đọc số view-through isolation** nếu không ghi kèm **cửa sổ click và chính sách ưu tiên**.

## 6. Bộ dữ liệu hành trình giả định: 30 conversion, 56 touches

### 6.1. Giả định thống nhất

- `B01` đến `B30` là **30 conversion_id khác nhau**, mỗi conversion thuộc một user riêng trong ví dụ.
- Conversion xảy ra ngày **15/11/2026**, từ 12:00 giờ Việt Nam trở đi, giãn cách vài phút giữa users.
- Mọi touch được mô tả bằng **số ngày trước conversion riêng của chính user**.
- Ký hiệu `S/c/0.2`: `search_ads`, **click**, cách conversion 0,2 ngày.
- `D/v/0.3`: `display_ads`, **view**, cách conversion 0,3 ngày.
- `O/c/2`: `social_ads`, **click**, cách conversion 2 ngày.
- Ký hiệu `!` chỉ view không đủ chuẩn (invalid); `-0.1` nghĩa touch **sau conversion 0,1 ngày** và phải loại.
- Khi có nhiều touch cùng loại, chọn touch **số ngày trước conversion nhỏ nhất** trong các touch đủ điều kiện.
- **Không có tiền, unique reach hoặc ad spend** trong bảng này. Không tự tính CPA/ROAS vì không có spend/revenue.

### 6.2. Bảng hành trình phần 1

| Conversion | Các touch theo thứ tự bất kỳ; số sau dấu “/” là ngày trước conversion | Trường hợp đáng chú ý |
|---|---|---|
| **B01** | S/c/0.2; D/v/0.05 | Click được ưu tiên dù view muộn hơn |
| **B02** | S/c/0.9; O/v/0.1 | Click trong 1 ngày |
| **B03** | S/c/1.5; D/v/0.3 | Mở click 1→7 ngày đổi kênh được credit |
| **B04** | S/c/3; O/v/0.5 | View 1 ngày so với click 7 ngày |
| **B05** | S/c/6; D/v/2 | Click 7 ngày; view chỉ khi V7 |
| **B06** | S/c/7; O/v/6 | Touch đúng biên 7 ngày |
| **B07** | S/c/7.1; D/v/0.1 | Click quá 7 ngày; view 1 ngày |
| **B08** | D/v/0.2 | Chỉ view ngắn hạn |
| **B09** | O/v/0.7 | Chỉ view ngắn hạn |
| **B10** | D/v/1.5 | Chỉ view trong V7 |

### 6.3. Bảng hành trình phần 2

| Conversion | Touches | Trường hợp đáng chú ý |
|---|---|---|
| **B11** | O/v/6.8 | View cũ nhưng nằm trong V7 |
| **B12** | S/c/0.5; O/c/0.1; D/v/0.05 | Chọn **last eligible click O** |
| **B13** | S/c/4; O/c/1.2; D/v/0.2 | C1 gán view; C7 gán last click O |
| **B14** | D/c/0.3; S/c/0.7; O/v/0.02 | Chọn click D dù có view O muộn |
| **B15** | S/c/2; D/c/6; O/v/0.1 | C7 chọn click S; C1_V1 chọn view O |
| **B16** | S/c/−0.1 | Click **sau booking**: không hợp lệ |
| **B17** | D/v/1 | View đúng biên 1 ngày |
| **B18** | O/c/1 | Click đúng biên 1 ngày |
| **B19** | O/c/7 | Click đúng biên 7 ngày |
| **B20** | S/c/8; D/v/8 | Cả hai touch quá 7 ngày |

### 6.4. Bảng hành trình phần 3

| Conversion | Touches | Trường hợp đáng chú ý |
|---|---|---|
| **B21** | S/c/0.01; S/c/0.005 | **Hai click thật**, chọn click gần nhất |
| **B22** | O/v/0.01 **!**; D/v/0.75 | View O không đủ điều kiện; chọn D |
| **B23** | O/v/0.03; D/v/0.2 | View O gần nhất |
| **B24** | S/c/0.5; D/v/0.4; O/v/0.1 | Click S được ưu tiên |
| **B25** | O/c/2.2; S/v/0.4 | C7 gán click O; C1_V1 gán view S |
| **B26** | O/v/0.9; S/c/7.5 | Click quá 7 ngày; view O trong 1 ngày |
| **B27** | S/v/0.5; O/v/0.1 | Chọn view O gần nhất |
| **B28** | D/c/0.1; S/c/0.2 | Chọn click D gần nhất |
| **B29** | O/c/7.1; D/v/6 | Click quá hạn; view trong V7 |
| **B30** | O/v/7 | View đúng biên 7 ngày |

**Đối soát:** 10 conversion đầu có **17 touch**, 10 conversion giữa có **19 touch**, 10 conversion cuối có **20 touch**; tổng **56 touch gốc**. Bài thực hành sẽ thêm **retry deliveries**, một touch staging và conversion canceled/staging để luyện lọc; **không thay đổi 30 booking thật**.

### 6.5. Những quy tắc cố ý có thể thay cách credit

| Booking | C1_V1 | C7_V1 | Điều đã thay đổi |
|---|---|---|---|
| B03 | Display **view** | Search **click** | Click cách 1,5 ngày vừa trở thành eligible |
| B04 | Social **view** | Search **click** | Click 3 ngày đủ điều kiện |
| B05 | Unattributed | Search **click** | Click 6 ngày được bổ sung |
| B06 | Unattributed | Search **click** | Click **đúng 7 ngày** được tính |
| B13 | Display **view** | Social **click** | Last eligible click thắng view |
| B15 | Social **view** | Search **click** | Click 2 ngày thắng view 0,1 ngày |
| B25 | Search **view** | Social **click** | Credit dịch từ Search sang Social |
| B19 | Unattributed | Social **click** | Click **đúng biên** 7 ngày |

**Cảnh báo:** một booking có thể được credit ở cả hai cấu hình nhưng cho **kênh khác nhau**. Vì thế “mở cửa sổ click tăng tổng 3 booking” không có nghĩa chỉ có ba dòng thay đổi; nhiều booking được **phân lại credit** giữa touch types và channels.

## 7. So sánh sáu cấu hình trên cùng 30 booking

### 7.1. Cách đặt tên cấu hình

- `C1_V0`: click 1 ngày, không gán view-through.
- `C7_V0`: click 7 ngày, không gán view-through.
- `C1_V1`: click 1 ngày, view 1 ngày.
- `C7_V1`: click 7 ngày, view 1 ngày.
- `C1_V7`: click 1 ngày, view 7 ngày.
- `C7_V7`: click 7 ngày, view 7 ngày.

Mọi cấu hình dùng **cùng một quy tắc click trước view** và chọn điểm chạm gần nhất trong từng loại.

### 7.2. Bảng kết quả chính

| Cấu hình | Search được credit | Display được credit | Social được credit | Tổng attributed | Trong đó click | Trong đó view | Unattributed |
|---|---:|---:|---:|---:|---:|---:|---:|
| **C1_V0** | 4 | 2 | 2 | **8** | 8 | 0 | **22** |
| **C7_V0** | 9 | 2 | 5 | **16** | 16 | 0 | **14** |
| **C1_V1** | 5 | 8 | 8 | **21** | 8 | 13 | **9** |
| **C7_V1** | 9 | 6 | 9 | **24** | 16 | 8 | **6** |
| **C1_V7** | 5 | 11 | 11 | **27** | 8 | 19 | **3** |
| **C7_V7** | 9 | 8 | 11 | **28** | 16 | 12 | **2** |

Tất cả các hàng đều phải đối soát:

\[
N_{\rm search}+N_{\rm display}+N_{\rm social}
=N_{\rm click}+N_{\rm view}
=N_{\rm attributed}.
\]

\[
N_{\rm attributed}+N_{\rm unattributed}
=\boxed{30\text{ booking confirmed}}.
\]

**30 booking xác nhận là bất biến**; chỉ việc nhận credit thay đổi. Ví dụ:

- `C7_V0`: **16/30≈53,33%** booking có click eligible.
- `C7_V1`: **24/30=80%** có click hoặc view đủ điều kiện.
- `C7_V7`: **28/30≈93,33%** được quy gán.
- Không được kết luận 93,33% booking **do quảng cáo gây ra**.

### 7.3. Giữ click window 7 ngày, mở view window

| So sánh | Attributed | Click-credit | View-credit | Điều gì xảy ra? |
|---|---:|---:|---:|---|
| C7_V0 | 16 | 16 | 0 | Chỉ click eligible |
| C7_V1 | 24 | 16 | 8 | **+8** booking được credit nhờ view 1 ngày |
| C7_V7 | 28 | 16 | 12 | Thêm **+4** booking nhờ view 1–7 ngày |

Bốn booking tăng từ `C7_V1` lên `C7_V7`: **B10, B11, B29, B30**. Không có click eligible ở các booking này; view mới được tính khi kéo dài tới 7 ngày.

### 7.4. Giữ view window 1 ngày, mở click window

| So sánh | Attributed | Click-credit | View-credit | Điều gì xảy ra? |
|---|---:|---:|---:|---|
| C1_V1 | 21 | 8 | 13 | Click ngắn, nhiều view nhận credit |
| C7_V1 | 24 | 16 | 8 | Click tăng **8**, view giảm **5**, tổng tăng **3** |

**Không có mâu thuẫn:** tám booking trở thành eligible-click không có nghĩa tám booking trước đó đều chưa có attribution. Năm booking **bị chuyển từ view sang click**, ba booking **được credit mới**; tổng attributed chỉ **+3**.

Một dashboard báo duy nhất “view-through giảm 38%” trong giai đoạn vừa thay click window có thể khiến người đọc hiểu nhầm “quảng cáo hiển thị yếu đi”. Thực ra **quy tắc credit đã thay**.

### 7.5. Giữ click window 1 ngày, mở view window

- `C1_V0`: 8 attributed.
- `C1_V1`: 21 attributed (**+13 view-credit**).
- `C1_V7`: 27 attributed (**+6 view-credit** thêm từ 1→7 ngày).
- **Tổng bookings thực vẫn 30**.

Một view 6 ngày trước booking có thể chỉ là một exposure xa; mở cửa sổ dài làm phạm vi **đủ điều kiện nhận công** rộng hơn, nhưng không chứng minh view đó có ảnh hưởng.

## 8. “Thêm attribution” là gì về mặt tập hợp?

Gọi \(Y\) là tập 30 booking hợp lệ. Với cửa sổ \(L_c,L_v\), đặt:

\[
A(L_c,L_v)
=
\{y\in Y:\exists\text{ eligible click trong }L_c
\text{ hoặc eligible view trong }L_v\}.
\]

Tổng số booking attributed là:

\[
N_{\rm attributed}(L_c,L_v)=|A(L_c,L_v)|.
\]

Khi giữ nguyên universe/identity/eligibility, nếu cả hai cửa sổ chỉ **mở rộng**, ta có:

\[
L'_c\ge L_c,\quad L'_v\ge L_v
\implies
A(L_c,L_v)\subseteq A(L'_c,L'_v).
\]

Do đó, **tổng số conversion IDs có credit không giảm** trong mô hình *single-credit* này. Nhưng:

- **Credit theo từng kênh** có thể tăng hoặc giảm.
- **Click-credit** có thể tăng khi click window dài hơn.
- **View-credit** có thể **giảm** khi click window dài hơn vì click chiếm ưu tiên.
- Số **conversion thật** luôn giữ nguyên.
- Trong platform thực, changing model/identity/fraud filters/settlement có thể làm số liệu cả hai kỳ thay đổi không theo monotonicity lý tưởng này.

**Không áp định lý đơn điệu của cùng một dataset sạch** cho hai dashboard khác ngày export, khác nguồn hoặc khác rule dedup.

### 8.1. Đồng nhất thức giúp kiểm dữ liệu

Ở mọi cấu hình:

\[
\boxed{
N_{\rm confirmed}
=
N_{\rm attributed}
+
N_{\rm unattributed}
}.
\]

Nếu tổng attribution theo ba kênh **vượt 30** trong bảng single-credit:

- Có thể cùng booking được gán công nhiều lần.
- Có duplicate conversion event.
- Có multi-touch/fractional credit nhưng bị **cộng như conversion nguyên vẹn**.
- Các platform tự nhận conversion độc lập và chưa dedupe cross-platform.
- Model đang ở grain `touch_id` chứ không phải `conversion_id`.

Đầu tiên hãy kiểm **grain**, không vội kết luận quảng cáo “tạo ra hơn 30 booking”.

## 9. View-through không phải bằng chứng người đã chủ động tương tác

Một view là bằng chứng **exposure được ghi nhận** theo contract; click thường có chủ đích rõ hơn, nhưng cả hai đều không phải counterfactual.

**Vì sao view-through đặc biệt nhạy cửa sổ?**

- Một người có thể thấy nhiều impression mỗi ngày.
- Retargeting có thể xuất hiện **vì người dùng đã có ý định đặt thuê**.
- View có thể đến rất gần booking khi hệ thống chạy dynamic ads.
- Viewability và fraud filtering khác nguồn có thể tăng/giảm eligibility.
- Nếu kéo dài view window, khả năng **ít nhất một view** của người hoạt động nhiều sẽ tăng theo số cơ hội exposure.
- Cross-device view match thường khó hơn click có định danh.

Tỷ lệ view-through cao **không tự là tốt hoặc xấu**. Nó có thể nói về inventory/exposure và **phạm vi mô hình credit**, không đo được incremental brand or demand lift.

### 9.1. Xem độ trễ touch→booking, không chỉ tổng số

Một báo cáo hữu ích:

| Khoảng trễ tới conversion | Câu hỏi phân tích |
|---|---|
| 0–1 ngày | Conversion xảy ra nhanh sau click/view; có retargeting sát quyết định không? |
| Trên 1 tới 3 ngày | Cửa sổ 1 ngày bỏ sót touch nào? |
| Trên 3 tới 7 ngày | 7-day window bổ sung bao nhiêu **unique conversion IDs**? |
| Trên 7 ngày | Có được ghi nhận trong model ngắn không? Nếu không, vì sao? |
| Touch sau conversion | Clock skew, delayed reporting hay thực sự exposure hậu booking? |
| Không có touch match | Organic/untracked, thiếu consent hoặc identity mismatch? |

Không gộp **touch lag** thành một average rồi suy rằng “quảng cáo có hiệu quả trong 7 ngày”: mối liên hệ theo thời gian không tương đương đường tác động nhân quả, và người nhiều touch dễ có khoảng cách tới touch gần nhất ngắn hơn.

## 10. Mở rộng cửa sổ có thể thay đổi ROAS/CPA trên giấy

Giả sử **một tình huống riêng biệt** có cùng spend **12.000.000 VND** và **mỗi booking được credit có giá trị attributed revenue 600.000 VND** theo một quy tắc minh họa, không phải tiền thu thật đã kiểm.

Với `C7_V1` có 24 booking credited:

\[
CPA_{\rm attributed}
=\frac{12\,000\,000}{24}
=\boxed{500\,000\text{ VND / booking được credit}}.
\]

\[
ROAS_{\rm attributed}
=\frac{24\times600\,000}{12\,000\,000}
=\boxed{1.2}.
\]

Với `C7_V7` có 28 booking credited, **không đổi spend và không đổi 30 booking thật**:

\[
CPA_{\rm attributed}
=\frac{12\,000\,000}{28}
\approx\boxed{428\,571\text{ VND}}.
\]

\[
ROAS_{\rm attributed}
=\frac{28\times600\,000}{12\,000\,000}
=\boxed{1.4}.
\]

**CPA “cải thiện” và ROAS “tăng” chỉ vì thay cửa sổ gán công**, không phải chiến dịch vận hành tốt hơn. Con số 600.000 VND/booking và spend 12 triệu là **giả định tách biệt** để luyện độ nhạy metric, không có trong 56 touches chính. Không cộng doanh thu giả định vào dataset chính hoặc gọi là incremental ROAS.

## 11. Khi nhiều nền tảng cùng nhận công: nguyên tắc dedup

Một user có thể:

1. Thấy quảng cáo Social.
2. Nhấp quảng cáo Search.
3. Thấy quảng cáo Display.
4. Đặt booking trên website.

Nếu xem **ba báo cáo ad-platform riêng**, từng nền tảng có thể tự credit booking theo policy của nó. Tổng `conversions_reported_by_platform` có thể **lớn hơn booking IDs thật**.

Bài chọn mô hình cross-channel single-credit để mỗi booking **tối đa một kênh nhận công**. Nhưng kể cả mô hình này cũng cần:

- `conversion_id` thống nhất từ backend.
- Identity resolution hợp lệ giữa các touch và booking.
- Touch time và conversion time cùng timezone/clock policy.
- Mapping campaign/channel được chuẩn hóa.
- Dedup retries và duplicate transaction corrections.
- Một hierarchy rõ khi có nhiều clicks/views.
- Attribution configuration ID cố định để tái lập.

**Không dedupe platform reports bằng cách cộng rồi chia theo tỉ lệ tùy tiện.** Một số báo cáo platform có view-through và click-through cùng được mô tả riêng; scope có thể là account, campaign, ad set, modeled conversions, cross-device conversions hoặc conversion event types khác nhau.

### 11.1. Khi một conversion được phép có nhiều credit?

Mô hình **multi-touch/fractional attribution** có thể phân credit \(w_{y,g}\) cho nhiều kênh, ví dụ 40/60:

\[
\sum_{g}w_{y,g}=1
\]

cho mỗi booking y **nếu policy yêu cầu phân tổng credit bằng 1**. Khi ấy nên báo **sum of fractional credits**, không đếm mỗi kênh một booking toàn phần rồi cộng. Có mô hình **non-additive** hoặc nhiều mục tiêu reporting khác; phải ghi rõ policy và chỉ tiêu.

**Không được trộn** bảng single-credit của bài với fractional multi-touch rồi so số chuyển đổi như thể hai định nghĩa đồng nhất.

## 12. Độ trưởng thành của conversion và cửa sổ sau touch

Có hai góc nhìn về thời gian phải tách riêng.

### 12.1. Conversion-centered lookback

Bài thực hành bắt đầu từ **30 booking ngày 15/11**, nhìn ngược tối đa 7 ngày để tìm touch. Giả định nguồn touch, conversion và identity đã được đối soát ở snapshot **25/11/2026**, với ingest/backfill giả định hoàn tất chậm nhất sau hai ngày.

Với mẫu này, khi đổi 1→7 ngày, **không đổi conversion population**. Các touch trước booking đã có mặt; mọi booking đã trưởng thành theo chính sách đã nêu.

### 12.2. Touch-centered follow-forward

Nếu doanh nghiệp hỏi “quảng cáo được phân phối tuần này tạo bao nhiêu booking trong 7 ngày sau exposure?”, bắt đầu từ **touch cohort** của một tuần. Touch ngày 21/11 với cửa sổ 7 ngày cần theo dõi tối thiểu tới **28/11** và cộng lag. Cửa sổ 1 ngày có thể trưởng thành sớm hơn.

**So 1-day vs 7-day trong cohort chưa đủ 7 ngày** sẽ làm window 7 ngày thấp giả vì chưa có đủ thời gian để conversion xuất hiện. Đây là **right censoring / immature attribution window**, không phải hiệu quả kênh kém.

Quy tắc:

\[
\mathrm{fully\_observed\_touch}
\iff
\mathrm{as\_of}\ge
t_{\mathrm{touch}}+\max(L_c,L_v)+\mathrm{ingest\_lag}.
\]

Tùy policy, phải tính thêm **conversion reconciliation/cancellation lag** hoặc late offline matching. Không tự gán các touch chưa trưởng thành thành “zero attributed conversion”.

### 12.3. Giữ cùng cohort và export cutoff

Một bảng so sánh hợp lệ cần công bố:

| Thông số | Cấu hình A | Cấu hình B |
|---|---|---|
| Conversion universe | **Cùng 30 confirmed IDs** | **Cùng 30 confirmed IDs** |
| Touch source | 56 touch gốc, cùng QA | Không đổi |
| Snapshot | 25/11/2026 | 25/11/2026 |
| Identity/consent | Cùng policy | Không đổi |
| Click priority | Giữ nguyên | Giữ nguyên |
| Click window | 7 ngày | 7 ngày |
| View window | 1 ngày | 7 ngày |

Khi chỉ thay một tham số như vậy, chênh conversion **được credit** có thể được diễn giải là **độ nhạy với quy tắc cửa sổ**, không phải hiệu quả marketing.

## 13. Luồng triển khai từ raw logs tới bảng so sánh

~~~mermaid
flowchart TD
    A["Ad touch raw deliveries"] --> C["Kiểm event_id, source, viewability, identity"]
    B["Booking raw events"] --> D["Confirmed conversion_id duy nhất"]
    C --> E["Touch events đủ điều kiện"]
    D --> F["30 booking cố định, đủ độ trưởng thành"]
    E --> G["Nối touch và conversion qua user_id"]
    F --> G
    G --> H["Kiểm 0 < conversion_time-touch_time <= window"]
    H --> I["Chọn eligible click gần nhất; nếu không thì view gần nhất"]
    I --> J["Một winner hoặc unattributed / conversion_id / config"]
    J --> K["Đối soát 30 booking, so sáu config và ba kênh"]
    K --> L["QA, mô tả độ nhạy, kiểm incrementality riêng"]
~~~

Điểm chốt: **đừng đưa `conversion_id` vào event touch khi event vừa phát**, vì trước khi booking xảy ra, touch **không thể biết trước** conversion nào sẽ đến. Code sinh touch theo `user_id`, rồi mới nối với conversion qua thời gian và identity. Với tài khoản có nhiều booking, một touch có thể là ứng viên cho nhiều conversion; cần định nghĩa thêm chính sách repeat conversion và dedup cho business outcome, không bịa conversion ID vào touch gốc.

## 14. Thực hành pandas: tạo 30 booking và 56 touch

Code các mục 14–21 là **một notebook liền mạch**, không cần tải file ngoài. Dùng pandas/NumPy, với timestamp có timezone `Asia/Ho_Chi_Minh`. Các `assert` là kỳ vọng của **dữ liệu mô phỏng**, không phải kết quả đã thực thi trên hệ thống thật.

### 14.1. Biểu diễn 30 hành trình bằng dữ liệu tự chứa

Ký hiệu tuple mỗi touch là:

`(channel, touch_type, age_in_days, viewable)`.

Nếu thiếu `viewable`, mặc định `True` trong ví dụ; riêng `B22` có view Social không đủ chuẩn `False`. Số ngày âm của B16 nghĩa touch xảy ra **sau** booking.

~~~python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
BASE_CONVERSION = pd.Timestamp(
    "2026-11-15T12:00:00+07:00"
)

journeys = {
    "B01": [("search_ads", "click", .2),
            ("display_ads", "view", .05)],
    "B02": [("search_ads", "click", .9),
            ("social_ads", "view", .1)],
    "B03": [("search_ads", "click", 1.5),
            ("display_ads", "view", .3)],
    "B04": [("search_ads", "click", 3),
            ("social_ads", "view", .5)],
    "B05": [("search_ads", "click", 6),
            ("display_ads", "view", 2)],
    "B06": [("search_ads", "click", 7),
            ("social_ads", "view", 6)],
    "B07": [("search_ads", "click", 7.1),
            ("display_ads", "view", .1)],
    "B08": [("display_ads", "view", .2)],
    "B09": [("social_ads", "view", .7)],
    "B10": [("display_ads", "view", 1.5)],

    "B11": [("social_ads", "view", 6.8)],
    "B12": [("search_ads", "click", .5),
            ("social_ads", "click", .1),
            ("display_ads", "view", .05)],
    "B13": [("search_ads", "click", 4),
            ("social_ads", "click", 1.2),
            ("display_ads", "view", .2)],
    "B14": [("display_ads", "click", .3),
            ("search_ads", "click", .7),
            ("social_ads", "view", .02)],
    "B15": [("search_ads", "click", 2),
            ("display_ads", "click", 6),
            ("social_ads", "view", .1)],
    "B16": [("search_ads", "click", -.1)],
    "B17": [("display_ads", "view", 1)],
    "B18": [("social_ads", "click", 1)],
    "B19": [("social_ads", "click", 7)],
    "B20": [("search_ads", "click", 8),
            ("display_ads", "view", 8)],

    "B21": [("search_ads", "click", .01),
            ("search_ads", "click", .005)],
    "B22": [("social_ads", "view", .01, False),
            ("display_ads", "view", .75)],
    "B23": [("social_ads", "view", .03),
            ("display_ads", "view", .2)],
    "B24": [("search_ads", "click", .5),
            ("display_ads", "view", .4),
            ("social_ads", "view", .1)],
    "B25": [("social_ads", "click", 2.2),
            ("search_ads", "view", .4)],
    "B26": [("social_ads", "view", .9),
            ("search_ads", "click", 7.5)],
    "B27": [("search_ads", "view", .5),
            ("social_ads", "view", .1)],
    "B28": [("display_ads", "click", .1),
            ("search_ads", "click", .2)],
    "B29": [("social_ads", "click", 7.1),
            ("display_ads", "view", 6)],
    "B30": [("social_ads", "view", 7)],
}

assert len(journeys) == 30
assert sum(len(x) for x in journeys.values()) == 56
~~~

**Đặc biệt:** `B21` có hai **click độc lập**, không phải retry, vì mỗi lần có timestamp và ID riêng. Dedupe không có nghĩa “mỗi user chỉ giữ một click”: ta cần **nhiều điểm chạm thật** để chọn touch nhận công.

### 14.2. Tạo conversion và touch events

~~~python
booking_rows = []
touch_rows = []

for index, (booking_id, touch_specs) in enumerate(
    journeys.items()
):
    uid = f"user_{index + 1:03d}"
    t_conv = (
        BASE_CONVERSION
        + pd.Timedelta(minutes=3*index)
    )

    booking_rows.append({
        "conversion_id": booking_id,
        "user_id": uid,
        "converted_at": t_conv,
        "status": "confirmed",
        "environment": "production",
    })

    for spec in touch_specs:
        channel, typ, lag = spec[:3]
        viewable = (
            bool(spec[3])
            if len(spec) == 4 else True
        )

        touch_at = (
            t_conv
            - pd.Timedelta(days=lag)
        )
        touch_rows.append({
            "touch_id": f"touch_{len(touch_rows)+1:03d}",
            "user_id": uid,
            "channel": channel,
            "touch_type": typ,
            "occurred_at": touch_at,
            "received_at": (
                touch_at + pd.Timedelta(minutes=2)
            ),
            "viewable": viewable,
            "touch_valid": True,
            "environment": "production",
        })

assert len(booking_rows) == 30
assert len(touch_rows) == 56
assert len({
    x["conversion_id"] for x in booking_rows
}) == 30
~~~

**Giải thích:**

- Mỗi user có một booking ở ví dụ, nhưng phép phân xử vẫn theo **conversion_id**.
- Touch được tạo dựa trên thời gian trước booking **để xây dữ liệu thử nghiệm**; trong hệ thống thật, touch phải đến từ ad tracking **độc lập** với conversion, không được dùng thông tin booking tương lai trong touch generation.
- Touch `B16` nằm sau conversion và phải bị loại trong eligibility.
- Touch B22 Social có `viewable=False`, nên view Display mới là ứng viên hợp lệ.

## 15. Thêm các hàng lỗi để kiểm không bị đếm nhầm

### 15.1. Hai retry deliveries, một touch staging

Giả định collector nhận lại cùng logical touch ID ở thời điểm muộn hơn.

~~~python
raw_touch_rows = [
    x.copy() for x in touch_rows
]

# Retry của touch đầu và một view Display của B22.
first_touch = touch_rows[0]
b22_display = next(
    x for x in touch_rows
    if x["user_id"] == "user_022"
    and x["channel"] == "display_ads"
    and x["touch_type"] == "view"
)

for original in (first_touch, b22_display):
    duplicate = original.copy()
    duplicate["received_at"] = (
        original["received_at"]
        + pd.Timedelta(hours=1)
    )
    raw_touch_rows.append(duplicate)

# Một event ở staging, B16 có thể bị sai gán click
# nếu lọc environment bị quên.
raw_touch_rows.append({
    "touch_id": "staging_touch_001",
    "user_id": "user_016",
    "channel": "search_ads",
    "touch_type": "click",
    "occurred_at": (
        booking_rows[15]["converted_at"]
        - pd.Timedelta(days=.2)
    ),
    "received_at": (
        booking_rows[15]["converted_at"]
        - pd.Timedelta(days=.2)
        + pd.Timedelta(minutes=2)
    ),
    "viewable": True,
    "touch_valid": True,
    "environment": "staging",
})

raw_touches = pd.DataFrame(raw_touch_rows)

assert len(raw_touches) == 59
assert raw_touches["touch_id"].nunique() == 57
assert raw_touches["touch_id"].duplicated().sum() == 2
~~~

**Lưu ý:** nếu không loại staging, B16 sẽ nhận credit giả. Nếu không dedupe event ID, một booking vẫn có thể chỉ một winner nhờ drop_duplicates ở cuối, nhưng raw touch volume và thống kê click/exposure **đã bị phình**. Nên xử lý raw event correctness ngay từ đầu.

### 15.2. Retry conversion, một booking canceled và một staging booking

~~~python
raw_booking_rows = [
    x.copy() for x in booking_rows
]

# Một delivery lặp của B01, không phải booking mới.
raw_booking_rows.append(
    booking_rows[0].copy()
)

# Booking bị hủy: không nằm trong confirmed universe.
raw_booking_rows.append({
    "conversion_id": "B31",
    "user_id": "user_031",
    "converted_at": BASE_CONVERSION,
    "status": "canceled",
    "environment": "production",
})

# Booking confirmed trong staging: không thuộc sản phẩm.
raw_booking_rows.append({
    "conversion_id": "B32",
    "user_id": "user_032",
    "converted_at": BASE_CONVERSION,
    "status": "confirmed",
    "environment": "staging",
})

raw_conversions = pd.DataFrame(
    raw_booking_rows
)

assert len(raw_conversions) == 33
assert raw_conversions["conversion_id"].nunique() == 32
~~~

Đối với dữ liệu thật, **booking confirmed rồi mới bị cancel** cần một **policy outcome maturity/chargeback/reconciliation** rõ, không đơn giản lấy trạng thái cuối từ bảng history có nhiều dòng không nhất quán. Bài dùng một hàng canceled riêng để dạy lọc status.

## 16. Kiểm data integrity và khóa population

### 16.1. Đồng bộ timestamp

~~~python
for col in ["occurred_at", "received_at"]:
    raw_touches[col] = pd.to_datetime(
        raw_touches[col], utc=True
    )

raw_conversions["converted_at"] = pd.to_datetime(
    raw_conversions["converted_at"], utc=True
)

assert raw_touches["occurred_at"].dt.tz is not None
assert raw_conversions["converted_at"].dt.tz is not None
~~~

**Không thay event time bằng received time** khi có offline queue/late ingest; một click gửi trễ sau booking có thể thực tế xảy ra trước booking. Tuy nhiên, xảy ra sau conversion thật (B16) thì **không được nhận credit** chỉ vì thời điểm nhận sớm/muộn.

### 16.2. Kiểm event ID collision trước dedupe

~~~python
stable_touch_fields = [
    "user_id", "channel", "touch_type",
    "occurred_at", "viewable",
    "touch_valid", "environment",
]

touch_conflict = (
    raw_touches.groupby("touch_id")[
        stable_touch_fields
    ]
    .nunique(dropna=False)
    .gt(1)
    .any(axis=1)
)

assert not touch_conflict.any()

touches_logical = (
    raw_touches
    .sort_values(["received_at", "touch_id"])
    .drop_duplicates("touch_id", keep="first")
    .copy()
)

assert len(touches_logical) == 57
assert touches_logical["touch_id"].is_unique

stable_booking_fields = [
    "user_id", "converted_at",
    "status", "environment",
]

booking_conflict = (
    raw_conversions.groupby("conversion_id")[
        stable_booking_fields
    ]
    .nunique(dropna=False)
    .gt(1)
    .any(axis=1)
)

assert not booking_conflict.any()

conversions_logical = (
    raw_conversions
    .drop_duplicates("conversion_id")
    .copy()
)

assert len(conversions_logical) == 32
~~~

**Nếu cùng ID có payload khác nhau**, việc giữ một dòng tùy ý là sai: cần đưa vào quarantine/reconciliation. Với conversion update (confirmed→canceled), có thể là cùng booking ID chuyển trạng thái hợp lệ; cần bảng state machine và as-of status phù hợp chứ không áp dụng nguyên xi một phép dedupe trên status.

### 16.3. Filter production, view hợp lệ và booking confirmed

~~~python
touches_prod = touches_logical.loc[
    touches_logical["environment"].eq("production")
    & touches_logical["touch_valid"]
    & touches_logical["user_id"].notna()
].copy()

assert len(touches_prod) == 56

touches_valid = touches_prod.loc[
    touches_prod["touch_type"].eq("click")
    | (
        touches_prod["touch_type"].eq("view")
        & touches_prod["viewable"]
    )
].copy()

assert len(touches_valid) == 55

conversions = conversions_logical.loc[
    conversions_logical["environment"].eq("production")
    & conversions_logical["status"].eq("confirmed")
    & conversions_logical["user_id"].notna()
].copy()

assert len(conversions) == 30
assert conversions["conversion_id"].is_unique
assert conversions["user_id"].is_unique

print(
    "Touch raw → logical → prod → valid:",
    59, 57, len(touches_prod), len(touches_valid)
)
print(
    "Bookings raw → logical → confirmed:",
    33, 32, len(conversions)
)
~~~

**Đừng tự “sửa” raw bằng cách xóa valid touch khỏi lịch sử**: B22 social view không viewable vẫn có thể là một *served impression event* hợp lệ về tracking, nhưng **không đủ chuẩn để nhận credit** theo cấu hình bài. Lưu audit trail để biết vì sao excluded.

## 17. Kiểm độ trưởng thành và kết nối identity

### 17.1. Mọi booking trong mô phỏng đủ settled

~~~python
as_of = pd.Timestamp(
    "2026-11-25T23:59:59+07:00"
).tz_convert("UTC")

ingest_lag = pd.Timedelta(days=2)

conversions["matured"] = (
    conversions["converted_at"] + ingest_lag
    <= as_of
)

assert conversions["matured"].all()
~~~

Đây chỉ là **giả định độ trễ tối đa 2 ngày** và điều kiện thời gian của bộ mô phỏng. Ở hệ thống thực phải kiểm cả **touch backlog**, conversion state settlement, offline conversion imports, refunds, consent và source completeness; số ngày đi qua **không chứng minh** dữ liệu đã đầy đủ.

### 17.2. Join touch với conversion

~~~python
joined = conversions[[
    "conversion_id", "user_id", "converted_at"
]].merge(
    touches_valid[[
        "touch_id", "user_id", "channel",
        "touch_type", "occurred_at",
    ]],
    on="user_id",
    how="left",
    validate="one_to_many",
)

joined["lookback_age"] = (
    joined["converted_at"] - joined["occurred_at"]
)

assert joined["conversion_id"].nunique() == 30
assert joined["touch_id"].notna().sum() == 55
assert (
    joined["lookback_age"] < pd.Timedelta(0)
).sum() == 1  # B16 future touch

print(joined.head(10).to_string(index=False))
~~~

Trong mô phỏng một user có một booking nên mỗi touch xuất hiện một lần trong bảng join. **Trong dữ liệu thực một user có nhiều booking**, join một user vào nhiều conversion là **many-to-many theo user_id**; điều đó hợp lệ chỉ khi mỗi cặp (conversion,touch) là ứng viên được kiểm theo time, nhưng có thể tạo bảng cực lớn. Nên lọc theo cửa sổ tối đa và partition time, index `user_id/occurred_at`, và có policy credit/eligibility cho repeat conversions.

**Quan trọng:** bảng `joined` còn gồm B16 touch **sau** conversion và B20 touches **8 ngày trước**. **Chưa** được lấy `COUNT(joined)` làm attributed bookings.

## 18. Hàm phân xử attribution theo cấu hình

### 18.1. Lọc cửa sổ, ưu tiên click, chọn touch gần nhất

~~~python
def assign_credit(click_days, view_days):
    """
    Trả đúng 1 dòng/conversion_id.
    Quy tắc:
      0 < age <= L * 24 giờ
      click eligible thắng view eligible
      touch cùng loại: event time gần booking nhất
      tie: touch_id lớn nhất theo chuỗi
    """
    positive_age = (
        joined["lookback_age"] > pd.Timedelta(0)
    )

    eligible_click = (
        joined["touch_type"].eq("click")
        & positive_age
        & joined["lookback_age"].le(
            pd.Timedelta(days=click_days)
        )
    )

    eligible_view = (
        joined["touch_type"].eq("view")
        & positive_age
        & (view_days > 0)
        & joined["lookback_age"].le(
            pd.Timedelta(days=view_days)
        )
    )

    candidates = joined.loc[
        eligible_click | eligible_view
    ].copy()

    candidates["type_priority"] = np.where(
        candidates["touch_type"].eq("click"),
        0, 1
    )

    winners = (
        candidates.sort_values(
            [
                "conversion_id", "type_priority",
                "occurred_at", "touch_id",
            ],
            ascending=[True, True, False, False],
        )
        .drop_duplicates("conversion_id")
    )

    result = conversions[[
        "conversion_id", "user_id", "converted_at"
    ]].merge(
        winners[[
            "conversion_id", "touch_id",
            "channel", "touch_type",
            "lookback_age",
        ]],
        on="conversion_id",
        how="left",
        validate="one_to_one",
    )

    result["channel"] = result[
        "channel"
    ].fillna("unattributed")

    result["touch_type"] = result[
        "touch_type"
    ].fillna("unattributed")

    result["attributed"] = result[
        "channel"
    ].ne("unattributed")

    assert len(result) == len(conversions) == 30
    assert result["conversion_id"].is_unique

    return result
~~~

**Không phải last-touch bất kỳ:** hàm chọn **click đủ điều kiện gần nhất trước**, kể cả view gần booking hơn. Điều này đúng với policy đã nêu; nếu muốn last-any-touch, phải đổi logic và ghi một `model_id` khác, không đổi trong lúc so cửa sổ.

### 18.2. Hai ví dụ đối chiếu trên cùng người

~~~python
c1v1 = assign_credit(1, 1)
c7v1 = assign_credit(7, 1)

def credited_to(table, booking):
    row = table.set_index(
        "conversion_id"
    ).loc[booking]
    return (row["channel"], row["touch_type"])


assert credited_to(c1v1, "B03") == (
    "display_ads", "view"
)
assert credited_to(c7v1, "B03") == (
    "search_ads", "click"
)

assert credited_to(c1v1, "B13") == (
    "display_ads", "view"
)
assert credited_to(c7v1, "B13") == (
    "social_ads", "click"
)

assert credited_to(c7v1, "B06") == (
    "search_ads", "click"
)
assert credited_to(c7v1, "B17") == (
    "display_ads", "view"
)

assert credited_to(c7v1, "B16") == (
    "unattributed", "unattributed"
)
assert credited_to(c7v1, "B20") == (
    "unattributed", "unattributed"
)
~~~

## 19. Tính bảng so sáu cấu hình và đối soát 30 booking

~~~python
CONFIGS = {
    "C1_V0": (1, 0),
    "C7_V0": (7, 0),
    "C1_V1": (1, 1),
    "C7_V1": (7, 1),
    "C1_V7": (1, 7),
    "C7_V7": (7, 7),
}

CHANNELS = [
    "search_ads", "display_ads", "social_ads"
]

expected = {
    "C1_V0": (4, 2, 2, 8, 8, 0, 22),
    "C7_V0": (9, 2, 5, 16, 16, 0, 14),
    "C1_V1": (5, 8, 8, 21, 8, 13, 9),
    "C7_V1": (9, 6, 9, 24, 16, 8, 6),
    "C1_V7": (5, 11, 11, 27, 8, 19, 3),
    "C7_V7": (9, 8, 11, 28, 16, 12, 2),
}

summary_rows = []
assignments = {}

for name, (click_days, view_days) in CONFIGS.items():
    assigned = assign_credit(click_days, view_days)
    assigned["config_id"] = name

    assignments[name] = assigned

    channel_counts = (
        assigned["channel"]
        .value_counts()
        .reindex(
            CHANNELS + ["unattributed"], fill_value=0
        )
    )

    touch_counts = (
        assigned["touch_type"]
        .value_counts()
        .reindex(
            ["click", "view", "unattributed"],
            fill_value=0,
        )
    )

    attributed_n = int(
        assigned["attributed"].sum()
    )
    unattributed_n = int(
        channel_counts["unattributed"]
    )

    row = (
        *[int(channel_counts[x]) for x in CHANNELS],
        attributed_n,
        int(touch_counts["click"]),
        int(touch_counts["view"]),
        unattributed_n,
    )

    assert row == expected[name], (
        name, row, expected[name]
    )
    assert attributed_n+unattributed_n == 30
    assert (
        int(touch_counts["click"])
        + int(touch_counts["view"])
        == attributed_n
    )

    summary_rows.append({
        "config": name,
        "search_ads": row[0],
        "display_ads": row[1],
        "social_ads": row[2],
        "attributed": row[3],
        "click_credit": row[4],
        "view_credit": row[5],
        "unattributed": row[6],
        "share_of_30": row[3]/30,
    })

scenario_table = pd.DataFrame(summary_rows)

print(
    scenario_table.to_string(index=False)
)
~~~

### 19.1. Ý nghĩa của cột `share_of_30`

Một tỷ lệ `24/30=80%` nói rằng 80% booking hợp lệ trong vũ trụ phân tích có **ít nhất một touch eligible** được policy single-credit cho công. Nó **không có nghĩa quảng cáo gây ra 80% booking**; 6 booking unattributed cũng **không tự là organic thuần túy**, vì có thể thiếu identity hoặc tracking.

## 20. Kiểm booking được credit mới và booking bị đổi kênh

### 20.1. Cửa sổ click tăng từ 1 tới 7 ngày, view giữ 1 ngày

~~~python
def compare_config(left_name, right_name):
    left = assignments[left_name][[
        "conversion_id", "channel", "touch_type",
    ]].rename(columns={
        "channel": "channel_before",
        "touch_type": "type_before",
    })

    right = assignments[right_name][[
        "conversion_id", "channel", "touch_type",
    ]].rename(columns={
        "channel": "channel_after",
        "touch_type": "type_after",
    })

    out = left.merge(
        right, on="conversion_id",
        validate="one_to_one",
    )

    out["newly_attributed"] = (
        out["channel_before"].eq("unattributed")
        & out["channel_after"].ne("unattributed")
    )
    out["shifted_channel"] = (
        out["channel_before"].ne("unattributed")
        & out["channel_after"].ne("unattributed")
        & out["channel_before"].ne(
            out["channel_after"]
        )
    )
    out["view_to_click"] = (
        out["type_before"].eq("view")
        & out["type_after"].eq("click")
    )

    return out


click_widen = compare_config(
    "C1_V1", "C7_V1"
)

assert int(
    click_widen["newly_attributed"].sum()
) == 3

assert int(
    click_widen["view_to_click"].sum()
) == 5

print(
    click_widen.loc[
        click_widen["newly_attributed"]
        | click_widen["shifted_channel"]
        | click_widen["view_to_click"]
    ].to_string(index=False)
)
~~~

Ba booking được credit mới: **B05, B06, B19**. Năm booking **chuyển từ view sang click**: **B03, B04, B13, B15, B25**. Bản chất các chuyển dịch:

- Booking B03 chuyển **Display→Search**.
- Booking B04 chuyển **Social→Search**.
- Booking B13 chuyển **Display→Social**.
- Booking B15 chuyển **Social→Search**.
- Booking B25 chuyển **Search→Social**.

Việc tăng click window có thể đổi **credit theo channel** ngay cả khi tổng attributed chỉ tăng ba. **Không** khẳng định channel nhận thêm booking thực hoặc channel mất customer.

### 20.2. Cửa sổ view tăng từ 1 tới 7 ngày, click giữ 7 ngày

~~~python
view_widen = compare_config(
    "C7_V1", "C7_V7"
)

added = sorted(
    view_widen.loc[
        view_widen["newly_attributed"],
        "conversion_id",
    ]
)

assert added == [
    "B10", "B11", "B29", "B30"
]

assert int(
    view_widen["newly_attributed"].sum()
) == 4

assert not view_widen["view_to_click"].any()

print("Newly credited view-through bookings:", added)
~~~

B10 và B29 gán Display; B11 và B30 gán Social. Từ C7_V1 sang C7_V7, **Search vẫn 9 booking credit**, Display **6→8**, Social **9→11**, tổng **24→28**. Một lần nữa, underlying 30 bookings không đổi.

## 21. Phân tích tỷ trọng click/view và kênh theo cấu hình

### 21.1. Kênh có thể mất credit khi click ưu tiên được mở rộng

Bảng hai cấu hình so sánh:

| Kênh | C1_V1 | C7_V1 | Thay đổi credit |
|---|---:|---:|---:|
| Search | 5 | 9 | **+4** |
| Display | 8 | 6 | **−2** |
| Social | 8 | 9 | **+1** |
| **Tổng attributed** | **21** | **24** | **+3** |
| Unattributed | 9 | 6 | **−3** |

**Điều này không có nghĩa ngân sách Display tạo ít booking hơn** hay Search hiệu quả hơn trong thực tế. Nó phản ánh **sự ưu tiên click và eligibility của click dài hơn**. Nếu cùng một booking có cả Search click và Display view, mô hình chuyển credit sang Search khi click trở thành eligible.

### 21.2. “Click credit lớn hơn view credit” vẫn chưa nói về causal impact

Trong C7_V1:

- **16** booking được credit bởi click.
- **8** booking được credit bởi view.
- **6** booking không match touch đủ điều kiện.

Click thường có dấu hiệu intent mạnh hơn, nhưng:

- Một người có **nhu cầu sẵn** có thể chủ động click quảng cáo tìm thuê.
- View có thể đến vì retargeting đúng người vốn định chuyển đổi.
- Nhiều exposure và frequency làm xác suất matching tăng.
- Chênh lệch theo định danh/consent làm view khó match hơn.
- Các thuật toán khác nhau có thể chia credit khác.

**Không được lấy 16 click-credit và 8 view-credit làm 16 + 8 booking gia tăng do ads**.

## 22. SQL PostgreSQL: một booking, một winner mỗi config

Bài SQL giả định hai bảng **đã được xử lý integrity**:

- `analytics.confirmed_conversions_clean`: đúng một `conversion_id`, user ID hợp lệ, `converted_at timestamptz`, production, đã settled. Cấu trúc dữ liệu gốc ngoài đời có thể khác.
- `analytics.ad_touches_clean`: logical `touch_id` duy nhất, `user_id`, `occurred_at timestamptz`, `touch_type` click/view, `channel`, `viewable`, `touch_valid`, production.

Truy vấn là **khung học tập**, không phải SQL đang có sẵn trong hệ thống. Chú ý `LEFT JOIN` để **booking không có eligible touch vẫn được giữ**, và `ROW_NUMBER` để mỗi booking/config chỉ có một winner.

~~~sql
WITH configs(config_id, click_window, view_window) AS (
    VALUES
      ('C1_V0', INTERVAL '1 day', INTERVAL '0 day'),
      ('C7_V0', INTERVAL '7 days', INTERVAL '0 day'),
      ('C1_V1', INTERVAL '1 day', INTERVAL '1 day'),
      ('C7_V1', INTERVAL '7 days', INTERVAL '1 day'),
      ('C1_V7', INTERVAL '1 day', INTERVAL '7 days'),
      ('C7_V7', INTERVAL '7 days', INTERVAL '7 days')
),
base AS (
    SELECT
        conversion_id, user_id, converted_at
    FROM analytics.confirmed_conversions_clean
    WHERE converted_at >=
        TIMESTAMPTZ '2026-11-14 17:00:00+00'
      AND converted_at <
        TIMESTAMPTZ '2026-11-15 17:00:00+00'
      AND environment = 'production'
      AND status = 'confirmed'
),
candidates AS (
    SELECT
        c.config_id,
        b.conversion_id,
        b.user_id,
        b.converted_at,
        t.touch_id,
        t.channel,
        t.touch_type,
        t.occurred_at,
        CASE
            WHEN t.touch_type = 'click' THEN 0
            WHEN t.touch_type = 'view' THEN 1
            ELSE 2
        END AS priority
    FROM base b
    CROSS JOIN configs c
    LEFT JOIN analytics.ad_touches_clean t
      ON t.user_id = b.user_id
     AND t.environment = 'production'
     AND t.touch_valid IS TRUE
     AND t.occurred_at < b.converted_at
     AND (
          (
            t.touch_type = 'click'
            AND t.occurred_at >=
              b.converted_at-c.click_window
          )
          OR
          (
            t.touch_type = 'view'
            AND t.viewable IS TRUE
            AND c.view_window > INTERVAL '0 day'
            AND t.occurred_at >=
              b.converted_at-c.view_window
          )
     )
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY config_id, conversion_id
            ORDER BY
                priority ASC,
                occurred_at DESC NULLS LAST,
                touch_id DESC NULLS LAST
        ) AS rn
    FROM candidates
),
attributed AS (
    SELECT
        config_id,
        conversion_id,
        COALESCE(channel, 'unattributed') AS channel,
        COALESCE(touch_type, 'unattributed')
            AS credit_type,
        touch_id
    FROM ranked
    WHERE rn = 1
)
SELECT
    config_id,
    COUNT(*) AS all_confirmed_bookings,
    COUNT(*) FILTER (
        WHERE channel <> 'unattributed'
    ) AS attributed,
    COUNT(*) FILTER (
        WHERE channel = 'unattributed'
    ) AS unattributed,
    COUNT(*) FILTER (
        WHERE credit_type = 'click'
    ) AS click_credit,
    COUNT(*) FILTER (
        WHERE credit_type = 'view'
    ) AS view_credit
FROM attributed
GROUP BY config_id
ORDER BY config_id;
~~~

**Khi nạp đúng dữ liệu 30 booking mô phỏng**, query có thể cho kết quả tương đương bảng mục 7. Nó không tự kiểm **nguồn status settled, consent, identity cross-device, late event, fraud, campaign mapping**, và không phải thuật toán có sẵn của bất kỳ nhà cung cấp quảng cáo nào.

### 22.1. Vì sao điều kiện time nằm trong ON?

Nếu dùng `WHERE t.occurred_at < b.converted_at` sau `LEFT JOIN`, những booking không có match có thể bị loại khỏi kết quả, làm **unattributed biến mất**. Đặt điều kiện eligibility trong `ON` giữ các booking vẫn hiện với touch NULL.

### 22.2. Vì sao một conversion không được SUM trước khi chọn winner?

Một booking có thể có ba touches eligible. Nếu `COUNT(*)` ngay sau JOIN, sẽ tạo ba hàng và phình conversion. Trước hết `ROW_NUMBER PARTITION BY (config_id, conversion_id)`; chỉ sau `rn=1` mới group theo config/channel.

### 22.3. Cần bổ sung query theo kênh

Trong thực tế, sau khi có CTE `attributed`, có thể dùng:

~~~sql
SELECT
    config_id,
    channel,
    COUNT(*) AS unique_confirmed_bookings_credited
FROM attributed
GROUP BY config_id, channel
ORDER BY config_id, channel;
~~~

Đoạn SQL ngắn này được hiểu là **phần cuối thay thế SELECT cuối trong cùng truy vấn CTE ở trên**, **không** chạy độc lập vì `attributed` chỉ tồn tại trong scope của truy vấn. Khi so khác nguồn, phải đảm bảo tổng ba kênh + unattributed = 30 cho **từng config**.

## 23. Debug các ranh giới và trường hợp đặc biệt

### 23.1. Touch đúng biên 7 ngày

- **B06**: Search click đúng 7 ngày, được tính khi C7.
- **B19**: Social click đúng 7 ngày, được tính khi C7.
- **B30**: Social view đúng 7 ngày, được tính khi V7.
- **B17/B18**: view/click đúng 1 ngày, được tính trong 1-day window.

Nếu đội kỹ thuật dùng điều kiện `age < 7 days` thay vì `age <= 7 days`, các trường hợp đúng biên thay đổi. Cần unit test; không tự phán chuẩn nào “đúng với mọi platform”.

### 23.2. Touch tương lai

**B16** có click sau conversion `0,1 ngày`; nếu code dùng `abs(conversion_time-touch_time)` hoặc chỉ kiểm `age <= 7d` mà **không kiểm age>0**, có thể tạo attribution giả.

### 23.3. View không đủ điều kiện

**B22** có Social view cách 0,01 ngày nhưng `viewable=False`; phải bỏ touch Social đó **trước khi chọn last view**. Nếu quên lọc, B22 có thể bị credit nhầm Social thay vì Display. Một view không hợp lệ **không biến mất khỏi raw**, chỉ không đủ credit.

### 23.4. Retry khác nhiều touch thật

**B21** có hai Search clicks với hai touch IDs khác nhau và timestamp gần nhau; đều có thể là hành động thật. Dedupe theo `user_id+channel+day` sẽ làm mất dữ liệu. Retry có **cùng touch_id** nhưng nhiều deliveries; đó mới là đối tượng của event-ID dedupe.

### 23.5. Booking canceled hoặc staging

- **B31 canceled**: không được tính là booking confirmed dù có một user ID.
- **B32 staging**: không thuộc production conversion.
- Duplicate B01 delivery: một conversion ID, một booking, không phải hai.

Quy tắc status thực tế cần chốt **booking event vs current order state**, return/refund policy và conversion lag.

## 24. Báo cáo số lượng, chất lượng và độ nhạy theo cửa sổ

Một bảng quy gán đáng dùng không chỉ có một chỉ số attributed conversions. Nên trình bày:

| Nhóm metric | Nội dung | Vì sao |
|---|---|---|
| Conversion universe | Confirmed booking IDs, exclusions, as-of và source | Mẫu số không bị đổi khi thử window |
| Attributed/unattributed | Số conversion có/không có winner | Biết window đang gán công bao nhiêu |
| Click/view-credit | Tách credit type, click priority policy | Nhận diện credit chuyển giữa click và view |
| By-channel | Search/Display/Social cùng cấu hình | Thấy dịch chuyển channel attribution |
| Lag distribution | Thời gian touch→booking, theo loại | Biết cửa sổ dài mở thêm vùng nào |
| Dedup status | Touch retry, conversion retry, multiple reports | Tránh double counting |
| Coverage | % user IDs có thể nối, consent, event source | Không nhầm thiếu dữ liệu là organic |
| Matured share | % conversion/touch cohort đủ lag & settlement | Tránh so cửa sổ dài còn censored |
| Post-click quality | Qualified session, confirmed booking, cancellation | Không chạy theo credit thô |
| Incrementality | Holdout/experiment nếu có | Câu hỏi nhân quả khác quy gán |

### 24.1. Tỷ lệ “được quy gán” không phải tỷ lệ chuyển đổi của quảng cáo

Nếu có 100.000 người thấy quảng cáo, 5.000 click và 30 confirmed bookings, các tỷ lệ:

- `CTR=clicks/impressions`.
- `CVR_click=confirmed attributed bookings/clicks` **chỉ khi conversion policy/identity phù hợp**, không phải user-level conversion probability.
- `attribution_coverage=attributed unique booking IDs/all eligible booking IDs`.

Mỗi tỷ lệ có mẫu số khác nhau. **24/30=80%** ở C7_V1 là **tỷ lệ booking được match với eligible touch trong conversion universe**; không phải **80% người xem quảng cáo đặt thuê**.

### 24.2. Không đánh giá kênh bằng attributed bookings nếu thiếu spend

Bài mô phỏng không có spend/campaign budgets. Search nhận 9 booking trong C7_V1, Social nhận 9, Display nhận 6. **Không thể xếp kênh nào tiết kiệm nhất** mà không biết spend, volume, auction, reach và chất lượng booking. Ngay cả khi có spend, **attributed CPA** còn nhạy với window và **không là incremental CPA**.

Một chiến dịch có tổng booking credited lớn có thể chỉ nhắm tới những user đã sắp đặt thuê, khiến view-through coverage cao. Việc phân công ngân sách tối ưu cần **incrementality, marginal ROAS, lợi nhuận, saturation** và ràng buộc thực thi.

## 25. Biểu đồ sensitivity: luôn hiển thị tổng booking thật

### 25.1. Biểu đồ số booking được credit theo touch type

~~~python
import matplotlib.pyplot as plt

chart = scenario_table.set_index("config")[[
    "click_credit", "view_credit", "unattributed"
]]

fig, ax = plt.subplots(figsize=(10, 5.2))

chart.plot(
    kind="bar",
    stacked=True,
    ax=ax,
    rot=0,
)

ax.axhline(
    30,
    linestyle="--",
    label="30 confirmed bookings (không đổi)",
)

ax.set_ylabel("Số booking IDs duy nhất")
ax.set_xlabel("Attribution configuration")
ax.set_title(
    "Đổi cửa sổ làm đổi credit, không tạo booking mới"
)

ax.legend(
    title="Nguồn credit / chưa credit",
    loc="upper right",
)

plt.tight_layout()
plt.show()
~~~

Các thanh đều có tổng **30** vì bao gồm **unattributed**. Không vẽ mỗi `attributed` trên các thang khác nhau để gây ảo giác cùng thời điểm booking thật tăng 8→28.

### 25.2. Biểu đồ thứ hai: theo kênh

~~~python
channel_view = scenario_table.set_index(
    "config"
)[[
    "search_ads", "display_ads", "social_ads"
]]

fig, ax = plt.subplots(figsize=(10, 5.1))
channel_view.plot(
    kind="bar",
    stacked=True,
    rot=0,
    ax=ax,
)

ax.set_xlabel("Cấu hình cửa sổ")
ax.set_ylabel("Booking IDs được credit")
ax.set_title(
    "Kênh nhận credit có thể đổi do policy attribution"
)

plt.tight_layout()
plt.show()
~~~

**Cảnh báo:** hai biểu đồ có ý nghĩa mô tả chính sách attribution. Chúng **không** kiểm một chiến dịch có tốt hơn, một creative làm khách đặt thuê hơn hay tăng kỳ hạn có làm doanh thu tăng.

### 25.3. Khi nhiều kênh cùng được credit trong báo cáo nền tảng

Nếu nhận export từ các ad networks, trước khi dựng biểu đồ cần xác minh:

- Một số mạng báo cả click-through và view-through conversions.
- Một số bảng dùng modeled conversions, cross-device estimates, statistical reporting delays.
- Một conversion ID có thể **không xuất hiện trong export**, khiến không thể dedupe cross-platform.
- Network-level attribution có thể dùng lookback, model, event scope và time zone khác nhau.
- View-through có thể được tính theo impressions hoặc inferred impressions khác contract bài.

Do đó, **không cộng trực tiếp** “Search 15 + Display 20 + Social 15 = 50 bookings thật” khi backend chỉ xác nhận 30. Phải ghi rõ **network-reported non-deduplicated claims** và nguồn backend.

## 26. Bộ QA trước khi dùng quy gán trong báo cáo

### 26.1. QA conversion source

- **Transaction ID:** conversion_id không đổi qua retries và trạng thái update.
- **Status:** confirmed/canceled/refunded được xử lý theo policy rõ.
- **Timestamp:** server-authoritative conversion time và timezone ổn định.
- **Population:** production, tenant/country, đủ quyền dữ liệu và user identity.
- **Dedup:** một conversion_id một conversion ở output single-credit.
- **Value:** không cộng giá trị booking hai lần do một event gửi lặp.
- **Source coverage:** booking backend có nguồn đáng tin, không chỉ browser pixel.
- **Settlement:** conversions đủ thời gian reconciliation/hủy nếu KPI yêu cầu.

### 26.2. QA touch source

- `touch_id` thật sự unique logical event; retry giữ ID.
- View có **viewability** theo policy, không tự coi all served impressions là viewed.
- Click definition phù hợp: link click/outbound click, không trộn all interactions.
- Touch có timestamp xảy ra **trước booking**, không lấy `abs(age)`.
- Campaign/placement/channel mapping nhất quán và versioned.
- Không có staging/internal, invalid traffic hoặc unauthorized identity.
- Cross-device stitching dùng logic có consent/quyền phù hợp.
- Tất cả touch trong max lookback đã ingest đủ theo watermark.
- Bot/click farm, delayed offline conversions có cơ chế QA.
- Một user có nhiều touches hợp lệ không bị dedupe nhầm theo `user_id+day`.

### 26.3. QA attribution engine

- Cùng **30 conversion IDs** trên mọi cấu hình.
- `attributed + unattributed == confirmed` tại từng config.
- `click_credit + view_credit == attributed`.
- Sum credit theo kênh = attributed trong **single-credit**.
- Tie-break deterministic khi hai touches cùng timestamp.
- Unit tests cho **đúng 1d/7d**, ngay sau booking, invalid view và zero view window.
- Một conversion không có eligible touch vẫn được giữ là unattributed.
- Cùng `model_id, eligibility, identity, source, cutoff` khi thay cửa sổ.
- Có lưu `credited_touch_id` và reason code để audit thay đổi.
- Có policy đối với **một user nhiều conversion** hoặc multi-tenant.
- Không trộn single-credit với fractional multi-touch trong cùng phép cộng.

### 26.4. QA trưởng thành và báo cáo

- Conversion-centered cohort đủ **touch histories trước booking**.
- Touch-centered cohort đủ tối đa window **sau touch + ingest lag**.
- Campaign nhỏ không bị đem so khi một bên chưa đủ cửa sổ.
- Không lấy ngày export khác nhau làm bằng chứng window effect.
- Không coi missing event là “không có tác động”.
- Nếu có delete request/consent change, dữ liệu dùng theo policy hiện hành.
- Định nghĩa conversion_count và attributed_count nhất quán ở dashboard, SQL và Python.

**Một bảng có tổng bằng 30 vẫn có thể sai** nếu view không đủ chuẩn được tính, ID cross-device bị suy diễn hoặc conversion state bị chốt quá sớm. QA số học chỉ là **một tầng**.

## 27. Thời gian thực hiện booking và selection bias

Một điều kiện cần nhớ: **ad touch không được gán ngẫu nhiên cho người dùng**. Người có ý định thuê cao có thể:

- Tìm từ khóa cụ thể, nhấp Search gần lúc quyết định.
- Bị remarketing Display/Social nhắm lại vì đã xem sản phẩm.
- Nhận nhiều impressions do thuật toán nhận diện khả năng conversion.
- Tự truy cập trực tiếp sau khi đã thấy ads từ lâu.

Vì vậy, nếu mở view window 7 ngày khiến attributed bookings tăng, điều đó có thể phản ánh **nhiều người mua có ít nhất một exposure trong tuần**, chứ không phải **quảng cáo có hiệu lực gây mua suốt 7 ngày**.

### 27.1. Reverse causality gián tiếp từ retargeting

Touch vẫn xảy ra trước booking, nhưng **ý định mua** có thể có **trước cả touch**. Retargeting học tín hiệu “user đang định mua”, phát ad sau đó, và attribution ghi công vì touch đứng trước conversion. **Đúng thứ tự thời gian không xóa confounding**.

~~~mermaid
flowchart LR
    U["Nhu cầu thuê sẵn có\nkhông đo đầy đủ"] --> E["Khả năng được hiển thị / click ads"]
    U --> Y["Confirmed booking"]
    E -. "Tác động quảng cáo\ncần kiểm nghiệm" .-> Y
    P["Bid/targeting/placement"] --> E
    P --> M["Số touch đo được"]
    E --> M
    M --> A["Attribution credit\nphụ thuộc window"]
    Y --> A
~~~

Sơ đồ giả thuyết cho thấy **credit được tính từ touch và booking đã xảy ra**; nó không tự xác định mũi tên tác động từ ad đến booking.

## 28. Khi nào nên chọn cửa sổ 1 ngày hoặc 7 ngày?

Không có “cửa sổ tối ưu” chung cho mọi sản phẩm/campaign. Lựa chọn là **cam kết về measurement objective**.

| Quyết định | Cửa sổ ngắn hơn | Cửa sổ dài hơn |
|---|---|---|
| Khả năng match touch gần booking | Ít hơn | Nhiều hơn |
| Tỷ lệ unattributed trong cùng dataset sạch | Thường cao hơn hoặc bằng | Thường thấp hơn hoặc bằng |
| View-through credit | Thấp hơn với cùng click window | Có thể cao hơn |
| Dễ bị credit cho exposure xa | Giảm | Tăng |
| Cần đợi cohort touch trưởng thành | Ngắn hơn | Dài hơn |
| Khả năng trùng platform self-claims | Thường hẹp hơn | Có thể rộng hơn |
| Phù hợp quyết định mua dài ngày | Có thể bỏ sót touch được quan tâm | Có thêm dữ liệu touch nhưng không bảo đảm causal |
| So sánh với kỳ trước | Cần giữ config giống nhau | Cần backfill/restate nếu đổi config |

### 28.1. Xem phân bố time-to-conversion nhưng tránh vòng lặp

Nếu lựa chọn 7 ngày vì thấy **mọi booking match trong 7 ngày**, đó có thể là một lựa chọn nhằm **tối đa attributed count**, không có nghĩa 7 ngày tối ưu. Phải đặt:

1. Mục tiêu đo: credit coverage, đo hành trình hay quyết định ngân sách?
2. Conversion cycle thực tế: người thuê thường cân nhắc bao lâu?
3. Khác biệt search high intent và display prospecting?
4. Cửa sổ có đủ hậu quan sát và ngăn overattribution không?
5. Có đối chứng incrementality theo kênh để kiểm mức credit hữu ích tới đâu?
6. Có cần nhiều view/click models song song dưới dạng **sensitivity table**, thay vì một con số duy nhất?

Không chỉnh window sau khi xem kết quả chỉ để đạt ROAS mục tiêu. Với stakeholder, cần **chính sách định nghĩa được phê duyệt**, phiên bản và ngày hiệu lực.

### 28.2. Khi cần đổi cửa sổ trong vận hành

Nếu chuyển từ C7_V1 sang C7_V7 từ đầu tháng:

- Báo rõ config mới và ngày hiệu lực.
- Nếu có thể, **restate dữ liệu các kỳ trước** trên cùng conversion universe để tạo chuỗi so sánh.
- Khi không thể restate vì mất raw touch, **đánh dấu break in series**, không tính tăng trưởng YoY/WoW xuyên qua hai policies.
- Giữ song song bảng sensitivity để giải thích phần tăng do definition.
- Không đưa attributed conversion growth do đổi policy vào kết quả đánh giá hiệu quả của team marketing như tăng thật.
- Đánh giá downstream CPA/ROAS đã thay denominator, cần ghi chú lại mọi dashboard/goal.

## 29. Kiểm chứng hiệu quả gia tăng bằng holdout hoặc lift study

### 29.1. Thiết kế giả định cho một chiến dịch display

Câu hỏi nhân quả: “Hiển thị quảng cáo Display cho nhóm eligible có **làm tăng confirmed booking** so với không được hiển thị không?”

Một thí nghiệm minh họa:

1. **Eligibility:** người hoặc geo group có quyền hợp lệ, xác định trước randomization.
2. **Randomization unit:** user/geo tùy khả năng kỹ thuật, giảm spillover và contamination.
3. **Treatment:** được gán eligibility hiển thị quảng cáo.
4. **Control:** holdout không được phân phối quảng cáo liên quan, trong phạm vi experiment.
5. **Primary metric:** unique confirmed bookings / eligible assigned units trong horizon đủ trưởng thành.
6. **Secondary:** booking revenue, contribution margin, lifetime behavior nếu thời gian phù hợp.
7. **Guardrails:** user complaints, frequency, quality, cost, host cancellations, fraud/invalid traffic.
8. **Analysis:** **intention-to-treat** theo assignment, không chỉ người thật sự thấy quảng cáo hoặc click.
9. **Power/MDE:** chốt trước theo số unit độc lập và baseline conversion rate.
10. **Technical QA:** split balance, sample ratio mismatch, contamination, identity, booking reconciliation.
11. **Privacy:** chỉ sử dụng exposure/user data theo quyền hợp lệ; holdout không được bypass consent.
12. **Report:** uncertainty, thời gian, population, repeat booking policy, mức chênh và cost per incremental booking.

Có thể đo:

\[
\widehat{\Delta}_{\mathrm{ITT}}
=
\frac{Y_T}{N_T}
-
\frac{Y_C}{N_C},
\]

trong đó \(Y\) là số **unique units có confirmed booking** nếu primary outcome được định nghĩa dạng binary. Nếu đo tổng booking với khả năng nhiều booking/unit, phải định nghĩa estimand tổng số/đơn vị tương ứng. Không dùng `attributed conversions` làm outcome duy nhất để chứng minh incrementality, vì control thường không có cùng cơ hội nhận credit theo ad exposure.

### 29.2. Ví dụ lift độc lập với bộ 30 booking

Một **thí nghiệm minh họa riêng**, không cộng vào 30 booking của bộ hành trình:

- Treatment: **10.000 user** được gán quyền hiển thị; **500 user** có booking.
- Control: **10.000 user** không được gán quảng cáo; **450 user** có booking.
- Chênh tỷ lệ: **5,0%−4,5%=+0,5 điểm phần trăm**.
- Relative lift điểm: \(0.5/4.5≈11.11\%\) **trên tỷ lệ control**, nếu thiết kế hợp lệ.
- Điểm ước lượng **+50 booking-users trên 10.000 được gán**; cần CI/power và xác minh tính hợp lệ trước khi khẳng định tác động khác 0.

**Không suy** 50 incremental booking-users từ “bao nhiêu booking có view trong 7 ngày”. Thí nghiệm so **counterfactual groups**, còn attribution chỉ nối sự kiện đã xảy ra.

### 29.3. Không điều kiện hóa lên người đã nhìn thấy quảng cáo

Sai: “Chỉ xem những người thực sự có impression trong treatment, so họ với control không được thấy.” Việc thật sự thấy quảng cáo phụ thuộc **auction, hành vi lên mạng và nhu cầu**; chọn nhóm hậu randomization có thể tạo selection bias.

Primary ITT dùng **tất cả người được gán**, kể cả treatment không được phân phối ads do inventory/bid. Việc phân tích effect on the exposed cần phương pháp/giả định riêng.

### 29.4. Không tự chia attributed value cho incremental effect

Tỷ lệ `view-through attributed bookings / holdout lift` không tự là một “hệ số hiệu quả view” áp dụng chung. Hai metric thuộc **khác estimand, khác quần thể, khác cơ chế đo**; cần model calibration đã được kiểm với nhiều chiến dịch nếu muốn dùng làm quyết định.

## 30. Khi không A/B được: quan sát với giả định minh bạch

Một số nơi không thể triển khai holdout. Có thể cân nhắc:

- **Geo-lift** với phân vùng đủ độc lập và đối chứng phù hợp.
- **Difference-in-differences** nếu có parallel trends đáng tin, dữ liệu đủ dài, không có rollout được chọn vì xu hướng sẵn có.
- **Synthetic control / Bayesian structural time series** khi có điều kiện nhận dạng và quality data phù hợp.
- **Interrupted time series** với đủ pre/post, kiểm seasonality và những thay đổi đồng thời.
- **Matched audience** nếu có overlap/những biến nền quan trọng đo trước exposure; còn unmeasured confounding.
- **Marketing mix modeling** cho mức vĩ mô với assumption về adstock/saturation, variation, confounding và uncertainty.

Các phương pháp trên có thể giúp đánh giá **tác động marketing** khi giả định có căn cứ; **không** tự biến attribution window thành causal identification. Một MMM tìm hệ số response khác với hệ quy tắc **“last eligible click”** trên conversion_id.

## 31. Dashboard spec: hiển thị sensitivity, không bán câu chuyện tăng booking

### 31.1. Card/bảng cần có

| Thành phần | Nội dung | Giới hạn phải ghi |
|---|---|---|
| **Confirmed conversions** | **30** | Source backend và as-of, status |
| **Cửa sổ được chọn** | `C7_V1` hoặc config khác | Không ẩn policy |
| **Attributed** | C7_V1: **24**; C7_V7: **28** | Được credit, không phải booking tăng |
| **Unattributed** | **6** vs **2** | Không mặc định organic |
| **Click/view split** | **16/8** vs **16/12** | Click priority và view eligibility |
| **By channel** | Search 9/9; Display 6/8; Social 9/11 | Channel credit chuyển theo policy |
| **Touch lag** | Bins 0–1, (1,3], (3,7] ngày | Selection, repeated exposure |
| **Identity matching** | Eligible/unknown theo consent | Thiếu match không phải không tác động |
| **Data maturity** | Snapshot, max lookback, ingest lag | Cùng kỳ settled |
| **QA** | Duplicate touches/conversions, invalid views | Không lẫn data defect và credit |
| **Incrementality** | Chưa có trong bộ 30 booking | Không suy từ attribution |
| **Campaign spend/ROI** | Không có trong bộ chính | Không bịa CPA/ROAS |

### 31.2. Ba thông điệp trình bày đúng

1. “Cùng 30 booking được xác nhận, **số booking được credit** thay đổi khi đổi post-click/post-view windows.”
2. “Mở click window có thể chuyển **credit từ view sang click**; không nên đọc riêng view-through mà không biết click policy.”
3. “Quy gán **không chứng minh tạo ra nhu cầu mới**; muốn quyết định chi tiêu, cần kết quả kinh doanh và thiết kế đo incrementality.”

### 31.3. Memo mẫu

> Trong **30 booking mô phỏng đã xác nhận và đủ dữ liệu**, chúng tôi so sáu cấu hình cửa sổ attribution trên **cùng 56 touch gốc**, identity, source và quy tắc **click trước view**. Với **7 ngày sau nhấp, 1 ngày sau xem**, mô hình ghi công **24 booking**: 16 theo click, 8 theo view, còn 6 không có eligible touch. Khi giữ click 7 ngày và mở view từ 1 lên 7 ngày, số được credit thành **28**: 16 click, 12 view, 2 unattributed. **Bốn booking tăng thêm được credit** là B10, B11, B29 và B30, nhưng **tổng confirmed booking vẫn 30**; không có bằng chứng hành vi khách hàng hoặc booking thực tăng do thay cửa sổ. Nếu mở click từ 1 lên 7 ngày với view giữ 1 ngày, tổng credited chỉ tăng 21→24 dù click-credit tăng 8 và view-credit giảm 5 do **phân công lại credit**. Cần kiểm viewability, identity, touch event time, backend dedup và độ trưởng thành theo window trước khi so báo cáo chiến dịch. Để đánh giá booking do ads **gây ra**, đề xuất holdout/lift study hoặc thiết kế tương đương, không dùng thay đổi attributed CPA/ROAS làm tác động nhân quả.

## 32. Những sai lầm điển hình và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| 24→28 attributed = thêm 4 booking thực | Nhầm credit và conversion | Giữ confirmed universe =30 |
| Bật view 7d rồi tuyên bố view có tác dụng 7 ngày | Không có counterfactual | View window chỉ là eligibility |
| Cộng view-through và click-through trên nhiều platform | Trùng một conversion ID | Backend dedup + quy tắc phân xử |
| Mỗi eligible touch được đếm một booking | One-to-many fanout | Một winner / conversion_id trong single-credit |
| Không giữ unattributed | Mẫu số bị giảm | LEFT JOIN và một hàng per conversion |
| Bỏ qua touch sau conversion | Reverse order attribution | 0 < age <= window |
| Sai biên đúng 1d/7d | Kết quả khác ở boundary | Test inclusive/exclusive |
| Lấy ingestion time làm touch time | Offline/late logging lệch window | occurred_at đã QA |
| Dedupe mọi touch cùng user/ngày | Xóa những touch khác nhau | Dedupe logical touch_id |
| Retry booking tạo booking mới | Confirmed total bị phình | Dedup conversion_id/status policy |
| Booking canceled/staging được credit | Outcome universe sai | Backend source, status, environment |
| View không viewable nhận công | View-through inflated | View contract & validity filter |
| C1_V1 và C7_V1 view-credit so như cùng click policy | View bị click priority thay thế | Báo config đầy đủ |
| Cửa sổ click dài làm view-through giảm = view campaign xấu | Credit chuyển loại | Audit winner IDs |
| “Unattributed” đồng nghĩa organic | Có thể mất identity/consent | Coverage/reconciliation |
| Chọn window tối đa attributed CPA tốt nhất | Metric gaming | Policy trước, sensitivity, lift calibration |
| Không chờ đủ 7 ngày của touch cohort | Censoring/immature windows | Max window + conversion lag |
| So exports khác snapshot | Backfill tạo thay đổi giả | Same as-of, restatement |
| Không version model/window | Chuỗi KPI gãy giả | Config_id và changelog |
| Tự coi mọi served impression là viewed | Sai viewability | Contract quy định eligible view |
| Click “all interactions” trộn link click | Eligibility khác | Đồng nhất click definition |
| Cross-device match không có consent | Sai privacy và số gán | Approved identity policy |
| Multiple bookings/user coi một booking | Sai grain | Conversion_id và repeat policy |
| Multi-touch weights 0.4+0.6 được đếm là hai booking | Tổng vượt actual | Sum fractional weights |
| Attributed ROAS tăng sau đổi window => ROI tăng | Denominator policy đổi | Incremental ROAS/holdout |
| Kênh nhận 9 credit chắc chắn tốt hơn kênh nhận 6 | Thiếu spend và quality | Cost, margin, lift |
| Click timestamp sau booking vẫn được tính | Temporal leakage | Touch < conversion |
| View 0.01 ngày không valid được chọn nearest | Chưa QA | Validate rồi rank |
| Data settled theo ngày, không theo source | Late offline imports | Source watermark |
| P-value từ touch có nhiều exposures/user coi IID | CI quá hẹp | Unit/cluster appropriate |
| Xếp view window dài là “mô hình causal” | Attribution khác causal identification | Thiết kế experiment |
| Filter ITT chỉ người đã thấy ad | Post-treatment selection | Assignment-based analysis |
| Chỉ nhìn một dashboard ads platform | Self-reported credit khác backend | Cross-source reconciliation |

## 33. Bài tập thực hành

### Đề bài

Sử dụng **bộ 30 booking và 56 touches mô phỏng** của mục 6 (các trường hợp canceled/staging/retry bổ sung là dữ liệu kiểm thử, không cộng vào 30 conversion). Không tự thêm spend hoặc khách từ tình huống riêng nếu câu hỏi không yêu cầu. Ghi **conversion_id, touch lag, window, priority** khi giải những case có nhiều touch.

1. Phân biệt conversion thật, attributed conversion và incremental conversion.
2. Định nghĩa `C7_V1` và `C1_V0`, nêu cửa sổ nào không tính view.
3. Viết công thức eligibility cho touch trong cửa sổ 7 ngày theo timestamp.
4. Touch cách đúng 1 ngày và đúng 7 ngày có được tính trong window tương ứng của bài không?
5. Touch xảy ra 0,1 ngày sau booking B16 có được credit không?
6. Vì sao view `viewable=False` của B22 không được nhận credit?
7. Vì sao B21 có hai click thật không được dedupe thành một “retry”?
8. Vì sao một booking không có touch vẫn phải nằm trong bảng attribution?
9. Với B03, nêu winner ở C1_V1 và C7_V1.
10. Với B04, nêu winner ở C1_V1 và C7_V1.
11. Với B05, nêu winner ở C1_V1, C7_V1 và C1_V7.
12. Với B06, nêu winner ở C7_V1 và C1_V7.
13. Với B12, vì sao Social click thắng Display view gần conversion hơn?
14. Với B13, nêu winner C1_V1 và C7_V1.
15. Với B15, nêu winner C1_V1 và C7_V1.
16. B17, B18, B19, B30 kiểm những ranh giới nào?
17. Trong C1_V0 có bao nhiêu booking được credit? Có bao nhiêu unattributed?
18. Trong C7_V0 có bao nhiêu booking được credit? Bao nhiêu click-credit?
19. Trong C1_V1 có bao nhiêu click-credit/view-credit/unattributed?
20. Trong C7_V1 có bao nhiêu booking thuộc Search/Display/Social?
21. Trong C7_V7 có bao nhiêu attributed, click-credit, view-credit và unattributed?
22. Giữ click 7 ngày, mở view 1→7 ngày: bao nhiêu booking được credit mới? Kể ID.
23. Giữ view 1 ngày, mở click 1→7 ngày: total attributed, click-credit, view-credit đổi bao nhiêu?
24. Nêu năm booking đổi từ view sang click trong câu 23.
25. Vì sao một kênh có thể mất credit dù total attributed tăng?
26. Chứng minh về tập hợp vì sao mở rộng cả hai windows không làm giảm **tổng unique IDs được credit** trong model lý tưởng.
27. Khẳng định ở câu 26 có đúng nếu so hai exports khác nguồn/maturity không? Vì sao?
28. Raw touches có bao nhiêu deliveries, logical events, production events và valid-credit touches?
29. Raw bookings có bao nhiêu deliveries, logical conversion IDs và confirmed production IDs?
30. Nếu quên lọc staging touch của B16 thì rủi ro gì?
31. Vì sao `conversion_id` không nên có sẵn trong touch gốc tại thời điểm exposure?
32. Vì sao `COUNT(*)` sau JOIN touch/conversion có thể lớn hơn booking IDs?
33. Tại sao điều kiện touch time nên nằm trong ON của LEFT JOIN SQL?
34. Với C7_V1 có 24 attributed trên 30 confirmed, giải thích đúng ý nghĩa 80%.
35. Với spend giả định 12 triệu và revenue-credit 600.000 VND/booking, so attributed CPA/ROAS ở C7_V1 và C7_V7.
36. Vì sao ROAS tăng ở câu 35 chưa chứng minh hiệu quả ads tăng?
37. Với touch cohort cuối kỳ, cửa sổ 7 ngày cần theo dõi như thế nào so với 1 ngày?
38. Liệt kê ít nhất năm QA checks cho attribution reporting.
39. Nêu hai nguyên nhân khiến booking unattributed nhưng có thể vẫn chịu ảnh hưởng quảng cáo.
40. Thiết kế một A/B holdout đo lift với primary outcome, unit randomization, ITT và guardrails.
41. Vì sao chỉ so người **thực sự nhìn thấy ads** ở treatment với control có thể gây bias?
42. Dựng dashboard tối thiểu để so post-click/post-view windows mà không tạo hiểu lầm.
43. Giải thích vì sao kênh có 9 attributed bookings chưa chắc hiệu quả hơn kênh có 6.
44. Viết memo 6–8 câu: thay đổi attribution policy từ C7_V1 sang C7_V7 và giới hạn suy luận.

## 34. Gợi ý tự đối chiếu và đáp án

1. Conversion thật là backend booking ID confirmed. Attributed là booking được model cấp credit theo touch window. Incremental là **chênh booking do một can thiệp** so với phản thực tế, cần thiết kế nhân quả.
2. C7_V1 dùng click tối đa 7 ngày, view tối đa 1 ngày; C1_V0 dùng click tối đa 1 ngày và **không cấp view-through credit**.
3. \(\mathrm{touch}\in[t_{\mathrm{conv}}-7d,t_{\mathrm{conv}})\), kèm user match, source và touch validity; tương đương \(0<age\le7d\).
4. **Có**, bài bao gồm đúng điểm biên cũ nhất; loại touch cùng thời điểm hoặc sau conversion.
5. **Không**, touch ở tương lai, `age<0`, không phải tương tác có thể xảy ra trước booking.
6. View Social cách 0,01 ngày không đủ viewability; view Display cách 0,75 ngày được xét tiếp, nếu không có click eligible.
7. Hai event có **touch_id riêng** và timestamp riêng. Retry là delivery lặp **cùng ID**, không phải mọi click của cùng user.
8. Để giữ mẫu số **confirmed=30**, báo unattributed, tránh selection chỉ trên booking đã match.
9. C1_V1: **Display view** 0,3d; C7_V1: **Search click** 1,5d.
10. C1_V1: **Social view** 0,5d; C7_V1: **Search click** 3d.
11. C1_V1: **unattributed**; C7_V1: **Search click** 6d; C1_V7: **Display view** 2d.
12. C7_V1: **Search click** đúng 7d; C1_V7: **Social view** 6d.
13. Vì chính sách **click-priority**, Social click 0,1d thắng view Display 0,05d.
14. C1_V1: **Display view** 0,2d; C7_V1: **Social click** 1,2d (gần nhất trong hai clicks).
15. C1_V1: **Social view** 0,1d; C7_V1: **Search click** 2d.
16. B17 **view đúng 1d**, B18 **click đúng 1d**, B19 **click đúng 7d**, B30 **view đúng 7d**.
17. C1_V0: **8 attributed**, **22 unattributed**.
18. C7_V0: **16 attributed**, đều **16 click-credit**.
19. C1_V1: **8 click-credit, 13 view-credit, 9 unattributed**, tổng 21 attributed.
20. C7_V1: **Search 9, Display 6, Social 9**, tổng 24 attributed.
21. C7_V7: **28 attributed**, **16 click-credit**, **12 view-credit**, **2 unattributed**.
22. **+4** booking mới có credit: **B10, B11, B29, B30**.
23. Attributed **21→24 (+3)**; click-credit **8→16 (+8)**; view-credit **13→8 (−5)**.
24. **B03, B04, B13, B15, B25**.
25. Những booking có view được credit ở click window ngắn có thể **chuyển sang kênh click** ở cửa sổ dài; credit không phải khách/booking mới.
26. Tập booking match eligible touch chỉ được mở rộng khi windows mở, không loại touch cũ; vì vậy tập IDs có attribution mới chứa tập cũ. **Credit channel có thể đổi**.
27. **Không tự áp**; source, invalid view, identity, conversion universe, lag hoặc model đã khác, nên không còn cùng bài toán set inclusion.
28. **59 raw touch deliveries**, **57 logical touch IDs**, **56 production touches**, **55 viewable/valid touches theo policy** (một view invalid).
29. **33 raw conversion deliveries**, **32 logical conversion IDs**, **30 confirmed production booking IDs**.
30. B16 có thể nhận **click-credit giả** dù touch hợp lệ duy nhất ở production xảy ra sau booking.
31. Trước khi booking xảy ra, touch không thể biết conversion ID tương lai. Join theo identity và thời gian ở bước attribution, tránh leakage.
32. Một conversion có thể có nhiều touches. `COUNT(*)` ngay sau join đếm candidate rows; phải chọn một winner/conversion/config hoặc tính fractional weights.
33. Điều kiện trong `WHERE` có thể loại các booking không có touch sau `LEFT JOIN`; đặt trong `ON` giữ hàng NULL cho unattributed.
34. **80% của 30 confirmed booking IDs có ít nhất một eligible touch được mô hình single-credit chọn**. Không có nghĩa ads gây ra 80% booking.
35. C7_V1: attributed CPA **500.000 VND**, attributed ROAS **1,2**; C7_V7: CPA khoảng **428.571 VND**, attributed ROAS **1,4**. Spend/revenue mỗi booking là **giả định riêng**.
36. Không có spend thật/booking thật tăng; chỉ denominator attribution credit tăng vì view window dài hơn.
37. Touch cuối cohort phải được quan sát qua **t_touch+7 ngày+ingest/settlement lag**, không chỉ 1 ngày; nếu không sẽ right-censor dài hạn.
38. Ví dụ conversion_id dedup, booked status, prod/staging, viewability, click definition, touch before conversion, age boundaries, identity consent, late ingestion, mapping version, no many-to-many fanout.
39. Thiếu identity cross-device, không có consent/cookie, touch cũ hơn window hoặc thiếu source tracking; unattributed không chứng minh ads không có tác động.
40. Randomize eligible users hoặc geo theo thiết kế, treatment có ad eligibility, control holdout; primary confirmed bookings per assigned unit trong horizon đủ mature, ITT theo assignment; guardrails complaints, spend/frequency, cancellation.
41. Thấy ad thật là biến có thể chịu ảnh hưởng của auction và hành vi/ý định người dùng sau assignment; lọc theo exposure có thể phá cân bằng ngẫu nhiên.
42. Card confirmed **30**, bảng sáu configs, click/view/unattributed, Search/Display/Social, lag distribution, data maturity, QA và nhãn **credited not incremental**.
43. Thiếu spend, reach, booking quality, margins và baseline demand; số credit phụ thuộc window/priority chứ chưa đo incremental efficiency.
44. Ví dụ: “Chúng tôi so sánh hai cấu hình trên **cùng 30 confirmed bookings mô phỏng** và cùng nguồn touch/identity/snapshot. Ở **C7_V1**, hệ thống gán công **24** booking, gồm 16 click và 8 view. Khi mở view window lên 7 ngày ở **C7_V7**, số booking được gán công lên **28**, gồm 16 click và 12 view. Bốn booking mới nhận view credit là B10, B11, B29, B30, trong khi backend vẫn xác nhận **30 booking như cũ**. Sự gia tăng attributed bookings này là **thay đổi quy tắc đo**, không phải uplift bán hàng. Cần công bố config version, kiểm viewability/identity/maturity và restate các kỳ trước nếu so time series. Muốn biết quảng cáo có thực sự tạo thêm đơn, phải thực hiện holdout/lift study hoặc thiết kế nhân quả đáng tin.”

## 35. Checklist trước khi đọc báo cáo hậu nhấp và hậu xem

- [ ] Đã phân biệt **confirmed conversion, attributed conversion và incremental conversion**.
- [ ] Unit phân tích là **conversion_id** đúng nghiệp vụ, không phải touch row.
- [ ] Conversion status, cancellation/refund policy, transaction dedup rõ ràng.
- [ ] Cùng conversion universe khi so các cửa sổ.
- [ ] Touch event type click/view có contract và validity rõ.
- [ ] Viewable impression khác served impression; chỉ dùng view đủ điều kiện.
- [ ] Touch ID retry được dedupe mà không xóa touch thật khác ID.
- [ ] `occurred_at` có timezone/clock QA, không lẫn `received_at`.
- [ ] Touch phải **trước conversion** và nằm trong interval đã định.
- [ ] Đã test touch **đúng biên 1d và 7d**.
- [ ] Config `V0` thật sự tắt view-through credit.
- [ ] Click/view windows được ghi rõ theo giờ 24h hoặc lịch ngày.
- [ ] Model phân xử **click-priority, last touch hoặc multi-touch** được nêu cụ thể.
- [ ] Khi click window đổi, view-credit có thể giảm do click chiếm credit.
- [ ] Mỗi booking tối đa **một winner** trong single-credit.
- [ ] Với fractional model, weight per conversion được đối soát theo policy.
- [ ] `attributed+unattributed=confirmed` với từng config.
- [ ] `click_credit+view_credit=attributed`.
- [ ] Tổng các kênh không vượt confirmed nếu đang dùng single-credit.
- [ ] Báo được những booking **newly credited** vs **reassigned** khi đổi config.
- [ ] Có config ID, model version, effective date và snapshot.
- [ ] Không so exports khác time cutoff/identity source như cùng phép thử.
- [ ] Có source watermark, conversion settlement và ingest lag.
- [ ] Touch cohort đủ **max window + lag**, tránh censored conversion.
- [ ] Conversion-centered lookback không bị thiếu touch lịch sử.
- [ ] Cần identity/consent được phép để match cross-device, không suy user trái policy.
- [ ] Unattributed được ghi là “chưa match eligible touch”, không ép thành organic.
- [ ] Không cộng platform self-attribution claims thành backend unique bookings.
- [ ] Có thể xem touch-lag distribution và frequency, nhưng không gọi đó causal duration.
- [ ] Attribution ratio/CPA/ROAS nhạy với window, cần gắn definition trên dashboard.
- [ ] Không lấy số booking được quy gán tăng thành booking thật tăng.
- [ ] Không tự coi view-through là bằng chứng người đã nhìn/đồng ý với quảng cáo.
- [ ] Không tối ưu cửa sổ chỉ để đạt attributed ROAS mong muốn.
- [ ] Khi đổi cửa sổ, có kế hoạch restate/tránh break in series.
- [ ] Có xét purchase cycle, khác biệt kênh, mẫu số và độ phủ.
- [ ] Không đánh giá ngân sách từ attributed count nếu thiếu spend/quality và lift.
- [ ] Nếu hỏi **tác động**, có holdout/experiment với unit, ITT, MDE, guardrails.
- [ ] Không condition primary A/B trên người thực tế đã thấy hoặc click quảng cáo.
- [ ] Mọi số liệu trong bài được ghi là **mô phỏng**, không phải KPI thật.
- [ ] Memo kết luận tách **phép đo → chuyển credit → hạn chế → kiểm chứng nhân quả**.

**Ghi nhớ:** kéo dài cửa sổ sau nhấp hoặc sau xem mở rộng **tập điểm chạm đủ điều kiện nhận công**, không tự tạo booking. Trong ví dụ, từ `C7_V1` sang `C7_V7`, attributed bookings tăng **24→28** trong khi confirmed bookings giữ **30**; từ `C1_V1` sang `C7_V1`, click-credit tăng **8** nhưng view-credit giảm **5** vì click mới đủ điều kiện chiếm quyền credit. Muốn đánh giá chiến dịch đúng, hãy ghi đầy đủ cửa sổ và ưu tiên phân xử, giữ mẫu số/backend universe, kiểm dedup/viewability/identity/time maturity và xem độ nhạy trên nhiều cấu hình. Muốn kết luận quảng cáo **gây tăng chuyển đổi**, cần thiết kế đo incrementality đáng tin chứ không chỉ nhìn số chuyển đổi đã được quy gán.


