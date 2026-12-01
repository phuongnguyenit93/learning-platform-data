# Xây dựng định tuyến, chuyển cấp và kênh dự phòng

**Loại tài liệu:** Bài thực hành  
**Module:** DEVOPS_ALERTING_STRATEGY  
**Phạm vi học tập:** Thiết kế cảnh báo vận hành có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Bài thực hành tập trung vào cách đưa cảnh báo đến đúng đội trực, chuyển cấp khi chưa có người xác nhận và duy trì khả năng thông báo khi kênh chính gặp sự cố.

## 1. Mục tiêu và kết quả cần đạt

Trong bài lab này, bạn sẽ thiết kế và kiểm thử đường đi của một cảnh báo quan trọng từ hệ thống giám sát đến người chịu trách nhiệm xử lý. Sau khi hoàn thành, bạn có thể:

- Xác định nhãn và thông tin sở hữu cần có để định tuyến cảnh báo theo dịch vụ, môi trường, đội phụ trách và mức độ nghiêm trọng.
- Viết cây route có thứ tự ưu tiên rõ ràng, có tuyến mặc định cho cảnh báo thiếu hoặc sai metadata.
- Phân biệt gửi thông báo, nhận thông báo, xác nhận của con người và giải quyết sự cố.
- Thiết kế chính sách chuyển cấp theo thời gian khi người trực chính chưa xác nhận.
- Xây dựng kênh dự phòng có miền lỗi độc lập và xác định cách phát hiện đường gửi chính bị hỏng.
- Kiểm thử cả trường hợp định tuyến đúng, định tuyến sai, không có người xác nhận, nhà cung cấp không khả dụng và hệ thống quản lý cảnh báo ngừng hoạt động.
- Đo lường khả năng gửi và xác nhận cảnh báo để cải thiện chính sách trực.

**Sản phẩm cuối bài:** một hợp đồng nhãn cảnh báo, bảng định tuyến, cấu hình Alertmanager mẫu, chính sách chuyển cấp, thiết kế kênh dự phòng, ma trận kiểm thử và runbook xử lý.

## 2. Bối cảnh thực hành

Một nền tảng thương mại điện tử có dịch vụ checkout. Khi tỷ lệ yêu cầu lỗi tăng cao, khách hàng không thể hoàn tất thanh toán và SLO khả dụng của checkout bắt đầu bị tiêu hao nhanh. Đội Payments chịu trách nhiệm dịch vụ này; đội Platform quản lý hạ tầng giám sát và đường gửi thông báo.

Nhóm vận hành cần bảo đảm các hành vi sau:

1. Cảnh báo critical của checkout phải đến người trực Payments.
2. Nếu người trực chính không xác nhận trong 5 phút, hệ thống chuyển đến người trực dự phòng.
3. Nếu vẫn chưa có xác nhận sau 10 phút kể từ lần gửi đầu, người điều phối sự cố được thông báo.
4. Cảnh báo warning được đưa vào kênh làm việc của đội để theo dõi, không đánh thức người trực ngoài giờ.
5. Nếu cổng gửi thông báo chính không khả dụng, một đường độc lập phải báo cho đội vận hành qua kênh dự phòng.
6. Nếu Alertmanager ngừng hoạt động hoàn toàn, bộ giám sát độc lập vẫn phải có khả năng phát tín hiệu qua đường ngoài Alertmanager.

Các mốc 5 và 10 phút là giả định của bài lab. Trong môi trường thật, hãy chọn chúng theo mức độ ảnh hưởng, mục tiêu thời gian phản hồi, thời gian khắc phục và chính sách trực đã được thống nhất.

## 3. Phân biệt định tuyến, chuyển cấp và dự phòng

Ba cơ chế này giải quyết ba câu hỏi khác nhau:

| Cơ chế | Câu hỏi | Ví dụ |
|---|---|---|
| Định tuyến (routing) | Cảnh báo thuộc trách nhiệm của ai và đi đến đâu? | Critical của checkout đến đội Payments |
| Chuyển cấp (escalation) | Ai cần được gọi tiếp theo khi chưa có người xác nhận? | Sau 5 phút chưa acknowledge, gọi người trực thứ hai |
| Kênh dự phòng (fallback) | Gửi bằng cách nào khi đường gửi chính bị lỗi? | Cổng push lỗi thì chuyển sang nhà cung cấp SMS/voice độc lập |

Một thông báo được máy chủ nhà cung cấp chấp nhận không đồng nghĩa con người đã nhìn thấy hoặc xác nhận nó. Tương tự, việc chuyển đến người trực dự phòng vì người trực chính chưa phản hồi là chuyển cấp; việc đổi sang SMS vì nhà cung cấp push bị lỗi là dự phòng đường truyền. Hai tình huống cần bộ đếm thời gian, điều kiện kích hoạt và nhật ký riêng.

Trong bài lab, sử dụng các trạng thái sau để tránh nhập nhằng:

- **Firing:** điều kiện cảnh báo đang đúng.
- **Routed:** bộ định tuyến đã chọn receiver theo nhãn.
- **Dispatched:** hệ thống đã gửi yêu cầu đến cổng thông báo.
- **Provider accepted:** nhà cung cấp xác nhận đã nhận yêu cầu.
- **Delivered:** có bằng chứng thông báo đến thiết bị hoặc đích nhận, nếu nhà cung cấp hỗ trợ receipt.
- **Acknowledged:** một người trực xác nhận sẽ tiếp nhận sự cố.
- **Resolved:** điều kiện cảnh báo đã hết và người xử lý xác nhận sự cố đã được giải quyết.

Không tự động coi HTTP 2xx là Delivered hoặc Acknowledged. Nếu nhà cung cấp chỉ trả về trạng thái accepted, hãy ghi đúng trạng thái đó và tiếp tục theo dõi acknowledgement ở hệ thống trực.

## 4. Chuẩn hóa nhãn và thông tin sở hữu

Định tuyến chỉ đáng tin cậy khi các rule phát ra nhãn nhất quán. Với bài lab, dùng hợp đồng tối thiểu sau:

| Nhãn | Ví dụ | Mục đích |
|---|---|---|
| alertname | CheckoutHighErrorRate | Định danh loại cảnh báo |
| team | payments | Đội chịu trách nhiệm chính |
| service | checkout | Dịch vụ bị ảnh hưởng |
| environment | production | Phân biệt môi trường |
| severity | critical, warning, info | Quyết định mức phản hồi |
| cluster | prod-ap-southeast-1 | Giới hạn phạm vi triển khai |
| slo | checkout-availability | Liên kết cảnh báo với mục tiêu dịch vụ |

Các nhãn dùng cho định tuyến phải có tập giá trị được kiểm soát. Không dùng tên người trực, số điện thoại, mã request hoặc ID người dùng làm nhãn định tuyến. Các giá trị thay đổi liên tục làm tăng cardinality và khiến việc quản trị route khó kiểm soát.

Thông tin giải thích và thao tác nên đặt trong annotations:

- **summary:** một câu mô tả triệu chứng và tác động.
- **description:** điều kiện kích hoạt, phạm vi và tín hiệu cần kiểm tra.
- **runbook_url:** đường dẫn đến quy trình xử lý.
- **dashboard_url:** dashboard có thể xác minh tình trạng.
- **slo:** có thể lặp lại trong annotation nếu hệ thống tiêu thụ cần hiển thị.

Một cảnh báo production có mức critical nhưng thiếu team vẫn phải có nơi nhận. Hãy thiết kế tuyến mặc định cho critical để cảnh báo không bị bỏ rơi; đồng thời ghi nhận lỗi metadata để đội sở hữu sửa rule. Tuyến mặc định là biện pháp bảo vệ, không phải lý do để chấp nhận cảnh báo thiếu owner lâu dài.

### Ví dụ rule tạo cảnh báo

Đoạn dưới đây minh họa một rule Prometheus cho tỷ lệ lỗi checkout. Tên metric và label phải được điều chỉnh theo telemetry thực tế của dịch vụ.

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRate
        expr: |
          sum(rate(checkout_requests_total{status=~"5.."}[5m]))
          /
          clamp_min(sum(rate(checkout_requests_total[5m])), 0.001)
          > 0.05
        for: 5m
        labels:
          team: payments
          service: checkout
          environment: production
          severity: critical
          slo: checkout-availability
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt 5%"
          description: "Kiểm tra tỷ lệ lỗi, lưu lượng, dependency và mức tiêu hao SLO của checkout."
          runbook_url: "https://runbooks.example.invalid/checkout/high-error-rate"
          dashboard_url: "https://grafana.example.invalid/d/checkout/overview"
~~~

Rule chỉ là ví dụ cho bài lab. Ngưỡng 5% và khoảng thời gian 5 phút không phải giá trị mặc định cho mọi dịch vụ. Với cảnh báo dựa trên SLO, hãy dùng cửa sổ và ngưỡng burn rate đã được thiết kế cho SLO tương ứng. Với dịch vụ lưu lượng thấp, bổ sung tín hiệu tổng hợp hoặc kiểm tra availability để tránh tỷ lệ phần trăm thiếu ổn định.

## 5. Thiết kế cây định tuyến

Trước khi viết cấu hình, xác định bảng quyết định. Bảng này là hợp đồng giữa đội phát triển, đội trực và người quản lý nền tảng.

| Điều kiện | Receiver | Phản hồi mong đợi |
|---|---|---|
| alertname là AlertDeliveryPathDown | backup-ops | Báo ngay qua kênh dự phòng |
| severity=critical và team=payments | payments-oncall | Page người trực Payments |
| severity=critical nhưng team khác hoặc thiếu team | platform-critical | Page tuyến critical mặc định để phân loại owner |
| severity=warning | team-chat | Gửi vào kênh làm việc của đội |
| severity=info | low-priority | Ghi nhận hoặc tạo ticket |
| Không khớp điều kiện nào | default-triage | Đưa vào hàng đợi phân loại, không bỏ mất cảnh báo |

Các nguyên tắc khi tạo cây route:

1. Đặt điều kiện đặc biệt và cụ thể trước điều kiện tổng quát. Cảnh báo đường gửi hỏng phải được xét trước route critical chung.
2. Xác định receiver gốc để mọi cảnh báo đều có đích đến.
3. Dùng team và service để phân tách quyền sở hữu; thêm environment hoặc cluster khi phạm vi vận hành cần thiết.
4. Không dùng route warning làm nơi nhận mặc định cho nhãn không hợp lệ.
5. Chỉ bật tiếp tục xét các route cùng cấp khi thật sự muốn fan-out đến nhiều receiver. Mặc định, route đã khớp sẽ kết thúc việc xét các sibling route tiếp theo.
6. Giữ grouping key đủ hẹp để không gộp cảnh báo của các đội hoặc dịch vụ khác nhau. Tránh đưa instance hoặc pod vào group key nếu mục tiêu là gom nhiều replica của cùng một sự cố.

### Cấu hình Alertmanager minh họa

Đây là cấu hình mẫu để thực hành trong môi trường thử nghiệm. Các endpoint thuộc miền example.invalid và cần được thay bằng endpoint giả lập hoặc endpoint đã được cấp phép trong môi trường của bạn. Cấu hình chỉ minh họa định tuyến; chính sách acknowledgement và chuyển cấp được thực hiện ở hệ thống trực/on-call phía sau receiver.

~~~yaml
global:
  resolve_timeout: 5m

route:
  receiver: default-triage
  group_by:
    - alertname
    - team
    - service
    - environment
    - cluster
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - alertname="AlertDeliveryPathDown"
      receiver: backup-ops
      group_wait: 5s
      group_interval: 1m
      repeat_interval: 5m

    - matchers:
        - severity="critical"
        - team="payments"
      receiver: payments-oncall
      group_wait: 10s
      group_interval: 2m
      repeat_interval: 30m

    - matchers:
        - severity="critical"
      receiver: platform-critical
      group_wait: 10s
      group_interval: 2m
      repeat_interval: 30m

    - matchers:
        - severity="warning"
      receiver: team-chat

    - matchers:
        - severity="info"
      receiver: low-priority

receivers:
  - name: default-triage
    webhook_configs:
      - url: https://triage.example.invalid/alertmanager
        send_resolved: true

  - name: backup-ops
    webhook_configs:
      - url: https://backup.example.invalid/alertmanager
        send_resolved: true

  - name: payments-oncall
    webhook_configs:
      - url: https://oncall.example.invalid/alertmanager/payments
        send_resolved: true

  - name: platform-critical
    webhook_configs:
      - url: https://oncall.example.invalid/alertmanager/platform
        send_resolved: true

  - name: team-chat
    webhook_configs:
      - url: https://chat.example.invalid/hooks/alerts
        send_resolved: false

  - name: low-priority
    webhook_configs:
      - url: https://tickets.example.invalid/alerts
        send_resolved: false
~~~

**Cách đọc cấu hình:**

- Receiver gốc là default-triage, vì vậy alert không có severity hoặc có nhãn ngoài dự kiến vẫn có đích nhận.
- AlertDeliveryPathDown được xét đầu tiên để không rơi vào tuyến critical thông thường.
- Critical của Payments khớp route cụ thể trước route critical tổng quát.
- Critical của đội khác hoặc thiếu team đi đến platform-critical. Đội Platform phải có quy trình phân loại và chuyển owner tiếp theo.
- Warning và info đi đến kênh có mức gián đoạn thấp hơn.
- group_wait, group_interval và repeat_interval kiểm soát thời điểm gom và nhắc lại thông báo. Chúng không phải bộ đếm thời gian acknowledgement của người trực.

Thứ tự route là một phần của logic. Nếu đưa route critical tổng quát lên trước route Payments, cảnh báo Payments có thể bị route tổng quát nhận trước và không đến receiver chuyên biệt. Sau khi chỉnh thứ tự, phải chạy lại toàn bộ ma trận route.

## 6. Thiết kế chính sách chuyển cấp

Alertmanager chọn receiver và gửi notification; nó không tự theo dõi việc một người trực có acknowledge trong thời hạn hay không. Hãy đặt chính sách chuyển cấp trong hệ thống quản lý trực/on-call hoặc một dịch vụ điều phối có trạng thái incident và bộ đếm thời gian.

Chính sách thực hành cho cảnh báo critical:

| Thời điểm tính từ lần gửi đầu | Điều kiện | Người/kênh nhận | Hành động |
|---|---|---|---|
| T+0 | Cảnh báo critical được tiếp nhận | Người trực chính Payments | Gửi page ưu tiên cao |
| T+5 phút | Chưa có acknowledgement hợp lệ | Người trực thứ hai Payments | Chuyển cấp và giữ nguyên incident |
| T+10 phút | Vẫn chưa có acknowledgement | Incident commander hoặc trưởng nhóm trực | Gọi qua kênh có khả năng đánh thức cao |
| T+15 phút | Vẫn chưa có acknowledgement | Kênh voice/SMS dự phòng và đầu mối vận hành | Kích hoạt quy trình xử lý không có người nhận |

Đây là lịch chuyển cấp mẫu, không phải cấu hình thực thi cho một sản phẩm cụ thể. Khi chuyển vào công cụ on-call, xác định rõ:

- Mốc thời gian tính từ lần dispatch đầu tiên hay từ lần gửi lại gần nhất.
- Điều kiện được xem là acknowledgement: người trực phải bấm nhận sự cố, hay phản hồi tự động cũng được chấp nhận.
- Ai có quyền acknowledge, reassign, snooze và resolve.
- Chuyển cấp có dừng khi một người nhận sự cố hay chỉ khi người chịu trách nhiệm xác nhận.
- Nếu người trực chính đã acknowledge nhưng không cập nhật tiến độ, có cần một chính sách riêng dựa trên thời gian không có hoạt động hay không.
- Incident đã resolved thì phải hủy các bước chuyển cấp còn chờ và không gửi page tiếp theo.
- Mọi lần gửi, retry, acknowledge, reassign và resolve phải có timestamp và actor để truy vết.

**Quy tắc quan trọng:** acknowledgement dừng việc gọi người tiếp theo; nó không tự đóng incident. Chỉ đóng incident khi tín hiệu đã phục hồi và người xử lý xác minh tác động tới người dùng đã chấm dứt. Nếu chỉ có provider accepted mà chưa có acknowledgement của con người, bộ đếm chuyển cấp vẫn tiếp tục.

Không đặt nhiều bước chuyển cấp quá sát nhau đến mức người nhận không có thời gian đọc và đánh giá cảnh báo. Cũng không lặp lại page vô hạn. Dùng số lần retry có giới hạn, khoảng chờ tăng dần và cơ chế chống gửi trùng theo incident/group key.

## 7. Thiết kế kênh dự phòng và miền lỗi độc lập

Một kênh dự phòng chỉ có ích khi nó vẫn hoạt động trong tình huống làm hỏng kênh chính. Hãy vẽ miền lỗi của từng thành phần:

- Alertmanager và mạng đi ra.
- Cổng notification hoặc webhook gateway.
- Nhà cung cấp push/email/SMS/voice.
- DNS, chứng thư TLS, secret và credential.
- Thiết bị hoặc ứng dụng của người trực.
- Hệ thống quản lý lịch trực và escalation policy.

Không coi hai endpoint là hai đường độc lập nếu chúng cùng phụ thuộc vào một gateway, một credential, một nhà cung cấp hoặc một đường mạng. Kênh backup cần khác miền lỗi ở những thành phần quan trọng nhất.

### Mô hình xử lý hai tình huống lỗi

**Tình huống A — Alertmanager còn hoạt động nhưng gateway chính lỗi**

1. Gateway chính trả lỗi hoặc không có receipt theo thời hạn.
2. Gateway hoặc bộ giám sát độc lập ghi nhận sự cố delivery.
3. Một tín hiệu AlertDeliveryPathDown được gửi đến Alertmanager nếu Alertmanager còn truy cập được.
4. Route đặc biệt chuyển tín hiệu đó đến receiver backup-ops.
5. Hệ thống trực mở incident cho đường gửi chính và dùng SMS/voice hoặc nhà cung cấp khác để thông báo.

**Tình huống B — Alertmanager ngừng hoạt động**

1. Một watchdog chạy ngoài miền lỗi của Alertmanager phát hiện heartbeat hoặc synthetic notification bị mất.
2. Watchdog gọi trực tiếp dịch vụ backup hoặc nhà cung cấp độc lập.
3. Kênh dự phòng báo cho đội Platform biết Alertmanager hoặc đường thu thập cảnh báo đang không khả dụng.
4. Đội trực khôi phục đường cảnh báo và kiểm tra các alert đã phát sinh trong khoảng gián đoạn.

Watchdog không được phụ thuộc vào chính Alertmanager để báo rằng Alertmanager đã ngừng hoạt động. Nếu mọi tín hiệu dự phòng vẫn đi qua cùng một Alertmanager, sự cố của Alertmanager sẽ làm mất cả cảnh báo chính lẫn cảnh báo dự phòng.

### Giới hạn cần hiểu về Alertmanager

Khi một webhook receiver gửi thất bại, Alertmanager có cơ chế retry notification theo cấu hình và trạng thái nội bộ. Cấu hình route không tự động chuyển sang một receiver sibling khác chỉ vì HTTP request của receiver đầu tiên thất bại. Đặt hai webhook trong cùng receiver thường tạo fan-out đến nhiều integration, không phải failover có điều kiện.

Vì vậy, hãy chọn một trong các thiết kế có chủ đích:

- Gateway nhận một request, retry có giới hạn và chuyển sang nhà cung cấp backup khi provider chính lỗi.
- Watchdog độc lập phát hiện mất receipt và kích hoạt kênh dự phòng.
- Fan-out đồng thời đến hai kênh cho một số cảnh báo có mức ảnh hưởng rất cao, chấp nhận chi phí và nhiễu tăng thêm.

Không mô tả fan-out là failover. Ghi rõ điều kiện chuyển kênh, thời gian chờ, số lần thử, nơi lưu receipt và cách tránh gửi lặp khi chuyển từ kênh chính sang kênh dự phòng.

### Checklist cho kênh dự phòng

- [ ] Nhà cung cấp hoặc gateway dự phòng có miền lỗi độc lập đủ phù hợp.
- [ ] Credential và đường mạng của kênh dự phòng được kiểm tra định kỳ.
- [ ] Có synthetic alert gửi qua toàn bộ đường dự phòng và kiểm tra receipt.
- [ ] Có watchdog ngoài Alertmanager để phát hiện Alertmanager ngừng hoạt động.
- [ ] Có giới hạn retry, backoff và jitter; không retry vô hạn.
- [ ] Có idempotency key hoặc incident key để tránh mở nhiều incident cho cùng một sự cố.
- [ ] Có runbook khi kênh dự phòng được kích hoạt.
- [ ] Có người chịu trách nhiệm khôi phục kênh chính và xác nhận việc quay lại kênh chính.
- [ ] Secret, webhook URL và thông tin cá nhân không xuất hiện trong log hoặc nội dung cảnh báo công khai.

## 8. Tiến hành bài lab

Thực hiện trong môi trường sandbox với endpoint giả lập. Không thử gây lỗi provider hoặc gửi page hàng loạt đến người trực production.

### Bước 1 — Khai báo owner và nhãn

Tạo một alert thử nghiệm có các nhãn alertname, team, service, environment, severity và cluster. Xác nhận team Payments là owner của checkout production. Tạo thêm một alert critical thiếu team để kiểm tra tuyến mặc định.

Ghi lại:

- Ai sở hữu service checkout.
- Ai là người trực chính và dự phòng.
- Ai nhận cảnh báo khi team không xác định.
- Runbook và dashboard nào được gắn vào cảnh báo.

### Bước 2 — Lập bảng định tuyến

Dùng bảng ở mục 5 làm baseline. Với mỗi dòng, ghi một bộ label cụ thể và receiver mong đợi. Kiểm tra route cụ thể nằm trước route tổng quát. Xác định rõ cảnh báo nào tạo page, cảnh báo nào chỉ gửi chat hoặc ticket.

### Bước 3 — Nạp cấu hình trong sandbox

Lưu cấu hình Alertmanager mẫu vào file thử nghiệm. Thay endpoint bằng mock receiver hoặc webhook test có quyền sử dụng. Kiểm tra cú pháp trước khi nạp:

~~~bash
amtool check-config alertmanager.yml
~~~

Nếu phiên bản amtool có lệnh kiểm tra route, dùng trợ giúp của chính phiên bản đó để xác nhận cú pháp:

~~~bash
amtool config routes test --help
~~~

Sau đó mô phỏng từng bộ nhãn và đối chiếu receiver thực tế với bảng định tuyến. Không coi cấu hình hợp lệ về cú pháp là bằng chứng route đúng.

### Bước 4 — Tạo chính sách escalation

Trong công cụ trực/on-call của môi trường thử nghiệm, tạo lịch trực với người trực chính, người dự phòng và incident commander giả lập. Cấu hình các mốc T+0, T+5, T+10 và T+15 như bảng ở mục 6.

Thực hiện ít nhất hai lần:

- Lần thứ nhất: người trực chính acknowledge trước T+5. Xác nhận các bước chuyển cấp sau đó bị hủy.
- Lần thứ hai: không ai acknowledge. Xác nhận người trực thứ hai và incident commander nhận thông báo đúng mốc.

Ghi lại timestamp thực tế của dispatch, provider accepted, acknowledgement và escalation. So sánh với mốc chính sách.

### Bước 5 — Mô phỏng lỗi kênh chính

Cấu hình mock gateway trả HTTP 5xx hoặc không gửi receipt trong thời hạn quy định. Xác nhận hệ thống ghi nhận delivery failure, kích hoạt kênh backup và không đánh đồng lỗi gửi với việc người trực không phản hồi.

Tiếp theo, mô phỏng Alertmanager mất heartbeat. Dừng hoặc cô lập instance sandbox, sau đó kiểm tra watchdog độc lập có gửi cảnh báo trực tiếp đến kênh backup hay không. Nếu watchdog cũng phụ thuộc vào Alertmanager, thiết kế chưa đáp ứng yêu cầu.

### Bước 6 — Kiểm tra khôi phục

Khôi phục gateway và Alertmanager. Xác nhận synthetic notification thành công, receipt được ghi nhận và cảnh báo đường gửi được resolve. Kiểm tra incident đã mở trong thời gian lỗi vẫn có audit trail đầy đủ. Chỉ chuyển về đường chính sau khi kiểm tra thành công, không chỉ dựa vào việc endpoint đã trả HTTP 200.

### Bước 7 — Ghi nhận kết quả

Lưu cấu hình, bảng route, chính sách escalation, ma trận test, log receipt và runbook. Ghi rõ các trường hợp pass/fail, độ trễ thực tế và nguyên nhân sai lệch. Mỗi lỗi cần có owner và hành động khắc phục.

## 9. Ma trận kiểm thử bắt buộc

| ID | Tình huống | Kết quả mong đợi | Bằng chứng cần lưu |
|---|---|---|---|
| R1 | critical, team=payments, service=checkout | Đến payments-oncall | Receiver được chọn và receipt |
| R2 | critical, team=inventory | Đến platform-critical hoặc route owner đã khai báo | Receiver và lý do phân loại |
| R3 | critical thiếu team | Đến tuyến critical mặc định, đồng thời ghi lỗi metadata | Alert labels và log route |
| R4 | warning của checkout | Đến team-chat, không page | Receipt chat |
| R5 | severity không được hỗ trợ | Đến default-triage | Log phân loại |
| E1 | Người trực chính acknowledge trước T+5 | Dừng escalation tiếp theo | Timestamp acknowledge và trạng thái policy |
| E2 | Không acknowledge đến T+5 | Gọi người trực thứ hai | Timestamp và người nhận |
| E3 | Không acknowledge đến T+10 | Gọi incident commander | Timestamp và audit trail |
| E4 | Incident resolved trước mốc escalation kế tiếp | Hủy bước chuyển cấp còn chờ | Trạng thái incident |
| F1 | Gateway chính trả lỗi | Kích hoạt backup theo chính sách | Failure record, backup receipt |
| F2 | Provider nhận request nhưng không có acknowledgement | Vẫn chuyển cấp theo thời hạn | Provider status và escalation log |
| F3 | Alertmanager mất heartbeat | Watchdog độc lập báo qua backup | Watchdog event và receipt |
| F4 | Gateway chính phục hồi | Synthetic test pass, đường chính được xác nhận lại | Receipt sau khôi phục |
| G1 | Nhiều instance cùng alertname/service | Grouping giảm số notification nhưng giữ đủ phạm vi | Số alert và số group |
| G2 | Hai service khác owner cùng firing | Không gộp thành một incident sai owner | Group labels và receiver |

Một test chỉ pass khi có bằng chứng quan sát được. Ví dụ, việc giao diện hiển thị receiver không chứng minh người trực đã nhận; cần receipt hoặc audit record từ thành phần tương ứng.

## 10. Runbook xử lý cảnh báo critical

Khi người trực nhận page critical:

1. Acknowledge trong công cụ trực để ngăn chuyển cấp không cần thiết. Nếu chưa thể xử lý, reassign rõ ràng cho người có trách nhiệm.
2. Đọc summary, description, service, environment, severity và runbook_url. Xác minh alert thuộc production và đúng phạm vi dịch vụ.
3. Mở dashboard, kiểm tra error rate, latency, traffic, saturation, dependency và burn rate của SLO.
4. Xác định phạm vi ảnh hưởng: toàn bộ dịch vụ, một cluster, một region hay một nhóm khách hàng.
5. Chọn hành động giảm tác động theo runbook. Ghi lại thay đổi, người thực hiện và thời điểm.
6. Kiểm tra tín hiệu phục hồi trong khoảng thời gian đủ dài để tránh resolve do dao động ngắn.
7. Xác nhận alert đã hết firing, notification resolved đã được phát và incident được đóng bởi người chịu trách nhiệm.
8. Ghi lại nguyên nhân, thời gian phát hiện, thời gian gửi, thời gian acknowledge, thời gian giảm thiểu và thời gian phục hồi.

Khi nhận cảnh báo AlertDeliveryPathDown:

1. Kiểm tra gateway chính, DNS, TLS, credential, quota và trạng thái nhà cung cấp.
2. Xác nhận kênh backup đã nhận được thông báo bằng receipt thực tế.
3. Kiểm tra hàng đợi và các notification đang retry; xác định có thông báo nào hết hạn hoặc bị đưa vào dead-letter queue.
4. Không tắt cảnh báo nguồn chỉ để giảm nhiễu. Nếu cần silence, đặt thời hạn, lý do, owner và kênh thay thế đang hoạt động.
5. Khôi phục đường gửi chính, chạy synthetic test từ đầu đến cuối và chỉ đóng incident sau khi có receipt.
6. Kiểm tra các cảnh báo phát sinh trong thời gian gián đoạn đã được xử lý hoặc replay an toàn.

## 11. Đo lường chất lượng định tuyến và chuyển cấp

Theo dõi các chỉ số sau theo service, team, environment và severity với tập nhãn có cardinality được kiểm soát:

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| notification_attempts_total | Tổng số lần gửi | Đối chiếu lưu lượng gửi |
| notification_delivery_failures_total | Số lần gửi thất bại | Phát hiện lỗi provider/gateway |
| notification_delivery_latency_seconds | Độ trễ từ dispatch đến receipt | Đánh giá đường truyền |
| oncall_ack_latency_seconds | Thời gian từ page đến acknowledgement | Đánh giá khả năng tiếp nhận |
| oncall_escalations_total | Số lần chuyển cấp | Phát hiện thiếu người trực hoặc route sai |
| backup_channel_activations_total | Số lần dùng kênh dự phòng | Theo dõi độ tin cậy kênh chính |
| alert_route_mismatch_total | Số cảnh báo không khớp owner mong đợi | Cải thiện hợp đồng nhãn |

Phân biệt hai loại mục tiêu:

- **Delivery objective:** tỷ lệ notification được provider hoặc đích nhận xác nhận trong thời hạn.
- **Human response objective:** tỷ lệ incident critical được người trực acknowledge trong thời hạn.

Không gộp hai chỉ số thành một tỷ lệ duy nhất. Một provider có thể hoạt động tốt trong khi người trực không phản hồi; ngược lại, người trực có thể nhận được page qua kênh backup dù provider chính đang lỗi.

Khi phân tích, dùng percentile và phân đoạn theo severity. Trung bình có thể che khuất nhóm critical có độ trễ rất cao. Theo dõi cả số lần fallback, số lần escalation và tỷ lệ alert thiếu owner; mục tiêu không phải giảm các số này bằng cách tắt cảnh báo mà là loại bỏ nguyên nhân.

## 12. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Critical đi vào default-triage | Nhãn team hoặc severity sai chính tả | Kiểm tra label thực tế và matcher |
| Critical Payments đến Platform | Route tổng quát đứng trước route cụ thể | Sắp xếp lại route và chạy test R1 |
| Cảnh báo warning đánh thức người trực | Severity mapping sai hoặc route chồng lấn | Kiểm tra rule và cây route |
| Một incident tạo quá nhiều page | Grouping key quá chi tiết, repeat interval quá ngắn | Kiểm tra group_by, group_wait và repeat_interval |
| Provider accepted nhưng không ai acknowledge | Chỉ theo dõi trạng thái nhà cung cấp | Kiểm tra receipt thiết bị và escalation policy |
| Không có thông báo khi gateway chính lỗi | Chưa có watchdog hoặc backup cùng miền lỗi | Kiểm tra failure domain và synthetic test |
| Alertmanager ngừng nhưng không có cảnh báo | Watchdog gửi qua Alertmanager | Chuyển watchdog ra miền lỗi độc lập |
| Backup được kích hoạt liên tục | Receipt không được xác nhận hoặc timeout quá ngắn | Kiểm tra callback, đồng hồ, retry và idempotency |
| Incident đã resolve nhưng vẫn chuyển cấp | Chưa hủy timer hoặc trạng thái resolve không đồng bộ | Kiểm tra state machine và webhook resolved |
| Hai dịch vụ khác owner bị gộp | Thiếu team/service trong group_by | Bổ sung khóa phân tách và kiểm tra cardinality |

## 13. Tiêu chí nghiệm thu

Bài lab đạt yêu cầu khi tất cả điều kiện sau được chứng minh bằng test:

- [ ] Mọi alert đều có receiver, kể cả alert thiếu metadata.
- [ ] Critical của checkout đến đúng đội Payments.
- [ ] Critical thiếu owner đến tuyến phân loại mặc định và có dấu vết để sửa metadata.
- [ ] Warning không tạo page ngoài chính sách.
- [ ] Grouping không gộp các dịch vụ khác owner.
- [ ] Acknowledgement hợp lệ dừng các bước chuyển cấp còn chờ.
- [ ] Provider accepted mà không có acknowledgement vẫn kích hoạt escalation đúng hạn.
- [ ] Gateway chính lỗi làm kênh backup được kích hoạt theo thiết kế.
- [ ] Alertmanager ngừng hoạt động vẫn được watchdog ngoài hệ thống phát hiện.
- [ ] Đường chính chỉ được xem là phục hồi sau khi synthetic test có receipt.
- [ ] Runbook, owner, lịch trực và audit trail có thể truy cập khi xử lý sự cố.
- [ ] Các chỉ số delivery, acknowledgement, escalation và fallback được ghi nhận riêng.

## 14. Bài tập củng cố

**Bài tập A — Phân loại route:** Tạo năm bộ nhãn gồm critical Payments, critical không có team, warning Payments, info Platform và alertname AlertDeliveryPathDown. Dự đoán receiver trước khi chạy thử, sau đó so sánh với kết quả. Giải thích mọi khác biệt.

**Bài tập B — Chuyển cấp:** Chạy một incident giả lập không có acknowledgement trong 12 phút. Lập timeline dispatch, provider accepted, T+5, T+10 và trạng thái cuối. Chạy lại với acknowledgement ở phút thứ tư và chứng minh bước chuyển cấp bị hủy.

**Bài tập C — Dự phòng:** Làm gateway chính trả lỗi, sau đó làm Alertmanager sandbox mất heartbeat. Chỉ ra thành phần nào phát hiện từng lỗi, thành phần nào gửi thông báo backup và miền lỗi nào còn có thể làm hỏng cả hai đường.

**Bài tập D — Cải thiện:** Giả sử 20% cảnh báo critical bị chuyển đến tuyến mặc định vì thiếu team. Đề xuất thay đổi ở rule template, kiểm tra chất lượng khi triển khai và dashboard theo dõi. Không giải quyết bằng cách chuyển tất cả cảnh báo vào một đội trực.

### Câu hỏi tự đánh giá

1. Vì sao provider accepted không thể thay thế acknowledgement của người trực?
2. Vì sao route critical cụ thể phải đứng trước route critical tổng quát?
3. Khi nào fan-out đến hai kênh là lựa chọn hợp lý, và vì sao nó khác failover?
4. Watchdog cần độc lập với Alertmanager ở những thành phần nào?
5. Khi incident được acknowledge, những trạng thái nào vẫn phải tiếp tục theo dõi?
6. Cần bằng chứng gì để kết luận kênh chính đã phục hồi an toàn?

Một thiết kế tốt phải trả lời được ba điều trong mọi tình huống: cảnh báo thuộc về ai, ai sẽ tiếp nhận nếu người đầu tiên không phản hồi, và đội vận hành vẫn biết sự cố đang xảy ra bằng cách nào khi đường gửi chính bị hỏng.
