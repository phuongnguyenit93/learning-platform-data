# Thiết lập retry, backoff và hành vi khi revision mới xuất hiện

## 1. Retry giải quyết lỗi tạm thời, không thay thế việc sửa nguyên nhân

Một sync operation có thể thất bại vì Kubernetes API tạm thời không đáp ứng, dependency chưa sẵn sàng, resource bị từ chối hoặc hook kiểm tra báo lỗi. Argo CD có thể thử lại theo chính sách đã cấu hình, thay vì yêu cầu người vận hành bấm Sync ngay sau từng lần thất bại.

Tuy nhiên, chạy lại một manifest sai không làm manifest đó đúng. Nếu hook luôn kết thúc bằng `exit 1`, tăng số lần retry chỉ lặp lại cùng lỗi. Chính sách tốt phải xác định số lần thử, khoảng chờ, cách chọn đầu vào và điều kiện chuyển sang xử lý của con người.

Một câu hỏi đặc biệt quan trọng là: trong lúc operation đang chờ thử lại, Git xuất hiện revision mới thì lần thử tiếp theo dùng revision ban đầu hay revision mới nhất theo nguồn? Câu trả lời liên quan tới `spec.syncPolicy.retry.refresh` và cần được phân biệt với việc bắt đầu một automated sync mới.

Sau bài học, bạn cần đọc được cấu hình retry, giải thích lịch backoff, truy vết revision của từng lần thử và thiết kế một thử nghiệm để kiểm chứng hành vi của phiên bản Argo CD đang chạy.

## 2. Bốn cơ chế thường bị nhầm là “tự thử lại”

| Cơ chế | Đơn vị được xử lý | Ví dụ |
|---|---|---|
| Retry của sync operation | Lần thử đạt trạng thái đích trong operation Argo CD | Thử lại sau hook thất bại theo retry policy |
| Automated sync mới | Một operation được khởi tạo khi trạng thái và chính sách cho phép | Git có revision mới chứa phần sửa |
| Self-heal | Đưa drift từ cluster về trạng thái mong muốn theo chính sách | Live field bị sửa ngoài Git sau một lần triển khai thành công |
| Retry bên trong workload | Container, Pod, Job hoặc request của ứng dụng | Job controller tạo Pod thay thế hoặc chương trình tự gọi lại API |

Retry policy không phải lịch polling Git. Backoff của operation cũng không phải thời gian rollout của Deployment, thời gian chờ CLI hoặc cơ chế retry của Kubernetes Job.

Argo CD còn có quy tắc tránh tự tạo operation lặp vô hạn cho cùng revision và tham số đã thử. Vì vậy, một Application còn `OutOfSync` sau khi hết retry không đồng nghĩa controller sẽ bắt đầu lại từ đầu sau mỗi lần refresh. Các nguyên tắc automated sync và retry được mô tả trong [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Cần xác định đúng cơ chế trước khi sửa cấu hình. Tăng retry-limit không giúp Argo CD phát hiện Git nhanh hơn; bật self-heal không phải cách chung để bỏ qua kết quả operation lỗi.

## 3. Cấu hình đầy đủ và đúng cấp YAML

Ví dụ một phần Application:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: false
      allowEmpty: false
    retry:
      limit: 4
      refresh: false
      backoff:
        duration: 10s
        factor: 2
        maxDuration: 1m
```

`retry` nằm cùng cấp với `automated` dưới `syncPolicy`, không nằm bên trong `automated`. `automated` quyết định chính sách khởi tạo đồng bộ tự động; `retry` mô tả cách thử lại operation khi lỗi.

Đoạn trên không phải Application đầy đủ. Giữ nguyên cấu hình source, destination, project và các field liên quan. Nếu Application được sinh bởi ApplicationSet hoặc được một Application cha quản lý, sửa ở template/nguồn quản lý phù hợp rồi xác nhận cấu hình live.

Các field chính:

- `limit`: số lần retry tối đa sau lần thử ban đầu.
- `refresh`: có giải quyết lại revision theo nguồn cho lần retry hay giữ đầu vào revision ban đầu.
- `backoff.duration`: khoảng chờ cơ sở.
- `backoff.factor`: hệ số tăng khoảng chờ.
- `backoff.maxDuration`: trần cho một khoảng chờ theo chiến lược backoff.

Cấu trúc cấu hình và ví dụ các field được trình bày trong [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/). Kiểm tra CRD và tài liệu đúng phiên bản khi đưa cấu hình vào hệ thống hiện có.

## 4. Hiểu `limit`: lần chạy đầu khác lần retry

Nếu `limit: 3`, một operation có thể có lần thử đầu và tối đa ba lần retry, khi điều kiện retry còn được đáp ứng. Không có nghĩa operation luôn chạy đúng bốn lần: nó có thể thành công sớm, bị terminate hoặc gặp điều kiện khiến luồng không tiếp tục.

| Giá trị limit | Ý nghĩa cần hiểu |
|---|---|
| `0` | Không thực hiện retry theo strategy đó |
| Số nguyên dương | Giới hạn số lần retry |
| `-1` | Cho phép retry không giới hạn theo cơ chế được hỗ trợ |

Không mặc định “không khai báo retry” giống `limit: 0`. Tài liệu hiện hành mô tả automated sync có mặc định thử lại; muốn kiểm soát hành vi, khai báo rõ policy và đọc retry strategy thực tế của operation.

Cũng tránh thêm một object `retry` chỉ có `refresh: true` rồi hy vọng các giá trị số luôn giữ mặc định mong muốn. Trong cấu trúc API v3.6.3, `Limit` là số nguyên và `0` nghĩa không retry; controller sử dụng strategy được khai báo khi nó tồn tại. Một cấu hình rõ ràng nên bao gồm `limit` cùng các trường mà quy trình dựa vào. Xem [RetryStrategy trong mã nguồn v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/pkg/apis/application/v1alpha1/types.go).

Dùng retry không giới hạn chỉ khi đã đánh giá tác vụ có thể lặp, khả năng quan sát và điều kiện dừng. Một tác vụ gọi hệ thống bên ngoài có thể tạo nhiều tác động dù mỗi lần operation vẫn báo lỗi.

## 5. Backoff là khoảng chờ giữa các lần thử

Với mô hình exponential backoff, khoảng chờ tăng theo hệ số rồi dừng tăng khi chạm trần. Ví dụ cơ sở `10s`, hệ số `2`, trần `1m` cho chuỗi giá trị tham khảo:

| Vị trí trong chuỗi backoff | Khoảng chờ tính theo mô hình |
|---|---|
| Đầu tiên | 10 giây |
| Tiếp theo | 20 giây |
| Tiếp theo | 40 giây |
| Sau đó | 60 giây |
| Các bước sau nếu còn retry | 60 giây mỗi khoảng |

Đây là cách hiểu cấu hình, không phải lịch cam kết operation bắt đầu đúng từng giây. Thời gian của lần thử, hàng đợi controller, cập nhật trạng thái, các điều kiện vận hành và chi tiết triển khai phiên bản ảnh hưởng thời điểm thực tế. Hãy đối chiếu message/timestamp thay vì chỉ dùng đồng hồ bấm giờ để kết luận cấu hình sai.

`maxDuration` không phải tổng thời gian tối đa của operation. Với nhiều lần thử, tổng thời gian còn bao gồm tất cả khoảng chờ và thời lượng xử lý từng lần. Timeout ở cấp controller, hook hoặc máy khách là các giới hạn khác, cần đọc riêng.

Khi chọn giá trị, cân bằng thời gian phục hồi với áp lực lên API và dependency. Retry quá dày có thể làm một dịch vụ đang quá tải khó phục hồi. Retry quá thưa có thể làm quy trình phát hành chờ lâu sau khi dependency đã sẵn sàng.

Trong bài lab, có thể dùng `factor: 1` để giữ khoảng chờ cố định và dễ quan sát. Điều đó là lựa chọn của thử nghiệm, không phải yêu cầu phải bỏ exponential backoff trong hệ thống thật.

## 6. `refresh: false`: giữ revision của chuỗi thử hiện tại

Giả sử Application theo branch `main`. Operation bắt đầu ở commit A rồi thất bại. Trong lúc chờ retry, commit B được push vào `main`.

Với `retry.refresh: false`, các lần thử lại của operation hiện tại giữ đầu vào revision đã chọn ban đầu theo cơ chế retry. Thay đổi mới ở B không mặc nhiên được dùng chỉ vì màn hình so sánh Application đã nhìn thấy B.

| Thông tin | Giá trị có thể thấy khi B đã xuất hiện |
|---|---|
| `spec.source.targetRevision` | Vẫn là `main` |
| Revision so sánh hiện tại | Có thể đã là B |
| Revision của operation đang retry | Vẫn A theo đầu vào của chuỗi thử |
| Live resource | Phải kiểm tra riêng; có thể ở trạng thái đã thay đổi một phần |

Điều này phù hợp khi cần thử lại chính đầu vào đã duyệt sau một lỗi môi trường tạm thời. Nó cũng có nghĩa commit sửa lỗi ở B chưa giúp chuỗi retry đang dùng A.

Sau khi operation kết thúc, controller có thể khởi tạo operation mới cho B nếu trạng thái và chính sách cho phép. Đó là một automated sync mới, không phải bằng chứng operation A đã tự chuyển revision. Hãy so sánh thời điểm bắt đầu, revision, retry count và message để phân biệt.

Đừng chỉ nhìn trạng thái cuối cùng “đã tới B” rồi kết luận `refresh: false` không có tác dụng. Kết quả cuối có thể được tạo bởi hai operation khác nhau.

## 7. `refresh: true`: giải quyết lại revision trong lúc retry

Với `retry.refresh: true`, Argo CD có thể sử dụng revision mới nhất theo cấu hình nguồn cho lần thử tiếp theo. Trong ví dụ branch `main`, điều đó cho phép commit B chứa phần sửa được lấy trong chuỗi retry đang diễn ra.

Trong mã nguồn controller v3.6.3, khi bắt đầu retry có bật refresh, revision được giữ trong sync request được xóa để giải quyết lại theo nguồn. Vì thế, đầu vào có thể thay đổi mà operation vẫn thuộc chuỗi retry hiện tại. Chi tiết này được thể hiện trong [controller/appcontroller.go tại v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/controller/appcontroller.go).

Không diễn giải “latest” thành chọn một nguồn hoàn toàn khác hoặc bỏ qua cấu hình đang theo dõi:

- Nếu targetRevision là một commit SHA cố định, giải quyết lại vẫn có thể ra cùng commit đó.
- Nếu targetRevision là branch, branch có thể tiến tới commit mới.
- Với chart, quy tắc targetRevision/chart version quyết định đầu vào được chọn.
- Với nhiều source, cần xác minh revision thực tế của từng nguồn.

Refresh không bảo đảm commit mới nhất là một phần sửa được duyệt. Branch có thể nhận thêm thay đổi không liên quan. Khi đầu vào có thể đổi giữa các lần thử, quy trình phê duyệt, kiểm tra và biên bản cần phù hợp với chính sách đó.

Cũng không mặc định có revision mới là operation hiện tại bị hủy ngay hoặc retry count được reset về không. Theo dõi giới hạn và trạng thái thực tế; lựa chọn refresh giải quyết câu hỏi đầu vào, không biến retry thành một hàng đợi phát hành không giới hạn.

## 8. Chọn chính sách theo yêu cầu phát hành

| Yêu cầu | Cách cân nhắc |
|---|---|
| Muốn thử lại đúng artifact đã duyệt | Pin đầu vào phù hợp và không dựa vào nguồn di chuyển trong lúc retry |
| Muốn nhận bản sửa mới trên branch khi đang retry | Đánh giá refresh, quyền merge và kiểm tra đầu vào mới |
| Có dependency tạm thời chưa sẵn sàng | Retry hữu hạn với backoff phù hợp, giữ khả năng chẩn đoán |
| Manifest hoặc hook sai logic | Sửa nguyên nhân, không chỉ tăng số lần thử |
| Có migration hoặc gọi API tạo tác động | Xác nhận tính lặp an toàn và cơ chế chống tác động trùng |
| Nhiều source thay đổi độc lập | Ghi lại tập revision; không giả định có một commit chung cho mọi nguồn |

Một thiết kế có thể dùng branch được kiểm soát, nơi mỗi commit đủ điều kiện triển khai; thiết kế khác yêu cầu artifact cụ thể được phê duyệt riêng. Không có một giá trị refresh phù hợp cho mọi mô hình.

Dù chọn cách nào, phải biết tác vụ nào có thể chạy lại. Một hook đã ghi dữ liệu rồi mới lỗi có thể để lại trạng thái dở dang. Retry không đưa hệ thống về ảnh chụp trước operation và không tự hoàn tác dữ liệu.

Nếu giới hạn đã hết, cần chẩn đoán, sửa nguồn hoặc điều kiện môi trường rồi chọn bước vận hành tiếp theo. Không dùng một shell loop gọi Sync liên tục để vô hiệu hóa toàn bộ ý nghĩa của giới hạn.

## 9. Cấu hình qua CLI và phân biệt hai nhóm cờ

Với một Application lab độc lập được quản lý trực tiếp, có thể cấu hình policy bằng:

```sh
argocd app set retry-policy-lab --argocd-context lab-argocd --sync-policy automated --sync-retry-limit 3 --sync-retry-backoff-duration 10s --sync-retry-backoff-factor 2 --sync-retry-backoff-max-duration 1m --sync-retry-refresh
```

Lệnh này sửa cấu hình Application, có thể khiến automated sync hoạt động. Chỉ chạy sau khi kiểm tra nguồn, đích và tác động. Nếu cấu hình được quản lý trong Git/ApplicationSet, cập nhật nguồn quản lý đó để tránh bị ghi lại.

Các cờ `--sync-retry-*` thuộc `argocd app set` được mô tả trong [tham chiếu lệnh set](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/). Sau cập nhật, đọc lại `spec.syncPolicy.retry` và automated policy thay vì cho rằng lệnh không báo lỗi là đủ.

Ngược lại, lệnh `argocd app sync` có nhóm cờ như `--retry-limit`, `--retry-backoff-duration`, `--retry-backoff-factor`, `--retry-backoff-max-duration` và `--retry-refresh` cho yêu cầu sync. Không sao chép tên cờ giữa hai nhóm hoặc coi việc truyền cờ cho một operation là đã chỉnh nguồn policy lâu dài. Xem [tham chiếu lệnh sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Khi cần tắt refresh hoặc retry rõ ràng trong cấu hình khai báo, đặt giá trị tương ứng như `refresh: false` hoặc `limit: 0`, đồng thời giữ những field khác theo mục tiêu. Nếu dùng CLI, kiểm tra cú pháp bool và hành vi phiên bản đang chạy trước khi áp dụng.

## 10. Quan sát retry và revision ở đúng nơi

Các lệnh cơ bản:

```sh
argocd app get retry-policy-lab --argocd-context lab-argocd --show-operation
argocd app get retry-policy-lab --argocd-context lab-argocd -o yaml
```

Trong YAML, những thông tin cần đối chiếu gồm:

| Vị trí/thông tin | Mục đích |
|---|---|
| `spec.syncPolicy.retry` | Policy hiện tại của Application |
| `status.operationState.operation.retry` | Strategy được lưu trong operation đang xem |
| `status.operationState.startedAt` | Nhận diện thời điểm bắt đầu operation |
| `status.operationState.retryCount` | Theo dõi số lần retry theo trạng thái controller |
| `status.operationState.phase` và `message` | Đang chạy, chờ retry hay đã kết thúc, cùng lý do |
| `status.operationState.syncResult.revision` | Revision đã được giải quyết cho kết quả sync khi thông tin tồn tại |
| `status.sync.revision` | Revision của lần so sánh Application, không mặc nhiên là revision operation cũ |

Với nhiều source, kiểm tra các trường revision dạng danh sách và nguồn tương ứng. Không chọn một phần tử bất kỳ rồi dùng nó làm định danh toàn release.

Trong lúc controller chuẩn bị retry, một số kết quả của lần trước có thể được thay thế hoặc tạm chưa có. Lưu snapshot và timestamp khi điều tra; không coi object trạng thái hiện tại là lịch sử bất biến của mọi lần thử.

Message có thể cho thấy operation đang chờ lần retry tiếp theo dù phase tổng thể vẫn đang chạy. Hãy đọc cả nội dung và thời điểm, không chỉ một từ `Running` hoặc số lần retry.

Lệnh `app get` hỗ trợ xem operation, YAML và refresh theo [tham chiếu chính thức](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/). Refresh dữ liệu để quan sát không phải một yêu cầu tạo operation mới.

## 11. Các lớp thời gian và retry cần tách riêng

| Cấu hình hoặc giới hạn | Điều nó chi phối |
|---|---|
| Reconciliation/polling Git | Khi nào nguồn và trạng thái được cập nhật để so sánh |
| Backoff của Argo CD | Khoảng chờ giữa lần thử của operation |
| Timeout của operation/controller | Giới hạn operation theo cấu hình hệ thống |
| `activeDeadlineSeconds` của Job | Thời gian hoạt động của Job |
| `backoffLimit` của Job | Số lần thử Pod theo Job controller |
| Timeout máy khách CLI | Máy khách chờ kết quả trong bao lâu |
| Retry trong chương trình | Request hoặc tác vụ mà ứng dụng tự gọi lại |

Hết thời gian chờ ở terminal không chứng minh controller đã dừng. Đọc operation từ server trước khi chạy lại. Ngược lại, Job đã thất bại là bằng chứng ở lớp workload cần được điều tra riêng.

Nếu chương trình bên trong Job tự thử năm lần, Job controller tạo nhiều Pod và Argo CD lại retry hook, tổng số lần gọi ra ngoài có thể lớn hơn số retry của Argo CD. Kubernetes cũng yêu cầu chương trình Job xử lý được khả năng chạy lại; không có bảo đảm chung “chỉ chạy một lần”. Xem [Kubernetes Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

Chính sách dừng cần rõ khi lỗi kéo dài. Nếu phải terminate operation, dùng luồng vận hành phù hợp rồi kiểm tra tác vụ đã được tạo. Terminate không phải rollback các tác động trước đó.

## 12. Bài thực hành: phân biệt revision giữ nguyên và revision được refresh

### Điều kiện chuẩn bị

Application `retry-policy-lab` đã tồn tại, trỏ tới thư mục Git `labs/retry-policy` trên một branch lab riêng. Destination namespace cùng tên đã được tạo. Application không quản lý tài nguyên có dữ liệu quan trọng, không có automation bên ngoài liên tục sửa những resource của bài.

Argo CD context `lab-argocd` và Kubernetes context `lab-cluster` là tên minh họa. Thay bằng context thật và chỉ thao tác ở môi trường lab đã chuẩn bị. Những commit trong bài có thể tự được triển khai khi automated sync hoạt động.

Chọn khoảng chờ đủ để quan sát và push bản sửa trong lúc operation chưa hết retry. Nếu hệ thống có timeout operation ngắn, điều chỉnh thiết kế lab trong phạm vi được quản lý; không đổi cấu hình toàn hệ thống chỉ để làm bài.

### Bước 1: khai báo policy có giới hạn

Trong cấu hình quản lý Application lab, đặt:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: false
      allowEmpty: false
    retry:
      limit: 2
      refresh: false
      backoff:
        duration: 1m
        factor: 1
        maxDuration: 1m
```

Khoảng chờ cố định được dùng để dễ quan sát. Kiểm tra policy live đã nhận giá trị trước khi tạo revision thử lỗi. Lưu ý policy trên Application và strategy đã chụp vào một operation đang chạy có thể khác nếu bạn sửa policy giữa chừng; vì vậy chỉ đổi policy khi lượt trước đã kết thúc.

### Bước 2: chuẩn bị revision A thành công

Tạo `configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: retry-policy-demo
data:
  release: release-a
```

Tạo `pre-sync-check.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: retry-policy-check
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
        - name: check
          image: busybox:1.37
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "revision A check passed"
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

Image là minh họa cần có `/bin/sh`. Thay bằng mirror/image có digest đã chuẩn bị nếu môi trường yêu cầu. Job không gọi dịch vụ bên ngoài và không dùng Kubernetes API; chỉ ghi log rồi thoát.

Commit/push A, chờ automated sync thành công. Kiểm tra ConfigMap A và Job hoàn thành. Nếu gặp lỗi image, quyền hoặc scheduling, sửa bước nền trước khi tiếp tục; các lỗi đó không phải lỗi cố ý của thí nghiệm.

### Bước 3: tạo revision B thất bại và ghi lại chuỗi retry

Đổi ConfigMap thành `release-b`. Đổi script của hook:

```yaml
args:
  - |
    echo "revision B intentional failure"
    exit 1
```

Commit/push B. Vì ConfigMap đích thay đổi và PreSync thất bại, ứng dụng còn thay đổi cần triển khai. Khi operation bắt đầu retry, ghi lại snapshot:

```sh
argocd app get retry-policy-lab --argocd-context lab-argocd --show-operation
argocd app get retry-policy-lab --argocd-context lab-argocd -o yaml
kubectl --context lab-cluster -n retry-policy-lab get job retry-policy-check -o yaml
kubectl --context lab-cluster -n retry-policy-lab logs job/retry-policy-check
```

Lưu revision B, startedAt, retry strategy, retry count và message cho biết lần thử lỗi/chờ. Không phát một manual sync để hỗ trợ, vì điều đó sẽ thay đổi cơ chế đang quan sát.

### Bước 4: push revision C trong khi B đang chờ, refresh vẫn tắt

Trong nguồn, sửa hook sang `exit 0` với dòng log nhận diện C, đồng thời đổi ConfigMap thành `release-c`. Commit/push C trước khi chuỗi B kết thúc.

Quan sát các lần thử hiện tại. Kỳ vọng chúng vẫn sử dụng đầu vào B theo policy đã chọn, nên script lỗi của B vẫn có thể được chạy lại. Lưu log trước mỗi lần hook bị tạo lại nếu cần so sánh.

Sau khi chuỗi B kết thúc, Argo CD có thể khởi tạo operation mới cho C khi điều kiện cho phép. Nếu cuối cùng ConfigMap tới C, đối chiếu snapshot để xác định có operation mới, thay vì kết luận chuỗi B đã tự đổi đầu vào.

Nếu không kịp push C trong cửa sổ retry, kết quả không chứng minh được khác biệt cần học. Ghi nhận điều kiện thử chưa đạt rồi thiết kế lượt mới với khoảng chờ phù hợp.

### Bước 5: bật refresh cho lượt mới

Chờ operation trước kết thúc và xác nhận trạng thái lab đã ổn định ở C. Cập nhật policy qua nguồn quản lý Application, giữ nguyên limit/backoff và đổi:

```yaml
retry:
  limit: 2
  refresh: true
  backoff:
    duration: 1m
    factor: 1
    maxDuration: 1m
```

Đây là phần `retry` dưới `spec.syncPolicy`, không thay toàn bộ Application bằng đoạn trích. Kiểm tra policy live trước khi tạo lượt tiếp theo.

### Bước 6: tạo D lỗi rồi E sửa trong thời gian chờ

Đổi ConfigMap thành `release-d`, đổi hook thành `exit 1` với dòng log nhận diện D, commit/push D. Khi thấy operation D lỗi và đang chờ retry, lưu snapshot như bước 3.

Trong thời gian chờ, sửa hook thành `exit 0` với dòng log E và ConfigMap thành `release-e`, commit/push E. Không tạo operation thủ công.

Quan sát lần retry tiếp theo. Với nguồn branch đã nhận E và refresh bật, đầu vào mới có thể được giải quyết thành E trong chuỗi retry đó. Xác minh bằng revision sync result, message, thời điểm bắt đầu operation, retry count và log hook E. Không chỉ nhìn revision so sánh hiện tại của Application.

### Bước 7: kiểm chứng kết quả và giải thích

```sh
argocd app get retry-policy-lab --argocd-context lab-argocd --show-operation
argocd app get retry-policy-lab --argocd-context lab-argocd -o yaml
kubectl --context lab-cluster -n retry-policy-lab get configmap retry-policy-demo -o yaml
kubectl --context lab-cluster -n retry-policy-lab get job retry-policy-check -o yaml
kubectl --context lab-cluster -n retry-policy-lab logs job/retry-policy-check
```

Kết quả cần mô tả rõ:

| Lượt thử | Điều cần chứng minh |
|---|---|
| B rồi C, refresh tắt | Chuỗi retry B giữ đầu vào B; C nếu được triển khai sau đó phải được phân biệt là operation mới |
| D rồi E, refresh bật | Revision của lần retry có thể chuyển theo nguồn mới; dùng bằng chứng của chính operation/lần thử |
| Cả hai lượt | ConfigMap live, hook và operation cuối được kiểm tra; không giả định từ màu tổng hợp |

Nếu E chỉ được triển khai bởi một operation mới vì chuỗi D đã hết trước khi nguồn được nhận, ghi đúng điều đó. Một kết quả không đạt điều kiện thời gian là giới hạn của thí nghiệm, không phải bằng chứng refresh vô hiệu.

Job `backoffLimit: 0` giúp hạn chế lớp thử lại bên trong Kubernetes cho lab. Policy `BeforeHookCreation` cho phép tạo lại hook có tên cố định; log/UID của Job cũ có thể bị thay thế. Các phase và hook lifecycle được mô tả trong [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

## 13. Chẩn đoán những kết quả khác dự kiến

| Hiện tượng | Kiểm tra phù hợp |
|---|---|
| Không thấy retry | Limit/strategy thực tế của operation, phase, terminate/timeout và policy có được áp dụng trước operation không? |
| Vẫn chạy script cũ sau commit sửa | Refresh có bật trong operation không, source có pin commit không, revision mới đã được nhận chưa? |
| Revision đổi nhưng không biết có cùng operation | Đối chiếu startedAt, message, retry count và snapshot trước/sau |
| Khoảng chờ không khớp chính xác bảng tính | Thời lượng thử, hàng đợi, timestamp, điều kiện hệ thống và phiên bản |
| Pod chạy nhiều lần hơn retry count | Retry của Job, restartPolicy, chương trình và tác nhân bên ngoài |
| Đổi policy nhưng chuỗi đang chạy không đổi ngay | Strategy đã lưu trong operation và nơi quản lý cấu hình Application |
| Hết retry nhưng Application vẫn OutOfSync | Điều tra nguyên nhân; không giả định autosync sẽ bắt đầu lại vô hạn cùng đầu vào |

Không tăng giới hạn hoặc bật refresh ngay khi chưa đọc lỗi. Nếu một dependency đang từ chối vì quyền, thử lại nhiều hơn không thay thế việc sửa quyền. Nếu hook có tác động dữ liệu, thu thập trạng thái đã thực hiện trước khi cho phép lần chạy tiếp theo.

Khi cần thao tác thủ công sau khi hết retry, chọn revision và phạm vi rõ ràng, tránh hai người cùng gửi operation. Mọi lần xử lý mới cần dựa trên live state, vì các lần lỗi trước có thể đã tạo thay đổi một phần.

## 14. Câu hỏi tự kiểm tra

1. `limit: 3` khác gì tổng số lần operation được thử?
2. Vì sao `maxDuration: 1m` không bảo đảm toàn operation kết thúc trong một phút?
3. Trong khi operation A đang retry, Application đã so sánh tới B. Thông tin đó có đủ để kết luận lần retry dùng B không?
4. Nếu targetRevision là commit SHA cố định, refresh có tự chọn commit sửa ở đầu branch khác không?
5. Tại sao chỉ quan sát trạng thái cuối cùng đã tới C chưa phân biệt được retry refresh với operation autosync mới?
6. Khi Application được ApplicationSet quản lý, cần sửa retry policy ở đâu và xác nhận điều gì?
7. Vì sao phải kiểm tra cả retry của Job và retry trong chương trình khi tác vụ gọi dịch vụ bên ngoài?
8. Những field nào cần lưu để giải thích một lần retry đã dùng đầu vào nào?

Một chính sách retry có thể vận hành được phải cho biết khi nào thử lại, thử bao nhiêu lần, đầu vào có được thay đổi hay không và ai xử lý khi giới hạn đã hết. Bằng chứng operation, revision và live state giúp phân biệt phục hồi đúng nguyên nhân với việc chỉ lặp thêm thao tác.