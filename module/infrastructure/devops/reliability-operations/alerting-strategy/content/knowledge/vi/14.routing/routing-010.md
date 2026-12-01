# Rà soát định tuyến khi tổ chức hoặc quyền sở hữu thay đổi

Trong **DEVOPS_ALERTING_STRATEGY**, định tuyến (routing) bảo đảm cảnh báo đến đúng đội có trách nhiệm và đúng người đang trực. Khi tổ chức thay đổi, đội được sáp nhập hoặc tách ra, dịch vụ chuyển chủ sở hữu hay lịch trực được điều chỉnh, cấu hình định tuyến cũ có thể gửi page tới một nhóm không còn tồn tại, người không còn quyền xử lý hoặc một hàng đợi không được theo dõi.

Rà soát định tuyến cần xem toàn bộ chuỗi trách nhiệm: **dịch vụ → owner → labels của alert → route → receiver → lịch trực/escalation → người xác nhận**. Chỉ cập nhật tên đội trong một route là chưa đủ nếu service ownership, nhãn alert, receiver, lịch trực và quyền truy cập vẫn trỏ tới cấu trúc cũ.

## 1. Vì sao thay đổi tổ chức có thể làm hỏng routing?

Định tuyến thường phụ thuộc vào các nhãn như `service`, `team`, `severity`, `environment`, `region` hoặc `component`. Alertmanager dùng các nhãn này để chọn route và receiver; nền tảng on-call tiếp tục ánh xạ receiver tới lịch trực, cá nhân, nhóm hỗ trợ và quy tắc escalation.

Một thay đổi tổ chức có thể làm đứt bất kỳ mắt xích nào:

- **Đổi tên đội:** alert vẫn mang `team="payments-old"`, trong khi route mới chỉ nhận `team="payments"`.
- **Sáp nhập đội:** hai nhóm trước đây có lịch trực riêng được chuyển sang một lịch chung, nhưng receiver cũ vẫn tồn tại và không ai theo dõi.
- **Tách đội:** một đội chịu trách nhiệm cho nhiều dịch vụ được chia thành các nhóm chuyên môn; route chung không còn phân biệt đúng owner.
- **Chuyển quyền sở hữu dịch vụ:** service catalog hoặc metadata của alert vẫn trỏ tới đội cũ.
- **Thay đổi mô hình trực:** lịch trực, múi giờ, primary/secondary, escalation target hoặc thời hạn ACK thay đổi nhưng routing vẫn gửi theo cấu hình cũ.
- **Thay đổi quyền truy cập:** đội mới chưa có quyền xem dashboard, log, runbook, incident hoặc thực hiện hành động khắc phục.

Hậu quả có thể là page không được ACK, cảnh báo bị gửi trùng cho cả đội cũ và đội mới, escalation đi vào ngõ cụt hoặc một dịch vụ không còn owner rõ ràng.

## 2. Lập bản đồ ownership trước khi sửa route

Trước khi thay đổi cấu hình, lập danh sách các dịch vụ và đường đi hiện tại của cảnh báo. Với mỗi dịch vụ, cần xác định:

| Trường cần rà soát | Câu hỏi |
|---|---|
| Service identity | Tên dịch vụ/label `service` nào xuất hiện trên alert production? Có alias hoặc tên cũ không? |
| Current owner | Đội nào chịu trách nhiệm vận hành và quyết định thay đổi? |
| New owner | Đội hoặc vai trò nào tiếp nhận trách nhiệm sau thay đổi tổ chức? |
| Alert labels | Alert có nhãn `team`, `service`, `severity`, `environment` nhất quán không? |
| Route | Nhánh route nào khớp alert? Có route cha/con, matcher hoặc thứ tự ưu tiên nào ảnh hưởng không? |
| Receiver | Notification được gửi tới email, chat, webhook hay pager service nào? |
| On-call schedule | Receiver ánh xạ tới lịch trực nào? Primary và secondary đã được cấu hình chưa? |
| Escalation | Nếu không ACK, cảnh báo chuyển tới ai và sau bao lâu? |
| Runbook/access | Đội mới có thể mở dashboard, logs, traces, runbook và thực hiện thao tác cần thiết không? |
| Fallback | Nếu không có route hoặc receiver không hoạt động, ai nhận cảnh báo? |

Nên tạo bảng chuyển giao rõ ràng:

| Dịch vụ | Owner hiện tại | Owner mới | Route/receiver hiện tại | Route/receiver đích | Thời điểm hiệu lực |
|---|---|---|---|---|---|
| checkout | commerce-old | commerce-platform | old-commerce-pager | commerce-platform-oncall | Sau khi đội mới xác nhận trực |
| identity | platform-core | identity | platform-core-pager | identity-oncall | Theo ngày chuyển giao |
| payment-worker | commerce-old | payments | old-commerce-pager | payments-oncall | Sau khi bàn giao runbook và quyền |

Các tên trong bảng là ví dụ. Mỗi dòng cần có người chịu trách nhiệm xác nhận và bằng chứng kiểm thử trước khi chuyển hoàn toàn.

## 3. Chuẩn hóa labels làm hợp đồng định tuyến

Labels là giao diện giữa rule author và hệ thống routing. Nếu mỗi nhóm tự đặt tên label hoặc giá trị team khác nhau, thay đổi tổ chức sẽ đòi hỏi sửa nhiều nơi và dễ bỏ sót.

Một bộ label cơ bản có thể gồm:

| Label | Ý nghĩa | Ví dụ |
|---|---|---|
| `service` | Dịch vụ chịu trách nhiệm cho triệu chứng | `checkout`, `identity` |
| `team` | Owner vận hành hiện tại | `commerce-platform`, `identity` |
| `severity` | Mức độ và loại phản ứng | `page`, `ticket`, `info` |
| `environment` | Môi trường | `production`, `staging` |
| `region` | Vùng triển khai nếu cần định tuyến riêng | `ap-southeast-1` |
| `component` | Thành phần cụ thể trong dịch vụ | `api`, `worker`, `database-client` |

Quy ước nên nêu rõ:

- `team` chứa định danh owner theo danh mục thống nhất, không phải tên hiển thị tự do.
- Mỗi service production có một owner chính chịu trách nhiệm tiếp nhận page; có thể có owner phụ hoặc đội nền tảng hỗ trợ.
- Alert rule phải phát đủ nhãn bắt buộc. Nếu không xác định được owner, route fallback phải nhận và làm rõ thay vì bỏ qua.
- Không dùng labels biến động như `request_id`, `trace_id`, tên cá nhân hoặc timestamp để định tuyến.
- Không đưa thông tin nhạy cảm hoặc bí mật vào labels.

Ví dụ alert rule gắn owner:

```yaml
groups:
- name: checkout-alerts
  rules:
  - alert: CheckoutHigh5xxRate
    expr: checkout:http_5xx_ratio:rate5m > 0.05
    for: 3m
    labels:
      service: checkout
      team: commerce-platform
      severity: page
      environment: production
    annotations:
      summary: "Checkout 5xx rate vượt ngưỡng"
      runbook_url: "https://runbooks.example.invalid/checkout"
```

Nếu ownership thay đổi, giá trị `team` phải được cập nhật ở nguồn phát alert hoặc metadata pipeline theo một quy ước duy nhất. Đừng để một nửa alert dùng tên đội cũ và một nửa dùng tên mới nếu route không được thiết kế để hỗ trợ giai đoạn chuyển tiếp.

## 4. Rà soát route tree và thứ tự matcher

Trong Alertmanager, route tree bắt đầu từ route gốc. Route con được kiểm tra theo thứ tự; khi một route con khớp, việc tiếp tục xét các route cùng cấp phụ thuộc vào `continue`. Mặc định, một route khớp sẽ dừng việc xét các route anh em tiếp theo. Vì vậy, một route rộng đặt trước có thể khiến route cụ thể phía sau không bao giờ được dùng.

Ví dụ route theo owner và severity:

```yaml
route:
  receiver: unowned-alerts
  group_by: [alertname, service, environment, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
  - matchers:
    - team="commerce-platform"
    receiver: commerce-platform-default
    routes:
    - matchers:
      - severity="page"
      receiver: commerce-platform-oncall
    - matchers:
      - severity="ticket"
      receiver: commerce-platform-workqueue
  - matchers:
    - team="identity"
    receiver: identity-default
    routes:
    - matchers:
      - severity="page"
      receiver: identity-oncall
  - matchers:
    - severity="page"
    receiver: central-oncall-fallback
```

Trong ví dụ, alert thuộc `commerce-platform` được xét trong nhánh của đội đó; alert `page` đi tới pager của đội, còn `ticket` đi tới work queue. Alert có `team` không khớp các nhánh cụ thể sẽ đi tới route fallback ở cấp gốc. Route fallback là nơi xử lý nhãn thiếu, owner chưa đăng ký hoặc cấu hình bị bỏ sót.

Các điểm cần xác minh khi rà soát:

- Route cụ thể có nằm trước route tổng quát ở cùng cấp không?
- Alert có mang đúng label/value mà matcher đang đòi hỏi không?
- Route con có kế thừa receiver, `group_by` và thời gian từ route cha như dự kiến không?
- Có cần `continue: true` để một alert được gửi tới nhiều receiver không? Chỉ bật khi fan-out là chủ đích; nếu không, có thể tạo page trùng.
- Có route fallback cho alert thiếu `team`, `service` hoặc severity không?
- Có route nào vẫn trỏ tới receiver, webhook hoặc lịch trực đã ngừng hoạt động không?

Đừng sửa route chỉ bằng cách đổi matcher mà không kiểm tra labels thực tế. Một route hợp lệ về cú pháp vẫn có thể không khớp bất kỳ alert nào.

## 5. Cập nhật receiver, lịch trực và escalation cùng lúc

Route đúng nhưng receiver không còn được theo dõi vẫn dẫn tới cảnh báo thất lạc. Khi chuyển owner, rà soát đồng bộ:

1. **Receiver:** tên receiver, endpoint, email group, chat channel hoặc pager integration còn hoạt động không?
2. **On-call schedule:** lịch trực mới đã có primary, secondary, ngày nghỉ và múi giờ chính xác chưa?
3. **Escalation policy:** nếu primary không ACK, ai được gọi tiếp theo? Đội cũ có còn nằm trong chuỗi escalation không?
4. **ACK/response target:** thời hạn xác nhận và phản hồi có phù hợp severity và chính sách mới không?
5. **Fallback channel:** nếu webhook/pager lỗi, có kênh dự phòng hoặc central on-call nhận được không?
6. **Access:** đội mới có quyền cần thiết đối với dashboard, logs, traces, runbook, deployment và incident tool không?

Không xóa receiver hoặc lịch trực cũ trước khi xác nhận không còn alert production nào route tới đó. Ngược lại, không để receiver cũ hoạt động vô thời hạn nếu đội cũ không còn chịu trách nhiệm; cần đặt ngày kết thúc chuyển tiếp và người phê duyệt.

## 6. Xử lý các kiểu thay đổi tổ chức

### Đổi tên đội

Nếu chỉ đổi tên hiển thị, có thể giữ nguyên định danh kỹ thuật `team` và cập nhật tên trong hệ thống on-call. Cách này giảm thay đổi ở alert rule và route. Nếu định danh kỹ thuật cũng đổi, cần cập nhật đồng bộ producer, route matcher, receiver và dashboard trước thời điểm hiệu lực.

### Sáp nhập hai đội

Xác định đội mới nhận trách nhiệm cho từng dịch vụ, không mặc định tất cả dịch vụ của hai đội cũ đều chuyển sang cùng một owner. Có thể dùng một receiver chung trong giai đoạn đầu, nhưng cần duy trì phân loại theo service để biết ai là chuyên gia xử lý từng thành phần.

### Tách một đội thành nhiều đội

Phân chia service ownership trước, sau đó mới chia route. Không route theo tên đội cũ rồi kỳ vọng người nhận tự biết dịch vụ nào thuộc nhóm mới. Với các service chưa phân định, dùng fallback và một owner tạm thời có thời hạn.

### Chuyển dịch vụ giữa các đội

Bàn giao runbook, dashboard, quyền truy cập, dependency map, lịch trực và các alert đang hoạt động. Thực hiện một lần page thử có xác nhận của đội nhận trước khi chuyển route production hoàn toàn.

### Thay đổi nhà cung cấp hoặc nền tảng on-call

Kiểm tra mapping receiver, webhook authentication, retry, rate limit, trạng thái ACK, resolved notification và escalation. Một HTTP 2xx từ webhook trung gian chưa chắc đồng nghĩa người trực đã nhận page; cần xác minh tới kênh cuối.

## 7. Chuyển đổi an toàn bằng giai đoạn song song

Với dịch vụ quan trọng, không nên chuyển tất cả routing trong một lần mà không có kiểm chứng. Có thể dùng quy trình sau:

1. **Chuẩn bị:** lập inventory, xác nhận owner mới, receiver, lịch trực, escalation, quyền truy cập và ngày hiệu lực.
2. **Cấu hình trước:** tạo receiver/route mới và kiểm tra cú pháp, nhưng chưa bỏ đường đi cũ.
3. **Kiểm thử staging:** phát alert đại diện cho từng service/severity và xác minh đúng người nhận.
4. **Shadow hoặc dual delivery có kiểm soát:** trong thời gian ngắn, gửi bản sao tới đội mới hoặc dùng test receiver; đánh dấu rõ đây là kiểm thử để tránh nhầm với incident thật.
5. **Chuyển production:** đổi owner label/route theo từng nhóm dịch vụ hoặc từng đợt nhỏ.
6. **Xác nhận:** kiểm tra notification delivery, ACK, escalation và quyền mở runbook.
7. **Ngừng đường cũ:** chỉ loại route/receiver/lịch trực cũ sau khi không còn alert cần chuyển tiếp và owner mới xác nhận tiếp nhận.
8. **Theo dõi sau chuyển đổi:** giám sát misroute, unowned alert, page không ACK và notification trùng trong vài chu kỳ trực.

Nếu phát hiện page đi sai đội hoặc không có người ACK, rollback route về đường đi đã được xác minh, giữ incident đang mở và sửa mapping trước khi thử lại. Không coi việc notification được gửi thành công là đủ; phải xác nhận có người chịu trách nhiệm.

## 8. Kiểm thử ma trận routing

Tạo bộ test bao phủ các kết hợp service, team, severity và environment:

| Service/team label | Severity | Kết quả mong đợi |
|---|---|---|
| `checkout` / `commerce-platform` | `page` | Commerce Platform on-call nhận page |
| `checkout` / `commerce-platform` | `ticket` | Work queue của Commerce Platform nhận ticket |
| `identity` / `identity` | `page` | Identity on-call nhận page |
| Service production có `team` chưa đăng ký | `page` | Central fallback nhận và phân công owner |
| Alert thiếu `team` | `page` | Fallback nhận; có metric hoặc báo cáo về metadata thiếu |
| Bất kỳ service production | `info` | Kênh thông tin phù hợp, không page ngoài giờ |
| Service staging | `page` | Route staging hoặc kênh thử nghiệm, không làm phiền production on-call |

Với mỗi test, xác minh:

- Route và receiver thực tế được chọn.
- Nội dung notification có service, severity, environment và runbook đúng.
- Đúng lịch trực nhận page ở múi giờ hiện hành.
- ACK được ghi nhận và escalation dừng hoặc tiếp tục đúng chính sách.
- Khi không ACK, escalation chuyển tới người/đội dự phòng còn hoạt động.
- Resolved notification đi tới đúng receiver nếu được bật.
- Không có page trùng ngoài chủ đích do `continue`, nhiều route hoặc dual delivery.

Có thể dùng test alert có nhãn riêng như `alertname="RoutingOwnershipTest"`, `environment="staging"` và `severity="ticket"` để xác minh trước. Với production, dùng diễn tập đã thông báo và có người giám sát; không tạo cảnh báo thử có thể bị hiểu nhầm là sự cố thật.

## 9. Các lỗi thường gặp sau tái cơ cấu

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Đổi tên receiver nhưng quên cập nhật route | Alert gửi tới receiver không tồn tại hoặc không còn dùng | Kiểm tra tham chiếu receiver và chạy test config |
| Đội mới có lịch trực nhưng chưa được cấp quyền | Người nhận ACK được nhưng không thể điều tra/khắc phục | Kiểm tra dashboard, runbook, logs và quyền thao tác trước cutover |
| Alert vẫn phát `team` cũ | Route mới không khớp; page vào fallback hoặc bị bỏ sót | Cập nhật nguồn labels hoặc hỗ trợ alias có thời hạn |
| Route tổng quát đứng trước route cụ thể | Alert bị bắt bởi nhánh sai | Sắp xếp route cụ thể trước, kiểm tra semantics `continue` |
| Không có fallback cho owner thiếu | Alert không tới đội có trách nhiệm | Tạo receiver fallback có người theo dõi và SLA xử lý |
| Xóa lịch trực cũ quá sớm | Alert còn route cũ không có người nhận | Chỉ ngừng sau khi xác minh không còn dependency |
| Giữ cả hai route song song không thời hạn | Page trùng và không rõ ai là owner chính | Đặt thời hạn dual delivery, xác nhận rồi tắt đường cũ |
| Escalation vẫn gọi người đã chuyển đội | Mất thời gian phản ứng và gây nhiễu | Rà soát toàn bộ escalation chain, không chỉ primary schedule |
| Dùng tên cá nhân trong labels | Routing dễ lỗi khi nhân sự thay đổi, tăng cardinality | Route theo team/service; để lịch trực quản lý cá nhân |

## 10. Theo dõi chất lượng định tuyến sau thay đổi

Trong các tuần đầu sau khi tái cơ cấu hoặc chuyển ownership, theo dõi:

- **Misroute rate:** tỷ lệ alert được gửi tới đội không sở hữu dịch vụ.
- **Unowned alert count:** số alert không có owner hoặc đi vào fallback.
- **No-ACK/escalation rate:** tỷ lệ page không được ACK đúng hạn hoặc phải chuyển cấp.
- **Delivery failure:** số notification lỗi do receiver, webhook, quyền hoặc integration.
- **Duplicate page rate:** số page trùng do route song song hoặc fan-out không chủ đích.
- **Time to acknowledge:** thời gian từ lúc gửi page tới ACK hợp lệ, phân tích theo service/team/severity.
- **Runbook access failure:** số lần đội nhận không truy cập được tài liệu hoặc công cụ cần thiết.

Rà soát cả alert thực tế và kết quả diễn tập. Một routing rule có thể đúng trên giấy nhưng sai trong vận hành vì label bị thiếu, lịch trực chưa cập nhật hoặc receiver không chuyển tới thiết bị cuối.

## 11. Checklist chuyển giao routing

Trước ngày thay đổi có hiệu lực:

- [ ] Đã lập danh sách service và owner cũ/mới.
- [ ] Mỗi service production có owner chính và owner dự phòng rõ ràng.
- [ ] Quy ước labels `service`, `team`, `severity`, `environment` được thống nhất.
- [ ] Nguồn phát alert đã được cập nhật hoặc có kế hoạch alias chuyển tiếp có thời hạn.
- [ ] Route cụ thể, route cha/con và thứ tự matcher đã được rà soát.
- [ ] Có fallback cho owner/label không xác định.
- [ ] Receiver, endpoint và integration mới đã được kiểm tra.
- [ ] Lịch trực, primary/secondary và escalation chain đã cập nhật.
- [ ] Đội mới có quyền truy cập dashboard, runbook, logs, traces và incident tool.
- [ ] Đã kiểm thử page, ACK, escalation, resolved và delivery failure.
- [ ] Dual delivery (nếu có) có mục tiêu, owner và ngày kết thúc.
- [ ] Đường routing cũ chỉ được gỡ sau khi owner mới xác nhận tiếp nhận.

Sau cutover, ghi nhận người phê duyệt, thời điểm hiệu lực, kết quả kiểm thử và kế hoạch rollback. Nếu ownership lại thay đổi, dùng cùng quy trình inventory và xác minh thay vì sửa nóng từng route mà không có bản đồ trách nhiệm.

Rà soát routing khi tổ chức thay đổi là việc duy trì một chuỗi trách nhiệm còn hiệu lực. Khi service owner, labels, route, receiver, lịch trực, escalation và quyền truy cập được cập nhật đồng bộ, cảnh báo tiếp tục đến đúng người, có người ACK và có khả năng xử lý sự cố trong suốt quá trình chuyển giao.
