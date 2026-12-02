# Đặt tiêu chí xác minh bằng trạng thái nền tảng và hành vi dịch vụ

Một workload có thể được Kubernetes báo là Running nhưng người dùng vẫn không gọi được dịch vụ. Pod có thể Ready nhưng Service không có endpoint phù hợp; Deployment có thể Available trong khi API trả dữ liệu sai; Job có thể Complete nhưng không tạo ra kết quả nghiệp vụ mong muốn. Vì vậy, kiểm thử workload cần xác minh đồng thời **trạng thái nền tảng** và **hành vi mà dịch vụ cung cấp**.

Trạng thái nền tảng cho biết controller đã đạt được trạng thái khai báo đến đâu: Pod đã được schedule chưa, số replica đã sẵn sàng chưa, volume đã mount chưa, endpoint đã được công bố chưa, Job đã hoàn tất chưa. Hành vi dịch vụ cho biết người dùng hoặc workload khác có thực hiện được thao tác đúng theo contract hay không: request có trả kết quả đúng, dữ liệu có được lưu bền vững, quyền truy cập có được kiểm soát và dependency có được xử lý đúng khi lỗi hay không.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, các workload được điều phối qua desired state, scheduling, networking, storage, identity, rollout và self-healing. Một tiêu chí kiểm thử tốt cần kết nối thay đổi ở các lớp đó với tín hiệu quan sát được và kết quả dịch vụ có thể xác nhận. Bài này hướng dẫn cách chuyển yêu cầu thành điều kiện chấp nhận, chọn phép kiểm tra phù hợp và tự động hóa việc xác minh trong pipeline hoặc trên cluster.

## 1. Hai mặt cần xác minh

**Trạng thái nền tảng (platform state)** là những điều kiện có thể quan sát từ Kubernetes và hạ tầng: object đã được tạo, controller đã quan sát generation mới, Pod đã được schedule, container đã Ready, Service có endpoint, PVC đã Bound hoặc Job đã Complete.

**Hành vi dịch vụ (service behavior)** là kết quả quan sát từ góc nhìn client hoặc workload phụ thuộc: DNS phân giải đúng, request được định tuyến, response tuân theo contract, dữ liệu được lưu đúng, quyền truy cập được áp dụng và lỗi được xử lý theo chính sách.

~~~mermaid
flowchart TD
    R["Yêu cầu thay đổi"] --> C["Tiêu chí chấp nhận"]
    C --> P["Kiểm tra trạng thái nền tảng"]
    C --> S["Kiểm tra hành vi dịch vụ"]
    P --> E["Bằng chứng và kết quả"]
    S --> E
    E --> D{"Tất cả tiêu chí đạt?"}
    D -->|"Có"| A["Cho phép bước phát hành tiếp"]
    D -->|"Không"| F["Dừng, chẩn đoán và sửa"]
~~~

Hai mặt bổ sung cho nhau:

| Trạng thái nền tảng | Hành vi dịch vụ | Diễn giải |
|---|---|---|
| Đạt | Đạt | Có bằng chứng cả workload và dịch vụ hoạt động theo yêu cầu |
| Đạt | Không đạt | Hạ tầng có vẻ khỏe nhưng ứng dụng, cấu hình hoặc dependency có vấn đề |
| Không đạt | Đạt tạm thời | Dịch vụ có thể đang chạy nhờ replica cũ hoặc trạng thái chưa ổn định |
| Không đạt | Không đạt | Thay đổi chưa sẵn sàng hoặc có lỗi ở nhiều lớp |

Ví dụ, Deployment có ba replica Available nhưng endpoint API trả HTTP 500. Chỉ kiểm tra Deployment sẽ bỏ sót lỗi ứng dụng. Ngược lại, một request thành công tới Pod cũ trong khi rollout mới chưa schedule được cũng không chứng minh phiên bản mới đã được triển khai.

## 2. Chuyển yêu cầu thành tiêu chí có thể kiểm tra

Một tiêu chí xác minh cần mô tả điều kiện ban đầu, hành động, kết quả mong đợi, cách đo và thời hạn. Câu “dịch vụ phải ổn định” không đủ rõ để tự động hóa.

Mẫu Given/When/Then:

- **Given:** trạng thái ban đầu và điều kiện môi trường.
- **When:** hành động hoặc sự kiện được kiểm tra.
- **Then:** tín hiệu nền tảng và kết quả dịch vụ phải đạt.

Ví dụ:

| Thành phần | Tiêu chí chưa đo được | Tiêu chí có thể xác minh |
|---|---|---|
| Rollout | Bản phát hành thành công | Trong 5 phút, Deployment quan sát generation mới, đủ 3 replica updated và available; endpoint /version trả đúng release ID mới |
| Scheduling | Pod chạy được | Trong 60 giây, Pod rời Pending, được gán node thuộc node pool được phép và đạt Ready |
| Service discovery | Service hoạt động | Từ namespace client, DNS resolve tên Service và request tới endpoint trả đúng response contract |
| Storage | Dữ liệu được giữ lại | Ghi một record, thay Pod, đọc lại record với cùng ID và nội dung đã commit |
| Autoscaling | Hệ thống tự scale | Khi tải kiểm thử duy trì trên ngưỡng đã định, HPA tăng desired replicas trong thời hạn; service vẫn đạt SLO |
| Self-healing | Pod tự phục hồi | Xóa một Pod trong môi trường kiểm thử; controller tạo Pod thay thế và service duy trì error rate trong ngưỡng |

### Mỗi tiêu chí nên có sáu phần

1. **Scope:** workload, namespace, dependency và phiên bản chịu ảnh hưởng.
2. **Precondition:** cluster, dữ liệu, quota, node capacity và cấu hình cần có.
3. **Action:** deploy, gửi request, tạo tải, xóa Pod hoặc làm gián đoạn dependency.
4. **Platform assertion:** condition, replica, endpoint, PVC, Job hoặc HPA state cần đạt.
5. **Behavior assertion:** response, dữ liệu, side effect, latency hoặc error handling cần đạt.
6. **Deadline and evidence:** thời hạn chờ, log/metric/trace và thông tin giúp tái hiện lỗi.

Không nên chỉ ghi “đợi một lúc”. Dùng timeout hữu hạn và nêu rõ điều kiện kết thúc. Nếu quá hạn, bài kiểm thử phải thất bại và lưu bằng chứng để chẩn đoán.

## 3. Xác định trạng thái nền tảng cần kiểm tra

Kubernetes cung cấp nhiều object status và condition. Chọn tín hiệu phù hợp với loại workload; không dùng một điều kiện chung cho mọi loại tài nguyên.

### Deployment và ReplicaSet

Với Deployment, các điều kiện thường cần kiểm tra:

- §metadata.generation§: phiên bản khai báo hiện tại của object.
- §status.observedGeneration§: generation mà controller đã quan sát.
- §status.updatedReplicas§: số replica chạy Pod template mới.
- §status.readyReplicas§: số replica Ready.
- §status.availableReplicas§: số replica Available theo điều kiện availability.
- §status.conditions§: trạng thái Progressing, Available hoặc ReplicaFailure nếu có.

Tiêu chí phát hành có thể yêu cầu controller đã quan sát generation mới, đủ replica mới đã cập nhật và số replica Available đạt yêu cầu. §kubectl rollout status§ hỗ trợ chờ tiến trình rollout:

~~~bash
kubectl rollout status deployment/orders-api -n shop --timeout=180s
kubectl get deployment orders-api -n shop -o yaml
kubectl get rs -n shop -l app=orders-api
~~~

§rollout status§ xác nhận tiến trình rollout theo trạng thái Deployment; nó không kiểm tra business behavior, dữ liệu hoặc mọi dependency. Cần thêm phép thử dịch vụ sau khi rollout.

### Pod và container

Kiểm tra:

- Pod có §spec.nodeName§ phù hợp và không còn Pending ngoài thời hạn.
- Pod condition §PodScheduled§, §Initialized§, §ContainersReady§ và §Ready§.
- Container state là Running; không có restart bất thường hoặc CrashLoopBackOff.
- §restartCount§ không tăng liên tục trong cửa sổ quan sát.
- Resource requests/limits đúng với cấu hình mong đợi.
- Probe phản ánh đúng khả năng phục vụ của ứng dụng.

Ví dụ:

~~~bash
kubectl get pods -n shop -l app=orders-api -o wide
kubectl describe pod <pod-name> -n shop
kubectl wait --for=condition=Ready pod -l app=orders-api -n shop --timeout=120s
~~~

Không yêu cầu §restartCount§ luôn bằng 0 trong mọi môi trường. Một lần restart do rollout hoặc node event có thể hợp lệ; tiêu chí nên kiểm tra restart bất thường, vòng lặp crash hoặc restart trong khoảng thời gian nhạy cảm.

### Service và EndpointSlice

Service object tồn tại không có nghĩa nó có backend khỏe. Xác minh:

- Selector của Service khớp với Pod label mong đợi.
- EndpointSlice có endpoint phù hợp.
- Endpoint sẵn sàng nhận traffic theo điều kiện §ready§/§serving§.
- Port và protocol khớp với container/application.
- Request qua ClusterIP hoặc DNS Service đi tới đúng workload.

Lệnh quan sát:

~~~bash
kubectl get service orders-api -n shop -o yaml
kubectl get endpointslices -n shop -l kubernetes.io/service-name=orders-api -o yaml
~~~

EndpointSlice có thể vẫn liệt kê endpoint chưa Ready với condition tương ứng. Cần kiểm tra condition và xác nhận data plane chỉ route tới endpoint đủ điều kiện phục vụ. Nếu Service bật §publishNotReadyAddresses§, hành vi công bố endpoint có chủ đích khác với mặc định và phải được đưa vào tiêu chí.

Không chỉ đếm endpoint. Cần kiểm tra request từ góc nhìn client vì DNS, routing, NetworkPolicy, mesh hoặc gateway có thể gây lỗi dù EndpointSlice trông hợp lệ.

### StatefulSet và PersistentVolumeClaim

Với workload stateful, tiêu chí có thể gồm:

- §readyReplicas§ đạt số lượng mong đợi.
- §currentRevision§ và §updateRevision§ phản ánh phiên bản mong muốn sau rollout.
- PVC của từng replica ở trạng thái Bound.
- Volume mount thành công và filesystem/application có thể truy cập.
- Dữ liệu đã commit vẫn tồn tại sau khi Pod bị thay thế hoặc reschedule theo thiết kế.

§ReadWriteOnce§ mô tả access mode theo semantics của storage driver; không tự bảo đảm tính nhất quán dữ liệu hoặc cho phép mọi Pod cùng node truy cập theo cách tùy ý. Kiểm tra hành vi storage thực tế và đặc tính của CSI driver.

### Job và CronJob

Với Job, kiểm tra condition Complete hoặc Failed, số completions thành công và thời hạn. Với CronJob, kiểm tra lịch, §lastScheduleTime§, Job được tạo và kết quả Job; không kết luận CronJob chạy đúng chỉ vì object tồn tại.

~~~bash
kubectl get jobs -n shop
kubectl describe job <job-name> -n shop
kubectl get cronjob -n shop
kubectl get jobs -n shop --sort-by=.metadata.creationTimestamp
~~~

Job có thể hoàn tất về mặt Kubernetes nhưng không tạo đúng kết quả nghiệp vụ. Cần đọc kết quả hoặc kiểm tra side effect bằng một phép xác minh độc lập.

### HPA, PDB và node capacity

Với autoscaling:

- HPA condition không báo §ScalingActive=False§ hoặc §AbleToScale=False§ kéo dài ngoài dự kiến.
- Metrics hợp lệ và mới.
- §desiredReplicas§ thay đổi theo tải và nằm trong min/max đã cấu hình.
- Số replica thực tế hội tụ trong thời hạn phù hợp.
- Ứng dụng vẫn đạt SLI khi số replica tăng/giảm.

§ScalingLimited=True§ có thể cho biết HPA đang bị giới hạn bởi min/max replicas hoặc policy scale; đây không nhất thiết là lỗi nếu giới hạn đó đúng với thiết kế. Tiêu chí cần so sánh desired replicas, giới hạn cấu hình và tải thực tế.

Với PodDisruptionBudget, xác minh §disruptionsAllowed§ và hành vi eviction trong bài kiểm thử được kiểm soát. PDB không ngăn mọi dạng gián đoạn, chẳng hạn node crash hoặc process chết; nó chủ yếu ảnh hưởng voluntary disruption qua eviction API.

Không chỉ kiểm tra HPA tăng replica. Nếu cluster thiếu node capacity, Pod mới có thể Pending. Cần quan sát cả scheduler, autoscaler/provisioner và node pool.

## 4. Xác minh hành vi dịch vụ từ góc nhìn client

Sau khi kiểm tra trạng thái nền tảng, gửi request qua đường truy cập thật mà người dùng hoặc workload phụ thuộc sử dụng.

### Contract của API

Một smoke test API nên xác minh:

- DNS hoặc endpoint được resolve.
- Kết nối TLS và xác thực hoạt động.
- HTTP status nằm trong tập mong đợi.
- Response schema, field bắt buộc và kiểu dữ liệu đúng.
- Business invariant được giữ.
- Side effect xảy ra đúng một lần theo semantics của operation.
- Thời gian phản hồi nằm trong ngưỡng kiểm thử.

HTTP 200 không đủ nếu response sai nội dung hoặc dữ liệu chưa được ghi. Với thao tác ghi, hãy kiểm tra trạng thái qua API đọc hoặc database test fixture sau khi request hoàn tất.

### Health, readiness và business behavior

Ba khái niệm cần tách biệt:

- **Startup probe:** cho ứng dụng đủ thời gian khởi động trước khi các probe khác bắt đầu có hiệu lực.
- **Liveness probe:** kiểm tra process có cần được restart hay không.
- **Readiness probe:** kiểm tra instance có nên nhận traffic hay không.

Probe nên phản ánh khả năng phục vụ ở mức phù hợp. Nếu readiness phụ thuộc vào một dependency có thể chập chờn, mọi Pod có thể bị loại khỏi Service cùng lúc. Nếu liveness kiểm tra dependency ngoài, sự cố dependency có thể gây restart storm.

Health endpoint cũng không thay thế business test. Một endpoint /health/ready trả 200 không chứng minh luồng tạo đơn hàng, xác thực, thanh toán hoặc truy cập dữ liệu hoạt động đúng.

### Service discovery và routing

Kiểm tra từ namespace client:

1. DNS resolve §orders-api.shop.svc.cluster.local§.
2. TCP connection tới port của Service thành công.
3. Request qua Service trả đúng response.
4. Traffic chỉ tới backend được phép.
5. Khi Pod bị thay thế, client vẫn tìm được endpoint mới theo contract.

Nếu sử dụng Ingress hoặc Gateway API, kiểm tra cả host/path/TLS/routing rule ở edge và request nội bộ. Một phép thử gọi trực tiếp Pod IP có thể bỏ qua lỗi Service, DNS, ingress hoặc policy.

## 5. Kiểm tra các lớp phụ thuộc của workload

Một bài kiểm thử orchestration cần đi qua các lớp mà workload thực sự sử dụng.

| Lớp | Trạng thái nền tảng cần quan sát | Hành vi dịch vụ cần xác minh |
|---|---|---|
| Scheduling | Pod được gán node; condition Scheduled | Workload chạy trên node pool/zone phù hợp và có capacity |
| Resources | Requests/limits, quota, node allocatable | Không OOM/CPU throttling vượt ngưỡng làm hỏng SLO |
| Networking | Service, EndpointSlice, NetworkPolicy | DNS, routing, ingress/egress và kết nối dependency đúng |
| Storage | PVC Bound, volume attach/mount | Dữ liệu commit tồn tại và có thể đọc sau thay Pod |
| Identity | ServiceAccount, RoleBinding, token projection | Request được cho phép/từ chối đúng theo quyền |
| Configuration | ConfigMap/Secret được mount hoặc inject | Ứng dụng dùng đúng config/version; không lộ secret |
| Lifecycle | Probe, termination grace, rollout condition | Request đang xử lý được drain hoặc retry theo contract |
| Scaling | HPA, node autoscaler và replica | Capacity thay đổi nhưng service vẫn đáp ứng SLI |

### Scheduling và capacity

Tiêu chí scheduling có thể kiểm tra:

- Pod được schedule trong thời hạn.
- Node có label, taint/toleration và zone đúng.
- Anti-affinity hoặc topology spread constraint được tuân thủ ở mức yêu cầu.
- Không có §FailedScheduling§ kéo dài.
- Resource requests phù hợp với node allocatable và quota.

Không kiểm tra chỉ bằng việc Pod có §nodeName§. Pod có thể được schedule vào node sai failure domain hoặc node có cấu hình không phù hợp.

### Network và policy

Kiểm tra cả luồng được phép và luồng phải bị chặn:

- Orders API được phép kết nối database.
- Orders API không được kết nối service admin ngoài phạm vi.
- Namespace client được phép gọi API qua Service.
- Traffic từ nguồn không được phép bị từ chối.

Test deny path rất quan trọng: NetworkPolicy tồn tại nhưng không có nghĩa policy đang được CNI thực thi đúng. Dùng Pod test trong namespace và flow log để xác nhận hành vi.

### Identity và authorization

Kiểm tra:

- Workload dùng ServiceAccount đúng.
- Request với identity hợp lệ được chấp nhận.
- Identity không có quyền bị từ chối (401/403 theo contract).
- Pod không cần Kubernetes API không có token mount.
- Không thể đọc Secret hoặc sửa resource ngoài phạm vi.

Một test RBAC §kubectl auth can-i§ kiểm tra authorization của Kubernetes API; nó không thay thế kiểm thử authorization trong ứng dụng hoặc cloud IAM.

## 6. Viết tiêu chí theo từng tình huống triển khai

Các tình huống dưới đây minh họa cách kết hợp assertion nền tảng và assertion dịch vụ.

### Rolling update

**Given:** Deployment đang chạy phiên bản v1 với ba replica Ready.

**When:** cập nhật Pod template sang v2.

**Then, platform:**

- Deployment controller quan sát generation mới.
- Ba replica mới được updated và Available trong thời hạn.
- Không vượt §maxUnavailable§ theo cấu hình rollout.
- EndpointSlice chỉ công bố endpoint đủ điều kiện phục vụ.
- ReplicaSet cũ giảm về 0 sau khi rollout hoàn tất, nếu không có chủ đích giữ lại.

**Then, service:**

- §/version§ trả release ID v2 sau khi rollout hoàn tất.
- Request nghiệp vụ mẫu vẫn trả response contract hợp lệ trong quá trình rollout.
- Error rate và latency không vượt ngưỡng đã định.
- Không có request mới được gửi tới instance đã bị loại khỏi readiness.

### Self-healing sau khi Pod lỗi

**Given:** Deployment có đủ replica Ready và test traffic đang chạy.

**When:** xóa một Pod trong namespace test.

**Then, platform:**

- ReplicaSet tạo Pod thay thế.
- Pod mới được schedule và Ready trong thời hạn.
- Số replica Available trở lại desired replicas.

**Then, service:**

- Request tiếp tục thành công qua các replica còn lại.
- Không tạo side effect trùng do client retry ngoài ý muốn.
- Latency/error rate không vượt ngưỡng trong cửa sổ phục hồi.

### Persistent storage

**Given:** workload ghi một record test vào PVC.

**When:** Pod bị thay thế và workload mount lại volume theo thiết kế.

**Then, platform:**

- PVC vẫn Bound.
- Pod mới mount được volume.
- Workload không bị Pending do attach/mount error.

**Then, service:**

- Record đã commit được đọc lại với cùng ID và nội dung.
- Không mất hoặc nhân đôi record.
- Quy trình recovery không làm hỏng dữ liệu đang có.

### Autoscaling

**Given:** HPA có min/max replicas và metrics pipeline hoạt động.

**When:** tạo tải ổn định trên ngưỡng scale-up trong khoảng thời gian quy định.

**Then, platform:**

- HPA có metrics hợp lệ và tính toán desired replicas lớn hơn hiện tại.
- Deployment tạo thêm Pod.
- Scheduler đặt được Pod mới hoặc node autoscaler bổ sung capacity trong deadline.

**Then, service:**

- Throughput tăng theo tải.
- Latency và error rate giữ trong SLO.
- Khi giảm tải, replica hội tụ về mức phù hợp và không gây gián đoạn request.

### Dependency bị lỗi

**Given:** service có retry/backoff hoặc circuit breaker.

**When:** dependency test trả timeout hoặc 503 có kiểm soát.

**Then, platform:**

- Pod không restart hàng loạt chỉ vì dependency tạm thời lỗi.
- Readiness/liveness phản ánh đúng chính sách.
- Retry không tạo số lượng connection vượt giới hạn.

**Then, service:**

- Trả lỗi hoặc fallback đúng contract.
- Không ghi nhận side effect không xác định nhiều lần.
- Sau khi dependency phục hồi, request mới thành công trở lại.

## 7. Chọn loại kiểm thử phù hợp

Không phải mọi tiêu chí đều cần kiểm tra end-to-end. Chọn lớp test có thể chứng minh điều cần thiết với thời gian và độ ổn định hợp lý.

| Loại test | Phạm vi | Ví dụ |
|---|---|---|
| Static validation | Manifest, schema, policy | Kiểm tra YAML, resource, probe, RBAC, NetworkPolicy |
| Unit test | Logic ứng dụng | Validation, retry policy, state transition |
| Component test | Một service cùng dependency giả lập | API + database test instance |
| Contract test | Producer/consumer hoặc client/server | JSON schema, status code, event compatibility |
| Integration test | Nhiều thành phần thật trong môi trường test | API, database, queue, Service discovery |
| Smoke test | Luồng tối thiểu sau deploy | Health, version, một request nghiệp vụ |
| End-to-end test | Luồng người dùng xuyên hệ thống | Tạo đơn, thanh toán giả lập, đọc trạng thái |
| Resilience test | Hành vi khi lỗi | Pod kill, dependency timeout, node drain |
| Performance test | Tải và giới hạn | Throughput, p95/p99 latency, saturation |
| Conformance/platform test | Hành vi cluster theo contract | Storage, CNI, admission, scheduler behavior |

Static validation phát hiện lỗi sớm và rẻ, nhưng không chứng minh cluster thực thi policy đúng. End-to-end test bao phủ nhiều thành phần nhưng dễ flaky và khó xác định nguyên nhân. Kết hợp nhiều lớp để có bằng chứng cân bằng.

## 8. Ví dụ smoke test chạy bên trong cluster

Sau khi deploy §orders-api§, có thể chạy một Job ngắn để kiểm tra đường truy cập qua Kubernetes Service thay vì gọi Pod IP.

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-api-smoke
  namespace: shop
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 90
  ttlSecondsAfterFinished: 600
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: smoke
          image: curlimages/curl:8.12.1
          command:
            - /bin/sh
            - -ec
            - |
              health="$(curl -fsS --max-time 5 http://orders-api.shop.svc.cluster.local:8080/health/ready)"
              printf '%s' "$health" | grep -q '"status":"ok"'
              version="$(curl -fsS --max-time 5 http://orders-api.shop.svc.cluster.local:8080/version)"
              printf '%s' "$version" | grep -q '"version":"2.4.1"'
~~~

Trong production, pin image test theo digest và dùng image đã được phê duyệt. Ví dụ này giả định service trả JSON có field status và version; điều chỉnh theo API contract thực tế. Nếu smoke test cần xác thực, dùng identity/credential test được cấp riêng và không ghi credential ra log.

Chờ Job:

~~~bash
kubectl apply -f orders-api-smoke.yaml
kubectl wait --for=condition=complete job/orders-api-smoke -n shop --timeout=100s
kubectl logs job/orders-api-smoke -n shop
~~~

Job Complete chỉ cho biết tiến trình test thoát thành công. Nội dung test phải thực hiện assertion rõ ràng; nếu command chỉ gọi endpoint mà không kiểm tra response, test có thể pass dù body sai.

## 9. Ví dụ kiểm tra trạng thái rollout và endpoint

Một pipeline có thể thực hiện tuần tự:

~~~bash
# 1. Xác nhận rollout
kubectl rollout status deployment/orders-api -n shop --timeout=180s

# 2. Quan sát replica và condition
kubectl get deployment orders-api -n shop -o wide
kubectl get pods -n shop -l app=orders-api -o wide

# 3. Kiểm tra Service và EndpointSlice
kubectl get service orders-api -n shop
kubectl get endpointslices -n shop -l kubernetes.io/service-name=orders-api

# 4. Chạy smoke test qua Service DNS
kubectl apply -f orders-api-smoke.yaml
kubectl wait --for=condition=complete job/orders-api-smoke -n shop --timeout=100s

# 5. Thu thập log khi test thất bại
kubectl logs job/orders-api-smoke -n shop
kubectl describe job orders-api-smoke -n shop
~~~

Pipeline nên dừng nếu bước trước thất bại và giữ lại bằng chứng. Không tiếp tục promote image chỉ vì lệnh apply trả về thành công; apply chỉ xác nhận API server chấp nhận object, không chứng minh rollout hoặc behavior đã đạt.

## 10. Kiểm tra thời hạn và tính hội tụ

Kubernetes là hệ thống điều khiển liên tục. Trạng thái mong muốn và trạng thái thực tế có thể khác nhau trong lúc controller reconcile. Vì vậy, tiêu chí cần xác định deadline và điều kiện hội tụ.

Ví dụ:

| Điều kiện | Deadline mẫu | Cách xác minh |
|---|---:|---|
| Pod được schedule | 60 giây | PodScheduled và nodeName |
| Pod Ready | 120 giây | Ready condition |
| Deployment rollout | 180 giây | rollout status và updated/available replicas |
| PVC Bound | 120 giây | PVC phase và event |
| Job complete | 300 giây | Job Complete condition |
| HPA scale-up | 180 giây | desired/actual replicas và metrics |
| API smoke test | 30 giây | response contract và status |

Các thời hạn trên chỉ là ví dụ. Chọn deadline theo startup time, image size, storage provisioning, cluster scale và SLO thực tế. Timeout quá ngắn gây false failure; timeout quá dài làm chậm phát hiện sự cố.

### Poll điều kiện, không sleep cố định

Tránh script kiểu §sleep 60§ rồi giả định workload đã sẵn sàng. Dùng §kubectl wait§, §rollout status§ hoặc polling một predicate cụ thể. Khi polling bằng script, dùng deadline tổng, interval hợp lý và in trạng thái gần nhất khi hết hạn.

### Tránh assertion phụ thuộc thời điểm tức thời

Không kiểm tra trạng thái ngay sau §kubectl apply§ rồi kết luận thất bại nếu Pod chưa kịp tạo. Cũng không đợi vô hạn. Chờ có điều kiện và deadline giúp phân biệt trạng thái đang hội tụ với lỗi không thể tự phục hồi.

## 11. Kiểm tra lỗi và khả năng phục hồi

Một hệ thống điều phối cần được kiểm tra khi có lỗi, không chỉ ở đường đi thành công.

### Các lỗi có thể mô phỏng trong môi trường test

- Container thoát với exit code khác 0.
- Readiness probe thất bại trong thời gian ngắn.
- Pod bị xóa trong khi có request.
- Node được cordon/drain theo kế hoạch.
- Dependency trả timeout, 429 hoặc 503.
- DNS hoặc network path bị gián đoạn có kiểm soát.
- PVC attach/mount chậm hoặc lỗi trong storage test environment.
- Secret/configuration thiếu hoặc sai version.
- HPA không có metrics hoặc metrics bị trễ.
- Job vượt deadline hoặc xử lý message poison.

### Tiêu chí cho resilience test

Mỗi bài test nên xác định:

- Fault injection nào được phép và trong phạm vi nào.
- Tài nguyên hoặc traffic nào có thể bị ảnh hưởng.
- SLI nào phải giữ trong thời gian lỗi.
- Hệ thống có tự phục hồi trong deadline không.
- Có tạo side effect trùng hoặc mất dữ liệu không.
- Bằng chứng nào xác nhận fault đã được tạo và đã được gỡ.

Không chạy fault injection trên production nếu chưa có quy trình phê duyệt, blast radius giới hạn, điều kiện dừng và kế hoạch khôi phục.

### Pod disruption và PDB

Test voluntary disruption có thể dùng eviction API trong namespace test để xác minh PDB. Cần phân biệt:

- PDB bảo vệ số Pod sẵn sàng trước một số voluntary disruption.
- PDB không bảo đảm chống node crash, kernel failure hoặc mọi tình huống mất node.
- Deployment rollout và PDB có semantics riêng; không nên giả định PDB chặn mọi cách controller thay Pod.

## 12. Kiểm tra dữ liệu và side effect

Khi test một thao tác ghi, phải kiểm tra kết quả sau khi commit và trong điều kiện retry hoặc Pod replacement.

Ví dụ tạo một đơn hàng test:

1. Gửi request với idempotency key duy nhất của test case.
2. Xác nhận response có order ID.
3. Đọc order qua API hoặc test database view.
4. Xác nhận trạng thái và tổng tiền theo fixture.
5. Gửi lại request cùng idempotency key.
6. Xác nhận chỉ có một order logic và response tuân theo contract replay.
7. Xóa dữ liệu test bằng API/fixture cleanup sau khi test kết thúc.

Không dựa vào log “success” làm bằng chứng duy nhất cho side effect. Log có thể được ghi trước commit hoặc bị ghi trùng. Hãy xác minh qua nguồn dữ liệu có thẩm quyền.

### Persistence sau khi Pod bị thay thế

Với workload stateful:

- Ghi dữ liệu test đã commit.
- Ghi lại identifier và checksum.
- Thay Pod hoặc reschedule theo bài test.
- Đợi PVC mount và application readiness.
- Đọc lại dữ liệu qua service/API.
- So sánh checksum hoặc invariant.

Không xóa PVC trong bài kiểm thử Pod replacement nếu mục tiêu là xác minh dữ liệu tồn tại. PVC deletion là một bài test khác, cần fixture và storage environment riêng.

## 13. Kiểm tra resource và hiệu năng dịch vụ

Pod Running không chứng minh workload có đủ CPU, memory hoặc I/O để đáp ứng tải.

### Platform signals

- CPU/memory usage so với requests/limits.
- CPU throttling.
- OOMKilled và container restart.
- Node pressure: MemoryPressure, DiskPressure, PIDPressure.
- Pod Pending và FailedScheduling.
- PVC latency, attach/mount error hoặc storage saturation.
- HPA metrics và node autoscaler events.

### Service signals

- Request rate và throughput.
- Error rate theo status class và loại lỗi.
- Latency p50, p95, p99.
- Queue depth và oldest message age.
- Saturation ở connection pool, thread pool hoặc worker concurrency.
- Business success rate, ví dụ tỷ lệ tạo đơn thành công.

Đặt tiêu chí dựa trên SLI/SLO hoặc workload profile. Ví dụ, trong tải kiểm thử 100 request/giây trong 10 phút, p95 latency dưới 300 ms và tỷ lệ lỗi dưới 0,5%. Đây chỉ là ví dụ; ngưỡng cần xuất phát từ yêu cầu dịch vụ.

### Tránh dùng một metric đơn lẻ

CPU thấp không chứng minh ứng dụng khỏe; process có thể đang chờ database hoặc bị deadlock. CPU cao không luôn là lỗi nếu throughput và latency vẫn nằm trong mục tiêu. Cần ghép resource signals với service behavior và dependency metrics.

## 14. Thiết kế test tự động và môi trường kiểm thử

Một bộ test đáng tin cậy cần chạy được lặp lại với dữ liệu và môi trường xác định.

### Tạo môi trường phù hợp

- Dùng namespace riêng hoặc ephemeral cluster cho integration/resilience test.
- Pin image theo digest và lưu release metadata.
- Tạo test fixture riêng, tránh dùng dữ liệu khách hàng thật.
- Tạo dependency thật hoặc giả lập có contract rõ.
- Kiểm tra CNI, CSI, DNS, metrics server và admission policy cần thiết.
- Đặt quota/limit để test không ảnh hưởng workload khác.
- Dọn Job, Pod, Service và dữ liệu test sau khi hoàn tất.

### Chia pipeline thành các gate

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Static manifest and policy checks"]
    B --> C["Unit and contract tests"]
    C --> D["Build and publish immutable image"]
    D --> E["Deploy to test cluster"]
    E --> F["Platform state assertions"]
    F --> G["Service smoke and integration tests"]
    G --> H["Selected resilience / performance tests"]
    H --> I{"All required gates pass?"}
    I -->|"Yes"| J["Promote same image digest"]
    I -->|"No"| K["Stop promotion and retain evidence"]
~~~

Không phải mọi commit đều cần chạy performance hoặc fault injection sâu. Có thể chạy smoke/contract thường xuyên và chạy resilience/performance theo lịch hoặc trước release lớn, miễn là gate bắt buộc cho từng loại thay đổi được xác định rõ.

### Tính lặp lại và cô lập

- Test không phụ thuộc thứ tự chạy.
- Dữ liệu test có namespace/ID riêng.
- Retry test không tạo side effect trùng.
- Cleanup chạy kể cả khi test thất bại.
- Test timeout có thông tin chẩn đoán.
- Không dùng shared account hoặc secret production.
- Không dựa vào tên Pod ngẫu nhiên hoặc IP cố định.

## 15. Thu thập bằng chứng khi test thất bại

Khi một assertion không đạt, lưu đủ dữ liệu để phân biệt lỗi ứng dụng, scheduler, network, storage hoặc dependency.

### Bằng chứng nền tảng

- Manifest đã apply và generation.
- Deployment/StatefulSet/DaemonSet/Job conditions.
- Pod status, events, node assignment và restart count.
- Service, EndpointSlice, NetworkPolicy.
- PVC/PV, StorageClass và volume events.
- HPA/PDB status và metrics.
- Node conditions và resource capacity.

### Bằng chứng dịch vụ

- Request/response đã loại bỏ dữ liệu nhạy cảm.
- Trace ID và correlation ID.
- Error code, latency và dependency status.
- Business record ID hoặc kết quả đọc lại.
- Queue depth, retry count và DLQ metadata nếu có.

Không đưa Secret, authorization header, raw request body hoặc dump environment vào artifact của test. Diagnostic bundle phải tuân theo chính sách bảo vệ dữ liệu telemetry của module.

### Phân loại lỗi theo lớp

| Triệu chứng | Lớp cần kiểm tra trước |
|---|---|
| Pod Pending | Scheduler, requests, quota, taint, affinity, node capacity |
| ImagePullBackOff | Registry, image reference, pull secret, network |
| Pod Ready nhưng Service không truy cập được | Selector, EndpointSlice, port, DNS, NetworkPolicy |
| API trả 5xx | Application logs/trace, config, dependency |
| PVC Pending hoặc mount lỗi | StorageClass, CSI controller/node, topology, attach limit |
| HPA không scale | Metrics API, target metric, HPA condition, resource requests |
| Request mất khi rollout | Readiness, termination grace, endpoint removal, client retry |
| Job Complete nhưng kết quả thiếu | Logic job, input partition, checkpoint, transaction và output store |

## 16. Những nhầm lẫn thường gặp

**“Pod Running nghĩa là dịch vụ hoạt động.”** Running chỉ cho biết container đang chạy; readiness, endpoint và business behavior vẫn có thể lỗi.

**“Deployment Available là đủ để phát hành.”** Deployment status không xác minh response contract, dữ liệu hoặc dependency. Cần smoke/integration test qua Service.

**“Apply manifest thành công nghĩa là rollout thành công.”** API server chấp nhận object không có nghĩa controller đã hội tụ hoặc Pod đã Ready.

**“HTTP 200 chứng minh chức năng đúng.”** Response có thể sai schema hoặc sai dữ liệu. Kiểm tra body, side effect và invariant.

**“Readiness probe là end-to-end health check.”** Readiness thường kiểm tra khả năng phục vụ của một instance; nó không chứng minh mọi luồng nghiệp vụ hoặc dependency đều đúng.

**“PDB ngăn mọi Pod disruption.”** PDB chủ yếu điều khiển voluntary eviction; node failure hoặc process crash vẫn có thể làm Pod mất.

**“HPA tăng replica nghĩa là có thêm capacity.”** Pod mới có thể Pending nếu node pool, quota, IP hoặc storage attach không đủ.

**“Job Complete nghĩa là dữ liệu đã đúng.”** Job chỉ báo tiến trình hoàn tất theo exit status/controller; phải kiểm tra output và business invariant.

**“Chỉ cần test happy path.”** Self-healing, retry, graceful shutdown, network deny path và persistence cần được kiểm tra trong điều kiện lỗi có kiểm soát.

## 17. Checklist đặt tiêu chí xác minh

| Nhóm | Câu hỏi cần trả lời |
|---|---|
| Scope | Workload, namespace, phiên bản và dependency nào bị ảnh hưởng? |
| Preconditions | Cluster có CNI, CSI, DNS, metrics, quota và capacity phù hợp không? |
| Platform state | Object generation, condition, replica, endpoint, PVC, Job hoặc HPA nào phải đạt? |
| Service behavior | Request, response, dữ liệu và side effect nào chứng minh chức năng đúng? |
| Security | Identity hợp lệ được phép; identity không hợp lệ bị từ chối đúng không? |
| Resilience | Điều gì xảy ra khi Pod, node hoặc dependency lỗi? |
| Deadline | Mỗi điều kiện phải đạt trong bao lâu? |
| SLI/SLO | Latency, error rate, throughput và business success threshold là gì? |
| Evidence | Khi thất bại cần giữ manifest, events, logs, trace và output nào? |
| Cleanup | Test data và tài nguyên tạm được dọn như thế nào? |
| Promotion | Gate nào bắt buộc pass trước khi promote cùng image digest? |

## 18. Tự kiểm tra

1. Phân biệt platform state và service behavior bằng ví dụ một Deployment Available nhưng API trả lỗi.
2. Vì sao cần xác minh §observedGeneration§ hoặc trạng thái rollout thay vì chỉ kiểm tra §kubectl apply§ thành công?
3. Một Service có object hợp lệ nhưng không có endpoint. Những thành phần nào cần kiểm tra?
4. Vì sao readiness probe không thay thế business smoke test?
5. Khi kiểm tra storage persistence, cần xác minh điều gì sau khi Pod bị thay thế?
6. HPA tăng desired replicas nhưng Pod Pending. Tiêu chí platform và service nào cần kiểm tra?
7. Vì sao PDB không bảo đảm ứng dụng không bị gián đoạn khi node crash?
8. Thiết kế một test xác minh NetworkPolicy cho phép kết nối database nhưng chặn kết nối admin.
9. Khi Job Complete nhưng dữ liệu output thiếu, cần kiểm tra bằng chứng nào?
10. Một gate phát hành nên lưu những bằng chứng nào khi test thất bại?

Tiêu chí xác minh tốt kết nối trạng thái mong muốn của nền tảng với kết quả dịch vụ mà client thực sự quan sát được. Bằng cách xác định precondition, action, platform assertion, behavior assertion, deadline và evidence cho từng thay đổi, đội vận hành có thể kiểm tra rollout, scheduling, networking, storage, identity, scaling và self-healing bằng những điều kiện rõ ràng, có thể lặp lại và tự động hóa.
