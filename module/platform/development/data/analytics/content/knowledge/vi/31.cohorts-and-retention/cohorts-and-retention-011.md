# Liên kết phát hiện giữ chân với khuyến nghị và kế hoạch thử nghiệm

> **Chương:** Cohort và giữ chân  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** diễn giải đúng biến động retention theo cohort sau khi kiểm tra mẫu số, thời hạn quan sát và cơ cấu nhóm; phân biệt phát hiện mô tả với giả thuyết nguyên nhân; lựa chọn khuyến nghị có bằng chứng và tác động dự kiến; thiết kế A/B test đo giữ chân với randomization, ITT, cỡ mẫu, guardrail và quy tắc quyết định có thể kiểm toán.

## 1. Một đường retention giảm chưa phải một nguyên nhân

Một ứng dụng quản lý lịch hẹn báo cáo: **“Tỷ lệ người đăng ký còn sử dụng sản phẩm sau tuần đầu giảm từ 54% xuống 39%; cần làm lại onboarding.”**

Đó có thể là một vấn đề cần giải quyết, nhưng câu kết luận chưa đủ căn cứ. Trong cùng thời gian, chiến dịch quảng cáo trả phí có thể tăng mạnh, khiến cohort mới chứa nhiều người đăng ký chỉ để xem thử. Tỷ lệ retention tổng thể có thể giảm ngay cả khi **trải nghiệm và tỷ lệ của từng nhóm người không hề xấu đi**.

Trước khi đề xuất thay đổi sản phẩm, nhà phân tích cần trả lời:

1. **Có đo cùng một retention metric không?** Một lần mở app khác một hành vi có giá trị; “hoạt động vào ngày thứ bảy” khác “quay lại trong tuần đầu”.
2. **Các cohort đã đủ thời gian quan sát chưa?** Người mới đăng ký hôm qua không thể bị coi là không quay lại trong cả tuần.
3. **Mẫu số và đơn vị giống nhau không?** Tài khoản đăng ký, người đã kích hoạt, cookie hay phiên là các quần thể khác nhau.
4. **Cơ cấu kênh, nền tảng, khu vực hoặc nhóm người dùng có đổi không?** Có thể tạo sai lệch do trộn nhóm.
5. **Giả thuyết cơ chế nào có bằng chứng độc lập?** Retention thấp ở một kênh chưa chứng minh nội dung quảng cáo gây ra việc rời bỏ.
6. **Can thiệp được đề xuất có thể kiểm chứng bằng thiết kế nào?** Cần biết thời điểm phân bổ, outcome, thời hạn và guardrails trước khi chạy.

Lộ trình bài học:

```mermaid
flowchart LR
    A["Khóa retention metric và cohort"] --> B["Kiểm dữ liệu đủ chín"]
    B --> C["Phân rã biến động theo kênh"]
    C --> D["Liệt kê nguyên nhân có thể"]
    D --> E["Thu thập chứng cứ độc lập"]
    E --> F["Ước lượng impact và ưu tiên"]
    F --> G["Thiết kế A/B + guardrails"]
    G --> H["Đọc kết quả, quyết định, kiểm lại"]
```

**Đích cuối không phải làm cho đường retention đẹp hơn**, mà là đưa ra một khuyến nghị giải quyết vấn đề thật, có thể thử nghiệm và có tiêu chí nhận/bác bỏ rõ ràng.

## 2. Định nghĩa retention trước khi lập luận

### 2.1. Metric được sử dụng trong bài

**Đơn vị:** một **tài khoản đăng ký mới hợp lệ** (`user_id`) được xác thực bởi backend, chỉ tính **lần đăng ký gốc**. Trong ví dụ mỗi tài khoản có một lượt đăng ký duy nhất; cookie hoặc thiết bị **không** đại diện chắc chắn cho một người.

**Cohort:** tuần đăng ký bắt đầu vào **00:00 thứ Hai UTC**. Thuộc tính kênh `signup_channel` được chốt **tại thời điểm đăng ký** thành Organic hoặc Paid.

**Hành vi quay lại có giá trị:** ít nhất một event `meaningful_core_action` hợp lệ, ví dụ người dùng quay lại để xem/chỉnh sửa một lịch hẹn đã lưu, không phải `session_open` tự động hoặc push được hiển thị.

**Thời hạn:** hành vi diễn ra trong khoảng **từ sau 24 giờ đến trước 168 giờ kể từ signup**:

\[
\text{W1Return}_u=
\mathbf{1}\left\{
\exists e:\;
e.\text{user\_id}=u,\;
e.\text{event}=\texttt{meaningful\_core\_action},\;
\text{signup\_at}_u+24h\le e.\text{event\_at}
<\text{signup\_at}_u+168h
\right\}.
\]

Đây là chỉ số **“W1 meaningful return”** riêng của bài, không được mặc định đồng nghĩa với:

- **Exact D7 retention:** có hoạt động trong `[signup+7×24h,signup+8×24h)`;
- **Rolling 7-day active:** có hoạt động bất kỳ từ signup đến trước `signup+7d`, có thể tính cả ngày đầu;
- **Week-1 calendar retention:** hoạt động trong tuần lịch tiếp theo;
- **D7 activation:** hoàn thành mốc giá trị đầu tiên trong bảy ngày;
- **Retention D30:** quay lại ở một cửa sổ xa hơn sau đăng ký.

**Điều kiện “sau 24 giờ” giúp loại các sự kiện trong ngày đăng ký** khỏi định nghĩa quay lại đang đo. Một tài khoản có event đúng tại `signup+24h` được tính; event đúng tại `signup+168h` **không** được tính theo khoảng nửa mở `[ , )`.

### 2.2. Mẫu số phải là những tài khoản đã đủ thời hạn

Cho cohort `c` đã hoàn tất:

\[
\widehat R_{W1,c}
=\frac{\sum_{u\in S_c}\text{W1Return}_u}{|S_c|},
\]

với `S_c` là tất cả tài khoản đăng ký mới **đủ điều kiện** thuộc cohort đó. Một tài khoản có 10 event meaningful trong cửa sổ vẫn đóng góp **1** vào tử số.

Người **chưa đi hết 168 giờ** sau signup không nên bị gán `W1Return=0` như một kết quả cuối. Người đã quay lại sớm có thể biết `1`; người chưa quay lại khi còn thời gian vẫn có trạng thái **chờ**.

### 2.3. Độ trễ sự kiện và quy tắc cohort “đã chín”

**Snapshot giả định:** `2026-12-15 12:00 UTC`. Giả sử hệ thống có cơ sở chờ thêm **24 giờ** sau khi cửa sổ 168 giờ khép lại để sự kiện đến muộn được đối soát.

Theo giả định này, một tài khoản được coi là `matured` khi:

\[
\text{signup\_at}_u+168h+24h
\le \text{snapshot\_at},
\]

tức **`signup_at + 192 giờ ≤ snapshot`**.

**Không phải quy luật phổ quát:** 24 giờ grace chỉ là tham số giả định. Trong hệ thống thật phải đo `ingested_at-event_at`, kiểm completeness/watermark theo nguồn, xử lý backfill và quy tắc thu hồi event. Nếu nguồn không thật sự hoàn tất, thời gian qua đủ **192 giờ** chưa chứng minh dữ liệu đã đầy đủ.

**Một cohort tuần được công bố là FINAL chỉ khi:**

1. Tuần đăng ký đã kết thúc, tức có đủ **toàn bộ nhóm signup của tuần**;
2. Tất cả người trong cohort đã đạt maturity theo hạn và watermark;
3. Không có lỗi nguồn dữ liệu buộc phải tạm ngừng báo cáo.

Khi chưa đủ, báo **PRELIMINARY** hoặc **PENDING** và giữ tỷ lệ retention cuối là **NULL**, không phải 0%.

### 2.4. Cần nhận diện đúng tài khoản xuyên thiết bị

Nếu một tài khoản đăng nhập cả điện thoại và máy tính, những sự kiện được backend xác thực về cùng account có thể dùng chung một `user_id`. Nhưng **không được ghép nhiều người chỉ vì họ dùng chung cookie/máy**, cũng không được dùng lịch sử ẩn danh trước login như event đã xác thực nếu chưa có quy tắc linking hợp lệ.

Trong ví dụ, mọi signup và event meaningful được giả định có account ID xác thực đã đối soát; do đó chênh lệch đang được phân tích **không phải do identity stitching**. Với dữ liệu thật, cần kiểm tra riêng trước khi chuyển từ phát hiện sang khuyến nghị.

## 3. Bộ dữ liệu học tập: bốn signup cohort và hai kênh

**Tất cả con số sau đây là dữ liệu giả định, không phải dữ liệu khách hàng thực.** Kỳ báo cáo là `2026-12-15 12:00 UTC`; đơn vị là **tài khoản**. “Đã thấy quay lại” nghĩa là có ít nhất một `meaningful_core_action` trong cửa sổ W1 và đã được nạp tới snapshot. “Đủ chín” nghĩa là tài khoản đã quá thời hạn 192 giờ theo giả định nguồn của mục 2.

| Tuần signup UTC | Kênh lúc signup | Tài khoản hiện có | Đã đủ chín | Đã thấy W1 return | W1 return trong người đã chín |
|:--|:--|--:|--:|--:|--:|
| **23/11/2026** | **Organic** | **80** | **80** | **48** | **48** |
| 23/11/2026 | **Paid** | **20** | **20** | **6** | **6** |
| **30/11/2026** | Organic | **30** | **30** | **18** | **18** |
| 30/11/2026 | Paid | **70** | **70** | **21** | **21** |
| **07/12/2026** | Organic | **10** | **5** | **6** | **3** |
| 07/12/2026 | Paid | **10** | **5** | **2** | **1** |
| **14/12/2026** | Organic | **10** | **0** | **1** | **0** |
| 14/12/2026 | Paid | **10** | **0** | **1** | **0** |
| **Tổng đang quan sát** | Hai kênh | **240** | **210** | **103** | **97** |

### 3.1. Vì sao cohort 07/12 mới chỉ có 10 người chín?

Để thống nhất các mốc, giả định trong **mỗi kênh** của tuần 07/12:

- **5 người đăng ký lúc 08:00 UTC ngày 07/12** → maturity lúc **08:00 UTC ngày 15/12**, đã đủ lúc snapshot 12:00.
- **5 người đăng ký lúc 18:00 UTC ngày 07/12** → maturity lúc **18:00 UTC ngày 15/12**, **chưa đủ**.
- Organic có **3** lần quay lại trong nhóm đăng ký sớm và **3** trong nhóm đăng ký muộn.
- Paid có **1** lần quay lại trong nhóm sớm và **1** trong nhóm muộn.

Vì vậy:

```text
07/12 Organic: 10 signup, 5 mature, 6 return observed, 3 mature-return.
07/12 Paid:    10 signup, 5 mature, 2 return observed, 1 mature-return.
Tổng:         20 signup, 10 mature, 8 return observed, 4 mature-return.
```

Không có mâu thuẫn khi số `return observed=8` lớn hơn số `mature-return=4`: người chưa hết thời hạn vẫn **có thể đã quay lại sớm**. Ta biết họ đã thành công ở cửa sổ W1 nhưng **chưa đóng kết quả cho toàn cohort**.

### 3.2. Vì sao cohort 14/12 chưa được đóng?

Tại snapshot **15/12 12:00 UTC**, tuần 14–20/12 **vẫn đang mở đăng ký**. Trong bộ dữ liệu giả định có 20 signup **đã thấy tới thời điểm snapshot**:

- 10 tài khoản (5 Organic, 5 Paid) đăng ký **14/12 08:00**;
- 10 tài khoản còn lại đăng ký **14/12 18:00**;
- Mỗi kênh có **1** tài khoản đăng ký sớm quay lại làm core action ở **15/12 09:00**, tức **25 giờ sau signup**;
- Chưa tài khoản nào đã đủ `192 giờ`.

Không thể lấy **2/20=10%** rồi gọi là “retention tuần 14/12 đã giảm xuống 10%”. Cả tử số lẫn **mẫu số đầy đủ của cohort tuần** đều chưa biết.

### 3.3. Đối soát tổng

```text
Tài khoản đã quan sát: 100 + 100 + 20 + 20 = 240.
Tài khoản đã chín:    100 + 100 + 10 + 0  = 210.
Return observed:      54 + 39 + 8 + 2     = 103.
Return among matured: 54 + 39 + 4 + 0     = 97.

Phần chưa đủ maturity: 240 − 210 = 30 tài khoản.
Trong số 30 người chưa chín, đã thấy return: 103 − 97 = 6.
```

**103/240 ≈ 42,92%** là “tỷ lệ đã quan sát trên tất cả signup hiện có”; **97/210 ≈ 46,19%** là “tỷ lệ trong phần đã chín”; **93/200 = 46,50%** là “tỷ lệ gộp hai cohort FINAL”. Cả ba phép chia đều có thể tính, nhưng **khác quần thể và độ chín**, không phải ba ước lượng hoán đổi được.

## 4. Bảng retention theo cohort: chốt cái gì được phép so?

| Tuần signup | Tổng signup | Matured | Return đã thấy | Return trong matured | Trạng thái | **W1 return FINAL** |
|:--|--:|--:|--:|--:|:--|--:|
| **23/11** | **100** | **100** | **54** | **54** | **FINAL** | **54,00%** |
| **30/11** | **100** | **100** | **39** | **39** | **FINAL** | **39,00%** |
| **07/12** | **20** | **10** | **8** | **4** | **PRELIMINARY** | **Chưa có** |
| **14/12** | **20** | **0** | **2** | **0** | **PENDING** | **Chưa có** |

Phần có thể so sánh mô tả ngay bây giờ là **hai cohort FINAL**:

\[
\Delta R_{\mathrm{raw}}=39\%-54\%=-15\text{ điểm phần trăm}.
\]

**Không báo** “retention hiện tại giảm còn 40%” từ `8/20` của cohort 07/12; cũng không đưa `2/20` của 14/12 vào một đường chart liên tục như một giá trị cuối. Với dashboard, hai dòng còn chờ nên có ký hiệu **— / NULL / Chưa đủ dữ liệu**, cùng số matured để người đọc hiểu vì sao.

**Một lưu ý định lượng:** mỗi cohort FINAL có 100 tài khoản. Nếu mục tiêu là suy rộng sang cohort tương lai, tỷ lệ 54% và 39% vẫn có **độ bất định lấy mẫu/biến động quá trình**; bản thân chênh -15 pp chưa chứng minh nguyên nhân.

## 5. Phát hiện cốt lõi: biến động tổng thể đến từ cơ cấu kênh

Tách hai cohort FINAL theo kênh:

| Cohort | Organic: return/signup | Organic retention | Paid: return/signup | Paid retention | Tỷ trọng Organic / Paid | Retention tổng |
|:--|:--|--:|:--|--:|:--|--:|
| **23/11** | **48/80** | **60%** | **6/20** | **30%** | **80% / 20%** | **54%** |
| **30/11** | **18/30** | **60%** | **21/70** | **30%** | **30% / 70%** | **39%** |

**Phát hiện mô tả có thể kiểm tra:** trong **hai cohort FINAL của dữ liệu giả định**, retention **Organic giữ 60%**, **Paid giữ 30%**, nhưng tỷ lệ chung giảm từ 54% còn 39% khi tỷ trọng signup Paid tăng từ 20% lên 70%.

### 5.1. Viết công thức tổng theo tỷ trọng

Gọi `w_{O,c}`, `w_{P,c}` là tỷ trọng Organic/Paid trong cohort `c`, với `w_{O,c}+w_{P,c}=1`. Khi đó:

\[
R_c=w_{O,c}R_{O,c}+w_{P,c}R_{P,c}.
\]

Thay số:

\[
R_{\mathrm{23/11}}
=0,80(0,60)+0,20(0,30)=0,54.
\]

\[
R_{\mathrm{30/11}}
=0,30(0,60)+0,70(0,30)=0,39.
\]

Giữ retention của hai kênh cố định, phần thay đổi do mix:

\[
\Delta R_{\mathrm{mix}}
=(0,30-0,80)\times(0,60-0,30)
=-0,50\times0,30
=-0,15.
\]

Tức **-15 điểm phần trăm**, đúng bằng mức giảm quan sát trong ví dụ. **Không có bằng chứng về suy giảm retention trong từng kênh chỉ từ hai cohort này**.

Đây là một **composition effect** — hiện tượng tổng hợp bị thay đổi bởi **cơ cấu nhóm**, liên quan tới trực giác nghịch lý Simpson, nhưng ở đây chưa xảy ra **đảo chiều xu hướng** trong từng nhóm. Không nên gọi mọi khác biệt tổng hợp là một “nghịch lý Simpson” hoàn chỉnh.

### 5.2. Chuẩn hóa về một cơ cấu kênh tham chiếu

Trong hai cohort FINAL có:

```text
Organic tổng: 80 + 30 = 110 tài khoản → 55% của 200.
Paid tổng:    20 + 70 =  90 tài khoản → 45% của 200.
```

Chọn **trọng số chuẩn cố định 55% Organic / 45% Paid**, xác định từ tổng hai cohort FINAL **chỉ để minh họa**:

\[
R_c^{\mathrm{std}}
=0,55 R_{O,c}+0,45 R_{P,c}.
\]

Kết quả:

```text
23/11 standardized: 0,55×60% + 0,45×30% = 46,50%.
30/11 standardized: 0,55×60% + 0,45×30% = 46,50%.
Chênh sau chuẩn hóa trong ví dụ = 0,00 pp.
```

**Đừng lẫn chuẩn hóa với sửa dữ liệu:** các tỷ lệ thật của từng cohort vẫn là **54% và 39%**. Chuẩn hóa trả lời một câu hỏi giả định: “Nếu cả hai cohort có **cùng cơ cấu kênh tham chiếu**, retention dự kiến là bao nhiêu, với tỷ lệ trong từng kênh đã quan sát?” Nó **không** chứng minh Paid là nguyên nhân gây churn, và không dự báo chắc tương lai nếu nguồn signup hay hành vi đổi.

### 5.3. Thứ tự của phép giải thích

Một báo cáo đúng nên nói:

> “Retention W1 quan sát giảm **15 pp** giữa hai cohort đã hoàn tất. Khi tách theo kênh signup, Organic giữ **60%** và Paid giữ **30%** trong cả hai cohort, còn tỷ trọng Paid tăng **20%→70%**. Sự thay đổi cơ cấu này **giải thích hoàn toàn mức chênh tổng trong bộ dữ liệu minh họa**. Chúng ta chưa có bằng chứng rằng chất lượng giữ chân trong từng kênh xấu đi, cũng chưa chứng minh cơ chế nhân quả của khác biệt Organic–Paid.”

**Không kết luận** “onboarding không còn vấn đề” chỉ vì không thấy giảm trong kênh. Paid vẫn có retention thấp hơn Organic **30 pp**, có thể đáng nghiên cứu; nhưng sự chênh này có thể phản ánh **ý định ban đầu, mix thiết bị, kỳ vọng người dùng và cách thu hút**, chứ không nhất thiết là lỗi onboarding.

## 6. Từ chênh lệch quan sát sang các giả thuyết nguyên nhân

Một phân tích tốt phải phát biểu **giả thuyết cơ chế có thể bị bác bỏ**, cùng **giải thích thay thế**:

| Giả thuyết | Dấu hiệu có thể kỳ vọng | Giải thích thay thế cần kiểm |
|:--|:--|:--|
| **H1 — Người Paid chưa tìm thấy giá trị đầu** | Ít hoàn thành mốc giá trị trong D0, nhiều người rời trước thao tác cốt lõi | Paid khác ý định/mục đích so với Organic từ trước signup. |
| **H2 — Nội dung hướng dẫn không khớp nhu cầu Paid** | Vào trang onboarding nhưng bỏ bước quan trọng; phỏng vấn phản ánh không hiểu giá trị | Tracking onboarding lỗi, thiết bị/phiên bản khác nhau. |
| **H3 — Thiếu nhắc quay lại đúng lúc** | Người đã tạo lịch nhưng không biết khi nào có lý do trở lại | Không có nhu cầu quay lại, push không được đồng ý hoặc thông báo không đến. |
| **H4 — Quảng cáo hứa hẹn khác trải nghiệm thật** | Paid từ một chiến dịch nhất định có tỷ lệ tiếp tục thấp | Giá, khu vực, ưu đãi và loại người dùng khác giữa các nguồn. |
| **H5 — Sự kiện của Paid bị mất/đổi tên** | Gap giữa server logs với SDK, mất log trên một phiên bản app | Dữ liệu chưa chín hoặc identity mapping sai. |

Các giả thuyết trên **chưa được xác nhận**. Số retention Paid 30% **không đủ** để nói “người Paid không được hướng dẫn” hay “quảng cáo sai”. Thứ tự hợp lý là **audit dữ liệu → xác định cơ chế → thử can thiệp**.

### 6.1. Thang bằng chứng nên dùng

| Mức | Ví dụ nguồn | Hỗ trợ điều gì? | Chưa hỗ trợ điều gì? |
|:--|:--|:--|:--|
| **E0 — Ý kiến** | Stakeholder nghi onboarding khó | Đề xuất chỗ cần quan sát | Tác động thực tế. |
| **E1 — Dữ liệu mô tả đã QA** | Retention Paid 30%, Organic 60% | Khác biệt và phân đoạn đáng nghiên cứu | Nguyên nhân và uplift nếu sửa. |
| **E2 — Triangulation cơ chế** | Log luồng D0, kiểm lỗi UI, phỏng vấn tự nguyện | Một cơ chế có bằng chứng từ nhiều nguồn | Uplift nhân quả trong quần thể. |
| **E3 — Thử nghiệm có đối chứng** | Random assignment, ITT, outcome đủ hạn | Ước lượng tác động trong mẫu/thời gian thử nghiệm | Hiệu ứng vĩnh viễn trên mọi cohort. |
| **E4 — Lặp lại/rollout có giám sát** | Kết quả qua nền tảng, nhiều kỳ, guardrail | Độ ổn định và khả năng áp dụng rộng hơn | Bằng chứng tuyệt đối cho tương lai. |

**Đếm nhiều dashboard từ cùng một log không tạo ra nhiều bằng chứng độc lập.** Nếu nguồn event lỗi, cả loạt chart có thể cùng sai.

### 6.2. Những kiểm tra cụ thể trước khi chọn thử nghiệm

1. **Audit W1 event:** `meaningful_core_action` có cùng ý nghĩa trên Web/iOS/Android không? Có event tự động khiến người dùng Paid trông hoạt động hơn/kém đi?
2. **Kiểm tài khoản:** có gộp nhầm người chung máy hoặc tách một người thành nhiều account? Đã lọc bot/test theo quy tắc trước outcome chưa?
3. **Kiểm chất lượng acquisition:** phân rã Paid theo campaign, nhóm quảng cáo, địa lý, thiết bị và persona; tránh chọn 1 segment chỉ vì nhìn thấy kết quả cực đoan.
4. **Xem đường tới giá trị:** signup → thiết lập lịch đầu tiên → được xác nhận → quay lại. Bước nào thực sự ảnh hưởng tới trải nghiệm?
5. **Thu thập chứng cứ cơ chế:** phỏng vấn nhỏ, kiểm UI, hỗ trợ khách hàng, usability test, nhưng ghi rõ sampling bias và tính riêng tư.
6. **Kiểm do seasonality:** cohort đổi từ tuần đầu tháng sang cuối tháng, chiến dịch khuyến mại hoặc ngày lễ có thể khác.
7. **Đánh giá khả năng can thiệp:** nhóm sản phẩm có thể thay đổi điều gì, trong phạm vi người dùng nào, với tác hại nào?

Nếu phát hiện log mất dữ liệu, **ưu tiên sửa instrumentation** trước. Không chạy A/B lớn để “chữa” một retention drop chỉ do tracking.

## 7. Xây danh sách can thiệp từ cùng một phát hiện

Để ra quyết định, nhóm chọn **ba ý tưởng chỉ cho tài khoản Paid mới đăng ký**, được xác định từ `signup_channel` **trước treatment**:

| ID | Can thiệp đề xuất | Giả thuyết cơ chế | Mức tăng retention Paid W1 giả định | Guardrail cần theo dõi |
|:--|:--|:--|--:|:--|
| **T1 — Hướng dẫn đạt giá trị đầu** | Hướng dẫn tương tác từ signup tới lịch hẹn đầu tiên | Người Paid hiểu và trải nghiệm giá trị sớm hơn | **30%→38% (+8 pp)** | Thời gian tải, lỗi tạo lịch, accessibility, support tickets. |
| **T2 — Checklist theo ngữ cảnh** | Gợi ý đúng bước tiếp theo, tối giản nhiễu | Người Paid biết quay lại để làm gì | **30%→35% (+5 pp)** | Tỷ lệ hoàn thành tác vụ, khó chịu, chi phí vận hành. |
| **T3 — Nhắc lại có chấp thuận** | Lời nhắc phù hợp sau đăng ký, chỉ cho kênh đã đồng ý | Người Paid nhớ quay lại thao tác có giá trị | **30%→34% (+4 pp)** | Opt-out, spam complaints, push errors, dữ liệu cá nhân. |

**Các mức tăng là kịch bản planning, không phải kết quả thực nghiệm, không phải cam kết của kỹ sư hoặc marketer.** Mỗi ý tưởng có thể **không tạo tác động, tạo tác động âm hoặc ảnh hưởng phân khúc khác nhau**.

### 7.1. Quy mô tác động phải gắn với mẫu số có thể can thiệp

Giả sử riêng **1.000 tài khoản Paid mới** đã đủ điều kiện:

\[
\Delta \text{retained accounts}_{j}
=N_{\mathrm{Paid}}\cdot\delta_j.
\]

Nếu các mức tăng đạt đúng kịch bản:

```text
T1: 1.000 × 0,08 = +80 tài khoản quay lại W1.
T2: 1.000 × 0,05 = +50 tài khoản quay lại W1.
T3: 1.000 × 0,04 = +40 tài khoản quay lại W1.
```

Đây là **tài khoản tăng thêm trong một quần thể 1.000 Paid signup**, không phải “80 người dùng thực” chắc chắn (tài khoản có thể dùng chung) và không phải số tăng trên toàn bộ signup Organic+Paid.

Nếu giữ **cơ cấu 70 Paid/30 Organic trong 100 signup** của cohort 30/11, T1 tăng Paid từ 30%→38% và Organic giữ 60%:

\[
R_{\mathrm{new}}=0,30(0,60)+0,70(0,38)=44,60\%.
\]

Mức tăng retention tổng là **+5,60 pp** so với 39%, tương đương **+5,6 tài khoản kỳ vọng trên 100 signup** trong mô hình (tác động kỳ vọng có thể không nguyên; dữ liệu thực đếm tài khoản nguyên). **Không nói T1 làm tăng toàn cohort +8 pp** nếu chỉ nhóm Paid được treatment.

### 7.2. Chọn thứ tự bằng tác động, niềm tin và chi phí

Giả định nhóm sản phẩm ước lượng **trọng số thành công chủ quan** `q_j` cho việc đạt đúng hiệu ứng scenario, và nếu không thành công thì uplift bằng 0. Đây là **heuristic hai trạng thái** để sắp xếp công việc, **không phải posterior probability hoặc power thống kê**:

| Ý tưởng | Tăng nếu đạt trên 1.000 Paid signup | Trọng số `q` giả định | Tăng theo heuristic `q×impact` | Ngày công giả định | **Tăng theo heuristic/ngày công** |
|:--|--:|--:|--:|--:|--:|
| **T1** | **80** | **45%** | **36** | **8** | **4,50** |
| **T2** | **50** | **65%** | **32,5** | **4** | **8,125** |
| **T3** | **40** | **35%** | **14** | **5** | **2,80** |

Theo **tăng kỳ vọng heuristic trên một ngày công**, **T2** đứng đầu. Theo **tăng tuyệt đối nếu kịch bản thành công**, **T1** lớn nhất. Theo **tổng kỳ vọng không chia ngày công**, T1 `36` lớn hơn T2 `32,5`. Không có thứ tự đúng duy nhất khi mục tiêu khác nhau.

**Phải gắn điều kiện ra quyết định:**

- Nếu mục tiêu là **thử nhanh có chi phí nhỏ**, T2 đáng ưu tiên;
- Nếu muốn một hiệu ứng **đủ lớn để đo với traffic Paid đang thấp**, T1 có MDE lớn hơn, nên có thể cần **ít mẫu hơn** dù công sức phát triển cao hơn;
- T3 cần kiểm chấp thuận và rủi ro làm phiền, không chỉ tính số lần mở app;
- Nếu retention Paid thấp chủ yếu do **intent trước signup**, cả ba ý tưởng có thể không giải quyết được nguyên nhân; khi đó cần xét cải thiện chất lượng thu hút trên **đơn vị trước signup**.

**Không dùng `q` như p-value**, không mặc định thất bại có tác động đúng bằng 0, và không cộng ba uplift như thể các can thiệp độc lập. Một mô hình quyết định chuyên sâu hơn có thể cần phân phối hiệu ứng, thiệt hại âm, chi phí cơ hội, nguồn lực và độ nhạy theo campaign.

### 7.3. Biến nghiên cứu trước signup cần thiết kế thử nghiệm khác

Nếu thay đổi **thông điệp quảng cáo/landing page**, can thiệp có thể **thay đổi ai đăng ký**. Chỉ lấy “retention trong những người signup sau khi thấy quảng cáo A/B” để kết luận tác động trên toàn lưu lượng có thể tạo **selection bias** vì **signup là kết cục chịu treatment**.

Để đánh giá chính sách thu hút, có thể random ở **đơn vị người truy cập đủ điều kiện trước signup**, dùng primary như **số người vừa signup vừa quay lại W1 / người được random trước signup**, đồng thời đo signup conversion, chi phí thu hút và chất lượng khách. Đó là **estimand khác** với thử nghiệm onboarding trên người **đã signup Paid**.

Không xếp hai thử nghiệm có **khác mẫu số và trigger** cạnh nhau chỉ bằng mức “+X pp retention trên signup” mà không giải thích.

## 8. Đề xuất thí nghiệm T1: kiểm tra tăng quay lại trong tuần đầu

Do T1 có **mức cải thiện planning lớn hơn**, ví dụ chính dùng T1 để tính cỡ mẫu và thiết kế một A/B test. Đây không phủ nhận thứ hạng hiệu suất ngày công của T2; nó minh họa việc **độ khả thi đo lường là một điều kiện bổ sung khi chọn thứ tự**.

| Thuộc tính | Kế hoạch thử nghiệm minh họa |
|:--|:--|
| **Câu hỏi nhân quả** | Với tài khoản Paid mới, hướng dẫn đạt giá trị đầu có tăng tỷ lệ quay lại làm core action trong W1 không? |
| **Eligibility** | Tài khoản mới hợp lệ, `signup_channel=Paid` đã xác định **ngay khi signup**, không phải hành vi sau signup. |
| **Randomization unit** | **Tài khoản**, phân 1:1 control/treatment tại **signup**, lưu assignment có thể kiểm toán. |
| **Control** | Hành trình onboarding hiện tại. |
| **Treatment** | Hướng dẫn tương tác giúp thực hiện lịch hẹn đầu, không loại quy tắc bắt buộc về an toàn hoặc quyền riêng tư. |
| **Primary outcome** | **W1 meaningful return**: ≥1 `meaningful_core_action` trong `[signup+24h,signup+168h)`. |
| **Mẫu số primary** | Tất cả tài khoản Paid đủ điều kiện được **random tại signup** (ITT), kể cả người không hoàn thành onboarding. |
| **Secondary** | D0 first-value activation, time to first value, số lần sử dụng có giá trị, các bước onboarding. |
| **Guardrails** | Lỗi tạo lịch, load time, crash, support tickets, retention ngoài W1, trải nghiệm tiếp cận, khiếu nại/quyền riêng tư. |
| **Thời điểm khóa outcome** | Sau `signup+168h` và grace 24h + xác nhận nguồn đủ watermark. |
| **Thiết kế phân tích** | Chênh tỷ lệ theo assignment, CI 95%, kiểm định hai phía theo kế hoạch, so guardrail đã đăng ký trước. |
| **Phạm vi suy luận** | Tài khoản Paid mới tương tự quần thể được tuyển, thời gian/nền tảng được thử nghiệm. |

### 8.1. Vì sao phải random ở signup?

Hướng dẫn T1 xuất hiện ngay trong onboarding. Nếu chỉ random hoặc chỉ đưa vào phân tích **người đã bấm “Bắt đầu tạo lịch”**, đó có thể là một bước mà treatment **làm thay đổi**. Điều kiện hóa theo nó sau khi xem treatment có thể làm mất cân bằng nhóm và **không còn đo hiệu ứng trên toàn Paid signup**.

Với random tại signup:

\[
\widehat\Delta_{\mathrm{ITT}}
=\widehat R_{\mathrm{Paid,T}}
-\widehat R_{\mathrm{Paid,C}}.
\]

Mỗi account được đếm **một lần** theo `variant_assigned`, không theo số event `onboarding_view` hoặc có log `exposed`. Người không hề thấy màn hướng dẫn do tải lỗi vẫn có thể thuộc tập ITT đã phân.

**Không loại những người không quay lại** khỏi denominator: họ chính là outcome cần đo, nếu đã đủ thời gian quan sát và nguồn tin cậy.

### 8.2. Sample-ratio mismatch, exposure và đồng nhất phép đo

Với phân bổ 50/50, cần kiểm số tài khoản **được phân** vào hai arm, không dùng page view hay số người quay lại để kiểm SRM. Nếu phân bổ 550/550 dự kiến mà thực nhận 700/400 sau lọc, phải điều tra eligibility, randomizer hoặc mất log trước khi đọc kết quả.

Kiểm tra thêm:

- Một tài khoản có vào **nhiều arm** qua nhiều thiết bị không?
- Mức mất log `meaningful_core_action` có khác nhau do treatment làm thay đổi SDK hoặc lối đi sản phẩm không?
- Có campaign/OS/region được phân quá lệch dù random hợp lệ, và cần dùng stratification/covariate adjustment trước khi nhìn outcome không?
- Có giao tiếp giữa người dùng, shared account hoặc nhóm doanh nghiệp khiến các quan sát không độc lập không?
- Có tính đủ **maturity** cho người được tuyển vào cuối kỳ không?

Nếu random hóa theo nhóm/cửa hàng/tổ chức thay vì account, phải dùng **SE và tính cỡ mẫu theo cụm**, không tiếp tục áp công thức độc lập cá thể một cách máy móc.

### 8.3. Tại sao outcome cuối là W1, còn activation là secondary?

T1 có thể làm nhiều người tạo lịch đầu tiên trong ngày đăng ký (**D0 activation**) nhưng **không** tăng quay lại sau 24 giờ. Nếu mục tiêu kinh doanh là giữ chân, chỉ báo “người tạo lịch” tăng không đủ để tuyên bố thành công.

Ngược lại, nếu W1 tăng do bot/push kích hoạt một event không có giá trị thật, chỉ số có thể bị “game”. Vì vậy phải kiểm sự kiện **meaningful**, các guardrails và chất lượng sử dụng dài hơn.

## 9. Cỡ mẫu: ý tưởng lớn chưa chắc thử nghiệm nhanh

Giả định cho T1:

- Paid W1 baseline `p_0=0,30` từ các cohort FINAL;
- Uplift có ý nghĩa planning `+8 pp` → treatment `p_1=0,38`;
- Hai phía `\alpha=0,05`, power mục tiêu `1-\beta=0,80`;
- Phân 1:1 ở cấp account, đủ thời gian theo dõi, không peeking hoặc multiplicity không điều chỉnh.

Với `\bar p=(p_0+p_1)/2=0,34`, cỡ mẫu normal xấp xỉ **mỗi arm**:

\[
n_{\mathrm{arm}}\approx
\frac{
\left[
z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}
+z_{1-\beta}\sqrt{p_0(1-p_0)+p_1(1-p_1)}
\right]^2
}{(p_1-p_0)^2}.
\]

Thay `z_{0,975}\approx1,96` và `z_{0,80}\approx0,842`:

```text
p0 = 0,30; p1 = 0,38; delta = +0,08.
n_arm ≈ 549,22.
Làm tròn lên: 550 tài khoản Paid/arm.
Tổng xấp xỉ: 1.100 tài khoản Paid được random.
```

**Đây là xấp xỉ trước khi tính** mất dữ liệu, cluster, covariates, guardrail power, nhiều nhóm hoặc thiết kế tuần tự. Mức cải thiện 8 pp phải là **mức có ý nghĩa kinh doanh và có cơ sở kỳ vọng**, không nên được chọn chỉ để làm cỡ mẫu nhỏ đi.

### 9.1. Feasibility theo số tài khoản Paid thực tế

Ở cohort FINAL 30/11 có **70 Paid signup/tuần**. Nếu khối lượng tương lai tương tự và phân bổ 50/50, trung bình khoảng **35 người/arm/tuần**:

\[
\frac{550}{35}\approx15,71\text{ tuần tuyển mẫu}.
\]

Tức phải lên kế hoạch khoảng **16 tuần tuyển**, **chưa kể chờ thêm 8 ngày từ signup cuối để có outcome chín**. Thời lượng thực tế có thể dài hơn do traffic thay đổi, điều kiện eligibility và dữ liệu không hoàn chỉnh.

So sánh nếu chọn T2 với MDE **+5 pp từ 30%→35%**, cùng công thức cho khoảng **1.377 account/arm**; ở 35 account/arm/tuần là khoảng **39,34 tuần tuyển**. **T2** có heuristic impact/ngày công cao hơn, nhưng thử nghiệm muốn phát hiện **chênh 5 pp** có thể quá lâu với traffic này. Đội cần cân nhắc **thiết kế, traffic và opportunity cost**, không âm thầm dùng một MDE lớn hơn sau khi nhìn mức ý nghĩa.

### 9.2. Không được hứa kết quả từ cỡ mẫu

Power 80% **không** có nghĩa “80% xác suất giả thuyết đúng” hay “mỗi thử nghiệm có 80% cơ hội thắng” khi effect thật chưa biết. Nó là xác suất thiết kế sẽ bác bỏ `H_0` theo quy tắc kiểm định **nếu hiệu ứng thật đúng mức được dùng trong phép tính và các giả định giữ được**.

Một thử nghiệm không có ý nghĩa thống kê vẫn có thể chứa CI rộng gồm cả tác động đáng giá và tác động xấu; kết luận “không có hiệu quả” chỉ dựa vào p>0,05 là không đủ.

## 10. Ví dụ đọc kết quả A/B giả định

**Đây là một bảng kết quả giả lập độc lập với dữ liệu cohort 240 account**, chỉ dùng để minh họa cách đọc kết quả **sau** khi tất cả tài khoản đã đủ W1+grace và pipeline đạt QA.

| Arm | Paid signup được phân | W1 meaningful return | Tỷ lệ |
|:--|--:|--:|--:|
| **Control** | **600** | **180** | **30,00%** |
| **Treatment** | **600** | **228** | **38,00%** |
| **Chênh T−C** | — | **+48 trên mỗi 600 người giả định ở từng arm** | **+8,00 pp** |

Giả sử random cá thể độc lập và dữ liệu đúng:

\[
SE(\hat p_T-\hat p_C)
=\sqrt{
\frac{\hat p_T(1-\hat p_T)}{n_T}
+\frac{\hat p_C(1-\hat p_C)}{n_C}
}.
\]

```text
p_C = 180/600 = 0,30.
p_T = 228/600 = 0,38.
Uplift = +0,08 = +8,00 pp.

SE = sqrt(0,30×0,70/600 + 0,38×0,62/600)
   ≈ 0,02725 = 2,725 pp.

CI 95% normal/Wald:
  0,08 ± 1,96×0,02725
  ≈ [+0,0266; +0,1334]
  ≈ [+2,66; +13,34] pp.

z ≈ 0,08/0,02725 ≈ 2,94.
p hai phía theo xấp xỉ normal ≈ 0,0033.
```

**Phải hiểu đúng giới hạn:**

- Kết quả chỉ **được tạo giả định**; không có thí nghiệm thật đã chạy.
- 95% CI ở đây là **khoảng tin cậy frequentist**, không diễn giải cơ học thành “95% xác suất hiệu ứng thật nằm trong khoảng”.
- Nếu guardrail quan trọng (crash, lỗi tạo lịch, khiếu nại) bị vi phạm, **không rollout** chỉ vì primary uplift dương.
- Số `+48` so hai arm có cùng cỡ 600 **không phải số người thực tăng thêm trên toàn bộ 1.200 signup được quan sát**; nó là chênh giữa hai nhóm. Ngoại suy rollout cần quần thể, tác động phản thực và giả định ổn định.
- Nếu cùng người có nhiều tài khoản hoặc doanh nghiệp có tương tác trong nhóm, giả định độc lập có thể sai.

### 10.1. Ma trận hành động trước khi mở kết quả

| Retention primary | Guardrail và QA | Quyết định gợi ý |
|:--|:--|:--|
| Uplift đủ đáng kể về kinh doanh, CI có precision phù hợp | SRM, event tracking và guardrails đạt | Có thể rollout từng phần kèm giám sát. |
| Uplift tăng nhưng lỗi nghiêm trọng tăng vượt ngưỡng | Có hại | Không rollout; sửa nguyên nhân, thử lại khi hợp lệ. |
| CI rộng gồm cả giảm đáng lo lẫn tăng có giá trị | Chưa thấy lỗi lớn | Chưa chốt; xét traffic, chi phí, mẫu và thử tiếp. |
| D0 activation tăng nhưng W1 không cải thiện | Primary không đạt | Không đổi mục tiêu sau kết quả; nghiên cứu vì sao proxy và W1 khác nhau. |
| SRM, mất log, chưa đủ maturity, nhầm tài khoản | QA không đạt | Chưa thể ra kết luận tin cậy từ kết quả. |

**Ngưỡng go/no-go, safety và số mẫu được chốt trước khi nhìn kết quả**. Đọc nhiều cohort mỗi ngày rồi dừng tại lần đầu p<0,05 có thể tăng xác suất dương tính giả, trừ khi dùng thiết kế tuần tự đã lên kế hoạch.

## 11. Python/pandas: từ event-time đến bảng cohort và khuyến nghị

Mã dưới đây là **một kịch bản minh họa tự chứa**, tạo **240 tài khoản** và event quay lại theo đúng dữ liệu giả định của mục 3. Nó cố ý **không sử dụng dữ liệu thật** và **chưa được thực thi trong quá trình biên soạn**. Người học có thể chạy trong Python có `pandas`, `numpy` và `scipy`.

Kịch bản thực hiện:

1. Tạo cohort và kênh đã chốt tại signup.
2. Tạo một `meaningful_core_action` cho mỗi người có return đã quan sát, thêm **một bản sao gửi lại cùng event_id** để thực hành dedup.
3. Kiểm cửa sổ `[signup+24h,signup+168h)` và thời điểm snapshot.
4. Đánh dấu `matured` sau 192 giờ, không coi người chưa chín và chưa return là thất bại cuối.
5. Tổng hợp theo cohort và kênh, chỉ cấp retention FINAL khi cả tuần và toàn bộ người đã đủ.
6. Giải thích chênh do cơ cấu kênh, chuẩn hóa về trọng số cố định.
7. Tính impact giả định, ưu tiên ý tưởng, cỡ mẫu, CI của ví dụ A/B độc lập.

```python
from math import ceil, sqrt
import numpy as np
import pandas as pd
from scipy.stats import norm

SNAPSHOT = pd.Timestamp("2026-12-15 12:00:00", tz="UTC")
RETURN_START = pd.Timedelta(hours=24)
RETURN_END = pd.Timedelta(hours=168)
INGESTION_GRACE = pd.Timedelta(hours=24)
MATURITY = RETURN_END + INGESTION_GRACE

# Mỗi dòng: (cohort, channel, signups, matured,
#           observed_return, return_among_matured).
# Đây là BẢNG ĐẦU VÀO GIẢ ĐỊNH, không phải dữ liệu sản phẩm thật.
specs = [
    ("2026-11-23", "Organic", 80, 80, 48, 48),
    ("2026-11-23", "Paid",    20, 20,  6,  6),
    ("2026-11-30", "Organic", 30, 30, 18, 18),
    ("2026-11-30", "Paid",    70, 70, 21, 21),
    ("2026-12-07", "Organic", 10,  5,  6,  3),
    ("2026-12-07", "Paid",    10,  5,  2,  1),
    ("2026-12-14", "Organic", 10,  0,  1,  0),
    ("2026-12-14", "Paid",    10,  0,  1,  0),
]

# 1. Tạo account với thời điểm signup cụ thể.
signup_rows = []
event_rows = []
for cohort, channel, n, n_mature, n_return, n_return_mature in specs:
    assert 0 <= n_mature <= n
    assert 0 <= n_return_mature <= n_mature
    assert 0 <= n_return - n_return_mature <= n - n_mature

    # Tài khoản đã chín return ở các chỉ số j đầu tiên.
    returned_indices = set(range(n_return_mature))
    returned_indices.update(
        range(n_mature, n_mature + n_return - n_return_mature)
    )
    assert len(returned_indices) == n_return

    for j in range(n):
        user_id = f"{cohort}-{channel[0]}-{j:03d}"
        # 07/12 và 14/12 có 5 account đầu của mỗi kênh lúc
        # 08:00 và 5 account sau lúc 18:00 cùng thứ Hai.
        hour = (
            8 if cohort in {"2026-11-23", "2026-11-30"}
            or j < 5
            else 18
        )
        signup_at = pd.Timestamp(
            f"{cohort} {hour:02d}:00:00", tz="UTC"
        )
        signup_rows.append({
            "user_id": user_id,
            "signup_at": signup_at,
            "signup_channel": channel,
        })

        if j in returned_indices:
            # Cohort 14/12: 1 event/kênh ở +25h;
            # các cohort trước: event ở +48h.
            offset = pd.Timedelta(
                hours=25 if cohort == "2026-12-14" else 48
            )
            event_rows.append({
                "event_id": "ret-" + user_id,
                "user_id": user_id,
                "event_name": "meaningful_core_action",
                "event_at": signup_at + offset,
            })

users = pd.DataFrame(signup_rows)
events = pd.DataFrame(event_rows)

# 2. Nguồn thô có 1 retry giống hệt của event đầu.
raw_events = pd.concat(
    [events, events.iloc[[0]]], ignore_index=True
)
assert len(users) == 240
assert users["user_id"].is_unique
assert len(events) == 103
assert len(raw_events) == 104

# Không im lặng gộp ID trùng nếu dữ liệu mâu thuẫn.
dups = raw_events.loc[
    raw_events.duplicated("event_id", keep=False)
]
assert dups.groupby("event_id")[
    ["user_id", "event_name", "event_at"]
].nunique(dropna=False).le(1).all().all()

events = raw_events.drop_duplicates("event_id").copy()
assert events["event_id"].is_unique
assert events["event_at"].le(SNAPSHOT).all()

# 3. Ghép event (nhiều) → signup (một), không làm nhân user.
linked = events.merge(
    users[["user_id", "signup_at"]],
    on="user_id", how="left", validate="many_to_one"
)
assert linked["signup_at"].notna().all()
valid = linked.loc[
    linked["event_name"].eq("meaningful_core_action")
    & linked["event_at"].ge(linked["signup_at"] + RETURN_START)
    & linked["event_at"].lt(linked["signup_at"] + RETURN_END)
    & linked["event_at"].le(SNAPSHOT)
].copy()

returning_users = set(valid["user_id"])
assert len(returning_users) == 103

# 4. Định nghĩa theo account, tuần signup UTC.
users["cohort"] = (
    users["signup_at"].dt.normalize()
    - pd.to_timedelta(users["signup_at"].dt.weekday, unit="D")
).dt.strftime("%Y-%m-%d")
users["matured"] = (
    users["signup_at"] + MATURITY <= SNAPSHOT
)
users["observed_return"] = (
    users["user_id"].isin(returning_users)
)
users["matured_return"] = (
    users["matured"] & users["observed_return"]
)

assert int(users["matured"].sum()) == 210
assert int(users["observed_return"].sum()) == 103
assert int(users["matured_return"].sum()) == 97
assert users["cohort"].value_counts().sort_index().tolist() == [
    100, 100, 20, 20
]

# 5. Tổng hợp cohort×channel, đối soát đúng 8 dòng.
by_channel = (
    users.groupby(["cohort", "signup_channel"], sort=True)
    .agg(
        signups=("user_id", "nunique"),
        matured=("matured", "sum"),
        observed=("observed_return", "sum"),
        mature_return=("matured_return", "sum"),
    )
)
for cohort, channel, n, nmat, nobs, nmatret in specs:
    got = by_channel.loc[(cohort, channel)]
    assert list(got) == [n, nmat, nobs, nmatret]

# 6. Một cohort chỉ FINAL khi tuần đã kết thúc và mọi
# tài khoản đều chín. Cohort hiện đang tuyển phải PENDING.
cohort = (
    users.groupby("cohort", sort=True)
    .agg(
        signups=("user_id", "nunique"),
        matured=("matured", "sum"),
        observed=("observed_return", "sum"),
        mature_return=("matured_return", "sum"),
    )
)
week_starts = pd.to_datetime(cohort.index, utc=True)
week_closed = week_starts + pd.Timedelta(days=7) <= SNAPSHOT
all_matured = cohort["matured"].eq(cohort["signups"])
cohort["status"] = np.select(
    [week_closed & all_matured, cohort["matured"].eq(0)],
    ["FINAL", "PENDING"],
    default="PRELIMINARY",
)
cohort["retention_W1_final"] = np.where(
    cohort["status"].eq("FINAL"),
    cohort["mature_return"] / cohort["signups"],
    np.nan,
)
cohort["maturity_coverage"] = (
    cohort["matured"] / cohort["signups"]
)

assert cohort["signups"].tolist() == [100, 100, 20, 20]
assert cohort["matured"].tolist() == [100, 100, 10, 0]
assert cohort["observed"].tolist() == [54, 39, 8, 2]
assert cohort["mature_return"].tolist() == [54, 39, 4, 0]
assert cohort["status"].tolist() == [
    "FINAL", "FINAL", "PRELIMINARY", "PENDING"
]
assert np.isclose(
    cohort.loc["2026-11-23", "retention_W1_final"], 0.54
)
assert np.isclose(
    cohort.loc["2026-11-30", "retention_W1_final"], 0.39
)
assert np.isnan(
    cohort.loc["2026-12-07", "retention_W1_final"]
)
assert np.isnan(
    cohort.loc["2026-12-14", "retention_W1_final"]
)

# 7. Phân rã FINAL cohorts, KHÔNG đưa 07/12,14/12
# vào biểu đồ retention cuối.
final = by_channel.loc[
    ["2026-11-23", "2026-11-30"]
].copy()
final["rate"] = final["mature_return"] / final["signups"]
organic = final.xs("Organic", level="signup_channel")
paid = final.xs("Paid", level="signup_channel")
assert np.allclose(organic["rate"], [0.6, 0.6])
assert np.allclose(paid["rate"], [0.3, 0.3])

w_org = (80 + 30) / 200
w_paid = (20 + 70) / 200
standardized = w_org * organic["rate"] + w_paid * paid["rate"]
assert np.allclose(standardized.to_numpy(), [0.465, 0.465])

observed_change = 0.39 - 0.54
mix_change = (0.30 - 0.80) * (0.60 - 0.30)
assert np.isclose(observed_change, -0.15)
assert np.isclose(mix_change, observed_change)
assert np.isclose(103/240, 0.42916666666666664)
assert np.isclose(97/210, 0.46190476190476193)
assert np.isclose(93/200, 0.465)

# 8. Heuristic ưu tiên: không phải hiệu ứng A/B đã đo.
ideas = pd.DataFrame([
    ("T1", 0.08, 0.45, 8),
    ("T2", 0.05, 0.65, 4),
    ("T3", 0.04, 0.35, 5),
], columns=["id", "planned_uplift", "subjective_q", "days"])
ideas["scenario_per_1000_paid"] = (
    1000 * ideas["planned_uplift"]
)
ideas["heuristic_expected"] = (
    ideas["scenario_per_1000_paid"] * ideas["subjective_q"]
)
ideas["heuristic_per_day"] = (
    ideas["heuristic_expected"] / ideas["days"]
)
assert np.allclose(
    ideas["scenario_per_1000_paid"], [80, 50, 40]
)
assert np.allclose(
    ideas["heuristic_expected"], [36, 32.5, 14]
)
assert np.allclose(
    ideas["heuristic_per_day"], [4.5, 8.125, 2.8]
)
assert ideas.sort_values(
    "heuristic_per_day", ascending=False
)["id"].tolist() == ["T2", "T1", "T3"]

# 9. T1: random Paid account tại signup, primary W1 return ITT.
p0, p1 = 0.30, 0.38
alpha, power = 0.05, 0.80
pbar = (p0 + p1) / 2
zalpha = norm.ppf(1 - alpha/2)
zpower = norm.ppf(power)
n_cont = (
    zalpha*sqrt(2*pbar*(1-pbar))
    + zpower*sqrt(p0*(1-p0) + p1*(1-p1))
)**2 / (p1-p0)**2
assert ceil(n_cont) == 550

# 10. Dữ liệu A/B giả định KHÁC dataset cohort gốc.
n_c = n_t = 600
ret_c, ret_t = 180, 228
p_c, p_t = ret_c/n_c, ret_t/n_t
diff = p_t - p_c
se = sqrt(p_c*(1-p_c)/n_c + p_t*(1-p_t)/n_t)
ci = (
    diff - norm.ppf(0.975)*se,
    diff + norm.ppf(0.975)*se,
)
p_two = 2*norm.sf(abs(diff/se))
assert np.isclose(diff, 0.08)
assert 0.026 < ci[0] < 0.027
assert 0.133 < ci[1] < 0.134
assert 0.003 < p_two < 0.004

print("Cohort×channel:\n", by_channel)
print("Cohort status and final rate:\n", cohort)
print("Standardized retention:\n", standardized)
print("Idea priority:\n", ideas.sort_values(
    "heuristic_per_day", ascending=False
))
print("T1 minimum normal approx / arm:", ceil(n_cont))
print("Hypothetical trial uplift:", diff, "CI:", ci,
      "two-sided p:", p_two)
```

### 11.1. Những gì mã đã kiểm tra và chưa chứng minh

**Có trong ví dụ:** một account/đăng ký, một event hợp lệ dùng cho return, dedup `event_id` cùng nội dung, UTC signup cohort, cửa sổ `[+24h,+168h)`, maturity `+192h`, FINAL/PRELIMINARY/PENDING, decomposition và chuẩn hóa.

**Chưa đủ cho sản xuất:**

- Event nguồn phải có `ingested_at`/watermark xác thực, idempotency, nguồn server đáng tin và quy tắc rollback khi event bị thu hồi.
- Nếu một người có nhiều account, cần định nghĩa đối tượng thống kê và tránh gộp tùy tiện theo cookie/máy dùng chung.
- Nếu có nhiều lần signup hoặc tái kích hoạt tài khoản cũ, phải xác định cohort **first signup** và chính sách reactivation.
- Mất log có thể phụ thuộc arm/kênh, gây **differential measurement bias**; thuật toán không tự sửa được.
- Công thức power giả định độc lập cá thể, không giải quyết clustering, tỉ lệ phân bổ không cân, multiple testing hay peeking.
- `q` trong bảng ưu tiên không được tính từ dữ liệu mà **do người lập kế hoạch giả định**.
- Cần lưu snapshot, metric version, mã truy vấn, định nghĩa kênh, điều kiện eligibility và kết quả kiểm thử trước khi gửi lãnh đạo.

**Không dùng kết quả của script làm dữ liệu thực nghiệm:** nó chỉ tái tạo các con số giả định để người học kiểm toán.

## 12. R cơ bản: tái tạo bảng cohort, chuẩn hóa và cỡ mẫu

Nếu nhóm đang phân tích bằng R, mã `base R` sau tạo lại các tài khoản và event hợp lệ trong bảng minh họa. Để minh bạch, nó dùng **cùng bảng cấu hình tám dòng** và **không có thao tác ngẫu nhiên**, nên không cần seed.

```r
snapshot <- as.POSIXct(
  "2026-12-15 12:00:00",
  format="%Y-%m-%d %H:%M:%S", tz="UTC"
)
specs <- data.frame(
  cohort=rep(
    c("2026-11-23","2026-11-30","2026-12-07","2026-12-14"),
    each=2
  ),
  channel=rep(c("Organic","Paid"), 4),
  signups=c(80,20,30,70,10,10,10,10),
  matured=c(80,20,30,70,5,5,0,0),
  observed=c(48,6,18,21,6,2,1,1),
  mature_return=c(48,6,18,21,3,1,0,0),
  stringsAsFactors=FALSE
)

# 1. Tạo tài khoản và event theo thông số giả định.
user_rows <- list()
event_rows <- list()
ui <- 0L
ei <- 0L
for (k in seq_len(nrow(specs))) {
  z <- specs[k, ]
  n <- z$signups
  nm <- z$matured
  nr <- z$observed
  nrm <- z$mature_return
  return_idx <- c(
    if (nrm>0) seq_len(nrm) else integer(0),
    if (nr>nrm) nm+seq_len(nr-nrm) else integer(0)
  )
  stopifnot(length(return_idx)==nr)
  for (j in seq_len(n)) {
    uid <- sprintf("%s-%s-%03d",
                   z$cohort, substr(z$channel,1,1), j-1)
    # 07/12 và 14/12: 5 người/kênh đăng ký 08h,
    # còn lại lúc 18h. Cohort cũ đều đăng ký 08h.
    hour <- if (
      z$cohort %in% c("2026-11-23","2026-11-30") || j<=5
    ) "08:00" else "18:00"
    when <- as.POSIXct(
      paste(z$cohort, hour),
      format="%Y-%m-%d %H:%M", tz="UTC"
    )
    ui <- ui+1L
    user_rows[[ui]] <- data.frame(
      user_id=uid, cohort=z$cohort,
      channel=z$channel, signup_at=when,
      stringsAsFactors=FALSE
    )

    if (j %in% return_idx) {
      # 14/12 trở lại lúc +25h; kỳ cũ lúc +48h.
      hours <- if (z$cohort=="2026-12-14") 25 else 48
      ei <- ei+1L
      event_rows[[ei]] <- data.frame(
        event_id=paste0("ret-", uid),
        user_id=uid,
        event_name="meaningful_core_action",
        event_at=when+hours*3600,
        stringsAsFactors=FALSE
      )
    }
  }
}
users <- do.call(rbind, user_rows)
events <- do.call(rbind, event_rows)
stopifnot(
  nrow(users)==240,
  !anyDuplicated(users$user_id),
  nrow(events)==103,
  !anyDuplicated(events$event_id)
)

# 2. Merge nhiều event với một account, nhưng không nhân mẫu số.
ev <- merge(
  events, users[,c("user_id","signup_at")],
  by="user_id", all.x=TRUE, sort=FALSE
)
stopifnot(!anyNA(ev$signup_at))
ok <- (
  ev$event_name=="meaningful_core_action" &
  ev$event_at >= ev$signup_at+24*3600 &
  ev$event_at < ev$signup_at+168*3600 &
  ev$event_at <= snapshot
)
returning <- unique(ev$user_id[ok])
stopifnot(length(returning)==103)

users$matured <- (
  users$signup_at+192*3600 <= snapshot
)
users$observed_return <- users$user_id %in% returning
users$mature_return <- users$matured & users$observed_return

# 3. Một dòng mỗi cohort, không coi người chưa chín là thất bại.
users$signups_n <- 1L
users$matured_n <- as.integer(users$matured)
users$observed_n <- as.integer(users$observed_return)
users$mature_return_n <- as.integer(users$mature_return)
cols <- c("signups_n","matured_n","observed_n","mature_return_n")
cohort <- aggregate(
  users[,cols], by=list(cohort=users$cohort), FUN=sum
)
cohort <- cohort[order(cohort$cohort), ]
names(cohort)[2:5] <- c(
  "signups","matured","observed","mature_return"
)

# Cohort đã kết thúc tuần đăng ký chưa?
cohort_start <- as.POSIXct(
  paste(cohort$cohort, "00:00"),
  format="%Y-%m-%d %H:%M", tz="UTC"
)
closed <- cohort_start+7*24*3600 <= snapshot
all_matured <- cohort$matured==cohort$signups
cohort$status <- ifelse(
  closed & all_matured, "FINAL",
  ifelse(cohort$matured==0, "PENDING", "PRELIMINARY")
)
cohort$rate_final <- ifelse(
  cohort$status=="FINAL",
  cohort$mature_return/cohort$signups,
  NA_real_
)

stopifnot(
  all(cohort$signups==c(100,100,20,20)),
  all(cohort$matured==c(100,100,10,0)),
  all(cohort$observed==c(54,39,8,2)),
  all(cohort$mature_return==c(54,39,4,0)),
  identical(cohort$status,
            c("FINAL","FINAL","PRELIMINARY","PENDING")),
  abs(cohort$rate_final[1]-0.54)<1e-12,
  abs(cohort$rate_final[2]-0.39)<1e-12,
  all(is.na(cohort$rate_final[3:4]))
)

# 4. Mẫu kênh và chuẩn hóa trên hai cohort FINAL.
by_channel <- aggregate(
  users[,cols],
  by=list(cohort=users$cohort, channel=users$channel),
  FUN=sum
)
names(by_channel)[3:6] <- c(
  "signups","matured","observed","mature_return"
)
final <- by_channel[
  by_channel$cohort %in% c("2026-11-23","2026-11-30"), ]
final$rate <- final$mature_return/final$signups
organic <- final[final$channel=="Organic", ]
paid <- final[final$channel=="Paid", ]
organic <- organic[order(organic$cohort), ]
paid <- paid[order(paid$cohort), ]
stopifnot(
  all(abs(organic$rate-0.60)<1e-12),
  all(abs(paid$rate-0.30)<1e-12)
)
worg <- sum(organic$signups)/200   # 110/200 = 0,55
wpaid <- sum(paid$signups)/200     #  90/200 = 0,45
standardized <- worg*organic$rate + wpaid*paid$rate
stopifnot(all(abs(standardized-0.465)<1e-12))

# 5. Power xấp xỉ 30% -> 38%, alpha=0,05 hai phía.
p0 <- 0.30
p1 <- 0.38
alpha <- 0.05
power <- 0.80
pbar <- (p0+p1)/2
za <- qnorm(1-alpha/2)
zb <- qnorm(power)
n_cont <- (
  za*sqrt(2*pbar*(1-pbar)) +
  zb*sqrt(p0*(1-p0)+p1*(1-p1))
)^2/(p1-p0)^2
stopifnot(ceiling(n_cont)==550)

# 6. Đọc bảng A/B khác, chỉ là kết quả minh họa.
pc <- 180/600
pt <- 228/600
delta <- pt-pc
se <- sqrt(pc*(1-pc)/600 + pt*(1-pt)/600)
ci <- delta + c(-1,1)*qnorm(0.975)*se
p_two <- 2*pnorm(-abs(delta/se))
stopifnot(
  abs(delta-0.08)<1e-12,
  ci[1]>0.026 && ci[1]<0.027,
  ci[2]>0.133 && ci[2]<0.134,
  p_two>0.003 && p_two<0.004
)

print(cohort)
print(final)
cat("Standardized W1 retention:", standardized, "\n")
cat("Cỡ mẫu xấp xỉ T1/arm:", ceiling(n_cont), "\n")
cat("A/B mô phỏng: chênh", delta, "CI", ci, "p", p_two, "\n")
```

**Nhắc lại:** Python và R có thể đối chiếu kết quả số học trong ví dụ, nhưng **không thể chứng minh các giả thuyết cơ chế bằng cách chạy lại cùng dữ liệu mô phỏng**. Để có bằng chứng nhân quả, phải thực hiện và kiểm toán thử nghiệm thật theo mục 8–10.

## 13. SQL minh họa: giữ đúng mẫu số signup khi đo W1 return

Một sai lầm SQL phổ biến là `INNER JOIN` tài khoản đăng ký với bảng event meaningful rồi `COUNT(*)`. Người **không quay lại** biến mất, còn người có nhiều event có thể được nhân dòng.

Tại hệ thống thật, nên có:

- `canonical_signups`: một dòng **first valid signup** mỗi account, giữ `signup_at`, `signup_channel_at_signup` và eligibility;
- `canonical_events`: event ID đã dedup, có `user_id`, `event_name`, `event_at`, `ingested_at`, loại trừ event lỗi;
- `data_watermark` hoặc cam kết completeness rằng nguồn đã đủ cho cửa sổ và grace đã chốt.

Sau đây là **PostgreSQL minh họa** theo thiết kế khóa account/cohort của bài, dùng tham số `:snapshot_utc` có kiểu `timestamptz`. `192 giờ` được dùng để tránh mập mờ “ngày lịch” tại các múi giờ DST; tuần signup được tính theo **UTC**:

```sql
-- Bảng upstream đã bảo đảm một first signup hợp lệ / user_id.
-- Các CTE dùng một event hợp lệ đã dedup / event_id.
-- Source completeness và quyền xử lý dữ liệu phải được
-- kiểm chứng ngoài query; 24h grace là giả định bài học.
WITH eligible_signups AS (
    SELECT
        user_id,
        signup_at,
        signup_channel_at_signup AS signup_channel,
        DATE_TRUNC(
            'week', signup_at AT TIME ZONE 'UTC'
        )::date AS signup_week_utc
    FROM canonical_signups
    WHERE signup_at <= :snapshot_utc
      AND is_eligible = TRUE
),
per_account AS (
    SELECT
        s.user_id,
        s.signup_week_utc,
        s.signup_channel,
        (
            s.signup_at + INTERVAL '192 hours'
        ) <= :snapshot_utc AS matured,
        EXISTS (
            SELECT 1
            FROM canonical_events e
            WHERE e.user_id = s.user_id
              AND e.event_name = 'meaningful_core_action'
              AND e.event_at >= s.signup_at
                                + INTERVAL '24 hours'
              AND e.event_at < s.signup_at
                               + INTERVAL '168 hours'
              AND e.event_at <= :snapshot_utc
        ) AS observed_return
    FROM eligible_signups s
),
by_cohort AS (
    SELECT
        signup_week_utc,
        COUNT(*) AS signups,
        COUNT(*) FILTER (WHERE matured) AS matured,
        COUNT(*) FILTER (
            WHERE observed_return
        ) AS observed,
        COUNT(*) FILTER (
            WHERE matured AND observed_return
        ) AS mature_return,
        (
            signup_week_utc + INTERVAL '7 days'
        ) <= (
            :snapshot_utc AT TIME ZONE 'UTC'
        ) AS week_closed
    FROM per_account
    GROUP BY signup_week_utc
)
SELECT
    signup_week_utc,
    signups, matured, observed, mature_return,
    CASE
        WHEN week_closed AND matured=signups THEN 'FINAL'
        WHEN matured=0 THEN 'PENDING'
        ELSE 'PRELIMINARY'
    END AS status,
    CASE
        WHEN week_closed AND matured=signups
            THEN mature_return::numeric / NULLIF(signups,0)
        ELSE NULL
    END AS retention_W1_final
FROM by_cohort
ORDER BY signup_week_utc;
```

**Kết quả mong đợi nếu nguồn khớp bộ dữ liệu minh họa:**

```text
signup_week   signups matured observed mature_return status       W1_final
2026-11-23       100     100       54            54 FINAL        0.54
2026-11-30       100     100       39            39 FINAL        0.39
2026-12-07        20      10        8             4 PRELIMINARY  NULL
2026-12-14        20       0        2             0 PENDING      NULL
```

### 13.1. Những điều cần kiểm khi chuyển sang production

- `canonical_signups` phải có **một hàng mỗi user_id** hoặc xử lý theo grain được chốt. Nếu có nhiều signup/trial cho một tài khoản, phải định nghĩa “mới” hoặc “tái kích hoạt” trước.
- `canonical_events` phải thực sự có **event hợp lệ**; `EXISTS` bảo vệ việc nhiều event trong cùng account làm phình tử số.
- Không được dùng `event_at` từ client sai đồng hồ để suy ra cửa sổ; cần chính sách event-time, timezone và late arrival.
- `is_eligible` phải được xác định **trước khi nhìn outcome**, không loại người không quay lại hoặc người gặp lỗi sau signup.
- Nếu có user dùng chung thiết bị, identity mapping phải có cơ sở; không gán cookie mặc định cho tài khoản đăng nhập gần nhất.
- Tuần signup **chưa khép lại** không được gắn FINAL dù một phần người có đủ 192 giờ (thiết kế khác có thể dùng daily cohort).
- `status=FINAL` trong query chỉ hợp lệ khi **watermark/ingestion completeness đã được audit ở ngoài**; nếu nguồn lỗi, phải đổi trạng thái sang **DATA_ISSUE** qua lớp kiểm soát.
- Khi chạy A/B, lấy **variant assignment từ hệ thống random**, không suy luận variant từ sự kiện màn hình hoặc kênh tiếp thị.

### 13.2. Những phép đối soát luôn cần

```text
RAW → CANONICAL:
  event_id duy nhất sau quy tắc dedup; audit conflict.
  signup user_id duy nhất theo cohort được giao.

CANONICAL → COHORT:
  SUM(signups) = 240.
  SUM(matured) = 210.
  SUM(observed) = 103.
  SUM(mature_return) = 97.
  Không có mature_return > matured hoặc > observed.

COHORT → INTERPRETATION:
  FINAL 23/11: 54/100 = 54%.
  FINAL 30/11: 39/100 = 39%.
  PRELIMINARY/PENDING: retention_W1_final IS NULL.

CHANNEL MIX:
  Organic FINAL: 48/80 = 18/30 = 60%.
  Paid FINAL:    6/20  = 21/70 = 30%.
  Standardized 55/45: 46,5% cho cả hai.

EXPERIMENT:
  COUNT assignment theo arm trên user_id, không theo event.
  Primary ITT gồm người không mở onboarding hoặc không return.
```

## 14. Từ kết quả phân tích đến bản khuyến nghị cho stakeholder

Một phát hiện chỉ hữu ích khi nối được **bằng chứng → câu hỏi còn thiếu → hành động → tiêu chí học hỏi**. Mẫu memo có thể ngắn mà không làm mất sự thận trọng:

### 14.1. Mẫu khuyến nghị dựa trên dữ liệu của bài

> **Phát hiện:** W1 meaningful return giảm từ **54% xuống 39%** giữa hai cohort signup FINAL, chênh **-15 pp**.  
> **Chẩn đoán:** Organic giữ **60%**, Paid giữ **30%** trong cả hai cohort; Paid tăng từ **20% lên 70%** tỷ trọng signup. Chuẩn hóa về cùng cơ cấu 55% Organic/45% Paid cho **46,5% ở cả hai cohort**. Do đó chênh lệch tổng trong dữ liệu minh họa **phù hợp hoàn toàn với thay đổi cơ cấu**, chưa cho thấy sự suy giảm trong từng kênh.  
> **Điểm chưa biết:** Paid retention thấp có thể do ý định người dùng, kỳ vọng từ quảng cáo, onboarding, sự khác biệt thiết bị hoặc dữ liệu tracking; **chưa có bằng chứng nhân quả**.  
> **Hành động ngắn hạn:** kiểm nguồn sự kiện, phân rã Paid theo campaign/platform và xem đường tới giá trị đầu.  
> **Đề xuất thử nghiệm:** T1 hướng dẫn đạt giá trị đầu cho Paid, random tại signup; primary ITT là W1 meaningful return; planning `30%→38%`, cần sơ bộ **550 tài khoản/arm**.  
> **Giới hạn:** với khoảng 70 Paid signup/tuần, tuyển mẫu có thể cần khoảng 16 tuần; uplift và xác suất thành công **chỉ là giả định**, cần xác minh tính khả thi trước khi triển khai.

**Không viết:** “Quảng cáo Paid làm retention giảm, nên cắt 50% ngân sách Paid.” Từ dữ liệu hiện tại chỉ thấy **khác biệt và biến động cơ cấu**, không có bằng chứng rằng kênh Paid **gây** retention thấp. Đánh giá ngân sách cần xét **chi phí thu hút, quy mô người dùng, LTV, giá trị mỗi người được giữ, biên đóng góp và hiệu ứng ngân sách biên**, không chỉ tỷ lệ retention.

### 14.2. Decision log cho mỗi đề xuất

| Trường | Cần ghi |
|:--|:--|
| **Metric version** | W1 meaningful return `[+24h,+168h)`, signup UTC, grace 24h. |
| **Nguồn và thời điểm** | Snapshot/watermark, định nghĩa Organic/Paid, filter eligibility. |
| **Phát hiện** | Chênh raw, chênh trong kênh, phân rã mix, CI nếu phù hợp. |
| **Giả thuyết** | Cơ chế cần kiểm, giải thích cạnh tranh và bằng chứng hiện có. |
| **Ước lượng** | Scenario effect, mẫu số Paid, q heuristic, chi phí/rủi ro. |
| **Thiết kế** | Eligibility, randomization trigger, arm, primary, MDE, cỡ mẫu, thời hạn. |
| **Guardrails** | Định nghĩa và ngưỡng an toàn được chốt trước. |
| **Quy tắc quyết định** | Go/no-go, xét CI và giá trị thực, rollout có giám sát. |
| **Trạng thái** | Cần thu thập bằng chứng, sẵn sàng test, đang tuyển, dữ liệu chưa chín, hoàn thành. |

Lưu tài liệu bằng **phiên bản**; nếu sau này định nghĩa “meaningful action” đổi, không vẽ hai series cũ/mới lên cùng đường retention mà không thông báo hoặc backfill theo cùng định nghĩa được phép.

## 15. Sai lầm thường gặp khi chuyển retention thành quyết định

| Sai lầm | Hậu quả | Cách sửa |
|:--|:--|:--|
| Xem retention của cohort mới đang tuyển là FINAL | Đường retention giảm ảo do right-censoring. | Gắn `matured`, watermark và trạng thái FINAL/PRELIMINARY/PENDING. |
| Gọi W1 return là exact D7 retention | Hai cửa sổ khác nhau, kết quả không so sánh được. | Ghi rõ `[+24h,+168h)` và thời điểm chốt. |
| Lấy số event return làm số người retained | Một người nhiều event làm tăng tử số. | Đếm tài khoản duy nhất có ít nhất một event hợp lệ. |
| Dùng thiết bị/cookie làm user | Gộp người chung máy hoặc tách một người đa thiết bị. | Chốt account ID từ nguồn đáng tin, audit identity. |
| Tỷ lệ tổng giảm ⇒ trong mọi kênh đều giảm | Bỏ qua thay đổi acquisition mix. | Phân rã theo kênh và chuẩn hóa trọng số. |
| Paid retention thấp ⇒ Paid campaign gây churn | Chỉ có tương quan và selection trước signup. | Kiểm intent/cohort/campaign/UX, dùng thiết kế nhân quả đúng quần thể. |
| Dùng chuẩn hóa để “xóa” KPI vận hành thật | Có thể che tác động thực tới tổng số tài khoản retained. | Báo **cả raw và standardized**, giải thích câu hỏi mỗi số. |
| Ưu tiên ý tưởng bằng kích thước drop-off | Bước có nhiều người rơi chưa chắc can thiệp hiệu quả. | Tính impact có điều kiện, bằng chứng, chi phí và guardrails. |
| Gọi `q` chủ quan là p-value/power | Tạo vẻ chính xác khoa học không có căn cứ. | Gắn nhãn heuristic và phân tích độ nhạy. |
| Chọn một segment theo kết quả hậu nghiệm rồi làm primary | Multiple testing/selection làm phóng đại uplift. | Chốt nhóm và giả thuyết trước, coi phân tích khám phá là khám phá. |
| Random tại signup nhưng chỉ phân tích người hoàn thành onboarding | Post-treatment selection bias. | Giữ **ITT theo assignment**. |
| Chỉ đo D0 activation và tuyên bố tăng W1 | Proxy có thể tăng trong khi retention không đổi. | Primary W1 meaningful return, D0 làm secondary. |
| Dừng thử nghiệm khi thấy p<0,05 giữa chừng | Tăng false positive nếu không có sequential design. | Chốt kỳ tuyển/điểm phân tích hoặc dùng quy tắc tuần tự hợp lệ. |
| P-value nhỏ ⇒ triển khai bất chấp crash/complaints | Tác động xấu không được cân nhắc. | Guardrail có ngưỡng chặn thực sự. |
| P-value lớn ⇒ không có tác động | Thiếu mẫu có thể tạo CI rộng. | Đọc CI, MDE/power; thiết kế equivalence riêng nếu cần. |
| Ngoại suy 70 Paid/tuần thành hiệu ứng cả năm chắc chắn | Không xét mùa vụ, budget, volume, thay đổi cohort. | Dùng kịch bản traffic và độ nhạy, theo dõi rollout. |
| Thay đổi định nghĩa kênh hoặc event giữa kỳ | Chênh phản ánh lỗi schema, không phải người dùng. | Lưu `metric_version`, QA và backfill nhất quán. |

## 16. Quy trình thực hành: từ nhận tín hiệu tới thử nghiệm

1. **Khóa mục tiêu:** retention nào có giá trị kinh doanh và trong quần thể nào?
2. **Định nghĩa metric:** sự kiện có giá trị, `signup_at`, cohort, cửa sổ, ID, bộ lọc hợp lệ, thời hạn và watermark.
3. **Tạo bảng account-level:** một dòng mỗi account đủ điều kiện, chặn event lặp và identity conflicts.
4. **Kiểm độ chín:** không cho cohort chưa đủ follow-up thành một điểm FINAL trên chart.
5. **Đối soát số học:** signups, matured, observed return, matured return, retention theo từng cohort.
6. **Phân đoạn theo thuộc tính trước outcome:** acquisition channel, platform, region hoặc plan tại signup.
7. **Định lượng mix effect:** báo raw và standardized, không chỉ nhìn tổng.
8. **Liệt kê giả thuyết cơ chế:** mỗi giả thuyết có dấu hiệu hỗ trợ và giải thích thay thế.
9. **Thu thập chứng cứ độc lập:** QA log, kiểm UI, interviews, support, path analysis và nghiên cứu cơ chế hợp lệ.
10. **Ước lượng impact và ưu tiên:** uplift scenario, traffic đủ điều kiện, confidence heuristic, ngày công, giá trị và rủi ro.
11. **Thiết kế thí nghiệm:** randomization unit/trigger, control/treatment, ITT primary, MDE, power, sample feasibility, guardrails và stopping rule.
12. **Thực thi và QA:** assignment, SRM, exposure, event integrity, missing data, maturity và privacy.
13. **Phân tích khi outcome chín:** estimate, CI, p-value theo thiết kế, giá trị kinh doanh và guardrail.
14. **Quyết định có ghi nhận:** rollout, thử tiếp, thu thập thêm dữ liệu hoặc bác bỏ cơ chế; theo dõi nhiều cohort sau triển khai.

**Nguyên tắc:** “Chưa đủ chứng cứ để kết luận” là một kết quả phân tích hợp lệ. Nó thường dẫn tới một hành động **đúng hơn**, như audit dữ liệu hoặc nghiên cứu cơ chế nhỏ, thay vì một thay đổi sản phẩm tốn kém.

## 17. Bài tập tự kiểm tra

**Tình huống khác, độc lập với ví dụ 240 tài khoản:** một ứng dụng đặt dịch vụ có hai signup cohort **đã chín hoàn toàn**, mỗi cohort **100 tài khoản**, retention định nghĩa như trong mục 2.

| Cohort | Organic: signup | Organic: return | Paid: signup | Paid: return |
|:--|--:|--:|--:|--:|
| **Tuần A** | **70** | **42** | **30** | **12** |
| **Tuần B** | **30** | **18** | **70** | **28** |

Đội đang xem xét hai thử nghiệm **chỉ nhắm tài khoản Paid mới đăng ký**:

| Ý tưởng | Mức tăng W1 retention Paid giả định | `q` chủ quan | Ngày công |
|:--|--:|--:|--:|
| **X — Hướng dẫn tương tác** | **+8 pp** | **50%** | **5** |
| **Y — Checklist ngữ cảnh** | **+5 pp** | **60%** | **3** |

Cho rằng hiệu ứng của mỗi ý tưởng, **nếu đạt kịch bản**, chỉ thay đổi retention Paid, giữ nguyên Organic và cơ cấu signup. Dùng heuristic “thành công đúng uplift” với `q`, “không thành công” uplift bằng 0. Đơn vị impact là tài khoản meaningful return tăng thêm **trên 1.000 Paid signup**, không phải người thật được định danh ngoài tài khoản.

**Câu hỏi:**

1. Tính retention Organic, Paid và toàn cohort cho tuần A, B. Mức thay đổi raw của toàn cohort bằng bao nhiêu điểm phần trăm?
2. Trong từng kênh có retention xấu đi không? Giải thích mức thay đổi tổng theo cơ cấu.
3. Nếu chuẩn hóa cả hai cohort về **50% Organic / 50% Paid**, retention chuẩn hóa là bao nhiêu mỗi tuần? Có cần “sửa” retention raw để báo bằng con số chuẩn hóa không?
4. Nếu X thật sự làm Paid tăng từ mức đang thấy lên mức mục tiêu, retention toàn cohort B dự kiến bằng bao nhiêu theo mô hình? Tăng bao nhiêu tài khoản **kỳ vọng trên 100 signup** của tuần B?
5. Tính số tài khoản return tăng thêm trên **1.000 Paid signup** nếu X/Y đạt kịch bản; nhân `q` rồi chia ngày công. Ý tưởng nào được ưu tiên nếu mục tiêu là **hiệu quả heuristic/ngày công**? Ý tưởng nào có uplift kịch bản lớn hơn?
6. Một đồng nghiệp nói: “Paid thấp hơn Organic nên cần bỏ hẳn Paid; số liệu chứng minh quảng cáo gây churn.” Bạn sẽ chỉnh lại câu kết luận thế nào?
7. Nếu random X **tại signup của Paid**, định nghĩa primary ITT, thời hạn outcome và **hai guardrails**. Tại sao không chỉ phân tích người đã hoàn tất tutorial?
8. Với baseline Paid 40% và kịch bản X 48%, áp công thức hai tỷ lệ độc lập, `\alpha=0,05` hai phía, power 80%; cần khoảng bao nhiêu tài khoản **mỗi arm**? Với 70 Paid signup/tuần và phân 1:1, cần tuyển khoảng bao nhiêu tuần, chưa kể chờ outcome?
9. Nếu một cohort mới chỉ có một nửa tài khoản đã hết W1+grace, nhưng có nhiều người đã quay lại, phải báo trạng thái gì? Có được ghi tỷ lệ final bằng “return observed / all current signup” không?
10. Viết một đoạn 2–4 câu gồm **phát hiện, giới hạn nguyên nhân, đề xuất thử nghiệm và điều kiện triển khai**.

### 17.1. Đáp án tự đối chiếu

**1–2. Retention trong từng kênh và toàn cohort:**

```text
Tuần A:
  Organic: 42/70 = 60%.
  Paid:    12/30 = 40%.
  Tổng:    (42+12)/(70+30) = 54/100 = 54%.

Tuần B:
  Organic: 18/30 = 60%.
  Paid:    28/70 = 40%.
  Tổng:    (18+28)/(30+70) = 46/100 = 46%.

Chênh raw tuần B − tuần A = −8 điểm phần trăm.
```

Retention **trong Organic 60% không đổi** và **trong Paid 40% không đổi**. Cơ cấu Paid tăng từ **30% tới 70%**:

\[
\Delta R_{\mathrm{mix}}
=(0,30-0,70)\times(0,60-0,40)
=-0,40\times0,20=-0,08.
\]

Tức **giảm 8 pp** được giải thích hoàn toàn bởi mix trong số liệu bài tập, **không phải bằng chứng từng kênh kém đi**.

**3. Chuẩn hóa 50%/50%:**

\[
R_A^{\mathrm{std}}=R_B^{\mathrm{std}}
=0,50(0,60)+0,50(0,40)=0,50.
\]

Hai cohort cùng **50% standardized**. Vẫn phải báo **54% và 46% raw** vì đó là tỷ lệ thực theo cơ cấu người dùng; standardized trả lời câu hỏi phản thực về **cùng trọng số kênh**.

**4. Giả định X đạt kịch bản:**

```text
Paid: 40% → 48% (+8 pp).
Organic: giữ 60%.
Cohort B có 30% Organic, 70% Paid.
R_B mới theo mô hình = 0,30×0,60 + 0,70×0,48
                   = 0,516 = 51,60%.
Tăng so với baseline 46%: +5,60 pp.
Quy mô 100 signup → +5,6 tài khoản quay lại kỳ vọng
theo mô hình (kết quả thực là số nguyên).
```

**5. Xếp ý tưởng theo heuristic:**

| Ý tưởng | Nếu đạt kịch bản / 1.000 Paid | `q` | Tăng heuristic / 1.000 Paid | Ngày công | Tăng heuristic/ngày công |
|:--|--:|--:|--:|--:|--:|
| **X** | **80** | 50% | **40** | **5** | **8** |
| **Y** | **50** | 60% | **30** | **3** | **10** |

Nếu đánh giá **heuristic trên ngày công**, **Y** đứng đầu. Nếu nhìn **uplift khi đạt kịch bản**, **X** lớn hơn. Đây không phải bằng chứng Y có tác động nhân quả cao hơn; `q` và uplift đều là giả định.

**6. Sửa kết luận sai:**

> “Hai cohort có retention tổng 54% và 46%, còn retention trong từng kênh giữ 60% Organic và 40% Paid. Sự tăng tỷ trọng Paid giải thích chênh lệch tổng theo số liệu mô tả; điều đó **không chứng minh kênh Paid gây churn**. Trước khi đổi ngân sách cần kiểm chất lượng nguồn, chi phí thu hút, LTV, cơ chế người dùng và thử nghiệm phù hợp.”

**7. Kế hoạch X:** random **account Paid ngay tại signup**, phân 1:1, primary ITT là tỷ lệ có ≥1 meaningful core action trong `[signup+24h,signup+168h)` trên **mọi tài khoản đã được phân hợp lệ**, chờ thêm grace và watermark. Guardrails có thể gồm **tỷ lệ lỗi tạo lịch**, **crash/latency**, **support tickets** hoặc vấn đề accessibility. Nếu chỉ giữ người hoàn thành tutorial, điều kiện này chịu ảnh hưởng treatment **sau randomization**, tạo nguy cơ selection bias.

**8. Cỡ mẫu và feasibility:** với `p_0=0,40`, `p_1=0,48`, cùng công thức normal:

```text
n_arm ≈ 603,18.
Làm tròn lên: 604 Paid account/arm.
Tổng ≈ 1.208 tài khoản được random.

70 Paid signup/tuần ÷ 2 = 35 account/arm/tuần.
604/35 ≈ 17,26 tuần tuyển.
Lập kế hoạch khoảng 18 tuần tuyển,
chưa kể thời gian chờ kết quả đủ W1+grace.
```

Con số xấp xỉ còn phụ thuộc unit random, dữ liệu, guardrail, attrition, số lần kiểm định và tính ổn định của volume.

**9. Cohort chưa chín:** báo **PRELIMINARY**, hiển thị số signup hiện thấy, matured, observed return và **NULL cho tỷ lệ W1 FINAL**. `Observed/all current signups` có thể là một chỉ số snapshot phụ với nhãn rõ nhưng **không** phải tỷ lệ giữ chân cuối cùng.

**10. Mẫu kết luận ngắn:**

> “Retention W1 tổng của hai cohort FINAL giảm từ 54% còn 46%, nhưng Organic giữ 60% và Paid giữ 40%; mức giảm phù hợp với thay đổi cơ cấu kênh. Chưa có bằng chứng quảng cáo gây churn hoặc onboarding là nguyên nhân. Nên audit dữ liệu và nghiên cứu cơ chế ở Paid, sau đó thử X hoặc Y bằng random account tại signup, primary W1 ITT đã đủ hạn. Quyết định rollout dựa trên uplift thực và guardrails, không dựa riêng vào kịch bản.”

### 17.2. Python ngắn để tự kiểm tra phép tính bài tập

```python
from math import ceil, sqrt
from scipy.stats import norm

# Dữ liệu bài tập: hai cohort FINAL.
org_A, paid_A = (70, 42), (30, 12)
org_B, paid_B = (30, 18), (70, 28)
ret_A = (org_A[1]+paid_A[1])/(org_A[0]+paid_A[0])
ret_B = (org_B[1]+paid_B[1])/(org_B[0]+paid_B[0])
assert abs(ret_A-0.54)<1e-12
assert abs(ret_B-0.46)<1e-12

p_org_A = org_A[1]/org_A[0]
p_org_B = org_B[1]/org_B[0]
p_paid_A = paid_A[1]/paid_A[0]
p_paid_B = paid_B[1]/paid_B[0]
assert (p_org_A,p_org_B,p_paid_A,p_paid_B) == (
    0.6,0.6,0.4,0.4
)
assert abs(0.5*p_org_A+0.5*p_paid_A-0.50)<1e-12
assert abs(0.5*p_org_B+0.5*p_paid_B-0.50)<1e-12

X = 1000*0.08
Y = 1000*0.05
heuristic_X = X*0.50
heuristic_Y = Y*0.60
assert (X,Y,heuristic_X,heuristic_Y) == (80,50,40,30)
assert heuristic_X/5 == 8
assert heuristic_Y/3 == 10
assert abs(.3*.6+.7*.48-.516)<1e-12

p0,p1=.4,.48
za=norm.ppf(.975)
zb=norm.ppf(.80)
pbar=(p0+p1)/2
n=(
    za*sqrt(2*pbar*(1-pbar)) +
    zb*sqrt(p0*(1-p0)+p1*(1-p1))
)**2/(p1-p0)**2
assert ceil(n)==604
print("Raw A/B:",ret_A,ret_B,"standardized:",.5)
print("Heuristic/day X/Y:",8,10)
print("X planned n/arm:",ceil(n))
```

## 18. Checklist trước khi đề xuất hoặc công bố cải thiện retention

- [ ] **Retention metric** có đơn vị, hành vi đủ giá trị, cửa sổ thời gian và timezone rõ ràng; không dùng “D7/W1” mơ hồ.
- [ ] Chỉ dùng **first valid signup** theo account và quy tắc eligibility đã chốt; không trộn cookie/thiết bị với người.
- [ ] `event_id` đã kiểm trùng, core action không phải event tự động và mapping đúng account.
- [ ] `event_at`, `ingested_at`, watermark và grace được kiểm soát; test ranh giới `+24h`, `+168h`.
- [ ] Một tài khoản nhiều lần return vẫn đóng **1** vào tử số nhị phân W1.
- [ ] Chỉ cohort đã **kết thúc kỳ signup và mọi account chín** mới báo retention FINAL.
- [ ] Cohort PRELIMINARY/PENDING có tỷ lệ cuối **NULL**, không điền 0 hoặc dùng snapshot rate không nhãn.
- [ ] Đã công bố **signups, matured, observed, matured-return** cùng tỷ lệ.
- [ ] Đã phân rã theo **kênh/nhóm có trước outcome** để phát hiện thay đổi cơ cấu.
- [ ] Nếu chuẩn hóa, **trọng số tham chiếu cố định** được nêu; giữ cả tỷ lệ raw để không che thực tế vận hành.
- [ ] Có phân biệt **thay đổi tổng do mix** với **thay đổi trong từng nhóm**, không tự quy nhân quả.
- [ ] Mọi khuyến nghị đều có **giả thuyết cơ chế, chứng cứ hỗ trợ, giải thích thay thế** và việc cần kiểm tra.
- [ ] Uplift scenario, confidence heuristic, chi phí và rủi ro được ghi là **giả định** khi chưa có thí nghiệm.
- [ ] Ý tưởng được xếp theo **mục tiêu ra quyết định đã định** (impact tổng, impact/ngày công, tính khả thi, mức rủi ro).
- [ ] Thí nghiệm có **eligibility, randomization unit/trigger, control/treatment, primary ITT và quần thể suy luận** cụ thể.
- [ ] Không lọc primary analysis theo **hành vi hình thành sau randomization** như hoàn tất onboarding/exposure.
- [ ] Cỡ mẫu dùng **MDE thực sự có ý nghĩa, alpha, power và variance/unit phù hợp**, có tính feasibility theo traffic.
- [ ] Đã kiểm **SRM, arm leakage, tính toàn vẹn outcome, maturity và thiếu dữ liệu khác nhau giữa arm**.
- [ ] Có **guardrail với ngưỡng chặn**, không thay primary retention bằng chỉ số proxy sau khi thấy kết quả.
- [ ] Báo kết quả thật bằng **ước lượng, CI, kiểm định theo thiết kế, tác động kinh doanh và rủi ro**, không chỉ “thắng/thua”.
- [ ] Khi rollout, tiếp tục theo dõi **nhiều cohort, phân khúc và chất lượng người dùng**, tránh ngoại suy không kiểm chứng.
- [ ] Lưu **snapshot dữ liệu, mã, metric version, trọng số chuẩn hóa, assumption log và experiment plan** để có thể tái tạo.

**Ghi nhớ:** Khi retention tổng giảm, điều đầu tiên cần làm là **kiểm định nghĩa và độ chín**, sau đó phân rã theo **cohort và cơ cấu người dùng**. Trong ví dụ, mức giảm **54%→39%** không phản ánh suy giảm trong Organic hay Paid, mà do tỷ trọng Paid tăng mạnh. Từ phát hiện ấy, một nhà phân tích DATA_ANALYTICS không nên lập tức “sửa onboarding” hay “cắt Paid”; thay vào đó hãy ghi **giả thuyết có thể bác bỏ, bằng chứng chưa có, impact giả định và rủi ro**, rồi thiết kế thử nghiệm với **mẫu số ITT, outcome W1 đủ hạn và guardrails**. Một khuyến nghị tốt nói rõ **ta biết gì, chưa biết gì và thử nghiệm nào sẽ giúp quyết định bước tiếp theo**.

