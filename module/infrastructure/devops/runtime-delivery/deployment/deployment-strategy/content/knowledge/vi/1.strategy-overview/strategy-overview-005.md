# Nhận diện phạm vi ảnh hưởng khi nhiều phiên bản cùng tồn tại

## 1. Vì sao cần nhìn xa hơn số lượng Pod của mỗi phiên bản?

Khi triển khai ứng dụng, một khoảng thời gian có thể tồn tại đồng thời **phiên bản cũ (v1)** và **phiên bản mới (v2)**. Đây là trạng thái bình thường của Rolling Update, Blue-Green và Canary. Tuy nhiên, “cùng tồn tại” không chỉ có nghĩa là hai nhóm Pod đang chạy: người dùng có thể giữ phiên đăng nhập cũ, ứng dụng di động chưa cập nhật vẫn gọi API, tác vụ nền tiếp tục xử lý sự kiện do bản khác phát ra, và cả hai phiên bản có thể đọc/ghi chung cơ sở dữ liệu.

Trong phạm vi **chiến lược triển khai DevOps/runtime delivery** (`DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`), nhiệm vụ của người vận hành là xác định **phạm vi ảnh hưởng (blast radius)** trước khi chuyển lưu lượng, theo dõi trong lúc phát hành và giữ được đường rollback an toàn. Cần cân nhắc đồng thời downtime, lượng tài nguyên cần bổ sung, độ phức tạp vận hành và mức rủi ro khi các phiên bản tương tác.

Sau bài học, bạn cần có khả năng:

- Vẽ ranh giới giữa lưu lượng được chuyển sang v2 và các tài nguyên, dữ liệu, tác vụ vẫn dùng chung.
- Chỉ ra cặp tương tác v1/v2 nào có thể không tương thích, kể cả khi kiểm tra sức khỏe (health check) vẫn báo xanh.
- Giải thích vì sao “5% Canary” không mặc nhiên có nghĩa là chỉ 5% hệ thống bị ảnh hưởng.
- Lựa chọn cách quan sát, ngừng phát hành và rollback phù hợp cho Recreate, Rolling Update, Blue-Green và Canary trên Kubernetes hoặc nền tảng cloud.

## 2. Ba loại cùng tồn tại cần phân biệt

**Cùng tồn tại ở tầng chạy (runtime).** Trong một khoảng thời gian, request có thể đến v1 hoặc v2. Việc chọn phiên bản phụ thuộc Service, Ingress, API gateway, service mesh, load balancer hoặc bộ định tuyến của cloud. Hai request liên tiếp từ cùng một người dùng có thể tới hai bản khác nhau nếu không có cơ chế cố định phiên (session affinity).

**Cùng tồn tại ở tầng dữ liệu và trạng thái.** Hai bản có thể dùng chung bảng dữ liệu, hàng đợi, cache, object storage, token xác thực và dữ liệu phiên. Một thay đổi ghi bởi v2 có thể khiến v1 lỗi **ngay cả khi không có request nào được định tuyến trực tiếp tới v1 từ nhóm thử nghiệm**.

**Cùng tồn tại theo thời gian.** Pod v1 đã ngừng hoạt động không đồng nghĩa toàn bộ dấu vết v1 biến mất. Client cũ, sự kiện đã nằm trong queue, tác vụ chạy lâu, dữ liệu ghi trước đó và kết nối đang mở vẫn tồn tại. Do đó, thời điểm kết thúc Rolling Update chưa chắc là thời điểm có thể xóa trường dữ liệu hoặc giao thức cũ.

Ví dụ, hệ thống đặt hàng triển khai v2 với thay đổi giá trị trạng thái từ `PENDING` thành `AWAITING_PAYMENT`. Nếu v2 ghi giá trị mới vào bảng `orders` dùng chung nhưng v1 chỉ hiểu `PENDING`, màn hình tra cứu đơn trên v1 có thể lỗi dù chỉ một phần nhỏ request đi tới v2. Đây là **ảnh hưởng lan qua dữ liệu**, không phản ánh trực tiếp tỷ lệ lưu lượng của Canary.

## 3. Lập bản đồ nơi các phiên bản giao nhau

Hình sau minh họa một hệ thống có frontend/client, bộ định tuyến, ứng dụng web, dữ liệu dùng chung và worker xử lý bất đồng bộ:

```mermaid
flowchart LR
    C[Web / mobile / client cũ] --> R[Ingress / Gateway / LB]
    R --> V1[Ứng dụng v1]
    R --> V2[Ứng dụng v2]
    V1 --> D[(CSDL dùng chung)]
    V2 --> D
    V1 --> K[(Cache chung)]
    V2 --> K
    V1 --> Q[(Queue / Event stream)]
    V2 --> Q
    Q --> W1[Worker v1]
    Q --> W2[Worker v2]
```

Sơ đồ là **mô hình logic**, không hàm ý Kubernetes Service tự hỗ trợ phân chia lưu lượng theo phần trăm. Với hàng đợi kiểu *competing consumers*, một thông điệp thường do một consumer nhận; với pub/sub, có thể có nhiều subscriber nhận bản sao. Cần kiểm tra cơ chế thực tế trước khi kết luận mức độ lan truyền.

| Điểm giao nhau | Dấu hiệu hai phiên bản cùng tồn tại | Lỗi điển hình | Cách khoanh vùng và kiểm chứng |
| --- | --- | --- | --- |
| HTTP/API | Request phân bổ giữa Pod v1/v2; client cũ gọi API mới | Thay đổi field bắt buộc, mã lỗi, enum hoặc ý nghĩa response | Contract test cho client cũ và mới; metric theo `version`, `route`, `client_version` |
| CSDL | Hai bản đọc/ghi cùng bảng hoặc chung schema | v2 ghi giá trị v1 không hiểu; đổi tên/xóa cột sớm | Ma trận thao tác đọc/ghi; thử v1 trên schema đã mở rộng; quan sát lỗi query |
| Cache/session | Cùng đọc key, serialized value hoặc token | v2 đổi định dạng value khiến v1 giải mã sai; phiên đăng nhập bị mất | Version key/serialization; thử chuyển phiên qua hai bản; theo dõi cache miss |
| Queue/event | Producer và consumer khác version, backlog còn dữ liệu cũ | Consumer không hiểu event mới; xử lý trùng khi retry | Schema compatibility, dead-letter queue, queue lag, idempotency key |
| Tác vụ nền | CronJob/worker cũ vẫn chạy trong lúc API mới ra mắt | Chạy đồng thời tác vụ không an toàn; cập nhật lặp trạng thái | Kiểm kê job đang chạy, quy tắc leader/lock, khả năng chạy lại |
| Hệ thống ngoài | Webhook, đối tác, mobile app có vòng đời riêng | Thay đổi hợp đồng một chiều làm bên nhận lỗi | Version API và integration test với phiên bản được hỗ trợ |
| Quan sát/vận hành | Log và metric của hai bản trộn chung | Tổng số request thành công che lỗi riêng của v2 | Gắn version/release vào log, trace và dashboard; so baseline v1/v2 |

Đừng chỉ đặt câu hỏi “bao nhiêu Pod v2 đã Ready?”. Hãy hỏi thêm: **Ai đang đọc dữ liệu do v2 ghi? Bản nào đang tiêu thụ sự kiện do v2 phát ra? Ai tiếp tục hoạt động sau khi đã chuyển hết lưu lượng HTTP?**

## 4. So sánh phạm vi giao thoa của bốn chiến lược triển khai

| Chiến lược | Hai phiên bản có cùng phục vụ traffic? | Downtime và tài nguyên | Phạm vi ảnh hưởng nổi bật | Khả năng quay lại phiên bản cũ |
| --- | --- | --- | --- | --- |
| **Recreate** | Thông thường không: dừng Pod cũ rồi tạo Pod mới | Có nguy cơ gián đoạn; ít cần tài nguyên chạy song song | Traffic bị ảnh hưởng toàn bộ khi chuyển; client, dữ liệu và job cũ vẫn có thể còn | Triển khai lại v1; phải bảo đảm schema/dữ liệu vẫn tương thích |
| **Rolling Update** | Có, trong giai đoạn thay Pod theo đợt | Có thể duy trì phục vụ khi đủ capacity, readiness/draining đúng; cần tài nguyên tạm thời theo `maxSurge` | Request phân tán giữa v1/v2; DB/cache/queue chung; lỗi có thể lan qua dữ liệu | `rollout undo` có thể phục hồi Pod template trước đó, không hoàn tác dữ liệu |
| **Blue-Green** | Hai môi trường có thể cùng chạy, nhưng traffic chính được chuyển từ Blue sang Green | Cần gần gấp đôi tài nguyên cho lớp ứng dụng nếu giữ hai môi trường đầy đủ; cutover có thể ít/không gián đoạn nếu kiểm soát tốt | Lưu lượng được tách tương đối rõ; DB chung, session và kết nối đang mở có thể vượt ranh giới | Đổi định tuyến về Blue nhanh nếu Blue còn khỏe và dữ liệu tương thích |
| **Canary** | Có, v2 nhận một tỷ lệ request hoặc một nhóm người dùng | Không nhất thiết downtime; cần hai phiên bản, routing và quan sát chi tiết | Có thể giới hạn lỗi thuộc xử lý request; **không tự giới hạn** lỗi tác động tài nguyên chung | Đưa tỷ lệ v2 về 0, tiếp tục kiểm tra dữ liệu, event và công việc đã chạy |

Các nhận định trên là hành vi thường gặp, không phải bảo đảm tuyệt đối. Chẳng hạn, `maxUnavailable: 0` giúp Rolling Update cố giữ số Pod sẵn sàng, nhưng không khắc phục được thiếu tài nguyên node, readiness probe sai hoặc kết nối lâu bị ngắt. Trong Blue-Green, đổi Service selector hoặc load balancer không tự giải quyết được giao dịch đang thực hiện hay thay đổi schema phá vỡ tương thích.

**Lưu ý về Canary trên Kubernetes:** `Service` mặc định phân phối đến các endpoint đủ điều kiện theo cơ chế của hệ thống mạng; nó không cung cấp cấu hình tổng quát `weight: 5%` để bảo đảm đúng 5% request tới v2. Muốn chia tỷ lệ hoặc phân nhóm theo header/cookie/user, cần chức năng phù hợp từ Ingress controller, Gateway API implementation, service mesh hay cloud load balancer. Phải nêu rõ controller đang dùng và xác minh chính sách routing thực tế.

## 5. Đo phạm vi ảnh hưởng theo đường đi, không chỉ theo phần trăm traffic

Tỷ lệ Canary mô tả **cửa vào được chuyển**, còn blast radius thực tế phụ thuộc đường đi tiếp theo của dữ liệu và tác vụ. “5% request” cũng không đồng nghĩa “5% người dùng”: một người dùng có thể gửi nhiều request, có session affinity, hoặc một endpoint thanh toán có rủi ro cao hơn endpoint đọc danh sách.

Để phân tích, chia ảnh hưởng thành bốn phần:

1. **Đối tượng tiếp xúc:** nhóm user, tenant, vùng địa lý, client hoặc request có thể đến v2.
2. **Hệ thống dùng chung:** database, cache, queue, dịch vụ xác thực, cổng thanh toán và tài nguyên cluster có thể bị ảnh hưởng xuyên phiên bản.
3. **Độ nghiêm trọng:** lỗi chỉ tăng độ trễ của một API, làm mất chức năng của một nhóm user, hay làm hỏng dữ liệu dùng chung.
4. **Thời gian lan truyền và phát hiện:** lỗi đồng bộ xảy ra ngay; lỗi worker, dữ liệu batch, cache TTL hoặc webhook có thể xuất hiện sau vài phút đến vài giờ.

Ví dụ phân tích một đợt Canary v2 ở mức 5%:

| Thay đổi của v2 | Đối tượng chịu ảnh hưởng trực tiếp | Có thể lan sang v1? | Kết luận |
| --- | --- | --- | --- |
| Hiển thị sai nhãn trong response riêng của v2 | Request đến v2 | Thường không, nếu kết quả không được ghi/chia sẻ | Traffic routing có thể giới hạn phần lớn phạm vi |
| Ghi enum mới vào bảng đơn hàng chung | Những bản ghi do v2 sửa; bất kỳ v1 nào đọc chúng | Có | Mức ảnh hưởng có thể lớn hơn 5% request |
| Đổi cấu trúc payload event trên queue chung | Worker nhận event mới, kể cả v1 | Có | Cần kiểm tra contract producer/consumer trước khi tăng traffic |
| Chạy migration khóa bảng lớn | Mọi bản đang truy cập bảng | Có, ngay cả khi v2 nhận 0% request | Canary routing không giới hạn ảnh hưởng migration |
| Đổi cấu trúc cache cùng namespace | Mọi bản đọc những key bị thay | Có | Cần version cache key hoặc cơ chế đọc tương thích |

Không nên lấy phép nhân “tỷ lệ traffic × mức độ lỗi” làm con số rủi ro chính xác. Tỷ lệ request chỉ là một đầu vào; thay đổi ở tài nguyên chung có thể vượt ranh giới traffic ngay lập tức.

## 6. Kiểm tra tương thích hai chiều trước khi tăng lưu lượng

Khi v1 và v2 cùng tồn tại, **backward compatibility** (v2 xử lý được dữ liệu/đầu vào cũ) thường chưa đủ. Cần kiểm tra cả khả năng **v1 tiếp tục xử lý dữ liệu và tác động do v2 tạo ra** trong thời gian overlap hoặc khi rollback.

Ma trận tối thiểu cho luồng đặt hàng:

| Tình huống | Điều cần xác nhận | Nếu thất bại |
| --- | --- | --- |
| Client cũ → API v2 | API v2 vẫn nhận request cũ và giữ contract đã cam kết | Chặn rollout, bổ sung tương thích hoặc version API |
| Client mới → API v1 | Feature mới có fallback hoặc được định tuyến đúng | Không bật feature cho client mới trước khi hạ tầng sẵn sàng |
| v1 đọc bản ghi do v2 ghi | v1 hiểu field, enum, giá trị null/default và invariant | Đổi thiết kế ghi, dùng feature flag hoặc schema chuyển tiếp |
| v2 đọc bản ghi do v1 ghi | v2 xử lý dữ liệu cũ chưa backfill | Bổ sung fallback, test dữ liệu lịch sử |
| Worker v1 nhận event từ v2 | Event có schema tương thích và ý nghĩa không đổi bất ngờ | Dùng schema version/consumer mới, hỗ trợ song song |
| Rollback v2 → v1 | v1 chạy được trên DB đã migrate; xử lý được event còn tồn | Không cho phép cutover/rollback chỉ bằng image; chuẩn bị phục hồi có kiểm soát |

Một quy trình điển hình để thay đổi schema an toàn là **Expand → Migrate → Contract**:

1. **Expand:** thêm cột/bảng/field mới theo cách v1 vẫn chạy được; giữ trường cũ và tránh thay đổi ý nghĩa của giá trị hiện hữu. Áp dụng migration và kiểm tra v1 trước khi mở traffic v2.
2. **Migrate:** triển khai v2 đọc được cả dạng cũ và mới; nếu cần, ghi tương thích hoặc dùng dual-write được kiểm soát và giám sát. Backfill dữ liệu lịch sử theo lô nhỏ, có khả năng chạy lại và đo lỗi.
3. **Contract:** chỉ ngừng hỗ trợ trường cũ khi chắc chắn không còn runtime, client, job hay nhu cầu rollback phụ thuộc trường đó. Bước này thường thuộc một lần phát hành sau.

Ví dụ, để thay `customer_name` bằng `buyer_name`, không xóa `customer_name` ngay khi v2 được deploy. Có thể thêm `buyer_name`, cho v2 đọc fallback từ `customer_name`, đồng bộ dữ liệu theo quy tắc rõ ràng và kiểm tra v1 vẫn đọc được; sau khi xác nhận không còn phiên bản cũ cần rollback mới xóa trường. Dual-write cần xác định nguồn dữ liệu chuẩn và cách xử lý khi chỉ một lần ghi thành công.

Các biện pháp tương tự cần áp dụng cho **cache** (version key hoặc serializer tương thích), **event** (field bổ sung tùy chọn, schema version, consumer hỗ trợ nhiều bản), **session/token** (định dạng dùng chung hoặc cơ chế chuyển đổi), **job** (idempotency, lock, retry và giới hạn concurrency). Với kết nối dài như WebSocket hoặc streaming, cần kế hoạch *drain*; routing mới không tự kết thúc kết nối cũ một cách an toàn.

## 7. Thực hành nhận diện phạm vi ảnh hưởng trên Kubernetes

Giả sử namespace `demo` có Deployment `checkout` 4 replica, Service cùng tên chuyển request tới các Pod có nhãn `app=checkout`. Trước khi rollout, hãy lập bảng các phụ thuộc chung (DB, queue, cache, worker) và đánh dấu thành phần nào còn dùng v1. Đoạn cấu hình sau minh họa **Rolling Update**, không phải Canary có trọng số:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        version: v2
    spec:
      containers:
        - name: app
          image: registry.example.com/checkout:v2
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
```

Với `maxSurge: 1`, trong điều kiện bình thường Kubernetes có thể tạo tối đa một Pod bổ sung so với 4 replica mong muốn trong quá trình cập nhật. `maxUnavailable: 0` đặt mục tiêu giữ các replica khả dụng khi thay bản. Readiness probe cần phản ánh việc ứng dụng **có thể phục vụ request** và được thử với lỗi thực tế; endpoint `/ready` chỉ là ví dụ, phải do ứng dụng cung cấp. Cần có đủ tài nguyên cho Pod bổ sung và kế hoạch drain các kết nối đang xử lý.

Các lệnh quan sát minh họa (chạy trên môi trường thử nghiệm đã cấu hình context phù hợp):

```bash
# Kiểm tra chiến lược và số replica mong muốn/khả dụng.
kubectl -n demo describe deployment checkout

# Nhìn các Pod v1/v2 trong thời gian overlap (nếu có nhãn version).
kubectl -n demo get pods -l app=checkout -L version -w

# Xem các endpoint có thể nhận traffic của Service.
kubectl -n demo get endpointslices -l kubernetes.io/service-name=checkout

# Theo dõi tiến trình; lệnh này không đo tỷ lệ lỗi nghiệp vụ.
kubectl -n demo rollout status deployment/checkout --timeout=180s
```

Trong một bài thực hành Rolling Update, sau khi lưu manifest và thiết lập image ban đầu là v1, thay image bằng v2 bằng cơ chế triển khai được phép của môi trường lab; theo dõi Pod v1/v2 và EndpointSlice theo thời gian. Ghi lại **thời điểm có hai bản cùng hoạt động**, **thời điểm chỉ còn v2**, và **các phụ thuộc vẫn có thể chứa dữ liệu v1**. Nếu các Pod thiếu nhãn version, đối chiếu `image`/`imageID` và ReplicaSet để phân biệt bản, đừng kết luận dựa vào tên Pod.

Muốn làm bài lab Blue-Green/Canary, cần hai tập workload độc lập và quy tắc routing cụ thể. Với Blue-Green, xác nhận Service/load balancer chỉ sang tập mong muốn và kiểm tra các request đang được drain. Với Canary, dùng gateway/Ingress/service mesh/cloud load balancer **thực sự hỗ trợ** trọng số hoặc chia nhóm; ghi nhận cấu hình và tỷ lệ request quan sát được theo version. Không suy ra tỷ lệ Canary chỉ từ số lượng replica của hai Deployment.

## 8. Quan sát theo phiên bản và đặt điều kiện dừng

Kubernetes báo Pod Ready và Deployment đã hoàn tất rollout là **tín hiệu hạ tầng**, chưa đủ để kết luận phát hành an toàn. Cần quan sát theo `release/version`, route, cohort và theo tài nguyên dùng chung:

| Nhóm tín hiệu | Cần đo gì? | Vì sao cần tách v1/v2 hoặc quan sát chung? |
| --- | --- | --- |
| HTTP | Tỷ lệ 5xx/4xx bất thường, độ trễ p95/p99, timeout, throughput | Tổng trung bình che lỗi chỉ xảy ra ở Canary hoặc một endpoint |
| Nghiệp vụ | Tỷ lệ thanh toán thành công, tạo đơn, hoàn tiền, dữ liệu sai | 2xx không bảo đảm nghiệp vụ đúng |
| Pod/cluster | Ready replicas, restart, CPU/memory, OOM, số endpoint | Thiếu capacity và lỗi probe có thể gây downtime khi rollout |
| CSDL/cache | Query error, lock wait, pool saturation, cache hit/miss, lỗi deserialize | Tài nguyên chung có thể gây lỗi ở cả v1 lẫn v2 |
| Bất đồng bộ | Queue lag, retry, dead-letter, độ tuổi event cũ, xử lý trùng | Lỗi có thể xuất hiện sau khi traffic HTTP đã ổn định |
| Phân nhóm | User/tenant/vùng, client version, feature flag, tỷ lệ request theo release | Đo đúng nhóm thực sự tiếp xúc với thay đổi |

Hãy đặt **ngưỡng dừng trước khi phát hành**, dựa trên baseline và SLO thực tế. Ví dụ trong lab, tạm dừng tăng Canary nếu tỷ lệ lỗi 5xx của v2 cao hơn baseline đáng kể, p95 tăng mạnh, hoặc queue lag tăng liên tục; không dùng ngưỡng ví dụ này như giá trị chung cho mọi hệ thống. Cần đủ request và cửa sổ quan sát để tránh quyết định từ mẫu quá nhỏ, đồng thời dành thời gian cho luồng chậm và tác vụ nền.

Khi phát hiện bất thường, xác định lỗi thuộc **traffic v2**, **tài nguyên chung**, hay **dữ liệu/event đã được v2 tạo ra**. Ba loại này dẫn tới cách xử lý khác nhau: ngừng chuyển traffic có thể giải quyết loại đầu tiên, nhưng không tự sửa hai loại sau.

## 9. Rollback khi v1 và v2 đã tác động qua lại

Một kế hoạch rollback có ít nhất hai mặt:

**Khôi phục luồng request.** Rolling Update có thể đưa Deployment về Pod template trước bằng `kubectl rollout undo deployment/checkout` nếu lịch sử rollout còn tồn tại. Blue-Green chuyển routing về Blue; Canary dừng tăng và đưa traffic v2 về 0. Với Recreate phải triển khai/khởi động lại v1, nên cần tính thời gian khởi động và nguy cơ gián đoạn.

**Xử lý hệ quả đã phát sinh.** Kiểm tra dữ liệu do v2 ghi, migration đã chạy, event chờ xử lý, tác vụ bất đồng bộ, cache và session. Không giả định `rollout undo` hoàn tác CSDL. Rollback schema phá hủy dữ liệu có thể nguy hiểm hơn việc giữ schema đã mở rộng và chạy v1 tương thích. Nếu phát sinh side effect ở hệ thống ngoài (thanh toán, gửi email, webhook), cần cơ chế đối soát hoặc thao tác bù (compensation), không đơn giản phát lại mọi request.

Một quy trình phản ứng thực tế:

1. **Dừng mở rộng phạm vi:** đóng feature flag hoặc đưa routing v2 về 0 nếu khả thi; tạm dừng rollout đang tiến triển.
2. **Giữ dấu vết:** lưu release ID, thời điểm, request/trace mẫu, migration version và số event tồn; kiểm tra dữ liệu nhạy cảm theo quy định hệ thống.
3. **Kiểm tra khả năng chạy lại v1:** xác nhận v1 hiểu schema và dữ liệu mới; nếu không, áp dụng kế hoạch phục hồi dữ liệu/ứng dụng đã chuẩn bị trước.
4. **Khôi phục và quan sát:** đưa workload/routing về bản ổn định, theo dõi cả metric ứng dụng lẫn DB/cache/queue và các sự kiện phát sinh trễ.
5. **Chỉ kết thúc sự cố khi trạng thái chung ổn định:** xác nhận không còn backlog lỗi, giao dịch chưa đối soát hoặc client không tương thích.

Rollback được coi là *đã thử nghiệm* khi thực hành cả bước quay lại workload lẫn kiểm chứng dữ liệu và event, thay vì chỉ thấy Pod v1 Ready.

## 10. Bài tập tình huống: chọn ranh giới phát hành hợp lý

Nhóm của bạn có hệ thống `checkout` phục vụ nhiều tenant. Bản v2 bổ sung field `payment_method` vào response, thay đổi cấu trúc cache của giỏ hàng và phát thêm loại event `PaymentAuthorized`. Mục tiêu là hạn chế downtime và phát hiện lỗi trên nhóm nhỏ trước khi mở rộng.

Hãy lập bảng với các cột **thay đổi**, **đối tượng tiếp xúc**, **phụ thuộc chung**, **v1 có xử lý được không**, **tín hiệu quan sát**, **rollback**. Một cách phân tích tham khảo:

| Thay đổi | Phạm vi ban đầu | Rủi ro vượt nhóm Canary | Việc cần làm trước khi tăng tỷ lệ |
| --- | --- | --- | --- |
| Thêm field `payment_method` tùy chọn vào response | Client nhận response v2 | Client parser cũ không chấp nhận field lạ hoặc ý nghĩa mới | Contract test với client thực tế được hỗ trợ |
| Đổi serialization cache giỏ hàng | Request v2 đọc/ghi cache | v1 đọc key do v2 ghi bị lỗi giải mã | Version cache key hoặc giữ định dạng tương thích; kiểm tra cache TTL |
| Phát event `PaymentAuthorized` | Các consumer của cùng event stream | Worker v1 có thể bỏ sót hoặc từ chối event, gây backlog | Đưa consumer tương thích lên trước; kiểm tra retry/DLQ |
| Thử nghiệm 5% user theo tenant | Các tenant được chọn, nếu routing ổn định | Mọi tenant có thể dùng chung DB, queue, tài nguyên | Cố định nhóm thử, gắn telemetry tenant/version, kiểm tra dữ liệu dùng chung |

Chiến lược phù hợp có thể là **Canary theo tenant** nếu routing và metric hỗ trợ, sau khi đã bảo đảm tương thích cache, event và schema. Blue-Green có thể thuận tiện nếu muốn chuẩn bị môi trường mới đầy đủ và cutover nhanh, nhưng riêng việc giữ hai màu không loại trừ rủi ro DB/queue chung. Rolling Update đơn giản hơn về vận hành nhưng khó giới hạn chính xác nhóm người dùng tiếp xúc với v2. Recreate thường không đáp ứng mục tiêu hạn chế downtime của tình huống này.

**Tiêu chí hoàn thành bài thực hành:** bạn chỉ rõ điểm giao nhau của v1/v2 trên sơ đồ; chứng minh được đường tương thích khi đọc/ghi dữ liệu và nhận event; có metric theo release/cohort; giải thích được cách ngừng mở rộng và rollback bao gồm cả hệ quả ở dữ liệu, queue và session.

## 11. Checklist trước khi xác nhận một bản phát hành an toàn

- **Trước triển khai:** liệt kê toàn bộ client, API, Pod, job, DB, cache, queue, đối tác và kết nối dài; lập ma trận tương thích v1/v2; xác nhận probe, capacity, định tuyến, ngưỡng dừng, thời gian quan sát và đường rollback.
- **Trong khi hai bản cùng tồn tại:** theo dõi đúng tỉ lệ traffic thực tế, lỗi/độ trễ theo version và nhóm người dùng; giám sát tài nguyên chung; kiểm tra tác vụ phát sinh trễ; không tiếp tục tăng traffic khi có dấu hiệu sai lệch.
- **Sau khi chuyển hết traffic:** xác nhận không còn Pod/job/client cần tương thích với v1; kiểm tra backlog, session, dữ liệu, event và kết nối cũ trước khi xóa schema hoặc cơ chế tương thích.

Điểm cốt lõi là: **chiến lược triển khai kiểm soát cách mã mới nhận traffic; phạm vi ảnh hưởng thực tế còn phụ thuộc tất cả trạng thái và tác vụ mà nhiều phiên bản có thể chia sẻ.** Thiết kế tương thích và khả năng quan sát phải bao trùm cả hai phía của ranh giới đó.
