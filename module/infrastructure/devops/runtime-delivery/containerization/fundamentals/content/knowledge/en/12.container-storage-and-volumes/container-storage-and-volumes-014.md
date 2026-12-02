# Dữ liệu cơ sở dữ liệu và yêu cầu dừng hoặc snapshot đúng cách khi backup

Trong chương **Lưu trữ dữ liệu với volume, bind mount và tmpfs**, module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Với database chạy trong container, dữ liệu thường nằm trong volume gắn vào data directory. Sao lưu volume đúng cách đòi hỏi hiểu trạng thái giao dịch, buffer trong bộ nhớ, write-ahead log (WAL) hoặc transaction log và cách database ghi dữ liệu xuống storage.

Sao chép file trong volume khi database vẫn đang hoạt động không tự động tạo ra một bản backup nhất quán. Database có thể đang ghi nhiều file liên quan, cập nhật page trong bộ nhớ và ghi log theo thứ tự riêng. Một bản sao chụp tùy ý có thể chứa file dữ liệu ở thời điểm này nhưng WAL hoặc metadata ở thời điểm khác. Kết quả có thể không khôi phục được hoặc chỉ khôi phục tới trạng thái không mong muốn.

Có ba cách tiếp cận thường gặp: dừng database sạch rồi sao chép dữ liệu (offline backup), dùng công cụ backup trực tuyến của chính database, hoặc phối hợp database với storage để tạo snapshot nhất quán. Lựa chọn phụ thuộc yêu cầu downtime, kích thước dữ liệu, engine, storage backend và mục tiêu khôi phục.

## 1. Vì sao backup database khác backup file thông thường?

Database quản lý dữ liệu qua nhiều lớp:

- **Buffer/cache trong bộ nhớ:** transaction có thể đã thay đổi page nhưng page chưa được ghi xuống data file.
- **Data files:** chứa bảng, index và metadata của database.
- **WAL/redo log/transaction log:** ghi lại thay đổi để phục hồi sau crash và duy trì tính nhất quán.
- **Checkpoint:** đưa các thay đổi cần thiết từ bộ nhớ xuống storage và đánh dấu điểm phục hồi.
- **Transaction state:** xác định giao dịch đã commit, rollback hoặc đang dang dở.
- **Nhiều file hoặc volume:** data directory, WAL, tablespace, binary log hoặc file cấu hình có thể nằm ở các vị trí khác nhau.

Ví dụ PostgreSQL có thể ghi thay đổi vào WAL trước khi page tương ứng được ghi vào data file. Nếu snapshot lấy data file và WAL ở các thời điểm không đồng bộ, database có thể không có đủ log để phục hồi. MySQL/InnoDB cũng dựa vào redo log, undo log và trạng thái checkpoint. SQLite với WAL mode có thể có file database, file -wal và file -shm; chỉ sao chép file database chính trong lúc đang ghi có thể bỏ sót transaction đã commit.

~~~mermaid
flowchart TD
    A[Ứng dụng gửi transaction] --> B[Database engine]
    B --> C[Buffer/cache trong RAM]
    B --> D[WAL hoặc transaction log]
    D --> E[Data files trên volume]
    C --> E
    F[Backup] --> G{Phương pháp nhất quán?}
    G -->|Dừng sạch| H[Sao chép bộ file khi database đã dừng]
    G -->|Online backup| I[Database API/tool tạo snapshot logic hoặc vật lý]
    G -->|Storage snapshot| J[Phối hợp checkpoint/backup mode và snapshot]
~~~

Một bản backup cần bảo toàn mối quan hệ giữa data files và log để engine có thể mở database, hoàn tất phục hồi hoặc khôi phục tới đúng thời điểm.

## 2. Các mức độ nhất quán của backup

Không phải mọi snapshot đều có cùng bảo đảm. Cần phân biệt:

| Loại nhất quán | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Crash-consistent | Tương tự trạng thái sau một lần máy bị mất điện; engine cần recovery từ log | Snapshot block storage tại một thời điểm, không có phối hợp database |
| Database-consistent | Database đã hoàn tất thao tác flush/checkpoint hoặc dùng backup mode/API phù hợp | Native physical backup hoặc snapshot có tích hợp database |
| Application-consistent | Ứng dụng ngừng ghi hoặc hoàn tất công việc nghiệp vụ trước khi database backup | Maintenance mode, drain request, đóng batch job rồi backup |

Crash-consistent snapshot có thể đủ cho một số database có cơ chế recovery phù hợp, nhưng không được mặc định coi mọi bản sao file là crash-consistent. Database-consistent backup sử dụng cơ chế của engine để bảo đảm các file và log cần thiết có thể phục hồi. Application-consistent backup còn phối hợp với ứng dụng để tránh snapshot giữa một nghiệp vụ nhiều bước.

Với database quan trọng, hãy ưu tiên công cụ backup được engine hỗ trợ hoặc quy trình snapshot đã được nhà cung cấp database và storage xác nhận.

## 3. Xác định data directory và volume trước khi backup

Trước khi chọn phương pháp, xác định chính xác dữ liệu nằm ở đâu. Không giả định database chỉ ghi vào một thư mục hoặc mọi dữ liệu đều nằm trong writable layer của container.

Ví dụ Compose cho PostgreSQL:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    stop_grace_period: 2m

  api:
    image: orders-api:1.0
    depends_on:
      - db

volumes:
  pgdata:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Trong ví dụ:

- PostgreSQL ghi data directory vào named volume pgdata.
- Compose có thể tạo tên volume thực tế kèm project prefix, ví dụ project_pgdata.
- stop_grace_period cho phép Compose chờ container dừng trong thời gian đã cấu hình.
- Secret chỉ minh họa cách cấp password; file secret cần được quản lý an toàn.

Xem mount thực tế của container:

~~~bash
docker compose ps
docker compose ps -q db
docker inspect "$(docker compose ps -q db)" --format '{{json .Mounts}}'
~~~

Kiểm tra cả data directory, WAL directory, tablespace và các volume phụ nếu database được cấu hình lưu chúng riêng. Với volume driver từ xa, cách snapshot hoặc export có thể khác volume local do Docker quản lý.

## 4. Phương pháp 1: dừng database sạch rồi sao chép volume

Offline backup là cách dễ hiểu và phù hợp khi có thể chấp nhận downtime. Trình tự quan trọng là ngừng mọi writer, yêu cầu database dừng sạch, xác nhận tiến trình đã dừng, rồi mới sao chép dữ liệu.

### 4.1. Dừng ứng dụng ghi dữ liệu trước

Nếu API, worker, scheduler hoặc batch job vẫn gửi transaction, database có thể nhận ghi trong lúc đang chuẩn bị backup. Hãy đưa ứng dụng vào maintenance mode hoặc dừng các writer trước.

Với Compose:

~~~bash
docker compose stop -t 120 api
docker compose stop -t 120 worker
~~~

Tên service cần thay theo project. Nếu có nhiều service hoặc job ghi database, phải dừng hoặc drain tất cả writer liên quan.

### 4.2. Dừng database bằng graceful shutdown

~~~bash
docker compose stop -t 120 db
~~~

Docker gửi stop signal được cấu hình cho container (mặc định thường là SIGTERM) và chờ tối đa thời gian timeout. Database cần xử lý signal, ngừng nhận transaction mới, hoàn tất hoặc rollback công việc đang chạy, flush dữ liệu cần thiết và đóng file sạch.

Nếu hết timeout, Docker có thể gửi SIGKILL. Khi đó database không có cơ hội hoàn tất shutdown bình thường. Tăng timeout nếu database cần thời gian dừng lâu hơn; xem log và exit status để xác nhận shutdown đã sạch.

Kiểm tra container đã dừng:

~~~bash
DB_CID=$(docker compose ps -aq db)
docker inspect "$DB_CID" --format '{{.State.Status}} {{.State.ExitCode}} {{.State.FinishedAt}}'
~~~

Trạng thái cần là exited. Exit code và log cần được kiểm tra theo image/entrypoint; không chỉ dựa vào việc lệnh docker compose stop đã trả về.

Không dùng docker kill với SIGKILL để thay cho graceful shutdown. docker pause cũng không phải thao tác dừng database sạch: nó đóng băng tiến trình nhưng không yêu cầu engine hoàn tất transaction hoặc flush theo giao thức backup.

### 4.3. Sao chép volume sau khi database đã dừng

Tạo thư mục backup trên host:

~~~bash
mkdir -p ./backups
~~~

Sao lưu volume bằng container helper. Thay project_pgdata bằng tên volume thực tế đã xác định ở bước inspect:

~~~bash
docker run --rm \
  --mount type=volume,src=project_pgdata,dst=/source,readonly \
  --mount type=bind,src="$(pwd)/backups",dst=/backup \
  debian:bookworm \
  tar --numeric-owner -czpf /backup/pgdata-offline.tar.gz -C /source .
~~~

Helper mount volume nguồn ở chế độ chỉ đọc và ghi archive vào thư mục backup trên host. tar --numeric-owner giúp giữ thông tin UID/GID dạng số trong archive khi công cụ và filesystem hỗ trợ. Với dữ liệu quan trọng, cần xem xét thêm ACL, extended attributes, sparse files và metadata đặc thù của storage.

Nếu data directory, WAL hoặc tablespace nằm trên nhiều volume, phải backup tất cả thành phần ở cùng trạng thái nhất quán. Không chỉ backup volume chính rồi giả định database có thể phục hồi.

### 4.4. Khởi động database và ứng dụng lại

~~~bash
docker compose start db
docker compose ps
docker compose logs --tail=100 db
~~~

Xác nhận database sẵn sàng và kiểm tra health trước khi bật lại writer:

~~~bash
docker compose start api worker
docker compose ps
~~~

Nếu database chưa ready, không nên khởi động các writer chỉ dựa trên việc container đã ở trạng thái running. Dùng healthcheck hoặc lệnh kiểm tra readiness của engine.

### 4.5. Ưu và nhược điểm của offline backup

**Ưu điểm:**

- Quy trình file-level đơn giản, dễ giải thích và dễ kiểm tra.
- Tránh sao chép file khi database đang thay đổi.
- Có thể tạo archive toàn bộ data directory và metadata cần thiết.

**Nhược điểm:**

- Cần downtime cho database và thường cần dừng writer.
- Thời gian dừng tăng theo kích thước dữ liệu và tốc độ backup.
- Không phù hợp với hệ thống cần availability cao nếu không có cửa sổ bảo trì.
- Vẫn cần quy trình restore và kiểm tra tương thích phiên bản.

## 5. Phương pháp 2: dùng công cụ backup trực tuyến của database

Online backup cho phép database tiếp tục phục vụ trong khi công cụ của engine tạo bản sao nhất quán. Công cụ biết cách xử lý transaction, log và snapshot nội bộ. Đây thường là lựa chọn tốt khi không thể dừng database để sao chép volume.

### 5.1. PostgreSQL: logical backup bằng pg_dump

pg_dump tạo bản backup logic của một database. Nó sử dụng snapshot giao dịch nhất quán trong quá trình dump, nên có thể chạy khi database vẫn nhận các transaction khác.

Ví dụ xuất database ở custom format:

~~~bash
mkdir -p ./backups

docker exec orders-db \
  pg_dump -U orders -d orders -Fc \
  > ./backups/orders.dump
~~~

Không cấp -t cho docker exec khi redirect output nhị phân. -Fc tạo custom archive phù hợp với pg_restore.

Nếu cần backup role và global object, có thể lưu riêng:

~~~bash
docker exec orders-db \
  pg_dumpall -U postgres --globals-only \
  > ./backups/postgres-globals.sql
~~~

pg_dump chỉ backup một database. Nó không tự bao gồm mọi role, tablespace và cấu hình toàn cluster. Ghi lại phiên bản PostgreSQL, encoding, extension và thông tin cần thiết để phục hồi môi trường.

Khôi phục thử vào database mới:

~~~bash
docker exec orders-db createdb -U postgres orders_restore

docker exec -i orders-db \
  pg_restore -U orders -d orders_restore --no-owner --exit-on-error \
  < ./backups/orders.dump
~~~

Sau restore, kiểm tra schema, số lượng bảng, dữ liệu mẫu, extension và truy vấn nghiệp vụ. Không restore đè production trong lần thử đầu tiên.

### 5.2. PostgreSQL: physical backup

Với database lớn hoặc yêu cầu point-in-time recovery, physical backup có thể phù hợp hơn. pg_basebackup tạo bản sao vật lý của cluster và có thể stream WAL cần thiết:

~~~bash
pg_basebackup -h orders-db -U backup_user \
  -D /backup/base -Fp -Xs -P
~~~

Lệnh cần replication role, cấu hình xác thực và một thư mục backup được mount vào container thực thi. -Xs yêu cầu stream WAL trong quá trình backup. Bản physical backup phải được khôi phục theo quy trình PostgreSQL và đi kèm WAL/archive cần thiết cho mục tiêu phục hồi.

Không sao chép tùy ý data directory đang chạy rồi gọi đó là physical backup. Hãy dùng pg_basebackup, backup mode và WAL archive theo tài liệu đúng phiên bản PostgreSQL.

### 5.3. MySQL hoặc MariaDB: logical dump

Với bảng InnoDB, mysqldump --single-transaction tạo consistent snapshot transaction cho dữ liệu transactional mà không cần dừng toàn bộ server:

~~~bash
docker exec orders-db sh -c \
  'exec mysqldump --defaults-extra-file=/run/secrets/mysql-client.cnf --single-transaction --quick --routines --events --triggers --databases orders' \
  > ./backups/orders.sql
~~~

File cấu hình client chứa credential cần được mount an toàn trong container. Không ghi password trực tiếp vào command line hoặc file script dùng chung.

Lưu ý:

- --single-transaction phù hợp với InnoDB và các storage engine hỗ trợ transaction.
- Không bảo đảm snapshot nhất quán cho bảng non-transactional như MyISAM.
- Tránh chạy DDL như ALTER TABLE, DROP TABLE, RENAME TABLE đồng thời với dump; DDL có thể làm kết quả không nhất quán hoặc khiến dump thất bại.
- --routines, --events và --triggers giúp bao gồm các đối tượng tương ứng; hãy kiểm tra theo phiên bản và yêu cầu ứng dụng.

Với dữ liệu lớn, cân nhắc công cụ physical backup được hỗ trợ như MySQL Enterprise Backup, Percona XtraBackup hoặc MariaBackup tùy engine/phiên bản. Các công cụ này có cơ chế phối hợp với redo log và backup lock riêng.

### 5.4. SQLite: dùng online backup API

SQLite có thể chạy với journal mode WAL. Khi đó, dữ liệu mới có thể nằm trong file -wal trước khi checkpoint vào file database chính. Chỉ copy file database trong lúc ứng dụng đang ghi có thể tạo bản sao thiếu transaction đã commit.

Dùng lệnh .backup của SQLite CLI để gọi online backup API:

~~~bash
docker exec orders-db \
  sqlite3 /var/lib/app/orders.db \
  ".backup '/backup/orders.db'"
~~~

Ví dụ giả định container database có thư mục /backup được mount tới nơi lưu backup. SQLite backup API tạo bản sao nhất quán trong khi database vẫn hoạt động. Cũng có thể dùng API backup tương ứng trong ứng dụng.

Không xóa file -wal hoặc -shm thủ công khi database đang chạy. Hãy để SQLite quản lý checkpoint và vòng đời các file sidecar.

## 6. Phương pháp 3: storage snapshot có phối hợp với database

Storage snapshot tạo bản chụp tại tầng block/filesystem hoặc dịch vụ lưu trữ. Ví dụ gồm LVM snapshot, ZFS snapshot, snapshot của cloud block volume hoặc snapshot do storage platform cung cấp.

Snapshot nhanh hơn việc sao chép toàn bộ dữ liệu lớn, nhưng snapshot storage không tự hiểu transaction database. Để có backup nhất quán, cần phối hợp database và storage theo quy trình phù hợp.

### Quy trình tổng quát

1. **Drain hoặc chặn ghi từ ứng dụng:** ngừng job và request có thể làm thay đổi dữ liệu nếu yêu cầu application-consistent backup.
2. **Đưa database vào trạng thái backup phù hợp:** chạy checkpoint/flush, backup mode, backup lock hoặc API được engine hỗ trợ.
3. **Đồng bộ các volume liên quan:** xác định data, WAL/redo log, tablespace và metadata có nằm trên nhiều volume hay không.
4. **Tạo snapshot nhất quán:** snapshot đồng thời hoặc theo cơ chế consistency group để mọi volume phản ánh cùng một thời điểm.
5. **Kết thúc backup mode:** để database hoàn tất quy trình và tạo/giữ lại log cần thiết theo hướng dẫn engine.
6. **Resume ghi:** cho ứng dụng hoạt động lại sau khi snapshot đã được xác nhận.
7. **Lưu log và metadata:** ghi snapshot ID, database version, checkpoint/LSN/GTID hoặc thông tin tương đương.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant DB as Database
    participant Storage as Storage backend
    App->>DB: Ngừng ghi / drain request
    DB->>DB: Checkpoint hoặc backup mode
    DB->>Storage: Xác nhận điểm backup
    Storage->>Storage: Snapshot data + log liên quan
    Storage-->>DB: Snapshot hoàn tất
    DB->>DB: Kết thúc backup mode
    DB-->>App: Cho phép ghi trở lại
    Storage-->>App: Backup artifact và snapshot ID
~~~

### Snapshot nhiều volume

Nếu database lưu data và WAL ở hai volume khác nhau, snapshot riêng lẻ ở hai thời điểm có thể không tạo thành một bộ dữ liệu nhất quán. Cần dùng consistency group hoặc cơ chế snapshot đồng bộ của storage platform. Nếu backend không hỗ trợ snapshot nguyên tử nhiều volume, hãy dùng database-native backup thay vì tự giả định các snapshot gần thời điểm nhau là tương đương.

### Filesystem freeze không thay thế database backup mode

fsfreeze có thể tạm dừng ghi ở filesystem để hỗ trợ snapshot nhất quán ở tầng filesystem. Tuy nhiên, nó không tự bảo đảm ứng dụng đã hoàn tất transaction hoặc database đã tạo checkpoint theo yêu cầu. Với database đang hoạt động, phải phối hợp database-aware backup procedure và hướng dẫn storage. Không dùng docker pause như một cách thay thế checkpoint, flush hoặc backup lock.

### Snapshot không phải bản backup độc lập

Snapshot có thể vẫn phụ thuộc vào cùng storage account, region hoặc hệ thống quản lý. Nếu storage gốc bị xóa, lỗi hoặc bị tấn công, snapshot cùng nơi có thể mất theo. Hãy sao chép/export snapshot hoặc backup artifact sang vị trí độc lập, có mã hóa, retention và quyền truy cập riêng.

## 7. Chọn phương pháp theo engine và yêu cầu vận hành

| Phương pháp | Downtime | Tính nhất quán | Phù hợp |
| --- | --- | --- | --- |
| Dừng sạch rồi tar volume | Có | Tốt nếu dừng sạch và backup đủ file liên quan | Lab, hệ thống nhỏ, cửa sổ bảo trì |
| PostgreSQL pg_dump | Thường không cần dừng | Logical snapshot nhất quán cho một database | Backup logic, chuyển phiên bản, database vừa/nhỏ |
| PostgreSQL pg_basebackup | Không cần dừng toàn cluster | Physical backup có WAL theo quy trình | Database lớn, phục hồi vật lý/PITR |
| MySQL mysqldump --single-transaction | Thường không cần dừng | Transaction-consistent với InnoDB; hạn chế DDL | Logical backup |
| SQLite .backup | Không cần dừng | Online backup API | SQLite, kể cả khi dùng WAL |
| DB-aware storage snapshot | Có thể rất ngắn hoặc không downtime | Phụ thuộc quy trình engine + consistency group | Database lớn, storage hỗ trợ snapshot |

Chọn phương pháp theo RPO (mức mất dữ liệu tối đa chấp nhận được), RTO (thời gian phục hồi), dung lượng, tốc độ backup, khả năng dừng dịch vụ và yêu cầu point-in-time recovery.

## 8. Dừng container database đúng cách

Database container cần có đủ thời gian nhận stop signal và hoàn tất shutdown. Docker mặc định gửi SIGTERM; sau timeout, engine có thể gửi SIGKILL.

~~~bash
docker stop --time 120 orders-db
~~~

Có thể cấu hình STOPSIGNAL trong Dockerfile hoặc stop_signal trong Compose nếu image/database yêu cầu signal khác. Tuy nhiên, không tự đổi signal nếu chưa biết engine hỗ trợ gì.

Một container có thể ở trạng thái exited dù tiến trình đã bị buộc dừng. Hãy xem exit code và log:

~~~bash
docker inspect orders-db \
  --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}} {{.State.FinishedAt}}'

docker logs --tail=200 orders-db
~~~

Các dấu hiệu cần điều tra gồm exit code bất thường, thông báo shutdown timeout, recovery khi khởi động lại hoặc log cho biết tiến trình bị kill. Nếu database không dừng sạch, không tiếp tục coi file-level copy vừa tạo là offline backup hợp lệ.

docker compose stop giữ container và volume để có thể start lại. docker compose down xóa container và network nhưng mặc định giữ named volume. docker compose down -v có thể xóa volume của project; không dùng lệnh này như một thao tác backup.

## 9. Docker volume backup: ví dụ offline hoàn chỉnh

Giả sử Compose có service api ghi vào PostgreSQL service db, dữ liệu database nằm trong named volume project_pgdata.

### Chuẩn bị

~~~bash
mkdir -p ./backups
docker compose ps
docker inspect "$(docker compose ps -q db)" --format '{{json .Mounts}}'
~~~

Xác nhận volume thực tế, data directory và mọi volume chứa WAL/tablespace.

### Ngừng writer rồi dừng database

~~~bash
docker compose stop -t 120 api
docker compose stop -t 120 db
~~~

Kiểm tra trạng thái database container và log. Chỉ tiếp tục khi database đã dừng sạch.

### Backup volume

~~~bash
docker run --rm \
  --mount type=volume,src=project_pgdata,dst=/source,readonly \
  --mount type=bind,src="$(pwd)/backups",dst=/backup \
  debian:bookworm \
  tar --numeric-owner -czpf /backup/pgdata.tar.gz -C /source .
~~~

Tạo checksum:

~~~bash
sha256sum ./backups/pgdata.tar.gz \
  > ./backups/pgdata.tar.gz.sha256
~~~

### Khởi động lại dịch vụ

~~~bash
docker compose start db
docker compose logs --tail=100 db
~~~

Chờ database ready rồi mới khởi động writer:

~~~bash
docker compose start api
docker compose ps
~~~

### Restore vào volume mới để kiểm tra

Không giải nén thử đè lên volume production. Tạo volume test riêng:

~~~bash
docker volume create pgdata-restore-test

docker run --rm \
  --mount type=volume,src=pgdata-restore-test,dst=/target \
  --mount type=bind,src="$(pwd)/backups",dst=/backup,readonly \
  debian:bookworm \
  tar --numeric-owner -xzpf /backup/pgdata.tar.gz -C /target
~~~

Khởi tạo một container PostgreSQL thử nghiệm với đúng major version và cấu hình tương thích, mount volume pgdata-restore-test, rồi kiểm tra database có thể khởi động và truy vấn được. Physical data directory của PostgreSQL không nên được mở bằng major version không tương thích.

## 10. Lập lịch backup và giữ WAL/transaction log

Một bản full backup đơn lẻ chỉ khôi phục được tới trạng thái của bản backup đó. Nếu cần point-in-time recovery, phải lưu thêm WAL hoặc transaction log liên tục và giữ chúng theo chính sách.

Với PostgreSQL, PITR thường kết hợp base backup với WAL archive liên tục. Với MySQL, có thể kết hợp full backup với binary log. Thứ tự và khoảng trống log cần được kiểm tra để phục hồi tới thời điểm mong muốn.

Một chính sách backup có thể gồm:

- Full backup định kỳ.
- Incremental/differential backup nếu công cụ hỗ trợ.
- WAL/binlog archive liên tục.
- Retention theo yêu cầu nghiệp vụ và quy định.
- Bản sao ngoài host/region hoặc hệ thống lưu trữ độc lập.
- Mã hóa khi truyền và khi lưu.
- Kiểm tra checksum và restore định kỳ.

Không xóa WAL hoặc binary log chỉ vì đã tạo một bản snapshot. Database có thể cần log đó để phục hồi hoặc replica có thể vẫn cần đọc. Dùng công cụ/retention policy của database để quản lý vòng đời log.

## 11. Database replication và backup

Replication và backup giải quyết các vấn đề khác nhau. Replica có thể giúp tăng availability hoặc đọc phân tải, nhưng lỗi logic, lệnh xóa nhầm hoặc dữ liệu hỏng có thể được replicate sang replica khác. Vì vậy, replica không thay thế backup.

Khi backup từ replica:

- Xác định replica đã replay tới vị trí log nào.
- Ghi nhận LSN/GTID hoặc trạng thái replication tại thời điểm backup.
- Đảm bảo backup tool hỗ trợ chạy trên replica và cấu hình đó.
- Xác định replica có thể bị lag hoặc bị promote trong lúc backup hay không.
- Phối hợp snapshot với failover policy và các volume liên quan.

Với cluster nhiều node, dùng backup tooling hoặc orchestrator hiểu topology. Không snapshot ngẫu nhiên data directory của nhiều node rồi giả định chúng thuộc cùng một trạng thái cluster.

## 12. Bảo mật và quản lý backup artifact

Backup thường chứa toàn bộ dữ liệu nhạy cảm của ứng dụng. Cần bảo vệ tương đương hoặc cao hơn database production.

- Mã hóa backup trước khi chuyển tới object storage hoặc nơi lưu trữ ngoài host.
- Hạn chế quyền đọc/ghi backup cho service account cần thiết.
- Không lưu credential database trong command history hoặc archive.
- Tách quyền backup khỏi quyền xóa backup nếu có thể.
- Bật versioning hoặc immutable retention cho bản sao quan trọng.
- Ghi nhận checksum, thời điểm, database version, backup method và trạng thái hoàn thành.
- Không để file backup trong writable layer của container vì vòng đời container có thể làm mất file.
- Không chỉ lưu bản backup trên cùng host hoặc cùng volume với database.

Ví dụ metadata đi kèm một bản backup:

~~~text
database_engine=PostgreSQL
database_version=16.x
backup_type=physical
backup_started_at=2026-12-01T02:00:00Z
backup_completed_at=2026-12-01T02:14:00Z
source_image=postgres:16
source_volume=project_pgdata
wal_included=true
checksum_sha256=<sha256>
~~~

Các giá trị trên chỉ minh họa. Metadata thực tế cần khớp với log và output của công cụ backup.

## 13. Kiểm chứng backup bằng restore test

Thông báo “backup completed” hoặc file archive tồn tại không chứng minh dữ liệu có thể khôi phục. Restore test là bước xác nhận quan trọng.

Quy trình kiểm tra:

1. Xác minh checksum và kích thước artifact.
2. Khôi phục vào volume hoặc database cô lập.
3. Dùng phiên bản database tương thích với backup.
4. Kiểm tra log recovery, WAL/binlog và lỗi thiếu file.
5. Chạy truy vấn kiểm tra bảng, index, extension và số lượng bản ghi quan trọng.
6. Chạy kiểm thử nghiệp vụ hoặc smoke test.
7. Đo thời gian restore để so với RTO.
8. Ghi nhận thời điểm dữ liệu khôi phục để xác nhận RPO.

Với logical dump, kiểm tra schema và dữ liệu sau import. Với physical backup, xác nhận engine hoàn tất recovery và database mở được. Với snapshot storage, kiểm tra toàn bộ volume liên quan và log cần thiết đã được khôi phục cùng nhau.

Không thực hiện restore thử trên volume production. Dùng môi trường cô lập và dữ liệu backup đã mã hóa/kiểm soát truy cập.

## 14. Các lỗi thường gặp khi backup database trong container

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Archive có nhưng database không khởi động | Copy file khi database đang ghi hoặc thiếu WAL/log | Dùng native backup hoặc offline backup sau shutdown sạch |
| Restore báo thiếu WAL/binlog | Chỉ lưu data snapshot mà không lưu log cần thiết | Bổ sung log archive theo quy trình PITR |
| Volume backup thiếu tablespace | Database dùng thêm mount/đường dẫn ngoài data directory chính | Kiểm tra mount và cấu hình tablespace trước backup |
| Database bị kill khi dừng container | Stop timeout quá ngắn hoặc signal không được xử lý | Tăng grace period, kiểm tra log và shutdown behavior |
| MySQL dump không nhất quán | Có bảng non-transactional hoặc DDL chạy đồng thời | Dùng lock/backup tool phù hợp, kiểm soát DDL |
| SQLite restore thiếu giao dịch gần nhất | Chỉ copy file database chính trong WAL mode | Dùng .backup hoặc dừng sạch và xử lý toàn bộ file liên quan |
| Snapshot nhiều volume không đồng bộ | Snapshot riêng lẻ ở các thời điểm khác nhau | Dùng consistency group và DB-aware backup mode |
| Restore chạy được nhưng dữ liệu thiếu | Backup chỉ chứa một database hoặc thiếu global objects | Backup roles, schema, log và metadata cần thiết |
| Không thể tải lại backup | Artifact chỉ lưu trên host bị lỗi | Sao chép sang storage độc lập, kiểm tra quyền và retention |
| Backup chạy lâu làm đầy disk | Không giới hạn dung lượng, không theo dõi output | Ước lượng dung lượng, streaming/compression và giám sát |

## 15. Những ngộ nhận thường gặp

**“Chỉ cần tar volume là backup database an toàn.”** Tar chỉ sao chép file. Nếu database đang thay đổi, archive có thể không nhất quán. Cần dừng sạch hoặc dùng database-aware backup.

**“docker pause tương đương dừng database.”** Pause chỉ đóng băng tiến trình. Nó không yêu cầu database hoàn tất transaction, flush hay checkpoint.

**“Snapshot storage luôn nhất quán.”** Snapshot có thể chỉ crash-consistent. Cần phối hợp database và storage để bảo đảm dữ liệu, WAL và các volume liên quan đồng bộ.

**“Replica thay thế được backup.”** Lỗi logic và thao tác xóa nhầm có thể lan sang replica. Cần backup độc lập và kiểm thử restore.

**“docker compose down -v là cách dọn sau backup.”** Lệnh này có thể xóa named volume của project. Chỉ dùng khi chủ đích xóa dữ liệu, không dùng như bước kết thúc backup thông thường.

**“File backup tồn tại nghĩa là có thể phục hồi.”** Chỉ restore test mới xác nhận được archive, log, phiên bản và quy trình khôi phục hoạt động.

**“Dừng container bằng mọi cách đều giống nhau.”** Graceful stop cho database cơ hội flush và đóng file. SIGKILL hoặc timeout không đủ dài có thể khiến lần khởi động sau phải recovery và làm bản sao file-level không còn là offline backup sạch.

## 16. Checklist trước và sau backup

| Giai đoạn | Câu hỏi cần xác nhận |
| --- | --- |
| Trước backup | Engine, version và data directory đã được xác định chưa? |
| Trước backup | Data, WAL/redo log, tablespace và volume phụ đã được liệt kê chưa? |
| Trước backup | Đã chọn offline, native online backup hay DB-aware snapshot chưa? |
| Trước backup | RPO/RTO và cửa sổ downtime đã được thống nhất chưa? |
| Offline | Writer đã dừng/drain trước database chưa? |
| Offline | Database đã graceful shutdown và exit/log được kiểm tra chưa? |
| Online | Công cụ backup có hỗ trợ engine/version và loại bảng hiện tại không? |
| Snapshot | Database đã vào backup mode/checkpoint phù hợp chưa? |
| Snapshot | Các volume liên quan có snapshot đồng bộ không? |
| Sau backup | Artifact, log và checksum đã được lưu chưa? |
| Sau backup | Bản sao đã được chuyển tới storage độc lập và mã hóa chưa? |
| Sau backup | Restore test có thành công và đáp ứng RTO/RPO không? |
| Vận hành | WAL/binlog retention và lịch backup có được giám sát không? |

## Kết luận

Backup database trong container phải bảo toàn tính nhất quán giữa transaction, data files và WAL/transaction log. Nếu chấp nhận downtime, hãy dừng writer, graceful stop database với timeout đủ dài, xác nhận tiến trình đã dừng sạch rồi mới sao chép tất cả volume liên quan. Nếu cần database tiếp tục hoạt động, dùng công cụ online backup như pg_dump, pg_basebackup, mysqldump phù hợp với engine hoặc SQLite online backup API. Với storage snapshot, cần phối hợp checkpoint/backup mode của database và snapshot đồng bộ mọi volume liên quan.

Volume chỉ là nơi lưu dữ liệu; nó không tự tạo bản backup nhất quán. Hãy bảo vệ backup artifact ở storage độc lập, giữ WAL/binlog theo yêu cầu phục hồi và thường xuyên restore test. Khi chọn đúng phương pháp theo engine, downtime, RPO và RTO, nhóm vận hành có thể phục hồi database đáng tin cậy sau sự cố hoặc nâng cấp container.
