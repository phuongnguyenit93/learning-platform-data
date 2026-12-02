# Phân biệt chuyển lưu lượng nhanh với khả năng chuyển đổi nguyên tử thực tế

## 1. Bài toán cutover trong Blue-Green

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Với Blue-Green, nhóm vận hành chuẩn bị một môi trường mới bên cạnh môi trường hiện tại, kiểm tra môi trường mới rồi chuyển lưu lượng sang đó. Thao tác đổi tuyến có thể chỉ là một lần cập nhật cấu hình, nhưng điều đó không có nghĩa mọi client, proxy và kết nối trong hệ thống đều chuyển sang phiên bản mới tại cùng một thời điểm.

Bài học tập trung vào sự khác nhau giữa:

- **Chuyển lưu lượng nhanh (fast cutover):** thao tác điều khiển tuyến được thực hiện nhanh, chẳng hạn thay selector của Service hoặc đổi backend của load balancer.
- **Chuyển đổi nguyên tử (atomic cutover):** toàn bộ hệ thống quan sát một ranh giới chuyển đổi nhất quán; không có client hoặc thành phần nào tiếp tục sử dụng tuyến cũ ngoài phạm vi đã cho phép, không có khoảng trống phục vụ ngoài ngân sách và các trạng thái liên quan đáp ứng cùng một quy tắc.
- **Hội tụ sau chuyển tuyến (convergence):** các thành phần phân tán nhận và áp dụng cấu hình mới theo thời gian; trong lúc đó có thể tồn tại trạng thái cũ, mới hoặc kết nối đang tiếp tục dùng backend cũ.

Một lệnh cập nhật có thể hoàn tất trong vài mili giây ở control plane, trong khi data plane cần thêm thời gian để hội tụ. Các kết nối đã mở, cache DNS, session affinity, hàng đợi và database cũng có vòng đời riêng. Vì vậy, cần đo cutover theo hành vi request thực tế và xác định rõ mức nhất quán mà dịch vụ yêu cầu.

Sau bài học, người học có thể:

1. Phân biệt cập nhật cấu hình tuyến với việc mọi request thực sự đi tới phiên bản mới.
2. Giải thích vì sao Service, Ingress, Gateway, load balancer và DNS có độ trễ hội tụ khác nhau.
3. Nhận diện ảnh hưởng của kết nối dài, keep-alive, session, cache và request đang xử lý.
4. Thiết kế bước chuẩn bị, cutover, drain, xác nhận và rollback Blue-Green.
5. Đo khoảng thời gian hai phiên bản cùng nhận request qua một địa chỉ dịch vụ.
6. Đánh giá tính tương thích dữ liệu và xác định khi nào cần một cutover có quiesce hoặc ranh giới đồng bộ mạnh hơn.

## 2. Mô hình Blue-Green và điểm chuyển lưu lượng

Blue-Green duy trì hai nhóm phiên bản có thể được triển khai độc lập:

- **Blue:** phiên bản đang phục vụ người dùng.
- **Green:** phiên bản mới được dựng và kiểm thử trước khi nhận lưu lượng chính.

Một địa chỉ truy cập ổn định như Service hoặc hostname của load balancer là điểm vào của người dùng. Trước cutover, điểm vào chọn blue. Sau cutover, nó chọn green. Blue thường được giữ lại trong một khoảng thời gian để có thể chuyển tuyến ngược khi phát hiện lỗi.

~~~mermaid
flowchart LR
    C["Client"] --> E["Stable endpoint"]
    E -->|Trước cutover| B["Blue v1"]
    E -.->|Chuẩn bị / kiểm thử riêng| G["Green v2"]
    G --> D[("Database / shared dependencies")]
    B --> D
    E -->|Sau cutover| G
    B -.->|Giữ lại trong cửa sổ rollback| R["Blue sẵn sàng để chuyển tuyến ngược"]
~~~

Mô hình này tách hai việc: chuẩn bị phiên bản mới và cho phiên bản mới nhận request production. Green có thể được deploy, chạy health check và smoke test qua một đường preview riêng trong khi người dùng vẫn truy cập blue.

### 2.1. Ví dụ trên Kubernetes

Hai Deployment độc lập dùng chung nhãn ứng dụng nhưng có nhãn track khác nhau:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-blue
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
      track: blue
  template:
    metadata:
      labels:
        app: catalog
        track: blue
        app.kubernetes.io/version: "1.4.2"
    spec:
      containers:
        - name: app
          image: registry.example.com/catalog@sha256:BLUE_DIGEST
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-green
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
      track: green
  template:
    metadata:
      labels:
        app: catalog
        track: green
        app.kubernetes.io/version: "1.5.0"
    spec:
      containers:
        - name: app
          image: registry.example.com/catalog@sha256:GREEN_DIGEST
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
~~~

Thay `BLUE_DIGEST` và `GREEN_DIGEST` bằng digest đầy đủ đã được build và kiểm thử. Các Deployment dùng selector riêng để không nhận nhầm Pod của nhóm còn lại.

Service production có thể chọn blue trước cutover:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
spec:
  selector:
    app: catalog
    track: blue
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Có thể tạo thêm Service preview chỉ chọn green để smoke test nội bộ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-green-preview
spec:
  selector:
    app: catalog
    track: green
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Trước cutover, chờ green Available, kiểm tra Pod Ready, kiểm thử qua Service preview và xác minh các dependency. Ví dụ:

~~~bash
kubectl wait --for=condition=Available deployment/catalog-green --timeout=5m
kubectl get pods -l app=catalog,track=green
kubectl get endpointslices -l kubernetes.io/service-name=catalog-green-preview
~~~

Chỉ sau khi các cổng kiểm tra đạt yêu cầu mới cập nhật selector Service production.

### 2.2. Thao tác cutover bằng Service selector

Có thể thay selector bằng một lần cập nhật Service:

~~~bash
kubectl patch service catalog --type=merge \
  -p '{"spec":{"selector":{"app":"catalog","track":"green"}}}'
~~~

Sau đó quan sát EndpointSlice và gửi request qua địa chỉ production:

~~~bash
kubectl get endpointslices \
  -l kubernetes.io/service-name=catalog -w
kubectl get service catalog -o yaml
~~~

Rollback selector về blue nếu phát hiện vấn đề và blue vẫn tương thích với trạng thái dữ liệu hiện tại:

~~~bash
kubectl patch service catalog --type=merge \
  -p '{"spec":{"selector":{"app":"catalog","track":"blue"}}}'
~~~

Lệnh patch chỉ cập nhật một đối tượng Service trong Kubernetes API. Đây là một thao tác cấu hình nhanh ở control plane. Controller tạo hoặc cập nhật EndpointSlice sau đó; các node và proxy cập nhật quy tắc chuyển tiếp theo cơ chế riêng. Vì vậy, không thể suy ra rằng mọi request trên mọi node đã chuyển sang green ngay khi lệnh patch trả về thành công.

## 3. Ba lớp khác nhau của một lần chuyển tuyến

Để đánh giá cutover, cần phân biệt ít nhất ba lớp:

| Lớp | Việc xảy ra | Điều có thể quan sát |
|---|---|---|
| Control plane | API nhận bản cập nhật selector hoặc route config | Lệnh patch thành công, resourceVersion mới, cấu hình mong muốn |
| Reconciliation / distribution | Controller cập nhật EndpointSlice hoặc cấu hình backend; các thành phần phân phối cấu hình tới proxy | EndpointSlice, trạng thái controller, ACK hoặc trạng thái đồng bộ của gateway |
| Data plane | Proxy, node, load balancer và kết nối thực tế chuyển request tới backend | Request version header, access log, trace, response và lỗi thực tế |

Một thay đổi ở control plane không đồng nghĩa data plane đã đồng loạt áp dụng. Một số node có thể nhận cấu hình mới trước node khác. Một số proxy có thể đang xử lý kết nối được thiết lập trước cutover. Một client có thể giữ địa chỉ IP hoặc kết nối cũ trong khi client khác đã đi tới green.

### 3.1. Service selector và EndpointSlice

Khi selector của Service thay đổi từ `track: blue` sang `track: green`, Kubernetes cần cập nhật danh sách endpoint phù hợp. EndpointSlice là tài nguyên API mô tả các endpoint của Service. Việc điều khiển và phân phối thay đổi diễn ra bất đồng bộ.

Các node trong cluster cập nhật quy tắc chuyển tiếp qua kube-proxy hoặc cơ chế data plane tương đương. Thời gian cập nhật có thể khác nhau theo tải control plane, kích thước cluster, network plugin và cách triển khai proxy.

Trong giai đoạn hội tụ, cần kiểm tra:

- Service selector hiện tại.
- EndpointSlice đã chứa endpoint green và trạng thái `ready` phù hợp hay chưa.
- Endpoint blue đã bị loại khỏi danh sách endpoint mới hay chưa.
- Request từ nhiều vị trí trong cluster thực sự tới phiên bản nào.
- Có lỗi 503, timeout hoặc connection reset trong thời gian cập nhật hay không.

Ngay cả khi EndpointSlice đã phản ánh green, kết nối được thiết lập trước đó có thể tiếp tục tới blue. Vì vậy, endpoint state và request logs là hai loại bằng chứng khác nhau.

### 3.2. Ingress, Gateway và load balancer

Nếu điểm vào là Ingress controller, Gateway API hoặc load balancer bên ngoài, quá trình chuyển tuyến phụ thuộc cách từng sản phẩm nhận và áp dụng cấu hình.

Một controller có thể quan sát thay đổi từ API, render cấu hình mới, kiểm tra cấu hình, rồi phân phối tới nhiều proxy instance. Một số proxy có thể reload trước những proxy còn lại. Load balancer cloud có thể cần thời gian cập nhật target, health status hoặc listener rule.

Hãy kiểm tra trạng thái thực tế theo nền tảng đang dùng:

- Route hoặc backend reference đang trỏ tới green chưa?
- Các proxy instance đã xác nhận cấu hình mới chưa?
- Backend green đã qua health check ở chính load balancer chưa?
- Có instance nào vẫn gửi request mới tới blue sau thời điểm dự kiến không?
- Có connection draining hoặc deregistration delay đang giữ backend blue không?

Không có một giá trị thời gian hội tụ chung cho mọi controller và nhà cung cấp cloud. Cần đo trên hệ thống thực tế và đặt ngưỡng timeout cho runbook.

### 3.3. DNS không phải công tắc tức thời

Một cách Blue-Green khác là thay DNS record để hostname chuyển từ địa chỉ blue sang green. Cách này dễ hiểu nhưng không bảo đảm cutover nhanh hoặc đồng nhất:

- Resolver và client có thể cache kết quả theo TTL hoặc chính sách riêng.
- Một số client không tuân thủ TTL như mong đợi.
- Connection pool và kết nối TCP/TLS đang mở tiếp tục dùng địa chỉ cũ.
- Có thể tồn tại nhiều resolver trả lời khác nhau trong giai đoạn cập nhật.
- Health check của địa chỉ mới không tự chứng minh tất cả client đã dùng địa chỉ đó.

DNS phù hợp khi nhóm chấp nhận thời gian chuyển đổi theo TTL và có kế hoạch giữ blue trong thời gian dài hơn cửa sổ cache. Nếu cần điều khiển cutover ở cấp request, routing tại gateway hoặc load balancer thường dễ quan sát và kiểm soát hơn.

## 4. Vì sao kết nối đang mở làm cutover không nguyên tử?

Việc chọn backend thường xảy ra khi tạo kết nối hoặc khi proxy quyết định upstream cho request. Sau khi kết nối được thiết lập, nó có thể tiếp tục tồn tại dù cấu hình tuyến mới đã được áp dụng.

Các trường hợp cần tính tới:

| Loại kết nối | Hành vi có thể gặp |
|---|---|
| HTTP keep-alive | Nhiều request tuần tự có thể dùng lại kết nối đã mở tới backend blue |
| HTTP/2 | Nhiều stream có thể tiếp tục chạy trên cùng kết nối TCP tới proxy/backend cũ |
| WebSocket | Kết nối hai chiều có thể sống lâu sau cutover |
| gRPC streaming | Stream đang mở tiếp tục dùng backend đã chọn cho tới khi đóng hoặc timeout |
| TCP database/session | Pool kết nối của ứng dụng hoặc proxy có thể tiếp tục gắn với địa chỉ cũ |
| Background job | Worker cũ có thể tiếp tục xử lý công việc đã nhận trước khi đổi tuyến |

Do đó, sau khi request mới bắt đầu tới green, vẫn có thể thấy response cuối cùng từ blue. Điều này không nhất thiết là lỗi; có thể là request cũ đang hoàn tất. Tuy nhiên, nếu blue và green không tương thích với cùng dữ liệu hoặc cùng hợp đồng API, giai đoạn này có thể tạo lỗi khó tái hiện.

### 4.1. Drain kết nối blue

Một quy trình drain có kiểm soát thường gồm:

1. Ngừng phân phối request mới tới blue.
2. Đánh dấu backend blue là draining hoặc giảm khả năng nhận kết nối mới theo tính năng của proxy/load balancer.
3. Cho request đang xử lý hoàn tất trong thời hạn đã đặt.
4. Theo dõi số kết nối, request đang chạy và thời gian hoàn tất.
5. Sau timeout, xử lý kết nối còn lại theo chính sách đã công bố.
6. Chỉ giảm replica hoặc dừng blue khi đã xác nhận không còn công việc quan trọng.

Không nên xóa Deployment blue ngay sau khi patch selector. Việc xóa quá sớm có thể ngắt WebSocket, gRPC stream, request dài hoặc công việc đang xử lý.

`terminationGracePeriodSeconds`, `preStop` và graceful shutdown có thể hỗ trợ drain Pod, nhưng chúng không tự thay thế tính năng connection draining của gateway/load balancer. Cần kiểm tra thứ tự và timeout giữa các lớp để Pod không bị kết thúc trước khi proxy hoàn tất drain.

## 5. Session, cookie và trạng thái người dùng

Ngay cả khi request mới đã được định tuyến tới green, người dùng có thể còn session gắn với blue.

Một số ứng dụng lưu session trong bộ nhớ Pod. Khi client chuyển sang green, session không tồn tại ở đó và người dùng có thể bị đăng xuất hoặc mất trạng thái. Sticky session hoặc cookie affinity cũng có thể tiếp tục giữ người dùng ở blue.

Để giảm rủi ro:

- Lưu session ở một kho dùng chung, có khả năng phục vụ cả hai phiên bản.
- Duy trì tương thích định dạng session trong suốt cửa sổ Blue-Green.
- Đảm bảo cookie, token và cơ chế xác thực được cả hai phiên bản hiểu.
- Nếu dùng affinity, xác định rõ affinity có thể giữ client ở blue bao lâu và khi nào hết hạn.
- Kiểm thử chuyển tiếp một session đang hoạt động qua điểm vào production.
- Với kết nối dài, quy định thời gian drain và cách client reconnect.

Nếu không thể chia sẻ session, có thể cần chấp nhận người dùng tạo session mới, duy trì blue lâu hơn hoặc thiết kế một giai đoạn chuyển đổi session riêng. Đừng đánh giá thành công cutover chỉ từ HTTP 200 của health endpoint.

## 6. Dữ liệu dùng chung và tính nhất quán nghiệp vụ

Blue và green thường truy cập cùng database, cache, object storage hoặc message broker. Trong quá trình cutover, hai phiên bản có thể cùng đọc/ghi dữ liệu do request đang mở, background worker hoặc kết nối cũ.

Một thao tác đổi tuyến không phải transaction bao trùm các hệ thống dữ liệu. Nó không tự khóa mọi writer, không đảo ngược giao dịch đã commit và không bảo đảm migration tương thích với phiên bản cũ.

### 6.1. Schema tương thích trong cửa sổ chuyển đổi

Với thay đổi database, dùng quy trình expand–migrate–contract:

1. **Expand:** thêm cột, bảng hoặc cấu trúc mới theo cách blue vẫn có thể hoạt động.
2. **Migrate:** backfill dữ liệu và phát hành code có khả năng đọc/ghi tương thích.
3. **Cutover:** chuyển lưu lượng sang green sau khi xác nhận dữ liệu đã đạt điều kiện.
4. **Contract:** xóa cấu trúc cũ sau khi blue không còn nằm trong cửa sổ rollback và mọi consumer đã chuyển xong.

Ví dụ, nếu green cần trường `preferred_currency`, hãy thêm trường theo cách nullable hoặc có giá trị mặc định phù hợp trước. Blue vẫn phải hoạt động khi trường này tồn tại. Nếu green ghi dữ liệu theo định dạng mà blue không hiểu, rollback sang blue có thể gây lỗi dù việc đổi selector thành công.

### 6.2. Background worker và side effect

Nếu blue và green đều chạy worker, scheduler hoặc consumer hàng đợi, hai nhóm có thể cùng thực hiện một tác vụ hoặc cùng phát side effect. Cần quyết định rõ worker nào hoạt động trong từng giai đoạn.

Một số cách kiểm soát:

- Tách Deployment worker khỏi Deployment web để bật/tắt theo kế hoạch.
- Dùng leader election hoặc distributed lock có fencing token khi chỉ một nhóm được quyền thực hiện tác vụ.
- Thiết kế consumer idempotent để xử lý lặp không gây hỏng dữ liệu.
- Gắn version hoặc release ID vào message và log.
- Dừng nhận message mới ở nhóm cũ, chờ xử lý hết message đang giữ trước khi tắt.

Nếu chỉ đổi Service selector của web mà quên worker, Blue-Green có thể chuyển giao diện người dùng sang green nhưng blue vẫn tiếp tục thay đổi dữ liệu nền.

## 7. Các mức độ cutover và điều kiện gọi là nguyên tử

Từ "atomic" cần được định nghĩa theo phạm vi. Một thay đổi có thể nguyên tử ở một lớp nhưng không nguyên tử trên toàn hệ thống.

| Mức | Ý nghĩa | Ví dụ | Giới hạn |
|---|---|---|---|
| API object atomicity | Một bản cập nhật đối tượng được lưu như một phiên bản cấu hình mới | Thay selector của Service bằng một API patch | Controller và data plane chưa chắc đã áp dụng cùng lúc |
| Controller convergence | Controller đã quan sát và xử lý cấu hình mới | EndpointSlice phản ánh nhóm green | Các proxy/node có thể chưa đồng bộ |
| Per-proxy cutover | Một proxy instance bắt đầu dùng route mới | Một gateway instance gửi request mới tới green | Proxy instance khác có thể vẫn dùng route cũ |
| Request-level decision | Mỗi request mới được quyết định theo một cấu hình hoặc generation rõ ràng | Gateway chọn backend theo route generation | Request đang chạy có thể hoàn tất ở backend cũ |
| Global quiescent cutover | Không còn request hoặc writer cũ; mọi đường vào được kiểm soát trước khi mở phiên bản mới | Tạm dừng nhận request, drain, xác nhận barrier rồi mở green | Có thể cần một khoảng dừng phục vụ và phối hợp nhiều hệ thống |

Trong hầu hết môi trường Kubernetes/cloud phân tán, thao tác Blue-Green thông thường đạt được một **cutover nhanh với hội tụ cuối cùng**, không phải một thời điểm nguyên tử toàn cục. Một điểm vào duy nhất có thể giúp định nghĩa ranh giới cho request mới tốt hơn, nhưng vẫn cần xử lý kết nối cũ và trạng thái dữ liệu.

### 7.1. Khi nào cần ranh giới mạnh hơn?

Nếu nghiệp vụ yêu cầu không có request nào được xử lý bởi hai phiên bản sau một mốc cụ thể, nhóm có thể cần một quy trình quiesce:

1. Tạm dừng nhận request hoặc đưa hệ thống vào chế độ bảo trì có kiểm soát.
2. Ngừng cấp công việc mới cho worker blue.
3. Chờ request, transaction và message đang xử lý hoàn tất.
4. Xác nhận không còn writer cũ và dữ liệu đã ở trạng thái nhất quán.
5. Cập nhật tuyến sang green và xác nhận các gateway/proxy đã áp dụng.
6. Mở lại request và worker.
7. Kiểm tra request thực tế và chỉ số nghiệp vụ.

Quy trình này tạo một ranh giới vận hành dễ chứng minh hơn, nhưng có thể có downtime. Nếu yêu cầu là zero downtime tuyệt đối đồng thời không có bất kỳ request nào đi qua hai phiên bản trong cùng khoảng chuyển đổi, các yêu cầu có thể xung đột; cần làm rõ phạm vi atomicity và mức gián đoạn có thể chấp nhận.

## 8. Fast cutover không đồng nghĩa với rollback tức thời

Nếu green lỗi sau cutover, thao tác đổi selector hoặc backend về blue có thể nhanh. Nhưng rollback vẫn trải qua quá trình hội tụ tương tự:

- Control plane nhận cấu hình quay về blue.
- Controller và proxy phân phối route cũ.
- Kết nối đang mở có thể tiếp tục ở green.
- Request mới có thể tạm thời đi tới blue hoặc green tùy thời điểm hội tụ.
- Blue phải còn khỏe và tương thích với dữ liệu do green đã ghi.
- Gateway, session và worker cần được kiểm tra sau khi chuyển ngược.

Vì vậy, giữ blue ở trạng thái sẵn sàng là điều kiện cần, nhưng chưa đủ. Phải xác minh blue có thể hoạt động với schema, message và dữ liệu hiện tại. Nếu green đã thực hiện thay đổi phá tương thích, chuyển tuyến về blue có thể làm sự cố nghiêm trọng hơn.

### 8.1. Runbook rollback

| Bước | Hành động | Điều kiện xác nhận |
|---|---|---|
| 1 | Dừng tăng hoặc tiếp tục mở rộng green; ghi nhận lỗi và release ID | Đã xác định phiên bản, phạm vi và tín hiệu lỗi |
| 2 | Kiểm tra blue còn Ready và đủ capacity | Blue qua health check và smoke test |
| 3 | Kiểm tra database/schema/session và side effect | Blue tương thích với dữ liệu hiện tại |
| 4 | Đổi route về blue | Control plane đã nhận cấu hình |
| 5 | Quan sát EndpointSlice/proxy và request | Request mới tới blue, lỗi giảm |
| 6 | Drain kết nối green | Không còn request quan trọng ở green hoặc đã xử lý theo chính sách |
| 7 | Xác nhận dịch vụ phục hồi | SLO, error rate, latency và chỉ số nghiệp vụ ổn định |

Không xóa green ngay khi rollback selector hoàn tất. Giữ lại log, metric, trace và môi trường để điều tra. Chỉ thu hồi tài nguyên sau khi đã hết cửa sổ quan sát và có quyết định vận hành.

## 9. Đo độ nhanh và độ nhất quán của cutover

Một phép đo chỉ ghi thời gian lệnh patch chạy là chưa đủ. Cần theo dõi đồng thời control plane, endpoint và request qua đường truy cập thực tế.

### 9.1. Các mốc nên ghi

| Mốc | Ý nghĩa |
|---|---|
| `T_patch_start` | Bắt đầu gửi yêu cầu thay tuyến |
| `T_api_accepted` | API xác nhận cập nhật cấu hình |
| `T_endpoint_green` | EndpointSlice bắt đầu phản ánh endpoint green |
| `T_first_green_request` | Client production đầu tiên nhận response từ green |
| `T_last_new_blue_request` | Request mới cuối cùng được định tuyến tới blue |
| `T_last_blue_inflight_done` | Request/kết nối quan trọng cuối cùng trên blue hoàn tất |
| `T_all_edges_green` | Các điểm vào/proxy được theo dõi đều áp dụng route green |
| `T_stable` | Error rate, latency và chỉ số nghiệp vụ đạt ngưỡng ổn định |

Các mốc có thể không theo đúng thứ tự tuyệt đối ở mọi nền tảng. Ví dụ, một request đang giữ kết nối tới blue có thể hoàn tất sau khi gateway đã chuyển request mới sang green.

### 9.2. Các chỉ số cần tính

~~~text
Control-plane update time = T_api_accepted - T_patch_start

First-green latency = T_first_green_request - T_patch_start

Mixed-routing window = T_last_new_blue_request - T_first_green_request

Blue drain time = T_last_blue_inflight_done - T_last_new_blue_request

Service recovery time = T_stable - T_patch_start
~~~

Nếu `T_last_new_blue_request` xảy ra trước `T_first_green_request`, có thể có khoảng trống định tuyến; cần kiểm tra request thất bại giữa hai mốc. Nếu hai mốc chồng lấn, có khoảng thời gian request mới được phục vụ bởi cả blue và green. Hãy dùng version header, log hoặc trace để phân biệt backend.

**Downtime** và **mixed-routing window** là hai chỉ số khác nhau. Nếu cả blue và green đều khỏe, mixed-routing có thể không tạo downtime, nhưng vẫn có thể gây lỗi nếu hai phiên bản không tương thích. Ngược lại, cutover có mixed-routing bằng 0 vẫn có thể có downtime nếu điểm vào không có backend trong một khoảng thời gian.

### 9.3. Ví dụ kết quả đo

Giả sử phép đo ở staging ghi được:

| Mốc | Thời điểm tương đối |
|---|---:|
| Patch bắt đầu | 0 ms |
| API chấp nhận | 35 ms |
| EndpointSlice phản ánh green | 180 ms |
| Request đầu tiên tới green | 240 ms |
| Request mới cuối cùng tới blue | 1.850 ms |
| Kết nối blue cuối cùng hoàn tất | 4.600 ms |
| Các edge được theo dõi đều dùng green | 2.100 ms |
| Chỉ số dịch vụ ổn định | 8.000 ms |

Kết quả:

~~~text
Control-plane update time = 35 ms
First-green latency = 240 ms
Mixed-routing window = 1,850 - 240 = 1,610 ms
Blue drain time = 4,600 - 1,850 = 2,750 ms
Service recovery time = 8,000 ms
~~~

Ví dụ cho thấy thao tác API chỉ mất 35 ms, nhưng request mới còn có thể tới blue trong hơn một giây và kết nối blue còn hoạt động thêm vài giây. Đây là lý do cần giữ blue đủ lâu để drain và không lấy thời gian patch làm thời gian cutover hoàn chỉnh.

## 10. Checklist trước, trong và sau cutover

### Trước cutover

- [ ] Green dùng đúng image digest và cấu hình đã được phê duyệt.
- [ ] Green có đủ replica và capacity cho lưu lượng dự kiến.
- [ ] Readiness, startup và health check đạt.
- [ ] Smoke test qua đường preview thành công.
- [ ] Service/Gateway production vẫn đang trỏ tới blue.
- [ ] Có metric/log/trace phân biệt release blue và green.
- [ ] Database, cache, session và message contract tương thích hai phiên bản.
- [ ] Worker và scheduler đã có kế hoạch bật/tắt hoặc fencing.
- [ ] Có tiêu chí dừng, timeout hội tụ và runbook rollback.
- [ ] Blue được giữ đủ capacity trong cửa sổ rollback.

### Trong cutover

- [ ] Ghi timestamp khi bắt đầu và khi API nhận cấu hình mới.
- [ ] Theo dõi EndpointSlice hoặc backend health.
- [ ] Gửi synthetic request qua hostname production.
- [ ] Kiểm tra response version để biết request đang tới blue hay green.
- [ ] Theo dõi 5xx, timeout, reset, p95/p99 latency và saturation.
- [ ] Không xóa blue khi còn request hoặc kết nối quan trọng.
- [ ] Nếu có ngưỡng lỗi, dừng quy trình và kích hoạt runbook.

### Sau cutover

- [ ] Các điểm vào đã áp dụng route green theo tiêu chí quan sát.
- [ ] Request mới ổn định và không còn request mới ngoài dự kiến tới blue.
- [ ] Kết nối blue đã drain hoặc được xử lý theo chính sách.
- [ ] Session, background worker và message không bị bỏ sót hoặc xử lý trùng.
- [ ] Chỉ số nghiệp vụ và dữ liệu được kiểm tra.
- [ ] Blue còn sẵn sàng trong toàn bộ cửa sổ rollback đã định.
- [ ] Release ID, digest, thời gian cutover và quyết định được ghi vào release record.

## 11. Bài thực hành: quan sát một cutover không đồng thời tuyệt đối

### Mục tiêu

Dựng hai Deployment catalog-blue và catalog-green trong namespace thử nghiệm. Dùng một Service production chọn blue, một Service preview chọn green và một client gửi request liên tục qua địa chỉ production. Mục tiêu là đo khoảng thời gian chuyển tuyến, nhận diện request đi tới mỗi phiên bản và xác minh drain/rollback.

### Nhiệm vụ

1. Triển khai blue và green bằng hai image digest khác nhau; response của ứng dụng phải trả về trường version hoặc header X-Release.
2. Xác nhận cả hai nhóm Pod Ready và đủ capacity.
3. Kiểm thử green qua Service preview; xác nhận health check và dependency.
4. Bắt đầu gửi request liên tục qua Service production và ghi timestamp, status, latency, version.
5. Patch selector của Service production từ blue sang green.
6. Ghi T_api_accepted, thời điểm EndpointSlice thay đổi, request green đầu tiên và request blue cuối cùng.
7. Duy trì kết nối HTTP keep-alive hoặc WebSocket thử nghiệm để quan sát hành vi kết nối đang mở.
8. Theo dõi đến khi blue drain xong; so sánh thời gian với thời điểm request mới cuối cùng tới blue.
9. Giả lập green lỗi bằng một phiên bản demo có health check hoặc endpoint nghiệp vụ không đạt; kích hoạt rollback về blue.
10. Xác minh blue tiếp tục đọc/ghi dữ liệu hiện tại, request thành công và chỉ số dịch vụ ổn định.

### Bảng kết quả

| Chỉ số | Giá trị đo | Nhận xét |
|---|---:|---|
| Thời gian cập nhật API |  |  |
| Độ trễ tới request green đầu tiên |  |  |
| Thời điểm request mới cuối cùng tới blue |  |  |
| Mixed-routing window |  |  |
| Thời gian drain kết nối blue |  |  |
| Thời điểm tất cả edge được xác nhận dùng green |  |  |
| Thời gian dịch vụ ổn định |  |  |
| Downtime do request lỗi/timeout |  |  |
| Thời gian rollback tới request blue đầu tiên |  |  |
| Thời gian rollback tới trạng thái ổn định |  |  |

### Câu hỏi phân tích

- API patch hoàn tất sau bao lâu? Data plane mất bao lâu để hội tụ?
- Có request mới nào tới blue sau khi request green đầu tiên thành công không?
- Kết nối keep-alive hoặc WebSocket xử lý thế nào khi selector thay đổi?
- Nếu blue và green dùng định dạng session khác nhau, người dùng có thể gặp lỗi gì?
- Nếu green đã ghi schema mới, blue có thể tiếp tục hoạt động không?
- Điều gì cần thay đổi nếu yêu cầu cutover không cho phép bất kỳ request mới nào tới blue sau một mốc xác định?
- Có thể đạt ranh giới mạnh hơn bằng quiesce, drain và barrier nào? Đổi lại có cần downtime không?
- Điều kiện nào phải đạt trước khi xóa blue?

### Tiêu chí hoàn thành

- Có bằng chứng riêng cho control plane, endpoint và request thực tế.
- Tính được mixed-routing window và blue drain time.
- Giải thích được vì sao patch selector không tạo ra một thời điểm chuyển đổi toàn cục.
- Xác minh được session, kết nối dài, worker và dữ liệu trong cửa sổ chuyển tiếp.
- Diễn tập rollback, giữ blue đủ lâu và xác nhận dịch vụ phục hồi bằng request cùng metric.

## 12. Tự đánh giá

Người học hoàn thành bài khi có thể chỉ ra chính xác thao tác nào chỉ thay đổi cấu hình, thành phần nào cần hội tụ và request nào vẫn có thể dùng backend cũ. Người học phải phân biệt thời điểm request đầu tiên tới green với thời điểm request mới cuối cùng tới blue và thời điểm kết nối blue cuối cùng hoàn tất.

**Sai lầm cần tránh:** coi patch Service thành công là mọi client đã chuyển; xóa blue ngay sau cutover; chỉ kiểm tra Pod Ready mà không kiểm tra đường truy cập production; bỏ qua DNS cache, connection pool, sticky session và worker; hoặc cho rằng đổi tuyến có thể hoàn tác dữ liệu.

Kết quả cuối cùng là một runbook Blue-Green có mốc cutover, tiêu chí hội tụ, thời gian drain, bằng chứng quan sát và điều kiện rollback. Khi yêu cầu nghiệp vụ cần tính nguyên tử mạnh hơn, nhóm phải định nghĩa rõ phạm vi, cân nhắc quiesce và chấp nhận chi phí downtime hoặc phối hợp bổ sung.

