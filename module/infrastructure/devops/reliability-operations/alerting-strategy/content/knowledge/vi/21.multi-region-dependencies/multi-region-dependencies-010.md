# Kiểm thử tình huống mất đồng thời dịch vụ và kênh thông báo

Trong module **DEVOPS_ALERTING_STRATEGY**, kiểm thử mất đồng thời dịch vụ và kênh thông báo xác minh rằng tổ chức vẫn phát hiện được sự cố nghiêm trọng, chuyển thông tin tới người có trách nhiệm và duy trì khả năng điều phối khi nhiều phụ thuộc cùng hỏng. Một hệ thống có thể phát hiện API ngừng phục vụ nhưng không gửi được page vì notification provider, DNS, mạng ra ngoài hoặc nền tảng định danh cũng gặp sự cố. Khi hai lỗi xảy ra cùng lúc, dashboard nội bộ có thể vẫn ghi nhận alert firing trong khi không ai nhận được thông báo.

Bài học này hướng dẫn thiết kế kịch bản thử nghiệm, lựa chọn điểm quan sát độc lập, xây đường thông báo dự phòng, kiểm tra xác nhận nhận cảnh báo và phục hồi sau fault injection. Mục tiêu là kiểm chứng toàn bộ chuỗi từ phát hiện đến hành động của người trực, không chỉ kiểm tra alert rule.

## 1. Hiểu đúng bài toán lỗi đồng thời

Cần tách ba trạng thái thường bị gộp làm một:

- **Dịch vụ bị lỗi:** người dùng không thể thực hiện hành động hoặc không nhận được kết quả đúng hạn.
- **Kênh thông báo bị lỗi:** alert được tạo nhưng không thể chuyển tới người trực qua một hoặc nhiều phương tiện.
- **Khả năng điều phối bị lỗi:** hệ thống không thể mở incident, tra cứu danh sách trực, xác thực người nhận hoặc cập nhật trạng thái xử lý.

Ví dụ, checkout API ở region A mất kết nối database trong khi notification webhook của đội trực cũng không truy cập được do sự cố DNS hoặc egress ở cùng region. Alertmanager có thể vẫn đánh dấu alert firing, nhưng webhook không tới nơi nhận. Nếu công cụ giám sát, alert router và notification provider đều đặt trong cùng vùng lỗi, tổ chức có thể mất cả tín hiệu lẫn khả năng thông báo.

Do đó, cần kiểm tra độc lập các chặng: phát hiện, tạo alert, định tuyến, gửi, nhà cung cấp tiếp nhận, thiết bị hoặc người nhận nhận được, và người trực xác nhận. Thành công ở một chặng không chứng minh các chặng sau đã thành công.

## 2. Vẽ bản đồ phụ thuộc của đường cảnh báo

Trước khi thử nghiệm, lập sơ đồ từ nguồn tín hiệu đến người trực. Ghi rõ region, network, DNS, identity provider, secret store, queue, notification gateway, nhà cung cấp viễn thông và thiết bị nhận.

```mermaid
flowchart LR
  A[Service và telemetry] --> B[External monitor]
  B --> C[Alert evaluation]
  C --> D[Alert router / durable queue]
  D --> E[Primary notification provider]
  E --> F[Thiết bị người trực]
  D --> G[Fallback provider độc lập]
  G --> H[Voice / SMS / alternate device]
  H --> I[On-call acknowledgement]
  F --> I
  I --> J[Incident coordination]
```

Sơ đồ phải thể hiện những thành phần nào dùng chung một phụ thuộc. Hai kênh chỉ khác tên nhưng cùng dùng một webhook, DNS resolver, cloud region, identity provider hoặc nhà mạng thì không thực sự độc lập. Một đường dự phòng chỉ hữu ích khi vẫn hoạt động trong failure domain mà đường chính đang gặp lỗi.

Kiểm tra các phụ thuộc thường bị bỏ sót:

- **Vị trí giám sát:** probe có chạy bên ngoài region của dịch vụ và bên ngoài mạng của notification provider không?
- **Control plane:** alert evaluator, router, queue và cấu hình routing có tồn tại ở region khác hoặc có bản sao phục hồi không?
- **DNS và network egress:** đường dự phòng có dùng resolver, NAT gateway, firewall hoặc proxy giống đường chính không?
- **Identity và secrets:** người trực có thể nhận cảnh báo và mở runbook khi SSO, IAM hoặc secret store gặp lỗi không?
- **Danh bạ và lịch trực:** hệ thống có cache hoặc bản sao ngoài băng của người trực hiện tại và người thay thế không?
- **Thiết bị nhận:** fallback có phụ thuộc vào cùng điện thoại, ứng dụng, tài khoản hoặc kết nối dữ liệu không?
- **Điều phối incident:** có thể mở cầu hội nghị hoặc gọi nhóm khi công cụ quản lý incident không truy cập được không?

Không coi hai endpoint là hai đường độc lập nếu chúng cùng nằm trong một failure domain. Ghi lại dependency owner và cách xác minh từng phụ thuộc trong runbook.

## 3. Xây các lớp phát hiện độc lập

Đối với sự cố dịch vụ, giữ ít nhất một tín hiệu từ bên ngoài vùng bị ảnh hưởng. External synthetic check nên thực hiện hành trình đại diện của người dùng qua DNS công khai, TLS, gateway và endpoint nghiệp vụ. Chỉ kiểm tra process còn sống hoặc cổng TCP mở sẽ bỏ sót trường hợp ứng dụng trả lỗi hoặc thao tác nghiệp vụ không hoàn tất.

Đối với đường thông báo, theo dõi riêng các chặng:

1. Alert được tạo từ tín hiệu thử nghiệm hoặc sự cố thật.
2. Alert router nhận sự kiện và áp dụng đúng policy.
3. Notification queue ghi nhận sự kiện bền vững.
4. Provider chấp nhận yêu cầu gửi.
5. Provider báo kết quả chuyển phát hoặc trạng thái tương đương.
6. Thiết bị nhận hiển thị thông báo.
7. Người trực xác nhận và có thể mở thông tin incident.

Phân biệt rõ **accepted**, **delivered** và **acknowledged**. HTTP 200 hoặc phản hồi API thành công thường chỉ chứng minh provider đã nhận yêu cầu. Nó không chứng minh thiết bị đã nhận, thông báo được nhìn thấy hoặc người trực đã xác nhận.

Heartbeat cho notification path cần đi qua cùng queue, routing policy và provider như cảnh báo thật. Một health endpoint chỉ báo notification service đang chạy không kiểm chứng được khả năng gửi. Dùng canary message có mã nhận diện riêng, người nhận thử nghiệm và nội dung đánh dấu rõ đây là thông báo kiểm thử.

Để tránh phụ thuộc vòng, monitor của notification path không nên chỉ gửi cảnh báo qua chính notification path đang được kiểm tra. Kết quả canary cần có một kênh quan sát độc lập, ví dụ dashboard ngoài vùng, bộ thu telemetry riêng hoặc xác minh định kỳ từ thiết bị thử nghiệm.

## 4. Thiết kế đường thông báo dự phòng

Đường dự phòng phải được thiết kế theo failure domain và mức độ nghiêm trọng. Có thể kết hợp:

- Primary: push hoặc ứng dụng paging qua provider chính.
- Secondary: SMS hoặc voice qua nhà cung cấp viễn thông khác.
- Tertiary: cầu hội nghị, NOC hoặc đầu mối vận hành ngoài băng đã được thống nhất.
- Recovery channel: trang trạng thái hoặc dashboard read-only đặt ngoài vùng dịch vụ để theo dõi diễn biến.

Không nhất thiết gửi mọi cảnh báo qua tất cả các kênh. Cấu hình escalation theo mức độ nghiêm trọng và thời gian chưa được xác nhận. Với incident critical, hệ thống có thể thử primary, chờ một khoảng ngắn, rồi chuyển sang secondary; nếu cả hai không xác nhận, chuyển tới người trực dự phòng hoặc người điều phối.

Đường dự phòng cần có các thuộc tính sau:

- **Độc lập:** dùng provider, region, mạng hoặc cơ chế xác thực khác khi cần thiết.
- **Được kiểm tra định kỳ:** canary xác minh từ đầu tới cuối và có người chịu trách nhiệm xử lý khi canary thất bại.
- **Có danh bạ dự phòng:** danh sách người trực, số điện thoại và quy trình liên hệ có thể truy cập khi hệ thống lịch trực chính ngừng hoạt động.
- **Có giới hạn gửi:** retry có backoff và jitter; tránh tạo bão SMS/voice khi provider phục hồi.
- **Có xác nhận:** người nhận có thể acknowledge bằng thao tác đơn giản và trạng thái được lưu bền vững.
- **Có khả năng tiếp tục:** sự kiện chưa gửi được được giữ trong queue hoặc outbox để gửi lại sau khi đường truyền hồi phục.

Nếu tất cả kênh điện tử đều không khả dụng, không có cơ chế kỹ thuật nào có thể đảm bảo thông báo tức thời qua các kênh đó. Khi đó cần một phương thức điều phối ngoài băng đã thống nhất trước, chẳng hạn đầu mối NOC, cầu gọi độc lập hoặc quy trình liên hệ thủ công. Bài kiểm thử phải xác minh phương thức này có thể được kích hoạt và người chịu trách nhiệm biết khi nào sử dụng.

## 5. Bảo đảm sự kiện cảnh báo không bị mất hoặc nhân đôi

Khi provider hoặc mạng bị lỗi, gửi lại có thể tạo thông báo trùng. Thiết kế event delivery nên dùng một incident/event ID ổn định, trạng thái gửi được lưu bền vững và thao tác acknowledge có tính idempotent.

Một mô hình trạng thái tham khảo:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| `created` | Alert đã được tạo | Ghi event vào durable queue |
| `queued` | Event đã được lưu bền vững | Router chọn primary route |
| `submitted` | Provider đã nhận yêu cầu | Chờ delivery receipt hoặc timeout |
| `delivered` | Có bằng chứng provider/thiết bị đã nhận | Chờ người trực acknowledge |
| `acknowledged` | Người trực xác nhận | Dừng escalation theo policy |
| `retrying` | Gửi thất bại tạm thời | Retry có backoff và jitter |
| `dead_letter` | Vượt giới hạn retry hoặc lỗi không thể tự phục hồi | Báo đường dự phòng và điều tra |
| `resolved` | Điều kiện sự cố đã phục hồi | Gửi resolve notification nếu policy yêu cầu |

Không ghi đè trạng thái `acknowledged` bằng một lần retry đến muộn. Không tạo incident mới cho mỗi lần gửi lại cùng một alert. Dedupe dựa trên incident ID và fingerprint phù hợp; vẫn giữ các sự kiện thay đổi mức độ hoặc phạm vi ảnh hưởng để người trực không bỏ lỡ cập nhật quan trọng.

Queue phải có cảnh báo riêng về độ sâu, tuổi event cũ nhất, tốc độ retry và dead-letter count. Nếu queue hoặc broker cũng có thể hỏng cùng region, cần bản sao hoặc outbox ở failure domain độc lập. Xác định rõ thời gian lưu event, cách replay và quyền truy cập khi hệ thống định danh chính gặp sự cố.

## 6. Ma trận tình huống kiểm thử

Không nên chỉ thử một lần tắt webhook. Xây ma trận kết hợp lỗi dịch vụ với lỗi thông báo và các phụ thuộc chung:

| Kịch bản | Fault được đưa vào | Kết quả mong đợi |
|---|---|---|
| A. Chỉ dịch vụ lỗi | API không đáp ứng hoặc trả lỗi nghiệp vụ | External monitor phát hiện; alert đến primary; người trực acknowledge |
| B. Chỉ kênh chính lỗi | Provider chính timeout hoặc từ chối gửi | Canary phát hiện; alert router chuyển sang fallback; có receipt hoặc xác nhận |
| C. Dịch vụ và kênh chính cùng lỗi | API trong region A ngừng phục vụ, webhook chính cũng không truy cập được | Probe ngoài region phát hiện; fallback độc lập chuyển alert tới người trực |
| D. Mất region chứa control plane | Alert evaluator hoặc router trong region A không hoạt động | Bộ giám sát/điều phối ở region khác phát hiện; routing dự phòng tiếp tục hoặc kích hoạt thủ công |
| E. DNS hoặc egress lỗi | Resolver hoặc outbound route dùng chung bị chặn | Đường chính thất bại có kiểm soát; fallback không dùng chung dependency đó |
| F. Identity provider lỗi | SSO/IAM không cấp token | Cảnh báo vẫn tới được đầu mối đã đăng ký; runbook và danh bạ dự phòng truy cập được |
| G. Provider nhận nhưng thiết bị không nhận | API báo accepted nhưng delivery receipt timeout | Không đánh dấu delivered; chuyển route sau timeout và ghi nhận trạng thái chưa xác minh |
| H. Người trực không acknowledge | Thiết bị nhận thông báo nhưng không có ack trong SLA | Escalation tới người trực kế tiếp hoặc incident commander |
| I. Queue hoặc broker lỗi | Không thể ghi event hoặc consumer queue ngừng | Outbox/durable buffer giữ event; phát hiện backlog; replay không mất hoặc nhân đôi incident |
| J. Phục hồi đồng thời | Dịch vụ và provider lần lượt hồi phục | Queue được xả có kiểm soát; trạng thái incident nhất quán; không tạo notification storm |

Với mỗi kịch bản, ghi failure domain, tín hiệu kích hoạt, đường thông báo kỳ vọng, người xác nhận, dữ liệu bằng chứng và tiêu chí dừng thử nghiệm.

## 7. Chuẩn bị và thực hiện fault injection an toàn

Thử nghiệm có thể ảnh hưởng người dùng và người trực. Thực hiện trong staging hoặc môi trường diễn tập trước; nếu cần kiểm chứng production, giới hạn phạm vi bằng canary, tài khoản thử nghiệm và cửa sổ đã thống nhất.

Trước khi bắt đầu:

1. Xác định mục tiêu và giả thuyết, ví dụ: khi checkout region A và webhook chính cùng lỗi, external monitor sẽ gửi page qua SMS provider độc lập trong vòng thời gian đã cam kết.
2. Chọn đúng service, region, tenant hoặc synthetic endpoint thử nghiệm; tránh dùng lệnh chặn toàn bộ egress hoặc tắt provider dùng chung.
3. Ghi lại trạng thái baseline: health check, alert route, queue depth, provider status, người trực thử nghiệm và kênh fallback.
4. Xác nhận người điều phối, người thực hiện fault injection, người quan sát và người có quyền dừng thử nghiệm.
5. Kiểm tra kill switch, thời hạn tự hết hiệu lực (TTL) và cách hoàn tác cấu hình.
6. Tạm dừng các automation không liên quan có thể gây thay đổi ngoài dự kiến; không tắt chính tín hiệu hoặc đường cảnh báo đang được kiểm tra.
7. Thông báo rõ đây là diễn tập, gắn nhãn test incident và loại trừ người dùng thật khỏi nội dung canary.

Trong lúc thử nghiệm:

- Đưa vào một lỗi tại một thời điểm, rồi mới kết hợp lỗi dịch vụ và notification path theo ma trận.
- Ghi timestamp đồng bộ cho lúc inject, lúc probe phát hiện, alert firing, provider submit, delivery receipt, acknowledgement và lúc rollback.
- Quan sát queue, retry, dedupe, escalation và dashboard từ một vị trí độc lập.
- Xác minh người nhận có thể đọc runbook hoặc nhận hướng dẫn ngoài băng ngay cả khi SSO hay portal chính bị lỗi.
- Dừng ngay nếu fault lan ra ngoài phạm vi, có tác động tới người dùng thật vượt giới hạn, hoặc fallback tạo bão thông báo.

Sau thử nghiệm, khôi phục từng fault, xác nhận service và notification path đều khỏe, xử lý event tồn đọng và kiểm tra không còn cấu hình chặn, test recipient hay suppression tạm thời.

## 8. Đo lường kết quả đầu cuối

Đánh giá dựa trên các mốc thời gian và tỷ lệ thành công, không chỉ dựa trên việc dashboard hiển thị alert firing.

| Chỉ số | Cách hiểu |
|---|---|
| Detection latency | Từ lúc fault bắt đầu đến lúc monitor phát hiện |
| Alert evaluation latency | Từ tín hiệu đủ điều kiện đến lúc alert firing |
| Notification submission latency | Từ alert firing đến lúc provider nhận yêu cầu |
| Delivery latency | Từ alert firing đến bằng chứng thiết bị nhận được |
| Acknowledgement latency | Từ alert firing đến khi người trực xác nhận |
| Failover time | Thời gian từ lúc route chính được xác định lỗi đến khi fallback được dùng |
| Notification success rate | Tỷ lệ canary/test alert được chuyển tới đích theo định nghĩa đã chọn |
| Duplicate rate | Tỷ lệ event gây thông báo trùng ngoài policy |
| Queue oldest age | Tuổi event lâu nhất chưa được xử lý |
| Recovery time | Thời gian từ khi bắt đầu rollback đến khi service và notification path ổn định |

Đặt objective riêng cho từng chặng. Ví dụ, alert critical phải được phát hiện trong 60 giây, fallback được chọn trong 30 giây sau khi primary timeout và người trực acknowledge trong 5 phút. Đây chỉ là số minh họa; hãy lấy ngưỡng từ SLO, mức độ ảnh hưởng và năng lực on-call thực tế.

Phân biệt tỷ lệ provider accepted với tỷ lệ thiết bị delivered và tỷ lệ người trực acknowledged. Nếu provider không cung cấp delivery receipt đáng tin cậy, ghi trạng thái là chưa xác minh thay vì tự coi là thành công. Đo canary thường xuyên nhưng giới hạn tần suất để không gây nhiễu người trực.

## 9. Grouping, inhibition và escalation trong sự cố kết hợp

Khi nhiều region và nhiều kênh cùng lỗi, grouping cần gom các cảnh báo cùng một incident nhưng vẫn giữ rõ failure domain. Có thể nhóm theo `incident_id`, `service`, `environment` và `region`; thêm `notification_path` khi sự cố của đường thông báo cần xử lý độc lập.

Không group tất cả cảnh báo chỉ theo tên service. Lỗi checkout ở region A và lỗi notification provider ở region B có thể cần hai đội xử lý khác nhau. Nội dung incident tổng hợp có thể liên kết các alert con, nhưng phải giữ trạng thái và owner của từng nhánh.

Inhibition chỉ nên ức chế alert con khi alert cha đã giải thích đúng nguyên nhân và phạm vi. Ví dụ, alert region-unreachable có thể ức chế các cảnh báo endpoint trong cùng region nếu probe độc lập đã xác nhận toàn vùng mất kết nối. Không để alert service-down ức chế alert notification-path-down; hai lỗi này có thể xảy ra đồng thời và lỗi thông báo chính là phần cần kích hoạt fallback.

Escalation phải có timeout, người nhận kế tiếp và điều kiện kết thúc rõ ràng. Khi primary không xác nhận, chuyển sang fallback; khi fallback cũng không xác nhận, dùng đầu mối ngoài băng. Khi có acknowledgement hợp lệ, dừng các lần page lặp theo policy nhưng vẫn giữ cập nhật về thay đổi mức độ hoặc phạm vi.

## 10. Runbook khi dịch vụ và thông báo cùng mất

Runbook nên ngắn gọn ở phần thao tác khẩn cấp và có đủ chi tiết để điều tra sau đó:

1. **Xác minh sự cố:** kiểm tra external synthetic result từ nhiều điểm đo; phân biệt lỗi một region với lỗi diện rộng.
2. **Kiểm tra đường cảnh báo:** xem event đã được tạo chưa, router/queue có nhận không, provider trả trạng thái gì và lần gửi gần nhất ở thời điểm nào.
3. **Kích hoạt fallback:** nếu primary vượt timeout, dùng route độc lập theo policy; không chờ provider chính phục hồi mới báo người trực.
4. **Liên hệ ngoài băng:** nếu không có acknowledgement qua các kênh điện tử, gọi đầu mối NOC hoặc cầu hội nghị độc lập đã được ghi trong danh bạ dự phòng.
5. **Phân vai điều phối:** chỉ định incident commander, service owner và notification-path owner; một người giữ timeline chung.
6. **Giảm tác động dịch vụ:** thực hiện rollback, chuyển traffic, failover hoặc chế độ suy giảm theo runbook của service.
7. **Giữ sự kiện:** bảo đảm alert event, delivery receipt và queue không bị xóa; ghi lại event ID để đối chiếu sau phục hồi.
8. **Khôi phục thông báo:** kiểm tra DNS, egress, provider, token, queue và danh bạ; gửi canary end-to-end trước khi bật lại route chính.
9. **Đồng bộ trạng thái:** dedupe event đã gửi qua fallback, phát resolve notification cần thiết và xác nhận người trực đã nắm tình trạng.
10. **Kết thúc và học hỏi:** ghi lại tác động, chặng chậm nhất, phụ thuộc dùng chung và hành động sửa chữa có owner cùng thời hạn.

Runbook cần có liên kết dashboard read-only, số điện thoại hoặc phương thức liên hệ ngoài băng, hướng dẫn dùng thiết bị dự phòng, cách kiểm tra queue và cách hoàn tác fault injection. Bảo vệ danh bạ và thông tin truy cập theo chính sách nội bộ; không nhúng bí mật hoặc token vào alert payload.

## 11. Tiêu chí hoàn thành một cuộc diễn tập

Cuộc diễn tập chỉ đạt khi có bằng chứng cho toàn bộ chuỗi:

- [ ] External monitor phát hiện lỗi dịch vụ dù region của service không truy cập được.
- [ ] Alert được tạo và giữ bền vững khi notification provider chính lỗi.
- [ ] Fallback không phụ thuộc vào failure domain đã bị làm hỏng.
- [ ] Người nhận dự phòng thực sự nhận được thông báo và có thể acknowledge.
- [ ] Không nhầm provider accepted với delivered hoặc acknowledged.
- [ ] Event ID, retry và dedupe giữ trạng thái nhất quán; không mất alert và không tạo page storm.
- [ ] Escalation hoạt động khi người trực đầu tiên không xác nhận.
- [ ] Runbook, danh bạ và phương thức ngoài băng truy cập được khi portal/SSO chính lỗi.
- [ ] Service, notification provider, queue và route chính được khôi phục; canary sau phục hồi thành công.
- [ ] Timeline, số đo, khoảng trống và hành động khắc phục được ghi nhận.

## 12. Những sai lầm thường gặp

- **Đặt monitor cùng region với service:** một sự cố vùng có thể làm mất cả ứng dụng lẫn khả năng phát hiện.
- **Dùng cùng provider cho primary và fallback:** một outage của provider làm hỏng cả hai route.
- **Coi API accepted là người đã nhận:** bỏ sót lỗi chuyển phát hoặc thiết bị offline.
- **Chỉ thử lỗi đơn lẻ:** không phát hiện tương tác giữa service, DNS, identity, queue và notification path.
- **Dùng chính kênh đang thử để báo kết quả thử:** mất khả năng quan sát khi kênh đó lỗi.
- **Retry vô hạn hoặc không dedupe:** tạo bão thông báo khi provider phục hồi.
- **Inhibition quá rộng:** alert service-down che alert notification-path-down và ngăn fallback kích hoạt.
- **Không có danh bạ ngoài băng:** khi portal và SSO lỗi, người trực không biết gọi ai.
- **Không có kill switch hoặc TTL:** fault injection có thể tồn tại sau cửa sổ thử nghiệm.
- **Chỉ xác nhận dashboard xanh:** không chứng minh người trực đã nhận, hiểu và có thể hành động.

## Kết luận

Kiểm thử mất đồng thời dịch vụ và kênh thông báo phải chứng minh rằng tổ chức vẫn phát hiện, chuyển giao và điều phối được sự cố khi các phụ thuộc chính cùng hỏng. Hãy đặt monitor ngoài failure domain, xây fallback thực sự độc lập, lưu sự kiện bền vững, phân biệt accepted/delivered/acknowledged và xác minh người trực nhận được cảnh báo. Ma trận fault injection, tiêu chí đo đầu cuối, runbook ngoài băng và quy trình phục hồi giúp biến khả năng dự phòng thành năng lực đã được kiểm chứng.
