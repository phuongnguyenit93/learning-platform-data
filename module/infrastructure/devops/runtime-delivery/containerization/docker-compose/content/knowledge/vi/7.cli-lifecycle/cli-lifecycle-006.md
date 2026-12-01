# Kiểm soát cổng và dọn container dùng một lần với run --service-ports cùng --rm

## 1. Bối cảnh: tại sao cần container dùng một lần?

Khi vận hành ứng dụng nhiều container bằng **Docker Compose**, ta thường gặp hai kiểu công việc:

- **Service chạy dài hạn:** API, web server, database, cache hoặc worker liên tục xử lý yêu cầu. Các service này thường được khởi động bằng `docker compose up -d` và được quản lý theo vòng đời của project.
- **Tác vụ một lần (one-off):** kiểm tra cấu hình, chạy test, thực hiện migration, chạy script quản trị, tạo dữ liệu giả hoặc mở một shell ngắn hạn để chẩn đoán. Tác vụ chạy đến khi hoàn thành rồi kết thúc.

Với tác vụ thứ hai, lệnh phù hợp thường là **`docker compose run`**. Nó tạo **container mới** dựa trên cấu hình của **một service đã khai báo** trong `compose.yaml`, thay vì nhất thiết sử dụng container dài hạn do `up` tạo.

Trong chương **Vòng đời và lệnh CLI** của module **DEVOPS_DOCKER_COMPOSE**, bài này tập trung vào hai tùy chọn đi cùng `run`:

- **`--service-ports`** (viết ngắn `-P`): cho phép container dùng một lần nhận các cấu hình publish cổng đã khai báo trong service.
- **`--rm`**: tự xóa **container dùng một lần** sau khi tiến trình của nó kết thúc.

Đây là kỹ năng quan trọng khi dựng stack phát triển hoặc kiểm thử tích hợp có service, network, volume, biến môi trường, healthcheck và secrets. Cần biết **khi nào container được phép mở cổng host**, **khi nào container biến mất**, và **dữ liệu nào vẫn còn** để tránh xung đột cổng hoặc xóa nhầm dữ liệu.

> **Mục tiêu chính:** hiểu vì sao `docker compose run --rm web` mặc định không publish cổng, còn `docker compose run --rm --service-ports web` dùng mapping cổng của service; đồng thời hiểu rằng việc xóa container **không đồng nghĩa** xóa named volume, image, network hoặc service phụ thuộc.

## 2. Phân biệt up, run và exec

Ba lệnh này dễ bị nhầm vì đều liên quan đến chạy chương trình bên trong container.

| Lệnh | Có tạo container mới không? | Có dùng port mapping trong service? | Dùng khi nào? |
|---|---|---|---|
| `docker compose up -d web` | Có nếu cần; các lần sau có thể sử dụng/tạo lại container của service | **Có**, theo `ports` | Chạy service chính lâu dài. |
| `docker compose run web <command>` | **Có**, tạo container một lần cho service | **Không**, theo mặc định | Chạy lệnh ngắn hạn mà thường không cần publish cổng. |
| `docker compose run --service-ports web` | **Có**, tạo container một lần | **Có**, dùng `ports` của service | Chạy web/API thử nghiệm từ container mới và truy cập qua host. |
| `docker compose run --rm web <command>` | **Có**, sau đó xóa container khi lệnh kết thúc | Không, nếu không thêm `--service-ports` hoặc `-p` | Chạy test, script, migration và dọn container tự động. |
| `docker compose exec web <command>` | **Không**, chạy thêm tiến trình trong container service đang chạy | Giữ nguyên mapping hiện có của container | Chẩn đoán hoặc thao tác trong service đã được `up` khởi động. |

Lưu ý: `docker compose run` vẫn kế thừa nhiều cấu hình service như image, environment, mounts, network, user và working directory. Tuy nhiên, lệnh truyền sau tên service sẽ **ghi đè `command` mặc định của service cho container dùng một lần**. Nếu không truyền lệnh, Compose dùng command đã cấu hình trong service/image.

Ví dụ:

```yaml
services:
  web:
    image: python:3.12-alpine
    working_dir: /site
    command: ["python", "-m", "http.server", "8000"]
    ports:
      - "127.0.0.1:8080:8000"
```

- `docker compose up -d web`: chạy Python HTTP server nền với mapping host `127.0.0.1:8080`.
- `docker compose run web python --version`: tạo container mới, chạy `python --version` rồi thoát; **không publish cổng 8080**.
- `docker compose run --service-ports web`: tạo container mới, chạy HTTP server mặc định với mapping cổng.
- `docker compose exec web python --version`: chỉ hoạt động khi container `web` đang chạy; dùng container **đã tồn tại**.

Một ứng dụng có thể có đồng thời container chạy dài hạn từ `up` và container one-off do `run` tạo. Chúng cùng thuộc Compose project về mặt quản lý, nhưng **không phải cùng một container**.

## 3. Cú pháp chính xác của docker compose run

Cú pháp tổng quát:

```text
docker compose run [OPTIONS] SERVICE [COMMAND] [ARGS...]
```

Hai tùy chọn trọng tâm của bài:

```bash
docker compose run --service-ports --rm web
docker compose run --rm --service-ports web
```

Hai cách đặt `--service-ports` và `--rm` trên đều hợp lệ. Các tùy chọn `run` được đặt **trước tên service**. `web` là **service name** bên trong `services` của `compose.yaml`; sau tên service là command tùy chọn sẽ chạy trong container mới.

Các tùy chọn liên quan thường dùng:

| Tùy chọn | Tác dụng | Lưu ý |
|---|---|---|
| `--service-ports` hoặc `-P` | Publish các cổng của service theo `ports` | Có thể va chạm host port với service đang chạy. |
| `--rm` | Xóa container one-off khi tiến trình kết thúc; ghi đè restart policy của service | Không tự xóa named volume hoặc container phụ thuộc. |
| `-p` / `--publish` | Publish mapping cổng **chỉ định ngay trong lệnh** | Hữu ích khi không muốn dùng host port mặc định trong service. |
| `--no-deps` | Không tự khởi động các service phụ thuộc | Chỉ dùng khi biết dependency không cần thiết hoặc đã được chuẩn bị. |
| `-T` / `--no-tty` | Không cấp pseudo-TTY | Thường dùng trong pipeline CI không có terminal tương tác. |
| `-e` / `--env` | Đặt hoặc ghi đè biến môi trường cho lần chạy | Tránh đưa secrets vào dòng lệnh có thể bị lưu lịch sử. |
| `-w` / `--workdir` | Ghi đè thư mục làm việc cho container one-off | Không sửa `working_dir` trong tệp Compose. |
| `-u` / `--user` | Ghi đè user cho lần chạy | Vẫn phải có quyền trên mount và volume. |
| `--build` | Build image trước khi tạo container | Khi image được build từ source trong cấu hình service. |

Ví dụ chạy tác vụ kiểm tra mà không cần cổng:

```bash
docker compose run --rm -T api python -m pytest
```

Câu lệnh trên là **mẫu** cho service `api` có Python/pytest đã được cài; không thể chạy nếu image không chứa ứng dụng và pytest. Trong CI, mã thoát của lệnh test có thể được dùng để đánh dấu job thành công hoặc thất bại. Với `--rm`, container sau khi chạy xong sẽ bị xóa, kể cả khi test thất bại.

**Phân biệt `-P`:** trong `docker compose run`, `-P` là `--service-ports`. Không nên suy từ ý nghĩa `docker run -P` của Docker Engine CLI (thường là publish các cổng `EXPOSE` lên cổng host ngẫu nhiên): hai lệnh khác nhau và cơ chế publish không giống nhau.

## 4. Mặc định của run: không publish ports

### 4.1. Vì sao Compose tắt publish cổng ở container one-off?

Giả sử service `web` khai báo:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
```

Khi chạy:

```bash
docker compose up -d web
```

Compose tạo/chạy service chính và yêu cầu Docker Engine bind `127.0.0.1:8080` trên **host Engine** tới cổng `80` trong container.

Nếu sau đó chỉ muốn kiểm tra một tệp bằng container tạm:

```bash
docker compose run --rm web nginx -v
```

thì việc publish cổng 8080 là **không cần thiết**. Nếu Compose mặc định publish cổng cho mọi `run`, lệnh tạm dễ bị lỗi vì container web dài hạn đã chiếm cổng. Vì vậy, **`run` mặc định không tạo mapping các cổng được khai báo trong `ports` của service**.

Điều này **không có nghĩa container one-off không có network**. Nó vẫn có thể tham gia network của project và truy cập service khác theo cấu hình mạng, nhưng cổng bên trong container **không tự được publish ra host**.

### 4.2. `ports`, `expose` và bind host là ba vấn đề khác nhau

| Khai báo hoặc hành vi | Ý nghĩa | Host có thể truy cập trực tiếp không? |
|---|---|---|
| `expose: ["8000"]` trong service | Công bố cổng nội bộ cho mục đích mô tả/kết nối trong network | Không tự publish ra host. |
| `ports: ["8080:8000"]` | Yêu cầu publish host port 8080 tới container port 8000 khi cổng được áp dụng | Có; nếu không chỉ định host IP, có thể bind các interface mặc định. |
| `ports: ["127.0.0.1:8080:8000"]` | Publish chỉ trên loopback host | Thường chỉ truy cập từ host Engine, hoặc qua giải pháp tunnel phù hợp. |
| `docker compose run web` | Tạo one-off container **không áp dụng service ports** | Không có host mapping từ `ports`. |
| `docker compose run --service-ports web` | Tạo one-off container với **service ports** | Có, nếu Docker Engine bind được port. |
| `docker compose run -p 127.0.0.1:8081:8000 web` | Tạo one-off container với mapping **chọn ngay trong lệnh** | Có qua host port 8081 nếu bind thành công. |

Trong cùng Docker network, các container thường có thể kết nối bằng cổng **container**, chẳng hạn `db:5432`, mà không cần publish cổng database ra host. Mapping cổng chủ yếu dùng khi **client ở bên ngoài network Docker** cần truy cập ứng dụng.

Các ví dụ bind `127.0.0.1` nhằm giới hạn phạm vi truy cập trên máy thực hành. Nếu Docker context trỏ tới Engine từ xa, host port nằm trên **máy chạy Engine đó**, không phải máy tính đang gõ lệnh.

## 5. Khi nào bật --service-ports?

`--service-ports` cho phép container one-off **dùng nguyên những mapping** được khai báo ở `ports` trong định nghĩa service:

```yaml
services:
  web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:8080:8000"
```

```bash
docker compose run --rm --service-ports web
```

Nếu command của service là HTTP server ở cổng container 8000, bạn có thể truy cập `http://127.0.0.1:8080` trên host Engine khi container còn chạy.

Các trường hợp nên bật:

1. Thử một phiên bản web/API trong **container mới**, chưa có service khác chiếm host port.
2. Chạy một môi trường demo ngắn hạn cần người dùng truy cập qua HTTP.
3. Chẩn đoán một service theo cấu hình mạng/port thực của Compose mà không muốn khởi động toàn bộ ứng dụng lâu dài.
4. Chạy lệnh mặc định của service để tái hiện lỗi kết nối từ máy host.

**Không cần** `--service-ports` khi chỉ chạy migration, kiểm thử đơn vị, mở shell, đọc file, cập nhật dữ liệu trong volume hoặc thực hiện một script chỉ giao tiếp với các service qua network nội bộ.

### 5.1. Xung đột cổng: trường hợp thường gặp nhất

Nếu `docker compose up -d web` đã publish `127.0.0.1:8080:8000`, thì:

```bash
docker compose run --rm --service-ports web
```

rất có thể thất bại do **cổng 8080 trên host đã được container web đang chạy sử dụng**. Hai container không thể đồng thời bind cùng host IP, giao thức và port trên cùng Engine theo cách thông thường.

Cách giải quyết theo mục tiêu:

- Muốn dùng web **đã chạy**: truy cập container đang chạy qua host port 8080, hoặc `docker compose exec web ...` để kiểm tra bên trong.
- Muốn một web **one-off** dùng đúng cổng 8080: dừng service đang chiếm cổng và xác minh cổng đã được giải phóng trước khi chạy one-off.
- Muốn chạy **hai bản song song**: dùng mapping host port khác bằng `-p` hoặc một Compose project/file override thích hợp.

### 5.2. --publish/-p cho phép chọn host port khác

Bạn có thể **không bật `--service-ports`**, thay vào đó publish cổng tường minh:

```bash
docker compose run --rm -p 127.0.0.1:8081:8000 web
```

Lệnh này publish `8081` của host tới `8000` trong one-off container, mặc dù `compose.yaml` khai báo host port 8080. Khi web có thể chạy đồng thời trên cổng 8080, one-off container có thể dùng cổng 8081.

Có thể chỉ định nhiều `-p` nếu ứng dụng cần nhiều cổng. Không cần phối hợp `-p` và `--service-ports` trong cùng ví dụ đơn giản vì làm khó hiểu mục tiêu mapping và tăng nguy cơ xung đột.

### 5.3. Truy cập host từ xa

Giả sử đang dùng Docker context `staging` trỏ đến một Engine từ xa và chạy:

```bash
docker --context staging compose run --rm --service-ports web
```

Binding `127.0.0.1:8080` nếu được hỗ trợ sẽ áp dụng trên **loopback của host staging**, không mở cổng trên loopback laptop. Khi đó, gõ `http://127.0.0.1:8080` trong trình duyệt laptop có thể không kết nối được. Cần xác định đúng host Engine, chính sách firewall và cơ chế truy cập mạng/tunnel được cho phép.

Trước khi publish cổng, xác minh **Docker context/Engine thực sự nhận lệnh** và dự án đang thao tác. Mở cổng trên host khác có thể làm service của môi trường đó bị ảnh hưởng.

## 6. --rm xóa cái gì, giữ lại cái gì?

`--rm` là một tùy chọn của **`docker compose run`**, yêu cầu Compose **tự động xóa container dùng một lần khi tiến trình của nó kết thúc**. Tùy chọn này còn ghi đè restart policy của service cho container one-off để tránh container cứ khởi động lại thay vì kết thúc.

```bash
docker compose run --rm web python --version
```

Luồng điển hình:

```mermaid
flowchart TD
    A["docker compose run --rm web COMMAND"]
    B["Đọc compose.yaml và chọn project/Engine"]
    C["Chuẩn bị image, network, volume;<br/>có thể khởi động dependency"]
    D["Tạo container one-off cho web"]
    E["Chạy COMMAND; ghi stdout/stderr"]
    F["COMMAND kết thúc với exit code"]
    G["Tự xóa container one-off"]
    H["Image, named volume,<br/>dependency, dữ liệu ngoại vi có thể còn"]
    A --> B --> C --> D --> E --> F --> G --> H
```

Phân biệt rõ:

| Đối tượng sau `run --rm` | Kết quả thông thường |
|---|---|
| Container one-off vừa tạo | **Bị xóa** khi tiến trình kết thúc. |
| Thông tin stdout/stderr đã hiển thị cho người gọi | Người gọi đã nhận được; cần lưu riêng nếu muốn giữ làm báo cáo. |
| Exit status của tiến trình | Lệnh `run` trả về trạng thái thích hợp để script/CI nhận biết thất bại. |
| Image đã pull/build | **Vẫn còn** trong kho image của Engine. |
| Named volume mount vào container | **Vẫn còn**, dữ liệu đã ghi không tự hoàn tác. |
| Bind mount tới thư mục host | File đã tạo/sửa trên host **vẫn còn**. |
| Network Compose vừa tạo | Không nhất thiết bị xóa; là tài nguyên của project. |
| Container dependency được khởi động khi chạy one-off | Không được bảo đảm tự dừng/xóa chỉ vì one-off đã bị `--rm`. |
| Secret/config nguồn trên máy chủ hoặc môi trường gọi lệnh | Không bị tự hủy bởi `--rm`. |

**Hiểu đúng hệ quả:** `--rm` là dọn **vỏ container tạm**, không phải rollback transaction database, xóa cache trong named volume hay hủy mọi tài nguyên liên quan. Một migration đã sửa database sẽ để lại thay đổi ngay cả khi container chạy migration đã biến mất.

### 6.1. Điều gì xảy ra khi tác vụ thất bại?

```bash
docker compose run --rm web sh -c 'exit 7'
```

Đây là lệnh **chủ ý thất bại** với exit code 7. `--rm` vẫn dọn container one-off khi tiến trình kết thúc. Trong Bash có thể kiểm tra mã kết thúc ngay sau đó:

```bash
echo "$?"
```

Trên PowerShell:

```powershell
$LASTEXITCODE
```

Nếu cần điều tra một container đã thất bại bằng `docker inspect` hoặc xem lại filesystem tạm, **không dùng `--rm` trong lần chạy chẩn đoán đó**, vì container đã bị xóa thì không thể inspect container này nữa. Sau khi hoàn tất, dùng `docker compose rm` để thu dọn **các container đã dừng** có liên quan và xác minh đúng project trước khi xóa.

### 6.2. So sánh --rm, compose rm và down

| Lệnh | Phạm vi | Tác động chính |
|---|---|---|
| `docker compose run --rm web <cmd>` | **Một container one-off** do lệnh vừa tạo | Tự xóa sau khi command kết thúc. |
| `docker compose rm` | Các **container service đã dừng**, bao gồm one-off tồn đọng phù hợp | Xóa container; không dùng để xóa named volume của project. |
| `docker compose down` | Tài nguyên thuộc **Compose project**/mô hình được chọn | Dừng, xóa container và network do Compose quản lý; named volume mặc định giữ lại. |
| `docker compose down -v` | Project + những volume thuộc phạm vi tùy chọn | Có thể xóa cả named volume được khai báo và anonymous volume gắn với container; **có nguy cơ mất dữ liệu**. |

`docker compose rm` hỗ trợ `-f` để không hỏi xác nhận; chỉ dùng sau khi đã xem các container cần dọn. `docker compose down` và `down -v` cần xác minh project, context và dữ liệu trước khi chạy.

## 7. Bài thực hành: nhìn thấy sự khác biệt của run, --service-ports và --rm

Ví dụ này dùng **Python HTTP server có sẵn trong image**, không cần Dockerfile hoặc source ứng dụng riêng. Nó có:

- Một service `web`.
- Một port mapping host `127.0.0.1:8080` tới container `8000`.
- Một named volume `site_data` để kiểm tra dữ liệu bền vững.
- Một lệnh one-off tạo nội dung HTML, một lần run chạy server và một lần run dọn container.

**Yêu cầu:** Docker Engine và Docker Compose V2 đang hoạt động; host port 8080 và 8081 không bị ứng dụng khác chiếm. Các lệnh dưới đây thao tác trên **Docker Engine đang được CLI chọn**. Dữ liệu ví dụ chỉ dùng cho môi trường local.

### 7.1. Chuẩn bị thư mục và compose.yaml

Tạo thư mục `compose-run-lab` và một tệp `compose.yaml` bên trong:

```yaml
name: compose-run-lab

services:
  web:
    image: python:3.12-alpine
    working_dir: /site
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - "0.0.0.0"
    ports:
      - "127.0.0.1:8080:8000"
    volumes:
      - site_data:/site

volumes:
  site_data: {}
```

Lệnh mặc định của service là chạy Python HTTP server lắng nghe cổng 8000 trong container. Bind `0.0.0.0` **bên trong container** giúp server nhận kết nối đến interface container; publish `127.0.0.1:8080:8000` chỉ mở cổng trên loopback của host Engine.

Named volume `site_data` dùng để lưu `index.html`. Việc tách dữ liệu ra khỏi container sẽ cho phép kiểm chứng chính xác phạm vi tác động của `--rm`.

Từ thư mục `compose-run-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
```

Chỉ tiếp tục khi Compose đọc cấu hình thành công và bạn xác nhận đúng Engine/host. `docker compose config --quiet` chỉ kiểm tra cấu hình, chưa khởi động container.

### 7.2. Dùng run --rm tạo một tệp rồi kết thúc

Chạy một command Python **thay cho HTTP server mặc định** của service:

```bash
docker compose run --rm web python -c "from pathlib import Path; Path('/site/index.html').write_text('Hello from Compose run!')"
```

Điều gì xảy ra?

1. Compose chọn project `compose-run-lab`.
2. Compose yêu cầu Engine chuẩn bị named volume `site_data` và tạo container one-off theo cấu hình `web`.
3. Vì bạn truyền `python -c ...` sau tên service, command đó **ghi đè command HTTP server** đã khai báo ở service.
4. One-off container ghi tệp `/site/index.html` vào named volume rồi thoát.
5. Nhờ `--rm`, **container one-off bị xóa**; volume `site_data` vẫn giữ nội dung.

Quan sát container đã dừng/tồn đọng:

```bash
docker compose ps -a
```

Nếu project chưa có container service khác, bạn thường không thấy container one-off vừa chạy vì `--rm` đã xóa nó. Việc vẫn thấy network hoặc volume là bình thường.

Đọc lại nội dung trong volume qua **một container one-off khác**:

```bash
docker compose run --rm web python -c "from pathlib import Path; print(Path('/site/index.html').read_text())"
```

Đầu ra dự kiến:

```text
Hello from Compose run!
```

Hai container one-off đã lần lượt được tạo và dọn, nhưng tệp trong **named volume chung của project** vẫn còn. Đây là minh họa trực tiếp rằng `--rm` **không xóa dữ liệu bền vững**.

### 7.3. Chạy web không có --service-ports

Thử:

```bash
docker compose run --rm web
```

Lúc này bạn không truyền command ghi đè, nên Compose chạy HTTP server mặc định của service. Tiến trình sẽ giữ container one-off đang chạy và hiển thị log ở terminal. Nhưng **host port 8080 chưa được publish**, vì đây là `run` không có `--service-ports` hoặc `-p`.

Mở **terminal thứ hai** trên host và thử:

```bash
curl http://127.0.0.1:8080/
```

Nếu không có ứng dụng khác đang nghe cổng 8080, kết nối sẽ thất bại. Đây là hành vi **mong đợi**: HTTP server hoạt động **trong container** nhưng không có mapping từ host vào container.

Để kết thúc thử nghiệm, quay lại terminal thứ nhất và nhấn **Ctrl+C**. Với `--rm`, container one-off được xóa sau khi kết thúc. Nếu quá trình được dừng bất thường, kiểm tra `docker compose ps -a` và dọn container còn sót theo nhu cầu.

### 7.4. Chạy lại cùng web với --service-ports

Tại terminal thứ nhất:

```bash
docker compose run --rm --service-ports web
```

Lần này Docker Engine tạo mapping `127.0.0.1:8080:8000` cho one-off container. Ở terminal thứ hai, chạy:

```bash
curl http://127.0.0.1:8080/
```

Nội dung HTTP dự kiến:

```text
Hello from Compose run!
```

Trên Windows PowerShell, nếu `curl` là alias `Invoke-WebRequest`, có thể hiển thị riêng body bằng:

```powershell
(Invoke-WebRequest -Uri 'http://127.0.0.1:8080/').Content
```

Sự khác biệt quan trọng giữa `7.3` và `7.4` **chỉ là lựa chọn publish cổng**, bởi nội dung volume và command server không thay đổi. Nhấn **Ctrl+C** để dừng one-off server; `--rm` tiếp tục dọn container, còn `site_data` vẫn tồn tại.

### 7.5. Chọn cổng khác bằng -p thay cho --service-ports

Không muốn dùng host port 8080? Khi chưa có one-off server khác đang giữ cổng, chạy:

```bash
docker compose run --rm -p 127.0.0.1:8081:8000 web
```

Trong terminal thứ hai:

```bash
curl http://127.0.0.1:8081/
```

Kết quả cũng là `Hello from Compose run!`. Mapping `8081:8000` được lấy từ **tham số lệnh**; nó không sửa `ports: ["127.0.0.1:8080:8000"]` trong file `compose.yaml`. Dừng bằng **Ctrl+C**.

### 7.6. Quan sát xung đột port khi service chính đang chạy

Chạy service dài hạn theo Compose:

```bash
docker compose up -d web
docker compose ps
```

Với `up -d`, mapping `127.0.0.1:8080:8000` của service **được áp dụng mặc định**. Nếu ngay lúc này chạy tiếp:

```bash
docker compose run --rm --service-ports web
```

bạn thường thấy lỗi kiểu “port is already allocated” hoặc “bind: address already in use”, vì container service chính đã chiếm host port 8080. Đây **không phải lỗi của `--rm`** mà là xung đột khi cố publish cùng địa chỉ/cổng trên Engine.

Lúc đó có hai hướng phù hợp:

```bash
docker compose exec web python --version
```

Lệnh trên chạy trong container service đang hoạt động, **không tạo container mới và không bind cổng lần nữa**; hoặc:

```bash
docker compose run --rm -p 127.0.0.1:8081:8000 web
```

Lệnh thứ hai tạo one-off server dùng host port khác. Dừng one-off server bằng **Ctrl+C** sau khi kiểm tra.

Cuối bài lab, dừng service chính:

```bash
docker compose down
```

`down` mặc định giữ lại named volume. Có thể kiểm tra:

```bash
docker volume ls --filter label=com.docker.compose.project=compose-run-lab
```

Nếu muốn **xóa luôn dữ liệu bài lab**, hãy xác nhận đúng project/Engine và chỉ khi đã sẵn sàng hủy tệp demo:

```bash
docker compose down -v
```

`down -v` **khác** `run --rm`: lệnh này có thể xóa named volume `site_data` và nội dung `index.html`. Không áp dụng thói quen `down -v` cho database thực hoặc volume chứa dữ liệu cần giữ.

## 8. Quan hệ với dependency, healthcheck và secrets

Một service chạy one-off vẫn có thể phụ thuộc vào service khác, ví dụ migration cần database:

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

  migration:
    image: your-application-image:stable
    depends_on:
      db:
        condition: service_healthy
    environment:
      DB_HOST: db
      DB_NAME: appdb
      DB_USER: app
    secrets:
      - db_password
    command: ["app-migrate", "upgrade"]

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Đây là **mẫu minh họa**, không phải lab chạy ngay: `your-application-image:stable`, lệnh `app-migrate` và cách ứng dụng đọc secret phải được thay bằng image/script thực tế. Với PostgreSQL, file mật khẩu dùng ở bước khởi tạo cần được cấp và bảo vệ theo quy trình phù hợp.

Trong kịch bản này:

```bash
docker compose run --rm migration
```

Compose tạo container one-off cho `migration`. Theo cấu hình phụ thuộc, Compose **có thể khởi động database** cần thiết trước khi chạy migration. Khi migration kết thúc, `--rm` chỉ dọn container migration; **database đã được khởi động, named volume và thay đổi schema/data có thể còn nguyên**. Healthcheck/`depends_on` giúp điều phối startup; ứng dụng migration vẫn cần timeout, retry và xử lý lỗi thực tế.

Nếu biết dependency đã sẵn sàng hoặc tác vụ thật sự không cần các dịch vụ phụ thuộc:

```bash
docker compose run --rm --no-deps migration
```

`--no-deps` bỏ bước tự khởi động dependencies; nó **không biến một lệnh cần database thành lệnh không cần database**. Sử dụng sai có thể khiến migration lỗi kết nối.

Với task này, thường **không cần `--service-ports`**, vì migration chỉ kết nối tới database qua network nội bộ. Việc publish cổng của service migration không mang lại ích lợi và còn có thể gây xung đột host port.

**Secrets và dữ liệu:** `--rm` xóa container nhưng không tự thu hồi các secret đã lộ trong log hoặc hoàn tác thao tác với database. Hãy tránh in secret lên stdout, phân quyền các tệp nguồn và dùng cơ chế secret manager phù hợp khi triển khai thực tế.

## 9. Cách dùng trong CI và kiểm thử tích hợp

`docker compose run --rm` phù hợp khi một pipeline cần khởi tạo môi trường, chạy test rồi thu dọn container chạy test.

Ví dụ quy trình **mẫu** với service `tests` đã có sẵn công cụ kiểm thử:

```bash
docker compose config --quiet
docker compose up -d --wait db
docker compose run --rm -T tests pytest -q
```

- `config --quiet` kiểm tra mô hình trước khi dùng Engine.
- `up -d --wait db` yêu cầu service database được khởi động và đợi trạng thái running/healthy tùy cấu hình, trong các phiên bản Compose hỗ trợ `--wait`.
- `run --rm -T tests pytest -q` tạo container test tạm, không publish cổng service và không yêu cầu TTY tương tác.
- Lệnh test báo mã thoát để pipeline quyết định kết quả; container one-off không tích lũy sau mỗi lượt chạy.
- Pipeline còn phải chủ động dọn dependency và volume test theo chính sách dữ liệu. Không dùng `--rm` như thể nó đã cleanup mọi thứ.

Trong bài học này, không có image `tests` cụ thể; chuỗi lệnh trên chỉ có thể chạy sau khi đã định nghĩa service `tests` cùng image chứa `pytest` và cấu hình kết nối tới database.

Nếu test có lỗi và cần giữ container để điều tra, chạy một lượt **không có `--rm`**, lưu stdout/stderr, kiểm tra container đã dừng rồi dọn bằng `docker compose rm` sau khi thu thập thông tin. Không nên dựa duy nhất vào log của một container đã bị tự động xóa.

### Khuyến nghị khi có nhiều job chạy đồng thời

- Đặt project name riêng cho mỗi job, ví dụ `docker compose -p ci_1042 ...`, để tách container/network/volume.
- Không publish host port trùng nhau khi các job cùng dùng một Docker Engine. Nếu test chạy trong Compose network, ưu tiên cổng container nội bộ.
- Dùng `--rm` cho container thực thi test, nhưng vẫn phải quản lý lifecycle của database/cache/volume riêng.
- Xác minh Docker context/Engine trước lệnh `up` hoặc `down` vì cùng tên project trên Engine khác nhau là các stack khác nhau.
- Cân nhắc trích xuất báo cáo test ra artifact hoặc volume/bind mount **trước khi container được dọn**; file chỉ nằm trong writable layer của container sẽ biến mất khi container bị xóa.

## 10. Những lỗi thường gặp và hướng chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra và xử lý |
|---|---|---|
| `docker compose run web` đang chạy nhưng `localhost:8080` không kết nối | `run` mặc định **không publish service ports** | Thêm `--service-ports` hoặc `-p` nếu thật sự cần host access. |
| `run --service-ports` báo “port already allocated” | Host IP/port đã được `up` hoặc chương trình khác chiếm | `docker compose ps`, `docker ps`; dừng bên đang chiếm hoặc chọn host port khác. |
| `run --service-ports` chạy nhưng không thấy HTTP | Server không bind đúng cổng/container IP, hoặc command đã bị ghi đè | Kiểm tra `command`, `docker compose logs` nếu còn container, hoặc stdout của `run`; xác minh port trong container. |
| `--rm` đã chạy mà network/volume vẫn còn | `--rm` chỉ xóa container one-off | Phân biệt tài nguyên project; quyết định cleanup riêng theo nhu cầu. |
| Database có dữ liệu dù container migration đã bị xóa | Migration ghi vào database/named volume | Hành vi bình thường; `--rm` không rollback dữ liệu. |
| One-off kết thúc nhanh mà không thể inspect | Có `--rm` | Bỏ `--rm` trong lần chạy debug; thu log/exit code và dọn container đã dừng sau đó. |
| Chạy `run` khiến database được khởi động ngoài dự kiến | Service có dependency | Kiểm tra `depends_on`; chỉ dùng `--no-deps` khi biết dependency không cần tự khởi động. |
| Host port 8080 đúng nhưng browser laptop không thấy ứng dụng | Docker Engine nằm trên máy từ xa | Kiểm tra `docker context show`, `docker info`, host IP/firewall/tunnel được cấp quyền. |
| CI treo khi chờ tương tác | Pseudo-TTY/STDIN và lệnh chạy không phù hợp với job | Dùng `-T` và command chạy không tương tác; xác minh lệnh test tự kết thúc. |
| Container one-off bị xóa dù service có `restart: always` | `--rm` ghi đè restart policy trong lần chạy đó | Đây là hành vi mong đợi của container one-off. |

### Chuỗi kiểm tra ngắn trước khi chạy

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
```

Nếu cần xem port mapping của service **đang chạy bằng up**:

```bash
docker compose port web 8000
```

Lệnh `port` ở đây dùng để kiểm tra port đã publish của service `web`, giả sử service đã được tạo và có mapping. Với container one-off, nên quan sát trực tiếp output của lần `run` và danh sách container/port trong lúc nó còn hoạt động; container bị `--rm` xóa sẽ không còn metadata để truy vấn sau khi thoát.

## 11. Bảng quyết định chọn lệnh

| Nhu cầu thực tế | Cách thực hiện | Vì sao |
|---|---|---|
| Chạy web/API dài hạn với cổng đã khai báo | `docker compose up -d web` | Vận hành service chính và publish ports. |
| Chạy script đơn lẻ, không cần truy cập từ host | `docker compose run --rm web <cmd>` | Không mở cổng, tự dọn container sau khi kết thúc. |
| Thử web trong container one-off trên host port của service | `docker compose run --rm --service-ports web` | Áp dụng toàn bộ service port mappings khi chạy. |
| Thử web one-off trên host port riêng 8081 | `docker compose run --rm -p 127.0.0.1:8081:8000 web` | Chọn mapping tường minh cho lần thử. |
| Chạy test trong CI không có TTY | `docker compose run --rm -T tests <cmd>` | Tự dọn container và không yêu cầu terminal tương tác. |
| Chạy lệnh trong web đang hoạt động | `docker compose exec web <cmd>` | Không tạo container hoặc publish cổng mới. |
| Debug one-off thất bại, cần inspect container sau khi thoát | `docker compose run web <cmd>` | Không tự xóa; cần dọn container về sau. |
| Chỉ muốn dọn container one-off đã dừng còn sót | `docker compose rm` | Xem danh sách trước khi chấp nhận xóa. |
| Kết thúc toàn bộ stack, giữ named volume | `docker compose down` | Dọn container/network thuộc project, giữ dữ liệu volume mặc định. |
| Hủy luôn dữ liệu lab có chủ đích | `docker compose down -v` | Có thể xóa named volume; không dùng cho dữ liệu cần giữ. |

## 12. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Một service có `ports: ["127.0.0.1:8080:8000"]`. Bạn chạy:

```bash
docker compose run --rm web
```

HTTP server trong container chạy bình thường nhưng truy cập `localhost:8080` thất bại. Vì sao? Sửa lệnh thế nào?

**Đáp án:** `run` mặc định không publish các mapping ở `ports`. Nếu cần dùng đúng port của service, chạy `docker compose run --rm --service-ports web` với điều kiện host port còn trống; hoặc chọn một port khác bằng `-p`.

**Câu 2.** Một service web chính đang chạy bằng `docker compose up -d web` và dùng host port 8080. Bạn muốn tạo web one-off **cùng lúc** trên cổng 8081. Lệnh nào phù hợp?

**Đáp án:**

```bash
docker compose run --rm -p 127.0.0.1:8081:8000 web
```

Lệnh này cho phép one-off publish cổng riêng, tránh chiếm lại host port 8080 của service chính.

**Câu 3.** Bạn chạy `docker compose run --rm worker python generate_report.py`. Script ghi `report.csv` vào named volume rồi kết thúc. File có bị xóa theo container không?

**Đáp án:** **Không**, nếu file thực sự được lưu trong named volume. Container one-off bị xóa, còn dữ liệu trong named volume vẫn tồn tại cho các lần chạy/container khác của project. File chỉ ghi trong writable layer riêng của container, không gắn volume hoặc bind mount, sẽ không được giữ sau khi container bị xóa.

**Câu 4.** Vì sao một lần chạy migration bằng `docker compose run --rm migration` vẫn có thể để lại container PostgreSQL đang chạy?

**Đáp án:** Compose có thể khởi động dependency của `migration`. `--rm` chỉ dọn container one-off của lệnh run, không bảo đảm dừng/xóa dependency. Database và volume cần được quản lý bằng quy trình riêng, sau khi xác minh đúng project.

**Câu 5.** Một test one-off exit code 1. Dùng `--rm` có khiến pipeline hiểu test đã thành công hoặc bỏ qua lỗi không?

**Đáp án:** **Không.** `--rm` điều khiển dọn container; mã thoát của tiến trình vẫn được lệnh `run` phản ánh để CI biết test thất bại. Cần kiểm tra mã thoát hoặc cơ chế đánh giá exit status của runner, đồng thời lưu log/báo cáo trước khi dọn container.

**Câu 6.** Hai câu lệnh này khác nhau thế nào?

```bash
docker compose run --rm --service-ports web
docker compose run --rm -p 127.0.0.1:8081:8000 web
```

**Đáp án:** Lệnh đầu áp dụng **tất cả** mapping port được khai báo ở service `web`; lệnh sau publish **mapping do người gọi chỉ định** từ host 8081 vào container 8000. Cả hai tạo one-off container và tự xóa nó khi kết thúc.

---

## 13. Tài liệu tham khảo

- [Docker Docs — `docker compose run`](https://docs.docker.com/reference/cli/docker/compose/run/) — cú pháp, hành vi không publish ports mặc định, `--service-ports`, `-p`, `--rm` và `--no-deps`.
- [Docker Docs — Compose CLI FAQ](https://docs.docker.com/compose/support-and-feedback/faq/) — khác biệt giữa `up`, `run` và `start`.
- [Docker Docs — `docker compose rm`](https://docs.docker.com/reference/cli/docker/compose/rm/) — thu dọn stopped service containers và one-off containers còn sót.
- [Docker Docs — `docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/) — phạm vi dọn project và lựa chọn xóa volume.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/) — kết nối giữa container, hostname service và port publishing.

**Ghi nhớ:** `docker compose run` tạo container **one-off** và **không publish service ports mặc định**. Thêm `--service-ports` khi cần sử dụng mapping trong `compose.yaml`; dùng `-p` khi cần host port riêng. Thêm `--rm` để tự dọn container khi tác vụ kết thúc, nhưng luôn nhớ **named volume, dependency và dữ liệu đã ghi vẫn có thể tồn tại**. Đây là cách sử dụng Compose rõ ràng và có kiểm soát trong môi trường phát triển, kiểm thử tích hợp và vận hành tác vụ ngắn hạn.
