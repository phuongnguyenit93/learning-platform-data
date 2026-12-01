# Xóa container khác với xóa volume và dữ liệu bên trong

Bạn chạy một cơ sở dữ liệu trong Docker, nhập dữ liệu, rồi xóa container để nâng cấp image. Khi tạo container mới, dữ liệu có thể **vẫn còn** hoặc **biến mất** — tùy vào việc dữ liệu đã được ghi vào **container writable layer**, **Docker volume**, **bind mount** hay **tmpfs**. Không thể kết luận dữ liệu bền hay không chỉ dựa vào việc container còn tồn tại.

Docker tách **vòng đời tiến trình/container** khỏi **vòng đời một số vùng lưu trữ**. Đây là nền tảng để cập nhật ứng dụng, thay image, triển khai bằng Docker Compose và sao lưu hệ thống mà không vô tình xóa dữ liệu. Đồng thời, sự tách biệt này tạo một rủi ro ngược lại: một volume cũ có thể tiếp tục giữ thông tin nhạy cảm sau khi container đã bị xóa.

Bài học thuộc chương **Dữ liệu bền vững** của module Docker, kết nối kiến thức Docker Engine, image và layer, mạng, volume, Dockerfile, BuildKit, Compose, bảo mật chuỗi cung ứng và vận hành. Trọng tâm là hiểu chính xác **lệnh nào xóa container**, **lệnh nào xóa volume**, **lệnh nào xóa dữ liệu**, và cách kiểm chứng trước khi dọn tài nguyên.

Sau bài này, bạn có thể:

- Phân biệt image layer, container writable layer, named volume, anonymous volume, bind mount và tmpfs.
- Dự đoán tác động của `docker stop`, `docker rm`, `docker rm -v`, `docker run --rm`, `docker volume rm` và `docker compose down -v`.
- Tự kiểm chứng rằng **xóa container không đồng nghĩa xóa named volume**.
- Hiểu trường hợp ngoại lệ liên quan **anonymous volume** và hành vi dọn theo tùy chọn.
- Dùng `docker inspect` và `docker volume inspect` để xác định dữ liệu đang được lưu ở đâu.
- Thiết kế Compose với named volumes ổn định, tránh mất dữ liệu khi đổi tên project hoặc đường dẫn mount.
- Lập quy trình backup/restore và xóa dữ liệu theo quyền, tránh coi volume là bản sao lưu.

## 1. Những lớp dữ liệu nào tồn tại trong Docker?

Docker image gồm các lớp filesystem thông thường được sử dụng ở chế độ **chỉ đọc** khi chạy container. Container nhận thêm một **writable layer** riêng để ghi thay đổi lên filesystem của nó. Ngoài ra, khi cần dữ liệu tồn tại độc lập với container, có thể dùng **volume** hoặc **bind mount**; nếu chỉ cần dữ liệu tạm thời trong RAM, có thể dùng **tmpfs** trên Linux.

~~~mermaid
flowchart TB
    I["Image layers: read-only"] --> C["Container A"]
    I --> D["Container B"]
    C --> W1["Writable layer A"]
    D --> W2["Writable layer B"]
    C --> V["Named volume: app-data"]
    D --> V
    C --> H["Bind mount: thư mục host"]
    C --> T["tmpfs: dữ liệu tạm trong RAM"]
    R["docker rm container A"] -.->|"Loại bỏ"| C
    R -.->|"Dọn writable layer A"| W1
    R -.->|"Không mặc nhiên xóa"| V
    R -.->|"Không xóa thư mục host"| H
~~~

Sơ đồ chỉ thể hiện **quan hệ vòng đời**, không khuyến nghị hai ứng dụng ghi đồng thời vào cùng một volume nếu ứng dụng không hỗ trợ concurrency. Trong thực tế, Docker có thể quản lý filesystem bằng các snapshotter/storage driver khác nhau; khái niệm “writable layer của container” vẫn giúp giải thích dữ liệu bị mất khi xóa container.

| Nơi lưu | Ai quản lý? | Sau `docker rm` thông thường | Có phù hợp cho dữ liệu bền? |
| --- | --- | --- | --- |
| Image layer | Docker Engine, registry, image reference | Không bị thay đổi bởi lệnh xóa container | Không dùng để ghi dữ liệu nghiệp vụ tại runtime |
| Container writable layer | Vòng đời của **một container** | **Bị loại bỏ** cùng container | **Không** nếu phải giữ qua tái tạo |
| Named volume | Docker Engine/volume driver, có tên ổn định | **Vẫn còn** trừ khi bị xóa theo lệnh/chính sách riêng | Thường **có** |
| Anonymous volume | Docker tạo, không có tên do người dùng đặt | Tùy lệnh: `rm -v`/`run --rm` có thể dọn; `rm` thường để lại | Không nên dựa vào để gắn lại lâu dài |
| Bind mount | Đường dẫn trên **host của daemon** | Nội dung nguồn host **vẫn còn** | Có, nếu được quản lý/backup đúng |
| tmpfs mount | Runtime và RAM/swap theo cấu hình hệ thống | Dữ liệu mất khi mount/container kết thúc | **Không** |

**Hai câu cần nhớ:** “Không thấy tệp trong container mới” không nhất thiết nghĩa là volume đã bị xóa; có thể bạn đã mount sai volume hoặc sai đường dẫn. “Container đã xóa” cũng không chứng minh dữ liệu riêng tư được xóa; nó có thể còn trong volume, bind mount, image, backup hoặc registry.

### 1.1. Cùng đường dẫn, nhưng dữ liệu đến từ nơi khác nhau

Xét đường dẫn `/var/lib/app`. Không dùng mount, chương trình tạo `/var/lib/app/database.db` trong writable layer. Nếu gắn named volume vào đúng `/var/lib/app`, thao tác ghi sẽ được chuyển tới volume theo cơ chế mount.

~~~text
Không mount:
  /var/lib/app/database.db -> container writable layer

Mount named volume:
  volume app-data -> /var/lib/app/database.db

Mount bind:
  /srv/myapp/data -> /var/lib/app/database.db

Mount tmpfs:
  tmpfs -> /var/lib/app/cache.tmp
~~~

Mount lên một đường dẫn cũng có thể **che nội dung có sẵn** trong image tại đường dẫn đó. Nếu dữ liệu có sẵn nhưng bạn mount sai hoặc mount một volume khác, ứng dụng có thể thấy thư mục trống và tưởng dữ liệu đã mất.

## 2. Phân biệt dừng, khởi động lại và xóa container

Các lệnh vòng đời container tác động khác nhau:

~~~bash
docker stop app
docker start app
docker restart app
docker rm app
~~~

`docker stop` yêu cầu tiến trình chính dừng, nhưng **giữ nguyên đối tượng container**, cấu hình, writable layer và các mount đã khai báo. `docker start` khởi động lại **chính container đó**, vẫn sử dụng writable layer cũ. `docker restart` tương tự ở góc độ dữ liệu: nó không tự tạo container mới.

`docker rm app` loại bỏ **đối tượng container đã dừng** và writable layer riêng của nó; nếu vẫn đang chạy, lệnh thường từ chối trừ khi dùng tùy chọn force. Lệnh xóa container mặc định **không có nghĩa xóa named volume** hay xóa thư mục nguồn của bind mount.

| Thao tác | Container còn trong `docker ps -a`? | Writable layer cũ | Named volume được gắn |
| --- | --- | --- | --- |
| `docker stop` | Có, trạng thái Exited | Còn | Còn |
| `docker start` | Có, chuyển sang Running | Tiếp tục dùng | Còn |
| `docker restart` | Có, cùng container | Tiếp tục dùng | Còn |
| `docker rm` | Không | **Mất** | **Còn** |
| Xóa image tag bằng `docker image rm` | Container có thể còn hoặc lệnh bị từ chối nếu image đang được dùng | Không phải thao tác xóa dữ liệu container | Không mặc nhiên xóa |
| `docker volume rm VOLUME` | Không phải lệnh xóa container | Không nhắm tới writable layer | **Xóa volume được chỉ định** nếu không còn bị sử dụng và driver cho phép |

**Lưu ý:** `docker rm -f` có thể dừng cưỡng bức rồi xóa container, làm tăng nguy cơ dữ liệu ứng dụng chưa được ghi an toàn. Với cơ sở dữ liệu, phải có quy trình dừng mềm, kiểm tra backup và tình trạng ghi trước khi xóa/recreate.

### 2.1. Image VOLUME không thay thế dữ liệu bền

Dockerfile có thể khai báo:

~~~dockerfile
VOLUME ["/var/lib/app"]
~~~

Chỉ thị `VOLUME` mô tả đường dẫn mount mặc định; khi tạo container, Docker có thể tạo **anonymous volume** nếu không cung cấp mount phù hợp khác. Nó **không tự đặt một tên ổn định do bạn quản lý**, không tạo lịch backup và không chứng minh container mới tự gắn lại đúng volume cũ.

Trong triển khai dữ liệu quan trọng, nên **chủ động đặt tên volume** hoặc quản lý bind mount theo kế hoạch, thay vì chỉ dựa vào `VOLUME` trong image.

## 3. Named volume: dữ liệu sống độc lập với container

Named volume có tên do người dùng hoặc công cụ triển khai quản lý, ví dụ `storage-demo-data`. Docker volume driver quản lý nơi lưu dữ liệu; bạn tham chiếu volume này khi tạo các container khác nhau.

~~~bash
docker volume create storage-demo-data
docker volume ls
docker volume inspect storage-demo-data
~~~

`docker volume inspect` trả metadata như `Name`, `Driver`, `Mountpoint` và labels/options tùy driver. Với driver `local` trên Linux, mountpoint thường nằm dưới vùng dữ liệu Docker Engine. Trên Docker Desktop, đó có thể là đường dẫn trong backend Linux/VM, **không phải đường dẫn có thể chỉnh trực tiếp từ Finder hoặc PowerShell**.

**Không quản trị named volume bằng cách tự sửa thư mục dữ liệu nội bộ của Docker Engine.** Hãy dùng Docker CLI, ứng dụng backup phù hợp hoặc giao diện volume driver được hỗ trợ.

### 3.1. Cách tạo mount rõ ràng bằng --mount

Ví dụ:

~~~bash
docker run --rm --mount type=volume,source=storage-demo-data,target=/data alpine:3.21 sh -c 'echo hello > /data/message.txt'
~~~

`type=volume` yêu cầu Docker sử dụng volume, `source` là tên volume, `target` là đường dẫn trong container. Nếu named volume chưa tồn tại, Docker có thể tạo nó với tên đã chỉ định; tạo trước bằng `docker volume create` giúp thể hiện ý định và có chỗ kiểm tra cấu hình.

Container ở ví dụ dùng `--rm` để tự xóa khi lệnh kết thúc, nhưng **named volume vẫn giữ dữ liệu**. Đây là khác biệt nền tảng với writable layer của container.

## 4. Thí nghiệm đầy đủ: xóa container, giữ lại volume

Thực hành dùng Alpine và tên tài nguyên có tiền tố `storage-demo` để không lẫn với ứng dụng thật. Chỉ chạy trong môi trường Docker do bạn quản lý. Các câu lệnh shell bên trong container dùng cú pháp `sh` của Alpine; các câu lệnh Docker trên host được trình bày trên một dòng, phù hợp Docker CLI trong Bash/zsh/PowerShell.

### 4.1. Tạo container đầu tiên và ghi hai loại dữ liệu

~~~bash
docker pull alpine:3.21
docker volume create storage-demo-data
docker run --name storage-demo-first --mount type=volume,source=storage-demo-data,target=/data alpine:3.21 sh -c 'printf "from-first-container\n" > /data/persist.txt; printf "temporary\n" > /tmp/only-first.txt; cat /data/persist.txt; cat /tmp/only-first.txt'
~~~

Container hoàn tất lệnh rồi chuyển sang `Exited`. Trong ví dụ:

- `/data/persist.txt` được ghi vào **named volume**.
- `/tmp/only-first.txt` được ghi vào **writable layer** của container `storage-demo-first`.
- Cả hai file đều tồn tại sau khi tiến trình dừng, **chừng nào container chưa bị xóa**, vì dừng container khác xóa container.

Xác nhận container đã dừng và mount:

~~~bash
docker ps -a --filter name=storage-demo-first
docker inspect --format '{{json .Mounts}}' storage-demo-first
docker volume inspect storage-demo-data
~~~

### 4.2. Khởi động lại chính container cũ

Vì lệnh mặc định của container chỉ ghi file rồi thoát, `docker start` sẽ chạy lại lệnh và có thể ghi đè file thử nghiệm; đó **không** phải mất dữ liệu do Docker. Để kiểm tra writable layer mà không chạy lại lệnh ghi, có thể dùng `docker cp` để sao chép file ra host cho mục đích xem, nhưng không cần thực hiện cho thí nghiệm chính.

Điều cốt lõi: `docker stop/start` không dọn writable layer; chỉ khi xóa container mới mất lớp ghi riêng. Khi ứng dụng luôn khởi tạo lại file lúc start, bạn cần phân biệt **hành vi ứng dụng** với **hành vi lưu trữ** của Docker.

### 4.3. Xóa container, không xóa named volume

~~~bash
docker rm storage-demo-first
docker ps -a --filter name=storage-demo-first
docker volume ls --filter name=storage-demo-data
~~~

Sau `docker rm`, container `storage-demo-first` không còn trong `docker ps -a`. Nhưng `storage-demo-data` vẫn xuất hiện trong danh sách volume. Nội dung volume không bị xóa chỉ vì không còn container cũ.

### 4.4. Tạo container mới và đọc lại đúng volume

~~~bash
docker run --rm --mount type=volume,source=storage-demo-data,target=/data alpine:3.21 sh -c 'echo "volume:"; cat /data/persist.txt; echo "writable layer from old container:"; if test -e /tmp/only-first.txt; then echo unexpected; else echo not-present; fi'
~~~

Kết quả dự kiến:

~~~text
volume:
from-first-container
writable layer from old container:
not-present
~~~

Lệnh này chứng minh đồng thời:

1. **Volume có dữ liệu** được gắn lại vào container mới theo **cùng tên**.
2. File `/tmp/only-first.txt` vốn chỉ nằm trong writable layer của container đã xóa không đi theo container mới.
3. Không cần giữ container ban đầu để tiếp tục đọc/ghi named volume.

Thử ghi thêm từ container mới:

~~~bash
docker run --rm --mount type=volume,source=storage-demo-data,target=/data alpine:3.21 sh -c 'printf "from-second-container\n" >> /data/persist.txt; cat /data/persist.txt'
~~~

Vì volume vẫn tồn tại, lần chạy tiếp theo cũng sẽ nhìn thấy cả hai dòng, trừ khi có lệnh khác thay đổi file. Không nhầm tính **bền qua tái tạo container** với một hệ thống backup: volume vẫn có thể bị xóa, hỏng, bị ghi sai hoặc bị mã độc sửa đổi.

### 4.5. Kiểm tra bằng docker inspect thay vì suy đoán

Để xem mount của một container *đang tồn tại*:

~~~bash
docker run -d --name storage-demo-reader --mount type=volume,source=storage-demo-data,target=/data alpine:3.21 sleep 600
docker inspect --format '{{json .Mounts}}' storage-demo-reader
docker inspect --format '{{range .Mounts}}{{printf "type=%s name=%s source=%s dest=%s rw=%t\n" .Type .Name .Source .Destination .RW}}{{end}}' storage-demo-reader
~~~

Ví dụ kết quả rút gọn:

~~~text
type=volume name=storage-demo-data source=/var/lib/docker/volumes/... dest=/data rw=true
~~~

`Source` chỉ mang tính minh họa; đường dẫn thật phụ thuộc Engine/driver. `RW=true` nghĩa là mount được cấu hình đọc/ghi, **không bảo đảm** user ứng dụng có quyền ghi file, vì còn UID/GID, ACL và các cơ chế bảo mật khác.

Khi hoàn tất quan sát, xóa container reader nhưng **giữ volume**:

~~~bash
docker stop storage-demo-reader
docker rm storage-demo-reader
~~~

## 5. Anonymous volume: trường hợp dễ bị bỏ sót

Anonymous volume là Docker volume có tên/ID do Docker sinh, không có **tên nghiệp vụ ổn định do người dùng đặt**. Bạn có thể tạo qua cú pháp mount chỉ có target:

~~~bash
docker run --name storage-demo-anon -v /scratch alpine:3.21 sh -c 'printf "anonymous\n" > /scratch/record.txt'
docker inspect --format '{{json .Mounts}}' storage-demo-anon
~~~

Lệnh `-v /scratch` chỉ có đường dẫn đích, không có nguồn tên, nên Docker tạo một anonymous volume để gắn tại `/scratch`. Trong `Mounts`, entry thường có `Type=volume` và một `Name` được Docker sinh tự động.

**Điều dễ nhầm:** anonymous volume vẫn là volume do Docker quản lý, nhưng việc container mới có được **gắn lại đúng volume cũ** không tự xảy ra chỉ vì nó cũng mount `/scratch`. Nếu container mới tạo anonymous volume, Docker có thể cấp một volume khác, trông giống “dữ liệu biến mất” dù volume cũ vẫn còn.

### 5.1. docker rm và docker rm -v khác nhau

Với container không còn chạy:

~~~bash
docker rm storage-demo-anon
~~~

`docker rm` thông thường **không tự dọn anonymous volume** đi kèm, nên volume cũ có thể tồn tại như tài nguyên không còn container nào tham chiếu. Nếu không ghi lại ID/name, bạn khó xác định hoặc dùng lại nó.

Ngược lại, nếu đã tạo một container **khác dành riêng cho thí nghiệm** và biết chắc anonymous volume không chứa dữ liệu cần giữ:

~~~bash
docker run --name storage-demo-anon-clean -v /scratch alpine:3.21 sh -c 'echo disposable > /scratch/note.txt'
docker rm -v storage-demo-anon-clean
~~~

`docker rm -v` (tương đương `docker rm --volumes`) yêu cầu Docker xóa các **anonymous volumes** gắn với container theo quy tắc quản lý volume. Nó **không tự xóa named volume** mà bạn đã đặt tên rõ ràng. Nếu volume đang được container khác sử dụng, Docker cũng có thể từ chối xóa.

**Không dùng `docker rm -v` như một thao tác vô hại** nếu bạn không biết container có anonymous volume hay không: dữ liệu nằm trong anonymous volume cũng có thể rất quan trọng.

### 5.2. docker run --rm và anonymous volume

`docker run --rm` tự xóa container sau khi tiến trình kết thúc. Với anonymous volumes do container tạo/quản lý, Docker cũng có thể tự dọn các volume đó khi loại bỏ container; **named volumes được gắn rõ bằng tên vẫn tồn tại**. Trường hợp sử dụng `--volumes-from` hoặc các quan hệ chia sẻ volume có quy tắc riêng, nên kiểm tra hướng dẫn và trạng thái mount thực tế.

So sánh:

~~~bash
# Named volume: có thể ghi và đọc ở nhiều lần run --rm.
docker run --rm -v storage-demo-data:/data alpine:3.21 cat /data/persist.txt

# Anonymous volume: mục đích chỉ tạm, đừng xem là storage bền.
docker run --rm -v /scratch alpine:3.21 sh -c 'echo disposable > /scratch/file.txt'
~~~

Không dựa vào anonymous volume để lưu database lâu dài khi chưa thiết kế cách tham chiếu, backup và quản lý chính xác. Nếu image Dockerfile có `VOLUME`, hãy kiểm tra mount sinh ra khi `docker run`.

## 6. Bind mount và tmpfs: hai kiểu dữ liệu có vòng đời khác

Ngoài volume do Docker quản lý, container có thể sử dụng **bind mount** gắn một đường dẫn từ host của Docker daemon vào đường dẫn trong container.

### 6.1. Bind mount: xóa container không xóa file host

Ví dụ chỉ dành cho **Bash/zsh/WSL trên máy có Docker phù hợp**:

~~~bash
mkdir -p storage-demo-host
docker run --rm --mount type=bind,source="$PWD/storage-demo-host",target=/data alpine:3.21 sh -c 'echo "host-owned-data" > /data/host-note.txt'
cat storage-demo-host/host-note.txt
~~~

Container đã tự bị xóa bởi `--rm`, nhưng file `host-note.txt` vẫn có trong thư mục `storage-demo-host` của host. Nếu bạn chạy Docker Desktop, đường dẫn này được chuyển qua cơ chế file sharing của backend; nếu Docker context trỏ tới một daemon **từ xa**, `source` thường phải là đường dẫn trên **máy có daemon**, không phải thư mục trên laptop đang gõ lệnh.

**Không nên tự động tạo hoặc xóa đường dẫn bind mount ngoài ý muốn.** Cú pháp `--mount type=bind` đòi hỏi nguồn host phù hợp tồn tại, dễ phát hiện lỗi gõ sai đường dẫn hơn một số trường hợp của `-v` có thể tạo thư mục mới. Một bind mount có thể cho container ghi trực tiếp vào dữ liệu host; khi dùng user root hoặc quyền ghi rộng, rủi ro tác động lên host cần được đánh giá.

Các khả năng mất dữ liệu với bind mount thường nằm **ngoài** lệnh `docker rm`: ứng dụng xóa/sửa file trên host, thao tác cleanup thư mục, mất ổ đĩa, lỗi filesystem, hoặc nhiều tiến trình cùng ghi không an toàn. Docker không bảo đảm backup cho thư mục bạn bind mount.

### 6.2. tmpfs: dữ liệu chỉ dùng trong đời sống runtime

Tmpfs mount trên Linux thường dùng cho file tạm không cần bền, có thể giảm ghi đĩa và giới hạn dữ liệu trên vùng lưu tạm do kernel quản lý. Dữ liệu tmpfs không được đưa vào image và **không sống qua vòng đời mount/container**.

~~~bash
docker run --rm --tmpfs /volatile:rw,size=16m alpine:3.21 sh -c 'echo "ephemeral" > /volatile/session.txt; cat /volatile/session.txt'
~~~

Container kết thúc, dữ liệu `/volatile/session.txt` không được lưu thành volume bền. Dù tmpfs dựa trên memory-backed filesystem, dữ liệu có thể chịu ảnh hưởng của swap hoặc các cơ chế quản lý bộ nhớ tùy cấu hình host; không mặc nhiên xem tmpfs là giải pháp bảo mật tuyệt đối cho secret.

So sánh:

| Loại mount | Nguồn | Giữ dữ liệu qua xóa container? | Dùng khi |
| --- | --- | --- | --- |
| Named volume | Docker volume driver | **Có**, nếu không bị xóa riêng | Database, uploads, trạng thái ứng dụng |
| Bind mount | File/thư mục host daemon | **Có**, nếu file host không bị xóa | Development, cấu hình, tích hợp host được kiểm soát |
| tmpfs | Bộ nhớ runtime | **Không** | Dữ liệu tạm, scratch space |
| Không mount | Container writable layer | **Không** sau `docker rm` | Tệp phát sinh không cần giữ lâu |

Lưu ý sự khác biệt khi container **chỉ dừng**: writable layer vẫn còn nếu container chưa bị xóa; tmpfs không nên được coi là nơi giữ dữ liệu sau khi tiến trình/container dừng và mount kết thúc.

## 7. Docker Compose: down khác down -v

Compose giúp mô tả ứng dụng nhiều service cùng mạng và volume. Đây cũng là nơi xảy ra một trong những sự cố mất dữ liệu phổ biến nhất: người vận hành chạy `docker compose down -v` để “dọn container” mà không nhận ra tùy chọn `-v` còn nhắm tới volumes.

### 7.1. Ví dụ Compose có named volume

Tạo một thư mục thực hành riêng và file `compose.yaml`:

~~~yaml
services:
  writer:
    image: alpine:3.21
    command:
      - sh
      - -c
      - echo compose-run >> /state/events.txt; cat /state/events.txt
    volumes:
      - records:/state

volumes:
  records:
~~~

Chạy trong thư mục chứa `compose.yaml`:

~~~bash
docker compose -p storage-lesson config
docker compose -p storage-lesson run --rm writer
docker compose -p storage-lesson run --rm writer
docker volume ls --filter name=storage-lesson_records
~~~

Lần chạy thứ nhất ghi một dòng `compose-run`, lần thứ hai có thể đọc cả hai dòng. Mỗi `docker compose run --rm` tạo container chạy tác vụ rồi xóa container đó, nhưng **named volume khai báo ở Compose vẫn tồn tại**.

Theo mặc định, tên volume thực tế thường gắn với **tên project Compose**, ví dụ `storage-lesson_records`, không đơn thuần là `records`. Thuộc tính `volumes:` dưới service chỉ định nơi mount, còn khai báo `volumes:` cấp cao xác định named volume mà Compose quản lý.

Để xem:

~~~bash
docker volume inspect storage-lesson_records
docker compose -p storage-lesson down
docker volume ls --filter name=storage-lesson_records
~~~

Lệnh `docker compose down` thông thường dọn container và mạng thuộc project nhưng **không xóa named volumes** đã khai báo theo cách này. Bạn có thể chạy lại Compose, dùng cùng project và file cấu hình để gắn lại dữ liệu.

### 7.2. Down -v có thể xóa dữ liệu thật

**Cảnh báo:** lệnh sau chỉ được chạy khi bạn chắc chắn đang ở project lab và volume chứa dữ liệu dùng thử có thể hủy:

~~~bash
docker compose -p storage-lesson down -v
~~~

Tùy chọn `-v`/`--volumes` yêu cầu Compose xóa những named volumes khai báo trong cấu hình Compose và những anonymous volumes liên quan tới container bị xóa theo quy tắc của Compose. Điều này có thể **xóa dữ liệu nghiệp vụ** đang nằm trong volume, không chỉ xóa container.

Một volume được khai báo `external: true` không được Compose coi là tài nguyên nó sở hữu để xóa bằng `down -v`. Tuy vậy, `external` **không** làm dữ liệu miễn nhiễm với `docker volume rm`, thao tác admin hoặc chính sách của storage backend.

### 7.3. Dùng external volume khi cần quản lý độc lập

Ví dụ dành cho trường hợp volume được tạo/quản lý ngoài vòng đời project Compose:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "cat /state/events.txt"]
    volumes:
      - existing_records:/state:ro

volumes:
  existing_records:
    external: true
    name: storage-lesson_records
~~~

Đây là **mẫu thay thế**, không phải đoạn phải thêm vào cấu hình đầu tiên. Volume `storage-lesson_records` phải tồn tại trước khi Compose chạy; nếu không, Compose báo lỗi thay vì tự tạo. Với `:ro`, service chỉ nhận mount read-only ở đường dẫn `/state`, thích hợp cho công việc chỉ đọc.

Nếu nhiều project cùng dùng external volume, điều đó cũng tăng yêu cầu quản trị quyền, consistency, concurrency và backup. **Không** tự động cho hai database server cùng ghi chung một data directory vì cả hai có volume name giống nhau.

### 7.4. Đổi project name dễ khiến dữ liệu trông như mất

Compose mặc định tạo tên tài nguyên gắn với tên project (có thể suy từ thư mục, `name:` trong file hoặc `-p`). Nếu trước đây chạy với `-p storage-lesson` rồi lần sau đổi sang `-p storage-new`, Compose có thể tạo/gắn **volume mới**, khiến ứng dụng thấy thư mục trống.

Trước khi kết luận mất dữ liệu:

~~~bash
docker compose -p storage-lesson config
docker volume ls
docker volume inspect storage-lesson_records
~~~

Kiểm tra tên volume thực tế, project label và mount source. Không dùng `docker compose down -v` ở project cũ để “xóa volume rác” trước khi xác minh đó không phải nơi chứa dữ liệu thật.

## 8. Bảng tác động của các lệnh dọn dẹp

Các lệnh trong bảng có phạm vi xóa khác nhau. Khi tên volume hoặc data path không rõ, phải **inspect trước**.

| Lệnh | Xóa container? | Xóa dữ liệu lưu ở đâu? | Ghi chú an toàn |
| --- | --- | --- | --- |
| `docker stop C` | Không | Không tự xóa writable layer hoặc named volume | Chỉ dừng tiến trình |
| `docker restart C` | Không | Không tự xóa | Tái dùng cùng container |
| `docker rm C` | Có | Writable layer của C; named volume vẫn còn | Anonymous volume thường bị để lại |
| `docker rm -v C` | Có | Writable layer; yêu cầu dọn anonymous volumes liên quan | Không tự xóa named volumes |
| `docker run --rm ...` | Tự dọn container khi thoát | Writable layer; anonymous volumes theo quy tắc | Named volume có tên vẫn còn |
| `docker volume rm V` | Không | **Xóa V** khi không còn được sử dụng | Có thể không khôi phục nếu chưa backup |
| `docker volume prune` | Không | **Dọn các volume không dùng** theo phiên bản/tùy chọn | Xem `--help`; không chạy mù trên môi trường chung |
| `docker system prune --volumes` | Dọn nhiều tài nguyên | Có thể bao gồm volumes không còn được dùng | Không phải lệnh dọn riêng một container |
| `docker compose down` | Dọn các container project | Named volumes thường vẫn còn | Tùy loại tài nguyên và cấu hình Compose |
| `docker compose down -v` | Dọn container project | Xóa named volumes do Compose khai báo và anonymous volumes liên quan | **Nguy cơ mất dữ liệu cao** |
| Xóa thư mục nguồn bind mount trên host | Không theo lệnh Docker | **Xóa chính dữ liệu host** | Có thể ảnh hưởng nhiều container |

Đối với `docker volume prune`, phạm vi volumes được coi là “unused” và các tùy chọn như `-a` có thể khác theo phiên bản Docker. Trước khi sử dụng trên một Engine có dữ liệu thật, chạy `docker volume prune --help`, kiểm tra volume labels, các container còn tham chiếu, và chuẩn bị backup. Đừng giả định volume không gắn **lúc này** là volume không còn giá trị.

**Điểm an toàn:** các lệnh prune và `down -v` thường được dùng để lấy lại dung lượng đĩa, nhưng dung lượng không phải tiêu chí xác định quyền xóa. Một volume database đã tạm dừng dịch vụ có thể được đánh dấu không dùng mà vẫn chứa dữ liệu duy nhất của hệ thống.

## 9. Tìm vị trí dữ liệu bằng inspect và metadata

Khi không chắc ứng dụng đang ghi ở đâu, cần thu thập bằng chứng từ **container**, **volume** và **quy trình tạo container**.

### 9.1. Xem toàn bộ mount của container

~~~bash
docker inspect --format '{{json .Mounts}}' storage-demo-reader
~~~

Lệnh trên chỉ dùng được khi container `storage-demo-reader` còn tồn tại. Nếu bạn đã xóa nó theo phần 4.5, hãy thay bằng container đang chạy thật hoặc dùng lại ví dụ tạo reader. Không cần tạo container mới chỉ để suy đoán trạng thái của container cũ.

Một mẫu lọc ngắn:

~~~bash
docker inspect --format '{{range .Mounts}}{{printf "%s %s -> %s (%s)\n" .Type .Source .Destination .Name}}{{end}}' CONTAINER_NAME
~~~

Thay `CONTAINER_NAME` bằng tên container thực tế. Tùy loại mount, `Name` có thể rỗng; đối với bind mount thường quan tâm `Source` là đường dẫn host, còn named volume quan tâm cả `Name` và `Destination`.

### 9.2. Xác định Docker có lưu file vào writable layer hay không

Với container Linux đang tồn tại và ứng dụng có file không thuộc mount, bạn có thể xem thay đổi filesystem so với image:

~~~bash
docker diff CONTAINER_NAME
~~~

Ví dụ ký hiệu output:

~~~text
A /tmp/only-first.txt
C /var/log
D /tmp/old-cache.dat
~~~

`A` là added, `C` là changed, `D` là deleted trong phần filesystem thuộc cơ chế diff của container. Đây là dấu hiệu để nhận biết thay đổi ở **container writable layer**, **không phải** một bản kê đầy đủ nội dung volume, bind mount hoặc mọi tác động bên ngoài. Không dùng `docker diff` như công cụ backup database.

### 9.3. Inspect volume: Name không phải nơi đặt tệp tùy ý

~~~bash
docker volume inspect storage-demo-data
docker volume ls
~~~

Thông tin cần ghi:

- `Name`: volume nào thực sự được gắn.
- `Driver`: `local` hay driver/storage backend khác.
- `Mountpoint`: vị trí lưu được Docker/driver mô tả, có thể nằm trong VM hoặc backend.
- `Labels`: project/owner/trạng thái nếu có.
- `Options` và `Scope`: tham số driver/phạm vi theo plugin hỗ trợ.

Nếu dữ liệu quan trọng, dùng mô tả/labels để phân biệt môi trường dev, test, prod và người chịu trách nhiệm. Không xóa một volume chỉ vì tên nhìn giống “tmp” hoặc không có container đang chạy.

### 9.4. Remote daemon và Docker Desktop

Khi dùng `docker context` kết nối tới daemon từ xa, volume và bind source thường nằm ở **host của daemon**. File `$HOME` của người gõ lệnh không nhất thiết liên quan tới vị trí lưu thật. Docker Desktop cũng sử dụng backend Linux, nên đường dẫn nội bộ `/var/lib/docker/volumes/...` không phải lời mời thao tác trực tiếp qua file manager.

Kiểm tra:

~~~bash
docker context ls
docker info --format '{{.Name}} {{.DockerRootDir}}'
docker volume inspect storage-demo-data
~~~

**Đừng chỉnh sửa trực tiếp** thư mục `DockerRootDir` hay copy database đang hoạt động từ vùng internal của Docker Engine mà không có quy trình backup đúng. Quyền hệ thống, storage driver, file locking và consistency có thể làm thao tác đó nguy hiểm.

## 10. Backup và restore volume: bền không có nghĩa là đã sao lưu

Named volume tồn tại qua việc xóa container, nhưng vẫn có thể mất hoặc hỏng vì nhiều nguyên nhân: thao tác `docker volume rm`, `compose down -v`, người dùng chạy nhầm lệnh, lỗi disk, sự cố host, ransomware, thay đổi quyền hoặc corruption từ ứng dụng.

**Persistence** nghĩa là dữ liệu không phụ thuộc trực tiếp vào vòng đời một container. **Backup** nghĩa là có bản sao tách biệt, có thể kiểm tra/khôi phục và được bảo vệ trước các sự cố đã xác định. Hai khái niệm không thể thay thế nhau.

### 10.1. Nguyên tắc trước khi sao lưu

1. **Xác định đúng volume** bằng `docker inspect` và `docker volume inspect`; không đoán theo tên.
2. **Đảm bảo nhất quán dữ liệu**: dừng ứng dụng ghi hoặc dùng cơ chế snapshot/backup ở cấp ứng dụng. Database đang ghi liên tục có thể tạo bản tar không nhất quán.
3. **Chọn vị trí bản sao** độc lập với volume gốc, có kiểm soát quyền và đủ dung lượng.
4. **Mã hóa và giới hạn truy cập** nếu dữ liệu gồm thông tin khách hàng, credential hoặc dữ liệu nội bộ.
5. **Kiểm thử restore** vào volume/môi trường riêng trước khi coi backup là dùng được.
6. Ghi lại thời điểm, image/application version, schema version và quy trình khôi phục tương ứng.

### 10.2. Ví dụ backup volume chỉ có file thử nghiệm

Thực hiện **sau khi không còn container ghi** vào volume `storage-demo-data`. Các lệnh sau dành cho **Bash/zsh/WSL có quyền truy cập một Docker Engine phù hợp**; bind source dùng `$PWD` của host thực thi daemon, nên không áp dụng nguyên xi cho remote daemon hoặc mọi cấu hình Docker Desktop:

~~~bash
mkdir -p backup
docker run --rm --mount type=volume,source=storage-demo-data,target=/source,readonly --mount type=bind,source="$PWD/backup",target=/backup alpine:3.21 tar -czf /backup/storage-demo-data.tar.gz -C /source .
ls -lh backup/storage-demo-data.tar.gz
~~~

Container backup được tạo tạm rồi xóa; volume gốc gắn **read-only** tại `/source`, còn archive được viết ra thư mục host `backup`. Named volume gốc không bị xóa bởi `--rm`. Đây là cách minh họa backup filesystem **cho dữ liệu thử nghiệm tĩnh**, không tự phù hợp với database production đang có giao dịch.

Nếu không dùng Bash/zsh, hãy sử dụng cách tạo thư mục và chỉ định host bind path tương ứng với shell/hệ điều hành của bạn; không áp dụng đường dẫn kiểu `$PWD` trong PowerShell mà không xác minh path được Docker Desktop chấp nhận.

### 10.3. Restore vào một named volume mới

Không ghi đè lên volume đang chứa dữ liệu hoạt động. Tạo volume mới:

~~~bash
docker volume create storage-demo-restored
docker run --rm --mount type=volume,source=storage-demo-restored,target=/target --mount type=bind,source="$PWD/backup",target=/backup,readonly alpine:3.21 tar -xzf /backup/storage-demo-data.tar.gz -C /target
docker run --rm --mount type=volume,source=storage-demo-restored,target=/data alpine:3.21 cat /data/persist.txt
~~~

Kỳ vọng thấy các dòng đã ghi ở phần 4. Đây là kiểm thử **khả năng khôi phục nội dung**, không chỉ sự tồn tại của file `tar.gz`.

**Lưu ý an toàn:** chỉ giải nén archive do bạn tạo và tin cậy; archive không đáng tin có thể chứa đường dẫn, symlink hoặc permission nguy hiểm. Nếu cần restore dữ liệu từ nguồn khác, kiểm tra nội dung/ownership và sử dụng công cụ/phương thức được phê duyệt. Việc giải nén giữ ownership có thể khác nhau theo user namespace, tar implementation và quyền của container.

### 10.4. Database cần backup nhất quán theo ứng dụng

Đối với PostgreSQL, MySQL/MariaDB, Redis hoặc hệ thống có transaction, không nên chỉ chạy `tar` trên data directory đang ghi để coi đó là bản backup hợp lệ.

| Loại dữ liệu | Hướng backup thường phù hợp | Điều cần xác minh |
| --- | --- | --- |
| File tĩnh/uploads | Snapshot/quiesce hoặc copy có kiểm tra | File không bị sửa giữa lúc sao lưu |
| PostgreSQL | `pg_dump`/`pg_dumpall` hoặc physical backup theo tài liệu PostgreSQL | Schema, roles, extensions, WAL, restore/version |
| MySQL/MariaDB | Backup logic/physical có cơ chế nhất quán | Transaction, binlog, engine, version |
| Redis | RDB/AOF theo cấu hình và quy trình backup Redis | Durability mode, snapshot, kiểm thử restore |
| Search engine/cluster | Snapshot API của chính hệ thống | Shards/replicas và repository snapshot |

Sao lưu dữ liệu và **sao lưu cấu hình triển khai** là hai việc khác nhau. Một bản backup volume không tự ghi lại Compose file, image digest, biến môi trường, secret reference, version database hoặc network cần thiết để phục hồi dịch vụ.

### 10.5. Khả năng phục hồi còn phụ thuộc storage backend

Named volume với driver `local` thường nằm trên một host/Engine. Việc giữ volume khi thay container **không đồng nghĩa** dữ liệu tự được nhân bản sang host khác. Nếu chuyển workload sang node mới, có thể cần copy backup, snapshot, shared storage/volume plugin hoặc cơ chế replication của ứng dụng.

Đừng nhầm **volume persistence** với **high availability**: có volume nhưng host hỏng vẫn có thể gây downtime và mất dữ liệu. Hãy xác định mục tiêu **RPO** (mức mất dữ liệu chấp nhận) và **RTO** (thời gian khôi phục chấp nhận) theo dịch vụ, rồi kiểm thử phương án đạt các mục tiêu đó.

## 11. Quyền truy cập và bảo mật dữ liệu trong volume

Volume giúp giữ dữ liệu qua tái tạo container, nhưng không cấp quyền filesystem phù hợp một cách kỳ diệu. Với Linux, kernel xét UID, GID, mode/ACL và các cơ chế khác khi tiến trình truy cập file.

### 11.1. Đổi USER trong image có thể khiến volume cũ không ghi được

Giả sử phiên bản ứng dụng trước chạy UID `1000` và ghi các file thuộc `1000:1000` trong volume. Phiên bản mới dùng Dockerfile:

~~~dockerfile
USER 10001:10001
~~~

Khi tạo container mới gắn lại **đúng volume cũ**, ứng dụng có thể báo `EACCES` dù dữ liệu còn nguyên. Đây là **lỗi quyền truy cập**, không phải mất volume.

Quy trình khắc phục:

1. Backup dữ liệu trước.
2. Xác minh danh tính tiến trình bằng `id` hoặc công cụ tương đương (nếu image có).
3. Inspect đúng volume và kiểm tra owner/group/mode từ container được cấp quyền, có kiểm soát.
4. Thiết kế migration ownership hoặc supplementary group cần thiết; chỉ thay quyền trên đúng đường dẫn.
5. Khởi động phiên bản mới và kiểm thử đọc/ghi trước khi chuyển traffic.

Không chạy `chmod -R 777` hoặc khởi động database dưới root chỉ để hết lỗi quyền. Những biện pháp đó có thể mở rộng quyền truy cập dữ liệu nhạy cảm hoặc tạo file mới thuộc root, làm sự cố lặp lại.

### 11.2. Mount option và quyền đọc/ghi

Mount có thể được khai báo read-only:

~~~bash
docker run --rm --mount type=volume,source=storage-demo-data,target=/data,readonly alpine:3.21 cat /data/persist.txt
~~~

Với `readonly`/`:ro`, tiến trình không thể dùng mount này để ghi file theo cách thông thường. Tuy nhiên, **read-only mount không đồng nghĩa dữ liệu được mã hóa hoặc được phép công khai**; ứng dụng vẫn có thể đọc file mà nó đủ quyền truy cập.

Một named volume có thể được gắn vào nhiều container, nhưng không nên cho nhiều writer truy cập cùng database files nếu database hoặc storage driver không hỗ trợ điều đó. Docker mount thành công **không bảo đảm tính nhất quán** khi nhiều tiến trình đồng thời sửa dữ liệu.

### 11.3. Bind mount và SELinux/AppArmor

Ở một số Linux host dùng SELinux, bind mount có thể bị từ chối vì **security label** dù UID/GID/mode trông hợp lệ. Docker có các tùy chọn bind mount relabel như `:z` hoặc `:Z` trong những ngữ cảnh hỗ trợ. Chỉ dùng khi hiểu chính sách host: đổi label trên một thư mục hệ thống hoặc đường dẫn chia sẻ không đúng có thể ảnh hưởng ứng dụng khác.

AppArmor, user namespaces, rootless mode, các chính sách mount và mapping filesystem trên Docker Desktop cũng có thể tác động kết quả. Đừng suy luận chỉ từ `RW=true` trong `docker inspect` rằng ứng dụng chắc chắn ghi được.

### 11.4. Volume có thể chứa bí mật sau khi image và container đã biến mất

Nếu ứng dụng vô tình ghi token, private key, database credentials hoặc dữ liệu khách hàng vào volume, xóa container không loại bỏ những file đó. Tương tự, backup volume có thể chứa bản sao thông tin nhạy cảm lâu hơn thời gian bạn dự kiến.

Thực hành tốt:

- Tách secret manager/runtime secret khỏi thư mục dữ liệu ứng dụng khi có thể.
- Áp dụng quyền truy cập và mã hóa cho host, volume backend, snapshot và backup phù hợp rủi ro.
- Ghi lại **chủ sở hữu, mục đích, thời gian lưu và quy trình xóa** của volume.
- Giới hạn quyền của CI/nhân sự được điều khiển Docker Engine và storage backend.
- Khi cần hủy dữ liệu vì chính sách bảo mật, xem xét **mọi bản sao và snapshot**, không chỉ một container hoặc tên volume.

Không coi `docker volume rm` là bằng chứng kỹ thuật về **secure erase** trên ổ SSD, hạ tầng cloud, snapshot hoặc distributed storage. Yêu cầu xóa an toàn phụ thuộc cơ chế mã hóa, garbage collection, chính sách lưu trữ và nhà cung cấp backend.

## 12. Lưu ý khi nâng cấp container hoặc image

Mục tiêu thường gặp là thay container mà vẫn giữ database/uploads:

~~~mermaid
flowchart TD
    A["App v1 + named volume V"] --> B["Kiểm tra backup và khả năng rollback"]
    B --> C["Dừng mềm App v1, chốt ghi dữ liệu"]
    C --> D["Xóa/recreate container v1"]
    D --> E["App v2 gắn lại đúng volume V"]
    E --> F{"Schema + quyền + path tương thích?"}
    F -->|Có| G["Kiểm thử đọc/ghi, health, mở traffic"]
    F -->|Không| H["Dừng triển khai và xử lý migration/rollback"]
~~~

Thao tác gắn lại volume chỉ giải quyết **vị trí lưu trữ**. Nó không đảm bảo định dạng dữ liệu, database schema hoặc phiên bản ứng dụng tương thích. Ví dụ một bản database major-version mới có thể yêu cầu quy trình nâng cấp data directory riêng; đơn giản đổi image tag và gắn nguyên volume có thể không hoạt động.

### 12.1. Volume mới có thể được nạp dữ liệu ban đầu từ image

Một điểm cần biết: khi mount **volume mới còn trống** lên một thư mục image đã chứa file, Docker có thể sao chép nội dung sẵn có ở thư mục đó vào volume (trừ khi dùng cơ chế/tùy chọn tránh copy như `volume-nocopy`). Đây là hành vi hữu ích trong một số image, nhưng dễ tạo nhầm lẫn:

- Volume mới không nhất thiết bắt đầu rỗng nếu image chứa dữ liệu ở đúng target.
- Volume đã có dữ liệu **không tự cập nhật nội dung theo image mới** mỗi lần recreate.
- Mount vào sai đường dẫn có thể che file image, làm ứng dụng không thấy seed data.
- Một thư mục ứng dụng tưởng là read-only có thể biến thành volume được ghi riêng mà người vận hành không biết.

Với database image, phải kiểm tra **đường dẫn data directory chính thức của phiên bản image đang dùng**, không suy đoán từ cấu hình của phiên bản khác. Hãy dùng `docker inspect` kiểm tra mount đích và log khởi tạo database trước khi cho ứng dụng ghi dữ liệu thật.

### 12.2. Một quy trình nâng cấp an toàn

1. Ghi lại image digest, Compose file, tên volume thực tế, mount target và UID/GID.
2. Kiểm thử backup/restore và xác định phiên bản schema, storage format.
3. Dừng nhận request ghi, đợi xử lý xong request đang chạy và dừng tiến trình đúng tín hiệu/thời gian grace period.
4. Recreate container với image mới nhưng giữ **đúng volume** và cấu hình mount.
5. Kiểm tra log, health, truy vấn dữ liệu và quyền ghi; chỉ mở traffic khi đạt yêu cầu.
6. Theo dõi lỗi và chuẩn bị phương án rollback **tương thích dữ liệu** — rollback image không tự rollback schema đã thay đổi.

Trong Docker Compose, nên đưa việc backup và migration vào quy trình triển khai; không chạy `down -v` để “reset dữ liệu” trong production.

## 13. Bảng chẩn đoán khi dữ liệu “biến mất”

| Hiện tượng | Giả thuyết cần kiểm tra | Lệnh/bước phù hợp |
| --- | --- | --- |
| Xóa container rồi mất file trong `/tmp` | File nằm trong writable layer, không có mount | Xem Dockerfile, mount path và logic lưu dữ liệu |
| Tạo container mới nhưng `/data` trống | Dùng volume khác tên hoặc target khác | `docker inspect .Mounts`, `docker volume ls` |
| Chạy lại Compose ở thư mục mới thì không thấy dữ liệu | Project name đổi, tạo named volume khác | `docker compose -p ... config`, `docker volume inspect` |
| `docker compose down -v` xong database mất dữ liệu | Volume do project sở hữu đã bị xóa | Dừng thao tác ghi mới, xác định backup/snapshot; không hứa có thể phục hồi |
| Docker volume còn nhưng ứng dụng báo `Permission denied` | UID/GID/mode/ACL hoặc policy không phù hợp | `id`, owner/mode, inspect source/mount |
| Volume mới có file lạ ngay lần đầu | Docker copy dữ liệu có sẵn từ image vào volume trống | Kiểm tra image target và `volume-nocopy` |
| Recreate container không nhận seed/config mới trong image | Volume cũ che file trong image và giữ nội dung cũ | Kiểm tra volume và migration file hợp lệ |
| `docker volume rm` báo volume in use | Container còn tham chiếu (kể cả đã dừng) | `docker ps -a --filter volume=...` |
| Named volume từ laptop không xuất hiện trên CI | Hai môi trường dùng Engine/builder/storage khác nhau | `docker context ls`, `docker info`, inspect ở đúng host |
| Docker Desktop không tìm thấy `/var/lib/docker/volumes` trên host | Volume nằm trong backend Linux/VM | Dùng Docker CLI/backup thay vì chỉnh internal path |
| Database lỗi sau nâng image dù volume còn | Data format/schema/library không tương thích | Database logs, phiên bản, tài liệu upgrade |
| Trùng volume giữa hai service gây corruption | Hai writer cạnh tranh trên dữ liệu không hỗ trợ chia sẻ | Xác định từng writer, dừng ghi và khôi phục nhất quán |
| File tồn tại nhưng bị mất sau rebuild image | File được ghi vào image layer hay container layer nhầm chỗ | Phân biệt build context, image layer và runtime mount |
| Docker báo no space left on device | Volume, writable layers, images hoặc build cache đầy | `docker system df`, quota, host storage và backend |

### 13.1. Chuỗi lệnh điều tra mẫu

Giả sử service `my-app` còn tồn tại:

~~~bash
docker ps -a
docker inspect --format '{{.State.Status}} {{.Config.Image}}' my-app
docker inspect --format '{{json .Mounts}}' my-app
docker logs --tail 100 my-app
docker volume ls
docker system df
~~~

Đối với volume được xác định trong `Mounts`:

~~~bash
docker volume inspect VOLUME_NAME
docker ps -a --filter volume=VOLUME_NAME
~~~

Thay `my-app` và `VOLUME_NAME` bằng đối tượng thật; nếu container đã bị xóa thì các lệnh inspect/log cho container ấy không còn hoạt động. Trong sự cố mất dữ liệu, **không vội chạy prune, recreate thêm nhiều lần hoặc khởi tạo database mới**, vì có thể làm khó quá trình nhận dạng và khôi phục dữ liệu cũ.

### 13.2. Khi dữ liệu thật sự bị xóa

Nếu volume đã bị xóa, Docker không có lệnh chung có thể “undo `docker volume rm`” và khôi phục mọi trường hợp. Khả năng phục hồi phụ thuộc backup, snapshot ở storage backend, filesystem recovery (nếu có) và thao tác tiếp theo. Nên dừng ghi lên môi trường bị ảnh hưởng, lưu log và liên hệ đội quản trị lưu trữ theo quy trình khắc phục; **không khẳng định dữ liệu có thể lấy lại** chỉ vì metadata volume vẫn xuất hiện ở đâu đó.

## 14. Bài thực hành và tiêu chí hoàn thành

### Bài A — Chứng minh khác biệt container và named volume

1. Tạo `storage-demo-data`; tạo `storage-demo-first` và ghi `/data/persist.txt` lẫn `/tmp/only-first.txt` theo phần 4.
2. Xác minh `storage-demo-first` là container đã thoát và xem `Mounts`.
3. Chạy `docker rm storage-demo-first`, rồi kiểm tra tên volume vẫn xuất hiện.
4. Tạo container mới gắn **cùng tên volume**, đọc lại `persist.txt` và xác nhận `only-first.txt` không có.
5. Giải thích vì sao `docker stop` và `docker rm` có tác động khác nhau đối với writable layer.

### Bài B — So sánh anonymous volume và bind mount

1. Tạo một container có `-v /scratch`; đọc `Mounts` để nhận diện tên anonymous volume.
2. So sánh `docker rm` và `docker rm -v` trên **hai container thử nghiệm khác nhau**; giải thích vì sao cần xác minh trước khi dọn.
3. Tạo bind mount từ thư mục host kiểm soát được, ghi một file rồi xóa container; xác minh file vẫn còn trên host.
4. Chạy `--tmpfs /volatile`, ghi một tệp tạm và giải thích vì sao không dùng tmpfs cho dữ liệu cần tồn tại lâu dài.

### Bài C — Docker Compose và tên volume

1. Tạo `compose.yaml` với named volume `records` ở phần 7.
2. Chạy service `writer` hai lần bằng `docker compose -p storage-lesson run --rm writer`; quan sát file tăng số dòng.
3. Chạy `docker compose -p storage-lesson down` rồi xác nhận volume `storage-lesson_records` vẫn tồn tại.
4. Dự đoán hậu quả nếu dùng `-p storage-new` hoặc `docker compose down -v`.
5. Giải thích khi nào nên chọn `external: true` và vì sao nó không thay thế backup.

### Bài D — Backup, restore và vận hành

1. Khi đã dừng mọi writer, tạo một archive của volume thử nghiệm `storage-demo-data`.
2. Restore vào `storage-demo-restored` mới; xác nhận nội dung `persist.txt` khớp.
3. Nếu dùng PostgreSQL trong production, giải thích vì sao chỉ tar data directory đang có giao dịch chưa phải backup nhất quán.
4. Nêu ba yếu tố cần kiểm tra trước khi nâng cấp container dùng volume bền: **backup**, **đường dẫn/tên mount**, **schema và UID/GID tương thích**.
5. Phân biệt cách xóa một volume với quy trình **xóa an toàn mọi bản sao dữ liệu nhạy cảm**.

### 14.1. Dọn tài nguyên lab có kiểm soát

Trước tiên kiểm tra xem còn container nào đang gắn các volume đã tạo không:

~~~bash
docker ps -a --filter volume=storage-demo-data
docker ps -a --filter volume=storage-demo-restored
docker volume ls --filter name=storage-demo
~~~

Chỉ khi chắc chắn đây là **dữ liệu thử nghiệm không cần giữ** và bạn đã kiểm tra bản backup/restore:

~~~bash
docker volume rm storage-demo-data storage-demo-restored
~~~

Nếu volume còn được container khác sử dụng, Docker có thể từ chối xóa; không force xóa hoặc dọn container của dự án khác để vượt qua lỗi đó. Với `storage-lesson_records`, chỉ dùng `docker compose -p storage-lesson down -v` khi đã xác nhận project/volume là của riêng bài lab và không chứa dữ liệu cần lưu.

Anonymous volume của container `storage-demo-anon` có thể vẫn tồn tại nếu bạn đã thực hiện nhánh `docker rm` thường trong thí nghiệm. Hãy dựa vào `Name` đã ghi từ `docker inspect` và danh sách volume để nhận diện **đúng volume thử nghiệm**, không chạy prune toàn Engine để đoán. Thư mục `storage-demo-host` và `backup` trên host cũng cần được dọn **riêng** nếu bạn không muốn lưu các file lab; lệnh `docker volume rm` không xóa các thư mục host đó.

**Tiêu chí hoàn thành:** bạn giải thích được từng nơi Docker lưu dữ liệu, dự đoán chính xác lệnh nào làm mất writable layer và lệnh nào có thể xóa volume, chứng minh named volume tồn tại sau khi xóa container, phân biệt Compose `down` và `down -v`, kiểm tra `Mounts` có bằng chứng và thực hiện được một lần backup/restore dữ liệu thử nghiệm. Đây là cơ sở để vận hành database, uploads và trạng thái ứng dụng bền vững trong Docker Engine/Compose mà không đánh đồng vòng đời container với vòng đời dữ liệu.

### Tài liệu tham khảo

- [Docker: Manage data in Docker](https://docs.docker.com/engine/storage/)
- [Docker: Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker: Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker: tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/)
- [Docker CLI: docker container rm](https://docs.docker.com/reference/cli/docker/container/rm/)
- [Docker CLI: docker container run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Docker CLI: docker volume rm](https://docs.docker.com/reference/cli/docker/volume/rm/)
- [Docker CLI: docker volume prune](https://docs.docker.com/reference/cli/docker/volume/prune/)
- [Docker CLI: docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker Compose: down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose: volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker: Back up, restore, or migrate data volumes](https://docs.docker.com/engine/storage/volumes/#back-up-restore-or-migrate-data-volumes)


