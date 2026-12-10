# Thời gian phát hiện, phản ứng, khôi phục và quy ước sử dụng MTTR

Khi một sự cố xảy ra, thời gian trôi qua ở từng giai đoạn tạo ra những loại rủi ro khác nhau. Dịch vụ có thể bị ảnh hưởng vài phút trước khi hệ thống giám sát phát hiện; cảnh báo có thể đã được gửi nhưng chưa có người tiếp nhận; đội vận hành có thể phản ứng nhanh nhưng cần thêm thời gian để khôi phục chức năng; và nguyên nhân gốc có thể chỉ được sửa triệt để sau khi người dùng đã sử dụng dịch vụ bình thường trở lại.

Các chỉ số thời gian giúp nhóm nhìn rõ từng giai đoạn đó. MTTD đo thời gian phát hiện, MTTA đo thời gian tiếp nhận cảnh báo, các chỉ số phản ứng và giảm thiểu đo tốc độ hành động, còn thời gian khôi phục cho biết người dùng phải chịu ảnh hưởng bao lâu. MTTR thường được dùng cho nhiều khái niệm khác nhau, vì vậy mỗi báo cáo cần ghi rõ MTTR đang nói đến repair, restore, recover hay resolve.

Bài học này thuộc chương **Chỉ số độ tin cậy** của module **kiểm thử độ tin cậy**. Mục tiêu là xác định mốc thời gian có thể kiểm chứng, tính các chỉ số nhất quán và dùng kết quả để cải thiện khả năng phát hiện, phản ứng và phục hồi.

## 1. Vòng đời thời gian của một sự cố

Một incident (sự cố dịch vụ) là một sự kiện làm suy giảm hoặc gián đoạn chức năng mà người dùng hoặc hệ thống phụ thuộc vào. Trước khi tính chỉ số, nhóm cần thống nhất thời điểm bắt đầu ảnh hưởng và những mốc kết thúc có ý nghĩa.

Một vòng đời thường có các mốc sau:

1. **Impact starts — bắt đầu ảnh hưởng:** hành trình hoặc SLI quan trọng bắt đầu xấu đi. Mốc này có thể được xác định hồi cứu từ metric, log, trace hoặc phản ánh của người dùng.
2. **Detected — được phát hiện:** hệ thống giám sát hoặc con người nhận ra dấu hiệu sự cố. Cần lưu thời điểm phát hiện thực tế và nguồn phát hiện.
3. **Alert fired — cảnh báo được phát:** hệ thống gửi cảnh báo đến kênh trực. Mốc này có thể khác với lúc metric bắt đầu bất thường hoặc lúc incident được xác nhận.
4. **Acknowledged — được tiếp nhận:** người trực xác nhận đã nhận cảnh báo hoặc nhận trách nhiệm xử lý.
5. **First effective response — hành động phản ứng đầu tiên:** có hành động có chủ đích nhằm chẩn đoán, giới hạn hoặc giảm ảnh hưởng, chẳng hạn rollback, chuyển traffic hoặc vô hiệu hóa một chức năng lỗi.
6. **Mitigated — đã giảm thiểu:** tác động đã được giảm theo tiêu chí xác định. Đây có thể là giảm một phần hoặc loại bỏ phần lớn ảnh hưởng; phải ghi rõ mức độ.
7. **Service restored — dịch vụ được khôi phục:** hành trình nghiệp vụ và các SLI liên quan trở lại ngưỡng chấp nhận, đồng thời duy trì ổn định qua khoảng xác nhận đã định.
8. **Resolved — sự cố được xử lý triệt để:** biện pháp sửa chữa lâu dài đã được triển khai và xác minh; các công việc theo dõi hoặc hậu kiểm cần thiết đã hoàn tất theo quy trình.

Không phải hệ thống nào cũng cần một trạng thái riêng cho từng mốc. Điều quan trọng là nhóm định nghĩa chúng nhất quán, lưu timestamp và không dùng một mốc thay thế cho mốc khác. Ví dụ, thời điểm cảnh báo được gửi không phải lúc con người đã tiếp nhận; thời điểm một pod khởi động lại không nhất thiết là lúc hành trình người dùng được khôi phục.

## 2. Các chỉ số thời gian thường gặp

Các tên viết tắt dưới đây là cách dùng được đề xuất trong bài học. Tài liệu của từng tổ chức có thể dùng tên khác; khi đó cần ghi rõ sự kiện bắt đầu và kết thúc của phép đo.

| Chỉ số | Ý nghĩa | Khoảng thời gian cho một incident |
|---|---|---|
| MTTD — Mean Time to Detect | Thời gian trung bình để phát hiện sự cố | Từ lúc ảnh hưởng bắt đầu đến lúc sự cố được phát hiện |
| MTTA — Mean Time to Acknowledge | Thời gian trung bình để tiếp nhận cảnh báo | Từ lúc cảnh báo được gửi đến lúc người trực xác nhận |
| Time to First Response | Thời gian đến hành động phản ứng đầu tiên | Từ lúc phát hiện hoặc xác nhận incident đến hành động xử lý có hiệu lực đầu tiên |
| Time to Mitigate | Thời gian đến khi giảm thiểu ảnh hưởng | Từ lúc ảnh hưởng bắt đầu đến lúc đạt tiêu chí giảm thiểu |
| Time to Restore (TTR) | Thời gian khôi phục dịch vụ | Từ lúc ảnh hưởng bắt đầu đến lúc dịch vụ trở lại ổn định |
| Time to Resolve | Thời gian xử lý hoàn tất | Từ lúc ảnh hưởng bắt đầu đến lúc biện pháp sửa chữa được xác minh và incident được đóng |

### 2.1. MTTD — Mean Time to Detect

MTTD cho biết trung bình mất bao lâu từ khi sự cố bắt đầu gây ảnh hưởng đến khi hệ thống hoặc con người phát hiện ra nó.

Với incident thứ (i):

\[
MTTD_i = t_{detected,i} - t_{impact,i}
\]

Trung bình trên (N) incident:

\[
Mean\ MTTD = \frac{\sum_{i=1}^{N}(t_{detected,i}-t_{impact,i})}{N}
\]

MTTD thấp thường cho thấy tín hiệu giám sát, synthetic check, cảnh báo hoặc quy trình tiếp nhận phản ánh phát hiện vấn đề sớm. Tuy nhiên, MTTD chỉ có ý nghĩa khi mốc impact được xác định hợp lý. Nếu nhóm lấy thời điểm nhân viên mở ticket làm thời điểm bắt đầu sự cố, phần thời gian người dùng đã bị ảnh hưởng trước đó sẽ biến mất khỏi phép đo.

Cần phân biệt **detected_at** với **alert_fired_at**. Một dashboard có thể hiển thị bất thường trước khi rule phát cảnh báo; một nhân viên cũng có thể phát hiện vấn đề qua phản ánh khách hàng trước khi hệ thống monitoring nhận ra. Hãy lưu cả hai nếu chúng có ý nghĩa trong quy trình.

### 2.2. MTTA — Mean Time to Acknowledge

MTTA đo khoảng thời gian từ khi cảnh báo được gửi đến khi người trực xác nhận đã nhận trách nhiệm xử lý.

\[
MTTA_i = t_{acknowledged,i} - t_{alert,i}
\]

MTTA giúp đánh giá việc định tuyến cảnh báo, lịch trực, khả năng liên lạc và mức độ rõ ràng của thông báo. MTTA thấp không chứng minh rằng sự cố đã được khắc phục hoặc người tiếp nhận đã tìm ra nguyên nhân.

Nếu tổ chức không có sự kiện alert riêng mà đo từ lúc incident được khai báo, phải ghi rõ quy ước, ví dụ `incident_declared_at` đến `acknowledged_at`. Không trộn hai cách đo trong cùng một biểu đồ.

### 2.3. Thời gian phản ứng đầu tiên

Thời gian phản ứng đầu tiên cho biết từ lúc sự cố được phát hiện hoặc xác nhận đến lúc có hành động xử lý thực sự. Nhóm phải chọn một mốc bắt đầu duy nhất cho phép đo, thường là `detected_at` hoặc `incident_declared_at`.

\[
T_{first\ response,i} = t_{first\ effective\ action,i} - t_{detected,i}
\]

Một thao tác có hiệu lực có thể là rollback phiên bản, chuyển traffic sang vùng dự phòng, tắt một feature gây lỗi hoặc áp dụng rate limit để bảo vệ thành phần cốt lõi. Việc chỉ mở dashboard, gửi tin nhắn “đang kiểm tra” hoặc xác nhận đã đọc cảnh báo không nên được tính là hành động khắc phục nếu chưa làm thay đổi quá trình xử lý.

### 2.4. Thời gian giảm thiểu và thời gian khôi phục

**Time to Mitigate** đo thời gian đến khi tác động đạt mức giảm thiểu đã định. Ví dụ, nhóm có thể giảm tỷ lệ lỗi từ 30% xuống dưới 5% bằng cách chuyển traffic, dù một phần chức năng vẫn bị suy giảm.

**Time to Restore (TTR)** đo thời gian đến khi dịch vụ trở lại trạng thái ổn định theo tiêu chí nghiệp vụ. Một lần health check thành công hoặc một phút không có cảnh báo chưa chắc đủ. Tiêu chí khôi phục có thể yêu cầu:

- Hành trình quan trọng hoàn tất thành công.
- Tỷ lệ lỗi và độ trễ trở lại trong SLO hoặc ngưỡng phục hồi đã định.
- Backlog được xử lý hoặc có xu hướng giảm ổn định.
- Không còn dữ liệu sai, giao dịch trùng hoặc trạng thái chưa đối soát vượt giới hạn.
- Các bản sao dữ liệu và dependency đạt trạng thái nhất quán cần thiết.

Nên ghi riêng `mitigated_at` và `service_restored_at`. Nếu dùng một timestamp cho cả hai, báo cáo có thể che giấu khoảng thời gian người dùng vẫn chịu suy giảm sau biện pháp giảm thiểu ban đầu.

### 2.5. Thời gian xử lý triệt để

Time to Resolve đo thời gian đến khi incident được xử lý hoàn tất theo quy ước của tổ chức. Trong bài học này, mốc kết thúc là lúc sửa chữa lâu dài được xác minh, ví dụ bản sửa lỗi đã triển khai, nguyên nhân đã được loại bỏ và các kiểm tra liên quan đã đạt.

Thời gian xử lý triệt để có thể dài hơn thời gian khôi phục dịch vụ. Đội vận hành có thể rollback để đưa dịch vụ trở lại bình thường trong 15 phút, sau đó cần vài giờ để tìm nguyên nhân, viết bản sửa, kiểm thử và triển khai an toàn. Hai khoảng thời gian trả lời hai câu hỏi khác nhau và nên được theo dõi riêng.

## 3. MTTR có nhiều cách hiểu — phải ghi rõ quy ước

MTTR là chữ viết tắt dễ gây nhầm lẫn vì các nhóm có thể dùng nó với nghĩa:

- **Mean Time to Repair:** thời gian trung bình để sửa chữa thành phần hoặc lỗi.
- **Mean Time to Restore:** thời gian trung bình để khôi phục dịch vụ cho người dùng.
- **Mean Time to Recover:** thời gian trung bình để hệ thống phục hồi.
- **Mean Time to Resolve:** thời gian trung bình để xử lý incident đến trạng thái hoàn tất.
- Một số tài liệu còn dùng MTTR cho **Mean Time to Respond**, tức thời gian trung bình đến khi phản ứng.

Các cách dùng này không thể thay thế lẫn nhau. Ví dụ, sửa xong một máy chủ không đồng nghĩa toàn bộ người dùng đã truy cập được dịch vụ; khôi phục dịch vụ bằng rollback cũng không có nghĩa nguyên nhân gốc đã được sửa triệt để.

Vì vậy, tránh ghi một chỉ số đơn độc là `MTTR = 20 phút`. Thay vào đó, dùng tên đầy đủ và ghi rõ:

1. **Sự kiện bắt đầu:** ảnh hưởng người dùng bắt đầu, alert được gửi hay incident được khai báo?
2. **Sự kiện kết thúc:** hành động đầu tiên, giảm thiểu, dịch vụ phục hồi ổn định hay sửa chữa lâu dài được xác minh?
3. **Đơn vị và cửa sổ báo cáo:** phút hay giờ; tuần, tháng hay quý?
4. **Phạm vi dữ liệu:** dịch vụ, khu vực, mức độ nghiêm trọng, loại sự cố và nhóm người dùng nào?
5. **Cách tổng hợp:** trung bình số học, trung vị, p90 hay một thống kê khác?

Một quy ước hữu ích cho vận hành dịch vụ là đặt tên tường minh như sau:

| Tên hiển thị khuyến nghị | Định nghĩa |
|---|---|
| Mean Time to Detect (MTTD) | Trung bình từ impact start đến detected |
| Mean Time to Acknowledge (MTTA) | Trung bình từ alert fired đến acknowledged |
| Mean Time to First Response | Trung bình từ detected đến first effective action |
| Mean Time to Mitigate | Trung bình từ impact start đến mitigated |
| Mean Time to Restore (MTTRestore) | Trung bình từ impact start đến service restored ổn định |
| Mean Time to Resolve (MTTResolve) | Trung bình từ impact start đến permanent fix verified |

Tên `MTTRestore` và `MTTResolve` trong bảng là nhãn nội bộ giúp tránh nhập nhằng, không phải chuẩn viết tắt bắt buộc của ngành. Nếu hệ thống hoặc báo cáo hiện tại vẫn dùng MTTR, hãy giữ tên tương thích nhưng bổ sung mô tả định nghĩa ngay cạnh chỉ số.

## 4. Ví dụ tính các chỉ số từ một incident

Giả sử API đặt hàng bắt đầu trả lỗi cho một phần người dùng. Đội vận hành ghi nhận các mốc sau:

| Sự kiện | Thời điểm | Ý nghĩa |
|---|---:|---|
| Ảnh hưởng bắt đầu | 09:00 | Tỷ lệ lỗi vượt ngưỡng và giao dịch bị ảnh hưởng |
| Phát hiện | 09:05 | Monitoring xác định SLI vi phạm |
| Cảnh báo được gửi | 09:06 | Alert đến hệ thống trực |
| Người trực tiếp nhận | 09:08 | On-call xác nhận incident |
| Hành động đầu tiên | 09:12 | Bắt đầu rollback phiên bản vừa triển khai |
| Giảm thiểu | 09:20 | Tỷ lệ lỗi giảm mạnh, một chức năng phụ vẫn chậm |
| Dịch vụ phục hồi ổn định | 09:25 | Hành trình đặt hàng đạt ngưỡng trong cửa sổ xác nhận |
| Sửa chữa triệt để được xác minh | 10:10 | Bản sửa nguyên nhân gốc được triển khai và kiểm tra |

Từ các mốc này:

- **TTD của incident:** 09:05 − 09:00 = 5 phút.
- **TTA của incident:** 09:08 − 09:06 = 2 phút.
- **Time to first response:** 09:12 − 09:05 = 7 phút.
- **Time to mitigate:** 09:20 − 09:00 = 20 phút.
- **Time to restore:** 09:25 − 09:00 = 25 phút.
- **Time to resolve:** 10:10 − 09:00 = 70 phút.

Incident này có thời gian khôi phục dịch vụ là 25 phút, dù thời gian xử lý triệt để là 70 phút. Nếu dashboard gọi cả hai là MTTR mà không ghi định nghĩa, người đọc có thể hiểu sai mức độ ảnh hưởng đến người dùng.

### 4.1. Tính trung bình trên nhiều incident

Giả sử trong tháng có ba incident đã khôi phục, với Time to Restore lần lượt là 10, 25 và 55 phút:

\[
Mean\ TTR = \frac{10+25+55}{3}=30\ phút
\]

Trung bình 30 phút không có nghĩa mọi sự cố đều được khôi phục trong 30 phút. Một sự cố kéo dài 55 phút có thể gây ảnh hưởng lớn dù hai sự cố còn lại được xử lý nhanh. Vì vậy, báo cáo nên hiển thị thêm phân phối:

- Trung vị (median): giá trị ở giữa sau khi sắp xếp.
- p90: ngưỡng mà 90% incident có thời gian bằng hoặc thấp hơn.
- Giá trị lớn nhất và các incident ngoại lệ.
- Số incident được tính trong tập dữ liệu.

Với ba giá trị 10, 25, 55 phút, median là 25 phút. Khi số incident ít, p90 có thể không ổn định; hãy luôn hiển thị số mẫu và tránh đưa ra kết luận mạnh từ một tập quá nhỏ.

## 5. Thu thập timestamp và bằng chứng đáng tin cậy

Chỉ số thời gian phụ thuộc trực tiếp vào chất lượng timestamp. Nếu các hệ thống ghi log lệch đồng hồ, nhóm có thể tính ra thời gian âm hoặc thứ tự sự kiện sai. Một quy trình đo tốt cần:

- Đồng bộ thời gian máy chủ bằng cơ chế chuẩn của nền tảng; lưu timestamp theo UTC và chỉ chuyển sang múi giờ địa phương khi trình bày.
- Lưu thời điểm gốc cùng nguồn phát sinh sự kiện, không chỉ lưu thời điểm ticket được cập nhật.
- Dùng định danh incident thống nhất để liên kết alert, log, trace, deployment, thao tác vận hành và báo cáo hậu kiểm.
- Ghi nhận thời điểm impact bắt đầu từ tín hiệu người dùng hoặc SLI; nếu phải ước lượng hồi cứu, đánh dấu độ tin cậy và cách suy ra.
- Phân biệt thời điểm hành động bắt đầu với thời điểm hành động có hiệu lực.
- Định nghĩa điều kiện dịch vụ “ổn định trở lại”, ví dụ SLI đạt ngưỡng liên tục trong 10 phút và các giao dịch tồn đọng đã được đối soát.
- Lưu các lần suy giảm tái diễn sau khôi phục; không đóng đồng hồ chỉ vì metric tạm thời chuyển xanh.

Các nguồn bằng chứng thường gồm metric và alert của hệ thống giám sát, synthetic transaction, log có correlation ID, distributed trace, sự kiện triển khai, lịch trực và incident timeline. Phản ánh của khách hàng cũng có thể giúp xác định thời điểm bắt đầu ảnh hưởng mà monitoring bỏ sót.

Nếu không thể xác định chính xác impact start, hãy ghi `impact_start_estimated: true` và lưu phương pháp ước lượng. Không nên trình bày một timestamp ước lượng như thể nó chính xác tuyệt đối.

## 6. Mẫu dữ liệu để tính chỉ số nhất quán

Có thể chuẩn hóa mỗi incident thành một bản ghi với các mốc thời gian độc lập. Ví dụ:

```yaml
incident_id: INC-2026-041
service: order-api
severity: SEV-2
impact_scope:
  region: ap-southeast
  user_journey: create-order
timestamps_utc:
  impact_started_at: "2026-12-10T02:00:00Z"
  detected_at: "2026-12-10T02:05:00Z"
  alert_fired_at: "2026-12-10T02:06:00Z"
  acknowledged_at: "2026-12-10T02:08:00Z"
  first_effective_action_at: "2026-12-10T02:12:00Z"
  mitigated_at: "2026-12-10T02:20:00Z"
  service_restored_at: "2026-12-10T02:25:00Z"
  permanent_fix_verified_at: "2026-12-10T03:10:00Z"
restore_definition:
  start_event: impact_started_at
  end_event: service_restored_at
  stable_window_minutes: 10
impact_start_estimated: false
evidence:
  - monitoring-alert
  - synthetic-transaction
  - incident-timeline
```

Bản ghi này tách riêng các timestamp để có thể tính lại chỉ số khi quy ước thay đổi. Trường `restore_definition` làm rõ phép đo khôi phục đang dùng mốc nào. Tên trường và cấu trúc có thể thay đổi theo hệ thống quản lý incident, nhưng ý nghĩa phải được giữ nhất quán.

Không nên chỉ lưu sẵn `mttr_minutes` mà bỏ các timestamp gốc. Khi nhóm đổi quy ước MTTR từ repair sang restore, giá trị tổng hợp cũ sẽ không thể tính lại nếu thiếu dữ liệu sự kiện.

## 7. Dùng các chỉ số để cải thiện SLI/SLO và vận hành

Các chỉ số thời gian hỗ trợ điều tra nguyên nhân suy giảm độ tin cậy, nhưng bản thân chúng không thay thế SLI hướng đến người dùng.

Ví dụ, MTTD giảm từ 12 phút xuống 3 phút có thể cho thấy monitoring phát hiện nhanh hơn. Tuy nhiên, nếu đội trực cần 40 phút mới giảm thiểu được ảnh hưởng, người dùng vẫn chịu gián đoạn lâu. Ngược lại, một rollback tự động có thể rút ngắn thời gian khôi phục dù MTTA của con người không thay đổi.

Nên đọc các chỉ số theo chuỗi:

- **MTTD cao:** kiểm tra độ bao phủ telemetry, synthetic check, ngưỡng cảnh báo, khoảng lấy mẫu và hành trình chưa có giám sát.
- **MTTA cao:** kiểm tra định tuyến alert, lịch trực, kênh thông báo, mức độ rõ ràng và số lượng cảnh báo.
- **Time to first response cao:** kiểm tra runbook, quyền truy cập, mức độ tự động hóa, thông tin chẩn đoán và khả năng rollback.
- **Time to mitigate cao:** kiểm tra cơ chế cô lập lỗi, failover, chuyển traffic, circuit breaker và quyết định giảm chức năng.
- **Time to restore cao:** kiểm tra phụ thuộc phục hồi, backlog, tính nhất quán dữ liệu, quy trình failback và xác minh hành trình nghiệp vụ.
- **Time to resolve cao:** kiểm tra khả năng tái hiện lỗi, quy trình sửa, kiểm thử hồi quy, triển khai và xác minh nguyên nhân gốc.

Có thể đặt mục tiêu nội bộ cho từng giai đoạn, ví dụ phát hiện sự cố nghiêm trọng trong vài phút, tiếp nhận cảnh báo trong một khoảng thời gian quy định và khôi phục chức năng quan trọng trong RTO. Các mục tiêu phải phù hợp với mức độ nghiêm trọng và cam kết dịch vụ. Không áp một ngưỡng duy nhất cho mọi loại incident.

### 7.1. Liên hệ với availability và error budget

Nếu SLO availability được đo theo thời gian, thời lượng người dùng bị ảnh hưởng góp phần vào thời gian gián đoạn. Tuy nhiên, không thể lấy MTTR nhân số incident rồi mặc định đó chính xác là downtime: incident có thể chỉ ảnh hưởng một vùng, một phần người dùng hoặc một số endpoint; nhiều sự cố cũng có thể xảy ra đồng thời.

Nếu SLI dựa trên tỷ lệ request thành công, cần tính số request tốt và tổng request hợp lệ theo định nghĩa SLI. Nếu SLI dựa trên thời gian, cần xác định chính xác khoảng thời gian và phạm vi người dùng bị ảnh hưởng. Các chỉ số MTTD/MTTR giúp giải thích vì sao error budget bị tiêu thụ và giai đoạn nào cần cải thiện.

Ví dụ, hai dịch vụ có cùng availability trong tháng nhưng khác nhau về cách phục hồi: dịch vụ A có một sự cố kéo dài 60 phút; dịch vụ B có sáu sự cố, mỗi sự cố 10 phút. Mức downtime tổng có thể giống nhau, nhưng mô hình lỗi, trải nghiệm người dùng, chi phí xử lý và cơ hội cải tiến khác nhau. Vì vậy, cần xem cả tổng thời gian ảnh hưởng, số incident, phân phối thời lượng và phạm vi tác động.

## 8. Tổng hợp dữ liệu mà không làm sai lệch kết luận

Trung bình số học dễ tính nhưng nhạy với incident kéo dài. Một dashboard chỉ hiển thị mean có thể che giấu đuôi phân phối và các sự cố nghiêm trọng.

Các nguyên tắc tổng hợp nên áp dụng:

1. **Hiển thị số mẫu:** luôn đi cùng số incident và khoảng thời gian báo cáo.
2. **Phân nhóm hợp lý:** tách theo service, severity, vùng, hành trình và loại lỗi khi các nhóm có đặc tính khác nhau.
3. **Báo cáo nhiều thống kê:** mean, median, p90 và giá trị lớn nhất giúp thấy cả xu hướng trung tâm lẫn sự cố kéo dài.
4. **Theo dõi incident chưa đóng:** không loại bỏ chúng âm thầm khỏi báo cáo. Hãy hiển thị tuổi của incident đang mở và ghi rõ mean được tính trên incident đã hoàn tất.
5. **Xử lý kỳ không có incident đúng cách:** nếu không có mẫu, MTTR là “không có dữ liệu/không xác định”, không phải 0 phút.
6. **Giữ nguyên tắc cohort:** ghi rõ incident được chọn theo thời điểm bắt đầu hay thời điểm kết thúc trong kỳ. Tránh thay đổi cách chọn mẫu giữa các kỳ mà không chú thích.
7. **Không gộp mức độ nghiêm trọng khác nhau một cách thiếu kiểm soát:** báo cáo chung có thể bổ sung góc nhìn tổng thể, nhưng cần cho phép xem riêng SEV-1, SEV-2 và các mức còn lại.
8. **Ghi nhận thay đổi quy ước:** nếu mốc bắt đầu hoặc kết thúc được sửa, đánh dấu phiên bản định nghĩa để so sánh lịch sử chính xác.

Đối với incident chưa khôi phục, thời lượng đang tăng nhưng chưa có thời điểm kết thúc. Nếu chỉ tính các incident đã đóng, kết quả có thể trông tốt giả tạo. Hãy báo riêng số lượng và tuổi của incident đang mở; khi dùng phương pháp thống kê nâng cao cho dữ liệu chưa hoàn tất, cần mô tả rõ phương pháp đó.

## 9. Những cách dùng MTTR dễ gây hiểu lầm

- **Đổi định nghĩa giữa các báo cáo:** tháng này tính từ lúc alert được gửi đến lúc rollback, tháng sau lại tính từ impact start đến lúc sửa triệt để. Hai giá trị không thể so sánh trực tiếp.
- **Dùng thời điểm tiếp nhận ticket làm impact start:** thời gian người dùng bị ảnh hưởng trước đó bị bỏ qua, làm MTTD và TTR thấp giả tạo.
- **Đóng incident khi health check vừa xanh:** chức năng có thể chưa ổn định, backlog chưa xử lý xong hoặc dữ liệu chưa đối soát.
- **Đồng nhất mitigation với restoration:** giảm tỷ lệ lỗi là tiến triển tốt, nhưng chưa chắc mọi hành trình quan trọng đã phục hồi.
- **Đồng nhất repair với restore:** thành phần đã sửa có thể chưa đưa toàn bộ dịch vụ trở lại bình thường; ngược lại, rollback có thể khôi phục dịch vụ trước khi có bản sửa lâu dài.
- **Chỉ báo cáo mean:** một vài incident kéo dài có thể bị che khuất hoặc làm lệch trung bình; cần xem phân vị và từng incident có tác động lớn.
- **Bỏ incident chưa đóng:** loại các sự cố đang kéo dài khỏi mẫu khiến chỉ số có vẻ tốt hơn.
- **Không phân biệt alert và incident:** nhiều alert có thể thuộc cùng một incident; đếm mỗi alert thành một incident sẽ làm sai mẫu số.
- **Không xác minh phục hồi:** metric có thể trở lại bình thường trong thời gian ngắn rồi tái phát. Cần có cửa sổ ổn định và kiểm tra nghiệp vụ.
- **Tối ưu chỉ số bằng cách giảm độ nhạy cảnh báo:** giảm số alert có thể làm MTTA đẹp hơn nhưng tăng thời gian phát hiện. Đánh giá phải bao gồm cả incident bị bỏ sót và false positive.

Các chỉ số là công cụ học hỏi, không nên trở thành mục tiêu khiến đội vận hành đóng ticket sớm hoặc né khai báo incident. Định nghĩa minh bạch và bằng chứng có thể kiểm tra giúp giảm hành vi tối ưu số liệu.

## 10. Checklist thiết lập và đánh giá chỉ số thời gian

- [ ] Đã định nghĩa incident và tiêu chí xác định impact start.
- [ ] Đã phân biệt detected, alert fired và acknowledged.
- [ ] Đã định nghĩa hành động nào được tính là first effective response.
- [ ] Đã phân biệt mitigated, service restored và permanently resolved.
- [ ] Mọi chỉ số MTTR đều có tên đầy đủ hoặc chú thích start/end event.
- [ ] Timestamp được đồng bộ, lưu theo UTC và liên kết với incident ID.
- [ ] Có bằng chứng cho thời điểm bắt đầu ảnh hưởng và thời điểm khôi phục.
- [ ] Khôi phục được xác nhận qua SLI và hành trình nghiệp vụ trong cửa sổ ổn định.
- [ ] Báo cáo hiển thị mean, median, p90, số incident và incident chưa đóng khi phù hợp.
- [ ] Dữ liệu được phân nhóm theo service, severity, vùng hoặc loại lỗi khi cần.
- [ ] Quy ước và thay đổi định nghĩa được ghi lại để so sánh qua các kỳ.
- [ ] Chỉ số được dùng để xác định giai đoạn cần cải thiện, không dùng để khuyến khích đóng sự cố sớm.

## 11. Ghi nhớ

MTTD cho biết sự cố được phát hiện nhanh đến đâu; MTTA cho biết cảnh báo được tiếp nhận nhanh đến đâu; thời gian phản ứng và giảm thiểu cho biết đội vận hành bắt đầu hành động và hạn chế tác động như thế nào; Time to Restore đo khoảng thời gian đến khi dịch vụ phục hồi ổn định; Time to Resolve phản ánh lúc xử lý triệt để hoàn tất.

MTTR có thể mang nghĩa repair, restore, recover, resolve hoặc respond tùy quy ước. Vì vậy, mỗi báo cáo cần nêu rõ sự kiện bắt đầu, sự kiện kết thúc, phạm vi dữ liệu và cách tổng hợp. Chỉ khi timestamp đáng tin cậy, tiêu chí phục hồi rõ ràng và incident chưa đóng được xử lý minh bạch, các chỉ số thời gian mới giúp nhóm cải thiện độ tin cậy và trải nghiệm người dùng.
