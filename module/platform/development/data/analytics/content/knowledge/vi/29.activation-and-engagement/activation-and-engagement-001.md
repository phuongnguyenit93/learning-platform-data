# Chọn hành vi đầu tiên thể hiện người dùng nhận được giá trị từ sản phẩm

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Diễn đạt **giá trị cốt lõi mà người dùng mong nhận** bằng một nhu cầu cụ thể thay vì liệt kê các nút bấm hoặc lượt truy cập.
2. Phân biệt **đăng ký, hoàn thành onboarding, kích hoạt (activation), tương tác (engagement), giữ chân (retention)** và **kết quả kinh doanh**.
3. Đề xuất, so sánh và lựa chọn **first meaningful action / first value event** dựa trên mức độ gần giá trị, khả năng quan sát, thời điểm, độ phủ và nguy cơ bị tối ưu sai.
4. Viết **hợp đồng sự kiện (event contract)** và **metric contract** có đủ actor, điều kiện hợp lệ, cửa sổ thời gian, đơn vị phân tích, mẫu số, deduplication và dữ liệu thiếu.
5. Tính **activation rate, time to first value (TTV), funnel chuyển đổi, cohort** và mối liên hệ với retention bằng Python hoặc R.
6. Tránh suy luận nhân quả từ tương quan giữa activation và retention, đặc biệt khi có **selection, confounding, immortal-time bias, right censoring, survivorship bias và tracking bias**.
7. Kiểm chứng sự kiện được chọn bằng **nghiên cứu người dùng, đối chiếu hành vi, phân tích phân khúc và thử nghiệm có ngẫu nhiên hóa**, không chỉ bằng một hệ số tương quan cao.
8. Đề xuất kế hoạch vận hành có **primary metric, leading indicators, guardrails và tiêu chí đánh giá chất lượng tín hiệu**.

Trong chương **Kích hoạt và tương tác** của module **DATA_ANALYTICS**, người phân tích cần chuyển câu hỏi kinh doanh thành một kế hoạch đo lường, khám phá dữ liệu và kiểm định giả thuyết bằng **Python hoặc R**; từ đó đưa ra khuyến nghị có căn cứ. Trọng tâm bài này là câu hỏi:

> **Người dùng làm hành động nào đầu tiên cho thấy họ đã đi từ “thử sản phẩm” sang “có cơ hội nhận được đúng giá trị sản phẩm hứa hẹn”?**

**Nguyên tắc:** Không nên chọn hành vi kích hoạt chỉ vì nó xuất hiện nhiều, dễ ghi log hoặc tương quan mạnh với retention. Hành vi được chọn phải **có nghĩa từ góc nhìn người dùng**, xảy ra đủ sớm để can thiệp, được đo nhất quán và có khả năng kiểm chứng bằng bằng chứng độc lập.

## 1. Activation không đồng nghĩa đăng ký hay dùng nhiều

### 1.1. Các giai đoạn cần phân biệt

| Giai đoạn | Câu hỏi | Ví dụ trên sản phẩm tìm chỗ thuê giả định | Điều dễ nhầm |
| --- | --- | --- | --- |
| **Acquisition** | Người dùng từ đâu đến? | Mở ứng dụng từ tìm kiếm hoặc quảng cáo | Lượt truy cập chưa phải giá trị |
| **Signup** | Ai tạo tài khoản? | Hoàn tất đăng ký | Signup chưa chứng minh đã giải quyết nhu cầu |
| **Onboarding** | Ai được hướng dẫn thao tác? | Chọn khu vực và ngân sách | Hoàn thành form là quá trình, không nhất thiết là giá trị |
| **Activation** | Ai đã trải nghiệm dấu hiệu giá trị ban đầu? | Chủ động mở một tin phù hợp tiêu chí tìm thuê | Cần định nghĩa “phù hợp” có thể kiểm tra |
| **Engagement** | Ai tiếp tục tương tác có mục đích? | Quay lại xem, so sánh hoặc lưu thêm tin | Tương tác nhiều không luôn đồng nghĩa hài lòng |
| **Retention** | Ai quay lại sau một khoảng thời gian được định nghĩa? | Có phiên sử dụng hữu ích trong ngày 14–20 | Phải rõ mốc tính ngày và điều kiện cơ hội |
| **Outcome** | Người dùng/doanh nghiệp đạt điều gì? | Tìm được chỗ thuê, đặt lịch xem thành công | Có thể xảy ra ngoài app hoặc rất lâu sau |

Một chuỗi hợp lý có thể là:

~~~mermaid
flowchart LR
    S["Đăng ký"] --> Q["Nêu nhu cầu tìm thuê"]
    Q --> L["Xem chi tiết tin phù hợp"]
    L --> C["Lưu hoặc liên hệ"]
    C --> V["Tiến tới giao dịch/giải quyết nhu cầu"]
    L -. "mốc activation được đề xuất" .-> A["Đã tiếp cận giá trị ban đầu"]
~~~

Mũi tên là **hành trình giả định**, không phải một kết luận rằng từng bước gây ra bước sau. Người dùng có thể bỏ qua hoặc đi theo đường khác.

### 1.2. “Hành vi đầu tiên” là một proxy, không phải chính giá trị

**Giá trị thực** có thể là người thuê nhận được lựa chọn nhà ở phù hợp, biết thông tin giá/địa điểm đáng tin và có cơ hội liên hệ bên cho thuê. Hệ thống thường không quan sát được trọn vẹn **cảm nhận, sự hài lòng, giao dịch ngoài nền tảng**.

Vì vậy, một hành vi activation tốt là **observable proxy**: tín hiệu có thể đo được và gắn chặt với một phần giá trị đã được người dùng trải nghiệm. Nó chưa phải bằng chứng tuyệt đối rằng nhu cầu được đáp ứng.

Đặt hai câu hỏi riêng:

- **Validity:** Hành vi này thực sự phản ánh người dùng đã thấy giá trị hay chỉ vượt qua một bước giao diện?
- **Usefulness:** Hành vi này có đủ sớm, đủ tin cậy và đủ bao phủ để nhóm sản phẩm biết khi nào nên hỗ trợ người dùng?

Một event có thể dự báo retention tốt nhưng không đạt validity. Ví dụ **“mở ứng dụng 20 lần”** là kết quả của việc đã gắn bó; chọn nó làm “kích hoạt đầu tiên” vừa quá muộn vừa tạo **tautology** với retention.

### 1.3. Không có một sự kiện activation cho mọi vai trò

Trong mô hình marketplace hai phía:

- **Người tìm thuê** muốn tìm ra lựa chọn phù hợp, đáng tin, có thể liên hệ.
- **Người đăng tin** muốn đăng tin được duyệt, hiển thị đúng đối tượng và nhận yêu cầu chất lượng.
- **Người quản lý tài sản** có thể muốn quản lý nhiều tin, lịch hẹn và hiệu suất vận hành.

**Không cộng tất cả thành một tỷ lệ activation mà chưa xác định mục tiêu của từng vai trò.** Bài này chỉ xây sự kiện cho **người dùng mới đóng vai trò tìm chỗ thuê**. Các vai trò khác cần lộ trình, cohort, định nghĩa giá trị và mẫu số riêng.

## 2. Bắt đầu từ nhu cầu cần giải quyết, không từ tên event trong log

### 2.1. Một phát biểu Jobs-to-be-Done

Tình huống giả định:

> “Khi có nhu cầu tìm chỗ ở trong một khu vực với khoảng ngân sách cụ thể, tôi muốn nhanh chóng nhìn thấy **ít nhất một lựa chọn còn hiệu lực, đúng nhu cầu và có thông tin đủ hữu ích**, để biết mình có cơ sở so sánh hoặc liên hệ mà không phải tìm thủ công trên nhiều kênh.”

Phát biểu này làm rõ:

1. **Đối tượng:** người dùng mới đang chủ động tìm thuê.
2. **Nhu cầu:** tìm lựa chọn theo khu vực/ngân sách/loại nhà.
3. **Giá trị ngay lần đầu:** tiếp cận được chi tiết của một lựa chọn thực sự phù hợp.
4. **Giá trị về sau:** trao đổi, đặt lịch, chốt thuê.
5. **Nguy cơ thất bại:** tin không còn hiệu lực, không khớp tiêu chí hoặc thông tin không đủ.

**Phạm vi:** Toàn bộ tình huống và số liệu trong bài **được tạo ra để dạy học**, không phải mô tả tính năng hoặc dữ liệu thực tế của bất kỳ sản phẩm cụ thể nào.

### 2.2. Phỏng vấn và quan sát trước khi chốt metric

Một nhóm nghiên cứu có thể thực hiện:

- Phỏng vấn người dùng về “lần đầu thấy sản phẩm hữu ích” bằng ví dụ cụ thể, tránh hỏi dẫn dắt kiểu “bạn có thích chức năng này không?”.
- Quan sát hành trình từ nhu cầu đến một thông tin đủ để ra bước tiếp theo.
- Xem recording có đồng ý/đúng quy trình bảo mật, hỗ trợ khách hàng, feedback và lý do bỏ cuộc.
- Kiểm tra trường hợp người dùng tìm thấy tin nhưng **không thể liên hệ** hoặc tin bị gỡ — hành vi click đơn thuần có thể báo activation giả.
- So sánh lần sử dụng đầu với người dùng quay lại: hành động có đủ **sớm** để gọi là first value hay chỉ xuất hiện sau nhiều lần sử dụng?

Không cần đợi đo được “hạnh phúc” bằng máy; cần chỉ rõ **bằng chứng nào sẽ bác bỏ giả thuyết rằng event tương đương first value**.

### 2.3. Tách người khởi tạo hành động và hệ thống tự phát sinh

Hệ thống có thể tự render 20 thẻ kết quả khi mở trang. Nếu **search_results_rendered** bắn tự động, người dùng chưa chắc đã đọc thấy gì hữu ích.

Một hành động **do người dùng chủ động mở chi tiết** sau khi họ nêu nhu cầu thường gần trải nghiệm giá trị hơn. Nhưng “người dùng mở” vẫn chỉ là tín hiệu; cần xác minh **nội dung tin đúng nhu cầu tại thời điểm đó**.

Đừng “định nghĩa activation” bằng sự kiện có thể được tăng tùy ý bằng cách thêm pop-up, auto-click, auto-scroll hay đổi vị trí nút.

## 3. Tạo danh sách ứng viên từ hành trình tới giá trị

### 3.1. Các mốc ứng viên

| Hành vi/sự kiện ứng viên | Tín hiệu giá trị | Ưu điểm | Rủi ro nếu chọn làm activation đầu tiên |
| --- | --- | --- | --- |
| **Hoàn thành đăng ký** | Có thể bắt đầu dùng | Rất sớm, dễ đo | Chưa chứng minh người dùng nhận giá trị |
| **Nhập khu vực và ngân sách** | Đã nêu nhu cầu | Có intent, dễ giúp dẫn đường | Người dùng vẫn chưa nhận kết quả |
| **Có kết quả tìm kiếm** | Hệ thống tìm được nguồn cung | Sớm, bao phủ cao | Hệ thống có thể hiển thị tin không phù hợp; chưa chắc người dùng xem |
| **Mở chi tiết ít nhất một tin phù hợp, còn hiệu lực** | **Đã chủ động tiếp cận lựa chọn đúng nhu cầu** | Gần giá trị, sớm, xác minh được | Chưa bảo đảm họ hài lòng hoặc có giao dịch |
| **Lưu tin** | Đánh dấu lựa chọn đáng xem lại | Có ý định rõ hơn | Một số người có giá trị nhưng không dùng nút lưu |
| **Gửi yêu cầu liên hệ** | Sẵn sàng tiến thêm bước | Gắn intent cao | Quá muộn, phụ thuộc lựa chọn của người dùng; có thể ít bao phủ |
| **Nhận phản hồi/đặt lịch thành công** | Giá trị sâu hơn được xác nhận | Gần outcome thực | Phụ thuộc phía cung, có thể mất nhiều ngày; không phải mốc đầu tiên |
| **Quay lại sau 14 ngày** | Duy trì tương tác | Hữu ích để xác minh | Là retention, không thể dùng làm first-value event sớm |

### 3.2. Bộ tiêu chí đánh giá hành vi activation

Một sự kiện cần được đánh giá theo ít nhất sáu tiêu chí:

1. **Gần giá trị người dùng (value proximity):** Nếu sự kiện xảy ra, người dùng đã nhìn thấy hoặc nhận được lợi ích nào?
2. **Sớm và can thiệp được (time to value):** Nhóm có thể phát hiện sớm và cải thiện onboarding không?
3. **Có chủ ý (intentional):** Người dùng thực hiện hay chỉ do nền tảng tự tạo log?
4. **Đo lường bền vững (instrumentability):** Có event contract, khóa, timestamp, điều kiện hợp lệ đáng tin không?
5. **Độ phủ và cơ hội công bằng (coverage):** Các phân khúc/kênh/thiết bị có thể đạt mốc mà không bắt buộc hành vi thừa không?
6. **Chống gaming và có thể xác minh (robustness):** Team có thể làm KPI tăng mà giá trị không tăng không? Có cách kiểm chứng độc lập không?

Nên chấm điểm ứng viên **trước khi nhìn lift retention**. Nếu chấm 1–5 theo từng tiêu chí, đó là **đánh giá giả định của đội sản phẩm**, không phải dữ liệu thực nghiệm; cần ghi rõ người chấm, trọng số và lý do. Kết quả tổng điểm chỉ hỗ trợ trao đổi, không thay nghiên cứu người dùng.

### 3.3. Lựa chọn đề xuất cho tình huống

**Ứng viên được chọn để kiểm chứng:** người tìm thuê mới, trong **7 ngày kể từ đăng ký**, **chủ động mở chi tiết ít nhất một tin đang khả dụng và khớp những tiêu chí tìm thuê chính do họ đã khai báo**.

Tên sự kiện kỹ thuật minh họa: **qualified_listing_detail_view**.

Vì sao chọn:

- **Đăng ký** quá sớm và thiếu bằng chứng về giá trị.
- **Kết quả tự render** phản ánh hệ thống hoạt động hơn là người đã đọc.
- **Xem chi tiết tin phù hợp** gắn nhu cầu và hành động chủ động; có thể xảy ra ngay lần đầu.
- **Lưu tin/liên hệ/đặt lịch** vẫn cần theo dõi như những **mốc giá trị sâu hơn**, không nên biến thành điều kiện bắt buộc của first-value event nếu nhiều người hợp lệ không cần làm thế.

**Cảnh báo về khái niệm:** Chúng ta **chưa chứng minh** rằng qualified_listing_detail_view thật sự khiến người dùng cảm thấy nhận giá trị. Đây là **giả thuyết activation có thể kiểm tra**, không phải “aha moment” được xác nhận chỉ vì tên event nghe hợp lý.

## 4. Viết metric contract trước khi đo activation

### 4.1. Định nghĩa dưới dạng điều kiện rõ ràng

**Population:** user mới có vai trò tìm thuê, đủ điều kiện từ thời điểm đăng ký, không phải tài khoản thử nghiệm/bot đã được xác nhận theo quy tắc đã chốt trước phân tích.

**Index time:** **signup_at** của từng user ở dạng UTC, dùng mốc đăng ký chính thức từ server.

**Activation event hợp lệ:** **qualified_listing_detail_view** chỉ được ghi khi:

1. User **chủ động yêu cầu mở trang chi tiết**, không phải prefetch hoặc thẻ tự hiển thị.
2. Có **query_id** gắn với nhu cầu đã được họ nhập **trước hoặc tại thời điểm xem**.
3. Listing có **listing_id** hợp lệ, được ghi nhận **active/available tại thời điểm sự kiện**, không dùng trạng thái hiện tại sau nhiều ngày để sửa sự kiện quá khứ.
4. Listing khớp **các tiêu chí chính đã công bố** trong contract, chẳng hạn khu vực và khoảng ngân sách do user chủ động chọn.
5. Chi tiết đã tải thành công và thực sự hiển thị; lỗi load/timeout hoặc click vào trang hỏng không được đếm.
6. Event có event_id idempotent hoặc quy tắc dedup được định nghĩa, và được nối đúng user_id.

**Không** yêu cầu phát sinh đơn, lưu tin hoặc liên hệ trong tương lai để sự kiện ở hiện tại trở thành “qualified”; làm vậy vừa đổi ý nghĩa “đầu tiên”, vừa gây **future leakage**.

### 4.2. Công thức activation rate 7 ngày

Đặt \(t_i\) là signup_at của user i; \(T_i\) là timestamp **sự kiện qualified hợp lệ đầu tiên** nếu có.

\[
A_i^{(7)}
=\mathbb{1}\!\left(
\exists T_i:
t_i\le T_i<t_i+7\,\text{ngày}
\right).
\]

\[
\boxed{
\widehat{\mathrm{ActivationRate}}_{7d}
=\frac{\sum_{i\in C}A_i^{(7)}}{|C|},
}
\]

với \(C\) là cohort user **đủ điều kiện và có cửa sổ quan sát hoàn chỉnh** theo kế hoạch.

**Khoảng thời gian nửa mở:** \([signup\_at,signup\_at+7\,days)\) để không tính một event xảy ra **đúng thời điểm bắt đầu ngày thứ 8** vào mốc 7d. Ở dữ liệu datetime dùng UTC và **elapsed days**; nếu doanh nghiệp muốn tính “7 ngày lịch địa phương”, phải công bố một metric contract khác với timezone, DST và cutoff rõ ràng.

**Mẫu số:** tất cả user đủ điều kiện trong cohort có cửa sổ đo hoàn chỉnh, **kể cả người không tìm kiếm, không có listing phù hợp, không quay lại hoặc chưa từng mở chi tiết**. Không chỉ tính những người có query hoặc có exposure nếu đó không phải population đã định.

### 4.3. Time to first value (TTV)

Với user được activation:

\[
\boxed{
\mathrm{TTV}_i
=T_i-t_i,
\quad T_i \text{ là sự kiện qualified đầu tiên}.
}
\]

Các thống kê thường báo:

- **Median TTV trong những người đã kích hoạt**, kèm điều kiện mẫu số.
- **P75/P90 TTV**, nếu đủ dữ liệu và ghi rõ đơn vị phút/giờ/ngày.
- **Tỷ lệ đạt first value trong 1 ngày, 3 ngày, 7 ngày** theo cohort đủ kỳ.
- **Cumulative incidence / survival methods** nếu có censoring, competing risks hoặc cửa sổ theo dõi khác nhau.

**Không ghi “median TTV = 2 ngày” mà giấu rằng chỉ 59% được activation.** Median của **riêng nhóm đã activation** loại người chưa đạt; nếu nhóm sản phẩm đẩy nhiều người khó activation vào mẫu số, median có thể tăng dù cải thiện về coverage. Luôn báo **cặp (activation rate, TTV distribution)**.

### 4.4. Event contract: sơ đồ trường

| Field | Bắt buộc? | Vai trò |
| --- | --- | --- |
| **event_id** | Có | Chống ghi nhận lặp và retry ở collector. |
| **event_name** | Có | Tên hành vi qualified_listing_detail_view, version hóa rõ. |
| **user_id** | Có | Định danh user sau cơ chế đồng nhất identity được phê duyệt. |
| **event_at_utc** | Có | Thời điểm sự kiện đã diễn ra, không lấy ingestion time thay thế. |
| **received_at_utc** | Nên có | Theo dõi late events/backfill và lỗi pipeline. |
| **listing_id** | Có | Tin người dùng chủ động mở. |
| **query_id** | Có | Truy vấn nhu cầu dẫn tới tin; tránh ghép nhầm một query khác. |
| **query_created_at** | Có | Bảo đảm query không được tạo sau event. |
| **match_location, match_budget** | Có | Điều kiện phù hợp được tính theo snapshot tại thời điểm event. |
| **listing_available_at_event** | Có | Tình trạng hợp lệ ở thời điểm xem, không suy từ hôm nay. |
| **detail_visible_success** | Có | Loại lần xem thất bại hoặc chỉ prefetch. |
| **client_type, app_version** | Nên có | Chẩn đoán tracking giữa web/mobile và thay đổi version. |
| **event_schema_version** | Có | Tránh trộn định nghĩa khác nhau theo thời gian. |
| **experiment_assignment** | Khi liên quan | Nối phân bổ A/B từ assignment log, không đoán từ behavior. |

Chỉ giữ các dữ liệu cần thiết cho metric. Trường location/budget có thể dùng **cờ match** hoặc nhóm tương ứng thay vì gửi thông tin nhạy cảm chi tiết vào mọi event; tuân thủ chính sách bảo vệ dữ liệu và thời hạn lưu.

### 4.5. Hợp lệ tại thời điểm xảy ra, không hợp lệ hồi tố

Một lỗi rất dễ mắc:

> “Listing hôm nay đã hết hạn, vậy mọi lượt xem listing ấy từ tháng trước không được activation.”

Nếu listing **đang khả dụng khi người dùng xem** nhưng hết hạn sau đó, xóa quá khứ sẽ tạo **look-ahead bias** và cohort drift. Cần tham chiếu snapshot hoặc effective-dated history ở đúng event time.

Tương tự, nếu user đổi ngân sách sau khi đã xem tin, không dùng **ngân sách cuối cùng** để xác định sự kiện phù hợp trong quá khứ.

## 5. Biểu đồ hành trình: activation là điểm giao giữa cơ hội và hành động

~~~mermaid
flowchart TD
    U["User mới, đủ điều kiện"] --> I["Nêu nhu cầu tìm thuê"]
    I --> R["Có kết quả tìm kiếm"]
    R --> V["Chủ động xem chi tiết tin phù hợp"]
    V --> S["Lưu lựa chọn"]
    S --> C["Gửi liên hệ"]
    C --> O["Nhận phản hồi / giải quyết nhu cầu"]
    V --> A["Activation 7d: first qualified view"]
    A --> T["Đánh giá retention ngày 14-20"]
~~~

Sơ đồ chỉ minh họa **một hành trình tuyến tính**. Thực tế người dùng có thể liên hệ ngay, xem nhiều tin không lưu, quay lại rồi mới liên hệ hoặc đi qua kênh khác. **Không buộc** dữ liệu sản phẩm thật phải tuân theo toàn bộ thứ tự nếu chức năng không đòi hỏi.

### 5.1. Một funnel có thể xây từ các sự kiện

Trong cùng cohort user có thể phân tích:

\[
N_{\mathrm{eligible}}
\ge N_{\mathrm{search}}
\ge N_{\mathrm{qualified}}
\ge N_{\mathrm{save}}
\ge N_{\mathrm{contact}}
\]

**chỉ khi** dữ liệu/cơ chế và cửa sổ thực sự đảm bảo các mốc **lồng nhau**. Nếu người dùng có thể liên hệ mà không lưu tin, bất đẳng thức về save/contact có thể sai; cần dùng **path analysis** hoặc milestone counts riêng, không cưỡng ép funnel tuyến tính.

Đối với dữ liệu dạy học ở mục tiếp theo, chúng ta **cố ý tạo dữ liệu lồng nhau** để học cách tính denominator. Điều này **không phải** đặc điểm được xác nhận của sản phẩm thật.

### 5.2. Hai tỷ lệ khác nhau ở cùng một mốc

Ví dụ có:

- \(N_{\mathrm{eligible}}=700\).
- \(N_{\mathrm{search}}=520\).
- \(N_{\mathrm{qualified}}=415\).

Ta có:

\[
\mathrm{Activation\ Rate}_{7d}
=415/700\approx\boxed{59{,}29\%}.
\]

Tỷ lệ chuyển từ search tới first value:

\[
\frac{N_{\mathrm{qualified}}}{N_{\mathrm{search}}}
=415/520\approx\boxed{79{,}81\%}.
\]

**59,29%** là activation rate trên **toàn bộ cohort**; **79,81%** là xác suất quan sát qualified view **trong nhóm đã search**, với điều kiện các mốc lồng nhau và cùng cửa sổ. Hai tỷ lệ không thể hoán đổi tên; tỷ lệ thứ hai đã **condition trên hành vi sau signup**.

## 6. Bộ dữ liệu giả định cho toàn bộ bài học

Giả sử cohort **700 người dùng mới** từ hai kênh acquisition, tất cả đăng ký trong khoảng **01–07/10/2026** và được quan sát ít nhất đến **15/11/2026**. Như vậy mỗi người đều có đủ cửa sổ activation **7 ngày** và cửa sổ retention **ngày 14–20 sau signup**. Đây chỉ là một bộ dữ kiện học tập.

**Cohort** được phân theo **kênh trước khi trải nghiệm first value**: organic hoặc paid. Kênh không được ngẫu nhiên hóa trong ví dụ.

### 6.1. Các mốc đo trong 7 ngày đầu

| Kênh | User mới đủ kỳ | Có tìm kiếm | Xem tin phù hợp (activation) | Lưu tin | Liên hệ |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Organic** | **400** | **280** | **220** | **100** | **70** |
| **Paid** | **300** | **240** | **195** | **78** | **72** |
| **Tổng** | **700** | **520** | **415** | **178** | **142** |

**Kiểm tra:** 400+300=700; 280+240=520; 220+195=415; 100+78=178; 70+72=142. Các mốc được tạo theo chuỗi lồng nhau trong dữ liệu dạy học; mỗi ô là **số user duy nhất**, không phải số lần click hoặc số phiên.

### 6.2. Các tỷ lệ với mẫu số rõ ràng

| Chỉ số trong 7 ngày đầu | Organic | Paid | Toàn cohort |
| --- | ---: | ---: | ---: |
| Có tìm kiếm / user mới | 280/400 = **70,00%** | 240/300 = **80,00%** | 520/700 = **74,29%** |
| **Qualified view / user mới** | 220/400 = **55,00%** | 195/300 = **65,00%** | 415/700 = **59,29%** |
| Lưu tin / user mới | 100/400 = **25,00%** | 78/300 = **26,00%** | 178/700 = **25,43%** |
| Liên hệ / user mới | 70/400 = **17,50%** | 72/300 = **24,00%** | 142/700 = **20,29%** |

**Không lấy trung bình đơn giản của 55% và 65% để ra activation chung:** 55%+65% chia 2 =60%, nhưng kênh organic có 400 người và paid 300. Tỷ lệ chung đúng là **415/700=59,29%**. Nếu sử dụng trọng số mục tiêu khác, phải định nghĩa **quần thể đích** và nguồn trọng số.

### 6.3. Chênh lệch giữa kênh là mô tả, không phải hiệu ứng marketing

Paid có activation 65%, organic 55%, chênh **+10 điểm phần trăm**. Nhưng kênh có thể khác về:

- Độ gấp của nhu cầu, mức giá mục tiêu, thiết bị, khu vực.
- Nguồn quảng cáo, mức chuẩn bị của người dùng, mức phủ listing.
- Độ tin cậy tracking hoặc trải nghiệm onboarding.

Không kết luận **“paid gây tăng activation 10 pp”**: kênh không được ngẫu nhiên hóa và có thể bị confounding. Nên phân tích theo các thuộc tính **đo trước first value**, và nếu muốn đo tác động can thiệp, thiết kế một thử nghiệm riêng.

### 6.4. CI chỉ là một lớp bất định

Với giả định các user độc lập kiểu Bernoulli trong ví dụ:

- Activation toàn cohort **415/700=59,29%**.
- Wilson CI 95% xấp xỉ **[55,61%; 62,86%]**.
- Organic 220/400=55%, Wilson CI xấp xỉ **[50,10%; 59,80%]**.
- Paid 195/300=65%, Wilson CI xấp xỉ **[59,44%; 70,18%]**.

Wilson CI này không tự điều chỉnh confounding giữa kênh, không sửa thiếu log hay phụ thuộc giữa user nếu chúng tồn tại. Không dùng sự chồng lắp CI riêng của hai kênh làm phép kiểm định chuẩn cho chênh lệch hai tỷ lệ; nếu cần so sánh, lập **CI cho hiệu** hoặc mô hình tương ứng.

## 7. Kiểm chứng first-value event qua hành vi sau đó

### 7.1. Định nghĩa retention không chồng cửa sổ activation

Để giảm mơ hồ thời gian, bài đặt:

\[
\mathrm{Retained}_{14:20,i}
=\mathbb{1}
\left(
\text{có phiên sử dụng hợp lệ trong }
[t_i+14d,\ t_i+21d)
\right).
\]

**Mốc:** Signup là ngày 0; activation tính trong **ngày 0–6** theo khoảng \([t_i,t_i+7d)\). Retention tính trong **ngày 14–20**, không trùng activation window.

Phiên hợp lệ cần quy tắc chống bot, prefetch và background ping. Nếu chỉ dùng app_open/session_start có thể phản ánh mở app chứ không chắc giá trị; có thể chọn retained **meaningful-use** phù hợp với mission.

Mỗi user phải **đủ thời gian theo dõi đến hết ngày 20**. Với cohort chưa trưởng thành, phải tách ra hoặc dùng phương pháp **right-censoring/survival** phù hợp, không coi user mới đăng ký hôm qua là “không retained ngày 20”.

### 7.2. Bảng retention theo activation

Giả sử trong 700 user đã đủ kỳ:

| Kênh | Đã activation 7d | Retained trong nhóm activated | Chưa activation 7d | Retained trong nhóm not activated |
| --- | ---: | ---: | ---: | ---: |
| **Organic** | 220 | 99 | 180 | 31 |
| **Paid** | 195 | 107 | 105 | 28 |
| **Tổng** | **415** | **206** | **285** | **59** |

Tổng người retained ngày 14–20:

\[
206+59=\boxed{265/700=37{,}86\%}.
\]

Retained **trong nhóm đã activation**:

\[
P(R\mid A)=\frac{206}{415}
\approx\boxed{49{,}64\%}.
\]

Retained **trong nhóm chưa activation**:

\[
P(R\mid \neg A)=\frac{59}{285}
\approx\boxed{20{,}70\%}.
\]

Chênh lệch mô tả:

\[
\boxed{
49{,}64\%-20{,}70\%
\approx+28{,}94\ \text{điểm phần trăm}.
}
\]

Tỷ số nguy cơ mô tả:

\[
\frac{206/415}{59/285}
\approx\boxed{2{,}40}.
\]

**Ý nghĩa đúng:** Trong dữ liệu giả định, người đã đạt mốc first-value trong 7 ngày **có tỷ lệ quay lại cao hơn** những người chưa đạt. Đây là một dấu hiệu **tính liên quan dự báo/descriptive association**, **không chứng minh event đã gây tăng retention 28,94 pp**.

### 7.3. Kiểm tra tính nhất quán theo kênh

**Organic:**

\[
99/220=45{,}00\%,
\quad
31/180\approx17{,}22\%.
\]

**Paid:**

\[
107/195\approx54{,}87\%,
\quad
28/105\approx26{,}67\%.
\]

Liên hệ thuận chiều xuất hiện trong cả hai kênh ở dữ liệu giả định, nhưng **vẫn không loại được confounding trong mỗi kênh**. Người có nhu cầu gấp, thời gian rảnh và nguồn cung phù hợp vừa dễ activation vừa dễ quay lại.

### 7.4. Các đường gây nhiễu cần nghĩ tới

~~~mermaid
flowchart LR
    I["Ý định tìm thuê mạnh"] --> A["Qualified view trong 7d"]
    I --> R["Quay lại ngày 14-20"]
    S["Nguồn cung phù hợp"] --> A
    S --> R
    D["Thiết bị, kênh, khả năng truy cập"] --> A
    D --> R
    A -. "quan hệ nhân quả cần kiểm chứng" .-> R
~~~

Một phân tích retention **có phân nhóm theo activation** là **phân nhóm theo hành vi xảy ra sau signup**, không phải phân nhóm A/B ngẫu nhiên. Điều chỉnh vài thuộc tính đo trước signup có thể cải thiện mô tả nhưng không biến kết quả thành bằng chứng nhân quả nếu còn confounders chưa đo.

### 7.5. Phân biệt predictor với tác nhân có thể can thiệp

Sự kiện activation có thể:

1. **Báo hiệu** người dùng vốn có intent cao.
2. **Là một phần** của cơ chế họ nhận giá trị và quay lại.
3. **Cùng bị chi phối** bởi chất lượng nguồn cung hoặc UX.
4. **Bị gây ra** bởi treatment trong một thử nghiệm sản phẩm.

Muốn biết liệu **tăng cơ hội first value có làm tăng retention** hay không, cần đánh giá một **can thiệp có thể thực hiện được**, ví dụ cải thiện gợi ý tin phù hợp cho người mới, trong một A/B test có **assignment trước khi hành vi xảy ra**, giữ retention và guardrails làm outcome độc lập.

Không nên đưa activation vào mô hình kiểm định hiệu ứng tổng của treatment như một biến kiểm soát sau treatment rồi mặc định rằng treatment coefficient vẫn là ITT. Khi activation là mediator/collider tiềm năng, cách điều chỉnh ấy có thể gây **post-treatment bias**.

## 8. Bẫy thời gian: censoring, selection và immortal-time bias

### 8.1. Cần xác định cohort đủ trưởng thành

Giả sử dashboard chạy vào **20/10/2026** và chứa cả user đăng ký ngày 19/10. Người này mới được theo dõi một ngày:

- Chưa thể đánh giá dứt khoát **activation 7 ngày** nếu họ chưa có event.
- Chưa thể biết **retention ngày 14–20**.
- Nếu đưa họ vào nhóm “không activation” và “không retained”, tỷ lệ sẽ bị **underestimate** vì thiếu thời gian quan sát.

**Hai cách tiếp cận hợp lệ tùy mục tiêu:**

1. **Fixed mature cohort:** chỉ phân tích user đã có đủ cửa sổ theo dõi và đầy đủ dữ liệu; phù hợp với scorecard định kỳ.
2. **Time-to-event/survival methods:** giữ thông tin người dùng chưa đủ kỳ dưới dạng **right censoring**, với assumptions và cách xử lý competing events rõ ràng.

Không trộn user có **1 ngày theo dõi** và **30 ngày theo dõi** vào cùng mẫu số activation 7d rồi giải thích như một tỷ lệ đơn giản trên cohort đã trưởng thành.

### 8.2. Immortal-time bias là gì?

Nếu ta phân nhóm “ever activated” dựa trên **toàn bộ tương lai sau đăng ký**, một user được xem là activated chỉ khi **sống sót trong hệ thống đủ lâu để xảy ra event**. Khoảng thời gian từ đăng ký đến event có thể bị **gán nhầm** vào nhóm đã activation, tạo một giai đoạn mà người đó buộc phải còn cơ hội quan sát để được xếp nhóm.

Ví dụ không hợp lệ:

> “Những ai từng liên hệ trong 90 ngày có retention 90 ngày cao hơn những ai chưa từng liên hệ, vậy liên hệ gây tăng retention.”

Định nghĩa exposure bằng sự kiện có thể xảy ra **sau thời điểm outcome** sẽ trộn thứ tự thời gian, gây leakage và bias.

**Thiết kế bài học tốt hơn:** chốt **activation trong [0,7)** và đo **retention trong [14,21)**, đồng thời chỉ giữ cohort có đủ follow-up. Điều này giúp **sắp xếp thứ tự thời gian** và tránh những lỗi đơn giản, **nhưng không xóa confounding hay mọi dạng selection/immortal-time bias trong phân tích causal**.

Nếu muốn ước lượng ảnh hưởng của activation như một exposure thay đổi theo thời gian, cân nhắc **time-dependent covariate, landmark analysis, target trial emulation** hoặc mô hình causal phù hợp, với assumptions explicit. Không tự coi phân nhóm activated/not-activated ở ngày 7 như phân bổ ngẫu nhiên.

### 8.3. Window definitions cần nhất quán

| Metric | Mốc tính | Khoảng thời gian |
| --- | --- | --- |
| **Signup cohort** | signup_at của user | 01–07/10/2026 |
| **Activation 7d** | signup_at | \([t_i,t_i+7d)\) |
| **Contact trong 7d** | signup_at | \([t_i,t_i+7d)\) |
| **Retained day14–20** | signup_at | \([t_i+14d,t_i+21d)\) |
| **TTV** | event qualified đầu tiên − signup_at | Trong cửa sổ activation đã định |

**Cửa sổ nửa mở** tránh đếm chồng một event ở đúng mốc 7 ngày. Timestamps nên được lưu UTC, còn cách giải thích “ngày” cho người kinh doanh có thể theo múi giờ cục bộ; nếu dùng **calendar day**, phải thống nhất timezone và cách phân ngày riêng.

### 8.4. Late events, server time và dữ liệu sửa đổi

Một sự kiện có:

- **event_at**: thời điểm người dùng thao tác.
- **received_at**: thời điểm hệ thống nhận log.
- **processed_at**: thời điểm pipeline xử lý.

Tùy mục tiêu đo lường, **event_at** có thể dùng để xác định thuộc cửa sổ, nhưng phải kiểm soát clock skew, gian lận timestamp và dedup. Nếu event được nhận muộn, báo cáo ngày hôm trước có thể thay đổi khi backfill. Cần công bố **cutoff, watermark và chính sách sửa dữ liệu**.

Không lấy thời điểm chạy báo cáo làm signup_at, không suy “không có event” chỉ từ log chưa đầy đủ. Nếu logging outage ảnh hưởng riêng một nhóm, CI thống kê với dữ liệu còn lại không giải quyết được lỗi đo.

### 8.5. Không tạo look-ahead qua điều kiện chất lượng

Nếu chỉ đếm tin “đang còn đăng” tại ngày báo cáo, các event trong quá khứ bị đánh giá bằng thông tin tương lai. Điều kiện **listing_available_at_event** phải lấy từ **snapshot lịch sử** đúng thời điểm. Tương tự, tiêu chí của user phải được ghi **tại thời điểm truy vấn** chứ không suy từ bộ lọc mới nhất.

## 9. Làm sao biết đã chọn đúng hành vi đầu tiên?

### 9.1. Kiểm chứng nội dung bằng nghiên cứu người dùng

Sau khi có ứng viên, cần tìm những trường hợp **đúng/sai điển hình**:

- User đạt qualified view nhưng ngay lập tức thoát vì tin không đáng tin.
- User không đạt qualified view trên app nhưng có giá trị thông qua hotline hoặc trải nghiệm guest.
- User xem tin phù hợp rồi hỏi người thân, không dùng chức năng lưu/liên hệ.
- User bị ép xem chi tiết do giao diện tự mở modal, event bị ghi như thao tác chủ động.
- User đã có nhu cầu tìm thuê rất rõ trước signup; chuyển đổi sau đó có thể do intent hơn là chất lượng onboarding.

Phỏng vấn trải nghiệm thực tế, đánh giá một mẫu session có sự đồng ý và quy trình bảo vệ riêng tư, cùng **khảo sát “Bạn đã tìm thấy lựa chọn phù hợp chưa?”** có thể giúp xác minh. Một khảo sát tự nguyện cũng có **nonresponse bias**; không mặc định câu trả lời của respondents đại diện toàn bộ user.

### 9.2. Audit event bằng nhãn chất lượng độc lập

Giả sử một **mẫu kiểm toán độc lập 120 phiên** được đánh giá thủ công theo tiêu chí giá trị, chỉ để minh họa phân biệt precision và recall:

| | Người đánh giá xác nhận có first value | Người đánh giá xác nhận không có first value | Tổng |
| --- | ---: | ---: | ---: |
| **Event qualified xuất hiện** | TP = 45 | FP = 10 | 55 |
| **Event qualified không xuất hiện** | FN = 15 | TN = 50 | 65 |
| **Tổng** | 60 | 60 | 120 |

Nếu nhãn thủ công được coi là chuẩn đối chiếu trong ví dụ:

\[
\mathrm{Precision}
=\frac{TP}{TP+FP}
=45/55\approx\boxed{81{,}82\%},
\]

\[
\mathrm{Recall}
=\frac{TP}{TP+FN}
=45/60=\boxed{75\%}.
\]

**Cần lưu ý:**

- Mẫu 120 phiên này **không phải 700 user** của bảng cohort, không cộng dữ liệu.
- Mẫu được tạo với tỷ lệ **60/120 “có value”** để dạy học; PPV/precision phụ thuộc prevalence và thiết kế lấy mẫu. Không tuyên bố đây là precision ngoài sản phẩm.
- Nhãn “người dùng đã nhận value” cũng có sai số giữa người đánh giá; nên định nghĩa protocol và **inter-rater agreement**.
- Cần audit theo thiết bị, ngôn ngữ, channel, loại nhu cầu để phát hiện **measurement inequity**.

Một event liên hệ retention tốt vẫn có thể precision thấp trong việc đo **giá trị người dùng**. Cả hai loại bằng chứng cần được đánh giá riêng.

### 9.3. Kiểm định face validity và predictive validity

**Face/content validity:** Nhân viên sản phẩm và người dùng có đồng thuận rằng hành vi phản ánh first value? Có ví dụ phản chứng?

**Predictive validity:** Hành vi xảy ra sớm có dự báo hành vi meaningful về sau, sau khi phân tích các biến baseline phù hợp và trên **cohort được giữ lại ngoài mẫu chọn metric** không?

**Incremental validity:** Event qualified có thêm thông tin ngoài việc biết user đăng ký, đến từ channel nào và có intent cao không?

**Stability:** Tín hiệu có hoạt động qua thiết bị, vùng, tuần signup, chiến dịch và phiên bản app hay chỉ đẹp trong một cohort?

**Actionability:** Nếu biết ai chưa đạt mốc, có biện pháp cải thiện nguồn cung, kết quả tìm kiếm, tốc độ tải hoặc hướng dẫn hữu ích mà không gây spam không?

Nếu câu trả lời yếu ở nhiều tiêu chí, nên sửa event contract hoặc tìm một chỉ dấu khác **trước khi đưa vào chỉ tiêu hiệu suất**.

### 9.4. Tránh data dredging khi chọn “aha moment”

Một lỗi điển hình:

1. Quét **50 event**.
2. Chọn event có tương quan với retention cao nhất.
3. Đặt tên nó là “aha moment”.
4. Tạo KPI team theo event đã chọn trên **cùng dữ liệu**.

Quy trình ấy mắc **multiple comparisons/selection bias**. Một event rất hiếm như “liên hệ 5 lần trong tuần đầu” có thể tách rõ nhóm retained do bản thân nó đòi hỏi user đã hoạt động nhiều, nhưng **không phải milestone đầu tiên**.

Quy trình thay thế:

- Xây giả thuyết giá trị từ nghiên cứu người dùng.
- Chốt một tập ứng viên nhỏ và bộ tiêu chí đánh giá trước.
- Khám phá dữ liệu cohort lịch sử **chỉ để chọn ứng viên**.
- Kiểm chứng trên **cohort hoặc giai đoạn khác**, với outcome xảy ra **sau** window event.
- Đo **activation coverage, TTV, precision/recall** và predictive association.
- Nếu muốn kết luận nhân quả, chạy thử nghiệm **can thiệp tăng khả năng đạt first value**, không chỉ tối ưu tương quan sự kiện.

## 10. Activation metric phải chống “gaming”

### 10.1. Khi event tăng nhưng giá trị không tăng

Các cách có thể làm KPI **qualified view** tăng mà người dùng không hạnh phúc hơn:

- Mở trang chi tiết tự động thay người dùng.
- Hiển thị tin không còn khả dụng nhưng vẫn gắn nhãn hợp lệ.
- Ép người dùng qua nhiều màn hình để tăng tương tác.
- Đếm view lặp của cùng user nhiều lần.
- Tự động gán bộ lọc phù hợp quá rộng để mọi tin đều pass.
- Giảm thời gian kiểm tra/duyệt nguồn cung khiến tin kém chất lượng lọt vào hệ thống.

Nếu đội ngũ được thưởng chỉ theo activation event mà không có **guardrails chất lượng**, hiệu ứng Goodhart có thể khiến chỉ số tăng trong khi giá trị giảm.

### 10.2. Một metric tree cân bằng

~~~mermaid
flowchart TD
    G["Mục tiêu: giúp người tìm thuê tìm lựa chọn hữu ích"] --> A["Activation: qualified view / signup"]
    G --> R["Outcome: liên hệ chất lượng / lịch hẹn / giải quyết nhu cầu"]
    G --> Q["Guardrails: tin đáng tin, tốc độ, lỗi, khiếu nại"]
    A --> T["TTV và tỷ lệ đạt trong 1/3/7 ngày"]
    A --> S["Mốc chẩn đoán: search success, match quality"]
    R --> RE["Retention meaningful day14-20"]
~~~

**Primary metric** ở giai đoạn kích hoạt có thể là tỷ lệ first-value trong 7 ngày. Nhưng để đưa ra quyết định:

- **Input diagnostics:** số user có query, số tìm kiếm có kết quả, latency, số tin phù hợp.
- **Activation:** tỷ lệ user đạt qualified view; TTV phân vị.
- **Downstream checks:** lưu tin, liên hệ hữu ích, phản hồi hoặc lịch hẹn, retained meaningful.
- **Guardrails:** bounce, tin không còn hiệu lực, lỗi tìm kiếm, tỷ lệ report, tần suất thông báo, khiếu nại, chi phí.

Đừng dùng mọi metric như **primary** và kiểm định tất cả không điều chỉnh; cần mục tiêu và thứ tự được công bố trước.

### 10.3. Một định nghĩa SMART có thể kiểm toán

Ví dụ một mục tiêu giả định:

> “Tăng tỷ lệ người tìm thuê mới đạt **ít nhất một qualified_listing_detail_view trong 7 ngày** từ **59,29%** lên mức phù hợp với mục tiêu sản phẩm đã chốt, trong cohort đủ kỳ; không làm tăng tỷ lệ tin bị báo cáo lỗi, giảm hiệu quả liên hệ, hay tăng latency quá ngưỡng guardrail.”

**59,29%** chỉ là **baseline giả định** của ví dụ, không phải metric sản phẩm thật. Không tùy tiện chọn target 70% rồi coi đó là mục tiêu hợp lý; target phải qua **capacity, supply coverage, funnel diagnostic, economics và power**.

## 11. Dashboard: luôn nhìn numerator, denominator và thời gian

### 11.1. Scorecard đầu trang

| Khu vực | Giá trị dữ liệu ví dụ | Cần ghi chú |
| --- | ---: | --- |
| New eligible users | **700** | Cohort 01–07/10/2026, đủ kỳ |
| Search success 7d | **520/700 = 74,29%** | User có search event |
| **Activation 7d** | **415/700 = 59,29%** | First qualified view |
| Save 7d | **178/700 = 25,43%** | Milestone sâu hơn |
| Contact 7d | **142/700 = 20,29%** | Milestone sâu hơn |
| Retained 14–20d | **265/700 = 37,86%** | Phiên hợp lệ ngày 14–20 |
| Median TTV trong activated | **2 ngày** | Chỉ 415 user activated trong dữ liệu sinh mẫu ở phần code |
| Activation Wilson CI 95% | **[55,61%;62,86%]** | Chỉ sampling uncertainty dưới điều kiện mô hình |

**Không chỉ báo activation 59,29% mà bỏ “415/700”.** Nếu một tuần có 12 users, tỷ lệ 58% có độ tin cậy và khả năng can thiệp khác với cohort 70.000 users.

### 11.2. Biểu đồ nên có những gì?

1. **Funnel theo user duy nhất** với cột denominator, không phải số event thô.
2. **Cumulative activation curve** theo thời gian kể từ signup (0–7 ngày), dùng cohort đủ kỳ hoặc survival method cho censoring.
3. **Distribution TTV** cho activated, đặt cạnh activation rate để không che người chưa activation.
4. **Cohort heatmap** theo tuần signup với ô **n**, activation rate và trạng thái đủ kỳ.
5. **Dot-and-whisker** activation rate theo channel/device; hiển thị Wilson CI và n hoặc phương pháp phù hợp.
6. **Downstream retention** theo activation chỉ được chú thích là **association**, không phải effect nhân quả.
7. **Data quality panel**: event missing/duplicated, assigned vs observed, logged availability, time skew.

### 11.3. Cohort chưa trưởng thành và dashboard theo ngày

Dashboard hằng ngày thường có hai lớp:

- **Preliminary:** TTV và event count theo ngày tuổi cohort chưa đủ kỳ, ghi **“chưa mature”**, không vẽ như activation 7d cuối cùng.
- **Final/matured:** cohort đã có thời gian quan sát tới đúng cutoff, dùng mẫu số cố định theo metric contract.

Nếu tính retention ngày 14–20 cho cohort đăng ký ngày 12/11 khi báo cáo ngày 15/11, kết quả **không có ý nghĩa** vì outcome window chưa tới. Hệ thống nên tự chặn bảng kết quả final.

### 11.4. Đọc phân khúc và tránh Simpson's paradox

Một sự thay đổi của activation toàn hệ thống có thể đến từ:

- **Tỷ lệ activation trong mỗi kênh** thay đổi.
- **Cơ cấu organic/paid** thay đổi.
- Cả hai cùng xảy ra.

Ví dụ baseline theo bảng:

\[
\widehat p_{\mathrm{all}}
=\frac{400}{700}(0{,}55)
+\frac{300}{700}(0{,}65)
=0{,}592857.
\]

Nếu kỳ sau mix chuyển mạnh sang paid, tỷ lệ toàn hệ thống có thể tăng **ngay cả khi tỷ lệ trong từng kênh không đổi**. Nếu mix đổi ngược lại, overall rate có thể giảm dù cả hai nhóm cải thiện nhẹ; đó là lý do cần biểu đồ **cả weighted overall và within-segment**.

Không gắn nhãn “onboarding tốt hơn” chỉ từ tăng overall rate khi thay đổi kênh nguồn.

## 12. Thiết kế thử nghiệm để đánh giá giải pháp cải thiện first value

### 12.1. Chuyển từ metric sang can thiệp cụ thể

Nếu tỷ lệ first-value thấp do tìm kiếm không có tin phù hợp, giả thuyết sản phẩm có thể là:

> “Gợi ý bộ lọc và hiển thị tin khả dụng tốt hơn cho user mới sẽ giúp họ mở chi tiết **ít nhất một tin phù hợp sớm hơn**, đồng thời tăng cơ hội tiếp tục hành trình tìm thuê.”

**Treatment cụ thể**, không phải “bắt người dùng click nhiều hơn”: cải thiện ranking theo khu vực/ngân sách đã chọn, chất lượng listing, hoặc lỗi tải chi tiết, tùy dữ liệu chẩn đoán.

### 12.2. A/B test theo user

Giả sử thiết kế giả định:

- Randomization theo **user_id** trước onboarding, **A/B** trong nhóm new renter đủ điều kiện.
- **Primary:** activation 7d trên **tất cả user được phân bổ** (intention-to-treat).
- **Secondary:** TTV, tỷ lệ có kết quả tìm kiếm, save/contact.
- **Guardrails:** error rate, latency, tỷ lệ tin lỗi/không phù hợp, reports, hiệu quả liên hệ.
- **Downstream:** meaningful retention ngày 14–20 cho user đủ kỳ và các outcome kinh doanh hợp lệ.
- **Assignment/analysis population:** cố định trước; kiểm tra sample ratio mismatch (SRM), crossover và missing.
- **Power/MDE, alpha, stopping rule và multiple testing:** chốt trước khi xem kết quả.

Trong báo cáo A/B, **không điều kiện hóa hiệu ứng chính trên “user đã activation”**, bởi activation là outcome xảy ra **sau randomization**; lọc như vậy có thể tạo selection và khiến ước lượng ITT mất tính nhân quả.

### 12.3. Không đồng nhất tác động lên activation và tác động lên retention

Nếu treatment làm activation tăng **+6 pp**:

- Điều đó là bằng chứng cho **kết quả activation** nếu thử nghiệm hợp lệ.
- Không tự suy retention cũng tăng +6 pp.
- Cần đo retention riêng với cửa sổ đủ kỳ và CI phù hợp.
- Nếu retention không đổi hoặc giảm, xem liệu event có bị làm dễ đạt nhưng **không phản ánh giá trị**.
- Nếu giữ chân tăng, vẫn cần xem guardrails và ngoại suy qua kênh/nhóm khác.

Muốn ước lượng **mediated effect** của activation lên retention, cần phương pháp và assumptions riêng cho causal mediation; đơn giản so sánh retained giữa activated/not activated không đủ.

## 13. Data engineering: những lỗi làm activation rate sai

### 13.1. Duplicate event và identity stitching

Một user có thể mở cùng listing 5 lần. Event log có thể tạo 5 hàng, nhưng **activation chỉ là 1 user đạt ít nhất một event qualified** trong cửa sổ.

Nếu đăng nhập nhiều thiết bị hoặc identity được hợp nhất:

- Dùng identity resolution nhất quán, có dấu thời gian và quy tắc hợp lệ.
- Không gộp những user khác nhau vì trùng device.
- Không tính guest session và registered account hai lần nếu cùng người theo quy định và dữ liệu cho phép xác nhận.
- Tránh dùng dữ liệu định danh nhạy cảm không cần thiết.

**Chỉ số cần đếm là COUNT DISTINCT user_id theo cohort**, không phải COUNT event rows, đồng thời phải kiểm soát có user mới nhưng thiếu event pipeline.

### 13.2. Join explosion

Nếu user có 4 search events, 3 detail view và 2 contact events, JOIN trực tiếp ba bảng theo user_id trước khi tổng hợp có thể tạo **4×3×2=24 hàng**. Khi ấy:

- COUNT event bị nhân giả.
- Funnel có thể tăng không hợp lý.
- Một user được ghi nhận nhiều lần.

**Cách làm:** chuẩn hóa và chọn user cohort trước; tạo cờ **search_7d, qualified_7d, save_7d, contact_7d** bằng aggregate trên user riêng; sau đó JOIN các bảng **một hàng/user**.

### 13.3. Không phân biệt không có hành vi với mất tracking

**No event observed** không tương đương **true no event** nếu:

- SDK phiên bản cũ không gửi event.
- App bị crash trước khi gửi.
- Collector outage/timeout.
- Listing view từ web không được nối vào user đăng nhập ở mobile.

Cần dashboard data quality theo app_version, device, region, ngày. Không điền missing log thành không activation rồi tuyên bố một kênh kém hơn. Nếu thiếu dữ liệu có hệ thống, phải đánh giá bias, không chỉ tăng n.

### 13.4. Event bị đổi nghĩa qua release

Ví dụ hôm nay event qualified chỉ yêu cầu location match; tuần sau thêm budget match. Nếu trộn hai định nghĩa vào một đường xu hướng, sự thay đổi có thể phản ánh **schema version**, không phải sản phẩm cải thiện.

Nên có:

- event_schema_version.
- Effective date của rule.
- Metric version và changelog.
- Kế hoạch backfill nhất quán nếu hợp lệ, không dùng thông tin tương lai sai thời điểm.
- Kiểm tra regression của event count và các thuộc tính bắt buộc sau release.

### 13.5. Checklist kiểm thử instrumentation

| Case | Kỳ vọng |
| --- | --- |
| User mở chi tiết tin hợp lệ từ query đúng nhu cầu | Có qualified event với event_id, query_id, listing_id |
| Client prefetch detail nhưng user không xem | **Không** activation |
| Listing không còn available tại event time | **Không** activation |
| Kết quả không match budget/location theo contract | **Không** activation |
| User mở cùng tin 3 lần | Chỉ **1 user activated**, TTV dựa lần đầu |
| Event đúng vào signup+7 ngày | **Không** thuộc [0,7) |
| Event trước signup do sai timestamp | Không tính; đưa vào data-quality alert |
| User chưa đủ 7 ngày follow-up | Không coi “không activation final” |
| User đổi kênh sau signup | Dùng acquisition channel **đã chốt ở baseline** |
| Người dùng vai trò chủ đăng tin | Không đưa vào mẫu số new renter |
| Collector nhận event trễ | Theo event_at và watermark policy, ghi nhận backfill |
| Missing event ở một phiên bản app | Cảnh báo và kiểm tra bias, không đánh đồng 0 |

## 14. Phân tích bổ sung: số liệu có thể đánh lừa ở đâu?

### 14.1. Độ mạnh liên hệ không phải tiêu chí duy nhất

Nếu chọn **“gửi liên hệ trong 7d”**, metric sẽ có **142/700=20,29%** coverage. Nó gần outcome hơn nhưng bỏ qua nhiều user đã nhận lựa chọn có ích mà chưa cần liên hệ. Một event quá hiếm có thể tạo **precision dự báo cao** bằng cách chọn nhóm vốn rất engaged, nhưng kém cho mục tiêu **first value cho số đông**.

Ngược lại, **“có một kết quả search được render”** có **520/700=74,29%**, rất dễ tăng bằng cách trả mọi tin bất kể chất lượng. Nó có độ phủ cao nhưng có thể có false positives về giá trị.

**Qualified view 415/700=59,29%** là điểm cân bằng **đề xuất để kiểm thử**, chứ không được khẳng định tối ưu qua những con số giả định này.

### 14.2. Hiệu ứng supply và fairness của cơ hội

Nếu khu vực X có rất ít listing hợp lệ, user ở đó khó đạt qualified view dù thực sự cố gắng. Metric có thể **trừng phạt người dùng do thiếu nguồn cung**, không phải UX kém.

Nên phân tích:

- **Eligible supply coverage** theo khu vực và ngân sách.
- Tỷ lệ có ít nhất một kết quả phù hợp cho user có query.
- Latency và lỗi loading trước khi người dùng có cơ hội xem.
- Activation rate **trên toàn bộ user** và chỉ số **opportunity rate** bổ sung, không thay mẫu số activation chính hậu nghiệm.
- Có cần roadmap bổ sung nguồn cung thay vì chỉ tối ưu giao diện?

Không dùng đặc tính nhạy cảm để cá nhân hóa hoặc phân loại khi không có cơ sở pháp lý/đạo đức phù hợp. Đối với fairness audit, thực hiện theo chính sách và mức tối thiểu cần thiết.

### 14.3. User có nhiều mission

Một user có thể vừa tìm thuê vừa đăng tin. Cần quyết định:

- Phân nhóm **theo mission tại thời điểm signup** hay theo hành động đầu tiên?
- Có thể có **multi-role activation metrics** tách riêng không?
- Một user có thể đổi mission trong quá trình sử dụng; cần phiên bản cohort/role theo thời gian.

**Không chọn mission theo hành vi xuất hiện sau treatment** khi mục tiêu là so sánh A/B theo vai trò baseline. Điều đó có thể thay analysis population và gây selection.

### 14.4. Seasonality và hành vi mua có chu kỳ

Nhu cầu tìm thuê không nhất thiết lặp lại hằng tuần. Một người tìm được chỗ thuê thành công có thể **không quay lại ngày 14–20**, dù sản phẩm đã tạo giá trị rất lớn.

Vì vậy:

- **Retention** phải được định nghĩa theo **chu kỳ tự nhiên của nhu cầu**.
- Có thể theo dõi **successful outcome, completed booking, verified contact quality hoặc referral** song song.
- Đừng thiết kế chiến dịch khiến user phải mở lại app vô ích chỉ để tăng retention.
- Xem recurring usage theo loại dịch vụ; với sản phẩm **episodic**, retention thông thường là proxy có thể sai.

Nếu một user giải quyết xong nhu cầu và rời đi, có thể đó là thành công. KPI phải phản ánh **giá trị thực**, không biến việc “giữ họ trong app” thành mục tiêu bất chấp lợi ích.

## 15. Từ định nghĩa tới quyết định hành động

Một analyst có thể lập bảng giả thuyết hành động:

| Vấn đề chẩn đoán | Dấu hiệu | Can thiệp đáng thử | Kết quả cần theo dõi |
| --- | --- | --- | --- |
| User chưa nêu nhu cầu | Search rate thấp | Hướng dẫn chọn khu vực/ngân sách ngắn gọn | Search/user và activation/user |
| Có tìm kiếm nhưng thiếu tin phù hợp | Search cao, qualified thấp | Cải thiện supply/ranking/match | Qualified view, user feedback |
| Có tin phù hợp nhưng lỗi tải | View error/latency cao | Sửa page load/tracking | Qualified view hợp lệ, latency |
| Đã qualified nhưng khó liên hệ | Contact thấp, báo cáo lỗi cao | Làm rõ thông tin liên hệ, giảm friction | Contact quality, complaints |
| Activation tăng nhưng outcome không tốt | Retention/outcome không tăng, reports tăng | Audit event validity, loại auto-view | Value survey, downstream outcomes |
| Số liệu khác nhiều giữa channels | Chênh lệch baseline | Phân tích intent, mix, supply | Cohort/segment-mix và interaction |

**Điều kiện hành động:** Chỉ thử giải pháp có khả năng tạo **giá trị thật**, đo bằng chỉ số chính và guardrails. Không đưa ra yêu cầu “cần tăng activation bằng mọi giá” từ bảng phân tích đơn lẻ.

## 16. Thực hành Python: tạo cohort theo user và timestamp

Các ví dụ Python dùng **pandas, NumPy**; phần minh họa CI dùng **math**, biểu đồ tùy chọn dùng **Matplotlib**. Dữ liệu được tạo **ngay trong code**, không tải file ngoài. Đoạn mã xây dữ liệu đã được **cố ý tạo theo thứ tự mốc lồng nhau**; các con số không phải dữ liệu hành vi thật.

### 16.1. Tạo 700 user với thời điểm sự kiện

Giả định để tái lập:

- 400 user organic và 300 user paid, signup rải đều 01–07/10/2026.
- Mỗi user có tối đa một timestamp đại diện cho mỗi milestone trong bảng tổng hợp.
- Search event phát sinh ngày signup (ngày 0) nếu có.
- Qualified view phát sinh **ngày +1 đến +4** nếu có.
- Save ở **ngày +5**, contact **ngày +6** nếu có. Ở ví dụ này contact luôn thuộc tập đã save; trong sản phẩm thật không cần thế.
- Retained event đại diện một phiên hợp lệ ở **ngày +15** nếu có.
- Phân nhóm retention được thiết kế để khớp đúng bảng đã cho, **không phải thuật toán mô phỏng nhân quả**.

~~~python
import numpy as np
import pandas as pd

SPECS = [
    # channel, eligible, searched, qualified, saved,
    # contacted, retained_if_qualified, retained_if_not_qualified
    ("organic", 400, 280, 220, 100, 70, 99, 31),
    ("paid",    300, 240, 195,  78, 72, 107, 28),
]

rows = []
first_day = pd.Timestamp("2026-10-01", tz="UTC")

for (channel, n, n_search, n_qualified, n_save,
     n_contact, retained_q, retained_not_q) in SPECS:

    assert 0 <= n_contact <= n_save <= n_qualified <= n_search <= n
    assert 0 <= retained_q <= n_qualified
    assert 0 <= retained_not_q <= n - n_qualified

    for i in range(n):
        signup = first_day + pd.Timedelta(days=i % 7)
        has_qualified = i < n_qualified
        has_retention = (
            (has_qualified and i < retained_q) or
            (not has_qualified and (i - n_qualified) < retained_not_q)
        )

        # Các timestamp sau đều đã hợp lệ theo event contract GIẢ ĐỊNH.
        rows.append({
            "user_id": f"{channel}_{i:04d}",
            "channel": channel,
            "signup_at": signup,
            "search_at": (
                signup if i < n_search else pd.NaT
            ),
            "qualified_view_at": (
                signup + pd.Timedelta(days=1 + i % 4)
                if has_qualified else pd.NaT
            ),
            "save_at": (
                signup + pd.Timedelta(days=5)
                if i < n_save else pd.NaT
            ),
            "contact_at": (
                signup + pd.Timedelta(days=6)
                if i < n_contact else pd.NaT
            ),
            "return_visit_at": (
                signup + pd.Timedelta(days=15)
                if has_retention else pd.NaT
            ),
        })

users = pd.DataFrame(rows)
DATE_COLS = [
    "signup_at", "search_at", "qualified_view_at",
    "save_at", "contact_at", "return_visit_at",
]
for column in DATE_COLS:
    users[column] = pd.to_datetime(users[column], utc=True)

assert len(users) == 700
assert users["user_id"].is_unique
assert users["user_id"].notna().all()
assert users["signup_at"].notna().all()
assert users["channel"].isin(["organic", "paid"]).all()
print(users.head(8).to_string(index=False))
~~~

**Dùng trong hệ thống thật:** Hãy tạo bảng cohort từ **assignment/registration source of truth**, làm sạch event, kiểm tra event time + listing snapshot, rồi aggregate **first qualified event per user**. Không sinh event giả để lấp khoảng trống của hệ thống thật.

### 16.2. Kiểm tra cửa sổ đủ kỳ và các cờ

~~~python
AS_OF = pd.Timestamp("2026-11-15", tz="UTC")
assert (AS_OF >= users["signup_at"] + pd.Timedelta(days=21)).all()

def event_in_window(frame, event_col, start_day, end_day):
    event_time = frame[event_col]
    start = frame["signup_at"] + pd.Timedelta(days=start_day)
    end = frame["signup_at"] + pd.Timedelta(days=end_day)
    return (
        event_time.notna()
        & event_time.ge(start)
        & event_time.lt(end)
    )

users["searched_7d"] = event_in_window(
    users, "search_at", 0, 7
)
users["activated_7d"] = event_in_window(
    users, "qualified_view_at", 0, 7
)
users["saved_7d"] = event_in_window(
    users, "save_at", 0, 7
)
users["contacted_7d"] = event_in_window(
    users, "contact_at", 0, 7
)
users["retained_14_20"] = event_in_window(
    users, "return_visit_at", 14, 21
)

users["ttv_days"] = (
    users["qualified_view_at"] - users["signup_at"]
).dt.total_seconds() / 86400.0
users.loc[~users["activated_7d"], "ttv_days"] = np.nan

assert users["activated_7d"].sum() == 415
assert users["searched_7d"].sum() == 520
assert users["saved_7d"].sum() == 178
assert users["contacted_7d"].sum() == 142
assert users["retained_14_20"].sum() == 265

# Các cờ được tạo lồng nhau TRONG BỘ GIẢ ĐỊNH này.
assert (~users["activated_7d"] | users["searched_7d"]).all()
assert (~users["saved_7d"] | users["activated_7d"]).all()
assert (~users["contacted_7d"] | users["saved_7d"]).all()
assert users.loc[users["activated_7d"], "ttv_days"].between(1, 4).all()
~~~

**Điều kiện trưởng thành:** Cửa sổ retention kết thúc trước AS_OF cho cả cohort. Nếu code phân tích trong ngày 10/10 mà vẫn cố tính retained ngày 14–20, assertion sẽ không đạt; đó là **bảo vệ đúng** chứ không phải lỗi phiền phức.

### 16.3. Tính scorecard theo kênh

~~~python
summary = (
    users.groupby("channel", sort=True)
    .agg(
        new_users=("user_id", "nunique"),
        searched=("searched_7d", "sum"),
        activated=("activated_7d", "sum"),
        saved=("saved_7d", "sum"),
        contacted=("contacted_7d", "sum"),
        retained=("retained_14_20", "sum"),
    )
)

for numerator in [
    "searched", "activated", "saved", "contacted", "retained"
]:
    summary[numerator + "_per_user"] = (
        summary[numerator] / summary["new_users"]
    )

print(summary.round(5).to_string())
print("Totals:\n", summary[[
    "new_users", "searched", "activated", "saved",
    "contacted", "retained"
]].sum())

assert summary.loc["organic", "new_users"] == 400
assert summary.loc["paid", "new_users"] == 300
assert summary.loc["organic", "activated"] == 220
assert summary.loc["paid", "activated"] == 195
assert summary.loc["organic", "retained"] == 130
assert summary.loc["paid", "retained"] == 135
assert np.isclose(
    summary.loc["organic", "activated_per_user"], 0.55
)
assert np.isclose(
    summary.loc["paid", "activated_per_user"], 0.65
)
~~~

### 16.4. Tổng toàn cohort — không lấy trung bình tỷ lệ kênh

~~~python
total_users = len(users)
total_search = int(users["searched_7d"].sum())
total_activation = int(users["activated_7d"].sum())
total_save = int(users["saved_7d"].sum())
total_contact = int(users["contacted_7d"].sum())
total_retained = int(users["retained_14_20"].sum())

activation_rate = total_activation / total_users
search_rate = total_search / total_users
save_rate = total_save / total_users
contact_rate = total_contact / total_users
retained_rate = total_retained / total_users

print({
    "eligible_users": total_users,
    "search_users": total_search,
    "qualified_view_users": total_activation,
    "activation_rate": activation_rate,
    "save_users": total_save,
    "contact_users": total_contact,
    "retained_users": total_retained,
    "retained_rate": retained_rate,
})

assert total_users == 700
assert total_search == 520
assert total_activation == 415
assert total_save == 178
assert total_contact == 142
assert total_retained == 265
assert np.isclose(activation_rate, 415 / 700)
assert np.isclose(search_rate, 520 / 700)
assert np.isclose(save_rate, 178 / 700)
assert np.isclose(contact_rate, 142 / 700)
assert np.isclose(retained_rate, 265 / 700)

incorrect_unweighted_average = (0.55 + 0.65) / 2
assert not np.isclose(
    activation_rate, incorrect_unweighted_average
)
~~~

**Lý do:** Sample sizes theo channel không bằng nhau. Phương pháp tổng hợp **counts trước, ratio sau** giữ đúng mẫu số người dùng, không phải mean của các rate tùy ý.

## 17. Thực hành Python: retention association, CI và TTV

### 17.1. Bảng activation × retained

~~~python
ret_table = pd.crosstab(
    users["activated_7d"], users["retained_14_20"]
)
ret_table = ret_table.reindex(
    index=[False, True],
    columns=[False, True],
    fill_value=0,
)
print(ret_table)

# Hàng False: not activated; True: activated.
assert ret_table.loc[False, False] == 226
assert ret_table.loc[False, True] == 59
assert ret_table.loc[True, False] == 209
assert ret_table.loc[True, True] == 206

ret_if_activated = (
    ret_table.loc[True, True] / ret_table.loc[True].sum()
)
ret_if_not_activated = (
    ret_table.loc[False, True] / ret_table.loc[False].sum()
)
association_pp = 100 * (
    ret_if_activated - ret_if_not_activated
)
association_rr = ret_if_activated / ret_if_not_activated

print("Retained if activated:", ret_if_activated)
print("Retained if not activated:", ret_if_not_activated)
print("Descriptive difference, pp:", association_pp)
print("Descriptive risk ratio:", association_rr)

assert np.isclose(ret_if_activated, 206 / 415)
assert np.isclose(ret_if_not_activated, 59 / 285)
assert np.isclose(association_pp, 28.93679983090256)
assert np.isclose(association_rr, 2.39779456810292)
~~~

**Đọc bảng:** False/True là nhãn **observed activation trong tuần đầu**, không phải assignment do randomization. Vì vậy **28,94 pp** là **descriptive association**. Không viết “tăng activation sẽ gây +28,94 pp retention” và không báo đây là A/B treatment effect.

### 17.2. Kiểm tra theo baseline channel

~~~python
by_channel = (
    users.groupby(["channel", "activated_7d"])
    .agg(
        users=("user_id", "nunique"),
        retained=("retained_14_20", "sum"),
    )
)
by_channel["retention_rate"] = (
    by_channel["retained"] / by_channel["users"]
)
print(by_channel)

assert by_channel.loc[("organic", True), "users"] == 220
assert by_channel.loc[("organic", True), "retained"] == 99
assert by_channel.loc[("organic", False), "users"] == 180
assert by_channel.loc[("organic", False), "retained"] == 31
assert by_channel.loc[("paid", True), "users"] == 195
assert by_channel.loc[("paid", True), "retained"] == 107
assert by_channel.loc[("paid", False), "users"] == 105
assert by_channel.loc[("paid", False), "retained"] == 28
~~~

Liên hệ vẫn thuận chiều trong từng kênh, nhưng **không có bằng chứng ngẫu nhiên hóa activation**. Các yếu tố intent, supply, thiết bị, khu vực hoặc mức cấp bách chưa quan sát vẫn có thể gây nhiễu.

### 17.3. Wilson interval cho activation rate

~~~python
from math import sqrt
from statistics import NormalDist

Z95 = NormalDist().inv_cdf(0.975)

def wilson_interval(x, n, z=Z95):
    """Wilson CI 95% khi các user Bernoulli độc lập phù hợp."""
    if n <= 0 or x < 0 or x > n:
        raise ValueError("Yêu cầu 0 <= x <= n và n > 0")
    p = x / n
    z2 = z ** 2
    den = 1 + z2 / n
    center = (p + z2 / (2 * n)) / den
    radius = z / den * sqrt(
        p * (1 - p) / n + z2 / (4 * n * n)
    )
    return center - radius, center + radius

ci_all = wilson_interval(415, 700)
ci_org = wilson_interval(220, 400)
ci_paid = wilson_interval(195, 300)

print("All:", ci_all)
print("Organic:", ci_org)
print("Paid:", ci_paid)

assert np.allclose(
    ci_all, (0.5560507762834986, 0.6286499093195043)
)
assert np.allclose(
    ci_org, (0.5010009985806122, 0.5980477719859582)
)
assert np.allclose(
    ci_paid, (0.5944391111549903, 0.7017679974776458)
)
~~~

**Giới hạn:** CI phản ánh bất định thống kê theo giả định nhị thức/độc lập. Nó không xử lý missing events, assignment không hợp lệ hoặc confounding khi so channel. Nếu users được randomize theo **store** hoặc phụ thuộc trong household, cần cluster/design-based inference.

### 17.4. Time to first value: tránh chỉ báo median có điều kiện

~~~python
activated = users.loc[users["activated_7d"]].copy()
ttv_summary = activated["ttv_days"].describe(
    percentiles=[0.25, 0.5, 0.75, 0.9]
)

print("Activated users:", len(activated))
print("Activation coverage:", activation_rate)
print("TTV within activated:\n", ttv_summary)

median_ttv_activated = activated["ttv_days"].median()
fraction_activated_by_1d = (
    (users["ttv_days"] < 1).sum() / len(users)
)
fraction_activated_by_3d = (
    (users["ttv_days"] < 3).sum() / len(users)
)
fraction_activated_by_7d = activation_rate

print({
    "median_ttv_activated_days": median_ttv_activated,
    "activated_before_1_elapsed_day": fraction_activated_by_1d,
    "activated_before_3_elapsed_days": fraction_activated_by_3d,
    "activated_before_7_elapsed_days": fraction_activated_by_7d,
})

assert len(activated) == 415
assert np.isclose(median_ttv_activated, 2.0)
assert np.isclose(fraction_activated_by_1d, 0.0)
assert np.isclose(fraction_activated_by_7d, 415 / 700)
~~~

**Thang thời gian trong ví dụ:** TTV được làm giả thành ngày nguyên, qualified view phát sinh sau 1–4 ngày. 0% “trước 1 elapsed day” là do cách tạo mẫu; không phải một thực tế vận hành cần chấp nhận. **Median 2 ngày** chỉ áp dụng **415 người đã activation**, không đại diện cho 285 người chưa có first value.

### 17.5. Biểu đồ funnel và TTV theo kênh

~~~python
import matplotlib.pyplot as plt

stages = ["Đăng ký", "Search", "Qualified view", "Lưu", "Liên hệ"]
counts = [700, 520, 415, 178, 142]

fig, ax = plt.subplots(figsize=(9, 4))
bars = ax.barh(stages[::-1], counts[::-1])
ax.set_xlim(0, 760)
ax.set_xlabel("Số user duy nhất trong cohort 700 người")
ax.set_title("Funnel mốc 7 ngày — dữ liệu giả định")
for bar, count in zip(bars, counts[::-1]):
    ax.text(
        bar.get_width() + 8,
        bar.get_y() + bar.get_height()/2,
        f"{count} / 700",
        va="center",
    )
fig.tight_layout()
plt.show()

channel_rates = summary["activated_per_user"]
fig, ax = plt.subplots(figsize=(8, 3))
ax.bar(channel_rates.index, 100 * channel_rates.values)
ax.set_ylim(0, 100)
ax.set_ylabel("Activation 7d, % trên user đăng ký")
ax.set_title("Organic (n=400) so với Paid (n=300)")
fig.tight_layout()
plt.show()
~~~

**Đọc hình đúng:** Mỗi thanh funnel trong ví dụ dùng **số user duy nhất** và cùng denominator 700 để so coverage. Không được lấy các thanh làm **số lượt hành vi** rồi cộng lại. Nếu muốn nêu tỷ lệ chuyển tiếp giữa từng bước, ghi riêng denominator của bước trước và điều kiện các mốc được lồng nhau.

### 17.6. Kiểm tra dedup nếu event lặp

~~~python
# Ví dụ một event log giả tạo từ first qualified event:
event_log = (
    users.loc[users["activated_7d"],
              ["user_id", "qualified_view_at"]]
    .rename(columns={"qualified_view_at": "event_at"})
    .copy()
)
event_log["event_name"] = "qualified_listing_detail_view"

# Một số hàng lặp do retry; trong production cần event_id.
retry_rows = event_log.head(5).copy()
event_log_with_retries = pd.concat(
    [event_log, retry_rows], ignore_index=True
)

assert len(event_log) == 415
assert len(event_log_with_retries) == 420

first_value_by_user = (
    event_log_with_retries.groupby("user_id")["event_at"]
    .min()
)
assert first_value_by_user.size == 415
assert first_value_by_user.notna().all()
~~~

**Trong sản phẩm thật**, event_id idempotency, retries, timezone và các trường hợp nhiều thiết bị phải được kiểm tra. Đếm **420 dòng log** thay vì **415 user** sẽ khiến activation rate bị thổi phồng.

## 18. Thực hành R: tái lập cohort, activation và retention

Mã dưới dùng **base R** và tạo cùng bộ dữ liệu giả định **700 user**. Để bài dễ kiểm tra bằng mắt, R sử dụng **Date** theo số ngày nguyên; trong pipeline production có event theo giờ/phút, hãy dùng timestamp đầy đủ, timezone và cùng metric contract với Python.

### 18.1. Tạo bảng user-level

~~~r
make_users <- function(
    channel, n, n_search, n_qualified, n_save,
    n_contact, retained_q, retained_not_q) {

  stopifnot(
    n_contact <= n_save,
    n_save <= n_qualified,
    n_qualified <= n_search,
    n_search <= n,
    retained_q <= n_qualified,
    retained_not_q <= n - n_qualified
  )

  i <- seq.int(0, n - 1L)
  signup <- as.Date("2026-10-01") + i %% 7L
  activated <- i < n_qualified
  retained <- (
    (activated & i < retained_q) |
    (!activated & (i - n_qualified) < retained_not_q)
  )

  # Tạo Date event hoặc NA theo quy tắc giả định.
  make_event_date <- function(hit, offset_days) {
    result <- as.Date(
      rep(NA_real_, n), origin = "1970-01-01"
    )
    result[hit] <- signup[hit] + offset_days[hit]
    result
  }

  data.frame(
    user_id = sprintf("%s_%04d", channel, i),
    channel = rep(channel, n),
    signup_at = signup,
    search_at = make_event_date(
      i < n_search, rep(0, n)
    ),
    qualified_view_at = make_event_date(
      activated, 1L + i %% 4L
    ),
    save_at = make_event_date(
      i < n_save, rep(5L, n)
    ),
    contact_at = make_event_date(
      i < n_contact, rep(6L, n)
    ),
    return_visit_at = make_event_date(
      retained, rep(15L, n)
    ),
    stringsAsFactors = FALSE
  )
}

organic <- make_users(
  "organic", 400, 280, 220, 100, 70, 99, 31
)
paid <- make_users(
  "paid", 300, 240, 195, 78, 72, 107, 28
)
users <- rbind(organic, paid)

stopifnot(
  nrow(users) == 700L,
  !anyDuplicated(users$user_id),
  !anyNA(users$signup_at),
  all(as.Date("2026-11-15") >= users$signup_at + 21)
)
print(head(users, 8))
~~~

**Lưu ý:** Các ngày event dùng để tái hiện bảng ví dụ, không có tác dụng xác thực sự kiện qualified ở listing snapshot thật. Trong thực tế, event validity được kiểm tra **trước** bước tổng hợp một hàng/user.

### 18.2. Các cờ theo cửa sổ

~~~r
in_window <- function(event_date, signup, start_day, end_day) {
  !is.na(event_date) &
    event_date >= signup + start_day &
    event_date < signup + end_day
}

users$searched_7d <- in_window(
  users$search_at, users$signup_at, 0, 7
)
users$activated_7d <- in_window(
  users$qualified_view_at, users$signup_at, 0, 7
)
users$saved_7d <- in_window(
  users$save_at, users$signup_at, 0, 7
)
users$contacted_7d <- in_window(
  users$contact_at, users$signup_at, 0, 7
)
users$retained_14_20 <- in_window(
  users$return_visit_at, users$signup_at, 14, 21
)

users$ttv_days <- as.numeric(
  users$qualified_view_at - users$signup_at
)
users$ttv_days[!users$activated_7d] <- NA_real_

stopifnot(
  sum(users$searched_7d) == 520L,
  sum(users$activated_7d) == 415L,
  sum(users$saved_7d) == 178L,
  sum(users$contacted_7d) == 142L,
  sum(users$retained_14_20) == 265L,
  all(!users$contacted_7d | users$saved_7d),
  all(!users$saved_7d | users$activated_7d)
)
~~~

### 18.3. Scorecard, retention association và TTV

~~~r
users$one <- 1L

summary <- aggregate(
  cbind(
    one, searched_7d, activated_7d,
    saved_7d, contacted_7d, retained_14_20
  ) ~ channel,
  data = users,
  FUN = sum
)

summary$activation_rate <- summary$activated_7d / summary$one
summary$retention_rate <- summary$retained_14_20 / summary$one
print(summary)

stopifnot(
  summary$one[summary$channel == "organic"] == 400L,
  summary$one[summary$channel == "paid"] == 300L,
  summary$activated_7d[summary$channel == "organic"] == 220L,
  summary$activated_7d[summary$channel == "paid"] == 195L,
  summary$retained_14_20[summary$channel == "organic"] == 130L,
  summary$retained_14_20[summary$channel == "paid"] == 135L
)

activation_rate <- sum(users$activated_7d) / nrow(users)
ret_table <- table(users$activated_7d, users$retained_14_20)
print(ret_table)

ret_activated <- ret_table["TRUE", "TRUE"] /
  sum(ret_table["TRUE", ])
ret_not_activated <- ret_table["FALSE", "TRUE"] /
  sum(ret_table["FALSE", ])

association_pp <- 100 * (ret_activated - ret_not_activated)
association_rr <- ret_activated / ret_not_activated
ttv_median <- median(users$ttv_days, na.rm = TRUE)

print(c(
  activation_rate = activation_rate,
  ret_if_activated = ret_activated,
  ret_if_not_activated = ret_not_activated,
  descriptive_diff_pp = association_pp,
  descriptive_rr = association_rr,
  median_ttv_activated_days = ttv_median
))

stopifnot(
  isTRUE(all.equal(activation_rate, 415 / 700)),
  ret_table["TRUE", "TRUE"] == 206L,
  ret_table["FALSE", "TRUE"] == 59L,
  abs(association_pp - 28.93679983090256) < 1e-8,
  abs(ttv_median - 2) < 1e-12
)
~~~

**Diễn giải:** Chúng ta thấy *association* giữa activated và retained trong dữ liệu dạy học. **Bảng R không có phân bổ ngẫu nhiên theo activation**; một risk ratio khoảng 2,40 không phải causal risk ratio.

### 18.4. Wilson CI và biểu đồ bằng base R

~~~r
wilson <- function(x, n, z = qnorm(0.975)) {
  stopifnot(n > 0, x >= 0, x <= n)
  p <- x / n
  z2 <- z^2
  den <- 1 + z2 / n
  center <- (p + z2 / (2 * n)) / den
  radius <- (
    z * sqrt(p * (1 - p) / n + z2 / (4 * n^2))
  ) / den
  c(low = center - radius, high = center + radius)
}

ci_total <- wilson(415, 700)
ci_organic <- wilson(220, 400)
ci_paid <- wilson(195, 300)

print(ci_total)
print(ci_organic)
print(ci_paid)

stopifnot(
  abs(ci_total[["low"]] - 0.5560507763) < 1e-8,
  abs(ci_total[["high"]] - 0.6286499093) < 1e-8
)

rates <- c(220 / 400, 195 / 300)
lower <- c(ci_organic["low"], ci_paid["low"])
upper <- c(ci_organic["high"], ci_paid["high"])
y <- c(2, 1)

plot(
  x = rates,
  y = y,
  xlim = c(0.40, 0.80),
  ylim = c(0.5, 2.5),
  yaxt = "n",
  ylab = "",
  xlab = "Activation 7d trên user mới",
  main = "Qualified view - Wilson CI 95%",
  pch = 19
)
axis(
  side = 2, at = y,
  labels = c("Organic: 220/400", "Paid: 195/300"),
  las = 1
)
segments(lower, y, upper, y)
~~~

**Bảo toàn mẫu số:** Marker là tỷ lệ **x/n** và whisker là Wilson CI cho tỷ lệ khi giả định độc lập phù hợp. Không vẽ CI theo **số search events** rồi ghi nhãn “user activation”.

### 18.5. Một bài kiểm tra riêng cho timestamp biên

~~~r
signup <- as.Date("2026-10-01")
event_day6 <- as.Date("2026-10-07")
event_day7 <- as.Date("2026-10-08")

stopifnot(
  in_window(event_day6, signup, 0, 7),
  !in_window(event_day7, signup, 0, 7)
)
~~~

Event xảy ra đúng **signup + 7 ngày** là **ngoài** cửa sổ \([0,7)\). R dùng Date trong ví dụ; với dữ liệu thực theo giây, dùng timestamp đầy đủ, không cắt giờ trước rồi làm lệch event sát mốc.

## 19. Kiểm chứng hành vi activation bằng thử nghiệm và dữ liệu thực

### 19.1. Một quy trình triển khai đo lường theo giai đoạn

**Giai đoạn 1 — Discover:**

- Xác nhận nhóm người dùng và mục tiêu có nhu cầu rõ.
- Liệt kê hành trình/cản trở từ signup tới first value.
- Ghi lại các ứng viên event theo tiêu chí đã thống nhất.

**Giai đoạn 2 — Instrument:**

- Version hóa event contract.
- Kiểm tra client/server event generation và trường bắt buộc.
- Thiết lập log idempotency, tracking health, late event policy.
- Không để một người dùng có nhiều lượt view làm mẫu số user bị nhân đôi.

**Giai đoạn 3 — Validate:**

- Kiểm toán tính đúng/sai của qualified event với dữ liệu định tính/label.
- Xác minh hoạt động theo kênh, thiết bị, khu vực và cohort.
- So với downstream outcomes nằm **sau** activation window.
- Báo precision/recall và các trường hợp phản chứng.

**Giai đoạn 4 — Experiment:**

- Chọn can thiệp thực sự giúp user nhận first value.
- Randomize trước khi event, chốt ITT population.
- Đo activation cùng retention và guardrails, không chỉ đo event count.
- Dự báo sample size, MDE và stopping rule từ trước.

**Giai đoạn 5 — Operationalize:**

- Dashboard cohort mature/non-mature tách rõ.
- Theo dõi schema/version, chất lượng nguồn cung, drift.
- Định kỳ kiểm tra xem first-value event còn phù hợp khi sản phẩm thay đổi không.

### 19.2. Khi nào cần đổi sự kiện first value?

Không nên đổi metric chỉ vì kết quả một tuần thấp. Nhưng nên đánh giá lại nếu:

- Người dùng xác nhận event không phản ánh việc họ tìm thấy lựa chọn hữu ích.
- Event quá dễ bị auto-trigger, false positive tăng.
- Các phân khúc có cơ hội đạt event chênh do tracking hoặc supply, không phản ánh value.
- Người dùng ngày càng hoàn thành mục tiêu qua một hành trình khác.
- Product redesign khiến event mất ý nghĩa, trong khi downstream outcome/qualitative evidence không còn gắn với nó.

Nếu thay đổi, nên tạo **metric version**, có giai đoạn đo song song hai định nghĩa nếu khả thi, chú thích **điểm gãy** trong time series và tránh backfill bằng các điều kiện biết từ tương lai.

### 19.3. Quyết định go/no-go cần nhiều hơn activation

Nếu thử nghiệm làm activation tăng từ 59% lên 65%, câu hỏi tiếp theo là:

- Khoảng tin cậy của **B−A trên tất cả randomized users** bao nhiêu?
- Có **SRM, tracking loss** hoặc khác biệt cơ hội exposure giữa các arm không?
- Qualified event có giữ nguyên **độ tin cậy về giá trị** khi tăng?
- **Contacts chất lượng, phản hồi, lịch hẹn, retention meaningful, reports, latency** thay đổi ra sao?
- Sản phẩm có thể duy trì nguồn cung và chất lượng khi mở rộng sang nhóm người dùng khác không?
- Hiệu quả có lớn hơn **chi phí kỹ thuật, vận hành, hỗ trợ và rủi ro** không?

Không thể suy tất cả từ một đường funnel hoặc một p-value riêng của activation.

## 20. Mẫu báo cáo kết quả cho nhà quản lý

> **Giả thuyết first value:** Người dùng mới đi tìm chỗ thuê bắt đầu nhận được giá trị khi **chủ động mở ít nhất một tin còn khả dụng và đúng tiêu chí họ đã khai báo**. Đây là **event proxy đang được kiểm chứng**, không phải định nghĩa cuối cùng của sự hài lòng.
>
> **Cohort và cửa sổ:** 700 user mới đủ điều kiện đăng ký 01–07/10/2026; activation trong \([signup,signup+7d)\); retained meaningful trong ngày 14–20. Đã giả định có đầy đủ thời gian theo dõi và không có missing log.
>
> **Activation:** **415/700=59,29%** (Wilson CI 95% xấp xỉ **[55,61%;62,86%]**); organic **220/400=55,00%**, paid **195/300=65,00%**. Chênh lệch giữa kênh chỉ mang tính mô tả, **không phải hiệu ứng nhân quả của kênh**.
>
> **Funnel:** search **520/700=74,29%**; lưu tin **178/700=25,43%**; liên hệ **142/700=20,29%**. Trong dữ liệu sinh mẫu, median TTV **2 ngày trong 415 người activated**.
>
> **Downstream association:** Retained ngày 14–20 là **206/415=49,64%** ở nhóm activated và **59/285=20,70%** ở nhóm chưa activated; chênh mô tả **+28,94 pp**. **Không diễn giải là activation gây tăng retention**.
>
> **Rủi ro:** Cần audit event validity, đảm bảo listing match/availability tại event time, kiểm tra nguồn cung theo khu vực, late events, thiết bị và users không đủ thời gian theo dõi. Retention có thể là proxy chưa tốt nếu nhu cầu tìm thuê vốn không lặp thường xuyên.
>
> **Đề xuất:** Duy trì qualified view như một **ứng viên first-value metric**, thu thập bằng chứng giá trị từ người dùng, đo chất lượng event và thiết kế thử nghiệm cải thiện matching/onboarding trên user đủ điều kiện với retention, contact quality và guardrails đi kèm.

**Không viết:** “Tăng qualified view thêm 10 pp sẽ làm retention tăng \(10/28,94\) lần” hoặc suy hiệu ứng nhân quả từ bảng đã/chưa activated. Sự liên hệ quan sát còn chịu ảnh hưởng bởi intent, supply và nhiều biến khác.

## 21. Lỗi thường gặp

| Sai lầm | Vì sao không ổn | Cách xử lý |
| --- | --- | --- |
| Chọn signup làm activation vì dễ đo | Chưa có bằng chứng nhận giá trị. | Đi từ JTBD và mốc first meaningful use. |
| Chọn app_open lần thứ 20 | Quá muộn, gần retention và dễ tạo vòng lặp định nghĩa. | Chọn event xảy ra sớm, gắn với giá trị độc lập. |
| Đếm mọi result render | Hệ thống có thể auto-render; kết quả không phù hợp. | Đòi hỏi chủ động mở tin hợp lệ, match query. |
| Lấy contact/booking làm first value bắt buộc | Có thể quá muộn, có thể phụ thuộc phía cung và loại user nhận giá trị khác. | Dùng milestone sâu hơn, không mặc định là activation đầu. |
| COUNT event rows thay DISTINCT user | Một user có nhiều views và retry. | Dedup event_id và count distinct theo cohort. |
| Lọc người có query trước khi tính activation | Mẫu số thay đổi theo hành vi sau signup. | ITT-style eligible users nếu đó là estimand chính. |
| Gộp user tìm thuê và chủ đăng tin | Hai mission có giá trị và cơ hội khác nhau. | Phân vai trò/cohort và hợp đồng metric riêng. |
| Dùng status listing **hôm nay** cho event tháng trước | Look-ahead, thay đổi sự kiện quá khứ. | Lấy snapshot đúng event time. |
| Tính user chưa đủ 7 ngày thành nonactivated | Right censoring. | Mature cohort hoặc survival method phù hợp. |
| Dùng event có thể xảy ra sau retention window làm activation | Temporal leakage/immortal-time bias. | Chốt cửa sổ exposure trước outcome; phương pháp causal riêng. |
| “Activated giữ chân hơn 29 pp ⇒ activation gây +29 pp” | Confounding/selection, không randomize activation. | Báo association; thử nghiệm một intervention. |
| Mean organic & paid không trọng số | 400 và 300 user không bằng nhau. | Ratio totals \(415/700\). |
| Tăng số click bằng pop-up để đạt target | Goodhart/gaming, giá trị thật có thể giảm. | Guardrails, value survey, valid event contract. |
| Chỉ đo retention weekly cho sản phẩm episodic | Người giải quyết nhu cầu có thể không quay lại. | Theo dõi outcome thực, không ép user dùng lại vô ích. |
| Bỏ 0 event vì app_version không log | Nhầm missing tracking với không có hành vi. | Data health, phân tích missing, backfill có cơ sở. |
| Chọn event tương quan retention cao nhất từ 50 ứng viên | Multiple comparisons, overfitting và reverse causality. | Nghiên cứu giá trị trước, validation out-of-sample. |
| Dùng một KPI cho mọi khu vực/nguồn cung | Cơ hội trải nghiệm value không đồng đều. | Phân tích supply coverage và within-segment. |
| Đổi định nghĩa event giữa các release mà không version | Trend gãy giả tạo, không so được cohort. | Event schema + metric version + changelog. |
| Dùng regression có activation làm biến kiểm soát ITT | Activation là biến sau treatment, có thể gây bias. | Giữ ITT primary, mediation cần phương pháp riêng. |

## 22. Checklist trước khi chọn activation metric

### 22.1. Về giá trị và người dùng

- [ ] Có mô tả rõ **vai trò, nhu cầu và giá trị người dùng** bằng ngôn ngữ không phụ thuộc tên nút bấm.
- [ ] Event liên quan đến **giá trị đã được trải nghiệm bước đầu**, không chỉ hệ thống tải thành công hay người dùng đăng ký.
- [ ] Event có thể xảy ra **đủ sớm** để hỗ trợ onboarding và phân tích TTV.
- [ ] Có cách **xác minh qua người dùng/label/outcome độc lập**; biết false positives/negatives có thể trông như thế nào.
- [ ] Các vai trò/mission khác nhau không bị gộp vào một mẫu số không rõ nghĩa.

### 22.2. Về định nghĩa đo lường

- [ ] Có **unit of analysis**: user/account/household/store, tương ứng mục tiêu.
- [ ] Có **eligible population và denominator** thống nhất, không chỉ nhóm đã thực hiện một hành vi sau signup.
- [ ] Có **timestamp anchor**, timezone, cửa sổ nửa mở, đủ follow-up và handling right-censoring.
- [ ] Có **event fields bắt buộc**, event_id, listing snapshot và query snapshot tại event time.
- [ ] Có **dedup** theo user, quy tắc identity, tránh JOIN explosion.
- [ ] Có quy định **missing, late events, bot/QA account, app-version outage**.
- [ ] Có **schema/metric version**, changelog và nguyên tắc so sánh lịch sử.

### 22.3. Về kiểm chứng và quyết định

- [ ] Đã phân biệt **association** với **tác động nhân quả** và không dùng post-treatment controls tùy tiện.
- [ ] Có **cohort out-of-sample hoặc thời gian xác nhận khác** khi chọn event từ nhiều ứng viên.
- [ ] Có **diagnostics về nguồn cung, mix channel, thiết bị và vùng**.
- [ ] Có **primary metric, TTV, downstream outcomes và guardrails**.
- [ ] Có kế hoạch **A/B intervention**, assignment/SRM, MDE/power, stopping rule khi cần kiểm tra causal effect.
- [ ] Người đọc báo cáo có thể biết ngay **n, numerator, denominator, window và định nghĩa event**.

## 23. Bài tập thực hành

Các bài **A–D** dùng đúng bộ dữ liệu cohort **700 user** ở mục 6. Bài **E** dùng tình huống audit **120 phiên riêng** ở mục 9. Bài **F** là tình huống giả định khác, không được cộng dữ liệu vào cohort 700 user.

### Bài A — Chọn first-value event

Một nhóm sản phẩm tìm chỗ thuê đưa ra sáu ứng viên:

1. Hoàn thành signup.
2. Chọn khu vực tìm.
3. Mở ứng dụng ba lần trong một ngày.
4. Chủ động mở chi tiết một tin **còn khả dụng, khớp query đã tự nhập**.
5. Lưu một tin.
6. Gửi yêu cầu liên hệ rồi nhận phản hồi từ chủ tin.

Hãy:

- Chọn một sự kiện làm **ứng viên activation đầu tiên**, giải thích vì sao không chọn những sự kiện còn lại.
- Viết một câu **giá trị người dùng** mà event này đại diện.
- Nêu **ít nhất hai phản chứng** khiến event phát sinh nhưng người dùng chưa nhận giá trị.
- Đề xuất **hai loại bằng chứng độc lập** để xác minh event đó là proxy tốt.
- Nêu một **milestone sâu hơn** và một **guardrail** cần theo dõi.

### Bài B — Đúng tử số, mẫu số và cohort

Từ bảng:

| Kênh | User | Search | Qualified view | Save | Contact |
| --- | ---: | ---: | ---: | ---: | ---: |
| Organic | 400 | 280 | 220 | 100 | 70 |
| Paid | 300 | 240 | 195 | 78 | 72 |

1. Tính activation rate 7d cho từng kênh và toàn bộ cohort.
2. Tính tỷ lệ **có search** trên toàn cohort.
3. Tính tỷ lệ **qualified view trong những user đã search** trên toàn cohort. Vì sao không được gọi tỷ lệ này là activation rate trên new users?
4. Tính tỷ lệ **contact 7d** trên toàn cohort.
5. Một người xem **4 tin phù hợp** có được tính 4 lần vào numerator activation không?
6. Vì sao \((55\%+65\%)/2\) không bằng tỷ lệ activation thực của toàn bộ cohort?

### Bài C — Retention association và giới hạn nhân quả

Sử dụng bảng:

| Trạng thái activation 7d | Retained ngày 14–20 | Không retained | Tổng |
| --- | ---: | ---: | ---: |
| Activated | 206 | 209 | 415 |
| Not activated | 59 | 226 | 285 |

1. Tính retention rate trong nhóm activated và not activated.
2. Tính **risk difference theo điểm phần trăm** và **risk ratio** mô tả.
3. Chênh lệch ấy có chứng minh activation **gây** retention cao hơn không? Nêu ít nhất ba confounders.
4. Vì sao việc phân loại “activated trong mọi thời điểm về sau” rồi dùng nó để giải thích retention 14 ngày là không phù hợp?
5. Đề xuất một A/B intervention để kiểm tra **cải thiện khả năng thấy giá trị**, với primary, downstream metric và guardrails.

### Bài D — Cửa sổ thời gian và chất lượng sự kiện

Giả sử signup_at là **2026-10-01 12:00 UTC**. Theo định nghĩa \([signup,signup+7d)\):

1. Qualified view xảy ra lúc **2026-10-08 11:59 UTC** có thuộc activation 7d không?
2. Qualified view xảy ra đúng **2026-10-08 12:00 UTC** có thuộc không?
3. Một user chưa có qualified view sau 2 ngày follow-up có thể được chốt là not activated 7d chưa?
4. Nếu collector nhận event ngày 10/10 nhưng event_at thật là 06/10, cần dùng trường nào để xếp cửa sổ, và cần kiểm tra gì?
5. Listing active khi người dùng xem ngày 04/10 nhưng bị gỡ ngày 20/10. Có nên tự xóa activation tháng 10 khi xem báo cáo ngày 21/10 không?
6. Nếu web SDK bị mất 30% log qualified trong một phiên bản, việc tăng n có tự sửa activation rate hay không?

### Bài E — Audit event với nhãn trải nghiệm giá trị

Trong một **mẫu độc lập** 120 phiên được kiểm toán có:

- TP = 45.
- FP = 10.
- FN = 15.
- TN = 50.

Hãy tính:

1. Precision của event.
2. Recall của event.
3. Tổng số phiên có event và tổng số phiên được đánh giá có first value.
4. Vì sao precision trên mẫu kiểm toán này không tự là precision production?
5. Nếu nhiều false positives xảy ra do prefetch mở chi tiết, nên sửa event contract ra sao để **không làm tăng KPI giả**?

### Bài F — Thiết kế dashboard và phân tích phản biện

Một báo cáo cho dự án **khác** viết:

> “Tuần này activation tăng 15% so với tuần trước. Activation được định nghĩa bằng bất kỳ page_view nào trong 30 ngày kể từ signup. Chỉ những người đã search được đưa vào mẫu số. User đăng ký hôm qua mà chưa có view bị tính là thất bại. Chúng tôi có 100.000 page_view nên độ tin cậy rất cao. Ai từng active có retention 30 ngày cao hơn 20 pp nên page_view đã gây tăng retention. Do đó hãy tự động bật detail modal ngay lúc mở app để tăng activation.”

Hãy tìm **ít nhất tám lỗi/giả định thiếu** và viết lại một kế hoạch đo lường gồm:

- Một sự kiện activation có giá trị rõ hơn.
- Cohort, cửa sổ, numerator, denominator, đơn vị ngẫu nhiên hóa nếu thử nghiệm.
- Cách xử lý right censoring và duplicate events.
- Một bảng scorecard có TTV, activation, downstream outcome và guardrails.
- Kế hoạch thử nghiệm để đánh giá causal effect của **một giải pháp hỗ trợ người dùng** thay vì tự tăng page_view.

### Tự đối chiếu

<details>
<summary>Đáp án và giải thích</summary>

**Bài A:** Ứng viên hợp lý là **(4) chủ động mở chi tiết tin phù hợp, còn khả dụng**. Signup và chọn khu vực là quá trình chuẩn bị, chưa phải value; ba lần mở app có thể phản ánh friction hoặc quay lại; lưu tin/nhận phản hồi gần outcome nhưng không cần thiết là **mốc đầu tiên** cho mọi người. Giá trị ứng viên: **“Tôi đã tìm thấy ít nhất một lựa chọn có thông tin cụ thể phù hợp nhu cầu, đáng cân nhắc để tiến tới quyết định.”** Phản chứng: tin bị lỗi/không còn hiệu lực; hệ thống tự mở modal; query không thực sự do user chọn; nội dung sai hoặc spam. Bằng chứng: phỏng vấn/khảo sát người dùng độc lập, audit session và chất lượng tin, hoặc validation downstream ngoài cohort dùng để chọn event. Milestone sâu hơn có thể là liên hệ chất lượng/đặt lịch; guardrail là report invalid listing, latency, khiếu nại hoặc tỷ lệ tin không còn hiệu lực.

**Bài B:** Organic \(220/400=55\%\); paid \(195/300=65\%\); toàn bộ \(415/700\approx59,29\%\). Tỷ lệ search \(520/700\approx74,29\%\). Qualified trong search \(415/520\approx79,81\%\) có **mẫu số đã search**, không phải tất cả new users, nên không gọi là overall activation rate. Contact \(142/700\approx20,29\%\). Một user xem 4 tin được tính **1 activated user**, và TTV theo sự kiện đầu tiên. Mean đơn giản 60% sai với overall 59,29% do **400 và 300 users có trọng số khác nhau**.

**Bài C:** \(206/415\approx49,64\%\); \(59/285\approx20,70\%\). Risk difference mô tả **+28,94 pp**, risk ratio khoảng **2,40**. Không suy nhân quả vì **ý định tìm thuê**, **mức phù hợp nguồn cung**, **thiết bị/kênh marketing**, khả năng truy cập, thời gian rảnh có thể gây ảnh hưởng cả activation và retention. “Ever activated” có thể dùng thông tin **sau outcome** và gây temporal leakage/immortal-time bias. A/B can thiệp ví dụ **gợi ý bộ lọc khớp nhu cầu và hiển thị tin khả dụng** được ngẫu nhiên hóa theo user trước onboarding; primary **qualified-view activation 7d** trên tất cả user được phân bổ; downstream **quality contacts / meaningful retention 14–20d**; guardrails **tin không phù hợp, latency, reports, error rate**. Không lọc chỉ user đã activation khi ước lượng ITT.

**Bài D:** Event ngày **08/10 11:59 UTC** nằm **trước signup+7d** nên **được tính**; event đúng **08/10 12:00 UTC** nằm **ngoài** khoảng nửa mở. User mới có 2 ngày follow-up **chưa mature**, không thể chốt 7d=0. Dùng **event_at** khi đáng tin để xếp cửa sổ; kiểm tra received_at, clock skew, dedup và late-event watermark. Listing bị gỡ sau khi người dùng xem **không làm sự kiện từng hợp lệ trở nên vô hiệu** nếu snapshot ngày 04/10 chứng minh active khi đó. SDK mất 30% log có thể gây **measurement bias**; tăng số user không tự sửa thiếu dữ liệu có hệ thống.

**Bài E:** Precision \(45/(45+10)=45/55\approx81,82\%\). Recall \(45/(45+15)=45/60=75\%\). Có **55 phiên event positive** và **60 phiên được đánh giá có value**. Precision phụ thuộc prevalence, cơ cấu được lấy mẫu, chất lượng nhãn và selection. Nếu kiểm toán chọn đều 60 value/60 nonvalue thì **không tự đại diện cho production**. Để tránh false positive, event chỉ bắn sau thao tác **người dùng chủ động** và khi trang chi tiết đã hiển thị thành công, không bắn từ prefetch/mở modal tự động; đối chiếu query, listing active và event_id.

**Bài F:** Tối thiểu: (1) page_view chưa chứng minh giá trị; (2) 30 ngày quá muộn để đo first value đầu tiên; (3) lọc chỉ user đã search thay mẫu số sau signup, gây selection; (4) user mới chưa đủ kỳ bị coi thất bại, right censoring; (5) page_view nhiều lần không phải user độc lập; (6) không có event dedup; (7) không ghi tử/mẫu và **15%** là relative hay pp; (8) không phân tích channel/mix/cohort; (9) “ever active” có thể chứa thông tin sau retention window; (10) correlation không chứng minh causation; (11) thiếu guardrails và data-quality checks; (12) auto-open modal sẽ **game metric**, có thể giảm chất lượng trải nghiệm; (13) chưa xác minh event validity, listing quality, false positives. Kế hoạch thay thế: new renter đủ điều kiện, event **qualified_listing_detail_view** trong \([signup,signup+7d)\), **count distinct activated users / count eligible mature users**, first event TTV, retention ngày14–20 sau signup, kiểm tra missing và app_version, dashboard có n, x, CI phù hợp, contacts/valid listings/latency/complaints, và A/B randomize **giải pháp matching/onboarding thực sự hữu ích** trước first-value, đo ITT effect và guardrails với stopping rule định trước.

</details>

## 24. Ghi nhớ

- **Bắt đầu từ nhu cầu thực của user.** “First meaningful value” là giá trị có thể nêu bằng lời, còn event đo lường chỉ là một **proxy cần xác minh**.
- **Signup/onboarding không mặc nhiên là activation**; nhiều click hoặc số lần mở app cao không mặc nhiên là giá trị.
- Một sự kiện first value hợp lý nên **chủ động, sớm, gắn nhu cầu, đo được, có độ phủ và chống gaming**.
- **Activation 7d = số user đủ điều kiện có ít nhất một event qualified trong \([signup,signup+7d)\) / số user đủ điều kiện đã trưởng thành cửa sổ**.
- Luôn báo **cả activation coverage và TTV**: median thời gian của người đã activated không kể được trải nghiệm của người chưa đạt value.
- Dữ liệu giả định: **415/700=59,29% activation**, organic **55%**, paid **65%**, contact **142/700=20,29%**, retained ngày14–20 **265/700=37,86%**.
- Nhóm activated retained **49,64%**, not activated **20,70%**; hiệu **+28,94 pp chỉ là association**, không phải tác động nhân quả.
- **Cohort maturity, right censoring, immortal-time bias, look-ahead, identity, duplicate event, missing tracking, event schema version** có thể quyết định chất lượng toàn bộ phân tích.
- Dùng **nghiên cứu người dùng, audit false positives/negatives, validation out-of-sample và thử nghiệm trên một can thiệp** để xác minh event; không chọn event chỉ vì tương quan retention cao nhất.
- Thước đo tốt là thước đo khiến sản phẩm **cung cấp giá trị tốt hơn**, không phải khiến dashboard có thêm click. Bảo vệ điều đó bằng **outcomes và guardrails**.

Trước khi chốt activation metric, hãy hỏi: **“Nếu người dùng đạt hành vi này nhưng chưa nhận được điều gì hữu ích, hệ thống có đang báo thành công sai không — và chúng ta sẽ kiểm chứng điều đó bằng cách nào?”**
