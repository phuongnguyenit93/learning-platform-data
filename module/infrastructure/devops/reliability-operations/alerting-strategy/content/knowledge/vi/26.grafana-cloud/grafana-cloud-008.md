# Kết nối cảnh báo từ nhiều công cụ với đầu mối nhận thống nhất

Trong DEVOPS_ALERTING_STRATEGY, cảnh báo có thể xuất phát từ Prometheus, Grafana, hệ thống cloud, công cụ CI/CD, nền tảng cơ sở dữ liệu, hệ thống bảo mật hoặc dịch vụ bên ngoài. Mỗi công cụ thường có cách đặt tên, cấu trúc payload, mức độ nghiêm trọng và cơ chế gửi khác nhau. Nếu từng nguồn tự gửi tới một nhóm người nhận riêng, người trực phải theo dõi nhiều kênh, khó nhận ra các cảnh báo cùng nguyên nhân và dễ bỏ sót khi một nguồn thay đổi cấu hình.

Một đầu mối nhận thống nhất tạo ra hợp đồng chung để tiếp nhận, chuẩn hóa, định tuyến và theo dõi trạng thái cảnh báo. Grafana Cloud có thể đóng vai trò trung tâm quan sát và quản lý cảnh báo trong kiến trúc này, kết hợp với Alertmanager hoặc một lớp Alert Gateway để kết nối những nguồn không dùng cùng giao thức. Mục tiêu là giúp đội trực nhìn thấy một sự cố trong đúng ngữ cảnh, nhận thông báo qua kênh phù hợp và có thể truy ngược về nguồn phát sinh.

## 1. Hiểu kiến trúc đầu mối nhận thống nhất

Đầu mối nhận thống nhất là điểm tiếp nhận có hợp đồng rõ ràng cho nhiều nguồn cảnh báo. Nó chịu trách nhiệm nhận sự kiện, xác thực nguồn gửi, chuẩn hóa trường dữ liệu, gắn định danh ổn định, loại bỏ bản gửi lặp, phân nhóm và chuyển tới nơi xử lý phù hợp.

Một kiến trúc tham khảo:

~~~mermaid
flowchart LR
    A[Prometheus / Alertmanager] --> G[Alert Gateway]
    B[Grafana Cloud alerts] --> G
    C[Cloud provider] --> G
    D[CI/CD và database tools] --> G
    E[Security và SaaS tools] --> G
    G --> N[Chuẩn hóa, xác thực, dedup]
    N --> Q[Routing và correlation]
    Q --> H[Grafana Cloud / incident hub]
    H --> P[On-call / ticket / chat / email]
    H --> V[Dashboard và lịch sử sự cố]
~~~

Alert Gateway trong sơ đồ có thể là một dịch vụ webhook nội bộ, một Alertmanager trung tâm hoặc một integration endpoint được nền tảng quản lý hỗ trợ. Chọn một điểm tiếp nhận phù hợp với khả năng thực tế của tenant Grafana Cloud và các công cụ nguồn. Không giả định mọi contact point của Grafana đều là endpoint nhận webhook từ bên ngoài: contact point trong Grafana Alerting chủ yếu định nghĩa nơi gửi notification đi. Khi nguồn ngoài cần gửi vào, phải dùng ingress/integration được hỗ trợ hoặc một gateway/adapter đứng trước.

### 1.1. Phân biệt các vai trò

| Thành phần | Vai trò chính | Trách nhiệm |
|---|---|---|
| Công cụ nguồn | Phát hiện điều kiện bất thường | Đánh giá metric, log, trace, sự kiện hoặc trạng thái tài nguyên. |
| Alertmanager tại nguồn | Quản lý alert từ Prometheus | Group, deduplicate, inhibit và gửi alert theo route. |
| Alert Gateway / adapter | Tiếp nhận nhiều giao thức | Xác thực, kiểm tra schema, chuẩn hóa, bảo vệ khỏi gửi lặp và chuyển tiếp. |
| Grafana Cloud Alerting | Quản lý rule và notification của Grafana | Đánh giá rule được cấu hình trong Grafana, áp dụng policy và contact point. |
| Incident/on-call hub | Điều phối người xử lý | Tạo hoặc cập nhật incident, xác định đội trực, theo dõi acknowledge và resolve. |
| Contact point | Kênh gửi notification | Chuyển thông báo tới chat, email, paging hoặc webhook đích. |

Một hệ thống có thể gộp một số vai trò, nhưng cần xác định rõ nơi nào là nguồn sự thật về trạng thái alert, nơi nào là nguồn sự thật về incident và nơi nào chịu trách nhiệm giao notification. Nếu không, cùng một alert có thể được acknowledge ở một nơi nhưng vẫn tiếp tục page ở nơi khác.

## 2. Chọn mô hình tích hợp phù hợp

Không phải mọi tổ chức đều cần một gateway tự xây dựng. Chọn mô hình dựa trên số lượng nguồn, khả năng tương thích giao thức, yêu cầu bảo mật và mức kiểm soát cần có.

| Mô hình | Khi phù hợp | Điểm cần cân nhắc |
|---|---|---|
| Grafana Cloud làm trung tâm quản lý alert | Phần lớn rule đã nằm trong Grafana Cloud và các nguồn còn lại có integration được hỗ trợ | Xác minh từng loại nguồn có thể gửi vào bằng cách nào; contact point là hướng gửi ra. |
| Alertmanager trung tâm | Nhiều nguồn Prometheus-compatible có thể gửi alert theo API/định dạng Alertmanager | Quản lý tenant, authentication, HA, retention và giới hạn API. |
| Alert Gateway trước Grafana Cloud hoặc incident hub | Nguồn có webhook/API khác nhau hoặc cần chuẩn hóa schema và chính sách bảo mật | Gateway trở thành thành phần quan trọng cần HA, queue, quan sát và vận hành riêng. |
| Kết nối trực tiếp từng nguồn tới công cụ nhận | Số nguồn ít, integration chính thức ổn định và chính sách routing đơn giản | Dễ phát sinh nhiều cấu hình trùng lặp và khó thống nhất khi số nguồn tăng. |

Trước khi chọn, lập danh sách nguồn cảnh báo và xác nhận giao thức thực tế: Prometheus Alertmanager webhook, webhook JSON riêng, API, email hoặc integration do nhà cung cấp cung cấp. Ghi lại giới hạn payload, xác thực, retry, khả năng gửi trạng thái resolved và cách kiểm tra delivery. Không dùng một endpoint giả định cho mọi dịch vụ.

## 3. Xây hợp đồng cảnh báo chung

Mỗi nguồn có thể có tên trường khác nhau, nhưng gateway cần chuyển chúng về một schema nội bộ ổn định. Hợp đồng nên phân biệt dữ liệu dùng để định danh với dữ liệu chỉ mô tả.

| Trường chuẩn | Ý nghĩa | Quy tắc |
|---|---|---|
| source | Công cụ phát cảnh báo | Giá trị hữu hạn như prometheus, grafana, cloud-monitor, ci. |
| source_instance | Cụm hoặc workspace nguồn | Dùng định danh ổn định, không dùng request ID. |
| alert_name | Tên điều kiện cảnh báo | Chuẩn hóa tên theo danh mục có kiểm soát. |
| status | Trạng thái | Chuẩn hóa về firing hoặc resolved; ánh xạ các trạng thái khác có quy tắc rõ. |
| severity | Mức độ xử lý | Ánh xạ về tập giá trị chung như critical, warning, info. |
| service | Dịch vụ chịu ảnh hưởng | Dùng service catalog hoặc mapping được quản lý. |
| team | Đội sở hữu | Dùng mã đội thống nhất, không suy từ nội dung tự do. |
| environment | Môi trường | Chuẩn hóa production, staging, development hoặc danh mục nội bộ. |
| cluster / region | Phạm vi hạ tầng | Dùng khi có ý nghĩa định tuyến hoặc phân biệt blast radius. |
| fingerprint | Định danh alert ổn định | Giữ từ nguồn đáng tin cậy hoặc tạo từ tập trường ổn định. |
| starts_at / ends_at | Thời điểm bắt đầu/kết thúc | Dùng timestamp có timezone, chuẩn hóa UTC khi lưu. |
| summary / description | Nội dung cho người nhận | Ngắn, mô tả tác động và tín hiệu; không dùng làm khóa dedup. |
| runbook_url | Hướng dẫn xử lý | Liên kết đã kiểm soát và phù hợp quyền truy cập. |
| generator_url | Nơi xem nguồn | Giữ liên kết về dashboard hoặc sự kiện gốc khi có. |
| labels / annotations | Thuộc tính bổ sung | Labels hữu hạn, ổn định; annotations chứa chi tiết thay đổi. |

Một payload chuẩn hóa minh họa:

~~~json
{
  "schema_version": "1",
  "source": "prometheus",
  "source_instance": "prod-monitoring-a",
  "alert_name": "CheckoutHighErrorRate",
  "status": "firing",
  "severity": "critical",
  "fingerprint": "checkout-prod-a-high-error-rate",
  "starts_at": "2026-12-01T10:15:00Z",
  "ends_at": null,
  "labels": {
    "service": "checkout",
    "team": "commerce",
    "environment": "production",
    "cluster": "prod-a",
    "region": "ap-southeast-1"
  },
  "annotations": {
    "summary": "Tỷ lệ lỗi checkout vượt SLO",
    "description": "Tỷ lệ 5xx vượt ngưỡng trong cửa sổ đánh giá.",
    "runbook_url": "https://runbooks.example.invalid/checkout/errors"
  },
  "generator_url": "https://monitoring.example.invalid/graph"
}
~~~

Đây là schema minh họa, không phải payload mặc định của Grafana Cloud. Gateway cần kiểm tra schema version, trường bắt buộc, kiểu dữ liệu và danh mục nhãn trước khi nhận sự kiện. Không đưa token, mật khẩu, dữ liệu cá nhân hoặc nội dung request nhạy cảm vào payload cảnh báo.

### 3.1. Chuẩn hóa severity và trạng thái

Các công cụ thường dùng mức độ khác nhau: P1, SEV1, page, critical, error, warning hoặc info. Tạo bảng ánh xạ có chủ sở hữu và được version hóa.

| Giá trị nguồn | Mức chuẩn | Hành động mặc định |
|---|---|---|
| SEV1, P1, page, critical | critical | Page đội trực, tạo hoặc cập nhật incident. |
| SEV2, P2, high, warning | warning | Ticket hoặc notification theo policy; page nếu SLO và phạm vi yêu cầu. |
| P3, low, info | info | Lưu lịch sử hoặc gửi digest; không page mặc định. |
| resolved, ok, recovered | resolved | Cập nhật trạng thái cùng fingerprint đã mở trước đó. |

Không ánh xạ mọi lỗi HTTP hoặc mọi event mức error thành critical. Severity phải phản ánh mức độ cần phản ứng; priority của incident có thể còn phụ thuộc phạm vi ảnh hưởng, SLO burn, thời gian và số người dùng.

### 3.2. Giữ fingerprint ổn định

Fingerprint hoặc dedup key phải đại diện cho một điều kiện trong một phạm vi ổn định. Có thể dựa trên source, alert_name, service, environment, cluster và region, tùy cấp độ xử lý. Chỉ thêm instance hoặc resource_id khi người trực thực sự cần quản lý từng tài nguyên độc lập.

Không đưa các trường sau vào dedup key: timestamp, giá trị metric hiện tại, request ID, trace ID, nội dung mô tả, URL có query động hoặc ID của lần gửi webhook. Các giá trị này thay đổi theo mỗi lần đánh giá và khiến một sự cố tạo ra nhiều incident.

Nếu nguồn đã cung cấp fingerprint ổn định, giữ nguyên cùng metadata về nguồn để có thể truy ngược. Nếu phải tạo fingerprint mới, version hóa quy tắc và tránh đổi thuật toán giữa lúc incident đang mở. Một thay đổi fingerprint không tương thích có thể làm alert resolved không khớp với alert firing trước đó.

## 4. Kết nối Prometheus và Alertmanager

Prometheus thường gửi alert tới Alertmanager. Alertmanager xử lý grouping, inhibition, silencing và route trước khi gửi notification tới receiver. Nếu cần tập trung nhiều nguồn Prometheus, có thể dùng Alertmanager trung tâm hoặc một gateway nhận webhook từ từng Alertmanager tại nguồn.

Ví dụ receiver webhook gửi các nhóm alert tới gateway nội bộ:

~~~yaml
route:
  receiver: unified-alert-gateway
  group_by:
    - alertname
    - cluster
    - environment
    - service
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

receivers:
  - name: unified-alert-gateway
    webhook_configs:
      - url: https://alerts-gateway.example.invalid/v1/alertmanager
        send_resolved: true
~~~

URL là placeholder cho endpoint do tổ chức vận hành. Trong production, cấu hình TLS và authentication theo khả năng của phiên bản Alertmanager, quản lý secret qua secret store, giới hạn mạng và xác minh chứng thư. send_resolved: true giúp gateway nhận được sự kiện kết thúc để cập nhật trạng thái. Cần thử payload thực tế vì định dạng webhook có cấu trúc riêng, gồm các trường như receiver, status, groupLabels, commonLabels, commonAnnotations, externalURL và danh sách alerts.

Gateway phải xử lý cả alert group chứa nhiều alert. Không giả định một HTTP request tương đương một alert instance. Tách từng alert theo fingerprint, giữ ngữ cảnh group, ánh xạ firing/resolved và đảm bảo việc xử lý một phần thất bại không làm mất toàn bộ nhóm.

Nếu dùng Alertmanager trung tâm, xác định rõ tenant hoặc cluster ownership và tránh để các nguồn khác nhau ghi đè nhãn định danh. Phân quyền gửi alert theo nguồn, không mở API nhận alert ra Internet mà không có xác thực và giới hạn truy cập.

## 5. Kết nối Grafana Cloud và các công cụ khác

Grafana Cloud có thể cung cấp các thành phần quan sát, alerting, notification policy, contact point và các integration theo gói/tính năng của workspace. Cần xác minh khả năng cụ thể đang được bật trong tenant và phiên bản giao diện/API trước khi chọn đường nhận.

Các hướng kết nối thường gặp:

- **Rule do Grafana Cloud quản lý:** metric hoặc log được đưa vào Grafana Cloud; rule được đánh giá trong Grafana Alerting; notification policy chọn contact point để gửi tới đội trực.
- **Prometheus/Alertmanager bên ngoài:** giữ Alertmanager làm nguồn gửi webhook hoặc dùng endpoint tương thích được hỗ trợ; gateway chuẩn hóa và chuyển sự kiện tới nơi điều phối.
- **Cloud provider và dịch vụ SaaS:** dùng integration chính thức nếu có; nếu mỗi nguồn có payload riêng, adapter chuyển chúng về schema chung.
- **CI/CD, database và security tooling:** chỉ phát alert cho điều kiện cần hành động; ánh xạ service, team, environment và severity trước khi gửi vào đầu mối.
- **Webhook từ ứng dụng nội bộ:** dùng endpoint có xác thực, schema version và giới hạn tốc độ; tránh cho ứng dụng tùy ý tạo nhãn hoặc severity không kiểm soát.

Contact point trong Grafana Alerting là cấu hình đích gửi notification, ví dụ email, chat, paging hoặc webhook. Nó thường nằm ở chiều đi từ Grafana tới người nhận. Nếu một công cụ bên ngoài muốn gửi sự kiện vào Grafana Cloud, cần kiểm tra integration/ingress mà Grafana Cloud thực sự cung cấp cho sản phẩm đang dùng; nếu không có ingress phù hợp, dùng Alert Gateway hoặc incident-management integration làm cầu nối. Không dùng URL contact point outbound như một API nhận alert.

### 5.1. Notification policy và contact point

Notification policy quyết định alert được route tới contact point nào dựa trên labels, grouping và cấu trúc policy. Thiết kế policy theo đội sở hữu và mức độ, ví dụ:

| Điều kiện chuẩn hóa | Nhánh policy | Contact point |
|---|---|---|
| severity=critical, team=commerce | Commerce critical | Commerce on-call |
| severity=critical, team=platform | Platform critical | Platform on-call |
| severity=warning, environment=production | Production warning | Ticket/chat theo lịch |
| severity=info | Informational | Digest hoặc lưu trữ |

Giữ nhãn team, service, environment và severity nhất quán giữa các nguồn để policy hoạt động giống nhau. Có fallback route cho alert thiếu nhãn bắt buộc; fallback cần đưa tới nhóm triage chung và tạo tín hiệu chất lượng dữ liệu, thay vì im lặng bỏ alert.

Không tạo một contact point cho từng dịch vụ nếu nhiều dịch vụ dùng chung một đội nhận. Ưu tiên contact point theo đội hoặc kênh trực; notification policy mới là nơi ánh xạ điều kiện sang đích gửi. Điều này giúp thay đổi kênh nhận mà không phải sửa tất cả rule ở nguồn.

## 6. Chống trùng lặp và tương quan sự cố

Một sự cố database có thể tạo cảnh báo đồng thời từ Prometheus, cloud provider, database monitoring và ứng dụng. Đầu mối thống nhất cần phân biệt:

- **Alert deduplication:** cùng một alert được gửi lại do retry hoặc đánh giá lặp; cập nhật cùng bản ghi theo fingerprint.
- **Event correlation:** nhiều alert khác nhau nhưng cùng nguyên nhân được liên kết vào một incident.
- **Notification grouping:** nhiều alert được trình bày trong cùng thông báo để giảm số lần liên hệ.
- **Incident deduplication:** nhiều tín hiệu từ nhiều nguồn được gắn vào một incident đang mở.

Không gộp tất cả alert cùng service thành một incident vô thời hạn. Correlation cần xét thời gian, phạm vi, dependency, root cause và trạng thái incident. Một lỗi độc lập ở một region khác có thể cần incident riêng dù cùng service.

Khi alert chuyển resolved, gateway phải tìm đúng fingerprint/incident đã mở để cập nhật. Nếu không tìm thấy, ghi nhận sự kiện resolve mồ côi để điều tra schema hoặc thứ tự giao nhận. Sự kiện đến trễ không được làm incident đã đóng mở lại ngoài ý muốn; dùng timestamp, sequence/version hoặc trạng thái nguồn để xử lý thứ tự.

## 7. Bảo mật và độ tin cậy của đường truyền

Đầu mối nhận tập trung trở thành một điểm quan trọng của vận hành. Thiết kế cần bảo vệ cả dữ liệu và khả năng giao nhận.

| Rủi ro | Biện pháp kiểm soát |
|---|---|
| Nguồn giả mạo alert | TLS, token hoặc HMAC theo nguồn; xoay secret và thu hồi quyền khi nguồn ngừng hoạt động. |
| Payload sai hoặc quá lớn | Schema validation, giới hạn kích thước, giới hạn số alert trong một group và từ chối dữ liệu không hợp lệ. |
| Lộ thông tin nhạy cảm | Allowlist trường, redaction, không đưa token/user data vào labels hoặc annotations. |
| Gửi lặp khi retry | Idempotency key theo fingerprint và trạng thái; trả response phù hợp khi request đã được xử lý. |
| Gateway hoặc downstream gián đoạn | Queue bền vững, retry có exponential backoff và jitter, dead-letter queue cho payload không xử lý được. |
| Burst làm nghẽn endpoint | Rate limit theo nguồn/tenant, quota, batch hợp lý và backpressure. |
| Một nguồn chiếm tài nguyên nguồn khác | Tenant isolation, quota riêng và theo dõi lỗi theo source. |
| Lặp vòng webhook | Gắn source/origin, kiểm tra hop count và không gửi sự kiện quay lại endpoint đã phát ra nó. |

Không trả HTTP 2xx trước khi sự kiện đã được ghi nhận bền vững nếu gateway không có khả năng khôi phục sau lỗi tiến trình. Nếu xử lý bất đồng bộ, chỉ xác nhận sau khi enqueue thành công; worker phía sau có thể retry và deduplicate. Với payload lỗi, lưu thông tin chẩn đoán đã redaction và đưa vào dead-letter queue để sửa mapping.

## 8. Đo chất lượng tích hợp

Không chỉ đo số alert nhận được. Cần đo toàn bộ đường truyền từ lúc nguồn phát hiện tới lúc người trực nhận được thông báo.

| Chỉ số | Ý nghĩa |
|---|---|
| Ingest success rate theo source | Tỷ lệ request hợp lệ được gateway chấp nhận. |
| Ingest-to-route latency | Thời gian từ khi nhận tới khi định tuyến. |
| Notification delivery latency | Thời gian từ lúc alert firing tới khi kênh nhận xác nhận. |
| Retry và dead-letter count | Nguồn hoặc payload gây lỗi giao nhận. |
| Duplicate rate | Tỷ lệ bản gửi lặp đã được deduplicate. |
| Unknown service/team rate | Chất lượng mapping metadata và service catalog. |
| Missing resolved rate | Số alert firing không có sự kiện kết thúc tương ứng trong thời gian kỳ vọng. |
| Notification failure rate | Lỗi từ contact point hoặc nhà cung cấp đích. |
| Alert-to-incident correlation rate | Khả năng gom tín hiệu liên quan vào incident đúng. |

Tạo cảnh báo cho chính đường truyền: gateway không nhận được request, queue tăng, worker lỗi, endpoint Grafana/incident hub từ chối, contact point thất bại hoặc delivery latency vượt mục tiêu. Dùng một kênh giám sát độc lập cho gateway để khi hệ thống cảnh báo chính gặp sự cố vẫn có thể phát hiện.

## 9. Runbook xử lý khi một nguồn không tới được đầu mối chung

1. **Xác định nguồn và phạm vi.** Ghi lại source, workspace/cluster, alert name, thời gian phát sinh và fingerprint.
2. **Kiểm tra phía nguồn.** Xác nhận rule đang firing, Alertmanager có route đúng receiver, webhook được gửi và không bị silence hoặc inhibition ngoài ý muốn.
3. **Kiểm tra gateway.** Xem authentication, schema validation, HTTP status, request ID, rate limit và log đã redaction.
4. **Kiểm tra hàng đợi và adapter.** Xác nhận request đã enqueue, worker có xử lý, retry còn hoạt động và dead-letter queue có payload bị lỗi.
5. **Kiểm tra đích nhận.** Xác nhận Grafana Cloud integration hoặc incident endpoint đang sẵn sàng; kiểm tra notification policy, contact point, credential và delivery error.
6. **Kiểm tra mapping.** Đối chiếu service, team, environment, severity và trạng thái; alert thiếu nhãn phải đi vào fallback route có chủ đích.
7. **Khôi phục có kiểm soát.** Sửa cấu hình hoặc credential, replay payload từ queue/DLQ theo fingerprint, xác nhận không tạo incident trùng.
8. **Đóng vòng đời.** Gửi hoặc xử lý trạng thái resolved, xác nhận incident cập nhật đúng và ghi lại thời gian gián đoạn đường truyền.

Không replay hàng loạt mà chưa kiểm tra idempotency. Replay có thể tạo nhiều incident nếu fingerprint bị đổi hoặc trạng thái resolved bị mất. Với sự cố kéo dài, thông báo cho đội trực biết nguồn nào bị gián đoạn và dùng kênh dự phòng đã được phê duyệt.

## 10. Kiểm thử end-to-end trước khi mở rộng

Kiểm thử mỗi integration bằng payload thực tế đã redaction và xác nhận kết quả tại cả đầu mối lẫn kênh nhận.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Alert firing từ Prometheus Alertmanager | Gateway xác thực, tách alert group và tạo/cập nhật alert đúng fingerprint. |
| Alert resolved từ cùng nguồn | Đúng alert/incident được resolve; không tạo incident mới. |
| Hai nguồn báo cùng một sự cố | Correlation/dedup theo quy tắc; giữ liên kết về cả hai nguồn. |
| Thiếu team hoặc service | Đi vào fallback triage, đồng thời ghi nhận lỗi mapping. |
| Severity không nằm trong danh mục | Ánh xạ theo quy tắc an toàn hoặc đưa vào quarantine; không tự nâng thành critical. |
| Payload sai schema hoặc quá lớn | Bị từ chối có log an toàn hoặc đưa vào DLQ; nguồn nhận phản hồi có thể xử lý. |
| Gateway timeout sau khi enqueue | Nguồn retry nhưng idempotency ngăn tạo bản ghi trùng. |
| Đích Grafana/incident hub tạm ngừng | Queue giữ sự kiện, retry theo backoff và cảnh báo đường truyền. |
| Notification contact point lỗi | Có delivery failure và fallback theo policy. |
| Webhook loop | Gateway nhận diện origin/hop và chặn vòng lặp. |
| Một nguồn gửi burst lớn | Rate limit/quota bảo vệ các nguồn và tenant khác. |

Một lần kiểm thử được coi là đạt khi xác nhận được bốn điểm: alert đã vào đầu mối, metadata đã được chuẩn hóa, route đã chọn đúng đội và notification/incident có thể được cập nhật tới trạng thái resolved. Chỉ thấy HTTP 200 ở phía nguồn chưa chứng minh người trực đã nhận thông báo.

## 11. Ví dụ: kết nối cảnh báo từ ba công cụ

Một tổ chức có ba nguồn: Prometheus phát hiện tỷ lệ lỗi API, cloud provider phát hiện database CPU cao và CI/CD phát hiện deployment thất bại. Cả ba nguồn đều gửi tới Alert Gateway bằng integration phù hợp. Gateway ánh xạ:

- Prometheus: service=checkout, team=commerce, environment=production, severity=critical.
- Cloud provider: tài nguyên database được ánh xạ về service=checkout, team=commerce, environment=production, severity=warning.
- CI/CD: pipeline deployment được ánh xạ về cùng service và team, nhưng severity theo chính sách deployment.

Grafana Cloud hiển thị các tín hiệu trong dashboard và dùng notification policy/contact point để chuyển cảnh báo đã được chuẩn hóa tới đội commerce. Incident hub có thể tương quan các alert trong cùng khoảng thời gian nếu quan hệ nguyên nhân được xác nhận. Người trực thấy API lỗi, database bão hòa và deployment thất bại trong cùng ngữ cảnh, nhưng vẫn giữ được liên kết tới từng nguồn.

Khi deployment thất bại và được rollback, CI/CD gửi trạng thái resolved cho fingerprint tương ứng. Khi database phục hồi, cảnh báo database được resolve riêng. Alert tỷ lệ lỗi API chỉ đóng khi SLI/SLO của API trở lại vùng mục tiêu. Một sự kiện resolve từ nguồn này không tự động đóng mọi cảnh báo cùng service.

## 12. Checklist thiết kế đầu mối nhận

- [ ] Đã liệt kê tất cả nguồn, giao thức, chủ sở hữu và đường gửi của từng nguồn.
- [ ] Đã chọn rõ nơi tiếp nhận, nơi lưu trạng thái alert và nơi quản lý incident.
- [ ] Đã xác minh ingress/integration thực tế của Grafana Cloud; không dùng nhầm contact point outbound làm API nhận.
- [ ] Có schema chuẩn, version, validation và bảng ánh xạ severity/status.
- [ ] Service, team, environment, cluster và region dùng danh mục ổn định.
- [ ] Fingerprint không phụ thuộc timestamp, giá trị metric hoặc ID của lần gửi.
- [ ] Hỗ trợ firing và resolved, alert group nhiều phần tử và sự kiện đến trễ.
- [ ] Có xác thực theo nguồn, TLS, secret rotation, quota và tenant isolation.
- [ ] Có idempotency, retry, backoff, queue bền vững và dead-letter queue.
- [ ] Notification policy có fallback cho metadata thiếu và route đúng đội.
- [ ] Có giám sát ingest, routing, delivery, duplicate, resolve và lỗi mapping.
- [ ] Đã kiểm thử end-to-end từ nguồn tới người nhận, bao gồm tình huống đích tạm ngừng.

Đầu mối nhận thống nhất chỉ có giá trị khi nó giữ được ngữ cảnh và trạng thái của cảnh báo xuyên suốt các công cụ. Chuẩn hóa schema, định danh ổn định, routing theo ownership và kiểm thử cả firing lẫn resolved giúp Grafana Cloud cùng các hệ thống liên quan trở thành một quy trình vận hành liền mạch, có thể quan sát và truy vết.
