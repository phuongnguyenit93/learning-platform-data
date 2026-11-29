# Nhận diện ứng dụng không trạng thái, có trạng thái và tác vụ chạy đến hoàn tất

> **Bối cảnh học tập:** Trong mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, bạn sẽ triển khai và vận hành workload trên cluster Kubernetes theo nguyên tắc **trạng thái mong muốn**. Trước khi dùng Deployment, StatefulSet, Job hay CronJob, cần trả lời hai câu hỏi: **Ứng dụng có phụ thuộc vào trạng thái riêng của một phiên bản chạy hay không?** và **Ứng dụng phải chạy liên tục hay hoàn thành công việc rồi kết thúc?** Đây là nền tảng để thiết kế networking, lưu trữ, scheduling, RBAC, autoscaling, cập nhật, giám sát và khắc phục sự cố một cách an toàn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt workload **không trạng thái (stateless)**, **có trạng thái (stateful)** và **chạy đến hoàn tất (run-to-completion/batch)** bằng tiêu chí quan sát được.
- Giải thích vì sao **stateless/stateful** và **chạy liên tục/chạy xong thoát** là **hai trục phân loại khác nhau**.
- Chọn **Deployment**, **StatefulSet**, **Job** hoặc **CronJob** theo vòng đời, định danh, lưu trữ và yêu cầu vận hành thực tế.
- Nhận diện trạng thái nằm trong bộ nhớ, filesystem tạm, volume bền vững hay hệ thống bên ngoài.
- Đọc manifest mẫu; quan sát Pod, PVC, Job và kết quả chạy; xác định rủi ro khi restart, thay Pod, scale và retry.

## 1. Bắt đầu bằng hai câu hỏi, không bắt đầu bằng tên controller

Kubernetes cung cấp nhiều đối tượng quản lý workload vì ứng dụng có yêu cầu khác nhau. Hai đặc tính cần xem xét độc lập là:

**Trục A — Trạng thái (state):** Nếu một Pod bị xóa và được thay bằng Pod mới, hệ thống có thể tiếp tục đáp ứng đúng yêu cầu mà **không phải khôi phục dữ liệu/định danh riêng của Pod cũ** không? Trạng thái cần giữ có nằm ở bộ nhớ/đĩa của phiên bản đó, hay ở kho dùng chung bên ngoài?

**Trục B — Vòng đời (lifecycle):** Tiến trình có cần **chạy và phục vụ liên tục**, hay chỉ làm một đơn vị công việc có điểm kết thúc rõ ràng rồi thoát với mã thành công/thất bại?

| Trạng thái | Chạy lâu dài | Chạy đến hoàn tất |
| --- | --- | --- |
| **Không trạng thái ở cấp phiên bản chạy** | HTTP API đọc/ghi vào cơ sở dữ liệu dùng chung; web frontend | Job tạo báo cáo rồi ghi lên object storage; tác vụ kiểm tra dữ liệu |
| **Có trạng thái cần quản lý qua nhiều lần chạy** | Database, message broker, hệ thống đồng thuận có dữ liệu/định danh riêng | Job di trú dữ liệu có checkpoint; Job xử lý dữ liệu lớn cần tiếp tục sau lỗi |

Vì thế **Job không đồng nghĩa với stateless**, và **StatefulSet không đồng nghĩa với tất cả ứng dụng có đọc/ghi dữ liệu**. Một web API có thể thao tác dữ liệu khách hàng trong database nhưng bản thân **Pod API vẫn stateless** nếu mọi Pod thay thế nhau được và không nắm giữ state riêng cần khôi phục.

### 1.1. Hình dung nhanh

~~~text
Ứng dụng web
  └─ Pod API có thể thay thế bất kỳ lúc nào
       └─ Dữ liệu người dùng nằm trong PostgreSQL bên ngoài Pod API
     → Pod API stateless; toàn bộ hệ thống vẫn có dữ liệu bền vững.

PostgreSQL chạy trong cluster
  └─ Pod database cần gắn đúng dữ liệu đã lưu và có thể cần định danh ổn định
     → Workload database stateful; thường cân nhắc StatefulSet và PVC.

Tác vụ tính hóa đơn cuối tháng
  └─ Bắt đầu → xử lý dữ liệu → ghi kết quả → exit 0
     → Run-to-completion; dùng Job, hoặc CronJob nếu chạy theo lịch.
~~~

### 1.2. Phân biệt "trạng thái mong muốn" của Kubernetes với "trạng thái ứng dụng"

Kubernetes luôn có **trạng thái mong muốn của đối tượng**: chẳng hạn Deployment yêu cầu ba replica; controller quan sát và cố đưa cluster về ba Pod hoạt động. Đây là **desired state của hệ thống điều phối**.

Trong bài này, **application state** là thông tin ứng dụng cần để làm việc đúng: phiên đăng nhập, giỏ hàng, file người dùng, dữ liệu giao dịch, offset đã xử lý, vị trí leader, checkpoint hoặc dữ liệu lưu trên đĩa. Hai cách dùng từ "state" liên quan nhưng **không đồng nhất**. Controller có thể tạo lại Pod theo mẫu, nhưng điều đó **không tự khôi phục** dữ liệu chỉ có trong bộ nhớ hoặc filesystem tạm của Pod cũ.

## 2. "Ứng dụng không trạng thái" chính xác có nghĩa gì?

Một **phiên bản ứng dụng stateless** không cần giữ thông tin riêng qua các request hay qua lần thay thế Pod để đảm bảo hành vi đúng. Bất kỳ replica khỏe mạnh nào cũng có thể phục vụ một request tương đương khi được cấp đủ input, cấu hình và quyền truy cập hệ thống dùng chung.

Ví dụ: các Pod của một HTTP API nhận JWT, đọc thông tin sản phẩm từ database bên ngoài và trả JSON. Request sau có thể đi vào Pod khác mà không cần Pod mới biết bộ nhớ của Pod trước.

**Dấu hiệu nhận diện:**

1. **Tính thay thế:** Pod A bị xóa, Pod B từ cùng phiên bản image có thể nhận request mà không phải "di chuyển" bộ nhớ hoặc thư mục riêng của A.
2. **Không có định danh bản sao cố định:** ứng dụng không cần phân biệt `api-0` với `api-1` để xác định ai sở hữu dữ liệu.
3. **Dữ liệu cần bền vững được đưa ra ngoài:** database, object storage, message broker hoặc distributed cache phù hợp.
4. **Có thể tăng/giảm replica tương đối độc lập:** với điều kiện dịch vụ dùng chung và giới hạn tài nguyên cho phép.
5. **Các Pod thường sử dụng cùng một Pod template:** image, biến môi trường, Secret/ConfigMap và cấu hình giống nhau.

**Stateless không có nghĩa ứng dụng không bao giờ dùng RAM hoặc cache.** Một Pod có thể giữ cache tối ưu hiệu năng, connection pool hay kết quả tạm, miễn là việc mất những dữ liệu này **không làm sai tính đúng đắn** và hệ thống tái tạo chúng được. Cache cục bộ bị mất có thể làm tăng độ trễ nhưng không được làm mất đơn hàng.

### 2.1. Bẫy phổ biến: session nằm trong Pod

Giả sử API lưu session người dùng trong một `Map` trên bộ nhớ. Request đăng nhập đến Pod A, request tiếp theo đến Pod B sẽ không thấy session. Việc cấu hình **sticky session** ở tầng load balancer có thể che bớt vấn đề nhưng không làm state biến mất: khi Pod A mất, session vẫn mất.

Hướng xử lý thường là chuyển session sang kho dùng chung (ví dụ Redis được vận hành thích hợp), dùng token có thể kiểm chứng độc lập, hoặc thiết kế phiên làm việc có cơ chế phục hồi. Khi đó **Pod API** có thể được thiết kế stateless dù **kho session** là một thành phần stateful.

### 2.2. Khi nào dùng Deployment?

Đối với tiến trình stateless cần chạy liên tục, **Deployment** thường là lựa chọn mặc định:

- Deployment quản lý ReplicaSet, duy trì số Pod theo `replicas` và hỗ trợ rolling update/rollback phiên bản mẫu Pod.
- **Service** tạo tên DNS và điểm truy cập ổn định đến tập Pod phù hợp, thay vì phụ thuộc Pod IP.
- **Readiness probe** xác định Pod đã có thể nhận request hay chưa; **liveness probe** dùng khi thực sự cần khởi động lại container không thể tự phục hồi.
- **HPA** có thể điều chỉnh số replica theo metric nếu đã cấu hình; số replica không tự động bằng số node.
- **Topology spread/anti-affinity** giúp phân bố replica để hạn chế rủi ro nhiều Pod cùng một node.

Deployment cũng có thể quản lý workload có tương tác với dữ liệu bền vững **ở bên ngoài Pod**. Điều quan trọng là yêu cầu của **từng replica**, không phải việc cả hệ thống có dữ liệu hay không.

### 2.3. Ví dụ Deployment và Service cho web stateless

~~~yaml
# web-stateless.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-stateless
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-stateless
  template:
    metadata:
      labels:
        app: web-stateless
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web-stateless
spec:
  type: ClusterIP
  selector:
    app: web-stateless
  ports:
    - port: 80
      targetPort: 80
~~~

**Diễn giải:** Hai Pod nginx có thể được thay thế và phục vụ cùng một nội dung từ image. Service chọn Pod qua nhãn `app: web-stateless`. Đây là ví dụ **phục vụ HTTP liên tục, không cần PVC hay danh tính cố định cho từng replica**. Tag image dùng cho bài thực hành; môi trường production nên pin phiên bản/digest đã kiểm thử và kiểm soát quy trình cập nhật.

Nếu một Pod mất, ReplicaSet có thể tạo Pod khác để giữ hai replica. Pod mới có thể có tên, IP và node khác; client nên gọi **Service**, không ghi cứng Pod IP.

## 3. "Ứng dụng có trạng thái" cần giữ thứ gì?

Workload **stateful** có trạng thái mà việc tạo Pod bất kỳ từ cùng image **chưa đủ** để tiếp tục đúng chức năng. Nó có thể cần **dữ liệu bền vững riêng của replica**, **định danh ổn định**, **thứ tự khởi động/cập nhật**, **quan hệ leader/follower** hoặc cơ chế khôi phục được điều phối.

Ví dụ:

- **Cơ sở dữ liệu:** tệp dữ liệu, transaction log, chỉ mục và khôi phục sau crash.
- **Message broker:** log message, offset hoặc trạng thái thành viên của cụm broker.
- **Hệ thống phân tán có quorum:** node có định danh và vai trò ổn định để đảm bảo nhất quán.
- **Dịch vụ lưu file trên đĩa:** file phải tồn tại qua lần thay Pod; nếu nhiều replica cùng ghi cần thiết kế đồng bộ và access mode phù hợp.

Không nên đồng nhất **"có state"** với **"phải chạy StatefulSet"**. Nếu state nằm trong một dịch vụ database được quản lý bên ngoài cluster và các Pod ứng dụng thay thế nhau được, các Pod ứng dụng thường vẫn dùng Deployment. StatefulSet giải quyết một phần yêu cầu về **định danh và lưu trữ của Pod**; nó không thay bạn thiết kế hệ thống lưu dữ liệu.

### 3.1. Các lớp lưu trữ có vòng đời khác nhau

| Nơi giữ dữ liệu | Khi container restart | Khi Pod bị thay thế | Mục đích |
| --- | --- | --- | --- |
| **RAM trong tiến trình** | Mất trạng thái RAM | Mất | Bộ nhớ thực thi, cache tái tạo được |
| **Filesystem ghi tạm của container** | Không nên trông đợi dữ liệu còn | Mất | File tạm trong vòng đời container |
| **`emptyDir`** | Thường còn khi container trong cùng Pod khởi động lại | Mất khi Pod bị xóa khỏi node | Chia sẻ file tạm giữa container cùng Pod |
| **PVC/PV** với backend phù hợp | Có thể tiếp tục dùng volume | Có thể gắn lại cho Pod thay thế nếu đáp ứng điều kiện bind, attach, topology và access mode | Dữ liệu cần bền vững qua vòng đời Pod |
| **Kho bên ngoài**: database/object storage | Không phụ thuộc filesystem container | Không phụ thuộc Pod ứng dụng | Dữ liệu dùng chung, lưu trữ dài hạn, phân tách compute/storage |

**PersistentVolumeClaim (PVC)** là yêu cầu cấp phát lưu trữ cho Pod; **PersistentVolume (PV)** là tài nguyên lưu trữ được cấp phát hoặc liên kết cho yêu cầu đó. **StorageClass** xác định cơ chế cấp phát động nếu cluster hỗ trợ. PVC không đảm bảo tự động có backup, replication, khôi phục khi mất vùng lưu trữ hoặc hiệu năng đủ đáp ứng tải.

Đặc biệt, `ReadWriteOnce` cho phép volume được gắn ở chế độ đọc-ghi bởi **một node** tại một thời điểm theo semantics của access mode; nó **không có nghĩa mỗi volume luôn chỉ dùng bởi một Pod**. Nếu cần ràng buộc một Pod duy nhất, hãy tìm hiểu `ReadWriteOncePod` và khả năng hỗ trợ của CSI driver. Không được giả định nhiều replica database có thể an toàn ghi đồng thời cùng một thư mục trên một PVC.

### 3.2. Khi nào StatefulSet phù hợp?

**StatefulSet** hướng tới tập Pod có **định danh ổn định**:

- Pod được đánh số theo ordinal, ví dụ `ledger-0`, `ledger-1`.
- Với `serviceName` và **headless Service**, các Pod có thể có tên DNS dự đoán được như `ledger-0.ledger-peer.default.svc.cluster.local` (giả sử namespace `default` và DNS cluster thông dụng).
- **`volumeClaimTemplates`** cho phép mỗi Pod có PVC riêng, ví dụ `data-ledger-0`, `data-ledger-1`, thay vì nhiều Pod dùng chung một vùng ghi không an toàn.
- StatefulSet hỗ trợ các chính sách về thứ tự tạo/xóa/cập nhật Pod; cách ứng dụng khôi phục và đồng bộ dữ liệu vẫn phải được thiết kế riêng.

Khi `ledger-0` bị xóa để tạo lại theo StatefulSet, Pod thay thế có thể giữ tên/ordinal `ledger-0` và tiếp tục dùng PVC tương ứng. IP của Pod vẫn có thể đổi; **định danh DNS ổn định không có nghĩa giữ nguyên IP**.

**Quan trọng:** StatefulSet **không tự tạo cơ chế leader election, nhân bản dữ liệu, failover, backup hoặc tính nhất quán phân tán**. Muốn chạy PostgreSQL, Redis hay Kafka có khả năng chịu lỗi production, cần kiến trúc và phần mềm/operator hỗ trợ phù hợp, thêm kiểm thử phục hồi và chiến lược backup/restore.

### 3.3. Ví dụ StatefulSet minh họa định danh và PVC

Ví dụ dưới đây chạy **một Redis đơn lẻ** để minh họa cách gắn volume bền vững cho Pod có tên ổn định. **Chỉ dùng trong cluster thực hành được cô lập**: chưa cấu hình xác thực, TLS, nhân bản, backup, NetworkPolicy hay cơ chế HA cho production.

~~~yaml
# redis-stateful-demo.yaml
apiVersion: v1
kind: Service
metadata:
  name: ledger-peer
spec:
  clusterIP: None
  selector:
    app: ledger
  ports:
    - port: 6379
      targetPort: 6379
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
spec:
  serviceName: ledger-peer
  replicas: 1
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      containers:
        - name: redis
          image: redis:7-alpine
          args: ["--appendonly", "yes", "--dir", "/data"]
          ports:
            - containerPort: 6379
          volumeMounts:
            - name: data
              mountPath: /data
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 256Mi
          readinessProbe:
            tcpSocket:
              port: 6379
            periodSeconds: 5
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 1Gi
~~~

**Điều gì sẽ xuất hiện khi đủ điều kiện chạy?**

- Pod `ledger-0` do StatefulSet quản lý, chứa container `redis` được tạo từ image.
- PVC `data-ledger-0` (tên phát sinh theo mẫu claim và Pod ordinal), được gắn vào `/data`.
- Headless Service `ledger-peer` phục vụ discovery/DNS; nó không tự cấp một ClusterIP ảo như Service thông thường.
- Nếu cluster không có **StorageClass mặc định** hoặc PV phù hợp, PVC có thể `Pending` và Pod chưa thể chạy. Tùy backend, volume có thể bị giới hạn vùng/topology khi Pod cần tái lập.

Ví dụ chỉ có **một replica** vì nhân bản Redis đúng cách đòi hỏi cấu hình bổ sung; **tăng `replicas` không tự biến các instance Redis độc lập thành một database nhất quán**. AOF cải thiện khả năng giữ dữ liệu nhưng vẫn cần hiểu fsync, backup và các tình huống mất dữ liệu.

### 3.4. Stateful không phải lý do để dùng một Pod duy nhất

Một hệ thống stateful có thể cần nhiều Pod để tăng khả năng sẵn sàng, nhưng phải quyết định **phân vùng dữ liệu**, **nhân bản**, **quorum**, **đọc/ghi đồng thời**, **khôi phục từ bản sao**, **lưu trữ theo vùng** và **quy trình cập nhật**. Ngược lại, số replica lớn hơn một **không tự tạo HA** nếu các Pod cùng phụ thuộc vào một điểm lỗi hoặc cùng node.

Trong nhiều hệ thống, lựa chọn an toàn hơn là dùng **database được quản lý** và chạy phần API bằng Deployment. Quyết định đặt database trong cluster phụ thuộc năng lực vận hành, yêu cầu dữ liệu, chi phí và mức kiểm soát cần thiết.

## 4. "Chạy đến hoàn tất" là kiểu vòng đời, không phải loại lưu trữ

Một **tác vụ run-to-completion** có điểm bắt đầu và tiêu chí hoàn thành: tạo báo cáo, chuyển đổi một lô file, đồng bộ danh mục, di trú schema, tính bảng lương, chạy kiểm tra hoặc nạp dữ liệu. Sau khi hoàn thành, tiến trình **thoát mã 0**; khi lỗi, nó thường **thoát mã khác 0**.

Điều này khác dịch vụ HTTP hoặc consumer chạy vòng lặp vô hạn: với dịch vụ dài hạn, việc tiến trình thoát ngoài kế hoạch thường cần khôi phục để tiếp tục phục vụ; với tác vụ hữu hạn, **hoàn thành và kết thúc là hành vi mong đợi**.

### 4.1. Job: một tác vụ có số lần hoàn thành mong muốn

**Job** tạo và quản lý Pod thực hiện công việc. Job có thể thử lại khi Pod/container lỗi theo cấu hình; Job đạt điều kiện `Complete` khi đủ số lần thực hiện thành công.

Một số trường chính:

| Trường | Ý nghĩa |
| --- | --- |
| `completions` | Tổng số lần hoàn thành thành công mong muốn; mặc định thường là 1 trong Job không song song |
| `parallelism` | Số Pod có thể hoạt động song song mà Job yêu cầu, phụ thuộc tài nguyên và bộ điều khiển |
| `backoffLimit` | Ngưỡng retry lỗi trước khi đánh dấu Job thất bại theo chính sách |
| `activeDeadlineSeconds` | Giới hạn thời gian Job còn được phép hoạt động; hết hạn có thể khiến Job thất bại |
| `ttlSecondsAfterFinished` | Thời gian chờ trước khi hệ thống có thể dọn Job đã kết thúc cùng tài nguyên phụ thuộc |
| `restartPolicy` | Trong Pod template của Job thường dùng `Never` hoặc `OnFailure`, không dùng `Always` |

Với các Job song song, **số Pod chạy** và **số công việc nghiệp vụ đã xử lý** không đương nhiên khớp một-một: công việc có thể retry, trùng lặp hoặc thất bại. Cần có khóa định danh công việc, idempotency và cơ chế ghi kết quả an toàn.

### 4.2. Ví dụ Job chạy một lần

~~~yaml
# report-once.yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-once
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Bat dau xu ly bao cao"
              sleep 3
              echo "Bao cao hoan tat"
              exit 0
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 64Mi
~~~

Tác vụ mẫu chỉ ghi thông điệp vào log. **Trong hệ thống thật**, báo cáo phải được lưu ở nơi phù hợp như object storage hoặc database: log Pod không phải kho lưu báo cáo bền vững. Job `Complete` chứng tỏ tiến trình trả về thành công theo hợp đồng của ứng dụng, **không tự kiểm chứng tính chính xác của dữ liệu đầu ra**.

Nếu cần chạy lại Job với cùng tên, không thể coi `kubectl apply` lên một Job đã `Complete` như thao tác "chạy lại". Thường cần tạo **Job mới có tên khác** hoặc dùng cơ chế orchestration thích hợp; khi tạo/sửa/xóa cần hiểu trường nào bất biến và tác động đến dữ liệu.

### 4.3. CronJob: tạo Job theo lịch

**CronJob** quản lý **lịch tạo Job**; từng Job lại tạo Pod và đi đến `Complete` hoặc `Failed`. CronJob không phải là container chạy mãi để "đếm giờ".

~~~text
CronJob: lịch "0 2 * * *" (02:00 mỗi ngày)
  ├── Job ngày 1 ── Pod xử lý ── Complete/Failed
  ├── Job ngày 2 ── Pod xử lý ── Complete/Failed
  └── Job ngày 3 ── Pod xử lý ── Complete/Failed
~~~

~~~yaml
# daily-check.yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-check
spec:
  schedule: "0 2 * * *"
  timeZone: "Asia/Ho_Chi_Minh"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 2
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: check
              image: busybox:1.36
              command: ["/bin/sh", "-c"]
              args: ["echo Kiem tra dinh ky luc $(date)"]
              resources:
                requests:
                  cpu: 25m
                  memory: 32Mi
                limits:
                  memory: 64Mi
~~~

Trong ví dụ, `timeZone` dùng cú pháp múi giờ IANA để chạy 02:00 giờ Việt Nam trên phiên bản Kubernetes hỗ trợ trường này. `concurrencyPolicy: Forbid` **bỏ qua** lần chạy mới nếu Job trước đó còn hoạt động; nó không tạo hàng đợi tự động để bù lần chạy bị bỏ qua. Các chính sách khác là `Allow` (cho phép chạy đồng thời) và `Replace` (thay Job đang chạy bằng lần mới).

**CronJob không bảo đảm chính xác một lần thực thi (exactly once).** Lịch có thể bị lỡ, tạo trễ hoặc trong một số tình huống tạo nhiều hơn một Job cho một thời điểm. Tác vụ quan trọng cần **idempotent**, khóa nghiệp vụ/transaction hoặc kiểm tra trạng thái trước khi ghi để retry hay chạy trùng không gây tính phí, gửi email, ghi dữ liệu lặp.

### 4.4. Khi nào không nên dùng Job?

Một **queue consumer** chạy liên tục, mỗi giây nhận công việc mới rồi xử lý, thường có bản chất **dịch vụ dài hạn** dù từng message có điểm hoàn thành. Nó có thể phù hợp với Deployment và cơ chế autoscale theo độ dài queue; nếu mỗi message được tạo thành một Kubernetes Job riêng, cần tính chi phí tạo Pod, độ trễ và lượng Job lớn.

Một migration một lần, một báo cáo ad hoc hoặc một bản batch xử lý theo lịch lại thường phù hợp với **Job/CronJob**. Cần phân biệt **vòng đời của cả tiến trình** với vòng đời của **một công việc nhỏ bên trong tiến trình**.

## 5. Chọn controller theo yêu cầu thực tế

| Câu hỏi | Nếu câu trả lời là… | Lựa chọn thường gặp |
| --- | --- | --- |
| Tiến trình cần chạy lâu dài và có thể thay thế bất kỳ Pod nào? | Có, các replica tương đương | **Deployment** |
| Tiến trình dài hạn cần ordinal, DNS riêng hoặc volume riêng theo từng replica? | Có | **StatefulSet** |
| Tiến trình hoàn thành công việc rồi exit? | Có, chạy theo yêu cầu/một lần | **Job** |
| Tác vụ hữu hạn cần lặp theo lịch cron? | Có | **CronJob** tạo Job |
| Mỗi node cần một Pod agent (log, monitoring, mạng)? | Có | **DaemonSet**; đây là tiêu chí bố trí, không phải tiêu chí stateless/stateful |
| Chỉ cần thử nghiệm rất ngắn và chấp nhận tự quản lý vòng đời? | Có | Có thể chạy Pod đơn lẻ, nhưng phần lớn workload thật nên do controller quản lý |

~~~mermaid
flowchart TD
    A{"Tiến trình có điểm hoàn thành rồi thoát?"}
    A -->|Có| B{"Cần tự động chạy theo lịch?"}
    B -->|Có| CJ["CronJob tạo các Job"]
    B -->|Không| J["Job"]
    A -->|Không| C{"Có cần định danh/volume riêng ổn định theo replica?"}
    C -->|Có| SS["Cân nhắc StatefulSet"]
    C -->|Không| D{"Phải chạy một Pod trên mỗi node?"}
    D -->|Có| DS["Cân nhắc DaemonSet"]
    D -->|Không| DEP["Thường dùng Deployment"]
~~~

Sơ đồ là **điểm xuất phát**, không phải thuật toán bắt buộc. Ví dụ: một Job xử lý dữ liệu có thể gắn PVC; một Pod Deployment có thể đọc dữ liệu ngoài cluster; StatefulSet có thể chứa tiến trình khởi tạo kết thúc. Quyết định sau cùng phải xét **tính nhất quán dữ liệu, điều kiện lỗi, giới hạn cluster và quy trình vận hành**.

### 5.1. Ví dụ phân loại các yêu cầu nghiệp vụ

| Yêu cầu | Trạng thái ở đâu? | Vòng đời | Gợi ý và lý do |
| --- | --- | --- | --- |
| Website giới thiệu doanh nghiệp | Image/config, dữ liệu tĩnh | Liên tục | **Deployment + Service**; Pod có thể thay thế |
| API đặt hàng, dữ liệu ở PostgreSQL được quản lý | Database ngoài Pod API | Liên tục | **Deployment** cho API; database là thành phần stateful riêng |
| API giữ session duy nhất trong RAM của từng Pod | RAM riêng của Pod | Liên tục | Thiết kế hiện tại **phụ thuộc trạng thái**; nên đưa session ra kho dùng chung trước khi scale |
| PostgreSQL chạy trong cluster, cần dữ liệu/định danh Pod | Volume, transaction log, thành viên cụm | Liên tục | **StatefulSet hoặc operator chuyên dụng**; cần replication/backup/restore |
| Redis cache có thể mất và khởi tạo lại | Cache tái tạo được | Liên tục | Tùy mức chịu mất dữ liệu: có thể dùng cơ chế đơn giản, hoặc giải pháp stateful khi cần persistence/HA |
| Worker nhận message liên tục từ queue | Queue/offset ở hệ thống ngoài hoặc cơ chế checkpoint | Liên tục | Thường **Deployment**; cần ack/retry và xử lý trùng |
| Migration schema chạy đúng một lần theo bản phát hành | Database ngoài Pod Job | Hữu hạn | **Job**, kèm khóa, idempotency và kiểm soát thứ tự triển khai |
| Tính báo cáo mỗi đêm | DB/object storage | Hữu hạn theo lịch | **CronJob**; cần tính thời gian chạy và chồng lấn |
| Nạp 1.000 phân vùng dữ liệu độc lập | Object storage/checkpoint | Hữu hạn, có thể song song | **Job** với mức song song/Index phù hợp và cơ chế theo dõi từng phân vùng |
| Agent thu log trên mọi node | Thông tin node | Liên tục trên mỗi node | **DaemonSet**; tiêu chí là phân bố trên node |

## 6. Hệ quả khi triển khai, mở rộng, cập nhật và xảy ra lỗi

### 6.1. Khi Pod hoặc node gặp sự cố

- **Deployment stateless:** controller có thể tạo Pod thay thế; nếu đã có các replica Ready khác, Service tiếp tục gửi request đến các endpoint đó. Trạng thái RAM của Pod cũ không được khôi phục.
- **StatefulSet:** Pod theo ordinal có thể được tạo lại và gắn lại PVC, nhưng **thời gian attach/mount, topology của volume, độ an toàn dữ liệu và phục hồi ứng dụng** mới quyết định mức gián đoạn thực tế. Định danh ổn định không tự bảo đảm dữ liệu còn nguyên hay có thể khởi động ở node khác.
- **Job:** Pod thất bại có thể dẫn tới một lần thử lại hoặc Pod mới; một số bước nghiệp vụ có thể đã chạy trước khi thất bại. Cần thiết kế để xử lý việc chạy trùng.
- **CronJob:** ngoài lỗi Job, còn phải xử lý lịch bị bỏ lỡ, chồng lấn và khả năng controller tạo Job trễ.

### 6.2. Khi tăng replica

**Deployment:** số replica thường tăng số Pod ứng dụng; Service phân phối lưu lượng đến các Pod Ready. HPA dựa trên metric có thể thay đổi số replica. Tuy nhiên, database, rate limit, kết nối và cache bên ngoài có thể thành nút thắt.

**StatefulSet:** tăng replica tạo **thành viên mới với ordinal/PVC riêng**; ứng dụng phải biết cách join/replicate/rebalance. `replicas: 3` không đảm bảo tạo cluster database ba thành viên đúng cách.

**Job:** `parallelism` tăng số Pod xử lý đồng thời; muốn rút ngắn thời gian thì **bài toán phải chia được**, và nguồn dữ liệu/đích ghi phải chịu được cạnh tranh. `completions` không nên được dùng như cách tăng số replica HTTP.

**CronJob:** tăng tần suất lịch chỉ làm xuất hiện nhiều Job theo thời gian. Đây **không phải** cơ chế autoscale dịch vụ; cần đối chiếu với thời gian chạy và `concurrencyPolicy`.

### 6.3. Khi rolling update

Deployment có thể cập nhật Pod dần theo cấu hình `strategy`, `maxSurge`, `maxUnavailable` và readiness, giảm gián đoạn nếu ứng dụng tương thích đa phiên bản trong giai đoạn chuyển tiếp.

StatefulSet có cơ chế cập nhật có thứ tự và chiến lược riêng. Đổi image database có thể cần migration tương thích dữ liệu, thay đổi protocol hoặc backup trước khi nâng cấp; liveness probe quá gắt có thể làm tăng vòng khởi động lại và kéo dài recovery.

Job đã bắt đầu thường gắn với mẫu Pod và công việc tại thời điểm tạo. Với CronJob, cập nhật `jobTemplate` thường áp dụng cho **Job được tạo trong tương lai**, không tự thay đổi Job cũ đã được tạo.

### 6.4. Networking, scheduling, RBAC, autoscaling

| Mối quan tâm | Stateless/Deployment | Stateful/StatefulSet | Job/CronJob |
| --- | --- | --- | --- |
| **Networking** | Service DNS thông thường; endpoint Pod có thể thay đổi | Có thể dùng headless Service để tra cứu từng Pod theo ordinal; vẫn cần thiết kế mạng client | Thường không cần Service inbound; Job có thể gọi API/DB ngoài |
| **Storage** | Ưu tiên dữ liệu bền vững ở hệ thống ngoài; file tạm có thể mất | PVC riêng hoặc cơ chế lưu trữ/replication phù hợp | Lưu kết quả/checkpoint ra nơi bền vững nếu cần retry |
| **Scheduling** | Tính requests, giới hạn và phân tán replica | Tính thêm vùng lưu trữ, attachment và điều kiện topology | Tính tài nguyên đỉnh khi nhiều Job chạy đồng thời |
| **RBAC** | ServiceAccount theo quyền tối thiểu | ServiceAccount theo quyền tối thiểu, đặc biệt với operator | Job/CronJob cũng cần quyền tối thiểu, chỉ cấp quyền API khi thật sự cần |
| **Autoscaling** | HPA có thể tăng/giảm replica | Scale cần hiểu topology dữ liệu; không tăng replica tùy tiện | Điều chỉnh parallelism, lịch hoặc bộ điều phối tác vụ |
| **Quan sát** | Readiness, latency, error rate, throughput | Cộng thêm replication lag, disk, quorum, recovery | Thời gian chạy, `Complete`/`Failed`, retry, lịch bị lỡ, kết quả đầu ra |

**Lưu ý vận hành an toàn:** RBAC quyết định quyền thao tác với **Kubernetes API**; không thay thế NetworkPolicy, quyền truy cập database, mã hóa Secret, kiểm soát image hay cấu hình tài nguyên. Một Pod chạy Job để ghi dữ liệu cũng cần quyền và giới hạn phù hợp như một Pod dịch vụ.

## 7. Thực hành quan sát sự khác biệt trên cluster

Các ví dụ dưới đây giả định bạn có kubeconfig phù hợp, quyền thao tác trong namespace đang dùng và đã lưu những manifest tương ứng. **Không chạy thử bằng cách tạo tài nguyên trong cluster production.**

### 7.1. Quan sát Deployment

~~~bash
kubectl apply -f web-stateless.yaml
kubectl rollout status deployment/web-stateless
kubectl get deploy web-stateless
kubectl get pods -l app=web-stateless -o wide
kubectl get service web-stateless
~~~

Hãy ghi nhận hai tên Pod và cột `NODE`. Khi Pod được thay thế, Pod IP/tên có thể khác nhưng **Service** vẫn đại diện cho workload. Nếu làm lab thay Pod, hãy quan sát số replica quay về trạng thái mong muốn trước và sau thử nghiệm.

### 7.2. Quan sát StatefulSet/PVC

~~~bash
kubectl apply -f redis-stateful-demo.yaml
kubectl get statefulset ledger
kubectl get pods -l app=ledger -o wide
kubectl get pvc
kubectl get service ledger-peer
kubectl describe pod ledger-0
~~~

Khi Pod `ledger-0` đã Ready, trong cluster lab riêng có thể thử:

~~~bash
# Ghi một giá trị vào Redis minh họa
kubectl exec ledger-0 -- redis-cli SET demo:key "hello"

# Xác nhận giá trị
kubectl exec ledger-0 -- redis-cli GET demo:key

# Nếu có quyền và hiểu tác động, xóa Pod để StatefulSet tạo lại
kubectl delete pod ledger-0
kubectl wait --for=condition=Ready pod/ledger-0 --timeout=180s

# Đọc lại sau khi Pod được tạo lại từ PVC tương ứng
kubectl exec ledger-0 -- redis-cli GET demo:key
~~~

Kết quả phụ thuộc việc Redis đã ghi bền vững thành công, volume còn khả dụng và không có lỗi khôi phục. **PVC tồn tại không bảo đảm tuyệt đối dữ liệu không mất**; trong bài lab này AOF được bật để minh họa ghi dữ liệu, không thay thế backup.

Khi thực hành xong, chú ý: xóa StatefulSet **thường không tự xóa PVC theo mặc định**; thao tác dọn volume có thể xóa dữ liệu. Chỉ thực hiện dọn khi chắc chắn đây là cluster lab và dữ liệu không còn cần thiết.

### 7.3. Quan sát Job

~~~bash
kubectl apply -f report-once.yaml
kubectl get job report-once
kubectl get pods -l job-name=report-once
kubectl logs job/report-once
kubectl describe job report-once
~~~

Bạn kỳ vọng Job chuyển thành `Complete` nếu container thoát `0`. Lệnh `kubectl get pods` có thể không còn thấy Pod sau khi bộ dọn TTL đã xóa Job cùng Pod phụ thuộc; vì thế hãy quan sát trước khi hết `ttlSecondsAfterFinished`. Với Job thất bại, xem `kubectl describe job`, Events và logs của từng Pod lần thử.

### 7.4. Quan sát CronJob

~~~bash
kubectl apply -f daily-check.yaml
kubectl get cronjob daily-check
kubectl describe cronjob daily-check
kubectl get jobs
~~~

Không cần chờ đến 02:00 để hiểu cấu trúc: **CronJob giữ lịch**, **Job giữ trạng thái hoàn thành** và **Pod thực thi container**. Job mới chỉ xuất hiện khi đến lịch hợp lệ hoặc khi bạn tạo một Job thủ công từ CronJob cho bài thử nghiệm:

~~~bash
# Tạo một lần chạy thử riêng từ mẫu CronJob
kubectl create job daily-check-manual --from=cronjob/daily-check
kubectl get job daily-check-manual
kubectl logs job/daily-check-manual
~~~

Không nên dựa vào việc xóa Job lịch sử hay chạy thử thủ công để kết luận lần chạy theo lịch thực sự thành công; theo dõi cả trạng thái và **kết quả nghiệp vụ** (chẳng hạn file báo cáo tồn tại, số bản ghi hợp lệ).

## 8. Quy trình phân loại một workload chưa biết

Khi nhận yêu cầu triển khai ứng dụng mới, hãy trả lời các câu hỏi sau bằng chứng cứ cụ thể:

1. **Lệnh khởi chạy có kết thúc không?** Nếu thành công rồi exit `0`, cân nhắc Job; nếu chạy theo lịch, cân nhắc CronJob. Nếu cần nghe HTTP/message lâu dài, xét Deployment/StatefulSet.
2. **Xóa một Pod có làm mất dữ liệu đúng đắn không?** Liệt kê mọi nơi ghi: RAM, `/tmp`, `emptyDir`, PVC, database, object storage, broker.
3. **Replica khác có thay thế replica cũ được không?** Nếu cần hostname/ordinal hoặc dữ liệu riêng theo replica, xem StatefulSet và cơ chế ứng dụng tương ứng.
4. **Khi retry, công việc có thể chạy hai lần không?** Xác định idempotency key, transaction, checkpoint, deduplication và thiết kế commit kết quả.
5. **Khi tăng replica, có cạnh tranh dữ liệu không?** Xem access mode của volume, giới hạn kết nối, khóa/partition của database, độ dài queue và khả năng phân tán.
6. **Phần nào cần được khôi phục trong sự cố node/zone?** Phân biệt khởi động lại tiến trình với phục hồi dữ liệu, cân nhắc backup/restore và mục tiêu RPO/RTO.
7. **Quan sát "thành công" bằng gì?** Dịch vụ dài hạn cần availability/latency; Job cần `Complete` **và** kết quả nghiệp vụ; stateful cần tính bền vững/nhất quán dữ liệu.

Ví dụ, một hệ thống xử lý hóa đơn có thể có **Deployment API stateless** nhận yêu cầu, **PostgreSQL stateful** lưu hóa đơn, **Deployment worker** tiêu thụ queue liên tục và **CronJob** đối soát cuối ngày. Đây là một hệ thống gồm nhiều kiểu workload; không cần ép tất cả thành một controller.

## 9. Sai lầm thường gặp và hệ quả

**"API có truy vấn database nên bắt buộc dùng StatefulSet."** Không đúng. Nếu dữ liệu và tính nhất quán nằm tại database bên ngoài Pod API, các bản sao API vẫn có thể stateless và dùng Deployment.

**"Stateless nghĩa là không có dữ liệu."** Không đúng. Stateless nói về sự độc lập của **phiên bản thực thi**; dữ liệu bền vững vẫn có thể tồn tại ở dịch vụ khác.

**"Gắn PVC là ứng dụng đã có HA."** Không đúng. PVC giải quyết một phần lưu trữ; HA còn cần replica/replication, failover, phân tán vị trí, backup và khôi phục.

**"StatefulSet tự đồng bộ dữ liệu giữa các Pod."** Không đúng. Mỗi ordinal có thể có PVC riêng nhưng database/broker vẫn cần giao thức replication, election và xử lý lỗi riêng.

**"Tăng replicas của Redis đơn lẻ thành 3 là có Redis cluster."** Không đúng. Ba Redis không được cấu hình thành cluster chỉ là ba instance độc lập, dễ dẫn tới kết quả sai khi client truy cập.

**"Job đã Complete thì chạy mãi như một service."** Không đúng. Kết thúc thành công là mục tiêu của Job; dịch vụ phục vụ request liên tục cần controller cho tiến trình dài hạn.

**"CronJob chạy chính xác một lần ở mọi thời điểm."** Không đúng. Cần tính đến delay, missed schedule, retry và thực thi trùng; xử lý idempotent ở tầng nghiệp vụ.

**"Job retry thì tác vụ chưa từng tạo tác động phụ."** Không đúng. Tác vụ có thể đã ghi vào database rồi chết trước khi trả `0`. Lần retry có thể ghi lại, vì thế phải thiết kế chống trùng.

**"Pod Ready nghĩa là dữ liệu stateful an toàn."** Không đúng. Readiness kiểm tra khả năng nhận traffic theo probe; không chứng minh có backup tốt, dữ liệu không mất hay replication khỏe.

**"Mọi dữ liệu ghi vào đĩa container đều tồn tại sau khi reschedule."** Không đúng. Filesystem ghi tạm/`emptyDir` không thay thế PVC hoặc hệ thống lưu trữ bền vững.

## 10. Bài tập tự kiểm tra

### Bài tập 1 — Chọn controller

Một dịch vụ tra cứu sản phẩm nhận HTTP request. Hai replica đều đọc cùng database được quản lý. Khi xóa một Pod, Pod khác vẫn phục vụ đúng; dịch vụ cần chạy 24/7. Bạn chọn controller nào và vì sao?

**Gợi ý đáp án:** **Deployment** cùng Service, readiness và tài nguyên phù hợp. Từng Pod tra cứu stateless; database là thành phần lưu state riêng.

### Bài tập 2 — Phân loại theo hai trục

Một quy trình import 500.000 dòng dữ liệu chạy khoảng 40 phút rồi exit. Nó lưu checkpoint và kết quả vào object storage. Tiến trình có "stateful" không? Có nên dùng StatefulSet?

**Gợi ý đáp án:** Đây là công việc **hữu hạn**, nên ưu tiên **Job**; nó có **trạng thái nghiệp vụ/checkpoint bền vững ở ngoài Pod** nhưng không nhất thiết cần Pod có ordinal/PVC riêng, vì vậy **không tự động cần StatefulSet**. Job phải hỗ trợ resume và tránh xử lý trùng khi retry.

### Bài tập 3 — Chẩn đoán lỗi sau scale

API đang chạy ổn với một Pod. Khi tăng lên bốn Pod, một số người dùng liên tục bị đăng xuất dù HTTP request vẫn trả `200`. Mỗi Pod lưu session trong RAM. Vấn đề nằm ở đâu?

**Gợi ý đáp án:** State phiên đăng nhập đang gắn với một Pod, trái với giả định replica hoán đổi được. Chuyển session sang kho dùng chung hoặc thiết kế token/stateless authentication thích hợp. Chỉ tăng replica hoặc bật sticky session không xử lý triệt để lỗi khi Pod mất.

### Bài tập 4 — Trường hợp StatefulSet

Ba Pod lưu dữ liệu độc lập vào ba PVC. Yêu cầu ứng dụng cần định danh từng thành viên trong nhóm và không thể dùng Pod khác thay thế tùy ý. Bạn cân nhắc controller nào? Điều gì vẫn phải xây dựng ở ứng dụng?

**Gợi ý đáp án:** Cân nhắc **StatefulSet** với headless Service và `volumeClaimTemplates`. Ứng dụng vẫn phải triển khai replication, membership, leader/quorum nếu cần; bổ sung backup/restore, chính sách cập nhật và theo dõi trạng thái dữ liệu.

### Bài tập 5 — CronJob gửi báo cáo

Job gửi email báo cáo 02:00 hàng ngày. Một lần chạy bị lỗi sau khi hệ thống email đã nhận thư nhưng trước khi Pod exit `0`. Job retry sẽ làm gì và bạn thiết kế ra sao?

**Gợi ý đáp án:** Retry có thể **gửi trùng email**. Sử dụng khóa công việc theo ngày/người nhận, bảng ghi trạng thái gửi hoặc cơ chế deduplication từ hệ thống gửi; giám sát cả Job status lẫn kết quả thực tế.

## 11. Ghi nhớ

| Bạn đang hỏi gì? | Câu trả lời cần tìm |
| --- | --- |
| **Workload có state không?** | Thứ gì cần giữ qua restart/thay Pod, và nó được lưu ở đâu? |
| **Pod có thay thế nhau được không?** | Có cần ordinal, hostname, volume riêng hoặc thứ tự khởi động? |
| **Tiến trình chạy tới khi nào?** | Phục vụ liên tục, kết thúc một lần hay lặp theo lịch? |
| **Khi lỗi/retry điều gì xảy ra?** | Mất state, ghi dữ liệu trùng, lịch bị lỡ hay cần tái đồng bộ? |
| **Kubernetes nên quản lý bằng gì?** | Thường là Deployment, StatefulSet, Job hoặc CronJob tùy đặc tính trên |

Điểm phân biệt cốt lõi là: **stateless/stateful nói về phụ thuộc trạng thái của từng phiên bản chạy; run-to-completion nói về vòng đời công việc**. Khi nhận diện đúng hai trục này, bạn mới có cơ sở chọn controller, Service, PVC, chiến lược scheduling, quyền RBAC, cách autoscale và tiêu chí giám sát phù hợp. Kubernetes sẽ duy trì **trạng thái mong muốn của workload**, nhưng **tính đúng đắn và độ bền của dữ liệu nghiệp vụ** vẫn phải được thiết kế, thử nghiệm và vận hành có chủ đích.
