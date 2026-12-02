# Sao lưu, khôi phục và kiểm tra tính nhất quán dữ liệu

## 1. Bối cảnh và mục tiêu

Một container có thể bị dừng, xóa rồi tạo lại mà ứng dụng vẫn hoạt động như trước **nếu dữ liệu quan trọng được đặt ở nơi lưu trữ bền vững và còn nguyên vẹn**. Nhưng việc dùng Docker volume hoặc bind mount **không tự tạo bản sao lưu**. Nếu ổ đĩa hỏng, một lệnh xóa nhầm, ứng dụng ghi dữ liệu sai hoặc volume bị xóa, dữ liệu vẫn có thể mất. Với cơ sở dữ liệu đang ghi liên tục, việc nén cả thư mục dữ liệu thành file `tar.gz` cũng chưa chắc cho ra bản backup có thể khôi phục.

Một quy trình đáng tin phải trả lời được ba câu hỏi:

1. **Sao lưu cái gì, ở trạng thái nào?** Tệp cấu hình, dữ liệu volume, database, transaction log, metadata và quan hệ giữa các thành phần.
2. **Có thể khôi phục ở đâu, nhanh và mới đến mức nào?** Mục tiêu RPO/RTO, vùng lưu bản sao, thứ tự khởi động dịch vụ và quyền truy cập.
3. **Chứng minh dữ liệu sau khôi phục đúng bằng cách nào?** Kiểm tra archive và checksum, khả năng mở database, quy tắc nhất quán nghiệp vụ và chạy thử ứng dụng.

Bài thuộc chương **Dữ liệu bền vững** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, trong phạm vi kiến trúc Docker Engine, image, container, volume, BuildKit/Dockerfile, Compose, quản lý tài nguyên, bảo mật chuỗi cung ứng và xử lý sự cố khi triển khai/vận hành.

Sau khi học, bạn có thể:

- Phân biệt dữ liệu trong writable layer của container với **named volume**, **bind mount** và **tmpfs**.
- Giải thích sự khác nhau giữa **backup**, **snapshot**, **replication** và **image**.
- Chọn cơ chế nhất quán phù hợp: dừng ghi, backup logic do ứng dụng cung cấp, snapshot nhất quán hoặc backup vật lý có transaction logs.
- Sao lưu và khôi phục thử một **Docker named volume chứa tệp tĩnh** mà không chạm đến dữ liệu thật.
- Phân tích vì sao copy trực tiếp thư mục database đang hoạt động có thể tạo backup không dùng được.
- Xây kế hoạch theo RPO, RTO, backup retention, off-site storage, quyền truy cập và mã hóa.
- Kiểm tra checksum, file permissions, dữ liệu nghiệp vụ, tính toàn vẹn tham chiếu và thao tác restore.
- Thiết kế bài kiểm tra phục hồi định kỳ với bằng chứng có thể review.

## 2. Docker lưu dữ liệu ở đâu?

### 2.1 Vòng đời của dữ liệu phụ thuộc loại mount

| Nơi lưu | Đặc điểm | Còn sau khi xóa container? | Rủi ro cần xử lý |
| --- | --- | --- | --- |
| **Writable layer của container** | Lớp ghi thuộc container, do storage driver quản lý | Thường **không** còn khi container bị xóa | Không phù hợp làm nơi lưu dữ liệu phải tồn tại lâu dài |
| **Named volume** | Docker Engine quản lý tên và vùng lưu qua driver | **Có**, miễn volume chưa bị xóa và backend còn dữ liệu | Xóa volume, lỗi ổ đĩa, mất host, hỏng dữ liệu, driver lỗi |
| **Anonymous volume** | Volume có định danh do Engine tạo, không có tên do người dùng chọn | Có thể còn nhưng dễ bị bỏ quên hoặc bị dọn theo thao tác | Khó nhận diện, tự động hóa retention và restore khó hơn |
| **Bind mount** | Ánh xạ một đường dẫn trên host chạy Docker daemon | Có nếu đường dẫn host còn dữ liệu | Quyền host, sai đường dẫn, host storage, ghi/xóa từ ngoài container |
| **tmpfs mount** (Linux) | Dữ liệu trong bộ nhớ, không phải storage bền vững | **Không** giữ qua vòng đời theo cách lưu bền vững | Mất sau khi dừng/restart, không dùng cho backup dữ liệu chính |

Ở Docker Desktop, volume và Linux container filesystem có thể tồn tại trong lớp môi trường Linux/VM do Desktop quản lý. Chúng **không tự trở thành bản sao ngoài thiết bị**. Ở Docker Engine từ xa, bind mount là đường dẫn **trên host Engine**, không phải mặc nhiên là thư mục trên máy chạy Docker CLI.

Ví dụ container PostgreSQL có named volume:

```yaml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Ví dụ chỉ mô tả cách mount của PostgreSQL 17 và cơ chế secret Compose, chưa phải cấu hình production hoàn chỉnh. Tệp secret phải được tạo và quản lý an toàn ngoài source control. **Thư mục chứa database trong volume là dữ liệu bền vững, nhưng không phải backup.**

### 2.2 Sơ đồ dữ liệu và các bản sao

```mermaid
flowchart TD
    APP["Container ứng dụng"] -->|"Đọc/ghi"| VOL["Named volume hoặc bind mount"]
    VOL --> HOST["Storage trên Docker host / volume driver"]
    HOST -->|"Backup nhất quán"| BAK["Bản backup có phiên bản"]
    BAK --> OFF["Kho lưu tách biệt, có mã hóa/retention"]
    OFF -->|"Restore drill"| REST["Volume hoặc database phục hồi độc lập"]
    REST --> TEST["Kiểm tra checksum, dữ liệu, ứng dụng"]
    TEST --> EVIDENCE["Biên bản RPO/RTO và kết quả"]
```

Một đường sao lưu tốt phải tách được **nguồn đang phục vụ** khỏi **bản sao khôi phục**. Nếu cả volume gốc và file backup đều nằm trên cùng một ổ đĩa/host, hỏng ổ đĩa có thể làm mất cả hai.

### 2.3 Các thao tác Docker dễ gây hiểu nhầm

- `docker stop` và `docker rm` không tự xóa named volume đã gắn, trừ khi có thao tác xóa volume thích hợp; dữ liệu trên writable layer của container thì khác.
- `docker compose down` thường gỡ container/network của dự án nhưng **không tự xóa named volumes**; **`docker compose down --volumes` có thể xóa named volumes khai báo bởi dự án và các anonymous volumes liên quan**. Cần xem thông tin thực tế của Compose trước khi dùng.
- `docker volume rm` xóa một volume được chỉ định nếu điều kiện cho phép; `docker volume prune` có thể xóa nhiều volume không được container tham chiếu. **Không dùng các lệnh này như thao tác “dọn tệp backup”.**
- `docker commit` tạo image từ thay đổi ở filesystem container theo cơ chế hỗ trợ nhưng **không đưa nội dung mounted volumes vào image**. Nó không phải cách backup database/volume.
- `docker cp` có thể chuyển file giữa container và host, nhưng **không bảo đảm nhất quán của dữ liệu đang được ghi**. Sao chép thành công chỉ chứng minh file được chuyển, chưa chứng minh bản copy có thể phục hồi.

**Quy tắc:** image đóng gói phần mềm và cấu hình build; volume/bind mount giữ dữ liệu cần tồn tại; backup lưu một **bản phục hồi đáng tin** ở vị trí và thời điểm có chủ đích.

## 3. Backup, snapshot, replication và dữ liệu nhất quán

### 3.1 Chọn đúng khái niệm

| Cơ chế | Mục đích | Điều chưa được bảo đảm |
| --- | --- | --- |
| **Backup đầy đủ** | Có một bản dữ liệu phục hồi tại thời điểm xác định | Tính nhất quán nếu nguồn thay đổi trong lúc copy |
| **Incremental/differential backup** | Giảm dữ liệu cần sao chép so với bản nền | Phụ thuộc chain và khả năng phục hồi cả tập |
| **Storage snapshot** | Ghi lại trạng thái volume/filesystem nhanh tại một thời điểm | Không mặc nhiên nhất quán ở cấp ứng dụng hoặc giữa nhiều volume |
| **Replication** | Duy trì một/nhiều bản dữ liệu đang được cập nhật | Lệnh xóa/corruption có thể được nhân bản; không thay backup lịch sử |
| **Database logical backup** | Xuất schema/record theo ngữ nghĩa database | Không tự bao gồm toàn bộ máy chủ, user/role, file ngoài DB hoặc lịch sử WAL |
| **Physical backup + transaction logs** | Phục hồi database theo cơ chế engine, có thể hỗ trợ point-in-time recovery | Cần tính đồng bộ backup/log và công cụ/phiên bản tương thích |
| **Image registry** | Phân phối binary và các file build | Không tự lưu dữ liệu live trong named volume hoặc database bên ngoài |

Ví dụ replication PostgreSQL giúp tăng tính sẵn sàng, nhưng khi người dùng xóa nhầm bảng, thao tác đó có thể được ghi và phát sang replica. Bản sao replication đang đồng bộ **không phải lịch sử bất biến** để quay về trước khi xóa.

### 3.2 Ba cấp độ tính nhất quán

**Crash-consistent:** bản sao tương đương việc hệ thống mất điện tại một thời điểm và storage/transaction log có thể phải recovery. Snapshot block/filesystem nhất quán ở mức I/O chưa chắc phản ánh giao dịch ứng dụng hoàn tất.

**Application-consistent:** backup được tạo sau khi ứng dụng phối hợp flush dữ liệu/bộ đệm hoặc bằng API sao lưu có khả năng tạo trạng thái logic nhất quán. Phương án cụ thể tùy phần mềm.

**Business-consistent:** sau restore, các bất biến nghiệp vụ vẫn đúng: không có đơn hàng đã thanh toán nhưng không có bản ghi tương ứng, dữ liệu được đồng bộ giữa database, object storage và queue theo chính sách phục hồi.

Một backup có checksum đúng có thể chỉ là **bản sao chính xác của dữ liệu vốn đã không nhất quán**. Phải kiểm tra nhiều lớp.

### 3.3 Dữ liệu nằm trên nhiều volume hoặc dịch vụ

Một đơn hàng có thể đi qua API, database, queue, object storage và thư mục upload. Backup chỉ database tại 10:00 và file upload tại 10:30 có thể không tạo thành trạng thái nghiệp vụ tự nhất quán.

Khi dữ liệu cần đồng bộ nhiều nguồn:

1. Xác định **ranh giới nhất quán** và thứ tự commit của nghiệp vụ.
2. Ưu tiên transaction/backup do từng hệ thống hỗ trợ; hoặc triển khai cơ chế snapshot phối hợp/quiesce phù hợp.
3. Ghi checkpoint, transaction ID, log sequence number, thời điểm và phiên bản dữ liệu cho từng bản backup.
4. Thiết kế thao tác replay, deduplication, đối soát hoặc khôi phục theo thứ tự đã thử nghiệm.
5. Không coi việc “chụp cùng giờ trên đồng hồ” là bằng chứng đủ cho tính nhất quán phân tán.

## 4. Đừng nén thư mục database đang ghi rồi cho rằng đã backup

### 4.1 Lỗi thường gặp với `tar` và named volume

Một lệnh như:

```bash
docker run --rm \
  --mount type=volume,src=db_data,dst=/source,readonly \
  --mount "type=bind,src=$(pwd)/backups,dst=/backup" \
  alpine:3.21 \
  tar -czf /backup/db-data.tar.gz -C /source .
```

**Có thể tạo được tệp tar**, nhưng khi database đang ghi, những file khác nhau có thể được đọc ở những thời điểm khác nhau. Transaction log, data file, index file hoặc metadata không nhất quán với nhau. Việc mount `readonly` trong helper chỉ ngăn helper ghi vào nguồn, **không ngăn database chính tiếp tục ghi**.

Do đó, **không dùng công thức trên để backup nóng PostgreSQL, MySQL, MongoDB hoặc hệ thống dữ liệu có giao thức lưu trữ riêng** trừ khi phần mềm và storage có quy trình snapshot/backup nhất quán đã được xác minh.

Một số database có cơ chế phục hồi từ crash-consistent snapshot, nhưng điều kiện và khả năng phục hồi phải dựa trên tài liệu của engine, cách flush/freeze và cấu hình transaction logs, không phải suy đoán chỉ từ việc `tar` hoàn thành.

### 4.2 Các lựa chọn để tạo thời điểm backup nhất quán

| Nguồn dữ liệu | Cách nên cân nhắc | Đánh đổi |
| --- | --- | --- |
| Thư mục tệp ít thay đổi | Dừng tác vụ ghi, backup tệp, bật ghi lại | Có thể có thời gian gián đoạn |
| File upload còn được ghi | Dừng/điều phối ghi, lưu metadata và backup đồng bộ | Cần xác định trạng thái file đang upload |
| PostgreSQL | `pg_dump`/`pg_restore` cho backup logic; physical backup/WAL cho PITR | Backup logic và physical có phạm vi/khả năng khác nhau |
| MySQL/MariaDB | Công cụ dump/snapshot/physical backup được engine hỗ trợ | `--single-transaction` hữu ích cho transactional tables, không bao phủ mọi thao tác DDL/engine |
| SQLite | Backup API hoặc lệnh `.backup` / `VACUUM INTO` khi phù hợp | Không copy bừa file `.db` nếu đang có WAL/journal và thao tác ghi |
| Volume do storage plugin quản lý | Snapshot/backup tích hợp driver/cloud storage | Cần xem snapshot consistency, retention, region và quyền |
| Nhiều dịch vụ | Quiesce/transaction checkpoint và khôi phục phối hợp | Phức tạp hơn, cần test end-to-end |

**Docker không thay database engine quyết định dữ liệu nào tạo thành một giao dịch hợp lệ.** Docker cung cấp volume, container, network và các công cụ kết nối để vận hành quy trình backup.

### 4.3 `docker pause` không phải snapshot nhất quán

`docker pause` trên Linux đóng băng việc thực thi tiến trình theo cơ chế hỗ trợ. Nó **không mặc nhiên flush** page cache, transaction hoặc state mà ứng dụng đang giữ trong bộ nhớ xuống disk, cũng không đồng bộ nhiều database/service. Dùng pause như công cụ backup nhất quán mà không có phương pháp được chứng minh có thể tạo snapshot khó khôi phục.

Khi không có chức năng hot backup an toàn, **dừng ứng dụng và đợi shutdown hoàn tất**, sau đó sao lưu volume tĩnh là một phương án đơn giản hơn nhưng tạo downtime. Cần chọn theo RTO/RPO và đặc tính workload, không xem mọi tình huống đều phải dừng container.

## 5. Xác định RPO, RTO và phạm vi bảo vệ

### 5.1 Hai mục tiêu khác nhau

**Recovery Point Objective (RPO)** là mức mất dữ liệu tối đa theo thời gian mà tổ chức chấp nhận được. Ví dụ RPO 15 phút đòi hỏi phương án có thể đưa dữ liệu về một thời điểm không quá 15 phút trước sự cố trong các điều kiện đã xác định.

**Recovery Time Objective (RTO)** là thời gian mục tiêu để phục hồi dịch vụ sau sự cố. Nó gồm cả phát hiện, quyết định, lấy bản backup, chạy restore, kiểm tra tính đúng và cho phép phục vụ lại.

```mermaid
flowchart LR
    BP["Điểm khôi phục sẵn có"] --> I["Thời điểm sự cố"]
    I --> D["Phát hiện + quyết định"]
    D --> RS["Restore dữ liệu + khởi động dịch vụ"]
    RS --> VA["Kiểm tra nhất quán + mở tải"]
    BP -.->|"Khoảng mất dữ liệu: RPO"| I
    I -.->|"Thời gian phục hồi: RTO"| VA
```

RPO/RTO là **mục tiêu cam kết**, không tự trở thành kết quả chỉ vì cấu hình lịch backup. Cần đo trong restore drill.

### 5.2 Chọn phương án theo nhu cầu

| Workload | Ví dụ mục tiêu | Phương án cần cân nhắc |
| --- | --- | --- |
| File cấu hình ít đổi | RPO vài ngày, RTO vài giờ | Backup khi thay đổi, lưu bản có version, restore test |
| File upload ứng dụng | RPO vài giờ/phút theo nghiệp vụ | Backup định kỳ + đồng bộ metadata, kiểm tra file hoàn chỉnh |
| Database đơn giản | RPO 24 giờ, RTO vài giờ nếu chấp nhận | Logical dump định kỳ, kiểm tra và phục hồi thử |
| Database giao dịch quan trọng | RPO vài phút, RTO nghiêm ngặt | Physical backup + WAL/binlog/PITR, replica và phương án tự động hóa phù hợp |
| Dịch vụ nhiều hệ thống | RPO/RTO gắn với giao dịch | Kịch bản restore có thứ tự, checkpoint/đối soát giữa các nguồn |

Ví dụ chỉ **backup database một lần mỗi ngày** thường không đủ bảo đảm RPO 15 phút. Để giảm RPO cần thêm transaction log, backup tăng dần hoặc cơ chế được database hỗ trợ. Chỉ tăng tần suất tạo `tar` từ thư mục đang ghi không giải quyết bài toán nhất quán.

### 5.3 Lập danh mục tài sản cần bảo vệ

Trước khi chọn lệnh backup, ghi:

- Tên service, owner, mức quan trọng, RPO và RTO.
- Đường dẫn trong container gắn volume/bind mount; tên volume/driver và **host/region thực sự** chứa dữ liệu.
- Cơ sở dữ liệu, phiên bản engine, schema/migrations, user/roles và extensions.
- Các file upload, object storage, cert, khóa mã hóa, metadata queue và hệ thống ngoài Docker.
- Secret cần thiết để khôi phục, được quản lý trong kho bí mật riêng và có thể truy xuất khi xảy ra sự cố.
- Định dạng/phiên bản backup, checksum, encryption, lịch sử và retention.
- Quy trình khôi phục và tiêu chí nghiệm thu cho từng service.

Docker Compose file và Dockerfile có thể tái tạo ứng dụng, nhưng **không chứa nội dung volume đang chạy**. Muốn phục hồi hoàn chỉnh phải có cả cấu hình triển khai, đúng image digest, secret/cert cần thiết và dữ liệu.

## 6. Kiến trúc backup đáng tin: tách bản sao khỏi nguồn

### 6.1 Nguyên tắc 3-2-1 và các cải tiến

Một quy tắc tham khảo là **3-2-1**: có ít nhất ba bản dữ liệu (gồm bản gốc), trên hai loại vị trí/phương tiện khác nhau và ít nhất một bản nằm ngoài hệ thống gốc/off-site. Khi rủi ro ransomware cao, cân nhắc thêm bản **immutable/offline** hoặc tách tài khoản quản trị.

Không biến nguyên tắc thành bài toán đếm cơ học: ba file nằm cùng một ổ disk hoặc cùng credential quản trị có thể cùng bị mất. Cần xét **failure domain**:

- Host/ổ đĩa, rack, region và tài khoản cloud.
- Quyền xóa/ghi trên backup repository.
- Ransomware, mất khóa mã hóa, sai cấu hình replication.
- Thời gian giữ và khả năng truy xuất khi sự cố diện rộng.
- Bản sao offline/immutable và quy trình mở khóa khi phục hồi.

### 6.2 Một pipeline sao lưu có kiểm tra

```mermaid
flowchart TD
    DATA["Ứng dụng + named volume / DB"] --> C["Tạo điểm backup nhất quán"]
    C --> CAP["Dump / snapshot / copy có kiểm soát"]
    CAP --> VAL["Kiểm tra archive, checksum, metadata"]
    VAL --> ENC["Mã hóa và lưu off-site / immutable"]
    ENC --> MON["Theo dõi lịch backup và retention"]
    ENC --> R["Khôi phục định kỳ vào môi trường cách ly"]
    R --> TEST["Kiểm tra dữ liệu + nghiệp vụ"]
    TEST --> REC["Ghi kết quả RPO/RTO, sửa runbook"]
```

Một job sao lưu báo **exit code 0** mới chỉ là bước khởi đầu. Cần xác nhận tệp không rỗng, đầy đủ, checksum đúng, có thể giải nén và quan trọng nhất **restore được**.

### 6.3 Retention và chuỗi bản sao

Chính sách tham khảo có thể là:

- Backup mỗi ngày trong 7 ngày.
- Backup cuối tuần trong 4 tuần.
- Backup cuối tháng trong 6 tháng.
- Bản giữ dài hạn theo yêu cầu pháp lý hoặc nghiệp vụ.

Đây chỉ là **con số minh họa**, không phải chuẩn chung. Backup tăng dần/transaction logs có quan hệ phụ thuộc: xóa bản nền hoặc WAL cần thiết có thể khiến các bản sau không còn phục hồi được. Retention phải do công cụ biết **chuỗi khôi phục** quản lý, không xóa file theo tuổi một cách mù quáng.

## 7. Thực hành A: sao lưu named volume chứa dữ liệu tĩnh

**Mục tiêu:** tạo dữ liệu trong một named volume, tạm dừng ghi, sao lưu bằng `tar`, tính SHA-256 và khôi phục vào **named volume mới**, không đụng dữ liệu production.

**Điều kiện:** Docker Engine Linux containers hoạt động trên máy thử nghiệm, CLI kết nối **local Engine**, thư mục lab có quyền ghi và có thể pull `alpine:3.21`. Ví dụ lệnh dùng **POSIX shell** (Linux/macOS, Bash/sh) với `$(pwd)`; PowerShell cần cách biểu diễn đường dẫn và quoting riêng. Khi dùng **Docker context từ xa**, bind mount trong lệnh chỉ đường dẫn trên **host Engine từ xa**, không phải thư mục trên laptop. Không chạy nguyên trạng với context từ xa hoặc đường dẫn host không được xác minh.

### Bước 1 — Chuẩn bị thư mục và kiểm tra tên volume

Trong một thư mục lab riêng:

```bash
docker context show
docker version
mkdir -p ./backups
docker volume ls --filter name=backup-src-010
docker volume ls --filter name=backup-restore-010
```

Nếu đã có volume cùng tên, **dừng bài lab và chọn hai tên riêng**. Đừng xóa volume chưa xác nhận vì có thể chứa dữ liệu người khác.

### Bước 2 — Tạo dữ liệu nguồn

```bash
docker volume create backup-src-010

docker run --rm \
  --mount type=volume,src=backup-src-010,dst=/data \
  alpine:3.21 \
  sh -c 'printf "backup-lab-version-1\n" > /data/note.txt; printf "order=42\n" > /data/orders.txt'

docker volume inspect backup-src-010
```

Lệnh trên tạo hai file nhỏ trong volume qua một container tạm thời. Khi container kết thúc, **named volume vẫn tồn tại** vì không có thao tác xóa volume. Dữ liệu ở đây đã **ngừng được ghi** trước khi backup, nên ví dụ `tar` phù hợp.

Không cần truy cập trực tiếp `/var/lib/docker/volumes/...`; đường dẫn thực phụ thuộc Engine/driver và không phải API backup portable.

### Bước 3 — Sao lưu volume ở chế độ đọc

```bash
docker run --rm \
  --mount type=volume,src=backup-src-010,dst=/source,readonly \
  --mount "type=bind,src=$(pwd)/backups,dst=/backup" \
  alpine:3.21 \
  tar -czf /backup/backup-src-010.tar.gz -C /source .
```

Giải thích:

- `src=backup-src-010,dst=/source,readonly` cho helper đọc volume mà không sửa nội dung nguồn.
- Bind mount `./backups` cho phép tệp nén được ghi ra **thư mục lab phía host Engine**.
- `tar -czf` tạo gzip archive từ tập file trong `/source`.
- Đây là backup **tĩnh**, không phải mẫu an toàn cho database đang ghi.

Trước khi chạy, xác minh thư mục đích không có backup quan trọng trùng tên: `tar -czf` có thể ghi đè tệp cũ. Với hệ thống thật cần tên theo thời điểm/ID và chính sách không ghi đè bản đã chốt.

### Bước 4 — Kiểm tra archive và tạo checksum

```bash
docker run --rm \
  --mount "type=bind,src=$(pwd)/backups,dst=/backup" \
  alpine:3.21 \
  sh -c 'cd /backup && tar -tzf backup-src-010.tar.gz && sha256sum backup-src-010.tar.gz > backup-src-010.tar.gz.sha256'
```

`tar -tzf` xác minh có thể đọc phần cấu trúc nén và liệt kê file. `sha256sum` tạo fingerprint của **file backup** tại thời điểm đó.

Kiểm tra lại bằng checksum đã lưu:

```bash
docker run --rm \
  --mount "type=bind,src=$(pwd)/backups,dst=/backup,readonly" \
  alpine:3.21 \
  sh -c 'cd /backup && sha256sum -c backup-src-010.tar.gz.sha256'
```

Kết quả `OK` có nghĩa file archive hiện tại khớp checksum đã ghi. **Nếu archive đã hỏng ngay từ trước lúc tính hash**, checksum vẫn có thể khớp. SHA-256 không xác nhận trạng thái logic/DB; nó dùng để phát hiện thay đổi byte so với checksum đã lưu tin cậy.

### Bước 5 — Khôi phục vào volume khác

Tạo volume đích hoàn toàn mới:

```bash
docker volume create backup-restore-010

docker run --rm \
  --mount type=volume,src=backup-restore-010,dst=/data \
  --mount "type=bind,src=$(pwd)/backups,dst=/backup,readonly" \
  alpine:3.21 \
  tar -xzf /backup/backup-src-010.tar.gz -C /data
```

Đây là thao tác **giải nén vào volume mới** nên không xóa dữ liệu nguồn. Không đổi `backup-restore-010` thành tên volume production để thử nghiệm.

**Cảnh báo về archive không tin cậy:** giải nén archive có thể ghi đè file, tạo symlink hoặc chứa đường dẫn không mong muốn. Chỉ restore archive do bạn tạo/đã kiểm chứng, vào thư mục/volume rỗng, xem danh sách entry trước khi trích xuất. Dùng quy trình hạn chế đặc quyền, giới hạn path và kiểm soát metadata khi nhận archive từ bên ngoài.

### Bước 6 — Đối chiếu dữ liệu nguồn và dữ liệu khôi phục

```bash
docker run --rm \
  --mount type=volume,src=backup-src-010,dst=/data,readonly \
  alpine:3.21 \
  sh -c 'sha256sum /data/note.txt /data/orders.txt'

docker run --rm \
  --mount type=volume,src=backup-restore-010,dst=/data,readonly \
  alpine:3.21 \
  sh -c 'cat /data/note.txt /data/orders.txt; sha256sum /data/note.txt /data/orders.txt'
```

So sánh các hash **tương ứng cùng đường dẫn** và nội dung hiển thị; hai volume phải cho kết quả giống nhau. Đây là kiểm tra byte-level cho hai file mẫu, không thay thế kiểm tra permission/ownership, ứng dụng hay database khi khôi phục dữ liệu phức tạp.

Đối với backup thật, cần lập danh sách file, checksum, size, owner/mode, symlink, hardlink, extended attributes/ACL nếu ứng dụng cần; không mặc định công cụ `tar`/filesystem restore giữ nguyên mọi metadata trên mọi nền tảng/driver.

### Bước 7 — Dọn đúng đối tượng lab

Chỉ khi đã kiểm chứng và **chắc chắn** hai volume đều thuộc bài thực hành, có thể xóa:

```bash
docker volume rm backup-src-010 backup-restore-010
```

Lệnh xóa volume là **phá hủy dữ liệu trong hai volume đó**. Nếu muốn lưu archive để luyện restore lần nữa, giữ thư mục `./backups`. Không chạy `docker volume prune` hoặc `docker system prune` trên Engine dùng chung.

### Bước 8 — Bài học rút ra

1. Container dùng tạo dữ liệu đã bị xóa nhưng named volume vẫn có dữ liệu trước khi lệnh `volume rm` chạy.
2. Backup được lưu thành file độc lập, có checksum và có thể dùng tạo volume mới.
3. Kiểm tra archive và hash mới chỉ là một phần của kiểm chứng.
4. Trong môi trường có tiến trình ghi liên tục, phải có cơ chế tạo **bản backup nhất quán** trước khi copy.
5. Bản backup để trong thư mục cùng host chưa đáp ứng yêu cầu off-site; cần đưa ra nơi lưu độc lập và bảo vệ bằng encryption/retention.

## 8. Thực hành B: database phải được sao lưu theo ngữ nghĩa ứng dụng

### 8.1 PostgreSQL: logical dump

Với PostgreSQL, `pg_dump` tạo snapshot logic nhất quán **trong phạm vi database được dump** theo cơ chế PostgreSQL hỗ trợ, ngay cả khi ứng dụng tiếp tục hoạt động. Đây thường là lựa chọn phù hợp để sao lưu một database đơn lẻ không quá lớn hoặc để di chuyển/kiểm tra dữ liệu.

Ví dụ **giả định** có container `pg-primary`, database `appdb` và vai trò `postgres` có quyền đọc dữ liệu:

```bash
mkdir -p ./backups
docker exec --user postgres pg-primary \
  pg_dump --format=custom --dbname=appdb > ./backups/appdb.dump
```

Đây là ví dụ dùng **POSIX shell có hỗ trợ redirection binary đúng**. Dữ liệu dump đi qua stdout của `docker exec` và dấu `>` của **shell phía client** ghi vào tệp. Nếu container ở remote Engine, luồng byte vẫn đi qua kết nối CLI tới máy đang chạy lệnh, không tự lưu vào volume database.

**Lưu ý với Windows PowerShell 5.1:** redirection `>` của native command có thể chuyển đổi encoding và làm hỏng tệp backup nhị phân. Không chạy nguyên dòng dump binary bằng cơ chế redirection này; dùng môi trường shell/runner truyền byte an toàn, hoặc cho công cụ ghi ra file trong container rồi chuyển file nhị phân bằng `docker cp` theo quy trình được kiểm soát.

Điều kiện:

- Tên container/database/user có thật.
- Có quyền truy cập PostgreSQL và phiên bản `pg_dump` phù hợp với server.
- Filesystem client còn dung lượng và quyền ghi.
- Credential được cấp an toàn; không đưa password vào lệnh/log hoặc source.
- Kết quả dump được kiểm tra exit status và lưu lại trong kho backup an toàn.

`pg_dump` **không tự bao gồm** toàn bộ đối tượng cluster-global như một số role/tablespace, mọi database khác, file upload ngoài DB hoặc phương án PITR. Đối với những dữ liệu đó cần backup bổ sung, ví dụ global objects bằng `pg_dumpall --globals-only` theo quy trình phù hợp và/or physical backup + WAL.

### 8.2 Khôi phục vào PostgreSQL thử nghiệm độc lập

Giả định đã chuẩn bị một **PostgreSQL test instance** riêng có container `pg-restore-test` và database `appdb` rỗng, user có quyền tạo schema/object. Có thể dùng:

```bash
docker exec -i --user postgres pg-restore-test \
  pg_restore --dbname=appdb --no-owner --no-acl --exit-on-error \
  < ./backups/appdb.dump
```

`pg_restore` đọc custom dump từ stdin khi không chỉ định tệp input, phù hợp với stream binary trong POSIX shell. Không dùng ví dụ này để restore đè vào database production hoặc database đã có dữ liệu: có thể xảy ra lỗi object trùng, data collision hay thay đổi không mong muốn.

Sau restore, kiểm tra:

- `pg_restore` kết thúc thành công, không bỏ qua lỗi.
- Schema/tables/sequences, extensions và quyền ứng dụng phù hợp.
- Số lượng record, foreign keys, unique constraints và các invariants quan trọng.
- Ứng dụng thử nghiệm kết nối được, thực hiện các thao tác đọc/ghi mô phỏng có kiểm soát.
- Phiên bản database, collation, timezone, locale và plugin phù hợp.
- Backup thực sự chứa dữ liệu ở recovery point mong muốn.

Khi cần phục hồi nhiều database, cluster globals hoặc **PITR**, dùng quy trình PostgreSQL chuyên dụng phù hợp; một file dump duy nhất không đủ.

### 8.3 PostgreSQL physical backup, WAL và PITR

Với hệ thống giao dịch cần RPO ngắn, có thể cần:

1. Physical base backup nhất quán do PostgreSQL hỗ trợ.
2. **WAL archiving/streaming** để khôi phục trạng thái đến một mốc thời gian hoặc transaction phù hợp.
3. Lưu bản base backup và chuỗi WAL cần thiết trong kho có retention/replication hợp lệ.
4. Công cụ/phiên bản phục hồi được kiểm thử, xác minh timeline/recovery target.
5. Quy trình failover/switchover tách biệt với backup để bảo đảm cả RPO và RTO.

Không “copy thô” `PGDATA` của server đang ghi nếu không có phương pháp phối hợp của PostgreSQL. Công cụ kiểm tra physical backup (chẳng hạn `pg_verifybackup` khi áp dụng) giúp xác minh cấu trúc/các file theo backup manifest, nhưng **không thay thế** restore drill hoặc kiểm tra logic nghiệp vụ.

### 8.4 MySQL, SQLite và những hệ dữ liệu khác

**MySQL/MariaDB:** dùng công cụ dump/physical backup phù hợp với storage engine và phiên bản. Với InnoDB, một số công cụ hỗ trợ snapshot transaction như `--single-transaction`, nhưng DDL đồng thời, nontransactional tables và binary log/PITR cần xử lý riêng.

**SQLite:** database có thể đi kèm journal/WAL. Khi ứng dụng đang chạy, nên dùng **SQLite backup API**, `sqlite3 .backup` hoặc `VACUUM INTO` theo khả năng/phiên bản và quy trình được kiểm tra. Không sao chép riêng file `.db` rồi bỏ `-wal`/`-shm` tùy tiện.

**Search index/cache/queue:** không phải mọi dữ liệu đều cần backup. Nếu có thể tái tạo từ nguồn tin cậy, có thể xây lại có kiểm soát; nhưng message chưa xử lý, state duy nhất hoặc checkpoint quan trọng vẫn cần được bảo vệ theo thiết kế.

## 9. Kiểm tra tính toàn vẹn ở ba cấp độ

### 9.1 Cấp file và archive

Các phép kiểm tra:

- Tệp backup tồn tại, size hợp lý, không rỗng bất thường.
- Công cụ giải nén/đọc archive không báo lỗi.
- Checksum SHA-256 hoặc cơ chế integrity của backup tool khớp.
- Danh sách path và metadata quan trọng được ghi nhận.
- Tệp được copy đủ và không bị cắt giữa chừng do hết dung lượng/mất kết nối.

**Checksum đúng ≠ dữ liệu nghiệp vụ đúng.** Nếu lỗi logic đã có trong bản nguồn, checksum chỉ xác nhận các byte đã lưu không thay đổi so với bản được hash.

### 9.2 Cấp database và filesystem

Sau restore:

- Chạy kiểm tra consistency/integrity do database engine hỗ trợ.
- Kiểm tra schema migration version, ràng buộc khóa chính/khóa ngoại, index và sequence.
- Kiểm tra ownership, ACL, permission, SELinux context hoặc metadata filesystem nếu ứng dụng phụ thuộc.
- Đối chiếu logical row counts hoặc các giá trị tổng hợp theo recovery point; hiểu rằng database đang ghi có thể khác số ở thời điểm kiểm tra.
- Xác minh database khởi động không gặp lỗi recovery log/WAL hoặc corruption.
- Kiểm tra các file ngoài database có cùng phiên bản/đúng quan hệ với record.

Một lệnh như `SELECT COUNT(*)` trên bảng lớn có thể tốn tài nguyên và chưa đủ phát hiện corruption. Chọn tập kiểm tra có ý nghĩa, đủ nhẹ với môi trường restore.

### 9.3 Cấp ứng dụng và nghiệp vụ

Ví dụ với hệ thống đặt hàng:

1. Ứng dụng test khởi động bằng image/version tương thích với schema backup.
2. Truy vấn đơn hàng đại diện và các trạng thái thanh toán.
3. Đối chiếu record với file hóa đơn/receipt trong object storage hoặc volume.
4. Kiểm tra dữ liệu nhạy cảm được giải mã đúng khi có khóa hợp lệ.
5. Không phát sinh gửi email, charge thanh toán hoặc gọi external API thật từ môi trường restore.
6. Kết quả phù hợp recovery point và mức dữ liệu có thể mất (RPO) đã cam kết.

Một restore drill thành công phải thử đủ luồng trọng yếu của ứng dụng, không chỉ việc tệp `tar.gz` giải nén không lỗi.

## 10. Docker Compose và vòng đời khi khôi phục

### 10.1 Giữ volume sau khi tạo lại container

```yaml
services:
  app:
    image: registry.example.com/team/app:1.0
    volumes:
      - app_data:/var/lib/app

volumes:
  app_data:
```

Ví dụ dùng image placeholder. Với Compose, **tên volume thực tế** có thể được đặt theo tên project (ví dụ prefix project) trừ khi cấu hình `name:` hoặc `external: true`. Vì vậy `docker volume ls` và `docker compose config` cần được kiểm tra trước khi chọn volume để backup/restore.

`docker compose up -d --force-recreate` có thể tạo lại container mà vẫn sử dụng named volume cũ. Trong khi đó, `docker compose down --volumes` có thể xóa named volume, gây mất dữ liệu nếu chưa backup. Không coi `down --volumes` là bước vệ sinh an toàn cho stack stateful.

### 10.2 Khôi phục theo thứ tự

Một runbook ví dụ:

1. Dừng/điều phối ghi vào service stateful theo cơ chế ứng dụng.
2. Xác nhận và lưu snapshot/bản backup cuối của trạng thái hiện tại **nếu cần phục vụ điều tra**.
3. Tạo **volume mới** hoặc storage đích riêng cho việc restore; tránh đè lên volume production khi chưa duyệt.
4. Kiểm tra checksum và quyền truy cập file backup.
5. Restore bằng công cụ phù hợp (tar cho file tĩnh, pg_restore/physical recovery cho DB).
6. Xác minh dữ liệu, quyền, trạng thái DB và transaction logs.
7. Cập nhật cấu hình Compose/mount hoặc đường dẫn dữ liệu trỏ tới volume đã phục hồi.
8. Khởi động dependencies, database, ứng dụng theo thứ tự và readiness thực tế.
9. Chạy smoke tests/đối soát nghiệp vụ; sau khi đạt mới cho phép nhận traffic/queue mới.
10. Ghi lại thời gian, recovery point, version/digest và quyết định cutover.

Không chuyển hướng cả production sang volume khôi phục chỉ dựa trên việc container hiển thị `running`. Nếu cần chuyển dữ liệu giữa các host, phải kiểm tra volume driver, ownership, network và storage backend; named volume thuộc một Engine/driver có thể **không tự có mặt** trên Engine khác.

### 10.3 Không nhầm restart policy với phục hồi dữ liệu

`restart: always` hoặc `unless-stopped` trong Compose giúp xử lý vòng đời container khi tiến trình kết thúc theo điều kiện chính sách. Chúng **không** tạo snapshot, kiểm tra consistency, bảo đảm volume còn hay tự khôi phục database từ backup nếu data file hỏng.

Trong sự cố data corruption, restart liên tục thậm chí có thể làm tình trạng tệ hơn hoặc che mất bằng chứng. Cần dừng loop theo quy trình sự cố và phục hồi từ nguồn đã được xác minh.

## 11. Snapshot volume, tính nhất quán và nhiều backend

### 11.1 Snapshot có thể gần như tức thời nhưng chưa đủ

Một số driver hoặc cloud block storage hỗ trợ snapshot ở lớp filesystem/block. Snapshots có thể nhanh và hữu ích cho dữ liệu lớn, nhưng:

- Snapshot có thể chỉ **crash-consistent**, chưa được database engine xác nhận.
- Có thể cần flush/quiesce và phối hợp checkpoint/transaction logs.
- Snapshot nhiều volume riêng lẻ không mặc nhiên tạo một **consistency group**.
- Snapshot cùng vùng/tenant với nguồn có thể không đáp ứng yêu cầu off-site.
- Snapshot dựa trên block-level không bảo đảm khôi phục đúng application version/schema.
- Quy trình restore phải được thử trên host/cluster độc lập theo yêu cầu.

Không copy và paste lệnh snapshot giữa AWS EBS, Azure Disk, GCP Persistent Disk, ZFS, LVM hay volume plugin khác mà không kiểm tra tính tương thích của nền tảng.

### 11.2 Backup volume dùng driver ngoài

Một named volume không nhất thiết lưu tại thư mục `/var/lib/docker/volumes` của host. Nó có thể được cung cấp bởi NFS, cloud storage, SAN hoặc plugin. Trong các trường hợp này:

- Backend có thể có API snapshot/backup riêng đáng tin hơn `tar` từ helper.
- Truy cập mount có thể yêu cầu credential, network hoặc quyền truy cập cụ thể.
- Đồng bộ dữ liệu và metadata có thể có đặc tính riêng theo driver.
- Snapshot/restore được quản lý khác với xóa container/volume name tại Docker Engine.

Hãy ghi rõ **volume driver, storage endpoint, nơi lưu, tài khoản** và recovery workflow cho từng loại backend.

### 11.3 File permissions và identity

Khi restore vào một container chạy non-root, file cần có UID/GID và quyền phù hợp. Ví dụ một app chạy `USER 10001:10001` có thể không đọc được file restore còn thuộc `root` hoặc thư mục chỉ cho phép nhóm khác truy cập.

Không giải quyết bằng cách đổi toàn bộ file thành mode 777. Kiểm tra owner/mode, ACL, SELinux/AppArmor và mounts; điều chỉnh tối thiểu theo cách ứng dụng được phép. Bản backup ở host/remote có thể được tạo với UID khác; cần kế hoạch ánh xạ identity nếu di chuyển qua môi trường.

## 12. Bảo mật bản backup và bí mật phục hồi

Bản backup có thể chứa **toàn bộ dữ liệu nhạy cảm của ứng dụng** dù được lưu dưới dạng tar/dump không có tên dễ đoán. Vì vậy:

- **Mã hóa khi truyền và khi lưu** bằng công cụ/KMS được tổ chức quản lý.
- **Khóa mã hóa tách khỏi backup** và có cơ chế khôi phục/luân chuyển khóa; mất khóa có thể tương đương mất dữ liệu.
- **Quyền tối thiểu:** tài khoản backup chỉ cần đọc nguồn và ghi vào đích thích hợp; quyền xóa backup phải được hạn chế hơn.
- **Chống sửa/xóa:** immutable retention, object lock hoặc bản offline/air-gapped khi phù hợp.
- **Không đưa secrets vào image/CI logs:** dùng Docker/Compose secrets, secret manager hoặc cơ chế runtime được phê duyệt.
- **Không chia sẻ dump ra kênh không an toàn:** file SQL/dump có thể chứa password hash, token, thông tin khách hàng hoặc PII.
- **Audit:** lưu người/yêu cầu/phiên bản backup, thời điểm, kết quả và hành động truy cập.
- **Test restore cách ly:** ngăn ứng dụng phục hồi gửi email thật, ghi đè dữ liệu production hoặc sử dụng credential quá quyền.
- **Xóa bản hết hạn đúng chính sách:** bảo vệ privacy và giới hạn lưu dữ liệu, không giữ bản backup vô thời hạn ngoài yêu cầu.

Dữ liệu backup ở một tài khoản cloud có cùng credential toàn quyền xóa với hệ thống production vẫn dễ bị phá bởi credential compromise. Cần xem xét failure domain về **quyền truy cập** chứ không chỉ vị trí địa lý.

## 13. Theo dõi backup và khôi phục trong vận hành

### 13.1 Các metric cần có

| Metric hoặc tín hiệu | Ý nghĩa | Hành động khi bất thường |
| --- | --- | --- |
| Thời gian từ backup thành công gần nhất | Có trễ lịch backup không | Cảnh báo khi vượt RPO/buffer cho phép |
| Thời lượng backup | Có tăng vượt cửa sổ vận hành | Xem I/O, CPU, mạng, database và storage |
| Kích thước backup | Có bất thường giảm về 0 hoặc phình nhanh | Kiểm tra job sai, dữ liệu nguồn hoặc retention |
| Lỗi upload/mã hóa/checksum | Bản backup có hoàn chỉnh không | Không đánh dấu thành công khi thiếu bước |
| Khả năng đọc/tải lại backup | Kho backup có sẵn không | Kiểm tra quyền, retention, network, KMS |
| Restore drill success rate | Có thể khôi phục bằng các bản đã lưu không | Điều tra bản backup/phiên bản và runbook |
| Restore duration | RTO thực tế đang là bao nhiêu | Cải thiện parallelism, restore strategy, hạ tầng |
| Recovery point được restore | RPO thực tế là bao nhiêu | Kiểm tra lịch full/incremental/log |
| DB integrity/app smoke test | Dữ liệu có được sử dụng đúng không | Không chuyển traffic khi chưa đạt |

Một dashboard chỉ hiển thị “backup job succeeded” mà không biết lần restore gần nhất thành công khi nào là chưa đủ. Hãy lên lịch thử khôi phục và ghi lại bằng chứng.

### 13.2 Backup cần cả thông tin vận hành kèm theo

Mỗi bản backup nên có một record:

```yaml
backup_id: example-2026-11-30T020000Z
workload: orders-db
source_environment: production
source_engine: docker-host-a
source_database_engine: postgresql
backup_kind: logical-dump
application_version: "1.4.2"
database_version: "17.x"
started_at_utc: "2026-11-30T02:00:00Z"
completed_at_utc: "2026-11-30T02:03:42Z"
recovery_point_utc: "2026-11-30T02:00:00Z"
checksum_algorithm: sha256
checksum: "<gia-tri-duoc-ghi-nhan-thuc-te>"
encrypted: true
storage_location: "<kho-backup-duoc-phe-duyet>"
restore_test_status: pending
```

Đây là **schema minh họa**, không phải định dạng chuẩn bắt buộc. Mốc `recovery_point_utc` phải được xác định theo đặc tính backup/tool; không tự mặc định thời điểm bắt đầu job chính là recovery point. `database_version` và digest/image version cần được ghi chính xác khi vận hành thật.

### 13.3 Runbook phải có người chịu trách nhiệm

Tối thiểu xác định:

- Ai sở hữu nguồn dữ liệu và quyết định bắt đầu khôi phục.
- Ai được phép xem/download/decrypt backup.
- Ai cấp key/credentials khi primary environment không còn.
- Ai chặn traffic/ghi mới trong quá trình restore.
- Ai xác nhận data integrity và mở hệ thống trở lại.
- Ai lập biên bản RPO/RTO thực tế, hậu kiểm và cải tiến.

Đừng phụ thuộc vào một máy tính cá nhân hay một người giữ khóa duy nhất để phục hồi sản phẩm quan trọng.

## 14. Sự cố thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách chẩn đoán/khắc phục |
| --- | --- | --- |
| Container được tạo lại nhưng dữ liệu biến mất | Dữ liệu nằm trong writable layer, anonymous volume khác hoặc mount sai | `docker inspect` mounts, `docker volume ls`, Compose project/volume name |
| `docker compose down --volumes` làm mất dữ liệu | Named volume bị xóa theo thao tác | Khôi phục từ bản backup; bảo vệ runbook và quyền thao tác |
| Có file tar nhưng restore database lỗi | Backup từ data directory đang ghi, transaction/WAL không nhất quán | Dùng DB-native backup hoặc snapshot nhất quán theo engine |
| Backup có SHA-256 đúng nhưng app không chạy | Lỗi logic/schema/permissions hoặc backup dữ liệu sai thời điểm | Restore drill, schema/integrity checks và app smoke tests |
| Volume sao lưu ở host A không thấy trên host B | Named volume thuộc driver/backend khác, không tự được chuyển | Kiểm tra volume driver và vận chuyển/restore artifact đúng |
| Backup lên lịch thành công nhưng file 0 byte | Shell pipeline không kiểm tra exit status, hết disk hoặc auth lỗi | Check size, return code, archive validation và alert |
| File dump bị hỏng khi lấy trên Windows | Chuyển đổi binary trong PowerShell 5.1 redirection | Dùng binary-safe transfer/copy hoặc POSIX runner |
| Database mở được nhưng thiếu roles/permissions | Logical dump chỉ có DB, thiếu cluster globals hoặc ownership | Backup/restore globals và các quyền cần thiết |
| Database phục hồi tới sai thời điểm | Thiếu WAL/binlog hoặc metadata recovery target | Kiểm tra full + log chain, point-in-time restore test |
| Restore data nhưng không đủ file upload | Backup DB và object files không đồng bộ | Thiết kế consistency point, metadata/transaction correlation |
| Backup và source cùng bị mất | Cùng host/ổ đĩa/quyền quản trị | Tách off-site/immutable/credentials và thử disaster recovery |
| Restore vào image mới bị schema mismatch | App version/schema migration khác backup | Pin runtime image/digest tương thích, chạy migration có kiểm soát |
| App non-root không đọc được file restore | UID/GID/ACL/SELinux không phù hợp | So ownership và mount permissions, điều chỉnh tối thiểu |
| Archive không giải nén được hoặc CRC lỗi | File hỏng, truyền thiếu, thiếu dung lượng | So SHA-256 và log tải, lấy bản khác |
| Restore chậm vượt RTO | Backup quá lớn, network yếu, CPU/I/O giới hạn | Đo end-to-end, chọn format/parallel restore/snapshot thích hợp |
| Volume bị xóa nhưng docker image vẫn còn | Image không chứa dữ liệu mounted volume | Khôi phục từ backup, không kỳ vọng `docker pull` tái tạo dữ liệu |
| Backup không thể giải mã | Mất key/credential, thay đổi KMS/quyền | Phương án escrow/rotation/DR cho khóa và quyền |
| Healthcheck xanh nhưng record mất | Healthcheck không chứng minh tính đúng dữ liệu | Kiểm tra business invariants và thử truy vấn đại diện |
| `docker volume prune` xóa volume cần phục hồi | Volume không được container tham chiếu tại thời điểm prune | Hạn chế prune trên production, đánh dấu/giữ volume bằng quy trình quản trị |

### 14.1 Sơ đồ điều tra khi backup không dùng được

```mermaid
flowchart TD
    FAIL["Restore thất bại"] --> FILE{"Archive/file có đọc được?"}
    FILE -->|"Không"| TRAN["Kiểm checksum, transport, storage, bản sao khác"]
    FILE -->|"Có"| TOOL{"Đúng công cụ và version?"}
    TOOL -->|"Không"| VER["Dùng runtime/DB tool tương thích"]
    TOOL -->|"Có"| CONS{"Database/filesystem nhất quán?"}
    CONS -->|"Không"| LOG["Kiểm snapshot, WAL, backup chain và chọn recovery point"]
    CONS -->|"Có"| APP{"App test và quyền hợp lệ?"}
    APP -->|"Không"| FIX["Kiểm permissions, schema, deps và dữ liệu ngoài DB"]
    APP -->|"Có"| PASS["Ghi RPO/RTO, nghiệm thu"]
```

Khi gặp sự cố cần giữ bằng chứng, tránh chạy lệnh cleanup hoặc restore đè lên volume nguồn ngay lập tức. Chụp metadata liên quan, xác định bản backup đã biết tốt và tạo môi trường khôi phục riêng nếu hạ tầng cho phép.

## 15. Tình huống thực tế: phục hồi dịch vụ có API, PostgreSQL và file upload

Giả sử hệ thống xử lý hóa đơn gồm ba thành phần:

1. API container đóng gói bằng Dockerfile và chạy với image digest `api@sha256:...`.
2. PostgreSQL giữ thông tin khách hàng, hóa đơn, trạng thái giao dịch trong named volume.
3. File upload/PDF giữ trong object storage hoặc named volume riêng.

Khi một bản triển khai lỗi làm ghi sai metadata, cần quyết định:

- Có thể rollback **code** nhưng giữ nguyên schema/dữ liệu không?
- Có phải phục hồi database về thời điểm trước giao dịch lỗi không?
- Những file upload tạo sau recovery point sẽ bị mồ côi nếu database rollback?
- Các invoice đã gửi email/xuất PDF có thể bị gửi lại hoặc trùng số không?
- API image version nào tương thích với schema phục hồi?
- Ai cho phép mở lại luồng tạo hóa đơn mới?

### 15.1 Kịch bản phục hồi có kiểm soát

**Trước sự cố:** tổ chức giữ logical dump hoặc physical base backup + WAL, backup file upload, cùng bản ghi recovery point và digest image; đã test restore định kỳ.

**Khi xảy ra sự cố:**

1. Dừng nhận thao tác ghi mới và ghi nhận thời điểm phát hiện.
2. Xác định recovery point mục tiêu và các tác động nghiệp vụ sẽ mất nếu quay lại thời điểm đó.
3. Restore database **trong môi trường cách ly** bằng phương án đúng engine.
4. Phục hồi/đối soát file upload tương ứng, không dùng đồng hồ làm căn cứ duy nhất.
5. Xác minh ràng buộc, hóa đơn, thanh toán, số thứ tự và dữ liệu ngoài database.
6. Dùng ứng dụng từ image digest/schema tương thích để smoke test.
7. Đánh giá RPO/RTO thực tế, được owner phê duyệt trước khi cutover.
8. Mở dịch vụ lại theo quy trình, giám sát và đối soát các giao dịch trễ/trùng.

**Không chỉ chạy `docker compose down && docker compose up -d` rồi gọi đó là phục hồi dữ liệu.** Khởi động lại ứng dụng là bước về process lifecycle, không đảm bảo bản ghi hợp lệ đã được lấy lại.

### 15.2 Nếu mất toàn bộ host Docker

Để phục hồi trên host khác cần:

- Image phát hành còn pull được từ registry theo digest và có platform phù hợp.
- Compose/deployment config được version control và secret/config có thể lấy lại an toàn.
- Named volume mới được provision đúng driver/storage class.
- Bản backup đã mã hóa được tải và giải mã với quyền hợp lệ.
- Dữ liệu restore đúng định dạng/phiên bản ứng dụng.
- DNS, firewall, published ports, kết nối external DB/queue và monitoring được cập nhật.
- RPO/RTO và kết quả nghiệp vụ được xác nhận sau khi khởi động.

Một backup chỉ nằm trong `./backups` trên host đã mất không giúp khôi phục host khác; chính vì vậy cần kho backup ngoài failure domain của nguồn.

## 16. Checklist trước khi chấp nhận quy trình backup

### Trước khi bật lịch backup

- [ ] Xác định mọi nơi dữ liệu được ghi: writable layer, named volume, bind mount, database, object storage và dịch vụ bên ngoài.
- [ ] Xác định RPO/RTO và owner cho mỗi workload.
- [ ] Chọn cơ chế backup nhất quán với ứng dụng, không sao chép nóng tùy tiện database files.
- [ ] Ghi version database, Docker image digest, schema, tool backup và các dependency.
- [ ] Có retention theo full/incremental/log chain và yêu cầu pháp lý.
- [ ] Backup nằm ngoài failure domain và có bản chống sửa/xóa theo rủi ro.
- [ ] Quyền/credential và khóa mã hóa có phương án khôi phục.
- [ ] Kiểm tra exit code, kích thước, checksum, dữ liệu/metadata quan trọng.
- [ ] Có runbook và môi trường restore cách ly, không đè production.
- [ ] Lên lịch restore drill và alert khi không đạt.

### Sau mỗi lần sao lưu

- [ ] Job hoàn thành không có lỗi bị nuốt và file/manifest backup đầy đủ.
- [ ] Recovery point và phiên bản nguồn được ghi nhận chính xác.
- [ ] Backup có checksum/integrity manifest được lưu an toàn.
- [ ] Tệp đã được upload đến kho ngoài nguồn, với encryption và retention.
- [ ] Bản sao còn truy cập được bằng quy trình/credential được cho phép.
- [ ] Không có backup đang trong trạng thái lỗi nhưng dashboard báo thành công.
- [ ] Không xóa bản nền/WAL cần cho các bản tăng dần còn hiệu lực.

### Sau restore drill

- [ ] Restore vào tài nguyên tách biệt, đúng version và quyền.
- [ ] Kiểm tra file/archive, schema/constraints, ứng dụng và các dữ liệu liên quan.
- [ ] Không có tác dụng phụ tới production: email, thanh toán, queue và network.
- [ ] RPO/RTO đo được đáp ứng mục tiêu hoặc có phương án sửa.
- [ ] Biên bản, logs và lỗi được lưu lại; người có thẩm quyền phê duyệt.
- [ ] Runbook đã được cập nhật theo những gì thực sự xảy ra, không chỉ lý thuyết.

## 17. Câu hỏi tự kiểm tra

1. **Named volume có phải backup không?** Không. Nó lưu dữ liệu ngoài writable layer container nhưng vẫn có thể bị xóa, hỏng hoặc mất cùng host/storage.
2. **`docker commit` có lưu nội dung mounted volume không?** Không. Image không chứa dữ liệu mounted volumes theo cách đó.
3. **Vì sao `docker compose down --volumes` nguy hiểm với database?** Nó có thể xóa named volume dùng giữ dữ liệu.
4. **Mount volume read-only rồi `tar` khi PostgreSQL đang ghi đã đảm bảo nhất quán chưa?** Chưa. Database vẫn có thể thay đổi data/WAL trong lúc đọc.
5. **Khác biệt giữa crash-consistent và application-consistent là gì?** Một bên tương đương trạng thái sau mất điện, bên kia có phối hợp hoặc cơ chế backup của ứng dụng để đảm bảo logic thích hợp.
6. **Replication có thay thế backup theo thời gian không?** Không. Lỗi/xóa dữ liệu có thể được replication sang bản sao.
7. **RPO 15 phút có được bảo đảm chỉ nhờ dump mỗi đêm không?** Không. Cần chiến lược backup/log đáp ứng được thời gian đó.
8. **RTO có chỉ tính thời gian giải nén file không?** Không. Nó gồm phát hiện, quyết định, phục hồi, kiểm tra và mở lại dịch vụ.
9. **Vì sao SHA-256 khớp chưa chứng minh dữ liệu đúng?** Hash xác nhận các byte không khác so với fingerprint đã lưu, không đảm bảo transaction/schema/business consistency.
10. **Tại sao phải restore vào volume khác trong bài lab?** Để kiểm chứng không phá nguồn, có thể so sánh và thử lại.
11. **`pg_dump` có bao gồm mọi role và mọi database trong cluster không?** Không mặc định; phải có bước riêng cho globals và các đối tượng ngoài phạm vi dump.
12. **Khi nào cần WAL/PITR?** Khi phải phục hồi database về mốc thời gian chi tiết và RPO ngắn theo khả năng engine.
13. **Vì sao PowerShell 5.1 redirection có thể gây vấn đề với dump nhị phân?** Nó có thể xử lý output native như text/encoding thay vì bảo toàn byte stream.
14. **Một backup trên cùng disk với volume gốc đã đủ an toàn chưa?** Chưa. Hỏng disk/host có thể làm mất cả hai.
15. **Restore có thể thành công nhưng API vẫn lỗi vì sao?** Schema migration, quyền filesystem, secret, external dependencies, file ngoài DB hoặc version ứng dụng không phù hợp.
16. **Cần lưu gì để phục hồi ở host mới?** Backup, deployment config, image digest, secrets/keys, storage driver và runbook đã kiểm thử.
17. **Snapshot block-level có chắc nhất quán giữa database và file upload không?** Không. Cần phương pháp phối hợp/checkpoint/đối soát tương ứng.
18. **Vì sao không xóa các bản backup cũ chỉ theo tuổi file?** Có thể làm hỏng incremental/WAL chain hoặc vi phạm rollback/legal-hold requirements.
19. **Restore drill có giá trị gì so với chỉ xem backup job báo success?** Nó chứng minh quá trình lấy bản backup, phục hồi, kiểm tra và khởi động ứng dụng có thể thực hiện trong mục tiêu thực tế.
20. **Nếu image registry còn nhưng volume mất, có thể phục hồi dữ liệu chỉ bằng `docker pull` không?** Không. Image là artifact phần mềm; cần bản backup dữ liệu thích hợp.

**Ghi nhớ:** Docker volume và bind mount giúp **tách dữ liệu khỏi vòng đời container**, nhưng **không phải backup**. Một chiến lược bền vững cần **bản sao nhất quán theo ứng dụng, lưu ngoài failure domain, có kiểm tra integrity và khôi phục thử thường xuyên**. Chỉ khi đã đo được RPO/RTO và xác nhận dữ liệu/ứng dụng chạy đúng sau restore, bạn mới có cơ sở tin rằng hệ thống thật sự có thể phục hồi khi gặp sự cố.

