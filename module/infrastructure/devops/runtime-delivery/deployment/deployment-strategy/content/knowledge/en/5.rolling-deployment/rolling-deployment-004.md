# Đảm bảo phiên bản cũ và mới tương thích trong thời gian cùng phục vụ

Trong Rolling Update, Kubernetes thay thế Pod theo từng đợt. Vì vậy, trong một khoảng thời gian, request có thể được xử lý bởi cả phiên bản cũ và phiên bản mới. Hai phiên bản thường cùng truy cập database, cache, message broker và API nội bộ. Nếu chúng không hiểu cùng một hợp đồng dữ liệu, một Pod mới có thể ghi dữ liệu khiến Pod cũ đọc lỗi, hoặc consumer cũ không xử lý được message do producer mới tạo ra.

Bài học này thuộc chương **Triển khai cuốn chiếu** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Nội dung tập trung vào cách thiết kế tương thích giữa các phiên bản trong thời gian cùng phục vụ, xây dựng thứ tự triển khai an toàn, kiểm soát schema và message, dùng feature flag, kiểm tra điều kiện Kubernetes và chuẩn bị rollback.

## 1. Vì sao hai phiên bản phải tương thích?

Rolling Update không thay tất cả Pod cùng một thời điểm. Controller tạo một số Pod mới, chờ chúng sẵn sàng rồi giảm dần Pod cũ theo cấu hình rollout. Trong thời gian chuyển tiếp, Service có thể phân phối request tới cả hai nhóm Pod.

```text
Client
  |
  v
Service / Ingress
  |
  +---------------------+
  |                     |
  v                     v
Pod v1 (cũ)          Pod v2 (mới)
  |                     |
  +----------+----------+
             |
             v
      Database / Cache
      Queue / API nội bộ
```

Ví dụ, `v2` đổi trường `shipping_address` thành `delivery_address`. Nếu migration xóa cột cũ trước khi Pod `v1` kết thúc, các request còn được gửi tới `v1` có thể thất bại. Nếu `v2` ghi địa chỉ mới vào một định dạng mà `v1` không đọc được, rollback ứng dụng về `v1` cũng có thể gây lỗi dù thao tác rollback Kubernetes thành công.

Tương thích cần được xem xét ở nhiều ranh giới:

- **Database:** schema, kiểu dữ liệu, constraint, giá trị mặc định, quy tắc ghi và cách đọc.
- **API:** request/response, field bắt buộc, mã lỗi, enum, authentication và hành vi mặc định.
- **Message/event:** schema message, thứ tự field, version, producer và consumer.
- **Cache/session:** cache key, cấu trúc value, session, token và dữ liệu tạm được chia sẻ.
- **File/object:** định dạng, tên, đường dẫn, metadata và cách serialize.
- **Job/worker:** payload tác vụ, checkpoint, retry và khả năng xử lý message được tạo bởi phiên bản khác.

Kubernetes chỉ điều phối số lượng Pod và tiến trình thay thế theo chiến lược Deployment. Nó không tự kiểm tra rằng `v1` và `v2` tương thích với dữ liệu hay giao thức của nhau.

## 2. Xác định ma trận tương thích trước khi phát hành

Trước khi triển khai, liệt kê các phiên bản có thể cùng tồn tại và các hợp đồng mà chúng sử dụng. Không chỉ kiểm tra `v2` với schema mới; cần kiểm tra cả `v1` với dữ liệu do `v2` tạo ra và `v2` với dữ liệu cũ.

| Thành phần | Câu hỏi kiểm tra |
| --- | --- |
| Ứng dụng cũ + schema hiện tại | `v1` có tiếp tục đọc/ghi được trong lúc rollout không? |
| Ứng dụng mới + schema hiện tại | `v2` có chạy được trước khi migration hoàn tất không? |
| Ứng dụng cũ + dữ liệu do bản mới ghi | `v1` có đọc được giá trị mới hoặc message mới không? |
| Ứng dụng mới + dữ liệu cũ | `v2` có xử lý bản ghi chưa backfill, field null hoặc message tồn đọng không? |
| Worker cũ + message mới | Consumer cũ có hiểu payload mới không, hoặc có thể tránh nhận payload đó không? |
| Rollback + trạng thái dữ liệu hiện tại | Phiên bản trước có thể tiếp tục phục vụ an toàn sau khi `v2` đã ghi dữ liệu không? |

Một ma trận nhỏ cho thay đổi địa chỉ giao hàng có thể như sau:

| Kết hợp | Kết quả mong muốn | Cách bảo đảm |
| --- | --- | --- |
| `v1` + schema A | Hoạt động | Trạng thái hiện tại |
| `v1` + schema A+B | Hoạt động | Giữ cột A; cột B bổ sung và không bắt buộc với `v1` |
| `v2` + schema A+B | Hoạt động | `v2` đọc dữ liệu cũ và mới; ghi theo quy tắc chuyển tiếp |
| `v1` + dữ liệu mới từ `v2` | Hoạt động trong cửa sổ rollback | Không ghi giá trị mà `v1` không hiểu; duy trì dữ liệu tương thích |
| `v2` + dữ liệu cũ chưa backfill | Hoạt động | Đọc fallback hoặc backfill trước khi yêu cầu dữ liệu mới |

Nếu một kết hợp không được hỗ trợ, phải có cơ chế ngăn hai phiên bản hoặc hai thành phần đó cùng xử lý dữ liệu trong giai đoạn liên quan. Ví dụ, tạm tắt tính năng ghi định dạng mới bằng feature flag cho đến khi mọi Pod cũ đã rời khỏi Service.

## 3. Dùng expand–migrate–contract cho thay đổi database

Mẫu **expand → migrate → contract** chia thay đổi schema thành các bước nhỏ để giữ khả năng tương thích trong suốt vòng đời phát hành.

Giả sử bảng `orders` đang có cột `shipping_address`, nhóm muốn chuyển sang `delivery_address`.

### Bước 1 — Expand: bổ sung schema tương thích

Thêm cột mới theo cách không làm hỏng phiên bản cũ. Ví dụ, thêm cột nullable hoặc có giá trị mặc định an toàn; giữ cột cũ trong suốt giai đoạn chuyển tiếp.

```sql
ALTER TABLE orders
ADD COLUMN delivery_address TEXT NULL;
```

Đây là ví dụ cho một hệ quản trị hỗ trợ cú pháp trên. Cần kiểm tra lock, thời gian thực thi, dung lượng và tác động tới bảng lớn trước khi chạy production. Một thay đổi có vẻ chỉ là `ADD COLUMN` vẫn có thể gây lock hoặc ảnh hưởng hiệu năng tùy hệ quản trị và phiên bản.

Sau bước expand, `v1` tiếp tục sử dụng `shipping_address`. `v2` có thể được thiết kế để đọc `delivery_address` nếu đã có, nếu chưa thì đọc `shipping_address` làm fallback.

### Bước 2 — Migrate: chuyển đổi và đối soát dữ liệu

Backfill các bản ghi cũ sang cột mới theo lô có giới hạn để tránh tạo tải đột biến. Ví dụ minh họa:

```sql
UPDATE orders
SET delivery_address = shipping_address
WHERE delivery_address IS NULL;
```

Với bảng lớn, không nên mặc định chạy một câu lệnh cập nhật toàn bảng trong giờ cao điểm. Hãy chia batch, theo dõi lock, replication lag, CPU, I/O và số bản ghi còn thiếu. Thiết kế backfill có thể chạy lại an toàn nếu job bị gián đoạn.

Trong giai đoạn hai phiên bản cùng chạy, cần thống nhất quy tắc ghi. Một lựa chọn là release trung gian đọc/ghi cả hai cột; lựa chọn khác là giữ `v2` chỉ đọc cột mới nhưng chưa bật đường ghi mới cho tới khi mọi `v1` đã rời khỏi phục vụ. Chọn cách nào phụ thuộc khả năng tương thích, yêu cầu nhất quán và khả năng rollback.

Không nên dual-write một cách tùy tiện. Nếu ghi hai cột trong hai thao tác độc lập, một thao tác có thể thành công còn thao tác kia thất bại. Cần transaction, cơ chế đồng bộ có thể retry, hoặc một nguồn dữ liệu chuẩn cùng quy trình đối soát rõ ràng.

### Bước 3 — Contract: loại bỏ cấu trúc cũ

Chỉ xóa `shipping_address` sau khi:

- Không còn Pod, worker, job hoặc consumer nào đọc/ghi cột cũ.
- Dữ liệu mới đã được backfill và đối soát.
- Không còn phiên bản cũ cần dùng trong cửa sổ rollback.
- Dashboard và log không còn ghi nhận truy cập vào cấu trúc cũ trong khoảng quan sát phù hợp.
- Chủ dữ liệu đã chấp thuận việc loại bỏ và có kế hoạch phục hồi nếu kết quả sai.

Contract thường nên là một thay đổi riêng sau khi phát hành `v2` ổn định. Không ghép việc xóa cột cũ vào cùng đợt rollout đầu tiên nếu vẫn cần khả năng rollback về `v1`.

```text
Release A: ứng dụng v1, schema A
       |
       v
Expand: ứng dụng vẫn dùng A, schema A+B
       |
       v
Release tương thích: v1/v2 có thể cùng chạy trên A+B
       |
       v
Migrate: backfill, dual-read/dual-write theo thiết kế, đối soát
       |
       v
Release v2: chỉ còn phụ thuộc B, hết cửa sổ rollback v1
       |
       v
Contract: loại bỏ A trong một thay đổi riêng
```

## 4. Bảo đảm tương thích theo chiều đọc và ghi

Một thay đổi có thể tương thích khi đọc nhưng không tương thích khi ghi. Cần kiểm tra riêng hai hướng.

**Tương thích khi đọc (reader compatibility):** phiên bản có thể đọc dữ liệu được tạo bởi phiên bản khác. Ví dụ, `v2` chấp nhận bản ghi cũ thiếu `delivery_address` và dùng fallback từ `shipping_address`.

**Tương thích khi ghi (writer compatibility):** dữ liệu do phiên bản mới ghi vẫn có thể được phiên bản cũ hoặc consumer hiện tại hiểu trong thời gian cùng phục vụ. Ví dụ, `v2` chưa ghi giá trị enum `DELIVERY_LOCKER` nếu `v1` chỉ biết `HOME` và `PICKUP_POINT`.

Các câu hỏi nên được trả lời trong review:

- Field mới có thể để null trong thời gian chuyển tiếp không?
- Giá trị mặc định có giữ nguyên ý nghĩa nghiệp vụ với phiên bản cũ không?
- Thay đổi kiểu dữ liệu có làm mất độ chính xác hoặc vượt giới hạn cũ không?
- Có thêm enum, trạng thái hoặc mã lỗi mà client cũ không biết không?
- Phiên bản cũ có bỏ qua field lạ hay từ chối toàn bộ payload?
- Khi ghi dữ liệu, có transaction bảo đảm các field liên quan cùng được cập nhật không?
- Nếu request retry, thao tác có idempotent và không tạo dữ liệu trùng không?

Đối với API JSON, việc thêm field tùy chọn thường ít phá vỡ hơn việc đổi tên hoặc xóa field. Tuy nhiên, vẫn cần kiểm tra client có validator từ chối field lạ hay không. Đổi một field từ tùy chọn thành bắt buộc, thay đổi đơn vị đo hoặc đổi ý nghĩa của giá trị hiện có đều có thể là thay đổi breaking dù tên field không đổi.

## 5. Triển khai API và microservice theo thứ tự tương thích

Với hệ thống nhiều service, một release có thể ảnh hưởng tới producer, consumer và client ở các lịch triển khai khác nhau. Quy tắc hữu ích là **mở rộng khả năng hiểu trước, rồi mới phát ra định dạng mới**.

Ví dụ, service A bắt đầu thêm field `deliveryWindow` vào event `OrderCreated`, còn service B là consumer:

1. Phát hành consumer B có thể đọc cả message cũ và message có `deliveryWindow`; nếu field chưa có, dùng hành vi mặc định tương thích.
2. Xác minh toàn bộ consumer liên quan đã được cập nhật và không còn phiên bản cũ không hiểu schema mới.
3. Phát hành producer A bắt đầu phát field mới, ban đầu có thể điều khiển bằng feature flag.
4. Theo dõi lỗi deserialize, dead-letter queue, retry và độ trễ xử lý.
5. Chỉ ngừng hỗ trợ schema cũ sau khi hết retention/replay window và xác nhận không còn message cũ cần xử lý.

Đối với REST/gRPC API, service cung cấp nên duy trì endpoint và field cũ trong khoảng tương thích đã công bố. Client nên bỏ qua field không biết nếu giao thức và thư viện hỗ trợ, đồng thời xử lý trạng thái hoặc enum chưa nhận diện theo cách an toàn. Với gRPC/Protocol Buffers, cần tuân thủ quy tắc tương thích schema và không tái sử dụng field number đã xóa.

Không triển khai đồng thời một producer phát schema mới và một consumer chưa được kiểm tra khả năng đọc schema đó. Với hệ thống event-driven, message có thể tồn tại trong queue lâu hơn thời gian rollout; consumer mới vẫn phải xử lý được message cũ sau khi toàn bộ producer đã nâng cấp.

## 6. Tương thích cache, session, file và tác vụ nền

Database không phải nơi duy nhất chứa hợp đồng giữa phiên bản. Các thành phần sau cũng cần được kiểm tra:

| Thành phần | Rủi ro khi hai phiên bản cùng chạy | Cách giảm rủi ro |
| --- | --- | --- |
| Cache key/value | `v2` ghi value mới, `v1` deserialize thất bại | Version hóa key, hỗ trợ đọc cả format cũ/mới, tránh đổi format đột ngột |
| Session/token | Phiên bản mới tạo token mà bản cũ không xác thực được | Duy trì khả năng xác thực token cũ trong cửa sổ rollback; quản lý key rotation có overlap |
| File/object | Bản mới ghi định dạng mà bản cũ không đọc được | Dùng định dạng tương thích hoặc ghi song song có kiểm soát; giữ reader cũ trong thời gian chuyển đổi |
| Queue/job | Worker cũ không hiểu payload mới hoặc job đang chạy bị dừng | Nâng consumer trước producer; retry idempotent; lưu schema version |
| Cron/scheduler | Hai phiên bản cùng chạy một lịch và tạo tác vụ trùng | Leader election, distributed lock hoặc chỉ định một scheduler owner |
| Search index | Mapping mới không tương thích query cũ | Version index, reindex và chuyển alias sau khi kiểm tra |

Với cache, việc xóa toàn bộ cache khi rollout có thể tạo tải dồn lên database. Cần cân nhắc warm-up, TTL, namespace và khả năng chịu tải của backend. Với session, cần kiểm tra cookie, token, signing key và thời gian sống; nếu v2 xoay khóa, bản cũ có thể cần giữ khả năng xác minh khóa trước trong thời gian rollback.

Với worker, không chỉ kiểm tra payload. Hãy xem xét tác vụ đang chạy khi Pod bị terminate, checkpoint, visibility timeout, retry và dead-letter queue. Một job có thể được xử lý lại sau rollout; thao tác nghiệp vụ phải chống xử lý lặp.

## 7. Điều khiển tính năng mới bằng feature flag

Feature flag giúp tách việc triển khai mã khỏi việc kích hoạt hành vi mới. Nhóm có thể triển khai `v2` tới toàn bộ Pod nhưng giữ tính năng ghi schema mới ở trạng thái tắt cho đến khi xác nhận không còn Pod cũ.

Ví dụ logic minh họa:

```text
if feature_flag("write_delivery_address") is enabled:
    ghi delivery_address theo hợp đồng mới
else:
    tiếp tục ghi theo hợp đồng tương thích cũ
```

Khi dùng flag, cần định nghĩa:

- Chủ sở hữu flag và người có quyền bật/tắt.
- Giá trị mặc định an toàn nếu dịch vụ flag không truy cập được.
- Phạm vi áp dụng: toàn hệ thống, nhóm người dùng, tenant hay tỷ lệ traffic.
- Metric để xác nhận hành vi sau khi bật.
- Cách tắt khẩn cấp và ảnh hưởng của việc tắt đối với dữ liệu đã ghi.
- Thời điểm dọn flag sau khi kết thúc giai đoạn chuyển tiếp.

Feature flag không thay thế tương thích schema. Nếu dữ liệu đã được ghi theo định dạng mới và bản cũ không thể đọc, tắt flag không tự chuyển đổi dữ liệu đã tồn tại. Flag cũng cần tránh tạo ra quá nhiều tổ hợp hành vi khó kiểm thử.

## 8. Cấu hình Rolling Update và tín hiệu sức khỏe trên Kubernetes

Deployment RollingUpdate thường được cấu hình bằng `maxSurge` và `maxUnavailable`:

- `maxSurge` giới hạn số Pod vượt quá `replicas` mong muốn trong lúc rollout.
- `maxUnavailable` giới hạn số Pod có thể không khả dụng trong lúc rollout.

Ví dụ:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            failureThreshold: 3
```

Với `replicas: 4`, cấu hình trên yêu cầu không chủ động giảm số Pod khả dụng dưới mức mong muốn trong quá trình rollout và cho phép tạo thêm tối đa một Pod vượt số replica. Cần có đủ CPU, RAM, quota, IP và node capacity cho Pod tăng thêm. `maxUnavailable: 0` không có nghĩa là hệ thống không thể gián đoạn: readiness sai, lỗi ứng dụng, thiếu capacity, dependency lỗi hoặc kết nối bị cắt vẫn có thể làm request thất bại.

`minReadySeconds` yêu cầu Pod phải duy trì Ready trong một khoảng thời gian trước khi được xem là Available. `progressDeadlineSeconds` đặt giới hạn thời gian Deployment được phép không tiến triển trước khi báo điều kiện tiến độ thất bại; nó không tự động rollback phiên bản. `terminationGracePeriodSeconds` cho ứng dụng thời gian thoát có kiểm soát, nhưng cần phối hợp với `preStop`, ingress và timeout của client.

Theo dõi rollout bằng:

```bash
kubectl rollout status deployment/checkout-api -n checkout
kubectl get deployment checkout-api -n checkout
kubectl get pods -n checkout -l app=checkout-api -w
kubectl get endpointslice -n checkout -l kubernetes.io/service-name=checkout-api
kubectl describe deployment checkout-api -n checkout
```

EndpointSlice giúp quan sát endpoint được Service chọn, nhưng trạng thái endpoint vẫn không chứng minh hợp đồng dữ liệu đúng. Cần đo request theo `version`/`release` và chạy kiểm tra nghiệp vụ xuyên suốt giai đoạn hai phiên bản cùng phục vụ.

## 9. Kiểm tra tương thích trước và trong rollout

Một bộ kiểm tra nên có cả kiểm thử tự động và quan sát ở môi trường chạy thật:

| Lớp kiểm tra | Nội dung | Tín hiệu cần theo dõi |
| --- | --- | --- |
| Contract test | Consumer/provider tuân thủ hợp đồng API/event | Contract test pass; không có field hoặc enum breaking |
| Migration test | Nâng schema từ trạng thái cũ; đọc/ghi bằng cả phiên bản liên quan | Migration duration, lock, lỗi truy vấn, dữ liệu null |
| Compatibility test | `v1` và `v2` chạy đồng thời trên cùng schema/dữ liệu thử | Lỗi deserialize, lỗi SQL, lỗi nghiệp vụ |
| Rollback test | Đưa ứng dụng về phiên bản cũ sau khi v2 đã ghi dữ liệu | Khả năng đọc dữ liệu, request thành công, không mất giao dịch |
| Synthetic test | Luồng đọc/ghi đại diện qua Service/Ingress | HTTP status, latency, mã kết quả nghiệp vụ |
| Runtime observation | Metric/log/trace phân theo release | 5xx, timeout, p95/p99, restart, queue lag |

Không chỉ nhìn tỷ lệ lỗi tổng. Nếu 10% request vào `v1` bị lỗi nhưng `v2` vẫn tốt, metric gộp có thể che khuất vấn đề. Gắn nhãn release/version vào telemetry và kiểm tra theo đường đi thực tế.

Một số điều kiện nên khiến rollout dừng lại:

- `v2` không đạt readiness hoặc liên tục restart.
- Lỗi truy vấn do schema, lỗi deserialize message hoặc lỗi contract tăng.
- p95/p99 latency, timeout hoặc 5xx vượt ngưỡng đã định.
- Số giao dịch thành công, số message xử lý hoặc dữ liệu đối soát lệch baseline.
- Phiên bản cũ bắt đầu lỗi sau khi phiên bản mới ghi dữ liệu.
- Không còn đủ capacity hoặc rollout không tiến triển trong giới hạn cho phép.

## 10. Rollback khi hai phiên bản đã cùng ghi dữ liệu

Rollback chỉ an toàn nếu phiên bản đích hiểu được trạng thái dữ liệu hiện tại. Trước khi chạy `kubectl rollout undo`, cần xác định:

1. `v2` đã chạy migration nào và migration có thay đổi phá hủy không?
2. `v2` đã ghi giá trị, event hoặc file mà `v1` không hiểu chưa?
3. Có consumer cũ đang xử lý message mới không?
4. Có thể tắt hành vi mới bằng feature flag mà vẫn giữ dữ liệu nhất quán không?
5. Nếu không thể rollback ứng dụng, có bản sửa roll forward an toàn không?

Khi schema vẫn tương thích và dữ liệu không làm hỏng bản cũ, có thể dùng:

```bash
kubectl rollout history deployment/checkout-api -n checkout
kubectl rollout undo deployment/checkout-api -n checkout
kubectl rollout status deployment/checkout-api -n checkout
```

Lệnh này khôi phục Pod template về revision trước. Nó không đảo ngược migration database, message đã phát, cache, file hoặc giao dịch. Nếu rollback ứng dụng trong khi `v2` vẫn tiếp tục ghi dữ liệu ở một worker khác, sự cố có thể tiếp tục xảy ra. Phải dừng hoặc điều chỉnh toàn bộ producer/worker liên quan theo runbook.

Nếu dữ liệu mới không tương thích với bản cũ, ưu tiên đánh giá roll forward hoặc một bản trung gian có thể đọc cả hai định dạng. Restore dữ liệu chỉ được thực hiện khi đã xác định điểm khôi phục, giao dịch phát sinh sau điểm đó và cách đối soát để tránh mất dữ liệu hợp lệ.

## 11. Thực hành: nâng cấp schema trong lúc Rolling Update

**Bối cảnh:** `checkout-api:v1` đang chạy bốn replica. Nhóm phát hành `v2`, cần chuyển từ `shipping_address` sang `delivery_address`. Hệ thống dùng PostgreSQL, Kubernetes Deployment và một worker đọc event `OrderUpdated`.

### Phần A — Lập ma trận tương thích

1. Ghi lại schema hiện tại và các truy vấn mà `v1` đang sử dụng.
2. Liệt kê dữ liệu cũ có thể thiếu field mới hoặc chứa giá trị null.
3. Xác định cách `v2` đọc dữ liệu cũ và cách ghi để `v1` vẫn đọc được.
4. Kiểm tra worker có thể đọc event cũ và event mới hay không.
5. Ghi điều kiện khiến rollback về `v1` không còn an toàn.

### Phần B — Expand và chuẩn bị consumer

1. Thêm `delivery_address` theo cách tương thích, giữ `shipping_address`.
2. Cập nhật worker để đọc được event cũ và mới; chạy contract test.
3. Triển khai worker tương thích và xác minh queue không tăng lỗi deserialize.
4. Backfill dữ liệu theo batch, ghi số bản ghi thành công/thất bại và kiểm tra chênh lệch.

### Phần C — Rolling Update ứng dụng

1. Đặt `maxSurge` và `maxUnavailable` phù hợp capacity; bật telemetry phân theo release.
2. Bắt đầu rollout `v2`, theo dõi số Pod Ready và EndpointSlice.
3. Trong lúc `v1` và `v2` cùng chạy, tạo request đọc/ghi thử nghiệm qua Service.
4. Kiểm tra dữ liệu do `v2` ghi có thể được `v1` đọc; kiểm tra `v2` đọc được bản ghi chưa backfill.
5. Quan sát lỗi SQL, lỗi event, latency, queue lag và kết quả nghiệp vụ.

### Phần D — Thử rollback có kiểm soát

Trong môi trường thực hành, tạo dữ liệu bằng `v2`, sau đó rollback Deployment về `v1` nếu ma trận tương thích dự đoán cho phép. Xác nhận `v1` đọc/ghi đúng và không có message bị bỏ sót. Tiếp theo, thử một trường hợp dữ liệu mới mà `v1` không hiểu trong môi trường cô lập; ghi nhận vì sao rollback ứng dụng không còn an toàn và đề xuất roll forward.

### Phần E — Contract sau cửa sổ tương thích

Chỉ khi toàn bộ Pod/worker cũ đã được loại bỏ, dữ liệu đã đối soát và cửa sổ rollback đã kết thúc, mới lập một change riêng để ngừng ghi/đọc `shipping_address` và sau đó loại bỏ cột. Ghi nhận bằng chứng rằng không còn consumer truy cập cấu trúc cũ.

### Phiếu ghi kết quả

| Phép kiểm | Kết quả cần ghi |
| --- | --- |
| `v1` với schema A+B | Đọc/ghi thành công? |
| `v2` với dữ liệu cũ | Có fallback/backfill đúng? |
| `v1` đọc dữ liệu do `v2` ghi | Tương thích trong cửa sổ rollback? |
| Consumer cũ với event mới | Có lỗi deserialize hoặc message vào DLQ? |
| Rolling Update | Pod Ready, endpoint, thời gian rollout và capacity |
| Quan sát nghiệp vụ | 5xx, latency, đơn thành công, queue lag và đối soát |
| Rollback | Phiên bản cũ có đọc dữ liệu hiện tại an toàn? |
| Contract | Có bằng chứng không còn consumer phụ thuộc schema cũ? |

## 12. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Giải thích vì sao Rolling Update làm phiên bản cũ và mới cùng phục vụ trong một khoảng thời gian.
2. Lập ma trận tương thích theo cả chiều đọc, ghi và rollback.
3. Thiết kế expand–migrate–contract cho thay đổi database, bao gồm backfill và đối soát.
4. Xác định thứ tự triển khai producer/consumer và giữ khả năng đọc message cũ.
5. Đánh giá rủi ro với cache, session, file, API và job nền.
6. Cấu hình RollingUpdate, readiness và graceful shutdown phù hợp; hiểu giới hạn của các tham số rollout.
7. Thu thập metric theo phiên bản và chứng minh rollback an toàn hoặc giải thích khi nào phải roll forward.
8. Chỉ thực hiện contract sau khi hết cửa sổ tương thích và có bằng chứng không còn consumer cũ.

Rolling Update chỉ giữ được khả năng phục vụ khi từng thành phần có thể làm việc với các phiên bản đang tồn tại trong cùng thời điểm. Thiết kế hợp đồng tương thích, thứ tự triển khai và kiểm tra rollback là điều kiện để quá trình thay Pod diễn ra an toàn.
