# Kiểm tra phạm vi project trước mọi thao tác dừng hoặc xóa

Trong chương **Vòng đời và lệnh CLI** của module **DEVOPS_DOCKER_COMPOSE**, các lệnh như `docker compose stop`, `docker compose rm` và `docker compose down` giúp quản lý một stack nhiều container. Nhưng các lệnh này chỉ an toàn khi ta biết chắc chúng đang tác động đến **Docker Engine nào, project Compose nào và tập service nào**.

Giả sử bạn đang chạy hai môi trường kiểm thử dùng cùng file `compose.yaml`. Nếu vô tình dùng lại tên project, chạy từ nhầm thư mục hoặc thiếu file override, một lệnh dừng/xóa có thể tác động đến container khác với dự định. Ngay cả khi lệnh hoàn tất thành công, dữ liệu trên named volume, network dùng chung hoặc orphan container có thể còn lại ngoài dự kiến.

Mục tiêu bài học: xây dựng thói quen **xác định đúng phạm vi trước mọi thao tác dừng hoặc xóa**, đặc biệt ở môi trường phát triển/kiểm thử tích hợp có service, network, volume, biến môi trường, healthcheck và secrets.

## 1. “Phạm vi” của một lệnh Compose gồm những gì?

Một lệnh `docker compose` không chỉ phụ thuộc vào tên lệnh. Kết quả còn được quyết định bởi các yếu tố sau:

1. **Docker context/Engine**: CLI đang gửi yêu cầu tới Docker Engine nào — máy cá nhân, máy ảo hay daemon ở xa?
2. **Project name**: nhóm tài nguyên Compose mà lệnh quản lý. Hai project khác tên có các container và tài nguyên mặc định riêng, ngay cả khi dùng chung cấu hình.
3. **Bộ file Compose và cấu hình hiệu lực**: `compose.yaml`, các file `-f` bổ sung, biến môi trường và các thiết lập nội suy có thể thay đổi tập service/tài nguyên.
4. **Profile và service được chọn**: có thể bạn chỉ kích hoạt một số service hoặc chỉ nhắm đến `web` thay vì toàn bộ stack.
5. **Loại tài nguyên và tùy chọn xóa**: container, network, image, named/anonymous volume, tài nguyên external và orphan chịu các quy tắc vòng đời khác nhau.

```mermaid
flowchart TD
    A["Lệnh: docker compose ..."] --> B["Docker context / Engine"]
    B --> C["Project name hiệu lực"]
    C --> D["File -f, .env, profile, service mục tiêu"]
    D --> E["Tài nguyên được quản lý"]
    E --> F["Container"]
    E --> G["Network"]
    E --> H["Volume"]
    E --> I["Image"]
    F --> J{"Thao tác stop / rm / down?"}
    G --> J
    H --> J
    I --> J
```

**Nguyên tắc vận hành:** Không suy ra phạm vi chỉ từ tên thư mục hoặc từ container đang hiển thị trên màn hình. Trước khi dừng/xóa, kiểm tra **đúng context, đúng project, đúng cấu hình và đúng service**.

## 2. Xác định project name hiệu lực

Docker Compose sử dụng **project name** làm không gian tên để gom tài nguyên. Thứ tự ưu tiên thường gặp khi xác định tên project:

| Mức ưu tiên | Cách đặt tên | Ví dụ |
|---|---|---|
| 1 — cao nhất | Tùy chọn `-p`/`--project-name` trên dòng lệnh | `docker compose -p test-blue ps` |
| 2 | Biến môi trường `COMPOSE_PROJECT_NAME` | `COMPOSE_PROJECT_NAME=test-blue` |
| 3 | Trường `name:` ở cấp cao nhất của Compose config | `name: myapp` |
| 4 | Tên cơ sở của thư mục project theo cách Compose xác định | Thư mục `app-lab` |
| 5 | Tên cơ sở thư mục làm việc hiện tại trong trường hợp không có nguồn tên khác | Thư mục nơi thực thi lệnh |

Khi dùng nhiều file `-f` chứa `name:`, cấu hình được hợp nhất theo thứ tự file; giá trị từ file áp dụng sau có thể ghi đè giá trị trước. Tùy chọn `--project-directory` có thể thay đổi thư mục project được Compose dùng, nên cũng ảnh hưởng đến cách tìm file/giải quyết đường dẫn và tên dự phòng.

Ví dụ file `compose.yaml` có:

```yaml
name: demo-app

services:
  web:
    image: nginx:stable-alpine
```

Ba lệnh sau **không nhất thiết trỏ tới cùng project**:

```bash
docker compose up -d
docker compose -p demo-a up -d
docker compose -p demo-b up -d
```

Nếu không có biến môi trường ưu tiên cao hơn, lệnh đầu dùng project `demo-app`; hai lệnh sau dùng `demo-a` và `demo-b`. Chúng có thể tạo **ba nhóm container khác nhau**. Nếu lần khởi động dùng `-p demo-a` nhưng khi dừng lại quên `-p`, lệnh dừng sẽ nhắm vào project `demo-app` thay vì `demo-a`.

### Nhãn Compose hữu ích hơn việc đoán tên container

Docker Compose thường gắn nhãn:

- `com.docker.compose.project`: tên project của container/network/volume mà Compose quản lý.
- `com.docker.compose.service`: tên service của container (ví dụ `web` hoặc `db`).

Container Compose V2 thường có tên tương tự `demo-a-web-1`, nhưng tên có thể thay đổi bởi cấu hình hoặc phiên bản. **Nhãn project và service đáng tin cậy hơn việc phân tích tên bằng mắt**. `container_name:` cũng không thay thế project name và không nên dùng làm dấu hiệu duy nhất để quyết định xóa.

## 3. Bộ lệnh kiểm tra trước khi dừng/xóa

Với project giả định `test-blue`, nên thực hiện một vòng **đọc và đối chiếu**.

### 3.1. Bước 1 — Xác nhận Docker context

```bash
docker context show
docker context ls
```

`docker context show` cho biết context đang được chọn theo cấu hình CLI; `docker context ls` giúp nhận diện context local/remote. Một số tùy chọn/biến môi trường như `--context`, `DOCKER_CONTEXT` hay `DOCKER_HOST` cũng có thể thay đổi nơi lệnh Docker kết nối. Vì vậy, hãy kiểm tra lại câu lệnh thực tế/pipeline nếu nó chỉ định endpoint riêng.

**Hệ quả:** Cùng một tên project `test-blue` trên hai Docker Engine là **hai nhóm tài nguyên khác nhau**. Ngược lại, nhầm context trỏ tới máy chủ dùng chung có thể khiến lệnh vốn dành cho dev tác động tới môi trường khác.

### 3.2. Bước 2 — Xem các project mà Engine đang biết

```bash
docker compose ls --all
```

Lệnh liệt kê những project Compose được nhận diện, kể cả project đã dừng nếu phiên bản Compose hỗ trợ tùy chọn `--all`. Kiểm tra tên, trạng thái và đường dẫn file cấu hình được hiển thị. Danh sách này là **gợi ý để kiểm chứng**, không phải cam kết rằng mọi container của một project đều sẽ bị xóa bởi một lệnh `down` bất kỳ.

### 3.3. Bước 3 — Cố định tên project và file cấu hình

Khi kiểm tra project `test-blue` từ đúng thư mục chứa `compose.yaml`, dùng:

```bash
docker compose -p test-blue -f compose.yaml config --quiet
docker compose -p test-blue -f compose.yaml config --services
docker compose -p test-blue -f compose.yaml ps --all
```

- `config --quiet` kiểm tra cấu hình Compose có phân tích được hay không. Nó **không** kiểm tra service đang chạy tốt.
- `config --services` cho biết tên service trong cấu hình hiệu lực được Compose xử lý; cần xét thêm profile được kích hoạt khi quyết định service nào thực sự là mục tiêu chạy.
- `ps --all` cho thấy các container service gắn với project (kể cả container đã dừng trong phạm vi Compose hiển thị).

Nếu dự án dùng nhiều file, **lặp lại toàn bộ chuỗi `-f`, đúng thứ tự**, ví dụ:

```bash
docker compose -p test-blue -f compose.yaml -f compose.test.yaml config --services
docker compose -p test-blue -f compose.yaml -f compose.test.yaml ps --all
```

Hai dòng trên chỉ có ý nghĩa nếu dự án thực sự có `compose.test.yaml`. Khi thao tác thật, dùng đúng các file, profile và biến môi trường đã dùng để chạy stack; đừng sao chép tên file ví dụ vào dự án không có file đó.

**Lưu ý secrets:** `docker compose config` có thể xuất cấu hình đã nội suy, bao gồm giá trị nhạy cảm nếu truyền qua `environment`. Với bước kiểm tra thường ngày, ưu tiên `config --quiet` hoặc `config --services` và không đăng output cấu hình chứa mật khẩu lên log chia sẻ.

### 3.4. Bước 4 — Kiểm tra container theo project label

```bash
docker ps -a --filter "label=com.docker.compose.project=test-blue"
```

Khác với việc chỉ nhìn `docker compose ps`, bộ lọc nhãn ở mức Docker Engine giúp tìm cả container đã dừng và container còn nhãn project cũ dù service của chúng đã bị đổi/xóa trong file hiện tại (orphan).

Để tìm container của riêng service `web` trong project:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=test-blue" \
  --filter "label=com.docker.compose.service=web"
```

Dấu `\` để nối dòng trên phù hợp shell kiểu Bash. Trên **PowerShell**, viết trên một dòng:

```powershell
docker ps -a --filter "label=com.docker.compose.project=test-blue" --filter "label=com.docker.compose.service=web"
```

Đối chiếu tên container, trạng thái, cổng và nhãn với service bạn định dừng. Nếu thấy một container `worker` nhưng `config --services` chỉ có `web`/`db`, hãy tìm nguyên nhân file/profile/đổi tên service trước khi dùng `--remove-orphans`.

### 3.5. Bước 5 — Kiểm tra network, volume và các phần bên ngoài project

Với network/volume do Compose tạo và có nhãn project, có thể bắt đầu bằng:

```bash
docker network ls --filter "label=com.docker.compose.project=test-blue"
docker volume ls --filter "label=com.docker.compose.project=test-blue"
```

Những lệnh này **không đủ để kết luận danh sách tài nguyên sẽ bị xóa**:

- Network hoặc volume khai báo `external: true` thường không được Compose tạo/gắn nhãn theo project; dù container có sử dụng, lệnh `down` không xóa các tài nguyên external đó.
- Bind mount là file/thư mục nằm trên host, không nằm trong danh sách named volume của Docker; việc xóa container không đồng nghĩa xóa file host.
- Named volume có thể giữ database hoặc state của integration test; `down --volumes` khác rất xa `down` thông thường.
- Network hay volume có tên đặt tường minh (ví dụ `name: shared-db`) có thể được thiết kế để dùng giữa nhiều stack. Kiểm tra mức độ dùng chung trước khi dọn tài nguyên.

Để xem mount thực tế, chọn **đúng tên hoặc ID container** từ `docker ps -a`, sau đó dùng `docker inspect <container>` và xem mục `Mounts`. Dấu `<container>` là chỗ thay bằng ID thực tế, không phải đoạn lệnh nguyên văn cần chạy.

## 4. Thực hành: cùng cấu hình, hai project riêng

Ta tạo một file Compose nhỏ gồm Nginx và Redis để chứng minh chỉ thay `-p` có thể tạo hai nhóm tài nguyên. Ví dụ này **không công bố cổng host**, giúp tránh xung đột khi chạy hai bản sao đồng thời. Nginx chỉ là service minh họa; nó không sử dụng Redis trong bài này.

Tạo thư mục `scope-lab` và file `compose.yaml`:

```yaml
name: scope-default

services:
  web:
    image: nginx:stable-alpine
    networks:
      - app_net
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    networks:
      - app_net
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

networks:
  app_net:

volumes:
  cache_data:
```

`web` và `cache` cùng kết nối network nội bộ `app_net`; Redis ghi dữ liệu AOF vào named volume `cache_data`. Khi Compose tạo hai project, các container, network và named volume **mặc định được đặt tên theo từng project**. Tên dự phòng `scope-default` trong file sẽ bị `-p` ghi đè.

### 4.1. Tạo hai project độc lập

Từ thư mục chứa `compose.yaml`:

```bash
docker compose -p lab-a up -d
docker compose -p lab-b up -d
docker compose ls --all
docker compose -p lab-a ps --all
docker compose -p lab-b ps --all
```

Quan sát: cùng service `web` và `cache` nhưng container ở `lab-a` và `lab-b` thuộc hai nhóm nhãn project khác nhau.

```bash
docker ps -a --filter "label=com.docker.compose.project=lab-a"
docker ps -a --filter "label=com.docker.compose.project=lab-b"
```

Kiểm tra dữ liệu Redis của từng project:

```bash
docker compose -p lab-a exec cache redis-cli SET lesson:scope alpha
docker compose -p lab-a exec cache redis-cli GET lesson:scope
docker compose -p lab-b exec cache redis-cli GET lesson:scope
```

Trong điều kiện cả hai volume ban đầu đều mới, kết quả của `lab-a` là `"alpha"` và `lab-b` là `(nil)`. Hai project độc lập có các volume Redis riêng; tuy nhiên **phân lập mặc định không áp dụng cho tài nguyên external hoặc tài nguyên host dùng chung**.

### 4.2. Kiểm tra phạm vi trước khi stop

Xem trước service của `lab-a`:

```bash
docker compose -p lab-a config --services
docker compose -p lab-a ps --all
```

Sau khi xác nhận đúng project, chỉ dừng `web` của `lab-a`:

```bash
docker compose -p lab-a stop web
docker compose -p lab-a ps --all
docker compose -p lab-b ps --all
```

Kết quả mong đợi: `web` thuộc `lab-a` đã dừng; `cache` của `lab-a` và cả hai service ở `lab-b` vẫn chạy. Khởi động lại đúng container:

```bash
docker compose -p lab-a start web
```

### 4.3. Kiểm tra phạm vi trước khi down

Khi cần tháo riêng môi trường `lab-a`:

```bash
docker compose -p lab-a ps --all
docker ps -a --filter "label=com.docker.compose.project=lab-a"
docker compose -p lab-a down
docker compose -p lab-b ps --all
```

`down` dừng và xóa container/network do Compose quản lý của **`lab-a`**. `lab-b` tiếp tục chạy; volume `lab-a_cache_data` **được giữ** theo mặc định. Dựng lại `lab-a` và xác minh dữ liệu:

```bash
docker compose -p lab-a up -d
docker compose -p lab-a exec cache redis-cli GET lesson:scope
```

Bạn vẫn phải dùng cùng project name để tái sử dụng volume mặc định mang tiền tố `lab-a`. Nếu thay bằng `-p lab-c`, Redis sẽ thường dùng một volume khác; cảm giác “mất dữ liệu” có thể do **đang chạy sai project**, không phải volume cũ đã bị xóa.

### 4.4. Dọn môi trường thực hành

Khi kết thúc, dọn hai project riêng:

```bash
docker compose -p lab-a down
docker compose -p lab-b down
```

Hai lệnh trên giữ lại các named volume để có thể kiểm tra lại dữ liệu sau này. Chỉ khi dữ liệu này chắc chắn có thể bỏ, bạn mới nên cân nhắc cách xóa volume đúng phạm vi; ví dụ `docker compose -p lab-a down --volumes` chỉ nên chạy khi đã hiểu và chấp nhận xóa volume khai báo của `lab-a`.

## 5. Những yếu tố làm phạm vi thay đổi âm thầm

### 5.1. Chạy nhầm thư mục hoặc quên -p

Một repo có `name: app-a` nhưng pipeline truyền `-p ci-1042`. Khi người vận hành chạy `docker compose down` mà không lặp lại `-p ci-1042`, Compose có thể nhắm tới **`app-a`**, không phải `ci-1042`.

**Biện pháp:** ghi rõ và dùng lại chính xác `-p` trong mọi lệnh `up`, `ps`, `logs`, `stop`, `rm` và `down`; với CI, đặt project name riêng cho từng job khi cần tránh chồng lấn.

### 5.2. Thiếu file override hoặc đổi thứ tự -f

Ban đầu stack được khởi chạy bằng:

```bash
docker compose -p ci-app -f compose.yaml -f compose.ci.yaml up -d
```

Sau đó nếu dùng:

```bash
docker compose -p ci-app -f compose.yaml down
```

tập service/tài nguyên mà Compose đang xét có thể khác. Một service chỉ có trong `compose.ci.yaml` có thể trở thành **orphan** so với cấu hình hiện tại. `down` không phải “công tắc xóa sạch mọi thứ có cùng tên project” trong mọi cấu hình; kết quả phụ thuộc file/nhóm service đang xét và cách xử lý orphan.

**Biện pháp:** tái sử dụng cùng bộ `-f` và thứ tự file khi kiểm tra lẫn khi thao tác. Khi cần xử lý orphan, kiểm tra tất cả container theo nhãn project rồi mới cân nhắc `--remove-orphans`.

### 5.3. Profile và biến môi trường

`COMPOSE_PROFILES` hoặc tùy chọn `--profile` có thể thay đổi tập service được kích hoạt. Các biến từ shell, file `.env` và biến `COMPOSE_PROJECT_NAME` có thể thay đổi tên project hoặc nội dung cấu hình hiệu lực. Hãy biết chính xác biến nào đang được dùng tại thời điểm chạy lệnh.

Với project chứa dịch vụ debug/test được bật qua profile, việc chúng vắng mặt trong lần gọi lệnh hiện tại **không tự chứng minh chúng có thể bị xóa an toàn**.

### 5.4. Tài nguyên external hoặc tên cố định

Project name khác nhau không bảo đảm cách ly tuyệt đối nếu cấu hình dùng:

- `external: true` để cùng truy cập network/volume đã có.
- `name: shared-data` cho volume/network có tên tường minh.
- Bind mount cùng thư mục host hoặc cùng cơ sở dữ liệu bên ngoài.
- `ports` công bố cùng cổng host; các project khác nhau vẫn có thể xung đột cổng.
- `container_name` đặt cố định; hai project có thể xung đột tên container.

Đặc biệt, các lệnh Compose chỉ tác động đúng phạm vi quản lý của nó; điều này **không thay thế** quản lý dữ liệu trong dịch vụ bên ngoài, backup hoặc secret store.

### 5.5. Docker context thay đổi

Một terminal đang dùng Docker Desktop local trong khi terminal khác có `DOCKER_HOST` trỏ tới máy chủ nhóm. Cùng một lệnh và `-p` có thể tác động tới những tài nguyên khác nhau. Trước thao tác dừng/xóa, hãy đối chiếu context/endpoint thực tế, nhất là khi chạy script CI/CD hoặc dùng Docker daemon remote.

## 6. Hiểu đúng phạm vi tác động của các lệnh dừng và xóa

| Thao tác | Phạm vi theo project/service | Tài nguyên bị ảnh hưởng | Cảnh báo khi thao tác |
|---|---|---|---|
| `docker compose stop [SERVICE...]` | Các service được chọn trong cấu hình project hiện tại; không chỉ định thì nhắm đến các service thuộc phạm vi lệnh. | Dừng tiến trình; giữ container, network, volume và image. | Chọn sai project có thể làm gián đoạn service khác dù chưa xóa dữ liệu. |
| `docker compose restart [SERVICE...]` | Service được chọn hoặc phạm vi project hiện tại. | Khởi động lại container hiện có; không tạo lại để áp dụng cấu hình mới. | Restart database có thể ngắt kết nối của ứng dụng khác. |
| `docker compose rm [SERVICE...]` | Container đã dừng của service trong project, có thể chọn lọc. | Xóa container; mặc định giữ network, image và named volume. | `-s` dừng trước khi xóa; `-f` bỏ xác nhận, không có nghĩa tự dừng. |
| `docker compose down` | Stack theo project và cấu hình Compose của lần chạy. | Dừng/xóa container và network được Compose quản lý; mặc định giữ named volume/image. | Có thể còn orphan; `--remove-orphans` mở rộng phạm vi xóa. |
| `docker compose down --volumes` | Như `down`, thêm volume trong phạm vi quản lý của Compose. | Có thể xóa named volume khai báo và anonymous volume gắn với container. | Dữ liệu database/kiểm thử có thể mất; không dùng để “dọn cho sạch” nếu chưa kiểm tra. |

Lưu ý `docker compose rm -v` chỉ dọn **anonymous volume gắn với container được rm**, không mặc định xóa named volume của dự án. Với `down --volumes`, Compose không xóa volume `external: true`. Dữ liệu nằm trong writable layer của container bị xóa vẫn có thể mất ngay cả khi không dùng cờ xóa volume.

### Kiểm tra trước khi thêm --remove-orphans

Orphan container là container mang nhãn project đang xét nhưng có nhãn service không còn trong tập service Compose của lệnh hiện tại. Orphan có thể do đổi tên/xóa service, thiếu file `-f` hoặc thay đổi profile. Vì vậy:

1. Liệt kê `docker ps -a --filter "label=com.docker.compose.project=..."` và so sánh nhãn service.
2. Xác minh container cũ không chạy worker/job quan trọng hoặc gắn tài nguyên dữ liệu cần giữ.
3. Chỉ khi chắc chắn mới dùng `docker compose ... --remove-orphans`.

**Không mặc định dùng `down --remove-orphans --volumes` ở môi trường chia sẻ.** Đây là tổ hợp có khả năng xóa rộng, cần kiểm tra cả orphan và volume trước.

## 7. Checklist trước thao tác dừng hoặc xóa

Áp dụng tuần tự cho cả chạy tay và script tự động:

| Bước | Kiểm tra | Câu hỏi cần trả lời |
|---|---|---|
| 1. Engine | `docker context show`, endpoint do CLI/script đặt | Mình đang kết nối đúng máy/daemon chưa? |
| 2. Project | `docker compose ls --all` và `-p`/`COMPOSE_PROJECT_NAME`/`name:` | Project hiệu lực có đúng tên đã dùng lúc `up` không? |
| 3. File và profile | Cùng bộ `-f`, thứ tự, `--profile`/`COMPOSE_PROFILES` | Cấu hình này có thiếu service hoặc override so với lúc chạy không? |
| 4. Service | `docker compose ... config --services` | Tôi muốn dừng/xóa một service hay tất cả service trong cấu hình? |
| 5. Container thực tế | `docker compose ... ps --all`, `docker ps -a` theo nhãn project | Có container lạ, đã dừng, đang chạy hoặc orphan không? |
| 6. Network/volume | `docker network ls`, `docker volume ls`, inspect mount | Có tài nguyên external, bind mount, named volume hoặc dữ liệu dùng chung không? |
| 7. Lệnh cuối | `stop`/`rm`/`down` và các cờ `-s`, `-f`, `--remove-orphans`, `--volumes` | Chính xác tài nguyên nào sẽ bị dừng hoặc xóa? |

Sau khi thao tác, **đọc lại trạng thái** bằng các lệnh `ps --all` và bộ lọc nhãn project thay vì chỉ dựa vào exit code. Với hệ thống có healthcheck, kiểm tra cả trạng thái `healthy` và luồng nghiệp vụ sau khi khởi động lại; healthcheck không thay thế cơ chế retry khi service phụ thuộc bị gián đoạn.

## 8. Áp dụng trong CI và kiểm thử tích hợp

Một pipeline có thể chạy nhiều build song song trên cùng Docker Engine. Nếu dùng chung project name, job mới có thể làm thay đổi container của job trước; bước cleanup của một job có thể dừng môi trường của job khác. Do đó, mỗi job nên có **định danh project riêng**, đủ ổn định để dùng lại trong cả chuỗi khởi động, test và cleanup.

Ví dụ với một job cụ thể đặt tên `ci-1042`:

```bash
docker compose -p ci-1042 -f compose.yaml config --quiet
docker compose -p ci-1042 -f compose.yaml up -d
docker compose -p ci-1042 -f compose.yaml ps --all
# Chạy integration test và kiểm tra service/healthcheck ở đây.
docker compose -p ci-1042 -f compose.yaml down
```

Trong pipeline thực tế, bước `down` cần chạy cả khi test thất bại (ví dụ cleanup/finally của hệ thống CI). Với dữ liệu test dùng named volume, cân nhắc xóa volume có chủ đích sau khi chắc chắn job không cần nữa; không xóa nhầm volume bên ngoài. Nếu pipeline dùng secret, file `.env` hoặc credential, tránh in cấu hình đã nội suy vào log công khai.

## 9. Tình huống lỗi và cách suy luận

### “docker compose ps không thấy container, nhưng docker ps vẫn thấy”

Kiểm tra: đang dùng sai `-p`, sai Docker context, sai bộ file `-f` hoặc container là orphan so với cấu hình hiện tại? Lọc `docker ps -a` theo nhãn project của container thực tế và so sánh với tên project hiệu lực.

### “Chạy down xong vẫn còn container”

Có thể container thuộc project khác, service đã bị xóa khỏi cấu hình (orphan) hoặc container không do Compose tạo. **Không dùng `docker system prune` như phản xạ đầu tiên**; thao tác này có phạm vi rộng hơn project và có thể ảnh hưởng tài nguyên khác. Xác định nhãn và quyền sở hữu trước.

### “Chuyển thư mục rồi chạy up, dữ liệu database như bị mất”

Project name mặc định hoặc cấu hình volume có thể đã đổi, dẫn tới một named volume khác. Xem `docker volume ls`, nhãn và tên project. Đừng vội chạy `down --volumes` vì có thể làm mất dữ liệu đang còn nguyên trên volume cũ.

### “Hai project riêng nhưng vẫn xung đột”

Kiểm tra các cổng host được publish, `container_name` cố định, đường dẫn bind mount và tài nguyên `external`. Tách project name giúp cô lập tài nguyên Compose mặc định, không tự tạo hai Docker Engine hay hai host độc lập.

### “Muốn dừng một service nhưng giữ database chạy”

Xác minh service name bằng `config --services`, xem `ps --all`, rồi dùng `docker compose -p <project> stop web` với tên project thực tế. Đây là thao tác hẹp hơn `down`. Khi database/queue có dependency, ứng dụng vẫn cần xử lý reconnect nếu bạn dừng thành phần mà nó phụ thuộc.

## 10. Bài thực hành tự kiểm tra

**Bài 1 — Phạm vi project:** Với file `compose.yaml` có `name: scope-default`, giải thích vì sao `docker compose -p lab-a up -d` và `docker compose -p lab-b up -d` tạo hai project. Dùng lệnh nào để xác nhận hai nhóm container theo nhãn?

**Bài 2 — Dừng có chọn lọc:** Từ ví dụ `lab-a`/`lab-b`, chỉ dừng service `web` của `lab-a`. Xác nhận các container khác vẫn chạy và trả lời vì sao `docker compose down` không phù hợp cho mục tiêu này.

**Bài 3 — Sai tên project:** Một người khởi động với `-p ci-1042` rồi chạy `docker compose down` không có `-p`. Nêu hai hậu quả có thể xảy ra: không dọn được môi trường dự định và có thể đụng tới một project khác nếu cấu hình chọn tên khác.

**Bài 4 — Orphan:** Ban đầu chạy `compose.yaml + compose.debug.yaml`, sau đó chỉ dùng `compose.yaml`. Nếu thấy orphan `debug-ui`, cần kiểm tra gì trước khi chạy `--remove-orphans`? **Gợi ý:** bộ file đang dùng, profile, nhãn project/service và nhu cầu tiếp tục dùng service debug.

**Bài 5 — Giữ dữ liệu:** Vì sao `docker compose -p lab-a down` rồi `up -d` vẫn đọc được Redis key từ `cache_data`? Nếu đổi thành `-p lab-c`, vì sao key có thể không xuất hiện dù volume `lab-a` còn tồn tại?

**Bài 6 — Quyết định trước khi xóa:** Một pipeline báo lỗi vì container cũ giữ cổng host. Hãy trình bày các bước xác định Docker context, project name, nhãn container, file/profile và mount trước khi quyết định dùng `rm`, `down` hay `--remove-orphans`.

## 11. Ghi nhớ

- **Phạm vi thao tác Compose = Engine/context + project name + file/profile + service mục tiêu + tùy chọn tài nguyên.**
- **Lặp lại `-p` và `-f` khi kiểm tra lẫn thao tác.** Tên thư mục hay tên container hiển thị không đủ để suy ra chính xác phạm vi.
- **Dựa vào nhãn `com.docker.compose.project` và `com.docker.compose.service`** để tìm container thực tế, kể cả container đã dừng hoặc orphan.
- **`stop` giữ container; `rm` xóa container service đã dừng; `down` xóa container/network của stack.** `--remove-orphans` và `--volumes` mở rộng phạm vi xóa.
- **Network, volume, bind mount và secret có vòng đời riêng.** Kiểm tra dữ liệu và tài nguyên external/dùng chung trước khi dừng hoặc xóa để giữ môi trường phát triển và kiểm thử tích hợp tái tạo được.
