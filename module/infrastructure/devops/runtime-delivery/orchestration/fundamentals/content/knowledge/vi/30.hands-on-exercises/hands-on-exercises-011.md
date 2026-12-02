# Thu thập bằng chứng để đánh giá sẵn sàng, bảo mật và khả năng phục hồi

## Mục tiêu bài thực hành

Một cluster Kubernetes có thể hiển thị node Ready và Pod Running nhưng vẫn chưa đủ điều kiện nhận workload quan trọng. Readiness probe có thể cấu hình sai; Service có thể không có endpoint phục vụ; workload có thể chạy với quyền quá rộng; NetworkPolicy có thể không được CNI thực thi; hoặc một Pod/node mất đi có thể làm dịch vụ gián đoạn lâu hơn mục tiêu.

Bài thực hành này hướng dẫn xây dựng một evidence pack (bộ bằng chứng) để đánh giá ba khía cạnh:

- **Readiness:** workload khởi động, vượt qua health checks, được Service định tuyến và có đủ tài nguyên để phục vụ.
- **Security:** workload chạy với quyền tối thiểu, tuân thủ Pod Security, RBAC giới hạn đúng phạm vi và NetworkPolicy được thực thi.
- **Resilience:** workload tự phục hồi khi mất một replica, PDB kiểm soát voluntary disruption và quy trình drain node không làm dịch vụ xuống dưới ngưỡng chấp nhận.

Người học triển khai một ứng dụng HTTP thử nghiệm trong namespace riêng, thu thập trạng thái trước và sau khi tạo lỗi có kiểm soát, rồi kết luận PASS, FAIL hoặc INCONCLUSIVE dựa trên bằng chứng. Kết quả là một báo cáo có thể được người khác tái hiện và kiểm tra lại.

## Kịch bản và phạm vi

Giả sử đội platform chuẩn bị đưa một dịch vụ HTTP stateless lên cluster. Dịch vụ có ba replica, được truy cập qua ClusterIP Service và cần:

1. Chỉ nhận traffic khi ứng dụng thực sự sẵn sàng.
2. Chạy non-root, không cần Linux capabilities bổ sung và không cần token Kubernetes API.
3. Chỉ nhận traffic từ workload kiểm thử được cho phép.
4. Cho phép một Pod bị mất mà dịch vụ vẫn còn endpoint phục vụ.
5. Chịu được việc bảo trì một node test khi còn đủ capacity.

Ta dùng các tên sau trong bài:

| Thành phần | Giá trị |
|---|---|
| Namespace ứng dụng | lab-evidence |
| Namespace được phép gọi ứng dụng | lab-probe |
| Namespace không được phép gọi | lab-denied |
| Deployment | readiness-demo |
| Service | readiness-demo |
| Số replica | 3 |
| Container port | 8080 |
| PDB | readiness-demo-pdb |
| ServiceAccount ứng dụng | app-runtime |
| ServiceAccount quan sát | observer |

Đây là lab trong cluster dev/staging có quyền tạo namespace và workload. Không chạy các thao tác xóa Pod, drain node hoặc fault injection trên production chỉ để hoàn thành bài. Nếu cluster dùng chung, chỉ thực hiện phần node drain khi có node dành riêng cho thử nghiệm và đã xác nhận các workload khác không bị ảnh hưởng.

## Bằng chứng cần thu thập

Một evidence pack tốt phải cho biết **đã kiểm tra điều gì, ở đâu, lúc nào, bằng lệnh nào, kết quả mong đợi là gì và kết quả thực tế ra sao**. Chỉ chụp ảnh màn hình trạng thái cuối thường không đủ để xác định quá trình phục hồi.

| Nhóm | Bằng chứng chính |
|---|---|
| Context và inventory | Cluster context, Kubernetes version, node version/condition, namespace và thời điểm thu thập |
| Readiness | Probe cấu hình, Pod Ready, Deployment Available, EndpointSlice, HTTP request thành công, resource usage |
| Security | Pod Security Admission label, securityContext, service account token setting, RBAC allow/deny, NetworkPolicy allow/deny, image identity |
| Resilience | Replica count trước/sau khi xóa Pod, thời gian tạo replica thay thế, PDB status, kết quả node drain test |
| Observability | Events, logs, metrics, timestamps, lỗi và thời gian phục hồi |
| Kết luận | PASS/FAIL/INCONCLUSIVE cho từng tiêu chí, ngoại lệ, rủi ro còn lại và người xác nhận |

Không đưa Secret data, token, kubeconfig, private key, thông tin khách hàng hoặc payload nhạy cảm vào evidence pack. Redact địa chỉ nội bộ, account ID và tên tài nguyên nếu báo cáo được chia sẻ ra ngoài nhóm có quyền.

## Điều kiện tiên quyết và giới hạn an toàn

Trước khi bắt đầu, xác nhận:

- Có cluster dev/staging và context đúng.
- Người thực hiện có quyền tạo namespace, Deployment, Service, PDB, NetworkPolicy, Role và RoleBinding trong phạm vi lab.
- Có ít nhất hai worker node đủ điều kiện nếu muốn thực hiện node drain; ba node giúp kiểm tra phân bố replica rõ hơn.
- CNI của cluster hỗ trợ NetworkPolicy. Nếu không hỗ trợ, phần kiểm thử allow/deny phải ghi INCONCLUSIVE.
- Metrics Server hoặc nguồn metrics tương đương sẵn sàng nếu muốn thu thập kubectl top.
- Có image HTTP thử nghiệm được phép sử dụng trong registry của tổ chức.
- Có người giám sát khi thực hiện drain và biết cách uncordon node.

Trong manifest minh họa, image là nginxinc/nginx-unprivileged:1.27-alpine để lab có thể khởi chạy HTTP server trên cổng 8080. Khi đánh giá sẵn sàng production, thay bằng image đã được tổ chức phê duyệt, pin theo digest và lưu bằng chứng về scan, chữ ký/provenance. Tag minh họa không tự chứng minh image integrity.

Không dùng --force, --disable-eviction, xóa PVC hoặc sửa tài nguyên cluster-scoped để vượt qua một bài kiểm thử bị chặn. Khi điều kiện an toàn không đáp ứng, dừng và ghi nhận giới hạn.

## Bước 1: xác nhận cluster và tạo thư mục evidence

Xác nhận context trước mọi thao tác ghi:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl version
kubectl get nodes -o wide
kubectl auth can-i create namespaces
~~~

Nếu context không phải cluster lab, dừng lại. Ghi lại thời điểm và inventory ban đầu:

~~~bash
EVIDENCE_DIR="evidence-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$EVIDENCE_DIR"

{
  date -u
  kubectl config current-context
  kubectl version
  kubectl get nodes -o wide
} > "$EVIDENCE_DIR/00-context-and-nodes.txt" 2>&1

kubectl get events -A --sort-by=.metadata.creationTimestamp > "$EVIDENCE_DIR/01-events-before.txt"
~~~

Giữ cùng Bash session cho các bước dùng biến EVIDENCE_DIR. Nếu mở terminal mới, gán EVIDENCE_DIR về đúng thư mục evidence đã tạo.

Kiểm tra số node Ready, taint, allocatable CPU/memory và topology label. Nếu node đang NotReady hoặc cluster đã có cảnh báo nghiêm trọng, không tạo fault mới cho đến khi baseline được hiểu và chấp nhận.

## Bước 2: triển khai workload thử nghiệm có health checks và security context

Tạo file lab-evidence.yaml trên máy thực hành với nội dung sau. Manifest gồm namespace áp dụng Pod Security Admission ở mức restricted, ServiceAccount không tự mount token, Deployment ba replica, Service, PDB, NetworkPolicy và RBAC đọc giới hạn trong namespace.

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lab-evidence
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-runtime
  namespace: lab-evidence
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: readiness-demo
  namespace: lab-evidence
spec:
  replicas: 3
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: readiness-demo
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: readiness-demo
    spec:
      serviceAccountName: app-runtime
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 101
        runAsGroup: 101
        seccompProfile:
          type: RuntimeDefault
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: readiness-demo
      containers:
        - name: web
          image: nginxinc/nginx-unprivileged:1.27-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: tmp
              mountPath: /tmp
            - name: cache
              mountPath: /var/cache/nginx
      volumes:
        - name: tmp
          emptyDir: {}
        - name: cache
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: readiness-demo
  namespace: lab-evidence
spec:
  selector:
    app: readiness-demo
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: readiness-demo-pdb
  namespace: lab-evidence
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: readiness-demo
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: lab-evidence
spec:
  podSelector: {}
  policyTypes:
    - Ingress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-probe-client
  namespace: lab-evidence
spec:
  podSelector:
    matchLabels:
      app: readiness-demo
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              lab-access: probe
          podSelector:
            matchLabels:
              app: probe-client
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: observer
  namespace: lab-evidence
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: observer
  namespace: lab-evidence
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: observer
  namespace: lab-evidence
subjects:
  - kind: ServiceAccount
    name: observer
    namespace: lab-evidence
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: observer
~~~

Manifest đặt root filesystem ở chế độ chỉ đọc và chỉ cấp emptyDir cho thư mục tạm/cache của Nginx. Các request/limit là giá trị lab ban đầu; cần điều chỉnh theo workload thật. PDB yêu cầu tối thiểu hai Pod khả dụng khi dùng Eviction API. NetworkPolicy mặc định chặn ingress đến Pod trong namespace và chỉ cho phép Pod có nhãn app=probe-client từ namespace có nhãn lab-access=probe.

Áp dụng manifest:

~~~bash
kubectl apply -f lab-evidence.yaml
kubectl create namespace lab-probe
kubectl create namespace lab-denied
kubectl label namespace lab-probe lab-access=probe
~~~

Nếu namespace đã tồn tại, kiểm tra trước khi label hoặc tái sử dụng; không xóa namespace dùng chung. Đảm bảo nhãn lab-access=probe chỉ được gắn cho namespace được phép truy cập.

## Bước 3: đánh giá readiness và đường phục vụ

Chờ Deployment đạt Available:

~~~bash
kubectl rollout status deployment/readiness-demo -n lab-evidence --timeout=120s
kubectl wait --for=condition=available deployment/readiness-demo -n lab-evidence --timeout=120s
kubectl get deployment readiness-demo -n lab-evidence
kubectl get pods -n lab-evidence -l app=readiness-demo -o wide
kubectl get endpointslice -n lab-evidence -l kubernetes.io/service-name=readiness-demo
kubectl describe pdb readiness-demo-pdb -n lab-evidence
~~~

Kết quả mong đợi:

- Deployment có 3 desired, updated và available replicas.
- Ba Pod có condition Ready và không lặp restart bất thường.
- EndpointSlice có endpoint Ready trỏ đến Pod ứng dụng.
- PDB hiển thị minAvailable: 2 và khi cả ba replica khỏe, disruptionsAllowed thường là 1.
- Startup probe cho ứng dụng thời gian khởi động; readiness quyết định nhận traffic; liveness chỉ restart container khi tiến trình không còn khỏe theo định nghĩa probe.

Probe HTTP / chỉ phù hợp với image demo. Ứng dụng thật cần endpoint health có semantics rõ ràng. Readiness không nên thất bại dây chuyền chỉ vì một dependency tạm thời nếu ứng dụng vẫn có thể phục vụ chức năng hoặc fallback; liveness không nên restart tất cả replica chỉ vì database bên ngoài đang lỗi.

Tạo client kiểm tra trong namespace được cho phép:

~~~bash
kubectl run probe-client -n lab-probe --image=busybox:1.36 --labels=app=probe-client --restart=Never --command -- sh -c "sleep 3600"
kubectl wait --for=jsonpath='{.status.phase}'=Running pod/probe-client -n lab-probe --timeout=60s
kubectl exec -n lab-probe probe-client -- wget -qO- -T 3 http://readiness-demo.lab-evidence.svc.cluster.local/
~~~

HTTP response thành công chứng minh đường đi từ client được phép qua DNS, Service, EndpointSlice, NetworkPolicy và Pod trong lần kiểm tra đó. Nó chưa chứng minh mọi zone hoặc mọi đường mạng đều hoạt động.

Thu thập metrics nếu Metrics Server có sẵn:

~~~bash
kubectl top nodes
kubectl top pods -n lab-evidence
kubectl get events -n lab-evidence --sort-by=.metadata.creationTimestamp
~~~

Nếu kubectl top không hoạt động vì Metrics API chưa được cài hoặc không sẵn sàng, ghi nhận giới hạn nguồn metrics thay vì kết luận workload không có CPU/memory usage.

## Bước 4: đánh giá security posture

### Pod Security và securityContext

Kiểm tra namespace label và cấu hình Pod:

~~~bash
kubectl get namespace lab-evidence --show-labels
kubectl get deployment readiness-demo -n lab-evidence -o yaml
kubectl get pods -n lab-evidence -l app=readiness-demo
~~~

Đối chiếu các thuộc tính:

| Kiểm soát | Bằng chứng mong đợi |
|---|---|
| Pod Security Admission | Namespace enforce mức restricted; không có cảnh báo admission khi tạo Pod |
| Non-root | runAsNonRoot: true, UID khác 0 |
| Privilege escalation | allowPrivilegeEscalation: false |
| Linux capabilities | Drop ALL; chỉ thêm capability nếu có lý do và phê duyệt |
| Seccomp | RuntimeDefault hoặc profile được tổ chức quản lý |
| Root filesystem | readOnlyRootFilesystem: true nếu ứng dụng hỗ trợ |
| Host access | Không dùng hostNetwork, hostPID, hostIPC hoặc hostPath trong lab |
| API token | automountServiceAccountToken: false cho ứng dụng không gọi Kubernetes API |

Nếu Pod bị từ chối bởi Pod Security Admission, đọc event/response để biết field vi phạm. Không hạ namespace về privileged chỉ để manifest được chấp nhận; sửa cấu hình Pod theo chính sách hoặc ghi rõ ngoại lệ cần được xem xét.

### RBAC least privilege

ServiceAccount observer chỉ được đọc Pod, Service, Endpoint và EndpointSlice trong namespace lab-evidence. Kiểm tra quyền bằng impersonation:

~~~bash
kubectl auth can-i list pods --as=system:serviceaccount:lab-evidence:observer -n lab-evidence
kubectl auth can-i get services --as=system:serviceaccount:lab-evidence:observer -n lab-evidence
kubectl auth can-i create deployments --as=system:serviceaccount:lab-evidence:observer -n lab-evidence
kubectl auth can-i get secrets --as=system:serviceaccount:lab-evidence:observer -n lab-evidence
~~~

Kết quả mong đợi lần lượt là yes, yes, no và no. Người chạy lệnh cần quyền impersonate ServiceAccount; nếu bị từ chối ở bước impersonation, nhờ quản trị viên hoặc người có quyền phù hợp chạy bài kiểm tra và lưu kết quả. Không cấp quyền impersonation rộng chỉ để hoàn thành lab.

Ứng dụng dùng ServiceAccount app-runtime với token automount tắt và không có RoleBinding. Điều này giảm khả năng lấy token trong container để gọi Kubernetes API khi ứng dụng không cần quyền đó.

### NetworkPolicy

Tạo client ở namespace không được phép:

~~~bash
kubectl label namespace lab-denied lab-access=denied
kubectl run denied-client -n lab-denied --image=busybox:1.36 --labels=app=probe-client --restart=Never --command -- sh -c "sleep 3600"
kubectl wait --for=jsonpath='{.status.phase}'=Running pod/denied-client -n lab-denied --timeout=60s
~~~

Kiểm tra request:

~~~bash
# Từ namespace được allow: dự kiến thành công
kubectl exec -n lab-probe probe-client -- wget -qO- -T 3 http://readiness-demo.lab-evidence.svc.cluster.local/ > "$EVIDENCE_DIR/11-allowed-network-test.txt" 2>&1

# Từ namespace không được allow: dự kiến timeout hoặc bị chặn
if kubectl exec -n lab-denied denied-client -- wget -qO- -T 3 http://readiness-demo.lab-evidence.svc.cluster.local/ > "$EVIDENCE_DIR/12-denied-network-test.txt" 2>&1; then
  echo "UNEXPECTED: request from denied namespace succeeded" >> "$EVIDENCE_DIR/12-denied-network-test.txt"
else
  echo "Request failed; verify the allowed request succeeded and confirm CNI policy enforcement" >> "$EVIDENCE_DIR/12-denied-network-test.txt"
fi

# Xem policy đã được tạo
kubectl get networkpolicy -n lab-evidence
kubectl describe networkpolicy allow-probe-client -n lab-evidence
~~~

Nếu request từ lab-denied vẫn thành công, NetworkPolicy có thể chưa được CNI thực thi, policy/selector chưa đúng hoặc traffic không đi qua dataplane mà policy kiểm soát. Đánh dấu FAIL hoặc INCONCLUSIVE, kiểm tra khả năng hỗ trợ NetworkPolicy của CNI và lặp lại bằng một nguồn/đích xác định. Việc object NetworkPolicy tồn tại không chứng minh policy đang được thực thi.

NetworkPolicy là kiểm soát lớp mạng cho Pod; nó không thay thế Kubernetes RBAC hoặc authorization trong ứng dụng. Các policy ingress là additive: traffic được phép bởi bất kỳ policy áp dụng nào có thể được chấp nhận. Khi đánh giá production, cần kiểm tra toàn bộ policy selector trong namespace, không chỉ hai policy của lab.

### Image identity và supply chain

Ghi nhận image reference và imageID runtime báo:

~~~bash
kubectl get pods -n lab-evidence -l app=readiness-demo -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[0].image}{" "}{.status.containerStatuses[0].imageID}{" "}{end}'
~~~

Với workload production, evidence nên bao gồm image digest bất biến, nguồn registry tin cậy, kết quả vulnerability scan, chữ ký/provenance theo chính sách tổ chức và quy trình cập nhật image. Một tag có thể được trỏ sang nội dung khác; tag đơn lẻ không đủ làm bằng chứng identity bất biến.

## Bước 5: kiểm tra khả năng tự phục hồi khi mất một replica

Ghi lại danh sách Pod và endpoint trước thử nghiệm. Chọn đúng một Pod trong namespace lab:

~~~bash
{
  date -u
  kubectl get deployment readiness-demo -n lab-evidence
  kubectl get pods -n lab-evidence -l app=readiness-demo -o wide
  kubectl get endpointslice -n lab-evidence -l kubernetes.io/service-name=readiness-demo
} | tee -a "$EVIDENCE_DIR/13-replica-recovery.txt"

kubectl get pods -n lab-evidence -l app=readiness-demo -o wide
kubectl get endpointslice -n lab-evidence -l kubernetes.io/service-name=readiness-demo
~~~

Trong Bash:

~~~bash
POD=$(kubectl get pods -n lab-evidence -l app=readiness-demo -o jsonpath='{.items[0].metadata.name}')
date -u
kubectl delete pod "$POD" -n lab-evidence
kubectl get pods -n lab-evidence -l app=readiness-demo -w
~~~

Kết thúc watch bằng Ctrl+C sau khi Pod thay thế xuất hiện. Sau đó xác minh:

~~~bash
kubectl wait --for=condition=available deployment/readiness-demo -n lab-evidence --timeout=120s
kubectl get deployment readiness-demo -n lab-evidence
kubectl get pods -n lab-evidence -l app=readiness-demo -o wide
kubectl get endpointslice -n lab-evidence -l kubernetes.io/service-name=readiness-demo
kubectl describe pdb readiness-demo-pdb -n lab-evidence
{
  date -u
  kubectl get deployment readiness-demo -n lab-evidence
  kubectl get pods -n lab-evidence -l app=readiness-demo -o wide
  kubectl get endpointslice -n lab-evidence -l kubernetes.io/service-name=readiness-demo
} | tee -a "$EVIDENCE_DIR/13-replica-recovery.txt"
~~~

Ghi thời điểm xóa Pod, thời điểm Pod thay thế Ready, số endpoint Ready và lỗi/latency quan sát được. Deployment/ReplicaSet sẽ đưa số replica về desired state; Service chỉ nên gửi traffic đến endpoint phù hợp readiness.

Xóa Pod trực tiếp là thử nghiệm self-healing của controller, không phải bài kiểm tra PDB. PDB bảo vệ voluntary eviction qua Eviction API; thao tác xóa Pod trực tiếp không được dùng để kết luận PDB hoạt động.

Tiêu chí đạt gợi ý:

- Deployment quay lại 3/3 Available trong recovery objective đã định.
- Có ít nhất hai endpoint Ready trong suốt thử nghiệm.
- Request từ client được phép tiếp tục thành công hoặc lỗi nằm trong ngưỡng đã thống nhất.
- Không có dữ liệu hoặc side effect bị mất/trùng ngoài semantics ứng dụng.
- Không có restart loop hoặc saturation bất thường ở replica còn lại.

## Bước 6: kiểm tra PDB và node drain trong môi trường dành riêng

PDB giúp giới hạn số Pod bị gián đoạn do thao tác voluntary eviction. Với ba replica và minAvailable: 2, hệ thống thường chỉ cho phép eviction khi vẫn giữ được ít nhất hai Pod Available.

Trước khi drain:

1. Xác nhận cluster có ít nhất hai node worker đủ điều kiện.
2. Chọn node test; kiểm tra mọi Pod trên node và owner của chúng.
3. Xác nhận workload khác trên node đã được chuyển đi hoặc có kế hoạch riêng.
4. Xác nhận dữ liệu trong emptyDir của lab chỉ là cache/tmp có thể xóa.
5. Kiểm tra PDB, số replica Available, capacity và EndpointSlice.

Sau khi hoàn tất network test, xóa hai Pod client độc lập trước khi drain. Chúng được tạo trực tiếp bằng kubectl run, không thuộc Deployment/Job; nếu còn trên node mục tiêu, drain có thể dừng vì Pod không được controller quản lý.

~~~bash
kubectl delete pod probe-client -n lab-probe --ignore-not-found
kubectl delete pod denied-client -n lab-denied --ignore-not-found
~~~

~~~bash
kubectl get pods -A -o wide --field-selector spec.nodeName=<test-node>
kubectl get pdb -n lab-evidence
kubectl describe pdb readiness-demo-pdb -n lab-evidence
kubectl get nodes
{
  date -u
  kubectl get node <test-node> -o wide
  kubectl get pods -A -o wide --field-selector spec.nodeName=<test-node>
  kubectl describe pdb readiness-demo-pdb -n lab-evidence
} | tee -a "$EVIDENCE_DIR/14-node-drain.txt"
~~~

Chỉ trên node dành riêng cho lab, thực hiện:

~~~bash
kubectl cordon <test-node>
kubectl drain <test-node> --ignore-daemonsets --delete-emptydir-data --timeout=120s 2>&1 | tee -a "$EVIDENCE_DIR/14-node-drain.txt"
kubectl get pods -n lab-evidence -l app=readiness-demo -o wide
kubectl get pdb readiness-demo-pdb -n lab-evidence
kubectl uncordon <test-node>
{
  date -u
  kubectl get node <test-node> -o wide
  kubectl get pods -A -o wide --field-selector spec.nodeName=<test-node>
  kubectl get pods -n lab-evidence -l app=readiness-demo -o wide
  kubectl describe pdb readiness-demo-pdb -n lab-evidence
} | tee -a "$EVIDENCE_DIR/14-node-drain.txt"
~~~

--delete-emptydir-data cho phép drain xóa Pod có emptyDir; dữ liệu trong các volume tạm này sẽ mất. Chỉ dùng khi đã xác nhận mọi dữ liệu trên node mục tiêu đều có thể xóa và node chỉ phục vụ bài lab. Nếu không thể chứng minh điều đó, bỏ qua node drain và ghi lý do.

Nếu drain bị chặn bởi PDB, thiếu capacity, Pod unmanaged hoặc điều kiện khác, không thêm --force hay --disable-eviction. Thu thập event và trạng thái PDB, sau đó uncordon node khi kết thúc thử nghiệm. Nếu lệnh drain thất bại sau khi cordon, node vẫn có thể ở trạng thái SchedulingDisabled; xác minh và uncordon theo kế hoạch.

Kết quả mong đợi khi drain thành công:

- Pod bị evict theo Eviction API và PDB không bị vi phạm.
- Pod thay thế được scheduler đặt lên node còn lại.
- Deployment duy trì tối thiểu hai Pod Available.
- EndpointSlice tiếp tục có endpoint phục vụ.
- Node test được uncordon sau khi kiểm tra hoàn tất.

PDB không bảo vệ trước node crash hoặc network partition. Bài drain chỉ kiểm chứng voluntary disruption. Nếu muốn diễn tập node mất đột ngột, cần môi trường riêng và công cụ fault injection của hạ tầng; không tắt một node dùng chung.

## Bước 7: thu thập evidence sau thử nghiệm

Lưu output theo từng nhóm, kèm thời điểm. Ví dụ:

~~~bash
kubectl get deployment,service,pdb,networkpolicy,serviceaccount,role,rolebinding -n lab-evidence -o yaml > "$EVIDENCE_DIR/02-workload-security.yaml"
kubectl get pods -n lab-evidence -o wide > "$EVIDENCE_DIR/03-pods-after.txt"
kubectl get endpointslice -n lab-evidence -o wide > "$EVIDENCE_DIR/04-endpoints-after.txt"
kubectl get events -n lab-evidence --sort-by=.metadata.creationTimestamp > "$EVIDENCE_DIR/05-events-after.txt"
kubectl get nodes -o wide > "$EVIDENCE_DIR/06-nodes-after.txt"
kubectl describe pdb readiness-demo-pdb -n lab-evidence > "$EVIDENCE_DIR/07-pdb.txt"
kubectl get networkpolicy -n lab-evidence -o yaml > "$EVIDENCE_DIR/08-network-policy.yaml"
kubectl top pods -n lab-evidence > "$EVIDENCE_DIR/09-resource-usage.txt" 2>&1

{
  date -u
  kubectl auth can-i list pods --as=system:serviceaccount:lab-evidence:observer -n lab-evidence
  kubectl auth can-i get services --as=system:serviceaccount:lab-evidence:observer -n lab-evidence
  kubectl auth can-i create deployments --as=system:serviceaccount:lab-evidence:observer -n lab-evidence
  kubectl auth can-i get secrets --as=system:serviceaccount:lab-evidence:observer -n lab-evidence
} > "$EVIDENCE_DIR/10-rbac-checks.txt" 2>&1

~~~

Các lệnh xuất YAML có thể chứa thông tin cấu hình nhạy cảm trong workload thật. Trước khi lưu hoặc chia sẻ, kiểm tra và redact env literal, Secret reference nhạy cảm, annotation nội bộ, hostname/IP và metadata không cần thiết. Không dùng kubectl get secrets -o yaml để tạo evidence.

Evidence pack tối thiểu có thể tổ chức như sau:

~~~text
evidence-<timestamp>/
  00-context-and-nodes.txt
  01-events-before.txt
  02-workload-security.yaml
  03-pods-after.txt
  04-endpoints-after.txt
  05-events-after.txt
  06-nodes-after.txt
  07-pdb.txt
  08-network-policy.yaml
  09-resource-usage.txt
  10-rbac-checks.txt
  11-allowed-network-test.txt
  12-denied-network-test.txt
  13-replica-recovery.txt
  14-node-drain.txt
  15-assessment.md
~~~

Không nhất thiết phải có đủ file nếu một test không được thực hiện; ghi rõ NOT RUN và lý do thay vì tạo output giả. Các lệnh ở Bước 5 và Bước 6 append timestamp cùng trạng thái trước/sau vào 13-replica-recovery.txt và 14-node-drain.txt; bổ sung kết luận ngay khi thử nghiệm kết thúc, không tái tạo thời gian từ trí nhớ.

## Bước 8: đánh giá theo tiêu chí PASS/FAIL/INCONCLUSIVE

Không gộp tất cả kết quả thành một nhãn “cluster khỏe”. Chấm từng nhóm riêng để biết chính xác bằng chứng nào còn thiếu.

| Nhóm | PASS khi | FAIL khi | INCONCLUSIVE khi |
|---|---|---|---|
| Readiness | 3/3 replica Available; probe hoạt động; endpoint Ready; request test thành công; resource nằm trong ngưỡng | Pod không Ready, Service không có endpoint hoặc request lỗi vượt ngưỡng | Thiếu metrics hoặc test client không chạy được |
| Security: Pod | Restricted policy được enforce; non-root; no privilege escalation; drop capabilities; seccomp đúng | Pod dùng quyền vượt yêu cầu hoặc admission policy bị nới để bỏ qua lỗi | Cluster không bật Pod Security Admission và chưa có kiểm soát tương đương |
| Security: RBAC | Observer đọc được tài nguyên cần thiết nhưng không tạo Deployment/Pod và không đọc Secret | Có quyền vượt phạm vi cần thiết | Không có quyền impersonation để kiểm tra |
| Security: Network | Nguồn allow truy cập; nguồn deny bị chặn; CNI xác nhận enforcement | Nguồn ngoài allow vẫn truy cập được trong khi policy phải chặn | CNI không hỗ trợ NetworkPolicy hoặc test path không xác định |
| Security: image | Image digest và provenance/scan đáp ứng chính sách | Image không tin cậy hoặc vi phạm policy | Lab chỉ dùng tag minh họa, chưa có bằng chứng digest/provenance |
| Resilience: replica | Pod thay thế Ready trong recovery objective; endpoint và SLI giữ ngưỡng | Không phục hồi, mất endpoint hoặc SLI vượt ngưỡng | Không thu được timestamp/metrics để xác định thời gian phục hồi |
| Resilience: node | Drain tuân thủ PDB, workload được reschedule và node được uncordon | PDB bị vi phạm hoặc workload không phục hồi | Không có node test riêng hoặc không đủ capacity để chạy drain |

Một tiêu chí INCONCLUSIVE không được tính như PASS. Báo cáo nên nêu rõ bằng chứng còn thiếu và bước tiếp theo để hoàn tất đánh giá.

## Bước 9: mẫu ghi nhận kết quả

Điền bảng sau bằng dữ liệu thực tế của lần chạy:

| Trường | Giá trị |
|---|---|
| Cluster/context |  |
| Namespace |  |
| Kubernetes version |  |
| Ngày giờ UTC |  |
| Người thực hiện |  |
| Image digest |  |
| Desired/Available replicas trước thử nghiệm |  |
| Thời điểm xóa Pod |  |
| Thời điểm Pod thay thế Ready |  |
| Recovery time |  |
| Endpoint Ready thấp nhất |  |
| PDB disruptionsAllowed trước/sau |  |
| NetworkPolicy allow test |  |
| NetworkPolicy deny test |  |
| RBAC positive/negative checks |  |
| Node drain thực hiện? |  |
| SLI/metrics có vượt ngưỡng? |  |
| Kết luận và action items |  |

Ví dụ cấu trúc báo cáo:

~~~text
Test ID: RES-01
Hypothesis: One replica can be removed without losing the minimum serving endpoints.
Scope: lab-evidence/readiness-demo, staging cluster
Fault: Delete one Deployment-managed Pod
Expected: At least two Ready endpoints; replacement Ready within agreed RTO
Observed: <record actual timestamps, endpoint count and request result>
Evidence: <file names in evidence directory>
Result: PASS | FAIL | INCONCLUSIVE
Follow-up: <owner, action and due date>
~~~

Không điền giá trị giả định vào báo cáo. Nếu không đo được thời gian phục hồi, ghi rõ thiếu timestamp thay vì tự ước lượng.

## Bước 10: xử lý khi kết quả không đạt

| Phát hiện | Hướng điều tra tiếp |
|---|---|
| Deployment Available nhưng EndpointSlice rỗng | So sánh Service selector với Pod labels, port/targetPort và readiness condition |
| Pod Ready nhưng HTTP request thất bại | Kiểm tra DNS, Service port, EndpointSlice, NetworkPolicy và app logs |
| Pod bị Pod Security Admission từ chối | Đọc lỗi field cụ thể; sửa securityContext/image thay vì hạ policy |
| RBAC positive check trả no | Kiểm tra Role/RoleBinding, namespace, subject và quyền impersonation của người chạy |
| RBAC negative check trả yes | Tìm ClusterRoleBinding hoặc RoleBinding khác cấp quyền rộng |
| Request từ namespace deny vẫn thành công | Kiểm tra CNI enforcement, selector, policy additive và đường đi thực tế |
| Pod thay thế Pending | Kiểm tra node capacity, taint, affinity, image pull và events |
| Pod thay thế Ready chậm | Kiểm tra startup/readiness probe, image pull, init container và dependency startup |
| PDB không cho drain | Kiểm tra disruptionsAllowed, Available replicas, PDB selector và capacity; không bypass eviction |
| Node drain xong nhưng Pod không phục hồi | Kiểm tra scheduler events, node conditions, volume topology và resource requests |

Sau khi sửa, chạy lại test liên quan với cùng giả thuyết và tiêu chí. Thay đổi cấu hình rồi chỉ kiểm tra trạng thái cuối mà không lặp lại test ban đầu không đủ chứng minh lỗi đã được khắc phục.

## Bước 11: dọn dẹp lab

Trước khi xóa, lưu evidence và xác nhận không có dữ liệu cần giữ. Nếu đã cordon node, bảo đảm node được uncordon:

~~~bash
kubectl get nodes
kubectl delete pod probe-client -n lab-probe --ignore-not-found
kubectl delete pod denied-client -n lab-denied --ignore-not-found
kubectl delete namespace lab-evidence lab-probe lab-denied
~~~

Namespace deletion sẽ xóa các tài nguyên lab trong ba namespace. Không chạy lệnh này nếu namespace đã được dùng chung hoặc chứa tài nguyên ngoài bài thực hành.

## Những hiểu lầm thường gặp

- **Pod Running nghĩa là ứng dụng sẵn sàng:** chỉ readiness và kiểm thử request mới cho biết Pod có thể nhận traffic theo hợp đồng dịch vụ.
- **Liveness và readiness giống nhau:** readiness điều khiển khả năng nhận traffic; liveness có thể khiến container restart.
- **Có NetworkPolicy object nghĩa là đã chặn traffic:** CNI phải hỗ trợ và thực thi policy; cần test từ nguồn được phép và không được phép.
- **PDB bảo vệ mọi dạng node failure:** PDB kiểm soát voluntary eviction qua Eviction API, không ngăn node crash.
- **Xóa Pod là bài test PDB:** xóa trực tiếp Pod không tương đương eviction được PDB bảo vệ.
- **RBAC read-only có thể đọc Secret:** quyền get/list Secret phải được cấp riêng; không suy ra từ quyền đọc Pod.
- **Image tag là bằng chứng bất biến:** production nên pin digest và xác minh provenance/chữ ký.
- **Không có alert nghĩa là hệ thống khỏe:** telemetry có thể chưa được cấu hình hoặc pipeline quan sát đang lỗi.
- **Test thành công một lần chứng minh mọi failure mode:** bài lab chỉ chứng minh các giả thuyết và phạm vi đã chạy.

## Câu hỏi tự kiểm tra

- Bằng chứng nào cho biết Pod thực sự nhận traffic qua Service?
- Startup, readiness và liveness probe khác nhau như thế nào?
- Vì sao workload không cần gọi Kubernetes API nên tắt automount token?
- Những quyền nào observer được phép và bị cấm trong Role mẫu?
- Làm thế nào chứng minh NetworkPolicy được CNI thực thi?
- PDB minAvailable: 2 hoạt động ra sao khi Deployment có ba replica?
- Vì sao xóa Pod trực tiếp không kiểm tra PDB?
- Điều kiện nào phải đạt trước khi drain một node test?
- Những trường nào cần ghi để tính thời gian phục hồi replica?
- Khi nào kết quả phải là INCONCLUSIVE thay vì PASS?
- Evidence pack cần được redact những loại dữ liệu nào trước khi chia sẻ?

## Kết quả bàn giao

Hoàn tất bài khi có evidence pack và báo cáo cho từng nhóm readiness, security, resilience. Báo cáo phải ghi cluster/context, thời gian, lệnh kiểm tra, kết quả thực tế, tiêu chí PASS/FAIL/INCONCLUSIVE, ngoại lệ và action items. Người đánh giá khác cần có đủ thông tin để hiểu phạm vi thử nghiệm, tái hiện các bước an toàn và kiểm tra lại kết luận.

Thu thập bằng chứng để đánh giá sẵn sàng, bảo mật và khả năng phục hồi là một quy trình có thể lặp lại. Health checks và EndpointSlice chứng minh đường phục vụ; securityContext, RBAC và NetworkPolicy chứng minh các giới hạn quyền; thử nghiệm mất replica, PDB và node drain chứng minh hành vi phục hồi trong phạm vi đã kiểm tra. Chỉ khi bằng chứng có timestamp, nguồn, kết quả và giới hạn rõ ràng, đội platform mới có cơ sở quyết định workload đã sẵn sàng cho bước triển khai tiếp theo.
