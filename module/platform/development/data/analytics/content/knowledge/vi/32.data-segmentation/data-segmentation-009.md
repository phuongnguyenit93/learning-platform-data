# Kiểm tra nhóm có đủ quy mô, dễ nhận diện và có thể hành động

## 1. Vì sao có phân khúc “rất thú vị” nhưng không nên triển khai?

Một analyst phát hiện nhóm người dùng thường xem nhiều sản phẩm nhưng chưa đặt thuê. Nhóm này có vẻ phù hợp với thông điệp hướng dẫn đặt hàng. Nhưng nếu chỉ có 12 người, dữ liệu hành vi đến trễ hai tuần, không thể ghép đúng người với kênh liên hệ, hoặc không có can thiệp hợp lệ nào giải quyết nguyên nhân, việc đặt tên và vẽ chân dung phân khúc **không tạo ra quyết định khả thi**.

Ở chiều ngược lại, nhóm “tất cả người dùng còn lại” có thể rất đông nhưng gồm nhu cầu, rào cản và phản ứng khác nhau. Quy mô lớn không tự bảo đảm hành động đem lại hiệu quả.

Trong chương **Phân khúc dữ liệu** của **DATA_ANALYTICS**, phân khúc không dừng ở bước tìm cụm hay mô tả nhân khẩu học. Công việc phân tích cần chuyển câu hỏi kinh doanh thành nhóm có thể kiểm tra, đo quy mô, độ chính xác nhận diện, mức độ tiếp cận và khả năng can thiệp; sau đó dùng Python/R/SQL để đánh giá kết quả, kiểm định giả thuyết, phân khúc và dự báo trước khi đưa ra khuyến nghị có căn cứ.

Một phân khúc tốt cho một quyết định cụ thể phải vượt qua **ba câu hỏi khác nhau**:

1. **Đủ quy mô:** Có bao nhiêu người hoặc đơn vị **thực sự đủ điều kiện** và đủ số lượng để vận hành, học hỏi hoặc tạo giá trị kinh tế?
2. **Dễ nhận diện:** Có thể xác định thành viên **trước thời điểm hành động**, với dữ liệu đầy đủ, đúng định danh, đủ mới và quy tắc lặp lại được không?
3. **Có thể hành động:** Có kênh/điểm can thiệp, người chịu trách nhiệm, giả thuyết cơ chế, chi phí chấp nhận được và kết quả cuối có thể đo không?

**Một nhóm lớn nhưng không nhận diện được đúng lúc không phải target vận hành. Một nhóm rất dễ gắn nhãn nhưng không có hành động riêng cũng chưa phải một chiến lược.**

Tất cả dữ liệu, số tiền, xác suất và chiến lược trong bài là **giả định phục vụ đào tạo**, không phản ánh dữ liệu thực của một công ty.

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **phân khúc mô tả**, **nhóm mục tiêu có thể tác động**, **nhóm thỏa điều kiện kênh** và **nhóm thực sự nhận can thiệp**.
- Chọn cohort gốc, grain người dùng, thời điểm khóa feature và cách ưu tiên khi các quy tắc chồng lấn.
- Tính số người, tỷ trọng, tỷ lệ có thể tiếp cận, quy mô triển khai và giới hạn công suất.
- Kiểm tra khả năng nhận diện bằng **định nghĩa vận hành, độ đúng nhãn, precision/recall, độ trễ, identity và tính ổn định**.
- Phân biệt **actionability** với việc đơn giản là có địa chỉ liên hệ hoặc có dashboard lọc ra được.
- Lập kịch bản **incremental outcome và contribution sau chi phí** cho từng phân khúc, với giả định ghi rõ.
- Xếp ưu tiên có ràng buộc ngân sách/công suất mà không nhầm dự báo với hiệu ứng nhân quả đã đo.
- Tránh rò rỉ thông tin hậu can thiệp, sai lệch chọn mẫu, nhầm tương quan với uplift và targeting bất lợi.
- Dùng Python, SQL và R để tái lập bảng số và kiểm tra ranh giới segment.
- Trình bày một bản khuyến nghị có **điều kiện go/no-go, chủ sở hữu, guardrails và cách kiểm chứng**.

## 3. Đặt phân khúc vào đúng loại câu hỏi

Không phải mọi mục đích phân nhóm đều cần cùng tiêu chí:

| Loại phân nhóm | Câu hỏi chính | Điều cần đặc biệt chú ý |
| --- | --- | --- |
| **Báo cáo mô tả** | Ai đang sử dụng sản phẩm, có hành vi khác nhau thế nào? | Nhãn có ý nghĩa, tỷ trọng, sai số đo |
| **Nghiên cứu khám phá** | Có cụm hành vi chưa từng biết? | Độ bền của cụm, khả năng diễn giải, không tự gán nguyên nhân |
| **Dự báo** | Nhóm nào có nguy cơ không hoàn tất booking? | Dự báo ngoài mẫu, calibration, leakage, drift |
| **Nhắm mục tiêu can thiệp** | Ai nên nhận hành động gì để tạo thêm outcome? | Khả năng tác động, kênh, quyền liên lạc, hiệu ứng tăng thêm |
| **Phân tầng thí nghiệm** | Hiệu quả khác nhau theo nhóm định trước không? | Biến trước treatment, số mẫu, interaction và multiplicity |
| **Phân bổ công suất** | Phục vụ nhóm nào trước khi giới hạn 3.000 lượt hỗ trợ? | Giá trị biên, đơn vị công suất, rủi ro và công bằng |

Bài tập trung vào **kiểm tra tính khả thi của nhóm để đưa ra hành động**. Một cụm từ K-means có silhouette score tốt vẫn có thể thất bại vì không thể gắn membership vào user trong hệ thống tác nghiệp. Ngược lại, một rule đơn giản nhưng kiểm tra được, cập nhật kịp và có hành động rõ ràng có thể hữu ích hơn.

## 4. Hợp đồng phân tích: cohort, thời điểm và đơn vị

Ta xét một nền tảng tìm kiếm/đặt thuê giả định. Trước khi chia nhóm, chốt contract:

| Thành phần | Quy ước minh họa |
| --- | --- |
| Quyết định | Phân bổ hỗ trợ/hướng dẫn theo đặc điểm trước can thiệp để tăng **người có booking confirmed** |
| **t0** | **01/10/2026 lúc 00:00, Asia/Ho_Chi_Minh** |
| Cohort | **12.000 canonical users** đủ điều kiện tại t0; mỗi người đúng một dòng |
| Đơn vị phân khúc | **canonical_user_id**, không phải session, thiết bị hay event |
| Feature | Chỉ sử dụng những sự kiện thực sự xảy ra **trước t0**, đã qua QA và watermark |
| Nhóm hành vi | B, A, C theo thứ tự ưu tiên; **D là phần còn lại** |
| Reachability | Contact/consent/đường tiếp cận **hợp lệ tại t0**, không phải delivered sau treatment |
| Mục tiêu hậu can thiệp | Có ≥1 booking confirmed hợp lệ trong **14 ngày sau t0** |
| Đơn vị kinh tế | Contribution margin **250.000 VNĐ trên một confirmed user tăng thêm** |
| Chi phí nhắm mục tiêu | Chi phí biến đổi giả định **trên một user contactable được phân bổ can thiệp** |
| Nguồn booking | **Booking domain state**, không phải client success screen |
| Độ tin cậy | Uplift và margin đều là **kịch bản minh họa, chưa được A/B xác nhận** |

Mỗi user thuộc một phân khúc tại t0; membership được giữ cố định để phân tích outcome 14 ngày. Trong sản xuất có thể chấm điểm mới hàng ngày, nhưng **không được thay membership giữa kỳ rồi tính cùng một cohort như không đổi**.

Nguồn gốc của 12.000 users là **quần thể có thể phân tích sau khi đã có đủ dữ liệu để chấm rule**, không mặc nhiên là toàn bộ thị trường. Nếu người dùng không có identity/feature rõ, phải báo **unknown/unclassified** và tỷ lệ thiếu so với dân số gốc, không tự ép họ vào nhóm D như bằng chứng đầy đủ.

## 5. Quy tắc nhận diện có thứ tự để không đếm một người hai lần

Đặt bốn nhóm với thứ tự **B → A → C → D**:

1. **B — Checkout gặp lỗi gần đây:** có tín hiệu lỗi thanh toán hợp lệ trong 7 ngày trước t0 và chưa có booking confirmed khắc phục theo contract. Đây là nhóm cần hỗ trợ lỗi thanh toán, ưu tiên trước nhóm khác.
2. **A — Khám phá sâu, chưa khởi tạo booking:** nếu **không thuộc B**, có ít nhất ba lượt xem listing hợp lệ trong 7 ngày trước t0 và chưa có booking_started hợp lệ trong 7 ngày đó.
3. **C — Từng quan tâm nhưng vắng 28–55 ngày:** nếu **không thuộc B/A**, có qualifying event gần nhất **từ 28 tới dưới 56 ngày trước t0**, không có qualifying event trong 28 ngày gần nhất và từng lưu listing trong phạm vi lịch sử cho phép.
4. **D — Các trường hợp còn lại đã phân loại đủ dữ liệu:** không đáp ứng B/A/C. Đây là nhóm đối chiếu/mô tả, chưa được coi là một target có hành động chung.

Feature được định nghĩa theo thời điểm **event occurred_at trước t0**, không lấy ingestion time hay hành vi trong 14 ngày outcome. Nếu một người vừa gặp checkout error vừa xem nhiều listing, người đó **chỉ vào B**, không còn ở A.

Quy tắc có thể thay đổi theo product, nhưng phải giữ **semantic event và độ dài lookback có căn cứ**. Vắng 28 ngày chỉ phù hợp nếu chu kỳ sử dụng của sản phẩm hỗ trợ cách hiểu đó; không có tiêu chuẩn chung nói 28 ngày luôn là churn.

### Venn overlap và thứ tự ưu tiên

Ví dụ user U-X có payment_failed và bốn lượt listing_viewed trong 7 ngày; nếu B được ưu tiên trước A, U-X chỉ nằm trong **B**. Nếu không có thứ tự, user có thể được gửi hai thông điệp không tương thích và tổng segment counts có thể vượt tổng cohort.

\[
\boxed{S_B\cap S_A=S_B\cap S_C=S_A\cap S_C=\varnothing}
\]

cho các **tập kết quả sau khi áp thứ tự ưu tiên**, và:

\[
\boxed{S_A\cup S_B\cup S_C\cup S_D=U_{\mathrm{classified}}}.
\]

Đây là bất biến của **bộ phân khúc loại trừ nhau**. Các tag hành vi gốc vẫn có thể chồng lấn; không được giả sử mọi taxonomy đều loại trừ nhau.

## 6. Bảng quy mô bốn phân khúc giả định

| Nhóm | Mô tả ngắn | Users trong nhóm | Tỷ trọng cohort | **Contactable tại t0** | Contactability |
| --- | --- | ---: | ---: | ---: | ---: |
| **A** | Khám phá sâu, chưa bắt đầu booking | **3.000** | **25%** | **2.400** | **80%** |
| **B** | Checkout lỗi gần đây | **1.200** | **10%** | **900** | **75%** |
| **C** | Từng lưu listing, vắng 28–55 ngày | **2.400** | **20%** | **1.680** | **70%** |
| **D** | Khác, chưa có một hành động chung | **5.400** | **45%** | **2.700** | **50%** |
| **Tổng** | **12.000 người phân loại duy nhất** | **12.000** | **100%** | **7.680** | **64%** |

Đây là **bảng đã áp quy tắc ưu tiên**: A/B/C/D không chồng lấn và mỗi người nằm ở đúng một dòng. Contactable là người có thể được tiếp cận hợp lệ tại t0 theo kênh có chính sách rõ; nó **không có nghĩa đã được gửi hoặc đã nhận thông điệp**.

Nếu chỉ nhìn số lượng nhóm, **D lớn nhất (45%)**. Nhưng nhóm này chưa có hành vi chung để xây thông điệp, và chỉ 50% có thể liên hệ. Việc chọn D chỉ vì đông là ví dụ điển hình của **segment có quy mô nhưng thiếu actionability**.

## 7. “Đủ quy mô” cần mẫu số và mục đích sử dụng

Ký hiệu:

- \(N\): số người trong **eligible classified universe** tại t0.
- \(n_s\): số người thuộc phân khúc \(s\).
- \(c_s\): số người có thể liên hệ hợp lệ và có đường tiếp cận tại t0.
- \(\mathrm{Share}_s=n_s/N\).
- \(\mathrm{Contactability}_s=c_s/n_s\).

Ví dụ với B:

\[
\mathrm{Share}_B=\frac{1.200}{12.000}=\boxed{10\%},
\]

\[
\mathrm{Contactability}_B=\frac{900}{1.200}=\boxed{75\%}.
\]

Với toàn cohort:

\[
\sum_s n_s=12.000,\qquad
\sum_s c_s=7.680,\qquad
\frac{7.680}{12.000}=\boxed{64\%}.
\]

**Quy mô có ba tầng khác nhau:**

| Tầng | Ví dụ B | Câu hỏi |
| --- | ---: | --- |
| **Segment membership** | **1.200** | Bao nhiêu người thỏa rule tại t0? |
| **Contactable/eligible for channel** | **900** | Bao nhiêu người có thể phân bổ hành động hợp lệ? |
| **Actually delivered/served** | Chưa biết | Bao nhiêu người thật sự nhận được sau khi triển khai? |

Nếu chỉ có 900 người contactable, không được nhân uplift can thiệp qua kênh với 1.200 thành viên của B. Ngược lại, nếu chiến lược là **sửa lỗi backend áp dụng cho tất cả**, mô hình “chỉ contactable” có thể không phù hợp; khi đó phải xây tập exposed/eligible riêng và tính từ đầu.

### Ngưỡng quy mô không có giá trị phổ quát

Một quy tắc thử nghiệm nội bộ **giả định để minh họa** có thể yêu cầu **≥500 contactable users** trước khi đầu tư một pilot vận hành. Nhưng 500 có thể đủ để thử quy trình, **không đủ để chứng minh uplift nhỏ bằng kiểm định thống kê**. Ngưỡng thật phải phụ thuộc chi phí tối thiểu, độ lớn hiệu ứng, biến động outcome, randomization, công suất và khả năng lặp cohort.

## 8. “Dễ nhận diện” không chỉ là có câu lệnh lọc dữ liệu

Một phân khúc nhận diện được cần trả lời:

| Tiêu chí | Câu hỏi kiểm tra |
| --- | --- |
| **Rule xác định** | Cùng bản dữ liệu và t0, hai hệ thống có gán cùng user vào nhóm? |
| **Dữ liệu có sẵn trước hành động** | Tín hiệu membership có được ghi nhận **trước** khi contact? |
| **Định danh** | Có canonical user_id liên kết đúng với booking, consent và kênh? |
| **Độ mới** | Segment B cần phản ứng trong 24 giờ: feature có cập nhật kịp? |
| **Nguồn chuẩn** | Payment failure và booking confirmed lấy từ trạng thái nghiệp vụ hay màn hình client? |
| **Chất lượng event** | Retry, missing events, clock skew, bot và JOIN fanout đã xử lý? |
| **Độ đầy đủ** | Không thấy event là 0 thật hay thiếu nguồn? |
| **Tính ổn định** | Nhóm có đổi thành viên bất thường vì pipeline/app version? |
| **Khả năng giải thích** | Owner có mô tả được vì sao người được gắn nhãn? |
| **Khả năng triển khai** | CRM, app hay service hành động có đọc được đúng ID/segment version? |

**Có thể viết SQL để lọc user không đồng nghĩa có thể nhận diện chính xác trong production.** Một rule cần backfill ba ngày mới có feature đúng sẽ không hữu dụng cho thông điệp cần gửi trong giờ đầu sau checkout failed.

## 9. Độ đúng của nhãn: precision và recall trên mẫu được đối soát

Giả sử kiểm tra **200 trường hợp** trong một bài audit độc lập nhằm so nhãn model/rule với **membership thực theo một tiêu chuẩn nghiệp vụ đã định**, có:

| | Audit: thực sự thuộc target | Audit: không thuộc target | Tổng theo hệ thống |
| --- | ---: | ---: | ---: |
| **Hệ thống gán vào target** | **TP = 64** | **FP = 16** | **80** |
| **Hệ thống gán ngoài target** | **FN = 24** | **TN = 96** | **120** |
| **Tổng audit** | **88** | **112** | **200** |

Các phép tính:

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
=\frac{64}{80}
=\boxed{80\%}.
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
=\frac{64}{88}
\approx\boxed{72{,}73\%}.
\]

\[
\mathrm{Specificity}=\frac{TN}{TN+FP}
=\frac{96}{112}
\approx\boxed{85{,}71\%}.
\]

\[
\mathrm{Accuracy}=\frac{TP+TN}{200}
=\frac{160}{200}
=\boxed{80\%}.
\]

**Đây là micro-audit độc lập, không phải sample lấy ra từ bảng 12.000 với các nhãn đã được kiểm chứng.** Nếu audit được chọn theo tỷ lệ dự đoán hoặc lấy mẫu không ngẫu nhiên, precision/recall toàn cohort có thể cần **trọng số theo thiết kế lấy mẫu**. Nhãn “thực sự đúng” phải có tiêu chuẩn kiểm toán đáng tin; ý kiến chủ quan của một người đánh giá không tự là ground truth.

**Khi nào quan tâm precision hơn recall?** Nếu sai nhãn làm gửi thông điệp nhạy cảm hoặc tốn tiền, FP có chi phí lớn. Nếu bỏ sót người đang gặp lỗi checkout gây thiệt hại cao, FN cũng quan trọng. Cần đặt ngưỡng theo **trade-off kinh tế, quyền riêng tư và mức gây phiền**, không mặc định 80% đủ cho mọi use case.

## 10. Phân biệt kích thước phân khúc với tỷ lệ đúng nhãn

Giả sử bộ rule gắn 1.200 người vào B nhưng audit cho thấy có false positives. **Không được** xem 1.200 là “số người thực sự có lỗi checkout” với độ chắc chắn tuyệt đối. Đồng thời, không đơn giản lấy 1.200 × 80% precision từ **một micro-audit không đại diện** rồi công bố đúng 960 người có lỗi.

Quy trình hợp lý:

1. Định nghĩa **membership theo rule** và số lượng người hệ thống sẽ phân bổ.
2. Lập mẫu kiểm toán đại diện, có nhãn xác minh từ nguồn phù hợp.
3. Ước lượng precision/recall với uncertainty và trọng số nếu cần.
4. Xem **false-positive harms** và người bị bỏ sót.
5. Kiểm tra khác nhau theo app version, market, kênh, mức hoạt động và thời gian.
6. Nếu sai nhãn nhiều, điều chỉnh rule hoặc tạo trạng thái **UNKNOWN** thay vì triển khai như đã đúng.

**Segment membership count**, **ước lượng số thành viên đúng** và **số contactable users** là ba con số khác nhau. Khi làm forecast, nói rõ đang dùng con số nào.

## 11. Tính ổn định: segment có tồn tại khi thời gian trôi qua?

Một phân khúc lý tưởng không nhất thiết giữ nguyên thành viên mãi mãi; người vừa checkout lỗi phải rời nhóm khi lỗi được giải quyết. Nhưng **biến động do dữ liệu hoặc đo lường** khác với biến động hành vi thật.

Nên chụp lại nhiều snapshot trước khi ra quyết định:

- **Share theo ngày/tuần:** tỷ lệ nhóm B có tăng đột ngột sau release app không?
- **Entry/exit rate:** user mới vào/ra vì điều kiện hành vi hay do event đến muộn?
- **Precision audit theo snapshot:** tỷ lệ sai nhãn có tăng trên một thị trường?
- **Feature missingness/coverage:** nếu client SDK hỏng, A có thể trông nhỏ đi.
- **Cơ chế churn của rule:** cửa sổ rolling 7/28 ngày khiến membership thay đổi **theo thiết kế**, không phải drift lỗi.
- **Độ ổn định của hành động:** team vận hành có thể xử lý trước khi user tự rời segment không?

Có thể dùng population stability index (PSI), Jensen–Shannon divergence, set overlap hoặc biểu đồ phân bố để **phát hiện tín hiệu drift**, nhưng các ngưỡng cảnh báo phải được hiệu chỉnh theo thực tiễn. **PSI vượt một ngưỡng quen thuộc không tự chứng minh dữ liệu sai hoặc mô hình hết tác dụng.**

Khi segment phục vụ chiến dịch hàng ngày, nên lưu **segment_version, scoring_as_of, source_watermark và membership snapshot** để audit quyết định tại thời điểm gửi.

## 12. Reachability: có nhắm đến được người đúng cách?

Reachability là khả năng triển khai một hành động **được phép và thực tế**, không phải chỉ sự tồn tại của địa chỉ email.

Để coi người dùng là contactable trong ví dụ, cần:

- Quyền liên hệ/consent hoặc cơ sở xử lý hợp lệ cho **kênh** và **mục đích** cụ thể.
- Kênh hoạt động (email, push token, in-app entry point hoặc hỗ trợ tùy chiến lược).
- Đúng canonical ID, market và policy về frequency cap/suppression.
- Nhận diện trước lúc hành động còn hữu ích (B có thể cần trong vòng 24 giờ từ lỗi).
- Không nằm trong danh sách opt-out, không vượt giới hạn contact, không có rủi ro nhắm mục tiêu không phù hợp.

Phân biệt rõ:

\[
\mathrm{Contactable}_s
\neq\mathrm{Delivered}_s
\neq\mathrm{Opened}_s
\neq\mathrm{Responded}_s.
\]

Các mức delivered/opened/responded xảy ra **sau khi phân bổ can thiệp**; chúng là thông tin vận hành, không được dùng để âm thầm thay mẫu số ITT nếu đánh giá hiệu quả bằng A/B.

Trong bảng minh họa A có 2.400 contactable/3.000 members; 600 người còn lại không nên nhận một thông điệp chỉ vì họ thuộc nhóm hành vi. **Không được làm ngơ consent để tăng reach.**

## 13. Addressable khác reachable: biết ai cũng chưa chắc sửa được

Một người trong B gặp lỗi payment, hệ thống biết ID và có thể liên hệ, nhưng nguyên nhân có thể là:

- Lỗi giao diện mà hướng dẫn giúp vượt qua.
- Kênh thanh toán tạm không hoạt động, cần thay đổi kỹ thuật.
- Ngân hàng từ chối hợp lệ, không thể “thuyết phục” bằng UX.
- Người dùng hủy ý định vì giá/tồn kho, không phải lỗi kỹ thuật.
- Event payment_failed bị phát lại nhưng user đã đặt thành công sau đó.

**Contactable** nói có thể tiếp cận; **addressable** nói tồn tại cơ chế can thiệp có khả năng đổi kết quả của chính người ấy. Hai tỷ lệ khác nhau.

Ví dụ một segment có **900 contactable** nhưng chỉ **300 gặp lỗi mà hỗ trợ có thể xử lý**, thì **không nên** tính lợi ích với 900 như tất cả đều addressable nếu uplift được định nghĩa là “xác suất cứu lỗi trên 300”. Cần chỉ rõ:

\[
\mathrm{EligibleForFix}_s
=\mathrm{Contactable}_s
\times\Pr(\mathrm{addressable}\mid s,\mathrm{contactable}),
\]

rồi mới dùng tỷ lệ thành công của biện pháp **trên mẫu tương ứng**. Trong bảng cơ sở sắp tới, uplift được **giả định trực tiếp trên toàn contactable được phân bổ**, nên không nhân thêm tỷ lệ addressable lần hai.

## 14. Một phân khúc có thể hành động cần có “tờ điều trị”

Đề xuất nên chỉ rõ:

| Trường | Ví dụ nhóm B |
| --- | --- |
| **Rule** | Checkout lỗi trong 7 ngày, chưa có booking confirmed khắc phục |
| **Đối tượng** | 1.200 members, 900 contactable tại t0 |
| **Pain point giả định** | Người gặp lỗi không hiểu cách khắc phục/đổi phương thức thanh toán |
| **Intervention** | Hướng dẫn xử lý lỗi phù hợp, dẫn về luồng an toàn, không yêu cầu chia sẻ thông tin nhạy cảm |
| **Kênh & SLA** | Kênh hỗ trợ được phép, nhắm trong 24 giờ; dữ liệu lỗi cập nhật đủ mới |
| **Owner** | Product checkout + đội thanh toán + CRM/Support |
| **Primary outcome** | User có ≥1 booking confirmed trong 14 ngày từ t0 |
| **Guardrails** | Khiếu nại, opt-out, lỗi thanh toán lặp, fraud, refund |
| **Đơn vị quyết định** | Liên hệ một canonical user tối đa một lần theo campaign policy |
| **Cách kiểm chứng** | Holdout/A/B user-level trước hành động, giữ ITT denominator |
| **Ngưỡng dừng** | Vi phạm consent hoặc guardrail trước lợi ích KPI |

Nếu owner không thể trả lời “ai thực hiện điều gì, lúc nào, qua hệ thống nào, thay đổi outcome nào và đo bằng gì”, phân khúc **chưa sẵn sàng hành động**, dù mô tả rất hay.

## 15. Mô hình giá trị kỳ vọng trên đúng quần thể được phân bổ

Ký hiệu cho mỗi phân khúc \(s\):

- \(n_s\): số members.
- \(c_s\): số **contactable tại t0**.
- \(p_{0,s}\): tỷ lệ confirmed nền **trên contactable**, trong 14 ngày.
- \(\delta_s\): **chênh xác suất confirmed tuyệt đối do can thiệp trên contactable được phân bổ** (đơn vị pp, giả định).
- \(m_s\): contribution margin trên mỗi **confirmed user tăng thêm**.
- \(k_s\): chi phí biến đổi trên mỗi contactable **được phân bổ can thiệp**.

Giả sử \(p_{0,s}+\delta_s\) nằm trong [0,1], không có tác động giữa các nhóm, nguồn đủ, và uplift áp dụng cho cùng quần thể:

\[
\boxed{
\mathrm{AdditionalConfirmed}_s=c_s\delta_s.
}
\]

\[
\boxed{
\mathrm{IncrementalContribution}_s=c_s\delta_s m_s.
}
\]

\[
\boxed{
\mathrm{NetVariableValue}_s=c_s(\delta_s m_s-k_s).
}
\]

**Đây là mô hình kịch bản**, chưa tự chứng minh \(\delta_s\) là tác động nhân quả. Muốn đánh giá chính sách trên một người được phân bổ, cần ước lượng uplift theo assignment/ITT. Nếu trong thực tế chỉ một phần người nhận tin, hiệu ứng trên assignment đã **bao gồm** rủi ro delivery; không được nhân/chiết trừ delivery thêm lần nữa khi uplift vốn được đo trên assigned.

Các giá trị chưa trừ **chi phí cố định, cơ hội, tổn hại dài hạn và uncertainty**. Không gọi net variable value là net profit hoặc ROI toàn chiến dịch.

## 16. Bốn kịch bản uplift và kinh tế cho 12.000 người

Giả định contribution margin \(m=250.000\) VNĐ trên mỗi incremental confirmed user ở cả bốn nhóm. Mọi uplift sau đây là **điểm phần trăm tuyệt đối được giả định trên contactable users**, không phải số quan sát từ experiment:

| Nhóm | Contactable \(c_s\) | Baseline confirmed 14d | **Uplift giả định** | Cost/contactable | Incremental confirmed kỳ vọng |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A** | **2.400** | **8%** | **+2 đpt** | **3.000 VNĐ** | **48** |
| **B** | **900** | **20%** | **+5 đpt** | **4.000 VNĐ** | **45** |
| **C** | **1.680** | **3%** | **+1,5 đpt** | **2.500 VNĐ** | **25,2** |
| **D** | **2.700** | **10%** | **+0,3 đpt** | **3.000 VNĐ** | **8,1** |
| **Tổng giả định** | **7.680** | Không gộp baseline bằng trung bình giản đơn | Không cộng tỷ lệ | — | **126,3** |

**Số người thập phân là kỳ vọng toán học**, không phải quan sát có 0,2 người. Ở production có thể báo khoảng 25 trường hợp kỳ vọng, nhưng không được nói chính xác 25 người sẽ converted.

Ví dụ B:

\[
\mathrm{AdditionalConfirmed}_B=900\times0{,}05=\boxed{45}.
\]

\[
\mathrm{GrossContribution}_B=45\times250.000
=\boxed{11.250.000\ \mathrm{VNĐ}}.
\]

\[
\mathrm{VariableCost}_B=900\times4.000
=\boxed{3.600.000\ \mathrm{VNĐ}}.
\]

\[
\boxed{\mathrm{NetVariableValue}_B=7.650.000\ \mathrm{VNĐ}}.
\]

Không nhân 1.200 members với 5 đpt vì kịch bản nhắm qua **kênh contactable 900 người**. Nếu fix backend áp dụng tới cả 1.200 thành viên, đó là **một intervention và một estimand khác**.

## 17. Bảng cơ hội sau chi phí: đông nhất không có nghĩa giá trị nhất

| Nhóm | Confirmed thêm kỳ vọng | Gross contribution | Chi phí biến đổi | **Net variable value** | **Net value/contactable** |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A** | **48** | **12.000.000** | **7.200.000** | **4.800.000** | **2.000 VNĐ** |
| **B** | **45** | **11.250.000** | **3.600.000** | **7.650.000** | **8.500 VNĐ** |
| **C** | **25,2** | **6.300.000** | **4.200.000** | **2.100.000** | **1.250 VNĐ** |
| **D** | **8,1** | **2.025.000** | **8.100.000** | **−6.075.000** | **−2.250 VNĐ** |
| **Tổng nếu nhắm tất cả** | **126,3** | **31.575.000** | **23.100.000** | **8.475.000** | — |

**Đơn vị các cột tiền là VNĐ, theo một cohort tại t0, trước fixed costs.**

Tính toán:

\[
\mathrm{NetValue}_A=2.400(0{,}02\times250.000-3.000)
=\boxed{4.800.000}.
\]

\[
\mathrm{NetValue}_C=1.680(0{,}015\times250.000-2.500)
=\boxed{2.100.000}.
\]

\[
\mathrm{NetValue}_D=2.700(0{,}003\times250.000-3.000)
=\boxed{-6.075.000}.
\]

Nếu chỉ chọn **A+B+C** theo các giả định trên:

- Số contactable được phân bổ: \(2.400+900+1.680=\boxed{4.980}\).
- Confirmed thêm kỳ vọng: \(48+45+25{,}2=\boxed{118{,}2}\).
- Gross contribution: \(12+11{,}25+6{,}3=\boxed{29{,}55\ \text{triệu VNĐ}}\).
- Biến phí: \(7{,}2+3{,}6+4{,}2=\boxed{15{,}0\ \text{triệu VNĐ}}\).
- Net variable value: **14,55 triệu VNĐ**, cao hơn phương án gửi cho tất cả **8,475 triệu VNĐ**.

Đây chỉ là phép minh họa **tác hại của target cả nhóm không có cơ chế/giá trị riêng**. Không có bằng chứng rằng nhóm D thực sự sẽ lỗ hoặc B thực sự có uplift +5 đpt trước khi thử nghiệm.

## 18. Khi bị giới hạn công suất: ưu tiên theo giá trị biên

Giả sử đội vận hành chỉ phục vụ tối đa **3.000 người** ở t0, mỗi người sử dụng **một đơn vị công suất**, không có ràng buộc khác ngoài những guardrails đã đạt và chi phí biến đổi:

| Nhóm | Net/contactable kỳ vọng | Số contactable tối đa | Thứ tự theo net biên |
| --- | ---: | ---: | --- |
| **B** | **8.500 VNĐ** | 900 | **1** |
| **A** | **2.000 VNĐ** | 2.400 | **2** |
| **C** | **1.250 VNĐ** | 1.680 | **3** |
| **D** | **−2.250 VNĐ** | 2.700 | Không chọn |

Với các giả định **giá trị biên cố định, nhóm loại trừ nhau và mọi lượt phục vụ có chi phí công suất như nhau**, chọn:

1. **900 người B**.
2. **2.100 người A** để đủ công suất 3.000.

Tổng theo mô hình:

\[
\mathrm{IncrementalConfirmed}
=900\times0{,}05+2.100\times0{,}02
=\boxed{87}.
\]

\[
\mathrm{GrossContribution}
=87\times250.000
=\boxed{21.750.000\ \mathrm{VNĐ}}.
\]

\[
\mathrm{VariableCost}
=900\times4.000+2.100\times3.000
=\boxed{9.900.000\ \mathrm{VNĐ}}.
\]

\[
\boxed{\mathrm{NetVariableValue}=11.850.000\ \mathrm{VNĐ}}.
\]

Nếu có **5.000 lượt công suất**, có thể chọn hết B900 + A2.400 + C1.680 = **4.980** và **không buộc lấp 20 lượt còn lại bằng D đang có giá trị biên âm**.

**Cảnh báo:** xếp theo net/contactable chỉ tối ưu trong mô hình đơn giản trên. Nếu B cần 20 phút hỗ trợ còn A cần 2 phút, phải tối ưu theo **giá trị trên đơn vị nguồn lực khan hiếm**, có SLA, ngân sách, fairness và ngưỡng rủi ro; không chỉ sort theo một cột. Trong bài, “mỗi người một đơn vị công suất” được giả định rõ để phép tính nhất quán.

## 19. Break-even uplift: can thiệp cần tốt đến mức nào mới không lỗ biến phí?

Với mỗi contactable user, lợi ích biên giả định:

\[
\mathrm{NetPerUser}_s=\delta_s m_s-k_s.
\]

Nếu margin \(m_s>0\), điểm hòa vốn **biến phí**:

\[
\boxed{\delta_{s,\mathrm{break-even}}=\frac{k_s}{m_s}.}
\]

Ở bảng ví dụ \(m_s=250.000\) VNĐ:

| Nhóm | Chi phí/contactable | **Uplift hòa vốn theo pp** | Uplift giả định | Chênh so hòa vốn |
| --- | ---: | ---: | ---: | --- |
| **A** | 3.000 VNĐ | **1,2 đpt** | **2,0 đpt** | +0,8 đpt |
| **B** | 4.000 VNĐ | **1,6 đpt** | **5,0 đpt** | +3,4 đpt |
| **C** | 2.500 VNĐ | **1,0 đpt** | **1,5 đpt** | +0,5 đpt |
| **D** | 3.000 VNĐ | **1,2 đpt** | **0,3 đpt** | −0,9 đpt |

Các ngưỡng này **chưa tính fixed costs**, rủi ro hủy/hoàn, opt-out và uncertainty. Không thể kết luận B đáng đầu tư chỉ vì “giả định 5 đpt vượt 1,6 đpt”; cần kiểm chứng liệu 5 đpt có khả thi hay không, và liệu margin trên incremental booking user có đúng hay không.

Nếu intervention chỉ áp dụng cho 30% người gặp một lỗi cụ thể trong B, phải khớp **tỷ lệ uplift** với denominator tương ứng. Trộn “tỷ lệ cứu nhóm lỗi” với “chi phí trên toàn contactable” sẽ làm break-even bị ước lượng sai.

## 20. Quy mô đủ vận hành chưa chắc đủ kiểm định thống kê

Trong ví dụ, B có **900 contactable**. Một thử nghiệm chia 1:1 ở cùng cohort cho khoảng **450 người mỗi nhánh**. Nếu tỷ lệ confirmed nền là 20% và hiệu ứng thực mong muốn là **+5 điểm phần trăm** (20%→25%), dữ liệu nhị phân có biến động tự nhiên đáng kể.

Một xấp xỉ lập kế hoạch cỡ mẫu **hai tỷ lệ độc lập**, kiểm định hai phía alpha=0,05, power khoảng 80%, bỏ qua phân tầng/cụm/multiple tests:

\[
n_{\mathrm{per\ arm}}\approx
\frac{
\left[
1{,}96\sqrt{2\bar p(1-\bar p)}
+0{,}84\sqrt{p_0(1-p_0)+p_1(1-p_1)}
\right]^2
}{
(p_1-p_0)^2
},
\quad
\bar p=\frac{p_0+p_1}{2}.
\]

Với \(p_0=0{,}20\), \(p_1=0{,}25\), ước tính **khoảng 1.100 người mỗi nhánh** (khoảng 2.200 tổng), lớn hơn 900 contactable ở snapshot duy nhất.

**Kết luận đúng:** B đủ người để xây pilot/canary và học về quy trình, nhưng một lần thử trên 900 người có thể **thiếu power để khẳng định uplift +5 đpt** bằng thiết kế đơn giản này. Có thể tích lũy nhiều cohort đủ điều kiện, chạy lâu hơn hoặc dùng thiết kế hiệu quả hơn với phân tầng và covariate adjustment được định trước; đồng thời cần tránh liên hệ lặp lại gây nhiễu hoặc vượt giới hạn quyền liên lạc.

**Không có một ngưỡng số người “đủ lớn” cho tất cả các phân khúc.** Độ lớn hiệu ứng cần phát hiện, phương sai, baseline, randomization unit và tiêu chí quyết định mới xác định yêu cầu mẫu.

## 21. Tại sao tỷ lệ lịch sử không tự cho biết can thiệp tạo uplift?

Trong bảng, B có baseline confirmed **20%**, A **8%**, C **3%**. Đây chỉ là tỷ lệ kết quả nền (giả định) ở các quần thể khác nhau. Không có nghĩa B là nhóm dễ tăng chuyển đổi nhất khi gửi hướng dẫn.

Hai sai lầm phổ biến:

- **Target nhóm có tỷ lệ chuyển đổi cao**: có thể đó là những người tự đặt được mà không cần can thiệp, làm lãng phí liên hệ.
- **Target nhóm có nguy cơ rời cao**: có thể những người đó quá khó cứu hoặc không có nhu cầu, nên uplift thấp dù baseline rất thấp.

Điều cần cho hành động là **tác động tăng thêm**:

\[
\tau_s=
\mathbb E[Y(1)-Y(0)\mid S=s],
\]

trong đó \(S=s\) được xác định bằng **thông tin trước treatment**, \(Y(1)\) là outcome dưới chính sách can thiệp và \(Y(0)\) là outcome nếu không được gán can thiệp, cùng cửa sổ đo.

Ta **không đồng thời quan sát** \(Y(1)\) và \(Y(0)\) trên cùng người. Số \(\delta_s\) của bảng kịch bản chưa phải \(\tau_s\) được đo. Cần randomized control hoặc một thiết kế nhân quả với giả định được kiểm tra.

**Propensity to buy** và **uplift from a message** là hai mô hình khác nhau: người có xác suất mua cao chưa chắc hưởng lợi từ tin nhắn; người có xác suất mua thấp chưa chắc được cứu dễ.

## 22. Thiết kế thử nghiệm để biến phân khúc thành chính sách

Với nhóm B, một pilot có thể:

1. **Khóa membership và contactability tại t0**, trước khi triển khai can thiệp.
2. Randomize **canonical users contactable** giữa thông điệp/hỗ trợ mới và holdout, giữ assignment ổn định xuyên thiết bị.
3. Ghi **assigned** của hai arm, không chỉ delivered/opened hoặc clicked.
4. Chốt primary là **user có ≥1 booking confirmed trong 14 ngày** theo domain, cùng denominator.
5. Chốt guardrails: complaint, opt-out, retry lỗi, refund, fraud và thời gian hỗ trợ.
6. Kiểm tra sample ratio mismatch, cân bằng feature pre-treatment, contamination và dữ liệu bị thiếu theo arm.
7. Phân tích **ITT** trên toàn bộ assigned users; đánh giá delivery như diagnostic, không lọc sau randomization để tuyên bố causal.
8. Báo RD/CI (hoặc posterior interval theo mô hình được chốt), số người tăng thêm và net value với uncertainty.

Nếu B gồm người có lỗi cần sửa ngay vì an toàn, pháp lý hoặc nghĩa vụ dịch vụ, **không trì hoãn sửa lỗi nghiêm trọng chỉ để giữ nhóm đối chứng**. Có thể thử nghiệm cách hỗ trợ hoặc thông điệp khi phù hợp và an toàn, nhưng những sửa lỗi bắt buộc phải triển khai theo quy trình vận hành.

Các phân khúc A/B/C được xác định trước treatment, nhưng nếu thử nghiệm đồng thời trên nhiều phân khúc, cần có **kế hoạch kiểm định tương tác và kiểm soát false discoveries**. Quan sát p-value nhỏ ở B và p-value lớn ở A **không chứng minh hiệu ứng hai nhóm khác nhau**.

## 23. Cửa sổ quyết định quan trọng không kém cửa sổ dữ liệu

Một rule đúng về mặt SQL có thể đến **quá trễ**:

| Nhóm | Cửa sổ hành vi phát hiện | SLA dữ liệu giả định | Khi nào hành động còn hợp lý? |
| --- | --- | --- | --- |
| **B** | Payment failure trong 7 ngày | Đến dưới **15 phút** qua backend domain | Hỗ trợ trong **24 giờ** sau lỗi, nếu chưa giải quyết |
| **A** | ≥3 listing views trong 7 ngày | Pipeline mỗi **24 giờ** | Hướng dẫn khi người dùng còn đang cân nhắc |
| **C** | Lapsed 28–55 ngày và từng lưu listing | Chấm nhóm **hàng tuần** | Liên hệ khi còn phù hợp tần suất sử dụng |
| **D** | Phần còn lại | Không có SLA mục đích chung | Không có hành động chung đủ rõ |

SLA và hành động ở đây là **minh họa giả định**. Nếu B chỉ được xử lý bằng batch hàng tuần, **dù rule gắn nhãn chính xác 100%, target cho hỗ trợ 24 giờ không khả thi**. Cần xử lý theo nguồn real-time/event-driven hoặc đổi mục đích can thiệp.

Điểm đo độ mới gồm **event occurred_at, ingested_at, processed_at và scoring_as_of**. Cần báo độ trễ trên percentile (ví dụ P95), không chỉ trung bình. Offline events, giờ cao điểm và outage có thể làm long tail tăng mạnh.

## 24. Quản trị dữ liệu, quyền riêng tư và nguy cơ phân biệt bất công

Việc **có khả năng liên hệ** không đồng nghĩa được phép dùng mọi thông tin để nhắm mục tiêu. Một chiến dịch phù hợp phải:

- Có **mục đích, cơ sở xử lý/quyền liên lạc và nguyên tắc consent** phù hợp thị trường, kênh và chính sách hiện hành.
- Tôn trọng opt-out, suppression list, contact caps và hạn chế tiếp thị.
- Không dùng biến nhạy cảm hoặc proxy rủi ro cao khi không có cơ sở phù hợp.
- Kiểm tra **coverage và hiệu quả theo các nhóm người dùng** để phát hiện loại trừ bất hợp lý do thiết bị, mạng, ngôn ngữ hay accessibility.
- Không làm lộ rằng một user từng gặp lỗi thanh toán trên thiết bị chung.
- Cho phép kiểm toán quyết định segment và version quy tắc, áp dụng tối thiểu hóa dữ liệu.
- Xem hậu quả ngoài KPI chính: khiếu nại, spam, fraud, hủy đơn, độ tin cậy và mất quyền liên lạc về lâu dài.

**Giá trị kỳ vọng dương không cho phép bỏ qua guardrails.** Một phân khúc chỉ “actionable” khi hành động có thể triển khai hợp lệ, an toàn và phù hợp trải nghiệm.

## 25. Cẩn trọng với mục tiêu thay thế và kết quả không mong muốn

Ví dụ:

- Tăng số người click CTA không chắc tăng booking confirmed.
- Tăng booking_started bằng cách tự mở checkout có thể làm tỷ lệ confirmed giảm.
- Gửi ưu đãi cho nhóm có ý định cao có thể **cannibalize** booking vốn sẽ xảy ra và tiêu tốn chi phí.
- Nhắm nhóm checkout lỗi có thể vô tình hướng người dùng tới bước nhập thông tin nhạy cảm không an toàn.
- Một chiến dịch reactivation có thể tăng hoạt động ngắn hạn nhưng tăng **opt-out** hoặc cancel sau đó.
- Cải thiện tỷ lệ trong nhóm được liên hệ nhưng làm mất trải nghiệm của người không được chọn (inventory constraints, service capacity).

Vì vậy nên có primary **confirmed user** (hoặc contribution net) và guardrails phù hợp. Nhãn segment “có thể hành động” cần được xem lại sau experiment: nếu người nhóm B nhận hỗ trợ nhưng không có uplift confirmed, phải kiểm tra giả định cơ chế, không đổi mục tiêu sau khi đọc kết quả để cứu chiến dịch.

## 26. Ngưỡng go/no-go nên tách điều kiện bắt buộc và lựa chọn ưu tiên

Một scorecard có ích hơn một “điểm tổng 82/100” không giải thích được:

| Nhóm điều kiện | Ví dụ kiểm tra | Vai trò |
| --- | --- | --- |
| **Bắt buộc: tính hợp lệ** | Consent/cơ sở liên hệ, privacy, an toàn, suppression | **Hard stop** nếu không đạt |
| **Bắt buộc: nhận diện** | Feature trước t0, đúng ID, source sufficient, rule reproducible | **Hard stop** nếu thiếu |
| **Bắt buộc: hành động** | Owner, kênh, SLA và hướng can thiệp rõ | **Hard stop** nếu không thể thực thi |
| **Bắt buộc: đo lường** | Outcome authoritative, assignment/holdout hoặc thiết kế đánh giá | Cần kế hoạch học và kiểm chứng |
| **Quy mô phục vụ** | Số contactable và trần công suất | Đánh giá khả thi vận hành |
| **Kinh tế kịch bản** | Net/contactable, break-even, sensitivity, fixed cost | Xếp mức ưu tiên thăm dò |
| **Chất lượng dự báo** | Precision/recall, drift, uncertainty | Kiểm tra cần cải thiện rule hay không |
| **Guardrails** | Complaint, opt-out, refund, lỗi, fairness | Ngưỡng dừng và an toàn |

Ví dụ **ngưỡng nội bộ giả định để thử nghiệm quy trình**: ≥500 người contactable, rule tính được trước t0, ít nhất một kênh hợp lệ, có owner và outcome theo dõi. Ba nhóm A/B/C vượt ngưỡng số lượng 500; D cũng vượt nhưng **thiếu một hành động chung và kinh tế âm trong kịch bản**. Các ngưỡng này không phải tiêu chuẩn phổ quát và không bảo đảm đủ power cho uplift.

**Nếu fail hard gate thì không nên “bù” bằng volume rất lớn.** Khi data nhận diện sai hoặc privacy không phù hợp, việc nhân với hàng chục nghìn người càng làm rủi ro lớn hơn.

## 27. Những dấu hiệu segment được tạo ra quá khớp dữ liệu

Đặc biệt khi dùng clustering/ML, cần phát hiện:

1. Tạo 30 cụm rồi chọn 2 cụm có conversion lịch sử cao nhất, sau đó báo kết quả **trên chính dữ liệu dùng để chọn**.
2. Dùng số lần mở email **sau t0** như feature để nhắm email **ở t0**.
3. Dùng booking_confirmed trong tương lai để gắn nhãn “khách sắp đặt thuê” rồi báo model dự báo tốt.
4. Đặt ngưỡng “≥3 listing views” chỉ vì với ngưỡng này ROI giả định nhìn đẹp nhất ở cùng cohort.
5. Không lưu feature version, scoring snapshot và rule priority nên không thể tái lập membership.
6. Một segment có vài chục user nhưng lại kết luận tác động lớn từ chênh 2–3 người.
7. Theo đuổi segment có lift tốt ở lịch sử nhưng thị trường/consent/availability đã đổi.

Khắc phục bằng **train/validation/test theo thời gian**, giữ holdout ngoài mẫu khi chọn rule, backtest nhiều snapshot, pre-specify causal experiment và đối soát membership với nguồn authoritative. **Model precision cao không tự chứng minh intervention uplift cao.**

## 28. Python — dựng bảng phân khúc và kiểm tra các tổng

Đoạn code dùng **pandas và NumPy**, tự chứa số liệu giả định ở mục 6 và 16; **chưa được thực thi khi biên soạn tài liệu**. Các tên trường gắn rõ grain và đơn vị, tránh nhầm percentage với pp hay đồng với nghìn đồng.

~~~python
import numpy as np
import pandas as pd

segments = pd.DataFrame({
    "segment": ["A", "B", "C", "D"],
    "members": [3000, 1200, 2400, 5400],
    "contactable": [2400, 900, 1680, 2700],
    "baseline_rate": [0.08, 0.20, 0.03, 0.10],
    "uplift_pp": [2.0, 5.0, 1.5, 0.3],
    "cost_per_contact_vnd": [3000, 4000, 2500, 3000],
})
margin_per_incremental_user_vnd = 250000

assert segments["segment"].is_unique
assert len(segments) == 4
assert (segments["contactable"] <= segments["members"]).all()
assert (segments["members"] > 0).all()
assert segments["members"].sum() == 12000
assert segments["contactable"].sum() == 7680

segments["share_of_universe"] = (
    segments["members"] / segments["members"].sum()
)
segments["contact_rate"] = (
    segments["contactable"] / segments["members"]
)
segments["uplift_abs"] = segments["uplift_pp"] / 100
segments["expected_new_rate"] = (
    segments["baseline_rate"] + segments["uplift_abs"]
)
assert segments["expected_new_rate"].between(0, 1).all()

assert np.allclose(
    segments["share_of_universe"], [.25, .10, .20, .45]
)
assert np.allclose(
    segments["contact_rate"], [.80, .75, .70, .50]
)
assert np.isclose(
    segments["contactable"].sum()
    / segments["members"].sum(), .64
)
print(segments)
~~~

Trong production, **không tự coi bảng tổng hợp là chân lý**. Phải đối chiếu số users unique theo segment với membership snapshots, số assigned và reachability flags tại t0. Bảng demo đã giả định nhóm loại trừ nhau và nguồn đầy đủ.

## 29. Python — tính tăng confirmed, contribution, biến phí và điểm hòa vốn

Code tiếp nối DataFrame **segments** của mục 28:

~~~python
import numpy as np
import pandas as pd

c = segments["contactable"]
delta = segments["uplift_abs"]
m = margin_per_incremental_user_vnd
k = segments["cost_per_contact_vnd"]

segments["expected_incremental_confirmed"] = c * delta
segments["gross_contribution_vnd"] = (
    segments["expected_incremental_confirmed"] * m
)
segments["variable_cost_vnd"] = c * k
segments["net_variable_vnd"] = (
    segments["gross_contribution_vnd"]
    - segments["variable_cost_vnd"]
)
segments["net_per_contact_vnd"] = (
    delta*m - k
)
segments["break_even_uplift_pp"] = 100*k/m

assert np.allclose(
    segments["expected_incremental_confirmed"],
    [48, 45, 25.2, 8.1]
)
assert np.allclose(
    segments["gross_contribution_vnd"],
    [12000000, 11250000, 6300000, 2025000]
)
assert np.allclose(
    segments["variable_cost_vnd"],
    [7200000, 3600000, 4200000, 8100000]
)
assert np.allclose(
    segments["net_variable_vnd"],
    [4800000, 7650000, 2100000, -6075000]
)
assert np.allclose(
    segments["net_per_contact_vnd"],
    [2000, 8500, 1250, -2250]
)
assert np.allclose(
    segments["break_even_uplift_pp"],
    [1.2, 1.6, 1.0, 1.2]
)
assert np.isclose(
    segments["expected_incremental_confirmed"].sum(), 126.3
)
assert np.isclose(
    segments["net_variable_vnd"].sum(), 8475000
)

positive = segments.loc[
    segments["net_per_contact_vnd"] > 0
]
assert set(positive["segment"]) == {"A", "B", "C"}
assert positive["contactable"].sum() == 4980
assert np.isclose(
    positive["expected_incremental_confirmed"].sum(),
    118.2
)
assert np.isclose(
    positive["net_variable_vnd"].sum(), 14550000
)
print(segments[[
    "segment", "contactable", "expected_incremental_confirmed",
    "gross_contribution_vnd", "variable_cost_vnd",
    "net_variable_vnd", "net_per_contact_vnd",
    "break_even_uplift_pp",
]])
~~~

Trong một mô hình thực tế, nên có thêm **chi phí cố định**, chi phí hệ thống, ưu đãi, kênh support, hủy/hoàn tiền và phản ứng người dùng. Các assert chứng minh **số học của kịch bản**, không chứng minh uplift thực.

## 30. Python — phân bổ công suất 3.000 lượt không ép chọn nhóm âm

Trong mô hình mỗi lượt phục vụ tương đương một đơn vị công suất, net value/contactable không đổi khi phân bổ thêm lượt cho cùng nhóm. Vì vậy việc sắp theo **giá trị biên dương giảm dần** là tối ưu cho mô hình đơn giản này.

~~~python
import numpy as np
import pandas as pd

capacity = 3000
left = capacity
allocation_rows = []

ranked = segments.sort_values(
    ["net_per_contact_vnd", "segment"],
    ascending=[False, True]
)
for _, row in ranked.iterrows():
    # Không lấp chỗ trống bằng mục tiêu có net biên âm.
    chosen = 0
    if left > 0 and row["net_per_contact_vnd"] > 0:
        chosen = min(int(row["contactable"]), left)
    allocation_rows.append({
        "segment": row["segment"],
        "chosen_users": chosen,
        "expected_additional_confirmed": (
            chosen * row["uplift_abs"]
        ),
        "expected_net_vnd": (
            chosen * row["net_per_contact_vnd"]
        ),
    })
    left -= chosen

allocation = pd.DataFrame(
    allocation_rows
).set_index("segment")
assert allocation.loc["B", "chosen_users"] == 900
assert allocation.loc["A", "chosen_users"] == 2100
assert allocation.loc["C", "chosen_users"] == 0
assert allocation.loc["D", "chosen_users"] == 0
assert allocation["chosen_users"].sum() == 3000
assert np.isclose(
    allocation["expected_additional_confirmed"].sum(),
    87
)
assert np.isclose(
    allocation["expected_net_vnd"].sum(),
    11850000
)
print(allocation)
print("Unused capacity:", left)
~~~

**Giới hạn:** nếu mỗi nhóm tốn số phút support khác nhau, có ràng buộc ngân sách, nhiều phương thức tiếp cận, giới hạn công bằng hoặc hiệu ứng giảm khi tăng volume, đây trở thành **bài toán tối ưu có ràng buộc**. Không dùng thuật toán tham lam trên per-user net ở trên khi các điều kiện này không còn đúng.

## 31. Python — kiểm tra precision/recall của một rule

Mẫu audit 200 trường hợp ở mục 9 là **tình huống kiểm tra độc lập**, không gộp với số liệu kinh tế 12.000 users.

~~~python
import numpy as np

TP = 64
FP = 16
FN = 24
TN = 96
N = TP + FP + FN + TN
assert N == 200

precision = TP / (TP + FP)
recall = TP / (TP + FN)
specificity = TN / (TN + FP)
accuracy = (TP + TN) / N
fpr = FP / (FP + TN)
fnr = FN / (FN + TP)

assert np.isclose(precision, .80)
assert np.isclose(recall, 64/88)
assert np.isclose(specificity, 96/112)
assert np.isclose(accuracy, .80)
assert np.isclose(fpr, 16/112)
assert np.isclose(fnr, 24/88)

print({
    "precision": precision,
    "recall": recall,
    "specificity": specificity,
    "accuracy": accuracy,
    "false_positive_rate": fpr,
    "false_negative_rate": fnr,
})
~~~

Nếu audit cố ý lấy 100 trường hợp hệ thống dự đoán positive và 100 negative, tỷ lệ thực của positive/negative trong mẫu **không đại diện** quần thể thật. Phải dùng trọng số theo thiết kế khi tính metric phụ thuộc prevalence. Không sử dụng bảng 64/16/24/96 này để tuyên bố accuracy thật của mọi nhóm A/B/C.

## 32. SQL — gán segment từ thông tin trước t0, giữ UNKNOWN riêng

Ví dụ PostgreSQL-style cho warehouse đã có các bảng:

- **eligible_user_snapshot**: một dòng trên canonical_user_id và snapshot_at, có is_eligible, feature_ready, contactable_asof. Đây là snapshot **trước treatment**.
- **validated_activity_events**: đã dedup theo producer+event_id, timestamp occurred_at là timestamptz chuẩn, có event_name và nguồn booking_confirmed authoritative từ backend domain.
- Cửa sổ lookback tối đa **90 ngày**; mọi event dùng làm feature có occurred_at **trước t0**.

Nếu thiếu feature hoặc pipeline chưa COMPLETE, **UNKNOWN không được trộn vào D**. Đoạn SQL minh họa cách tạo taxonomy; nó **không tự tạo ra chính xác bảng 12.000** trừ khi dữ liệu nguồn thực sự có phân bố giả định.

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-10-01 00:00:00+07'
        AS t0
),
eligible AS (
    SELECT
        u.canonical_user_id AS user_id,
        u.feature_ready,
        u.contactable_asof
    FROM eligible_user_snapshot AS u
    CROSS JOIN params AS p
    WHERE u.snapshot_at = p.t0
      AND u.is_eligible = TRUE
),
features AS (
    SELECT
        u.user_id,
        u.feature_ready,
        u.contactable_asof,
        MAX(e.occurred_at) FILTER (
            WHERE e.event_name = 'payment_failed'
              AND e.occurred_at >= p.t0 - INTERVAL '7 days'
        ) AS last_payment_failed_7d,
        MAX(e.occurred_at) FILTER (
            WHERE e.event_name = 'booking_confirmed'
        ) AS last_booking_confirmed_90d,
        COUNT(e.event_id) FILTER (
            WHERE e.event_name = 'listing_viewed'
              AND e.occurred_at >= p.t0 - INTERVAL '7 days'
        ) AS listing_views_7d,
        COUNT(e.event_id) FILTER (
            WHERE e.event_name = 'booking_started'
              AND e.occurred_at >= p.t0 - INTERVAL '7 days'
        ) AS booking_starts_7d,
        MAX(e.occurred_at) FILTER (
            WHERE e.event_name IN (
                'search_completed',
                'listing_saved',
                'booking_request_accepted'
            )
        ) AS last_value_event_90d,
        COUNT(e.event_id) FILTER (
            WHERE e.event_name = 'listing_saved'
        ) AS saved_events_90d
    FROM eligible AS u
    CROSS JOIN params AS p
    LEFT JOIN validated_activity_events AS e
      ON e.canonical_user_id = u.user_id
     AND e.occurred_at >= p.t0 - INTERVAL '90 days'
     AND e.occurred_at < p.t0
    GROUP BY
        u.user_id, u.feature_ready, u.contactable_asof
),
labeled AS (
    SELECT
        f.user_id,
        f.contactable_asof,
        CASE
            WHEN f.feature_ready IS DISTINCT FROM TRUE
              THEN 'UNKNOWN'
            WHEN f.last_payment_failed_7d IS NOT NULL
             AND (
                f.last_booking_confirmed_90d IS NULL
                OR f.last_booking_confirmed_90d
                   < f.last_payment_failed_7d
             )
              THEN 'B'
            WHEN f.listing_views_7d >= 3
             AND f.booking_starts_7d = 0
              THEN 'A'
            WHEN f.last_value_event_90d IS NOT NULL
             AND f.last_value_event_90d
                 < (SELECT t0 FROM params)
                    - INTERVAL '28 days'
             AND f.last_value_event_90d
                 >= (SELECT t0 FROM params)
                    - INTERVAL '56 days'
             AND f.saved_events_90d >= 1
              THEN 'C'
            ELSE 'D'
        END AS segment
    FROM features AS f
)
SELECT
    segment,
    COUNT(*) AS n_members,
    COUNT(*) FILTER (
        WHERE contactable_asof IS TRUE
    ) AS n_contactable,
    COUNT(*) FILTER (
        WHERE contactable_asof IS TRUE
    )::numeric / NULLIF(COUNT(*), 0)
        AS contactability
FROM labeled
GROUP BY segment
ORDER BY segment;
~~~

**Các kiểm tra trước khi tin query:**

1. Khóa user_snapshot phải **unique** theo canonical_user_id và snapshot_at; nếu có hai dòng mỗi user, JOIN có thể nhân events.
2. valid_event phải khử retry từ nguồn và xác thực **booking_confirmed** bằng domain state.
3. Cần source completeness cho **cửa sổ 90 ngày** và từng event stream. Nếu thiếu, phải đặt feature_ready false/UNKNOWN; không coi thiếu event là không có hành vi.
4. Thứ tự CASE bảo đảm B trước A trước C; các cờ hành vi nguồn có thể chồng lấn nhưng segment cuối chỉ có một nhãn/user.
5. Ranh giới **28 ngày** của C là chính xác trong query: last_value_event trước t0−28d, từ t0−56d trở về sau. Mốc đúng t0−28d thuộc cửa sổ 28 ngày gần nhất nên **không** vào C; nhãn “vắng 28–55 ngày” là cách nói ngắn, contract timestamp mới là chuẩn.
6. Nếu muốn B chỉ dành cho lỗi **chưa có booking confirmed khắc phục**, việc so latest-confirmed và latest-failed là một rule đơn giản; luồng đa booking cần join **booking_id/payment attempt** để tránh ghép lỗi đơn này với confirmation của đơn khác.
7. SQL chỉ xây taxonomy, **chưa** triển khai chiến dịch hoặc ước lượng causal uplift.
8. Nên có output **UNKNOWN** trên báo cáo tổng; chỉ target segment đã đủ dữ liệu, không ép UNKNOWN vào nhóm D.

## 33. R base — đối chiếu sizing và capacity theo số tổng hợp

Code R không cần package ngoài, dùng độc lập bộ tổng hợp 12.000 user giả định:

~~~r
seg <- data.frame(
  segment = c("A", "B", "C", "D"),
  members = c(3000, 1200, 2400, 5400),
  contactable = c(2400, 900, 1680, 2700),
  baseline = c(.08, .20, .03, .10),
  uplift_pp = c(2.0, 5.0, 1.5, .3),
  cost = c(3000, 4000, 2500, 3000)
)
m <- 250000
seg$share <- seg$members / sum(seg$members)
seg$contact_rate <- seg$contactable / seg$members
seg$uplift <- seg$uplift_pp / 100
seg$incremental_confirmed <- seg$contactable * seg$uplift
seg$gross <- seg$incremental_confirmed * m
seg$variable_cost <- seg$contactable * seg$cost
seg$net <- seg$gross - seg$variable_cost
seg$net_per_contact <- seg$uplift * m - seg$cost
seg$break_even_pp <- 100 * seg$cost / m

stopifnot(
  sum(seg$members) == 12000,
  sum(seg$contactable) == 7680,
  isTRUE(all.equal(
    unname(seg$incremental_confirmed),
    c(48, 45, 25.2, 8.1)
  )),
  isTRUE(all.equal(
    unname(seg$net),
    c(4800000, 7650000, 2100000, -6075000)
  )),
  isTRUE(all.equal(sum(seg$net), 8475000))
)

ranked <- seg[order(-seg$net_per_contact), ]
left <- 3000
ranked$chosen <- 0
for (i in seq_len(nrow(ranked))) {
  if (left > 0 && ranked$net_per_contact[i] > 0) {
    ranked$chosen[i] <- min(
      ranked$contactable[i], left
    )
    left <- left - ranked$chosen[i]
  }
}
expected_gain <- sum(ranked$chosen * ranked$uplift)
net_allocated <- sum(
  ranked$chosen * ranked$net_per_contact
)
stopifnot(
  sum(ranked$chosen) == 3000,
  ranked$chosen[ranked$segment == "B"] == 900,
  ranked$chosen[ranked$segment == "A"] == 2100,
  isTRUE(all.equal(expected_gain, 87)),
  isTRUE(all.equal(net_allocated, 11850000))
)
print(seg)
print(ranked)
~~~

Kết quả Python và R khớp chỉ chứng minh **công thức trên số giả định nhất quán**. Cả hai ngôn ngữ không tự biết uplift thật, chi phí thực hay tính hợp lệ của data pipeline nếu không có nguồn/kiểm định ngoài.

## 34. Độ nhạy của cơ hội: giảm uplift là kết luận có đổi không?

Mô hình cơ sở ở nhóm B dùng **900 contactable**, margin 250.000 VNĐ/confirmed tăng thêm, cost 4.000 VNĐ/contactable. Giữ các giả định khác:

| Kịch bản B | Uplift tuyệt đối | Confirmed thêm kỳ vọng | Gross contribution | Cost | **Net variable value** |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Thấp** | **+1 đpt** | **9** | **2.250.000** | **3.600.000** | **−1.350.000** |
| **Vừa** | **+2 đpt** | **18** | **4.500.000** | **3.600.000** | **900.000** |
| **Cơ sở** | **+5 đpt** | **45** | **11.250.000** | **3.600.000** | **7.650.000** |
| **Cao** | **+8 đpt** | **72** | **18.000.000** | **3.600.000** | **14.400.000** |

**Cột này không phải CI 95%**; chỉ là kết quả của bốn giả định uplift khác nhau. Để định lượng xác suất net value dương, cần ước lượng **phân phối tác động** từ dữ liệu thực/experiment, kết hợp uncertainty của cost và margin nếu cần.

Một kế hoạch tốt nên hỏi cả:

- Uplift tối thiểu cần có để hòa vốn biến phí là **+1,6 đpt**, liệu pilot có khả năng phân biệt hiệu ứng dưới/ trên ngưỡng đó không?
- Có nguy cơ cost/contactable tăng mạnh do nhiều lần gửi, gọi lại hoặc support time không?
- Margin thực có khác theo phân khúc và confirmed user mới không?
- Tỷ lệ contactable có ổn định hay consent hết hạn?
- Tăng liên hệ có làm opt-out, complaint hoặc refund tăng vượt ngưỡng?
- Người nhóm B chỉ gặp lỗi kỹ thuật hay còn nhiều trường hợp tự quyết định không đặt thuê?

Nếu một dự báo chỉ dương ở kịch bản rất cao, cần xem nó là **ý tưởng cần học thêm**, không phải cam kết kết quả.

## 35. Một pipeline phân khúc có thể kiểm toán phải lưu những gì?

Tối thiểu cần quản lý:

| Trường/nhật ký | Ví dụ ý nghĩa |
| --- | --- |
| **segment_rule_version** | Rule B/A/C/D áp dụng trong snapshot này |
| **canonical_user_id** | Khóa nhận diện đúng người dùng |
| **scoring_as_of** | t0, thời điểm feature được chốt |
| **event_source_version** | Phiên bản schema và semantic events |
| **source_watermark** | Tới đâu dữ liệu đủ để tính 7/28/56/90-day lookback |
| **feature_ready** | True/False/Unknown; không đánh đồng missing với 0 |
| **segment_label** | B, A, C, D hoặc UNKNOWN, theo rule priority |
| **contactable_at_t0** | Quyền liên hệ hợp lệ và đường tiếp cận trước assignment |
| **eligibility_reason** | Vì sao người được chọn hoặc bị loại |
| **intervention_policy_id** | Hành động, owner, kênh, suppression, frequency cap |
| **experiment_assignment** | Nhánh can thiệp/holdout, randomization unit |
| **delivery / service logs** | Diagnostic của bước thực thi, không thay mẫu số ITT |
| **outcome_window_end** | Tới khi nào mới đủ 14 ngày và source COMPLETE |
| **domain_booking_fact** | Confirmed thực, refund/cancel nếu có |
| **guardrails** | Complaint, spam, opt-out, lỗi, fairness, cost |

**Tách rule timestamp và action timestamp.** Người thuộc B lúc 08:00 có thể đã đặt thành công lúc 08:10, trước khi tác vụ CRM gửi lúc 09:00. Nếu hành động không có bước recheck trạng thái, hệ thống có thể gửi hướng dẫn “booking chưa thành công” gây phiền; rule phải có **suppression/revalidation gần lúc gửi**.

Vì vậy, tính nhận diện gồm hai bài test: **segment đúng tại t0** và **decision vẫn hợp lệ khi hành động thực tế xảy ra**. Không nên gọi là “identifiable” nếu dữ liệu quá trễ để tránh false positives vận hành.

## 36. Bài tập thực hành độc lập: chọn nhóm khi chỉ có 1.000 lượt hỗ trợ

Một sản phẩm khác có **5.000 canonical users** đủ dữ liệu và được chia thành bốn nhóm loại trừ nhau theo rule trước t0. Đây là bộ **riêng**, không cộng số với ví dụ 12.000 users hay audit 200 trường hợp.

Thời điểm t0 giả định **01/11/2026**, mọi người có cùng cửa sổ outcome 14 ngày và source đủ. Can thiệp qua kênh hợp lệ cho **contactable users**, chi phí tính theo **mỗi contactable được phân bổ**, và margin giả định là **200.000 VNĐ trên mỗi confirmed user tăng thêm**. Baseline, uplift và chi phí bên dưới đều là **kịch bản giả định**, chưa có bằng chứng A/B.

| Nhóm | Mô tả | Members | Contactable | Baseline confirmed 14d | Uplift tuyệt đối | Cost/contactable |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **E1** | Có ý định quay lại nhưng cần hướng dẫn | **1.500** | **1.050** | **5%** | **+2 đpt** | **2.000 VNĐ** |
| **E2** | Gặp lỗi thanh toán chưa giải quyết | **500** | **400** | **18%** | **+4 đpt** | **3.500 VNĐ** |
| **E3** | Vắng hoạt động lâu, chưa rõ nhu cầu | **1.000** | **600** | **2%** | **+0,5 đpt** | **1.500 VNĐ** |
| **E4** | Người còn lại | **2.000** | **800** | **7%** | **+1 đpt** | **2.500 VNĐ** |

Giả định mỗi lượt hỗ trợ sử dụng **một đơn vị công suất**, tất cả người trong cùng nhóm có net value biên như nhau, tối đa **1.000 lượt** trong một cohort, các nhóm không gây tương tác với nhau và không có fixed cost trong bài tính.

**Bài toán:**

1. Tính tỷ trọng members và contactability của bốn nhóm, số contactable toàn cohort.
2. Tính **confirmed users tăng thêm kỳ vọng**, gross contribution, variable cost và net variable value cho từng nhóm nếu nhắm hết contactable.
3. Xếp nhóm theo **net variable value/contactable**, không theo số members.
4. Tính uplift tối thiểu để hòa vốn **biến phí** ở mỗi nhóm.
5. Nếu chỉ được nhắm các nhóm net biên dương, tổng số người được phân bổ và net variable value là bao nhiêu?
6. Với công suất **1.000**, chọn bao nhiêu người từ mỗi nhóm để tối đa net variable value theo giả định công suất bằng nhau?
7. Tính incremental confirmed, gross, variable cost, net variable value của phương án công suất 1.000.
8. Nếu nhóm E2 có **500 members** nhưng chỉ **400 contactable**, có được nhân uplift +4 đpt với 500 khi tính hiệu quả kênh này không? Vì sao?
9. Một audit rule riêng lấy 100 trường hợp có **TP=35, FP=15, FN=10, TN=40**. Tính precision, recall, accuracy và giải thích khi nào sai nhãn có thể làm hại business.
10. Giả sử nguồn dữ liệu hoạt động ngừng cập nhật trong ba ngày trước t0, nhưng hệ thống vẫn phân loại người vắng hoạt động vào E3. Nêu cách xử lý đúng với UNKNOWN và quality gate.
11. Đề xuất một thiết kế đo **incremental confirmed users** giữa action và holdout; giải thích vì sao không so riêng những người đã mở thông điệp.
12. Viết đoạn khuyến nghị ba đến năm câu: chọn nhóm nào, ưu tiên gì, số nào mới là kịch bản, còn điều gì phải chứng minh.

Hãy tính độc lập trước khi đọc đáp án. **Một nhóm lớn hơn không tự có ROI tốt hơn** và một kết quả phép nhân đúng không thay thế quality check hoặc experiment.

## 37. Tự đối chiếu bài tập

### 37.1. Quy mô và contactability

| Nhóm | Members | Tỷ trọng của 5.000 | Contactable | Contactability |
| --- | ---: | ---: | ---: | ---: |
| **E1** | 1.500 | **30%** | 1.050 | **70%** |
| **E2** | 500 | **10%** | 400 | **80%** |
| **E3** | 1.000 | **20%** | 600 | **60%** |
| **E4** | 2.000 | **40%** | 800 | **40%** |
| **Tổng** | **5.000** | **100%** | **2.850** | **57%** |

Kiểm tra \(1.050+400+600+800=2.850\) và \(2.850/5.000=57\%\).

### 37.2. Kịch bản giá trị nếu nhắm toàn contactable

Với \(m=200.000\) VNĐ và uplift ở dạng xác suất tuyệt đối:

\[
\mathrm{AdditionalConfirmed}=c_s\delta_s,
\quad
\mathrm{NetVariable}=c_s(\delta_s\times200.000-k_s).
\]

| Nhóm | Incremental confirmed kỳ vọng | Gross contribution (VNĐ) | Variable cost (VNĐ) | **Net variable (VNĐ)** | **Net/contactable** |
| --- | ---: | ---: | ---: | ---: | ---: |
| **E1** | **21** | **4.200.000** | **2.100.000** | **2.100.000** | **2.000** |
| **E2** | **16** | **3.200.000** | **1.400.000** | **1.800.000** | **4.500** |
| **E3** | **3** | **600.000** | **900.000** | **−300.000** | **−500** |
| **E4** | **8** | **1.600.000** | **2.000.000** | **−400.000** | **−500** |
| **Tổng** | **48** | **9.600.000** | **6.400.000** | **3.200.000** | — |

### 37.3. Thứ tự giá trị biên

Theo net/contactable giả định: **E2 (+4.500 VNĐ)** → **E1 (+2.000 VNĐ)** → **E3 và E4 (đều −500 VNĐ, không nhắm)**.

Số members lớn nhất là E4 **2.000**, nhưng giả định net âm. Không xếp E4 đầu chỉ vì đông người.

### 37.4. Điểm hòa vốn biến phí

\[
\delta_{\mathrm{BE}}=\frac{k}{200.000}.
\]

| Nhóm | \(k\) | **Uplift hòa vốn** | Uplift giả định |
| --- | ---: | ---: | ---: |
| **E1** | 2.000 | **1,00 đpt** | +2,00 đpt |
| **E2** | 3.500 | **1,75 đpt** | +4,00 đpt |
| **E3** | 1.500 | **0,75 đpt** | +0,50 đpt |
| **E4** | 2.500 | **1,25 đpt** | +1,00 đpt |

Nhóm E3/E4 **không qua hòa vốn biến phí** ở uplift đã giả định, nhưng đây không phải kết luận thực nghiệm hai nhóm ấy không thể hưởng lợi từ bất cứ can thiệp nào.

### 37.5. Nếu chỉ nhắm nhóm có net biên dương

Chọn hết **E1+E2**, tổng contactable:

\[
1.050+400=\boxed{1.450}.
\]

Incremental confirmed kỳ vọng:

\[
21+16=\boxed{37}.
\]

Gross contribution **7.400.000 VNĐ**, variable cost **3.500.000 VNĐ**, net variable value:

\[
\boxed{3.900.000\ \mathrm{VNĐ}}.
\]

### 37.6. Phân bổ công suất 1.000

Vì các lượt chiếm công suất như nhau, ưu tiên toàn bộ **400 E2**, sau đó **600 E1**. Không chọn E3/E4.

\[
400+600=\boxed{1.000}.
\]

### 37.7. Kết quả của phương án công suất

\[
\mathrm{AdditionalConfirmed}
=400\times0{,}04+600\times0{,}02
=16+12=\boxed{28}.
\]

\[
\mathrm{GrossContribution}
=28\times200.000
=\boxed{5.600.000\ \mathrm{VNĐ}}.
\]

\[
\mathrm{VariableCost}
=400\times3.500+600\times2.000
=\boxed{2.600.000\ \mathrm{VNĐ}}.
\]

\[
\boxed{\mathrm{NetVariableValue}=3.000.000\ \mathrm{VNĐ}}.
\]

Con số **3 triệu VNĐ** là **kịch bản giá trị biến đổi**, chưa trừ fixed costs và chưa có uncertainty của causal uplift.

### 37.8. Members không bằng contactable

**Không** dùng 500 members của E2 khi forecast tác động của **kênh chỉ phục vụ 400 contactable**. Đúng denominator theo giả định là 400 assigned contactable, tức 400×4%=**16** confirmed thêm kỳ vọng. Nếu có backend fix áp dụng cả 500, đó là can thiệp/estimand mới.

### 37.9. Audit precision/recall

Tổng 35+15+10+40=100:

\[
\mathrm{Precision}=\frac{35}{35+15}
=\boxed{70\%}.
\]

\[
\mathrm{Recall}=\frac{35}{35+10}
\approx\boxed{77{,}78\%}.
\]

\[
\mathrm{Accuracy}=\frac{35+40}{100}
=\boxed{75\%}.
\]

Sai nhãn FP gửi can thiệp tới người không đúng mục tiêu, tốn tiền và có thể làm phiền; FN bỏ sót người thật sự cần hỗ trợ. Audit đại diện hay không và chất lượng nhãn kiểm toán phải được đánh giá trước khi suy cho cả population.

### 37.10. Source INCOMPLETE và UNKNOWN

Nếu ba ngày trước t0 chưa đủ sự kiện, không thể kết luận user không hoạt động nên thuộc E3. Đánh dấu **UNKNOWN/INCOMPLETE**, báo số bị ảnh hưởng và giữ họ khỏi target phụ thuộc tín hiệu thiếu; điều tra, chờ watermark/backfill hoặc áp dụng fallback được thiết kế rõ. Không tự đẩy missing vào “dormant” hoặc “other”.

### 37.11. Thử nghiệm causal

Khóa E2/E1 membership, contactability và eligibility trước t0, randomize user-level cho action/holdout, giữ assignment, đo **confirmed users trong 14 ngày** trên toàn assigned của mỗi nhánh, kèm CI và guardrails. Delivery/open là **biến sau assignment**, không được lọc những người đã opened rồi tuyên bố treatment effect.

Nếu có nhiều nhóm và muốn so hiệu ứng khác nhau, phải pre-specify segment interaction, không chỉ xem uplift lịch sử rồi chọn nhóm có số đẹp.

### 37.12. Khuyến nghị mẫu

> “Theo mô hình giả định của cohort 5.000 người, E2 có giá trị biến đổi biên cao nhất với **4.500 VNĐ/contactable**, sau đó đến E1 với **2.000 VNĐ/contactable**; E3/E4 đang âm ở các giả định uplift hiện tại. Với công suất 1.000 lượt, có thể thử phương án **400 người E2 và 600 người E1**, dự kiến **28 confirmed users tăng thêm** và **3 triệu VNĐ net variable value trước fixed costs**. Đây là phép sizing chứ **chưa phải uplift nhân quả**; cần audit rule/contact consent, randomize/holdout, kiểm tra booking confirmed và guardrails trước khi mở rộng.”

## 38. Mẫu decision memo cho bảng 12.000 người

| Mục | Nội dung nên báo |
| --- | --- |
| **Câu hỏi** | Nên dùng công suất liên hệ/hỗ trợ hạn chế cho nhóm nào để tăng confirmed users? |
| **Population** | 12.000 canonical users đủ dữ liệu tại 01/10/2026 |
| **Taxonomy** | B ưu tiên, rồi A, C, D; loại trừ nhau |
| **Quy mô** | A3.000/B1.200/C2.400/D5.400; contactable 7.680 |
| **Khả năng nhận diện** | Rule trước t0, source QA, canonical ID, watermark, unknown gate |
| **Cơ chế can thiệp** | B hỗ trợ lỗi checkout; A làm rõ quy trình; C tái gợi ý listing; D chưa có một hành động thống nhất |
| **Model values** | Net variable A 4,80m/B 7,65m/C 2,10m/D −6,075m VNĐ |
| **Capacity 3.000** | B900 + A2.100 → 87 confirmed thêm kỳ vọng |
| **Net model at capacity** | 11,85m VNĐ, không gồm fixed costs |
| **Mức độ bằng chứng** | Uplift +2/+5/+1,5/+0,3 đpt là giả định; chưa là A/B effect |
| **Rủi ro** | Sai nhãn, contact permission, lỗi không addressable, complaint, cannibalization |
| **Bước tiếp** | Chốt quality gates, vận hành pilot an toàn, A/B ITT và review guardrails |

Một kết luận phù hợp:

> “Trong cohort giả định có 12.000 người, nhóm D đông nhất nhưng thiếu mục tiêu can thiệp thống nhất và có net variable âm theo các giả định hiện có. Nhóm B có net/contactable kỳ vọng cao nhất; khi công suất 3.000 lượt và mỗi người dùng một đơn vị, phương án ưu tiên là **900 người B và 2.100 người A**, với **87 confirmed users thêm kỳ vọng** và **11,85 triệu VNĐ giá trị biến đổi sau chi phí**. Các số này phụ thuộc mạnh vào uplift, source quality, consent và độ trễ xử lý; cần đánh giá bằng holdout/experiment trước khi coi là cơ sở rollout.”

**Không được viết “nhóm B chắc chắn sinh lời 7,65 triệu”** nếu chưa biết độ chính xác nhãn, tỷ lệ addressable, effect size và chi phí thực. Kết luận nên nói rõ mức độ bằng chứng thay vì biến bảng scenario thành cam kết.

## 39. Những sai lầm thường gặp khi đánh giá phân khúc

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| **Nhóm đông nhất là nhóm tốt nhất** | Nhắm target không có nhu cầu chung | Kiểm tra addressability, uplift, cost và guardrails |
| **Có cluster nghĩa là có hành động** | Phân nhóm đẹp nhưng vô dụng | Xác định action, channel, owner, outcome |
| **Đếm events thành người** | Nhiều event/user làm tăng quy mô giả | Canonical user ID và distinct |
| **Cộng các segment tag chồng lấn** | Tổng vượt eligible cohort | Rule priority hoặc báo overlap rõ |
| **Không phân biệt UNKNOWN với D** | Thiếu log bị hiểu là hành vi bình thường | Data completeness gate và nhãn unknown |
| **Dùng tín hiệu sau t0 để nhắm ở t0** | Leakage không thể triển khai | Feature snapshot chỉ trước quyết định |
| **Đếm contactable bằng members** | Overstate target pool | Áp consent, kênh và suppression tại t0 |
| **Delivered là denominator ITT** | Post-treatment selection | Assignment denominator gốc |
| **Precision 80% là đạt cho mọi ngành** | False positives có thể gây hại | Ngưỡng theo chi phí/risk thực |
| **Đọc precision từ sample không đại diện** | Ước lượng sai toàn quần thể | Thiết kế audit và weighting phù hợp |
| **False negative không quan trọng** | Bỏ sót người gặp lỗi thật | Báo recall và cost-of-miss |
| **Rule chạy được SQL là kịp thời** | Action tới khi user đã rời segment | SLA feature và recheck trước gửi |
| **Không có event nghĩa là không hoạt động** | Outage bị gắn nhãn dormant | Watermark, completeness, backfill |
| **Ghép guest và logged-in không chính xác** | Một người thành hai hoặc nhiều người thành một | Identity version và quality checks |
| **Booking UI success = confirmed** | Outcome giả | Domain state authoritative |
| **Propensity cao nghĩa là uplift cao** | Target người tự mua được | Randomized uplift và causal estimand |
| **Relative % và điểm phần trăm giống nhau** | Dự báo sai hiệu ứng | Ghi uplift abs pp/relative rõ |
| **Lấy 1.200 thành viên B × uplift trên 900 contactable** | Sai denominator can thiệp | Match estimand với target population |
| **Tối ưu bằng gross value trước cost** | Chiến dịch lỗ khi triển khai | Net variable, fixed cost, guardrails |
| **Gọi net variable value là net profit** | Bỏ sót chi phí và rủi ro | Ghi đúng phạm vi kinh tế |
| **Buộc lấp hết công suất bằng target net âm** | Mất giá trị | Cho phép công suất dư |
| **Sort theo net/contact khi số phút khác nhau** | Không tối ưu nguồn lực thực | Value per constrained unit hoặc tối ưu có ràng buộc |
| **Dùng ước lượng scenario như hiệu ứng đã kiểm chứng** | Quyết định dựa số giả định | Holdout/A/B, CI và sensitivity |
| **Pilot có 900 người chắc đủ power** | Đọc noise là hiệu ứng | Thiết kế power/MDE trước test |
| **Chọn nhóm sau khi thấy p-value nhỏ** | Winner's curse và multiplicity | Pre-specify hoặc test ngoài mẫu |
| **Phân khúc theo phản ứng sau treatment** | Selection/collider bias | Chỉ đo effect heterogeneity theo baseline |
| **Chỉ báo uplift mà không có opt-out** | Tối ưu gây phiền/phân biệt | Guardrails và stop criteria |
| **Ngoại suy một tháng sang năm** | Bỏ qua cadence và drift | Multi-period validation, capacity, saturation |

## 40. Quy trình từ phát hiện nhóm tới hành động có kiểm chứng

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh và outcome cuối"] --> B["Chốt universe, grain, t0 và eligibility"]
    B --> C["Chuẩn hóa event, ID, feature time và completeness"]
    C --> D["Áp rule priority hoặc clustering rồi gắn nhãn"]
    D --> E["Đối soát partition, UNKNOWN và segment size"]
    E --> F["Audit precision/recall, freshness và drift"]
    F --> G{"Có nhận diện đúng, kịp và hợp lệ?"}
    G -->|"Không"| H["Sửa nguồn, rule hoặc chặn targeting"]
    H --> C
    G -->|"Có"| I["Đo contactability và addressable mechanism"]
    I --> J["Đặt intervention, owner, SLA và guardrails"]
    J --> K{"Có hành động an toàn, khả thi?"}
    K -->|"Không"| L["Giữ nhóm nghiên cứu; không gửi mặc định"]
    K -->|"Có"| M["Sizing uplift, cost, margin, break-even"]
    M --> N["Xem uncertainty, capacity và ưu tiên"]
    N --> O["Pilot/holdout theo pre-t0 cohorts"]
    O --> P["ITT outcome cuối, segment interaction và guardrails"]
    P --> Q{"Đạt ngưỡng ra quyết định?"}
    Q -->|"Chưa"| R["Điều tra, cải thiện rule hoặc thử tiếp"]
    R --> F
    Q -->|"Có"| S["Rollout có monitor, recheck và audit"]
~~~

**Đừng dùng quy trình như sơ đồ một chiều không cần quay lại.** Nếu pilot cho thấy không có uplift hoặc gây hại, cần xem lại giả thuyết, chất lượng nhãn, cách triển khai và có thể **bỏ nhóm** khỏi targeting dù mô tả ban đầu rất hấp dẫn.

## 41. Checklist nghiệm thu trước khi dùng nhóm để ra quyết định

### Về quy mô

- [ ] Câu hỏi business và **outcome cuối** được chốt, không lấy click làm booking.
- [ ] Eligible universe tại t0 có định nghĩa, đơn vị và số người unique rõ.
- [ ] Membership là **pre-treatment snapshot**, không dùng dữ liệu xảy ra sau can thiệp.
- [ ] Có bảng số members, share, contactable, tỷ lệ contactability theo từng nhóm.
- [ ] Tổng nhóm loại trừ nhau khớp tổng classified users; tag chồng lấn được xử lý/giải thích.
- [ ] UNKNOWN/feature missing được báo riêng, không tự coi là nhóm “còn lại”.
- [ ] Có ngưỡng quy mô theo mục tiêu **vận hành** và kiểm tra power **riêng** cho mục tiêu suy luận.
- [ ] Có cadence quần thể, không ngoại suy số một snapshot như run rate nhiều tháng.

### Về khả năng nhận diện

- [ ] Rule/feature có định nghĩa kỹ thuật, precedence và segment version.
- [ ] Canonical user ID, mapping guest/login và uniqueness đã qua QA.
- [ ] Event semantics, booking domain facts, retries, timezones và JOIN cardinality đúng.
- [ ] Scoring_as_of, feature watermark và thời gian đến hành động phù hợp.
- [ ] Đã phân biệt source missing với hành vi thật sự không xảy ra.
- [ ] Có kiểm tra độ đúng nhãn, precision, recall, uncertainty và sampling audit.
- [ ] Đã đánh giá drift về segment size, membership, source coverage và label quality.
- [ ] Nếu dùng clustering/ML, có đánh giá ngoài mẫu và kiểm tra leakage.
- [ ] Người được gắn nhãn vẫn thỏa rule tại thời điểm action hoặc có revalidation/suppression.

### Về khả năng hành động

- [ ] Mỗi nhóm mục tiêu có pain point, hành động, kênh, SLA và owner rõ.
- [ ] Contactable có quyền liên hệ hợp lệ tại t0; opt-out/contact caps được tôn trọng.
- [ ] Contactability không bị đồng nhất với delivery/open/click sau assignment.
- [ ] Đã phân biệt reachable với addressable và dùng denominator nhất quán.
- [ ] Có mục tiêu đo được sau action, source authoritative và follow-up window đủ trưởng thành.
- [ ] Có guardrails cho complaint, refund, fraud, privacy, fairness và user trust.
- [ ] Nhóm không có hành động chung không bị target đại trà chỉ vì đông.
- [ ] Có quy tắc không can thiệp nếu chưa qua hard gates hoặc rủi ro không chấp nhận được.

### Về kinh tế, kiểm định và quyết định

- [ ] Uplift được nêu rõ ở **điểm phần trăm tuyệt đối** hoặc % tương đối, không mơ hồ.
- [ ] Giá trị dự kiến tính trên **contactable/assigned đúng nghĩa**, không dùng tổng members sai chỗ.
- [ ] Contribution margin cùng đơn vị với confirmed users; chi phí theo đúng người được phân bổ.
- [ ] Có bảng gross, biến phí, net variable, break-even và giả định fixed costs.
- [ ] Không gọi kết quả kịch bản là causal uplift hoặc net profit chắc chắn.
- [ ] Có sensitivity low/base/high và xác định yếu tố làm đổi quyết định.
- [ ] Capacity optimization dùng **đúng đơn vị nguồn lực khan hiếm**, không sort máy móc.
- [ ] Không cần lấp hết công suất nếu target còn lại có giá trị kỳ vọng âm.
- [ ] Pilot/A/B khóa membership trước treatment, giữ ITT denominator, source complete và randomization unit đúng.
- [ ] Đã xem uncertainty, MDE/power, multiplicity, interactions và missingness theo arm.
- [ ] Có số liệu phân khúc và báo cáo guardrails, không chỉ headline uplift.
- [ ] Readout chứa người chịu trách nhiệm, kế hoạch theo dõi, quyết định go/no-go và phương án rollback.
- [ ] SQL/Python/R, membership snapshots, metric version, assumptions và lineage được lưu để audit.

**Ghi nhớ:** Kiểm tra phân khúc để hành động là kiểm tra **quy mô đủ dùng, nhận diện đúng và kịp, tiếp cận hợp lệ, can thiệp có cơ chế rõ và kết quả tăng thêm đáng giá**. Một nhóm đông không bù được nhãn sai; một mô hình gắn nhãn chính xác không tự tạo ra tác động; một phép tính lợi nhuận giả định không thay thế A/B hoặc kiểm tra rủi ro. **Hãy chốt cohort, source, rule, quyền liên hệ và unit kinh tế trước khi chọn nhóm; dùng sizing để thiết kế thử nghiệm, không dùng sizing như bằng chứng nhân quả đã có.**
