# Theo dõi lỗi mới, lỗi tái xuất hiện và phiên bản bị ảnh hưởng

Một lỗi cần được xử lý khác nhau tùy nó mới xuất hiện trong dữ liệu quan sát, đang tiếp diễn ở phiên bản cũ hay đã quay lại sau khi được đánh dấu giải quyết. Nếu thiếu version hoặc không hiểu cách nhóm lỗi thành issue, nhóm vận hành có thể bỏ sót regression, mở nhiều công việc cho cùng lỗi hoặc quy nhầm lỗi cho release vừa triển khai.

Bài học này hướng dẫn dùng Datadog Error Tracking cùng APM, logs và deployment context để nhận diện những tình huống đó. Ví dụ dùng backend service `orders-api`; nguồn Browser, Mobile và Logs có chi tiết thu nhận, grouping và phép đo ảnh hưởng riêng cần kiểm tra theo sản phẩm.

## 1. Phân biệt error occurrence với issue

| Khái niệm | Cách hiểu |
| --- | --- |
| Error occurrence | Một lần lỗi được nguồn dữ liệu ghi nhận và Error Tracking xử lý |
| Issue | Nhóm những lỗi được cơ chế grouping xem là liên quan cùng vấn đề |
| First seen | Thời điểm issue/lỗi được quan sát lần đầu theo phạm vi dữ liệu của tính năng |
| Last seen | Lần quan sát gần nhất có trong dữ liệu |
| Affected version | Phiên bản có bằng chứng lỗi xảy ra trong phạm vi đang điều tra |
| Regression | Lỗi của issue đã resolved quay lại và đáp ứng logic phát hiện regression |

Mười nghìn occurrences không nhất thiết là mười nghìn request thất bại. Một request có thể tạo nhiều log hoặc error spans; một lỗi có thể được ghi ở nhiều tầng. Ngược lại, sampling hoặc thiếu telemetry có thể làm số quan sát nhỏ hơn số lần lỗi thật.

Issue giúp gom công việc điều tra, nhưng không tự là một root cause đã được xác nhận. Hai occurrences cùng issue vẫn cần đọc sample, stack và ngữ cảnh để kiểm tra xem việc gom có đúng ý nghĩa nghiệp vụ không.

## 2. Ba nhóm cần theo dõi riêng

| Nhóm | Dấu hiệu cần xem | Hành động phân tích |
| --- | --- | --- |
| Mới được quan sát | Issue mới hoặc lần đầu xuất hiện trong môi trường/version quan tâm | Xác nhận grouping, tác động và mối liên hệ với thay đổi |
| Còn tiếp diễn | Issue đã biết vẫn có occurrences | Đo tác động hiện tại và phạm vi còn chạy phiên bản bị lỗi |
| Tái xuất hiện sau xử lý | Issue từng resolved rồi có dữ liệu mới phù hợp | Kiểm tra regression, fix trước và release hiện tại |

“Mới trong Datadog” không chắc là bug vừa được tạo trong code. Những lý do khác gồm bật instrumentation, mở nguồn log mới, đổi service name, đổi grouping hoặc lần đầu gặp một đầu vào hiếm.

“Mới trong production” cũng khác “mới trên toàn lịch sử issue”. Một lỗi đã thấy ở staging tuần trước có thể lần đầu ảnh hưởng production hôm nay. Đây là lý do phải ghi môi trường và thời điểm, không chỉ nhìn tuổi issue toàn cục.

## 3. Chuẩn bị service, env và version có thể tin được

Datadog dùng ba tag `service`, `env` và `version` để nối telemetry với danh tính ứng dụng cùng deployment. Phiên bản cần nhận diện code/artifact đang chạy, không phải tên pod hoặc thời điểm JVM vừa khởi động. [Tài liệu Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Ví dụ cấu hình của một process Java đã được instrument:

```text
DD_SERVICE=orders-api
DD_ENV=prod
DD_VERSION=2.7.1
```

Có thể dùng release number hoặc commit/build identifier theo quy ước có thể truy ngược artifact. Cần bảo đảm hai bản code khác nhau không cùng khai một giá trị version không đổi như `latest`.

Kiểm tra version trên dữ liệu thực tế:

- Error span hoặc log sample có đúng version của process tạo nó không?
- Các instance mới/cũ trong rolling deployment có được phân biệt không?
- Logs và traces có cùng danh tính service/env/version theo thiết kế không?
- Có một nguồn cấu hình cũ ghi đè giá trị mới không?

Không tự gắn version mới cho dữ liệu lịch sử hoặc dữ liệu từ instance cũ chỉ để biểu đồ rollout đẹp hơn. Nếu một phần sự kiện thiếu version, giữ nhóm “không xác định” trong phân tích và ghi giới hạn.

## 4. Hiểu grouping trước khi kết luận lỗi mới

Backend Error Tracking nhóm lỗi từ những đặc tính như service, loại lỗi, message và stack. Nó cũng hỗ trợ custom fingerprint theo cấu hình nguồn. Thay đổi các đặc tính dùng để nhóm có thể làm một vấn đề được biểu diễn khác trong danh sách issue. [Tài liệu Error Grouping](https://docs.datadoghq.com/tracing/error_tracking/error_grouping/).

Khi có nhiều issue mới sau release, kiểm tra:

| Thay đổi có thể có | Câu hỏi |
| --- | --- |
| Đổi service name | Cùng lỗi có bị chia sang service mới không? |
| Refactor vị trí/frame có ý nghĩa | Stack hiện tại còn đại diện cùng đường lỗi không? |
| Đổi cách wrap exception | Error type/message/stack có thay đổi ngoài ý định không? |
| Đổi logging hoặc SDK | Các field lỗi có được thu theo cách khác không? |
| Đổi custom fingerprint | Chính sách grouping có tạo nhóm mới hay gộp quá rộng không? |

Không coi mọi thay đổi message đều chắc chắn tạo issue mới, vì grouping có thể chuẩn hóa phần biến động. Đọc sample và cơ chế hiện tại thay vì suy từ chuỗi hiển thị.

Nếu dùng `error.fingerprint` cho backend errors, chọn ý nghĩa ổn định của nhóm lỗi. Đưa request ID, timestamp hoặc application version vào fingerprint có thể chia cùng vấn đề thành nhiều issue và làm khó theo dõi lịch sử. Ngược lại, một giá trị chung cho mọi lỗi sẽ gộp các vấn đề không liên quan.

## 5. Các trạng thái là một phần của quy trình triage

Các nhãn trạng thái trên giao diện Error Tracking có ý nghĩa vận hành:

| Trạng thái | Ý nghĩa chính |
| --- | --- |
| `FOR REVIEW` | Issue mới hoặc regressed cần được xem xét |
| `REVIEWED` | Đã triage, còn công việc cần xử lý theo ưu tiên |
| `RESOLVED` | Được xem là đã giải quyết theo trạng thái quản lý |
| `IGNORED` | Đã quyết định không cần hành động tiếp trong ngữ cảnh hiện tại |
| `EXCLUDED` | Ngừng theo dõi occurrences mới của nhóm lỗi theo khả năng loại trừ của tính năng |

Trạng thái có thể được cập nhật thủ công hoặc bởi cơ chế tự động/tích hợp. Xem Activity Timeline để biết trạng thái thay đổi lúc nào và theo đường nào. [Tài liệu Issue States in Error Tracking](https://docs.datadoghq.com/error_tracking/issue_states/).

Trạng thái không thay cho bằng chứng fix đã chạy trên production. Một PR merged, một công việc được đóng hoặc không có lỗi mới trong một thời gian có thể ảnh hưởng workflow; vẫn cần kiểm tra deployment, traffic và ca lỗi đã được sửa.

Không dùng `IGNORED` hay `EXCLUDED` chỉ để làm danh sách New ngắn lại khi chưa có quyết định về lỗi. Đặc biệt, loại trừ thay đổi dữ liệu sẽ được thu tiếp, nên cần ghi lý do và điều kiện xem xét lại trong quy trình của nhóm.

## 6. Regression cần được đọc cùng lịch sử resolved và version

Datadog mô tả regression khi một issue đã `RESOLVED` có lỗi quay lại ở version mới theo logic nhận diện, hoặc có occurrence mới trong trường hợp không có version. Issue được đưa về `FOR REVIEW` và gắn nhãn Regression. Khi có version, logic xem những version đã biết có lỗi, không chỉ nhìn một occurrence đến sau thời điểm resolved. [Tài liệu Regression Detection](https://docs.datadoghq.com/error_tracking/regression_detection/).

Điều này dẫn tới các trường hợp cần phân biệt:

| Tình huống | Cách diễn giải cần kiểm tra |
| --- | --- |
| Version cũ đã biết lỗi vẫn còn instance phục vụ | Có thể là lỗi tiếp diễn ở bản cũ, không tự là bug mới của bản vừa rollout |
| Version mới sau resolved có lỗi tương tự | Ứng viên regression cần kiểm tra |
| Thiếu version, occurrence mới sau resolved | Có thể được đánh dấu regression nhưng khó xác định artifact bị ảnh hưởng |
| Grouping đổi làm xuất hiện issue khác | Có thể là cùng nguyên nhân dưới nhóm mới, cần so sample |
| Fix chưa từng deploy dù issue đã resolved | Trạng thái workflow đi trước trạng thái hệ thống |

Không tự suy thứ tự release chỉ từ so sánh chuỗi version. Các giá trị commit hash hoặc tên build cần được nối với lịch sử triển khai của nhóm.

Khi có regression, giữ liên kết với fix trước, mẫu lỗi cũ và điều kiện tái hiện. Mục tiêu là hiểu vì sao biện pháp trước không còn đủ: code bị đảo lại, nhánh chưa được xử lý, dữ liệu mới hoặc dependency thay đổi.

## 7. Triage một issue mới bằng sample và tác động

Khi mở issue, ghi tối thiểu:

```text
Issue ID/link
Service và env
Loại lỗi, message và stack có ý nghĩa
First seen / last seen
Occurrences trong cửa sổ đang chọn
Version đã quan sát có lỗi
Endpoint hoặc tác vụ liên quan
Owner và mức ưu tiên
```

Đọc một số sample thay vì chỉ message tổng hợp. Xem lỗi phát sinh ở đâu, có cùng một nguyên nhân không, có request cuối cùng thất bại hay lỗi đã được xử lý/phục hồi.

Một dependency timeout trong lần gọi đầu có thể làm error span, trong khi retry thành công và HTTP request trả thành công. Nó vẫn đáng điều tra nếu tăng mạnh, nhưng tác động khác với mọi request đều thất bại.

Dùng APM trace, log liên quan và các tín hiệu runtime/dependency để nối từ occurrence tới đường gọi. Không lấy dòng đầu stack của framework làm kết luận root cause nếu lỗi gốc nằm trong cause chain hoặc dependency.

## 8. Xác định toàn bộ phiên bản bị ảnh hưởng

First-seen version và last-seen version là hai mốc quan sát, không nhất thiết là danh sách đầy đủ những version có lỗi. Đọc phân bố occurrences hoặc sample theo version trong cửa sổ và nguồn dữ liệu phù hợp.

Ví dụ bảng điều tra:

| Version | Bằng chứng lỗi | Traffic còn phục vụ? | Nhận xét |
| --- | --- | --- | --- |
| 2.6.2 | Có occurrences trước fix | Không còn trong phạm vi rollout hiện tại | Lịch sử issue |
| 2.7.0 | Chưa quan sát lỗi trong ca kiểm thử và cửa sổ đã chọn | Có | Ứng viên bản đã sửa, vẫn ghi giới hạn quan sát |
| 2.7.1 | Có occurrences mới | Có | Version cần kiểm tra regression |
| Không xác định | Có sample thiếu version | Chưa kết luận | Khoảng trống metadata cần xử lý |

“Chưa quan sát” không được viết thành “không thể xảy ra”. Lỗi hiếm hoặc một feature flag ít dùng có thể chưa có cơ hội xuất hiện.

Với rolling, canary hoặc blue/green, cùng thời điểm có thể có nhiều version phục vụ. Liên hệ occurrence với instance/artifact tại thời điểm phát sinh, không chỉ với version đang được đánh dấu active cuối ngày.

## 9. So sánh error rate thay vì chỉ số lỗi tuyệt đối

Một version nhận nhiều traffic thường có nhiều lỗi tuyệt đối hơn. So sánh bằng nguồn request/error metrics tương thích, không lấy occurrence count của issue làm failed-request count nếu chưa chứng minh hai đơn vị tương đương.

Ví dụ request metrics trong cùng cửa sổ:

| Version | Request | Request thất bại | Error rate |
| --- | --- | --- | --- |
| Bản ổn định | 90.000 | 1.800 | 2% |
| Bản canary | 10.000 | 400 | 4% |

Canary có ít request thất bại hơn về số tuyệt đối nhưng tỷ lệ gấp đôi. Bảng này chưa chứng minh canary có bug mới: cần kiểm tra endpoint mix, loại người dùng, dữ liệu, vùng và dependency có tương đương không.

Sau đó dùng Error Tracking để phân rã những issue xuất hiện ở từng version và lấy sample điều tra. Hai nguồn đóng vai trò khác nhau:

```text
Metrics có mẫu số phù hợp → đo mức tác động theo version
Issues và occurrences    → nhận diện hình dạng lỗi và truy vết bằng chứng
```

Một lỗi ở client hoặc nhiều log error không luôn tương đương HTTP 5xx; chọn định nghĩa thất bại phù hợp mục tiêu người dùng.

## 10. Dùng Deployment Tracking để kiểm tra mối liên hệ

Deployment Tracking của Datadog cho phép đối chiếu version qua request/error graphs, error comparison và endpoint comparison. Các khác biệt lỗi được phát hiện dựa trên dữ liệu quan sát; lỗi hiếm có thể trông như biến mất chỉ vì chưa được thấy trong version đang so. [Tài liệu Deployment Tracking](https://docs.datadoghq.com/tracing/services/deployment_tracking/).

Quy trình:

1. Chọn service và môi trường của issue.
2. Chọn version nghi ngờ cùng bản đối chứng hợp lý.
3. Xác định thời điểm version bắt đầu nhận traffic.
4. Xem error rate, endpoint và issue/error type thay đổi.
5. Mở các trace/sample tương ứng để kiểm tra đường lỗi.
6. Đối chiếu rollout, feature flags, config và thay đổi dependency.

“Lỗi tăng sau deploy” là mối liên hệ thời gian. Muốn xác nhận code gây lỗi, cần thêm bằng chứng như ca tái hiện, stack/code thay đổi, khác biệt giữa nhóm cùng điều kiện hoặc kết quả khôi phục có kiểm soát.

Nếu cả version cũ và mới cùng lỗi sau khi một downstream thay đổi, version hiện tại của caller là nơi ghi nhận ảnh hưởng, không tự là nơi tạo root cause.

## 11. Theo dõi regression theo một timeline có thể kiểm tra

Ví dụ minh họa:

```text
Ngày 1:
  Issue E-42 xảy ra trên 2.6.2
  Nhóm xác nhận điều kiện đầu vào gây lỗi

Ngày 2:
  Fix được triển khai trên 2.7.0
  Ca tái hiện đạt, traffic đại diện được quan sát
  Issue được resolved với bằng chứng triển khai

Ngày 4:
  2.7.1 bắt đầu rollout
  Có occurrences phù hợp E-42 trên 2.7.1
  Kiểm tra Activity Timeline và nhãn Regression
```

Các câu hỏi sau đó:

| Câu hỏi | Dữ liệu cần có |
| --- | --- |
| Có đúng cùng lỗi không? | Fingerprint/grouping cùng sample cũ và mới |
| Fix trước có trong artifact mới không? | Commit/build/release mapping |
| Điều kiện tái hiện có thay đổi không? | Dữ liệu đầu vào phân loại an toàn, feature/config |
| Chỉ version mới bị ảnh hưởng không? | Traffic và occurrences theo version |
| Bản cũ lỗi có còn chạy không? | Rollout/instance inventory tại thời điểm occurrence |
| Trạng thái resolved được đặt vì sao? | Activity Timeline và workflow liên quan |

Nếu sample mới cho thấy một cause khác bị custom fingerprint gộp chung, cần điều chỉnh cách phân loại theo quy trình nhóm, không vội gọi mọi thứ là cùng regression.

## 12. Cảnh báo lỗi mới và regression

Error Tracking có monitor cho New Issue và High Impact. New Issue dựa vào issue ở trạng thái For Review đáp ứng điều kiện; regression về trạng thái này nên thuộc phạm vi cần theo dõi. High Impact phục vụ các issue có tác động vượt điều kiện đã chọn. [Tài liệu Error Tracking Monitor](https://docs.datadoghq.com/monitors/types/error_tracking/).

Ví dụ cấu trúc query cho một backend New Issue monitor:

```text
error-tracking("service:orders-api env:prod")
  .source("backend")
  .new()
  .rollup("count")
  .by("issue.id")
  .last("15m") > 5
```

Đây là query minh họa về phạm vi và nhóm issue, không phải ngưỡng mặc định hay cấu hình phù hợp mọi production. Khi tạo thực tế, dùng giao diện/API được hỗ trợ để xác nhận query, cửa sổ, nguồn và threshold. `count` ở đây phải được hiểu theo metric occurrences của monitor, không tự là số người dùng bị ảnh hưởng.

Ghi rõ alert cần phục vụ ai và kèm thông tin đủ hành động: issue, service/env, version có bằng chứng, mức tác động, liên kết tới trace/log và owner. Không đưa payload hoặc dữ liệu cá nhân vào notification chỉ để nhận diện một ca lỗi.

New Issue monitor cũng có điều kiện vòng đời riêng, gồm thời điểm issue được tạo/regressed so với monitor. Không dùng một issue lịch sử bất kỳ để kết luận monitor mới phải báo hồi tố; kiểm thử bằng tình huống phù hợp tài liệu của tính năng.

## 13. Tránh bỏ sót do lọc tuổi issue hoặc triage không đầy đủ

Một bộ lọc kiểu “issue mới trong vài giờ” có thể bỏ lỗi lần đầu ảnh hưởng production nhưng đã được quan sát từ lâu ở staging. Tuổi issue toàn cục không thay cho trạng thái và phạm vi môi trường.

Datadog lưu ý New Issue monitors không mặc định dựa vào issue age để tránh các khoảng trống như vậy. Các issue còn For Review cũng có thể tạo thông báo lặp theo biến động điều kiện nếu chưa được triage đúng. [Hướng dẫn Error Tracking Monitors](https://docs.datadoghq.com/tracing/error_tracking/monitors/).

Để giảm nhiễu:

- Triage issue với owner và quyết định rõ, không chỉ đóng notification.
- Chọn cửa sổ và threshold theo lưu lượng cùng mức khẩn cấp.
- Tách cảnh báo first signal khỏi cảnh báo high impact khi nhu cầu khác nhau.
- Kiểm tra phạm vi env/service để staging không che hoặc trộn production.
- Giữ đường theo dõi lỗi hiếm nhưng nghiêm trọng, thay vì chỉ tăng mọi threshold.

Không đặt yêu cầu nhiều occurrences cho mọi loại lỗi nếu một occurrence đã có thể là sự cố nghiêm trọng của luồng quan trọng. Tiêu chí cần đến từ tác động nghiệp vụ và dữ liệu có thật.

## 14. Resolve dựa trên trạng thái triển khai và bằng chứng

Một tiêu chí resolve của nhóm có thể gồm:

| Điều kiện | Bằng chứng |
| --- | --- |
| Đã biết nguyên nhân hoặc phạm vi fix | Liên kết điều tra và thay đổi |
| Artifact chứa fix đã triển khai | Release/version và rollout |
| Ca tái hiện được kiểm tra | Kết quả trên đường chạy từng gây lỗi |
| Traffic cần thiết đã đi qua | Request/luồng nghiệp vụ trong cửa sổ quan sát |
| Không còn tác động ngoài dự kiến | Metrics và sample theo version |
| Còn giới hạn nào đã được ghi | Lỗi hiếm, batch hoặc nhóm chưa nhận traffic |

Nếu fix mới được merge nhưng chưa deploy, ghi Reviewed/đang xử lý theo workflow phù hợp thay vì xem đó là bằng chứng hệ thống đã hết lỗi.

Nếu lỗi chỉ xảy ra trong batch cuối ngày, một giờ không có occurrences giữa ngày chưa đủ kiểm tra fix. Nếu version cũ còn phục vụ, xác định việc resolve và cảnh báo còn tiếp diễn cần được quản lý như thế nào trong rollout.

Tự động hóa trạng thái có ích cho triage, nhưng không thay quy trình kiểm chứng. Khi trạng thái thay đổi ngoài ý định, đọc lịch sử thay vì đánh dấu lại nhiều lần mà không tìm nguồn thay đổi.

## 15. Chọn hành động khi một version bị nghi ngờ

| Kết quả điều tra | Hành động có thể cân nhắc theo quy trình triển khai |
| --- | --- |
| Canary có lỗi mới, tác động đáng kể và nhóm đối chứng tương đương | Dừng mở rộng, đánh giá khôi phục hoặc fix có kiểm soát |
| Lỗi ở version cũ còn tồn tại | Hoàn tất rollout bản đã kiểm chứng hoặc xử lý phần còn lại |
| Cả hai version cùng lỗi do downstream | Tập trung dependency và giảm tác động ở caller nếu cần |
| Issue mới do đổi grouping/metadata | Sửa chất lượng dữ liệu và giữ liên kết điều tra, không coi đó là fix nghiệp vụ |
| Regression được xác nhận | Mở lại công việc, nối fix trước và thêm ca kiểm chứng còn thiếu |
| Chưa đủ traffic/dữ liệu | Giữ kết luận chưa xác định và tiếp tục quan sát có mục tiêu |

Khôi phục code không luôn khôi phục schema, config hoặc feature state đã đổi. Hành động cụ thể cần phù hợp loại thay đổi; issue/version là bằng chứng đầu vào cho quyết định, không phải nút rollback tự động.

Khi user bị ảnh hưởng, có thể cần biện pháp giảm tác động trước khi hoàn tất root cause. Ghi riêng việc giảm tác động với việc issue đã được sửa dứt điểm.

## 16. Bản ghi triage và theo dõi nên chứa gì?

Một mẫu nội dung dùng trong công cụ quản lý công việc hiện có:

```yaml
issue_reference: E-42
scope:
  service: orders-api
  env: prod
classification: regression-candidate
observed_versions:
  - 2.7.1
unknown_version_samples: present
impact_evidence:
  request_metrics: link-to-approved-view
  issue_samples: link-to-issue
history:
  previously_resolved_version: 2.7.0
  prior_fix: link-to-change
next_check:
  hypothesis: verify-previous-fix-and-input-branch
  owner: owning-team
```

Đây là mẫu ghi chép minh họa, không phải schema API Datadog hoặc file cấu hình bắt buộc. Các link/tên cần thay bằng giá trị thật trong hệ thống của nhóm.

Ghi theo ba mức:

- Quan sát: có occurrence thuộc version nào trong thời gian nào.
- Giả thuyết: release hoặc điều kiện nào có thể giải thích.
- Xác nhận: ca tái hiện, code hoặc dữ liệu nào đã chứng minh nguyên nhân.

Giữ phần chưa biết như sample thiếu version hoặc coverage thấp. Một bảng báo cáo rõ giới hạn tốt hơn danh sách “affected versions” có vẻ đầy đủ nhưng đã bỏ dữ liệu không nhận diện được.

## 17. Những kết luận dễ sai

| Kết luận vội | Điều cần kiểm tra lại |
| --- | --- |
| Issue mới nghĩa bug vừa được tạo | Instrumentation, grouping và phạm vi quan sát |
| First-seen version chắc chắn là version gây ra bug | Nó là mốc quan sát, cần lịch sử code/deploy |
| Last-seen version là version duy nhất bị ảnh hưởng | Xem toàn bộ phân bố/sample trong cửa sổ |
| Resolved nghĩa fix đã phục vụ production | Deployment và ca kiểm chứng |
| Lỗi sau resolved luôn là regression của bản mới | Known versions, instance cũ và lịch sử trạng thái |
| Ít occurrences hơn nghĩa version tốt hơn | Traffic, mẫu số và cách thu dữ liệu |
| Không còn thấy lỗi nghĩa không còn lỗi | Luồng hiếm, sampling, thiếu version hoặc telemetry |
| Một request lỗi tương đương một occurrence | Có thể nhiều log/span hoặc có sampling |
| Mọi lỗi có cùng message là cùng nguyên nhân | Stack, type, service và ngữ cảnh |
| Đưa version vào fingerprint giúp theo dõi release | Nó có thể chia lịch sử cùng bug thành nhiều issue |
| Tuổi issue nhỏ là cách duy nhất báo lỗi mới ở prod | Issue có thể đã thấy ở môi trường khác |
| Tắt/exclude issue là sửa xong | Nó thay quy trình theo dõi, không sửa hành vi ứng dụng |

## 18. Bài thực hành

Dùng môi trường thử nghiệm có service/version rõ ràng và Error Tracking được cấu hình phù hợp. Tạo lỗi bằng dữ liệu giả và ca thử có kiểm soát.

Thực hiện:

1. Chuẩn bị hai version với artifact và tag có thể truy ngược.
2. Tạo một lỗi có sample/stack ổn định, xác nhận issue và first/last seen.
3. Ghi mức ảnh hưởng bằng nguồn request metrics phù hợp cùng occurrences quan sát.
4. Triển khai bản sửa, chạy ca tái hiện và ghi bằng chứng trước khi resolved.
5. Tạo lại lỗi trong một version mới theo kịch bản regression của môi trường thử.
6. Kiểm tra trạng thái, Activity Timeline, version và grouping của occurrence mới.
7. Tạo một ca lỗi ở bản cũ còn chạy để phân biệt với regression ở bản mới.
8. Thiết kế monitor lỗi mới/regression và monitor tác động với phạm vi, threshold cùng owner rõ ràng.
9. Mô phỏng một sample thiếu version và ghi giới hạn của kết luận.
10. Viết báo cáo phân biệt lỗi mới quan sát, lỗi còn tiếp diễn và regression đã được xác nhận.

Bài thực hành đạt mục tiêu khi có thể trả lời được issue nào cần xử lý, version nào có bằng chứng bị ảnh hưởng, lỗi mới ở phạm vi nào, vì sao được xem là regression và dữ liệu nào hỗ trợ quyết định triển khai tiếp theo.