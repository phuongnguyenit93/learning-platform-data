# Hiểu khi nào `docker compose up` tái tạo container do cấu hình hoặc image thay đổi

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Mô tả cách `docker compose up` quyết định **tạo mới**, **khởi động lại container đã dừng**, **giữ nguyên container đang chạy** hoặc **dừng và tái tạo container**.
- Phân biệt thay đổi **cấu hình service** với thay đổi **image** và thay đổi **nội dung tệp được mount**.
- Giải thích vai trò của `--build`, `--pull`, `--no-recreate`, `--force-recreate`, `--no-deps` và `--renew-anon-volumes` khi điều khiển vòng đời.
- Phân biệt `up`, `start`, `restart`, `stop` và `down`; hiểu rủi ro nếu dùng `restart` sau khi sửa biến môi trường.
- Xác minh bằng container ID, biến môi trường, image và named volume rằng việc tái tạo container diễn ra đúng dự kiến, đồng thời dữ liệu bền vững vẫn còn.

Bài thuộc chương **Vòng đời và lệnh CLI** trong module **DEVOPS_DOCKER_COMPOSE**. Module hướng đến việc khai báo và vận hành ứng dụng nhiều container qua service, network, volume, biến môi trường và healthcheck; xây dựng stack phát triển/kiểm thử có thể tái tạo; quản lý phụ thuộc, secrets, dữ liệu bền vững và các sự cố khi chạy. Hiểu đúng hành vi `up` là nền tảng để cập nhật các service mà không vô tình mất dữ liệu hoặc vận hành một cấu hình cũ.

## 1. `up` không chỉ là “bật container”

Lệnh:

```bash
docker compose up -d
```

yêu cầu Compose **đưa project về trạng thái mong muốn** theo mô hình cấu hình hiện tại. Compose xem xét container đã tồn tại của từng service, cấu hình service được xử lý và image tương ứng để quyết định hành động.

| Trạng thái trước lệnh | Có thay đổi cấu hình/image được Compose nhận diện? | Hành vi của `up -d` |
| --- | --- | --- |
| Chưa có container cho service | Không áp dụng | **Tạo** container mới rồi khởi động. |
| Container đang chạy | Không | Thường **giữ container cũ đang chạy**; không tạo lại chỉ vì gọi `up` lần nữa. |
| Container tồn tại nhưng đã dừng | Không | **Khởi động container đang có**, không cần tái tạo. |
| Container đang chạy hoặc đã dừng | **Có** | **Dừng và tái tạo** container để áp dụng cấu hình/image mới, rồi khởi động. |
| Container đã bị `down`/`rm` xóa | Không áp dụng | **Tạo mới** ở lần `up` tiếp theo vì container cũ không còn. |

Quy tắc trong tài liệu Docker: nếu cấu hình hoặc image của một service thay đổi sau khi container được tạo, `docker compose up` sẽ nhận thay đổi đó bằng cách dừng và tạo lại container, đồng thời **bảo toàn các volume đã mount**. Hai cờ điều khiển là `--no-recreate` (không tái tạo container đang tồn tại) và `--force-recreate` (ép tái tạo ngay cả khi cấu hình/image không đổi).

**Tái tạo (recreate) khác khởi động lại (restart).** Khi tái tạo, container cũ được thay bằng container mới với **container ID mới**; khi restart một container đã tồn tại, container ID giữ nguyên. Container mới vẫn thuộc cùng service và cùng project Compose nếu các định danh project không đổi.

### 1.1. Chế độ chạy foreground và background

`docker compose up` mặc định có thể gắn terminal vào luồng log. Khi bạn ngắt lệnh foreground bằng Ctrl+C, Compose dừng các container thuộc phiên `up` đó. Thêm `-d` / `--detach` để chạy nền và trả quyền điều khiển về terminal:

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=50
```

Trong bài thực hành, dùng `-d` để dễ quan sát container ID trước/sau mỗi lần cập nhật.

## 2. Compose đánh giá sự thay đổi nào?

Có hai nhóm nguyên nhân chính:

1. **Mô hình cấu hình service thay đổi** so với thời điểm container được tạo.
2. **Image của service thay đổi** so với image dùng để tạo container cũ.

Compose xét **mô hình cấu hình đã giải quyết** sau khi đọc các file, áp dụng override, nội suy biến và các tùy chọn liên quan. Nó không đơn thuần nhìn vào thời điểm chỉnh sửa file YAML.

### 2.1. Ví dụ thay đổi cấu hình có thể dẫn tới tái tạo

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      LOG_LEVEL: info
    ports:
      - "8080:8080"
```

Nếu sau đó bạn sửa thành:

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      LOG_LEVEL: debug
    ports:
      - "8081:8080"
```

thì biến môi trường `LOG_LEVEL` và ánh xạ cổng đã thay đổi trong cấu hình service. Chạy `docker compose up -d` bình thường sẽ cập nhật bằng cách **tạo lại container `api`**, nếu nó đã tồn tại và phiên Compose hiện tại nhận diện khác biệt.

Các thay đổi cấu hình service thường ảnh hưởng vòng đời:

- `environment` sau khi nội suy, `command`, `entrypoint`, `user` hoặc `working_dir`.
- `ports`, `networks`, `volumes` và điểm mount, nếu thay đổi cách container được tạo.
- `healthcheck`, `restart`, giới hạn tài nguyên hoặc cấu hình runtime khác.
- `image`/`build` và kết quả chọn image của service.
- Thay đổi file override hoặc giá trị nội suy làm **cấu hình service sau ghép** khác đi.

Ví dụ `example/api:1.0` chỉ để giải thích cấu trúc; không phải image có sẵn để chạy. Bài thực hành ở phần 8 dùng image chính thức.

### 2.2. Những thay đổi thường **không** tự khiến `up` tạo lại container

| Bạn vừa thay đổi điều gì? | Có làm thay đổi cấu hình/image mà `up` đang so sánh không? | Cần làm gì nếu ứng dụng phải nhận thay đổi? |
| --- | --- | --- |
| Thêm comment hoặc thay khoảng trắng trong YAML, nhưng mô hình sau parse không khác | Thường **không** | Không cần tái tạo chỉ vì định dạng file khác. |
| Sửa mã nguồn trong thư mục **bind mount**, giữ nguyên khai báo mount | Không nhất thiết | Kiểm tra cơ chế reload/watch của ứng dụng; có thể cần restart tiến trình hoặc rebuild. |
| Sửa nội dung file cấu hình trên host đã bind mount, không đổi đường dẫn mount | Không nhất thiết | Kiểm tra file trong container và cơ chế reload của ứng dụng; đừng mặc định Compose theo dõi nội dung file. |
| Tag image trên **registry từ xa** được đẩy bản mới, còn local image chưa đổi | Không thể chỉ dựa vào việc tag từ xa thay đổi | Pull image phù hợp rồi gọi `up` để áp dụng bản local mới. |
| Image build context thay đổi nội dung mã nguồn nhưng bạn không build lại image | Không bảo đảm | Dùng `up --build` hoặc `build` rồi `up` theo quy trình. |
| Container đang `unhealthy` nhưng cấu hình/image không đổi | Healthcheck không đồng nghĩa thay đổi cấu hình/image | Điều tra log, healthcheck và restart policy; `up` không phải cơ chế tự chữa mọi lỗi. |

**Phân biệt “tệp được sửa” với “mô hình container thay đổi”:** thay một giá trị trong `.env` có thể làm `environment` hoặc `image` được nội suy ra giá trị mới, dẫn tới tái tạo; nhưng thay một biến trong `.env` **không được tham chiếu** ở cấu hình service thì không tự động đổi container.

Nếu sử dụng `env_file`, hành vi phụ thuộc mô hình Compose sau xử lý. Muốn kết luận, chạy `docker compose config`/`config --quiet` và kiểm tra cấu hình cụ thể; đừng chỉ dựa vào việc file biến có mốc sửa mới hơn.

## 3. Khi image thay đổi, `up` làm gì?

Image là nguồn filesystem và metadata để **tạo** container. Khi container đã được tạo, việc thay local image không tự cập nhật filesystem của container đó. Compose cần tạo một container mới từ image mới.

### 3.1. Trường hợp 1 — Đổi trực tiếp tag trong YAML

Ban đầu:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sleep", "100000"]
```

Sau đó sửa:

```yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "100000"]
```

Compose thấy mô hình service dùng một tag khác. Khi image `alpine:3.21` có sẵn hoặc được tải phù hợp, `docker compose up -d` tạo lại container để chạy từ image được chọn.

### 3.2. Trường hợp 2 — Giữ nguyên tag, nhưng registry đã cập nhật nội dung tag

Giả sử cấu hình giữ:

```yaml
services:
  worker:
    image: registry.example.com/team/worker:stable
```

Nhóm vừa đẩy image mới lên registry dưới cùng tag `stable`. Chỉ vì registry cập nhật **không có nghĩa container đang chạy tự thay đổi**. Nếu Compose vẫn dùng image local cũ, lệnh `up` có thể không phát hiện image mới.

Quy trình chủ động cập nhật:

```bash
docker compose pull worker
docker compose up -d worker
```

Hoặc để Compose pull trước khi chạy:

```bash
docker compose up -d --pull always worker
```

Nếu pull thu được image khác bản đã dùng tạo container, `up` thông thường sẽ tạo lại container tương ứng. Nếu digest/image ID thực tế không đổi, không có lý do tái tạo **chỉ vì** đã chạy `pull`.

**Lưu ý:** tag là nhãn có thể được gắn lại; với phát hành cần tái tạo và truy vết chặt chẽ, ưu tiên tag bất biến hoặc pin image theo digest đã được kiểm chứng. Không dùng `--force-recreate` để thay cho bước pull nếu mục tiêu là nhận image mới từ registry.

### 3.3. Trường hợp 3 — Image được build từ source code

Ví dụ:

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: local/api:dev
```

Sửa mã nguồn, Dockerfile hoặc dependency có thể làm **image build mới** khác image cũ; nhưng thay source **không bảo đảm** `up -d` không kèm build tự phát hiện mọi thay đổi nội dung build context.

Để chủ động build trước khi cập nhật:

```bash
docker compose up -d --build api
```

Hoặc tách hai bước để dễ quan sát:

```bash
docker compose build api
docker compose up -d api
```

`--build` yêu cầu build image trước khi start; cache có thể giúp dùng lại layer khi không có thay đổi. Nếu image kết quả không đổi, việc chỉ chạy `--build` không bảo đảm một container mới sẽ được tạo; muốn tái tạo dù cấu hình/image y nguyên thì dùng `--force-recreate` khi có lý do.

**Hệ quả DevOps:** trong CI, ghi lại image tag hoặc digest đã phát hành, chạy build/pull chủ động, sau đó mới `up`. Tránh vận hành dựa trên giả định rằng một tag có tên quen thuộc luôn chứa bản code mới nhất.

## 4. Phân biệt những lệnh vòng đời gần giống nhau

| Lệnh | Hành vi chính | Container ID | Áp dụng cấu hình/image mới? | Tác động thường gặp đến dữ liệu |
| --- | --- | --- | --- | --- |
| `docker compose up -d` | Tạo/start, hoặc recreate khi phát hiện thay đổi | Giữ hoặc đổi tùy tình trạng | **Có**, khi cập nhật được phát hiện và không bị chặn | Giữ mounted volumes khi recreate. |
| `docker compose start` | Khởi động container service **đã tồn tại** và đang dừng | Giữ nguyên | **Không** tạo lại chỉ vì config mới | Không đổi mount đã tạo của container cũ. |
| `docker compose stop` | Dừng container mà không xóa | Giữ nguyên | Không | Dữ liệu trong volume còn. |
| `docker compose restart` | Restart container của service | Giữ nguyên | **Không** áp dụng các thay đổi cấu hình YAML mới, như biến môi trường | Container dùng lại cấu hình đã tạo. |
| `docker compose down` | Dừng và xóa container cùng network do project quản lý | Container bị xóa | Lần `up` sau sẽ tạo container mới | Named volumes **không bị xóa mặc định**; `down -v` có thể xóa chúng. |

**Sai lầm phổ biến:** sửa `environment: APP_MODE: new` trong YAML, rồi chạy:

```bash
docker compose restart api
```

Service có thể restart thành công nhưng vẫn chạy với biến môi trường **cũ**, vì môi trường được gắn vào container khi tạo. Tài liệu Docker nêu rõ `restart` không áp dụng chỉnh sửa cấu hình Compose sau khi container đã được tạo.

Cách phù hợp để áp dụng thay đổi:

```bash
docker compose up -d api
```

Bằng chứng cần quan sát là **container ID đổi** sau khi mô hình service thay đổi, cùng với biến môi trường mới trong container.

## 5. Cờ quan trọng của `docker compose up`

| Tùy chọn | Tác dụng | Khi dùng |
| --- | --- | --- |
| `-d` / `--detach` | Chạy nền, không giữ terminal gắn với log | Chạy stack dev/test và kiểm tra trạng thái sau đó. |
| `--build` | Build image trước khi start container | Code, Dockerfile hoặc dependency của service có `build` vừa thay đổi. |
| `--pull always` | Thử pull image trước khi chạy | Muốn chủ động kiểm tra và nhận bản image từ registry. |
| `--pull missing` | Pull khi image chưa có theo chính sách được yêu cầu | Muốn tránh pull không cần thiết; không dùng để bảo đảm tag remote được làm mới. |
| `--pull never` | Không pull trước khi chạy | Môi trường offline hoặc đã chuẩn bị image, với điều kiện image cần thiết đã có. |
| `--no-recreate` | Giữ container đang tồn tại ngay cả nếu cấu hình/image mới | Tạm giữ trạng thái runtime cũ để điều tra; không dùng nếu cần áp dụng thay đổi. |
| `--force-recreate` | Ép thay container dù cấu hình/image không đổi | Cần tái tạo có chủ đích, ví dụ kiểm tra vấn đề liên quan trạng thái container. |
| `--no-deps` | Không start các service dependency đi kèm khi gọi cho một service | Điều khiển cập nhật phạm vi hẹp; chỉ khi dependency đã sẵn sàng hoặc không cần. |
| `--always-recreate-deps` | Tái tạo các container phụ thuộc theo quy tắc của Compose | Khi cần cập nhật cả dependency, không kết hợp với `--no-recreate`. |
| `-V` / `--renew-anon-volumes` | Tạo lại anonymous volumes thay vì tái sử dụng từ container trước | Khi cần reset dữ liệu anonymous volume có chủ đích; phân biệt với named volumes. |
| `--wait` | Chờ service ở trạng thái running/healthy theo khả năng healthcheck | Chờ stack sẵn sàng trước khi chạy bài kiểm thử tích hợp. |

Các cờ trên được mô tả trong [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/). Khả năng có thêm cờ mới phụ thuộc phiên bản Compose CLI: hãy kiểm tra `docker compose up --help` trên máy thực tế.

### 5.1. Các cờ dễ bị dùng sai

**`--no-recreate` không phải “bỏ qua nếu có lỗi”.** Nó giữ container đang tồn tại, nên có thể khiến ứng dụng tiếp tục chạy với image, biến môi trường hoặc cổng **cũ**. Cờ này không ngăn Compose tạo container của service **chưa tồn tại**.

**`--force-recreate` không tải image mới.** Nếu image local vẫn cũ, container mới có thể vẫn chạy cùng image cũ. Để cập nhật từ registry cần pull/build đúng cách trước.

**`--force-recreate` và `--no-recreate` không được kết hợp**, vì mục đích đối nghịch.

**`--no-deps` có thể làm stack không sẵn sàng.** Khi cập nhật riêng API, dependency PostgreSQL hoặc Redis có thể vẫn ở trạng thái chưa chạy/không healthy. Chỉ dùng khi hiểu quan hệ `depends_on` và đã xác minh service phụ thuộc.

**`--renew-anon-volumes` không đồng nghĩa xóa named volume**. Với PostgreSQL và các dữ liệu cần bền vững, hãy kiểm tra chính xác loại volume trước khi chọn cờ liên quan dữ liệu.

## 6. Điều gì xảy ra với dữ liệu khi recreate?

**Container và volume có vòng đời khác nhau.** Khi Compose dừng và tái tạo container để cập nhật cấu hình/image, nó cố gắng giữ các volume đang mount. Đây là lý do một service database có thể được thay container mà dữ liệu vẫn còn.

Ví dụ:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

- `db_data` là **named volume** do Docker quản lý; nó gắn vào thư mục dữ liệu của PostgreSQL.
- Nếu thay `healthcheck`, một biến môi trường hoặc image, Compose có thể tạo lại container `db` nhưng vẫn mount cùng `db_data`.
- File secret nằm ngoài vòng đời container và được mount khi container mới tạo; việc thay file nguồn **không tự cập nhật** mật khẩu user trong dữ liệu database đã khởi tạo.
- `docker compose down` mặc định không xóa named volume; `docker compose down -v` có thể xóa dữ liệu. Không dùng `down -v` để “cập nhật cấu hình” trong môi trường có dữ liệu quan trọng.

**Lưu ý về nâng phiên bản database:** volume còn dữ liệu **không bảo đảm** image database phiên bản mới đọc được định dạng dữ liệu cũ. Nâng major version PostgreSQL đòi hỏi kiểm tra tương thích, backup và quy trình migration riêng. Khả năng Compose tái tạo container không thay cho công việc nâng cấp dữ liệu.

**Lưu ý về thay đổi mount:** nếu đổi tên volume hoặc đổi đường dẫn mount trong YAML, container mới có thể được mount vào nơi khác. Dữ liệu cũ vẫn nằm ở volume cũ, nhưng ứng dụng nhìn vào đường dẫn mới có thể coi như dữ liệu mất. Kiểm tra `docker compose config` trước và sau khi sửa.

## 7. Quan sát bằng dữ liệu thực thay vì đoán

Muốn biết một lần `up` có recreate hay không, hãy quan sát **định danh container trước và sau**.

### 7.1. Các lệnh quan sát cơ bản

Trong đúng project và working directory:

```bash
docker compose ps
docker compose ps -q api
docker compose images
docker compose logs --tail=50 api
```

- `docker compose ps -q api` in ID container của service `api` nếu container tồn tại. Lưu ID trước và sau lệnh `up` để so sánh.
- `docker compose images` giúp đối chiếu những image được container của project sử dụng.
- `docker compose logs` giúp quan sát ứng dụng có bắt đầu lại hay gặp lỗi khi chạy hay không.
- Nếu cần trạng thái sâu hơn, dùng `docker inspect` trên đúng container ID để xem `.Created`, `.State` và image ID; cân nhắc tránh đưa dữ liệu môi trường nhạy cảm vào log.

### 7.2. Bảng diễn giải

| Quan sát | Diễn giải hợp lý |
| --- | --- |
| ID trước và sau `up` **giống nhau**, container vẫn running | Compose đã dùng lại container; không có recreate ở service đó. |
| ID sau `up` **khác** | Một container mới đã thay thế hoặc được tạo; kiểm tra log và các lệnh vừa chạy để xác định nguyên nhân. |
| ID giữ nguyên sau `restart` | Đây là restart của container cũ; không chứng minh cấu hình mới đã áp dụng. |
| ID mới nhưng giá trị môi trường/image không đổi | Có thể do `--force-recreate`, container cũ đã bị xóa hoặc nguyên nhân vòng đời khác. |
| ID đổi, file trong named volume vẫn tồn tại | Recreate đã diễn ra và dữ liệu được giữ qua volume. |

**Không kết luận chỉ từ tên container.** Compose thường đặt tên dạng `<project>-<service>-1` và có thể tái sử dụng tên đó khi tạo lại; container ID mới là bằng chứng dễ kiểm tra hơn. Một project có nhiều replica có thể có nhiều ID, nên lab dưới đây dùng một replica để tránh nhầm lẫn.

## 8. Thực hành từng bước: chứng minh `up` recreate khi nào

### 8.1. Chuẩn bị

Yêu cầu: Docker CLI có Compose plugin, Docker Engine đang hoạt động và có thể tải image Alpine từ registry nếu chưa có local. Thực hành trong **thư mục riêng** `compose-recreate-lab`, chỉ áp dụng trên Docker context thử nghiệm.

Tạo `compose.yaml`:

```yaml
name: recreate-lab

services:
  worker:
    image: alpine:3.20
    command: ["sleep", "100000"]
    environment:
      DEMO_MODE: first
    volumes:
      - worker_data:/data

volumes:
  worker_data:
```

Giải thích:

- `worker` là một container Alpine chạy lệnh `sleep` đủ lâu để quan sát.
- `DEMO_MODE` là biến môi trường dùng để kiểm tra cấu hình thực tế bên trong container.
- `worker_data` là named volume tại `/data`; bài lab sẽ tạo một file dấu mốc để kiểm tra dữ liệu còn sau recreate.
- `name: recreate-lab` giữ project name dễ nhận biết trong môi trường thực hành. Nếu Docker context đang trỏ tới máy khác, đừng chạy tiếp trước khi xác minh.

Kiểm tra đầu vào:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
```

Kỳ vọng `config --services` có `worker`.

### 8.2. Lần đầu: Compose tạo container

```bash
docker compose up -d
docker compose ps
docker compose ps -q worker
docker compose exec worker printenv DEMO_MODE
```

Ghi lại container ID dưới nhãn **ID-A**. Biến môi trường trả về `first`.

Tạo dấu mốc dữ liệu trong named volume:

```bash
docker compose exec worker touch /data/marker.txt
docker compose exec worker ls -l /data/marker.txt
```

Không cần mở cổng hoặc chạy thêm database cho ví dụ này.

### 8.3. Lần hai, không sửa gì: container được dùng lại

Chạy lại:

```bash
docker compose up -d
docker compose ps -q worker
```

Ghi ID mới và so sánh với **ID-A**. Trong trường hợp bình thường, ID vẫn là **ID-A**: không có thay đổi cấu hình hoặc image, container đang chạy nên `up` không cần recreate.

Nếu ID bất ngờ khác, kiểm tra liệu bạn đang dùng đúng project/context, file đầu vào có thay đổi hay không, và có tác vụ khác vừa xóa/tái tạo container không.

### 8.4. Thay biến môi trường: `up` tạo container mới

Sửa đúng một giá trị trong `compose.yaml`:

```yaml
environment:
  DEMO_MODE: second
```

Giữ nguyên các dòng khác. Kiểm tra rồi chạy:

```bash
docker compose config --quiet
docker compose up -d
docker compose ps -q worker
docker compose exec worker printenv DEMO_MODE
docker compose exec worker ls -l /data/marker.txt
```

Kỳ vọng:

1. ID thay đổi so với **ID-A**; gọi đó là **ID-B**.
2. Biến `DEMO_MODE` trả về `second`.
3. File `/data/marker.txt` vẫn tồn tại.

Đây là bằng chứng rõ ràng về **recreate do cấu hình thay đổi** và **named volume được giữ**. Lưu ý container cũ không còn, nhưng volume `worker_data` vẫn còn và được gắn vào container mới.

### 8.5. Dùng `restart` sau khi sửa YAML: cấu hình mới chưa được áp dụng

Tiếp tục sửa trong `compose.yaml`:

```yaml
environment:
  DEMO_MODE: third
```

Lần này **không gọi `up` ngay**. Thử:

```bash
docker compose restart worker
docker compose ps -q worker
docker compose exec worker printenv DEMO_MODE
```

Kỳ vọng ID vẫn là **ID-B**, còn biến vẫn là `second` dù file YAML đang ghi `third`. `restart` chỉ khởi động lại container đã được tạo theo cấu hình cũ.

Để áp dụng giá trị mới:

```bash
docker compose up -d
docker compose ps -q worker
docker compose exec worker printenv DEMO_MODE
```

Kỳ vọng xuất hiện **ID-C** khác ID-B và `DEMO_MODE` trở thành `third`.

### 8.6. Thay image: `up` tạo container từ image mới

Giữ `DEMO_MODE: third` và đổi:

```yaml
image: alpine:3.21
```

Thực hiện:

```bash
docker compose config --quiet
docker compose up -d --pull always
docker compose ps -q worker
docker compose exec worker cat /etc/alpine-release
docker compose exec worker ls -l /data/marker.txt
```

Kỳ vọng:

- ID đổi tiếp; gọi là **ID-D**.
- `/etc/alpine-release` phản ánh dòng Alpine 3.21 của image mới.
- `/data/marker.txt` vẫn tồn tại trong named volume.

`--pull always` giúp chủ động lấy tag đã khai báo. Nó có thể cần mạng/registry và mất thời gian tải image. Bài thực hành minh họa cách cập nhật image; với hệ thống thật phải kiểm tra tính tương thích ứng dụng trước khi đổi phiên bản.

### 8.7. Thử `--force-recreate` khi không có thay đổi

Giữ nguyên YAML và image sau bước 8.6:

```bash
docker compose up -d --force-recreate
docker compose ps -q worker
docker compose exec worker ls -l /data/marker.txt
```

Kỳ vọng container ID mới nữa, dù cấu hình và image không thay đổi. File marker vẫn còn vì volume được giữ. Đây là cách xác minh rằng `--force-recreate` **ép** tạo lại thay vì đợi Compose phát hiện thay đổi.

### 8.8. Thử `--no-recreate` có kiểm soát (tùy chọn)

Sửa `DEMO_MODE` thành `fourth` nhưng giữ image Alpine 3.21. Chạy:

```bash
docker compose up -d --no-recreate
docker compose exec worker printenv DEMO_MODE
```

Kỳ vọng giá trị trong container vẫn là `third`. `--no-recreate` đã giữ container đang tồn tại dù YAML khác. Để áp dụng lại cấu hình hiện hành:

```bash
docker compose up -d
docker compose exec worker printenv DEMO_MODE
```

Lúc này giá trị mới là `fourth` và container ID lại thay đổi. **Không dùng `--no-recreate` để xác nhận một bản cập nhật đã được triển khai.**

### 8.9. Dọn lab, giữ dữ liệu để quan sát thêm

```bash
docker compose down
```

Container và network của project lab bị xóa, nhưng named volume `worker_data` được giữ mặc định. Khi `docker compose up -d` lần nữa, container sẽ được **tạo mới** dù không có sửa YAML, vì container cũ đã bị xóa bởi `down`; file marker trong volume vẫn có thể đọc được:

```bash
docker compose up -d
docker compose exec worker ls -l /data/marker.txt
docker compose down
```

Nếu muốn **chủ động xóa dữ liệu thử nghiệm** sau bài, xác minh đúng project/context rồi mới thực hiện thao tác dọn volume. `docker compose down -v` có thể xóa dữ liệu không thể phục hồi trong named volumes của project; tuyệt đối không áp dụng thói quen này lên database thật.

## 9. Tình huống thực tế với nhiều service

Xét stack gồm API, database PostgreSQL và Redis:

```yaml
services:
  api:
    build: ./api
    environment:
      DATABASE_HOST: db
      REDIS_HOST: redis
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      retries: 10

  redis:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      retries: 10

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Trong môi trường thử nghiệm, cấu hình này cần file secret thật tại đường dẫn chỉ định, Docker Engine chạy Linux containers và mã nguồn có Dockerfile trong `./api`. Đây là ví dụ mô hình, không phải ứng dụng API đã được cung cấp trong bài.

Giả sử chỉ thay code API:

```bash
docker compose up -d --build api
```

Compose build image API trước, rồi cập nhật service API nếu image kết quả khác. Các dependency có thể được quản lý theo quan hệ `depends_on` và trạng thái hiện tại. Nếu mục tiêu là **chỉ** cập nhật API và database/Redis đang hoạt động ổn định, có thể cân nhắc `--no-deps`:

```bash
docker compose up -d --build --no-deps api
```

Cờ `--no-deps` không phải cách khắc phục database unhealthy; dùng khi có lý do rõ ràng để giữ dependency ngoài phạm vi lệnh. Nếu bạn vừa sửa cả cấu hình database hoặc Redis, cần quy trình cập nhật tương ứng và kiểm tra tương thích dữ liệu.

Khi thay đổi healthcheck hoặc `depends_on`, hãy xem `docker compose config` và quan sát `docker compose ps` sau `up`. `depends_on.condition: service_healthy` giúp chờ điều kiện sức khỏe **lúc khởi động phụ thuộc**; nó không thay thế logic retry/reconnect của ứng dụng nếu database mất kết nối về sau.

## 10. Quy trình cập nhật an toàn cho Dev và CI

Một pipeline có thể áp dụng cùng logic nhưng phải giữ nguyên bộ tệp, project và daemon giữa các bước:

1. **Xác định phạm vi:** Docker context, project name, bộ file `-f`, service muốn cập nhật và volume liên quan.
2. **Kiểm tra cấu hình:** chạy `docker compose ... config --quiet` với đúng biến môi trường và override của môi trường đích.
3. **Chuẩn bị image:** chủ động `pull` image từ registry hoặc `build` image từ source. Ghi lại tag/digest đã chọn.
4. **Áp dụng:** gọi `docker compose ... up -d`, thêm `--build` hoặc `--pull` khi phù hợp. Chỉ dùng `--force-recreate` nếu muốn thay container không phụ thuộc vào thay đổi được nhận diện.
5. **Xác minh:** đối chiếu ID service, phiên bản image, biến cấu hình kỳ vọng, trạng thái `healthy`, log và bài kiểm thử tích hợp.
6. **Dữ liệu:** giữ nguyên named volume, kiểm tra quy trình backup/migration trước khi nâng cấp database; không đưa `down -v` vào job cập nhật thông thường.

Ví dụ trên môi trường CI có file override:

```bash
docker context show
docker compose -f compose.yaml -f compose.ci.yaml -p app_ci config --quiet
docker compose -f compose.yaml -f compose.ci.yaml -p app_ci up -d --build
docker compose -f compose.yaml -f compose.ci.yaml -p app_ci ps
```

Tên file và project chỉ là minh họa. `compose.ci.yaml` cần tồn tại thật. Nếu CI chạy nhiều job song song trên cùng daemon, tên project/port/volume phải được cô lập; nếu CI dùng remote context, phải xác nhận đó đúng daemon thử nghiệm.

**Lưu ý giới hạn:** Compose giúp tạo lại container, nhưng không tự đảm bảo **zero downtime**, rollback an toàn, migration database hoặc readiness của dịch vụ. Nếu service bị recreate và là replica duy nhất, kết nối có thể gián đoạn. Cần thiết kế healthcheck, retry và chiến lược rollout phù hợp.

## 11. Sự cố và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Đã sửa `compose.yaml` nhưng `up` không recreate | Chỉ thay comment/format; sửa file không được lệnh đọc; hoặc đã dùng `--no-recreate`. | Kiểm tra working directory, `-f`, `docker compose config` và cờ đang dùng. |
| Đã sửa `.env` nhưng container vẫn giữ biến cũ | Biến không được tham chiếu; nguồn biến ưu tiên khác; chỉ chạy `restart`; hoặc không gọi `up`. | Xem nội suy ở mô hình Compose, kiểm tra `printenv` trong container và gọi `up`. |
| Registry có image mới nhưng container vẫn chạy bản cũ | Tag remote thay đổi nhưng local image chưa được pull hoặc cùng digest. | `docker compose pull`/`up --pull always`; đối chiếu image được container dùng. |
| Đã sửa code nhưng `up` không mang theo code mới | Image chưa build lại, hoặc thay đổi nằm ngoài build context. | Dùng `up --build`, kiểm tra Dockerfile, build context và cache. |
| `up` bất ngờ tạo lại container dù YAML nhìn như cũ | Image local khác, biến/override làm mô hình khác, project/context khác hoặc có tác vụ khác thay container. | So sánh mô hình đã nội suy, image ID, container ID và lịch sử lệnh. |
| `restart` không nhận cấu hình mới | `restart` không recreate. | Dùng `up -d` thay vì chỉ restart. |
| Database khởi động lại nhưng không thấy dữ liệu cũ | Gắn nhầm tên volume, thay đổi đường dẫn mount, đổi project name hoặc app init ở đường dẫn khác. | `docker compose config`; xác minh tên volume và mount trước khi can thiệp dữ liệu. |
| Database không chạy được sau thay image major | Định dạng dữ liệu không tương thích với image mới. | Dừng cập nhật, kiểm tra log, backup và quy trình nâng cấp/migration riêng. |
| `up --force-recreate` vẫn chạy cùng code cũ | Recreate từ **cùng image cũ**. | Build/pull image mới trước, sau đó `up`. |
| API mới khởi động nhưng không kết nối được DB/Redis | Dependency chưa sẵn sàng, sai network, thiếu secret hoặc ứng dụng thiếu retry. | `docker compose ps`, healthcheck, log, secret mount và cấu hình kết nối. |
| Tác vụ `down` không nhìn thấy container cần quản lý | Khác project name, file Compose hoặc Docker context. | Xác minh `docker context show`, `-p`, `-f` và `docker compose ls`. |

Khi tái tạo container trong môi trường có dữ liệu quan trọng, luôn xác định **nguyên nhân thật** trước khi dùng `--force-recreate` hoặc các thao tác xóa volumes.

## 12. Bài tập tự đánh giá

### Câu 1 — Dự đoán vòng đời

Giả sử service `api` đã chạy từ image `team/api:1.0`, sử dụng named volume `api_data`:

1. Bạn chạy `docker compose up -d` mà không có thay đổi.
2. Bạn thay `environment.LOG_LEVEL` từ `info` thành `debug` rồi chạy `docker compose up -d`.
3. Bạn lại thay `LOG_LEVEL` thành `trace` nhưng chỉ chạy `docker compose restart api`.
4. Bạn chạy `docker compose up -d` lần nữa.
5. Bạn chạy `docker compose up -d --force-recreate api` mà không sửa thêm gì.

**Đáp án gợi ý:** (1) Thường giữ container; (2) recreate để nhận `debug`; (3) restart cùng container và vẫn `debug`; (4) recreate để nhận `trace`; (5) recreate dù cấu hình/image không đổi. Named volume được giữ xuyên suốt nếu không thay mount hoặc xóa volume.

### Câu 2 — Image tag có bản mới

Bạn dùng `image: registry.example.com/team/api:stable`, vừa push image mới vào tag `stable`. Lệnh `docker compose up -d` không thay container.

**Hỏi:** Vì sao? Làm sao yêu cầu Compose cập nhật?

**Đáp án gợi ý:** Tag remote mới không tự thay image local hay container đang chạy. Pull image phù hợp (`docker compose pull api` hoặc `up --pull always`) rồi gọi `up -d api`. Kiểm tra image ID/digest và container ID để xác minh; `--force-recreate` một mình không đảm bảo tải image mới.

### Câu 3 — Thay đổi mã nguồn và file được mount

Một service có `build: ./api` và bind mount `./src:/app/src`. Bạn sửa `src/main.py` nhưng không sửa YAML.

**Hỏi:** Container có bị recreate khi gọi `up -d`? Khi nào cần build lại?

**Đáp án gợi ý:** Sửa nội dung bind mount không nhất thiết làm mô hình service thay đổi, nên `up` có thể giữ container. File mới có thể nhìn thấy ngay trong container nhưng ứng dụng cần cơ chế reload/restart riêng. Nếu chương trình hoặc dependency được đóng gói vào image, cần build image mới rồi dùng `up` để áp dụng. Cách xử lý phụ thuộc luồng phát triển và Dockerfile.

### Câu 4 — Bảo toàn dữ liệu

Database PostgreSQL có volume `db_data:/var/lib/postgresql/data`. Compose recreate container vì thay healthcheck. Hỏi: dữ liệu có nhất thiết mất không? `down -v` khác gì `down`?

**Đáp án gợi ý:** Recreate thông thường giữ mounted volume, nên dữ liệu trong volume có thể vẫn còn. `down` mặc định giữ named volumes; `down -v` có thể xóa chúng. Thay mount, đổi tên project hoặc nâng major version database có thể khiến ứng dụng không đọc được dữ liệu dù volume chưa bị xóa.

### Checklist hoàn thành

- Tôi phân biệt được **create**, **start**, **restart**, **recreate** và **remove** container.
- Tôi biết thay cấu hình service hoặc image được nhận diện có thể khiến `up` tạo container ID mới.
- Tôi phân biệt **pull image**, **build image** và **recreate container** thành những hành động khác nhau.
- Tôi quan sát được ID trước/sau và xác nhận named volume giữ được file dấu mốc trong bài lab.
- Tôi biết vì sao `restart` không áp dụng biến môi trường mới và vì sao `--force-recreate` không tự pull code/image mới.
- Tôi biết xác minh context, project, service, healthcheck và dữ liệu trước khi cập nhật stack thực tế.

## Tài liệu tham khảo

- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) — tạo/start/recreate, bảo toàn volume và các cờ `--build`, `--pull`, `--no-recreate`, `--force-recreate`.
- [Docker Docs — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/) — giải thích vì sao restart không áp dụng thay đổi Compose YAML.
- [Docker Docs — docker compose start](https://docs.docker.com/reference/cli/docker/compose/start/) và [stop](https://docs.docker.com/reference/cli/docker/compose/stop/) — khởi động/dừng container đã tồn tại.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — xóa container/network và cách xử lý volume.
- [Docker Docs — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/) và [pull](https://docs.docker.com/reference/cli/docker/compose/pull/) — cập nhật image từ build context hoặc registry.
- [Docker Docs — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/) và [config](https://docs.docker.com/reference/cli/docker/compose/config/) — kiểm tra container hiện có và cấu hình sau xử lý.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/) — vòng đời và dữ liệu bền vững qua nhiều container.
