# Xử lý SIGTERM, thời gian kết thúc và terminationGracePeriodSeconds

Giả sử một API đang xử lý yêu cầu thanh toán mất 10 giây. Đúng lúc đó, bạn triển khai phiên bản mới bằng Deployment. Kubernetes cần dừng Pod phiên bản cũ để nhường chỗ cho Pod mới. Nếu tiến trình bị dừng ngay lập tức, yêu cầu đang xử lý có thể đứt giữa chừng, kết nối bị cắt và tác vụ chưa kịp xác nhận kết quả. Nếu Pod cứ chờ vô thời hạn, quá trình cập nhật lại không thể hoàn thành.

**Graceful shutdown** giải quyết sự cân bằng đó: ứng dụng nhận thông báo sắp kết thúc, ngừng nhận công việc mới, hoàn thành hoặc bàn giao công việc đang chạy, giải phóng tài nguyên, rồi thoát trong thời hạn cho phép. Trong Kubernetes trên Linux, cơ chế phổ biến là gửi tín hiệu **`SIGTERM`** trước khi cưỡng bức dừng bằng **`SIGKILL`** khi hết thời gian chờ.

Bài học thuộc chương **Sức khỏe và vòng đời**, kết nối cơ chế Pod/Container với Deployment rollout, Service networking, scheduling, lưu trữ, giám sát và vận hành workload theo **trạng thái mong muốn**. Trọng tâm là hiểu chính xác **ai gửi tín hiệu, lúc nào, còn bao nhiêu thời gian và ứng dụng phải làm gì**.

Sau bài này, bạn có thể:

- Giải thích sự khác nhau giữa `SIGTERM`, `SIGKILL`, exit code và trạng thái Pod `Terminating`.
- Mô tả luồng kết thúc Pod: yêu cầu xóa, endpoint ngừng nhận kết nối mới, `preStop`, tín hiệu dừng, hết grace period và cưỡng bức kết thúc.
- Đọc và chọn `terminationGracePeriodSeconds` theo thời gian xử lý yêu cầu, hook và dọn tài nguyên.
- Thiết kế handler SIGTERM để drain request, đóng kết nối và bàn giao công việc mà không làm mất dữ liệu.
- Thực hành quan sát tín hiệu với một Pod BusyBox, đối chiếu log trước/sau khi xóa Pod.
- Phân biệt lỗi shutdown của ứng dụng với lỗi kubelet, readiness, endpoint propagation, rollout hay node mất kết nối.

## 1. SIGTERM và SIGKILL là gì?

Trên hệ điều hành Linux, **signal** là cơ chế thông báo một sự kiện tới tiến trình. Hai tín hiệu quan trọng khi Kubernetes kết thúc container:

| Tín hiệu | Giá trị phổ biến trên Linux | Ý nghĩa | Tiến trình có xử lý được không? |
| --- | --- | --- | --- |
| `SIGTERM` | 15 | Đề nghị tiến trình kết thúc có kiểm soát | **Có**: ứng dụng có thể đăng ký handler, dọn dẹp rồi tự thoát |
| `SIGKILL` | 9 | Hệ điều hành buộc tiến trình ngừng ngay | **Không**: không thể bắt, bỏ qua hoặc trì hoãn bằng signal handler |

Ví dụ, ứng dụng có thể nhận `SIGTERM` và thực hiện lần lượt:

1. Đánh dấu **đang shutdown**.
2. Ngừng chấp nhận yêu cầu hoặc công việc mới.
3. Chờ các yêu cầu đang xử lý kết thúc trong giới hạn thời gian.
4. Flush buffer, commit/rollback giao dịch phù hợp, đóng connection pool và giải phóng tài nguyên.
5. Thoát với trạng thái phù hợp trước khi bị buộc dừng.

Kubernetes **không tự biết nghiệp vụ nào đã hoàn tất**. Kubelet có thể gửi tín hiệu và chờ; logic graceful shutdown thực sự phải được ứng dụng hoặc runtime ứng dụng hiện thực.

### 1.1. Tín hiệu được gửi tới tiến trình nào?

Thông thường container runtime gửi tín hiệu dừng tới **tiến trình chính của container**, thường là **PID 1 bên trong PID namespace của container**. Vì vậy cách viết entrypoint rất quan trọng:

~~~dockerfile
# Dạng exec: ứng dụng là tiến trình chính
ENTRYPOINT ["/app/server"]
~~~

Với dạng shell:

~~~dockerfile
# Cần hiểu shell có chuyển tiếp tín hiệu hay không
ENTRYPOINT /app/server
~~~

Nếu shell đứng làm PID 1 rồi khởi chạy ứng dụng như tiến trình con nhưng không chuyển tiếp signal, ứng dụng có thể **không nhận SIGTERM trực tiếp**. Khi cần wrapper shell chỉ để chuẩn bị môi trường, thường nên dùng `exec`:

~~~sh
#!/bin/sh
set -e
# Chuẩn bị biến môi trường/cấu hình nếu cần.
exec /app/server
~~~

`exec` thay thế shell bằng tiến trình ứng dụng để ứng dụng trở thành PID 1 và nhận tín hiệu trực tiếp. Nếu wrapper cần xử lý shutdown riêng, phải triển khai trap/forward signal và `wait` đúng, đồng thời quản lý tiến trình con. Trên Linux, PID 1 còn có đặc điểm xử lý tín hiệu mặc định khác tiến trình bình thường, nên **không** nên giả định ứng dụng không có handler sẽ luôn kết thúc như ý muốn.

**Phạm vi:** mô tả trong bài dùng Linux container và luồng tín hiệu thông thường. Image có thể định nghĩa tín hiệu dừng riêng bằng `STOPSIGNAL`, còn một số phiên bản Kubernetes hỗ trợ tùy chọn tín hiệu dừng theo cấu hình vòng đời. Cần kiểm tra image, runtime và phiên bản cluster nếu phụ thuộc vào một tín hiệu cụ thể. Container Windows có cơ chế kết thúc khác, không nên áp nguyên văn quy tắc signal POSIX.

### 1.2. SIGTERM khác lỗi crash và OOM

Container có thể kết thúc vì nhiều lý do:

| Hiện tượng | Có thể xảy ra gì? | Cần kiểm chứng |
| --- | --- | --- |
| Pod được xóa có grace period | Kubelet yêu cầu container kết thúc bằng tín hiệu dừng | `deletionTimestamp`, Events, log ứng dụng |
| Ứng dụng tự crash | Tiến trình thoát với exit code lỗi | Log, `lastState.terminated`, stack trace |
| Memory vượt hạn mức | Container có thể bị OOM kill | Reason `OOMKilled`, usage/limit, Events |
| Grace period hết | Runtime có thể buộc tiến trình dừng bằng SIGKILL | Thời điểm TERM/KILL, giới hạn grace, log dọn dẹp bị ngắt |
| Container được restart trong Pod | Kubelet tạo lại container instance tùy restart policy | Pod UID giữ nguyên, `restartCount` tăng |

Exit code **143** thường tương ứng quy ước `128 + SIGTERM (15)` khi tiến trình bị kết thúc bởi TERM mà không tự chọn mã khác; **137** thường liên quan SIGKILL (9), nhưng cũng có thể gặp ở OOM. Các con số chỉ là **dấu hiệu**, không đủ để xác định nguyên nhân nếu thiếu `Reason`, Events và log.

Ứng dụng tự xử lý SIGTERM rồi thoát với mã `0` hoàn toàn có thể là **shutdown thành công**; không bắt buộc phải trả 143.

## 2. Điều gì xảy ra khi Kubernetes kết thúc một Pod?

Pod do Deployment/ReplicaSet điều khiển có thể bị kết thúc vì rollout, scale down, drain node hoặc thao tác xóa có chủ đích. Với trường hợp kết thúc bình thường, cần hiểu các hoạt động **xảy ra gần đồng thời, nhưng không có đồng hồ chung đảm bảo mọi thành phần cập nhật tức thì**.

### 2.1. Sơ đồ luồng kết thúc bình thường

~~~mermaid
flowchart TD
    A["Yêu cầu xóa Pod / controller quyết định thay thế"] --> B["API ghi deletionTimestamp và grace period"]
    B --> C["EndpointSlice/controller cập nhật trạng thái endpoint"]
    B --> D["Kubelet bắt đầu kết thúc Pod tại node"]
    D --> E{"Container có preStop<br/>và grace > 0?"}
    E -->|Có| F["Thực thi preStop hook"]
    E -->|Không| G["Runtime gửi tín hiệu dừng, thường SIGTERM"]
    F --> G
    G --> H{"Tiến trình thoát trước hạn?"}
    H -->|Có| I["Dừng container, thu dọn Pod"]
    H -->|Không| J["Hết thời gian → SIGKILL"]
    J --> I
    C --> K["Endpoint thường không còn được chọn cho kết nối mới"]
~~~

Trình tự thực tế có các bước chính:

1. **API server ghi nhận xóa Pod.** Pod có `metadata.deletionTimestamp` và thời gian grace tương ứng. `kubectl get pods` thường hiển thị `Terminating`, dù đây **không phải một giá trị Pod phase riêng** trong API.
2. **Endpoint của Pod bắt đầu được cập nhật.** Nếu Pod là backend của Service, EndpointSlice thường đánh dấu endpoint đang kết thúc và `ready: false` để tránh nhận lưu lượng mới qua tuyến thông thường. Việc cập nhật và lan truyền đến data plane không diễn ra tức thời.
3. **Kubelet trên node bắt đầu local shutdown.** Thời gian chờ grace được tính cho quá trình này; nếu container có `preStop` và grace lớn hơn 0, hook được thực thi trước tín hiệu dừng.
4. **Kubelet yêu cầu runtime gửi tín hiệu dừng** (phổ biến là SIGTERM). Ứng dụng có cơ hội shutdown có kiểm soát.
5. **Kubelet chờ tới giới hạn.** Nếu tiến trình chưa dừng, runtime sẽ kết thúc cưỡng bức khi hết thời gian grace. Sau đó tài nguyên Pod được thu dọn.

Các công việc như endpoint update và shutdown tại node được thực hiện bởi những thành phần khác nhau. **Không có bảo đảm** mọi load balancer, DNS cache, ingress controller hoặc client đang giữ kết nối đều nhận thấy việc rút endpoint trước khi SIGTERM được gửi.

### 2.2. Điều gì diễn ra với Service và EndpointSlice?

Khi Pod kết thúc:

- EndpointSlice có thể đánh dấu endpoint bằng điều kiện `terminating: true` và `ready: false`. Trong một số trường hợp trường `serving` vẫn phản ánh khả năng phục vụ của endpoint đang drain.
- Các đường đi Service thông thường không tiếp tục chọn endpoint đang terminating cho kết nối mới theo chính sách data plane tương ứng.
- Kết nối **đã thiết lập**, keep-alive, yêu cầu HTTP dài, WebSocket/gRPC stream hoặc load balancer bên ngoài có thể tiếp tục tương tác trong một khoảng thời gian.
- Việc Service loại endpoint **không** giúp ứng dụng tự hoàn thành request đang chạy; ứng dụng vẫn cần xử lý signal và đóng listener, connection/worker một cách có trật tự.

Do đó cần phân biệt hai khái niệm:

**Ngừng định tuyến kết nối mới** thuộc cơ chế readiness, EndpointSlice, Service và proxy/load balancer. **Hoàn tất công việc đã nhận** thuộc logic shutdown của ứng dụng. Một hệ thống đáng tin cậy cần phối hợp cả hai.

### 2.3. Pod Terminating không đồng nghĩa container đã chết

Sau khi gửi `kubectl delete pod`, bạn có thể thấy Pod ở trạng thái hiển thị `Terminating` trong vài giây. Trong lúc này container **có thể vẫn đang chạy và xử lý request**. Nếu tồn tại finalizer, node mất kết nối hoặc quá trình thu dọn gặp vấn đề, việc đối tượng Pod tồn tại trong API còn có thể kéo dài hơn thời gian mà ứng dụng được phép shutdown.

Khi điều tra, hãy tách:

1. **Đối tượng Pod trong API đã được đánh dấu xóa chưa?**
2. **Kubelet có nhận và xử lý yêu cầu kết thúc không?**
3. **Tiến trình có nhận tín hiệu và thoát không?**
4. **Đối tượng và tài nguyên liên quan có bị finalizer hoặc thao tác dọn dẹp giữ lại không?**

Không dùng riêng cột `STATUS` để trả lời cả bốn câu hỏi.

## 3. terminationGracePeriodSeconds: ngân sách thời gian của Pod

`terminationGracePeriodSeconds` là trường trong **`Pod.spec`**, xác định thời gian chờ để các container kết thúc có kiểm soát trong quá trình dừng Pod. Giá trị thường dùng là số giây không âm; **mặc định là 30 giây** khi không chỉ định.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: example-app
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: app
      image: example.invalid/company/app:1.0
~~~

Đây chỉ là **mẫu minh họa** vì image `example.invalid` không phải image thật. Điểm chính là `terminationGracePeriodSeconds: 45` được đặt **ở cấp Pod**, không nằm dưới từng container.

### 3.1. Một ngân sách chung, không phải mỗi container một đồng hồ

Với Pod có nhiều container thông thường, kubelet quản lý thời hạn kết thúc của **toàn Pod**. Không được tính `45 giây cho container A cộng `45 giây cho container B` để mong có 90 giây. Trong trường hợp nhiều container, thứ tự dừng container thông thường không được bảo đảm; nếu cần thứ tự phụ thuộc, cần thiết kế giao thức phối hợp, hoặc dùng cơ chế sidecar được Kubernetes hỗ trợ thích hợp với phiên bản cluster.

**`preStop` cũng tiêu tốn thời gian của cùng ngân sách grace period.** Thời gian đếm bắt đầu khi kubelet xử lý quá trình kết thúc, **trước** khi chạy hook. Không được coi preStop là một giai đoạn miễn phí rồi mới bắt đầu đếm 30 giây sau khi gửi SIGTERM.

### 3.2. Lập ngân sách theo ứng dụng

Giả sử ứng dụng cần:

- Khoảng **4 giây** để proxy/load balancer cập nhật tuyến và preStop thực hiện chờ ngắn.
- Tối đa **12 giây** để hoàn thành request thông thường đang chạy.
- Tối đa **5 giây** để flush và đóng tài nguyên.
- **5 giây dự phòng** cho độ trễ và sai số.

Có thể chọn ví dụ:

\[
G \ge T_{\text{preStop}} + T_{\text{drain}} + T_{\text{cleanup}} + T_{\text{margin}}
\]

\[
G \ge 4 + 12 + 5 + 5 = 26\ \text{giây}
\]

Lựa chọn `terminationGracePeriodSeconds: 30` có thể phù hợp cho giả thiết này. Nhưng đây là **mô hình ngân sách**, không phải công thức bảo đảm trên mọi môi trường. Nếu có request kéo dài 2 phút, stream không kết thúc hoặc công việc background bất định, cần thiết kế timeout/handoff và đo thực tế trước khi chọn grace period.

### 3.3. Giá trị 0 và việc xóa cưỡng bức

Với grace period bằng 0, Kubernetes không dành thời gian cho tiến trình dọn dẹp bình thường; `preStop` có thể không chạy và quá trình kết thúc có thể diễn ra cưỡng bức. Một lệnh đặc biệt nguy hiểm trong vận hành là:

~~~bash
# CHỈ MINH HỌA CÚ PHÁP - không dùng trên workload thật để thử tốc độ xóa
kubectl delete pod POD_NAME --grace-period=0 --force
~~~

Lệnh xóa cưỡng bức có thể loại đối tượng Pod khỏi API **trước khi xác nhận tiến trình đã dừng trên node**. Nếu node đang không liên lạc được, tiến trình hoặc thao tác ghi của workload cũ có thể còn tồn tại trong một khoảng thời gian. Với hệ thống stateful hoặc dùng chung volume, việc bỏ qua grace có thể gây rủi ro nhất quán dữ liệu hay hai instance cùng hoạt động.

Chỉ xử lý force deletion khi hiểu rõ hệ quả, đúng quy trình ứng cứu và đã đánh giá an toàn dữ liệu. Không dùng cách này làm phương án mặc định cho Pod `Terminating` lâu.

### 3.4. Kubernetes có luôn cho đúng số giây không?

Không nên coi giá trị grace là “hợp đồng thời gian chính xác đến mili giây”. Runtime, kubelet, scheduler, network, quá trình shutdown node và tình trạng API đều ảnh hưởng quan sát. Khi `preStop` còn chạy lúc hết grace, kubelet có thể có phần gia hạn ngắn theo hành vi triển khai; **không được dựa vào phần gia hạn đó để bảo đảm shutdown**.

Grace period điều khiển **cơ hội kết thúc tại node**, không cam kết:

- API object sẽ biến mất đúng sau số giây đó khi còn finalizer hoặc node lỗi.
- Mọi proxy bên ngoài đều ngừng gửi traffic trước khi ứng dụng dừng.
- Dữ liệu đã commit/replicate thành công.
- Pod thay thế lập tức `Ready` hoặc được xếp sang node khác.

## 4. preStop hook: làm gì trước khi gửi SIGTERM?

`lifecycle.preStop` là hook tùy chọn chạy **trước tín hiệu dừng** trong quá trình kết thúc container, khi grace period lớn hơn 0. Hook có thể dùng thao tác `exec` hoặc cơ chế khác được phiên bản Kubernetes hỗ trợ.

Ví dụ minh họa:

~~~yaml
spec:
  terminationGracePeriodSeconds: 30
  containers:
    - name: web
      image: example.invalid/company/web:1.0
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 4"]
~~~

Đây là **đoạn cấu hình**, không phải manifest triển khai hoàn chỉnh. Lệnh `sleep 4` tiêu tốn khoảng bốn giây của **30 giây** grace, sau đó kubelet mới yêu cầu tiến trình chính kết thúc. Nó **không thay thế** SIGTERM handler và không bảo đảm mọi proxy đã cập nhật trong đúng bốn giây.

### 4.1. Khi nào preStop hữu ích?

- Gọi cơ chế **drain nội bộ** khi ứng dụng cần chuẩn bị trước khi nhận signal.
- Giảm khoảng trùng lặp giữa việc rút endpoint và việc ứng dụng đóng listener ngay.
- Thực hiện một thao tác cleanup bắt buộc mà không thể đặt trong handler của ứng dụng, với hiểu biết về giới hạn của hook.

Nhưng nếu ứng dụng đã xử lý SIGTERM tốt và hệ thống phân phối traffic đã phối hợp đúng, **không nhất thiết phải dùng preStop**. Một `sleep` dài không có đo đạc sẽ kéo dài rollout/scale down và làm giảm thời gian thực tế còn lại để xử lý request.

### 4.2. preStop khác SIGTERM handler thế nào?

| Tiêu chí | preStop hook | SIGTERM handler trong ứng dụng |
| --- | --- | --- |
| Vị trí cấu hình | `lifecycle.preStop` trong manifest Pod | Code hoặc runtime của tiến trình chính |
| Thời điểm | Thường trước khi tín hiệu dừng được gửi | Khi tiến trình nhận được signal |
| Chạy như thế nào | Kubelet thực thi hook, ví dụ `exec` chạy lệnh trong container | Tiến trình chính nhận signal và chạy logic của nó |
| Mục đích | Chuẩn bị/drain hoặc trì hoãn có kiểm soát | Ngừng nhận việc mới, hoàn thành việc đang xử lý, đóng tài nguyên |
| Ngân sách | Tiêu thụ grace period | Sử dụng **phần thời gian còn lại** sau hook |
| Điều kiện giới hạn | Có thể không chạy nếu grace bằng 0, node mất liên lạc hoặc container không thể thực thi | Không chạy được nếu tiến trình không nhận signal hoặc đã bị kill/crash |

**preStop không được bảo đảm thực hiện đúng một lần trong mọi tình huống lỗi.** Nếu hook chứa một thao tác nghiệp vụ có tác động ngoài hệ thống, cần thiết kế idempotent và có cơ chế xử lý việc thực thi lặp hoặc dang dở.

### 4.3. Hook không sửa được ứng dụng không biết dừng

Nếu preStop chỉ `sleep 10` nhưng ứng dụng vẫn tiếp nhận và khởi chạy request dài ngay trước SIGTERM, có thể vẫn xuất hiện request chưa hoàn tất khi grace hết. Hook và ứng dụng phải thống nhất về trạng thái **draining**.

Mẫu phối hợp tốt thường là:

1. Ứng dụng hoặc cơ chế điều khiển thông báo “draining”.
2. Readiness không còn cho phép chọn backend cho request mới; endpoint cập nhật và lan truyền.
3. Ứng dụng ngừng nhận việc mới, chờ những việc đã nhận.
4. Ứng dụng đóng tài nguyên rồi thoát trước hạn.

Thứ tự chính xác giữa readiness/endpoints, preStop và SIGTERM không được đồng bộ tuyệt đối trên toàn bộ các proxy, nên phía client cũng cần timeout, retry có kiểm soát và cơ chế idempotency cho thao tác nghiệp vụ quan trọng.

## 5. Thiết kế graceful shutdown cho HTTP API

Một web API thường có ít nhất hai loại sức khỏe:

- **Liveness:** tiến trình còn đủ khỏe để tiếp tục chạy hay cần restart.
- **Readiness:** tiến trình **hiện có nên nhận thêm yêu cầu mới** hay không.

Khi SIGTERM đến, ứng dụng nên đổi trạng thái nội bộ sang **draining** và làm readiness trả **không sẵn sàng** (ví dụ HTTP 503), đồng thời ngừng nhận việc mới. Sau đó mới chờ những request đang xử lý kết thúc trong ngân sách.

Lưu ý Kubernetes sẽ chủ động thay đổi tình trạng endpoint khi Pod đang terminating; cập nhật readiness trong ứng dụng vẫn hữu ích cho logic nội bộ, đường truy cập ngoài Service chuẩn và hành vi quan sát. Nó không loại bỏ độ trễ lan truyền của proxy hoặc những kết nối đã mở.

### 5.1. Sơ đồ yêu cầu đang xử lý

~~~text
Trước khi terminate:
  Client → Service → Pod A (ready)
                     Pod A nhận request R1 (xử lý 8 giây)

Kubernetes yêu cầu kết thúc Pod A:
  Pod A/endpoint bắt đầu terminating, readiness ngừng nhận mới
  Hook preStop chạy nếu có; sau đó tiến trình nhận SIGTERM
  Pod A ngừng nhận request mới, cố hoàn tất R1
  Pod A đóng kết nối và kết thúc trước khi hết grace

Nếu R1 chưa xong khi grace hết:
  Runtime có thể SIGKILL → R1 có nguy cơ bị ngắt
~~~

Ứng dụng có long polling, stream, WebSocket, gRPC hoặc job chạy nhiều phút phải có chiến lược riêng: thông báo client reconnect, kết thúc stream đúng protocol, lưu checkpoint hoặc bàn giao công việc. Không thể giả định grace period luôn đủ để chờ mọi tác vụ vô thời hạn.

### 5.2. Pseudocode cho HTTP server

~~~text
draining = false

GET /readyz:
    if draining: return 503
    else: return 200

Khi nhận SIGTERM:
    draining = true
    ngừng nhận kết nối và công việc mới
    chờ request đang chạy trong giới hạn T_drain
    flush/commit/rollback theo chính sách dữ liệu
    đóng worker, queue consumer, connection pool
    thoát trước khi hết terminationGracePeriodSeconds
~~~

Đây là **mô hình xử lý**, không phải code có thể chạy nguyên văn. Mỗi framework có API shutdown riêng như `http.Server.Shutdown` của Go, graceful shutdown của JVM/Spring, `server.close` trong Node.js hoặc lifecycle hooks của ASGI server. Hãy chọn cách đúng với framework, tránh tự viết vòng lặp busy-wait và tránh giữ signal handler bị treo vô thời hạn.

### 5.3. Ví dụ Go: nhận signal và drain HTTP

Ví dụ sau thể hiện một server Go tối giản dùng `http.Server.Shutdown`. Để chạy, cần môi trường Go và tạo file `main.go`; lệnh chạy/đóng gói ứng dụng không thuộc bài lab Kubernetes phía dưới.

~~~go
package main

import (
    "context"
    "errors"
    "log"
    "net/http"
    "os"
    "os/signal"
    "sync/atomic"
    "syscall"
    "time"
)

func main() {
    var draining atomic.Bool
    mux := http.NewServeMux()

    mux.HandleFunc("/readyz", func(w http.ResponseWriter, r *http.Request) {
        if draining.Load() {
            http.Error(w, "draining", http.StatusServiceUnavailable)
            return
        }
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("ready"))
    })

    mux.HandleFunc("/work", func(w http.ResponseWriter, r *http.Request) {
        // Giả lập một request đang xử lý.
        select {
        case <-time.After(8 * time.Second):
            _, _ = w.Write([]byte("done"))
        case <-r.Context().Done():
            log.Printf("request canceled: %v", r.Context().Err())
        }
    })

    server := &http.Server{Addr: ":8080", Handler: mux}
    signals := make(chan os.Signal, 1)
    signal.Notify(signals, syscall.SIGTERM, syscall.SIGINT)
    shutdownDone := make(chan struct{})

    go func() {
        <-signals
        log.Println("shutdown signal received")
        draining.Store(true)

        ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
        defer cancel()
        if err := server.Shutdown(ctx); err != nil {
            log.Printf("graceful shutdown incomplete: %v", err)
            _ = server.Close()
        }
        close(shutdownDone)
    }()

    err := server.ListenAndServe()
    if err != nil && !errors.Is(err, http.ErrServerClosed) {
        log.Fatal(err)
    }

    // Chờ goroutine shutdown kết thúc trước khi tiến trình main thoát.
    if draining.Load() {
        <-shutdownDone
    }
    log.Println("process exited")
}
~~~

Những điểm đáng chú ý:

1. `signal.Notify` nhận `SIGTERM`, `SIGINT`. Bộ điều khiển shutdown chạy ngoài goroutine xử lý HTTP.
2. `draining.Store(true)` khiến `/readyz` trả 503 nếu còn yêu cầu đến endpoint này.
3. `server.Shutdown` ngừng nhận kết nối mới và đợi các kết nối HTTP hoạt động kết thúc đến khi hết context.
4. `shutdownDone` giúp hàm `main` **không thoát sớm** ngay khi `ListenAndServe` trả `http.ErrServerClosed`.
5. Mốc 20 giây của ứng dụng cần **nhỏ hơn thời gian còn lại** sau `preStop` trong Pod grace, với một khoảng dự phòng.

Ví dụ chỉ xử lý kết nối HTTP thông thường. Kết nối được hijack, WebSocket, stream đặc biệt và công việc background đòi hỏi xử lý riêng; `Shutdown` không tự dừng mọi queue consumer hoặc bảo đảm giao dịch được commit. Trong hệ thống thanh toán, request retry phải đi kèm idempotency key/trạng thái giao dịch phù hợp.

## 6. Thực hành quan sát SIGTERM bằng một Pod thử nghiệm

Để tránh phụ thuộc vào ứng dụng bên ngoài, bài lab dùng `busybox:1.36` với một shell làm tiến trình chính. Shell đăng ký `trap` cho SIGTERM, ghi log, chờ 8 giây giả lập cleanup, rồi thoát. `preStop` chờ thêm 4 giây. Tổng thời gian dự kiến khoảng **12 giây**, thấp hơn `terminationGracePeriodSeconds: 20`.

### 6.1. Chuẩn bị và xác định phạm vi

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace shutdown-lab
~~~

Lệnh cuối có thể trả `NotFound`; đây là điều mong đợi nếu chưa có namespace thử nghiệm. Chỉ tiếp tục khi context trỏ tới cluster **được phép thử** và tên namespace không thuộc về người khác:

~~~bash
kubectl create namespace shutdown-lab
kubectl auth can-i create pods -n shutdown-lab
kubectl auth can-i delete pods -n shutdown-lab
kubectl auth can-i create pods/exec -n shutdown-lab
~~~

Nếu thiếu RBAC, hãy dùng namespace thử nghiệm được cấp sẵn và thay tên tương ứng trong lệnh. Không nâng quyền hoặc xóa namespace đang có dữ liệu chỉ để chạy lab.

### 6.2. Manifest có SIGTERM handler và preStop

Tạo file `sigterm-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: sigterm-demo
  labels:
    app: sigterm-demo
spec:
  restartPolicy: Always
  terminationGracePeriodSeconds: 20
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "$(date -u +%FT%TZ) START pid=$$"
          touch /tmp/ready

          terminate() {
            rm -f /tmp/ready
            echo "$(date -u +%FT%TZ) SIGTERM received; cleanup begins"
            sleep 8
            echo "$(date -u +%FT%TZ) cleanup finished; exiting 0"
            exit 0
          }

          trap 'terminate' TERM
          while true; do
            sleep 1 &
            wait $!
          done
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 4"]
      readinessProbe:
        exec:
          command: ["/bin/sh", "-c", "test -f /tmp/ready"]
        periodSeconds: 2
        failureThreshold: 1
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

Giải thích:

| Cấu hình | Ý nghĩa |
| --- | --- |
| `restartPolicy: Always` | Nếu container kết thúc khi Pod vẫn cần chạy, kubelet có thể restart container. Khi **Pod đang bị xóa**, restart policy không yêu cầu giữ lại một Pod đang terminating mãi mãi. |
| `terminationGracePeriodSeconds: 20` | Cả hook và xử lý SIGTERM phải kết thúc trong ngân sách grace của Pod. |
| `trap 'terminate' TERM` | Shell bắt tín hiệu SIGTERM, in log và chạy thao tác cleanup giả lập. |
| `sleep 8` trong handler | Thời gian xử lý đang chạy/cleanup giả lập, **không** phải cách shutdown production. |
| `preStop ... sleep 4` | Kubelet chờ khoảng 4 giây trước khi gửi tín hiệu dừng, sử dụng cùng ngân sách grace. |
| `readinessProbe` | Xác nhận file `/tmp/ready` do ứng dụng tạo; khi handler bắt đầu, ứng dụng xóa file này để biểu thị không còn sẵn sàng. |

Shell trong lab tự đăng ký trap nên có thể xử lý tín hiệu dù là PID 1. Các câu lệnh viết cho môi trường `/bin/sh` **bên trong image BusyBox**; lệnh `kubectl` ở bên ngoài có thể chạy từ terminal Unix hoặc PowerShell.

### 6.3. Khởi tạo và chờ Pod sẵn sàng

~~~bash
kubectl -n shutdown-lab apply -f sigterm-demo.yaml
kubectl -n shutdown-lab wait --for=condition=Ready pod/sigterm-demo --timeout=120s
kubectl -n shutdown-lab get pod sigterm-demo -o wide
kubectl -n shutdown-lab logs pod/sigterm-demo -c worker
~~~

Kỳ vọng Pod `Running` và `Ready 1/1`, log có một dòng chứa `START pid=1` hoặc PID tiến trình chính mà shell đang chạy. Nếu `Pending` hoặc `ImagePullBackOff`, xử lý scheduling/registry trước khi thực hành termination; chưa có container chạy thì chưa thể kiểm chứng SIGTERM.

### 6.4. Mở hai terminal để quan sát

**Terminal A**: mở log streaming **trước khi xóa Pod**:

~~~bash
kubectl -n shutdown-lab logs -f pod/sigterm-demo -c worker --timestamps
~~~

**Terminal B**: xem Pod UID và trạng thái rồi gửi yêu cầu xóa:

~~~bash
kubectl -n shutdown-lab get pod sigterm-demo -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n shutdown-lab delete pod sigterm-demo --wait=false
kubectl -n shutdown-lab get pod sigterm-demo -w
~~~

Lệnh `--wait=false` trả quyền điều khiển về terminal sau khi gửi yêu cầu xóa, thuận tiện quan sát trạng thái. Nó **không** yêu cầu xóa cưỡng bức. Lệnh `get -w` có thể báo `NotFound` nếu Pod đã bị xóa trước khi bắt đầu theo dõi; đó không phải thất bại của lab. Nhấn `Ctrl+C` để dừng watch khi cần.

Quan sát log ở Terminal A, về mặt logic sẽ thấy:

~~~text
... START pid=1
... SIGTERM received; cleanup begins
... cleanup finished; exiting 0
~~~

Vì `preStop` chờ khoảng 4 giây, dòng `SIGTERM received` thường xuất hiện **sau thời điểm xóa Pod khoảng vài giây**, không phải ngay lập tức. Sau đó handler chờ khoảng 8 giây rồi hoàn tất. Thời gian thực có thể khác do kubelet, runtime, đồng hồ và độ trễ khi quan sát.

**PASS:** log có dấu hiệu nhận SIGTERM và hoàn thành cleanup; Pod biến mất sau đó mà không cần `--force`. Nếu Pod đã biến mất quá nhanh và `logs -f` kết thúc trước khi lấy hết log, đừng kết luận handler không chạy; có thể phải dùng logging tập trung hoặc chạy lại trong namespace lab để quan sát.

### 6.5. Dùng Events và trạng thái để bổ trợ log

Nếu Pod còn hiện diện ở thời điểm kiểm tra:

~~~bash
kubectl -n shutdown-lab describe pod sigterm-demo
kubectl -n shutdown-lab get pod sigterm-demo -o yaml
kubectl -n shutdown-lab get events --sort-by=.lastTimestamp
~~~

Tìm `metadata.deletionTimestamp` và `metadata.deletionGracePeriodSeconds` nếu Pod đang terminating, cùng Events liên quan đến stopping/killing container. Sau khi đối tượng đã bị xóa, `describe` hoặc `get pod` sẽ trả `NotFound`; điều đó là bình thường.

Không nên dựa hoàn toàn vào Events vì thời gian lưu của Events hữu hạn và việc ghi/lấy sự kiện không bảo đảm chứa mọi bước. Dùng kết hợp ứng dụng log, metrics, Pod condition và trạng thái từ kubelet.

### 6.6. Thử so sánh với restart container (tùy chọn)

Nếu muốn phân biệt **kubelet restart container trong Pod** và **Pod bị xóa**, có thể tạo lại Pod sau khi lab kết thúc:

~~~bash
kubectl -n shutdown-lab apply -f sigterm-demo.yaml
kubectl -n shutdown-lab wait --for=condition=Ready pod/sigterm-demo --timeout=120s
kubectl -n shutdown-lab get pod sigterm-demo -o jsonpath='{.metadata.uid}{"\n"}'
~~~

Sau đó, **chỉ trên Pod lab**, gửi SIGTERM tới PID 1 từ bên trong container:

~~~bash
kubectl -n shutdown-lab exec pod/sigterm-demo -c worker -- kill -TERM 1
~~~

Đây **không phải** yêu cầu xóa Pod và **không tự kích hoạt preStop**. Shell chạy handler, thoát sau khoảng 8 giây; vì `restartPolicy: Always` và Pod vẫn được mong muốn tồn tại, kubelet thường khởi chạy lại container. Đối chiếu:

~~~bash
kubectl -n shutdown-lab get pod sigterm-demo
kubectl -n shutdown-lab describe pod sigterm-demo
kubectl -n shutdown-lab logs pod/sigterm-demo -c worker --previous
~~~

Kỳ vọng Pod **giữ UID**, nhưng `restartCount` của container có thể tăng và log container trước đó được lưu nếu runtime chưa dọn. Lệnh `exec` có thể kết thúc với thông báo mất kết nối vì tiến trình chính của container đang dừng; đó là điều có thể xảy ra trong thí nghiệm.

**Phân biệt quan trọng:** restart container không xóa Pod, còn `kubectl delete pod` khởi động **quy trình kết thúc cả Pod**; khi Pod thuộc Deployment, controller có thể tạo Pod **mới** để duy trì số replica mong muốn.

## 7. Tích hợp với Deployment và rolling update

Trong hệ thống thật, Pod thường do Deployment quản lý. Khi đổi image, Deployment dần tạo Pod phiên bản mới và kết thúc Pod cũ theo chiến lược rollout. **Graceful termination của từng Pod** phối hợp với **readiness/Service** và số replica còn phục vụ để giảm gián đoạn.

Ví dụ đoạn manifest Deployment sau dùng image ứng dụng **giả định** đã có các endpoint `/readyz` và `/healthz` cùng SIGTERM handler:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: payment-api
  template:
    metadata:
      labels:
        app: payment-api
    spec:
      terminationGracePeriodSeconds: 35
      containers:
        - name: api
          image: example.invalid/company/payment-api:1.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8080
            periodSeconds: 10
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 512Mi
~~~

Không áp dụng nguyên văn mẫu này: image `example.invalid` không tồn tại và ứng dụng của bạn có thể không hỗ trợ hai endpoint trên. Đặc biệt, container phải có `/bin/sh` nếu muốn dùng `preStop.exec` trong ví dụ; image distroless có thể không có shell.

### 7.1. Liên hệ giữa rollout và shutdown

- `replicas: 3` yêu cầu duy trì ba bản sao ứng dụng.
- `maxSurge: 1` cho phép tạo tối đa một Pod vượt số replica mong muốn trong lúc rollout.
- `maxUnavailable: 0` yêu cầu không làm giảm số Pod khả dụng dưới mức mong muốn do chiến lược rollout, khi điều kiện cho phép. Điều này **không cam kết** toàn bộ service không bao giờ gián đoạn vì lỗi ngoài dự kiến.
- Pod mới phải sẵn sàng theo readiness probe trước khi được tính vào khả năng phục vụ theo các điều kiện rollout.
- Pod cũ khi được kết thúc có thời gian tối đa theo `terminationGracePeriodSeconds` để dọn công việc đang chạy.
- Số Pod **đang terminating** có thể tạm thời tiêu thụ CPU/memory trong lúc rollout, ngoài số Pod đang hoạt động được controller duy trì. Cần dự phòng năng lực node.

### 7.2. Theo dõi rollout

~~~bash
kubectl -n TEN_NAMESPACE rollout status deployment/payment-api
kubectl -n TEN_NAMESPACE get deployment payment-api
kubectl -n TEN_NAMESPACE get pods -l app=payment-api -o wide
kubectl -n TEN_NAMESPACE describe deployment payment-api
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Các lệnh này là **mẫu cú pháp**: thay `TEN_NAMESPACE` và tên workload bằng tài nguyên thật. Không chạy `rollout restart` hoặc thay image trong production chỉ để thử termination khi chưa có kế hoạch cập nhật.

Nếu rollout chậm, hãy kiểm tra cả hai phía:

1. Pod **mới** đã được scheduler xếp node, kéo image, qua startup/readiness và trở thành available chưa?
2. Pod **cũ** có bị kẹt preStop, SIGTERM handler, volume unmount hoặc finalizer không?

Đừng mặc định mọi rollout chậm là do `terminationGracePeriodSeconds` quá dài. Thiếu tài nguyên cho `maxSurge`, readiness sai, image pull lỗi hoặc admission policy cũng có thể giữ rollout.

### 7.3. PodDisruptionBudget có giải quyết mọi lần xóa Pod không?

**PodDisruptionBudget (PDB)** giúp giới hạn một số **gián đoạn có chủ đích** đi qua Eviction API, như drain node đúng quy trình. Nhưng PDB **không chặn mọi thao tác xóa Pod trực tiếp, không ngăn node chết bất ngờ** và không thay thế chiến lược rollout của Deployment.

Các cơ chế có trách nhiệm khác nhau:

| Cơ chế | Mục tiêu |
| --- | --- |
| `terminationGracePeriodSeconds` | Cho từng Pod thời gian kết thúc có kiểm soát |
| SIGTERM handler | Ứng dụng dừng công việc và đóng tài nguyên đúng cách |
| Readiness + EndpointSlice | Hạn chế chọn Pod chưa sẵn sàng/đang terminating làm backend mới |
| RollingUpdate `maxSurge` / `maxUnavailable` | Kiểm soát số Pod mới/cũ trong quá trình cập nhật Deployment |
| PDB | Bảo vệ số Pod khỏe trước một số gián đoạn tự nguyện qua Eviction API |
| HPA | Điều chỉnh số replica theo metrics, không tự bảo đảm shutdown đúng |

## 8. Ứng dụng nhiều container, sidecar và thứ tự shutdown

Đối với Pod có **nhiều container ứng dụng thông thường**, không nên giả định kubelet luôn gửi SIGTERM theo thứ tự từ container A tới container B. Mỗi container cần xử lý việc kết thúc của mình và tránh phụ thuộc cứng vào việc container khác còn chạy trong toàn bộ thời gian grace.

Ví dụ một Pod có:

~~~text
Pod
├── app: xử lý HTTP
└── helper: thu thập hoặc đẩy dữ liệu phụ trợ
~~~

Nếu `app` cần `helper` tiếp tục hoạt động để flush dữ liệu, dừng helper quá sớm sẽ gây lỗi. Cần dùng kiến trúc và cơ chế shutdown phù hợp, chẳng hạn ứng dụng bàn giao công việc qua mạng, dùng hàng đợi bên ngoài hoặc **native sidecar container** khi được phiên bản Kubernetes hỗ trợ.

### 8.1. Native sidecar có quy tắc riêng

Với cơ chế native sidecar sử dụng **init container có `restartPolicy: Always`** trên phiên bản hỗ trợ, kubelet có thể duy trì sidecar trong khi container ứng dụng chính kết thúc, sau đó dừng sidecar theo thứ tự ngược so với khai báo sidecar. Cơ chế này giúp tránh helper bị dừng trước khi app hoàn tất công việc.

Tuy vậy:

- Toàn bộ Pod vẫn chịu **ngân sách grace period chung**.
- Nếu ứng dụng chính hoặc hook dùng gần hết thời gian, sidecar có thể không còn đủ thời gian dọn dẹp.
- Không áp dụng giả định này cho **hai container thông thường** chỉ vì container thứ hai được gọi tên “sidecar”.
- Cần kiểm tra hỗ trợ và hành vi thực tế của phiên bản Kubernetes đang vận hành.

### 8.2. Worker xử lý queue: dừng lấy việc mới trước khi kết thúc

Đối với consumer đọc message từ queue, graceful shutdown không chỉ là chờ HTTP request. Trình tự thường là:

1. Nhận SIGTERM, đặt trạng thái **draining**.
2. Dừng polling hoặc nhận message mới.
3. Hoàn thành công việc hiện tại, ghi checkpoint/ack **đúng thời điểm**.
4. Nếu không kịp, đưa công việc về trạng thái cho phép retry an toàn hoặc bàn giao theo cơ chế queue.
5. Đóng kết nối rồi thoát trước giới hạn.

**Không ack trước khi kết quả nghiệp vụ được lưu an toàn** nếu như vậy có thể làm mất tác vụ. Ngược lại, việc message được xử lý xong nhưng chưa ack trước khi Pod chết có thể khiến queue giao lại message. Vì thế cần thiết kế idempotency hoặc xử lý trùng lặp, không chỉ tăng grace period.

### 8.3. Stateful workload và volume

Một Pod dùng PVC có thể cần flush dữ liệu khi kết thúc; tuy nhiên **PVC không tự biến shutdown thành một giao dịch nhất quán**. Với cơ sở dữ liệu, cần cơ chế WAL/checkpoint, replication, fencing, leader election và quy trình failover phù hợp. Nếu node chết bất ngờ, SIGTERM không được gửi nên mọi bảo đảm quan trọng phải dựa trên kiến trúc chịu lỗi, không chỉ vào handler.

## 9. Những tình huống không thể trông cậy vào SIGTERM

| Tình huống | Vì sao khác shutdown bình thường? | Hướng thiết kế |
| --- | --- | --- |
| Node mất điện hoặc kernel panic | Kubelet/runtime không còn cơ hội gửi signal | Replication, idempotency, durable storage, recovery và backup |
| Container bị OOM kill | Tiến trình có thể bị SIGKILL mà không được drain | Đo memory, requests/limits, giảm dùng bộ nhớ, xử lý retry |
| Pod bị xóa cưỡng bức | Không có đủ ngân sách graceful shutdown; đối tượng API có thể biến mất trước tiến trình | Chỉ dùng trong tình huống kiểm soát được dữ liệu/rủi ro |
| Ứng dụng không nhận SIGTERM | PID 1 hoặc shell wrapper không forward, process đã treo | Sửa entrypoint và handler; kiểm tra bằng lab |
| preStop bị lỗi hoặc không chạy | Hook không có command, image thiếu shell, node không phản hồi hoặc grace=0 | Xem Events/log kubelet, kiểm tra image và cấu hình hook |
| Grace period quá ngắn | In-flight request còn chạy khi kubelet buộc kill | Đo latency thực tế, cấu hình timeout/handoff và tăng grace hợp lý |
| Proxy vẫn gửi request muộn | Endpoint propagation, keep-alive hoặc cấu hình ingress/LB | Drain ở app, kiểm soát keep-alive, retry và timeout client |

Điều quan trọng: **graceful shutdown là cơ chế giảm rủi ro khi kết thúc có chủ đích**, không phải giải pháp duy nhất để bảo đảm không mất dữ liệu trong mọi kiểu sự cố.

## 10. Khắc phục sự cố Pod kết thúc chậm hoặc mất request

Khi một Pod kẹt `Terminating` hoặc request đang chạy bị hủy trong rollout, nên bắt đầu bằng dữ liệu quan sát:

~~~bash
kubectl -n TEN_NAMESPACE get pod POD_NAME -o wide
kubectl -n TEN_NAMESPACE describe pod POD_NAME
kubectl -n TEN_NAMESPACE get pod POD_NAME -o yaml
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Chỉ thay `TEN_NAMESPACE`, `POD_NAME` bằng giá trị đã kiểm chứng. Nếu Pod đã bị xóa, hai lệnh đọc Pod sẽ báo `NotFound`; cần dùng log/metrics tập trung và lịch sử rollout tương ứng.

### 10.1. Ma trận dấu hiệu và nguyên nhân

| Dấu hiệu | Câu hỏi chẩn đoán | Bước kiểm tra |
| --- | --- | --- |
| Pod `Terminating` lâu hơn dự kiến | Có finalizer? Node còn liên lạc? Kubelet đang dọn container/volume? | `metadata.deletionTimestamp`, `metadata.finalizers`, Node Conditions, Events |
| Ứng dụng không ghi log nhận SIGTERM | PID 1 là gì? Shell có forward không? Hook đang chặn TERM? | Dockerfile/entrypoint, `kubectl exec ... ps` nếu có, thời gian preStop, log |
| preStop chạy quá lâu | Hook có deadline riêng không, hay dùng gần hết grace? | Manifest, kubelet Events, thời gian log |
| SIGTERM đã nhận nhưng không thấy log cleanup xong | Thời gian xử lý vượt grace hoặc ứng dụng treo? | Log có timestamp, request latency, shutdown timeout |
| Exit code 137 | OOMKilled hay SIGKILL sau grace? | `lastState.terminated.reason`, memory metrics, Events |
| Rollout chậm dù Pod cũ thoát nhanh | Pod mới chưa Ready/Available? Thiếu chỗ cho maxSurge? | `rollout status`, describe Deployment/Pod, scheduler Events |
| Client nhận 502/503 lúc rollout | Đường traffic cập nhật chậm, Pod đóng listener quá sớm, không đủ backend khỏe? | EndpointSlice, ingress/LB logs, readiness, request tracing |
| Xóa Pod rồi Pod mới xuất hiện | Có Deployment/ReplicaSet điều khiển không? | OwnerReferences, `get rs` và `get deployment` |
| Pod biến mất nhưng tài nguyên lưu trữ chưa sẵn sàng cho Pod mới | Volume attach/detach hoặc topology có vấn đề? | PVC/PV, Events, CSI, node cũ/mới |

### 10.2. Những trường API nên kiểm tra

~~~bash
kubectl -n TEN_NAMESPACE get pod POD_NAME -o jsonpath='{.metadata.deletionTimestamp}{"\n"}'
kubectl -n TEN_NAMESPACE get pod POD_NAME -o jsonpath='{.metadata.deletionGracePeriodSeconds}{"\n"}'
kubectl -n TEN_NAMESPACE get pod POD_NAME -o jsonpath='{.spec.terminationGracePeriodSeconds}{"\n"}'
kubectl -n TEN_NAMESPACE get pod POD_NAME -o jsonpath='{.metadata.finalizers}{"\n"}'
~~~

- `spec.terminationGracePeriodSeconds` là cấu hình vòng đời Pod; nếu trống vì không đặt, mặc định thường là 30 giây.
- `metadata.deletionTimestamp` cho biết đã có yêu cầu xóa được ghi vào API.
- `metadata.deletionGracePeriodSeconds` có thể phản ánh grace period tại yêu cầu xóa.
- `metadata.finalizers` có thể giải thích vì sao API object còn tồn tại sau khi các bước khác đã hoàn tất.

Các giá trị không hiện diện/không đọc được cần được diễn giải theo trạng thái tài nguyên và quyền RBAC. Không sửa `finalizers` thủ công trước khi xác định controller sở hữu và hậu quả cleanup.

### 10.3. Kiểm tra Service và endpoint khi mất kết nối

~~~bash
kubectl -n TEN_NAMESPACE get service SERVICE_NAME
kubectl -n TEN_NAMESPACE get endpointslices -l kubernetes.io/service-name=SERVICE_NAME
kubectl -n TEN_NAMESPACE get pods -l app=APP_LABEL -o wide
~~~

Đối chiếu Pod labels với Service selector; xem endpoint ready/terminating và dữ liệu từ ingress/load balancer nếu có. Khi Pod đang kết thúc, endpoint có thể chuyển `ready: false`, nhưng các request trong kết nối cũ vẫn có thể cần thời gian xử lý.

Nếu chỉ đọc `kubectl logs` của Pod **mới**, bạn có thể bỏ sót log Pod cũ đã bị xóa. Nên đính kèm Pod UID, version, node, trace ID và timestamp trong logging tập trung để lần theo thời điểm chuyển đổi.

### 10.4. Lỗi hay gặp khi thiết kế readiness/liveness

- Readiness probe trả 200 cho tới tận khi process exit: proxy có thể tiếp tục chọn backend quá lâu trong một số đường kết nối.
- Liveness probe coi “đang drain” là “đã chết”: có thể khiến kubelet restart một container đang cố hoàn tất request. Liveness cần kiểm tra tình trạng **cần restart**, còn readiness kiểm tra khả năng nhận yêu cầu mới.
- preStop ngủ lâu hơn ngân sách: ứng dụng không còn đủ thời gian nhận TERM và dọn dẹp.
- Kết thúc application server nhưng **job background** vẫn chạy: một số tác vụ bị ngắt khi process thoát.
- Chỉ đóng listener mà không quản lý keep-alive, WebSocket, consumer hoặc transaction đang thực hiện.

## 11. Bài tập vận dụng

1. **Phân biệt signal:** vì sao SIGTERM cho ứng dụng cơ hội dọn dẹp còn SIGKILL thì không? Nếu log kết thúc không đầy đủ, bạn có thể kết luận chắc chắn Pod bị OOM không?
2. **Ngân sách:** Pod có `terminationGracePeriodSeconds: 25`, `preStop` mất 8 giây, request dài nhất 12 giây, cleanup mất 7 giây. Theo mô hình tuần tự đơn giản, tổng thời gian cần bao nhiêu? Có an toàn với 25 giây không?
3. **Dòng thời gian:** diễn giải khi nào EndpointSlice có thể đánh dấu `ready: false` so với lúc kubelet chạy preStop. Vì sao một client dùng kết nối cũ vẫn có thể gửi request?
4. **PID 1:** container chạy qua shell wrapper không dùng `exec` và không forward signal. Vì sao handler SIGTERM của ứng dụng có thể không được gọi?
5. **Lab:** chạy manifest `sigterm-demo.yaml`, ghi lại thời điểm delete Pod, thời điểm log `SIGTERM received` và `cleanup finished`. Sự khác nhau giữa các mốc được giải thích bởi những thành phần nào?
6. **Restart hay xóa Pod:** gửi `kill -TERM 1` từ `kubectl exec` vào container lab và xóa Pod bằng `kubectl delete pod` khác nhau thế nào về `preStop`, Pod UID và `restartCount`?
7. **Rollout:** Deployment có `replicas: 3`, `maxSurge: 1`, `maxUnavailable: 0`. Nếu cluster không còn tài nguyên để chạy Pod thứ tư, rollout có thể bị ảnh hưởng thế nào?
8. **Sidecar:** vì sao không thể luôn dựa vào thứ tự dừng của hai container thông thường? Native sidecar giúp được gì, và còn giới hạn nào?
9. **Queue:** nếu consumer nhận SIGTERM đúng lúc xử lý message, vì sao chỉ tăng grace period không giải quyết triệt để khả năng nhận lại message sau crash?
10. **Kẹt Terminating:** hãy nêu tối thiểu bốn nguồn dữ liệu cần kiểm tra trước khi dùng `--force --grace-period=0`.

### Gợi ý đối chiếu

- **Câu 1:** SIGTERM có thể được handler bắt và xử lý; SIGKILL thì không. Exit code 137 có thể do kill sau grace hoặc OOM, phải kiểm tra `Reason` và Events.
- **Câu 2:** `8 + 12 + 7 = 27 giây`, chưa tính dự phòng; 25 giây không đủ trong mô hình tuần tự đó.
- **Câu 3:** API/EndpointSlice và kubelet xử lý bất đồng bộ; load balancer/cache và kết nối đang mở có thể vẫn gửi traffic.
- **Câu 4:** signal tới PID 1 là shell, ứng dụng con không tự nhận được nếu shell không chuyển tiếp.
- **Câu 5:** thời gian hook, trễ gửi signal, handler cleanup, kubelet/runtime và độ trễ quan sát.
- **Câu 6:** TERM bên trong container là sự kiện tiến trình và có thể dẫn tới restart theo policy; xóa Pod kích hoạt preStop và kết thúc cả Pod. Pod UID giữ nguyên ở trường hợp restart.
- **Câu 7:** thiếu chỗ cho Pod surge có thể giữ Pod mới `Pending`, khiến rollout bị chặn/chậm dù Pod cũ không có lỗi.
- **Câu 8:** container thông thường không có thứ tự shutdown bảo đảm; native sidecar hỗ trợ giữ helper tới khi app kết thúc, nhưng vẫn chia sẻ grace của Pod.
- **Câu 9:** cần checkpoint/ack đúng thời điểm, idempotency và retry/handoff khi crash đột ngột không có SIGTERM.
- **Câu 10:** deletionTimestamp, finalizer, trạng thái node/kubelet, Events, app/preStop logs, volume/CSI và dữ liệu từ controller.

## 12. Checklist trước khi đưa graceful shutdown lên production

| Kiểm tra | Bằng chứng mong muốn |
| --- | --- |
| Ứng dụng nhận tín hiệu dừng đúng | Log hoặc metric cho thấy SIGTERM tới tiến trình chính |
| PID 1 và entrypoint đúng | Không có wrapper làm mất tín hiệu; hoặc wrapper chuyển tiếp đúng |
| Readiness phản ánh trạng thái drain | Endpoint rút khỏi luồng mới; kiểm tra qua Service/EndpointSlice và LB |
| Grace period đủ theo đo đạc | Có phân phối latency, timeout, thời gian hook, cleanup và margin |
| preStop không chiếm hết ngân sách | Hook có thời gian tối đa rõ ràng, chạy được trên image, không bị treo |
| Request in-flight có chính sách kết thúc | Hoàn tất, trả lỗi có kiểm soát hoặc retry an toàn |
| Background job/queue có cơ chế bàn giao | Dừng poll, ack/checkpoint đúng, xử lý trùng lặp |
| Pod đa container có chiến lược phối hợp | Không giả định shutdown order; sidecar tương thích phiên bản |
| Rollout có đủ khả năng phục vụ | Readiness, số replica, maxSurge/maxUnavailable, năng lực node phù hợp |
| Giám sát và truy vết đầy đủ | Có log thời điểm TERM, completion, exit reason, request error, trace ID |
| Có kịch bản lỗi không SIGTERM | OOM, node crash, mất mạng và force deletion được xử lý ở cấp kiến trúc |
| Có quy trình ứng cứu | Không dùng force delete khi chưa đánh giá finalizer, storage và tính nhất quán |

**Một phép kiểm thử có giá trị:** thử rolling update dưới tải có kiểm soát trong staging; đo tỷ lệ request lỗi, thời gian shutdown, số endpoint ready và số Pod available. Đánh giá cả trường hợp request dài, slow client, WebSocket/stream hoặc queue consumer nếu ứng dụng có các chức năng đó. Thử nghiệm một Pod BusyBox có log SIGTERM **chưa đủ** để xác nhận hệ thống nghiệp vụ không gián đoạn.

## 13. Dọn dẹp bài lab

Nếu sau thí nghiệm còn Pod `sigterm-demo` trong namespace thử nghiệm:

~~~bash
kubectl -n shutdown-lab get pods
kubectl -n shutdown-lab delete pod sigterm-demo --ignore-not-found
~~~

Khi chắc chắn `shutdown-lab` là namespace **do bạn tạo và chỉ chứa tài nguyên thử nghiệm**, có thể xóa:

~~~bash
kubectl -n shutdown-lab get all
kubectl -n shutdown-lab get pvc
kubectl delete namespace shutdown-lab
~~~

`kubectl get all` không liệt kê mọi loại đối tượng, nên trước khi xóa namespace cần xác nhận quyền sở hữu và dữ liệu. Không dùng thao tác dọn dẹp này với namespace dùng chung; đặc biệt, xóa namespace chứa PVC có thể kéo theo xóa volume vật lý theo chính sách lưu trữ.

## Ghi nhớ

Khi Kubernetes cần kết thúc Pod có kiểm soát, **API đánh dấu Pod đang xóa, endpoint bắt đầu rút khỏi luồng Service, kubelet chạy preStop (nếu có) rồi yêu cầu tiến trình dừng, thường bằng SIGTERM**. Ứng dụng phải tự ngừng nhận công việc mới, hoàn thành hoặc bàn giao việc đang chạy và đóng tài nguyên. `terminationGracePeriodSeconds` là **ngân sách thời gian chung của Pod**, mặc định thường là **30 giây**; preStop sử dụng một phần ngân sách đó. Nếu hết hạn, runtime có thể **SIGKILL**, vì vậy grace period cần được chọn dựa trên đo đạc, timeout và khả năng retry của ứng dụng. Readiness, EndpointSlice, rolling update, PDB và handler SIGTERM giải quyết những lớp khác nhau của bài toán; không cơ chế nào đơn lẻ bảo đảm không mất request hoặc dữ liệu khi node crash, OOM hay mất kết nối bất ngờ.
