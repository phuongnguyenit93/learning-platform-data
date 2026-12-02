# Tiếp nhận tín hiệu dừng và kết thúc êm trong thời gian được cấp

Trong module `DEVOPS_ORCHESTRATION_FUNDAMENTALS`, workload không chỉ cần khởi chạy và phục vụ yêu cầu mà còn phải kết thúc có trật tự khi được cập nhật, thu hẹp quy mô, xóa hoặc di chuyển khỏi node. Một Pod bị yêu cầu dừng sẽ có một khoảng thời gian để ngừng nhận công việc mới, hoàn tất công việc đang xử lý, đóng kết nối và giải phóng tài nguyên. Kubernetes cấp khoảng thời gian này bằng `terminationGracePeriodSeconds`.

Kết thúc êm (graceful termination) là sự phối hợp giữa control plane, kubelet, container runtime và chính ứng dụng. Kubernetes gửi tín hiệu dừng và thực hiện quy trình kết thúc; ứng dụng phải chủ động hiểu tín hiệu, dừng nhận việc mới và thoát trước khi hết thời hạn. Nếu tiến trình không kết thúc đúng hạn, container có thể bị buộc dừng bằng `SIGKILL`, khiến request hoặc công việc chưa hoàn tất bị gián đoạn.

## 1. Vì sao cần kết thúc êm?

Một tiến trình đang phục vụ có thể giữ request HTTP, giao dịch database, thông điệp chưa xác nhận, file đang ghi hoặc khóa tài nguyên. Nếu tiến trình bị kết thúc ngay lập tức, các hoạt động này có thể thất bại giữa chừng. Hệ quả có thể là:

- Client nhận lỗi kết nối hoặc phản hồi không đầy đủ.
- Request đang xử lý bị ngắt và client phải thử lại.
- Worker lấy một message nhưng chưa hoàn tất hoặc chưa xác nhận, dẫn tới xử lý lặp hoặc mất công việc nếu thiết kế hàng đợi không an toàn.
- Kết nối tới database, cache hoặc dịch vụ bên ngoài bị bỏ lại mà không được đóng đúng cách.
- Dữ liệu trong bộ đệm chưa được ghi xuống nơi lưu trữ bền vững.
- Một phiên bản mới bắt đầu phục vụ trong khi phiên bản cũ vẫn giữ các request hoặc tài nguyên chưa được giải phóng.

Các tình huống kết thúc Pod thường gặp gồm rollout Deployment, giảm số replica, xóa workload, `kubectl drain` để bảo trì node, eviction do áp lực tài nguyên và một số quy trình tự động thay thế Pod. Vì vậy, graceful termination là một phần của thiết kế ứng dụng và vận hành cluster, không chỉ là thao tác khi tắt máy.

## 2. Luồng kết thúc một Pod

Khi Pod được yêu cầu xóa, API Server ghi nhận yêu cầu và đặt `deletionTimestamp` cùng thời hạn grace period. Pod chuyển sang trạng thái kết thúc. Trong lúc đó, các thành phần mạng cập nhật EndpointSlice để đánh dấu endpoint đang terminating và không còn là endpoint sẵn sàng phục vụ thông thường. Kubelet trên node thực hiện quy trình dừng container.

```mermaid
flowchart TD
    A[Nhận yêu cầu xóa Pod] --> B[API Server đặt deletionTimestamp và grace period]
    B --> C[EndpointSlice đánh dấu endpoint terminating, không Ready]
    B --> D[Kubelet bắt đầu đếm thời gian kết thúc]
    D --> E{Có preStop hook?}
    E -->|Có| F[Chạy preStop]
    E -->|Không| G[Gửi SIGTERM]
    F --> G
    G --> H[Ứng dụng ngừng nhận việc mới và drain công việc]
    H --> I{Tiến trình thoát trước deadline?}
    I -->|Có| J[Runtime hoàn tất dừng container]
    I -->|Không| K[Gửi SIGKILL tới tiến trình còn lại]
    J --> L[Hoàn tất xóa Pod và dọn tài nguyên]
    K --> L
```

Một số hoạt động trong sơ đồ diễn ra song song. Việc cập nhật EndpointSlice và việc kubelet chạy hook dừng không phải một chuỗi đồng bộ toàn cluster. Thông tin endpoint cần được phân phối tới kube-proxy, data plane mạng hoặc load balancer bên ngoài; quá trình này có độ trễ. Vì thế, ứng dụng vẫn phải xử lý khả năng nhận thêm kết nối trong một khoảng ngắn sau khi bắt đầu shutdown.

## 3. `terminationGracePeriodSeconds` là ngân sách thời gian

`spec.terminationGracePeriodSeconds` xác định số giây Kubernetes dành cho việc kết thúc Pod. Giá trị mặc định là 30 giây nếu không khai báo. Thời gian này bắt đầu được tính khi quy trình xóa Pod bắt đầu; thời gian chạy `preStop` hook nằm bên trong ngân sách đó.

Ví dụ, nếu Pod có grace period 30 giây và `preStop` dùng 8 giây để chuyển ứng dụng sang chế độ drain, ứng dụng còn khoảng 22 giây sau khi nhận `SIGTERM` để hoàn tất và thoát. Không nên thiết kế theo giả định hook được cấp thêm một khoảng thời gian độc lập. Kubelet có thể xin gia hạn một lần ngắn (thường 2 giây) trong một số trường hợp hook còn chạy, nhưng đây là cơ chế dự phòng, không phải ngân sách cần dựa vào.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 3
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
          image: ghcr.io/example/checkout-api:3.2.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: http
```

Trong ví dụ này, Pod có tối đa 45 giây cho toàn bộ quá trình kết thúc. Endpoint `/internal/drain` là chức năng do ứng dụng cung cấp: khi nhận hook, ứng dụng chuyển sang trạng thái draining và ngừng nhận request mới. Sau đó kubelet gửi tín hiệu dừng; ứng dụng tiếp tục hoàn tất request đang xử lý, đóng kết nối và thoát. Endpoint phải phản hồi nhanh và không chờ toàn bộ thời gian drain nếu phần việc đó có thể thực hiện sau khi nhận `SIGTERM`.

Thời hạn cần dựa trên thời gian xử lý tối đa thực tế, thời gian drain kết nối, thời gian đóng pool và mức độ chấp nhận gián đoạn. Nếu đặt quá ngắn, tiến trình bị buộc dừng khi còn công việc. Nếu đặt quá dài, rollout, scale down hoặc drain node có thể kéo dài và giữ tài nguyên lâu hơn dự kiến.

## 4. `preStop`: chuẩn bị trước khi nhận tín hiệu dừng

`preStop` là lifecycle hook được kubelet chạy ngay trước khi yêu cầu container dừng. Hook có thể dùng `exec`, `httpGet` hoặc `tcpSocket` theo API Kubernetes. Nó thường dùng để thông báo ứng dụng bắt đầu drain, gọi endpoint nội bộ để ngừng nhận việc mới hoặc thực hiện một bước chuẩn bị ngắn.

Ví dụ với lệnh trong container:

```yaml
lifecycle:
  preStop:
    exec:
      command:
        - /app/bin/prepare-shutdown
        - --mode=drain
```

Hook chạy trong cùng thời hạn termination grace period. Nếu hook treo hoặc mất quá nhiều thời gian, ứng dụng còn ít thời gian hơn để xử lý `SIGTERM`. Hook cũng không nên là nơi thực hiện một quy trình sao lưu lớn hoặc đợi vô thời hạn một hệ thống bên ngoài.

Một số nguyên tắc khi thiết kế hook:

- Thực hiện đúng một nhiệm vụ ngắn và có timeout.
- Có thể chạy lặp an toàn nếu hệ thống gặp retry hoặc trạng thái shutdown đã bắt đầu.
- Không phụ thuộc vào việc mọi thành phần mạng đã cập nhật tức thì.
- Ghi log đủ để biết hook bắt đầu, hoàn tất hay thất bại.
- Không dùng `sleep` dài như giải pháp mặc định nếu ứng dụng có thể tự báo trạng thái draining và xử lý tín hiệu.

Hook thất bại không phải lý do để giữ Pod chạy vô thời hạn; quy trình kết thúc vẫn tiếp tục. Vì vậy, ứng dụng cần có cơ chế xử lý `SIGTERM` ngay cả khi hook không chạy thành công.

## 5. `SIGTERM` và `SIGKILL` khác nhau thế nào?

Khi `preStop` hoàn tất hoặc không được khai báo, kubelet yêu cầu container runtime gửi tín hiệu dừng tới tiến trình chính trong container. Thông thường tín hiệu đó là `SIGTERM`.

`SIGTERM` là yêu cầu kết thúc có trật tự. Ứng dụng có thể bắt tín hiệu và thực hiện cleanup: ngừng nhận request mới, hoàn tất request đang chạy, đóng kết nối, flush dữ liệu và thoát với mã trạng thái phù hợp. Tiến trình có quyền kết thúc sớm nếu đã hoàn tất.

`SIGKILL` buộc tiến trình kết thúc ngay và không thể bị bắt hoặc xử lý bởi ứng dụng. Khi grace period hết mà tiến trình vẫn còn, kubelet/runtime sẽ buộc dừng các tiến trình còn lại trong container. Khi đó, ứng dụng không có cơ hội chạy cleanup thông thường.

Vì vậy, ứng dụng phải xử lý `SIGTERM` như một phần của hợp đồng vòng đời. Không nên chỉ kiểm tra xem container có bị kill hay không; cần xác nhận chương trình thực sự nhận được tín hiệu và có đủ thời gian thoát.

## 6. Đảm bảo tiến trình chính nhận được tín hiệu

Trong container, tiến trình chính thường chạy với PID 1 trong PID namespace. Tiến trình này cần xử lý tín hiệu đúng cách và quản lý tiến trình con. Một lỗi phổ biến là khởi chạy ứng dụng thông qua shell wrapper nhưng shell không chuyển tiếp tín hiệu tới tiến trình con.

Ví dụ Dockerfile nên dùng dạng exec:

```dockerfile
ENTRYPOINT ["/app/server"]
```

Nếu cần shell script làm entrypoint, hãy dùng `exec` để thay shell bằng tiến trình ứng dụng:

```sh
#!/bin/sh
set -eu

prepare-config
exec /app/server
```

Với cách này, `/app/server` trở thành tiến trình chính và nhận tín hiệu dừng trực tiếp. Nếu script chạy ứng dụng ở nền rồi kết thúc hoặc giữ shell làm PID 1 mà không chuyển tiếp tín hiệu, ứng dụng có thể không nhận `SIGTERM` như mong đợi. Một init process nhỏ có thể cần thiết nếu container phải quản lý nhiều tiến trình con và thu gom zombie; lựa chọn đó cần được kiểm thử cùng runtime.

Ứng dụng cũng cần xử lý tín hiệu trong chính framework của nó. Ví dụ, HTTP server cần dừng nhận kết nối mới và đợi request đang chạy; worker cần ngừng lấy message mới và hoàn tất hoặc trả lại message theo quy tắc của hệ thống hàng đợi. Chỉ có PID 1 nhận tín hiệu không đồng nghĩa mọi worker con tự động hoàn tất an toàn.

## 7. Drain request và kết nối của dịch vụ HTTP

Một API server thường cần phối hợp ba việc: rời khỏi danh sách backend sẵn sàng, ngừng nhận request mới và hoàn tất request đang xử lý. Readiness probe cùng EndpointSlice giúp hệ thống mạng biết Pod không còn phù hợp để nhận lưu lượng thông thường. Tuy nhiên, việc truyền trạng thái tới mọi proxy và load balancer có thể mất thời gian.

Một trình tự ứng dụng có thể thực hiện:

1. Nhận yêu cầu bắt đầu shutdown từ `preStop` hoặc `SIGTERM`.
2. Đặt cờ `draining=true`; endpoint readiness trả về không sẵn sàng.
3. Ngừng nhận kết nối mới hoặc từ chối request mới bằng phản hồi phù hợp.
4. Tiếp tục xử lý các request đang chạy trong giới hạn thời gian.
5. Đóng listener, WebSocket, HTTP keep-alive và các kết nối tới dependency theo thứ tự phù hợp.
6. Đóng pool database/cache, flush telemetry và log quan trọng.
7. Thoát trước deadline của Pod.

Không phải ứng dụng nào cũng cần cùng một cách drain. Một API có request ngắn có thể kết thúc nhanh; dịch vụ streaming hoặc WebSocket cần chính sách thông báo và đóng phiên; một server xử lý upload cần quyết định hoàn tất, hủy hay cho client tiếp tục ở endpoint khác. Nếu request có thể dài hơn grace period, cần giới hạn thời gian request, hỗ trợ retry an toàn hoặc thiết kế tác vụ bất đồng bộ.

## 8. Drain worker và message queue

Worker xử lý message cần bảo đảm message không bị mất khi Pod dừng. Khi nhận `SIGTERM`, worker nên ngừng poll hoặc nhận message mới, sau đó xử lý những message đã nhận trong thời hạn được cấp. Nếu không thể hoàn tất, worker cần trả message về hàng đợi hoặc để cơ chế visibility timeout/lease hết hạn để worker khác có thể nhận lại.

Các thao tác xác nhận message phải được thiết kế idempotent. Khi worker hoàn tất xử lý nhưng chưa kịp ACK rồi bị dừng, message có thể được giao lại. Nếu thao tác nghiệp vụ không chịu được xử lý lặp, cần dùng idempotency key, transaction hoặc cơ chế deduplication phù hợp.

Một quy trình dừng worker có thể là:

- Đặt trạng thái `draining` và ngừng nhận job mới.
- Hoàn tất job đang chạy nếu còn đủ thời gian.
- Nếu sắp hết deadline, hủy có kiểm soát hoặc trả job về hàng đợi theo giao thức.
- Ghi nhận checkpoint nếu workload hỗ trợ resume.
- Đóng kết nối broker và thoát.

Không nên ACK message trước khi tác vụ nghiệp vụ đã hoàn tất bền vững. Ngược lại, nếu chỉ ACK sau khi xử lý mà không có idempotency, worker có thể xử lý lại khi bị dừng ở thời điểm giữa thao tác và ACK. Graceful shutdown giảm rủi ro nhưng không thay thế thiết kế giao dịch và xử lý lỗi của worker.

## 9. Nhiều container trong cùng Pod

Một Pod có thể chứa nhiều container, ví dụ ứng dụng chính và sidecar proxy hoặc log collector. Không nên giả định các container thông thường sẽ dừng theo thứ tự mà ứng dụng mong muốn. Nếu ứng dụng cần sidecar tiếp tục hoạt động trong khi drain, cần thiết kế giao thức phối hợp rõ ràng hoặc dùng cơ chế native sidecar được Kubernetes hỗ trợ ở phiên bản triển khai.

Native sidecar được khai báo dưới dạng init container có `restartPolicy: Always`; Kubernetes quản lý vòng đời để sidecar khởi chạy trước container ứng dụng và được dừng sau các container ứng dụng theo thứ tự sidecar phù hợp. Cần kiểm tra phiên bản cluster và cấu hình cụ thể trước khi dựa vào hành vi thứ tự này. Với các container thông thường, hãy thiết kế để việc dừng đồng thời hoặc không theo thứ tự không làm hỏng dữ liệu.

## 10. Kết thúc êm trong rollout và scale down

Khi Deployment rollout sang phiên bản mới, controller tạo Pod mới rồi giảm số Pod của ReplicaSet cũ theo chiến lược cập nhật. Khi Pod cũ bị xóa, quy trình graceful termination bắt đầu. Nếu ứng dụng drain chậm, rollout có thể kéo dài dù Pod mới đã sẵn sàng. `maxSurge` và `maxUnavailable` điều khiển số lượng Pod thêm vào hoặc có thể không khả dụng trong rollout; `terminationGracePeriodSeconds` quyết định thời gian dành cho từng Pod đang kết thúc.

Khi scale down, Kubernetes cũng phải chọn Pod để loại bỏ. Nếu ứng dụng có trạng thái cục bộ hoặc phân công shard, cần đảm bảo Pod được chọn có thể dừng mà không làm mất dữ liệu hay quyền sở hữu công việc. Có thể dùng readiness, preStop và giao thức điều phối ở tầng ứng dụng để đưa Pod vào trạng thái không nhận thêm việc trước khi tiến trình thoát.

PodDisruptionBudget (PDB) giúp giới hạn số Pod khả dụng có thể bị gián đoạn bởi các thao tác voluntary disruption sử dụng Eviction API, chẳng hạn `kubectl drain`. PDB không kéo dài grace period, không đảm bảo ứng dụng drain thành công và không ngăn mọi loại xóa Pod; controller rollout của Deployment/StatefulSet cũng không dùng PDB như cơ chế thay thế chiến lược rollout. Vì vậy, cần kết hợp PDB với readiness, chiến lược cập nhật và logic shutdown của ứng dụng.

## 11. Drain node và graceful node shutdown

`kubectl drain` đánh dấu node không còn nhận Pod mới và yêu cầu eviction các Pod phù hợp. Eviction API có thể bị giới hạn bởi PDB. Sau khi Pod được evict, mỗi Pod vẫn trải qua quy trình kết thúc với grace period của nó. Drain node vì vậy cần đủ thời gian cho cả việc evict, tạo Pod thay thế ở node khác và shutdown của workload cũ.

Graceful node shutdown là cơ chế riêng ở cấp kubelet khi hệ điều hành node chuẩn bị tắt. Nếu được bật và cấu hình, kubelet có thể phối hợp với quy trình shutdown của hệ điều hành để dừng Pod theo các khoảng thời gian dành cho workload thông thường và Pod quan trọng. Cơ chế này không giống việc xóa một Pod đơn lẻ; cần kiểm tra cấu hình kubelet, phiên bản Kubernetes và cách nền tảng thực hiện shutdown node.

## 12. Chọn thời hạn và đo lường shutdown

Không có một giá trị grace period phù hợp cho mọi ứng dụng. Hãy đo thời gian shutdown trong điều kiện gần thực tế, bao gồm tải cao, request dài, dependency chậm và thời điểm rollout nhiều Pod cùng lúc.

Có thể phân rã ngân sách thời gian như sau:

| Công đoạn | Ví dụ ngân sách | Nội dung |
|---|---:|---|
| Hook và chuyển trạng thái drain | 5 giây | Đánh dấu không sẵn sàng, báo proxy hoặc dừng nhận job mới. |
| Drain request/job đang chạy | 25 giây | Chờ công việc đang xử lý hoàn tất hoặc trả lại an toàn. |
| Đóng dependency và flush | 5 giây | Đóng pool, flush dữ liệu và telemetry quan trọng. |
| Dự phòng | 10 giây | Dành cho độ trễ mạng, scheduler/runtime và biến động tải. |
| **Tổng** | **45 giây** | Ví dụ để cấu hình `terminationGracePeriodSeconds: 45`. |

Các con số trên chỉ là ví dụ lập ngân sách. Nếu thời gian request tối đa là 60 giây thì grace period 45 giây không thể bảo đảm tất cả request hoàn tất. Cần điều chỉnh giới hạn request, hỗ trợ retry hoặc tăng thời hạn phù hợp với yêu cầu vận hành. Cũng cần bảo đảm thời hạn shutdown không vượt quá thời gian mà nền tảng hoặc hệ thống triển khai bên ngoài dành cho thao tác rollout/drain.

## 13. Chẩn đoán khi Pod không kết thúc đúng hạn

Khi Pod ở trạng thái `Terminating` lâu hoặc container thường xuyên bị buộc dừng, cần xác định nó đang chờ ở bước nào.

```bash
# Theo dõi Pod trong lúc kết thúc
kubectl get pod <pod-name> -w

# Xem thời điểm xóa, grace period và sự kiện
kubectl describe pod <pod-name>

# Xem log ứng dụng trước khi container kết thúc
kubectl logs <pod-name> --all-containers=true

# Xem log lần chạy trước nếu container đã restart
kubectl logs <pod-name> -c <container-name> --previous

# Kiểm tra endpoint của Service
kubectl get endpointslice -l kubernetes.io/service-name=<service-name> -o yaml

# Xem cấu hình thời gian và lifecycle của Pod
kubectl get pod <pod-name> -o yaml
```

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Pod `Terminating` lâu | Hook chờ vô hạn, tiến trình không thoát, volume detach chậm hoặc node/kubelet không phản hồi | Xem Events, log kubelet/runtime, thời điểm bắt đầu xóa và thời hạn grace period. |
| Container kết thúc với mã thường gặp 137 | Có thể đã bị SIGKILL sau timeout hoặc bị OOMKilled | Kiểm tra `reason`, `signal`, Events và log; mã 137 riêng lẻ không đủ kết luận nguyên nhân. |
| Request bị lỗi trong rollout | Endpoint propagation chậm, app vẫn nhận request khi đang drain hoặc grace period quá ngắn | Kiểm tra readiness, EndpointSlice, log request và thời gian xử lý đang chạy. |
| Worker xử lý lặp message | Message chưa ACK khi bị dừng hoặc thao tác không idempotent | Kiểm tra ACK/visibility timeout, lease và idempotency key. |
| Hook không chạy như mong đợi | Sai command/path/port, thiếu quyền hoặc endpoint không phản hồi | Xem cấu hình lifecycle, Events và log ứng dụng. |
| Ứng dụng không nhận SIGTERM | Shell wrapper giữ PID 1 hoặc ứng dụng không đăng ký handler | Kiểm tra entrypoint, process tree và cách framework xử lý signal. |

Mã thoát 143 thường xuất hiện khi tiến trình kết thúc do `SIGTERM`, còn 137 thường tương ứng với `SIGKILL`; đây chỉ là dấu hiệu gợi ý. OOM killer cũng có thể tạo mã 137. Hãy kết hợp exit code với trạng thái `reason`, signal, Events và log để kết luận.

## 14. Vì sao không nên force delete như cách shutdown thông thường?

Lệnh xóa Pod có thể chỉ định grace period khác, ví dụ `kubectl delete pod <pod-name> --grace-period=10`. Lệnh `kubectl delete pod <pod-name> --grace-period=0 --force` yêu cầu xóa cưỡng bức và bỏ qua thời gian chờ thông thường. Với force delete, API object có thể bị xóa trước khi xác nhận tiến trình trên node đã thực sự kết thúc. Nếu node bị cô lập mạng nhưng tiến trình vẫn chạy, workload controller có thể tạo Pod thay thế trong khi instance cũ chưa dừng.

Tình huống đó đặc biệt nguy hiểm với workload có trạng thái, writer database hoặc tiến trình nắm giữ lease/lock. Hai instance có thể cùng nghĩ rằng mình được quyền xử lý một phần dữ liệu. Chỉ dùng force delete khi đã hiểu trạng thái node và chấp nhận rủi ro trùng instance; đây không phải cách rút ngắn rollout thường ngày.

## 15. Checklist thiết kế graceful termination

- Ứng dụng có bắt `SIGTERM` và thoát có kiểm soát không?
- Tiến trình thực sự là PID 1 hoặc tín hiệu được chuyển tiếp đúng tới tiến trình chính không?
- Ứng dụng có ngừng nhận request/job mới và drain công việc đang chạy không?
- Readiness và EndpointSlice có giúp loại Pod khỏi backend thông thường không?
- Có tính đến độ trễ cập nhật của proxy/load balancer không?
- `preStop` có nhiệm vụ rõ ràng, timeout và không tiêu thụ hết grace period không?
- `terminationGracePeriodSeconds` có được đo theo tải và thời gian xử lý thực tế không?
- Worker có ACK, retry và idempotency an toàn không?
- Các container trong cùng Pod có phụ thuộc thứ tự shutdown không?
- Rollout, PDB, drain node và graceful node shutdown có được kiểm thử riêng không?
- Log, metric và trace có lưu được bằng hệ thống tập trung trước khi Pod biến mất không?

## 16. Những điểm cần nắm vững

- Khi Pod bị xóa, Kubernetes đặt thời điểm xóa và grace period; EndpointSlice được cập nhật trong khi kubelet bắt đầu dừng container.
- `terminationGracePeriodSeconds` mặc định là 30 giây; thời gian chạy `preStop` nằm trong ngân sách này.
- `preStop` chạy trước tín hiệu dừng; ứng dụng thường nhận `SIGTERM` và phải tự drain, đóng kết nối rồi thoát.
- Nếu tiến trình không kết thúc trước deadline, runtime có thể buộc dừng bằng `SIGKILL`; tín hiệu này không cho ứng dụng cơ hội cleanup.
- Tiến trình chính trong container cần nhận signal đúng cách; shell entrypoint nên dùng `exec` hoặc một init process phù hợp.
- Readiness và EndpointSlice hỗ trợ ngừng gửi lưu lượng mới nhưng propagation có độ trễ, nên ứng dụng vẫn cần xử lý request đến trong giai đoạn chuyển tiếp.
- PDB điều tiết voluntary eviction qua Eviction API; nó không thay thế logic shutdown hoặc kéo dài grace period.
- Force delete có thể xóa API object trước khi tiến trình trên node được xác nhận đã dừng; cần thận trọng với workload có trạng thái.

Khi thiết kế đúng quy trình kết thúc, workload có thể rời cluster hoặc được thay phiên bản mà giảm lỗi request, hạn chế mất công việc và giải phóng tài nguyên theo một thời hạn có thể dự đoán.
