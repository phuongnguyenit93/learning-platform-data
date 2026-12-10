# Đặt mục tiêu mức dịch vụ (SLO) cho chất lượng dữ liệu

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **chỉ số mức dịch vụ (SLI)**, **mục tiêu mức dịch vụ (SLO)**, **thỏa thuận mức dịch vụ (SLA)** và **ngân sách lỗi (error budget)** trong ngữ cảnh chất lượng dữ liệu.
2. Chuyển nhu cầu của người dùng dữ liệu thành **SLO đo được**, có đúng đơn vị, tử số, mẫu số, phạm vi, nguồn chuẩn và thời hạn.
3. Chọn mục tiêu phù hợp cho sáu chiều chất lượng: **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.
4. Giải thích tác động của **ảnh chụp, phân vùng, cửa sổ thời gian, dữ liệu đến muộn, bản ghi trùng và tập dữ liệu không có quan sát** lên kết quả SLO.
5. Tính tỷ lệ đạt, số lỗi được phép, ngân sách lỗi đã sử dụng và tốc độ tiêu hao ngân sách lỗi.
6. Triển khai phép đo bằng **PostgreSQL**, đánh giá mục tiêu bằng **Java 17** và thiết kế quy trình cảnh báo, xử lý khi SLO có nguy cơ vi phạm.

## 1. SLO giúp trả lời câu hỏi gì?

Trong module **DATA_QUALITY**, việc một bảng có đúng kiểu dữ liệu hoặc vượt qua một số kiểm tra schema chưa đủ để kết luận bảng đó đáng tin. Người dùng cần biết dữ liệu có **đủ, hợp lệ, chính xác, nhất quán, không trùng ngoài dự kiến và kịp thời** để thực hiện một quyết định hay quy trình cụ thể.

Ví dụ, hệ thống thanh toán phải cung cấp số liệu cho hai nhóm:

- **Kế toán** cần đủ các giao dịch đã ghi sổ và đúng số tiền trước khi kết sổ.
- **Vận hành** cần sự kiện thanh toán xuất hiện trong dashboard nhanh để phát hiện sự cố.

Một chỉ số “99% bản ghi hợp lệ” không tự trả lời các câu hỏi: 1% lỗi nằm ở cột nào; đã thiếu giao dịch ở nguồn chưa; có giao dịch tiền lớn nào sai không; dashboard nhận được sự kiện sau 5 phút hay 5 giờ?

**SLO (Service Level Objective)** là **mục tiêu định lượng, có thời hạn và phạm vi rõ ràng** cho chất lượng dịch vụ cung cấp dữ liệu. Trong ngữ cảnh này, SLO thể hiện mức chất lượng mà người sử dụng cần để có thể tin cậy vào sản phẩm dữ liệu.

Ví dụ:

> Trong cửa sổ 30 ngày liên tục, **ít nhất 99,9% event ID kỳ vọng từ manifest nguồn** phải xuất hiện tại tầng phục vụ **không quá 15 phút kể từ event time**, tính trên các sự kiện đã đủ thời gian để đánh giá.

Đây là một mục tiêu có thể đo được nếu nguồn kỳ vọng đáng tin, event ID và mốc thời gian được định nghĩa nhất quán, đồng thời hệ thống ghi nhận được thời điểm nhận đầu tiên.

### Vì sao không đặt một SLO chung cho toàn bộ hệ thống?

Một bảng có thể đạt 99,99% ở chiều **hợp lệ** nhưng vẫn thiếu sự kiện; có thể **đầy đủ** nhưng ghi tiền sai, hoặc cập nhật đầy đủ sau nhiều giờ và trượt SLA về độ trễ. Một điểm tổng hợp có thể che giấu lỗi ở dữ liệu trọng yếu (*critical data element — CDE*).

Vì vậy, hãy định nghĩa **một tập nhỏ các SLO gắn với nhu cầu sử dụng** và những rủi ro quan trọng nhất. Điểm chất lượng tổng có thể dùng để quan sát xu hướng, nhưng không thay thế các ngưỡng riêng ở CDE hoặc quy tắc không chấp nhận lỗi nghiêm trọng.

## 2. Phân biệt SLI, SLO, SLA và error budget

| Thuật ngữ | Vai trò | Ví dụ trong DATA_QUALITY |
|---|---|---|
| **SLI — Service Level Indicator** | Phép đo thực tế cho một khía cạnh dịch vụ dữ liệu | Tỷ lệ event ID kỳ vọng đến đích trong vòng 15 phút |
| **SLO — Service Level Objective** | Mục tiêu đặt trên SLI và cửa sổ đánh giá | SLI trên phải đạt **≥ 99,9% trong 30 ngày** |
| **SLA — Service Level Agreement** | Cam kết/thỏa thuận giữa các bên, có thể quy định hậu quả khi không đạt | Hợp đồng với bên tiêu thụ yêu cầu báo cáo sẵn sàng trước một giờ cụ thể |
| **Error budget — ngân sách lỗi** | Phần lỗi tối đa được chấp nhận theo SLO trong một kỳ | Với SLO 99,9%, cho phép tối đa **0,1% đơn vị đủ điều kiện** không đạt |

**SLI là số đo; SLO là ngưỡng mục tiêu cho số đo.** SLA có thể dùng SLO làm cơ sở nhưng thường còn có điều khoản trách nhiệm, phạm vi ngoại lệ và cách xử lý khi vi phạm. Đừng tự gọi một SLO nội bộ là SLA nếu chưa có thỏa thuận tương ứng.

Ngân sách lỗi giúp biến câu hỏi “chỉ số đang xanh hay đỏ?” thành câu hỏi vận hành: **“Còn bao nhiêu khả năng chịu lỗi trong kỳ, lỗi đang xảy ra nhanh tới đâu và cần ưu tiên sửa việc gì?”**

### Một SLI tốt cần có những thuộc tính nào?

Một SLI nên:

- **Gắn với người tiêu thụ**: phản ánh trải nghiệm hoặc quyết định thật, ví dụ dữ liệu đã sẵn sàng trước giờ chốt.
- **Có định nghĩa phép đếm**: sự kiện, giao dịch, khóa khách hàng, partition hay cửa sổ; mỗi đơn vị có thể được đếm một lần theo quy tắc rõ ràng.
- **Có mẫu số không che lỗi**: nếu đo đầy đủ, mẫu số phải đến từ **nguồn kỳ vọng**, không chỉ các hàng đã đến.
- **Có thời điểm và cửa sổ**: thời gian sự kiện, thời gian nạp, snapshot, 30 ngày liên tục hay kỳ ngày nghiệp vụ.
- **Có cách đối chứng**: nguồn chuẩn khi đo accuracy, manifest khi đo coverage, chính sách watermark khi đánh giá dữ liệu đến muộn.
- **Có owner và hành động**: có ai theo dõi, điều tra và quyết định giữ hay công bố dữ liệu.

## 3. Thiết kế SLO bắt đầu từ nhu cầu sử dụng

Giả sử doanh nghiệp vận hành hệ thống đặt hàng và thanh toán.

### 3.1. Từ quyết định đến CDE và SLI

| Người dùng và nhu cầu | CDE hoặc đối tượng trọng yếu | Tác động khi sai | SLI phù hợp |
|---|---|---|---|
| Kế toán: xác nhận quyết toán cuối ngày | `payment_id`, `settled_amount_vnd`, `currency` | Tổng thanh toán sai, ghi nhận sai kỳ | Tỷ lệ giao dịch đã đối soát đúng với sổ cái; số giao dịch chưa phân xử |
| Vận hành: phát hiện gián đoạn trong 15 phút | `event_id`, `event_at`, thời điểm ingest | Dashboard không phản ánh sự cố kịp thời | Tỷ lệ ID nguồn đến đích không quá 15 phút |
| Chăm sóc khách hàng: tra cứu đơn hàng | `order_id`, `customer_id`, `status` | Trả lời sai trạng thái hoặc không tìm được đơn | Tỷ lệ đơn có khóa/khách hàng hợp lệ; nhất quán trạng thái |
| Nhóm giao hàng: xử lý đơn đã xác nhận | `shipment_id`, `shipping_address_id` | Giao sai hoặc không giao được | Tỷ lệ đơn đã giao có ánh xạ vận chuyển hợp lệ và kiểm chứng được |

Các tên bảng và ngưỡng trong bài là **ví dụ đào tạo**, không phải chính sách áp dụng tự động cho mọi tổ chức.

### 3.2. Mẫu câu phát biểu SLO

> Với **[tập dữ liệu + người dùng/mục đích]**, trong **[cửa sổ đánh giá]**, ít nhất **[mục tiêu]** của **[đơn vị trong mẫu số]** phải **[điều kiện đạt]**, được quan sát tại **[mốc phiên bản/cutoff]** và xác minh bằng **[nguồn chuẩn hoặc quy tắc]**.

Ví dụ đầy đủ:

> Trong 30 ngày liên tục, ít nhất 99,9% **event ID phân biệt theo manifest nguồn đã hoàn tất** phải có **lần tiếp nhận đầu tiên tại đích không quá 15 phút sau event time**, tại các lần đo sử dụng nguồn và đích có cùng kỳ nghiệp vụ.

Ví dụ chưa đủ định nghĩa:

> Dữ liệu luôn phải tốt hơn 99,9%.

Câu thứ hai không nêu chiều chất lượng, cách đo, loại lỗi, mẫu số, thời gian, thời điểm dữ liệu đủ điều kiện hay hệ thống đối chứng nên không thể triển khai hoặc kiểm toán nhất quán.

## 4. Chọn SLI và SLO cho sáu chiều chất lượng

Các chiều chất lượng không đồng nghĩa với nhau. Đặc biệt, **hợp lệ không chứng minh chính xác**, **đầy đủ trường không chứng minh đầy đủ sự kiện**, và **dữ liệu có mặt cuối kỳ không chứng minh đã đến đúng hạn**.

| Chiều | SLI gợi ý | Mẫu số | Điều kiện/rủi ro cần nêu |
|---|---|---|---|
| **Đầy đủ** | Tỷ lệ ID sự kiện kỳ vọng đã tới đích vào cutoff | Số ID kỳ vọng từ manifest nguồn đã xác minh | Nguồn có đầy đủ ID không, cutoff đã qua thời gian cho phép chưa? |
| **Hợp lệ** | Tỷ lệ bản ghi tuân thủ quy tắc nghiệp vụ | Số bản ghi thuộc phạm vi áp dụng | Định nghĩa NULL là lỗi đầy đủ hay tính chung vào lỗi bắt buộc? |
| **Chính xác** | Tỷ lệ giao dịch khớp giá trị nguồn chuẩn | Số giao dịch đã ghép, có thể xác minh được | Phải đo riêng giao dịch thiếu/không xác minh được; nguồn chuẩn cần độc lập |
| **Nhất quán** | Tỷ lệ cặp dữ liệu hoặc bản ghi thỏa ràng buộc | Số đơn vị đủ điều kiện kiểm tra ràng buộc | Chờ cửa sổ đồng bộ/hội tụ; thống nhất phiên bản các hệ thống |
| **Duy nhất** | Tỷ lệ khóa nghiệp vụ có đúng một bản ghi hiện hành | Số khóa phân biệt hợp lệ trong bảng hiện hành | Grain rõ ràng; trùng trong event log khác với trùng trạng thái hiện hành |
| **Kịp thời** | Tỷ lệ ID kỳ vọng được tiếp nhận trước hạn | Số ID nguồn đã đủ thời gian đánh giá | Mất hoàn toàn, đến muộn, event time và ingest time phải được phân biệt |

### 4.1. Đầy đủ: mẫu số phải đến từ nguồn kỳ vọng

Nếu nguồn phát 1.000 `event_id` nhưng đích chỉ nhận 990 ID, phép đo độ đầy đủ nguồn–đích là **990/1.000 = 99%** khi manifest đã hoàn chỉnh. Đếm 990 bản ghi ở đích và thấy 990 bản ghi đều có `customer_id` chỉ chứng minh **trường customer_id đầy đủ trên phần đã nhận**, không chứng minh đủ sự kiện nguồn.

Nếu chưa biết tổng số nguồn kỳ vọng vì nguồn vẫn phát dữ liệu, đánh dấu kết quả **chưa đủ điều kiện kết luận** và theo dõi tiến độ riêng; không tự gán 100%.

### 4.2. Hợp lệ: tách kiểm tra kỹ thuật và nghiệp vụ

Ví dụ kiểm tra `amount_vnd >= 0` chỉ có ý nghĩa khi bảng chứa giao dịch phải dương; ở bảng hoàn tiền, số âm có thể hợp lệ. Quy tắc `customer_id IS NOT NULL` đo **đầy đủ**, còn `customer_id` tồn tại trong danh mục hợp lệ có thể thuộc **hợp lệ** hoặc **nhất quán** tùy định nghĩa.

Có thể đặt SLO cho **tỷ lệ bản ghi vượt qua tất cả quy tắc bắt buộc**, nhưng phải lưu kết quả từng quy tắc để tìm nguyên nhân, tránh chỉ có một điểm tổng.

### 4.3. Chính xác: cần nguồn chuẩn

Một giao dịch có `amount_vnd = 100000` là số nguyên dương hợp lệ nhưng vẫn có thể khác số tiền thực. Muốn đo chính xác cần nguồn có thẩm quyền, ví dụ sổ cái đã ghi nhận, và so sánh đúng **tiền tệ, chiết khấu, phí, hoàn tiền, ngày hiệu lực**.

Không nên đặt SLO “99,99% chính xác” dựa hoàn toàn vào một mẫu 100 giao dịch mà không nêu bất định. Ngược lại, nếu 100% giao dịch có thể đối soát tự động, nên đo đầy đủ các giao dịch trọng yếu và tách riêng **không khớp**, **thiếu** và **chưa thể đối soát**.

### 4.4. Nhất quán: lưu chính sách hội tụ

Một đơn `status = 'PAID'` nhưng `paid_at` tạm thời NULL có thể bình thường nếu có khoảng đồng bộ được phê duyệt. SLO cần nêu **sau bao lâu** trạng thái và thời điểm thanh toán phải đồng nhất. Kiểm tra ngay lập tức có thể tạo nhiều cảnh báo sai, còn chờ quá lâu có thể che lỗi thực.

### 4.5. Duy nhất: xác định đúng grain

Trong bảng `orders_current`, một `order_id` có thể được quy định chỉ có **một hàng hiện hành**. Trong `order_events`, cùng `order_id` có nhiều sự kiện hợp lệ; phải kiểm tra duy nhất theo `event_id` hoặc khóa sự kiện thích hợp.

Để đánh giá chất lượng theo **khóa**, một định nghĩa rõ là:

\[
SLI_{\mathrm{unique}} =
\frac{\text{số khóa hợp lệ xuất hiện đúng một lần}}
{\text{số khóa hợp lệ phân biệt đã quan sát}}
\]

Khóa NULL/rỗng là lỗi đầy đủ/hợp lệ riêng. Một mục tiêu uniqueness đo theo **khóa** không thể thay cho **tỷ lệ hàng dư**, vì số hàng dư có thể rất khác số khóa bị trùng.

### 4.6. Kịp thời: có mặt đúng lúc cho người dùng

Một bản ghi có thể được nạp sau 70 phút, rồi có mặt trong bảng cuối ngày. Nó có thể đạt **coverage cuối ngày** nhưng trượt SLO **đến trong vòng 15 phút**. Với sản phẩm báo cáo, cần phân biệt:

- **Ingest latency:** `ingested_at - event_at`.
- **Processing latency:** `processed_at - ingested_at`.
- **Publication latency:** từ event time đến lúc thông tin thực sự sẵn sàng cho người dùng.
- **Freshness:** tại thời điểm quan sát, dữ liệu công bố đã cập nhật tới mốc nào.

Các chỉ số này phục vụ các mục tiêu khác nhau. Không dùng `MAX(ingested_at)` của bảng đích làm bằng chứng rằng nguồn không có sự kiện chưa tới.

## 5. Bản đặc tả SLO có thể triển khai

Mỗi SLO nên có một **hợp đồng đo lường** (*measurement contract*) để nhóm dữ liệu, nhóm vận hành và người tiêu thụ hiểu cùng một con số.

Ví dụ minh họa cho một SLO về độ kịp thời và đầy đủ ở tầng tiếp nhận:

~~~yaml
slo_id: DQ-PAY-INGEST-01
name: Source-to-target timely delivery
owner: Data Platform Owner
consumer: Operations Dashboard
dimension: TIMELINESS
related_dimension: COMPLETENESS
dataset: order_events_raw
grain: [business_date, event_id]
population: finalized source manifest events for eligible days
event_time_column: source_manifest.event_at
arrival_time_column: order_events_raw.ingested_at
eligibility: event_at <= observation_cutoff - 15 minutes
window: rolling_30_days
target_ratio: 0.999
good_event: first valid arrival is between event_at and event_at + 15 minutes
denominator: distinct eligible source event IDs
numerator: eligible source IDs satisfying good_event
missing_policy: missing in target counts as not good
duplicate_policy: first arrival for timeliness; duplicates checked separately
invalid_timestamp_policy: not good; investigate clock skew
time_zone: Asia/Ho_Chi_Minh for business_date
result_states: [PROVISIONAL, FINAL, NO_DATA]
alert_owner: Data Platform On-call
~~~

**Đây là cấu hình minh họa, không phải YAML dùng để điều khiển module hay thay metadata bài học.** Khi áp dụng, bổ sung tên source, phiên bản manifest, mốc final, cách xử lý ID bị hủy, phép đối soát và chính sách sửa số liệu lịch sử.

### Những câu hỏi cần trả lời trước khi chốt SLO

1. **Ai cần dữ liệu?** Một SLO cho quyết toán và một SLO cho dashboard có thể khác nhau.
2. **Đếm cái gì?** Hàng, event ID, payment ID, khách hàng hay batch?
3. **Tập đủ điều kiện là gì?** Có được loại bản ghi lỗi khỏi mẫu số không? Ai phê duyệt ngoại lệ?
4. **Thời điểm quan sát nào?** Dữ liệu đang mở, ảnh chụp đã cố định hay phân vùng đã final?
5. **Cửa sổ đánh giá nào?** 1 giờ, 1 ngày, 7 ngày hay 30 ngày liên tục?
6. **Mục tiêu và ngưỡng ngoại lệ?** 99,9% không có nghĩa có thể cho phép một lỗi thanh toán gây thiệt hại lớn.
7. **Khi không đủ dữ liệu để đo thì sao?** `NO_DATA`, `UNKNOWN` hay lỗi dữ liệu nguồn?
8. **Ai phản ứng?** Có runbook điều tra, phạm vi cách ly, đối soát, backfill và thông báo người tiêu thụ chưa?

### Mẫu số rỗng không phải 100%

Nếu trong một giờ không có sự kiện nào trong manifest, `good / total` có mẫu số bằng 0. Không được tự gán SLI = 100% và nói mọi thứ tốt. Trạng thái phù hợp có thể là **NO_DATA**; sau đó đối chiếu nhịp phát dữ liệu của nguồn để xác định giờ đó thực sự rỗng hay pipeline bị dừng.

Một SLO về **độ mới** cũng phải xét lịch phát nguồn: nếu nguồn không được kỳ vọng phát dữ liệu vào ban đêm, việc `MAX(event_at)` cũ không nhất thiết là sự cố.

## 6. Cửa sổ đánh giá, sự kiện đến muộn và khả năng tái lập

### 6.1. Rolling window và calendar window

- **Rolling 30 days:** đo liên tục trên 30 ngày ngay trước thời điểm quan sát, thích hợp cho trạng thái vận hành. Khi cửa sổ trượt, các sự kiện cũ ra khỏi mẫu số.
- **Calendar month:** đo theo tháng lịch đã định nghĩa, phù hợp báo cáo chính thức, nhưng số ngày/thể tích có thể khác nhau.
- **Daily partition:** dùng để quan sát sự cố từng ngày và đối soát dữ liệu, không tự động đồng nghĩa với SLO 30 ngày.

SLO theo **sự kiện** có tỷ trọng theo số sự kiện. Một ngày 100.000 sự kiện ảnh hưởng nhiều hơn một ngày 100 sự kiện. Nếu chủ đích là đảm bảo **mỗi ngày** đều đạt tối thiểu, hãy định nghĩa thêm guardrail theo ngày hoặc SLO “tỷ lệ ngày đạt”, đừng âm thầm thay bằng trung bình của các tỷ lệ ngày.

### 6.2. Event time, ingest time và cutoff

Giả sử sự kiện phát sinh lúc **23:58 ngày 09/12/2026 (+07:00)** và đến đích lúc **00:22 ngày 10/12**. Độ trễ là 24 phút.

- Nó thuộc **ngày nghiệp vụ 09/12** nếu ngày nghiệp vụ theo event time.
- Nó trượt điều kiện “đến trong 15 phút”.
- Nếu lúc 00:10 chưa đến, nó **chưa đủ 15 phút** để kết luận trượt. Nếu lúc 00:20 vẫn chưa đến, hạn đã qua và có thể tính không đạt theo chính sách.
- Nếu đến lúc 00:22 hoặc sau một lần nạp lại, việc có mặt ở đích **không xóa lỗi timeliness đã xảy ra**.

Cần phân biệt hai metric: **đã có mặt tại cutoff** và **có mặt đúng hạn**. Dữ liệu đến muộn có thể tăng coverage nhưng không thể làm tăng số sự kiện vốn đã đến đúng hạn trong quá khứ.

### 6.3. Provisional, final và corrected

| Trạng thái | Ý nghĩa | Cách sử dụng |
|---|---|---|
| **PROVISIONAL** | Một phần đơn vị chưa đủ tuổi đánh giá hoặc nguồn chưa chốt manifest | Dùng cho giám sát sớm, nêu rõ chưa final |
| **FINAL** | Hết kỳ, đã có phiên bản manifest và các kiểm tra điều kiện hoàn tất | Có thể dùng báo cáo chính thức theo hợp đồng |
| **CORRECTED** | Có sửa nguồn, backfill hoặc thay đổi quy tắc sau final | Ghi version, lý do, thời điểm và phép tính lại |
| **NO_DATA / UNKNOWN** | Thiếu cơ sở phép đo hoặc thiếu nguồn chuẩn | Điều tra và công bố trạng thái, tránh báo xanh giả |

Nếu sử dụng snapshot, cần lưu `snapshot_id` hoặc phiên bản có thể khôi phục. Chỉ lọc bảng trạng thái hiện tại bằng `ingested_at <= cutoff` **không luôn tái tạo ảnh chụp lịch sử**, vì các hàng có thể đã được UPDATE hoặc DELETE.

## 7. Error budget: tính toán và giới hạn sử dụng

Với SLO \(T\) tính theo tỷ lệ (chẳng hạn \(T=0{,}999\)), số đơn vị đủ điều kiện \(N\), số đơn vị đạt \(G\) và số không đạt \(B=N-G\):

\[
SLI = \frac{G}{N}, \qquad \text{error rate} = \frac{B}{N}
\]

\[
\text{error budget rate}=1-T,\qquad
\text{allowed failures}=\lfloor N(1-T)\rfloor
\]

\[
\text{remaining budget}=\lfloor N(1-T)\rfloor-B
\]

Với SLO **99,9%**, cửa sổ 30 ngày có **500.000 event ID đủ điều kiện**:

- Ngân sách lỗi theo tỷ lệ = **0,1%**.
- Số ID không đạt được phép = \(\lfloor 500.000\times0{,}001\rfloor=500\).
- Giả sử **220 ID đến trễ** và **80 ID chưa đến tại cutoff**, tổng **300 ID không đạt**; các nhóm này loại trừ nhau.
- Số đạt = **499.700**, SLI = **99,94%**.
- Ngân sách đã sử dụng = **300/500 = 60%**; còn **200 đơn vị** trong cửa sổ quan sát.

| Chỉ số | Kết quả trong ví dụ | Cách hiểu |
|---|---:|---|
| SLI | **99,94%** | Trên 500.000 ID kỳ vọng, 499.700 ID đáp ứng điều kiện |
| SLO | **99,9%** | Mục tiêu tối thiểu của cửa sổ 30 ngày |
| Error budget được phép | **500 ID** | Tối đa số ID trượt khi số đủ điều kiện là 500.000 |
| Budget đã dùng | **300 ID (60%)** | Đã tiêu thụ 60% ngân sách lỗi của cửa sổ |
| Budget còn lại | **200 ID** | Khả năng chịu lỗi còn lại theo số liệu tại cutoff |

Đây là **ngân sách theo thể tích sự kiện**, không phải thời lượng downtime. Khi cửa sổ trượt hoặc số đơn vị đủ điều kiện thay đổi, **mẫu số và ngân sách thay đổi**. Không cộng ngân sách hàng ngày với ngân sách 30 ngày mà không kiểm soát việc cùng sự kiện xuất hiện trong nhiều cửa sổ.

### 7.1. SLO 100% và quy tắc không chấp nhận lỗi

Một số nghiệp vụ có quy tắc quan trọng **không chấp nhận bất kỳ lỗi nào**, chẳng hạn không xuất lệnh chi trả với `merchant_id` chưa xác minh. Khi mục tiêu là 100%, ngân sách lỗi bằng 0; khái niệm **burn rate chia cho tỷ lệ lỗi cho phép** không còn có mẫu số dương.

Đừng suy từ SLO 99,9% rằng được phép 0,1% **mọi loại lỗi**. Có thể đồng thời đặt:

- SLO theo tỷ lệ cho độ kịp thời của dashboard.
- **Hard gate / zero-tolerance rule** cho các giao dịch có rủi ro gây chi trả sai.
- Chính sách cách ly dữ liệu chưa thể xác minh; những đơn vị này vẫn phải được đo và báo cáo, không tự loại khỏi phạm vi để làm đẹp SLI.

### 7.2. Tốc độ tiêu hao ngân sách lỗi (burn rate)

Với SLO nhỏ hơn 100% và có quan sát hợp lệ:

\[
\text{burn rate}
= \frac{\text{tỷ lệ lỗi thực tế trong cửa sổ quan sát ngắn}}
{1-T}
\]

Nếu SLO 99,9% (tỷ lệ lỗi cho phép 0,1%) nhưng tỷ lệ lỗi **trong 1 giờ gần nhất** là 0,5%:

\[
\text{burn rate} = \frac{0{,}5\%}{0{,}1\%}=5.
\]

Đây là tốc độ lỗi **gấp 5 lần tỷ lệ được phân bổ của SLO** trong cửa sổ ngắn, chưa tự chứng minh ngân sách 30 ngày đã hết. Burn rate cao cùng số lượng mẫu đủ lớn là tín hiệu cần điều tra. Với 10 đơn vị mà 1 đơn vị lỗi, tỷ lệ 10% có thể rất nhiễu; nên kết hợp **số lỗi tuyệt đối, mức ảnh hưởng và lưu lượng**.

### 7.3. Tránh cách hiểu sai về ngân sách lỗi

- **Không phải “quota được quyền làm sai”.** Error budget là công cụ quản lý rủi ro và ưu tiên sửa chữa.
- **Không có nghĩa sự cố mức độ cao được bỏ qua.** Một giao dịch sai tài khoản nhận tiền có thể cần dừng công bố dù SLO tổng vẫn đạt.
- **Không tính double count.** Một event ID trễ và sai định dạng có thể không đạt **hai SLI riêng**, nhưng trong một SLI “đúng hạn” chỉ được đếm lỗi một lần.
- **Không lấy trung bình tỷ lệ các ngày** khi SLO theo sự kiện. Tổng tốt/tổng đủ điều kiện mới là phép đo theo thể tích.
- **Không che lỗi thiếu dữ liệu.** Nếu nguồn không xác nhận đủ manifest hoặc số mẫu quá ít, công bố trạng thái chưa đủ cơ sở thay vì PASS giả.

## 8. Thực hành SQL: SLI đúng hạn theo manifest nguồn

Giả sử sử dụng **PostgreSQL** với hai bảng append-only:

- `source_event_manifest(business_date, event_id, event_at)`: nguồn chuẩn chứa **một hàng cho mỗi cặp (business_date, event_id)**. Nguồn đã xác minh đủ sự kiện của những ngày được chọn; `event_at` không NULL và là timestamp có múi giờ.
- `order_events_raw(business_date, event_id, ingested_at, status, amount_vnd)`: bảng đích có thể nhận cùng `event_id` nhiều lần do replay; mỗi lượt nhận có một hàng.
- `business_date` được quy định từ event time theo **Asia/Ho_Chi_Minh** và được ánh xạ nhất quán trên hai hệ thống.

Chúng ta đo 30 ngày nghiệp vụ từ **10/11/2026 (bao gồm)** đến **10/12/2026 (loại trừ)**, tại cutoff **10/12/2026 02:00 +07:00**. Với điều kiện mọi event time của ngày 09/12 kết thúc trước cutoff ít nhất 15 phút, tất cả sự kiện trong khoảng đã đủ thời gian để đánh giá SLO.

### 8.1. Tính số sự kiện đạt, trễ và chưa đến

~~~sql
WITH expected AS (
    SELECT business_date, event_id, event_at
    FROM source_event_manifest
    WHERE business_date >= DATE '2026-11-10'
      AND business_date <  DATE '2026-12-10'
      AND event_id IS NOT NULL
      AND BTRIM(event_id) <> ''
      AND event_at IS NOT NULL
),
arrivals AS (
    SELECT
        business_date,
        event_id,
        MIN(ingested_at) AS first_ingested_at,
        COUNT(*) AS received_rows
    FROM order_events_raw
    WHERE business_date >= DATE '2026-11-10'
      AND business_date <  DATE '2026-12-10'
      AND ingested_at <= TIMESTAMPTZ '2026-12-10 02:00:00+07'
      AND event_id IS NOT NULL
      AND BTRIM(event_id) <> ''
    GROUP BY business_date, event_id
),
measured AS (
    SELECT
        e.business_date,
        e.event_id,
        e.event_at,
        a.first_ingested_at,
        COALESCE(a.received_rows, 0) AS received_rows,
        CASE WHEN a.first_ingested_at >= e.event_at
                  AND a.first_ingested_at <= e.event_at
                                               + INTERVAL '15 minutes'
             THEN 1 ELSE 0 END AS timely
    FROM expected AS e
    LEFT JOIN arrivals AS a
           ON a.business_date = e.business_date
          AND a.event_id = e.event_id
)
SELECT
    COUNT(*) AS expected_events,
    COALESCE(SUM(timely), 0) AS timely_events,
    COUNT(*) FILTER (
        WHERE first_ingested_at IS NULL
    ) AS missing_at_cutoff,
    COUNT(*) FILTER (
        WHERE first_ingested_at IS NOT NULL
          AND timely = 0
    ) AS arrived_but_not_timely,
    COUNT(*) FILTER (
        WHERE received_rows > 1
    ) AS expected_ids_with_duplicate_arrivals,
    ROUND(
        100.0 * COALESCE(SUM(timely), 0)
        / NULLIF(COUNT(*), 0), 4
    ) AS timely_sli_pct
FROM measured;
~~~

**Cách đọc:**

- **Mẫu số** là danh sách ID kỳ vọng đã xác nhận, không phải số hàng đích. ID chưa tới cutoff vẫn **nằm trong mẫu số**.
- `MIN(ingested_at)` đại diện **lần nhận đầu tiên** của ID; replay không làm tăng số đơn vị đạt.
- Sự kiện nhận sau hạn 15 phút vẫn có mặt nhưng **không đạt SLI đúng hạn**.
- `ingested_at < event_at` không được coi đúng hạn và cần điều tra clock skew hoặc timestamp nguồn sai.
- `expected_ids_with_duplicate_arrivals` chỉ mô tả ID nguồn có nhiều lượt nhận ở đích; cần SLI **uniqueness** riêng để đánh giá số hàng dư theo grain đã thống nhất.
- Khi mẫu số bằng 0, `timely_sli_pct` trả về **NULL**; hiển thị `NO_DATA` thay vì 100%.

**Giới hạn cần kiểm soát:** truy vấn chỉ đúng nếu manifest thực sự hoàn chỉnh, ID/ngày nghiệp vụ của nguồn chính xác và bảng raw giữ lịch sử ingest. Một ID xuất hiện ở đích nhưng mang **business_date sai** sẽ không ghép được, từ đó được xem như thiếu trong kỳ nguồn và cần điều tra ánh xạ ngày. Các bản ghi không có `ingested_at` không được coi đã nhận hợp lệ; phải thống kê lỗi timestamp riêng. Kết quả không đo được **publication latency** tới dashboard nếu không có `published_at`.

### 8.2. Tính theo ngày để xác định nguồn gây lỗi

Dùng cùng các CTE `expected`, `arrivals`, `measured` của truy vấn trước, thay phần `SELECT` cuối bằng:

~~~sql
SELECT
    business_date,
    COUNT(*) AS expected_events,
    SUM(timely) AS timely_events,
    COUNT(*) - SUM(timely) AS failed_events,
    ROUND(
        100.0 * SUM(timely) / NULLIF(COUNT(*), 0), 4
    ) AS timely_sli_pct
FROM measured
GROUP BY business_date
ORDER BY business_date;
~~~

Ví dụ: nếu ngày A có 100.000 sự kiện với tỷ lệ đúng hạn 99,95%, ngày B chỉ có 100 sự kiện với tỷ lệ 90%, **trung bình đơn giản** của 99,95% và 90% là 94,975%, không đại diện cho tỷ lệ theo sự kiện trên hai ngày. Phải dùng:

\[
\frac{99.950+90}{100.000+100}\approx 99{,}94\%.
\]

Tuy nhiên, ngày B trượt nghiêm trọng theo tỷ lệ và có thể cho biết vấn đề của một kênh nhỏ. Nên hiển thị **cả SLI toàn cục theo trọng số sự kiện và SLI từng ngày/kênh**, cùng số tuyệt đối và ngưỡng guardrail phù hợp.

### 8.3. Kiểm tra hợp lệ và nhất quán trên một ảnh chụp

Giả sử bảng `orders_state_snapshot(snapshot_id, order_id, customer_id, amount_vnd, status, paid_at)` có grain **một hàng hiện hành mỗi `order_id`** trong một snapshot. Truy vấn phân biệt các chỉ số để tránh một tỷ lệ tổng che lỗi:

~~~sql
WITH scoped AS (
    SELECT *
    FROM orders_state_snapshot
    WHERE snapshot_id = 'snap-20261210-0130'
),
metrics AS (
    SELECT
        COUNT(*) AS rows_total,
        COUNT(*) FILTER (
            WHERE customer_id IS NOT NULL
              AND BTRIM(customer_id) <> ''
        ) AS customer_present,
        COUNT(*) FILTER (
            WHERE amount_vnd IS NOT NULL
        ) AS amount_present,
        COUNT(*) FILTER (
            WHERE amount_vnd >= 0
        ) AS amount_nonnegative,
        COUNT(*) FILTER (
            WHERE status = 'PAID'
        ) AS paid_rows,
        COUNT(*) FILTER (
            WHERE status = 'PAID' AND paid_at IS NOT NULL
        ) AS paid_rows_with_paid_at
    FROM scoped
)
SELECT
    rows_total,
    ROUND(
        100.0 * customer_present / NULLIF(rows_total, 0), 2
    ) AS customer_completeness_pct,
    ROUND(
        100.0 * amount_nonnegative / NULLIF(amount_present, 0), 2
    ) AS amount_validity_among_present_pct,
    ROUND(
        100.0 * paid_rows_with_paid_at / NULLIF(paid_rows, 0), 2
    ) AS paid_consistency_pct
FROM metrics;
~~~

**Mẫu số phải phù hợp quy tắc:**

- Đầy đủ `customer_id`: mọi hàng snapshot đủ điều kiện.
- Hợp lệ `amount_vnd`: chỉ những giá trị **có mặt**, đồng thời phải đo `amount_present` để không che lỗi NULL.
- Nhất quán PAID → `paid_at`: chỉ hàng **PAID**, sau khi đã xét chính sách cho phép trễ đồng bộ.
- Không có hàng PAID → `paid_consistency_pct = NULL`, nghĩa là không có đối tượng áp dụng; không phải 100%.

Muốn đo **chính xác số tiền**, cần một truy vấn đối soát riêng với sổ cái/nguồn đã kiểm chứng, đúng `order_id/payment_id`, currency, grain và kỳ hiệu lực. Mẫu số **chỉ các hàng đã ghép được** có thể làm đẹp tỷ lệ accuracy nếu bỏ qua bản ghi chưa đối soát; nên báo cáo tỷ lệ ghép thành công cùng với tỷ lệ khớp.

### 8.4. Đo uniqueness theo khóa, tránh sai grain

~~~sql
WITH per_key AS (
    SELECT order_id, COUNT(*) AS copies
    FROM orders_state_snapshot
    WHERE snapshot_id = 'snap-20261210-0130'
      AND order_id IS NOT NULL
      AND BTRIM(order_id) <> ''
    GROUP BY order_id
)
SELECT
    COUNT(*) AS distinct_valid_order_ids,
    COUNT(*) FILTER (WHERE copies = 1) AS keys_with_one_row,
    COUNT(*) FILTER (WHERE copies > 1) AS duplicate_keys,
    COALESCE(SUM(copies - 1), 0) AS extra_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE copies = 1)
        / NULLIF(COUNT(*), 0), 2
    ) AS unique_keys_pct
FROM per_key;
~~~

Chỉ số **unique_keys_pct** dùng mẫu số là các khóa không NULL/rỗng. Nó **không đo** sự kiện mất khỏi bảng, không phát hiện khóa NULL và không phù hợp nếu bảng chủ ý lưu lịch sử phiên bản. Hãy đo lỗi khóa rỗng riêng, và xác nhận `order_id` là khóa duy nhất đúng của bảng hiện hành.

## 9. Đánh giá SLO bằng Java 17

Trong pipeline, Java có thể nhận **số tử/mẫu đã được xác minh từ SQL hoặc hệ thống metric** để đánh giá mục tiêu. Ví dụ dưới đây tính theo số sự kiện, không làm tròn phần trăm rồi mới kết luận PASS/FAIL.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class DataQualitySlo {
    public record Definition(
            String sloId,
            BigDecimal targetRatio,
            long eligible,
            long good
    ) {
        public Definition {
            if (sloId == null || sloId.isBlank()) {
                throw new IllegalArgumentException("Missing sloId");
            }
            Objects.requireNonNull(targetRatio, "targetRatio");
            if (targetRatio.signum() <= 0
                    || targetRatio.compareTo(BigDecimal.ONE) > 0) {
                throw new IllegalArgumentException(
                        "targetRatio must be > 0 and <= 1");
            }
            if (eligible < 0 || good < 0 || good > eligible) {
                throw new IllegalArgumentException("Invalid counters");
            }
        }

        public Evaluation evaluate() {
            if (eligible == 0) {
                return new Evaluation(
                        "NO_DATA", 0, 0, null, null);
            }

            long bad = eligible - good;
            BigDecimal allowedRate =
                    BigDecimal.ONE.subtract(targetRatio);
            long allowedBad = BigDecimal.valueOf(eligible)
                    .multiply(allowedRate)
                    .setScale(0, RoundingMode.FLOOR)
                    .longValueExact();

            BigDecimal achievedPct = BigDecimal.valueOf(good)
                    .multiply(new BigDecimal("100"))
                    .divide(BigDecimal.valueOf(eligible),
                            3, RoundingMode.HALF_UP);

            BigDecimal observedErrorRate = BigDecimal.valueOf(bad)
                    .divide(BigDecimal.valueOf(eligible),
                            10, RoundingMode.HALF_UP);

            BigDecimal burnRate = allowedRate.signum() == 0
                    ? null
                    : observedErrorRate.divide(allowedRate,
                            3, RoundingMode.HALF_UP);

            return new Evaluation(
                    bad <= allowedBad ? "PASS" : "FAIL",
                    bad, allowedBad, achievedPct, burnRate);
        }
    }

    public record Evaluation(
            String status,
            long failed,
            long allowedFailures,
            BigDecimal achievedPercent,
            BigDecimal burnRate
    ) {}

    public static void main(String[] args) {
        Definition slo = new Definition(
                "DQ-PAY-INGEST-01",
                new BigDecimal("0.999"),
                500_000L,
                499_700L
        );
        Evaluation result = slo.evaluate();
        System.out.println(result);
    }
}
~~~

Với ví dụ này, kết quả tương đương:

~~~text
status = PASS
failed = 300
allowedFailures = 500
achievedPercent = 99.940
burnRate = 0.600
~~~

**Lưu ý:** burn rate ở đây phản ánh tỷ lệ lỗi trong **toàn cửa sổ đầu vào** so với tỷ lệ cho phép. Trong hệ thống cảnh báo, hãy tính thêm burn rate cho **cửa sổ ngắn** (ví dụ 5 phút, 1 giờ) từ dữ liệu riêng, không suy diễn tốc độ hiện tại từ chỉ số 30 ngày. Với mục tiêu 100%, mã trả `burnRate = null` vì ngân sách tỷ lệ bằng 0; mọi lỗi đều vi phạm. Nếu `eligible = 0`, kết quả là `NO_DATA`, cần cơ chế theo dõi nguồn phát dữ liệu.

Cơ chế SLO ngoài đời thực phải giữ **rule version**, mẫu số, watermark, độ trưởng thành của dữ liệu, ID bị ảnh hưởng và trạng thái kiểm toán; phép chia chính xác không sửa được một nguồn manifest thiếu hoặc định nghĩa grain sai.

## 10. Cảnh báo và phản ứng khi SLO có nguy cơ trượt

Một SLO chỉ hữu ích nếu chỉ số dẫn đến **hành động cụ thể**. Có thể xây vòng kiểm soát:

~~~mermaid
flowchart LR
    A["Nhu cầu người dùng và CDE"] --> B["SLI: quy tắc & mẫu số"]
    B --> C["Đo SQL / Java theo kỳ"]
    C --> D["SLO, error budget & burn rate"]
    D --> E{"Vi phạm hoặc đốt budget nhanh?"}
    E -->|Không| F["Theo dõi xu hướng"]
    E -->|Có| G["Cảnh báo owner, đánh giá phạm vi"]
    G --> H["Cách ly / đối soát / sửa nguồn"]
    H --> I["Nạp lại, xác minh, tính lại"]
    I --> C
~~~

### 10.1. Hai lớp cảnh báo bổ sung nhau

**Lớp 1 — Cảnh báo SLO theo cửa sổ dài:**

- SLI 30 ngày thấp hơn mục tiêu hoặc ngân sách lỗi còn rất ít.
- Số lỗi và các nguồn/kênh/partition đóng góp lỗi lớn nhất.
- Dữ liệu đang provisional hay final, còn bao nhiêu đơn vị chưa đủ điều kiện.

**Lớp 2 — Cảnh báo sự cố sớm theo cửa sổ ngắn:**

- Burn rate tăng mạnh so với mức cho phép, cùng số lượng mẫu đủ.
- Một kênh có tỷ lệ lỗi cao dù toàn hệ thống vẫn đạt.
- Watermark dừng tiến, độ trễ p95 tăng, manifest và đích lệch số lượng bất thường.
- Bất kỳ lỗi **zero-tolerance** nào ở CDE dùng cho thanh toán, quyết toán hoặc định tuyến giao hàng.

Không nên chỉ cảnh báo khi SLO 30 ngày đã trượt: lúc đó lỗi có thể đã lan sang sản phẩm dữ liệu và người dùng.

### 10.2. Quy trình xử lý

1. **Xác minh phép đo:** kiểm tra nguồn kỳ vọng, phạm vi, grain, phiên bản quy tắc, snapshot và cutoff; loại trừ lỗi do chính hệ thống metric.
2. **Xác định phạm vi ảnh hưởng:** nhóm theo nguồn, ngày, kênh, partition, customer hoặc merchant; đếm ID bị ảnh hưởng, không chỉ tỷ lệ.
3. **Đánh giá mức nghiêm trọng:** phân biệt dữ liệu hiển thị chậm với số tiền có thể sai hoặc lệnh chi trả có thể thực thi sai.
4. **Áp dụng hành động phù hợp:** cảnh báo, gắn nhãn provisional, giữ công bố số quyết toán, cách ly bản ghi hoặc fallback theo chính sách.
5. **Điều tra nguyên nhân gốc:** kiểm tra thay đổi schema, mapper, batch, queue, sự kiện gửi lại, clock skew, nguồn tham chiếu.
6. **Sửa và nạp lại có kiểm soát:** bảo toàn ID, xử lý idempotent, theo dõi các cửa sổ/partition và báo cáo đã công bố bị ảnh hưởng.
7. **Đối soát và đóng sự cố:** kiểm chứng bằng nguồn chuẩn, cập nhật SLI/SLO cùng version khi cần, lưu bằng chứng và thông tin gửi tới người dùng dữ liệu theo quy trình.

### 10.3. Hai sai lầm khi dùng error budget

- **Chặn mọi dữ liệu lỗi** có thể nâng tỷ lệ hợp lệ trên số hàng đã nhận, nhưng làm giảm **đầy đủ/kịp thời** ở đích. Nếu cách ly, vẫn phải ghi nhận bản ghi thiếu ở các SLI liên quan và lưu cơ chế xử lý.
- **Tự đặt giá trị mặc định** như `customer_id = 'UNKNOWN'` có thể khiến một quy tắc NULL không còn báo lỗi nhưng không cải thiện chính xác. Quy tắc cần phân biệt NULL, chuỗi rỗng, placeholder, giá trị không áp dụng và giá trị đã xác minh.

## 11. Bài tập thực hành

**Bối cảnh:** Một hệ thống công bố hai sản phẩm dữ liệu:

- **Dashboard vận hành:** SLO ingest đúng hạn là **99,9% theo event ID kỳ vọng trong 30 ngày**.
- **Báo cáo quyết toán:** yêu cầu không công bố giao dịch có số tiền chưa khớp sổ cái; đây là **quy tắc chặn nghiệp vụ**, theo dõi riêng với SLO dashboard.

Trong 30 ngày, manifest đã xác minh có 500.000 event ID đủ điều kiện. Đến cutoff, 499.920 ID đã có mặt; trong đó 220 ID đến sau giới hạn 15 phút. Giả sử các ID có mặt còn lại có timestamp hợp lệ, không có sự kiện nhận sớm hơn event time. Ngoài ra có 40 hàng replay của các ID đã có mặt. Kiểm tra đối soát cho biết có một giao dịch đã ghi sổ mang số tiền khác nguồn chuẩn.

**Câu hỏi:**

1. Có bao nhiêu event ID **chưa đến** tại cutoff? Tỷ lệ coverage cuối cutoff là bao nhiêu?
2. Có bao nhiêu ID **đúng hạn**? Tính SLI ingest đúng hạn.
3. Error budget tối đa theo mục tiêu 99,9% là bao nhiêu ID? Ngân sách đã sử dụng và còn lại là bao nhiêu?
4. Có được cộng 40 hàng replay vào mẫu số để tăng tỷ lệ coverage hay không?
5. Nếu cuối ngày có thêm 80 sự kiện tới đích, coverage có thể trở thành 100% không? Chỉ số đúng hạn có thể tăng vì các sự kiện này không?
6. Nếu dashboard SLO vẫn đạt, có được công bố số quyết toán chứa một giao dịch sai tiền không?
7. Khi chạy phép đo cho một cửa sổ không có event ID kỳ vọng, nên ghi 100% hay `NO_DATA`?

### Lời giải tham khảo

1. Chưa đến: **500.000 − 499.920 = 80 ID**. Coverage tại cutoff: **499.920 / 500.000 = 99,984%**.
2. Đúng hạn: **499.920 − 220 = 499.700 ID**. SLI = **499.700/500.000 = 99,94%**.
3. Ngân sách cho phép = **0,1% × 500.000 = 500 ID**. Không đạt = **220 trễ + 80 thiếu = 300 ID**. Đã dùng **60%**, còn **200 ID** tại cutoff. SLO **đạt**.
4. **Không.** Grain là event ID phân biệt. Replay tạo thêm hàng vật lý nhưng không tạo thêm sự kiện logic; nó cần phép đo **duy nhất** riêng.
5. Nếu tất cả 80 ID còn thiếu đều đến thì **coverage có thể tăng tới 100%**, nhưng vì quá hạn 15 phút nên **SLI đúng hạn vẫn 99,94%** (giữ cùng nguồn và cutoff đánh giá đủ tuổi). Không dùng việc đã nhận đủ sau này để xóa vi phạm timeliness.
6. **Không**, theo chính sách quyết toán đã nêu. SLO dashboard không thay thế quy tắc chặn giao dịch sai tiền.
7. Ghi **`NO_DATA`** và kiểm tra lịch phát/heartbeat nguồn; không chia cho 0 hoặc tự gán đạt.

### Mở rộng

Giả sử 1 giờ gần nhất có **2.000 ID đủ điều kiện**, trong đó **10 ID không đạt**. Tỷ lệ lỗi ngắn hạn là **10/2.000 = 0,5%**, burn rate so với SLO 99,9% là **5**. Đây là lý do để kiểm tra nhanh hệ thống dù SLO 30 ngày hiện vẫn đạt.

Nếu một kênh nhỏ đang lỗi hàng loạt, hãy xem SLI **theo kênh** và số lượng tuyệt đối. Trạng thái toàn cục đạt không loại trừ nhu cầu khắc phục một phân khúc trọng yếu.

## 12. Checklist thiết lập SLO chất lượng dữ liệu

- [ ] Có nhu cầu người dùng và **CDE quan trọng** làm cơ sở chọn SLO.
- [ ] Phân biệt rõ **SLI đo được, SLO mục tiêu và SLA/thỏa thuận**.
- [ ] Mỗi metric nêu rõ **chiều chất lượng, grain, tử số, mẫu số và quy tắc đếm**.
- [ ] Chọn đúng **nguồn kỳ vọng hoặc nguồn sự thật** cho completeness và accuracy.
- [ ] Xác định **event time, ingest time, business date, cutoff và cửa sổ đánh giá**.
- [ ] Có chính sách **late arrival, watermark, snapshot, final và corrected**.
- [ ] Loại trừ bản sao theo đúng ID và đo lỗi trùng bằng **chỉ số riêng**.
- [ ] Không trộn mẫu số của giá trị có mặt với mẫu số của mọi bản ghi mà không giải thích.
- [ ] Trạng thái **NO_DATA/UNKNOWN** được xử lý riêng, không tự báo xanh.
- [ ] Tính error budget từ **tổng đơn vị đủ điều kiện** của cùng cửa sổ.
- [ ] Có cảnh báo cửa sổ ngắn, burn rate, phân khúc rủi ro và **hard gate** cho lỗi nghiêm trọng.
- [ ] Có owner, runbook, bằng chứng truy vết, quy trình sửa và nạp lại idempotent.
- [ ] Có báo cáo diễn giải tác động, số lỗi tuyệt đối và mức độ ảnh hưởng tới người dùng.

## Ghi nhớ

- **SLI** cho biết dữ liệu đang đạt đến đâu; **SLO** định nghĩa mức cần đạt cho một người dùng và khoảng thời gian; **SLA** là cam kết giữa các bên nếu có.
- SLO chất lượng dữ liệu phải bám theo **mục đích sử dụng, sáu chiều chất lượng, nguồn chuẩn, grain và mẫu số**, thay vì một tỷ lệ hợp lệ tổng quát.
- **Ngân sách lỗi** giúp quản lý độ tin cậy của sản phẩm dữ liệu, nhưng không cho phép bỏ qua các lỗi trọng yếu cần chặn ngay.
- Dữ liệu **đến đủ** sau cutoff vẫn có thể **đến trễ**; sự kiện replay có thể làm số hàng tăng mà không tăng số ID duy nhất. Các chiều cần được đo riêng và giải thích tác động lẫn nhau.
- SQL/Java giúp đo và đánh giá SLO; quy trình đáng tin cần thêm **snapshot, manifest nguồn, watermark, owner, cảnh báo, đối soát và truy vết khi sửa dữ liệu**.
