# Đánh giá nâng cấp image cơ sở dữ liệu và tương thích dữ liệu đang có

## 1. Đổi tag image không đồng nghĩa dữ liệu sẽ tự nâng cấp

Giả sử một ứng dụng chạy bằng Docker Compose có service PostgreSQL:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

Ứng dụng đã ghi nhiều đơn hàng vào `db_data`. Một ngày, nhóm đổi:

```diff
-    image: postgres:16-alpine
+    image: postgres:17-alpine
```

rồi chạy `docker compose up -d`. Liệu PostgreSQL 17 tự mở dữ liệu của PostgreSQL 16, tự chuyển đổi cấu trúc lưu trữ, giữ nguyên tài khoản, schema và giao dịch, sau đó tiếp tục phục vụ không?

**Không được giả định như vậy.** PostgreSQL có định dạng data directory phụ thuộc phiên bản **major**. Một PostgreSQL 17 server không thể đơn giản khởi chạy trực tiếp trên data directory của PostgreSQL 16 như một bản cập nhật thông thường. Cần một **quy trình nâng cấp major** được hỗ trợ, chẳng hạn `pg_upgrade` theo điều kiện tương thích hoặc **logical dump/restore** sang một data directory mới.

Ngược lại, một thay đổi **minor/patch trong cùng major**, ví dụ từ một bản PostgreSQL 16.x sang một bản PostgreSQL 16.x mới hơn, thường giữ khả năng sử dụng cùng data directory theo chính sách PostgreSQL. Nhưng vẫn phải đọc release notes, kiểm tra extensions, cấu hình và backup; “cùng major” **không** có nghĩa không có rủi ro vận hành.

Một số tình huống đánh lừa người vận hành:

- Image mới đã pull thành công nhưng container DB **không khởi động được** vì data directory không tương thích.
- Container DB mới khởi động và báo `healthy` nhưng thực ra đang dùng **named volume mới, rỗng**, nên dữ liệu cũ “biến mất” khỏi góc nhìn ứng dụng.
- Đổi `POSTGRES_DB` hoặc `POSTGRES_PASSWORD` trong Compose không làm database/user của cluster đã khởi tạo tự thay đổi.
- Một migration chạy được trong môi trường dev mới tinh nhưng thất bại với **volume chứa schema và dữ liệu thật**.
- Rollback image không rollback những thay đổi schema/data mà phiên bản mới đã ghi.

Bài **“Đánh giá nâng cấp image cơ sở dữ liệu và tương thích dữ liệu đang có”** thuộc chương **Cơ sở dữ liệu và khởi tạo**, module **DEVOPS_DOCKER_COMPOSE**. Bạn sẽ học cách đánh giá ảnh hưởng của version image lên service, volume, biến môi trường, healthcheck, ứng dụng phụ thuộc và dữ liệu bền vững; đồng thời thực hành một quy trình PostgreSQL 16 → 17 trên **bản dữ liệu thử nghiệm**, với hai volume độc lập.

**Kết quả học tập:**

1. Phân biệt **image**, **container**, **cluster/data directory**, **schema** và **dữ liệu ứng dụng**.
2. Đánh giá mức rủi ro khi đổi image trong cùng major, qua major, đổi engine/fork, hoặc đổi đường dẫn mount.
3. Hiểu điều kiện entrypoint khởi tạo database lần đầu và vì sao init scripts/biến khởi tạo không tự chạy lại trên volume cũ.
4. Đọc dấu hiệu tương thích như `PG_VERSION`, phiên bản server, phiên bản extension, cấu hình và thông tin image.
5. Thiết kế backup, kiểm chứng restore, migration, cutover và rollback có kiểm soát.
6. Chạy lab PostgreSQL 16 → PostgreSQL 17 qua `pg_dump`/`pg_restore`, **không gắn trực tiếp data directory cũ vào image major mới**.
7. Phân biệt readiness `pg_isready` với schema đã migrate và dữ liệu nghiệp vụ đã được kiểm chứng.

> **Cảnh báo dữ liệu:** Mọi lệnh trong lab chỉ dành cho một Docker project **mới, có thể bỏ**. Không đổi tag major, không chạy `down --volumes`, không reset `PGDATA` và không phục hồi đè dữ liệu production nếu chưa có backup, quy trình được thử trước và quyền phê duyệt thích hợp.

## 2. Năm lớp cần phân biệt khi nâng cấp database

### 2.1. Image chứa phần mềm, không phải toàn bộ dữ liệu runtime

Image như `postgres:16-alpine` chứa binary PostgreSQL, thư viện, entrypoint và cấu hình mặc định. Image có thể thay khi build/pull, trong khi **named volume** chứa file database tồn tại độc lập qua nhiều lần container được tạo lại.

Một mô hình đơn giản:

```text
Docker Compose
  |
  +-- image postgres:16-alpine
  |      +-- postgres binaries, libraries, entrypoint
  |
  +-- container db
  |      +-- process postgres
  |      +-- env, user, mounts, healthcheck, network
  |
  +-- named volume db_data
         +-- PG_VERSION
         +-- base/, global/, pg_wal/, ...
         +-- database state đã tồn tại từ các lần chạy trước
```

Đổi image không tương đương đổi nội dung volume; đổi container cũng không tự tạo một database sạch nếu mount vẫn trỏ vào cluster cũ.

### 2.2. Data directory mang trạng thái ở mức engine

Với PostgreSQL, data directory (ví dụ `/var/lib/postgresql/data` trên image 16/17 được dùng trong lab) là vùng chứa **các file nội bộ của cluster PostgreSQL**. Nó không phải một thư mục CSV có thể copy tùy ý giữa hai major. File `PG_VERSION` chứa số major mà cluster được khởi tạo theo định dạng.

Ví dụ:

```text
PG_VERSION = 16
Server binary = PostgreSQL 17.x
→ Không được xem là cặp có thể khởi chạy trực tiếp cùng data directory
```

**File `PG_VERSION` là tín hiệu cần đọc, không phải đòn bẩy để “sửa”.** Đừng đổi nội dung file này từ `16` thành `17`: việc sửa chữ không chuyển đổi định dạng file, system catalog hoặc các cấu trúc lưu trữ.

### 2.3. Schema và dữ liệu ứng dụng là lớp khác

Ngay cả khi engine mới đọc được cluster mới, ứng dụng vẫn có thể không chạy vì:

- Schema thiếu bảng/index/cột cần thiết.
- Migration mới thay kiểu dữ liệu, constraint hoặc enum.
- Một extension chưa hỗ trợ phiên bản server mới.
- SQL query/driver/ORM sử dụng hành vi hoặc cú pháp đã thay đổi.
- Collation/locale và cách sắp xếp chuỗi thay đổi, ảnh hưởng index.
- Dữ liệu hiện tại vi phạm ràng buộc của schema mới.

**Engine ready không đồng nghĩa application ready.** Nâng cấp database cần kiểm chứng cả tính tương thích lưu trữ lẫn hợp đồng giữa database và ứng dụng.

### 2.4. Volume là danh tính dữ liệu, không chỉ một tên YAML

Trong Compose:

```yaml
volumes:
  db_data:
```

với project `orders-dev`, volume thực tế thường có tên theo project, ví dụ `orders-dev_db_data`. Nếu đổi `-p`, thay `volumes.db_data.name` hoặc chuyển sang `external: true`, service có thể gắn **một volume khác**.

Khi đó PostgreSQL có thể khởi tạo một cluster mới, tạo cảm giác “database upgrade thành công nhưng dữ liệu đã mất”. Thực tế dữ liệu cũ có thể vẫn ở volume khác. Đừng xóa volume cũ hoặc nhập lại dữ liệu trước khi xác minh các mount.

### 2.5. Image tag không phải danh tính bất biến

`postgres:16-alpine` là tag theo major và biến thể OS; nó có thể được cập nhật qua thời gian để trỏ đến một minor mới hơn. `latest` hoặc một tag rộng có thể thay đổi mạnh hơn. Để có traceability trong quy trình thật, nên ghi nhận:

- Phiên bản PostgreSQL server thực tế (`SHOW server_version;`).
- Image tag **và image digest/ID** đã triển khai.
- Phiên bản Compose, cấu hình cuối, đường dẫn data và tên volume.
- Phiên bản extension, bản migration và ứng dụng tương ứng.

Không tự tạo một digest ví dụ giả rồi dùng như thật. Digest phải được lấy từ registry/image đã kiểm chứng trong pipeline của bạn.

## 3. Ma trận đánh giá thay đổi image

| Kiểu thay đổi | Ví dụ | Có thể dùng trực tiếp data directory cũ? | Việc cần làm |
| --- | --- | --- | --- |
| Cùng major, minor/patch mới | PostgreSQL 16.x → 16.x mới hơn | **Thông thường có** theo chính sách PostgreSQL, nhưng vẫn phải kiểm tra | Backup, đọc release notes, kiểm tra extensions, restart có kiểm soát, chạy test |
| Khác major PostgreSQL | PostgreSQL 16 → 17 | **Không khởi chạy trực tiếp** cluster 16 bằng server 17 | Chọn `pg_upgrade` hoặc logical dump/restore vào data directory 17 mới |
| Đổi base image OS | Alpine → Debian cùng PostgreSQL major | Có thể phát sinh rủi ro thư viện/locale/extension dù data format cùng major | Kiểm tra libc/ICU/collation, extension binaries, backup và thử nghiệm |
| Đổi đường dẫn `PGDATA`/mount target | `/var/lib/postgresql/data` → nơi khác | Không được tự suy luận volume đã được gắn đúng | Xem image docs, `PGDATA`, inspect mounts, đường dẫn cluster cũ |
| Đổi engine/fork | PostgreSQL → một engine khác | **Không** có bảo đảm binary data compatibility | Dùng migration được hỗ trợ, logical export/ETL, kiểm thử ứng dụng |
| Đổi image mà volume chưa có dữ liệu | Image mới + volume mới | Một cluster mới có thể được initialize | Đảm bảo không phải vô tình bỏ volume cũ; chạy init/migrations riêng |
| Đổi image và vẫn dùng volume có dữ liệu | Image mới + volume cũ | Tùy major, đường dẫn và tương thích | Kiểm tra **trước** khi start, có backup/rollback |

Đây là một ma trận định hướng, **không thay release notes của phiên bản cụ thể**. PostgreSQL, MySQL/MariaDB, Redis và các database khác có chính sách upgrade, metadata và utility khác nhau. Không lấy quy tắc `PG_VERSION` của PostgreSQL áp đặt cho mọi engine.

### 3.1. Những câu hỏi phải trả lời trước khi đổi tag

1. Engine đang chạy phiên bản **thực** nào? Image mới chứa phiên bản nào?
2. Đây là cập nhật cùng major, qua major, hay đổi biến thể OS/architecture?
3. Data directory hiện nằm ở đâu? Volume nào đang gắn vào đường dẫn ấy?
4. Volume đã khởi tạo hay trống? Dữ liệu có được mount thêm ở đường dẫn khác không?
5. Extension, collation, encoding, config, driver/ORM và SQL có tương thích không?
6. Có bản backup nhất quán và **đã thử restore** trên môi trường khác chưa?
7. Nâng cấp sẽ có downtime bao lâu? Khi nào phải chặn ghi?
8. Sau cutover, dữ liệu mới sẽ được ghi vào đâu? Nếu rollback, xử lý các ghi mới thế nào?

Chỉ đổi image khi nhóm đã trả lời được những câu hỏi liên quan tới workload của mình.

## 4. Official image PostgreSQL khởi tạo một lần: hiểu đúng entrypoint

Với image PostgreSQL chính thức, lúc container chạy, entrypoint kiểm tra trạng thái của data directory. Nếu cluster **chưa được khởi tạo**, entrypoint có thể chạy `initdb`, tạo role/database ban đầu và thực thi init scripts tại `/docker-entrypoint-initdb.d` theo cơ chế của image.

Khi một data directory **đã là PostgreSQL cluster** và có metadata khởi tạo, entrypoint không đối xử với nó như một database trống. Những biến khởi tạo không được thực thi như lệnh migration mỗi lần container start.

### 4.1. `POSTGRES_DB`, `POSTGRES_USER` và password là biến khởi tạo

Ví dụ:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: orders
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

Khi cluster được khởi tạo lần đầu, các giá trị có tác dụng theo quy trình init của image. Nếu `db_data` đã có database từ trước:

- Thay `POSTGRES_DB` trong Compose **không tự tạo hoặc đổi tên** database.
- Thay `POSTGRES_USER` **không tự tạo thêm user mới** trong cluster cũ.
- Thay file secret được dùng bởi `POSTGRES_PASSWORD_FILE` **không tự đổi password** của role đã tồn tại.
- Thêm SQL script mới vào `/docker-entrypoint-initdb.d` **không bảo đảm script sẽ chạy** khi container mới mount data directory đã khởi tạo.

Để đổi role/password/schema/database trên dữ liệu cũ, cần SQL quản trị hoặc migration được thực thi **có chủ đích**, với kiểm soát quyền và backup. Không xóa volume chỉ để biến init scripts thành “chạy lại từ đầu”.

### 4.2. Docker copy-up không phải database migration

Khi Docker gắn named volume rỗng vào một đường dẫn trong image có file sẵn, Docker có thể populate một số file theo cơ chế volume ban đầu. Nhưng với database, việc tạo cluster qua `initdb` là logic **của entrypoint/process**, không phải một thao tác “Docker tự chuyển database sang major mới”.

Hai tầng khác nhau:

| Tầng | Ai thực hiện? | Có chuyển schema/data của một cluster cũ sang major mới? |
| --- | --- | --- |
| Docker mount/populate volume | Docker Engine | **Không** |
| Entrypoint khởi tạo cluster khi data directory mới | Script của image và `initdb` | **Không**; nó tạo cluster mới |
| Migration ứng dụng | Job SQL/ORM chuyên biệt | Có thể thay đổi schema/data ứng dụng theo phiên bản |
| `pg_upgrade`/logical restore | Công cụ PostgreSQL và quy trình vận hành | Chuyển dữ liệu qua major theo cách được hỗ trợ |

### 4.3. Đường dẫn dữ liệu là một phần của hợp đồng image

Đường dẫn `/var/lib/postgresql/data` trong các ví dụ dùng **image PostgreSQL 16 và 17**. Với các thế hệ image mới hơn, Dockerfile, giá trị `PGDATA` mặc định, mount recommendations hoặc layout theo phiên bản có thể thay đổi.

Vì vậy, khi chuyển sang **bất kỳ tag major mới nào**, kiểm tra tài liệu của tag đó, model `docker compose config` và `docker inspect .Mounts`. Nếu mount bị chuyển sang một nơi khác với cluster cũ, entrypoint có thể nhìn thấy data directory trống và khởi tạo cluster mới. “Container healthy” trong trường hợp ấy **không chứng minh đã giữ đúng dữ liệu**.

## 5. Tín hiệu tương thích: cần đo ở cả nguồn và đích

### 5.1. Phiên bản server và phiên bản data directory

Trên service PostgreSQL đang chạy:

```bash
docker compose -p pg-compat-lab exec -T db16 \
  psql -U appuser -d appdb -c "SHOW server_version;"

docker compose -p pg-compat-lab exec -T db16 \
  sh -c 'cat "$PGDATA/PG_VERSION"'
```

Hai lệnh chỉ đúng với service `db16` trong lab ở phần 9 và khi cluster đã chạy. Kết quả dự kiến cho nguồn:

```text
server_version: 16.x
PG_VERSION:     16
```

`SHOW server_version;` phản ánh version của PostgreSQL process **đang nhận kết nối**. `PG_VERSION` phản ánh major của cluster trên disk. Khi chúng không phù hợp, không cố ép server mở dữ liệu bằng cách sửa file phiên bản.

### 5.2. Xác minh image thực sự đã đổi

```bash
docker compose -p pg-compat-lab images
docker compose -p pg-compat-lab ps -a

# Xem binary có trong image đã được pull
docker run --rm --entrypoint postgres postgres:17-alpine --version
```

Lệnh cuối **không gắn volume**, chỉ in phiên bản binary của image PostgreSQL 17. Vì vậy nó an toàn để so với cluster v16 trước khi chọn phương án migration.

**Đừng suy ra** `docker compose pull` hoàn thành nghĩa là container đang chạy đã dùng image mới: còn cần `up` để cập nhật/recreate service. Và `up` thành công cũng chưa chứng minh dữ liệu đã chuyển đúng, cần query và kiểm thử.

### 5.3. Extensions và database features

Với PostgreSQL:

```sql
SELECT extname, extversion
FROM pg_extension
ORDER BY extname;

SHOW server_encoding;
SHOW lc_collate;
SHOW lc_ctype;
```

Một số câu lệnh có thể phụ thuộc cơ chế cấu hình/phiên bản, nhưng mục đích chung là kiểm kê extension và thuộc tính locale/encoding. Nếu dùng PostGIS, pgvector hoặc extension native khác:

- Kiểm tra package/binary extension đã có trên image đích chưa.
- Kiểm tra bản extension tương thích với server major mới.
- Kiểm tra extension có cần `ALTER EXTENSION ... UPDATE` hoặc migration riêng không.
- Không copy thư viện binary tùy ý giữa Alpine và Debian rồi hy vọng nó tương thích.

Với collation/ICU, việc thay đổi thư viện hệ điều hành có thể ảnh hưởng quy tắc so sánh/sắp xếp; cần xem khuyến nghị kiểm tra collation version và rebuild index nếu phù hợp với phiên bản.

### 5.4. Kiểm tra application contract

Ngoài PostgreSQL:

- Driver/ORM có hỗ trợ major mới không?
- Có câu SQL/deprecated feature bị thay đổi không?
- Timeout/pool size có phù hợp với cơ chế connection mới không?
- Migration schema chạy được từ **đúng phiên bản schema hiện có** không?
- Job background có thể chạy song song với migration không?
- Có ứng dụng cũ và mới cùng đọc/ghi một schema trong giai đoạn rollout không?

Không dùng `pg_isready` làm bài test thay thế cho các mục này.

## 6. Phân loại con đường nâng cấp

### 6.1. Cùng PostgreSQL major: cập nhật minor/patch có kiểm soát

Quy trình cơ bản khi **được release notes xác nhận phù hợp**:

1. Ghi nhận server version, image digest, volume source và backup hiện có.
2. Tạo backup nhất quán, thử restore, chuẩn bị rollback theo chính sách hỗ trợ.
3. Giảm/điều phối lưu lượng ghi, xác định maintenance window nếu cần.
4. Pull image cùng major đã chọn và cập nhật container.
5. Xem `SHOW server_version;`, log DB, health, dữ liệu mẫu, schema, extension.
6. Chạy smoke/integration tests rồi mở lại lưu lượng.

Ví dụ dùng tag major:

```bash
docker compose -p pg-compat-lab pull db16
docker compose -p pg-compat-lab up -d --wait db16
```

**Lưu ý:** Tag `postgres:16-alpine` có thể trỏ tới cùng image như trước; hai lệnh này **không chứng minh một minor upgrade đã xảy ra**. Phải so digest/ID và `server_version` trước/sau. Trong production, chọn tag/digest cụ thể và thử nghiệm theo quy trình kiểm soát thay đổi; không chỉ dựa vào tag mutable.

### 6.2. Khác PostgreSQL major: nâng cấp dữ liệu, không chỉ image

Với PostgreSQL 16 → 17, có hai nhóm phương án phổ biến:

| Phương án | Ý tưởng | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| `pg_upgrade` | Dùng công cụ nâng cấp data directory với binary/data cũ và mới theo điều kiện của PostgreSQL | Có thể giảm thời gian xử lý dữ liệu lớn | Cần setup binary cũ/mới, thư mục và kiểm tra tương thích; không chỉ đổi tag |
| Logical dump/restore | Export dữ liệu/schema thành bản dump rồi restore vào cluster major mới | Dễ hiểu, dễ thử trên volume **mới**, phù hợp lab/dataset vừa phải | Thời gian dump/restore và downtime có thể dài, phải xử lý role/extension/large data |
| Migration/replication được thiết kế riêng | Chuyển dữ liệu dần với cơ chế đồng bộ và cutover | Có thể phù hợp downtime thấp | Đòi hỏi kiến trúc và công cụ chuyên biệt, kiểm thử phức tạp |

Bài dùng **logical dump/restore** vì mục tiêu là học cách *đánh giá tương thích và giữ an toàn cho volume gốc*, không mô phỏng một chiến lược nâng cấp production dung lượng lớn.

**Không chạy `pg_upgrade` bằng cách chỉ đưa một image mới trỏ vào volume cũ.** Công cụ cần điều kiện, binary, layout và workflow phù hợp. Với cluster thật, tuân thủ tài liệu nâng cấp của major đích và diễn tập trước.

### 6.3. Ranh giới downtime và dữ liệu mới phát sinh

Nếu bạn dump dữ liệu tại thời điểm T1 rồi ứng dụng tiếp tục ghi vào DB nguồn đến T2, một bản restore chỉ từ dump T1 sẽ **không tự chứa những ghi mới giữa T1 và T2**. Khi cutover, cần:

- Dừng/đóng băng ghi theo phương án downtime, hoặc
- Dùng cơ chế đồng bộ các thay đổi được thiết kế riêng (logical replication/CDC/giải pháp được hỗ trợ), rồi
- Xác định thời điểm cuối cùng của dữ liệu, kiểm tra tính nhất quán và chuyển client connection.

Không nên đọc “backup thành công” thành “migrated database đã có mọi transaction mới nhất” nếu hệ thống vẫn đang phát sinh ghi.

## 7. Backup và restore: tiêu chí để được phép nâng cấp

### 7.1. Backup phải phù hợp loại dữ liệu và trạng thái workload

Với PostgreSQL có những cách như logical dump (`pg_dump`/`pg_dumpall`), physical backup theo công cụ phù hợp và backup có cơ chế WAL/PITR. Chúng phục vụ nhu cầu khác nhau:

- `pg_dump` thường tạo bản xuất **một database** với snapshot nhất quán của database đó theo quy tắc của PostgreSQL; nó không mặc nhiên chứa toàn bộ global roles/tablespaces của cluster.
- `pg_dumpall --globals-only` có thể hỗ trợ lưu metadata toàn cluster như roles, nhưng restore globals cần xét các role đã tồn tại và quyền trên cluster đích.
- Physical backup không đồng nghĩa copy nóng toàn bộ thư mục volume bằng một lệnh `cp -r` khi database đang ghi. Muốn backup physical nhất quán phải dùng phương pháp PostgreSQL hỗ trợ và quản lý WAL.
- Với nhiều database hoặc external dependencies, tính nhất quán ở cấp ứng dụng cần được thiết kế vượt ra ngoài một lệnh dump riêng lẻ.

**Trong lab**, chỉ có một database nhỏ `appdb` với schema đơn giản, nên `pg_dump -Fc` và `pg_restore` là đủ minh họa. Đối với production, cần inventory toàn cluster, roles, grants, extensions, tablespaces, jobs, logical replication slots và các tài nguyên bên ngoài tùy kiến trúc.

### 7.2. “Có file dump” khác “backup dùng được”

Một backup có thể sai vì:

- Dump bị lỗi giữa chừng hoặc không thu đủ dữ liệu.
- File bị cắt/hỏng khi copy, thiếu quyền đọc hoặc lưu ở nơi sắp bị xóa.
- Chỉ dump một database trong khi app còn dùng database khác.
- Chưa có roles/extensions trong đích nên restore thất bại.
- Backup lưu ngay trên cùng disk/host hỏng với nguồn mà không có bản ngoài vùng lỗi.
- Chưa có bằng chứng khả năng khôi phục và thời gian restore đáp ứng RTO/RPO.

Do đó, tiêu chí tốt là **backup được tạo thành công, integrity được kiểm tra ở mức phù hợp, restore thử thành công trên đích độc lập và bài test nghiệp vụ qua**.

### 7.3. Checklist trước cutover

| Hạng mục | Cần xác minh |
| --- | --- |
| Phiên bản | Server nguồn/đích, image digest, target major, release notes |
| Dữ liệu | Volume thực tế, `PGDATA`, dung lượng, schema version, số bản ghi mẫu |
| Extensions | Package và phiên bản tương thích; đường nâng cấp nếu cần |
| Quyền | Roles, grants, authentication, secret rotation |
| Backup | Snapshot/dump nhất quán, vị trí lưu, checksum/quyền truy cập, restore drill |
| Chặn ghi | Ai/điểm nào có thể tiếp tục ghi trong lúc dump và cutover? |
| Migration | Thứ tự tạo roles/extensions, restore, migrations ứng dụng |
| Readiness | Healthcheck database, kiểm tra schema, kiểm thử query thật |
| Ứng dụng | Driver, ORM, connection string, pool, background jobs |
| Rollback | Điểm không thể rollback đơn giản sau ghi mới vào DB đích |

## 8. Sơ đồ quyết định trước nâng cấp image

```mermaid
flowchart TD
    A["Đề xuất image DB mới"] --> B["Xác định server version, digest và volume/PGDATA hiện tại"]
    B --> C{"Đang dùng cluster/dữ liệu có sẵn?"}
    C -->|Không, môi trường test sạch| D["Tạo cluster mới, chạy init/migrations/fixture"]
    C -->|Có| E{"Đổi PostgreSQL major?"}
    E -->|Không| F["Đọc release notes, extensions, backup, kiểm thử cùng data dir"]
    E -->|Có| G["Chọn pg_upgrade hoặc dump/restore/replication"]
    G --> H["Tạo đích mới hoặc setup nâng cấp được hỗ trợ"]
    F --> I["Rehearsal trên bản sao dữ liệu"]
    H --> I
    D --> J["Kiểm tra schema, health, app contract, data"]
    I --> J
    J --> K{"Restore/migration/smoke tests đạt?"}
    K -->|Chưa| L["Không cutover, giữ nguồn, sửa kế hoạch"]
    K -->|Đạt| M["Chặn ghi/đồng bộ cuối, chuyển client, theo dõi"]
    M --> N["Giữ nguồn/backup theo chính sách và xác định rollback window"]
```

Điểm quyết định không phải “container đã healthy chưa?” mà là **dữ liệu có đúng, ứng dụng có tương thích và rollback có thực hiện được trong giới hạn đã thống nhất không?**

## 9. Lab chuẩn bị: PostgreSQL 16 nguồn và PostgreSQL 17 đích

Lab dùng **hai service độc lập**, **hai named volume độc lập**:

```text
                    PostgreSQL 16 (nguồn)
                service db16, volume db16_data
                           |
                   pg_dump -Fc
                           |
                   appdb-before.dump
                           |
                      pg_restore
                           v
                    PostgreSQL 17 (đích)
                service db17, volume db17_data
```

Mục tiêu là kiểm chứng có thể phục hồi dữ liệu trên major mới mà **không mạo hiểm mở dữ liệu gốc trực tiếp bằng binary 17**.

### 9.1. Điều kiện và giới hạn

- Docker Engine và Docker Compose V2 đang hoạt động.
- Có thể tải `postgres:16-alpine` và `postgres:17-alpine`.
- Tạo thư mục làm việc **mới** `pg-compat-lab/`, không dùng lại project DB có dữ liệu thật.
- Dùng duy nhất project name `pg-compat-lab`.
- Lab không publish cổng PostgreSQL ra host; `db16` và `db17` nằm trên network mặc định của cùng project nhưng là **hai cluster khác nhau**.
- Hai named volume mới `db16_data` và `db17_data` không được tái sử dụng từ một lab/stack khác.
- Không cần ứng dụng backend ngoài PostgreSQL; truy vấn bằng `psql` trong container để kiểm chứng dữ liệu.

**Không dùng** image `postgres:latest`, không đổi volume source `db16_data` thành `db17_data` ngầm và không áp dụng lab lên volume production.

### 9.2. Cấu trúc thư mục host

```text
pg-compat-lab/
├── compose.yaml
├── .gitignore
└── secrets/
    └── db_password.txt
```

Để lab dễ chạy, file `db_password.txt` chỉ chứa một **mật khẩu thử nghiệm không dùng ở nơi khác**. Không commit file secret. Với bash/zsh, trong thư mục lab:

```bash
mkdir -p secrets
printf '%s\n' 'lab-only-not-for-real-data' > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

Với PowerShell trên Windows, tạo thư mục `secrets` bằng file explorer hoặc `New-Item`, rồi dùng editor lưu đúng file `secrets/db_password.txt` dạng text UTF-8, chứa một dòng `lab-only-not-for-real-data`. Tránh dùng credential production và không chia sẻ file này.

Tệp `.gitignore`:

```gitignore
secrets/
*.dump
```

`.gitignore` hạn chế vô tình commit file backup và secret **nếu** làm việc trong Git, nhưng không phải cơ chế mã hóa/kiểm soát quyền. File dump vẫn chứa dữ liệu và cần chính sách lưu trữ an toàn.

### 9.3. `compose.yaml` — hai service và hai volume

```yaml
services:
  db16:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db16_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U appuser -d appdb"]
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 10s
    restart: "no"

  db17:
    profiles: ["migration"]
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db17_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U appuser -d appdb"]
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 10s
    restart: "no"

volumes:
  db16_data:
  db17_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

**Giải thích cấu hình:**

1. `db16` là cluster nguồn với volume `db16_data`.
2. `db17` thuộc profile `migration`, chỉ khởi chạy khi được chọn/kích hoạt; nó dùng **volume khác** là `db17_data`.
3. Cả hai dùng cùng **mật khẩu giả của lab** để đơn giản hóa phép thử; production cần quản lý secret/role migration riêng và policy mật khẩu tương ứng.
4. `POSTGRES_PASSWORD_FILE` cho official image đọc password từ secret file khi **khởi tạo cluster mới**; nó không thực hiện reset password tự động cho cluster cũ.
5. `pg_isready -h 127.0.0.1` kiểm tra khả năng server chấp nhận kết nối TCP sau khi start. Đây là phép kiểm tra readiness cơ bản, **chưa kiểm tra schema và dữ liệu**.
6. Không có `ports`, nên không có port 5432 nào bị publish trên host. Hai service có thể cùng lắng nghe port **5432 trong container riêng**, và chúng truy cập nhau qua tên service trên Compose network nếu cần.
7. `restart: "no"` giúp lab giữ trạng thái dừng để dễ inspect khi gặp lỗi, tránh che một lỗi startup bằng crash loop.

### 9.4. Preflight

```bash
docker compose version
docker compose -p pg-compat-lab config --quiet
docker compose -p pg-compat-lab config --services
```

Nếu Compose báo lỗi vì file secret không tồn tại, quay lại kiểm tra `./secrets/db_password.txt`. `config` kiểm tra mô hình chứ không bảo đảm container khởi động hoặc database phục vụ được.

Nếu project/volume `pg-compat-lab` đã tồn tại từ trước, **không tiếp tục như một lab “sạch”**. Xác minh quyền sở hữu dữ liệu trước, rồi chọn project name mới và dùng nhất quán trong mọi lệnh hoặc dừng để hỏi người quản trị.

## 10. Lab A — tạo database và dữ liệu có chủ đích trên PostgreSQL 16

### 10.1. Khởi động nguồn

```bash
docker compose -p pg-compat-lab up -d --wait db16

docker compose -p pg-compat-lab ps
docker compose -p pg-compat-lab logs --tail=50 db16
```

Lần đầu, volume `db16_data` rỗng nên official entrypoint khởi tạo PostgreSQL cluster mới. Sau đó server lắng nghe, healthcheck trả thành công và `up --wait` hoàn tất.

Nếu CLI chưa hỗ trợ `--wait`, dùng `up -d db16` rồi theo dõi `ps`/`logs` và kiểm tra `pg_isready`. **Không cố khởi chạy DB 17 khi DB 16 chưa ổn định**.

### 10.2. Tạo dữ liệu bằng SQL

```bash
# Tạo bảng thử nghiệm trong database appdb
docker compose -p pg-compat-lab exec -T db16 \
  psql -U appuser -d appdb -v ON_ERROR_STOP=1 \
  -c "CREATE TABLE lab_orders (order_id integer PRIMARY KEY, note text NOT NULL);"

# Chèn hai dòng dữ liệu giả
docker compose -p pg-compat-lab exec -T db16 \
  psql -U appuser -d appdb -v ON_ERROR_STOP=1 \
  -c "INSERT INTO lab_orders (order_id, note) VALUES (1, 'created-on-16'), (2, 'must-survive-upgrade');"

# Đọc lại ngay tại nguồn
docker compose -p pg-compat-lab exec -T db16 \
  psql -U appuser -d appdb -v ON_ERROR_STOP=1 \
  -c "TABLE lab_orders;"
```

Kết quả mong đợi:

```text
 order_id |         note
----------+----------------------
        1 | created-on-16
        2 | must-survive-upgrade
```

Tùy output `psql`, khoảng trắng/định dạng có thể khác; điều cần kiểm chứng là **hai ID 1 và 2 cùng giá trị note**.

### 10.3. Ghi nhận major của cluster hiện tại

```bash
docker compose -p pg-compat-lab exec -T db16 \
  psql -U appuser -d appdb -c "SHOW server_version;"

docker compose -p pg-compat-lab exec -T db16 \
  sh -c 'printf "PGDATA=%s\n" "$PGDATA"; cat "$PGDATA/PG_VERSION"'

docker compose -p pg-compat-lab images
docker volume ls --filter label=com.docker.compose.project=pg-compat-lab
```

Kết quả kỳ vọng: server version bắt đầu bằng `16.`, file `PG_VERSION` chứa `16`; named volume nguồn có tên theo project (thường `pg-compat-lab_db16_data`).

**Không sửa `PG_VERSION`.** Nó là metadata để đánh giá tương thích, không phải nút nâng cấp.

## 11. Lab B — tạo dump từ nguồn và kiểm chứng file backup

### 11.1. Dump ra file trong container rồi copy sang host

Để tránh lỗi chuyển encoding/bytes qua redirect shell, đặc biệt ở Windows PowerShell 5.1, lab dùng `pg_dump -f` trong container rồi `docker compose cp` lấy file **binary custom format**:

```bash
# Đầu ra -Fc là custom format, phù hợp với pg_restore
docker compose -p pg-compat-lab exec -T db16 \
  pg_dump -U appuser -d appdb -Fc -f /tmp/appdb-before.dump

# Xem danh sách đối tượng trong archive, chưa phải restore drill
docker compose -p pg-compat-lab exec -T db16 \
  pg_restore --list /tmp/appdb-before.dump

# Copy file binary nguyên vẹn sang thư mục lab trên host
docker compose -p pg-compat-lab \
  cp db16:/tmp/appdb-before.dump ./appdb-before.dump
```

File `appdb-before.dump` trên host là một **backup thử nghiệm có dữ liệu**, không được commit hoặc công khai. Với dữ liệu thật, cần kiểm soát quyền, mã hóa và lưu ở nơi độc lập với host/container nguồn theo chính sách backup.

### 11.2. Xác minh backup không chỉ dựa vào exit code

Việc `pg_dump` thành công và `pg_restore --list` đọc được archive là hai dấu hiệu đầu tiên, nhưng **chưa chứng minh mọi bảng/role/extension khôi phục được**. Bước quan trọng hơn sẽ là restore sang **PostgreSQL 17 có volume mới** và query lại dữ liệu.

Có thể ghi checksum file host để kiểm tra truyền/lưu trữ:

```bash
# Linux/macOS có sha256sum hoặc shasum theo hệ điều hành
sha256sum appdb-before.dump
```

Trên PowerShell:

```powershell
Get-FileHash -LiteralPath .\appdb-before.dump -Algorithm SHA256
```

Checksum giúp phát hiện thay đổi bytes nhưng **không chứng minh archive đúng dữ liệu hoặc restore sẽ thành công**. Không chỉ dựa vào hash mà bỏ qua thử phục hồi.

### 11.3. Vì sao không copy trực tiếp volume khi PostgreSQL đang ghi?

Một backup kiểu:

```text
Chạy database đang ghi → copy đệ quy vài thư mục data → coi là backup
```

có thể thu các file ở những thời điểm khác nhau và thiếu WAL/metadata nhất quán. Kết quả có thể **không khôi phục được**. Lab dùng `pg_dump` cho một database nhỏ; với dữ liệu lớn, cần công cụ backup nhất quán được PostgreSQL hỗ trợ và thiết kế RPO/RTO cụ thể.

## 12. Lab C — tạo cluster PostgreSQL 17 mới và restore dữ liệu

### 12.1. Kiểm tra image 17 mà không chạm volume cũ

```bash
docker run --rm --entrypoint postgres postgres:17-alpine --version
```

Lệnh này chỉ in version binary, **không gắn** `db16_data`. Nếu binary là PostgreSQL 17.x còn `db16_data/PG_VERSION` là `16`, không được sửa `compose.yaml` để service 17 khởi chạy trên `db16_data`.

### 12.2. Khởi tạo database đích trên volume riêng

```bash
docker compose -p pg-compat-lab --profile migration \
  up -d --wait db17

docker compose -p pg-compat-lab --profile migration ps
docker compose -p pg-compat-lab --profile migration \
  logs --tail=60 db17
```

Khi `db17_data` là volume mới rỗng, entrypoint PostgreSQL 17 khởi tạo **một cluster 17 mới**, database `appdb` và role `appuser` của lab. Nó **không** tự đọc `db16_data`, vì Compose đã gắn nguồn khác.

Kiểm tra:

```bash
docker compose -p pg-compat-lab --profile migration \
  exec -T db17 psql -U appuser -d appdb -c "SHOW server_version;"

docker compose -p pg-compat-lab --profile migration \
  exec -T db17 sh -c 'cat "$PGDATA/PG_VERSION"'
```

Kết quả dự kiến: server version bắt đầu bằng `17.` và `PG_VERSION=17`. Dữ liệu `lab_orders` chưa có ở DB đích cho đến khi restore.

### 12.3. Copy dump vào container đích

```bash
docker compose -p pg-compat-lab --profile migration \
  cp ./appdb-before.dump db17:/tmp/appdb-before.dump

docker compose -p pg-compat-lab --profile migration \
  exec -T db17 pg_restore --list /tmp/appdb-before.dump
```

Thao tác trên truyền **archive thử nghiệm**, không chia sẻ writable volume giữa hai PostgreSQL server. Trong lab, một tên file backup đủ; production cần version, timestamp, checksum, nguồn snapshot và quản lý quyền.

### 12.4. Restore vào database mới

```bash
docker compose -p pg-compat-lab --profile migration \
  exec -T db17 pg_restore \
  -U appuser -d appdb \
  --no-owner --no-acl --exit-on-error \
  /tmp/appdb-before.dump
```

Giải thích tùy chọn:

- `-U appuser -d appdb`: restore bằng role/db đã được khởi tạo tại cluster mới.
- `--no-owner`: không yêu cầu khôi phục ownership của archive; đối tượng sẽ do role restore sở hữu theo quy tắc tương ứng.
- `--no-acl`: bỏ các lệnh GRANT/REVOKE trong archive; giúp lab tránh phụ thuộc vào cấu hình quyền cụ thể.
- `--exit-on-error`: dừng khi có lỗi SQL thay vì tiếp tục rồi chỉ xem output cuối.

**Cảnh báo production:** Hai cờ `--no-owner --no-acl` phù hợp với **lab đơn giản**, nhưng **không thể dùng để suy ra quyền truy cập production đã được bảo toàn**. Với môi trường thật, phải migrate roles, grants, ownership, extensions, tablespaces và chính sách bảo mật theo kế hoạch. Các công cụ `pg_dumpall`/`pg_restore` có lựa chọn khác tùy nhu cầu.

Lệnh restore này được thiết kế cho **cluster đích mới, chưa có bảng `lab_orders`**. Nếu bạn chạy lại trên DB đã restore, nó có thể báo “relation already exists”. **Không giải quyết bằng cách tự động drop database chứa dữ liệu thật.** Hãy tạo môi trường đích mới cho lần diễn tập tiếp theo hoặc quản lý reset rõ ràng trên dữ liệu lab được phép bỏ.

### 12.5. Kiểm tra data và schema trên PostgreSQL 17

```bash
docker compose -p pg-compat-lab --profile migration \
  exec -T db17 psql -U appuser -d appdb -v ON_ERROR_STOP=1 \
  -c "TABLE lab_orders;"

docker compose -p pg-compat-lab --profile migration \
  exec -T db17 psql -U appuser -d appdb -v ON_ERROR_STOP=1 \
  -c "SELECT COUNT(*) AS total_orders FROM lab_orders;"

docker compose -p pg-compat-lab --profile migration \
  exec -T db17 psql -U appuser -d appdb \
  -c "SHOW server_version;"
```

Kỳ vọng:

```text
order_id=1, note=created-on-16
order_id=2, note=must-survive-upgrade
total_orders=2
server_version=17.x
```

**Đây mới là kết quả học tập quan trọng:** Một PostgreSQL 17 server trên data directory 17 mới có thể đọc lại bảng và dữ liệu được xuất từ PostgreSQL 16 qua logical restore.

Với ứng dụng thực, cần kiểm chứng sâu hơn: schema objects, constraints, indexes, extensions, roles, quyền, truy vấn nghiệp vụ, performance, replication/backup, collation, dữ liệu lớn/LOB, định dạng thời gian và kết nối của API/worker.

### 12.6. Đối chiếu nguồn và đích trước khi cutover

```bash
# Nguồn vẫn là PostgreSQL 16
docker compose -p pg-compat-lab \
  exec -T db16 psql -U appuser -d appdb \
  -c "SELECT COUNT(*) AS source_count FROM lab_orders;"

# Đích là PostgreSQL 17
docker compose -p pg-compat-lab --profile migration \
  exec -T db17 psql -U appuser -d appdb \
  -c "SELECT COUNT(*) AS target_count FROM lab_orders;"
```

Hai kết quả dự kiến cùng là `2`. Nhưng **COUNT(*) bằng nhau không chứng minh toàn bộ dữ liệu giống nhau**. Với bộ dữ liệu nhỏ, ta kiểm tra cả `TABLE lab_orders`; với dữ liệu lớn, cần reconciliation theo key/checksum, constraint validation, row-level sampling và nghiệp vụ.

Nếu sau khi dump bạn ghi thêm dữ liệu vào `db16`, `db17` **không tự nhận các thay đổi**. Lab không triển khai replication/CDC; trong production phải có bước đóng băng ghi hoặc đồng bộ delta trước cutover.

## 13. Lab D — đánh giá tình huống đổi image sai mà không phá dữ liệu

### 13.1. Điều gì xảy ra nếu đổi DB 16 thành image 17 nhưng giữ volume 16?

Giả sử người vận hành sửa:

```yaml
services:
  db16:
    image: postgres:17-alpine
    volumes:
      - db16_data:/var/lib/postgresql/data
```

Data directory ở volume `db16_data` vẫn mang `PG_VERSION=16`, còn binary trong image mới là PostgreSQL 17. PostgreSQL 17 thường **từ chối khởi chạy trực tiếp** trên cluster 16 vì định dạng phiên bản không tương thích; log có thể chứa thông báo đại ý “database files are incompatible with server”.

**Bài lab không yêu cầu thực sự chạy cấu hình sai này.** Mục tiêu là đánh giá rủi ro từ **hai bằng chứng không phá hủy**:

1. `cat "$PGDATA/PG_VERSION"` trên volume nguồn đang dùng PostgreSQL 16 → `16`.
2. `docker run --rm --entrypoint postgres postgres:17-alpine --version` (không mount volume) → binary version `17.x`.

Sự khác biệt major đủ để kết luận: **không dùng một lệnh `up` thông thường để gắn image 17 trực tiếp lên data directory 16**. Chọn đường migration được PostgreSQL hỗ trợ.

### 13.2. Vì sao không thử “cho server 17 ghi vào volume cũ rồi rollback”?

Với dữ liệu thật, thử nghiệm trực tiếp trên volume gốc là rủi ro không cần thiết. Ngay cả khi server mới từ chối, bạn không nên coi một lần khởi động sai là phương pháp kiểm tra tương thích an toàn. Hãy:

- Sao lưu và **restore ra môi trường thử nghiệm tách biệt**.
- Kiểm tra release notes và công cụ nâng cấp được hỗ trợ.
- Dùng volume/host tách biệt để rehearsal.
- Không “sửa” metadata version, xóa WAL hoặc cấp quyền root bừa bãi để ép khởi chạy.

### 13.3. Một container healthy mới cũng có thể là sai database

Giả sử sau lỗi, người vận hành đổi:

```diff
-      - db16_data:/var/lib/postgresql/data
+      - empty_new_data:/var/lib/postgresql/data
```

và `empty_new_data` là volume mới. PostgreSQL 17 có thể **khởi tạo cluster mới và báo healthy**. Nhưng ứng dụng truy vấn `lab_orders` thấy không có bảng/dữ liệu. Đó không phải migration thành công; đó là **một database mới**.

Cần xem cả **`.Mounts.Name/Source/Destination`** và dữ liệu thực:

```bash
docker compose -p pg-compat-lab ps -a
docker volume ls --filter label=com.docker.compose.project=pg-compat-lab
```

Kiểm tra container ID rồi inspect `.Mounts`. Không suy luận volume bị xóa chỉ vì service không nhìn thấy dữ liệu: nó có thể đang dùng **volume khác**.

## 14. Healthcheck, init scripts và migration là ba điều kiện riêng

Trong stack có API, Redis và PostgreSQL:

```yaml
services:
  api:
    image: example/api:1.0  # Cấu hình minh họa, không phải image được cung cấp
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U appuser -d appdb"]
      interval: 5s
      retries: 10
```

Khi `db` healthy, điều Compose biết là **healthcheck đã thành công**. Nó không tự kiểm tra phiên bản schema hay số đơn hàng.

### 14.1. Nên có job migration khi schema cần cập nhật

Một mẫu phụ thuộc:

```yaml
services:
  db:
    image: postgres:17-alpine
    # Khai báo volume, secret và healthcheck theo stack thật.

  migrate:
    image: example/migrator:1.0  # Minh họa
    restart: "no"
    depends_on:
      db:
        condition: service_healthy

  api:
    image: example/api:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully
```

Ở cấu trúc trên:

1. DB phải healthy trước khi migration chạy.
2. Migration phải **hoàn tất với exit code 0**.
3. API mới được Compose khởi động theo điều kiện `service_completed_successfully`.

Đây là **mẫu quan hệ**, không phải hệ thống migration hoàn chỉnh. Trong production cần chọn công cụ quản lý migration, locking/idempotency, transactions, schema compatibility, backup và rollout strategy.

### 14.2. Vẫn phải có retry và kiểm chứng sau startup

`depends_on` chủ yếu điều phối lúc khởi động. Sau khi API đã chạy, database có thể restart, kết nối cũ bị mất hoặc schema đang được nâng cấp. Ứng dụng cần timeout/retry, connection pool reconnection và xử lý lỗi đúng loại.

Nếu database healthy nhưng API còn lỗi:

- Kiểm tra URL/host `db:5432`, DNS Compose network và tài khoản.
- Xem schema migration có thực sự thành công không.
- Xem biến môi trường/secret được tạo lúc container start có đúng không.
- Kiểm tra truy vấn nghiệp vụ, không chỉ `pg_isready`.

## 15. Cutover và rollback: phần khó hơn thay tag image

### 15.1. Phân chia trách nhiệm trước thời điểm chuyển

Một kế hoạch cutover nên xác định rõ:

| Giai đoạn | Trách nhiệm | Bằng chứng |
| --- | --- | --- |
| Preflight | DBA/DevOps/ứng dụng đánh giá phiên bản, backup, extension | Biên bản kiểm tra, bản dump/restore thử |
| Freeze writes hoặc đồng bộ cuối | Chủ sở hữu ứng dụng/DB | Trạng thái không còn writer ngoài kế hoạch |
| Migration | Công cụ và người vận hành phụ trách | Log migration, exit code, đối chiếu dữ liệu |
| Cutover | Đổi connection target/route có kiểm soát | App kết nối đúng DB mới, smoke tests |
| Observe | Theo dõi error, latency, data correctness | Metrics/logs, kiểm thử luồng quan trọng |
| Rollback decision | Nhóm phụ trách và người phê duyệt | Thời điểm quyết định, dữ liệu có phát sinh sau cutover |

### 15.2. Vì sao rollback không chỉ là đổi lại `postgres:16`?

Sau khi PostgreSQL 17 nhận giao dịch mới, có hai trạng thái dữ liệu:

```text
DB16 nguồn (tại thời điểm dump/cutover):   dữ liệu A
DB17 đích (sau cutover):                  dữ liệu A + giao dịch mới B
```

Nếu bạn đổi ứng dụng trở về kết nối DB16 mà không đồng bộ giao dịch B, người dùng có thể **mất những ghi phát sinh sau cutover**. Ngoài ra, nếu đã có schema migration không tương thích ngược, ứng dụng cũ có thể không đọc được DB17.

Vì vậy phải định nghĩa:

- **Rollback window:** trước khi chấp nhận ghi mới, khi dữ liệu có thể restore từ backup, hay khi đã phải dùng phương án forward-fix?
- **Dữ liệu delta:** nếu rollback sau khi có ghi, có cơ chế khôi phục/đồng bộ ngược an toàn không?
- **Application compatibility:** app cũ có tương thích schema mới không?
- **Thời điểm xóa cluster cũ:** không xóa ngay sau khi smoke test đạt; giữ theo retention/backup policy.

Một quy trình rollback chưa tính đến **dữ liệu sau cutover** là chưa đầy đủ.

### 15.3. Không dùng `docker compose down --volumes` như rollback

`down --volumes` có thể xóa named volume do project quản lý. Nó **không** “quay về dữ liệu trước nâng cấp”; nó có thể làm mất luôn nguồn cần khôi phục.

Nếu migration thất bại, ưu tiên giữ nguyên volume nguồn và đích, thu logs/inspect, khôi phục từ backup **tới vị trí phù hợp** theo kế hoạch đã thử. Chỉ dọn tài nguyên khi có xác nhận dữ liệu không còn cần.

## 16. Quy trình áp dụng cho dev, CI và một máy chủ

### 16.1. Phát triển local

Đối với dev:

- Dùng project name/volume riêng cho từng thử nghiệm.
- Thử cả **cluster mới** và **cluster đã có dữ liệu** để bắt lỗi init scripts chỉ chạy một lần.
- Kiểm tra nâng cấp cùng major và qua major bằng **bản sao/dump của dữ liệu giả hoặc đã ẩn danh**.
- Không để một dev thay đổi tag major rồi ghi trực tiếp vào volume dùng chung của nhóm.
- Ghi rõ version/seed/migration trong repo; không dựa vào trạng thái “máy tôi đã chạy được từ tuần trước”.

### 16.2. Kiểm thử tích hợp và CI

Một CI pipeline cho nâng cấp DB nên có ít nhất:

1. Tạo project cô lập, image được pin theo phiên bản test.
2. Khởi tạo DB phiên bản **nguồn** và seed dataset đại diện.
3. Chụp backup hoặc dùng migration được thiết kế.
4. Tạo DB phiên bản **đích** trên volume riêng, restore/migrate.
5. Chạy schema checks, permission tests, integration tests trên API/worker.
6. Lưu exit codes, log restore, thông tin image/digest và artifact kiểm chứng.
7. Cleanup project thử nghiệm, nhưng không dọn artifact cần điều tra trước khi thu log.

Nếu pipeline chỉ dựng một PostgreSQL 17 sạch và chạy test, nó **chưa kiểm tra đường nâng cấp từ PostgreSQL 16 đang có dữ liệu**.

### 16.3. Triển khai trên một máy chủ

Khi dùng Compose trên một host:

- Kiểm tra dung lượng **cả dữ liệu nguồn, backup và đích**. Logical restore có thể cần dung lượng tạm lớn hơn kích thước dump.
- Xác định downtime cho dump/restore, index build và migration.
- Kiểm tra CPU/RAM/I/O để tránh gây lỗi OOM hoặc quá tải trong restore.
- Không publish cổng DB ra Internet chỉ để migration. Có thể chạy utility cùng network hoặc dùng kết nối đã bảo vệ.
- Phân biệt `stop_grace_period` khi dừng DB với trạng thái transaction/backup; đừng gửi SIGKILL chỉ để nâng cấp nhanh hơn.
- Giám sát disk, WAL, database connections, replication (nếu có), locks và lỗi ứng dụng.

## 17. Chẩn đoán sự cố nâng cấp phổ biến

| Triệu chứng | Giả thuyết cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| PostgreSQL 17 không start với volume cũ | `PG_VERSION` là 16, major không tương thích | Không sửa `PG_VERSION`; chọn `pg_upgrade` hoặc dump/restore vào cluster 17 mới |
| Image mới chạy nhưng mất bảng | Service gắn volume khác, DB mới được init | Inspect mounts, project/name/PGDATA; giữ volume cũ, xác minh dữ liệu |
| Đổi `POSTGRES_DB` nhưng DB mới không xuất hiện | Data directory đã khởi tạo; entrypoint bỏ qua init | Dùng SQL/migration có chủ đích |
| Đổi `POSTGRES_PASSWORD_FILE` mà password cũ vẫn dùng được | Role đã tồn tại; file secret không tự thay role password | Thực hiện rotation bằng SQL/quy trình phù hợp |
| Thêm SQL vào `docker-entrypoint-initdb.d` nhưng không chạy | Volume cũ đã có cluster | Chuyển thành migration job có version |
| `pg_restore` lỗi relation exists | Đích không trống hoặc job bị chạy lặp | Tạo đích sạch cho rehearsal; kiểm soát reset, không xóa production tùy tiện |
| `pg_restore` lỗi role does not exist | Chưa chuyển global roles/ownership | Backup/restore globals đúng thứ tự, xét grants, hoặc map roles có chủ đích |
| Extension không tạo được | Image đích thiếu package/phiên bản extension | Kiểm tra extension support, package và migration |
| DB healthy nhưng API lỗi | Schema/driver/config/permission không tương thích | Smoke/integration test, kiểm tra migrations và connection strings |
| Sau thay tag, `server_version` không đổi | Chưa pull image mới, tag vẫn cùng digest hoặc container chưa recreate | So image digest/ID, `pull`/`up`, query server |
| PostgreSQL chạy nhưng `pg_isready` sai | Healthcheck dùng sai host, role, db hoặc quyền | Kiểm tra lệnh health trong container và logs |
| Restore thành công nhưng thiếu dữ liệu mới | Dump chụp lúc app còn ghi; không có delta sync | Xác định freeze writes/cutover, đồng bộ phần thay đổi |
| Dữ liệu cũ còn nhưng API không thấy | `DATABASE_HOST` đang trỏ tới DB mới hoặc project khác | Kiểm tra DNS/service, env thực, mount và dataset |
| Restore bị thiếu quyền | Dùng `--no-owner --no-acl` trong lab hoặc chưa đưa roles/grants | Quản lý ownership và quyền production riêng |
| Rollback làm mất đơn hàng mới | Các ghi mới chỉ có ở DB đích | Kích hoạt quy trình rollback có data reconciliation, không đổi connection về nguồn theo cảm tính |
| Copy nóng volume không restore được | Backup vật lý không nhất quán | Dùng công cụ backup PostgreSQL được hỗ trợ, backup/WAL đúng cách |
| Cluster mới không khởi tạo | Secret file bị thiếu, path/quyền sai, dung lượng hết | Đọc `logs`, `config`, mount, disk, secrets |
| Nâng cấp chậm hoặc timeout | Dữ liệu lớn, index build, CPU/I/O, lock | Tính dung lượng/thời gian, rehearsal, giám sát và điều chỉnh kế hoạch |

### 17.1. Bộ lệnh điều tra không phá hủy trong lab

```bash
docker compose -p pg-compat-lab --profile migration config --quiet
docker compose -p pg-compat-lab --profile migration ps -a
docker compose -p pg-compat-lab --profile migration logs --tail=100 db16 db17
docker compose -p pg-compat-lab images
docker volume ls --filter label=com.docker.compose.project=pg-compat-lab

# PostgreSQL server version nguồn
docker compose -p pg-compat-lab exec -T db16 \
  psql -U appuser -d appdb -c "SHOW server_version;"

# PostgreSQL server version đích
docker compose -p pg-compat-lab --profile migration exec -T db17 \
  psql -U appuser -d appdb -c "SHOW server_version;"
```

Nếu service đã dừng, `exec` không chạy được; khi đó xem `ps -a`, `logs` và `docker inspect` trước khi quyết định start lại.

### 17.2. Inspect mount của từng cluster

Trong bash/zsh:

```bash
old_id="$(docker compose -p pg-compat-lab ps -q db16)"
new_id="$(docker compose -p pg-compat-lab --profile migration ps -q db17)"

docker inspect --format '{{json .Mounts}}' "$old_id"
docker inspect --format '{{json .Mounts}}' "$new_id"
```

Trong PowerShell:

```powershell
$oldId = docker compose -p pg-compat-lab ps -q db16
$newId = docker compose -p pg-compat-lab --profile migration ps -q db17

docker inspect --format '{{json .Mounts}}' $oldId
docker inspect --format '{{json .Mounts}}' $newId
```

Kỳ vọng `db16` dùng `db16_data`, `db17` dùng `db17_data`, cùng destination `/var/lib/postgresql/data`. **Trùng destination không phải là trùng source**. Nếu hai service đang trỏ vào cùng một nguồn dữ liệu PGDATA, dừng lại để đánh giá; **không được để hai PostgreSQL server cùng ghi vào một cluster directory**.

### 17.3. Đọc lỗi khởi động đúng thời điểm

Docker có thể tạo container nhưng tiến trình DB thoát ngay. Khi đó:

```bash
docker compose -p pg-compat-lab --profile migration ps -a
docker compose -p pg-compat-lab --profile migration logs --timestamps --tail=100 db17
```

Với container đã tạo, `docker inspect .State.ExitCode` và `.State.Error` có thể bổ sung thông tin, nhưng `State.Error` rỗng không chứng minh ứng dụng không lỗi. Log PostgreSQL là nguồn quan trọng để đọc lý do server từ chối data directory, permission hoặc extension.

Không xóa/recreate quá sớm làm mất metadata của container cũ trước khi thu bằng chứng.

## 18. Bài tập đánh giá tình huống

### Câu 1. Cập nhật patch hay major?

Một cluster đang dùng PostgreSQL 16.x, nhóm muốn đổi sang một image PostgreSQL 16.x mới hơn. Có bắt buộc dump/restore toàn bộ chỉ vì minor tăng không?

**Đáp án gợi ý:** Không mặc nhiên. Cùng major PostgreSQL thường hỗ trợ sử dụng data directory cũ, nhưng vẫn cần đọc release notes, backup, kiểm tra extension/config và test trên dữ liệu đại diện. Không gọi đó là “an toàn tuyệt đối” hoặc quên kiểm tra image digest.

### Câu 2. Đổi 16 → 17 rồi chạy `up`

Volume gốc có `PG_VERSION=16`. Người vận hành đổi image thành `postgres:17-alpine` nhưng giữ nguyên mount target/source. Có nên chạy ngay trên production?

**Đáp án:** Không. PostgreSQL 17 không trực tiếp dùng cluster 16 như một patch upgrade. Cần `pg_upgrade` hoặc logical dump/restore theo quy trình được hỗ trợ, có backup và rehearsal.

### Câu 3. Tại sao DB mới healthy nhưng thiếu đơn hàng?

Sau khi đổi tag, admin cũng đổi `db_data` thành `db_data_v2`. DB mới healthy, nhưng không thấy bảng `orders`. Dữ liệu cũ chắc chắn đã mất chưa?

**Đáp án:** Chưa. Có thể container đang dùng một **named volume mới** đã được khởi tạo sạch, trong khi volume cũ vẫn tồn tại. Xem project name, `docker volume ls` và `docker inspect .Mounts`, sau đó kiểm chứng nguồn dữ liệu cũ trước khi quyết định hành động.

### Câu 4. Đổi password trong env file

PostgreSQL đã có cluster trên volume. Nhóm thay `POSTGRES_PASSWORD_FILE` sang file chứa password mới rồi recreate container. Mật khẩu role `appuser` tự đổi không?

**Đáp án:** Không mặc nhiên. Biến này phục vụ quá trình khởi tạo ban đầu. Với role đang tồn tại, cần quy trình rotation/SQL quản trị có quyền thích hợp và kiểm thử kết nối.

### Câu 5. Bổ sung init script

Nhóm thêm `/docker-entrypoint-initdb.d/002-new-tables.sql` và `docker compose restart db`. Script có tự chạy lên database đã dùng 2 năm không?

**Đáp án:** Không theo cơ chế init ban đầu. Volume đã có cluster; cần migration job đã version hóa và kiểm soát dữ liệu, không reset volume để chạy init scripts.

### Câu 6. Backup có nghĩa là một file tồn tại?

`pg_dump -Fc` đã tạo file `orders.dump`, nhưng nhóm chưa thử restore. Có thể coi đủ điều kiện nâng cấp production không?

**Đáp án:** Chưa. Cần xác minh dump hoàn tất, đủ phạm vi (roles/extensions/database liên quan), file toàn vẹn, restore thực tế trên đích độc lập và kiểm thử nghiệp vụ/RPO/RTO.

### Câu 7. Hai cluster và hai volume

Trong lab, cả `db16` và `db17` đều lắng nghe cổng 5432 bên trong container nhưng không publish host port. Điều này có xung đột không?

**Đáp án:** Không vì mỗi container có network namespace riêng; client trong cùng Compose network gọi `db16:5432` hoặc `db17:5432`. Không cần publish hai host port để thực hành restore.

### Câu 8. Restore có data nhưng chưa có roles

Một dump custom-format được restore với `--no-owner --no-acl` và dữ liệu đúng. Có thể khẳng định quyền truy cập production đã được giữ nguyên?

**Đáp án:** Không. Hai tùy chọn đó cố ý bỏ ownership và grants của archive trong lab. Production cần kế hoạch khôi phục roles/permissions, secret và policy truy cập.

### Câu 9. Healthcheck đã đạt

`pg_isready` báo DB 17 healthy. API gọi bảng `orders` lại lỗi “relation does not exist”. Nên đổi `depends_on` về `service_started` không?

**Đáp án:** Không. `pg_isready` chỉ kiểm tra database sẵn sàng nhận kết nối; schema chưa được migrate/restore phù hợp. Cần chạy migration đúng, kiểm tra schema/data và chỉ cho API start sau điều kiện nghiệp vụ tương ứng.

### Câu 10. Đã cutover rồi có giao dịch mới

DB17 đã nhận thêm 100 đơn hàng sau cutover. Nhóm muốn rollback bằng cách đổi API về DB16 cũ. Có vấn đề gì?

**Đáp án:** Các đơn hàng mới có thể chỉ nằm ở DB17; quay về DB16 sẽ mất chúng khỏi góc nhìn hệ thống. Phải có kế hoạch đồng bộ/khôi phục dữ liệu delta, rollback window và xác nhận tính tương thích của ứng dụng/schema.

### Câu 11. Cập nhật image nhưng server version không đổi

Chạy `docker compose pull db16`, sau đó `up -d`, nhưng `SHOW server_version` vẫn đúng phiên bản cũ. Lỗi chắc chắn do volume không chịu cập nhật?

**Đáp án:** Không. Có thể registry tag chưa thay digest, container chưa recreate hoặc đang kiểm tra nhầm project/DB. Volume không phải nơi chứa binary PostgreSQL. Cần so image tag/digest, ID, container và server version thực.

### Câu 12. Hai PostgreSQL cùng dùng một volume

Người học đề xuất chạy service `db16` và `db17` cùng lúc, cả hai gắn `db_data:/var/lib/postgresql/data` để thử xem dữ liệu có đồng bộ không. Có nên làm?

**Đáp án:** Không. Hai server PostgreSQL không được cùng thao tác ghi lên một cluster directory; còn có vấn đề major incompatibility. Muốn thử major mới, tạo **volume đích riêng** và dùng migration/restore được hỗ trợ.

## 19. Checklist đánh giá và nâng cấp image database

- [ ] Tôi biết phiên bản **server đang chạy**, image tag/digest, Engine/Compose và phiên bản đích.
- [ ] Tôi phân loại thay đổi: **cùng major**, **khác major**, **đổi biến thể OS** hay **đổi engine/fork**.
- [ ] Tôi đã xác định đúng project name, service, `PGDATA`, mount source và named volume đang chứa dữ liệu thật.
- [ ] Tôi hiểu image đổi **không tự biến volume cũ thành cluster major mới**.
- [ ] Tôi không sửa `PG_VERSION` hoặc mount dữ liệu cũ trực tiếp sang binary major mới để “thử”.
- [ ] Tôi không nhầm cluster mới initialize từ volume rỗng với cluster cũ đã nâng cấp.
- [ ] Tôi biết `POSTGRES_DB`, `POSTGRES_USER`, password và init scripts có vai trò ở lần khởi tạo đầu, không tự migrate database cũ.
- [ ] Tôi kiểm kê extension, schema, locale/collation, role/grant, driver/ORM và ứng dụng phụ thuộc.
- [ ] Tôi có backup nhất quán, được bảo vệ và **đã thử restore** trên môi trường độc lập.
- [ ] Tôi đã đo dung lượng disk/RAM và thời gian dump/restore/index build để lập kế hoạch downtime/RPO/RTO.
- [ ] Tôi có quy trình quản lý ghi phát sinh giữa thời điểm dump và cutover.
- [ ] Tôi giữ riêng volume nguồn và volume đích trong rehearsal; không cho hai PostgreSQL server cùng ghi vào PGDATA.
- [ ] Tôi dùng healthcheck để đo sẵn sàng **mức kết nối**, nhưng còn chạy migration và integration tests để xác minh schema/nghiệp vụ.
- [ ] Tôi kiểm tra dữ liệu bằng truy vấn, ràng buộc, sample/checksum và quyền, không chỉ dựa vào `COUNT(*)`.
- [ ] Tôi có kế hoạch rollback tính đến **các ghi mới sau cutover** và schema compatibility.
- [ ] Tôi không đưa password thật vào Compose YAML, image, Git, log hoặc dump được chia sẻ không kiểm soát.
- [ ] Tôi không dùng `docker compose down --volumes` để rollback hay xử lý mọi lỗi khởi động database.
- [ ] Tôi thu logs/inspect/image digest trước khi recreate/xóa container trong một sự cố.

## 20. Dọn lab an toàn và kết luận

### 20.1. Thu bằng chứng trước khi dọn

Khi đã hoàn thành thực hành, giữ những kết quả:

```bash
docker compose -p pg-compat-lab --profile migration ps -a
docker compose -p pg-compat-lab --profile migration images
docker compose -p pg-compat-lab --profile migration logs --tail=30 db16 db17
docker volume ls --filter label=com.docker.compose.project=pg-compat-lab
```

Trong lab có file `appdb-before.dump` trên host. Nó là bản backup test để có thể thử restore lần nữa; **không được tự động xóa** trong thao tác dọn container.

### 20.2. Dừng container nhưng giữ hai named volume

```bash
docker compose -p pg-compat-lab --profile migration down
```

Theo mặc định, `down` dừng và gỡ container/network của project, **không xóa named volume** `db16_data`/`db17_data`. Bạn có thể kiểm tra lại:

```bash
docker volume ls --filter label=com.docker.compose.project=pg-compat-lab
```

Chỉ khi **chắc chắn** cả hai volume và file dump là dữ liệu lab được phép bỏ, mới cân nhắc thao tác xóa có phạm vi chính xác. Không đưa `down --volumes` vào script chạy tự động mà không có guard, nhất là trong môi trường chia sẻ với database thật.

### 20.3. Cái gì đã được chứng minh trong lab?

| Quan sát | Ý nghĩa |
| --- | --- |
| `db16` có `PG_VERSION=16` và dữ liệu `lab_orders` | Cluster cũ thật sự có dữ liệu cần giữ |
| `pg_dump -Fc` tạo archive đọc được | Có bản xuất logic của một database |
| `db17` có `PG_VERSION=17` trên **volume khác** | Cluster major mới được khởi tạo độc lập |
| `pg_restore` vào DB17 thành công | Dữ liệu/schema lab đã chuyển được qua major |
| Truy vấn DB17 trả lại hai đơn hàng | Mức tương thích cần thiết cho bộ dữ liệu nhỏ đã được xác minh |
| DB16 vẫn đọc dữ liệu cũ | Volume nguồn không bị dùng trực tiếp làm data directory 17 |

**Không có gì trong lab chứng minh** rằng một database production với hàng TB dữ liệu, nhiều roles/extensions, logical replication, collation riêng hoặc workload ghi liên tục có thể nâng cấp với cùng thời gian hay chính sách. Cần rehearsal trên bản sao đại diện và tuân thủ tài liệu chính thức của phiên bản/engine triển khai.

**Ghi nhớ:** Đánh giá nâng cấp image database phải bắt đầu từ **dữ liệu đang có**, không phải chỉ từ tag Docker. Với PostgreSQL, **minor trong cùng major** thường sử dụng được data directory hiện tại sau khi kiểm tra điều kiện; **thay major** đòi hỏi phương án nâng cấp dữ liệu được hỗ trợ như `pg_upgrade` hoặc logical dump/restore. Luôn xác minh **image/binary version, `PG_VERSION`, đúng volume, init semantics, extensions, schema, backup đã thử restore và dữ liệu sau cutover**. Một container `healthy` chỉ chứng minh phép healthcheck đạt; nó không chứng minh dữ liệu cũ được bảo toàn hay ứng dụng đã tương thích. Quy trình tốt giữ được **đường quay lại an toàn**, chứ không chỉ khởi động được một container mới.
