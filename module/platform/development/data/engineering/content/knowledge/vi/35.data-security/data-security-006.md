# Quản lý secret, thông tin kết nối và luân chuyển thông tin xác thực

Trong chương **Bảo mật dữ liệu** của module **DATA_ENGINEERING**, dữ liệu có thể được bảo vệ bằng phân quyền, mã hóa và kiểm tra chất lượng, nhưng toàn bộ hệ thống vẫn có thể bị truy cập trái phép nếu thông tin xác thực của pipeline bị lộ. Một DAG Airflow, job Spark, dự án dbt hay dịch vụ thu thập CDC thường phải kết nối tới cơ sở dữ liệu, object storage, message broker và API bên ngoài. Những kết nối này cần danh tính, quyền và cơ chế gia hạn an toàn.

**Mục tiêu bài học:** phân biệt thông tin cấu hình kết nối với secret; chọn cơ chế lưu, cấp phát và kiểm soát truy cập; tích hợp secret vào các workload batch/streaming; thực hiện rotation không làm gián đoạn pipeline; xử lý lộ lọt, hết hạn và sai quyền; kiểm chứng bằng thử nghiệm, log kiểm toán và chỉ số vận hành.

## 1. Hiểu đúng secret và thông tin kết nối

**Secret** là dữ liệu mà ai có được có thể dùng để chứng thực, ký, giải mã hoặc thay mặt một danh tính thực hiện hành động. Ví dụ: mật khẩu cơ sở dữ liệu, API token, client secret OAuth, khóa riêng TLS, private key tài khoản dịch vụ và token phiên.

**Thông tin kết nối** mô tả đích kết nối và phương thức truy cập: hostname, port, database, tên topic, loại driver, tên principal, cơ chế xác thực, chế độ TLS, thời gian timeout. Các trường này không nhất thiết là secret, nhưng một số có thể là metadata nội bộ nhạy cảm và vẫn cần quyền đọc phù hợp.

**Credential** là bằng chứng xác thực thực tế; nó có thể là secret tĩnh, token ngắn hạn hoặc chứng chỉ được cấp động. **Danh tính workload** (*workload identity*) là danh tính dành cho ứng dụng/job dùng để xin quyền, chẳng hạn role gắn với service account hoặc token phát hành theo liên kết tin cậy OIDC.

| Thành phần | Ví dụ minh họa | Cách quản lý |
| --- | --- | --- |
| Đích và cấu hình kết nối | `analytics-db.internal`, cổng 5432, database `warehouse` | Cấu hình theo môi trường, version control nếu được cho phép; kiểm soát việc lộ metadata nhạy cảm |
| Bí mật xác thực | Mật khẩu PostgreSQL, khóa riêng, API key | Secret manager/vault; tuyệt đối không commit giá trị thực |
| Danh tính và quyền | `spark-stream-prod` chỉ có quyền ghi bảng bronze | IAM/ACL/RBAC; cấp quyền tối thiểu theo vai trò và tài nguyên |
| Token phiên ngắn hạn | Token có hạn sử dụng vài phút/giờ | Cấp khi chạy, làm mới trước hạn, không lưu lâu dài |
| Chứng chỉ kết nối | Chứng chỉ server, CA trust bundle, client certificate | Quản lý vòng đời chứng chỉ và private key riêng; xác minh chuỗi tin cậy |
| Bản tham chiếu secret | `secret://data/prod/warehouse/reader` | Có thể lưu trong cấu hình; bản thân tên đường dẫn cũng nên giới hạn lộ lọt nếu chứa metadata nhạy cảm |

Một chuỗi kết nối dạng `postgresql://user:password@host:5432/db` là **secret hoàn chỉnh**, không chỉ là “cấu hình”. Tránh ghi URI chứa mật khẩu vào file YAML, traceback, command line, biến XCom, Spark event log hoặc giao diện theo dõi DAG.

### 1.1. Rủi ro thường gặp

| Điểm rò rỉ/lỗi | Hậu quả | Kiểm soát cần có |
| --- | --- | --- |
| Mật khẩu trong Git, notebook hoặc file `.env` được commit | Người có quyền đọc repository có thể dùng credential | Secret scanning, chặn ở pre-commit/CI, thu hồi credential đã lộ |
| Secret nằm trong Docker image, artifact build hay backup không kiểm soát | Bí mật tồn tại lâu sau khi xóa ở mã nguồn | Không đưa secret vào build; kiểm tra và giới hạn truy cập artifact |
| In toàn bộ connection object hoặc biến môi trường ra log | Log, dashboard, cảnh báo có thể chứa mật khẩu | Redaction, cấu trúc log có allowlist, kiểm tra quyền/retention của log |
| Một tài khoản dùng chung cho Airflow, dbt và Spark | Khó biết ai truy cập; rotation làm hỏng nhiều job cùng lúc | Danh tính/credential theo workload, môi trường và phạm vi quyền |
| Token sống quá lâu, không luân chuyển | Cửa sổ sử dụng trái phép kéo dài | Ưu tiên token ngắn hạn và cơ chế refresh, theo dõi ngày hết hạn |
| Đổi mật khẩu khi job đang chạy, không có phiên bản chuyển tiếp | Job, pool kết nối, streaming task mất quyền | Rotation theo giai đoạn, dual credential nếu hệ thống cho phép, kiểm thử reconnect |
| Bỏ xác minh TLS để “sửa lỗi kết nối” | Có thể kết nối sai server hoặc bị nghe lén | TLS với xác thực hostname/chứng chỉ, quản lý CA và certificate rotation |

Điểm nguy hiểm trong data engineering là **không chỉ có tiến trình đang chạy**. Còn có scheduler đọc DAG, executor chạy task, container khởi động lại, Spark driver/executor, notebook cá nhân, CI runner, pipeline backfill và job replay nhiều tháng sau. Tất cả phải lấy credential từ cơ chế được phép vào đúng thời điểm cần sử dụng.

## 2. Kiến trúc quản lý secret tập trung

Một kiến trúc tham chiếu:

```mermaid
flowchart LR
    CI["CI/CD: kiểm tra quyền và chính sách"] --> ID["IAM / workload identity"]
    A["Airflow task"] --> ID
    B["dbt run"] --> ID
    C["Spark driver / executor"] --> ID
    ID --> S["Secret manager / Vault<br/>hoặc cấp credential động"]
    S --> A
    S --> B
    S --> C
    A --> D["CSDL / API"]
    B --> D
    C --> E["Object storage / Kafka"]
    S --> LOG["Audit: ai, lúc nào, secret ref nào"]
```

Sơ đồ diễn đạt **luồng cấp quyền và phân phối secret logic**, không yêu cầu mọi nền tảng phải chuyển secret vào toàn bộ tiến trình. Với dịch vụ hỗ trợ xác thực bằng workload identity trực tiếp, runtime có thể xin token ngắn hạn và kết nối đích mà không cần lấy mật khẩu tĩnh.

Phân biệt vai trò của các thành phần:

- **Secret manager/vault:** lưu phiên bản secret, kiểm soát ai được đọc, hỗ trợ audit/rotation và đôi khi cấp credential động. Ví dụ nhóm sản phẩm thường dùng: cloud secret manager hoặc HashiCorp Vault.
- **KMS/HSM:** quản lý khóa mã hóa và thao tác mật mã. Có thể được secret manager sử dụng ở phía dưới, nhưng **một khóa KMS không tự thay thế toàn bộ chức năng cấp phát, version và rotation mật khẩu ứng dụng**.
- **IAM/RBAC và workload identity:** xác định *job nào* có quyền đọc secret hoặc gọi tài nguyên đích. Tránh credential của cá nhân chạy production.
- **Orchestrator/runtime:** nạp secret đúng lúc, giới hạn phạm vi và không để giá trị xuất hiện trong mã, log hoặc artifact.
- **Audit/observability:** ghi actor, mục đích, thời gian, ref/version và kết quả cấp quyền; không ghi nội dung secret.

### 2.1. Các nguyên tắc thiết kế

1. **Không đặt giá trị secret trong mã nguồn.** Chỉ sử dụng tham chiếu, danh tính hoặc tên kết nối logic trong cấu hình.
2. **Quyền tối thiểu:** mỗi runtime chỉ được đọc đúng secret cần dùng và chỉ có các quyền dữ liệu cần thiết, ví dụ reader không được `DROP TABLE`.
3. **Tách môi trường và workload:** `dev`, `staging`, `prod` không dùng chung credential; Airflow, dbt, Spark có thể cần principal riêng dù cùng đích dữ liệu.
4. **Ưu tiên credential ngắn hạn:** federation, managed identity/IAM authentication hoặc credential động giúp giảm mật khẩu tĩnh; runtime phải xử lý hết hạn và refresh.
5. **Mã hóa khi lưu và khi truyền:** secret trong storage được bảo vệ bằng khóa có kiểm soát; giao tiếp với secret service và data service dùng TLS xác minh server.
6. **Phân quyền cập nhật tách khỏi sử dụng:** pipeline được **đọc** secret của mình; chỉ tiến trình rotation/nhóm có trách nhiệm mới được **ghi/đổi phiên bản**.
7. **Không để secret đi qua nhiều lớp không cần thiết:** chẳng hạn tránh đẩy giá trị lên scheduler, đưa vào XCom hoặc sao chép vào mọi executor khi chỉ driver cần dùng.
8. **Có thể truy vết và thu hồi:** biết phiên bản nào đang được workload nào dùng để thu hồi mà không đoán.

Sử dụng biến môi trường không biến secret thành an toàn tuyệt đối: biến có thể bị công cụ chẩn đoán, tiến trình có quyền phù hợp, dump lỗi hoặc log môi trường hiển thị. Chỉ inject khi runtime khởi chạy, giảm số tiến trình được cấp, tránh in ra log và xét phương thức file mount/SDK khi phù hợp.

## 3. Quản lý vòng đời: tạo, cấp phát, sử dụng, rotation và thu hồi

Một secret phải có chủ sở hữu và vòng đời rõ ràng:

```mermaid
flowchart LR
    A["Tạo / cấp secret"] --> B["Gắn quyền và metadata"]
    B --> C["Phân phối theo danh tính"]
    C --> D["Workload sử dụng"]
    D --> E["Rotation / gia hạn"]
    E --> C
    E --> F["Thu hồi bản cũ"]
    F --> G["Lưu audit và xác nhận đóng"]
```

Metadata quản lý nên bao gồm:

| Thuộc tính | Ví dụ có ý nghĩa |
| --- | --- |
| Secret ID/ref | `data/prod/warehouse/dbt-reader` |
| Chủ sở hữu | Nhóm data platform và owner của hệ thống đích |
| Môi trường, consumer | Production, job dbt đọc warehouse |
| Loại/xác thực | DB user/password, token ngắn hạn, certificate/private key |
| Quyền được cấp | Được `SELECT` trên schema báo cáo, không có quyền DDL |
| Version và trạng thái | `v1` đang sử dụng, `v2` đang kiểm thử, bản cũ đã thu hồi |
| Ngày cấp/hết hạn và chính sách | TTL/expiration do hệ thống hỗ trợ, thời hạn kiểm tra luân chuyển |
| Nơi truy vết | Log secret access, dashboard job health, runbook rotation |
| Khả năng quay lui | Cơ chế chuyển consumer về version trước khi thu hồi; quy trình cấp mới nếu đã bị lộ |

Không lưu password/token dưới dạng metadata. Nếu phải ghi thông tin nhận diện đối tượng thì dùng ref/ID hoặc fingerprint được phép, **không** dùng hash yếu nhằm “ẩn” một mật khẩu có thể đoán.

### 3.1. Chọn phương thức xác thực

| Cách làm | Ưu điểm | Chi phí/rủi ro vận hành |
| --- | --- | --- |
| Workload identity/IAM tới dịch vụ đích | Không cần mật khẩu dài hạn lưu trong ứng dụng; tách quyền theo workload | Cần cấu hình trust, scope, TTL và chính sách refresh |
| Token/credential động do vault cấp | Hạn sử dụng ngắn, có thể thu hồi theo lease | Cần xử lý gia hạn lease, kết nối đang mở, tính sẵn sàng của vault |
| Secret tĩnh lưu trong secret manager | Tích hợp được với CSDL/API cũ | Cần lịch rotation, phiên bản chuyển tiếp, giới hạn ảnh hưởng nếu lộ |
| Secret hardcode trong mã, container, DAG | Không có lợi thế an toàn có thể chấp nhận | Tránh sử dụng; phải thu hồi nếu đã lộ |

Lựa chọn phụ thuộc hệ thống đích. Một số CSDL và dịch vụ có hỗ trợ token ngắn hạn; một số API bên thứ ba chỉ cấp key tĩnh. Không hứa rằng đưa mật khẩu vào vault tự động tạo được tính năng **zero downtime rotation** nếu hệ thống đích chỉ cho một mật khẩu hoạt động.

## 4. Tách cấu hình kết nối khỏi giá trị xác thực

Ví dụ file cấu hình nội bộ chỉ chứa tham chiếu:

```yaml
connections:
  warehouse_reader:
    host: analytics-db.internal
    port: 5432
    database: warehouse
    auth:
      method: secret_manager
      secret_ref: secret://data/prod/postgres/etl-reader
    tls:
      verify_hostname: true
      ca_bundle_ref: config://ca/warehouse
    timeout_seconds: 15
```

Đây là **cấu trúc khái niệm**, không phải file cấu hình mặc định của Airflow, dbt, Spark hay một SDK cụ thể. Một công cụ tích hợp phải ánh xạ `secret_ref` sang kho secret và dựng đối tượng kết nối lúc chạy. Không chuyển thành:

```yaml
# Sai: không lưu giá trị xác thực trong file hoặc Git.
username: etl_reader
password: "actual-production-password"
```

Tên người dùng cũng nên do cấu hình có kiểm soát hoặc dữ liệu trả về từ kho secret cung cấp, tùy trường hợp; không suy đoán rằng chỉ password mới cần bảo vệ.

### 4.1. Kết nối dbt

Một cấu hình `profiles.yml` cho adapter PostgreSQL có thể tham chiếu biến do môi trường thực thi cấp:

```yaml
data_eng:
  target: prod
  outputs:
    prod:
      type: postgres
      host: "{{ env_var('DBT_PG_HOST') }}"
      port: 5432
      dbname: warehouse
      schema: analytics
      user: "{{ env_var('DBT_PG_USER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_PG_PASSWORD') }}"
      threads: 4
```

Ở đây CI/orchestrator phải lấy giá trị từ secret manager ngay khi chạy và inject vào môi trường an toàn; **không tạo file `.env` chứa password trong repository**. Trong các phiên bản dbt hỗ trợ, tiền tố `DBT_ENV_SECRET_` dùng cho biến môi trường nhạy cảm tại các ngữ cảnh được cho phép (đặc biệt `profiles.yml` và `packages.yml`), với biện pháp hạn chế hiển thị giá trị trong log dbt. Tuy nhiên redaction của dbt không bảo vệ mọi công cụ hoặc lệnh shell chạy cùng job. Kiểm tra tài liệu version dbt và adapter đang dùng trước khi áp dụng.

Cần phân biệt quyền của **dbt reader** và **dbt transform writer**: model tạo bảng/view có thể cần quyền DDL riêng, nhưng không vì vậy cấp quyền quản trị toàn bộ database. Nếu dbt có thể dùng role/identity trực tiếp của nền tảng cloud, cân nhắc thay thế mật khẩu tĩnh.

### 4.2. Kết nối Airflow

Trong Airflow, đặt **Connection ID** logic trong DAG; giá trị thực được quản lý bởi secret backend được cấu hình cho deployment. Ví dụ:

```python
from airflow.providers.postgres.hooks.postgres import PostgresHook

def count_orders():
    # Hàm được gọi bên trong task lúc chạy, không đọc secret
    # khi scheduler chỉ đang parse file DAG.
    hook = PostgresHook(postgres_conn_id="warehouse_reader")
    with hook.get_conn() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM analytics.orders")
            return cursor.fetchone()[0]
```

Tên `warehouse_reader` là **tham chiếu kết nối**, không phải username/password. Secret backend chỉ hoạt động khi đã cấu hình đúng đường dẫn, xác thực backend và quyền cho service account của worker. Không truyền connection URI đầy đủ trong DAG, Airflow Variable, task parameter hoặc XCom. Nếu dùng Airflow metadata DB để lưu connection, phải kiểm tra mã hóa khóa Fernet, quyền truy cập UI/API và chính sách backup; nên sử dụng secret backend khi có thể.

**Lưu ý:** kết nối được cache trong tiến trình hoặc pool có thể tiếp tục dùng bản cũ sau rotation. Cần xác định chính xác hook/backend lấy lại credential vào lúc nào và có cần khởi động lại worker hoặc tái tạo pool hay không.

### 4.3. Kết nối Spark, batch và streaming

Với Spark, trách nhiệm cấp secret phụ thuộc nơi kết nối được mở:

- **Driver:** nếu driver kết nối tới metadata service hoặc điều phối thao tác ghi, chỉ cấp secret cho driver khi có thể.
- **Executor:** nếu từng executor đọc/ghi qua JDBC hoặc API, phải phân phối credential theo cơ chế bảo mật của nền tảng; tránh `collect` hoặc broadcast đối tượng chứa secret không kiểm soát, cũng tránh ghi credential vào `spark.conf`/Spark UI/event log.
- **Job theo lô:** có thể lấy credential mới ở đầu job; nếu job kéo dài hơn TTL, cần refresh hoặc quản lý phiên làm việc.
- **Streaming liên tục:** phải thiết kế token refresh, connection reconnect, checkpoint/replay và sự kiện rotation khi job chưa kết thúc. Secret mount cập nhật không bảo đảm thư viện kết nối sẽ tự nạp lại giá trị đã cache.
- **Đọc object storage/cloud:** ưu tiên role/managed identity gắn với runtime thay vì nhúng access key dài hạn trong Spark code.

Với Kubernetes, cơ chế secret volume/CSI hoặc external secrets controller có thể hỗ trợ phân phối và đồng bộ tùy cấu hình. Kiểm tra quyền file mount, lịch đồng bộ, cách refresh của container và log. **Kubernetes Secret đơn thuần không đồng nghĩa đã có mã hóa at rest, IAM tối thiểu và rotation tự động**; tất cả còn phụ thuộc cấu hình cluster và tích hợp secret manager.

## 5. Luân chuyển thông tin xác thực mà không gián đoạn pipeline

**Rotation** là thay thông tin xác thực đang dùng bằng phiên bản mới và thu hồi phiên bản cũ theo trình tự kiểm soát. Với mật khẩu, cần đồng bộ **hai nơi**: trạng thái tại hệ thống đích (cơ sở dữ liệu/API) và secret mà ứng dụng thực sự nhận được. Thay một bên mà bên kia không kịp chuyển sẽ gây lỗi xác thực.

### 5.1. Kịch bản rotation có hai credential đồng thời

Giả sử hệ thống nguồn cho phép **hai principal độc lập** cùng đảm nhiệm một vai trò chỉ đọc: `etl_reader_a` (đang hoạt động) và `etl_reader_b` (mới). Các phiên bản này là tài khoản kỹ thuật ví dụ, không chứa password thực tế.

```mermaid
sequenceDiagram
    participant O as Owner/Rotation job
    participant DB as Database
    participant SM as Secret manager
    participant W as Airflow/dbt/Spark
    O->>DB: Tạo principal B + quyền tối thiểu
    O->>SM: Tạo secret version B (chưa active)
    O->>W: Kiểm thử dùng version B
    W->>DB: Xác thực B + kiểm tra tác vụ thật
    DB-->>W: Thành công
    O->>SM: Chuyển tham chiếu active sang B
    O->>W: Reload/reconnect theo runtime
    W->>DB: Kết nối mới bằng B
    O->>O: Quan sát error, job và audit
    O->>DB: Thu hồi principal A sau khi hết consumer cũ
    O->>SM: Vô hiệu/đóng version A
```

Các bước vận hành:

1. **Kiểm kê:** xác định tất cả consumer bằng lineage, log truy cập, danh sách connection và owner; bao gồm job chạy ít khi, notebook, dashboard, backfill, ứng dụng ngoài và phiên đang mở.
2. **Tạo credential mới:** cấp credential B vào đúng hệ thống đích, cùng phạm vi quyền cần thiết, có thời hạn/chính sách riêng. Không copy mật khẩu trong ticket hoặc chat.
3. **Lưu version mới:** đưa vào secret manager theo cơ chế phù hợp, kiểm tra ACL đọc/ghi và audit; chưa chuyển client production.
4. **Thử thực tế:** từ danh tính của mỗi runtime, kết nối với B, kiểm tra TLS, truy vấn/quyền cần thiết và phản hồi lỗi khi quyền thiếu. Đo cả tác động hiệu năng nếu cần.
5. **Chuyển consumer:** cập nhật secret ref/version hoặc active pointer; làm mới pool, worker, pod hoặc stream client theo nhu cầu. Job mới và các phiên reconnect phải dùng B.
6. **Theo dõi cửa sổ chuyển tiếp:** không còn đăng nhập A từ consumer dự kiến; dashboard/job/backfill đều đạt SLA; không có tăng `authentication_failed` hay `permission_denied`.
7. **Thu hồi A:** chỉ sau khi có bằng chứng, vô hiệu principal/credential A ở hệ thống đích; đánh dấu secret version A không còn được cấp, theo dõi xác nhận cuối.
8. **Đóng thay đổi:** lưu version đã chuyển, actor, thời điểm, thử nghiệm, metric và quyết định vào runbook/audit, **không lưu giá trị secret**.

Điểm mấu chốt: **không phải CSDL/API nào cũng cho hai mật khẩu hoạt động trên cùng một principal**. Nếu hệ thống chỉ cho thay trực tiếp một password, không thể hứa hẹn thời gian chuyển tiếp bằng cách thêm “version B” trong vault. Khi đó phải dùng hai tài khoản có cùng quyền, cơ chế token ngắn hạn/đổi mật khẩu hỗ trợ bởi nhà cung cấp, hoặc kế hoạch bảo trì/dừng ghi có kiểm soát.

### 5.2. Ma trận chuyển đổi và quay lui

| Giai đoạn | Trạng thái credential | Tiêu chí đi tiếp | Phương án khi lỗi |
| --- | --- | --- | --- |
| Trước thay đổi | A hoạt động, B chưa cấp | Có đủ danh sách consumer và quyền cần cấp | Không triển khai khi không biết consumer quan trọng |
| Chuẩn bị B | A và B đều hợp lệ, B chưa active | Health check B với runtime thật thành công | Hủy B, giữ A |
| Chuyển workload | A và B đều hợp lệ, workload mới dùng B | Đã reload cache/pool, smoke test và theo dõi ổn định | Chuyển về A **nếu A còn hợp lệ và chưa bị lộ** |
| Kết thúc chuyển | B active; A chưa thu hồi | Không còn client dùng A trong khoảng quan sát đã định | Gia hạn cửa sổ hoặc sửa consumer còn sót |
| Thu hồi A | B là lựa chọn hợp lệ duy nhất | Thử lại tất cả đường chính và lịch sử replay | Nếu B lỗi, cấp credential mới theo quy trình; không mặc định bật lại A |

Sau khi thu hồi A, “rollback” đơn giản bằng đổi pointer có thể **không hoạt động**, vì phía CSDL đã vô hiệu A. Nếu A bị lộ, tuyệt đối không bật lại A để chữa lỗi triển khai. Khi cần, phát credential mới C và chuyển consumer theo quy trình xử lý sự cố.

### 5.3. Token và chứng chỉ có vòng đời khác mật khẩu

- **Token ngắn hạn:** xác định thời điểm hết hạn, refresh trước hạn với khoảng dự phòng, quản lý clock skew, tránh nhiều worker cùng refresh gây tải lớn; xử lý lại yêu cầu khi token hết hạn theo nguyên tắc idempotency.
- **Credential động của vault:** lease có thể hết hạn hoặc bị revoke; runtime phải biết renew/đăng ký lại và tạo kết nối mới. Giữ kết nối cũ không đồng nghĩa mọi truy vấn tương lai vẫn được chấp nhận.
- **Chứng chỉ TLS/mTLS:** thay server/client certificate và key, quản lý chuỗi tin cậy, hostname/SAN, CA bundle mới/cũ theo giai đoạn; kiểm tra hạn chứng chỉ. Rotation certificate khác với đổi password.
- **API key của đối tác:** có thể hỗ trợ nhiều key cùng lúc hoặc chỉ một key; xác minh giới hạn này trước khi đặt mốc chuyển. Phân tách key production và test, scope tối thiểu và quy trình thu hồi với đối tác.
- **Thông tin kết nối:** thay hostname, proxy, CA hoặc port có thể gây gián đoạn dù secret không đổi. Phải kiểm thử toàn bộ connection profile, không chỉ password.

## 6. Xử lý lỗi, hết hạn và nghi vấn lộ lọt

Phân loại sự cố để quyết định cách phản ứng:

| Tình huống | Tín hiệu | Phản ứng |
| --- | --- | --- |
| Secret thiếu hoặc runtime không được cấp quyền đọc | `NotFound`, `AccessDenied` khi lấy secret | Fail fast có mã lỗi không lộ secret; xác minh đúng ref, role, môi trường |
| Secret manager mất kết nối tạm thời | Timeout, lỗi dịch vụ 5xx | Retry có giới hạn/backoff; dùng cache chỉ theo TTL/chính sách đã duyệt; không tự lấy credential từ nguồn không tin cậy |
| Credential hết hạn/đã thu hồi | CSDL trả lỗi authentication, token expiry | Refresh/cấp lại; reconnect theo cơ chế chính thức; không giảm bảo mật hoặc thử credential cũ vô hạn |
| Quyền tài nguyên bị thu hẹp | Đăng nhập thành công nhưng `permission denied` khi ghi | Xác minh quyền tối thiểu với owner đích, không tự cấp quyền rộng |
| TLS không xác minh được | Invalid CA, hostname mismatch, expired certificate | Kiểm tra certificate, CA và endpoint; không tắt xác minh TLS |
| Lộ secret trong Git/log/artifact | Secret scanner hoặc audit phát hiện bất thường | Cô lập phạm vi, **thu hồi/rotate ngay**, xử lý bản sao, điều tra truy cập và bổ sung chặn rò rỉ |

Nếu nghi secret đã bị lộ, đây là **rotation ứng cứu**, khác kế hoạch thay đổi định kỳ. Ưu tiên chặn sử dụng trái phép: thu hồi hoặc vô hiệu hóa credential bị lộ theo mức độ khẩn cấp, cấp credential mới qua kênh an toàn, khôi phục consumer và điều tra phạm vi truy cập. Có thể phát sinh gián đoạn ngắn để hạn chế thiệt hại; **không giữ secret đã lộ chỉ để giữ nguyên trạng thái “xanh” của DAG**.

Một runbook hữu dụng cần có người trực, owner hệ thống đích, danh sách consumer, secret ref, cách cấp/thu hồi, hướng dẫn reload/reconnect, đường dẫn audit/metric, điều kiện dừng và xác nhận hoàn tất. Ticket/sự cố chỉ chứa mã tham chiếu và thông tin redacted.

### 6.1. Không để lỗi xác thực thành mất dữ liệu

Với luồng thời gian thực, lỗi xác thực khi ghi sink có thể làm job retry; phải xem cơ chế checkpoint, offset commit và idempotent sink để tránh mất hoặc nhân đôi sự kiện. Với batch, nếu một phần partition đã được ghi rồi job thất bại, lần chạy lại cần cơ chế ghi an toàn (merge/upsert hoặc publish theo phiên bản) và đối soát kết quả.

Lỗi `401/403` hoặc authentication failure thường **không được chữa** bằng retry vô hạn với cùng credential; cần phân biệt credential hết hạn, thiếu quyền và lỗi dịch vụ tạm thời. Backoff có ích cho lỗi tạm thời nhưng không tự khắc phục secret sai.

## 7. Kiểm thử và quan sát trong DataOps

Thiết lập kiểm thử ở nhiều cấp để bảo vệ vòng đời của secret:

| Kiểm thử | Thực hiện | Kỳ vọng |
| --- | --- | --- |
| Không có secret trong Git/build | Secret scanning mã nguồn, lịch sử commit, image và artifact theo phạm vi cho phép | Không chứa credential thật; nếu phát hiện thì rotate, không chỉ xóa dòng mã |
| Truy cập đúng danh tính | Chạy job bằng principal production được cấp | Chỉ đọc được đúng secret ref, đúng môi trường |
| Chặn truy cập sai | Dùng role staging hoặc workload không liên quan | Bị từ chối truy xuất secret prod |
| Kết nối và phân quyền | Smoke test với credential mới và truy vấn/ghi được phép | Thành công đúng phạm vi; thao tác vượt quyền bị chặn |
| Rotation với job batch | Chuyển A sang B trong lúc có lịch chạy | Lần chạy mới dùng B; không phát sinh lỗi/ghi trùng |
| Rotation với stream dài hạn | Đổi credential khi stream chạy, buộc reconnect | Stream tiếp tục theo SLA, checkpoint/replay không mất dữ liệu |
| Token hết hạn | Rút ngắn TTL trong môi trường test, để token expire | Refresh/reconnect có kiểm soát, không log token |
| Secret manager tạm lỗi | Mô phỏng timeout/5xx | Retry và cảnh báo đúng, không dùng fallback không an toàn |
| Thu hồi credential cũ | Disable A sau cửa sổ chuyển | Không còn consumer nào phụ thuộc A |
| Log và audit | Quan sát event log, output job, dashboard | Có actor/ref/version/trạng thái, không có giá trị secret |

Các metric/alert hữu ích:

- **Secret access denied:** số lần từ chối theo workload, môi trường, secret ID (ref không nhạy cảm) và kết quả.
- **Authentication failures:** tỷ lệ lỗi xác thực tới đích theo principal và thời gian triển khai.
- **Secret expiry/lease remaining:** thời gian còn lại trước khi token, password hoặc certificate hết hạn; cảnh báo trước theo SLA.
- **Rotation progress:** tỷ lệ consumer đã dùng version mới, số login bằng version cũ, số job chưa được kiểm chứng.
- **Sức khỏe dữ liệu:** độ mới (*freshness*), task failures, lag/consumer offset, backlog, thời gian chạy, số dòng và lỗi ghi trùng sau chuyển.

Một lần rotation chỉ được coi là hoàn tất khi xác minh **cả bảo mật và tính liên tục dữ liệu**: secret cũ không còn được dùng; quyền mới đúng phạm vi; pipeline hoạt động; báo cáo, partition và stream không thiếu/nhân bản dữ liệu.

## 8. Tình huống thực hành: chuyển credential PostgreSQL dùng chung

Nhóm dữ liệu có 3 consumer cùng dùng **một tài khoản PostgreSQL tĩnh** `etl_shared` và cùng đọc secret `data/prod/postgres/etl_shared`:

| Consumer | Đặc điểm vận hành | Yêu cầu |
| --- | --- | --- |
| Airflow ingestion | Chạy hàng ngày lúc 01:00 | Đọc dữ liệu nguồn, ghi bronze |
| dbt transformation | Chạy mỗi 2 giờ | Đọc bronze, ghi bảng silver/mart |
| Spark Structured Streaming | Chạy liên tục | Ghi một luồng dữ liệu, hỗ trợ khôi phục từ checkpoint |

Nhóm vận hành muốn đổi credential mà không bỏ sót dữ liệu. Giả định database **cho tạo nhiều tài khoản kỹ thuật với quyền tương đương**, secret manager hỗ trợ version và runtime có cách reload credential. Ban đầu cả 3 consumer đã hoạt động ổn định; chưa có bằng chứng credential cũ bị lộ.

**Yêu cầu người học:**

1. Nêu ít nhất ba rủi ro khi chia sẻ `etl_shared` và đề xuất cách tách principal/secret theo workload, bao gồm quyền dữ liệu phù hợp.
2. Lập thứ tự chuyển credential A → B để kiểm thử, triển khai và thu hồi an toàn. Khi nào tuyệt đối chưa nên vô hiệu A?
3. Thiết kế thử nghiệm cho dbt batch và Spark stream: điều gì cần quan sát ở kết nối, checkpoint, replay và dữ liệu đầu ra?
4. Đề xuất tối thiểu bốn chỉ số/điều kiện chấp nhận và phương án khi phát hiện một job lịch sử chỉ chạy hàng tháng vẫn dùng A.
5. Nếu đột ngột phát hiện credential A đã bị lộ trên repository công khai, trình tự phản ứng phải thay đổi như thế nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Chia sẻ tài khoản tạo blast radius lớn, khó audit theo workload, tăng nguy cơ cấp quyền dư và khiến rotation phụ thuộc nhiều lịch chạy. Có thể tách `airflow_ingest` (quyền đọc nguồn/ghi bronze), `dbt_transform` (quyền tối thiểu cho model cần xây), `spark_stream` (quyền ghi sink cần thiết) với secret/identity và lịch rotation độc lập.
- Kiểm kê job, cấp B với quyền phù hợp, thử kết nối theo danh tính thực, chuyển ref/version từng consumer, reload pool, smoke test và quan sát. Chỉ thu hồi A khi đã kiểm tra không còn consumer cũ (kể cả job hiếm khi chạy), hoặc đã có kế hoạch kiểm soát việc job cũ không thể chạy.
- Với dbt, đối chiếu build, data tests, kết quả model và idempotency. Với Spark, thử reconnect khi rotation, checkpoint, offset commit, lag, retry và số lượng bản ghi đầu ra để phát hiện mất/nhân đôi.
- Ví dụ điều kiện: tất cả job trọng yếu chạy thành công bằng B, không còn login A sau cửa sổ quan sát, `authentication_failure` không tăng, freshness/lag trong SLA, dữ liệu được đối soát. Job chạy hàng tháng cần cập nhật cấu hình và có kiểm thử chủ động; không thể chỉ chờ lịch chạy rồi mới biết lỗi.
- Khi A bị lộ, ưu tiên thu hồi nhanh, cấp credential mới độc lập, hạn chế quyền/đường mạng cần thiết, điều tra audit và kiểm tra truy cập bất thường. Kế hoạch quay về A không còn chấp nhận được; có thể chấp nhận gián đoạn kiểm soát để chặn lạm dụng.

</details>

## 9. Checklist khi đưa quản lý secret vào production

- [ ] Tất cả connection có owner, principal, secret ref, môi trường và danh sách consumer.
- [ ] Không có password/token/private key trong Git, DAG, notebook, image, XCom, log hoặc ticket.
- [ ] Identity và quyền đọc secret được tách theo workload, tối thiểu hóa cả quyền lên dữ liệu đích.
- [ ] Secret được lưu/phiên bản hóa trong kho phù hợp, truyền qua kênh bảo vệ, có audit và chính sách retention.
- [ ] Pipeline có cơ chế lấy credential lúc chạy, refresh/reconnect và xử lý khi secret service tạm lỗi.
- [ ] TLS được bật và xác minh đúng server; có quy trình rotation cho chứng chỉ/CA nếu sử dụng.
- [ ] Rotation có kế hoạch chuyển tiếp, tiêu chí kiểm thử, cảnh báo và bước thu hồi phiên bản cũ.
- [ ] Job batch, streaming, backfill và consumer ít chạy đều được kiểm chứng.
- [ ] Khi phát hiện lộ lọt, có khả năng thu hồi nhanh, cấp lại và điều tra mà không lưu giá trị secret vào hệ thống ticket.
- [ ] Sau rotation có bằng chứng cả **quyền truy cập an toàn** và **chất lượng/dòng chảy dữ liệu tiếp tục đúng**.

**Ghi nhớ:** quản lý secret là một phần của vận hành pipeline dữ liệu, không chỉ là nơi cất mật khẩu. Hệ thống chỉ an toàn khi đúng danh tính được cấp đúng quyền, credential có vòng đời và khả năng thu hồi rõ ràng, còn batch/streaming duy trì tính đúng đắn khi xác thực thay đổi.
