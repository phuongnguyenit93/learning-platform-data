# Điều phối tác vụ khởi tạo dữ liệu và migration có kiểm soát

## Vì sao khởi tạo dữ liệu cần một quy trình riêng?

Một ứng dụng Kubernetes có thể cần chuẩn bị dữ liệu trước khi phục vụ request: tạo schema và bảng, thêm index, khởi tạo cấu hình mặc định, tạo dữ liệu tham chiếu, backfill dữ liệu cũ hoặc nâng cấp cấu trúc database theo phiên bản ứng dụng mới. Những công việc này thường được gọi chung là initialization và migration.

Chúng có vòng đời khác với tiến trình API hoặc worker. API có thể chạy nhiều replica, được rollout hoặc restart bất cứ lúc nào. Một migration thường cần chạy theo phiên bản release, có thứ tự, có kiểm soát đồng thời và cần biết chính xác đã hoàn tất hay chưa. Nếu để mọi Pod tự chạy migration khi khởi động, nhiều replica có thể cùng thực hiện một thay đổi, tranh chấp lock hoặc làm rollout kéo dài.

Trong Kubernetes, có thể dùng init container, Job, pipeline release hoặc công cụ migration chuyên dụng để điều phối các tác vụ này. Lựa chọn phụ thuộc phạm vi công việc:

- Chuẩn bị riêng cho từng Pod, ví dụ tạo thư mục hoặc tải file cấu hình cục bộ: dùng init container.
- Khởi tạo hoặc cập nhật dữ liệu dùng chung một lần cho một release: dùng Job hoặc bước migration trong pipeline.
- Backfill lớn, kéo dài hoặc cần checkpoint: dùng Job/workflow riêng có thể tiếp tục sau gián đoạn.
- Chờ dependency sẵn sàng: dùng retry có giới hạn ở ứng dụng hoặc một bước kiểm tra phù hợp; không biến việc chờ database thành migration lặp lại.

Mục tiêu là bảo đảm tác vụ chạy đúng thời điểm, có thể quan sát, có thể tiếp tục an toàn sau lỗi và tương thích với các phiên bản ứng dụng đang cùng tồn tại trong quá trình rollout.

## Phân biệt init container và migration Job

Init container chạy trong cùng Pod với container ứng dụng. Các init container thông thường chạy tuần tự; container ứng dụng chỉ bắt đầu sau khi tất cả init container hoàn tất thành công. Khi Pod được tạo lại, init container có thể chạy lại.

Điều đó làm init container phù hợp cho công việc chuẩn bị theo từng Pod, nhưng không phải cơ chế “chạy đúng một lần cho toàn Deployment”. Nếu Deployment có năm replica, mỗi Pod có thể chạy cùng một init container. Khi Pod bị thay thế, công việc đó có thể chạy lại.

Job là workload controller dành cho tác vụ hoàn tất. Job tạo Pod để thực hiện một số completion theo cấu hình; controller theo dõi thành công/thất bại và có thể tạo Pod thử lại. Một Job với `completions: 1` và `parallelism: 1` phù hợp cho migration một lần theo release, nhưng ứng dụng vẫn phải bảo đảm idempotency và khóa ở database vì retry, lỗi mạng hoặc hai release đồng thời có thể khiến cùng một tác vụ được khởi chạy lại.

| Tiêu chí | Init container | Job migration |
|---|---|---|
| Phạm vi | Mỗi Pod | Một tác vụ được controller theo dõi |
| Thời điểm | Trước container ứng dụng trong Pod | Theo lịch trình release hoặc workflow |
| Khi Pod/Deployment scale | Có thể chạy cho từng Pod mới | Không tự chạy lại chỉ vì API tăng replica |
| Retry | Kubelet thử lại init container theo vòng đời Pod | Job controller tạo lần thử theo chính sách Job |
| Phù hợp | Chuẩn bị filesystem, tải artifact nhỏ, kiểm tra dependency có giới hạn | Schema migration, seed dữ liệu dùng chung, tác vụ một lần hoặc batch |
| Hạn chế | Không tạo barrier toàn cục giữa các Pod | Cần điều phối thời điểm, quyền, lock và cleanup |

Ví dụ, init container có thể tạo thư mục `/work` trên `emptyDir` trước khi ứng dụng chạy. Nhưng nếu init container thực hiện `ALTER TABLE` trên database dùng chung, mỗi replica có thể cùng chạy lệnh đó. Với schema migration, một Job được pipeline chờ hoàn tất thường dễ kiểm soát hơn.

## Các loại công việc khởi tạo và migration

Không phải mọi công việc chuẩn bị dữ liệu đều nên gộp vào một script migration duy nhất.

| Loại công việc | Ví dụ | Cách điều phối thường phù hợp |
|---|---|---|
| Chuẩn bị theo Pod | Tạo thư mục tạm, render file từ cấu hình, tải model/cache cục bộ | Init container |
| Bootstrap schema | Tạo schema, bảng, constraint và index ban đầu | Migration Job hoặc release pipeline |
| Schema migration | Thêm cột, thay đổi index, chuyển kiểu dữ liệu | Migration Job có version, lock và kiểm soát tương thích |
| Seed dữ liệu tham chiếu | Thêm mã quốc gia, trạng thái mặc định hoặc catalog chuẩn | Job idempotent, có version hoặc upsert |
| Bootstrap tenant | Tạo schema/record ban đầu cho tenant mới | Job hoặc workflow theo tenant, có khóa và trạng thái hoàn tất |
| Data backfill | Tính lại trường, chuyển dữ liệu cũ sang cấu trúc mới | Job theo batch, checkpoint và giới hạn tốc độ |
| Data repair/reconciliation | Đối soát dữ liệu hoặc sửa bản ghi lỗi | Tác vụ riêng có dry-run, audit và phê duyệt phù hợp |
| Dependency wait | Chờ database mở kết nối hoặc broker sẵn sàng | Retry có timeout trong ứng dụng hoặc bước preflight |

Một thao tác “khởi tạo dữ liệu” có thể tạo side effect nghiệp vụ. Ví dụ, seed dữ liệu mẫu trong môi trường thử nghiệm có thể xóa hoặc ghi đè dữ liệu nếu script không phân biệt môi trường. Tác vụ production cần chỉ rõ phạm vi dữ liệu, điều kiện chạy và quyền được phép thay đổi.

## Điều phối thứ tự giữa migration và rollout ứng dụng

Kubernetes điều hòa nhiều tài nguyên độc lập. Việc gửi Deployment và Job trong cùng một lần `kubectl apply` không tạo ra bảo đảm rằng Job sẽ hoàn tất trước khi Deployment khởi động Pod mới. API server chấp nhận các đối tượng; các controller xử lý bất đồng bộ.

Với migration bắt buộc trước phiên bản ứng dụng mới, pipeline hoặc GitOps workflow cần tạo một barrier rõ ràng:

1. Xác minh release, cluster, namespace và database đích.
2. Kiểm tra phiên bản schema hiện tại, quyền truy cập, dung lượng và trạng thái backup/restore theo yêu cầu.
3. Tạo Job migration có tên gắn với release hoặc migration version.
4. Chờ Job đạt condition `Complete` trong thời hạn quy định.
5. Nếu Job thất bại hoặc timeout, dừng bước rollout và thu thập log/events.
6. Chỉ triển khai Pod template mới sau khi migration đạt điều kiện cho phép.
7. Theo dõi rollout, readiness và các chỉ số ứng dụng.
8. Chạy backfill hoặc bước hậu migration riêng nếu công việc dài hoặc không cần chặn rollout.

```mermaid
flowchart TD
    A[Release được tạo] --> B[Preflight database và schema]
    B --> C[Tạo migration Job]
    C --> D{Job Complete?}
    D -->|Không, lỗi hoặc timeout| E[Dừng rollout và điều tra]
    D -->|Có| F[Triển khai phiên bản ứng dụng mới]
    F --> G[Theo dõi Deployment và readiness]
    G --> H{SLI và chức năng đạt?}
    H -->|Không| I[Rollback ứng dụng hoặc forward-fix theo kế hoạch]
    H -->|Có| J[Backfill / hậu kiểm nếu còn]
    J --> K[Ghi nhận schema version và release]
```

Điểm quan trọng là migration và rollout có thể có chính sách thất bại khác nhau. Nếu migration không hoàn tất, pipeline nên dừng trước khi chạy code phụ thuộc schema mới. Nếu migration đã commit nhưng rollout ứng dụng thất bại, không được mặc định chạy ngược migration; cần biết schema mới có tương thích với phiên bản cũ hay không.

## Tại sao không nên chạy migration trong mọi container khởi động?

Giả sử Deployment có sáu replica và mỗi container API chạy lệnh `migrate up` trước khi khởi động server. Khi rollout, Kubernetes có thể tạo thêm Pod surge. Nhiều container sẽ đồng thời kết nối database và cùng kiểm tra migration chưa áp dụng.

Các rủi ro gồm:

- Hai tiến trình cùng đọc migration chưa chạy và cùng cố áp dụng.
- DDL lock khiến một tiến trình chờ tiến trình khác; thời gian startup kéo dài.
- Mỗi lần Pod restart lại thực hiện kiểm tra hoặc thao tác không cần thiết.
- Khi database tạm lỗi, toàn bộ Pod mới khởi động chậm và rollout có thể bị kẹt.
- Một migration dài chiếm thời gian startup và làm health probe thất bại.
- Pod cũ và Pod mới cùng chạy trong rolling update, có thể dùng schema khác nhau trong cùng thời điểm.
- Lỗi migration bị che lấp trong log khởi động của ứng dụng thay vì được theo dõi như một tác vụ release riêng.

Nếu thư viện migration có cơ chế lock và tracking tốt, nhiều tiến trình cùng gọi có thể được tuần tự hóa. Tuy nhiên, điều đó không biến migration thành trách nhiệm phù hợp của từng replica. Tác vụ riêng giúp kiểm soát quyền, timeout, log, retry, release gate và lịch sử rõ ràng hơn.

Init container vẫn hữu ích cho điều kiện cục bộ của Pod. Nếu cần kiểm tra dependency trước khi chạy ứng dụng, hãy dùng phép kiểm tra nhẹ, timeout và backoff; không đưa toàn bộ schema migration vào init container của mọi replica.

## Thiết kế Job migration có kiểm soát

Job migration nên có một completion, một Pod chạy tại một thời điểm, timeout tổng thể và retry giới hạn. Ví dụ:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-db-migrate-r42
  namespace: production
  labels:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/component: migration
    app.kubernetes.io/version: "2.4.0"
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  activeDeadlineSeconds: 900
  ttlSecondsAfterFinished: 86400
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
        app.kubernetes.io/component: migration
    spec:
      restartPolicy: Never
      serviceAccountName: orders-migration
      containers:
        - name: migrate
          image: registry.example.com/orders-api:2.4.0
          command: ["/app/orders-api"]
          args: ["migrate", "up"]
          env:
            - name: DB_HOST
              value: orders-db.production.svc.cluster.local
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-migration
                  key: password
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

Các tên image, ServiceAccount, Secret và thông số là ví dụ. Job dùng image cùng release để bảo đảm migration binary tương thích với phiên bản schema dự kiến. Credential migration nên được tách khỏi credential runtime thông thường; migration có thể cần quyền DDL cao hơn, còn API chỉ cần quyền đọc/ghi nghiệp vụ.

### Ý nghĩa các trường quan trọng

| Trường | Tác dụng |
|---|---|
| `completions: 1` | Yêu cầu một completion thành công |
| `parallelism: 1` | Yêu cầu tối đa một Pod hoạt động song song theo cấu hình Job |
| `backoffLimit: 2` | Giới hạn số lần thử lại trước khi Job được xem là thất bại theo chính sách retry |
| `activeDeadlineSeconds: 900` | Giới hạn tổng thời gian Job được phép hoạt động |
| `ttlSecondsAfterFinished: 86400` | Cho phép TTL controller dọn Job đã hoàn tất sau khoảng thời gian chỉ định |
| `restartPolicy: Never` | Khi container kết thúc, Pod không restart container tại chỗ; Job controller có thể tạo Pod thử lại |
| `serviceAccountName` | Chọn danh tính Kubernetes của Pod nếu cần truy cập API hoặc tài nguyên trong cluster |

`parallelism: 1` chỉ giới hạn concurrency theo điều phối của Job. Nó không phải distributed lock cho database và không ngăn một Job khác hoặc một pipeline release khác chạy cùng migration. Job cũng có thể được thử lại sau lỗi hoặc trạng thái không rõ. Vì vậy, migration phải an toàn khi chạy lại, có tracking và khóa ở tầng database hoặc migration framework.

`activeDeadlineSeconds` giới hạn thời gian hoạt động tổng thể của Job và có ưu tiên so với retry limit. Khi vượt deadline, Job bị đánh dấu thất bại. Giá trị cần đủ lớn cho migration bình thường nhưng không để tác vụ treo vô hạn.

`ttlSecondsAfterFinished` hỗ trợ dọn Job sau khi hoàn tất; nếu cần giữ log hoặc audit lâu hơn, phải chuyển log và kết quả sang hệ thống quan sát/release record trước khi Job bị xóa. Không dựa vào Pod/Job còn tồn tại như nơi lưu duy nhất lịch sử migration.

### Chờ Job hoàn tất trước rollout

Pipeline có thể chờ trạng thái Job:

```bash
# Tạo Job migration cho release cụ thể
kubectl apply -f orders-db-migrate-r42.yaml

# Chờ Job đạt condition Complete
kubectl wait --for=condition=complete \
  job/orders-db-migrate-r42 \
  -n production \
  --timeout=15m

# Nếu thành công, tiếp tục cập nhật Deployment
kubectl set image deployment/orders-api \
  api=registry.example.com/orders-api:2.4.0 \
  -n production

kubectl rollout status deployment/orders-api \
  -n production --timeout=10m
```

Nếu `kubectl wait` timeout hoặc Job đạt `Failed`, pipeline phải dừng trước bước cập nhật ứng dụng. Sau đó kiểm tra `kubectl describe job`, Pod events và log của container. Không nên chạy lại cùng Job mù quáng nếu chưa biết migration đã commit một phần hay chưa.

Lưu ý: `kubectl wait --for=condition=complete` chỉ chờ condition `Complete`; nếu Job chuyển sang `Failed` trước, lệnh này thường tiếp tục chờ đến timeout. Pipeline production nên theo dõi cả hai condition `Complete` và `Failed` (qua watcher hoặc polling có timeout), để báo lỗi sớm khi Job thất bại thay vì đợi hết toàn bộ thời gian chờ.

## Idempotency và tracking migration

Một tác vụ idempotent có thể được thực hiện lại mà không làm thay đổi kết quả cuối theo cách ngoài dự kiến. Đây là thuộc tính quan trọng vì Job có retry, Pod có thể bị thay thế và client có thể không biết lần chạy trước đã hoàn tất hay chưa.

Với schema migration, migration framework thường lưu danh sách phiên bản đã áp dụng trong một bảng metadata, ví dụ `schema_migrations`. Mỗi migration có version duy nhất; runner kiểm tra version, áp dụng thay đổi và ghi nhận trạng thái theo quy tắc của framework.

Ví dụ bảng tracking đơn giản:

```sql
CREATE TABLE schema_migrations (
    version       VARCHAR(128) PRIMARY KEY,
    applied_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    checksum      VARCHAR(128) NOT NULL
);
```

`version` giúp tránh áp dụng lại migration đã hoàn tất; `checksum` có thể phát hiện nội dung file migration bị thay đổi sau khi đã chạy. Không nên sửa file migration cũ đã áp dụng trên production mà không có quy trình sửa đổi tương thích; hãy tạo migration mới để lịch sử có thể tái lập.

Với seed data, dùng khóa nghiệp vụ ổn định và thao tác upsert khi phù hợp:

```sql
INSERT INTO order_statuses (code, display_name)
VALUES ('PENDING', 'Đang chờ xử lý')
ON CONFLICT (code)
DO UPDATE SET display_name = EXCLUDED.display_name;
```

Upsert chỉ phù hợp nếu cập nhật `display_name` là hành vi mong muốn. Không nên ghi đè dữ liệu do người dùng quản lý bằng một seed script chạy lại ở mọi release. Cần phân biệt dữ liệu hệ thống bất biến với dữ liệu cấu hình có thể được quản trị viên chỉnh sửa.

Idempotency không chỉ là “kiểm tra bảng tồn tại”. Một migration có thể tạo bảng thành công nhưng lỗi trước khi tạo index; lần chạy sau cần biết phần nào đã hoàn tất và cách tiếp tục. Với DDL không transactional hoặc thao tác ngoài database, cần có checkpoint và trạng thái đủ chi tiết để tiếp tục an toàn.

## Ngăn hai release chạy migration đồng thời

`parallelism: 1` không ngăn hai Job khác nhau chạy cùng database. Hai pipeline có thể cùng tạo `orders-db-migrate-r42` và `orders-db-migrate-r43` hoặc chạy từ hai nhánh release. Cần một cơ chế tuần tự hóa ở cấp release và ở cấp database.

Các biện pháp thường dùng:

- **Release concurrency lock:** pipeline chỉ cho một release của cùng database chạy migration tại một thời điểm.
- **Database advisory lock hoặc migration lock:** migration runner acquire lock trước khi đọc/áp dụng schema version và release lock khi kết thúc.
- **Unique migration version:** bảng tracking có khóa chính trên version để ngăn ghi nhận trùng.
- **Transaction:** nếu database hỗ trợ transactional DDL cho thao tác cần làm, gói thay đổi và tracking trong cùng transaction.
- **Lock timeout:** không chờ vô hạn khi một migration khác đang chạy; báo trạng thái rõ ràng để pipeline xử lý.

Ví dụ PostgreSQL có advisory lock cấp ứng dụng để tuần tự hóa runner:

```sql
-- Ví dụ minh họa; runner cần giữ cùng session/connection trong lúc migrate
SELECT pg_advisory_lock(4815162342);

-- Kiểm tra schema_migrations và áp dụng các migration còn thiếu

SELECT pg_advisory_unlock(4815162342);
```

Advisory lock phụ thuộc semantics của database và session/connection. Nếu kết nối bị mất, lock session-level được giải phóng; runner phải xử lý trường hợp không rõ migration đã commit đến đâu. Trong production nên dùng thư viện migration đã hỗ trợ locking hoặc triển khai transaction/lock cẩn thận thay vì chỉ chép hai câu SQL vào script.

## Expand-and-contract để giữ tương thích trong rolling update

Trong rolling update, Pod phiên bản cũ và mới có thể cùng chạy trong một khoảng thời gian. Vì vậy, schema mới cần tương thích với cả hai phiên bản trong giai đoạn chuyển tiếp.

Mẫu **expand-and-contract** chia thay đổi phá vỡ tương thích thành các giai đoạn:

1. **Expand:** thêm cột/bảng/index mới mà code cũ vẫn hoạt động được.
2. **Deploy compatible code:** triển khai phiên bản mới có thể đọc/ghi theo cách tương thích với schema cũ và mới.
3. **Backfill:** chuyển dữ liệu cũ sang cấu trúc mới theo batch, có checkpoint và kiểm tra.
4. **Switch reads/writes:** chuyển ứng dụng sang dùng cấu trúc mới sau khi dữ liệu đã sẵn sàng.
5. **Observe:** theo dõi lỗi, chênh lệch dữ liệu và phiên bản client còn dùng trường cũ.
6. **Contract:** ở release sau, khi không còn code cũ, mới xóa cột hoặc constraint cũ.

```mermaid
flowchart LR
    A[Schema cũ] --> B[Expand: thêm cấu trúc mới]
    B --> C[Code tương thích cả hai schema]
    C --> D[Backfill theo batch]
    D --> E[Chuyển đọc/ghi sang cấu trúc mới]
    E --> F[Theo dõi và xác minh]
    F --> G[Contract ở release sau]
```

Không nên gộp expand, chuyển toàn bộ code và drop cột cũ trong cùng một release nếu rolling update còn Pod cũ. Pod cũ có thể truy vấn cột vừa bị xóa hoặc ghi dữ liệu không đồng bộ với code mới.

### Ví dụ thay đổi tên cột

Giả sử bảng `customers` đang có cột `full_name` và muốn chuyển sang `display_name`:

- Release A: thêm `display_name`, giữ `full_name`.
- Release B: ứng dụng ghi cả hai cột hoặc dual-write có kiểm soát; backfill các hàng cũ.
- Release C: ứng dụng đọc `display_name`, tiếp tục duy trì tương thích trong thời gian quan sát.
- Release D: sau khi xác nhận không còn phiên bản cũ, ngừng ghi `full_name`.
- Release E: xóa `full_name` trong migration riêng.

Dual-write có thể tạo sai lệch nếu một thao tác thành công ở cột này nhưng thất bại ở cột kia. Nếu dùng dual-write, nên đặt trong cùng transaction hoặc có cơ chế đối soát. Với thay đổi lớn, có thể dùng một lớp mapping/trigger có kiểm soát trong giai đoạn chuyển tiếp.

## Backfill dữ liệu lớn không nên chặn toàn bộ rollout

Schema migration thường ngắn, nhưng backfill có thể xử lý hàng triệu hoặc hàng tỷ bản ghi. Chạy backfill trong một Job duy nhất với thời hạn dài có thể chiếm connection, IOPS và lock trong thời gian lâu; nếu Job bị restart, việc làm lại từ đầu có thể tốn kém.

Một backfill an toàn nên:

- Chia dữ liệu thành batch có giới hạn, ví dụ theo primary key hoặc khoảng thời gian.
- Lưu checkpoint sau mỗi batch đã commit.
- Có thể chạy lại một batch mà không tạo side effect trùng.
- Giới hạn tốc độ theo CPU, IOPS, lock wait và tải database.
- Có metric tiến độ, số bản ghi thành công/thất bại và thời gian dự kiến.
- Hỗ trợ pause/resume và dừng có kiểm soát.
- Có truy vấn đối soát để xác minh dữ liệu cũ và mới khớp nhau.

Ví dụ xử lý theo keyset pagination:

```sql
SELECT id, legacy_value
FROM customer_records
WHERE id > :last_processed_id
ORDER BY id
LIMIT 500;
```

Sau khi cập nhật thành công một batch, lưu `last_processed_id` trong checkpoint cùng transaction hoặc theo cơ chế bảo đảm không bỏ sót. Keyset pagination thường ổn định hơn offset pagination trên bảng lớn, nhưng cách chọn checkpoint cần tính đến bản ghi mới được thêm, cập nhật đồng thời và khả năng thay đổi điều kiện lọc.

Backfill nên được tách thành Job/workflow riêng nếu có thể chạy sau khi code mới đã tương thích. Điều đó cho phép rollout ứng dụng trước, sau đó chuyển dữ liệu dần mà không giữ release gate quá lâu. Nếu code mới không thể hoạt động khi dữ liệu chưa backfill xong, cần một điều kiện readiness/feature gate ở tầng ứng dụng và quy trình chuyển trạng thái rõ ràng.

## Transactional và non-transactional migration

Một số database cho phép nhiều DDL chạy trong transaction; một số thao tác DDL hoặc công cụ migration không thể rollback hoàn toàn. Khả năng transactional phụ thuộc database engine và câu lệnh cụ thể.

Trước khi chạy migration, cần biết:

- DDL có thể nằm trong transaction không?
- Nếu lỗi giữa chừng, thay đổi nào đã commit?
- Tạo index có khóa bảng hoặc ảnh hưởng write traffic không?
- Có hỗ trợ thao tác online/concurrent không?
- Migration có thể được chia thành nhiều bước nhỏ không?
- Có cách kiểm tra trước và sau khi chạy không?

Ví dụ PostgreSQL hỗ trợ `CREATE INDEX CONCURRENTLY` để giảm thời gian khóa ghi so với cách tạo index thông thường, nhưng câu lệnh này không được chạy bên trong transaction block. Nếu thất bại, có thể để lại index invalid cần kiểm tra và xử lý. Do đó migration cần biết rõ đặc tính của câu lệnh, không thể giả định toàn bộ file SQL đều rollback nguyên tử.

Với migration không transactional, nên thiết kế từng bước có thể tiếp tục an toàn: kiểm tra trạng thái trước khi tạo, xác minh đối tượng sau khi thao tác, lưu checkpoint và xử lý trạng thái dở dang. Không tự động xóa dữ liệu hoặc object đã tạo một phần nếu chưa xác định tác động.

## Quyền truy cập và bảo mật cho tác vụ migration

Migration Job thường cần quyền cao hơn ứng dụng runtime. API chỉ cần `SELECT/INSERT/UPDATE` trên một số bảng, trong khi migration cần tạo bảng, index hoặc thay đổi schema. Không nên cấp tài khoản DDL cho mọi replica API chỉ vì startup script cần chạy migration.

Thiết kế quyền nên tách:

- **Runtime credential:** quyền tối thiểu để ứng dụng phục vụ request.
- **Migration credential:** quyền DDL và DML cần thiết cho migration, chỉ cấp cho Job/pipeline và thu hồi hoặc xoay vòng theo chính sách.
- **Bootstrap/admin credential:** quyền cao hơn cho thao tác quản trị ban đầu; không mount thường trực vào workload.

Các thực hành cần có:

- Lấy credential từ Secret hoặc secret manager; không ghi password trong image, manifest công khai hoặc log.
- ServiceAccount của Job chỉ có quyền Kubernetes API cần thiết; nếu Job chỉ kết nối database, có thể không cần token ServiceAccount tự động mount.
- Giới hạn egress đến database và xác minh TLS.
- Dùng namespace và network policy phù hợp.
- Ghi log migration version, release ID, thời gian, kết quả và actor; không ghi credential hoặc dữ liệu nhạy cảm.
- Kiểm soát ai được tạo Job với migration image/command và Secret tương ứng.

Quyền tạo Pod hoặc Job trong namespace có thể gián tiếp cho phép sử dụng Secret được mount. Vì vậy, RBAC và admission policy cần giới hạn ai có thể sửa `serviceAccountName`, volume, image và command của migration Job.

## Quan sát, cảnh báo và chẩn đoán migration Job

Migration là một workload vận hành nên cần theo dõi như một release component:

- Job `Complete` hay `Failed`.
- Số lần thử lại và lý do Pod kết thúc.
- Thời gian chạy migration và từng bước.
- Database lock wait, connection count, transaction duration và replication lag.
- Schema version trước/sau.
- Số bản ghi backfill, checkpoint và số lỗi.
- Pod scheduling, image pull, Secret mount và network connection.

Các lệnh hữu ích:

```bash
# Xem Job và trạng thái completion
kubectl get jobs -n production
kubectl describe job orders-db-migrate-r42 -n production

# Xem Pod do Job tạo
kubectl get pods -n production \
  -l app.kubernetes.io/component=migration -o wide

# Đọc log migration
kubectl logs job/orders-db-migrate-r42 -n production

# Xem events trong namespace
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# Chờ Job hoàn tất
kubectl wait --for=condition=complete \
  job/orders-db-migrate-r42 -n production --timeout=15m
```

Nếu Job không hoàn tất, phân loại lỗi trước khi retry:

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Pod Pending | Thiếu tài nguyên, taint/affinity, quota hoặc node không phù hợp | Kiểm tra Pod events và capacity; không tạo thêm Job trùng |
| `ImagePullBackOff` | Image/tag/digest sai, registry hoặc credential lỗi | Xác minh artifact và imagePullSecret |
| `CreateContainerConfigError` | Secret/ConfigMap thiếu hoặc key sai | Kiểm tra tham chiếu cấu hình và quyền đọc Secret |
| Container exit sớm | Command sai, migration binary lỗi hoặc cấu hình DB thiếu | Đọc log và exit code |
| Connection timeout | DNS, NetworkPolicy, firewall, TLS hoặc database không sẵn sàng | Kiểm tra đường mạng và dependency health |
| Lock timeout | Migration khác đang giữ lock hoặc giao dịch bị kẹt | Xác định owner/transaction; tránh kill session tùy tiện |
| Job vượt `activeDeadlineSeconds` | Migration lâu hơn dự kiến hoặc bị chờ lock/I/O | Kiểm tra tiến độ và trạng thái commit trước khi chạy lại |
| Job `Failed` sau một số lần retry | Lỗi lặp lại hoặc backoffLimit đã đạt | Kiểm tra trạng thái schema và migration tracking trước khi tạo Job mới |

Không xóa Job/Pod thất bại ngay khi thấy lỗi nếu cần log và event để điều tra. Nếu dùng TTL cleanup, hãy bảo đảm log đã được chuyển đến hệ thống tập trung trước khi đối tượng bị xóa.

## Rollback ứng dụng và migration dữ liệu là hai quyết định khác nhau

Rollback Deployment đưa Pod template về revision trước, nhưng không tự khôi phục database. Một migration đã commit có thể đã thêm cột, chuyển dữ liệu hoặc xóa thông tin. Việc chạy migration ngược có thể không an toàn hoặc không thể khôi phục dữ liệu đã mất.

Với thay đổi schema, nên ưu tiên migration tiến có khả năng tương thích ngược và roll-forward khi cần sửa lỗi. Nếu cần rollback ứng dụng, schema expand vẫn được giữ để phiên bản cũ có thể chạy. Chỉ contract/drop dữ liệu cũ sau khi chắc chắn không còn phiên bản hoặc consumer nào phụ thuộc.

Trước migration phá hủy, đánh giá backup, point-in-time recovery, RPO/RTO và thử restore. Backup chỉ hữu ích khi đã kiểm tra khả năng phục hồi. Với dữ liệu có thể được tái tạo, cân nhắc backfill hoặc reconciliation thay vì restore toàn bộ database gây mất các giao dịch mới hơn.

Một quyết định rollback cần trả lời:

- Phiên bản cũ có tương thích với schema hiện tại không?
- Migration đã thay đổi hoặc xóa dữ liệu nào?
- Có thể roll-forward bằng migration sửa lỗi an toàn hơn không?
- Nếu restore backup, các giao dịch phát sinh sau điểm backup sẽ được xử lý thế nào?
- Có thể chạy hai phiên bản ứng dụng đồng thời trong thời gian chuyển tiếp không?

## Các mẫu điều phối phổ biến

### Mẫu 1: migration trước, rollout sau

Phù hợp với thay đổi schema tương thích ngược, có thời gian chạy ngắn và cần hoàn tất trước code mới. Pipeline tạo Job, chờ `Complete`, rồi cập nhật Deployment.

### Mẫu 2: expand, rollout tương thích, backfill và contract sau

Phù hợp với thay đổi lớn hoặc dữ liệu nhiều. Migration mở rộng schema trước; code mới tương thích cả hai dạng; backfill chạy riêng; bước xóa cấu trúc cũ được thực hiện ở release sau.

### Mẫu 3: init container cho chuẩn bị theo Pod

Phù hợp với tạo thư mục, render cấu hình hoặc tải artifact cục bộ. Tác vụ phải an toàn khi chạy lại và không thực hiện migration dùng chung có side effect không idempotent.

### Mẫu 4: Job/workflow có checkpoint cho backfill dài

Phù hợp với tác vụ batch có thể kéo dài qua nhiều giờ hoặc ngày. Cần checkpoint, pause/resume, rate limit, metric tiến độ và quy trình đối soát.

## Tình huống tổng hợp: nâng cấp schema cho API đơn hàng

Phiên bản API mới cần cột `delivery_status` trong bảng `orders`. Phiên bản cũ vẫn đang phục vụ request trong rolling update. Nếu migration tạo cột và code mới bắt đầu dùng ngay, các Pod cũ vẫn hoạt động bình thường nếu cột mới không bắt buộc và không thay đổi truy vấn cũ.

Quy trình an toàn có thể là:

1. Release A chạy migration Job thêm `delivery_status` cho phép NULL và index phù hợp.
2. Xác minh schema version và index đã sẵn sàng.
3. Rollout phiên bản API có thể đọc cột mới nhưng vẫn tương thích dữ liệu cũ.
4. Chạy backfill Job theo batch để điền `delivery_status` cho các đơn hàng cũ; lưu checkpoint và metric.
5. Đối soát số bản ghi còn NULL và xác minh logic nghiệp vụ.
6. Rollout phiên bản chỉ dựa trên cột mới khi dữ liệu đã đáp ứng điều kiện.
7. Ở một release sau, thêm constraint NOT NULL hoặc loại bỏ đường tương thích cũ nếu đã xác minh không còn consumer cũ.

Nếu rollout bước 3 lỗi, có thể rollback Pod template về phiên bản cũ vì schema vẫn giữ cột cũ và cột mới chưa phá vỡ tương thích. Không cần chạy migration ngược để xóa `delivery_status`. Nếu backfill lỗi, Job có thể tiếp tục từ checkpoint sau khi xác định batch cuối đã commit hay chưa.

## Quy trình kiểm tra trước và sau migration

**Trước khi chạy:**

1. Xác nhận đúng database, cluster, namespace và release ID.
2. Xác minh schema version hiện tại và migration chưa được áp dụng.
3. Đọc kế hoạch DDL, lock behavior, thời gian dự kiến và tác động lên traffic.
4. Kiểm tra quyền migration, Secret, network, quota và resource requests.
5. Xác định cơ chế khóa để không có release khác chạy đồng thời.
6. Xác minh backup/restore khi mức rủi ro yêu cầu.
7. Xác định timeout, backoff, stop condition và người chịu trách nhiệm.

**Trong khi chạy:**

1. Tạo Job với image digest và release ID xác định.
2. Theo dõi Job condition, Pod logs, events và database metrics.
3. Không tạo Job thứ hai chỉ vì lệnh chờ của pipeline timeout; trước hết kiểm tra Job gốc và trạng thái database.
4. Nếu lỗi, dừng theo runbook và xác định migration đã commit toàn bộ, một phần hay chưa bắt đầu.

**Sau khi chạy:**

1. Xác minh schema version và checksum migration.
2. Kiểm tra bảng, index, constraint hoặc dữ liệu đã thay đổi.
3. Đối soát số bản ghi và invariant nghiệp vụ nếu có backfill.
4. Chỉ tiếp tục rollout khi điều kiện tương thích đã đạt.
5. Theo dõi ứng dụng, query latency, lock wait và replication lag.
6. Lưu release ID, image digest, migration version, thời gian, kết quả và log.

## Những lỗi thiết kế thường gặp

- **Chạy migration trong mọi replica:** tạo nhiều writer cùng thay đổi schema và kéo dài startup.
- **Cho rằng Job `parallelism: 1` là khóa toàn hệ thống:** hai Job khác nhau vẫn có thể chạy đồng thời; cần lock ở pipeline/database.
- **Cho rằng Job thành công nghĩa là dữ liệu đúng:** cần xác minh schema version, dữ liệu và invariant nghiệp vụ.
- **Retry migration mà không kiểm tra trạng thái:** có thể lặp side effect hoặc chạy trên schema đã thay đổi một phần.
- **Gộp backfill lớn vào migration ngắn:** giữ release gate lâu, tạo tải database và khó tiếp tục sau lỗi.
- **Drop cột trong cùng release với rollout code mới:** Pod cũ có thể vẫn cần cột đó.
- **Dùng credential DDL cho API:** mở rộng quyền của mọi replica vượt nhu cầu runtime.
- **Dựa vào thứ tự `kubectl apply`:** apply không bảo đảm Job hoàn tất trước Deployment.
- **Dọn Job quá sớm:** mất log/events cần cho điều tra và audit.
- **Coi rollback ứng dụng là rollback dữ liệu:** Pod template và trạng thái database có vòng đời khác nhau.

## Câu hỏi tự kiểm tra

- Vì sao init container không phù hợp để chạy schema migration dùng chung cho mọi replica?
- Khi nào nên dùng Job thay cho init container?
- `completions`, `parallelism`, `backoffLimit` và `activeDeadlineSeconds` điều khiển phần nào của Job?
- Vì sao `parallelism: 1` không thay thế database lock hoặc release concurrency lock?
- Migration tracking table và checksum giúp ngăn lỗi gì?
- Khi nào nên dùng transactional DDL và khi nào cần checkpoint cho migration dở dang?
- Expand-and-contract giúp rolling update tương thích với schema như thế nào?
- Vì sao backfill dữ liệu lớn nên chia batch và có checkpoint?
- Vì sao rollback Deployment không tự hoàn tác migration đã commit?
- Sau khi Job hoàn tất, cần xác minh những gì trước khi rollout ứng dụng?

Điều phối khởi tạo dữ liệu và migration có kiểm soát đòi hỏi xác định đúng phạm vi tác vụ, thứ tự release, quyền thực thi, khả năng chạy lại và tính tương thích giữa các phiên bản ứng dụng. Init container giải quyết chuẩn bị theo Pod; Job và pipeline tạo điểm kiểm soát cho tác vụ dùng chung; database lock, migration tracking và idempotency bảo vệ trước chạy trùng; expand-and-contract giữ schema tương thích trong rolling update. Khi các lớp này được phối hợp, việc cập nhật ứng dụng có thể diễn ra mà không để nhiều replica cùng thay đổi dữ liệu hoặc làm một lỗi migration biến thành sự cố toàn bộ dịch vụ.
