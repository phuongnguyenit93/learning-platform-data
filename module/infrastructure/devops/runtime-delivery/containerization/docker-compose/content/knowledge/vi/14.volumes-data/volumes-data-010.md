# Volume và dữ liệu

## Tránh coi việc dữ liệu còn tồn tại là bằng chứng đã có bản sao lưu

Một người học Docker Compose có thể chạy **docker compose down**, khởi động lại stack và thấy dữ liệu PostgreSQL, Redis hoặc ứng dụng vẫn còn. Quan sát đó chứng minh rằng dữ liệu **đã tồn tại qua một thao tác thay container**, nhưng **không chứng minh đã có bản sao lưu (backup)**. Nếu volume bị xóa, ổ đĩa Docker hỏng, dữ liệu bị ghi sai hoặc mã độc mã hóa cả thư mục dữ liệu, không nhất thiết còn điểm khôi phục độc lập.

Đây là một ranh giới vận hành quan trọng của chương **Volume và dữ liệu** trong module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu của module là khai báo và vận hành stack nhiều container với service, network, volume, biến môi trường, healthcheck, phụ thuộc, secrets và xử lý sự cố, để môi trường phát triển hoặc kiểm thử tích hợp có thể tái tạo. **Khả năng tái tạo container từ image và Compose không đồng nghĩa khả năng tái tạo dữ liệu nghiệp vụ đã phát sinh trong container.**

Thông điệp xuyên suốt bài học:

> **Dữ liệu còn tồn tại là bằng chứng về tính bền vững trong điều kiện vừa thử; bản sao lưu chỉ đáng tin khi có bản sao phù hợp, độc lập với nguồn gốc sự cố, và đã kiểm chứng có thể phục hồi.**

Bài này hướng dẫn cách phân biệt persistence với backup; đánh giá những lỗi mà volume không bảo vệ được; thực hiện bài lab PostgreSQL với **named volume**; tạo logical dump bằng **pg_dump**, sao chép artifact ra khỏi volume; rồi khôi phục sang **một project Compose khác** để xác nhận dữ liệu. Các thao tác được trình bày như hướng dẫn thực hành; trong bước tạo tài liệu này chúng không được chạy trên Docker Engine thật.

### 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích khác biệt giữa **container writable layer**, **named volume**, **bind mount**, **backup artifact** và **điểm khôi phục**.
2. Nêu được tại sao **restart**, **recreate**, **docker compose down** hoặc dữ liệu còn nguyên sau vài lần khởi động **không chứng minh khả năng khôi phục sau mất volume**.
3. Xác định những failure domain cần chống chịu: xóa nhầm volume, lỗi host/ổ đĩa, corruption logic, mã độc, lỗi nâng cấp và mất cấu hình/secret.
4. Định nghĩa **RPO**, **RTO**, phạm vi dữ liệu và tiêu chí một bản sao lưu dùng được.
5. Tạo PostgreSQL logical backup ra tệp độc lập với named volume và quản lý tệp bằng checksum, metadata, vị trí lưu và phân quyền.
6. Kiểm thử **restore** trong project Compose cô lập, đối chiếu dữ liệu được khôi phục với snapshot tại thời điểm backup.
7. Phân biệt backup nhất quán của database với cách sao chép trực tiếp thư mục data khi service còn ghi.
8. Chọn cách cleanup an toàn, không sử dụng **down -v** hay **docker volume rm** theo phản xạ.

### 2. Volume giải quyết vấn đề gì, và không giải quyết gì?

Một image chứa chương trình, thư viện và filesystem ban đầu để tạo container. Container có một lớp ghi riêng, nhưng lớp đó thường **không phải nơi phù hợp để lưu dữ liệu nghiệp vụ lâu dài**: khi container bị xóa và tạo lại, thay đổi chỉ nằm trong writable layer của container cũ không được tự chuyển sang container mới.

Docker volume đưa dữ liệu ra khỏi vòng đời writable layer của một container. Trong Compose, ví dụ:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
~~~

Đường dẫn **/var/lib/postgresql/data** của PostgreSQL trong ví dụ được đặt trên **named volume**. Khi container db bị recreate với cùng volume, dữ liệu đã ghi vào volume có thể tiếp tục được dùng. Đó là **persistence**: dữ liệu bền hơn vòng đời container.

Tuy nhiên, nếu named volume vẫn nằm trên một host hoặc cùng hệ thống storage bị hỏng, khả năng khôi phục vẫn có thể bằng không. Một volume không tự chứa lịch sử các phiên bản trước khi bị xóa, cũng không tự có bản sao ở vùng lưu trữ độc lập.

| Thành phần | Điều nó cung cấp | Điều nó không tự bảo đảm |
|---|---|---|
| **Container writable layer** | Nơi tiến trình ghi tệp không được mount ra ngoài | Không bảo đảm dữ liệu còn sau khi xóa/recreate container |
| **Named volume** | Dữ liệu tách khỏi writable layer, thường được tái sử dụng khi recreate | Không tự tạo phiên bản lịch sử, bản sao ngoài host hoặc restore point |
| **Bind mount** | Gắn thư mục/tệp máy host vào container | Dữ liệu vẫn có thể hỏng, bị xóa hoặc mất cùng host; không tự là backup |
| **Image** | Đóng gói ứng dụng để tạo container mới | Không chứa các transaction phát sinh trong database volume khi chạy |
| **Healthcheck** | Đánh giá một số dấu hiệu hoạt động/readiness của tiến trình | Không chứng minh bản sao lưu tồn tại hoặc dữ liệu có thể restore |
| **Backup artifact** | Bản dữ liệu được xuất/sao chép theo một phương án khôi phục xác định | Vẫn cần kiểm tra tính nhất quán, toàn vẹn, phạm vi, quyền và điểm lưu độc lập |
| **Restore test** | Bằng chứng một quy trình khôi phục cụ thể đã hoạt động | Chỉ có giá trị trong phạm vi phiên bản, dữ liệu và tình huống đã kiểm thử |

**Ghi nhớ:** Một ổ đĩa RAID, volume được host mount hoặc dữ liệu còn nguyên sau khi khởi động lại **có thể cải thiện khả năng sẵn sàng**, nhưng không tự giải quyết nhu cầu khôi phục phiên bản dữ liệu trước khi hỏng hoặc bị xóa. Replication cũng không luôn thay backup: lỗi xóa logic hoặc transaction sai có thể được sao chép sang replica.

### 3. Vì sao các phép thử “dữ liệu vẫn còn” chưa đủ?

Giả sử một service database được dùng trong môi trường kiểm thử tích hợp. Sau khi ghi dữ liệu, bạn chạy:

~~~bash
docker compose down
docker compose up -d
~~~

Dữ liệu còn nguyên là kết quả hợp lý khi named volume vẫn được mount trở lại. Nhưng phép thử chỉ kiểm tra đường đi:

~~~mermaid
flowchart TD
    A["Ghi dữ liệu vào named volume"] --> B["Xóa/recreate container"]
    B --> C["Mount lại chính volume cũ"]
    C --> D["Dữ liệu vẫn đọc được"]
    D --> E["Kết luận đúng: persistence hoạt động"]
    D -. "Không suy ra" .-> F["Có bản sao độc lập và đã thử restore"]
~~~

Hãy đối chiếu các sự cố:

| Tình huống | Dữ liệu trên volume hiện tại còn không? | Có thể cần backup? |
|---|---|---|
| **docker compose restart db** | Thường còn | Có, để chống các sự cố khác |
| **docker compose up --force-recreate db** với cùng named volume | Thường còn | Có |
| **docker compose down**, rồi **up** cùng project | Named volume được giữ mặc định nên thường còn | Có |
| **docker compose down -v** với volume do project quản lý | Có thể bị xóa | **Có**; cần bản sao khôi phục được |
| Xóa nhầm một bảng hoặc chạy migration sai | Volume vẫn có nhưng dữ liệu đã sai | **Có**, cần điểm dữ liệu trước lỗi |
| Hỏng ổ đĩa hoặc mất Docker data-root | Volume local có thể mất | **Có**, tốt nhất có bản sao khác failure domain |
| Mã độc có quyền sửa cả volume và thư mục backup cạnh đó | Cả dữ liệu gốc lẫn bản sao cùng vị trí có thể bị hỏng | Cần bản sao được cách ly/bảo vệ phù hợp |
| Database được replication sang node khác | Bản sao replica có thể có cùng lỗi logic | Cần backup/point-in-time recovery theo mục tiêu |
| File backup tạo được nhưng chưa thử restore | Chưa biết có khôi phục được không | **Phải kiểm chứng** |

**Không nên biến một thử nghiệm thành một kết luận mạnh hơn điều nó đo được.** Healthcheck trả healthy chỉ chứng minh câu lệnh kiểm tra đạt ở thời điểm đó. Dữ liệu còn qua recreate chỉ chứng minh volume vẫn tồn tại qua recreate đó. Còn “có backup” là một khẳng định cần bằng chứng bổ sung.

### 4. Một bản sao lưu có thể tin cậy cần những bằng chứng nào?

Một quy trình backup có thể được đánh giá theo các lớp:

1. **Có artifact cụ thể:** tệp dump, bộ snapshot hoặc các đối tượng backup tồn tại ở nơi được xác định.
2. **Đúng phạm vi:** chứa database/tables, dữ liệu người dùng, tệp upload và metadata cần thiết; không bỏ quên thành phần phụ thuộc khi restore.
3. **Nhất quán:** được tạo bằng cơ chế phù hợp với workload. Với PostgreSQL đang chạy, một **pg_dump** cho một database dùng snapshot nhất quán ở mức logic; sao chép tùy ý các tệp PostgreSQL đang ghi không cung cấp bảo đảm đó.
4. **Độc lập khỏi nguồn lỗi dự kiến:** không chỉ là một tệp nằm ngay trong **cùng volume** hoặc cùng đĩa bị đe dọa.
5. **Kiểm tra được toàn vẹn:** có metadata/checksum và quy trình phát hiện tệp thiếu, bị sửa hoặc bị cắt cụt.
6. **Khôi phục được:** đã chạy một **restore test** ở nơi riêng và xác nhận cấu trúc cùng dữ liệu nghiệp vụ quan trọng.
7. **Truy cập được khi xảy ra sự cố:** có quyền, khóa giải mã, hướng dẫn, phiên bản phần mềm tương thích và con người chịu trách nhiệm.
8. **Đáp ứng thời gian:** điểm dữ liệu và thời gian phục hồi đạt **RPO/RTO** đã thống nhất.

Ví dụ, một tệp **labdb.dump** còn nguyên trong thư mục **./backups** của cùng laptop là **một backup artifact local hữu ích cho việc thử restore**, nhưng **chưa đủ** để bảo đảm phục hồi khi laptop hỏng hoặc bị chiếm quyền toàn bộ. Đối với dữ liệu quan trọng, phải lưu thêm ở vùng độc lập, quản lý retention và quyền truy cập.

### 5. RPO, RTO và khoảng trống giữa “có file” với “phục hồi được”

Hai chỉ số cần đưa vào yêu cầu vận hành:

- **RPO (Recovery Point Objective):** mức dữ liệu tối đa chấp nhận mất, đo bằng thời gian từ thời điểm khôi phục đến thời điểm sự cố. Nếu chỉ backup mỗi 24 giờ, sự cố ngay trước lượt backup tiếp theo có thể khiến mất gần 24 giờ dữ liệu phát sinh (trong điều kiện không có WAL/replication phục vụ khôi phục thời điểm).
- **RTO (Recovery Time Objective):** khoảng thời gian mục tiêu để đưa dịch vụ về trạng thái sử dụng được sau sự cố. Có file backup không chứng minh restore, kiểm tra và cập nhật ứng dụng sẽ hoàn tất trong RTO.

Một ví dụ giả định:

| Yêu cầu | Thiết kế cần xem xét |
|---|---|
| RPO tối đa **24 giờ** | Lịch backup nhất quán ít nhất phù hợp 24 giờ, theo dõi backup thành công và độ trễ |
| RPO **15 phút** | Backup định kỳ đơn lẻ mỗi ngày không đủ; có thể cần WAL archiving/PITR hoặc phương án tương đương |
| RTO **2 giờ** | Đo thực tế thời gian cấp hạ tầng, tải backup, restore, migration, test và chuyển traffic |
| Lưu **30 ngày** lịch sử | Chính sách retention và dung lượng, bảo vệ khỏi xóa ngoài ý muốn, kiểm tra restore các điểm khác nhau |
| Chống mất toàn bộ host | Bản sao ở storage/failure domain khác với volume nguồn |
| Chống sửa/xóa ác ý | Quyền tách biệt, bảo vệ xóa/immutable retention khi phù hợp, mã hóa và giám sát |

**Lưu ý:** Các con số này chỉ minh họa cách ra quyết định, không phải cam kết mặc định của Docker Compose hay PostgreSQL. Hệ thống thực tế cần đánh giá workload, giá trị dữ liệu, tốc độ tăng trưởng, yêu cầu bảo mật và chi phí.

### 6. Chọn cơ chế backup theo loại dữ liệu

| Dạng dữ liệu | Hướng backup phù hợp | Tránh nhầm lẫn |
|---|---|---|
| PostgreSQL | **pg_dump/pg_restore** cho logical backup; physical backup kết hợp WAL cho trường hợp PITR cần thiết | Không **tar/cp** tùy tiện **PGDATA** khi PostgreSQL còn ghi |
| MySQL/MariaDB | Công cụ dump hoặc backup nhất quán được hỗ trợ theo engine và storage engine | Copy file data live mà không có snapshot/lock nhất quán |
| Redis | RDB/AOF theo cấu hình và nhu cầu phục hồi; lưu artifact/snapshot độc lập | Có AOF trong cùng volume chưa có nghĩa có backup ngoài host |
| File upload trên named volume/bind mount | Backup tệp với snapshot/quiesce hoặc cách khóa trạng thái phù hợp | Sao chép khi ứng dụng đang ghi có thể tạo bản không nhất quán |
| Object storage | Versioning, replication, backup/export theo rủi ro và retention | Replication không mặc nhiên bảo vệ lỗi logic/xóa lan truyền |
| Compose config, image refs, migrations, secrets | Lưu source/config trong hệ thống quản lý phù hợp; quản lý secrets qua vault/secret store và khả năng khôi phục | Backup data mà không thể dựng đúng image, role, secret hoặc phiên bản schema vẫn có thể không phục hồi dịch vụ |

Trong một ứng dụng gồm **database + file upload**, việc backup từng phần vào hai thời điểm khác nhau có thể khiến database tham chiếu đến tệp chưa tồn tại trong bản backup, hoặc tệp có mà metadata không có. Với dữ liệu cần nhất quán liên service, phải thiết kế snapshot/transaction boundary hoặc thao tác tạm dừng ghi phối hợp.

### 7. Bài lab: named volume vẫn tồn tại, nhưng phải có backup để restore

Ta dựng hai service:

- **db:** PostgreSQL 16 Alpine, dữ liệu ở named volume **pg_data**, sử dụng một secret file local cho mật khẩu khởi tạo, có healthcheck.
- **inspector:** PostgreSQL client image để kết nối db bằng tên service, chứng minh dữ liệu thực sự có thể đọc từ network Compose và giúp đối chiếu source/restore.

Ta sẽ tạo bảng **ledger**, ghi số **100**, lấy bản dump, sửa nguồn thành **200**, rồi restore dump vào **project độc lập** để kiểm tra điểm khôi phục vẫn là **100**. Đây là bằng chứng mạnh hơn việc chỉ chạy **down/up** thấy bảng còn nguyên.

#### 7.1. Điều kiện và ranh giới an toàn

Cần Docker Engine đang chạy, Docker Compose v2, kết nối mạng để pull image lần đầu, terminal và trình soạn thảo. Các lệnh trong bài là ví dụ cho môi trường lab local hoặc test không chứa dữ liệu thật; **không thực hiện thao tác xóa volume, restore ghi đè hoặc nâng cấp database trên hệ thống thật khi chưa có quy trình được phê duyệt**.

Cấu trúc thư mục:

~~~text
volume-backup-lab/
├── compose.yaml
├── .gitignore
├── secrets/
│   └── pg_password.txt
└── backups/
    └── (ban đầu rỗng)
~~~

Bạn có thể tự tạo thư mục/tệp trong trình soạn thảo. Tất cả lệnh **docker compose** ở dưới chạy **từ thư mục volume-backup-lab**. Thư mục **backups/** trong project là nơi lưu bản dump đầu tiên để học kiểm tra/restore; với dữ liệu quan trọng, bước tiếp theo phải chép nó sang storage độc lập, không chỉ giữ trong thư mục project trên cùng máy.

Nội dung **secrets/pg_password.txt** chỉ dành cho lab:

~~~text
lab-only-change-this-password
~~~

Đừng commit password thật. Nội dung ví dụ là mật khẩu không an toàn cho production; mọi hệ thống có dữ liệu thật phải dùng credential đủ mạnh, phân quyền và quy trình secret management thích hợp.

Nội dung **.gitignore**:

~~~gitignore
secrets/
backups/
~~~

**.gitignore không phải biện pháp bảo mật** nếu tệp đã bị commit trước đó, bị sao chép ở nơi khác hoặc quyền đọc tệp quá rộng. Hãy hạn chế quyền đọc cả secrets và backups, và bảo vệ chúng trong storage tương ứng.

#### 7.2. Tạo compose.yaml

~~~yaml
name: volume-backup-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d labdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  inspector:
    image: postgres:16-alpine
    command: ["sh", "-c", "sleep 3600"]
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy

secrets:
  db_password:
    file: ./secrets/pg_password.txt

volumes:
  pg_data:
~~~

**Những đặc điểm cần ghi nhớ:**

- **pg_data** là named volume. PostgreSQL 16 lưu dữ liệu dưới **/var/lib/postgresql/data** trong ví dụ.
- **POSTGRES_PASSWORD_FILE** cho PostgreSQL official image đọc mật khẩu khởi tạo từ file secret. **Secret này không phải một hệ thống quản lý mật khẩu tập trung**; tệp nguồn vẫn phải được bảo vệ.
- **pg_isready** kiểm tra sự sẵn sàng nhận kết nối PostgreSQL; nó **không chứng minh backup tồn tại** và cũng không phải bài test đầy đủ quyền/query.
- **inspector** dùng cùng default network nên truy cập database qua tên service **db**. Không service nào publish port PostgreSQL ra host.
- **POSTGRES_USER**, **POSTGRES_DB** và mật khẩu khởi tạo chỉ được official entrypoint dùng để tạo cluster/role khi thư mục data **chưa được khởi tạo**. Thay các biến/tệp mật khẩu sau đó **không tự đổi role hoặc database trong volume cũ**.
- Volume được quản lý theo project. Với tên project trong file, volume thực tế thường có dạng **volume-backup-lab_pg_data**; dùng **docker volume ls** hoặc **docker volume inspect** để kiểm tra thay vì đoán trong tình huống có **-p** hay volume external.

#### 7.3. Khởi động và quan sát volume

~~~bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps
docker volume ls
docker compose logs --tail=40 db
~~~

Đợi **db** healthy. Healthcheck chỉ là bước kiểm tra sẵn sàng, không phải test backup.

Kiểm tra volume:

~~~bash
docker volume inspect volume-backup-lab_pg_data
~~~

Kết quả có thể cho biết driver và vị trí mount của Docker Engine. **Không thao tác trực tiếp trên Mountpoint để copy/delete file PostgreSQL đang chạy**: đường dẫn host và backend storage có thể khác nhau tùy Docker Desktop, rootless Docker hoặc hệ thống lưu trữ.

#### 7.4. Tạo dữ liệu gốc

Chạy từ terminal tại thư mục project. Lệnh dưới đây được viết cho shell ngoài hỗ trợ cách trích dẫn dùng dấu nháy đơn; trên PowerShell/Windows có thể cần điều chỉnh cách truyền dấu nháy tới chương trình Docker, nhưng mục tiêu vẫn là chạy các lệnh **psql** bên trong container.

Tạo bảng và một bản ghi:

~~~bash
docker compose exec -T db sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h 127.0.0.1 -U app -d labdb -v ON_ERROR_STOP=1 -c "CREATE TABLE IF NOT EXISTS ledger (id integer PRIMARY KEY, amount integer NOT NULL); INSERT INTO ledger (id, amount) VALUES (1, 100) ON CONFLICT (id) DO UPDATE SET amount = EXCLUDED.amount;"'
~~~

Kiểm tra từ **inspector** qua tên service **db**:

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d labdb -Atc "SELECT amount FROM ledger WHERE id = 1"'
~~~

Kỳ vọng:

~~~text
100
~~~

Dữ liệu **100** nằm trong PostgreSQL data files trên **pg_data**. Cả lệnh kiểm tra network và healthcheck đều hoạt động, nhưng **chưa có bản dump/backup nào** chỉ vì những bước này thành công.

#### 7.5. Quan sát persistence mà chưa gọi đó là backup

Với project lab này, có thể kiểm chứng volume tồn tại qua thao tác dừng/tạo lại container:

~~~bash
docker compose down
docker compose up -d
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d labdb -Atc "SELECT amount FROM ledger WHERE id = 1"'
~~~

Kết quả vẫn có thể là **100**. **Giải thích đúng:** Docker Compose đã giữ named volume **pg_data** khi **down** và mount lại cho PostgreSQL ở lần **up**. Đây là phép thử **persistence qua container lifecycle**, **không phải phép thử khôi phục từ bản sao lưu**.

Nếu named volume bị xóa vì thao tác khác, cùng chuỗi **up** có thể tạo volume mới và PostgreSQL khởi tạo database rỗng; kết quả **100** sẽ không tự xuất hiện chỉ từ image hay Compose file.

**Không chạy docker compose down -v trong bước này.** Cờ **-v / --volumes** có thể xóa named volume được khai báo và anonymous volumes gắn container, khiến dữ liệu lab mất. Với hệ thống có dữ liệu thật, việc làm như vậy mà không có bản sao đã kiểm chứng là rủi ro nghiêm trọng.

### 8. Tạo logical backup nhất quán bằng pg_dump

Với PostgreSQL, **pg_dump** xuất dữ liệu logic của một database từ snapshot nhất quán; nó được thiết kế để dùng khi PostgreSQL đang hoạt động. Trong bài lab, ta tạo **custom-format dump** để dùng cùng **pg_restore**.

Trước khi chạy, xác nhận database vẫn healthy và bảng có dữ liệu. Sau đó tạo tệp dump **tạm bên trong container**:

~~~bash
docker compose exec -T db sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" pg_dump -h 127.0.0.1 -U app -d labdb -F c -f /tmp/labdb.dump'
~~~

Ý nghĩa các tùy chọn chính:

| Tùy chọn | Vai trò |
|---|---|
| **-h 127.0.0.1** | Kết nối tới PostgreSQL trong container db |
| **-U app -d labdb** | Chọn role và database cần dump |
| **-F c** | Dùng **custom format** để restore bằng pg_restore |
| **-f /tmp/labdb.dump** | Ghi artifact vào tệp tạm trong container, **chưa phải backup độc lập** |

Với **custom format**, quyền sở hữu và GRANT/REVOKE có thể được điều khiển bằng **--no-owner** và **--no-acl** ở bước **pg_restore** phía dưới. Đừng dựa vào hai tùy chọn đó khi tạo archive bằng **pg_dump** để thay cho chính sách restore quyền của môi trường đích.

Tệp **/tmp/labdb.dump** vẫn đang nằm trong **container db**, chưa chống được việc container bị xóa hoặc host hỏng. Kiểm tra danh mục đối tượng trong dump:

~~~bash
docker compose exec -T db pg_restore --list /tmp/labdb.dump
~~~

Sau đó sao chép tệp ra máy host bằng lệnh **Compose cp**:

~~~bash
docker compose cp db:/tmp/labdb.dump ./backups/labdb.dump
~~~

**Tại sao dùng docker compose cp thay vì redirect output nhị phân qua terminal?** Bản dump custom format là dữ liệu nhị phân. Chuyển luồng dump qua một số shell có cơ chế mã hóa/ghi text khác nhau, đặc biệt một số môi trường PowerShell cũ, có thể làm biến đổi bytes. Tạo tệp trong container rồi copy bằng Docker tránh phụ thuộc vào cơ chế text redirection của shell. Vẫn cần xác minh tệp đích tồn tại, không rỗng, copy hoàn tất và có thể restore.

**Lưu ý hạn chế:** Tệp **./backups/labdb.dump** đã tách khỏi named volume PostgreSQL, nhưng nếu thư mục project và Docker data-root cùng nằm trên một máy/ổ đĩa, nó **vẫn chung failure domain** đối với mất host. Đây mới là **bản sao local phục vụ bước xác minh**; để đáp ứng yêu cầu backup vận hành cần copy sang vị trí độc lập và có bảo vệ phù hợp.

### 9. Ghi bằng chứng cho artifact đã tạo

Một backup đáng quản lý phải có thông tin kiểm chứng, không chỉ một tệp tên **backup-final-new.dump**.

Tối thiểu nên lưu metadata:

| Metadata | Ví dụ ghi nhận | Tại sao cần |
|---|---|---|
| Thời điểm tạo theo UTC | **2026-11-30T04:00:00Z** (chỉ là ví dụ) | Xác định điểm dữ liệu/RPO |
| Service/database nguồn | **db / labdb** | Biết đã backup đúng đối tượng |
| Phiên bản engine và công cụ | PostgreSQL 16.x; pg_dump tương ứng | Đánh giá tương thích khi restore |
| Định dạng | PostgreSQL custom-format dump | Chọn công cụ restore phù hợp |
| Kích thước file | Số byte thực của tệp | Phát hiện tệp rỗng hoặc bất thường |
| SHA-256 | Giá trị thực được tính sau khi copy | Kiểm tra thay đổi/hỏng tệp |
| Vị trí backup độc lập | Ví dụ bucket/backup repository ngoài host | Xác định khả năng lấy file khi host nguồn mất |
| Quyền và khóa giải mã | Chủ sở hữu chính sách, nơi quản lý khóa | Có thể đọc và giải mã khi xảy ra sự cố |
| Retention | Ví dụ 30 ngày theo chính sách | Không vô tình xóa điểm khôi phục cần giữ |
| Kết quả restore test | Thời điểm, target, dữ liệu đối chiếu, lỗi | Bằng chứng artifact có thể phục hồi |

Đo checksum cho tệp đã copy ra máy:

~~~bash
# Linux:
sha256sum ./backups/labdb.dump

# macOS:
shasum -a 256 ./backups/labdb.dump
~~~

Trên Windows PowerShell, dùng:

~~~powershell
Get-FileHash -Algorithm SHA256 .\backups\labdb.dump
~~~

Chỉ chạy cách phù hợp với hệ điều hành của bạn. **Checksum chỉ chứng minh tệp nhận được khớp với checksum đã ghi tại một thời điểm**, không tự bảo đảm dump chứa đủ dữ liệu hoặc khôi phục được. Sau khi sao chép artifact sang kho lưu trữ độc lập, cần kiểm tra lại checksum và khả năng truy cập ở đích.

Không đưa mật khẩu database vào manifest. Backup có thể chứa dữ liệu nhạy cảm dù là tệp custom format; mã hóa ở rest/in transit, phân quyền, audit và retention là các yêu cầu riêng.

### 10. Thay đổi dữ liệu sau backup để tạo thử thách khôi phục

Để chứng minh sự khác nhau giữa dữ liệu **hiện tại** và dữ liệu ở **điểm backup**, cập nhật bản ghi nguồn sau khi đã copy file:

~~~bash
docker compose exec -T db sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h 127.0.0.1 -U app -d labdb -v ON_ERROR_STOP=1 -c "UPDATE ledger SET amount = 200 WHERE id = 1;"'
~~~

Kiểm tra nguồn:

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d labdb -Atc "SELECT amount FROM ledger WHERE id = 1"'
~~~

Kỳ vọng **200**.

Lúc này:

- **Named volume nguồn** chứa dữ liệu hiện tại **200**.
- **Backup artifact labdb.dump** đã được tạo **trước khi UPDATE**, nên chứa **100**.
- Nếu tiếp tục **down/up** project nguồn, bạn thường thấy **200**, vì Docker vẫn dùng volume hiện tại.
- Để lấy lại **100**, phải dùng **quy trình restore** trên artifact đã lưu, không thể chỉ restart container.

Đây là sự khác biệt giữa **bền vững hiện trạng** và **khả năng quay về một recovery point đã biết**.

### 11. Restore vào một project Compose độc lập

**Không restore chồng lên database nguồn đang hoạt động** chỉ để kiểm thử! Ta tạo một project thứ hai từ cùng file Compose bằng tham số **-p**. Project name khác giúp Compose tạo **network và named volume khác**, tách database kiểm tra với database nguồn.

Sơ đồ:

~~~mermaid
flowchart LR
    Source["Project volume-backup-lab<br/>db + volume nguồn<br/>amount=200"] --> Dump["pg_dump → labdb.dump<br/>snapshot amount=100"]
    Dump --> Host["File ./backups/labdb.dump"]
    Host --> Restore["Project restore-check-01<br/>volume mới, DB rỗng"]
    Restore --> Verify["pg_restore + SELECT<br/>amount=100"]
~~~

**Điều kiện bắt buộc:** Tên project kiểm tra phải **mới, chưa từng được chạy** hoặc phải xác nhận volume đích hoàn toàn trống. Nếu **restore-check-01** đã tồn tại từ lần thử cũ, **không chạy restore vào database có dữ liệu**; hãy chọn tên project mới độc nhất, ví dụ **restore-check-02** rồi dùng nhất quán tên đó trong tất cả lệnh.

Khởi động project kiểm tra:

~~~bash
docker compose -p restore-check-01 up -d
docker compose -p restore-check-01 ps
docker volume ls
~~~

Lúc này, dự kiến có hai named volumes khác nhau:

~~~text
volume-backup-lab_pg_data
restore-check-01_pg_data
~~~

Tên thực tế có thể khác nếu bạn thay project name hoặc cấu hình volume. Dùng **docker volume ls** để đối chiếu. **Không khai báo volumes.pg_data.name cố định hay external: true** trong bài lab vì việc đó có thể khiến hai project cùng trỏ tới một volume, làm mất ý nghĩa cô lập.

Đợi database **restore-check-01** healthy. Copy artifact từ host vào container db của **project kiểm tra**:

~~~bash
docker compose -p restore-check-01 cp ./backups/labdb.dump db:/tmp/labdb.dump
~~~

Kiểm tra cấu trúc dump nếu cần:

~~~bash
docker compose -p restore-check-01 exec -T db pg_restore --list /tmp/labdb.dump
~~~

Phục hồi vào database **labdb rỗng** của project kiểm tra:

~~~bash
docker compose -p restore-check-01 exec -T db sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" pg_restore -h 127.0.0.1 -U app -d labdb --no-owner --no-acl --exit-on-error /tmp/labdb.dump'
~~~

Các tùy chọn **--no-owner**, **--no-acl** phù hợp với lab chỉ cần data/schema và dùng role **app** đã có. **--exit-on-error** giúp restore báo lỗi ngay thay vì âm thầm tiếp tục khi một SQL statement lỗi. Với môi trường có nhiều role, quyền và extension, cần kế hoạch phục hồi đầy đủ hơn; không thể mặc định bỏ ownership/ACL là tương đương khôi phục production.

Xác minh bằng một truy vấn **từ inspector của project kiểm tra**, không phải inspector của nguồn:

~~~bash
docker compose -p restore-check-01 exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d labdb -Atc "SELECT amount FROM ledger WHERE id = 1"'
~~~

Kỳ vọng:

~~~text
100
~~~

Trái lại, ở project nguồn:

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d labdb -Atc "SELECT amount FROM ledger WHERE id = 1"'
~~~

Kỳ vọng:

~~~text
200
~~~

**Tiêu chí thành công của lab:** database đích mới có schema **ledger**, truy vấn trả **100** đúng snapshot đã dump, trong khi database nguồn độc lập vẫn chứa **200**. Điều này chứng minh bản dump và thao tác restore của **bài lab** khôi phục được một điểm dữ liệu trước đó. Nó **không** tự chứng minh đáp ứng toàn bộ yêu cầu production hoặc bảo vệ khỏi mất host nếu file backup chưa được đưa tới kho lưu trữ độc lập.

### 12. Sau restore test, dọn gì và giữ gì?

Để dừng project kiểm tra mà không vội xóa dữ liệu:

~~~bash
docker compose -p restore-check-01 down
docker compose down
~~~

Cả hai lệnh mặc định **giữ named volumes** của project tương ứng. Các file **./backups/labdb.dump** và **./secrets/pg_password.txt** cũng không bị các lệnh đó xóa vì chúng nằm trên filesystem host, ngoài volume do Compose quản lý.

Nếu sau này bạn muốn dọn riêng **project khôi phục thử** và đã xác minh chắc chắn project name/volume đích chỉ chứa dữ liệu thử, có thể xây dựng quy trình cleanup có phê duyệt riêng. **Không đưa lệnh down -v vào cuối script sao lưu một cách mặc định**, vì chọn nhầm project có thể xóa dữ liệu nguồn hoặc bản phục hồi cần giữ.

**Không xóa tệp backup chỉ vì restore vừa thành công**. Backup có retention và vòng đời riêng; cần lưu số phiên bản phù hợp, chuyển ra storage độc lập, và có chính sách xóa dữ liệu an toàn sau thời hạn.

### 13. Khi nào pg_dump là chưa đủ?

**pg_dump** là công cụ logical backup cho **một database PostgreSQL**. Nó hữu ích để tạo dump có thể phục hồi tables/schema trong phạm vi của database đó. Nhưng không phải mọi tình huống đều được giải quyết chỉ bằng một file dump.

| Nhu cầu / rủi ro | Điều cần xem xét thêm |
|---|---|
| Có nhiều database trong cùng cluster | Cần backup đầy đủ những database liên quan, không chỉ **labdb** |
| Cần roles, global grants, tablespaces hoặc cluster-level metadata | Xem công cụ backup global objects như **pg_dumpall --globals-only** và kế hoạch restore role/permissions |
| Cần khôi phục tới thời điểm cụ thể giữa hai bản dump | Xem PostgreSQL **PITR** với physical base backup và WAL archiving, tùy RPO |
| Database lớn, dump/restore quá lâu | Đánh giá backup physical, parallelism, retention, bandwidth và RTO |
| App còn lưu file upload trên volume khác | Backup file/upload và database ở trạng thái logic tương thích |
| Mã nguồn/schema migration thay đổi | Quản lý phiên bản ứng dụng, image, migration và backup trước thay đổi |
| Backup được mã hóa | Phải khôi phục được khóa giải mã khi xảy ra sự cố |
| Nâng PostgreSQL major version | Kiểm tra tương thích của pg_dump/pg_restore, extension và trình tự nâng cấp |
| Quyền truy cập backup | Giới hạn người đọc backup, vì dump có thể chứa dữ liệu nhạy cảm giống database gốc |

**Đặc biệt quan trọng:** Sao chép trực tiếp thư mục **PGDATA** khi PostgreSQL đang chạy bằng **cp/tar** không tương đương một PostgreSQL backup nhất quán. Database có các tệp đang ghi và WAL; cần phương án physical backup/snapshot đúng quy trình hoặc logical dump được engine hỗ trợ. Mục tiêu là **khôi phục được một trạng thái nhất quán**, không chỉ mang đủ các file theo danh sách.

### 14. Chọn nơi đặt backup: thoát khỏi failure domain của nguồn

Một tệp dump trong cùng named volume với database không giải quyết được việc volume bị xóa. Một dump trong thư mục host khác tên nhưng cùng ổ đĩa cũng không giải quyết được việc ổ đĩa đó hỏng. Khi thiết kế vị trí lưu, cần trả lời **“điều gì có thể hỏng đồng thời?”**.

~~~mermaid
flowchart TD
    Primary["Database volume trên Docker host A"] --> Local["Dump trong thư mục host A"]
    Local --> Remote["Backup store độc lập: host B / object storage"]
    Remote --> Retain["Retention + checksum + quyền + mã hóa"]
    Retain --> Test["Định kỳ restore trên môi trường riêng"]
    Test --> Evidence["Bằng chứng: dữ liệu, thời gian, phiên bản, kết quả"]
~~~

Các nguyên tắc hữu ích:

- **Nhiều bản sao:** giữ dữ liệu gốc và đủ các điểm backup theo RPO/retention đã chọn.
- **Tách failure domain:** backup khỏi host, disk và nếu phù hợp khỏi cùng tài khoản/quyền xóa với hệ thống gốc.
- **Bảo vệ khỏi sửa/xóa:** đánh giá object lock/immutable retention, quyền tối thiểu, MFA và audit.
- **Mã hóa và khóa:** encrypt in transit và at rest; keys cần được backup/khôi phục độc lập với nơi dữ liệu bị mất.
- **Retention rõ ràng:** tránh một bản backup duy nhất bị ghi đè mỗi ngày; giữ nhiều thế hệ và có chính sách hết hạn.
- **Giám sát:** nhận cảnh báo khi backup thất bại, chậm lịch, dung lượng bất thường hoặc integrity check lỗi.
- **Diễn tập restore:** không chỉ thử **pg_restore --list**; thực sự dựng DB mới, chạy query và khi phù hợp kiểm tra ứng dụng.
- **Tách quyền:** tài khoản chạy ứng dụng không nên có quyền xóa toàn bộ lịch sử backup.

Mô hình **3-2-1** có thể dùng làm khung tư duy về nhiều bản sao, loại lưu trữ và bản ở ngoài vị trí nguồn. Nhưng **không có một con số bản sao nào tự bảo đảm an toàn** nếu tất cả đều bị cùng một credential xóa được hoặc không thể phục hồi do thiếu khóa giải mã.

### 15. Xem xét ảnh hưởng của các lệnh Compose lên dữ liệu

| Lệnh / thao tác | Container | Named volume | Bản backup độc lập |
|---|---|---|---|
| **docker compose stop** | Dừng, vẫn tồn tại | Thường giữ | Không tự tạo/không tự xóa |
| **docker compose restart db** | Restart container cũ | Thường giữ | Không tự tạo |
| **docker compose up -d --force-recreate db** | Tạo container mới theo cấu hình | Giữ theo mount đã khai báo nếu dùng cùng volume | Không tự tạo |
| **docker compose down** | Xóa container và network project | Mặc định giữ named volume | Không tự tạo |
| **docker compose down -v** | Xóa container/network và volume trong phạm vi lệnh | **Có thể xóa volume do project quản lý** | Không tự bảo vệ; cần backup ở nơi khác |
| **docker volume rm VOLUME** | Không thể xóa volume đang bị container sử dụng theo quy định Docker | Xóa volume đích nếu đủ điều kiện | Không tự tạo |
| **docker image rm IMAGE** | Gỡ image/tag khi điều kiện cho phép | Không phải lệnh xóa volume | Không tự tạo |
| **docker system prune --volumes** | Phạm vi dọn nhiều loại tài nguyên | Có thể xóa volume đủ điều kiện theo Docker/version | Không có cơ chế backup tự động |
| **pg_dump → copy ra store độc lập** | Không yêu cầu recreate DB | Volume nguồn giữ nguyên | Tạo artifact có thể kiểm thử restore |

Một số volume được khai báo **external** có vòng đời không do Compose quản lý nên hành vi **down -v** đối với chúng khác volume do project tạo. Tuy nhiên, đây **không phải lý do để dựa vào external volume thay backup**: admin hoặc hệ thống storage vẫn có thể xóa/hỏng dữ liệu đó.

**Không sử dụng docker compose down -v làm lệnh “reset cho sạch” trong một stack có dữ liệu cần giữ**, trừ khi đó là một môi trường test cô lập, volume đích đã được nhận diện và dữ liệu có thể xóa theo quy trình.

### 16. Giới hạn của những phép kiểm tra “backup đã chạy thành công”

| Kiểm tra | Nó chứng minh được gì? | Nó chưa chứng minh gì? |
|---|---|---|
| **Volume vẫn còn sau down/up** | Persistence qua thao tác lifecycle đó | Có recovery point độc lập |
| **pg_dump trả exit code 0** | Công cụ dump đã hoàn tất theo điều kiện chạy | Tệp đã copy ra vị trí độc lập hoặc restore ứng dụng thành công |
| **File labdb.dump có kích thước lớn hơn 0** | Có bytes được ghi | Schema/data nhất quán và đầy đủ |
| **Checksum SHA-256 khớp** | Bytes của artifact khớp với checksum kỳ vọng | Artifact có nội dung logic đúng |
| **pg_restore --list** chạy được | Công cụ đọc được mục lục của custom dump | DB đích có thể phục hồi toàn bộ và ứng dụng chạy |
| **pg_restore vào DB mới trả 0** | Các bước restore theo lệnh đã thành công | RPO/RTO hoặc toàn bộ hệ thống liên service đã được đáp ứng |
| **SELECT amount = 100 trên DB restore** | Bảng/record đại diện đã phục hồi đúng | Mọi bảng, quyền, tệp ngoài DB và dữ liệu nhạy cảm đều đầy đủ |
| **Ứng dụng chạy smoke test sau restore** | Một luồng ứng dụng hoạt động sau phục hồi | Các trường hợp biên, hiệu năng, security, failover đã được xác nhận |

Vì vậy một báo cáo backup nên ghi **đường dẫn artifact, checksum, kết quả lưu độc lập, kết quả restore test và các bước kiểm chứng nghiệp vụ**, không chỉ dòng **“docker compose up chạy được”**.

### 17. Troubleshooting: dữ liệu có đó nhưng không có điểm phục hồi

| Dấu hiệu | Cách hiểu đúng | Hướng xử lý |
|---|---|---|
| DB chứa dữ liệu sau recreate, nhóm nói “đã backup” | Chỉ xác nhận persistence | Yêu cầu bằng chứng artifact ở storage độc lập và restore test |
| **pg_restore** báo không đọc được dump | Artifact không đúng định dạng, bị hỏng/copy thiếu hoặc không tương thích | Kiểm tra kích thước, checksum, định dạng, công cụ và nguồn backup |
| Restore báo **relation already exists** | Target DB không rỗng hoặc thao tác restore lặp | **Không** restore chồng lên source; chọn project/volume kiểm thử mới, rỗng |
| Restore thành công nhưng thiếu role/quyền | Dump lab dùng **--no-owner/--no-acl** hoặc thiếu global objects | Thiết kế backup/restore role, grants, owner theo môi trường |
| Source có **200**, restore có **100** | Đây là snapshot đã tạo trước UPDATE, không phải lỗi | Đối chiếu thời điểm backup và yêu cầu RPO |
| Source lẫn restore cùng thấy dữ liệu thay đổi đồng thời | Hai project có thể cùng mount volume external/name cố định hoặc thao tác nhầm project | Dừng thao tác, kiểm tra **docker volume inspect**, project name và volume mount |
| Đổi mật khẩu trong secret file nhưng DB không nhận mật khẩu mới | PostgreSQL đã khởi tạo trên volume cũ; env init không đổi role | Dùng quy trình rotate credential của PostgreSQL, không dựa vào reinit |
| Backup trên host A mất cùng dữ liệu nguồn | Backup đặt cùng failure domain | Chuyển bản sao sang storage/identity độc lập và kiểm thử truy cập |
| File dump hợp lệ nhưng thiếu ảnh upload | Chỉ backup database, bỏ quên volume/object store khác | Lập inventory đầy đủ và bảo đảm trạng thái liên service nhất quán |
| Phục hồi mất nhiều giờ hơn RTO | Dữ liệu lớn, I/O yếu, thiếu automation hay rehearsal | Đo thời gian thực tế, thay chiến lược backup/restore, cải thiện hạ tầng |
| Không đọc được backup vì mất khóa giải mã | Quản lý keys cùng nguồn hoặc không có quy trình khôi phục | Thiết kế backup/escrow keys và phân quyền phù hợp |
| Job backup báo xanh nhưng artifact không đến store từ xa | Chỉ giám sát bước dump, không giám sát upload/retention | Kiểm tra end-to-end, alert cho từng giai đoạn và restore drill |

Quy trình điều tra khi dữ liệu biến mất:

1. **Ngừng các thao tác phá hủy:** không thử **down -v**, **volume prune**, **docker system prune --volumes** hoặc restore đè lên nguồn.
2. **Nhận diện nguồn:** project name, service, volume, image version, PostgreSQL version, thời điểm lỗi.
3. **Xác định phạm vi:** volume còn hay mất, database hỏng logic hay mất host, file upload có liên quan không.
4. **Liệt kê recovery points:** artifact nào có sẵn, ở đâu, khi nào, checksum và quyền truy cập.
5. **Chọn điểm khôi phục:** dựa trên RPO và thời điểm sự cố, cân nhắc yêu cầu pháp lý/nghiệp vụ.
6. **Khôi phục ở nơi cô lập:** không ghi đè dữ liệu nguồn trước khi có đánh giá và phương án rollback.
7. **Xác minh kỹ:** schema, số bản ghi, chỉ số nghiệp vụ, kết nối ứng dụng và quyền.
8. **Ghi nhận kết quả:** thời gian thực tế, dữ liệu mất, thay đổi quy trình để tránh lặp lại.

### 18. Quy trình đề xuất cho stack nhiều container

Đối với ứng dụng phức tạp hơn lab, bạn có thể lập một **backup inventory**:

| Hạng mục | Nguồn trong stack | Cách phục hồi dự kiến |
|---|---|---|
| Database | Named volume Postgres + database schema | Logical/physical backup, role/permission, migration, restore test |
| Uploaded files | Named volume hoặc object storage | Snapshot/versioned backup, checksum, đối chiếu metadata DB |
| Redis nếu có dữ liệu cần giữ | RDB/AOF hoặc cơ chế persistence được cấu hình | Bản sao artifact phù hợp và kiểm chứng dữ liệu/khả năng đọc |
| Compose configuration | Compose source, overlay files, variables | Version control có bảo vệ, tài liệu cấu hình và inventory |
| Container images | Registry/digest/version được kiểm soát | Pull lại đúng artifact từng dùng với data/schema |
| Secrets và keys | Secret store/backup theo chính sách bảo mật | Cấp lại/khôi phục theo quy trình quyền tối thiểu; không ghi vào log |
| Migration state | Bảng schema migrations, release manifest | Kiểm tra image và schema tương thích với recovery point |

Mỗi hạng mục cần một **owner**, lịch backup, retention, vị trí lưu, cơ chế phát hiện lỗi và bài restore test. Với môi trường kiểm thử tích hợp có thể tái tạo, tệp Compose và image giúp dựng hạ tầng giống nhau, nhưng **seed data, dataset và bản sao database** vẫn cần quản lý theo mục tiêu của bài kiểm thử.

Trong môi trường thật, thực hành restore nên dùng nơi cách ly, không chứa dữ liệu production ngoài ý muốn và hạn chế kết nối outbound để ngăn thử nghiệm gửi email/webhook thật. Nếu restore dữ liệu nhạy cảm sang môi trường test, phải có kiểm soát truy cập, mã hóa, masking khi thích hợp và xóa dữ liệu theo chính sách.

### 19. Bài tập tự thực hành và câu hỏi kiểm chứng

**Bài A — Phát hiện kết luận sai.** Một đồng đội nói: “Tôi vừa chạy **docker compose down**, rồi **up**; bảng khách hàng còn nguyên, nghĩa là đã backup.” Hãy chỉ ra phần nào đúng và phần nào sai. Đáp án định hướng: đúng là **named volume vẫn phục vụ dữ liệu qua lifecycle**; sai ở kết luận **có backup** vì chưa có bản sao độc lập và chưa thử restore.

**Bài B — Vẽ failure domain.** Database và tệp backup **backups/labdb.dump** nằm trên cùng một laptop. Hãy liệt kê ít nhất ba sự cố khiến cả hai đồng thời không sử dụng được, rồi đề xuất vị trí lưu bản sao khác và cách bảo vệ xóa.

**Bài C — Tạo và xác minh backup.** Với lab, viết chuỗi bước từ **pg_dump -F c** tới **docker compose cp**, ghi checksum rồi chạy **pg_restore** vào project **restore-check-01**. Chỉ rõ bước nào là tạo artifact, bước nào là chuyển sang host, bước nào thực sự chứng minh có thể phục hồi.

**Bài D — Dữ liệu hiện tại và recovery point.** Sau backup, nguồn có **amount=200** nhưng DB mới restore có **amount=100**. Đây là lỗi hay hành vi đúng? Giải thích thời điểm snapshot của pg_dump, RPO và lý do không thể kỳ vọng bản backup cũ chứa transaction sau thời điểm backup.

**Bài E — So sánh hai lệnh.** **docker compose down** và **docker compose down -v** khác nhau thế nào với named volume do project quản lý? Nếu muốn dừng lab mà giữ dữ liệu nguồn để thử lại, nên chọn lệnh nào?

**Bài F — Restore test chưa hoàn chỉnh.** Một pipeline đã tạo file dump, kiểm checksum và chạy **pg_restore --list** thành công nhưng chưa phục hồi vào DB mới. Vì sao chưa thể khẳng định backup phục hồi được? Bạn sẽ bổ sung những phép kiểm chứng nào?

**Bài G — Nhiều thành phần.** Ứng dụng chứa PostgreSQL, file upload và secrets. Nếu chỉ backup database, hệ thống có thể gặp vấn đề gì khi restore? Hãy xây dựng danh sách artifact cần có và điều kiện đồng bộ giữa database với tệp upload.

**Bài H — Đáp ứng RTO/RPO.** Một hệ thống yêu cầu RPO 15 phút và RTO 2 giờ. Lịch **pg_dump** mỗi 24 giờ có đáp ứng không? Hãy đề xuất hướng thiết kế (ví dụ PITR/WAL và restore rehearsal) và cho biết phải đo gì trước khi khẳng định đáp ứng.

### 20. Checklist đánh giá một phương án backup

- [ ] Tôi không coi dữ liệu còn nguyên sau **down/up** là bằng chứng đã có backup.
- [ ] Tôi phân biệt được **named volume**, **bind mount**, image, writable layer và artifact backup.
- [ ] Tôi biết **down -v** có thể xóa named volume của project và không dùng nó để “sửa nhanh” một stack có dữ liệu.
- [ ] Tôi xác định đầy đủ dữ liệu cần backup: database, tệp upload, metadata và cấu hình/keys để restore.
- [ ] Tôi chọn công cụ backup nhất quán với workload, không tùy tiện copy PostgreSQL data files khi engine đang ghi.
- [ ] Tôi đã tạo được file **labdb.dump** bên ngoài volume PostgreSQL bằng pg_dump và Compose cp.
- [ ] Tôi đã kiểm tra kích thước/checksum và ghi metadata của artifact.
- [ ] Tôi hiểu file backup cùng host chưa đủ chống mất toàn bộ host; cần vị trí storage độc lập.
- [ ] Tôi kiểm thử restore vào một **project Compose và volume riêng**, không ghi đè database nguồn.
- [ ] Tôi truy vấn được bản ghi **100** ở đích và **200** ở nguồn sau khi cập nhật.
- [ ] Tôi phân biệt được **RPO** và **RTO**, cũng như khác biệt giữa có file backup và đáp ứng mục tiêu phục hồi.
- [ ] Tôi có chính sách retention, bảo vệ secret/backup, giám sát lỗi và diễn tập restore định kỳ.
- [ ] Tôi biết quy trình xử lý sự cố không bắt đầu bằng các lệnh xóa volume hoặc cleanup diện rộng.

**Kết quả mong đợi:** Bạn nhận ra **volume cung cấp tính bền vững của dữ liệu qua vòng đời container, không tự tạo điểm khôi phục**. Một chiến lược sao lưu đáng tin cần artifact nhất quán, bản sao tách khỏi nguồn lỗi có thể xảy ra, bằng chứng toàn vẹn và **restore test thực tế**. Thực hành PostgreSQL cho thấy chính xác vì sao nguồn vẫn có dữ liệu không chứng minh đã backup, và vì sao chỉ khi phục hồi được dữ liệu vào nơi độc lập, bạn mới có bằng chứng rõ ràng cho khả năng khôi phục trong phạm vi đã kiểm thử.
