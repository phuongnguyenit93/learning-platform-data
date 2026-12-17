# Phân biệt hành động có thể triển khai với giả thuyết cần thử nghiệm thêm

> **Nguyên tắc cốt lõi:** Không phải phát hiện nào có số liệu cũng đủ cơ sở để triển khai một thay đổi cho người dùng. Hãy phân biệt **sự cố/quy tắc đã được xác minh cần sửa**, **can thiệp có hiệu quả nhân quả chưa biết cần thử nghiệm**, và **vấn đề chưa đủ dữ liệu cần điều tra**. Một khuyến nghị tốt nêu rõ *bằng chứng hiện có chứng minh điều gì*, *chưa chứng minh điều gì*, *hành động an toàn có thể làm ngay*, *điều kiện để thử hoặc mở rộng*, cùng **owner, hạn, KPI, guardrail và kế hoạch rollback**.

Bài nằm trong chương **Khuyến nghị có căn cứ** của module **DATA_ANALYTICS**. Theo phạm vi module, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Bài này đặt trọng tâm vào bước **từ bằng chứng đến quyết định**, chứ không xem việc tạo dashboard, p-value hay một mô hình dự báo là quyết định cuối cùng.

**Phạm vi và tính trung thực:** Toàn bộ ticket, lịch hẹn, tỷ lệ, chi phí, mốc ngày và ví dụ thử nghiệm dưới đây là **dữ liệu tổng hợp do bài học tạo**, không phải hoạt động thật của doanh nghiệp. Những phép tính số đã ghi trong bài đều suy ra từ các bảng/giả định được nêu. Mã Python, R và SQL là ví dụ thực hành, **không được chạy tại bước biên soạn**. Tình huống quan sát lịch sử và tình huống pilot giả định trong tương lai **độc lập về mẫu**; không cộng các kỳ hoặc gán pilot là kết quả đã xảy ra.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **finding**, **giải thích mô tả**, **giả thuyết nhân quả**, **khuyến nghị vận hành** và **quyết định triển khai**.
2. Phân loại đề xuất thành **sửa lỗi đã xác minh**, **thu thập chứng cứ**, **thử nghiệm có kiểm soát**, **triển khai có điều kiện**, hoặc **chưa hành động**.
3. Viết *evidence statement* có nguồn, grain, thời gian, mẫu số, độ lớn, mức chắc chắn và ngoại lệ.
4. Nhận diện **selection bias/confounding** trong dữ liệu quan sát; không gọi mối liên hệ nhắc lịch–đến xem là tác động nhân quả.
5. Đối soát **630 sự kiện thô và 600 lịch hẹn duy nhất**, nhận biết 30 bản ghi kỹ thuật trùng và điều kiện triển khai bản sửa an toàn.
6. Tính tỷ lệ khách đến xem trong nhóm có/không nhận nhắc lịch và sau khi phân tầng theo tình trạng xác thực.
7. Thiết kế một thử nghiệm **randomized, phân tầng và đo theo intent-to-treat (ITT)** với outcome, ngưỡng hiệu quả kinh tế, guardrails và lịch chốt.
8. Diễn giải một pilot giả định có **lift quan sát +3 điểm phần trăm**, interval bất định rộng và kỳ vọng hiệu quả kinh tế dưới ngưỡng hòa vốn.
9. Phân biệt **thống kê, ý nghĩa kinh doanh, khả năng triển khai và điều kiện an toàn/tuân thủ**; biết khi nào không được tự động rollout.
10. Dùng Python/R/SQL để kiểm toán số, lập **decision log**, checklist và bài tập có đáp án.

## 2. Từ kết luận phân tích đến quyền ra quyết định: bốn tầng

| Tầng | Câu minh họa | Có thể kết luận gì? | Điều chưa đủ cơ sở |
|---|---|---|---|
| **Quan sát** (*observation*) | “Trong mẫu, nhóm được gửi nhắc lịch có tỷ lệ đến xem 85%; nhóm không gửi 72,5%.” | Mối liên hệ trong tập dữ liệu đã định nghĩa. | Nhắc lịch **gây ra** chênh lệch 12,5 điểm phần trăm. |
| **Giải thích có điều kiện** (*diagnosis*) | “Nhóm nhận nhắc lịch có nhiều tài khoản đã xác thực hơn.” | Cơ cấu nhóm khác, cần phân tầng/kiểm nguồn gán. | Đã kiểm soát mọi nhiễu hoặc biết tác động can thiệp. |
| **Giả thuyết hành động** (*hypothesis*) | “Gửi nhắc lịch có thể làm tăng tỷ lệ đến xem.” | Có câu hỏi nhân quả để kiểm. | Được phép gửi đại trà và tác động dương là chắc chắn. |
| **Khuyến nghị có cổng kiểm** (*gated recommendation*) | “Sửa lỗi đếm trùng đã xác minh; thử nghiệm gửi nhắc lịch trên nhóm đủ điều kiện, đo ITT và guardrail trước rollout.” | Phân luồng việc cần làm theo **mức bằng chứng và rủi ro**. | Rollout tự động, không có owner, tiêu chí dừng hay nghĩa vụ quyền riêng tư. |

**Một câu quan trọng:** “Có khả năng triển khai về kỹ thuật” **khác** “đã có đủ bằng chứng hiệu quả để triển khai diện rộng”. Ngược lại, không cần A/B test để khẳng định **một phép đếm lặp hoàn toàn giống nhau là sai theo hợp đồng một-ID-một-bản-ghi**, khi có đối soát nguồn chứng minh điều đó; nhưng vẫn cần thử bản sửa kỹ thuật, QA, rollback và phê duyệt theo quy trình.

### 2.1. Ba câu hỏi trước khi gọi một đề xuất là “hành động ngay”

- **Điều gì đã biết chắc?** Quy tắc đo lường/chuẩn nghiệp vụ có bằng chứng độc lập? Hợp đồng dữ liệu hoặc policy nào bị vi phạm?
- **Cần kết luận gì để hành động?** Sửa một **sai lệch đối soát** khác với dự đoán **hiệu ứng nếu chủ động thay hành vi khách hàng**.
- **Rủi ro nếu làm sai là gì?** Tổn thất cho người dùng, khả năng hoàn tác, phụ thuộc hệ thống, thời gian, dữ liệu và mức tác động?

Một thay đổi **nhỏ, đảo ngược được, sửa vi phạm đã xác minh** có thể được đưa vào kế hoạch triển khai **có kiểm thử kỹ thuật**. Một can thiệp vào người dùng dù dễ lập trình vẫn cần bằng chứng **hiệu quả, quyền, an toàn** trước khi mở rộng.

## 3. Hợp đồng dữ liệu cho tình huống giả định

**Bối cảnh:** Ứng dụng môi giới thuê nhà theo dõi lịch hẹn xem nhà. Tại ngày chốt số liệu giả định **16/11/2026 09:00 (Asia/Ho_Chi_Minh)**, xét các lịch hẹn lên kế hoạch trong khoảng **01/11/2026 00:00 đến trước 15/11/2026 00:00** (14 ngày, nửa mở).

| Thành phần | Định nghĩa trong ví dụ |
|---|---|
| **Đơn vị phân tích** | Một `appointment_id` duy nhất; mỗi lịch hẹn chỉ đếm một lần. |
| **Eligible appointments** | Lịch hẹn đã lên kế hoạch, đủ điều kiện cần quan sát; tổng **600**. |
| **Outcome** | `attended=1` nếu hệ thống đối soát xác nhận khách **đến xem trong cửa sổ cam kết**; `0` nếu không. |
| **Reminder exposure** | `reminder_sent=1` nếu đã có bản ghi gửi nhắc trước lịch hẹn; đây là **exposure quan sát**, không phải ngẫu nhiên hóa. |
| **Verified status** | `verified=1` nếu tài khoản đã xác thực **trước thời điểm quyết định gửi nhắc**. |
| **Time/window** | Cửa sổ tham gia/outcome đã trưởng thành đến as-of; không dùng outcome còn đang chờ xác nhận. |
| **Nguồn đo** | Event log + sổ lịch hẹn canonical; giả định có khóa và trạng thái đủ để đối soát. |
| **Raw receipts** | **630** dòng event đã nhận; bao gồm **30 dòng lặp kỹ thuật chính xác** của 30 appointment IDs đã có. |
| **Canonical records** | **600** appointment IDs sau khử trùng kỹ thuật; **không** xóa các lịch hẹn hợp lệ bị dời/đặt lại. |
| **Đơn vị giá trị kinh tế sau này** | Nghìn VND/lịch hẹn được gán nhắc; không trộn với tỷ lệ hoặc số lịch hẹn. |
| **Không có trong tập** | Giá trị ngẫu nhiên hóa, nhân quả, chi phí thực, consent ngoài giả định, hiệu quả theo người dùng toàn hệ thống. |

**Phân biệt các chữ “trùng”:** Một appointment ID xuất hiện nhiều lần trong raw receipt có thể do **replay/lỗi ingestion**, nhưng cũng có thể là **cập nhật trạng thái hợp lệ**. Trong ví dụ, 30 dòng đã được **đối soát là trùng kỹ thuật hoàn toàn** (cùng logical event/status, không phải reschedule mới) trước khi xem là lỗi. Không dùng `drop_duplicates(appointment_id)` bừa bãi trong mọi bảng real-world.

## 4. Bảng quan sát lịch sử 600 lịch hẹn, bốn nhóm có thể kiểm

Các nhãn `verified` và `reminder_sent` trong bảng là trạng thái **được quan sát**, không phải treatment assignment ngẫu nhiên. `attended` là số lần đến xem đúng cửa sổ; `not_attended=eligible-attended`.

| Xác thực trước lịch? | Gửi nhắc trước lịch? | Eligible appointments | Attended | Not attended | Attendance rate |
|---|---|---:|---:|---:|---:|
| **Đã xác thực** | **Có** | **300** | **270** | **30** | **90,0%** |
| **Đã xác thực** | **Không** | **100** | **90** | **10** | **90,0%** |
| **Chưa xác thực** | **Có** | **60** | **36** | **24** | **60,0%** |
| **Chưa xác thực** | **Không** | **140** | **84** | **56** | **60,0%** |
| **Tổng** | | **600** | **480** | **120** | **80,0%** |

**Kiểm toán bằng tay:**
- Tổng appointments: `300+100+60+140=\boxed{600}`.
- Tổng attended: `270+90+36+84=\boxed{480}`.
- Tổng not attended: `30+10+24+56=\boxed{120}`.
- Attendance overall: `480/600=\boxed{80\%}`.

### 4.1. Tại sao giữ bốn hàng thay vì chỉ nhìn số gộp?

Nếu gộp theo **reminder_sent** ngay, ta nhìn thấy chênh lệch rất lớn. Nhưng chính sách gửi nhắc có thể khác giữa **người đã xác thực** và **người chưa xác thực**, vốn có mức đến xem nền khác nhau. Bảng phân tầng cho phép nhận diện **mẫu số và cơ cấu người dùng** tạo ra mối liên hệ.

Bảng chỉ hỗ trợ kết luận về **600 appointment trong kỳ giả định**. Nếu một khách có thể tạo nhiều lịch hẹn, **attendance rate per appointment không phải tỷ lệ khách duy nhất đến xem**.

## 5. Hiệu ứng tưởng như rõ ràng khi chỉ đọc bảng gộp

Gộp bốn hàng thành hai nhóm:

| Reminder sent | Appointments | Attended | Not attended | Attendance rate |
|---|---:|---:|---:|---:|
| **Có** | `300+60=\boxed{360}` | `270+36=\boxed{306}` | **54** | **85,0%** |
| **Không** | `100+140=\boxed{240}` | `90+84=\boxed{174}` | **66** | **72,5%** |
| **Tổng** | **600** | **480** | **120** | **80,0%** |

Chênh lệch mô tả:

\[
\Delta_{\mathrm{obs}}
=306/360-174/240
=0.85-0.725
=\boxed{+0.125=+12.5\text{ điểm phần trăm}}.
\]

**Phát hiện hợp lệ:** “Trong mẫu quan sát, lịch hẹn có gửi nhắc được ghi nhận attended **85%**, so với **72,5%** ở lịch không gửi; chênh **+12,5 pp**.”

**Không hợp lệ:** “Gửi nhắc **làm tăng** attendance **12,5 pp**.” Nhóm gửi/không gửi **khác cấu trúc xác thực**, và có thể khác nhiều yếu tố khác; chưa có ngẫu nhiên hóa hay một thiết kế nhận diện đủ tin cậy.

### 5.1. Chênh lệch tương đối khác điểm phần trăm

Attendance rate tăng quan sát từ 72,5% lên 85%:
- **Absolute percentage-point gap:** `85-72.5=\boxed{+12.5\ pp}`.
- **Relative rate difference:** `(85-72.5)/72.5\approx\boxed{+17.24\%}`.
- **Số attended:** 306 và 174 là số đếm ở **hai nhóm có quy mô khác nhau**, không được lấy `306-174=132` làm “số lần đến xem tăng nhờ nhắc”.

## 6. Phân tầng cho thấy mối liên hệ quan sát không còn

Đặt `V=1` khi đã xác thực trước mốc gửi nhắc.

| Stratum | Attendance nếu **có nhắc** | Attendance nếu **không nhắc** | Difference trong stratum |
|---|---:|---:|---:|
| `V=1` | `270/300=90\%` | `90/100=90\%` | **0,0 pp** |
| `V=0` | `36/60=60\%` | `84/140=60\%` | **0,0 pp** |
| **Gộp không phân tầng** | **85%** | **72,5%** | **+12,5 pp** |

**Đây là ví dụ confounding/hiệu ứng gộp:** Trong cả hai tầng xác thực, chênh rate quan sát là **0 pp**; chênh +12,5 pp khi gộp có thể được giải thích **hoàn toàn về mặt số học** bằng **khác tỷ trọng nhóm xác thực**. Điều này **không chứng minh hiệu ứng nhân quả của gửi nhắc bằng 0**, vì vẫn có thể có nhiễu khác, sai đo lường hoặc thiếu positivity ở những nhóm nhỏ.

### 6.1. Kiểm tỷ trọng cơ cấu

- Trong nhóm **có gửi**, tài khoản đã xác thực là `300/360=\boxed{83.33\%}`.
- Trong nhóm **không gửi**, đã xác thực chỉ `100/240=\boxed{41.67\%}`.

Vì verified có baseline attendance **90%**, unverified **60%**, nhóm có nhắc chứa **nhiều lịch hẹn vốn có xác suất đến cao hơn**.

Tổng gộp theo trọng số:

\[
\begin{aligned}
R_{\mathrm{reminded}}
&=(300/360)(0.90)+(60/360)(0.60)\\
&=0.75+0.10=\boxed{0.85};\\
R_{\mathrm{not\ reminded}}
&=(100/240)(0.90)+(140/240)(0.60)\\
&=0.375+0.35=\boxed{0.725}.
\end{aligned}
\]

### 6.2. Chuẩn hóa theo cùng một cơ cấu tham chiếu

Trong cả 600 appointments, verified chiếm `400/600=2/3` và unverified `200/600=1/3`. Nếu chuẩn hóa hai nhóm gửi/không gửi theo **cùng** hai trọng số này:

\[
\begin{aligned}
R^{\mathrm{std}}_{\mathrm{reminded}}
&=(2/3)(0.90)+(1/3)(0.60)=\boxed{0.80},\\
R^{\mathrm{std}}_{\mathrm{not\ reminded}}
&=(2/3)(0.90)+(1/3)(0.60)=\boxed{0.80},\\
\Delta_{\mathrm{std}}&=\boxed{0\ pp}.
\end{aligned}
\]

**Kết luận đúng:** Việc **gộp mà không kiểm biến xác thực** làm chênh quan sát +12,5 pp bị hiểu sai. Sau chuẩn hóa theo biến đã biết, **chênh mô tả trong ví dụ bằng 0**.

**Điều chưa biết:** Người được gửi có khác về thời gian đặt trước, kênh, khu vực, loại lịch hẹn, thói quen khách, consent, số lần nhắc hay khả năng hủy? Một biến xác thực đã đủ giải thích con số gộp ở dữ liệu này, **không đủ để bác bỏ hoặc khẳng định causal lift**.

## 7. Mô hình nhân quả giúp chỉ ra câu hỏi còn thiếu

Một DAG đơn giản cho thấy nguy cơ **confounding**:

```mermaid
flowchart LR
  V["Xác thực trước lịch (V)"] --> R["Nhắc lịch được gửi (R)"]
  V --> Y["Đến xem (Y)"]
  R -. "Tác động cần kiểm chứng?" .-> Y
  U["Mức chủ động/điều kiện khác (U)"] --> R
  U --> Y
```

Trong dữ liệu quan sát, `P(Y=1\mid R=1)` **không tự bằng** `P(Y(1)=1)`, kỳ vọng outcome nếu **can thiệp gửi nhắc** cho một population được xác định. Phải có giả định/thiết kế để nối quan sát với **potential outcomes**.

### 7.1. Lựa chọn phương pháp theo mức can thiệp và điều kiện

- **Ngẫu nhiên hóa đủ quyền và an toàn** thường là cách mạnh để ước lượng causal effect khi có thể gán reminder trước outcome, không gây ảnh hưởng không chấp nhận được.
- Nếu không thể randomize vì chính sách gửi nhắc bắt buộc, có thể dùng thiết kế **observational causal inference** với propensity score, matching/weighting, difference-in-differences, instrumental variables... **nếu** từng phương pháp có giả định hợp lệ và diagnostics. Không gọi một hồi quy điều chỉnh vài biến là “đã loại mọi nhiễu”.
- **A/B test** cũng có thể sai nếu sample-ratio mismatch, leakage, interference, differential attrition, instrumentation changes hoặc treatment noncompliance; phải kiểm thiết kế, không chỉ bảng p-value.

## 8. Một lỗi dữ liệu đã xác minh: 630 raw receipts vs 600 lịch hẹn

Song song với bài toán reminder, nhóm dữ liệu phát hiện:
- **630 event receipts** được ingest trong kỳ.
- Theo appointment ledger và identity của logical event, có **600 lịch hẹn duy nhất hợp lệ**.
- **30 dòng thừa** là những **bản phát lại của cùng logical event** (cùng appointment ID, trạng thái, thời điểm và event identity đã đối soát), **không phải lịch hẹn mới hoặc các lần dời lịch có nghĩa nghiệp vụ**.

Bảng kiểm:

| Thước đo | Giá trị | Ý nghĩa |
|---|---:|---|
| Raw receipt rows | **630** | Các dòng nhận về, gồm replay |
| Dòng trùng kỹ thuật đã xác minh | **30** | Loại khỏi phép đếm unique appointment |
| Canonical unique appointment IDs | **600** | Mẫu số nghiệp vụ đúng của bộ ví dụ |
| Lệch nếu lấy raw row count so canonical | **+30 rows** | `630-600=30` |
| Mức thổi phồng so canonical | **+5%** | `30/600=\boxed{5\%}` |
| Nhóm phân tầng canonical | **600**, attended **480** | Dùng cho phân tích reminder ở các mục trên |

**Hành động có thể triển khai sau xác minh:** sửa logic idempotent ingestion/canonicalization để event replay không nhân số lịch hẹn; backfill phần báo cáo bị ảnh hưởng; thêm kiểm soát uniqueness, đối soát ledger và cảnh báo. Đây là **sửa phép đo theo hợp đồng đã xác thực**, không cần chờ A/B test để chứng minh nó “có tác động tăng conversion”.

### 8.1. “Làm được ngay” vẫn phải đi qua kiểm soát kỹ thuật

Việc sửa bản ghi trùng **không cho phép** xóa dữ liệu tùy tiện:
1. Đối soát **logical event ID**, `appointment_id`, trạng thái, các phiên bản thay đổi và số nguồn độc lập;
2. Bảo đảm các reschedule hợp lệ **không** bị gộp vào cùng một logical state;
3. Kiểm dữ liệu **trước/sau** sửa trên lịch sử và tập đối chứng kỹ thuật;
4. Duy trì raw append-only/audit nếu policy cho phép, nhưng phục vụ báo cáo bằng canonical views đúng;
5. Rollout pipeline có owner, kế hoạch rollback, monitoring duplicates và restatement date;
6. Thông báo dashboard/downstream consumers khi số quá khứ được restate.

**Không giả định sửa tracking làm khách đến xem nhiều hơn.** Nó làm **con số đáng tin hơn**, thường là điều kiện nền để thử nghiệm hay đánh giá sản phẩm.

## 9. Ba loại “hành động” và một loại “chưa hành động”

| Tình trạng bằng chứng | Loại quyết định | Ví dụ từ ca minh họa | Điều kiện tối thiểu |
|---|---|---|---|
| **Lỗi quy tắc đã xác minh** | **Sửa/khôi phục tính đúng** | Khử **30 duplicate event receipts** trong canonical reporting | QA kỹ thuật, invariants, owner, rollback, provenance |
| **Tín hiệu mô tả, cần biết cơ chế** | **Điều tra thêm** | Vì sao reminder có 83,33% verified còn không reminder 41,67%? | Kiểm assignment/eligibility/consent/nguồn, cohort |
| **Can thiệp có causal lift chưa biết** | **Thử nghiệm có kiểm soát** | Gửi nhắc lịch tự nguyện có giúp tăng attendance? | Đủ quyền, randomization/thiết kế, KPI, power, guardrail |
| **Không đủ bằng chứng hoặc rủi ro vượt ngưỡng** | **Không triển khai diện rộng** | Tăng gửi nhắc chỉ dựa trên gap gộp +12,5 pp | Chưa có causal effect, cost và tác động người dùng |

**Điểm khó:** Không có phân loại cứng theo tên công việc. Một sửa lỗi có ảnh hưởng đến nhiều hệ thống vẫn cần kiểm thử rollout rất nghiêm ngặt; một can thiệp an toàn/rẻ có thể được **pilot nhỏ** nhanh, nhưng “pilot” không đồng nghĩa “rollout đã được chứng minh”.

### 9.1. Evidence ladder cho câu chữ

- “**Quan sát được**…” → dữ liệu có grain, mẫu số, as-of đúng và đối soát.
- “**Trong mẫu, sau phân tầng**…” → descriptive association đã kiểm một nguồn nhiễu.
- “**Có giả thuyết**…” → mechanism chưa chứng minh, nêu điều kiện có thể bác bỏ.
- “**Thử nghiệm ước lượng**…” → thiết kế, ITT, CI, guardrails, kiểm SRM/attrition.
- “**Đề xuất triển khai có điều kiện**…” → lợi ích thực, risk threshold, owner, khả năng triển khai, rollout guard.
- “**Đã chứng minh**…” → chỉ dùng trong phạm vi bằng chứng thực sự và với mức bất định đã công bố; không nói đã chứng minh hiệu quả “mãi mãi” hay mọi cohort.

## 10. Chuyển “nhắc lịch có ích” thành giả thuyết có thể kiểm

Một câu như **“Gửi nhắc lịch khiến khách đến xem nhiều hơn”** không đủ để quyết định rollout hoặc thiết kế A/B. Cần chỉ ra **can thiệp**, **đối chứng**, **population** và **estimand**:

> **Trong các lịch hẹn đủ điều kiện và được phép nhận thông báo, việc ngẫu nhiên hóa gửi thêm một nhắc lịch tự nguyện trước giờ xem (so với không gửi nhắc bổ sung, vẫn giữ thông báo bắt buộc) thay đổi xác suất đến xem trong cửa sổ nghiệp vụ bao nhiêu điểm phần trăm?**

Từng từ trong câu đóng vai trò:
- **Eligible population:** lịch hẹn tương lai hợp lệ, khách có permission và chưa opt-out.
- **Treatment:** thêm đúng một notification có nội dung, thời điểm và kênh đã được kiểm, không “spam” nhiều lần.
- **Control:** chỉ dùng quy trình hiện tại; **không** tước thông báo quan trọng/bắt buộc.
- **Randomization:** gán nhóm trước outcome, tránh chỉ chọn người dễ đến xem để nhắc.
- **Outcome:** attended theo ledger đã trưởng thành, cùng tiêu chuẩn đo ở treatment và control.
- **Estimand chính:** **intent-to-treat (ITT)**, chênh tỷ lệ attended theo `assigned_arm`, không lọc chỉ các tin đã gửi thành công.
- **Decision metric:** causal uplift cùng expected contribution ròng, so **ngưỡng kinh tế**.
- **Guardrail:** complaint, opt-out, gửi nhầm, partner capacity, privacy, chi phí và lost slots.

Từ ngôn ngữ potential outcomes, ký hiệu `Y_i(1)` là outcome đơn vị `i` nếu nhận assignment treatment và `Y_i(0)` nếu control. Mục tiêu có thể là:

\[
\delta = E[Y(1)-Y(0)]
\]

trong population được xác định. Cùng một đơn vị không thể quan sát đồng thời hai potential outcomes; cần random assignment và các giả định (consistency, hạn chế interference, đo lường đầy đủ) để ước lượng trung bình.

**Không tự đồng nhất** `P(Y=1\mid reminder\_sent=1)-P(Y=1\mid reminder\_sent=0)` với `\delta`. Chênh quan sát `+12,5 pp` trong lịch sử chịu khác biệt cơ cấu xác thực và có thể còn nhiễu chưa đo.

## 11. Thiết kế pilot sao cho kết quả có thể dẫn đến quyết định

Một **thiết kế đề xuất, chưa triển khai**:

| Hạng mục | Điều kiện thiết kế |
|---|---|
| **Thời điểm** | Assignment trước lúc cần gửi nhắc và trước outcome; đóng data sau follow-up |
| **Population** | Lịch hẹn đủ điều kiện, consent đúng, không opt-out |
| **Đơn vị randomization** | Appointment hoặc customer; xem xét khách có nhiều appointments |
| **Phân tầng** | Xác thực `verified` được đo **trước assignment**; randomize 1:1 trong tầng |
| **Treatment** | Nhắc bổ sung đã phê duyệt, logging assignment/delivery đầy đủ |
| **Control** | Giữ nguyên thông báo bắt buộc, **không** gửi phần bổ sung đang kiểm |
| **Primary metric** | Attended within fixed window / tất cả assigned eligible (ITT) |
| **Guardrails** | Complaint, opt-out, duplicate sends, delivery errors, partner overload |
| **Sanity checks** | Sample-ratio mismatch, timing, crossovers, event loss, overlapping systems |
| **Decision** | Uplift và **lợi ích ròng** đáp ứng gate; safety/consent đạt; có owner/rollback |

### 11.1. Randomize theo lịch hẹn hay theo khách?

Nếu một khách có nhiều lịch hẹn, gửi nhắc cho một lịch có thể ảnh hưởng thói quen/hành vi ở các lịch khác; randomization theo appointment có thể gây **interference** hoặc sai standard errors. Có thể randomize **theo khách** hoặc phân tích standard errors clustered theo khách, tùy mục tiêu, fairness và data contract. Không tự tuyên bố unit là độc lập chỉ vì mỗi hàng có `appointment_id` khác.

### 11.2. ITT khác “chỉ những người nhận được tin”

Nếu được **assigned treatment** nhưng tin không tới vì lỗi gateway, vẫn phải giữ trong mẫu **ITT treatment**. Lọc chỉ các tin delivered có thể chọn một nhóm dễ liên lạc hơn, mất tính ngẫu nhiên. Các phân tích received-treatment/per-protocol chỉ là thứ cấp và cần giả định phù hợp.

### 11.3. Thiết kế phép đo trước khi bấm nút test

Cần kiểm `appointment_id` join được với assignment, delivery và attendance; outcome có cùng cutoff, xử lý reschedule/cancel rõ, không có nguồn khác gửi nhắc giống treatment vào control, và số liệu đủ mature. **Sửa log và QA pipeline trước** là hành động đo lường có thể triển khai; **không cần chờ A/B** để sửa vi phạm ID đã xác minh.

## 12. Ngưỡng kinh tế: lift bao nhiêu mới đáng rollout?

Đặt **hai giả định kinh tế hoàn toàn minh họa**, chưa xác nhận bởi tài chính:
- Mỗi **lượt đến xem thực sự tăng thêm do can thiệp** đem lại **80 nghìn VND contribution margin incremental**.
- Mỗi appointment **được assigned treatment** tốn **5 nghìn VND chi phí incremental all-in**, dù delivery thành công hay thất bại.

Gọi `\delta` là causal ITT uplift về attendance theo **tỷ lệ** (ví dụ `0.03 = +3 pp`). Net expected value mỗi treatment assignment:

\[
\mathrm{NetGain\ per\ assignment}
=80\,000\,\delta -5\,000\quad(\mathrm{VND}).
\]

Break-even:

\[
\boxed{\delta^*=\frac{5\,000}{80\,000}
=0.0625=+6.25\text{ điểm phần trăm}.}
\]

| Causal uplift **giả định** | Giá trị tăng thêm/assignment | Chi phí/assignment | Net/assignment |
|---|---:|---:|---:|
| **0 pp** | 0 nghìn | 5 nghìn | **−5 nghìn** |
| **+3 pp** | 2,4 nghìn | 5 nghìn | **−2,6 nghìn** |
| **+6,25 pp** | 5 nghìn | 5 nghìn | **0 nghìn** |
| **+10 pp** | 8 nghìn | 5 nghìn | **+3 nghìn** |
| **+12,5 pp** | 10 nghìn | 5 nghìn | **+5 nghìn** |

**Chống diễn giải sai:** +12,5 pp ở bảng lịch sử **không phải causal uplift**, nên không được lấy nó làm business case để kết luận net +5 nghìn/assignment. Những dòng bảng này chỉ là **tình huống giả định nếu causal effect có giá trị ấy**.

### 12.1. Trước khi dùng ngưỡng 6,25 pp

Phải xác minh 80 nghìn là **marginal contribution** (không phải GMV), 5 nghìn gồm variable delivery/ops và dự phòng, supply đủ xử lý nhu cầu, guardrails không bị tổn hại và nguồn tài chính dùng cùng horizon. Nếu cost hoặc contribution đổi, ngưỡng đổi; không dùng 6,25 pp làm **quy tắc kinh doanh cố định vĩnh viễn**.

## 13. Một pilot randomized **giả định riêng** trong tương lai

**Không có pilot nào đã chạy ở bài này.** Để học cách **đọc** một báo cáo experiment, giả sử một bộ **1.000 appointment khác**, ở kỳ sau và **không cộng với 600 lịch hẹn lịch sử**, được gán ngẫu nhiên 500 treatment và 500 control; quyền gửi nhắc, data QA, follow-up được giả định hợp lệ.

| Arm theo assignment | Assigned appointments | Attended | Not attended | Attendance |
|---|---:|---:|---:|---:|
| **Treatment** | **500** | **405** | **95** | **81,0%** |
| **Control** | **500** | **390** | **110** | **78,0%** |
| **Tổng** | **1.000** | **795** | **205** | **79,5%** |

\[
\hat\delta_{\mathrm{ITT}}
=\frac{405}{500}-\frac{390}{500}
=0.81-0.78
=\boxed{+0.03=+3.0\ pp}.
\]

**Số “15 lượt tăng thêm” là point estimate dựa trên chênh attendance giữa hai arms** (`405-390=15`); không biết từng cá nhân nào thực sự thay đổi hành vi. Nhiễu lấy mẫu có thể lớn, và bài chỉ mô phỏng **phép đọc số đã giả định**, không xác nhận hiệu ứng từ cuộc thí nghiệm thật.

### 13.1. Business estimate cho 500 assignments treatment

Theo giả định `80` nghìn/lượt tăng thêm và `5` nghìn/assignment:

\[
\begin{aligned}
\text{Estimated incremental visits} &=500(0.03)=\boxed{15},\\
\text{Estimated contribution} &=15(80\,000)=\boxed{1\,200\,000\ \mathrm{VND}},\\
\text{Incremental treatment cost} &=500(5\,000)=\boxed{2\,500\,000\ \mathrm{VND}},\\
\text{Net point estimate} &=1\,200\,000-2\,500\,000
=\boxed{-1\,300\,000\ \mathrm{VND}}.
\end{aligned}
\]

**Không báo lỗ chắc chắn 1,3 triệu VND:** Đây là **ước lượng** từ chênh giữa hai nhóm giả định, nhân với giá trị/cost giả định, chưa có khoảng bất định cho net. Điểm quan trọng: **uplift dương về KPI nhưng chưa vượt ngưỡng kinh tế 6,25 pp**.

### 13.2. Câu đúng để gửi stakeholder

“Pilot **giả định độc lập** có +3,0 pp ITT attendance (405/500 so 390/500), thấp hơn break-even +6,25 pp theo cost/value hiện tại. Net point estimate −1,3 triệu VND trên 500 assignments. **Chưa đủ bằng chứng để mở rộng**; cần kiểm khoảng bất định, data QA, guardrails, thiết kế và assumptions trước quyết định.”

Không nói “reminder chắc chắn vô hiệu” hoặc “đã thử nghiệm thật”; dữ kiện này chỉ là bài thực hành diễn giải kết quả.

## 14. Khoảng bất định: +3 pp không tự có nghĩa chứng minh

Nếu giả định tạm thời **đơn vị appointment độc lập**, hai arms outcome Bernoulli và dùng Wald standard error:

\[
\begin{aligned}
SE(\hat\delta)
&=\sqrt{\frac{0.81(1-0.81)}{500}
+\frac{0.78(1-0.78)}{500}}\\
&=\sqrt{0.000651}
\approx\boxed{0.025515=2.55\ pp}.
\end{aligned}
\]

Khoảng **95% Wald gần đúng**:

\[
0.03\pm1.96(0.025515)
\approx\boxed{[-0.020,\ +0.080]}
\quad\text{(tức [−2,0 pp; +8,0 pp]).}
\]

Khoảng này chứa cả **0 pp** lẫn **ngưỡng +6,25 pp**. Vì vậy **không** thể nói đã loại trừ uplift bằng 0, **cũng không** thể loại trừ lợi ích cao hơn break-even.

**Những giới hạn cần ghi:**
- Interval là approximation **frequentist**, không phải “95% xác suất true effect nằm trong khoảng” theo cách diễn giải chuẩn.
- Nếu randomize theo khách, nhiều lịch/khách, variance cần xử lý **clustering**; Wald công thức đơn giản có thể sai.
- Nếu kiểm nhiều lần và dừng khi đẹp, phải dùng thiết kế **sequential inference** phù hợp.
- Outcome missing/late, noncompliance và guardrails có thể khiến kết luận thay đổi.

### 14.1. Statistical significance khác business significance

Ngay cả khi một lift **+3 pp được ước lượng rất chính xác**, nó vẫn **dưới 6,25 pp** break-even trong mô hình này. Ngược lại, nếu CI rất rộng và có điểm estimate thấp, không thể khẳng định một tác động kinh tế đủ lớn đã bị loại trừ. Quy tắc quyết định phải cân bằng **chi phí, rủi ro, độ bất định và giá trị thông tin thêm**.

### 14.2. Cỡ mẫu 500/arm là ví dụ, không phải tuyên bố đủ power

Một ước lượng thô cho hai tỷ lệ độc lập, baseline `p\approx0.80`, cần phát hiện `\delta=0.0625` với kiểm hai phía 5% và power 80%:

\[
n_{\mathrm{rough/arm}}\approx
\frac{2(1.96+0.84)^2(0.8)(0.2)}{0.0625^2}
\approx\boxed{643\text{ appointments/arm}}.
\]

Đây là **back-of-envelope** và không thay power analysis chính thức: thiết kế phải tính khác biệt `p_0,p_1`, cluster by customer, guardrail testing, attrition, effect heterogeneity và quy tắc dừng. Không viết “500/arm chắc chắn đủ” chỉ vì bảng trông cân đối.

## 15. Cổng quyết định trước khi chạy và mở rộng thử nghiệm

| Gate | Tiêu chí cần chốt với owner từ trước | Nếu không đạt |
|---|---|---|
| **0. Quyền/an toàn** | Nội dung/kênh có consent, không mất notification bắt buộc | Không chạy/không rollout |
| **1. Dữ liệu tin cậy** | Canonical IDs, không duplicate/late leakage, đủ follow-up | Sửa tracking/QA trước |
| **2. Thiết kế hợp lệ** | Assignment random, SRM/contamination/attrition kiểm xong | Điều tra hoặc làm lại |
| **3. Guardrails** | Complaint/opt-out, lỗi gửi và partner capacity không vi phạm | Dừng/rollback |
| **4. Giá trị kinh tế** | ITT uplift và bất định phù hợp threshold cost/value đã duyệt | Chưa mở rộng, cân nhắc thêm thông tin |
| **5. Thực thi** | Owner, canary, kill switch, monitoring và hậu kiểm đã sẵn | Chuẩn bị cho đủ |

**Gate bảo thủ minh họa:** chỉ rollout nếu **giới hạn dưới của interval đáng tin** vượt ngưỡng **+6,25 pp**, guardrails an toàn và assumptions chi phí đúng. Đây là **chính sách đề xuất để thảo luận**, không phải tiêu chuẩn phổ quát; cái giá là cần mẫu lớn hơn/thời gian dài hơn để chắc chắn.

**Pilot giả định mục 13** không đạt gate này vì CI gần đúng `[-2,0,+8,0] pp`. Không được nói chắc “reminder kém hiệu quả” hoặc “không thể có lợi nhuận”; chỉ là **chưa có đủ căn cứ mở rộng** theo cổng đã nêu.

## 16. Bảng đối chiếu “sửa lỗi” và “kiểm giả thuyết”

| Thuộc tính | Sửa duplicate event | Nhắc lịch bổ sung |
|---|---|---|
| **Bài toán** | Khôi phục một phép đếm đúng theo hợp đồng | Ước lượng kết quả **nếu thay hành vi** |
| **Bằng chứng** | 630 receipts, 600 IDs, 30 replay đã xác minh | Association +12,5 pp; trong stratum đều 0 pp |
| **Quyết định phù hợp** | Sửa/canonicalize với QA, canary, restatement, rollback | Pilot hợp lệ; chưa rollout rộng |
| **Dữ liệu cần thêm** | Identity, lifecycle, event lineage, invariant tests | Randomization, consent, ITT, cost, guardrails |
| **Thành công được đo** | Báo cáo canonical 600, 630 raw audit, không xóa lịch hợp lệ | Causal ITT, net incremental value, an toàn |
| **Không được nói** | “Sửa tracking khiến khách đến xem nhiều hơn.” | “Nhắc lịch chắc chắn tăng 12,5 pp.” |

Cả hai đều cần **owner và kiểm soát triển khai**, nhưng loại **bằng chứng** khác nhau. Sửa một **sai lệch đã xác minh** không cần thử tác động nhân quả; một can thiệp vào người dùng phải chứng minh **hữu ích và chấp nhận được** trước khi mở rộng.

## 17. Rủi ro và khả năng đảo ngược quyết định

Đánh giá mức sẵn sàng theo hai trục:
- **Mức chắc chắn:** đã xác minh hợp đồng nghiệp vụ / chỉ thấy tương quan / chưa đủ dữ liệu;
- **Mức thiệt hại nếu sai:** dữ liệu dashboard có thể rollback hay đã tạo ảnh hưởng tài chính, quyền riêng tư, đối tác, trải nghiệm khó hoàn tác?

| Mức bằng chứng | Tác động nhỏ, dễ rollback | Tác động cao/khó rollback |
|---|---|---|
| Lỗi đã xác minh | Sửa theo QA và quan sát | Change approval, canary, backup, audit, rollback |
| Hypothesis chưa causal | Thí nghiệm nhỏ nếu quyền và an toàn đủ | Kiểm nghiên cứu, risk review; **chưa rollout đại trà** |
| Dữ liệu chưa đáng tin | Điều tra trước dashboard | Dừng quyết định gây hậu quả lớn đến khi kiểm được |

Không có ô nào cho phép “bỏ qua policy”. **Hành động có thể triển khai** nghĩa là có thể đưa vào **quy trình triển khai được kiểm soát**, không phải bật production khi chưa kiểm định kỹ thuật.

## 18. Viết khuyến nghị có căn cứ và có người chịu trách nhiệm

Một template hữu ích:

> **[Hành động]** vì **[bằng chứng liên quan trực tiếp]**, trong phạm vi **[cohort/as-of/nguồn]**; **[điều chưa biết]** sẽ được kiểm bằng **[thiết kế/metric]**. Thực thi/rollout **khi [gates]**, có **[owner, deadline, rollback]** và **[guardrails]**.

**Câu sai:** “Nhắc lịch tăng attendance 12,5 pp; gửi ngay mọi khách.”

**Câu tốt:** “Trong 600 lịch hẹn giả định, nhóm có nhắc đạt 85% attendance, không nhắc 72,5%, nhưng cơ cấu xác thực khác và chênh trong từng stratum đều 0. **Chưa có causal lift đáng tin cho rollout**; nên kiểm consent, randomize trong nhóm đủ điều kiện, dùng ITT/interval, so với break-even +6,25 pp và theo dõi opt-out/complaint.”

**Câu tốt cho sửa lỗi:** “Đối soát xác minh 30 replay receipts trên 600 appointments; sửa idempotency và canonical views, backfill dashboard sau QA, triển khai canary có rollback. Mục tiêu là **độ đúng dữ liệu**, không phải tăng attendance.”

### 18.1. Cẩn trọng không có nghĩa chỉ nói “thu thập thêm”

Thay “cần thêm dữ liệu” bằng “cần dữ liệu/thiết kế **nào** để xác định **hành động nào**, ai làm và khi nào quyết?”. Một đề xuất có thể là **không rollout**, nhưng vẫn giao owner chuẩn bị thử nghiệm hoặc xác nhận chi phí, không né tránh quyền quyết định.

## 19. Python: 630 receipts và 600 appointment IDs có khác nhau thế nào?

Dùng **pandas/NumPy** để dựng bộ ví dụ **hoàn toàn trong bộ nhớ**. Một row canonical tương ứng đúng **một lịch hẹn**. 30 dòng bổ sung cuối trong raw receipts là **bản sao y của 30 dòng đầu** theo giả định, không phải lịch dời/hủy hay state transition hợp lệ.

```python
import numpy as np
import pandas as pd

# (verified, reminder_sent, eligible_n, attended_n)
specs = [
    (True, True,   300, 270),
    (True, False,  100,  90),
    (False, True,   60,  36),
    (False, False, 140,  84)
]

records = []
for verified, sent, n, n_attended in specs:
    for i in range(n):
        records.append({
            "appointment_id": f"A{len(records)+1:04d}",
            "verified": verified,
            "reminder_sent": sent,
            "attended": int(i < n_attended),
        })

appointments = pd.DataFrame(records)
assert len(appointments) == 600
assert appointments["appointment_id"].is_unique
assert appointments["attended"].sum() == 480
assert (1 - appointments["attended"]).sum() == 120

# Replay 30 receipts giống hệt 30 dòng đã có.
raw = pd.concat(
    [appointments, appointments.iloc[:30].copy()],
    ignore_index=True
)
assert len(raw) == 630
assert raw["appointment_id"].nunique() == 600
assert raw.duplicated().sum() == 30

canonical = raw.drop_duplicates(
    subset=["appointment_id"], keep="first"
).copy()
assert len(canonical) == 600
assert canonical["appointment_id"].is_unique
assert canonical["attended"].sum() == 480

print("raw rows:", len(raw))
print("technical duplicate rows:", raw.duplicated().sum())
print("canonical appointments:", len(canonical))
```

**Giới hạn quan trọng:** Dòng `drop_duplicates(subset=["appointment_id"])` **chỉ đúng cho mô hình giả định đã xác minh một bản trạng thái duy nhất/appointment**. Trong production, cùng ID có nhiều event hợp lệ (created/rescheduled/attended); phải đối soát **logical event identity**, event time, version và lifecycle trước khi áp canonicalization. Không chạy đoạn toy trên warehouse thật rồi xóa tất cả các event cùng ID.

### 19.1. Ba kết quả kỹ thuật cần xác nhận sau khi sửa dữ liệu

- **Correctness:** raw vẫn có thể kiểm toán 630 receipts theo quyền truy cập, canonical đếm **600 IDs**, 30 replay không tăng booking denominator.
- **Completeness:** không xóa reschedule hoặc attendance hợp lệ, không làm mất bản ghi thực.
- **Operational readiness:** test idempotency/replay, backfill và restatement, downstream diffs, canary, rollback và người duyệt.

Sửa cách **đếm đúng** là một hành động có căn cứ nếu lỗi đã được xác minh; nó **không phải thử nghiệm** để đo hiệu ứng nhắc lịch.

## 20. Python: phân rã chênh lệch quan sát theo verified

```python
# Tiếp tục với canonical từ mục 19.
by_reminder = canonical.groupby("reminder_sent").agg(
    n=("appointment_id", "nunique"),
    attended=("attended", "sum")
)
by_reminder["rate"] = (
    by_reminder["attended"] / by_reminder["n"]
)
yes = by_reminder.loc[True]
no = by_reminder.loc[False]
observational_gap = float(yes["rate"] - no["rate"])

assert yes["n"] == 360 and yes["attended"] == 306
assert no["n"] == 240 and no["attended"] == 174
assert np.isclose(yes["rate"], 0.85)
assert np.isclose(no["rate"], 0.725)
assert np.isclose(observational_gap, 0.125)

by_stratum = canonical.groupby([
    "verified", "reminder_sent"
]).agg(
    n=("appointment_id", "nunique"),
    attended=("attended", "sum")
)
by_stratum["rate"] = (
    by_stratum["attended"] / by_stratum["n"]
)

assert np.isclose(by_stratum.loc[(True,True),"rate"], 0.90)
assert np.isclose(by_stratum.loc[(True,False),"rate"], 0.90)
assert np.isclose(by_stratum.loc[(False,True),"rate"], 0.60)
assert np.isclose(by_stratum.loc[(False,False),"rate"], 0.60)

# Chuẩn hóa theo cơ cấu tổng thể: verified=400/600.
weight_verified = 400/600
weight_unverified = 200/600

standardized_yes = (
    weight_verified * by_stratum.loc[(True,True),"rate"]
    + weight_unverified * by_stratum.loc[(False,True),"rate"]
)
standardized_no = (
    weight_verified * by_stratum.loc[(True,False),"rate"]
    + weight_unverified * by_stratum.loc[(False,False),"rate"]
)

assert np.isclose(standardized_yes, 0.80)
assert np.isclose(standardized_no, 0.80)
assert np.isclose(standardized_yes - standardized_no, 0.0)

print("Observed gap (pp):", 100*observational_gap)
print("Standardized gap (pp):",
      100*(standardized_yes-standardized_no))
```

**Không đặt tên biến `causal_effect` cho kết quả này.** Chênh mô tả gộp **+12,5 pp** và standardized difference **0 pp** chỉ kiểm sự thay đổi theo cơ cấu verified trong tập lịch sử. Để tính causal effect, cần nhận diện potential outcomes bằng thiết kế và giả định phù hợp.

## 21. Python: pilot giả định, confidence interval và break-even

Pilot là **tập dữ liệu riêng**, không dùng 600 lịch ở mục 19. Số treatment/control là **assignment**, không lọc theo delivery success, đúng nguyên tắc ITT minh họa.

```python
import numpy as np

n_t, attended_t = 500, 405
n_c, attended_c = 500, 390
rate_t = attended_t/n_t
rate_c = attended_c/n_c
lift = rate_t-rate_c

# Approximation chỉ cho hai tỷ lệ Bernoulli độc lập.
standard_error = np.sqrt(
    rate_t*(1-rate_t)/n_t +
    rate_c*(1-rate_c)/n_c
)
ci_low = lift-1.96*standard_error
ci_high = lift+1.96*standard_error

margin_vnd_per_extra_attendance = 80_000
cost_vnd_per_treatment_assignment = 5_000
break_even = (
    cost_vnd_per_treatment_assignment /
    margin_vnd_per_extra_attendance
)
extra_attendance_est = n_t*lift
net_est_vnd = (
    extra_attendance_est * margin_vnd_per_extra_attendance
    - n_t * cost_vnd_per_treatment_assignment
)

assert np.isclose(rate_t, 0.81)
assert np.isclose(rate_c, 0.78)
assert np.isclose(lift, 0.03)
assert np.isclose(standard_error, np.sqrt(0.000651))
assert np.isclose(break_even, 0.0625)
assert np.isclose(extra_attendance_est, 15)
assert np.isclose(net_est_vnd, -1_300_000)
assert ci_low < 0 < break_even < ci_high

print("ITT uplift (pp):", lift*100)
print("95% Wald CI (pp):", ci_low*100, ci_high*100)
print("Break-even (pp):", break_even*100)
print("Net point estimate (VND):", net_est_vnd)
```

**Không coi CI này là kết quả thử nghiệm thật hoặc là inference chính thức cho một thử nghiệm phân tầng/cluster.** Nếu khách có nhiều appointments, cần variance phản ánh clustering; nếu noncompliance, attrition hoặc repeated looks, phải thay phương pháp tương ứng. Không đổi ngưỡng sau khi xem estimate +3 pp.

### 21.1. Cùng số liệu, ba câu có mức bằng chứng khác nhau

- **Quan sát trong pilot giả định:** 81% vs 78%, chênh +3,0 pp.
- **Inference tạm với giả định đơn giản:** Wald interval xấp xỉ [−2,0;+8,0] pp; không loại trừ 0 hoặc +6,25 pp.
- **Khuyến nghị có điều kiện:** **Chưa rollout diện rộng** theo cổng đã đăng ký, tiếp tục xác thực chi phí, guardrails và cân nhắc giá trị thu thập thêm bằng chứng.

## 22. Base R: tái tạo hai phép tính độc lập

Không cần package R. **Không cộng** 600 lịch sử với 1.000 pilot giả định; chúng trả lời hai câu hỏi khác nhau.

```r
# Lịch sử quan sát: bốn strata
hist <- data.frame(
  verified=c(TRUE,TRUE,FALSE,FALSE),
  sent=c(TRUE,FALSE,TRUE,FALSE),
  n=c(300,100,60,140),
  attended=c(270,90,36,84)
)
hist$rate <- hist$attended/hist$n
stopifnot(
  sum(hist$n)==600,
  sum(hist$attended)==480,
  sum(hist$n-hist$attended)==120
)

ag <- aggregate(cbind(n,attended)~sent, data=hist, sum)
ag$rate <- ag$attended/ag$n
r_yes <- ag$rate[ag$sent]
r_no <- ag$rate[!ag$sent]
gap_pp <- 100*(r_yes-r_no)
stopifnot(isTRUE(all.equal(unname(gap_pp),12.5)))

std_yes <- (400/600)*(270/300) + (200/600)*(36/60)
std_no <- (400/600)*(90/100) + (200/600)*(84/140)
stopifnot(
  isTRUE(all.equal(std_yes,0.8)),
  isTRUE(all.equal(std_no,0.8))
)

# Pilot khác kỳ, 500 assigned mỗi arm.
n_t <- 500; n_c <- 500
p_t <- 405/n_t; p_c <- 390/n_c
itt <- p_t-p_c
se <- sqrt(p_t*(1-p_t)/n_t+p_c*(1-p_c)/n_c)
ci <- itt+c(-1,1)*1.96*se
threshold <- 5000/80000
net_vnd <- n_t*itt*80000-n_t*5000

stopifnot(
  isTRUE(all.equal(itt,0.03)),
  isTRUE(all.equal(se,sqrt(0.000651))),
  isTRUE(all.equal(threshold,0.0625)),
  isTRUE(all.equal(net_vnd,-1300000)),
  ci[1]<0,ci[2]>threshold
)
print(list(
  observational_gap_pp=gap_pp,
  standardized_gap_pp=100*(std_yes-std_no),
  pilot_itt_pp=100*itt,
  pilot_ci_95pp=100*ci,
  break_even_pp=100*threshold,
  pilot_net_point_vnd=net_vnd
))
```

**Vai trò của R ở đây là kiểm số**, không xác nhận rằng sampling, consent và thời gian của dữ liệu production đúng. Số học giống Python không làm biến mất hidden confounding hoặc data drift.

## 23. SQL: giữ rõ grain, denominator và tính chất ví dụ

Đoạn PostgreSQL-style chỉ dùng **VALUES tổng hợp**, không gọi bảng nội bộ. Tính attendance theo reminder và theo tầng verified trước khi đưa ra khuyến nghị.

```sql
WITH src(verified,reminder_sent,n,attended) AS (
  VALUES
    (TRUE,TRUE,300::numeric,270::numeric),
    (TRUE,FALSE,100::numeric,90::numeric),
    (FALSE,TRUE,60::numeric,36::numeric),
    (FALSE,FALSE,140::numeric,84::numeric)
),
overall AS (
  SELECT reminder_sent,
         SUM(n) AS appointments,
         SUM(attended) AS attended,
         SUM(attended)/NULLIF(SUM(n),0) AS rate
  FROM src
  GROUP BY reminder_sent
),
stratified AS (
  SELECT verified,reminder_sent,
         SUM(n) AS appointments,
         SUM(attended) AS attended,
         SUM(attended)/NULLIF(SUM(n),0) AS rate
  FROM src
  GROUP BY verified,reminder_sent
)
SELECT
  'overall' AS level_name,
  reminder_sent::text AS segment,
  appointments,attended,rate
FROM overall
UNION ALL
SELECT
  'stratified' AS level_name,
  verified::text||':'||reminder_sent::text AS segment,
  appointments,attended,rate
FROM stratified
ORDER BY level_name,segment;
```

**Kỳ vọng từ VALUES:** overall TRUE `360/306=0.85`; FALSE `240/174=0.725`; strata `90%/90%` cho verified và `60%/60%` cho unverified. Các query này **không ước lượng causal effect**.

### 23.1. SQL toy chứng minh phép đếm 630→600, không xóa lifecycle

```sql
WITH canonical AS (
  SELECT generate_series(1,600) AS appointment_id
),
raw AS (
  SELECT appointment_id FROM canonical
  UNION ALL
  SELECT appointment_id FROM canonical
  WHERE appointment_id<=30
)
SELECT
  COUNT(*) AS raw_receipts,
  COUNT(DISTINCT appointment_id) AS unique_appointments,
  COUNT(*)-COUNT(DISTINCT appointment_id) AS repeats
FROM raw;
```

Dữ kiện sinh ra từ code: **630 raw**, **600 unique**, **30 repeat IDs**. Trong hệ thống thật, cần **event identity và lifecycle** để xác nhận 30 này là replay, không chỉ `COUNT(DISTINCT appointment_id)`.

### 23.2. SQL toy tính business threshold cho pilot độc lập

```sql
WITH pilot(arm,n,attended) AS (
  VALUES ('treatment',500::numeric,405::numeric),
         ('control',500::numeric,390::numeric)
),
rates AS (
  SELECT arm,n,attended,
         attended/NULLIF(n,0) AS rate
  FROM pilot
)
SELECT
  100*(t.rate-c.rate) AS observed_lift_pp,
  100*(5000.0/80000.0) AS break_even_lift_pp,
  t.n*(t.rate-c.rate)*80000-t.n*5000
    AS estimated_net_value_vnd
FROM rates t CROSS JOIN rates c
WHERE t.arm='treatment' AND c.arm='control';
```

Phép tính kỳ vọng: observed `+3,0 pp`, break-even `+6,25 pp`, net estimate `−1.300.000 VND`. Không được gọi đây là report kết quả A/B đã chạy; chỉ là mẫu số liệu để người học tự thử SQL.

## 24. Những cách làm sai một khuyến nghị dù phép tính đúng

1. **Dùng sai grain:** lấy 630 raw receipts như 630 appointments hoặc như số khách độc nhất.
2. **Lấy tương quan làm nhân quả:** nhắc lịch 85% vs không nhắc 72,5% → tuyên bố tác động +12,5 pp.
3. **Điều chỉnh biến hậu can thiệp:** dùng một `verified` chỉ xảy ra **sau** reminder như covariate “tiền xử lý”. Trong bài, verified được giả định đo **trước** reminder; trong production phải kiểm timestamp.
4. **Coi 0 sau phân tầng là zero treatment effect:** nó chỉ là chênh mô tả 0 ở hai strata đã quan sát.
5. **Đọc p-value thay quyết định:** thống kê dương chưa chắc có net value dương, và CI rộng không chứng minh can thiệp vô hiệu.
6. **Bỏ qua việc có quyền gửi:** có thể làm tổn hại người dùng dù metric conversion có vẻ tăng; consent/opt-out/guardrails là cổng bắt buộc.
7. **Chọn mẫu hậu nghiệm:** chỉ kiểm case delivered sau randomization làm lệch ITT; chỉnh threshold sau khi nhìn dữ liệu làm gate mất tính trung thực.

**Nguyên tắc:** Một khuyến nghị có thể **đúng toán nhưng sai nhân quả, sai đạo đức, sai ngân sách hoặc sai khả năng triển khai**. Kiểm từng lớp trước khi viết “triển khai ngay”.

## 25. Mẫu một trang “hành động được phép” và “giả thuyết cần kiểm”

Một báo cáo tốt cho người có quyền ra quyết định không chỉ có “đề xuất A/B test”. Nó phải làm rõ **việc có thể phê duyệt ngay theo chứng cứ nào**, **việc phải tạm hoãn**, cùng chủ sở hữu và điều kiện.

### 25.1. Executive recommendation cho dữ liệu giả định

| Hạng mục | Sửa dữ liệu lịch hẹn | Thử nhắc lịch bổ sung |
|---|---|---|
| **Quyết định đề nghị** | **Cho phép bắt đầu quy trình sửa có kiểm soát**, chưa xóa raw log | **Cho phép thiết kế/đánh giá pilot nếu đúng quyền**, **chưa rollout rộng** |
| **Cơ sở quan sát** | 630 raw receipts, 600 canonical appointments; 30 exact replay đã xác minh | 306/360 attended có nhắc, 174/240 không nhắc: gap **+12,5 pp** |
| **Bằng chứng bổ sung** | Đối soát ledger, lifecycle event và duplicate identity | Hai tầng verified có gap **0 pp**; observational association bị confounding |
| **Điều chưa biết** | Downstream consumers/versioned reschedules bị ảnh hưởng thế nào? | Causal ITT, chi phí thật, hiệu ứng theo cohort, quyền khách |
| **Owner đề nghị** | Data Engineering + Analytics QA + chủ sở hữu dữ liệu | Product/Growth experiment owner + Privacy/Legal + Finance |
| **Việc tiếp theo** | Test idempotency, canary, reconcile, restate, monitor | Xác thực consent/trigger, power plan, randomization, ITT và guardrails |
| **Điều kiện rollout** | 600 canonical đúng, không mất event hợp lệ, rollback sẵn | Net benefit và CI so threshold, safety/complaints pass |
| **Tuyên bố bị cấm** | “Sửa dữ liệu làm attendance tăng.” | “Nhắc lịch tăng 12,5 pp nên gửi cho mọi người.” |

**Bản đề xuất ngắn có thể gửi stakeholder:**

> “Trong bộ dữ liệu giả định của 01–14/11/2026, raw ingestion chứa 630 receipts nhưng đối soát cho thấy chỉ 600 lịch hẹn duy nhất; 30 dòng thừa là replay đã được xác minh. Đề nghị Data Engineering sửa canonicalization và restate các chỉ số sau khi QA/rollback đạt. Về nhắc lịch, attendance có nhắc là 85% so với không nhắc 72,5%, nhưng người đã xác thực tập trung nhiều ở nhóm có nhắc; trong cả hai tầng xác thực, chênh quan sát bằng 0. Vì vậy chưa thể khẳng định tác động nhân quả hoặc duyệt gửi đại trà. Đề nghị Product và nhóm bảo vệ dữ liệu xác định tính hợp lệ của thử nghiệm, randomize nhắc bổ sung cho nhóm đủ điều kiện, đo ITT, chi phí và complaint; chỉ đề xuất mở rộng sau khi vượt các gate đã phê duyệt. Với giả định đóng góp 80 nghìn VND/lượt tăng thêm và chi phí 5 nghìn/assignment, điểm hòa vốn là +6,25 pp.”

### 25.2. RACI/owner và thời hạn không được bỏ trống

Ví dụ **kế hoạch tương đối, không phải deadline đã được giao**:
- **D+1 – Analytics QA:** xác thực 600 appointment IDs, tài liệu hóa 30 event replays và danh sách dashboard ảnh hưởng.
- **D+2 – Data Engineering:** xây idempotency/reconciliation fix trong môi trường kiểm, regression test và rollback.
- **D+3 – Data owner:** duyệt backfill/restate và theo dõi lệch raw/canonical sau rollout.
- **Trước pilot – Product/Privacy:** xác nhận consent/notification policy, stratification, delivery, guardrails và risk review.
- **Trước khóa data – Analytics/Experiment owner:** chốt estimand, cỡ mẫu/power, phương pháp inference và decision gate; sau đó báo readout trung thực.
- **Sau readout – Business owner/Finance:** dùng net benefit, interval và guardrails để quyết rollout hay dừng; ghi lại decision log.

Bảng RACI thực phải ghi **Responsible, Accountable, Consulted, Informed** theo cơ cấu tổ chức thật; bài chỉ chỉ ra loại vai trò cần có, **không đặt người hoặc quy trình nội bộ không được cung cấp**.

## 26. Sensitivity: đề xuất có thể đảo khi cost hoặc margin thay đổi

Giữ **ca pilot giả định riêng** với point estimate uplift `\hat\delta=0.03` (3 pp); thay giả định kinh tế:

| Contribution thêm / attended tăng thêm | Cost / treatment assignment | Break-even uplift | Net point estimate / assignment tại +3 pp |
|---|---:|---:|---:|
| **80 nghìn VND** | **5 nghìn** | **6,25 pp** | `80(0.03)-5=\boxed{-2.6}` nghìn |
| **50 nghìn VND** | **5 nghìn** | **10,0 pp** | `50(0.03)-5=\boxed{-3.5}` nghìn |
| **80 nghìn VND** | **8 nghìn** | **10,0 pp** | `80(0.03)-8=\boxed{-5.6}` nghìn |
| **100 nghìn VND** | **5 nghìn** | **5,0 pp** | `100(0.03)-5=\boxed{-2.0}` nghìn |

**Tất cả các hàng dùng uplift +3 pp chỉ để tính sensitivity**, không khẳng định causal effect bằng 3 pp. Net cho 500 assignments bằng giá trị mỗi assignment ×500, ví dụ hàng đầu **−2,6 nghìn×500=−1.300 nghìn=−1,3 triệu VND**.

### 26.1. Một cách tính giá trị thông tin tiếp theo

Nếu dữ liệu pilot còn chưa xác định hiệu quả kinh tế, có thể xem **value of information**: liệu một thử nghiệm lớn hơn hoặc tốt hơn sẽ đổi quyết định rollout nào, mất bao lâu và tốn bao nhiêu? Một nghiên cứu thêm chỉ đáng cân nhắc khi **giá trị kỳ vọng của quyết định tốt hơn sau nghiên cứu vượt chi phí và rủi ro của việc nghiên cứu**.

Không thể tính một EVSI có nghĩa chỉ từ **một CI** nếu chưa nêu prior về treatment effect, payoff theo từng hành động và mô hình quan sát; không giả tạo một con số EVSI để hợp thức hóa “cần thêm dữ liệu”. Khi chưa đủ thông số, hành động hợp lý là **định nghĩa quyết định, chi phí và tiêu chí dừng** trước.

### 26.2. Khi nào không cần đợi thêm thử nghiệm?

- Một policy về quyền riêng tư bắt buộc cần tuân thủ; không A/B thử **vi phạm** để đo conversion.
- Một sai lệch canonicalization được nguồn độc lập xác minh; chỉ cần change review/QA vận hành phù hợp.
- Cần dừng một quá trình đã chứng minh gây hại vượt guardrail theo policy, không đợi thử “có thể tăng doanh thu”.
- Một thử nghiệm bổ sung không đến kịp deadline; cần ra quyết định theo **bằng chứng hiện có**, ghi rõ rủi ro và policy.

**Lưu ý:** Những ví dụ trên nói về **nghĩa vụ, sửa lỗi và kiểm rủi ro**, không phải lời khuyên tự ý sửa production; vẫn cần phê duyệt và bảo vệ người dùng.

## 27. Checklist nghiệm thu khuyến nghị có căn cứ

### 27.1. Đề bài và nguồn số

1. **Decision:** Đã xác định người có quyền quyết định và hành động cụ thể?
2. **Problem vs hypothesis:** Đã phân biệt lỗi dữ liệu đã xác minh với causal hypothesis?
3. **Scope:** Có kỳ, timezone, cohort, eligibility và `data_as_of`?
4. **Grain:** Một record tương ứng appointment/event/customer theo hợp đồng?
5. **Numerator/denominator:** Attended/eligible appointments có đồng nhất lifecycle và cutoff?
6. **Duplicates:** 630 raw vs 600 canonical được đối soát theo identity, không xóa event hợp lệ?
7. **Outcome maturity:** Có đảm bảo đến thời điểm chốt mọi appointment đã có thời gian đủ quan sát outcome?
8. **Source trust:** Đã đối soát ledger/log và kiểm snapshot/version?
9. **PII:** Có giới hạn truy cập địa chỉ, số điện thoại, appointment details, consent?
10. **Arithmetic:** Tổng 600/480/120, từng tỷ lệ và chênh mô tả tự tái tạo được?

### 27.2. Suy luận nhân quả và kiểm giả thuyết

11. **Observational vs causal:** Không gọi gap `+12.5pp` là causal uplift?
12. **Confounders:** Đã kiểm cơ cấu verified và những biến nền quan trọng khác?
13. **Timing:** `verified` được đo **trước reminder**, tránh post-treatment adjustment?
14. **Estimand:** Có nêu rõ population, treatment, control, outcome, unit và time horizon?
15. **Randomization:** Assignment có độc lập với potential outcomes trong population đủ điều kiện?
16. **Interference:** Có kiểm khách nhiều appointments, contamination và cross-arm exposure?
17. **ITT:** Không lọc chỉ nhóm nhận delivered sau assignment làm kết quả chính?
18. **Sample ratio:** Có kiểm SRM trong tổng và từng stratum được randomize?
19. **Data quality:** Có kiểm event missing, delivery failures, late data, outcome attrition?
20. **Power/inference:** Cỡ mẫu, CI, clustering và testing plan đủ cho decision gate?

### 27.3. Giá trị ròng, guardrail và khả năng triển khai

21. **Contribution:** 80 nghìn/lượt đến xem tăng thêm có là marginal profit, không phải doanh thu gộp?
22. **Cost:** 5 nghìn/assignment đã gồm chi phí liên quan, kể cả gửi lỗi/opt-out?
23. **Threshold:** Ngưỡng +6,25 pp có suy ra từ cost/value và được đăng ký trước?
24. **Uncertainty:** CI có được đọc đúng, không gọi non-significant là bằng 0?
25. **Guardrails:** Complaint, opt-out, partner capacity, privacy và user harm đã được đặt ngưỡng?
26. **Reversibility:** Có canary, kill switch, rollback và hậu kiểm?
27. **Ownership:** Có owner phê duyệt, người chịu trách nhiệm QA và business owner?
28. **Decision rule:** Thử nghiệm có tiêu chí go/no-go, deadline và điều kiện thu thêm dữ liệu?
29. **Communication:** Đề xuất nói rõ **đã chứng minh gì / chưa biết gì / việc tiếp theo**?
30. **Audit:** Decision log ghi assumptions, versions, số gốc, thời điểm và kết quả hậu kiểm?

**Quy tắc cuối:** Nếu một đề xuất chỉ ghi “cần thêm dữ liệu” nhưng không chỉ ra **điều kiện đổi hành động**, đó vẫn là một ý tưởng phân tích chưa hoàn thành. Nếu đề xuất ghi “triển khai ngay” mà không có evidence gate, owner và rollback phù hợp, đó là một **khẩu hiệu**, chưa phải khuyến nghị triển khai an toàn.

## 28. Bài tập thực hành

**Quy ước:** Trừ khi ghi rõ **pilot giả định riêng**, các bài tính số đầu dùng bảng **600 lịch hẹn lịch sử** ở mục 4, trong đó raw event receipts = **630** do 30 replay kỹ thuật. Không cộng lịch sử với pilot; tất cả số là dữ liệu tổng hợp. Không có thí nghiệm đã chạy thật.

**Bài 1 — Định nghĩa.** Phân biệt finding, giả thuyết nhân quả và khuyến nghị triển khai bằng một câu mỗi loại.

**Bài 2 — Quyền hành động.** Vì sao sửa số đếm replay đã xác minh có thể tiến hành sau QA mà không cần A/B, nhưng gửi nhắc diện rộng chưa được phép từ correlation?

**Bài 3 — Đúng grain.** Có 630 raw rows nhưng 600 canonical IDs. Lệch bao nhiêu dòng và bao nhiêu % so với 600?

**Bài 4 — Tránh xóa nhầm.** Vì sao không dùng `drop_duplicates(appointment_id)` trực tiếp trong bảng event thật nếu một ID có nhiều trạng thái?

**Bài 5 — Tổng lịch sử.** Tính n, attended và not attended từ 4 nhóm.

**Bài 6 — Rate tổng.** Tính attendance rate của toàn bộ lịch sử.

**Bài 7 — Có reminder.** Tính n, attended và rate của nhóm được gửi nhắc.

**Bài 8 — Không reminder.** Tính n, attended và rate của nhóm không gửi nhắc.

**Bài 9 — Chênh gộp.** Tính điểm phần trăm và mức tăng tương đối của attendance giữa hai nhóm.

**Bài 10 — Phân tầng verified.** Tính rate gửi/không gửi ở nhóm verified và chênh.

**Bài 11 — Phân tầng unverified.** Tính rate gửi/không gửi ở nhóm chưa verified và chênh.

**Bài 12 — Cơ cấu.** So share verified trong nhóm gửi nhắc và không gửi nhắc.

**Bài 13 — Chuẩn hóa.** Dùng trọng số verified=2/3, unverified=1/3 cho cả hai nhóm, tính attendance standardized.

**Bài 14 — Claim causal.** Câu “Reminder làm attendance tăng 12,5 pp” đúng hay sai theo bằng chứng hiện có? Giải thích.

**Bài 15 — Không hiệu ứng?** Vì sao observed gap trong hai tầng bằng 0 chưa chứng minh treatment effect bằng 0?

**Bài 16 — Câu giả thuyết kiểm được.** Viết estimand cho thử nghiệm nhắc bổ sung với outcome, population và control phù hợp.

**Bài 17 — ITT.** Một appointment được assigned treatment nhưng gateway không gửi thành công. Khi tính ITT nên giữ hay loại?

**Bài 18 — Interference.** Một khách có 3 lịch hẹn khác nhau. Tại sao randomize mỗi lịch có thể gây vấn đề? Đề xuất cách xử lý.

**Bài 19 — Giá trị kinh tế.** Biết incremental contribution 80 nghìn VND/lượt đến xem tăng thêm và cost 5 nghìn/assignment, tính uplift hòa vốn.

**Bài 20 — Uplift giả định.** Nếu causal effect thật +10 pp, net mỗi treatment assignment trong mô hình là bao nhiêu?

**Bài 21 — Pilot riêng.** Với treatment 405/500 và control 390/500, tính attendance rate mỗi arm và ITT observed lift.

**Bài 22 — Pilot count.** Tính số attended chênh quan sát giữa arms, giải thích vì sao không biết chính xác ai đã đến do treatment.

**Bài 23 — Pilot net.** Với +3 pp, 500 treatment assignments, margin 80 nghìn và cost 5 nghìn, tính net point estimate.

**Bài 24 — Sai số.** Tính Wald SE của uplift dùng `p_t=0.81,p_c=0.78,n_t=n_c=500`.

**Bài 25 — Interval.** Tính khoảng 95% Wald và đối chiếu với 0 và break-even +6,25 pp.

**Bài 26 — Business vs statistical.** Nếu một pilot lớn hơn cho lift +3 pp rất chính xác và statistically significant, có đủ điều kiện rollout với break-even +6,25 pp không?

**Bài 27 — Cổng kiểm.** Kể tối thiểu bốn gate ngoài việc nhìn point estimate có thể ngăn rollout.

**Bài 28 — Sensitivity.** Nếu cost tăng lên 8 nghìn/assignment mà margin vẫn 80 nghìn, ngưỡng hòa vốn mới là bao nhiêu?

**Bài 29 — Viết hai khuyến nghị.** Viết một câu cho data fix và một câu cho reminder hypothesis; mỗi câu phải nêu rõ bằng chứng và bước tiếp theo.

**Bài 30 — Decision memo.** Soạn 6–8 câu cho người có quyền quyết định, không nhầm quan sát lịch sử với pilot, nêu owner, rủi ro và điều kiện cho triển khai.

## 29. Đáp án và tự đối chiếu

1. **Finding:** “Trong lịch sử, tỷ lệ attended là 85% khi có nhắc và 72,5% khi không nhắc.” **Giả thuyết:** “Nhắc bổ sung có thể tạo causal uplift attendance.” **Khuyến nghị:** “Thử nghiệm có kiểm soát nếu đủ quyền, đọc ITT/net value rồi quyết rollout.”
2. Duplicate là **vi phạm đếm theo hợp đồng dữ liệu đã được đối soát**, nên khắc phục với QA/rollback; tác động nhắc lịch là **causal hypothesis** chưa được nhận diện từ nhóm không randomized.
3. `630-600=\boxed{30}` dòng replay; `30/600=\boxed{5\%}` so canonical. Không gọi 30 là lịch hẹn mới.
4. Cùng ID có thể có trạng thái `created/rescheduled/cancelled/attended` hợp lệ, nên xóa theo ID có thể làm sai lifecycle. Phải xác định **logical event identity, version và rule canonical**.
5. `n=300+100+60+140=\boxed{600}`; attended `270+90+36+84=\boxed{480}`; not attended `30+10+24+56=\boxed{120}`.
6. Attendance tổng `480/600=\boxed{80\%}`.
7. Reminder: `n=300+60=\boxed{360}`, attended `270+36=\boxed{306}`, rate `306/360=\boxed{85\%}`.
8. Không reminder: `n=100+140=\boxed{240}`, attended `90+84=\boxed{174}`, rate `174/240=\boxed{72.5\%}`.
9. Gap `85-72.5=\boxed{+12.5\ pp}`; tăng tương đối `12.5/72.5\times100\%\approx\boxed{17.24\%}`.
10. Verified: có nhắc `270/300=90\%`; không nhắc `90/100=90\%`; gap **0 pp**.
11. Unverified: có nhắc `36/60=60\%`; không nhắc `84/140=60\%`; gap **0 pp**.
12. Verified share trong nhóm gửi `300/360=\boxed{83.33\%}`; không gửi `100/240=\boxed{41.67\%}`. Nhóm gửi chứa tỷ lệ verified cao hơn.
13. Standardized có nhắc `(2/3)(0.9)+(1/3)(0.6)=\boxed{0.8}`; không nhắc tương tự **0,8**; gap chuẩn hóa **0 pp**.
14. **Không hợp lệ** ở mức nhân quả. Chênh `+12.5pp` là association; assignment không random, verified khác tỷ trọng và có thể còn hidden confounders.
15. Gap trong strata bằng 0 chỉ cho thấy không còn association trong hai strata của ví dụ. Không quan sát đồng thời hai potential outcomes của cùng appointment và chưa kiểm mọi nhiễu/measurement.
16. Ví dụ: “Với các lịch tương lai đủ điều kiện và đã cho phép, **assignment** gửi một nhắc bổ sung so với không gửi bổ sung có làm đổi xác suất attended đúng cửa sổ bao nhiêu pp?” Có control và follow-up trước outcome.
17. **Giữ** trong arm treatment vì ITT phân tích theo **assignment**. Lọc chỉ successful delivery sẽ tạo selection bias và không còn giữ ý nghĩa randomization.
18. Một khách có thể học/thay đổi hành vi giữa các lịch, gây **interference** và correlated outcomes. Cân nhắc randomize theo **customer** và/hoặc dùng clustered inference phù hợp.
19. `\delta^*=5/80=0.0625=\boxed{+6.25\ pp}`.
20. Net/assignment `80(0.10)-5=\boxed{+3}` nghìn VND; chỉ đúng **nếu causal effect thật +10 pp** và kinh tế tuyến tính được giả định đúng.
21. Treatment `405/500=\boxed{81\%}`; control `390/500=\boxed{78\%}`; ITT point estimate `81-78=\boxed{+3\ pp}`.
22. `405-390=\boxed{15}` attended chênh giữa arms có cùng n. Đây chỉ là **point estimate của counterfactual lift bình quân**, không xác định cá nhân nào được treatment làm thay đổi outcome.
23. Extra visits estimate `500(0.03)=15`; contribution `15(80\,000)=1\,200\,000`; cost `500(5\,000)=2\,500\,000`; net `\boxed{-1\,300\,000\ \mathrm{VND}}`.
24. `SE=\sqrt{.81(.19)/500+.78(.22)/500}=\sqrt{.000651}\approx\boxed{.025515=2.55\ pp}`.
25. `0.03\pm1.96(.025515)\approx[-.020,+.080]` hay **[−2,0;+8,0] pp**. Chứa cả **0** lẫn threshold **+6,25 pp**; chưa chứng minh vượt gate kinh tế.
26. **Chưa đủ.** Nếu causal uplift +3 pp dù chính xác thì net/assignment `80(.03)-5=-2.6` nghìn, dưới break-even; phải xem các mục tiêu phi tiền tệ và guardrails nếu có, không chỉ statistical significance.
27. Consent/opt-out, data trust, randomization & SRM, complaint/partner capacity guardrails, chi phí thực, owner/canary/rollback. Chỉ cần bốn gate nhưng phải nêu được **điều kiện kiểm chứng**.
28. Break-even mới `8/80=0.10=\boxed{+10\ pp}`; chi phí tăng làm gate kinh tế khó hơn.
29. **Data fix:** “Vì đối soát xác nhận 30 replay trong 630 receipts so với 600 appointments, đề xuất sửa idempotency, backfill/restate có regression QA và rollback.” **Reminder:** “Chênh +12,5 pp quan sát bị cơ cấu verified tác động; thiết kế thử nghiệm ngẫu nhiên đúng quyền, đo ITT/chi phí/guardrails trước rollout.”
30. Báo cáo tốt nêu kỳ lịch sử có **600 appointments/630 raw receipts**, trong đó 30 replay phải sửa; tỷ lệ reminder **85% vs 72,5%** là **observational**, trong hai tầng xác thực **90/90%** và **60/60%**. Đề xuất pipeline fix có owner và rollback; reminder chỉ được pilot khi đủ quyền, có randomization, ITT và guardrails. Nếu nêu pilot **giả định riêng 1.000 appointments**, kết quả **+3 pp** có CI xấp xỉ **[−2;+8] pp**, break-even **+6,25 pp**, net point estimate **−1,3 triệu VND** với các cost/value giả định; chưa đủ cơ sở rollout rộng. Nêu ai phê duyệt, deadline và kiểm lại chi phí trước quyết định.

## 30. Ghi nhớ

- **Không đồng nhất số liệu với quyết định.** Một association chỉ nêu điều đã quan sát; một causal hypothesis hỏi điều sẽ đổi **nếu can thiệp**; một recommendation tốt phải có **quy tắc hành động và điều kiện kiểm**.
- **Sửa quy tắc đã xác minh** (như 30 replay trên 600 IDs) có thể là hành động có cơ sở **sau kiểm chứng kỹ thuật, canary và rollback**, không cần một thử nghiệm tác động nhân quả để đo xem lỗi có “đáng sửa” không.
- **Nhắc lịch** trong mẫu lịch sử có attendance **85% vs 72,5%** (chênh gộp **+12,5 pp**), nhưng cơ cấu verified khác hẳn và **within-stratum gaps đều 0 pp**. Không biến chênh gộp thành uplift causally attributable.
- **Thiết kế đúng câu hỏi:** eligible population, assignment, comparator, outcome, ITT, follow-up, unit, interference, sample ratio, delivery logs, consent và guardrails.
- Với giả định **80 nghìn contribution** mỗi lượt attended tăng thêm và **5 nghìn cost** mỗi assignment, cần causal uplift **+6,25 pp** để hòa vốn; giá trị này thay theo cost/margin.
- Pilot giả định **riêng** 500 treatment/500 control có **405/390** attended, point estimate **+3 pp**; interval gần đúng **[−2;+8] pp**, bao gồm 0 và threshold. Net point estimate **−1,3 triệu VND**, không phải lợi nhuận/lỗ đã xảy ra thực tế.
- **Statistical significance không tự bằng business value.** Bằng chứng còn phải đáp ứng an toàn, quyền, khả năng triển khai, chi phí cơ hội và ràng buộc của người quyết định.
- **Chưa rollout** không có nghĩa “không làm gì”: có thể sửa dữ liệu, điều tra nguồn, chuẩn bị pilot hợp lệ, xác minh economics hoặc ghi rõ điểm dừng nếu thu thập tiếp không đáng giá.
- Khuyến nghị có căn cứ luôn nêu **bằng chứng, phạm vi, điều chưa biết, hành động, owner, gate, hạn và rollback**, và không lẫn số liệu tổng hợp học tập với thực tế doanh nghiệp.




