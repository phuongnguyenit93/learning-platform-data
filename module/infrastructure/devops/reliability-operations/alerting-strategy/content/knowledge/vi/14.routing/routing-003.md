# Chọn tuyến mặc định cho cảnh báo chưa xác định được đội

Một cảnh báo có thể được tạo đúng, có severity phù hợp và mô tả rõ triệu chứng, nhưng vẫn không dẫn đến hành động nếu nhãn đội sở hữu bị thiếu, sai hoặc không còn khớp với cấu hình định tuyến. Khi đó, cảnh báo có nguy cơ bị bỏ qua, gửi vào một kênh không có người trực hoặc bị chuyển qua lại giữa các đội. Vì vậy, hệ thống cần một **tuyến mặc định (default route)** có người chịu trách nhiệm tiếp nhận những cảnh báo chưa xác định được đội xử lý.

Trong **DEVOPS_ALERTING_STRATEGY**, tuyến mặc định là một phần của cơ chế định tuyến an toàn. Nó bảo đảm cảnh báo không bị rơi khỏi luồng xử lý khi metadata ownership chưa hoàn chỉnh. Tuyến này cần phân biệt mức độ khẩn cấp, có người trực hoặc nhóm triage chịu trách nhiệm, có runbook và có đường chuyển cấp. Tuyến mặc định cũng tạo tín hiệu để nhóm sửa lỗi metadata gốc thay vì để cảnh báo tiếp tục đi qua một đường dự phòng mãi mãi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khi nào cảnh báo cần đi vào default route và vì sao không nên để alert không khớp route bị bỏ rơi.
2. Thiết kế receiver mặc định cho cảnh báo thiếu hoặc không nhận diện được owner team.
3. Phân biệt fallback theo severity với route chuyên biệt theo team/service.
4. Viết cây định tuyến Alertmanager có thứ tự match rõ ràng.
5. Thiết kế triage, acknowledgement, escalation và sửa metadata sau khi nhận fallback alert.
6. Kiểm thử các trường hợp thiếu team, team không hợp lệ, severity không nhận diện được và receiver gặp lỗi.

## 1. Default route giải quyết vấn đề gì?

Trong Alertmanager, cây `route` xác định receiver cho alert dựa trên labels. Route gốc có một receiver mặc định; các route con có thể match các labels như `team`, `service`, `environment` và `severity`. Khi không có route con nào phù hợp, alert được xử lý bởi receiver của route cha.

Điều này đặc biệt quan trọng với alert có ownership chưa rõ:

- Label `team` bị thiếu vì rule cũ chưa được cập nhật.
- Label `team` chứa tên đội đã đổi hoặc sai chính tả.
- Service mới được triển khai nhưng chưa có mapping owner trong service catalog.
- Một alert dùng severity mới mà cây route chưa xử lý.
- Một rule tổng hợp hoặc alert từ hệ thống bên ngoài không mang đủ metadata để match route chuyên biệt.

Nếu không có receiver mặc định được vận hành thực sự, một alert không match route chuyên biệt có thể đi tới receiver mặc định không phù hợp, chẳng hạn một mailbox ít được theo dõi. Với page khẩn cấp, điều này làm chậm phản ứng và kéo dài ảnh hưởng tới người dùng.

**Default route không xác định được owner thực sự.** Nó chỉ bảo đảm một nhóm chịu trách nhiệm triage nhận alert, xác minh service và chuyển tới owner đúng. Việc tra cứu ownership vẫn cần service catalog, runbook hoặc quy trình điều phối.

## 2. Phân biệt route chuyên biệt và route mặc định

Một cây định tuyến thường có ba lớp:

| Lớp | Mục đích | Ví dụ |
|---|---|---|
| Route chuyên biệt theo owner | Gửi alert tới đội đã xác định rõ | `team=commerce-platform` và `severity=page` tới lịch trực Commerce |
| Fallback theo mức khẩn cấp | Gửi alert quan trọng nhưng không match owner cụ thể tới đội trực trung tâm | Bất kỳ `severity=page` chưa match route trước đó tới Central On-call |
| Default receiver ở route gốc | Tiếp nhận alert còn lại, ví dụ ticket hoặc cảnh báo chưa khẩn | Alert không match route con tới Central Triage |

Tuyến chuyên biệt nên được ưu tiên trước tuyến fallback chung. Nếu một alert đã match route của đội sở hữu, nó nên được gửi tới đội đó theo chính sách đã thống nhất. Nếu không match, route fallback sẽ tiếp nhận.

Cần phân biệt hai tình huống:

- **Không biết owner:** thiếu `team`, team không có trong danh mục hoặc service chưa được ánh xạ. Đây là trường hợp cần triage và sửa metadata.
- **Biết owner nhưng không gửi được notification:** receiver của team bị lỗi, endpoint timeout hoặc provider từ chối. Đây là lỗi giao nhận; cần retry, HA, cảnh báo receiver và escalation theo chính sách. Default route không tự động trở thành fallback cho mọi lỗi gửi của receiver.

Không nên dùng default route để che giấu lỗi cấu hình lâu dài. Nó là hàng rào bảo vệ và nơi tiếp nhận tạm thời, đồng thời cần tạo ra công việc sửa nguyên nhân gốc.

## 3. Chọn receiver mặc định có người chịu trách nhiệm

Receiver mặc định nên thuộc một chức năng vận hành được phân công rõ ràng, chẳng hạn Central On-call, Reliability Triage hoặc Operations Duty. Tên nhóm không quan trọng bằng việc có người thực sự nhận và xử lý cảnh báo.

Một receiver mặc định cần có:

- **Owner của receiver:** đội hoặc vai trò chịu trách nhiệm duy trì endpoint, lịch trực và quy trình triage.
- **Kênh nhận phù hợp severity:** page khẩn qua hệ thống on-call; ticket hoặc notify ít khẩn qua queue triage.
- **Acknowledgement:** thời hạn xác nhận đã nhận page và cách xác định người đang xử lý.
- **Escalation:** đường chuyển cấp nếu không có người xác nhận hoặc không tìm được owner.
- **Runbook:** hướng dẫn nhận diện service, tra service catalog, xác định owner và chuyển tiếp alert.
- **Theo dõi chất lượng:** số alert fallback, thời gian triage, tỷ lệ không tìm được owner và lỗi định tuyến.
- **Phạm vi hoạt động:** lịch trực, múi giờ, ngày nghỉ và người dự phòng nếu chức năng không trực 24/7.

Không nên gửi mọi alert chưa rõ owner tới một kênh chat chung mà không có người chịu trách nhiệm. Một kênh có nhiều thành viên không đồng nghĩa có người đang trực. Với alert severity cao, cần một lịch trực hoặc cơ chế page có acknowledgement.

## 4. Xây dựng cây route với fallback theo severity

Ví dụ sau dùng hai route chuyên biệt cho team đã biết, một route fallback cho mọi page chưa match trước đó và receiver gốc cho phần còn lại:

~~~yaml
route:
  receiver: central-triage
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="commerce-platform"
        - severity="page"
      receiver: commerce-oncall

    - matchers:
        - team="data-platform"
        - severity="page"
      receiver: data-oncall

    - matchers:
        - severity="page"
      receiver: central-oncall

    - matchers:
        - severity="ticket"
      receiver: central-triage
~~~

Cách hoạt động:

1. Alert có `team=commerce-platform` và `severity=page` đi tới `commerce-oncall`.
2. Alert có `team=data-platform` và `severity=page` đi tới `data-oncall`.
3. Alert `severity=page` không match hai route chuyên biệt, ví dụ thiếu team hoặc team không được nhận diện, đi tới `central-oncall`.
4. Alert `severity=ticket` không match route page đi tới `central-triage`.
5. Alert không match route con nào khác dùng receiver của route gốc là `central-triage`.

Các route con được xét theo thứ tự. Mặc định, khi một route con match, Alertmanager không tiếp tục xét các sibling route tiếp theo trừ khi cấu hình `continue: true`. Trong ví dụ này, không bật `continue` để một alert không bị gửi đồng thời tới route chuyên biệt và fallback chung. Nếu có nhu cầu gửi song song tới nhiều receiver, đó phải là quyết định có chủ đích và được kiểm thử để tránh page trùng.

Cây route là ví dụ minh họa. Cần thay tên receiver, labels và chính sách severity bằng quy ước thực tế của tổ chức. Route gốc luôn cần một receiver hợp lệ; không để default receiver chỉ là tên placeholder chưa được cấu hình.

## 5. Xử lý alert thiếu team và team không hợp lệ

Alert thiếu `team` và alert có `team` không hợp lệ đều có thể không match route chuyên biệt. Nhưng cách triage nên khác nhau:

| Trường hợp | Ví dụ | Hành động triage |
|---|---|---|
| Không có label team | `service=checkout`, không có `team` | Tra service catalog bằng `service`; xác định owner hiện hành |
| Team đã ngừng sử dụng | `team=legacy-payments` | Tra mapping đội cũ sang đội kế nhiệm; xác minh với catalog owner |
| Sai chính tả | `team=commerce-platfrom` | So khớp danh sách team hợp lệ; không tự đoán nếu có nhiều khả năng |
| Service mới chưa đăng ký | `service=new-checkout` | Chuyển tới nhóm onboarding/service ownership để xác lập owner |
| Team hợp lệ nhưng route chưa được cấu hình | `team=commerce-platform` nhưng không có route | Dùng fallback, sau đó bổ sung route và kiểm thử |
| Severity không hợp lệ | `severity=urgent` trong khi policy chỉ dùng `page`, `ticket`, `warning` | Dùng default receiver, xác minh mức khẩn cấp và sửa schema |

Alertmanager không tự tra cứu service catalog hoặc biết một giá trị `team` có hợp lệ hay không nếu không có cơ chế tích hợp riêng. Cây route match labels theo cấu hình tĩnh. Vì vậy, route mặc định cần được thiết kế để mọi alert không match route cụ thể vẫn có nơi tiếp nhận.

Không nên viết một danh sách regex quá rộng để đoán team từ tên service, namespace hoặc alertname. Quy tắc suy luận sai có thể gửi page tới đội không có quyền xử lý. Nếu có bước enrichment đáng tin cậy từ service catalog trước Alertmanager, hãy dùng nó để bổ sung owner; nếu enrichment thất bại, giữ alert trong fallback.

## 6. Phân biệt page fallback với ticket fallback

Tuyến mặc định nên giữ mức khẩn cấp của alert. Không nên hạ mọi alert thiếu owner thành ticket, vì một sự cố ảnh hưởng nghiêm trọng tới người dùng có thể bị trì hoãn. Cũng không nên page trung tâm cho mọi cảnh báo thông tin, vì điều đó gây quá tải và làm giảm khả năng phản ứng.

Một chính sách mẫu:

| Severity | Owner đã biết | Owner chưa biết |
|---|---|---|
| `page` | Page lịch trực của team | Page Central On-call |
| `ticket` | Ticket/queue của team | Ticket Central Triage |
| `warning` | Kênh theo dõi của team | Central Triage hoặc dashboard theo dõi |
| `info` | Dashboard/event theo policy | Ghi nhận theo dõi; không page chỉ vì thiếu owner |

Severity phải được gán theo tác động và yêu cầu phản hồi, không dựa vào việc có hay không có owner. Thiếu metadata là một vấn đề cần sửa, nhưng không tự động làm sự cố ít nghiêm trọng hơn.

Với `page` fallback, Central On-call cần có quyền điều phối và khả năng gọi các đội chuyên môn. Nếu không có người trực trung tâm, phải định nghĩa một cơ chế thay thế có acknowledgement và escalation cụ thể.

## 7. Quy trình triage khi nhận default-route alert

Người nhận fallback cần có quy trình ngắn và nhất quán:

1. **Xác nhận nhận cảnh báo:** acknowledgement theo thời hạn của severity; chỉ định một người điều phối nếu cần.
2. **Đọc dữ kiện:** kiểm tra `alertname`, `service`, `environment`, `region`, `severity`, giá trị, ngưỡng và cửa sổ.
3. **Tra owner:** dùng `service` hoặc định danh workload để tìm đội trong service catalog.
4. **Xác minh route:** kiểm tra team label có thiếu, sai hoặc chưa được cấu hình trong cây route.
5. **Chuyển tiếp có xác nhận:** liên hệ lịch trực của owner; ghi nhận người nhận và thời điểm bàn giao.
6. **Giữ trách nhiệm cho tới khi nhận bàn giao:** không đóng hoặc bỏ page chỉ vì đã gửi link tới đội khác.
7. **Ghi nhận metadata gap:** tạo ticket sửa rule, catalog hoặc route để lần sau alert đi đúng nơi.
8. **Theo dõi phục hồi:** nếu alert vẫn firing hoặc tác động tăng, Central On-call tiếp tục điều phối theo incident policy.

Với sự cố lớn, Central On-call có thể giữ vai trò incident coordination cho đến khi service owner nhận trách nhiệm kỹ thuật. Việc chuyển tiếp không nên làm mất acknowledgement, timeline hoặc trạng thái cảnh báo.

## 8. Nội dung cần có trong fallback notification

Thông báo gửi tới tuyến mặc định cần đủ thông tin để triage ngay cả khi `team` bị thiếu. Tối thiểu nên có:

| Trường | Mục đích |
|---|---|
| `alertname` | Xác định loại điều kiện đã kích hoạt |
| `service` hoặc workload ID | Tra cứu owner trong catalog |
| `environment` | Phân biệt production, staging và môi trường khác |
| `severity` | Chọn page, ticket hay notify |
| `region`/`cluster` | Xác định phạm vi nếu có |
| `team` | Hiển thị giá trị nhận được hoặc ghi rõ không có |
| `summary` | Mô tả triệu chứng quan sát được |
| `description` | Giá trị, ngưỡng, cửa sổ và thời điểm |
| `runbook_url` | Hướng dẫn triage khi owner chưa rõ |
| `service_catalog_url` | Nơi tra cứu owner và dependency |

Nếu label `team` không tồn tại, template không nên giả định nó luôn có giá trị. Có thể hiển thị “owner chưa xác định” trong nội dung notification hoặc để trống theo cách trình bày rõ ràng. Không đưa URL hoặc giá trị đo động vào labels chỉ để làm notification phong phú hơn.

Ví dụ nội dung:

~~~text
[FALLBACK PAGE] CheckoutErrorRatioHigh
Service: checkout
Environment: production
Region: ap-southeast
Owner team: chưa xác định (team label missing)
Observed: error ratio 4.2% trong 5 phút
Condition: vượt ngưỡng 2% và đã duy trì 3 phút
Impact: request checkout đang thất bại nhiều hơn mức mục tiêu
Next action: tra service catalog, xác định owner và mở runbook triage
Runbook: <central-triage-runbook>
Service catalog: <service-catalog-entry>
~~~

Các giá trị và URL trên chỉ là ví dụ. Nội dung thực tế cần lấy từ alert labels/annotations và tài nguyên của tổ chức.

## 9. Theo dõi alert không có owner như một vấn đề chất lượng

Fallback không nên trở thành con đường bình thường cho mọi alert. Nếu cùng một service liên tục đi qua central route, cần sửa metadata hoặc cây route. Hãy theo dõi các chỉ số vận hành như:

- Số alert fallback theo ngày/tuần.
- Tỷ lệ alert production thiếu `team` hoặc dùng giá trị team không hợp lệ.
- Thời gian từ lúc fallback nhận alert đến khi tìm được owner.
- Thời gian acknowledgement và bàn giao.
- Tỷ lệ alert fallback phải chuyển qua nhiều đội.
- Số alert lặp lại vì service catalog hoặc route chưa cập nhật.
- Số notification fallback bị bỏ lỡ hoặc receiver giao nhận thất bại.

Có thể tạo một ticket hoặc cảnh báo chất lượng metadata khi số lượng fallback tăng bất thường. Tuy nhiên, đừng tạo một page mới cho từng alert fallback chỉ để báo rằng metadata thiếu; hãy tổng hợp theo service hoặc rule để nhóm phụ trách sửa tận gốc.

Một quy trình quản trị hữu ích là yêu cầu mỗi alert rule production phải có `service`, `environment`, `severity` và `team` theo schema chuẩn. CI hoặc rule review có thể kiểm tra các trường bắt buộc trước khi triển khai. Service catalog cần có owner cho từng service active và quy trình cập nhật khi đội thay đổi.

## 10. Fallback khi receiver mặc định gặp sự cố

Default receiver cũng là một thành phần vận hành và có thể bị lỗi. Nếu webhook Central Triage timeout hoặc lịch trực trung tâm không có người nhận, alert vẫn có thể không đến được người chịu trách nhiệm.

Cần thiết kế riêng cho độ tin cậy của receiver:

- Dùng endpoint có HA hoặc dịch vụ notification có cơ chế dự phòng.
- Theo dõi lỗi gửi, timeout và retry của Alertmanager.
- Có cảnh báo về notification delivery failure tới một kênh độc lập nếu phù hợp.
- Quy định escalation khi không có acknowledgement.
- Kiểm thử receiver bằng alert tổng hợp định kỳ.
- Duy trì một đường liên hệ dự phòng ngoài chính kênh đang được giám sát nếu hệ thống notification gặp sự cố.

Không giả định Alertmanager sẽ tự chuyển sang receiver khác chỉ vì receiver được chọn trả lỗi. Route xác định receiver dựa trên labels; lỗi giao nhận cần được xử lý bằng retry, HA, giám sát receiver và escalation theo kiến trúc notification.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Route gốc trỏ tới mailbox không có người theo dõi | Alert không có owner vẫn bị bỏ sót | Dùng Central Triage có owner và SLA |
| Hạ severity của alert thiếu team | Page quan trọng bị trì hoãn | Giữ severity theo tác động; page tới Central On-call |
| Gửi mọi alert fallback tới tất cả đội | Nhiều đội nhận cùng page và không rõ ai chịu trách nhiệm | Dùng một đầu mối triage có quyền điều phối |
| Dùng regex đoán team từ service name | Có thể route nhầm đội | Tra service catalog hoặc dùng fallback |
| Bật `continue: true` không chủ đích | Một alert có thể đi nhiều receiver và tạo notification trùng | Chỉ bật khi fan-out được yêu cầu và đã kiểm thử |
| Không có runbook fallback | Người nhận không biết tra owner ở đâu | Cung cấp catalog, bước triage và escalation |
| Đóng fallback alert ngay khi forward | Bàn giao có thể chưa được xác nhận | Giữ trách nhiệm tới khi owner acknowledge |
| Không theo dõi số alert fallback | Lỗi metadata kéo dài không được xử lý | Báo cáo và review định kỳ |
| Nghĩ receiver lỗi sẽ tự dùng default route | Notification có thể vẫn thất bại | Thiết kế retry, HA và escalation riêng |

## 12. Kịch bản kiểm thử cây định tuyến

Trước khi bật cấu hình production, hãy tạo alert thử nghiệm với các tổ hợp labels sau:

| Kịch bản | Labels chính | Receiver mong đợi |
|---|---|---|
| Team hợp lệ, page | `team=commerce-platform`, `severity=page` | `commerce-oncall` |
| Team hợp lệ khác, page | `team=data-platform`, `severity=page` | `data-oncall` |
| Thiếu team, page | Không có `team`, `severity=page` | `central-oncall` |
| Team không được nhận diện, page | `team=unknown-team`, `severity=page` | `central-oncall` |
| Team sai chính tả, page | `team=commerce-platfrom`, `severity=page` | `central-oncall` |
| Thiếu team, ticket | Không có `team`, `severity=ticket` | `central-triage` |
| Severity không được định nghĩa | `team=unknown-team`, `severity=urgent` | Receiver gốc `central-triage`, đồng thời ghi nhận schema gap |
| Không có service label | `severity=page` | `central-oncall`; triage phải ghi nhận thiếu định danh service |

Với mỗi trường hợp, kiểm tra:

1. Alert có match đúng route đầu tiên không?
2. Có notification nào bị gửi tới receiver ngoài dự kiến không?
3. Grouping có gom đúng phạm vi service/environment không?
4. Nội dung có hiển thị rõ owner thiếu hoặc không hợp lệ không?
5. Người nhận có thể tra service catalog và mở runbook không?
6. Acknowledgement và escalation có hoạt động đúng thời hạn không?
7. Sau khi sửa team label hoặc route, alert mới có đi tới receiver chuyên biệt không?

Nên thử cả trạng thái firing, resolved và notification retry. Đếm notification ở receiver thực tế, không chỉ xem route matcher trong file cấu hình.

## 13. Checklist trước khi phát hành default route

- [ ] Route gốc có receiver thật, được giám sát và có owner.
- [ ] Page chưa xác định owner đi tới Central On-call hoặc chức năng trực tương đương.
- [ ] Ticket/warning chưa xác định owner đi tới Central Triage phù hợp.
- [ ] Route chuyên biệt theo team được đặt trước route fallback chung.
- [ ] Thứ tự route và hành vi `continue` được hiểu rõ, không tạo fan-out ngoài ý muốn.
- [ ] Alert thiếu team hoặc team không hợp lệ vẫn có receiver.
- [ ] Notification hiển thị service, environment, severity, triệu chứng và trạng thái owner.
- [ ] Runbook fallback chỉ rõ cách tra service catalog và bàn giao.
- [ ] Có acknowledgement, escalation và người dự phòng.
- [ ] Lỗi giao nhận của default receiver được theo dõi riêng.
- [ ] Có metric hoặc báo cáo về số lượng và thời gian xử lý fallback alert.
- [ ] Đã kiểm thử team hợp lệ, thiếu team, team lạ, severity lạ, resolved và retry.

## Kết luận

Default route bảo đảm alert chưa xác định được owner vẫn đến một chức năng vận hành có người chịu trách nhiệm. Cây định tuyến nên ưu tiên route chuyên biệt theo team đã biết, sau đó dùng fallback theo severity và receiver gốc cho các alert còn lại. Page khẩn cần tới Central On-call; ticket hoặc cảnh báo ít khẩn có thể tới Central Triage. Người nhận phải tra service catalog, xác minh owner, bàn giao có acknowledgement và tạo công việc sửa metadata. Khi receiver mặc định được giám sát, có runbook, escalation và được kiểm thử, lỗi ownership không còn khiến cảnh báo rơi khỏi quy trình phản hồi sự cố.
