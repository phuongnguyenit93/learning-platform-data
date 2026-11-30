# Khởi chạy Sonatype Nexus Repository bằng container với phiên bản image được ghim

## 1. Mục tiêu và kết quả cần đạt

Sonatype Nexus Repository là dịch vụ quản lý và phân phối artifact trong chuỗi build/phát hành: nhận gói nội bộ qua **hosted repository**, truy xuất gói bên ngoài qua **proxy repository**, và cung cấp endpoint đọc tổng hợp qua **group repository**. Nexus có thể phục vụ Maven, npm, Docker registry và các định dạng được phiên bản/cấu hình đang sử dụng hỗ trợ.

Khi triển khai Nexus dưới dạng container, có hai đối tượng cần quản lý riêng:

- **Container image chạy Nexus:** phần mềm và môi trường chạy của máy chủ Nexus, ví dụ image `sonatype/nexus3`. Bài này tập trung vào việc chọn và **ghim phiên bản image** cho đối tượng này.
- **Artifact được Nexus lưu trữ:** JAR, package npm, Docker/OCI image và metadata nằm trong các repository. Chúng phải tiếp tục tồn tại khi container Nexus được thay thế.

Sau bài học, bạn có thể:

1. Phân biệt ghim **tag phiên bản cụ thể** và ghim **digest SHA-256**.
2. Chạy Nexus bằng `docker run` hoặc Docker Compose, với cổng quản trị và vùng lưu trữ bền vững.
3. Xác minh container đang dùng image nào, kiểm tra Nexus sẵn sàng và hoàn tất đăng nhập lần đầu.
4. Thực hiện restart, thay image có kiểm soát và xác định các lỗi khởi động thường gặp mà không làm mất dữ liệu.

Tất cả lệnh dùng tên `nexus3`, cổng quản trị `8081` và image `sonatype/nexus3` làm ví dụ. **Phải chọn một phiên bản được phê duyệt và thay toàn bộ placeholder trước khi chạy.** Tên tag, digest có sẵn, yêu cầu bộ nhớ, hỗ trợ kiến trúc CPU và thủ tục nâng cấp cần đối chiếu với tài liệu của đúng bản Nexus mà tổ chức sử dụng.

## 2. Vì sao phải ghim image?

Nếu khai báo `sonatype/nexus3:latest` hoặc không ghi tag (Docker mặc định hiểu là `latest`), việc `pull` ở hai thời điểm có thể nhận các bản khác nhau. Một lần triển khai lại, khôi phục sau sự cố hoặc dựng môi trường kiểm thử có thể chạy phần mềm khác bản đã được đánh giá.

| Cách tham chiếu image | Ví dụ minh họa | Tính ổn định | Khi nào dùng |
| --- | --- | --- | --- |
| Tag động | `sonatype/nexus3:latest` | Có thể thay đổi theo thời gian | Không dùng cho triển khai Nexus cần kiểm soát phiên bản |
| Tag phiên bản cụ thể | `sonatype/nexus3:<APPROVED_VERSION>` | Rõ phiên bản, nhưng registry về kỹ thuật vẫn có thể gán lại tag | Bước tối thiểu nếu quy trình quản lý cho phép |
| Digest | `sonatype/nexus3@sha256:<DIGEST>` | Chỉ đích danh manifest/index theo digest | Ưu tiên khi cần tái lập chính xác image tham chiếu |
| Tag kèm digest | `sonatype/nexus3:<APPROVED_VERSION>@sha256:<DIGEST>` | Dễ đọc phiên bản và có danh tính theo digest | Cấu hình minh họa xuyên suốt bài |

**Khi có cả tag và digest, digest quyết định nội dung image được chọn.** Tag là thông tin giúp người vận hành đọc cấu hình, không phải bằng chứng riêng về byte của image. Digest của **multi-platform image index** có thể dẫn đến các manifest theo kiến trúc khác nhau, nên khi yêu cầu bit-for-bit ở nhiều máy phải kiểm soát cả kiến trúc/nền tảng `linux/amd64`, `linux/arm64` và digest phù hợp.

Ghim digest cũng **không tự bảo đảm image an toàn**: nguồn phát hành, tính xác thực, CVE, thay đổi cấu hình và chính sách phê duyệt vẫn phải được kiểm tra. Nexus server image cần được quản lý tương tự mọi thành phần hạ tầng có trạng thái.

## 3. Chuẩn bị máy chạy và chọn image

### 3.1. Điều kiện trước khi khởi động

- Máy đã cài **Docker Engine**; nếu dùng Compose, cần **Docker Compose v2** với lệnh `docker compose`.
- Máy có CPU, RAM, không gian lưu trữ và I/O phù hợp với phiên bản Nexus và khối lượng artifact dự kiến. Nexus sử dụng bộ nhớ, cơ sở dữ liệu và hệ thống lưu trữ lâu dài; không thiết kế máy chỉ theo dung lượng của image.
- Host có thể tải image từ nguồn được phê duyệt, hoặc từ registry mirror nội bộ.
- Cổng TCP `8081` chưa bị ứng dụng khác chiếm. Đường dẫn này phục vụ web UI và API Nexus theo cấu hình mặc định thường gặp.
- Đã quyết định nơi đặt dữ liệu bền vững. Trong các ví dụ, Nexus ghi dữ liệu vào **`/nexus-data`** bên trong container; trên host dùng **Docker named volume** `nexus-data`.
- Đã có chính sách về mật khẩu quản trị ban đầu, quyền publish/read, TLS, sao lưu và giám sát cho môi trường sử dụng thực tế.

Cách dùng `127.0.0.1:8081:8081` ở các lệnh sau chỉ công bố Nexus trên **localhost của máy host**. Với truy cập từ máy khác, đặt reverse proxy có TLS, firewall và cấu hình host name đúng, hoặc thay đổi cách publish cổng theo thiết kế mạng đã phê duyệt.

### 3.2. Tìm tag đúng và ghi lại digest

Trước tiên chọn **tag phiên bản thực sự tồn tại** trong nguồn phát hành chính thức hoặc registry nội bộ. Ví dụ trong Bash, thay `<APPROVED_VERSION>` bằng tag đã duyệt:

```bash
docker pull 'sonatype/nexus3:<APPROVED_VERSION>'

docker image inspect 'sonatype/nexus3:<APPROVED_VERSION>' \
  --format '{{range .RepoDigests}}{{println .}}{{end}}'
```

Đầu ra của lệnh `inspect` có thể có dạng `sonatype/nexus3@sha256:...`. Hãy ghi lại digest của image/reference phù hợp sau khi xác minh registry và kiến trúc. Trong môi trường nhiều kiến trúc, có thể kiểm tra thêm manifest/index bằng công cụ được triển khai, ví dụ `docker buildx imagetools inspect` nếu có Buildx.

Khai báo biến cho các lệnh bên dưới:

```bash
# Thay cả <APPROVED_VERSION> và <DIGEST> bằng giá trị thật.
export NEXUS_IMAGE='sonatype/nexus3:<APPROVED_VERSION>@sha256:<DIGEST>'
docker pull "$NEXUS_IMAGE"
```

Ví dụ trong **PowerShell**, cú pháp biến môi trường tương ứng là:

```powershell
$env:NEXUS_IMAGE = 'sonatype/nexus3:<APPROVED_VERSION>@sha256:<DIGEST>'
docker pull $env:NEXUS_IMAGE
```

Các dấu ngoặc nhọn `<...>` ở ví dụ chỉ là placeholder, **không phải tên tag hoặc digest thật**. Không sao chép nguyên placeholder vào môi trường triển khai. Có thể dùng đường dẫn registry mirror của tổ chức nếu image đó đã được đồng bộ và duyệt theo chính sách nội bộ; khi ấy repository name và digest cần khớp với reference thực tế.

### 3.3. Thông tin cần đưa vào hồ sơ thay đổi

Một cấu hình có thể kiểm toán nên ghi:

| Trường | Ví dụ giá trị cần lưu |
| --- | --- |
| Image repository | `sonatype/nexus3` hoặc registry nội bộ được duyệt |
| Tag phiên bản | `<APPROVED_VERSION>` |
| Digest đầy đủ | `sha256:<DIGEST>` |
| Kiến trúc | `linux/amd64` hoặc nền tảng đã kiểm tra |
| Data volume | `nexus-data` gắn vào `/nexus-data` |
| Cổng UI/API | `127.0.0.1:8081` trên host |
| Trạng thái xác minh | Phiên bản, log startup, API/web, backup/restore test |
| Nguồn phê duyệt | Release note, quy trình kiểm tra bảo mật/nâng cấp của tổ chức |

Điều này giúp phân biệt rõ thay đổi **phiên bản máy chủ Nexus** với thay đổi **các repository và artifact** mà máy chủ đang quản lý.

## 4. Cách 1: khởi chạy trực tiếp bằng Docker

Các lệnh dưới đây dành cho **Bash trên Linux/macOS/WSL** và giả định biến `NEXUS_IMAGE` đã được thiết lập ở phần 3. Để tránh xung đột tên container và cổng, hãy **chọn Docker run hoặc Compose ở phần 5**, không chạy đồng thời cả hai ví dụ trên cùng host.

### 4.1. Tạo volume và chạy container

```bash
docker volume create nexus-data

docker run -d \
  --name nexus3 \
  --restart unless-stopped \
  --stop-timeout 120 \
  -p 127.0.0.1:8081:8081 \
  --mount type=volume,source=nexus-data,target=/nexus-data \
  "$NEXUS_IMAGE"
```

Giải thích từng lựa chọn:

| Thành phần | Vai trò |
| --- | --- |
| `--name nexus3` | Tên container để theo dõi log, inspect và quản trị |
| `--restart unless-stopped` | Cho Docker tự khởi động lại container theo chính sách này |
| `--stop-timeout 120` | Cho tiến trình thêm thời gian dừng có trật tự trước khi Docker buộc kết thúc |
| `-p 127.0.0.1:8081:8081` | Ánh xạ web UI/API vào localhost; không mở công khai |
| `--mount type=volume,.../nexus-data` | Giữ dữ liệu ngoài vòng đời của container |
| `"$NEXUS_IMAGE"` | Dùng reference đã ghim phiên bản/digest, không phụ thuộc `latest` |

Container image là phần có thể thay thế khi nâng cấp; **volume dữ liệu phải tồn tại độc lập**. Không lưu toàn bộ artifact chỉ trên writable layer của container. Nếu không mount `/nexus-data`, xóa container có thể làm mất dữ liệu được ghi trong lớp tạm của nó.

### 4.2. Khi nào dùng bind mount?

Có thể dùng bind mount như `/srv/nexus/data:/nexus-data` nếu tổ chức cần quản trị filesystem host trực tiếp. Khi đó phải xử lý quyền ghi đúng với user/group thực tế của image. Image `sonatype/nexus3` thường vận hành Nexus với UID/GID `200:200`, nhưng phải **kiểm tra image đã ghim** và cách triển khai hiện hành trước khi cấp quyền.

Ví dụ hướng tiếp cận trên Linux:

```bash
# Chỉ thực hiện sau khi xác minh UID/GID của image được sử dụng.
sudo mkdir -p /srv/nexus/data
sudo chown -R 200:200 /srv/nexus/data

# Thay --mount type=volume,... ở lệnh docker run bằng:
# --mount type=bind,source=/srv/nexus/data,target=/nexus-data
```

Nếu dùng Docker Desktop trên Windows, named volume thường đơn giản hơn so với bind mount vào ổ đĩa Windows. Với SELinux/Podman, mount còn có thể cần nhãn truy cập phù hợp. Không chọn `chmod 777` để xử lý lỗi permission.

## 5. Cách 2: dùng Docker Compose để lưu cấu hình triển khai

Compose phù hợp khi cần ghi cấu hình vào mã nguồn hạ tầng, review thay đổi và chạy lại một cách nhất quán.

### 5.1. Tệp `compose.yaml`

```yaml
services:
  nexus:
    image: $NEXUS_IMAGE
    container_name: nexus3
    restart: unless-stopped
    stop_grace_period: 120s
    ports:
      - "127.0.0.1:8081:8081"
    volumes:
      - nexus-data:/nexus-data

volumes:
  nexus-data:
```

Tạo tệp `.env` **cùng thư mục dự án Compose**, thay hai placeholder bằng phiên bản và digest đã duyệt:

```dotenv
NEXUS_IMAGE=sonatype/nexus3:<APPROVED_VERSION>@sha256:<DIGEST>
```

`.env` ở đây chứa **reference của image** chứ không chứa mật khẩu. Docker Compose cũng có thể đọc biến từ môi trường shell; hãy bảo đảm giá trị sử dụng thực tế được kiểm tra và thống nhất với cấu hình đã duyệt.

### 5.2. Kiểm tra và khởi chạy

```bash
docker compose config
docker compose pull
docker compose up -d
docker compose ps
```

`docker compose config` giúp kiểm tra cú pháp và xem giá trị image sau khi nội suy. Nếu `NEXUS_IMAGE` bị thiếu hoặc còn placeholder, hãy sửa trước khi `pull` hay `up`. `docker compose up -d` tạo/chạy dịch vụ; named volume giữ dữ liệu qua các lần tạo lại container với cùng project/volume.

**Lưu ý về tên volume:** Docker Compose thường tạo tên volume có tiền tố theo tên project, ví dụ `<project>_nexus-data`, trong khi lệnh `docker run` ở phần 4 dùng volume tên `nexus-data` trực tiếp. Vì vậy, nếu chuyển giữa Docker run và Compose, cần xác định **đúng volume chứa dữ liệu hiện tại** trước khi thay đổi, tránh chạy Nexus với volume rỗng rồi tưởng đã mất repository. Đừng cố chạy hai container dùng cùng dữ liệu Nexus đồng thời.

Nếu đội vận hành yêu cầu Compose sử dụng **đúng volume hiện có** mang tên `nexus-data`, có thể cấu hình rõ:

```yaml
volumes:
  nexus-data:
    external: true
    name: nexus-data
```

Với cấu hình `external: true`, volume phải được tạo sẵn. Đây là **phương án thay thế** cho phần khai báo `volumes` ở mẫu đầu; không ghép hai khối `volumes` có cùng tên vào một tệp YAML.

## 6. Xác nhận Nexus đã khởi động và sẵn sàng

### 6.1. Kiểm tra container và log

```bash
docker ps --filter 'name=nexus3'
docker logs --tail 100 nexus3
```

Để theo dõi tiến trình startup:

```bash
docker logs -f nexus3
```

Một container có trạng thái **Up** chỉ cho biết tiến trình chính đang chạy; Nexus có thể vẫn đang khởi tạo storage, database hoặc ứng dụng web. Thời gian sẵn sàng thay đổi theo cấu hình, lượng dữ liệu và tài nguyên host. Không coi lệnh `docker ps` là một kiểm tra readiness đủ mạnh.

Kiểm tra endpoint qua localhost:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  http://127.0.0.1:8081/
```

Bạn có thể kiểm tra REST status nếu endpoint và quyền truy cập của phiên bản đó cho phép:

```bash
curl --silent --show-error \
  http://127.0.0.1:8081/service/rest/v1/status
```

Một phản hồi HTTP từ web UI (có thể là trang hoặc chuyển hướng) xác nhận máy chủ có thể truy cập; kiểm tra readiness cần xem thêm phản hồi status, log và chức năng thao tác thực tế. HTTP `401/403` ở API có thể liên quan đến chính sách xác thực, còn `connection refused` thường liên quan tới tiến trình, cổng hoặc ánh xạ mạng. Không kết luận về sức khỏe dịch vụ từ riêng mã HTTP thiếu ngữ cảnh.

### 6.2. Đăng nhập lần đầu

Mở **`http://127.0.0.1:8081/`** trên máy host. Với image Nexus Repository 3 dùng cơ chế mật khẩu mặc định lúc khởi tạo, mật khẩu ngẫu nhiên ban đầu của tài khoản `admin` thường được lưu trong file `/nexus-data/admin.password`. Trên Docker:

```bash
docker exec nexus3 cat /nexus-data/admin.password
```

File này có thể không còn sau khi đã hoàn tất quy trình thiết lập ban đầu hoặc thay đổi phương thức quản lý mật khẩu theo bản/cấu hình. Đọc mật khẩu tại máy quản trị đáng tin cậy, **không đưa nó vào log CI, commit Git, ticket công khai hoặc ảnh chụp chia sẻ**.

Trong trình hướng dẫn lần đầu, đổi mật khẩu mạnh, rà soát truy cập anonymous và thực hiện cấu hình theo chính sách tổ chức. Sau đó tạo tài khoản dịch vụ và quyền riêng cho CI publish, cho developer đọc dependency và cho môi trường triển khai kéo artifact. Không dùng tài khoản `admin` làm credential dùng chung của pipeline.

### 6.3. Xác minh image và mount của container

```bash
docker inspect nexus3 --format '{{.Config.Image}}'
docker inspect nexus3 \
  --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}'
docker image inspect "$NEXUS_IMAGE" --format '{{.Id}}'
```

Kết quả `.Config.Image` cho biết image reference đã truyền vào cấu hình container. `.Id` là image ID cục bộ, **không đồng nhất** với registry manifest digest trong mọi tình huống. Hãy đối chiếu reference đã ghim, manifest/digest và kiến trúc khi cần chứng minh nguồn gốc image.

Mount phải có đích `/nexus-data` và trỏ đúng volume dự kiến. Kiểm tra volume bằng `docker volume inspect <TEN_VOLUME_THUC_TE>`. Khi dùng Compose, lấy tên volume thực tế từ kết quả inspect, không đoán tên theo cấu hình.

## 7. Bảo đảm dữ liệu tồn tại qua restart và thay container

Nexus lưu dữ liệu vận hành lâu dài tại `/nexus-data`. Tùy phiên bản và cấu hình, vùng này chứa dữ liệu repository, blob store, cấu hình và dữ liệu liên quan cơ sở dữ liệu nội bộ. Nếu chọn backend bên ngoài hoặc lưu blob qua object storage, còn có phụ thuộc khác phải được quản trị cùng deployment.

### 7.1. Khởi động lại có kiểm soát

```bash
docker restart nexus3
docker logs --tail 100 nexus3
```

Sau khi khởi động lại, kiểm tra web/API, một repository mẫu và khả năng truy xuất artifact đã publish. Trong môi trường học tập, có thể tạo repository thử nghiệm, publish một artifact không nhạy cảm, restart rồi kiểm tra tải lại đúng asset.

Restart **không phải** phép thử đầy đủ của backup. Để khẳng định khả năng phục hồi, cần thử khôi phục dữ liệu ở môi trường riêng và đối chiếu checksum/digest của các artifact.

### 7.2. Dừng dịch vụ mà giữ dữ liệu

Với `docker run`:

```bash
docker stop nexus3
docker start nexus3
```

Với Compose:

```bash
docker compose stop
docker compose start
```

Lệnh `docker compose down` thường xóa container/network của project nhưng **không tự xóa named volume**, còn tùy chọn `-v` yêu cầu xóa volume. Trong bài thực hành có dữ liệu thật, **không sử dụng `docker compose down -v` hoặc `docker volume rm`** trừ khi đó là thao tác hủy dữ liệu đã được phê duyệt và kiểm tra backup.

Không chạy đồng thời hai tiến trình Nexus độc lập ghi vào cùng `/nexus-data`. Nếu xây dựng mô hình HA, phải theo kiến trúc, giấy phép, database và storage backend được Sonatype hỗ trợ cho phiên bản tương ứng; việc chia sẻ một volume Docker không tự tạo thành cluster an toàn.

## 8. Tài nguyên, mạng và bảo mật sau khởi tạo

### 8.1. CPU, bộ nhớ, đĩa và JVM

Nexus cần thời gian và tài nguyên khi khởi động, tạo index, xử lý metadata, proxy cache, cleanup và backup. Với môi trường thật, cần:

- Cấp CPU/RAM phù hợp tài liệu bản Nexus và tải đồng thời dự kiến.
- Xác định chính sách sizing JVM heap/direct memory nếu cần tùy chỉnh; không sao chép tham số cũ khi chưa kiểm tra phiên bản Java/Nexus của image hiện tại.
- Giám sát dung lượng và I/O của volume/blob store, độ trễ storage, mức sử dụng CPU/RAM, log lỗi và trạng thái repository.
- Cấu hình giới hạn tài nguyên container cẩn thận: đặt memory limit quá thấp có thể làm tiến trình bị OOM kill và restart lặp lại.
- Đảm bảo quy trình backup không làm mất tính nhất quán giữa metadata/database và blob store.

Image Nexus chứa phần mềm được nhà phát hành đóng gói; không nên chép đè JDK hoặc sửa file bên trong container bằng tay để “vá” phiên bản. Muốn nâng cấp máy chủ, hãy triển khai image đã duyệt mới theo quy trình ở phần 9.

### 8.2. Phân biệt cổng UI và cổng Docker registry

Cổng `8081` thường dành cho Nexus UI và REST API. Khi dùng **Docker hosted/proxy/group repository**, client Docker có thể cần một **Docker connector** với cổng/host name riêng hoặc reverse proxy phù hợp. Đừng mặc định có thể `docker push` vào URL Maven/npm dạng `http://host:8081/repository/docker-hosted/`.

Chỉ publish thêm cổng Docker registry khi đã cấu hình connector trong Nexus, port mapping trong container, TLS, host name và firewall. Endpoint của package Maven/npm thường là URL `/repository/<repo-name>/`, nhưng Docker registry có quy tắc client riêng.

### 8.3. Bề mặt truy cập

- Dùng **TLS** và reverse proxy/ingress được cấu hình đúng khi Nexus phục vụ máy khác; cổng localhost trong ví dụ hạn chế truy cập từ bên ngoài.
- Giới hạn quyền đọc, publish, xóa artifact và quản trị repository theo nhóm/người dùng hoặc service account.
- Không chèn bí mật trong `compose.yaml`, image reference hoặc mã nguồn. Dùng secret manager/cơ chế cấu hình an toàn đã chuẩn hóa.
- Thực hiện phân tách release/snapshot, hosted/proxy/group và cleanup/retention theo mục đích.
- Xem xét khả năng bảo vệ artifact, nguồn upstream và quy trình kiểm tra lỗ hổng/chữ ký theo chính sách; **ghim server image** không thay thế kiểm soát chuỗi cung ứng của artifact trong Nexus.

## 9. Nâng cấp Nexus khi image đã được ghim

Ghim phiên bản giúp thay đổi được lên lịch rõ ràng. Nó không có nghĩa giữ nguyên một bản vĩnh viễn; cần theo dõi thông báo bảo mật và khả năng tương thích để cập nhật có kiểm soát.

### 9.1. Chuẩn bị nâng cấp

1. Đọc release notes, yêu cầu Java/JVM, thay đổi cơ sở dữ liệu, tương thích plugin và **đường nâng cấp được hỗ trợ** giữa bản hiện tại và bản đích.
2. Kiểm tra dung lượng trống và trạng thái storage, database, các tác vụ bảo trì và tính sẵn sàng của upstream nếu có.
3. Tạo **backup nhất quán của dữ liệu và metadata** theo tài liệu bản Nexus; bao gồm cấu hình/bí mật cần thiết và mọi backend storage/database liên quan. Thử khả năng khôi phục trước khi thay đổi.
4. Chuẩn bị image version + digest mới, xác minh nguồn phát hành và lưu hồ sơ thay đổi. Thử khởi động/nâng cấp trong môi trường staging có bản sao dữ liệu phù hợp khi cần.
5. Lập kế hoạch downtime/maintenance và xác định tiêu chí rollback dựa trên bản sao dữ liệu đáng tin cậy.

### 9.2. Thay image trong Compose

Cập nhật `NEXUS_IMAGE` trong `.env` thành **tag + digest của bản được phê duyệt mới**, rồi:

```bash
docker compose config
docker compose pull
docker compose up -d
docker compose ps
docker compose logs --tail 100
```

Sau khi container được tạo lại, kiểm tra log, UI/API, version ứng dụng, các repository và một số asset đại diện cho Maven, npm hoặc Docker nếu có. Kiểm tra tác vụ nền/metadata và khả năng CI resolve/publish trên môi trường thích hợp. **Dữ liệu cũ được tiếp tục dùng thông qua volume hoặc storage backend đã cấu hình**, không copy dữ liệu bằng cách sửa filesystem trong container.

Chỉ thay reference image trong một container Docker run đã tạo **không tự làm thay image đang chạy**; phải dừng và tạo lại container với reference mới cùng volume và cấu hình cần giữ. Với Compose, cấu hình khai báo giúp kiểm soát thao tác thay thế thuận tiện hơn.

### 9.3. Vì sao không rollback chỉ bằng tag cũ?

Một bản Nexus mới có thể **di trú (migrate) metadata, database hoặc định dạng lưu trữ** khi startup. Vì vậy, quay lại image cũ nhưng trỏ vào dữ liệu đã được bản mới nâng cấp có thể không được hỗ trợ và gây hỏng dữ liệu. Kịch bản rollback phải dựa trên **bản backup/snapshot nhất quán từ trước khi nâng cấp** và thủ tục khôi phục được hỗ trợ, cùng image cũ phù hợp. Không thử downgrade trực tiếp trên dữ liệu production đang hoạt động.

## 10. Bảng xử lý sự cố khi chạy container

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra và hướng khắc phục |
| --- | --- | --- |
| `docker pull` báo manifest/tag không tồn tại | Tag sai, digest không khớp reference/registry, nền tảng không có manifest | Xác nhận tag thực tế, tên registry, digest và kiến trúc bằng công cụ inspect/registry |
| Container thoát ngay hoặc restart liên tục | Startup lỗi, tham số môi trường không phù hợp, dữ liệu hoặc tài nguyên có vấn đề | `docker logs nexus3`, `docker inspect nexus3`, kiểm tra OOM/dung lượng/quyền |
| Lỗi `bind: address already in use` | Cổng host 8081 đã có tiến trình khác | Kiểm tra tiến trình/port mapping và chọn địa chỉ/cổng phù hợp |
| Nexus không ghi được `/nexus-data` | UID/GID hoặc quyền bind mount sai; volume không cho ghi | Xác định user của image đã ghim, owner/quyền filesystem và SELinux nếu có |
| UI không mở dù container Up | Nexus chưa ready, map sai cổng, host firewall/proxy | Theo dõi log startup, thử localhost trên host, kiểm tra `docker port nexus3` |
| Truy cập từ máy khác thất bại | Mapping chỉ bind `127.0.0.1` | Dùng reverse proxy TLS hoặc mở cổng có kiểm soát theo kiến trúc mạng |
| Restart xong như một Nexus mới | Container gắn nhầm volume hoặc không có mount dữ liệu bền vững | Kiểm tra `docker inspect` mục `Mounts`, đối chiếu tên volume và bản backup |
| Không đọc được `admin.password` | Setup đã hoàn tất, đường dẫn/volume khác, hoặc cấu hình bản khác | Kiểm tra trạng thái khởi tạo, volume hiện tại và cơ chế reset được hỗ trợ |
| CI pull Maven được nhưng `docker push` thất bại | Chưa tạo Docker hosted connector, sai endpoint/TLS/quyền | Xem cấu hình Docker repository, port mapping, hostname, service account |
| Sau nâng cấp dữ liệu không tương thích | Bỏ qua bước nâng cấp được hỗ trợ hoặc migration lỗi | Dừng thay đổi, giữ log/bằng chứng, khôi phục từ backup nhất quán theo hướng dẫn |

Khi lỗi xuất hiện, xác định **tầng bị lỗi** trước: image/registry → container runtime → mount/storage → tiến trình Nexus → API/registry endpoint → quyền và CI/CD. Tránh xóa volume, file blob hoặc database để “khởi động lại sạch” khi chưa hiểu nguyên nhân.

## 11. Bài thực hành kiểm tra cấu hình

**Tình huống A: Nhóm dùng `sonatype/nexus3:latest` trong Compose. Một tháng sau, máy staging khởi tạo lại và phiên bản Nexus thay đổi ngoài dự kiến.** Điều gì cần điều chỉnh?

**Đáp án:** Chọn tag phiên bản được phê duyệt và ưu tiên cố định reference bằng digest; ghi nhận kiến trúc, lưu reference trong cấu hình có kiểm soát, cập nhật có chủ đích sau đánh giá tương thích.

**Tình huống B: Đã chạy `docker run` mà không mount `/nexus-data`. Người vận hành xóa container để tạo lại với image mới.** Rủi ro là gì?

**Đáp án:** Dữ liệu viết trong writable layer của container cũ có thể mất. Cần dùng named volume/bind mount hoặc storage backend bền vững ngay từ đầu, kèm backup nhất quán trước mọi thay đổi.

**Tình huống C: Một bản Compose dùng volume `demo_nexus-data`; người vận hành tạo container khác với `nexus-data` và thấy kho rỗng.** Đây có chắc là mất artifact không?

**Đáp án:** Chưa thể kết luận. Hai tên volume có thể trỏ vào hai vùng dữ liệu khác nhau. Kiểm tra mount thực tế của container cũ/mới, trạng thái volume và backup trước khi can thiệp.

**Tình huống D: Nexus container lên trạng thái `Up` nhưng REST status chưa trả kết quả mong đợi.** Bước tiếp theo?

**Đáp án:** Đọc log và chờ quá trình startup/migration hoàn tất, kiểm tra readiness/API với quyền phù hợp, dung lượng và bộ nhớ. Trạng thái `Up` không đồng nghĩa ứng dụng sẵn sàng phục vụ artifact.

**Tình huống E: Sau khi cập nhật image, bản Nexus mới đã chạy migration database. Có thể dùng lại image cũ với volume hiện tại để rollback nhanh không?**

**Đáp án:** Không mặc định an toàn. Phải kiểm tra chính sách hỗ trợ downgrade; thông thường cần kế hoạch rollback dựa trên backup/snapshot nhất quán có trước nâng cấp, thay vì gắn image cũ vào metadata đã được migration.

## 12. Checklist hoàn thành bài thực hành

- [ ] Image Nexus lấy từ nguồn được duyệt, đã thay tag mẫu bằng **phiên bản cụ thể** và ghi **SHA-256 digest**.
- [ ] Đã kiểm tra `docker compose config` hoặc `docker inspect` để xác nhận reference, mount và cổng.
- [ ] `/nexus-data` nằm trên volume/storage bền vững, có owner/quyền phù hợp.
- [ ] Container khởi động, log không có lỗi chặn, UI/API sẵn sàng và có thể đăng nhập.
- [ ] Mật khẩu admin ban đầu được xử lý an toàn, quyền CI và truy cập người dùng được phân tách.
- [ ] Đã thử restart và xác nhận một asset mẫu vẫn tải được.
- [ ] Có phương án backup/restore và đường nâng cấp được kiểm tra trước khi thay digest ở production.

**Điểm cần nhớ:** Khởi chạy Nexus bằng container chỉ làm nhiệm vụ đóng gói **phần mềm máy chủ**. Cấu hình image bằng **tag phiên bản cụ thể + digest**, giữ dữ liệu tại `/nexus-data` hoặc storage backend bền vững, kiểm tra readiness sau startup, và chỉ nâng cấp khi đã có backup nhất quán cùng kế hoạch phục hồi. Khi đó Nexus mới có thể làm kho artifact tin cậy cho Maven, npm, Docker registry và các pipeline CI/CD.
