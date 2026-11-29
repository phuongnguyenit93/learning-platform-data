# Giới hạn privileged container, host namespace và hostPath

Kubernetes giúp chạy workload dưới dạng Pod trên các node dùng chung, nhưng **Pod không tự động là một ranh giới bảo mật tuyệt đối giữa ứng dụng và máy chủ**. Những trường trong Pod spec như `securityContext.privileged`, `hostNetwork`, `hostPID`, `hostIPC` và volume `hostPath` có thể làm giảm hoặc vượt qua các lớp cách ly mà container runtime và hệ điều hành thường thiết lập. Một manifest sai trong cluster dùng chung có thể khiến ứng dụng truy cập tài nguyên node, ảnh hưởng workload khác hoặc làm lộ dữ liệu nhạy cảm.

Đối với đa số ứng dụng HTTP, worker, Job xử lý dữ liệu hay database được triển khai chuẩn, **không cần privileged container, không cần dùng namespace của host và không cần mount đường dẫn trên host**. Hãy xem đây là **những ngoại lệ có rủi ro cao** dành cho một số thành phần nền tảng đã được phê duyệt, thay vì một cách sửa lỗi permission nhanh chóng.

Bài học này thuộc chương **Bảo mật workload** trong mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Phạm vi mô-đun là nắm cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và **vận hành an toàn**. Chủ đề ở đây là hiểu chính xác các quyền đặc biệt của Pod, ngăn cấu hình không cần thiết và xây dựng quy trình kiểm chứng/ngoại lệ an toàn.

**Mục tiêu học tập:**

1. Nhận diện các trường có rủi ro: `privileged`, `hostNetwork`, `hostPID`, `hostIPC` và `volumes[].hostPath`.
2. Phân biệt **quyền root trong container**, Linux capabilities, privilege escalation, privileged container và việc chia sẻ các namespace của node.
3. Giải thích rủi ro đối với node, container khác, dữ liệu, socket quản trị và scheduling khi dùng `hostPath`.
4. Phân biệt **Pod Security Standards** (Privileged/Baseline/Restricted), **Pod Security Admission** (enforce/audit/warn) và RBAC/admission tùy chỉnh.
5. Viết Pod spec thông thường theo nguyên tắc least privilege bằng `securityContext`, seccomp, drop capabilities, non-root và volume ít quyền.
6. Hiểu tại sao việc tạo Pod gián tiếp từ Deployment/DaemonSet/Job và việc sửa namespace labels phải nằm trong thiết kế kiểm soát.
7. Thực hành trong namespace sandbox: một Pod Restricted hợp lệ, sau đó **chỉ server-side dry-run** để quan sát admission từ chối privileged, host namespaces và hostPath, **không chạy container nguy hiểm**.
8. Có checklist, runbook troubleshooting và tiêu chí review ngoại lệ cho node agent/CSI/CNI/log collector.

## 1. Ranh giới cách ly của container và Pod

Một container Linux thông thường dựa vào các cơ chế ở mức kernel/runtime, chẳng hạn namespaces, cgroups, Linux capabilities, seccomp, Linux Security Modules và giới hạn filesystem. Kubernetes điều phối những thuộc tính đó qua Pod spec cùng chính sách của cluster.

```mermaid
flowchart TD
    U["Dev / CI / GitOps tạo workload"] --> API["Kubernetes API server"]
    API --> AUTH["Authentication + Authorization/RBAC"]
    AUTH --> ADM["Admission: Pod Security và policy bổ sung"]
    ADM --> CTRL["Deployment/Job/DaemonSet controller"]
    CTRL --> POD["Pod spec cuối cùng"]
    POD --> KUBE["Kubelet + container runtime trên node"]
    KUBE --> ISO["Namespaces / cgroups / seccomp / capabilities"]
    ISO --> APP["Process ứng dụng"]
    POD -. "privileged / host namespace / hostPath có thể mở rộng quyền tiếp cận" .-> HOST["Kernel, network, filesystem và dịch vụ node"]
```

**Sự cách ly của container không tương đương một máy ảo độc lập.** Các container trên cùng node dùng chung kernel. Một số tùy chọn đặc quyền làm quá trình bên trong container tiếp xúc nhiều hơn với kernel, namespace hoặc filesystem của host.

### 1.1. Các lớp quản lý khác nhau

| Lớp | Thành phần | Câu hỏi kiểm soát |
| --- | --- | --- |
| Danh tính | ServiceAccount, token, authentication | Workload/CI đang dùng danh tính nào để gọi API? |
| Quyền API | RBAC/authorization | Danh tính được tạo/sửa Pod hoặc controller nào? |
| Kiểm tra Pod spec | Pod Security Admission, validating admission | Manifest có được tạo nếu xin đặc quyền nguy hiểm không? |
| Runtime | Kubelet, container runtime, Linux security | Process có quyền gì khi chạy trên node? |
| Kết nối | CNI, NetworkPolicy, node network | Process kết nối được tới đâu? |
| Storage | PVC/PV, `emptyDir`, `hostPath` | Container thấy file của ai, giữ dữ liệu bao lâu? |
| Giám sát | API audit, Events, telemetry | Ai đã xin quyền, workload nào đang vi phạm baseline? |

**Giới hạn quyền API không tự thay thế việc kiểm soát Pod spec.** Người dùng có quyền tạo/sửa Pod hoặc controller chứa Pod template có thể ảnh hưởng quyền runtime mà Pod nhận, tùy admission.

### 1.2. Ba câu hỏi phải trả lời khi đọc manifest

1. **Container được phép làm gì?** Kiểm tra `securityContext.privileged`, UID, capabilities, `allowPrivilegeEscalation` và seccomp.
2. **Container dùng namespace nào?** Kiểm tra `hostNetwork`, `hostPID`, `hostIPC` ở Pod spec.
3. **Container nhìn thấy dữ liệu nào?** Kiểm tra `volumes[].hostPath`, PVC, Secret, ServiceAccount token, mountPath và `readOnly`.

Chỉ kiểm tra `privileged: false` mà bỏ qua host namespaces và hostPath là chưa đủ.

## 2. `privileged` container: ý nghĩa và rủi ro

Trường nằm ở **securityContext của từng container**:

```yaml
# MẢNH CẤU HÌNH NGUY HIỂM — chỉ để nhận diện, không áp dụng.
containers:
  - name: node-tool
    image: example.invalid/node-tool:demo
    securityContext:
      privileged: true
```

`privileged: true` yêu cầu runtime chạy container với tập đặc quyền rất rộng, làm suy yếu nhiều giới hạn bảo mật thông thường. Tác động chính xác phụ thuộc container runtime, hệ điều hành, cấu hình cluster và các cơ chế sandbox bổ sung, nhưng **không được xem nó như một cách cấp quyền ghi cho một thư mục đơn lẻ**.

### 2.1. Vì sao `privileged` đặc biệt nhạy cảm?

- Container có thể nhận **nhiều Linux capabilities** và quyền truy cập thiết bị host hơn bình thường.
- Một số giới hạn seccomp/AppArmor/LSM hoặc cách runtime áp đặt chúng có thể bị thay đổi/giảm hiệu lực trong chế độ privileged; phải kiểm tra nền tảng cụ thể.
- Process có thể tương tác với tài nguyên kernel, thiết bị hoặc namespace nhạy cảm theo khả năng hệ điều hành/runtime.
- Nếu kết hợp với host namespace, hostPath hoặc socket quản trị node, **mức tác động có thể vượt khỏi Pod**.
- Một lỗi RCE trong ứng dụng có đặc quyền rộng có thể có tác động nghiêm trọng hơn lỗi trong container được sandbox theo default/restricted.

**Privileged container không đồng nghĩa “container được dùng nhiều CPU/RAM hơn”.** Giới hạn CPU/memory đến từ cgroups và `resources`, là một vấn đề khác với quyền kernel/host.

### 2.2. Bốn trường thường bị nhầm

| Trường | Thay đổi gì? | Kết luận quan trọng |
| --- | --- | --- |
| `runAsUser: 0` | Process chạy với UID 0 trong môi trường container | Root UID **không tự đồng nghĩa** với `privileged: true` |
| `capabilities.add` | Thêm capability Linux được chỉ rõ | Có thể mở quyền hẹp hơn privileged, vẫn cần review |
| `allowPrivilegeEscalation: false` | Hạn chế tăng đặc quyền thông qua một số cơ chế process execution | Không xóa các quyền/capabilities đã được cấp sẵn |
| `privileged: true` | Yêu cầu chế độ đặc quyền rộng của runtime | Rủi ro cao; thường bị chặn bởi Pod Security Baseline/Restricted |

Khi cần quyền truy cập cụ thể, hãy xét **API/volume/permission đúng nhu cầu** và các capability tối thiểu được chính sách cho phép, **không dùng `privileged: true` như câu trả lời mặc định cho lỗi `Permission denied`**.

### 2.3. Ví dụ sửa sai cách

Ứng dụng ghi `/var/cache/app` bị lỗi `Permission denied`. Thay vì bật privileged, hãy kiểm tra:

1. Process UID/GID và quyền của volume.
2. `volumeMounts[].readOnly` và `readOnlyRootFilesystem`.
3. Volume có phải `emptyDir`/PVC đúng mục đích hay không.
4. `fsGroup` và ownership khi storage provider hỗ trợ.
5. Ứng dụng có cố ghi vào image layer đang được khóa thay vì mount scratch không.

Trong nhiều trường hợp, một volume `emptyDir` được mount vào đường ghi thích hợp đã giải quyết vấn đề mà **không cần tăng đặc quyền**.

## 3. `hostNetwork`: dùng network namespace của node

`hostNetwork` là trường của **Pod spec**:

```yaml
# Mảnh Pod.spec nguy hiểm trong môi trường multi-tenant.
hostNetwork: true
```

Khi bật, Pod dùng network namespace của host thay vì network namespace riêng thông thường. Hệ quả có thể gồm:

- Process nhìn thấy mạng từ góc nhìn **node**, không còn cùng bối cảnh địa chỉ IP/port như Pod thông thường.
- Port do process bind có thể **tranh chấp với dịch vụ đang chạy trên node**.
- Địa chỉ `localhost/127.0.0.1` mang ý nghĩa của **network namespace host**, nên rủi ro tiếp cận dịch vụ chỉ nghe trên loopback node phải được đánh giá.
- Cách CNI/NetworkPolicy xử lý traffic tới/từ Pod dùng hostNetwork **có thể khác Pod thường hoặc không được enforce như kỳ vọng**.
- DNS cần chú ý `dnsPolicy: ClusterFirstWithHostNet` khi workload hostNetwork thật sự muốn cơ chế phân giải tên dịch vụ Kubernetes.

**Không bật `hostNetwork` chỉ để “Pod nói chuyện được với Service” hoặc để mở cổng ứng dụng.** Thông thường dùng `Service`, Ingress/Gateway và NetworkPolicy thích hợp.

### 3.1. `hostNetwork` khác `hostPort` và NodePort

| Cấu hình | Tác dụng | Khác biệt |
| --- | --- | --- |
| `hostNetwork: true` | Pod dùng network namespace của node | Chia sẻ bối cảnh host network rộng hơn |
| `ports[].hostPort` | Yêu cầu ánh xạ một cổng host cho container theo cơ chế CNI/runtime | Không nhất thiết chia sẻ toàn bộ network namespace |
| Service `type: NodePort` | Expose Service qua cổng node do kube-proxy/dataplane xử lý | Là cấu hình Service, không cấp host namespace cho container |
| Service `type: ClusterIP` | Endpoint nội bộ cluster | Không cấp host namespace |
| Ingress/Gateway | Điều phối truy cập HTTP/TCP/UDP theo controller | Không cần ứng dụng có hostNetwork |

Một số thành phần CNI, node networking hoặc daemon hạ tầng có thể cần hostNetwork để làm việc theo thiết kế. Đó là **ngoại lệ nền tảng**, không phải cấu hình mặc định của ứng dụng.

### 3.2. DNS của Pod hostNetwork

```yaml
# Chỉ minh họa trường khi hostNetwork có chủ đích.
hostNetwork: true
dnsPolicy: ClusterFirstWithHostNet
```

Nếu không cân nhắc DNS policy, hành vi tìm kiếm tên Service có thể khác kỳ vọng. Nhưng **đặt `ClusterFirstWithHostNet` không làm hostNetwork trở nên an toàn**; nó chỉ giải quyết một phần DNS.

## 4. `hostPID`: dùng PID namespace của node

```yaml
# Mảnh Pod.spec, không dùng trên workload app thông thường.
hostPID: true
```

Thông thường, tiến trình trong container có bối cảnh PID namespace riêng. Khi `hostPID: true`, container chia sẻ PID namespace của node và có thể **nhìn thấy nhiều tiến trình của host**, tùy các giới hạn hệ điều hành đang áp dụng.

Rủi ro:

- Lộ thông tin về process, arguments hoặc cấu trúc workload khác đang chạy trên node.
- Nếu process có quyền hệ điều hành/capability phù hợp, có thể **tương tác không mong muốn với process host**.
- Khó phân định ranh giới quan sát và điều khiển giữa các tenant.
- Kết hợp `hostPID` với privileged/host filesystem có thể mở rộng nguy cơ vượt ranh giới Pod.

**Thấy PID không có nghĩa tự động được điều khiển mọi process**, vì UID, capabilities, LSM và các chính sách kernel vẫn có vai trò. Tuy nhiên bề mặt được tiếp cận **lớn hơn rõ rệt** so với Pod không chia sẻ PID namespace host.

### 4.1. `hostPID` khác `shareProcessNamespace`

```yaml
# Mảnh Pod.spec về chia sẻ process giữa container trong CÙNG Pod.
shareProcessNamespace: true
```

`shareProcessNamespace: true` làm các container **trong cùng Pod** chia sẻ PID namespace Pod, **không đồng nghĩa** chia sẻ PID namespace của node như `hostPID: true`. Đây vẫn là lựa chọn phải review khi sidecar có thể quan sát process khác, nhưng ranh giới host khác với `hostPID`.

Không dùng `hostPID: true` chỉ để sidecar biết PID của container app; hãy đánh giá nhu cầu `shareProcessNamespace` và công cụ quan sát ít đặc quyền hơn.

## 5. `hostIPC`: dùng IPC namespace của node

```yaml
# Mảnh Pod.spec, không áp dụng cho ứng dụng dùng chung.
hostIPC: true
```

IPC namespace liên quan tới một số tài nguyên giao tiếp liên tiến trình, như **System V IPC** và POSIX message queues theo cơ chế Linux. Khi `hostIPC: true`, Pod có thể chia sẻ IPC namespace với host.

Nguy cơ gồm:

- Tiếp cận các tài nguyên IPC của node/tiến trình khác mà quyền hệ điều hành cho phép.
- Xung đột hoặc ảnh hưởng đến cơ chế IPC dùng chung.
- Phơi lộ thông tin hoặc gây khó khăn cho điều tra khi namespace không tách biệt.

Không nhầm `hostIPC` với việc **hai container trong cùng Pod chia sẻ network namespace** (hành vi Pod thông thường), với **`emptyDir` dùng chung file** hoặc với chức năng IPC của một ứng dụng Java/Linux chạy nội bộ.

### 5.1. Tổng hợp ba host namespace

| Trường | Namespace host được dùng | Rủi ro chính |
| --- | --- | --- |
| `hostNetwork: true` | Network | Port/loopback/traffic host, NetworkPolicy caveats |
| `hostPID: true` | PID/process | Process visibility và tương tác với host process theo quyền |
| `hostIPC: true` | IPC | Tài nguyên IPC của host |
| Không khai báo hoặc `false` | Tách host namespace tương ứng theo cấu hình runtime | Mức cách ly mặc định tốt hơn cho app |

**Pod Security Standards Baseline và Restricted cấm cả ba trường host namespace khi đặt `true`.** Đây là kiểm soát rõ ràng, không phụ thuộc việc container có đặt `privileged: false` hay không.

## 6. `hostPath`: mount filesystem thực của node

`hostPath` đưa một đường dẫn trên filesystem của **node đang chạy Pod** vào container. Khác `emptyDir` do kubelet quản lý theo vòng đời Pod, đường dẫn `hostPath` có thể tồn tại qua nhiều Pod và có nội dung khác nhau giữa các node.

```yaml
# MẪU ĐỂ PHÂN TÍCH RỦI RO, KHÔNG ÁP DỤNG.
volumes:
  - name: host-cache
    hostPath:
      path: /var/tmp/example-node-cache
      type: Directory
containers:
  - name: app
    image: busybox:1.36
    volumeMounts:
      - name: host-cache
        mountPath: /cache
        readOnly: true
```

Đoạn trên là **mảnh Pod spec**; `/var/tmp/example-node-cache` được hiểu trên node, không phải máy chạy `kubectl`. Việc chọn đường dẫn tương đối vô hại **không làm hostPath phù hợp với ứng dụng thông thường**.

### 6.1. Vì sao `hostPath` là đường vượt ranh giới tin cậy?

Khi có quyền mount đường dẫn host, container có thể được tiếp cận:

- Dữ liệu của node hoặc workload khác cùng node.
- File cấu hình, log hoặc metadata nhạy cảm trên host.
- Unix socket của dịch vụ quản trị/runtime nếu mount tới đường dẫn liên quan.
- Tệp/thư mục có owner và permission không tương ứng với app.
- Thiết bị hoặc tài nguyên đặc biệt khi Pod/hostPath type cho phép.

**Mount một socket quản trị là rủi ro riêng nghiêm trọng**: giao tiếp với daemon có thể cho phép thao tác theo quyền của daemon. Ngay cả mount được khai báo read-only cũng **không thể được xem là cơ chế chặn mọi hành vi qua socket**, vì Unix socket không hoạt động như file văn bản bình thường.

### 6.2. Dữ liệu trên node không đi theo Pod

```text
Node A: /var/tmp/example-node-cache → dữ liệu A
Node B: /var/tmp/example-node-cache → dữ liệu B hoặc không tồn tại

Pod chạy trên A → nhìn thấy A
Deployment thay Pod sang B → nhìn thấy B / lỗi mount / thư mục mới
```

Scheduler **không tự biết tính nhất quán/nội dung của từng hostPath** như một PV/PVC được quản lý theo topology. `hostPath` không phải giải pháp lưu trữ bền vững cho database chỉ vì file đôi khi còn sau khi xóa Pod.

Nếu yêu cầu dữ liệu sống qua Pod replacement và node failure, cần **PVC/PV, storage backend, backup/replication phù hợp**, không dùng hostPath để “né” StorageClass.

### 6.3. Các `hostPath.type` thường gặp

| `type` | Ý nghĩa | Điều không bảo đảm |
| --- | --- | --- |
| Rỗng | Không kiểm tra kiểu đường dẫn bằng loại này | Không bảo đảm path an toàn |
| `Directory` | Path phải là thư mục đã tồn tại | Không bảo đảm owner/quyền/dữ liệu |
| `DirectoryOrCreate` | Nếu thiếu, kubelet có thể tạo thư mục trên node | Không bảo đảm dữ liệu ở node cũ được copy sang |
| `File` | Path phải là file đã tồn tại | Không bảo đảm nội dung file được phép đọc |
| `FileOrCreate` | Nếu thiếu, kubelet có thể tạo file | Không tự tạo mọi thư mục cha còn thiếu |
| `Socket` | Path phải là Unix socket | Không giảm quyền của daemon đằng sau socket |
| `CharDevice` | Path phải là character device | Không phân loại thiết bị có an toàn hay không |
| `BlockDevice` | Path phải là block device | Có thể tác động storage/thiết bị host |

`DirectoryOrCreate`/`FileOrCreate` thường tạo đối tượng với owner/permission tương ứng với kubelet, nên container non-root có thể **không ghi được**. Không sửa lỗi đó bằng `privileged: true` nếu bài toán có thể chuyển sang `emptyDir` hoặc PVC.

### 6.4. `readOnly` hữu ích nhưng chưa đủ

```yaml
# Mảnh mount minh họa, không phải cơ chế phê duyệt hostPath.
volumeMounts:
  - name: host-cache
    mountPath: /cache
    readOnly: true
```

Mount read-only làm giảm khả năng sửa file host qua mount này, nhưng:

1. File host nhạy cảm vẫn có thể bị **đọc**.
2. Mount socket/thiết bị có semantics khác file thường và cần đánh giá riêng.
3. Người có quyền tạo Pod tùy ý có thể yêu cầu mount khác nếu admission không kiểm soát.
4. Vấn đề data locality, node failure và dữ liệu tồn lưu vẫn còn.
5. Không ngăn mọi rủi ro do container privileged hoặc host namespace đi kèm.

**Không coi `readOnly: true` là lý do đủ để cho phép mọi hostPath trong một namespace đa tenant.**

## 7. So sánh các lựa chọn an toàn hơn

Trước khi xin ngoại lệ hostPath hoặc privileged, hãy chọn đúng cơ chế đáp ứng nhu cầu.

| Nhu cầu | Giải pháp ưu tiên | Điều cần tránh |
| --- | --- | --- |
| Cache/file tạm có thể tái tạo | `emptyDir` có giới hạn dung lượng | `hostPath` cache trên node tùy ý |
| File tạm nhỏ cần tốc độ RAM | `emptyDir.medium: Memory`, tính memory budget | Không tính memory pressure/OOM |
| Lưu dữ liệu cần giữ qua Pod thay thế | PVC/PV qua StorageClass/CSI | Dùng hostPath thay cơ chế persistence |
| Cấu hình không nhạy cảm | ConfigMap volume | Mount file cấu hình host |
| Credential của ứng dụng | Secret/projected identity với quyền tối thiểu | Sao chép credential node vào Pod |
| Truy cập app qua mạng | ClusterIP/Ingress/Gateway/LoadBalancer | Bật hostNetwork chỉ để expose app |
| Quan sát Pod/log | Metrics, logs, tracing, API read-only RBAC | Xin hostPID/privileged cho mọi agent |
| Truy cập thông tin node cho platform daemon | API/telemetry có sẵn; ngoại lệ hẹp nếu thật sự cần | Cấp quyền host rộng cho tenant |
| Sửa lỗi ghi filesystem container | Mount đúng volume + UID/GID/fsGroup | Chuyển app sang privileged |
| Dùng port nhỏ hơn 1024 | Port không đặc quyền hoặc capability tối thiểu theo policy | Privileged chỉ để bind port |

### 7.1. `emptyDir` không phải hostPath đổi tên

```yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 128Mi
```

`emptyDir` là volume tạm do kubelet quản lý theo vòng đời Pod; khi Pod bị thay thế, dữ liệu không đi theo. Dù thường nằm trên filesystem node, nó **không cấp quyền chọn tùy ý đường dẫn host** như `hostPath`. Với dữ liệu không thể mất, dùng PVC/backup phù hợp.

### 7.2. `local` PersistentVolume khác hostPath

Local PV sử dụng PV/PVC và `nodeAffinity` để scheduler hiểu volume gắn node cụ thể. Nó không tự di chuyển dữ liệu khi node hỏng, nhưng **quản lý binding/topology khác hostPath**. Lựa chọn này cần vận hành node/storage và quy trình backup riêng.

### 7.3. Không mặc định mọi CNI hoặc CSI đều cần host quyền rộng

Một số plugin CNI/CSI thật sự cần tương tác với node, nhưng mức yêu cầu khác nhau theo driver, hệ điều hành và cách triển khai. Đừng sao chép nguyên một chart có `privileged: true`, `hostNetwork: true` và nhiều hostPath vào ứng dụng chỉ vì “plugin mẫu dùng vậy”.

## 8. Pod Security Standards: Privileged, Baseline, Restricted

**Pod Security Standards (PSS)** là bộ hồ sơ bảo mật Pod do Kubernetes định nghĩa. Ba mức phổ biến:

| Hồ sơ | Mục đích | Privileged container | Host namespaces | hostPath |
| --- | --- | --- | --- | --- |
| **Privileged** | Mức không hạn chế theo các kiểm soát PSS; dành cho workload nền tảng đặc biệt | Không bị PSS chặn chỉ vì trường này | Không bị PSS chặn chỉ vì trường này | Không bị PSS chặn chỉ vì volume này |
| **Baseline** | Ngăn các cơ chế leo thang đặc quyền đã biết cho workload phổ biến | **Cấm** | **Cấm `hostNetwork/hostPID/hostIPC=true`** | **Cấm** |
| **Restricted** | Hạn chế nghiêm ngặt hơn, theo thực hành hardening | **Cấm** | **Cấm** | **Cấm** |

**Phải phân biệt tên profile “Privileged” với `securityContext.privileged: true`:** profile Privileged nghĩa là **PSS không áp bộ hạn chế Baseline/Restricted**, không phải mọi Pod trong namespace sẽ tự động chạy privileged.

### 8.1. Baseline và Restricted cùng chặn ba nhóm chính

Một Pod không đạt Baseline nếu có:

- Container có `securityContext.privileged: true`.
- Pod có `hostNetwork: true`, `hostPID: true` hoặc `hostIPC: true`.
- Volume `hostPath`.

Restricted cũng chặn những cấu hình đó và có thêm các yêu cầu về **non-root**, `allowPrivilegeEscalation: false`, capabilities, seccomp, volume types và các kiểm soát khác theo phiên bản chính sách.

**Baseline không có nghĩa mọi container phải non-root, hoặc root filesystem luôn read-only.** Restricted cũng không mặc định bắt buộc `readOnlyRootFilesystem: true` theo mọi phiên bản PSS; đây vẫn là hardening bổ sung nên cân nhắc.

### 8.2. Không “cho phép một hostPath read-only” bằng Baseline/Restricted

Trong tiêu chuẩn PSS, Baseline/Restricted không phân biệt hostPath “an toàn” dựa trên `path` hay `readOnly` rồi cho qua. **hostPath bị cấm như một loại volume** tại hai mức này.

Nếu một node agent có ngoại lệ path cụ thể, tổ chức cần thiết kế **namespace/identity riêng và admission policy bổ sung** để giới hạn đường dẫn, quyền mount, image và người tạo Pod. **Không coi việc chuyển namespace sang Privileged là một whitelist hostPath tự động an toàn.**

### 8.3. Kiểm tra cả init container và ephemeral container

Đánh giá bảo mật không chỉ xem `containers[0]`:

- `spec.containers[]`: container chính.
- `spec.initContainers[]`: init containers; có thể gồm sidecar-style init container theo phiên bản/kỹ thuật triển khai.
- `spec.ephemeralContainers[]`: container tạm phục vụ debug khi được thêm qua API.
- Các `volumes[]` và host namespace ở mức Pod dùng chung tác động các container liên quan.

Một app container được cấu hình an toàn không “hợp thức hóa” một init container privileged hoặc volume hostPath cùng Pod.

## 9. Pod Security Admission: enforce, warn, audit

**Pod Security Admission (PSA)** là một admission controller thực thi các mức PSS theo namespace và cấu hình cluster. Có ba chế độ chính:

- **`enforce`**: từ chối việc tạo/cập nhật Pod vi phạm profile được áp dụng trong những trường hợp được kiểm tra.
- **`warn`**: trả cảnh báo cho người dùng/client khi Pod không phù hợp, **không tự từ chối**.
- **`audit`**: gắn thông tin vi phạm vào audit event liên quan theo cơ chế API server, **không tự từ chối**.

Một namespace có thể đặt các chế độ khác nhau, ví dụ enforce Baseline, warn/audit Restricted để tiến tới nâng baseline.

### 9.1. Namespace mẫu Restricted

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: workload-security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Đây là cấu hình **cho một namespace sandbox mới**. Không áp labels này lên namespace hệ thống, ingress controller, CNI/CSI hoặc namespace nhiều đội đang sử dụng nếu chưa kiểm kê workload.

Tổ chức có thể pin version bằng các label như `pod-security.kubernetes.io/enforce-version`, `warn-version` và `audit-version` (ví dụ một minor version phù hợp với cluster), nhưng **không đoán version cụ thể** và không pin vĩnh viễn một policy cũ thiếu kiểm soát. Phiên bản PSS có thể thay đổi giữa các phiên bản Kubernetes; review khi nâng cấp cluster.

### 9.2. Luồng từ manifest đến admission

```mermaid
flowchart TD
    REQ["Tạo Pod / controller tạo Pod"] --> RBAC{"Authorization cho request?"}
    RBAC -- "Không" --> FORB["403 do quyền API"]
    RBAC -- "Có" --> PSA{"PSA enforce profile nào?"}
    PSA -- "Restricted / Baseline và vi phạm" --> DENY["Pod bị từ chối; thông báo chỉ rõ vi phạm"]
    PSA -- "Cho phép / ngoại lệ" --> OTHER["Admission khác + validation"]
    OTHER --> STORE["Pod được lưu và tiếp tục schedule"]
    PSA -. "warn/audit" .-> REPORT["Cảnh báo / audit evidence"]
```

**RBAC trả `yes` cho `create pods` không bảo đảm Pod privileged được tạo**, vì PSA đánh giá nội dung Pod spec sau authorization.

### 9.3. Những giới hạn cần hiểu

- PSA **không sửa** Pod để tự xóa `hostPath` hoặc tự thêm `securityContext`; chính sách đánh giá/từ chối/cảnh báo.
- PSA không quyết định quyền đọc Secret/PVC của từng Pod hay cho phép network egress; cần RBAC, admission, CSI/CNI và policy bổ sung.
- PSA có **exemptions** được cấu hình ở cấp admission (như identity, namespace, RuntimeClass tùy hỗ trợ), nên kết quả có thể khác với một danh tính được miễn trừ.
- Pod được tạo **gián tiếp qua Deployment/Job/DaemonSet** vẫn chịu admission tại thời điểm Pod được tạo; controller có thể ghi Event nếu Pod template không hợp lệ.
- Controller/workload đã chạy trước khi namespace chuyển profile không nhất thiết lập tức bị kết thúc; cần kiểm kê/rollout theo quy trình.

Nếu kiểm thử với tài khoản nằm trong danh sách exemption của platform, một Pod nguy hiểm có thể không bị PSA từ chối. **Không dùng kết quả đó để khẳng định namespace đã được bảo vệ cho mọi principal.**

## 10. Hardening Pod bình thường mà không cần quyền host

Một cấu hình mặc định cho ứng dụng thông thường nên hướng tới:

- UID non-root (khi image tương thích).
- `allowPrivilegeEscalation: false`.
- `capabilities.drop: ["ALL"]` và chỉ add capability thực sự được phép nếu cần.
- `seccompProfile.type: RuntimeDefault` (hoặc Localhost profile đã được quản trị).
- `readOnlyRootFilesystem: true` khi ứng dụng tương thích, mount `emptyDir`/PVC vào thư mục cần ghi.
- `automountServiceAccountToken: false` nếu workload không cần gọi Kubernetes API hay workload identity token.
- Không bật `privileged`; không chia sẻ host namespaces; không dùng hostPath.
- Requests/limits CPU/memory/ephemeral-storage, health checks và graceful shutdown phù hợp.

### 10.1. Mẫu Pod Restricted hợp lệ cho lab

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: secure-demo
  labels:
    app: workload-security-lab
spec:
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo 'secure pod started'; sleep 600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 8Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Đây là Pod **không cần ServiceAccount token**, không mount host filesystem và không dùng host namespaces. `readOnlyRootFilesystem` bảo vệ thêm root filesystem của image; nếu app cần file tạm, mount một `emptyDir` nhỏ vào thư mục được phê duyệt.

**Không coi manifest an toàn này là template áp dụng nguyên xi mọi production app.** Image có thể cần UID/GID khác, certificate store, writable temp directory, readiness probe hoặc quyền file cụ thể. Cần test khả năng chạy trước khi enforce.

### 10.2. Phân biệt hardening và nhu cầu nghiệp vụ

| Nhu cầu | Field/biện pháp | Chú ý |
| --- | --- | --- |
| Chạy non-root | `runAsNonRoot`, `runAsUser` | Image/filesystem permissions phải hỗ trợ |
| Ngăn tăng đặc quyền | `allowPrivilegeEscalation: false` | Không thay việc bỏ capability ban đầu |
| Giảm quyền Linux | `capabilities.drop: ["ALL"]` | Một vài app có thể cần capability cụ thể được duyệt |
| Hạn chế syscall | `seccompProfile: RuntimeDefault` | Chú ý runtime/kernel compatibility |
| Không ghi vào root filesystem image | `readOnlyRootFilesystem: true` | Cấp volume cho thư mục ghi tạm hợp lệ |
| Không tự cấp API token | `automountServiceAccountToken: false` | Review cloud workload identity/sidecar |
| Không tiếp cận host | `privileged: false`, `host*=false`, không hostPath | Admission cần kiểm soát để tránh override |
| Phục vụ HTTP | `Service` và health probes | Không cần hostNetwork |

### 10.3. `privileged: false` không đủ làm policy bảo mật

Một Pod có thể khai báo `privileged: false` nhưng vẫn xin `hostPID: true` hoặc mount hostPath. Ngược lại, một Pod không dùng host namespaces vẫn có thể xin privileged ở container.

Do đó hãy đánh giá **toàn bộ Pod spec và sự khác biệt sau admission**, không chỉ một trường kiểm tra nhanh.

## 11. RBAC, ServiceAccount và quyền tạo Pod

**Ai được phép tạo Pod** là vấn đề quan trọng ngang với **Pod có thể xin đặc quyền gì**.

### 11.1. Quyền tạo Pod có thể trở thành quyền runtime gián tiếp

Giả sử người dùng được:

```text
create pods           trong namespace tenant
patch deployments     trong namespace tenant
create jobs           trong namespace tenant
```

Nếu admission không chặn, người đó có thể đề xuất Pod hoặc Pod template chứa:

- `securityContext.privileged: true`.
- `hostNetwork: true`, `hostPID: true`, `hostIPC: true`.
- `volumes[].hostPath` trỏ vào đường dẫn node.
- ServiceAccount có quyền API cao hoặc Secret/PVC chứa dữ liệu nhạy cảm.

Vì vậy không đủ nếu chỉ bảo vệ quyền `get secrets`, `get nodes` hay `patch clusterroles`. **Quyền tạo workload phải được ghép với policy hạn chế Pod spec**.

### 11.2. Pod controller và admission

Deployment, DaemonSet, Job, CronJob, StatefulSet đều chứa Pod template ở các vị trí khác nhau:

| Workload | Đường chứa Pod spec |
| --- | --- |
| Pod trực tiếp | `Pod.spec` |
| Deployment | `Deployment.spec.template.spec` |
| StatefulSet | `StatefulSet.spec.template.spec` |
| DaemonSet | `DaemonSet.spec.template.spec` |
| Job | `Job.spec.template.spec` |
| CronJob | `CronJob.spec.jobTemplate.spec.template.spec` |

Khi một controller tạo Pod từ template vi phạm PSA, **Pod có thể bị từ chối và controller tiếp tục báo Event**, dù object Deployment/Job đã được tạo thành công. Một số chế độ admission có thể cảnh báo sớm tại lúc tạo controller template; **không dùng việc Deployment object được chấp nhận để khẳng định Pod có thể chạy**.

### 11.3. Quyền sửa nhãn namespace là quyền ảnh hưởng security boundary

Nếu một developer có quyền thay `pod-security.kubernetes.io/enforce` từ `restricted` sang `privileged` trên namespace, họ có thể làm yếu chính sách bảo vệ workload trong namespace đó (tùy admission/authorization bổ sung).

Vì vậy:

- Giới hạn `patch/update namespaces` cho platform operator có thẩm quyền.
- Audit thay đổi namespace labels.
- Dùng tổ chức policy/GitOps để bảo vệ baseline, tránh tùy tiện hạ chuẩn.
- Không tự sửa namespace dùng chung để vượt lỗi PSA.

### 11.4. ServiceAccount automount là kiểm soát bổ sung

Đối với workload không cần gọi API, `automountServiceAccountToken: false` giảm credential được cấp tự động. **Điều đó không làm privileged/hostPath an toàn**: một container không có API token vẫn có thể đe dọa node nếu runtime quyền quá rộng.

Ngược lại, một Pod Restricted vẫn cần RBAC đúng nếu process thật sự gọi API. **Least privilege cần thiết ở cả API và runtime**.

## 12. Ngoại lệ cho CNI, CSI, log collector và node agents

Một số thành phần nền tảng có thể thật sự cần quan sát hoặc tác động đến node:

- CNI/dataplane cần thao tác network trên node theo thiết kế.
- CSI node plugin cần mount hoặc tương tác thiết bị/filesystem theo driver.
- Log collector cần đọc đường dẫn log node.
- Monitoring/security agent cần một số thông tin process/host hoặc API.
- Node maintenance agent cần quyền có phạm vi được phê duyệt.

Tuy nhiên, **“là agent” không tự động đồng nghĩa phải privileged, hostNetwork, hostPID và hostPath cùng lúc**.

### 12.1. Quy trình phê duyệt ngoại lệ

1. **Lý do kỹ thuật:** chức năng nào không thực hiện được bằng API/telemetry thông thường hoặc volume an toàn hơn?
2. **Quyền tối thiểu:** cụ thể cần hostNetwork, hostPID, hostIPC, capability, device hoặc path nào?
3. **Phạm vi node:** chỉ chạy ở node pool/nodes nào, có cần taints/tolerations/affinity riêng không?
4. **Image provenance:** image được ký/kiểm tra lỗ hổng, version pin và chủ sở hữu cập nhật?
5. **Namespace/SA riêng:** người nào được create/patch DaemonSet; ServiceAccount có RBAC tối thiểu?
6. **Đường mount:** path tuyệt đối cần thiết, read-only nơi phù hợp; không mount toàn bộ filesystem host chỉ để đọc một file.
7. **Điều khiển egress:** NetworkPolicy/firewall/egress gateway theo khả năng CNI, nhất là với hostNetwork.
8. **Admission:** ngoại lệ áp dụng cho identity, namespace, workload/image/path đã duyệt; không mở cho tất cả tenant.
9. **Audit/cảnh báo:** theo dõi Pod nguy hiểm mới được tạo hoặc spec bị thay đổi.
10. **Thời hạn:** owner, thời điểm review lại và kế hoạch loại bỏ ngoại lệ khi driver hỗ trợ chế độ ít quyền hơn.

### 12.2. Vì sao ngoại lệ namespace rộng có thể nguy hiểm?

Nếu đội ứng dụng có quyền tạo Pod tùy ý trong một namespace được đặt `enforce: privileged` để hỗ trợ node agent, họ có thể tạo workload khác với quyền host rộng nếu không có admission bổ sung.

Một thiết kế tốt hơn thường là **namespace do nền tảng sở hữu**, chỉ có platform CI/operator được tạo/sửa workload, kèm validating policy kiểm soát image, hostPath, privilege và ServiceAccount. Có thể dùng node pool chuyên dụng để giảm phạm vi ảnh hưởng.

### 12.3. Cách đánh giá read-only hostPath

Mount read-only có thể phù hợp cho một log collector cụ thể, nhưng review còn cần:

- Dữ liệu nào có thể bị đọc, có credential/personal data không?
- Đường dẫn có thay đổi giữa node OS/runtime versions không?
- Có chứa symlink, socket, device hoặc file metadata đặc biệt không?
- Process chạy UID/GID nào, có privileged/capability khác không?
- Có cách đọc dữ liệu qua API hoặc exporter hẹp hơn không?

**Không áp dụng ngoại lệ chỉ vì `volumeMounts.readOnly: true`.** Cần đánh giá toàn bộ quyền Pod và threat model.

## 13. Lab an toàn: Restricted chấp nhận Pod bình thường và từ chối tùy chọn host nguy hiểm

**Mục tiêu:** dùng Pod Security Admission trong namespace sandbox để so sánh kết quả admission của một Pod an toàn với những Pod có trường nguy hiểm. Lab **không chạy privileged container, không dùng host namespaces thực và không mount hostPath**. Các manifest nguy hiểm chỉ được gửi bằng **`--dry-run=server`** để quan sát server từ chối, không lưu thành Pod.

**Điều kiện:**

- Cluster thực hành được quản lý và cho phép bạn tạo namespace riêng.
- Pod Security Admission được bật hoặc nền tảng có admission thực thi chính sách tương đương; nếu không, không kết luận từ dry-run thành công rằng cấu hình an toàn.
- Người làm lab có quyền tạo namespace và Pod ở sandbox; không được thuộc nhóm user được exempt PSA khi muốn kiểm chứng enforce.
- Image `busybox:1.36` có thể được kéo về từ registry được duyệt nếu thực hiện phần Pod an toàn.
- Không dùng namespace production, không sửa labels ở namespace hệ thống hoặc của đội khác.

### 13.1. Xác nhận kubeconfig context và quyền

```bash
kubectl config current-context
kubectl cluster-info

kubectl auth can-i create namespaces
kubectl auth can-i create pods -n default
kubectl auth can-i get pods -n default
```

Hai phép kiểm tra trên namespace `default` chỉ hỏi authorization, **không tạo resource ở đó**. Nếu không có quyền tạo namespace, dùng namespace sandbox **được cấp riêng** và xác nhận chính sách của nó với nền tảng; không tự nâng quyền.

### 13.2. Tạo file `00-namespace.yaml`

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: workload-security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Áp dụng **chỉ khi tên namespace chưa tồn tại và bạn được phép sở hữu riêng**:

```bash
kubectl apply --dry-run=server -f 00-namespace.yaml
kubectl apply -f 00-namespace.yaml

kubectl get namespace workload-security-lab \
  -o jsonpath='{.metadata.labels.pod-security\.kubernetes\.io/enforce}{"\n"}'
```

Kỳ vọng nhãn enforce là `restricted`. Nếu namespace đã tồn tại do người khác tạo, **không apply đè** vì sẽ sửa nhãn bảo mật của họ; chọn tên lab riêng được phê duyệt.

### 13.3. Tạo file `01-safe-pod.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: safe-pod
  labels:
    app: workload-security-training
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo 'safe-pod ready'; sleep 600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 8Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Chạy dry-run trước, rồi **chỉ tạo Pod an toàn**:

```bash
kubectl -n workload-security-lab apply --dry-run=server \
  -f 01-safe-pod.yaml

kubectl -n workload-security-lab apply -f 01-safe-pod.yaml
kubectl -n workload-security-lab wait \
  --for=condition=Ready pod/safe-pod --timeout=120s

kubectl -n workload-security-lab get pod safe-pod -o wide
kubectl -n workload-security-lab describe pod safe-pod
kubectl -n workload-security-lab logs pod/safe-pod
```

Kỳ vọng Pod có thể chạy và log chứa `safe-pod ready` nếu image được kéo thành công và node có đủ tài nguyên. Nếu không Ready vì registry/network/scheduling, điều đó **không chứng minh PSA sai**; tách lỗi admission với lỗi runtime.

### 13.4. Quy tắc cho các manifest bị từ chối

**Tất cả manifest từ mục 13.5 đến 13.9 chỉ được dùng với `kubectl apply --dry-run=server`. Không chạy `kubectl apply -f` không có dry-run cho các file này.** Mỗi ví dụ giữ các trường Restricted cơ bản rồi cố ý thêm **một** trường host/privilege không phù hợp.

Trong một cluster được cấu hình PSA enforce Restricted và không có exemption cho danh tính lab, API server sẽ từ chối request dry-run với thông báo chứa các vi phạm liên quan. Nếu server chấp nhận, **dừng ở dry-run** và hỏi nền tảng liệu PSA/enforce/exemption được cấu hình đúng; không tạo Pod nguy hiểm để “thử tiếp”.

### 13.5. Ví dụ bị từ chối: `02-denied-privileged.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-privileged
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "60"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Chỉ dry-run:**

```bash
kubectl -n workload-security-lab apply --dry-run=server \
  -f 02-denied-privileged.yaml
```

Kỳ vọng API server báo vi phạm chính sách `privileged`. Ngoài PSS, cấu hình `privileged: true` còn có quan hệ với các thiết lập security khác; vì thế **không dùng manifest này để thực chạy hoặc kiểm chứng quyền kernel**.

### 13.6. Ví dụ bị từ chối: `03-denied-hostnetwork.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-hostnetwork
spec:
  restartPolicy: Never
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "60"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Chỉ dry-run:**

```bash
kubectl -n workload-security-lab apply --dry-run=server \
  -f 03-denied-hostnetwork.yaml
```

Kỳ vọng bị từ chối vì `hostNetwork: true`. `dnsPolicy` được đặt để minh họa DNS nếu hostNetwork từng được dùng có chủ đích, **không phải cách vượt chính sách**.

### 13.7. Ví dụ bị từ chối: `04-denied-hostpid.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-hostpid
spec:
  restartPolicy: Never
  hostPID: true
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "60"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Chỉ dry-run:**

```bash
kubectl -n workload-security-lab apply --dry-run=server \
  -f 04-denied-hostpid.yaml
```

Kỳ vọng bị từ chối vì `hostPID: true`. Việc không có hostPath hoặc privileged **không hợp thức hóa** việc chia sẻ PID namespace host.

### 13.8. Ví dụ bị từ chối: `05-denied-hostipc.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-hostipc
spec:
  restartPolicy: Never
  hostIPC: true
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "60"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Chỉ dry-run:**

```bash
kubectl -n workload-security-lab apply --dry-run=server \
  -f 05-denied-hostipc.yaml
```

Kỳ vọng bị từ chối vì `hostIPC: true`. Đây là kiểm chứng admission, không cần thao tác tài nguyên IPC thật.

### 13.9. Ví dụ bị từ chối: `06-denied-hostpath.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-hostpath
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "60"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: host-test
          mountPath: /mnt/host-test
          readOnly: true
  volumes:
    - name: host-test
      hostPath:
        path: /var/tmp/workload-security-lab-denied
        type: Directory
```

**Chỉ dry-run:**

```bash
kubectl -n workload-security-lab apply --dry-run=server \
  -f 06-denied-hostpath.yaml
```

Kỳ vọng bị từ chối vì volume loại `hostPath` dù mount read-only. `/var/tmp/workload-security-lab-denied` chỉ là đường dẫn minh họa, **không cần tồn tại và không được tạo**; vì request bị admission từ chối trong dry-run, không có Pod được chạy để truy cập node.

### 13.10. Kiểm tra những Pod bị từ chối thực sự không tồn tại

```bash
kubectl -n workload-security-lab get pods -o wide
kubectl -n workload-security-lab get pod denied-privileged \
  --ignore-not-found
kubectl -n workload-security-lab get pod denied-hostnetwork \
  --ignore-not-found
kubectl -n workload-security-lab get pod denied-hostpid \
  --ignore-not-found
kubectl -n workload-security-lab get pod denied-hostipc \
  --ignore-not-found
kubectl -n workload-security-lab get pod denied-hostpath \
  --ignore-not-found
```

Trong lab đúng, chỉ có Pod `safe-pod` được tạo. Nếu một manifest nguy hiểm đã bị apply không có dry-run ngoài ý muốn, **ngừng thử nghiệm và theo quy trình incident/cleanup của sandbox**; không tiếp tục chạy hoặc truy cập host để “kiểm tra tác động”.

### 13.11. Cleanup

```bash
kubectl -n workload-security-lab delete -f 01-safe-pod.yaml \
  --ignore-not-found
```

Chỉ xóa namespace khi **chính bạn tạo riêng, không có resource của người khác**:

```bash
kubectl delete namespace workload-security-lab
```

**Không tạo hoặc xóa thư mục host, không gỡ admission, không bật privileged và không thay đổi cluster policy** để hoàn thành lab. Nếu không đủ quyền chạy, dừng ở phần đọc và kết quả review đã được cấp.

## 14. Kiểm tra cấu hình workload hiện hữu theo cách chỉ đọc

Trong production, điều tra nên ưu tiên **đọc API object** thay vì exec vào container hoặc truy cập node.

### 14.1. Xem namespace policy và Pod Security labels

```bash
kubectl get namespace workload-security-lab --show-labels
kubectl get namespace workload-security-lab -o yaml
```

Ở namespace production thay tên cho đúng và chỉ xem namespace mình được phép. Nhớ PSA có cấu hình admission/exemptions riêng ở control plane, **namespace labels không phải toàn bộ câu chuyện**.

### 14.2. Xem Pod spec sau admission

```bash
kubectl -n workload-security-lab get pod safe-pod -o yaml
kubectl -n workload-security-lab describe pod safe-pod
```

Các đường cần xem:

```text
.spec.hostNetwork
.spec.hostPID
.spec.hostIPC
.spec.containers[*].securityContext.privileged
.spec.initContainers[*].securityContext.privileged
.spec.ephemeralContainers[*].securityContext.privileged
.spec.volumes[*].hostPath
.spec.containers[*].volumeMounts
.spec.securityContext
```

Không được chỉ nhìn file YAML gốc của một Helm chart; các mutating webhooks có thể sửa Pod trước khi object được lưu. Cần đọc **Pod đang chạy** và **Pod template source of truth**.

### 14.3. JSONPath kiểm tra nhanh Pod

```bash
kubectl -n workload-security-lab get pod safe-pod \
  -o jsonpath='{.spec.hostNetwork}{"\n"}{.spec.hostPID}{"\n"}{.spec.hostIPC}{"\n"}'

kubectl -n workload-security-lab get pod safe-pod \
  -o jsonpath='{range .spec.containers[*]}{.name}{" privileged="}{.securityContext.privileged}{"\n"}{end}'

kubectl -n workload-security-lab get pod safe-pod \
  -o jsonpath='{range .spec.volumes[*]}{.name}{" hostPath="}{.hostPath.path}{"\n"}{end}'
```

**Một trường trống trong JSONPath không luôn có nghĩa “tường minh false”**: có thể là field không khai báo, hoặc client/path không trả giá trị. Với Pod Security, field không khai báo thường khác field `true`; khi audit cần xem cả cấu hình mặc định, security policy và giá trị effective runtime theo cơ chế nền tảng.

### 14.4. Audit diện rộng phải có kiểm soát truy cập

Việc liệt kê toàn bộ Pod nhiều namespace có thể đòi quyền `list pods` ở phạm vi cluster và làm lộ metadata của tenant khác. Đối với người vận hành có quyền phù hợp, có thể xây công cụ/policy scan từ API objects, nhưng không mặc định yêu cầu mọi developer chạy:

```bash
# Chỉ dành cho operator có quyền đọc toàn cluster
kubectl get pods --all-namespaces -o wide
```

Để phát hiện rủi ro, policy-as-code thường đáng tin cậy hơn thao tác tìm chuỗi trên một cột output, vì cần xét init containers, ephemeral containers, volumes, templates và exemptions.

## 15. Sự cố thường gặp và cách phân biệt nguyên nhân

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý an toàn |
| --- | --- | --- |
| `Forbidden: violates PodSecurity` nhắc `privileged` | Container/init/ephemeral container xin privileged | Đổi workload sang quyền tối thiểu; chỉ ngoại lệ nền tảng được review |
| PSA từ chối `hostNetwork` | Pod xin network namespace host | Dùng Service/Ingress/Gateway nếu cần expose app |
| PSA từ chối `hostPID` | Pod xin PID namespace host | Dùng metrics/API hoặc `shareProcessNamespace` nếu phù hợp và được duyệt |
| PSA từ chối `hostIPC` | Pod xin IPC namespace host | Dùng IPC trong Pod/app theo mô hình được hỗ trợ |
| PSA từ chối `hostPath` dù read-only | Baseline/Restricted cấm loại volume hostPath | Dùng emptyDir/PVC/ConfigMap/Secret; ngoại lệ hẹp cho platform |
| API `can-i create pods=yes` nhưng create Pod báo Forbidden | Authorization được phép, admission chặn Pod spec | Đọc lỗi admission; không cấp cluster-admin |
| Deployment tạo được, Pod không xuất hiện | Controller tạo Pod bị PSA/admission từ chối | `describe deployment/replicaset` và Events |
| Helm chart update rồi Pod bị chặn | Chart xin privileged/host namespace/path mới | Review chart diff và Pod template thay đổi |
| Lỗi `Permission denied` trong app | UID/GID, rootfs read-only, volume permissions | Sửa ownership/mount/permissions; không bật privileged |
| `FailedMount` với hostPath | Node thiếu path hoặc path type/permission không khớp | Dừng phụ thuộc hostPath cho app; nếu platform, kiểm tra node đúng quyền |
| Workload dùng hostPath chạy được node A nhưng lỗi node B | Path/data khác nhau giữa node | Chọn PVC/PV có topology; platform chuẩn hóa node pool nếu ngoại lệ |
| Pod hostNetwork chiếm cổng node | Port conflict với host service hoặc Pod khác | Thiết kế Service đúng, tránh hostNetwork cho app |
| Pod hostNetwork không phân giải Service | DNS policy/nameserver hoặc CNI/DNS path | Kiểm tra `ClusterFirstWithHostNet` khi hostNetwork thực sự cần |
| NetworkPolicy dường như không chặn Pod hostNetwork | Semantics CNI với hostNetwork/host traffic | Đánh giá CNI và node firewall; không giả định giống Pod thường |
| App chạy non-root không tạo file được | Mount writable chưa có, fsGroup/owner khác | Mount emptyDir/PVC đúng cách |
| Seccomp bị báo không hợp lệ | Runtime/LSM/kernel/profile mismatch | Xem Events, runtime capability; không chuyển sang privileged bừa bãi |
| PSA Restricted chặn Pod dù không privileged/hostPath | Thiếu seccomp, allowPrivilegeEscalation, drop caps, non-root hoặc field khác | Đọc đầy đủ danh sách vi phạm trong message |
| Pod chạy từ trước vẫn có privileged sau khi bật PSA | Policy không tự kill Pod đã tồn tại | Inventory, kế hoạch migration/rollout và admission cho Pod mới |
| Dry-run Pod nguy hiểm được chấp nhận | PSA chưa enforce, policy khác, identity exempt hoặc namespace sai | Dừng, xác minh cấu hình với platform; không tạo Pod thật |
| Chỉ một node agent cần hostPath nhưng cả namespace mở `privileged` | Ngoại lệ quá rộng | Hạn chế quyền tạo workload, admission allowlist, SA và node pool |
| Credential lộ dù Pod không có API token | HostPath/Secret/cloud credential hoặc volume nhạy cảm khác | Kiểm kê mounts/identity; điều tra và xử lý theo incident process |

### 15.1. Runbook chẩn đoán theo tầng

**Tầng 1 — API/RBAC:** yêu cầu tạo Pod có được phép về mặt API không?

```bash
kubectl config current-context
kubectl auth can-i create pods -n workload-security-lab
```

**Tầng 2 — Admission:** lỗi có chỉ rõ profile `baseline`/`restricted` hoặc một webhook cụ thể không?

```bash
kubectl -n workload-security-lab apply --dry-run=server \
  -f 01-safe-pod.yaml
kubectl get namespace workload-security-lab --show-labels
```

**Tầng 3 — Controller:** nếu Deployment/DaemonSet/Job được tạo nhưng Pod không lên, xem Pod template và Events.

```bash
kubectl -n workload-security-lab get deployments,replicasets,daemonsets,jobs
kubectl -n workload-security-lab get events \
  --sort-by=.metadata.creationTimestamp
```

**Tầng 4 — Runtime:** nếu Pod được tạo nhưng container không chạy, xem `FailedMount`, UID/GID, image pull, seccomp, AppArmor hoặc filesystem permission.

```bash
kubectl -n workload-security-lab get pods -o wide
kubectl -n workload-security-lab describe pod safe-pod
kubectl -n workload-security-lab logs pod/safe-pod
```

**Tầng 5 — Network/Storage:** Pod chạy nhưng kết nối/đọc dữ liệu sai, kiểm tra Service, DNS, NetworkPolicy, PVC và loại volume thay vì bật hostNetwork/hostPath theo phản xạ.

### 15.2. Phân biệt permission ở bốn cấp

```text
403 Kubernetes API        → Authentication/Authorization/Admission
Permission denied file    → UID/GID/mount/readOnly/LSM/filesystem
Connection refused/time out → Service/port/DNS/NetworkPolicy/network
FailedMount/Volume error  → Volume/PVC/CSI/node/path/permissions
```

Không có một nút `privileged: true` nào giải quyết đúng và an toàn cả bốn nhóm vấn đề.

## 16. Case study: ba cách quyết định ngoài thực tế

### 16.1. API stateless muốn bind trực tiếp port 80 trên node

**Vấn đề:** nhóm ứng dụng muốn bật `hostNetwork: true` vì “cần truy cập cổng 80”.

**Phân tích:** application container thường chỉ cần nghe port 8080 hoặc port phù hợp bên trong Pod. Service/Ingress/Gateway chuyển traffic từ cổng công khai tới `targetPort`. Cách này không chia sẻ network namespace host, giúp CNI/NetworkPolicy và scheduling dễ quản trị hơn.

**Lựa chọn:** giữ `hostNetwork: false`, dùng Service + routing phù hợp; nếu muốn bind cổng dưới 1024 ngay trong container, xem nhu cầu capability hẹp theo platform policy, nhưng không lấy đó làm lý do bật privileged.

### 16.2. Log collector cần đọc log node

**Vấn đề:** DaemonSet của đội nền tảng phải thu thập log của các workload trên node.

**Phân tích:** cần xác định có exporter/API/telemetry không cần hostPath hay không. Nếu phải đọc host logs, đường dẫn tối thiểu có thể được phê duyệt và mount read-only. Nhưng đó vẫn là **hostPath được PSS Baseline/Restricted chặn**, đòi ngoại lệ có kiểm soát.

**Lựa chọn:** platform-owned namespace, Role/RBAC và ServiceAccount tối thiểu, admission allowlist, image tin cậy, network egress hạn chế, audit; **không** để developer tạo Pod tùy ý trong namespace được exempt.

### 16.3. Job cần ghi file tạm, chart đề xuất privileged

**Vấn đề:** script build/batch cố ghi vào một thư mục root-owned trên filesystem của image nên bị từ chối.

**Phân tích:** lỗi file permission không chứng minh cần privileged. Với scratch có thể mất khi Pod kết thúc, `emptyDir` phù hợp. Với artifact cần giữ, ghi lên PVC/object storage; sửa UID/GID/fsGroup theo volume.

**Lựa chọn:** non-root, read-only rootfs nếu khả thi, mount `emptyDir` tại thư mục ghi và đặt resource limits. Chỉ khi có tác vụ nền tảng được chứng minh là cần quyền kernel mới mở một ngoại lệ được review.

### 16.4. Chart bên thứ ba tự bật hostPID và hostPath

**Vấn đề:** Helm release chạy được ở cluster lab không có PSA, nhưng thất bại ở cluster production Restricted.

**Phân tích:** image/chart yêu cầu ranh giới host rộng hơn chuẩn. Cần tìm tài liệu hỗ trợ chế độ unprivileged, disable optional collectors, xem phiên bản chart và securityContext/volume mounts.

**Lựa chọn:** không tắt PSA production để “làm chart chạy”. Thay chart/value hoặc chọn sản phẩm ít đặc quyền hơn. Nếu là thành phần nền tảng cần thiết, quản lý exception riêng và test trên node pool tương ứng.

### 16.5. CI được tạo Deployment nhưng không được tạo Pod trực tiếp

**Vấn đề:** pipeline có quyền `create deployments` và user nghĩ điều đó ngăn việc tạo workload nguy hiểm.

**Phân tích:** Deployment controller có thể sinh Pod từ `spec.template.spec`. Quyền tạo/sửa Pod template cần được xem như một kênh ảnh hưởng Pod spec, và **admission kiểm soát Pod được tạo**. Có thể cần policy validate controller templates sớm để pipeline nhận lỗi rõ ràng.

**Lựa chọn:** giới hạn CI identities, GitOps review, admission Pod + workload template, audit và PSA Restricted/Baseline phù hợp. Không dựa vào việc thiếu `create pods` làm hàng rào duy nhất.

## 17. Checklist production trước khi cho phép workload chạy

1. **Xác định workload owner, namespace và trust boundary:** app tenant hay platform component?
2. **Mặc định cấm `privileged: true`** cho Pod ứng dụng, gồm init và ephemeral containers.
3. **Mặc định cấm `hostNetwork: true`**; expose ứng dụng qua Service/Gateway thích hợp.
4. **Mặc định cấm `hostPID: true`**; không dùng để debug process tùy tiện.
5. **Mặc định cấm `hostIPC: true`**; đánh giá IPC theo đúng phạm vi ứng dụng.
6. **Mặc định cấm `hostPath`** trong app namespaces; ưu tiên emptyDir/PVC/config/projected volume.
7. **Bật PSA enforce Baseline/Restricted** phù hợp mức độ bảo mật và khả năng tương thích của workload.
8. **Dùng warn/audit để rollout policy có kiểm soát**, không chỉ bật enforce rồi chờ sự cố.
9. **Bảo vệ namespace labels và exemptions**; chỉ platform operator được thay đổi baseline.
10. **Kiểm tra mọi container**: app, init, sidecar và ephemeral container khi debug.
11. **Giảm quyền Linux**: non-root, seccomp RuntimeDefault, drop ALL capabilities, allowPrivilegeEscalation false.
12. **Cân nhắc read-only rootfs** và mount đúng thư mục ghi cho workload.
13. **Tắt tự mount ServiceAccount token nếu không cần**, bảo vệ Secret và cloud identity riêng.
14. **Giới hạn RBAC tạo/sửa workload**: Pods, Deployments, Jobs, DaemonSets, StatefulSets, CronJobs.
15. **Dùng admission bổ sung cho ngoại lệ platform**: image, namespace, SA, hostPath cụ thể, allowlist chặt và expiry.
16. **Review network behavior của hostNetwork**, không giả định CNI NetworkPolicy enforce giống Pod thường.
17. **Xem hostPath là đường dữ liệu node**, không phải storage bền vững có topology/backup.
18. **Không dùng privileged chữa lỗi Permission denied**; kiểm tra UID/GID/volume permissions trước.
19. **Theo dõi Events/audit** khi Pod bị PSA từ chối hoặc xin host quyền mới.
20. **Kiểm tra chart/Pod template diff** trước khi nâng version hoặc rollout Helm/GitOps.
21. **Có sandbox test** với dry-run và Pod Restricted hợp lệ; không chạy mẫu nguy hiểm để thử.
22. **Kiểm soát các namespace đặc biệt**: node agents, CNI/CSI, logging/security agents có owner và policy riêng.
23. **Đánh giá supply chain của image có host quyền**: provenance, image digest, vuln scanning và rollback.
24. **Thiết kế runbook sự cố**: phân biệt RBAC/admission/runtime/storage/network và có đầu mối escalation.
25. **Review ngoại lệ định kỳ**: kiểm tra còn cần từng host namespace/path/capability hay không.

## 18. Câu hỏi tự kiểm tra

1. Vì sao Pod không phải ranh giới bảo mật hoàn toàn tương đương máy ảo?
2. `securityContext.privileged: true` thay đổi loại quyền nào, khác tăng CPU limit ra sao?
3. Chạy `runAsUser: 0` có tự đồng nghĩa với `privileged: true` không?
4. `allowPrivilegeEscalation: false` có tự xóa mọi capability đã cấp cho process không?
5. Tại sao không nên dùng `privileged: true` để chữa lỗi ghi file trên read-only root filesystem?
6. `hostNetwork: true` thay đổi network namespace theo cách nào?
7. Vì sao một Pod hostNetwork có thể gây xung đột port trên node?
8. `hostNetwork` khác NodePort/ClusterIP Service ở điểm nào?
9. Khi hostNetwork thật sự cần DNS Kubernetes, `dnsPolicy` nào thường được cân nhắc?
10. `hostPID: true` làm container thấy gì, và vì sao vẫn còn phụ thuộc quyền Linux?
11. `shareProcessNamespace: true` có đồng nghĩa `hostPID: true` không?
12. `hostIPC: true` liên quan tới loại tài nguyên nào?
13. `hostPath.path` được hiểu trên máy chạy `kubectl` hay trên node chạy Pod?
14. Khi một Pod hostPath chuyển từ node A sang B, cùng đường dẫn có bảo đảm cùng dữ liệu không?
15. `DirectoryOrCreate` có thể che giấu vấn đề dữ liệu cục bộ theo cách nào?
16. Vì sao mount read-only một hostPath vẫn có thể làm lộ dữ liệu nhạy cảm?
17. PSS profile **Privileged** có nghĩa mọi Pod mặc định chạy với `privileged: true` không?
18. PSS Baseline và Restricted xử lý privileged/host namespaces/hostPath như thế nào?
19. Restricted có thêm yêu cầu gì về non-root, seccomp/capabilities/privilege escalation so với Baseline?
20. PSA `enforce`, `warn` và `audit` khác nhau ra sao?
21. Vì sao `kubectl auth can-i create pods=yes` không đảm bảo Pod có hostPath được tạo?
22. Vì sao việc một Deployment được tạo thành công không đảm bảo Pod template vi phạm PSA sẽ chạy?
23. Một developer có quyền sửa namespace security labels có thể gây rủi ro gì?
24. Tại sao cần kiểm tra init container và ephemeral container, không chỉ app container?
25. Có thể cho phép một hostPath chỉ vì mount `readOnly: true` trong namespace Restricted không?
26. Những loại workload nào có thể thật sự cần host quyền, và ai nên sở hữu chúng?
27. Vì sao không nên đặt mọi node agent và ứng dụng tenant trong cùng namespace privileged?
28. Lợi ích của server-side dry-run với manifest vi phạm PSA là gì?
29. Nếu dry-run tạo Pod privileged **được chấp nhận** trong namespace có label restricted, cần làm gì tiếp?
30. Nếu Pod bị `FailedMount`, bật `privileged` có phải bước sửa lỗi đầu tiên không?
31. Nếu ứng dụng chỉ cần file scratch, có thể thay hostPath bằng kiểu volume nào?
32. Nếu dữ liệu cần sống qua node failure, hostPath có đáp ứng yêu cầu không?
33. Vì sao NetworkPolicy có thể không áp dụng như mong đợi cho Pod hostNetwork?
34. Khi rollout Helm chart mới, kiểm tra những trường Pod security nào trước khi triển khai?
35. Vì sao tắt automount ServiceAccount token không khiến privileged container trở nên an toàn?

**Gợi ý đáp án:** (1) Pod/container chia sẻ kernel node, ranh giới dựa trên namespaces/cgroups/runtime policy. (2) Quyền kernel/host rộng, không phải quota CPU. (3) Không. (4) Không. (5) Lỗi có thể do UID/GID/mount; privileged mở đặc quyền không cần. (6) Dùng network namespace host. (7) Process có thể bind/tranh chấp cổng node. (8) Service là cơ chế route/expose, không cấp host namespace. (9) `ClusterFirstWithHostNet` khi phù hợp. (10) Thấy process host rộng hơn; hành động còn phụ thuộc permissions/capabilities. (11) Không, nó chia sẻ PID trong Pod. (12) System V IPC/POSIX message queues và IPC namespace host. (13) Trên node. (14) Không. (15) Tạo thư mục trống ở node khác. (16) Dữ liệu vẫn có thể bị đọc; socket có semantics riêng. (17) Không, đó là profile PSS không hạn chế theo Baseline/Restricted. (18) Cấm ba nhóm này. (19) Non-root, no privilege escalation, seccomp/capabilities/volume restrictions theo policy. (20) Enforce từ chối; warn cảnh báo; audit gắn thông tin audit. (21) Authorization và admission là hai lớp khác nhau. (22) Controller tạo Pod chịu admission riêng. (23) Hạ baseline/exempt security boundary. (24) Chúng cũng có quyền runtime/mount. (25) Không. (26) CNI/CSI/logging/node agents theo nhu cầu; platform sở hữu. (27) Ngoại lệ rộng cho tenant tạo đường xin quyền host. (28) Kiểm tra validation/admission mà không chạy Pod. (29) Dừng, xem PSA/exemptions/admission identity với platform, không apply thật. (30) Không; kiểm tra volume/path/permissions/node. (31) `emptyDir`, tùy nhu cầu. (32) Không; cần PV/PVC + backend/backup/replication. (33) Host traffic/CNI behavior khác. (34) privileged, hostNetwork/PID/IPC, hostPath, securityContext của mọi container/volume. (35) Hai bề mặt rủi ro độc lập.

**Ghi nhớ:** **Ba nhóm cấu hình cần xem là ngoại lệ có rủi ro cao gồm container `privileged`, host namespaces (`hostNetwork`/`hostPID`/`hostIPC`) và `hostPath`.** Chúng có thể mở rộng quyền truy cập kernel, process, network, IPC hoặc filesystem của node; **`privileged: false` và mount `readOnly` không tự giải quyết mọi rủi ro**. Với ứng dụng thông thường, ưu tiên **Pod Security Restricted/Baseline, non-root, seccomp, drop capabilities, Service/Ingress, `emptyDir` hoặc PVC**. Dùng **RBAC kết hợp Pod Security Admission** để hạn chế cả người tạo workload và nội dung Pod spec; ngoại lệ CNI/CSI/node agent phải do nền tảng sở hữu, có giới hạn rõ và audit. Thực hành xác minh bằng **server-side dry-run và Pod sandbox an toàn**, không tạo Pod privileged/hostPath thật để thử sức ranh giới bảo mật.
