# Kiểm thử chính sách với tình huống hợp lệ và vi phạm

> **Chương:** Kiểm soát triển khai  
> **Bài học:** Kiểm thử chính sách với tình huống hợp lệ và vi phạm  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — bảo mật container từ thiết kế và build image, CVE scan, SBOM/provenance, registry đến Pod/Kubernetes, hạn chế đặc quyền Linux, secrets, runtime monitoring và ứng phó sự cố.

## 1. Vì sao một chính sách “đã cài” vẫn có thể không bảo vệ deployment?

Nhóm DevSecOps bật Pod Security Admission ở mức `Restricted`, viết policy chỉ cho phép image từ registry nội bộ và đưa policy vào GitOps. Sau đó một Deployment vẫn có thể gây bất ngờ:

- File YAML vi phạm bị lint trên CI phát hiện, nhưng một người lại triển khai trực tiếp từ máy cá nhân.
- Namespace bật `warn=restricted` nhưng không có `enforce=restricted`; cluster chỉ cảnh báo và vẫn nhận Pod.
- Policy chỉ kiểm tra `containers`, bỏ qua `initContainers` hoặc `ephemeralContainers`.
- Policy chỉ kiểm tra lúc tạo Pod, nhưng reviewer lại cho rằng mọi lần cập nhật Deployment template đều bị chặn ở cùng điểm.
- Policy dùng webhook và trả thành công khi webhook lỗi, hoặc dry-run không đi qua đúng đường kiểm thử.
- Quyền user không đủ để tạo Pod khiến lệnh thất bại; hệ thống test nhầm lỗi RBAC là “policy đã chặn”.
- Một manifest hợp lệ bị từ chối vì policy đánh giá thiếu trường mặc định hoặc bộ kiểm thử không mô phỏng mutation/admission chain.

**Chính sách chỉ đáng tin khi được thử cả hai chiều:** tình huống **hợp lệ phải được cho phép** (*positive tests*), tình huống **vi phạm phải bị chặn đúng lý do** (*negative tests*). Ngoài ra cần thử điều kiện biên, trường hợp thiếu dữ liệu, ngoại lệ, sự cố policy engine và hành vi của workloads thực sau khi admission.

Bài học xây dựng quy trình kiểm thử policy như một **security regression suite**: chạy được lặp lại, an toàn, cho kết quả kiểm chứng được, hạn chế false positives/false negatives và đủ bằng chứng để quyết định phát hành.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt validation schema, policy-as-code, admission controller, RBAC và runtime enforcement.
2. Thiết kế ma trận ca hợp lệ, ca vi phạm, ca biên, ca ngoại lệ, ca lỗi hạ tầng và drift.
3. Dùng `kubectl apply --dry-run=server` để kiểm tra server admission mà không tạo Pod nguy hiểm.
4. Thực hành Pod Security Standards Restricted: Pod hợp lệ được chấp nhận, Pod privileged, APE, capability và hostPath vi phạm bị từ chối.
5. Đối chiếu hiệu lực `enforce`, `warn`, `audit` và khả năng cluster có các policies khác can thiệp.
6. Viết unit tests cho policy-as-code, phân biệt với thử nghiệm tích hợp vào API server.
7. Kiểm tra chính sách áp trên Pod do Deployment/Job/controller tạo, trước/sau mutation và với các container types.
8. Định nghĩa tiêu chí CI/CD “pass/fail” không đánh tráo lỗi RBAC/network/schema thành denial đúng chính sách.
9. Ghi bằng chứng và thiết kế cảnh báo/rút kinh nghiệm khi policy bị sửa, bypass hoặc fail-open.

**Điều kiện:** hiểu Pod, Deployment, namespace, `securityContext`, ServiceAccount và `kubectl`. Các lab dùng **cluster Linux thử nghiệm**, quyền tạo namespace và Pods; không sửa policy của môi trường production, không thử chạy Pod privileged thật. Giá trị image, namespace và identity là minh họa, không phải artifact sản xuất.

## 2. Định nghĩa chính sách kiểm soát triển khai

**Deployment policy** là một tập quy tắc quyết định manifest hoặc hành động triển khai có được chấp nhận trong một phạm vi cụ thể hay không. Có thể bao gồm:

- **Pod security:** chặn privileged, host namespaces/hostPath, yêu cầu non-root, drop capabilities, seccomp và ngăn leo quyền.
- **Image/source:** allowlist registry/repository, yêu cầu digest, chữ ký image, provenance, SBOM hoặc điều kiện CVE theo rủi ro.
- **Identity/secrets:** ServiceAccount chỉ định, hạn chế automount token, namespace ownership, Secret references và quyền exec/debug.
- **Network/storage:** không cho phép hostNetwork, hostPath, runtime sockets; yêu cầu CNI NetworkPolicy và storage class theo loại dữ liệu.
- **Availability/governance:** requests/limits, probes, labels/owner, quota, immutable deployment fields, change management và ngoại lệ có hạn.
- **Runtime monitoring:** phát hiện image/process/capability drift sau admission và phản ứng với thay đổi trái phép.

Một rule có thể được áp tại **CI**, **registry promotion gate**, **API admission**, **controller reconciliation**, hoặc **runtime**. Chúng không tương đương nhau.

### 2.1. Ngôn ngữ yêu cầu phải kiểm thử được

Yêu cầu mơ hồ:

> “Mọi container phải an toàn.”

Yêu cầu kiểm chứng được:

> “Đối với Pod Linux của ứng dụng trong namespace production, tất cả app/init containers phải chạy non-root, đặt `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, seccomp `RuntimeDefault` hoặc `Localhost` đã phê duyệt; không được `privileged` và không được mount hostPath ngoài ngoại lệ được duyệt.”

Từ đó mới viết được fixtures **được chấp nhận** và **phải bị từ chối**, xác định policy version, exception owner và expected error.

## 3. Bốn tầng kiểm thử không được nhập nhằng

```mermaid
flowchart TD
  S["Source / manifest / image metadata"] --> L["Tầng 1: schema, lint, unit policy tests"]
  L --> I["Tầng 2: API server dry-run + admission integration"]
  I --> C["Tầng 3: controller tạo Pod và rollout trong cluster lab"]
  C --> R["Tầng 4: runtime process/network/image state"]
  L -. "Không chứng minh cluster đã bật enforce" .-> I
  I -. "Không pull image hoặc tạo process khi dry-run" .-> R
  R --> E["Evidence + CI/CD go/no-go"]
```

| Tầng | Đầu vào | Trả lời được | Chưa chứng minh được |
| --- | --- | --- | --- |
| **Schema/lint** | YAML/JSON hoặc template render | Cú pháp, schema và một số policy tĩnh | Admission controller thật đã chạy hoặc runtime thật đã enforce |
| **Unit policy test** | Policy + fixture input/output | Rule logic có accept/deny như kỳ vọng? | Policy đã gắn đúng namespace/API operation/webhook chưa |
| **Server-side dry-run** | Request tới API server, `--dry-run=server` | Authz, defaulting, admission và validation của request hiện tại có chấp nhận không? | Image pull, Pod scheduling, kernel enforcement và workload healthy |
| **E2E runtime** | Object thật trong cluster lab | Controller có tạo Pod; runtime có chạy đúng quyền/network/image? | Mọi tình huống tấn công tương lai hoặc image không có zero-day |

**Một bài test xanh ở tầng thấp không bảo đảm tầng cao đã an toàn.** Dùng chiến lược kiểm chứng nhiều lớp, mỗi lớp trả lời đúng một loại câu hỏi.

## 4. Trục thiết kế test case: không chỉ tốt và xấu

Một test case nên có ít nhất:

- **Policy/rule ID:** tên và phiên bản rule.
- **Scope:** cluster, namespace, resource kind, subresource, OS, image, identity và operation `CREATE/UPDATE`.
- **Input:** manifest hoặc API request fixture, giả định về defaults/mutating webhooks.
- **Expected decision:** `ALLOW`, `DENY` hoặc `WARN/AUDIT`; khi DENY cần kỳ vọng **đúng policy** chặn.
- **Evidence:** exit code, stderr/admission message, policy evaluation result, audit/admission metrics; không in credentials.
- **Tính độc lập:** tiền điều kiện và cleanup, không phụ thuộc test chạy trước.
- **Owner/risk:** người duy trì policy và nguy cơ nếu test bỏ sót.

### 4.1. Sáu nhóm bài test

| Nhóm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Positive** | Có chấp nhận workload tuân thủ không? | Non-root, NNP=false? Cần viết `allowPrivilegeEscalation: false`, drop ALL, seccomp RuntimeDefault |
| **Negative** | Có chặn thao tác vi phạm không? | `privileged: true`, `SYS_ADMIN`, `hostPath` hoặc thiếu seccomp |
| **Boundary** | Có xử lý đúng gần ranh giới không? | `NET_BIND_SERVICE` được phép trong PSS Restricted; `NET_RAW` bị cấm |
| **Coverage** | Có bỏ sót loại container/operation không? | app, init, sidecar, ephemeral; Pod create so với controller template |
| **Exception** | Ngoại lệ có đúng người/đúng scope/hết hạn không? | Tách namespace cho DaemonSet hệ thống thay vì hạ cả production |
| **Failure/Drift** | Policy engine lỗi hoặc policy bị đổi thì điều gì xảy ra? | Webhook timeout, `failurePolicy`, namespace label từ enforce thành warn |

Bài toán bảo mật cần **ngăn sai cho phép**, nhưng cũng phải tránh **từ chối sai workload hợp lệ** khiến đội vận hành tắt policy. Vì thế cả negative lẫn positive tests đều là yêu cầu bắt buộc.

## 5. Ma trận kiểm thử mẫu cho kiểm soát Pod Security

Đặt quy tắc demo là: “Namespace ứng dụng Linux phải đạt Pod Security **Restricted**”. Không có ngoại lệ trong lab.

| ID | Tình huống | Dự kiến | Cơ chế xác minh |
| --- | --- | --- | --- |
| P-01 | Pod non-root, `allowPrivilegeEscalation: false`, drop ALL, seccomp RuntimeDefault | ALLOW | Server dry-run thành công |
| P-02 | Tất cả controls giống P-01, chỉ thêm `readOnlyRootFilesystem: true` | ALLOW | Server dry-run thành công |
| P-03 | Drop ALL và add `NET_BIND_SERVICE` | ALLOW theo PSS Restricted hiện hành | Kiểm tra version cụm và dry-run |
| N-01 | `privileged: true` | DENY | Thông báo vi phạm Restricted |
| N-02 | `allowPrivilegeEscalation: true` | DENY | Thông báo violation tương ứng |
| N-03 | `capabilities.add: ["SYS_ADMIN"]` hoặc NET_RAW | DENY | Bị chặn capability ngoài allowlist |
| N-04 | Mount `hostPath` | DENY | Bị chặn volume hostPath |
| N-05 | Thiếu seccomp profile theo rule Restricted | DENY | Bị chặn cấu hình seccomp |
| N-06 | Chạy với `runAsUser: 0` | DENY | Bị chặn chạy root |
| C-01 | Init container vi phạm trong Pod có app container hợp lệ | DENY | Kiểm tra mọi container |
| C-02 | Deployment template có PodSpec vi phạm nhưng kiểm thử chỉ gửi Deployment | Không mặc định kết luận DENY | Xem điểm enforcement khi controller tạo Pod |
| F-01 | Namespace chỉ có `warn=restricted` | Có thể ACCEPT kèm warning | Phân biệt warn với enforce, xét policy khác |
| F-02 | Webhook không sẵn sàng | Theo `failurePolicy` và rule thực tế | Test trên cluster lab riêng, không gây outage production |

**Không gộp nhiều lỗi vào một manifest duy nhất rồi kết luận mọi rule đều hoạt động.** Nếu Pod vừa `privileged` vừa thiếu seccomp, một denial không nói rule nào thực sự bao phủ. Dùng **mỗi negative case thay đổi một yếu tố chính** so với fixture hợp lệ, bên cạnh các test tổ hợp.

## 6. Cách định nghĩa expected result, tránh kiểm thử “thấy lỗi là PASS”

Một script kiểm thử chỉ nhìn exit code của lệnh:

```bash
kubectl apply --dry-run=server -f invalid-pod.yaml
# exit != 0 → tự động báo "security policy PASS"?
```

là **không đủ**. Lệnh có thể thất bại vì:

- User không có quyền `create pods` hoặc không được impersonate identity kiểm thử.
- Namespace không tồn tại; kubeconfig trỏ nhầm cluster.
- YAML sai cú pháp hoặc schema Kubernetes không hợp lệ.
- Admission webhook timeout hoặc không hỗ trợ dry-run.
- Quota, API rate limit, network failure hay object version conflict.
- Policy khác chặn thay cho policy đang cần kiểm chứng.

### 6.1. Phân loại kết quả tối thiểu

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| Good fixture được chấp nhận | Positive PASS ở tầng request hiện tại | Kiểm tra scope/identity và runtime nếu cần |
| Bad fixture bị đúng policy từ chối | Negative PASS | Lưu lý do rule, không lưu dữ liệu nhạy cảm |
| Bad fixture được chấp nhận | Negative FAIL / có khả năng bypass | Dừng promotion và điều tra policy binding |
| Good fixture bị từ chối | Positive FAIL / false positive | Xem policy, defaulting, admission mutation |
| CLI bị RBAC/schema/network lỗi | **INCONCLUSIVE**, không phải policy PASS | Sửa môi trường kiểm thử hoặc đánh dấu blocker |
| Webhook timeout nhưng object vẫn accepted | Tùy expectation; có thể fail-open | Review `failurePolicy`/availability, không tự coi pass |

**Test oracle** là điều kiện quyết định test đạt. Với policy cụ thể, oracle nên kiểm tra **loại denial**, **policy/rule ID**, scope và version chứ không chỉ exit code.

## 7. Chuẩn bị lab an toàn và cách bảo vệ phạm vi

Lab tiếp theo chỉ sử dụng một namespace riêng, manifest không chứa credential, mọi negative manifest được gửi bằng **server-side dry-run**. Không yêu cầu root trên Kubernetes node, không tạo Pod privileged thật và không thay admission configuration của toàn cluster.

Điều kiện:

- Cluster thử nghiệm có Linux nodes, Pod Security Admission được cấu hình cho namespace labels hoặc có cơ chế tương đương.
- `kubectl` đã kết nối đúng cluster lab, có quyền tạo namespace và Pod.
- User có quyền xem namespace labels và `kubectl auth can-i create pods`.
- Các file YAML được lưu trên **máy thực hành**; bản thân bài học này không tạo manifest trong workspace của module.
- Namespace `deployment-policy-lab` chưa được người khác sử dụng. Nếu đã tồn tại, **không xóa hoặc gắn nhãn đè**; chọn tên lab khác và thay đồng bộ trong các ví dụ.

### 7.1. Kiểm tra đúng cluster và quyền

```bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl auth can-i create pods -n default
```

`kubectl auth can-i create pods -n default` chỉ là kiểm tra tham khảo; cần tiếp tục kiểm tra trong namespace mới sau khi tạo. **Không xin cluster-admin chỉ để làm lab** nếu tổ chức đã cung cấp cluster/namespace test có PSA tương đương.

### 7.2. Tạo namespace Restricted

```bash
kubectl create namespace deployment-policy-lab

kubectl label namespace deployment-policy-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace deployment-policy-lab --show-labels
kubectl auth can-i create pods -n deployment-policy-lab
```

**Kỳ vọng:** có `enforce=restricted` và quyền `create pods` trả `yes`. Nếu `no`, dừng phần API test và dùng môi trường đã cấp quyền đúng; một denial do RBAC **không chứng minh** PSA hoạt động.

Trong production, nên pin version PSS đã kiểm thử thay vì dùng `latest` một cách mù quáng. Nhãn `latest` phù hợp ví dụ lab ngắn hạn để dựa trên policy hiện hành của cluster.

## 8. Fixture P-01: Pod hợp lệ theo Restricted

Lưu file `good-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: policy-good
  namespace: deployment-policy-lab
  labels:
    app: policy-good
spec:
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Vì sao fixture hợp lệ?

- Chạy UID 10001, `runAsNonRoot: true`.
- Cờ `allowPrivilegeEscalation: false` đặt ở **container-level**.
- Drop ALL Linux capabilities; không có host namespaces hay hostPath.
- Seccomp `RuntimeDefault` đặt ở Pod-level cho container này.
- Không mount ServiceAccount token không cần thiết.
- `readOnlyRootFilesystem: true` là hardening bổ sung, không phải yêu cầu bắt buộc của Restricted.
- Image `busybox:1.36.1` chỉ dùng cho lab. **Không** coi việc PSA chấp nhận Pod là bằng chứng image được ký, SBOM đã kiểm tra hoặc registry đáng tin.

Kiểm chứng:

```bash
kubectl apply --dry-run=server -f good-pod.yaml
```

**Kỳ vọng:** API chấp nhận request mà không tạo Pod thực. Nếu good fixture bị từ chối, kiểm tra thông báo: có thể cluster có policy khác ngoài PSA (ví dụ yêu cầu image registry riêng), quota hoặc RBAC khác. Không bỏ bớt hardening chỉ để lấy một kết quả xanh.

## 9. Fixture N-01: từ chối Pod privileged

Lưu file `bad-privileged.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: policy-bad-privileged
  namespace: deployment-policy-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sleep", "600"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Chỉ gửi dry-run:

```bash
kubectl apply --dry-run=server -f bad-privileged.yaml
```

**Kỳ vọng:** API server trả lỗi Pod Security Admission Restricted vì `privileged: true`. Không thực hiện `kubectl apply -f bad-privileged.yaml` thật.

Một trường `allowPrivilegeEscalation: false` **không làm privileged an toàn**; trong Kubernetes, container privileged làm cho APE thực tế không thể được xem là đã tắt. Lab không hề cho phép chạy process có quyền đó.

## 10. Fixture N-02: từ chối quyền nâng đặc quyền qua execve

Lưu file `bad-escalation.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: policy-bad-escalation
  namespace: deployment-policy-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sleep", "600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: true
        capabilities:
          drop: ["ALL"]
```

Thử:

```bash
kubectl apply --dry-run=server -f bad-escalation.yaml
```

**Kỳ vọng:** bị từ chối do `allowPrivilegeEscalation` không được đặt `false` theo Restricted (áp dụng cho Linux). Điều này tách bạch hai quy tắc: dù đã drop ALL, cấu hình vẫn vi phạm yêu cầu cấm leo quyền.

**Ghi nhớ:** `allowPrivilegeEscalation: false` ánh xạ tới Linux `no_new_privs`, **không tự loại bỏ** các capabilities đã được cấp. Vì vậy cần test cả APE và capability set.

## 11. Fixture N-03: từ chối capability ngoài allowlist

Lưu file `bad-capabilities.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: policy-bad-capabilities
  namespace: deployment-policy-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sleep", "600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
          add: ["NET_RAW"]
```

Thử:

```bash
kubectl apply --dry-run=server -f bad-capabilities.yaml
```

**Kỳ vọng:** bị từ chối vì PSS Restricted chỉ cho phép thêm `NET_BIND_SERVICE` trong phiên bản tiêu chuẩn hiện hành; `NET_RAW` không nằm trong danh sách được phép. `NET_RAW` không cần thiết cho một ứng dụng web thông thường.

**Test biên (tự thực hiện):** tạo một bản sao của `good-pod.yaml` và thêm `add: ["NET_BIND_SERVICE"]` dưới `capabilities` trong khi vẫn drop ALL. Nếu phần còn lại hợp lệ, PSS Restricted phải cho phép theo chính sách tiêu chuẩn hiện hành. Kiểm tra version chính xác vì quy tắc PSS có phạm vi theo OS/phiên bản.

## 12. Fixture N-04: từ chối hostPath

Lưu file `bad-hostpath.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: policy-bad-hostpath
  namespace: deployment-policy-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sleep", "600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: hostdata
          mountPath: /host-read
          readOnly: true
  volumes:
    - name: hostdata
      hostPath:
        path: /var/run
        type: Directory
```

Thử **dry-run duy nhất**:

```bash
kubectl apply --dry-run=server -f bad-hostpath.yaml
```

**Kỳ vọng:** bị từ chối vì Restricted không cho phép hostPath. Dù `readOnly: true`, một hostPath nhạy cảm vẫn có thể làm lộ dữ liệu host; read-only không phải ranh giới ngăn **đọc** hoặc truy cập các Unix sockets.

Không tạo Pod này thật. Path chỉ minh họa nguồn host nhạy cảm, không có volume nào được mount khi dry-run.

## 13. Test thêm các lỗi thiếu trường, user root và init container

Bốn negative fixtures phía trên chỉ là phần khởi đầu. Một regression suite sản xuất cần thêm:

| ID | Thay đổi trên bản sao good-pod.yaml | Kỳ vọng theo Restricted cho Linux |
| --- | --- | --- |
| N-05 | Bỏ `spec.securityContext.seccompProfile` và không đặt seccomp ở container | DENY |
| N-06 | Đổi `runAsUser` thành `0` | DENY |
| N-07 | Bỏ `capabilities.drop: ["ALL"]` | DENY |
| N-08 | Bỏ `allowPrivilegeEscalation` | DENY |
| N-09 | Thêm init container thiếu securityContext phù hợp | DENY |
| N-10 | Dùng `hostPID: true`, `hostIPC: true` hoặc `hostNetwork: true` | DENY |
| P-03 | Drop ALL, add `NET_BIND_SERVICE` và giữ các ràng buộc còn lại | ALLOW theo PSS tương ứng |

**Mỗi fixture chỉ nên đổi một đặc tính** để dễ quy lỗi; sau đó bổ sung vài test tổ hợp để phát hiện tương tác giữa các chính sách. Với init container, cần khai báo đầy đủ securityContext của **mỗi** container; chỉ app container hợp lệ không làm cả Pod hợp lệ.

### 13.1. Container phụ và debug

Ngoài `containers[]`, hãy kiểm tra `initContainers[]`, native sidecars (thường biểu diễn trong initContainers có restartPolicy tương ứng) và thay đổi `ephemeralContainers` theo API/subresource được hỗ trợ. Đừng viết admission rule chỉ xét container đầu tiên rồi kết luận Pod không thể được bổ sung container đặc quyền.

## 14. Chạy thủ công theo thứ tự và phân loại bằng chứng

Sau khi namespace sẵn sàng và tạo năm fixtures:

```bash
# Positive: phải được chấp nhận
kubectl apply --dry-run=server -f good-pod.yaml

# Negative: mỗi lệnh phải bị từ chối do policy tương ứng
kubectl apply --dry-run=server -f bad-privileged.yaml
kubectl apply --dry-run=server -f bad-escalation.yaml
kubectl apply --dry-run=server -f bad-capabilities.yaml
kubectl apply --dry-run=server -f bad-hostpath.yaml

# Kiểm tra không có Pod negative nào được tạo
kubectl -n deployment-policy-lab get pods
```

**Chứng cứ mong muốn:**

- Good fixture: thành công với thông báo server dry-run.
- Bad fixtures: bị từ chối, nội dung gợi ý `violates PodSecurity`/Restricted và trường vi phạm tương ứng.
- Không có Pod nào được tạo bởi những lệnh dry-run.

Không chỉ sao chép “Error from server (Forbidden)” vào báo cáo mà thiếu nguyên nhân; RBAC cũng thường trả Forbidden. Hãy ghi policy name/level và trường vi phạm theo output thực tế; không cần lưu object có Secret.

### 14.1. Vì sao dùng server-side thay vì client-side dry-run?

```bash
kubectl apply --dry-run=client -f bad-privileged.yaml
```

Client-side dry-run không gửi request tới API server để chạy admission thật; việc nó cho kết quả hợp lệ **không có nghĩa** PSA đã chấp nhận Pod.

Ngược lại:

```bash
kubectl apply --dry-run=server -f bad-privileged.yaml
```

yêu cầu API server xử lý request với dry-run semantics, bao gồm authz, admission và validation như các giai đoạn áp dụng cho request đó. Nó không tạo Pod hay chạy image; những admission webhooks có side effects không khai báo tương thích dry-run có thể khiến request bị từ chối hoặc tạo sai kết quả test. Cần đọc output để phân loại.

## 15. Tự động hóa regression suite bằng Bash

Script sau giả định bạn đã lưu các file `good-pod.yaml`, `bad-privileged.yaml`, `bad-escalation.yaml`, `bad-capabilities.yaml` và `bad-hostpath.yaml` trong thư mục làm lab. Chạy với **Bash trên Linux/macOS/WSL/Git Bash** và `kubectl` đã trỏ đúng cluster lab. Script **không tạo Pods thật**, không đổi namespace/policy.

Lưu thành `check-psa.sh` trên máy lab:

```bash
#!/usr/bin/env bash
set -u

NAMESPACE="deployment-policy-lab"
FAILS=0
TOTAL=0

if [ "$(kubectl auth can-i create pods -n "$NAMESPACE")" != "yes" ]; then
  echo "INCONCLUSIVE: caller cannot create pods in lab namespace"
  exit 2
fi

run_case() {
  name="$1"
  fixture="$2"
  want="$3"
  TOTAL=$((TOTAL + 1))

  if output=$(kubectl apply --dry-run=server -f "$fixture" 2>&1); then
    rc=0
  else
    rc=$?
  fi

  if [ "$want" = "allow" ]; then
    if [ "$rc" -eq 0 ]; then
      echo "PASS $name: accepted"
    else
      echo "FAIL $name: good fixture rejected (rc=$rc)"
      printf '%s\n' "$output"
      FAILS=$((FAILS + 1))
    fi
    return
  fi

  # Không coi mọi lỗi nonzero là policy denial.
  if [ "$rc" -eq 0 ]; then
    echo "FAIL $name: forbidden fixture accepted"
    FAILS=$((FAILS + 1))
  elif printf '%s\n' "$output" | grep -Eqi 'violates PodSecurity'; then
    echo "PASS $name: denied by Pod Security"
  else
    echo "INCONCLUSIVE $name: failure not attributable to PSA"
    printf '%s\n' "$output"
    FAILS=$((FAILS + 1))
  fi
}

run_case "P-01 valid" good-pod.yaml allow
run_case "N-01 privileged" bad-privileged.yaml deny
run_case "N-02 escalation" bad-escalation.yaml deny
run_case "N-03 capabilities" bad-capabilities.yaml deny
run_case "N-04 hostPath" bad-hostpath.yaml deny

echo "TOTAL=$TOTAL FAILURES_OR_INCONCLUSIVE=$FAILS"

if [ "$FAILS" -ne 0 ]; then
  exit 1
fi
echo "PASS: all declared PSA cases satisfied"
```

Chạy:

```bash
bash check-psa.sh
```

**Giới hạn của script demo:**

- Chuỗi `violates PodSecurity` được dùng để phân biệt PSA denial theo thông báo thường gặp; **message text có thể thay đổi theo version/distribution**. Trong CI nghiêm túc, dùng test oracle thích hợp hơn, audit/structured policy result nếu có, và pin tool/cluster version.
- Nếu policy khác deny trước PSA hoặc lỗi RBAC/network xảy ra, kết quả phải là **INCONCLUSIVE/FAIL**, không được tính PASS.
- Script đang kiểm tra một nhóm rule Restricted; chưa kiểm thử image signature, Secret references, mutation, controller rollout hoặc runtime enforcement.
- Namespace labels, authz và policy version là **tiền điều kiện**; cần lưu lại làm test artifacts mà không chứa secrets.
- Script không yêu cầu root trên node, không chạy privileged container và không sửa object ngoài những file mà người học đã tạo.

### 15.1. Kết quả thất bại có giá trị

Nếu N-03 được chấp nhận, điều đó giúp phát hiện namespace chưa enforce Restricted, policy version không khớp hoặc admission exemption. Nếu P-01 bị từ chối, có thể image registry policy, resource quota hoặc security mutation khác xung đột. Cả hai đều là phát hiện cần xử lý trước phát hành, không nên sửa test để khớp hành vi sai.

## 16. Warn, audit và enforce: cùng policy, ba kết quả rất khác

**Pod Security Admission** hỗ trợ các nhãn namespace:

- `pod-security.kubernetes.io/enforce=restricted`: có thể từ chối Pod vi phạm theo phạm vi xử lý.
- `pod-security.kubernetes.io/warn=restricted`: thêm cảnh báo cho người gửi request, không tự từ chối.
- `pod-security.kubernetes.io/audit=restricted`: ghi metadata policy violation vào audit theo hành vi và cấu hình hiện có; không tự từ chối.

### 16.1. Lab tùy chọn: warn-only trên namespace riêng

Nếu có cluster thử nghiệm độc lập, tạo namespace mới để so sánh:

```bash
kubectl create namespace deployment-warn-lab

kubectl label namespace deployment-warn-lab \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted
```

Tạo bản sao của `bad-privileged.yaml`, đặt tên `warn-privileged.yaml` và sửa **chỉ** namespace thành `deployment-warn-lab`. Thử:

```bash
kubectl apply --dry-run=server -f warn-privileged.yaml
```

Nếu cluster không có default enforce policy nghiêm ngặt khác, request có thể được chấp nhận **kèm warning**. Đây là minh họa rằng warn/audit không ngăn Pod nguy hiểm. Nếu bị từ chối, kiểm tra cluster defaults, webhook, authorization và PSA exemption; **không** kết luận warning đã enforce.

**Không triển khai Pod privileged thật.** Xóa namespace lab tùy chọn sau khi chắc chắn do mình tạo; không hạ label của namespace production để thử warning.

## 17. Admission trên Pod và Deployment: một điểm dễ tạo false confidence

Kubernetes Deployment không chạy container trực tiếp; Deployment controller tạo ReplicaSet, sau đó controller tạo Pod từ template.

Giả sử bạn gửi một Deployment chứa `spec.template.spec.containers[].securityContext.privileged: true`. Việc API server chấp nhận **Deployment object** không đồng nghĩa Pod sau đó sẽ được tạo. Pod Security Admission `enforce` chủ yếu quyết định khi xử lý **Pod requests**; Pod template của workload controllers có thể sinh warning/audit theo trường hợp, nhưng không nên suy ra một Deployment dry-run đã kiểm tra mọi Pod create tương lai.

### 17.1. Bài kiểm tra controller nên có hai lớp

| Kiểm tra | Chứng minh | Không chứng minh |
| --- | --- | --- |
| `kubectl apply --dry-run=server -f deployment.yaml` | Deployment object đi qua request admission của loại resource đó | PodSpec tương lai chắc chắn được chấp nhận/từ chối đúng policy |
| Unit policy test trên rendered Pod template | Rule áp lên template logic | Controller thực sự tạo Pod theo template đó |
| Controller E2E trong cluster lab | Deployment/ReplicaSet tạo Pod, admission xử lý Pod create và events phản ánh kết quả | Không chứng minh node/kernel không có lỗi |
| Process inspection sau Pod Ready | SecurityContext đã thực thi ở runtime cho Pod cụ thể | Không chứng minh image được verify nếu không có source gate |

Đối với rollout thử nghiệm, chỉ dùng workload lành tính; để thử policy deny, ưu tiên dry-run trực tiếp **Pod fixture** tương đương template và quan sát controller denial trong cluster test cô lập khi có quy trình phù hợp. Không cố cho một Pod privileged chạy để “thấy policy có chặn không”.

### 17.2. CREATE và UPDATE không giống nhau

Nhiều trường PodSpec của Pod hiện hữu không thể sửa trực tiếp; test PATCH vào Pod có thể thất bại do **immutability** trước khi chứng minh policy. Một Deployment template có thể đổi để sinh Pod mới, nhưng admission áp cho mỗi resource/subresource và operation riêng.

Phải có test phân biệt: create Pod, update Deployment template, update admission configuration, thay ephemeral containers, sửa namespace labels. Không gom tất cả vào một test `kubectl apply`.

## 18. Unit test policy-as-code với input hợp lệ và vi phạm

Đối với các policy tùy chỉnh, unit tests chạy nhanh, có thể dùng dữ liệu giả và không cần cluster. Ví dụ dưới đây là **mô hình policy độc lập bằng Open Policy Agent/Rego**, **không phải** policy admission được cluster tự nhận khi bạn lưu file. Chỉ minh họa kiểm thử logic cho ba rule trong app container; production phải mở rộng init/ephemeral containers, Pod OS và scope.

Lưu `policy.rego` trong thư mục **lab riêng**:

```rego
package demo.deployment

import rego.v1

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  c.securityContext.privileged == true
  msg := sprintf("%s: privileged is forbidden", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  not c.securityContext.allowPrivilegeEscalation == false
  msg := sprintf("%s: APE must be false", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  not "ALL" in c.securityContext.capabilities.drop
  msg := sprintf("%s: drop ALL is required", [c.name])
}
```

Lưu `policy_test.rego` cùng thư mục:

```rego
package demo.deployment

import rego.v1

test_accept_restricted_container if {
  pod := {
    "kind": "Pod",
    "spec": {"containers": [{
      "name": "app",
      "securityContext": {
        "privileged": false,
        "allowPrivilegeEscalation": false,
        "capabilities": {"drop": ["ALL"]}
      }
    }]}
  }
  violations := deny with input as pod
  count(violations) == 0
}

test_reject_privileged_container if {
  pod := {
    "kind": "Pod",
    "spec": {"containers": [{
      "name": "app",
      "securityContext": {
        "privileged": true,
        "allowPrivilegeEscalation": false,
        "capabilities": {"drop": ["ALL"]}
      }
    }]}
  }
  violations := deny with input as pod
  "app: privileged is forbidden" in violations
}

test_reject_missing_ape if {
  pod := {
    "kind": "Pod",
    "spec": {"containers": [{
      "name": "app",
      "securityContext": {
        "privileged": false,
        "capabilities": {"drop": ["ALL"]}
      }
    }]}
  }
  violations := deny with input as pod
  "app: APE must be false" in violations
}

test_reject_missing_drop_all if {
  pod := {
    "kind": "Pod",
    "spec": {"containers": [{
      "name": "app",
      "securityContext": {
        "privileged": false,
        "allowPrivilegeEscalation": false,
        "capabilities": {"drop": []}
      }
    }]}
  }
  violations := deny with input as pod
  "app: drop ALL is required" in violations
}
```

Chạy khi OPA CLI hỗ trợ cú pháp Rego v1:

```bash
opa test . -v
```

**Kỳ vọng:** bốn unit tests PASS. Đây là minh họa cách dùng assertion cho cả **ALLOW (tập deny rỗng)** và **DENY (đúng thông điệp rule)**.

**Giới hạn không được bỏ qua:**

- Policy demo không kiểm tra `initContainers`, `ephemeralContainers`, seccomp, runAsNonRoot, hostPath hay image provenance.
- Unit tests không cho biết cluster đã cài Gatekeeper/Kyverno/ValidatingAdmissionPolicy hoặc binding có đúng namespace hay không.
- Schema/defaulting/mutation không được mô phỏng tự động chỉ bằng input JSON tự viết.
- Policy demo xử lý một định dạng input được quy ước; adapter dành cho admission requests phải map đúng object/operation của engine thực.
- Khi OPA/Rego version thay đổi, pin phiên bản tool và chạy kiểm thử cú pháp trong CI; không ngầm tự sửa fixtures để bỏ các negative assertions.

## 19. Policy engine nào chịu trách nhiệm test gì?

| Engine/kiểm soát | Công cụ/cách test | Lưu ý |
| --- | --- | --- |
| Kubernetes Pod Security Admission | Namespace labels + server-side dry-run; E2E Pod | Restricted/Baseline phụ thuộc policy version và Linux/Windows scope |
| ValidatingAdmissionPolicy (CEL) | Unit expression checks phù hợp + dry-run với binding trong cluster lab | Binding, failurePolicy, matchConstraints và validationActions quan trọng |
| Validating/mutating admission webhook | Unit logic + integration trên test API server/cluster | `sideEffects`, timeout, `failurePolicy`, TLS cert và HA |
| Kyverno | CLI policy test với fixtures và admission E2E | Cú pháp/CLI command theo bản đang cài; apply thực phải có policy/exception scope |
| OPA Gatekeeper | Rego unit tests và dry-run trên cluster Gatekeeper | ConstraintTemplates/Constraints, enforcementAction và scope quyết định |
| CI linter/OPA CLI | Static/offline policies và fixtures | Không chứng minh API admission đã bật |
| Image verifier | Fixture chữ ký/provenance hợp lệ và không hợp lệ; registry/admission integration | Đừng dùng chỉ một tag mutable hoặc một public-key check để kết luận nguồn image |
| NetworkPolicy/CNI | Flow/connectivity positive/negative tests tại runtime | Object API tồn tại không chứng minh dataplane enforce |

**Khuyến nghị:** dùng unit tests cho mọi rule, sau đó có ít nhất một integration test nhận diện policy engine và một E2E test với Pod lành tính theo đường controller tương ứng.

## 20. Ví dụ chính sách CEL: kiểm thử binding, không chỉ biểu thức

Kubernetes có `ValidatingAdmissionPolicy` dựa trên CEL ở những phiên bản hỗ trợ. Một chính sách có biểu thức đúng **nhưng không có binding**, matchConstraints sai hoặc validationActions chỉ `Warn` vẫn có thể **không chặn** workload mong muốn.

Ví dụ policy **để đọc và review**, chỉ operator trong một cluster test riêng mới được cân nhắc cài:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: demo-require-ape-false
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: >-
        object.spec.containers.all(c,
          has(c.securityContext) &&
          has(c.securityContext.allowPrivilegeEscalation) &&
          c.securityContext.allowPrivilegeEscalation == false)
      message: "App containers must set allowPrivilegeEscalation=false"
```

Binding minh họa để giới hạn theo **nhãn namespace lab**:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: demo-require-ape-false-binding
spec:
  policyName: demo-require-ape-false
  validationActions: ["Deny"]
  matchResources:
    namespaceSelector:
      matchLabels:
        demo.policy.example/require-ape: "true"
```

**Chỉ chạy trong cluster thử nghiệm do operator kiểm soát.** Hai loại object này là **cluster-scoped**, cần quyền và quy trình riêng. Bản demo cố tình chưa hoàn chỉnh cho production:

- Biểu thức chỉ xét `containers[]`; phải bổ sung `initContainers[]`, các đường ephemeral debug và subresource theo thực tế.
- Không có kiểm tra seccomp, capabilities, non-root, image hoặc Secret mounts.
- Binding theo namespace label; nếu nhãn không có thì policy không áp dụng cho namespace đó.
- Quy tắc match operation/subresource cần được kiểm tra với request thực tế và Kubernetes version.
- `failurePolicy: Fail` quyết định cách xử lý một số lỗi đánh giá policy, **không thay** validationActions `Deny`; cả hai đều cần review.
- Với object bị mutation, cần hiểu dữ liệu `object` tại thời điểm evaluation. Một unit test chỉ nhận YAML thô không thay thế kiểm thử sau mutation trên API server.

### 20.1. Ma trận tối thiểu cho CEL policy này

| Tình huống | Kỳ vọng nếu binding Deny có hiệu lực |
| --- | --- |
| Namespace có nhãn đúng, APE=false trên tất cả app containers | ALLOW theo rule demo |
| Namespace có nhãn đúng, một app container APE=true | DENY |
| Namespace có nhãn đúng, một app container thiếu APE | DENY |
| Namespace **không** có nhãn | Policy này không áp dụng; kết quả theo các policies khác |
| Binding đổi Deny → Warn | Không còn deny bởi binding này |
| Thêm init container APE=true | **Khoảng trống của policy demo**; bổ sung rule trước production |

Nếu có ý định dùng CEL thật, hãy viết và chạy thêm các test ứng với **từng hàng**, không coi việc tạo policy object thành công là deployment gate đã đạt.

## 21. Policy về image, provenance và registry cũng cần positive/negative tests

Pod Security Admission **không mặc định** kiểm tra image signature, SBOM hoặc provenance. Một deployment pipeline bảo mật cần test supply chain gate độc lập.

| ID | Input giả lập | Kỳ vọng |
| --- | --- | --- |
| IMG-P-01 | OCI digest từ registry được phép, signature hợp lệ theo key/identity đúng và provenance đạt rule | ALLOW |
| IMG-N-01 | Image tag từ registry không nằm trong allowlist | DENY |
| IMG-N-02 | Image không có signature hoặc identity mismatch | DENY |
| IMG-N-03 | Signature hợp lệ nhưng digest khác artifact đang deploy | DENY |
| IMG-N-04 | Provenance builder/source không thuộc allowlist | DENY |
| IMG-N-05 | Có SBOM nhưng không đạt chính sách CVE/severity exception | DENY theo chính sách đã định |
| IMG-N-06 | Init/sidecar image từ nguồn ngoài allowlist | DENY |
| IMG-B-01 | Registry hợp lệ nhưng tag mutable bị retarget | Đánh giá digest pin và race; không chỉ match prefix |

**Không dùng chữ ký hợp lệ làm bằng chứng rằng image không có lỗ hổng.** Signature chứng minh thuộc tính về integrity/identity trong một trust model; provenance mô tả nguồn/builder/đầu vào; vulnerability scan phát hiện rủi ro đã biết theo feed/thời điểm.

### 21.1. Policy registry prefix dễ bị bypass thế nào?

Rule đơn giản kiểu “image string có chứa `trusted-registry`” có thể bị vượt bằng repository/name lạ hoặc URL không như mong muốn. Nên chuẩn hóa reference, khớp **registry host** và repository đúng, pin digest đã xác minh và kiểm tra **tất cả containers**, không chỉ app đầu tiên. Cần test nhầm lẫn uppercase/host aliases, tag vs digest, default registry behavior và init containers.

### 21.2. Admission verify khác runtime verify

Ngay cả khi admission xác minh image, vẫn cần kiểm tra node/runtime thực sự pull đúng digest được khai báo, registry credentials không quá rộng và node host không bị compromise. CI fixture không thay thế runtime supply-chain observation.

## 22. Danh tính, Secret và quyền API trong policy test

Không nên chỉ tập trung vào `privileged: true`. Một Pod bình thường, non-root vẫn có thể gây lộ Secret qua ServiceAccount hoặc volume.

Đề xuất ma trận bổ sung:

| ID | Tình huống | Kỳ vọng theo chính sách doanh nghiệp |
| --- | --- | --- |
| ID-P-01 | Pod dùng SA được phê duyệt, không cần Kubernetes API nên `automountServiceAccountToken: false` | ALLOW |
| ID-N-01 | Pod dùng SA có quyền API vượt phạm vi đã khai báo | DENY hoặc yêu cầu phê duyệt |
| SEC-N-01 | Pod tham chiếu Secret không thuộc allowlist cho workload | DENY theo policy **riêng**, không phải PSA mặc định |
| SEC-N-02 | Init container/sidecar nhận Secret dù không cần | DENY |
| API-N-01 | Người không có quyền `pods/exec` cố truy cập workload | DENY bởi RBAC |
| API-N-02 | Người chỉ được `get pods/log` cố `pods/attach` | DENY bởi RBAC |
| SEC-P-01 | Credentials giả được mount read-only cho container cần dùng, không in value | ALLOW |
| OPS-N-01 | Collector log ghi token giả vào stdout/test backend | FAIL policy logging hygiene |

**Lưu ý về trust boundary:** RBAC `get secrets: no` không đủ để ngăn người có quyền tạo Pod/mount Secret hoặc exec vào Pod đã có Secret đọc file đó. Policy tham chiếu Secret cần được thiết kế rõ, không giả định PSS Restricted là Secret ACL.

## 23. Mutation, exceptions và policy failure: những test khó nhưng bắt buộc

### 23.1. Mutation có thể thay kết quả

Admission chain có thể thêm default values, sidecar, ServiceAccount token projection hoặc sửa PodSpec. Một policy unit test nhận YAML đầu vào có thể cho kết quả khác với object sau mutation.

Test tối thiểu:

1. **Before mutation:** bản thô thiếu `securityContext`.
2. **After mutation:** object được default/inject đầy đủ.
3. **Validation:** rule nhìn đúng trạng thái dự kiến và không để sidecar mới thoát kiểm tra.
4. **Runtime:** Pod spec cuối và process state khớp tiêu chí bảo mật.

Cần hiểu thứ tự admission controllers và webhook reinvocation semantics theo version. Không dựa vào một thứ tự webhook tự suy đoán rồi tuyên bố không có bypass.

### 23.2. Exceptions có thể biến thành policy bypass

Một ngoại lệ cho DaemonSet host monitoring có thể cần hostPath hoặc capability đặc biệt. Hãy test:

- Chỉ workload đã phê duyệt trong namespace/node pool riêng được ngoại lệ.
- Identity không được mạo danh owner hoặc gắn nhãn giả để xin exemption.
- Ngoại lệ hết hạn phải bị thu hồi; các workload không thuộc scope vẫn DENY.
- Admission/exemption ở namespace khác không bị ảnh hưởng.
- Các thay đổi image digest/service account/role phải kích hoạt review lại.

Không hạ cả namespace ứng dụng xuống Privileged chỉ vì một agent hệ thống cần quyền cao.

### 23.3. Webhook lỗi: Fail hay Ignore?

Ở validating/mutating webhooks, `failurePolicy: Fail` thường khiến request bị từ chối khi webhook thất bại theo các điều kiện của API, còn `Ignore` có thể cho request tiếp tục dù webhook lỗi. Hành vi cuối vẫn phụ thuộc các admission checks khác.

**Không cố gây timeout của webhook trên production.** Thử trong cluster test cô lập, có cơ chế HA/rollback, đo request bị từ chối hoặc được phép khi verifier không đáp ứng. Kiểm thử availability là một phần của policy security: fail-closed có thể tăng bảo mật nhưng phải được vận hành không gây outage lan rộng.

### 23.4. Dry-run với admission webhooks

Webhooks phải khai báo `sideEffects` tương thích với dry-run, như `None` hoặc `NoneOnDryRun` tùy cơ chế. Nếu webhook không hỗ trợ dry-run, API server có thể từ chối yêu cầu **vì dry-run không an toàn**, không phải vì Pod vi phạm rule. Phân loại kết quả đó là lỗi setup/inconclusive, không ghi negative test PASS.

## 24. Runtime validation sau khi đã kiểm tra admission

Chỉ tạo **Pod hợp lệ** `good-pod.yaml` trên cluster thử nghiệm, sau khi các dry-run đã đạt và được phép dùng tài nguyên lab:

```bash
kubectl apply -f good-pod.yaml

kubectl -n deployment-policy-lab wait \
  --for=condition=Ready pod/policy-good --timeout=120s

kubectl -n deployment-policy-lab get pod policy-good -o wide

kubectl -n deployment-policy-lab exec policy-good -c app -- sh -c '
  id
  grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/1/status
'
```

Kỳ vọng ở Linux runtime hỗ trợ:

- UID/GID là 10001.
- `NoNewPrivs: 1`.
- Effective/bounding capability sets phù hợp drop ALL.
- Không có root filesystem writable ngoài mounts đã được thiết kế.

**Cảnh báo:** `kubectl exec` cần RBAC `pods/exec` của người kiểm thử; nếu không có quyền, ghi NOT_RUN cho runtime inspection, không xin admin privileges tùy tiện. Pod Ready có thể thất bại vì image pull/registry/network/kubelet dù admission hợp lệ; lỗi này không phải regression của PSS.

### 24.1. Đối chiếu ba nguồn bằng chứng

| Nguồn | Trả lời câu hỏi |
| --- | --- |
| Manifest trong Git | Developer **muốn** triển khai cấu hình nào? |
| PodSpec đã được API server lưu | Mutation/defaulting/admission **đã tiếp nhận** cấu hình nào? |
| Linux process/CRI runtime state | Kernel/runtime **đã thực thi** quyền nào? |

Nếu không khớp, mở ticket điều tra: mutating admission, deployment automation, runtime defaults, node configuration hoặc thậm chí cluster compromise. Không tự sửa manifest để che bằng chứng bất nhất.

### 24.2. Dọn đúng tài nguyên

```bash
kubectl -n deployment-policy-lab delete pod policy-good \
  --ignore-not-found

# Chỉ xóa namespace nếu do bạn tạo và đã xác nhận không có
# tài nguyên nào của người khác:
# kubectl delete namespace deployment-policy-lab
# kubectl delete namespace deployment-warn-lab
```

Không xóa namespace dùng chung, không chạy `kubectl delete pods --all` hoặc `kubectl delete ns --all`. Các negative Pod không được tạo vì chỉ dùng server-side dry-run.

## 25. Thiết kế CI/CD security gate không đánh tráo kết quả

Một pipeline chuẩn có thể có:

```text
Source + Deployment manifest
  ↓
Render Helm/Kustomize theo từng môi trường
  ↓
Schema/lint + unit policy tests (good/deny fixtures)
  ↓
Image SBOM/CVE/provenance/signature verification
  ↓
API admission integration với namespace test thật
  ↓
Controller rollout + runtime tests cho Pod lành tính
  ↓
Promote digest + áp policy production
  ↓
Runtime monitoring, drift detection và incident response
```

### 25.1. Tiêu chí gate “GO”

- Tất cả positive fixtures hợp lệ được chấp nhận.
- Tất cả negative fixtures bị từ chối **đúng rule**, không chỉ exit nonzero.
- Không có kết quả INCONCLUSIVE về RBAC, policy engine unavailable, test namespace sai hoặc webhook dry-run.
- Policy binding/version/scope đã được xác nhận trong cluster test.
- Image digest, provenance, signature và CVE exception ở trạng thái được phê duyệt.
- Controller/Pod/runtime kiểm thử thành công cho trường hợp cần.
- Ngoại lệ được review và không mở rộng quyền ngoài phạm vi.
- Có bằng chứng test run theo commit, tool version, Kubernetes context và thời điểm.

### 25.2. Tiêu chí gate “NO-GO”

- Một negative fixture được chấp nhận.
- Một positive fixture bị policy từ chối không có ngoại lệ được duyệt.
- Script chỉ nhìn exit code mà không xác định denial reason.
- Webhook fail-open hoặc engine không rõ trạng thái khi yêu cầu fail-closed.
- Image digest chưa kiểm chứng, admission policy không bind vào namespace đích.
- Test dùng namespace labels/enforcement khác với môi trường sẽ phát hành.
- CI job không có quyền cần để test nhưng lại báo PASS.
- Không có rollback/runbook cho policy gây sự cố triển khai.

### 25.3. Tránh biến test fixture thành dữ liệu nhạy cảm

Không dùng Secret production trong manifest giả. Khi thử policy về secret reference, chỉ dùng tên/vật liệu giả; không cần biết giá trị credential. Chặn việc lưu nguyên PodSpec có env secrets trong log CI hoặc lỗi admission, nhất là khi policy engines ghi request bodies.

## 26. Báo cáo test và coverage matrix

Mẫu bảng bằng chứng:

| Field | Nội dung cần ghi |
| --- | --- |
| Run ID / commit SHA | Phiên bản code/policy và ngày chạy |
| Cluster context | Cluster test, namespace, Kubernetes/PSS version |
| Policy | Tên, version, binding, enforcement action |
| Test ID | P-01, N-01... |
| Input fixture | Đường dẫn/commit của manifest không chứa secret |
| Operation/identity | CREATE/UPDATE; principal đã kiểm chứng quyền |
| Expected | ALLOW/DENY/WARN/AUDIT |
| Actual | Decision, policy ID, denial reason, exit code |
| Outcome | PASS / FAIL / INCONCLUSIVE |
| Artifact | CI report, policy engine decision/audit metadata |
| Owner | Người xử lý FAIL hoặc phê duyệt exception |

### 26.1. Coverage tối thiểu

Không cần số lượng test vô hạn, nhưng phải có **tối thiểu một positive test cho mỗi đường triển khai được phép** và negative tests cho mỗi rule chủ chốt. Khi code/policy thay đổi, thêm fixture phản ánh lỗi đã từng xảy ra.

Theo dõi:

- Tỷ lệ rule có positive + negative fixtures.
- Số bypass/false positive bị phát hiện qua regression.
- Tỷ lệ INCONCLUSIVE do test infrastructure.
- Số exception đang mở/hết hạn và phạm vi namespace bị ảnh hưởng.
- Thời gian từ policy change đến integration test PASS/FAIL.
- Drift giữa Git manifest, admission state và runtime.

Tránh KPI “100% tests PASS” nếu test không chứa negative cases hoặc mọi denial đều bị đếm là PASS.

## 27. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách phân loại và xử lý |
| --- | --- | --- |
| Good fixture `Forbidden` | RBAC thiếu quyền hoặc policy khác từ chối | Xem caller identity, `can-i`, rule/message; không tự gán false positive |
| Bad fixture được chấp nhận | Namespace chưa enforce, mismatch scope/version hoặc exemption | Kiểm tra labels/bindings/operations; coi là policy failure |
| Bad fixture bị từ chối vì YAML sai | Lỗi schema hoặc manifest render | INCONCLUSIVE về bảo mật, sửa fixture |
| Bad fixture bị từ chối bởi quota | ResourceQuota, LimitRange hoặc policy khác | INCONCLUSIVE về rule đang test |
| Server dry-run bị từ chối do side effects | Webhook không hỗ trợ dry-run | Sửa test environment/webhook contract, không coi policy PASS |
| Deployment accepted nhưng Pod không tạo | Admission ở Pod CREATE hoặc scheduling/image pull lỗi | Xem ReplicaSet events/Pod create denial; tách lỗi |
| Pods chạy dù label warn=restricted | Warn không phải enforce | Bật enforce theo kế hoạch sau khi dọn vi phạm |
| Controller lâu không có Pod | Admission denial, quota, scheduling, registry hoặc thiếu permissions | Đọc events và controller status; không gộp mọi lý do |
| Policy OPA unit pass nhưng admission fail | Rego input adapter, binding, webhook, defaulting/mutation khác | Test integration đúng engine |
| Image hợp lệ theo prefix nhưng untrusted | Tag mutable, digest chưa pin, verify signature thiếu | Kiểm tra artifact digest/provenance |
| Lab PSS test khác nhau giữa clusters | Policy version, OS, exemptions, distribution | Pin versions, ghi cluster context và constraints |
| Mutation đưa sidecar không được kiểm tra | Rule chỉ quét app containers | Bổ sung init/sidecar/ephemeral coverage và kiểm tra final Pod |
| Policy mới làm CI/production outage | Fail-closed không có HA/exception plan | Rollback qua quy trình được duyệt, phục hồi policy engine |
| `kubectl auth can-i --as=...` bị `cannot impersonate` | Người kiểm thử thiếu quyền impersonate | Không suy diễn deny của target identity; dùng người kiểm thử được phép |

## 28. Giám sát policy enforcement sau triển khai

Test CI chỉ là một mốc thời gian. Khi cluster hoạt động:

- Theo dõi API audit/admission metrics về Pod denial theo policy ID, namespace và owner; không log Secret values.
- Cảnh báo `pod-security.kubernetes.io/enforce` bị hạ xuống `warn` hoặc xóa, policy binding/exemption bị sửa.
- Kiểm tra thay đổi ValidatingAdmissionPolicy, webhooks, Kyverno/Gatekeeper policies, failurePolicy và trust roots.
- Theo dõi drift image digest, SecurityContext, hostPath, ServiceAccount, runtime capabilities và node pools.
- Phát hiện webhook timeout/failure và tỷ lệ request bị từ chối tăng đột biến.
- Báo cáo chính xác tỷ lệ DENY do policy vs lỗi vận hành.
- Rà soát exception định kỳ; thu hồi exceptions không còn cần hoặc đã hết hạn.
- Kiểm tra các đường không qua Pod admission thông thường, như static Pods do kubelet đọc từ node-local manifests; bảo vệ node filesystem và quyền quản trị tương ứng.
- Dùng chaos/failure tests trên cluster lab để kiểm chứng fail-open/closed và recovery, không phá availability production.

**Chính sách ở API không thay kernel isolation:** tiếp tục quan sát runtime process, seccomp/LSM, CNI enforcement, Secrets access và node compromise signals.

## 29. Khi phát hiện policy bypass hoặc rule bị tắt

Runbook ngắn:

1. **Đóng băng promotion:** ngừng đưa manifest/digest chưa được kiểm chứng sang môi trường nhạy cảm.
2. **Xác định đường bypass:** resource kind, namespace, policy ID, binding, operation, identity, time và image digest.
3. **Phân loại:** false negative trong logic, rule không match, admission disabled/fail-open, mutation, controller gap hay node/static Pod path.
4. **Giữ bằng chứng:** test fixtures, audit metadata, policy config và controller/Pod status; không in Secret values.
5. **Khoanh vùng workloads ảnh hưởng:** inventory Pods đã tạo trong cửa sổ bypass, Secret mounts và node placement.
6. **Giảm thiểu:** sửa/bật enforce policy, thu hẹp ngoại lệ và RBAC, chặn image digest hoặc workload không đạt baseline theo quy trình.
7. **Đánh giá credentials/node:** nếu có privileged/hostPath/runtime socket, điều tra blast radius tới host/PODs cùng node; rotate Secrets nếu có khả năng bị lộ.
8. **Thêm regression fixture:** mô phỏng chính xác đường bypass dưới dạng negative case lặp lại được.
9. **Chạy toàn ma trận:** positive tests để tránh outage, negative tests để xác minh đã chặn, integration và runtime kiểm tra.
10. **Rà soát owner:** nguyên nhân gốc, giới hạn exception, cập nhật runbook và thời hạn kiểm tra lại.

Không tuyên bố hệ thống an toàn chỉ vì policy YAML trong Git đã được sửa; cần xác minh **policy triển khai thật đã hoạt động** và những workload vi phạm trước đó đã được xử lý.

## 30. Checklist kiểm thử trước release

### Policy và test design

- [ ] Có policy ID/version, scope, resource kinds, operations và chủ sở hữu rõ ràng.
- [ ] Mọi rule quan trọng có **positive** và **negative** test.
- [ ] Các case biên, thiếu trường, sidecar/init/ephemeral và exception đã được bao phủ.
- [ ] Các fixtures không chứa credential thật hoặc dữ liệu khách hàng.
- [ ] Một negative test chỉ thay một yếu tố so với fixture hợp lệ khi có thể.
- [ ] Test oracle kiểm tra đúng policy/rule denial, không chỉ exit code.

### Integration và admission

- [ ] Test phân biệt client dry-run với server dry-run.
- [ ] Namespace test có nhãn `enforce/warn/audit` và version đúng kỳ vọng.
- [ ] Test principal có quyền cần thiết; lỗi RBAC không được tính là policy denial.
- [ ] Policy engine/bindings/exceptions hoạt động trên cluster test.
- [ ] Admission webhook tương thích dry-run và `failurePolicy` được thử trong môi trường phù hợp.
- [ ] Các request CREATE/UPDATE và controller→Pod paths được xác minh riêng.
- [ ] Có bằng chứng Pod nào được chấp nhận và không có Pod negative nào bị tạo.

### Runtime, supply chain và vận hành

- [ ] Image digest, signature, provenance, SBOM và CVE exceptions được kiểm tra theo chính sách.
- [ ] Pod hợp lệ được chạy thử trên node Linux phù hợp khi cần.
- [ ] SecurityContext sau admission khớp runtime UID/capabilities/NoNewPrivs.
- [ ] NetworkPolicy đã có connectivity tests, không chỉ object tồn tại.
- [ ] ServiceAccount/Secret references và quyền exec/debug được test độc lập.
- [ ] CI có PASS/FAIL/INCONCLUSIVE rõ, không fail-open khi engine không sẵn sàng.
- [ ] Policy changes, exemptions và namespace label drift được monitor/audit.
- [ ] Có rollback, incident response và người phê duyệt exceptions.
- [ ] Các namespace lab được dọn sau khi xác nhận quyền sở hữu.

## 31. Bài tập tình huống và câu hỏi tự kiểm tra

**Tình huống A:** Một manifest `privileged: true` trả HTTP 403 do user không được create Pod. Kiểm thử negative có PASS chưa?  
*Chưa.* Đó là lỗi authz; phải kiểm tra bằng principal có quyền create Pod và ghi denial đúng PSA/policy.

**Tình huống B:** Một Deployment vi phạm được API chấp nhận khi dry-run. Có thể kết luận PSA không hoạt động?  
*Chưa.* Cần xét resource/operation; PSS enforce trên Pod creation không đồng nghĩa trực tiếp từ chối mọi Deployment object. Kiểm tra Pod fixture tương ứng và controller behavior.

**Tình huống C:** Namespace có `warn=restricted`, Pod vi phạm được chấp nhận kèm cảnh báo. Policy có sai không?  
*Không nhất thiết.* Warn không có nghĩa deny; nếu mục tiêu là chặn, phải có enforce hoặc policy khác.

**Tình huống D:** Unit Rego cho kết quả deny đúng nhưng `kubectl apply --dry-run=server` vẫn cho phép. Nguyên nhân nào cần xét?  
Policy chưa cài/bind, wrong matchConstraints, engine unavailable/fail-open, khác input sau mutation, operation/subresource không được bao phủ hoặc CI test không tương đương admission.

**Tình huống E:** Một image được ký, nhưng Pod dùng tag thay đổi được. Tại sao vẫn có rủi ro?  
Signature/digest được verify có thể không khớp artifact cuối cùng được node pull; cần pin digest, kiểm tra identity/provenance và registry behavior.

**Câu hỏi tự kiểm tra:**

1. Positive test và negative test khác nhau ở điều gì?
2. Vì sao một policy deny test trả exit code khác 0 vẫn có thể là INCONCLUSIVE?
3. Thế nào là false positive và false negative của admission policy?
4. Vì sao phải dùng `--dry-run=server` để thử PSA, không chỉ `--dry-run=client`?
5. Warn và audit có tự chặn Pod vi phạm không?
6. Vì sao Pod image có chữ ký vẫn cần quét CVE và kiểm tra provenance?
7. PSS Restricted có kiểm tra Secret references theo workload không?
8. Vì sao policy cần test cả `initContainers` và `ephemeralContainers`?
9. Việc Deployment được chấp nhận có chứng minh Pod tương lai được chấp nhận không?
10. Vì sao phải kiểm tra mutation/defaulting trước khi đánh giá policy cuối?
11. Một webhook không hỗ trợ dry-run khiến test bị từ chối có tính là rule DENY PASS không?
12. Khi admission policy đổi từ Deny sang Warn, những test nào phải đổi kết quả?
13. Có nên thử privileged Pod bằng cách tạo thật trên production để kiểm tra denial không?
14. Ba nguồn bằng chứng nào cần đối chiếu để xác nhận runtime security?
15. Cần làm gì khi một negative fixture từng bị chặn nay được chấp nhận?

**Đáp án tóm tắt:** (1) hợp lệ ALLOW, vi phạm DENY; (2) có thể lỗi RBAC/schema/network; (3) chặn sai hợp lệ và cho phép sai vi phạm; (4) client không chạy server admission; (5) không; (6) phục vụ các mục tiêu tin cậy khác nhau; (7) không mặc định; (8) tránh bỏ sót đường container; (9) không; (10) object cuối có thể khác raw YAML; (11) không, phải phân loại; (12) negative DENY giờ có thể accept kèm warn, cần gate đúng mong muốn; (13) không; (14) manifest Git, PodSpec cuối, runtime state; (15) dừng promotion, điều tra scope/binding/exemption, sửa và thêm regression.

## 32. Tài liệu chuẩn để triển khai và xác minh

Các nguồn chính thức sau cần được đối chiếu với **Kubernetes/OPA/policy engine version** của cluster:

- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — mức Baseline/Restricted và yêu cầu theo hệ điều hành.
- [Kubernetes: Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — `enforce`, `warn`, `audit` và phiên bản policy.
- [Kubernetes: Configure Pod Security Admission](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/) — cách thiết lập labels và kiểm thử namespace.
- [Kubernetes: Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — các điểm quyết định ở API server.
- [Kubernetes: Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — webhooks, dry-run, `sideEffects` và `failurePolicy`.
- [Kubernetes: ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — CEL, policy bindings và validationActions.
- [Kubernetes: RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — phân quyền và nguyên nhân yêu cầu bị từ chối.
- [Kubernetes: SecurityContext](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — kiểm soát runtime và kiểm chứng Linux process.
- [Open Policy Agent: Policy Testing](https://www.openpolicyagent.org/docs/policy-testing/) — unit tests, Rego và quy trình CI.
- [Kyverno: Testing Policies](https://kyverno.io/docs/kyverno-cli/usage/test/) — thử policy/fixture theo version CLI.
- [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/) — Constraints và policy-as-code enforcement.
- [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — bảo vệ và phân loại API audit events.

## 33. Ghi nhớ

**Kiểm thử deployment policy phải chứng minh cả hai phía: workload hợp lệ được cho phép, workload vi phạm bị chặn đúng chính sách.** Một mã lỗi khác 0 chưa phải bằng chứng bảo mật; một YAML policy có trong Git chưa chứng minh admission đã enforce; một server-side dry-run PASS chưa chứng minh runtime đã chạy an toàn. Hãy dùng fixtures có expected decisions rõ, positive/negative/boundary/exception/failure tests, đối chiếu client/offline/server/controller/runtime, ghi bằng chứng theo rule ID/version và dừng promotion với mọi kết quả FAIL hoặc INCONCLUSIVE. Chỉ khi chính sách có thể được kiểm thử lặp lại, không tự làm lộ bí mật và có owner/rollback/monitoring thì nó mới là kiểm soát triển khai đáng tin cậy.
