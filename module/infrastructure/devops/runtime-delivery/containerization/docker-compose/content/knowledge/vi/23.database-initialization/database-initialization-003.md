# Phân biệt cơ sở dữ liệu khởi động xong với đã sẵn sàng nhận truy vấn

> **Chương:** Cơ sở dữ liệu và khởi tạo  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; thực hành dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Bạn chạy `docker compose up -d`. Service `db` xuất hiện với trạng thái `running`, nhưng API lập tức báo `connection refused`, `password authentication failed` hoặc `relation "orders" does not exist`. Điều này không nhất thiết mâu thuẫn: **container đã khởi động**, **database chấp nhận kết nối**, **truy vấn SQL có xác thực thành công** và **schema mà ứng dụng cần đã sẵn sàng** là những mốc khác nhau.

Đối với PostgreSQL trong Docker Compose, còn một chi tiết quan trọng: trong **lần đầu tạo cluster trên data directory trống**, official image phải chạy `initdb`, cấu hình người dùng/database, thực thi các script tại `/docker-entrypoint-initdb.d` nếu có, dừng server tạm rồi mới chạy server chính. Một healthcheck viết thiếu chặt chẽ có thể khiến bạn hiểu nhầm quá trình này. Ngược lại, ngay cả một healthcheck `pg_isready` đúng cũng **chỉ xác nhận server đang chấp nhận kết nối ở mức nhất định**, không chứng minh bảng do migration tạo đã tồn tại.

Bài này hướng dẫn cách đánh giá từng mốc, sử dụng `depends_on: condition: service_healthy` đúng phạm vi, xây dựng **công việc bootstrap/migration hữu hạn** với `service_completed_successfully` và vẫn chuẩn bị retry ở phía ứng dụng sau khi stack đã khởi động.

## 1. Mục tiêu và điều kiện chuẩn bị

Sau bài học, bạn có thể:

1. Phân biệt **Docker container state**, **database process readiness**, **authenticated SQL readiness**, **schema/data readiness** và **application readiness**.
2. Hiểu vì sao `depends_on` dạng ngắn, `service_started` và `service_healthy` không có cùng ý nghĩa.
3. Dùng `pg_isready` một cách đúng đắn, biết giới hạn của nó và khi nào cần `psql` thực thi truy vấn có xác thực.
4. Giải thích quá trình bootstrap của official PostgreSQL image, tác dụng của `/docker-entrypoint-initdb.d` và vòng đời named volume.
5. Thiết kế luồng **db healthy → bootstrap job exit 0 → app chạy truy vấn** bằng Docker Compose.
6. Chạy một lab mà giai đoạn đầu **DB đã healthy nhưng truy vấn bảng chưa tồn tại thất bại**, giai đoạn sau bootstrap xong thì cùng truy vấn thành công.
7. Chẩn đoán các lỗi `connection refused`, `authentication failed`, `database does not exist`, `relation does not exist`, timeout healthcheck và lỗi do volume đã có sẵn.
8. Lập kế hoạch startup timeout, retry/backoff, migration idempotency và quan sát hệ thống khi database mất kết nối **sau** lúc khởi động.

**Điều kiện:** Docker Engine hoặc Docker Desktop đang chạy và Docker Compose V2 khả dụng. Lab dùng Linux image `postgres:16-alpine`:

```bash
docker compose version
docker version
```

Cần có quyền sử dụng Docker CLI. Image có thể phải được tải từ registry ở lần đầu. Bài lab không publish port PostgreSQL ra host và sử dụng tài khoản/mật khẩu **giả cho môi trường học tập**; không sao chép credential demo vào production.

## 2. Năm mốc sẵn sàng không nên đánh đồng

Khi triển khai database phục vụ API, hãy chia tình trạng hệ thống thành các mức:

| Mốc | Tín hiệu điển hình | Điều đã biết | Điều **chưa được** bảo đảm |
|---|---|---|---|
| **M1 — Container started** | `docker compose ps` báo `running` | Tiến trình chính của container đã bắt đầu | Cổng DB đang nhận kết nối; DB đã khởi tạo xong |
| **M2 — Server accepting connections** | `pg_isready` trả thành công ở đúng host/port | PostgreSQL trên endpoint đó đang nhận yêu cầu kết nối | User/password đúng, query được phép, schema tồn tại |
| **M3 — Authenticated SQL works** | `psql` đăng nhập với đúng role/database rồi `SELECT 1` thành công | Kết nối, xác thực và truy vấn cơ bản hoạt động | Migration đã chạy, bảng/extension/index cần thiết tồn tại |
| **M4 — Schema/data contract ready** | Truy vấn kiểm tra version/table/record hoặc init job thành công | Các điều kiện dữ liệu cụ thể của release được đáp ứng | App HTTP/worker đã phục vụ, DB sẽ luôn sẵn sàng về sau |
| **M5 — Application ready** | Healthcheck/readiness endpoint của app và kiểm thử chức năng | Một chức năng đầu-cuối đã hoạt động tại thời điểm kiểm tra | Không đồng nghĩa đảm bảo HA, zero downtime hoặc không thể lỗi sau đó |

```text
Docker Engine
    |
    v
[M1] Container "running"
    |
    | DB còn đang khởi tạo hoặc khôi phục
    v
[M2] PostgreSQL chấp nhận kết nối TCP
    |
    | User/password/database/quyền có thể sai
    v
[M3] Authenticated query SELECT 1 thành công
    |
    | Bảng ứng dụng có thể vẫn chưa tồn tại
    v
[M4] Schema version + dữ liệu/đối tượng bắt buộc đúng
    |
    | App có thể còn load config, mở listener, tạo connection pool
    v
[M5] API/worker thực sự sẵn sàng phục vụ
```

**Quan trọng:** Những mốc trên là **mô hình tư duy**, không phải năm trạng thái chuẩn sẵn có trong Docker. Docker thường biết container đang chạy và healthcheck trả trạng thái gì. Các mức sâu hơn cần **truy vấn/kiểm tra do bạn thiết kế**.

### 2.1. Ví dụ lỗi theo mốc

- `connection refused`: có thể DB chưa lắng nghe endpoint, đang boot/recovery, sai host/port hoặc network.
- `password authentication failed`: đường tới PostgreSQL có thể đã thông nhưng credential không hợp lệ.
- `database "appdb" does not exist`: server hoạt động nhưng database mục tiêu chưa được tạo hoặc tên cấu hình sai.
- `permission denied for table ...`: đăng nhập được nhưng role thiếu quyền truy vấn đối tượng.
- `relation "orders" does not exist`: role kết nối được, nhưng schema/table mà SQL tham chiếu chưa tồn tại trong database/search_path đang dùng.
- API báo `503 Not Ready`: có thể database khỏe nhưng bản thân ứng dụng còn khởi tạo hoặc dependency khác chưa sẵn sàng.

Đừng “sửa” mọi lỗi bằng `sleep 30` hoặc `restart: always`. Trước hết phải xác định **đang thiếu mốc sẵn sàng nào**.

## 3. Tại sao `running` không đồng nghĩa database đã sẵn sàng?

### 3.1. Docker chỉ biết tiến trình container đã chạy

```yaml
services:
  db:
    image: postgres:16-alpine

  api:
    image: example/api:demo
    depends_on:
      - db
```

Đây là **ví dụ khái niệm**, chưa đủ biến môi trường để chạy PostgreSQL lần đầu và dùng image `example/api:demo` không được cung cấp. Khi `depends_on` chỉ là danh sách ngắn, Compose sắp xếp startup theo quan hệ phụ thuộc; nó **không chờ database có thể nhận query**.

Thực tế PostgreSQL có thể còn:

1. Tạo dữ liệu cluster lần đầu nếu `PGDATA` trống.
2. Ghi cấu hình, tạo database/user ban đầu.
3. Khôi phục WAL sau lần dừng không sạch.
4. Chạy các script bootstrap trong image official.
5. Chuyển từ server khởi tạo tạm sang server chính.
6. Mở listener TCP và chấp nhận kết nối ứng dụng.

Container process bắt đầu **trước** khi chuỗi trên hoàn tất. Vì vậy kiểm tra `docker compose ps` chỉ trả lời câu hỏi về container, không trả lời toàn bộ câu hỏi database readiness.

### 3.2. Lỗi “sleep đủ lâu là chạy được” là lỗi thiết kế

Một cách giải quyết tạm:

```yaml
services:
  api:
    image: example/api:demo
    command: ["/bin/sh", "-c", "sleep 15; exec /app/server"]
```

Cấu hình này **không runnable** nếu thiếu image/`/app/server`; nó minh họa một cách làm kém tin cậy. Trên laptop mạnh, database có thể ready sau 2 giây, khiến API chờ thừa. Trên CI chậm hoặc DB phải recovery, 15 giây vẫn thiếu.

Thay vì đợi **thời gian bất kỳ**, hãy đợi **điều kiện có thể kiểm tra**, với timeout hợp lý và báo lỗi đủ rõ để chẩn đoán.

## 4. Hiểu đúng `pg_isready`

`pg_isready` là công cụ PostgreSQL kiểm tra server **có đang chấp nhận kết nối hay không**. Nó hữu ích cho healthcheck ở mức process/database listener.

### 4.1. Kiểm tra đúng endpoint

```bash
pg_isready -h 127.0.0.1 -p 5432 -U lab -d labdb
```

Ý nghĩa:

- `-h 127.0.0.1`: kết nối TCP tới PostgreSQL **bên trong container đang chạy lệnh này**; khác với socket local khi bỏ `-h`.
- `-p 5432`: port server PostgreSQL trong container.
- `-U lab` và `-d labdb`: thông tin kết nối/định tuyến để thử trạng thái; **không phải phép chứng minh mật khẩu đúng**.

Trong `db` container, `127.0.0.1` là chính container `db`. Trong container `api`, `127.0.0.1` lại là container `api` — muốn kết nối đến PostgreSQL trong network Compose thường dùng hostname service `db`:

```bash
pg_isready -h db -p 5432 -U lab -d labdb
```

Không dùng `localhost` từ bên trong app container để truy cập DB ở một container khác, trừ khi có mô hình network đặc biệt được cấu hình có chủ đích.

### 4.2. Exit code của pg_isready

| Exit code | Diễn giải |
|---|---|
| `0` | Server đang chấp nhận kết nối bình thường |
| `1` | Server đang từ chối kết nối, ví dụ trong một giai đoạn khởi động |
| `2` | Không có phản hồi từ endpoint |
| `3` | Tham số/attempt không hợp lệ hoặc tình huống không thể thực hiện phép thử đúng cách |

Vì healthcheck Docker dùng **exit code 0 để tính thành công**, `pg_isready` kết hợp tốt với `healthcheck.test`.

**Giới hạn cực kỳ quan trọng:** Theo tài liệu PostgreSQL, `pg_isready` **không yêu cầu người dùng, mật khẩu hay database hợp lệ để xác định server có chấp nhận kết nối hay không**. Nếu thử user/database sai, server vẫn có thể trả tín hiệu sẵn sàng ở mức kết nối và ghi một lần thử kết nối thất bại vào log. Không dùng `pg_isready` làm bằng chứng role ứng dụng đã đăng nhập thành công.

### 4.3. Vì sao nên chỉ rõ TCP trong healthcheck PostgreSQL official image?

Khi data directory trống, entrypoint của official PostgreSQL image có thể chạy một **server tạm chỉ lắng nghe Unix-domain socket** để tạo database và thực thi init scripts. Một `pg_isready` mặc định kết nối qua socket có thể nhìn thấy server tạm đó, dù các bước bootstrap vẫn chưa hoàn tất.

Trong môi trường này, healthcheck:

```yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -p 5432 -U lab -d labdb"]
  interval: 3s
  timeout: 3s
  retries: 20
  start_period: 5s
```

tránh đánh đồng kết nối tới **socket của server tạm** với listener TCP của server chính. Đây là cách giảm nguy cơ healthcheck báo sớm trên đường khởi tạo official image; **không phải chứng minh** schema ứng dụng đã xong hoặc credential có quyền truy vấn.

### 4.4. `pg_isready` chỉ là một lớp của healthcheck

Nếu API cần bảng `public.orders`, một healthcheck `pg_isready` thành công vẫn chưa chứng minh bảng đó có tồn tại. Với job migration được chạy **sau** khi PostgreSQL ready, việc DB báo healthy trước migration là chuyện bình thường. Không nên ép mọi DB healthcheck phải chờ mọi bảng của mọi ứng dụng: đó là **hợp đồng ở tầng ứng dụng/migration**.

## 5. Khi nào cần kiểm tra truy vấn SQL thật?

### 5.1. `SELECT 1` xác minh sâu hơn pg_isready

Từ container có công cụ `psql`:

```bash
psql -h db -p 5432 -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "SELECT 1;"
```

Lệnh này xác nhận client có thể kết nối qua network tới `db`, đăng nhập với thông tin xác thực đang dùng và thực hiện một câu SQL đơn giản. Trong kịch bản thực tế, credential được cấp qua secrets/identity; không gõ mật khẩu thật vào command line hoặc đưa vào log.

**Tại sao `ON_ERROR_STOP=1`?** Với `psql` chạy script, tùy chọn này giúp dừng và trả mã khác 0 nếu câu SQL bị lỗi, thay vì chỉ in lỗi rồi tiếp tục như thể thành công. Nếu kết quả là input của gate khởi động, phải để lỗi truyền ra **exit code**.

### 5.2. `SELECT 1` cũng chưa đủ nếu ứng dụng cần bảng

Giả sử API phải đọc bảng `public.ready_marker`:

```sql
SELECT note
FROM public.ready_marker
WHERE id = 1;
```

Truy vấn này **thất bại** nếu bảng không tồn tại, dù `SELECT 1` thành công. Nó cũng có thể trả không có dòng nếu bảng tồn tại nhưng dữ liệu cần thiết chưa có. Một readiness check đầy đủ phải mô tả rõ ứng dụng cần **object nào, version nào và dữ liệu tối thiểu nào**.

Ví dụ một probe **không gây lỗi SQL khi bảng chưa tồn tại**:

```sql
SELECT CASE
         WHEN to_regclass('public.ready_marker') IS NOT NULL
         THEN 'table-present'
         ELSE 'table-missing'
       END;
```

Tuy nhiên, phép thử trên chỉ kiểm tra **tên đối tượng có thể phân giải**, không xác minh cấu trúc cột, quyền đọc hay hàng dữ liệu. Với migration thật, ưu tiên bảng phiên bản schema và kiểm tra tương thích ứng dụng.

### 5.3. Vai trò/permission phải giống ứng dụng

Nếu chạy `psql` bằng superuser PostgreSQL để “test thành công”, bạn chưa chứng minh role `app_readonly` có quyền đọc bảng. Với hệ thống thật, chạy functional probe bằng **đúng database, role, phương thức kết nối/TLS và quyền mà app sử dụng**, ở mức có thể mà không làm lộ bí mật.

Tránh sử dụng superuser cho healthcheck ứng dụng chỉ vì nó tiện; nguyên tắc least privilege giúp phép thử sát thực tế hơn và giảm rủi ro.

## 6. Thứ tự startup trong Compose và giới hạn của `depends_on`

### 6.1. `service_started` khác `service_healthy`

```yaml
services:
  app:
    image: example/app:demo
    depends_on:
      db:
        condition: service_started
```

`service_started` về cơ bản là ràng buộc thứ tự **start service**, không chờ healthcheck DB đạt healthy. Nếu database còn init/recovery, app có thể gặp lỗi kết nối.

Thay bằng:

```yaml
services:
  app:
    image: example/app:demo
    depends_on:
      db:
        condition: service_healthy
```

Compose chờ `db` có healthcheck đạt `healthy` trước khi khởi động app trong luồng startup đang xử lý. Nhưng **healthy nghĩa là điều mà healthcheck của `db` kiểm tra**, không tự nâng thành “mọi SQL nghiệp vụ của app đều thành công”.

### 6.2. Nếu cần migration/seed: chờ job **kết thúc thành công**

```yaml
services:
  bootstrap:
    image: example/app:demo
    command: ["run-migrations"]
    depends_on:
      db:
        condition: service_healthy
    restart: "no"

  app:
    image: example/app:demo
    depends_on:
      bootstrap:
        condition: service_completed_successfully
```

Đây là **đoạn minh họa cấu trúc**, không chạy được nếu chưa có image/app thật. Ý nghĩa:

1. `bootstrap` chờ database healthy trước khi chạy migration.
2. Migration thực hiện SQL và **thoát với exit code 0** nếu thành công; lỗi phải thoát khác 0.
3. `app` đợi `bootstrap` **hoàn tất thành công**, không chỉ đợi job bắt đầu.

Đây là cách biểu diễn rõ ràng **db ready ở mức listener → bootstrap schema ready → app start**. Nếu migration fail và trả mã khác 0, Compose không được coi `service_completed_successfully` đã đạt.

### 6.3. Không có guarantee “ready forever”

Các điều kiện `depends_on` chủ yếu hỗ trợ việc điều phối **khởi tạo service**. Khi app đã chạy:

- PostgreSQL có thể restart, mất kết nối hoặc bị chuyển `unhealthy`.
- Mạng có thể đứt, credential có thể hết hạn hoặc bị thu hồi.
- Một migration khác có thể thay schema.
- App có thể vẫn giữ connection pool với kết nối cũ.

Compose **không tự chạy lại toàn bộ graph** mỗi khi DB đổi trạng thái health. Bởi vậy app vẫn phải có timeout, reconnect/retry theo backoff, readiness riêng và logic xử lý transaction bị ngắt.

### 6.4. Healthcheck failure không tự restart container

Ngay cả khi đặt `restart: unless-stopped`, một container `db` có trạng thái `running (unhealthy)` vẫn có thể **tiếp tục chạy**. Restart policy của Docker Engine chủ yếu phản ứng khi **tiến trình chính kết thúc**; nó không mặc nhiên restart chỉ vì healthcheck thất bại. Muốn phục hồi ứng dụng phải dựa vào chẩn đoán, sửa root cause và cơ chế quản lý phù hợp.

## 7. Official PostgreSQL image: database đã khởi tạo chưa?

### 7.1. Chuỗi khởi tạo lần đầu

Với official PostgreSQL image và data directory **chưa chứa cluster hợp lệ**, entrypoint thường thực hiện:

```text
Container started
       |
       v
Data directory có cluster PostgreSQL chưa?
       |
       +-- Chưa:
       |     initdb
       |       |
       |       +-- Cấu hình role/database qua POSTGRES_*
       |       +-- Khởi chạy server tạm để tạo database/init
       |       +-- Thực thi /docker-entrypoint-initdb.d/*
       |       +-- Dừng server tạm
       |       +-- Exec server PostgreSQL chính
       |
       +-- Đã có:
             Bỏ qua bootstrap lần đầu
             Exec server PostgreSQL với dữ liệu hiện có
```

Các biến `POSTGRES_USER`, `POSTGRES_PASSWORD` và `POSTGRES_DB` phục vụ **bootstrap lần đầu** trên cluster chưa được tạo. Nếu volume đã có database, đổi các giá trị này trong `compose.yaml` **không tự đổi role/password/database đã lưu trong PostgreSQL**.

### 7.2. `/docker-entrypoint-initdb.d` chỉ dành cho giai đoạn cluster trống

Official image hỗ trợ các script và file SQL đặt trong `/docker-entrypoint-initdb.d` theo các dạng được hỗ trợ. Chúng chạy **trong quá trình init lần đầu** khi cluster mới được tạo, không tự chạy ở mỗi lần container khởi động.

Ví dụ:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data
      - ./sql/bootstrap.sql:/docker-entrypoint-initdb.d/10-bootstrap.sql:ro

volumes:
  db_data: {}
```

Đây là **minh họa** về mount script; cần cấu hình môi trường PostgreSQL và file SQL thật mới chạy lần đầu được. Khi `db_data` đã chứa cluster:

- Thay nội dung `./sql/bootstrap.sql` **không** khiến script tự chạy lại sau `restart`.
- `docker compose down` rồi `up` thường giữ named volume, nên script cũng **không** được chạy lại.
- `docker compose down -v` có thể xóa volume dữ liệu, **không phải** cách an toàn để “chạy lại bootstrap” trong môi trường có dữ liệu cần giữ.

### 7.3. Script khởi tạo lỗi có thể để lại trạng thái chưa hoàn tất

Một số thao tác tạo cluster/database có thể đã xảy ra trước khi một script trong `/docker-entrypoint-initdb.d` lỗi. Nếu entrypoint dừng và bạn restart với data directory đã có cluster, **không nên giả định các script còn thiếu sẽ được tự thực thi tiếp**.

Hãy kiểm tra log lỗi, trạng thái dữ liệu thực, backup và cách sửa idempotent. Với hệ thống đã có dữ liệu, ưu tiên công cụ migration riêng có **version ledger, transaction/lock và kiểm soát retry**.

### 7.4. Data directory và volume quyết định vòng đời

Ví dụ official `postgres:16-alpine` trong bài:

```yaml
volumes:
  - db_data:/var/lib/postgresql/data
```

Đường dẫn trên dành cho PostgreSQL 16 theo cấu hình image được sử dụng. Các dòng image hoặc phiên bản PostgreSQL khác có thể có yêu cầu bố trí PGDATA khác; phải kiểm tra tài liệu version/image trước khi thay.

**Named volume** bảo tồn file database qua recreate container khi bạn gắn lại đúng volume, nhưng không tự tạo bản backup, bảo đảm giao dịch nghiệp vụ hợp lệ hay phục hồi nếu host/storage bị hỏng.

## 8. Bài lab có kiểm soát: DB healthy nhưng chưa có bảng

Bài thực hành chia **hai giai đoạn độc lập** nhằm tránh một race khó tái tạo:

- **Giai đoạn A:** chỉ khởi động `db` rồi chạy `early_probe`. Database đã healthy, nhưng chưa có bootstrap/migration nên truy vấn bảng ứng dụng **thất bại có chủ đích**.
- **Giai đoạn B:** bật profile `safe` để chạy `bootstrap` rồi `app_probe`. App chỉ được start sau khi job tạo bảng **exit 0**, nên truy vấn thành công.

Ta dùng Compose profiles ở đây **chỉ để tách hai phép thử**, không xem profile là readiness check. Không dùng dữ liệu hoặc mật khẩu thật.

### 8.1. Tạo thư mục lab

```text
compose-db-readiness-lab/
  compose.yaml
```

Trên Bash/WSL:

```bash
mkdir -p compose-db-readiness-lab
cd compose-db-readiness-lab
```

Trên PowerShell, có thể dùng `New-Item -ItemType Directory -Force compose-db-readiness-lab`, sau đó `Set-Location compose-db-readiness-lab`.

**Quan trọng:** Lab cần một **project/volume mới, chưa có bảng `ready_marker`**. Hãy đặt trong thư mục riêng và xác minh không có project dữ liệu thật trùng tên. Không xóa volume bất kỳ chỉ để chạy ví dụ.

### 8.2. File `compose.yaml` đầy đủ

```yaml
name: compose-db-readiness-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: lab-only-not-a-real-secret
      POSTGRES_DB: labdb
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -p 5432 -U lab -d labdb"]
      interval: 3s
      timeout: 3s
      retries: 20
      start_period: 5s
    restart: "no"

  early_probe:
    image: postgres:16-alpine
    profiles: ["race"]
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGPASSWORD: lab-only-not-a-real-secret
    command:
      - /bin/sh
      - -ec
      - |
        echo "EARLY_PROBE_STARTED_AFTER_DB_HEALTHY"
        psql -h db -p 5432 -U lab -d labdb -v ON_ERROR_STOP=1 \
          -c "SELECT note FROM public.ready_marker WHERE id = 1"
        echo "EARLY_PROBE_SQL_SUCCEEDED"
    restart: "no"

  bootstrap:
    image: postgres:16-alpine
    profiles: ["safe"]
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGPASSWORD: lab-only-not-a-real-secret
    command:
      - /bin/sh
      - -ec
      - |
        echo "BOOTSTRAP_STARTED"
        sleep 8
        psql -h db -p 5432 -U lab -d labdb -v ON_ERROR_STOP=1 \
          -c "CREATE TABLE IF NOT EXISTS public.ready_marker (id integer PRIMARY KEY, note text NOT NULL)" \
          -c "INSERT INTO public.ready_marker (id, note) VALUES (1, 'ready') ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note"
        echo "BOOTSTRAP_COMPLETED"
    restart: "no"

  app_probe:
    image: postgres:16-alpine
    profiles: ["safe"]
    depends_on:
      db:
        condition: service_healthy
      bootstrap:
        condition: service_completed_successfully
    environment:
      PGPASSWORD: lab-only-not-a-real-secret
    command:
      - /bin/sh
      - -ec
      - |
        psql -h db -p 5432 -U lab -d labdb -v ON_ERROR_STOP=1 \
          -c "SELECT note FROM public.ready_marker WHERE id = 1"
        echo "APP_QUERY_SUCCEEDED_AFTER_BOOTSTRAP"
        exec sleep 3600
    restart: "no"

volumes:
  db_data: {}
```

**Giải thích cấu hình:**

| Service | Profile | Cần chờ gì? | Hành vi |
|---|---|---|---|
| `db` | Không có | Không phụ thuộc | PostgreSQL lưu trên named volume, báo healthy qua TCP `pg_isready` |
| `early_probe` | `race` | `db: service_healthy` | Thử query bảng **trước bootstrap**, trả lỗi nếu bảng chưa có |
| `bootstrap` | `safe` | `db: service_healthy` | Đợi minh họa 8 giây, tạo bảng/marker và **exit 0** |
| `app_probe` | `safe` | `db: service_healthy` và `bootstrap: service_completed_successfully` | Query marker sau bootstrap rồi giữ container chạy |

`early_probe` và `bootstrap` dùng cùng image `postgres:16-alpine` để có công cụ `psql`. `app_probe` đóng vai **client mô phỏng ứng dụng**, không phải một HTTP API thực tế. Dữ liệu `ready_marker` là bảng học tập đơn giản, không đại diện schema production.

**Tại sao có `sleep 8` trong bootstrap?** Chỉ để tạo một khoảng thời gian dễ quan sát trong lab. Trong production, không dùng sleep cố định như điều kiện readiness; job phải thực hiện và xác minh công việc thật.

**Tại sao dùng `PGPASSWORD`?** Để lab tự chứa, giá trị chỉ là token giả công khai. Đối với production, cấp credential qua secret manager/Compose secrets hoặc cơ chế identity phù hợp; tránh đưa password thật vào YAML, process environment hoặc log.

**Tại sao không publish `ports: 5432:5432`?** Các container giao tiếp qua Docker Compose network bằng hostname `db`. Không cần mở cổng database ra host để test service nội bộ.

### 8.3. Kiểm tra cấu trúc

```bash
docker compose config --quiet
docker compose --profile race config --quiet
docker compose --profile safe config --quiet
docker compose --profile race config --services
docker compose --profile safe config --services
```

Kỳ vọng các lệnh `config --quiet` không báo lỗi. Profile `race` chọn `db` và `early_probe`; profile `safe` chọn `db`, `bootstrap` và `app_probe`.

Lưu ý `docker compose config` hiển thị mô hình sau xử lý/nội suy; với project thật, output có thể chứa biến môi trường hoặc config nhạy cảm. Không đưa nguyên output vào log/ticket công khai.

### 8.4. Giai đoạn A — chỉ khởi động database

```bash
docker compose up -d db
docker compose ps -a db
docker compose logs --no-color --tail=50 db
```

Ban đầu `db` có thể là `running (health: starting)`. Chờ healthcheck đạt `healthy` trước khi kết luận server TCP đã sẵn sàng. Trạng thái có thể thay đổi theo tốc độ host, image và lần tạo volume.

Bạn có thể kiểm tra thủ công từ chính container DB:

```bash
docker compose exec -T db pg_isready -h 127.0.0.1 -p 5432 -U lab -d labdb
```

Kỳ vọng công cụ báo server **accepting connections** khi đạt M2. Nếu command chạy quá sớm, thử lại sau khi kiểm tra logs/healthcheck.

### 8.5. Kiểm tra DB có nhận truy vấn đơn giản hay không

Với `db` đang chạy:

```bash
docker compose exec -T db psql -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "SELECT 1 AS basic_sql_ok;"
```

Kỳ vọng một dòng `basic_sql_ok = 1`. Phép thử dùng client `psql` trong container `db`, thường kết nối qua Unix socket local. Nó hữu ích để biết SQL engine hoạt động, nhưng **chưa thay thế** phép thử qua network từ container app với credential app.

Để thấy bảng chưa được tạo, thử:

```bash
docker compose exec -T db psql -U lab -d labdb \
  -At -v ON_ERROR_STOP=1 \
  -c "SELECT COALESCE(to_regclass('public.ready_marker')::text, 'not-created');"
```

Trong project/volume mới, kỳ vọng kết quả `not-created`. Nếu trả `ready_marker`, dữ liệu từ lần thực hành trước vẫn tồn tại; phép thử “chưa có bảng” không còn đúng. Không xóa volume mù quáng trên một Docker Engine dùng chung.

### 8.6. Giai đoạn A — probe kết nối thật nhưng query thất bại

Khi database đã `healthy`, khởi động **chỉ** `early_probe`:

```bash
docker compose --profile race up -d early_probe
docker compose --profile race ps -a
docker compose --profile race logs --no-color early_probe
```

Đây là lệnh **được dự kiến có service probe thất bại**. Phép thử `early_probe` sử dụng TCP hostname `db` và credential demo, sau đó thực hiện:

```sql
SELECT note FROM public.ready_marker WHERE id = 1;
```

Trên database mới chưa bootstrap, PostgreSQL trả lỗi tương tự:

```text
ERROR: relation "public.ready_marker" does not exist
```

`psql` với `ON_ERROR_STOP=1` trả mã khác 0, khiến `early_probe` ở trạng thái `exited (nonzero)`. Lỗi đó là **kết quả mong muốn của bài thử**: PostgreSQL đã healthy ở mức listener, nhưng điều kiện schema của ứng dụng **chưa thỏa**.

**Đừng đánh giá chỉ bằng exit code của `docker compose up -d`:** chế độ detached có thể báo rằng thao tác tạo/start container đã hoàn thành, dù một one-shot service sau đó thoát với lỗi SQL. Hãy xem `ps -a`, logs và exit code của **container probe**.

Để xem exit code rõ ràng, lấy ID:

```bash
docker compose --profile race ps -a -q early_probe
```

Thay `CONTAINER_ID` bằng giá trị nhận được:

```bash
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}}' CONTAINER_ID
```

Không suy rằng PostgreSQL bị hỏng chỉ vì một truy vấn bảng chưa tồn tại thất bại. Server vẫn có thể đang healthy; lỗi nằm ở **mức schema readiness**.

## 9. Giai đoạn B — khởi tạo schema rồi mới cho app query

### 9.1. Kích hoạt nhóm safe

Giữ `db` và named volume hiện tại, chạy:

```bash
docker compose --profile safe up -d
docker compose --profile safe ps -a
```

Compose xử lý dependency graph:

```text
db (server nhận kết nối TCP, healthy)
   |
   | condition: service_healthy
   v
bootstrap (chạy SQL tạo bảng, upsert marker)
   |
   +-- exit 0 ------------------------+
   |                                 |
   +-- exit nonzero --> gate không đạt
                                     |
                 condition: service_completed_successfully
                                     |
                                     v
                          app_probe được start
                                     |
                                     +-- Query bảng marker qua TCP
                                     +-- APP_QUERY_SUCCEEDED_AFTER_BOOTSTRAP
```

Vì `bootstrap` có `sleep 8` để minh họa, bạn có thể quan sát `app_probe` chưa được start ngay trong khoảng đó. Kết quả log/thời điểm thực tế phụ thuộc tốc độ Docker Compose và thời điểm gọi lệnh.

### 9.2. Đọc logs và xác nhận kết quả

```bash
docker compose --profile safe logs --no-color bootstrap app_probe
docker compose --profile safe ps -a
```

Kỳ vọng:

- `bootstrap` in `BOOTSTRAP_STARTED`, chạy hai câu SQL và `BOOTSTRAP_COMPLETED`, rồi kết thúc với **exit code 0**.
- `app_probe` chỉ chạy sau đó, có `APP_QUERY_SUCCEEDED_AFTER_BOOTSTRAP`, rồi tiếp tục `sleep 3600`.
- `db` giữ trạng thái healthy khi không có sự cố.

Nếu `bootstrap` trả lỗi, **không** bỏ điều kiện `service_completed_successfully` chỉ để app chạy. Cần chẩn đoán SQL, credential, quyền, transaction và trạng thái dữ liệu.

### 9.3. Xác minh bảng bằng SQL

```bash
docker compose exec -T db psql -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "SELECT id, note FROM public.ready_marker ORDER BY id;"
```

Kỳ vọng:

```text
 id | note
----+-------
  1 | ready
```

Điều này chứng minh bảng và marker demo hiện có. Nó **không phải phép thử end-to-end** của một ứng dụng production; ở môi trường thật, phải kiểm tra schema version, quyền ứng dụng, dữ liệu cần thiết và hành vi phục vụ request.

### 9.4. Chạy lại cùng probe sau bootstrap

Trước đó, `early_probe` thất bại vì bảng chưa tồn tại. Bây giờ thử **one-off container mới** của cùng service:

```bash
docker compose --profile race run --rm early_probe
```

Kỳ vọng:

```text
EARLY_PROBE_STARTED_AFTER_DB_HEALTHY
 note
-------
 ready
EARLY_PROBE_SQL_SUCCEEDED
```

Đây là so sánh hữu ích: **cùng database endpoint, cùng tài khoản và cùng SQL**, nhưng trước bootstrap lỗi, sau bootstrap thành công. Tên `early_probe` chỉ là tên service trong lab; khi chạy lại sau bootstrap, nó không còn “sớm” theo thời gian.

Lệnh `run --rm` dùng one-off container và xóa nó sau khi hoàn thành; không làm container `early_probe` đã bị exited từ giai đoạn A tự biến mất. Có thể kiểm tra các container hiện có bằng `ps -a` với profile phù hợp.

## 10. Vì sao volume khiến lần thử sau có kết quả khác?

### 10.1. `down` mặc định không xóa named volume

```bash
docker compose --profile safe --profile race down
```

Lệnh dừng/xóa các container thuộc project và network liên quan, nhưng **named volume `db_data` được giữ** nếu không dùng `--volumes`. Khi chạy `docker compose up -d db` lần sau, PostgreSQL có thể thấy cluster cũ với bảng `ready_marker` đã tồn tại.

Do đó **giai đoạn A không còn là “DB có schema trống”**. `early_probe` có thể thành công ngay, dù chưa chạy bootstrap của lượt mới. Đây là hệ quả của **dữ liệu bền vững**, không phải Compose tự “nhớ” hay tự đảm bảo migration chỉ chạy một lần vĩnh viễn.

### 10.2. Đừng dùng `down -v` như giải pháp mặc định

Lệnh sau có thể xóa named volume của project:

```bash
# CẢNH BÁO: LỆNH CÓ THỂ XÓA DỮ LIỆU; không chạy trên stack thật.
docker compose down --volumes
```

Nếu muốn làm lại lab từ trạng thái sạch, hãy **xác minh đó chỉ là project lab cô lập**, biết volume nào sẽ bị xóa và không có dữ liệu cần giữ. Không thực hiện `down -v`/`docker volume prune` trên Docker Engine dùng chung để sửa một lỗi readiness.

### 10.3. Bootstrap có thể được chạy lại

Một one-shot service như `bootstrap` có thể chạy lại khi container của nó bị remove/recreate. Trong bài này SQL dùng:

```sql
CREATE TABLE IF NOT EXISTS public.ready_marker (
  id integer PRIMARY KEY,
  note text NOT NULL
);

INSERT INTO public.ready_marker (id, note)
VALUES (1, 'ready')
ON CONFLICT (id)
DO UPDATE SET note = EXCLUDED.note;
```

Nên chạy lặp lại **không tạo bản ghi trùng** đối với marker demo. Nhưng sản phẩm thật cần migration framework, version ledger, transaction/locking và khả năng hồi phục khi migration một phần. `service_completed_successfully` chỉ quan sát **exit code của job**, không cung cấp exactly-once hay database transaction.

## 11. Thiết kế healthcheck theo mục đích sử dụng

Không có một healthcheck duy nhất luôn phù hợp với mọi tình huống. Nên quyết định **mục tiêu của probe** trước.

### 11.1. Mục tiêu: database server có lắng nghe TCP chưa?

```yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab -d labdb"]
  interval: 3s
  timeout: 3s
  retries: 20
  start_period: 5s
```

Phù hợp để service phụ thuộc chờ M2 trước khi tiến hành xác thực/truy vấn sâu hơn.

### 11.2. Mục tiêu: app role truy vấn SQL cơ bản được chưa?

Ví dụ ở mức **client probe** (không cần biến nó thành healthcheck của DB container):

```bash
psql -h db -U app_readonly -d appdb \
  -v ON_ERROR_STOP=1 \
  -c "SELECT 1;"
```

Lệnh chỉ chạy được nếu role/database/credential và quyền thật sự đã được cấp. Trong production, nhận secret qua cơ chế bảo mật phù hợp, không để plaintext trong Compose YAML hoặc shell history. Đưa phép thử này vào **app readiness** hoặc một **job kiểm tra** nếu mục tiêu là xác minh đúng đường đi của ứng dụng.

### 11.3. Mục tiêu: schema của một release đã đạt version mong muốn?

Ứng dụng có thể dùng bảng lịch sử migration, ví dụ dạng khái niệm:

```sql
SELECT version
FROM schema_migrations
ORDER BY applied_at DESC
LIMIT 1;
```

Bảng và cột này chỉ là **minh họa**; mỗi migration framework có cấu trúc ledger riêng. Một phép kiểm tra đúng có thể cần so sánh version, checksum và trạng thái migration, chứ không chỉ xem một bảng bất kỳ có tồn tại.

### 11.4. Mục tiêu: ứng dụng đã sẵn sàng phục vụ người dùng?

Đó thường là healthcheck của chính **ứng dụng**, ví dụ một endpoint readiness:

```yaml
services:
  api:
    image: example/api:demo
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8080/ready"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s
```

Đây là ví dụ **khái niệm**: image demo không được cung cấp; cần binary `wget` và endpoint `/ready` thực sự tồn tại trong image/app. Readiness endpoint nên xác minh những dependency cần thiết với timeout và tần suất vừa đủ, không chạy truy vấn nặng hoặc sửa dữ liệu mỗi vài giây.

### 11.5. Chọn mức kiểm tra tương xứng

| Điều cần bảo đảm | Probe thường dùng | Nên chạy ở đâu? |
|---|---|---|
| PostgreSQL đã mở listener | `pg_isready` TCP | DB healthcheck |
| Role ứng dụng đăng nhập và SELECT được | `psql`/driver client với credential app | App/client test hoặc init/preflight job |
| Schema migration xong | Migration job + version ledger | Job one-shot và app startup validation |
| API xử lý request thành công | HTTP readiness/functional query | Healthcheck hoặc external monitoring của API |
| DB không lỗi trong vận hành lâu dài | Metrics/logs/alert/reconnect | Monitoring + tầng ứng dụng, không chỉ startup gate |

## 12. Timeout, retry và sự cố sau khi startup

### 12.1. Hiểu các tham số healthcheck

| Tham số | Công dụng | Hệ quả vận hành |
|---|---|---|
| `test` | Lệnh xác định pass/fail | Lệnh sai khiến DB bị đánh dấu unhealthy dù DB vẫn tốt |
| `interval` | Khoảng cách chạy probe định kỳ | Quá ngắn tăng tải/ồn log |
| `timeout` | Thời gian tối đa của một lần probe | Quá ngắn gây false negative khi host chậm |
| `retries` | Số lần probe liên tiếp thất bại trước khi chuyển unhealthy | Quá ít dễ đánh dấu unhealthy trong giai đoạn boot |
| `start_period` | Khoảng ân hạn khi mới khởi động trước khi tính các lần thất bại theo quy tắc Docker | Cần cân bằng giữa DB bootstrap chậm và phát hiện lỗi thật |
| `start_interval` | Nhịp probe trong giai đoạn đầu nếu phiên bản Compose/Engine hỗ trợ | Hữu ích để giảm độ trễ phát hiện ready; phải kiểm tra version |

Không suy thời gian “chờ tối đa” đơn giản bằng đúng `interval × retries` trong mọi trường hợp: còn `start_period`, `timeout`, thời điểm scheduling và hành vi healthcheck. Nếu DB cần recovery dài, đặt timeout/retries đủ thực tế, đồng thời có cảnh báo nếu lâu không healthy.

### 12.2. Retry ở ứng dụng vẫn bắt buộc

Một API có thể:

1. Chờ DB healthy và migration xong trong lúc Compose startup.
2. Mở connection pool và phục vụ request.
3. Vài phút sau DB restart hoặc failover.
4. Những kết nối cũ bị đóng; API phải tạo lại kết nối.

`depends_on` **không** giúp API tự xử lý bước 3–4. Một chiến lược retry tốt thường có:

- **Timeout** rõ cho mỗi lần connect/query.
- **Backoff có giới hạn** (và jitter nếu nhiều client cùng retry).
- Phân loại lỗi **transient** với lỗi cố định như mật khẩu sai/permission denied.
- Không retry vô hạn các transaction có tác động nghiệp vụ khó đảo ngược.
- Circuit breaker và trạng thái readiness phù hợp khi dependency không sẵn sàng.
- Log đủ metadata để chẩn đoán nhưng **không in credential**.

### 12.3. Không biến healthcheck thành một truy vấn đắt đỏ

Một healthcheck chạy mỗi vài giây không nên quét toàn bộ bảng, tạo record mới hoặc thực hiện migration. Những phép thử nặng có thể làm database quá tải, tạo lock contention và vô tình biến việc giám sát thành nguồn gây lỗi.

Với schema readiness, nếu kiểm tra cần dữ liệu/logic phức tạp, hãy dùng job one-shot hoặc phép kiểm tra bên ứng dụng theo chu kỳ hợp lý, không nhét toàn bộ vào DB liveness probe.

### 12.4. Tránh nhầm job bootstrap với init lần đầu

`/docker-entrypoint-initdb.d` chỉ chạy khi cluster mới; job `bootstrap` riêng có thể chạy **mỗi khi job container được tạo lại**. Nếu thay schema theo release, dùng migration tool có version ledger; đừng chờ restart database để tự áp script mới, cũng đừng xóa dữ liệu volume chỉ để lặp lại init.

## 13. Tình huống phát triển, CI và production

### 13.1. Development

Dev cần stack tái tạo được, nhưng có thể chấp nhận dữ liệu giả và volume local:

- Dùng database với named volume rõ ràng; tách project name để tránh ghi nhầm dữ liệu.
- Đặt healthcheck PostgreSQL theo TCP.
- Dùng migration/seed job hoặc lệnh migration có kiểm tra exit code.
- Kiểm tra app có truy vấn đúng schema sau init.
- Khi reset lab, xác nhận volume chứa **chỉ dữ liệu giả** trước khi chủ động xóa.

Không lấy việc `pg_isready` trả 0 làm kết luận “mọi bảng đã sẵn sàng”.

### 13.2. CI integration test

Một pipeline thường cần:

```text
Checkout đúng commit
      |
      v
Build/pull image & Compose config --quiet
      |
      v
Start DB -> wait healthy
      |
      v
Run migrations -> verify exit 0
      |
      v
Start app/test runner -> functional SQL/HTTP tests
      |
      v
Collect logs, exit codes, test artifacts
      |
      v
Cleanup project/volume theo chính sách
```

Mỗi CI job nên có project name/volume riêng nếu chạy song song, tránh hai pipeline migration cùng một database. Không để credential thật trong image hoặc log. `docker compose up -d` chỉ báo một số thao tác start; muốn CI chứng minh test/migration hoàn tất thành công, hãy kiểm tra **exit code của job** và kết quả test riêng.

### 13.3. Production

Ở môi trường production, schema migration có thể cần rollout tương thích tiến/lùi, khóa migration, backup/restore và thời gian bảo trì. Không tự động chạy một migration phá dữ liệu vào mỗi lần `docker compose up` nếu chưa đánh giá:

- Một container job có thể bị recreate và thực hiện lại.
- Nhiều instance/nhóm có thể triển khai cùng lúc.
- Cột/bảng cũ có thể vẫn đang được service phiên bản trước sử dụng.
- Một migration thành công ở DB không đảm bảo app mới đã healthy.
- Một lần healthcheck healthy không đảm bảo future availability.

Hãy triển khai theo quy trình được quản lý, với kiểm chứng read/write chức năng, cảnh báo và phương án rollback. Compose local không thay thế HA, database backup hay công cụ quản trị migration.

## 14. Chẩn đoán lỗi theo đúng tầng

| Triệu chứng | Tầng có thể gặp vấn đề | Hướng kiểm tra có kiểm soát |
|---|---|---|
| `db` hiện `running`, API báo `connection refused` | M1 chưa đạt M2, sai host/port/network | Xem DB logs, healthcheck, host `db` từ container client và endpoint TCP |
| `pg_isready` báo accepting nhưng `psql` auth fail | M2 đạt, M3 chưa đạt | Kiểm tra role/database/password/`pg_hba.conf`/TLS và quyền |
| `SELECT 1` thành công nhưng truy vấn bảng lỗi | M3 đạt, M4 chưa đạt | Kiểm tra migration, schema, search_path, role/table và dữ liệu |
| `docker compose up` báo DB chạy mà app vẫn fail | Dùng short `depends_on`/`service_started` | Chờ `service_healthy` và bootstrap job exit 0 khi cần |
| DB healthcheck unhealthy trong lần init đầu | Init/recovery lâu hoặc probe sai | Xem startup logs, TCP host, timeout, start_period |
| `pg_isready` qua socket báo sớm | Server tạm đang chạy trong official entrypoint | Sử dụng endpoint TCP rõ ràng cho probe phù hợp |
| `bootstrap` exit khác 0 | SQL/permission/credential/script lỗi | Xem logs và exit code, không chạy app bỏ qua gate |
| `bootstrap` báo exit 0 nhưng schema sai | Script nuốt lỗi/điều kiện kiểm chứng thiếu | Dùng `ON_ERROR_STOP=1`, migration framework, functional SQL test |
| Đổi `POSTGRES_PASSWORD` nhưng DB vẫn dùng mật khẩu cũ | Volume đã có cluster | Đổi mật khẩu bằng quy trình SQL/secret rotation, không kỳ vọng env bootstrap đổi DB |
| Sửa file trong `initdb.d` nhưng script không chạy | Cluster đã tồn tại | Dùng migration có version, không xóa volume thật |
| App từng kết nối được nhưng lỗi sau DB restart | Startup gate không bảo vệ runtime | Reconnect/retry, readiness app, timeout và monitoring |
| Healthcheck `unhealthy` nhưng DB process vẫn running | Health khác process state | Không kỳ vọng restart policy tự restart chỉ vì unhealthy |
| Local pass nhưng CI fail | Khác startup timing/volume/context/credentials | Tách project CI, kiểm tra volume sạch, wait conditions và logs |
| SQL sai ở database khác | `POSTGRES_DB`, connection string hoặc service host sai | Kiểm tra client kết nối đúng endpoint, DB, role/schema |
| Chạy lại lab mà `early_probe` không thất bại | Named volume đã giữ bảng từ lần trước | Đọc marker/schema, không diễn giải đó là DB tự migration |

### 14.1. Bộ lệnh quan sát cơ bản

```bash
docker compose version
docker compose config --quiet
docker compose ps -a
docker compose logs --no-color --tail=100 db
docker compose exec -T db pg_isready -h 127.0.0.1 -U lab -d labdb
```

Để xem health status/exit code theo ID:

```bash
docker compose ps -a -q db
docker inspect --format 'state={{.State.Status}} health={{.State.Health.Status}} exit={{.State.ExitCode}}' CONTAINER_ID
```

Thay `CONTAINER_ID` bằng ID của `db`. Chỉ dùng `.State.Health.Status` cho container có healthcheck; với container khác trường Health có thể không tồn tại. Khi điều tra một service bị lỗi, xem thêm logs và exit code của **chính service đó**, không chỉ DB.

### 14.2. Cây quyết định khi API báo “database chưa sẵn sàng”

```text
API chưa query được?
  |
  +-- DB container có RUNNING không?
  |      |
  |      +-- Không --> Docker/image/volume/entrypoint/logs
  |      |
  |      +-- Có --> DB nhận TCP tại endpoint đúng chưa?
  |                   |
  |                   +-- Chưa --> pg_isready/network/startup/recovery
  |                   |
  |                   +-- Rồi --> Đăng nhập & SELECT 1 với role app?
  |                                |
  |                                +-- Không --> credentials/pg_hba/TLS/DB
  |                                |
  |                                +-- Có --> Schema/data contract đạt?
  |                                             |
  |                                             +-- Không --> migration/seed/version
  |                                             |
  |                                             +-- Có --> App readiness/connection pool/
  |                                                         query logic, timeout, runtime
  |
  +-- Không in mật khẩu hoặc xóa volume để "thử"
```

## 15. Checklist triển khai

- [ ] Tôi phân biệt container **running**, DB **accepting connections**, SQL có xác thực, schema/migration và app readiness.
- [ ] Tôi hiểu `depends_on` ngắn/`service_started` không đợi database thực sự ready.
- [ ] Tôi biết `service_healthy` chỉ chờ **healthcheck mà tôi đã khai báo**, không tự suy schema đã xong.
- [ ] PostgreSQL healthcheck kiểm tra **endpoint TCP đúng**; không vô tình nhận server bootstrap tạm qua Unix socket.
- [ ] Tôi không sử dụng `pg_isready` để chứng minh mật khẩu, database và quyền app chính xác.
- [ ] Tôi có phép thử `psql`/driver với đúng role/database/app endpoint, xác nhận SQL và schema cần thiết.
- [ ] Các script SQL báo lỗi qua exit code; `psql` dùng `ON_ERROR_STOP=1` khi thích hợp.
- [ ] Nếu cần migration/seed, tôi dùng job hữu hạn với `service_completed_successfully` hoặc workflow CI tương đương.
- [ ] Tôi không dựa vào `sleep 15` cố định như readiness check duy nhất.
- [ ] Tôi hiểu `/docker-entrypoint-initdb.d` và `POSTGRES_*` chủ yếu áp dụng khi cluster **mới**.
- [ ] Named volume đúng data directory; không xóa volume để chữa readiness nếu chứa dữ liệu cần giữ.
- [ ] Migration idempotent/versioned, có lock/transaction/backup khi rủi ro, không kỳ vọng Compose exactly-once.
- [ ] Healthcheck có timeout, interval, retries và start_period phù hợp với tốc độ startup/recovery.
- [ ] App có timeout/reconnect/backoff và xử lý lỗi runtime khi DB mất kết nối sau startup.
- [ ] Healthcheck không chạy truy vấn nặng, không tạo tác động ghi, không dùng superuser nếu không cần.
- [ ] Không lộ credential thật trong `compose.yaml`, logs, CI hoặc image; dùng secrets/identity và least privilege.
- [ ] Khi CI chạy song song, các job dùng project/volume/backend tách biệt theo yêu cầu.
- [ ] Tôi xác minh `ps -a`, logs, exit code, health status và **functional query**, không chỉ nhìn “container xanh”.

**Câu hỏi tự kiểm tra**

1. Vì sao `docker compose ps` báo `db running` chưa đủ để biết PostgreSQL sẵn sàng nhận kết nối TCP?
2. `pg_isready -h 127.0.0.1` trong container DB khác thế nào với `pg_isready -h db` từ container client?
3. Tại sao `pg_isready` có thể trả 0 dù bạn chưa chứng minh credential hoặc database của ứng dụng là hợp lệ?
4. Vai trò của `ON_ERROR_STOP=1` trong một SQL bootstrap job dùng làm startup gate là gì?
5. Nếu `SELECT 1` thành công nhưng `SELECT * FROM public.orders` lỗi, bạn đang gặp vấn đề ở mốc M3 hay M4?
6. Vì sao dùng `pg_isready` qua Unix socket trên official PostgreSQL image có thể khiến healthcheck báo sớm trong lần init đầu?
7. Khi nào nên dùng `service_healthy`, khi nào nên dùng `service_completed_successfully`?
8. Tại sao `POSTGRES_DB` hoặc script trong `/docker-entrypoint-initdb.d` không tự chạy lại khi named volume đã chứa cluster?
9. Trong bài lab, tại sao `early_probe` thất bại trước bootstrap nhưng cùng query lại thành công khi gọi `run --rm` sau bootstrap?
10. Nếu app đã startup thành công nhưng mất kết nối sau khi DB restart, cơ chế nào ở tầng app phải xử lý?
11. Vì sao `docker compose down -v` không phải cách chấp nhận được để giải quyết “schema không đúng” trên database thật?
12. Nếu healthcheck chỉ `SELECT 1`, liệu nó có chứng minh một migration release đã hoàn tất hay không?

## Tài liệu tham khảo chính thức

- [Docker Compose — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Compose file reference — depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Compose file reference — healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Compose CLI — run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Compose CLI — logs](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Compose CLI — down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose — Use profiles](https://docs.docker.com/compose/how-tos/profiles/)
- [PostgreSQL — pg_isready](https://www.postgresql.org/docs/current/app-pg-isready.html)
- [PostgreSQL — psql](https://www.postgresql.org/docs/current/app-psql.html)
- [PostgreSQL — Client Authentication](https://www.postgresql.org/docs/current/client-authentication.html)
- [PostgreSQL Docker Official Image — Docker Hub](https://hub.docker.com/_/postgres)
- [PostgreSQL Docker Official Image — Docker Library entrypoint and docs](https://github.com/docker-library/postgres)
- [Docker Engine — Volumes](https://docs.docker.com/engine/storage/volumes/)

**Ghi nhớ:** **`running` chỉ nói container đã chạy; `pg_isready` chủ yếu nói PostgreSQL đang chấp nhận kết nối; truy vấn SQL bằng đúng role/app mới kiểm tra được xác thực và quyền; migration/schema contract mới chứng minh database sẵn sàng cho nghiệp vụ.** Trong Compose, dùng `service_healthy` để chờ listener và `service_completed_successfully` để chờ bootstrap hữu hạn thành công, rồi vẫn kiểm tra chức năng và có retry/reconnect ở runtime. Không dùng một dòng `sleep`, một chấm xanh trong `ps` hoặc thao tác xóa volume để thay thế kiểm tra readiness chính xác.
