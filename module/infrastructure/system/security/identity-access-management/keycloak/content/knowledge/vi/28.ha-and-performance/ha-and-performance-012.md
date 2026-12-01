# Thiết lập SLO cho đăng nhập, cấp token và tính sẵn sàng

## Mục tiêu và phạm vi

Keycloak chạy đủ số instance và trả health check thành công chưa chứng minh người dùng đăng nhập được. Một API vẫn dùng access token cũ cũng có thể hoạt động trong khi token endpoint đã lỗi. SLO cần mô tả dịch vụ mà người dùng và ứng dụng thực sự nhận được, cùng cách đo đủ để phát hiện những khoảng trống đó.

Bài học thuộc chương **HA và hiệu năng**, giúp bạn:

- Định nghĩa SLI/SLO riêng cho đăng nhập, cấp/refresh token và khả năng truy cập dịch vụ.
- Chọn điểm đo, mẫu số, sự kiện tốt/xấu và phạm vi loại trừ rõ ràng.
- Kết hợp HTTP metrics, user event metrics và synthetic journey.
- Đo latency bằng phân phối và tỷ lệ đạt ngưỡng, không chỉ trung bình.
- Tính error budget, cảnh báo burn rate và dùng kết quả để quyết định vận hành.

Ví dụ dùng nền tảng học tập có portal, API và client máy. Mọi mục tiêu số trong bài là **giá trị minh họa cần thỏa thuận**, không phải cam kết mặc định của Keycloak. Nội dung áp dụng cho hệ thống bảo mật chung, độc lập ngôn ngữ và framework ứng dụng.

## 1. Bắt đầu từ hành trình cần bảo đảm

### 1.1. Người dùng và client cần gì?

Các phát biểu dễ chuyển thành mục tiêu:

```text
Học viên có thể hoàn tất đăng nhập hợp lệ và quay về đúng portal.
Client được phép có thể đổi code hoặc refresh để nhận token hợp lệ.
Dịch vụ máy có thể lấy token theo flow đã đăng ký.
Endpoint danh tính truy cập được từ những vị trí được cam kết.
Khi một instance mất, các luồng phục hồi trong phạm vi đã thỏa thuận.
```

Một request `GET` trang login thành công chưa bao phủ bước nhập credential, MFA, callback và cấp token. Một token trả về cũng chưa đủ nếu sai issuer/audience hoặc client không sử dụng được theo giao thức.

### 1.2. SLI, SLO và SLA

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| SLI | Đại lượng đo mức dịch vụ | Tỷ lệ token request đủ điều kiện hoàn tất đúng trong deadline |
| SLO | Mục tiêu và cửa sổ đánh giá của SLI | Ít nhất 99,9% trong 30 ngày |
| SLA | Thỏa thuận có điều kiện/nghĩa vụ cụ thể giữa các bên | Phạm vi, ngoại lệ và cách xử lý theo hợp đồng |
| Error budget | Phần sự kiện/thời gian không đạt mà SLO cho phép | 0,1% với mục tiêu 99,9% |

SLO nội bộ không tự trở thành SLA. Phạm vi tải, nơi quan sát, maintenance và ngoại lệ phải được ghi rõ trước khi dùng kết quả để báo cáo cam kết.

Hướng dẫn [Monitoring performance with Service Level Indicators](https://www.keycloak.org/observability/keycloak-service-level-indicators) cung cấp điểm bắt đầu và ví dụ dựa trên metrics Keycloak. Cần điều chỉnh theo người dùng, topology và hệ thống đo thực tế.

## 2. Định nghĩa một SLI bằng cả tử số lẫn mẫu số

### 2.1. Mẫu cơ bản

```text
SLI = số sự kiện tốt / số sự kiện đủ điều kiện
```

Một định nghĩa đủ dùng phải có:

- Hành động/flow và nhóm client/người dùng.
- Điểm bắt đầu, kết thúc và deadline nếu có.
- Điều kiện nào làm sự kiện được tính vào mẫu số.
- Tiêu chí tốt, xấu và loại trừ.
- Cách đếm retry, hủy thao tác, timeout và thiếu dữ liệu.
- Nguồn đo, cửa sổ đánh giá và các chiều phân đoạn.

Không chỉ ghi “SLO login 99,9%” mà thiếu những phần này.

### 2.2. Request và journey là hai đơn vị khác nhau

**Request SLI** đếm từng request đủ điều kiện. Một lần retry thường là một request khác nếu định nghĩa chọn như vậy.

**Journey SLI** đếm một ý định/hành trình, có thể gồm nhiều request và retry trong deadline tổng. Nó cần tương quan để tránh đếm một người nhiều lần hoặc bỏ các hành trình thất bại trước endpoint cuối.

Không thay đổi giữa hai cách đếm khi sự cố xảy ra. Có thể giữ cả hai: request SLI giúp phát hiện lớp server, journey SLI thể hiện tác động cuối cùng. Retry thành công sau thời gian rất dài không tự làm một journey đạt deadline.

### 2.3. Không chọn mẫu số để làm dashboard xanh

Nếu chỉ đếm request Keycloak đã xử lý, bạn có thể bỏ sót DNS, TLS, load balancer và request bị rơi trước server. Nếu chỉ đếm login event thành công, những hành trình không tới được bước đó biến mất khỏi mẫu số.

Điểm đo ở client/edge và synthetic có thể bổ sung các khoảng trống. Cần ghi rõ SLI nào chỉ mô tả server-side và SLI nào bao phủ đường người dùng.

## 3. SLO đăng nhập: tách chờ con người khỏi xử lý kỹ thuật

### 3.1. Một login có nhiều pha

```mermaid
flowchart LR
    A[Mở đăng nhập] --> B[Trang/flow xác thực]
    B --> C[Người dùng nhập credential/MFA]
    C --> D[Keycloak / IdP xử lý]
    D --> E[Callback đúng ứng dụng]
    E --> F[Ứng dụng xác nhận hoàn tất]
```

Tổng thời gian có thể gồm thời gian người dùng tìm mã OTP, đọc thông báo hoặc bỏ màn hình. Nếu mục tiêu đo năng lực server, cần tách thời gian kỹ thuật khỏi khoảng chờ con người.

Tuy vậy, không bỏ qua lỗi ở bước MFA/IdP chỉ vì nó không nằm trong password handler local. Người dùng vẫn trải nghiệm việc không đăng nhập được; có thể phân loại nguyên nhân nhưng SLO end-to-end cần giữ tác động trong phạm vi đã cam kết.

### 3.2. Hai phép đo bổ sung nhau

| Phép đo | Lợi ích | Giới hạn |
|---|---|---|
| HTTP/event metrics ở Keycloak | Rộng, ít xâm lấn, phân tích nguyên nhân server | Không thấy mọi lỗi trước server, không tự có journey correlation |
| Synthetic login được kiểm soát | Biết credential/flow hợp lệ, kiểm tra đường hoàn chỉnh | Chỉ lấy mẫu các vị trí và flow được thiết kế |

Synthetic cần tài khoản riêng, quyền tối thiểu, credential được bảo vệ và lưu lượng hữu hạn. Không tắt MFA hoặc mở flow yếu cho người dùng thật để probe dễ chạy. Nếu không thể tự động hóa một phương thức theo thiết kế, chọn phép đo kỹ thuật phù hợp và bổ sung diễn tập có kiểm soát.

### 3.3. Phân loại thất bại hợp lệ

Nhập sai password hoặc người dùng chủ động hủy có thể không phải lỗi dịch vụ theo định nghĩa. Nhưng không được loại toàn bộ 4xx, vì lỗi cấu hình client, callback, refresh hoặc trạng thái phiên do hệ thống cũng có thể xuất hiện dưới dạng 4xx.

Dùng taxonomy có kiểm chứng:

```text
Sai đầu vào dự kiến của người dùng/client
Chính sách bảo mật từ chối đúng
Lỗi cấu hình/tích hợp do dịch vụ sở hữu
Lỗi phụ thuộc trong phạm vi cam kết
Lỗi hệ thống/quá tải/timeout
Kết quả chưa phân loại hoặc thiếu bằng chứng
```

Giữ tỷ lệ và số lượng loại trừ trên dashboard. Một đợt tăng “user error” có thể thực chất là thay đổi flow sai hoặc credential stuffing, cần điều tra riêng.

## 4. SLO cấp token: tách các flow có đặc tính khác nhau

### 4.1. Không gom mọi token request thành một số duy nhất

| Flow | Thành công kỹ thuật cần kiểm tra |
|---|---|
| Authorization code → token | Code hợp lệ được xử lý đúng, response đúng giao thức và deadline |
| Refresh token | Grant/phiên hợp lệ được tiếp tục, token mới được trả về theo chính sách |
| Client credentials | Client hợp lệ nhận token đúng phạm vi đã đăng ký |
| Token exchange/flow mở rộng nếu dùng | Đúng điều kiện, chính sách và mục tiêu của flow đó |

Client credentials lớn có thể che lỗi refresh nếu chỉ nhìn tỷ lệ tổng. Một client hỏng cũng có thể tạo quá nhiều lỗi và làm số liệu toàn dịch vụ thiếu ý nghĩa nếu không phân đoạn theo nhóm đã định.

Không tạo label theo token hoặc user ID để phân đoạn. Chọn các chiều có giới hạn như loại flow, môi trường, nhóm client/realm quan trọng và IdP khi cần.

### 4.2. Token hợp lệ không chỉ là HTTP 200

Synthetic hoặc kiểm tra phía client có thể xác nhận issuer, audience, thời hạn và cấu trúc theo giao thức phù hợp. Token trả sai hoặc redirect sai không được tính tốt chỉ vì response là 200/302.

Ngược lại, các response từ chối đúng một request không hợp lệ là phần hoạt động an ninh cần giữ, không phải điều nên “sửa” bằng cách cấp token cho qua.

### 4.3. Timeout và kết quả không xác định

Một request có thể đã được server xử lý nhưng client không nhận response. Với code dùng một lần hoặc refresh rotation, retry có thể dẫn tới lỗi ở lần sau. Từ phía người dùng, việc không nhận được token trong deadline là tác động thật.

SLI cần ghi nhận điều đó ở điểm quan sát đã chọn; không chỉ dựa vào event thành công server-side để kết luận mọi client đã nhận token. Theo dõi retry/recovery riêng để biết quá trình có hoàn tất mà không phá replay protection hay không.

## 5. Tính sẵn sàng: phân biệt instance và dịch vụ

### 5.1. `up` là một tín hiệu hẹp

Prometheus `up` phản ánh khả năng scrape một target. Nó hữu ích để quan sát hệ thống thu metrics, nhưng không chứng minh browser đi qua DNS/TLS/proxy để login được hoặc token endpoint hoạt động đúng.

Ba instance có một node down không có nghĩa dịch vụ mất một phần ba thời gian sẵn sàng. Ngược lại, mọi instance scrape được nhưng public proxy lỗi vẫn có thể khiến toàn bộ người dùng không truy cập được.

### 5.2. Đo từ đường phục vụ thực

Kết hợp:

- Reachability/probe qua endpoint công khai hoặc đường private đã cam kết.
- Synthetic flow local và flow IdP ngoài quan trọng.
- HTTP kết quả tại edge để thấy timeout/502/503 và lỗi trước server.
- Server metrics để tìm nguyên nhân và mức tác động từng node.

Readiness/liveness là tín hiệu vận hành, không thay thế SLI người dùng. Một probe chỉ kiểm tra TCP có thể bỏ sót lỗi giao thức hoặc dữ liệu.

### 5.3. Request-based và time-based availability

Request-based SLI cân theo số request đủ điều kiện. Time-based SLI cân theo khoảng thời gian hoặc mẫu probe đã được định nghĩa. Hai cách có thể cho kết quả khác khi lưu lượng biến động.

Với time-based mục tiêu 99,9% trên đúng 30 ngày, ngân sách không đạt tương đương:

```text
30 × 24 × 60 × 0,001 = 43,2 phút
```

Đây không phải cách tự động đổi ngân sách request thành số phút outage. Với request-based SLO, một phút cao điểm có thể tiêu nhiều budget hơn một phút ban đêm.

## 6. Bộ mục tiêu minh họa

Các mục tiêu sau chỉ là ví dụ để cùng đội sản phẩm/vận hành thảo luận:

| Mục tiêu | SLI minh họa | SLO/cửa sổ minh họa |
|---|---|---|
| Login end-to-end được kiểm soát | Synthetic journey hợp lệ hoàn tất đúng và trong deadline tổng đã chọn | 99,9% trên 30 ngày, báo riêng theo vị trí/flow trọng yếu |
| Token availability | Request đủ điều kiện nhận kết quả đúng trong deadline | 99,9% trên 30 ngày, tách refresh và client credentials |
| Token latency | Request đủ điều kiện thành công trong 500 ms | 99% trên 30 ngày |
| Server authentication latency | Tỷ lệ request server-side liên quan nằm trong 250 ms | 95% trên 30 ngày, là SLI bổ sung |
| Reachability ngoài hệ thống | Mẫu probe đủ điều kiện tới được endpoint và kiểm tra đúng | 99,9% trên 30 ngày theo tập vị trí đã chọn |

Nếu latency chỉ đo trên các request thành công, phải có availability SLO đi cùng. Nếu lỗi trả rất nhanh cũng bị tính “latency tốt”, một hệ thống đang từ chối mọi người có thể trông rất nhanh.

Có thể định nghĩa good event kết hợp **đúng + thành công + trong deadline** để tránh vấn đề đó. Tử số và mẫu số phải dùng cùng phạm vi.

## 7. Thu thập dữ liệu từ Keycloak

### 7.1. HTTP metrics và histogram

Keycloak cung cấp các metric như:

- `http_server_requests_seconds_count`: số request đã xử lý.
- `http_server_requests_seconds_sum`: tổng thời gian xử lý.
- `http_server_requests_seconds_bucket`: các bucket khi histogram được bật.
- `http_server_active_requests`: request đang hoạt động.

Tài liệu [HTTP metrics](https://www.keycloak.org/observability/metrics-for-troubleshooting-http) mô tả tag `method`, `outcome`, `status`, `uri` và tùy chọn histogram/SLO buckets.

Ví dụ phần cấu hình, cần chuẩn bị build/runtime đúng release:

```ini
KC_METRICS_ENABLED=true
KC_HTTP_METRICS_HISTOGRAMS_ENABLED=true
KC_HTTP_METRICS_SLOS=100,250,500,1000,2000
```

Giá trị `http-metrics-slos` dùng đơn vị cấu hình được tài liệu quy định; ở ví dụ này là mili giây. Metric thời gian có hậu tố `seconds` được truy vấn theo giây, nên bucket 500 ms tương ứng ranh giới 0,5 giây.

Xác minh label URI thực tế trước khi viết selector. Nó có thể được chuẩn hóa theo template, không phải chuỗi URL đầy đủ mà người dùng thấy. Đừng tạo label chứa query string, code hoặc token.

### 7.2. User event metrics

`keycloak_user_events_total` phản ánh các user event, với loại sự kiện và lỗi. Theo cấu hình, có thể thêm chiều client/IdP. Counter là theo instance và reset khi instance restart; phải thu từ mọi node và tổng hợp đúng. Xem [Monitoring user activities with event metrics](https://www.keycloak.org/observability/event-metrics).

Các event như login, code-to-token, refresh hoặc client login giúp phân tích flow. Chúng không tự tạo mẫu số journey đầy đủ và không thay HTTP latency.

Không nhầm lỗi event thành một metric tên khác chỉ từ hậu tố tưởng tượng. Đối chiếu schema, label và ví dụ của release trong [Self-provided metrics](https://www.keycloak.org/observability/metrics-for-troubleshooting-keycloak).

### 7.3. Dữ liệu ngoài Keycloak

Edge/synthetic/client instrumentation cần bổ sung những gì server không thấy. Cần chống đếm trùng khi nhiều collector, nhiều lần retry hoặc hệ thống metrics HA cùng scrape một target.

Metrics có thể chứa thông tin môi trường/tenant/client nhạy cảm. Giới hạn truy cập endpoint quản lý, chọn cardinality có kiểm soát và không dùng email, user ID, token hay cookie làm label.

## 8. Tính toán đúng trong hệ thống metrics

### 8.1. Gộp đếm trước khi chia

SLI toàn cụm cần:

```text
Tổng good events của các node / tổng eligible events của các node
```

Không lấy trung bình số phần trăm từng node khi lưu lượng khác nhau. Một node có 10 request và một node có 100.000 request không có trọng số bằng nhau trong request-based SLI.

Với counter, tính `rate`/`increase` theo chuỗi rồi tổng hợp để xử lý reset phù hợp. Theo dõi scrape gap và nguồn bị thiếu; không coi mất telemetry là 100% thành công.

### 8.2. Ví dụ recording metric theo taxonomy đã định

Giả sử pipeline quan sát đã tạo metric riêng:

```text
iam_slo_events_total{
  environment="production",
  objective="token_available",
  result="good" hoặc "bad" hoặc "excluded"
}
```

**Đây là schema minh họa của hệ thống quan sát, không phải metric có sẵn của Keycloak.** Nó chỉ được tạo sau khi ánh xạ nguồn edge/server/client theo định nghĩa SLI và tránh đếm trùng.

PromQL minh họa tỷ lệ trong 30 ngày:

```promql
sum(increase(iam_slo_events_total{
  environment="production",
  objective="token_available",
  result="good"
}[30d]))
/
sum(increase(iam_slo_events_total{
  environment="production",
  objective="token_available",
  result=~"good|bad"
}[30d]))
```

Theo dõi `excluded` riêng. Với mẫu số bằng 0 hoặc dữ liệu không đủ, biểu diễn trạng thái “không đủ dữ liệu” và dùng tín hiệu khác phù hợp, không tự ép thành 100%.

Có thể tạo objective `token_within_500ms`, trong đó good chỉ là sự kiện đủ điều kiện nhận token đúng trong 500 ms, còn bad gồm lỗi hoặc quá deadline. Không gộp nó với objective availability nếu hai định nghĩa khác nhau.

### 8.3. Histogram: không lấy trung bình p95 các node

Với classic histogram, cộng các bucket cùng ranh giới theo node/nhóm cần thiết, rồi mới tính tỷ lệ đạt ngưỡng hoặc quantile. Không tính p95 từng node rồi lấy trung bình; phép đó không cho p95 toàn cụm.

SLO kiểu “99% trong 500 ms” thường thuận tiện đo bằng số observation trong bucket tại 0,5 giây chia tổng observation phù hợp. p95/p99 vẫn hữu ích cho chẩn đoán, nhưng không thay định nghĩa good event của SLO.

Cách dùng histogram/summary và khả năng tổng hợp được mô tả trong [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/). Giữ các bucket cần thiết và giới hạn số chiều để chi phí quan sát không trở thành vấn đề tài nguyên.

### 8.4. Phân đoạn không để nhóm lớn che nhóm nhỏ

Một SLO tổng có thể xanh trong khi một IdP hoặc một tenant quan trọng lỗi hoàn toàn. Giữ SLI tổng cùng các lát cắt có ý nghĩa: flow, vùng quan sát, nhóm client hoặc realm trọng yếu.

Không cần tạo SLO riêng cho mọi user. Với nhóm lưu lượng thấp, tỷ lệ dễ dao động; bổ sung synthetic, số lỗi tuyệt đối và thời gian tác động để quyết định phù hợp.

## 9. Error budget và cách sử dụng

### 9.1. Tính theo cùng đơn vị SLI

Với 20.000.000 sự kiện đủ điều kiện trong cửa sổ và mục tiêu 99,9%:

```text
Tỷ lệ bad được phép = 1 - 0,999 = 0,001
Budget              = 20.000.000 × 0,001 = 20.000 bad events
```

Nếu đã có 15.000 bad events, đã dùng 75% budget theo tập số liệu đó. Cần biết cửa sổ là rolling hay calendar và cách dữ liệu thiếu được xử lý.

Không cộng ngân sách của hai SLO có mẫu số khác nhau thành một số duy nhất. Cũng không coi đáp ứng error budget là lý do chấp nhận token sai hoặc truy cập trái phép; tính đúng đắn an ninh cần được quản lý như ràng buộc và sự cố riêng.

### 9.2. Burn rate

```text
Burn rate = tỷ lệ bad quan sát / (1 - mục tiêu SLO)
```

Với SLO 99,9%, nếu tỷ lệ bad gần đây là 1%, burn rate bằng 10. Nếu mức đó kéo dài với lưu lượng/phạm vi tương đương, budget bị tiêu nhanh hơn tốc độ kế hoạch 10 lần.

Không chuyển burn rate thành một số ngày còn lại cố định khi lưu lượng thay đổi mạnh. Cần xem lượng budget còn, request volume và thời gian tác động.

### 9.3. Cảnh báo nhiều cửa sổ

Có thể kết hợp cửa sổ dài để xác nhận tác động đáng kể với cửa sổ ngắn để biết sự cố còn diễn ra. Ví dụ các ngưỡng bắt đầu thường được thảo luận gồm burn cao trên cặp 1 giờ/5 phút hoặc mức thấp hơn trên cặp 6 giờ/30 phút; giá trị cụ thể cần điều chỉnh theo dịch vụ.

Nguyên tắc alert theo mức tiêu budget và nhiều cửa sổ được trình bày trong [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/). Không chỉ đợi dashboard 30 ngày chuyển đỏ rồi mới gọi người trực.

Với dịch vụ ít traffic, thêm kiểm tra synthetic/mất khả năng phục vụ và quy tắc dữ liệu thiếu. Một request lỗi đơn lẻ có thể làm tỷ lệ lớn nhưng không luôn cần cùng mức xử lý như outage toàn vùng.

## 10. Chính sách vận hành gắn với SLO

### 10.1. Thỏa thuận trước điều gì xảy ra khi budget thấp

Ví dụ chính sách nội bộ có thể quy định:

- Khi burn cao và còn tiếp diễn: ưu tiên ứng cứu theo runbook flow bị ảnh hưởng.
- Khi budget gần hết: giảm thay đổi rủi ro, ưu tiên công việc độ tin cậy đã xác định.
- Khi một thay đổi làm SLI xấu: cân nhắc rollback theo bằng chứng và tương thích dữ liệu.
- Khi mục tiêu luôn bị vượt xa: đánh giá lại nhu cầu/chi phí, không tự tăng mục tiêu vô hạn.
- Khi đo thiếu: sửa telemetry trước khi tuyên bố đạt cam kết.

Không thay tử số, loại trừ maintenance hoặc hạ mục tiêu hồi tố chỉ để báo cáo một kỳ đẹp hơn. Nếu định nghĩa cần sửa, ghi revision, lý do và thời điểm áp dụng.

### 10.2. Phụ thuộc bên ngoài và maintenance

Nếu login qua IdP ngoài thuộc dịch vụ người dùng được cam kết, sự cố IdP là tác động end-to-end cần được thấy. Có thể có SLO nội bộ riêng để phân định trách nhiệm, nhưng không xóa trải nghiệm người dùng khỏi báo cáo tổng.

Maintenance có được loại trừ hay không phải được thỏa thuận trước. Giữ cả dữ liệu thô và cách tính theo phạm vi để người đọc hiểu, tránh “available” chỉ có nghĩa là không tính lúc thực sự ngừng phục vụ.

### 10.3. Tải và ngưỡng vận hành

SLO mô tả chất lượng dịch vụ; hợp đồng/phạm vi có thể cần quy định tải hợp lệ và cách chống lạm dụng. Theo dõi rate limiting, 429/503 và false positive với người dùng thật.

Không loại mọi request bị limiter chặn khỏi SLI mà không hỏi chúng có phải lưu lượng hợp lệ nằm trong cam kết hay không. Một rule quá chặt có thể làm login hợp lệ thất bại dù node CPU còn thấp.

## 11. Kiểm thử hệ thống SLO

### 11.1. Tạo lỗi biết trước trong môi trường kiểm soát

| Kịch bản | Điều cần thấy |
|---|---|
| Một instance mất nhưng dịch vụ phục hồi | Node health thay đổi, SLI user chỉ phản ánh tác động thật |
| Public proxy/TLS lỗi | Synthetic/edge báo dù metrics nội bộ vẫn scrape được |
| Token endpoint 5xx/timeout | Objective đúng giảm và burn alert hoạt động |
| Client cố ý gửi credential sai | Được phân loại theo taxonomy, không làm sai mẫu số ngoài ý định |
| Cấu hình client hợp lệ bị hỏng do deploy | Không bị bỏ sạch vì response là 4xx |
| IdP ngoài chậm | Login end-to-end xấu, phân đoạn chỉ ra flow/nguồn |
| Request lỗi trả nhanh | Availability/combined latency không được tính tốt chỉ vì nhanh |
| Mất scrape/collector | Có cảnh báo dữ liệu thiếu, không tự thành 100% |
| Restart counter và nhiều node | Tính rate/increase và tổng hợp không tạo bước nhảy giả |
| Một nhóm nhỏ lỗi hoàn toàn | Lát cắt trọng yếu phát hiện, không bị volume nhóm lớn che |

Không cần gây outage thật để thử công thức. Có thể dùng dữ liệu tổng hợp cho rule/query, rồi diễn tập phạm vi an toàn để xác minh pipeline end-to-end.

### 11.2. Kiểm tra thông báo có thể hành động

Mỗi alert nên có objective, flow/phạm vi bị ảnh hưởng, burn/budget, thời gian, liên kết dashboard và runbook. Tránh để người trực phải suy từ một số CPU sang việc người dùng có login được không.

Giữ log/trace hỗ trợ điều tra, nhưng không gắn password, token hoặc dữ liệu cá nhân vào nội dung cảnh báo. Kiểm tra đường gửi thông báo và người chịu trách nhiệm theo lịch vận hành.

## 12. Bài tập áp dụng

Một nhóm báo cáo Keycloak đạt 99,99% vì mọi pod gần như luôn scrape được. Tuy nhiên, trong một buổi khai giảng:

- Proxy trả 502 cho một số người dùng.
- IdP doanh nghiệp chậm, login có MFA kéo dài.
- Refresh của một nhóm client lỗi nhưng client credentials vẫn thành công với volume lớn.
- Dashboard latency chỉ hiển thị trung bình của response 200.

**Yêu cầu:** thiết kế lại bộ SLI để thấy tác động thực.

**Hướng phân tích:**

1. Giữ `up` làm tín hiệu thu metrics/instance, bổ sung reachability và journey qua proxy/TLS thật.
2. Tách thời gian chờ con người khỏi xử lý kỹ thuật, đồng thời đo login end-to-end qua IdP trong phạm vi cam kết.
3. Tạo SLI token theo flow/nhóm quan trọng để refresh không bị client credentials che.
4. Dùng histogram và tỷ lệ đạt deadline, giữ lỗi/timeouts trong objective thích hợp, không chỉ response 200 nhanh.
5. Định nghĩa eligible/good/bad/excluded và cách retry/journey được đếm trước khi chọn phần trăm.
6. Tính error budget và thử alert burn rate bằng dữ liệu lỗi có kiểm soát.

Mẫu tài liệu SLO:

```text
Dịch vụ, người dùng/client và flow:
Objective và lý do:
Điểm đo, thời điểm bắt đầu/kết thúc:
Eligible / good / bad / excluded:
Deadline, retry và cách tương quan journey:
Nguồn metrics/edge/synthetic, label và dedup:
Mục tiêu, cửa sổ và phạm vi vùng/realm/client:
Cách xử lý không traffic và thiếu telemetry:
Error budget và burn alert:
Phụ thuộc/maintenance/phạm vi tải:
Chủ sở hữu, runbook và chính sách thay đổi:
Bằng chứng kiểm thử và revision định nghĩa:
```

SLO hữu ích khi nó trả lời được người dùng và ứng dụng có hoàn tất đăng nhập/cấp token đúng chất lượng hay không, đồng thời giúp đội vận hành hành động trước khi tác động kéo dài. Định nghĩa rõ, điểm đo đủ và cách tính nhất quán quan trọng hơn việc chọn một tỷ lệ có nhiều chữ số chín.