# Giữ tín hiệu ảnh hưởng khách hàng khi ức chế cảnh báo hệ quả

Trong kiến trúc nhiều vùng, một lỗi ở dependency hoặc một vùng có thể tạo ra chuỗi cảnh báo ở nhiều tầng. Ví dụ, network partition làm replica không thể kết nối, probe của từng workload thất bại, hàng đợi retry tăng và API bắt đầu trả lỗi. Nếu mỗi triệu chứng đều gửi một page, đội trực bị đánh thức nhiều lần cho cùng một nguyên nhân. Nếu inhibition được cấu hình quá rộng, cảnh báo về giao dịch thất bại hoặc độ trễ mà khách hàng đang trải nghiệm cũng có thể bị che khuất.

Thiết kế cảnh báo trong `DEVOPS_ALERTING_STRATEGY` phải dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Vì vậy, khi giảm nhiễu, cần giữ tín hiệu tác động khách hàng độc lập và dễ nhìn thấy; chỉ ức chế notification của những cảnh báo hệ quả đã được xác nhận là trùng hành động hoặc không cần xử lý riêng. Việc một nguyên nhân đã được phát hiện không có nghĩa là tác động đã kết thúc.

Sau bài học này, người học có thể:

- Phân biệt cảnh báo tác động khách hàng, cảnh báo nguyên nhân và cảnh báo hệ quả.
- Thiết kế SLI/SLO theo vùng, hành trình và nhóm khách hàng để phát hiện ảnh hưởng cục bộ.
- Chọn cảnh báo nguồn và cảnh báo đích của inhibition dựa trên quan hệ nguyên nhân có thể chứng minh.
- Giới hạn inhibition theo môi trường, vùng và failure domain; tránh ức chế chéo vùng.
- Giữ event, trạng thái và bằng chứng của alert bị ức chế để điều tra và bàn giao.
- Kiểm thử cả trường hợp được ức chế lẫn trường hợp bắt buộc phải tiếp tục page.

## 1. Phân loại tín hiệu trước khi giảm nhiễu

Một incident nhiều vùng thường có ba nhóm tín hiệu. Mỗi nhóm trả lời một câu hỏi khác nhau và cần được xử lý theo cách riêng.

| Nhóm tín hiệu | Câu hỏi | Ví dụ | Vai trò trong vận hành |
|---|---|---|---|
| **Tác động khách hàng (impact)** | Khách hàng có đang gặp lỗi, chậm hoặc không thể hoàn tất hành trình không? | Availability của API/giao dịch giảm, latency vượt SLO, synthetic journey thất bại, error budget burn tăng | Bằng chứng về mức độ nghiêm trọng và phạm vi ảnh hưởng; thường cần giữ notification cho đội sở hữu dịch vụ |
| **Nguyên nhân (cause)** | Thành phần hoặc dependency nào đang gây ra vấn đề? | Region mất kết nối, DNS lỗi, database không khả dụng, load balancer hoặc control plane gặp sự cố | Giúp xác định đội xử lý và hành động khôi phục nguyên nhân |
| **Hệ quả (consequence)** | Những triệu chứng kỹ thuật nào xuất hiện do nguyên nhân đã biết? | Pod không kết nối được dependency, từng replica probe thất bại, retry tăng, queue tạm thời phình to | Có thể chỉ cần giữ làm bằng chứng hoặc cập nhật incident; notification riêng có thể được ức chế nếu không cần hành động độc lập |

Không phân loại chỉ dựa trên tên alert hoặc tầng phát metric. Một alert phát từ nền tảng vẫn có thể là tín hiệu tác động nếu nó đo trực tiếp khả năng phục vụ người dùng qua load balancer hoặc edge. Một alert phát từ ứng dụng có thể chỉ là hệ quả nếu nó đếm lỗi kết nối tới một dependency đã được xác nhận đang mất kết nối. Hãy xét ý nghĩa của phép đo, đối tượng đo và hành động mà người nhận cần thực hiện.

Quy tắc quan trọng: alert tác động khách hàng không trở thành alert hệ quả chỉ vì đã tìm ra nguyên nhân. Khi database gặp sự cố và checkout không hoàn tất giao dịch, cả hai sự kiện đều đúng: database là nguyên nhân, checkout là tác động. Đội trực cần nhìn thấy cả hai để vừa khôi phục dependency vừa ưu tiên mức độ ảnh hưởng.

## 2. Giữ tín hiệu tác động độc lập với tín hiệu nguyên nhân

Một cảnh báo impact tốt đo dịch vụ từ góc nhìn người dùng hoặc từ một SLI gần với hành trình người dùng. Ví dụ:

- Tỷ lệ giao dịch thành công theo dịch vụ và vùng.
- Phân vị latency của request quan trọng, tính trên request hợp lệ.
- Tỷ lệ lỗi ở endpoint công khai hoặc synthetic journey.
- Số khách hàng hoặc tenant bị ảnh hưởng, nếu phép đo này có thể tổng hợp an toàn.
- Error budget burn rate của SLO trong các cửa sổ thời gian phù hợp.

Không chỉ dựa vào một SLI toàn cục. Một dịch vụ có thể vẫn đạt availability tổng thể vì traffic tự động chuyển sang vùng dự phòng, trong khi khách hàng tại vùng nguồn bị lỗi hoặc latency tăng. Nếu chỉ xem số liệu gộp toàn cầu, lượng traffic lớn ở vùng khỏe có thể che lấp sự cố cục bộ. Theo dõi SLI theo các chiều có ý nghĩa vận hành như `region`, `service`, `journey` hoặc nhóm khách hàng được phép tổng hợp; đặt ngưỡng dựa trên volume và SLO của từng lát cắt.

| Góc nhìn | Điều cần đo | Lý do cần giữ |
|---|---|---|
| Toàn dịch vụ | Tỷ lệ request thành công và latency tổng thể | Cho biết mức độ ảnh hưởng chung sau khi traffic được định tuyến hoặc failover |
| Theo vùng nhận request | Availability, latency và lỗi của request được phục vụ tại từng vùng | Phát hiện vùng phục vụ kém dù các vùng khác vẫn khỏe |
| Theo hành trình | Kết quả của luồng đăng nhập, tìm kiếm, thanh toán hoặc API quan trọng | Một endpoint phụ có thể khỏe trong khi hành trình chính thất bại |
| Theo nhóm khách hàng | Tỷ lệ thành công của cohort/tenant quan trọng khi có đủ dữ liệu tổng hợp | Phát hiện ảnh hưởng không đồng đều mà không làm lộ dữ liệu cá nhân |
| Theo đường đi dependency | Lỗi và latency khi dịch vụ gọi dependency ở từng vùng | Phân biệt lỗi tại vùng chạy ứng dụng với lỗi ở dependency từ xa |

Khi lưu lượng thấp, tỷ lệ phần trăm có thể dao động mạnh. Kết hợp số lượng mẫu tối thiểu, cửa sổ đánh giá, synthetic check và burn rate thay vì page chỉ vì một vài request lỗi. Không loại bỏ hoàn toàn cảnh báo theo vùng vì volume thấp; có thể dùng synthetic probe hoặc mức độ nghiêm trọng khác để duy trì khả năng phát hiện.

Alert impact cần có owner là đội sở hữu dịch vụ, `slo` hoặc hành trình liên quan, phạm vi vùng, severity, dashboard và runbook. Nếu khách hàng vẫn bị ảnh hưởng trong khi alert nguyên nhân đang firing, incident phải hiển thị rõ impact alert và dữ liệu SLI mới nhất.

## 3. Xác định cảnh báo hệ quả nào có thể ức chế

Một alert hệ quả chỉ phù hợp để inhibition khi thỏa tất cả điều kiện sau:

1. Có một alert nguồn đang firing và nguồn đó đại diện cho nguyên nhân hoặc failure domain đã được xác nhận.
2. Alert đích là triệu chứng dự kiến của chính nguyên nhân đó, trong cùng phạm vi môi trường/vùng/thành phần.
3. Alert đích không đòi hỏi một hành động độc lập từ một owner khác.
4. Việc không gửi notification riêng không làm mất tín hiệu về tác động khách hàng, SLO hoặc một vùng khác.
5. Event, trạng thái và dữ liệu của alert đích vẫn được lưu để điều tra, tương quan và kiểm tra chính sách suppression.

Ví dụ có thể cân nhắc ức chế notification: khi `RegionNetworkUnavailable` đã xác nhận mất kết nối trong `region-a`, các alert probe kết nối tới cùng dependency từ từng pod trong chính `region-a` có thể không cần page riêng. Tuy nhiên, alert `CheckoutAvailabilityBurn` tại `region-a` vẫn cần được giữ vì nó thể hiện giao dịch khách hàng thất bại. Alert `CheckoutLatencyHigh` tại `region-b` cũng phải tiếp tục vì nó có thể là tác động mới trong vùng dự phòng.

Một bảng quyết định giúp tránh nhầm lẫn:

| Alert đích | Có nên ức chế notification? | Điều kiện |
|---|---|---|
| Probe từng pod tới dependency đã xác nhận mất kết nối trong cùng vùng | Có thể | Chỉ khi probe không có hành động độc lập và alert nguồn cùng failure domain đang firing |
| Replica endpoint unreachable do region đã mất mạng | Có thể | Phạm vi vùng khớp và tín hiệu được giữ trong incident |
| Customer journey availability burn | Không | Đây là tín hiệu trực tiếp về tác động người dùng |
| SLO burn ở vùng failover | Không | Có thể phản ánh thiếu capacity hoặc sự cố thứ hai ở vùng nhận traffic |
| Queue backlog tăng | Tùy trường hợp | Nếu backlog tự hồi phục và không cần hành động có thể chỉ giữ trong incident; nếu nguy cơ trễ SLA hoặc mất dữ liệu thì phải cảnh báo |
| Database saturation sau failover | Không tự động | Vùng dự phòng có thể cần tăng capacity hoặc giảm tải ngay |
| Alert từ một dependency khác trong cùng cluster | Không mặc định | Cùng cluster không chứng minh cùng nguyên nhân |

Nếu không chắc alert đích có cần hành động riêng hay không, giữ notification ở mức phù hợp và thu thập bằng chứng trước khi thêm inhibition. Suppression quá rộng có thể giảm số page trong ngắn hạn nhưng làm tăng thời gian phát hiện tác động thứ cấp.

## 4. Thiết kế nhãn để inhibition không lan sang vùng khác

Inhibition của Alertmanager so sánh nhãn giữa alert nguồn và alert đích theo các nhãn trong `equal`. Do đó, các nhãn phạm vi phải có giá trị nhất quán và không rỗng. Với kiến trúc nhiều vùng, tối thiểu cần cân nhắc:

| Nhãn | Mục đích |
|---|---|
| `environment` | Ngăn alert ở staging ức chế alert production |
| `region` | Giới hạn suppression vào đúng vùng phát sinh nguyên nhân |
| `cluster` hoặc `failure_domain` | Phân biệt cluster, zone hoặc miền lỗi dùng chung |
| `dependency` | Xác định dependency mà alert nguồn và đích cùng nói tới |
| `service` | Dùng khi quan hệ chỉ áp dụng cho một dịch vụ cụ thể; tránh gán nhãn service tùy tiện cho tài nguyên dùng chung |
| `alert_role` | Phân biệt `impact`, `cause` và `consequence` trong quy ước nội bộ |

Không đưa `region` vào `equal` một cách máy móc nếu alert nguồn và đích được định nghĩa ở các cấp khác nhau. Trước tiên, xác định quan hệ failure domain. Nếu nguồn là sự cố network của một region và đích là probe trong cùng region, dùng `environment` và `region` là hợp lý. Nếu dependency là dịch vụ toàn cục và alert đích nằm ở nhiều vùng, một rule ức chế chéo vùng chỉ an toàn khi quan hệ nhân quả và phạm vi được mô hình hóa rõ; không dùng một nhãn toàn cục chung chung để che tất cả triệu chứng.

Trong Alertmanager, nhãn bị thiếu hoặc có giá trị rỗng có thể khiến so sánh `equal` không phân biệt được như mong muốn. Vì vậy, kiểm tra rule và dữ liệu đầu vào để đảm bảo các nhãn phạm vi bắt buộc luôn tồn tại và có giá trị hợp lệ. Đưa validation vào quy trình review rule hoặc kiểm thử cấu hình.

Ví dụ metadata cho tín hiệu nguồn và hệ quả:

```yaml
# Nguyên nhân trong một failure domain
alertname: RegionNetworkUnavailable
labels:
  environment: production
  region: region-a
  failure_domain: region-a-network
  dependency: order-database
  alert_role: cause
  owner_team: platform-network
```

```yaml
# Hệ quả kỹ thuật trong cùng failure domain
alertname: DependencyProbeFailed
labels:
  environment: production
  region: region-a
  failure_domain: region-a-network
  dependency: order-database
  service: checkout
  alert_role: consequence
  owner_team: team-checkout
```

Alert impact cần có vai trò và định danh riêng:

```yaml
alertname: CheckoutCustomerJourneyAvailabilityBurn
labels:
  environment: production
  region: region-a
  service: checkout
  journey: payment
  slo: checkout-payment-availability
  alert_role: impact
  owner_team: team-checkout
  severity: page
```

Các tên vùng, dependency và đội trong ví dụ là dữ liệu giả định. Trong hệ thống thật, dùng tên chuẩn từ service catalog và topology. Không lấy nhãn `alert_role` làm cơ chế bảo vệ duy nhất; matcher của inhibition phải nhắm đúng các tên alert hệ quả đã được review.

## 5. Viết inhibition hẹp và có thể giải thích

Ví dụ sau chỉ ức chế notification của probe hệ quả trong cùng môi trường và cùng vùng khi alert nguồn vùng đang mất mạng:

```yaml
inhibit_rules:
  - source_matchers:
      - 'alertname = "RegionNetworkUnavailable"'
    target_matchers:
      - 'alertname = "DependencyProbeFailed"'
      - 'alert_role = "consequence"'
    equal: [environment, region, dependency]
```

Rule này không đưa `CheckoutCustomerJourneyAvailabilityBurn` vào `target_matchers`, nên notification impact vẫn đi theo route của nó. Nó cũng không ức chế probe ở `region-b` khi source alert chỉ có `region-a`, vì nhãn `region` không khớp. Nếu nguồn alert không mang `dependency` hoặc nhãn đó rỗng, cần sửa hợp đồng metadata hoặc chọn một khóa tương quan khác đã được xác nhận; không bỏ bớt nhãn để làm rule khớp rộng hơn.

Trước khi triển khai, trả lời rõ bốn câu hỏi cho mỗi inhibition rule:

- **Nguồn nào?** Alert nào là bằng chứng đủ tin cậy về nguyên nhân hoặc failure domain?
- **Đích nào?** Những alert nào chỉ là triệu chứng phụ và không cần hành động độc lập?
- **Phạm vi nào?** Môi trường, vùng, cluster, dependency hoặc failure domain nào phải khớp?
- **Tín hiệu nào phải giữ?** Alert SLO, customer journey, cảnh báo capacity vùng failover và mọi tín hiệu có owner/hành động riêng phải được loại khỏi target matcher.

Mỗi rule nên có mô tả lý do, người sở hữu, ngày review và liên kết runbook hoặc tài liệu dependency. Khi topology hoặc chính sách failover thay đổi, review lại rule; một inhibition hợp lệ ở kiến trúc cũ có thể che mất tác động ở kiến trúc mới.

## 6. Không nhầm inhibition với việc đóng alert hoặc incident

Inhibition chỉ kiểm soát việc gửi notification của alert đích. Nó không xóa alert, không thay đổi điều kiện firing/resolved và không xác nhận khách hàng đã hết bị ảnh hưởng. Event và trạng thái của alert bị ức chế vẫn cần xuất hiện trong hệ thống quan sát hoặc lịch sử alert để người điều tra biết tín hiệu đã xảy ra.

Giữ riêng các vòng đời:

- **Alert nguồn:** firing khi điều kiện nguyên nhân đang đúng; resolved khi điều kiện đó không còn đúng.
- **Alert hệ quả:** vẫn có thể firing trong lúc notification bị ức chế; nếu nguyên nhân hết nhưng hệ quả còn tồn tại, hệ quả có thể được thông báo theo chính sách sau khi inhibition không còn áp dụng.
- **Alert impact:** được đánh giá theo SLI/SLO của dịch vụ và khách hàng; không tự resolved chỉ vì alert nguyên nhân đã resolved.
- **Incident:** chỉ đóng khi tác động khách hàng đã được xác minh phục hồi và quy trình incident cho phép đóng; một alert nguồn resolved không đủ để đóng incident.

Ví dụ, `RegionNetworkUnavailable` resolved sau khi kết nối vùng được khôi phục. Tuy nhiên, queue backlog vẫn có thể khiến thanh toán xử lý chậm, hoặc vùng failover vẫn thiếu capacity. Alert impact và các alert hệ quả còn firing phải tiếp tục được xem xét. Runbook cần có bước kiểm tra backlog, latency, error rate và SLO trước khi đánh dấu incident đã phục hồi.

Khi hệ thống notification gộp hoặc ức chế alert, incident timeline vẫn nên ghi nhận: alert nguồn bắt đầu lúc nào, alert đích nào bị ức chế, phạm vi nhãn đã khớp, notification nào đã gửi, trạng thái alert và thời điểm suppression kết thúc. Dữ liệu này giúp người trực giải thích vì sao một cảnh báo không tạo page và phát hiện suppression sai.

## 7. Ví dụ nhiều vùng: failover làm lộ tác động thứ cấp

Giả sử dịch vụ `checkout` hoạt động tại `region-a` và `region-b`. Khi network của `region-a` bị phân vùng, traffic được chuyển sang `region-b`. Trong `region-a`, probe của từng pod không kết nối được database. Trong `region-b`, lượng request tăng làm connection pool và latency tiến gần giới hạn. Một số khách hàng ở `region-a` gặp lỗi trong thời gian chuyển vùng; một phần giao dịch ở `region-b` bắt đầu chậm.

Các tín hiệu được phân loại như sau:

| Alert | Vùng | Vai trò | Chính sách |
|---|---|---|---|
| `RegionNetworkUnavailable` | `region-a` | Nguyên nhân | Page đội platform network |
| `DependencyProbeFailed` | `region-a` | Hệ quả kỹ thuật | Có thể ức chế notification nếu cùng dependency/failure domain; vẫn giữ event |
| `CheckoutPaymentAvailabilityBurn` | `region-a` | Tác động khách hàng | Giữ notification tới đội checkout |
| `CheckoutConnectionSaturation` | `region-b` | Nguy cơ/tác động tại vùng failover | Giữ notification nếu cần giảm tải hoặc tăng capacity |
| `CheckoutLatencySLOBurn` | `region-b` | Tác động khách hàng | Giữ notification và theo dõi SLO riêng của vùng |

Nếu dùng inhibition chỉ theo `environment=production`, alert probe ở `region-a` có thể làm suppression lan sang alert hệ quả ở `region-b`. Tệ hơn, nếu target matcher bao gồm mọi alert của checkout, tín hiệu latency và availability của khách hàng sẽ bị che đi. Việc thêm `region` và `dependency` vào phạm vi equal, cùng danh sách target hẹp, tránh được hai lỗi này.

Đội platform khôi phục network tại `region-a`; đội checkout kiểm tra tỷ lệ giao dịch thành công tại cả hai vùng, xử lý queue và xác nhận capacity `region-b`. Incident chỉ được đánh dấu phục hồi sau khi các chỉ số impact trở lại mức chấp nhận được qua cửa sổ xác minh. Các alert probe đã bị ức chế vẫn có trong timeline để giải thích chuỗi triệu chứng.

## 8. Kiểm thử đường truyền và các trường hợp phải tiếp tục cảnh báo

Kiểm thử rule trong staging hoặc receiver thử nghiệm trước khi áp dụng production. Với mỗi test, lưu alert labels, thời điểm firing, notification dự kiến, notification thực tế, lý do suppression và trạng thái incident. Không chỉ kiểm tra rằng số page giảm; phải chứng minh alert impact vẫn tới đúng owner.

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Source `RegionNetworkUnavailable` firing ở `region-a`; target probe cùng vùng và dependency firing | Notification probe có thể bị ức chế; event probe vẫn tồn tại; source được page tới platform owner |
| Source ở `region-a`; target probe ở `region-b` | Target không bị ức chế do nhãn `region` khác nhau |
| Source ở `region-a`; target customer journey SLO ở `region-a` | SLO alert vẫn gửi notification vì không nằm trong target matcher |
| Source ở `region-a`; target SLO burn ở `region-b` | SLO alert vẫn gửi notification và không bị suppression chéo vùng |
| Source alert resolved nhưng target consequence còn firing | Target không còn bị source đó ức chế và được xử lý theo route/grouping bình thường |
| Alert impact resolved nhưng source cause còn firing | Impact alert được cập nhật theo SLI; incident vẫn mở nếu nguyên nhân hoặc rủi ro chưa được xử lý |
| Thiếu `region`, `environment` hoặc `dependency` | Validation phát hiện nhãn thiếu; không dựa vào giá trị rỗng để áp dụng inhibition |
| Hai nguyên nhân độc lập cùng xuất hiện trong một vùng | Chỉ các target đúng quan hệ nguyên nhân bị ức chế; alert của nguyên nhân khác tiếp tục hoạt động |
| Failover chuyển traffic và gây saturation ở vùng nhận | Alert capacity/SLO của vùng nhận vẫn được định tuyến tới owner |
| Notification receiver hoặc incident API lỗi | Event được giữ và retry; lỗi tích hợp có thể quan sát; tín hiệu impact không bị mất |

Đặc biệt kiểm tra negative case: một alert không thuộc quan hệ nguyên nhân phải tiếp tục notification. Negative test quan trọng ngang với việc kiểm tra target đúng đã bị ức chế. Nếu rule không có negative test cho vùng khác hoặc alert SLO, chưa đủ bằng chứng để triển khai.

## 9. Runbook cho người trực khi thấy alert bị ức chế

Runbook cần giúp người trực hiểu alert nào bị ức chế, nguyên nhân nào kích hoạt inhibition và còn tín hiệu tác động nào phải theo dõi. Một trình tự thực hành:

1. Mở alert nguồn và xác nhận trạng thái firing, `environment`, `region`, dependency và failure domain.
2. Xem danh sách alert đích bị ức chế; xác nhận chúng thuộc cùng phạm vi và là triệu chứng phụ dự kiến.
3. Mở dashboard SLI/SLO theo vùng, hành trình và nhóm khách hàng được phép tổng hợp; xác định tác động hiện tại.
4. Kiểm tra vùng nhận traffic sau failover: capacity, queue, latency, error rate và dependency health.
5. Gắn alert impact, source và consequence vào cùng incident khi chúng liên quan; giữ owner riêng cho các hành động khác nhau.
6. Ghi nhận quyết định suppression, dữ kiện, thời điểm và hành động vào timeline.
7. Khi source resolved, kiểm tra target còn firing hay không và xác minh SLI/SLO trước khi đóng incident.

Checklist ngắn cho review inhibition rule:

- [ ] Source alert phản ánh nguyên nhân/failure domain đã xác nhận.
- [ ] Target matcher chỉ chứa triệu chứng hệ quả không cần hành động độc lập.
- [ ] `environment`, `region` và dependency/failure domain có giá trị chuẩn, không rỗng.
- [ ] Customer impact, SLO burn và cảnh báo vùng failover không nằm trong target matcher.
- [ ] Alert bị ức chế vẫn được lưu và liên kết với incident.
- [ ] Có negative test cho vùng khác, dịch vụ khác và alert impact.
- [ ] Có owner, runbook, lý do và lịch review cho rule.

## 10. Đo chất lượng suppression

Theo dõi hiệu quả giảm nhiễu bằng cả chỉ số notification và chỉ số phát hiện tác động:

- **Page trùng trên mỗi incident:** số lần page lặp cho cùng một hành động hoặc owner.
- **Tỷ lệ alert hệ quả được ức chế:** giúp nhận biết rule có hoạt động theo thiết kế, nhưng không phải mục tiêu tối ưu độc lập.
- **Tỷ lệ impact alert được định tuyến đúng:** số alert SLI/SLO tới đúng đội sở hữu dịch vụ.
- **Thời gian phát hiện impact:** thời gian từ khi khách hàng bắt đầu bị ảnh hưởng tới khi alert impact được gửi.
- **Suppression sai:** số trường hợp alert cần hành động bị ức chế, phát hiện qua review incident hoặc negative test.
- **Thời gian xác minh phục hồi:** thời gian từ khi source resolved tới khi SLI/SLO và backlog xác nhận dịch vụ ổn định.
- **Tỷ lệ alert bị ức chế có truy vết:** event có source, target, nhãn khớp và lý do suppression có thể tra cứu.

Rà soát các chỉ số sau mỗi thay đổi topology, routing hoặc failover. Một rule làm giảm 50% số page nhưng khiến đội trực bỏ lỡ sự cố ở vùng failover là rule không đạt yêu cầu. Chất lượng được đo bằng việc giảm thông báo không cần thiết trong khi thời gian phát hiện và mức độ quan sát tác động khách hàng vẫn được bảo toàn.

## 11. Tiêu chí hoàn thành

Thiết kế inhibition cho môi trường nhiều vùng sẵn sàng vận hành khi đáp ứng các điều kiện sau:

- Alert impact đo được SLI/SLO từ góc nhìn khách hàng và có thể phân tích theo vùng/hành trình phù hợp.
- Alert nguyên nhân và alert hệ quả có vai trò, owner và quan hệ dependency rõ ràng.
- Inhibition chỉ nhắm triệu chứng phụ trong đúng failure domain; không lan sang vùng hoặc dependency khác.
- Alert SLO, customer journey và tín hiệu capacity ở vùng failover tiếp tục được thông báo khi cần hành động.
- Event và trạng thái của alert bị ức chế vẫn được lưu, liên kết với incident và giải thích được.
- Incident chỉ đóng sau khi xác minh tác động khách hàng và SLI/SLO phục hồi.
- Có positive test, negative test, runbook và chỉ số theo dõi suppression sai.

Ức chế cảnh báo hệ quả giúp đội trực tập trung vào hành động cần thiết. Giữ tín hiệu impact độc lập giúp đội không nhầm việc đã biết nguyên nhân với việc khách hàng đã hết bị ảnh hưởng. Trong hệ thống nhiều vùng, hai điều này phải được thiết kế và kiểm chứng cùng nhau.
