# Sử dụng PreSync, Sync, PostSync và SyncFail

## 1. Hook đặt tác vụ vào vòng đời của sync operation

Một lần triển khai thường cần nhiều hơn việc áp dụng manifest. Có thể cần kiểm tra điều kiện trước khi thay đổi, chạy một tác vụ trong giai đoạn triển khai, xác minh sau khi workload khỏe hoặc thu thập thông tin khi operation thất bại.

Argo CD cung cấp hooks để gắn resource với các phase của sync operation. Một Kubernetes Job là lựa chọn phổ biến vì có kết quả hoàn thành/thất bại rõ ràng, nhưng không phải cứ tạo Job là Job tự trở thành hook. Annotation hook mới thể hiện vai trò đó.

Bài học tập trung vào bốn phase `PreSync`, `Sync`, `PostSync` và `SyncFail`. Mục tiêu là chọn đúng thời điểm, hiểu điều kiện chuyển bước và kiểm chứng bằng một Application lab chỉ có ConfigMap cùng các Job ghi log.

Hooks điều phối tác vụ, không tạo một giao dịch nguyên tử hoặc một cơ chế tự rollback mọi dữ liệu. Mỗi script vẫn cần hợp đồng đầu vào, timeout, quyền truy cập và cách chạy lại an toàn.

## 2. So sánh bốn phase

| Phase | Vị trí trong luồng | Tác vụ minh họa |
|---|---|---|
| PreSync | Trước khi áp dụng manifest triển khai chính | Kiểm tra một dependency đã sẵn sàng |
| Sync | Sau PreSync thành công, trong giai đoạn áp dụng manifest chính | Tác vụ phối hợp với phần triển khai theo wave đã thiết kế |
| PostSync | Sau khi phần Sync thành công và các điều kiện health cần thiết đã đạt | Smoke test theo một tiêu chí cụ thể |
| SyncFail | Luồng xử lý khi quá trình sync đi vào thất bại tương ứng | Thu thập thông tin hoặc dọn một tác vụ tạm có phạm vi rõ |

Annotation trên resource:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
```

Đổi giá trị thành phase tương ứng cho các vai trò khác. Tài liệu còn có những hook phục vụ vòng đời khác như xóa Application; không dùng chúng thay cho phase sync trong bài này. Xem [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Một resource có thể được gắn nhiều phase theo cơ chế hỗ trợ, nhưng việc một Job có tên cố định được tái sử dụng cần được kiểm tra cùng lifecycle của nó. Với người mới, dùng một hook riêng cho một vai trò giúp đọc operation và log rõ hơn.

## 3. PreSync là điều kiện trước phần triển khai chính

PreSync phù hợp khi một bước cần hoàn thành trước khi Argo CD tiếp tục áp dụng manifest chính. Nếu một PreSync hook thất bại, luồng triển khai chính không được tiếp tục như một lần thành công bình thường.

Ví dụ, một Job kiểm tra kết nối tới dependency hiện có có thể được đặt trước rollout. Nhưng chính Job đó vẫn cần image, namespace, cấu hình mạng, ServiceAccount và các Secret cần dùng đã sẵn sàng theo thiết kế.

Một lỗi hay gặp là đặt ServiceAccount hoặc ConfigMap của PreSync Job trong phase Sync thông thường rồi mong chúng đã có ở lần cài đầu. PreSync diễn ra trước, nên các dependency đó phải được cung cấp ở bước phù hợp. Việc một lần nâng cấp thành công vì resource đã tồn tại không chứng minh luồng bootstrap mới hoàn chỉnh.

Không mặc định mọi migration database đều phù hợp với PreSync. Nếu code đang chạy chưa tương thích với schema mới, tác vụ trước rollout có thể làm dịch vụ cũ lỗi. Phải thiết kế tương thích, tính lặp an toàn và cách phục hồi dữ liệu trước khi gắn một script vào phase này.

Một precheck thành công chỉ xác nhận điều kiện nó thật sự kiểm tra tại thời điểm đó. Nó không bảo đảm dependency sẽ giữ nguyên trạng thái trong suốt rollout.

## 4. Sync hook không mặc nhiên chạy trước manifest cùng phase

Sau PreSync thành công, Sync hooks được xử lý cùng giai đoạn triển khai manifest chính. Nếu bạn cần Job A hoàn tất trước Deployment B, chỉ gắn `hook: Sync` chưa đủ để diễn đạt toàn bộ thứ tự giữa chúng.

Có thể kết hợp phase với `argocd.argoproj.io/sync-wave` để biểu diễn thứ tự bên trong phase:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: Sync
    argocd.argoproj.io/sync-wave: "-1"
```

Wave thấp hơn đi trước trong phase tương ứng theo quy tắc của Argo CD. Nhưng phase vẫn là lớp thứ tự bên ngoài: một PostSync ở wave âm không trở thành PreSync. Tên file YAML và thứ tự document trong một file không phải hợp đồng dependency.

Một Sync hook thất bại có thể xảy ra sau khi một số resource thông thường đã được áp dụng. Vì vậy, đọc live state và kết quả từng task; không kết luận operation lỗi nghĩa là không có thay đổi nào.

Khi cần biết thứ tự chính xác, kiểm tra target manifests, phase/wave và operation thực tế. Không suy luận từ thời điểm dòng log xuất hiện trên terminal, vì việc lấy log có độ trễ và không mô tả đầy đủ mọi request API.

## 5. PostSync gắn kiểm tra với điều kiện sau triển khai

PostSync phù hợp cho một bài kiểm tra sau khi phần triển khai chính và những điều kiện health liên quan đã đạt. Nếu workload chưa đạt tiêu chí health, PostSync có thể chưa bắt đầu; không nên chẩn đoán ngay rằng hook bị quên chạy.

Ví dụ, một smoke test có thể xác nhận endpoint trả kết quả cần thiết bằng chính đường truy cập đã thiết kế. Nó cần timeout hữu hạn, cách xử lý retry và tiêu chí thành công rõ ràng. Chỉ ghi một dòng “test passed” không phải kiểm tra một dịch vụ thật.

PostSync thất bại có thể khiến operation bị đánh dấu thất bại dù manifest chính đã được áp dụng. Đây là tín hiệu cần điều tra trạng thái đã triển khai và kết quả bài kiểm tra; nó không tự làm Argo CD triển khai lại toàn bộ manifest cũ.

Phải phân biệt health của Kubernetes resource với chức năng ứng dụng. Deployment khỏe không bảo đảm mọi nghiệp vụ đúng, còn smoke test chỉ bao phủ những đường đi và dữ liệu đã được thiết kế trong bài kiểm tra.

Nếu smoke test gọi dịch vụ bên ngoài, cần giới hạn dữ liệu thử, credential và tác động có thể lặp. Hooks là cơ chế triển khai tác vụ; trách nhiệm của script không biến mất khi nó nằm trong PostSync.

## 6. SyncFail xử lý lỗi, không là phép hoàn tác tổng quát

SyncFail cho phép có tác vụ khi luồng sync thất bại theo cơ chế hooks. Ví dụ, thu thập một thông tin chẩn đoán hoặc dọn một khóa tạm thuộc đúng operation có thể là việc cần thiết.

Không mặc định SyncFail là trình xử lý mọi lỗi ở mọi lớp: repository không truy cập được, lỗi render trước khi có hook hợp lệ, dry run bị từ chối, timeout máy khách hoặc một request terminate cần được phân tích theo đường xử lý riêng.

Mã gitops-engine v3.6.3 phân biệt các nhánh kiểm tra sớm với nhánh thực thi SyncFail khi các sync task thất bại. Vì vậy, nếu quy trình cần bảo đảm phát hiện mọi lỗi triển khai, dùng cơ chế quan sát/cảnh báo phù hợp ngoài việc chỉ trông vào một hook. Xem [sync_context.go tại v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/sync/sync_context.go).

Ngay cả khi SyncFail chạy thành công, operation gốc vẫn là một operation thất bại. Nếu chính hook xử lý lỗi cũng thất bại, không có một chuỗi tự động vô hạn “lỗi của hook thì chạy thêm hook để sửa hook”.

Không viết một cleanup rộng như xóa namespace, xóa mọi Pod hoặc reset dữ liệu mà không xác định trạng thái đã tồn tại trước operation. Tác vụ dọn phải biết cái gì do chính nó tạo, cái gì đang được sử dụng và điều gì an toàn khi chạy lại.

## 7. Job thành công cần được đánh giá bằng kết quả thực thi

Với hook dạng Job, tạo được object chưa đủ chứng minh script thành công. Cần kiểm tra điều kiện Job, Pod, mã thoát và log liên quan. Pod chưa kéo được image khác với container chạy rồi trả mã lỗi có chủ đích.

Các field thường cần cân nhắc:

| Field hoặc cơ chế | Mục đích |
|---|---|
| `restartPolicy` | Cách Pod xử lý container kết thúc lỗi |
| `backoffLimit` | Giới hạn thử Pod theo Job controller |
| `activeDeadlineSeconds` | Giới hạn thời gian hoạt động của Job |
| Resource requests/limits | Phạm vi tài nguyên tác vụ cần dùng |
| ServiceAccount và quyền | Quyền thật mà script sử dụng |
| Argo CD retry policy | Một lớp retry operation khác với Job controller |

Kubernetes lưu ý chương trình Job phải xử lý được trường hợp chạy lại, kể cả một số cấu hình trông như chỉ chạy một lần. Vì vậy, việc gửi email, gọi API tạo giao dịch hoặc migration không thể dựa vào tên hook để đạt bảo đảm “exactly once”. Xem [Kubernetes Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

Lab dưới đây dùng `restartPolicy: Never`, `backoffLimit: 0` và script không tạo tác động bên ngoài để dễ đọc nguyên nhân. Đây là lựa chọn của bài thử, không phải một chính sách tối ưu chung cho mọi hook sản xuất.

## 8. Tên hook và chính sách dọn quyết định lần chạy tiếp theo

Có hai việc riêng: nhận diện resource hook và quyết định lúc nào dọn object cũ. Với tên cố định, cần lifecycle cho phép lần sync tiếp theo tạo lại hook khi đó là mục tiêu.

| Hook delete policy | Mục đích cơ bản |
|---|---|
| BeforeHookCreation | Dọn hook đã tồn tại trước khi tạo lần mới |
| HookSucceeded | Dọn hook theo kết quả thành công tương ứng |
| HookFailed | Dọn hook theo kết quả thất bại tương ứng |

Thời điểm đánh giá deletion policy còn gắn với phase và kết quả operation của phiên bản. Không giả định mọi loại hook có lifecycle giống hệt Helm event hoặc một Job thường.

Trong lab, khai báo tường minh `BeforeHookCreation` để hook cũ còn đủ cho quan sát cho đến lần tạo tiếp. Hãy lưu log trước khi sync lại, vì object/Pod cũ có thể bị dọn. Theo tài liệu hiện hành, dùng hook-delete-policy là cơ chế dọn hooks; tránh ghép TTL Job tùy tiện khiến Argo CD chưa đọc được kết quả thì object đã biến mất.

`generateName` có thể tạo tên khác cho các lần tạo, nhưng tên mới không tự giải quyết tích lũy object hoặc tính lặp an toàn của tác vụ. Phải giữ kế hoạch retention và truy vết operation.

## 9. Phạm vi operation có thể làm hooks không chạy

Selective sync theo một số resource không chạy hooks theo cơ chế được tài liệu mô tả. Nếu quy trình triển khai phụ thuộc vào precheck hoặc smoke test, người vận hành phải hiểu rằng chọn một Deployment riêng có thể bỏ qua các bước đó. Xem [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

Trong CLI, còn có strategy và các tùy chọn ảnh hưởng luồng sync. Đọc command help/tài liệu của phiên bản để không chọn một đường apply bỏ qua hooks trong khi lại mong thấy PreSync/PostSync. Tham khảo [lệnh `argocd app sync`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Bài này dùng đồng bộ toàn Application theo strategy chạy hooks thông thường. Không truyền `--resource`, không dùng một selector để triển khai hàng loạt Application và không thay đổi strategy giữa các lượt thử.

Cũng phân biệt resource được render từ chart có Helm hooks với annotation Argo CD được khai báo trực tiếp. Nếu bài triển khai thật dùng chart, kiểm tra mapping và đầu ra render theo tài liệu [Helm của Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/), không giả định Argo CD thực hiện nguyên vòng đời một Helm release độc lập.

## 10. Chuẩn bị Application lab và trạng thái nền

Dùng Application `hooks-lab` đã tồn tại, trỏ tới thư mục Git `labs/hook-phases`, destination namespace `hooks-lab` đã được tạo. Application dùng đồng bộ thủ công, không có operation đang chạy và không có automation khác triển khai cùng resource.

Tắt retry tự động cho lượt quan sát bằng cấu hình phù hợp, ví dụ phần sau dưới syncPolicy:

```yaml
spec:
  syncPolicy:
    retry:
      limit: 0
```

Giữ source/destination cùng các field hiện có; không dùng đoạn trích làm Application đầy đủ. Nếu Application được quản lý từ Git/ApplicationSet, cập nhật đúng nơi có thẩm quyền và kiểm tra policy live.

Context `lab-argocd` và `lab-cluster` là tên minh họa. Thay bằng context thật, chỉ chạy các operation ở môi trường lab đã chuẩn bị. Hook trong bài không gọi Kubernetes API, không gửi thông báo và không truy cập dữ liệu thật.

Tạo file `configmap.yaml` trong thư mục nguồn:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: hook-phase-demo
  namespace: hooks-lab
data:
  release: baseline-a
```

Các Job dưới đây dùng image shell `busybox:1.37` làm ví dụ. Nếu môi trường yêu cầu mirror hoặc digest, chuẩn bị image tương ứng có `/bin/sh` trước khi commit. Không diễn giải lỗi image hoặc admission thành lỗi script mà bài cố ý tạo ở các lượt sau.

## 11. Khai báo bốn hook Job độc lập

Tạo file `hooks.yaml` gồm bốn document sau. Tên riêng giúp phân biệt log và UID giữa các vai trò. Tất cả dùng namespace lab, security context hạn chế và deadline hữu hạn.

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: hooks-precheck
  namespace: hooks-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: task
          image: busybox:1.37
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "PreSync lab check passed"
              exit 0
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
apiVersion: batch/v1
kind: Job
metadata:
  name: hooks-sync-task
  namespace: hooks-lab
  annotations:
    argocd.argoproj.io/hook: Sync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: task
          image: busybox:1.37
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Sync lab task completed"
              exit 0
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
apiVersion: batch/v1
kind: Job
metadata:
  name: hooks-postcheck
  namespace: hooks-lab
  annotations:
    argocd.argoproj.io/hook: PostSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: task
          image: busybox:1.37
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "PostSync lab check passed"
              exit 0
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
apiVersion: batch/v1
kind: Job
metadata:
  name: hooks-failure-task
  namespace: hooks-lab
  annotations:
    argocd.argoproj.io/hook: SyncFail
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: task
          image: busybox:1.37
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "SyncFail lab task observed a failed sync"
              exit 0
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
```

Những dòng log chỉ là dấu mốc. Không có Job nào đọc ConfigMap hoặc xác minh một ứng dụng thật. SyncFail trong ví dụ cũng không xóa hay sửa resource; nó giúp nhìn thấy nhánh xử lý lỗi mà không tạo tác động ngoài ý định.

Không dùng một container chạy `sleep` vô hạn làm hook kiểm tra. Một hook không kết thúc có thể giữ operation ở trạng thái chờ cho tới khi giới hạn khác được áp dụng.

## 12. Lượt A: kiểm chứng đường thành công

Commit/push ConfigMap và bốn hook, ghi lại revision A. Trước khi sync, kiểm tra target manifests chứa đúng những object lab, destination và các annotation phase:

```sh
argocd app get hooks-lab --argocd-context lab-argocd --refresh
argocd app manifests hooks-lab --argocd-context lab-argocd
argocd app diff hooks-lab --argocd-context lab-argocd
argocd app sync hooks-lab --argocd-context lab-argocd
argocd app get hooks-lab --argocd-context lab-argocd --show-operation
```

Đọc Job và log:

```sh
kubectl --context lab-cluster -n hooks-lab get jobs,pods
kubectl --context lab-cluster -n hooks-lab logs job/hooks-precheck
kubectl --context lab-cluster -n hooks-lab logs job/hooks-sync-task
kubectl --context lab-cluster -n hooks-lab logs job/hooks-postcheck
kubectl --context lab-cluster -n hooks-lab get configmap hook-phase-demo -o yaml
```

Kỳ vọng PreSync, Sync và PostSync có kết quả hoàn thành phù hợp; operation thành công; ConfigMap có `baseline-a`. SyncFail không được tạo cho lượt thành công nếu không có object cũ từ lượt thử khác.

Ghi thời điểm/UID của Job khi cần. Nếu resource hook cũ còn từ lần trước, việc nó tồn tại không chứng minh nó chạy trong operation hiện tại. Đối chiếu operation details với Job/Pod cụ thể.

Các cờ hiển thị operation và YAML được mô tả trong [tham chiếu `argocd app get`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Nếu bước nền lỗi image, scheduling, permission hoặc policy, xử lý nguyên nhân đó trước. Đừng tiếp tục các lượt lỗi có chủ đích khi chưa có một đường thành công được xác minh.

## 13. Lượt B: PreSync lỗi phải chặn phần triển khai chính

Trong nguồn, đổi ConfigMap thành `blocked-b`. Ở Job `hooks-precheck`, thay riêng phần script thành:

```yaml
args:
  - |
    echo "PreSync intentional failure at B"
    exit 1
```

Giữ các hook khác thành công. Commit/push B, xem manifest đã render và sync toàn Application. Lệnh sync dự kiến báo operation lỗi; không đặt nó trong một shell loop tự gọi lại vô hạn.

Sau đó kiểm tra:

```sh
argocd app get hooks-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n hooks-lab get configmap hook-phase-demo -o yaml
kubectl --context lab-cluster -n hooks-lab get job hooks-precheck -o yaml
kubectl --context lab-cluster -n hooks-lab logs job/hooks-precheck
kubectl --context lab-cluster -n hooks-lab get jobs,pods
```

Kỳ vọng PreSync mới thất bại do `exit 1`, phần manifest chính chưa đưa ConfigMap tới `blocked-b`, và operation phản ánh lỗi của nhánh đó. Với đường lỗi task của phiên bản được kiểm chứng, SyncFail có thể được xử lý; đối chiếu operation và Job của chính lượt B để xác nhận.

Sync/PostSync Job từ lượt A có thể vẫn còn do policy giữ cho tới lần tạo mới. Không dùng sự tồn tại của chúng để kết luận các phase đó đã chạy trong B. Đọc timestamp, UID và kết quả operation.

Nếu ConfigMap đã thành B, kiểm tra có automation, operation khác, revision hoặc strategy ngoài giả định của bài không. Mục tiêu là giải thích bằng chứng, không bỏ qua kết quả khác dự kiến.

## 14. Lượt C: PostSync lỗi sau khi ConfigMap đã đổi

Trước khi chạy lại, lưu log cần thiết của B vì `BeforeHookCreation` có thể dọn Job cũ. Sửa PreSync về `exit 0`, đổi ConfigMap thành `applied-c`, và đổi script của `hooks-postcheck` thành:

```yaml
args:
  - |
    echo "PostSync intentional failure at C"
    exit 1
```

Giữ Sync hook thành công. Commit/push C, kiểm tra revision/diff và sync toàn Application. Sau khi operation xử lý lỗi, đọc:

```sh
argocd app get hooks-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n hooks-lab get configmap hook-phase-demo -o yaml
kubectl --context lab-cluster -n hooks-lab logs job/hooks-postcheck
kubectl --context lab-cluster -n hooks-lab get job hooks-failure-task -o yaml
kubectl --context lab-cluster -n hooks-lab logs job/hooks-failure-task
```

Bằng chứng cần đối chiếu gồm ConfigMap live đã có `applied-c`, PostSync Job mới kết thúc lỗi, SyncFail Job tương ứng phản ánh nhánh lỗi và operation cuối không trở thành thành công chỉ vì SyncFail đã `exit 0`.

Nếu thấy ConfigMap C vẫn tồn tại sau lỗi, đó là minh họa rõ rằng PostSync thất bại không tự quay lui manifest chính. Trong một hệ thống thật, cần đánh giá sửa tiến, rollback hoặc khôi phục dữ liệu theo quy trình riêng.

Không dùng SyncFail của lab như bằng chứng dữ liệu đã được dọn. Script chỉ ghi log và không thực hiện hành động nào lên ConfigMap.

### Lượt mở rộng: Sync hook lỗi

Muốn kiểm chứng Sync, trước hết đưa PreSync/PostSync về thành công. Trong một commit mới, đổi ConfigMap sang giá trị nhận diện riêng và cho `hooks-sync-task` kết thúc `exit 1`.

Quan sát operation và live ConfigMap. Một Sync hook ở cùng phase không bảo đảm ngăn manifest chính được áp dụng trước khi nó báo lỗi. Không đặt kết quả live cứng thành “chắc chắn cũ” hoặc “chắc chắn mới” khi chưa kiểm tra strategy, wave và operation thật.

Lượt này giúp phân biệt một precheck đứng trước phần triển khai chính với một tác vụ phối hợp trong phase Sync.

### Khôi phục lượt lab về đường thành công

Sửa mọi script về `exit 0`, chọn giá trị ConfigMap cuối rõ ràng, commit/push và xác nhận không còn operation đang chạy trước khi sync lại. Đọc kết quả tất cả phase liên quan và live ConfigMap.

Bài không yêu cầu xóa namespace hoặc Application. Nếu dọn hook, dùng vòng đời đã thiết kế và giữ đủ bằng chứng chẩn đoán; không xóa mọi Job trong namespace dùng chung.

## 15. Chẩn đoán hooks và thiết kế bước tiếp theo

| Hiện tượng | Câu hỏi cần trả lời |
|---|---|
| PreSync Pending | Namespace, image, scheduling, quyền và dependency của chính Job có sẵn chưa? |
| PostSync chưa được tạo | Sync hook/manifest và health còn chờ ở bước nào? |
| Hook cũ không chạy lại như dự kiến | Tên, UID, deletion policy và operation hiện tại có đúng không? |
| Operation chạy lâu dù task chính đã lỗi | Còn hook/task nào đang chạy hoặc nhánh xử lý lỗi đang chờ không? |
| Không có SyncFail khi một lỗi xảy ra | Lỗi nằm trong đường thực thi nào, hook có render hợp lệ và operation có chạy hooks không? |
| Job biến mất trước khi lấy log | Hook delete policy, TTL hoặc công cụ dọn khác đã tác động gì? |
| Sửa hook rồi thử lại vẫn lỗi cũ | Revision và tham số operation mới đã dùng phần sửa chưa? |
| Live resource đã đổi dù operation Failed | Task nào đã thành công trước lỗi và cần giữ/khôi phục phần nào? |

Không bỏ qua PreSync lỗi bằng selective sync rồi ghi nhận release đã qua đủ kiểm tra. Nếu cần thay đổi quy trình kiểm tra, đưa ra một quyết định rõ về tiêu chí thành công và phạm vi tác động.

Không tăng retry-limit khi chưa biết tác vụ có thể lặp. Một Job bị lỗi sau khi gọi API bên ngoài có thể tạo tác động trùng ở lần sau. Tên hook mới hoặc object mới không làm tác vụ đó an toàn hơn.

Biên bản nên có Application/destination, revision, phase lỗi, Job/Pod/UID liên quan, kết quả script, phần manifest đã áp dụng và hành động sửa. Ghi rõ SyncFail đã làm gì thật sự, thay vì dùng chữ “cleanup thành công” cho một script chưa kiểm tra kết quả.

## 16. Câu hỏi tự kiểm tra

1. Annotation nào khiến Job được Argo CD xử lý như PreSync hook?
2. Vì sao một PreSync Job ở lần cài đầu không thể mặc định dùng ConfigMap chỉ được tạo ở phase Sync?
3. Sync hook có tự đứng trước mọi manifest thường trong cùng phase không?
4. PostSync lỗi có bảo đảm ConfigMap hoặc Deployment đã quay về revision cũ không?
5. Nếu SyncFail thành công, operation gốc có trở thành thành công không?
6. Vì sao cần phân biệt Job cũ còn tồn tại với Job đã chạy trong operation hiện tại?
7. Selective sync ảnh hưởng thế nào tới một quy trình phụ thuộc hooks?
8. Vì sao cần timeout và tính lặp an toàn ngay cả khi hook chỉ dự định chạy một lần mỗi release?
9. Những bằng chứng nào chứng minh lượt B bị chặn trước triển khai còn lượt C lỗi sau khi manifest đã đổi?

Hooks giúp đặt tác vụ vào đúng giai đoạn triển khai khi contract của tác vụ và điều kiện chuyển phase đã rõ. Một luồng có thể vận hành được cần nối phase, resource thực tế, revision và kết quả kiểm tra thành một chuỗi bằng chứng mà người tiếp theo có thể hiểu.