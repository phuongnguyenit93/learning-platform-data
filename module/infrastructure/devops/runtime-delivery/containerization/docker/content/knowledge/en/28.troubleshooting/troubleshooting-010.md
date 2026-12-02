# Dữ liệu không xuất hiện do gắn nhầm volume hoặc bind mount

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **dữ liệu thật sự bị xóa**, **dữ liệu bị che bởi mount mới**, **ứng dụng đọc sai đường dẫn**, **container trỏ tới volume khác** và **lỗi quyền truy cập**.
- Đọc chính xác các trường `Type`, `Name`, `Source`, `Destination`, `RW` và `Propagation` của `docker inspect .Mounts`, không chẩn đoán chỉ bằng tên volume trong YAML.
- Dùng `docker context show`, `docker compose config`, `docker volume ls/inspect`, `docker exec` và lệnh đọc file **read-only** để lần theo nguồn dữ liệu.
- Hiểu named volume, anonymous volume, bind mount, writable container layer, tmpfs và sự khác nhau giữa Docker host/VM/remote daemon.
- Giải thích việc mount **che** dữ liệu có sẵn của image; **copy-up** khi mount một empty named volume, cùng hành vi `volume-nocopy`.
- Phát hiện Compose project name thay đổi, `external: true`/`name:`, thư mục làm việc/Compose base path, bind path tự được tạo và tác động của multiple `-f` files.
- Chẩn đoán ứng dụng đọc sai mount destination, sai database URL, sai UID/GID, `read_only`/`:ro`, SELinux label và quyền truy cập của service user.
- Tạo hai lab Alpine/Compose an toàn, cố ý gắn **nhầm named volume** và **nhầm bind source**, rồi xác minh trước/sau khi sửa mà không xóa dữ liệu.
- Lập runbook xử lý production theo **nguyên tắc không ghi/xóa dữ liệu trước khi xác định bản gốc và có backup nhất quán**, tránh `down -v`, `rm -v` và `volume prune` thiếu kiểm soát.
- Thiết kế kiểm thử/giám sát nhằm ngăn hồi quy “deploy thành công nhưng app nhìn thấy database trống”.

## 1. Kịch bản mở đầu: ứng dụng mới chạy nhưng “mất hết dữ liệu”

Một container database hoặc ứng dụng vừa được recreate. HTTP server trả 200, UI vẫn mở, nhưng danh sách người dùng rỗng. Người vận hành có thể kết luận:

> “Docker xóa hết database khi tạo container mới.”

Kết luận đó **chưa có đủ bằng chứng**. Có nhiều khả năng:

1. Container mới dùng **named volume khác tên**.
2. Compose chạy với **project name khác**, tạo volume được prefix khác.
3. Bind mount trỏ tới **thư mục host khác hoặc thư mục vừa được tạo rỗng**.
4. Mount được gắn ở `/data`, nhưng ứng dụng lại đọc `/app/data`.
5. Một mount rỗng **che** các file được đóng sẵn trong image.
6. App dùng database endpoint/environment khác với trước.
7. File tồn tại nhưng service user **không được phép đọc**.
8. Storage/DB thực sự gặp lỗi hoặc đã bị tác vụ xóa dữ liệu.

**Mục tiêu của troubleshooting là phân biệt các giả thuyết bằng bằng chứng, không phải thử xóa/chạy lại liên tục.**

## 2. Bức tranh lưu trữ: dữ liệu có thể nằm ở đâu?

~~~mermaid
flowchart TD
    APP["Process ứng dụng"] --> PATH["Đường dẫn trong container<br/>ví dụ /var/lib/app"]
    PATH --> DEC{"Có mount tại đường dẫn<br/>hoặc thư mục cha?"}
    DEC -->|"Không"| LAYER["Image + container writable layer"]
    DEC -->|"Named/anonymous volume"| VOL["Docker volume<br/>daemon-managed storage"]
    DEC -->|"Bind mount"| HOST["Host source path<br/>trên Docker daemon host/VM"]
    DEC -->|"tmpfs"| TMP["Bộ nhớ tạm<br/>không bền qua stop/remove"]
    VOL --> ENGINE["Storage driver / plugin / host scope"]
    HOST --> ENGINE
    LAYER --> ENGINE
~~~

| Cách lưu | Dữ liệu tồn tại sau `docker rm`? | Dấu hiệu trong inspect | Rủi ro |
| --- | --- | --- | --- |
| Image filesystem | Nội dung image còn trong image. | Không có mount đè lên path đang đọc. | Bị **che** nếu mount khác vào cùng destination. |
| Container writable layer | **Không** khi xóa container; còn khi chỉ stop/start container đó. | File phát sinh không thuộc volume/bind/tmpfs. | Recreate làm mất thay đổi không lưu bên ngoài. |
| Named volume | Thường còn sau khi xóa container, trừ khi chủ động xóa volume. | `Type=volume`, `Name` cụ thể. | Gắn **khác tên** → thấy dataset khác hoặc trống. |
| Anonymous volume | Tồn tại theo lifecycle tùy thao tác, nhưng không có tên ổn định do người dùng đặt. | `Type=volume`, `Name` do Docker sinh. | Recreate/Compose down không nhất thiết gắn lại volume cũ. |
| Bind mount | Dữ liệu nằm ở **host source path**. | `Type=bind`, `Source` là đường dẫn host. | Trỏ nhầm thư mục, nhầm daemon host hoặc quyền. |
| tmpfs | Không bền theo vòng đời container. | `Type=tmpfs`. | Không dùng làm storage lâu dài. |

**Cần nhớ:** Named volume không đồng nghĩa backup; một database có thể bị xóa logic, hỏng, ghi đè hoặc có lỗi bên trong volume dù volume vẫn còn.

## 3. Nguyên tắc đầu tiên: không tạo thêm mất mát khi đang điều tra

Khi dữ liệu production đột nhiên “trống”, **đừng** bắt đầu bằng:

~~~text
# Các lệnh nguy hiểm — KHÔNG chạy như bước troubleshooting đầu tiên
docker compose down -v
docker volume prune
docker system prune --volumes
docker rm -v TEN_CONTAINER
rm -rf /duong-dan/volume
chown -R ... /duong-dan/production-data
~~~

Những lệnh này có thể xóa volume, dữ liệu, lịch sử hoặc thay quyền trên dữ liệu thật; không giúp phân biệt “mất” với “đang nhìn nhầm nơi”.

### Thứ tự hành động ưu tiên

1. **Đóng băng thao tác có khả năng ghi** nếu app đang khởi tạo dữ liệu mới vào đường dẫn sai và có nguy cơ overwrite/migration.
2. Giữ nguyên container cũ, volume cũ và host paths nếu có thể; tránh tự recreate lần nữa.
3. Xác định daemon, project, container ID, image digest, mounts, application data path.
4. Kiểm tra **đọc-only** dữ liệu ở nguồn được nghi vấn.
5. Nếu cần chép/khôi phục, chọn bản sao/backup có kiểm chứng, lên kế hoạch dừng writer hoặc snapshot nhất quán.
6. Chỉ sau khi xác định nguyên nhân mới sửa mount và recreate có kiểm soát.

**Không thực hiện `docker cp` theo hướng ghi vào container hoặc copy/rsync vào volume khi vẫn chưa chắc dataset nào là bản gốc.** Thao tác ghi có thể làm phức tạp phục hồi.

## 4. Sơ đồ quyết định để khoanh vùng nhanh

~~~mermaid
flowchart TD
    A["Ứng dụng không thấy dữ liệu"] --> B["Xác nhận context + container ID + service"]
    B --> C["Inspect .Mounts và app data path"]
    C --> D{"Mount đúng destination?"}
    D -->|"Không"| E["Sai container path / env / subdirectory"]
    D -->|"Có"| F{"Type là gì?"}
    F -->|"volume"| G["Kiểm Name, project, volume inspect"]
    F -->|"bind"| H["Kiểm Source path trên daemon host"]
    F -->|"tmpfs / không mount"| I["Không phải persistent storage đúng kỳ vọng"]
    G --> J{"Dữ liệu có ở đúng source?"}
    H --> J
    J -->|"Có"| K["Kiểm quyền, RW, user, SELinux, app config"]
    J -->|"Không"| L["Tìm đúng volume/host path cũ, backup"]
    K --> M["Sửa cấu hình, kiểm chứng read-only rồi rollout"]
    L --> M
~~~

Đây là **thứ tự thu thập chứng cứ**, không phải một script tự động chuyển dữ liệu. Mọi nhánh có khả năng thay đổi state cần được người vận hành phê duyệt theo môi trường.

## 5. Preflight: đang làm việc với Docker daemon nào?

~~~bash
docker context show
docker context ls
docker info --format 'Engine={{.Name}} OS={{.OSType}} DockerRootDir={{.DockerRootDir}}'
docker version
~~~

Ý nghĩa:

- `docker context show` cho context CLI đang nhắm tới.
- Docker CLI trên laptop có thể điều khiển **daemon trên host từ xa**; named volumes và bind paths được quản lý tại daemon đó.
- Docker Desktop trên macOS/Windows chạy Linux containers trong VM/backend Linux có cơ chế host file sharing. `/var/lib/docker` trong VM **không phải** đường dẫn để tùy tiện mở/xóa từ host.
- Rootless Docker có data-root và UID mapping khác rootful; không giả định mọi volume nằm tại một path cố định.

### Một sai lầm phổ biến

~~~text
Trước deploy: docker context = lab-server
Sau deploy:   docker context = production-server
docker volume ls hiển thị tập volume khác
~~~

Không có căn cứ để nói volume “đã biến mất” cho tới khi xác nhận đang hỏi **cùng daemon/host/storage plugin**. Đừng dùng tên volume trùng nhau trên hai hosts làm bằng chứng chúng dùng cùng dữ liệu.

## 6. Nhận diện đúng container đang chạy ứng dụng

~~~bash
docker ps -a
docker inspect --format 'ID={{.Id}} Name={{.Name}} Image={{.Image}}' TEN_CONTAINER
docker inspect --format 'Created={{.Created}} Status={{.State.Status}}' TEN_CONTAINER
~~~

Nếu dùng Compose, chạy trong **đúng project directory và đúng tập `-f` files**:

~~~bash
docker compose ls
docker compose ps -a
docker compose ps -q api
docker compose config
~~~

Thay `api` bằng tên service thực. `docker compose ps -q api` có thể chỉ trả ID theo trạng thái/phiên bản Compose; dùng `ps -a -q api` khi cần kể cả container exited.

**Không dựa vào tên container đoán từ project:** Compose sinh tên có thể thay đổi theo version, `container_name` hoặc project name. Container **ID và labels** đáng tin hơn để đối chiếu.

### Xem labels của container

~~~bash
docker inspect \
  --format 'Project={{index .Config.Labels "com.docker.compose.project"}} Service={{index .Config.Labels "com.docker.compose.service"}}' \
  TEN_CONTAINER
~~~

Nếu label không có, template có thể in giá trị rỗng; không tự suy container thuộc project bạn đang đứng. Chọn đúng container dựa vào danh sách thực.

## 7. Bằng chứng then chốt: `docker inspect .Mounts`

~~~bash
docker inspect --format '{{json .Mounts}}' TEN_CONTAINER
~~~

Một mount volume có thể trông như:

~~~json
[
  {
    "Type": "volume",
    "Name": "project_db-data",
    "Source": "/var/lib/docker/volumes/project_db-data/_data",
    "Destination": "/var/lib/postgresql/data",
    "Driver": "local",
    "Mode": "z",
    "RW": true,
    "Propagation": ""
  }
]
~~~

Một bind mount:

~~~json
[
  {
    "Type": "bind",
    "Source": "/srv/app-data",
    "Destination": "/data",
    "Mode": "ro",
    "RW": false,
    "Propagation": "rprivate"
  }
]
~~~

Đây là **output minh họa**; các trường/path/Mode/Propagation có thể khác theo Engine và container. Một số driver volumes có source không giống `/var/lib/docker/volumes`.

| Trường | Cần đọc thế nào? |
| --- | --- |
| `Type` | `volume`, `bind`, `tmpfs`...; chọn nhánh troubleshooting. |
| `Name` | Định danh volume thực với `Type=volume`; không luôn có ở bind mount. |
| `Source` | Đường dẫn source mà daemon/runtime cung cấp hoặc mountpoint; với bind là host path. |
| `Destination` | **Đường dẫn mà process thấy bên trong container**. |
| `RW` | Nếu false, mount read-only theo metadata. |
| `Mode` | Tùy cơ chế và mount options, có thể chứa ro, z, Z... |
| `Driver` | Volume driver, nếu là Docker volume. |
| `Propagation` | Thuộc tính mount propagation khi có ý nghĩa; ít khi là nguyên nhân lỗi thông thường. |

**Ba đối chiếu bắt buộc:** đúng container ID? đúng `Destination` mà app đang dùng? đúng `Name/Source` so với dataset kỳ vọng?

## 8. `HostConfig.Binds` và `Config.Volumes` không thay thế `.Mounts`

Bạn cũng có thể xem:

~~~bash
docker inspect \
  --format 'Binds={{json .HostConfig.Binds}} Mounts={{json .HostConfig.Mounts}}' \
  TEN_CONTAINER

docker inspect \
  --format 'Image-declared-volumes={{json .Config.Volumes}}' \
  TEN_CONTAINER
~~~

Điểm khác biệt:

- `HostConfig.Binds`/`HostConfig.Mounts` là cấu hình khi tạo container theo các API/options tương ứng.
- `Config.Volumes` có thể phản ánh **volumes được khai báo ở image/container config** (ví dụ Dockerfile `VOLUME`); **không phải danh sách mọi mount thực tế**.
- `.Mounts` là dữ liệu dễ dùng nhất để xác nhận **mount types/sources/destinations hiện được Docker báo**.

Một image có thể khai báo `VOLUME /data`; nếu không chỉ định volume có tên, Docker có thể tạo **anonymous volume** khi container được tạo. Nếu bỏ qua điểm này, rất dễ nhầm dữ liệu đã ghi vào writable layer trong khi thực ra nằm trong volume ẩn danh.

## 9. Named volume: tên là định danh, không phải đường dẫn chứa file trong app

Ví dụ:

~~~bash
docker volume create tr010-example
docker run --rm \
  --mount type=volume,source=tr010-example,target=/data \
  alpine:3.21 sh -c 'printf "hello\n" > /data/message.txt'
~~~

Ở đây:

- `tr010-example` là tên volume **trên daemon hiện tại**.
- `/data` là mount destination **trong container**.
- File cần đọc là `/data/message.txt`, không phải `/tr010-example/message.txt`.
- Khi container `--rm` kết thúc, **named volume `tr010-example` vẫn tồn tại**, trừ khi được xóa riêng.

**Ví dụ có ghi** chỉ dành cho local/lab, với tên volume phải chưa thuộc dữ liệu của người khác. Trong môi trường thật, không ghi thử vào volume chứa DB production.

## 10. Anonymous volume: dữ liệu có thể còn nhưng khó gắn lại

Anonymous volume được Docker đặt tên tự sinh. Ví dụ:

~~~bash
docker run -d --name TEN_CONTAINER \
  --mount type=volume,target=/data \
  alpine:3.21 sleep 600
~~~

Lệnh này là **minh họa cú pháp**, không chạy nguyên xi trên máy đang có container tên trùng. Do `source` bị bỏ, Docker tạo anonymous volume.

Truy vết:

~~~bash
docker inspect --format '{{json .Mounts}}' TEN_CONTAINER
docker volume ls
~~~

Nếu container bị recreate, volume ẩn danh có thể không được gắn lại như mong đợi. Docker Compose có thể bảo tồn anonymous volume trong một số thao tác recreate, nhưng `docker compose up -V`/`--renew-anon-volumes` cố ý dùng volume mới; `docker compose down` không tự xóa anonymous volumes nhưng `up` tiếp theo thường không gắn lại vì không có tên ổn định.

**Không nghĩ “docker volume ls có nhiều tên băm” = tất cả đều rác.** Một tên vô nghĩa có thể đang chứa dữ liệu cần khôi phục. Phải xác định bằng container inspect, metadata, thời điểm và kiểm tra nội dung an toàn trước khi xóa.

## 11. Bind mount: tên thư mục host quyết định dữ liệu nhìn thấy

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/myapp/data,target=/data,readonly \
  alpine:3.21 ls -la /data
~~~

Ví dụ này chỉ chạy được nếu **`/srv/myapp/data` tồn tại trên Docker daemon host** và người dùng có quyền đọc qua Docker. Với remote daemon, source đó **không phải thư mục laptop**. Với Docker Desktop, đường dẫn host được chia sẻ qua cơ chế của Desktop.

Một cấu hình khác:

~~~text
Source=/srv/myapp/data-old
Destination=/data
~~~

có thể hoàn toàn hợp lệ về cú pháp nhưng đọc một dataset **khác**. Docker không biết “data-old” là sai nghiệp vụ.

**Không dùng `/var/lib/docker/volumes/NAME/_data` làm bind source để “chữa nhanh” named volume.** Cần tham chiếu volume bằng Docker volume name và API, không kết hợp đường dẫn nội bộ dễ thay đổi với cấu hình mount.

## 12. Mount đúng loại nhưng sai `Destination`

Ví dụ ứng dụng được cấu hình:

~~~text
APP_DATA_DIR=/app/state
~~~

Trong khi Compose gắn:

~~~yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - mydata:/data

volumes:
  mydata:
~~~

App ghi vào `/app/state`, còn volume nằm tại `/data`. Hai đường dẫn không liên quan. Dữ liệu có thể nằm trong **container writable layer** và biến mất khi recreate dù volume `mydata` vẫn tồn tại.

### Cách tìm bằng chứng

1. Tìm **data directory hiệu lực** của app từ args/env/config, không đoán từ tên đường dẫn trong tutorial.
2. Xem `Destination` trong `docker inspect .Mounts`.
3. Kiểm tra file thực với lệnh chỉ đọc: `ls -la`, `stat`, `find` có giới hạn.
4. Nếu app dùng symlink, resolve path và xác định mount sau khi canonicalize.
5. Nếu đang chạy DB, xem DB có dùng data directory khác do phiên bản/image thay đổi không.

**Không di chuyển dữ liệu ngay.** Đầu tiên xác minh đúng location; đổi mount destination có thể làm app khởi động như cài mới hoặc gây data migration ngoài dự kiến.

## 13. Mount che dữ liệu có sẵn của image

Giả sử image có:

~~~text
Image:
  /app/data/seed.json
  /app/data/defaults.json
~~~

Khi một bind mount được gắn vào đúng `/app/data`:

~~~text
Container runtime:
  bind source /host/empty-dir -> /app/data

App nhìn thấy /app/data = nội dung /host/empty-dir
Các file seed.json/defaults.json trong image bị CHE.
~~~

Docker Docs gọi hiện tượng này là **obscuring data by a mount**. Nó giống việc mount một ổ đĩa khác lên một thư mục Linux đã có file: dữ liệu nền không nhất thiết bị xóa, nhưng không thấy tại vị trí đó khi mount còn hiệu lực.

### Cách xác nhận an toàn

- Inspect mount để biết `Type`, `Destination`, `Source`.
- Tạo **một container mới từ cùng image nhưng không gắn mount** trong môi trường kiểm tra, chỉ đọc nội dung image tại path tương ứng.
- Không cố umount một mount ngay bên trong container đang chạy production để “lộ dữ liệu” trở lại. Cách đơn giản hơn là **tạo container mới không có mount**, đúng theo Docker Docs.

**Nếu file có sẵn từ image bị che:** Không nên “khôi phục” bằng cách xóa volume hiện tại. Đó là hai nơi lưu khác nhau; trước tiên phải xác định data source nào ứng dụng thật cần.

## 14. Named volume rỗng: vì sao có lúc dữ liệu image được chép vào?

Một đặc điểm khác biệt với bind mount: khi **một empty named/anonymous volume** được gắn vào thư mục image đã có file, Docker **thường sao chép** nội dung hiện có của destination vào volume mới (copy-up).

~~~text
Image /data/seed.txt
          |
          | gắn empty named volume (copy-up mặc định)
          v
Volume có /seed.txt

Image /data/seed.txt
          |
          | gắn bind mount /host/empty-dir
          v
Container thấy thư mục rỗng (image file bị che)
~~~

### Trường hợp không copy-up

- Volume đã **có dữ liệu**, Docker không ghi đè toàn bộ bằng dữ liệu image mới.
- Có option `volume-nocopy` hoặc Compose `volume.nocopy: true`.
- Source path của image không có file mong muốn.
- Một mount khác chồng lên đường dẫn con hoặc root khiến tầm nhìn khác.

~~~bash
# Minh họa cú pháp, cần image và volume phù hợp:
docker run --rm \
  --mount type=volume,source=tr010-example,target=/data,volume-nocopy \
  IMAGE:TAG
~~~

**Rất quan trọng khi nâng cấp:** Nếu image version mới có seed/default files khác, **named volume cũ không tự được cập nhật** chỉ nhờ recreate. App cần cơ chế migration/versioning rõ ràng nếu muốn cập nhật nội dung trong volume.

## 15. `-v` tự tạo source bind path có thể che lỗi gõ sai

Docker CLI có hai kiểu cú pháp:

~~~bash
# Bind mount dạng -v, source host path thiếu có thể được tạo thành directory.
docker run -v /host/dataa:/data IMAGE:TAG

# Bind mount dạng --mount mặc định báo lỗi khi source host path không tồn tại.
docker run --mount type=bind,source=/host/dataa,target=/data IMAGE:TAG
~~~

Đây là **minh họa**, không chạy nguyên xi vì image/path là placeholder. Nếu source mong đợi là `/host/data` nhưng bạn gõ `/host/dataa`:

- `-v` có thể **tạo thư mục rỗng** ở source không tồn tại (trên daemon host), rồi app thấy dữ liệu “biến mất”.
- `--mount type=bind` mặc định **báo lỗi** `bind source path does not exist`; đây là hành vi fail-fast hữu ích.
- Phiên bản Docker mới có tùy chọn `bind-create-src` để cho phép tạo source với `--mount`; **không bật** nếu mục tiêu là phát hiện typo.

**Đây là đặc tính của bind source**, không phải named volume. Named volume chưa tồn tại có thể được Docker tạo mới bình thường; điều đó cũng dễ làm bạn dùng một volume rỗng khác tên.

## 16. Docker Compose bind mount: short syntax và đường dẫn tương đối

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - ./data:/var/lib/app
~~~

Compose coi `./data` là relative **host source path**, còn `/var/lib/app` là **container destination**. Đường dẫn tương đối cần bắt đầu bằng `.` hoặc `..` để không bị nhầm thành named volume.

### Vì sao `./data` có thể trỏ sai?

- Bạn chạy Compose từ một cấu hình/đường dẫn gốc khác dự kiến.
- Bạn đưa file sang thư mục khác trong CI/CD.
- Bạn merge nhiều Compose files bằng `-f`, các path được resolve theo **base/first Compose file**, không mặc định theo file override.
- Bạn thay đổi `--project-directory`.
- Compose chạy với backend/daemon không phải môi trường local có host folder như bạn nghĩ.

**Kiểm tra model trước deploy:**

~~~bash
docker compose config
~~~

Sau deploy, **kiểm tra đường dẫn thật**:

~~~bash
docker inspect --format '{{json .Mounts}}' TEN_CONTAINER
~~~

Không tin chỉ vào `volumes: - ./data:/var/lib/app` trong source file; model sau merge/interpolation có thể khác.

## 17. Compose long syntax để tránh tạo thư mục host rỗng ngoài ý muốn

Compose short syntax của bind mount có hành vi tương thích cũ: nếu source host path không tồn tại, Compose có thể tạo một **directory rỗng**.

Một cấu hình fail-fast rõ ràng:

~~~yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - type: bind
        source: ./data
        target: /var/lib/app
        read_only: false
        bind:
          create_host_path: false
~~~

Với Compose implementation hỗ trợ `bind.create_host_path: false`, source thiếu sẽ **không tự được tạo**, khiến lỗi lộ rõ ngay khi tạo container.

**Không áp dụng mù quáng** vào đường dẫn host mà pipeline chủ ý tạo động. Nếu cần tạo source, nên tạo explicit ở bước provisioning, xác minh owner/perms/contents, rồi mới chạy Compose.

### File hay directory?

Nếu app cần một file config:

~~~yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - type: bind
        source: ./app-config.yaml
        target: /etc/app/config.yaml
        read_only: true
        bind:
          create_host_path: false
~~~

Đừng để một typo khiến `./app-config.yaml` bị tự tạo thành **directory**, sau đó mount vào đường dẫn ứng dụng dự kiến là file và báo lỗi kỳ lạ.

## 18. Compose project name: sai project có thể tạo volume khác

Compose thường đặt tên volume project-managed theo mẫu:

~~~text
<project-name>_<volume-key>
~~~

Ví dụ:

~~~yaml
services:
  db:
    image: example/database:1.0
    volumes:
      - db-data:/var/lib/app

volumes:
  db-data:
~~~

Nếu project là `orders`, volume thực thường mang tên `orders_db-data`. Nếu job CI chạy cùng Compose file nhưng project là `orders-staging`, nó có thể tạo volume `orders-staging_db-data` **rỗng**. Container vẫn chạy, song kết quả query có thể khác.

### Thứ tự chọn project name

Theo Docker Compose hiện hành, ưu tiên:

1. Cờ `-p` trên command line.
2. Biến môi trường `COMPOSE_PROJECT_NAME`.
3. Top-level `name:` trong Compose model (với nhiều `-f`, giá trị hiệu lực theo merge).
4. Tên project directory/base file directory theo quy tắc Compose.
5. Tên current directory trong trường hợp không chỉ định file.

**Đừng giả định chỉ thư mục hiện tại quyết định project name.** Hãy kiểm tra nguyên văn lệnh deploy/CI, các biến môi trường và `docker compose config` cùng danh sách volume thật:

~~~bash
docker compose config
docker volume ls
docker volume inspect TEN_VOLUME
~~~

Khi điều tra, tìm **cả volume cũ và volume mới** theo các tên project đã từng dùng. Đừng xóa volume mới chỉ vì nó rỗng; cần xác nhận app không ghi dữ liệu mới vào đó trong thời gian sự cố.

## 19. `external: true` và `name:` để dùng volume ổn định

Nếu đã có một volume được quản lý ngoài lifecycle Compose:

~~~bash
docker volume create orders-prod-db
~~~

Trong Compose:

~~~yaml
services:
  db:
    image: example/database:1.0
    volumes:
      - dbstore:/var/lib/app

volumes:
  dbstore:
    external: true
    name: orders-prod-db
~~~

Ý nghĩa:

- `dbstore` là **logical key** dùng trong Compose file.
- `orders-prod-db` là **tên volume thực** trên Docker Engine hiện tại.
- `external: true` yêu cầu volume đã tồn tại; Compose **không tự tạo** nếu thiếu, giúp tránh vô tình lấy một volume project mới rỗng.
- External volume không bị Compose quản lý/xóa trong lifecycle `down -v` theo semantics của Compose.

**Đây không phải mẫu triển khai production hoàn chỉnh:** `example/database:1.0` chỉ là placeholder; PostgreSQL/MySQL có data path và requirements riêng. Trước khi đổi sang volume external, xác minh DB format, schema, ownership, backup, image compatibility và liệu dịch vụ cũ đã ngừng ghi an toàn.

### `name:` không có `external: true`

~~~yaml
volumes:
  dbstore:
    name: orders-prod-db
~~~

Với khai báo này, Compose dùng đúng tên `orders-prod-db` không kèm project prefix, nhưng **đây vẫn là Compose-managed resource**, không tự có ý nghĩa “không xóa được”. Nếu muốn xác nhận và bảo vệ lifecycle một volume đã có sẵn, dùng `external: true` khi phù hợp và review mọi thao tác xoá ngoài Compose.

## 20. Cùng tên volume nhưng khác Docker host vẫn là hai nguồn dữ liệu

Tên `orders-prod-db` có thể tồn tại trên hai Docker daemons khác nhau:

~~~text
Docker Engine host A:
  volume orders-prod-db -> dataset A

Docker Engine host B:
  volume orders-prod-db -> dataset B
~~~

Với default `local` volume driver, dữ liệu gắn với host/Engine cụ thể. Một volume plugin/network filesystem có thể cung cấp shared storage khác, nhưng cần kiểm tra `Driver` và `Options` thật, không đoán từ tên.

### Dấu hiệu điển hình

- Job deploy được chuyển sang máy/VM mới.
- Docker context thay đổi.
- Docker Desktop switch giữa Linux backend/VM.
- CI runner ephemeral thay host giữa các lần deploy.
- Swarm service chạy trên node khác nhưng sử dụng driver local, dẫn tới dữ liệu khác host.

### Chẩn đoán

~~~bash
docker context show
docker info --format 'Engine={{.Name}} Root={{.DockerRootDir}}'
docker volume inspect TEN_VOLUME
~~~

**Không giải thích việc mountpoint có đường dẫn giống nhau là “cùng dữ liệu”** nếu đó là hai hosts khác nhau. Cần đối chiếu host identity, driver/plugin và storage backend.

## 21. Nhiều Compose files và biến môi trường có thể âm thầm đổi mount

Giả sử:

~~~yaml
# compose.yaml
services:
  api:
    image: example/app:1.0
    volumes:
      - ./data:/app/data
~~~

Một override:

~~~yaml
# compose.prod.yaml
services:
  api:
    volumes:
      - ./prod-data:/app/data
~~~

Lệnh:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

có thể cho mount source khác file base tùy **merge theo target** và đường dẫn được resolve theo **base Compose file đầu tiên** (khi dùng nhiều `-f`). Không nhìn một mình `compose.yaml` hoặc `compose.prod.yaml` rồi suy kết quả.

### Environment interpolation

~~~yaml
services:
  api:
    image: example/app:1.0
    volumes:
      - type: bind
        source: ${APP_DATA_HOST_PATH}
        target: /app/data
        bind:
          create_host_path: false
~~~

Nếu `APP_DATA_HOST_PATH` từ CI hoặc shell khác môi trường cũ, Compose có thể mount một directory khác hoặc báo lỗi. Kiểm tra model bằng:

~~~bash
docker compose config
docker compose config --environment
~~~

Lệnh `--environment` phụ thuộc Compose CLI version; nếu không được hỗ trợ, dùng `docker compose config` và kiểm tra biến runtime trong shell/CI theo quyền được phép. **Không in secrets vào log/terminal** khi xem env; biến đường dẫn thông thường và credential phải được xử lý khác nhau.

### Diễn giải an toàn

Chỉ thay mount trong Compose sau khi xác minh **cấu hình đã merge**, container ID thực và vị trí dữ liệu. Việc chỉnh một file override nhưng quên `-f` tương ứng có thể khiến deploy không thay đổi như kỳ vọng.

## 22. Xung đột mounts, nested mounts và path normalization

Không chỉ có một mount tại `/data`. Một container có thể có:

~~~text
Volume A -> /data
Bind B   -> /data/config
~~~

Khi app đọc `/data/config/app.yaml`, **mount ở đường dẫn con** có thể che nội dung tương ứng trong volume A. Nếu bạn chỉ inspect mount ở `/data`, sẽ hiểu sai data source thật.

### Các bước cần làm

1. Liệt kê **tất cả** entries trong `.Mounts`.
2. Xác định mountpoint khớp với target path **cụ thể nhất**.
3. Đối chiếu symlink và canonical path nếu ứng dụng có dùng.
4. Kiểm tra application current working directory nếu data path được viết tương đối.
5. Kiểm tra app/version có thay default path giữa hai image releases hay không.

Ví dụ:

~~~text
App writes: ./state/db.sqlite
WorkingDir: /app
Expected:   /app/state/db.sqlite
Mount:      /state
Actual:     file có thể ở container writable layer, không phải volume /state
~~~

Không dùng tên folder trùng nhau để đoán chúng là cùng mount. **Đường dẫn tuyệt đối bên trong container** mới là căn cứ.

## 23. “Không thấy” do permission, không phải do dữ liệu trống

Một process chạy UID/GID không đủ quyền có thể báo `Permission denied` hoặc app xử lý lỗi rồi trả kết quả “chưa có dữ liệu”. Dữ liệu vẫn tồn tại trên mount.

Kiểm tra **trong container app đang chạy**:

~~~bash
docker exec TEN_CONTAINER sh -c 'id; ls -ld /data; ls -la /data'
~~~

Nếu image không chứa `sh`/`ls` (ví dụ distroless), đừng ép cài tool vào production image. Có thể dùng công cụ observability/`docker cp` theo cơ chế đọc, hoặc một **helper container chỉ-read** được phê duyệt để xem volume (không chạy `chmod/chown` khi chưa hiểu mapping).

### Nguồn lỗi thường gặp

- App đổi từ root sang UID 10001 sau nâng cấp image.
- Named volume cũ có file owner UID 0 hoặc UID từ image khác.
- Bind source host do `-v` tạo được root ownership; app non-root không đọc/ghi được.
- Docker rootless hoặc `userns-remap` ánh xạ UID/GID khác ở host.
- ACL, POSIX permissions hoặc các cơ chế filesystem riêng.
- SELinux/AppArmor từ chối dù `ls -l` trông có vẻ cho phép.
- Mount `ro` không cho ghi; lỗi không phải dữ liệu biến mất.

**Không làm `chmod -R 777` hoặc `chown -R` trên production volume để sửa một lỗi chưa xác định.** Cách này có thể làm hỏng permission model hoặc DB, tạo rủi ro bảo mật và gây thời gian dừng lớn.

## 24. Read-only mount: có thể đọc được nhưng không ghi dữ liệu mới

Với volume:

~~~bash
docker run --rm \
  --mount type=volume,source=tr010-example,target=/data,readonly \
  alpine:3.21 ls -la /data
~~~

Với bind:

~~~yaml
services:
  api:
    image: example/app:1.0
    volumes:
      - type: bind
        source: ./data
        target: /app/data
        read_only: true
        bind:
          create_host_path: false
~~~

**Read-only là trạng thái hợp lệ** nếu app chỉ cần đọc config/seed. Nhưng nếu app cần ghi DB, logs hoặc uploads vào mount `ro`, lỗi write có thể làm các request sau không thấy dữ liệu mới.

Kiểm tra:

~~~bash
docker inspect --format '{{json .Mounts}}' TEN_CONTAINER
docker logs --tail 80 TEN_CONTAINER
~~~

`RW=false` trong inspect là bằng chứng quan trọng. Tuy vậy, lỗi ghi có thể đến từ permissions, quota, disk full hoặc filesystem khác, không chỉ mount `ro`.

## 25. SELinux và Docker Desktop: cùng path nhưng quyền khác

Trên Linux host bật SELinux, labeling có thể hạn chế container truy cập bind source dù Unix permissions thông thường cho phép.

Docker hỗ trợ `:z` và `:Z` cho một số bind-mount forms:

- `:z`: shared label theo mục đích dùng chung.
- `:Z`: private/unshared label cho container.

**Cảnh báo lớn:** Relabel host directories có thể ảnh hưởng cả host và container khác. **Không áp `:Z` tùy tiện lên `/home`, `/usr` hay host directory nhạy cảm**; tham khảo host policy, audit logs và hướng dẫn Docker. Một số backend/Swarm service có ngoại lệ về xử lý mount options.

Trên Docker Desktop:

- Host file sharing đi qua backend Linux VM với cơ chế riêng.
- Symlink, permissions, case-sensitivity, file watching/consistency có thể khác Linux native.
- Một path tồn tại trên shell host nhưng chưa được chia sẻ/được phép qua Desktop có thể tạo lỗi mount.

**Không phân loại mọi `Permission denied` là SELinux.** Kết hợp logs, app UID/GID, inspect, host filesystem/ACL và audit records theo quyền của người vận hành.

## 26. Dữ liệu DB cần đồng nhất phiên bản và cách dừng

Khi container DB trỏ tới volume cũ, không đủ chỉ thấy file `PG_VERSION` hoặc file database tồn tại. Cần thêm:

- Database engine **version/data format** có hỗ trợ mở volume cũ không?
- Service cũ còn ghi vào volume đồng thời không?
- Filesystem/user permissions có tương thích không?
- Volume chứa DB data directory đúng hay chỉ folder cha có subdirectory?
- Migration/schema đã được chạy đúng một lần/đã rollback hợp lệ chưa?
- Recovery mode/replication/wal/logs có cho phép đọc dữ liệu nhất quán không?

**Không mount cùng database directory vào hai server processes độc lập rồi cùng start để “xem có dữ liệu không”**. Nhiều database yêu cầu một writer độc quyền và có cơ chế recovery/lock rất cụ thể.

Để kiểm tra DB production, ưu tiên **read-only filesystem inventory, database-native backup/check tools, snapshot nhất quán** và DBA/runbook đúng engine/version. Xác nhận ownership trước khi dừng server hoặc thay data directory.

## 27. Quy trình tìm dataset cũ mà không động vào nội dung

### 27.1. Liệt kê volumes hiện có

~~~bash
docker volume ls
docker volume ls --filter driver=local
~~~

Đây chỉ là **metadata lookup**. Không nên kết luận volume nào “rỗng” dựa trên tên hoặc ngày tạo.

### 27.2. Inspect những volume nghi vấn

~~~bash
docker volume inspect TEN_VOLUME
docker volume inspect --format 'Name={{.Name}} Driver={{.Driver}} Mountpoint={{.Mountpoint}}' TEN_VOLUME
~~~

`Mountpoint` có thể là path do Engine/plugin quản lý; **đừng trực tiếp chỉnh sửa directory này**. Trên remote daemon, path thuộc host đó, không thuộc client.

### 27.3. Đối chiếu container reference

~~~bash
docker ps -a --filter volume=TEN_VOLUME
docker inspect --format '{{json .Mounts}}' TEN_CONTAINER
~~~

Lọc container theo volume hữu ích để tìm liên hệ, nhưng container cũ đã bị xóa có thể không còn reference. Một volume không có container dùng **không đồng nghĩa là được phép xóa**.

### 27.4. Nếu cần xác minh nội dung

Sử dụng **một helper container chỉ-read, image tin cậy** trên Engine tương ứng, đọc một vài file metadata/marker vô hại; không khởi động database hoặc chạy script “khởi tạo”:

~~~bash
docker run --rm \
  --mount type=volume,source=TEN_VOLUME,target=/inspect,readonly \
  alpine:3.21 sh -c 'id; ls -la /inspect'
~~~

Ví dụ này chỉ phù hợp khi volume có thể mount read-only, permission/driver cho phép và người vận hành được quyền truy cập. Nó **không đảm bảo snapshot nhất quán khi app đang ghi**. Với dữ liệu nhạy cảm, hạn chế output và audit truy cập.

## 28. Khôi phục an toàn: “chỉ đổi mount” hay cần sao chép?

Các tình huống:

| Bằng chứng | Hướng xử lý ưu tiên |
| --- | --- |
| Đúng dataset còn trong named volume cũ; container mới dùng volume khác | Đổi source mount **trở lại volume cũ**, sau khi đánh giá compatibility/writer. |
| Dữ liệu ở bind path cũ; Compose trỏ path mới | Khôi phục path config đúng, xác minh path tồn tại và ownership. |
| Image seed files bị bind rỗng che | Quyết định rõ app cần seed từ image hay host override; tạo container đúng design. |
| Dữ liệu nằm trong writable layer container cũ còn giữ | Cân nhắc trích xuất **read-only qua công cụ phù hợp**, backup; không xóa container cũ. |
| Anonymous volume cũ còn tồn tại | Xác định bằng inspect/backup/metadata trước khi gắn bằng tên thực. |
| Dữ liệu source đã bị xóa hoặc hỏng thật | Chuyển sang backup/snapshot/DB recovery runbook, không coi mount fix là đủ. |
| Dữ liệu đã được app mới ghi ở source mới | Cần **reconcile/merge** với dữ liệu cũ theo nghiệp vụ, không ghi đè mù quáng. |

### Một nguyên tắc phục hồi

**Đừng chép dữ liệu DB sống bằng `cp -r`/`tar` rồi xem đó là backup nhất quán**. Nếu có active writer, filesystem copy có thể lấy các file ở những thời điểm khác nhau. Cần dừng writer/quiesce hoặc dùng database-native backup và snapshot được engine hỗ trợ, thử restore riêng rồi mới switch.

### Tránh clone mà không kiểm tra

Một helper container có thể copy giữa hai volumes, nhưng hành động này dễ ghi đè và thay ownership. Trong bài troubleshooting, chỉ trình bày **kiểm tra read-only**. Việc copy/restore thực tế phải thuộc runbook có backup, staging validation và người có quyền phê duyệt.

## 29. Một checklist điều tra 10 phút đầu

| Thời điểm | Thu thập | Câu hỏi |
| --- | --- | --- |
| 0–2 phút | Context/Engine, incident timeline, deploy ID | Có đổi host hoặc môi trường không? |
| 2–4 phút | Compose effective config, container IDs, image version | Container mới khác cũ ở những gì? |
| 4–6 phút | `.Mounts` Type/Source/Name/Destination/RW | App đang thực sự mount dataset nào? |
| 6–8 phút | Volumes list/inspect, host bind path, app data path | Dữ liệu cũ đang ở volume/path nào? |
| 8–10 phút | Read-only metadata, logs/errors/permissions | Là sai nguồn, bị che, sai quyền hay có mất/hỏng thật? |

Con số phút chỉ gợi ý **thứ tự ưu tiên**, không phải SLA hoặc cam kết thời gian. Một production DB lớn/remote storage có thể cần điều tra lâu hơn và phải ưu tiên bảo toàn tính nhất quán.

### Các lệnh tóm tắt (đọc-only)

~~~bash
docker context show
docker info --format 'Engine={{.Name}} Root={{.DockerRootDir}}'
docker ps -a
docker inspect --format '{{json .Mounts}}' TEN_CONTAINER
docker inspect --format '{{json .Config.Labels}}' TEN_CONTAINER
docker volume ls
docker volume inspect TEN_VOLUME
docker logs --tail 80 TEN_CONTAINER
docker compose config
~~~

`docker compose config` chỉ chạy khi bạn đang dùng đúng Compose inputs; không “bắt buộc” trên một container tạo bằng `docker run`.

## 30. Lab A — tạo dataset thật ở named volume và cố tình đọc volume sai

Lab này dùng **Alpine 3.21** với một file marker nhỏ, không sử dụng database thật, không mount host secrets hoặc Docker socket.

### Điều kiện và an toàn

- Docker Engine local/lab có quyền tạo Docker volumes và containers.
- Docker context **không trỏ tới production**.
- Hai tên `tr010-original`, `tr010-other` và container `tr010-reader` **chưa được dùng**.
- Có thể pull image `alpine:3.21` hoặc image đã có ở cache.
- Lệnh `docker volume rm` cuối bài **chỉ được chạy nếu đúng hai volume bạn vừa tạo cho lab, đã kiểm tra và không chứa dữ liệu cần giữ**.

### Preflight

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker volume ls
docker ps -a --filter name=tr010-
~~~

Nếu tên lab đã tồn tại, **đổi prefix thống nhất** trước khi chạy; không dùng `docker volume rm` để giải phóng tên.

### Bước 1 — Tạo hai named volumes

~~~bash
docker volume create tr010-original
docker volume create tr010-other
docker volume inspect tr010-original tr010-other
~~~

Hai volume cùng loại `local` trên một Engine có thể có mountpoint gần nhau, nhưng là **hai nguồn dữ liệu khác nhau**.

### Bước 2 — Ghi một marker vô hại vào volume gốc

~~~bash
docker run --rm \
  --mount type=volume,source=tr010-original,target=/data \
  alpine:3.21 \
  sh -c 'printf "source=original\nrecord=order-42\n" > /data/marker.txt'
~~~

Kiểm tra chỉ-read:

~~~bash
docker run --rm \
  --mount type=volume,source=tr010-original,target=/data,readonly \
  alpine:3.21 cat /data/marker.txt
~~~

Output mong đợi:

~~~text
source=original
record=order-42
~~~

**Điểm cốt lõi:** `--rm` xóa container tạm đã chạy; named volume và marker vẫn tồn tại.

## 31. Lab A — cố tình gắn nhầm volume và điều tra

### Bước 3 — Tạo reader mount vào volume khác

~~~bash
docker run -d --name tr010-reader \
  --mount type=volume,source=tr010-other,target=/data,readonly \
  alpine:3.21 sleep 600
~~~

Vì `tr010-other` là volume riêng và chưa được ghi marker, container reader **không thấy** file từ `tr010-original`.

~~~bash
docker exec tr010-reader sh -c \
  'ls -la /data; if test -e /data/marker.txt; then echo "UNEXPECTED marker found"; else echo "EXPECTED missing marker"; fi'
~~~

### Bước 4 — Đọc metadata trước khi sửa

~~~bash
docker inspect --format '{{json .Mounts}}' tr010-reader
docker inspect --format 'Image={{.Image}} Status={{.State.Status}}' tr010-reader
docker volume inspect tr010-original tr010-other
~~~

Bạn phải thấy mount reader có:

~~~text
Type=volume
Name=tr010-other
Destination=/data
RW=false
~~~

**Chẩn đoán:** Application path đúng `/data`, quyền đọc phù hợp, nhưng **volume name sai**. Đây không phải bằng chứng `tr010-original` đã bị xóa.

### Bước 5 — Sửa source bằng container mới, không copy dữ liệu

~~~bash
docker stop tr010-reader
docker rm tr010-reader

docker run -d --name tr010-reader \
  --mount type=volume,source=tr010-original,target=/data,readonly \
  alpine:3.21 sleep 600

docker inspect --format '{{json .Mounts}}' tr010-reader
docker exec tr010-reader cat /data/marker.txt
~~~

Output nay có marker đã được ghi từ bước 2. Bạn chỉ **đổi mount source** bằng cách tạo lại reader; **không có lệnh copy/chuyển dữ liệu** giữa hai volumes.

**Lưu ý production:** Recreate container gắn database volume thật có yêu cầu dừng writer, version/schema compatibility, backup và kế hoạch rollout. Lab Alpine chỉ đọc marker nên không thay thế DB recovery runbook.

## 32. Lab A — kiểm tra độc lập và dọn tài nguyên

### Xác nhận hai volumes khác nhau

~~~bash
docker run --rm \
  --mount type=volume,source=tr010-other,target=/data,readonly \
  alpine:3.21 ls -la /data

docker run --rm \
  --mount type=volume,source=tr010-original,target=/data,readonly \
  alpine:3.21 cat /data/marker.txt
~~~

Nếu kết quả khác dự kiến, xem lại thực tế tool outputs; không ép xóa/ghi đè volume.

### Dọn container trước

~~~bash
docker stop tr010-reader
docker rm tr010-reader
~~~

### Chỉ xóa volumes lab khi đã xác minh đúng ownership

~~~bash
docker volume inspect tr010-original tr010-other
docker ps -a --filter volume=tr010-original
docker ps -a --filter volume=tr010-other
~~~

Nếu chắc chắn hai volumes chỉ chứa marker lab và **không được container nào dùng**, có thể dọn:

~~~bash
docker volume rm tr010-original tr010-other
~~~

**Không dùng** `docker volume prune` hoặc `docker system prune --volumes` để dọn lab. Nếu có bất kỳ nghi ngờ volume thuộc một công việc khác, **giữ nguyên** và báo owner.

## 33. Lab B — tái hiện bind mount trỏ sai thư mục

Lab tiếp theo tạo một Compose project riêng, không có named volume/database/port. Dữ liệu là một marker trong thư mục bạn chủ động tạo trên host.

### Cấu trúc

~~~text
tr010-bind-lab/
├── compose.yaml
├── expected-data/
│   └── marker.txt
└── other-data/
    └── marker.txt
~~~

Các file này là **đầu vào học viên tự tạo trong thư mục thực hành**. Việc soạn Markdown bài học không tạo thêm file nào ngoài hai file được giao.

### Tạo thư mục và markers trên Bash/Zsh

~~~bash
mkdir -p tr010-bind-lab/expected-data tr010-bind-lab/other-data
cd tr010-bind-lab
printf 'source=expected\n' > expected-data/marker.txt
printf 'source=other\n' > other-data/marker.txt
~~~

Nếu dùng PowerShell:

~~~powershell
New-Item -ItemType Directory -Force .\tr010-bind-lab\expected-data
New-Item -ItemType Directory -Force .\tr010-bind-lab\other-data
Set-Location .\tr010-bind-lab
Set-Content -LiteralPath .\expected-data\marker.txt -Value 'source=expected'
Set-Content -LiteralPath .\other-data\marker.txt -Value 'source=other'
~~~

**Không dùng thư mục đang chứa dữ liệu cá nhân hoặc production.** `tr010-bind-lab` phải là một lab directory mới mà bạn sở hữu.

## 34. Lab B — Compose fail-fast với bind source đã biết

Nội dung `compose.yaml`:

~~~yaml
name: tr010binddemo

services:
  reader:
    image: alpine:3.21
    command: ["sleep", "600"]
    volumes:
      - type: bind
        source: ./expected-data
        target: /data
        read_only: true
        bind:
          create_host_path: false
~~~

**Giải thích:**

- `source: ./expected-data` được Compose resolve theo base project/file.
- `target: /data` là path trong container.
- `read_only: true` giảm rủi ro reader làm thay đổi marker trên host.
- `create_host_path: false` làm Compose báo lỗi nếu source host path không tồn tại thay vì tự tạo thư mục rỗng.
- `command: sleep 600` chỉ giữ container sống trong khoảng thời gian hữu hạn để quan sát.

### Chạy và kiểm chứng source đúng

~~~bash
docker context show
docker compose config
docker compose up -d
docker compose ps -a
docker compose exec -T reader cat /data/marker.txt
~~~

Kỳ vọng:

~~~text
source=expected
~~~

Đọc mount thực từ container ID. Trên Bash/Zsh:

~~~bash
cid=$(docker compose ps -q reader)
docker inspect --format '{{json .Mounts}}' "$cid"
~~~

Trên PowerShell:

~~~powershell
$cid = docker compose ps -q reader
docker inspect --format '{{json .Mounts}}' $cid
~~~

Kiểm tra `Source` trỏ tới **thư mục expected-data thực** và `Destination=/data`, `RW=false`.

## 35. Lab B — đổi nhầm source để tái hiện lỗi

Trong `compose.yaml` vừa tạo, **chỉ thay**:

~~~yaml
# Trước:
source: ./expected-data

# Sau:
source: ./other-data
~~~

Đây là **đoạn thay đổi minh họa**, không phải toàn bộ Compose file. Vì `other-data` đã tồn tại, cấu hình vẫn hợp lệ và container có thể chạy; đó là điểm quan trọng của tình huống.

### Triển khai lại trong lab

~~~bash
docker compose config
docker compose up -d --force-recreate
docker compose exec -T reader cat /data/marker.txt
~~~

Output:

~~~text
source=other
~~~

Trong khi file dữ liệu đúng **vẫn còn**:

~~~bash
cat expected-data/marker.txt
~~~

PowerShell tương đương:

~~~powershell
Get-Content -LiteralPath .\expected-data\marker.txt
~~~

**Kết luận dựa trên bằng chứng:**

- File source ở host vẫn có `source=expected`.
- Container mới nhìn thấy `source=other`.
- `docker inspect .Mounts` cho thấy bind source thực đã thay đổi.
- Không có cơ sở kết luận Docker xóa dữ liệu gốc; container chỉ đang đọc **thư mục khác**.

### Sửa lại

Đổi `source: ./other-data` về `source: ./expected-data` rồi:

~~~bash
docker compose config
docker compose up -d --force-recreate
docker compose exec -T reader cat /data/marker.txt
~~~

Output trở lại `source=expected`. Khi production có writer hoặc service stateful, **không tự `--force-recreate`** mà phải có kế hoạch dừng/quiesce, backup và rollback.

## 36. Lab B — path không tồn tại và cách fail-fast bảo vệ dữ liệu

Giả sử ai đó gõ nhầm:

~~~yaml
volumes:
  - type: bind
    source: ./expectedd-data
    target: /data
    read_only: true
    bind:
      create_host_path: false
~~~

Vì `expectedd-data` không tồn tại và `create_host_path: false`, Compose/Engine sẽ **báo lỗi tạo container** thay vì âm thầm dùng một host folder mới rỗng.

**Tại sao lỗi ngay lúc start lại tốt?** Với một ứng dụng stateful, chạy trên một folder rỗng có thể dẫn tới tự tạo DB mới, migration sai và tạo thêm state cần reconcile. Fail-fast giúp người vận hành phát hiện typo trước khi app khởi tạo dữ liệu.

**Không tạo thư mục `expectedd-data` chỉ để bắt lỗi biến mất.** Phải sửa lại đúng `expected-data`.

### Dọn đúng Compose project

Trong `tr010-bind-lab`:

~~~bash
docker compose ps -a
docker compose down
~~~

Các file `expected-data/marker.txt` và `other-data/marker.txt` vẫn tồn tại **trên host**. `docker compose down` xóa container/network của project theo cấu hình; không tự xóa host bind directories.

Khi không cần nữa, người học có thể tự xóa **đúng thư mục lab do mình tạo** theo hệ điều hành, sau khi kiểm tra không chứa dữ liệu khác. Không xóa host directory bằng cách nhầm lẫn với Docker volume cleanup.

## 37. Lab C tùy chọn — image content bị che, volume copy-up khác bind

Lab này giải thích hiện tượng mà nhiều người nhầm là “Docker tự xóa seed files”.

### Tạo một image có file mặc định

Trong **thư mục thực hành riêng** với một `Dockerfile`:

~~~dockerfile
FROM alpine:3.21
RUN mkdir -p /demo && printf 'source=image\n' > /demo/seed.txt
CMD ["cat", "/demo/seed.txt"]
~~~

Build:

~~~bash
docker build -t tr010-seed:1.0 .
docker run --rm tr010-seed:1.0
~~~

Kỳ vọng `source=image`.

### Kiểm tra empty named volume copy-up

Chỉ dùng tên chưa tồn tại:

~~~bash
docker volume create tr010-seed-data
docker run --rm \
  --mount type=volume,source=tr010-seed-data,target=/demo \
  tr010-seed:1.0
~~~

Trong điều kiện volume thật sự **rỗng** và Docker copy-up mặc định, bạn vẫn đọc được `source=image` vì file `seed.txt` được sao chép từ image vào volume lúc gắn.

### Kiểm tra không copy-up

~~~bash
docker volume create tr010-nocopy
docker run --rm \
  --mount type=volume,source=tr010-nocopy,target=/demo,volume-nocopy \
  tr010-seed:1.0
~~~

Command mặc định `cat /demo/seed.txt` có thể **thất bại** vì volume rỗng che `seed.txt` và `volume-nocopy` ngăn copy-up. Container exit nonzero ở bước này là **kết quả mong đợi cho minh họa**, không phải image đã bị hỏng.

### Đối chiếu với bind rỗng

Tạo một host folder rỗng `./empty-bind` trong thư mục lab, rồi:

~~~bash
docker run --rm \
  --mount type=bind,source="$(pwd)/empty-bind",target=/demo,readonly \
  tr010-seed:1.0
~~~

File trong image cũng bị **che**, vì bind mount không copy-up. Lệnh này dành cho Bash/Zsh với Docker Engine local/host path thích hợp; PowerShell cần chuẩn hóa absolute path theo môi trường và Docker Desktop host sharing.

### Dọn đúng artifact lab

~~~bash
docker volume inspect tr010-seed-data tr010-nocopy
docker ps -a --filter volume=tr010-seed-data
docker ps -a --filter volume=tr010-nocopy
~~~

Khi chắc chắn đúng volumes lab và không có container đang dùng:

~~~bash
docker volume rm tr010-seed-data tr010-nocopy
docker image rm tr010-seed:1.0
~~~

**Không chạy** nếu các tên trùng artifact của người khác; chỉ dọn resource bạn tạo. Nếu còn container dùng image, `docker image rm` có thể thất bại — không ép xóa toàn cục.

## 38. Case study: project name đổi làm database giống như “reset”

### Bối cảnh

Trước deploy:

~~~text
docker compose -p orders up -d
Actual volume: orders_db-data
Dataset: có 120.000 đơn hàng
~~~

Sau khi chuyển CI script:

~~~text
COMPOSE_PROJECT_NAME=orders-canary
Actual volume: orders-canary_db-data
Dataset: trống, app khởi tạo cấu trúc mới
~~~

Ứng dụng kết nối được DB và không báo lỗi, nhưng API hiển thị không có đơn hàng.

### Phân tích nguyên nhân

1. Cùng logical volume key `db-data` trong Compose.
2. **Khác Compose project name** nên tên volume thực khác.
3. Named volume cũ không tự bị xóa.
4. DB image có thể khởi tạo một database mới trên volume rỗng.
5. Cần xác minh có writes mới trên canary volume hay không trước khi chuyển trở lại.

### Hướng khắc phục

- Inspect container mới: `.Mounts[].Name`.
- So sánh cả hai volumes bằng `docker volume inspect` và kiểm tra **read-only** metadata khi được phép.
- Xác nhận tính tương thích DB engine, schema version, backup và writer lifecycle.
- Sửa project name hoặc khai báo **external volume** có tên cố định theo thiết kế.
- Recreate/rollout container dùng đúng volume sau khi dừng/quiesce writer.
- Nếu volume canary có dữ liệu mới, **không xóa/ghi đè**, cần reconcile theo nghiệp vụ.

**Bằng chứng khắc phục:** Container mới inspect cho đúng volume name, DB-native checks xác minh records nhất quán, app query đúng và không còn write vào dataset sai.

## 39. Case study: đường dẫn bind có typo, Docker tự tạo folder rỗng

Một nhóm chạy:

~~~text
Expected source: /srv/orders/data
Actual source:   /srv/orders/dtaa
Mount target:    /var/lib/orders
~~~

Vì dùng `docker run -v` hoặc Compose bind short syntax, source không tồn tại có thể được tạo thành **directory rỗng**. Ứng dụng vẫn start, dữ liệu cũ không xuất hiện và thậm chí ứng dụng ghi dữ liệu mới vào folder sai.

### Bằng chứng

~~~bash
docker inspect --format '{{json .Mounts}}' TEN_CONTAINER
~~~

Source path hiện `/srv/orders/dtaa` thay vì `/srv/orders/data`. Đối chiếu host source theo daemon context, không chỉ so trên laptop khác máy.

### Hướng khắc phục

1. Tạm ngừng writer nếu cần ngăn phát sinh state mới ở folder sai.
2. Bảo toàn snapshot/backup dữ liệu từ cả path đúng lẫn path sai khi có writes.
3. Cấu hình lại source đúng.
4. Dùng `--mount type=bind` mặc định fail khi source thiếu hoặc Compose long syntax `bind.create_host_path: false`.
5. Thêm preflight kiểm tra source existence, owner, marker file và expected path.

**Không tự xóa folder `dtaa` vì tưởng đó là đồ rác**. Nó có thể đã chứa dữ liệu hợp lệ được viết trong khoảng incident.

## 40. Case study: image mới đổi data directory nhưng Compose chưa đổi

Phiên bản A của ứng dụng ghi:

~~~text
/app/data/db.sqlite
~~~

Phiên bản B chuyển sang:

~~~text
/var/lib/app/data/db.sqlite
~~~

Compose vẫn mount:

~~~yaml
volumes:
  - data:/app/data
~~~

Nếu app B ghi vào path mới ngoài volume, container writable layer có thể giữ database mới; khi container bị recreate, dữ liệu này sẽ biến mất. Volume `data` cũ vẫn còn chứa dataset từ phiên bản A.

### Phân tích

- **Mount Source đúng**, nhưng **Destination không còn khớp application data directory**.
- Logs có thể ghi “created new database” mà không báo lỗi mount.
- Mount không tự đi theo app data directory khi image nâng cấp.

### Hướng khắc phục

- Trước rollout, đọc release notes để biết path/migration thay đổi.
- So sánh effective application configuration với `docker inspect .Mounts`.
- Giữ container cũ còn nguyên để trích xuất dữ liệu mới từ writable layer **nếu đã có writes**, tránh xóa vội.
- Khôi phục/migrate dữ liệu theo runbook của ứng dụng, backup và test.
- Sửa target mount cho version B rồi kiểm tra persistence bằng recreate trong staging.

**Một bài kiểm thử cần có:** Tạo một record hợp lệ, recreate container với cùng persistent store, xác nhận record vẫn tồn tại.

## 41. Case study: volume có file nhưng app non-root không đọc được

Image A chạy UID 0, tạo files với owner root trong volume. Image B harden bằng `USER 10001:10001`.

Sau upgrade:

~~~text
docker inspect: đúng named volume
docker exec ... ls -la: file vẫn tồn tại
application log: permission denied
UI: không tải được dữ liệu
~~~

### Phân tích

Đây **không phải mount sai nguồn**, dù triệu chứng ban đầu rất giống. Cần xem UID/GID/ACL/SELinux/userns mapping và quyền trên **toàn đường dẫn cha**, không chỉ file cuối.

### Hướng xử lý

- Xác định user thực của process và filesystem owner/mode/ACL.
- Kiểm tra rootless/userns remapping có biến đổi host UID không.
- Đánh giá giải pháp ownership/ACL tối thiểu, dùng migration job được phê duyệt nếu cần.
- Không `chmod -R 777`/`chown -R` hoặc tự tắt SELinux như phản xạ.
- Tạo thử trong staging bằng bản sao dữ liệu, test đọc/ghi rồi mới rollout.

**Bài học:** `File exists` và `Application can read` là hai mệnh đề khác nhau.

## 42. Case study: mount rỗng che dữ liệu mặc định trong image

Dockerfile:

~~~dockerfile
FROM alpine:3.21
COPY defaults/ /app/defaults/
~~~

Compose:

~~~yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - ./local-defaults:/app/defaults
~~~

Nếu `./local-defaults` rỗng, app có thể không tìm thấy template/config đã nằm sẵn trong image.

### Đừng hiểu nhầm

- Dockerfile `COPY` vẫn có thể đúng; image không nhất thiết bị build hỏng.
- Bind mount **che** nội dung image ở destination.
- Xóa bind mount trong Compose có thể làm file của image “xuất hiện lại” khi **tạo container mới**.
- Với empty Docker volume, copy-up mặc định có thể cho kết quả khác.

### Quyết định thiết kế

Nếu mục tiêu chỉ override **một file** config, nên mount đúng file tại một path cụ thể hoặc dùng cơ chế app config layers, không mount cả thư mục trống lên thư mục mặc định của image.

## 43. Case study: cùng tên volume trên host CI và production

Một pipeline dùng:

~~~bash
docker context show
docker volume ls
~~~

Trên CI runner, volume `app-data` tồn tại và có metadata gần giống production. Tuy nhiên production container lại dùng daemon trên host khác. Hai host có local driver volumes **độc lập**.

**Vấn đề:** Công cụ CI kiểm tra volume trên **daemon không phải nơi app đang chạy**, rồi kết luận volume production an toàn.

**Cách sửa:**

1. Mọi inventory record phải ghi daemon/host/context identity.
2. Khi dùng Docker Desktop/remote context phải xác minh source thuộc host/VM nào.
3. Với multi-node orchestration, dùng shared/persistent storage driver đúng yêu cầu và chính sách rescheduling.
4. Đừng chỉ dựa vào volume name; dùng driver/options/mount source/labels và application-level data checks.

**Không mang ý nghĩa một volume local được tự động nhân bản sang node khác khi tên giống nhau.**

## 44. Bảng xử lý sự cố theo triệu chứng

| Triệu chứng | Giả thuyết ưu tiên | Cách xác minh không phá dữ liệu |
| --- | --- | --- |
| Sau `up` thấy database trống | Compose project prefix khác. | Inspect `.Mounts[].Name`, project labels, `volume ls`. |
| Tên volume đúng nhưng dữ liệu khác | Daemon host/context khác hoặc driver khác. | `docker context show`, `docker info`, `volume inspect`. |
| Bind path cũ có file, app thấy folder rỗng | Source sai/typo hoặc path resolve khác. | `docker inspect .Mounts`, `docker compose config`. |
| `-v` cho source không tồn tại nhưng container vẫn start | Docker tự tạo host directory. | Kiểm tra Source host path, dùng `--mount` fail-fast. |
| Compose relative path đổi khi thêm override file | Multiple `-f` base path/`--project-directory`. | Xem lệnh CLI thực và `docker compose config`. |
| File image có khi chạy không mount, mất khi mount | Mount che nội dung image. | So sánh container từ cùng image có/không mount. |
| Empty named volume ban đầu có seed file | Docker copy-up image data. | Đọc volume contents, xem copy-up semantics. |
| Empty named volume thiếu seed file | `volume-nocopy` hoặc image path không có file. | Xem mount opts/image filesystem. |
| Data còn nhưng app báo `Permission denied` | UID/GID/ACL/SELinux/userns. | `id`, `ls -la`, audit/LSM, kiểm RW. |
| App đọc dữ liệu cũ nhưng ghi không được | Mount `ro`, filesystem full hoặc quyền. | `.Mounts[].RW`, logs, host disk/quota. |
| Container recreate mất file mới | File đã ghi ở writable layer. | So sánh app data path với mount destination, giữ container cũ. |
| Volume tồn tại nhưng không có container nào dùng | Có thể là orphaned volume cần phục hồi. | `volume inspect`, backup/metadata, read-only sample. |
| Anonymous volume cũ không tự gắn lại sau `down/up` | Không có tên ổn định. | Inspect/history, tìm volume IDs, không prune. |
| `docker compose down -v` xong dữ liệu biến mất thật | Named/anonymous volume thuộc project bị xóa theo lệnh. | Kiểm tra backups, storage snapshots; không tạo giả dữ liệu. |
| `docker volume inspect` có Mountpoint nhưng shell local không thấy | Remote Docker daemon/Desktop VM. | Xác định đúng daemon host, không hardcode host path. |
| Container chạy nhưng đọc dữ liệu của environment khác | DB URL/env override, không phải mount. | App config hiệu lực, credentials theo quyền được phép. |
| Có hai mounts `/data` và `/data/config` | Nested mount che phần path. | Inspect tất cả Mounts, chọn prefix cụ thể nhất. |
| File config mount vào path nhưng app báo directory | Short-syntax bind tự tạo source directory. | Kiểm tra kiểu source path, dùng fail-fast. |
| Storage driver/plugin trả lỗi I/O | Backend/NFS/network storage gặp sự cố. | Driver logs, backend health, không coi là volume trống. |
| SQLite file có nhưng schema mới trống | App đang mở file khác hoặc tự tạo DB mới. | Log resolved DB path, file metadata, open handles nếu được phép. |
| DB báo incompatible data directory | Data format/engine version không phù hợp. | Release notes, DB-native diagnostics và backup; không ép start. |

### Lỗi tưởng giống nhau nhưng cách sửa khác nhau

| Tình huống | Cần đổi cái gì? |
| --- | --- |
| `Name` sai | Sửa named volume source/external reference. |
| `Source` bind sai | Sửa host path/Compose base path sau khi kiểm chứng. |
| `Destination` sai | Sửa container target hoặc application data directory. |
| `RW=false` nhưng cần ghi | Xác định policy và cấp write có kiểm soát. |
| UID/GID sai | Thiết kế permissions/ownership migration. |
| Data đã hỏng | DB recovery/backup, không chỉ đổi mount. |

## 45. Những anti-pattern nên tránh

- **Kết luận mất dữ liệu khi chỉ nhìn UI rỗng** mà không kiểm tra mount và dữ liệu gốc.
- **Chạy `docker compose down -v` để “reset lại”** khi đang điều tra DB không thấy dữ liệu.
- **Chạy `docker volume prune` vì thấy nhiều volume không tên**.
- **Gắn source mới với `-v` để Docker tự tạo folder** mà không kiểm tra directory trước.
- **Chỉ nhìn Compose source file**, không xem effective config sau merge/interpolation.
- **Chỉ nhìn logical volume key**, bỏ qua Compose project name/actual volume name.
- **Sửa host path trong laptop** trong khi Docker CLI nhắm tới remote daemon.
- **Coi `mountpoint` ở `/var/lib/docker/...` là đường dẫn an toàn để copy/xóa trực tiếp**.
- **Xem `Config.Volumes` là danh sách mounts thực**, thay vì dùng `.Mounts`.
- **Vội `chmod -R 777`/`chown -R`** để biến mất lỗi permission.
- **Dùng một lúc hai DB writers trên cùng data directory** để xác minh tính toàn vẹn.
- **Copy raw DB files từ volume đang ghi liên tục** rồi coi là backup nhất quán.
- **Cho rằng một volume đã được named thì không thể bị xóa hoặc hỏng**.
- **Cho rằng named volume cũ tự cập nhật seed contents từ image version mới**.
- **Cho rằng `read_only: true` là nguyên nhân duy nhất của mọi lỗi ghi** mà bỏ qua quota, ownership và SELinux.
- **Đổi mount rồi không kiểm thử recreate**; lỗi chỉ lộ ra ở lần deploy tiếp theo.

## 46. Bài tập tự kiểm tra

**Câu 1.** Một container mới không thấy dữ liệu cũ. Lệnh Docker đầu tiên nên xác nhận điều gì?

*Gợi ý:* Docker context/daemon, container identity và mount metadata; tránh xóa/chạy lại.

**Câu 2.** `Source` của bind mount và `Destination` khác nhau ở đâu?

*Gợi ý:* Source là host path được daemon dùng; Destination là path trong container.

**Câu 3.** Trong `.Mounts`, trường nào cho biết named volume thực được gắn?

*Gợi ý:* `Type=volume` và `Name` của volume.

**Câu 4.** `Config.Volumes` có phải danh sách toàn bộ mounts thực tế?

*Gợi ý:* Không. Dùng `.Mounts` để xem mount thực do Docker báo.

**Câu 5.** Tại sao `docker volume ls` ở laptop có thể không thấy volume production?

*Gợi ý:* Context đang nhắm daemon khác hoặc Docker Desktop/remote backend.

**Câu 6.** Docker Engine có tự copy dữ liệu vào **empty named volume** khi mount trên image directory đã có file không?

*Gợi ý:* Có theo mặc định, trừ trường hợp đặc biệt như `volume-nocopy`.

**Câu 7.** Bind mount một host folder rỗng vào image directory đã có file thì sao?

*Gợi ý:* Dữ liệu image tại path bị che, không tự copy vào host folder.

**Câu 8.** `docker run -v /missing:/data` và `--mount type=bind,source=/missing,target=/data` khác gì khi source không tồn tại?

*Gợi ý:* `-v` có thể tự tạo directory; `--mount` mặc định báo lỗi.

**Câu 9.** Compose short syntax `./data:/data` có thể tự tạo host source thiếu không?

*Gợi ý:* Có; long syntax `bind.create_host_path: false` giúp fail-fast.

**Câu 10.** Project name đổi từ `orders` sang `orders-v2` có thể làm gì với volume `db-data`?

*Gợi ý:* Tạo/mount volume khác tên theo project prefix.

**Câu 11.** `external: true` khác gì so với chỉ có `name: fixed-name`?

*Gợi ý:* External yêu cầu resource có sẵn và không để Compose quản lý lifecycle theo cách thông thường.

**Câu 12.** Một volume không còn container nào dùng có được tự động coi là rác không?

*Gợi ý:* Không. Nó có thể chứa dataset cần khôi phục.

**Câu 13.** App ghi `/app/state/db.sqlite` nhưng volume mount ở `/data`. Sau recreate có rủi ro gì?

*Gợi ý:* File ở writable layer không được persist qua xóa/recreate.

**Câu 14.** File có tồn tại nhưng app báo permission denied. Có đủ bằng chứng volume rỗng không?

*Gợi ý:* Không; kiểm UID/GID, ACL, LSM, read-only.

**Câu 15.** Có thể dùng `docker compose config` thay cho `docker inspect .Mounts` không?

*Gợi ý:* Không. Một cái là model kỳ vọng, một cái là runtime mount metadata.

**Câu 16.** Khi mount khác được gắn vào `/data/config`, app đọc `/data/config/x` dùng source nào?

*Gợi ý:* Mount ở path khớp cụ thể nhất có thể che nội dung dưới mount `/data`.

**Câu 17.** Muốn khôi phục một DB volume cũ, có nên start song song DB mới và cũ cùng mount rw data directory?

*Gợi ý:* Không; dùng runbook DB và chỉ một writer theo semantics của engine.

**Câu 18.** Dữ liệu mới đã được ghi vào volume sai trong thời gian incident; có thể xóa volume sai ngay khi chuyển về source cũ không?

*Gợi ý:* Không. Cần bảo toàn và reconcile các thay đổi.

**Câu 19.** `docker compose down` có mặc định xóa named volumes không? Còn `down -v`?

*Gợi ý:* `down` không; `-v` yêu cầu xóa các volume thuộc phạm vi theo Docker Compose semantics.

**Câu 20.** Lỗi do đổi phiên bản image làm data directory thay đổi nên được phòng ngừa bằng gì?

*Gợi ý:* Release note review, config-to-mount validation, test persistence qua recreate và backup.

## 47. Checklist troubleshooting và phòng ngừa lỗi mount

- [ ] Xác nhận Docker context/Engine/host chính xác trước thao tác.
- [ ] Không chạy `prune`, `down -v`, `rm -v` hoặc xóa host path khi chưa biết dữ liệu gốc.
- [ ] Thu thập container ID, image version/digest, Compose project/service labels.
- [ ] Đọc mọi `.Mounts` với `Type/Name/Source/Destination/RW`.
- [ ] Đối chiếu `Destination` với data directory thực ứng dụng đang dùng.
- [ ] Kiểm tra working directory, env, config, symlinks và nested mounts.
- [ ] Phân biệt container writable layer, named/anonymous volume, bind và tmpfs.
- [ ] Với named volume, kiểm tra **tên thực**, không chỉ logical key ở Compose.
- [ ] Kiểm tra project name từ `-p`, `COMPOSE_PROJECT_NAME`, top-level `name:` và directory.
- [ ] Xác định volume là Compose-managed hay `external: true`.
- [ ] Với bind, kiểm tra source path **trên daemon host/backend**.
- [ ] Dùng `docker compose config` để xác nhận paths sau merge/interpolation.
- [ ] Ưu tiên `--mount type=bind` hoặc `bind.create_host_path: false` để phát hiện missing source.
- [ ] Hiểu mount có thể che file của image; empty volume có copy-up, bind không copy-up.
- [ ] Kiểm tra `volume-nocopy`/`volume.nocopy` nếu thiếu seed.
- [ ] Không chỉ dựa vào file existence; kiểm tra UID/GID/ACL/read-only/SELinux.
- [ ] Khi data source sai, kiểm tra có dữ liệu mới phát sinh ở source sai không.
- [ ] Có backup/snapshot nhất quán và ứng dụng/DB engine recovery runbook.
- [ ] Không chạy hai DB writers vào cùng data directory để “test”.
- [ ] Trước khi chuyển volume, kiểm tra compatibility image/DB version/schema.
- [ ] Không chỉnh trực tiếp Docker-managed volume mountpoint nếu không có thủ tục hạ tầng.
- [ ] Có bước kiểm tra bằng container/helper read-only trên lab hoặc bản sao.
- [ ] Sau sửa, inspect đúng **container mới** và xác minh dữ liệu bằng application-level tests.
- [ ] Test recreate/redeploy giữ nguyên dữ liệu trong staging/CI.
- [ ] Có ownership, labeling, backup và retention cho persistent volumes.
- [ ] Có cảnh báo khi Compose project name, bind source hay mount destination đổi bất thường.
- [ ] Không xóa anonymous volume chỉ vì tên dài/không có container gắn.
- [ ] Dọn tài nguyên lab theo tên cụ thể; không dọn Docker daemon toàn cục.

## 48. Kết luận: mount sai khiến dữ liệu “ẩn”, không nhất thiết mất

Khi ứng dụng mới không thấy dữ liệu sau deploy/recreate, **cách phản ứng an toàn nhất là truy vết dữ liệu từ ứng dụng tới container mount rồi tới Docker host/storage**. Cùng một image, cùng một path trong app có thể trỏ tới những nguồn khác nhau nếu Compose project, volume name, bind source hoặc Docker context đã đổi.

Lệnh `docker inspect --format '{{json .Mounts}}' TEN_CONTAINER` là điểm tựa của chẩn đoán, kết hợp `docker compose config`, `docker volume inspect` và kiểm tra read-only dữ liệu thật. Hiểu hiện tượng **mount che nội dung image**, **copy-up trên empty volume**, **bind source auto-create** và **project-scoped volume names** giúp tránh nhiều lần khôi phục sai hướng.

**Đừng đồng nhất “UI trống” với “dữ liệu đã bị Docker xóa”.** Nhưng cũng đừng kết luận an toàn chỉ vì volume còn tồn tại: file có thể hỏng, quyền có thể sai, DB format có thể không tương thích hoặc dữ liệu mới đã bị ghi vào nguồn khác. Khi gặp dữ liệu stateful, đặc biệt database, việc dừng writer/backup/reconcile cần được thực hiện theo runbook chuyên dụng.

Quy trình cần nhớ: **xác định đúng daemon → chọn đúng container → inspect toàn bộ mounts → đối chiếu actual data path → định vị volume/bind source cũ → kiểm tra read-only/permissions → bảo toàn dữ liệu mới/cũ → sửa config → recreate có kiểm soát → xác minh persistence bằng nghiệp vụ**.

## Tài liệu tham khảo chính thức

- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, reuse, obscuring image contents, empty volume copy-up và `volume-nocopy`.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): bind source trên daemon host, `-v` so với `--mount`, host path auto-create, obscuring và SELinux.
- [Docker Docs — Compose volume mounts in service spec](https://docs.docker.com/reference/compose-file/services/#volumes): mount types, short/long syntax và options.
- [Docker Docs — Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/): `bind.create_host_path`, relative host paths và `volume.nocopy`.
- [Docker Docs — Define and manage volumes in Compose](https://docs.docker.com/reference/compose-file/volumes/): project scopes, `name:`, `external: true` và labels.
- [Docker Docs — Specify a Compose project name](https://docs.docker.com/compose/how-tos/project-name/): `-p`, `COMPOSE_PROJECT_NAME`, top-level `name:` và precedence.
- [Docker Docs — Merge multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): đường dẫn tương đối theo base/first Compose file và override semantics.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): xem model sau merge, interpolation và path resolution.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): inspect container config/mount metadata.
- [Docker Docs — docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/): volume driver, Name, Mountpoint, Options, Scope.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): named/anonymous volumes, `-v` và lifecycle sau `down`.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): recreation, `--force-recreate` và `--renew-anon-volumes`.
- [Docker Docs — Keep data with volumes and bind mounts](https://docs.docker.com/learn/content/keep-data-with-volumes-and-bind-mounts/): ví dụ dữ liệu còn trong volume nhưng container mới không dùng đúng nguồn.
- [Docker Docs — Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/): phạm vi các lệnh prune và rủi ro xóa dữ liệu cần giữ.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): xác định Docker daemon/endpoint mà CLI đang dùng.
