# Xác định chủ sở hữu dịch vụ và trách nhiệm xử lý

Một cảnh báo chỉ có thể dẫn đến hành động khi có người hoặc đội chịu trách nhiệm tiếp nhận và xử lý. Nếu một rule phát hiện lỗi nhưng không xác định được dịch vụ thuộc đội nào, ai đang trực, ai có quyền thay đổi hệ thống và khi nào cần chuyển cấp, cảnh báo dễ bị bỏ sót hoặc chuyển qua lại giữa nhiều nhóm. Vì vậy, xác định chủ sở hữu dịch vụ là một phần cốt lõi của chiến lược cảnh báo vận hành.

Trong module **DEVOPS_ALERTING_STRATEGY**, mục tiêu là thiết kế cảnh báo có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Điều đó đòi hỏi mỗi tín hiệu quan trọng phải có chủ sở hữu rõ ràng để đặt ngưỡng, giảm nhiễu bằng grouping và inhibition, định tuyến tới đội trực, duy trì runbook và kiểm thử đường truyền cảnh báo. Quyền sở hữu cần được xác định trước khi sự cố xảy ra, sau đó được duy trì trong suốt vòng đời của dịch vụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt chủ sở hữu dịch vụ, người trực, người điều phối sự cố và đội vận hành nền tảng.
2. Xác định trách nhiệm kỹ thuật và vận hành cho dịch vụ cùng các dependency của nó.
3. Thiết kế thông tin ownership đủ để định tuyến cảnh báo và chuyển cấp khi cần.
4. Mô tả cách phân công trách nhiệm trong vòng đời cảnh báo và sự cố.
5. Nhận biết các dấu hiệu của dịch vụ không có chủ sở hữu hoặc có ranh giới trách nhiệm chưa rõ.

## 1. Chủ sở hữu dịch vụ là ai?

**Chủ sở hữu dịch vụ (service owner)** là cá nhân hoặc đội chịu trách nhiệm cuối cùng về sức khỏe, độ tin cậy và khả năng vận hành của một dịch vụ trong phạm vi đã thống nhất. Chủ sở hữu phải bảo đảm dịch vụ có người hỗ trợ, có mục tiêu độ tin cậy, có tín hiệu giám sát phù hợp và có quy trình phản hồi khi xảy ra sự cố.

Trong thực tế, quyền sở hữu thường được giao cho một **đội** thay vì một cá nhân. Một cá nhân có thể nghỉ phép, chuyển nhóm hoặc rời công ty; đội sở hữu cùng lịch trực và quy trình bàn giao giúp trách nhiệm tiếp tục tồn tại. Cần có một người liên hệ hoặc vai trò chịu trách nhiệm cụ thể trong từng ca trực, nhưng không nên để toàn bộ kiến thức vận hành chỉ nằm ở một người.

Chủ sở hữu dịch vụ cần chịu trách nhiệm cho các quyết định và kết quả như:

- Xác định ranh giới dịch vụ, chức năng quan trọng và dependency mà dịch vụ cần để phục vụ người dùng.
- Đề xuất và duy trì SLI/SLO phù hợp với trải nghiệm người dùng.
- Bảo đảm có telemetry đủ chất lượng để phát hiện và điều tra lỗi.
- Phê duyệt ngưỡng, mức độ nghiêm trọng và hành vi cảnh báo cho dịch vụ.
- Chỉ định đội trực, đường chuyển cấp và người có quyền thực hiện biện pháp khôi phục.
- Duy trì runbook, tài liệu vận hành và các bài kiểm thử cảnh báo.
- Xem xét cảnh báo gây nhiễu, cảnh báo bị bỏ lỡ và hành động cải thiện sau sự cố.

Quyền sở hữu không có nghĩa là đội đó tự xây dựng hoặc tự vận hành mọi thành phần liên quan. Một dịch vụ có thể dùng nền tảng do đội khác quản lý, nhưng chủ sở hữu vẫn phải hiểu dependency, biết cách nhận hỗ trợ và xác định trách nhiệm ở ranh giới tích hợp.

## 2. Phân biệt các vai trò liên quan

Một tổ chức có thể dùng tên vai trò khác nhau, nhưng cần phân biệt rõ các trách nhiệm sau:

| Vai trò | Trách nhiệm chính | Điều không nên mặc định |
|---|---|---|
| **Service owner** | Chịu trách nhiệm về sức khỏe, SLO, khả năng vận hành và mức độ sẵn sàng của dịch vụ | Không nhất thiết là người trực tiếp xử lý mọi page |
| **Service team** | Phát triển, triển khai, sửa lỗi và cải thiện dịch vụ; duy trì telemetry, rule và runbook | Không thể chuyển toàn bộ trách nhiệm vận hành cho đội nền tảng |
| **On-call responder** | Tiếp nhận cảnh báo trong ca trực, đánh giá mức độ ảnh hưởng, bắt đầu điều tra và thực hiện hành động được cho phép | Không phải lúc nào cũng là chuyên gia sâu nhất của mọi dependency |
| **Incident commander (IC)** | Điều phối sự cố lớn, phân công người xử lý, giữ nhịp cập nhật và quản lý quyết định điều phối | Không nên đồng thời bị cuốn vào mọi thao tác kỹ thuật chi tiết |
| **Platform/observability team** | Duy trì nền tảng thu thập telemetry, hệ thống alerting, tích hợp thông báo và công cụ dùng chung | Không sở hữu ý nghĩa nghiệp vụ hoặc ngưỡng SLO của mọi dịch vụ |
| **Dependency owner** | Vận hành thành phần dùng chung hoặc dịch vụ phụ thuộc, cung cấp đầu mối hỗ trợ và thông tin tình trạng | Không mặc nhiên chịu trách nhiệm cho toàn bộ hành vi của dịch vụ gọi đến |
| **Product/business owner** | Xác định ưu tiên nghiệp vụ, tác động tới khách hàng và quyết định thông tin kinh doanh cần truyền đạt | Không thay thế trách nhiệm kỹ thuật và phản hồi của đội vận hành |

Ở một nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò. Dù vậy, khi xảy ra sự cố lớn, cần nói rõ ai đang điều phối, ai đang điều tra và ai có quyền quyết định để tránh hai người cùng đưa ra chỉ thị mâu thuẫn hoặc một nhiệm vụ không có người nhận.

## 3. Xác định ranh giới dịch vụ và dependency

Không thể phân công trách nhiệm chính xác nếu chưa biết dịch vụ bắt đầu và kết thúc ở đâu. Ranh giới nên được mô tả theo khả năng mà dịch vụ cung cấp, các thành phần do đội kiểm soát và những giao diện mà dịch vụ phụ thuộc.

Ví dụ, dịch vụ checkout có thể gồm API checkout, logic xác nhận đơn và tích hợp thanh toán. Dịch vụ này sử dụng cơ sở dữ liệu đơn hàng, message broker và nhà cung cấp thanh toán bên ngoài. Đội checkout chịu trách nhiệm cho hành vi end-to-end của checkout, bao gồm xử lý lỗi khi dependency không đáp ứng. Đội cơ sở dữ liệu chịu trách nhiệm về nền tảng database theo hợp đồng vận hành của họ. Nhà cung cấp thanh toán có kênh hỗ trợ và cam kết riêng. Ranh giới này cho phép đội checkout điều tra, giảm thiểu ảnh hưởng và gọi đúng đầu mối mà không tranh luận về ownership giữa lúc người dùng đang gặp lỗi.

Với mỗi dependency quan trọng, cần ghi nhận:

- Tên thành phần và dịch vụ phụ thuộc vào nó.
- Đội hoặc nhà cung cấp sở hữu dependency.
- Kênh liên hệ khi có sự cố và điều kiện cần chuyển cấp.
- SLI hoặc tín hiệu sức khỏe mà dịch vụ phụ thuộc có thể quan sát.
- Hành vi dự phòng, giới hạn chịu lỗi hoặc biện pháp giảm thiểu đã được thống nhất.

Một đội có thể không kiểm soát được dependency bên ngoài, nhưng vẫn cần chịu trách nhiệm về cách dịch vụ của mình phản ứng khi dependency lỗi: timeout, retry có giới hạn, circuit breaker, thông báo trạng thái phù hợp hoặc tạm dừng một chức năng không thiết yếu. Trách nhiệm của dependency owner và service owner cần được mô tả ở hai phía của giao diện.

## 4. Thông tin ownership cần có trong danh mục dịch vụ

Danh mục dịch vụ (service catalog) là nơi tra cứu thông tin vận hành có thẩm quyền. Thông tin cần đủ cụ thể để một người trực có thể xác định đúng đội và tìm hướng xử lý mà không phải đoán theo tên repository hoặc hỏi nhiều kênh chat.

Một bản ghi cơ bản nên có:

| Trường | Ý nghĩa và cách dùng |
|---|---|
| `service` | Định danh ổn định, duy nhất của dịch vụ; dùng nhất quán trong telemetry và cảnh báo |
| `display_name` | Tên dễ đọc để người trực nhận biết dịch vụ |
| `owner_team` | Đội chịu trách nhiệm chính về dịch vụ |
| `technical_contact` | Kênh hoặc vai trò liên hệ về kỹ thuật; tránh chỉ ghi tên một cá nhân |
| `on_call_schedule` | Lịch trực hoặc tham chiếu tới lịch trực có hiệu lực |
| `escalation_policy` | Đường chuyển cấp khi không nhận được phản hồi hoặc cần chuyên môn cao hơn |
| `severity_policy` | Quy ước mức độ nghiêm trọng và điều kiện page, ticket hoặc chỉ ghi nhận |
| `slo_dashboard` | Nơi xem SLI/SLO và tình trạng error budget |
| `runbook` | Hướng dẫn điều tra, giảm thiểu và phục hồi |
| `dependencies` | Các dependency quan trọng cùng owner và kênh hỗ trợ |
| `lifecycle_status` | Trạng thái như active, maintenance hoặc deprecated để tránh định tuyến vào dịch vụ đã ngừng |

Ví dụ dưới đây minh họa một bản ghi ownership ở dạng YAML. Các giá trị trong dấu ngoặc nhọn là chỗ cần thay bằng thông tin thật của tổ chức:

```yaml
service: checkout
display_name: Checkout API
owner_team: commerce-platform
technical_contact: "#commerce-oncall"
on_call_schedule: "<on-call-schedule-reference>"
escalation_policy: "<escalation-policy-reference>"
severity_policy: "<severity-policy-reference>"
slo_dashboard: "<slo-dashboard-reference>"
runbook: "<checkout-runbook-reference>"
dependencies:
  - service: orders-database
    owner_team: data-platform
  - service: payment-provider
    owner_team: external-provider-support
lifecycle_status: active
```

Thông tin trong catalog cần có người cập nhật và được kiểm tra định kỳ. Một trường `owner_team` đã lỗi thời có thể khiến mọi cảnh báo production đi sai nơi, dù rule và hệ thống gửi thông báo vẫn hoạt động bình thường.

## 5. Gắn ownership với rule và luồng định tuyến cảnh báo

Mỗi cảnh báo cần mang đủ thông tin để hệ thống định tuyến và người nhận hiểu mình đang chịu trách nhiệm cho điều gì. Tên service, môi trường, đội sở hữu và severity nên được gắn dưới dạng nhãn có quy ước thống nhất. Đội vận hành nền tảng có thể duy trì cơ chế route chung, nhưng đội sở hữu dịch vụ phải xác nhận nhãn và chính sách phù hợp với dịch vụ của mình.

Ví dụ một rule cảnh báo có thể mang các nhãn và annotation như sau:

```yaml
labels:
  service: checkout
  team: commerce-platform
  environment: production
  severity: page
annotations:
  summary: "Tỷ lệ checkout thành công giảm dưới mục tiêu"
  impact: "Người dùng có thể không hoàn tất được giao dịch"
  runbook: "<checkout-runbook-reference>"
```

Trong ví dụ, `team` phải khớp với owner trong service catalog và route của hệ thống alerting. `severity: page` chỉ phù hợp nếu điều kiện thể hiện tác động đủ khẩn cấp và có người trực chịu trách nhiệm. `runbook` phải dẫn tới tài liệu còn hiệu lực, nêu bước xác minh, hành động được phép và điều kiện chuyển cấp.

Luồng định tuyến nên có hành vi dự phòng rõ ràng:

1. Cảnh báo được gắn `service`, `team`, `environment` và `severity` theo chuẩn.
2. Bộ định tuyến tra cứu đội sở hữu và lịch trực tương ứng.
3. Cảnh báo khẩn được gửi tới người trực hiện tại; cảnh báo ít khẩn cấp có thể tạo ticket hoặc gửi vào kênh theo dõi của đội.
4. Nếu không có owner, nhãn không hợp lệ hoặc lịch trực không tồn tại, cảnh báo phải đi tới một tuyến fallback có người chịu trách nhiệm sửa metadata hoặc điều phối tạm thời.
5. Nếu không có xác nhận trong thời hạn quy định, escalation policy chuyển cảnh báo tới người hoặc đội cấp tiếp theo.

Grouping giúp gom nhiều cảnh báo thuộc cùng service, cluster hoặc sự cố để người trực xử lý theo một ngữ cảnh. Inhibition có thể giảm cảnh báo phụ khi một cảnh báo gốc đã giải thích tình trạng chung. Chủ sở hữu dịch vụ cần xem xét quy tắc này để chắc chắn cảnh báo của một thành phần không che mất ảnh hưởng độc lập ở thành phần khác. Cơ chế giảm nhiễu không được làm mất trách nhiệm xử lý.

## 6. Phân công trách nhiệm trong vòng đời cảnh báo và sự cố

Trách nhiệm cần rõ từ lúc thiết kế rule đến khi đóng sự cố và cải thiện hệ thống. Bảng sau là một ví dụ phân công; tổ chức có thể điều chỉnh theo quy mô và mô hình trực.

| Công việc | Service owner/team | On-call responder | Platform team | Incident commander |
|---|---|---|---|---|
| Xác định SLI/SLO và tác động người dùng | A/R | C | C | I |
| Tạo ngưỡng và nội dung cảnh báo cho service | A | R | C | I |
| Duy trì hệ thống alerting và tích hợp gửi | C | I | A/R | I |
| Nhận page và đánh giá ban đầu | A | R | C | I |
| Điều tra và khôi phục dịch vụ | A | R | C | C |
| Điều phối sự cố diện rộng | C | R theo phân công | C | A/R |
| Duy trì runbook và lịch trực của service | A/R | C | C | I |
| Rà soát sau sự cố và cải thiện rule | A/R | C | C | C |

Ký hiệu: **A** là người hoặc đội chịu trách nhiệm cuối cùng về kết quả; **R** là bên trực tiếp thực hiện; **C** là bên được tham vấn; **I** là bên cần được thông tin. Với mỗi công việc, nên có một đầu mối A rõ ràng. Có thể có nhiều bên R nếu công việc cần phối hợp, nhưng không nên để mọi bên cùng nghĩ rằng bên khác sẽ chịu trách nhiệm cuối cùng.

### Trách nhiệm của người trực

Khi nhận page, người trực cần:

1. Xác nhận đã nhận cảnh báo theo quy trình và kiểm tra service, environment, severity, thời điểm bắt đầu cùng phạm vi ảnh hưởng.
2. Xem SLI/SLO, dashboard và các cảnh báo liên quan để xác định mức độ tác động tới người dùng.
3. Mở runbook, thực hiện bước điều tra và biện pháp giảm thiểu nằm trong quyền hạn.
4. Gọi dependency owner hoặc chuyên gia phù hợp khi bằng chứng cho thấy vấn đề nằm ngoài phạm vi xử lý của mình.
5. Chuyển cấp khi không thể khôi phục trong thời gian mục tiêu, ảnh hưởng lan rộng hoặc cần quyết định vượt quyền hạn.
6. Ghi lại diễn biến, hành động và trạng thái phục hồi để người tiếp nhận tiếp theo có đủ ngữ cảnh.

Người trực không nên tự ý thực hiện thay đổi có rủi ro cao khi chưa có thẩm quyền hoặc quy trình phê duyệt. Runbook cần nêu rõ thao tác nào được phép thực hiện ngay, thao tác nào cần người phê duyệt và cách hoàn tác.

### Trách nhiệm của incident commander

Với sự cố ảnh hưởng lớn hoặc cần nhiều đội phối hợp, incident commander tập trung vào điều phối: xác lập mức độ sự cố, phân công người điều tra từng nhánh, duy trì kênh liên lạc, ghi nhận quyết định, cập nhật tình hình và bảo đảm có người phụ trách khôi phục cũng như truyền thông. IC không nhất thiết là service owner hoặc người trực ban đầu. Việc tách vai trò điều phối khỏi điều tra kỹ thuật giúp cả hai công việc được thực hiện liên tục.

## 7. Ví dụ: xử lý cảnh báo của dịch vụ checkout

Giả sử dịch vụ checkout có SLO về tỷ lệ giao dịch thành công. Một cảnh báo burn rate kích hoạt trong production và được route tới đội `commerce-platform`.

1. Người trực của `commerce-platform` xác nhận page, mở dashboard SLO và thấy tỷ lệ giao dịch thành công đang giảm ở nhiều vùng.
2. Runbook hướng dẫn kiểm tra trace và log theo trace ID. Dữ liệu cho thấy request chờ lâu tại bước gọi payment provider.
3. Người trực kiểm tra trạng thái dependency và liên hệ đội hỗ trợ payment provider theo thông tin trong catalog. Đội checkout vẫn chịu trách nhiệm giảm ảnh hưởng lên người dùng, ví dụ bật hành vi fallback đã được phê duyệt hoặc tạm dừng luồng không an toàn.
4. Khi ảnh hưởng lan rộng và cần nhiều đội phối hợp, incident commander được chỉ định. IC phân công người kiểm tra checkout, người làm việc với provider và người theo dõi cập nhật tình hình.
5. Sau khi dịch vụ ổn định, service owner tổ chức rà soát. Nhóm kiểm tra ngưỡng burn rate, grouping, inhibition, độ chính xác của route, chất lượng runbook và thời gian phản hồi. Nếu cảnh báo được gửi sai đội hoặc thiếu đầu mối provider, catalog và cấu hình liên quan phải được cập nhật.

Ví dụ này cho thấy dependency owner có trách nhiệm về thành phần của họ, còn service owner chịu trách nhiệm về kết quả end-to-end mà người dùng trải nghiệm. Cả hai cần phối hợp dựa trên bằng chứng và hợp đồng hỗ trợ đã thống nhất.

## 8. Dấu hiệu ownership chưa rõ và cách khắc phục

Các dấu hiệu phổ biến gồm:

- Cảnh báo gửi vào một kênh chung nhưng không có người hoặc đội nhận trách nhiệm.
- Nhiều đội cùng được gắn owner nhưng không có một bên chịu trách nhiệm cuối cùng.
- Lịch trực không khớp với service catalog hoặc không có tuyến dự phòng.
- Runbook ghi tên cá nhân đã chuyển nhóm hoặc liên kết tới tài liệu không còn tồn tại.
- Đội ứng dụng cho rằng đội nền tảng chịu trách nhiệm về mọi cảnh báo, trong khi đội nền tảng chỉ vận hành công cụ.
- Cảnh báo dependency bị chuyển qua lại vì không có ranh giới hỗ trợ hoặc đầu mối escalation.
- Rule được tạo mà không có service label, team label hoặc thông tin môi trường nhất quán.

Khi phát hiện một cảnh báo chưa có owner, hãy xác định tạm thời đội chịu trách nhiệm điều phối, ghi nhận khoảng trống và giao một hành động cụ thể để bổ sung owner chính thức. Không để cảnh báo khẩn bị bỏ qua chỉ vì metadata chưa hoàn chỉnh. Sau đó, kiểm tra lại service catalog, lịch trực, route và fallback bằng một lần kiểm thử thực tế.

## 9. Checklist xác nhận ownership trước khi bật page

Trước khi đưa một rule vào production, hãy xác nhận:

1. Dịch vụ có định danh ổn định và ranh giới được mô tả rõ không?
2. Có một owner team chịu trách nhiệm cuối cùng về độ tin cậy của dịch vụ không?
3. Lịch trực hiện hành và chính sách chuyển cấp có thể tra cứu được không?
4. Rule có nhãn service, team, environment và severity khớp với catalog không?
5. Người nhận có quyền và khả năng thực hiện hành động được runbook hướng dẫn không?
6. Dependency quan trọng có owner và kênh hỗ trợ tương ứng không?
7. Grouping và inhibition có giữ lại các ảnh hưởng độc lập cần được xử lý không?
8. Đã thử cảnh báo bình thường, cảnh báo không có owner và trường hợp không có người xác nhận chưa?

Nếu thiếu owner hoặc đường chuyển cấp, hãy hoàn thiện trách nhiệm và cơ chế fallback trước khi coi luồng cảnh báo là sẵn sàng vận hành. Một rule đúng về mặt truy vấn vẫn chưa đủ nếu không có người nhận và hành động tiếp theo.

## Kết luận

Chủ sở hữu dịch vụ chịu trách nhiệm về độ tin cậy và khả năng vận hành end-to-end trong phạm vi đã xác định. Người trực phản hồi cảnh báo theo ca, đội nền tảng duy trì hạ tầng alerting, dependency owner hỗ trợ thành phần phụ thuộc và incident commander điều phối sự cố lớn. Khi ranh giới, service catalog, lịch trực, escalation policy, runbook và nhãn định tuyến được duy trì đồng bộ, cảnh báo có thể đến đúng người và tạo ra hành động cụ thể. Đây là nền tảng để chiến lược cảnh báo dựa trên sức khỏe dịch vụ, SLO và tác động tới người dùng hoạt động tin cậy.
