# Phân biệt phản hồi phục vụ người dùng với phản hồi chỉ dùng để đánh giá

> **Chương: Sao chép lưu lượng.** Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này giải thích traffic mirroring (shadow traffic): **request được sao chép sang phiên bản đang thử nghiệm để quan sát, nhưng response của bản sao không được dùng trả lời người dùng**.

## 1. Hai response có vai trò khác nhau

Trong một lần phát hành có traffic mirroring, một request thực tế có thể được gửi tới hai nơi:

- **Primary response:** phản hồi từ phiên bản đang phục vụ (Stable/Primary). Đây là response được router trả về cho client và quyết định trải nghiệm người dùng.
- **Shadow response:** phản hồi từ phiên bản nhận bản sao request (Shadow/Mirror). Response này chỉ phục vụ đo lường, kiểm thử và so sánh; router không dùng nó để trả lời client.

Ví dụ:

```text
                         +--> Stable v2.4 --> Primary response --> Client
Client --> Gateway ------|
                         +--> Shadow v2.5 --> Shadow response --> Metrics/log
                                                       |
                                                       +--> Không trả về Client
```

Giả sử client gửi yêu cầu tính phí đơn hàng. Stable v2.4 xử lý request và trả kết quả như bình thường. Gateway đồng thời sao chép request sang Shadow v2.5. Bản mới chạy logic tính phí và phát metric về kết quả, độ trễ, lỗi hoặc chênh lệch. Dù Shadow trả kết quả khác, response đó không thay thế response của Stable.

Đây là điểm phân biệt quan trọng:

| Đặc điểm | Primary response | Shadow response |
| --- | --- | --- |
| Nguồn | Phiên bản đang phục vụ | Phiên bản nhận request được sao chép |
| Người dùng nhận được? | Có | Không |
| Quyết định kết quả request | Có | Không |
| Mục tiêu | Phục vụ nghiệp vụ | Đánh giá phiên bản mới bằng traffic gần thực tế |
| Lỗi ảnh hưởng trực tiếp response client? | Có | Thông thường không, nhưng vẫn có thể ảnh hưởng gián tiếp qua tài nguyên/phụ thuộc dùng chung |
| Dùng làm bằng chứng release gate? | Có | Có thể, nhưng cần hiểu giới hạn của môi trường shadow |

Traffic mirroring thường được gọi là **shadow traffic** hoặc **request mirroring**. Nó cho phép quan sát cách phiên bản mới xử lý request thật mà chưa chuyển quyền phục vụ người dùng sang phiên bản đó.

## 2. Traffic mirroring khác Canary và weighted routing thế nào?

Ba cách này đều có thể đưa request tới phiên bản mới, nhưng response và tác động tới người dùng khác nhau:

| Cách triển khai | Request tới bản mới | Response bản mới có được trả cho user? | Mục tiêu chính |
| --- | --- | --- | --- |
| Weighted Canary | Một tỷ lệ request được định tuyến sang bản mới thay cho bản cũ | Có, với request được route sang bản mới | Kiểm tra bản mới trên một phần người dùng và traffic thật |
| Fixed cohort Canary | Request của nhóm user/tenant được gán cố định tới bản mới | Có, với cohort Canary | Giữ trải nghiệm nhất quán và đánh giá theo nhóm người dùng |
| Traffic mirroring | Bản sao request được gửi thêm tới bản mới, trong khi request gốc vẫn tới bản ổn định | Không; response shadow bị bỏ qua | Kiểm tra tương thích và hành vi xử lý trước khi chuyển traffic |

Ví dụ với 1.000 request:

- Weighted Canary 10%: khoảng 100 request đi tới phiên bản mới thay cho Stable; 100 response của bản mới được trả cho client.
- Mirroring 10%: request gốc vẫn đi tới Stable; khoảng 100 bản sao được gửi thêm tới Shadow; client vẫn nhận response từ Stable.
- Mirroring 100%: mọi request gốc được sao chép sang Shadow, nên backend Shadow có thể nhận tải gần bằng backend Stable nếu lưu lượng và điều kiện sao chép tương đương.

Không được gọi mirroring 10% là “10% user đang dùng phiên bản mới”. Người dùng vẫn được phục vụ bởi Stable. Mirroring cũng không chứng minh đầy đủ hành vi trải nghiệm người dùng vì response Shadow không đi qua toàn bộ đường trả lời client như một lần phục vụ thật.

## 3. Khi nào nên dùng traffic mirroring?

Mirroring phù hợp khi cần quan sát phiên bản mới với request gần thực tế nhưng chưa muốn trao quyền trả response cho bản mới:

- Thay đổi logic tìm kiếm, xếp hạng hoặc tính toán cần so sánh kết quả với phiên bản cũ.
- Nâng cấp runtime, framework, database driver hoặc thư viện serialization.
- Thay đổi query hoặc data access cần kiểm tra độ trễ và lỗi trên dữ liệu thực.
- Chuyển API contract, event mapping hoặc schema đọc dữ liệu.
- Kiểm tra năng lực xử lý và mức tiêu thụ CPU/RAM của phiên bản mới dưới mẫu traffic sản xuất.
- Đánh giá lỗi parse, timeout hoặc hành vi trên những tổ hợp request khó tái tạo bằng test tổng hợp.

Mirroring hữu ích nhất khi Shadow có thể chạy logic gần production nhưng được cô lập đủ để không gây side effect ngoài ý muốn. Nếu request làm thay đổi dữ liệu, phát thanh toán, gửi email hoặc tạo message, bản sao có thể lặp lại hành động. Phải thiết kế chế độ shadow an toàn trước khi bật.

### 3.1. Những việc mirroring không chứng minh được

Mirroring không tự chứng minh:

- Client sẽ nhận response đúng khi chuyển sang phiên bản mới.
- Thời gian phản hồi end-to-end của người dùng sẽ đạt SLO.
- Canary có đủ capacity khi thực sự nhận traffic và trả response.
- Session, cookie, retry, streaming và kết nối dài hoạt động giống production.
- Side effect của request được thực hiện đúng một lần.
- Database write của phiên bản mới tương thích với phiên bản cũ.
- Phiên bản mới hoạt động tốt khi nhận toàn bộ traffic.

Shadow thường đo thời gian xử lý ở backend mới, nhưng response không quay về client. Độ trễ đó không tương đương end-to-end latency. Khi cần đánh giá trải nghiệm, phải có Canary thực sự phục vụ một nhóm request sau khi shadow test đạt.

## 4. Response Shadow được dùng để làm gì?

Vì Shadow response không trả cho client, nhóm cần chủ động thu thập bằng chứng từ phía Shadow:

1. **Kết quả xử lý:** trạng thái thành công/lỗi, mã nghiệp vụ, loại exception.
2. **Độ trễ:** thời gian xử lý backend, thời gian truy vấn database và downstream.
3. **Tài nguyên:** CPU, memory, GC, connection pool, thread, queue.
4. **So sánh kết quả:** kết quả logic mới so với kết quả Primary, sau khi chuẩn hóa các field không ổn định.
5. **Tương thích:** request được parse, validate và xử lý mà không lỗi schema hoặc permission.
6. **Dữ liệu:** các invariant đọc được, không ghi sai hoặc phát sinh side effect ngoài dự kiến.

Proxy mirroring thông thường bỏ response Shadow và không tự so sánh payload với Primary. Nếu cần response diff, ứng dụng hoặc một lớp kiểm thử riêng phải ghi nhận hai kết quả, chuẩn hóa chúng và tạo báo cáo so sánh. Không nên lưu toàn bộ response thô nếu có dữ liệu cá nhân, token hoặc thông tin nhạy cảm.

### 4.1. So sánh kết quả một cách có ý nghĩa

Giả sử hai phiên bản tính tổng tiền đơn hàng:

| Field | Stable response | Shadow response | Cách đánh giá |
| --- | --- | --- | --- |
| `order_id` | `ORD-1001` | `ORD-1001` | Phải khớp |
| `currency` | `VND` | `VND` | Phải khớp |
| `subtotal` | 100.000 | 100.000 | Phải khớp |
| `discount` | 10.000 | 12.000 | Cần giải thích khác biệt theo rule mới |
| `total` | 90.000 | 88.000 | So với expected business rule |
| `generated_at` | timestamp A | timestamp B | Có thể bỏ qua khi diff |
| `request_id` | ID gốc | ID bản sao | Chuẩn hóa trước khi so sánh |

Không phải mọi khác biệt đều là lỗi. Cần phân loại:

- Field phải bằng nhau theo contract.
- Field được phép khác do thuật toán mới.
- Field không ổn định như timestamp, trace ID, random token.
- Field nhạy cảm không được ghi vào log/diff.
- Field chỉ xuất hiện ở phiên bản mới và cần xác minh consumer cũ.

Response diff nên tạo thống kê theo loại sai khác và mức độ nghiêm trọng, không chỉ lưu hai JSON rồi yêu cầu người vận hành đọc thủ công.

## 5. Rủi ro lớn nhất: request bị thực thi hai lần

Mirroring sao chép request, không tự hiểu ý nghĩa nghiệp vụ. Nếu request gốc tạo đơn hàng và request shadow cũng chạy lệnh insert, hệ thống có thể tạo hai đơn. Nếu cả hai gọi payment provider, khách hàng có thể bị tính phí hai lần.

Các side effect cần nhận diện:

| Side effect | Rủi ro khi mirror | Biện pháp |
| --- | --- | --- |
| Ghi database | Duplicate row, ghi đè, thay đổi dữ liệu production | Read-only account, database clone/snapshot, chặn write path |
| Thanh toán/refund | Tính phí hoặc hoàn tiền hai lần | Stub/mock provider, sandbox credential, chặn outbound |
| Email/SMS/push | Gửi thông báo trùng cho người dùng | Tắt sender hoặc chuyển sang sink test |
| Queue/event | Phát message trùng và kích hoạt consumer | Không publish production topic; dùng broker/topic riêng |
| Webhook/API bên ngoài | Gọi đối tác hai lần | Egress policy, mock server, idempotency ở môi trường test |
| File/object storage | Ghi đè, xóa hoặc tạo file trùng | Bucket/prefix cô lập, quyền chỉ đọc |
| Scheduler/job | Chạy tác vụ nền trùng | Tắt scheduler trong Shadow |
| Audit/analytics | Ghi nhận hai lần một sự kiện | Gắn nhãn shadow và loại khỏi số liệu nghiệp vụ |

### 5.1. Các mẫu an toàn

**Read-only shadow:** Shadow chỉ đọc dữ liệu, không được phép ghi vào database hoặc hệ thống ngoài. Đây là lựa chọn đơn giản khi mục tiêu là kiểm tra parse, query và tính toán.

**Isolated data copy:** Shadow dùng database clone/snapshot hoặc bản sao đã khử định danh. Cách này giúp thử write path mà không ảnh hưởng production, nhưng dữ liệu có thể không phản ánh đúng trạng thái mới nhất.

**Stubbed side effects:** Shadow chạy logic ứng dụng nhưng các thao tác payment, email, webhook và queue được thay bằng stub/sink an toàn. Phải xác nhận không có đường egress nào bỏ qua stub.

**Shadow mode trong ứng dụng:** Code nhận biết request shadow và chỉ chạy logic tính toán, không commit hoặc phát side effect. Cờ này phải được xác thực từ gateway đáng tin cậy; không tin header do client gửi.

Không nên chỉ dựa vào một header `X-Shadow: true` mà bất kỳ client nào cũng có thể tự đặt. Gateway cần xóa header inbound, sau đó tạo metadata nội bộ được xác thực hoặc dùng route/service identity riêng.

### 5.2. Khi cần kiểm thử write path

Nếu mục tiêu là kiểm tra migration hoặc write logic, dùng môi trường dữ liệu riêng và bản sao được kiểm soát. Có thể ghi vào shadow database rồi so sánh kết quả với Primary mà không tạo side effect production. Nếu buộc phải đọc dữ liệu production, cấp quyền read-only và chặn các đường ghi ở cả database lẫn downstream.

Đừng cho rằng transaction rollback tự động là đủ: trigger, sequence, external call, queue publish hoặc stored procedure có thể tạo side effect không được hoàn tác cùng transaction.

## 6. Dữ liệu nhạy cảm và quyền truy cập

Traffic mirroring có thể sao chép body, header, cookie, authorization token và thông tin định danh. Bản Shadow vì vậy có thể tiếp nhận dữ liệu nhạy cảm giống request gốc.

Trước khi bật, cần:

- Xác định dữ liệu nào sẽ được sao chép: path, query, header, body, file upload.
- Loại bỏ hoặc token hóa authorization header, cookie và thông tin bí mật nếu không cần.
- Mask PII theo policy; dùng dữ liệu synthetic khi có thể.
- Mã hóa traffic và giới hạn network path tới Shadow.
- Cấp quyền tối thiểu cho service account và database identity của Shadow.
- Không ghi payload thô vào log, trace hoặc response diff mặc định.
- Đặt retention ngắn và audit quyền truy cập.
- Xác định vùng lưu trữ và quy tắc dữ liệu xuyên biên giới nếu áp dụng.

Nếu không thể loại bỏ dữ liệu nhạy cảm mà vẫn kiểm tra được hành vi, cần phê duyệt đúng quy trình nội bộ trước khi mirror. Không sao chép toàn bộ production traffic chỉ vì cấu hình router cho phép.

## 7. Tải bổ sung và tác động tới Stable

Mirroring làm tăng công việc xử lý. Nếu Shadow nhận 100% bản sao, backend mới có thể cần xử lý thêm lượng request gần bằng traffic của Primary. Khi hai backend dùng chung database, cache hoặc downstream, Shadow có thể làm tăng tải lên dependency và ảnh hưởng chính Stable.

Ví dụ:

| Mirror rate | Request gốc | Request Shadow kỳ vọng | Tổng request ứng dụng xử lý |
| ---: | ---: | ---: | ---: |
| 0% | 100.000 | 0 | 100.000 |
| 5% | 100.000 | 5.000 | 105.000 |
| 10% | 100.000 | 10.000 | 110.000 |
| 50% | 100.000 | 50.000 | 150.000 |
| 100% | 100.000 | 100.000 | 200.000 |

Đây là số request lý thuyết nếu mỗi request được sao chép một lần và không tính retry. Chi phí thực tế còn tùy kích thước payload, thời gian xử lý, cache, query, connection pool và side effect.

### 7.1. Bắt đầu với tỷ lệ nhỏ

Một kế hoạch an toàn thường:

1. Chạy smoke/synthetic test trên Shadow.
2. Bắt đầu mirror 1–5% traffic.
3. Theo dõi CPU, memory, database query, connection pool và error rate của Stable.
4. Tăng lên 10%, 25% hoặc cao hơn khi đủ capacity.
5. Chỉ mirror 100% nếu có ngân sách tài nguyên và side effect được cô lập.

Tỷ lệ phải dựa trên tải thực tế và giới hạn dependency. 10% request lớn có body 20 MB có thể tốn tài nguyên hơn nhiều so với 10% request nhỏ.

### 7.2. Shadow failure có thể gây ảnh hưởng gián tiếp

Thông thường, Shadow response không được trả về client và lỗi Shadow không làm thay đổi response Primary. Nhưng Shadow vẫn có thể:

- Chiếm CPU/memory trên cùng node và gây throttling.
- Dùng hết database connection pool hoặc giới hạn query.
- Làm tăng cache miss hoặc evict dữ liệu Stable.
- Gọi downstream dùng chung và vượt rate limit.
- Tạo queue backlog hoặc contention trên storage.
- Gây network congestion.

Vì vậy cần giới hạn resource requests/limits, connection pool, concurrency và egress của Shadow. Theo dõi cả Stable để phát hiện tác động chéo. Không coi “response bị bỏ qua” là “không có rủi ro”.

## 8. Cấu hình traffic mirroring trên Istio

Kubernetes Service tiêu chuẩn không có trường weighted mirror tích hợp. Một service mesh hoặc gateway có thể thực hiện request mirroring. Ví dụ sau dùng Istio VirtualService: request gốc được gửi tới Stable, một phần request được mirror sang Shadow.

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: orders-api
  namespace: production
spec:
  hosts:
    - orders-api
  http:
    - route:
        - destination:
            host: orders-api-stable
            port:
              number: 8080
          weight: 100
      mirror:
        host: orders-api-shadow
        port:
          number: 8080
      mirrorPercentage:
        value: 10.0
```

Ý nghĩa:

- `route` gửi request gốc tới Stable với weight 100.
- `mirror` khai báo đích nhận bản sao request.
- `mirrorPercentage` giới hạn tỷ lệ request được mirror, ở đây là 10%.
- Response của Shadow không được dùng làm response trả về client; client nhận kết quả từ Stable.

Đây là ví dụ cấu hình cho HTTP routing của Istio. Cần xác minh API version, gateway/sidecar, destination service, port, subset và quyền truy cập theo phiên bản Istio đang chạy. Không áp dụng nguyên xi cho TCP hoặc mọi loại protocol.

### 8.1. Cô lập Shadow bằng Service và Deployment riêng

Có thể tạo Service riêng cho Shadow để dễ áp dụng policy và theo dõi:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api-shadow
  namespace: production
spec:
  selector:
    app: orders-api
    track: shadow
  ports:
    - name: http
      port: 8080
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api-shadow
  namespace: production
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
      track: shadow
  template:
    metadata:
      labels:
        app: orders-api
        track: shadow
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api:2.5.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SHADOW_MODE
              value: "true"
```

Biến `SHADOW_MODE` chỉ là ví dụ; ứng dụng phải thực sự thực thi chế độ an toàn. Cần cấu hình NetworkPolicy, ServiceAccount, database permission và downstream stub riêng. Nếu Shadow dùng chung database production, nên giới hạn read-only khi mục tiêu chỉ là đánh giá logic đọc.

### 8.2. Tắt mirror và xác minh

Khi kết thúc thử nghiệm hoặc phát hiện tác động bất lợi, xóa phần cấu hình mirror hoặc đặt tỷ lệ về 0 theo cách được controller hỗ trợ. Ví dụ cập nhật VirtualService bằng manifest đã review:

```yaml
      mirror:
        host: orders-api-shadow
        port:
          number: 8080
      mirrorPercentage:
        value: 0.0
```

Sau khi áp dụng, xác minh:

- Request mới không còn tới Shadow.
- Active request/connection trên Shadow đã drain.
- Worker/scheduler Shadow không tiếp tục chạy.
- Không có queue hoặc side effect bị phát sinh.
- Tải Stable và các dependency đã trở lại mức bình thường.

Không xóa Deployment ngay nếu cần giữ log hoặc điều tra. Khi đã thu thập đủ bằng chứng, có thể scale down và dọn cấu hình theo quy trình.

## 9. Phân biệt lỗi Primary và lỗi Shadow trong quan sát

Metric và log phải có nhãn vai trò:

- `traffic_role=primary`
- `traffic_role=shadow`
- `release_version=2.4.0` hoặc `2.5.0`
- `mirror_policy=10pct` hoặc policy revision

Tên label cần tuân theo quy ước telemetry hiện tại. Tránh đưa user ID, raw request ID hoặc dữ liệu nhạy cảm vào label có cardinality cao.

| Quan sát | Diễn giải |
| --- | --- |
| Primary thành công, Shadow lỗi | User vẫn nhận response Primary; bản mới có vấn đề cần điều tra |
| Primary lỗi, Shadow thành công | User vẫn nhận lỗi từ Primary; Shadow success không tự cứu request |
| Cả hai thành công, response khác | Cần so sánh business rule và expected behavior |
| Shadow latency cao nhưng Primary ổn định | Có thể do code mới hoặc tài nguyên Shadow; cần xác định nguyên nhân |
| Primary latency tăng khi bật mirror | Có thể Shadow cạnh tranh tài nguyên hoặc downstream dùng chung |
| Không có metric Shadow | Không đủ bằng chứng; kiểm tra route, telemetry và sampling |

### 9.1. Tách response diff khỏi response path

Nếu muốn so sánh response:

1. Correlate Primary và Shadow bằng một correlation ID nội bộ.
2. Thu kết quả đã chuẩn hóa từ hai phiên bản.
3. Loại bỏ timestamp, random ID và field không ổn định.
4. Mask dữ liệu cá nhân/secret.
5. Tạo diff theo field và mức độ nghiêm trọng.
6. Lưu summary/metric; chỉ lưu payload mẫu nếu policy cho phép.

Đừng thay response Primary bằng Shadow chỉ vì Shadow trả kết quả nhanh hơn hoặc có ít lỗi hơn trong một lần thử. Việc chuyển response cho user là một bước Canary/traffic cutover riêng, cần release gate và khả năng rollback.

## 10. Giới hạn của request mirroring

| Giới hạn | Tác động |
| --- | --- |
| Request bị sao chép bất đồng bộ/best-effort tùy proxy | Shadow có thể không nhận mọi request; không dùng để chứng minh tỷ lệ tuyệt đối |
| Response Shadow bị bỏ qua | Không đo được trải nghiệm end-to-end của user từ response đó |
| Streaming và kết nối dài | Không phải mọi proxy đều mirror đầy đủ semantics của stream |
| Request body lớn | Tăng network, memory và buffer pressure |
| Authentication/authorization | Shadow có thể thiếu context hoặc nhận token không phù hợp |
| Side effect | Request có thể thực hiện hành động trùng |
| Shared dependencies | Shadow có thể gây ảnh hưởng tới Stable |
| Sampling | Nhóm request được mirror có thể không đại diện nếu sampling không đúng |
| Data freshness | Shadow và Stable có thể đọc trạng thái khác nhau do thời điểm hoặc replica lag |

Traffic mirroring là bằng chứng bổ sung, không thay thế unit/integration/contract test, load test, security test hoặc Canary phục vụ người dùng.

## 11. Quy trình bật, quan sát và tắt traffic mirroring

### Giai đoạn A — Chuẩn bị

1. Xác định mục tiêu: kiểm tra parse, logic, latency, query hay response diff.
2. Xác định endpoint và tỷ lệ mirror; tránh bật toàn bộ traffic ngay từ đầu.
3. Xác nhận request được phép sao chép và xử lý dữ liệu nhạy cảm.
4. Chặn side effect: read-only DB, mock provider, queue riêng, tắt scheduler.
5. Dự trù CPU/RAM/network/connection và giới hạn Shadow.
6. Thiết lập metric tách Primary/Shadow và correlation ID.
7. Xác định điều kiện pause/tắt mirror và người trực.

### Giai đoạn B — Bật ở tỷ lệ nhỏ

1. Triển khai Shadow với artifact digest và cấu hình đã kiểm tra.
2. Chạy smoke test trực tiếp trên Shadow.
3. Bật mirror ở mức 1–5%.
4. Xác minh request gốc vẫn đi tới Primary và response client đến từ Primary.
5. Xác minh Shadow nhận request bản sao và response không đi tới client.
6. Kiểm tra side effect, database permission và egress.

### Giai đoạn C — Tăng tỷ lệ

1. Theo dõi Shadow error rate, latency và resource.
2. Theo dõi Primary để phát hiện tác động chéo.
3. So sánh response/result đã chuẩn hóa.
4. Kiểm tra request mẫu theo endpoint/region/cohort.
5. Tăng tỷ lệ khi đủ mẫu và capacity.
6. Dừng hoặc giảm mirror nếu Shadow làm ảnh hưởng Stable.

### Giai đoạn D — Kết thúc

1. Tắt mirror hoặc chuyển sang Canary thực sự nếu bằng chứng đạt yêu cầu.
2. Xác minh không còn request mới tới Shadow.
3. Drain connection và dừng tác vụ nền.
4. Tổng hợp kết quả, sai khác, lỗi và giới hạn thử nghiệm.
5. Lưu release metadata và quyết định tiếp theo.

## 12. Bài thực hành: kiểm tra phiên bản tính phí mới

### Bối cảnh

`billing-api` Stable v4.2 đang phục vụ 100% request tính phí. Nhóm phát triển phiên bản Shadow v4.3 thay đổi cách áp dụng chiết khấu. Muốn dùng traffic thật để so sánh kết quả trước khi cho một nhóm khách hàng dùng bản mới.

Yêu cầu:

- Stable tiếp tục trả response cho toàn bộ người dùng trong giai đoạn mirror.
- Shadow chỉ tính kết quả, không tạo invoice, không capture payment và không phát event production.
- Bắt đầu mirror 5%, có thể tăng lên 20% nếu an toàn.
- So sánh tổng tiền, currency, discount và lỗi nghiệp vụ.
- Không ghi raw payment token hoặc thông tin cá nhân vào log.

Thông tin đo sau 10 phút ở mức mirror 5%:

| Chỉ số | Primary v4.2 | Shadow v4.3 |
| --- | ---: | ---: |
| Request xử lý | 50.000 | 2.480 |
| Error rate | 0,15% | 0,8% |
| p95 backend latency | 120 ms | 190 ms |
| CPU trung bình | 42% | 61% |
| Kết quả tổng tiền khác biệt | — | 37 request |
| Payment capture | 50.000 giao dịch theo luồng chính | 0 |

### Nhiệm vụ

1. Giải thích vì sao client vẫn nhận response từ v4.2 dù v4.3 đã xử lý bản sao.
2. Quyết định có tăng mirror lên 20% không.
3. Phân loại 37 response khác biệt và xác định field nào phải khớp.
4. Xác minh Shadow không thể gọi payment provider hoặc phát event production.
5. Đề xuất metric và điều kiện dừng.
6. Xác định bằng chứng cần có trước khi chuyển từ mirroring sang Canary.

### Gợi ý lời giải

Chưa nên tăng mirror vì Shadow error rate cao hơn Primary và có 37 kết quả tính tiền khác biệt chưa được giải thích. Response user vẫn đến từ v4.2 vì router giữ Primary route 100%; Shadow chỉ nhận bản sao và response bị bỏ qua. Cần phân loại sai khác theo rule chiết khấu, currency, làm tròn và dữ liệu đầu vào; kiểm tra xem khác biệt là thay đổi có chủ đích hay lỗi tính tiền.

Xác minh bằng quyền database read-only, egress policy chặn payment provider, queue/topic riêng hoặc không có quyền publish, và test rằng Shadow mode không gọi side effect. Chỉ tăng mirror khi error rate/latency ổn định, sai khác đã được giải thích, tài nguyên đủ và không ảnh hưởng Primary. Trước Canary, cần kiểm tra tương thích dữ liệu ghi, session/API contract và khả năng rollback; Canary sẽ trả response v4.3 cho một phần người dùng nên yêu cầu release gate chặt hơn.

## 13. Checklist nghiệm thu traffic mirroring

### Response path

- [ ] Request gốc vẫn đi tới Primary.
- [ ] Client nhận response từ Primary.
- [ ] Shadow response bị bỏ qua và không thay đổi response client.
- [ ] Metric/log phân biệt primary và shadow.
- [ ] Response diff có chuẩn hóa và correlation ID phù hợp.

### An toàn dữ liệu và side effect

- [ ] Shadow không capture payment hoặc gửi thông báo thật.
- [ ] Database permission đúng mục tiêu (read-only hoặc data copy).
- [ ] Queue, event, webhook và scheduler được cô lập.
- [ ] Header/cookie/token/PII được lọc hoặc bảo vệ.
- [ ] Egress và service account theo nguyên tắc quyền tối thiểu.

### Capacity và quan sát

- [ ] Mirror rate bắt đầu nhỏ và có thể điều chỉnh/tắt nhanh.
- [ ] Resource Shadow được giới hạn.
- [ ] Primary không bị tăng latency/error do shared dependency.
- [ ] Theo dõi request volume, error, latency, CPU, memory và connection pool.
- [ ] Sampling đủ đại diện cho endpoint và loại traffic cần kiểm tra.

### Kết thúc

- [ ] Tắt mirror và xác minh route đã cập nhật.
- [ ] Drain kết nối, dừng worker và scheduler Shadow.
- [ ] Tổng hợp sai khác và giới hạn của thử nghiệm.
- [ ] Chỉ chuyển sang Canary khi đã có release gate và rollback plan riêng.

## Ghi nhớ

Traffic mirroring gửi một bản sao request tới phiên bản thử nghiệm. **Primary response tiếp tục phục vụ người dùng; Shadow response chỉ dùng để quan sát và đánh giá.** Vì vậy, mirroring giúp kiểm tra code mới bằng traffic gần production mà chưa chuyển quyền trả lời cho nó.

Muốn dùng an toàn, phải ngăn side effect trùng lặp, bảo vệ dữ liệu nhạy cảm, giới hạn tải Shadow và theo dõi tác động lên Stable. Response Shadow có thể giúp phát hiện lỗi hoặc khác biệt nghiệp vụ, nhưng không tự chứng minh trải nghiệm end-to-end hay khả năng phục vụ toàn bộ traffic. Khi bằng chứng đạt yêu cầu, nhóm mới chuyển sang Canary hoặc cutover theo release gate riêng.
