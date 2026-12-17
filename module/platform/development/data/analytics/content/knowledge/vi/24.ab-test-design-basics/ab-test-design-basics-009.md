# Đặt quy tắc dừng, tiêu chí loại trừ và kế hoạch phân tích trước khi chạy

> **Chương:** Thiết kế A/B test cơ bản  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Vì sao phải chốt quy tắc trước khi xem kết quả?

Nhóm sản phẩm của một nền tảng cho thuê giả định muốn kiểm tra **giao diện xác nhận thuê B** có làm tăng tỷ lệ người dùng hoàn tất thuê so với giao diện A đang dùng không.

Một phương án kém tin cậy là:

1. Bắt đầu thử nghiệm mà không xác định chính xác khi nào kết thúc.
2. Mỗi ngày xem p-value của tỷ lệ completed.
3. Khi thấy `p<0,05`, lập tức dừng và công bố B thành công.
4. Nếu chưa đạt, kéo dài thêm một tuần hoặc chỉ giữ những người đã mở giao diện B.
5. Chọn KPI có p-value đẹp nhất để báo cáo.

**Vấn đề:** dữ liệu đã tác động đến **quy tắc dừng, tập người được phân tích và câu hỏi cuối cùng**. P-value từ một kiểm định fixed-horizon thông thường không còn bảo đảm mức lỗi đã tuyên bố cho toàn bộ quá trình lựa chọn ấy.

Cách tiếp cận tốt hơn là viết **kế hoạch phân tích trước khi chạy** (*pre-analysis plan*, *experiment protocol*), ghi rõ:

- **Ai** đủ điều kiện vào thí nghiệm, **ai không** và căn cứ loại trừ.
- **Khi nào** bắt đầu, ngừng phân bổ, đủ cửa sổ đo, chốt dữ liệu và được phép phân tích.
- **Thước đo chính**, thước đo bảo vệ và ngưỡng ra quyết định.
- **Đơn vị gán biến thể**, tập phân tích và quy tắc xử lý lỗi dữ liệu.
- **Giả thuyết, cỡ mẫu, phương pháp kiểm định, khoảng bất định** và cách xử lý nhiều phép thử.
- **Điều kiện tạm dừng vì chất lượng/an toàn** khác với dừng vì “B đã thắng”.

Bài này tập trung đúng ba năng lực: **đặt quy tắc dừng, đặt tiêu chí loại trừ, viết kế hoạch phân tích trước thử nghiệm**. Các phép tính được dùng để minh họa cách vận hành protocol; không thay thế bước kiểm tra chất lượng và thiết kế chuyên sâu của một dự án thật.

**Tất cả số liệu, ngày tháng và quyết định chính sách dưới đây là giả định học tập, không phải thử nghiệm thực tế của doanh nghiệp.**

## 2. Câu hỏi kinh doanh và estimand phải nhất quán

Đề bài:

> “Đối với người dùng đủ điều kiện, phân bổ giao diện xác nhận thuê B thay A có làm thay đổi xác suất có ít nhất một đơn thuê hoàn tất trong 14 ngày không?”

Đặt:

- \(Z_i=0\): người dùng \(i\) **được phân bổ** giao diện A.
- \(Z_i=1\): người dùng \(i\) **được phân bổ** giao diện B.
- \(Y_i=1\): có ít nhất một đơn `COMPLETED` hợp lệ trong **14 ngày sau thời điểm phân bổ**; không có thì \(Y_i=0\), sau khi dữ liệu đã đủ thời gian và hoàn chỉnh.
- \(Y_i(1)\), \(Y_i(0)\): các outcome tiềm năng nếu người dùng được phân bổ B hoặc A.
- \(p_B=E[Y(1)]\), \(p_A=E[Y(0)]\): xác suất hoàn tất trong **quần thể đủ điều kiện** theo chính sách phân bổ.
- \(\Delta=p_B-p_A\): **chênh lệch tuyệt đối**, dùng đơn vị **điểm phần trăm (pp)** khi báo cáo.

**Estimand chính:** tác động trung bình theo chính sách **phân bổ** B thay A (*intention-to-treat*, ITT) lên xác suất người dùng hoàn tất thuê trong 14 ngày.

Điều đó khác với:

- Tác động của **nhìn thấy** giao diện B (một số người được phân bổ B có thể không tải trang).
- Tác động của **sử dụng nút** mới (hành vi xảy ra sau phân bổ).
- Tác động lên **số đơn** trung bình hay **doanh thu trên đơn**.
- Tác động riêng trên những người **đã hoàn tất thuê**.

Nếu câu hỏi kinh doanh đổi từ “phân bổ B” sang “thực sự xem B”, phải thiết kế estimand và phương pháp khác. **Không được loại những người được phân bổ B nhưng chưa xem B để biến ITT thành per-protocol sau khi thấy kết quả.**

## 3. Bộ protocol giả định: nhìn toàn cảnh trước khi phân tích

| Thành phần | Giá trị chốt trước khi chạy |
| --- | --- |
| Experiment ID | `checkout_confirmation_v2_oct2026` — mã **giả định** |
| Control | A — giao diện xác nhận thuê hiện tại |
| Treatment | B — giao diện xác nhận thuê mới |
| Đơn vị random | **User ID ổn định**; một user chỉ vào một nhánh |
| Tỷ lệ phân bổ | **50% A / 50% B**, random hóa tại lần đủ điều kiện đầu tiên |
| Quần thể | User hợp lệ trong khu vực thử nghiệm được phê duyệt, xác định **trước phân bổ** |
| Cửa sổ tuyển mẫu | **[01/10/2026 00:00, 15/10/2026 00:00)**, múi giờ `Asia/Ho_Chi_Minh` |
| Thời gian tuyển mẫu | **14 ngày trọn vẹn**; không đóng sớm vì hiệu ứng có p nhỏ |
| KPI chính | `completed_14d` (nhị phân ở cấp user) |
| Mẫu số chính | Toàn bộ user đã được random hóa **hợp lệ** theo quy tắc ITT |
| Theo dõi | **14 × 24 giờ** từ assignment của từng user, khoảng **[start, end)** |
| Độ trễ nguồn dự kiến | **48 giờ** sau khi cửa sổ outcome cuối cùng kết thúc |
| Thời điểm chốt sớm nhất | **31/10/2026 00:00** giờ Việt Nam, **nếu QA nguồn đạt** |
| Chỉ số kế hoạch | Baseline 20%, MDE +3 pp, \(\alpha=0,05\), power mục tiêu 80%, kiểm định hai phía |
| Cỡ mẫu khả thi dự kiến | Khoảng **3.500 user/nhánh** trong 14 ngày; cỡ mẫu tính toán xấp xỉ **2.950/nhánh** |
| Phân tích chính | Chênh lệch tỷ lệ B−A, kiểm định z hai tỷ lệ độc lập, CI score/Newcombe 95% |
| KPI phụ | Tỷ lệ hủy, lỗi thanh toán, liên hệ hỗ trợ theo **mỗi user được phân bổ** |
| Dừng hiệu quả | **Không dừng theo p-value** trước lịch đã chốt |
| Dừng an toàn/chất lượng | Theo **runbook vận hành** riêng, có lưu sự kiện và đánh giá lại hiệu lực suy luận |
| Phân khúc | Tiền đăng ký một số phân tích khám phá, không tự coi là confirmatory |
| Quyết định | Đánh giá hiệu ứng chính, độ lớn/CI, guardrails, chi phí và QA; không dựa riêng p |

**Hai thời điểm cần phân biệt:** ngày **ngừng nhận user mới** (15/10) và ngày **đủ dữ liệu để phân tích cuối** (sớm nhất 31/10). Không lấy dữ liệu giữa ngày 15/10 để đánh giá KPI 14 ngày của user mới tham gia ngày 14/10.

Các giá trị trong bảng là **thỏa thuận minh họa**, không phải con số bắt buộc cho mọi A/B test.

## 4. Kế hoạch phân tích trước thử nghiệm là tài liệu có phiên bản

Một **pre-analysis plan** tốt được ký duyệt **trước lần đầu nhóm có thể xem outcome theo biến thể**. Nên lưu:

- `experiment_id`, `protocol_version`, thời điểm chốt và người phê duyệt.
- Câu hỏi/estimand, nguồn ngẫu nhiên hóa, đối tượng đủ điều kiện và treatment definition.
- Tên KPI, công thức, **mẫu số**, grain, mốc thời gian, timezone.
- Cỡ mẫu/cửa sổ tuyển, giả định power và quyết định khi thiếu traffic.
- Lịch phân tích cuối, **các điều kiện dừng được phép** và cách xử lý một sự cố.
- Tiêu chí loại trừ có thể kiểm chứng, thời điểm biến được đo, các tình huống dữ liệu thiếu.
- Kiểm định chính, chiều giả thuyết, \(\alpha\), loại CI, covariates/phân khúc và multiplicity.
- Guardrails, ngưỡng an toàn, điều kiện rollout/rollback.
- Kế hoạch QA, xử lý SRM, thiếu log, không tuân thủ, tác động chéo.
- Danh sách các phân tích **khám phá** tách biệt với kết luận xác nhận.

**Pre-registration không có nghĩa khóa cứng việc tìm lỗi.** Nếu phát hiện một sai sót hoặc một điều kiện an toàn mới, vẫn phải xử lý. Nhưng mọi thay đổi protocol sau thời điểm bắt đầu — đặc biệt sau khi xem outcome — phải được **ghi phiên bản, giải thích thời điểm, người duyệt, và phân loại kết quả nào còn confirmatory**.

Không sửa lùi thời gian để khiến một phương án chọn sau dữ liệu trông như đã đăng ký từ trước.

## 5. Randomization ở cấp nào? Quy tắc ổn định theo người dùng

Trong ví dụ, **user** là đơn vị quyết định treatment, vì cùng một người có thể:

- Truy cập nhiều lần, trên nhiều thiết bị.
- Bắt đầu rồi bỏ dở nhiều phiên xác nhận.
- Tạo nhiều đơn thuê.
- Có outcome completed ở một thời điểm sau khi thử nghiệm bắt đầu.

Nếu random ở **page view**, một user có thể thấy cả A và B; tác động đo ở cấp user khó diễn giải và có thể bị **carryover**. Quy tắc cơ bản:

1. Khi user **lần đầu đủ điều kiện**, server sinh một bản ghi assignment duy nhất.
2. Chọn A hoặc B theo random 50/50, độc lập với **outcome tương lai**.
3. Lưu `user_id, experiment_id, variant, assigned_at`, version của rule.
4. Các lần truy cập tiếp theo **giữ nhánh cũ** bằng sticky assignment.
5. Gắn exposure/event vào assignment để kiểm tra kỹ thuật, **không dùng exposure để quyết định có đưa user vào ITT hay không**.
6. Nếu chỉ có một số ít cửa hàng/tài sản có thể bị ảnh hưởng chéo giữa user, phải cân nhắc **cluster randomization** hoặc thiết kế khác.

### Không lấy tính cân bằng làm bằng chứng đủ cho randomization

Cơ cấu A/B về tuổi tài khoản hoặc khu vực trông tương đương **không chứng minh** hệ thống phân bổ chạy đúng. Ngược lại, một biến nền lệch ngẫu nhiên vừa phải cũng **không tự chứng minh** hệ thống sai.

Cần audit **log gán nhánh, tỷ lệ phân bổ, trùng user, tính sticky, trạng thái exposure, khóa thời gian và lỗi fallback**.

## 6. Tiêu chí đủ điều kiện: kiểm tra trước khi random

Đề nghị một **hợp đồng eligibility** giả định:

| Điều kiện | Thời điểm biết được | Cách xử lý |
| --- | --- | --- |
| User có ID hợp lệ, không rỗng | Trước assignment | Chỉ user ID hợp lệ mới vào khung |
| Tài khoản test/nội bộ đã đánh dấu | Trước assignment | Không random; loại khỏi quần thể đích |
| Bot đã nhận diện bằng quy tắc có sẵn | Trước assignment | Không random nếu đáp ứng quy tắc đã chốt |
| User thuộc vùng triển khai được duyệt | Trước assignment | Chỉ vùng được duyệt mới đủ điều kiện |
| Thiết bị/app version tương thích | Trước assignment | Điều kiện kỹ thuật pre-specified |
| Người đã được gán nhánh trong experiment | Trước một lần gán lại | **Không random lần hai**; giữ assignment đầu hợp lệ |
| User phát sinh lần đầu yêu cầu đặt thuê đủ điều kiện | Tại cửa vào thử nghiệm | Đủ điều kiện và random ngay, không cần phải hoàn tất |
| User đã thấy B sau assignment | **Sau** assignment | **Không phải điều kiện loại** của ITT |
| User đã có đơn COMPLETED | **Sau** assignment | **Outcome**, không phải điều kiện loại |

Ký hiệu minh họa:

\[
\mathcal E=\{i: \text{đủ điều kiện được xác định bằng dữ liệu trước }Z_i\}.
\]

Tập ITT gồm các user trong \(\mathcal E\) được phân bổ hợp lệ, bất kể họ có tương tác tiếp hoặc có completed.

**Không áp dụng tiêu chí sau random rồi tuyên bố vẫn là cùng một quần thể được random hóa.** Điều đó có thể phá tính so sánh của hai nhánh.

## 7. Bảng phân biệt loại trừ hợp lệ và loại trừ gây thiên lệch

| Tình huống | Có loại khỏi phân tích ITT chính? | Lý do |
| --- | --- | --- |
| Tài khoản nội bộ được đánh dấu **trước random** | **Có**, theo eligibility | Không thuộc quần thể mục tiêu |
| Bot theo bộ lọc chốt **trước random** | **Có**, nếu được chốt trước | Không thuộc quần thể mục tiêu |
| User vùng không triển khai, xác minh trước random | **Có** | Không thuộc khung đủ điều kiện |
| Hai bản ghi assignment trùng **cùng user cùng nhánh** | **Khử trùng bản ghi**, không bỏ user | Grain assignment phải unique |
| User được phân bổ B nhưng **không mở trang B** | **Không** | Điều kiện sau random; ITT vẫn giữ |
| User đã vào trang nhưng **không thanh toán** | **Không** | Chính là một loại outcome 0 |
| User có **đơn hủy** hoặc **lỗi thanh toán** | **Không** | Outcome/guardrail quan trọng |
| User **không có sự kiện đơn** sau assignment | **Không tự loại** | Cần giữ trong mẫu số; kiểm tra maturity/log completeness |
| User thuộc B gặp sự cố hiển thị, fallback về A | **Không** với ITT | Noncompliance cần báo riêng; ITT vẫn theo assignment |
| Đơn hàng có `COMPLETED` trùng event | Không bỏ user | Khử trùng event; outcome vẫn là 1 |
| Thiếu dữ liệu outcome vì pipeline chậm | **Không gán 0 ngay** | Phải điều tra nguồn/cửa sổ trước khi chốt |
| Lỗi assignment nghiêm trọng có user ở hai nhánh | Không tự lọc để làm đẹp | Điều tra; nếu integrity mất, có thể hủy tính xác nhận của thí nghiệm |
| Khách bị phát hiện fraud **sau random** | Theo quy tắc chốt trước và phân tích nhạy cảm | Tránh filter phụ thuộc treatment/outcome, báo riêng |

### Một nguyên tắc dễ nhớ

**Loại trừ theo điều kiện đủ để tham gia** khác với **loại bỏ vì người tham gia không có hành vi thuận lợi cho giả thuyết**.

Trong protocol, mỗi tiêu chí loại trừ cần ghi:

- Trường/nguồn dữ liệu nào chứng minh điều kiện.
- Mốc thời gian giá trị được xác định so với assignment.
- Điều kiện được định nghĩa **trước khi có thể xem outcome** hay không.
- Số user bị ảnh hưởng **theo A/B**.
- Phân tích ITT và phân tích nhạy cảm nếu có tình huống không chắc chắn.

## 8. Tập phân tích ITT, as-treated và per-protocol không đồng nghĩa

Đặt:

- **Assigned/ITT:** mọi user được random hợp lệ, phân tích theo **nhánh đã gán**.
- **Exposed:** user có ít nhất một lần giao diện được tải/thấy theo log.
- **As-treated:** nhóm theo phiên bản giao diện thực tế từng người đã nhận.
- **Per-protocol:** nhóm đáp ứng các điều kiện tuân thủ một protocol.

Trong A/B đo **tác động chính sách phân bổ**, **ITT là phân tích chính** vì randomization làm hai nhóm có thể so sánh trước hành vi hậu phân bổ.

Ví dụ giả định:

- 3.500 user được phân bổ B.
- 3.300 user thực sự xem giao diện B.
- 200 user không mở hoặc gặp lỗi exposure.

**Mẫu số ITT của B vẫn là 3.500**, không phải 3.300. Phân tích chỉ 3.300 exposed có thể bị **selection bias**, vì việc mở trang có thể liên quan đến ý định thuê và có thể chịu ảnh hưởng của treatment.

Nếu cần ước lượng tác động của **thực sự xem** giao diện, phải nêu riêng câu hỏi và điều kiện nhận dạng; không gọi chênh lệch exposed là “tác động nhân quả đã random”.

### Quy tắc báo cáo

Công bố một **flow table**: eligible → assigned A/B → observed exposure → valid outcome data → completed; trong đó **số exposed là chỉ số vận hành**, không phải mẫu số thay thế của ITT.

## 9. Outcome 14 ngày: cùng đồng hồ và một cửa sổ nửa mở

Với user \(i\) được gán tại thời điểm \(t_i\):

\[
Y_i=1\quad\text{nếu tồn tại đơn hợp lệ COMPLETED với}\quad
t_i\le t_{\mathrm{completed}}<t_i+14\times24\text{ giờ}.
\]

Nếu không có đơn trong cửa sổ **và** dữ liệu cửa sổ đã hoàn chỉnh, \(Y_i=0\).

**Dùng khoảng \([start,end)\)** giúp tránh cùng một sự kiện nằm trong hai cửa sổ khi ráp kỳ.

Các bước đo lường:

1. Lưu `assigned_at` có timezone (ưu tiên timestamp tuyệt đối).
2. Lấy `completed_at` của sự kiện/đơn **COMPLETED** hợp lệ.
3. Loại sự kiện test, trùng và trạng thái không hợp lệ ở **bảng sự kiện**, không xóa user khỏi khung.
4. Đánh dấu outcome **tối đa một lần/user**, ngay cả khi có ba đơn completed.
5. User chưa đủ 14 ngày phải mang trạng thái **chưa trưởng thành** (*immature*), không phải outcome 0.
6. Khi đủ 14 ngày, cần kiểm tra log đến đủ thời điểm và độ trễ ghi nhận.
7. Chốt outcome trên **snapshot** được phê duyệt, không thay thế mốc vào lúc báo cáo bằng “dữ liệu mới nhất” không kiểm soát.

### Điểm cần thận trọng với tính thời gian

Trong Việt Nam dùng `Asia/Ho_Chi_Minh` (UTC+7). Protocol định nghĩa cửa sổ outcome **14 × 24 giờ kể từ assignment**, không nhập nhằng với “14 ngày lịch” nếu các thị trường khác có múi giờ/đổi giờ mùa hè.

Nếu một đơn được tạo trong 14 ngày nhưng chỉ hoàn tất **sau ranh giới**, outcome theo định nghĩa ở đây là 0; muốn dùng `order_created` thay `completed` là một KPI khác và cần chốt trước.

## 10. Quy tắc dừng chính: phân bổ cố định 14 ngày, không nhìn p để dừng

Với ví dụ minh họa:

\[
t_{\mathrm{start}}=\text{01/10/2026 00:00},\qquad
t_{\mathrm{stop\_assign}}=\text{15/10/2026 00:00}
\]

theo `Asia/Ho_Chi_Minh`, và cửa sổ tuyển:

\[
\boxed{[t_{\mathrm{start}},t_{\mathrm{stop\_assign}})}.
\]

**Quy tắc chính:** tất cả user đủ điều kiện bước vào cửa ngẫu nhiên hóa trong đúng 14 ngày tuyển; ngừng nhận assignment mới tại mốc trên, **không phụ thuộc p-value hoặc chiều chênh lệch KPI**.

Quy tắc này có hai lợi ích:

- Bao phủ **hai chu kỳ ngày trong tuần** để giảm ảnh hưởng từ việc chỉ tuyển một ngày đặc biệt.
- Không “điều chỉnh ngày cuối” theo sự may mắn của một chuỗi p-value.

**Giới hạn:** 14 ngày không phải chuẩn chung. Các nghiệp vụ có chu kỳ tuần/tháng, thay đổi mùa vụ hoặc thời gian học của mô hình dài hơn có thể cần cửa sổ khác. Lựa chọn cần có căn cứ về traffic, hành vi và rủi ro trước khi chạy.

### Nếu n không đạt thì sao?

Trong protocol ví dụ, ta **không tự kéo dài** khi thấy ước lượng B “gần có ý nghĩa”. Nếu đến 15/10 thiếu cỡ mẫu mục tiêu, vẫn báo kết quả theo lịch và ghi **power thấp hơn dự kiến**, hoặc lập kế hoạch một **đợt thử mới** với thiết kế đã duyệt. Một quy tắc mở rộng dựa **chỉ trên lượng traffic, không xem outcome** cũng có thể thiết kế trước, nhưng **không nằm trong protocol cụ thể này**.

Không lấy `p=0,051` làm lý do “chỉ chạy thêm hai hôm”.

## 11. Dừng assignment khác với dừng theo dõi outcome

User cuối cùng có thể được gán ngay trước **15/10/2026 00:00**. Mỗi người cần **14 ngày đầy đủ**, nên thời điểm cuối cùng của một cửa sổ outcome tiến sát:

\[
\text{29/10/2026 00:00 giờ Việt Nam}.
\]

Giả định các sự kiện hợp lệ cần **48 giờ** để pipeline đồng bộ. Vì vậy thời điểm xem xét chốt sớm nhất là:

\[
\boxed{\text{31/10/2026 00:00 giờ Việt Nam}},
\]

**và chỉ khi kiểm tra tính đầy đủ nguồn đạt**. Nếu nguồn còn backlog sau mốc ấy thì phải ghi rõ lý do và dời thời điểm freeze theo **quy tắc hoàn chỉnh dữ liệu**, không phải dựa trên p-value.

Sơ đồ:

~~~text
01/10 00:00                                      15/10 00:00
|------------------- PHÂN BỔ 14 NGÀY -------------------|
                                                      |-----------|
                                                        14 ngày theo dõi
                                                      29/10 00:00
                                                      |---- 48 giờ ----|
                                                                     31/10 00:00
                                                                     DATA FREEZE
                                                                     + QA nguồn
                                                                     + phân tích cuối
~~~

**Không tính tỷ lệ completed khi một phần cohort B chỉ được quan sát 3 ngày, trong khi A đã đủ 14 ngày**. Khác biệt độ trưởng thành của outcome có thể tạo chênh lệch giả.

## 12. Ba loại dừng phải có ba cơ chế xử lý khác nhau

| Loại | Ví dụ | Có được dùng để tuyên bố hiệu quả B? | Phản ứng |
| --- | --- | --- | --- |
| **Dừng tuyển đã chốt trước** | 15/10/2026 00:00 | Có thể làm phân tích cuối theo kế hoạch sau maturity | Ngừng assignment, tiếp tục follow-up, freeze |
| **Tạm dừng vì chất lượng/an toàn** | Gán nhánh lỗi, thanh toán hỏng, sự cố nghiêm trọng | **Không tự động** cho kết luận efficacy | Triage, rollback/pause, ghi incident, đánh giá tính hợp lệ |
| **Dừng sớm vì p nhỏ hoặc B có vẻ dẫn đầu** | Dashboard hiển thị `p=0,03` vào ngày 4 | **Không** trong fixed-horizon plan này | Không dừng theo kết quả, chờ lịch cuối |
| **Dừng vì thiếu traffic** | Có ít user hơn dự kiến khi hết kỳ | Không tự biến thành kết quả âm hoặc vô hiệu | Báo underpowered, cân nhắc thử nghiệm mới |
| **Dừng vì KPI an toàn** | Lỗi thanh toán tăng bất thường | Mục đích bảo vệ người dùng, không phải xác nhận efficacy | Kích hoạt runbook, đánh giá lại inference |

Một thí nghiệm bị **rollback vì an toàn** có thể cần kết luận vận hành ngay để bảo vệ khách, dù **không đủ điều kiện** cho phân tích xác nhận theo kế hoạch ban đầu.

**Trách nhiệm an toàn ưu tiên hơn việc “giữ test sạch về thống kê”**; điều đúng là không quảng bá kết quả hậu dừng như thể thí nghiệm đã hoàn tất bình thường.

## 13. Ví dụ quy tắc dừng an toàn và kiểm tra chất lượng

Trước khi mở thử nghiệm, đội vận hành chốt các tình huống giả định:

- **Sự cố nghiêm trọng (P1):** thanh toán sai tiền, rò rỉ dữ liệu, xác nhận đơn sai tài sản hoặc sự cố bảo mật → **pause/rollback ngay** theo quy trình xử lý sự cố.
- **Cảnh báo lỗi checkout:** B có tỷ lệ lỗi checkout vượt **3% trên ít nhất 500 lượt checkout gần nhất** và cao hơn A cùng khoảng thời gian **ít nhất 1 điểm phần trăm** → **kích hoạt điều tra và có quyền tạm dừng**; đây là ngưỡng an toàn giả định, không phải kiểm định hiệu quả có \(\alpha=0,05\).
- **Lỗi phân bổ:** một user có assignment A và B không thể giải quyết, tỷ lệ assignment lệch bất thường hoặc sai sticky across devices → pause và kiểm tra hệ thống.
- **Lỗi dữ liệu:** logging mất bản ghi assignment/outcome hoặc dữ liệu không hoàn chỉnh → **tạm ngưng kết luận**, kiểm tra nguồn trước khi phân tích.

**Phân biệt số đo:** tỷ lệ lỗi checkout **trên lượt thao tác checkout** phục vụ **giám sát kỹ thuật thời gian gần thực**, không nhất thiết là KPI nhân quả chính. Một khách có nhiều lượt thử thanh toán có thể tạo nhiều event; nếu báo tác động lên tỷ lệ lỗi theo user, phải dùng một metric user-level riêng có mẫu số phù hợp.

### Không dùng ngưỡng vận hành làm lời hứa thống kê

Việc xem dashboard sự cố mỗi giờ khiến ngưỡng có thể phát nhiều cảnh báo giả trong dài hạn. Nó được chấp nhận như **runbook an toàn có chi phí báo động** đã cân nhắc, **không phải bảo đảm FWER/FDR** của một nghiên cứu.

Nếu có pause, log tối thiểu:

~~~text
incident_id
experiment_id
occurred_at, detected_at
trigger_name, threshold_version
affected_variant, affected_population
what_was_changed
rollback_or_pause_at
exposure_impact
data_integrity_impact
decision_owner
resumption_conditions
analysis_implication
~~~

Không xóa khỏi báo cáo những user chịu tác động lỗi chỉ vì chúng làm B trông xấu.

## 14. Vì sao xem p mỗi ngày rồi dừng là lỗi?

Trong một kiểm định frequentist **fixed-horizon** được hiệu chuẩn, \(\alpha=0,05\) nhắm đến xác suất lỗi loại I của **một quy tắc phân tích đã chọn** trong các điều kiện phù hợp.

Nếu mỗi ngày nhà phân tích:

1. Tính p-value.
2. Dừng ngay lần đầu p nhỏ hơn 0,05.
3. Nếu chưa đạt thì tiếp tục tuyển user.
4. Công bố theo p của ngày đã dừng.

thì **quy tắc dừng là một phần của quá trình tạo kết quả** và phải được tính vào thiết kế thống kê.

### Một trực giác bằng phép tính độc lập tưởng tượng

Nếu có **20 phép kiểm định độc lập**, mỗi phép có xác suất báo động giả 5% khi H0 đúng, xác suất có ít nhất một báo động là:

\[
1-(1-0,05)^{20}
=1-0,95^{20}
\approx\boxed{64,2\%}.
\]

**Đây chỉ là ví dụ về 20 phép thử độc lập**, không phải giá trị lỗi chính xác cho **20 lần xem p cộng dồn cùng thí nghiệm** (các lần ấy phụ thuộc nhau). Mục đích là hiểu vì sao **nhiều cơ hội dừng** có thể làm tăng false positives.

### Cách làm hợp lệ

- **Fixed-horizon:** chốt recruitment, maturity, freeze và **một phân tích xác nhận cuối**.
- **Group sequential / alpha-spending:** chốt trước các lần nhìn, ngưỡng dừng và phân bổ alpha.
- **Always-valid p-values/e-values:** dùng thủ tục được thiết kế cho quan sát tuần tự dưới điều kiện áp dụng.

**Không** lấy p-value thông thường ở một ngày dừng theo dữ liệu rồi đổi nhãn thành “sequential p”. Phương pháp tuần tự cần **thiết kế, tính toán và báo cáo riêng**.

## 15. Có được xem dashboard trong lúc chạy không?

Có, nhưng phải phân biệt **vận hành** với **đánh giá hiệu quả**.

### Dashboard được phép cho QA trong fixed-horizon plan

- Tổng assignment A/B, lỗi routing, sticky assignment.
- Sample ratio mismatch (SRM), số user trùng nhánh.
- Độ trễ pipeline, tỷ lệ missing assignment/outcome.
- Outage, lỗi thanh toán, incident an toàn.
- Mức sử dụng traffic và dự báo đủ mẫu **không dùng effect outcome**.
- Exposure logging theo nhánh để kiểm tra delivery; không đưa thành mẫu số ITT.

### Dashboard efficacy cần giới hạn truy cập

- Tỷ lệ completed A/B đang còn non-mature.
- Lift B−A.
- P-value, confidence interval, probability B thắng.
- Phân khúc “đang dẫn đầu”.

Nếu nhóm có quyền xem, cần **protocol và kiểm soát hành vi theo kết quả** tương ứng. Trong ví dụ này, **phân tích efficacy xác nhận chỉ thực hiện trên snapshot cuối đã freeze**.

Phân quyền không phải điều kiện toán học bắt buộc, nhưng là cơ chế thực tế giúp tránh việc **điều chỉnh thiết kế theo kết quả**.

## 16. Cỡ mẫu trước thử nghiệm: từ baseline, MDE, alpha và power

Đặt giả định kế hoạch:

- Baseline \(p_A=0,20\) từ số liệu lịch sử **cùng KPI** đã kiểm tra.
- MDE theo hướng có lợi \(\delta=+0,03\), tức **+3 điểm phần trăm**.
- Giả định khi lên kế hoạch \(p_B=0,23\).
- Kiểm định hai phía với \(\alpha=0,05\).
- Power mục tiêu **80%** tại hiệu ứng \(\delta\).
- Phân bổ **1:1**, các user độc lập trong mô hình tính cỡ mẫu và không có spillover.

Một công thức xấp xỉ cho số **user mỗi nhánh** trong kiểm định hai tỷ lệ:

\[
n\approx
\frac{
\left[
z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}
+
z_{1-\beta}\sqrt{p_A(1-p_A)+p_B(1-p_B)}
\right]^2
}{(p_B-p_A)^2},
\]

với \(\bar p=(p_A+p_B)/2=0,215\), \(z_{0,975}\approx1,96\), \(z_{0,80}\approx0,842\).

Thế số:

\[
n\approx
\frac{
\left[
1,96\sqrt{2(0,215)(0,785)}
+
0,842\sqrt{0,20(0,80)+0,23(0,77)}
\right]^2
}{0,03^2}
\approx \boxed{2.950\ \text{user mỗi nhánh, làm tròn kế hoạch}}.
\]

**Đây là xấp xỉ thiết kế**, không phải bảo đảm power chính xác trong mọi phân phối và mọi cách triển khai. Cần tính lại nếu:

- Randomization theo cửa hàng/vùng, có **intra-cluster correlation**.
- Traffic phân bổ lệch 1:1.
- Tỷ lệ nền, MDE hoặc định nghĩa outcome khác.
- Có kiểm định nhiều KPI xác nhận/multiple testing.
- Mức mất dữ liệu thật đáng kể hoặc đối tượng không nhất quán.
- Quy tắc dừng tuần tự, phân khúc chính, CUPED/covariate adjustment được lập kế hoạch.

### Một lỗi phổ biến về MDE

**MDE là mức hiệu ứng dùng để thiết kế power**, **không phải** kết luận “chỉ bác bỏ H0 nếu hiệu ứng quan sát lớn hơn +3 pp”. Kiểm định hai phía trong protocol vẫn đặt \(H_0:\Delta=0\).

Nếu yêu cầu kinh doanh là **chứng minh tác động thực lớn hơn +3 pp**, cần một giả thuyết/CI theo **ngưỡng +3 pp** riêng đã được chốt. Không đổi ý nghĩa của kiểm định sau khi nhìn thấy p.

## 17. Traffic, thời lượng và kế hoạch khi thực tế khác giả định

Giả sử lịch sử cho thấy khoảng **250 user đủ điều kiện mỗi nhánh mỗi ngày**, sau khi áp dụng đúng eligibility.

Dự kiến trong 14 ngày:

\[
250\ \text{user/nhánh/ngày}\times14\ \text{ngày}
=\boxed{3.500\ \text{user/nhánh}}.
\]

Vì 3.500 vượt khoảng 2.950 cần theo xấp xỉ, lịch **14 ngày cố định** được chọn làm phương án khả thi.

**Quy tắc chốt trước:**

- Bắt đầu đúng lịch; random **mọi user đủ điều kiện**.
- Không ngừng sớm khi đã có 2.950 user/nhánh: tiếp tục **đủ 14 ngày**.
- Không mở thêm tuần vì p-value gần ngưỡng.
- Nếu traffic ít hơn ước tính, báo **n thực tế và độ nhạy/power của kế hoạch**, không tự cắt nhóm để cân số.
- Nếu traffic nhiều hơn, tiếp tục tới đúng mốc cuối; n thực tế có thể lớn hơn, và kết quả vẫn được phân tích ở lần chốt đã định.
- Nếu có sự cố khiến thí nghiệm gián đoạn, kích hoạt mục 13 và **đánh giá lại tính hợp lệ**, không nối hai pha có chính sách khác mà không ghi rõ.

**Lựa chọn cửa sổ thời gian chỉ dựa vào traffic trước trial** tốt hơn một lựa chọn cửa sổ dựa trên hiệu ứng đang quan sát.

## 18. Chốt KPI chính, KPI bảo vệ và quy tắc ra quyết định

### 18.1. KPI chính — một câu hỏi xác nhận

\[
\mathrm{CompletionRate}_{g}
=\frac{\#\{\text{user đã được gán }g \text{ có }Y_i=1\}}
{\#\{\text{user được gán hợp lệ }g\}}.
\]

Với \(\Delta=p_B-p_A\):

\[
H_0:\Delta=0,\qquad H_1:\Delta\ne0.
\]

**Đã đăng ký:** kiểm định z hai tỷ lệ độc lập, hai phía, mức \(\alpha=0,05\); báo \(\hat\Delta\) theo **pp**, khoảng tin cậy 95% theo Newcombe score, cỡ mẫu và đếm gốc.

### 18.2. KPI bảo vệ (guardrails)

Các KPI ví dụ theo **user được phân bổ**:

| KPI | Định nghĩa minh họa | Vì sao cần |
| --- | --- | --- |
| `payment_error_user_14d` | User có ít nhất một lỗi thanh toán hợp lệ trong 14 ngày / user assigned | Giao diện mới không được gây lỗi checkout |
| `cancelled_user_14d` | User có ít nhất một đơn hủy trong 14 ngày / user assigned | Ngăn hoàn tất tăng bằng cách tạo đơn kém chất lượng |
| `support_contact_user_14d` | User có ít nhất một lần cần hỗ trợ trong 14 ngày / user assigned | Phản ánh tải hỗ trợ |
| `severe_incident_count` | Số sự cố nghiêm trọng gắn experiment (đo vận hành) | Quy tắc an toàn và rollback |

**Chú ý:** `payment_error_user_14d` là “có ít nhất một lỗi”, **không phải** tỷ lệ event lỗi trên mọi lần thanh toán. Tỷ lệ event vẫn có thể theo dõi vận hành nhưng mẫu số khác.

Chỉ so “lỗi trong những người đã checkout” có thể tạo **conditioning on a post-treatment group** nếu B làm thay đổi ai đến bước thanh toán. Khi cần suy luận nhân quả guardrail, ưu tiên metric ở cấp ITT hoặc có estimand riêng.

### 18.3. Quy tắc rollout

Thí nghiệm được **đưa vào vòng quyết định** khi:

1. Integrity/QA/SRM đạt hoặc các bất thường được giải quyết.
2. Kết quả KPI chính theo đúng phương pháp đã chốt được báo đầy đủ.
3. Hướng chênh lệch phù hợp mục tiêu và độ lớn/CI được đối chiếu với **ngưỡng giá trị kinh doanh**.
4. Không có sự cố/guardrail làm lợi ích ròng không chấp nhận được.
5. Chi phí triển khai, khả năng rollback và khả năng tổng quát hóa được đánh giá.

**P-value <0,05 không tự là lệnh rollout.** Ngược lại, p-value lớn không tự chứng minh B vô tác dụng hoặc “an toàn”.

## 19. Nếu có nhiều KPI, nhiều phân khúc, ai kiểm soát lỗi?

Trong bản kế hoạch hiện tại:

- Có **một KPI chính** `completed_14d` với \(\alpha=0,05\).
- Guardrails được đánh giá như **điều kiện vận hành/rủi ro**, với báo cáo riêng; **không tự coi p>0,05 trên guardrail là bằng chứng không bị hại**.
- Phân khúc như khách mới/cũ, thiết bị, nguồn acquisition có thể được khai báo **exploratory** và **không tạo ra tuyên bố xác nhận độc lập** từ p nhỏ ngẫu nhiên.
- Nếu muốn **nhiều primary hypotheses** cùng được tuyên bố, phải định nghĩa **họ giả thuyết** và thủ tục multiplicity phù hợp trước thử nghiệm (ví dụ Holm/FWER); không đếm mỗi p ở 5% rồi quảng bá tất cả.
- Nếu muốn kết luận **B tốt hơn ở nhóm mới nhưng không ở nhóm cũ**, cần ước lượng và kiểm định **tương tác/heterogeneity**, không chỉ so “nhóm mới p<0,05, nhóm cũ p>0,05”.

**Không cherry-pick:** nếu đã xem 20 phân khúc rồi chỉ báo 3 phân khúc có p nhỏ, thông báo “ba phát hiện đã được xác nhận” là không tương xứng với quy trình đã chạy.

## 20. Sample ratio mismatch: cảnh báo trước khi đọc hiệu ứng

Với phân bổ 50/50, kỳ vọng số assignment A và B **xấp xỉ** nhau. **SRM** kiểm tra xem độ lệch quan sát có bất thường dưới tỷ lệ randomization dự kiến không.

Ví dụ sau 7.000 user:

- A = 3.500; B = 3.500 → đúng 50/50, không có dấu hiệu SRM từ counts.
- A = 2.800; B = 4.200 → lệch mạnh, cần điều tra routing, sticky, filter eligibility hoặc mất log.

Thống kê chi-square minh họa:

\[
X^2
=\sum_{g\in\{A,B\}}\frac{(O_g-E_g)^2}{E_g},
\]

với \(E_A=E_B=(O_A+O_B)/2\).

**Quy tắc QA giả định:** nếu kiểm tra SRM theo phân bổ 50/50 cho \(p_{\mathrm{SRM}}<0,001\), đánh dấu **cảnh báo nghiêm trọng** và tạm dừng đưa ra kết luận cho đến khi tìm nguyên nhân.

Lưu ý:

- Ngưỡng 0,001 là **ngưỡng chẩn đoán vận hành**, không là alpha của kiểm định KPI chính.
- SRM có thể phát hiện lỗi nhưng **p lớn không chứng minh** randomization/eligibility không lỗi.
- Nếu SRM được kiểm tra nhiều lần, xác suất báo động vận hành cần được hiểu theo lịch giám sát; không giả vờ đó là một kiểm định xác nhận duy nhất.
- **Không xóa user khỏi nhánh đông hơn** chỉ để đưa mẫu về 50/50.
- Nếu cơ chế phân bổ không phải 50/50, expected counts phải dùng **tỷ lệ đã cấu hình**, không dùng 50/50 mặc định.

**SRM là điểm dừng QA**, không phải bằng chứng B hiệu quả hoặc kém hiệu quả.

## 21. Missingness, logging lag và hoàn tất cửa sổ outcome

Các kiểu “không thấy outcome” cần tách:

| Trạng thái dữ liệu | Có thể gán outcome = 0? | Cần làm |
| --- | --- | --- |
| Đã đủ 14 ngày, source complete, không có COMPLETED | **Có** | Gán 0 theo KPI đã chốt |
| Mới được gán 3 ngày, chưa có COMPLETED | **Chưa** | Đợi đủ cửa sổ |
| Assignment hợp lệ nhưng event pipeline đang backlog | **Chưa** | Kiểm tra watermark và đồng bộ |
| Có COMPLETED nhưng thiếu `completed_at` | **Chưa tự suy ra 0** | QA missing timestamp |
| Có event trùng cùng order | **Không tạo thêm outcome** | De-duplicate event |
| Có order PENDING hoặc CANCELLED, chưa có COMPLETED | **Có sau khi đủ nguồn**, nếu không có completed khác | Cờ KPI chính 0, guardrail có thể khác |
| User không hề mở giao diện sau assignment | **Vẫn trong ITT** | Nếu đủ dữ liệu, outcome theo thực tế |
| Không có ID để join assignment/event | **Ngoại lệ cần xử lý** | Không bỏ âm thầm theo nhánh |

### Báo missingness thế nào?

Ở ít nhất ba lớp:

1. **Assignment completeness:** bản ghi gán nhánh có đầy đủ ID, variant, timestamp và eligibility không?
2. **Outcome maturity:** số user đã đủ 14 ngày tại thời điểm đánh giá là bao nhiêu theo A/B?
3. **Event completeness:** tỷ lệ/khối lượng đồng bộ sự kiện và lỗi parser theo nguồn, kỳ và nhánh (nếu có).

Nếu thiếu dữ liệu thật sự vẫn chưa khắc phục ở mốc freeze, cần báo **quy mô thiếu, cơ chế có thể gây thiếu và phân tích nhạy cảm theo quy tắc đã đăng ký**, hoặc hoãn tuyên bố xác nhận. Không gán 0 một cách tự động vì “không thấy event trong bảng”.

## 22. Cách lập flow table và đối soát exclusion

Một bảng luồng hữu ích trong báo cáo:

| Dòng | A | B | Diễn giải |
| --- | ---: | ---: | --- |
| Người tiềm năng trong cửa sổ tuyển | Ghi theo nguồn | Ghi theo nguồn | Chưa chắc đã đủ điều kiện |
| Không đủ điều kiện **trước random** | Ghi ngoài A/B | Ghi ngoài A/B | Nên báo ở khung pre-random riêng |
| Assigned hợp lệ | `n_A` | `n_B` | **Mẫu số ITT**, kiểm tra SRM |
| Exposed (chỉ chẩn đoán) | `e_A` | `e_B` | Không thay mẫu số ITT |
| Đủ 14 ngày tại freeze | `m_A` | `m_B` | Phải kiểm tra \(m_g=n_g\) theo protocol |
| Outcome có log hợp lệ | Ghi QA | Ghi QA | Không tự hiểu vắng log là thất bại |
| Có ≥1 COMPLETED trong cửa sổ | `x_A` | `x_B` | **Tử số KPI chính** |
| Không COMPLETED, cửa sổ đầy đủ | `n_A-x_A` | `n_B-x_B` | **Outcome 0** |

**Không dùng nhãn “loại pre-random” ở cột A/B** nếu người đó chưa từng được phân nhánh. Nếu đã có assignment rồi mới xác định là tài khoản test, phải phân biệt **lỗi eligibility do quy tắc đã chốt** với quyết định mới sau dữ liệu, báo nguyên nhân.

Một kỹ thuật kiểm tra số lượng:

\[
\forall g:\quad
n_g=x_g+(n_g-x_g)
\]

sau khi outcome của toàn bộ assigned user được xác nhận. Nếu đẳng thức không khớp, không nên chạy test như thể dữ liệu hoàn chỉnh.

## 23. Kế hoạch thống kê: H0/H1, kiểm định, CI và tham số quyết định

Đặt \(p_A,p_B\) là xác suất hoàn tất quần thể theo assignment; \(\Delta=p_B-p_A\).

\[
H_0:\Delta=0,
\qquad
H_1:\Delta\ne0.
\]

**Kiểm định chính** đã đăng ký:

- Hai phía, \(\alpha=0,05\), không đổi chiều sau khi thấy \(\hat\Delta>0\).
- **Pooled two-proportions z-test** cho hai tỷ lệ từ các user được gán độc lập theo giả định.
- Báo cùng \(\hat\Delta\) và **95% Newcombe score confidence interval** cho hiệu số hai tỷ lệ, tính từ Wilson intervals của từng nhóm.
- Báo **giá trị đếm** \(x_A,n_A,x_B,n_B\), không chỉ tỷ lệ làm tròn.
- Kiểm tra giả định xấp xỉ: số thành công/thất bại đủ lớn, mỗi user một outcome, randomization hợp lệ, không phụ thuộc kiểu cụm bị bỏ qua.
- Trong trường hợp số ô hiếm/nhỏ hoặc thiết kế khác, cần **thủ tục dự phòng đã đăng ký** thay vì nhìn dữ liệu rồi tùy ý chọn phép kiểm định cho p nhỏ nhất.

Pooled z-statistic khi \(H_0:p_A=p_B\):

\[
\hat p_{\mathrm{pool}}=\frac{x_A+x_B}{n_A+n_B},
\]

\[
SE_0=\sqrt{\hat p_{\mathrm{pool}}(1-\hat p_{\mathrm{pool}})
\left(\frac{1}{n_A}+\frac{1}{n_B}\right)},
\]

\[
\boxed{Z=\frac{\hat p_B-\hat p_A}{SE_0}},
\qquad
p_{\mathrm{two-sided}}=2[1-\Phi(|Z|)].
\]

**P-value không phải xác suất H0 đúng.** Nó là độ cực đoan của thống kê nếu null và mô hình được giả định đúng.

### Kết luận không phải chỉ có “significant / not significant”

Một báo cáo có trách nhiệm cần thêm:

- Hiệu ứng tính bằng **pp**, không lẫn với % tương đối.
- **Khoảng bất định**, các giá trị hiệu ứng còn phù hợp dữ liệu.
- MDE/ngưỡng kinh doanh.
- Guardrails, hậu quả xấu có thể có và chi phí thực thi.
- Tính khái quát cho cohort/vùng khác.
- Các sai lệch protocol, missing, SRM và incident.

## 24. Newcombe score CI: vì sao ghi chính xác phương pháp từ trước?

Với nhị phân, một khoảng tin cậy phổ biến cho chênh lệch hai tỷ lệ dùng **Wilson score interval** cho từng nhóm rồi kết hợp theo **Newcombe**.

Gọi \(L_A,U_A\) và \(L_B,U_B\) là giới hạn Wilson 95% cho từng tỷ lệ; \(\hat\Delta=\hat p_B-\hat p_A\). Khoảng Newcombe dạng thường dùng:

\[
\begin{aligned}
L_\Delta
&=\hat\Delta-
\sqrt{(\hat p_B-L_B)^2+(U_A-\hat p_A)^2},\\
U_\Delta
&=\hat\Delta+
\sqrt{(U_B-\hat p_B)^2+(\hat p_A-L_A)^2}.
\end{aligned}
\]

Mỗi Wilson interval dùng:

\[
c=\frac{\hat p+z^2/(2n)}{1+z^2/n},
\qquad
h=\frac{z\sqrt{\hat p(1-\hat p)/n+z^2/(4n^2)}}{1+z^2/n},
\]

với \(z=z_{0,975}\approx1,96\); khi đó \(L=c-h,\ U=c+h\).

**Lý do chọn:** khoảng Wald đơn giản có thể bao phủ kém khi tỷ lệ gần 0/1 hoặc mẫu nhỏ. Newcombe score là một lựa chọn phù hợp nhiều tình huống cho hiệu số hai tỷ lệ, nhưng **không phải bảo đảm tối ưu cho mọi thiết kế**.

**Vì sao ghi từ trước?** Các hàm khác nhau có thể báo CI khác nhau dù cùng dữ liệu. Chọn lại CI sau khi thấy khoảng cắt qua 0 là **thay đổi phương pháp theo kết quả**.

Trong protocol, **z-test và Newcombe CI** là hai thủ tục được mô tả công khai; không giả định chúng luôn cho kết luận ranh giới 0 giống hệt nhau ở mọi cỡ mẫu. Nếu cần CI đảo trực tiếp từ một kiểm định cụ thể, phải chốt thủ tục tương ứng.

## 25. Một bảng kết quả hoàn toàn giả định để thực hành protocol

**Phần này là dữ liệu giả định sau khi kết thúc đúng lịch**, không phải dữ liệu thu thập thật. Giả sử toàn bộ 7.000 user đã có follow-up đầy đủ và QA đạt:

| Nhánh | Số user ITT | Có COMPLETED trong 14 ngày | Không COMPLETED | Tỷ lệ |
| --- | ---: | ---: | ---: | ---: |
| A | **3.500** | **700** | 2.800 | **20%** |
| B | **3.500** | **805** | 2.695 | **23%** |
| **Tổng** | **7.000** | **1.505** | 5.495 | **21,5%** |

Chênh lệch mẫu:

\[
\hat\Delta=\frac{805}{3500}-\frac{700}{3500}
=0,23-0,20
=\boxed{+0,03=+3\ \text{pp}}.
\]

Tỷ lệ gộp dưới H0:

\[
\hat p_{\mathrm{pool}}=\frac{1505}{7000}
=\boxed{0,215}.
\]

Sai số chuẩn null:

\[
SE_0=\sqrt{0,215(1-0,215)(2/3500)}
\approx\boxed{0,00982}.
\]

Thống kê:

\[
Z=\frac{0,03}{0,00982}
\approx\boxed{3,055};
\quad
p_{\mathrm{two-sided}}\approx\boxed{0,0023}.
\]

Khoảng Newcombe score 95% xấp xỉ:

\[
\boxed{\Delta \in [+1,07;\ +4,93]\ \text{điểm phần trăm}}.
\]

### Diễn giải theo đúng kế hoạch

- Với kiểm định hai phía và \(\alpha=0,05\), **bác bỏ H0 bằng nhau** theo giả định và dữ liệu giả định.
- Ước lượng mẫu **+3 pp**, tương đương tăng **15% tương đối** so với baseline 20% (\(0,03/0,20=0,15\)).
- CI 95% còn phù hợp với các hiệu ứng nhỏ hơn **+3 pp** và lớn hơn **+3 pp**; không chứng minh hiệu ứng thật **chắc chắn đạt ít nhất +3 pp**.
- Kết quả chỉ có thể dùng để bàn rollout sau khi **QA, guardrails, chi phí và khả năng tổng quát** được đánh giá.

**Không đổi câu hỏi thành “B đạt đúng MDE nên chắc chắn đạt mục tiêu kinh doanh”**. MDE đã được dùng để thiết kế cỡ mẫu, không phải kết luận về ngưỡng thật đã được chứng minh.

## 26. Python: phân tích ITT và kiểm tra kết quả bằng mã tự chứa

Đoạn Python dùng **bảng người giả lập từ bốn số đếm**; không yêu cầu file thật. Nó **không tái hiện quy trình randomization lịch sử** mà chỉ tái hiện bảng phân tích, làm ví dụ kiểm tra công thức và cách giữ đúng một dòng/user.

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm, chisquare

# Bộ đếm GIẢ ĐỊNH: 3.500 user mỗi nhánh.
arms = [("A", 3500, 700), ("B", 3500, 805)]
parts = []

for variant, n, completed in arms:
    if not 0 <= completed <= n:
        raise ValueError("Completed không thể vượt số user")
    # Data dựng số học; vị trí 1/0 không phải thứ tự event thực.
    part = pd.DataFrame({
        "user_id": [f"{variant}_{i:05d}" for i in range(n)],
        "variant": [variant] * n,
        "completed_14d": [1] * completed + [0] * (n - completed),
    })
    parts.append(part)

users = pd.concat(parts, ignore_index=True)

# QA: một assignment/user và outcome 0/1.
assert len(users) == 7000
assert users["user_id"].is_unique
assert users["variant"].isin(["A", "B"]).all()
assert users["completed_14d"].isin([0, 1]).all()
assert not users["completed_14d"].isna().any()

# ITT: mẫu số là mọi người được phân bổ hợp lệ.
result = (
    users.groupby("variant", as_index=False)
         .agg(
             n=("user_id", "nunique"),
             x=("completed_14d", "sum"),
             rate=("completed_14d", "mean"),
         )
         .set_index("variant")
)

n_a, x_a = int(result.loc["A", "n"]), int(result.loc["A", "x"])
n_b, x_b = int(result.loc["B", "n"]), int(result.loc["B", "x"])
p_a, p_b = x_a / n_a, x_b / n_b
delta = p_b - p_a

assert (n_a, x_a, n_b, x_b) == (3500, 700, 3500, 805)
assert np.isclose(delta, 0.03)

# SRM 50/50: chẩn đoán assignment, KHÔNG phải p efficacy.
obs = np.array([n_a, n_b], dtype=float)
expected = np.array([obs.sum() / 2] * 2)
srm_stat, srm_p = chisquare(f_obs=obs, f_exp=expected)
assert np.isclose(srm_p, 1.0)

# Kiểm định z hai tỷ lệ độc lập, H0: pA = pB.
pooled = (x_a + x_b) / (n_a + n_b)
se_null = np.sqrt(
    pooled * (1 - pooled) * (1 / n_a + 1 / n_b)
)
z_stat = delta / se_null
p_two_sided = 2.0 * norm.sf(abs(z_stat))

assert np.isclose(pooled, 0.215)
assert 3.04 < z_stat < 3.07
assert 0.002 < p_two_sided < 0.003

# Wilson score interval cho từng tỷ lệ.
def wilson_interval(x, n, alpha=0.05):
    phat = x / n
    z = norm.ppf(1 - alpha / 2)
    denom = 1 + (z * z) / n
    center = (phat + (z * z) / (2 * n)) / denom
    half_width = (
        z * np.sqrt(
            phat * (1 - phat) / n + (z * z) / (4 * n * n)
        ) / denom
    )
    return center - half_width, center + half_width

l_a, u_a = wilson_interval(x_a, n_a)
l_b, u_b = wilson_interval(x_b, n_b)

# Newcombe hybrid score CI cho difference pB - pA.
ci_lower = delta - np.sqrt(
    (p_b - l_b)**2 + (u_a - p_a)**2
)
ci_upper = delta + np.sqrt(
    (u_b - p_b)**2 + (p_a - l_a)**2
)

assert 0.010 < ci_lower < 0.012
assert 0.048 < ci_upper < 0.050

print("ITT count summary:")
print(result)
print({
    "delta_pp": 100 * delta,
    "z_stat": z_stat,
    "p_two_sided": p_two_sided,
    "srm_p": srm_p,
    "newcombe_95_ci_pp": [100 * ci_lower, 100 * ci_upper],
    "reject_h0_alpha_05": bool(p_two_sided < 0.05),
})
~~~

**Lưu ý về dữ liệu dựng:** mỗi `user_id` ở đây được tạo chỉ để trình bày grain và số học. Trong thử nghiệm thật, **không được tạo nhánh A/B dựa trên outcome**; assignment phải có từ log randomization trước outcome.

### Dự kiến đầu ra gần đúng

~~~text
A: n=3500, x=700, rate=0.20
B: n=3500, x=805, rate=0.23
delta_pp=+3.00
z_stat ≈ 3.055
p_two_sided ≈ 0.0023
srm_p=1.0
newcombe_95_ci_pp ≈ [1.07, 4.93]
reject_h0_alpha_05=True
~~~

**Không dùng ví dụ code này để “chứng minh” dữ liệu doanh nghiệp đã qua QA**. Khi có log thật phải đối soát eligibility, timestamp, maturity, event validity và thử nghiệm trùng trước khi tạo bảng `users`.

## 27. R: tính cùng KPI, z-test và khoảng Newcombe

Đoạn R sau độc lập, dùng base R; giữ nguyên đúng bốn số đếm và các định nghĩa ở trên.

~~~r
n_a <- 3500L
x_a <- 700L
n_b <- 3500L
x_b <- 805L

p_a <- x_a / n_a
p_b <- x_b / n_b
delta <- p_b - p_a

stopifnot(
  n_a > 0L, n_b > 0L,
  x_a >= 0L, x_a <= n_a,
  x_b >= 0L, x_b <= n_b,
  isTRUE(all.equal(p_a, 0.20)),
  isTRUE(all.equal(p_b, 0.23))
)

# z-test hai phía với phương sai pooled dưới H0.
p_pool <- (x_a + x_b) / (n_a + n_b)
se_null <- sqrt(
  p_pool * (1 - p_pool) * (1 / n_a + 1 / n_b)
)
z_stat <- delta / se_null
p_two_sided <- 2 * pnorm(-abs(z_stat))

stopifnot(
  isTRUE(all.equal(p_pool, 0.215)),
  z_stat > 3.04, z_stat < 3.07,
  p_two_sided > 0.002, p_two_sided < 0.003
)

# prop.test (không continuity correction) có X^2 = z^2
# với 2 nhóm nhị phân trong ví dụ.
test <- prop.test(
  x = c(x_b, x_a),
  n = c(n_b, n_a),
  alternative = "two.sided",
  correct = FALSE
)
stopifnot(
  abs(test$p.value - p_two_sided) < 1e-8,
  abs(as.numeric(test$statistic) - z_stat^2) < 1e-8
)

# Wilson score CI cho từng tỷ lệ.
wilson_interval <- function(x, n, alpha = 0.05) {
  phat <- x / n
  z <- qnorm(1 - alpha / 2)
  denom <- 1 + z^2 / n
  center <- (phat + z^2 / (2 * n)) / denom
  half <- z * sqrt(
    phat * (1 - phat) / n + z^2 / (4 * n^2)
  ) / denom
  c(lower = center - half, upper = center + half)
}

ci_a <- wilson_interval(x_a, n_a)
ci_b <- wilson_interval(x_b, n_b)

# Newcombe hybrid score CI của pB - pA.
lower <- delta - sqrt(
  (p_b - ci_b["lower"])^2 + (ci_a["upper"] - p_a)^2
)
upper <- delta + sqrt(
  (ci_b["upper"] - p_b)^2 + (p_a - ci_a["lower"])^2
)

stopifnot(
  lower > 0.010, lower < 0.012,
  upper > 0.048, upper < 0.050
)

print(list(
  n_a = n_a, x_a = x_a,
  n_b = n_b, x_b = x_b,
  delta_pp = 100 * delta,
  z_stat = z_stat,
  p_two_sided = p_two_sided,
  newcombe_ci_95_pp = 100 * c(lower, upper)
))
~~~

**Không so CI `test$conf.int` của `prop.test` với Newcombe đến mọi chữ số:** R `prop.test` dùng quy tắc khoảng khác. Code chủ động tính **Wilson–Newcombe** để bám đúng phương pháp đã đăng ký.

### Vì sao cần đối soát Python/R?

Nếu hai code chạy trên **cùng `n_A,x_A,n_B,x_B`**, cùng kiểm định và cùng công thức CI, kết quả phải khớp trong dung sai số. Nếu không:

- Kiểm tra thứ tự A/B và dấu \(\Delta=B-A\).
- Kiểm tra n là **unique user** chứ không phải số event.
- Kiểm tra p hai phía so với một phía.
- Kiểm tra loại SE pooled vs unpooled.
- Kiểm tra method, continuity correction và rounding.

**Việc tính khớp không thay thế kiểm tra randomization/eligibility/source.**

## 28. SQL: dựng một hàng/user assigned và outcome từ bảng đơn

Ví dụ PostgreSQL giả định schema:

- `experiment_assignments(experiment_id, user_id, variant, assigned_at, eligible_pre, is_test_pre, is_bot_pre)`.
- `rental_orders(order_id, user_id, completed_at, status, is_test)`.

SQL sau dùng **assignment frame** và `EXISTS`; không dùng `INNER JOIN` với đơn vì sẽ làm biến mất người **không completed**.

~~~sql
-- SQL minh họa: phải kiểm tra schema, dữ liệu maturity và snapshot thực.
-- Cửa sổ assignment là [01/10, 15/10) giờ Asia/Ho_Chi_Minh.
WITH assigned AS (
    SELECT
        a.user_id,
        a.variant,
        a.assigned_at
    FROM experiment_assignments AS a
    WHERE a.experiment_id = 'checkout_confirmation_v2_oct2026'
      AND a.assigned_at >= TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND a.assigned_at <  TIMESTAMPTZ '2026-10-15 00:00:00+07'
      AND a.eligible_pre = TRUE
      AND a.is_test_pre = FALSE
      AND a.is_bot_pre = FALSE
      AND a.variant IN ('A', 'B')
),
user_outcome AS (
    SELECT
        a.user_id,
        a.variant,
        CASE WHEN EXISTS (
            SELECT 1
            FROM rental_orders AS o
            WHERE o.user_id = a.user_id
              AND o.status = 'COMPLETED'
              AND o.is_test = FALSE
              AND o.completed_at >= a.assigned_at
              AND o.completed_at <
                  a.assigned_at + INTERVAL '14 days'
        ) THEN 1 ELSE 0 END AS completed_14d
    FROM assigned AS a
)
SELECT
    variant,
    COUNT(*) AS assigned_n,
    SUM(completed_14d) AS completed_n,
    ROUND(
        100.0 * SUM(completed_14d) / NULLIF(COUNT(*), 0),
        2
    ) AS completed_rate_pct
FROM user_outcome
GROUP BY variant
ORDER BY variant;
~~~

### SQL này chưa tự chứng minh mọi điều kiện đã đạt

Trước khi dùng kết quả:

1. **Kiểm tra riêng** `experiment_assignments` có **một assignment hợp lệ/user/experiment**. SQL minh họa **không khử trùng**; nếu có trùng, phải sửa nguồn hoặc quy tắc đã được phê duyệt, **không dùng `DISTINCT` tùy ý** che lỗi.
2. `eligible_pre`, `is_test_pre`, `is_bot_pre` thực sự được **đóng băng theo thông tin trước assignment**.
3. Một user phân bổ B không bị mất chỉ vì không có log exposure B.
4. Bảng đơn đầy đủ tới **hết cửa sổ 14 ngày của user cuối**, cộng độ trễ nguồn.
5. `EXISTS` bảo đảm **mỗi user tối đa đóng góp 1** vào tử số completed.
6. Nếu order gắn với nhiều user hoặc attribution phức tạp, phải dùng quy tắc nghiệp vụ thực tế.
7. `completed_at` là timestamp đúng đơn vị; kiểm tra timezone và định nghĩa `COMPLETED`.
8. Tổng assignment theo A/B, số user đủ maturity và SRM được đối soát trước khi dùng để kết luận.

Đặc biệt, việc code đi từ assignment sang đơn giúp **giữ người không có đơn**; nó không tự xác nhận nguồn đã đồng bộ 100%.

## 29. Những tình huống phải thay đổi protocol hoặc coi kết quả là exploratory

### 29.1. Cỡ mẫu thiếu sau 14 ngày

Nếu chỉ có 1.800 người/nhánh thay vì ~3.500, đừng tự đổi MDE thành “+5 pp để bảo đảm power”, rồi gọi kết quả đạt yêu cầu cũ.

**Cách đúng:** báo thực tế thiếu power, CI rộng, cân nhắc thí nghiệm mới hoặc phân tích bổ sung được ghi là khám phá.

### 29.2. Gián đoạn kỹ thuật ngày thứ tư

Nếu B lỗi nghiêm trọng và rollback toàn bộ, nhánh B không còn nhận treatment như định nghĩa suốt lịch. Phải ghi **lịch sử policy và exposure**, đánh giá estimand thực sự, không xóa ngày lỗi rồi tính như không có gì xảy ra.

### 29.3. Thay metric sau khi thấy p

Ban đầu `completed_14d`, sau đó đổi sang `checkout_click_1d` vì p nhỏ. Đây là **đổi câu hỏi xác nhận theo dữ liệu**. KPI mới có thể báo **exploratory**, cần thử nghiệm riêng nếu muốn xác nhận.

### 29.4. Loại người không mở giao diện

Nếu B khiến người dùng dễ rời đi hơn và nhóm chỉ giữ những người đã mở, phần hại của B có thể bị loại khỏi mẫu. So per-protocol không còn được đảm bảo bởi randomization.

### 29.5. Đọc một phân khúc đã “thắng”

Nếu thử 20 phân khúc và chỉ nhóm khách cũ có p nhỏ, phải nêu **20 cơ hội lựa chọn** và điều chỉnh/kiểm chứng theo mục tiêu. Không dùng một p cá biệt để tuyên bố “B chắc chắn tốt nhất cho khách cũ”.

### 29.6. Giữ nguyên số liệu nhưng đổi thời điểm chốt

Nếu snapshot mới được chọn vì B nhìn tốt hơn, đó là một dạng **data-dependent analysis timing**. Chỉ dời freeze do **quy tắc chất lượng nguồn độc lập với hiệu ứng**, ghi rõ ngày, lý do và cả các sai khác dữ liệu.

### 29.7. Guardrail có p>0,05 nên an toàn?

Một guardrail không có ý nghĩa thống kê **không chứng minh không có tác hại**. Nếu quyết định cần bảo đảm mức tăng lỗi thanh toán **không vượt một biên**, nên lập kế hoạch **non-inferiority/safety margin** hoặc tiêu chí rủi ro khác phù hợp, không dùng “không bác bỏ” như bằng chứng tương đương.

## 30. Template pre-analysis plan có thể điền ngay

~~~text
EXPERIMENT PROTOCOL — DỰ THẢO
experiment_id:
protocol_version:
owner_product:
owner_analytics:
approved_at:
last_revision_at:
reason_for_revision:

1. BUSINESS QUESTION / ESTIMAND
- User/business decision:
- Target population:
- Assignment unit:
- Treatment definition:
- Counterfactual/control:
- Main estimand and direction B-A:

2. ENROLLMENT / ELIGIBILITY
- Start assignment (timezone):
- Stop assignment (timezone):
- Randomization ratio and implementation:
- Stable ID / sticky assignment:
- Pre-random eligibility criteria:
- Pre-random exclusions (with sources):
- Rule for duplicate/conflicting assignments:

3. OUTCOME / FOLLOW-UP
- Primary KPI, grain, numerator, denominator:
- Outcome window and boundary [start,end):
- Required event states/source:
- Latest outcome maturity timestamp:
- Expected ingestion lag / data freeze rule:
- Missingness and late data handling:

4. STOPPING / SAFETY
- Fixed horizon or valid sequential design:
- Number and timing of confirmatory looks:
- Early safety/quality stop triggers:
- Incident/rollback owner and logging:
- Rule for underpowered traffic:
- Resumption or follow-up after pause:

5. ANALYSIS
- H0 / H1, sidedness and alpha:
- Power/MDE and calculation assumptions:
- Primary statistical test:
- Effect scale and confidence interval method:
- ITT set and analysis exclusions:
- Covariates, strata and missing-data sensitivity:
- Confirmatory family / multiplicity plan:
- Exploratory segmentation and reporting labels:
- SRM/data quality thresholds:

6. DECISION / REPORTING
- Primary effect and CI criteria:
- Practical business threshold and costs:
- Guardrails and safety criteria:
- Reporting table / flow of users:
- Generalizability and limitations:
- Sign-off owners and rollout/rollback plan:
- Frozen dataset version / SQL/Python/R version:
~~~

**Cách sử dụng:** phần template là một **hợp đồng triển khai và suy luận**. Đừng điền “theo thực tế phát sinh” cho các mục quan trọng như `alpha`, `sidedness`, `exclusion` hoặc `stop`. Nếu phải có ngoại lệ, phải nêu cách quản trị **trước**.

## 31. Mẫu bản kết luận cuối và phần deviation log

### 31.1. Báo cáo xác nhận khi protocol được tuân thủ

> “Thử nghiệm giả định đã phân bổ 3.500 user cho A và 3.500 user cho B trong cửa sổ tuyển 01–14/10/2026, với mỗi user có đủ 14 ngày theo dõi và dữ liệu nguồn đã được xác nhận hoàn chỉnh sau độ trễ 48 giờ. Theo phân tích ITT đã đăng ký, tỷ lệ có ít nhất một đơn COMPLETED là **700/3.500 = 20%** ở A và **805/3.500 = 23%** ở B. Chênh lệch quan sát B−A **+3 điểm phần trăm**; kiểm định z hai phía cho p-value xấp xỉ **0,0023**, CI Newcombe 95% khoảng **+1,07 đến +4,93 điểm phần trăm**. Dưới các giả định của thí nghiệm, bằng chứng ủng hộ khác biệt so với 0 theo phương pháp chính. Tuy nhiên, kết quả **không tự chứng minh** hiệu ứng thật tối thiểu +3 điểm phần trăm hoặc quyết định triển khai; cần đối chiếu guardrails, chi phí, SRM, QA và tính khái quát hóa.”

### 31.2. Nếu protocol bị sai lệch

Một bảng deviation log nên gồm:

| Trường | Nội dung |
| --- | --- |
| `deviation_id` | Mã sự cố/thay đổi |
| `planned_rule` | Quy tắc đã chốt |
| `what_happened` | Đã khác thế nào, bao nhiêu user/kỳ |
| `first_detected_at` | Thời điểm phát hiện |
| `outcome_blinded_at_decision` | Khi quyết định thay đổi, người duyệt đã thấy hiệu ứng chưa? |
| `analysis_impact` | Tác động đến estimand, loại trừ, mức lỗi, nguồn |
| `resolution` | Sửa nguồn, rollback, dời freeze, hay kết thúc thử nghiệm |
| `confirmatory_status` | Còn được coi là xác nhận theo kế hoạch hay chuyển exploratory? |
| `owner_approval` | Người chịu trách nhiệm duyệt |

**Không nên xóa deviation khi kết quả vẫn có p nhỏ.** Tính minh bạch về sai lệch là một phần của độ tin cậy nghiên cứu.

## 32. Bài tập thực hành: chốt quy tắc trước khi nhìn outcome

### Đề bài

Dùng đúng **protocol và bộ đếm giả định** của bài này, trừ khi câu hỏi chỉ rõ tình huống khác. Không tự cộng thêm các cohort hoặc dữ liệu từ ví dụ ngoài bài.

1. Viết estimand và \(H_0/H_1\) của KPI chính. Treatment ở đây là **được gán** hay **đã thực sự xem** giao diện?
2. Khi nào bắt đầu, ngừng assignment và sớm nhất được xem xét freeze? Vì sao ba mốc khác nhau?
3. Vì sao user vào ngày 14/10 không thể được gán outcome 0 chỉ vì chưa completed tại ngày 15/10?
4. Nêu bốn tiêu chí đủ điều kiện nên được xác định **trước random**.
5. Nêu ba lý do **không được loại user sau random** để làm mẫu số B nhỏ hơn.
6. Một user A tạo ba đơn completed. Tử số KPI của nhánh A tăng bao nhiêu?
7. Phân tích ITT tính 200 user B không mở giao diện như thế nào?
8. Đề xuất hai KPI guardrail ở cấp **mọi user được phân bổ** thay vì chỉ người checkout.
9. Khi kiểm định fixed-horizon, có nên dừng ngày 4 vì p=0,03? Giải thích.
10. Nếu B gây lỗi thanh toán nghiêm trọng ngày 4, có được pause không? Kết quả trước đó còn tự được coi là confirmatory không?
11. Đặt baseline 20%, MDE +3 pp, alpha hai phía 5%, power 80%, tỷ lệ A/B 1:1. Cỡ mẫu kế hoạch vào khoảng bao nhiêu mỗi nhánh?
12. Nếu traffic thực tế là 250 user đủ điều kiện/nhánh/ngày, 14 ngày có khoảng bao nhiêu user/nhánh?
13. Nếu đến cuối 14 ngày chỉ có 1.800/nhánh, có được kéo dài vì đang thấy p=0,051 không?
14. Từ 700/3.500 và 805/3.500, tính \(\hat p_A,\hat p_B,\hat\Delta\) theo pp và hiệu ứng tương đối.
15. Tính tỷ lệ pooled và sai số chuẩn null của kiểm định hai tỷ lệ.
16. Khoảng Newcombe xấp xỉ [+1,07; +4,93] pp chứng minh chắc hiệu ứng thật đạt +3 pp hay không?
17. Tại sao “B có p<0,05” không đồng nghĩa “B an toàn hơn A”?
18. Nếu có 10 phân khúc và chỉ công bố ba p nhỏ, thiếu điều gì trong kế hoạch phân tích?
19. Khi A có 2.800 assigned và B 4.200, kiểm tra gì trước khi đọc outcome?
20. Tại sao `INNER JOIN` từ assignment sang orders có thể làm sai mẫu số?
21. “Không có event completed” và “event chưa đồng bộ” khác nhau thế nào?
22. Cho một quy tắc chọn mẫu sau treatment có khả năng làm méo kết quả, và viết lại theo ITT.
23. Nếu randomization thực hiện theo từng cửa hàng, có thể dùng kiểm định user độc lập như trong code không?
24. Nêu tối thiểu tám trường cần có trong một pre-analysis plan.
25. Viết báo cáo ngắn khoảng 120–180 từ nêu lịch, KPI, ITT, kết quả giả định, CI, guardrails và giới hạn.

### Tự đối chiếu

1. \(\Delta=p_B-p_A\) là tác động của **assignment B so với A** lên completed trong 14 ngày; \(H_0:\Delta=0,\ H_1:\Delta\ne0\), hai phía.
2. Tuyển **01/10/2026 00:00**, ngừng **15/10/2026 00:00**, freeze sớm nhất **31/10/2026 00:00** nếu nguồn hoàn chỉnh; vì user cuối cần 14 ngày outcome và 48 giờ đồng bộ.
3. Người ấy chưa có **14 ngày đầy đủ**; outcome còn **immature**, không phải thất bại.
4. Ví dụ: user ID hợp lệ, không test/internal, không bot theo quy tắc pre, thuộc vùng triển khai, phiên bản thiết bị đủ điều kiện.
5. Không loại vì không mở B, không mua, hủy đơn, hoặc lỗi thanh toán; đây là hành vi/outcome sau random, loại sẽ phá so sánh ITT.
6. **Một** user completed; numerator tăng **1**, không tăng 3.
7. Vẫn trong **n_B**, theo assignment gốc; ghi `exposure=0` nếu log cho thấy không mở, nhưng không đổi nhánh.
8. Ví dụ `payment_error_user_14d`, `cancelled_user_14d`, `support_contact_user_14d`; mẫu số là user assigned.
9. **Không.** P=0,03 trong lịch fixed-horizon không phải ngưỡng dừng được đăng ký; peeking làm sai kiểm soát lỗi nếu dừng theo kết quả.
10. **Có**, phải bảo vệ người dùng, ghi incident và đánh giá lại protocol; không tự tuyên bố test vẫn xác nhận hợp lệ.
11. Xấp xỉ **2.950 user/nhánh** theo công thức hoạch định cho hiệu ứng 3 pp và giả định nêu.
12. \(250\times14=\boxed{3.500}\) user/nhánh.
13. **Không**, vì p đang nhìn là một lựa chọn dừng theo dữ liệu. Báo thiếu power, cân nhắc một thử nghiệm mới hoặc dùng một quy tắc đã chốt trước nếu có.
14. A **20%**, B **23%**, \(\hat\Delta=+3\) pp, tăng tương đối **15%** so với A.
15. \(1505/7000=0,215\); \(SE_0\approx0,00982\); \(z\approx3,055\), p hai phía khoảng **0,0023**.
16. **Không**. CI còn chứa các hiệu ứng **nhỏ hơn 3 pp**, nên chưa bảo đảm lợi ích tối thiểu 3 pp theo tiêu chí ngưỡng ấy.
17. KPI chính là completed; an toàn cần guardrail, sự cố vận hành và các ngưỡng rủi ro riêng.
18. Cần khai báo **họ kiểm định, vai trò exploratory/confirmatory**, điều chỉnh multiplicity và toàn bộ test đã thực hiện, tránh cherry-picking.
19. Kiểm tra **SRM**, randomization ratio thực, lỗi routing, missing assignment, sticky và filter không cân; không cắt cho bằng.
20. Người không có đơn completed sẽ mất khỏi join; mẫu số phải giữ **mọi user assigned** trong ITT.
21. Vắng event khi **nguồn hoàn chỉnh và cửa sổ trưởng thành** có thể là 0; thiếu do pipeline lag phải để unresolved và QA.
22. Ví dụ sai: chỉ giữ người đã xem B. Đúng: giữ toàn bộ user assigned B, kể cả chưa xem.
23. **Không mặc định**; cần phương pháp theo **cluster assignment** và số cửa hàng đủ cho inference.
24. Ví dụ: ID/owner/version, estimand, assignment unit, eligibility, exclusions, cửa sổ tuyển, stop/freeze, KPI/cửa sổ outcome, n/MDE/power, H0/H1/alpha/test/CI, guardrails, SRM/missing, decision policy.
25. Bản đạt cần nói mốc dừng và maturity, ITT 3.500/3.500, 700 vs 805 completed, +3 pp, p~0,0023 và CI Newcombe [+1,07; +4,93] pp, đồng thời chưa khẳng định chắc vượt ngưỡng kinh doanh hoặc an toàn nếu chưa QA/guardrails.

## 33. Checklist bàn giao protocol trước ngày chạy

~~~text
CÂU HỎI VÀ ĐƠN VỊ PHÂN TÍCH
[ ] Estimand và quyết định kinh doanh được viết rõ.
[ ] Phân biệt assignment, exposure, click và actual treatment.
[ ] Chọn đúng randomization unit và stable ID.
[ ] Cờ outcome có đúng một giá trị trên mỗi user?
[ ] Quần thể và vùng được xác định trước khi random.

TẬP NGƯỜI / EXCLUSIONS
[ ] Pre-random eligibility có nguồn, logic, thời điểm và owner.
[ ] Không loại người chỉ vì không mở trang, không mua hoặc hủy.
[ ] User duplicate/conflicting assignment được audit.
[ ] Pre vs post-treatment covariates và exclusions được phân biệt.
[ ] ITT là phân tích xác nhận chính, exposed chỉ là QA/vận hành.
[ ] Mọi ngoại lệ và số user theo A/B được báo minh bạch.

LỊCH DỪNG VÀ CHỐT DỮ LIỆU
[ ] Start/stop assignment có mốc tuyệt đối và timezone.
[ ] Có tối thiểu chu kỳ thời gian phù hợp với hành vi nghiệp vụ.
[ ] Không xem p rồi quyết định gia hạn hoặc dừng sớm.
[ ] Outcome maturity 14 ngày được tính theo từng user.
[ ] Ingestion lag và điều kiện snapshot completeness được nêu.
[ ] Safety/quality stops có ngưỡng, owner và runbook riêng.
[ ] Quy tắc thiếu traffic được chốt trước khi thấy hiệu ứng.
[ ] Nếu sequential, dùng thiết kế alpha-spending/always-valid hợp lệ.
[ ] Thời gian pause, rollback, tiếp tục có incident/deviation log.

KẾ HOẠCH THỐNG KÊ
[ ] Baseline, MDE, alpha, power, ratio và cỡ mẫu có căn cứ.
[ ] Primary KPI, numerator, denominator, grain và window rõ.
[ ] H0/H1, sidedness, kiểm định, CI và effect scale đã chốt.
[ ] Có định nghĩa guardrails và ngưỡng chấp nhận rủi ro.
[ ] Multiplicity được tính nếu có nhiều tuyên bố xác nhận.
[ ] Các phân tích phân khúc khám phá không bị gắn nhãn confirmatory.
[ ] Không coi p>alpha của guardrail là chứng minh an toàn.

DỮ LIỆU VÀ QA
[ ] Kiểm tra SRM theo tỷ lệ randomization đã cấu hình.
[ ] Gán nhánh sticky across sessions/devices.
[ ] Giữ assignment frame; không INNER JOIN làm mất user không mua.
[ ] Event COMPLETED đúng trạng thái, timestamp và cửa sổ.
[ ] Xử lý missing/late events khác với zero outcome.
[ ] Lưu frozen data_as_of, metric definition và code version.
[ ] Đối soát số user A/B, completed, không completed và duplicates.

BÁO CÁO / RA QUYẾT ĐỊNH
[ ] Báo đầy đủ n, x, rates, lift pp, relative lift, CI và p.
[ ] Diễn giải rõ MDE không tự là ngưỡng được chứng minh.
[ ] Có QA, guardrails, chi phí, ảnh hưởng tiêu cực và external validity.
[ ] Có protocol version, deviation log và sign-off.
[ ] Phân biệt quyết định an toàn ngay với quyết định hiệu quả thống kê.
[ ] Không đưa kết luận ra mắt dựa riêng một p-value.
~~~

**Ghi nhớ:** Một A/B test đáng tin không bắt đầu bằng câu “p bao nhiêu?” mà bắt đầu bằng **ai được phân bổ, khi nào dừng, ai được giữ trong mẫu số và kiểm định nào đã được chốt trước khi nhìn kết quả**. Với ví dụ giả định này, phân bổ kết thúc **15/10/2026**, nhưng outcome 14 ngày và độ trễ nguồn đòi chờ đến **ít nhất 31/10/2026** mới xét freeze; **mọi user assigned hợp lệ ở lại ITT**, kể cả người không mở B hay không mua. Khi có sự cố an toàn phải xử lý ngay, nhưng không được dùng một lần dừng theo sự cố hoặc theo p-value để giả vờ thí nghiệm đã hoàn tất như kế hoạch. Kết quả thống kê, chi phí và KPI bảo vệ phải cùng được xét trước khi triển khai.
