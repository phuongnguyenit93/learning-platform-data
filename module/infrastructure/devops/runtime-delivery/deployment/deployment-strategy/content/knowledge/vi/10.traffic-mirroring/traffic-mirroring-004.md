# Ngăn ghi dữ liệu, thanh toán hoặc gửi thông báo lặp do tác dụng phụ

> **Chương:** Sao chép lưu lượng  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Phạm vi:** thiết kế traffic mirroring/shadow traffic để kiểm tra phiên bản mới mà không lặp giao dịch hoặc tạo tác dụng phụ; cô lập database, payment, notification, queue, webhook và các dependency bên ngoài trên Kubernetes hoặc cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích traffic mirroring sao chép request tới môi trường shadow và vì sao response của shadow không thay thế response production.
2. Nhận diện các tác dụng phụ có thể xảy ra khi request được thực thi hai lần.
3. Thiết kế ranh giới cô lập để bản sao request không ghi vào production database, không thu tiền và không gửi email/SMS/push thật.
4. Cấu hình shadow mode, dependency stub/sandbox, queue riêng và chính sách network egress.
5. Xác minh bằng log, metric và audit rằng không có side effect production từ traffic được mirror.
6. Dừng mirror và xử lý sự cố nếu môi trường shadow vô tình gọi dependency hoặc ghi dữ liệu thật.

## 2. Traffic mirroring hoạt động như thế nào?

**Traffic mirroring** (còn gọi là shadow traffic) là kỹ thuật sao chép một bản request đang đi vào hệ thống thật rồi gửi bản sao đó tới một backend khác để kiểm tra hành vi của phiên bản mới. Backend production vẫn xử lý request gốc và trả response cho người dùng. Response từ backend shadow thường bị bỏ qua, không được trả lại cho người dùng.

Ví dụ, Gateway nhận request tạo đơn hàng:

1. Request gốc được gửi tới `checkout-api:v1`.
2. Gateway gửi một bản sao của request tới `checkout-api:v2-shadow`.
3. v1 xử lý giao dịch thật và trả response cho client.
4. v2-shadow xử lý bản sao để quan sát lỗi, latency, truy vấn hoặc kết quả tính toán.
5. Gateway bỏ qua response shadow; kết quả shadow chỉ được ghi vào hệ thống quan sát thử nghiệm.

```text
                         +--> checkout-api v1 (production)
Client --> Gateway ------|       |
                         |       +--> DB production
                         |       +--> Payment thật
                         |       +--> Notification thật
                         |       |
                         |       +--> Response về client
                         |
                         +-- mirror copy --> checkout-api v2-shadow
                                                  |
                                                  +--> Shadow DB riêng
                                                  +--> Payment stub/sandbox
                                                  +--> Notification sink
                                                  +--> Shadow queue
                                                  |
                                                  +--> Kết quả chỉ phục vụ quan sát
                                                       (không trả về client)
```

Điểm quan trọng: Gateway chỉ sao chép request. Nó **không tự biến ứng dụng shadow thành read-only**, không tự chặn lệnh SQL ghi dữ liệu, không tự ngăn thanh toán hoặc gửi thông báo. Nếu v2-shadow chạy cùng code nghiệp vụ và cùng credentials/dependency production, nó có thể thực hiện cùng side effect thêm một lần nữa.

Do đó, mục tiêu của thiết kế an toàn là:

> **Cho phép bản sao request đi qua logic cần kiểm thử, đồng thời chặn hoặc thay thế mọi tác dụng phụ có thể ảnh hưởng người dùng và dữ liệu production.**

Traffic mirroring khác Canary. Với Canary, một phần request thật được chuyển sang phiên bản mới và response của phiên bản đó được trả cho người dùng. Với mirroring, request gốc vẫn do Stable xử lý; shadow chỉ quan sát và không được quyền tạo thêm tác động production.

## 3. Những tác dụng phụ có thể bị lặp

Không chỉ request POST mới có rủi ro. Một endpoint được thiết kế là GET cũng có thể ghi log nghiệp vụ, cập nhật last-seen, tăng counter hoặc kích hoạt hành động ngoài dự kiến. Phải kiểm tra hành vi thực tế của ứng dụng và dependency, không dựa duy nhất vào HTTP method.

| Thành phần | Side effect có thể lặp | Hậu quả |
|---|---|---|
| Database | INSERT/UPDATE/DELETE, trigger, stored procedure | Đơn hàng, bản ghi hoặc số dư bị tạo/sửa hai lần |
| Payment gateway | Authorize, capture, refund, charge | Khách hàng bị giữ tiền hoặc thu tiền hai lần |
| Email/SMS/push | Gửi xác nhận, OTP, nhắc thanh toán | Người dùng nhận thông báo trùng hoặc thông tin thử nghiệm |
| Message broker | Publish event, enqueue job | Worker xử lý đơn hàng hoặc thanh toán lặp |
| Webhook/API bên ngoài | Gọi đối tác, CRM, ERP, vận chuyển | Đối tác nhận lệnh trùng và tạo tác động thật |
| Object storage | Ghi/xóa file, tạo báo cáo | File production bị ghi đè hoặc xóa |
| Cache/session | Ghi key, xóa cache, cập nhật session | Người dùng bị đăng xuất hoặc dữ liệu cache bị sai |
| Scheduler/worker | Cron, retry, background job | Một công việc định kỳ được chạy hai lần |
| Audit/billing | Ghi usage, tính phí, phát hóa đơn | Số liệu tính phí và đối soát sai |

Một request tạo đơn có thể kéo theo nhiều tác dụng phụ: ghi order, giữ tồn kho, authorize payment, publish event và gửi email. Chỉ chặn một lời gọi payment là chưa đủ nếu shadow vẫn ghi đơn hoặc publish event vào queue production.

## 4. Thiết kế ranh giới an toàn cho môi trường shadow

Một môi trường shadow an toàn nên có nhiều lớp bảo vệ. Không phụ thuộc duy nhất vào một biến môi trường hoặc một header để ngăn side effect.

### 4.1. Tách biệt runtime và danh tính

- Chạy shadow workload trong namespace, service account hoặc workload identity riêng.
- Dùng image/version và cấu hình riêng để có thể xác định request shadow trong log.
- Không gắn production payment key, notification credential hoặc quyền ghi DB production vào Pod shadow.
- Cấp quyền tối thiểu: chỉ đọc dữ liệu cần thiết từ nguồn được phê duyệt; quyền ghi chỉ tồn tại trong tài nguyên shadow riêng.
- Tách secret, IAM role, cloud service account và network policy giữa Stable và Shadow.

Nếu shadow Pod dùng cùng service account có quyền ghi production DB như Pod thật, một lỗi cấu hình trong ứng dụng có thể gây side effect dù đã bật shadow mode.

### 4.2. Cô lập dependency và dữ liệu

| Dependency | Production | Shadow |
|---|---|---|
| Database | DB production | Snapshot đã làm sạch, read replica chỉ đọc hoặc DB shadow riêng |
| Payment | Tài khoản và credentials live | Stub giả lập hoặc tài khoản sandbox |
| Notification | Email/SMS/push provider thật | Sink/inbox nội bộ, không gửi ra ngoài |
| Message broker | Topic/queue production | Broker/namespace/topic riêng |
| Webhook | Endpoint đối tác thật | Mock server hoặc endpoint kiểm thử |
| Object storage | Bucket production | Bucket shadow với lifecycle riêng |
| Cache | Cache production | Cache namespace/cluster riêng |
| Scheduler | Job production | Tắt scheduler shadow hoặc dùng lịch kiểm thử độc lập |

Không để shadow dùng chung tài nguyên chỉ vì tên service giống nhau. Nếu buộc phải dùng một dependency dùng chung, phải xác định rõ thao tác nào chỉ đọc và enforce bằng quyền ở tầng dependency.

### 4.3. Chặn egress tới dịch vụ có tác dụng phụ

Một lớp bảo vệ quan trọng là giới hạn kết nối outbound của shadow. Nếu ứng dụng bị cấu hình nhầm payment endpoint production, network policy hoặc egress gateway vẫn có thể chặn kết nối.

Nên áp dụng:

- Default-deny egress cho workload shadow.
- Chỉ mở DNS và các endpoint nội bộ được phê duyệt.
- Chỉ cho phép payment sandbox, notification sink và shadow broker khi thực sự cần.
- Chặn domain/IP của payment production, email/SMS provider và webhook đối tác.
- Theo dõi log từ egress gateway/firewall để phát hiện kết nối bị chặn.

Không dựa duy nhất vào DNS allowlist nếu ứng dụng có thể kết nối bằng IP trực tiếp hoặc qua proxy khác. Chính sách mạng phải phù hợp CNI, service mesh, cloud firewall và kiến trúc egress thực tế.

## 5. Ngăn ghi dữ liệu production

Database là nơi dễ tạo tác dụng phụ âm thầm nhất. Một shadow request có thể chạy thành công và trả kết quả đúng, nhưng đồng thời tạo thêm order, thay đổi inventory hoặc cập nhật trạng thái production.

### 5.1. Ba cách an toàn để xử lý database

**Cách A — Đọc từ nguồn production ở chế độ chỉ đọc**

Shadow có thể cần dữ liệu gần production để so sánh kết quả. Khi đó:

- Dùng read replica hoặc snapshot được phê duyệt.
- Cấp database user chỉ có quyền SELECT trên schema cần thiết.
- Không cấp quyền INSERT, UPDATE, DELETE, DDL, EXECUTE thủ tục có side effect hoặc quyền quản trị.
- Dùng dữ liệu đã masking/tokenization nếu có thông tin nhạy cảm.
- Kiểm tra replica lag và giới hạn truy vấn để shadow không làm ảnh hưởng tải đọc production.

Chỉ cấu hình transaction read-only trong ứng dụng là chưa đủ nếu database credential vẫn có quyền ghi. Quyền ở DB và network cần enforce độc lập.

**Cách B — Ghi vào shadow database riêng**

Nếu cần kiểm tra logic ghi, hãy dùng DB riêng có schema tương thích với phiên bản mới:

- Mỗi môi trường hoặc release có thể có namespace/database riêng.
- Dùng credentials chỉ ghi được vào DB shadow.
- Tách storage, backup, retention và dữ liệu kiểm thử.
- Reset dữ liệu theo quy trình để tránh lần mirror trước làm sai kết quả lần sau.
- Không dùng chung trigger, extension hoặc linked server có thể gọi ra production.

Cách này giúp kiểm tra SQL, constraint và transaction mà không sửa dữ liệu thật.

**Cách C — No-op hoặc dry-run cho thao tác ghi**

Nếu mục tiêu là kiểm tra logic trước khi commit, có thể triển khai chế độ dry-run trong application:

1. Chạy validation và tính toán.
2. Tạo command/result dự kiến trong bộ nhớ hoặc audit shadow.
3. Không commit transaction production.
4. Không phát event hoặc gọi side effect bên ngoài.
5. Ghi kết quả so sánh vào hệ thống quan sát riêng.

Dry-run phải được thiết kế rõ trong code. Chỉ rollback transaction ở cuối request không đủ an toàn nếu trong transaction có trigger, external procedure hoặc side effect ngoài DB.

### 5.2. Không dùng chung transaction với request gốc

Request mirror là một request độc lập. Nó không nên tham gia transaction của request production, không chia sẻ transaction ID có thể commit dữ liệu thật và không nhận quyền ghi từ connection pool production.

Nếu shadow cần đối chiếu trạng thái sau request gốc, hãy đọc từ replica/snapshot hoặc truyền một snapshot dữ liệu được kiểm soát. Không cho shadow cập nhật lại record production chỉ để “đồng bộ trạng thái”.

### 5.3. Kiểm tra quyền bằng database

Một cấu hình mẫu về mặt nguyên tắc:

```sql
-- Ví dụ minh họa trên PostgreSQL:
CREATE ROLE checkout_shadow_reader LOGIN PASSWORD 'SET_VIA_SECRET_MANAGER';
GRANT CONNECT ON DATABASE checkout_readonly TO checkout_shadow_reader;
GRANT USAGE ON SCHEMA public TO checkout_shadow_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO checkout_shadow_reader;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
GRANT SELECT ON TABLES TO checkout_shadow_reader;

-- Không cấp INSERT, UPDATE, DELETE, TRUNCATE hoặc quyền sở hữu schema.
```

Đây là ví dụ quyền đọc, không phải script dùng nguyên trạng cho mọi hệ quản trị. Cần điều chỉnh owner, schema, default privileges và quyền trên sequence/view/function theo DB thực tế. Đặc biệt, một hàm được cấp EXECUTE có thể có side effect; không cấp quyền gọi hàm tùy tiện.

### 5.4. Kiểm chứng không có ghi production

Bằng chứng nên đến từ nhiều nơi:

- Audit log/database activity không có INSERT/UPDATE/DELETE từ shadow identity.
- Connection shadow chỉ trỏ tới read replica hoặc database shadow đã khai báo.
- DB role shadow không có quyền ghi.
- Egress/network policy không cho Pod kết nối endpoint DB production có quyền ghi.
- So sánh số lượng order/inventory/balance trước và sau mirror trong môi trường kiểm thử hoặc qua audit phù hợp.

Không chỉ tìm chuỗi “shadow” trong log ứng dụng. Kiểm tra danh tính kết nối ở tầng DB để phát hiện cấu hình sai.

## 6. Ngăn thanh toán lặp

Payment là side effect có mức độ nghiêm trọng cao. Một request authorize/capture được mirror sang shadow có thể tạo giao dịch thứ hai nếu shadow sử dụng production API key hoặc endpoint live.

### 6.1. Quy tắc bắt buộc

- Shadow không được có production payment credential.
- Không cho phép egress tới endpoint live của payment provider.
- Dùng fake adapter hoặc sandbox account riêng nếu cần kiểm tra luồng tích hợp.
- Đánh dấu giao dịch sandbox rõ ràng, không sử dụng dữ liệu thẻ thật.
- Không thực hiện capture/refund thật từ môi trường shadow.
- Ghi log mọi lần adapter payment được gọi và xác nhận đích đến là stub/sandbox.

### 6.2. Thay payment adapter trong shadow mode

Ứng dụng nên gọi qua abstraction, ví dụ `PaymentGateway`. Ở production, adapter dùng provider thật; ở shadow, adapter được thay bằng stub hoặc sandbox:

```javascript
class ShadowPaymentGateway {
  async authorize(request) {
    return {
      status: "simulated",
      transactionId: "shadow-" + request.orderId,
      amount: request.amount,
      currency: request.currency
    };
  }

  async capture() {
    return { status: "suppressed" };
  }

  async refund() {
    return { status: "suppressed" };
  }
}
```

Mã trên chỉ minh họa hợp đồng adapter. ID shadow cần namespace riêng và không được ghi vào bảng giao dịch production. Nếu cần kiểm thử protocol với payment provider, cấu hình sandbox credentials và endpoint tách biệt; không chỉ đổi một flag nhưng giữ live key.

### 6.3. Idempotency key không thay thế cô lập

Idempotency key giúp provider nhận diện một thao tác lặp và có thể trả lại kết quả cũ thay vì thực hiện charge lần nữa, nếu provider hỗ trợ và key được quản lý đúng. Tuy nhiên:

- Shadow request có thể dùng key khác và tạo giao dịch mới.
- Provider có thể giới hạn phạm vi key theo merchant/account hoặc thời gian.
- Không phải API nào cũng hỗ trợ idempotency.
- Một request khác có thể thực hiện side effect ở DB hoặc hệ thống khác dù payment không bị charge lặp.

Vì vậy, idempotency là lớp bảo vệ cho giao dịch thật, không phải lý do để cho traffic mirror gọi payment production. Shadow nên bị chặn khỏi live payment trước khi dựa vào bất kỳ cơ chế chống trùng nào.

## 7. Ngăn gửi email, SMS và push notification lặp

Thông báo thường được gửi bất đồng bộ qua queue hoặc provider SDK. Khi mirror request tạo đơn hàng, cả v1 và v2 có thể enqueue một thông báo xác nhận.

### 7.1. Dùng notification sink

Thay vì gửi tới người nhận thật, shadow dùng một trong các cách:

- Email sink bắt mọi thư và hiển thị trong inbox thử nghiệm.
- SMS provider sandbox hoặc mock server không gửi ra mạng viễn thông.
- Push notification stub ghi payload vào dashboard nội bộ.
- Adapter lưu notification intent vào shadow table để so sánh nội dung.

Không dùng địa chỉ email hoặc số điện thoại thật trong dữ liệu thử nghiệm. Nếu cần kiểm tra template, dùng recipient giả lập và domain nội bộ.

### 7.2. Tách credentials và endpoint

Shadow không được có API key production của email/SMS/push provider. Network egress phải chặn endpoint live. Cấu hình provider nên được kiểm tra ở startup và fail-closed nếu shadow mode mà phát hiện live credential.

Ví dụ cấu hình:

```yaml
runtime:
  mode: shadow
notifications:
  adapter: sink
  endpoint: http://notification-sink.shadow.svc
payments:
  adapter: stub
events:
  publishMode: shadow-only
```

Các key trên là cấu hình minh họa; ứng dụng phải thực sự enforce chúng. Chỉ thêm `mode: shadow` vào ConfigMap mà code không đọc hoặc adapter vẫn dùng live endpoint thì không tạo ra bảo vệ.

### 7.3. Kiểm tra cả thông báo được enqueue

Ngay cả khi SDK gửi email đã được stub, nếu shadow vẫn publish event `OrderCreated` vào topic production, consumer production có thể gửi thông báo thật. Vì vậy phải kiểm tra toàn bộ chuỗi:

```text
Shadow request
    -> Shadow application
    -> Shadow outbox / Shadow topic
    -> Shadow consumer
    -> Notification sink

Không được đi vào:
Production outbox / topic
    -> Production consumer
    -> Email/SMS/Push provider live
```

## 8. Cô lập message broker, webhook và background job

### 8.1. Queue và event broker

- Dùng broker, namespace hoặc topic riêng cho shadow.
- Không dùng production consumer group hoặc subscription.
- Không publish event shadow vào topic production.
- Tách dead-letter queue và retry queue.
- Tắt auto-forward, bridge hoặc connector có thể chuyển message shadow về production.
- Gắn release ID và shadow request ID để truy vết.

Nếu cần kiểm tra consumer logic, chạy consumer shadow với quyền đọc topic shadow. Không tạo consumer group mới trên topic production nếu consumer có thể thực hiện side effect thật.

### 8.2. Webhook và API đối tác

Các webhook như vận chuyển, CRM, ERP hoặc đối tác thanh toán cần mock endpoint hoặc sandbox. Chặn egress tới host production và xác minh DNS/proxy không thể chuyển request sang endpoint thật.

Nếu cần kiểm tra chữ ký webhook, dùng secret test riêng. Không forward chữ ký hoặc token production vào môi trường shadow.

### 8.3. Background worker và scheduler

Một Pod shadow có thể khởi động cron, scheduler hoặc consumer tự động khi startup. Khi mirror traffic, request có thể tạo job và worker shadow xử lý job đó thêm một lần.

Biện pháp:

- Tắt scheduler/cron trong shadow deployment.
- Chỉ bật worker shadow khi queue riêng và handler không có side effect production.
- Dùng namespace/job queue riêng.
- Kiểm tra init container và startup hook không chạy migration hoặc task production.
- Không cho shadow tạo Kubernetes CronJob hoặc cloud scheduled task dùng chung danh tính production.

## 9. Xây dựng shadow mode trong ứng dụng

Traffic router không hiểu đầy đủ nghiệp vụ. Cần một chế độ thực thi trong ứng dụng để các adapter có side effect biết phải xử lý thế nào.

### 9.1. Phân biệt nguồn request ở ranh giới tin cậy

Có thể truyền metadata như `X-Shadow-Request: true` hoặc request context nội bộ để log và chọn adapter. Nhưng header do client bên ngoài tự gửi không phải bằng chứng đáng tin cậy.

Gateway cần xóa header cùng tên từ request bên ngoài, sau đó tự gắn metadata trên bản mirror. Ứng dụng chỉ tin metadata từ Gateway/identity đã xác thực. Không dùng một header đơn lẻ làm cơ chế bảo mật; quyền DB, credentials và network policy vẫn phải chặn side effect.

### 9.2. Side-effect adapter

Đóng gói các thao tác có tác động bên ngoài vào interface rõ ràng:

- `PaymentGateway`
- `NotificationSender`
- `EventPublisher`
- `WebhookClient`
- `ObjectStorage`
- `InventoryWriter`
- `Audit/BillingClient`

Trong shadow mode, mỗi adapter dùng stub, sink, sandbox hoặc storage riêng. Mặc định không cấu hình được adapter an toàn thì ứng dụng nên từ chối khởi động hoặc từ chối xử lý shadow request, thay vì fallback về production.

### 9.3. Không dựa vào kiểm tra rải rác trong business logic

Một cách dễ lỗi là thêm điều kiện “nếu shadow thì bỏ qua” ở một số vị trí. Một đường code mới có thể quên điều kiện và gửi payment thật. Tốt hơn là:

1. Dùng dependency injection để chọn adapter ngay tại composition root.
2. Dùng credentials và network policy riêng.
3. Tách cấu hình production/shadow và validate lúc startup.
4. Có test đảm bảo shadow không thể khởi tạo live adapter.
5. Có audit metric đếm các thao tác bị sink/stub chặn.

Ví dụ pseudocode:

```javascript
function buildDependencies(config) {
  if (config.runtimeMode === "shadow") {
    return {
      payment: new ShadowPaymentGateway(),
      notifications: new NotificationSink(),
      events: new ShadowEventPublisher(),
      database: createShadowDatabaseClient(config.shadowDatabaseUrl)
    };
  }

  return {
    payment: new LivePaymentGateway(config.livePaymentSecret),
    notifications: new LiveNotificationSender(config.liveNotificationSecret),
    events: new ProductionEventPublisher(),
    database: createProductionDatabaseClient(config.productionDatabaseUrl)
  };
}
```

Đây là ví dụ kiến trúc. Trong hệ thống thật, việc chọn mode phải dựa trên workload identity/cấu hình được kiểm soát, và credentials live không được mount vào shadow Pod để một lỗi code không thể chọn nhầm adapter production.

## 10. Ví dụ cô lập workload shadow trên Kubernetes

Giả sử namespace `checkout-shadow` chỉ nhận request mirror từ Gateway nội bộ. Deployment shadow dùng adapter giả lập, DB shadow và không có production secret.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api-shadow
  namespace: checkout-shadow
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-api-shadow
  template:
    metadata:
      labels:
        app: checkout-api-shadow
        traffic-mode: shadow
    spec:
      serviceAccountName: checkout-shadow
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          env:
            - name: RUNTIME_MODE
              value: "shadow"
            - name: PAYMENT_ADAPTER
              value: "stub"
            - name: NOTIFICATION_ADAPTER
              value: "sink"
            - name: EVENT_PUBLISH_MODE
              value: "shadow-only"
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: checkout-shadow-db
                  key: url
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
```

Manifest này giả định ứng dụng có triển khai các adapter tương ứng. Secret `checkout-shadow-db` chỉ chứa kết nối DB shadow. Không mount secret production hoặc payment live vào namespace này.

### 10.1. Default-deny egress

Một NetworkPolicy minh họa chặn mọi kết nối outbound từ Pod shadow:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-shadow-deny-egress
  namespace: checkout-shadow
spec:
  podSelector:
    matchLabels:
      traffic-mode: shadow
  policyTypes:
    - Egress
  egress: []
```

Chính sách này là lớp chặn nghiêm ngặt; với CNI hỗ trợ NetworkPolicy, Pod được chọn không thể kết nối outbound, kể cả DNS. Nếu shadow cần DNS hoặc truy cập DB shadow/notification sink, phải thêm các rule hẹp chỉ cho phép đích cần thiết, ví dụ DNS trong namespace hệ thống và service có label/namespace cụ thể. Không mở egress tới toàn bộ Internet hoặc subnet production để “cho chạy được”.

NetworkPolicy chỉ có hiệu lực nếu CNI thực thi nó. Với cloud hoặc service mesh, cần thêm egress firewall, security group, service entry hoặc policy tương ứng. Kiểm tra từ chính Pod shadow rằng endpoint payment/notification production không thể truy cập.

### 10.2. Service và route dành riêng cho mirror

- Tạo Service riêng cho shadow.
- Gateway chỉ gửi bản sao tới Service shadow, không đưa Service shadow vào route trả response production.
- Không public Ingress trực tiếp cho shadow.
- Chỉ Gateway/service account được quyền gọi endpoint shadow.
- Áp dụng rate limit và concurrency limit để mirror không làm quá tải cluster.

Nếu router không hỗ trợ bỏ qua response shadow, cần cấu hình đúng chế độ mirror/asynchronous của sản phẩm. Không tạo hai upstream thông thường rồi cân bằng tải 50/50, vì đó là traffic splitting chứ không phải mirroring.

## 11. Giảm tải và bảo vệ dữ liệu khi sao chép traffic

### 11.1. Sampling và rate limit

Không nhất thiết mirror 100% request. Có thể:

- Lấy mẫu 1%, 5% hoặc theo loại endpoint.
- Ưu tiên request đại diện cho luồng quan trọng.
- Loại bỏ request có payload lớn hoặc chứa dữ liệu nhạy cảm nếu chưa có phương án masking.
- Giới hạn QPS, concurrency, timeout và queue của shadow.
- Bỏ mirror khi shadow quá tải thay vì làm chậm request production.

Sampling không được khiến nhóm traffic quan trọng bị bỏ sót mà không có kiểm thử bổ sung. Ghi rõ tỷ lệ thực tế và điều kiện lọc để diễn giải kết quả.

### 11.2. Giảm thiểu dữ liệu nhạy cảm

Bản sao request có thể chứa access token, cookie, địa chỉ, số điện thoại, email, dữ liệu thanh toán hoặc thông tin cá nhân. Trước khi mirror:

- Chỉ forward header cần thiết; bỏ cookie/session token và credential production.
- Mask/tokenize trường nhạy cảm trong body nếu vẫn có thể kiểm thử.
- Dùng synthetic identity hoặc token riêng cho shadow.
- Hạn chế quyền truy cập log, trace và shadow database.
- Đặt retention ngắn và quy trình xóa dữ liệu thử nghiệm.
- Không ghi full payload vào log mặc định.

Nếu việc masking làm thay đổi logic cần kiểm thử, dùng snapshot dữ liệu đã được phê duyệt hoặc test fixture có kiểm soát. Không lấy dữ liệu production nguyên trạng rồi mở rộng quyền truy cập cho môi trường shadow.

### 11.3. Không làm ảnh hưởng production

Mirror thêm request có nghĩa là tăng tải cho network, Gateway, cluster và có thể cho dependency đọc. Theo dõi:

- CPU/memory của shadow và Gateway.
- DB read QPS, replication lag và connection pool.
- Network bandwidth, packet loss và request timeout.
- Queue depth của hệ thống mirror.
- Error rate và latency của request gốc.

Nếu mirror làm tăng latency hoặc saturation của production, giảm sampling hoặc tắt mirror. Request gốc luôn được ưu tiên hơn bản sao.

## 12. So sánh kết quả shadow mà không thực hiện side effect

Mục tiêu là so sánh hành vi v1 và v2, không phải để cả hai ghi cùng một trạng thái thật.

Có thể so sánh:

- Response status và response body đã loại bỏ field không ổn định.
- Kết quả tính toán như phí, chiết khấu, thuế, tồn kho dự kiến.
- SQL query plan, số truy vấn, latency và lỗi schema.
- Event payload dự kiến trước khi publish.
- Notification content được tạo trong sink.
- Quyết định business rule và mã lỗi.

Không so sánh trực tiếp những trường biến động như timestamp, generated ID hoặc thứ tự field nếu chúng không có ý nghĩa nghiệp vụ. Chuẩn hóa kết quả trước khi diff.

Ví dụ:

```text
Request ID: req-123

v1 (production response):
  orderTotal = 250000
  discount = 20000
  status = accepted

v2 (shadow result):
  orderTotal = 250000
  discount = 25000
  status = accepted

Comparison:
  status matches
  orderTotal differs
  discount differs
  -> record a shadow discrepancy
  -> do not update production order or charge payment
```

Nếu v2 tính giảm giá khác, ghi discrepancy vào shadow result store để đội phát triển phân tích. Không gọi API điều chỉnh đơn hoặc charge lại để “xác nhận” kết quả.

## 13. Kiểm chứng rằng shadow không tạo side effect production

Một lần thử mirror chỉ được xem là an toàn khi có bằng chứng từ tầng ứng dụng và hạ tầng.

| Kiểm tra | Bằng chứng mong đợi | Nơi xác minh |
|---|---|---|
| Database production | Không có write từ shadow identity | DB audit/activity log, DB role |
| Payment live | Không có request từ shadow workload | Egress log, provider dashboard, credential inventory |
| Email/SMS/push | Không có delivery từ shadow | Provider delivery log, notification sink |
| Production queue | Không có publish từ shadow identity | Broker ACL/audit, topic metrics |
| Webhook đối tác | Không có kết nối outbound tới endpoint live | Firewall/egress log |
| Object storage | Không có write/delete vào bucket production | IAM audit và storage access log |
| Shadow database | Có dữ liệu thử nghiệm đúng release/request ID | Shadow DB audit |
| Shadow notification sink | Payload được ghi nhận nhưng không gửi ra ngoài | Sink dashboard |
| Traffic gốc | Response production vẫn do Stable trả và không tăng latency đáng kể | Gateway metrics và trace |

Nên có test tự động kiểm tra:

1. Shadow Pod không thể đọc production payment/notification secrets.
2. Shadow DB role không có quyền ghi production.
3. Network policy chặn endpoint live.
4. Gọi payment/notification adapter trong shadow chỉ tạo record trong stub/sink.
5. Publish event trong shadow chỉ xuất hiện ở shadow topic.
6. Tắt shadow mode hoặc thiếu cấu hình an toàn phải fail-closed.

Đừng chỉ kiểm tra “không thấy email” bằng inbox. Provider có thể đã nhận request nhưng chưa giao thành công. Cần đối chiếu cả provider request/delivery log và egress log.

## 14. Runbook khi phát hiện shadow đã tạo side effect

Nếu phát hiện request mirror đã chạm dependency production, hành động theo thứ tự:

1. **Dừng mirror ngay** tại Gateway/service mesh/cloud load balancer để không tạo thêm bản sao.
2. **Chặn egress** của shadow workload tới payment, notification, webhook, broker và DB production.
3. **Thu thập bằng chứng:** request ID, trace ID, release ID, Pod identity, DB audit, payment provider log, notification/broker log.
4. **Xác định phạm vi:** số request đã mirror, thời điểm, loại side effect, đối tượng dữ liệu và giao dịch liên quan.
5. **Không tự động xóa hoặc hoàn tiền** khi chưa đối soát. Refund, cancel order hoặc xóa record cũng là side effect cần được phê duyệt và ghi audit.
6. **Đối soát và compensation:** làm việc với owner nghiệp vụ/provider để xử lý charge, email, đơn hàng hoặc message bị lặp theo runbook phù hợp.
7. **Khôi phục môi trường shadow:** bỏ live credential, sửa adapter, policy và test; chỉ bật mirror lại sau khi các kiểm tra không-side-effect PASS.
8. **Ghi nhận nguyên nhân và phòng ngừa:** xác định lớp kiểm soát nào bị thiếu, cập nhật test và cảnh báo.

Nếu có khả năng thanh toán thật hoặc dữ liệu nhạy cảm bị tác động, kích hoạt quy trình incident/security tương ứng. Việc xóa Pod shadow không thu hồi giao dịch, email hoặc event đã phát.

## 15. Bài thực hành: mirror checkout-api v2 mà không tạo giao dịch lặp

**Bối cảnh:** `checkout-api:v1` đang xử lý đơn hàng production. Đội phát triển muốn mirror 5% request sang `checkout-api:v2-shadow` để so sánh cách tính phí và khuyến mãi. Request có thể tạo đơn, giữ tồn kho, gọi payment, publish event và gửi email.

### Nhiệm vụ

1. Vẽ luồng request gốc và request mirror, chỉ rõ response nào được trả cho client.
2. Liệt kê mọi side effect trong luồng tạo đơn: DB, inventory, payment, event, notification, webhook và worker.
3. Tạo namespace và service account riêng cho shadow.
4. Cấu hình shadow DB riêng hoặc read-only replica; xác minh DB role không có quyền ghi production.
5. Thay payment adapter bằng stub hoặc sandbox account; chứng minh không có production payment credential.
6. Thay notification sender bằng sink; kiểm tra email/SMS/push chỉ được ghi vào inbox thử nghiệm.
7. Tách broker/topic và consumer group; bảo đảm không có event shadow trong production topic.
8. Tắt scheduler và worker có thể chạy job production.
9. Áp dụng egress policy, sau đó thử kết nối tới payment live và notification provider; kết quả phải bị chặn.
10. Mirror một tập request đã chọn, so sánh response/business calculation v1-v2 và lưu discrepancy vào shadow store.
11. Đối chiếu DB audit, provider log, broker audit và egress log để chứng minh không có side effect production.
12. Mô phỏng cấu hình sai endpoint payment live trong staging; xác nhận network/credential policy vẫn ngăn request.
13. Dừng mirror, thu hồi tài nguyên thử nghiệm và ghi báo cáo.

### Mẫu bảng kiểm thử

| Thử nghiệm | Kết quả mong đợi | Bằng chứng |
|---|---|---|
| Mirror request đọc | v1 trả response cho client; v2 chỉ tạo shadow result | Gateway trace |
| Mirror request tạo đơn | v2 không ghi production order | DB audit |
| Shadow gọi payment adapter | Stub trả simulated; không charge live | Adapter log và provider log |
| Shadow tạo notification | Sink lưu payload; không gửi email/SMS/push | Sink dashboard và provider log |
| Shadow publish event | Chỉ có event trong shadow topic | Broker audit |
| Shadow gọi webhook live | Kết nối bị chặn | Egress log |
| Shadow ghi dữ liệu thử nghiệm | Chỉ xuất hiện ở shadow DB | Shadow DB audit |
| Shadow vượt quota tải | Mirror bị giảm/bỏ; request gốc vẫn ổn định | Gateway metrics |

### Câu hỏi tự kiểm tra

1. **Gateway chỉ bỏ qua response shadow, vậy đã đủ ngăn side effect chưa?**  
   *Chưa. Backend shadow vẫn thực thi code và có thể ghi DB, charge payment hoặc gửi thông báo nếu có quyền và dependency production.*

2. **Có thể dùng idempotency key để cho shadow gọi payment production không?**  
   *Không. Idempotency không bảo đảm mọi side effect được chống trùng và không thay thế việc chặn live credentials/egress.*

3. **Vì sao DB transaction rollback ở cuối request không đủ an toàn?**  
   *Trigger, stored procedure, message publish hoặc external API có thể đã tạo side effect ngoài transaction.*

4. **Shadow có thể dùng production read replica không?**  
   *Có thể nếu được phê duyệt, chỉ đọc, giới hạn tải và bảo vệ dữ liệu; không được dùng credential ghi hoặc kết nối tới primary với quyền ghi.*

5. **Tại sao phải tách queue và consumer group?**  
   *Nếu shadow publish vào topic production, consumer thật có thể xử lý event và tạo tác động ngoài ý muốn.*

6. **Khi nào được bật lại mirror sau sự cố?**  
   *Sau khi xác định nguyên nhân, thu hồi quyền/credential live, xác minh DB, payment, notification, queue và egress isolation bằng kiểm thử.*

## 16. Checklist trước khi bật traffic mirroring

**Luồng traffic**

- [ ] Request gốc vẫn được Stable xử lý và trả response.
- [ ] Response shadow bị bỏ qua, không tham gia load balancing thông thường.
- [ ] Có sampling, rate limit và giới hạn concurrency.
- [ ] Có request ID/trace ID để truy vết bản sao.

**Cô lập side effect**

- [ ] Shadow chạy với namespace/service account riêng.
- [ ] Không có production payment/notification credential.
- [ ] Database production chỉ đọc hoặc hoàn toàn không được kết nối; mọi write dùng shadow DB riêng.
- [ ] Payment dùng stub/sandbox, không gọi endpoint live.
- [ ] Notification dùng sink, không gửi email/SMS/push thật.
- [ ] Event/queue, consumer group và DLQ được tách riêng.
- [ ] Webhook, storage, cache và worker được cô lập.
- [ ] Scheduler/cron production không chạy trong shadow.
- [ ] Egress policy chặn dependency production có side effect.

**Kiểm chứng và vận hành**

- [ ] Đã thử quyền DB, payment adapter, notification sink và broker ACL.
- [ ] Đã xác minh bằng audit log/provider log rằng không có side effect production.
- [ ] Payload/header/credential nhạy cảm được loại bỏ hoặc masking phù hợp.
- [ ] Shadow load không ảnh hưởng latency và capacity production.
- [ ] Có nút dừng mirror và runbook xử lý sự cố.
- [ ] Chỉ bật lại sau khi kiểm tra an toàn đạt và owner chấp thuận.

**Kết luận:** traffic mirroring cho phép kiểm tra phiên bản mới bằng request thật mà không thay đổi response người dùng, nhưng bản sao vẫn thực thi code và có thể tạo side effect. Muốn ngăn ghi dữ liệu, thanh toán hoặc gửi thông báo lặp, phải cô lập danh tính, database, payment, notification, queue, webhook và network egress; dùng stub/sink/sandbox cho thao tác ngoài hệ thống; sau đó chứng minh bằng audit log và kiểm thử rằng shadow không thể tác động production.
