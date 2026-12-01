# Thiết kế phòng thực hành và giới hạn tác động của việc gây lỗi

Trong **DEVOPS_ALERTING_STRATEGY**, đội vận hành cần kiểm thử alert rule, grouping, inhibition, routing, runbook và quy trình on-call trong điều kiện có lỗi. Một phòng thực hành (practice lab) cho phép tạo các tình huống như pod restart, dependency timeout, packet loss hoặc queue backlog để kiểm tra hệ thống phản ứng ra sao. Tuy nhiên, việc gây lỗi chỉ có giá trị khi phạm vi được cô lập, tác động được giới hạn và có cách dừng/khôi phục đã chuẩn bị trước.

Một lab an toàn không phải là nơi “có thể phá bất cứ thứ gì”. Đó là môi trường có mục tiêu rõ ràng, tài nguyên và danh tính tách biệt, đối tượng thử nghiệm được chọn chính xác, fault injection có giới hạn, telemetry độc lập và người chịu trách nhiệm có quyền dừng ngay. Thiết kế lab cần bảo vệ cả người dùng, dữ liệu, hạ tầng dùng chung lẫn những đội không tham gia bài tập.

## 1. Mục tiêu của practice lab

Một bài lab nên bắt đầu từ năng lực cần kiểm chứng, không bắt đầu từ công cụ chaos hoặc lệnh gây lỗi. Ví dụ mục tiêu:

- Xác nhận alert `ServiceHighErrorRate` firing đúng khi error ratio vượt ngưỡng.
- Xác nhận một dependency timeout làm tăng retry nhưng retry budget ngăn được retry storm.
- Kiểm tra Alertmanager grouping và inhibition không che mất page phản ánh user impact.
- Kiểm tra notification tới đúng receiver thử nghiệm, có ACK và escalation giả lập.
- Xác nhận runbook chỉ dẫn người trực phát hiện đúng failure domain.
- Kiểm tra service SLI phục hồi sau khi fault được gỡ bỏ.

Mục tiêu cần có tiêu chí đạt/không đạt đo được. Ví dụ: “Trong bài thử latency trên một pod của namespace lab, service alert phải firing trong vòng 3 phút; chỉ receiver sandbox nhận notification; sau khi gỡ fault, SLI trở về baseline và alert resolved theo chính sách.”

Không dùng mục tiêu mơ hồ như “kiểm tra hệ thống có chịu lỗi không”. Hãy ghi rõ thành phần, hành vi dự kiến, tín hiệu quan sát, giới hạn tác động và bằng chứng cần lưu.

## 2. Phân loại môi trường lab

Chọn mức cô lập theo loại lỗi muốn tạo. Namespace riêng có thể đủ cho thử nghiệm ở cấp pod/application, nhưng không đủ để bảo vệ khỏi mọi lỗi node, network plugin hoặc control plane.

| Cấp lab | Cách cô lập | Bài thử phù hợp | Giới hạn cần hiểu |
|---|---|---|---|
| Local/dev container | Máy cá nhân hoặc container runtime riêng | Unit test, rule expression, mock dependency, retry logic | Không đại diện đầy đủ cho scheduler/network production |
| Ephemeral Kubernetes cluster | Cluster dùng một lần, tạo riêng cho bài lab | Pod eviction, node drain, HPA, DNS/CNI trong phạm vi cluster | Vẫn cần giới hạn cloud account/quota và network egress |
| Dedicated sandbox account/project | Tài khoản cloud và network tách biệt | Quota, IAM, managed database, load balancer và cloud alerting | Phải ngăn peering, credential hoặc tài nguyên dùng chung với production |
| Isolated staging | Môi trường tiền production có dữ liệu giả lập và capacity được dành riêng | End-to-end alert pipeline, deployment, synthetic traffic | Staging có thể dùng chung control plane, DNS, identity hoặc provider với production |
| Production canary/controlled experiment | Một workload/tenant/cell được phê duyệt và giới hạn chặt | Chỉ kiểm chứng một giả thuyết không thể tái tạo ở môi trường khác | Rủi ro cao; cần change approval, owner, abort authority và user-impact guardrails |

Ưu tiên local, ephemeral cluster hoặc sandbox độc lập. Không đưa fault injection trực tiếp vào production chỉ vì staging “không giống production”. Nếu cần production canary, đó là một hoạt động thay đổi có kiểm soát với phê duyệt riêng, phạm vi nhỏ và kế hoạch dừng/rollback rõ ràng.

## 3. Thiết kế ranh giới cô lập

Một lab cần nhiều lớp ranh giới. Chỉ đặt tên namespace là `lab` không bảo đảm cách ly hoàn toàn.

### Cluster và tài khoản

- Dùng cluster, cloud account/project hoặc subscription riêng cho bài thử có thể ảnh hưởng node, control plane, network hoặc managed service.
- Không dùng kubeconfig production, production service account hay cloud credential có quyền ghi vào môi trường thật.
- Không dùng chung state store, database, queue, secret, KMS key hoặc object storage chứa dữ liệu production.
- Kiểm tra VPC/VNet peering, VPN, private endpoint và route trước khi chạy network fault.
- Giới hạn quota ở cấp tài khoản/project để một bài test không tiêu thụ ngân sách hoặc quota dùng chung.

### Namespace và workload

Với bài thử ở cấp pod/application trong cluster lab:

- Dùng namespace riêng, ví dụ `alerting-practice-lab`.
- Gắn nhãn nhận diện như `environment=lab`, `lab_id=alerting-001`, `owner=platform-training`.
- Chỉ chọn workload có label allowlist và đã được xác nhận trước khi inject.
- Dùng service account riêng với quyền tối thiểu; không cấp `cluster-admin` cho công cụ lab nếu không cần.
- Đặt ResourceQuota, LimitRange và giới hạn số replica để bảo vệ node pool.
- Dùng PodDisruptionBudget khi phù hợp để giữ mức availability tối thiểu; lưu ý thao tác xóa pod trực tiếp có thể không tuân theo PDB.

### Network và dependency

- Mặc định chặn egress không cần thiết; chỉ mở tới mock service, DNS lab và telemetry endpoint được chỉ định.
- Dùng mock/stub cho payment, identity, email/SMS, webhook và SaaS bên ngoài.
- Không gửi traffic thử nghiệm tới endpoint production hoặc provider bên thứ ba nếu chưa có phê duyệt và quota dành riêng.
- Không gây lỗi DNS, KMS, identity hoặc network backbone dùng chung giữa staging và production.
- Đặt rate limit và giới hạn concurrency cho traffic generator.

### Dữ liệu và bí mật

- Dùng dữ liệu tổng hợp hoặc đã ẩn danh; không sao chép dữ liệu khách hàng vào lab nếu không có quy trình được phê duyệt.
- Dùng secret riêng, có thời hạn và scope chỉ trong lab.
- Không ghi token, credential hoặc payload nhạy cảm vào log, dashboard, trace hay notification.
- Xóa dữ liệu thử nghiệm theo retention policy sau khi hoàn tất và xác minh không còn bản sao ngoài dự kiến.

## 4. Đặt giới hạn blast radius trước khi gây lỗi

Blast radius là phạm vi tối đa có thể bị ảnh hưởng bởi một thí nghiệm. Giới hạn phải được xác định trước khi chạy, không đợi đến khi có dấu hiệu sự cố.

Các chiều giới hạn thường cần ghi:

| Chiều giới hạn | Ví dụ giới hạn | Cách xác minh |
|---|---|---|
| Workload | Một deployment có label `lab_id=alerting-001` | Kiểm tra selector và danh sách pod thực tế |
| Replica | Tối đa một pod bị tác động tại một thời điểm | Xem target count trước và trong thử nghiệm |
| Namespace | Chỉ `alerting-practice-lab` | Xác nhận namespace và cluster context |
| Region/zone | Một region/zone sandbox | Kiểm tra node labels và cloud resource location |
| Traffic | Tối đa 20 request/giây từ generator | Giới hạn ở generator và gateway lab |
| Duration | Tối đa 60 giây cho một fault | Dùng TTL/auto-expiry trong công cụ inject |
| Concurrency | Một fault đang chạy | Khóa thí nghiệm hoặc run coordinator |
| Resource | CPU/memory/queue có quota | ResourceQuota, LimitRange và metric saturation |
| Network | Chỉ giữa hai workload lab | Network policy và flow logs |
| Notification | Receiver sandbox, không page production | Kiểm tra route, contact point và test address |

Các con số trên là ví dụ, cần điều chỉnh theo capacity và mục tiêu bài lab. Ghi cả giới hạn bình thường lẫn giới hạn dừng khẩn cấp. Nếu không chứng minh được fault chỉ chạm đối tượng allowlist, không bắt đầu thử nghiệm.

## 5. Quy tắc an toàn bắt buộc

Trước mỗi bài thử, cần xác nhận các điều kiện sau:

1. **Owner:** có người chịu trách nhiệm cho lab và một người có quyền dừng bài thử.
2. **Scope:** cluster, namespace, workload, region và dependency mục tiêu đã được xác định.
3. **Isolation:** không có đường truy cập ngoài ý muốn tới production hoặc dữ liệu thật.
4. **Permissions:** công cụ fault injection chỉ có quyền cần thiết trong scope lab.
5. **Time limit:** fault có thời hạn tự hết và có cách gỡ thủ công.
6. **Observability:** có dashboard/metrics độc lập để nhận biết tác động và tình trạng phục hồi.
7. **Notification:** mọi page được chuyển tới receiver sandbox hoặc người tham gia bài tập.
8. **Abort criteria:** ngưỡng dừng được thống nhất trước và có thể thực hiện ngay.
9. **Recovery:** biết cách khôi phục workload, config, traffic và dữ liệu.
10. **Communication:** các đội liên quan biết thời gian, phạm vi và cách liên hệ người điều phối.

Không bắt đầu nếu thiếu owner, không có kill switch, không thể quan sát tác động hoặc không biết cách phục hồi.

## 6. Xây dựng guardrails ở Kubernetes

Ví dụ dưới đây minh họa giới hạn tài nguyên cho namespace lab. Cần điều chỉnh theo kích thước cluster và workload thực tế.

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: alerting-lab-quota
  namespace: alerting-practice-lab
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
    pods: "10"
    services: "5"
    persistentvolumeclaims: "2"
```

Giới hạn mặc định cho container có thể được đặt bằng LimitRange:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: alerting-lab-limits
  namespace: alerting-practice-lab
spec:
  limits:
  - type: Container
    defaultRequest:
      cpu: 100m
      memory: 128Mi
    default:
      cpu: 500m
      memory: 512Mi
```

Các ví dụ này chỉ giới hạn tài nguyên khai báo trong namespace; chúng không cô lập kernel, node, network plugin hoặc control plane. Với bài thử có khả năng ảnh hưởng node hoặc cluster-wide resource, dùng cluster sandbox riêng.

### NetworkPolicy mặc định chặn traffic

Một chính sách default-deny có thể tạo ranh giới ban đầu:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: alerting-practice-lab
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
```

Chính sách này có thể chặn cả DNS và telemetry nếu không bổ sung rule allow phù hợp. Cần kiểm thử với CNI đang dùng vì NetworkPolicy cần plugin hỗ trợ. Chỉ mở egress tới DNS lab, mock dependency và monitoring endpoint đã xác định; không thêm rule rộng `0.0.0.0/0` chỉ để bài test chạy được.

## 7. Quyền truy cập và công cụ fault injection

Fault injection tool có thể sở hữu quyền cao, đặc biệt khi thao tác node, network hoặc cluster. Thiết kế quyền theo nguyên tắc:

- Một service account riêng cho từng loại bài thử.
- Chỉ cấp quyền trên namespace lab nếu thử ở cấp workload.
- Không cấp quyền sửa namespace, CRD, admission policy hoặc cluster networking nếu không cần.
- Nếu công cụ cần cluster-scoped permission, triển khai nó trong cluster sandbox riêng.
- Không dùng credential của người dùng cá nhân làm credential chạy tự động dài hạn.
- Lưu audit log cho ai tạo, ai phê duyệt, target selector, thời điểm bắt đầu/kết thúc và kết quả.
- Thu hồi quyền tạm thời sau bài thử hoặc khi hết hạn.

Trước khi dùng Chaos Mesh, Litmus hoặc công cụ tương tự, kiểm tra phiên bản, quyền RBAC, selector semantics, TTL, behavior khi controller restart và cơ chế cleanup. Không giả định mọi công cụ có cùng cách xử lý PDB hoặc tự dọn tài nguyên.

## 8. Phân loại fault theo mức rủi ro

Chọn loại fault nhỏ nhất đủ kiểm chứng giả thuyết.

| Loại fault | Ví dụ thử nghiệm | Rủi ro chính | Phạm vi lab khuyến nghị |
|---|---|---|---|
| Application error | Mock API trả 5xx trong thời gian ngắn | Tạo lỗi giả ở service | Một mock endpoint hoặc một workload lab |
| Latency | Thêm 100-300 ms vào một dependency giả lập | Timeout và retry tăng | Một route giữa hai service lab |
| Packet loss | Drop tỷ lệ nhỏ packet trên network lab | Connection reset, retransmit, latency | Một cặp pod trong cluster riêng |
| Pod termination | Kết thúc một replica lab | Giảm capacity, reschedule | Một pod, có replica dự phòng và PDB phù hợp |
| CPU pressure | Tăng CPU có giới hạn | Node saturation, noisy neighbor | Container có CPU limit trong cluster riêng |
| Memory pressure | Tăng memory có trần | OOMKill, eviction | Một container lab với memory limit thấp |
| Queue delay | Tạm dừng consumer giả lập | Backlog và message age tăng | Queue riêng, dữ liệu giả và quota giới hạn |
| DNS failure | Trả NXDOMAIN/timeout từ DNS mock | Service discovery lỗi | DNS zone riêng của lab |
| Node failure | Drain hoặc mô phỏng node mất | Nhiều workload bị reschedule | Ephemeral cluster hoặc node pool sandbox |
| Control-plane failure | Mô phỏng API server/etcd suy giảm | Mất điều phối toàn cluster | Chỉ trên cluster dùng một lần, theo runbook riêng |

Không dùng một fault cấp cluster để kiểm thử alert cấp pod nếu một lỗi ở pod đã đủ chứng minh rule hoạt động. Không thử làm hỏng DNS, identity, KMS, etcd, storage backend hoặc network dùng chung trên cluster có workload ngoài lab.

## 9. Lập kế hoạch thí nghiệm trước khi chạy

Mỗi experiment cần một bản mô tả ngắn, có thể review và tái tạo:

| Trường | Nội dung cần ghi |
|---|---|
| Experiment ID | Mã duy nhất cho bài thử |
| Hypothesis | Điều gì được dự đoán khi tạo fault? |
| Objective | Năng lực hoặc alert behavior cần xác minh |
| Target | Cluster, namespace, workload, dependency và selector chính xác |
| Fault | Loại lỗi, cường độ, thời lượng và số target tối đa |
| Expected signals | Metric, alert state, notification và user SLI dự kiến |
| Guardrails | Giới hạn traffic, latency, error ratio, tài nguyên và blast radius |
| Abort criteria | Điều kiện dừng tự động hoặc dừng bởi người vận hành |
| Recovery | Cách gỡ fault và xác nhận trạng thái phục hồi |
| Owner/approver | Người chạy, người giám sát và người phê duyệt |
| Time window | Thời gian bắt đầu, kết thúc và thời gian dự phòng |
| Evidence | Dashboard, event, alert notification, log và kết quả |

Hypothesis nên có dạng có thể bác bỏ, ví dụ: “Khi một pod của `demo-api` trong namespace lab bị tăng latency 200 ms trong 60 giây, p95 service latency sẽ tăng, alert warning sẽ firing trong 3 phút, và không có notification nào tới receiver production.”

## 10. Xác định blast radius và ngưỡng dừng

Đặt ngưỡng dừng trước khi inject. Có thể gồm:

- Error ratio của service lab vượt giới hạn đã định.
- p95/p99 latency vượt ngưỡng tối đa trong một số cửa sổ liên tiếp.
- Số replica Ready giảm dưới mức tối thiểu.
- CPU, memory, disk hoặc connection pool tiến gần giới hạn bảo vệ.
- Queue age/backlog vượt mức có thể xử lý an toàn.
- Traffic vượt rate/concurrency limit.
- Fault xuất hiện trên target ngoài allowlist.
- Telemetry/monitoring mất khiến không còn khả năng đánh giá tác động.
- Có notification production hoặc người dùng thật bị ảnh hưởng.
- Hết thời lượng tối đa hoặc owner yêu cầu dừng.

Ngưỡng cần đủ nhạy để dừng trước khi lab gây hại. Nếu điều kiện dừng xảy ra, ưu tiên gỡ fault và khôi phục trước khi tiếp tục thu thập bằng chứng. Không kéo dài fault để “có thêm dữ liệu” sau khi guardrail đã bị chạm.

### Kill switch

Chuẩn bị ít nhất hai cách dừng:

1. **Automatic expiry:** fault tự hết sau TTL ngắn, ngay cả khi người chạy mất kết nối.
2. **Manual abort:** người điều phối có thể disable experiment hoặc gỡ fault ngay.

Với công cụ có controller, cần biết cách xử lý nếu controller ngừng hoạt động nhưng fault đã được áp dụng ở data plane. Có thể cần xóa resource experiment, khôi phục network rule hoặc restart workload theo runbook. Kiểm thử kill switch trước bài thử thật.

## 11. Preflight trước khi fault injection

Thực hiện các kiểm tra theo thứ tự:

1. Xác nhận kube context/cloud account là sandbox đã được phê duyệt.
2. Xác nhận namespace, cluster và region mục tiêu.
3. Liệt kê target bằng selector; kiểm tra từng target có đúng `lab_id`.
4. Kiểm tra không có pod/service production trong danh sách.
5. Kiểm tra ResourceQuota, LimitRange, NetworkPolicy và RBAC.
6. Kiểm tra PDB, replica count, readiness và capacity node.
7. Xác nhận traffic generator chỉ gọi mock endpoint.
8. Kiểm tra dashboard, scrape coverage, alert evaluator và receiver sandbox.
9. Kiểm tra TTL, manual abort và người trực giám sát.
10. Ghi baseline trước thử nghiệm và thông báo cho người tham gia.

Nếu bất kỳ bước nào không xác nhận được, dừng ở preflight. Không dùng “có vẻ đúng” làm bằng chứng cho cluster context hoặc target selector.

## 12. Ví dụ kiểm tra target Kubernetes an toàn

Trước khi áp dụng một fault lên workload, xác nhận context và namespace bằng các lệnh chỉ đọc:

```bash
kubectl config current-context
kubectl get namespace alerting-practice-lab --show-labels
kubectl get pods -n alerting-practice-lab -l lab_id=alerting-001 -o wide
kubectl get resourcequota,limitrange,networkpolicy -n alerting-practice-lab
kubectl get pdb,deployments -n alerting-practice-lab
```

Kiểm tra thủ công rằng context là cluster sandbox, namespace có nhãn lab đúng, pod được liệt kê là workload giả lập và policy đang có hiệu lực. Không chạy tiếp nếu lệnh đầu tiên trả về context production hoặc target list có workload không thuộc bài tập.

Không dùng selector rộng như `app!=something` hoặc chọn tất cả pod trong cluster. Dùng allowlist label cụ thể, ví dụ `lab_id=alerting-001,app=demo-api`, và giới hạn một target mỗi lần.

## 13. Trình tự tăng dần mức độ fault

Bắt đầu từ thử nghiệm ít rủi ro và chỉ tăng cường độ khi kết quả trước đã được xác minh:

1. **Dry run:** xác nhận selector, policy và kế hoạch; không tạo fault.
2. **Synthetic signal:** phát metric/log giả để kiểm thử rule và notification mà không làm hỏng workload.
3. **Application-level fault:** mock trả lỗi hoặc latency cho một request path lab.
4. **Single replica fault:** tác động một pod, một thời gian ngắn và quan sát readiness/service SLI.
5. **Dependency fault:** chỉ làm chậm hoặc lỗi mock dependency trong network lab.
6. **Resource pressure:** áp giới hạn CPU/memory cho một container có quota và TTL.
7. **Node/cluster experiment:** chỉ trên ephemeral cluster, có kế hoạch phục hồi và người có quyền quản trị.

Sau mỗi cấp, dừng để kiểm tra bằng chứng, alert state, notification và recovery. Không chạy nhiều loại fault đồng thời khi mục tiêu là xác định quan hệ nguyên nhân-kết quả.

## 14. Ví dụ bài lab: kiểm tra alert khi dependency chậm

### Mục tiêu

Xác nhận một service phát hiện dependency latency tăng, notification tới receiver sandbox và retry không tạo tải không kiểm soát.

### Phạm vi

- Cluster: ephemeral Kubernetes sandbox.
- Namespace: `alerting-practice-lab`.
- Workload: `demo-api` và `mock-payment` có label `lab_id=alerting-001`.
- Traffic: generator giới hạn ở 10 request/giây.
- Fault: thêm 200 ms latency vào đường gọi `mock-payment`.
- Thời lượng: tối đa 60 giây, một fault tại một thời điểm.
- Notification: `alerting-lab-receiver`, không dùng pager production.

### Tín hiệu kỳ vọng

- Dependency p95 latency tăng so với baseline.
- `demo-api` timeout/retry tăng nhưng retry budget giữ số lần thử trong giới hạn.
- Service p95 có thể tăng; error ratio chỉ tăng nếu deadline bị vượt.
- Alert dependency latency chuyển pending/firing theo rule đã cấu hình.
- Notification có runbook và labels `environment=lab`, `lab_id=alerting-001`.

### Điều kiện dừng

- Traffic generator vượt 10 request/giây.
- Retry ratio vượt giới hạn đặt trước.
- Replica Ready giảm dưới mức tối thiểu.
- Fault lan tới endpoint ngoài mock-payment.
- Không còn dữ liệu telemetry đáng tin cậy.
- TTL 60 giây hết hoặc người giám sát yêu cầu dừng.

### Khôi phục

1. Gỡ latency injection hoặc để TTL tự hết.
2. Xác nhận mock-payment trả latency baseline.
3. Xác nhận retry và timeout trở về mức bình thường.
4. Kiểm tra service SLI, alert resolved và receiver sandbox nhận trạng thái kết thúc nếu có.
5. Lưu dashboard snapshot, event timeline và kết quả so sánh.

## 15. Ví dụ bài lab: kiểm tra một pod restart

Mục tiêu là xác minh service alert không nhầm một pod restart hợp lệ với outage toàn dịch vụ.

Trước thử nghiệm, xác nhận deployment có đủ replica Ready, PDB phù hợp, không có rollout khác đang chạy và service SLI bình thường. Chỉ chọn một pod thuộc allowlist lab. Ưu tiên dùng fault injector có hỗ trợ selector chính xác, `maxTargets=1`, TTL ngắn và tuân thủ disruption policy.

Nếu cần thao tác thủ công trong cluster dùng riêng, trước hết liệt kê và xác nhận tên pod cụ thể:

```bash
kubectl get pods -n alerting-practice-lab -l lab_id=alerting-001,app=demo-api -o wide
```

Chỉ người vận hành đã xác minh context và target mới thực hiện thao tác termination trên đúng một pod trong lab. Không dùng lệnh xóa theo selector rộng trên cluster dùng chung. Lưu ý thao tác `kubectl delete pod` trực tiếp có thể bỏ qua PodDisruptionBudget; vì vậy không dùng cách này để kiểm thử PDB. Với cluster dùng chung, không thực hiện pod deletion thủ công nếu chưa có quy trình disruption được phê duyệt.

Kết quả cần quan sát:

- Pod bị tác động chuyển trạng thái và được controller thay thế.
- Các replica còn lại tiếp tục phục vụ request.
- Service-level success rate và latency vẫn trong giới hạn đã định.
- Node/workload alert có thể ghi nhận sự kiện, nhưng page service chỉ xuất hiện nếu user impact vượt policy.
- Sau khi pod mới Ready, replica count và metric series ổn định.

## 16. Ví dụ bài lab: kiểm tra alert pipeline mà không gây lỗi dịch vụ

Không phải bài kiểm thử nào cũng cần fault injection. Để xác minh alert rule, grouping, inhibition và routing, có thể phát synthetic alert hoặc metric test trong môi trường lab.

Quy trình:

1. Tạo metric test có label `environment=lab` và `lab_id` riêng.
2. Tạo alert rule chỉ match label allowlist của lab.
3. Cho điều kiện firing trong thời gian ngắn.
4. Xác nhận alert evaluator nhận rule và tạo alert instance.
5. Xác nhận grouping/inhibition hoạt động theo kịch bản đã định nghĩa.
6. Xác nhận notification tới receiver sandbox, có đúng summary, labels và runbook.
7. Gỡ metric test hoặc để test series hết hạn; xác nhận alert resolved.
8. Kiểm tra không có notification tới receiver production.

Cách này kiểm tra phần lớn đường truyền cảnh báo mà không làm giảm availability của service. Chỉ dùng fault injection thật khi cần xác minh hành vi của ứng dụng, dependency hoặc hạ tầng khi lỗi xảy ra.

## 17. Mô hình hóa rủi ro của một thí nghiệm

Có thể chấm rủi ro theo xác suất xảy ra tác động và mức độ hậu quả. Một ma trận đơn giản:

| Khả năng | Tác động thấp | Tác động vừa | Tác động cao |
|---|---|---|---|
| Thấp | Có thể thực hiện trong lab theo checklist | Cần owner review | Cần phê duyệt riêng và phạm vi hẹp |
| Vừa | Cần giới hạn thời gian/target | Cần observer và abort criteria rõ | Không chạy nếu chưa có sandbox riêng và recovery đã thử |
| Cao | Cần giảm cường độ hoặc thay bằng synthetic test | Thay bằng fault nhỏ hơn nếu có thể | Không thực hiện trong môi trường có workload ngoài lab |

Đánh giá rủi ro phải tính tới tác động gián tiếp: cloud quota dùng chung, egress cost, provider rate limit, noisy neighbor, alert fatigue, dữ liệu thử nghiệm và thời gian phục hồi. Không chỉ đánh giá số pod bị tác động.

## 18. Các điều kiện dừng khẩn cấp

Người điều phối phải dừng ngay nếu xảy ra một trong các tình huống:

- Target thực tế không khớp allowlist hoặc fault chạm nhầm namespace/cluster.
- Có dấu hiệu ảnh hưởng tới production, tenant thật hoặc dịch vụ bên ngoài.
- Service SLI vượt ngưỡng dừng đã thống nhất.
- Số replica Ready, node capacity hoặc queue headroom xuống dưới mức bảo vệ.
- Fault không tự hết khi TTL kết thúc.
- Công cụ injector mất trạng thái hoặc không xác định được fault đang áp dụng ở đâu.
- Telemetry mất khiến không thể xác nhận blast radius.
- Receiver production nhận page ngoài kế hoạch.
- Có người tham gia hoặc owner liên quan yêu cầu abort.

Khi abort: dừng traffic generator, gỡ fault, khôi phục cấu hình, xác nhận service và dependency khỏe, rồi thông báo trạng thái. Không tiếp tục thử nghiệm để hoàn thành kịch bản khi đã có điều kiện dừng.

## 19. Khôi phục và rollback

Recovery là một phần của thiết kế lab, không phải việc xử lý sau khi thử nghiệm kết thúc.

Trước khi chạy, xác định:

- Cách disable fault injector và xóa experiment resource.
- Cách khôi phục replica, deployment, config, network rule và quota.
- Cách dừng/giảm traffic generator.
- Cách xác nhận dependency mock trở lại trạng thái bình thường.
- Cách xử lý queue backlog và message được retry.
- Cách reset test data hoặc tạo lại môi trường ephemeral.
- Người chịu trách nhiệm xác nhận recovery.

Trình tự phục hồi:

1. Dừng nguồn tạo tải và fault injection.
2. Xác minh không còn fault rule, process stress hoặc network manipulation hoạt động.
3. Khôi phục deployment/replica/config về baseline đã ghi.
4. Chờ readiness và health checks ổn định.
5. Kiểm tra service SLI, dependency metrics, queue age và resource saturation.
6. Kiểm tra alert state và notification delivery.
7. Xác nhận dữ liệu test không gây side effect còn tồn tại.
8. Owner ký xác nhận môi trường đã sẵn sàng cho bài tiếp theo.

Không chỉ dựa vào việc pod Ready để kết luận phục hồi. Kiểm tra end-to-end transaction và telemetry độc lập.

## 20. Cleanup sau bài thực hành

Sau khi đã xác nhận recovery:

- Xóa experiment resource, temporary NetworkPolicy và test-only configuration.
- Thu hồi service account, token và quyền tạm thời.
- Xóa hoặc expire secret, test data và queue backlog theo kế hoạch.
- Dừng traffic generator, mock service và job nền.
- Gỡ temporary alert rule, test receiver và silence liên quan.
- Xác nhận không còn tài nguyên cloud, load balancer, volume hoặc IP tính phí.
- Lưu evidence cần thiết theo retention policy, không lưu dữ liệu nhạy cảm.
- Cập nhật inventory nếu bài lab tạo hoặc thay đổi alert rule.

Không xóa log/audit evidence cần cho điều tra hoặc compliance. Cleanup chỉ hoàn tất sau khi owner xác nhận không còn fault đang hoạt động và không còn tài nguyên thử nghiệm ngoài dự kiến.

## 21. Quan sát và bằng chứng cần thu thập

Một bài lab nên lưu đủ bằng chứng để trả lời giả thuyết:

- Baseline trước khi inject: service SLI, latency, error ratio, replica count và resource usage.
- Experiment ID, owner, approver, target selector và thời gian.
- Loại fault, cường độ, TTL và thời điểm thực tế bắt đầu/kết thúc.
- Metrics/log/trace trong suốt bài thử.
- Alert state transitions: Normal, Pending, Firing, Resolved hoặc Error/No Data.
- Notification payload, receiver, delivery time và ACK.
- Tác động thực tế so với blast radius dự kiến.
- Thời gian phục hồi và bước recovery đã thực hiện.
- Sai lệch, điều chưa xác định và action item.

Gắn timestamp thống nhất (UTC hoặc timezone được quy định) để so sánh timeline giữa injector, application, monitoring và notification provider.

## 22. Đánh giá kết quả và cập nhật alert strategy

Sau mỗi bài, trả lời:

1. Giả thuyết ban đầu có đúng không?
2. Alert nào firing, alert nào không firing và có đúng dự kiến không?
3. Có notification trùng, route sai hoặc inhibition quá rộng không?
4. Người trực có đủ context và runbook để hành động không?
5. Có metric hoặc telemetry nào thiếu khiến không xác định được blast radius?
6. Fault có lan ra ngoài target hoặc gây tác động lớn hơn dự kiến không?
7. Thời gian phát hiện, ACK, mitigation và recovery là bao lâu?
8. Cần sửa rule, threshold, labels, route, runbook hay lab guardrail nào?

Mỗi cải tiến cần owner và thời hạn. Không thay threshold chỉ để bài lab “pass”; phải dựa trên SLO, user impact và bằng chứng thực tế.

## 23. Checklist thiết kế practice lab

### Trước khi chạy

- [ ] Mục tiêu và giả thuyết đo được.
- [ ] Environment/cluster/account được xác nhận là lab hoặc sandbox đã phê duyệt.
- [ ] Không có credential, dữ liệu hoặc dependency production ngoài phạm vi được phép.
- [ ] Namespace, workload, region và selector allowlist rõ ràng.
- [ ] RBAC và service account theo least privilege.
- [ ] ResourceQuota, LimitRange, NetworkPolicy và quota cloud đã được kiểm tra.
- [ ] Replica floor, PDB và node capacity đã được xác nhận.
- [ ] Traffic generator và dependency mock có rate/concurrency limit.
- [ ] Fault có TTL, manual abort và kill switch đã kiểm thử.
- [ ] Dashboard, telemetry và receiver sandbox đang hoạt động.
- [ ] Blast radius, stop conditions, owner và approver đã thống nhất.
- [ ] Recovery/rollback đã được viết và người thực hiện hiểu rõ.

### Trong khi chạy

- [ ] Chỉ một fault được áp dụng tại một thời điểm nếu không có kế hoạch khác.
- [ ] Target thực tế luôn nằm trong allowlist.
- [ ] Tác động, SLI/SLO, tài nguyên và notification được theo dõi.
- [ ] Không vượt traffic, duration, concurrency hoặc resource limits.
- [ ] Dừng ngay khi chạm abort criteria hoặc telemetry không còn đáng tin.
- [ ] Ghi lại thời gian, trạng thái và mọi quyết định can thiệp.

### Sau khi chạy

- [ ] Fault và traffic generator đã dừng.
- [ ] Workload/config/network/dependency đã phục hồi.
- [ ] End-to-end SLI và alert state đã được xác nhận.
- [ ] Notification chỉ tới receiver dự kiến.
- [ ] Temporary credentials/resources/test data đã được xử lý.
- [ ] Evidence và timeline đã lưu đúng retention policy.
- [ ] Action items có owner và due date.
- [ ] Lab được xác nhận sạch và sẵn sàng cho bài tiếp theo.

## 24. Mẫu kế hoạch một bài lab

```yaml
experiment:
  id: alerting-lab-dependency-latency-001
  objective: Verify dependency latency alert and sandbox routing
  environment: isolated-kubernetes-sandbox
  owner: platform-training
  approver: sre-lab-lead
  target:
    namespace: alerting-practice-lab
    labels:
      lab_id: alerting-001
      app: demo-api
    max_targets: 1
  fault:
    type: dependency_latency
    dependency: mock-payment
    added_latency: 200ms
    max_duration: 60s
  limits:
    traffic_rps: 10
    concurrent_faults: 1
    min_ready_replicas: 2
    notification_receiver: alerting-lab-receiver
  abort_if:
    - target_outside_allowlist
    - telemetry_unavailable
    - production_notification_sent
    - ready_replicas_below_minimum
    - fault_exceeds_ttl
  recovery:
    - disable_fault
    - stop_traffic_generator
    - verify_dependency_baseline
    - verify_service_sli
    - verify_alert_resolved
```

Đây là schema kế hoạch minh họa, không phải manifest của một chaos framework cụ thể. Công cụ thực thi phải chuyển các trường này thành cấu hình đúng định dạng, xác minh selector trước khi chạy và bảo đảm TTL/abort được thực thi độc lập với phiên làm việc của người vận hành.

## 25. Các lỗi thiết kế lab thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ tạo namespace riêng trong cluster production | Fault có thể ảnh hưởng node, CNI hoặc control plane dùng chung | Dùng ephemeral cluster cho fault hạ tầng |
| Dùng selector rộng | Tác động nhầm workload ngoài lab | Allowlist labels và xác minh target list trước khi chạy |
| Không có TTL | Fault tồn tại sau khi người chạy rời phiên | Auto-expiry và manual kill switch |
| Không có telemetry độc lập | Không biết fault đã lan tới đâu | Dashboard/monitoring ngoài target bị thử nghiệm |
| Dùng provider thật cho bài lỗi dependency | Tạo traffic, chi phí hoặc side effect ngoài dự kiến | Mock/stub và account riêng |
| Gửi page tới pager production | Gây alert fatigue hoặc gọi nhầm người trực | Receiver sandbox và labels lab bắt buộc |
| Chạy nhiều fault cùng lúc | Không xác định được nguyên nhân và blast radius | Một giả thuyết/fault mỗi lượt |
| Không có recovery plan | Lab kết thúc nhưng môi trường còn lỗi | Viết và diễn tập rollback trước |
| Dùng dữ liệu thật | Rò rỉ hoặc thay đổi dữ liệu người dùng | Synthetic data và credential lab |
| Dọn dẹp trước khi xác minh recovery | Mất bằng chứng hoặc để sót fault | Recovery check rồi mới cleanup |

## 26. Quy trình vận hành lặp lại

Một chu trình thực hành có thể lặp lại và audit được:

1. **Design:** viết mục tiêu, giả thuyết, target, fault và expected signals.
2. **Isolate:** tạo môi trường, quyền, network và dữ liệu lab riêng.
3. **Bound:** đặt giới hạn blast radius, resource, traffic, duration và concurrency.
4. **Prepare:** xác minh telemetry, receiver, stop conditions, kill switch và recovery.
5. **Approve:** owner và người có thẩm quyền xác nhận phạm vi.
6. **Inject:** bắt đầu với cường độ nhỏ nhất và chỉ một fault.
7. **Observe:** theo dõi SLI/SLO, resource, alert state và notification.
8. **Abort or recover:** dừng ngay khi chạm guardrail; nếu không, kết thúc theo TTL và khôi phục.
9. **Verify:** xác nhận service, dependency, alert pipeline và dữ liệu trở lại trạng thái mong đợi.
10. **Review:** lưu evidence, cập nhật runbook/alert rules và tạo action items.
11. **Clean:** thu hồi quyền, xóa tài nguyên thử nghiệm và xác nhận môi trường sạch.

Một practice lab có giá trị khi tạo ra bằng chứng rằng hệ thống phát hiện, thông báo và phục hồi đúng như thiết kế. Cô lập tốt, giới hạn blast radius, fault có TTL, stop conditions rõ ràng và recovery đã chuẩn bị giúp đội vận hành học từ sự cố mô phỏng mà không biến bài thực hành thành một sự cố ngoài ý muốn.
