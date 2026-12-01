# Thiết lập tiêu chí chấp nhận cho một cảnh báo mới

Một cảnh báo mới chỉ nên được đưa vào vận hành khi đội sở hữu có thể giải thích rõ nó phát hiện vấn đề gì, dựa trên tín hiệu đáng tin cậy nào, cần ai phản hồi và người nhận sẽ làm gì tiếp theo. Việc rule chạy được hoặc gửi được một tin nhắn thử chưa đủ để chứng minh cảnh báo có ích. Tiêu chí chấp nhận phải kiểm tra cả ý nghĩa vận hành lẫn đường truyền từ tín hiệu đến hành động.

Trong **DEVOPS_ALERTING_STRATEGY**, cảnh báo được thiết kế dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Vì vậy, tiêu chí chấp nhận cần kết nối điều kiện phát hiện với tác động thực tế, đồng thời xác nhận grouping, inhibition, routing, runbook và kiểm thử hoạt động đúng. Bài này giúp xác định ranh giới công việc và một bộ điều kiện có thể dùng để quyết định một alert đã sẵn sàng hay còn cần chỉnh sửa.

## 1. Mục tiêu của tiêu chí chấp nhận

Tiêu chí chấp nhận là những điều kiện có thể quan sát hoặc kiểm thử để đội sở hữu, người trực và người duyệt cùng hiểu thế nào là một cảnh báo đủ tốt. Một tiêu chí nên mô tả kết quả cần đạt, cách xác minh và bằng chứng cần lưu lại. Những từ chung chung như “cảnh báo nhanh”, “ít nhiễu” hoặc “định tuyến chính xác” cần được chuyển thành hành vi đo được.

Sau khi áp dụng bài học, người thiết kế có thể:

- Xác định vấn đề dịch vụ hoặc trải nghiệm người dùng mà cảnh báo cần phát hiện.
- Chọn tín hiệu, cửa sổ đánh giá và điều kiện kích hoạt phù hợp với SLI/SLO hoặc giới hạn vận hành.
- Đặt mức độ nghiêm trọng theo tác động và thời gian phản hồi cần thiết.
- Xác định nhãn, grouping, deduplication và inhibition mà không che mất cảnh báo quan trọng.
- Chỉ rõ đội sở hữu, receiver, kênh thông báo, cơ chế xác nhận và escalation.
- Cung cấp dashboard, runbook và tiêu chí xác nhận phục hồi.
- Kiểm thử toàn bộ đường truyền và lưu bằng chứng để quyết định chấp nhận.

Một cảnh báo được chấp nhận phải giúp người nhận đưa ra một hành động hoặc quyết định cụ thể. Nếu không có ai sở hữu, không có hành động khả thi hoặc không thể xác định thế nào là phục hồi, alert chưa đạt mục tiêu vận hành dù biểu thức truy vấn có hợp lệ.

## 2. Xác định phạm vi của một cảnh báo mới

Trước khi viết rule, hãy mô tả ranh giới của alert bằng một câu: “Cảnh báo này phát hiện [triệu chứng hoặc rủi ro] trên [dịch vụ/phạm vi] để [đội sở hữu] thực hiện [hành động hoặc quyết định] trong [thời gian phản hồi phù hợp].” Câu này giúp tránh việc một alert ôm quá nhiều mục tiêu hoặc phát ra tín hiệu không có chủ sở hữu.

Phạm vi nên làm rõ các yếu tố sau:

| Yếu tố | Cần xác định | Ví dụ minh họa |
|---|---|---|
| Dịch vụ | Thành phần hoặc hành trình nghiệp vụ được bảo vệ | API thanh toán của checkout |
| Môi trường | Nơi alert có hiệu lực | Production |
| Triệu chứng | Điều đang xảy ra, chưa khẳng định nguyên nhân | Tỷ lệ request 5xx tăng |
| Tác động | Người dùng hoặc SLI nào bị ảnh hưởng | Khách hàng không hoàn tất được thanh toán |
| Chủ sở hữu | Đội chịu trách nhiệm phản hồi | Đội checkout |
| Hành động mong đợi | Quyết định đầu tiên người trực cần thực hiện | Xác nhận phạm vi, kiểm tra dependency và giảm thiểu lỗi |
| Ngoài phạm vi | Điều alert không có nhiệm vụ phát hiện | Lỗi của một dịch vụ khác không thuộc luồng thanh toán |

Phạm vi đủ hẹp giúp điều kiện, severity và routing có ý nghĩa. Nếu một alert cần hai đội thực hiện hai loại hành động khác nhau, nên xem xét tách thành các alert có mục tiêu rõ ràng, hoặc xác định một owner điều phối cùng quy tắc phối hợp. Không nên để cùng một tên alert đại diện cho các triệu chứng và quy trình xử lý không liên quan.

### Phạm vi nằm trong bài toán alerting

Đối với một cảnh báo mới, công việc thường bao gồm:

- Chọn tín hiệu và xác định chất lượng dữ liệu cần có.
- Viết điều kiện phát hiện, cửa sổ đánh giá, thời gian xác nhận và điều kiện hồi phục.
- Gắn severity, nhãn sở hữu và ngữ cảnh dịch vụ.
- Cấu hình hoặc xác minh grouping, deduplication, inhibition và routing liên quan.
- Chuẩn bị nội dung thông báo, dashboard và runbook.
- Kiểm thử rule, receiver, thông báo, xác nhận, resolve và tình huống lỗi của pipeline.

Một alert đơn lẻ không tự thay thế toàn bộ nền tảng observability, quy trình quản lý incident, trực vận hành hay hoạt động postmortem. Những hệ thống và quy trình đó có thể là dependency để alert hoạt động, nhưng cần được xác định thành đầu việc riêng nếu chưa có sẵn. Việc đặt ranh giới như vậy giúp tiêu chí chấp nhận tập trung vào điều alert phải làm và các phụ thuộc cần kiểm chứng.

## 3. Tiêu chí về tín hiệu và tác động

Một điều kiện cảnh báo tốt bắt đầu từ tín hiệu phản ánh một vấn đề đáng quan tâm. Ưu tiên tín hiệu gắn với trải nghiệm người dùng hoặc SLO, chẳng hạn tỷ lệ request thành công, độ trễ, khả năng hoàn tất một giao dịch hoặc kết quả synthetic check. Chỉ số hạ tầng như CPU, bộ nhớ, dung lượng đĩa và độ dài hàng đợi có thể dùng để cảnh báo nguy cơ năng lực, nhưng severity cần tính đến việc nguy cơ đó có thể gây ảnh hưởng trong bao lâu và người trực có thể làm gì.

Khi đánh giá tín hiệu, hãy kiểm tra:

1. **Đúng ý nghĩa:** tên metric, đơn vị, nhãn và cách tính phản ánh đúng điều cần đo.
2. **Đủ mới:** dữ liệu được cập nhật trong khoảng thời gian phù hợp với tốc độ phát hiện yêu cầu.
3. **Đủ mẫu:** tỷ lệ hoặc phân vị không bị chi phối bởi vài request trong khoảng lưu lượng thấp.
4. **Có phạm vi:** có thể phân biệt dịch vụ, môi trường và vùng ảnh hưởng cần thiết.
5. **Có thể điều tra:** dashboard, logs hoặc traces cho phép người trực tìm hiểu sâu hơn.
6. **Có xử lý dữ liệu thiếu:** không coi việc mất telemetry là trạng thái khỏe mạnh.

Nếu alert phụ thuộc vào metric dạng counter, phép tính rate nên dùng cửa sổ phù hợp với tần suất scrape và mức lưu lượng. Nếu dùng histogram để đo độ trễ, cần chọn bucket hoặc hàm phân vị phù hợp với cách metric được xuất. Với lưu lượng thấp, hãy xem xét số lượng request tối thiểu hoặc cửa sổ dài hơn để một vài mẫu lỗi không tạo page sai lệch.

### Liên hệ với SLI, SLO và error budget

Khi có SLO, tiêu chí chấp nhận nên chỉ rõ alert đang bảo vệ SLI nào và phát hiện kiểu suy giảm nào. Ví dụ, một alert burn rate phát hiện error budget đang bị tiêu thụ nhanh; một alert về độ trễ có thể phát hiện một hành trình vượt ngưỡng thời gian; một alert về synthetic check phát hiện người dùng không hoàn thành được giao dịch dù metric nội bộ chưa cho thấy lỗi rõ rệt.

Không phải alert nào cũng cần dựa trực tiếp vào SLO. Cảnh báo về mất heartbeat, hết dung lượng hoặc lỗi pipeline telemetry có thể bảo vệ khả năng vận hành của nền tảng. Tuy nhiên, cần mô tả rõ vì sao tín hiệu đó đáng được thông báo và mức độ phản hồi tương ứng. Tránh gắn nhãn SLO cho một chỉ số chỉ vì nó được thu thập cùng hệ thống metrics.

## 4. Tiêu chí về điều kiện, thời gian và trạng thái

Điều kiện cần đủ chính xác để phân biệt bất thường đáng xử lý với dao động bình thường. Một alert specification nên ghi rõ biểu thức hoặc logic, cửa sổ đánh giá, thời gian `for`, điều kiện hồi phục và cách xử lý dữ liệu không có mẫu.

| Thành phần | Câu hỏi chấp nhận | Bằng chứng cần xem |
|---|---|---|
| Biểu thức | Điều kiện có đo đúng triệu chứng không? | Query hoặc rule và dữ liệu mẫu |
| Cửa sổ | Khoảng thời gian có phù hợp với đặc tính tín hiệu không? | Giải thích chọn cửa sổ, kiểm tra dữ liệu lịch sử |
| Thời gian xác nhận | Điều kiện cần tồn tại bao lâu mới phát cảnh báo? | Giá trị `for` và thử nghiệm pending/firing |
| Hồi phục | Điều kiện nào khiến alert resolved? | Kiểm thử cả chiều firing và resolved |
| Dữ liệu thiếu | Hệ thống phân biệt no data với giá trị bình thường thế nào? | Kịch bản mất metric hoặc scrape target |
| Lưu lượng thấp | Mẫu số nhỏ có gây tỷ lệ bất thường không? | Kịch bản ít request hoặc không có request |

Thời gian xác nhận quá ngắn dễ tạo false positive; quá dài làm chậm phát hiện. Ngưỡng kích hoạt và hồi phục có thể dùng hysteresis để tránh bật tắt liên tục, nhưng phải kiểm tra rằng trạng thái firing không bị giữ lại quá lâu sau khi tác động đã chấm dứt.

### Ví dụ điều kiện có thể kiểm chứng

Giả sử dịch vụ thanh toán có SLO về tỷ lệ request thành công. Một alert minh họa có thể dùng tỷ lệ HTTP 5xx vượt 5% trong cửa sổ 5 phút và duy trì liên tục 5 phút trước khi firing. Đây chỉ là số liệu giả định để minh họa cách viết tiêu chí; ngưỡng thật phải được xác định từ SLO, lưu lượng, mức nền và chính sách phản hồi của dịch vụ.

Với ví dụ đó, tiêu chí không nên dừng ở câu “tỷ lệ lỗi vượt 5%”. Cần xác nhận thêm rằng:

- Tỷ lệ được tính trên đúng tập request và đúng dịch vụ.
- Lưu lượng quá thấp được xử lý để tránh tỷ lệ thiếu ổn định.
- Alert chuyển pending rồi firing đúng thời điểm khi dữ liệu vượt điều kiện liên tục.
- Alert trở về resolved sau khi điều kiện hồi phục theo logic đã định.
- Khi dữ liệu đầu vào ngừng cập nhật, một cảnh báo telemetry riêng phát hiện tình trạng đó.

## 5. Tiêu chí về severity và khả năng hành động

Severity thể hiện mức độ ưu tiên và cách phản hồi, không đơn thuần là độ lớn của một con số. Để chấp nhận severity, người thiết kế cần mô tả tác động, mức độ khẩn cấp và thời gian mà đội trực có thể chờ trước khi hành động.

Một quy ước thường dùng có thể gồm:

| Mức | Điều kiện vận hành | Kênh và phản hồi |
|---|---|---|
| `page` | Tác động người dùng đang diễn ra hoặc nguy cơ nghiêm trọng cần phản ứng ngay | Pager/on-call; có người trực xác nhận và escalation |
| `ticket` | Vấn đề cần xử lý nhưng chưa cần đánh thức người trực tức thời | Ticket cho đội sở hữu, có hạn xử lý hoặc ưu tiên |
| `info` | Thông tin vận hành hoặc sự kiện không yêu cầu hành động ngay | Kênh theo dõi hoặc nhật ký phù hợp |

Đây là một ví dụ phân loại; mỗi tổ chức cần thống nhất tên mức và chính sách phản hồi. Tiêu chí quan trọng là cùng một severity phải dẫn đến cùng kỳ vọng về người nhận, thời gian phản hồi và cách escalation trong các hệ thống liên quan.

Một alert có tính hành động cần trả lời được:

- Triệu chứng nào đang xảy ra và ở phạm vi nào?
- Tác động nào đã được quan sát hoặc có nguy cơ xảy ra?
- Ai chịu trách nhiệm tiếp nhận?
- Bước xác nhận hoặc giảm thiểu đầu tiên là gì?
- Khi nào cần gọi đội khác hoặc nâng mức xử lý?
- Dựa vào tín hiệu nào để kết luận đã phục hồi?

Nếu alert chỉ nói “CPU cao” mà không cho biết máy hoặc dịch vụ nào, không nêu mức độ ảnh hưởng và không có hướng dẫn điều tra, người trực khó đưa ra hành động đúng. Trường hợp đó cần bổ sung ngữ cảnh hoặc giảm mức thông báo cho phù hợp.

## 6. Tiêu chí về nhãn, grouping và inhibition

Nhãn của alert vừa giúp phân biệt sự kiện vừa cung cấp dữ liệu cho routing và grouping. Một bộ nhãn cơ bản có thể gồm:

| Nhãn | Mục đích | Yêu cầu |
|---|---|---|
| `alertname` | Nhận diện loại cảnh báo | Ổn định, mô tả triệu chứng |
| `service` | Xác định dịch vụ | Khớp tên dịch vụ được đội sở hữu sử dụng |
| `team` | Xác định đội chịu trách nhiệm | Có receiver hoặc quy tắc chuyển tiếp tương ứng |
| `environment` | Phân biệt production, staging và môi trường khác | Không thiếu hoặc gán nhầm môi trường |
| `severity` | Chọn chính sách phản hồi | Thuộc tập giá trị đã thống nhất |
| `cluster` hoặc `region` | Khoanh vùng hạ tầng | Chỉ thêm khi có ích cho xử lý hoặc phân tuyến |

Không nên đưa request ID, user ID hoặc giá trị URL biến động vào nhãn alert. Những nhãn có cardinality cao làm tăng số lượng chuỗi và có thể tạo ra một alert riêng cho từng request. Thông tin chi tiết nên nằm trong log, trace hoặc annotation có kiểm soát.

### Grouping và deduplication

Tiêu chí chấp nhận grouping cần chứng minh các alert cùng một sự cố được gom thành thông báo có ích cho người trực. Nhóm phải đủ rộng để giảm lặp nhưng đủ hẹp để không trộn các dịch vụ hoặc môi trường không liên quan.

Kiểm tra tối thiểu:

- Các alert cùng dịch vụ, môi trường và phạm vi được gom theo thiết kế.
- Alert thuộc dịch vụ hoặc môi trường khác không bị nhập nhầm vào nhóm.
- Việc gửi lại cùng một alert không tạo thông báo lặp ngoài chính sách.
- Thông báo nhóm vẫn cho phép người trực xem các alert thành viên và phạm vi ảnh hưởng.
- `group_wait`, `group_interval` và `repeat_interval` không làm trễ page hoặc nhắc lại quá dày.

### Inhibition và silence

Inhibition chỉ được chấp nhận khi điều kiện nguồn, đích và nhãn so khớp đã được kiểm thử. Ví dụ, `ServiceDown` có thể ức chế `HighLatency` của cùng `service`, `environment` và `cluster`. Phải kiểm tra rằng một `ServiceDown` ở cluster A không ức chế cảnh báo của cluster B, và cảnh báo nguồn không ức chế một alert quan trọng ngoài phạm vi dự kiến.

Silence cần có matcher hẹp, lý do, người tạo và thời điểm hết hạn. Một silence không có hạn hoặc dùng matcher rộng có thể che mất sự cố thật. Tiêu chí chấp nhận cần xác nhận silence chỉ áp dụng trong thời gian và phạm vi đã định, đồng thời alert hoạt động trở lại khi silence hết hạn.

## 7. Tiêu chí về routing, receiver và runbook

Một alert firing nhưng không đến được người chịu trách nhiệm là một alert chưa hoàn thành nhiệm vụ. Do đó, tiêu chí chấp nhận phải kiểm tra route thực tế với các nhãn của alert, receiver đích, kênh gửi và hành vi khi không có người xác nhận.

Các điểm cần xác nhận:

1. `team`, `service`, `environment` và `severity` có giá trị hợp lệ.
2. Route đưa alert đến đúng đội và đúng kênh theo severity.
3. Có receiver mặc định hoặc cơ chế xử lý alert thiếu nhãn; alert production không bị rơi vào nhánh không ai nhận.
4. Receiver chấp nhận thông báo và lỗi gửi được ghi nhận, giám sát.
5. Page có người trực theo lịch, có cách xác nhận và có escalation khi quá thời gian phản hồi.
6. Thông báo resolved được xử lý đúng để người nhận biết sự kiện đã hồi phục.

Thông báo cần có tên alert, triệu chứng, dịch vụ, môi trường, severity, thời điểm bắt đầu, dashboard và runbook. Nội dung phải giúp người trực bắt đầu điều tra mà không phải đoán alert đang nói về thành phần nào.

Runbook được liên kết phải còn truy cập được và phù hợp với triệu chứng. Tối thiểu, runbook cần có cách xác nhận sự cố, bước chẩn đoán, hành động giảm thiểu được phép, tiêu chí phục hồi và đường escalation. Nếu chưa có runbook đầy đủ, alert cần có hướng dẫn tạm thời được đội sở hữu chấp thuận và một đầu việc rõ ràng để hoàn thiện trước mốc đã thống nhất.

## 8. Tiêu chí kiểm thử và bằng chứng chấp nhận

Kiểm thử cần bao phủ cả trường hợp alert được kích hoạt lẫn trường hợp không nên kích hoạt. Chỉ kiểm tra cú pháp rule không xác minh được receiver, grouping, inhibition hoặc lịch trực.

| Kịch bản | Kết quả mong đợi | Bằng chứng |
|---|---|---|
| Điều kiện chưa đạt ngưỡng | Alert không firing | Kết quả rule evaluation hoặc dữ liệu kiểm thử |
| Điều kiện vượt ngưỡng nhưng chưa đủ `for` | Alert ở pending | Trạng thái và timestamp |
| Điều kiện duy trì đủ thời gian | Alert firing | Alert instance và nhãn |
| Điều kiện hồi phục | Alert resolved theo logic đã định | Sự kiện resolved và thời điểm |
| Dữ liệu không có hoặc stale | Được phát hiện theo chính sách telemetry | Alert kiểm tra pipeline hoặc kết quả test |
| Nhiều alert cùng sự cố | Grouping và dedup hoạt động đúng | Thông báo nhóm và lịch sử gửi |
| Alert nguồn và đích cùng phạm vi | Inhibition chỉ áp dụng đúng cặp | Kết quả kiểm thử cả trường hợp khớp và không khớp |
| Các severity hoặc team khác nhau | Routing đến đúng receiver | Payload và xác nhận từ receiver |
| Người trực không xác nhận | Escalation theo chính sách | Nhật ký chuyển cấp hoặc kết quả diễn tập |
| Runbook được mở và thực hiện | Người trực tìm được bước xử lý, xác minh phục hồi | Biên bản diễn tập hoặc checklist đã hoàn tất |

Bằng chứng có thể là kết quả kiểm tra rule, ảnh chụp hoặc liên kết dashboard, payload thông báo thử, log receiver, lịch sử xác nhận, kết quả diễn tập và phiên bản runbook. Cần ghi thời điểm kiểm thử, môi trường, người thực hiện và phiên bản cấu hình để có thể truy nguyên khi alert thay đổi.

Không nên tạo tải hoặc lỗi thật trên production chỉ để đạt tiêu chí kiểm thử nếu chưa có kế hoạch, giới hạn tác động và người chịu trách nhiệm. Dữ liệu giả lập, môi trường staging hoặc receiver thử nghiệm có thể xác minh phần lớn đường truyền. Nếu cần kiểm tra một phụ thuộc chỉ có ở production, phải dùng phương pháp được đội vận hành phê duyệt và có phương án dừng.

## 9. Mẫu tiêu chí chấp nhận theo Given / When / Then

Mẫu Given / When / Then giúp viết tiêu chí rõ ràng và dễ tự động hóa. Mỗi tiêu chí chỉ nên kiểm tra một hành vi chính.

```text
Given:
  Dịch vụ checkout-api đang được giám sát ở production.
  Metric tỷ lệ lỗi có dữ liệu mới và nhãn service/environment hợp lệ.
When:
  Tỷ lệ lỗi vượt ngưỡng đã phê duyệt liên tục đủ cửa sổ xác nhận.
Then:
  Alert chuyển sang firing với đúng service, team, environment và severity.
  Thông báo được gửi đến receiver của đội checkout.
  Thông báo có dashboard và runbook hợp lệ.
```

Các tiêu chí bổ sung có thể được viết như sau:

```text
Given: Alert nguồn ServiceDown đang firing cho checkout-api ở cluster-a.
When: Alert HighLatency của checkout-api ở cluster-a firing.
Then: Thông báo HighLatency bị inhibition theo quy tắc đã định.
And: HighLatency của checkout-api ở cluster-b vẫn được xử lý bình thường.
```

```text
Given: Điều kiện của alert đã trở lại bình thường.
When: Rule được đánh giá và trạng thái hồi phục được xác nhận.
Then: Alert chuyển sang resolved và trạng thái được truyền đến receiver.
And: Người trực có thể xác định sự kiện đã kết thúc.
```

Ví dụ cần thay tên dịch vụ, ngưỡng, thời gian, nhãn và receiver bằng giá trị đã được đội sở hữu phê duyệt. Không sao chép nguyên các con số minh họa vào production nếu chưa có cơ sở từ SLO và hành vi tải.

## 10. Quyết định chấp nhận và điều kiện chưa đạt

Sau khi kiểm thử, người duyệt cần xem xét tiêu chí theo mức độ ảnh hưởng. Có thể dùng ba kết quả đơn giản:

- **Chấp nhận:** các điều kiện bắt buộc đều đạt; owner, severity, routing, runbook và kiểm thử đầu cuối đã được xác nhận.
- **Chấp nhận có điều kiện:** chỉ còn việc hoàn thiện không làm mất khả năng phát hiện hoặc tiếp nhận an toàn; mỗi việc có owner và hạn hoàn thành rõ ràng. Không dùng kết quả này để bỏ qua lỗi route, thiếu người trực hoặc inhibition sai.
- **Yêu cầu chỉnh sửa:** còn lỗi có thể khiến alert phát hiện sai, gửi nhầm, bị che, không có người nhận hoặc không thể hành động.

Các vấn đề thường khiến alert chưa thể chấp nhận gồm:

- Không chứng minh được tín hiệu có liên quan đến tác động dịch vụ hoặc rủi ro vận hành.
- Không có owner hoặc không xác định được ai phải phản hồi.
- Severity không tương ứng với chính sách trực và thời gian phản hồi.
- Dữ liệu thiếu có thể bị hiểu nhầm là dịch vụ bình thường.
- Grouping hoặc inhibition có thể gộp nhầm hay che cảnh báo quan trọng.
- Route không có receiver hợp lệ hoặc chưa kiểm tra việc giao nhận.
- Thông báo thiếu ngữ cảnh, runbook không truy cập được hoặc không có tiêu chí phục hồi.
- Chưa thử trạng thái firing, resolved và các tình huống biên quan trọng.

Việc chấp nhận cần lưu người duyệt, ngày quyết định, phạm vi môi trường và các điều kiện còn lại. Khi thay đổi biểu thức, nhãn, severity, route, inhibition hoặc runbook, cần đánh giá lại những tiêu chí bị ảnh hưởng; một chỉnh sửa nhỏ về matcher cũng có thể thay đổi phạm vi alert được gửi.

## 11. Duy trì chất lượng sau khi chấp nhận

Chấp nhận là một mốc kiểm soát, không phải bảo đảm alert sẽ luôn đúng khi dịch vụ thay đổi. Đội sở hữu nên xem lại alert sau sự cố, sau thay đổi SLO hoặc kiến trúc, và trong các đợt rà soát định kỳ.

Một số tín hiệu cho thấy cần đánh giá lại:

- Alert thường xuyên firing nhưng không dẫn đến hành động.
- Người trực nhận nhiều thông báo lặp hoặc thường xuyên silence alert.
- Sự cố thực tế xảy ra nhưng alert không firing hoặc firing quá muộn.
- Alert đến sai đội, không có người xác nhận hoặc escalation không hoạt động.
- Runbook, dashboard hoặc nhãn dịch vụ đã lỗi thời.
- Inhibition che mất tín hiệu cần thiết hoặc grouping làm mất khả năng phân biệt phạm vi.

Có thể theo dõi actionable alert ratio, false positive rate, delivery success rate, thời gian từ firing đến xác nhận và thời gian phát hiện. Các chỉ số này cần định nghĩa nhất quán và được đọc cùng bối cảnh sự cố; giảm số lượng page tự nó không chứng minh chất lượng tăng nếu các sự cố thật bị bỏ sót.

Khi alert không còn hữu ích, đội sở hữu cần điều chỉnh ngưỡng, thời gian, nhãn, grouping, route hoặc runbook; nếu mục tiêu phát hiện không còn cần thiết, hãy loại bỏ theo quy trình thay đổi có kiểm soát. Mọi thay đổi quan trọng cần được kiểm thử lại ở các chặng có liên quan.

## 12. Checklist chấp nhận trước khi đưa vào vận hành

Checklist sau có thể dùng trong buổi review. Một mục chỉ được đánh dấu đạt khi có bằng chứng hoặc người chịu trách nhiệm xác nhận rõ ràng.

- [ ] Mục tiêu alert mô tả triệu chứng, dịch vụ, tác động và hành động mong đợi.
- [ ] Có owner và phạm vi môi trường rõ ràng.
- [ ] Tín hiệu đúng ý nghĩa, đủ mới, đủ mẫu và có cách xử lý dữ liệu thiếu.
- [ ] Điều kiện, ngưỡng, cửa sổ, `for` và logic hồi phục được giải thích.
- [ ] Mối liên hệ với SLI/SLO hoặc rủi ro vận hành được nêu rõ.
- [ ] Severity khớp với tác động và chính sách phản hồi.
- [ ] Nhãn cần thiết có mặt, nhất quán và không chứa cardinality cao không cần thiết.
- [ ] Grouping và dedup đã được thử với alert cùng nhóm và khác nhóm.
- [ ] Inhibition và silence đã được kiểm tra cả trường hợp áp dụng lẫn không áp dụng.
- [ ] Routing, receiver, fallback, xác nhận và escalation đã được xác minh.
- [ ] Thông báo có dashboard, ngữ cảnh và runbook truy cập được.
- [ ] Đã kiểm thử pending, firing, resolved, no data và các tình huống biên liên quan.
- [ ] Có bằng chứng, người duyệt, ngày quyết định và kế hoạch rà soát.

Nếu một mục bắt buộc chưa đạt, cần ghi rõ vấn đề, tác động và người chịu trách nhiệm khắc phục trước khi đưa alert vào phạm vi vận hành đã định. Một cảnh báo chỉ thực sự sẵn sàng khi nó phát hiện đúng điều cần biết, đến đúng người, không che khuất tín hiệu quan trọng và hỗ trợ người trực thực hiện bước tiếp theo.
