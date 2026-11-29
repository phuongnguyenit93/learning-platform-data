# Chạy migration hoặc tác vụ nền mà không vô tình thực thi trùng ở mọi bản sao

## 1. Vì sao ứng dụng Java chạy nhiều replicas dễ thực thi trùng?

Kubernetes quản lý workload dựa trên **trạng thái mong muốn**. Với Deployment có `replicas: 4`, controller tạo bốn Pod chạy cùng image và cùng cấu hình. Mỗi Pod khởi động một tiến trình Java độc lập. Nếu chương trình thực hiện tác vụ tại thời điểm startup hoặc có bộ lập lịch nội bộ, **cả bốn tiến trình đều có cơ hội chạy tác vụ đó**.

Các tình huống phổ biến:

- **Spring Boot tự chạy Flyway/Liquibase khi startup:** mỗi replica đều khởi tạo thành phần migration, tranh khóa migration hoặc kết nối tới database. Flyway/Liquibase có cơ chế theo dõi migration đã áp dụng và điều phối phù hợp trong các cấu hình hỗ trợ, nhưng không nên dùng điều đó làm lý do mặc định để mọi Pod chạy migration khi scale.
- **`@Scheduled` trong ứng dụng:** mỗi instance có scheduler riêng; tác vụ gửi báo cáo lúc 02:00 có thể được thực thi bốn lần.
- **`CommandLineRunner`, `ApplicationRunner`, `@PostConstruct`, listener khi khởi động:** cùng callback chạy trên từng tiến trình Java.
- **`initContainer` có lệnh thay đổi database:** initContainer chạy theo **từng Pod**; một rollout, restart hoặc scale có thể tạo thêm lượt chạy.
- **Deployment RollingUpdate:** một thời điểm có thể tồn tại Pod phiên bản cũ lẫn mới, thậm chí có Pod **surge** bổ sung. Tác vụ nền từ cả hai phiên bản có thể đồng thời hoạt động.

Ví dụ, dịch vụ `orders-api` có ba replicas, HPA cho phép tăng đến sáu và Deployment có `maxSurge: 1`. Đặt một lệnh tạo invoice hàng ngày trong `@Scheduled` của cùng application không tạo ra “một bộ lập lịch dùng chung”; có thể có nhiều tiến trình gọi cùng nghiệp vụ trong cùng khoảng thời gian.

**Mục tiêu bài học:** chọn đúng cơ chế cho schema migration, tác vụ một lần, tác vụ định kỳ và worker liên tục; tổ chức luồng phát hành an toàn; dùng Job/CronJob hoặc điều phối leader khi thích hợp; và thiết kế **idempotency, khóa, retry, quan sát và quyền truy cập** để việc thực thi trùng không làm sai dữ liệu.

## 2. Phân loại công việc trước khi chọn giải pháp

| Loại công việc | Ví dụ Java | Cơ chế thường phù hợp | Bảo đảm còn phải thiết kế |
| --- | --- | --- | --- |
| **Migration theo phiên bản** | Flyway/Liquibase đổi schema database. | Job riêng chạy trước rollout, hoặc một quy trình migration được kiểm soát ngoài cluster. | Schema versioning, migration lock, tương thích ngược, kiểm tra kết quả và backup. |
| **Tác vụ một lần theo release** | Backfill dữ liệu, chuyển định dạng bản ghi. | Job có tên theo release; có thể tách thành nhiều đợt nhỏ. | Checkpoint, idempotency, giới hạn tải, resume/retry. |
| **Tác vụ định kỳ** | Chốt sổ, gửi email báo cáo mỗi ngày. | CronJob hoặc scheduler tập trung. | Không nhân đôi nghiệp vụ khi schedule/retry trùng; xử lý missed execution và múi giờ. |
| **Worker xử lý liên tục** | Đọc Kafka/RabbitMQ/SQS, xử lý đơn hàng. | Deployment nhiều replicas, nhóm consumer/queue phù hợp. | Acknowledge/offset đúng, idempotent consumer, retry và dead-letter. |
| **Chỉ một active instance cùng lúc** | Điều phối quét dữ liệu ngoài, leader cho một controller. | Kubernetes Lease/leader election, khóa database hoặc hệ điều phối chuyên dụng. | Lease expiry, fencing, takeover và xử lý side effect khi leader cũ còn chạy. |

**Câu hỏi thiết kế quan trọng nhất** là: cần “một đối tượng công việc được yêu cầu”, “chỉ một tiến trình đang giữ quyền thực thi”, hay “mỗi đơn vị nghiệp vụ chỉ được ghi nhận một lần”? Ba điều này **không tương đương**.

Kubernetes `Job` và `CronJob` hỗ trợ quản lý vòng đời và retry, nhưng **không cung cấp bảo đảm exactly-once cho side effect ở database hoặc dịch vụ bên ngoài**. Nếu Pod chết sau khi database commit nhưng trước khi Kubernetes ghi nhận Job thành công, hệ thống có thể cần thử lại. Tác vụ vì vậy vẫn cần chịu được việc chạy lại.

## 3. Điểm dễ gây trùng trong Spring Boot

### 3.1. Migration tự động khi startup

Trong ứng dụng Spring Boot có tích hợp Flyway hoặc Liquibase, tính năng tự chạy migration khi tạo application context rất thuận tiện ở môi trường đơn giản. Với nhiều replicas, nó liên kết thay đổi schema vào quá trình tạo từng Pod. Hệ quả:

1. Pod mới chưa Ready vì còn chờ migration lock hoặc migration chạy dài.
2. Rollout có thể tiến chậm hoặc timeout, dù Pod cũ còn đang phục vụ.
3. Khi migration không tương thích phiên bản cũ, những Pod đang nhận traffic có thể lỗi ngay trước khi Pod mới Ready.
4. Nếu migration thất bại hoặc bị gián đoạn, nhiều Pod cùng thử startup, gây khó xác định nguyên nhân.
5. Scale theo HPA hoặc node replacement cũng có thể kích hoạt logic startup không nên chạy lại ở thời điểm đó.

Với quy trình **migration tách khỏi runtime của ứng dụng**, có thể cấu hình tắt auto-migration trong các Pod web. Ví dụ environment variables của Spring Boot, chỉ áp dụng với thư viện tương ứng thực sự được dùng:

~~~yaml
env:
  - name: SPRING_FLYWAY_ENABLED
    value: "false"
  - name: SPRING_LIQUIBASE_ENABLED
    value: "false"
~~~

Nếu dùng Flyway thì kiểm tra chính cấu hình Flyway; nếu dùng Liquibase thì kiểm tra Liquibase. Tránh chạy cả hai trên cùng schema mà không có thiết kế rõ ràng. Một process chuyên dụng với image/artifact migration sẽ chịu trách nhiệm thực thi trong bước triển khai được phê duyệt.

**Không nên chỉ dựa vào `replicas: 1`** để chống chạy trùng: Deployment có thể tạo Pod thay thế, Pod cũ chưa thoát, Job được chạy lại, hoặc hai pipeline phát hành cùng lúc.

### 3.2. `@Scheduled` là scheduler cục bộ của JVM

Ví dụ cấu hình:

~~~java
@Configuration
@EnableScheduling
class SchedulingConfiguration {
}

@Component
class DailyBillingTask {
    @Scheduled(cron = "0 0 2 * * *", zone = "Asia/Ho_Chi_Minh")
    public void closeDailyBooks() {
        // Gọi nghiệp vụ chốt sổ.
    }
}
~~~

Mỗi instance Spring có scheduling được bật sẽ tự chạy phương thức. Nếu Deployment có bốn replicas, có thể xảy ra bốn yêu cầu nghiệp vụ cho cùng một ngày. Thêm `synchronized`, `ReentrantLock` hoặc `AtomicBoolean` vào JVM **chỉ khóa trong một tiến trình**, không điều phối giữa các Pod.

Khi đã chuyển một tác vụ sang CronJob/worker chuyên dụng, loại bỏ hoặc vô hiệu hóa đường kích hoạt `@Scheduled` ở Pod API. Có thể bật scheduling một cách có chủ đích theo cấu hình:

~~~java
@Configuration
@ConditionalOnProperty(
    prefix = "app.jobs",
    name = "enabled",
    havingValue = "true"
)
@EnableScheduling
class SchedulingConfiguration {
}
~~~

Ví dụ này có ý nghĩa khi **đây là nơi duy nhất bật `@EnableScheduling`** và các task được quản lý bởi scheduling infrastructure đó. `APP_JOBS_ENABLED=false` trên tất cả Pod web sẽ không vô hiệu hóa các scheduler được bật ở cấu hình khác. Dù chỉ cho một Pod bật giá trị `true`, vẫn cần cơ chế điều phối và idempotency nếu Pod thay đổi hoặc có hơn một instance được cấu hình nhầm.

### 3.3. `initContainer` không phải “chạy một lần cho Deployment”

`initContainer` chạy trước các container ứng dụng **trên mỗi Pod**. Nếu trong initContainer có câu lệnh `ALTER TABLE` hoặc backfill dữ liệu, nhiều Pod sẽ gọi lại lệnh đó khi rollout/scale/restart. InitContainer phù hợp hơn cho chuẩn bị **cục bộ theo Pod**, ví dụ xác minh dependency, sinh cấu hình tạm hoặc chờ một tài nguyên sẵn sàng với timeout hợp lý.

Với migration toàn database, hãy dùng bước triển khai riêng hoặc một controller migration có hợp đồng rõ ràng, và kiểm tra kết quả trước khi mở rollout.

## 4. Thiết kế migration database an toàn với rolling update

Migration không chỉ cần “không chạy trùng”; quan trọng hơn là **ứng dụng cũ và mới phải cùng hoạt động trong giai đoạn chuyển đổi**. Rolling update theo trạng thái mong muốn có thể giữ cả hai phiên bản API trong cùng một khoảng thời gian.

### 4.1. Expand → migrate data → contract

Giả sử bảng `orders` đang có cột `customer_name`; phiên bản mới cần tách thành `first_name` và `last_name`.

| Pha | Công việc | Điều kiện an toàn |
| --- | --- | --- |
| **Expand** | Thêm cột mới, bảng mới hoặc index phù hợp; giữ cột cũ. | Pod phiên bản cũ vẫn đọc/ghi được theo schema cũ. |
| **Thay đổi ứng dụng** | Triển khai code đọc/ghi tương thích giai đoạn chuyển tiếp. | Phân tích dual-write, cách đọc fallback và dữ liệu đang tồn tại. |
| **Backfill** | Chuyển dữ liệu cũ theo batch, có checkpoint, giới hạn tải. | Có thể chạy lại an toàn và theo dõi tiến độ. |
| **Chuyển nguồn đọc** | Chuyển ứng dụng mới sang cột/bảng mới sau khi dữ liệu đạt điều kiện. | Kiểm chứng parity và không còn consumer cần dữ liệu cũ. |
| **Contract** | Xóa field/cột cũ trong một release tiếp theo. | Không còn phiên bản cũ hoặc downstream phụ thuộc, có backup/restore được thử nghiệm. |

**Không xóa/đổi tên cột mà Pod cũ còn sử dụng** ngay trong pre-deploy migration. Các thao tác DDL có thể giữ lock, rewrite table hoặc làm tăng latency tùy database/version; cần đo trên bản sao dữ liệu thực tế và có kế hoạch triển khai phù hợp.

### 4.2. Flyway và Liquibase xử lý phần nào?

Flyway thường quản lý lịch sử migration và phối hợp thực thi qua cơ chế khóa/phối hợp phù hợp với database và phiên bản sử dụng. Liquibase có bảng changelog và cơ chế khóa changelog. Chúng hữu ích để tránh nhiều process áp cùng change set đồng thời, nhưng **không tự bảo đảm migration nghiệp vụ tùy biến là idempotent**, không làm thay cho thiết kế expand-contract và không giúp sửa một thay đổi phá vỡ tương thích với Pod cũ.

Nguyên tắc với migration script:

- Mỗi migration có **ID/version ổn định**, nội dung được review và đã thử ở database tương đồng.
- Không sửa tùy tiện migration đã được áp dụng; dùng migration mới để thay đổi tiếp.
- DDL/DML dài phải có timeout, khả năng theo dõi lock và kế hoạch xử lý khi gián đoạn.
- Với backfill, chọn khóa phân trang ổn định, ghi checkpoint, xử lý retry và giới hạn batch để tránh gây nghẽn.
- Cần chuẩn bị backup/snapshot phù hợp với database, cùng phương án khôi phục dữ liệu nếu script có hậu quả không đảo ngược.
- Không dựa vào `kubectl rollout undo` để hoàn tác schema: lệnh đó chỉ quản lý phiên bản workload, không rollback database migration.

### 4.3. Một điểm khởi chạy migration chuyên dụng

Ví dụ Java dùng API Flyway (mã minh họa; image migration cần đóng gói Flyway, JDBC driver, SQL migration và cấu hình kết nối):

~~~java
public final class MigrationMain {
    public static void main(String[] args) {
        String jdbcUrl = required("DB_URL");
        String username = required("DB_USER");
        String password = required("DB_PASSWORD");

        org.flywaydb.core.Flyway flyway =
            org.flywaydb.core.Flyway.configure()
                .dataSource(jdbcUrl, username, password)
                .locations("classpath:db/migration")
                .load();

        flyway.migrate();
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing configuration: " + name);
        }
        return value;
    }
}
~~~

Không in password/JDBC URL chứa credential vào log. Chỉ cấp quyền database cần thiết cho nhiệm vụ migration; nên tách khỏi user kết nối runtime của API. Nếu database cần DDL privilege, cấp cho identity migration trong phạm vi schema có liên quan và theo quy trình quản trị thay đổi.

## 5. Kubernetes Job cho migration theo release

Một **Job** tạo Pod để chạy công việc và theo dõi đến khi đạt số lần hoàn tất mong muốn. `completions: 1`, `parallelism: 1` nghĩa là một completion mục tiêu và giới hạn concurrency của controller, nhưng **không phải bảo đảm exactly-once**: retries, Pod bị thay thế hoặc sự cố điều khiển vẫn có thể dẫn tới chạy lại. Logic migration phải chịu được điều đó.

Ví dụ Job riêng, giả định đã tạo namespace `orders`, Secret `orders-db-migration` và image `orders-migrator` có JAR chuyên dụng:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-migrate-r018
  namespace: orders
  labels:
    app.kubernetes.io/name: orders-migrator
    app.kubernetes.io/version: "r018"
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 1
  activeDeadlineSeconds: 1200
  ttlSecondsAfterFinished: 86400
  template:
    metadata:
      labels:
        app: orders-migrator
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: migrator
          image: registry.example.com/orders-migrator@sha256:REPLACE_WITH_VALID_DIGEST
          command: ["java", "-jar", "/app/migrator.jar"]
          env:
            - name: DB_URL
              valueFrom:
                secretKeyRef:
                  name: orders-db-migration
                  key: jdbc-url
            - name: DB_USER
              valueFrom:
                secretKeyRef:
                  name: orders-db-migration
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-migration
                  key: password
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
~~~

**Trước khi chạy:** thay digest placeholder bằng digest SHA-256 hợp lệ, kiểm tra JAR được đóng gói trong image, Secret và phạm vi quyền của database. Đây là **manifest minh họa**, không thể áp nguyên trạng lên cluster nếu chưa có những tài nguyên đó.

Các trường đáng chú ý:

| Trường | Ý nghĩa |
| --- | --- |
| `completions: 1`, `parallelism: 1` | Job controller đặt mục tiêu một completion và không chủ đích tạo nhiều Pod chạy song song. |
| `backoffLimit: 1` | Giới hạn số lần thất bại được Job controller thử lại theo chính sách; có thể điều chỉnh hoặc dùng `0` với migration cần điều tra trước retry. |
| `activeDeadlineSeconds: 1200` | Job có ngân sách thời gian hoạt động tối đa khoảng 20 phút; quá hạn sẽ bị dừng và đánh dấu lỗi. |
| `restartPolicy: Never` | Pod thất bại có thể được thay bằng Pod khác theo Job policy thay vì khởi động lại container trong cùng Pod. |
| `ttlSecondsAfterFinished: 86400` | Có thể tự dọn Job đã hoàn thành/thất bại sau khoảng 24 giờ; phải xuất logs/metrics trước khi đối tượng bị dọn. |
| `automountServiceAccountToken: false` | Không tự mount token Kubernetes API cho tác vụ chỉ truy cập database; quyền DB qua Secret là một lớp riêng. |
| Tên `orders-migrate-r018` | Nhận diện bước migration cho một release. Job template có nhiều field bất biến, cần tên mới cho đợt chạy được duyệt tiếp theo. |

Mặc dù Job có một Pod ở trạng thái mong muốn, một Pod có thể chết **sau khi SQL commit** nhưng **trước khi báo thành công**. Khi retry, phần SQL có thể bị gọi lại. Với Flyway/Liquibase, lịch sử schema quản lý các migration đã áp dụng; với backfill/SQL tùy biến cần thêm checkpoint hoặc transaction idempotent.

Không lưu thông tin kết nối database bằng plaintext trong manifest hay lệnh shell. Nếu dùng external secret controller, phải đảm bảo Secret đã được đồng bộ trước khi Job khởi chạy.

## 6. Pipeline: migration hoàn tất trước khi rollout ứng dụng

Một phát hành Java ứng dụng có thể theo chuỗi:

~~~mermaid
flowchart TD
    A["Build/test, pin image digest"] --> B["Kiểm tra schema compatibility + backup"]
    B --> C["Tạo Job migration theo release"]
    C --> D{"Job Complete?"}
    D -->|"Không"| E["Dừng rollout; logs, lock, SQL, DB health"]
    D -->|"Có"| F["Server dry-run/apply Deployment mới"]
    F --> G["Theo dõi rollout, readiness, canary"]
    G --> H{"Ứng dụng đạt SLO?"}
    H -->|"Không"| I["Khôi phục ứng dụng tương thích, điều tra dữ liệu"]
    H -->|"Có"| J["Ghi nhận revision, kết quả migration"]
~~~

Ví dụ các lệnh có chủ đích trong namespace `orders` (khi Job chưa tồn tại và môi trường được phép cập nhật):

~~~bash
kubectl config current-context

# Tạo một lần theo release; nếu AlreadyExists phải kiểm tra identity/revision.
kubectl -n orders create -f migration-job-r018.yaml

# Chờ Job hoàn thành; timeout hoặc lỗi không có nghĩa migration chưa
# từng thay đổi database, cần kiểm tra log và trạng thái DB.
kubectl -n orders wait --for=condition=complete   job/orders-migrate-r018 --timeout=20m

kubectl -n orders get job orders-migrate-r018 -o wide
kubectl -n orders logs job/orders-migrate-r018

# Chỉ áp Deployment mới sau khi Job và schema được xác minh.
kubectl -n orders apply --dry-run=server -f orders-deployment-r018.yaml
kubectl -n orders apply -f orders-deployment-r018.yaml
kubectl -n orders rollout status deployment/orders-api --timeout=10m
~~~

**Các bảo vệ quan trọng cho pipeline:**

1. **Chặn hai release đồng thời**: dùng concurrency lock/gate của CI cho cùng ứng dụng và database. Hai Job tên khác nhau vẫn có thể cùng gọi database.
2. **Định danh release rõ ràng**: giữ checksum/digest migration artifact, manifest và commit SHA. Khi Job đã tồn tại, kiểm tra có thuộc đúng release trước khi chấp nhận trạng thái Complete; không lấy Job cũ của release khác làm điều kiện để triển khai.
3. **Không tự xóa rồi tạo lại Job** chỉ để khắc phục lỗi immutable Job template. Phải biết Job đã thay đổi database tới đâu; quyết định retry/re-run cần dựa vào lịch sử migration và khả năng idempotent.
4. **Chặn rollout khi migration không đạt**: `kubectl wait` không thành công thì không chạy tiếp lệnh apply. Cơ chế pipeline cần fail-fast và không bỏ qua exit code.
5. **Kiểm tra nghiệp vụ sau Job**: Job Complete nghĩa process exit thành công; hãy xác nhận schema version, lock, bản ghi/checkpoint và metric database nếu cần.
6. **Rollback cần phân biệt app và schema**: ứng dụng cũ có còn đọc/ghi được schema đã mở rộng? Nếu không, cần runbook phục hồi dữ liệu riêng.
7. **Dự trù tài nguyên**: Job cần đủ CPU/memory, quota, kết nối DB, network policy, image registry, Secret; `Pending`/ImagePullBackOff có thể khiến tiến độ đứng trước khi chạy SQL.

Nếu dùng **Helm hooks** (`pre-install`, `pre-upgrade`) hoặc **GitOps hooks/waves**, chúng có thể đặt Job trước workload. Nhưng các hook vẫn có thể bị gọi lại theo lần cài/upgrade, retry hoặc manual sync; cần hiểu chính sách hook deletion, lifecycle, timeouts và đảm bảo migration không có side effect nguy hiểm khi lặp. Một hook không thay thế cơ chế idempotency.

## 7. Kubernetes CronJob cho tác vụ định kỳ

CronJob tạo Job theo lịch. Dùng CronJob cho những tác vụ định kỳ có thể chạy trong một Pod độc lập như tổng hợp hóa đơn, dọn cache, tổng hợp báo cáo hoặc batch settlement.

Ví dụ chạy công việc lúc 02:00 mỗi ngày theo múi giờ Việt Nam, chỉ khi ứng dụng và cơ sở dữ liệu đã được chuẩn bị:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: orders-daily-report
  namespace: orders
spec:
  schedule: "0 2 * * *"
  timeZone: "Asia/Ho_Chi_Minh"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 3
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 1800
      template:
        spec:
          restartPolicy: Never
          automountServiceAccountToken: false
          containers:
            - name: report
              image: registry.example.com/orders-batch@sha256:REPLACE_WITH_VALID_DIGEST
              command: ["java", "-jar", "/app/batch.jar", "daily-report"]
              env:
                - name: REPORT_DATE_ZONE
                  value: Asia/Ho_Chi_Minh
              resources:
                requests:
                  cpu: 200m
                  memory: 256Mi
~~~

Lưu ý:

- Trường `spec.timeZone` được hỗ trợ ở Kubernetes hiện đại (ổn định từ **v1.27**); trên phiên bản cũ phải kiểm tra API capability và có thể phải chọn cơ chế lịch khác. **Múi giờ của lịch CronJob** và cách Java tính `businessDate` là hai vấn đề cần thống nhất.
- `concurrencyPolicy: Forbid` ngăn CronJob controller chủ đích tạo Job mới khi **Job trước đó của chính CronJob này** còn được coi là active. Nếu công việc kéo dài qua lần lên lịch sau, lượt đó có thể bị bỏ qua; không nên mặc định rằng Job chậm sẽ tự được chạy bù đầy đủ.
- `Replace` có thể ngắt Job cũ để khởi tạo Job mới và tạo rủi ro side effect chưa hoàn tất. `Allow` cho phép các Job overlap. Cả ba đều không phải khóa nghiệp vụ toàn hệ thống.
- `startingDeadlineSeconds` giới hạn việc khởi tạo muộn sau lịch dự kiến; nếu controller không tạo Job kịp thời, lượt chạy có thể bị tính là missed. CronJob là cơ chế lập lịch **best effort**, có thể có trường hợp tạo hai Job hoặc không tạo Job đúng lịch.
- Chính sách concurrency chỉ áp dụng **trong cùng một CronJob**. CronJob khác, Job khởi chạy thủ công, scheduler ngoài cluster và `@Scheduled` trong Deployment vẫn có thể gọi cùng nghiệp vụ.
- `suspend: true` (nếu được đặt) ngăn tạo Job cho các lịch mới, **không tự dừng Job đang chạy**. Khi bật lại cần xem xét các lịch bị bỏ lỡ và `startingDeadlineSeconds` theo phiên bản/controller.
- Tên image/digest và đường JAR là placeholder cần đóng gói phù hợp; nếu job cần database hay API ngoài thì khai báo Secret/identity, timeout và readiness của dependency tương ứng.

Một tác vụ chốt sổ nên nhận `businessDate` được xác định nhất quán, rồi dùng **khóa nghiệp vụ** như `daily-report:2026-11-29`. Không dùng “thời điểm Pod bắt đầu” làm bằng chứng duy nhất rằng ngày đó chưa xử lý, vì retry có thể bắt đầu sau nửa đêm hoặc sau khi controller chậm.

## 8. Chống thực thi trùng ở lớp dữ liệu

### 8.1. Tại sao khóa JVM, một replica và Job đều chưa đủ?

Giả sử worker lấy một message `evt-879` từ hàng đợi:

1. Worker A đọc message và ghi thành công thay đổi vào database.
2. Worker A chết trước khi gửi ACK tới broker.
3. Broker giao lại message cho worker B.
4. Nếu không có idempotency, B ghi thay đổi lần hai.

Việc dùng `replicas: 1` không cứu được tình huống này. Trong thực tế, **at-least-once delivery** và retry là cơ chế rất phổ biến, còn **exactly-once side effect qua nhiều hệ thống** cần thiết kế đặc biệt và không được suy ra từ scheduler hoặc queue.

### 8.2. Transaction và idempotency key

Một kỹ thuật phổ biến: lưu `event_id` hoặc `operation_key` có **UNIQUE constraint** trong cùng transaction với thay đổi nghiệp vụ.

Ví dụ schema PostgreSQL minh họa:

~~~sql
CREATE TABLE processed_events (
    event_id text PRIMARY KEY,
    processed_at timestamptz NOT NULL DEFAULT now()
);
~~~

Ở lớp Java, thao tác phải chạy trong **một transaction database**:

~~~java
@Service
public class PaymentEventHandler {
    private final ProcessedEventRepository processed;
    private final AccountRepository accounts;

    public PaymentEventHandler(
            ProcessedEventRepository processed,
            AccountRepository accounts) {
        this.processed = processed;
        this.accounts = accounts;
    }

    @Transactional
    public void handle(PaymentEvent event) {
        // PostgreSQL: INSERT ... ON CONFLICT DO NOTHING.
        // Trả 1 khi thêm mới, 0 nếu event_id đã tồn tại.
        int inserted = processed.insertIfAbsent(event.id());
        if (inserted == 0) {
            return; // Request/queue delivery trùng: không áp lại nghiệp vụ.
        }

        accounts.applyPayment(event.accountId(), event.amount());
        // Cả processed_events và thay đổi account commit cùng nhau.
    }
}
~~~

Ví dụ SQL cho `insertIfAbsent` (repository cần triển khai tương ứng):

~~~sql
INSERT INTO processed_events (event_id)
VALUES (:event_id)
ON CONFLICT (event_id) DO NOTHING;
~~~

Nếu transaction rollback, marker và thay đổi nghiệp vụ đều rollback, nên message có thể được retry. Nếu commit thành công nhưng broker chưa nhận ACK, lần giao lại sẽ gặp marker và bỏ qua thay đổi. Chỉ ACK sau khi transaction commit đã xác nhận theo contract consumer.

**Giới hạn:** mô hình trên bảo đảm một thao tác dữ liệu trong **cùng database transaction**; không tự cho phép exactly-once với gửi email, gọi HTTP hay ghi vào database thứ hai. Với side effect ngoài, cân nhắc **transactional outbox**, message key, API idempotency key và cơ chế đối soát. Đừng chỉ ghi marker `DONE` trước khi gọi API ngoài rồi cho rằng retry đã an toàn: crash ở giữa có thể khiến hành động không bao giờ được thực hiện.

### 8.3. Tác vụ dài: claim, lease, checkpoint và fencing

Backfill hàng triệu dòng hoặc job dài không nên giữ một transaction khóa rộng suốt nhiều giờ. Có thể dùng bảng điều phối:

| Trường | Vai trò |
| --- | --- |
| `job_key` unique | Định danh công việc theo kỳ/release/đối tượng, không phụ thuộc Pod. |
| `state` | `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED` theo hợp đồng. |
| `owner_id` | Worker đang nắm quyền xử lý theo phiên làm việc. |
| `lease_expires_at` | Hạn quyền đang giữ; worker khác có thể takeover khi quá hạn. |
| `fencing_token` hoặc `version` | Giá trị tăng theo lần claim; chặn worker cũ ghi kết quả sau khi mất quyền. |
| `checkpoint` | Bản ghi/partition/range cuối đã xử lý an toàn, hỗ trợ resume. |

Worker claim bằng thao tác **atomic có điều kiện** trong database (ví dụ `UPDATE ... WHERE state = 'PENDING' OR lease_expires_at < now()` kèm cơ chế khóa/version phù hợp), nhận token và gia hạn lease. Mọi ghi nhạy cảm nên kiểm tra token mới nhất; nếu worker A bị tạm dừng lâu, lease hết hạn và worker B tiếp quản, A không được phép hoàn tất ghi trễ.

Lease đơn thuần **không tự ngăn hai tiến trình thực sự chạy đồng thời** vì đồng hồ, trễ mạng và pause của JVM. Fencing hoặc kiểm tra điều kiện tại hệ thống đích là cách bảo vệ quan trọng.

## 9. Leader election và distributed lock cho scheduler trong Deployment

Có trường hợp kiến trúc yêu cầu giữ scheduler trong ứng dụng vì nó tích hợp sâu với dịch vụ. Khi đó, có thể dùng:

- **Kubernetes Lease** (`coordination.k8s.io/v1`) và thư viện leader election phù hợp, bảo đảm chỉ leader dự kiến khởi động tác vụ.
- **Database lock** hoặc advisory lock, tùy database và vòng đời connection/transaction.
- **Hệ scheduler/queue tập trung** như Quartz với persistent job store và cấu hình clustering phù hợp, nếu ứng dụng đã sử dụng và có vận hành ổn định.

Ví dụ mối quan hệ:

~~~mermaid
flowchart LR
    A["API Pod A"] --> L["Lease / DB lock"]
    B["API Pod B"] --> L
    C["API Pod C"] --> L
    L -->|"Chủ thể có quyền tạm thời"| W["Bộ điều phối job"]
    W --> K["Idempotency key + transaction / outbox"]
    K --> D["Database / hệ thống bên ngoài"]
~~~

**Cảnh báo về giới hạn:** leader election giúp hạn chế cạnh tranh chủ động, nhưng không bảo đảm side effect exactly once. Leader cũ có thể bị pause, hết lease rồi tỉnh lại khi leader mới đã bắt đầu; nếu cả hai cùng ghi vào hệ ngoài mà không có fencing/idempotency, vẫn có trùng. Một lệnh “khóa thành công” cũng không chứng minh transaction nghiệp vụ sẽ chỉ chạy một lần nếu Pod chết ngay sau đó.

Nếu dùng Kubernetes Lease, cần ServiceAccount có quyền thích hợp trên Lease trong namespace liên quan, theo dõi lỗi renew và liveness của leader. Không cấp `cluster-admin` cho ứng dụng chỉ để điều phối leader. Một số thư viện cần `create`, `get`, `update` hoặc `patch` Lease; phạm vi RBAC phải theo API calls thật. Nếu Lease được bootstrap sẵn, có thể giảm phạm vi so với quyền tạo Lease tùy cấu hình thư viện.

**Quy tắc chọn:** nếu tác vụ có thể tách thành process chạy hữu hạn, **CronJob/Job** thường làm đơn giản vòng đời vận hành hơn. Nếu cần thực thi liên tục và scale xử lý message, dùng **worker Deployment** với consumer group/queue và idempotency. Chỉ giữ scheduler nội bộ nhiều replicas khi đã có nhu cầu và cơ chế điều phối tin cậy.

## 10. Scheduling và retry của Job có ý nghĩa gì với Java?

Một Java process hoàn thành nghiệp vụ nhưng exit code khác 0 vì lỗi lúc flush log, tắt kết nối hoặc Pod bị kill sẽ khiến Kubernetes coi lần chạy không thành công. Job có thể tạo Pod mới tùy `backoffLimit`. Vì vậy cần:

1. **Tín hiệu thành công rõ ràng**: process exit `0` chỉ sau khi transaction/side effect được xác nhận; exit khác `0` khi thất bại.
2. **Timeout ở nhiều lớp**: timeout query/JDBC, HTTP call, batch operation và `activeDeadlineSeconds` của Job, có biên phù hợp để cleanup.
3. **SIGTERM và graceful shutdown**: nếu Job bị dừng vì node drain/deadline/Replace, cố gắng dừng nhận việc mới, hoàn tất bước nhỏ hoặc ghi checkpoint trước grace period.
4. **Tách lỗi tạm thời và lỗi cấu hình**: `429`, deadlock, timeout kết nối có thể retry có backoff; sai schema, credential thiếu quyền hoặc migration không hợp lệ cần báo rõ, tránh spam.
5. **Giới hạn concurrency**: `parallelism` và concurrency policy của CronJob giúp điều phối Pod/Job, nhưng mức song song tới DB, API và storage còn phụ thuộc bên trong Java.
6. **Retry không được nhân đôi**: mỗi lần job restart/queue redelivery phải kiểm tra idempotency key và checkpoint trước khi tác động.
7. **Log và số liệu**: log ra stdout/stderr, ghi structured fields như `job_key`, `release`, `attempt`, `checkpoint`; không log mật khẩu hoặc payload nhạy cảm.

Đối với Java, `terminationGracePeriodSeconds` là ngân sách Pod để ứng dụng dọn dẹp. Hãy phối hợp với timeout datasource/HTTP và `activeDeadlineSeconds`. Lệnh `Thread.sleep` trong shutdown hook hoặc preStop **không tự đảm bảo transaction đã commit**.

## 11. RBAC và Secret của tác vụ migration/batch

Tác vụ migration cần quyền **database schema/data** nhưng thường **không cần quyền Kubernetes API**. Sử dụng ServiceAccount riêng hoặc `automountServiceAccountToken: false`; lấy database credential qua Secret hoặc secret manager được kiểm soát, không lưu trong image, YAML plaintext, CI log.

Nhóm quyền cần phân biệt:

| Chủ thể | Quyền cần xem xét | Không nên cấp theo mặc định |
| --- | --- | --- |
| **CI/CD deployer** | `create/get/watch` Jobs và quyền đọc trạng thái trong namespace đích; `apply` Deployment sau khi migration hoàn tất. | `cluster-admin`, quyền sửa Secret/CRD/RBAC không liên quan. |
| **Migration Job** | DB login/DDL trong đúng schema, egress tới DB/registry và Secret cần dùng. | Kubernetes API token, quyền cloud toàn tài khoản, DB superuser toàn hệ thống. |
| **Web/API Pod** | DB runtime read/write theo nghiệp vụ, API của ứng dụng. | DDL quyền cao, quyền chạy migration hoặc chạy batch toàn hệ thống ở startup. |
| **CronJob/worker** | Quyền ghi dữ liệu và truy cập API ngoài cho đúng job. | Quyền thay thế quản trị cluster và Secret của workload khác. |
| **Controller leader election** | Quyền thao tác Lease cần thiết nếu dùng Kubernetes API. | Quyền sửa tài nguyên toàn cluster không có liên quan. |

Đọc Secret qua `kubectl get secrets -o yaml` hoặc ghi biến môi trường vào debug logs có thể làm lộ dữ liệu; không dùng cách đó để chẩn đoán. Kết nối DB nên dùng TLS khi hạ tầng hỗ trợ và phù hợp, kiểm soát network policy/egress, rotation credential và giới hạn connection pool để nhiều Job không làm quá tải database.

**Một Job YAML được quyền tạo vẫn có thể chạy code bất kỳ từ image.** Khi cấp cho pipeline quyền `create jobs`, cần kết hợp admission policy hạn chế image, ServiceAccount, namespace, Pod security và nguồn artifact. RBAC đơn lẻ không ràng buộc logic được chạy trong container.

## 12. Vận hành và chẩn đoán Job/CronJob

Giả sử tài nguyên được tạo trong namespace `orders`.

~~~bash
# Quan sát Job, Pod và tình trạng hoàn tất
kubectl -n orders get jobs
kubectl -n orders get pods -l job-name=orders-migrate-r018
kubectl -n orders describe job orders-migrate-r018
kubectl -n orders logs job/orders-migrate-r018
kubectl -n orders get events --sort-by=.lastTimestamp

# Quan sát lịch chạy, policy và job sinh ra
kubectl -n orders get cronjobs
kubectl -n orders describe cronjob orders-daily-report
kubectl -n orders get jobs -l app=orders-daily-report

# Trạng thái thực của Job và lý do controller xử lý
kubectl -n orders get job orders-migrate-r018 -o yaml
~~~

Một số hệ thống/phiên bản CronJob gắn label cho Job/Pod khác nhau; lệnh lọc `-l app=orders-daily-report` chỉ trả dữ liệu khi manifest hoặc controller có label tương ứng. Nếu không thấy Job, xem `kubectl describe cronjob` và kiểm tra Job ownerReferences/label thực tế, **không kết luận lịch chưa chạy chỉ vì selector trống**.

Định hướng theo triệu chứng:

| Hiện tượng | Khả năng thường gặp | Điều cần kiểm chứng |
| --- | --- | --- |
| Job `Pending` | Quota, requests vượt node, taint, admission, PVC. | `describe pod`, scheduler events, quota, capacity. |
| `ImagePullBackOff` | Image digest sai/không tồn tại, registry auth, egress. | Pod events, imagePullSecret, quyền registry. |
| `CrashLoopBackOff` trong Pod Job | Container restart trong cùng Pod nếu `restartPolicy: OnFailure`; hoặc cấu hình Job khác. | Exit code, logs, Pod spec; với `Never` thường có các Pod thất bại rồi Job retry. |
| `BackoffLimitExceeded` | Job đã thất bại quá giới hạn retry. | Log từng Pod, lỗi SQL/quyền/connection, backoff policy. |
| `DeadlineExceeded` | Quá `activeDeadlineSeconds`. | Query/lock đang chờ, thời lượng migration, termination. |
| CronJob không tạo Job đúng giờ | `suspend`, `startingDeadlineSeconds`, controller chậm, schedule/timeZone. | `describe cronjob`, lastScheduleTime, events, version cluster. |
| Nhiều Job cùng nghiệp vụ | Có nhiều CronJob/trigger/manual run, `Allow`, retry hoặc thiếu business lock. | Job ownerReferences, schedule, `job_key`, DB unique constraints. |
| Job Complete nhưng dữ liệu sai | Process exit thành công khi nghiệp vụ chưa thật sự hoàn tất, job chạy sai ngày/schema. | Checkpoint, row counts, reconciliation report, DB transaction. |

Job và Pod có thể bị dọn bởi TTL/history limits; cần xuất log và metric ra hệ giám sát tập trung nếu cần điều tra về sau. Với batch nhạy cảm, **trạng thái nghiệp vụ và checkpoint** cần được lưu trong kho bền vững, không chỉ trong Pod logs.

## 13. Kịch bản bài tập: rollout API và chốt sổ hằng ngày

**Bối cảnh:** hệ thống Java Spring Boot có ba replicas, HPA tối đa tám, `maxSurge: 1). Một migration thêm cột `invoice_status`; ứng dụng hiện chạy Flyway khi startup và dùng `@Scheduled` mỗi ngày lúc 02:00 để chốt hóa đơn. Sau rollout, số hóa đơn chốt sổ tăng bất thường; logs cho thấy nhiều Pod thực hiện cùng job.

**Yêu cầu người học:**

1. **Tìm các nguồn kích hoạt trùng:** startup của từng Pod, rollout surge, CronJob/manual run nếu có, retry từ queue, Job được tạo bởi hook hoặc pipeline.
2. **Tách migration:** xây dựng artifact migration riêng; tắt auto-migration trong Pod API, chạy Job theo release, kiểm tra Job Complete và schema version trước khi deploy.
3. **Thiết kế schema rollout:** chọn expand-contract để old/new Pod đều hoạt động, test trên database gần production và chuẩn bị backup.
4. **Tách tác vụ hằng ngày:** tạo CronJob với timezone và `Forbid`; vô hiệu hóa `@Scheduled` trong tất cả API Pod; nếu vẫn giữ scheduler nội bộ, cần chứng minh leader election/lock và fencing tương ứng.
5. **Chống trùng nghiệp vụ:** dùng `job_key` dựa trên business date, constraint hoặc transactional idempotency, checkpoint cho tác vụ dài; xử lý email/API ngoài bằng outbox/idempotency key.
6. **Kiểm thử thất bại:** cho Pod batch chết sau khi transaction commit nhưng trước ACK; cho Job bị retry; cho hai release chạy gần nhau; đo xem dữ liệu cuối có bị ghi hai lần không.
7. **Lập điều kiện triển khai:** khối rollout khi Job fail, log không lộ Secret, đo latency DB/readiness, SLO không giảm và có kế hoạch quay lại bản ứng dụng phù hợp schema.

### 13.1. Một lời giải sai và cách sửa

> “Đổi Deployment thành `replicas: 1` và đặt `concurrencyPolicy: Forbid` ở CronJob là đủ để chạy đúng một lần.”

Lời giải này chưa đủ vì `replicas: 1` không ngăn Pod bị thay/retry, còn `Forbid` chỉ quản lý các Job do **cùng CronJob** tạo. Nếu ai đó chạy Job thủ công hoặc migration được gọi ở startup, vẫn có nhiều tác nhân. Nếu worker chết sau commit, retry vẫn có thể lặp side effect.

**Lời giải đúng hướng:** một đường phát hành migration riêng; chỉ một cơ chế kích hoạt batch theo mục đích; mỗi hoạt động có **business key** và idempotent write; quản lý concurrency và retry có chủ đích; xác minh dữ liệu cùng health ứng dụng sau mỗi lần thay đổi.

### 13.2. Tiêu chí chấp nhận đo được

| Kiểm chứng | Kết quả cần đạt |
| --- | --- |
| Scale API từ 3 lên 8 replicas | Không có migration và chốt sổ nào tự phát chạy thêm trong các API Pod. |
| Chạy Job migration một lần và thử retry | Schema đúng version; không tạo đối tượng/data trùng, log cho biết rõ trạng thái. |
| Hai CronJob/manual trigger cùng hướng vào một business date | Có cơ chế dedupe/lock khiến dữ liệu nghiệp vụ chỉ được ghi nhận một lần. |
| Kill worker sau DB commit trước ACK | Retry có thể xảy ra nhưng idempotency ngăn ghi trùng. |
| Deployment mới không Ready | Pipeline dừng ở cổng kiểm chứng, ứng dụng cũ còn phục vụ theo thiết kế khả dụng. |
| Migration fail | Không rollout phiên bản cần schema mới, có hướng khôi phục rõ ràng. |

## 14. Checklist trước khi đưa migration và batch vào production

- [ ] Đã xác định tác vụ thuộc loại migration theo release, một lần, định kỳ hay worker liên tục.
- [ ] Không còn migration/batch có tác động toàn hệ thống bị gọi vô tình từ mỗi Pod API.
- [ ] Đã kiểm tra callback startup, `@Scheduled`, `initContainer`, hooks Helm/GitOps và manual trigger có thể trùng.
- [ ] Có Job/CronJob phù hợp, image digest cố định và identity/namespace đúng.
- [ ] Có migration history/lock, schema compatibility expand-contract và bản sao lưu có thể phục hồi.
- [ ] Có idempotency key, unique constraint hoặc checkpoint để chịu được retry, duplicate delivery.
- [ ] Side effect ngoài database có cơ chế outbox/idempotency/reconciliation phù hợp.
- [ ] Với tác vụ dài: có claim/lease expiry, fencing và checkpoint; timeout/retry có kiểm soát.
- [ ] Với CronJob: timezone, missed run, `concurrencyPolicy`, history/TTL và lịch trùng đã được thử.
- [ ] Với leader election: giới hạn RBAC Lease, xử lý mất leader và worker cũ còn chạy.
- [ ] Job chỉ nhận Secret/quyền DB/API ngoài cần thiết, không dùng quyền cluster-admin.
- [ ] Pipeline khóa các release cạnh tranh, chặn deploy khi migration fail, kiểm tra schema version.
- [ ] Theo dõi logs, events, metrics, Job conditions và **trạng thái nghiệp vụ** lâu dài.
- [ ] Có runbook khi Job Pending, lock migration kẹt, DB quá tải, và khi cần retry/rollback.
- [ ] Đã thử restart Pod, scale replicas, rollout cũ/mới đồng thời và crash sau commit.

**Ghi nhớ:** Kubernetes có thể đảm bảo số Pod hoặc Job **mong muốn**, nhưng không thể tự biến một lệnh Java thành hoạt động nghiệp vụ **đúng một lần**. Hãy tách migration khỏi startup của từng replica, dùng Job/CronJob hoặc cơ chế điều phối thích hợp, rồi bảo vệ dữ liệu bằng **idempotency, transaction, ownership, checkpoint và khả năng khôi phục**. Đó là cách ứng dụng Java vẫn an toàn khi cluster tự mở rộng, cập nhật và khắc phục sự cố.
