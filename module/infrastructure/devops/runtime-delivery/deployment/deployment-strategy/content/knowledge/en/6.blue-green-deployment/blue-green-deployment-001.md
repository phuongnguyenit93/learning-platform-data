# Hiểu hai môi trường Blue và Green cùng vai trò đang phục vụ hoặc dự phòng

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, Blue-Green là chiến lược triển khai duy trì hai môi trường có khả năng chạy cùng một dịch vụ. Tại một thời điểm, một môi trường đang nhận lưu lượng production (active), còn môi trường kia được chuẩn bị cho phiên bản mới hoặc giữ ở trạng thái dự phòng (standby). Khi phiên bản mới đã được triển khai và kiểm tra, nhóm chuyển lưu lượng sang môi trường đó. Hai môi trường đổi vai trò sau lần chuyển: môi trường mới trở thành active, môi trường trước đó trở thành standby.

Điểm cốt lõi của Blue-Green là tách việc chuẩn bị phiên bản mới khỏi thời điểm đưa phiên bản đó đến người dùng. Nhóm có thể triển khai, kiểm tra cấu hình và chạy smoke test trên môi trường Green trong khi Blue vẫn phục vụ. Khi đủ điều kiện, một điểm điều khiển lưu lượng như Service, ingress, load balancer hoặc router chuyển người dùng sang Green. Nếu phát hiện lỗi, nhóm có thể chuyển lưu lượng về Blue trong thời gian ngắn, với điều kiện Blue vẫn khỏe và dữ liệu dùng chung còn tương thích.

Blue-Green thường giảm thời gian gián đoạn khi chuyển phiên bản và tạo đường rollback rõ ràng. Đổi lại, nhóm phải duy trì tài nguyên cho hai môi trường trong một khoảng thời gian, kiểm soát chặt việc dùng chung database và các dịch vụ có trạng thái, đồng thời xác minh môi trường dự phòng thật sự sẵn sàng trước khi cần dùng đến.

Trong bốn chiến lược của module, Recreate thay phiên bản theo kiểu dừng rồi tạo lại nên thường cần chấp nhận khoảng gián đoạn; Rolling Update thay từng nhóm instance và thường tiết kiệm tài nguyên hơn nhưng hai phiên bản cùng phục vụ trong giai đoạn chuyển tiếp; Canary đưa một phần lưu lượng đến phiên bản mới để giới hạn phạm vi ảnh hưởng; Blue-Green giữ hai môi trường riêng và chuyển production traffic giữa chúng. Blue-Green phù hợp khi cần kiểm tra phiên bản mới độc lập trước khi chuyển và muốn giữ môi trường trước để rollback nhanh, với điều kiện có đủ tài nguyên và dữ liệu tương thích.

## 1. Hai môi trường và hai vai trò

Tên Blue và Green là nhãn nhận diện hai môi trường tương đương về chức năng. Chúng không đại diện cố định cho phiên bản cũ hay mới. Vai trò active và standby thay đổi sau mỗi lần chuyển lưu lượng.

- **Active environment:** môi trường đang nhận lưu lượng production. Đây là nơi xử lý request, giao dịch và công việc theo cấu hình vận hành hiện tại.
- **Standby environment:** môi trường còn lại, được chuẩn bị để nhận lưu lượng khi chuyển đổi hoặc dùng làm đường quay lại. Standby có thể đã chạy đầy đủ ứng dụng và vượt health check nhưng không nhận lưu lượng production thông thường.

Ví dụ ban đầu Blue đang chạy `v1` và nhận 100% lưu lượng. Green được dựng với `v2`, đã kiểm tra nhưng chưa nhận lưu lượng production. Sau khi chuyển route sang Green, Green trở thành active và Blue trở thành standby. Ở lần phát hành tiếp theo, Blue có thể được cập nhật lên `v3` trong khi Green tiếp tục phục vụ; sau lần chuyển kế tiếp, Blue lại trở thành active.

```mermaid
flowchart LR
    U[Người dùng] --> R{Router / Load Balancer}
    R -->|Production traffic| B[Blue - ACTIVE\nv1]
    R -.->|Standby - chưa nhận traffic| G[Green - STANDBY\nv2]
    B --> D[(Database / Shared services)]
    G --> D
```

Sơ đồ minh họa cả hai môi trường cùng truy cập một số dịch vụ dùng chung. Trong kiến trúc thực tế, database, cache, queue hoặc các dịch vụ phụ trợ có thể dùng chung hoặc được tách riêng. Quyết định này ảnh hưởng trực tiếp đến độ an toàn khi chuyển đổi và rollback.

### 1.1. Standby không nhất thiết là môi trường đã tắt

Có nhiều mức chuẩn bị cho standby:

| Trạng thái standby | Đặc điểm | Tác động khi chuyển |
|---|---|---|
| Warm standby | Ứng dụng đã chạy, cấu hình và dependency đã kết nối, health check đạt; không nhận traffic production | Có thể chuyển nhanh sau smoke test và kiểm tra tải |
| Cold standby | Một phần tài nguyên chưa chạy hoặc chỉ được tạo khi cần | Tiết kiệm chi phí hơn nhưng cần thời gian khởi động, cấp phát và kiểm tra |
| Fully provisioned standby | Gần tương đương active về số instance, tài nguyên và cấu hình, chỉ khác vai trò nhận traffic | Chuyển nhanh hơn, nhưng chi phí duy trì cao hơn |

Với dịch vụ cần thời gian khôi phục ngắn, standby thường phải là warm hoặc fully provisioned. Nếu môi trường standby chưa khởi động, chưa có secret, chưa kết nối được database hoặc chưa vượt health check, nó chưa phải đường chuyển đổi sẵn sàng.

### 1.2. Vai trò active và standby luân phiên

Blue-Green thường có một môi trường active và một môi trường standby. Không nên mặc định Blue luôn là production còn Green luôn là môi trường thử nghiệm. Sau khi chuyển đổi, nhãn vai trò phải được cập nhật trong tài liệu vận hành, dashboard, cảnh báo và hệ thống quản lý cấu hình.

Mỗi lần chuyển production traffic thành công sẽ hoán đổi vai trò: môi trường vừa nhận traffic trở thành active, môi trường trước đó trở thành standby. Ví dụ, sau khi chuyển từ Blue sang Green thì Green là active và Blue là standby; ở lần phát hành tiếp theo, Blue có thể được cập nhật rồi nhận traffic để hai vai trò đổi lại.

Nếu giữ môi trường cũ để rollback, cần quy định thời gian giữ, tiêu chí xóa hoặc cập nhật nó, cũng như điều kiện nào khiến môi trường cũ không còn an toàn để quay lại. Một môi trường đã bị thay đổi dữ liệu hoặc cấu hình không tương thích có thể không còn là standby hợp lệ.

## 2. Luồng triển khai Blue-Green

Một lần phát hành thường đi qua các bước sau:

1. **Xác định active hiện tại:** kiểm tra môi trường đang nhận production traffic, phiên bản, cấu hình route và trạng thái sức khỏe.
2. **Chuẩn bị standby:** triển khai phiên bản mới lên môi trường còn lại; cập nhật image, config, secret, policy và dependency cần thiết.
3. **Kiểm tra môi trường mới:** chờ startup và readiness, kiểm tra log, chạy smoke test, kiểm thử tích hợp và xác nhận năng lực tài nguyên.
4. **Kiểm tra dữ liệu và hợp đồng:** xác nhận phiên bản mới tương thích với database, API, message, cache và các thành phần dùng chung; xác định dữ liệu nào có thể được ghi trong lúc standby chạy.
5. **Phê duyệt chuyển đổi:** so sánh metric, kiểm tra tiêu chí Go/No-Go và xác nhận người chịu trách nhiệm chuyển route cùng người có quyền rollback.
6. **Chuyển lưu lượng:** thay selector hoặc route để production traffic đi đến môi trường mới. Theo dõi thời gian hội tụ, kết nối đang mở và tỷ lệ request đến từng môi trường.
7. **Quan sát sau chuyển:** kiểm tra lỗi, độ trễ, tài nguyên và chỉ số nghiệp vụ trong khoảng thời gian đã định.
8. **Giữ môi trường trước làm standby:** chỉ cập nhật hoặc giải phóng nó sau khi hết cửa sổ rollback và đã xác nhận dữ liệu tương thích.

```mermaid
flowchart TD
    A[Blue active phục vụ v1] --> B[Triển khai v2 lên Green standby]
    B --> C[Health check và smoke test Green]
    C --> D{Đạt điều kiện phát hành?}
    D -- Chưa --> E[Giữ Blue phục vụ, sửa hoặc hủy Green]
    E --> B
    D -- Đạt --> F[Phê duyệt chuyển traffic]
    F --> G[Router chuyển production sang Green]
    G --> H[Quan sát lỗi và chỉ số nghiệp vụ]
    H --> I{Green ổn định?}
    I -- Không --> J[Chuyển traffic về Blue nếu dữ liệu tương thích]
    I -- Có --> K[Green active, Blue standby]
```

Việc chuyển route có thể nhanh, nhưng không phải mọi kết nối đều đổi đích tức thì. DNS cache, connection pooling, keep-alive, session affinity và request đang chạy có thể khiến một phần lưu lượng tiếp tục đến môi trường cũ trong một khoảng thời gian. Kế hoạch cần tính đến thời gian hội tụ và graceful draining.

## 3. Điểm điều khiển chuyển lưu lượng

Blue-Green cần một điểm điều khiển rõ ràng để chọn môi trường nào nhận production traffic. Các lựa chọn thường gặp:

| Cơ chế | Cách chuyển | Điểm cần chú ý |
|---|---|---|
| Kubernetes Service selector | Đổi label selector từ Pod Blue sang Pod Green | EndpointSlice và dataplane cần thời gian cập nhật; kết nối đang mở có thể tiếp tục tồn tại |
| Ingress controller | Đổi backend service hoặc route đích | Kiểm tra cấu hình ingress, TLS, session affinity và thời gian reload |
| Cloud load balancer | Đổi target group hoặc backend pool đang nhận traffic | Health check, deregistration delay và connection draining phải phù hợp |
| Reverse proxy / API gateway | Đổi upstream hoặc route cấu hình | Cần kiểm soát cache cấu hình, retry, timeout và khả năng khôi phục cấu hình trước |
| DNS | Đổi record trỏ đến môi trường mới | DNS cache và TTL khiến chuyển đổi không đồng thời; rollback cũng chịu độ trễ cache |

Với yêu cầu chuyển đổi nhanh và có thể xác minh, chuyển backend ở load balancer, ingress hoặc proxy thường dễ kiểm soát hơn DNS thuần túy. Dù chọn cách nào, cần xác định một nguồn sự thật cho trạng thái active để người vận hành biết route hiện tại đang trỏ đến đâu.

## 4. Ví dụ Blue-Green trên Kubernetes

Một cách triển khai đơn giản là duy trì hai Deployment có cùng nhãn ứng dụng nhưng khác nhãn môi trường. Service production chỉ chọn một track tại một thời điểm.

Deployment Blue:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-blue
spec:
  replicas: 6
  selector:
    matchLabels:
      app: checkout
      track: blue
  template:
    metadata:
      labels:
        app: checkout
        track: blue
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v1
          ports:
            - containerPort: 8080
```

Deployment Green:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-green
spec:
  replicas: 6
  selector:
    matchLabels:
      app: checkout
      track: green
  template:
    metadata:
      labels:
        app: checkout
        track: green
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - containerPort: 8080
```

Service ban đầu chọn Blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
spec:
  selector:
    app: checkout
    track: blue
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Sau khi Green vượt qua kiểm tra và được phê duyệt, có thể đổi selector của Service sang `track: green`. Ví dụ thao tác:

```bash
kubectl patch service checkout \
  -p '{"spec":{"selector":{"app":"checkout","track":"green"}}}'
```

Kiểm tra Service và endpoint sau khi chuyển:

```bash
kubectl get service checkout -o yaml
kubectl get endpointslice -l kubernetes.io/service-name=checkout
kubectl get pods -l app=checkout -L track
```

Nếu cần quay lại Blue và Blue vẫn đủ điều kiện phục vụ, đổi selector trở về `track: blue` theo runbook:

```bash
kubectl patch service checkout \
  -p '{"spec":{"selector":{"app":"checkout","track":"blue"}}}'
```

Ví dụ trên chỉ minh họa cơ chế selector. Trong production, cần quản lý manifest bằng GitOps hoặc quy trình thay đổi có kiểm soát, xác minh namespace và context trước khi chạy lệnh, đồng thời theo dõi EndpointSlice và metric sau chuyển. Không chạy lệnh chỉ dựa vào tên môi trường mà chưa xác nhận route hiện tại.

## 5. Health check và kiểm thử môi trường standby

Môi trường standby phải được kiểm tra trước khi nhận traffic. Việc Pod hoặc VM ở trạng thái `Running` chỉ chứng minh tiến trình đã được khởi chạy; chưa chứng minh toàn bộ luồng nghiệp vụ có thể hoạt động.

Các lớp kiểm tra thường gồm:

- **Startup check:** ứng dụng đã hoàn tất khởi động, tải cấu hình và nạp thành phần cần thiết chưa?
- **Readiness check:** instance có thể nhận request thật ở thời điểm này không?
- **Liveness check:** tiến trình có bị treo hoặc cần khởi động lại không?
- **Dependency check:** kết nối database, cache, queue, object storage và API nội bộ có đúng endpoint, credential và quyền không?
- **Smoke test:** các luồng cốt lõi như đăng nhập, đọc dữ liệu, tạo đơn hoặc truy vấn trạng thái có hoạt động không?
- **Capacity check:** môi trường standby có đủ replica, CPU, memory, connection pool và quota để tiếp nhận toàn bộ tải production không?

Nên chạy smoke test trên đường truy cập riêng hoặc route nội bộ để kiểm tra Green mà không đưa người dùng production vào. Nếu test tạo dữ liệu, phải dùng dữ liệu thử nghiệm có thể nhận diện và dọn dẹp an toàn. Tránh chạy các thao tác có side effect thật như gửi email, thanh toán hoặc tạo giao dịch ngoài ý muốn.

Kiểm tra health cần phản ánh khả năng phục vụ nhưng tránh phụ thuộc quá nhạy vào một dịch vụ bên ngoài. Nếu database dùng chung đang gặp sự cố, cả hai môi trường có thể cùng fail dependency check; điều đó không nhất thiết có nghĩa cả hai ứng dụng đều cần restart.

## 6. Quản lý dữ liệu và trạng thái dùng chung

Blue-Green có thể tạo cảm giác rollback rất đơn giản vì chỉ cần chuyển route về môi trường cũ. Tuy nhiên, nếu cả hai môi trường cùng ghi vào một database hoặc queue, dữ liệu có thể thay đổi trong lúc Green active. Khi đó Blue chỉ có thể nhận lại traffic an toàn nếu phiên bản Blue hiểu được trạng thái dữ liệu hiện tại.

### 6.1. Database schema và migration

Giả sử `v1` đang dùng bảng `orders` với cột `status`, còn `v2` muốn bổ sung `delivery_status`. Nếu migration thêm cột mới theo hướng tương thích và `v1` bỏ qua cột đó an toàn, việc chuyển về Blue có thể vẫn hoạt động. Nếu `v2` đổi kiểu cột `status` hoặc xóa cột cũ mà `v1` cần, rollback ứng dụng có thể làm lỗi đọc/ghi.

Nên dùng mẫu **Expand-Migrate-Contract**:

1. **Expand:** thêm cấu trúc mới mà không phá hợp đồng cũ; giữ cột, bảng hoặc API mà phiên bản đang active cần.
2. **Deploy:** triển khai phiên bản mới có thể đọc dữ liệu cũ và mới, hoặc ghi theo cách tương thích với phiên bản trước.
3. **Migrate:** chuyển dữ liệu theo lô, xác minh tính toàn vẹn và khả năng chạy lại an toàn.
4. **Switch:** chuyển production traffic sang môi trường mới sau khi đã kiểm thử.
5. **Contract:** chỉ xóa cấu trúc cũ trong một lần phát hành sau, khi hết thời gian rollback và xác nhận không còn client phụ thuộc.

Không nên thực hiện migration phá hủy ngay trước khi chuyển traffic nếu chưa có kế hoạch phục hồi. Backup và khả năng restore cần được kiểm tra trước; rollback image không tự khôi phục dữ liệu database.

### 6.2. Cache, session và message queue

- **Cache:** nếu Blue và Green dùng chung cache key nhưng khác định dạng value, phiên bản cũ có thể đọc dữ liệu do phiên bản mới ghi và lỗi. Có thể version hóa key hoặc duy trì khả năng đọc định dạng cũ trong thời gian chuyển tiếp.
- **Session và token:** xác nhận cả hai phiên bản hiểu cùng cookie, session store, token signing key và thời hạn token. Nếu đổi key hoặc định dạng token, cần chiến lược chuyển tiếp.
- **Message queue:** producer của Green có thể phát message mà consumer của Blue không hiểu. Kiểm tra schema, thứ tự triển khai producer/consumer và khả năng xử lý message tồn đọng.
- **Background worker:** nếu cả Blue và Green cùng chạy worker, tránh xử lý trùng tác vụ hoặc tạo side effect hai lần. Cần leader election, distributed lock hoặc cơ chế idempotency phù hợp.
- **File/object storage:** nếu Green ghi định dạng mới, Blue phải đọc được trong thời gian rollback hoặc có quy trình chuyển đổi và phục hồi riêng.

### 6.3. Trạng thái bên ngoài và side effect

Database không phải nơi duy nhất lưu trạng thái. Dịch vụ có thể gửi email, gọi cổng thanh toán, phát event hoặc ghi dữ liệu sang hệ thống đối tác. Những side effect đã xảy ra không tự biến mất khi chuyển route về Blue. Cần xác định hành động nào có thể lặp lại, hành động nào cần idempotency key và hành động nào cần quy trình bù trừ.

## 7. Tài nguyên, chi phí và mức sẵn sàng

Trong thời gian hai môi trường cùng được duy trì, chi phí ứng dụng có thể gần gấp đôi nếu mỗi môi trường có đủ năng lực phục vụ production. Con số thực tế phụ thuộc mức tài nguyên standby, việc nhân đôi database hoặc dịch vụ phụ trợ, và thời gian giữ môi trường cũ sau chuyển đổi.

| Hạng mục | Cần đánh giá |
|---|---|
| Compute | Số Pod/VM của mỗi môi trường, CPU, memory, autoscaling và năng lực tải đỉnh |
| Network | IP, subnet, bandwidth, ingress, load balancer và giới hạn kết nối |
| Database | Connection pool, read/write throughput, replication, migration và backup |
| Cache / Queue | Bộ nhớ, số kết nối, consumer group, queue lag và khả năng chạy hai phiên bản |
| Storage | Dung lượng, quyền truy cập, phiên bản file và khả năng tương thích định dạng |
| Cloud quota | Giới hạn instance, IP, volume, load balancer, target và chi phí theo thời gian |

Standby quá nhỏ có thể không chịu được toàn bộ production traffic sau khi chuyển. Nếu muốn tiết kiệm bằng cách scale standby xuống, cần tính thời gian scale up, thời gian warm-up và khả năng đáp ứng tải trong khoảng đó. Với hệ thống cần chuyển đổi nhanh, nên giữ standby ở quy mô đã được kiểm chứng hoặc có capacity reservation phù hợp.

## 8. Rollback và điều kiện giữ môi trường cũ

Ưu điểm vận hành của Blue-Green là môi trường cũ có thể tiếp tục tồn tại sau khi chuyển traffic. Khi phát hiện lỗi ở Green, nhóm có thể chuyển route về Blue mà không cần build hoặc khởi động lại phiên bản cũ, nếu Blue vẫn khỏe và tương thích dữ liệu.

Trước khi rollback, kiểm tra:

1. Blue còn đủ replica/instance khỏe và có thể chịu tải hiện tại không?
2. Image, config, secret, certificate và quyền truy cập của Blue còn hợp lệ không?
3. Database, cache, message và file đã được Green ghi có tương thích với Blue không?
4. Có request hoặc giao dịch đang chạy cần drain trước khi chuyển không?
5. Ai có quyền chuyển route và ai xác nhận dịch vụ đã hồi phục?

Sau khi chuyển về Blue, cần theo dõi lỗi, độ trễ, endpoint và chỉ số nghiệp vụ để xác nhận khôi phục. Không xóa Green ngay; giữ lại log, metric và môi trường lỗi trong khoảng thời gian cần thiết để điều tra nếu tài nguyên cho phép.

Môi trường cũ chỉ nên được giải phóng hoặc tái sử dụng khi:

- Thời gian quan sát sau phát hành đã hoàn tất.
- Không còn quyết định rollback đang mở.
- Các giao dịch và tác vụ đang chạy đã hoàn tất hoặc được xử lý an toàn.
- Dữ liệu đã tương thích với phiên bản sẽ được triển khai vào môi trường đó.
- Image, cấu hình và bằng chứng phát hành cần thiết đã được lưu giữ.

Nếu tái sử dụng Blue để triển khai phiên bản tiếp theo, hãy kiểm tra lại môi trường như một standby mới: cập nhật, health check, smoke test và xác nhận capacity trước lần chuyển tiếp theo.

## 9. Rủi ro và giới hạn thường gặp

| Rủi ro | Vì sao xảy ra | Cách giảm thiểu |
|---|---|---|
| Standby không thực sự sẵn sàng | Chỉ tạo instance nhưng chưa kiểm tra dependency, secret hoặc tải | Health check nhiều lớp, smoke test và diễn tập chuyển đổi |
| Chuyển route sai môi trường | Nhãn, target group hoặc cấu hình active bị nhầm | Một nguồn trạng thái active, xác nhận hai người và kiểm tra route trước/sau |
| Kết nối cũ tiếp tục đến môi trường trước | Keep-alive, DNS cache, session affinity hoặc request dài | Connection draining, timeout phù hợp và quan sát traffic theo backend |
| Rollback không tương thích dữ liệu | Phiên bản mới đã thay đổi schema hoặc ghi dữ liệu mới | Expand-Migrate-Contract, backup, kiểm thử đọc dữ liệu sau rollback |
| Tốn tài nguyên hơn dự kiến | Hai môi trường và dependency được nhân đôi | Dự toán capacity, giới hạn thời gian giữ standby và theo dõi quota |
| Hai môi trường lệch cấu hình | Secret, biến môi trường, policy hoặc phiên bản dependency khác nhau | Infrastructure as Code, cấu hình có version và kiểm tra drift |
| Side effect bị lặp | Worker hoặc job chạy đồng thời ở cả hai môi trường | Tách worker, khóa phân tán, idempotency và quy tắc ownership |
| DNS chuyển chậm | Resolver và client giữ cache theo TTL | Ưu tiên điều khiển backend trực tiếp khi cần chuyển nhanh; đặt TTL phù hợp từ trước |

Blue-Green không tự giải quyết mọi vấn đề về tính sẵn sàng. Nếu hai môi trường dùng chung một database duy nhất, database vẫn là điểm lỗi chung. Nếu cùng dùng một cluster, node pool hoặc network failure domain, sự cố hạ tầng có thể ảnh hưởng cả hai. Cần xác định rõ mục tiêu của Blue-Green là giảm rủi ro phát hành, cải thiện rollback hay cả khả năng chịu lỗi hạ tầng; mỗi mục tiêu cần kiến trúc khác nhau.

## 10. Ví dụ thực hành: chuyển dịch vụ checkout từ Blue sang Green

Giả sử Blue đang chạy `checkout:v1` với sáu replica và nhận production traffic. Nhóm chuẩn bị Green với `checkout:v2`, dùng cùng database và có thêm trường `delivery_status`.

**Bước 1 — Xác nhận trạng thái ban đầu.** Kiểm tra Service đang chọn `track: blue`, sáu Pod Blue Ready, metric ổn định và dashboard có baseline. Xác nhận Green chưa nhận production traffic.

**Bước 2 — Chuẩn bị Green.** Triển khai sáu Pod Green với image `v2`, config, secret và quyền truy cập đã kiểm tra. Chờ startup/readiness; xác nhận tất cả endpoint Green hoạt động.

**Bước 3 — Kiểm tra tương thích dữ liệu.** Migration chỉ thêm trường mới theo hướng tương thích. Thử đọc bản ghi cũ và bản ghi có `delivery_status`; xác nhận `v1` vẫn đọc được dữ liệu do `v2` tạo ra trong thời gian rollback.

**Bước 4 — Chạy smoke test.** Gửi request kiểm tra vào Green qua route nội bộ, không làm phát sinh giao dịch production. Kiểm tra đăng nhập, đọc đơn hàng, trạng thái giao hàng, log, kết nối database và tải tài nguyên.

**Bước 5 — Phê duyệt và chuyển route.** Người có thẩm quyền xác nhận tiêu chí Go. Người vận hành đổi selector Service sang Green hoặc chuyển target group theo runbook. Xác minh EndpointSlice và metric cho thấy traffic mới đến Green; theo dõi kết nối còn lại đến Blue.

**Bước 6 — Quan sát sau chuyển.** Theo dõi tỷ lệ lỗi, p95 latency, thanh toán thành công, truy vấn database và queue lag. Giữ Blue ở trạng thái standby trong cửa sổ rollback.

**Bước 7 — Quyết định giữ hay quay lại.** Nếu Green ổn định qua thời gian quan sát, ghi nhận Green là active và Blue là standby. Nếu lỗi vượt ngưỡng, chuyển route về Blue sau khi xác minh Blue tương thích với dữ liệu đã được Green ghi; sau đó tiếp tục điều tra Green.

## 11. Checklist vận hành Blue-Green

### Trước khi triển khai

- [ ] Đã xác định môi trường nào đang active và môi trường nào đang standby.
- [ ] Hai môi trường có cấu hình, network, secret, certificate và dependency đúng phiên bản.
- [ ] Standby có đủ replica/instance và tài nguyên để tiếp nhận tải production.
- [ ] Health check, smoke test và kiểm thử tích hợp đã đạt.
- [ ] Schema database, cache, message và file tương thích với cả phiên bản mới lẫn phiên bản có thể rollback.
- [ ] Worker và job nền không tạo side effect trùng lặp khi hai môi trường cùng chạy.
- [ ] Dashboard, ngưỡng dừng, người phê duyệt và người thực hiện chuyển route đã rõ.

### Trong khi chuyển lưu lượng

- [ ] Đã xác nhận route hiện tại trước khi thay đổi.
- [ ] Đã chuyển đúng backend, selector hoặc target group.
- [ ] Endpoint và health check của môi trường mới đạt yêu cầu.
- [ ] Đã theo dõi kết nối cũ, draining, tỷ lệ lỗi và độ trễ.
- [ ] Có thể chuyển lại môi trường trước theo runbook nếu cần.

### Sau khi chuyển

- [ ] Đã xác nhận môi trường mới là active và môi trường trước là standby.
- [ ] Metric kỹ thuật và chỉ số nghiệp vụ ổn định qua thời gian quan sát.
- [ ] Đã ghi lại thời điểm chuyển, phiên bản, người thực hiện và kết quả.
- [ ] Môi trường cũ được giữ đến khi hết cửa sổ rollback.
- [ ] Chỉ giải phóng hoặc cập nhật môi trường cũ sau khi kiểm tra dữ liệu và phụ thuộc.

Blue-Green hiệu quả khi cả hai môi trường được quản lý như hai bản triển khai có thể thay nhau phục vụ, trạng thái active/standby luôn rõ ràng và dữ liệu vẫn tương thích trong thời gian chuyển đổi. Khả năng đổi route nhanh chỉ có giá trị khi môi trường dự phòng thật sự khỏe, đủ tải và có thể tiếp tục xử lý trạng thái mà môi trường trước đã tạo ra.
