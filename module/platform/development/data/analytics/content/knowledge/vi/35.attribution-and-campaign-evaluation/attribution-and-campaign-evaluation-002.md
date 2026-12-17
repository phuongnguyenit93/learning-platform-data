# So sánh cách ghi nhận theo điểm chạm đầu, cuối và nhiều điểm chạm

Một khách thuê thấy quảng cáo tìm kiếm, vài ngày sau nhấp email gợi ý, rồi quay lại trực tiếp và xác nhận đặt phòng. **Kênh nào đã “tạo ra” booking?** Nếu chọn *điểm chạm đầu*, booking thuộc **paid search**. Nếu chọn *điểm chạm cuối*, nó thuộc **direct**. Nếu chia đều *ba điểm chạm*, mỗi kênh nhận **1/3 credit**.

Ba cách tính trên đều có thể nhất quán về mặt kỹ thuật nhưng **không tự xác định nguyên nhân** khách đặt phòng. Người dùng có thể đã có ý định thuê trước khi thấy quảng cáo, email có thể chỉ nhắc một việc họ vẫn sẽ làm và nhãn *direct* có thể phản ánh thói quen quay lại trang web. Vì thế, nhiệm vụ phân tích không phải “tìm mô hình attribution đúng tuyệt đối”, mà là **so sánh các giả định, bảo toàn giao dịch và giá trị, đo độ nhạy, rồi tách riêng câu hỏi nhân quả**.

Bài **“So sánh cách ghi nhận theo điểm chạm đầu, cuối và nhiều điểm chạm”** thuộc chương **Quy gán và đánh giá chiến dịch**, module **DATA_ANALYTICS**. Đúng định hướng chuyển câu hỏi kinh doanh thành kế hoạch phân tích có căn cứ, ta sẽ dùng **Python/pandas** để xây hành trình trước booking, tính *first-touch*, *last-touch*, *linear multi-touch*, *position-based multi-touch*, thử *time decay*, kiểm tra độ nhạy theo cửa sổ và trình bày các tỷ số giá trị giao dịch/chi tiêu quảng cáo.

**Toàn bộ tài khoản, điểm chạm, chiến dịch, chi phí và giá trị booking trong bài là dữ liệu giả định để học phương pháp.** Đây không phải kết quả hoạt động của một doanh nghiệp thực. Các ô Python là hướng dẫn thực hành và có assertion dự kiến; trong lượt biên soạn này **không chạy Python hoặc vòng Content QA chuyên môn STEP 6**.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, người học có thể:

1. Giải thích **attribution credit** là một **quy tắc phân bổ** chứ không phải bằng chứng về **incremental causal impact**.
2. Phân biệt **điểm chạm đầu trong cửa sổ** với **điểm chạm đầu tiên trong đời khách hàng**.
3. Phân biệt **điểm chạm cuối** với **điểm chạm cuối không tính direct**.
4. Định nghĩa **eligible touch**, loại click sau booking, impression thụ động và sự kiện ngoài lookback khi policy yêu cầu.
5. Sử dụng đúng **đơn vị booking**, **đơn vị touch event** và **đơn vị channel**.
6. Xác định **identity scope**, timezone, lookback window và snapshot cutoff trước khi ghép dữ liệu.
7. Tính **first-touch** và **last-touch** cho cùng một tập đơn hàng.
8. Tính **linear multi-touch** chia đều theo từng **điểm chạm hợp lệ**, cộng lại khi một channel xuất hiện nhiều lần.
9. Tính **position-based 40/20/40** có xử lý minh bạch hành trình một hoặc hai điểm chạm.
10. Hiểu **time-decay weighting** là một giả định thêm, không phải causal model.
11. Kiểm tra tính **bảo toàn credit và giá trị** theo từng booking và toàn mô hình.
12. Giữ **UNATTRIBUTED** thành một nhóm rõ ràng thay vì làm mất giá trị giao dịch không nối được touch.
13. Giải thích vì sao **fractional booking credit** khác **unique bookings** hoặc **unique buyers**.
14. So sánh **net booking value/spend** của kênh trả phí giữa các mô hình mà không gọi nhầm đó là incremental ROI.
15. Phân tích nhạy cảm với lookback **7, 30, 45 ngày** và policy **direct included/excluded**.
16. Kiểm tra **event retry, touch duplication, post-conversion leakage, identity lỗi, UTM missing, consent và data lateness**.
17. Thiết kế báo cáo với **model version, attributed scope, unassigned value, cỡ mẫu và nguồn dữ liệu**.
18. Đề xuất **holdout/lift test** phù hợp để biết quảng cáo có làm tăng booking hay không.

## 2. Trước tiên: attribution đo điều gì?

### 2.1. Câu hỏi đúng của bài

> “Với những booking đã xác nhận, trong 30 ngày trước booking có các điểm chạm hợp lệ nào? Nếu ghi **100% booking về điểm chạm đầu, điểm chạm cuối, hoặc chia credit theo nhiều điểm chạm**, số booking credit và giá trị giao dịch phân bổ cho từng kênh đổi như thế nào?”

Để trả lời phải chốt:

- **Outcome:** một booking đã `confirmed`, duy nhất theo `booking_id`.
- **Thời điểm outcome:** `booking_at_utc`, không phải ngày event vào warehouse.
- **Đơn vị phân bổ:** **mỗi booking**; nếu một user có ba booking, xử lý ba outcome riêng.
- **Điểm chạm:** một sự kiện tương tác có event ID và user ID được phép nối.
- **Cửa sổ chính:** **[booking_at − 30 ngày, booking_at)**. Touch đúng biên trái **được tính**; touch đúng lúc hoặc sau booking **không được tính**.
- **Mô hình:** first / last / linear / position-based.
- **Tiền:** `paid_vnd - refunded_vnd` đã xác nhận tại snapshot, dùng làm **net booking value**, **không phải** doanh thu/lợi nhuận của nền tảng.
- **Giá trị không thể phân bổ:** nằm ở **UNATTRIBUTED**, không ép về direct hay kênh bất kỳ.

### 2.2. Attribution ≠ incrementality

Giả sử mô hình last-touch ghi **3 triệu VND** cho direct, còn first-touch chỉ ghi **0,8 triệu VND**. Không có khách nào mua thêm và tổng tiền không đổi; chỉ có **sổ phân bổ** khác nhau.

Tương tự, một kênh được ghi **4,8 triệu VND first-touch** không có nghĩa việc tắt kênh đó sẽ khiến doanh nghiệp **mất đúng 4,8 triệu VND**. Để ước lượng khoản mất thêm do tắt quảng cáo, cần counterfactual: nhóm tương đương **không tiếp xúc hoặc không được nhắm quảng cáo**, được so sánh qua thiết kế nhân quả.

| Câu hỏi | Dữ liệu/phương pháp phù hợp | Điều không được kết luận |
| --- | --- | --- |
| Booking nào có touch hợp lệ trước đó? | Deterministic event/booking linking | Touch chắc chắn gây booking |
| Value được chia cho kênh nào theo rule? | First/last/linear/position attribution | Kênh đó tạo toàn bộ giá trị incremental |
| Vì sao hai báo cáo ROAS khác? | Đối soát lookback, credit rule, tiền, identity | Có một bên chắc chắn đo sai hiệu quả nhân quả |
| Campaign A thực sự làm tăng bao nhiêu booking? | Randomized holdout/geo lift hoặc causal design phù hợp | Suy từ số attributed bookings |
| Chi phí có thêm booking là bao nhiêu? | Incremental spend / incremental bookings | Lấy paid spend / credited bookings và gọi incremental CPA |

### 2.3. Hai loại “nhiều điểm chạm”

Có ít nhất hai thiết kế thường cùng được gọi *multi-touch*:

1. **Event-level multi-touch:** mỗi touch event nhận một trọng số rồi **cộng credit theo channel**. Nếu một người nhấp paid search **hai lần** và email một lần, chia đều cho ba touch sẽ cho paid search **2/3**, email **1/3**.
2. **Unique-channel multi-touch:** trước tiên gom mỗi channel thành một node, rồi chia đều giữa các channel. Hành trình trên sẽ cho search **1/2**, email **1/2**.

**Không dùng chung nhãn “linear attribution” mà giấu khác biệt này.** Trong bài, mô hình chính là **linear theo event**, nên một channel có nhiều touch hợp lệ có thể nhận nhiều credit hơn. Cần chống retry, spam và touch stuffing trước khi cho số lần chạm trở thành trọng số.

## 3. Hợp đồng dữ liệu và nguyên tắc thời gian

### 3.1. Mốc phân tích

| Thuộc tính | Giá trị giả định | Ràng buộc |
| --- | --- | --- |
| **Ngày của tám booking** | 30/11/2026 **12:00 UTC** | Một thời điểm để dễ tính offset |
| **Snapshot** | 05/12/2026 **00:00 UTC** | Booking và touch đã phát sinh trước snapshot |
| **Lookback chính** | **30 ngày** | Từ 31/10 12:00 tới **trước** 30/11 12:00 |
| **Sensitivity** | 7 và 45 ngày | Thay lookback, giữ outcome và trạng thái |
| **Eligible touch event types** | `paid_click`, `email_click`, `direct_session` | Chỉ tương tác đã định nghĩa |
| **Loại khỏi attribution** | `ad_impression`, touch sau booking, ngoài window, retry trùng ID | Không tự gán view-through |
| **Booking status** | `confirmed` | `cancelled` không thuộc outcome |
| **Identity** | Verified `user_id` nhất quán | Không tự ghép qua IP/fingerprint |
| **Đơn vị value** | VND | Không gộp tiền tệ khác |
| **Direct** | **Có tính** trong first/last/multi chính | Đánh giá bản không tính direct riêng |
| **Không có eligible touch** | **UNATTRIBUTED** | Không điền direct mặc định |
| **Media spend** | PS 800.000, SO 600.000 VND | Email/direct không có media cost trong bảng |

**Công thức hợp lệ của touch \(j\) đối với booking \(i\):**

\[
\boxed{
eligible_{ij}
=
\mathbf{1}\bigl(
user_j=user_i,\
type_j\in\mathcal{T},\
t_i-30d\le t_j<t_i
\bigr).
}
\]

Trong production còn cần quy tắc consent, click-ID validity, device graph, anti-bot và nguồn timestamp chuẩn. **Cùng `user_id` và gần thời gian booking là điều kiện đủ của ví dụ dựng, không tự bảo đảm attribution thật** nếu một account dùng chung cho nhiều người hoặc phát sinh nhiều checkout cùng lúc.

### 3.2. Các bảng và grain

| Bảng | Grain | Primary key | Mục đích |
| --- | --- | --- | --- |
| `booking_ledger` | Một **booking nghiệp vụ** | `booking_id` | Source of truth outcome/value |
| `raw_touches` | Một log gửi tới pipeline | Bản ghi ingestion | Có retry |
| `touches_canonical` | Một **touch event logic** | `touch_id` | Dedupe retry, giữ các touch thực sự |
| `eligible_booking_touches` | Một cặp **booking × touch** hợp lệ | `booking_id, touch_id` | Đầu vào mọi attribution model |
| `credit_ledger` | Một cặp **model × booking × touch** | Model + booking + touch | Trọng số và value credit |
| `channel_report` | Một cặp **model × channel** | Model + channel | So sánh các mô hình |
| `media_spend` | Một channel/campaign trong scope | `channel` ở demo | Cost, không được nhân theo số touch |

**Không join media spend trực tiếp vào 18 touch rows rồi cộng spend**: mỗi touch thuộc PS sẽ nhân lại cùng 800.000 VND. Quy trình đúng: **tính credit theo booking rồi aggregate channel, sau đó mới nối bảng chi phí riêng**.

### 3.3. Ý nghĩa của trực tiếp (direct) và không xác định (unknown)

- **DIR/direct:** sự kiện `direct_session` được instrument hợp lệ, channel đã được xác định theo taxonomy bài.
- **UNATTRIBUTED:** booking **không có touch đủ điều kiện** trong cửa sổ/identity scope.
- **UNKNOWN source:** có event nhưng không đủ bằng chứng về nguồn (ví dụ UTM bị mất); tùy contract cần bucket riêng, **không mặc định là DIR**.
- **Organic/owned email:** có thể tham gia credit nhưng bảng paid media không có spend tương ứng; **không suy tổng chi phí bằng 0**.

## 4. Bộ dữ liệu giả định: tám booking, 18 eligible touches

### 4.1. Booking ledger

Tại 30/11/2026 12:00 UTC, có **8 booking confirmed**, mỗi booking từ một user khác nhau (u01–u08). Thêm một booking **B09** ở trạng thái `cancelled` để kiểm tra bộ lọc.

| Booking | User | Status | Paid VND | Refund VND | Net booking value |
| --- | --- | --- | ---: | ---: | ---: |
| **B01** | u01 | confirmed | 2.000.000 | 0 | **2.000.000** |
| **B02** | u02 | confirmed | 1.200.000 | 0 | **1.200.000** |
| **B03** | u03 | confirmed | 2.000.000 | **200.000** | **1.800.000** |
| **B04** | u04 | confirmed | 900.000 | 0 | **900.000** |
| **B05** | u05 | confirmed | 1.500.000 | 0 | **1.500.000** |
| **B06** | u06 | confirmed | 800.000 | 0 | **800.000** |
| **B07** | u07 | confirmed | 1.000.000 | 0 | **1.000.000** |
| **B08** | u08 | confirmed | 2.500.000 | 0 | **2.500.000** |
| **B09** | u09 | **cancelled** | 400.000 | 400.000 | **Loại khỏi outcome** |
| **Tổng confirmed** | **8 users** | | **11.900.000** | **200.000** | **11.700.000** |

Tổng **11,7 triệu VND** chỉ là giá trị giao dịch sau hoàn ở snapshot. Nếu nền tảng chỉ hưởng phí dịch vụ của một booking, đây **không phải platform revenue**; chưa có take rate/cost-to-serve nên không suy profit.

### 4.2. Hành trình trước booking

Ký hiệu:

- **PS** = paid search;
- **SO** = paid social;
- **EM** = owned email;
- **DIR** = direct;
- **−k ngày** = touch xảy ra **k ngày trước booking**;
- Mỗi ký hiệu trong đường đi là **một touch event riêng**, trừ khi ghi chú.

| Booking | Eligible touches trong 30 ngày (theo thời gian tăng dần) | N touch | Value VND |
| --- | --- | ---: | ---: |
| **B01** | **PS(−20) → EM(−5) → DIR(−1)** | 3 | **2.000.000** |
| **B02** | **SO(−10) → PS(−2)** | 2 | **1.200.000** |
| **B03** | **PS(−21) → PS(−7) → EM(−1)** | 3 | **1.800.000** |
| **B04** | **SO(−4)** | 1 | **900.000** |
| **B05** | **EM(−14) → SO(−4) → PS(−1)** | 3 | **1.500.000** |
| **B06** | **DIR(−9) → SO(−1)** | 2 | **800.000** |
| **B07** | **PS(−15) → EM(−10) → SO(−3) → DIR(−1)** | 4 | **1.000.000** |
| **B08** | **Không có eligible touch 30 ngày** | 0 | **2.500.000** |
| **Tổng có thể phân bổ** | **7 booking** | **18 touches** | **9.200.000** |

Ngoài 18 touch hợp lệ ở trên, event log còn có:

- **T19:** PS của u08 **40 ngày trước booking** ⇒ **ngoài lookback 30 ngày**.
- **T20:** EM của u02 **1 ngày sau booking** ⇒ **post-conversion**, không thể gán cho booking trước đó.
- **T21:** `ad_impression` của u04 2 ngày trước booking ⇒ không thuộc loại interaction được phép.
- **Một retry của T07**, cùng `touch_id` PS ở hành trình B03 ⇒ phải dedupe, không biến 2 lần nhấp search thật thành 3 lần.

Vì vậy:

\[
\boxed{
22\ \text{raw touch rows}
\to21\ \text{canonical touch events}
\to18\ \text{eligible booking–touch pairs}.
}
\]

Booking B08 vẫn thuộc tổng confirmed **11,7 triệu**, nhưng không nằm trong **9,2 triệu có thể phân bổ** ở lookback 30 ngày. Khi cần đối soát toàn bộ ledger, giữ:

\[
\boxed{
11{,}7
=9{,}2\ (\text{attributed})+
2{,}5\ (\text{UNATTRIBUTED})
\quad\text{triệu VND}.
}
\]

### 4.3. Media spend giả định

| Kênh | Chi tiêu media ghi nhận | Scope |
| --- | ---: | --- |
| **PS / paid search** | **800.000 VND** | Paid media |
| **SO / paid social** | **600.000 VND** | Paid media |
| **EM / email** | **NA** | Owned channel; chưa có dữ liệu chi phí gửi/vận hành |
| **DIR / direct** | **NA** | Không có spend tương ứng trong media ledger |
| **Tổng paid** | **1.400.000 VND** | Chỉ PS+SO |

Bảng spend chỉ là **hai số chi phí tổng trong scope minh họa**, không có cơ sở tách chúng thành từng touch. Không nhân chi phí vào từng điểm chạm và cộng lại.

## 5. Mô hình 1: ghi nhận điểm chạm đầu (*first-touch*)

### 5.1. Định nghĩa toán học

Với booking \(i\) có tập touch hợp lệ \(J_i\) được sắp theo thời gian, first-touch chọn touch có thời gian nhỏ nhất; nếu timestamp bằng nhau, dùng `touch_id` để tạo thứ tự tất định:

\[
w_{ij}^{first}
=
\begin{cases}
1,& j=\operatorname{argmin}_{k\in J_i}(t_k,\mathrm{id}_k),\\
0,&\text{còn lại}.
\end{cases}
\]

Chỉ có giá trị khi \(J_i\ne\varnothing\). Nếu không có eligible touch, để booking vào **UNATTRIBUTED**, không cưỡng ép về first paid touch ngoài cửa sổ.

### 5.2. Gán từng booking

| Booking | Điểm chạm đầu | Kênh nhận 100% | Net value ghi nhận |
| --- | --- | --- | ---: |
| B01 | PS−20 | **PS** | 2.000.000 |
| B02 | SO−10 | **SO** | 1.200.000 |
| B03 | PS−21 | **PS** | 1.800.000 |
| B04 | SO−4 | **SO** | 900.000 |
| B05 | EM−14 | **EM** | 1.500.000 |
| B06 | DIR−9 | **DIR** | 800.000 |
| B07 | PS−15 | **PS** | 1.000.000 |
| B08 | Không có | **UNATTRIBUTED** | 2.500.000 |

Gộp bảy booking có touch:

| Channel | Booking credit | Net value first-touch |
| --- | ---: | ---: |
| **PS** | **3,00** | **4.800.000** |
| **SO** | **2,00** | **2.100.000** |
| **EM** | **1,00** | **1.500.000** |
| **DIR** | **1,00** | **800.000** |
| **Tổng attributed** | **7,00** | **9.200.000** |

**Điểm mạnh:** cho biết nguồn tương tác sớm nhất **trong lịch sử được quan sát và lookback đã chốt**, hữu ích khi nghiên cứu khám phá/khởi đầu hành trình.

**Giới hạn:** bỏ qua các lần tương tác sau, không chắc là *first-ever touch* nếu mất lịch sử, đăng nhập muộn hoặc khách đã biết sản phẩm trước lookback. First-touch là **một quy tắc ghi sổ**, không tự chứng minh marketing tạo nhận biết hay nhu cầu.

## 6. Mô hình 2: ghi nhận điểm chạm cuối (*last-touch*)

### 6.1. Định nghĩa

Last-touch chọn eligible touch cuối cùng **trước booking**:

\[
w_{ij}^{last}
=
\begin{cases}
1,&j=\operatorname{argmax}_{k\in J_i}(t_k,\mathrm{id}_k),\\
0,&\text{còn lại}.
\end{cases}
\]

Trong contract chính, **DIR vẫn là eligible touch** và **không bị tự loại** khỏi lựa chọn cuối cùng.

### 6.2. Phân bổ

| Booking | Điểm cuối | Kênh nhận 100% | Net value |
| --- | --- | --- | ---: |
| B01 | DIR−1 | **DIR** | 2.000.000 |
| B02 | PS−2 | **PS** | 1.200.000 |
| B03 | EM−1 | **EM** | 1.800.000 |
| B04 | SO−4 | **SO** | 900.000 |
| B05 | PS−1 | **PS** | 1.500.000 |
| B06 | SO−1 | **SO** | 800.000 |
| B07 | DIR−1 | **DIR** | 1.000.000 |
| B08 | Không có | **UNATTRIBUTED** | 2.500.000 |

| Channel | Booking credit | Net value last-touch |
| --- | ---: | ---: |
| **PS** | **2,00** | **2.700.000** |
| **SO** | **2,00** | **1.700.000** |
| **EM** | **1,00** | **1.800.000** |
| **DIR** | **2,00** | **3.000.000** |
| **Tổng attributed** | **7,00** | **9.200.000** |

Last-touch dễ giải thích, gần điểm quyết định cuối nhưng **thiên về các kênh cuối hành trình**. Khi người dùng đã biết thương hiệu quay lại trực tiếp, DIR có thể nhận credit lớn dù paid/owned touch trước đó hỗ trợ khám phá.

**“Last non-direct”** là một **policy riêng**: bỏ DIR khi chọn điểm cuối; chỉ fallback sang DIR hoặc UNATTRIBUTED khi không còn touch khác theo rule. Trong ví dụ, bỏ DIR rồi tính lại last-touch khiến B01 chuyển từ DIR→EM, B07 DIR→SO, nên kết quả không còn như bảng trên.

## 7. Mô hình 3: chia đều từng điểm chạm (*linear event-level multi-touch*)

### 7.1. Quy tắc

Nếu booking có \(n_i\) eligible touch events, mỗi touch nhận:

\[
\boxed{
w^{linear}_{ij}=\frac1{n_i},\qquad
\sum_{j\in J_i}w^{linear}_{ij}=1.
}
\]

Số credit của channel \(c\) cho booking \(i\) là:

\[
\boxed{
W_{ic}=\sum_{j\in J_i:\,\mathrm{channel}(j)=c}w_{ij}.
}
\]

Như vậy **một channel xuất hiện hai lần** sẽ nhận tổng trọng số của hai touch, không bị co lại thành một channel độc nhất.

### 7.2. Chia credit theo hành trình

| Booking | Credit theo channel | Tổng credit |
| --- | --- | ---: |
| **B01** | PS 1/3, EM 1/3, DIR 1/3 | 1 |
| **B02** | SO 1/2, PS 1/2 | 1 |
| **B03** | **PS 2/3**, EM 1/3 | 1 |
| **B04** | SO 1 | 1 |
| **B05** | EM 1/3, SO 1/3, PS 1/3 | 1 |
| **B06** | DIR 1/2, SO 1/2 | 1 |
| **B07** | PS 1/4, EM 1/4, SO 1/4, DIR 1/4 | 1 |

B03 có **hai touch PS thật** trong 30 ngày và một EM, nên **PS nhận 2/3 của 1,8 triệu = 1,2 triệu VND**, còn EM **600.000 VND**. Nếu có retry T07 không được loại, PS sẽ bị tính **3/4 thay vì 2/3**: một lỗi logging làm credit đổi dù hành vi khách không đổi.

### 7.3. Kết quả linear

| Channel | Fractional booking credit | Net value credit |
| --- | ---: | ---: |
| **PS** | **25/12 ≈ 2,0833** | **3.216.667 VND** |
| **SO** | **31/12 ≈ 2,5833** | **2.650.000 VND** |
| **EM** | **5/4 = 1,2500** | **2.016.667 VND** |
| **DIR** | **13/12 ≈ 1,0833** | **1.316.667 VND** |
| **Tổng** | **7,0000** | **9.200.000 VND** |

Những VND có phần thập phân được **làm tròn để trình bày**. Trong code phải tính trên số chưa làm tròn và chỉ làm tròn sau khi aggregate; nếu mỗi touch được làm tròn VND riêng trước khi cộng, tổng có thể lệch vài đồng.

**Ưu điểm:** không vứt bỏ intermediate touch và có tính bảo toàn.

**Giới hạn:** ngầm coi **mọi touch hợp lệ có giá trị credit như nhau**, có thể tạo động lực *touch stuffing*, nhạy với tracking density và channel có nhiều event. **Không phải ước lượng tầm quan trọng nhân quả** của mỗi touch.

## 8. Mô hình 4: trọng số theo vị trí (*position-based*)

### 8.1. Quy tắc 40/20/40 của bài

Với \(n_i\ge3\):

- **40%** cho touch đầu;
- **40%** cho touch cuối;
- **20%** chia đều cho \(n_i-2\) touch giữa.

Nếu **2 touches**: **50/50**; nếu **1 touch**: **100%**. Như vậy:

\[
w_{ij}^{position}=
\begin{cases}
1,&n_i=1,\\
1/2,&n_i=2,\\
0{,}4,&n_i\ge3\text{ và }j\text{ là đầu/cuối},\\
0{,}2/(n_i-2),&n_i\ge3\text{ và }j\text{ ở giữa}.
\end{cases}
\]

Đối với B03, vị trí **PS→PS→EM**:

- PS đầu 40% + PS giữa 20% ⇒ **PS 60%**;
- EM cuối 40% ⇒ **EM 40%**.

Với B07 có bốn điểm chạm, thứ tự **PS→EM→SO→DIR** nhận lần lượt **40%/10%/10%/40%**.

### 8.2. Tổng giá trị theo position-based

| Channel | Fractional credit | Net value credit |
| --- | ---: | ---: |
| **PS** | **2,30** | **3.480.000** |
| **SO** | **2,30** | **2.300.000** |
| **EM** | **1,10** | **1.820.000** |
| **DIR** | **1,30** | **1.600.000** |
| **Tổng** | **7,00** | **9.200.000** |

**40/20/40 là policy của ví dụ**, không phải tham số đã được học từ kết quả kinh doanh. Nó đặt niềm tin tương đối cao vào đầu và cuối hành trình; nếu customer journey dài và các touch giữa thật sự mang thông tin hữu ích, policy có thể không phù hợp.

## 9. Bảng so sánh: cùng booking, bốn kết quả kênh

### 9.1. Net booking value được gán (triệu VND)

| Mô hình | PS | SO | EM | DIR | Tổng attributed | UNATTRIBUTED |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **First** | **4,80** | 2,10 | 1,50 | 0,80 | **9,20** | **2,50** |
| **Last** | **2,70** | 1,70 | 1,80 | **3,00** | **9,20** | **2,50** |
| **Linear (touch)** | **3,2167** | **2,6500** | 2,0167 | 1,3167 | **9,20** | **2,50** |
| **Position 40/20/40** | **3,48** | **2,30** | **1,82** | **1,60** | **9,20** | **2,50** |

**UNATTRIBUTED vẫn 2,50 triệu VND** vì B08 không có eligible touch ở lookback 30 ngày. Với mỗi mô hình:

\[
\boxed{
\sum_{c\in\{PS,SO,EM,DIR\}}V_{c}^{model}
=9{,}2\ \text{triệu},
}
\]

\[
\boxed{
\sum_c V_c^{model}+V_{\mathrm{unattributed}}
=11{,}7\ \text{triệu}.
}
\]

Nếu một mô hình làm tổng vượt **11,7 triệu**, có khả năng đã **gán 100% booking cho nhiều channel mà không normalize**, nhân row qua join hoặc tính trùng booking. Nếu tổng thấp hơn **11,7 triệu** mà không có bucket/loại trừ minh bạch, report đã làm mất giá trị giao dịch.

### 9.2. Số booking credit và số buyer không phải nhau

| Mô hình | PS credit | SO credit | EM credit | DIR credit | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: |
| First | 3,0000 | 2,0000 | 1,0000 | 1,0000 | **7** |
| Last | 2,0000 | 2,0000 | 1,0000 | 2,0000 | **7** |
| Linear | 2,0833 | 2,5833 | 1,2500 | 1,0833 | **7** |
| Position | 2,3000 | 2,3000 | 1,1000 | 1,3000 | **7** |

**2,0833 fractional bookings ở PS theo linear** là **tổng trọng số của nhiều booking**, không có nghĩa 2,0833 người hay 2,0833 đơn nghiệp vụ đã được tạo.

Trong dữ liệu demo, mỗi booking từ một user riêng nên **8 confirmed bookings = 8 confirmed buyers**; điều này **không phải giả định chung**. Nếu một user có hai booking, **booking credits** vẫn phân bổ theo hai đơn, còn unique buyers phải được dedupe riêng.

### 9.3. Chi phí và chỉ số giá trị giao dịch theo quảng cáo

Chỉ hai kênh **PS** và **SO** có media spend trong bảng:

| Mô hình | PS: net booking value / 0,8m | SO: net booking value / 0,6m | Tổng paid value / 1,4m |
| --- | ---: | ---: | ---: |
| **First** | **6,00×** | **3,50×** | **4,93×** |
| **Last** | **3,375×** | **2,833×** | **3,14×** |
| **Linear** | **4,021×** | **4,417×** | **4,19×** |
| **Position** | **4,35×** | **3,833×** | **4,13×** |

Tổng paid attributed value theo mô hình lần lượt là **6,90m**, **4,40m**, **5,8667m**, **5,78m**. Chênh lệch so với **9,20m attributed total** nằm ở phần credit của **EM/DIR**, không phải booking bị mất.

**Thứ hạng paid có thể đảo:** first và last cho PS cao hơn SO, nhưng **linear cho SO cao hơn PS** theo tỷ số value/spend. Điều này **không chứng minh** paid social bất ngờ trở nên hiệu quả hơn; mô hình chỉ thay cách ghi nhận credit. Không nên chọn model sau khi nhìn kênh nào “thắng”.

**Không gọi các tỷ số này là incremental ROAS hoặc ROI.** Tử số là **giá trị giao dịch attributed**, không phải phí nền tảng, margin hay giá trị incremental.

## 10. Những giả định thay đổi kết quả

### 10.1. Lookback 7, 30 và 45 ngày

Giữ nguyên **8 booking confirmed** và snapshot, chỉ thay cửa sổ:

| Lookback | Số eligible booking–touch pairs | Booking có touch | Attributed net value | B08 |
| --- | ---: | ---: | ---: | --- |
| **7 ngày** | **11** | **7** | **9,20m** | Không có touch |
| **30 ngày** | **18** | **7** | **9,20m** | Không có touch |
| **45 ngày** | **19** | **8** | **11,70m** | PS−40 được tính |

Trong 7 ngày, B01 chỉ còn **EM−5 và DIR−1**, không còn PS−20. B05 chỉ còn SO−4 và PS−1. B07 chỉ còn SO−3 và DIR−1. Kết quả first-touch **khác ngay cả khi tổng value attributed vẫn 9,20m**:

| Lookback | First PS | First SO | First EM | First DIR |
| --- | ---: | ---: | ---: | ---: |
| 7 ngày | **3,0m** | **4,2m** | **2,0m** | **0** |
| 30 ngày | **4,8m** | **2,1m** | **1,5m** | **0,8m** |
| 45 ngày | **7,3m** | **2,1m** | **1,5m** | **0,8m** |

Ở 7 ngày, **last-touch không đổi** so với 30 vì các điểm cuối của bảy booking đều xảy ra ≤7 ngày trước booking. Ở 45 ngày, B08 được phân về PS do touch −40 ngày; tỷ lệ attribution coverage tăng **7/8 → 8/8** nhưng không có booking mới nào xuất hiện.

### 10.2. Direct included vs last non-direct

Trong contract chính, DIR là eligible. Nếu đổi sang **last non-direct** và bỏ direct khi trong hành trình còn channel khác:

- B01: last từ DIR chuyển thành **EM** (2m);
- B07: last từ DIR chuyển thành **SO** (1m);
- B06: last vẫn **SO** (0,8m);
- Không còn booking nào gán DIR trong tập này.

Kết quả last non-direct (triệu VND):

| PS | SO | EM | DIR | Tổng |
| ---: | ---: | ---: | ---: | ---: |
| **2,70** | **2,70** | **3,80** | **0** | **9,20** |

Một báo cáo *last-touch* ghi DIR **3,0m**, báo cáo *last non-direct* ghi DIR **0** có thể **đều hợp lệ dưới hai rule khác nhau**. Cần ghi tên và policy chính xác trước khi so.

### 10.3. Chia theo touch hay theo unique channel

Với B03 **PS→PS→EM**, value 1,8 triệu:

| Cách linear | PS | EM | Tổng |
| --- | ---: | ---: | ---: |
| **Event-level (bài này)** | 2/3 = **1,2m** | 1/3 = **0,6m** | 1,8m |
| **Distinct-channel-level** | 1/2 = **0,9m** | 1/2 = **0,9m** | 1,8m |

Nếu tracking PS phát sinh click trùng do SDK nhưng người dùng không nhấp thêm, event-level weights có thể bị **phóng đại**. Dedupe **retry** là bắt buộc; với nhiều click thật nhưng chất lượng thấp, còn cần anti-fraud/cap hoặc một model giảm trọng số các lần chạm lặp. **Không đổi thuật toán âm thầm sau khi thấy kết quả.**

### 10.4. Time-decay weighting

Một model khác gán trọng số thô theo khoảng cách tới booking:

\[
r_{ij}=2^{-\Delta_{ij}/h},
\qquad
w_{ij}^{decay}=
\frac{r_{ij}}{\sum_{k\in J_i}r_{ik}},
\]

trong đó \(\Delta\) là **số ngày touch trước booking**, \(h>0\) là **half-life** (ví dụ **7 ngày**). Touch ở 1 ngày trước booking được ghi nhiều hơn touch ở 20 ngày trước booking. Trọng số **được normalize theo từng booking** để tổng bằng 1.

Half-life 7 ngày là **giả định do analyst chọn** trong bài, **không được suy ra từ dữ liệu**. Time decay có thể phù hợp với giả thuyết ảnh hưởng cuối hành trình mạnh hơn, nhưng **không ước lượng nhân quả** khi chưa có thí nghiệm hoặc mô hình phản thực tế.

## 11. Thực hành Python: tính và kiểm tra bốn mô hình

Các ô tự sinh dữ liệu, dùng **pandas, NumPy và matplotlib**, không cần file tải xuống. Chạy **theo thứ tự**. Tất cả assertions là kỳ vọng của ví dụ dựng và dành cho người học/STEP 6 kiểm chứng.

### Ô 1 — Định nghĩa mô hình, channel, chi phí và cutoff

~~~python
import numpy as np
import pandas as pd

BOOKING_AT = pd.Timestamp("2026-11-30T12:00:00Z")
AS_OF = pd.Timestamp("2026-12-05T00:00:00Z")
LOOKBACK_DAYS = 30
VERSION = "booking_touch_30d_first_last_linear_position_v1"

CHANNELS = ["PS", "SO", "EM", "DIR"]
MODELS = ["first", "last", "linear", "position"]
TOUCH_TYPES = {
    "paid_click", "email_click", "direct_session"
}

media_spend = pd.DataFrame({
    "channel": ["PS", "SO"],
    "media_spend_vnd": [800_000, 600_000],
})

assert BOOKING_AT < AS_OF
assert media_spend["media_spend_vnd"].sum() == 1_400_000
assert media_spend["channel"].is_unique
assert len(CHANNELS) == 4 and len(MODELS) == 4

print("Metric version:", VERSION)
print("Booking at:", BOOKING_AT)
print("Snapshot:", AS_OF)
~~~

Nếu một ứng dụng chạy nhiều thị trường và múi giờ, phải lưu timestamp **UTC aware**, dùng cùng thời gian tuyệt đối cho lookback; không tự dùng **số ngày lịch** khác nhau giữa client và booking backend.

### Ô 2 — Tạo booking ledger, giữ cancelled để audit

~~~python
booking_specs = [
    # booking, user, status, paid VND, refund VND
    ("B01", "u01", "confirmed", 2_000_000, 0),
    ("B02", "u02", "confirmed", 1_200_000, 0),
    ("B03", "u03", "confirmed", 2_000_000, 200_000),
    ("B04", "u04", "confirmed",   900_000, 0),
    ("B05", "u05", "confirmed", 1_500_000, 0),
    ("B06", "u06", "confirmed",   800_000, 0),
    ("B07", "u07", "confirmed", 1_000_000, 0),
    ("B08", "u08", "confirmed", 2_500_000, 0),
    ("B09", "u09", "cancelled",   400_000, 400_000),
]

bookings = pd.DataFrame(
    booking_specs,
    columns=[
        "booking_id", "user_id", "status",
        "paid_vnd", "refunded_vnd",
    ],
)
bookings["booking_at_utc"] = BOOKING_AT
bookings["net_vnd"] = (
    bookings["paid_vnd"] - bookings["refunded_vnd"]
)

confirmed = bookings.loc[
    bookings["status"].eq("confirmed")
    & bookings["booking_at_utc"].lt(AS_OF)
].copy()

assert len(bookings) == 9
assert bookings["booking_id"].is_unique
assert len(confirmed) == 8
assert confirmed["booking_id"].is_unique
assert confirmed["user_id"].is_unique  # chỉ đúng với demo
assert int(confirmed["paid_vnd"].sum()) == 11_900_000
assert int(confirmed["refunded_vnd"].sum()) == 200_000
assert int(confirmed["net_vnd"].sum()) == 11_700_000

print(confirmed[[
    "booking_id", "user_id", "net_vnd"
]].to_string(index=False))
~~~

**Một booking và một người mua không tự đồng nghĩa.** Dữ liệu demo chọn tám user khác nhau để kiểm tra phép tính dễ hơn; ở production một user có thể có nhiều booking, nên không mặc định `user_id` unique trong bảng confirmed.

### Ô 3 — Tạo 18 touch đủ điều kiện và ba touch ngoại lệ

~~~python
# (touch_id, user_id, channel, days_before_booking, event_type)
touch_specs = [
    ("T01", "u01", "PS", 20, "paid_click"),
    ("T02", "u01", "EM",  5, "email_click"),
    ("T03", "u01", "DIR", 1, "direct_session"),

    ("T04", "u02", "SO", 10, "paid_click"),
    ("T05", "u02", "PS",  2, "paid_click"),

    ("T06", "u03", "PS", 21, "paid_click"),
    ("T07", "u03", "PS",  7, "paid_click"),
    ("T08", "u03", "EM",  1, "email_click"),

    ("T09", "u04", "SO",  4, "paid_click"),

    ("T10", "u05", "EM", 14, "email_click"),
    ("T11", "u05", "SO",  4, "paid_click"),
    ("T12", "u05", "PS",  1, "paid_click"),

    ("T13", "u06", "DIR", 9, "direct_session"),
    ("T14", "u06", "SO",  1, "paid_click"),

    ("T15", "u07", "PS", 15, "paid_click"),
    ("T16", "u07", "EM", 10, "email_click"),
    ("T17", "u07", "SO",  3, "paid_click"),
    ("T18", "u07", "DIR", 1, "direct_session"),

    # Ngoài lookback 30 ngày, nhưng được tính nếu lookback 45:
    ("T19", "u08", "PS", 40, "paid_click"),

    # Event sau booking (days_before < 0), phải loại:
    ("T20", "u02", "EM", -1, "email_click"),

    # Impression thụ động, không thuộc eligible touch taxonomy:
    ("T21", "u04", "SO",  2, "ad_impression"),
]

touch_events = pd.DataFrame(
    touch_specs,
    columns=[
        "touch_id", "user_id", "channel",
        "days_before_booking", "event_type",
    ],
)
touch_events["touch_at_utc"] = (
    BOOKING_AT - pd.to_timedelta(
        touch_events["days_before_booking"], unit="D"
    )
)
touch_events["received_at_utc"] = (
    touch_events["touch_at_utc"]
    + pd.Timedelta(minutes=5)
)

assert len(touch_events) == 21
assert touch_events["touch_id"].is_unique
assert touch_events["channel"].isin(CHANNELS).all()
assert touch_events["touch_at_utc"].lt(AS_OF).all()

print(touch_events[[
    "touch_id", "user_id", "channel",
    "touch_at_utc", "event_type",
]].to_string(index=False))
~~~

**T19 có event thật nhưng ngoài 30 ngày**, T20 thật nhưng **sau booking**, T21 là impression mà policy này **không credit**. Không dùng một hàm lọc `event_time < AS_OF` để thay điều kiện **event_time < booking_time của từng outcome**.

### Ô 4 — Retry T07, dedupe theo touch ID

~~~python
retry = touch_events.loc[
    touch_events["touch_id"].eq("T07")
].copy()
assert len(retry) == 1

retry["received_at_utc"] += pd.Timedelta(hours=1)

raw_touches = (
    pd.concat([touch_events, retry], ignore_index=True)
    .sample(frac=1, random_state=35)
    .reset_index(drop=True)
)

stable_fields = [
    "user_id", "channel", "event_type", "touch_at_utc"
]
payload_variations = (
    raw_touches.groupby("touch_id")[stable_fields]
    .nunique(dropna=False)
)
assert payload_variations.le(1).all().all()

canonical_touches = (
    raw_touches.sort_values(
        ["received_at_utc", "touch_id"],
        kind="mergesort",
    )
    .drop_duplicates("touch_id", keep="first")
    .reset_index(drop=True)
)

assert len(raw_touches) == 22
assert raw_touches["touch_id"].duplicated().sum() == 1
assert len(canonical_touches) == 21
assert canonical_touches["touch_id"].is_unique
assert (
    canonical_touches.loc[
        canonical_touches["user_id"].eq("u03")
        & canonical_touches["channel"].eq("PS")
    ].shape[0] == 2
)

print("Raw touch logs:", len(raw_touches))
print("Canonical touch events:", len(canonical_touches))
~~~

**Không dedupe theo channel/user/day**: T06 và T07 của u03 là **hai paid search clicks thật** ở những ngày khác nhau. Chỉ loại retry T07 cùng touch ID; việc quyết định **cap touch count** là một rule khác, phải công bố.

### Ô 5 — Xây cặp booking × eligible touch với window 30 ngày

~~~python
# Trong demo 8 confirmed bookings thuộc 8 user khác nhau.
# Production phải quản lý nhiều booking/user theo booking grain.
candidate_links = confirmed.merge(
    canonical_touches,
    on="user_id",
    how="left",
    validate="one_to_many",
)

def valid_links_for_window(
    candidate_frame, lookback_days
):
    age = (
        candidate_frame["booking_at_utc"]
        - candidate_frame["touch_at_utc"]
    )
    valid = (
        candidate_frame["event_type"].isin(TOUCH_TYPES)
        & age.gt(pd.Timedelta(0))
        & age.le(pd.Timedelta(days=lookback_days))
    )
    return (
        candidate_frame.loc[valid]
        .sort_values(
            ["booking_id", "touch_at_utc", "touch_id"],
            kind="mergesort",
        )
        .reset_index(drop=True)
    )


eligible = valid_links_for_window(
    candidate_links, LOOKBACK_DAYS
)

assert len(candidate_links) == 21
assert len(eligible) == 18
assert eligible["touch_id"].is_unique  # demo: 1 booking/user
assert eligible["booking_id"].nunique() == 7
assert not eligible["booking_id"].eq("B08").any()
assert not eligible["touch_id"].isin(
    ["T19", "T20", "T21"]
).any()
assert eligible["event_type"].isin(TOUCH_TYPES).all()
assert eligible["touch_at_utc"].lt(
    eligible["booking_at_utc"]
).all()

print(eligible[[
    "booking_id", "touch_id", "channel",
    "touch_at_utc",
]].to_string(index=False))
~~~

Ở production, **một touch có thể nằm trong lookback của nhiều booking của cùng user**. Nếu muốn chỉ gán touch cho **booking gần nhất** hoặc chặn tái sử dụng ở nhiều conversion journeys, cần một **dedup/cross-order policy riêng**. Bài chốt từng booking độc lập để so bốn attribution models.

### Ô 6 — Đối soát số touch của từng hành trình và unattributed

~~~python
touch_counts = (
    eligible.groupby("booking_id")["touch_id"]
    .nunique()
    .reindex(
        confirmed["booking_id"].tolist(), fill_value=0
    )
)

assert touch_counts.tolist() == [
    3, 2, 3, 1, 3, 2, 4, 0
]
assert int(touch_counts.sum()) == 18

attributed_ids = set(eligible["booking_id"])
unattributed = confirmed.loc[
    ~confirmed["booking_id"].isin(attributed_ids)
].copy()

assert unattributed["booking_id"].tolist() == ["B08"]
assert int(unattributed["net_vnd"].sum()) == 2_500_000
assert int(confirmed["net_vnd"].sum()) == (
    int(eligible.drop_duplicates("booking_id")["net_vnd"].sum())
    + int(unattributed["net_vnd"].sum())
)

print("Eligible touch count per booking:")
print(touch_counts.to_string())
print("Unattributed booking:", unattributed["booking_id"].tolist())
~~~

Unattributed **không phải một kênh với touch giả**. Nó là bucket đối soát: không có touch hợp lệ để phân bổ. Không giảm denominator của các chỉ số như **tổng confirmed booking rate** chỉ để tỷ lệ attributed trông cao.

### Ô 7 — Tính trọng số cho bốn mô hình

~~~python
def weights_for_model(n, model):
    if n < 1:
        raise ValueError("Attribution needs eligible touches")

    if model == "first":
        return [1.0] + [0.0] * (n - 1)

    if model == "last":
        return [0.0] * (n - 1) + [1.0]

    if model == "linear":
        return [1.0 / n] * n

    if model == "position":
        if n == 1:
            return [1.0]
        if n == 2:
            return [0.5, 0.5]
        return [0.4] + [0.2 / (n - 2)] * (n - 2) + [0.4]

    raise ValueError(f"Unknown attribution model: {model}")


credit_rows = []

for booking_id, journey in eligible.groupby(
    "booking_id", sort=True
):
    ordered_journey = journey.sort_values(
        ["touch_at_utc", "touch_id"],
        kind="mergesort",
    )
    n_touches = len(ordered_journey)

    for model in MODELS:
        weights = weights_for_model(n_touches, model)

        assert len(weights) == n_touches
        assert np.isclose(sum(weights), 1)

        for touch, weight in zip(
            ordered_journey.itertuples(index=False),
            weights,
        ):
            credit_rows.append({
                "model": model,
                "booking_id": booking_id,
                "touch_id": touch.touch_id,
                "channel": touch.channel,
                "weight": float(weight),
                "net_vnd": int(touch.net_vnd),
                "value_credit_vnd": (
                    float(weight) * int(touch.net_vnd)
                ),
            })

credits = pd.DataFrame(credit_rows)

assert len(credits) == 18 * 4
assert credits["model"].nunique() == 4
assert not credits.duplicated(
    ["model", "booking_id", "touch_id"]
).any()
assert credits["weight"].between(0, 1).all()

print(credits.head(10).to_string(index=False))
~~~

Hàm áp **đúng thứ tự thời gian, rồi ID khi tie**, nên mô hình có thể tái lập. Một touch đầu/cuối là **một sự kiện**, ngay cả khi channel đó xuất hiện thêm ở giữa hành trình.

### Ô 8 — Bảo toàn credit và giá trị từng booking

~~~python
per_booking_check = (
    credits.groupby(["model", "booking_id"])
    .agg(
        total_weight=("weight", "sum"),
        total_value_credit=("value_credit_vnd", "sum"),
        original_net_vnd=("net_vnd", "first"),
    )
    .reset_index()
)

assert len(per_booking_check) == 7 * 4
assert np.allclose(
    per_booking_check["total_weight"], 1.0
)
assert np.allclose(
    per_booking_check["total_value_credit"],
    per_booking_check["original_net_vnd"],
)
assert np.allclose(
    credits.groupby("model")["weight"].sum()
    .reindex(MODELS), [7.0] * 4,
)
assert np.allclose(
    credits.groupby("model")["value_credit_vnd"].sum()
    .reindex(MODELS), [9_200_000.0] * 4,
)

print(per_booking_check.to_string(index=False))
~~~

**Không làm tròn từng touch trước khi đối soát.** Ví dụ booking 2 triệu chia ba tạo \(666.666{,}666...\) VND/touch. Khi hiển thị tiền nguyên đồng, có thể dùng thuật toán phân bổ residual sau cùng nếu cần ledger đơn vị VND, hoặc lưu **fractional credit** và chỉ làm tròn ở dashboard.

### Ô 9 — Tổng hợp bốn mô hình theo channel

~~~python
channel_summary = (
    credits.groupby(["model", "channel"])
    .agg(
        fractional_bookings=("weight", "sum"),
        net_value_credit_vnd=("value_credit_vnd", "sum"),
    )
    .reset_index()
)

value_matrix = (
    channel_summary.pivot(
        index="model", columns="channel",
        values="net_value_credit_vnd",
    )
    .reindex(index=MODELS, columns=CHANNELS)
)
credit_matrix = (
    channel_summary.pivot(
        index="model", columns="channel",
        values="fractional_bookings",
    )
    .reindex(index=MODELS, columns=CHANNELS)
)

np.testing.assert_allclose(
    value_matrix.loc["first"].to_numpy(),
    [4_800_000, 2_100_000, 1_500_000, 800_000],
)
np.testing.assert_allclose(
    value_matrix.loc["last"].to_numpy(),
    [2_700_000, 1_700_000, 1_800_000, 3_000_000],
)
np.testing.assert_allclose(
    value_matrix.loc["linear"].to_numpy(),
    [3_216_666.6667, 2_650_000,
     2_016_666.6667, 1_316_666.6667],
    atol=0.01,
)
np.testing.assert_allclose(
    value_matrix.loc["position"].to_numpy(),
    [3_480_000, 2_300_000, 1_820_000, 1_600_000],
)
np.testing.assert_allclose(
    credit_matrix.loc["linear"].to_numpy(),
    [25/12, 31/12, 5/4, 13/12],
)
assert np.allclose(value_matrix.sum(axis=1), 9_200_000)
assert np.allclose(credit_matrix.sum(axis=1), 7)

print("Attributed net value (million VND):")
print((value_matrix / 1_000_000).round(5))
print("Fractional booking credits:")
print(credit_matrix.round(5))
~~~

Đây là **điểm so sánh trung tâm của bài**: tổng value được gán ở mỗi model luôn là **9,2 triệu VND**, nhưng phân phối khác đáng kể, đặc biệt **PS 4,8m first** so với **2,7m last**, và **DIR 0,8m first** so với **3m last**.
### Ô 10 — Giữ booking UNATTRIBUTED trong đối soát toàn ledger

~~~python
attributed_net_by_model = (
    credits.groupby("model")["value_credit_vnd"]
    .sum().reindex(MODELS)
)
unattributed_net = int(unattributed["net_vnd"].sum())
total_confirmed_net = int(confirmed["net_vnd"].sum())

full_reconciliation = pd.DataFrame({
    "model": MODELS,
    "attributed_net_vnd": attributed_net_by_model.values,
})
full_reconciliation["unattributed_net_vnd"] = (
    unattributed_net
)
full_reconciliation["confirmed_net_vnd"] = (
    full_reconciliation["attributed_net_vnd"]
    + full_reconciliation["unattributed_net_vnd"]
)

assert unattributed_net == 2_500_000
assert total_confirmed_net == 11_700_000
assert np.allclose(
    full_reconciliation["confirmed_net_vnd"],
    total_confirmed_net,
)
assert len(attributed_ids) == 7
assert len(unattributed) == 1

print(full_reconciliation.to_string(index=False))
~~~

Không đưa **B08=2,5 triệu** vào kênh DIR để làm attribution coverage 100% ở lookback 30 ngày. Việc biết **booking đã xảy ra** không đủ để biết **touch nào đã tạo ra hoặc hỗ trợ booking đó**.

### Ô 11 — Nối spend sau aggregation, tính proxy riêng cho paid

~~~python
channel_with_cost = channel_summary.merge(
    media_spend,
    on="channel",
    how="left",
    validate="many_to_one",
)

channel_with_cost["value_to_media_spend"] = (
    channel_with_cost["net_value_credit_vnd"]
    / channel_with_cost["media_spend_vnd"]
)

paid_rows = channel_with_cost.loc[
    channel_with_cost["channel"].isin(["PS", "SO"])
].copy()

paid_by_model = (
    paid_rows.groupby("model")
    .agg(
        paid_net_value_credit_vnd=(
            "net_value_credit_vnd", "sum"
        ),
        paid_media_spend_vnd=("media_spend_vnd", "sum"),
    )
    .reindex(MODELS)
)
paid_by_model["paid_value_to_spend"] = (
    paid_by_model["paid_net_value_credit_vnd"]
    / paid_by_model["paid_media_spend_vnd"]
)

assert paid_by_model["paid_media_spend_vnd"].eq(
    1_400_000
).all()
np.testing.assert_allclose(
    paid_by_model["paid_net_value_credit_vnd"],
    [
        6_900_000, 4_400_000,
        5_866_666.6667, 5_780_000
    ],
    atol=0.01,
)

first_ps_ratio = channel_with_cost.loc[
    channel_with_cost["model"].eq("first")
    & channel_with_cost["channel"].eq("PS"),
    "value_to_media_spend",
].iloc[0]
linear_ps_ratio = channel_with_cost.loc[
    channel_with_cost["model"].eq("linear")
    & channel_with_cost["channel"].eq("PS"),
    "value_to_media_spend",
].iloc[0]
linear_so_ratio = channel_with_cost.loc[
    channel_with_cost["model"].eq("linear")
    & channel_with_cost["channel"].eq("SO"),
    "value_to_media_spend",
].iloc[0]

assert np.isclose(first_ps_ratio, 6)
assert np.isclose(linear_ps_ratio, 4.0208333333)
assert np.isclose(linear_so_ratio, 4.4166666667)
assert linear_so_ratio > linear_ps_ratio

assert channel_with_cost.loc[
    channel_with_cost["channel"].isin(["EM", "DIR"]),
    "value_to_media_spend",
].isna().all()

print(channel_with_cost.round(4).to_string(index=False))
print(paid_by_model.round(4).to_string())
~~~

**Chi phí PS/SO mỗi mô hình phải giữ nguyên** 0,8m/0,6m VND. Nếu code vô tình nhân spend theo mỗi touch (ví dụ PS có nhiều click), bảng cost sẽ bị *fanout* và toàn bộ ratio sai. Email/direct **NA** vì thiếu spend, không phải chi phí chắc bằng 0.

### Ô 12 — Phân biệt fractional booking credits với unique bookings

~~~python
fractional_summary = (
    credits.groupby(["model", "channel"])
    ["weight"].sum()
    .unstack("channel")
    .reindex(index=MODELS, columns=CHANNELS)
)

# Một booking có thể đóng góp credit vào nhiều channel.
# Đếm DISTINCT booking theo channel không tạo metric additive.
bookings_touched_channel = (
    eligible.groupby("channel")["booking_id"]
    .nunique().reindex(CHANNELS, fill_value=0)
)

assert bookings_touched_channel.to_dict() == {
    "PS": 5,
    "SO": 5,
    "EM": 4,
    "DIR": 3,
}
assert int(bookings_touched_channel.sum()) == 17
assert len(attributed_ids) == 7

assert np.allclose(
    fractional_summary.sum(axis=1), 7.0
)
assert np.isclose(
    fractional_summary.loc["linear", "PS"],
    25 / 12,
)
assert np.isclose(
    fractional_summary.loc["position", "DIR"],
    1.3,
)

print("Unique bookings touched per channel (NOT additive):")
print(bookings_touched_channel)
print("Additive fractional bookings by model:")
print(fractional_summary.round(4))
~~~

PS tham gia **5 trong 7 hành trình** có touch, SO cũng **5**, nhưng tổng các `distinct bookings touching channel` bằng **17**, không phải 7. Đếm “booking có touch PS” là câu hỏi khác với **booking được credit cho PS**. Chỉ tổng các **fractional weights normalized per booking** mới cho credit additive giữa channel.

### Ô 13 — Sensitivity: lookback 7, 30 và 45 ngày

~~~python
window_rows = []

for horizon in [7, 30, 45]:
    links = valid_links_for_window(
        candidate_links, horizon
    )
    linked_ids = set(links["booking_id"])

    attributed_value = (
        confirmed.loc[
            confirmed["booking_id"].isin(linked_ids),
            "net_vnd",
        ].sum()
    )

    window_rows.append({
        "lookback_days": horizon,
        "eligible_booking_touch_pairs": len(links),
        "n_attributed_bookings": len(linked_ids),
        "n_unattributed_bookings": (
            len(confirmed) - len(linked_ids)
        ),
        "attributed_net_vnd": int(attributed_value),
    })

window_check = pd.DataFrame(window_rows)

assert window_check[
    "eligible_booking_touch_pairs"
].tolist() == [11, 18, 19]
assert window_check[
    "n_attributed_bookings"
].tolist() == [7, 7, 8]
assert window_check[
    "n_unattributed_bookings"
].tolist() == [1, 1, 0]
assert window_check[
    "attributed_net_vnd"
].tolist() == [
    9_200_000, 9_200_000, 11_700_000
]

print(window_check.to_string(index=False))
~~~

Lookback 7 ngày có ít touch hơn lookback 30 nhưng vẫn **bảy booking** có ít nhất một touch. Lookback 45 ngày thêm **B08** với PS−40, nên tăng từ 7 lên 8 attributed bookings **do đổi rule**, không phải khách phát sinh booking mới.

### Ô 14 — Sensitivity: phân bổ first-touch thay đổi khi lookback đổi

~~~python
first_window_rows = []

for horizon in [7, 30, 45]:
    valid = valid_links_for_window(
        candidate_links, horizon
    )
    first_rows = (
        valid.sort_values(
            ["booking_id", "touch_at_utc", "touch_id"],
            kind="mergesort",
        )
        .drop_duplicates("booking_id", keep="first")
    )

    by_channel = (
        first_rows.groupby("channel")["net_vnd"]
        .sum().reindex(CHANNELS, fill_value=0)
    )
    first_window_rows.append({
        "lookback_days": horizon,
        **by_channel.to_dict(),
    })

first_window = (
    pd.DataFrame(first_window_rows)
    .set_index("lookback_days")
    .reindex([7, 30, 45])
)

np.testing.assert_allclose(
    first_window.loc[7].to_numpy(),
    [3_000_000, 4_200_000, 2_000_000, 0],
)
np.testing.assert_allclose(
    first_window.loc[30].to_numpy(),
    [4_800_000, 2_100_000, 1_500_000, 800_000],
)
np.testing.assert_allclose(
    first_window.loc[45].to_numpy(),
    [7_300_000, 2_100_000, 1_500_000, 800_000],
)

print("First-touch value in million VND:")
print((first_window / 1_000_000).round(3))
~~~

Khi đổi **7→30 ngày**, tổng value được phân bổ **không đổi** (9,2m), nhưng channel PS tăng từ **3m→4,8m** nhờ những điểm chạm xa hơn; SO giảm từ **4,2m→2,1m**. Một báo cáo chỉ nêu “PS tăng 60%” mà không nói **lookback đã đổi** sẽ gây hiểu nhầm nghiêm trọng.

### Ô 15 — Policy khác: last non-direct

~~~python
eligible_non_direct = eligible.loc[
    ~eligible["channel"].eq("DIR")
].copy()

last_non_direct = (
    eligible_non_direct.sort_values(
        ["booking_id", "touch_at_utc", "touch_id"],
        kind="mergesort",
    )
    .drop_duplicates("booking_id", keep="last")
)

non_direct_value = (
    last_non_direct.groupby("channel")["net_vnd"]
    .sum().reindex(CHANNELS, fill_value=0)
)

assert len(last_non_direct) == 7
np.testing.assert_allclose(
    non_direct_value.to_numpy(),
    [2_700_000, 2_700_000, 3_800_000, 0],
)
assert int(non_direct_value.sum()) == 9_200_000

# B01 chuyển từ DIR sang EM, B07 chuyển DIR sang SO.
assert last_non_direct.set_index(
    "booking_id"
).loc["B01", "channel"] == "EM"
assert last_non_direct.set_index(
    "booking_id"
).loc["B07", "channel"] == "SO"

print("Last non-direct (million VND):")
print((non_direct_value / 1_000_000).round(3))
~~~

**Không có direct touch không đồng nghĩa phải gán booking cho paid.** Trong ví dụ, mỗi hành trình có direct đều có touch không-direct khác. Nếu chỉ có DIR, cần quy tắc rõ: giữ DIR, gán `DIRECT_ONLY` hay `UNATTRIBUTED`. Không bắt buộc mọi booking phải về paid.

### Ô 16 — Event-level linear khác unique-channel linear

~~~python
b03_events = eligible.loc[
    eligible["booking_id"].eq("B03")
].sort_values(["touch_at_utc", "touch_id"])

assert b03_events["channel"].tolist() == [
    "PS", "PS", "EM"
]

b03_value = int(b03_events["net_vnd"].iloc[0])

event_level_value = (
    b03_events.groupby("channel").size()
    / len(b03_events) * b03_value
)
n_unique_channels = b03_events["channel"].nunique()
channel_level_value = pd.Series(
    b03_value / n_unique_channels,
    index=sorted(b03_events["channel"].unique()),
)

assert np.isclose(event_level_value.loc["PS"], 1_200_000)
assert np.isclose(event_level_value.loc["EM"], 600_000)
assert np.isclose(channel_level_value.loc["PS"], 900_000)
assert np.isclose(channel_level_value.loc["EM"], 900_000)
assert np.isclose(event_level_value.sum(), b03_value)
assert np.isclose(channel_level_value.sum(), b03_value)

print("B03 event-level credit:", event_level_value.to_dict())
print("B03 unique-channel credit:",
      channel_level_value.to_dict())
~~~

**Một thuật toán thay denominator từ 3 touch events thành 2 unique channels** đổi phân bổ B03 đến **300.000 VND** giữa PS và EM, dù booking, spend và hành vi không đổi. Cần version model, ghi rõ grain và audit tính dễ bị thao túng của số lượng touch.

### Ô 17 — Time decay 7 ngày half-life, chuẩn hóa theo booking

~~~python
DECAY_HALF_LIFE_DAYS = 7.0
decay_rows = []

for booking_id, journey in eligible.groupby(
    "booking_id", sort=True
):
    journey = journey.sort_values(
        ["touch_at_utc", "touch_id"],
        kind="mergesort",
    )

    age_days = (
        journey["booking_at_utc"]
        - journey["touch_at_utc"]
    ).dt.total_seconds().to_numpy() / 86_400

    assert np.all(age_days > 0)
    assert np.all(age_days <= 30)

    raw_weights = np.power(
        0.5, age_days / DECAY_HALF_LIFE_DAYS
    )
    weights = raw_weights / raw_weights.sum()

    assert np.isclose(weights.sum(), 1.0)
    for touch, weight in zip(
        journey.itertuples(index=False), weights
    ):
        decay_rows.append({
            "booking_id": booking_id,
            "touch_id": touch.touch_id,
            "channel": touch.channel,
            "weight": float(weight),
            "value_credit_vnd": (
                float(weight) * int(touch.net_vnd)
            ),
        })

decay = pd.DataFrame(decay_rows)

assert len(decay) == 18
assert decay["weight"].gt(0).all()
assert np.allclose(
    decay.groupby("booking_id")["weight"].sum(),
    1.0,
)
assert np.isclose(
    decay["value_credit_vnd"].sum(), 9_200_000
)

decay_channel = (
    decay.groupby("channel")["value_credit_vnd"]
    .sum().reindex(CHANNELS, fill_value=0)
)

print("Decay weights credited by channel (million VND):")
print((decay_channel / 1_000_000).round(4))
~~~

Time decay dùng **một giả định half-life**, khác vị trí 40/20/40 và linear. Mỗi booking vẫn được gán **100% credit**, nên tổng mô hình không thay đổi. Không được đọc trọng số thời gian như “xác suất touch gây booking”.

### Ô 18 — Vẽ so sánh bốn mô hình và tạo bảng bàn giao

~~~python
import matplotlib.pyplot as plt

plot_matrix = value_matrix / 1_000_000

ax = plot_matrix.plot.bar(
    stacked=True,
    figsize=(10, 5),
    rot=0,
)

ax.set(
    xlabel="Attribution model",
    ylabel="Net booking value credited (triệu VND)",
    title="Một tập 7 booking — 4 cách phân credit khác nhau",
)
ax.legend(title="Channel")
ax.set_ylim(0, 10.5)
plt.tight_layout()
plt.show()

handoff = pd.DataFrame([{
    "model_version": VERSION,
    "as_of_utc": str(AS_OF),
    "booking_anchor_utc": str(BOOKING_AT),
    "lookback_days": LOOKBACK_DAYS,
    "booking_source": "confirmed booking ledger",
    "touch_source": "canonical verified-user touch events",
    "eligible_types": ",".join(sorted(TOUCH_TYPES)),
    "touch_grain": "unique touch_id",
    "attribution_unit": "unique confirmed booking_id",
    "direct_policy": "included; unknown not direct",
    "raw_touch_rows": len(raw_touches),
    "canonical_touch_events": len(canonical_touches),
    "eligible_booking_touch_pairs": len(eligible),
    "confirmed_bookings": len(confirmed),
    "attributed_bookings": len(attributed_ids),
    "unattributed_bookings": len(unattributed),
    "confirmed_net_vnd": int(confirmed["net_vnd"].sum()),
    "attributed_net_vnd": 9_200_000,
    "unattributed_net_vnd": unattributed_net,
    "paid_media_spend_vnd": int(
        media_spend["media_spend_vnd"].sum()
    ),
    "models": ",".join(MODELS),
}])

assert handoff.shape == (1, 21)
assert handoff.loc[0, "raw_touch_rows"] == 22
assert handoff.loc[0, "canonical_touch_events"] == 21
assert handoff.loc[0, "eligible_booking_touch_pairs"] == 18
assert handoff.loc[0, "confirmed_bookings"] == 8
assert handoff.loc[0, "attributed_bookings"] == 7
assert handoff.loc[0, "unattributed_net_vnd"] == 2_500_000
assert handoff.loc[0, "paid_media_spend_vnd"] == 1_400_000

print(handoff.to_string(index=False))
~~~

Ở production, bảng bàn giao cần thêm **nguồn campaign/UTM/click ID, identity consent policy, source-of-truth của refund và hủy, dedup logic, handling session without source, attribution lookback, window timezone, ingested-through watermark, model owner, query version, report refresh cadence và ngày cuối cùng được đối soát**.

## 12. Cách kiểm tra một báo cáo attribution thật

### 12.1. Kiểm tra bảo toàn booking/value trước khi so channel

Một mô hình single-touch thường gán:

\[
\sum_{c} W_{ic}=1
\]

cho mỗi booking **có touch hợp lệ**. Mô hình multi-touch cũng phải bảo đảm điều đó nếu được thiết kế theo nguyên tắc bảo toàn.

Kiểm tra **từng booking** quan trọng hơn chỉ nhìn tổng. Nếu B03 bị phân bổ thành **PS 1,0 + EM 1,0** vì mỗi channel được ghi full credit, tổng **2,0** cho một booking; nếu một booking khác bị thiếu credit, hai lỗi có thể **vô tình bù trừ ở tổng tiền** mà dashboard toàn mô hình nhìn vẫn hợp lý. Vì vậy nên assert:

- Mỗi **model × booking** có trọng số cộng thành **1**, hoặc trạng thái **UNATTRIBUTED** riêng.
- Tổng value credit của mỗi booking bằng **net booking value** của chính booking đó.
- Không duplicate `model, booking_id, touch_id`.
- Tổng value attributed + unattributed bằng **total confirmed net value**.
- Các cột `fractional_booking_credit` được đặt tên khác `unique_confirmed_bookings`.

### 12.2. Kiểm tra identity và quyền sử dụng

Trong ví dụ, verified `user_id` nối được touch và booking; nhưng production cần xác định:

- Nếu khách **chưa đăng nhập ở lần chạm đầu**, touch có được nối với verified ID sau đó không, theo chính sách nào?
- Nếu dùng Web và App, device graph có được phép nối không?
- Nếu hộ gia đình dùng chung tài khoản, attribution theo **account** khác attribution theo **người**.
- Nếu user yêu cầu rút quyền tracking/quảng cáo, hệ thống xử lý đúng mục đích và quyền chưa?
- Có touch từ bot, spam hoặc hành vi do hệ thống tự kích hoạt không?

**Không tự sử dụng fingerprint hoặc ghép IP/email để “cứu” unattributed booking.** Một tỷ lệ attribution coverage thấp nhưng minh bạch vẫn đáng tin hơn số 100% được dựng bằng identity mapping thiếu căn cứ.

### 12.3. Kiểm tra nguồn và taxonomy

| Vấn đề | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| UTM bị mất qua redirect | Direct/unknown tăng bất thường | QA URL/query-string, mapping và session entry |
| Event retry | Một `touch_id` gửi nhiều lần | Dedupe payload, giữ touch logic |
| Nhiều click thật cùng channel | Touch count cao | Cho phép nếu policy event-level; kiểm tra anti-fraud/cap |
| Impression thụ động | View-through credit tăng mạnh | Chỉ dùng nếu có model, chứng cứ viewability và quyền riêng |
| Click sau booking | Conversion được “gán” cho tiếp xúc tương lai | Filter `touch_at < booking_at` |
| Sai UTC/local time | Touch lọt/ra khỏi biên 7/30d | Đồng nhất timestamp và timezone |
| Booking status đổi | Cancelled vẫn được tính | Ledger status as-of, refund lifecycle |
| Touch đến muộn | Model phân bổ lại cho booking cũ | Watermark, snapshot version/backfill |
| Identity thiếu | UNATTRIBUTED tăng | Theo dõi coverage; không nối đoán |
| Fanout khi join spend | Chi phí tăng cùng số touch | Aggregate spend một lần/channel |
| Cửa sổ đổi | First-touch phân bổ đổi | Version và sensitivity |
| Thứ tự tie không ổn định | First/last thay khi query chạy lại | Sort event time, touch ID |
| Chia đều unique channel nhưng báo event-level | Không khớp credit B03 | Đặt tên model, code và contract đúng |

### 12.4. Maturity và completeness

Ở đây mọi booking xảy ra **30/11**, snapshot **05/12**. Lookback xét dữ liệu **trước booking**, do đó không cần **đợi thêm 30 ngày sau booking** để xác định các touch quá khứ — miễn nguồn touch/booking trước đó **đã hoàn chỉnh** theo watermark.

Điều này khác một báo cáo **“bao nhiêu lead/bookings phát sinh trong 30 ngày sau exposure?”**: ở đó cần đủ **horizon tương lai** sau exposure.

Cần phân biệt hai loại cửa sổ:

- **Touch lookback:** nhìn **ngược** từ booking để chọn các tương tác đủ điều kiện.
- **Conversion follow-up:** nhìn **xuôi** từ một touch/exposure hoặc assignment để đếm booking trong horizon.

Nếu nhập hai loại làm một, analyst có thể ghi “đủ 30 ngày” sai loại maturity. Một snapshot sau booking vài ngày có thể đủ cho **lookback** nhưng booking status/refund hoặc event ingestion vẫn chưa finalized theo SLA.

## 13. Phân tích độ nhạy, biến động mô hình và cỡ mẫu

### 13.1. Độ nhạy mô hình không phải bất định thống kê

PS có **4,8m** first-touch và **2,7m** last-touch, chênh **2,1m**. Đây không phải confidence interval; đó là **khoảng biến thiên do quy tắc phân bổ khác nhau**.

Tương tự, thay lookback 7→30 khiến first-touch PS từ **3,0m→4,8m** nhưng không thay booking ledger. Điều này **không phải hiệu quả quảng cáo PS đã tăng**. Mỗi bảng nên có:

- model name/version;
- booking status policy;
- lookback length;
- direct/unknown policy;
- unique vs event-level touch;
- source data watermark;
- attributed/unattributed totals.

### 13.2. Một booking lớn có thể làm kênh đổi thứ hạng

B08 có value **2,5 triệu**; chỉ cần tăng lookback 30→45 ngày đã khiến PS được thêm **2,5 triệu** first/last value, dù hành vi người dùng và booking không đổi. Nếu chỉ có **7–8 booking**, một transaction lớn có sức ảnh hưởng cao tới tỷ số value/spend.

Ngoài độ nhạy attribution, cần xem thêm:

- count và value riêng, không để một booking lớn che số lượng;
- top booking contribution / concentration;
- channel có sample size 1–2 hay không;
- refund/cancellation theo kênh;
- phân phối AOV và margin, nếu dữ liệu có;
- xu hướng nhiều cohort thay vì hai ngày/campaign nhỏ.

### 13.3. Bootstrap theo booking: minh họa uncertainty, không phải causal inference

Nếu muốn minh họa biến thiên theo **mẫu booking**, có thể bootstrap ở **đơn vị booking**, lấy lại bảy booking có touch cùng với toàn bộ weights của chúng. **Không resample 18 touch rows độc lập** vì các touch trong cùng booking phụ thuộc và phải cộng credit về 1.

Nhưng lưu ý:

1. Tập ví dụ là **dữ liệu dựng**, không phải mẫu xác suất đại diện cho thị trường.
2. Bootstrap chỉ phản ánh biến thiên thống kê theo assumption sampling, **không đo sai lệch do lost UTM/identity/model choice**.
3. Nếu nhiều bookings thuộc cùng user, muốn suy uncertainty ở cấp khách nên cân nhắc resample **user cluster**.
4. Chênh attribution value không tự là chênh **incremental outcome**.

Có thể tính khoảng mô tả theo kênh và model trong dữ liệu thực, nhưng **không đọc overlapping/không overlapping CI attribution như kiểm định kênh nào gây ra nhiều booking hơn**.

## 14. Đánh giá chiến dịch đúng nghĩa: so credit với causal lift

### 14.1. Quy tắc phân bổ và phản thực tế

Attribution tính:

\[
V_c^{attrib}
=\sum_{i}\sum_{j\in J_i:\,\mathrm{channel}(j)=c}
w_{ij} V_i.
\]

Tổng của nó phản ánh **cách chia giá trị đã quan sát**. Còn incremental effect của một chiến dịch cần so:

\[
\boxed{
\Delta
=E[Y(1)-Y(0)]
}
\]

trong đó \(Y(1)\) là outcome dưới chiến dịch và \(Y(0)\) là outcome nếu **không có chiến dịch**, trên cùng population/điều kiện phù hợp. Ta thường chỉ quan sát một thế giới thực tế cho mỗi đơn vị; attribution weights **không tự cung cấp** phản thực tế.

### 14.2. Ví dụ: first-touch PS cao nhưng incrementality vẫn chưa biết

PS có first-touch **4,8m VND**, trong khi SO **2,1m**. Có thể xảy ra các tình huống:

- Người tìm tên thương hiệu trên search **đã định đặt**, dù không có paid search.
- Social làm người dùng chú ý tới thương hiệu rồi họ search sau; first-touch trong **lookback** không nhất thiết bắt được lần social ở trước 30 ngày.
- Search kéo khách chất lượng cao, nhưng tăng thêm spend làm CPC tăng và không mang về thêm booking tương ứng.
- Các touch từ chiến dịch remarketing gắn với người có ý định mua cao, làm attributed ROAS đẹp nhưng incremental lift thấp.

Vì vậy không lấy first-touch value 4,8m làm **giá trị sẽ mất nếu tắt paid search**.

### 14.3. Thiết kế thí nghiệm incrementality

Để biết tăng ngân sách SO có làm tăng booking:

1. **Chốt population và eligibility** trước treatment (có thể theo thị trường hoặc nhóm người dùng).
2. **Randomize** ở unit phù hợp: user-level nếu kiểm soát exposure được, hoặc **geo holdout** khi có khả năng spillover/cross-device.
3. Chốt outcome là booking confirmed hợp lệ, event time/horizon và chính sách refund.
4. Chọn primary estimand: **incremental booking count/rate** hay **incremental net contribution**; tránh dùng metric do ad platform tự quy attribution làm outcome duy nhất.
5. Giữ holdout **không nhận treatment** theo đúng thiết kế, theo dõi cross-channel spillover.
6. Sử dụng **intent-to-treat**; không chỉ phân tích người đã click quảng cáo, vì click có thể bị treatment tác động.
7. Bảo đảm follow-up đủ lâu để booking mature, đồng thời theo dõi data ingestion.
8. Báo **lift, uncertainty, guardrails và chi phí mỗi booking tăng thêm**, không chỉ attributed ROAS.
9. Nếu nhiều kênh cùng chạy, chốt cách xử lý overlap và interference trước khi kết luận.

Một kênh có **attributed ROAS lớn** có thể có **incremental ROAS nhỏ**, và ngược lại. Đó không phải nghịch lý; hai estimand khác nhau.

### 14.4. Nếu chưa làm được thí nghiệm

Có thể dùng:

- nghiên cứu trước/sau **có nhóm so sánh và giả định hợp lý**, không chỉ so hai tuần;
- geo-level difference-in-differences khi parallel trends/no spillover có thể biện hộ;
- interrupted time series với giả định và kiểm tra độ nhạy;
- marketing mix modeling nếu có dữ liệu đủ dài, độ biến động chi tiêu và kiểm định phù hợp;
- phân tích nhạy cảm để xác định kết luận phụ thuộc lookback hay attribution model mức nào.

Những cách này đều có **assumptions**, không phải thay nút “last-click” bằng “data-driven” rồi nhận được hiệu quả nhân quả.

## 15. Những lỗi cần tránh khi dùng attribution để ra quyết định

| Cách làm/phát biểu sai | Vì sao không đúng? | Cách làm phù hợp |
| --- | --- | --- |
| “First-touch là kênh đầu tiên trong đời người dùng” | Lịch sử tracking có thể thiếu và lookback hữu hạn | Gọi **first eligible touch trong 30d** |
| “Last-touch chắc đã gây booking” | Touch cuối có thể chỉ là direct quay lại | Chỉ nói **credit theo rule** |
| “Multi-touch chia tiền cho mỗi channel đã xuất hiện, không cần normalize” | Tổng value bị đếm nhiều lần | Per-booking weights tổng 1 |
| “Linear nghĩa là chia đều theo unique channel” | Event-level và channel-level khác nhau | Ghi rõ loại linear và grain |
| “Hai PS clicks đều là duplicate” | Touch ID khác nhau có thể là hai tương tác thật | Dedupe retry theo event ID, fraud rules riêng |
| “Retry T07 là PS touch mới” | Credit bị thổi do logging | Canonicalize trước phân bổ |
| “Click sau booking vẫn có thể góp phần booking đó” | Future information leakage | Chỉ touch trước conversion |
| “Một impression đồng nghĩa user chú ý” | Impression có thể không được xem/nhớ | View-through model riêng nếu đủ chứng cứ |
| “B08 là direct vì không thấy UTM” | Thiếu nguồn khác với xác nhận direct | UNATTRIBUTED/UNKNOWN bucket |
| “Spend nhân theo touch rows rồi SUM” | Fanout cost | Aggregate media spend độc lập |
| “Số attributed buyers bằng fractional bookings” | Đơn vị khác nhau | Báo metric riêng |
| “Email/direct không có chi phí” | Không có media spend data ≠ chi phí tổng bằng 0 | NA và scope cost |
| “9,2m attributed là revenue nền tảng” | Net booking value có thể thuộc đối tác/chủ nhà | Bổ sung fees, take rate, margin |
| “Value/spend=6× nghĩa lãi 6×” | Không có causal lift, margin hoặc cost đầy đủ | Gắn tên proxy, không gọi profit |
| “Đổi 30d→45d làm PS hiệu quả hơn” | Thêm B08 do mở lookback | Nêu model/window change |
| “100% attribution coverage luôn tốt” | Có thể ép unknown vào channel | Coverage có QA, giữ residual minh bạch |
| “Mô hình tối ưu là mô hình cho kênh mình quản lý ROAS cao nhất” | Metric shopping/conflict of interest | Model policy chốt trước khi xem kết quả |
| “Time decay là xác suất điểm chạm gây booking” | Weights heuristic, không causal | Ghi assumptions; không suy cause |
| “Kênh có nhiều credit nhất nên tăng spend hết mức” | Không phản ánh saturation/incrementality | Holdout, marginal lift, constraints |
| “Booking ledger cuối kỳ chắc không đổi” | Refund, cancel, chargeback, backfill | Status as-of, watermark, version |
| “Tổng credit bốn channel là 7, vậy không cần QA từng booking” | Lỗi nhân/mất credit có thể bù trừ | Per-booking reconciliation |
| “Mỗi touch là quan sát độc lập trong CI” | Touch cùng booking/user phụ thuộc | Suy luận theo booking/user cluster thích hợp |
| “Không match touch thì cứ gán theo IP” | Dễ sai identity/vi phạm privacy | Dùng ID hợp lệ hoặc giữ unattributed |

## 16. Bài tập tự thực hành

**Bài 1 — Chọn đơn vị.** Nêu grain của booking ledger, canonical touch events, eligible booking–touch pairs và credit ledger. Vì sao không join spend theo touch rồi cộng?

**Bài 2 — Touch eligibility.** Tại booking 30/11 12:00 UTC và lookback 30 ngày, T19 PS−40, T20 EM+1 và T21 impression−2 có được tính không? Vì sao?

**Bài 3 — Dedupe.** Có 18 eligible touches, thêm ba sự kiện ngoại lệ và một retry của T07. Có bao nhiêu raw touch rows, canonical touch rows và eligible pairs? Hai PS clicks thật của B03 có giữ không?

**Bài 4 — First-touch.** Gán kênh first cho B01–B08; tính credit counts và net value theo PS/SO/EM/DIR, riêng B08 xử lý thế nào?

**Bài 5 — Last-touch.** Gán kênh last cho B01–B08; so PS và DIR value với first-touch. Nếu DIR được tính, có được bỏ điểm chạm DIR chỉ để tăng paid ROAS không?

**Bài 6 — Linear event-level.** Với B03 PS−21, PS−7, EM−1 có value 1,8m, tính credit/value PS và EM. Nếu chia đều unique channel thay vì event, kết quả khác bao nhiêu?

**Bài 7 — Position 40/20/40.** Tính trọng số của B07 (4 touches) và B03 (3 touches). Tổng value credit theo position của cả bảy bookings là bao nhiêu?

**Bài 8 — Bảo toàn.** Tại sao mọi model phải có tổng attributed value 9,2m và fractional bookings 7? Khi cộng B08, tổng confirmed net phải bằng bao nhiêu?

**Bài 9 — Net value/spend.** PS spend 0,8m, SO spend 0,6m. Tính tỷ số value/spend theo first/last/linear và chỉ ra sự đảo thứ hạng. Có thể gọi đây là incremental ROAS không?

**Bài 10 — Direct policy.** Trong last-touch, B01/B07 về DIR. Nếu đổi last non-direct, hai booking đó chuyển đi đâu? Tính lại PS/SO/EM/DIR value.

**Bài 11 — Lookback sensitivity.** Tính số eligible touch pairs và attributed bookings ở 7/30/45 ngày. Vì sao B08 chỉ có credit khi lookback là 45 ngày?

**Bài 12 — First-touch 7 ngày.** Trong 7 ngày, B01 còn touch nào? B05? B07? Tính first-touch value PS/SO/EM/DIR ở lookback 7 ngày.

**Bài 13 — Event- vs channel-level credit.** Có nên đặt tên cả hai cách là “linear” nhưng không giải thích? Trong trường hợp nào event-level có rủi ro bị thao túng bởi nhiều clicks?

**Bài 14 — Data completeness.** T07 đến warehouse sau snapshot đầu tiên. Nếu snapshot đó chỉ thấy T06 và T08 của B03, linear PS/EM biến thành bao nhiêu? Đó có phải khách đổi hành vi không?

**Bài 15 — Attribution vs incrementality.** PS có first-touch value 4,8m và last-touch 2,7m. Có thể suy “tắt PS sẽ mất khoảng 2,7–4,8m” không? Đề xuất một kiểm định thực tế.

**Bài 16 — Bàn giao.** Viết 6–8 câu cho stakeholder gồm số confirmed/attributed/unattributed bookings, tổng value, bảng so sánh first/last/linear, giới hạn direct và marketing spend, cùng đề xuất kiểm chứng tiếp theo.

### Đáp án tự đối chiếu

1. **Bài 1:** Booking ledger **một booking_id**, touch ledger **một touch_id**, eligible pairs **booking_id+touch_id**, credit ledger **model+booking_id+touch_id**. Spend ở grain campaign/channel phải aggregate riêng; join row-level rồi SUM sẽ nhân spend theo số touch.
2. **Bài 2:** T19 **ngoài lookback**, T20 **sau conversion**, T21 **impression không nằm taxonomy qualified**. Cả ba không có credit trong mô hình chính.
3. **Bài 3:** **22 raw → 21 canonical → 18 eligible**. T06 và T07 PS của B03 là hai click thật khác ID nên vẫn giữ; chỉ retry cùng ID bị loại.
4. **Bài 4:** B01 PS, B02 SO, B03 PS, B04 SO, B05 EM, B06 DIR, B07 PS, B08 UNATTRIBUTED. Counts **[3,2,1,1]**; values **PS 4,8m; SO 2,1m; EM 1,5m; DIR 0,8m**. B08 có 2,5m nằm ở residual, không tự gán direct.
5. **Bài 5:** B01 DIR, B02 PS, B03 EM, B04 SO, B05 PS, B06 SO, B07 DIR, B08 UNATTRIBUTED. Values **[2,7m;1,7m;1,8m;3,0m]**. Không đổi policy sau khi thấy kết quả nếu không version và báo đầy đủ.
6. **Bài 6:** Event linear PS nhận **2/3×1,8m=1,2m**, EM **1/3×1,8m=0,6m**. Unique-channel linear là **0,9m/0,9m**; chênh **300.000 VND** chuyển từ PS sang EM.
7. **Bài 7:** B07 PS/EM/SO/DIR nhận **40%/10%/10%/40%**. B03 PS đầu40% + PS giữa20%=**60% PS**, EM cuối**40%**. Tổng theo position vẫn **9,2m**: PS3,48m, SO2,30m, EM1,82m, DIR1,60m.
8. **Bài 8:** Mỗi booking có touch phải nhận tổng credit **1** và tổng value credit bằng net của booking; bảy booking = **7 fractional credits** và **9,2m VND**. Cộng B08 unattributed **2,5m** thành **11,7m** confirmed net.
9. **Bài 9:** First PS **6,00×**, SO **3,50×**. Last PS **3,375×**, SO **≈2,833×**. Linear PS **≈4,021×**, SO **≈4,417×** ⇒ SO vượt PS chỉ trong linear. **Không**, numerator là attributed net booking value, không phải incremental/platform revenue.
10. **Bài 10:** B01 DIR→**EM** (2m), B07 DIR→**SO** (1m). Last non-direct: **PS2,7m; SO2,7m; EM3,8m; DIR0**; tổng vẫn 9,2m.
11. **Bài 11:** **7/30/45 ngày có 11/18/19 eligible pairs**, tương ứng **7/7/8 attributed bookings**. T19 PS−40 của B08 chỉ nằm trong 45d, đưa thêm **2,5m** vào PS credit.
12. **Bài 12:** B01 còn EM−5, DIR−1; B05 còn SO−4, PS−1; B07 còn SO−3, DIR−1. First 7d: **PS3,0m; SO4,2m; EM2,0m; DIR0**; tổng 9,2m.
13. **Bài 13:** **Không**, phải ghi rõ “linear theo touch event” hay “theo unique channel”. Event-level nhạy với nhiều click cùng channel, retry, spam, instrumentation density; cần idempotency và anti-fraud/cap theo policy.
14. **Bài 14:** Nếu thiếu T07 và vẫn còn T06 PS/T08 EM, B03 còn **2 touch**, linear chia **PS0,9m, EM0,9m** thay vì **PS1,2m/EM0,6m**. Đây là **data incompleteness**, không phải hành vi người dùng đổi.
15. **Bài 15:** **Không**; khoảng 2,7–4,8m chỉ là **model disagreement**, không phải counterfactual lost sales. Cần randomize/geo holdout, outcome confirmed bookings, đủ horizon, chống spillover và báo incremental lift/uncertainty/margin.
16. **Bài 16:** Ví dụ: “Ledger giả định có tám booking confirmed, tổng tiền sau hoàn **11,7 triệu VND**. Trong lookback 30 ngày, chỉ bảy booking có 18 điểm chạm hợp lệ, được phân bổ **9,2 triệu**, còn B08 **2,5 triệu** nằm ở unattributed. Theo first-touch, PS/SO/EM/DIR lần lượt nhận **4,8/2,1/1,5/0,8 triệu**; theo last-touch là **2,7/1,7/1,8/3,0 triệu**. Linear chia đều theo event cho kết quả xấp xỉ **3,2167/2,65/2,0167/1,3167 triệu**, cùng tổng 9,2 triệu. Paid spend được ghi chỉ ở PS 0,8 triệu và SO 0,6 triệu; email/direct không có media cost trong bảng nên ratio value/spend là NA. Thứ hạng PS/SO thay đổi theo model không chứng minh tác động nhân quả. Cần chuẩn hóa window, direct policy, QA touch/identity và đo incrementality bằng holdout trước khi điều chỉnh ngân sách lớn.”

## 17. Checklist vận hành attribution so sánh được

### Định nghĩa và nhận diện

- [ ] Business question phân biệt **attributed credit** với **incremental effect**.
- [ ] Có source-of-truth booking_id, booking status as-of, net value, refund/cancel policy.
- [ ] Touch ID unique, event taxonomy, timestamp UTC, user identity scope rõ ràng.
- [ ] Touch được phép sử dụng theo privacy/consent, không ghép identifier trái chính sách.
- [ ] Lookback dài bao nhiêu, biên [start,end), conversion anchor và snapshot chốt.
- [ ] First là **first eligible trong lookback**, không gọi first-ever nếu thiếu lịch sử.
- [ ] Direct, unknown, organic/owned và unattributed được tách rõ.

### Mô hình và đối soát

- [ ] First/last chọn touch bằng timestamp, có tie-break ổn định.
- [ ] Linear được định nghĩa **per touch** hay **per unique channel**.
- [ ] Position rule có xử lý đúng hành trình n=1, n=2, n≥3.
- [ ] Time-decay half-life và normalization ghi rõ nếu được sử dụng.
- [ ] Retry touch ID bị dedupe; click thật không bị xóa tùy tiện.
- [ ] Không lấy impression thụ động hoặc post-booking touch vào model không cho phép.
- [ ] Per-booking sum(weights)=1 cho mọi booking attributed.
- [ ] Per-booking sum(value credits)=net booking value.
- [ ] Toàn bộ attributed + UNATTRIBUTED bằng total confirmed ledger.
- [ ] Fractional booking credits không bị gọi thành unique buyers.
- [ ] Spend được aggregate riêng trước join, không nhân theo touch rows.
- [ ] Chạy sensitivity 7/30/45 và direct included/excluded.
- [ ] Model và data snapshot có version, ghi rõ nguyên nhân backfill/biến động.

### Báo cáo và quyết định

- [ ] Báo absolute n bookings, unique buyers, touch count và unattributed coverage.
- [ ] Báo giá trị theo từng model cùng tổng attributed để người đọc thấy quy tắc chỉ phân bố lại.
- [ ] Paid value/spend phải có chi phí paid cùng scope và chỉ được gọi **proxy** khi thiếu platform revenue.
- [ ] Không tự điền cost=0 cho email/direct nếu không có cost data.
- [ ] Kiểm tra concentration, kênh sample nhỏ, refund/margin và campaign saturation.
- [ ] Không suy lost sales khi tắt kênh bằng first/last attributed value.
- [ ] Nếu quyết định ngân sách, thiết kế holdout/lift test với outcome/guardrails và uncertainty.
- [ ] Có owner, query version, event/booking warehouse watermark và lịch đối soát.

## Ghi nhớ

- **First-touch, last-touch và multi-touch là ba cách chia credit cho cùng booking**, không phải ba định nghĩa tác động nhân quả.
- **Cửa sổ 30 ngày** chỉ nhận touch **trước booking**, gồm biên trái; T19 ngoài cửa sổ, T20 sau conversion và T21 impression thụ động đều không được tính.
- **22 raw events → 21 canonical → 18 eligible touches** trong bảy hành trình được phân bổ.
- **8 booking confirmed = 11,7m net**, gồm **7 attributed = 9,2m** và **1 UNATTRIBUTED = 2,5m**.
- **First** ghi PS/SO/EM/DIR: **4,8/2,1/1,5/0,8m**; **last** ghi **2,7/1,7/1,8/3,0m**.
- **Linear event-level** chia credit cho từng touch nên B03 PS→PS→EM cho PS **2/3**, EM **1/3**; **position 40/20/40** cho PS **60%**, EM **40%**.
- **Tổng fractional credits luôn 7 và attributed net value luôn 9,2m** dưới bốn mô hình chính. Giá trị không phân bổ phải có bucket riêng.
- **Spend paid không đổi**: PS **0,8m**, SO **0,6m**; với linear, ratio value/spend của SO **cao hơn PS**, dù first/last cho kết quả ngược lại.
- **7/30/45d** lần lượt giữ **11/18/19 touch pairs** và phân bổ **7/7/8 bookings**; những đổi khác do horizon không phải booking mới.
- **Bỏ direct** trong last-touch đẩy B01 từ DIR sang EM và B07 sang SO; đây là một model **khác**, cần version.
- **Attribution ≠ incrementality ≠ platform profit**. Muốn biết quảng cáo có thực sự tạo booking tăng thêm, cần causal experiment hoặc thiết kế phản thực tế đáng tin.

Tư duy **“chốt booking và lookback → xác minh touch/identity → loại retry, impression và sự kiện tương lai → xây journey theo booking → tính first/last/multi trọng số bảo toàn → giữ unattributed → nối spend sau tổng hợp → thử sensitivity và kiểm tra độ đầy đủ → tách credit khỏi causal lift”** giúp người làm DATA_ANALYTICS so sánh điểm chạm đầu, cuối và nhiều điểm chạm một cách minh bạch, có thể kiểm toán và không nhầm việc chia công với hiệu quả tạo thêm doanh thu.
