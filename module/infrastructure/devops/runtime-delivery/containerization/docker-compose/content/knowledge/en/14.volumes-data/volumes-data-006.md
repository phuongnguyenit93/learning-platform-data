# Đánh giá nội dung ban đầu khi gắn volume vào đường dẫn trong image

## 1. Câu hỏi cốt lõi: dữ liệu nào xuất hiện sau khi mount?

Giả sử một Docker image đã có sẵn file `/opt/app/seed/version.txt` với nội dung `v1`. Trong Docker Compose, bạn khai báo:

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - app_data:/opt/app/seed

volumes:
  app_data:
```

Khi container được tạo, bạn sẽ nhìn thấy file `version.txt` với nội dung `v1`, một thư mục trống, hay dữ liệu đã được ghi từ lần chạy trước?

**Câu trả lời phụ thuộc vào loại mount và trạng thái dữ liệu của nguồn mount:**

- Với **named volume đang rỗng**, Docker thông thường **sao chép nội dung có sẵn tại đường dẫn đích trong filesystem của container vào volume khi mount lần đầu**, trừ khi bạn tắt hành vi này bằng `nocopy`.
- Với **named volume đã có dữ liệu**, dữ liệu trong volume được hiển thị tại đường dẫn mount; nội dung ở cùng đường dẫn trong image bị **che khuất**. Docker không tự ghi đè dữ liệu cũ bằng file mới từ image.
- Với **bind mount** từ thư mục host, nội dung của thư mục host được hiển thị; nội dung tại cùng đường dẫn trong image bị **che khuất**, kể cả khi thư mục host đang trống. Không có cơ chế tự sao chép file image sang thư mục host như mặc định của empty named volume.
- Với **volume rỗng nhưng `nocopy: true`**, Docker **không** sao chép nội dung có sẵn trong image vào volume; đường dẫn đích có thể hiện ra trống.

Phân biệt bốn tình huống này là mục tiêu của bài thuộc chương **Volume và dữ liệu** trong module **DEVOPS_DOCKER_COMPOSE**. Bạn sẽ thực hành dựng stack có thể tái tạo, đối chiếu image với dữ liệu bền vững, phân tích dữ liệu cũ khi nâng cấp image, và biết cách tránh xóa nhầm dữ liệu hoặc làm lộ secrets.

Sau bài này, bạn cần làm được năm việc:

1. Dự đoán nội dung tại một đường dẫn trước và sau khi gắn named volume, bind mount hoặc volume có `nocopy`.
2. Giải thích chính xác **copy-up/initial population** so với **mount che khuất filesystem của image**.
3. Chứng minh bằng thực nghiệm rằng rebuild image **không tự cập nhật** nội dung trong named volume đã có dữ liệu.
4. Phân biệt dữ liệu được **Docker sao chép khi mount** với dữ liệu được **entrypoint hoặc ứng dụng khởi tạo khi chạy**.
5. Quyết định cách giữ dữ liệu, migration, backup và dọn volume cho dev, kiểm thử tích hợp hoặc triển khai một máy chủ.

> **Lưu ý:** Ví dụ dùng Docker Compose V2. Các image, project, đường dẫn và volume của lab chỉ dành cho thử nghiệm. Không chạy `down --volumes` hoặc xóa volume trên hệ thống có dữ liệu thật khi chưa xác nhận backup.

## 2. Bốn kết quả có thể xảy ra tại cùng một đường dẫn

Giả sử image `demo-image:v1` có:

```text
Filesystem của image
└── /opt/app/seed/
    ├── version.txt        # "from-image=v1"
    └── settings.conf      # "default-config=on"
```

Khi mount volume vào chính `/opt/app/seed`, kết quả cần dự đoán:

| Loại nguồn mount | Trạng thái nguồn trước khi mount | Có copy file từ image vào nguồn? | Nội dung container nhìn thấy tại `/opt/app/seed` |
| --- | --- | --- | --- |
| Named volume | **Rỗng**, mặc định | **Có**, Docker có thể copy nội dung sẵn có tại đích vào volume | `version.txt`, `settings.conf` từ image ở lần populate |
| Named volume | **Đã có dữ liệu** | **Không thực hiện copy-up mới** | Nội dung của volume; file cùng đường dẫn trong image bị che |
| Named volume | Rỗng, `nocopy: true` | **Không** | Rỗng hoặc dữ liệu do ứng dụng viết sau khi start |
| Bind mount | Thư mục host rỗng | **Không** | Thư mục trống từ host; file có trong image bị che |
| Bind mount | Thư mục host có file | **Không** | File của host; file image cùng đường dẫn bị che |
| Không mount gì | — | Không cần copy | Nội dung đã được đóng vào image, trừ thay đổi phát sinh trên writable layer của container |

**Điểm tinh tế:** Docker có hành vi *populate* đối với **volume trống**, không phải một quy tắc “mọi mount đều tự lấy file từ image”. Ngoài ra, việc copy-up diễn ra ở thời điểm **tạo container và gắn volume đủ điều kiện**, chứ không phải ở mọi lần ứng dụng khởi động hoặc mỗi khi image thay đổi.

### Sơ đồ trực quan

```mermaid
flowchart TD
    A["Image có /opt/app/seed/version.txt = v1"] --> B{"Mount gì vào /opt/app/seed?"}
    B -->|Không mount| C["Đọc file v1 trong image"]
    B -->|Named volume trống| D{"nocopy?"}
    D -->|false mặc định| E["Copy nội dung image sang volume<br/>Container đọc v1 từ volume"]
    D -->|true| F["Không copy<br/>Container thấy volume rỗng"]
    B -->|Named volume đã có dữ liệu| G["Giữ nội dung volume<br/>Che dữ liệu image"]
    B -->|Bind mount| H["Hiển thị dữ liệu host<br/>Che dữ liệu image"]
```

Ở nhánh named volume, sau khi Docker populate, `version.txt` đã **nằm trong volume**; đó không còn là việc container đang trực tiếp đọc file từ layer image tại đường dẫn bị mount. Khác biệt này giải thích nhiều sự cố “image đã update nhưng file vẫn cũ”.

## 3. Vì sao mount có thể che nội dung image?

Một container được tạo từ image có filesystem gồm những file đã được build và các lớp thay đổi runtime. Khi mount một nguồn lên đường dẫn `/opt/app/seed`, Docker trình bày **filesystem của nguồn mount tại vị trí đó**.

Tưởng tượng đặt một tấm bảng lên trang giấy: phần chữ dưới bảng chưa bị xóa nhưng **không nhìn thấy từ cùng đường dẫn** khi bảng còn ở đó. Với bind mount hoặc volume không được populate, đây là cách dễ hiểu nhất để hình dung hành vi.

Ví dụ image có:

```text
/opt/app/
├── binary
└── seed/
    ├── version.txt
    └── settings.conf
```

Bạn bind mount thư mục host trống vào `/opt/app/seed`. Khi container chạy:

- `/opt/app/binary` vẫn nhìn thấy vì **nằm ngoài đường dẫn mount**.
- `/opt/app/seed/version.txt` không nhìn thấy vì **đã bị nội dung thư mục host che**.
- Nếu ứng dụng tìm `/opt/app/seed/settings.conf` khi khởi động, nó có thể báo thiếu file dù Dockerfile đã `COPY` file đó vào image.

Việc đổi tên container, đổi `hostname` hoặc thêm `expose` không xử lý được lỗi này. Phải xem **`volumes`, nguồn mount và đường dẫn đích**.

### File trong image có bị xóa khỏi image không?

**Không.** Mount che đường dẫn trong container đang chạy; nó không sửa image đã build. Bạn có thể chạy một **container khác từ cùng image nhưng không gắn volume** để nhìn nội dung file ban đầu. Trong lab, chúng ta sẽ kiểm tra theo cách đó.

### Đường dẫn đích phải được chọn cẩn thận

Gắn volume vào đúng thư mục chứa toàn bộ ứng dụng như `/app` có thể vô tình che cả executable, thư viện hoặc cấu hình bắt buộc. Với ứng dụng thật, nên phân tách:

```text
/opt/app/bin/          # Binary/asset bất biến từ image
/opt/app/config/       # Cấu hình mặc định; có thể được override có chủ đích
/var/lib/myapp/        # Dữ liệu runtime cần tồn tại bền vững
```

Nếu ứng dụng yêu cầu “mẫu cấu hình từ image rồi cho phép chỉnh sửa bền vững”, hãy thiết kế cơ chế populate/migrate rõ ràng thay vì dựa vào thao tác mount không được kiểm chứng.

## 4. Named volume trống: Docker sao chép những gì và khi nào?

### 4.1. Cơ chế initial population (copy-up)

Khi Docker tạo container với **volume đang rỗng** gắn tới một đường dẫn **đã có file hoặc thư mục trong container**, Docker thông thường sao chép nội dung hiện có tại đích vào volume, trừ khi cấu hình yêu cầu `nocopy`.

Ví dụ:

```yaml
services:
  app:
    image: demo-image:v1
    volumes:
      - app_seed:/opt/app/seed

volumes:
  app_seed:
```

Nếu `app_seed` chưa tồn tại, Compose yêu cầu Docker tạo named volume đó. Khi container được tạo và gắn volume:

1. Docker nhìn thấy đường dẫn `/opt/app/seed` với nội dung có sẵn từ filesystem container/image.
2. Nguồn volume trống và không bật `nocopy`.
3. Docker populate dữ liệu ban đầu vào volume.
4. Container nhìn thấy dữ liệu **qua volume mount** ở cùng đường dẫn.

Tên thực của named volume thường gồm prefix project, ví dụ project `seed-lab` + key `seed_data` thành `seed-lab_seed_data`. Nếu cấu hình dùng `name:` cố định hoặc `external: true` thì tên và vòng đời khác; không được suy ra mọi volume luôn tách theo project.

### 4.2. Volume trống không nhất thiết là volume vừa được tạo

Điều kiện quan trọng là **volume trống tại thời điểm mount**, không chỉ tuổi của volume. Một named volume đã tồn tại nhưng được làm rỗng hoàn toàn cũng có thể được populate khi gắn vào đường dẫn chứa dữ liệu trong container mới, nếu không dùng `nocopy`.

Do đó, đừng mô tả quy tắc một cách quá đơn giản rằng “chỉ lần đầu tạo volume mới copy”. Hãy kiểm tra **nội dung volume và tùy chọn mount thực tế**.

### 4.3. Dữ liệu được sinh sau khi container chạy là chuyện khác

Nếu đường dẫn đích trong image vốn rỗng, Docker không có file ban đầu nào để sao chép. Sau đó entrypoint hoặc tiến trình ứng dụng có thể tạo file mới tại đường dẫn được mount; các file ấy được ghi **trực tiếp vào volume**.

Hai quá trình phải phân biệt:

| Quá trình | Khi nào xảy ra? | Ai thực hiện? |
| --- | --- | --- |
| Docker populate volume rỗng | Khi tạo container và gắn volume đủ điều kiện | Docker Engine |
| Entrypoint tạo cấu hình/db lần đầu | Khi tiến trình khởi động và logic ứng dụng quyết định | Script entrypoint hoặc chương trình |
| Migration/schema update | Khi job migration được chạy | Công cụ migration/ứng dụng |
| Ghi dữ liệu người dùng | Trong quá trình xử lý request | Ứng dụng trong container |

Một volume có sẵn file từ image không đồng nghĩa database đã initialize xong, dữ liệu đã migrate thành công hoặc healthcheck đã đạt `healthy`.

## 5. Volume không rỗng: không cập nhật file chỉ vì image mới

Giả sử ở lượt chạy đầu, image `v1` tạo file:

```text
/opt/app/seed/version.txt = from-image=v1
```

Docker đã populate file đó vào `app_seed`. Sau đó bạn build image mới `v2` với:

```text
/opt/app/seed/version.txt = from-image=v2
/opt/app/seed/new-default.conf = enabled
```

Khi tạo lại container **vẫn gắn cùng named volume có dữ liệu**:

- `/opt/app/seed/version.txt` trong container **vẫn có thể là `from-image=v1`**, vì volume chứa bản sao cũ.
- `new-default.conf` chỉ có ở image `v2` cũng **có thể không xuất hiện** trong container qua đường dẫn đã mount, bởi Docker không tự trộn file mới vào volume đã có dữ liệu.
- File người dùng đã ghi trong volume tiếp tục tồn tại, miễn là volume không bị xóa và ứng dụng không ghi đè nó.

**Kết luận:** Nâng cấp image **không phải** thao tác cập nhật dữ liệu đã được mount. Nếu cần thay đổi format/schema/default files trong volume, phải có chiến lược migration, đồng bộ có điều kiện hoặc bootstrap idempotent có chủ đích.

### Tại sao đây vừa là ưu điểm vừa là rủi ro?

Ưu điểm: người dùng có thể giữ trạng thái, tệp upload, dữ liệu database hoặc cấu hình được chỉnh riêng qua những lần container bị tạo lại. Rủi ro: dữ liệu “mặc định” được copy từ image cũ có thể trở nên **lỗi thời** hoặc **không tương thích** với ứng dụng trong image mới.

Vì vậy, đừng sửa lỗi “file trong volume cũ” bằng cách xóa volume ngay. Việc xóa có thể đồng thời xóa dữ liệu thật mà người dùng cần giữ.

## 6. `nocopy`: tắt copy-up của volume rỗng

Với Compose, có thể dùng cú pháp dài cho volume để bật `nocopy`:

```yaml
services:
  app:
    image: demo-image:v1
    volumes:
      - type: volume
        source: clean_data
        target: /opt/app/seed
        volume:
          nocopy: true

volumes:
  clean_data:
```

Ý nghĩa:

- `type: volume`: nguồn là Docker volume, không phải bind mount.
- `source: clean_data`: key volume ở cấp Compose project.
- `target: /opt/app/seed`: đường dẫn trong container.
- `volume.nocopy: true`: không sao chép file đã có tại đường dẫn đích trong image/container vào volume rỗng.

Nếu `clean_data` đang trống, container không tự nhìn thấy `/opt/app/seed/version.txt` từ image tại đường dẫn đã mount. Ứng dụng cần tự chuẩn bị dữ liệu trong volume, hoặc bạn phải seed/migrate bằng bước riêng.

**`nocopy` không xóa dữ liệu sẵn có.** Nếu volume đã chứa file, mount vẫn hiển thị file đó. Tùy chọn này chỉ điều khiển hành vi tự sao chép dữ liệu ban đầu vào volume; nó không phải lệnh reset hay cơ chế ngăn ứng dụng ghi.

Khi nào cân nhắc `nocopy`?

- Thư mục trong image có file mẫu nhưng bạn **không muốn** chúng được sao chép ngầm vào dữ liệu runtime.
- Bạn dùng một quy trình seed/migration riêng, có version và kiểm tra lỗi rõ ràng.
- Thư mục chứa dữ liệu lớn, và việc copy mặc định không phù hợp với thiết kế.

Không nên bật `nocopy` bừa bãi nếu ứng dụng đang **trông chờ** file mặc định có sẵn tại mount target. Hãy kiểm tra trên volume **mới** và dữ liệu **cũ** trước khi triển khai.

## 7. Bind mount: nội dung của host che nội dung image

Ví dụ:

```yaml
services:
  app:
    image: demo-image:v1
    volumes:
      - type: bind
        source: ./host-data
        target: /opt/app/seed
```

Khi `./host-data` là thư mục rỗng trên máy host, container nhìn thấy **thư mục rỗng** ở `/opt/app/seed`. Docker không tự copy `version.txt` của image sang `./host-data`. Nếu thư mục host có file `version.txt` riêng, nội dung file từ host sẽ xuất hiện tại đường dẫn đích.

Một số khác biệt quan trọng với named volume:

| Tiêu chí | Named volume | Bind mount |
| --- | --- | --- |
| Dữ liệu nguồn nằm ở đâu? | Do Docker quản lý trong volume store của Engine | Tại đường dẫn chỉ định của host |
| Nguồn rỗng, đích trong image có file | Docker mặc định có thể **populate** dữ liệu từ đích | Nội dung image bị **che**, không tự populate |
| Di chuyển project sang máy khác | Cần backup/restore hoặc cách chuyển volume | Phải chuẩn bị đường dẫn và dữ liệu host tương ứng |
| Phụ thuộc đường dẫn máy chủ | Ít hơn ở khai báo Compose | Cao hơn, nhất là đường dẫn tương đối và quyền file |
| Thích hợp | Database/state, cache cần bền vững, dữ liệu ứng dụng | Source code dev, file cấu hình host, thư mục chia sẻ có chủ đích |

Với cú pháp ngắn bind mount, một số trường hợp Compose/Docker có thể tạo đường dẫn host còn thiếu dưới dạng directory. Cú pháp dài cho phép kiểm soát hành vi tạo đường dẫn như `bind.create_host_path` nếu được hỗ trợ. **Nên chủ động tạo/kiểm tra đường dẫn host trước**, đặc biệt khi mount file cấu hình, để tránh container thấy một thư mục thay cho file mong đợi.

### Rủi ro khi bind mount toàn bộ mã ứng dụng

Trong development, một cấu hình như:

```yaml
services:
  web:
    build: .
    volumes:
      - ./:/app
```

giúp mã nguồn host hiện diện trong container. Nhưng nó cũng có thể **che** các file đã được image build vào `/app`, chẳng hạn dependency, bundle hoặc binary. Nếu thiếu `node_modules`, `dist` hoặc tệp cấu hình, nguyên nhân đôi khi là bind mount, không phải Dockerfile không chạy.

Không có quy tắc rằng **mọi** thư mục build artifact đều nên được mount. Thiết kế đường dẫn image, bind mount và named volume theo từng loại dữ liệu.

## 8. Lab: quan sát copy-up, dữ liệu cũ, `nocopy` và bind mount

Lab được tổ chức để **không cần database** và tránh biến động bởi entrypoint khởi tạo phức tạp. Bạn sẽ tạo image Alpine với hai file mẫu, dùng named volume để quan sát, build lại image `v2` rồi xác minh dữ liệu cũ vẫn được giữ.

### 8.1. Yêu cầu và phạm vi

- Docker Engine đang chạy và Docker Compose V2 hoạt động.
- Có thể tải `alpine:3.20` khi build lần đầu.
- Dùng **thư mục thực hành mới**, ví dụ `compose-volume-seed-lab/`.
- Các command chỉ dùng project `seed-lab`. Không sử dụng tên volume hoặc container của ứng dụng đang vận hành.
- Không cần publish cổng host; phần lớn phép thử diễn ra qua `docker compose exec`.

### 8.2. Tạo `Dockerfile` — hai file mẫu được đóng vào image

```dockerfile
FROM alpine:3.20

ARG SEED_VERSION=v1

RUN mkdir -p /opt/app/seed \
    && printf 'from-image=%s\n' "$SEED_VERSION" > /opt/app/seed/version.txt \
    && printf 'default-config=on\n' > /opt/app/seed/settings.conf

WORKDIR /opt/app
CMD ["sh", "-c", "while :; do sleep 3600; done"]
```

Khi image build với `SEED_VERSION=v1`:

```text
/opt/app/seed/version.txt    → from-image=v1
/opt/app/seed/settings.conf  → default-config=on
```

`CMD` chỉ giữ container chạy để bạn có thể dùng `exec`; đây không phải một ứng dụng production. Không khai báo `VOLUME` trong Dockerfile, để Compose kiểm soát chính xác mount được dùng trong từng phép thử.

### 8.3. Tạo `compose.yaml` — gắn named volume mặc định

```yaml
services:
  app:
    build:
      context: .
      args:
        SEED_VERSION: v1
    image: compose-volume-seed:lab
    volumes:
      - seed_data:/opt/app/seed

volumes:
  seed_data:
```

Cấu hình:

- Build image local `compose-volume-seed:lab` từ Dockerfile, với `ARG SEED_VERSION=v1`.
- Gắn named volume `seed_data` vào **đúng thư mục đã có hai file trong image**.
- Không khai báo `nocopy`, tức để Docker dùng hành vi populate mặc định khi volume trống.
- Dùng project name từ `-p seed-lab`; volume thực tế thường được đặt tên `seed-lab_seed_data`.

### 8.4. Lần A — named volume trống nhận dữ liệu ban đầu

Trong thư mục chứa hai file:

```bash
docker compose -p seed-lab config --quiet
docker compose -p seed-lab build app
docker compose -p seed-lab up -d --no-build app

docker compose -p seed-lab ps
docker compose -p seed-lab exec -T app ls -la /opt/app/seed
docker compose -p seed-lab exec -T app cat /opt/app/seed/version.txt
docker compose -p seed-lab exec -T app cat /opt/app/seed/settings.conf
```

Nếu `seed_data` chưa tồn tại, Compose tạo nó khi dựng service. Kết quả lần đầu **dự kiến**:

```text
from-image=v1
default-config=on
```

Kiểm tra volume đã được Compose tạo:

```bash
docker volume ls --filter label=com.docker.compose.project=seed-lab
docker volume inspect seed-lab_seed_data
```

Lệnh `docker volume inspect` trả metadata như tên, driver và mountpoint; nó **không** tự in nội dung của file `version.txt`. Nếu cấu hình có tên volume tùy chỉnh, đừng dùng cứng `seed-lab_seed_data` mà hãy đọc tên thật từ Compose/Docker.

**Tại sao file xuất hiện?** Không phải vì Docker bỏ qua volume. Ngược lại, Docker **đã sao chép** dữ liệu đầu tiên vào named volume trống, rồi container thấy file thông qua mount volume.

### 8.5. Ghi dữ liệu mới vào volume, sau đó tạo lại container

Ghi một file do “người dùng” tạo trong lab:

```bash
docker compose -p seed-lab exec -T app \
  sh -c 'printf "written-at-runtime\n" > /opt/app/seed/user-state.txt'

docker compose -p seed-lab exec -T app cat /opt/app/seed/user-state.txt
```

Giá trị mong đợi: `written-at-runtime`. File nằm trong **volume**, không chỉ trong writable layer của container.

Dừng và gỡ container/network nhưng **giữ named volume**:

```bash
docker compose -p seed-lab down

# Cùng project name và cùng Compose file
docker compose -p seed-lab up -d --no-build app
docker compose -p seed-lab exec -T app cat /opt/app/seed/version.txt
docker compose -p seed-lab exec -T app cat /opt/app/seed/user-state.txt
```

Kết quả dự kiến: `from-image=v1` và `written-at-runtime` vẫn xuất hiện. `down` thông thường **không xóa named volume**; khi dựng container mới, volume đã có dữ liệu nên Docker không cần copy lại từ image.

Chú ý, lệnh `docker compose restart app` **không tạo container mới** và không làm volume bị reset. Để chứng minh persistence, thao tác `down` rồi `up` ở trên rõ ràng hơn.

### 8.6. Lần B — build image v2 nhưng volume vẫn giữ nội dung v1

Tạo file override **`compose.v2.yaml`**:

```yaml
services:
  app:
    build:
      args:
        SEED_VERSION: v2
```

Sau đó build image mới và áp dụng:

```bash
docker compose -p seed-lab \
  -f compose.yaml -f compose.v2.yaml build app

docker compose -p seed-lab \
  -f compose.yaml -f compose.v2.yaml up -d --no-build app

docker compose -p seed-lab \
  -f compose.yaml -f compose.v2.yaml exec -T app cat /opt/app/seed/version.txt

docker compose -p seed-lab \
  -f compose.yaml -f compose.v2.yaml exec -T app cat /opt/app/seed/user-state.txt
```

Nếu volume đã có dữ liệu từ lần A, kết quả **trong container đang mount volume** vẫn dự kiến:

```text
from-image=v1
written-at-runtime
```

Tại sao không phải `v2`? Image mới chứa file `version.txt` phiên bản mới, nhưng khi container gắn **cùng volume đã có dữ liệu**, nội dung volume vẫn được ưu tiên hiển thị. Docker không tự ghi đè volume bằng file đã thay đổi trong image.

Để chứng minh image **thật sự đã là v2**, chạy **container one-off không gắn volume** từ image vừa build:

```bash
docker run --rm --entrypoint cat \
  compose-volume-seed:lab /opt/app/seed/version.txt
```

Kết quả mong đợi:

```text
from-image=v2
```

**Hai phép đọc đối lập này là trọng tâm của bài:**

| Đường đọc | Image đang dùng | Có volume mount tại `/opt/app/seed`? | Kết quả |
| --- | --- | --- | --- |
| `docker compose exec app cat ...` | Image v2 | Có, volume `seed_data` đã có dữ liệu | `from-image=v1` |
| `docker run --rm --entrypoint cat ...` | Image v2 | **Không** | `from-image=v2` |

Việc một container báo `v1` **không đủ kết luận** rằng lệnh build v2 thất bại. Cần kiểm tra xem đường dẫn đang đọc thuộc image hay volume.

### 8.7. Lần C — mount volume trống với `nocopy: true`

Tạo file **`compose.nocopy.yaml`**:

```yaml
services:
  no-copy:
    profiles: ["nocopy"]
    image: compose-volume-seed:lab
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    volumes:
      - type: volume
        source: nocopy_data
        target: /opt/app/seed
        volume:
          nocopy: true

volumes:
  nocopy_data:
```

Sau khi image đã build ở lượt B, chạy service thử nghiệm:

```bash
docker compose -p seed-lab \
  -f compose.yaml -f compose.nocopy.yaml \
  --profile nocopy up -d --no-build no-copy

docker compose -p seed-lab \
  -f compose.yaml -f compose.nocopy.yaml \
  --profile nocopy exec -T no-copy ls -la /opt/app/seed

docker compose -p seed-lab \
  -f compose.yaml -f compose.nocopy.yaml \
  --profile nocopy exec -T no-copy \
  sh -c 'if test -e /opt/app/seed/version.txt; then echo FOUND; else echo NOT_COPIED; fi'
```

Nếu `nocopy_data` là volume mới đang trống, kết quả dự kiến: **`NOT_COPIED`**. File `version.txt` vẫn có trong image v2, nhưng không được copy vào volume mới vì `nocopy: true`.

Lệnh `docker run --rm --entrypoint cat compose-volume-seed:lab /opt/app/seed/version.txt` vẫn in `from-image=v2`, cho thấy file image không hề bị xóa.

**Lưu ý:** Không được gắn volume `nocopy_data` đã chứa dữ liệu từ một phép thử cũ rồi kết luận `nocopy` “không hiệu quả”. Một volume có dữ liệu vẫn hiển thị dữ liệu sẵn có; `nocopy` không làm sạch nó.

### 8.8. Lần D — bind mount thư mục host trống

Trong thư mục lab, tạo thư mục host **`host-empty`** và bảo đảm nó **không chứa file**:

```bash
mkdir host-empty
```

Lệnh tạo thư mục có thể báo đã tồn tại nếu bạn làm lại lab; khi đó hãy kiểm tra nội dung thư mục trước. Không xóa thư mục host có dữ liệu công việc chỉ để biến nó thành “trống”.

Tạo file **`compose.bind.yaml`**:

```yaml
services:
  bind-probe:
    profiles: ["bind"]
    image: compose-volume-seed:lab
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    volumes:
      - type: bind
        source: ./host-empty
        target: /opt/app/seed
```

Chạy:

```bash
docker compose -p seed-lab \
  -f compose.yaml -f compose.bind.yaml \
  --profile bind up -d --no-build bind-probe

docker compose -p seed-lab \
  -f compose.yaml -f compose.bind.yaml \
  --profile bind exec -T bind-probe ls -la /opt/app/seed

docker compose -p seed-lab \
  -f compose.yaml -f compose.bind.yaml \
  --profile bind exec -T bind-probe \
  sh -c 'if test -e /opt/app/seed/version.txt; then echo FOUND; else echo HIDDEN_BY_BIND; fi'
```

Nếu `./host-empty` thực sự trống, kết quả dự kiến: **`HIDDEN_BY_BIND`**. Docker không sao chép nội dung image vào thư mục host. File v2 trong image vẫn tồn tại, nhưng bị bind mount che tại đường dẫn đích của container.

Bạn có thể thêm một file thử nghiệm vào thư mục `host-empty` bằng editor rồi kiểm tra `ls` trong container: nội dung host sẽ xuất hiện ở `/opt/app/seed`. Đây là hành vi chia sẻ filesystem, không phải quá trình build image.

### 8.9. Bảng kết quả đầy đủ của lab

| Phép thử | Image hiện có | Nguồn gắn tại `/opt/app/seed` | Dữ liệu container thấy |
| --- | --- | --- | --- |
| A | v1 | Named volume `seed_data` **trống** lúc tạo | File mặc định từ v1 được copy vào volume |
| Sau A | v1 | `seed_data` đã có file runtime | `version=v1` + `user-state.txt` |
| B | v2 | **Cùng `seed_data` đã có dữ liệu** | Vẫn `version=v1` + `user-state.txt` |
| Kiểm tra image B | v2 | **Không mount** | `version=v2` |
| C | v2 | Named volume `nocopy_data` trống, `nocopy: true` | File image bị che; không được populate |
| D | v2 | Bind mount `./host-empty` trống | File image bị che; không copy sang host |

Nếu thấy kết quả khác, **đừng vội sửa Dockerfile**. Kiểm tra tên project, file override, volume cũ, trạng thái build và mount thực sự trước.

## 9. Dùng `inspect` để chứng minh dữ liệu đến từ đâu

Các lệnh dưới đây giúp quan sát nguồn mount của container thay vì chỉ đoán qua tên file.

### 9.1. Compose và Docker nhìn thấy những tài nguyên nào?

```bash
# Model Compose hiệu lực
docker compose -p seed-lab -f compose.yaml config

# Danh sách container, kể cả container đã dừng
docker compose -p seed-lab -f compose.yaml ps -a

# Tìm volume có nhãn project
docker volume ls --filter label=com.docker.compose.project=seed-lab

# Xem metadata của một named volume đã tạo
docker volume inspect seed-lab_seed_data
```

Nếu sử dụng override `compose.v2.yaml` để chạy container hiện tại, hãy thêm cùng file đó vào lệnh `config` hoặc `ps`. Việc dùng một bộ file khác khi chẩn đoán dễ khiến bạn tưởng Compose đang đọc sai image hoặc volume.

### 9.2. Kiểm tra Mounts của container

Trong bash/zsh:

```bash
cid="$(docker compose -p seed-lab -f compose.yaml ps -q app)"
docker inspect --format '{{json .Mounts}}' "$cid"
```

Với Windows PowerShell:

```powershell
$cid = docker compose -p seed-lab -f compose.yaml ps -q app
docker inspect --format '{{json .Mounts}}' $cid
```

Thông tin mount thường gồm:

- `Type`: `volume` hoặc `bind`.
- `Name`: tên volume khi nguồn là Docker volume.
- `Source`: đường dẫn nguồn mà Docker Engine quản lý hoặc host path với bind.
- `Destination`: đường dẫn trong container, ví dụ `/opt/app/seed`.
- `RW`: mount được ghi hay chỉ đọc.

Nếu `Type=volume` và `Destination=/opt/app/seed`, nội dung đang đọc trong `app` đến từ volume này, không phải trực tiếp từ cùng đường dẫn trong image. `docker inspect .Mounts` **không cho biết file nào đã được copy lúc tạo**; để xác định, cần đối chiếu dữ liệu trong volume với nội dung image và thời điểm dựng container.

### 9.3. Đừng sửa dữ liệu qua đường dẫn nội bộ của Docker

Đầu ra `docker volume inspect` có thể cung cấp `Mountpoint` của volume trên Engine. Trên Docker Desktop, đường dẫn ấy còn có thể nằm trong máy ảo thay vì là thư mục thông thường của hệ điều hành host.

**Không nên chỉnh sửa trực tiếp** file trong volume store bằng cách truy cập mountpoint của Docker. Thay vào đó, dùng container chuyên để xem/backup, script ứng dụng hoặc quy trình quản lý dữ liệu rõ ràng. Sửa trực tiếp mountpoint có thể gây lỗi ownership, quyền, đồng bộ hoặc làm hỏng database.

## 10. Dữ liệu database: Docker copy-up khác khởi tạo ứng dụng

Ví dụ một service PostgreSQL:

```yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD: change_me_for_real_use
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db_data:
```

Đoạn YAML này **minh họa cách mount**; mật khẩu dễ đoán không được dùng cho môi trường thật. Cơ chế PostgreSQL image có logic entrypoint khởi tạo data directory khi chưa có database, thực hiện bước `initdb`, tạo user/database và chạy script khởi tạo theo chính sách image.

Điều đó **khác** với Docker copy-up:

- Docker copy-up là quá trình **filesystem mount** dựa trên volume trống và nội dung đã có tại đường dẫn đích khi tạo container.
- PostgreSQL initialization là quá trình **entrypoint/ứng dụng chạy sau đó**, dựa trên trạng thái data directory và quy tắc riêng của image.
- Nếu `db_data` có database cũ, image mới không tự tạo lại database sạch chỉ vì YAML đổi.
- Thay `POSTGRES_DB` hoặc `POSTGRES_PASSWORD` trong Compose **không mặc nhiên** tạo thêm database hay đổi password của user đã tồn tại trong data directory cũ.

Với Redis cũng tương tự: mount `/data` chứa AOF hoặc RDB là cách giữ trạng thái, không phải cam kết Docker sẽ tự migrate nội dung khi image Redis đổi. Các bước migration/backup/compatibility phải được thiết kế riêng.

**Không dùng `down --volumes` như một cách xử lý lỗi khởi tạo database trên production.** Thao tác đó có thể xóa dữ liệu quan trọng; trước tiên phải xác định nguyên nhân và có bản backup/restore kiểm chứng.

## 11. Copy-up và bảo mật: điều gì không nên nằm trong image/volume?

### 11.1. Secrets có thể bị sao chép ngoài ý muốn

Nếu image chứa file nhạy cảm bên trong thư mục mà sau đó được mount bởi **empty named volume**, cơ chế populate có thể **sao chép cả file nhạy cảm** sang dữ liệu bền vững. Xóa file khỏi image ở phiên bản sau hoặc sửa Dockerfile **không tự xóa** bản sao còn trong volume.

Ví dụ không nên thiết kế:

```text
Image chứa /opt/app/seed/production-token.txt
         |
         v
Empty named volume ở /opt/app/seed
         |
         v
Token được copy vào volume và có thể tồn tại qua nhiều lần up/down
```

Tốt hơn: **không đưa secret thật vào Docker image ngay từ đầu**. Dùng cơ chế runtime secrets phù hợp hoặc secret manager và giới hạn quyền đọc. Nếu phát hiện secret đã bị bake vào image hoặc volume, cần quy trình thu hồi/xoay vòng, loại bỏ bản sao và đánh giá log/cache/backup bị ảnh hưởng.

### 11.2. Quyền file và ownership

Khi file từ image được đưa vào volume, quyền file và owner/group có thể ảnh hưởng tới tiến trình trong container, đặc biệt nếu image chạy với user không phải root. Trong lab Alpine, container chạy root theo mặc định nên việc ghi file đơn giản; **không suy rộng** hành vi này cho image sản xuất chạy non-root.

Nếu ứng dụng báo `Permission denied`, kiểm tra:

- UID/GID mà ứng dụng chạy trong container.
- Ownership và mode của thư mục đã mount.
- Trạng thái read-only/read-write của mount.
- Khác biệt quyền filesystem host với bind mount, nhất là Docker Desktop/rootless.

Không giải quyết lỗi quyền bằng `chmod 777` hoặc chạy root một cách mặc định. Điều chỉnh ownership, quyền và chính sách lưu dữ liệu theo nguyên tắc tối thiểu.

### 11.3. Image, secrets và volume có các vòng đời riêng

| Tài nguyên | Thường được thay đổi bởi | Không tự bảo đảm |
| --- | --- | --- |
| Image | `docker compose build`, `pull`, phát hành tag/digest mới | Dữ liệu volume được cập nhật |
| Container | `docker compose up`, `restart`, `down` | Named volume bị xóa khi container bị xóa |
| Named volume | Ứng dụng ghi dữ liệu, migration, thao tác quản trị volume | File mới từ image tự đè dữ liệu cũ |
| Runtime secret | Quy trình cấp/rotate secret | Secret cũ tự biến mất khỏi image/volume đã từng chứa |

Khi lên kế hoạch deploy một máy chủ, phải quản lý bốn vòng đời này có chủ đích.

## 12. CI và môi trường phát triển: tránh dữ liệu thử nghiệm “bị dính”

Trong kiểm thử tích hợp, bạn có thể mong muốn một database/cache **sạch ở mỗi lần chạy**. Nhưng nếu hai job tái sử dụng cùng project name và cùng named volume, dữ liệu cũ có thể làm test sai hoặc không ổn định.

Ví dụ:

```bash
# Mỗi lượt CI dùng một project name riêng
docker compose -p ci-4821 up -d
docker compose -p ci-4821 ps
```

Với volume mặc định namespace theo project, `ci-4821_data` và `ci-4822_data` thường là hai volume độc lập. Tuy vậy, điều đó **không đúng** nếu cấu hình cố ý dùng `volumes.<name>.name` cố định hoặc `external: true` để chia sẻ một volume.

### Ba chiến lược quản lý dữ liệu test

| Chiến lược | Cách làm | Lưu ý |
| --- | --- | --- |
| Test sạch mỗi lượt | Project name riêng, volume mới, seed/migration có kiểm soát | Cần cleanup sau khi lưu artifact và kiểm tra test |
| Test tái sử dụng dữ liệu | Giữ named volume qua nhiều lần `up/down` | Dữ liệu dễ trở nên cũ hoặc ảnh hưởng kết quả |
| Snapshot/fixture chuẩn | Seed dataset cụ thể bằng script/version được kiểm thử | Cần kiểm chứng fixture, schema, tính idempotent và thời điểm sẵn sàng |

Đừng coi “Docker volume trống” là bảo đảm “DB đã sẵn sàng cho test”. Test runner phải chờ healthcheck phù hợp, chạy migration/seed cần thiết, rồi lấy **exit code** của bài kiểm thử. Không dùng `depends_on` như sự thay thế hoàn toàn cho retry và kiểm soát lỗi runtime.

### Nếu bạn muốn reset lab để quan sát copy-up từ đầu

Sau khi đã xác nhận **đúng project và volume là dữ liệu thử nghiệm**, bạn có thể dọn sạch:

```bash
docker compose -p seed-lab \
  -f compose.yaml -f compose.v2.yaml \
  -f compose.nocopy.yaml -f compose.bind.yaml \
  --profile nocopy --profile bind down --volumes
```

Lệnh trên có thể gỡ **named volumes được khai báo trong project** và anonymous volumes liên quan. Nó **không xóa nội dung thư mục host `./host-empty`** của bind mount; nếu muốn dọn thư mục đó, phải quyết định riêng và xác nhận không chứa dữ liệu cần giữ.

Sau cleanup, chạy lại `docker compose -p seed-lab up -d --no-build app` với file `compose.yaml` để quan sát volume mới nhận dữ liệu theo image/tag **đang hiện có**, không nhất thiết là image v1. Vì bạn đã build lại tag `compose-volume-seed:lab` thành v2 ở lab, muốn quan sát đúng `v1` như lúc đầu thì **build lại** theo cấu hình v1 trước.

**Cẩn trọng:** Nếu project có volume dùng chung hoặc cấu hình thay đổi, đừng chỉ dựa vào `-p` để quyết định xóa. Kiểm tra danh sách volume và dữ liệu trước khi chạy lệnh phá hủy. `down --volumes` không phải lựa chọn mặc định cho app có database thật.

## 13. Chẩn đoán khi nội dung ban đầu không như dự đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Named volume mới mà không thấy file trong image | Đường dẫn image không có file ở thời điểm mount, bật `nocopy`, hoặc mount vào đường dẫn khác | Kiểm tra Dockerfile, `docker run` không mount, `docker compose config` và `.Mounts` |
| Sau build v2 vẫn đọc file v1 | Volume đã có nội dung được populate ở lần v1 | Đọc nội dung image bằng container **không mount**; kiểm tra volume đang gắn |
| Dùng bind mount thì file mặc định “biến mất” | Thư mục host che nội dung image | Kiểm tra đường dẫn `source`, tồn tại file ở host, `.Mounts.Type=bind` |
| `nocopy: true` nhưng vẫn thấy file cũ | Volume không rỗng, có file từ lần chạy trước hoặc ứng dụng tự tạo | Kiểm tra volume nguồn và lệnh entrypoint; thử volume mới được phép bỏ |
| Dữ liệu biến mất sau khi `up` project khác | Hai project có named volumes khác nhau; gắn sai project | Kiểm tra `-p`, volume thực tế và mount `Destination` |
| Hai project cùng thấy một dữ liệu | Cùng volume external hoặc volume có `name:` cố định | Kiểm tra `external`, `name`, `docker volume inspect` |
| Dữ liệu mất sau `down --volumes` | Named/anonymous volumes đã bị xóa | Khôi phục từ backup nếu có; không dùng lệnh này ngoài lab |
| Database không init lại khi đổi `POSTGRES_DB` | Entrypoint chỉ init khi data directory chưa được khởi tạo | Kiểm tra database hiện có, cần migration/SQL phù hợp; không xóa volume |
| App báo `Permission denied` ở thư mục mount | UID/GID, mode, bind/volume quyền không phù hợp | Kiểm tra user, ownership, mount RW, chính sách bảo mật |
| File mẫu có trong image nhưng app lỗi khởi động | Mount đã che executable/config bắt buộc | Kiểm tra phạm vi target, tránh mount cả thư mục ứng dụng |
| File vừa seed xuất hiện lại sau khi “xóa sạch” | Volume đã trở về trạng thái rỗng và Docker populate lại khi mount | Phân biệt xóa file trong volume, xóa volume, và `nocopy` |
| Nội dung volume khác các service mong đợi | Nhiều container cùng mount volume, ứng dụng ghi đồng thời hoặc thiếu lock | Kiểm tra thiết kế chia sẻ, concurrency và format dữ liệu |

### Bộ lệnh xác minh không phá hủy

```bash
# Kiểm tra model cấu hình, không tạo container
docker compose -p seed-lab -f compose.yaml config

# Xem container và image trong project
docker compose -p seed-lab -f compose.yaml ps -a
docker compose -p seed-lab -f compose.yaml images

# Đọc dữ liệu từ service đang chạy
docker compose -p seed-lab -f compose.yaml exec -T app ls -la /opt/app/seed
docker compose -p seed-lab -f compose.yaml exec -T app cat /opt/app/seed/version.txt

# Đọc bản bên trong image không mount volume
docker run --rm --entrypoint cat compose-volume-seed:lab /opt/app/seed/version.txt

# Kiểm tra tên/metadata volume
docker volume ls --filter label=com.docker.compose.project=seed-lab
docker volume inspect seed-lab_seed_data
```

Nếu container đã được tạo bằng override `compose.v2.yaml`, thêm override đó vào các lệnh Compose khi kiểm tra model hiệu lực. `docker run` ở trên chạy container mới **không gắn volume**, chỉ để xem nội dung image. Các lệnh này không chứng minh dữ liệu runtime an toàn nếu nhiều writer hoặc transaction còn đang hoạt động; backup database cần phương pháp nhất quán với ứng dụng.

## 14. Bài tập dự đoán kết quả

### Câu 1. Named volume rỗng và file có sẵn trong image

Image chứa `/usr/share/app/welcome.txt = hello`. Compose mount named volume `site_data` rỗng vào `/usr/share/app`, không bật `nocopy`. Trong điều kiện thông thường, container có nhìn thấy `welcome.txt` không?

**Đáp án:** Có, Docker mặc định có thể populate file từ đích trong container/image vào volume trống. Sau đó file nằm trong volume; không nên coi đó là đọc trực tiếp từ image.

### Câu 2. Tạo lại container sau khi người dùng ghi dữ liệu

Sau lần đầu, volume `site_data` có `welcome.txt = edited` và `user.txt`. Bạn `down` rồi `up` cùng project, không có `--volumes`. File nào còn lại?

**Đáp án:** Thường cả `welcome.txt = edited` và `user.txt` vẫn còn vì named volume vẫn được giữ. Docker không mặc định thay dữ liệu volume bằng file ban đầu trong image.

### Câu 3. Thay image nhưng giữ volume

Image v2 chứa `welcome.txt = new` và `new-feature.txt`, nhưng `site_data` vẫn chứa dữ liệu từ v1. Hai file v2 có tự động xuất hiện trong container không?

**Đáp án:** Không thể giả định như vậy. Nội dung volume không rỗng che đường dẫn image và không được tự đồng bộ với file mới từ image. Muốn cập nhật dữ liệu, cần chiến lược migration/copy có điều kiện.

### Câu 4. Thay bằng bind mount host rỗng

Thay `site_data:/usr/share/app` bằng `./empty-dir:/usr/share/app`, trong khi thư mục host trống. File `welcome.txt` trong image có tự copy sang thư mục host không?

**Đáp án:** Không. Bind mount hiển thị nội dung thư mục host ở đường dẫn đích, che file image. Docker không thực hiện initial population vào bind mount như empty Docker volume mặc định.

### Câu 5. Tác dụng thật của `nocopy`

Named volume mới trống gắn vào `/usr/share/app` với `volume.nocopy: true`. Image có file `welcome.txt`. Sau khi container chạy, file này có tồn tại trong volume chỉ nhờ Docker không?

**Đáp án:** Không. `nocopy` tắt việc Docker sao chép nội dung ban đầu. Nếu file xuất hiện, cần xem ứng dụng hoặc script khác có tạo nó không.

### Câu 6. Volume cũ được làm rỗng

Một volume đã tồn tại từ hôm qua nhưng hiện rỗng hoàn toàn. Bạn gắn nó vào đường dẫn image chứa file, không bật `nocopy`. “Volume cũ nên chắc chắn không copy” có đúng không?

**Đáp án:** Không. Điều kiện liên quan là **nguồn volume có rỗng tại thời điểm mount không**. Volume rỗng có thể được populate khi tạo container mới dù không vừa được tạo.

### Câu 7. Khởi tạo PostgreSQL có giống copy-up không?

DB image được mount `db_data:/var/lib/postgresql/data`; khi data dir rỗng, script entrypoint chạy `initdb`. Có thể kết luận Docker Engine đã sao chép toàn bộ database mẫu từ image vào volume không?

**Đáp án:** Không. `initdb` là hành vi của **entrypoint/ứng dụng**, không đồng nghĩa cơ chế copy-up của Docker. Cần xem dữ liệu ban đầu trong image, volume và logic của entrypoint để xác định nguồn gốc file.

### Câu 8. Secrets bị lưu trong volume

Image v1 vô tình chứa `/opt/app/seed/token.txt` và volume rỗng đã được populate. Image v2 xóa token khỏi Dockerfile. Container mới vẫn đọc thấy token. Cần làm gì?

**Đáp án:** Xem volume và artifact đã bị ảnh hưởng, **thu hồi/xoay token**, loại bỏ dữ liệu nhạy cảm theo quy trình an toàn, kiểm tra image cache/log/backup và tránh bake secret vào image ngay từ đầu. Việc đổi image không tự xóa file đã sao chép vào volume.

## 15. Checklist trước khi gắn volume vào đường dẫn có dữ liệu

- [ ] Tôi xác định đúng **loại mount**: named volume, anonymous volume hay bind mount.
- [ ] Tôi biết **đường dẫn đích trong image** có những file/thư mục nào trước khi mount.
- [ ] Tôi kiểm tra volume là **trống hay đã có dữ liệu**, không chỉ dựa vào tên volume.
- [ ] Tôi hiểu named volume trống mặc định có thể **được populate từ filesystem ở đích**.
- [ ] Tôi biết `nocopy: true` **tắt copy-up**, không làm sạch dữ liệu cũ.
- [ ] Tôi hiểu bind mount **không copy file image sang host** và có thể che cả cấu hình/binary.
- [ ] Tôi không giả định image mới tự làm mới nội dung trong volume đã có dữ liệu.
- [ ] Tôi đã phân biệt Docker copy-up với entrypoint/ứng dụng khởi tạo database hoặc seed dữ liệu.
- [ ] Tôi biết tên volume thực tế, project name, source, destination và các file `-f` hiệu lực.
- [ ] Tôi đã kiểm tra file permission, UID/GID và sự phù hợp của mount path với user chạy app.
- [ ] Tôi không đặt secrets trong image hoặc thư mục có thể được copy sang volume bền vững.
- [ ] Tôi có kế hoạch migration/backup/restore trước khi nâng cấp image chứa ứng dụng dùng dữ liệu cũ.
- [ ] Tôi chỉ dùng `down --volumes` khi đã xác nhận **đúng dữ liệu test được phép xóa**.

**Ghi nhớ:** Khi Docker gắn **named volume trống** vào một đường dẫn đã có dữ liệu trong container, nội dung ban đầu thường được **copy vào volume**, trừ khi bật `nocopy`. Khi volume **đã có dữ liệu**, hoặc khi dùng **bind mount**, nguồn mount **che** nội dung ở cùng đường dẫn trong image và không tự đồng bộ khi image thay đổi. Đánh giá đúng **nguồn mount + độ rỗng + đường dẫn đích + thời điểm tạo container** là chìa khóa để dữ liệu bền vững, cấu hình mặc định và các bước nâng cấp Docker Compose hoạt động an toàn.
