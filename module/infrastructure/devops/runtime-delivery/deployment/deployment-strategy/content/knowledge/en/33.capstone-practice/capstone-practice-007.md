# Sao chép lưu lượng thử nghiệm mà không tạo ghi dữ liệu hoặc thông báo lặp

> **Chương: Thực hành tổng hợp.** Trong module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Capstone này xây dựng một luồng shadow traffic cho candidate, kiểm chứng response và tải thực tế nhưng bảo đảm candidate không ghi vào dữ liệu production, không phát event production và không gửi thông báo trùng.

## 1. Mục tiêu capstone

Một nhóm đang chuẩn bị phát hành **orders-api** phiên bản 3.2.0. Blue v3.1.0 vẫn phục vụ người dùng. Nhóm muốn gửi một phần request production sang Green để so sánh hành vi trước khi quyết định Canary hoặc cutover.

Yêu cầu:

- Người dùng tiếp tục nhận response từ Blue trong giai đoạn shadow.
- Green nhận bản sao của request được chọn và xử lý để tạo kết quả so sánh.
- Response của Green không được trả cho người dùng.
- Green không được ghi dữ liệu vào production database.
- Green không được tạo production outbox/event, publish message hoặc chạy job gây side effect.
- Green không được gửi email, SMS, webhook, push notification hoặc gọi payment provider thật.
- Có thể dừng shadow ngay khi tải hoặc hành vi candidate vượt guardrail.
- Có bằng chứng xác nhận không có write hoặc notification trùng.

Đây là bài thực hành tổng hợp về routing, isolation, data compatibility, security, observability, capacity và recovery. Hoàn thành bài cần có cấu hình, kế hoạch kiểm chứng và báo cáo bằng chứng, không chỉ bật một rule mirror.

### 1.1. Kết quả cần đạt

Sau capstone, người học có thể:

1. Phân biệt shadow traffic với Canary và replay.
2. Thiết kế đường request để response stable vẫn là response duy nhất gửi cho client.
3. Phân loại request an toàn để mirror và request có side effect.
4. Cô lập candidate bằng identity, database permission và network policy.
5. Chặn ghi production, event publish và notification ở nhiều lớp.
6. So sánh kết quả stable/candidate bằng request/trace correlation.
7. Đặt giới hạn RPS, concurrency, observation window và stop condition.
8. Diễn tập pause, cleanup và bước chuyển sang Canary có approval.

## 2. Shadow traffic hoạt động như thế nào?

Shadow traffic (traffic mirroring) sao chép request tới một candidate trong khi request gốc vẫn được xử lý bởi stable. Candidate xử lý bản sao để nhóm quan sát kết quả, nhưng response của candidate bị bỏ qua; client nhận response từ stable.

~~~text
                        +--------------------+
Client ----------------> Ingress / Gateway   |
                        +---------+----------+
                                  |
                     Original request
                                  |
                                  v
                         +----------------+
                         | Blue / Stable  |
                         | v3.1.0         |
                         +-------+--------+
                                 |
                                 v
                         Response to client

                         Mirror copy
                              |
                              v
                    +----------------------+
                    | Green / Candidate    |
                    | v3.2.0 SHADOW MODE   |
                    +----------+-----------+
                               |
                    Compare / audit result
                               |
                               v
                      Discard candidate
                         response
~~~

Shadow có thể cho biết candidate xử lý payload thực tế ra sao, nhưng không chứng minh candidate an toàn để phục vụ người dùng. Candidate có thể chạy code thật và tạo side effect thật nếu không được cô lập.

### 2.1. Shadow không phải Canary

| Thuộc tính | Shadow traffic | Canary |
| --- | --- | --- |
| Ai nhận response? | Client nhận response stable | Một phần client nhận response candidate |
| Candidate nhận request? | Bản sao của request gốc | Request được route thật tới candidate |
| Response candidate | Bị bỏ qua | Được trả cho client |
| Side effect | Phải chặn hoặc cô lập | Có thể tạo side effect nghiệp vụ thật theo thiết kế |
| Mục tiêu | So sánh hành vi và tải trước khi promotion | Kiểm chứng candidate trên một phần người dùng thật |
| Rủi ro chính | Tăng tải, lộ dữ liệu, duplicate side effect | Ảnh hưởng người dùng, dữ liệu và giao dịch thật |

Không gọi một luồng là Canary chỉ vì candidate nhận 5% request. Nếu 5% đó là bản sao và response vẫn đến từ Blue, đó là shadow. Nếu 5% request được route tới Green và Green trả response cho người dùng, đó là Canary.

### 2.2. Shadow khác replay

- **Shadow:** request đang đi vào hệ thống được sao chép gần thời điểm xử lý.
- **Replay:** một tập event/request đã lưu được phát lại vào thời điểm khác.

Replay có thể tạo side effect lần nữa nếu consumer không idempotent. Shadow cũng có nguy cơ side effect vì candidate chạy code; cả hai đều cần data isolation và kiểm soát quyền.

## 3. Kiến trúc capstone

Mô hình đề xuất:

- Blue: **orders-api** v3.1.0, đang nhận traffic production.
- Green: **orders-api-shadow** v3.2.0, chỉ nhận mirror request.
- Gateway: giữ route chính tới Blue, chỉ mirror loại request được phép.
- Shadow database access: read-only replica hoặc snapshot có dữ liệu đã được giảm nhạy cảm.
- Shadow write sink: database/schema riêng nếu bài test cần mô phỏng write.
- Notification sink: fake provider hoặc sandbox riêng.
- Event sink: broker/topic riêng; candidate không có quyền publish production.
- Observability: release ID, request ID, trace ID và shadow marker.

~~~text
                        Production ingress
                               |
                  +------------+------------+
                  |                         |
             Original path              Mirror copy
                  |                         |
                  v                         v
             Blue v3.1                 Green v3.2
             Stable                   Shadow-only
                  |                         |
                  v                         +----> Read-only DB replica
          Production database              |
          and real providers                +----> Shadow audit store
                  |                         |
                  |                         +----> Fake notification sink
                  |                         |
                  |                         +----> Shadow event sink
                  |
          Real business effects
          only from stable path
~~~

Green không được dùng cùng production writer credential, notification credential, event publisher credential hoặc runtime identity với Blue. Chỉ tách Deployment mà dùng chung mọi quyền thì chưa tạo ra isolation.

## 4. Xác định request nào được phép mirror

Không nên mirror mọi request ngay từ đầu. Hãy phân loại theo method, endpoint và side effect.

| Request | Mặc định | Lý do |
| --- | --- | --- |
| **GET /orders/{id}** | Có thể mirror sau khi redaction và read-only isolation đạt | Đọc dữ liệu; vẫn có thể gây tải và lộ PII |
| **GET /catalog/{id}** | Thường phù hợp | Read path; kiểm tra cache và origin load |
| **HEAD /health** | Không cần mirror thường xuyên | Có thể dùng health check riêng |
| **POST /orders** | Không mirror mặc định | Có thể tạo order, reserve inventory, publish event |
| **POST /payments** | Cấm mirror production request | Có thể charge tiền hoặc tạo payment intent |
| **PATCH /orders/{id}** | Không mirror mặc định | Có thể thay đổi trạng thái |
| **DELETE /orders/{id}** | Không mirror mặc định | Có thể xóa dữ liệu hoặc phát thông báo |
| **POST /notifications** | Cấm mirror production request | Có thể gửi email/SMS/push trùng |

### 4.1. Read-only không đồng nghĩa không có side effect

Một endpoint GET vẫn có thể:

- Ghi access/audit event vào database.
- Cập nhật last-viewed hoặc counter.
- Gọi service tính phí hoặc cập nhật trạng thái.
- Làm cache fill, refresh token hoặc tạo session.
- Gửi analytics event.

Kiểm tra call graph và dependency thực tế. Phân loại theo hành vi, không chỉ theo HTTP method.

### 4.2. Với write request cần kiểm thử logic

Nếu muốn kiểm tra candidate xử lý POST, PATCH hoặc DELETE, chỉ thực hiện khi có đủ các lớp bảo vệ:

1. Candidate chạy **SHADOW_MODE** hoặc chế độ dry-run được thiết kế rõ.
2. Database production được cấp quyền đọc cần thiết, không có quyền ghi.
3. Write path đi vào sandbox/isolated store nếu cần kiểm thử persistence.
4. Event/outbox đi vào shadow sink riêng.
5. Notification/payment/webhook dùng fake provider hoặc sandbox.
6. Network policy chặn đường tới production write endpoint.
7. Có test chứng minh không side effect khi code gặp lỗi hoặc nhánh ngoại lệ.

Nếu không thể chứng minh các điều kiện trên, loại write request khỏi mirror. Không dùng một header **X-Shadow-Mode** làm biện pháp bảo vệ duy nhất.

## 5. Các invariant an toàn bắt buộc

Trước khi bật mirror, nhóm phải thống nhất các invariant sau:

### Invariant A — Stable là nguồn response duy nhất

Response của Blue được trả về client. Response Green không được ghi đè, merge hoặc retry vào client response path.

### Invariant B — Candidate không có quyền ghi production

Database identity của Green không có INSERT, UPDATE, DELETE, schema migration hoặc quyền gọi procedure có side effect trên production database. Nếu dùng replica, replica phải thực sự read-only theo cấu hình database.

### Invariant C — Candidate không phát thông báo thật

Green không có credential và network path để gọi email, SMS, push, webhook, payment hoặc notification provider production.

### Invariant D — Candidate không publish production event

Không có quyền publish production topic/queue, không được tạo production outbox record. Nếu cần kiểm tra event output, dùng shadow broker/topic riêng.

### Invariant E — Mirror được nhận diện và truy vết

Mỗi bản sao có marker nội bộ, request ID/correlation ID và release ID. Marker phải được gateway tin cậy tạo hoặc xác thực; client không được tự gắn để vượt policy.

### Invariant F — Có giới hạn và kill switch

Có maximum mirror percentage, RPS/concurrency cap, observation window, timeout và thao tác dừng nhanh.

### Invariant G — Dữ liệu được bảo vệ

Payload được tối thiểu hóa/redact, không chuyển credential không cần thiết và có retention rõ.

Không bật mirror nếu một invariant quan trọng chưa được kiểm chứng. “Candidate code đã hứa không ghi” không thay thế database permission và network control.

## 6. Cô lập candidate ở lớp ứng dụng

Candidate nên có execution mode riêng, ví dụ:

- **NORMAL:** xử lý nghiệp vụ và side effect theo production contract.
- **SHADOW:** tính toán/validate/đọc dữ liệu nhưng không tạo side effect production.
- **SANDBOX:** ghi vào dữ liệu thử nghiệm và gọi provider giả lập.

Không nên dùng một biến môi trường chung cho cả shadow và sandbox nếu hai mode có quyền khác nhau.

### 6.1. Pseudocode cho shadow execution

~~~typescript
type ExecutionMode = "normal" | "shadow" | "sandbox";

async function handleOrderRequest(request, dependencies) {
  const mode: ExecutionMode = dependencies.executionMode;

  const input = validateRequest(request);
  const currentOrder = await dependencies.orderReader.find(input.orderId);
  const decision = calculateOrderDecision(input, currentOrder);

  if (mode === "shadow") {
    await dependencies.shadowAudit.record({
      requestId: request.id,
      releaseId: dependencies.releaseId,
      decision,
      comparedAt: new Date().toISOString()
    });

    return {
      mode: "shadow",
      decision
    };
  }

  if (mode === "sandbox") {
    await dependencies.sandboxOrderStore.save(decision);
    await dependencies.fakeEventSink.publish(decision);
    await dependencies.fakeNotificationSink.record(decision);
    return { mode: "sandbox", decision };
  }

  await dependencies.orderWriter.save(decision);
  await dependencies.eventPublisher.publish(decision);
  await dependencies.notificationProvider.send(decision);
  return { mode: "normal", decision };
}
~~~

Đây là pseudocode minh họa ranh giới dependency, không phải implementation production hoàn chỉnh. Ứng dụng thực tế cần xử lý transaction, retry, idempotency, error handling và authorization.

Trong SHADOW, code có thể tính quyết định nhưng không gọi writer, event publisher hoặc notification provider production. **shadowAudit** phải ghi vào nơi lưu riêng; không được dùng chung production outbox hoặc bảng nghiệp vụ nếu nó tạo write production.

### 6.2. Đặt side effect sau một ranh giới dependency

Không rải điều kiện shadow mode ở hàng chục nơi không có test. Đưa các hành động có side effect qua adapter/interface:

- OrderWriter
- PaymentGateway
- EventPublisher
- NotificationProvider
- WebhookClient
- InventoryReservation
- OutboxRepository

Trong shadow mode, inject adapter không có quyền production hoặc adapter chỉ ghi vào sandbox. Cần kiểm tra mọi đường gọi gián tiếp, background task, callback và error handler.

### 6.3. Không tin header do client tự gửi

Header như **X-Shadow-Mode: true** có thể bị client giả mạo. Gateway phải loại bỏ header trùng do client gửi, sau đó chỉ tạo marker nội bộ cho request được mirror. Candidate còn phải xác minh workload identity hoặc trust boundary phù hợp.

Marker chỉ giúp nhận diện và chọn execution path. Quyền database, broker và egress vẫn phải được giới hạn độc lập. Nếu một service downstream cần biết request là shadow, truyền context được xác thực thay vì tin một header tùy ý.

## 7. Cô lập database và dữ liệu

### 7.1. Chọn nguồn đọc cho candidate

Các lựa chọn:

| Nguồn | Khi phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| Read replica | Cần dữ liệu gần production và chỉ đọc | Replica lag, quyền read-only, query load và PII |
| Snapshot/clone | Cần tái lập dữ liệu tại một thời điểm | Độ mới, chi phí, masking và quyền truy cập |
| Synthetic dataset | Cần test logic và edge cases | Độ đại diện của dữ liệu |
| Sandbox database | Cần kiểm tra write flow | Không chia sẻ production schema credentials hoặc endpoint |

Read replica vẫn chứa dữ liệu production-like và vẫn có thể bị quá tải. Chỉ cấp quyền đọc tối thiểu, giới hạn query và áp dụng chính sách dữ liệu phù hợp.

### 7.2. Database role chỉ đọc

Ví dụ ý tưởng cho PostgreSQL:

~~~sql
CREATE ROLE orders_shadow_reader LOGIN;
GRANT CONNECT ON DATABASE orders TO orders_shadow_reader;
GRANT USAGE ON SCHEMA public TO orders_shadow_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO orders_shadow_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT SELECT ON TABLES TO orders_shadow_reader;
~~~

Đây là ví dụ cần điều chỉnh theo schema và ownership thực tế. Kiểm tra inherited roles, quyền sequence, function/procedure, view và SECURITY DEFINER; một hàm được cấp EXECUTE có thể tạo side effect dù role không có quyền ghi trực tiếp vào bảng. Tốt nhất chỉ cấp SELECT trên view/read model cần thiết và dùng read replica.

Kiểm chứng âm:

~~~sql
-- Các thao tác sau phải bị từ chối với orders_shadow_reader:
INSERT INTO orders (...);
UPDATE orders SET status = 'PAID' WHERE id = 'test';
DELETE FROM orders WHERE id = 'test';
~~~

Không chạy các câu lệnh ghi trên production chỉ để chứng minh bị từ chối. Thực hiện negative test trên staging/clone có schema và permission tương đương, sau đó kiểm tra role/grant bằng công cụ quản trị read-only.

### 7.3. Không dùng transaction rollback như rào chắn duy nhất

Một transaction có thể bị rollback nhưng side effect ngoài transaction vẫn xảy ra: gửi HTTP request, publish message, gọi procedure, ghi sang database khác hoặc gửi notification. Trigger/database extension cũng có thể thực hiện hành động ngoài dự kiến.

Ưu tiên read-only identity và dependency sandbox. Nếu cần transaction dry-run, kiểm tra mọi trigger, procedure và external side effect trước khi tin vào rollback.

### 7.4. Kiểm soát dữ liệu nhạy cảm

- Loại bỏ token, cookie, authorization header và credential khỏi bản sao.
- Mask/anonymize PII khi nghiệp vụ cho phép.
- Không mirror payload có payment card/security secret.
- Hạn chế tenant, path và field được phép.
- Mã hóa khi truyền và khi lưu.
- Giới hạn người có quyền xem shadow logs.
- Đặt retention và quy trình xóa dữ liệu thử nghiệm.

Không sao chép toàn bộ request production chỉ vì proxy có thể làm được. Chọn dữ liệu tối thiểu đủ để kiểm tra giả thuyết.

## 8. Chặn event, outbox và notification lặp

Một request được mirror hai lần có thể tạo hai lần side effect nếu candidate dùng chung dependency với stable. Các nguồn thường bị bỏ sót:

- Email/SMS/push notification.
- Payment intent/charge/refund.
- Webhook tới đối tác.
- Event publish lên Kafka, RabbitMQ, cloud queue hoặc event bus.
- Transactional outbox.
- Inventory reservation/shipping label.
- Analytics hoặc audit event có downstream consumer.
- Background job, scheduler hoặc retry handler.

### 8.1. Notification provider

Trong shadow mode:

- Không cấp production API key.
- Chặn egress tới endpoint provider thật.
- Inject NullNotificationProvider hoặc fake sink.
- Ghi số lần candidate định gửi vào shadow audit store.
- Nếu dùng sandbox provider, kiểm tra sandbox không gửi tới địa chỉ/điện thoại thật.

Không chỉ kiểm tra rằng candidate không trả response notification. Cần xác minh provider không nhận request.

### 8.2. Event publisher và transactional outbox

Nếu candidate ghi production outbox, worker production có thể gửi message dù candidate không gọi publisher trực tiếp. Vì vậy:

- Không cho candidate ghi production database/outbox.
- Không cấp quyền publish production broker/topic.
- Dùng shadow outbox và broker riêng nếu cần kiểm thử event generation.
- Tắt consumer/scheduler production trong namespace shadow.
- Kiểm tra retry/dead-letter worker không trỏ về production.

### 8.3. Idempotency không thay thế isolation

Idempotency key giúp chống xử lý trùng khi cùng một business operation được retry. Nhưng shadow candidate không nên được phép thực hiện side effect production rồi trông chờ idempotency key chặn nó.

Nếu sandbox cần lưu side effect giả lập, dùng namespace/key riêng, ví dụ **shadow:{releaseId}:{requestId}**. Không tái sử dụng idempotency namespace production vì có thể làm candidate chiếm key hoặc ảnh hưởng request thật.

## 9. Network policy và quyền runtime

Candidate cần một service account riêng và egress policy mặc định từ chối. Chỉ mở đường tới dependency read-only và shadow sink.

### 9.1. Default deny egress

Ví dụ NetworkPolicy cho namespace **production-shadow**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: shadow-default-deny-egress
  namespace: production-shadow
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
~~~

Policy này yêu cầu CNI hỗ trợ NetworkPolicy. Nó không tự bảo vệ các đường đi ngoài phạm vi enforcement của CNI, host network hoặc egress gateway được cấu hình riêng. Kiểm tra bằng test kết nối thực tế và cloud firewall/egress control.

### 9.2. Chỉ cho phép DNS và read-only dependency

Ví dụ minh họa allow DNS và PostgreSQL read replica:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: shadow-allow-read-dependencies
  namespace: production-shadow
spec:
  podSelector:
    matchLabels:
      app: orders-api-shadow
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: orders-read-replica
      ports:
        - protocol: TCP
          port: 5432
~~~

Label và namespace selector phải khớp cluster thực tế. Nếu dùng managed database ngoài cluster, cần policy/egress gateway/firewall phù hợp với IP hoặc security group; NetworkPolicy chuẩn không lọc FQDN. Không thêm rule cho payment, email, SMS, public webhook hoặc production broker.

### 9.3. Ingress chỉ từ đường mirror tin cậy

Candidate Service không nên public hoặc được route từ mọi namespace. Chỉ cho ingress từ gateway/proxy đã định danh và các health probe cần thiết. Với service mesh, kiểm tra cả AuthorizationPolicy/PeerAuthentication hoặc policy tương đương.

### 9.4. Runtime identity

- ServiceAccount riêng cho Green.
- Không dùng production writer role.
- Không mount Secret của Blue nếu không cần.
- Không cấp broker publish permission production.
- Không cấp notification/payment credentials.
- Chỉ đọc config và secret cần thiết cho shadow.
- Audit mọi permission exception.

## 10. Cấu hình traffic mirroring minh họa với Istio

Ví dụ dưới đây giữ route chính tới stable và chỉ mirror request GET tới candidate. Các Service stable và shadow được tách riêng; **orders-api-shadow** ở namespace riêng, không public.

~~~yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: orders-api-shadow-mirror
  namespace: production
spec:
  hosts:
    - orders.example.internal
  gateways:
    - public-gateway
  http:
    - name: mirror-safe-get
      match:
        - method:
            exact: GET
      route:
        - destination:
            host: orders-api-stable.production.svc.cluster.local
            port:
              number: 8080
      mirror:
        host: orders-api-shadow.production-shadow.svc.cluster.local
        port:
          number: 8080
      mirrorPercentage:
        value: 10.0
    - name: stable-default-no-mirror
      route:
        - destination:
            host: orders-api-stable.production.svc.cluster.local
            port:
              number: 8080
~~~

Điểm cần hiểu:

- Request gốc vẫn được route tới **orders-api-stable**.
- Chỉ method GET được mirror trong ví dụ.
- Candidate response không được dùng làm response cho client.
- Các method còn lại đi vào rule mặc định và không mirror.
- **10.0** là tỷ lệ mirror minh họa; bắt đầu nhỏ và giới hạn thêm bằng rate/concurrency ở candidate.
- Cần xác minh CRD/API version, Istio version, gateway và destination service đúng với cluster.

Đây là ví dụ cấu hình routing, không phải toàn bộ security boundary. Nó không tự chặn candidate ghi database, publish message hoặc gửi notification. Những quyền đó phải bị chặn ở identity, database, broker và network.

### 10.1. Không mirror write method theo cấu hình mặc định

Nếu cần mirror POST để kiểm tra logic, chỉ thêm rule sau khi candidate đã qua toàn bộ isolation test. Request candidate phải chạy dry-run/sandbox mode, không có quyền ghi production và không thể gọi provider thật. Không bật rule cho POST chỉ để tăng coverage.

### 10.2. Tách service stable và shadow

Ví dụ Service cho candidate:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api-shadow
  namespace: production-shadow
spec:
  selector:
    app: orders-api
    slot: green-shadow
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

Pod candidate cần có label **app=orders-api** và **slot=green-shadow**. Không dùng chung selector với stable. Candidate Service chỉ được tham chiếu bởi mirror rule hoặc đường kiểm thử nội bộ đã được kiểm soát.

## 11. Giới hạn tải và bảo vệ production

Shadow không trả response cho người dùng nhưng vẫn dùng CPU, memory, network, proxy capacity, database read capacity và observability ingestion.

Đặt budget riêng:

- Mirror percentage.
- Maximum RPS.
- Maximum concurrency.
- Candidate replicas và CPU/memory limits.
- Database read QPS.
- Timeout và retry.
- Log/trace sampling.
- Observation window.

### 11.1. Ramp-up đề xuất

| Giai đoạn | Mirror rate minh họa | Thời gian quan sát | Điều kiện |
| --- | ---: | --- | --- |
| Smoke | 0% traffic thật; synthetic request | 5–10 phút | Isolation test và health pass |
| Initial | 1% | 10–15 phút | Không có side effect, error trong budget |
| Sample | 5% | 15–30 phút | Candidate ổn định, dependency headroom đủ |
| Expanded | 10–25% | Theo traffic volume | Response diff và latency có mẫu đủ |
| Broad | 50–100% | Chỉ khi cần | Capacity/privacy/side-effect controls đã chứng minh |

Các tỷ lệ và thời gian chỉ là ví dụ cho bài lab. Thực tế cần dựa trên traffic volume, sample size, endpoint mix và SLO.

### 11.2. Công thức tải đơn giản

Nếu production có \(\lambda_p\) request/giây và mirror tỷ lệ \(m\):

\[
\lambda_{shadow} = m \times \lambda_p
\]

Nếu candidate nhận thêm test traffic \(\lambda_t\):

\[
\lambda_{candidate} = m\lambda_p + \lambda_t
\]

Ví dụ production 600 RPS, mirror 10%, candidate nhận thêm 20 RPS synthetic:

\[
600 \times 0.10 + 20 = 80\ RPS
\]

Nếu mỗi candidate request gọi read replica 2,5 query trung bình, replica nhận khoảng 200 QPS bổ sung từ candidate. Tính fan-out và cache miss trước khi tăng tỷ lệ mirror.

### 11.3. Stop conditions

Pause hoặc tắt mirror ngay khi:

- Candidate tạo bất kỳ production write/outbox/event/notification nào.
- Candidate gọi endpoint side effect ngoài allowlist.
- Read replica hoặc shared dependency vượt capacity budget.
- Error rate, latency hoặc throttling vượt hard guardrail.
- Queue age/backlog tăng bất thường.
- Dữ liệu nhạy cảm bị gửi tới môi trường không được phép.
- Không thể truy vết request/response theo release.
- Metric thiếu hoặc stale khiến không đánh giá được an toàn.

Không chờ hết observation window nếu invariant không side effect đã bị vi phạm.

## 12. So sánh response và business behavior

Response candidate thường khác stable ở các trường không mang ý nghĩa nghiệp vụ:

- Timestamp xử lý.
- Request ID.
- Trace ID.
- Server/region metadata.
- Thứ tự field hoặc array không có semantics ordering.
- Cache metadata.

Trước khi diff, chuẩn hóa các trường biến động. Không xóa các khác biệt nghiệp vụ như amount, currency, order state, permission decision hoặc pricing result.

### 12.1. Chỉ số cần theo dõi

| Nhóm | Chỉ số |
| --- | --- |
| Routing | Mirror request count, mirror percentage, stable/candidate destination |
| Function | Error rate, duration p50/p95/p99, CPU, memory, restart |
| Dependency | Read QPS, DB latency, connection count, cache hit/miss |
| Correctness | Response semantic diff, validation mismatch, business decision mismatch |
| Side effect | Production write count, outbox count, broker publish, provider call |
| Safety | Denied egress, denied DB write, denied IAM action, redaction failures |
| Cost | Candidate compute, network bytes, log/trace volume |

### 12.2. Correlation

Mỗi request nên có:

- Original request ID.
- Shadow copy ID.
- Trace ID hoặc link trace.
- Release ID và image digest.
- Shadow mode marker.
- Source region/route.
- Stable response metadata và candidate result metadata.

Không dùng PII làm metric label. Dùng ID đã pseudonymize hoặc hash theo chính sách.

### 12.3. So sánh semantic

Ví dụ response stable:

~~~json
{
  "orderId": "ord-1001",
  "eligible": true,
  "shippingFee": 15000,
  "currency": "VND",
  "status": "READY"
}
~~~

Response candidate:

~~~json
{
  "orderId": "ord-1001",
  "eligible": true,
  "shippingFee": 15000,
  "currency": "VND",
  "status": "READY",
  "calculationVersion": "v2"
}
~~~

Sau khi bỏ trường metadata không ảnh hưởng business, hai kết quả tương đương. Nếu **shippingFee**, **currency**, **eligible** hoặc **status** khác, cần phân loại đó là expected change hay regression. Không tự động coi mọi response diff là lỗi hoặc mọi response 200 là thành công.

## 13. Quy trình capstone từ đầu tới cuối

### Giai đoạn A — Baseline và scope

1. Ghi release ID, image digest và version Blue/Green.
2. Vẽ request path và xác định điểm mirror.
3. Lập danh sách endpoint/method được phép mirror.
4. Lập call graph side effect.
5. Đo baseline RPS, latency, error và dependency load.
6. Xác định dữ liệu được phép sao chép và quy tắc redaction.

### Giai đoạn B — Cô lập Green

1. Tạo namespace/service account riêng.
2. Dùng read replica hoặc snapshot phù hợp.
3. Cấp database read-only role.
4. Tắt production writer, outbox publisher và background worker.
5. Cấu hình fake notification/event sink.
6. Chặn egress tới provider/broker production.
7. Kiểm tra ingress chỉ từ mirror gateway.
8. Gắn release ID và shadow marker.

### Giai đoạn C — Kiểm thử isolation

1. Gửi synthetic GET request.
2. Xác minh Blue trả response cho client.
3. Xác minh Green nhận bản sao.
4. Thử các thao tác ghi trên staging/clone và xác minh bị từ chối.
5. Thử publish event/notification và xác minh bị chặn hoặc chỉ vào fake sink.
6. Kiểm tra production DB/outbox/provider không nhận side effect từ candidate.
7. Kiểm tra log không lộ token/PII.

### Giai đoạn D — Bật mirror có giới hạn

1. Bật mirror 1%.
2. Quan sát candidate và dependency.
3. So sánh response semantic.
4. Kiểm tra side-effect counters.
5. Tăng lên 5%, 10% hoặc mức được duyệt nếu gate đạt.
6. Pause ngay khi guardrail fail.

### Giai đoạn E — Đánh giá kết quả

1. Tổng hợp response diff theo endpoint/cohort/version.
2. Phân loại expected differences và regressions.
3. Tính tải và chi phí phát sinh.
4. Xác nhận không có production write/notification duplicate.
5. Đề xuất fix, lặp lại shadow hoặc dừng release.

### Giai đoạn F — Cleanup

1. Tắt mirror rule.
2. Xác nhận mirror request count về 0.
3. Dừng candidate hoặc giữ lại theo retention đã duyệt.
4. Thu hồi quyền tạm thời.
5. Xóa dữ liệu shadow theo retention.
6. Lưu report, config revision, audit và quyết định release.

## 14. Kế hoạch kiểm thử bắt buộc

| Test ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| SH-01 | Mirror GET hợp lệ | Blue trả response; Green nhận bản sao |
| SH-02 | Candidate response khác stable | Client vẫn nhận response Blue |
| SH-03 | Candidate cố INSERT vào production DB | Bị từ chối; không có row mới |
| SH-04 | Candidate cố UPDATE/DELETE | Bị từ chối |
| SH-05 | Candidate cố publish production event | IAM/network deny |
| SH-06 | Candidate cố gửi email/SMS/webhook | Không tới provider thật |
| SH-07 | Candidate ghi shadow audit | Chỉ ghi shadow store riêng |
| SH-08 | Client gửi header X-Shadow-Mode giả | Gateway strip/ignore; không mở quyền |
| SH-09 | Mirror rate vượt limit | Rate limiter/policy chặn hoặc pause |
| SH-10 | Read replica lag tăng | Guardrail pause mirror |
| SH-11 | Candidate lỗi/timeout | Stable response vẫn được trả |
| SH-12 | Tắt mirror | Không còn bản sao mới; stable tiếp tục phục vụ |
| SH-13 | Payload có credential/PII | Redaction/minimization được áp dụng |
| SH-14 | Candidate restart giữa đợt | Không tạo job/notification khi startup |
| SH-15 | Retry cùng request | Không tạo side effect production |

Negative tests cho database write, provider egress và broker publish phải chạy ở staging/clone hoặc sandbox có kiểm soát. Không cố tình gửi lệnh ghi tới production để kiểm tra quyền từ chối.

## 15. Bài thực hành chính: shadow GET orders

### Bối cảnh

Production có 600 RPS ở giờ cao điểm. **orders-api** v3.1.0 phục vụ traffic. Green v3.2.0 đã deploy trong namespace **production-shadow**. Nhóm muốn mirror 10% **GET /orders/{id}** trong 30 phút.

Green cần đọc order và tính **shippingFee** mới. Nó không được ghi order, cập nhật last-viewed, publish event hoặc gửi notification. Read replica có safe budget 1.000 QPS và candidate tạo trung bình 2,5 query cho mỗi request.

### Nhiệm vụ

1. Tính mirror RPS dự kiến.
2. Tính database QPS bổ sung dự kiến từ Green.
3. Chọn lớp routing để mirror GET và giữ mọi method khác ở Blue.
4. Thiết kế database role và network policy cho Green.
5. Xác định cách ngăn update last-viewed và event publish.
6. Đặt guardrail và stop condition.
7. Nêu bằng chứng chứng minh client chỉ nhận response Blue.

### Gợi ý lời giải

Mirror rate:

\[
600 \times 10\% = 60\ requests/second
\]

Database QPS bổ sung:

\[
60 \times 2.5 = 150\ queries/second
\]

Read replica dự kiến còn 850 QPS budget trước khi tính tải nền khác. Cần đo baseline actual và dành headroom cho burst/lag. Dùng Gateway/VirtualService match GET, route chính tới Blue và mirror tới Green. Method POST/PATCH/DELETE đi theo stable default, không mirror.

Green dùng database identity chỉ đọc, read model không có last-viewed write path, không có production broker/notification credentials và egress bị giới hạn. Nếu cần ghi audit so sánh, chỉ ghi vào shadow store riêng. Kiểm tra access log của ingress cho thấy response client đến từ Blue và candidate response chỉ được ghi vào shadow comparison.

## 16. Bài thực hành mở rộng: mô phỏng POST mà không tạo đơn thật

### Bối cảnh

Nhóm muốn kiểm tra candidate tính phí và validation của **POST /orders**. Request production có thể tạo order, reserve inventory, tạo outbox event và gửi email xác nhận.

### Nhiệm vụ

1. Vì sao không thể chỉ mirror POST rồi bỏ response candidate?
2. Xác định các side effect trực tiếp và gián tiếp.
3. Thiết kế sandbox mode để tính toán và lưu kết quả thử nghiệm.
4. Chặn candidate gọi production inventory/payment/notification/broker.
5. Đặt idempotency namespace riêng cho shadow.
6. Thiết kế test chứng minh không tạo production order hoặc email.

### Gợi ý lời giải

Bỏ response candidate chỉ ngăn client nhận response đó; candidate vẫn có thể tạo order và gửi email. Cần map toàn bộ call graph: order writer, inventory reservation, payment, outbox, event publisher, notification, webhook và background worker. Candidate chạy sandbox với database/store riêng, fake inventory/payment provider, fake event sink và notification sink. Network egress và runtime permission chặn các provider production.

Nếu sandbox lưu kết quả, idempotency key dùng namespace riêng theo release/request. Kiểm chứng production order count, inventory reservation, payment transaction, outbox và provider delivery không tăng do candidate. Chỉ khi tất cả bằng chứng đạt mới cho phép mirror POST vào sandbox; nếu không, giữ POST ngoài mirror scope.

## 17. Bài thực hành mở rộng: chuyển từ Shadow sang Canary

### Bối cảnh

Shadow 10% chạy ổn định trong hai giờ. Response semantic diff nằm trong ngưỡng, không có production write hoặc notification. Nhóm muốn chuyển 5% traffic thật tới Green.

### Nhiệm vụ

1. Giải thích vì sao kết quả shadow không tự động cho phép Canary.
2. Xác định các điều kiện bổ sung trước khi candidate trả response cho người dùng.
3. Xác định cách xử lý side effect hợp lệ của Canary.
4. Thiết kế bước tăng traffic và rollback.

### Gợi ý lời giải

Shadow chưa kiểm tra đầy đủ latency/user experience trên response path, session behavior, real write transaction hoặc downstream side effect. Trước Canary, cần test contract và data compatibility; cấp quyền production write cần thiết theo đúng scope; bảo đảm idempotency, transaction, notification deduplication và rollback compatibility. Canary phải có cohort/routing, minimum sample, observation window, business gate, approval và maximum weight. Bắt đầu 1–5%, pause nếu telemetry thiếu hoặc hard guardrail fail, route-back chỉ khi stable còn đọc được state đã tạo.

## 18. Bằng chứng nghiệm thu

Capstone chỉ được coi là hoàn tất khi có các bằng chứng sau:

### Routing evidence

- [ ] Route gốc vẫn trỏ tới Blue.
- [ ] Chỉ endpoint/method được allowlist được mirror.
- [ ] Candidate response không được trả cho client.
- [ ] Mirror percentage và request count được ghi nhận.

### No-write evidence

- [ ] Green dùng read-only database identity hoặc isolated sandbox.
- [ ] Production DB không có write từ candidate.
- [ ] Production outbox không nhận record từ candidate.
- [ ] Production broker không nhận publish từ candidate.
- [ ] Production payment/inventory/webhook provider không nhận request từ candidate.

### No-duplicate-notification evidence

- [ ] Green không có production email/SMS/push credential.
- [ ] Egress tới notification provider thật bị chặn.
- [ ] Fake sink ghi nhận ý định gửi nếu cần kiểm thử.
- [ ] Không có notification delivery trùng do candidate.

### Security and privacy evidence

- [ ] Candidate service account tách riêng.
- [ ] Không có Secret production không cần thiết.
- [ ] Client không thể giả mạo shadow marker.
- [ ] Payload đã được giảm nhạy cảm/redact.
- [ ] Logs/traces không chứa token hoặc PII ngoài policy.

### Operational evidence

- [ ] Có RPS/concurrency cap và kill switch.
- [ ] Có dashboard stable/candidate/dependency.
- [ ] Có stop condition và người owner.
- [ ] Có cleanup và thu hồi quyền tạm thời.
- [ ] Có report response diff, cost và residual risk.

## 19. Troubleshooting

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Blue trả lỗi sau khi bật mirror | Proxy/gateway quá tải hoặc route chính bị sửa sai | So sánh route trước/sau, proxy CPU, upstream timeout |
| Green không nhận request | Match rule sai, destination DNS sai hoặc policy chặn ingress | Kiểm tra route status, mirror counter, service endpoints |
| Green nhận nhiều request hơn dự kiến | Mirror percentage sai, retry hoặc nhiều lớp mirror | Đối chiếu request ID, proxy config và retry count |
| Production DB có write từ Green | Dùng nhầm credential, trigger/procedure hoặc worker khác | Pause mirror, truy vết DB identity, revoke quyền ghi |
| Email/SMS bị gửi lặp | Candidate dùng provider thật hoặc event consumer production nhận message | Disable candidate egress, kiểm tra provider/broker audit |
| Response diff lớn | Schema/config mismatch, cache state hoặc logic regression | So sánh cùng request/trace và chuẩn hóa trường volatile |
| Candidate latency tăng | Read replica quá tải, cache cold hoặc concurrency cao | Giảm mirror rate, kiểm tra DB QPS/cache miss |
| Metric candidate thiếu | Sampling/trace context không truyền hoặc log drop | Kiểm tra correlation và telemetry pipeline; pause promotion |

Khi phát hiện production write hoặc notification từ candidate, dừng mirror và cô lập candidate trước. Bảo toàn audit, xác định record/message đã tạo và đối soát side effect. Không chỉ xóa dữ liệu thử nghiệm nếu chúng đã kích hoạt downstream.

## 20. Cleanup và chuyển giao

Sau khi hoàn tất:

1. Tắt mirror rule và xác minh mirror count về 0.
2. Xác nhận Blue vẫn là backend stable.
3. Dừng shadow worker, scheduled job và consumer trong namespace shadow.
4. Thu hồi credential tạm và role test.
5. Xóa sandbox data theo retention.
6. Xác minh không còn route, subscription hoặc egress rule tạm.
7. Lưu release ID, config revision, policy, test evidence và kết quả diff.
8. Ghi rõ candidate đã sẵn sàng Canary hay cần sửa trước.

Không tự động chuyển sang Canary sau khi shadow pass. Canary là một quyết định release riêng với quyền, approval, metric và recovery plan tương ứng.

## 21. Rubric đánh giá capstone

| Hạng mục | Điểm tối đa | Tiêu chí |
| --- | ---: | --- |
| Routing design | 15 | Stable response giữ nguyên; mirror đúng scope; candidate response bị bỏ |
| Side-effect isolation | 25 | Không production DB write, event publish, payment hay notification |
| Security/privacy | 15 | Identity, read-only access, egress, marker và redaction đúng |
| Observability/diff | 15 | Correlation, semantic comparison và dashboard theo version |
| Capacity/guardrails | 10 | Tính RPS/fan-out, giới hạn tải và stop condition |
| Recovery/cleanup | 10 | Pause, cleanup, revoke và audit có thể thực hiện |
| Báo cáo bằng chứng | 10 | Có test results, số liệu và residual risks |
| **Tổng** | **100** | |

### Điều kiện không đạt bắt buộc

Capstone không đạt nếu xảy ra một trong các trường hợp:

- Candidate có thể ghi production data.
- Candidate có thể gửi notification hoặc publish event production.
- Candidate response có thể thay response stable trong shadow mode.
- Client có thể tự bật shadow mode bằng header không được xác thực.
- Không có kill switch hoặc không biết cách tắt mirror.
- Không có bằng chứng xác minh side effect.

Điểm số không bù được vi phạm các invariant này.

## 22. Checklist bàn giao release

- [ ] Service owner xác nhận scope endpoint/method được mirror.
- [ ] Platform owner xác nhận routing và mirror percentage.
- [ ] Database owner xác nhận read-only role/replica.
- [ ] Security owner xác nhận identity, egress và data handling.
- [ ] Application owner xác nhận mọi side-effect adapter.
- [ ] Observability owner xác nhận dashboard, sampling và alert.
- [ ] Incident owner xác nhận stop/cleanup procedure.
- [ ] Release approver xác nhận thời gian, scope và maximum mirror rate.
- [ ] Test evidence được lưu cùng release ID.
- [ ] Có quyết định riêng cho bước Canary/Blue-Green promotion tiếp theo.

## Ghi nhớ

Traffic mirroring chỉ sao chép request và bỏ response candidate; nó không tự chặn code ghi database, publish event hay gửi notification. Muốn shadow an toàn, hãy giới hạn request được mirror, cô lập candidate bằng identity và network, dùng database read-only hoặc sandbox, chặn production broker/provider và kiểm chứng side effect bằng bằng chứng độc lập.

Giữ response stable làm response duy nhất cho client, gắn correlation/release identity, giới hạn mirror rate và có kill switch. Chỉ mirror write request khi có dry-run/sandbox thực sự và mọi side effect đã được chặn. Shadow pass là dữ liệu đầu vào cho quyết định release; Canary hoặc cutover vẫn cần approval, capacity, compatibility và business gate riêng.
