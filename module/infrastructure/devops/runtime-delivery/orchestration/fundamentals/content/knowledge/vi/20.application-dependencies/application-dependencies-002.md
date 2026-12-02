# Thiết kế khởi động khi cơ sở dữ liệu hoặc dịch vụ phụ thuộc chưa sẵn sàng

## Vì sao ứng dụng không nên giả định dependency luôn sẵn sàng?

Một ứng dụng thường phụ thuộc vào database, cache, message broker, dịch vụ xác thực, API nội bộ hoặc kho lưu trữ. Khi Pod được tạo, các thành phần này có thể chưa khởi động xong, đang phục hồi sau sự cố, đang rollout hoặc tạm thời không truy cập được.

Trong Kubernetes, việc Pod được lập lịch và container bắt đầu chạy không có nghĩa mọi dịch vụ mà ứng dụng cần đã sẵn sàng. Deployment của API, database và message broker thường được controller quản lý độc lập. Kubernetes không mặc định khởi động chúng theo thứ tự phụ thuộc nghiệp vụ. Ứng dụng có thể được tạo trước database; DNS đã phân giải được tên Service nhưng database vẫn chưa nhận kết nối; hoặc Service đã tồn tại nhưng chưa có endpoint Ready.

Nếu ứng dụng thoát ngay khi kết nối database thất bại, kubelet có thể liên tục khởi động lại container. Điều đó tạo vòng lặp restart trong lúc database đang phục hồi và làm chậm quá trình khởi động toàn hệ thống. Nếu ứng dụng vẫn báo Ready dù không thể xử lý request cần database, Service có thể gửi lưu lượng đến Pod đang lỗi.

Thiết kế tốt cần phân biệt **tiến trình đã khởi động**, **ứng dụng có thể nhận yêu cầu** và **các dependency đang hoạt động**. Ứng dụng nên có cách thử kết nối lại, công bố readiness đúng với khả năng phục vụ và xử lý lỗi dependency sau khi đã chạy.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần thiết kế vòng đời khởi động của workload khi database hoặc dịch vụ phụ thuộc chưa sẵn sàng, phối hợp application retry với Kubernetes probes, và chẩn đoán lỗi DNS, Service, mạng, xác thực hoặc trạng thái dependency.

## Phân biệt các trạng thái của dependency

Không nên gộp mọi tình huống “không kết nối được” thành một lỗi giống nhau. Một dependency có thể ở các trạng thái:

- **Chưa được tạo:** Service hoặc database workload chưa tồn tại.
- **Đang khởi động:** Pod đã chạy nhưng database đang replay log, mở file hoặc khôi phục dữ liệu.
- **Chưa có endpoint Ready:** Service tồn tại nhưng Pod đích chưa đạt readiness.
- **Có endpoint nhưng chưa phục vụ:** cổng đã mở nhưng ứng dụng chưa hoàn tất khởi tạo hoặc chưa nhận truy vấn.
- **Tạm thời gián đoạn:** node, mạng, DNS, storage hoặc dịch vụ đang chuyển trạng thái.
- **Cấu hình sai hoặc không tương thích:** hostname sai, Secret thiếu, mật khẩu không đúng, chứng chỉ hết hạn, schema chưa được nâng cấp hoặc giao thức không tương thích.

Các trạng thái này cần cách xử lý khác nhau. Lỗi timeout hoặc connection refused có thể là tạm thời và phù hợp với retry. Sai thông tin xác thực hoặc hostname thường không tự hết khi chờ; ứng dụng cần báo lỗi cấu hình rõ ràng để nhóm vận hành sửa.

Một kết nối TCP thành công cũng chưa chứng minh dependency sẵn sàng về mặt nghiệp vụ. Database có thể nhận TCP nhưng từ chối đăng nhập, thiếu schema hoặc đang ở chế độ chỉ đọc. Health check cần phản ánh đúng mức khả năng mà ứng dụng yêu cầu.

## Kubernetes không bảo đảm thứ tự khởi động giữa các Deployment

Mỗi Deployment có controller riêng. Khi áp dụng manifest cho nhiều Deployment, Kubernetes không tự suy ra rằng database phải Ready trước API, hoặc message broker phải hoạt động trước worker. Thứ tự file YAML, thứ tự tài nguyên trong một lệnh apply hay thứ tự tạo Pod không phải hợp đồng sẵn sàng của dependency.

~~~mermaid
flowchart TD
    Apply[Apply các manifest] --> DB[Deployment database]
    Apply --> API[Deployment API]
    Apply --> Worker[Deployment worker]
    DB --> DBPod[Database Pod khởi động]
    API --> APIPod[API Pod khởi động]
    Worker --> WorkerPod[Worker Pod khởi động]
    DBPod --> DBReady[Database Ready]
    APIPod --> APICheck[API kiểm tra dependency]
    WorkerPod --> WorkerCheck[Worker kiểm tra broker/database]
    DBReady --> APICheck
    DBReady --> WorkerCheck
~~~

Các Pod có thể được tạo và khởi động song song. Ứng dụng phải tự xử lý việc dependency chưa sẵn sàng, thông qua logic kết nối lại, readiness và nếu cần một bước chờ có giới hạn.

Ngay cả khi database Ready trước API, dependency vẫn có thể mất kết nối sau đó. Vì vậy, một lần kiểm tra thành công trước khi khởi động không thay thế cơ chế phục hồi trong suốt vòng đời ứng dụng.

## Thiết kế ưu tiên: tiến trình chạy, retry dependency và readiness phản ánh khả năng phục vụ

Với phần lớn dịch vụ, cách tiếp cận linh hoạt là để tiến trình ứng dụng khởi động, nạp cấu hình và bắt đầu thử kết nối dependency trong nền. Khi dependency bắt buộc chưa sẵn sàng, ứng dụng giữ trạng thái chưa sẵn sàng và tiếp tục thử lại. Khi kết nối cùng các bước khởi tạo cần thiết thành công, readiness mới chuyển sang thành công.

Luồng này giúp container không phải restart chỉ vì database khởi động chậm:

1. Tiến trình đọc cấu hình, kiểm tra các giá trị bắt buộc và mở health endpoint.
2. Thành phần quản lý kết nối thử kết nối database hoặc dịch vụ phụ thuộc.
3. Nếu gặp lỗi tạm thời, ứng dụng chờ rồi thử lại theo chính sách backoff.
4. Readiness trả trạng thái chưa sẵn sàng khi dependency bắt buộc chưa đáp ứng.
5. Khi dependency hoạt động và ứng dụng đã hoàn tất khởi tạo, readiness chuyển sang sẵn sàng.
6. Nếu dependency gián đoạn sau đó, ứng dụng xử lý reconnect và cập nhật readiness theo hợp đồng phục vụ.

~~~mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Connecting: Nạp cấu hình và mở health endpoint
    Connecting --> Waiting: Dependency chưa sẵn sàng
    Waiting --> Connecting: Retry sau backoff
    Connecting --> Ready: Kết nối và khởi tạo thành công
    Ready --> Degraded: Dependency bắt buộc bị gián đoạn
    Degraded --> Ready: Reconnect và phục hồi thành công
    Starting --> Failed: Cấu hình không hợp lệ hoặc lỗi không thể phục hồi
    Connecting --> Failed: Lỗi vĩnh viễn cần can thiệp
~~~

Cách triển khai cụ thể phụ thuộc ứng dụng. Một số framework tạo connection pool trong nền; một số cần trì hoãn việc đăng ký consumer hoặc khởi tạo module. Điều quan trọng là ứng dụng không báo Ready trước khi có thể thực hiện các chức năng mà Service định tuyến đến nó.

### Retry với backoff và jitter

Không nên thử kết nối liên tục trong một vòng lặp không có thời gian chờ. Nếu hàng chục Pod cùng khởi động và database chưa sẵn sàng, chúng có thể đồng loạt tạo một lượng lớn kết nối trong thời gian ngắn. Đây là hiện tượng thundering herd.

Một chính sách retry thường có:

- **Timeout cho mỗi lần kết nối:** giới hạn thời gian chờ một lần thử.
- **Exponential backoff:** tăng thời gian chờ sau mỗi lần thất bại.
- **Jitter:** thêm độ ngẫu nhiên để các Pod không thử lại cùng một thời điểm.
- **Giới hạn backoff tối đa:** tránh chờ quá lâu giữa hai lần thử.
- **Phân loại lỗi:** retry lỗi tạm thời; báo lỗi rõ ràng với cấu hình sai hoặc lỗi không thể phục hồi.
- **Ngân sách kết nối:** giới hạn số kết nối đồng thời và tốc độ reconnect.

Ví dụ pseudocode:

~~~text
delay = initialDelay
while application_is_running:
    try:
        connection = connect(timeout=connectionTimeout)
        validate_required_database_state(connection)
        mark_dependency_ready()
        maintain_connection_pool()
    catch transient_error:
        mark_dependency_not_ready()
        sleep(delay + random_jitter())
        delay = min(delay * 2, maximumDelay)
    catch permanent_configuration_error:
        report_configuration_error()
        stop_or_wait_for_operator_action()
~~~

Đây là mô hình minh họa, không phải mã có thể chạy trực tiếp. Ứng dụng cần phân loại lỗi theo driver và dependency cụ thể. Khi kết nối phục hồi, cần reset backoff để những lần gián đoạn tiếp theo không kế thừa thời gian chờ quá lớn.

Không phải dependency nào cũng nên làm ứng dụng chưa Ready. Nếu cache chỉ là tối ưu hiệu năng và ứng dụng có thể hoạt động khi cache vắng mặt, ứng dụng có thể tiếp tục phục vụ ở chế độ suy giảm. Nếu database là nơi lưu trạng thái giao dịch bắt buộc, readiness thường cần phản ánh việc không thể xử lý các request cần database.

## Phân biệt startup, liveness và readiness khi dependency lỗi

Kubernetes probes kiểm tra container theo các mục đích riêng. Dùng sai probe có thể biến sự cố dependency thành vòng lặp restart.

| Probe | Mục tiêu | Cách xử lý dependency chưa sẵn sàng |
| --- | --- | --- |
| Startup | Xác nhận ứng dụng đã hoàn tất giai đoạn khởi động | Có thể phản ánh bước khởi tạo bắt buộc nếu ứng dụng không thể hoàn tất startup khi thiếu dependency; cần đặt ngân sách phù hợp |
| Liveness | Xác định tiến trình có còn hoạt động và có thể tự phục hồi không | Thường không nên thất bại chỉ vì database hoặc API bên ngoài tạm thời không truy cập được |
| Readiness | Xác định Pod có thể nhận request theo hợp đồng phục vụ không | Nên thất bại khi dependency bắt buộc khiến ứng dụng không thể xử lý request |

Với mô hình ứng dụng khởi động độc lập và retry trong nền, startup probe có thể kiểm tra tiến trình cùng thành phần nội bộ đã khởi tạo; readiness kiểm tra khả năng phục vụ; liveness kiểm tra trạng thái nội bộ mà restart thực sự có ích.

Nếu ứng dụng không thể mở listener hoặc hoàn tất bước startup trước khi có dependency bắt buộc, startup probe có thể kiểm tra điều kiện đó. Khi ấy, **failureThreshold** và **periodSeconds** phải cho đủ thời gian phục hồi hợp lý. Cần tránh đặt liveness quá sớm để nó restart container trong khi startup probe vẫn đang chờ.

Ví dụ Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      containers:
        - name: api
          image: registry.example.com/commerce/order-api:v3.2.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: DATABASE_HOST
              value: postgres.data.svc.cluster.local
            - name: DATABASE_PORT
              value: "5432"
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

Trong ví dụ, ứng dụng cung cấp ba endpoint riêng. Đường dẫn startup phản ánh khởi tạo nội bộ đã hoàn tất; đường dẫn live phản ánh tiến trình còn hoạt động; đường dẫn ready chỉ trả thành công khi API có thể xử lý các request cần database. Ứng dụng tiếp tục retry kết nối ở nền trong lúc readiness chưa thành công.

Ngân sách startup trong ví dụ xấp xỉ 300 giây theo chu kỳ và ngưỡng đã đặt. Nếu ứng dụng khởi động độc lập với database, không cần kéo dài startup chỉ để chờ database; readiness có thể giữ Pod khỏi Service cho đến khi dependency sẵn sàng.

Liveness không nên gọi database ở mỗi lần kiểm tra. Nếu database bị quá tải hoặc bảo trì, mọi API Pod có thể bị restart cùng lúc, làm mất connection pool, tạo thêm tải khởi động và khiến database khó phục hồi hơn.

## Khi nào nên dùng init container để chờ dependency?

Init container chạy trước container ứng dụng trong cùng Pod. Chúng hữu ích khi có một điều kiện tiên quyết thật sự cần hoàn tất trước khi ứng dụng bắt đầu, ví dụ tải một artifact bắt buộc hoặc chờ một endpoint có thể kiểm tra được.

Init container có thể chờ database mở cổng và chấp nhận kết nối trước khi container ứng dụng bắt đầu. Tuy nhiên, đây là bước chờ ở thời điểm khởi động, không bảo đảm database sẽ luôn sẵn sàng sau đó. Ứng dụng vẫn phải có retry và xử lý mất kết nối trong thời gian chạy.

Ví dụ sau dùng image client PostgreSQL có công cụ **pg_isready**. Image này cần được chọn và kiểm soát phiên bản trong môi trường thực tế:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-api
  namespace: analytics
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-api
  template:
    metadata:
      labels:
        app: report-api
    spec:
      initContainers:
        - name: wait-for-database
          image: postgres:16
          command:
            - /bin/sh
            - -c
            - |
              attempts=0
              until pg_isready -h postgres.data.svc.cluster.local -p 5432 -t 2; do
                attempts=$((attempts + 1))
                if [ "$attempts" -ge 60 ]; then
                  echo "Database did not become ready within the wait window"
                  exit 1
                fi
                sleep 5
              done
      containers:
        - name: api
          image: registry.example.com/analytics/report-api:v1.4.0
          ports:
            - name: http
              containerPort: 8080
~~~

Init container thử tối đa 60 lần, mỗi lần cách nhau 5 giây, với timeout kết nối ngắn. Nếu hết lượt, init container thoát lỗi và Pod chưa khởi động container ứng dụng. Kubelet có thể thử lại init container theo vòng đời Pod; vì vậy, giới hạn trong script là giới hạn của mỗi lượt chạy, không phải deadline tổng thể của Pod.

Công cụ **pg_isready** xác nhận PostgreSQL đang chấp nhận kết nối ở mức server, nhưng không chứng minh credential ứng dụng đúng, database/schema đã sẵn sàng hoặc truy vấn nghiệp vụ thành công. Cần kiểm tra xác thực và schema ở bước phù hợp.

Init container có các giới hạn cần cân nhắc:

- Pod không thể Ready cho đến khi init container hoàn tất.
- Nếu dependency chưa bao giờ sẵn sàng, rollout có thể bị chặn.
- Một lần chờ thành công không bảo vệ ứng dụng trước sự cố dependency xảy ra sau đó.
- Cấu hình DNS, NetworkPolicy và image client của init container cũng phải hoạt động.
- Các Pod mới có thể cùng chờ và tạo tải lên dependency khi nó vừa phục hồi.

Chỉ dùng init container khi việc chờ trước khi chạy ứng dụng thực sự cần thiết. Nếu ứng dụng có thể khởi động và retry trong nền, mô hình readiness thường linh hoạt hơn.

## Không chạy database migration đồng thời từ mọi replica

Một dạng phụ thuộc thường gặp là schema database. Ứng dụng phiên bản mới cần cột hoặc bảng mới, nhưng database hiện tại chưa được migration. Nếu mọi replica cùng chạy migration trong lúc khởi động, có thể xảy ra tranh chấp khóa, chạy lặp thao tác hoặc tạo rollout khó dự đoán.

Nên tách migration thành một bước triển khai riêng, thường là Job được pipeline hoặc quy trình phát hành điều khiển:

1. Xác minh database đã sẵn sàng và credential migration hợp lệ.
2. Chạy một Job migration với quyền tối thiểu cần thiết.
3. Migration dùng khóa hoặc cơ chế serialization để tránh nhiều lần chạy đồng thời.
4. Kiểm tra kết quả và schema version.
5. Chỉ triển khai phiên bản ứng dụng yêu cầu schema mới sau khi migration hoàn tất.
6. Giữ tương thích ngược trong giai đoạn rollout nếu phiên bản cũ và mới có thể chạy song song.

Ví dụ Job migration minh họa:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: order-schema-migration
  namespace: commerce
spec:
  backoffLimit: 2
  activeDeadlineSeconds: 600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: registry.example.com/commerce/order-api:v3.2.0
          command:
            - /app/migrate
          env:
            - name: DATABASE_HOST
              value: postgres.data.svc.cluster.local
            - name: DATABASE_PORT
              value: "5432"
~~~

Ví dụ chỉ minh họa Job chạy migration. Trong production, cần cấp credential qua Secret hoặc secret manager, giới hạn quyền database, cấu hình kết nối, log và cơ chế khóa migration. Không đặt mật khẩu trực tiếp trong manifest.

Với thay đổi schema lớn, mô hình **expand-and-contract** giúp rollout an toàn: thêm cấu trúc mới tương thích với phiên bản cũ, triển khai ứng dụng có thể dùng cả hai cấu trúc, chuyển dữ liệu, rồi mới loại bỏ cấu trúc cũ trong một lần phát hành sau. Không nên triển khai migration phá vỡ tương thích trong khi replica cũ vẫn đang phục vụ.

## Service discovery và readiness của dependency

Ứng dụng nên kết nối đến tên Service ổn định thay vì địa chỉ IP của Pod. Ví dụ **postgres.data.svc.cluster.local** là tên DNS đầy đủ cho Service **postgres** trong namespace **data** với cluster domain mặc định thường dùng. Cluster có thể cấu hình domain khác.

Tuy nhiên, cần phân biệt ba điều:

1. **DNS phân giải được:** tên Service có bản ghi phù hợp.
2. **Service có endpoint:** EndpointSlice phản ánh Pod đích được chọn và trạng thái endpoint.
3. **Dependency sẵn sàng về nghiệp vụ:** database hoặc dịch vụ thực sự chấp nhận và xử lý yêu cầu cần thiết.

DNS phân giải thành công không có nghĩa database đã sẵn sàng. Service ClusterIP có thể tồn tại khi EndpointSlice chưa có endpoint Ready. Một cổng TCP có thể mở nhưng đăng nhập hoặc truy vấn vẫn thất bại.

Khi kiểm tra dependency, cần xác minh tên, namespace, port, protocol, selector, endpoint, NetworkPolicy, TLS và credential. Không dùng IP Pod cố định vì Pod có thể được thay thế và nhận địa chỉ mới.

## Dependency bắt buộc và dependency tùy chọn

Không phải mọi dependency đều có cùng mức quan trọng. Ứng dụng nên phân loại trước khi quyết định readiness.

| Loại dependency | Ví dụ | Hành vi khởi động phù hợp |
| --- | --- | --- |
| Bắt buộc để phục vụ chức năng cốt lõi | Database lưu giao dịch, dịch vụ xác thực bắt buộc | Retry có kiểm soát; readiness chưa thành công cho đến khi chức năng cốt lõi hoạt động |
| Quan trọng nhưng có thể suy giảm | Cache, search index phụ trợ | Khởi động với chế độ suy giảm nếu ứng dụng có fallback an toàn; theo dõi và phục hồi nền |
| Tùy chọn hoặc chỉ dùng cho một tính năng | Dịch vụ gợi ý, analytics không đồng bộ | Không chặn toàn bộ ứng dụng; chỉ tắt hoặc suy giảm tính năng phụ thuộc |
| Chỉ cần trong một bước triển khai | Schema migration, seed dữ liệu | Chạy bằng Job hoặc quy trình release riêng, không để mọi replica tự chạy |

Nếu cache không sẵn sàng nhưng ứng dụng có thể đọc trực tiếp database, có thể giữ readiness thành công và theo dõi tỷ lệ cache miss. Nếu database giao dịch không truy cập được và API không thể ghi đơn hàng, readiness của API thường nên thất bại để Service không định tuyến request mới đến Pod đó.

Với ứng dụng chỉ có một số endpoint phụ thuộc một dịch vụ tùy chọn, readiness toàn Pod cần phản ánh hợp đồng của toàn Service. Nếu cần mức kiểm soát chi tiết theo tính năng, có thể dùng metric hoặc health endpoint riêng; không nên đánh dấu toàn Pod NotReady chỉ vì một tính năng phụ trợ không hoạt động nếu phần chức năng cốt lõi vẫn phục vụ đúng.

## Tránh vòng phụ thuộc khởi động

Một lỗi thiết kế khác là các dịch vụ chờ lẫn nhau:

- API A chỉ khởi động khi API B Ready.
- API B chỉ khởi động khi API A Ready.

Cả hai Pod đều không thể đạt readiness, dù tiến trình có thể chạy bình thường. Tình huống này tạo deadlock ở cấp khởi động.

Cần xác định dependency thực sự cần để tiến trình khởi động hay chỉ cần khi xử lý một loại request. Một số nguyên tắc:

- Tránh yêu cầu hai dịch vụ cùng chờ readiness của nhau trước khi mở listener.
- Khởi động thành phần nền tảng tối thiểu trước, sau đó kết nối dependency bất đồng bộ.
- Dùng queue hoặc sự kiện để tách các bước khởi tạo không cần đồng bộ.
- Đặt timeout và retry cho mọi kết nối mạng.
- Có trạng thái degraded rõ ràng thay vì chờ vô hạn mà không có tín hiệu quan sát.
- Thiết kế readiness theo khả năng phục vụ, không theo danh sách mọi dịch vụ mà ứng dụng từng gọi.

Một dependency graph rõ ràng giúp xác định thứ tự migration, bootstrap và release. Tuy nhiên, graph không loại bỏ nhu cầu retry vì dependency có thể gián đoạn bất kỳ lúc nào sau khi hệ thống đã chạy.

## Rollout khi dependency chưa sẵn sàng

Readiness ảnh hưởng trực tiếp đến quá trình rollout Deployment. Pod mới chưa Ready sẽ chưa được tính là bản sao sẵn sàng và không nhận traffic thông thường qua Service. Deployment controller có thể chờ theo chiến lược rollout, **maxSurge**, **maxUnavailable** và **progressDeadlineSeconds**.

Nếu database chưa sẵn sàng, toàn bộ Pod mới có thể ở trạng thái NotReady. Rollout có thể không tiến triển và cuối cùng báo ProgressDeadlineExceeded. Điều đó không tự động chứng minh image mới bị lỗi; cần xem dependency, event và log ứng dụng.

Một số nguyên tắc triển khai:

- Đảm bảo dependency và schema cần thiết sẵn sàng trước khi rollout phiên bản ứng dụng phụ thuộc vào chúng.
- Dùng readiness để ngăn Pod mới nhận request trước khi nó phục vụ được.
- Chọn maxUnavailable và maxSurge phù hợp để giữ đủ capacity khi Pod mới chờ dependency.
- Đặt progressDeadlineSeconds đủ dài cho quá trình khởi động và phục hồi hợp lý, nhưng vẫn phát hiện rollout bị kẹt.
- Giữ schema tương thích với phiên bản cũ trong thời gian rollout.
- Theo dõi số Pod Ready, EndpointSlice và tỷ lệ lỗi request trong suốt quá trình triển khai.

Lệnh theo dõi rollout:

~~~bash
kubectl rollout status deployment/order-api -n commerce
kubectl rollout history deployment/order-api -n commerce
kubectl get pods -n commerce -o wide
kubectl get endpointslices -n commerce -l kubernetes.io/service-name=order-api
~~~

Nếu rollout bị chặn, không nên tăng timeout hoặc xóa Pod ngay lập tức. Trước tiên xác định ứng dụng đang chờ dependency nào, lỗi thuộc DNS, network, authentication, database recovery hay schema.

## Chẩn đoán ứng dụng không khởi động được

Điều tra theo từng lớp giúp tránh thay đổi nhiều cấu hình cùng lúc:

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| CrashLoopBackOff khi database chưa lên | Ứng dụng thoát ngay khi kết nối lỗi hoặc startup/liveness quá gắt | Xem log lần trước, exit code, retry logic và probe |
| Pod Running nhưng NotReady | Readiness đang chờ dependency hoặc endpoint lỗi | Describe Pod, log ứng dụng, health endpoint và condition |
| Could not resolve host | DNS, tên Service hoặc namespace sai | Kiểm tra Service, DNS config và phân giải từ Pod |
| Connection refused | Service chưa có backend, Pod chưa listen hoặc sai port | Kiểm tra Service, EndpointSlice, targetPort và container port |
| Timeout | NetworkPolicy, route, firewall, dependency quá tải hoặc packet loss | Kiểm tra ingress/egress policy, network path và metric |
| 401 hoặc password authentication failed | Credential sai, Secret cũ hoặc quyền database chưa được cấp | Kiểm tra Secret reference, rotation và database role |
| TLS certificate error | CA, hostname, SAN hoặc thời hạn chứng chỉ không đúng | Kiểm tra trust bundle và cấu hình TLS |
| Kết nối thành công nhưng truy vấn lỗi | Schema chưa migration, database read-only hoặc quyền thiếu | Kiểm tra schema version, role và trạng thái database |
| Rollout ProgressDeadlineExceeded | Pod mới không đạt Ready hoặc rollout bị chặn | Kiểm tra rollout status, events, probes và dependency graph |

Các lệnh hữu ích:

~~~bash
# Kiểm tra Pod, event và log
kubectl get pods -n commerce -o wide
kubectl describe pod <pod-name> -n commerce
kubectl logs <pod-name> -n commerce -c api
kubectl logs <pod-name> -n commerce -c api --previous
kubectl get events -n commerce --sort-by=.lastTimestamp

# Kiểm tra Service và EndpointSlice của dependency
kubectl get svc -n data
kubectl get endpointslices -n data
kubectl describe svc postgres -n data

# Kiểm tra NetworkPolicy và rollout
kubectl get networkpolicy -A
kubectl rollout status deployment/order-api -n commerce
kubectl describe deployment order-api -n commerce
~~~

Nếu container có công cụ phù hợp, có thể thử phân giải DNS và kiểm tra cổng từ chính Pod:

~~~bash
kubectl exec -n commerce <pod-name> -- nslookup postgres.data.svc.cluster.local
kubectl exec -n commerce <pod-name> -- nc -vz postgres.data.svc.cluster.local 5432
~~~

Không phải image production nào cũng có **nslookup** hoặc **nc**. Có thể dùng Pod debug được tổ chức phê duyệt trong cùng namespace, nhưng cần áp dụng NetworkPolicy và ServiceAccount phù hợp để kết quả phản ánh đúng đường kết nối của ứng dụng.

## Checklist thiết kế trước khi đưa ứng dụng vào cluster

1. Liệt kê dependency bắt buộc, tùy chọn và dependency chỉ cần trong bước triển khai.
2. Xác định điều kiện để tiến trình được xem là đã khởi động và điều kiện để ứng dụng được xem là Ready.
3. Thiết kế retry với timeout, exponential backoff, jitter và giới hạn kết nối.
4. Phân loại lỗi tạm thời với lỗi cấu hình hoặc lỗi không thể phục hồi.
5. Không để liveness thất bại chỉ vì một dependency bên ngoài tạm thời mất kết nối.
6. Dùng readiness để ngăn traffic đến Pod chưa thể phục vụ chức năng cốt lõi.
7. Chỉ dùng init container khi cần một prerequisite trước khi chạy ứng dụng; vẫn phải có reconnect lúc runtime.
8. Tách schema migration thành Job hoặc bước release có kiểm soát, tránh mọi replica cùng migration.
9. Dùng DNS Service ổn định, kiểm tra EndpointSlice, port, NetworkPolicy và TLS.
10. Kiểm thử database khởi động chậm, mất kết nối sau startup, credential sai và dependency phục hồi.
11. Theo dõi log, metric kết nối, retry count, readiness, rollout và lỗi nghiệp vụ.
12. Diễn tập rollout khi dependency unavailable và xác minh ứng dụng phục hồi khi dependency trở lại.

Ứng dụng trong Kubernetes cần coi dependency là thành phần có thể chậm, gián đoạn hoặc thay đổi trạng thái bất cứ lúc nào. Retry giúp ứng dụng phục hồi kết nối; readiness ngăn Pod nhận traffic khi chưa thể phục vụ; liveness chỉ nên kích hoạt restart khi tiến trình thực sự cần được khởi động lại. Init container và Job migration hỗ trợ các bước tiên quyết có kiểm soát, nhưng không thay thế khả năng reconnect trong thời gian chạy. Thiết kế các cơ chế này cùng nhau giúp rollout ổn định và giảm sự cố dây chuyền khi database hoặc dịch vụ phụ thuộc chưa sẵn sàng.
