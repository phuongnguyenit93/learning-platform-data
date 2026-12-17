# Xác định cam kết độ mới và khung thời gian hoàn tất báo cáo

Trong **Business Intelligence (BI)**, báo cáo chỉ hữu ích khi người dùng biết dữ liệu phản ánh đến thời điểm nào và có thể tin rằng báo cáo đã hoàn tất theo lịch đã thống nhất. Một dashboard có thể vừa được tải lại nhưng vẫn chứa dữ liệu cũ; ngược lại, dữ liệu nguồn có thể đã mới nhưng mô hình hoặc bộ nhớ đệm chưa cập nhật. Vì vậy, “refresh thành công” không tự động đồng nghĩa với “dữ liệu đủ mới” hoặc “báo cáo đã sẵn sàng”.

**Cam kết độ mới dữ liệu** xác định dữ liệu phải bao phủ đến thời điểm/kỳ nghiệp vụ nào. **Khung thời gian hoàn tất báo cáo** xác định báo cáo phải được kiểm tra và sẵn sàng cho người dùng trước thời hạn nào. Hai cam kết cần được mô tả riêng, đo lường bằng dấu thời gian và gắn với lịch làm việc, múi giờ, phụ thuộc dữ liệu cùng người chịu trách nhiệm.

Bài học thuộc chương **Cập nhật báo cáo** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là xác định cam kết độ mới và khung thời gian hoàn tất báo cáo, thiết kế lịch cập nhật đầu-cuối, đo tỷ lệ hoàn tất đúng hạn, xử lý dữ liệu đến muộn và thông báo trạng thái báo cáo một cách minh bạch.

Sau bài học, bạn có thể:

- Phân biệt độ mới dữ liệu, thời điểm refresh và thời điểm báo cáo sẵn sàng.
- Xác định kỳ dữ liệu, cutoff, watermark, múi giờ và lịch ngày làm việc.
- Viết cam kết/SLA có thể đo được cho báo cáo ngày, tuần hoặc trong ngày.
- Tính thời gian xử lý đầu-cuối và phần dự phòng trước deadline.
- Xác định các bước phụ thuộc từ nguồn dữ liệu đến dashboard.
- Thiết kế trạng thái hoàn tất, trễ, sơ bộ và lỗi dữ liệu.
- Theo dõi tỷ lệ đúng hạn, độ trễ, thời gian refresh và tỷ lệ lần chạy thành công.
- Thiết lập cảnh báo, phân công xử lý và quy tắc công bố lại khi dữ liệu thay đổi.

## 1. Phân biệt độ mới dữ liệu và thời gian hoàn tất báo cáo

Các khái niệm sau có liên quan nhưng đo những việc khác nhau:

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Kỳ dữ liệu (reporting period)** | Báo cáo đang phản ánh hoạt động của khoảng thời gian nào? | Doanh thu ngày 14/12/2026. |
| **Cutoff** | Dữ liệu nghiệp vụ được tính đến thời điểm nào? | Giao dịch phát sinh đến 23:59:59 ngày 14/12 theo giờ Việt Nam. |
| **Watermark** | Nguồn đã xác nhận dữ liệu đầy đủ đến thời điểm nào? | Nguồn xác nhận đã phát hành mọi giao dịch đến cutoff. |
| **Load completed at** | Dữ liệu đã được nạp vào warehouse lúc nào? | Batch nạp hoàn tất lúc 02:10 ngày 15/12. |
| **Model refreshed at** | Mô hình/semantic layer được cập nhật lúc nào? | Mô hình bán hàng hoàn tất lúc 03:35. |
| **Report published at** | Báo cáo đã được kiểm tra và sẵn sàng lúc nào? | Dashboard chính thức được công bố lúc 04:20. |
| **Refresh duration** | Một lần chạy mất bao lâu? | Từ lúc bắt đầu refresh đến khi hoàn tất. |
| **End-to-end completion time** | Từ cutoff hoặc thời điểm nguồn sẵn sàng đến lúc báo cáo được công bố mất bao lâu? | Từ 23:59 ngày 14/12 đến 04:20 ngày 15/12. |

Không dùng riêng thời điểm tải trang hoặc thời điểm query gần nhất để tuyên bố dữ liệu mới. Một truy vấn chạy lúc 08:00 có thể chỉ đọc dữ liệu đến ngày hôm trước nếu pipeline chưa nạp batch mới.

### 1.1. Độ mới không đồng nghĩa với có bản ghi mới nhất

Không phải ngày nào cũng có giao dịch vào đúng thời điểm cuối ngày. Vì vậy, dùng `MAX(event_timestamp)` làm bằng chứng duy nhất về độ mới có thể gây hiểu nhầm:

- Một cửa hàng không phát sinh giao dịch sau 20:00; bản ghi mới nhất lúc 20:00 không có nghĩa pipeline bị trễ.
- Một giao dịch ngày cũ được nạp muộn có thể làm thay đổi dữ liệu nhưng không làm `MAX(event_timestamp)` tăng.
- Nguồn có thể phát hành dữ liệu theo batch và xác nhận đầy đủ bằng watermark riêng.

Ưu tiên watermark hoặc trạng thái hoàn tất do hệ thống nguồn/pipeline cung cấp. Nếu không có, phải mô tả rõ giới hạn của cách đo độ mới dựa trên thời gian bản ghi.

### 1.2. Độ mới phải gắn với câu hỏi nghiệp vụ

Các báo cáo khác nhau có thể cần cam kết khác nhau:

- Báo cáo điều hành bán hàng trong ngày có thể cần cập nhật mỗi 30 phút.
- Báo cáo doanh thu ngày hôm trước có thể cần hoàn tất trước giờ họp buổi sáng.
- Báo cáo tài chính tháng có thể cần dữ liệu đã khóa sổ và đối soát, dù hoàn tất muộn hơn.

Không áp dụng một lịch refresh cho mọi báo cáo chỉ vì chúng dùng chung warehouse.

## 2. Xác định kỳ dữ liệu, cutoff và lịch làm việc

Trước khi hứa một thời điểm hoàn tất, cần thống nhất báo cáo đang nói về ngày nào và lịch nào được dùng.

### 2.1. Xác định kỳ báo cáo

Ví dụ báo cáo doanh thu ngày:

- Kỳ nghiệp vụ: ngày D.
- Cutoff: 23:59:59 ngày D.
- Múi giờ: Asia/Ho_Chi_Minh (UTC+7).
- Ngày công bố: ngày làm việc tiếp theo D+1.
- Deadline: 07:00 ngày D+1.

Nếu một hệ thống nguồn lưu timestamp theo UTC và hệ thống khác theo giờ địa phương, cần chuẩn hóa trước khi cắt kỳ. Không so sánh timestamp khác múi giờ như thể chúng cùng một mốc.

### 2.2. Xác định ngày làm việc và ngày nghỉ

Tài liệu cam kết cần ghi:

- Báo cáo chạy mọi ngày hay chỉ ngày làm việc.
- Cuối tuần có batch riêng hay không.
- Ngày lễ được xử lý theo lịch quốc gia, lịch công ty hay lịch từng đơn vị.
- Ngày khóa sổ tháng/quý có deadline riêng không.
- Nếu deadline rơi vào ngày nghỉ, báo cáo hoàn tất trước ngày nghỉ hay vào ngày làm việc kế tiếp.

Không để cụm từ “mỗi sáng” hoặc “ngày hôm sau” thay thế cho lịch cụ thể. Ví dụ “07:00 ngày làm việc tiếp theo theo lịch Việt Nam” có thể kiểm tra được; “sáng hôm sau” thì không.

### 2.3. Lập lịch theo loại báo cáo

| Loại báo cáo | Kỳ dữ liệu | Ví dụ cam kết hoàn tất |
|---|---|---|
| Điều hành trong ngày | Dữ liệu đến watermark gần nhất | Cập nhật mỗi 30 phút trong 08:00–18:00 ngày làm việc. |
| Doanh thu ngày | Ngày D, cutoff cuối ngày | Trước 07:00 ngày làm việc tiếp theo. |
| Báo cáo tuần | Tuần kết thúc Chủ nhật | Trước 10:00 ngày làm việc đầu tiên của tuần mới. |
| Báo cáo tháng | Tháng đã kết thúc, sau đối soát | Trước 12:00 ngày làm việc thứ hai hoặc thứ ba sau ngày cuối tháng, theo quy trình khóa sổ. |

Các thời điểm là ví dụ để thiết kế cam kết. Mốc thực tế phải dựa trên tốc độ nguồn, thời lượng xử lý, nhu cầu người dùng và quy trình phê duyệt.

## 3. Viết cam kết độ mới và hoàn tất có thể đo được

Một cam kết nên nêu rõ **phạm vi dữ liệu**, **thời hạn**, **điều kiện hoàn tất**, **lịch đo** và **cách xử lý khi không đạt**.

### 3.1. Mẫu cam kết

```text
Đối tượng báo cáo:
Kỳ dữ liệu/cutoff:
Múi giờ và lịch làm việc:
Watermark hoặc điều kiện nguồn đầy đủ:
Deadline công bố:
Điều kiện để được coi là hoàn tất:
Tỷ lệ đúng hạn mục tiêu:
Phạm vi đo và kỳ đánh giá:
Quy tắc khi trễ hoặc dữ liệu chưa đầy đủ:
Chủ sở hữu và đầu mối xử lý:
```

### 3.2. Ví dụ cam kết cho báo cáo doanh thu ngày

Một cam kết nội bộ mẫu:

> Báo cáo doanh thu ngày phản ánh các giao dịch có ngày nghiệp vụ D đến 23:59:59 theo múi giờ Asia/Ho_Chi_Minh. Báo cáo phải được nạp, kiểm tra đối soát, cập nhật mô hình và công bố trước 07:00 của ngày làm việc tiếp theo. Mục tiêu là hoàn tất đúng hạn ít nhất 95% số ngày chạy theo lịch trong tháng. Báo cáo chỉ được đánh dấu Hoàn tất khi watermark nguồn đạt cutoff và các kiểm tra trọng yếu đều PASS.

Định nghĩa này kiểm tra được vì có kỳ dữ liệu, múi giờ, cutoff, deadline, điều kiện chất lượng và mẫu số đo tỷ lệ đúng hạn.

### 3.3. Phân biệt SLA, SLO và SLI

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **SLI (Service Level Indicator)** | Chỉ số đo thực tế. | Tỷ lệ báo cáo được công bố đầy đủ trước 07:00. |
| **SLO (Service Level Objective)** | Mục tiêu nội bộ cho chỉ số. | Ít nhất 95% ngày chạy đạt deadline trong tháng. |
| **SLA (Service Level Agreement)** | Cam kết dịch vụ đã thống nhất giữa các bên, có phạm vi và trách nhiệm rõ. | Cam kết với đơn vị sử dụng, kèm quy tắc thông báo và xử lý vi phạm. |

Không gọi một con số mục tiêu nội bộ là SLA nếu chưa có thỏa thuận về phạm vi, cách đo, trách nhiệm và ngoại lệ. Trong nhiều nhóm BI, SLO được dùng để điều hành nội bộ; SLA được công bố khi các bên đã thống nhất chính thức.

### 3.4. Định nghĩa thế nào là “đúng hạn”

Một báo cáo chỉ được tính là hoàn tất đúng hạn khi đồng thời:

1. Đã đến đúng kỳ dữ liệu yêu cầu.
2. Watermark xác nhận nguồn đã đầy đủ đến cutoff.
3. Các bước nạp và biến đổi bắt buộc đã hoàn tất.
4. Kiểm tra chất lượng và đối soát trọng yếu đã PASS.
5. Mô hình và cache cần thiết đã sẵn sàng.
6. Báo cáo được công bố và người dùng có thể truy cập trước deadline.

Chỉ refresh thành công nhưng watermark còn thiếu thì chưa đạt. Dashboard hiển thị được nhưng đối soát lỗi nghiêm trọng cũng chưa đạt.

## 4. Lập khung thời gian xử lý đầu-cuối

Thời hạn công bố cần được suy ra từ thời lượng thực tế của từng bước và phần dự phòng, không chỉ chọn một giờ thuận tiện.

### 4.1. Ví dụ lịch chạy báo cáo ngày

Giả sử báo cáo ngày D có cutoff lúc 23:59:59 và phải sẵn sàng trước 07:00 ngày D+1:

| Bước | Khoảng thời gian mục tiêu | Đầu ra |
|---|---|---|
| Nguồn đóng batch và phát watermark | 00:00–00:30 | Xác nhận nguồn đầy đủ đến cutoff |
| Trích xuất và nạp raw | 00:30–02:00 | Bảng raw hoàn tất |
| Biến đổi warehouse/mart | 02:00–03:00 | Bảng báo cáo được cập nhật |
| Kiểm tra chất lượng và đối soát | 03:00–03:30 | Kết quả kiểm tra PASS |
| Refresh semantic model/PDT | 03:30–04:15 | Mô hình sẵn sàng |
| Refresh cache/dashboard | 04:15–04:35 | Báo cáo có dữ liệu mới |
| Kiểm tra nhanh và công bố | 04:35–05:00 | Báo cáo chính thức |
| Dự phòng trước deadline | 05:00–07:00 | Xử lý retry hoặc sự cố nhỏ |

Trong ví dụ, thời gian xử lý dự kiến từ lúc bắt đầu nạp đến công bố là 4 giờ 30 phút. Khoảng dự phòng từ 05:00 đến 07:00 là 2 giờ. Deadline không nên đặt sát thời điểm dự kiến hoàn tất nếu pipeline có biến động.

### 4.2. Tính thời lượng và phần dự phòng

Các phép đo cơ bản:

```text
Refresh Duration = Report Published At - Refresh Started At

End-to-End Delay = Report Published At - Source Watermark Time

Remaining Buffer = Deadline - Expected Publish Time

On-Time = Report Published At <= Deadline
          AND Required Watermark Reached
          AND Critical Checks Passed
```

Ví dụ:

- Refresh bắt đầu 00:30.
- Báo cáo công bố 05:00.
- Deadline 07:00.
- Refresh Duration = 4 giờ 30 phút.
- Remaining Buffer = 2 giờ.

Khi tính End-to-End Delay, phải xác định rõ watermark đại diện cho thời điểm nguồn đã xác nhận đầy đủ đến cutoff nào. Không dùng thời điểm một bản ghi ngẫu nhiên được nạp làm watermark của toàn bộ nguồn.

### 4.3. Dùng dữ liệu lịch sử để chọn deadline

Đo thời lượng của nhiều lần chạy trong điều kiện bình thường và điều kiện tải cao:

- Median (P50) cho biết lần chạy điển hình.
- P90/P95 phản ánh các lần chạy chậm nhưng vẫn thường gặp.
- P99 giúp nhận diện đuôi phân phối và các sự cố hiếm.

Nếu P95 của pipeline là 4 giờ 40 phút, đặt deadline ở 4 giờ 45 phút sau khi bắt đầu sẽ gần như không có phần dự phòng. Nên tính thêm thời gian kiểm tra, retry, tải cao và yêu cầu người dùng.

Không lấy một lần chạy nhanh nhất làm cơ sở cam kết. Cũng không dùng sự cố bất thường kéo dài để thay thế phân tích nguyên nhân và kế hoạch cải thiện.

## 5. Xác định phụ thuộc và chủ sở hữu từng bước

Một báo cáo có thể phụ thuộc nhiều hệ thống. Lịch hoàn tất phải phản ánh chuỗi phụ thuộc thực tế.

Ví dụ báo cáo doanh thu:

| Thành phần | Phụ thuộc | Chủ sở hữu đề xuất | Điều kiện hoàn tất |
|---|---|---|---|
| Đơn hàng | Hệ thống bán hàng | Nhóm ứng dụng bán hàng | Batch đã đóng, watermark đạt cutoff |
| Thanh toán | Cổng thanh toán | Nhóm thanh toán | Giao dịch đối soát hoặc trạng thái rõ |
| Hoàn trả | Hệ thống hậu mãi | Nhóm vận hành | Dữ liệu hoàn trả của kỳ đã phát hành |
| Warehouse | Các nguồn đầu vào | Data Engineering | Nạp và biến đổi hoàn tất |
| Data Quality | Warehouse tables | Data Quality/BI | Kiểm tra trọng yếu PASS |
| Semantic Model | Mart đã kiểm tra | BI Engineering | Measure và dimension được cập nhật |
| Dashboard | Semantic model/cache | BI/Report Owner | Truy vấn thử thành công, đúng quyền |
| Nghiệm thu/công bố | Dashboard sẵn sàng | Report Owner/Business Owner | Trạng thái công bố được ghi nhận |

Nếu báo cáo cần ba nguồn bắt buộc, không công bố trạng thái Hoàn tất chỉ vì hai nguồn đã xong. Nếu một nguồn không có giao dịch trong ngày, nguồn đó vẫn cần phát tín hiệu “đã xử lý xong và không có dữ liệu” để phân biệt với batch chưa chạy.

### 5.1. Biểu diễn chuỗi phụ thuộc

```mermaid
flowchart TD
  A[Đóng batch nguồn và watermark] --> B[Nạp dữ liệu raw]
  B --> C[Biến đổi warehouse]
  C --> D[Kiểm tra chất lượng và đối soát]
  D --> E[Refresh semantic model]
  E --> F[Refresh cache và dashboard]
  F --> G[Kiểm tra nhanh và công bố]
  D -->|Fail| H[Cách ly batch và điều tra]
  H --> I[Khắc phục hoặc chấp nhận ngoại lệ]
  I --> D
```

Các bước song song có thể rút ngắn tổng thời gian, nhưng chỉ khi chúng không phụ thuộc lẫn nhau và có cơ chế đồng bộ trước khi công bố. Không cho dashboard chạy trước khi tất cả nguồn bắt buộc đã đạt trạng thái sẵn sàng.

## 6. Thiết kế trạng thái báo cáo và điều kiện công bố

Người dùng cần biết báo cáo đang ở trạng thái nào, dữ liệu bao phủ đến đâu và có giới hạn gì.

### 6.1. Các trạng thái gợi ý

| Trạng thái | Ý nghĩa | Cách hiển thị |
|---|---|---|
| **Scheduled** | Chưa đến giờ chạy hoặc đang chờ nguồn. | Chưa có bản mới; hiển thị lần cập nhật trước. |
| **Running** | Pipeline hoặc refresh đang thực hiện. | Đang cập nhật, kèm kỳ dữ liệu đang xử lý. |
| **Validated** | Nạp xong và kiểm tra trọng yếu PASS. | Đã kiểm tra, chờ công bố nếu còn bước phê duyệt. |
| **Published** | Báo cáo sẵn sàng và có thể truy cập. | Hoàn tất; hiển thị data-as-of và thời điểm công bố. |
| **Delayed** | Quá mốc dự kiến/deadline nhưng chưa có bản hoàn chỉnh. | Cảnh báo trễ; hiển thị bản hoàn chỉnh gần nhất. |
| **Partial/Preliminary** | Chỉ một phần nguồn đã sẵn sàng và người có thẩm quyền cho phép xem sơ bộ. | Gắn nhãn Sơ bộ; nêu rõ nguồn/kỳ còn thiếu. |
| **Failed** | Một bước bắt buộc lỗi hoặc kiểm tra trọng yếu không đạt. | Không đánh dấu hoàn tất; hiển thị mã sự cố và đầu mối. |
| **Restated** | Dữ liệu kỳ cũ được cập nhật sau công bố. | Ghi phiên bản, thời điểm và lý do điều chỉnh. |

### 6.2. Quy tắc công bố

- Chỉ trạng thái Published mới được tính là báo cáo hoàn tất đúng hạn.
- Partial/Preliminary phải được cho phép trước và không được trình bày như số chính thức.
- Khi Delayed, giữ bản Published gần nhất cùng nhãn thời điểm; không xóa dấu vết.
- Khi Failed, không che lỗi bằng cách cập nhật thời điểm “last refreshed” giả.
- Khi Restated, lưu thời điểm công bố bản gốc và bản điều chỉnh.

Nếu người dùng cần số liệu sớm để vận hành, có thể phát hành bản sơ bộ theo một quy trình riêng. Cần nêu nguồn còn thiếu, phạm vi dữ liệu, người phê duyệt và thời gian dự kiến có bản chính thức.

## 7. Đo lường việc thực hiện cam kết

Một cam kết chỉ hữu ích khi có chỉ số đo và cách tính thống nhất.

### 7.1. Các chỉ số vận hành

| Chỉ số | Công thức/ý nghĩa |
|---|---|
| **On-Time Completion Rate** | Số lần chạy được Published đầy đủ trước deadline / tổng số lần chạy theo lịch. |
| **Freshness Compliance** | Số lần watermark đạt cutoff yêu cầu / tổng số lần chạy theo lịch. |
| **Refresh Duration** | Thời điểm hoàn tất refresh − thời điểm bắt đầu refresh. |
| **End-to-End Delay** | Thời điểm Published − thời điểm watermark nguồn xác nhận. |
| **Failure Rate** | Số lần chạy thất bại / tổng số lần chạy theo lịch. |
| **Late Data Rate** | Số bản ghi hoặc batch đến sau cutoff theo quy tắc / tổng số bản ghi hoặc batch liên quan. |
| **Recovery Time** | Thời gian từ lúc phát hiện sự cố đến lúc báo cáo được phục hồi và công bố. |

Chọn mẫu số phù hợp với mục tiêu. On-Time Completion Rate đo số lần chạy, không đo số dòng dữ liệu. Late Data Rate có thể đo theo batch hoặc bản ghi; phải ghi rõ cách tính.

### 7.2. Ví dụ tính tỷ lệ đúng hạn

Giả sử tháng có 20 ngày chạy theo lịch:

- 18 báo cáo Published đầy đủ trước 07:00.
- 1 báo cáo Published lúc 07:25.
- 1 báo cáo không công bố vì đối soát nguồn thất bại.

On-Time Completion Rate:

\[
\frac{18}{20}\times 100 = 90\%
\]

Nếu mục tiêu SLO là 95%, tháng này không đạt. Báo cáo lúc 07:25 vẫn được tính là hoàn tất trễ; lần không công bố cũng được tính là không hoàn tất đúng hạn. Không loại hai lần này khỏi mẫu số chỉ vì nguyên nhân thuộc hệ thống nguồn, trừ khi quy tắc SLA đã thống nhất trước và có ghi nhận ngoại lệ.

### 7.3. Đo đúng cả độ mới lẫn tính đầy đủ

Một lần chạy chỉ đạt freshness khi:

- Watermark của mọi nguồn bắt buộc đạt cutoff.
- Không còn batch bắt buộc ở trạng thái RUNNING/FAILED.
- Các kiểm tra trọng yếu đã đạt.
- Kỳ báo cáo và múi giờ được gán đúng.

Không dùng số dòng tăng lên làm bằng chứng duy nhất rằng dữ liệu đã đầy đủ. Một ngày không có giao dịch có thể vẫn là một batch hoàn chỉnh với số dòng bằng 0.

## 8. Xử lý dữ liệu đến muộn và cập nhật lại kỳ cũ

Dữ liệu có thể đến sau deadline vì nguồn gửi trễ, lỗi kết nối, kiểm tra thủ công hoặc đối soát kéo dài.

### 8.1. Phân biệt trễ dữ liệu và trễ báo cáo

- **Trễ dữ liệu:** nguồn chưa cung cấp đủ dữ liệu đến cutoff.
- **Trễ xử lý:** dữ liệu đã sẵn sàng nhưng pipeline/warehouse xử lý chậm.
- **Trễ kiểm tra:** dữ liệu đã nạp nhưng đối soát hoặc phê duyệt chưa xong.
- **Trễ công bố:** báo cáo đã hợp lệ nhưng bước refresh cache, kiểm tra hoặc phát hành chưa hoàn tất.

Phân loại đúng giúp giao sự cố cho đúng chủ sở hữu thay vì chỉ ghi chung “dashboard chậm”.

### 8.2. Quy tắc với bản ghi đến muộn

Ví dụ giao dịch phát sinh ngày D nhưng được nạp sau deadline ngày D+1:

1. Giữ Event Date/Business Date và Loaded At riêng biệt.
2. Đưa giao dịch vào đúng kỳ nghiệp vụ theo định nghĩa KPI.
3. Ghi nhận batch hoặc watermark đã thay đổi.
4. Chạy lại kiểm tra ảnh hưởng và đối soát.
5. Công bố phiên bản cập nhật hoặc điều chỉnh theo chính sách khóa sổ.
6. Hiển thị thời điểm restatement và chênh lệch so với bản trước.

Nếu kỳ đã khóa sổ, cần có quy tắc do Finance/Business Owner phê duyệt: hồi tố kỳ cũ hay ghi nhận điều chỉnh ở kỳ hiện tại.

### 8.3. Cửa sổ chờ dữ liệu

Một số báo cáo có thể quy định:

- Bản chính thức đầu tiên: trước 07:00 ngày làm việc tiếp theo.
- Cửa sổ tiếp nhận dữ liệu muộn: đến 12:00 cùng ngày.
- Bản cập nhật sau cửa sổ: chỉ phát hành khi có điều chỉnh trọng yếu hoặc theo lịch restatement.

Đây là ví dụ. Cửa sổ thực tế cần dựa trên phân bố độ trễ của nguồn và nhu cầu ra quyết định. Nếu có bản cập nhật sau công bố, phải phân biệt bản gốc và bản restated.

## 9. Cảnh báo, escalation và phương án khi không đạt

Đừng chờ người dùng phát hiện dashboard cũ. Thiết kế cảnh báo theo từng mốc có thể hành động.

### 9.1. Các mốc cảnh báo gợi ý

| Điều kiện | Hành động |
|---|---|
| Nguồn chưa phát watermark trước thời gian dự kiến | Cảnh báo chủ sở hữu nguồn. |
| Nạp raw vượt thời lượng P95 | Cảnh báo Data Engineering. |
| Kiểm tra chất lượng thất bại | Dừng công bố, cách ly batch và mở sự cố. |
| Semantic model/PDT quá deadline nội bộ | Cảnh báo BI Engineering. |
| Báo cáo chưa Published trước deadline | Đánh dấu Delayed và thông báo người dùng. |
| Quá thời gian phục hồi mục tiêu | Escalate tới quản lý dịch vụ và Business Owner. |

### 9.2. Nội dung thông báo trễ

Thông báo nên có:

- Tên báo cáo và kỳ dữ liệu.
- Deadline cam kết và thời điểm hiện tại.
- Mốc dữ liệu gần nhất đã xác nhận.
- Bước đang bị chặn và nguyên nhân đã biết.
- Ảnh hưởng tới KPI hoặc nhóm người dùng.
- Bản dữ liệu gần nhất có thể sử dụng và nhãn freshness.
- Người/nhóm đang xử lý.
- Thời điểm cập nhật trạng thái tiếp theo.

Không hứa giờ hoàn tất mới nếu chưa có cơ sở từ người xử lý. Nếu chưa xác định được nguyên nhân, ghi “đang điều tra” và nêu thời điểm cập nhật tiếp theo.

### 9.3. Phương án dự phòng

- Giữ bản công bố gần nhất ở trạng thái rõ ràng kèm data-as-of.
- Tắt hoặc gắn nhãn các chỉ số phụ thuộc nguồn lỗi nếu có nguy cơ gây hiểu sai.
- Cho phép bản sơ bộ chỉ khi có quy trình và người phê duyệt.
- Không tự động chuyển giá trị thiếu thành 0 để dashboard trông đầy đủ.
- Sau phục hồi, đối soát lại kỳ bị ảnh hưởng và ghi nhận restatement nếu cần.

## 10. Bài tập thực hành

Một nhóm BI vận hành báo cáo **Daily Sales**. Các dữ kiện dưới đây là **giả định để học**:

- Kỳ báo cáo là ngày nghiệp vụ D.
- Cutoff là 23:59:59 theo múi giờ Asia/Ho_Chi_Minh.
- Nguồn phát watermark sau khi đã phát hành đủ giao dịch đến cutoff.
- Báo cáo phải được Published trước 07:00 ngày làm việc tiếp theo.
- SLO On-Time Completion Rate là ít nhất 95% trên các ngày chạy theo lịch trong tháng.
- Quy trình dự kiến: nguồn hoàn tất 00:30; raw load 02:00; mart 03:00; data quality 03:30; semantic model 04:15; dashboard 04:35; kiểm tra và công bố 05:00.

Trong một tháng có 20 ngày chạy:

- 18 báo cáo được Published đầy đủ lúc 05:00–06:30.
- 1 báo cáo được Published lúc 07:25.
- 1 báo cáo không được công bố vì kiểm tra đối soát trọng yếu thất bại.

Tự giải trước khi xem đáp án:

1. Viết cam kết độ mới và deadline của Daily Sales.
2. Phân biệt cutoff, watermark, load completed và report published.
3. Tính refresh duration từ 00:30 đến 05:00.
4. Tính phần dự phòng từ 05:00 đến deadline 07:00.
5. Tính On-Time Completion Rate và xác định SLO có đạt không.
6. Giải thích vì sao lần Published lúc 07:25 không đạt đúng hạn.
7. Giải thích vì sao lần kiểm tra thất bại không được tính là hoàn tất.
8. Nếu một giao dịch ngày D được nạp lúc 09:00 ngày D+1, đề xuất cách xử lý.
9. Nêu các cảnh báo cần gửi khi nguồn chưa phát watermark.
10. Đề xuất thông tin hiển thị trên dashboard khi báo cáo đang Delayed.

### Đáp án tự đối chiếu

1. Báo cáo bao phủ giao dịch đến 23:59:59 ngày D theo giờ Việt Nam; phải Published đầy đủ trước 07:00 ngày làm việc tiếp theo.
2. Cutoff là giới hạn kỳ nghiệp vụ; watermark là xác nhận nguồn đầy đủ đến cutoff; load completed là nạp warehouse xong; report published là báo cáo đã kiểm tra và sẵn sàng.
3. Từ 00:30 đến 05:00 là **4 giờ 30 phút**.
4. Từ 05:00 đến 07:00 là **2 giờ** dự phòng.
5. On-Time Completion Rate = 18/20 × 100 = **90%**; thấp hơn SLO 95%, nên không đạt.
6. 07:25 muộn hơn deadline 07:00, dù báo cáo cuối cùng đã được công bố.
7. Kiểm tra trọng yếu thất bại nghĩa là điều kiện hoàn tất chưa đạt; không được gắn Published hoặc tính là thành công.
8. Giữ Event Date ngày D và Loaded At 09:00 ngày D+1; xác minh, cập nhật đúng kỳ D, chạy lại đối soát và phát hành bản cập nhật/restated theo chính sách.
9. Cảnh báo chủ sở hữu nguồn, ghi pipeline/batch bị chậm, watermark cuối cùng, kỳ ảnh hưởng và thời điểm cập nhật trạng thái tiếp theo.
10. Hiển thị Delayed, kỳ dữ liệu, watermark/data-as-of gần nhất, deadline đã lỡ, bước đang chặn, nhóm xử lý và bản Published gần nhất nếu có.

## 11. Checklist trước khi công bố cam kết

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Kỳ dữ liệu** | Có định nghĩa ngày nghiệp vụ, cutoff và quy tắc gán kỳ. |
| **Múi giờ** | Ghi rõ múi giờ nguồn, warehouse và dashboard. |
| **Lịch** | Xác định ngày chạy, ngày nghỉ, cuối tuần và lịch khóa sổ. |
| **Watermark** | Có cách xác nhận nguồn đã đầy đủ đến cutoff. |
| **Deadline** | Có giờ công bố cụ thể và điều kiện Published. |
| **SLO/SLA** | Có chỉ số, mẫu số, kỳ đánh giá, mục tiêu và quy tắc ngoại lệ. |
| **Phụ thuộc** | Liệt kê nguồn, pipeline, kiểm tra, semantic model, cache và chủ sở hữu. |
| **Thời lượng** | Có dữ liệu lịch sử P50/P95 và phần dự phòng phù hợp. |
| **Chất lượng** | Kiểm tra trọng yếu phải PASS trước khi công bố chính thức. |
| **Trạng thái** | Phân biệt Running, Published, Delayed, Partial, Failed và Restated. |
| **Cảnh báo** | Có ngưỡng, người nhận, đầu mối xử lý và thời điểm cập nhật tiếp theo. |
| **Dữ liệu muộn** | Có quy tắc cập nhật kỳ cũ, restatement và thông báo. |
| **Bằng chứng** | Lưu watermark, batch ID, thời gian refresh, thời điểm publish và kết quả đối soát. |

**Ghi nhớ:** Cam kết độ mới trả lời dữ liệu bao phủ đến đâu; deadline hoàn tất trả lời khi nào người dùng có thể sử dụng báo cáo đã kiểm tra. Hãy định nghĩa kỳ, cutoff, watermark, múi giờ, lịch làm việc và điều kiện Published trước khi đặt SLA. Đo cả tỷ lệ đúng hạn lẫn tính đầy đủ dữ liệu, dành thời gian dự phòng dựa trên lịch sử xử lý và thông báo rõ khi báo cáo trễ hoặc phải công bố lại.
