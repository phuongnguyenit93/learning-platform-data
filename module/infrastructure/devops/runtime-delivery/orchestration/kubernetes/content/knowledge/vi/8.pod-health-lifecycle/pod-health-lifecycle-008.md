# Lifecycle hook và giới hạn bảo đảm của postStart hoặc preStop

## Mục tiêu học tập

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học tìm hiểu cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; đồng thời thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Ở chương **Sức khỏe và vòng đời**, bài này giải thích hai lifecycle hook ở cấp container: `postStart` và `preStop`. Đây là cơ chế để kubelet gọi một tác vụ khi container được khởi tạo hoặc chuẩn bị dừng. Chúng hữu ích để phối hợp với ứng dụng, nhưng **không phải một giao thức khởi động, shutdown hoặc đồng bộ dữ liệu có bảo đảm tuyệt đối**.

Sau bài học, bạn có thể:

- Phân biệt `postStart`, `preStop` với `startupProbe`, `readinessProbe` và `livenessProbe`.
- Mô tả thứ tự tương đối giữa khởi chạy tiến trình chính, chạy hook, gửi tín hiệu dừng và hết `terminationGracePeriodSeconds`.
- Giải thích vì sao hook cần **idempotent**, giới hạn thời gian và khả năng chịu lỗi.
- Viết manifest minh họa hook, quan sát rollout/termination và kiểm tra tình trạng bằng `kubectl`.
- Chọn cách phối hợp shutdown an toàn hơn cho ứng dụng có kết nối đang xử lý, queue, giao dịch hoặc dữ liệu quan trọng.

> **Phạm vi thực hành:** Các lệnh thay đổi Deployment chỉ chạy trên namespace của **cluster lab**. Kết quả chính xác phụ thuộc phiên bản Kubernetes, runtime, image, thời gian phản hồi của ứng dụng và trạng thái cụm. Phần ví dụ không thay thế việc kiểm thử graceful shutdown ở môi trường gần production.

## 1. Hook nằm ở đâu trong vòng đời Pod và container?

Kubernetes vận hành theo mô hình **trạng thái mong muốn**: controller tạo Pod phù hợp với `spec`; scheduler chọn node; kubelet trên node phối hợp runtime chạy container; controller và kubelet cập nhật `status`. Khi Pod bị thay thế do rollout, scale down hoặc xóa, kubelet còn phải điều phối quá trình kết thúc container.

Lifecycle hook là cấu hình **trên từng container**, trong `spec.containers[].lifecycle`, và cũng có thể áp dụng với container tương ứng ở những loại container được API hỗ trợ. Mỗi container có hook, tiến trình, probe và kết quả riêng; không tồn tại một hook `postStart`/`preStop` chung bắt buộc cho toàn Pod.

```yaml
spec:
  containers:
    - name: application
      image: nginx:1.27-alpine
      lifecycle:
        postStart:
          exec:
            command: ["/bin/sh", "-c", "echo started > /tmp/poststart-marker"]
        preStop:
          exec:
            command: ["/bin/sh", "-c", "echo terminating > /tmp/prestop-marker"]
```

Phần YAML trên chỉ minh họa vị trí trường trong Pod spec, **chưa phải manifest hoàn chỉnh**. Kubelet chịu trách nhiệm gọi hook liên quan đến sự kiện vòng đời container. Nội dung câu lệnh là tác vụ của **ứng dụng/image**, không tự có ý nghĩa đặc biệt với Kubernetes.

### 1.1. Những thành phần rất dễ nhầm

| Cơ chế | Khi nào tham gia? | Mục đích chính | Điều không được suy ra |
| --- | --- | --- | --- |
| `postStart` | Sau khi container được runtime tạo/khởi chạy | Thực hiện tác vụ tại thời điểm bắt đầu container | Không bảo đảm chạy **trước** ENTRYPOINT hoặc rằng ứng dụng đã sẵn sàng |
| `preStop` | Khi kubelet chuẩn bị chấm dứt một container **theo luồng termination có kiểm soát** | Báo ứng dụng chuẩn bị dừng, hỗ trợ drain | Không bảo đảm được chạy khi container tự thoát, node mất điện hoặc bị kill cứng |
| `startupProbe` | Trong giai đoạn khởi động, nếu khai báo | Xác nhận container đã khởi động đủ để áp các probe khác | Không chạy tác vụ chuẩn bị thay ứng dụng |
| `readinessProbe` | Trong thời gian container đang hoạt động | Xác định Pod có nên được coi là sẵn sàng nhận lưu lượng | Không chấm dứt container chỉ vì một lần readiness thất bại |
| `livenessProbe` | Trong thời gian container hoạt động, theo cấu hình | Phát hiện container cần được restart | Không xác định Pod được route traffic hay không |
| `initContainers` thông thường | Trước app container, theo thứ tự khai báo | Chuẩn bị điều kiện cần **trước khi** app chạy | Không phải hook ngắn tự động chạy lại mỗi lần app container restart |

**Đặt đúng trách nhiệm:** Nếu cần tạo một file, lấy cấu hình hoặc thực hiện bước chuẩn bị *bắt buộc trước* khi tiến trình chính chạy, hãy cân nhắc `initContainer` hoặc cơ chế startup của chính ứng dụng. Nếu cần quyết định lúc nào endpoint nhận traffic, dùng `readinessProbe` và cơ chế route phù hợp. Hook chỉ là một phần trong kế hoạch.

## 2. postStart: được gọi lúc khởi chạy, nhưng không chạy trước ENTRYPOINT một cách chắc chắn

`postStart` được kubelet gọi ngay sau khi container được khởi tạo. Tuy nhiên, **Kubernetes không bảo đảm hook chạy trước lệnh ENTRYPOINT** của container. Tiến trình chính và hook có thể bắt đầu gần như đồng thời:

```mermaid
flowchart TD
    A["Runtime khởi chạy container"] --> B["ENTRYPOINT bắt đầu chạy"]
    A --> C["Kubelet gọi postStart"]
    B --> D["Ứng dụng tự khởi tạo"]
    C --> E{"postStart kết thúc thành công?"}
    E -- "Có" --> F["Container tiếp tục vòng đời"]
    E -- "Không" --> G["Kubelet xử lý lỗi hook và chấm dứt container"]
    D --> H["Probe kiểm tra sức khỏe/sẵn sàng theo cấu hình"]
    F --> H
```

Sơ đồ có hai nhánh từ sự kiện khởi chạy để nhấn mạnh **không có thứ tự bắt buộc** giữa ENTRYPOINT và `postStart`. Việc kubelet đợi hook hoàn tất trong đường xử lý startup không có nghĩa tiến trình bên trong container chưa chạy trước đó.

### 2.1. Trường hợp dùng phù hợp

- Ghi một dấu hiệu chẩn đoán nhỏ hoặc gọi một endpoint nội bộ được thiết kế nhận sự kiện startup.
- Thực hiện một thao tác phụ trợ **an toàn khi chạy lại**, không được ứng dụng coi là điều kiện duy nhất để hoạt động đúng.
- Kích hoạt tích hợp có thời gian thực thi ngắn, xử lý retry và lỗi rõ ràng.

### 2.2. Trường hợp dễ sai

Giả sử ENTRYPOINT đọc `/config/ready.flag` ngay lập tức, còn `postStart` tạo file đó. Vì không có bảo đảm postStart đến trước ENTRYPOINT, ứng dụng có thể lỗi hoặc chạy với cấu hình chưa sẵn sàng.

**Cách thiết kế tốt hơn:** Dùng init container để chuẩn bị dữ liệu trên volume rồi hoàn thành trước khi app chạy, hoặc cho chính entrypoint kiểm tra/đợi điều kiện của nó một cách có giới hạn. Khi điều kiện sẵn sàng là trạng thái sau startup, dùng `startupProbe`/`readinessProbe` để phản ánh đúng tiến độ. Không dùng `postStart` như một “init container bí mật”.

### 2.3. Khi postStart thất bại

Nếu hook `postStart` lỗi (ví dụ command không tồn tại, exit code khác 0 hoặc request HTTP thất bại), kubelet ghi nhận lỗi hook và **chấm dứt container** theo hành vi vòng đời. Container/Pod có thể được restart tùy `restartPolicy` của Pod và controller liên quan.

Ví dụ một hook cố gọi `/bin/sh` trong image tối giản **không chứa shell** sẽ thất bại, dù ứng dụng chính chạy được. `kubectl get pods` có thể cho thấy restart count tăng; để tìm nguyên nhân, kiểm tra Events và chi tiết container thay vì chỉ đọc log của ENTRYPOINT.

## 3. preStop: cơ hội xử lý trước khi runtime gửi tín hiệu dừng

Khi kubelet bắt đầu **termination có kiểm soát** cho container, `preStop` được gọi nếu đã cấu hình và thời gian grace còn cho phép. Với quy trình thông thường:

1. Pod được yêu cầu xóa hoặc controller đưa Pod vào quá trình kết thúc; Kubernetes API thể hiện thời điểm/ý định xóa, thường qua `metadata.deletionTimestamp`.
2. Kubelet bắt đầu thời gian cho phép dừng, với ngân sách từ `terminationGracePeriodSeconds`.
3. Kubelet gọi `preStop` của container, nếu có và phù hợp. Hook cần **kết thúc** thì quy trình thông thường mới chuyển sang gửi tín hiệu dừng cho tiến trình chính.
4. Runtime gửi tín hiệu dừng cho tiến trình của container, thường là `SIGTERM` theo cơ chế image/runtime và cấu hình liên quan.
5. Ứng dụng tự đóng listener, ngừng nhận công việc mới, hoàn tất hoặc chuyển giao công việc đang xử lý, rồi thoát.
6. Nếu container chưa kết thúc trước khi hết thời gian grace, runtime/kubelet có thể **buộc dừng** tiến trình, thường bằng `SIGKILL`.

### 3.1. Grace period bắt đầu **trước** khi preStop chạy

Đây là điểm đặc biệt quan trọng: thời gian dùng cho `preStop` **được tính trong cùng ngân sách** `terminationGracePeriodSeconds` của Pod. Kubernetes không cấp thêm một khoảng grace mới sau khi hook hoàn tất.

```text
Ví dụ terminationGracePeriodSeconds: 30

T=0s         Bắt đầu termination; bắt đầu đếm grace period
T=0..8s      preStop chạy, tạo dấu draining, chờ ngắn để giảm lưu lượng
T≈8s         Nếu hook kết thúc, runtime gửi tín hiệu dừng
T=8..30s     Ứng dụng còn ~22s cho các thao tác shutdown
T≈30s        Nếu chưa thoát, kubelet/runtime có thể buộc dừng
```

Các mốc `8s`/`30s` chỉ là mô phỏng, **không phải thời gian bảo đảm**. Kubelet có thể xin một phần gia hạn ngắn trong một số trường hợp preStop còn chạy khi grace hết hạn, nhưng **không được thiết kế phụ thuộc** vào phần gia hạn này.

Nếu cấu hình `preStop` chạy `sleep 25` với grace chỉ `20s`, thời gian dành cho ứng dụng xử lý `SIGTERM` có thể gần như bằng không. Một hook “chờ cho an toàn” quá dài thực tế có thể khiến shutdown **kém an toàn hơn**.

### 3.2. preStop không phải một cam kết sẽ luôn được gọi

Những tình huống cần phân biệt:

| Tình huống | Có thể mong đợi gì? | Giới hạn |
| --- | --- | --- |
| `kubectl delete pod` với grace period dương và kubelet hoạt động | Kubelet thường có cơ hội gọi `preStop` rồi dừng container | Kết nối node, timeout, script lỗi và tiến trình treo vẫn ảnh hưởng |
| Deployment scale down hoặc rolling update | Pod cũ đi vào quy trình kết thúc; `preStop` có thể được gọi | Không bảo đảm hệ thống mạng đã ngừng mọi kết nối đến Pod |
| Pod bị evict có kiểm soát | Kubelet có thể chạy quy trình termination theo thời gian được cấp | Thời gian grace thực tế có thể bị giới hạn bởi chính sách eviction |
| Container tự kết thúc | Hook `preStop` không được dùng như callback “sau khi app exit” | Không nên dựa vào hook để ghi nhận một Job đã hoàn thành |
| Node mất nguồn, kernel panic, runtime hỏng hoặc kill cứng | Hook có thể không có cơ hội thực thi | Không thể dựa vào hook để bảo toàn dữ liệu duy nhất |
| Force deletion hoặc `grace-period=0` | Không có thời gian cần thiết để trông chờ hook hoàn tất | Có thể loại object khỏi API trước khi tiến trình trên node thật sự dừng |

**Quy tắc thiết kế:** `preStop` là **cơ hội phối hợp shutdown tốt nhất có thể trong một sự kiện bình thường**, không phải transaction commit, không phải callback chắc chắn và không thể thay thế log/dữ liệu bền vững.

## 4. Hook chạy bằng cách nào?

Các hành động lifecycle phổ biến gồm `exec` và `httpGet`. Một số phiên bản còn hỗ trợ hành động `sleep` ở mức API; cần kiểm tra phiên bản/tính năng nếu muốn dùng. Để ví dụ có thể sử dụng trên nhiều cluster, bài này tập trung vào `exec`.

### 4.1. exec: chạy lệnh trong container

```yaml
lifecycle:
  postStart:
    exec:
      command:
        - /bin/sh
        - -c
        - echo "container started" > /tmp/started
  preStop:
    exec:
      command:
        - /bin/sh
        - -c
        - echo "draining" > /tmp/draining; sleep 5
```

Lệnh `exec` được thực thi **trong môi trường container**, phụ thuộc chương trình tồn tại trong image, UID/GID, filesystem mount, permission và tài nguyên còn lại của container. Không mặc định có `bash`, `curl` hoặc thậm chí `/bin/sh` trong image distroless.

Vì hook chạy khi container đang khởi động hoặc kết thúc, một câu lệnh gọi mạng, đọc Secret hay ghi volume có thể lỗi đúng lúc hệ thống đang không ổn định. Cần tránh network call bắt buộc đến dịch vụ không đáng tin, vòng chờ không giới hạn và tác vụ tải nặng.

### 4.2. httpGet: kubelet gọi một HTTP endpoint

```yaml
lifecycle:
  preStop:
    httpGet:
      path: /internal/drain
      port: 8080
      scheme: HTTP
```

Khi cấu hình kiểu này, kubelet thực hiện HTTP request tới endpoint chỉ định trong ngữ cảnh mạng thích hợp. Ứng dụng phải thực sự cung cấp endpoint đó và trả kết quả được kubelet coi là thành công. Nếu app chưa lắng nghe, port sai, endpoint trả lỗi hoặc network path gặp sự cố, hook có thể thất bại.

`httpGet` trong **lifecycle hook** không đồng nghĩa `httpGet` trong **readinessProbe**:

- Hook dùng để **yêu cầu một hành động** tại sự kiện lifecycle.
- Probe dùng để **đánh giá trạng thái** nhiều lần theo lịch kiểm tra.

Ví dụ `/internal/drain` có thể chuyển ứng dụng sang chế độ từ chối công việc mới, còn `/ready` chỉ trả lời rằng ứng dụng đã sẵn sàng nhận traffic hay chưa. Phải định nghĩa và bảo vệ các endpoint này phù hợp.

### 4.3. Hành động nào không nên gửi cho hook?

- Cập nhật database theo kiểu “chắc chắn chỉ một lần” mà không có idempotency key.
- Xác nhận đã xử lý message từ queue khi kết quả xử lý chưa được lưu bền vững.
- Gọi API ngoài cluster mà không có timeout rồi chờ vô hạn.
- Thực hiện các tác vụ thay đổi RBAC, node hoặc cluster để “dọn dẹp” khi container dừng.
- Ghi dữ liệu duy nhất vào `emptyDir` hoặc filesystem container rồi giả định dữ liệu còn sau khi Pod bị xóa.

Hook nên **nhỏ, có giới hạn, lặp lại an toàn và có thể quan sát lỗi**.

## 5. Các giới hạn bảo đảm cần hiểu trước khi dùng

### 5.1. Không có bảo đảm exactly-once

Kubernetes hướng tới việc phát lifecycle hook khi có sự kiện tương ứng, nhưng không nên giả định “một sự kiện = một lần thực thi duy nhất”. Trong một số tình huống hiếm như kubelet khởi động lại khi đang xử lý hook, hook có thể được gọi **hơn một lần**. Khi container được tạo lại, `postStart` cũng có thể được gọi lại cho lần khởi chạy mới.

Vì thế, ví dụ `postStart` gửi “đăng ký phiên” hoặc `preStop` gửi “đóng phiên” phải chịu được thực thi trùng lặp. Sử dụng idempotency key, thao tác upsert, trạng thái bền vững hoặc kiểm tra đã thực hiện theo nghiệp vụ, thay vì đếm mỗi hook như một giao dịch độc nhất.

### 5.2. Không có bảo đảm hook được chạy trong mọi failure mode

Khi mất node, OOM/killed đột ngột, mất kết nối runtime hoặc force deletion, kubelet có thể không chạy được hook. Về mặt thiết kế hệ thống, **không được lấy `preStop` làm nơi duy nhất flush dữ liệu quan trọng**. Ứng dụng phải bảo đảm checkpoint/commit/ack theo giao thức riêng và chịu được restart không sạch.

### 5.3. Không có bảo đảm hoàn tất trước deadline

Một `preStop` chạy lâu làm giảm thời gian xử lý SIGTERM của ứng dụng, như ví dụ ở phần 3.1. Khi hết grace period, container có thể bị dừng cưỡng bức dù hook hay ứng dụng chưa hoàn tất. Với `postStart`, hook lỗi có thể khiến container bị chấm dứt, tạo vòng restart làm chậm rollout.

### 5.4. Không có bảo đảm traffic đã được drain hoàn toàn

Pod ở trạng thái terminating thường được cập nhật trong EndpointSlice để endpoint không còn được coi là ready cho lưu lượng thông thường. Tuy vậy:

- Cập nhật EndpointSlice, kube-proxy/dataplane, gateway/Ingress và client **không đồng bộ tức thời**.
- Kết nối TCP/HTTP keep-alive đang tồn tại có thể còn gửi hoặc nhận dữ liệu.
- Client có thể cache DNS, giữ kết nối hoặc truy cập trực tiếp Pod IP.
- Một số controller, proxy và load balancer bên ngoài có chu kỳ drain riêng.

Do đó, `sleep` trong `preStop` có thể giúp tạo khoảng đệm khi thành phần mạng hội tụ nhưng **không chứng minh** rằng không còn request đang bay. Ứng dụng cần có chiến lược từ chối công việc mới, hoàn tất request đã nhận, kết hợp retries ở client và kiểm thử tình huống rollout thật.

### 5.5. Không có bảo đảm thứ tự giữa các app container tùy ý

Hai container thường trong cùng Pod, mỗi container có `preStop` riêng, **không có một thứ tự tuần tự tổng quát** chỉ nhờ vị trí trong mảng `containers`. Nếu ứng dụng chính phụ thuộc sidecar proxy/log collector, cần thiết kế phụ thuộc và shutdown phù hợp; với cluster hỗ trợ **native sidecar** (`initContainers[]` có `restartPolicy: Always`), Kubernetes có ngữ nghĩa thứ tự dừng sidecar riêng, nhưng điều đó vẫn không thay thế bảo đảm dữ liệu của ứng dụng.

## 6. Phối hợp với readiness, Service, Deployment và SIGTERM

Một giải pháp shutdown an toàn thường cần các lớp làm việc cùng nhau, mỗi lớp đảm nhiệm một phần:

```mermaid
flowchart TD
    A["Deployment rollout / scale down / yêu cầu xóa Pod"] --> B["Pod có deletionTimestamp; bắt đầu grace period"]
    B --> C["EndpointSlice phản ánh terminating/not-ready; dataplane cập nhật bất đồng bộ"]
    B --> D["Kubelet gọi preStop nếu có thể"]
    D --> E["Ứng dụng đánh dấu draining hoặc chờ ngắn có giới hạn"]
    E --> F["preStop kết thúc; runtime gửi SIGTERM"]
    F --> G{"Ứng dụng đã thoát sạch?"}
    G -- "Có" --> H["Container dừng; Pod được thu hồi"]
    G -- "Không, grace hết" --> I["Runtime có thể buộc dừng container"]
```

### 6.1. Đừng dùng preStop thay cho xử lý SIGTERM

Ứng dụng nên tự xử lý tín hiệu dừng theo ngữ nghĩa nghiệp vụ:

1. Đánh dấu **không nhận công việc mới**, bảo đảm readiness phản ánh trạng thái mới khi có thể.
2. Dừng tiếp nhận kết nối mới hoặc ngừng lấy thêm message từ queue.
3. Hoàn tất request/in-flight message, ghi checkpoint hoặc commit với thời hạn hợp lý.
4. Flush trạng thái có thể mất nhưng không dựa vào hook làm nguồn bảo đảm duy nhất.
5. Thoát với mã phản ánh trạng thái thích hợp để controller quan sát.

Nếu tiến trình chính không forward/xử lý `SIGTERM` đúng (ví dụ shell wrapper không `exec` tiến trình ứng dụng), việc shutdown có thể kết thúc bằng SIGKILL. Đây là vấn đề của entrypoint và xử lý tín hiệu, **không thể chữa chỉ bằng một preStop hook**.

### 6.2. Readiness chủ động hỗ trợ ngừng nhận request

Ứng dụng có thể dùng một biến trạng thái `draining`: khi nhận yêu cầu drain hoặc SIGTERM, readiness endpoint trả “not ready” và app ngừng nhận công việc mới. Kubernetes và các proxy liên quan cần thời gian phản ánh điều kiện này. Không nên biến readiness thành endpoint thực hiện thay đổi có tác dụng phụ; hook có thể gọi endpoint quản trị `/drain`, còn probe `/ready` chỉ **đọc** trạng thái.

**Giới hạn:** Pod đang terminating còn có cơ chế cập nhật endpoint riêng; readiness chuyển False chỉ là một tín hiệu, không phải hợp đồng chặn mọi client tức thì. Cần thiết kế client retry, idempotency và timeout phù hợp khi kết nối bị ngắt.

### 6.3. Deployment settings hỗ trợ khả dụng, nhưng không giải quyết mọi thứ

`strategy.rollingUpdate.maxSurge` và `maxUnavailable` ảnh hưởng số replica được tạo/dừng trong rollout. `minReadySeconds` yêu cầu Pod Ready ổn định một khoảng thời gian mới được tính là available. `PodDisruptionBudget` có thể giới hạn một số loại gián đoạn chủ động qua Eviction API, nhưng **không bảo vệ khỏi tất cả lần xóa, rollout, lỗi node hoặc force deletion**.

Một rollout thành công là tín hiệu controller đã đạt tiêu chí cập nhật; vẫn cần quan sát tỷ lệ lỗi, request đang xử lý và hành vi kết nối để đánh giá **zero/minimal downtime**. Các cấu hình trên kết hợp với xử lý termination an toàn, chứ không thay thế cho nhau.

## 7. Thực hành: postStart đánh dấu, preStop drain có giới hạn

Thí nghiệm này tạo một Deployment đơn giản có **hai replica NGINX**, một volume `emptyDir` để ghi dấu thời điểm hook, và readiness probe kiểm tra endpoint HTTP lẫn trạng thái draining.

### 7.1. Tạo namespace và manifest

Tạo file `lifecycle-hooks-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: hook-demo
  labels:
    app: hook-demo
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: hook-demo
  template:
    metadata:
      labels:
        app: hook-demo
    spec:
      terminationGracePeriodSeconds: 30
      volumes:
        - name: lifecycle-state
          emptyDir: {}
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - name: http
              containerPort: 80
          volumeMounts:
            - name: lifecycle-state
              mountPath: /hooks
          lifecycle:
            postStart:
              exec:
                command:
                  - /bin/sh
                  - -c
                  - date -u > /hooks/poststart-at.txt
            preStop:
              exec:
                command:
                  - /bin/sh
                  - -c
                  - date -u > /hooks/prestop-at.txt; touch /hooks/draining; sleep 8
          readinessProbe:
            exec:
              command:
                - /bin/sh
                - -c
                - test ! -f /hooks/draining && wget -q -O /dev/null http://127.0.0.1:80/
            periodSeconds: 2
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
```

**Giải thích chủ ý của manifest:**

- `postStart` chỉ ghi timestamp lên volume để quan sát; app không cần file đó để start. Vì vậy không phát sinh phụ thuộc khởi động sai chiều.
- `preStop` tạo `/hooks/draining` rồi chờ **8 giây** trước khi quay về. Đây là *đệm minh họa*, không phải chiến lược drain đầy đủ cho production.
- Readiness probe trả thất bại nếu marker `draining` tồn tại; đồng thời kiểm tra NGINX đã trả lời HTTP. Khi preStop tạo marker, readiness có thể chuyển False nếu kubelet còn đủ thời gian kiểm tra.
- Grace period **30 giây** bao gồm thời gian của hook và phần còn lại cho quá trình dừng NGINX. Trong hệ thống thật, chọn các mốc sau khi đo request duration, network propagation và thời gian shutdown.
- `emptyDir` chỉ dùng để quan sát khi Pod còn sống; khi Pod bị xóa, các marker **không phải dữ liệu bền vững**.

Áp dụng trên cluster lab:

```bash
kubectl create namespace lifecycle-lab
kubectl apply -n lifecycle-lab -f lifecycle-hooks-demo.yaml
kubectl rollout status deployment/hook-demo \
  -n lifecycle-lab --timeout=180s

kubectl get deployment,replicaset,pods -n lifecycle-lab -o wide
kubectl get pods -n lifecycle-lab -l app=hook-demo --show-labels
```

Nếu chưa đạt `2/2` replica Ready, xem `kubectl describe pod`, sự kiện `FailedScheduling`/image pull, probe và quyền ghi `/hooks`. Đừng bắt đầu thí nghiệm shutdown khi cluster còn lỗi startup chưa được giải quyết.

### 7.2. Quan sát postStart

Lấy tên một Pod đang chạy rồi đọc dấu ghi khi postStart đã được gọi:

```bash
kubectl get pods -n lifecycle-lab -l app=hook-demo
kubectl exec -n lifecycle-lab POD_NAME -c web -- \
  cat /hooks/poststart-at.txt

kubectl describe pod POD_NAME -n lifecycle-lab
```

Thay `POD_NAME` bằng một tên thực tế từ output. File chứng minh hook đã chạy **trong lần khởi chạy này**, không chứng minh thứ tự hook và ENTRYPOINT hoặc bảo đảm hook sẽ chạy trong mọi tình huống lỗi.

### 7.3. Quan sát preStop khi rolling restart

Mở **Terminal A** để quan sát thay đổi Pod:

```bash
kubectl get pods -n lifecycle-lab -l app=hook-demo \
  -w -o wide
```

Trong **Terminal B**, chạy:

```bash
kubectl rollout restart deployment/hook-demo -n lifecycle-lab
kubectl rollout status deployment/hook-demo \
  -n lifecycle-lab --timeout=180s
kubectl get events -n lifecycle-lab \
  --sort-by=.metadata.creationTimestamp
```

Khi rollout, Pod cũ bước vào trạng thái terminating và Pod mới được tạo theo chính sách rollout. Với hook đang hoạt động, bạn có thể quan sát khoảng chờ trước khi Pod cũ biến mất. Trong một cửa sổ ngắn, nếu container cũ còn chạy và `kubectl exec` còn được phép, có thể kiểm tra `/hooks/prestop-at.txt` và `/hooks/draining`, nhưng **không bảo đảm kịp** vì Pod đang bị dừng.

Lưu ý:

- `kubectl get pods -w` chỉ cho thấy biến đổi trạng thái API, không bảo đảm mọi bước nội bộ của kubelet đều hiện thành dòng riêng.
- Một Pod cũ có thể tiếp tục ở trạng thái terminating sau khi Pod thay thế Ready; đó không nhất thiết là lỗi rollout.
- Kết thúc phiên watch bằng **Ctrl+C**. Không chạy `--force --grace-period=0` để “tăng tốc demo”, vì sẽ bỏ qua mục tiêu quan sát shutdown có kiểm soát.

### 7.4. Dọn tài nguyên

```bash
kubectl delete -n lifecycle-lab -f lifecycle-hooks-demo.yaml
kubectl delete namespace lifecycle-lab
```

**Chỉ xóa namespace nếu chính bạn đã tạo riêng cho bài lab** và chắc chắn không có tài nguyên cần giữ. Xóa namespace có thể xóa toàn bộ tài nguyên namespaced ở đó; trên production, việc xóa Deployment/namespace phải qua quy trình thay đổi có kiểm soát.

## 8. Ví dụ sai và hướng sửa

### 8.1. postStart tạo file bắt buộc mà app đọc ngay

```yaml
# Ý tưởng lỗi: app có thể đọc /shared/config.json trước khi hook tạo xong
containers:
  - name: app
    image: example.invalid/app:demo
    lifecycle:
      postStart:
        exec:
          command: ["/bin/sh", "-c", "generate-config > /shared/config.json"]
```

Đoạn này là **phần YAML minh họa, không phải manifest chạy được**. Do hook không được bảo đảm chạy trước ENTRYPOINT, hãy chuyển bước sinh file vào **init container** hoặc cơ chế startup của app. Nếu file được lấy từ ConfigMap/Secret/CSI, cần thiết kế tham chiếu và kiểm tra tính sẵn sàng đúng chức năng.

### 8.2. preStop ngủ lâu hơn grace period

```yaml
spec:
  terminationGracePeriodSeconds: 15
  containers:
    - name: app
      image: nginx:1.27-alpine
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 30"]
```

Tác vụ này có thể dùng hết ngân sách 15 giây và khiến app hầu như không còn thời gian xử lý SIGTERM. Giải pháp là **giảm thời gian hook**, xây dựng cơ chế ứng dụng tự drain và chọn grace period dựa trên đo đạc. Không giải quyết bằng cách tăng thời gian chờ vô hạn.

### 8.3. preStop phụ thuộc duy nhất vào HTTP của dịch vụ khác

Nếu hook thực hiện request đến một API bên ngoài mà API đó đang lỗi, hook có thể thất bại hoặc treo khi cluster chuẩn bị shutdown. Trong môi trường production nên ưu tiên cập nhật trạng thái cục bộ, giới hạn timeout và xử lý retry ở tầng dữ liệu/ứng dụng. Không đặt việc xác nhận commit quan trọng vào một lần gọi mạng không có bảo đảm.

### 8.4. preStop gọi ngắt ứng dụng ngay, sau đó sleep

Ví dụ `kill -TERM 1; sleep 10` bên trong preStop có thể dừng tiến trình chính trước khi kubelet tự gửi tín hiệu và làm quá trình dừng không diễn ra theo giả định. Nếu cần signal sớm, phải hiểu ngữ nghĩa runtime/entrypoint, sự kiện container kết thúc và race giữa hook với kubelet; phần lớn trường hợp nên để **ứng dụng cung cấp drain endpoint** hoặc để kubelet gửi TERM đúng luồng, thay vì tự kill PID 1 một cách tùy tiện.

## 9. Chẩn đoán sự cố lifecycle hook

Đầu tiên xác nhận container đang gặp lỗi ở **startup**, **readiness**, hay **termination**:

```bash
kubectl get pods -n NAMESPACE -o wide
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get pod POD_NAME -n NAMESPACE -o yaml
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
kubectl logs POD_NAME -n NAMESPACE -c CONTAINER_NAME --tail=100
```

Lưu ý **stdout/stderr của exec lifecycle hook không nhất thiết xuất hiện trong `kubectl logs`** của tiến trình ứng dụng. Dùng Events do kubelet ghi, marker/log được thiết kế riêng và công cụ quan sát phù hợp để tìm kết quả hook. Đừng suy ra hook chưa chạy chỉ vì không thấy dòng log trong log chính của container.

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng điều tra |
| --- | --- | --- |
| Pod liên tục restart ngay sau khi tạo | `postStart` lỗi command, quyền ghi, HTTP request hoặc timeout | `kubectl describe pod`, Events, image có shell/command không, restart count |
| Pod Running nhưng chưa Ready | Readiness probe sai hoặc app chưa khởi động | Probe, cổng/đường dẫn, log và trạng thái container; đừng quy mọi lỗi cho postStart |
| Pod kẹt ở `Terminating` | `preStop` chạy lâu, app không xử lý TERM, volume/network/runtime chậm | `deletionTimestamp`, grace period, Events, log kubelet và tiến trình nếu có quyền |
| Pod bị kill trước khi flush xong | Grace quá ngắn hoặc hook chiếm hết thời gian, node mất liên lạc | Tính lại ngân sách thời gian, xử lý signal, cơ chế dữ liệu bền vững |
| Có request lỗi trong rolling update | Endpoint cập nhật chưa hội tụ, connection reuse, app đóng socket sớm | Readiness/draining, client retry, Ingress/LB, thời gian request và rollout strategy |
| Hook hoạt động một lần rồi không còn dấu | Pod đã thay thế, `emptyDir` bị hủy, hoặc status/Events đã hết vòng đời | Quan sát trong lúc Pod còn chạy, đẩy log/metrics ra hệ thống bên ngoài |
| preStop dùng `httpGet` thất bại | Sai port, path, không có listener hoặc mạng bị gián đoạn | Kiểm tra endpoint của app, readiness và cấu hình HTTP hook |
| Hook bị gọi lặp | Restart/retry/kubelet xử lý lại sự kiện | Thiết kế idempotent; đối chiếu container ID, restartCount và sự kiện |

### 9.1. Đọc trường liên quan trong Pod YAML

```bash
# Cấu hình hook và grace period
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{.spec.terminationGracePeriodSeconds}{"\n"}'

kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.lifecycle}{"\n"}{end}'

# Trạng thái container và số lần restart
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.restartCount}{"\t"}{.state}{"\n"}{end}'

# Pod đang được yêu cầu xóa hay chưa?
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{.metadata.deletionTimestamp}{"\n"}'
```

Nếu Pod đã bị xóa khỏi API, các lệnh `get pod` sẽ không còn tìm được nó. Khi cần điều tra lịch sử termination, phải thu thập logs/events/metrics tập trung, audit hoặc telemetry từ trước.

### 9.2. Vì sao hook lỗi không đồng nghĩa lỗi Kubernetes scheduler?

Scheduler chỉ có trách nhiệm chọn node cho Pod cần lập lịch. Hook được **kubelet** gọi trên node sau khi container được tạo hoặc trong lúc kết thúc. Nếu `spec.nodeName` đã có và Pod gặp `FailedPostStartHook`/`FailedPreStopHook` (tên event thực tế tùy phiên bản), trọng tâm là **kubelet, runtime, image, lệnh hook và ứng dụng**, không phải tìm cách sửa nodeAffinity để “chữa” hook.

Ngược lại, Pod chưa có node và đang `Pending` do `FailedScheduling` thì hook chưa có cơ hội chạy. Cần xử lý requests, taints/tolerations, affinity, topology hoặc capacity trước.

## 10. Nguyên tắc thiết kế và vận hành an toàn

1. **Chỉ thêm hook khi có nhu cầu rõ.** Hành vi startup/shutdown thiết yếu nên do ứng dụng/entrypoint/worker protocol chịu trách nhiệm, không phó thác hoàn toàn cho hook.
2. **Đừng phụ thuộc thứ tự postStart và ENTRYPOINT.** Dùng init container hoặc kiểm tra điều kiện của app cho bước chuẩn bị bắt buộc trước khi bắt đầu.
3. **Giới hạn độ dài preStop.** Tính toàn bộ hook, propagation delay và ứng dụng shutdown trong `terminationGracePeriodSeconds`; đo trên hệ thống thật.
4. **Xử lý SIGTERM trong tiến trình chính.** Dừng nhận việc mới, xử lý công việc dở dang, ghi nhận trạng thái bền vững và thoát có kiểm soát.
5. **Thiết kế idempotent.** Hook có thể không chạy hoặc chạy hơn một lần; thao tác có tác dụng phụ phải chịu được lặp lại và phục hồi.
6. **Phối hợp readiness và dataplane.** Giảm lưu lượng bằng trạng thái draining nhưng tính đến gateway, client keep-alive, endpoint propagation và retry.
7. **Dùng quyền tối thiểu.** Không cấp cluster-admin, hostPath hoặc Secret không cần thiết cho container chỉ để hook hoạt động.
8. **Quan sát lỗi hook độc lập.** Đọc Events/kubelet, có metric/log phù hợp; không dựa vào `kubectl logs` như nguồn duy nhất.
9. **Thử cả failure mode.** Ngoài rollout bình thường, thử terminate khi request dài, hook fail, container restart, node bị gián đoạn và client retry.
10. **Tách trách nhiệm dữ liệu bền vững.** Không đặt commit giao dịch, queue ACK hay backup dữ liệu duy nhất vào một lần preStop.

## 11. Câu hỏi tự kiểm tra

1. Vì sao việc `postStart` tạo file không bảo đảm ENTRYPOINT sẽ nhìn thấy file trước khi chạy?
2. Một container có `startupProbe` thành công có đồng nghĩa Pod đã `Ready=True` không?
3. Khi Pod có `terminationGracePeriodSeconds: 30` và `preStop` mất 20 giây, ứng dụng còn khoảng bao lâu để xử lý SIGTERM?
4. Vì sao `preStop` không được dùng làm nơi duy nhất để commit kết quả giao dịch hoặc ACK message?
5. Nếu Pod có hai container thường và cả hai có preStop, Kubernetes có bảo đảm hook của container thứ hai luôn chạy sau container đầu tiên không?
6. Tại sao Pod đang terminating vẫn có thể nhận request qua kết nối đã tồn tại?
7. Khi `postStart` gọi `/bin/sh` trong image distroless không có shell, điều gì có thể xảy ra?
8. `httpGet` trong `preStop` khác `httpGet` trong `readinessProbe` thế nào?
9. Khi muốn tìm lỗi hook, vì sao phải xem `kubectl describe pod`/Events, ngoài `kubectl logs`?
10. Một Deployment báo rollout thành công có đủ để khẳng định không có request nào lỗi trong lúc thay Pod không?

**Gợi ý trả lời:** (1) không có thứ tự bảo đảm; (2) không, startup chỉ xác nhận giai đoạn khởi tạo và readiness là điều kiện khác; (3) khoảng 10 giây trong mô hình đơn giản, có thể ít hơn bởi overhead; (4) hook không chắc được chạy/hoàn tất hoặc chỉ chạy một lần; (5) không; (6) endpoint/gateway/client hội tụ bất đồng bộ và kết nối có thể được tái sử dụng; (7) hook thất bại, kubelet có thể chấm dứt/restart container; (8) một bên yêu cầu hành động, bên kia đánh giá trạng thái; (9) output hook không nhất thiết nằm trong app logs; (10) không, cần kiểm tra traffic và hành vi ứng dụng.

## Tổng kết

`postStart` và `preStop` là **container lifecycle hooks do kubelet điều phối**. `postStart` được gọi ở giai đoạn khởi tạo container nhưng **không có bảo đảm chạy trước ENTRYPOINT**. `preStop` được gọi trong quá trình termination có kiểm soát nhưng **không chắc chắn thực thi ở mọi trường hợp**, và thời gian chạy của nó nằm **trong** `terminationGracePeriodSeconds`.

Vì hook có thể thất bại, lặp lại, bỏ lỡ do sự cố hoặc không hoàn tất trước khi container bị buộc dừng, cách thiết kế an toàn là phối hợp **idempotency, xử lý SIGTERM, readiness, traffic draining, timeout và lưu dữ liệu bền vững**. Khi triển khai hoặc khắc phục sự cố, hãy phân biệt rõ trách nhiệm của controller, scheduler, kubelet và runtime; đo đạc kết quả trên workload thật thay vì coi hook là cam kết zero-downtime.
