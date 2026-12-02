# Tránh phụ thuộc vòng làm các dịch vụ không thể sẵn sàng

## 1. Vì sao phụ thuộc vòng gây sự cố khởi động?

Trong một hệ thống gồm nhiều dịch vụ, một dịch vụ thường cần gọi dịch vụ khác để xác thực, lấy cấu hình, đọc dữ liệu hoặc hoàn thành một chức năng. Các quan hệ này tạo thành đồ thị phụ thuộc. Nếu các dịch vụ phụ thuộc lẫn nhau theo một vòng khép kín, chúng có thể cùng chờ nhau trong lúc khởi động.

Ví dụ, `orders-api` chỉ báo Ready sau khi gọi được `inventory-api`, trong khi `inventory-api` chỉ báo Ready sau khi gọi được `orders-api`. Khi hai dịch vụ vừa được triển khai:

- `orders-api` chưa Ready nên Service chưa có endpoint sẵn sàng.
- `inventory-api` cũng chưa Ready nên Service của nó chưa có endpoint sẵn sàng.
- Mỗi dịch vụ chờ endpoint của dịch vụ kia để hoàn tất startup.
- Không dịch vụ nào đạt Ready, dù container có thể đang chạy bình thường.

Đây là một dạng **phụ thuộc vòng (circular dependency)**. Trong Kubernetes, tình huống này đặc biệt dễ gây deadlock khi readiness probe phụ thuộc vào một dịch vụ khác, Service chỉ công bố endpoint Ready, hoặc init container chờ một endpoint mà chính workload đang chờ lại phụ thuộc vào nó.

Mục tiêu thiết kế là làm cho các quan hệ phụ thuộc có thể khởi động theo thứ tự rõ ràng, hoặc loại bỏ việc một dịch vụ phải chờ đồng bộ dịch vụ khác trong giai đoạn startup. Với nhiều hệ thống, đồ thị phụ thuộc khởi động nên là đồ thị có hướng không chu trình (DAG - Directed Acyclic Graph).

## 2. Mô hình hóa dependency graph

Có thể biểu diễn mỗi dịch vụ hoặc thành phần là một node. Một cạnh có hướng `A -> B` nghĩa là A cần B cho một hoạt động đã xác định. Cần ghi rõ loại phụ thuộc, vì “cần” có thể có nhiều nghĩa:

- **Build-time dependency:** A cần thư viện hoặc artifact của B để build.
- **Startup dependency:** A cần B trước khi tiến trình có thể khởi tạo.
- **Readiness dependency:** A chỉ có thể nhận traffic khi B đáp ứng một điều kiện.
- **Runtime dependency:** A cần B khi xử lý một số request hoặc tác vụ.
- **Data dependency:** A đọc hoặc ghi dữ liệu do B sở hữu.
- **Operational dependency:** A cần B cho giám sát, triển khai, cấu hình hoặc quản trị.

Không phải mọi runtime dependency đều cần chặn startup. Ví dụ, `orders-api` có thể khởi động và phục vụ chức năng đọc đơn hàng dù `recommendation-api` tạm thời không hoạt động. Nếu recommendation là chức năng tùy chọn, nó nên được xử lý như dependency có thể suy giảm thay vì điều kiện bắt buộc để toàn bộ API báo NotReady.

### 2.1. Đồ thị không có chu trình

Ví dụ một đồ thị khởi động theo thứ tự một chiều:

```mermaid
flowchart LR
    W[Web frontend] --> O[Orders API]
    O --> C[Catalog API]
    O --> I[Inventory API]
    C --> DB[(Catalog DB)]
    I --> IDB[(Inventory DB)]
    O --> ODB[(Orders DB)]
```

Trong các sơ đồ dependency, mũi tên `A -> B` luôn có nghĩa A cần B. Catalog, Inventory và Orders phụ thuộc database riêng; Orders còn gọi Catalog và Inventory; frontend gọi Orders. Nếu từng cạnh được hiểu là điều kiện bắt buộc cho startup, có thể khởi động các database trước, sau đó các API và cuối cùng là frontend.

### 2.2. Đồ thị có chu trình

```mermaid
flowchart LR
    A[Orders API] --> B[Inventory API]
    B --> C[Pricing API]
    C --> A
```

Ba dịch vụ tạo thành một strongly connected component (SCC): từ mỗi dịch vụ đều có đường đi tới các dịch vụ còn lại. Không có thứ tự khởi động tuyến tính nào thỏa mãn tất cả điều kiện nếu mỗi cạnh đều là hard startup dependency.

Một chu trình không nhất thiết luôn là lỗi. Các dịch vụ có thể gọi nhau trong lúc xử lý request sau khi đã khởi động. Vấn đề xuất hiện khi chu trình trở thành điều kiện để khởi động, đạt readiness hoặc hoàn tất một giao dịch đồng bộ không thể tiến triển.

### 2.3. Phân loại cạnh trước khi sửa kiến trúc

Với từng quan hệ A -> B, hãy hỏi:

1. A có cần B để tiến trình khởi động hay chỉ cần khi một chức năng cụ thể được gọi?
2. Nếu B tạm thời lỗi, A có thể phục vụ một phần chức năng không?
3. A có thể dùng cache, dữ liệu mặc định hoặc hàng đợi để tiếp tục không?
4. B có gọi ngược lại A trong cùng giai đoạn startup không?
5. Quan hệ này có thể chuyển thành trao đổi bất đồng bộ không?

Ghi rõ loại dependency giúp tránh biến mọi dịch vụ được gọi thành một hard prerequisite của readiness.

## 3. Kubernetes không tự sắp thứ tự khởi động giữa các Deployment

Kubernetes điều phối từng workload theo desired state. Deployment controller cố gắng duy trì số replica; scheduler chọn node; kubelet khởi chạy Pod; Service và EndpointSlice cập nhật backend. Kubernetes không có cơ chế mặc định bảo đảm Deployment A phải Ready trước khi Deployment B bắt đầu.

Nếu tạo nhiều Deployment cùng lúc, các Pod có thể được schedule và khởi động song song. Thứ tự tạo manifest trong một lệnh `kubectl apply -f` không phải cơ chế dependency đáng tin cậy giữa các ứng dụng.

Các cơ chế thường được dùng để điều phối startup có giới hạn:

- **Init container:** chạy trước container ứng dụng trong cùng Pod; có thể kiểm tra một prerequisite bên ngoài.
- **Startup probe:** cho phép ứng dụng cần thời gian khởi động dài hoàn tất trước khi liveness/readiness bắt đầu.
- **Readiness probe:** điều khiển Pod có được xem là sẵn sàng nhận traffic hay không.
- **Job:** thực hiện một công việc chuẩn bị hữu hạn, ví dụ migration tương thích schema, trước khi rollout ứng dụng.
- **Deployment pipeline/GitOps orchestration:** áp dụng các lớp tài nguyên theo giai đoạn nếu có prerequisite thực sự.

Những cơ chế này không tự giải quyết một đồ thị có chu trình. Init container chờ B trong khi B chờ A chỉ làm A không bao giờ khởi động container chính. Pipeline áp dụng A trước B cũng không giúp nếu B cần A Ready còn A lại cần B Ready.

## 4. Vì sao Service discovery và readiness có thể tạo deadlock?

Service cung cấp địa chỉ truy cập ổn định cho một nhóm Pod. EndpointSlice phản ánh các endpoint được chọn từ Pod phù hợp với selector và điều kiện sẵn sàng.

Thông thường, Pod chưa Ready không được đưa vào danh sách endpoint phục vụ traffic của Service. Vì vậy, nếu readiness của A gọi B và readiness của B gọi A, cả hai Service có thể không có endpoint Ready để trả lời request health check.

Chuỗi deadlock:

1. Pod A được tạo nhưng readiness thất bại vì không gọi được Service B.
2. Pod B được tạo nhưng readiness thất bại vì không gọi được Service A.
3. Service A không có endpoint Ready; Service B cũng không có endpoint Ready.
4. Hai probe tiếp tục thất bại và hai dịch vụ không bao giờ đạt Ready.

DNS có thể phân giải tên Service ngay cả khi Service chưa có endpoint. Phân giải DNS thành công chỉ chứng minh tên được phân giải, không chứng minh backend có thể phục vụ request. Với headless Service, kết quả DNS thường phản ánh các địa chỉ endpoint; hành vi với endpoint chưa Ready còn phụ thuộc cấu hình `publishNotReadyAddresses` và cách client sử dụng.

Không nên bật `publishNotReadyAddresses: true` chỉ để che một vòng phụ thuộc. Cấu hình này có thể công bố địa chỉ Pod chưa Ready cho mục đích peer discovery đặc biệt, ví dụ thành viên StatefulSet cần tìm nhau trước khi hình thành quorum. Ứng dụng phải tự xử lý trạng thái chưa sẵn sàng; đây không phải cách chữa dependency cycle tổng quát.

## 5. Phân biệt startup, readiness và liveness

Một nguyên nhân phổ biến của vòng phụ thuộc là dùng health check sai mục đích.

| Cơ chế | Câu hỏi cần trả lời | Khi thất bại |
| --- | --- | --- |
| Startup probe | Ứng dụng đã hoàn tất giai đoạn khởi động ban đầu chưa? | Kubelet tiếp tục kiểm tra; khi vượt ngưỡng thất bại, container bị restart |
| Readiness probe | Pod có thể nhận traffic vào lúc này không? | Pod bị đánh dấu NotReady và bị loại khỏi endpoint phục vụ thông thường |
| Liveness probe | Tiến trình có còn hoạt động đúng để tiếp tục chạy không? | Kubelet restart container khi thất bại liên tục theo ngưỡng |

### 5.1. Readiness nên đo khả năng phục vụ của chính dịch vụ

Readiness có thể kiểm tra các điều kiện thiết yếu mà dịch vụ cần để nhận request. Ví dụ, API cần hoàn tất nạp cấu hình, mở listener và thiết lập pool kết nối tới database bắt buộc.

Tuy nhiên, nếu readiness gọi đồng bộ mọi dịch vụ mà API có thể sử dụng, một dependency phụ bị lỗi sẽ làm toàn bộ Pod rời khỏi Service. Nếu hai dịch vụ cùng làm như vậy và có gọi qua lại, vòng phụ thuộc có thể khiến cả hai không bao giờ có endpoint.

Nên chia health signal thành:

- **Liveness:** kiểm tra tiến trình và event loop còn hoạt động; tránh gọi dependency từ xa.
- **Readiness:** kiểm tra dịch vụ có thể thực hiện phần chức năng cốt lõi đã cam kết; chỉ bao gồm dependency thực sự bắt buộc.
- **Dependency status:** cung cấp thông tin chi tiết về database, queue, API ngoài hoặc chức năng tùy chọn qua metric, log hoặc endpoint chẩn đoán riêng.

Nếu một dependency không thiết yếu tạm lỗi, ứng dụng có thể vẫn Ready và trả degraded response cho chức năng liên quan. Nếu database là bắt buộc để xử lý mọi request, readiness có thể phản ánh trạng thái database, nhưng cần tránh việc database lại phụ thuộc ngược vào ứng dụng đó trong startup.

### 5.2. Liveness không nên restart vì dependency từ xa

Nếu liveness của A gọi B, mỗi lần B chậm hoặc lỗi có thể làm kubelet restart A. Khi A restart, B có thể mất client hoặc request đang xử lý, gây thêm tải và làm lỗi lan rộng.

Liveness nên trả lời tiến trình có thể tự tiếp tục không. Nếu A không thể kết nối B, thường nên dùng timeout, retry có giới hạn, circuit breaker và readiness/degraded behavior phù hợp thay vì restart A liên tục.

### 5.3. Startup probe không phá được chu trình

Startup probe hữu ích khi ứng dụng cần thời gian khởi tạo lâu, ví dụ nạp cache hoặc phục hồi journal. Nó trì hoãn việc áp dụng liveness và readiness cho đến khi startup probe thành công.

Nếu startup probe của A đợi B, còn startup probe của B đợi A, hai container vẫn chờ nhau. Tăng `failureThreshold` hoặc `periodSeconds` chỉ kéo dài thời gian deadlock.

## 6. Init container và script chờ dependency

Init container chạy tuần tự trước các container ứng dụng trong cùng Pod. Một mẫu thường gặp là chờ database hoặc API prerequisite trước khi khởi động ứng dụng.

Ví dụ dưới đây minh họa init container chờ một dịch vụ độc lập:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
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
      initContainers:
        - name: wait-for-database
          image: busybox:1.36
          command:
            - sh
            - -c
            - |
              attempt=0
              until nc -z -w 2 postgres.production.svc.cluster.local 5432; do
                attempt=$((attempt + 1))
                if [ "$attempt" -ge 40 ]; then
                  echo "database did not become reachable before timeout"
                  exit 1
                fi
                echo "waiting for database"
                sleep 3
              done
      containers:
        - name: api
          image: registry.example.com/orders-api:1.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
```

Mẫu này chỉ phù hợp khi database là prerequisite độc lập và có thể khởi động mà không cần `orders-api`. Lệnh `nc -z` chỉ kiểm tra TCP port mở; nó không xác minh database đã sẵn sàng xử lý truy vấn, có schema đúng hoặc credential hợp lệ. Vòng lặp giới hạn số lần chờ để Pod thể hiện lỗi rõ ràng nếu database không xuất hiện; ứng dụng vẫn cần kiểm tra kết nối và xử lý lỗi khi runtime.

Không nên tạo init container chờ Service của một ứng dụng đang chờ chính Pod này Ready. Khi đó container chính chưa chạy nên không thể cung cấp endpoint mà dependency cần; đây là vòng chờ trực tiếp.

Init container chờ vô hạn cũng có thể làm rollout bị kẹt khi prerequisite mất lâu. Nếu dùng, cần timeout, log rõ ràng và cảnh báo; sau timeout, Pod nên thể hiện lỗi có thể chẩn đoán thay vì lặp im lặng mãi mãi.

## 7. Các mẫu kiến trúc để phá vỡ dependency cycle

### 7.1. Tách capability dùng chung thành một dịch vụ độc lập

Nếu A và B cùng cần một chức năng mà hiện tại một bên cung cấp cho bên kia, có thể tách capability đó thành C. A và B cùng phụ thuộc C theo một chiều.

Ví dụ, `orders-api` và `inventory-api` cùng cần thông tin danh tính. Nếu `orders-api` cung cấp identity lookup còn `inventory-api` lại cần `orders-api` để khởi động, hãy chuyển identity/bootstrap capability sang IdP hoặc identity service độc lập.

```mermaid
flowchart LR
    A[Orders API] --> C[Identity service]
    B[Inventory API] --> C
    A -. không gọi đồng bộ .-> B
```

Việc tách dịch vụ chỉ hữu ích nếu C thực sự độc lập. Nếu identity service lại cần gọi ngược A hoặc B để khởi động, chu trình vẫn còn.

### 7.2. Chuyển lời gọi đồng bộ thành sự kiện bất đồng bộ

Nếu A chỉ cần thông báo cho B về một thay đổi, không nhất thiết phải gọi B đồng bộ rồi chờ phản hồi. A có thể ghi sự kiện vào broker hoặc transactional outbox; B tiêu thụ sự kiện khi sẵn sàng.

Ví dụ, khi đơn hàng được tạo, `orders-api` lưu đơn hàng và event `OrderCreated` trong cùng transaction/outbox. `inventory-worker` tiêu thụ event để giữ hàng. Orders không cần đợi Inventory API khởi động để chính API bắt đầu phục vụ.

```mermaid
flowchart LR
    O[Orders API] --> DB[(Orders DB + Outbox)]
    DB --> P[Outbox publisher]
    P --> Q[(Message broker)]
    Q --> W[Inventory worker]
    W --> I[(Inventory DB)]
```

Mẫu này giảm coupling thời gian chạy nhưng chuyển bài toán sang delivery semantics, retry, idempotency, ordering và eventual consistency. Consumer cần xử lý message trùng và DLQ; producer cần bảo đảm event không bị mất giữa commit dữ liệu và publish.

### 7.3. Dùng dữ liệu bootstrap hoặc cache có phiên bản

Một dịch vụ có thể cần dữ liệu cấu hình hoặc metadata do dịch vụ khác quản lý. Thay vì gọi dịch vụ đó đồng bộ trong startup, có thể:

- Phân phối cấu hình đã xác thực qua ConfigMap/Secret hoặc hệ thống cấu hình độc lập.
- Đóng gói dữ liệu bootstrap tối thiểu cùng artifact nếu dữ liệu có vòng đời phù hợp.
- Dùng cache local với phiên bản, thời hạn và chính sách refresh.
- Đồng bộ dữ liệu bất đồng bộ sau khi tiến trình đã khởi động.

Cần xác định cách xử lý dữ liệu cũ, thu hồi credential và cập nhật cấu hình. Cache không nên trở thành nguồn dữ liệu có thẩm quyền nếu ứng dụng cần tính nhất quán mạnh.

### 7.4. Dùng degraded mode cho dependency tùy chọn

Nếu A có thể phục vụ phần chức năng cốt lõi khi B tạm lỗi, hãy để A khởi động độc lập. Khi request cần B, A có thể:

- Trả thông báo tính năng tạm thời không khả dụng.
- Dùng cache gần nhất nếu nghiệp vụ cho phép.
- Ghi yêu cầu vào queue để xử lý sau.
- Trả kết quả một phần và chỉ vô hiệu hóa chức năng phụ thuộc B.

Degraded mode phải được thiết kế rõ ràng. Không trả dữ liệu cũ như dữ liệu mới nếu nghiệp vụ yêu cầu tính chính xác; cần công bố trạng thái và theo dõi thời gian suy giảm.

### 7.5. Tách startup dependency khỏi runtime dependency

Một dịch vụ có thể khởi động listener, nạp cấu hình và phục vụ health endpoint trước khi mọi dependency tùy chọn sẵn sàng. Các client kết nối dependency được khởi tạo lazy hoặc nền, có retry/backoff và circuit breaker.

Mẫu này không có nghĩa mọi request đều được chấp nhận. Readiness chỉ nên thành công khi dịch vụ có khả năng thực hiện hợp đồng phục vụ cốt lõi. Chức năng phụ thuộc thành phần chưa sẵn sàng có thể trả lỗi có kiểm soát hoặc được xếp hàng.

## 8. Xác định điểm sở hữu dữ liệu và tránh gọi ngược

Phụ thuộc vòng thường phản ánh ranh giới trách nhiệm chưa rõ. Ví dụ, Orders sở hữu trạng thái đơn hàng, Inventory sở hữu số lượng tồn kho, Pricing sở hữu chính sách giá. Nếu mỗi dịch vụ vừa sở hữu dữ liệu của mình vừa yêu cầu dịch vụ kia cung cấp dữ liệu để khởi tạo, hai bên dễ hình thành coupling hai chiều.

Một số nguyên tắc:

- Mỗi miền nghiệp vụ nên có một nguồn dữ liệu có thẩm quyền.
- Tránh để một dịch vụ truy cập trực tiếp database riêng của dịch vụ khác.
- Dùng API hoặc event contract rõ ràng cho trao đổi dữ liệu giữa miền.
- Tránh gọi ngược trong startup để dựng cấu hình hoặc trạng thái nội bộ.
- Nếu cần dữ liệu tham chiếu, cân nhắc projection/read model được cập nhật bất đồng bộ.
- Nếu giao dịch cần tính nhất quán xuyên dịch vụ, thiết kế saga hoặc workflow có trạng thái thay vì chuỗi gọi đồng bộ không có điểm phục hồi.

Không phải mọi quan hệ hai chiều đều cần xóa. Hai dịch vụ có thể gọi nhau trong request path nếu có timeout, giới hạn độ sâu, xử lý lỗi và không phụ thuộc lẫn nhau để startup. Tuy nhiên, vòng gọi đồng bộ A -> B -> A trong cùng một request có thể tạo recursion, deadlock hoặc tăng latency; cần kiểm tra cả đồ thị khởi động lẫn đồ thị gọi runtime.

## 9. Database migration và dịch vụ phụ thuộc schema

Một dạng dependency cycle xuất hiện khi ứng dụng cần schema mới để khởi động nhưng migration lại chạy bên trong ứng dụng đó hoặc cần endpoint của ứng dụng đang chờ schema.

Ví dụ không an toàn:

1. `orders-api` không Ready vì cột `status_v2` chưa tồn tại.
2. Migration Job gọi `orders-api` để kiểm tra hoặc thực hiện migration.
3. `orders-api` không phục vụ request vì schema chưa sẵn sàng.
4. Migration không thể chạy và API không thể Ready.

Nên chạy migration bằng Job hoặc pipeline độc lập có quyền truy cập database trực tiếp theo quy trình được kiểm soát, không cần gọi API đang chờ migration. Dùng chiến lược expand-and-contract:

1. Thêm schema mới theo cách code cũ vẫn tương thích.
2. Triển khai code có thể hoạt động với schema cũ và mới.
3. Backfill dữ liệu theo batch và quan sát kết quả.
4. Chuyển traffic hoặc bật feature flag.
5. Chỉ xóa schema cũ sau khi mọi phiên bản không còn sử dụng.

Migration cần có lock hoặc cơ chế chống chạy đồng thời nếu nhiều pipeline có thể kích hoạt cùng lúc. Job migration phải idempotent hoặc có checkpoint và cần timeout/rollback strategy phù hợp.

## 10. Ví dụ phân tích và phá vòng phụ thuộc

Giả sử hệ thống có ba dịch vụ:

- `identity-api` cấp token và tra cứu profile.
- `orders-api` cần token để khởi động consumer và kiểm tra profile.
- `identity-api` lại gọi `orders-api` để lấy danh sách đơn hàng khi dựng profile.

Nếu cả hai dịch vụ dùng readiness check gọi sang dịch vụ kia, startup bị khóa. Hãy phân tích:

1. Identity có cần dữ liệu Orders để xác thực người dùng không? Nếu không, loại bỏ lời gọi này khỏi startup/authentication path.
2. Nếu profile cần hiển thị đơn hàng, có thể truy vấn khi người dùng mở màn hình hoặc dùng read model được đồng bộ bất đồng bộ.
3. `orders-api` nên xác thực token dựa trên issuer/JWKS hoặc introspection endpoint độc lập, không cần gọi ngược một endpoint đang chờ Orders Ready.
4. Readiness của Identity kiểm tra kho user và key material thiết yếu; readiness của Orders kiểm tra cấu hình, database đơn hàng và listener.
5. Lỗi tra cứu đơn hàng trong Profile chỉ làm chức năng lịch sử đơn hàng degraded, không ngăn Identity cấp token.

Đồ thị sau khi refactor:

```mermaid
flowchart LR
    OA[Orders API] --> ODB[(Orders DB)]
    OA --> ID[Identity API]
    ID --> K[(Identity DB)]
    P[Profile read model] --> PDB[(Profile DB)]
```

Identity và Orders có thể khởi động độc lập sau khi database riêng của chúng sẵn sàng; Orders phụ thuộc Identity để xác minh token/JWKS nhưng Identity không gọi ngược Orders trong startup. Profile read model lưu projection riêng và nhận event bất đồng bộ từ luồng Orders, nên việc hiển thị đơn hàng không chặn luồng xác thực. Mũi tên trong sơ đồ này biểu diễn dependency; sơ đồ event ở phần trước biểu diễn luồng dữ liệu.

## 11. Thiết kế timeout, retry và circuit breaker cho dependency runtime

Ngay cả khi đã loại bỏ startup cycle, dịch vụ vẫn có thể gọi nhau khi xử lý request. Cần ngăn lỗi của dependency lan rộng:

- **Timeout:** đặt deadline cho mỗi lời gọi và truyền ngân sách thời gian còn lại qua các service hop.
- **Retry có giới hạn:** chỉ retry lỗi có thể hồi phục; không retry vô hạn hoặc retry các thao tác không idempotent.
- **Exponential backoff và jitter:** giảm đồng bộ các lần retry.
- **Circuit breaker:** tạm ngừng gọi dependency đang lỗi để bảo vệ cả caller và callee.
- **Bulkhead:** giới hạn thread, connection hoặc concurrency dành cho từng dependency.
- **Fallback:** dùng cache hoặc kết quả mặc định khi nghiệp vụ cho phép.
- **Concurrency limit:** ngăn một dịch vụ gửi nhiều request hơn khả năng xử lý của dịch vụ khác.

Timeout của một service hop phải nhỏ hơn deadline tổng của request. Ví dụ, nếu API gateway cho request tối đa 2 giây, `orders-api` không nên chờ `inventory-api` 5 giây rồi mới trả lỗi. Retry cũng phải tính vào ngân sách deadline; mỗi lần thử không thể dùng lại toàn bộ timeout ban đầu.

Circuit breaker không phải cơ chế chữa dependency cycle khi startup. Nó giúp xử lý lỗi runtime sau khi các dịch vụ đã có thể khởi động và nhận request.

## 12. Quan sát và chẩn đoán dependency cycle trên Kubernetes

Khi Pod Running nhưng NotReady hoặc init container chờ mãi, hãy xác định chính xác dependency nào đang bị chờ.

### 12.1. Kiểm tra Pod, probe và init container

```bash
# Xem trạng thái Pod và node
kubectl get pods -n production -o wide

# Xem lý do readiness/startup/liveness thất bại
kubectl describe pod <pod-name> -n production

# Xem log container ứng dụng
kubectl logs <pod-name> -n production -c app

# Xem log init container đang chờ
kubectl logs <pod-name> -n production -c wait-for-dependency

# Xem log lần chạy trước nếu container bị restart
kubectl logs <pod-name> -n production -c app --previous

# Xem trạng thái Deployment và ReplicaSet
kubectl get deployment,replicaset -n production
```

### 12.2. Kiểm tra Service và EndpointSlice

```bash
# Xem Service và selector
kubectl get services -n production
kubectl describe service orders-api -n production

# Xem endpoint được công bố cho Service
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=orders-api

# Xem Pod labels để đối chiếu selector
kubectl get pods -n production --show-labels

# Kiểm tra DNS từ một Pod chẩn đoán phù hợp
nslookup orders-api.production.svc.cluster.local
```

DNS phân giải thành công không chứng minh Service có endpoint Ready. Hãy đối chiếu selector, EndpointSlice, readiness condition và log của backend.

### 12.3. Lập bảng dependency từ log và cấu hình

Với từng dịch vụ, ghi lại:

| Dịch vụ | Dependency | Giai đoạn cần | Hard/soft | Hành vi khi lỗi |
| --- | --- | --- | --- | --- |
| orders-api | orders-db | Startup + runtime | Hard | Không Ready nếu không thể truy cập DB |
| orders-api | inventory-api | Runtime | Có thể soft | Trả trạng thái tồn kho tạm thời không khả dụng |
| inventory-api | inventory-db | Startup + runtime | Hard | Không Ready nếu không thể truy cập DB |
| inventory-api | orders-api | Không cần cho startup | Soft/event-driven | Nhận event bất đồng bộ |

Sau đó vẽ graph và tìm SCC. Với graph nhỏ có thể kiểm tra bằng mắt; với hệ thống lớn, dùng công cụ phân tích dependency từ service catalog, distributed tracing hoặc cấu hình runtime. Cần bao gồm dependency ẩn như IdP, DNS, broker, secret manager, migration và webhook.

## 13. Quy trình xử lý khi phát hiện vòng phụ thuộc

1. **Xác định điểm bị chặn:** Pod chưa tạo container chính, container chạy nhưng NotReady hay request runtime bị timeout?
2. **Tìm điều kiện chờ:** init container, startup probe, readiness endpoint, script entrypoint hoặc logic ứng dụng đang gọi dịch vụ nào?
3. **Lập đồ thị:** ghi cạnh theo đúng giai đoạn startup/readiness/runtime; không gộp tất cả dependency thành một loại.
4. **Tìm chu trình:** lần theo cạnh cho tới khi quay lại node ban đầu; xác định các thành phần trong SCC.
5. **Xác định dependency thực sự bắt buộc:** bỏ các cạnh chỉ phục vụ tính năng tùy chọn hoặc chẩn đoán.
6. **Chọn cách phá vòng:** tách capability, chuyển event, dùng bootstrap data, lazy initialization hoặc degraded mode.
7. **Sửa health contract:** readiness kiểm tra chức năng cốt lõi; liveness không phụ thuộc dịch vụ từ xa.
8. **Thêm timeout và log:** mọi bước chờ phải có thời hạn, trạng thái và thông tin dependency rõ ràng.
9. **Triển khai theo giai đoạn:** bảo đảm phiên bản cũ và mới tương thích; dùng migration riêng nếu cần.
10. **Kiểm thử cold start:** khởi động toàn bộ nhóm dịch vụ từ trạng thái không có Pod Ready và xác nhận không cần thao tác thủ công theo thứ tự đặc biệt.

## 14. Kiểm thử khả năng khởi động độc lập

Một hệ thống không có startup cycle vẫn có thể có lỗi phụ thuộc tiềm ẩn. Nên kiểm thử các tình huống:

- Triển khai lại toàn bộ namespace hoặc môi trường thử nghiệm từ trạng thái sạch.
- Khởi động các Deployment đồng thời để không vô tình dựa vào thứ tự manifest.
- Tạm dừng một dependency tùy chọn và xác nhận dịch vụ vẫn khởi động ở degraded mode.
- Tạm dừng dependency bắt buộc và xác nhận readiness thể hiện đúng trạng thái, không tạo restart loop.
- Khôi phục dependency và xác nhận dịch vụ tự hồi phục mà không cần xóa Pod thủ công.
- Làm chậm DNS, broker hoặc API ngoài trong môi trường thử nghiệm để quan sát timeout/retry.
- Kiểm tra migration Job độc lập với Deployment ứng dụng.
- Kiểm tra một lần rolling update khi phiên bản cũ và mới chạy đồng thời.

Một tiêu chí tốt là mỗi dịch vụ có thể khởi động mà không cần dịch vụ gọi ngược nó phải Ready trước, trừ khi có một bootstrap coordinator độc lập điều phối rõ ràng.

## 15. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| A và B đều chờ nhau trong readiness | Không Service nào có endpoint Ready | Loại bỏ hard dependency vòng; readiness tập trung vào khả năng cốt lõi |
| Init container chờ Service phụ thuộc chính Pod hiện tại | Container ứng dụng không bao giờ được tạo | Chỉ chờ prerequisite độc lập; đặt timeout và log |
| Liveness gọi API từ xa | Dependency chậm làm caller restart liên tục | Liveness kiểm tra tiến trình cục bộ; dùng timeout/circuit breaker cho remote call |
| Mọi dependency đều được xem là bắt buộc | Một chức năng phụ làm toàn dịch vụ NotReady | Phân biệt hard/soft dependency và hỗ trợ degraded mode |
| Dùng `publishNotReadyAddresses` để che vòng chờ | Client nhận endpoint chưa sẵn sàng và lỗi khó đoán | Chỉ dùng cho peer discovery có thiết kế rõ; không thay thế refactor dependency |
| Pipeline triển khai theo thứ tự nhưng graph vẫn có cycle | Deploy tuần tự vẫn bị deadlock | Phá chu trình kiến trúc trước khi thêm orchestration |
| Migration chạy trong ứng dụng nhưng ứng dụng chờ schema | Migration và API cùng bị khóa | Dùng Job/pipeline độc lập và expand-and-contract |
| Retry vô hạn khi dependency lỗi | Retry storm và cạn tài nguyên | Timeout, backoff, jitter, giới hạn retry và circuit breaker |
| Dùng cache mà không có freshness policy | Dữ liệu cũ bị coi là chính xác | Đặt TTL, version, fallback semantics và metric staleness |
| Không kiểm thử cold start | Chu trình chỉ lộ ra sau khi toàn cluster restart | Diễn tập startup từ trạng thái sạch và dependency outage |

## 16. Câu hỏi tự kiểm tra

1. Dependency graph là gì và cạnh `A -> B` biểu thị điều gì?
2. Khi nào một dependency runtime trở thành startup dependency nguy hiểm?
3. Vì sao hai readiness probe gọi lẫn nhau có thể làm cả hai Service không có endpoint Ready?
4. Kubernetes có bảo đảm thứ tự khởi động giữa hai Deployment không?
5. Init container chờ một Service có thể tạo ra deadlock trong trường hợp nào?
6. Readiness, liveness và startup probe trả lời các câu hỏi khác nhau ra sao?
7. Vì sao liveness không nên phụ thuộc vào một API từ xa?
8. Tách capability dùng chung thành dịch vụ thứ ba giúp phá chu trình như thế nào?
9. Event-driven communication giảm coupling thời gian chạy ra sao và cần xử lý rủi ro gì?
10. Vì sao migration nên chạy độc lập với API đang chờ schema?
11. `publishNotReadyAddresses` phù hợp với tình huống nào và vì sao không phải cách sửa cycle tổng quát?
12. Cần kiểm thử gì để chứng minh các dịch vụ có thể cold-start độc lập?

Phụ thuộc vòng làm các dịch vụ không thể sẵn sàng khi chúng phải chờ nhau trong startup hoặc readiness. Kubernetes quản lý Pod và endpoint theo trạng thái khai báo, nhưng không tự phá được chu trình kiến trúc giữa các ứng dụng. Hãy lập dependency graph theo từng giai đoạn, phân biệt dependency bắt buộc và tùy chọn, sau đó loại bỏ hard startup cycle bằng capability độc lập, trao đổi bất đồng bộ, bootstrap data hoặc degraded mode. Readiness, timeout và retry cần phản ánh đúng hợp đồng phục vụ để một lỗi dependency không khóa toàn bộ hệ thống.
