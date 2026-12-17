# Phân khúc theo quy tắc nghiệp vụ, nhu cầu hoặc hành vi

Một nền tảng thuê chỗ ở có 16 tài khoản trong danh sách phân tích. Có người **vừa xác nhận đặt phòng**, người **bắt đầu checkout nhưng chưa có booking**, người **xem nhiều tin để so sánh**, và người **từng đặt phòng nhưng một tháng nay không tương tác**. Nếu đội sản phẩm muốn thiết kế onboarding, nhắc việc hoặc chăm sóc phù hợp, không nên gửi **một thông điệp giống nhau cho tất cả**.

Nhưng một tài khoản có thể đồng thời **mới đăng ký**, **xem nhiều tin** và **đã mở checkout**. Nếu dùng ba điều kiện này để tạo ba danh sách độc lập, cùng một người có thể nhận ba thông điệp mâu thuẫn. Nếu phân khúc theo “nhu cầu gia đình” bằng suy đoán từ IP hoặc hành vi nhạy cảm, hệ thống còn có thể **gắn nhãn sai và vi phạm nguyên tắc quyền riêng tư**. Nếu lấy booking **sau ngày chốt** để phân loại “khách có ý định mua cao” tại ngày chốt, phân tích sẽ bị **rò rỉ thông tin tương lai**.

Bài này thuộc chương **Phân khúc dữ liệu** của module **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích có thể kiểm tra, dùng Python/R khám phá dữ liệu, phân tích nhóm và đưa ra khuyến nghị có căn cứ. Nội dung tập trung vào ba cách phân khúc bổ trợ nhau:

1. **Theo quy tắc nghiệp vụ:** quyền được phục vụ/liên hệ, trạng thái đặt phòng, ưu tiên chăm sóc.
2. **Theo nhu cầu:** sở thích hoặc mục đích **được người dùng tự khai** qua trường dữ liệu có nguồn gốc và quyền sử dụng rõ.
3. **Theo hành vi:** số lượt xem tin, checkout, booking, lần hoạt động gần nhất trong **cửa sổ thời gian được chốt trước**.

Ta sẽ xây **một phân khúc chính không chồng lặp** để điều phối hành động, đồng thời giữ **những thuộc tính và cờ đa nhãn** cho phân tích. Không phải mọi bài toán đều cần một phân khúc chính duy nhất: việc chọn **đa nhãn hay độc quyền** phải bắt đầu từ mục đích sử dụng.

**Toàn bộ tài khoản, sự kiện, sở thích, booking và kết quả trong bài là dữ liệu giả định** để học tập, không phải thông tin về người dùng thực. Mã Python dành cho thực hành; lượt soạn tài liệu này **không chạy Python hoặc vòng Content QA chuyên môn STEP 6**.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, người học có thể:

1. Nêu được mục tiêu kinh doanh của việc phân khúc: **hiểu hành vi**, **cá nhân hóa trải nghiệm**, **định tuyến chăm sóc**, **ưu tiên thử nghiệm** hay **đánh giá kết quả**.
2. Phân biệt **phân khúc nghiệp vụ**, **phân khúc nhu cầu tự khai** và **phân khúc hành vi đo được**.
3. Chốt **đơn vị phân khúc** là tài khoản, người dùng, hộ gia đình, tin, booking hay phiên; biết vì sao không thể thay thế tùy tiện.
4. Thiết kế dữ liệu **as-of snapshot** và cửa sổ lookback **[as_of−30 ngày, as_of)**, **[as_of−7 ngày, as_of)**.
5. Chọn đặc trưng (*features*) đo trước thời điểm phân loại, tránh dùng hành vi tương lai hoặc biến xác định bằng outcome sau đó.
6. Xây quy tắc nghiệp vụ **có thứ tự ưu tiên**, nhóm fallback và điều kiện không được liên hệ.
7. Đánh giá **mutually exclusive**, **collectively exhaustive**, coverage, overlap và tỷ lệ unknown.
8. Giữ tách biệt **nhu cầu tự khai** với **nhu cầu suy đoán từ hành vi**; không lạm dụng dữ liệu nhạy cảm.
9. Tính các feature như **listing views trong 30 ngày**, **checkout trong 7 ngày**, **booking gần đây** và **không hoạt động trong 30 ngày**.
10. Kiểm tra event **trùng, thiếu, sai thời gian, sai định danh, thay đổi taxonomy** trước khi phân nhóm.
11. Lập bảng quy mô từng phân khúc, ma trận **phân khúc × nhu cầu**, và biểu đồ có mẫu số rõ.
12. Thử **sensitivity** khi đổi ngưỡng hành vi hoặc cửa sổ checkout, hiểu khi nào người dùng chuyển nhóm chỉ vì thay rule.
13. Đánh giá outcome **14 ngày sau snapshot** mà không đem outcome đó quay lại làm feature phân khúc.
14. Phân biệt **descriptive association** với **causal impact** của thông điệp/chính sách.
15. Thiết kế A/B hoặc holdout phù hợp để đo hiệu quả can thiệp, kèm guardrails.
16. Bàn giao **metric version, rule priority, nguồn dữ liệu, ngày chốt, QA, quyền sử dụng và lịch tái phân khúc**.

## 2. Phân khúc trả lời câu hỏi nào?

### 2.1. Phân khúc không chỉ là gom các hàng tương tự

Một phân khúc hữu ích cần kết nối **dữ liệu → khác biệt có ý nghĩa → hành động có thể kiểm tra**.

| Câu hỏi thực tế | Phân khúc phù hợp | Đầu ra mong muốn |
| --- | --- | --- |
| Ai đủ điều kiện nhận chiến dịch chăm sóc? | **Quy tắc nghiệp vụ/quyền liên hệ** | Danh sách có thể liên hệ, kèm lý do loại trừ |
| Ai vừa có booking confirmed? | **Trạng thái vòng đời** | Hỗ trợ sau đặt, tránh gửi nhắc checkout |
| Ai đã mở checkout nhưng chưa confirmed? | **Hành vi ý định cao** | Khảo sát điểm nghẽn/nhắc hợp lệ nếu có đồng ý |
| Khách tự khai tìm nơi ở cho công tác hay gia đình? | **Nhu cầu tự khai** | Nội dung phù hợp nhu cầu đã chọn |
| Ai từng đặt nhưng vắng hoạt động 30 ngày? | **Lịch sử + recency** | Nghiên cứu khả năng quay lại; không mặc định họ đã churn vĩnh viễn |
| Nhóm nào có booking trong 14 ngày sau ngày phân loại? | **Đánh giá outcome theo segment đã chốt** | Bảng descriptive conversion, không tự là hiệu quả của campaign |
| Ai có xác suất đặt trong tương lai cao? | **Dự báo propensity** | Mô hình đã kiểm định, khác với rule-based segmentation |

**Phân khúc không thay thế câu hỏi.** Cùng một người có thể là “cần nơi cho gia đình” ở trục nhu cầu và “đang so sánh” ở trục hành vi. Nếu dashboard chỉ cần hiểu dữ liệu, giữ cả hai trục có thể tốt hơn ép người đó vào một nhãn.

### 2.2. Grain quyết định ý nghĩa phân khúc

| Grain | Ví dụ segment | Cảnh báo |
| --- | --- | --- |
| **Account/user** | Đang so sánh nhiều tin | Một user có nhiều thiết bị/sessions, chỉ gán một segment tại snapshot |
| **Session** | Phiên có checkout | Một user có thể ở nhiều segment session cùng ngày |
| **Booking** | Booking đã confirmed/chưa thanh toán | Không đồng nghĩa trạng thái toàn bộ account |
| **Listing** | Tin giá cao/lượt xem thấp | Không phải phân khúc người thuê |
| **Hộ gia đình/tổ chức** | Đơn vị có nhiều account | Cần identity mapping và quyền dùng dữ liệu hợp lệ |

Trong ví dụ, **một hàng feature = một `user_id` đã xác thực tại ngày chốt**. Một khách xem năm tin hay tạo hai session **không trở thành năm khách**.

### 2.3. Rõ mục tiêu trước khi chọn loại phân khúc

Nếu muốn **tối ưu một chiến dịch CRM**, cần phân khúc có thể định tuyến, quy tắc ưu tiên và lọc **được phép liên hệ**. Nếu muốn **hiểu khác biệt nhu cầu**, có thể dùng phân khúc đa chiều, không cần một nhãn độc quyền. Nếu muốn **ước lượng hiệu quả tính năng**, phân khúc phải dựa trên thông tin trước randomization hoặc được diễn giải theo causal design phù hợp.

Không nên xem việc có nhiều segment là thành tựu tự thân; segment chỉ có ích khi **dễ hiểu, có thể tái lập, đủ lớn, ổn định và phục vụ quyết định cụ thể**.

## 3. Ba lớp phân khúc và điều không được đánh đồng

### 3.1. Lớp A — Quy tắc nghiệp vụ

Các rule có thể dựa trên:

- tính đủ điều kiện sử dụng một chương trình (market/product eligibility);
- quyền đồng ý nhận truyền thông theo kênh;
- trạng thái booking hoặc yêu cầu hỗ trợ;
- lịch sử giao dịch đã được xác minh;
- quy tắc tần suất liên hệ và danh sách không gửi.

Ví dụ: **không gửi thông điệp marketing** nếu `crm_optin=False`. Điều này là **cổng kích hoạt chiến dịch**, không tự đồng nghĩa “không được xử lý mọi dữ liệu phân tích”. Cơ sở pháp lý và chính sách sử dụng dữ liệu cho analytics là **một vấn đề riêng**, phải kiểm tra theo phạm vi thực tế.

Với những trường hợp không đủ điều kiện, **đừng đưa họ vào danh sách cần gửi rồi hy vọng hệ thống downstream sẽ chặn**. Hãy thực thi eligibility tại bước tạo audience, đồng thời giữ log audit được phân quyền.

### 3.2. Lớp B — Nhu cầu người dùng tự khai

Trong bài, `declared_need` có thể nhận:

- `family_stay`: người dùng tự chọn nhu cầu phù hợp đi cùng gia đình;
- `short_stay`: người dùng tự chọn tìm chỗ ở ngắn ngày;
- `work_trip`: người dùng tự chọn nhu cầu công tác;
- `unknown`: chưa tự khai hoặc chưa có dữ liệu đáng tin.

Đây là **nhu cầu được chọn trực tiếp trong ví dụ**, không phải hệ thống suy ra từ giới tính, độ tuổi, IP, địa chỉ, tôn giáo, sức khỏe hay dữ liệu nhạy cảm. Nếu người dùng đổi câu trả lời, cần lưu **thời gian hiệu lực** và tôn trọng cập nhật.

**Không coi `unknown` là “không có nhu cầu”.** Chỉ có nghĩa hệ thống **không biết** thuộc tính đó từ nguồn được phép.

### 3.3. Lớp C — Hành vi quan sát

Có thể tính feature ở ngày chốt \(t_0\):

\[
L_{30}(u)
=\#\{\text{listing\_viewed events của }u\text{ trong }[t_0-30d,t_0)\},
\]

\[
C_7(u)
=\#\{\text{checkout\_started events của }u\text{ trong }[t_0-7d,t_0)\},
\]

\[
B_7(u)
=\#\{\text{booking\_confirmed hợp lệ của }u\text{ trong }[t_0-7d,t_0)\}.
\]

Những feature này là **hành vi đã quan sát**, không tự chứng minh ý định nội tâm. Ba lượt xem tin có thể là khách so sánh lựa chọn, nhưng cũng có thể là click trùng, lỗi reload hoặc một khách tìm cho người khác. Gọi segment **“đang so sánh” là giả thuyết vận hành**, không phải chẩn đoán chính xác nhu cầu từng người.

### 3.4. RFM và clustering khác gì quy tắc bài này?

**RFM** (Recency, Frequency, Monetary) là một bộ biến hữu ích nếu giao dịch có giá trị tiền tệ rõ:

- R: thời gian từ giao dịch/hoạt động cuối tới snapshot;
- F: số giao dịch hoặc hoạt động hợp lệ trong kỳ;
- M: giá trị giao dịch hợp lệ với chính sách hoàn/hủy đã chốt.

RFM không tự là một bộ phân khúc; phải chọn cách chia hạng, ngưỡng và hành động. **Clustering** như k-means là cách tìm nhóm từ không gian feature, thường cần chuẩn hóa dữ liệu, quyết định số cụm và giải thích. Rule-based segmentation dễ audit hơn khi ưu tiên là **quy tắc nghiệp vụ có thể triển khai**.

Trong bài, ta **không đưa Monetary vào ví dụ** vì chưa có dữ liệu GMV, hoàn tiền, phí và tiền tệ đáng tin. Không bịa một “mức chi tiêu” từ số lượt xem.

## 4. Hợp đồng snapshot và chống rò rỉ thời gian

**Ngày chốt phân khúc:**

\[
\boxed{t_0=\text{16/11/2026 00:00 UTC}.}
\]

Hai cửa sổ hành vi:

| Feature | Cửa sổ | Biên |
| --- | --- | --- |
| Listing views 30 ngày | 17/10/2026 00:00 đến trước 16/11/2026 00:00 UTC | **[t₀−30d, t₀)** |
| Qualified activity 30 ngày | Cùng khoảng 30 ngày | **[t₀−30d, t₀)** |
| Checkout 7 ngày | 09/11/2026 00:00 đến trước 16/11/2026 00:00 UTC | **[t₀−7d, t₀)** |
| Booking confirmed 7 ngày | Cùng khoảng 7 ngày | **[t₀−7d, t₀)** |
| Checkout 14 ngày (sensitivity) | 02/11 đến trước 16/11 | **[t₀−14d, t₀)** |
| Lịch sử booking | Sau khi account hợp lệ tới trước t₀ | **Không dùng event sau t₀** |
| Future outcome để đánh giá | 16/11 tới trước 30/11/2026 00:00 UTC | **[t₀, t₀+14d)**, chỉ dùng **sau** khi segment đã chốt |

**Tại sao dùng khoảng nửa mở [start,end)?** Để event đúng `t₀` chỉ thuộc cửa sổ sau, không bị đếm vào cả hai snapshot. Sự kiện xảy ra trước t₀ nhưng đến pipeline sau t₀ phải có chính sách **watermark/backfill**; thiếu event lúc chốt snapshot có thể chuyển người sang segment sai.

### 4.1. Event time và ingestion time

- `event_at_utc`: hành vi/trạng thái booking thực sự có hiệu lực;
- `received_at_utc`: lúc warehouse nhận event, dùng phát hiện đến muộn;
- `processed_at_utc`: lúc job tạo feature/segment.

Tính segment từ **event-time theo chính sách as-of**; đồng thời theo dõi **độ đầy đủ ingestion**. Không lọc mọi thứ theo ngày pipeline nhận rồi tuyên bố đó là hành vi của khách trong ngày.

### 4.2. Chống lộ outcome tương lai (*target leakage*)

Khi chốt segment ở 16/11, **không được** dùng booking ngày 20/11, 25/11 hoặc 29/11 để:

- tính “recent booking” của 16/11;
- tạo flag “đã chuyển đổi” rồi đánh giá tỷ lệ đặt tương lai;
- gán lại user sang nhóm có vẻ dự đoán tốt nhất.

Nếu muốn đo **booking 14 ngày sau phân khúc**, giữ nguyên **nhãn segment tại 16/11** rồi theo dõi kết quả đến 30/11. Đây là một **temporal holdout**, không phải bằng chứng về hiệu quả của chiến dịch nếu chưa có nhóm đối chứng.

## 5. Bộ dữ liệu giả định: 16 tài khoản và ba trục thông tin

### 5.1. Thông tin account trước t₀

| User | Tuổi account (ngày) | Đủ điều kiện chương trình? | Đồng ý CRM? | Nhu cầu tự khai |
| --- | ---: | --- | --- | --- |
| u01 | 40 | Có | Có | short_stay |
| u02 | 30 | Có | Có | family_stay |
| u03 | 5 | Có | Có | work_trip |
| u04 | 45 | Có | Có | short_stay |
| u05 | 90 | Có | Có | family_stay |
| u06 | 12 | Có | Có | family_stay |
| u07 | 100 | Có | Có | work_trip |
| u08 | 4 | Có | Có | unknown |
| u09 | 200 | Có | Có | short_stay |
| u10 | 140 | Có | Có | family_stay |
| u11 | 220 | Có | Có | unknown |
| u12 | 3 | Có | Có | work_trip |
| u13 | 6 | Có | Có | unknown |
| u14 | 80 | Có | Có | short_stay |
| u15 | 120 | Có | **Không** | family_stay |
| u16 | 30 | **Không** | Có | unknown |

Có **14 tài khoản được phép đưa vào audience CRM** theo hai cổng minh họa, hai tài khoản bị chặn vì **không đồng ý liên hệ** hoặc **không đủ điều kiện chương trình**.

**Lưu ý:** “đủ điều kiện” là quy tắc chương trình của ví dụ, **không phải đánh giá giá trị con người hay đặc điểm nhân khẩu học**. Người không nhận thông điệp vẫn có thể sử dụng sản phẩm hoặc booking tùy chính sách; đừng gắn nhãn “không có giá trị”.

### 5.2. Tóm tắt hành vi trước snapshot

Dữ liệu event ở notebook tạo ra các đặc trưng sau; mọi số đều tính từ **sự kiện logic đã dedupe**:

| User | Views 30d | Checkout 7d | Confirmed 7d | Có booking lịch sử? | Qualified activity 30d? | Tín hiệu chính |
| --- | ---: | ---: | ---: | --- | --- | --- |
| u01 | 2 | 1 | 1 | Có | Có | Vừa booking |
| u02 | 3 | 1 | 1 | Có | Có | Vừa booking dù xem nhiều tin |
| u03 | 4 | 1 | 0 | Không | Có | Checkout chưa confirmed, account mới |
| u04 | 2 | 1 | 0 | Không | Có | Checkout chưa confirmed |
| u05 | 4 | 1 | 0 | Có | Có | Checkout chưa confirmed, từng booking trước đây |
| u06 | 3 | 0 | 0 | Không | Có | Xem nhiều tin |
| u07 | 4 | 0 | 0 | Không | Có | Xem nhiều tin |
| u08 | 3 | 0 | 0 | Không | Có | Xem nhiều tin dù account mới |
| u09 | 3 | **0** | 0 | Không | Có | Xem nhiều tin; checkout từ **10 ngày trước** |
| u10 | 0 | 0 | 0 | Có | **Không** | Từng booking, vắng hoạt động >30d |
| u11 | 0 | 0 | 0 | Có | **Không** | Từng booking, vắng hoạt động >30d |
| u12 | 1 | 0 | 0 | Không | Có | Account mới, ít tín hiệu |
| u13 | 0 | 0 | 0 | Không | Không | Account mới, chưa có activity |
| u14 | 1 | 0 | 0 | Không | Có | Ít tín hiệu và account không mới |
| u15 | 3 | 1 | 1 | Có | Có | **Không được gửi CRM** |
| u16 | 4 | 1 | 0 | Không | Có | **Không đủ điều kiện chương trình** |

**Đừng hiểu cột “Có booking lịch sử?” là booking trong 7 ngày.** u05 có booking cũ 65 ngày trước nhưng **không** có booking trong 7 ngày; u10/u11 có booking cũ và **không** có qualified activity 30 ngày. Việc dùng đúng lookback là cốt lõi để tách nhóm.

### 5.3. Vì sao hai cờ chồng lặp không sai?

u03 đồng thời:

- account mới 5 ngày;
- có 4 listing views trong 30 ngày;
- có checkout trong 7 ngày, chưa confirmed.

Nếu hệ thống cần **một hành động chính**, nên chọn ưu tiên **“checkout chưa hoàn tất”** thay vì gửi đồng thời ba loại thông điệp. Nhưng trong phân tích ta vẫn giữ `is_new=True` và `high_browse=True`; **không xóa thông tin chỉ vì đã chọn một segment chính**.

## 6. Thiết kế phân khúc chính có thứ tự ưu tiên

### 6.1. Quy tắc được chốt trước

Với một user ở t₀, các bước kiểm tra theo **đúng thứ tự**:

| Ưu tiên | Điều kiện | Segment code | Ý định sử dụng |
| --- | --- | --- | --- |
| **0** | Không đủ điều kiện **hoặc** không đồng ý CRM | `EXCLUDED` | **Không đưa vào audience gửi** |
| **1** | Có booking confirmed hợp lệ trong 7 ngày | `RECENT_BOOKED` | Chăm sóc sau booking, tránh nhắc checkout |
| **2** | Có checkout trong 7 ngày và chưa có booking 7 ngày | `CHECKOUT_FOLLOWUP` | Nghiên cứu/giúp tháo gỡ checkout, tùy quyền liên hệ |
| **3** | Có **≥3** listing views trong 30 ngày | `COMPARING` | Nội dung giúp so sánh tin phù hợp |
| **4** | Có booking lịch sử, **không** có qualified activity trong 30 ngày | `WINBACK_CANDIDATE` | Đánh giá khả năng quay lại, không coi churn vĩnh viễn |
| **5** | Tuổi account **<7 ngày** | `NEW_ONBOARDING` | Hướng dẫn làm quen |
| **6** | Các trường hợp còn lại | `LOW_SIGNAL` | Không đoán nhu cầu; tiếp tục quan sát |

Các mốc 7 ngày, 30 ngày, 3 views là **ngưỡng nghiệp vụ minh họa**, không phải chuẩn ngành. Trước khi triển khai thực tế cần khảo sát phân phối, QA và thử nghiệm độ nhạy.

### 6.2. Phân biệt “candidate flags” với segment cuối

Các flag **có thể cùng đúng**:

- `recent_booked_flag`;
- `checkout_without_booking_flag`;
- `high_browse_flag`;
- `inactive_past_buyer_flag`;
- `new_account_flag`.

Một user có thể có 4 views và checkout, nên **high_browse** và **checkout_without_booking** đều đúng. Đó không phải dữ liệu lỗi.

Khi áp **first matching rule wins** với rule đã xếp hạng, **mỗi user** nhận **chính xác một segment chính**. Điều kiện cần:

\[
\boxed{
\sum_{s\in\mathcal{S}}\mathbf{1}\{G(u)=s\}=1
\quad\forall u\text{ trong population}.
}
\]

Điều này vừa thể hiện tính **không chồng lặp** (*mutually exclusive*), vừa thể hiện mọi user đều có nhóm (*collectively exhaustive*) nhờ `LOW_SIGNAL`.

### 6.3. Kết quả từ 16 user giả định

| Segment | User | Số user | Tỷ lệ trên 16 |
| --- | --- | ---: | ---: |
| **EXCLUDED** | u15, u16 | **2** | **12,50%** |
| **RECENT_BOOKED** | u01, u02 | **2** | **12,50%** |
| **CHECKOUT_FOLLOWUP** | u03, u04, u05 | **3** | **18,75%** |
| **COMPARING** | u06, u07, u08, u09 | **4** | **25,00%** |
| **WINBACK_CANDIDATE** | u10, u11 | **2** | **12,50%** |
| **NEW_ONBOARDING** | u12, u13 | **2** | **12,50%** |
| **LOW_SIGNAL** | u14 | **1** | **6,25%** |
| **Tổng** | | **16** | **100,00%** |

Trong **14 user contactable**, các segment hành động có tổng:

\[
2+3+4+2+2+1=\boxed{14}.
\]

Không được gửi CRM cho hai user ở `EXCLUDED` chỉ vì dữ liệu cho thấy họ “có ý định cao”. Quyền liên hệ và eligibility đứng **trước** mọi tín hiệu hành vi trong ladder.

### 6.4. Tại sao `RECENT_BOOKED` được ưu tiên trước checkout?

u01/u02 vừa có checkout **và** booking confirmed. Nếu chỉ kiểm tra `checkout_7d>0` rồi đặt tên “bỏ dở thanh toán”, hai người đã hoàn tất booking có thể nhận nhắc **“hãy đặt ngay”** không phù hợp.

Trong contract này, **booking confirmed 7 ngày đứng trên checkout 7 ngày**. Ở production, cần tốt hơn bằng cách nối **booking_id ↔ checkout_attempt_id** để xác định checkout nào thực sự bỏ dở; chỉ so tổng event ở cấp user có thể gắn nhầm nếu một account có **nhiều checkout attempts đồng thời**.

## 7. Nhu cầu tự khai là một trục độc lập, không bị nuốt bởi nhãn hành vi

### 7.1. Hai chiều tạo một ma trận, không nhất thiết tạo “siêu segment”

Một khách `COMPARING` có thể có nhu cầu:

- `family_stay`: ưu tiên cấu hình phù hợp đi cùng gia đình theo lựa chọn tự khai;
- `short_stay`: ưu tiên thông tin thuê ngắn ngày;
- `work_trip`: quan tâm tiện ích phục vụ công việc theo lựa chọn tự khai;
- `unknown`: không đoán và không áp thông điệp cá nhân hóa từ dữ liệu thiếu.

Có thể giữ cột `primary_segment` và `declared_need` song song, tạo cross-tab để kiểm tra **quy mô ô** trước khi triển khai.

### 7.2. Đếm phân bố nhu cầu trong 16 user

| Nhu cầu tự khai | User | Số user |
| --- | --- | ---: |
| `family_stay` | u02, u05, u06, u10, u15 | **5** |
| `short_stay` | u01, u04, u09, u14 | **4** |
| `work_trip` | u03, u07, u12 | **3** |
| `unknown` | u08, u11, u13, u16 | **4** |
| **Tổng** | | **16** |

Nếu chỉ xét **14 user được phép gửi CRM**, `family_stay` còn 4 và `unknown` còn 3; tổng các nhóm nhu cầu là \(4+4+3+3=14\). Các số này có mẫu số khác nhau: **đừng so 5/16 với 4/14 rồi nói nhu cầu gia đình “giảm”**.

### 7.3. Nhu cầu có thể thay đổi theo thời gian

Một người từng chọn “work trip” có thể tháng sau tìm nơi ở cho gia đình. Nếu hệ thống lưu lựa chọn ở nhiều thời điểm:

- lưu `declared_at_utc` và thời điểm hiệu lực;
- chọn bản được quyền sử dụng **đang có hiệu lực tại t₀**;
- không dùng câu trả lời cập nhật **sau t₀** để xây lịch sử snapshot;
- có cách xóa/đổi sở thích và chặn gửi khi người dùng rút đồng ý.

**Không tự suy nhu cầu nhạy cảm** chỉ từ hành vi đặt phòng hay thông tin nhân khẩu học. Với `unknown`, nội dung nên trung tính hoặc cho phép người dùng tự chọn.

## 8. Thiết kế dữ liệu: chuẩn hóa nguồn trước khi phân khúc

### 8.1. Bảng nguồn tối thiểu

| Bảng | Grain | Trường cần thiết | Kiểm tra |
| --- | --- | --- | --- |
| `accounts` | Một account tại snapshot | user_id, signup_at, eligibility, CRM opt-in, declared_need | Không duplicate user, time zero hợp lệ |
| `product_events` | Một event logic | event_id, user_id, event_name, event_at, received_at | Dedupe retry, taxonomy đúng |
| `booking_events` | Booking/status event | booking_id, user_id, confirmed_at, status | Booking confirmed authoritative, không count hai lần cùng booking |
| `segment_snapshot` | Một user × t₀ × rule_version | features, flags, primary_segment | Đúng một nhãn, có nguồn, không leakage |
| `future_outcomes` | Một booking/transaction sau t₀ | user_id, booking_id, confirmed_at | Không dùng để tạo features trước t₀ |
| `campaign_assignments` | Một user × campaign/experiment | assignment, eligibility, delivered, opened | Giữ holdout, không suy causal từ recipients-only |

Dữ liệu ví dụ không cố gắng tái hiện mọi quy tắc booking nghiệp vụ. Đối với sản phẩm thật, booking status, cancellation, refund, timezone, join quality và identity đều cần contract riêng.

### 8.2. Phân biệt active event và outcome

Trong bài, qualified activities là:

- `search_results_viewed`;
- `listing_viewed`;
- `checkout_started`.

`booking_confirmed` là **outcome event** từ backend. Nó làm tăng `historical_bookings` và `bookings_7d`, nhưng **không tự biến một account thành active trong 30 ngày** nếu không có qualified activity được ghi nhận. `push_delivered` cũng không có nghĩa người dùng đã quay lại.

Nếu muốn định nghĩa “active 30 ngày” bao gồm booking, đó là **một metric khác**: cần thay và version hóa rõ, không âm thầm dùng mọi event.

### 8.3. Những lỗi dữ liệu ảnh hưởng segment

- **Retry:** cùng event_id gửi hai lần → view count bị nhân đôi nếu dùng raw rows.
- **Duplicate booking statuses:** cùng booking_id confirmed nhiều lần → flag giao dịch gần đây sai.
- **Missing checkout:** một người chuyển từ `CHECKOUT_FOLLOWUP` sang `COMPARING` dù hành vi không đổi.
- **Client clock skew:** event bị gán vào sai cửa sổ 7 ngày.
- **Identity fragmentation:** user chuyển Web↔App nhưng ID không nối được, view count bị chia nhỏ.
- **Consent stale:** người rút quyền liên hệ vẫn còn trên danh sách gửi.
- **Late event:** feature snapshot sau backfill khác snapshot trước backfill, cần quản lý phiên bản.

## 9. Đo chất lượng của một hệ thống phân khúc rule-based

### 9.1. Tính bao phủ, độc quyền và nhóm unknown

Với \(\mathcal{S}\) là danh sách segment:

- **Coverage:** tỷ lệ tài khoản có segment hợp lệ (gồm fallback).
- **Exclusivity:** số user gán **hơn một primary segment** phải bằng 0.
- **Fallback rate:** tỷ lệ `LOW_SIGNAL` để phát hiện rule chưa bao phủ dữ liệu.
- **Eligibility exclusion rate:** tỷ lệ `EXCLUDED`, cần theo dõi theo **lý do nghiệp vụ/quyền**, nhưng không tự coi cao/thấp là tốt/xấu.
- **Unknown need rate:** tỷ lệ chưa có nhu cầu tự khai, không tự gán 0 hoặc “không quan tâm”.

Trong ví dụ:

\[
\text{Primary coverage}=\frac{16}{16}=100\%,
\qquad
\text{LOW\_SIGNAL}=\frac{1}{16}=6{,}25\%.
\]

**Coverage 100% không chứng minh phân khúc có ích**, vì một hệ thống gắn mọi user vào `LOW_SIGNAL` cũng có coverage 100%. Cần kết hợp tính hợp lý, sự ổn định, kết quả tương lai và khả năng hành động.

### 9.2. Overlap giữa các cờ gốc

Các cờ candidate có thể chồng lặp:

| User | Booked gần đây | Checkout chưa booked | ≥3 views | Account mới | Primary segment |
| --- | --- | --- | --- | --- | --- |
| **u02** | Có | Không | Có | Không | RECENT_BOOKED |
| **u03** | Không | Có | Có | **Có** | CHECKOUT_FOLLOWUP |
| **u05** | Không | Có | Có | Không | CHECKOUT_FOLLOWUP |
| **u08** | Không | Không | Có | **Có** | COMPARING |
| **u15** | Có | Không | Có | Không | **EXCLUDED** |

Việc xếp priority giúp **điều phối chiến dịch**, không xóa những biến còn lại. Trong bảng feature, giữ cả năm cờ để báo overlap và phân tích sâu.

### 9.3. Kích thước nhóm và tính ổn định

Một nhóm chỉ có **1–2 user** không đủ để ước lượng outcome chắc chắn. Trong thực tế cần xem:

- % của population và volume tuyệt đối;
- phân phối theo cohort, market, platform, acquisition;
- biến động kích thước nhóm khi thay ngưỡng 3 views thành 4;
- user migration giữa các snapshot;
- độ trễ tracking và event completeness;
- liệu nhóm có thể được **phục vụ bằng hành động riêng** hay không.

Nếu segment chuyển hàng loạt chỉ vì một lần reload hoặc đổi SDK, bộ quy tắc đang **thiếu ổn định**.

## 10. Đo hiệu quả mà không nhầm tương quan với tác động

### 10.1. Kết quả được quan sát sau snapshot

Giả sử chỉ để học, trong **14 ngày sau 16/11**, những user sau có booking confirmed mới:

\[
\{u03,u05,u06,u08,u10,u12,u15\}.
\]

Đó là **7/16** user trong toàn bộ 16 tài khoản. Trong số **14 tài khoản contactable**, sáu user có booking trong 14 ngày (không tính u15 vì không đồng ý CRM):

\[
\boxed{
\frac{6}{14}\approx42{,}86\%.
}
\]

Việc u15 có booking tương lai **không làm u15 trở thành contactable tại t₀**. Đừng dùng outcome để thay đổi quyền liên hệ.

### 10.2. Outcome theo primary segment đã chốt

| Segment tại 16/11 | N user | Booking trong 14 ngày sau | Tỷ lệ mô tả |
| --- | ---: | ---: | ---: |
| EXCLUDED | 2 | 1 | 50,00% — **không phải audience gửi** |
| RECENT_BOOKED | 2 | 0 | 0,00% |
| CHECKOUT_FOLLOWUP | 3 | 2 | 66,67% |
| COMPARING | 4 | 2 | 50,00% |
| WINBACK_CANDIDATE | 2 | 1 | 50,00% |
| NEW_ONBOARDING | 2 | 1 | 50,00% |
| LOW_SIGNAL | 1 | 0 | 0,00% |
| **Tổng** | **16** | **7** | **43,75%** |

**Không diễn giải:** “Gửi chiến dịch checkout follow-up sẽ tạo conversion 66,67%.” Ta chưa gửi chiến dịch nào và **không có đối chứng**. Nhóm checkout vốn có ý định cao hơn, nên outcome tự nhiên cao hơn có thể do **selection** chứ không phải can thiệp.

### 10.3. Đánh giá đúng một hành động

Nếu muốn biết nhắc checkout có làm tăng booking hay không:

1. Chốt audience `CHECKOUT_FOLLOWUP` bằng dữ liệu **trước randomization**.
2. Kiểm tra eligibility/consent, không tự gửi cho `EXCLUDED`.
3. Randomize user đủ điều kiện thành **treatment** và **holdout**.
4. Định nghĩa primary outcome như booking confirmed hợp lệ **trong 14 ngày**, guardrail về hủy/complaint/notification fatigue.
5. Giữ **intent-to-treat** ở đơn vị user; không chỉ phân tích người đã mở thông điệp.
6. Tính effect, CI, test có kế hoạch, kiểm tra data quality và multiplicity.
7. Nếu thử nhiều segment, cần pre-specify hierarchy và điều chỉnh suy luận khi cần.

Đây mới là cách tách **hiệu quả can thiệp** khỏi **khác biệt cơ bản giữa các segment**.

## 11. Thực hành Python: từ event thô đến phân khúc có thể audit

Các ô dùng **pandas, NumPy, matplotlib, seaborn** và **SciPy** (phần CI). Không cần dữ liệu ngoài. Mã tự tạo bảng account/event đã giới thiệu; mỗi khối code có assertion để người học tự kiểm tra.

**Mã dưới đây được biên soạn nhưng không chạy ở lượt ghi tài liệu này.** Khi thực hành hoặc Content QA ở bước tiếp theo, cần chạy các ô theo thứ tự và đối soát với bảng thủ công. Đặc biệt, các số lượng là **kỳ vọng của dữ liệu dựng**, không phải kết quả truy vấn dữ liệu thật.

### Ô 1 — Chốt as-of, cửa sổ và account population

~~~python
import numpy as np
import pandas as pd

AS_OF_UTC = pd.Timestamp("2026-11-16T00:00:00Z")
FUTURE_END_UTC = AS_OF_UTC + pd.Timedelta(days=14)
SEGMENT_VERSION = "crm_business_need_behavior_v1"

QUALIFIED_ACTIVITY = {
    "search_results_viewed",
    "listing_viewed",
    "checkout_started",
}
OUTCOME_EVENTS = {"booking_confirmed"}
PASSIVE_EVENTS = {"push_delivered"}

specs = [
    ("u01", 40,  True,  True,  "short_stay"),
    ("u02", 30,  True,  True,  "family_stay"),
    ("u03",  5,  True,  True,  "work_trip"),
    ("u04", 45,  True,  True,  "short_stay"),
    ("u05", 90,  True,  True,  "family_stay"),
    ("u06", 12,  True,  True,  "family_stay"),
    ("u07", 100, True,  True,  "work_trip"),
    ("u08",  4,  True,  True,  "unknown"),
    ("u09", 200, True,  True,  "short_stay"),
    ("u10", 140, True,  True,  "family_stay"),
    ("u11", 220, True,  True,  "unknown"),
    ("u12",  3,  True,  True,  "work_trip"),
    ("u13",  6,  True,  True,  "unknown"),
    ("u14", 80,  True,  True,  "short_stay"),
    ("u15", 120, True,  False, "family_stay"),
    ("u16", 30,  False, True,  "unknown"),
]

users = pd.DataFrame(
    specs,
    columns=[
        "user_id", "signup_age_days", "eligible_program",
        "crm_optin", "declared_need",
    ],
)
users["signup_at_utc"] = (
    AS_OF_UTC
    - pd.to_timedelta(users["signup_age_days"], unit="D")
)
users["contactable"] = (
    users["eligible_program"] & users["crm_optin"]
)

assert len(users) == 16
assert users["user_id"].is_unique
assert int(users["contactable"].sum()) == 14
assert set(users["declared_need"]) == {
    "short_stay", "family_stay", "work_trip", "unknown"
}
assert users["signup_at_utc"].lt(AS_OF_UTC).all()
assert users["signup_age_days"].ge(0).all()

print(users.to_string(index=False))
~~~

Dữ liệu nhu cầu được giả định là **người dùng tự chọn**. Trong sản phẩm thật, giữ provenance/consent cho trường này, tách biệt điều kiện marketing, và không lấy dữ liệu thiếu để tạo suy đoán nhạy cảm.

### Ô 2 — Tạo 65 sự kiện logic lịch sử

~~~python
# Mỗi tuple: (event_name, số ngày trước AS_OF).
event_specs = {
    "u01": [
        ("search_results_viewed", 6),
        ("listing_viewed", 4), ("listing_viewed", 3),
        ("checkout_started", 2), ("booking_confirmed", 1),
    ],
    "u02": [
        ("search_results_viewed", 8),
        ("listing_viewed", 7), ("listing_viewed", 6),
        ("listing_viewed", 5), ("checkout_started", 5),
        ("booking_confirmed", 4),
    ],
    "u03": [
        ("search_results_viewed", 4),
        ("listing_viewed", 4), ("listing_viewed", 3),
        ("listing_viewed", 2), ("listing_viewed", 2),
        ("checkout_started", 1),
    ],
    "u04": [
        ("search_results_viewed", 10),
        ("listing_viewed", 8), ("listing_viewed", 7),
        ("checkout_started", 3),
    ],
    "u05": [
        ("listing_viewed", 20), ("listing_viewed", 17),
        ("listing_viewed", 10), ("listing_viewed", 6),
        ("checkout_started", 5), ("booking_confirmed", 65),
    ],
    "u06": [
        ("search_results_viewed", 4),
        ("listing_viewed", 4), ("listing_viewed", 3),
        ("listing_viewed", 2),
    ],
    "u07": [
        ("search_results_viewed", 11),
        ("listing_viewed", 12), ("listing_viewed", 10),
        ("listing_viewed", 7), ("listing_viewed", 5),
    ],
    "u08": [
        ("search_results_viewed", 3),
        ("listing_viewed", 3), ("listing_viewed", 2),
        ("listing_viewed", 1),
    ],
    "u09": [
        ("search_results_viewed", 12),
        ("listing_viewed", 12), ("listing_viewed", 9),
        ("listing_viewed", 8), ("checkout_started", 10),
    ],
    "u10": [
        ("booking_confirmed", 80),
        ("search_results_viewed", 40),
        ("listing_viewed", 40),
    ],
    "u11": [
        ("booking_confirmed", 95), ("listing_viewed", 35),
    ],
    "u12": [
        ("search_results_viewed", 1), ("listing_viewed", 1),
    ],
    "u13": [],
    "u14": [
        ("search_results_viewed", 15),
        ("listing_viewed", 15),
    ],
    "u15": [
        ("listing_viewed", 7), ("listing_viewed", 5),
        ("listing_viewed", 4), ("checkout_started", 3),
        ("booking_confirmed", 2),
    ],
    "u16": [
        ("search_results_viewed", 6),
        ("listing_viewed", 6), ("listing_viewed", 5),
        ("listing_viewed", 4), ("listing_viewed", 3),
        ("checkout_started", 2),
    ],
}

records = []
for user_id, actions in event_specs.items():
    for j, (name, days_ago) in enumerate(actions, start=1):
        event_time = (
            AS_OF_UTC - pd.Timedelta(days=days_ago)
            + pd.Timedelta(minutes=10*j)
        )
        event_id = f"ev{len(records)+1:03d}"

        records.append({
            "event_id": event_id,
            "user_id": user_id,
            "event_name": name,
            "event_at_utc": event_time,
            "received_at_utc": event_time + pd.Timedelta(
                minutes=15 if name == "booking_confirmed" else 2
            ),
            "booking_id": (
                f"book-{user_id}-{j}"
                if name == "booking_confirmed" else None
            ),
            "source": (
                "booking_backend"
                if name == "booking_confirmed"
                else "product_client"
            ),
        })

events = pd.DataFrame(records)

assert len(events) == 65
assert events["event_id"].is_unique
assert events["event_name"].eq(
    "booking_confirmed"
).sum() == 6
assert events["booking_id"].nunique() == 6
assert events["event_at_utc"].lt(AS_OF_UTC).all()

print(events.head(10).to_string(index=False))
~~~

Lịch sử trong ví dụ có thể **không có event mới** của một user trong 30 ngày nhưng vẫn có booking cũ. u10/u11 chính là hai trường hợp như vậy. Với dữ liệu thật, cần kiểm tra booking đủ trạng thái hợp lệ, cancellation, timezone và clock skew.

### Ô 3 — Thêm một push thụ động và một log retry

~~~python
push_at = AS_OF_UTC - pd.Timedelta(days=1)
passive_push = pd.DataFrame([{
    "event_id": "passive-u13",
    "user_id": "u13",
    "event_name": "push_delivered",
    "event_at_utc": push_at,
    "received_at_utc": push_at + pd.Timedelta(minutes=2),
    "booking_id": None,
    "source": "notification_service",
}])

retry = events.loc[
    events["user_id"].eq("u06")
    & events["event_name"].eq("listing_viewed")
].head(1).copy()
assert len(retry) == 1

# Retry giữ nguyên event_id và payload business.
retry["received_at_utc"] += pd.Timedelta(minutes=30)

raw = (
    pd.concat([events, passive_push, retry], ignore_index=True)
    .sample(frac=1, random_state=32)
    .reset_index(drop=True)
)

assert len(raw) == 67
assert raw["event_id"].duplicated().sum() == 1
assert raw["event_name"].eq("push_delivered").sum() == 1

print("Raw log rows:", len(raw))
~~~

Một push được giao **không chứng minh user đã mở app**. Một log retry **không phải listing view mới**. Chúng cần bị loại hoặc dedupe theo đúng event contract trước khi xây feature.

### Ô 4 — Dedupe, kiểm tra payload và tách ba loại sự kiện

~~~python
payload_fields = [
    "user_id", "event_name", "event_at_utc",
    "booking_id", "source",
]
payload_variants = (
    raw.groupby("event_id")[payload_fields]
    .nunique(dropna=False)
)
assert payload_variants.le(1).all().all()

canonical = (
    raw.sort_values(
        ["received_at_utc", "event_id"],
        kind="mergesort",
    )
    .drop_duplicates("event_id", keep="first")
    .reset_index(drop=True)
)

qualified = canonical.loc[
    canonical["event_name"].isin(QUALIFIED_ACTIVITY)
].copy()
confirmed = canonical.loc[
    canonical["event_name"].isin(OUTCOME_EVENTS)
].copy()
passive = canonical.loc[
    canonical["event_name"].isin(PASSIVE_EVENTS)
].copy()

assert len(canonical) == 66
assert len(qualified) == 59
assert len(confirmed) == 6
assert len(passive) == 1
assert len(qualified) + len(confirmed) + len(passive) == 66
assert canonical["event_id"].is_unique
assert confirmed["booking_id"].is_unique
assert canonical["event_at_utc"].lt(AS_OF_UTC).all()
assert canonical["user_id"].isin(users["user_id"]).all()

print({
    "raw": len(raw),
    "canonical": len(canonical),
    "qualified": len(qualified),
    "confirmed": len(confirmed),
    "passive": len(passive),
})
~~~

Trong hệ thống thật, **cùng booking_id** có thể có nhiều event ID/status update. Dedupe bằng event ID không thay thế việc lấy **first qualifying confirmed booking** theo booking ID nghiệp vụ.

### Ô 5 — Hàm feature dựa trên as-of, không dùng tương lai

~~~python
def event_count_by_user(
    event_frame, names, *, start=None, end=AS_OF_UTC
):
    mask = (
        event_frame["event_name"].isin(names)
        & event_frame["event_at_utc"].lt(end)
    )
    if start is not None:
        mask &= event_frame["event_at_utc"].ge(start)

    return (
        event_frame.loc[mask]
        .groupby("user_id")["event_id"].nunique()
    )


def make_features(account_frame, event_frame, as_of=AS_OF_UTC):
    result = account_frame.copy()

    if not result["user_id"].is_unique:
        raise ValueError("Feature grain phải là một hàng/user")
    if result["signup_at_utc"].ge(as_of).any():
        raise ValueError("Account đăng ký ở/sau snapshot")

    before = event_frame.loc[
        event_frame["event_at_utc"].lt(as_of)
    ]
    week_start = as_of - pd.Timedelta(days=7)
    two_week_start = as_of - pd.Timedelta(days=14)
    month_start = as_of - pd.Timedelta(days=30)

    count_specs = [
        ("listing_views_30d", {"listing_viewed"}, month_start),
        ("checkout_7d", {"checkout_started"}, week_start),
        ("checkout_14d", {"checkout_started"}, two_week_start),
        ("confirmed_7d", {"booking_confirmed"}, week_start),
        ("historical_confirmed", {"booking_confirmed"}, None),
        ("qualified_30d", QUALIFIED_ACTIVITY, month_start),
    ]

    for column, names, start in count_specs:
        counts = event_count_by_user(
            before, names, start=start, end=as_of
        )
        result[column] = (
            result["user_id"].map(counts)
            .fillna(0).astype(int)
        )

    last_activity = (
        before.loc[
            before["event_name"].isin(QUALIFIED_ACTIVITY)
        ]
        .groupby("user_id")["event_at_utc"].max()
    )
    result["last_qualified_at_utc"] = (
        result["user_id"].map(last_activity)
    )

    result["signup_age_days"] = (
        (as_of - result["signup_at_utc"])
        .dt.total_seconds() / 86_400
    )
    result["contactable"] = (
        result["eligible_program"] & result["crm_optin"]
    )
    return result


features = make_features(users, canonical, AS_OF_UTC)

assert features.shape[0] == 16
assert features["user_id"].is_unique
assert int(features["confirmed_7d"].sum()) == 3
assert int(features["historical_confirmed"].sum()) == 6
assert int(features["checkout_7d"].sum()) == 7
assert features["listing_views_30d"].ge(0).all()

print(features[[
    "user_id", "listing_views_30d", "checkout_7d",
    "checkout_14d", "confirmed_7d",
    "historical_confirmed", "qualified_30d",
]].to_string(index=False))
~~~

Hàm này chỉ tính **sự kiện có event time trước as-of**, không chạm vào outcome sau ngày chốt. Trong production, phải thêm kiểm soát ingestion watermark và kiểm tra **đúng ID/account** ở thời điểm sự kiện; hai điều đó không được giải quyết chỉ bằng phép lọc timestamp.

### Ô 6 — Giữ các cờ ứng viên chồng lặp để audit

~~~python
features["flag_recent_booked"] = (
    features["confirmed_7d"] >= 1
)
features["flag_checkout_unbooked"] = (
    (features["checkout_7d"] >= 1)
    & features["confirmed_7d"].eq(0)
)
features["flag_high_browse"] = (
    features["listing_views_30d"] >= 3
)
features["flag_inactive_past_buyer"] = (
    features["historical_confirmed"].ge(1)
    & features["qualified_30d"].eq(0)
)
features["flag_new_account"] = (
    features["signup_age_days"] < 7
)

flag_cols = [
    "flag_recent_booked", "flag_checkout_unbooked",
    "flag_high_browse", "flag_inactive_past_buyer",
    "flag_new_account",
]
features["n_candidate_flags"] = (
    features[flag_cols].sum(axis=1)
)

assert features["flag_recent_booked"].sum() == 3
assert features["flag_checkout_unbooked"].sum() == 4
assert features["flag_high_browse"].sum() == 9
assert features["flag_inactive_past_buyer"].sum() == 2
assert features["flag_new_account"].sum() == 4
assert features["n_candidate_flags"].max() >= 2

print(features[[
    "user_id", "contactable",
    "n_candidate_flags", *flag_cols,
]].to_string(index=False))
~~~

Các cờ **không phải các nhóm loại trừ lẫn nhau**. Ví dụ u03 vừa mới, vừa xem nhiều, vừa checkout. Điều này chỉ trở thành vấn đề nếu hệ thống gửi riêng một campaign cho **mọi flag** mà không có chính sách arbitration/frequency cap.

### Ô 7 — Gán primary segment theo thứ tự ưu tiên

~~~python
SEGMENT_ORDER = [
    "EXCLUDED",
    "RECENT_BOOKED",
    "CHECKOUT_FOLLOWUP",
    "COMPARING",
    "WINBACK_CANDIDATE",
    "NEW_ONBOARDING",
    "LOW_SIGNAL",
]


def assign_primary_segment(
    row, *, browse_threshold=3, checkout_window_days=7
):
    if not bool(row["contactable"]):
        return "EXCLUDED"

    if int(row["confirmed_7d"]) >= 1:
        return "RECENT_BOOKED"

    if checkout_window_days == 7:
        checkout_count = int(row["checkout_7d"])
    elif checkout_window_days == 14:
        checkout_count = int(row["checkout_14d"])
    else:
        raise ValueError("Demo chỉ hỗ trợ checkout 7 hoặc 14 ngày")

    if checkout_count >= 1:
        return "CHECKOUT_FOLLOWUP"

    if int(row["listing_views_30d"]) >= browse_threshold:
        return "COMPARING"

    if (
        int(row["historical_confirmed"]) >= 1
        and int(row["qualified_30d"]) == 0
    ):
        return "WINBACK_CANDIDATE"

    if float(row["signup_age_days"]) < 7:
        return "NEW_ONBOARDING"

    return "LOW_SIGNAL"


features["primary_segment"] = features.apply(
    assign_primary_segment, axis=1
)

segment_counts = (
    features["primary_segment"]
    .value_counts()
    .reindex(SEGMENT_ORDER, fill_value=0)
)

assert segment_counts.tolist() == [2, 2, 3, 4, 2, 2, 1]
assert int(segment_counts.sum()) == len(users)
assert features["primary_segment"].notna().all()
assert set(features["primary_segment"]) == set(SEGMENT_ORDER)

print(segment_counts.to_string())
~~~

Hàm luôn trả một nhãn; tuy nhiên **việc chỉ trả một nhãn không đủ chứng minh logic kinh doanh đúng**. Cần kiểm tra rule priority, sự có mặt của nhóm fallback, dữ liệu đầu vào và chính sách liên hệ.

### Ô 8 — Kiểm tra từng user và tính độc quyền

~~~python
expected_segments = {
    "u01": "RECENT_BOOKED",
    "u02": "RECENT_BOOKED",
    "u03": "CHECKOUT_FOLLOWUP",
    "u04": "CHECKOUT_FOLLOWUP",
    "u05": "CHECKOUT_FOLLOWUP",
    "u06": "COMPARING",
    "u07": "COMPARING",
    "u08": "COMPARING",
    "u09": "COMPARING",
    "u10": "WINBACK_CANDIDATE",
    "u11": "WINBACK_CANDIDATE",
    "u12": "NEW_ONBOARDING",
    "u13": "NEW_ONBOARDING",
    "u14": "LOW_SIGNAL",
    "u15": "EXCLUDED",
    "u16": "EXCLUDED",
}

observed_segments = features.set_index(
    "user_id"
)["primary_segment"].to_dict()

assert observed_segments == expected_segments
assert len(observed_segments) == 16

# Chỉ contactable users mới nằm trong các audience hành động.
assert not features.loc[
    ~features["contactable"], "primary_segment"
].ne("EXCLUDED").any()
assert features.loc[
    features["contactable"], "primary_segment"
].ne("EXCLUDED").all()

# Mỗi user đúng một primary segment (one-hot).
one_hot = pd.get_dummies(
    features["primary_segment"], dtype=int
).reindex(columns=SEGMENT_ORDER, fill_value=0)

assert one_hot.sum(axis=1).eq(1).all()
assert int(one_hot.to_numpy().sum()) == 16

print(features[[
    "user_id", "primary_segment",
    "declared_need", "contactable",
]].to_string(index=False))
~~~

Đối soát **cấp user** giúp phát hiện lỗi không thấy được từ tổng số. Hai rule sai có thể tạo đúng các con số tổng nhưng **gán nhầm người** giữa các segment, gây thông điệp không phù hợp.

### Ô 9 — Báo quy mô segment và phân biệt hai mẫu số

~~~python
segment_summary = (
    features.groupby("primary_segment")
    .agg(n_users=("user_id", "nunique"))
    .reindex(SEGMENT_ORDER, fill_value=0)
    .reset_index()
)
segment_summary["share_all_16"] = (
    segment_summary["n_users"] / len(features)
)

n_contactable = int(features["contactable"].sum())

segment_summary["share_contactable_14"] = np.where(
    segment_summary["primary_segment"].eq("EXCLUDED"),
    np.nan,
    segment_summary["n_users"] / n_contactable,
)

assert int(segment_summary["n_users"].sum()) == 16
assert np.isclose(
    segment_summary["share_all_16"].sum(), 1.0
)
assert int(
    segment_summary.loc[
        ~segment_summary["primary_segment"].eq("EXCLUDED"),
        "n_users",
    ].sum()
) == 14

print(segment_summary.round(4).to_string(index=False))
~~~

Cột **% trên 16** là phân bố toàn population; cột **% trên 14** chỉ có ý nghĩa với những người contactable. Không điền tỷ lệ `EXCLUDED` trên mẫu 14 như một nhóm có thể gửi; dùng NA và ghi giải thích.

### Ô 10 — Nhu cầu tự khai: trục độc lập và unknown

~~~python
need_order = [
    "family_stay", "short_stay",
    "work_trip", "unknown",
]

all_need_counts = (
    users["declared_need"]
    .value_counts()
    .reindex(need_order, fill_value=0)
)
contactable_need_counts = (
    features.loc[features["contactable"], "declared_need"]
    .value_counts()
    .reindex(need_order, fill_value=0)
)

assert all_need_counts.tolist() == [5, 4, 3, 4]
assert contactable_need_counts.tolist() == [4, 4, 3, 3]
assert int(all_need_counts.sum()) == 16
assert int(contactable_need_counts.sum()) == 14

matrix = pd.crosstab(
    features["primary_segment"],
    features["declared_need"],
).reindex(
    index=SEGMENT_ORDER, columns=need_order,
    fill_value=0,
)

assert matrix.shape == (7, 4)
assert int(matrix.to_numpy().sum()) == 16
assert matrix.loc["EXCLUDED"].sum() == 2

print(matrix.to_string())
~~~

Một ô `COMPARING × unknown` có thể nhận nội dung giúp so sánh tin nói chung; **không tự đoán** loại chuyến đi của khách. Những ô có n rất nhỏ không nên tạo campaign quá cụ thể, đặc biệt nếu làm tăng nguy cơ suy ra đặc điểm cá nhân.

### Ô 11 — Heatmap đếm user theo segment × nhu cầu

~~~python
import matplotlib.pyplot as plt
import seaborn as sns

sns.set_theme(style="whitegrid")
fig, ax = plt.subplots(figsize=(10, 5))

sns.heatmap(
    matrix,
    annot=True,
    fmt="d",
    cmap="Blues",
    cbar_kws={"label": "Số tài khoản (user ID)"},
    ax=ax,
)

ax.set(
    xlabel="Nhu cầu tự khai (không suy đoán)",
    ylabel="Primary segment tại as-of",
    title="Đếm user theo phân khúc chính × nhu cầu",
)

plt.tight_layout()
plt.show()
~~~

**Màu là số user**, không phải tỷ lệ booking hay giá trị khách hàng. Ô có 0 nghĩa là trong **bộ dữ liệu giả định hiện tại** không có user ở tổ hợp đó; không nói nhu cầu ấy “không tồn tại” trong population thật.

### Ô 12 — Outcome 14 ngày sau: dùng để đánh giá, không dùng phân nhóm

~~~python
future_specs = [
    ("u03", 4), ("u05", 9), ("u06", 8),
    ("u08", 3), ("u10", 13),
    ("u12", 5), ("u15", 2),
]

future_outcomes = pd.DataFrame(
    future_specs, columns=["user_id", "days_after_asof"]
)
future_outcomes["confirmed_at_utc"] = (
    AS_OF_UTC
    + pd.to_timedelta(
        future_outcomes["days_after_asof"], unit="D"
    )
)

assert len(future_outcomes) == 7
assert future_outcomes["user_id"].is_unique
assert future_outcomes["confirmed_at_utc"].ge(
    AS_OF_UTC
).all()
assert future_outcomes["confirmed_at_utc"].lt(
    FUTURE_END_UTC
).all()

future_user_ids = set(future_outcomes["user_id"])
evaluation = features[[
    "user_id", "primary_segment", "contactable",
]].copy()
evaluation["booking_next_14d"] = (
    evaluation["user_id"].isin(future_user_ids)
)

assert int(evaluation["booking_next_14d"].sum()) == 7
assert int(
    evaluation.loc[
        evaluation["contactable"], "booking_next_14d"
    ].sum()
) == 6

print("Future bookers:", sorted(future_user_ids))
~~~

**Đây là outcome tương lai hoàn toàn tách khỏi bảng feature trước t₀.** Nếu có nhiều booking trong 14 ngày, user-level future conversion vẫn là **cờ 0/1** theo user; nếu muốn booking count/GMV là một estimand khác.

### Ô 13 — Bảng kết quả mô tả theo segment

~~~python
future_summary = (
    evaluation.groupby("primary_segment")
    .agg(
        n_users=("user_id", "nunique"),
        n_booked_next14d=("booking_next_14d", "sum"),
    )
    .reindex(SEGMENT_ORDER, fill_value=0)
)
future_summary["booking_rate_next14d"] = (
    future_summary["n_booked_next14d"]
    / future_summary["n_users"]
)

assert future_summary["n_users"].tolist() == [
    2, 2, 3, 4, 2, 2, 1
]
assert future_summary["n_booked_next14d"].tolist() == [
    1, 0, 2, 2, 1, 1, 0
]
assert int(future_summary["n_booked_next14d"].sum()) == 7
assert np.isclose(
    evaluation.loc[
        evaluation["contactable"], "booking_next_14d"
    ].mean(), 6 / 14,
)

print(future_summary.round(4).to_string())
~~~

**Không so 66,67% của `CHECKOUT_FOLLOWUP` với 0% của `RECENT_BOOKED` rồi suy một campaign sẽ làm conversion cao hơn.** Những nhóm này được định nghĩa chính bằng hành vi trước snapshot nên ý định và baseline khác nhau; n chỉ 2–4 mỗi nhóm.

### Ô 14 — Sensitivity: thay ngưỡng ≥3 thành ≥4 listing views

~~~python
strict_browse = features.apply(
    lambda row: assign_primary_segment(
        row, browse_threshold=4
    ),
    axis=1,
)

compare_thresholds = pd.DataFrame({
    "user_id": features["user_id"],
    "segment_views_ge_3": features["primary_segment"],
    "segment_views_ge_4": strict_browse,
})

counts_ge_4 = (
    strict_browse.value_counts()
    .reindex(SEGMENT_ORDER, fill_value=0)
)

assert counts_ge_4.tolist() == [
    2, 2, 3, 1, 2, 3, 3
]
assert int(strict_browse.ne(
    features["primary_segment"]
).sum()) == 3

changed = compare_thresholds.loc[
    compare_thresholds["segment_views_ge_3"].ne(
        compare_thresholds["segment_views_ge_4"]
    )
]
assert sorted(changed["user_id"].tolist()) == [
    "u06", "u08", "u09"
]

print("Segment counts if threshold is 4:")
print(counts_ge_4.to_string())
print(changed.to_string(index=False))
~~~

Khi đổi ngưỡng, các khách u06/u09 không còn đạt `COMPARING` và về `LOW_SIGNAL`; u08 thuộc account mới nên chuyển từ `COMPARING` sang `NEW_ONBOARDING`. **Hành vi không đổi. Chỉ rule đổi.** Cần đánh giá độ ổn định và version trước khi so audience qua hai ngày.

### Ô 15 — Sensitivity: checkout lookback từ 7 sang 14 ngày

~~~python
checkout_14_segments = features.apply(
    lambda row: assign_primary_segment(
        row, checkout_window_days=14
    ),
    axis=1,
)

counts_checkout14 = (
    checkout_14_segments.value_counts()
    .reindex(SEGMENT_ORDER, fill_value=0)
)

assert counts_checkout14.tolist() == [
    2, 2, 4, 3, 2, 2, 1
]

checkout_changed = features.loc[
    checkout_14_segments.ne(
        features["primary_segment"]
    ), "user_id"
]

assert checkout_changed.tolist() == ["u09"]
assert int(
    features.loc[
        features["user_id"].eq("u09"),
        "checkout_14d",
    ].iloc[0]
) == 1
assert int(
    features.loc[
        features["user_id"].eq("u09"),
        "checkout_7d",
    ].iloc[0]
) == 0

print("7-day checkout:", segment_counts.to_dict())
print("14-day checkout:", counts_checkout14.to_dict())
print("Changed users:", checkout_changed.tolist())
~~~

Ở u09, checkout gần nhất **10 ngày trước**: nhìn 7 ngày sẽ không thấy, nhìn 14 ngày sẽ thấy. Đây là một **thay đổi định nghĩa hành vi**, không phải chứng cứ u09 “đột nhiên tăng ý định” vào ngày báo cáo.

### Ô 16 — Mất một checkout event làm phân khúc đổi sai

~~~python
# Mô phỏng sự kiện checkout u03 xảy ra trước AS_OF nhưng
# đến pipeline SAU AS_OF (ví dụ lỗi kết nối).
delayed = canonical.copy()

mask_u03_checkout = (
    delayed["user_id"].eq("u03")
    & delayed["event_name"].eq("checkout_started")
)
assert int(mask_u03_checkout.sum()) == 1

delayed.loc[
    mask_u03_checkout, "received_at_utc"
] = AS_OF_UTC + pd.Timedelta(days=1)

# Snapshot ingestion chưa nhận được event này:
partial_ingested = delayed.loc[
    delayed["received_at_utc"].lt(AS_OF_UTC)
].copy()

partial_features = make_features(
    users, partial_ingested, AS_OF_UTC
)
partial_features["primary_segment"] = (
    partial_features.apply(
        assign_primary_segment, axis=1
    )
)

complete_u03 = features.set_index(
    "user_id"
).loc["u03", "primary_segment"]
partial_u03 = partial_features.set_index(
    "user_id"
).loc["u03", "primary_segment"]

assert complete_u03 == "CHECKOUT_FOLLOWUP"
assert partial_u03 == "COMPARING"
assert len(partial_ingested) == len(canonical) - 1

print("Complete u03:", complete_u03)
print("Snapshot missing checkout u03:", partial_u03)
~~~

Bảng partial đã làm u03 chuyển sang nhóm **đang so sánh** dù checkout thực sự xảy ra. Nếu phát hiện lỗi, cần **watermark, reprocess và snapshot version**, không diễn giải chuyển nhóm này thành đổi nhu cầu của khách.

### Ô 17 — Kiểm thử biên 7/30 ngày và không dùng event tương lai

~~~python
boundary_events = pd.DataFrame([
    {
        "event_id": "boundary-checkout-left",
        "user_id": "u14",
        "event_name": "checkout_started",
        "event_at_utc": (
            AS_OF_UTC - pd.Timedelta(days=7)
        ),
    },
    {
        "event_id": "boundary-checkout-right",
        "user_id": "u14",
        "event_name": "checkout_started",
        "event_at_utc": AS_OF_UTC,
    },
    {
        "event_id": "boundary-listing-left",
        "user_id": "u14",
        "event_name": "listing_viewed",
        "event_at_utc": (
            AS_OF_UTC - pd.Timedelta(days=30)
        ),
    },
    {
        "event_id": "boundary-listing-before-left",
        "user_id": "u14",
        "event_name": "listing_viewed",
        "event_at_utc": (
            AS_OF_UTC - pd.Timedelta(days=30, seconds=1)
        ),
    },
])

n_checkout_7 = event_count_by_user(
    boundary_events, {"checkout_started"},
    start=AS_OF_UTC - pd.Timedelta(days=7),
    end=AS_OF_UTC,
)
n_listing_30 = event_count_by_user(
    boundary_events, {"listing_viewed"},
    start=AS_OF_UTC - pd.Timedelta(days=30),
    end=AS_OF_UTC,
)

assert int(n_checkout_7.loc["u14"]) == 1
assert int(n_listing_30.loc["u14"]) == 1

# Event đúng AS_OF thuộc kỳ SAU, không vào feature trước AS_OF.
assert not boundary_events.loc[
    boundary_events["event_id"].eq(
        "boundary-checkout-right"
    ), "event_at_utc",
].lt(AS_OF_UTC).any()

print("7d/30d half-open boundary checks: PASS")
~~~

Nếu logic dùng `<=AS_OF` thay vì `<AS_OF`, event đúng thời điểm snapshot bị tính cả vào **kỳ trước và kỳ sau**. Khi so segment qua ngày, lỗi biên có thể khiến account nhảy nhóm bất thường.

### Ô 18 — Bảng bàn giao có version, audit và kiểm tra cuối

~~~python
handoff = pd.DataFrame([{
    "segment_version": SEGMENT_VERSION,
    "snapshot_as_of_utc": str(AS_OF_UTC),
    "unit": "verified_account",
    "primary_rule": "first matching rule wins",
    "lookback_listing_days": 30,
    "lookback_checkout_days": 7,
    "recent_booking_days": 7,
    "high_browse_threshold": 3,
    "need_source": "user-declared, unknown kept",
    "outreach_gate": "eligible_program AND crm_optin",
    "n_users": int(len(features)),
    "n_contactable": int(features["contactable"].sum()),
    "n_excluded": int(segment_counts.loc["EXCLUDED"]),
    "n_checkout_followup": int(
        segment_counts.loc["CHECKOUT_FOLLOWUP"]
    ),
    "n_comparing": int(segment_counts.loc["COMPARING"]),
    "n_low_signal": int(segment_counts.loc["LOW_SIGNAL"]),
    "raw_event_rows": len(raw),
    "canonical_events": len(canonical),
    "future_window_days": 14,
    "future_booked_users": int(
        evaluation["booking_next_14d"].sum()
    ),
}])

assert handoff.shape == (1, 20)
assert handoff.loc[0, "n_users"] == 16
assert handoff.loc[0, "n_contactable"] == 14
assert handoff.loc[0, "n_excluded"] == 2
assert handoff.loc[0, "n_checkout_followup"] == 3
assert handoff.loc[0, "n_comparing"] == 4
assert handoff.loc[0, "raw_event_rows"] == 67
assert handoff.loc[0, "canonical_events"] == 66
assert handoff.loc[0, "future_booked_users"] == 7

print(handoff.to_string(index=False))
~~~

Đây mới là **bảng bàn giao tối thiểu cho demo**. Production nên bổ sung owner, đối tượng có quyền xem trường, chính sách retention dữ liệu, definition/source của booking status, schema version, allowed lateness, event watermark, tiêu chí loại, monitoring segment migration và **điều kiện xóa/rút quyền liên hệ**.

## 12. Kiểm soát chất lượng dữ liệu trước khi tin vào phân khúc

| Kiểm tra | Điều cần xác nhận | Nếu không đạt |
| --- | --- | --- |
| **Grain** | Một hàng/user tại một t₀/version | Duplicate account làm tăng segment size |
| **Identity** | Verified ID nối được Web–App | Một người bị chia thành nhiều account logic |
| **Event idempotency** | Event ID duy nhất sau dedupe | Listing view count tăng giả |
| **Booking business key** | Booking ID/status không bị đếm hai lần | Recent-booked flag sai |
| **Event time** | Timestamp UTC nguồn đáng tin | Sai cửa sổ 7/30d và thứ tự |
| **Ingestion** | Lateness nằm trong watermark cho phép | Event đến muộn làm segment đổi sau snapshot |
| **Activity whitelist** | Push/heartbeat không bị coi là user active | Inactivity và high-intent sai |
| **Signup age** | Sign-up trước t₀, không âm | Nhầm tài khoản mới/cũ |
| **Consent** | Quyền CRM cập nhật mới nhất trước lúc gửi | Liên hệ không được phép |
| **Eligibility** | Quy tắc sản phẩm và phiên bản rõ ràng | Gửi tới người ngoài phạm vi |
| **Declared need** | Người dùng tự chọn, nguồn/hiệu lực rõ | Gán nhu cầu suy đoán sai |
| **Rule priority** | Recent booked đứng trước checkout | Nhắc đặt cho người đã confirmed |
| **Fallback** | Mọi account có một nhãn | Bỏ rơi user không đủ tín hiệu |
| **Overlaps** | Candidate flags giữ để audit | Không thấy va chạm chính sách |
| **Future leakage** | Không có event >=t₀ trong feature | Đánh giá sai sức phân biệt segment |
| **Downstream join** | Gửi dựa trên snapshot/version đã duyệt | Audience thay giữa bước xét và gửi |
| **Holdout** | Phân nhóm thí nghiệm trước treatment | Đánh giá hiệu quả bị selection bias |

### 12.1. Không chỉ kiểm tra tổng 16 user

Hai rule sets có thể cùng cho tổng phân bố **2–2–3–4–2–2–1** nhưng gán nhầm u03 vào `COMPARING` và u06 vào `CHECKOUT_FOLLOWUP`. Vì vậy phải có test **user-level expected labels**, đặc biệt ở các case biên, không chỉ assert tổng.

### 12.2. Log phản hồi khi rule thay đổi

Mỗi lần đổi threshold, cửa sổ hoặc thứ tự ưu tiên cần:

- tăng `segment_version`;
- lưu phiên bản features, code và t₀;
- so matrix **segment_old × segment_new**;
- đo % account chuyển nhóm chỉ vì rule mới;
- thử tính toàn bộ snapshot lịch sử theo cùng rule để phân biệt **migration do rule** và **migration do hành vi**.

Không so tỷ lệ `COMPARING` tuần trước với tuần này nếu một tuần dùng ngưỡng 3 views còn tuần kia dùng 4 views mà không ghi chú.

## 13. Cách hành động theo segment và giữ quyền kiểm soát

| Primary segment | Ví dụ hành động có thể kiểm thử | Guardrail hoặc cấm suy luận |
| --- | --- | --- |
| **EXCLUDED** | Không đưa vào CRM audience; giữ audit theo quyền | Không gửi vì “có ý định cao”; không dùng lý do loại trừ để phân biệt đối xử |
| **RECENT_BOOKED** | Trợ giúp thông tin booking, trải nghiệm sau đặt | Tránh spam nhắc checkout; xem hủy/complaint |
| **CHECKOUT_FOLLOWUP** | Nếu được phép, hỗ trợ hoàn tất checkout, hỏi nguyên nhân bỏ dở | Booking có thể được confirmed bất đồng bộ; không mặc định là lỗi khách |
| **COMPARING** | Cung cấp bảng so sánh giá/tiện ích và filter phù hợp | Nhiều views ≠ chắc chắn muốn mua |
| **WINBACK_CANDIDATE** | Khảo sát nhu cầu hiện tại, chương trình quay lại có holdout | Không gọi “churn vĩnh viễn”; không spam người vắng |
| **NEW_ONBOARDING** | Hướng dẫn tìm tin, lưu tin, checkout rõ ràng | Tránh chỉ tối ưu click mà không tăng giá trị thực |
| **LOW_SIGNAL** | Trải nghiệm chung, tìm hiểu thêm nhu cầu khi người dùng tự nguyện | Unknown ≠ khách không có nhu cầu |

Hành động nên có **frequency cap, consent, opt-out, guardrails và bằng chứng thử nghiệm**. Một segment **có thể hành động** nhưng không nhất thiết **nên hành động ngay** nếu kỳ vọng lợi ích thấp hoặc rủi ro làm phiền cao.

### 13.1. Chấm điểm propensity không phải bước tiếp theo bắt buộc

Nếu phân khúc rule-based đủ dùng để điều phối và giải thích, không cần xây mô hình machine learning chỉ để tăng độ phức tạp. Khi muốn dự báo khả năng booking:

1. Chốt prediction time, outcome horizon và costs.
2. Giữ feature **được biết trước prediction time**.
3. Temporal train/validation/test split.
4. Kiểm tra calibration, ranking lift, drift, fairness và dữ liệu missing.
5. Dùng score để **hỗ trợ** quyết định nhưng vẫn giữ các hard guardrails như consent.
6. Đánh giá uplift/causal effects riêng nếu mục tiêu là biết **ai được lợi nhờ thông điệp**.

Một khách có xác suất booking tự nhiên cao có thể không cần ưu đãi; **propensity cao khác incremental uplift cao**.

## 14. Đánh giá phân khúc qua nhiều snapshot

### 14.1. Định nghĩa migration

Gọi \(G_t(u)\) là segment của user \(u\) ở snapshot \(t\). Migration rate giữa hai snapshot với **cùng rule version**:

\[
M_{t\to t+1}
=
\frac{
\#\{u\text{ có mặt cả hai snapshot}:G_t(u)\neq G_{t+1}(u)\}
}{
\#\{u\text{ có mặt cả hai snapshot}\}
}.
\]

Nếu signup/account eligibility khác nhau qua kỳ, cần quyết định **population chung** và cách xử lý người mới/người bị loại. Không tự tính migration trên hai tập user khác nhau rồi gán mọi thay đổi là do hành vi.

### 14.2. Di chuyển “tốt” hay “xấu”?

Không có một trật tự tốt–xấu tuyệt đối:

- `CHECKOUT_FOLLOWUP → RECENT_BOOKED` có thể là dấu hiệu hoàn tất booking;
- `COMPARING → LOW_SIGNAL` có thể do ngừng xem tin, nhưng cũng có thể khách đã giải quyết nhu cầu ở nơi khác;
- `NEW_ONBOARDING → COMPARING` có thể là hoạt động khám phá tự nhiên;
- `COMPARING → EXCLUDED` có thể do user rút quyền CRM — **phải tôn trọng**, không coi là vấn đề cần “tối ưu quay lại”.

Không dùng migration rate đơn độc làm KPI thành công; kết hợp user value, user experience, guardrails và đánh giá can thiệp.

### 14.3. Phân tích độ nhạy

Trong notebook:

- Đổi ngưỡng **3 → 4 views** làm **3 user chuyển nhóm**, nhưng event không đổi.
- Đổi checkout window **7 → 14 ngày** làm **u09** chuyển từ `COMPARING` sang `CHECKOUT_FOLLOWUP`.
- Mất log checkout của u03 do ingestion trễ làm u03 **bị phân loại sai** thành `COMPARING`.

Cả ba hiện tượng có nguồn gốc khác nhau: **rule change**, **window change**, **data quality**. Báo cáo cần tách chúng khỏi **behavior change thực**.

## 15. Lỗi diễn giải phổ biến

| Phát biểu/cách làm sai | Vấn đề | Cách làm phù hợp |
| --- | --- | --- |
| “Nhóm high intent là người muốn mua chắc chắn” | Hành vi là tín hiệu, không đo trực tiếp ý định | Gọi operational heuristic, kiểm chứng outcome |
| “Có 3 views nên chắc chắn có nhu cầu gia đình” | Suy đoán nhu cầu không có chứng cứ | Dùng nhu cầu tự khai, unknown là unknown |
| “Không chọn sở thích nghĩa là không có nhu cầu” | Missing ≠ negative | Giữ unknown và trải nghiệm trung tính |
| “Một user đủ ba rule nên gửi ba chiến dịch” | Nhiễu trải nghiệm, xung đột thông điệp | Priority + frequency cap |
| “Người đã booked nhưng checkout nữa là abandoned” | Rule sai ưu tiên/attempt matching | Recent booked trước; nối checkout ID |
| “Không đồng ý marketing nhưng mô hình dự đoán mua cao nên cứ gửi” | Vi phạm cổng quyền liên hệ | Hard gate trước rule hành vi |
| “Không gửi CRM nghĩa là không được thống kê dưới mọi hình thức” | Nhầm các phạm vi xử lý dữ liệu | Kiểm tra cơ sở/quyền phân tích riêng |
| “Booking tới ngày 20/11 giúp phân loại ngày 16/11” | Temporal leakage | Chỉ dùng booking trước t₀; future là outcome |
| “Tỷ lệ future booking cao chứng minh chiến dịch có tác dụng” | Không có đối chứng, selection | Randomized holdout/ITT |
| “Tất cả người vắng 30 ngày đã churn vĩnh viễn” | Vắng hoạt động chỉ theo một cửa sổ | Gọi winback candidate, định nghĩa churn riêng |
| “Chỉ cần COUNT(*) số listing views” | Retry và multiple events làm sai unit | Canonical event ID, distinct as designed |
| “Có recent booking event nên chắc confirmed” | Status có thể bị rollback/hủy | Authoritative booking status + policy |
| “Gộp Web/App bằng IP là ổn” | Sai identity, quyền riêng tư | Verified ID/mapping được phép |
| “Đổi ngưỡng làm segment tăng là growth” | Rule change tạo migration giả | Version, so cùng rule trước/sau |
| “Fallback nhỏ nghĩa phân khúc tốt” | Có thể overfit rules vào tập nhỏ | Kiểm tra stability, business utility |
| “Mọi segment phải có n bằng nhau” | Business needs không phân phối đều | Ưu tiên actionability/quality, không làm đẹp n |
| “Một segment có 1/2 future booking nên rate 50% đáng tin” | Bất định cực lớn | Báo n và khoảng bất định; dữ liệu thật đủ mẫu |
| “Đã đo 14 ngày future nên chiến dịch đã được kiểm định” | Temporal validation ≠ causal experiment | Thiết kế A/B holdout |
| “Nhu cầu không đổi mãi” | Sở thích cập nhật và có quyền rút | As-of state/TTL, update/delete policy |
| “Segment tốt thì không cần giám sát tracking” | Lỗi SDK/ingestion có thể biến đổi feature | Monitoring data quality và drift |

## 16. Bài tập tự thực hành

**Bài 1 — Phân biệt ba trục.** Nêu một ví dụ mỗi loại: business rule, nhu cầu tự khai, hành vi 30 ngày. Có nên dùng một trục để thay hoàn toàn hai trục kia không?

**Bài 2 — Grain.** Một account xem 5 listing ở Web, 3 listing ở App cùng verified ID. Nếu segment theo user và mọi view đều hợp lệ, có bao nhiêu user và bao nhiêu views? Nếu không nối được ID đa thiết bị thì rủi ro gì?

**Bài 3 — As-of.** Với t₀=16/11/2026 00:00 UTC, cho biết checkout xảy ra đúng 09/11 00:00, đúng 16/11 00:00 và 08/11 23:59 có thuộc cửa sổ checkout 7 ngày không.

**Bài 4 — Thứ tự ưu tiên.** u02 có 3 listing views, checkout gần đây và booking confirmed gần đây. Rule nào phải được kiểm tra trước để tránh nhắc checkout sai?

**Bài 5 — Quy tắc chồng lặp.** u03 mới 5 ngày, có 4 listing views và checkout chưa confirmed. Hãy liệt kê candidate flags đúng và primary segment cuối cùng.

**Bài 6 — Gating.** u15 có booking gần đây nhưng không đồng ý CRM; u16 nhiều views/checkout nhưng không đủ điều kiện chương trình. Tại sao cả hai thuộc `EXCLUDED` thay vì segment hành vi?

**Bài 7 — Tính phân bố.** Dùng bảng 16 user, tính số người và tỷ lệ trong bảy segment. Tổng tỷ lệ có bằng 100% không?

**Bài 8 — Nhu cầu tự khai.** Có bao nhiêu account `family_stay` và `unknown` trong toàn bộ 16 user? Có bao nhiêu ở phần 14 contactable? Có nên thay `unknown` bằng một nhãn đoán từ behavior không?

**Bài 9 — Window sensitivity.** u09 có 3 views/30d và checkout cách ngày chốt 10 ngày. Với checkout window 7 ngày, u09 ở nhóm nào? Nếu đổi 14 ngày, u09 chuyển nhóm nào?

**Bài 10 — Ngưỡng high browse.** Nếu tăng ngưỡng từ ≥3 lên ≥4 listing views, những ai chuyển nhóm? Tính lại số lượng bảy segment.

**Bài 11 — Data quality.** Có 67 raw event rows, 1 retry và 1 passive push. Tính canonical event count, qualified activity count, confirmed booking events và giải thích vì sao push không làm account active.

**Bài 12 — Late event.** Checkout u03 xảy ra trước t₀ nhưng đến pipeline sau t₀. Trong snapshot thiếu checkout, u03 chuyển từ segment nào sang segment nào? Đây là thay đổi hành vi hay thay đổi completeness?

**Bài 13 — Future leakage.** u03 booking vào ngày thứ tư sau snapshot. Có thể dùng booking này để tạo feature `confirmed_7d` tại t₀ không? Booking đó dùng được trong loại đánh giá nào?

**Bài 14 — Future outcome.** Từ tập future booking u03,u05,u06,u08,u10,u12,u15, tính tỷ lệ booked 14 ngày sau trên 16 account và trên 14 contactable. Nêu hai giới hạn khi diễn giải các tỷ lệ này.

**Bài 15 — Experiment.** Nhóm `CHECKOUT_FOLLOWUP` có 2/3 booking sau 14 ngày. Thiết kế một kiểm định để biết nhắc checkout có **làm tăng** booking hay không, gồm unit, randomization, primary outcome, guardrail và ITT.

**Bài 16 — Bàn giao nghiệp vụ.** Viết đoạn 5–7 câu giải thích quy tắc primary segment, tỷ trọng excluded, checkout, comparing, phân trục nhu cầu, ngưỡng 7/30d, rủi ro late event và hạn chế suy nhân quả.

### Đáp án tự đối chiếu

1. **Bài 1:** Business rule: `crm_optin=True` và đủ eligibility mới được gửi; nhu cầu: `family_stay` do user tự chọn; hành vi: `listing_views_30d>=3`. Ba trục trả lời câu hỏi khác nhau, có thể giữ đồng thời và chỉ chọn primary segment khi cần điều phối.
2. **Bài 2:** **1 user**, **8 views** nếu cả tám event hợp lệ, không trùng retry và scope identity đúng. Nếu Web/App tách ID, count theo account có thể bị chia nhỏ hoặc cùng người được gửi nhiều lần.
3. **Bài 3:** Cửa sổ **[09/11 00:00, 16/11 00:00)**: đúng 09/11 **có**, đúng 16/11 **không**, 08/11 23:59 **không**.
4. **Bài 4:** `RECENT_BOOKED` ưu tiên trước checkout; booking confirmed hợp lệ gần đây cho thấy không nên mặc định account đang bỏ dở.
5. **Bài 5:** u03 có `flag_new_account=True`, `flag_high_browse=True`, `flag_checkout_unbooked=True`; primary segment **CHECKOUT_FOLLOWUP**.
6. **Bài 6:** Gating đứng trước ưu tiên hành vi; u15 không đồng ý nhận CRM, u16 không đủ điều kiện chương trình, nên **EXCLUDED** và không gửi audience của chương trình. Vấn đề analytics permission cần kiểm tra riêng.
7. **Bài 7:** Theo thứ tự: **2 EXCLUDED; 2 RECENT_BOOKED; 3 CHECKOUT_FOLLOWUP; 4 COMPARING; 2 WINBACK_CANDIDATE; 2 NEW_ONBOARDING; 1 LOW_SIGNAL**. Tổng **16=100%**.
8. **Bài 8:** Toàn bộ: `family_stay` **5**, `unknown` **4**. Trong 14 contactable: family **4**, unknown **3**. Unknown là thiếu thông tin tự khai, không nên tự suy nhu cầu cá nhân.
9. **Bài 9:** Checkout 10 ngày trước không thuộc 7 ngày nhưng thuộc 14 ngày. u09 chuyển **COMPARING → CHECKOUT_FOLLOWUP** nếu đổi lookback.
10. **Bài 10:** u06,u08,u09 chuyển nhóm. Với ≥4 views: **[2,2,3,1,2,3,3]** theo thứ tự phân khúc của bài. u07 vẫn COMPARING; u08 về NEW_ONBOARDING; u06/u09 về LOW_SIGNAL.
11. **Bài 11:** **67 raw** gồm 1 retry; **66 canonical**. Trong đó **59 qualified activity events**, **6 booking confirmed**, **1 push thụ động**. Push delivered không có nghĩa user chủ động tương tác.
12. **Bài 12:** u03 bị chuyển **CHECKOUT_FOLLOWUP → COMPARING**. Đây là lỗi event completeness/ingestion, không phải thay đổi hành vi thật.
13. **Bài 13:** **Không**; event ngày +4 không thể dùng làm feature tại t₀. Có thể dùng làm **future outcome** để đánh giá descriptive conversion/temporal validation, không tự là causal effect.
14. **Bài 14:** **7/16=43,75%** trên toàn bộ; **6/14≈42,86%** trong contactable. Dữ liệu dựng rất nhỏ, nhóm có baseline khác nhau và chưa có can thiệp/đối chứng nên không suy tác động.
15. **Bài 15:** Randomize **verified user đủ điều kiện** thuộc CHECKOUT_FOLLOWUP tại t₀ thành nhắc/hide (holdout); outcome booking confirmed hợp lệ trong 14 ngày, đo ITT; guardrail cancellation, complaint và message fatigue; không chỉ xét người đã click thông điệp.
16. **Bài 16:** Ví dụ: “Ở snapshot 16/11/2026 UTC, hệ thống xây một nhãn primary cho mỗi account từ các quy tắc theo thứ tự: eligibility/quyền CRM, booking 7 ngày, checkout 7 ngày, ≥3 views/30 ngày, từng booking nhưng vắng hoạt động 30 ngày, account mới và fallback. Hai account không đủ điều kiện liên hệ bị EXCLUDED, ba account vào CHECKOUT_FOLLOWUP và bốn account vào COMPARING. Nhu cầu family/short/work/unknown được giữ làm chiều phân tích tự khai độc lập, không suy đoán từ hành vi. Những event trùng, thiếu, trễ hoặc đến sai cửa sổ có thể làm segment chuyển dù khách không đổi hành vi, nên cần QA và version. Outcome 14 ngày sau chỉ dùng đánh giá phân khúc và không quay lại làm feature. Các tỷ lệ này mô tả nhóm giả định rất nhỏ, không chứng minh việc gửi chiến dịch làm booking tăng.”

## 17. Checklist triển khai phân khúc thực tế

### Chốt mục tiêu và population

- [ ] Câu hỏi kinh doanh, hành động dự kiến và **đơn vị user/account** được ghi rõ.
- [ ] Eligibility được chốt trước, phân biệt đủ điều kiện sản phẩm, đồng ý marketing và quyền xử lý analytics.
- [ ] Không chọn features từ kết quả tương lai hoặc thông tin hậu can thiệp.
- [ ] Cửa sổ 7/14/30 ngày, biên mở/đóng và timezone được thống nhất.
- [ ] Account ID/identity mapping hợp lệ, có chính sách anonymous và cross-device.
- [ ] Nhu cầu tự khai có nguồn, thời gian hiệu lực, unknown và quyền cập nhật/xóa.

### Chuẩn hóa dữ liệu

- [ ] Event taxonomy xác định rõ qualified activity, outcome và passive events.
- [ ] Event ID được dedupe, payload xung đột được quarantine.
- [ ] Booking ID/status xác minh, không đếm hai lần retry/status updates.
- [ ] Event time/received time khác nhau được lưu, kiểm tra clock skew và lateness.
- [ ] Tránh gửi CRM từ snapshot chưa đủ watermark hoặc consent stale.
- [ ] Có QA số raw/canonical/qualified/booked, missing identity và tỷ lệ unknown.
- [ ] Có một hàng user tại mỗi as-of/segment_version, feature nằm trước as-of.

### Gán phân khúc và kiểm tra

- [ ] Hard gates được thực thi **trước** hành vi, không có audience gửi nằm ngoài eligibility.
- [ ] Candidate flags được giữ lại để thấy overlap.
- [ ] Primary segment dùng priority minh bạch và có fallback.
- [ ] Mỗi user đúng một primary label, đối soát cả tổng và user-level expected labels.
- [ ] Có bảng segment count, tỷ trọng trên **mẫu số đúng** và ma trận theo nhu cầu.
- [ ] Độ nhạy theo threshold/cửa sổ được báo trước khi xem migration.
- [ ] Rule/version change được tách khỏi behavior change và data correction.
- [ ] Segment nhỏ có đủ người để hành động và đủ tin cậy để đo kết quả.

### Đánh giá và vận hành

- [ ] Future outcome được đo trong cửa sổ riêng, không có target leakage.
- [ ] Biết descriptive conversion khác incremental effect.
- [ ] Nếu đo can thiệp, dùng randomized holdout/ITT theo unit phù hợp.
- [ ] Có primary metric, guardrails, lịch theo dõi và phương pháp uncertainty/multiplicity khi cần.
- [ ] Campaign frequency cap, opt-out và data-access control được thực thi.
- [ ] Có snapshot retention policy, owner, SLA, audit logs và cơ chế xóa khi rút quyền.
- [ ] Theo dõi drift theo market/channel/cohort, schema changes và late-data correction.
- [ ] Có quyết định cụ thể gắn với segment và cách ngừng dùng rule nếu gây tác động xấu.

## Ghi nhớ

- **Phân khúc theo quy tắc nghiệp vụ, nhu cầu hoặc hành vi là ba lớp khác nhau**. Nhu cầu tự khai không được thay bằng suy đoán nhạy cảm từ hành vi.
- **As-of và cửa sổ feature quyết định segment.** Trong bài: t₀ 16/11/2026 UTC, listing 30 ngày, checkout/booking 7 ngày, mọi feature trước t₀.
- **Một account có thể có nhiều candidate flags**, nhưng audience CRM minh họa cần **một primary segment**, theo priority và hard gate.
- **Đặt gần đây đứng trước checkout chưa confirmed**, tránh nhắc đặt cho người đã booking; thiếu mapping checkout/booking vẫn cần điều tra.
- **16 user → 2 EXCLUDED, 2 RECENT_BOOKED, 3 CHECKOUT_FOLLOWUP, 4 COMPARING, 2 WINBACK_CANDIDATE, 2 NEW_ONBOARDING, 1 LOW_SIGNAL.**
- **65 event logic lịch sử + 1 push + 1 retry → 67 raw, 66 canonical, 59 qualified activities, 6 booking outcomes, 1 passive.**
- **Thay ngưỡng hoặc lookback có thể làm user chuyển nhóm mà hành vi không đổi**; late event có thể tạo chuyển nhóm sai.
- **Future booking trong 14 ngày là outcome để đánh giá**, không phải feature tại t₀; 7/16 toàn bộ và 6/14 contactable đều chỉ là kết quả mô tả ở dữ liệu dựng.
- **Tỷ lệ booking cao ở một segment không chứng minh hành động dành cho segment đó hiệu quả**. Cần randomized holdout, ITT và guardrails nếu mục tiêu là causal impact.
- **Có đầy đủ dữ liệu, consent, identity, QA, version, fallback và cơ chế theo dõi drift** trước khi dùng phân khúc làm quyết định vận hành.

Tư duy **“chốt mục tiêu và grain → tách quyền/nhu cầu/hành vi → dựng feature đúng as-of → giữ cờ overlap nhưng gán primary theo priority → đối soát đủ/không chồng lặp → thử độ nhạy và dữ liệu đến muộn → đo outcome tương lai mà không leakage → kiểm nghiệm hiệu quả can thiệp bằng đối chứng”** giúp người làm DATA_ANALYTICS xây phân khúc vừa có ích cho kinh doanh, vừa minh bạch, có thể kiểm chứng và tôn trọng người dùng.
