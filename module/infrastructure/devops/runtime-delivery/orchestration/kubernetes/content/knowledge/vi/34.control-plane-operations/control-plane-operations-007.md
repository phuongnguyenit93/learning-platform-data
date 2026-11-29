# Giới hạn yêu cầu API và tổng quan API Priority and Fairness

> **Chương:** Vận hành control plane
>
> **Bối cảnh:** Kubernetes là hệ thống điều phối dựa trên trạng thái mong muốn. API server tiếp nhận yêu cầu từ `kubectl`, controller, scheduler, kubelet, operator và ứng dụng tự động hóa. Khi lưu lượng API tăng đột biến, giới hạn yêu cầu và **API Priority and Fairness (APF)** giúp phân chia tài nguyên xử lý, hạn chế một nhóm client làm ảnh hưởng các hoạt động quan trọng của cluster.

## 1. Vì sao phải giới hạn yêu cầu tới Kubernetes API?

Một cluster hoạt động bình thường có lượng request API liên tục:

- Controller theo dõi Pod, Deployment, Service và cập nhật trạng thái để đưa cluster về trạng thái mong muốn.
- Kubelet đăng ký node, đọc Pod được phân công, cập nhật Pod status và node heartbeat/Lease.
- Scheduler quan sát Pod chưa được gán node và cập nhật quyết định scheduling.
- Công cụ GitOps, CI/CD, autoscaler, operator và giám sát gọi API theo chu kỳ.
- Người vận hành dùng `kubectl get`, `kubectl describe`, `kubectl apply`, `kubectl logs` hoặc thao tác thay đổi workload.

Nếu một operator bị lỗi và liên tục `LIST` toàn bộ Pod, hoặc hàng trăm job cùng gọi API ngay đầu mỗi phút, API server có thể gặp quá tải: request bị xếp hàng, độ trễ tăng, API trả lỗi hoặc các controller phản ứng chậm. Điều này ảnh hưởng cả rollout, scheduling, autoscaling và phục hồi sự cố.

Điểm quan trọng: **API server không chỉ phục vụ người chạy `kubectl`**. Đây là trung tâm điều phối của Kubernetes; giảm khả năng xử lý API có thể khiến cluster chậm hội tụ về trạng thái mong muốn, kể cả khi các Pod ứng dụng hiện tại vẫn chạy.

### Mục tiêu sau bài học

Bạn sẽ biết cách:

1. Phân biệt **client-side throttling**, giới hạn đồng thời tại API server và **APF**.
2. Hiểu cách APF phân loại request bằng `FlowSchema`, phân phối năng lực xử lý qua `PriorityLevelConfiguration`, hàng đợi và các **concurrency seats**.
3. Đọc những tín hiệu quan sát liên quan HTTP 429, hàng đợi, thời gian chờ, request latency và sự quá tải từ etcd.
4. Tránh chỉnh cấu hình APF gây ảnh hưởng controller/kubelet hoặc mất khả dụng control plane.
5. Thực hiện kiểm tra read-only và mô phỏng phân loại request bằng manifest minh họa trong môi trường thực hành có kiểm soát.

## 2. Đường đi của một request API

Một request tới Kubernetes API trải qua nhiều lớp, trong đó mức giới hạn khác nhau có thể xuất hiện ở những điểm khác nhau.

~~~mermaid
flowchart LR
    C["Client: kubectl / operator / kubelet"] --> T["Giới hạn QPS/Burst<br/>phía client, nếu có"]
    T --> L["Load balancer / API endpoint"]
    L --> A["kube-apiserver instance"]
    A --> I["Xác thực và phân loại request"]
    I --> F["API Priority and Fairness<br/>FlowSchema → PriorityLevel"]
    F -->|Được xử lý| P["API handlers / admission<br/>authorization / storage path"]
    F -->|Chờ| Q["Queue trong APF"]
    F -->|Quá tải hoặc policy| R["Từ chối, ví dụ HTTP 429"]
    Q --> P
    P --> E["etcd / controllers / đối tượng API"]
~~~

Sơ đồ tập trung vào đường giới hạn và bỏ qua nhiều tầng xử lý nội bộ; không nên dùng nó làm thứ tự chính xác của mọi filter, middleware hoặc admission stage trong từng phiên bản API server.

**Ba tầng cần phân biệt:**

| Tầng | Ai kiểm soát? | Vai trò | Triệu chứng khi chạm giới hạn |
|---|---|---|---|
| Client-side throttling | Thư viện client, `client-go`, công cụ tự viết | Giảm tốc độ/burst ngay trước khi gửi request | Client chờ trước khi gửi, log có thể nói “client-side throttling” |
| API server request concurrency | kube-apiserver và cấu hình năng lực xử lý | Bảo vệ số lượng/tài nguyên request thực thi đồng thời | Độ trễ API tăng, có thể từ chối request khi quá tải |
| API Priority and Fairness | Cấu hình flow control trên Kubernetes API | Ưu tiên và chia sẻ tài nguyên giữa các nhóm request; queue hoặc reject | Request đợi trong APF, có thể HTTP 429 khi không thể nhận thêm |

APF không thay thế CPU, RAM, storage IOPS, tình trạng etcd, network hoặc giới hạn của client. Nó là **một cơ chế điều phối lượng request cạnh tranh tài nguyên API server**.

### 2.1. QPS, burst, concurrency và latency khác nhau

- **QPS** là số request mỗi giây. Một client có thể đặt giới hạn QPS và khả năng gửi một đợt nhanh ban đầu (*burst*).
- **Concurrency** là số yêu cầu đang thực thi cùng lúc; APF dùng đơn vị **seat** để ước lượng phần năng lực phục vụ mà request cần.
- **Queue length** là lượng request đang chờ lượt xử lý.
- **Latency** là thời gian client nhìn thấy từ lúc gửi cho tới khi có kết quả, có thể gồm chờ APF, xử lý handler, admission, etcd và network.

Ví dụ minh họa: client gửi 50 request mỗi giây, mỗi request mất 200 ms nếu xử lý bình thường. Mức đồng thời trung bình xấp xỉ:

~~~text
concurrency ≈ arrival_rate × response_time
            ≈ 50 request/giây × 0,2 giây
            ≈ 10 request đang xử lý
~~~

Đây là một cách ước lượng từ Little's Law trong trạng thái ổn định, không phải công thức APF. Nếu latency tăng vì etcd chậm, request giữ tài nguyên lâu hơn, queue có thể tăng ngay cả khi QPS không đổi.

## 3. Trước APF: giới hạn số request đang xử lý

Kubernetes API server có các cờ cấu hình lịch sử, thường gặp:

~~~text
--max-requests-inflight
--max-mutating-requests-inflight
~~~

Chúng phân biệt năng lực dành cho nhóm request không thay đổi trạng thái và nhóm request thay đổi trạng thái theo cách xử lý của API server. Với APF được bật, tổng năng lực làm việc phục vụ phân bổ seats của APF có liên quan đến các cấu hình giới hạn này; **không nên cộng một cách máy móc hoặc coi đó là hai bộ giới hạn độc lập giống hệt hành vi trước APF**.

Một số điểm thực hành:

- `GET`, `LIST` và các thao tác đọc có thể chiếm tài nguyên đáng kể, đặc biệt khi response lớn.
- `CREATE`, `UPDATE`, `PATCH`, `DELETE` thường cần xử lý admission và storage, có thể làm tăng độ trễ khi etcd chậm.
- Các request watch hoặc long-running connection có cách tính/tài nguyên khác với một request đọc thông thường; không được giả định một kết nối `WATCH` luôn chiếm một seat APF trong suốt thời gian mở.
- Các endpoint và luồng đặc biệt có thể được xử lý theo quy tắc khác nhau, tùy phiên bản và cấu hình.

Khi đánh giá bottleneck, phải xem **APF metrics và API request metrics của kube-apiserver đang chạy**, cùng CPU, memory, etcd latency. Không chỉ tăng hai cờ để chữa mọi biểu hiện HTTP 429.

## 4. API Priority and Fairness (APF) là gì?

**API Priority and Fairness** là cơ chế flow control tích hợp trong kube-apiserver, nhằm phân loại request rồi quyết định lượng tài nguyên thực thi, cơ chế xếp hàng hoặc từ chối đối với từng nhóm.

Hai loại tài nguyên API chính:

1. **`FlowSchema`**: mô tả **request nào** thuộc nhóm nào, dựa vào user/group/ServiceAccount, request resource hoặc non-resource, verb, namespace và các điều kiện liên quan.
2. **`PriorityLevelConfiguration`**: mô tả nhóm request đó **được phân bổ năng lực xử lý thế nào**, có xếp hàng hay từ chối, và tỷ trọng so với các priority level khác.

Các đối tượng này thuộc API group `flowcontrol.apiserver.k8s.io`; trên các cluster hỗ trợ bản API ổn định, có thể dùng `flowcontrol.apiserver.k8s.io/v1`. Cấu hình tích hợp và trường hỗ trợ có thể khác nhau theo phiên bản Kubernetes; trước khi soạn manifest cần xác minh API server thực tế.

~~~bash
kubectl api-resources --api-group=flowcontrol.apiserver.k8s.io
kubectl get flowschemas.flowcontrol.apiserver.k8s.io
kubectl get prioritylevelconfigurations.flowcontrol.apiserver.k8s.io
~~~

Khi APF được bật, Kubernetes thường có sẵn những FlowSchema và PriorityLevelConfiguration do hệ thống quản lý. Không đổi hoặc xóa các đối tượng tích hợp chỉ vì tên hoặc tham số trông khác ví dụ trong tài liệu.

### 4.1. APF hoạt động ở mỗi API server instance

Trong cluster HA có nhiều kube-apiserver, APF được thực thi bởi từng API server instance theo năng lực và trạng thái của instance đó. Đường load-balancing và mức tải giữa các instance có thể dẫn tới độ trễ hoặc chỉ số chờ khác nhau.

Vì vậy:

- Đánh giá metrics theo **instance** trước khi cộng/trung bình toàn cluster.
- Một instance quá tải có thể ảnh hưởng một phần client dù tổng metrics nhìn vẫn chấp nhận được.
- Không hiểu cấu hình “100 seats” theo nghĩa 100 requests chạy chung cho toàn bộ control plane trong mọi trường hợp.
- Các thành phần khác như etcd có thể vẫn là nút thắt dùng chung giữa các instance.

## 5. FlowSchema: yêu cầu nào thuộc luồng nào?

Một `FlowSchema` xác định các điều kiện phân loại request và liên kết đến một PriorityLevelConfiguration.

Các trường quan trọng:

| Trường | Vai trò |
|---|---|
| `metadata.name` | Tên duy nhất của FlowSchema |
| `spec.matchingPrecedence` | Thứ tự ưu tiên xét match; **số nhỏ hơn được xét trước** |
| `spec.priorityLevelConfiguration.name` | Priority level áp dụng khi schema được chọn |
| `spec.rules[].subjects` | User, group hoặc ServiceAccount được xét |
| `spec.rules[].resourceRules` | Yêu cầu tài nguyên API: verb, API group, resource, namespace và clusterScope |
| `spec.rules[].nonResourceRules` | Yêu cầu tới đường dẫn không đại diện cho resource, nếu có |
| `spec.distinguisherMethod.type` | Phân biệt các flow bên trong schema, phổ biến `ByUser` hoặc `ByNamespace` |

APF chọn FlowSchema phù hợp với request theo quy tắc ưu tiên của các FlowSchema. Khi nhiều schema có cùng `matchingPrecedence` và đều khớp, có quy tắc phân xử theo tên để có kết quả ổn định; **đừng dựa vào cấu hình trùng precedence để ngầm biểu đạt ý đồ**. Nên xác định thứ tự có chủ đích, tránh schema quá rộng vô tình “bắt” request quan trọng.

Ví dụ các chiều phân loại:

- ServiceAccount của operator `orders-controller` gọi `LIST pods` trong namespace `orders`.
- Người vận hành thuộc group `team-ops` gọi `GET deployment` trong namespace production.
- Một controller nội bộ thực hiện `UPDATE leases` hoặc một webhook quản trị gọi đường dẫn khác.
- Client hỏi endpoint non-resource `/version` hoặc một đường dẫn API không phải object.

**FlowSchema không cấp quyền.** Một request được APF phân vào priority level có mức ưu tiên cao vẫn phải đi qua các kiểm soát bảo mật phù hợp, bao gồm authorization/RBAC và admission. Ngược lại, quyền RBAC rộng không tự động cấp nhiều seats APF.

### 5.1. Flow khác FlowSchema

Một FlowSchema có thể chứa nhiều **flow**. APF dùng `distinguisherMethod` để phân tách request trong schema theo thông tin như user hoặc namespace. Điều này giúp tránh một nguồn request lớn chiếm hết hàng đợi của các nguồn khác trong cùng priority level.

Ví dụ `ByUser` cho phép tách lưu lượng theo định danh người gọi; `ByNamespace` tách theo namespace tương ứng với request khi thích hợp. Cần chọn cách phân biệt phù hợp với loại request: với request cluster-scoped hoặc non-resource, khái niệm “namespace của request” có thể không có.

Đừng hiểu `ByUser` là giới hạn QPS cứng cho từng user. APF phân phối cơ hội được xử lý theo flow và priority level, không bảo đảm một giá trị request/giây cố định cho từng người.

## 6. PriorityLevelConfiguration: phân bổ năng lực và cách phản hồi

Một `PriorityLevelConfiguration` có thể có hai loại chính:

- **`Exempt`**: dành cho các nhóm request cần được miễn cơ chế hạn chế APF thông thường, chẳng hạn những luồng nội bộ cực kỳ quan trọng theo cấu hình của cluster. Sử dụng không đúng có thể khiến một client gây quá tải hệ thống.
- **`Limited`**: tham gia phân bổ concurrency, queueing và rejection; đây là loại cần xem xét khi tổ chức muốn quản lý nguồn tải API.

Với loại Limited, các trường đáng quan tâm:

| Trường | Ý nghĩa |
|---|---|
| `spec.limited.nominalConcurrencyShares` | Tỷ trọng để tính mức concurrency danh nghĩa tương đối giữa các priority level có giới hạn |
| `spec.limited.limitResponse.type` | `Queue` hoặc `Reject` khi không thể xử lý ngay theo cơ chế của level |
| `spec.limited.limitResponse.queuing.queues` | Số hàng đợi được cấu hình khi dùng Queue |
| `spec.limited.limitResponse.queuing.handSize` | Số hàng đợi ứng viên cho mỗi flow trong cơ chế shuffle sharding |
| `spec.limited.limitResponse.queuing.queueLengthLimit` | Giới hạn chiều dài cho mỗi hàng đợi theo cấu hình |
| `spec.limited.lendablePercent` | Phần seats danh nghĩa có thể cho level khác mượn khi chưa dùng |
| `spec.limited.borrowingLimitPercent` | Mức khả năng mượn vượt nominal limit khi cấu hình và phiên bản hỗ trợ |

**Nominal concurrency shares không phải QPS.** Ví dụ hai priority level với trọng số 30 và 70 có thể nhận tỷ trọng concurrency danh nghĩa khoảng 30% và 70% trong tổng seats được phân bổ cho các limited levels. Mức cụ thể còn chịu ảnh hưởng bởi số level, làm tròn, lending/borrowing, seat cost của request và trạng thái APF động.

### 6.1. Ví dụ phân bổ seats

Giả định hệ thống có 100 seats danh nghĩa được chia cho hai level, không xét những phần điều chỉnh khác:

~~~text
PriorityLevel A: nominalConcurrencyShares=30
PriorityLevel B: nominalConcurrencyShares=70

Tỷ trọng A ≈ 30 / (30 + 70) = 30 seats
Tỷ trọng B ≈ 70 / (30 + 70) = 70 seats
~~~

Một request có thể cần **nhiều hơn một seat** tùy đánh giá chi phí, ví dụ một số LIST kích thước lớn hoặc yêu cầu đặc thù. Nếu level A đang có 30 seats nhưng các request của nó mỗi cái được tính 2 seats, không thể mặc định sẽ xử lý 30 request đó cùng lúc.

Khi một level ít dùng năng lực còn level khác có nhu cầu, cơ chế lending/borrowing có thể điều chỉnh phân bổ. Đây là phép tính minh họa để hiểu tỷ trọng, **không phải kết quả thực tế phải xuất hiện trong metrics**.

### 6.2. Queue và Reject

Với `limitResponse.type: Queue`, request có thể được xếp hàng khi chưa có đủ seats. Điều này giúp hấp thụ burst ngắn, nhưng **không tạo thêm CPU/etcd throughput**.

Khi hàng đợi đầy, request chờ quá lâu hoặc có điều kiện không thể nhận thêm, API server có thể từ chối, thường là HTTP 429. Với `Reject`, request không được xếp hàng theo cấu hình level và có thể bị từ chối ngay khi không còn khả năng xử lý.

Hệ quả:

- **Queue quá dài:** client đợi lâu, dễ timeout, các controller có thể chậm hội tụ.
- **Queue quá ngắn:** burst bình thường dễ tạo 429.
- **Reject:** phù hợp một số tải có khả năng retry, nhưng cần xem ảnh hưởng nếu client không xử lý 429.
- **Thay đổi shares:** điều chỉnh tương quan giữa các nhóm; tăng một nhóm có thể thu hẹp nhóm khác.

Không nên chỉnh Queue/Reject chỉ để biến HTTP 429 thành một request chờ rất lâu. Cần đo SLO của API, nguyên nhân lưu lượng tăng và khả năng phục hồi của client.

## 7. Shuffle sharding: vì sao có nhiều hàng đợi?

APF có thể dùng **shuffle sharding** để phân bố các flow vào các tập hàng đợi ứng viên. Ý tưởng là một flow nhiều request sẽ khó chiếm toàn bộ hàng đợi của những flow khác.

Giả sử một PriorityLevelConfiguration định nghĩa:

~~~yaml
limitResponse:
  type: Queue
  queuing:
    queues: 64
    handSize: 8
    queueLengthLimit: 50
~~~

Có 64 hàng đợi, mỗi flow được gán một “tay bài” gồm 8 hàng đợi ứng viên theo cơ chế của APF. Khi cần xếp hàng, request được đưa vào hàng đợi phù hợp theo thuật toán. Điều này giúp cô lập tương đối burst của các flow.

Những điểm không nên hiểu sai:

- `handSize` không phải số request được chạy đồng thời của từng flow.
- `queueLengthLimit` không phải một giới hạn QPS.
- `queues × queueLengthLimit` chỉ là hình dung tổng dung lượng lý thuyết theo hàng đợi, không đảm bảo mọi flow có thể dùng hết dung lượng đó.
- Tăng số hàng đợi không giải quyết nguồn CPU/etcd đã bị bão hòa.
- Một FlowSchema bắt quá nhiều workload vào cùng flow sẽ làm giảm lợi ích công bằng; chọn `distinguisherMethod` cần xem kiểu tải.

## 8. Ví dụ YAML: nhóm request của một ServiceAccount lab

Ví dụ sau minh họa hai tài nguyên APF liên kết với nhau. Đối tượng APF là **cluster-scoped**, nên không được apply tùy tiện trên cluster đang vận hành. Tên và ServiceAccount được chọn theo một lab riêng, chỉ để mô tả cấu trúc; **không có bước thực hành nào bên dưới yêu cầu chỉnh các chính sách mặc định của cluster**.

### 8.1. PriorityLevelConfiguration Limited

~~~yaml
apiVersion: flowcontrol.apiserver.k8s.io/v1
kind: PriorityLevelConfiguration
metadata:
  name: lab-api-observer-limited
spec:
  type: Limited
  limited:
    nominalConcurrencyShares: 10
    limitResponse:
      type: Queue
      queuing:
        queues: 32
        handSize: 6
        queueLengthLimit: 30
~~~

Trong một cluster có nhiều priority level, con số `10` chỉ là **tỷ trọng**. Nếu đưa vào production, phải tính tác động với toàn bộ priority levels, kiểm tra version API và khả năng thay đổi concurrency theo nhu cầu.

### 8.2. FlowSchema trỏ đến priority level

~~~yaml
apiVersion: flowcontrol.apiserver.k8s.io/v1
kind: FlowSchema
metadata:
  name: lab-api-observer-flow
spec:
  matchingPrecedence: 900
  priorityLevelConfiguration:
    name: lab-api-observer-limited
  distinguisherMethod:
    type: ByUser
  rules:
    - subjects:
        - kind: ServiceAccount
          serviceAccount:
            name: api-observer
            namespace: lab-apf
      resourceRules:
        - verbs: ["get", "list"]
          apiGroups: [""]
          resources: ["pods"]
          namespaces: ["lab-apf"]
          clusterScope: false
~~~

Ý nghĩa của ví dụ:

- Chỉ định danh ServiceAccount `lab-apf/api-observer` đáp ứng subject; người chạy `kubectl` thông thường không tự khớp.
- Rule được giới hạn vào `GET/LIST` Pod trong namespace `lab-apf`; `WATCH` không nằm trong danh sách verb.
- Những request khác của ServiceAccount có thể được phân loại vào FlowSchema khác tùy cấu hình.
- `matchingPrecedence: 900` là giá trị minh họa, **không được xem là thứ tự an toàn mặc định** trong mọi cluster.
- FlowSchema chỉ liên kết tới priority level, không cấp quyền đọc Pod. ServiceAccount vẫn cần Role/RoleBinding tương ứng nếu thực sự được sử dụng.

Nếu muốn triển khai ví dụ trong cluster thử nghiệm, cần xem toàn bộ FlowSchema hiện tại và chuẩn bị phương án xóa hai object vừa tạo để khôi phục. Ưu tiên chạy bài lab ở mục 12 chỉ đọc cấu hình; tránh thử custom APF trên control plane dùng chung.

### 8.3. Vì sao nên tránh các schema quá rộng?

Ví dụ một rule chọn group `system:authenticated`, tất cả namespace và mọi verb có thể bao trùm cả controller hoặc một số tài khoản tự động hóa quan trọng. Nếu matchingPrecedence quá cao, rule có thể khiến các request đó rơi vào level hạn chế, làm chậm control plane và quá trình phục hồi sự cố.

Không gán tùy tiện `Exempt` cho tool có tải lớn để “hết 429”: exemption có thể bỏ đi lớp bảo vệ vốn dành cho nguồn tải quan trọng. Cấu hình APF phải được review bởi người quản trị control plane, có kịch bản rollback và metrics so sánh trước/sau.

## 9. Khi client nhận HTTP 429: hiểu đúng và phản ứng đúng

HTTP `429 Too Many Requests` thường báo rằng request chưa được chấp nhận do cơ chế giới hạn hiện hành. Trong ngữ cảnh APF, nó có thể xuất hiện khi level từ chối request hoặc hàng đợi không thể nhận thêm. Tuy nhiên, một gateway, proxy, webhook hoặc hệ thống phía trước API server cũng có thể trả 429 theo chính sách riêng.

Triệu chứng trong công cụ:

~~~text
Error from server (TooManyRequests): the server has received too many requests
HTTP 429 Too Many Requests
~~~

Mẫu ứng xử của client khi 429:

1. Đọc HTTP status và nếu có `Retry-After`, tuân thủ hướng dẫn chờ hợp lệ.
2. Retry với **exponential backoff + jitter**, giới hạn tổng thời gian và số lần thử.
3. Dừng hoặc giãn các vòng poll quá dày; ưu tiên LIST/WATCH/informer khi phù hợp.
4. Kiểm tra operation có thể retry an toàn không, nhất là thao tác ghi có tác dụng phụ.
5. Ghi metrics/thông tin lỗi để xem 429 tập trung theo client, endpoint, verb hay thời điểm.

Ví dụ ý tưởng retry:

~~~text
attempt = 0
while attempt < MAX_ATTEMPTS:
    response = call_api()
    if response.success:
        return response
    if response.status != 429 and not response.is_transient:
        fail(response)
    delay = valid_retry_after(response) or bounded_exp_backoff_with_jitter(attempt)
    sleep(delay)
    attempt += 1
fail("retry budget exhausted")
~~~

Đây là pseudocode để minh họa, không phải chương trình hoàn chỉnh. Với request `CREATE` không có idempotency rõ ràng, retry mù quáng có thể tạo đối tượng trùng nếu client mất phản hồi sau khi server đã ghi thành công. Nên đặt tên object ổn định khi phù hợp, sử dụng phương pháp đồng bộ desired state và xử lý xung đột `409 Conflict` theo từng loại thao tác.

### 9.1. Phân biệt 429 với những tín hiệu khác

| Tín hiệu | Giải thích thường gặp | Cách điều tra |
|---|---|---|
| Client log “Waited … due to client-side throttling” | Client tự chờ vì rate limiter phía mình | QPS/burst của client, tần suất loop, danh sách API gọi |
| HTTP `429` | Server/gateway từ chối do giới hạn; APF là một khả năng | Response source, APF rejection metrics, queue, priority level |
| HTTP `503` | Dịch vụ tạm không phục vụ, quá tải hoặc dependency lỗi; không nhất thiết do APF | API server, LB, etcd, admission webhook, logs |
| HTTP `504` hoặc client timeout | Hết thời gian chờ ở gateway/client hoặc handler | Latency từng pha, queue waiting, etcd/storage, network |
| HTTP `409 Conflict` | Version đối tượng hoặc xung đột thay đổi | Optimistic concurrency, resourceVersion, logic cập nhật |
| HTTP `403 Forbidden` | Authorization/RBAC hoặc cơ chế từ chối truy cập | Subject, Role/ClusterRole, policy; không chữa bằng tăng concurrency |
| `watch closed` / reconnect | Watch có thể đóng theo timeout/network/compaction | Client reconnect, resourceVersion, watch/list behavior |

Khi quan sát 429, đừng vội chỉnh `--max-requests-inflight` hoặc các priority level. Trước hết xác nhận số request đầu vào, nguồn tăng tải, tầng trả lỗi và thời gian chờ APF.

## 10. Quan sát APF và sức khỏe API server

### 10.1. Kiểm tra tài nguyên APF

Các lệnh read-only:

~~~bash
kubectl get flowschemas
kubectl get prioritylevelconfigurations
kubectl describe flowschema <TEN_FLOWSCHEMA>
kubectl describe prioritylevelconfiguration <TEN_PRIORITY_LEVEL>
kubectl get flowschema <TEN_FLOWSCHEMA> -o yaml
kubectl get prioritylevelconfiguration <TEN_PRIORITY_LEVEL> -o yaml
~~~

Cần xem `spec` và `status.conditions` nếu có, nhất là tình trạng cấu hình FlowSchema liên kết đến một priority level tồn tại và có thể được áp dụng.

Không coi một FlowSchema có tên “global-default” hoặc một PriorityLevelConfiguration có tên “exempt” là cấu hình cần sửa ngay; các đối tượng hệ thống có thể là thành phần bắt buộc để APF hoạt động.

### 10.2. Metrics thường hữu ích

Nếu có quyền truy cập metrics của API server, tìm các metric phù hợp phiên bản; ví dụ các họ tên hay gặp:

| Metric hoặc nhóm metric | Điều phản ánh | Câu hỏi vận hành |
|---|---|---|
| `apiserver_request_total` | Số request theo các nhãn như verb/resource/code, tùy endpoint | Có tăng 429/5xx hoặc burst theo resource không? |
| `apiserver_request_duration_seconds` | Độ trễ tổng quát của xử lý API request | P95/p99 có tăng? Verb nào chậm? |
| `apiserver_flowcontrol_rejected_requests_total` | Request bị APF từ chối | Rejection tập trung ở priority level/flow schema nào? |
| `apiserver_flowcontrol_current_inqueue_requests` | Số request đang nằm trong hàng đợi APF | Có hàng đợi tồn đọng kéo dài không? |
| `apiserver_flowcontrol_current_executing_requests` | Số request đang được thực thi dưới APF | Có nhóm đang sử dụng nhiều request đồng thời? |
| `apiserver_flowcontrol_request_wait_duration_seconds` | Thời gian request chờ trong APF | Vấn đề do queueing hay xử lý phía sau? |
| `apiserver_flowcontrol_nominal_limit_seats` hoặc metric seats tương ứng | Năng lực seats danh nghĩa/động được công bố theo phiên bản | Shares và phân bổ seats có giống kỳ vọng? |
| etcd request latency, disk fsync, leader/quorum health | Nút thắt lưu trữ control plane | Có phải API chậm vì etcd chậm không? |

Một số tên, nhãn và thời điểm metric được xuất có thể thay đổi theo phiên bản Kubernetes. Hãy kiểm tra trực tiếp metrics có trong cluster thay vì viết dashboard dựa trên giả định về mọi series.

Nếu tài khoản có quyền đọc endpoint `/metrics`:

~~~bash
kubectl get --raw /metrics
~~~

Lệnh có thể trả ra dữ liệu rất lớn và endpoint được RBAC bảo vệ. Ở môi trường thực tế, sử dụng Prometheus/Grafana hoặc hệ thống quan sát đã cấu hình; lọc chỉ các series cần thiết thay vì sao chép toàn bộ metrics vào ticket.

### 10.3. Đọc metrics theo mối quan hệ nhân quả

Ví dụ điều tra giả định:

- `apiserver_request_total{code="429"}` tăng đột biến.
- APF queue của priority level dành cho các tool dùng chung tăng, thời gian chờ tăng.
- Các request `LIST pods` từ một operator gọi quá dày.
- Đồng thời API server CPU tăng, nhưng etcd latency vẫn trong ngưỡng bình thường.

Hướng xử lý hợp lý: giảm tần suất `LIST` của operator, dùng informer/watch, hạn chế client QPS/burst phù hợp và kiểm tra liệu APF đã phân loại nguồn tải đúng chưa.

Nếu queue không tăng nhưng `apiserver_request_duration_seconds` và etcd request latency cùng tăng, nên điều tra đường storage/etcd và tài nguyên API server trước khi quy toàn bộ vấn đề cho APF.

**Đừng so sánh tổng counter trực tiếp giữa hai thời điểm**; dùng tốc độ tăng theo cửa sổ quan sát (rate/increase) và xem nhãn chính xác. Đừng đưa user ID, token hay các giá trị không cần thiết vào label có cardinality cao trên dashboard.

## 11. Runbook: API server chậm hoặc trả quá nhiều 429

### Giai đoạn 1 — Xác nhận phạm vi và tác động

Ghi lại:

- Bắt đầu lúc nào, API endpoint nào, namespace/resource nào chịu ảnh hưởng.
- Các controller còn reconcile được không; Pod mới có schedule và rollout bình thường không.
- Lỗi có xảy ra trên mọi API server instance hay chỉ một endpoint/zone?
- 429 đến từ API server hay từ gateway/load balancer phía trước?
- Có rollout GitOps, operator mới, cronjob, CI pipeline hoặc sự kiện scale đột biến cùng thời điểm không?

Một số lệnh **read-only** khi `kubectl` còn truy cập được:

~~~bash
kubectl get --raw /readyz
kubectl get --raw /livez
kubectl get nodes
kubectl get flowschemas
kubectl get prioritylevelconfigurations
~~~

`/readyz` và `/livez` hỗ trợ quan sát health API server theo cách mà quyền truy cập và endpoint cho phép. Kết quả OK không chứng minh toàn bộ workload/controller đã khỏe hoặc APF không có hàng đợi dài.

### Giai đoạn 2 — Khoanh vùng nơi request bị chặn

1. Kiểm tra log client có “client-side throttling” không; nếu có, không mặc định APF là thủ phạm.
2. Nếu HTTP 429: đối chiếu response, API server/APF rejection metrics và khoảng thời gian.
3. Nếu request chậm không bị reject: kiểm tra queue wait duration và số request in-queue.
4. Nếu phần thực thi chậm: xem request duration, admission webhook latency, etcd latency, CPU/memory và network.
5. Nếu APF từ chối tập trung ở một level, kiểm tra FlowSchema nào phân vào level ấy và nguồn tải tương ứng.
6. Nếu một instance quá tải, kiểm tra cân bằng lưu lượng và capacity của các instance còn lại.

**Không bật APF Exempt tùy tiện cho một client có tải lớn.** Việc miễn giới hạn có thể cải thiện request của client đó đồng thời làm controller và kubelet khác chậm hơn.

### Giai đoạn 3 — Hạ tải từ nguồn

Ưu tiên biện pháp ít tác động:

- Dừng hoặc giãn job polling không quan trọng gây burst.
- Hạn chế sự đồng thời của pipeline CI/CD gọi API.
- Với operator, sửa reconcile loop, đặt giới hạn client QPS/burst hợp lý và dùng informer/cache thay vì `LIST` liên tục.
- Thực hiện retry/backoff có jitter để tránh nhiều client cùng retry một lúc.
- Giảm kích thước LIST bằng namespace/fieldSelector/labelSelector nếu đúng nhu cầu; hỗ trợ pagination và tránh tải đối tượng không cần thiết.
- Theo dõi tác động của việc giảm tải qua APF queue, rejected count và SLI.

Với workload cần tính nhất quán của resourceVersion, việc chuyển sang informer/watch phải tuân theo quy tắc LIST/WATCH và xử lý các lỗi reconnect/compaction; tránh tự viết cache không kiểm soát.

### Giai đoạn 4 — Điều chỉnh APF chỉ khi có bằng chứng

Khi cần đổi FlowSchema/PriorityLevelConfiguration:

1. Xác định những request đang rơi vào nhóm nào, bằng policy match và metrics.
2. Đánh giá tác động tới controller, kubelet, scheduler và các nhóm system quan trọng.
3. Chọn điều chỉnh nhỏ: match rules chính xác hơn, shares hoặc queueing hợp lý cho một nhóm cụ thể.
4. Review trên môi trường tương đương và có manifest/commit rollback.
5. Thay đổi từng bước theo quy trình vận hành control plane; quan sát trước/sau ở từng instance.
6. Khôi phục cấu hình nếu thời gian chờ, 429 hoặc SLI hệ thống trở nên xấu hơn.

APF mặc định có những đối tượng do Kubernetes tự quản lý/đề xuất; thay đổi chúng có thể bị controller hệ thống tác động và mang rủi ro nâng cấp. Thiết kế chính sách mở rộng thường nên dùng những tài nguyên riêng, được review và có chủ thể match hẹp.

### Giai đoạn 5 — Kiểm chứng phục hồi

Kết luận khi có đủ bằng chứng:

- Tỷ lệ 429/5xx và queue wait giảm về mức phù hợp.
- API p95/p99 latency trở lại ngưỡng mục tiêu.
- Controller reconcile, workload rollout, scheduler và node health hoạt động.
- Etcd/admission webhook không còn lỗi hoặc lag đáng kể.
- SLI ứng dụng và giao dịch quan trọng không bị gián đoạn do control plane backlog.

Một queue đang trống sau khi ngừng toàn bộ client không tự chứng minh cluster đã khỏe; cần xác nhận hệ thống vẫn đáp ứng tải thật và các controller đã bắt kịp trạng thái mong muốn.

## 12. Bài thực hành read-only: đọc APF của cluster

Bài lab này **không tạo burst API nhân tạo**, không sửa những tài nguyên hệ thống và không đổi APF trên production. Mục tiêu là đọc cấu hình, suy luận đường phân loại và giải thích một số tín hiệu. Trên cluster thực hành có quyền riêng, có thể tùy chọn triển khai manifest ở mục 8 theo runbook quản trị, nhưng không cần làm để hoàn thành bài.

### Bước 1 — Kiểm tra API group được hỗ trợ

~~~bash
kubectl version --client
kubectl api-resources --api-group=flowcontrol.apiserver.k8s.io
kubectl get flowschemas
kubectl get prioritylevelconfigurations
~~~

Ghi lại các tên FlowSchema, priority level và API version thực tế. Nếu RBAC từ chối `get/list`, ghi nhận quyền thiếu thay vì tìm cách vượt quyền. Nếu API group không tồn tại, cần kiểm tra phiên bản và cấu hình API server với administrator; không dùng manifest `v1` khi cluster chưa phục vụ API đó.

### Bước 2 — Chọn một FlowSchema để đọc

~~~bash
kubectl describe flowschema <TEN_FLOWSCHEMA>
kubectl get flowschema <TEN_FLOWSCHEMA> -o yaml
~~~

Trả lời:

- `matchingPrecedence` là bao nhiêu? Những schema nào có precedence thấp hơn và có thể match trước?
- Subject là user, group hay ServiceAccount?
- Rule áp dụng verb, API group, resource, namespace hoặc nonResource URL nào?
- `priorityLevelConfiguration.name` trỏ đến tên nào?
- `distinguisherMethod` dùng `ByUser`, `ByNamespace` hay không khai báo?

Lưu ý một rule có thể chọn nhiều nhóm request. Đọc toàn bộ `subjects` và `resourceRules` thay vì kết luận từ dòng đầu tiên.

### Bước 3 — Đọc PriorityLevelConfiguration liên quan

~~~bash
kubectl describe prioritylevelconfiguration <TEN_PRIORITY_LEVEL>
kubectl get prioritylevelconfiguration <TEN_PRIORITY_LEVEL> -o yaml
~~~

Nếu `type: Limited`, ghi lại:

- `nominalConcurrencyShares`;
- `limitResponse.type` là Queue hay Reject;
- nếu Queue, `queues`, `handSize`, `queueLengthLimit`;
- các trường lending/borrowing nếu có và phiên bản hỗ trợ.

Nếu `type: Exempt`, giải thích vì sao không nên đưa workload tự viết vào nhóm miễn giới hạn mà không đánh giá ảnh hưởng.

### Bước 4 — Diễn giải hai tình huống giả định

**Tình huống 1:** một operator dùng ServiceAccount phù hợp FlowSchema A, A trỏ tới Limited level có Queue, queue chờ tăng, 429 tăng. Các controller lõi vẫn bình thường.

Phân tích: nhóm operator có khả năng đang dùng vượt năng lực tương đối; kiểm tra QPS/verb, cách polling, nhu cầu concurrency và hình thức backoff. Không mặc định hệ thống cần tăng toàn bộ giới hạn API server.

**Tình huống 2:** P95 API latency tăng toàn bộ cluster, APF queue thấp, etcd read/write latency tăng cùng thời điểm.

Phân tích: bottleneck có thể ở đường lưu trữ, không phải riêng APF. Cần điều tra tài nguyên etcd, disk và health trước khi điều chỉnh FlowSchema.

### Bước 5 — Kiểm tra metrics nếu được phép

Từ hệ thống observability sẵn có, quan sát các metric APF inqueue, executing, rejected và wait duration theo priority level. Nếu môi trường không cung cấp metrics, hoàn thành bài bằng việc đọc cấu hình và lý giải hành vi; không cần tạo tải để “thấy 429”.

**Kết quả mong đợi:** bạn có thể giải thích một request cụ thể thuộc FlowSchema nào, PriorityLevel nào, có thể chờ ở đâu, vì sao 429 xảy ra và phải kiểm chứng thế nào trước khi đổi cấu hình.

## 13. Ví dụ client tốt và client gây quá tải

### 13.1. Kiểu polling dễ gây burst

Pseudocode:

~~~text
while true:
    pods = list_all_pods_in_all_namespaces()
    process(pods)
    sleep(1 second)
~~~

Nếu nhiều operator cùng thực hiện, API server phải xử lý một lượng LIST lớn, truyền nhiều dữ liệu, tạo tải CPU/network và có thể ảnh hưởng etcd/storage. Dùng APF để ép queue không chữa nguyên nhân polling không hiệu quả.

Cải tiến hợp lý:

- Dùng shared informer/cache và WATCH để nhận thay đổi từ resource cần quan tâm.
- Giới hạn namespace hoặc selector nếu logic chỉ cần một phần tài nguyên.
- Điều chỉnh reconcile interval, batching, concurrency và client-side QPS/burst.
- Khi reconnect WATCH, thực hiện lại LIST/WATCH đúng nguyên tắc resourceVersion.
- Giữ lộ trình backoff và timeout hợp lý khi API server chậm.

### 13.2. Khi tăng client QPS có thể làm tình hình tệ hơn

Giả sử client log:

~~~text
Waited for ... due to client-side throttling, not priority and fairness
~~~

Thông báo này ngụ ý client đang tự chờ. Nếu người vận hành tăng QPS/burst của mọi client cùng lúc, server có thể nhận thêm tải, làm APF queue tăng và xuất hiện HTTP 429. Hãy xem lý do công việc cần nhiều request hơn, quy mô batch và tối ưu thuật toán trước khi thay giới hạn client.

### 13.3. WATCH hiệu quả nhưng không miễn chi phí

WATCH giúp tránh polling LIST liên tục, song vẫn có chi phí duy trì kết nối, truyền cập nhật, bộ nhớ cache và xử lý reconnect. Một controller tạo quá nhiều WATCH trùng lặp hoặc luôn reset từ đầu có thể gây tải. APF cũng không cho phép coi mọi WATCH là luồng “miễn phí”.

## 14. Những hiểu nhầm thường gặp

| Nhận định sai | Vì sao sai | Cách hiểu phù hợp |
|---|---|---|
| “HTTP 429 nghĩa là API server chắc chắn hết CPU.” | 429 có thể xuất hiện do queue/priority limit hoặc gateway; CPU chưa chắc tối đa | Đọc nguồn 429 và APF/rejection metrics |
| “Nominal shares bằng QPS tối đa.” | Shares là tỷ trọng concurrency danh nghĩa, request có seat cost khác nhau | Xem seats, request mix và latency |
| “Tăng queueLengthLimit luôn tốt.” | Chờ lâu hơn có thể tăng timeout và đẩy backlog lớn | Quan sát queue wait, 429 và SLO |
| “Cho client vào Exempt thì giải quyết được vấn đề.” | Mất một lớp kiểm soát, có thể gây quá tải lên thành phần quan trọng | Giảm tải tại nguồn, chỉ exemption khi có lý do hệ thống rõ ràng |
| “RBAC cho phép là request không bị APF chặn.” | RBAC kiểm tra quyền, APF phân chia tài nguyên | Hai lớp giải quyết hai bài toán khác nhau |
| “Mọi request WATCH chiếm một seat mãi mãi.” | APF có cơ chế xử lý riêng cho long-running watch | Kiểm tra tài liệu/metrics phiên bản, không tính 1:1 đơn giản |
| “APF cân bằng tải giữa mọi API server replica.” | Flow control được thực thi tại từng instance | Xem metrics và load balancing theo instance |
| “Chỉ cần nâng max-requests-inflight.” | Nút thắt có thể ở etcd, webhook, CPU, disk hoặc client polling | Đo toàn bộ request path |
| “Client-side throttling là server trả HTTP 429.” | Client có thể chờ trước khi gửi; không có response 429 | Xem log client và HTTP status riêng |
| “APF tự bảo vệ dữ liệu và ngăn sửa trái phép.” | APF không phải authorization/RBAC hay admission policy | Thiết kế policy bảo mật độc lập |
| “Chỉnh một FlowSchema không ảnh hưởng người khác.” | Rule rộng hoặc precedence cao có thể bắt request quan trọng | Review subject/rules trên toàn cluster |

## 15. Checklist trước khi thay đổi cấu hình APF

1. **Mục tiêu đo được:** muốn giảm 429, bảo vệ controller cốt lõi hay giảm p99 API latency? Xác định SLO/SLI cụ thể.
2. **Bằng chứng nguồn tải:** request count, code, verb, resource, client và thời điểm; xác nhận không phải lỗi từ gateway.
3. **Phân loại hiện tại:** FlowSchema nào match, precedence và priority level nào nhận request.
4. **Tài nguyên và số seats:** shares, actual load, queue, rejected, wait duration; xem nhiều API server instance.
5. **Phụ thuộc:** etcd, admission webhook, CPU/RAM/network và workload controller có đang chậm không.
6. **Giới hạn client:** đã tối ưu polling, informer, batching và retry/backoff chưa.
7. **Rủi ro cấu hình:** có vô tình chọn `system:authenticated`, kubelet/controller hoặc nhóm mặc định quan trọng không.
8. **Kế hoạch rollback:** manifest/commit trước thay đổi, điều kiện dừng và dashboard quan sát.
9. **Quyền:** chỉ người quản trị có trách nhiệm mới áp dụng tài nguyên APF cluster-scoped.
10. **Xác nhận sau thay đổi:** API latency, 429, queue, scheduler/rollout, etcd và SLI ứng dụng không suy giảm.

## 16. Tự kiểm tra kiến thức

**Tình huống A — Client chậm từ đầu:** Tool CI in dòng “client-side throttling”, nhưng API server không thấy 429 và APF queue vẫn thấp.

**Giải thích:** client đang tự giới hạn tốc độ gọi. Cần xem tần suất request, QPS/burst của client và cách batch; không nhất thiết phải sửa APF.

**Tình huống B — 429 tập trung ở một nhóm:** Operator liên tục LIST Pod. Rejection của PriorityLevel dành cho automation tăng, nhưng các nhóm system vẫn xử lý bình thường.

**Giải thích:** APF có thể đang cô lập nguồn tải như thiết kế. Cần giảm polling từ operator, kiểm tra FlowSchema match và retry/backoff, sau đó mới đánh giá có cần đổi chia sẻ năng lực.

**Tình huống C — Queue dài nhưng không 429:** Request chờ lâu và nhiều client timeout.

**Giải thích:** queueing làm giảm từ chối tức thì nhưng có thể tăng end-to-end latency. Tăng queue tiếp có thể làm tệ hơn; phải điều tra thời gian xử lý và năng lực thật.

**Tình huống D — FlowSchema quá rộng:** Một FlowSchema mới chọn `system:authenticated` cho mọi resource với precedence cao và trỏ tới Limited level rất nhỏ.

**Giải thích:** schema có thể hút cả request quan trọng vào nhóm chậm. Cần giới hạn subject/verb/resource, review precedence và có kế hoạch rollback.

**Tình huống E — Etcd chậm:** API latency tăng, request wait APF thấp, disk fsync của etcd cao.

**Giải thích:** điều tra etcd/storage trước; APF không sửa đĩa hoặc quorum.

**Tình huống F — Hai level shares 20 và 80:** Người vận hành cho rằng mỗi giây A luôn được 20 request và B luôn được 80 request.

**Giải thích:** shares là tỷ trọng concurrency danh nghĩa, không phải rate limit QPS. Request cost, latency, borrowing/lending và các level khác quyết định thực tế.

**Tình huống G — Khách hàng gặp 409:** Một controller cập nhật cùng object bằng resourceVersion cũ.

**Giải thích:** đây là conflict của optimistic concurrency, không phải 429 do APF. Controller cần GET lại trạng thái, merge/retry hợp lý để đưa về desired state.

## 17. Nguyên tắc vận hành cần ghi nhớ

1. **APF điều phối tài nguyên xử lý API, không thay thế quản lý tải ở client.** Tối ưu polling/informer và retry luôn là phần quan trọng.
2. **FlowSchema trả lời “request nào”; PriorityLevelConfiguration trả lời “được xử lý và chờ ra sao”.**
3. **Concurrency seats khác QPS.** Shares là tỷ trọng năng lực, queue là bộ đệm tạm thời; cả hai không tự tăng throughput của etcd hay CPU.
4. **HTTP 429 cần được truy nguồn.** Phân biệt client-side throttling, APF rejection, gateway limit, timeout và 409/503.
5. **Bảo vệ control plane là mục tiêu ưu tiên.** Cấu hình FlowSchema quá rộng hoặc cấp Exempt cho client ồn ào có thể gây ảnh hưởng controller và kubelet.
6. **Đo theo từng API server instance và toàn bộ request path.** Kết hợp APF metrics với API latency, etcd, admission và ảnh hưởng workload.
7. **Thay đổi an toàn, có rollback.** Đọc trước cấu hình hiện hữu, kiểm thử trên môi trường phù hợp, review và đo SLI trước/sau.

Khi vận hành Kubernetes theo trạng thái mong muốn, API server cần đủ khả năng phục vụ cả thao tác của con người lẫn các controller tự động. Hiểu **giới hạn request, phân loại APF, concurrency seats và cơ chế queue/reject** giúp bạn xử lý quá tải có căn cứ, bảo vệ công việc quan trọng và giữ cluster hội tụ an toàn.
