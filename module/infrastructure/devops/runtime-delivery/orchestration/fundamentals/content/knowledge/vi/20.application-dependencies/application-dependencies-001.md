# Phân biệt thứ tự tạo tài nguyên với phụ thuộc đã sẵn sàng sử dụng

Một ứng dụng thường cần nhiều thành phần để hoạt động: database, message broker, cache, dịch vụ xác thực, API bên ngoài và cấu hình. Việc tạo các Kubernetes object theo một thứ tự nhất định không bảo đảm những thành phần đó đã sẵn sàng khi ứng dụng bắt đầu. Deployment có thể được tạo trước database, nhưng Pod database vẫn đang khởi động; Service có thể đã có ClusterIP nhưng chưa có endpoint Ready; DNS có thể phân giải tên dịch vụ trong khi ứng dụng phía sau chưa nhận request.

Để xử lý đúng, cần phân biệt **tài nguyên đã được khai báo**, **workload đã chạy**, **dependency đã sẵn sàng** và **ứng dụng có thể phục vụ**. Kubernetes điều phối các object bằng nhiều controller độc lập và hội tụ dần về trạng thái mong muốn. Ứng dụng vẫn phải quản lý kết nối tới dependency trong suốt vòng đời của nó, vì một dependency có thể mất kết nối sau khi startup đã hoàn tất.

## 1. Tạo tài nguyên không đồng nghĩa dependency đã sẵn sàng

Khi chạy `kubectl apply`, API server xác thực và lưu các object được gửi lên. Các controller sau đó quan sát object và thực hiện công việc của mình. Việc một lệnh apply thành công chỉ cho biết API server đã chấp nhận object; nó không có nghĩa Pod đã được schedule, image đã tải xong, container đã chạy hoặc ứng dụng đã kết nối thành công tới hệ thống phụ thuộc.

Ví dụ một ứng dụng gồm database và API:

1. Manifest tạo Secret chứa thông tin kết nối.
2. Manifest tạo Service cho database.
3. StatefulSet tạo Pod database.
4. Manifest tạo Deployment cho API.
5. Pod API được scheduler đặt lên node và container bắt đầu chạy.
6. Database vẫn đang recovery hoặc chưa nhận kết nối; API nhận lỗi kết nối dù mọi object đều đã tồn tại.

Kubernetes không cung cấp một thuộc tính dependency tổng quát kiểu “chỉ tạo Deployment này sau khi Deployment kia Ready”. Thứ tự file trong `kubectl apply -f` hoặc thứ tự tạo object trong một script không phải cơ chế bảo đảm readiness. Các controller hoạt động bất đồng bộ; tài nguyên có thể được tạo, cập nhật và phục hồi ở những thời điểm khác nhau.

### Bốn trạng thái cần tách biệt

| Trạng thái | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Resource exists | Object đã được API server lưu chưa? | Service `orders-db` đã tồn tại |
| Workload scheduled/running | Pod đã được gán node và container đang chạy chưa? | Pod database ở trạng thái Running |
| Dependency accepting connections | Thành phần có thực sự nhận kết nối và xử lý được yêu cầu cần thiết chưa? | Database đã hoàn tất recovery và chấp nhận login |
| Application ready | Ứng dụng đã hoàn tất khởi tạo và có thể phục vụ request chưa? | API đã mở listener, có cấu hình hợp lệ và dependency bắt buộc hoạt động |

Một Pod `Running` không nhất thiết `Ready`. Một Service có ClusterIP không nhất thiết có endpoint sẵn sàng. Một DNS lookup thành công không chứng minh dịch vụ đích có thể xử lý request.

## 2. Dependency graph và thứ tự khởi động

Trước khi triển khai, hãy lập danh sách dependency và xác định điều kiện cần cho từng thành phần. Ví dụ:

```mermaid
flowchart TD
    U[Client] --> G[Ingress / Gateway]
    G --> A[Orders API]
    A --> D[(Orders Database)]
    A --> C[(Cache)]
    A --> Q[Message Broker]
    A --> I[Identity Provider]
    W[Background Worker] --> Q
    W --> D
```

Trong sơ đồ, database là dependency bắt buộc của luồng giao dịch; cache có thể là dependency tùy chọn nếu API có fallback đọc database. API có thể cần broker để publish event và identity provider để xác minh token. Worker cần broker để nhận việc và database để ghi kết quả. Mỗi cạnh là một quan hệ phụ thuộc cần có chính sách startup, timeout, retry và xử lý khi dependency mất kết nối.

### Phân loại dependency

| Loại | Ý nghĩa | Ví dụ | Hướng xử lý |
| --- | --- | --- | --- |
| Hard dependency | Không thể thực hiện chức năng cốt lõi nếu thiếu | Database chứa dữ liệu giao dịch | Chưa Ready nếu không thể phục vụ; retry có giới hạn và báo trạng thái rõ ràng |
| Soft/optional dependency | Có thể hoạt động với chức năng giảm bớt | Cache, dịch vụ gợi ý, analytics | Cho phép degraded mode, fallback hoặc bỏ qua tác vụ phụ |
| Startup-only dependency | Cần trong lúc khởi tạo nhưng không cần gọi thường xuyên sau đó | Tải schema hoặc bootstrap metadata | Chờ hoàn tất có giới hạn, lưu trạng thái cần thiết và kiểm tra tính hợp lệ |
| Runtime dependency | Cần trong quá trình xử lý request hoặc background task | Database, broker, API thanh toán | Quản lý reconnect, timeout, retry và phục hồi liên tục |
| Control-plane/config dependency | Cung cấp cấu hình hoặc danh tính | Secret provider, config service, identity provider | Xác định cách cache, refresh và ứng phó khi nguồn không truy cập được |

Không phải mọi dependency đều cần làm Pod NotReady khi mất kết nối. Nếu cache không bắt buộc, ứng dụng có thể tiếp tục đọc database trực tiếp. Nếu identity provider tạm mất nhưng token đã được xác minh và cache key còn hợp lệ, một số request có thể vẫn xử lý được theo chính sách bảo mật. Quyết định phải dựa trên semantics của ứng dụng và yêu cầu an toàn dữ liệu.

### Tránh dependency cycle

Nếu A chỉ Ready khi B Ready, đồng thời B chỉ Ready khi A Ready, cả hai có thể chờ nhau vô hạn. Dependency graph nên được kiểm tra để phát hiện vòng phụ thuộc. Với thành phần cần discovery lẫn nhau, hãy tách điều kiện “có thể khởi động và tham gia discovery” khỏi điều kiện “đã sẵn sàng phục vụ traffic người dùng”.

Ví dụ các thành viên database cần tìm thấy nhau trước khi cluster hoàn tất bootstrap. Một headless Service có thể công bố địa chỉ thành viên theo chính sách phù hợp; ứng dụng database thực hiện quorum/election và chỉ báo readiness khi cụm đạt điều kiện phục vụ. Không đặt readiness phụ thuộc vào một peer đang chờ chính Pod đó Ready.

## 3. Service và DNS: tìm thấy địa chỉ không có nghĩa dịch vụ khỏe

Kubernetes Service cung cấp địa chỉ và tên DNS ổn định cho nhóm Pod. Trong cùng namespace, ứng dụng thường gọi Service bằng tên như `orders-db`; giữa namespace có thể dùng `orders-db.data.svc.cluster.local`.

Các loại Service có hành vi discovery khác nhau:

| Loại | Discovery | Điều cần hiểu |
| --- | --- | --- |
| ClusterIP | DNS thường trỏ tới ClusterIP của Service | Kết nối tới ClusterIP được dataplane chuyển tới endpoint phù hợp |
| Headless (`clusterIP: None`) | DNS có thể trả địa chỉ IP của endpoint Pod | Client có thể nhìn thấy từng endpoint và cần xử lý danh sách địa chỉ |
| ExternalName | DNS CNAME tới hostname bên ngoài | Kubernetes không kiểm tra health của hostname đích |
| NodePort/LoadBalancer | Cung cấp đường truy cập ngoài cluster | Vẫn cần endpoint sẵn sàng ở phía sau và cấu hình mạng phù hợp |

Service DNS có thể tồn tại ngay sau khi Service object được tạo. EndpointSlice được controller cập nhật khi Pod khớp selector và trạng thái readiness thay đổi. Nếu chưa có Pod Ready, Service ClusterIP vẫn tồn tại nhưng không có endpoint sẵn sàng để chuyển request theo hành vi thông thường.

Với headless Service, DNS có thể công bố địa chỉ Pod theo các endpoint được công bố. Mặc định, readiness ảnh hưởng việc endpoint được xem là sẵn sàng; `publishNotReadyAddresses: true` thay đổi hành vi công bố endpoint để hỗ trợ một số giao thức discovery, thường gặp ở StatefulSet. Chỉ bật khi client biết cách phân biệt thành viên đang khởi tạo với thành viên có thể phục vụ.

### DNS cache và thay đổi endpoint

DNS name của Service ổn định hơn Pod IP, nhưng endpoint phía sau có thể thay đổi khi Pod được tạo lại, scale hoặc chuyển node. Client không nên lưu Pod IP cố định trong cấu hình dài hạn. Với headless Service, client phải xử lý nhiều địa chỉ và cập nhật danh sách khi DNS thay đổi.

DNS caching có thể khiến client tiếp tục dùng địa chỉ cũ trong một khoảng thời gian. Ứng dụng cần timeout kết nối, reconnect và refresh discovery theo TTL phù hợp. Không giả định một lần resolve thành công có nghĩa mọi địa chỉ trả về đều đang phục vụ.

## 4. Readiness là tín hiệu ứng dụng có thể phục vụ

Readiness probe do kubelet chạy và kết quả góp phần quyết định Pod có `Ready=True` hay không. Endpoint readiness do ứng dụng định nghĩa; Kubernetes không tự biết database hoặc broker nào là dependency bắt buộc.

Ví dụ API cần database để phục vụ request giao dịch:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: example.com/commerce/orders-api:1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
```

Ứng dụng có thể triển khai `/readyz` để kiểm tra listener, trạng thái pool kết nối database và các điều kiện cần thiết khác. Nếu database bắt buộc cho mọi request cốt lõi, readiness có thể trả lỗi khi pool không thể phục vụ. Nếu cache chỉ là tối ưu, mất cache không nhất thiết phải làm API NotReady.

### Readiness, liveness và startup không thay thế nhau

| Probe | Câu hỏi | Khi thất bại |
| --- | --- | --- |
| Startup | Ứng dụng đã hoàn tất khởi động chưa? | Kubelet có thể kết thúc container khi vượt ngưỡng thất bại |
| Readiness | Pod có thể nhận request lúc này không? | Pod chuyển NotReady và endpoint bị loại khỏi Service thông thường |
| Liveness | Tiến trình còn hoạt động và có thể tự phục hồi không? | Kubelet kết thúc container; restart policy quyết định khởi động lại |

Không nên đặt liveness phụ thuộc trực tiếp vào database hoặc API bên ngoài. Nếu database mất kết nối trong một phút, liveness kiểm tra database có thể làm tất cả API restart đồng thời, tạo restart storm trong khi tiến trình vẫn có thể tự reconnect. Readiness phù hợp hơn để tạm ngừng traffic tới Pod không thể phục vụ.

Readiness cũng không thay thế retry ở tầng ứng dụng. Pod có thể Ready tại thời điểm kiểm tra rồi dependency mất kết nối ngay sau đó. Mọi request vẫn cần timeout và xử lý lỗi kết nối.

## 5. Init container: chờ điều kiện trước khi container ứng dụng bắt đầu

Init container chạy tuần tự và phải hoàn tất thành công trước khi các container ứng dụng trong Pod bắt đầu. Có thể dùng init container để chuẩn bị file, kiểm tra cấu hình hoặc chờ một dependency cơ bản xuất hiện.

Ví dụ chờ DNS và cổng database có thể kết nối:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-runner
spec:
  initContainers:
    - name: wait-for-db
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          host="orders-db.data.svc.cluster.local"
          port="5432"
          deadline=$(( $(date +%s) + 120 ))
          until nc -z "$host" "$port"; do
            if [ "$(date +%s)" -ge "$deadline" ]; then
              echo "database did not become reachable before timeout" >&2
              exit 1
            fi
            echo "database port is not reachable yet"
            sleep 3
          done
  containers:
    - name: report
      image: example.com/analytics/report:2.0
```

Ví dụ chỉ kiểm tra TCP port và dừng chờ sau tối đa 120 giây. Một cổng mở chưa chứng minh database đã hoàn tất recovery, xác thực được user hoặc sẵn sàng thực hiện query. Nếu cần kiểm tra sâu hơn, dùng health endpoint hoặc một lệnh kiểm tra phù hợp với database, đồng thời giới hạn thời gian chờ và bảo vệ thông tin xác thực.

### Khi nào nên dùng init container?

- Tạo thư mục hoặc quyền file cần thiết trước khi ứng dụng chạy.
- Tải artifact nhỏ hoặc cấu hình đã xác thực vào volume dùng chung trong Pod.
- Chờ một dependency có điều kiện bootstrap đơn giản trước khi chạy tác vụ hữu hạn.
- Thực hiện kiểm tra preflight ngắn, có deadline rõ ràng.

### Giới hạn của init container

- Init container không tạo ra dependency ordering giữa hai Kubernetes controller; nó chỉ trì hoãn container ứng dụng trong cùng Pod.
- Nếu dependency không bao giờ sẵn sàng, Pod sẽ mắc ở trạng thái init và không chạy container chính.
- Nếu cả hai phía đều chờ nhau, có thể tạo deadlock.
- Init container chỉ chạy ở giai đoạn khởi tạo Pod; nó không quản lý kết nối sau khi ứng dụng đã bắt đầu.
- Chờ vô hạn làm che khuất lỗi cấu hình và giữ Pod ở trạng thái chưa phục vụ mà không có deadline.

Nếu dùng init container để chờ, hãy có timeout tổng, log dễ hiểu, retry có backoff và cảnh báo khi hết thời gian. Ứng dụng vẫn phải tự xử lý dependency mất kết nối sau startup.

## 6. Chờ dependency bằng script: kiểm tra đúng điều kiện

Một số kiểu chờ có độ sâu khác nhau:

| Kiểm tra | Chứng minh được gì? | Không chứng minh được gì? |
| --- | --- | --- |
| DNS lookup | Tên có thể được phân giải tại thời điểm kiểm tra | Endpoint có nhận kết nối hoặc xử lý request |
| TCP connect | Có tiến trình chấp nhận kết nối tại host/port | Protocol handshake, authentication hoặc query thành công |
| HTTP health endpoint | Ứng dụng đích trả health response theo contract | Mọi chức năng nghiệp vụ đều hoạt động |
| Database query | Credential và một thao tác query cụ thể thành công | Mọi transaction hoặc replica đều khỏe |
| End-to-end business check | Một luồng nghiệp vụ mẫu hoạt động | Tất cả dữ liệu và mọi đường đi đều không lỗi |

Hãy chọn mức kiểm tra tương xứng với mục đích. Không cần chạy một transaction ghi thật trong mỗi lần readiness probe; điều đó có thể tạo dữ liệu rác hoặc tải lên database. Dùng health endpoint nhẹ, có semantics rõ ràng và giới hạn thời gian phản hồi.

Ví dụ script chờ có deadline:

```sh
#!/bin/sh
set -eu

host="orders-db.data.svc.cluster.local"
port="5432"
deadline=$(( $(date +%s) + 120 ))
delay=2

while ! nc -z "$host" "$port"; do
  now=$(date +%s)
  if [ "$now" -ge "$deadline" ]; then
    echo "database did not become reachable before timeout" >&2
    exit 1
  fi
  echo "waiting for database endpoint"
  sleep "$delay"
  if [ "$delay" -lt 10 ]; then
    delay=$(( delay + 2 ))
  fi
done
```

Script này dùng thời gian chờ tối đa 120 giây và tăng khoảng nghỉ tới 10 giây. Trong production, cần xác nhận image có `sh`, `date` và `nc`, đồng thời xem xét jitter nếu nhiều Pod có thể khởi động cùng lúc. Một script chờ TCP không thay thế kiểm tra database protocol trong ứng dụng.

## 7. Ứng dụng phải retry dependency trong suốt runtime

Init container có thể giúp tránh khởi động quá sớm, nhưng dependency vẫn có thể mất kết nối sau đó do restart, failover, network partition, DNS update, credential rotation hoặc quá tải. Vì vậy, client trong ứng dụng cần xử lý reconnect và lỗi tạm thời.

Một client bền vững thường có:

- **Connection timeout:** giới hạn thời gian thiết lập kết nối.
- **Request/read timeout:** giới hạn thời gian chờ phản hồi.
- **Retry có chọn lọc:** chỉ retry lỗi có khả năng tạm thời.
- **Exponential backoff và jitter:** giảm tần suất thử lại và tránh nhiều client retry cùng lúc.
- **Retry budget:** giới hạn số lần thử hoặc tổng thời gian retry.
- **Circuit breaker:** tạm ngừng gửi request khi dependency liên tục lỗi, sau đó thử lại có kiểm soát.
- **Connection pool recovery:** loại bỏ kết nối hỏng và tạo kết nối mới sau failover.
- **Idempotency:** tránh tác dụng phụ trùng lặp khi request ghi được gửi lại.

### Lỗi nào nên retry?

| Lỗi | Hành vi thường phù hợp |
| --- | --- |
| TCP reset, connect timeout, DNS timeout tạm thời | Retry có backoff và deadline |
| HTTP 429 hoặc 503 | Tôn trọng `Retry-After` nếu có, giới hạn retry và giảm tải |
| HTTP 5xx | Có thể retry nếu request an toàn và lỗi có khả năng tạm thời |
| HTTP 400 hoặc validation error | Không retry cùng request; sửa dữ liệu hoặc contract |
| HTTP 401 | Làm mới token/credential theo cơ chế hợp lệ; không lặp cùng credential vô hạn |
| HTTP 403 | Kiểm tra quyền; retry chỉ có ích nếu policy hoặc identity thay đổi |
| Database constraint violation | Thường không retry cùng dữ liệu; xử lý logic nghiệp vụ |
| Connection pool exhausted | Giảm concurrency, kiểm tra leak và giới hạn connection; retry dồn dập có thể làm nặng thêm |

Không retry mọi lỗi theo một quy tắc chung. Retry một thao tác ghi cần idempotency key hoặc transaction semantics để bảo đảm lần thử trước chưa thành công một phần.

### Tránh retry storm

Nếu 100 Pod cùng mất kết nối database và retry mỗi giây, database có thể bị quá tải ngay cả khi đang phục hồi. Dùng backoff, jitter, giới hạn connection, circuit breaker và retry budget để giảm áp lực. Không để cả liveness probe lẫn ứng dụng cùng kích hoạt restart/reconnect đồng loạt.

## 8. Graceful degradation khi dependency tùy chọn không sẵn sàng

Không phải dependency nào cũng cần làm toàn bộ ứng dụng ngừng phục vụ. Nếu dịch vụ gợi ý sản phẩm bị lỗi, API catalog có thể trả dữ liệu sản phẩm mà không có gợi ý. Nếu cache bị lỗi, ứng dụng có thể đọc database với rate limit phù hợp. Nếu analytics broker không sẵn sàng, ứng dụng có thể ghi event vào outbox để gửi sau.

Một số mẫu thường dùng:

| Mẫu | Cách hoạt động | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Fallback | Dùng kết quả mặc định hoặc nguồn dữ liệu thay thế | Dữ liệu có thể cũ hoặc kém đầy đủ |
| Cache/stale data | Phục vụ dữ liệu đã lưu trong thời gian dependency lỗi | Phải giới hạn độ cũ và bảo vệ dữ liệu nhạy cảm |
| Circuit breaker | Ngừng gọi dependency đang lỗi trong một khoảng, sau đó thử lại | Cấu hình sai có thể giữ circuit mở quá lâu hoặc đóng/mở liên tục |
| Bulkhead | Giới hạn thread, connection hoặc concurrency theo dependency | Cần chọn pool và giới hạn đủ để không chặn luồng chính |
| Queue/outbox | Lưu công việc để xử lý sau khi dependency phục hồi | Cần retention, idempotency và giới hạn backlog |
| Feature degradation | Tắt chức năng phụ nhưng giữ chức năng cốt lõi | Cần truyền trạng thái rõ ràng tới người dùng và metric |

Readiness nên phản ánh khả năng thực hiện chức năng cốt lõi của Pod. Nếu mọi dependency tùy chọn đều được đưa vào readiness, một sự cố phụ có thể loại toàn bộ replica khỏi Service và làm mất cả chức năng vẫn hoạt động.

## 9. Migration và dependency ở thời điểm triển khai

Một ứng dụng có thể cần database schema mới trước khi phiên bản mới chạy. Nếu migration được thực hiện bởi từng Pod API khi startup, nhiều replica có thể chạy migration đồng thời hoặc một replica mới phá vỡ khả năng tương thích của phiên bản cũ.

Với migration quan trọng, cân nhắc Job riêng chạy trước rollout hoặc pipeline migration có kiểm soát:

1. Backup và xác nhận khả năng restore.
2. Chạy migration theo bước tương thích ngược (expand): thêm bảng/cột/index hoặc trường mới mà phiên bản cũ vẫn hoạt động được.
3. Triển khai ứng dụng mới có thể đọc/ghi theo schema mới.
4. Chuyển traffic và xác minh.
5. Sau khi mọi phiên bản cũ đã được loại bỏ, thực hiện bước contract để xóa schema cũ.

Job migration có điều kiện Complete/Failed và có thể giới hạn retry/deadline. Tuy nhiên, migration phải idempotent hoặc có bảng version/lock để không chạy trùng. Không nên chỉ dựa vào thứ tự `kubectl apply` để bảo đảm migration hoàn tất trước khi Pod API bắt đầu.

Nếu dùng Helm hook hoặc pipeline stage để chạy migration trước rollout, đó là cơ chế orchestration của công cụ triển khai. Cần kiểm tra trạng thái Job thành công và xử lý rollback; Kubernetes Deployment tự nó không chờ một Job không được tham chiếu.

## 10. StatefulSet và thứ tự tạo Pod

StatefulSet có `podManagementPolicy` để điều khiển cách tạo và xóa Pod:

- `OrderedReady` là mặc định: tạo Pod theo thứ tự ordinal và chờ Pod trước Ready trước khi tiếp tục; khi scale down, xóa theo thứ tự ngược.
- `Parallel`: tạo hoặc xóa các Pod song song, không chờ từng Pod Ready theo thứ tự.

Đây là thứ tự quản lý các Pod thuộc cùng StatefulSet. Nó không tạo dependency ordering giữa StatefulSet với Deployment, Service, ConfigMap hoặc database khác. Nó cũng có thể tạo deadlock nếu readiness của `db-0` chờ một peer `db-1` chưa được tạo do chính sách OrderedReady. Với ứng dụng cluster bootstrap cần các thành viên cùng xuất hiện, phải chọn cách quản lý và readiness phù hợp với giao thức của ứng dụng.

Headless Service thường được dùng với StatefulSet để cung cấp DNS ổn định theo ordinal. Nếu các thành viên cần khám phá nhau trước khi Ready, có thể cân nhắc `publishNotReadyAddresses`, nhưng ứng dụng phải tự xác định thành viên nào đã thực sự tham gia cluster.

## 11. ConfigMap, Secret và dependency cấu hình

Ứng dụng thường phụ thuộc vào endpoint, username, password, CA certificate hoặc feature flag. Kubernetes có thể cung cấp các giá trị này qua ConfigMap và Secret, nhưng object cần tồn tại trong đúng namespace và có key mà Pod tham chiếu.

| Cách đưa cấu hình vào Pod | Hành vi khi object thay đổi |
| --- | --- |
| Environment variable | Giá trị được chụp khi container khởi chạy; cần restart/rollout để nhận giá trị mới |
| ConfigMap/Secret volume | Kubelet cập nhật nội dung theo cơ chế eventual consistency; ứng dụng phải đọc lại file hoặc reload |
| Volume mount qua `subPath` | Không nhận cập nhật tự động như volume projection thông thường |

Nếu Secret bị thiếu, Pod có thể không khởi động được hoặc container không nhận được dữ liệu cần thiết. Nếu password đã rotation nhưng ứng dụng vẫn dùng environment cũ, việc restart Pod hoặc cơ chế reload phù hợp là cần thiết. Không log giá trị Secret khi chẩn đoán.

Credential rotation cũng là một thay đổi dependency. Hệ thống nên có giai đoạn chuyển tiếp khi có thể, cho phép phiên bản credential mới được nạp và xác minh trước khi thu hồi giá trị cũ.

## 12. Dependency failure và ảnh hưởng lan truyền

Một dependency dùng chung có thể ảnh hưởng nhiều workload cùng lúc. Ví dụ database chậm khiến API request timeout; API retry làm database nhận thêm request; readiness chuyển false khiến traffic dồn vào replica còn lại; HPA có thể tạo thêm Pod, mỗi Pod lại mở connection pool mới. Tất cả có thể làm database quá tải nặng hơn.

Để giảm lan truyền:

- Đặt timeout ngắn hơn deadline của request gọi bên ngoài.
- Giới hạn retry và dùng backoff/jitter.
- Giới hạn kích thước connection pool theo tổng replica tối đa.
- Dùng circuit breaker và bulkhead cho dependency có rủi ro cao.
- Không scale vô hạn khi dependency đang là nút thắt cổ chai.
- Phân biệt lỗi dependency bắt buộc và tùy chọn trong readiness.
- Cảnh báo dựa trên latency, error rate, saturation và backlog, không chỉ Pod Ready.
- Chuẩn bị runbook failover cho database, broker, DNS và storage.

HPA tăng số Pod không tự tăng năng lực database hoặc API bên ngoài. Nếu mỗi Pod mở 20 connection và HPA có thể tăng từ 3 lên 30 replica, database có thể nhận tới 600 connection từ ứng dụng này. Cần đặt maxReplicas, pool size và giới hạn concurrency theo capacity của dependency.

## 13. Chẩn đoán khi ứng dụng khởi động trước dependency

Khi Pod chạy nhưng không kết nối được dependency, hãy kiểm tra từ cấu hình tới đường mạng và trạng thái ứng dụng.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Pod `Running` nhưng API trả 503 | Dependency chưa sẵn sàng hoặc readiness endpoint báo NotReady | Kiểm tra Pod conditions, readiness events và log ứng dụng |
| DNS `NXDOMAIN` | Sai Service name/namespace, Service chưa tồn tại hoặc DNS record chưa được tạo | Kiểm tra Service, namespace và CoreDNS |
| DNS phân giải được nhưng connect timeout | Không có endpoint, network policy, route hoặc dependency không lắng nghe | Kiểm tra EndpointSlice, NetworkPolicy, Pod/Service port và log đích |
| Service tồn tại nhưng không có endpoint | Selector không khớp Pod hoặc Pod chưa Ready | `kubectl describe service`; kiểm tra label và EndpointSlice conditions |
| Init container chờ vô hạn | Dependency không bao giờ sẵn sàng, tên/port sai hoặc không có timeout | `kubectl describe pod`; xem init container logs và events |
| TCP connect thành công nhưng query thất bại | Database chưa hoàn tất recovery, auth sai hoặc schema chưa sẵn sàng | Kiểm tra health/query ở tầng protocol, credential và database logs |
| Ứng dụng hoạt động sau restart nhưng lại lỗi sau một lúc | Runtime reconnect, DNS refresh hoặc connection pool recovery không tốt | Kiểm tra retry, timeout, pool, DNS cache và dependency failover |
| Nhiều Pod cùng restart khi database mất kết nối | Liveness phụ thuộc database hoặc retry/reconnect storm | Kiểm tra liveness config, restart count, retry rate và connection count |
| Migration Job Complete nhưng API vẫn lỗi schema | Migration không tương thích, sai database/schema hoặc phiên bản app khác kỳ vọng | Kiểm tra migration version, connection target và compatibility |

Các lệnh quan sát:

```bash
# Xem Service, Pod và EndpointSlice
kubectl get services,pods -n data -o wide
kubectl get endpointslices -l kubernetes.io/service-name=orders-db -n data -o yaml

# Xem chi tiết Pod và init container
kubectl describe pod <pod-name> -n commerce
kubectl logs <pod-name> -c wait-for-db -n commerce
kubectl logs <pod-name> -c api -n commerce

# Kiểm tra DNS từ một Pod debug có công cụ phù hợp
kubectl exec -n commerce <pod-name> -- nslookup orders-db.data.svc.cluster.local

# Kiểm tra rollout và migration Job
kubectl rollout status deployment/orders-api -n commerce
kubectl get jobs,pods -n data
kubectl describe job orders-schema-migration -n data

# Xem sự kiện gần đây
kubectl get events -n commerce --sort-by=.metadata.creationTimestamp
kubectl get events -n data --sort-by=.metadata.creationTimestamp
```

Lệnh `kubectl exec` cần công cụ `nslookup` có trong image; nhiều image production tối giản không có shell hoặc DNS utility. Khi đó dùng Pod debug được phê duyệt trong cùng network context và xóa sau khi kiểm tra. Tránh dump Secret hoặc in credential ra terminal log.

## 14. Quy trình thiết kế dependency có khả năng phục hồi

Với mỗi dependency, ghi rõ các mục sau trong tài liệu vận hành:

1. **Owner và endpoint:** nhóm sở hữu, DNS name, port, protocol và namespace.
2. **Mức quan trọng:** hard, soft, startup-only hay runtime dependency.
3. **Điều kiện sẵn sàng:** DNS, TCP, health endpoint, query hoặc điều kiện nghiệp vụ nào phải đạt.
4. **Startup behavior:** có cần init container, startup probe hay chỉ cần ứng dụng tự retry?
5. **Runtime behavior:** timeout, retryable errors, backoff, jitter, retry budget và circuit breaker.
6. **Readiness policy:** khi dependency mất, chức năng cốt lõi nào không thể phục vụ và Pod có nên NotReady không?
7. **Degraded mode:** có cache, fallback, queue hoặc chế độ chỉ đọc không?
8. **Capacity:** connection pool, concurrency, max replicas và quota của dependency.
9. **Recovery:** reconnect, DNS refresh, credential refresh, failover và cách xác minh phục hồi.
10. **Observability:** metric, log, trace, alert và runbook.

### Checklist trước khi triển khai

- Service và DNS name đúng namespace, port và selector.
- Secret/ConfigMap đã tồn tại và có đúng key.
- Dependency có health check hoặc điều kiện kiểm tra phù hợp.
- Init container (nếu dùng) có timeout và không tạo dependency cycle.
- Readiness phản ánh khả năng phục vụ cốt lõi; liveness không phụ thuộc tùy tiện vào hệ thống bên ngoài.
- Ứng dụng có timeout, retry/backoff và xử lý reconnect khi runtime dependency mất.
- Tác vụ ghi có idempotency hoặc transaction semantics.
- HPA/maxReplicas và connection pool không vượt capacity dependency.
- Migration có quy trình tương thích và được xác minh trước rollout.
- Đã thử nghiệm dependency unavailable, restart, DNS change và failover trong môi trường phù hợp.

## 15. Những nhầm lẫn thường gặp

- **Tạo database object trước API nghĩa là API sẽ chờ database:** không đúng. `kubectl apply` không bảo đảm workload dependency đã Ready trước workload phụ thuộc.
- **Pod database `Running` nghĩa là query được:** không đúng. Database có thể còn recovery, chưa nhận authentication hoặc chưa hoàn tất bootstrap.
- **Service có ClusterIP nghĩa là có backend khỏe:** không đúng. Service có thể tồn tại khi EndpointSlice chưa có endpoint Ready.
- **DNS resolve thành công nghĩa là dependency hoạt động:** không đúng. DNS chỉ cung cấp thông tin địa chỉ; kết nối và protocol health cần được kiểm tra riêng.
- **Init container giải quyết mọi dependency:** không đúng. Nó chỉ chặn startup của container cùng Pod và không xử lý runtime outage.
- **Chỉ cần chờ một lần lúc startup:** không đủ. Dependency có thể mất kết nối bất cứ lúc nào sau khi ứng dụng Ready.
- **Readiness thất bại sẽ restart ứng dụng:** không đúng. Readiness loại endpoint khỏi traffic thông thường; liveness/startup mới có thể làm kubelet kết thúc container.
- **Mọi dependency phải nằm trong readiness:** không đúng. Dependency tùy chọn có thể được xử lý bằng fallback hoặc degraded mode.
- **Retry liên tục giúp dependency phục hồi nhanh hơn:** không đúng. Retry storm có thể làm hệ thống đang lỗi quá tải thêm.
- **HPA tăng replica sẽ tăng năng lực toàn hệ thống:** không đúng nếu database, broker hoặc API ngoài cluster là nút thắt.
- **CronJob/Job migration chạy trước trong cùng file apply sẽ chắc chắn hoàn tất trước Deployment:** không đúng. Cần orchestration chờ trạng thái Job Complete trong pipeline hoặc cơ chế triển khai.
- **StatefulSet OrderedReady kiểm soát thứ tự mọi dependency:** không đúng. Nó chỉ điều khiển thứ tự Pod trong cùng StatefulSet.

## Tự kiểm tra

**Tình huống 1:** Manifest tạo Service database và Deployment API trong cùng một lần `kubectl apply`. Vì sao API vẫn có thể khởi động trước khi database nhận query? Hãy phân biệt resource exists, Pod Running và dependency ready.

**Tình huống 2:** DNS của `orders-db.data.svc.cluster.local` phân giải thành công nhưng API connect timeout. Những lớp nào cần kiểm tra tiếp theo?

**Tình huống 3:** Một Pod có init container chờ database. Database chỉ chuyển Ready sau khi kết nối được API để đăng ký schema; API lại chờ database. Vòng phụ thuộc này có vấn đề gì và nên thiết kế lại ra sao?

**Tình huống 4:** Cache bị mất kết nối nhưng API vẫn có thể đọc database. Có nên làm readiness thất bại không? Hãy giải thích theo hard/soft dependency.

**Tình huống 5:** Database failover làm các kết nối hiện tại bị reset. Vì sao init container không giúp ứng dụng đang chạy? Những cơ chế runtime nào cần có?

**Tình huống 6:** HPA tăng API từ 5 lên 25 replica, mỗi Pod mở 15 database connections. Rủi ro nào có thể xuất hiện và cần giới hạn những gì?

**Tình huống 7:** Một Job migration Complete nhưng rollout API vẫn lỗi do schema. Những điều kiện nào cần xác minh trước khi coi migration đã sẵn sàng cho phiên bản mới?

Gợi ý trả lời:

1. API server chỉ lưu object; controller và kubelet xử lý bất đồng bộ. Service database có thể tồn tại trước Pod, Pod có thể Running trong khi database còn recovery. API cần readiness và retry theo điều kiện database thực sự chấp nhận kết nối/query.
2. Kiểm tra Service selector, EndpointSlice, Pod Ready, targetPort, NetworkPolicy, CNI/route, database listener và protocol handshake. DNS chỉ xác nhận tên có thể phân giải.
3. Đây là dependency cycle có thể deadlock. Tách bootstrap schema khỏi readiness, dùng migration Job độc lập hoặc quy trình bootstrap một chiều; API không nên chờ database Ready theo điều kiện lại phụ thuộc API.
4. Nếu cache là soft dependency và API có thể phục vụ bằng database, không nhất thiết làm Pod NotReady. Dùng fallback, giới hạn tải database và theo dõi trạng thái cache riêng.
5. Init container chỉ chạy trước container ứng dụng. Ứng dụng cần connection timeout, retry có backoff/jitter, pool recovery, DNS refresh và xử lý transaction/idempotency sau failover.
6. Có thể tạo tới 375 kết nối từ API, vượt giới hạn database. Cần giới hạn maxReplicas, pool size, concurrency và dùng connection proxy/pooling nếu phù hợp; kiểm tra năng lực database trước khi scale.
7. Xác minh migration chạy đúng database/schema, version đã được ghi nhận, migration không còn transaction dang dở, schema tương thích ngược với phiên bản đang chạy, và ứng dụng mới thực hiện được query cần thiết.

Thiết kế dependency tốt không dựa vào thứ tự tạo object. Hãy xác định điều kiện sẵn sàng thật sự, để ứng dụng kiểm tra và kết nối theo cách có giới hạn, rồi duy trì khả năng phục hồi trong suốt runtime. Init container và probe hỗ trợ giai đoạn khởi động; timeout, retry, circuit breaker, fallback và observability giúp ứng dụng tiếp tục vận hành khi dependency thay đổi hoặc gián đoạn.
