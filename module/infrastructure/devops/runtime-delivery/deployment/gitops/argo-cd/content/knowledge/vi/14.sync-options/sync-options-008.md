# Kiểm soát pruning bằng PruneLast và propagation policy

## 1. Hai câu hỏi khác nhau trong một lần xóa

Khi một resource không còn trong tập manifest đích, Argo CD có thể prune nó nếu operation cho phép. Nhưng vẫn còn hai quyết định riêng: khi nào gửi yêu cầu xóa và Kubernetes xử lý tài nguyên phụ thuộc ra sao.

`PruneLast` liên quan tới thứ tự trong sync operation. `PrunePropagationPolicy` liên quan tới cách request xóa được truyền xuống Kubernetes và cách garbage collection xử lý owner/dependent.

Ví dụ, một release tạo cấu hình mới rồi loại bỏ resource cũ. Có thể cần chờ resource mới đạt điều kiện health trước khi prune resource cũ. Khi resource cũ là một Job có Pod con, còn phải quyết định Pod có được dọn theo Job hay được để lại.

Đổi một tùy chọn không trả lời thay câu hỏi của tùy chọn còn lại. PruneLast không tự giữ Pod sau khi Job bị xóa; orphan propagation không tự chờ rollout mới hoàn tất.

## 2. Prune phải được cho phép trước

Các tùy chọn trong bài không tự biến một operation không prune thành operation có quyền xóa mọi resource dư. Cần kiểm tra chính sách automated prune hoặc lựa chọn prune của manual sync, cùng các chính sách theo resource.

| Lớp quyết định | Ví dụ |
|---|---|
| Resource nào là ứng viên prune | Resource được Application quản lý nhưng không còn trong target |
| Có cho phép prune không | Manual `--prune`, automated policy và tùy chọn áp dụng |
| Có ngoại lệ giữ/chờ xác nhận không | `Prune=false`, `Prune=confirm` |
| Prune được xếp khi nào | PruneLast, phase/wave và trạng thái task |
| Xóa ảnh hưởng dependent thế nào | Foreground, background hoặc orphan |

Tập đích là đầu ra sau render, không chỉ danh sách file trong Git. Đổi tên resource, namespace, chart values hoặc overlay có thể làm resource cũ trở thành ứng viên prune.

Trước khi thử thứ tự hoặc propagation, xác nhận đúng Application, destination, revision và tập resource bị xóa. Không dùng một Application có Namespace, CRD hoặc dữ liệu dùng chung làm bài kiểm tra xóa.

## 3. PruneLast đưa prune về một wave cuối

Cấu hình theo Application:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - PruneLast=true
```

Hoặc khai báo trên resource cần xử lý:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: PruneLast=true
```

Theo tài liệu Argo CD, tùy chọn cho phép prune ở một wave cuối ngầm định sau khi các resource khác đã được triển khai, đạt điều kiện health và những wave trước hoàn thành thành công. Xem [Prune Last](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#prune-last).

Điều này hữu ích khi cần tránh loại resource cũ trước khi phần thay thế vượt qua các điều kiện đang được quan sát. Nếu phần triển khai trước còn chờ hoặc lỗi, operation có thể chưa đi tới wave prune.

Với annotation theo resource, triển khai annotation và xác nhận live object đã có nó trước khi loại manifest khỏi nguồn. Khi target không còn object, không thể giả định một annotation chỉ tồn tại trong file đã xóa sẽ được áp dụng lên live resource.

PruneLast không phải chính sách lưu giữ. Khi các điều kiện đã đạt và prune được cho phép, resource vẫn có thể bị xóa.

## 4. “Last” cần được hiểu trong phase và phạm vi operation

Không hiểu PruneLast là “sau mọi tác vụ của mọi Application và mọi kiểm tra nghiệp vụ”. Trong triển khai v3.6.3, các task prune tương ứng được chuyển tới wave cuối của phase Sync; phase PostSync là một bước riêng. Xem [sync_context.go tại v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/sync/sync_context.go).

Vì vậy, không dùng một PostSync smoke test như bằng chứng rằng resource cũ chắc chắn được giữ cho tới khi smoke test đó thành công. Nếu cần một điều kiện trước khi xóa, thiết kế gate ở vị trí phù hợp với phase/wave và kiểm chứng hành vi thật.

Tài liệu waves cũng mô tả thứ tự prune đảo chiều so với các wave tạo thông thường. Tuy nhiên, khi nhiều task được gom vào cùng wave cuối, không suy luận chúng sẽ được xóa lần lượt theo thứ tự dòng trong YAML. Một wave có thể chứa nhiều task được xử lý trong cùng giai đoạn. Xem [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

PruneLast chỉ điều phối trong operation đang xét. Nó không tạo một giao dịch hoặc một hàng đợi triển khai toàn cục giữa các Application riêng.

## 5. Health là điều kiện được cấu hình, không là mọi bằng chứng nghiệp vụ

Nếu resource mới là Job thường trong phase Sync, Job Complete có thể là điều kiện để tiếp tục. Nếu là Deployment, điều kiện health liên quan tới trạng thái rollout được Argo CD đánh giá. Với custom resource, health có thể phụ thuộc kiểm tra tích hợp hoặc customization.

Điều kiện đó cần phù hợp với mục đích giữ resource cũ. Ví dụ, một Deployment khỏe chưa chứng minh traffic đã được chuyển đúng hoặc người dùng không còn truy cập endpoint cũ. Một Service tồn tại chưa chứng minh backend phục vụ đúng dữ liệu.

| Muốn bảo đảm | Bằng chứng cần thiết ngoài tên tùy chọn |
|---|---|
| Workload mới đã rollout | Trạng thái controller/health đúng phiên bản |
| Traffic đã chuyển | Routing, kết nối và kiểm tra đường đi thật |
| Cấu hình cũ không còn người dùng | Cách ứng dụng đọc cấu hình và trạng thái các consumer |
| Dữ liệu đã di chuyển | Kết quả migration cùng kiểm tra tính toàn vẹn |
| Có thể xóa tài nguyên ngoài cluster | Contract của operator/finalizer và hệ thống liên quan |

Không lấy PruneLast làm lý do bỏ quy trình chuyển dữ liệu hoặc drain traffic. Nó là công cụ điều phối cần nằm trong một thiết kế vòng đời hoàn chỉnh.

## 6. Propagation policy điều khiển quan hệ owner/dependent

Cấu hình ví dụ:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - PruneLast=true
      - PrunePropagationPolicy=foreground
```

Argo CD hỗ trợ `foreground`, `background` và `orphan` cho propagation của prune. Tài liệu hiện hành mô tả foreground là mặc định của Argo CD prune. Không suy ra mặc định này từ một lệnh kubectl delete riêng hoặc từ mặc định API khác. Xem [Resources Prune Deletion Propagation Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#resources-prune-deletion-propagation-policy).

Kubernetes xác định dependent bằng ownerReferences, không chỉ vì hai object cùng namespace hoặc cùng label. Deployment/ReplicaSet/Pod và Job/Pod là các quan hệ thường gặp, nhưng cần đọc metadata thật.

Một ConfigMap được Pod tham chiếu không mặc nhiên trở thành owner của Pod. Xóa ConfigMap không có cùng ý nghĩa với xóa một Job là owner của Pod. Kiểm tra quan hệ cụ thể trước khi chọn propagation.

Argo CD tracking và Kubernetes ownerReferences cũng khác nhau. Tracking giúp gắn resource với Application; ownerReferences phục vụ quan hệ sở hữu của Kubernetes. Cùng xuất hiện trên một object không biến chúng thành một cơ chế.

## 7. So sánh foreground, background và orphan

| Policy | Hành vi ở cấp owner/dependent | Điểm cần kiểm tra |
|---|---|---|
| Foreground | Owner ở trạng thái đang xóa trong lúc xử lý dependent cần chờ theo cơ chế GC | Dependent nào có thể chặn owner, finalizer và quyền quan sát |
| Background | Owner có thể biến mất trước, dependent được dọn ở nền | Dọn phụ thuộc có thực sự hoàn tất sau đó không? |
| Orphan | Xóa owner nhưng giữ dependent theo cơ chế orphan | Ai sẽ quản lý và dọn những object còn lại? |

Foreground không có nghĩa mọi object liên quan về nghiệp vụ đều được tìm thấy và dọn. Các dependent chặn xóa còn phụ thuộc ownerReferences, blockOwnerDeletion và khả năng garbage collector quan sát chúng. Kubernetes mô tả các giới hạn này trong [Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

Background không có nghĩa bỏ qua finalizer hoặc bảo đảm mọi dependent biến mất ngay khi owner không còn. Orphan cũng không tự chuyển quyền quản lý cho Application mới hay tạo controller thay thế.

Hai policy foreground/background có thể cho kết quả cuối giống nhau trong một lab nhỏ: owner và Pod đều đã mất khi bạn chạy lệnh get. Muốn phân biệt tiến trình, cần quan sát từ trước lúc xóa, thay vì chỉ chụp trạng thái cuối.

## 8. Finalizer và deletionTimestamp cần được giải thích riêng

Một request xóa có thể được API chấp nhận nhưng object còn hiển thị với `metadata.deletionTimestamp`. Finalizer cho phép controller hoàn tất điều kiện dọn dẹp trước khi API loại object hoàn toàn.

```sh
kubectl --context lab-cluster -n pruning-lab get job example -o yaml
```

Khi điều tra, đọc deletionTimestamp, finalizers và ownerReferences của owner/dependent. Không xóa finalizer chỉ vì operation đang chờ; phải biết controller nào chịu trách nhiệm và công việc nào còn chưa hoàn tất. Xem [Kubernetes Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

Tắt auto-prune hoặc đổi propagation sau khi delete đã được gửi không đủ để kết luận request cũ đã được hủy. Một object đã vào quá trình xóa không được khôi phục nguyên trạng chỉ bằng cách thêm lại YAML.

Nếu phải tạo lại cùng tên, object mới có thể có UID khác và không khôi phục dữ liệu hay tác động bên ngoài đã bị dọn. Với storage/operator, đánh giá chính sách và dữ liệu theo hợp đồng thật của chúng.

## 9. Không nhầm với xóa Application hoặc retention

Prune trong bài diễn ra khi Application vẫn tồn tại và một số resource không còn trong target. Xóa Application có cascade/finalizer là luồng riêng; propagation của prune không tự cấu hình toàn bộ hành vi xóa Application.

Tương tự, `PruneLast=true` không thay `Prune=false`, `Prune=confirm` hoặc các lựa chọn giữ resource khi xóa Application. Chúng giải quyết thời điểm, quyền thực hiện và vòng đời khác nhau.

Orphan cũng không phải backup. Một Pod còn lại sau khi Job bị xóa có thể hết người quản lý; nếu đang chạy, nó vẫn có thể dùng tài nguyên hoặc tạo tác động. Nếu chỉ còn dữ liệu trong một object, vẫn cần nơi chịu trách nhiệm cho vòng đời của nó.

Không dùng orphan như cách “an toàn hơn” mà không có kế hoạch cho dependent. Nếu mục tiêu là bàn giao, phải thiết kế bên nhận, ownership và kiểm chứng riêng.

## 10. Chuẩn bị một cấu hình có thể review

Trước operation prune, ghi rõ:

1. Application, project, server/context và destination.
2. Revision cùng tập resource bị loại khỏi target.
3. Policy cho phép prune và các ngoại lệ giữ/xác nhận.
4. PruneLast áp dụng toàn Application hay một resource cụ thể.
5. Propagation được chọn và ownerReferences thực tế.
6. Điều kiện health/gate trước khi tới wave cuối.
7. Cách xác nhận owner và dependent sau operation.

Xem manifest đã render, diff và live resource trước khi thao tác. Một lần đổi tên Job có thể tạo Job mới và prune Job cũ; đó khác với việc cập nhật một ConfigMap giữ nguyên tên.

Nếu Application được quản lý bởi ApplicationSet hoặc một Application cha, sửa tùy chọn ở nguồn chính sách phù hợp rồi đọc lại cấu hình live. Không dựa vào một chỉnh sửa UI có thể bị ghi lại.

Bài thực hành dùng đồng bộ thủ công để tách rõ thời điểm và phạm vi. Không chạy hàng loạt theo selector trong lúc đang học propagation.

## 11. Lab phần A: chờ Job Complete rồi mới prune ConfigMap

### Điều kiện chuẩn bị

Application lab tên `pruning-lab` đã tồn tại, trỏ tới thư mục Git `labs/pruning-order`, destination namespace `pruning-lab` đã tạo. Application dùng đồng bộ thủ công, không có hook hoặc automation khác tạo/xóa các object của bài.

Context `lab-argocd` và `lab-cluster` là tên minh họa cần thay bằng giá trị thật. Lab chỉ dùng ConfigMap và Job có Pod chứa lệnh đơn giản, không dùng dữ liệu quan trọng.

Cấu hình Application:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - PruneLast=true
      - PrunePropagationPolicy=foreground
```

Giữ automated sync tắt, không thêm Force/Replace. Cập nhật qua nơi quản lý Application rồi xác nhận cấu hình live.

### Bước 1: tạo trạng thái nền với hai ConfigMap

Tạo `keep.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: pruning-keep
data:
  release: baseline
```

Tạo `old.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: pruning-old
data:
  purpose: observe-prune-timing
```

Commit/push A, kiểm tra manifest/destination rồi sync. Xác nhận cả hai ConfigMap tồn tại trong namespace lab.

### Bước 2: thay target bằng một Job mới và bỏ ConfigMap cũ

Giữ `keep.yaml`, bỏ `old.yaml` khỏi Git và thêm `gate-job.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: pruning-readiness-gate
  annotations:
    argocd.argoproj.io/sync-wave: "0"
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 180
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
        - name: gate
          image: busybox:1.37
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "lab gate started"
              sleep 45
              echo "lab gate completed"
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

Đây là Job thường, không có annotation hook. Nó mô phỏng một điều kiện hoàn thành trong phase Sync; không kiểm tra ứng dụng thật. Image cần có `/bin/sh`; dùng mirror/digest đã chuẩn bị nếu môi trường yêu cầu.

Commit/push B. Trước operation, xem diff để xác nhận chỉ ConfigMap lab cũ cần prune và Job mới cần tạo. Nếu có object ngoài dự kiến, dừng thiết kế lượt thử để điều tra phạm vi.

### Bước 3: khởi tạo operation rồi quan sát trong lúc gate chạy

```sh
argocd app get pruning-lab --argocd-context lab-argocd --refresh
argocd app diff pruning-lab --argocd-context lab-argocd
argocd app sync pruning-lab --argocd-context lab-argocd --prune --async
```

`--async` để CLI không giữ terminal chờ toàn bộ operation, giúp quan sát tiếp. Nó không có nghĩa operation đã hoàn tất.

Trong khi Job chưa Complete:

```sh
argocd app get pruning-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n pruning-lab get job pruning-readiness-gate -o yaml
kubectl --context lab-cluster -n pruning-lab get configmap pruning-old
```

Kỳ vọng ConfigMap cũ vẫn còn khi gate đang được xử lý và operation chưa tới wave prune. Nếu Job chưa chạy vì image/scheduling/policy, ghi rõ nguyên nhân đó; đừng nhầm nó với thời gian sleep cố ý.

### Bước 4: quan sát sau khi gate hoàn thành

```sh
kubectl --context lab-cluster -n pruning-lab wait --for=condition=Complete --timeout=180s job/pruning-readiness-gate
argocd app get pruning-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n pruning-lab get configmap pruning-old
kubectl --context lab-cluster -n pruning-lab get configmap pruning-keep
```

Sau khi operation xử lý prune xong, `pruning-old` cần không còn, còn `pruning-keep` vẫn tồn tại. Phân biệt `NotFound` của object với lỗi kết nối/forbidden khi diễn giải đầu ra.

Nếu không kịp quan sát trước khi Job hoàn thành, trạng thái cuối chưa đủ chứng minh thứ tự. Thử một lượt mới có tên Job riêng và thời gian quan sát phù hợp, thay vì khẳng định từ trí nhớ.

Không sửa Pod template của Job cũ tùy tiện để chạy lại: Job có vòng đời và các field immutable cần được tôn trọng. Một lượt thử mới nên có định danh rõ và diff đã kiểm tra.

## 12. Lab phần B: so sánh propagation qua Job và Pod

### Vì sao không chỉ dùng ConfigMap?

ConfigMap của phần A không có dependent theo ownerReferences trong bài. Đổi foreground sang background trên nó không cho thấy rõ sự khác biệt dọn Pod. Phần này dùng Job đã hoàn thành và Pod do Job tạo để quan sát quan hệ owner/dependent.

Thực hiện từng policy trong một lượt riêng với tên Job mới, chẳng hạn `gc-foreground-demo`, `gc-background-demo` và `gc-orphan-demo`. Không gom cả ba vào một operation rồi đổi policy giữa chừng.

### Bước 1: tạo một Job thường cho lượt thử

Dùng cấu trúc Job của phần A, đổi tên theo lượt và đổi script thành:

```yaml
args:
  - |
    echo "garbage collection lab pod"
    exit 0
```

Không khai báo TTL hoặc hook-delete-policy. Job là resource thường trong Git để Argo CD quản lý; Pod hoàn thành cần còn đủ lâu để quan sát.

Giữ một ConfigMap keep trong target, commit/push và sync. Chờ Job Complete, sau đó lấy Job/Pod:

```sh
kubectl --context lab-cluster -n pruning-lab get jobs,pods
kubectl --context lab-cluster -n pruning-lab get job gc-foreground-demo -o yaml
kubectl --context lab-cluster -n pruning-lab get pods -l batch.kubernetes.io/job-name=gc-foreground-demo -o yaml
```

Thay tên theo lượt. Kiểm tra label thực tế của Pod nếu phiên bản môi trường dùng nhãn khác. Ghi lại tên/UID của Job, tên/UID Pod và ownerReferences của Pod trỏ tới đúng UID Job.

### Bước 2: đặt propagation cho lượt trước khi bỏ Job khỏi nguồn

Với lượt foreground:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - PruneLast=true
      - PrunePropagationPolicy=foreground
```

Hai lượt sau thay giá trị bằng `background` hoặc `orphan`. Xác nhận policy live đã đúng, rồi mới bỏ file manifest Job tương ứng khỏi nguồn.

Mỗi lần, kiểm tra diff chỉ chọn Job lab dự định xóa. Giữ các resource khác nguyên trạng để không nhầm kết quả với một thay đổi release khác.

### Bước 3: quan sát từ trước khi gửi prune

Nếu muốn thấy tiến trình, mở quan sát Job/Pod ở terminal khác trước khi sync. Có thể dùng watch theo phạm vi lab:

```sh
kubectl --context lab-cluster -n pruning-lab get jobs,pods --watch
```

Sau commit bỏ Job, chạy manual sync có prune cho đúng Application. Đọc operation và truy vấn trực tiếp theo tên Pod đã ghi, không chỉ theo label sau khi owner biến mất.

Kỳ vọng chung:

| Lượt | Owner Job | Pod dependent |
|---|---|---|
| Foreground | Được xử lý xóa theo luồng foreground | Được dọn theo quan hệ phụ thuộc phù hợp |
| Background | Có thể biến mất trước tiến trình dọn nền | Được dọn sau đó theo GC, cần quan sát đến kết quả |
| Orphan | Bị xóa theo policy | Có thể được giữ lại, cần kiểm tra ownerReferences sau đó |

Trong một cluster nhanh, foreground/background có thể kết thúc trước lần get tiếp theo. Ghi đúng rằng đã quan sát kết quả cuối, không biến nó thành bằng chứng về thứ tự chi tiết chưa ghi nhận.

Với orphan, Pod còn lại không tự trở thành resource được một Application mới quản lý. Nó cần kế hoạch dọn hoặc bàn giao riêng. Lượt này dùng Pod đã hoàn thành để không cố ý để một tác vụ chạy không giới hạn.

### Bước 4: dọn đúng phạm vi đã biết

Ghi lại những Pod orphan của lượt lab bằng tên và UID. Nếu cần dọn, chỉ xử lý chính những object đã xác nhận của bài theo quy trình lab, không dùng lệnh xóa tất cả Pod trong namespace dùng chung.

Không xóa namespace hoặc Application để thay cho việc hiểu propagation. Những thao tác đó có thể đi qua một luồng vòng đời khác và làm mất bằng chứng của thí nghiệm.

Cơ chế quan sát/xóa owner và dependent được trình bày trong [Use Cascading Deletion in a Cluster](https://kubernetes.io/docs/tasks/administer-cluster/use-cascading-deletion/). Bài này sử dụng Argo CD prune để gửi request xóa; lệnh kubectl quan sát không thay thế operation đó.

## 13. Khi operation chờ hoặc kết quả khác dự kiến

| Hiện tượng | Hướng kiểm tra |
|---|---|
| Prune chưa bắt đầu | Resource/wave trước còn chờ health, Job chưa Complete, operation sai revision hoặc không cho phép prune |
| Prune bị bỏ qua | `Prune=false`, tập target vẫn còn resource, hoặc resource không thuộc tracking mong muốn |
| Chờ xác nhận | `Prune=confirm` và phạm vi ứng viên đang chờ |
| Owner còn ở Terminating | Deletion timestamp, finalizer, dependent chặn và controller liên quan |
| Owner mất nhưng Pod còn | Background đang dọn, orphan được chọn hoặc quan hệ ownership khác dự kiến |
| Pod bị tạo lại | Một controller/owner khác hoặc nguồn vẫn còn tạo tác vụ đó |
| Sync thành công nhưng còn object ngoài ý định | Kiểm tra trực tiếp dependent, propagation và nguồn quản lý khác |

Không lấy một dòng “pruned” làm bằng chứng mọi tài nguyên ngoài cluster đã dọn xong. Request, owner lifecycle, dependent lifecycle và tác động bên ngoài cần được kiểm tra theo contract riêng.

Nếu gate đang lỗi, sửa nguyên nhân. Đừng tắt PruneLast chỉ để resource cũ bị xóa cho operation kết thúc mà chưa đánh giá trạng thái mới có dùng được không.

Nếu đã có delete request ngoài ý định, kiểm tra object thật và những tác động đã xảy ra. Thêm lại manifest hoặc tắt policy không phải phép hoàn tác tổng quát cho việc xóa.

## 14. Chọn policy theo vòng đời thay vì theo tốc độ màn hình

Foreground phù hợp khi cần theo dõi quá trình dọn dependent gắn với owner, nhưng có thể làm lộ những finalizer/dependency cần xử lý. Background phù hợp với luồng chấp nhận dọn nền và có cách xác minh kết quả sau đó. Orphan chỉ phù hợp khi giữ dependent là một phần thiết kế đã hiểu và có người quản lý tiếp.

Không chọn background chỉ để owner biến mất nhanh khỏi UI. Không chọn orphan để tránh đọc một lỗi dọn dẹp. Không thêm PruneLast như một cam kết giữ dữ liệu khi thực tế không có backup hoặc quy trình khôi phục.

Một biên bản ngắn nên ghi resource bị prune, revision, điều kiện gate, policy truyền xuống, owner/dependent trước và sau, cùng những việc còn phải dọn. Nếu có finalizer, ghi controller và lý do chờ thay vì chỉ ghi “Argo CD bị treo”.

Sau khi thay đổi cấu trúc ứng dụng, review lại policy. Một resource trước đây không có dependent có thể được operator hoặc controller mới tạo thêm quan hệ vòng đời, làm tác động xóa khác với lần triển khai trước.

## 15. Câu hỏi tự kiểm tra

1. PruneLast và PrunePropagationPolicy trả lời hai câu hỏi nào khác nhau?
2. Bật PruneLast có tự bật quyền prune của manual/automated operation không?
3. Vì sao không nên giả định PruneLast sẽ chờ PostSync smoke test thành công?
4. Một Pod tham chiếu ConfigMap có mặc nhiên là dependent theo ownerReferences của ConfigMap đó không?
5. Foreground/background khác nhau ở tiến trình nào, và vì sao ảnh chụp cuối có thể giống nhau?
6. Sau orphan, ai chịu trách nhiệm cho Pod còn lại?
7. DeletionTimestamp chứng minh điều gì và chưa chứng minh điều gì?
8. Vì sao không nên gỡ finalizer hoặc tắt PruneLast chỉ để operation hết chờ?

Kiểm soát pruning cần nối được thứ tự triển khai, điều kiện health, request xóa và quan hệ dependent. Hai tùy chọn trong bài hỗ trợ những phần khác nhau của chuỗi đó; giá trị của chúng nằm ở một quy trình có đầu vào và bằng chứng rõ ràng.