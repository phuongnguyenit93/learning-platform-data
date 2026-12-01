# Đánh giá chi phí, sai lệch cấu hình và giới hạn của Blue-Green

> **Chương:** Triển khai Blue-Green  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Blue-Green duy trì hai môi trường hoặc hai nhóm phiên bản: **blue** đang phục vụ và **green** chuẩn bị cho bản phát hành mới. Sau khi kiểm tra green, nhóm vận hành chuyển tuyến từ blue sang green. Nếu có lỗi và blue vẫn tương thích với trạng thái dữ liệu hiện tại, có thể chuyển tuyến trở lại.

Khả năng chuyển đổi nhanh này có chi phí. Trong một khoảng thời gian, hệ thống phải giữ đủ năng lực cho hai nhóm ứng dụng, đồng thời bảo đảm chúng có cấu hình, quyền truy cập, kết nối và phụ thuộc phù hợp. Hai môi trường trông giống nhau trong manifest vẫn có thể khác nhau ở secret, network policy, IAM, phiên bản database, cache, DNS hoặc giới hạn tài nguyên. Khi cutover, sai lệch nhỏ có thể biến thành lỗi production.

Bài học này tập trung vào cách ước lượng chi phí tăng thêm, phát hiện và kiểm soát configuration drift, cùng những giới hạn khiến Blue-Green không phù hợp hoặc cần thêm cơ chế hỗ trợ.

Sau bài học, người học có thể:

- Tính chi phí tăng thêm theo thời gian giữ đồng thời blue và green.
- Phân biệt chi phí compute với chi phí của database, storage, network, license và vận hành.
- Xác định cấu hình nào phải giống nhau và cấu hình nào được phép khác theo môi trường.
- Phát hiện drift bằng IaC, manifest diff, checksum và kiểm tra runtime.
- Đánh giá giới hạn về dữ liệu, session, kết nối, side effect, traffic cutover và capacity.
- Lập tiêu chí go/no-go, thời gian giữ blue và điều kiện kết thúc rollback window.

## 1. Chi phí thực tế của hai môi trường

### 1.1. Những thành phần có thể phát sinh chi phí

Không nên coi chi phí Blue-Green chỉ là “nhân đôi server”. Cần lập danh sách tài nguyên được nhân đôi, tài nguyên dùng chung và tài nguyên tăng theo lưu lượng.

| Thành phần | Chi phí trong thời gian Blue-Green | Cách ước lượng |
|---|---|---|
| Compute ứng dụng | Blue và green cùng tồn tại; green có thể cần đủ năng lực xử lý peak load sau cutover | Số replica × request CPU/memory hoặc loại instance × thời gian chạy |
| Node/cluster | Có thể cần node pool, cluster hoặc capacity riêng cho green | Node-hour, cluster fee, quota, IP và chi phí control plane nếu nhà cung cấp tính riêng |
| Database | Có thể dùng chung, tạo replica riêng hoặc cần tăng connection/throughput khi smoke test | Instance/storage/IO, replica, connection, backup và migration load |
| Cache và queue | Có thể dùng chung hoặc cần namespace/cluster riêng để cách ly | Memory, throughput, broker partition, retention và số consumer |
| Storage | Artifact, volume, snapshot hoặc bản sao dữ liệu cho green | GB-month, IOPS, snapshot, replication và thời gian lưu |
| Network | Load balancer, target group, IP, egress và traffic giữa hai môi trường | Số giờ tài nguyên, byte truyền, cross-zone/cross-region traffic |
| Observability | Hai nhóm Pod/instance phát log, metric và trace trong thời gian song song | Ingest volume, retention, cardinality và license |
| License và dịch vụ ngoài | Một số license hoặc quota tính theo instance, node, environment hoặc request | Điều khoản nhà cung cấp và số lượng tài nguyên thực tế |
| Vận hành | Kiểm thử green, đồng bộ cấu hình, diễn tập cutover/rollback và giữ môi trường cũ | Giờ công, trực phát hành và công cụ tự động hóa |

Nếu blue và green dùng chung database, không nhất thiết phải nhân đôi chi phí database. Tuy vậy, database có thể cần tăng capacity vì green chạy smoke test, migration hoặc tạo thêm connection. Nếu hai môi trường có database riêng, cần tính cả replication, đồng bộ dữ liệu, backup và chi phí lưu trữ.

### 1.2. Công thức ước lượng chi phí tăng thêm

Gọi:

- (C_g): chi phí chạy green trong một đơn vị thời gian.
- (C_s): chi phí tăng thêm của các dịch vụ dùng chung do green tạo ra.
- (C_n): chi phí network, load balancer, storage và observability tăng thêm trong một đơn vị thời gian.
- (T): thời gian giữ đồng thời blue và green.
- (C_o): chi phí một lần cho việc tạo môi trường, đồng bộ dữ liệu, kiểm thử và cutover.

Ước lượng phần chi phí tăng thêm so với chỉ chạy blue:

\[
\Delta C \approx (C_g + C_s + C_n) \times T + C_o
\]

Đây là mô hình ngân sách đơn giản. Với tài nguyên tính theo giờ, tháng hoặc request, cần quy đổi về cùng đơn vị. Nếu green chỉ chạy trong vài giờ trước và sau cutover, chi phí tăng thêm có thể thấp hơn nhiều so với duy trì cả hai môi trường suốt tháng. Nếu blue được giữ làm phương án rollback trong nhiều ngày, chi phí duy trì blue cần tính vào cửa sổ đó.

### 1.3. Ví dụ tính toán

Một dịch vụ chạy blue với chi phí compute 600 USD/ngày. Green cần cùng năng lực compute để có thể nhận toàn bộ peak load. Nhóm giữ hai môi trường đồng thời 8 giờ; các thành phần phụ trợ tăng thêm 30 USD/ngày khi green tồn tại; chi phí tạo môi trường và kiểm thử một lần là 20 USD.

| Thành phần | Cách tính | Chi phí tăng thêm |
|---|---|---:|
| Compute green | 600 × 8/24 | 200 USD |
| Phụ trợ | 30 × 8/24 | 10 USD |
| Tạo môi trường và kiểm thử | Chi phí một lần | 20 USD |
| **Tổng tăng thêm ước tính** | 200 + 10 + 20 | **230 USD** |

Nếu giữ blue thêm 24 giờ sau cutover để bảo đảm rollback, cần tính thêm chi phí blue trong thời gian giữ đó. Ví dụ trên chưa tính database riêng, egress, license theo instance hoặc chi phí nhân sự; hãy bổ sung theo bảng thành phần thực tế của hệ thống.

### 1.4. Capacity cần thiết không chỉ là tổng số Pod

Mỗi môi trường cần được định cỡ theo vai trò:

- Blue cần tiếp tục phục vụ toàn bộ tải production cho đến khi cutover hoàn tất.
- Green cần đạt capacity đã cam kết trước khi chuyển tuyến. Chạy một smoke test nhẹ không chứng minh green chịu được peak load.
- Trong cutover, kết nối đang mở có thể tiếp tục đi vào blue trong khi request mới đi vào green; cả hai có thể cùng chịu tải trong một khoảng ngắn.
- Sau cutover, blue vẫn tiêu thụ tài nguyên trong thời gian rollback window, dù không còn nhận phần lớn traffic.
- Nếu smoke test hoặc migration trên green dùng chung database, hãy tính phần tải kiểm thử vào ngân sách dependency.

Không mặc định hai môi trường cần cấu hình giống nhau về số replica trong mọi thời điểm. Điều cần giữ là mỗi môi trường đáp ứng đúng mục tiêu capacity của giai đoạn đó và có thể scale lên mức tải cần thiết trong thời gian đã cam kết.

## 2. Quản lý configuration drift giữa blue và green

### 2.1. Drift là gì?

**Configuration drift** là trạng thái cấu hình thực tế của môi trường khác với cấu hình chuẩn đã được phê duyệt hoặc khác với môi trường còn lại ngoài những khác biệt được cho phép.

Ví dụ blue và green có cùng image version theo dự kiến nhưng khác nhau ở:

- Biến môi trường như timeout, feature flag, endpoint hoặc giới hạn concurrency.
- ConfigMap, secret reference hoặc phiên bản secret đang được mount.
- ServiceAccount, IAM role, quyền truy cập bucket, database hoặc queue.
- NetworkPolicy, firewall, security group, DNS và route.
- CPU/memory request, limit, autoscaling range, replica và topology spread.
- Phiên bản sidecar, ingress/gateway, service mesh policy hoặc certificate.
- Schema database, migration state, cache key hoặc cấu hình queue consumer.

Drift có thể xuất hiện do chỉnh tay trong cluster, chart values khác nhau, pipeline dùng biến đầu vào khác, secret rotation không đồng bộ hoặc một môi trường không được cập nhật sau thay đổi hạ tầng.

### 2.2. Phân biệt khác biệt hợp lệ và drift ngoài ý muốn

Blue và green không nhất thiết phải có mọi giá trị giống hệt. Chúng có thể nằm ở hai region, account hoặc cluster với endpoint, subnet, hostname và secret riêng. Điều quan trọng là xác định **các bất biến cần giống nhau** và **các tham số được phép khác**.

| Nhóm cấu hình | Kỳ vọng giữa blue và green | Ví dụ |
|---|---|---|
| Artifact | Cùng artifact đã được kiểm chứng cho release tương ứng; khác version chỉ khi đó là mục đích của release | Image digest v1 ở blue, digest v2 ở green |
| Runtime contract | Tương thích về port, protocol, health endpoint và yêu cầu runtime | Cùng cổng 8080, cùng giao thức TLS |
| Resource policy | Được định cỡ theo vai trò nhưng phải nằm trong ngân sách đã phê duyệt | Green có replica tạm thời thấp hơn khi test, phải scale đủ trước cutover |
| Security/IAM | Quyền tối thiểu tương đương về chức năng; principal có thể khác theo môi trường | Role riêng nhưng cùng tập quyền cần thiết |
| Network | Đường đi và chính sách bảo mật phải đáp ứng cùng yêu cầu ứng dụng | Subnet khác nhưng truy cập được cùng dependency được phép |
| Application config | Giá trị chức năng quan trọng phải đồng nhất; endpoint môi trường được khai báo rõ | Timeout và feature flag giống nhau; hostname database khác nếu tách môi trường |
| Secret | Không cần cùng secret value nếu credential tách biệt; phải đúng loại, đúng quyền và đúng version được phê duyệt | Secret reference theo môi trường, version pin rõ ràng |
| Data/schema | Phải đáp ứng contract mà cả hai phiên bản cần dùng trong rollback window | Blue và green cùng đọc được schema mở rộng |

Một khác biệt có chủ đích cần được khai báo trong source of truth hoặc allowlist. Khác biệt không được giải thích phải được xem là drift và cần điều tra trước khi cutover.

### 2.3. Chuẩn hóa cấu hình bằng IaC và artifact bất biến

Để giảm drift:

1. **Dùng một source of truth.** Quản lý hạ tầng bằng Terraform, CloudFormation hoặc công cụ IaC tương ứng; quản lý workload bằng Helm, Kustomize hoặc manifest được version hóa.
2. **Build một artifact bất biến.** Dùng cùng image digest đã kiểm thử; tránh build lại một tag như `latest` riêng cho green.
3. **Tách cấu hình khỏi image.** Tham số theo môi trường được truyền qua ConfigMap, secret manager hoặc cấu hình triển khai có version.
4. **Pin version.** Ghi rõ chart version, image digest, secret version/reference, sidecar version và policy version.
5. **Tự động hóa cả hai môi trường.** Tạo và cập nhật blue/green bằng cùng pipeline và module IaC, chỉ truyền biến môi trường được cho phép.
6. **Phát hiện drift định kỳ.** Chạy plan/diff trước release và sau khi có thay đổi; cảnh báo khi tài nguyên thực tế khác source of truth.
7. **Không chỉnh tay không ghi nhận.** Nếu cần thao tác khẩn cấp, đưa thay đổi trở lại IaC/manifests sau khi ổn định và kiểm tra lại cả hai môi trường.

Với secret, chỉ so sánh reference, version, quyền truy cập và trạng thái đồng bộ. Không đưa giá trị secret vào log, diff công khai hoặc báo cáo release.

### 2.4. Kiểm tra drift trước cutover

Một quy trình kiểm tra có thể gồm:

- So sánh image digest, Pod template, labels, annotations và command/args.
- So sánh ConfigMap hash, biến môi trường không nhạy cảm và secret reference/version.
- So sánh ServiceAccount, RBAC, IAM, NetworkPolicy, security group và ingress/gateway policy.
- So sánh requests/limits, HPA, PDB, node selector, affinity và topology spread.
- So sánh endpoint phụ thuộc, DNS resolution, certificate chain và kết nối database/queue.
- Chạy smoke test trên green bằng tuyến riêng, kiểm tra health và một số luồng nghiệp vụ đại diện.
- Xác minh green không ghi dữ liệu hoặc phát side effect không mong muốn trong lúc test.

Ví dụ lệnh kiểm tra trong Kubernetes:

```bash
kubectl -n prod get deployment api-blue -o yaml
kubectl -n prod get deployment api-green -o yaml
kubectl -n prod diff -f blue-green-release.yaml
kubectl -n prod get pods -l app=api -o wide
kubectl -n prod get endpointslice -l kubernetes.io/service-name=api
```

Các lệnh này hỗ trợ kiểm tra manifest và endpoint. Chúng không tự phát hiện mọi drift ở cloud IAM, firewall, secret manager hoặc hệ thống ngoài cluster; các phần đó cần plan/diff và kiểm tra tương ứng của nền tảng.

## 3. Giới hạn kỹ thuật và vận hành của Blue-Green

### 3.1. Database và trạng thái dùng chung

Blue và green thường cùng truy cập database production. Điều này giúp green kiểm tra trên dữ liệu thật, nhưng cũng có nghĩa green có thể thay đổi trạng thái mà blue sẽ phải đọc sau rollback.

Ví dụ v2 ghi một enum hoặc định dạng JSON mới mà v1 không hiểu. Sau cutover, nếu lỗi ứng dụng buộc chuyển traffic về blue, blue có thể đọc dữ liệu mới sai hoặc từ chối xử lý. Chuyển route nhanh không làm schema quay lại trạng thái cũ.

Với thay đổi schema, nên dùng **expand–migrate–contract**:

1. **Expand:** thêm cột/bảng/index hoặc field theo cách tương thích ngược; không xóa trường cũ trong cùng bước.
2. **Migrate:** triển khai code đọc được cả định dạng cũ và mới; backfill theo lô, đối soát và kiểm soát dual-write nếu thực sự cần.
3. **Contract:** chỉ xóa cấu trúc cũ sau khi rollback window kết thúc và không còn consumer/phiên bản cần dùng.

Nếu green dùng database riêng, cần tính thời gian replication, độ trễ dữ liệu và cách xử lý các write phát sinh sau cutover. Không thể giả định chuyển route về blue sẽ tự đồng bộ dữ liệu ngược lại.

### 3.2. Side effect bên ngoài không được hoàn tác bằng đổi tuyến

Các hành động như gửi email, phát webhook, trừ tiền, tạo shipment, gửi message hoặc ghi dữ liệu vào hệ thống bên thứ ba có thể đã xảy ra trước khi phát hiện lỗi. Chuyển traffic về blue không thu hồi các hành động đó.

Giải pháp cần có tùy theo nghiệp vụ:

- Idempotency key và deduplication để retry không tạo tác vụ trùng.
- Outbox/inbox pattern để đồng bộ transaction và message.
- Đối soát giao dịch, bù trừ hoặc quy trình sửa dữ liệu.
- Feature flag hoặc chế độ chỉ đọc khi kiểm thử green.
- Kiểm soát quyền và endpoint để smoke test không gửi side effect thật.

Không cho phép smoke test green tạo giao dịch thật nếu chưa có dữ liệu thử và cơ chế hoàn tác/bù trừ rõ ràng.

### 3.3. Session, cache và kết nối dài

Nếu session nằm trong memory của blue, request tiếp theo của người dùng sau cutover có thể đi vào green và không tìm thấy session. Tương tự, cache local của hai môi trường có thể khác nhau hoặc chứa dữ liệu cũ.

Các hướng xử lý gồm:

- Lưu session ở kho dùng chung hoặc dùng token stateless có thời hạn phù hợp.
- Chia sẻ cache có schema/key tương thích hoặc chủ động warm cache green.
- Dùng connection draining và timeout phù hợp cho HTTP keep-alive, gRPC, WebSocket và streaming.
- Hỗ trợ reconnect/resume ở client cho kết nối dài.
- Kiểm tra cơ chế sticky session nếu ứng dụng vẫn phụ thuộc session gắn với backend; không mặc định sticky session giải quyết được mọi cutover.

### 3.4. Chuyển tuyến không phải thao tác tức thời tuyệt đối

Khi đổi selector Service, listener hoặc target group, các lớp định tuyến cần thời gian cập nhật. DNS cache, connection pool, keep-alive, NAT và client retry có thể khiến một phần request tiếp tục đi vào blue sau thời điểm cutover.

Do đó cần xác định:

- Cơ chế chuyển tuyến: Service selector, load balancer listener, target group, ingress, gateway hay DNS.
- Thời gian propagation và connection draining đã đo.
- Cách xác nhận traffic mới đã vào green và traffic cũ đã giảm về mức dự kiến.
- Cách xử lý request đang chạy và client reconnect.
- Điều kiện xác nhận cutover hoàn tất.

Không ghi “rollback trong vài giây” nếu chưa đo cả thời gian đổi tuyến, propagation, connection draining và thời gian ứng dụng ổn định sau chuyển đổi.

### 3.5. Blue-Green không tự cung cấp gradual traffic shift

Mô hình Blue-Green cơ bản thường chuyển phần lớn hoặc toàn bộ traffic từ blue sang green. Nó cho phép kiểm thử green trước cutover, nhưng không tự bảo đảm chỉ 1% hoặc 5% request production đi vào green.

Nếu yêu cầu là tăng traffic theo các bước 1% → 5% → 20% → 50%, cần bổ sung weighted routing, traffic splitting, service mesh hoặc rollout controller. Khi đó cách triển khai kết hợp có đặc tính của Canary; cần mô tả rõ cơ chế và trách nhiệm kiểm soát traffic trong release plan.

## 4. So sánh chi phí, drift và giới hạn theo phương án

| Tiêu chí | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Tài nguyên ứng dụng tạm thời | Thường không cần hai bộ cùng chạy; đổi lại có downtime | Tăng theo `maxSurge` và replica hiện tại | Thường giữ hai nhóm đủ capacity trong rollback window | Tăng theo số Pod canary và capacity cần cho stable |
| Chi phí phụ trợ | Có thể tăng do downtime, khởi động lại hoặc bảo trì | Có thêm tải trong lúc hai phiên bản cùng chạy | Có thể tăng đáng kể nếu nhân đôi cluster, database, storage hoặc license | Có thêm routing/telemetry và capacity canary; phụ thuộc hạ tầng |
| Rủi ro drift | Thấp hơn nếu chỉ một môi trường hoạt động, nhưng cấu hình sau release vẫn cần kiểm soát | Hai ReplicaSet cùng Deployment thường dùng chung cấu hình; dependency vẫn có thể drift | Cao hơn khi blue/green là hai environment, cluster hoặc account riêng | Có nguy cơ drift giữa stable và canary; cần quản lý routing và config |
| Phạm vi cutover | Toàn bộ sau khi bản mới khởi chạy | Từng Pod, tỷ lệ request không cố định | Thường toàn bộ hoặc phần lớn traffic | Có thể giới hạn theo request/cohort nếu có routing |
| Giới hạn chính | Downtime và thời gian khởi động | Cần tương thích phiên bản và capacity surge | Chi phí, dữ liệu/session dùng chung, cutover và giữ hai môi trường | Độ phức tạp routing/metric, đủ mẫu và side effect |

Blue-Green có lợi thế khi môi trường mới cần được kiểm thử hoàn chỉnh và tổ chức có thể trả chi phí giữ đường quay về. Nó kém phù hợp khi quota chỉ đủ một môi trường, dữ liệu không tương thích ngược hoặc yêu cầu bắt buộc giới hạn phơi nhiễm theo từng phần mà chưa có weighted routing.

## 5. Triển khai và kiểm tra Blue-Green trên Kubernetes

### 5.1. Tạo hai Deployment riêng

Mỗi Deployment dùng selector riêng để tránh Pod của blue và green bị lẫn. Cùng nhãn `app` giúp Service nhận diện ứng dụng; nhãn `track` xác định nhóm phiên bản.

Ví dụ rút gọn cho blue:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-blue
  namespace: prod
spec:
  replicas: 6
  selector:
    matchLabels:
      app: api
      track: blue
  template:
    metadata:
      labels:
        app: api
        track: blue
        version: v1
    spec:
      containers:
        - name: api
          image: registry.example.com/api@sha256:BLUE_DIGEST
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
```

Green có manifest tương ứng với `metadata.name: api-green`, selector `track: green`, label `version: v2` và image digest đã được kiểm thử. Hai Deployment phải có resource, security context, service account, probe, volume và policy phù hợp; khác biệt được phép phải được ghi trong release record.

### 5.2. Service chọn blue trước cutover

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: prod
spec:
  selector:
    app: api
    track: blue
  ports:
    - port: 80
      targetPort: 8080
```

Tạo một Service nội bộ riêng, ví dụ `api-green-test`, chọn `app: api` và `track: green` để smoke test green mà không chuyển traffic production. Route kiểm thử cần được giới hạn quyền truy cập và không tạo side effect thật.

### 5.3. Kiểm tra green trước cutover

```bash
kubectl -n prod rollout status deployment/api-green --timeout=10m
kubectl -n prod get pods -l app=api,track=green -o wide
kubectl -n prod get endpointslice -l kubernetes.io/service-name=api-green-test
kubectl -n prod diff -f blue-green-release.yaml
```

Trước khi đổi tuyến, xác nhận:

- Tất cả Pod green cần thiết đã Ready/Available.
- Image digest, ConfigMap hash, secret reference và runtime settings đúng release record.
- Green truy cập được dependency cần thiết và có đủ capacity cho tải dự kiến.
- Smoke test chức năng, latency, log và metric nghiệp vụ đạt ngưỡng.
- Schema và dữ liệu hiện tại tương thích với cả green và đường rollback về blue.
- Có người trực, lệnh cutover/rollback và dashboard đang theo dõi.

### 5.4. Cutover và rollback

Đổi selector Service từ `track: blue` sang `track: green`, áp dụng manifest đã được kiểm tra. Sau đó xác nhận EndpointSlice và traffic thực tế.

```bash
kubectl -n prod apply -f service-green.yaml
kubectl -n prod get endpointslice -l kubernetes.io/service-name=api -w
kubectl -n prod get pods -l app=api,track=green
```

Nếu phát hiện lỗi và blue còn tương thích dữ liệu, áp dụng lại Service manifest chọn `track: blue`:

```bash
kubectl -n prod apply -f service-blue.yaml
kubectl -n prod get endpointslice -l kubernetes.io/service-name=api -w
```

Đổi selector chỉ thay tập endpoint được chọn cho request mới theo cập nhật của control plane và data plane. Kết nối đang mở, session, DNS cache hoặc request đã đến green có thể còn tồn tại. Sau rollback, xác minh traffic đã quay về blue, metric phục hồi và dữ liệu do green ghi đã được đối soát.

Giữ blue trong rollback window đã định nghĩa. Chỉ scale down hoặc xóa blue khi đã hết thời gian giữ, release được chấp nhận và không còn yêu cầu quay về phiên bản cũ.

## 6. Ánh xạ sang cloud

Trên cloud, Blue-Green thường được triển khai bằng hai environment, hai nhóm instance/container hoặc hai target group. Load balancer chuyển listener hoặc route từ blue sang green sau khi green vượt health check.

| Thành phần | Blue | Green | Cần kiểm tra |
|---|---|---|---|
| Compute/cluster | Đang phục vụ production | Đã khởi chạy và sẵn sàng cutover | Capacity, quota, autoscaling và chi phí giữ song song |
| Target group/backend pool | Nhận traffic hiện tại | Được kiểm tra qua route nội bộ | Health check, target registration và connection draining |
| Network/IAM | Policy đang được dùng | Policy tương đương theo chức năng | Security group, route, role, secret access và certificate |
| Config/secret | Version cấu hình hiện tại | Version cấu hình của release | Diff, allowlist khác biệt và secret reference |
| Data/dependency | Đang dùng dữ liệu production | Dùng chung hoặc replication riêng | Schema compatibility, lag, connection và side effect |
| Observability | Dashboard hiện tại | Dashboard có nhãn version/environment | Metric, log, trace và alert trước/sau cutover |

Tên dịch vụ và hành vi chuyển tuyến khác nhau theo nhà cung cấp. Hãy xác nhận thời gian cập nhật listener, health check interval, deregistration delay, DNS cache, quota và chi phí thực tế trên nền tảng đang sử dụng.

## 7. Khi nào nên chọn phương án khác?

| Điều kiện thực tế | Đánh giá |
|---|---|
| Chỉ đủ capacity cho một môi trường và chấp nhận cửa sổ bảo trì | Recreate có thể phù hợp hơn nếu thời gian dừng được đo và chấp thuận |
| Cần cập nhật tuần tự với ít tài nguyên tăng thêm | Rolling Update có thể phù hợp nếu hai phiên bản tương thích và có surge capacity tối thiểu |
| Cần giới hạn chính xác phần traffic tiếp xúc với bản mới | Canary hoặc Blue-Green kết hợp weighted routing phù hợp hơn cutover toàn bộ |
| Blue không thể đọc dữ liệu green ghi và không có kế hoạch chuyển đổi dữ liệu | Chưa nên dùng Blue-Green với rollback nhanh cho thay đổi đó |
| Hai môi trường có nhiều cấu hình riêng, khó đồng bộ và thiếu kiểm tra drift | Giảm khác biệt bằng IaC hoặc chọn mô hình triển khai ít môi trường hơn |
| Cần giữ blue trong thời gian dài nhưng ngân sách không đủ | Đánh giá rollback window, snapshot/backup, khả năng tái tạo blue và chi phí phục hồi |

Blue-Green không phải cách giải quyết tự động cho migration phá hủy, stateful session, dữ liệu dùng chung hoặc side effect. Nếu các giới hạn này chưa được xử lý, cần thay đổi thứ tự release, thêm cơ chế tương thích hoặc chọn chiến lược phù hợp với ràng buộc.

## 8. Mẫu quyết định chi phí và drift

Trước mỗi release, ghi lại các mục sau để người phê duyệt hiểu rõ chi phí và điều kiện rollback:

| Trường | Nội dung cần ghi |
|---|---|
| Thời gian chạy song song | Từ lúc green được tạo đến lúc blue được phép gỡ |
| Capacity blue/green | Replica/instance, CPU, memory, autoscaling max và peak load |
| Chi phí compute tăng thêm | Node/instance/Pod-hour trong rollback window |
| Chi phí phụ trợ | Database, cache, queue, storage, network, observability và license |
| Tài nguyên dùng chung | Dependency nào dùng chung; tải tăng thêm dự kiến và giới hạn |
| Artifact | Image digest, chart/package version và build identifier |
| Cấu hình | IaC revision, manifest/chart values, ConfigMap hash và policy version |
| Secret | Secret reference/version và xác nhận quyền truy cập; không ghi secret value |
| Drift được phép | Danh sách khác biệt theo môi trường và lý do |
| Drift chưa giải thích | Danh sách, chủ sở hữu, cách xử lý và quyết định go/no-go |
| Data compatibility | Schema/API/event, replication lag, session và side effect |
| Cutover/rollback | Cơ chế, propagation time, người thao tác và thời gian đã diễn tập |
| Rollback window | Thời điểm bắt đầu/kết thúc và điều kiện được phép gỡ blue |

Ví dụ quyết định: “Duy trì blue và green song song trong 8 giờ; green dùng cùng image digest đã ký và cùng module IaC, với subnet và IAM principal khác theo allowlist. Chỉ cutover khi green có đủ 6 Pod Ready, smoke test đạt, database connection còn dưới ngưỡng và không có drift chưa giải thích. Giữ blue trong 24 giờ sau cutover; sau thời hạn này chỉ gỡ khi metric nghiệp vụ ổn định và migration không còn phụ thuộc schema cũ.”

## 9. Bài thực hành: đo chi phí, tìm drift và thử giới hạn

Thực hiện trên staging hoặc cloud sandbox có ngân sách giới hạn. Dùng dữ liệu giả lập và tài khoản/role không có quyền thực hiện giao dịch thật.

1. **Dựng blue.** Triển khai v1 với Service production giả lập, metric và dashboard. Ghi capacity, tài nguyên và chi phí nền.
2. **Tạo green.** Dùng cùng pipeline và IaC, phát hành v2 với image digest cố định. Ghi chi phí compute, storage, network và dịch vụ phụ trợ.
3. **Tạo khác biệt có chủ đích.** Thay một tham số được phép như hostname hoặc IAM principal; ghi allowlist. Sau đó tạo một drift ngoài ý muốn trong staging, ví dụ timeout hoặc resource request khác.
4. **Phát hiện drift.** Chạy IaC plan và manifest diff; xác định khác biệt nào hợp lệ, khác biệt nào phải sửa trước cutover.
5. **Kiểm tra green.** Xác nhận health, smoke test, quyền truy cập, schema và metric. Kiểm tra smoke test không tạo side effect production.
6. **Đo capacity và chi phí.** Chạy green với tải giả lập; tính phần chi phí tăng thêm theo thời gian giữ song song và so sánh với ngân sách.
7. **Cutover.** Chuyển Service selector hoặc load balancer route sang green; đo propagation, request còn ở blue và thời gian green ổn định.
8. **Thử giới hạn.** Kiểm tra một tình huống session, kết nối dài hoặc dữ liệu mới mà blue không hiểu; xác định điều kiện khiến rollback không an toàn.
9. **Rollback.** Chuyển tuyến về blue nếu dữ liệu tương thích; xác nhận metric, session, request và dữ liệu đã được đối soát.
10. **Kết thúc rollback window.** Ghi thời điểm có thể gỡ blue, chi phí giữ blue và bằng chứng cho quyết định kết thúc.

Bảng ghi nhận:

| Chỉ số | Kết quả |
|---|---|
| Chi phí blue trước release / ngày | … |
| Chi phí green tăng thêm / ngày | … |
| Chi phí database, network, storage và observability tăng thêm | … |
| Thời gian chạy song song | … |
| Tổng chi phí tăng thêm thực tế | … |
| Drift hợp lệ đã khai báo | … |
| Drift ngoài ý muốn đã phát hiện | … |
| Thời gian phát hiện và sửa drift | … |
| Thời gian green đạt đủ capacity/health | … |
| Thời gian cutover và propagation | … |
| Request/session còn ở blue sau cutover | … |
| Tác động dữ liệu/side effect | … |
| Thời gian rollback thực tế | … |
| Thời điểm và lý do kết thúc rollback window | … |

**Tiêu chí hoàn thành:** người học ước lượng được chi phí tăng thêm bằng số liệu; phân biệt khác biệt cấu hình hợp lệ với drift; chứng minh green đáp ứng capacity và health trước cutover; giải thích được giới hạn về dữ liệu, session, side effect và traffic; và xác nhận được điều kiện giữ/gỡ blue sau release.

## 10. Checklist trước khi chọn và vận hành Blue-Green

- [ ] Ngân sách đủ cho hai nhóm ứng dụng trong toàn bộ rollback window.
- [ ] Đã tính compute, node/cluster, database, cache, queue, storage, network, log/metric và license.
- [ ] Green có capacity đủ cho tải dự kiến, không chỉ đủ chạy smoke test.
- [ ] Blue và green được tạo bằng cùng pipeline/IaC; artifact được pin bằng digest.
- [ ] Khác biệt cấu hình hợp lệ đã được khai báo; không còn drift chưa giải thích.
- [ ] ConfigMap, secret reference/version, IAM, network, certificate và policy đã được xác minh.
- [ ] Database schema, event, cache key và dữ liệu mới tương thích với phiên bản cần rollback.
- [ ] Session, WebSocket, gRPC và connection draining có phương án xử lý.
- [ ] Smoke test green không tạo side effect thật ngoài dự kiến.
- [ ] Cơ chế cutover và rollback đã được diễn tập; propagation time được đo.
- [ ] Dashboard phân biệt blue/green và có metric kỹ thuật lẫn nghiệp vụ.
- [ ] Đã xác định người quyết định go/no-go và thời gian giữ blue.
- [ ] Chỉ gỡ blue khi hết rollback window và các điều kiện dữ liệu/vận hành được đáp ứng.

**Nguyên tắc quyết định:** Blue-Green đáng chọn khi lợi ích của môi trường mới được kiểm thử đầy đủ và khả năng quay về nhanh lớn hơn chi phí giữ hai môi trường. Quyết định chỉ đáng tin khi đã tính đủ tài nguyên, kiểm soát drift, kiểm tra dữ liệu và đo thời gian chuyển tuyến trong điều kiện gần production.
