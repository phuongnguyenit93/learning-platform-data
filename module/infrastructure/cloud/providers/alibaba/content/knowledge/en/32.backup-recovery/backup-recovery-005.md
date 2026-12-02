# Sao lưu database nhất quán với nghiệp vụ trên Alibaba Cloud

## 1. Vì sao database khôi phục được chưa chắc nghiệp vụ khôi phục đúng?

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, sự kiện, bảo mật và giám sát. Khi thiết kế **sao lưu và khôi phục**, mục tiêu cuối cùng không chỉ là tạo được tệp backup. Hệ thống phải khôi phục về một trạng thái mà **dữ liệu, quy tắc nghiệp vụ và các tác dụng phụ bên ngoài** vẫn có thể được kiểm tra và xử lý tiếp.

Xét ứng dụng thương mại điện tử:

1. Khách hàng đặt một đơn trị giá 500.000 VND.
2. Database ghi đơn hàng và trừ tồn kho.
3. Hệ thống thanh toán xác nhận đã thu tiền.
4. Ứng dụng phát sự kiện để gửi email và giao hàng.
5. Tệp hóa đơn nằm trên **Object Storage Service (OSS)**, còn dữ liệu đơn hàng nằm trong **ApsaraDB RDS**.

Nếu chỉ khôi phục database về thời điểm trước bước 3 nhưng hệ thống thanh toán bên ngoài đã thu tiền, ứng dụng có thể hiển thị đơn hàng chưa thanh toán và thử thu tiền lần nữa. Ngược lại, nếu khôi phục database mà thiếu sự kiện giao hàng đã phát, đơn có thể được gửi hai lần hoặc không được gửi lần nào.

Đó là lý do **sao lưu database nhất quán với nghiệp vụ (business-consistent backup and recovery)** phải liên kết bốn yếu tố:

- **Nhất quán dữ liệu:** dữ liệu được sao lưu/khôi phục không vi phạm ranh giới giao dịch của database.
- **Nhất quán nghiệp vụ:** bất biến về đơn hàng, thanh toán, tồn kho và sổ cái vẫn đúng hoặc có quy trình đối soát/bù trừ.
- **Điểm khôi phục có thể xác định:** biết snapshot, bản ghi transaction log và sự kiện bên ngoài tương ứng với mốc nào.
- **Khả năng vận hành lại:** ứng dụng, worker, event consumer, thông tin cấu hình, quyền và kết nối ngoài database được khôi phục an toàn.

Mục tiêu của bài học:

1. Phân biệt backup crash-consistent, transaction-consistent, application-consistent và business-consistent.
2. Xác định **RPO/RTO** theo mức độ quan trọng và quy định dữ liệu.
3. Thiết kế backup cho **RDS MySQL/PostgreSQL** với snapshot/physical backup, logical backup và point-in-time recovery (PITR) tùy khả năng dịch vụ.
4. Đồng bộ tính đúng đắn giữa database và hệ thống thanh toán, message queue, OSS và các dịch vụ phụ trợ.
5. Lập runbook phục hồi, đối soát bất biến nghiệp vụ, bảo vệ backup và diễn tập định kỳ.

## 2. Các mức độ nhất quán cần phân biệt

### 2.1. Crash-consistent

**Crash-consistent** mô tả trạng thái tương tự khi máy hoặc storage đột ngột mất điện tại một thời điểm. Database có cơ chế write-ahead log/redo log và recovery phù hợp có thể tự phục hồi trạng thái nội bộ sau khi bật lại, nhưng điều đó không chứng minh mọi thao tác nghiệp vụ đã hoàn thành.

Ví dụ một snapshot disk được chụp khi database đang ghi: sau restore, database có thể cần replay/rollback transaction log. Nếu snapshot không nhất quán giữa các volume hoặc không bảo đảm cách lưu log/data, kết quả còn có thể không phục hồi được. Không coi mọi snapshot storage là bản sao database an toàn nếu chưa kiểm tra tính tương thích và cơ chế consistency của sản phẩm.

### 2.2. Transaction-consistent

**Transaction-consistent** bảo đảm dữ liệu được nhìn thấy theo ranh giới giao dịch của database: transaction đã commit được phản ánh nhất quán, còn transaction chưa commit không xuất hiện như một phần kết quả hoàn tất. Với engine hỗ trợ MVCC như InnoDB, một logical dump có thể đọc từ snapshot nhất quán để không thấy nửa transaction.

Điều kiện này vẫn chỉ áp dụng trong **phạm vi engine và transaction** được bảo đảm. Một lần dump bảng InnoDB và một lần export dữ liệu khác vào thời điểm lệch nhau chưa chắc tạo thành bản sao nhất quán toàn hệ thống.

### 2.3. Application-consistent

**Application-consistent** xét cả ứng dụng khi thực hiện backup: tạm dừng/điều phối ghi, flush bộ đệm, đưa job về checkpoint và đảm bảo database/log/file có quan hệ xác định. Kỹ thuật cụ thể phụ thuộc database, kiến trúc và công cụ backup.

Không phải lúc nào cũng cần dừng toàn bộ ứng dụng. Cơ chế snapshot transaction và change log phù hợp có thể cho phép backup trực tuyến mà vẫn nhất quán; ngược lại, tạm dừng ghi không đủ nếu các worker bên ngoài vẫn tiếp tục tạo tác dụng phụ.

### 2.4. Business-consistent

**Business-consistent** bao hàm trạng thái logic mà nghiệp vụ chấp nhận và có khả năng **đối soát/khôi phục** khi nhiều hệ thống không thể snapshot nguyên tử.

Ví dụ:

- Đơn đã **PAID** phải gắn với giao dịch thanh toán được xác thực hoặc một khoản phải đối soát.
- Số lượng tồn kho không được âm do thao tác đặt hàng hoặc hoàn hàng.
- Một giao dịch thanh toán chỉ được ghi sổ một lần nhờ khóa định danh/idempotency.
- Sự kiện tạo shipment đã được ghi nhận thì consumer phải có khả năng xử lý lặp an toàn.
- Hóa đơn trên OSS phải gắn với phiên bản/tên object hợp lệ, hoặc có thể được tạo lại từ dữ liệu nguồn.

Business consistency không có nghĩa mọi hệ thống được snapshot tại cùng một mili giây. Với **RDS + OSS + payment gateway + message queue**, một giao dịch ACID duy nhất thường không bao trùm được tất cả. Phương án thực tế là **chọn mốc phục hồi, giữ lịch sử bên ngoài và thiết kế cơ chế reconciliation, idempotency, outbox hoặc bù trừ**.

| Mức độ | Cần bảo đảm | Ví dụ |
| --- | --- | --- |
| Crash-consistent | Filesystem/storage có trạng thái phục hồi như sau sự cố nguồn | Snapshot volume đang chạy |
| Transaction-consistent | Không nhìn thấy dữ liệu nửa commit trong phạm vi database | InnoDB consistent snapshot |
| Application-consistent | Database, log và các thành phần ứng dụng được điều phối | Tạm dừng worker + chụp/checkpoint |
| Business-consistent | Các bất biến và tác dụng phụ liên hệ được hoặc đối soát được | Đơn hàng, tiền, kho, shipping |

**Điểm mấu chốt:** các mức độ không thể tự suy ra từ tên sản phẩm backup. Cần chứng minh bằng mô hình giao dịch, cấu hình và thử nghiệm restore.

## 3. RPO, RTO và những điều kiện quyết định chiến lược

### 3.1. Recovery Point Objective (RPO)

**RPO** là lượng dữ liệu tối đa mà tổ chức chấp nhận mất, thường đo theo thời gian kể từ điểm dữ liệu có thể khôi phục đến lúc xảy ra sự cố.

Ví dụ yêu cầu **RPO ≤ 5 phút** nghĩa là phương án backup/log/recovery phải có khả năng đưa hệ thống về một điểm mà dữ liệu bị mất không vượt khoảng thời gian quy định trong kịch bản đã đánh giá. Snapshot mỗi ngày một lần **không tự đạt** RPO 5 phút. Cần cơ chế log/PITR, replication hoặc chiến lược khác và đo hiệu quả thực tế.

### 3.2. Recovery Time Objective (RTO)

**RTO** là khoảng thời gian tối đa cho phép khôi phục dịch vụ đến mức hoạt động chấp nhận được sau sự cố. Nó gồm nhiều bước:

~~~text
RTO thực tế =
  thời gian phát hiện và quyết định
  + thời gian cấp phát tài nguyên đích
  + thời gian restore/replay dữ liệu
  + thời gian kiểm tra nhất quán và đối soát
  + thời gian chuyển ứng dụng/traffic
  + thời gian xác nhận SLO
~~~

Một bản sao database hoàn thành khôi phục sau 30 phút nhưng mất thêm 90 phút để đối soát thanh toán thì **RTO nghiệp vụ** không phải 30 phút.

### 3.3. Ma trận mục tiêu minh họa

| Nhóm dữ liệu | Mục tiêu RPO giả định | Mục tiêu RTO giả định | Gợi ý chiến lược |
| --- | --- | --- | --- |
| Thanh toán và sổ cái | 1–5 phút | 1 giờ | PITR/log liên tục, reconciliation với payment provider |
| Đơn hàng/tồn kho | 5 phút | 2 giờ | Backup có PITR, transaction + outbox |
| Dữ liệu danh mục ít thay đổi | 24 giờ | 8 giờ | Full backup định kỳ, có thể tái nhập dữ liệu |
| Hóa đơn/tài liệu OSS | Theo quy định lưu giữ | Theo quy trình nghiệp vụ | Versioning/backup/replication và mapping DB |
| Cache Redis có thể tái tạo | Theo khả năng rebuild | 30 phút | Khôi phục cache từ database nguồn, kiểm soát tải warming |

Các con số **chỉ là yêu cầu ví dụ**, không phải mức mặc định hoặc cam kết SLA của Alibaba Cloud. Phải chọn theo tổn thất nghiệp vụ, chi phí và kết quả diễn tập.

### 3.4. Ranh giới sự cố cần bảo vệ

Xác định các kịch bản:

1. Xóa nhầm một bảng, hàng dữ liệu hoặc object.
2. Schema migration sai gây thay đổi dữ liệu không tương thích.
3. Lỗi ứng dụng ghi sai số tiền/tồn kho trong nhiều giờ.
4. RDS instance, một zone hoặc một region gặp sự cố.
5. Credential bị lộ và kẻ tấn công xóa/chỉnh sửa dữ liệu.
6. Hệ thống thanh toán/queue bị ngắt kết nối trong khi database vẫn hoạt động.
7. KMS key hoặc quyền truy cập backup bị mất, khiến bản backup không đọc được.

**Replication không thay thế backup**: xóa nhầm hoặc ghi sai có thể lan sang replica. **Backup không thay thế High Availability**: khôi phục từ bản sao thường cần thời gian, có thể không đáp ứng RTO rất thấp.

## 4. Xác định ranh giới transaction trong ứng dụng

### 4.1. Một transaction ACID cho dữ liệu cùng database

Với đơn hàng và tồn kho cùng RDS MySQL/InnoDB, nên ghi các thay đổi có liên quan trong **một transaction**:

~~~sql
-- Ví dụ: các bảng orders, inventory, order_events
-- đã tồn tại và sử dụng engine transactional như InnoDB.
START TRANSACTION;

-- Giảm tồn kho có điều kiện, ngăn oversell trong ví dụ tối giản.
UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE sku = 'SKU-001'
  AND available_quantity >= 1;

-- Ứng dụng phải kiểm tra đúng 1 row affected.
-- Nếu 0 rows: ROLLBACK và trả lỗi hết hàng.

INSERT INTO orders (order_id, sku, quantity, amount, status)
VALUES ('ORDER-1001', 'SKU-001', 1, 500000, 'PENDING_PAYMENT');

INSERT INTO order_events (event_id, aggregate_id, event_type, payload, status)
VALUES (
  'EVENT-1001',
  'ORDER-1001',
  'ORDER_CREATED',
  '{"orderId":"ORDER-1001"}',
  'PENDING'
);

COMMIT;
~~~

**Giả định:** primary key, unique constraints và schema được chuẩn bị thích hợp; ứng dụng kiểm tra lỗi SQL và số hàng bị cập nhật, rollback khi cần. Ví dụ không tự chạy được nếu thiếu bảng. Mục tiêu là chứng minh: **đơn hàng + trừ kho + outbox** cùng commit hoặc cùng rollback, tránh có đơn hàng nhưng thiếu bản ghi sự kiện nội bộ.

Không gọi hệ thống thanh toán bên ngoài trong một transaction dài rồi cho rằng hành động thu tiền sẽ rollback cùng database. Một API call bên ngoài thường **không tham gia** transaction ACID của MySQL.

### 4.2. Transactional outbox

Khi cần gửi sự kiện tới message queue, ghi **outbox event** cùng transaction với thay đổi nghiệp vụ. Một worker riêng đọc bản ghi chưa gửi và publish tới queue, sau đó đánh dấu trạng thái/tiến độ. Nếu worker bị ngắt giữa gửi và đánh dấu, sự kiện có thể được phát lại; consumer phải xử lý **idempotent**.

~~~mermaid
sequenceDiagram
    participant Client as API Client
    participant App as Orders Service
    participant DB as RDS MySQL
    participant Worker as Outbox Worker
    participant MQ as Message Service
    participant Consumer as Shipping Consumer

    Client->>App: POST /orders
    App->>DB: BEGIN
    App->>DB: UPDATE inventory, INSERT order
    App->>DB: INSERT outbox event
    App->>DB: COMMIT
    App-->>Client: Order accepted
    Worker->>DB: Read pending outbox
    Worker->>MQ: Publish event with event_id
    MQ->>Consumer: Deliver event
    Consumer->>Consumer: Deduplicate event_id
    Consumer-->>MQ: Acknowledge
    Worker->>DB: Mark published/checkpoint
~~~

Một bản backup database nhất quán sẽ chứa **trạng thái đơn hàng và outbox tại cùng mốc transaction**. Tuy nhiên, vì MQ nằm ngoài database, vẫn cần reconciliation:

- Outbox **PENDING** sau restore có thể đã được publish trước sự cố: publish lại phải an toàn.
- Outbox **PUBLISHED** có thể tương ứng consumer chưa xử lý hoặc đã xử lý: consumer sử dụng khóa idempotency.
- Nếu consumer đã gọi API giao hàng, cần kiểm tra trạng thái với nhà vận chuyển thay vì tự phát lại tác dụng phụ không kiểm soát.

### 4.3. Payment và bút toán không bị tạo trùng

Giả sử payment provider gửi webhook **payment_succeeded**. Ứng dụng phải xác thực chữ ký, kiểm tra trạng thái và có unique constraint trên **provider_transaction_id** hoặc idempotency key đáng tin trước khi ghi ledger.

Trong một transaction nội bộ, có thể cập nhật trạng thái đơn hàng, thêm bản ghi ledger và outbox. Nếu webhook đến lại, thao tác phải trả kết quả đã xử lý mà không cộng tiền/lặp xuất kho lần hai.

Sau restore về một mốc trước webhook, provider bên ngoài vẫn có giao dịch đã thành công. **Không gọi charge lại chỉ vì database đang hiển thị PENDING**. Thay vào đó, chạy một tác vụ reconciliation đọc lịch sử provider/settlement có kiểm soát, phát hiện thiếu ledger và cập nhật theo quy tắc kế toán được phê duyệt.

### 4.4. Những bất biến cần được ghi thành yêu cầu

| Bất biến | Ràng buộc/kiểm soát | Kiểm tra sau restore |
| --- | --- | --- |
| Số tiền không bị ghi hai lần | Unique provider transaction ID + idempotency | Không trùng giao dịch trong ledger |
| Một đơn không có hai shipment cùng loại | Unique business key phía hệ thống shipping | Đối soát các sự kiện giao hàng đã gửi |
| Tồn kho không âm | Transaction có điều kiện + ràng buộc dữ liệu | Tìm SKU có số lượng âm |
| Tổng số tiền thanh toán đúng | Ledger rõ trạng thái + reconciliation | So ledger nội bộ với provider |
| Đơn hàng có quan hệ dữ liệu đầy đủ | Foreign key/validation phù hợp | Kiểm tra orphan records |
| Mỗi hóa đơn tra cứu được | Metadata OSS object + DB reference | Đối chiếu object tồn tại và đúng version |

Không phải mọi bất biến đều kiểm tra được bằng SQL; đặc biệt số tiền thực thu, email đã gửi và shipment đã đặt phải đối chiếu với **nguồn sự thật bên ngoài**.

## 5. Lựa chọn phương pháp sao lưu cho database

### 5.1. Physical backup và snapshot

**Physical backup** và snapshot phù hợp cho việc khôi phục toàn instance/database với dữ liệu lớn, nhưng phải được tạo qua cơ chế **có hiểu biết về database engine** hoặc cơ chế snapshot đảm bảo tính nhất quán tương ứng. Không tự chụp riêng từng disk của một database đang ghi mà bỏ qua redo/binlog hoặc ranh giới đồng bộ.

Ưu điểm thường gặp:

- Khôi phục nhiều dữ liệu nhanh hơn so với import logic trong một số trường hợp.
- Thường được hệ thống RDS quản lý theo chính sách backup của sản phẩm.
- Có thể kết hợp transaction log để đạt điểm khôi phục chi tiết hơn nếu dịch vụ hỗ trợ.

Giới hạn:

- Khả năng khôi phục từng bảng hoặc một schema phụ thuộc dịch vụ/engine và tính năng.
- Snapshot đúng ở cấp storage/database chưa bảo đảm business consistency với payment gateway hay OSS.
- Thời gian restore, tính sẵn sàng vùng đích và chi phí phụ thuộc dung lượng, loại instance và chính sách retention.

### 5.2. Logical backup

**Logical backup** xuất schema/data dưới dạng SQL hoặc format logic. Phù hợp cho migration, khôi phục chọn lọc và kiểm tra cấu trúc dữ liệu ở mức logic, nhưng có thể chậm với database rất lớn và thường cần xử lý riêng một số đối tượng như user, privilege, routine, trigger, event hoặc extension.

Với MySQL/InnoDB, **mysqldump --single-transaction** có thể tạo consistent snapshot cho các bảng transactional trong một transaction đọc. Nó **không đảm bảo nhất quán** cho bảng non-transactional và có thể bị ảnh hưởng nếu DDL chạy song song; cần kiểm soát DDL trong lúc backup.

Ví dụ môi trường MySQL phù hợp, credential được cung cấp bằng **login path hoặc cơ chế bảo mật được phê duyệt**:

~~~bash
# Tên host, user và database chỉ là placeholder.
# Không nhúng password vào tham số CLI hoặc file công khai.
mysqldump \
  --host="<rds-mysql-private-endpoint>" \
  --user="<backup-read-user>" \
  --single-transaction \
  --quick \
  --routines \
  --triggers \
  --events \
  --set-gtid-purged=OFF \
  shopdb > shopdb-consistent.sql
~~~

Lưu ý:

1. Lệnh chỉ minh họa: quyền backup, phiên bản server/client, đặc điểm GTID, routine, events và cách lấy credential phải được điều chỉnh theo môi trường.
2. Cần kiểm soát **schema changes (DDL)** trong suốt quá trình dump để tránh kết quả không nhất quán.
3. Tệp dump chứa dữ liệu có thể rất nhạy cảm: mã hóa, đặt quyền, tránh ghi trực tiếp vào nơi công khai.
4. Export này cho một **logical point-in-time snapshot** của các bảng hỗ trợ; nó không tự động cung cấp khả năng PITR tới mọi giây sau đó.
5. Với database lớn, kiểm tra impact I/O, network, thời gian dump và khả năng phục hồi bằng restore test.

Với PostgreSQL, **pg_dump** tạo snapshot nhất quán theo ngữ nghĩa database cho các đối tượng được export nhưng không thay thế backup/WAL archiving để PITR toàn cụm. Khi cần PITR, phải thiết kế physical backup và WAL theo cách môi trường được quản lý hỗ trợ.

### 5.3. Backup transaction log và PITR

**Point-in-time recovery (PITR)** khôi phục database về thời điểm mong muốn bằng cách sử dụng bản sao nền và thông tin thay đổi phù hợp, ví dụ **binlog** của MySQL hoặc **WAL** của PostgreSQL. Trên RDS managed, tính năng và phạm vi PITR phụ thuộc engine, edition, backup policy, log retention và khả năng dịch vụ tại region.

~~~mermaid
flowchart LR
    F["Full/physical backup\n01:00"] --> L["Transaction logs\n01:00–09:56"]
    L --> P["Chọn điểm khôi phục\n09:55:30"]
    P --> R["Restore vào database mới"]
    R --> V["Đối soát và kiểm thử"]
    V --> C["Chuyển ứng dụng"]
~~~

Ví dụ giả định sự cố xóa nhầm bảng diễn ra lúc **09:56**. Backup nền lúc **01:00**, log còn đủ và có thể replay đến **09:55:30**. Việc khôi phục trước thao tác xóa có thể cứu dữ liệu, nhưng đồng thời **những transaction hợp lệ sau 09:55:30 không còn trong bản restored** nếu không được tái dựng/đối soát. Vì vậy phải so sánh với hệ thống thanh toán, queue và những dữ liệu phát sinh sau mốc khôi phục.

Không giả định PITR luôn có độ phân giải một giây, không mất dữ liệu hoặc phục hồi toàn hệ thống tức thì; cần kiểm tra cửa sổ restore khả dụng và đo RPO/RTO thật.

### 5.4. So sánh phương án

| Phương pháp | Tính nhất quán | Trường hợp phù hợp | Giới hạn |
| --- | --- | --- | --- |
| Snapshot/storage crash-consistent | Cần recovery của engine và dữ liệu đồng bộ giữa volume | Backup hạ tầng nếu hỗ trợ đúng | Có thể không đủ an toàn cho DB đang ghi |
| Managed RDS full/physical backup | Theo ngữ nghĩa backup của dịch vụ | Restore instance/database | Khả năng chọn lọc phụ thuộc engine và gói |
| Logical dump transaction snapshot | Nhất quán transaction cho đối tượng/engine hỗ trợ | Migration, kiểm tra cấu trúc, restore chọn lọc | DDL/nontransactional tables, hiệu năng, không tự PITR |
| Base backup + log/PITR | Có thể phục hồi tới điểm nằm trong retention hợp lệ | Xóa nhầm, lỗi ứng dụng được phát hiện muộn | Cần log đầy đủ và thử nghiệm restore |
| Cross-region/cross-account backup | Khả năng phục hồi khi phạm vi sự cố lớn | Kế hoạch DR chống mất region/account | Chi phí, quyền, quy định dữ liệu và tính năng hỗ trợ |

## 6. Những dịch vụ Alibaba Cloud liên quan

### 6.1. ApsaraDB RDS

**ApsaraDB RDS** cung cấp các cơ chế backup/restore được quản lý tùy engine và edition. Khi thiết lập:

1. Xác định **engine/version, instance type, region và edition**.
2. Mở mục **backup/recovery** của RDS, đọc chính sách backup hiện tại.
3. Kiểm tra full backup, thời gian backup, retention, log backup, khả năng PITR, vùng/instance đích được hỗ trợ.
4. Tính toán dung lượng backup và ảnh hưởng tới chi phí, hiệu năng.
5. Kiểm tra quyền RAM và khả năng tạo **instance khôi phục riêng** để diễn tập.
6. Bật giám sát/cảnh báo trạng thái backup theo tính năng và quyền truy cập sẵn có.

Không mặc định backup tự động có nghĩa là đã đủ thời hạn lưu trữ, có PITR hoặc có bản sao tại region khác. Khi đổi edition hoặc engine, cần kiểm tra lại các điều kiện này.

### 6.2. Database Backup (DBS), Cloud Backup và OSS

Alibaba Cloud cung cấp các sản phẩm sao lưu khác nhau, trong đó có **Database Backup (DBS)** và **Cloud Backup**, với khả năng sao lưu các nguồn dữ liệu được hỗ trợ. Chúng có thể bổ sung chiến lược RDS backup cho trường hợp cần chính sách tập trung, nguồn tự quản hoặc dạng lưu trữ riêng. Tuy nhiên:

- Không phải mọi DB engine, loại instance hay bản backup đều có hỗ trợ nhất quán và PITR giống nhau.
- **OSS bucket lưu bản sao** chỉ là nơi giữ dữ liệu; OSS không tự biết transaction của MySQL.
- Object versioning và replication có ích nhưng không thay thế hoàn toàn **backup độc lập** và thử nghiệm phục hồi.
- Nếu dùng OSS chứa database dump, phải thiết kế encryption, access control, retention và kiểm tra khả năng restore.
- Nếu cần tuân thủ hoặc chống ransomware, kiểm tra những cơ chế bất biến/WORM được dịch vụ và tài khoản hỗ trợ.

### 6.3. Các thành phần khác không được quên

| Thành phần | Dữ liệu/trạng thái cần khôi phục | Công cụ/chiến lược khái quát |
| --- | --- | --- |
| ECS / ACK application | Cấu hình, image, network, deployment, secrets reference | IaC/GitOps, registry, KMS/secret management, backup nơi có trạng thái |
| OSS hóa đơn | Object, version, metadata, quyền truy cập | OSS backup/versioning, inventory, object reconciliation |
| Message queue | Sự kiện còn chờ, offset, deduplication state | Retention/replay theo dịch vụ; outbox và idempotent consumer |
| Payment provider | Giao dịch thực tế đã ghi nhận | API reconciliation, settlement report, idempotency |
| RDS | Data/schema, user/privileges, logs, backup | Managed backup + PITR khi được hỗ trợ; restore test |
| RAM/KMS | Quyền truy cập, khóa mã hóa | Khôi phục quyền/khóa theo quy trình an toàn |
| DNS/ALB | Routing/health check để chuyển sang hệ phục hồi | IaC, runbook, thử chuyển traffic |

**Đừng đưa private key hoặc mật khẩu database dạng rõ vào backup manifest hay repository**. Dữ liệu sao lưu mã hóa sẽ không sử dụng được nếu tổ chức không có phương án quản lý/khôi phục khóa KMS hợp lệ.

## 7. Thiết kế một điểm backup nhất quán với nghiệp vụ

### 7.1. Xác định boundary và nguồn sự thật

Trước khi chọn nút “Backup”, vẽ bản đồ dữ liệu:

~~~mermaid
flowchart TD
    A["Orders API trên ECS/ACK"] --> DB["RDS: orders,\ninventory, ledger, outbox"]
    A --> PG["Payment Provider"]
    DB --> W["Outbox Publisher"]
    W --> MQ["Message Queue"]
    MQ --> SH["Shipping Consumer"]
    A --> OSS["OSS: invoices/files"]
    DB -. "object key/version" .-> OSS
    PG -. "payment IDs / settlement" .-> DB
~~~

Ghi rõ **nguồn sự thật** cho từng thông tin:

- Database RDS là nguồn chính cho đơn, tồn kho và ledger nội bộ.
- Payment provider là nguồn đối soát tiền thực thu/hoàn ở hệ thống thanh toán bên ngoài.
- Hệ thống shipping là nguồn đối soát vận đơn/giao hàng đã tạo.
- OSS giữ nội dung file, còn database giữ khóa object/version và quan hệ với đơn.
- Queue chỉ vận chuyển tác vụ; không được là nguồn duy nhất cho một giao dịch có tính tài chính nếu retention/replay không bảo đảm.

### 7.2. Điểm khôi phục an toàn cần gì?

Một recovery point tốt có ít nhất:

1. **Backup ID / snapshot ID** và engine/version.
2. **Timestamp** theo giờ chuẩn với timezone rõ ràng, không trộn local time và UTC.
3. **Log position/transaction sequence** khi công cụ hỗ trợ, đủ để xác định mốc khôi phục.
4. **Application version/schema migration version** tương thích với dữ liệu.
5. **High-water mark** của outbox/consumer hoặc checkpoint có thể tái dựng.
6. **Object manifest** cho file không nằm trong DB transaction, kèm object key/version/checksum khi phù hợp.
7. **Danh sách dependency**: payment transaction range, queue retention, KMS key, IAM policy.
8. **Kết quả kiểm tra backup**: job status, checksum/độ tin cậy, người chịu trách nhiệm.

Một manifest ví dụ về metadata vận hành (không phải API chính thức của Alibaba Cloud):

~~~yaml
recovery_set_id: "shop-orders-2026-11-29T02:00Z"
database:
  engine: "MySQL"
  backup_id: "<managed-backup-id>"
  recovery_point_utc: "2026-11-29T02:00:00Z"
  transaction_log_marker: "<provider-supported-marker>"
application:
  release_digest: "sha256:<oci-image-digest>"
  schema_migration: "<migration-version>"
outbox:
  checkpoint: "<last-verified-event-id>"
objects:
  manifest_uri: "oss://<private-backup-bucket>/manifests/<id>.json"
external_reconciliation:
  payment_reference_window: "<time-window>"
  shipping_reference_window: "<time-window>"
verification:
  restore_test: "pending"
~~~

Những trường trong ngoặc là **placeholder**. Không bịa log position hoặc checkpoint; nếu sản phẩm không cung cấp một marker nào đó, dùng phương thức theo dõi khác và ghi rõ giới hạn. Tệp manifest cần phân quyền, ký/xác thực toàn vẹn và gắn với một backup set cụ thể; việc một người tự nhập giá trị không làm chúng đáng tin.

### 7.3. Có nên tạm dừng ghi khi backup?

Tùy mục tiêu RPO/RTO và khả năng engine:

| Cách | Khi dùng | Rủi ro/đánh đổi |
| --- | --- | --- |
| Online consistent snapshot | Database hỗ trợ transaction-consistent backup | Cần kiểm tra log, DDL, các hệ thống ngoài DB |
| Quiesce/maintenance window | Cần lấy checkpoint nhiều thành phần trong lúc traffic thấp | Gián đoạn ghi, cần kiểm soát worker và request đang chạy |
| Outbox + reconciliation | Nhiều dịch vụ độc lập không có distributed transaction | Cần idempotency, reprocessing và đối soát |
| Coordinated cut/checkpoint | Cần mốc đồng bộ rõ giữa DB, MQ và object store | Điều phối phức tạp, có thể tăng RTO/chi phí |

Một phương án khả thi cho hệ thống đơn hàng là **online RDS backup + log retention + outbox + object manifest + reconciliation**. Không cần dừng mọi request mỗi ngày nếu thiết kế xử lý được sự lệch mốc, nhưng vẫn phải kiểm thử việc phục hồi sau sự cố thật.

### 7.4. Phân biệt backup job hoàn thành và recovery set sẵn sàng

Backup job báo thành công chỉ xác nhận một phần pipeline. Một recovery set chỉ nên được đánh dấu **ready** khi:

- Backup được xác nhận tồn tại, đúng engine/instance và nằm trong retention.
- Log cần cho PITR còn đủ theo chính sách và độ trễ chuyển log được đo.
- Có đủ metadata schema/release tương thích.
- Các dữ liệu ngoài DB có manifest/khả năng reconciliation.
- Quyền truy cập, khóa mã hóa và nguồn lực restore đã được kiểm tra.
- Tối thiểu có kiểm tra tính hợp lệ của backup; diễn tập restore theo lịch vẫn là bắt buộc.

## 8. Runbook khôi phục database nhất quán với nghiệp vụ

### 8.1. Pha 0 — Chuẩn bị trước sự cố

Chủ động chuẩn bị:

- RPO/RTO và thứ tự ưu tiên cho từng ứng dụng.
- Danh sách owners: SRE, DBA, security, đội payment, business operations.
- Runbook restore theo engine, region, loại backup và nơi đặt khóa KMS.
- Cách tạo RDS instance tạm để restore mà không ghi đè production.
- Quyền RAM cho tài khoản DR, ngân sách và quota/capacity dự phòng.
- Quy tắc kích hoạt chế độ read-only/maintenance để tránh dữ liệu mới đổ vào hệ thống đang bị lỗi.
- Danh sách báo cáo đối soát và kịch bản kiểm thử nghiệp vụ.

### 8.2. Pha 1 — Khoanh vùng và chọn điểm khôi phục

Khi phát hiện dữ liệu sai hoặc bị xóa:

1. **Dừng nguồn gây thay đổi sai**: rollback release, khóa quyền gây lỗi, tạm dừng job hoặc đưa API chịu ảnh hưởng vào maintenance theo phê duyệt.
2. Bảo tồn **log, audit, binlog/WAL, sự kiện và dữ liệu provider** cho điều tra; không xóa bằng chứng.
3. Xác định thời điểm bắt đầu lỗi bằng timeline đã đồng bộ UTC.
4. Chọn recovery point trước lỗi và kiểm tra nó thuộc cửa sổ PITR khả dụng.
5. Ước lượng lượng giao dịch hợp lệ phát sinh **sau recovery point**, chuẩn bị kế hoạch tái dựng/đối soát.
6. Thông báo ảnh hưởng và xác nhận chủ thể ra quyết định trước khi thay dữ liệu production.

**Ví dụ:** lỗi cập nhật giá xảy ra lúc **09:56:10**, người dùng vẫn tạo đơn hợp lệ lúc **09:56:30–10:05**. Nếu restore về **09:56:00**, mọi thay đổi sau mốc này cần được xem xét, không được coi là dữ liệu “chưa từng tồn tại”.

### 8.3. Pha 2 — Khôi phục trong môi trường cô lập

Quy trình khái quát cho RDS:

1. Chọn backup/PITR từ RDS Console/API theo khả năng engine và gói đang dùng.
2. Ưu tiên **restore tới instance mới** hoặc môi trường cô lập để bảo toàn nguồn sự cố và tránh ghi đè vô thức.
3. Xác minh VPC/vSwitch, security group, allowlist, TLS, RAM, KMS và quota.
4. Không cho ứng dụng đang chạy tự động kết nối và **thực thi side effect** với dữ liệu khôi phục chưa kiểm tra.
5. Kiểm tra engine/version, schema migrations, users/privileges, charset/timezone và các tùy chọn bảo mật cần thiết.
6. Ghi lại thời gian restore thực tế, recovery point thực tế và các lỗi gặp phải.

Không mặc định cơ chế PITR khôi phục được cùng một cách trên mọi engine/edition; màn hình và thao tác chính xác phải bám theo hướng dẫn dịch vụ đang dùng.

### 8.4. Pha 3 — Kiểm tra tính toàn vẹn và bất biến

Trước khi cấp traffic, chạy các kiểm tra:

**Kiểm tra cấu trúc:**

- Schema, index, constraint, stored procedure, trigger, event/extension cần thiết có đủ không?
- Migration version và application version có tương thích?
- Row count, các tổng số kiểm chứng, bảng quan trọng và thời gian dữ liệu gần nhất có nằm trong phạm vi mong đợi?
- Tài khoản/permission/secret reference cần thiết đã được khôi phục đúng mà không cấp quyền quá rộng?

**Kiểm tra nghiệp vụ:**

- Không có đơn hàng thiếu bản ghi chi tiết hoặc tham chiếu khách hàng cần thiết.
- Không có dòng ledger trùng provider transaction ID.
- Tổng thu, hoàn, số dư nội bộ đối khớp với báo cáo provider.
- Không có tồn kho âm ngoài quy tắc đã được phê duyệt.
- Các outbox event ở trạng thái PENDING có thể phát lại an toàn.
- Các object OSS mà database tham chiếu còn tồn tại hoặc có thể tái tạo.

Một số truy vấn SQL minh họa, cần điều chỉnh theo schema thật:

~~~sql
-- 1. Phát hiện tồn kho âm.
SELECT sku, available_quantity
FROM inventory
WHERE available_quantity < 0;

-- 2. Phát hiện trùng transaction ID trong sổ cái
-- (nên ngăn bằng UNIQUE constraint từ đầu).
SELECT provider_transaction_id, COUNT(*) AS occurrences
FROM payment_ledger
GROUP BY provider_transaction_id
HAVING COUNT(*) > 1;

-- 3. Tìm đơn thiếu event tạo đơn trong bảng outbox,
-- chỉ là kiểm tra minh họa theo mô hình schema giả định.
SELECT o.order_id
FROM orders o
LEFT JOIN order_events e
  ON e.aggregate_id = o.order_id
 AND e.event_type = 'ORDER_CREATED'
WHERE e.event_id IS NULL;

-- 4. Tổng hợp số tiền đã ghi nhận, cần đối soát
-- theo currency, trạng thái và logic kế toán thực.
SELECT currency, SUM(amount) AS ledger_total
FROM payment_ledger
WHERE status = 'SETTLED'
GROUP BY currency;
~~~

Các truy vấn này không đủ để chứng minh nghiệp vụ an toàn. Ví dụ một giao dịch thanh toán đã xảy ra **bên ngoài** nhưng hoàn toàn thiếu trong database được restore sẽ không thể hiện thành một dòng trùng. Phải so **settlement report/payment provider** và xử lý chênh lệch.

### 8.5. Pha 4 — Reconciliation và phát lại sự kiện

Một quy trình có kiểm soát:

1. Lấy các giao dịch payment/shipping từ nguồn bên ngoài trong cửa sổ chứa recovery point đến thời điểm hiện tại.
2. So sánh bằng **business key ổn định**: order ID, provider transaction ID, shipment ID.
3. Phân loại: có ở cả hai, chỉ có ở hệ thống ngoài, chỉ có trong DB, trạng thái không khớp.
4. Với những giao dịch thiếu, tái dựng hoặc tạo bản ghi bù trừ theo quy trình nghiệp vụ **có audit**; không chạy UPDATE/INSERT hàng loạt tùy tiện.
5. Phát lại outbox hoặc queue message qua **consumer idempotent**, có giới hạn rate, dry run khi phù hợp.
6. Kiểm tra số liệu đối soát trước/sau, ghi người phê duyệt mọi quyết định can thiệp.

Với giao dịch tài chính, nghiệp vụ quyết định cách bù trừ đúng; kỹ thuật không tự ý “đặt mọi đơn về PAID” chỉ vì payment provider có trạng thái success. Cần xét cả refund, chargeback, partial capture và các trạng thái trung gian.

### 8.6. Pha 5 — Cutover và xác nhận dịch vụ

Khi dữ liệu đã đạt điều kiện vận hành:

1. Xác nhận ứng dụng dùng đúng endpoint DB mới và cấu hình schema phù hợp.
2. Khởi động consumer/job theo thứ tự, kiểm tra không phát lại side effect trái quy tắc.
3. Điều chỉnh DNS/ALB/config/secret reference theo runbook và có phê duyệt.
4. Chuyển một phần traffic để kiểm tra khi kiến trúc cho phép; theo dõi error rate, latency, connection pool và thông số database.
5. Kiểm tra luồng **đặt hàng → thanh toán test → ghi kho → hóa đơn → giao hàng test** trong hệ thống được phép.
6. Mở rộng traffic dần, tiếp tục theo dõi số lượng giao dịch chưa đối soát và RTO thực tế.
7. Khi kết thúc, lưu toàn bộ timeline, bằng chứng restore và quyết định kinh doanh.

Không xóa ngay instance nguồn hoặc backup cũ sau khi cutover; retention và kế hoạch dọn dẹp phải tuân theo yêu cầu điều tra, dữ liệu và chi phí.

## 9. Phục hồi đồng bộ với OSS và các hệ thống ngoài database

### 9.1. OSS object không nằm trong transaction MySQL

Ứng dụng có thể ghi metadata hóa đơn vào RDS và upload PDF lên OSS. Hai hành động thường **không commit nguyên tử**.

Một chiến lược thực dụng:

- Dùng key có cấu trúc ổn định theo order ID/document version.
- Upload object và kiểm tra kết quả qua checksum/ETag theo đặc tính upload thực tế; không suy ra checksum nội dung từ mọi ETag trong mọi hình thức upload.
- Ghi trạng thái tài liệu **PENDING/AVAILABLE** trong DB, có retry và reconciliation.
- Khi restore DB, đối chiếu object references bằng inventory/HEAD hoặc API được hỗ trợ.
- Với object thiếu, tái tạo từ dữ liệu nguồn nếu hợp pháp và có đủ thông tin; với object thừa, đừng tự động xóa nếu chưa xác minh retention và tác động nghiệp vụ.
- Nếu cần khôi phục phiên bản tài liệu theo thời điểm, sử dụng object versioning/backup với quyền và retention tương ứng.

### 9.2. Khi consumer đã xử lý một sự kiện trước backup

Giả sử database được restore về lúc 10:00 nhưng shipping consumer đã đặt đơn giao hàng lúc 10:03. Outbox được phục hồi có thể có trạng thái PENDING và phát lại event. Để tránh shipment kép:

1. Dùng **event_id** cố định qua mọi lần retry.
2. Consumer lưu bảng deduplication hoặc nghiệp vụ dùng unique idempotency key.
3. Kiểm tra với shipping provider bằng order/shipment reference trước khi tạo mới.
4. Ghi lại kết quả đối soát và xác nhận trạng thái cuối trong DB.

Một bảng deduplication tự nó cũng có thể bị rollback khi khôi phục database của consumer. Vì vậy, các side effect ngoài hệ thống cần cơ chế idempotency/cross-check ở đích và khả năng replay toàn tuyến, không phụ thuộc duy nhất vào một cờ đã xử lý trong DB vừa được restore.

### 9.3. Nhiều database và microservices

Nếu hệ thống có **orders DB**, **payment DB** và **inventory DB** riêng, mỗi backup có thể transaction-consistent nhưng các thời điểm khác nhau. Không thể khẳng định cả hệ thống business-consistent chỉ vì mọi backup job cùng báo success.

Các cách giải quyết:

- Thiết kế event log/outbox, idempotent consumers và compensation để đối soát khi khôi phục từng service.
- Duy trì một **recovery cut** có mốc thời gian/checkpoint rõ ràng; điều phối tạm dừng ghi trong maintenance window nếu cần và khả thi.
- Với nghiệp vụ yêu cầu chặt chẽ, định nghĩa thứ tự khôi phục service, phiên bản schema và các kịch bản xử lý replay.
- Giữ dữ liệu các event trong khoảng rollback và quyền truy cập để lấy lịch sử từ hệ thống ngoài.
- Chỉ gọi là “atomic snapshot toàn hệ thống” khi có cơ chế được chứng minh hỗ trợ và đã kiểm thử, không suy ra từ đồng hồ timestamp.

## 10. An toàn backup: bảo mật, bất biến và khả năng truy cập

### 10.1. Quyền hạn tối thiểu và tách biệt chức năng

Không dùng chung một tài khoản RAM toàn quyền cho ứng dụng, job backup và nhân viên phục hồi. Tách:

| Vai trò | Nhiệm vụ | Quyền nên giới hạn |
| --- | --- | --- |
| Application runtime | Đọc/ghi dữ liệu nghiệp vụ bình thường | Không có quyền xóa backup hoặc thay retention |
| Backup job/managed service | Thực hiện backup và ghi metadata | Chỉ nguồn/đích cần thiết theo cơ chế hỗ trợ |
| Recovery operator | Tạo restore instance và thực hiện diễn tập | Quyền hạn được phê duyệt, không mặc nhiên được xóa nguồn |
| Security/auditor | Kiểm tra cấu hình, truy cập và log | Ưu tiên read-only |
| KMS/security admin | Quản lý key/policy theo mô hình phân quyền | Không tùy tiện sửa/xóa dữ liệu backup |

Quyền RAM, key policy và tài khoản khác nhau cần được thiết kế phù hợp khả năng từng dịch vụ. Với dữ liệu nhạy cảm, nên có quy trình phê duyệt khi restore bản thật vào môi trường lab; ưu tiên masking hoặc dữ liệu tổng hợp khi diễn tập.

### 10.2. Bảo vệ dữ liệu backup

- **Encryption at rest** theo khả năng dịch vụ; kiểm tra key mặc định hay customer-managed key đáp ứng yêu cầu.
- **TLS/encryption in transit** cho chuyển dump/object giữa các môi trường.
- **Access logs và audit** cho hành động tạo, đọc, thay đổi, xóa hoặc restore backup.
- **Retention/immutability** phù hợp quy định; nếu có cơ chế Object Lock/WORM/immutable backup thì xác minh chức năng, edition và cách khóa chính sách trước khi áp dụng.
- **Bản sao tách biệt** account/region hoặc phương án offline/isolated khi mô hình đe dọa yêu cầu. Replication đồng bộ xóa lỗi có thể không đủ để chống ransomware.
- **Khôi phục khóa:** không chỉ bảo vệ ciphertext mà còn đảm bảo key vẫn được phép sử dụng khi cần restore.
- **Kiểm soát dữ liệu cá nhân:** tránh dump dữ liệu thật ra laptop và không để log lộ password, token, thông tin thanh toán.

Quy tắc **3-2-1** có thể dùng làm mục tiêu tư duy (nhiều bản sao, nhiều loại/phạm vi lưu trữ, một bản tách biệt), nhưng cách hiện thực trên cloud phải xét cost, compliance, encryption và nhu cầu restore.

### 10.3. Retention không phải càng dài càng tốt

Giữ log dài hơn có thể tăng cửa sổ PITR và chi phí; giữ quá ngắn có thể không cứu được lỗi dữ liệu chỉ phát hiện sau nhiều ngày. Chọn retention theo:

1. Khoảng trễ tối đa phát hiện lỗi ứng dụng/nhầm lẫn của người dùng.
2. RPO, loại dữ liệu và yêu cầu phục hồi từng thời điểm.
3. Quy định pháp lý và lịch lưu hồ sơ.
4. Chi phí storage, log, cross-region backup và egress.
5. Khả năng thực hiện các nghĩa vụ bảo vệ và xóa dữ liệu khi có yêu cầu hợp lệ.

Backup đã hết hạn phải được dọn theo cơ chế được quản trị, không xóa tự phát khi còn yêu cầu giữ bằng chứng sự cố hoặc dữ liệu.

## 11. Giám sát chất lượng backup và cảnh báo

### 11.1. Dashboard quan sát backup

| Tín hiệu | Ý nghĩa | Hành động |
| --- | --- | --- |
| Last successful backup time | Tuổi của bản backup thành công gần nhất | Cảnh báo vượt lịch/retention mục tiêu |
| Backup job failures | Backup thất bại hoặc không có bằng chứng hoàn thành | Kiểm tra API error, quyền, dung lượng |
| Log backup/PITR available window | Khả năng phục hồi tới điểm cần thiết | Cảnh báo cửa sổ PITR không đáp ứng RPO |
| Backup duration và size | Xu hướng thời gian/dung lượng | Dự báo chi phí và RTO |
| Restore test success rate | Backup có thể thực sự sử dụng không | Diễn tập, sửa runbook |
| Reconciliation discrepancies | Chênh lệch giữa DB và hệ thống ngoài | Phân loại và xử lý theo nghiệp vụ |
| Key/credential health | Khả năng dùng key và quyền để restore | Kiểm tra KMS, RAM, rotation |

Trong Alibaba Cloud có thể kết hợp thông tin từ RDS/DBS, hệ thống audit, **CloudMonitor**, **Simple Log Service (SLS)** và các công cụ vận hành khác nếu đã tích hợp. Tên metric/alert tùy sản phẩm, không giả định có sẵn tất cả các chỉ số trong bảng.

### 11.2. Ngưỡng cảnh báo minh họa

- Quá một chu kỳ backup dự kiến mà chưa có bản backup thành công: **warning hoặc critical** tùy RPO.
- PITR window không chứa recovery point theo chính sách: **critical** cho dữ liệu tài chính.
- Không restore test thành công trong kỳ bắt buộc: **cảnh báo tuân thủ**.
- KMS key bị disabled hoặc quyền restore bị từ chối: **critical** cho khả năng khôi phục.
- Tăng bất thường số transaction không đối soát được: **cảnh báo nghiệp vụ**, khác với lỗi backup thuần kỹ thuật.

Các ngưỡng này phải do owner đặt dựa trên mục tiêu và chi phí. Một job thành công không thể thay thế **restore drill**.

## 12. Diễn tập khôi phục định kỳ

### 12.1. Vì sao phải restore thử?

Một bản backup có thể tồn tại nhưng không phục hồi được vì file hỏng, thiếu transaction log, sai phiên bản engine, thiếu KMS key, không đủ quota, thiếu network path hoặc thiếu quyền RAM. Một database có thể restore được nhưng ứng dụng không chạy vì schema/release không tương thích.

Vì vậy, **restore test** là phép đo thật của RTO/RPO và business consistency, không chỉ là bằng chứng cho auditor.

### 12.2. Kịch bản drill

Thiết kế ít nhất các tình huống:

| Kịch bản | Mục tiêu | Dữ liệu cần đo |
| --- | --- | --- |
| Xóa nhầm một bảng | Phục hồi trước thao tác sai | Khả năng PITR và lượng giao dịch hợp lệ bị rollback |
| Lỗi ghi sai dữ liệu trong 2 giờ | Tìm mốc an toàn và đối soát | Timeline, chênh lệch payment/order, recovery effort |
| RDS instance mất khả dụng | Khôi phục sang instance mới | Thời gian cấp phát, network, cutover |
| Một region không dùng được | Khôi phục từ bản sao vùng khác khi chính sách hỗ trợ | Dữ liệu còn, quyền KMS, DNS, cost/latency |
| Outbox replay sau restore | Không tạo trùng side effect | Số event lặp, idempotency, trạng thái ngoài |
| Backup bị xóa/đổi quyền | Xác minh khả năng chống thao túng | IAM, immutable copy, audit, alternate access |

### 12.3. Quy trình drill tối thiểu

1. Chọn một backup set gần đây và lập **recovery point cụ thể**.
2. Tạo môi trường restore cách ly, ngăn callback hoặc tác vụ thật gửi email/thu tiền.
3. Restore database bằng cơ chế chính thức được hỗ trợ.
4. Chạy kiểm tra schema, constraints, row count, query nghiệp vụ và giả lập luồng API.
5. Đối soát với dữ liệu payment/shipping **được anonymize hoặc môi trường test**.
6. Đo RPO thực tế, RTO kỹ thuật, RTO nghiệp vụ, chi phí và các bước cần can thiệp.
7. Ghi nhận sự cố của drill và cập nhật runbook.
8. Dọn môi trường test theo quy trình, bảo đảm không xóa bản backup gốc.

Drill cần có người chịu trách nhiệm và thời gian lặp lại phù hợp tầm quan trọng. Nếu thay đổi engine/edition, schema lớn, KMS, region hoặc chiến lược backup, cần kiểm thử lại thay vì chờ lịch quý/năm tiếp theo.

## 13. Ví dụ bài thực hành: khôi phục đơn hàng về trước sự cố

### 13.1. Đề bài

Một ứng dụng đơn hàng dùng **RDS MySQL**, **OSS** lưu PDF hóa đơn và message service để gửi nhiệm vụ giao hàng. Lúc **09:56 UTC**, một release lỗi cập nhật sai trạng thái một nhóm đơn. Đội vận hành phát hiện lúc **10:10 UTC**. Hệ thống còn backup nền trước đó và log/PITR khả dụng theo giả định bài lab.

Giả sử mục tiêu:

- **RPO nghiệp vụ:** tối đa 5 phút dữ liệu không thể khôi phục/đối soát.
- **RTO nghiệp vụ:** tối đa 2 giờ.
- **Dữ liệu thanh toán** phải được đối chiếu với nhà cung cấp, không chủ động thu tiền lại.
- **Sự kiện shipping** phải có cơ chế phát lại không tạo vận đơn kép.

### 13.2. Bước 1 — Xác định mốc cần khôi phục

Chọn một mốc **trước 09:56 UTC**, có tính đến transaction bắt đầu trước nhưng commit sau mốc và độ chính xác thực tế của PITR. Không chọn mốc bằng cách đoán đơn thuần từ timestamp ứng dụng; cần đối chiếu database logs/audit và tính năng PITR.

Ví dụ mốc minh họa **09:55:30 UTC**:

~~~text
09:55:30  Điểm dữ liệu cần phục hồi
09:56:00  Release lỗi bắt đầu hoạt động
09:56:10  Bản ghi sai đầu tiên theo audit
10:10:00  Sự cố được phát hiện
~~~

Nếu dữ liệu giao dịch hợp lệ được ghi vào DB trong khoảng sau 09:55:30, cần kế hoạch tái dựng/đối soát. Dùng một điểm phục hồi trước lỗi **không có nghĩa giữ nguyên mọi giao dịch đến 10:10**.

### 13.3. Bước 2 — Restore ra instance lab cô lập

Trong RDS Console/API:

1. Xem backup/PITR window và engine/instance phù hợp.
2. Tạo restore instance mới trong VPC/zone được phép.
3. Dùng tài khoản/khóa có quyền phù hợp, ghi lại ID và thời gian khôi phục.
4. Chặn mọi webhook, worker và kết nối production không cần thiết đến instance lab.
5. Kiểm tra schema và dữ liệu trước khi chạy business validation.

Không đưa tài khoản test chạy với production payment credentials; nếu cần mô phỏng, dùng sandbox provider hoặc dữ liệu giả.

### 13.4. Bước 3 — Kiểm tra tính nhất quán transaction

Chạy những truy vấn kiểm tra **tồn kho âm**, **ledger trùng**, **đơn thiếu tham chiếu** như ở phần runbook. Kiểm tra số lượng đơn theo trạng thái và dữ liệu trước/sau khoảng lỗi, lấy mẫu thủ công một số đơn quan trọng.

### 13.5. Bước 4 — Đối soát với thế giới bên ngoài

Lập bảng:

| Order | Trạng thái trong RDS restored | Payment provider | Shipping provider | Hành động |
| --- | --- | --- | --- | --- |
| A001 | PENDING_PAYMENT | Paid | Chưa tạo vận đơn | Reconcile payment, không charge lại |
| A002 | PAID | Paid | Đã có vận đơn | Ghi nhận shipment ID, không tạo lại |
| A003 | PENDING_PAYMENT | No payment | Chưa tạo vận đơn | Giữ pending hoặc xử lý theo quy tắc hủy |
| A004 | Không tồn tại | Paid | Đã có vận đơn | Escalate, tái dựng theo audit/đối soát được phê duyệt |

Tất cả mã và trạng thái trong bảng đều **giả định**. Với A004, không tự động tạo đơn từ payment record mà thiếu chi tiết hàng/khách hàng; cần phục hồi dữ liệu gốc hoặc quy trình nghiệp vụ xác minh.

### 13.6. Bước 5 — Replay outbox an toàn

Chạy worker ở chế độ giới hạn tốc độ, với consumer có idempotency. Xác nhận **event ID ổn định**, đối chiếu shipment và theo dõi số sự kiện đã xử lý/bị bỏ qua/trùng lặp. Thử khởi động lại worker giữa chừng; kết quả cuối phải giữ bất biến.

### 13.7. Bước 6 — Đánh giá RPO/RTO

Tách kết quả:

~~~text
Technical restore time  = thời gian tạo DB và replay log
Business validation     = thời gian kiểm tra dữ liệu và đối soát
Cutover time            = thời gian chuyển ứng dụng và health check
Observed business RTO   = tổng thời gian đến khi phục vụ an toàn

Unrecoverable data      = giao dịch không thể tái tạo/đối soát hợp lệ
Observed RPO            = khoảng mất dữ liệu thực tế theo mục tiêu
~~~

Không chỉ lấy khoảng cách giữa mốc PITR và thời điểm lỗi làm toàn bộ phép đo RPO, vì có thể tái dựng một phần giao dịch từ nguồn bên ngoài hoặc có dữ liệu không thể đối soát. Ghi rõ phương pháp đo và các giả định.

### 13.8. Bằng chứng bàn giao

| Hạng mục | Bằng chứng |
| --- | --- |
| Định nghĩa nghiệp vụ | Bất biến đơn, tiền, tồn kho, shipping |
| Backup | Backup ID, thời gian, retention và phạm vi PITR |
| Restore | Instance cô lập, kết quả khôi phục và thời gian |
| Tính toàn vẹn | Schema, constraint và kết quả SQL checks |
| Reconciliation | Chênh lệch so với payment/shipping/OSS và cách xử lý |
| Idempotency | Bằng chứng replay không tạo side effect trùng |
| RPO/RTO | Giá trị đo thực tế và so với mục tiêu |
| Bảo mật | IAM, KMS, network, dữ liệu lab được bảo vệ |
| Vận hành | Runbook, người phê duyệt, timeline, postmortem |

## 14. Lỗi thiết kế thường gặp

1. **“Đã có backup nên dữ liệu chắc chắn an toàn”:** chưa kiểm tra restore/PITR hoặc khả năng dùng key.
2. **“Snapshot database đồng nghĩa toàn nghiệp vụ nhất quán”:** bỏ qua thanh toán và hệ thống ngoài DB.
3. **“Replica là backup”:** replica có thể nhận cả lệnh xóa sai.
4. **Không lưu transaction log đủ lâu:** không thể quay lại mốc trước lỗi phát hiện muộn.
5. **Bỏ qua DDL khi logical dump:** snapshot transaction không bảo đảm nhất quán khi schema bị thay đổi song song.
6. **Không lưu schema/release metadata:** database restored nhưng ứng dụng hiện tại không tương thích.
7. **Khôi phục đè production ngay:** mất cơ hội điều tra và thử đối soát trong môi trường cô lập.
8. **Phát lại event mà không có idempotency:** gửi email, giao hàng hoặc thu tiền trùng.
9. **Không đối chiếu payment provider:** mất hoặc sai trạng thái tiền dù DB có thể query.
10. **Tin vào ETag như checksum phổ quát:** không đúng với mọi cách upload/object trên OSS.
11. **Không có quyền/khóa để restore:** bản backup mã hóa trở thành vô dụng.
12. **Không thử failover vùng đích:** có backup vùng khác nhưng thiếu quota, DNS, network hoặc IAM.
13. **Dọn bản sao ngay khi restore xong:** có thể mất bằng chứng cần thiết cho kiểm toán/sự cố.
14. **Không cập nhật runbook sau thay đổi kiến trúc:** kế hoạch dựa trên endpoint hoặc engine cũ.

## 15. Checklist trước khi đưa chiến lược backup vào production

- [ ] Đã phân loại dữ liệu, quyền sở hữu và bất biến nghiệp vụ cốt lõi.
- [ ] RPO/RTO được xác định theo kịch bản cụ thể và đã đo bằng restore test.
- [ ] Cấu hình backup RDS/DBS/Cloud Backup phù hợp engine/edition/region thực tế.
- [ ] Full backup, transaction log, PITR window và retention được kiểm tra.
- [ ] Biết rõ backup nhất quán ở phạm vi transaction, application hay business nào.
- [ ] Có transactional outbox và idempotency/reconciliation cho side effect ngoài DB nếu cần.
- [ ] Có object manifest/backup cho file OSS và phương án kiểm tra object khi restore.
- [ ] Có metadata source revision, schema version, backup ID, recovery point, UTC và checkpoint.
- [ ] Backup được mã hóa, quyền RAM/KMS được giới hạn và có bảo vệ chống xóa/chỉnh sửa trái phép.
- [ ] Khả năng tạo restore instance trong region/zone đích, network, quota và chi phí đã được kiểm tra.
- [ ] Runbook dừng nguồn lỗi, khôi phục cô lập, đối soát, cutover và kiểm tra SLO đã được duyệt.
- [ ] Các job backup, log availability và restore drill có cảnh báo/cơ chế theo dõi.
- [ ] Không có quá trình restore lab nào được phép tự gọi payment/shipping production.
- [ ] Đội vận hành có hồ sơ diễn tập, RPO/RTO đo được và kế hoạch cải tiến sau mỗi drill.

**Kết luận:** Sao lưu database nhất quán với nghiệp vụ trên Alibaba Cloud là thiết kế kết hợp **transaction đúng, backup và PITR khả dụng, metadata về điểm khôi phục, outbox/idempotency, đối soát hệ thống ngoài và diễn tập restore**. Chỉ khi người vận hành có thể chứng minh một đơn hàng, khoản tiền và sự kiện liên quan vẫn đúng hoặc có thể được bù trừ sau khôi phục, bản backup mới thực sự bảo vệ hoạt động kinh doanh.

## Tài liệu tham khảo để đối chiếu theo môi trường

- [Alibaba Cloud ApsaraDB RDS](https://www.alibabacloud.com/help/en/rds/)
- [Alibaba Cloud Database Backup](https://www.alibabacloud.com/help/en/dbs/)
- [Alibaba Cloud Cloud Backup](https://www.alibabacloud.com/help/en/cloud-backup/)
- [Alibaba Cloud Object Storage Service](https://www.alibabacloud.com/help/en/oss/)
- [Alibaba Cloud Key Management Service](https://www.alibabacloud.com/help/en/kms/)
- [MySQL: Consistent Read](https://dev.mysql.com/doc/refman/8.0/en/innodb-consistent-read.html)
- [MySQL: mysqldump](https://dev.mysql.com/doc/refman/8.0/en/mysqldump.html)
- [PostgreSQL: Backup and Restore](https://www.postgresql.org/docs/current/backup.html)

Các tính năng, giới hạn, retention và cách tính phí backup/PITR phải được xác minh với **engine, edition, region và thời điểm triển khai** đang dùng. Những mốc thời gian, số tiền và định danh trong bài đều là ví dụ giảng dạy, không phải cam kết của Alibaba Cloud.
