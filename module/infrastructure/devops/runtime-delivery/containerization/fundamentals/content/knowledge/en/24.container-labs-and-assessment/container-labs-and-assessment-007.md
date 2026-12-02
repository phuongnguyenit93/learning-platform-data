# Lab lưu dữ liệu bằng named volume và phục hồi sang container thay thế

## Bối cảnh và mục tiêu

Container có vòng đời ngắn. Khi cập nhật image, thay cấu hình, scale service hoặc container gặp lỗi, người vận hành thường xóa container cũ và tạo container mới. Writable layer của container gắn với vòng đời container đó; dữ liệu ghi trực tiếp vào layer có thể mất khi container bị xóa.

Dữ liệu cần tồn tại qua lần thay container phải được đặt ở storage có vòng đời độc lập, chẳng hạn Docker named volume. Named volume do Docker quản lý và có thể được gắn vào nhiều container theo từng thời điểm. Khi container cũ bị xóa, volume vẫn tồn tại nếu không có thao tác xóa volume; container thay thế có thể gắn lại volume đó để tiếp tục sử dụng dữ liệu.

Trong bài lab này, người học sẽ dùng PostgreSQL để tạo một database trong named volume, ghi dữ liệu, dừng và xóa container ban đầu, sau đó tạo container thay thế gắn cùng volume và xác minh dữ liệu vẫn còn. Phần mở rộng sẽ tạo logical backup và phục hồi sang một named volume mới để phân biệt việc giữ volume qua vòng đời container với khả năng khôi phục sau khi volume bị mất hoặc hỏng.

Bài học thuộc chương **Bài thực hành tổng hợp và đánh giá năng lực nền tảng** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Giải thích vì sao dữ liệu trong writable layer không phù hợp để lưu dữ liệu cần tồn tại lâu dài.
- Tạo, inspect, gắn và quản lý Docker named volume.
- Chạy container PostgreSQL với dữ liệu nằm trong volume.
- Tạo dữ liệu và xác minh mount point thực tế.
- Thay container mà vẫn giữ dữ liệu bằng cách gắn lại cùng volume.
- Phân biệt container identity với volume identity.
- Nhận biết các thao tác có thể xóa volume và gây mất dữ liệu.
- Tạo logical backup và phục hồi sang volume mới.
- Kiểm tra quyền truy cập, tính nhất quán và khả năng đọc dữ liệu sau restore.
- Thiết kế quy trình cleanup lab an toàn.

## Mô hình dữ liệu và vòng đời

### Writable layer thuộc về container

Khi tạo container, runtime tạo một writable layer cho những thay đổi phát sinh trong filesystem của container. Nếu ứng dụng ghi database file, upload hoặc dữ liệu cần giữ vào đường dẫn chỉ nằm trong writable layer, dữ liệu đó gắn với container cụ thể.

Khi container bị xóa, writable layer bị loại bỏ theo vòng đời container. Tạo container mới từ cùng image không khôi phục layer cũ.

### Named volume có vòng đời độc lập

Named volume được Docker quản lý riêng:

    Docker Engine
       |
       +-- Container db-v1
       |      |
       |      +-- mount: app-data -> /var/lib/postgresql/data
       |
       +-- Named volume: app-data
              |
              +-- database files
              +-- tables and indexes
              +-- transaction metadata

Khi db-v1 bị xóa, volume app-data vẫn tồn tại. Container db-v2 có thể gắn volume đó vào cùng đường dẫn dữ liệu để đọc và ghi database đã có.

### Container thay thế không phải bản sao container cũ

Container mới có container ID, writable layer và trạng thái runtime mới. Nó chỉ tiếp tục dùng dữ liệu cũ nếu được gắn đúng volume, đúng mount destination và đúng phiên bản ứng dụng tương thích với định dạng dữ liệu.

Các thành phần có vòng đời khác nhau:

| Thành phần | Vòng đời | Vai trò |
|---|---|---|
| Image | Tồn tại theo image store/registry | Mẫu filesystem và metadata để tạo container |
| Container | Tồn tại từ create đến remove | Process, cấu hình và writable layer của một instance |
| Named volume | Độc lập với container | Dữ liệu cần giữ qua lần thay container |
| Bind mount | Gắn một đường dẫn host vào container | Dữ liệu nằm tại đường dẫn do host quản lý |
| Backup | Theo chính sách lưu trữ riêng | Khôi phục khi volume bị xóa, hỏng hoặc cần chuyển môi trường |

Named volume giúp giữ dữ liệu khi thay container; nó không tự tạo bản backup và không bảo vệ dữ liệu trước lỗi disk, host hoặc thao tác xóa volume.

## Chuẩn bị môi trường lab

### Yêu cầu

Cần có Docker Engine hoặc Docker Desktop hoạt động và quyền chạy container. Bài dùng image PostgreSQL 16 và tên tài nguyên dành riêng cho lab:

- Volume: app-data-lab.
- Container ban đầu: db-v1.
- Container thay thế: db-v2.
- Container phục hồi backup: db-restore.
- Database: appdb.

Không dùng tên volume hoặc container trùng với dữ liệu thật. Nếu các tên này đã tồn tại, hãy dừng và chọn tên lab khác trước khi chạy lệnh.

### Kiểm tra Docker

    docker version
    docker info
    docker volume ls

Xác nhận Docker daemon hoạt động và tài khoản có quyền thao tác. Trên Docker Desktop, container chạy trong môi trường Linux backend; volume do Docker quản lý trong môi trường đó, không nhất thiết là thư mục trực tiếp nhìn thấy ở Windows host.

### Tạo named volume

    docker volume create app-data-lab

Xác nhận:

    docker volume ls
    docker volume inspect app-data-lab

docker volume inspect cung cấp driver, mountpoint và labels. Mountpoint có thể nằm trong môi trường Linux VM hoặc vùng storage do Docker quản lý; không giả định có thể sửa trực tiếp file tại mountpoint từ host desktop.

## Phần A: Tạo database và ghi dữ liệu vào named volume

### Bước 1: Chạy PostgreSQL với volume

Chạy container đầu tiên:

    docker run -d \
      --name db-v1 \
      -e POSTGRES_PASSWORD=lab-password \
      -e POSTGRES_DB=appdb \
      --mount source=app-data-lab,target=/var/lib/postgresql/data \
      postgres:16

Giải thích:

- --name đặt tên container db-v1.
- POSTGRES_PASSWORD đặt mật khẩu lab cho user postgres.
- POSTGRES_DB yêu cầu image khởi tạo database appdb khi data directory còn trống.
- --mount gắn named volume app-data-lab vào đường dẫn data directory của PostgreSQL.
- postgres:16 là image dùng cho lab; trong môi trường thực tế nên pin phiên bản và digest theo quy trình phát hành.

POSTGRES_PASSWORD trong ví dụ chỉ dành cho lab. Không dùng mật khẩu này ở production và không đưa secret thật vào shell history hoặc tài liệu.

### Bước 2: Chờ database sẵn sàng

Kiểm tra log khởi động:

    docker logs --tail 100 db-v1

Kiểm tra readiness bằng công cụ có sẵn trong image:

    docker exec db-v1 pg_isready -U postgres -d appdb

Chỉ tiếp tục khi PostgreSQL đã nhận kết nối. Việc container ở trạng thái Running chưa bảo đảm database đã hoàn tất khởi tạo.

### Bước 3: Xác nhận volume được gắn đúng

    docker inspect --format '{{json .Mounts}}' db-v1

Trong kết quả, tìm mount có:

- Type là volume.
- Name là app-data-lab.
- Destination là /var/lib/postgresql/data.
- RW là true.

Có thể xem riêng thông tin volume:

    docker volume inspect app-data-lab

Đối chiếu tên volume và mount destination. Nếu mount sai đường dẫn, PostgreSQL có thể ghi dữ liệu vào writable layer hoặc một vị trí khác với dự kiến.

### Bước 4: Tạo bảng và ghi bản ghi thử nghiệm

Tạo bảng:

    docker exec db-v1 psql -U postgres -d appdb -c "CREATE TABLE lab_records (id integer PRIMARY KEY, message text NOT NULL, created_at timestamptz NOT NULL DEFAULT now());"

Thêm dữ liệu:

    docker exec db-v1 psql -U postgres -d appdb -c "INSERT INTO lab_records (id, message) VALUES (1, 'data survives container replacement'), (2, 'named volume keeps database files');"

Đọc lại:

    docker exec db-v1 psql -U postgres -d appdb -c "SELECT id, message, created_at FROM lab_records ORDER BY id;"

Ghi nhận số bản ghi và nội dung. Đây là bằng chứng ban đầu để so sánh sau khi thay container.

### Bước 5: Kiểm tra dữ liệu nằm trong volume

Xem mount:

    docker inspect --format '{{range .Mounts}}{{println .Name .Source .Destination}}{{end}}' db-v1

Docker volume inspect cho biết volume được quản lý riêng. Không cần và không nên sửa trực tiếp file database khi PostgreSQL đang chạy.

Có thể kiểm tra dung lượng volume bằng công cụ host hoặc công cụ quản trị phù hợp, nhưng đường dẫn nội bộ phụ thuộc Docker Engine, rootless mode và Docker Desktop. Dùng metadata/runtime tools trước khi truy cập filesystem nội bộ.

## Phần B: Thay container nhưng giữ dữ liệu

### Bước 6: Dừng container cũ

    docker stop db-v1

Xác nhận:

    docker inspect --format '{{.State.Status}}' db-v1

Dừng database trước khi thay container giúp PostgreSQL đóng file và flush dữ liệu theo quy trình shutdown thông thường. Không xóa container khi database vẫn đang ghi nếu có thể dừng có kiểm soát.

### Bước 7: Xóa container cũ, giữ named volume

    docker rm db-v1

Lệnh này xóa container db-v1. Named volume app-data-lab không bị xóa vì volume có tên và được quản lý độc lập.

Không thêm tùy chọn xóa volume. Với named volume, không cần xóa container để tái sử dụng dữ liệu; chỉ cần giữ volume và gắn lại vào container mới.

Kiểm tra volume vẫn còn:

    docker volume inspect app-data-lab

Nếu volume không còn, dừng lab và điều tra trước khi tạo container mới. Không tạo một volume mới cùng tên giả định sẽ phục hồi dữ liệu đã mất.

### Bước 8: Tạo container thay thế

    docker run -d \
      --name db-v2 \
      -e POSTGRES_PASSWORD=lab-password \
      -e POSTGRES_DB=appdb \
      --mount source=app-data-lab,target=/var/lib/postgresql/data \
      postgres:16

Container db-v2 có container ID mới và writable layer mới, nhưng gắn lại volume app-data-lab tại đúng đường dẫn PostgreSQL data directory.

Khi image PostgreSQL khởi động và thấy data directory đã có cluster hợp lệ, nó sử dụng dữ liệu hiện có. Các biến khởi tạo như POSTGRES_DB chỉ có tác dụng tạo database khi data directory còn trống; chúng không ghi đè database đang tồn tại.

Không thay major version PostgreSQL trong bài lab này. Nâng cấp major version có yêu cầu tương thích và quy trình migration riêng; chỉ thay container bằng image version không tương thích có thể khiến database không khởi động.

### Bước 9: Xác minh database trong container mới

Chờ readiness:

    docker exec db-v2 pg_isready -U postgres -d appdb

Đọc dữ liệu:

    docker exec db-v2 psql -U postgres -d appdb -c "SELECT id, message, created_at FROM lab_records ORDER BY id;"

Kết quả phải chứa hai bản ghi đã tạo ở db-v1. Xác nhận thêm mount:

    docker inspect --format '{{json .Mounts}}' db-v2

Tên volume vẫn là app-data-lab và destination vẫn là /var/lib/postgresql/data.

### Bước 10: So sánh container identity và volume identity

    docker inspect --format 'container={{.Id}} image={{.Image}}' db-v2
    docker volume inspect app-data-lab

Container mới có ID khác container cũ. Volume giữ tên và dữ liệu. Đây là điểm cốt lõi của lab: container có thể được thay thế trong khi storage có vòng đời độc lập tiếp tục được sử dụng.

## Phần C: Backup và restore sang một named volume mới

### Vì sao dùng lại volume chưa phải disaster recovery?

Nếu chỉ xóa db-v1 rồi gắn app-data-lab vào db-v2, dữ liệu vẫn nằm trên cùng volume và thường trên cùng host/storage backend. Cách này bảo vệ khỏi việc thay container, nhưng không bảo vệ trước:
- Xóa nhầm volume.
- Hỏng filesystem hoặc disk.
- Mất host hoặc Docker data root.
- Lỗi thao tác làm hỏng database.
- Ransomware hoặc truy cập trái phép.
- Cần chuyển dữ liệu sang host/môi trường khác.

Muốn phục hồi khi volume nguồn không còn dùng được, cần backup riêng và thử restore sang storage mới.

### Bước 11: Tạo logical backup

Tạo PostgreSQL custom-format dump:

    docker exec db-v2 pg_dump -U postgres -d appdb -Fc -f /tmp/appdb.dump

Copy file backup ra host:

    docker cp db-v2:/tmp/appdb.dump ./appdb.dump

Kiểm tra file backup tồn tại và có kích thước hợp lý bằng công cụ của host. Bảo vệ file vì backup có thể chứa dữ liệu nhạy cảm.

Logical backup qua pg_dump đọc dữ liệu nhất quán theo cơ chế snapshot của PostgreSQL. Với database lớn, cần đánh giá thời gian, dung lượng, tải hệ thống và chiến lược backup phù hợp. Không coi một lệnh lab là chính sách backup production hoàn chỉnh.

### Bước 12: Tạo volume phục hồi riêng

    docker volume create app-data-restored

Xác nhận:

    docker volume inspect app-data-restored

Volume này phải mới và rỗng. Không gắn volume nguồn vào container restore nếu mục tiêu là kiểm tra khả năng phục hồi từ backup độc lập.

### Bước 13: Tạo database đích trên volume mới

    docker run -d \
      --name db-restore \
      -e POSTGRES_PASSWORD=lab-password \
      -e POSTGRES_DB=appdb \
      --mount source=app-data-restored,target=/var/lib/postgresql/data \
      postgres:16

Chờ database sẵn sàng:

    docker exec db-restore pg_isready -U postgres -d appdb

### Bước 14: Chép backup và restore

Copy file dump vào container phục hồi:

    docker cp ./appdb.dump db-restore:/tmp/appdb.dump

Restore schema và dữ liệu:

    docker exec db-restore pg_restore \
      -U postgres \
      -d appdb \
      --clean \
      --if-exists \
      /tmp/appdb.dump

Với lab này, database appdb đã được image khởi tạo và chưa có bảng lab_records. Tùy nội dung dump, pg_restore có thể in thông báo về object chưa tồn tại hoặc quyền; đọc output để phân biệt notice với lỗi thực sự.

Nếu restore vào database đã có dữ liệu cần giữ, không chạy --clean tùy tiện vì tùy chọn này xóa object trước khi tạo lại. Xác định chiến lược restore, database đích và khả năng rollback trước khi thực hiện.

### Bước 15: Xác minh dữ liệu đã phục hồi

    docker exec db-restore psql -U postgres -d appdb -c "SELECT id, message, created_at FROM lab_records ORDER BY id;"

So sánh số lượng và nội dung bản ghi với database nguồn. Kiểm tra thêm schema, index, sequence và các đối tượng cần thiết nếu bài toán thực tế yêu cầu.

Xác minh volume đích:

    docker inspect --format '{{json .Mounts}}' db-restore
    docker volume inspect app-data-restored

Kết quả phải cho thấy container db-restore đang sử dụng volume app-data-restored. Như vậy dữ liệu được phục hồi từ file backup sang một storage độc lập, không phụ thuộc volume app-data-lab.

## Phần D: Dùng named volume trong Docker Compose

### Khai báo volume ở cấp top-level

Ví dụ compose.yaml:

    services:
      db:
        image: postgres:16
        environment:
          POSTGRES_PASSWORD: lab-password
          POSTGRES_DB: appdb
        volumes:
          - db-data:/var/lib/postgresql/data
        healthcheck:
          test: ["CMD-SHELL", "pg_isready -U postgres -d appdb"]
          interval: 5s
          timeout: 3s
          retries: 10

    volumes:
      db-data:

Compose tạo named volume theo project và gắn vào service db. Tên thực tế thường có prefix project, ví dụ project_db-data, trừ khi khai báo name hoặc external.

### Thay container qua Compose

Khởi chạy:

    docker compose up -d

Kiểm tra:

    docker compose ps
    docker compose logs --tail 100 db

Khi cần recreate service:

    docker compose up -d --force-recreate db

Container có thể được thay thế nhưng named volume vẫn được gắn lại theo khai báo Compose.

### Phân biệt down và down -v

    docker compose down

Lệnh này dừng và xóa container/network do project quản lý nhưng mặc định giữ named volume được khai báo trong Compose.

    docker compose down -v

Tùy chọn -v yêu cầu xóa named volume được khai báo trong Compose cùng anonymous volumes được gắn vào container. Đây là thao tác có thể làm mất dữ liệu lab. Chỉ chạy khi chủ động muốn xóa dữ liệu và đã xác nhận volume thuộc môi trường thử nghiệm.

Nếu volume được khai báo external, vòng đời xóa có quy tắc khác; Compose không quản lý việc xóa external volume như volume do project tạo. Hãy kiểm tra cấu hình và tên volume thực tế trước khi cleanup.

## Kiểm tra quyền truy cập và tính toàn vẹn dữ liệu

### Quyền sở hữu filesystem

Container chạy bằng user cụ thể. Ứng dụng phải có quyền đọc/ghi vào mount destination. Nếu volume được tạo trước với owner hoặc permission không phù hợp, database có thể báo Permission denied hoặc không khởi động.

Kiểm tra:
- User trong image hoặc cấu hình runtime.
- UID/GID của process.
- Ownership và mode của thư mục mount.
- User namespace mapping nếu dùng rootless hoặc userns-remap.
- SELinux/AppArmor hoặc policy host nếu áp dụng.

Không khắc phục tùy tiện bằng chmod -R 777. Cấp quyền đúng UID/GID và policy tối thiểu cần thiết.

### Không gắn cùng data directory cho hai database cùng ghi

Named volume có thể được mount vào nhiều container, nhưng điều đó không có nghĩa nhiều instance PostgreSQL có thể cùng mở một data directory và ghi đồng thời.

Trong lab, dừng db-v1 trước khi tạo db-v2. Nếu hai database instance cùng ghi một data directory, có nguy cơ corruption nghiêm trọng.

Có thể mount read-only cho tác vụ chỉ đọc file hoặc backup phù hợp, nhưng database data directory đang hoạt động vẫn cần quy trình backup nhất quán.

### Phiên bản image và định dạng dữ liệu

Volume chứa định dạng dữ liệu do phần mềm database quản lý. Thay image bằng version mới không bảo đảm format tương thích.

Với PostgreSQL:
- Patch release trong cùng major version thường có đường nâng cấp tương thích theo chính sách PostgreSQL.
- Major version mới có thể yêu cầu pg_upgrade hoặc dump/restore.
- Extension và collation có thể có yêu cầu bổ sung.
- Backup phải được kiểm tra khả năng restore.

Không dùng việc thay container để ngầm thực hiện database major upgrade.

## Xác minh và xử lý sự cố

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Container mới khởi tạo database trống | Gắn nhầm volume hoặc mount sai destination | docker inspect .Mounts và docker volume inspect |
| Volume không xuất hiện sau khi xóa container | Volume đã bị xóa riêng hoặc Compose down -v | docker volume ls, kiểm tra lệnh cleanup và backup |
| PostgreSQL báo Permission denied | UID/GID hoặc filesystem permission không phù hợp | Logs, user trong container, ownership và host policy |
| Database không khởi động với data directory cũ | Sai major version, data format hoặc shutdown không sạch | Logs PostgreSQL, version và backup/restore plan |
| Container thay thế thấy dữ liệu cũ nhưng app lỗi | Schema/config/application version không tương thích | Migration status, app logs và database logs |
| Restore báo object đã tồn tại | Database đích không rỗng hoặc dump được restore nhiều lần | Kiểm tra schema, database target và tùy chọn --clean |
| Restore hoàn tất nhưng thiếu dữ liệu | Backup không đầy đủ, sai database hoặc lỗi bị bỏ qua | Exit code, pg_restore output và truy vấn đối chiếu |
| Volume dung lượng tăng bất thường | Database growth, log hoặc dữ liệu không được dọn | docker system df, volume metrics và database size |
| Dùng docker compose down rồi volume biến mất | Có thể volume là external/anonymous hoặc đã chạy down -v | Compose config và danh sách volume thực tế |

### Quy trình xác minh tối thiểu

Sau khi thay container, xác nhận:

1. Container mới đang dùng image/version dự kiến.
2. Named volume đúng tên được gắn vào đúng destination.
3. Database đã sẵn sàng.
4. Bản ghi cũ có thể đọc.
5. Có thể ghi và đọc một bản ghi thử nghiệm mới nếu lab yêu cầu.
6. Log không có lỗi permission, corruption hoặc migration.
7. Backup độc lập có thể restore sang volume mới nếu đang kiểm chứng disaster recovery.

Đừng chỉ nhìn volume name trong lệnh run. Dùng inspect để xác minh mount thực tế của container.

## Cleanup lab an toàn

### Giữ volume để tiếp tục bài thực hành

Nếu muốn giữ dữ liệu để học tiếp, chỉ dừng và xóa container lab:

    docker stop db-v2 db-restore
    docker rm db-v2 db-restore

Hai named volume app-data-lab và app-data-restored vẫn tồn tại. Có thể tạo container mới và gắn lại volume khi cần.

### Xóa dữ liệu lab có chủ đích

Chỉ khi không cần dữ liệu nữa, sau khi xác nhận đúng tên volume lab:

    docker volume rm app-data-lab app-data-restored

Lệnh này xóa dữ liệu trong hai volume. Không chạy trên volume không rõ owner hoặc volume chứa dữ liệu cần giữ.

Có thể xóa file backup trên host theo công cụ quản lý file của môi trường. Giữ backup nếu cần phục vụ bài thực hành restore lại.

Không dùng docker system prune --volumes như cách cleanup mặc định vì phạm vi có thể rộng hơn tài nguyên lab.

## Bài tập đánh giá

Thực hiện trong môi trường lab riêng và ghi lại bằng chứng cho từng yêu cầu:

1. Tạo named volume có tên do người học chọn.
2. Chạy container database gắn volume và tạo ít nhất ba bản ghi có nội dung phân biệt.
3. Xác minh mount bằng docker inspect và docker volume inspect.
4. Dừng và xóa container ban đầu nhưng giữ volume.
5. Tạo container thay thế với cùng image major version và gắn lại volume.
6. Chứng minh các bản ghi cũ vẫn đọc được.
7. Tạo logical backup từ container thay thế.
8. Tạo volume mới và restore backup vào container thứ ba.
9. Đối chiếu số lượng và nội dung dữ liệu giữa nguồn và bản phục hồi.
10. Viết giải thích vì sao named volume không thay thế backup và vì sao không được cho hai database instance cùng ghi một data directory.

Bằng chứng nên gồm lệnh đã chạy, output đã loại bỏ secret, tên volume, mount destination, số bản ghi và kết quả restore. Không đưa mật khẩu thật hoặc dữ liệu cá nhân vào báo cáo.

## Ghi nhớ

Named volume có vòng đời độc lập với container. Khi container cũ bị xóa, volume vẫn giữ dữ liệu nếu không có lệnh xóa volume; container thay thế có thể gắn lại cùng volume tại đúng đường dẫn dữ liệu. Dùng docker volume create/inspect và docker inspect .Mounts để xác minh storage thực tế.

Lab PostgreSQL cho thấy container ID và writable layer thay đổi trong khi database files nằm trên named volume vẫn còn. Phải dừng database cũ trước khi gắn cùng data directory cho instance thay thế, giữ phiên bản database tương thích và kiểm tra readiness cùng dữ liệu sau khi khởi động.

Giữ volume chỉ bảo vệ dữ liệu qua vòng đời container trên storage hiện có. Nó không bảo vệ trước mất host, hỏng disk hoặc xóa nhầm volume. Tạo backup độc lập, thử restore sang volume mới và xác minh dữ liệu để kiểm tra khả năng phục hồi thực sự. Trong Compose, down mặc định giữ named volume do project quản lý, còn down -v có thể xóa volume; chỉ cleanup khi đã xác nhận đúng phạm vi và không còn cần dữ liệu.
