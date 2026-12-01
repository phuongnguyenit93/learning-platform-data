# Thiết kế Job kiểm tra trước hoặc sau triển khai

## 1. Một Job kiểm tra phải trả lời một câu hỏi cụ thể

Một Job chỉ chạy `echo passed` rồi thoát thành công có thể minh họa hook phase, nhưng không chứng minh bản phát hành hoạt động. Một bài kiểm tra triển khai cần xác định rõ nó quan sát hệ thống nào, từ vị trí nào và kết quả nào được chấp nhận.

Ví dụ, sau rollout, Job gọi Service nội bộ, yêu cầu HTTP 200 và kiểm tra release marker đúng với bản vừa triển khai. Bài kiểm tra này mạnh hơn việc chỉ thấy Pod Ready, nhưng vẫn chưa kiểm chứng được đường truy cập qua Ingress hoặc mọi nghiệp vụ của người dùng.

Trước triển khai, một Job có thể xác minh dependency đã tồn tại hoặc một điều kiện tương thích. Nó không thể mặc định kiểm tra một Service chỉ được tạo ở giai đoạn sau của chính lần cài đầu.

Bài học hướng dẫn thiết kế contract, giới hạn thời gian, quyền và bằng chứng của Job. Lab xây một HTTP Service nội bộ, chạy PostSync smoke test, rồi bổ sung một PreSync check cho lượt nâng cấp.

## 2. Viết contract trước khi viết manifest

| Câu hỏi thiết kế | Ví dụ contract cho lab |
|---|---|
| Kiểm tra cái gì? | HTTP Service nội bộ của ứng dụng lab |
| Gọi từ đâu? | Pod Job trong cùng namespace |
| Phương thức nào? | GET không tạo dữ liệu |
| Thành công khi nào? | HTTP 200 và body chứa chính xác marker mong muốn theo quy tắc đã chọn |
| Thử bao nhiêu lần? | Tối đa 6 request ở tầng script |
| Mỗi request chờ bao lâu? | Giới hạn kết nối 2 giây, tổng transfer 5 giây |
| Khi thất bại? | Ghi mã lỗi/nhóm lỗi rồi thoát khác 0 |
| Có thay đổi dữ liệu không? | Không |
| Bằng chứng lưu ở đâu? | Job/Pod status, log và operation details |

Với hệ thống thật, bổ sung dữ liệu thử, tenant/tài khoản, phiên bản API, idempotency và quy trình dọn nếu có tác động ghi. Không dùng tài khoản người dùng thật để thực hiện một giao dịch không thể phân biệt với nghiệp vụ thật.

Tránh contract mơ hồ như “endpoint trả lời được”. Một redirect tới trang đăng nhập có thể chứng minh mạng hoạt động nhưng không chứng minh API nghiệp vụ đã đúng. Một HTTP 200 từ bản release cũ cũng chưa chứng minh release mới được phục vụ.

Tiêu chí phải đủ rõ để người vận hành giải thích vì sao Job thành công hoặc thất bại mà không cần đoán từ nội dung script.

## 3. Chọn PreSync hoặc PostSync theo dependency thật

| Nhu cầu | Cách cân nhắc phase |
|---|---|
| Kiểm tra dependency đã tồn tại trước rollout | PreSync có thể phù hợp |
| Kiểm tra Service mới chỉ được tạo trong lần cài đầu | Không mặc định gọi nó từ PreSync |
| Kiểm tra release vừa rollout qua Service | PostSync có thể phù hợp |
| Cần gate bên trong quá trình triển khai | Cân nhắc Sync hook và waves theo thứ tự cần thiết |
| Thu thập thông tin khi operation lỗi | Là vai trò riêng của SyncFail hoặc hệ thống quan sát |

PostSync được xử lý sau khi phần Sync thành công và điều kiện health tương ứng đạt. PreSync lỗi có thể chặn việc tiếp tục áp dụng manifest chính. Cơ chế phase và hook được mô tả trong [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Cả hai loại Job vẫn có dependency của chính chúng: namespace, image, DNS, network policy, ServiceAccount, Secret hoặc CA nếu sử dụng. Những thứ cần cho PreSync phải sẵn sàng trước nó theo thiết kế bootstrap.

Một precheck có thể hợp lệ ở lần nâng cấp nhưng không hợp lệ ở lần cài mới. Hãy thể hiện hai luồng rõ ràng, thay vì trả thành công giả khi Service chưa tồn tại chỉ để lần cài đầu đi qua.

## 4. Readiness và smoke test bao phủ hai lớp khác nhau

Readiness probe giúp Kubernetes xác định Pod có đủ điều kiện nhận traffic theo bài kiểm tra đã cấu hình. Job kiểm tra sau triển khai có thể quan sát thêm đường đi qua DNS, Service, routing hoặc một chức năng ứng dụng.

Ví dụ, readiness trả 200 ở localhost cho biết process phục vụ endpoint đó trong Pod. Job gọi tên Service còn đi qua cơ chế định tuyến nội bộ. Nhưng nó vẫn không thay thế bài kiểm tra từ ngoài cluster qua load balancer, TLS và các lớp xác thực của người dùng.

| Nguồn kiểm tra | Điều có thể chứng minh theo thiết kế |
|---|---|
| Deployment/Pod status | Tiến trình rollout và trạng thái controller |
| Readiness probe | Điều kiện nhận traffic của từng Pod |
| Job gọi Service | Một đường truy cập nội bộ từ vị trí Job |
| Kiểm tra từ ngoài cluster | Đường truy cập người dùng tương ứng |
| Kiểm tra dữ liệu/nghiệp vụ | Tính đúng đắn của tác vụ và trạng thái dữ liệu được chọn |

Không làm readiness quá nặng bằng cách chạy toàn bộ bộ test tích hợp ở mỗi probe. Ngược lại, một smoke test sau rollout không nên chỉ lặp lại nguyên điều mà probe đã kiểm tra nếu mục tiêu là thêm bằng chứng khác.

Đọc cách readiness ảnh hưởng Service theo [tài liệu probes của Kubernetes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/). Với custom health của Argo CD, xác định contract mà health script thực sự phản ánh.

## 5. Thiết kế timeout và retry theo nhiều lớp

Một request bị treo có thể giữ Job lâu hơn nhiều so với dự kiến nếu chỉ đặt số lần lặp mà không giới hạn từng request. Ngược lại, một deadline Job quá ngắn có thể hết trước khi image được kéo và Pod có cơ hội chạy.

| Lớp giới hạn | Ví dụ trong bài |
|---|---|
| Request HTTP | Connect timeout 2s, max time 5s |
| Vòng lặp script | Tối đa 6 lần, chờ 3s giữa các lần |
| Job | activeDeadlineSeconds 120, backoffLimit 0 |
| Argo CD operation | Không tự retry trong lượt lab |
| Máy khách | Thời gian CLI chờ, cần xem riêng |

Với các giới hạn của script lab, phần request và sleep có ngân sách tính toán riêng; deadline Job còn tính tới những điều kiện vận hành khác theo cơ chế Kubernetes. Không dùng một phép cộng đơn giản làm cam kết thời điểm operation kết thúc.

`activeDeadlineSeconds` nằm ở `spec` của Job và giới hạn hoạt động của Job. `backoffLimit` điều khiển retry Pod theo Job controller, khác retry của Argo CD. Xem [Kubernetes Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

Nếu script, curl, Job và Argo CD đều tự retry nhiều lần, số request có thể lớn hơn dự kiến. Chọn rõ lớp retry cần dùng và ghi nhận những lớp khác. Retry chỉ phù hợp khi tác vụ có thể lặp theo contract; nó không sửa một expected value sai.

## 6. Quyền của Job theo công việc cần làm

Một Job chỉ gọi HTTP Service không cần Kubernetes API token để làm việc đó. Có thể đặt `automountServiceAccountToken: false` trên Pod template. Nếu Job thực sự cần API, dùng ServiceAccount riêng và quyền phù hợp với verb/resource/namespace cần thiết.

Không cấp cluster-admin cho smoke test vì script có dùng kubectl hoặc vì nó chạy dưới Argo CD. Quyền Argo CD dùng để tạo Job và quyền chương trình bên trong Job là hai lớp khác nhau. Kubernetes mô tả cách không tự gắn credential API tại [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

Với endpoint có xác thực, dùng Secret hoặc cơ chế credential của môi trường, giới hạn quyền và thời hạn. Không ghi token vào URL, Git hoặc log. Một script bật trace shell có thể vô tình in các giá trị nhạy cảm.

Network policy cũng cần được xem theo luồng cần thiết: DNS và đích kiểm tra. Một Job không có API token vẫn có thể truy cập mạng theo chính sách của namespace. Không suy ra một field bảo mật đã giới hạn mọi loại truy cập.

Lab dùng non-root, filesystem chỉ đọc và volume tạm cho response. Đây là các lựa chọn phù hợp với script mẫu, vẫn cần kiểm tra tương thích image và policy của cluster.

## 7. Chọn endpoint và bằng chứng không nhạy cảm

Đối với Service namespaced, tên DNS và search path của Pod phụ thuộc namespace và cấu hình DNS cluster. Lab dùng `check-demo.check-lab.svc` từ Pod trong cluster; không coi chuỗi `cluster.local` là domain cố định của mọi môi trường. Xem [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

Nếu dùng HTTP redirect, proxy hoặc cache, hãy quyết định rõ chúng có thuộc đường kiểm tra không. Script lab không đi theo redirect và yêu cầu HTTP 200. Nó bỏ qua proxy môi trường cho request nội bộ để tránh thử nhầm một đường đi khác.

Log nên có số lần thử, nhóm lỗi, HTTP code và kết luận contract. Không cần in toàn bộ response hoặc header để chứng minh mismatch, nhất là khi dữ liệu thật có thể nhạy cảm.

Một Job dùng GET cũng cần biết endpoint đó có thực sự không tạo tác động ở ứng dụng hay không. Không dựa riêng vào tên phương thức nếu API được thiết kế khác thường.

Release marker là một bằng chứng hữu ích cho bài thử, không phải chữ ký artifact hoặc một định danh toàn bộ dependency. Với ứng dụng thật, chọn tín hiệu phiên bản có hợp đồng rõ và tránh để nó lộ thông tin không cần thiết.

## 8. Môi trường lab và chính sách operation

Dùng Application `check-lab` đã tồn tại, trỏ tới thư mục Git `labs/deployment-check`, destination namespace `check-lab` đã tạo. Application dùng đồng bộ thủ công, không có hook khác và không có automation bên ngoài sửa cùng resource.

Trong lượt học, không tự retry operation:

```yaml
spec:
  syncPolicy:
    retry:
      limit: 0
```

Đây là phần cấu hình, giữ source/destination và những field đang có. Nếu Application được quản lý từ Git/ApplicationSet, cập nhật đúng nơi rồi kiểm tra live spec.

Context `lab-argocd` và `lab-cluster` là tên minh họa cần thay bằng giá trị thật. Các lệnh Sync trong bài sẽ tạo Deployment, Service và Job ở cluster lab khi bạn chạy.

Ví dụ dùng `hashicorp/http-echo:1.0.0` làm server đơn giản và `curlimages/curl:8.12.1` làm công cụ kiểm tra. Đây là đầu vào minh họa có phiên bản, không phải khẳng định chúng là lựa chọn mới nhất cho môi trường của bạn. Chuẩn bị mirror/digest hoặc image được môi trường cho phép trước khi thử; image kiểm tra cần có `/bin/sh`, curl, cat và sleep.

Tham khảo cách server nhận `-listen` và `-text` trong [http-echo của HashiCorp](https://github.com/hashicorp/http-echo), cùng nguồn container tại [curl-container](https://github.com/curl/curl-container). Không cài thêm package từ Internet mỗi khi hook chạy để bù cho image không có công cụ cần thiết.

## 9. Tạo Deployment và Service lab

Tạo file `workload.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: check-demo
  namespace: check-lab
spec:
  replicas: 1
  progressDeadlineSeconds: 120
  selector:
    matchLabels:
      app: check-demo
  template:
    metadata:
      labels:
        app: check-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: server
          image: hashicorp/http-echo:1.0.0
          args:
            - -listen=:8080
            - -text=release-a
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 1
            periodSeconds: 2
            timeoutSeconds: 1
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 32Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: v1
kind: Service
metadata:
  name: check-demo
  namespace: check-lab
spec:
  selector:
    app: check-demo
  ports:
    - name: http
      port: 8080
      targetPort: http
```

Server chỉ phản hồi chuỗi marker qua HTTP. Thay `-text` trong Pod template ở lượt sau tạo thay đổi workload rõ ràng, thay vì mong một ConfigMap đã đổi sẽ tự làm process nạp lại giá trị.

Service chỉ phục vụ nội bộ; lab không tạo Ingress hoặc LoadBalancer. Readiness dùng cùng endpoint server để quyết định Pod có sẵn sàng nhận traffic theo probe, còn Job sẽ kiểm tra thêm đúng marker từ Service.

Đảm bảo selector/label cùng khớp. Nếu server chưa ready, PostSync chưa chạy có thể là kết quả đúng; điều tra workload trước khi sửa hook.

## 10. PostSync Job có contract và giới hạn rõ

Tạo file `post-check.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: release-postcheck
  namespace: check-lab
  annotations:
    argocd.argoproj.io/hook: PostSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    metadata:
      labels:
        app: release-check
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        fsGroup: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: check
          image: curlimages/curl:8.12.1
          command: ["/bin/sh", "-c"]
          env:
            - name: CHECK_URL
              value: http://check-demo.check-lab.svc:8080/
            - name: CHECK_MODE
              value: release
            - name: EXPECTED_MARKER
              value: release-a
          args:
            - |
              set -u
              : "${CHECK_URL:?CHECK_URL is required}"
              : "${CHECK_MODE:?CHECK_MODE is required}"
              case "$CHECK_MODE" in
                availability) ;;
                release) : "${EXPECTED_MARKER:?EXPECTED_MARKER is required}" ;;
                *) echo "invalid CHECK_MODE"; exit 2 ;;
              esac

              body_file=/work/response-body
              attempt=1
              while [ "$attempt" -le 6 ]; do
                if http_code="$(curl -q \
                  --silent --show-error --fail \
                  --noproxy '*' \
                  --connect-timeout 2 --max-time 5 --retry 0 \
                  --output "$body_file" --write-out '%{http_code}' \
                  "$CHECK_URL")"; then
                  if [ "$http_code" = "200" ]; then
                    if actual="$(cat "$body_file")"; then
                      if [ "$CHECK_MODE" = "availability" ]; then
                        if [ -n "$actual" ]; then
                          echo "check passed: HTTP 200 with nonempty body"
                          exit 0
                        fi
                      elif [ "$actual" = "$EXPECTED_MARKER" ]; then
                        echo "check passed: expected release marker"
                        exit 0
                      fi
                      echo "attempt=$attempt result=content-contract-mismatch"
                    else
                      echo "attempt=$attempt result=response-read-error"
                    fi
                  else
                    echo "attempt=$attempt result=unexpected-http-code code=$http_code"
                  fi
                else
                  curl_rc=$?
                  echo "attempt=$attempt result=request-error curl_exit=$curl_rc"
                fi
                if [ "$attempt" -lt 6 ]; then
                  sleep 3
                fi
                attempt=$((attempt + 1))
              done
              echo "check failed: bounded attempts exhausted"
              exit 1
          resources:
            requests:
              cpu: 10m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: work
              mountPath: /work
      volumes:
        - name: work
          emptyDir:
            sizeLimit: 1Mi
```

Script kiểm tra cả HTTP code và nội dung theo mode. Trong `release`, body sau quy tắc command substitution của shell phải bằng marker; các ký tự xuống dòng cuối bị loại theo cơ chế shell. Đây là quy tắc đủ cho server echo lab, không phải parser tổng quát cho JSON hoặc dữ liệu nhị phân.

`--fail` giúp lỗi HTTP từ 400 trở lên tạo mã thoát lỗi, nhưng script vẫn kiểm tra 200 để không nhận nhầm redirect. Curl không tự retry trong mẫu; vòng lặp script là nơi kiểm soát sáu request. `--connect-timeout` và `--max-time` có vai trò khác nhau, theo [curl man page](https://curl.se/docs/manpage.html).

File response được lưu ở volume tạm rồi đọc khi request thành công; script không in body vào log. Filesystem chỉ đọc vẫn hoạt động vì phần cần ghi đã có volume `/work`. Không dùng `|| true` ở cuối để che kết quả lỗi.

Hook có tên cố định và `BeforeHookCreation` để chạy lại qua lifecycle Argo CD. Không thêm TTL ở lượt đầu vì cần giữ Job/Pod/log cho quan sát trước lần tạo tiếp theo.

## 11. Lượt A: rollout và kiểm tra đúng marker

Commit/push hai file workload và PostSync Job, ghi lại revision A. Trước sync, xem target manifests, destination và policy operation:

```sh
argocd app get check-lab --argocd-context lab-argocd --refresh
argocd app manifests check-lab --argocd-context lab-argocd
argocd app diff check-lab --argocd-context lab-argocd
argocd app sync check-lab --argocd-context lab-argocd
argocd app get check-lab --argocd-context lab-argocd --show-operation
```

Sau khi operation xử lý, kiểm tra workload và hook:

```sh
kubectl --context lab-cluster -n check-lab get deployments,services,jobs,pods
kubectl --context lab-cluster -n check-lab get job release-postcheck -o yaml
kubectl --context lab-cluster -n check-lab logs job/release-postcheck
```

Kỳ vọng Deployment rollout phù hợp, Service có backend ready, PostSync Job Complete và log xác nhận marker. Nếu Job chưa được tạo, đọc health/operation để biết giai đoạn trước còn chờ gì.

Nếu Job Pending hoặc container không khởi động, chưa có bằng chứng script HTTP đã chạy. Nếu log báo request-error, phân biệt DNS, kết nối, timeout hoặc HTTP error từ thông báo curl và hạ tầng liên quan.

Thành công của lượt này chỉ chứng minh một đường nội bộ trả marker A trong điều kiện thử. Lab chưa có đường người dùng bên ngoài, xác thực hoặc database.

## 12. Lượt B: kiểm tra phát hiện được sai marker

Giữ server ở `release-a`, chỉ đổi `EXPECTED_MARKER` của PostSync Job thành `release-does-not-exist`. Commit/push B và kiểm tra đầu ra đúng phần thay đổi rồi sync toàn Application.

Dự kiến script có HTTP 200 nhưng không đạt contract nội dung, thử hữu hạn rồi kết thúc khác 0. Đọc operation và log Job mới:

```sh
argocd app get check-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n check-lab get job release-postcheck -o yaml
kubectl --context lab-cluster -n check-lab logs job/release-postcheck
kubectl --context lab-cluster -n check-lab get deployment check-demo -o yaml
```

Kết quả cần phân biệt workload khỏe với smoke test thất bại. Operation có thể thất bại ở PostSync mà Deployment vẫn phục vụ A; không có cơ chế tự đổi workload về revision khác chỉ vì expected marker sai.

Một lượt âm tính có chủ đích giúp xác nhận check thực sự phát hiện lỗi contract. Nếu nó vẫn báo thành công, kiểm tra revision, Job UID, script đã render và expected value thay vì tin rằng bài kiểm tra đủ mạnh.

Lưu log trước lần sync tiếp theo vì hook cũ có thể bị xóa theo lifecycle. Sau đó sửa expected về `release-a`, commit/push C và sync lại để xác nhận đường thành công trước khi thêm một precheck.

## 13. Bổ sung PreSync cho một lượt nâng cấp

Chỉ thêm PreSync sau khi Service nền đã tồn tại và lượt C ổn định. Mục tiêu ở đây là xác nhận Service hiện hành còn truy cập được từ Job trước khi rollout bản mới, không kiểm tra release mới vốn chưa được triển khai.

Sao chép toàn bộ manifest Job `post-check.yaml` thành `pre-check.yaml` trong nguồn. Giữ script, giới hạn và security context, rồi đổi chính xác các field sau:

| Field | Giá trị của Job mới |
|---|---|
| `metadata.name` | `release-precheck` |
| `metadata.annotations.argocd.argoproj.io/hook` | `PreSync` |
| Env `CHECK_MODE` | `availability` |
| Env `CHECK_URL` | Cùng Service nội bộ đã tồn tại |

Trong mode availability, script yêu cầu HTTP 200 và body không rỗng, không yêu cầu marker của release sắp tới. Field EXPECTED_MARKER có thể giữ trong bản sao nhưng không được dùng ở mode này; khi tổ chức manifest thật, có thể loại field không cần để contract dễ đọc.

Đổi server args trong Deployment sang `-text=release-b`. Đồng thời đổi expected của **PostSync** Job thành `release-b`; giữ mode PostSync là `release`. Commit/push D, xem manifest để xác nhận có hai Job khác tên và khác phase.

Sync toàn Application. Kỳ vọng PreSync gọi Service đang tồn tại, sau đó Deployment rollout marker B, rồi PostSync xác nhận B. Đọc operation, Job UID/status và log riêng của từng Job.

```sh
argocd app get check-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n check-lab logs job/release-precheck
kubectl --context lab-cluster -n check-lab logs job/release-postcheck
```

Không dùng expected A cứng cho precheck ở mọi lần chạy sau: khi hệ thống đã B, một operation lặp lại có thể bị chặn vì contract cũ không còn đúng. Chọn tiêu chí phù hợp với ý định nâng cấp và tính lặp, không buộc người vận hành tắt check để đi tiếp.

Nếu dùng bộ manifest có PreSync này để cài mới trên namespace chưa có Service, precheck sẽ không đạt theo thiết kế. Cần quy trình bootstrap khác hoặc chỉ bật check đó trong luồng nâng cấp đã có dependency nền; không trả exit 0 giả khi thiếu Service.

## 14. Giữ khả năng quan sát và xử lý thất bại

| Dấu hiệu | Nhóm nguyên nhân cần kiểm tra |
|---|---|
| Job chưa tạo | Phase trước chưa xong, operation không chạy hooks hoặc target thiếu Job |
| Pod Pending | Resource quota, scheduling, admission hoặc volume |
| ImagePullBackOff | Image/mirror/credential/kiến trúc CPU |
| Request lỗi DNS | Tên Service, namespace, DNS và NetworkPolicy |
| Kết nối/timeout | Backend, port, Service selector, policy hoặc dependency |
| HTTP không đúng | Route, authentication, redirect hoặc lỗi ứng dụng |
| HTTP 200 nhưng marker sai | Release cũ, expected sai, cache hoặc rollout/routing khác dự kiến |
| Script thành công nhưng nghiệp vụ lỗi | Contract kiểm tra chưa bao phủ vấn đề đó |

Khi cần chi tiết, đọc Pod events/describe cùng log của container. Không nhầm lỗi ở máy kiểm tra với lỗi ứng dụng: một binary không chạy được hoặc filesystem không ghi được là lỗi Job cần sửa trước khi đánh giá endpoint.

Selective sync không chạy hooks theo cơ chế Argo CD. Nếu người vận hành chỉ chọn một Deployment, kết quả không được xem như đã đi qua precheck/postcheck của quy trình. Xem [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

Không giữ operation chờ vô hạn bằng một vòng lặp không deadline. Khi check thất bại, thu thập bằng chứng, xác định nguồn lỗi và chọn sửa tiến hoặc quy trình khôi phục. Một PostSync lỗi không tự hoàn tác rollout hoặc dữ liệu.

Nếu quyết định sửa Job rồi chạy lại, kiểm tra revision thực tế và các tác động có thể lặp. Không thay nội dung Job live rồi ghi nhận Git đã mô tả tiêu chí mới.

## 15. Kiểm tra đủ trước khi dùng cho môi trường thật

Một Job kiểm tra có thể được xem xét cho sử dụng thật khi đội vận hành hiểu được:

1. Câu hỏi và tiêu chí thành công/thất bại mà script thực sự kiểm tra.
2. Phase phù hợp cả lần cài đầu lẫn nâng cấp.
3. Endpoint, DNS, network path, TLS và credential đúng môi trường.
4. Timeout, retry ở từng lớp và tác động nếu tác vụ bị chạy lại.
5. Quyền Pod/ServiceAccount cùng dữ liệu có thể xuất hiện trong log.
6. Lifecycle hook, retention log và cách nhận diện đúng lần chạy.
7. Phương án xử lý khi workload đã rollout nhưng check sau triển khai thất bại.

Không cần một smoke test thay thế toàn bộ bộ test tích hợp. Cần một contract đủ giá trị, chạy trong ngân sách phát hành và tạo bằng chứng mà người trực ca có thể sử dụng.

Biên bản ngắn nên ghi revision, phase, Job/Pod UID, endpoint hoặc tên contract, kết quả HTTP/nhóm lỗi, thời điểm và giới hạn đã dùng. Với dữ liệu thật, lưu thông tin chẩn đoán theo phạm vi truy cập phù hợp thay vì in toàn bộ response ra log chung.

Bài lab không yêu cầu xóa namespace hoặc Application. Dọn các object theo vòng đời đã quản lý và giữ lại bằng chứng cần thiết trước khi xóa hook của lượt cũ.

## 16. Câu hỏi tự kiểm tra

1. HTTP 200 chưa đủ để chứng minh release nào đang được phục vụ vì sao?
2. PreSync gọi Service chỉ được tạo trong phase Sync của lần cài đầu gặp vấn đề dependency nào?
3. Readiness probe và Job gọi Service bổ sung những bằng chứng khác nhau nào?
4. Connect timeout, max-time, backoffLimit và retry operation điều khiển các lớp nào?
5. Vì sao HTTP smoke test không mặc định cần Kubernetes API token?
6. Tại sao log không cần in toàn bộ response để chứng minh mismatch?
7. Trong lượt B, operation PostSync lỗi có tự đưa Deployment về revision cũ không?
8. Vì sao precheck yêu cầu marker A cứng có thể không phù hợp khi lặp operation sau khi đã tới B?
9. Những điều gì lab chưa kiểm chứng về đường người dùng và nghiệp vụ thật?

Một Job kiểm tra tốt cần có contract hẹp nhưng có giá trị, deadline rõ và kết quả có thể truy vết. Chọn đúng phase và kiểm chứng cả đường thành công lẫn đường thất bại giúp nó trở thành một phần đáng tin cậy của quy trình triển khai.