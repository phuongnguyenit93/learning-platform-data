# Chạy lệnh một lần với run và lệnh trong container có sẵn với exec

Một đội phát triển cần chạy migration trước khi nâng cấp API. Có người dùng `docker compose exec api python migrate.py`, người khác dùng `docker compose run --rm api python migrate.py`. Hai lệnh trông giống nhau vì đều chạy Python **với cấu hình service `api`**, nhưng chúng không tương đương: **`exec` chạy thêm một tiến trình trong container service đang chạy; `run` tạo một container mới để thực hiện tác vụ một lần (one-off)**.

Sự khác biệt này tác động trực tiếp tới **biến môi trường, image thực thi, filesystem, named volumes, mạng, dependency, published ports, trạng thái tiến trình chính, log, exit code và công tác dọn dẹp**. Nếu chọn nhầm, một lệnh quản trị có thể chạy trên phiên bản ứng dụng cũ, không thấy file được tạo trong writable layer của container chính, cạnh tranh ghi vào database, hoặc vô tình mở thêm cổng.

Bài thuộc chương **Vận hành Compose** trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nội dung gắn với Docker Engine, Dockerfile/BuildKit, image, container lifecycle, mạng, volume, giới hạn tài nguyên, healthcheck, bảo mật và xử lý lỗi. Mục tiêu là **biết khi nào chọn `docker compose run`, khi nào chọn `docker compose exec`, và xác minh thao tác chỉ ảnh hưởng đúng tài nguyên được phép**.

## 1. Mô hình tư duy: chạy lệnh ở đâu?

Giả sử Compose định nghĩa service `api` đã chạy một container phục vụ HTTP.

```mermaid
flowchart TD
    CLI["Docker Compose CLI"] --> CHOICE{"Mục đích"}
    CHOICE -->|"exec api COMMAND"| RUNNING["Container api đang chạy"]
    RUNNING --> PROC["Tạo thêm process COMMAND trong cùng container"]
    CHOICE -->|"run api COMMAND"| NEW["Tạo one-off container mới từ cấu hình api"]
    NEW --> JOB["COMMAND chạy làm tiến trình chính của one-off"]
    RUNNING --> SHARED["Có thể dùng chung named volumes / networks"]
    NEW --> SHARED
```

**`docker compose exec SERVICE COMMAND`:**

- Tìm **container service đang chạy** thuộc Compose project được chọn.
- Chạy thêm một process bên trong container đó.
- Dùng cùng filesystem đang nhìn thấy, mounts, network namespace và những tài nguyên container hiện tại.
- Không tạo container mới và không khởi động lại PID 1 chỉ vì lệnh `exec`.
- Không thể thực thi theo cách thông thường nếu không có container đang chạy cho service.

**`docker compose run [OPTIONS] SERVICE [COMMAND] [ARGS...]`:**

- Tạo **container one-off mới** dựa trên cấu hình service và image có thể sử dụng được.
- Chạy command được chỉ định thay cho `command` mặc định của service; **ENTRYPOINT vẫn có hiệu lực** trừ khi được ghi đè.
- Có writable layer riêng, container ID riêng, lifecycle/exit code riêng.
- Có thể hoạt động **ngay cả khi container chính của service chưa được khởi động**.
- Có thể sử dụng các volumes và networks đã khai báo của service, nên dữ liệu chung vẫn có thể bị ảnh hưởng.
- **Không publish các cổng `ports:` của service theo mặc định**, khác với container được khởi chạy bằng `up` trong mô hình thông dụng.

### So sánh nhanh

| Tiêu chí | `docker compose run` | `docker compose exec` |
| --- | --- | --- |
| Đối tượng thực thi | **Container one-off mới** | **Container service có sẵn, đang chạy** |
| Cần `up` trước? | Không nhất thiết | **Có**, hoặc service đã chạy sẵn |
| Writable layer | Mới, riêng | Lớp ghi của container hiện tại |
| Named volume đã gắn | Có thể gắn lại theo service config | Sử dụng đúng mount hiện tại |
| Mạng | Attach theo service config, DNS/alias có lưu ý riêng | Dùng namespace/network hiện tại |
| `ports:` | Không publish mặc định | Không tạo mapping mới, dùng mapping đã có |
| Service `command` | Có thể bị thay bằng command one-off | PID 1 không bị thay; chỉ thêm process |
| `ENTRYPOINT` | Còn tác dụng, trừ khi dùng `--entrypoint` | Không chạy lại ENTRYPOINT |
| Kết thúc command | One-off có thể dừng; dùng `--rm` để xóa | Process exec kết thúc, container chính vẫn có thể chạy |
| Dùng trong CI | Job độc lập, test/lint/migration có kiểm soát | Chẩn đoán một instance đang chạy |
| Có thể tác động dữ liệu production? | **Có**, qua volume/network/secrets | **Có**, ngay trong instance hiện tại |

**Nguyên tắc chọn lệnh:** nếu mục tiêu là **tạo một tác vụ độc lập** với vòng đời riêng, ưu tiên `run`. Nếu mục tiêu là **quan sát hoặc thao tác trong đúng instance đang chạy**, dùng `exec`. Với thao tác ghi dữ liệu nguy hiểm, vẫn phải xét quyền, consistency và backup cho dù chọn cách nào.

## 2. Service, container và project trong Compose

Một Compose service là **định nghĩa** cách tạo container, không phải tên duy nhất của một container đã tồn tại.

Ví dụ:

```yaml
services:
  api:
    image: alpine:3.21
    command: ["sleep", "3600"]
```

Sau:

```bash
docker compose up -d api
```

Compose tạo một container thuộc project và service `api`. Nếu chạy:

```bash
docker compose exec api sh
```

Compose chọn container phù hợp đang chạy và thực thi shell bên trong nó. Ngược lại:

```bash
docker compose run --rm api sh
```

Compose khởi tạo **một container khác** dựa trên cấu hình service `api`. Hai container có thể cùng image và cùng network, nhưng **không có cùng container ID**.

### Project name là phạm vi định danh

Khi có nhiều Compose projects, lệnh:

```bash
docker compose -p demo-dev exec api sh
```

không nhắm tới cùng đối tượng như:

```bash
docker compose -p demo-prod exec api sh
```

nếu cả hai project tồn tại và có service tên `api`. Tương tự, **tập file Compose** được cung cấp qua `-f`, `COMPOSE_FILE`, môi trường CLI và `--project-directory` có thể quyết định service config được dùng.

Trước khi chạy tác vụ quan trọng, nên ghi rõ:

```bash
docker context show
docker compose -f compose.yaml config --services
docker compose -f compose.yaml ps
```

Lệnh `config --services` cho biết tên service trong model Compose đã xử lý, không bảo đảm service đã chạy. `ps` giúp xác định instance, còn `docker context show` giúp tránh thao tác nhầm Engine cục bộ hoặc từ xa.

## 3. Cú pháp cơ bản của `run`

Cú pháp:

```text
docker compose run [OPTIONS] SERVICE [COMMAND] [ARGS...]
```

Ví dụ chạy một lệnh in thông tin runtime:

```bash
docker compose run --rm api sh -c 'id && pwd && env'
```

Trong ví dụ này:

1. Compose đọc cấu hình service `api` thuộc project.
2. Docker Engine tạo container one-off từ image tương ứng.
3. Lệnh `sh -c ...` thay `command` mặc định của service.
4. Lệnh thực thi trong môi trường container mới.
5. Sau khi command kết thúc, `--rm` yêu cầu dọn **one-off container**.

Không thể kết luận lệnh an toàn chỉ vì nó chạy một lần. Nếu service được gắn volume chứa database hoặc sử dụng credentials thật, command có thể đọc/ghi tài nguyên đó.

### Chạy không truyền command

```bash
docker compose run api
```

Khi không đưa command mới, one-off dùng **command mặc định** được cấu hình cho service/image theo cách Compose/Docker kết hợp `command` và `entrypoint`. Nếu default command là web server chạy lâu, đây không còn là “tác vụ ngắn” dù lệnh mang tên `run`.

Vì thế với migration/test/lint nên ghi rõ command và đối số, chẳng hạn:

```bash
docker compose run --rm api python -m unittest
```

Lệnh trên chỉ chạy khi image thực có Python và module test tương ứng; không phải một command chung phù hợp mọi image.

### ENTRYPOINT không tự biến mất

Giả sử image có:

```dockerfile
ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["serve"]
```

Khi chạy:

```bash
docker compose run --rm api migrate
```

Docker có thể thực thi entrypoint với đối số `migrate`, **không** bỏ qua entrypoint. Nếu entrypoint luôn khởi động web server hoặc thực hiện init nặng, one-off command có thể không đạt ý định.

Khi được phép và hiểu rõ hệ quả, có thể ghi đè entrypoint:

```bash
docker compose run --rm \
  --entrypoint /bin/sh \
  api -c 'echo one-off task'
```

Đây là cú pháp minh họa cho image có `/bin/sh`. Không thay entrypoint tùy tiện nếu nó thiết lập quyền, chứng chỉ, cấu hình hoặc lifecycle cần thiết cho công cụ.

## 4. Cú pháp cơ bản của `exec`

Cú pháp:

```text
docker compose exec [OPTIONS] SERVICE COMMAND [ARGS...]
```

Ví dụ:

```bash
docker compose exec api ps
```

Lệnh chỉ thành công nếu service `api` có container đang chạy và image có công cụ `ps`. Nhiều image tối giản không cài shell, `ps`, `curl` hoặc `bash`; lỗi `executable file not found` **không** chứng minh Docker Engine không hoạt động.

### Process được thêm vào, không thay PID 1

```bash
docker compose exec api sh -c 'echo diagnostic'
```

Docker yêu cầu container đang chạy tạo process `sh`. Khi process kết thúc:

- Container chính vẫn có thể tiếp tục chạy.
- `ENTRYPOINT` và `command` của container không tự chạy lại.
- Không có one-off container mới để dọn.
- Dữ liệu được command ghi vào writable layer hiện tại có thể ảnh hưởng trực tiếp instance chính.

### `exec` không thể hồi sinh container đã thoát

Nếu service không chạy:

```bash
docker compose exec api sh
```

Compose sẽ báo lỗi như không có container đang chạy hoặc container không ở trạng thái phù hợp. Muốn khởi động lại **instance hiện có** hoặc tạo instance theo Compose config, dùng thao tác lifecycle phù hợp:

```bash
docker compose up -d api
```

Rồi mới:

```bash
docker compose exec api sh
```

Không nên khởi động production service chỉ để debug nếu việc đó có thể gây side effects; cần đánh giá tình trạng và phương án an toàn trước.

## 5. `run` thay command nhưng không thay định nghĩa service

Giả sử:

```yaml
services:
  worker:
    image: python:3.12-alpine
    command: ["python", "/app/worker.py"]
    environment:
      APP_ENV: production
    working_dir: /app
    volumes:
      - worker-data:/data

volumes:
  worker-data:
```

Với một image thực có `/app/worker.py`, `docker compose up -d worker` khởi chạy worker theo command mặc định. Khi gọi:

```bash
docker compose run --rm worker python /app/migrate.py
```

one-off vẫn có thể kế thừa những thuộc tính của service như:

- Image và ENTRYPOINT.
- Runtime environment/working directory/user theo cấu hình.
- Volume mounts và network attachments.
- Một số runtime options/resource limits thích hợp.

Nhưng **COMMAND** được chọn là script migration, không phải command chạy worker. Container one-off cũng **không trở thành** service instance lâu dài do `up` tạo.

Trong khi đó:

```bash
docker compose exec worker python /app/migrate.py
```

chạy migration trong instance worker đang hoạt động, nơi PID 1 có thể vẫn đang xử lý các jobs đồng thời. Hai lệnh có thể đọc cùng database nhưng mức cô lập tác vụ và rủi ro contention khác nhau.

**Không đồng nhất Compose service config với mọi trạng thái runtime:** `exec` nhìn trạng thái container thực đã được tạo trước đó, còn `run` dùng service config được chọn tại lần gọi mới. Nếu config/image đã đổi nhưng service đang chạy chưa recreate, hai lệnh có thể dùng **phiên bản hoặc biến môi trường khác nhau**.

## 6. Khác biệt lớn: writable layer và named volumes

Một container có thể nhìn thấy:

```text
/app/config.ini      -> nội dung image hoặc writable layer
/tmp/runtime.txt     -> writable layer riêng của container
/data/records.txt    -> named volume gắn tại /data
```

**`exec`** chạy trong container đang hoạt động. Nếu nó sửa `/tmp/runtime.txt`, tiến trình chính và những lần `exec` tiếp theo trong **cùng container** sẽ thấy file mới.

**`run`** tạo one-off container với writable layer khác. Nếu nó ghi `/tmp/runtime.txt`, container chính không tự thấy file đó. Khi one-off bị xóa, dữ liệu chỉ nằm trong writable layer one-off có thể mất.

Ngược lại, nếu service khai báo:

```yaml
volumes:
  - app-data:/data
```

thì cả container chính và one-off có thể gắn **cùng named volume** `app-data`. File được tạo trong `/data` có thể được nhìn thấy từ cả hai container.

```mermaid
flowchart TD
    IMG["Một image dùng chung"] --> A["Service container (up)"]
    IMG --> B["One-off container (run)"]
    A --> WA["Writable layer A"]
    B --> WB["Writable layer B"]
    A --> V["Named volume app-data"]
    B --> V
    E["compose exec"] -->|"Tạo process trong A"| A
```

Điểm này rất quan trọng với migration, import hoặc batch job: **one-off là container mới, không có nghĩa dữ liệu ứng dụng được cô lập**. Named volume, database server hoặc external storage vẫn có thể được chia sẻ.

### Lưu ý về ghi đồng thời

Không phải mọi ứng dụng cho phép hai process hoặc hai container ghi đồng thời vào cùng một thư mục data:

- Một database engine có thể không cho chạy hai server cùng mở data directory.
- Một migration có thể yêu cầu khóa nghiệp vụ hoặc dừng writers.
- Một tác vụ import có thể tạo record trùng khi chạy lại.
- Một batch job dùng chung cache/temp files có thể đè dữ liệu của tiến trình chính.

**Cần backup, lock, idempotency và kế hoạch downtime/rollback** theo tính chất tác vụ; chọn `run --rm` không tự giải quyết những vấn đề đó.

## 7. Khác biệt về network và published ports

`docker compose run` khởi tạo container với các network settings của service được áp dụng theo cơ chế Compose, nhưng **không publish các cổng khai báo trong `ports:` theo mặc định**.

Ví dụ:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18099:80"
```

Dùng:

```bash
docker compose up -d web
```

trong cấu hình thông dụng sẽ tạo container `web` có published port từ host `127.0.0.1:18099` tới container `80`.

Nhưng:

```bash
docker compose run -d web
```

tạo one-off container và **không tự publish host port 18099**. Điều này tránh xung đột khi web service chính đã dùng cổng host đó.

### Khi thực sự cần publish ports cho one-off

Cho phép publish các cổng từ cấu hình service:

```bash
docker compose run --service-ports web
```

Hoặc chỉ định một host port riêng:

```bash
docker compose run \
  -p 127.0.0.1:18100:80 \
  web
```

Đây là hai lựa chọn **minh họa**, không chạy đồng thời với một published port bị chiếm. Trong production, publish cổng của một one-off job thường **không cần thiết** và có thể vô tình mở service debug ra LAN/Internet.

### `exec` không thêm port mapping

```bash
docker compose exec web sh
```

chạy command trong container web đã có. Nó **không tạo host port mới**; mọi port mapping vẫn là cấu hình lúc container được tạo. Muốn đổi published ports của service, phải cập nhật Compose model rồi recreate container theo quy trình phù hợp.

### DNS alias của one-off cũng cần phân biệt

One-off tham gia Docker network theo cấu hình service, nhưng không nên mặc định nó được công bố bằng cùng **network aliases/service DNS names** như instance chính. Docker Compose có tùy chọn:

```bash
docker compose run --use-aliases SERVICE COMMAND
```

khi cần dùng những aliases của service cho one-off trên các mạng tương ứng. Tùy chọn này có thể làm phát sinh trùng lặp tên/endpoint và khiến client gọi nhầm một bản one-off thay cho service chính. **Không dùng `--use-aliases` cho migration hoặc job tạm khi không có yêu cầu rõ ràng.**

## 8. Tác động của `depends_on` và `--no-deps`

Một service one-off có thể cần DB, cache hoặc queue được Compose cấu hình là dependency:

```yaml
services:
  task:
    image: example/task:1.0
    depends_on:
      - db

  db:
    image: postgres:17-alpine
```

Đây là **mô hình minh họa**, không phải bộ Compose có thể chạy nguyên trạng: database còn cần credentials, storage và policy.

Khi gọi:

```bash
docker compose run --rm task do-work
```

Compose có thể **khởi động những service phụ thuộc** theo cấu hình, nếu chúng chưa chạy, trước khi chạy one-off. Với dependency có health condition, thời điểm sẵn sàng phụ thuộc Compose version/config và cơ chế healthcheck.

Nếu tác vụ hoàn toàn độc lập hoặc muốn **không tự khởi động dependency**:

```bash
docker compose run --rm --no-deps task do-work
```

Cờ `--no-deps` ngăn Compose tự khởi động những service phụ thuộc theo quy tắc của lệnh. Nó **không** cắt network, xóa mounts, loại credential, chặn kết nối tới service đã chạy hoặc tự giới hạn quyền của process.

**Phân biệt hai nhu cầu:**

- “Không muốn làm DB đang dừng tự khởi động” → cân nhắc `--no-deps`.
- “Không được phép kết nối DB” → cần network, ACL và application authorization; `--no-deps` **không đủ**.

Một lệnh `exec` không có nhiệm vụ tạo các dependency mới vì nó chỉ chạy process trong container đã tồn tại.

## 9. `--rm`: dọn one-off, không dọn dữ liệu dùng chung

Khi dùng:

```bash
docker compose run --rm worker sh -c 'echo job completed'
```

Compose yêu cầu **xóa one-off container sau khi command kết thúc**. Tùy chọn này giúp tránh tích lũy hàng trăm container `Exited` từ các tác vụ lint/test nhỏ.

Tuy nhiên:

- `--rm` **không có nghĩa xóa named volumes** của service.
- `--rm` không rollback thay đổi database, object storage hoặc message queue.
- `--rm` không đảm bảo xóa dữ liệu nhạy cảm đã ghi vào external storage hoặc host bind mount.
- Các service phụ thuộc được khởi động trong quá trình run có thể vẫn tồn tại; không suy luận `--rm` luôn dọn mọi thành phần.
- Khi container đã bị xóa, metadata/logs riêng của one-off có thể không còn để inspect.

Với lệnh cần phân tích sự cố, có thể **không dùng `--rm`** và lưu container ID/names để inspect sau khi thoát. Nhưng điều đó để lại tài nguyên cần dọn có chủ đích.

### Dọn một one-off có tên được đặt rõ

```bash
docker compose run \
  --name compose-ops-once \
  worker sh -c 'echo diagnostic task'
```

Sau khi command kết thúc, nếu container vẫn được giữ:

```bash
docker container inspect compose-ops-once
docker logs compose-ops-once
docker rm compose-ops-once
```

**Không chạy nguyên ví dụ nếu tên đã có**. Nếu lệnh chạy thành công nhưng one-off đã bị xóa do policy/flag khác, inspect sẽ không tìm thấy đối tượng; đây là giới hạn cần kiểm tra trước khi kết luận lỗi.

## 10. Interactive TTY và STDIN: dùng `-T` khi script trong CI

Cả `run` và `exec` có thể thực thi lệnh tương tác. Ví dụ:

```bash
docker compose exec api sh
```

Một phiên shell tương tác có thể dùng TTY để thao tác trong container. Nhưng pipeline CI không có terminal thực, dẫn tới lỗi kiểu:

```text
the input device is not a TTY
```

### Disable pseudo-TTY

Với `exec`:

```bash
docker compose exec -T api sh -c 'echo ok'
```

Với `run`:

```bash
docker compose run --rm -T api sh -c 'echo ok'
```

`-T` nghĩa là **không cấp pseudo-TTY**. Điều này thường phù hợp cho CI/CD, shell pipelines, chuyển dữ liệu qua stdin và việc cần output máy đọc được.

### Chuyển dữ liệu qua STDIN

Một ví dụ **không tạo file nguồn trên host**:

```bash
printf 'first\nsecond\n' | \
  docker compose exec -T api sh -c 'cat > /data/import.txt'
```

Lệnh ghi file vào `/data/import.txt` của container đang chạy. Hãy chắc chắn `/data` đúng mount và dữ liệu demo, vì đây là thao tác **ghi thực** vào tài nguyên của service.

Với một one-off container mới:

```bash
printf 'hello\n' | \
  docker compose run --rm -T api cat
```

Nếu image có `cat`, output thường là:

```text
hello
```

**Không dùng TTY cho binary streams** nếu nó làm thay đổi newline, echo hoặc encoding. Với import dữ liệu, cần kiểm tra checksum, kích thước, transactions và read-only mode khi có thể.

### Interactive shell không phải lúc nào tồn tại

Image `scratch`, distroless hoặc hardened runtime có thể không có `/bin/sh`, `bash`, package manager hoặc `ps`. Trong trường hợp đó:

- Dùng binary quản trị đã có trong image theo thiết kế.
- Dùng image debug được phê duyệt gắn vào network phù hợp.
- Dùng logs, metrics và Docker inspect từ bên ngoài container.
- Không đổi production image sang image nhiều công cụ chỉ để giải quyết tạm một lỗi nhỏ.

## 11. Override environment, user và working directory

Các tùy chọn có ích khi chạy tác vụ ngắn hoặc chẩn đoán:

```bash
docker compose run --rm \
  -e JOB_MODE=verify \
  -w /data \
  worker sh -c 'printf "%s %s\n" "$JOB_MODE" "$PWD"'
```

```bash
docker compose exec \
  -e DIAGNOSTIC=1 \
  -w /data \
  worker sh -c 'printf "%s %s\n" "$DIAGNOSTIC" "$PWD"'
```

Cả hai ví dụ giả định image có shell và đường dẫn `/data`. Cú pháp option có thể khác theo phiên bản Compose; đối chiếu `docker compose run --help` và `docker compose exec --help` nếu cần.

### Những lưu ý không thể bỏ qua

| Tùy chọn | Với `run` | Với `exec` |
| --- | --- | --- |
| `-e` / `--env` | Ghi đè/thêm env cho **one-off container** | Đặt env cho **process exec**, không đổi env của PID 1 |
| `-u` / `--user` | Chọn user chạy one-off | Chọn user cho process được exec |
| `-w` / `--workdir` | Chọn working directory của one-off | Chọn working directory cho process exec |
| `-T` | Không cấp TTY cho one-off | Không cấp TTY cho process exec |
| `-d` / `--detach` | Chạy one-off ở background | Chạy process exec ở background theo khả năng hỗ trợ |
| `--rm` | Xóa one-off khi kết thúc | **Không áp dụng** vì không tạo container mới |
| `--entrypoint` | Ghi đè entrypoint khi tạo one-off | Không phải option tương đương của `exec` |
| `--service-ports` | Publish các port của service cho one-off | Không áp dụng |

Một environment variable được đặt bằng `docker compose exec -e` chỉ tồn tại trong process được exec và những tiến trình con của nó theo cơ chế môi trường tiến trình. Nó **không sửa** cấu hình environment của container đang chạy và không thể dùng để thay runtime config vĩnh viễn.

### Quyền chạy lệnh

`-u 0` có thể chạy command với user root **bên trong container** khi môi trường cho phép. Không dùng nâng quyền như giải pháp mặc định cho `Permission denied`; cần phân biệt UID/GID, mount ownership, user namespaces, SELinux và đặc quyền host. Một tác vụ quản trị nên chạy theo user có quyền tối thiểu đủ để hoàn thành.

## 12. So sánh với `docker run` và `docker exec`

Các lệnh Docker Engine nguyên thủy có điểm tương đồng nhưng phạm vi khác:

| Lệnh | Nhận đối tượng | Hành vi |
| --- | --- | --- |
| `docker run IMAGE COMMAND` | Image | Tạo container từ image với cờ runtime chỉ định |
| `docker exec CONTAINER COMMAND` | Container ID/name thực | Tạo process trong container đang chạy |
| `docker compose run SERVICE COMMAND` | Compose service | Tạo one-off từ service config |
| `docker compose exec SERVICE COMMAND` | Compose service | Chọn container service đang chạy rồi exec |

**Lợi ích của Compose:** tránh phải tự gõ lại mọi `--network`, `--volume`, `-e`, user, resource option, và không cần nhớ tên container do Compose tạo.

**Mặt trái:** một service config có volume/credential/privileged options có thể trao quyền cho cả one-off. Đừng coi thao tác này vô hại vì Compose chỉ cần tên service.

### Có nên dùng `docker exec` khi Compose có nhiều replicas?

Nếu có container ID chính xác:

```bash
docker exec CONTAINER_ID sh
```

thì chỉ rõ đối tượng là một cách hữu ích cho điều tra. Với Compose, có thể dùng option chọn replica index khi service được scale:

```bash
docker compose exec --index 2 worker sh -c 'hostname'
```

Ví dụ trên chỉ đúng khi service `worker` có replica thứ hai đang chạy theo cách Compose hỗ trợ. Không giả định `exec worker` luôn tác động đồng thời tới **mọi replicas**; thường nó nhắm tới một container được chọn (mặc định replica đầu nếu không chỉ định index).

## 13. Bài lab A: đối chiếu `run` với `exec` trên cùng service

Lab này không cần code ứng dụng hay Dockerfile. Dùng **Alpine** làm worker, **Nginx** làm service web để quan sát network/ports, và **named volume** để chứng minh hai container khác nhau vẫn có thể chia sẻ dữ liệu.

**Yêu cầu trước khi chạy:**

- Docker Engine hoặc Docker Desktop hỗ trợ Linux containers và Docker Compose plugin.
- Có quyền pull `alpine:3.21` và `nginx:alpine`.
- Thư mục mới chỉ dành cho bài lab, không trùng một Compose project đang chạy.
- Cổng host `18099` chưa được dùng.
- Các lệnh shell minh họa dùng Bash/sh; có thể chạy các lệnh `docker compose` tương tự trong terminal khác sau khi chỉnh cú pháp pipe/quote.
- Không dùng volume thật của hệ thống hoặc production database để thử nghiệm.

### 13.1. Tạo file `compose.yaml`

```yaml
name: compose-run-exec-lab

services:
  worker:
    image: alpine:3.21
    working_dir: /data
    command:
      - sh
      - -c
      - "echo worker started; exec sleep 3600"
    environment:
      APP_ENV: lab
    volumes:
      - lab-data:/data
    networks:
      - labnet

  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18099:80"
    networks:
      - labnet

volumes:
  lab-data:

networks:
  labnet: {}
```

**Ý nghĩa:**

- `worker` có command mặc định chạy `sleep 3600` để giữ container hoạt động cho các lần `exec`.
- `working_dir: /data` trỏ tới named volume, nơi cả one-off và service instance có thể nhìn thấy dữ liệu.
- `web` dùng image Nginx có sẵn với host port map dành cho bài tập.
- Hai service cùng network `labnet`, nhưng lệnh `run` không mặc định publish `web.ports`.
- Compose project name được cố định trong lab. Nếu tồn tại tên dự án trùng, phải thay tên trước khi chạy.

### 13.2. Kiểm tra cấu hình, chưa tạo container

```bash
docker context show
docker compose version
docker compose config
docker compose config --services
```

Kiểm tra các điểm:

- Service tên `worker` và `web`.
- Named volume `lab-data` và network `labnet`.
- Worker `working_dir`, `environment`, `command`.
- Web host port chỉ bind loopback của Docker host trong cấu hình thường gặp.

`docker compose config` không tạo containers hoặc chứng minh image có thể pull thành công; nó chỉ giúp kiểm tra Compose application model đã được xử lý.

### 13.3. Chạy one-off khi worker chính chưa được khởi động

Trước khi `up`, tạo file bằng `run`:

```bash
docker compose run --rm worker \
  sh -c 'printf "written by run\n" > /data/from-run.txt; cat /data/from-run.txt'
```

Output kỳ vọng:

```text
written by run
```

Tại sao lệnh này hoạt động?

1. Compose tạo one-off container từ `worker` service.
2. Nó gắn volume `lab-data` ở `/data`.
3. Lệnh `sh -c ...` thay command `sleep 3600`.
4. Sau khi lệnh hoàn tất, `--rm` dọn container one-off.
5. Named volume vẫn còn vì nó có vòng đời riêng.

Kiểm tra trạng thái service:

```bash
docker compose ps
```

Nếu chưa gọi `up`, không có container service `worker` đang chạy chỉ vì one-off vừa thực hiện xong. Trong những phiên bản lệnh, one-off đã được xóa do `--rm` nên có thể không xuất hiện trong danh sách.

### 13.4. Thử `exec` khi chưa có service container

Khi `worker` chính chưa được start:

```bash
docker compose exec worker sh -c 'echo hello'
```

Dự kiến báo lỗi vì **không có container worker đang chạy** để exec. Đây là lỗi dự kiến của bài học, không phải lý do chạy lệnh xóa dữ liệu hoặc thay Docker daemon.

### 13.5. Khởi động service worker thật

```bash
docker compose up -d worker
docker compose ps
```

Kiểm tra process chính:

```bash
docker compose exec worker sh -c 'ps'
```

Image Alpine thường có phiên bản `ps` của BusyBox. Nếu công cụ khác hoặc version khác hiển thị khác nhau, chỉ cần xác nhận `sleep 3600` đang chạy và `docker compose exec` thực sự được phép.

### 13.6. Dùng `exec` nhìn thấy dữ liệu do one-off ghi

```bash
docker compose exec worker cat /data/from-run.txt
```

Output kỳ vọng:

```text
written by run
```

Điều này chứng minh **named volume được mount vào cả hai containers**, không chứng minh hai container dùng chung writable layer.

Kiểm tra environment:

```bash
docker compose exec worker sh -c 'printf "APP_ENV=%s\n" "$APP_ENV"'
```

Output:

```text
APP_ENV=lab
```

### 13.7. Ghi vào lớp ghi của worker bằng `exec`

```bash
docker compose exec worker \
  sh -c 'printf "only in running worker\n" > /tmp/worker-only.txt'
```

Đọc lại trong worker:

```bash
docker compose exec worker cat /tmp/worker-only.txt
```

Kết quả:

```text
only in running worker
```

### 13.8. Dùng `run` thử đọc file `/tmp` của worker

```bash
docker compose run --rm worker \
  sh -c 'if [ -f /tmp/worker-only.txt ]; then echo "UNEXPECTED: file exists"; else echo "EXPECTED: file missing"; fi'
```

Kết quả kỳ vọng:

```text
EXPECTED: file missing
```

Vì đây là **one-off container khác** với writable layer riêng, nó không kế thừa file `/tmp/worker-only.txt` do `exec` tạo trong lớp ghi của worker chính. Cùng image và cùng service config **không đồng nghĩa dùng chung filesystem thay đổi ở runtime**.

### 13.9. One-off và worker vẫn chia sẻ volume

```bash
docker compose run --rm worker \
  sh -c 'printf "shared named volume\n" > /data/shared.txt'
```

```bash
docker compose exec worker cat /data/shared.txt
```

Kết quả kỳ vọng:

```text
shared named volume
```

Trong production, điều này là **lợi ích cho tác vụ quản trị hợp lệ** nhưng cũng là rủi ro nếu hai process ghi cùng dữ liệu không có locking/consistency.

### 13.10. Dọn lab sau khi đã quan sát đủ

```bash
docker compose down
```

`down` thông thường dừng/xóa containers và network của project; **named volume được giữ** theo quy tắc Compose thường dùng. Không thêm `-v` chỉ để tiện dọn khi áp dụng sang hệ thống có dữ liệu thật.

Chỉ khi chắc chắn đây là volume bài lab và không còn cần giữ dữ liệu, có thể xóa bằng lệnh dọn có chủ đích theo đúng project. Đối với production, việc xóa volume phải đi qua policy backup/phê duyệt riêng.

## 14. Bài lab B: published port của one-off khác service container

Dùng **cùng file `compose.yaml`** đã tạo ở lab A. Nếu service `web` đang chạy từ bước khác, cần stop hoặc dọn **đúng project lab** trước; cổng `18099` không thể được hai container cùng bind đồng thời trên cùng host interface.

### 14.1. Tạo Nginx one-off ở background

```bash
docker compose run -d \
  --name compose-lab-web-once \
  web
```

Lệnh dùng default command của Nginx image để chạy web server one-off. Đây là **container mới** và **không tự lấy published port của service**.

Quan sát:

```bash
docker container inspect --format \
  'name={{.Name}} ports={{json .NetworkSettings.Ports}}' \
  compose-lab-web-once

docker port compose-lab-web-once
```

Đầu ra `docker port` không có host mapping cho `80/tcp` theo hành vi mặc định của `compose run`, dù image có `EXPOSE 80` và Compose service có `ports:`.

Cần phân biệt **exposed container port metadata** với **published host port**. Một container khác trên cùng network phù hợp vẫn có thể kết nối one-off tới port 80 nếu biết endpoint và policy cho phép; one-off không mặc định có mọi service DNS alias.

### 14.2. Dọn đúng one-off trước khi tiếp tục

```bash
docker stop compose-lab-web-once
docker rm compose-lab-web-once
```

Nếu tên này đã được dùng trước đó, không chạy lại lab trước khi xác nhận quyền sở hữu đối tượng. Không dùng `docker rm -f` lên container không thuộc bài tập.

### 14.3. Khởi động web như service chính

```bash
docker compose up -d web
docker compose ps
```

Kiểm tra:

```bash
docker compose port web 80
```

Trong cấu hình thông dụng, output chứa host loopback và port `18099` (format thực tùy Compose version).

Từ **Docker host** hoặc Docker Desktop forwarding phù hợp:

```bash
curl --fail --show-error http://127.0.0.1:18099/
```

Kỳ vọng nhận HTML mặc định Nginx.

Lệnh `exec` sau đây chạy **trong service container đang hoạt động**:

```bash
docker compose exec web sh -c 'echo command inside current web container'
```

Nó **không tạo thêm một Nginx service instance** và không mở port mới.

### 14.4. Khi nào dùng `--service-ports`?

```bash
docker compose run --service-ports web
```

Đây là cú pháp minh họa khi bạn **muốn one-off publish chính những cổng được cấu hình cho service**. **Không chạy khi `web` chính đã bind `18099`**, vì sẽ xung đột cổng host.

Nếu cần one-off HTTP server thật cho một phép thử, có thể chọn cổng host khác bằng `-p` và đảm bảo bind loopback trên host phù hợp:

```bash
docker compose run \
  -p 127.0.0.1:18100:80 \
  web
```

Lệnh trên sẽ chạy Nginx foreground cho tới khi người dùng dừng; đó là hành vi đúng cho web server nhưng không phải tác vụ batch ngắn. Cần đánh giá network exposure và cleanup trước khi dùng.

### 14.5. Dọn service lab

```bash
docker compose down
```

Không dùng `docker compose down -v` nếu muốn giữ volume `lab-data` của bài A để quan sát lần sau.

## 15. Bài lab C: STDIN, exit code và tác vụ trong CI

Dùng lại project lab. Chạy worker chính để kiểm tra `exec`:

```bash
docker compose up -d worker
```

### 15.1. One-off command có exit code riêng

```bash
docker compose run --rm -T worker \
  sh -c 'echo "job failed intentionally"; exit 23'
```

Khi Compose thực thi command và trả mã thoát của one-off theo hành vi thông thường, shell/CI nên nhìn thấy **mã khác 0** tương ứng. Đây là một phép thử thất bại **có chủ đích**.

Trong Bash có thể quan sát:

```bash
docker compose run --rm -T worker sh -c 'exit 23'
echo "exit=$?"
```

Kết quả mong đợi:

```text
exit=23
```

Không chạy dòng `echo "$?"` sau một lệnh khác, vì giá trị `$?` thuộc command gần nhất. Trong PowerShell, cách lấy exit code của chương trình native khác với Bash (`$LASTEXITCODE`).

### 15.2. `exec` cũng trả mã của process được exec

```bash
docker compose exec -T worker sh -c 'exit 7'
echo "exit=$?"
```

Trong môi trường bình thường, mã thoát khác 0 của command được truyền ra để CI nhận biết. Nhưng container worker **vẫn có thể chạy**:

```bash
docker compose ps
```

`exec` process thất bại không đồng nghĩa PID 1 (`sleep 3600`) đã dừng.

### 15.3. Pipe dữ liệu vào một process hiện có

```bash
printf 'row-1\nrow-2\n' | \
  docker compose exec -T worker sh -c 'cat > /data/rows.txt'
```

Rồi:

```bash
docker compose exec -T worker cat /data/rows.txt
```

Dữ liệu vào **named volume** ở `/data`. Không áp dụng nguyên ví dụ với database production vì `cat > ...` là thao tác ghi trực tiếp không có transaction/schema validation.

### 15.4. Pipe qua one-off không cần service đang chạy

```bash
printf 'a,b,c\n' | \
  docker compose run --rm -T worker cat
```

Kỳ vọng in lại:

```text
a,b,c
```

Đây là ví dụ phù hợp cho CI: one-off được tạo, đọc stdin, in stdout rồi được xóa. Không cần interactive TTY và không cần container worker chính đang chạy.

### 15.5. Dọn

```bash
docker compose down
```

Khi CI cần lưu báo cáo, **đừng** chỉ ghi file trong writable layer của one-off `--rm`, vì nó sẽ mất sau khi xóa. Nên ghi vào một volume/bind mount/artifact store có chính sách quyền và retention phù hợp.

## 16. Chạy database migration: nên chọn `run` hay `exec`?

Migration là ví dụ điển hình đòi hỏi cân nhắc nhiều hơn chọn lệnh ngắn nhất.

### Mô hình minh họa

```yaml
services:
  api:
    image: registry.example.com/team/api:1.4.0
    depends_on:
      db:
        condition: service_healthy
    environment:
      DATABASE_HOST: db
    networks:
      - backend

  db:
    image: postgres:17-alpine
    networks:
      - backend

networks:
  backend: {}
```

**Đây chỉ là ví dụ cấu trúc**: image API/registry không được đảm bảo tồn tại, DB chưa có credentials, volume, healthcheck và backup policy, nên **không phải Compose có thể chạy nguyên trạng**. Trong production, database phải được cấu hình và bảo vệ đầy đủ.

### Chạy migration như one-off job

```bash
docker compose run --rm \
  --no-deps \
  api /app/bin/migrate --apply
```

Ví dụ chỉ phù hợp nếu image có `/app/bin/migrate`, database đã chạy/sẵn sàng và lệnh migration được ứng dụng hỗ trợ. `--no-deps` ngăn việc Compose vô tình start thêm các dependency theo lệnh này; nó không chặn kết nối tới DB đang chạy.

**Ưu điểm của one-off:**

- Dễ tách vòng đời migration khỏi web process.
- Có thể lưu exit code để CI/rollout quyết định tiếp tục hay dừng.
- Không cần `api` service chính đang chạy.
- Tránh chạy tool trực tiếp trong writable layer của một instance đang nhận traffic.
- Có thể dùng image artifact đã được kiểm duyệt để thực thi công cụ migration.

**Giới hạn:**

- Vẫn chia sẻ database, network và credentials nên có thể gây gián đoạn.
- Nếu service config đã thay mà chưa được kiểm thử, one-off có thể chạy image khác instance cũ.
- `--rm` xóa container sau khi chạy, cần thu stdout/stderr, kết quả và logs theo hệ CI.
- Migration không idempotent hoặc thiếu schema compatibility có thể gây downtime dù command thoát 0.

### Dùng `exec` khi nào?

```bash
docker compose exec api /app/bin/migrate --status
```

Thường phù hợp hơn nếu cần **đọc trạng thái** bằng đúng runtime image/env/container hiện đang phục vụ. Việc **apply migration** trong container đang nhận request có thể tạo cạnh tranh sử dụng database hoặc gây phiên bản schema không tương thích. Trong nhiều hệ thống, nên dùng **migration job riêng và có quy trình kiểm soát**.

### Checklist trước một migration có ghi dữ liệu

1. Đảm bảo đúng Docker context, project, image digest và môi trường.
2. Xác minh DB endpoint và credentials thuộc **đúng môi trường**.
3. Có backup nhất quán và phương án phục hồi/rollback được thử.
4. Xem xét schema backward/forward compatibility với phiên bản API cũ và mới.
5. Có leader election/advisory lock/serialization để migration không chạy đồng thời.
6. Có timeout, logging, audit, exit code và cảnh báo thất bại.
7. Không công bố ports hoặc cấp đặc quyền không cần thiết cho job.
8. Xác minh dữ liệu/trạng thái schema sau migration **trước khi** nâng toàn bộ ứng dụng.
9. Biết cách xử lý migration dở dang, retries và các bước không thể rollback.
10. Không coi `run --rm` là cơ chế transaction hoặc backup.

## 17. Khác biệt về image và Compose config khi cập nhật triển khai

Giả sử developer đã sửa `Dockerfile` hoặc `compose.yaml`, nhưng service container cũ vẫn đang chạy.

```bash
docker compose exec api /app/bin/version
```

Lệnh trên chạy binary **trong container cũ** (nếu tồn tại). Nó không tạo image mới hoặc tự áp dụng cấu hình runtime vừa sửa.

Trong khi đó:

```bash
docker compose run --rm api /app/bin/version
```

tạo container mới theo service config được Compose xử lý ở lần gọi hiện tại; image sử dụng còn phụ thuộc **artifact đã có, pull/build policy và tùy chọn lệnh**. Không giả định một lần `run` sẽ tự build code mới.

### Nếu thật sự cần build trước

```bash
docker compose build api
docker compose run --rm api /app/bin/version
```

Cách này có thể dùng trong development khi Compose service có `build` và build thành công. `docker compose build` chỉ tạo artifact, **không tự recreate** service container đang chạy.

### Nếu cần cập nhật service chính

```bash
docker compose up -d --build api
```

Hoặc deploy image đã kiểm duyệt từ registry qua `image:`/digest và `up -d` theo chính sách release.

**Không dùng `exec` để “chứng minh source mới đã được deploy”** nếu container chưa được recreate. Ngược lại, **không dùng `run` để suy ra instance production hiện tại có cùng code** với one-off vừa chạy. Cần đối chiếu container IDs, image IDs/digests và config runtime.

## 18. Cách quan sát đúng container/process và logs

### Đối với service đã chạy

```bash
docker compose ps
docker compose logs --tail=100 api
docker compose exec -T api sh -c 'pwd; id'
```

Lệnh `exec` dùng shell của chính service container, nếu image có shell. Logs của PID 1 và logs/đầu ra của process exec có thể được quan sát theo các đường khác nhau. **Không giả định stdout của mọi process exec luôn được thu đầy đủ vào `docker compose logs api`**; với command tương tác, output thường được trả trực tiếp tới terminal.

### Đối với one-off

Khi dùng:

```bash
docker compose run --rm api COMMAND
```

output được trả cho terminal/CI, nhưng container đã bị xóa sau khi command kết thúc. Nếu cần điều tra:

```bash
docker compose run \
  --name compose-job-debug \
  api COMMAND
```

Sau đó:

```bash
docker container inspect compose-job-debug
docker logs compose-job-debug
docker rm compose-job-debug
```

Tên `compose-job-debug` chỉ là ví dụ; phải tránh trùng tên. Với tác vụ còn đang chạy, **không xóa trước khi thu đủ bằng chứng**. `docker compose ps -a` có thể hiển thị một số one-off containers theo phiên bản và phạm vi project; nếu cần danh sách chính xác, dùng inspect/filters trên Engine phù hợp.

### Events và container identity

Có thể dùng:

```bash
docker compose ps -q api
```

để lấy ID container service, rồi so sánh với ID một one-off được tạo bằng `run`. Hai ID khác nhau là bằng chứng về **hai container riêng**; cùng service name trong Compose config không khiến chúng chia sẻ writable layer.

## 19. Security: `exec` và `run` đều có quyền tác động thật

Một one-off command đôi khi bị coi là “chỉ chạy tạm, không sao”. Nhưng Compose vẫn có thể cấp cho one-off những **mounts, networks và environment secrets** như service được định nghĩa. `exec` lại thực thi ngay trong instance đang chạy, có thể đọc secrets runtime hoặc sửa trạng thái ứng dụng.

### Các rủi ro cần đánh giá

| Rủi ro | Với `run` | Với `exec` |
| --- | --- | --- |
| Lộ secrets từ env/mount | One-off có thể kế thừa service config | Process mới có thể thấy secret trong container hiện tại |
| Ghi nhầm database/volume | Có nếu share endpoint/volume | Có, đang thao tác trực tiếp từ instance |
| Ghi vào writable layer | Chỉ ở one-off, có thể mất sau `--rm` | Ghi vào lớp ghi của service instance |
| Mở cổng host | Không mặc định, nhưng có thể bằng `--service-ports`/`-p` | Không tự tạo host port mới |
| Tạo artifact khó truy vết | One-off có thể bị xóa nhanh | Thao tác làm thay đổi runtime không tương ứng image |
| Quyền người vận hành | Có thể tận dụng Docker daemon access | Có thể tận dụng Docker daemon access |
| Tranh chấp tài nguyên | One-off tiêu thụ CPU/RAM riêng, share host | Process exec tiêu thụ tài nguyên cùng cgroup/container |

### Không mount Docker socket chỉ để chạy job

Đường dẫn như:

```text
/var/run/docker.sock
```

là một tài nguyên đặc quyền cao trong nhiều môi trường. Một container có quyền truy cập Docker API có thể quản lý containers, networks, mounts và host resources. **Không thêm Docker socket mount vào service/one-off để giải quyết tiện ích command**, trừ khi có kiến trúc và kiểm soát quyền được phê duyệt.

### Quyền tối thiểu và việc thực thi script

- Không chạy shell từ source không được kiểm duyệt trong container có production credentials.
- Không truyền mật khẩu trực tiếp trong command line nếu có thể tránh; process arguments/logs có thể lộ dữ liệu.
- Không mặc định dùng `-u 0`, `--privileged` hoặc root user để khắc phục lỗi quyền.
- Giới hạn network membership và volumes của service chuyên chạy job.
- Dùng image digest được xác minh trong pipeline migration/release quan trọng.
- Thu logs, exit codes và audit trail, nhưng không ghi secret/PII vào stdout/stderr.
- Với một job có quyền ghi DB, dùng tài khoản DB tối thiểu đủ quyền và thu hồi khi không cần.
- Đừng dùng `docker compose run --service-ports` trên host công khai để tạo tạm admin API/debug UI.

## 20. Vì sao một service riêng cho jobs có thể an toàn hơn dùng chung `api`?

Thay vì chạy mọi command quản trị từ `api` service có nhiều mounts/credentials, có thể tách một service dành riêng cho jobs.

Ví dụ cấu trúc:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.4.0
    networks:
      - backend

  migrate:
    image: registry.example.com/team/api:1.4.0
    entrypoint: ["/app/bin/migrate"]
    profiles:
      - ops
    networks:
      - backend

networks:
  backend: {}
```

Đây là **mẫu khái niệm**: image và binary chưa được xác minh, DB chưa khai báo, chưa có credentials/secrets, storage và migration policy. Với Compose profile, một service được nhắm trực tiếp có thể được chạy theo semantics profile mà không bật toàn bộ services khác của profile.

Chạy job có chủ đích:

```bash
docker compose run --rm migrate --status
```

Vì `entrypoint` đã là `/app/bin/migrate`, `--status` là đối số cho entrypoint. Không thể sao chép nguyên nếu tool migration không có option đó.

### Lợi ích của service job chuyên biệt

- Dễ cấp **ít secrets/mounts** hơn service API.
- Có thể không khai báo host `ports`.
- Có thể dùng resource limits và timeout chính sách phù hợp.
- Có thể pin image digest tương ứng release.
- Dễ áp dụng log/audit/approval riêng.
- Có thể đưa `migrate` vào `profiles: [ops]` để không tự start cùng `up` mặc định.

**Nhưng:** profile không phải security boundary; Docker operator có quyền vẫn có thể chạy service này. Cần authz/CI approval/RBAC ngoài Compose theo kiến trúc của tổ chức.

## 21. Tác động tới tài nguyên, availability và giới hạn thời gian

Với `exec`, process bổ sung chạy **trong container service hiện tại**, thường chia sẻ resource constraints/cgroup với PID 1:

```text
Service api:
  CPU/memory limit của container
  ├── PID 1: HTTP server
  └── Process exec: migration/debug
```

Nếu process exec dùng nhiều RAM, cả container có thể đối mặt memory pressure hoặc OOM. Một `docker compose exec` chạy profile CPU nặng cũng có thể làm HTTP latency tăng.

Với `run`, one-off được tạo như một container riêng, nhưng vẫn tiêu thụ tài nguyên **cùng Docker host/VM**, cạnh tranh CPU, RAM, I/O, network và database. Nó không tự tách khỏi mọi resource limits của service config hoặc host capacity.

### Chọn cách thực hiện có kiểm soát

| Nhu cầu | Cách tiếp cận nên cân nhắc |
| --- | --- |
| Xem config/log một instance đang hoạt động | `exec` với lệnh read-only, quyền hạn chế |
| Chạy test/lint có thời gian hữu hạn | `run --rm -T` trong project thử nghiệm |
| Migration độc lập có kiểm soát | One-off job riêng, approval, lock/backup |
| Chẩn đoán process dùng RAM cao | Đọc metrics trước; hạn chế `exec` process nặng |
| Batch job kéo dài nhiều giờ | Service/job lifecycle và log/monitoring riêng; không coi là command shell tạm |
| Cần kết quả làm artifact CI | One-off + mount/artifact export phù hợp; không ghi chỉ vào writable layer |
| Cần kết thúc theo deadline | Timeout ở tool/orchestrator bao quanh lệnh, graceful stop, retry policy |
| High availability | Hệ điều phối/replicas, readiness, backpressure; không chỉ `run` hay `exec` |

Cả `run` và `exec` **không tự định nghĩa timeout nghiệp vụ**, idempotency hoặc rollback. Nếu một job có thể chạy vô hạn, phải có cơ chế deadline/timeout được kiểm thử và chính sách xử lý sau khi timeout.

## 22. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `exec` báo service không chạy | Chưa `up`, process chính đã thoát hoặc sai project | `docker compose ps -a`, logs, xác định project/context |
| `run` thành công khi `exec` không chạy được | `run` tự tạo one-off; `exec` cần instance đang chạy | Chọn lệnh theo lifecycle |
| `run` tạo file nhưng `exec` không thấy | File nằm trong writable layer one-off | Đọc mounts; dùng named volume nếu cần chia sẻ |
| `exec` tạo file trong `/tmp`, `run` không thấy | Hai writable layers khác nhau | Cùng container bằng `exec` hoặc dùng shared mount hợp lệ |
| `run --rm` kết thúc mất output file | File chỉ lưu trong writable layer bị xóa | Dùng named volume/bind mount hoặc artifact store |
| Lệnh migration chạy lần hai gây lỗi duplicate | Job không idempotent/thiếu lock | Dùng migration lock, trạng thái schema và backup |
| `run` làm DB tự khởi động | Service có dependency được Compose quản lý | Dùng `--no-deps` khi phù hợp, kiểm tra policy |
| `--no-deps` nhưng job vẫn truy cập DB | Cờ không chặn network/credential | Áp dụng network policy/authz |
| `run web` không truy cập được qua host port | `run` không publish `ports` mặc định | Chỉ dùng `-p`/`--service-ports` khi thật cần |
| `run --service-ports` báo port already allocated | Service chính đã dùng host port | Không mở hai listeners trên cùng host IP:port |
| `exec` xong nhưng service vẫn chạy | Process exec riêng, không thay PID 1 | Hành vi bình thường |
| `exec` không áp dụng env mới trong Compose | Container cũ chưa recreate | `up -d` sau config update, không trông chờ `exec -e` đổi PID 1 |
| `run` dùng image khác service chính | Có image/build/config thay đổi chưa rollout | So image ID/digest, Compose model và container ID |
| Lệnh `sh`/`bash` không tồn tại | Runtime image tối giản/distroless | Dùng binary đúng, debug image được phép |
| CI báo TTY error | Compose cố tạo pseudo-TTY trong môi trường không có TTY | Dùng `-T` |
| Pipe dữ liệu bị echo/thay newline | TTY và shell quoting | Dùng `-T`, test checksum và data format |
| `docker compose exec -e` không đổi biến của API | Env override chỉ áp dụng cho process exec | Recreate container để đổi runtime env |
| `exec` trả code 7 nhưng container vẫn healthy | Exit code thuộc process được exec | Xem PID 1, health status riêng |
| Không thấy logs one-off đã chạy `--rm` | Container đã bị xóa | Thu stdout/stderr CI, bỏ `--rm` nếu cần forensic |
| Job gây OOM/CPU contention trong service | Process exec dùng chung cgroup/resources | Tách one-off, sizing và tải có kiểm soát |
| One-off làm DB lock dù dùng container riêng | Cùng database/shared volume | Scheduling, transaction, lock và concurrency policy |
| Lệnh áp dụng nhầm môi trường | Sai Docker context, `-p`, `-f`, env interpolation | Xác minh context/project/config và IDs |
| `docker compose exec --index 2` không tìm thấy | Service chỉ có một replica hoặc replica 2 không chạy | `docker compose ps`, scale và index |
| `--entrypoint sh` không chạy | Image thiếu shell/path sai | Kiểm tra image entrypoint và công cụ có sẵn |
| Command qua `run` kích hoạt startup scripts | Image ENTRYPOINT vẫn thực thi | Dùng job image/service riêng hoặc override được kiểm soát |
| Container one-off còn `Exited` làm đầy host | Không dùng `--rm`, thiếu cleanup policy | Chỉ dọn one-offs xác định được, không prune toàn host |
| Publish one-off ra Internet ngoài ý muốn | `-p` bind rộng hoặc `--service-ports` | Giới hạn host IP/firewall, kiểm tra exposure |
| `docker compose run` thất bại do image chưa có | Registry auth, network hoặc build chưa thực hiện | Pull/build có chủ đích và kiểm tra digest |
| `docker compose exec` trong service đang recreate thất bại | Container cũ bị thay và chưa ready | Retry có giới hạn, health/readiness, chọn đúng ID |

### Quy trình chẩn đoán theo thứ tự

1. **Xác định mục tiêu:** một tác vụ độc lập hay thao tác trong instance hiện tại?
2. **Xác nhận Engine và project:** `docker context show`, `docker compose -f ... config`, project name, profile.
3. **Đọc trạng thái:** `docker compose ps -a`, service đang chạy chưa, số replicas, health.
4. **Xác định image:** artifact của service đang chạy có giống one-off vừa tạo không?
5. **Xem dữ liệu:** `/data` là named volume, bind mount hay writable layer? `docker inspect .Mounts`.
6. **Xem mạng/ports:** one-off có published ports không, DNS aliases có đúng scope không?
7. **Xem môi trường/chạy lệnh:** ENTRYPOINT, command, `-e`, `-u`, `-w`, TTY/STDIN.
8. **Thu exit code/logs và resource metrics:** tránh xóa one-off trước khi cần phân tích.
9. **Khắc phục có mục tiêu:** chỉ recreate service, chỉnh flags hoặc tách job khi bằng chứng cho thấy cần.

Không chạy `docker compose down -v`, `docker system prune -a`, `--privileged` hoặc mount Docker socket để sửa một lỗi đơn giản về `run`/`exec`. Những thao tác ấy có thể xóa dữ liệu hoặc giảm bảo mật.

## 23. Bảng quyết định chọn lệnh trong vận hành

| Tình huống | Lựa chọn thường hợp lý | Vì sao |
| --- | --- | --- |
| In biến môi trường thực của API đang chạy | `docker compose exec -T api env` | Đọc đúng instance hiện có |
| Kiểm tra file được runtime tạo trong `/tmp` | `docker compose exec api ...` | Dùng cùng writable layer hiện tại |
| Chạy test từ image của service, không cần service đang chạy | `docker compose run --rm -T api TEST_COMMAND` | One-off có lifecycle độc lập |
| Chạy migration đã chuẩn bị/kiểm soát | `docker compose run --rm migrate ...` | Tách khỏi web process |
| Ghi file dùng chung vào named volume | Cả `run` và `exec` đều có thể | Phải quản lý concurrency và quyền |
| Chạy lệnh trong replica thứ hai | `docker compose exec --index 2 SERVICE ...` | Chọn đúng service instance |
| Chạy công cụ quản trị cần stdin từ CI | `docker compose run --rm -T ...` hoặc `exec -T` | Tránh TTY trong pipeline |
| Cập nhật image sau khi sửa Dockerfile | `docker compose up -d --build SERVICE` | `run`/`exec` không tự rollout source |
| Đổi environment/runtime flags của service | `docker compose up -d SERVICE` với recreate phù hợp | `exec -e` chỉ đổi env của process mới |
| Kiểm tra published port của service | `docker compose port SERVICE PORT` | `run` không dùng mapping mặc định |
| Debug lỗi startup khi service đã dừng | Logs/inspect trước, cân nhắc `run` công cụ riêng | `exec` không chạy trong container exited |
| Tạo HTTP debug instance tạm | `run -p HOST_IP:HOST_PORT:PORT` có kiểm soát | Cần đánh giá bề mặt host port |
| Tác vụ cần cleanup sau thất bại | `run --rm` kèm lưu log/artifact ngoài container | Dọn container không đồng nghĩa rollback dữ liệu |
| Tác vụ có thể sửa dữ liệu production | Quy trình phê duyệt/backup + lệnh phù hợp | Không lệnh Compose nào tự bảo đảm an toàn |

**Cách ghi runbook tốt:** thay vì ghi “chạy `docker compose run api ...`”, cần ghi đầy đủ **Docker context, project, file set, service, image digest, command, input/output, backup/rollback và điều kiện thành công**.

## 24. Checklist trước khi chạy một command thủ công

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Đây là one-off job hay in-place diagnostic? | Chọn `run` hoặc `exec` theo mục tiêu |
| Đúng Docker Engine/host chưa? | `docker context show`, server info |
| Đúng Compose project và file set chưa? | `-p`, `-f`, `docker compose config --services` |
| Service có đang chạy? | `docker compose ps`, cần thiết nếu dùng `exec` |
| Image/container version chính xác? | Image ID/digest và trạng thái rollout |
| Command có chạy qua ENTRYPOINT? | Review image `ENTRYPOINT`/Compose `entrypoint` |
| Dữ liệu cần giữ nằm đâu? | Named volume, bind mount, external storage, writable layer |
| Shared storage có concurrent writers? | Locks, transactions, idempotency, safe migration |
| Có cần khởi động dependency? | Hiểu `--no-deps`, readiness và healthcheck |
| Có thật sự cần publish port? | Tránh `--service-ports`, giới hạn host IP khi cần |
| CI có dùng TTY đúng không? | `-T` khi noninteractive/pipe |
| Env/user/workdir có phù hợp? | `-e`, `-u`, `-w`; không ghi secrets ra args/log |
| Có deadline và resource budget? | CPU/memory, timeout, backoff và scheduling |
| Có backup trước thay đổi dữ liệu? | Snapshot/transaction-safe backup, restore test |
| Có lưu logs/artifacts/exit code? | Chưa dọn container trước khi thu bằng chứng |
| Có cần approval/audit? | Người chạy, ticket, môi trường và quyền truy cập |
| Kết quả command có được xác minh? | Functional test hoặc kiểm tra dữ liệu hậu tác vụ |
| Có kế hoạch cleanup không? | `--rm` hoặc dọn đúng container job; không xóa volumes |
| Có tránh side effects ngoài ý muốn? | Phân quyền DB, network, filesystem, secret scope |
| Có cần khôi phục sau lỗi? | Recovery/rollback strategy được chuẩn bị |

## 25. Câu hỏi tự kiểm tra

1. Khác biệt cốt lõi giữa `docker compose run` và `docker compose exec` là gì?
2. Vì sao `docker compose run api python migrate.py` không yêu cầu instance API chính đã chạy?
3. Vì sao `docker compose exec api sh` không hoạt động khi service chưa có container đang chạy?
4. Command được truyền vào `run` có thay `ENTRYPOINT` của image không?
5. Nếu một service có `command: ["sleep", "3600"]`, `run SERVICE sh -c 'echo hi'` thực thi command nào?
6. `exec` tạo thêm process hay restart lại PID 1?
7. Vì sao file `/tmp/worker-only.txt` do `exec` tạo không xuất hiện trong một one-off `run` mới?
8. Tại sao file trong named volume có thể được cả `run` và `exec` nhìn thấy?
9. `run --rm` có xóa named volumes hoặc rollback transaction không?
10. Tại sao không nên mặc định chạy hai database servers cùng ghi một shared volume?
11. Vì sao `run` không publish `ports:` của service theo mặc định?
12. Khi nào dùng `--service-ports`, và rủi ro khi service chính đang giữ host port là gì?
13. One-off container có tự dùng mọi service network alias giống instance chính không?
14. `--use-aliases` có thể làm client gọi nhầm container nào trong những tình huống nào?
15. Cờ `--no-deps` ngăn điều gì, và **không** ngăn điều gì?
16. Vì sao việc `run` tạo container mới không mặc nhiên đồng nghĩa chạy image mới nhất?
17. Sau khi sửa Dockerfile, vì sao `exec` trong container cũ vẫn dùng binary cũ?
18. `docker compose build api` có tự thay container API đang chạy không?
19. Cờ `-T` quan trọng thế nào với CI và dữ liệu truyền qua stdin?
20. `docker compose exec -e DEBUG=1` có đổi environment của PID 1 không?
21. Lệnh `-u` ảnh hưởng quyền của process được chạy, còn quyền volume chịu những ràng buộc nào?
22. `docker compose exec --index 2` dùng khi nào?
23. Exit code 7 của process exec có đồng nghĩa container service đã dừng không?
24. Vì sao one-off `run --rm` không phù hợp khi cần đọc lại metadata container sau thất bại?
25. Khi migration gặp lỗi, những bằng chứng nào phải được thu trước khi retry?
26. Vì sao dùng một `migrate` service riêng có thể giảm rủi ro so với chạy job từ `api`?
27. Tại sao `profiles` không phải cơ chế phân quyền bảo mật?
28. Nếu một command chạy được trong service đang hoạt động nhưng one-off không tìm thấy file, cần kiểm tra yếu tố nào?
29. Vì sao `exec` vào production có thể gây OOM hoặc làm tăng latency cho request đang phục vụ?
30. Khi một `run` one-off khởi động dependency ngoài ý muốn, cần dùng flag nào để tránh hành vi đó?
31. Một lệnh `run` được đặt trong CI nên ghi lại những thông tin nào ngoài exit code?
32. Vì sao `docker compose port` hoặc `docker inspect` giúp phân biệt published port của service với container one-off?
33. Nếu file cấu hình Compose thay đổi nhưng container chưa recreate, `run` và `exec` có thể nhìn thấy hai môi trường như thế nào?
34. Trước khi chạy lệnh thao tác dữ liệu production, có những bước backup, approval và kiểm thử nào không thể bỏ qua?

**Ghi nhớ:** **`docker compose run` tạo một container one-off mới**, phù hợp với lint, test, migration và tác vụ độc lập có kiểm soát. **`docker compose exec` chạy thêm một process trong container service đang chạy**, phù hợp để xem trạng thái, kiểm tra file, thực thi chẩn đoán trên đúng instance. One-off **không chia sẻ writable layer** với service container nhưng **có thể chia sẻ named volume, network, credentials và database**, nên vẫn có thể gây tác động thật. `run` không publish `ports:` mặc định; `--rm` chỉ dọn container job; `--no-deps` chỉ điều chỉnh việc khởi động dependencies; `-T` phù hợp CI noninteractive. Trước mọi thao tác, phải xác định đúng **context, project, service, image, mounts, quyền và kế hoạch thu kết quả/khôi phục**.
