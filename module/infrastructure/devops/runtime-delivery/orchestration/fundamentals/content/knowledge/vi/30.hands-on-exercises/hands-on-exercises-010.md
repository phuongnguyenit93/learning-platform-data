# Thực hiện tác vụ hữu hạn có thử lại an toàn và lưu kết quả

Kubernetes Job chạy một tác vụ hữu hạn cho tới khi đạt số lần hoàn tất mong muốn. Khi Pod của Job thất bại, Job controller có thể tạo Pod khác để thử lại. Điều đó giúp tác vụ chịu được lỗi tạm thời, nhưng cũng có nghĩa chương trình có thể được thực thi nhiều lần.

Một tác vụ batch an toàn cần nhận diện công việc bằng một mã ổn định, phân biệt lỗi có thể thử lại với lỗi không thể khắc phục, giới hạn số lần thử và lưu kết quả vào nơi tồn tại sau khi Pod kết thúc. Nếu lần chạy đầu đã tạo ra tác động nhưng Pod mất kết nối trước khi báo thành công, lần chạy sau phải nhận ra công việc đó đã được xử lý hoặc có thể lặp lại mà không tạo tác động trùng.

Bài thực hành xây dựng một Kubernetes Job xử lý một mã tác vụ cố định. Job cố ý thất bại ở lần thử đầu tiên để mô phỏng lỗi tạm thời, sau đó retry và ghi kết quả vào PersistentVolumeClaim (PVC). Cuối cùng, xóa rồi tạo lại Job với cùng mã tác vụ để xác nhận kết quả đã lưu được tái sử dụng an toàn.

## 1. Mục tiêu và kiến thức cần dùng

Sau bài thực hành, người học có thể:

- Phân biệt Job với Deployment và CronJob.
- Cấu hình completions, parallelism, backoffLimit, activeDeadlineSeconds và restartPolicy.
- Giải thích vì sao Job có thể thực thi một tác vụ nhiều lần và không tự bảo đảm exactly-once.
- Dùng một task ID ổn định làm idempotency key.
- Lưu kết quả ra PVC để tồn tại qua vòng đời Pod.
- Ghi kết quả theo cách hạn chế file dở dang bằng temporary file và atomic rename.
- Quan sát Pod thất bại, Pod retry, Job condition, log và kết quả cuối.
- Thiết kế retry có giới hạn và tránh lặp tác động nghiệp vụ.

### Luồng thực thi

~~~mermaid
flowchart TD
    A[Job được tạo] --> B[Pod attempt 1]
    B --> C{Kết quả tác vụ}
    C -->|Lỗi tạm thời| D[Ghi dấu lần lỗi mô phỏng]
    D --> E[Pod kết thúc thất bại]
    E --> F[Job controller chờ backoff]
    F --> G[Pod attempt tiếp theo]
    G --> H{Kết quả đã tồn tại?}
    H -->|Chưa| I[Xử lý theo task ID]
    I --> J[Ghi file tạm]
    J --> K[Atomic rename thành kết quả]
    K --> L[Job Complete]
    H -->|Rồi| M[Bỏ qua tác động trùng]
    M --> L
~~~

## 2. Job, Pod và retry hoạt động như thế nào?

Job là API object mô tả một hoặc nhiều lần hoàn tất của tác vụ. Job controller tạo Pod, theo dõi trạng thái và tạo Pod thay thế khi cần cho tới khi đạt số lần hoàn tất hoặc chạm giới hạn thất bại.

| Trường | Ý nghĩa |
| --- | --- |
| completions | Số lần hoàn tất thành công cần đạt |
| parallelism | Số Pod tối đa chạy đồng thời cho Job |
| backoffLimit | Số lần retry thất bại được phép trước khi Job bị đánh dấu Failed |
| activeDeadlineSeconds | Thời gian tối đa Job được phép chạy; áp dụng cho toàn Job |
| restartPolicy | Với Job chỉ dùng Never hoặc OnFailure |
| ttlSecondsAfterFinished | Thời gian giữ Job sau khi Complete/Failed trước khi TTL controller dọn Job và dependent Pods |

Khi dùng restartPolicy Never, container/Pod thất bại sẽ được ghi nhận và Job controller có thể tạo Pod mới. Cách này thuận tiện cho lab vì mỗi lần thử có Pod và log riêng. Với restartPolicy OnFailure, kubelet có thể restart container trong cùng Pod; cần xem cả container restart count và trạng thái Job.

Job controller dùng backoff tăng dần giữa các lần thử. Giới hạn retry giúp ngăn một lỗi kéo dài tạo vòng lặp vô hạn. activeDeadlineSeconds là hàng rào thời gian tổng thể, hữu ích khi chương trình bị treo mà không tự thoát.

### Job không bảo đảm tác vụ chỉ chạy đúng một lần

Trạng thái Job Complete có nghĩa Kubernetes đã quan sát đủ số lần hoàn tất thành công. Nó không chứng minh mọi đoạn mã chỉ được thực thi một lần. Ví dụ:

1. Tác vụ gửi yêu cầu tạo hóa đơn tới hệ thống bên ngoài.
2. Hệ thống bên ngoài tạo hóa đơn thành công.
3. Kết nối bị đứt trước khi Pod nhận phản hồi.
4. Pod thoát lỗi và Job tạo lần thử mới.
5. Nếu lần thử mới tạo hóa đơn mới mà không kiểm tra, khách hàng có thể bị tính hai lần.

Vì vậy, phải thiết kế tác vụ theo ngữ nghĩa at-least-once: một công việc có thể được giao lại, nhưng các lần thực thi cùng một mã công việc không được tạo tác động nghiệp vụ trùng.

## 3. Idempotency key và cách ghi kết quả an toàn

Một thao tác idempotent có thể được thực hiện lặp lại mà kết quả nghiệp vụ cuối cùng vẫn tương đương với thực hiện một lần. Cách phổ biến là gắn một mã ổn định với công việc.

| Thành phần | Ví dụ | Mục đích |
| --- | --- | --- |
| Job name | generate-report | Định danh Kubernetes Job object |
| Pod name | generate-report-xxxxx | Định danh một lần chạy Pod; thay đổi khi retry |
| Task ID | report-2026-12-02-001 | Định danh công việc nghiệp vụ; giữ nguyên qua mọi lần retry |
| Result key | /results/report-2026-12-02-001.json | Vị trí lưu kết quả theo task ID |

Không dùng Pod name, timestamp hiện tại hoặc số lần retry làm idempotency key. Các giá trị đó thay đổi giữa các lần thực thi và có thể tạo ra nhiều bản ghi cho cùng một công việc.

### Mẫu ghi file trong lab

Lab dùng PVC làm nơi lưu kết quả. Chương trình:

1. Kiểm tra file kết quả của task ID đã tồn tại chưa.
2. Nếu đã có, đọc kết quả và kết thúc thành công mà không tạo lại tác động.
3. Nếu chưa có, tạo file tạm trong cùng thư mục.
4. Ghi toàn bộ kết quả xác định trước vào file tạm.
5. Dùng lệnh mv để đổi tên file tạm thành file kết quả.

Rename trong cùng filesystem thường là thao tác nguyên tử ở mức tên file: người đọc thấy file cũ hoặc file hoàn chỉnh, tránh thấy file đang được ghi dở. Điều đó không tự bảo đảm dữ liệu đã được flush bền vững qua sự cố mất điện hoặc lỗi storage; ứng dụng production cần tuân theo yêu cầu fsync/durability của filesystem và backend. Ví dụ này dùng kết quả xác định theo task ID, nên hai lần ghi trùng cũng tạo cùng nội dung.

Đây là kỹ thuật minh họa cho kết quả file trong lab. Với nghiệp vụ thực tế, cần bảo đảm deduplication và side effect được bảo vệ trong cùng transaction hoặc bởi API nhận idempotency key. Một file marker riêng không phải distributed lock đáng tin cậy cho mọi trường hợp node partition hoặc nhiều worker đồng thời.

### Mẫu xử lý trong database

Với database hỗ trợ unique constraint và transaction, có thể dùng task_id làm khóa duy nhất:

~~~sql
BEGIN;

INSERT INTO task_results (task_id, status, result_json)
VALUES ('report-2026-12-02-001', 'completed', '{"total":42}')
ON CONFLICT (task_id) DO NOTHING;

COMMIT;
~~~

Đoạn SQL chỉ minh họa thao tác lưu kết quả có khóa duy nhất. Trong hệ thống thật, phần cập nhật dữ liệu nghiệp vụ và ghi nhận idempotency phải nằm trong cùng transaction hoặc dùng một giao thức nhất quán tương đương. Nếu gọi dịch vụ bên ngoài, truyền cùng idempotency key tới dịch vụ đó nếu API hỗ trợ.

## 4. Chuẩn bị cluster và vùng lưu kết quả

Cần có:

- Kubernetes cluster và kubectl trỏ đúng context.
- Quyền tạo Namespace, PersistentVolumeClaim, Job và đọc Pod logs.
- Một StorageClass mặc định có dynamic provisioning, hoặc biết tên StorageClass mà cluster cung cấp.

Kiểm tra context và storage:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get storageclass
~~~

Nếu cluster không có StorageClass mặc định, hãy bổ sung storageClassName đúng với StorageClass do môi trường cấp trong manifest PVC. Không đoán tên StorageClass.

Tạo thư mục thực hành và lưu manifest PVC thành task-storage.yaml.

## 5. Tạo namespace và PersistentVolumeClaim

PVC lưu kết quả độc lập với Pod và Job. Khi Pod retry hoặc Job bị xóa, PVC vẫn còn vì Job không sở hữu PVC theo quan hệ owner reference.

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: finite-task-lab
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: task-results
  namespace: finite-task-lab
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

Áp dụng và kiểm tra:

~~~bash
kubectl apply -f task-storage.yaml
kubectl get pvc task-results -n finite-task-lab
kubectl describe pvc task-results -n finite-task-lab
~~~

Kết quả mong đợi là PVC chuyển sang Bound. Nếu vẫn Pending, kiểm tra StorageClass, provisioner, quota storage và sự kiện PVC trước khi tạo Job.

ReadWriteOnce cho phép volume được mount read-write bởi một node tại một thời điểm; nó không có nghĩa chỉ một Pod duy nhất trên node đó được phép mount. Lab chạy một Pod Job tại một thời điểm. Khi cần nhiều worker đồng thời trên nhiều node, phải chọn access mode và storage backend đáp ứng yêu cầu, hoặc dùng database/object storage phù hợp.

## 6. Tạo Job có một lỗi tạm thời được mô phỏng

Tác vụ mẫu tạo kết quả báo cáo có tổng cố định là 42. Mã TASK_ID được giữ nguyên qua các lần retry. Lần đầu, chương trình ghi một marker vào PVC rồi thoát mã lỗi 1. Lần tiếp theo thấy marker, xử lý tác vụ và ghi kết quả.

Lưu manifest sau thành finite-task.yaml:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: generate-report
  namespace: finite-task-lab
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  activeDeadlineSeconds: 300
  template:
    metadata:
      labels:
        app: finite-task
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36.1
          env:
            - name: TASK_ID
              value: report-2026-12-02-001
          command:
            - /bin/sh
            - -c
          args:
            - |
              set -eu
              mkdir -p /results

              case "$TASK_ID" in
                ""|*[!a-zA-Z0-9._-]*)
                  echo "invalid TASK_ID" >&2
                  exit 2
                  ;;
              esac

              RESULT_FILE="/results/$TASK_ID.json"
              FAIL_MARKER="/results/$TASK_ID.fail-once"

              if [ -s "$RESULT_FILE" ]; then
                echo "result already exists; skipping duplicate work"
                cat "$RESULT_FILE"
                exit 0
              fi

              if [ ! -f "$FAIL_MARKER" ]; then
                MARKER_TMP="$FAIL_MARKER.tmp.$$"
                printf '%s\n' "transient failure simulated" > "$MARKER_TMP"
                mv "$MARKER_TMP" "$FAIL_MARKER"
                echo "simulated transient error; this attempt will fail"
                exit 1
              fi

              RESULT_TMP="$RESULT_FILE.tmp.$$"
              printf '{"task_id":"%s","status":"completed","items_processed":3,"total":42}\n' "$TASK_ID" > "$RESULT_TMP"
              mv "$RESULT_TMP" "$RESULT_FILE"

              echo "result committed:"
              cat "$RESULT_FILE"
          volumeMounts:
            - name: results
              mountPath: /results
      volumes:
        - name: results
          persistentVolumeClaim:
            claimName: task-results
~~~

Các trường quan trọng:

- completions: 1: chỉ cần một lần hoàn tất thành công.
- parallelism: 1: chỉ chạy một Pod đồng thời trong điều kiện bình thường của Job này.
- backoffLimit: 2: cho phép retry khi Pod thất bại.
- activeDeadlineSeconds: 300: giới hạn thời gian tổng thể của Job.
- restartPolicy: Never: mỗi lần thử thất bại được thể hiện bằng Pod riêng, dễ kiểm tra log.
- TASK_ID: mã nghiệp vụ ổn định, không phụ thuộc Pod name.
- PVC mount tại /results: giữ marker và kết quả qua các lần Pod retry.

Marker chỉ mô phỏng lỗi tạm thời trong lab. Không dùng cách tạo marker này để điều phối nghiệp vụ nhiều worker trong production.

## 7. Chạy Job và quan sát lần retry

Tạo Job:

~~~bash
kubectl apply -f finite-task.yaml
kubectl get job generate-report -n finite-task-lab
kubectl get pods -n finite-task-lab -l job-name=generate-report -o wide
~~~

Đợi Job hoàn tất:

~~~bash
kubectl wait --for=condition=complete job/generate-report \
  -n finite-task-lab --timeout=180s
~~~

Job cần một lần thất bại mô phỏng rồi một lần thành công. Kiểm tra các Pod:

~~~bash
kubectl get pods -n finite-task-lab -l job-name=generate-report
kubectl describe job generate-report -n finite-task-lab
kubectl get events -n finite-task-lab --sort-by=.metadata.creationTimestamp
~~~

Đọc log của các lần thử:

~~~bash
kubectl logs -n finite-task-lab -l job-name=generate-report \
  --all-containers=true --prefix=true
~~~

Kết quả mong đợi:

- Lần thử đầu ghi thông báo simulated transient error và kết thúc thất bại.
- Job controller tạo Pod mới sau khoảng backoff.
- Lần thử sau tìm thấy marker, ghi file kết quả và kết thúc thành công.
- Job có condition Complete và status.succeeded bằng 1.
- PVC vẫn ở trạng thái Bound.

Nếu Job không hoàn tất, kiểm tra Pod events, image pull, PVC mount, quota và activeDeadlineSeconds. Không xóa Job ngay khi gặp lỗi; giữ lại log và event để xác định nguyên nhân.

## 8. Kiểm tra kết quả đã lưu

Lần chạy thành công in nội dung file kết quả ra log:

~~~bash
kubectl logs -n finite-task-lab job/generate-report
~~~

Kết quả có dạng:

~~~json
{"task_id":"report-2026-12-02-001","status":"completed","items_processed":3,"total":42}
~~~

File được lưu tại:

    /results/report-2026-12-02-001.json

Thư mục /results nằm trên PVC task-results, không nằm trong writable layer của container. Vì vậy, nội dung còn tồn tại sau khi Pod kết thúc.

Có thể kiểm tra PVC:

~~~bash
kubectl get pvc task-results -n finite-task-lab
kubectl describe pvc task-results -n finite-task-lab
~~~

Nếu cần đọc file trực tiếp, có thể tạo một Pod reader mount cùng PVC. Với access mode ReadWriteOnce, nên bảo đảm reader chạy trên cùng node đã mount volume hoặc chờ storage detach/attach theo khả năng của CSI driver. Với storage backend hỗ trợ ReadWriteMany, có thể mount từ Pod khác trên node khác theo semantics của backend.

## 9. Chạy lại cùng task ID để kiểm tra idempotency

Job đã Complete không tự chạy lại khi apply cùng manifest. Để mô phỏng một lần submit lại cùng công việc, xóa Job object nhưng giữ PVC:

~~~bash
kubectl delete job generate-report -n finite-task-lab --cascade=foreground --wait=true
kubectl apply -f finite-task.yaml
kubectl wait --for=condition=complete job/generate-report \
  -n finite-task-lab --timeout=120s
kubectl logs -n finite-task-lab job/generate-report
~~~

Lần chạy mới có Job UID và Pod name mới, nhưng TASK_ID không đổi. Chương trình tìm thấy file kết quả và kết thúc thành công mà không ghi lại kết quả nghiệp vụ. Log cần có thông báo:

    result already exists; skipping duplicate work

Đây là bằng chứng rằng kết quả được giữ trên PVC sau khi Job cũ bị xóa và lần submit lại cùng task ID không tạo kết quả mới.

Nếu thay TASK_ID bằng một mã khác rồi tạo Job mới, chương trình xem đó là một công việc khác và tạo file kết quả mới. Trong production, task ID phải được sinh từ định danh nghiệp vụ có tính duy nhất, không sinh ngẫu nhiên ở mỗi lần retry.

## 10. Phân biệt lỗi tạm thời và lỗi không nên retry

Retry chỉ hữu ích khi nguyên nhân có khả năng biến mất. Lặp lại một yêu cầu sai hoặc một thao tác bị từ chối vĩnh viễn thường chỉ làm tăng tải và kéo dài sự cố.

| Loại lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Tạm thời | Timeout mạng, HTTP 503, database failover, rate limit có hướng dẫn retry | Retry có backoff, giới hạn số lần và giữ cùng idempotency key |
| Có thể phục hồi sau chờ | API rate limit, dependency quá tải trong thời gian ngắn | Tôn trọng Retry-After nếu có; giảm concurrency và retry có giới hạn |
| Vĩnh viễn do dữ liệu | Thiếu trường bắt buộc, schema không hợp lệ, mã khách hàng không tồn tại | Đánh dấu lỗi nghiệp vụ, đưa vào dead-letter hoặc hàng chờ xử lý thủ công |
| Vĩnh viễn do quyền/cấu hình | Forbidden, sai credential, image không tồn tại | Dừng retry mù quáng; sửa quyền hoặc cấu hình trước |
| Không rõ kết quả | Request tới dịch vụ ngoài timeout sau khi gửi; không biết tác động đã commit chưa | Tra cứu theo idempotency key hoặc gọi lại cùng key tới API hỗ trợ deduplication |

Trong ứng dụng, retry nên có timeout, backoff và jitter để nhiều worker không đồng loạt gọi lại dependency. Tránh lồng nhiều tầng retry không có giới hạn, vì một request có thể tạo ra số lần gọi lớn hơn dự kiến.

Kubernetes Job cung cấp retry policy ở cấp Pod. Logic phân loại lỗi bên trong chương trình vẫn cần được thiết kế; không phải mọi exit code đều có cùng ý nghĩa.

## 11. Lưu kết quả ở đâu?

PVC phù hợp khi tác vụ cần file bền vững trong cluster. Tùy yêu cầu, kết quả có thể được lưu ở nhiều nơi:

| Nơi lưu | Phù hợp khi | Điểm cần chú ý |
| --- | --- | --- |
| PVC/CSI volume | Tác vụ tạo file, báo cáo, artifact hoặc checkpoint cần giữ qua Pod restart | Access mode, attach/detach, backup, reclaim policy và khả năng đọc từ worker khác |
| Database | Kết quả có cấu trúc, cần query, unique constraint và transaction | Schema, transaction boundary, idempotency key và connection management |
| Object storage | File lớn, artifact hoặc kết quả cần chia sẻ ngoài cluster | Dùng object key ổn định, versioning, checksum và quyền truy cập |
| Message broker | Tác vụ phát sinh event để hệ thống khác xử lý | Deduplication, delivery semantics, ordering và dead-letter queue |

Không lưu kết quả quan trọng chỉ trong container filesystem hoặc emptyDir nếu cần giữ qua lần Pod retry. Những vùng lưu đó có thể biến mất khi Pod được tạo lại hoặc chuyển node.

### Bảo vệ kết quả khỏi file ghi dở

Với file output:

- Ghi vào file tạm trên cùng filesystem.
- Flush/close file trước khi công bố kết quả.
- Đổi tên file tạm sang tên cuối bằng thao tác rename phù hợp với filesystem.
- Ghi metadata hoặc checksum nếu cần phát hiện file hỏng.
- Không đánh dấu Job thành công trước khi kết quả đã được commit bền vững.

Với object storage, thường upload tới key tạm hoặc key có version rồi công bố một manifest/metadata cuối. Không giả định thao tác rename object là nguyên tử như rename file trên filesystem.

Với database, dùng transaction và unique constraint để đảm bảo hai lần xử lý cùng task ID không tạo hai kết quả nghiệp vụ.

## 12. Job song song và idempotency theo từng phần việc

Job có thể xử lý nhiều completion:

- completions: 10: cần mười lần hoàn tất.
- parallelism: 3: tối đa ba Pod chạy đồng thời.

Nếu các phần việc độc lập và cần biết chỉ số shard, có thể dùng Indexed Job với completionMode: Indexed. Mỗi worker nhận completion index và tạo idempotency key kết hợp giữa task ID gốc và index, ví dụ daily-export-2026-12-02-07.

Không dùng cùng một output file cho nhiều worker song song nếu không có cơ chế đồng bộ. Mỗi shard nên ghi một key/file riêng; một bước tổng hợp cuối chỉ công bố kết quả hoàn chỉnh khi đủ các shard thành công.

Khi cần bảo đảm một lần ghi kết quả tổng hợp, có thể dùng database transaction, compare-and-set hoặc một coordinator có cơ chế lease/fencing. parallelism: 1 giảm cạnh tranh trong lab nhưng không phải bằng chứng hệ thống production không bao giờ có hai lần thực thi chồng lấn.

## 13. Job và CronJob

Job phù hợp với tác vụ hữu hạn được kích hoạt một lần, chẳng hạn tạo báo cáo, xử lý một lô dữ liệu hoặc migration có kiểm soát. CronJob tạo Job theo lịch và có thêm chính sách xử lý lịch chạy.

| Trường CronJob | Ý nghĩa |
| --- | --- |
| schedule | Biểu thức cron xác định lịch |
| concurrencyPolicy: Forbid | Không tạo Job mới nếu Job trước đó vẫn đang chạy |
| concurrencyPolicy: Replace | Thay Job đang chạy bằng Job mới theo policy |
| startingDeadlineSeconds | Giới hạn khoảng thời gian cho phép bắt đầu một lịch đã bị lỡ |
| suspend | Tạm dừng tạo Job theo lịch |

CronJob không loại bỏ nhu cầu idempotency. Một lịch có thể được xử lý trễ hoặc có lần chạy lại; nên tạo task ID từ loại tác vụ và scheduled timestamp để cùng một kỳ chạy luôn có cùng idempotency key.

Ví dụ về nguyên tắc đặt key:

    monthly-report:2026-12

Nếu cùng kỳ tháng 12 được submit lại, worker vẫn tra cứu cùng key và không tạo báo cáo nghiệp vụ trùng.

## 14. Quan sát và chẩn đoán

Các lệnh sau giúp theo dõi vòng đời Job:

~~~bash
kubectl get jobs -n finite-task-lab
kubectl describe job generate-report -n finite-task-lab
kubectl get pods -n finite-task-lab -l job-name=generate-report -o wide
kubectl get pods -n finite-task-lab -l job-name=generate-report \
  -o custom-columns=NAME:.metadata.name,PHASE:.status.phase,NODE:.spec.nodeName
kubectl get events -n finite-task-lab --sort-by=.metadata.creationTimestamp
kubectl logs -n finite-task-lab -l job-name=generate-report \
  --all-containers=true --prefix=true
kubectl get pvc task-results -n finite-task-lab
~~~

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Job không tạo Pod | Quota, admission policy, scheduler hoặc lỗi cấu hình Job | kubectl describe job, namespace events và ResourceQuota |
| Pod Pending | Thiếu CPU/memory, node selector không phù hợp hoặc volume chưa attach | Pod events, node allocatable, PVC/PV và topology |
| Pod ImagePullBackOff | Image/tag/registry credential không hợp lệ | Pod events và image reference |
| Pod thất bại liên tục | Lỗi ứng dụng, dependency, quyền hoặc dữ liệu | Logs từng Pod, exit code và backoff count |
| Job đạt backoffLimit | Số lần thất bại vượt policy | kubectl describe job, Pod failed và log |
| Job chạy quá lâu | Deadlock, request không timeout hoặc dependency treo | Active deadline, application timeout và external dependency |
| Job Complete nhưng không có kết quả | Chương trình báo thành công trước khi commit hoặc ghi nhầm path | Logs, PVC mount, result key và transaction boundary |
| Retry tạo kết quả trùng | Task ID thay đổi hoặc side effect không idempotent | Kiểm tra idempotency key, unique constraint và API deduplication |
| PVC Pending | Không có StorageClass/provisioner hoặc thiếu capacity | PVC events và StorageClass |
| Job mới báo đã có kết quả dù tưởng là task khác | Dùng lại task ID hoặc result key không đúng scope | Kiểm tra quy tắc sinh task ID và namespace của dữ liệu |

## 15. Tiêu chí hoàn thành

Đánh dấu bài thực hành hoàn thành khi có đủ bằng chứng:

- [ ] PVC task-results chuyển sang Bound.
- [ ] Job generate-report được tạo với completions: 1, parallelism: 1 và backoffLimit: 2.
- [ ] Lần thử đầu ghi marker và kết thúc thất bại theo kịch bản.
- [ ] Job controller tạo Pod retry.
- [ ] Lần thử sau ghi kết quả và Job chuyển Complete.
- [ ] Log cho thấy task ID và nội dung kết quả.
- [ ] Xóa Job rồi tạo lại cùng manifest không tạo kết quả trùng.
- [ ] Lần chạy lại in thông báo đã có kết quả và kết thúc thành công.
- [ ] Giải thích được vì sao Job không bảo đảm exactly-once.
- [ ] Nêu được cách xử lý idempotency khi tác vụ có side effect ngoài cluster.

### Bằng chứng cần lưu

| Bằng chứng | Nội dung |
| --- | --- |
| Job description | status.succeeded, status.failed, conditions và backoff |
| Pod list | Tên, phase và thời điểm của từng lần thử |
| Pod logs | Thông báo lỗi mô phỏng, retry và commit kết quả |
| PVC | Trạng thái Bound và tên volume |
| Result output | Task ID, status và giá trị kết quả |
| Rerun | Log result already exists sau khi Job được tạo lại cùng task ID |

## 16. Dọn dẹp môi trường lab

Sau khi lưu bằng chứng, xóa Job và PVC:

~~~bash
kubectl delete job generate-report -n finite-task-lab --ignore-not-found
kubectl delete pvc task-results -n finite-task-lab
kubectl delete namespace finite-task-lab
~~~

Chỉ xóa PVC sau khi đã lưu kết quả cần giữ. Khi PVC bị xóa, PersistentVolume và dữ liệu backend có thể bị xóa hoặc giữ lại tùy reclaim policy của StorageClass/PV. Không giả định xóa namespace là một thao tác lưu trữ an toàn.

## 17. Những nhầm lẫn thường gặp

- **Job chỉ chạy chương trình đúng một lần:** không đúng. Job có thể tạo Pod retry và một tác vụ có thể được thực thi nhiều lần.
- **Pod retry luôn dùng cùng Pod name:** không đúng. restartPolicy Never thường tạo Pod mới cho lần thử tiếp theo.
- **Job Complete chứng minh side effect chỉ xảy ra một lần:** không đúng. Nó chỉ cho biết Kubernetes quan sát đủ completion thành công.
- **Pod log là nơi lưu kết quả bền vững:** không đúng. Log phục vụ quan sát; cần PVC, database hoặc object storage cho kết quả.
- **Dùng timestamp hiện tại làm task ID là an toàn:** không đúng. Retry sẽ tạo timestamp khác và có thể bị xem là công việc mới.
- **parallelism: 1 bảo đảm tuyệt đối không có hai lần thực thi cùng lúc:** không đúng trong mọi failure mode. Node partition hoặc mất liên lạc có thể tạo tình huống thực thi chồng lấn.
- **Atomic rename giải quyết mọi side effect:** không đúng. Nó giúp công bố file hoàn chỉnh trên cùng filesystem; không làm cho thanh toán, email hoặc cập nhật database trở thành exactly-once.
- **Retry mọi lỗi đều tốt:** không đúng. Lỗi dữ liệu, quyền hoặc cấu hình cần dừng và sửa nguyên nhân.
- **Xóa Job sẽ xóa PVC:** không đúng trong manifest này. PVC là object độc lập; cần xóa riêng khi không còn cần kết quả.
- **CronJob tự bảo đảm không chạy trùng:** không đúng. CronJob vẫn cần task ID ổn định và logic idempotent.

## Tự kiểm tra

**Tình huống 1:** Pod gửi yêu cầu tạo báo cáo tới hệ thống ngoài, hệ thống tạo báo cáo thành công nhưng phản hồi bị timeout. Job retry. Làm thế nào để tránh tạo báo cáo lần thứ hai?

**Tình huống 2:** Vì sao TASK_ID phải giữ nguyên khi Pod name thay đổi qua các lần retry?

**Tình huống 3:** Job đã Complete nhưng Pod bị xóa. Vì sao kết quả vẫn còn nếu được ghi vào PVC?

**Tình huống 4:** Khi nào nên dùng restartPolicy Never thay vì OnFailure cho Job?

**Tình huống 5:** Một Job có completions: 20 và parallelism: 5. Cần thiết kế idempotency key thế nào để mỗi phần việc có thể retry độc lập?

**Tình huống 6:** Vì sao backoffLimit và activeDeadlineSeconds cần được dùng cùng nhau?

**Tình huống 7:** Một tác vụ gửi email không thể được hoàn tác. Cần cơ chế gì để retry không gửi email trùng?

Gợi ý trả lời:

1. Dùng idempotency key ổn định cho yêu cầu tạo báo cáo; hệ thống nhận yêu cầu phải tra cứu hoặc ghi nhận key một cách nguyên tử và trả lại kết quả cũ khi key đã xử lý.
2. Pod name định danh lần chạy, còn task ID định danh công việc nghiệp vụ. Giữ task ID giúp mọi lần retry cùng tham chiếu một kết quả và một side effect.
3. PVC độc lập với Pod. Pod mount volume để ghi file; khi Pod bị xóa, dữ liệu trên volume vẫn tồn tại theo lifecycle và reclaim policy của storage.
4. Never tạo Pod mới sau lần thử thất bại, giúp quan sát log/exit status riêng. OnFailure restart container trong cùng Pod, có thể phù hợp khi muốn kubelet thử lại nhanh trong cùng môi trường Pod.
5. Dùng key kết hợp ID của batch và completion index, ví dụ batch-2026-12-02-07, để mỗi shard có kết quả riêng và retry không tạo shard trùng.
6. backoffLimit giới hạn số lần thử; activeDeadlineSeconds giới hạn tổng thời gian. Một tác vụ cần cả giới hạn số lần lẫn giới hạn thời gian.
7. Lưu trạng thái gửi theo message/email ID bằng unique constraint hoặc outbox, và dùng idempotency key ở provider nếu hỗ trợ. Chỉ đánh dấu hoàn tất sau khi có bằng chứng gửi thành công.

Một Job đáng tin cậy cần chấp nhận khả năng chạy lại, giữ nguyên danh tính của công việc, giới hạn retry và commit kết quả bền vững trước khi báo thành công. Kubernetes điều phối vòng đời Pod; ứng dụng và hệ thống lưu trữ phải bảo đảm tác động nghiệp vụ không bị nhân đôi.
