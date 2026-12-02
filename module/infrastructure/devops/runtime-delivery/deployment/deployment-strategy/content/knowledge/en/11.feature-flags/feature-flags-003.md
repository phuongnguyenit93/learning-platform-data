# Phân biệt dark launch, Canary và shadow traffic theo phạm vi hành vi được kiểm chứng

## 1. Ba cách đưa code mới vào production, ba phạm vi kiểm chứng khác nhau

Dark launch, Canary và shadow traffic đều giúp đội kỹ thuật đánh giá một thay đổi trong môi trường production trước khi mở rộng hoàn toàn. Tuy nhiên, chúng khác nhau ở câu hỏi quan trọng nhất: **code mới có được thực thi không, request nào đi vào code mới, response nào được trả cho người dùng và side effect nào được phép xảy ra?**

- **Dark launch:** code hoặc tính năng đã được triển khai nhưng bị ẩn hoặc tắt đối với người dùng thông thường. Đội phát triển có thể kiểm tra việc triển khai, cấu hình, khả năng khởi động và bật tính năng cho nhóm nội bộ/được cho phép. Người dùng đại trà chưa nhận hành vi mới.
- **Canary:** một phần request thật của người dùng được xử lý bởi phiên bản mới. Response của phiên bản mới được trả về và có thể tạo side effect production. Mục tiêu là kiểm chứng độ an toàn và chất lượng của bản phát hành trong điều kiện sử dụng thực tế, với phạm vi ảnh hưởng được giới hạn.
- **Shadow traffic:** request production được nhân bản sang phiên bản mới để quan sát cách xử lý. Phiên bản ổn định vẫn tạo response chính trả cho người dùng; response của bản shadow bị bỏ đi. Mục tiêu là kiểm tra tính tương thích, hiệu năng hoặc khác biệt xử lý mà không để kết quả shadow điều khiển response chính.

Ba cách này không phải ba tên gọi thay thế cho cùng một thao tác. Chúng có thể được kết hợp trong một kế hoạch phát hành, nhưng phải xác định rõ request nào được xử lý, kết quả nào có hiệu lực và side effect nào được phép.

| Tiêu chí | Dark launch | Canary | Shadow traffic |
| --- | --- | --- | --- |
| Code mới được deploy? | Có | Có | Có |
| Code mới có được thực thi? | Không với người dùng đại trà; có thể bật cho nội bộ hoặc chạy ở chế độ ẩn | Có, với một phần request thật | Có, bằng request được nhân bản |
| Ai nhận response mới? | Thường không có người dùng đại trà; nhóm được cho phép có thể thấy tính năng nếu bật | Người dùng thuộc phạm vi Canary | Không ai nhận response shadow; response chính vẫn từ Stable |
| Response mới có ảnh hưởng hành vi người dùng? | Không khi tính năng còn tắt; có thể có với nhóm nội bộ được bật | Có | Không trực tiếp |
| Side effect production | Chỉ khi code path được kích hoạt; cần kiểm soát | Có thể xảy ra như một request production bình thường | Phải bị chặn, giả lập hoặc cô lập nếu không muốn nhân đôi tác động |
| Mục tiêu chính | Sẵn sàng triển khai, cấu hình, kiểm soát khả năng hiển thị/tính năng | An toàn và chất lượng bản phát hành với traffic thật | So sánh xử lý và tương thích bằng request thật nhưng không thay response chính |

## 2. Dark launch: triển khai trước, bật hành vi sau

### 2.1. Cách hoạt động

Dark launch tách hai thời điểm:

1. **Deploy:** đưa code, binary hoặc container mới vào production, nhưng tính năng được giữ ở trạng thái tắt hoặc không hiển thị với người dùng thông thường.
2. **Enable:** bật hành vi mới bằng feature flag hoặc allowlist cho một phạm vi được kiểm soát khi đội vận hành đã sẵn sàng.

Ví dụ, dịch vụ orders đã deploy code hỗ trợ phương thức giao hàng mới, nhưng cờ new-delivery-method đang tắt. Pod mới vẫn khởi động, đăng ký metrics, đọc cấu hình và chạy health check. Giao diện và API hiện tại tiếp tục dùng hành vi cũ. Khi cần, đội sản phẩm bật cờ cho tài khoản nội bộ để xác minh luồng trước khi mở cho khách hàng.

Dark launch hữu ích khi cần:

- Kiểm tra artifact, cấu hình, secret, quyền và dependency sau khi deploy.
- Tách thời điểm triển khai code khỏi thời điểm công bố tính năng.
- Chuẩn bị hạ tầng hoặc schema trước khi bật hành vi.
- Kiểm tra luồng mới bằng tài khoản nội bộ hoặc tenant thử nghiệm.
- Dùng feature flag làm kill switch để tắt hành vi mới nhanh chóng.

### 2.2. Dark launch không đồng nghĩa code hoàn toàn không chạy

Khi flag tắt, có thể chỉ phần giao diện/API mới bị ẩn; code vẫn khởi động, đăng ký dependency, tạo cache hoặc tải model. Một số hệ thống có thể chạy xử lý nền để kiểm tra tính sẵn sàng. Vì vậy cần ghi rõ phạm vi:

- Code chỉ được deploy nhưng không đi vào nhánh xử lý mới.
- Code chạy health/prewarm nhưng không xử lý request nghiệp vụ.
- Code được bật cho tài khoản nội bộ và response mới chỉ hiển thị trong nhóm đó.
- Code chạy nền với dữ liệu production nhưng không phát hành kết quả.

Trường hợp cuối cần đánh giá side effect và có thể gần với shadow processing. Nếu request được nhân bản và response bị bỏ, nên gọi đúng là shadow traffic để người vận hành không nhầm mức độ tác động.

### 2.3. Feature flag và kiểm soát quyền bật

Ví dụ cấu hình flag:

~~~yaml
features:
  new-delivery-method:
    enabled: false
    allowed-tenants:
      - internal-qa
    rollout-percentage: 0
~~~

Đây là cấu trúc minh họa; hệ thống feature flag thực tế có thể lưu rule ở dịch vụ riêng. Cần phân biệt:

- Flag bật toàn cục.
- Flag bật theo tenant/account/user cohort.
- Flag bật theo tỷ lệ người dùng.
- Flag bật theo môi trường hoặc nhóm nhân viên nội bộ.

Quyền thay đổi flag cần được kiểm soát và audit. Không để client tự gửi một header tùy ý rồi được xem là user nội bộ. Việc phân nhóm cần dựa trên identity/claim đáng tin cậy ở server.

Nếu flag được nạp qua biến môi trường, thay đổi ConfigMap không làm container đang chạy tự nhận giá trị mới; cần rollout Pod mới. Với feature flag service hoặc dynamic config, cần xác định cache, thời gian propagation, hành vi khi flag service mất kết nối và giá trị mặc định an toàn.

### 2.4. Dark launch kiểm chứng được điều gì?

| Có thể kiểm chứng | Chưa thể kết luận chỉ từ dark launch |
| --- | --- |
| Image chạy được, Pod Ready, config/secret được nạp | Người dùng đại trà sẽ có trải nghiệm tốt |
| Runtime có quyền truy cập dependency | Dependency chịu được tải thật của tính năng |
| Flag tắt/bật đúng theo rule | Conversion hoặc retention sẽ cải thiện |
| Tài khoản nội bộ có thể hoàn tất luồng được bật | Hành vi trên mọi loại client/tenant đều tương thích |
| Dashboard và kill switch hoạt động | Code mới chịu được phân bố request production nếu chưa nhận traffic đại diện |

Dark launch giúp giảm rủi ro khi tách deploy khỏi enable, nhưng không thay thế Canary hoặc load/performance testing khi cần kiểm chứng tải thực tế.

## 3. Canary: một phần request thật nhận response từ phiên bản mới

### 3.1. Cách hoạt động

Canary triển khai phiên bản mới song song với Stable và chuyển một phần request production tới nhóm mới. Request được xử lý bình thường; response từ Canary được trả về cho người dùng và side effect có thể được ghi vào database, queue hoặc dịch vụ bên ngoài.

~~~mermaid
flowchart TD
    U[Production requests] --> R[Gateway / Router]
    R -->|95%| S[Stable v1]
    R -->|5%| C[Canary v2]
    S --> DS[(Production data)]
    C --> DS
    S --> US[Response từ Stable]
    C --> UC[Response từ Canary]
    US --> U
    UC --> U
    C --> M[Metrics / Logs / Traces]
    S --> M
~~~

Tỷ lệ 95/5 chỉ là ví dụ. Có thể phân phối theo request, user, tenant, region hoặc header đã được xác thực. Cần kiểm tra tỷ lệ thực tế vì sticky session, connection reuse và retry có thể khiến phân phối khác tỷ trọng cấu hình.

### 3.2. Phạm vi tác động

Canary là phép thử trên đường phục vụ thật. Nếu v2 trả response sai, người dùng thuộc nhóm Canary nhìn thấy kết quả đó. Nếu v2 tạo đơn, thu tiền hoặc gửi message, tác động đó là tác động production thực.

Vì vậy, trước khi mở Canary cần:

- Đảm bảo schema và dữ liệu tương thích với cả v1 và v2 trong cửa sổ rollback.
- Có idempotency và kiểm soát retry cho thao tác ghi.
- Phân biệt metrics/log theo version và release ID.
- Có guardrail lỗi, latency, tài nguyên và chỉ báo nghiệp vụ.
- Có quyền giảm weight về 0 hoặc route về Stable.
- Đảm bảo Stable còn capacity để nhận lại traffic khi rollback.

### 3.3. Ví dụ weighted routing với Istio

Để điều phối theo tỷ lệ request, cần DestinationRule khai báo hai subset và VirtualService đặt trọng số:

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: orders
  namespace: prod
spec:
  host: orders
  subsets:
    - name: stable
      labels:
        track: stable
    - name: canary
      labels:
        track: canary
---
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: orders
  namespace: prod
spec:
  hosts:
    - orders
  http:
    - route:
        - destination:
            host: orders
            subset: stable
          weight: 95
        - destination:
            host: orders
            subset: canary
          weight: 5
~~~

Ví dụ cần Istio được cài và traffic thực sự đi qua mesh/gateway phù hợp; Service orders và Pod label track phải tồn tại. Kubernetes Service selector thông thường không chia chính xác tỷ trọng request. Nếu dùng ingress controller, Gateway API implementation hoặc cloud load balancer khác, hãy xác minh semantics weighted routing của chính implementation đó.

### 3.4. Canary kiểm chứng được điều gì?

Canary kiểm chứng phiên bản mới trên request thật và kết quả thật:

- Error rate, timeout, exception và retry.
- p50/p95/p99 latency theo route/region/version.
- CPU, memory, connection pool và queue lag theo track.
- Tương thích API, dữ liệu và dependency dưới traffic production.
- Business KPI như checkout success, order creation, payment failure và duplicate.

Canary có thể phát hiện regression mà dark launch không nhìn thấy, nhưng đổi lại người dùng trong cohort có thể chịu tác động. Vì thế tỷ lệ ban đầu, loại request và ngưỡng dừng phải được chọn theo mức rủi ro.

## 4. Shadow traffic: xử lý request nhân bản nhưng không trả response mới

### 4.1. Cách hoạt động

Shadow traffic (request mirroring) gửi bản sao của request production tới một backend thử nghiệm. Request gốc vẫn đi tới Stable và response từ Stable được trả cho người dùng. Backend shadow xử lý bản sao để thu thập response, latency, lỗi hoặc tài nguyên; response shadow không được dùng làm response chính.

~~~mermaid
flowchart TD
    U[Production request] --> R[Gateway / Mesh]
    R -->|Request gốc| S[Stable v1]
    S -->|Response chính| U
    R -.->|Bản sao request| H[Shadow v2]
    H --> X[Shadow metrics / response diff]
    X --> O[Quan sát nội bộ]
    H -.-> Z[Không trả response cho user]
~~~

Shadow phù hợp để:

- So sánh kết quả xử lý của v1 và v2 trên cùng input.
- Kiểm tra parser, serializer, API contract hoặc thuật toán mới.
- Đo latency và CPU của candidate dưới phân bố request production.
- Phát hiện dữ liệu đầu vào mà test tổng hợp chưa bao phủ.
- Đánh giá tương thích trước khi mở Canary.

### 4.2. Response shadow bị bỏ, nhưng request vẫn tiêu thụ tài nguyên

Không được hiểu shadow là “không có tác động”. Request nhân bản vẫn tiêu tốn CPU/memory, connection, network, database query và quota. Nếu candidate gửi email, thu tiền, ghi database hoặc phát message, side effect có thể xảy ra hai lần dù response shadow không được trả cho user.

Trước khi mirror:

- Tắt hoặc stub payment, email, SMS, webhook và các tích hợp có side effect.
- Dùng database read-only, bản sao dữ liệu hoặc transaction sandbox nếu phù hợp.
- Cô lập queue/topic và tắt consumer/scheduler của shadow.
- Dùng idempotency hoặc cơ chế deduplication cho các thao tác không thể tránh.
- Giới hạn tỷ lệ mirror, concurrency, timeout và retry.
- Kiểm soát dữ liệu nhạy cảm, token, cookie, header và request body được nhân bản.

Nếu không thể ngăn side effect an toàn, không mirror loại request đó. Chỉ mirror các endpoint đọc hoặc tạo synthetic request đã được làm sạch.

### 4.3. Ví dụ traffic mirroring với Istio

Istio VirtualService có thể gửi 100% request chính tới Stable và mirror một phần request sang Shadow:

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: orders
  namespace: prod
spec:
  hosts:
    - orders
  http:
    - route:
        - destination:
            host: orders-stable
          weight: 100
      mirror:
        host: orders-shadow
      mirrorPercentage:
        value: 25
~~~

Ví dụ trên minh họa mirror 25% request tới orders-shadow; response chính vẫn đến từ orders-stable. Cấu hình thực tế cần destination/service tồn tại, mesh route đúng và kiểm tra phiên bản Istio hỗ trợ các trường tương ứng. Một số implementation có thể thay đổi header hoặc cách xử lý request mirror; cần xác minh bằng test.

Shadow backend phải được thiết kế an toàn. Không giả định proxy sẽ tự ngăn database write hoặc external API call. Mirroring chỉ nhân bản request ở tầng routing; ứng dụng shadow vẫn có thể thực hiện toàn bộ logic và side effect nếu không có kiểm soát riêng.

### 4.4. So sánh response

Response diff có thể đối chiếu:

- HTTP status và error class.
- JSON field, schema và giá trị nghiệp vụ.
- Header có ý nghĩa như cache, content type hoặc version.
- Latency, timeout và kích thước response.
- Kết quả tính toán hoặc thứ tự dữ liệu.

Không so sánh byte-for-byte một cách máy móc nếu response chứa timestamp, random ID, thứ tự không ổn định hoặc dữ liệu cá nhân. Chuẩn hóa trường biến động và so sánh semantic fields. Không ghi toàn bộ request/response có PII hoặc secret vào log; dùng redaction, sampling, access control và retention phù hợp.

### 4.5. Shadow kiểm chứng được điều gì?

| Có thể kiểm chứng | Không thể kết luận chỉ từ shadow |
| --- | --- |
| Candidate xử lý được request mẫu production | Người dùng sẽ thấy response candidate |
| Response candidate khác Stable ở đâu | Tác động chuyển đổi/retention của response mới |
| Latency và tài nguyên khi xử lý bản sao | Tải production chính xác nếu tỷ lệ mirror hoặc concurrency khác |
| Lỗi parser/API/dependency với input thật | Side effect an toàn nếu shadow chưa cô lập ghi |
| Tính tương thích đầu vào/đầu ra ở mức kỹ thuật | Canary sẽ an toàn khi candidate bắt đầu ghi dữ liệu thật |

## 5. So sánh theo phạm vi hành vi được kiểm chứng

| Câu hỏi | Dark launch | Canary | Shadow traffic |
| --- | --- | --- | --- |
| Code mới có trong production? | Có | Có | Có |
| Code path mới được chạy khi nào? | Khi flag/allowlist bật hoặc tác vụ ẩn được kích hoạt | Khi request thật được route tới candidate | Khi request được mirror tới candidate |
| Người dùng thấy response mới? | Chỉ nhóm được bật nếu có exposure; người dùng chung không thấy | Có, trong cohort Canary | Không; response Stable vẫn là response chính |
| Có ghi dữ liệu thật? | Tùy code path và cấu hình | Có thể, như request production bình thường | Không nên; phải chặn hoặc cô lập side effect |
| Đo hành vi với input production? | Không nhất thiết | Có | Có, thông qua bản sao request |
| Đo phản hồi người dùng với biến thể? | Không đủ nếu chưa expose | Có thể quan sát, nhưng không mặc định là thử nghiệm thống kê | Không |
| Rủi ro người dùng nhìn thấy lỗi mới | Thấp khi flag tắt và phạm vi nội bộ | Có trong cohort Canary | Thấp hơn vì response shadow không được trả |
| Rủi ro dependency/tài nguyên | Phụ thuộc code có chạy hay không | Tăng theo traffic candidate | Tăng theo lượng request mirror |
| Kiểm chứng tốt nhất | Readiness, config, quyền, enablement | Reliability và nghiệp vụ trên traffic thật | So sánh xử lý/response và hiệu năng trên input thật |

### 5.1. Chọn theo câu hỏi cần trả lời

| Câu hỏi của đội phát hành | Cách phù hợp |
| --- | --- |
| Code đã deploy, cấu hình và dependency đã sẵn sàng chưa? | Dark launch |
| Tính năng có thể bật riêng cho nhân viên hoặc tenant nội bộ không? | Dark launch với allowlist/feature flag |
| Candidate xử lý request production giống Stable không, nhưng chưa muốn trả response mới? | Shadow traffic |
| Phiên bản mới có đủ ổn định để phục vụ người dùng thật không? | Canary |
| Phiên bản mới có cải thiện conversion hay trải nghiệm không? | A/B testing có thiết kế riêng, có thể chạy sau khi release an toàn |
| Muốn tăng năng lực xử lý mà không đổi hành vi/version? | Scaling, không phải dark launch/canary/shadow |

## 6. Rủi ro dữ liệu và side effect cần kiểm soát

### 6.1. Database và transaction

Với Canary, candidate có thể ghi vào database production. Schema phải tương thích với Stable nếu rollback vẫn cần thiết. Giá trị mới mà Stable không hiểu có thể làm hỏng đọc/ghi sau khi route quay về.

Với Shadow, request nhân bản có thể chạy câu lệnh ghi hai lần. Nếu dùng chung database, shadow có thể tạo bản ghi trùng, cập nhật trạng thái hoặc giữ lock làm chậm Stable. Ưu tiên read-only database, replica, transaction rollback an toàn hoặc mock dependency. Một transaction rollback không hoàn tác side effect đã xảy ra ngoài database.

Với Dark launch, flag tắt không bảo đảm không có migration hoặc background task. Xác định rõ phần code nào chạy khi app khởi động và phần nào chỉ chạy khi flag bật.

### 6.2. Queue, event và worker

- Canary worker có thể consume message production và phát event mới. Kiểm tra schema event, consumer tương thích, idempotency và ownership.
- Shadow worker không nên ack/commit offset của queue production hoặc phát event thật. Dùng topic cô lập/replay an toàn.
- Dark launch có thể deploy worker nhưng giữ replica ở 0 hoặc pause scheduler cho tới thời điểm bật.

### 6.3. Payment, email và API bên ngoài

Shadow traffic có thể gọi payment provider, gửi email hoặc webhook hai lần nếu ứng dụng không phân biệt request mirror. Dùng sandbox/mock hoặc adapter chặn side effect. Không dựa vào việc response bị bỏ để cho rằng giao dịch không xảy ra.

Canary là traffic thật nên phải có idempotency key, đối soát và cơ chế xử lý lỗi. Nếu side effect không thể đảo, điều kiện dừng cần nghiêm ngặt hơn.

### 6.4. PII, token và quyền riêng tư

Request mirror có thể chứa cookie, bearer token, địa chỉ, email, dữ liệu thanh toán hoặc thông tin cá nhân. Trước khi sao chép:

- Chỉ mirror endpoint và trường dữ liệu cần thiết.
- Redact token, cookie, secret và trường nhạy cảm.
- Giới hạn quyền đọc log/trace và thời gian lưu.
- Mã hóa dữ liệu truyền và lưu.
- Đánh giá nơi shadow chạy, region và yêu cầu residency.
- Không dùng dữ liệu thật trong môi trường không được phép.

Nếu không thể bảo vệ dữ liệu request theo chính sách, không mirror request đó; dùng synthetic data hoặc kiểm thử trong môi trường được phê duyệt.

### 6.5. Giữ tương thích dữ liệu trong suốt vòng đời phát hành

Dark launch, Canary và Shadow đều có thể chạy code mới trong khi Stable hoặc các consumer cũ vẫn tồn tại. Cần kiểm tra cả schema lẫn giá trị dữ liệu thực tế:

- **Expand:** thêm cột, field hoặc cấu trúc mới theo cách phiên bản hiện tại vẫn đọc/ghi được.
- **Migrate:** backfill hoặc chuyển đổi dữ liệu theo lô, có thể chạy lại và có kiểm tra invariant.
- **Contract:** chỉ xóa cấu trúc cũ sau khi không còn phiên bản, job, consumer hoặc đường rollback nào cần nó.

Với Canary, dữ liệu mới do candidate ghi phải được Stable hiểu nếu cần route trở lại. Với Shadow, không cho bản sao request ghi dữ liệu thật; nếu cần thử write path, dùng database/schema cô lập hoặc sandbox. Với Dark launch, flag tắt không ngăn migration do pipeline hoặc startup hook chạy, nên phải ghi rõ migration nào diễn ra trước khi bật tính năng.

| Cơ chế | Điều kiện dữ liệu cần chứng minh |
| --- | --- |
| Dark launch | Schema/config được chuẩn bị mà không kích hoạt hành vi nghiệp vụ ngoài dự kiến; flag off không làm code path mới ghi dữ liệu |
| Canary | Stable và Canary cùng đọc được dữ liệu trong cửa sổ overlap; side effect có idempotency và có thể đối soát |
| Shadow | Request được xử lý trên dữ liệu read-only/sandbox; không nhân đôi write, message hoặc giao dịch ngoài |

## 7. Kết hợp Dark Launch, Shadow và Canary theo trình tự

Ba cách có thể bổ trợ nhau:

~~~mermaid
flowchart TD
    A[Build và kiểm thử artifact] --> B[Dark launch: deploy, flag off]
    B --> C[Kiểm tra config, quyền, readiness]
    C --> D[Shadow: mirror request an toàn]
    D --> E[So sánh response, lỗi và latency]
    E --> F{Đạt tiêu chí?}
    F -- Chưa --> G[Giữ flag off, sửa candidate]
    G --> C
    F -- Đạt --> H[Canary: mở một phần traffic thật]
    H --> I[Quan sát lỗi, dữ liệu và business KPI]
    I --> J{Đạt guardrail?}
    J -- Không --> K[Đưa traffic về Stable, tắt flag]
    J -- Có --> L[Tăng dần phạm vi / hoàn tất phát hành]
~~~

Trình tự này không bắt buộc cho mọi release. Có thể bỏ shadow nếu không cần so sánh xử lý, hoặc bỏ dark launch nếu ứng dụng đơn giản. Chọn số bước theo mức rủi ro, loại thay đổi và khả năng quan sát.

### 7.1. Trách nhiệm của feature flag

Feature flag có thể:

- Ẩn tính năng sau khi deploy.
- Bật cho internal allowlist.
- Tắt nhanh code path gây lỗi.
- Kiểm soát phạm vi enablement theo tenant/cohort.

Feature flag không tự:

- Chuyển request giữa hai Deployment.
- Nhân bản request production.
- Ngăn side effect nếu code path vẫn chạy.
- Bảo đảm schema/data compatibility.
- Thay thế health checks hoặc traffic routing.

Flag cần có owner, default an toàn, audit log, expiry/removal plan và kiểm tra hành vi khi flag service unavailable. Tránh để cờ thử nghiệm tồn tại vô thời hạn và tạo nhiều nhánh logic không còn được quản lý.

### 7.2. Khi nào nên dừng từng cơ chế?

| Cơ chế | Điều kiện dừng | Hành động |
| --- | --- | --- |
| Dark launch | Pod/health/config lỗi, flag evaluation không an toàn hoặc side effect không mong muốn | Giữ flag off, cô lập code path, sửa cấu hình hoặc rollback artifact |
| Shadow | Tăng tải dependency, side effect, PII leak, response diff nghiêm trọng | Giảm mirror percentage về 0, tắt shadow backend, kiểm tra dữ liệu và log |
| Canary | 5xx/latency/business KPI vượt guardrail, lỗi dữ liệu hoặc payment | Đưa weight về 0/Stable, tắt flag nếu cần, đối soát side effect và quyết định rollback/roll forward |

## 8. Quan sát và tiêu chí kiểm chứng

### 8.1. Metrics cần tách theo vai trò

Gắn nhãn rõ:

- release ID, version, digest và config revision.
- track: stable, canary, shadow.
- feature flag/variant khi phù hợp.
- route, region và loại request.

Không dùng user ID, email, order ID hoặc request ID làm label metric có cardinality cao. Các định danh chi tiết nên nằm trong log/trace được kiểm soát.

### 8.2. Dashboard theo từng cơ chế

| Cơ chế | Metric trọng tâm | Bằng chứng cần có |
| --- | --- | --- |
| Dark launch | Pod Ready, startup, flag evaluation, config error, dependency health | Tính năng vẫn tắt với người dùng chung; nhóm nội bộ được phép mới bật |
| Canary | Traffic share, 5xx, timeout, p95/p99, CPU/request, business KPI | Request thật tới candidate; response candidate được trả; guardrail đạt |
| Shadow | Mirror rate, shadow request count, response diff, latency, resource, dependency load | Stable vẫn trả response chính; shadow response bị bỏ; side effect được chặn |

### 8.3. Tránh kết luận sai

- Không kết luận Canary an toàn khi chỉ nhìn metric tổng; tách stable/canary.
- Không kết luận Shadow không ảnh hưởng production khi chưa đo dependency load và side effect.
- Không kết luận Dark launch đã kiểm chứng hiệu năng nếu code path chưa nhận request đại diện.
- Không so sánh response diff nếu request đầu vào, config hoặc dependency khác nhau mà không ghi nhận.
- Không tăng traffic khi telemetry thiếu, stale hoặc sample size quá nhỏ.

## 9. Bài thực hành trên Kubernetes

**Bối cảnh:** dịch vụ orders có Stable v1 và candidate v2. Người học cần triển khai code mới, kiểm tra hành vi ẩn, mirror request và sau đó mở Canary trong namespace lab.

### Phần A – Dark launch

1. Deploy image v2 với feature flag new-checkout ở trạng thái off.
2. Xác nhận Pod Ready, đúng image digest, ConfigMap/Secret và ServiceAccount.
3. Gọi endpoint hiện tại và xác nhận response người dùng vẫn theo hành vi Stable.
4. Bật flag cho internal tenant trong môi trường lab.
5. Kiểm tra luồng mới, metrics và kill switch.

**Kết quả cần ghi:** flag state, cohort được bật, Pod health, config revision và response quan sát.

### Phần B – Shadow traffic

1. Tạo Service orders-shadow và backend candidate v2.
2. Cấu hình gateway/mesh mirror một tỷ lệ request tới shadow.
3. Giữ response chính từ Stable.
4. Tắt write, payment, email, queue consumer và scheduler ở shadow hoặc chuyển sang dependency sandbox/read-only.
5. So sánh status, semantic response fields, latency và lỗi.
6. Giảm mirror về 0 nếu tải hoặc side effect vượt ngưỡng.

**Kết quả cần ghi:** mirror percentage thực tế, response diff, dependency load, PII controls và bằng chứng side effect bị chặn.

### Phần C – Canary

1. Tạo Deployment canary với label track=canary.
2. Cấu hình weighted route ban đầu ở tỷ lệ nhỏ.
3. Xác nhận response Canary được trả cho request trong cohort.
4. Theo dõi error rate, p95/p99, resource và business KPI.
5. Tăng weight theo các gate đã định hoặc đưa về Stable khi lỗi vượt ngưỡng.
6. Kiểm tra dữ liệu do Canary ghi và khả năng rollback.

**Kết quả cần ghi:** traffic weight, request count, response source, health gate, business outcomes và quyết định promotion/rollback.

### Phần D – Phân loại tình huống

Với mỗi tình huống, xác định cơ chế phù hợp và phạm vi tác động:

1. Code đã deploy nhưng tính năng chưa bật cho người dùng.
2. Candidate nhận bản sao request, response không được trả.
3. 5% user thật nhận response từ phiên bản mới.
4. HPA tăng số Pod nhưng image và hành vi không đổi.
5. Hai biến thể giao diện được phân nhóm ổn định để đo conversion.

**Tiêu chí hoàn thành:** người học giải thích đúng sự khác nhau giữa dark launch, Canary và shadow traffic; xác định response nào có hiệu lực; kiểm soát side effect/dữ liệu; và lựa chọn được metric chứng minh mục tiêu của từng cơ chế.

## 10. Checklist trước khi bật hoặc nhân bản traffic

### Dark launch

- [ ] Artifact đã deploy nhưng flag mặc định ở trạng thái an toàn.
- [ ] Allowlist/internal cohort được xác thực ở server.
- [ ] Config, secret, dependency và quyền runtime đúng.
- [ ] Có owner, audit, kill switch và kế hoạch xóa flag.
- [ ] Side effect nền và worker đã được xác định.

### Canary

- [ ] Route đưa request thật tới đúng candidate.
- [ ] Response Canary được trả đúng cohort và được gắn nhãn version.
- [ ] Schema/data tương thích với Stable trong cửa sổ rollback.
- [ ] Error, latency, resource và business guardrail đã định nghĩa.
- [ ] Stable còn capacity và route rollback đã kiểm thử.

### Shadow traffic

- [ ] Response chính vẫn đến từ Stable; response shadow bị bỏ.
- [ ] Shadow không ghi database hoặc phát side effect production ngoài ý muốn.
- [ ] Payment, email, webhook, queue, scheduler và worker đã được cô lập.
- [ ] PII, token, cookie và request body được bảo vệ.
- [ ] Mirror percentage, concurrency, timeout và retry có giới hạn.
- [ ] Dashboard đo được response diff, latency và tải phụ thuộc.

**Ghi nhớ:** Dark launch kiểm soát việc bật hành vi sau khi code đã deploy; Canary cho một phần người dùng thật nhận response từ phiên bản mới; Shadow traffic cho candidate xử lý bản sao request nhưng giữ response chính từ Stable. Hãy chọn cơ chế theo hành vi cần kiểm chứng, xác định rõ side effect và dữ liệu, rồi mới mở rộng phạm vi.
