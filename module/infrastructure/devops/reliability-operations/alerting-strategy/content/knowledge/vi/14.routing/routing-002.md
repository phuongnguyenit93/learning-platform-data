# Ánh xạ chủ sở hữu từ danh mục dịch vụ vào kênh nhận

Một cảnh báo chỉ đến đúng người khi hệ thống biết dịch vụ nào đang gặp vấn đề, đội nào chịu trách nhiệm và kênh nào có thể tiếp nhận loại thông báo đó. Nếu thông tin owner được khai báo rời rạc trong từng alert rule, cấu hình dễ lỗi thời khi dịch vụ đổi đội, đổi tên hoặc chuyển môi trường. Danh mục dịch vụ (service catalog) có thể làm nguồn dữ liệu chuẩn cho quan hệ giữa dịch vụ và đội sở hữu; hệ thống cảnh báo dùng thông tin đó để gắn nhãn và định tuyến đến receiver phù hợp.

Trong **DEVOPS_ALERTING_STRATEGY**, định tuyến cần gắn với sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Bài này trình bày cách ánh xạ owner từ service catalog sang nhãn alert, chuyển nhãn đó thành kênh nhận trong Alertmanager hoặc hệ thống paging, xử lý owner thiếu/lỗi thời và kiểm thử toàn bộ đường đi.

## 1. Luồng từ danh mục dịch vụ đến người nhận

Service catalog lưu metadata có tính quản trị về từng dịch vụ. Một bản ghi dịch vụ thường có định danh chuẩn, tên hiển thị, owner team, mức độ quan trọng, môi trường hỗ trợ, liên kết tài liệu và các thông tin vòng đời. Hệ thống cảnh báo sử dụng một phần metadata này để xác định người nhận.

Luồng tổng thể:

~~~mermaid
flowchart TD
    A[Service catalog] --> B[Validate service ownership]
    B --> C[Normalize service and team identifiers]
    C --> D[Publish metadata to deployment/rule labels]
    D --> E[Alert rule evaluates service signals]
    E --> F[Alert labels: service, team, severity, environment]
    F --> G[Alertmanager route tree]
    G --> H[Static receiver for owning team]
    H --> I[Paging or ticket platform]
    I --> J[On-call schedule and escalation]
    J --> K[Person acknowledges and acts]
    B --> L[Ownership validation alert]
    G --> M[Fallback triage receiver]
~~~

Các thành phần có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm |
|---|---|
| Service catalog | Xác định service ID chuẩn, owner team và trạng thái vòng đời dịch vụ |
| Metadata validation | Kiểm tra service có owner hợp lệ, team có tồn tại và dữ liệu có đúng quy ước |
| Deployment/instrumentation | Đưa service identity và metadata cần thiết vào metrics hoặc alert labels |
| Alert rule | Phát hiện triệu chứng, gắn severity và giữ nhãn định tuyến |
| Alertmanager | Match nhãn với route, gom nhóm và gửi đến receiver |
| Receiver | Chuyển thông báo sang pager, ticket, chat hoặc hệ thống tiếp nhận |
| Paging/on-call platform | Chọn người đang trực, xác nhận, chuyển cấp và quản lý lịch |
| Fallback triage | Tiếp nhận alert thiếu owner hoặc không khớp route để không bị bỏ rơi |

Service catalog là nguồn chuẩn của ownership; Alertmanager là nơi thực thi chính sách gửi thông báo. Không nên kỳ vọng Alertmanager tự truy vấn danh mục dịch vụ và tự tạo receiver động từ một giá trị nhãn. Trong cấu hình route tiêu chuẩn, receiver được khai báo tĩnh. Có thể sinh cấu hình route từ catalog hoặc chuyển alert qua một dispatcher chuyên trách nếu số lượng đội thay đổi thường xuyên.

## 2. Xác định dữ liệu ownership trong service catalog

Trước khi ánh xạ, cần thống nhất trường nào là nguồn chuẩn và cách biểu diễn. Ví dụ một bản ghi rút gọn:

~~~yaml
service_id: checkout-api
display_name: Checkout API
lifecycle: production
owner_team: commerce-platform
support_tier: 24x7
criticality: critical
runbook_url: https://runbooks.example/checkout
service_dashboard: https://monitoring.example/d/checkout
~~~

Đây là cấu trúc minh họa. Tên trường và giá trị thực tế cần theo schema catalog của tổ chức. Các trường quan trọng cho định tuyến:

- **service_id:** định danh ổn định, duy nhất của dịch vụ; nên trùng với nhãn service dùng trong telemetry.
- **owner_team:** mã đội sở hữu chuẩn, ví dụ commerce-platform; không dùng tên người trực hoặc email cá nhân.
- **lifecycle:** cho biết dịch vụ đang active, deprecated, retired hoặc ở trạng thái khác.
- **support_tier:** mô tả phạm vi hỗ trợ, ví dụ 24x7 hoặc business-hours; không thay thế severity.
- **criticality:** mức quan trọng của dịch vụ để hỗ trợ chính sách phản hồi; cần tách khỏi mức độ của từng sự cố.
- **runbook_url:** hướng dẫn xử lý do owner duy trì.
- **service_dashboard:** nơi người trực xem tình trạng dịch vụ.

Không phải mọi trường catalog đều cần trở thành alert label. Chỉ đưa vào nhãn những thông tin cần cho identity, routing, grouping hoặc phân tích. Liên kết dashboard/runbook thường phù hợp với annotation hoặc metadata hiển thị; support tier và criticality có thể được dùng khi tạo rule hoặc quyết định policy mà không nhất thiết phải gắn vào mọi alert.

### Phân biệt owner, support tier và severity

Ba trường này trả lời ba câu hỏi khác nhau:

| Trường | Câu hỏi | Ví dụ |
|---|---|---|
| Owner team | Đội nào chịu trách nhiệm dịch vụ? | commerce-platform |
| Support tier | Dịch vụ được hỗ trợ theo lịch nào? | 24x7 |
| Severity | Sự cố hiện tại nghiêm trọng đến đâu? | page, ticket, info |

Một dịch vụ critical không có nghĩa mọi alert của nó đều là page. Một dịch vụ chỉ có hỗ trợ giờ hành chính vẫn có thể cần cơ chế page khẩn cấp nếu SLO hoặc tác động người dùng đạt tiêu chí. Catalog cung cấp bối cảnh và owner; alert rule đánh giá triệu chứng và severity; lịch on-call xác định người có thể nhận page tại thời điểm đó.

## 3. Chuẩn hóa định danh service và team

Định tuyến phụ thuộc vào việc các thành phần dùng cùng một mã. Nếu catalog ghi commerce-platform, metrics ghi commerce_platform, còn Alertmanager route match commerce-team, alert có thể không khớp receiver dự kiến.

Nên xây dựng quy ước:

| Định danh | Quy tắc | Ví dụ |
|---|---|---|
| Service ID | Chữ thường, ổn định, duy nhất, không phụ thuộc tên hiển thị | checkout-api |
| Team slug | Mã đội ổn định, không chứa tên cá nhân | commerce-platform |
| Environment | Tập giá trị thống nhất | production, staging |
| Severity | Tập giá trị được chính sách công nhận | page, ticket, info |
| Region/cluster | Theo danh mục hạ tầng | ap-southeast-1, prod-blue |

Không dùng tên hiển thị làm khóa nếu tên đó có thể đổi hoặc có nhiều cách viết. Khi một đội đổi tên, có thể giữ team slug ổn định hoặc duy trì alias trong giai đoạn chuyển tiếp để route cũ không bị đứt.

### Kiểm tra tính toàn vẹn metadata

Trước khi phát hành metadata cho alerting, nên xác nhận:

- Service ID tồn tại trong catalog và đang ở trạng thái được giám sát.
- Owner team có trong danh mục đội và có receiver tương ứng.
- Team slug đúng chính tả và đúng kiểu chữ.
- Mỗi service có một owner chính hoặc có quy tắc owner chính/phụ rõ ràng.
- Runbook và dashboard URL có thể truy cập bởi người trực.
- Dịch vụ retired không tiếp tục tạo page thông thường nếu đã ngừng giám sát theo kế hoạch.
- Thay đổi owner được ghi nhận và có thời điểm hiệu lực.

Không tự suy owner từ tên repository, namespace hoặc người commit gần nhất. Nếu catalog thiếu owner, cần đưa vào quy trình xử lý metadata thiếu thay vì phỏng đoán.

## 4. Đưa owner team vào alert labels

Một alert cần có nhãn service và team để Alertmanager có thể định tuyến. Nhãn team nên được tạo từ metadata đã xác thực của service catalog, thông qua cấu hình triển khai, recording rule hoặc quy trình sinh alert rule.

Ví dụ alert rule sau dùng nhãn team đã được đồng bộ từ ownership metadata:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRate
        expr: |
          (
            sum by (service, environment, region) (
              rate(http_requests_total{
                service="checkout-api",
                code=~"5..",
                environment="production"
              }[5m])
            )
            /
            sum by (service, environment, region) (
              rate(http_requests_total{
                service="checkout-api",
                environment="production"
              }[5m])
            )
          ) > 0.05
        for: 5m
        labels:
          service: checkout-api
          team: commerce-platform
          severity: page
        annotations:
          summary: "Tỷ lệ lỗi cao trên {{ $labels.service }}"
          description: "Tỷ lệ lỗi 5xx vượt 5% tại {{ $labels.region }}."
          runbook_url: "https://runbooks.example/checkout"
~~~

Trong ví dụ, service và team là các giá trị đã được xác nhận từ metadata. Khi owner thay đổi, quy trình đồng bộ cần cập nhật nhãn hoặc cấu hình rule có liên quan. Không nên để từng kỹ sư tự điền team tùy ý trong nhiều rule vì sẽ tạo ra các biến thể khó kiểm soát.

Có thể dùng recording rule hoặc pipeline cấu hình để chuẩn hóa nhãn trước khi alert rule chạy. Dù chọn cách nào, cần kiểm tra rằng:

- Nhãn service trong metric khớp service ID của catalog.
- Nhãn team là owner hiện hành, không phải owner cũ.
- Nhãn severity được đặt theo logic alert, không lấy trực tiếp từ criticality một cách máy móc.
- Nhãn environment/region phản ánh đúng phạm vi.
- Không có nhãn động như request ID hoặc user ID làm thay đổi identity.

## 5. Ánh xạ team label sang receiver

Trong Alertmanager, route match các nhãn của alert và chọn receiver được khai báo trong cấu hình. Receiver đại diện cho một đích tích hợp, chẳng hạn paging service, ticket queue hoặc webhook nội bộ.

Ví dụ cấu hình route:

~~~yaml
route:
  receiver: platform-triage
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="commerce-platform"
        - severity="page"
      receiver: commerce-platform-oncall

    - matchers:
        - team="commerce-platform"
        - severity="ticket"
      receiver: commerce-platform-ticket

    - matchers:
        - team="catalog-platform"
        - severity="page"
      receiver: catalog-platform-oncall

    - matchers:
        - team="catalog-platform"
        - severity="ticket"
      receiver: catalog-platform-ticket

    - matchers:
        - severity="page"
      receiver: central-critical-triage

    - matchers:
        - severity="ticket"
      receiver: central-ticket-triage
~~~

Các receiver như commerce-platform-oncall và commerce-platform-ticket phải được khai báo trong phần receivers của cấu hình Alertmanager. Ví dụ này minh họa cách ánh xạ team và severity; endpoint thực tế được quản lý riêng.

Các route cụ thể theo team được đặt trước route fallback theo severity. Với hành vi route mặc định không tiếp tục qua các sibling route sau khi đã match, alert đã match receiver theo team sẽ không đi tiếp vào fallback chung. Cần kiểm tra thứ tự route và tùy chọn continue nếu cấu hình thực tế cần một alert được gửi đến nhiều receiver.

### Receiver là cấu hình tĩnh

Không nên giả định có thể viết receiver như một biểu thức nội suy trực tiếp từ nhãn, chẳng hạn receiver: "{{ $labels.team }}-oncall". Cấu hình Alertmanager tiêu chuẩn cần receiver có tên cụ thể đã khai báo.

Khi có nhiều đội, có hai hướng:

1. **Sinh route/receiver configuration:** một pipeline đọc catalog đã được phê duyệt, tạo cấu hình Alertmanager với các route và receiver tĩnh, kiểm tra cú pháp rồi triển khai.
2. **Dùng dispatcher trung gian:** tất cả alert đi tới một webhook/receiver chung; dispatcher đọc team label, tra bảng ánh xạ đã kiểm soát và chuyển tiếp tới hệ thống tương ứng.

Với hướng dispatcher, cần có fallback, xác thực request, kiểm soát quyền, retry, idempotency và quan sát lỗi giao nhận. Không để một giá trị nhãn tùy ý trở thành URL hoặc endpoint có thể gọi tự do.

## 6. Giữ endpoint và thông tin nhạy cảm ngoài service catalog

Service catalog nên lưu owner và metadata vận hành, không nhất thiết lưu token hoặc webhook secret của từng kênh. Endpoint bí mật và credential cần được quản lý trong secret manager hoặc hệ thống cấu hình có quyền truy cập phù hợp.

Một ranh giới trách nhiệm có thể là:

| Dữ liệu | Nơi quản lý phù hợp |
|---|---|
| service ID, owner team, criticality, support tier | Service catalog |
| Team slug đến receiver name | Cấu hình routing hoặc bảng ánh xạ được quản lý |
| Pager integration key, webhook token, API secret | Secret manager hoặc cấu hình bảo mật |
| Lịch primary/secondary on-call | Paging/on-call platform |
| Runbook và dashboard | Hệ thống tài liệu/observability có phân quyền |
| Severity và điều kiện firing | Alert rule/policy |

Không đưa email cá nhân, số điện thoại hoặc token vào alert labels. Các thông tin này có thể bị sao chép vào log, notification, dashboard hoặc API. Alert chỉ cần team slug; paging platform chịu trách nhiệm tìm người đang trực từ lịch.

## 7. Xử lý owner thiếu, không hợp lệ hoặc lỗi thời

Một trong những lỗi nguy hiểm nhất là alert không có owner hoặc có team label không khớp route. Nếu không có fallback, thông báo có thể rơi vào receiver mặc định không được theo dõi hoặc không đến ai.

Các trường hợp cần xử lý:

| Trường hợp | Nguyên nhân có thể | Hành vi mong đợi |
|---|---|---|
| Thiếu nhãn team | Rule chưa đồng bộ metadata hoặc metric thiếu service | Chuyển tới central triage và tạo tín hiệu chất lượng metadata |
| Team slug không tồn tại | Catalog và routing config lệch phiên bản | Fallback theo severity, đồng thời báo lỗi mapping |
| Owner đã nghỉ hoặc team retired | Catalog chưa cập nhật vòng đời | Không route vào receiver cũ; chuyển owner quản trị/fallback |
| Service mới chưa có catalog record | Onboarding chưa hoàn tất | Chưa cho phép phát hành page production hoặc dùng owner tạm đã phê duyệt |
| Có nhiều owner nhưng không rõ primary | Trách nhiệm chồng lấn | Yêu cầu chỉ định owner chính và quy tắc phối hợp |
| Route hoặc receiver bị lỗi | Cấu hình sai, secret hết hạn, endpoint gián đoạn | Phát hiện delivery failure và có fallback/escalation |

Cấu hình root receiver nên là một đích triage có người chịu trách nhiệm theo dõi, không phải một địa chỉ bỏ trống. Ví dụ trên dùng platform-triage làm receiver mặc định. Alert page không khớp route team cụ thể vẫn có thể được chuyển đến central-critical-triage; alert ticket không khớp được chuyển đến central-ticket-triage.

Fallback cần được kiểm tra định kỳ. Nếu chính receiver fallback bị lỗi, phải có cơ chế giám sát riêng cho notification delivery và một kênh dự phòng độc lập.

## 8. Ánh xạ theo severity và support tier

Owner team quyết định đội sở hữu; severity quyết định mức phản hồi; support tier cung cấp thông tin về lịch hỗ trợ. Ba yếu tố có thể kết hợp để xác định receiver và chính sách.

Ví dụ:

| Owner team | Severity | Support tier | Receiver/policy |
|---|---|---|---|
| commerce-platform | page | 24x7 | commerce-platform-oncall |
| commerce-platform | ticket | 24x7 | commerce-platform-ticket |
| analytics-platform | page | business-hours | central-critical-triage hoặc cơ chế exception đã phê duyệt |
| analytics-platform | ticket | business-hours | analytics-platform-ticket |
| owner missing | page | bất kỳ | central-critical-triage |
| owner missing | ticket | bất kỳ | central-ticket-triage |

Support tier không được dùng để tự động hạ severity. Nếu dịch vụ business-hours có một sự cố gây tác động nghiêm trọng ngoài giờ, chính sách cần chỉ rõ ngoại lệ: ai được gọi, thời gian phản hồi và cách kích hoạt. Nếu không có người trực cho dịch vụ đó, tổ chức phải chấp nhận và ghi nhận rủi ro hoặc thiết kế một cơ chế hỗ trợ thay thế.

Có thể lưu support tier trong catalog rồi dùng pipeline chính sách để sinh route hoặc cấu hình paging schedule. Không nên cố gắng biểu diễn toàn bộ lịch trực phức tạp bằng nhiều route matcher rời rạc nếu paging platform đã có lịch và escalation chuyên dụng.

## 9. Xử lý thay đổi owner và vòng đời dịch vụ

Ownership thay đổi khi đội tái tổ chức, dịch vụ chuyển nhóm, được tách/ghép hoặc ngừng hoạt động. Thay đổi này cần đi qua quy trình có thể truy nguyên.

Một quy trình an toàn:

1. Owner hiện tại và owner mới xác nhận thời điểm chuyển giao.
2. Cập nhật owner_team trong service catalog.
3. Kiểm tra team slug mới có trong danh mục đội và có receiver.
4. Sinh hoặc cập nhật route configuration/bảng ánh xạ.
5. Kiểm tra cấu hình mới bằng validator.
6. Triển khai cấu hình routing theo quy trình có kiểm soát.
7. Phát alert thử với service/team mới và xác nhận đúng receiver.
8. Theo dõi alert thực tế sau chuyển đổi.
9. Chỉ ngừng receiver hoặc alias cũ sau khi không còn alert hợp lệ sử dụng nó.

Trong giai đoạn chuyển tiếp, có thể giữ alias team cũ hoặc gửi song song tới owner mới và đội chuyển giao nếu chính sách yêu cầu. Nếu dùng continue hoặc nhiều receiver, phải tránh gửi lặp ngoài ý muốn. Thay đổi team label cũng có thể làm thay đổi alert identity; cần dự đoán trạng thái resolve/firing và tác động đến deduplication.

Với service retired, catalog cần đánh dấu vòng đời rõ ràng. Alert từ dịch vụ đã ngừng có thể được xử lý theo chính sách archive hoặc triage, nhưng không nên xóa route trước khi chắc chắn không còn alert hoặc dependency cần theo dõi.

## 10. Grouping và routing theo owner

Grouping nên gom các alert mà cùng đội có thể xử lý như một vấn đề. Các nhãn như service, environment, region và team thường có ý nghĩa khi xác định phạm vi notification group.

Ví dụ:

~~~yaml
route:
  receiver: platform-triage
  group_by: [alertname, service, environment, region, team]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Không nên group chỉ theo team nếu điều đó làm trộn nhiều service và nhiều incident không liên quan trong cùng một thông báo. Ngược lại, thêm pod hoặc request ID vào group_by có thể tạo quá nhiều nhóm nhỏ. Hãy chọn group key theo đơn vị hành động: đội có thể xử lý cùng nhau, nhưng vẫn cần phân biệt service/region nếu hành động khác nhau.

Routing và grouping có vai trò khác nhau:

- Routing chọn receiver.
- Grouping quyết định alert nào cùng xuất hiện trong một notification.
- Deduplication hạn chế gửi lặp cùng trạng thái/nhóm.
- Inhibition chặn notification thứ cấp khi alert nguồn cùng phạm vi đang firing.

Không dùng grouping để sửa lỗi owner. Nếu alert của hai team bị gom vào cùng một group nhưng cần receiver khác nhau, phải sửa route hoặc nhãn ownership.

## 11. Kiểm soát chất lượng của ánh xạ ownership

Ánh xạ service-to-team-to-receiver nên được kiểm tra tự động. Một số kiểm tra có thể chạy trong pipeline cấu hình hoặc quy trình onboarding:

- Mọi service production có owner team hợp lệ.
- Mọi team slug đang hoạt động có receiver tương ứng cho các severity được hỗ trợ.
- Mọi route tham chiếu tới receiver đã khai báo.
- Không có hai bản ghi service dùng cùng service ID.
- Không có route team đã retired nhưng vẫn được sinh mới.
- Receiver có credential hợp lệ và được giám sát.
- Root fallback có người chịu trách nhiệm và có lịch rà soát.
- Runbook/dashboard của service có thể truy cập bởi đội nhận alert.

Có thể theo dõi các chỉ số vận hành:

| Chỉ số | Ý nghĩa |
|---|---|
| Unowned alert count | Số alert thiếu owner hoặc có team không hợp lệ |
| Fallback route rate | Tỷ lệ alert đi vào central triage thay vì route owner |
| Delivery success rate | Tỷ lệ receiver chấp nhận thông báo |
| Notification delivery latency | Thời gian từ lúc Alertmanager gửi đến lúc receiver nhận |
| Acknowledgement time | Thời gian từ page đến khi người trực xác nhận |
| Stale ownership count | Số service có owner hoặc receiver mapping chưa được xác minh trong kỳ |
| Route configuration age | Tuổi cấu hình route kể từ lần đồng bộ catalog gần nhất |

Fallback route rate tăng đột ngột có thể báo hiệu catalog sync lỗi, nhãn team bị mất hoặc route config chưa được triển khai. Unowned alert không nên chỉ được thống kê; cần có owner xử lý và SLA để bổ sung metadata.

## 12. Runbook khi alert đến sai đội hoặc không có người nhận

Khi phát hiện alert đi sai receiver, người trực hoặc đội triage nên:

1. Xác nhận alertname, service, environment, region, team và severity trong payload.
2. Tra service ID trong catalog để xác định owner hiện hành.
3. So sánh team label của alert với owner_team trong catalog.
4. Kiểm tra route matcher có khớp team/severity/environment hay không.
5. Kiểm tra receiver có được khai báo, credential còn hiệu lực và endpoint có nhận request không.
6. Xác định alert đã vào fallback hay bị lỗi giao nhận.
7. Chuyển incident đến owner đúng qua quy trình có kiểm soát; ghi lại lý do route sai.
8. Cập nhật catalog hoặc routing config qua quy trình thay đổi, không sửa nhãn tùy tiện trên một alert đang chạy.
9. Gửi alert thử nghiệm để xác nhận mapping sau khi sửa.
10. Theo dõi delivery, acknowledge và escalation để chắc chắn người nhận mới đã tiếp nhận.

Nếu alert page không có người nhận, phải dùng fallback critical triage theo chính sách và mở việc khắc phục metadata/routing. Không nên chờ đến khi có sự cố tiếp theo mới sửa route.

## 13. Kịch bản kiểm thử ánh xạ từ catalog đến receiver

Kiểm thử phải xác nhận cả đường đi thành công và trường hợp lỗi metadata.

| Kịch bản | Kết quả mong đợi | Bằng chứng cần có |
|---|---|---|
| Service có owner team hợp lệ, severity page | Đến receiver on-call của team | Alert payload, route match và receiver delivery |
| Service có owner team hợp lệ, severity ticket | Đến ticket queue của team | Ticket ID hoặc xác nhận receiver |
| Service không có team label, severity page | Đến central critical triage | Fallback notification được nhận |
| Team slug không tồn tại | Fallback theo severity và tạo lỗi mapping | Log validator và notification |
| Owner team đổi | Alert mới đến receiver của owner mới | Catalog change, route version và test alert |
| Receiver endpoint lỗi | Delivery failure được phát hiện và chuyển fallback/escalation | Log lỗi và sự kiện fallback |
| Service retired | Không tạo page thông thường ngoài chính sách vòng đời | Trạng thái catalog và kết quả test |
| Team có nhiều dịch vụ | Alert được group theo service/region phù hợp | Notification group và danh sách alert thành viên |
| Route matcher chồng lấn | Receiver đúng theo thứ tự/continue đã thiết kế | Route test và payload thực nhận |
| Fallback receiver lỗi | Có tín hiệu giám sát đường fallback và kênh dự phòng | Delivery monitor hoặc diễn tập |
| Runbook URL sai | Kiểm tra metadata phát hiện link không hợp lệ | Kết quả link check và cảnh báo chất lượng catalog |

Nên kiểm tra cấu hình Alertmanager trước khi triển khai, ví dụ bằng công cụ amtool phù hợp với phiên bản đang dùng. Sau đó gửi alert test qua đường nhận thật hoặc receiver thử nghiệm. Một route match đúng trong file cấu hình chưa chứng minh endpoint, credential, lịch on-call và cơ chế acknowledge đều hoạt động.

## 14. Checklist trước khi đưa ánh xạ ownership vào vận hành

- [ ] Service catalog là nguồn chuẩn cho service ID và owner team.
- [ ] Service ID, team slug, environment và severity được chuẩn hóa.
- [ ] Mọi service production có owner hợp lệ hoặc được đưa vào quy trình fallback.
- [ ] Team label được đồng bộ từ metadata đã xác thực.
- [ ] Alert rule không tự đặt owner tùy ý hoặc ghi đè metadata quan trọng.
- [ ] Route matcher ánh xạ team và severity tới receiver đã khai báo.
- [ ] Receiver endpoint và credential được quản lý an toàn.
- [ ] Lịch on-call, acknowledge và escalation do hệ thống hỗ trợ phù hợp quản lý.
- [ ] Root receiver và fallback critical/ticket có người theo dõi.
- [ ] Owner thiếu, team không tồn tại và receiver lỗi đều có hành vi dự phòng.
- [ ] Quy trình đổi owner, rename team và retire service đã được xác định.
- [ ] Grouping giữ service/region/team cần thiết mà không tạo quá nhiều nhóm nhỏ.
- [ ] Đã kiểm thử page, ticket, fallback, delivery failure và chuyển owner.
- [ ] Có chỉ số theo dõi unowned alert, fallback rate và delivery success.

Ánh xạ ownership đáng tin cậy bắt đầu từ danh mục dịch vụ chính xác, đưa owner team vào alert labels một cách nhất quán và chuyển nhãn đó qua các route có receiver đã được kiểm soát. Khi có fallback cho metadata thiếu, lịch on-call rõ ràng và kiểm thử từ service catalog đến người nhận, cảnh báo sẽ đến đúng đội ngay cả khi tổ chức hoặc dịch vụ thay đổi.
