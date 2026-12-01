# Duy trì kiểm tra phát hiện lỗi ngoài phạm vi bảo trì

Trong **DEVOPS_ALERTING_STRATEGY**, silence và inhibition giúp giảm notification không cần thiết trong một đợt bảo trì hoặc khi một cảnh báo cấp thấp đã được giải thích bởi sự cố cấp cao hơn. Tuy nhiên, giảm nhiễu không có nghĩa là ngừng quan sát dịch vụ. Trong suốt thời gian bảo trì, hệ thống vẫn cần phát hiện lỗi ở các thành phần ngoài phạm vi, sự cố lan rộng, mất khả năng dự phòng và các triệu chứng ảnh hưởng trực tiếp tới người dùng.

Nguyên tắc vận hành là **chỉ tạm ngừng thông báo cho đúng đối tượng và đúng khoảng thời gian đã được phê duyệt; tiếp tục đánh giá các tín hiệu còn lại**. Muốn làm được điều đó, cần xác định phạm vi bảo trì rõ ràng, dùng matcher hẹp, giữ các kiểm tra độc lập và xác minh lại sau khi cửa sổ kết thúc.

## 1. Phân biệt tắt thông báo với tắt giám sát

Các cơ chế thường bị nhầm lẫn:

| Cơ chế | Tác động chính | Điều vẫn tiếp tục |
|---|---|---|
| Silence trong Alertmanager | Chặn notification của những alert khớp matcher trong thời gian silence còn hiệu lực | Prometheus vẫn đánh giá rule; alert vẫn có thể ở trạng thái firing và hiển thị trên giao diện |
| Inhibition trong Alertmanager | Chặn notification của alert đích khi alert nguồn thỏa điều kiện và các nhãn liên quan khớp | Các alert nguồn/đích vẫn được đánh giá và có thể hiển thị |
| Tắt alert rule hoặc bỏ scrape target | Ngừng tạo hoặc thu thập một phần tín hiệu giám sát | Chỉ các kiểm tra độc lập khác mới có thể phát hiện vấn đề ở phạm vi đó |
| Tắt dashboard hoặc bỏ qua cảnh báo thủ công | Làm giảm khả năng quan sát hoặc phản ứng của người vận hành | Không đảm bảo bất kỳ kiểm tra nào còn lại phát hiện được sự cố |

Với bảo trì có kế hoạch, thường nên giữ rule và telemetry hoạt động, rồi dùng silence có phạm vi chính xác để chặn notification dự kiến. Không tắt toàn bộ rule hoặc ngừng scrape chỉ để tránh page; làm vậy có thể che khuất lỗi ngoài dự kiến và khiến việc xác minh phục hồi khó hơn.

Silence không làm alert biến mất khỏi dữ liệu giám sát. Người vận hành vẫn cần xem dashboard, alert state và log trong suốt quá trình bảo trì.

## 2. Xác định chính xác phạm vi bảo trì

Trước khi tạo silence, ghi rõ đối tượng thực sự được bảo trì:

- **Dịch vụ hoặc thành phần:** ví dụ `checkout-worker`, database replica hoặc ingress controller.
- **Môi trường:** production, staging hay một môi trường thử nghiệm cụ thể.
- **Vùng/cluster/instance:** chỉ những vùng hoặc node nằm trong kế hoạch.
- **Loại alert dự kiến:** ví dụ alert restart hoặc no-data của node đang được nâng cấp.
- **Thời gian:** thời điểm bắt đầu, kết thúc dự kiến và múi giờ.
- **Chủ sở hữu:** người tạo silence, người phê duyệt và đội chịu trách nhiệm theo dõi.
- **Tác động được chấp nhận:** chức năng nào có thể suy giảm trong cửa sổ bảo trì và ngưỡng nào vẫn phải page.

Không dùng một mô tả chung như “bảo trì production” nếu chỉ một cluster hoặc một nhóm instance được thay đổi. Càng cụ thể về phạm vi, càng dễ giữ các cảnh báo ngoài phạm vi hoạt động.

### Ví dụ phạm vi

Giả sử đội Platform nâng cấp hai node trong `prod-a`, còn `prod-b` và các dịch vụ khác vẫn phục vụ người dùng:

| Đối tượng | Trong phạm vi bảo trì? | Cách giám sát |
|---|---|---|
| Hai node được nâng cấp trong `prod-a` | Có | Có thể silence alert restart/no-data dự kiến cho đúng hai node |
| Các node còn lại trong `prod-a` | Không | Tiếp tục page khi có lỗi ngoài dự kiến |
| `prod-b` | Không | Giữ toàn bộ alert và kiểm tra độc lập |
| Tỷ lệ lỗi checkout ở cấp dịch vụ | Không tự động nằm trong phạm vi | Tiếp tục đánh giá và page nếu người dùng bị ảnh hưởng vượt ngưỡng |
| Synthetic check từ bên ngoài | Không | Tiếp tục kiểm tra khả năng truy cập thực tế |
| Alert mất scrape toàn bộ Prometheus hoặc Alertmanager | Không | Tiếp tục cảnh báo vì đây là rủi ro mất khả năng quan sát |

Nếu kế hoạch cho phép suy giảm một phần capacity, điều đó không có nghĩa được phép bỏ qua mọi lỗi của dịch vụ. Các ngưỡng SLO, số replica tối thiểu và tiêu chí page vẫn cần được duy trì.

## 3. Dùng matcher hẹp cho silence

Trong Alertmanager, silence áp dụng cho alert có labels khớp với các matcher được khai báo. Hãy dùng đủ nhãn để nhận diện chính xác đối tượng bảo trì.

Ví dụ, chỉ silence alert `NodeExporterDown` của hai node trong cluster `prod-a`, môi trường production:

```text
alertname = NodeExporterDown
environment = production
cluster = prod-a
instance =~ (node-17|node-18)
```

Các matcher này có ý nghĩa:

- `alertname` giới hạn loại alert được phép silence.
- `environment` tránh áp dụng nhầm sang staging hoặc môi trường khác.
- `cluster` giới hạn vùng triển khai.
- `instance` chỉ chọn hai node đã được phê duyệt.

Tránh tạo silence chỉ với `environment=production` hoặc `service=checkout` nếu kế hoạch chỉ tác động tới một node. Một matcher quá rộng có thể che cả lỗi mới phát sinh trên các thành phần không được bảo trì.

Nếu cần silence nhiều loại alert dự kiến cho cùng node, hãy liệt kê rõ các alertname hoặc tạo các silence riêng có cùng thời hạn và owner. Không dùng regex rộng như `alertname=~".*"` chỉ để tiện thao tác.

### Ví dụ đối chiếu matcher

| Matcher | Phạm vi | Nhận xét |
|---|---|---|
| `instance="node-17"` và `cluster="prod-a"` | Một node trong một cluster | Hẹp, dễ kiểm tra |
| `service="checkout"` | Tất cả alert mang nhãn service checkout | Có thể quá rộng nếu chỉ bảo trì một worker |
| `environment="production"` | Nhiều dịch vụ production | Quá rộng cho hầu hết bảo trì cục bộ |
| `alertname=~".*"` | Mọi loại alert có thể khớp | Không nên dùng làm silence bảo trì thông thường |

Matcher chỉ có tác dụng nếu alert thực sự có các labels đó. Trước khi tạo silence, kiểm tra label set trên alert đang hoạt động và xác nhận các giá trị chính xác, bao gồm chữ hoa/thường và cách đặt tên môi trường.

## 4. Giữ alert cấp dịch vụ và SLO hoạt động

Một thành phần đang bảo trì có thể tạo ra cảnh báo hạ tầng dự kiến, nhưng cảnh báo cấp dịch vụ vẫn cần phát hiện tác động vượt mức được chấp nhận.

Ví dụ, khi nâng cấp một node checkout worker:

- Có thể silence `NodeRestarting` hoặc `NodeExporterDown` cho đúng node trong thời gian nâng cấp.
- Tiếp tục theo dõi tỷ lệ giao dịch checkout thành công, độ trễ và burn rate SLO.
- Tiếp tục theo dõi capacity còn lại, số worker khỏe và backlog.
- Page nếu các worker còn lại quá tải, giao dịch lỗi tăng hoặc error budget bị tiêu thụ nhanh.

Không silence tất cả alert có nhãn `service=checkout` chỉ vì một thành phần checkout đang được bảo trì. Cảnh báo SLO ở cấp người dùng là lớp bảo vệ quan trọng để phát hiện tác động ngoài dự kiến.

Nếu SLO có một ngoại lệ bảo trì được công bố trong hợp đồng dịch vụ, việc loại trừ thời gian đó khỏi báo cáo SLO phải được định nghĩa riêng trong chính sách SLO. Silence notification không tự động thay đổi cách tính SLI, SLO hoặc error budget.

## 5. Duy trì các kiểm tra độc lập ngoài phạm vi

Trong thời gian bảo trì, nên giữ ít nhất các lớp kiểm tra sau nếu chúng phù hợp với kiến trúc dịch vụ:

1. **Kiểm tra người dùng từ bên ngoài:** synthetic check từ vùng hoặc mạng độc lập để xác minh endpoint công khai vẫn hoạt động.
2. **SLI cấp dịch vụ:** tỷ lệ request thành công, latency, giao dịch hoàn tất hoặc các tín hiệu nghiệp vụ chính.
3. **Capacity và dự phòng:** số replica/node khỏe, khả năng failover, CPU/memory headroom và số worker còn lại.
4. **Dependency:** database, queue, cache, DNS, ingress hoặc dịch vụ bên ngoài không nằm trong kế hoạch bảo trì.
5. **Data integrity:** số giao dịch, checksum, đối soát, thứ tự xử lý và trạng thái dữ liệu khi thao tác có nguy cơ ảnh hưởng tính toàn vẹn.
6. **Telemetry pipeline:** scrape success, exporter, rule evaluation, Alertmanager và đường gửi notification.

Các kiểm tra này nên có owner và route riêng. Nếu một lớp kiểm tra bị silence theo kế hoạch, phải có một tín hiệu độc lập khác xác minh cùng mục tiêu. Không nên chỉ dựa vào metric từ chính node đang bị tắt hoặc khởi động lại để kết luận hệ thống vẫn khỏe.

## 6. Dùng inhibition cho quan hệ nguyên nhân và triệu chứng

Inhibition phù hợp khi một alert cấp cao đang hoạt động giải thích một nhóm alert cấp thấp. Ví dụ, nếu toàn bộ cluster `prod-a` mất kết nối mạng, nhiều alert `NodeUnreachable` có thể không cần gửi riêng lẻ trong khi alert `ClusterNetworkDown` đã page.

Ví dụ cấu hình khái niệm:

```yaml
inhibit_rules:
- source_matchers:
  - alertname="ClusterNetworkDown"
  target_matchers:
  - alertname="NodeUnreachable"
  equal: [environment, cluster]
```

Quy tắc này chỉ ức chế alert node khi alert nguồn `ClusterNetworkDown` đang firing và các nhãn `environment`, `cluster` của hai alert bằng nhau. Cần điều chỉnh matcher và nhãn theo cấu hình thực tế; nếu không có nhãn equality cần thiết hoặc nguồn/đích không cùng phạm vi, inhibition có thể không hoạt động như mong đợi.

Inhibition không phải là cách tạo cửa sổ bảo trì. Nếu cluster đang bảo trì nhưng không có alert nguồn phù hợp, rule inhibition có thể không chặn các alert dự kiến. Ngược lại, nếu tạo một alert nguồn giả chỉ để ức chế hàng loạt alert trong thời gian bảo trì, có nguy cơ chặn luôn lỗi mới ngoài phạm vi. Với bảo trì có kế hoạch, silence có matcher và thời hạn chính xác thường dễ kiểm soát hơn.

Ngay cả khi alert đích bị inhibition, alert vẫn được đánh giá và có thể hiển thị. Khi alert nguồn resolved, các alert đích còn firing có thể được thông báo trở lại theo trạng thái và chính sách notification. Hãy kiểm thử trường hợp này trước khi dùng inhibition trong production.

## 7. Quản lý thời hạn silence và trách nhiệm

Mỗi silence bảo trì cần có:

- **Start time và end time:** dùng thời gian có múi giờ rõ ràng, khớp với cửa sổ thay đổi đã phê duyệt.
- **Created by:** người tạo silence.
- **Approved by/owner:** người chịu trách nhiệm cho kế hoạch bảo trì.
- **Comment:** mã change/ticket và lý do silence.
- **Matchers:** phạm vi chính xác của alert được phép chặn notification.
- **Review point:** thời điểm kiểm tra xem silence còn cần thiết hay không.

Ưu tiên silence có thời hạn tự hết. Không tạo silence vô thời hạn cho bảo trì ngắn. Nếu công việc kéo dài, người phụ trách cần đánh giá lại tác động và gia hạn có chủ đích; không tự động kéo dài mọi silence.

Ví dụ nội dung comment:

```text
Change: CHG-4821
Purpose: Upgrade node-17 and node-18 in prod-a
Owner: Platform On-call
Approved window: 2026-12-01 22:00-23:00 UTC
Scope: NodeExporterDown and NodeRestarting on the two named nodes only
Review: Verify cluster capacity and checkout SLI every 10 minutes
```

Khi tạo silence, cần kiểm tra preview hoặc danh sách alert khớp trước khi xác nhận. Nếu nền tảng không cung cấp preview, truy vấn alert đang hoạt động theo đúng matcher để ước lượng phạm vi. Sau khi tạo, ghi lại silence ID trong change record để có thể tìm, kiểm tra và kết thúc sớm.

## 8. Quy trình vận hành trước, trong và sau bảo trì

### Trước bảo trì

1. Xác nhận change được phê duyệt, phạm vi node/service/region và cửa sổ thời gian.
2. Liệt kê alert dự kiến phát sinh do thao tác và alert vẫn phải page.
3. Xác nhận các kiểm tra độc lập: synthetic, SLO, capacity, dependency và telemetry.
4. Tạo silence bằng matcher hẹp, có owner, comment và thời hạn.
5. Kiểm tra danh sách alert được silence để bảo đảm không bao gồm thành phần ngoài phạm vi.
6. Ghi lại baseline trước thay đổi: số replica khỏe, request success rate, latency, backlog và trạng thái dependency.

### Trong bảo trì

1. Giữ dashboard và alert evaluation hoạt động.
2. Theo dõi các kiểm tra ngoài phạm vi và các ngưỡng không được phép vượt.
3. Kiểm tra định kỳ capacity còn lại, error rate, latency và backlog.
4. Nếu xuất hiện lỗi ngoài phạm vi, xử lý theo severity bình thường; không giả định đó là nhiễu bảo trì.
5. Nếu phạm vi thay đổi, dừng và đánh giá lại silence trước khi mở rộng matcher.
6. Nếu công việc hoàn thành sớm, kết thúc silence sớm thay vì chờ hết hạn.

### Sau bảo trì

1. Xác minh node/service đã hoạt động và telemetry đã trở lại.
2. Kiểm tra SLI/SLO, synthetic check, capacity và data integrity.
3. Kết thúc silence còn hiệu lực nếu không còn cần thiết.
4. Kiểm tra alert firing bị chặn trong thời gian bảo trì; đánh giá xem có lỗi nào cần incident hoặc follow-up.
5. Xác nhận các route và notification bình thường trở lại.
6. Ghi lại kết quả, thời gian thực tế và mọi sai lệch so với kế hoạch.

## 9. Ví dụ: chỉ silence node được bảo trì, vẫn page lỗi dịch vụ

Giả sử đội Platform bảo trì `node-17` và `node-18` trong `prod-a` từ 22:00 đến 23:00 UTC. Checkout vẫn phải phục vụ traffic qua các node khác.

| Tín hiệu | Cách xử lý trong cửa sổ bảo trì | Lý do |
|---|---|---|
| `NodeRestarting` trên node-17/node-18 | Silence có thời hạn | Đã dự kiến trong kế hoạch |
| `NodeExporterDown` trên node-17/node-18 | Silence có thời hạn nếu đây là hệ quả dự kiến | Tránh page cho trạng thái đã biết |
| `NodeExporterDown` trên node-21 | Tiếp tục alert bình thường | Node ngoài phạm vi, có thể là lỗi mới |
| Checkout 5xx rate vượt ngưỡng | Tiếp tục page | Triệu chứng trực tiếp của người dùng |
| Checkout burn rate cao | Tiếp tục page | Error budget vẫn phản ánh chất lượng dịch vụ |
| Synthetic checkout thất bại từ hai vùng | Tiếp tục page | Kiểm tra độc lập phát hiện tác động thực tế |
| Queue backlog tăng bất thường | Tiếp tục cảnh báo theo ngưỡng | Có thể cho thấy capacity còn lại không đủ |
| Toàn bộ scrape target biến mất | Page đội telemetry/platform | Có nguy cơ mất khả năng quan sát ngoài dự kiến |

Nếu checkout 5xx tăng lúc 22:20, người trực phải điều tra như một sự cố thực. Không được kết luận lỗi do bảo trì nếu chưa có bằng chứng liên hệ với hai node đang thay đổi.

## 10. Xử lý khi phạm vi bảo trì thay đổi hoặc kéo dài

Phạm vi thực tế có thể khác kế hoạch: node mới được thêm vào, failover không thành công hoặc cửa sổ kéo dài. Trong trường hợp đó:

- Không mở rộng silence ngay lập tức chỉ để dập page mới.
- Xác minh alert mới có thật sự thuộc thành phần và hành động bảo trì không.
- Đánh giá tác động tới người dùng và capacity còn lại.
- Cập nhật change record, owner và thời gian kết thúc mới.
- Tạo hoặc chỉnh silence theo matcher hẹp sau khi được phê duyệt.
- Giữ các cảnh báo cấp dịch vụ, vùng khác và dependency độc lập hoạt động.

Nếu một lỗi ngoài phạm vi xảy ra trong khi bảo trì, có thể cần dừng thay đổi để khôi phục dự phòng hoặc giảm rủi ro. Silence không được dùng để hợp thức hóa việc tiếp tục một thay đổi khi dịch vụ đã vượt ngưỡng an toàn.

## 11. Kiểm thử chính sách silence và inhibition

Trước khi áp dụng, kiểm thử ít nhất các tình huống sau:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Alert của đúng node nằm trong phạm vi bảo trì firing | Notification bị silence trong đúng cửa sổ; alert vẫn hiển thị và được đánh giá |
| Alert cùng loại trên node ngoài phạm vi firing | Notification vẫn được gửi bình thường |
| SLI cấp dịch vụ vượt ngưỡng trong bảo trì | Page vẫn được gửi tới đội trực |
| Synthetic check từ vùng độc lập thất bại | Alert vẫn được route theo severity |
| Silence hết hạn | Notification cho alert còn firing được phép gửi theo chính sách hiện tại |
| Công việc hoàn tất sớm và silence được kết thúc | Alert ngoài phạm vi và alert của đối tượng đó được thông báo bình thường trở lại |
| Matcher quá rộng | Kiểm thử phải phát hiện các alert ngoài dự kiến bị khớp trước khi triển khai |
| Alert nguồn của inhibition resolved | Alert đích còn firing được xử lý lại theo chính sách notification |
| Telemetry của cả hệ thống mất | Cảnh báo độc lập về scrape/monitoring vẫn phát hiện được |

Checklist vận hành:

- [ ] Change có owner, phê duyệt, phạm vi và cửa sổ thời gian rõ ràng.
- [ ] Silence chỉ khớp alertname và đối tượng thực sự được bảo trì.
- [ ] Silence có comment, người tạo và thời hạn tự hết.
- [ ] Đã kiểm tra danh sách alert thực sự khớp matcher.
- [ ] Rule evaluation và telemetry vẫn hoạt động.
- [ ] SLI/SLO cấp dịch vụ và synthetic checks không bị silence ngoài chủ đích.
- [ ] Các vùng, node, tenant và dependency ngoài phạm vi tiếp tục được giám sát.
- [ ] Có người theo dõi dashboard và kiểm tra định kỳ trong cửa sổ bảo trì.
- [ ] Có cách kết thúc silence sớm và kiểm tra lại sau bảo trì.
- [ ] Có diễn tập trường hợp lỗi ngoài phạm vi xuất hiện đồng thời.

## 12. Đo chất lượng giám sát trong thời gian bảo trì

Sau mỗi đợt bảo trì, xem xét:

- **Silence scope accuracy:** tỷ lệ alert bị silence đúng với phạm vi đã phê duyệt.
- **Out-of-scope detection:** số sự cố ngoài phạm vi được phát hiện và thời gian phát hiện.
- **Missed alert:** cảnh báo quan trọng bị chặn nhầm hoặc chỉ được phát hiện sau khi silence hết hạn.
- **Silence duration:** thời gian silence thực tế so với cửa sổ bảo trì đã phê duyệt.
- **Unexpected impact:** số lần SLI, synthetic check hoặc capacity vượt ngưỡng trong cửa sổ.
- **Post-maintenance recovery:** thời gian telemetry và các tín hiệu dịch vụ trở lại bình thường.

Nếu có alert ngoài phạm vi bị silence nhầm, xem lại matcher và label design. Nếu một lỗi người dùng không được phát hiện, xác định lớp kiểm tra nào đã bị tắt hoặc thiếu độc lập. Nếu silence thường kéo dài quá kế hoạch, cải thiện quy trình kết thúc sớm và nhắc owner đánh giá lại.

Mục tiêu của silence và inhibition là giảm notification không cần thiết trong khi giữ nguyên khả năng quan sát. Khi phạm vi được giới hạn, thời hạn được quản lý và các kiểm tra độc lập tiếp tục chạy, đội vận hành có thể thực hiện bảo trì có kiểm soát mà vẫn phát hiện kịp thời sự cố ngoài dự kiến.
