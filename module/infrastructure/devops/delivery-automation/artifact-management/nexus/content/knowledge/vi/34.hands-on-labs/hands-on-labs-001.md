# Dựng Nexus bằng container với dữ liệu bền vững

Trong bài thực hành này, bạn triển khai Sonatype Nexus Repository bằng Docker Compose, lưu dữ liệu vào Docker named volume và kiểm chứng dữ liệu vẫn còn sau khi xóa rồi tạo lại container. Bạn sẽ đăng nhập lần đầu, tạo một Maven hosted repository để làm dấu kiểm tra, xem volume đang được gắn vào đâu và tạo một bản backup nhất quán.

Đây là môi trường thực hành một node trên máy cá nhân. Nó phù hợp để học cách đóng gói và quản lý dữ liệu của Nexus; triển khai production cần thiết kế riêng về tài nguyên, TLS, database, blob store, backup, giám sát và tính sẵn sàng.

## 1. Mục tiêu và điều kiện chuẩn bị

Sau bài thực hành, bạn có thể:

- Chạy image chính thức `sonatype/nexus3` bằng Docker Compose.
- Gắn `/nexus-data` với named volume để cấu hình, database và blob store mặc định tồn tại ngoài vòng đời container.
- Lấy mật khẩu admin ban đầu và hoàn tất wizard thiết lập.
- Tạo một repository kiểm tra, sau đó tái tạo container và xác minh repository vẫn còn.
- Backup dữ liệu của named volume khi Nexus đã dừng an toàn.

Chuẩn bị Docker Engine hoặc Docker Desktop có hỗ trợ Linux containers, Docker Compose v2 và một trình duyệt. Cổng TCP `8081` trên máy host phải còn trống. Cấp CPU, RAM và dung lượng đĩa theo [System Requirements của Sonatype](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html); Nexus cần thời gian khởi động và không nên chạy trong Docker Desktop với giới hạn bộ nhớ quá thấp.

Image `sonatype/nexus3` là image Linux. Từ Nexus Repository 3.91.0, tag mặc định dùng Alpine; Sonatype cũng cung cấp biến thể UBI với hậu tố `-ubi`. Image hiện hỗ trợ `linux/amd64` và `linux/arm64`. Nếu máy đang dùng Windows, hãy bật chế độ Linux containers trong Docker Desktop.

Chọn một bản Nexus 3 còn được Sonatype hỗ trợ và pin version cụ thể. Ví dụ dưới đây dùng `3.98.3`, một tag thuộc các bản phát hành được Sonatype liệt kê tại thời điểm biên soạn. Trước khi thực hành, hãy kiểm tra [trạng thái hỗ trợ phiên bản](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html) và tag image tương ứng; tránh dùng `latest` cho môi trường cần tái lập.

## 2. Tạo thư mục và cấu hình Compose

Tạo thư mục riêng cho lab, sau đó tạo hai file `compose.yaml` và `.env` trong đó:

```text
nexus-container-lab/
├── .env
├── compose.yaml
└── backups/
```

Nội dung file `.env`:

```dotenv
NEXUS_VERSION=3.98.3
```

Nội dung file `compose.yaml`:

```yaml
services:
  nexus:
    image: sonatype/nexus3:${NEXUS_VERSION:?Set NEXUS_VERSION in .env}
    container_name: nexus
    restart: unless-stopped
    ports:
      - "127.0.0.1:8081:8081"
    volumes:
      - nexus-data:/nexus-data
    environment:
      INSTALL4J_ADD_VM_PARAMS: "-Djava.util.prefs.userRoot=/nexus-data/javaprefs"
    stop_grace_period: 2m

volumes:
  nexus-data:
    name: nexus-data
```

Giải thích cấu hình:

- `sonatype/nexus3:${NEXUS_VERSION...}` lấy tag từ `.env`. Khi thay version, bạn có thể kiểm tra thay đổi trước khi tạo container mới.
- `127.0.0.1:8081:8081` chỉ publish giao diện ra loopback của máy host. Máy khác trong mạng không thể truy cập trực tiếp qua binding này.
- `nexus-data:/nexus-data` gắn named volume vào data directory của Nexus. Đây là cách lưu trữ được Sonatype khuyến nghị cho Docker.
- `INSTALL4J_ADD_VM_PARAMS` đặt Java preferences dưới `/nexus-data/javaprefs`. Nexus dùng Java preferences để lưu license; đặt thư mục này trong volume giúp license tồn tại qua lần tạo lại container.
- `stop_grace_period: 2m` cho Nexus thời gian đóng database và hoàn tất shutdown trước khi Docker dừng container.

Named volume `nexus-data` được đặt tên tường minh để dễ kiểm tra và backup. Docker quản lý volume bên ngoài filesystem của container, vì vậy việc thay container không làm mất volume.

## 3. Tải image và khởi động Nexus

Mở terminal tại thư mục lab và kiểm tra cấu hình Compose đã được nội suy đúng:

```bash
docker compose version
docker compose config
```

Nếu cấu hình hợp lệ, tải image và tạo container:

```bash
docker compose pull
docker compose up -d
docker compose ps
```

Theo dõi log khởi động:

```bash
docker compose logs -f --tail=100 nexus
```

Lần khởi động đầu có thể mất vài phút. Chờ đến khi log cho thấy ứng dụng đã hoàn tất khởi tạo và giao diện trả lời tại `http://localhost:8081/`. Nhấn `Ctrl+C` chỉ để thoát chế độ theo dõi log; lệnh này không dừng container.

Mở `http://localhost:8081/` trong trình duyệt. Lấy mật khẩu ban đầu từ file trong volume:

```bash
docker compose exec nexus cat /nexus-data/admin.password
```

Tên đăng nhập ban đầu là `admin`. Dùng mật khẩu vừa đọc để đăng nhập. Trong wizard lần đầu:

1. Đặt mật khẩu admin mới và lưu mật khẩu trong password manager.
2. Cấu hình email quản trị nếu lab có SMTP.
3. Chọn chính sách anonymous access. Với lab này, nên tắt anonymous access để repository yêu cầu xác thực.
4. Hoàn tất wizard và đăng nhập lại nếu giao diện yêu cầu.

File `admin.password` là file tạm để bootstrap; Nexus xóa file sau khi mật khẩu admin được thay đổi. Vì vậy, nếu lệnh `cat` không tìm thấy file sau khi wizard đã hoàn tất thì đó là hành vi bình thường.

## 4. Tạo dữ liệu để kiểm chứng persistence

Trong giao diện Nexus, mở **Settings → Repositories → Create repository** và chọn `maven2 (hosted)`. Tạo repository với cấu hình:

| Trường | Giá trị thực hành |
|---|---|
| Name | `maven-lab-hosted` |
| Version Policy | `Release` |
| Deployment Policy | `Disable redeploy` |
| Blob Store | Default |

Lưu repository và xác nhận tên `maven-lab-hosted` xuất hiện trong danh sách Repositories. Đây là dấu kiểm tra cấu hình được lưu trong dữ liệu Nexus. Nếu có Maven project mẫu, bạn có thể deploy một component thử nghiệm vào hosted repository này và ghi lại tọa độ để kiểm tra thêm sau khi tái tạo container.

Để có một artifact cụ thể làm dấu kiểm tra, tạo file `persistence-check.pom` trong thư mục lab với nội dung:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab.acme</groupId>
  <artifactId>persistence-check</artifactId>
  <version>1.0.0</version>
  <packaging>pom</packaging>
</project>
```

Upload POM theo Maven layout. `curl` sẽ hỏi mật khẩu tương ứng với user `admin`; không đặt mật khẩu trực tiếp trong lệnh:

```bash
curl --user admin --upload-file persistence-check.pom \
  http://127.0.0.1:8081/repository/maven-lab-hosted/lab/acme/persistence-check/1.0.0/persistence-check-1.0.0.pom
```

Trong Windows PowerShell, gọi `curl.exe` để tránh alias `curl` của PowerShell:

```powershell
curl.exe --user admin --upload-file .\persistence-check.pom `
  http://127.0.0.1:8081/repository/maven-lab-hosted/lab/acme/persistence-check/1.0.0/persistence-check-1.0.0.pom
```

Trong Nexus, mở **Browse → maven-lab-hosted** và xác nhận component `lab.acme:persistence-check:1.0.0` cùng asset POM đã xuất hiện. Ghi lại tọa độ này để kiểm tra sau khi tái tạo container.

Kiểm tra volume ở terminal:

```bash
docker volume inspect nexus-data
docker inspect nexus --format '{{range .Mounts}}{{println .Name .Destination .RW}}{{end}}'
```

Kết quả cần cho thấy volume `nexus-data` được gắn tại `/nexus-data` và mount có quyền đọc/ghi. Nếu không thấy mount này, dừng lab và sửa Compose trước khi tạo dữ liệu quan trọng.

## 5. Tái tạo container và xác minh dữ liệu còn nguyên

Thí nghiệm này chứng minh dữ liệu nằm ngoài container. Từ thư mục lab, chạy:

```bash
# Dừng và xóa container/network của project; giữ lại named volume
docker compose down

# Tạo container mới và gắn lại named volume cũ
docker compose up -d
docker compose ps
```

Chờ Nexus khởi động xong rồi mở lại `http://localhost:8081/`. Đăng nhập bằng mật khẩu admin đã đặt ở bước trước và kiểm tra repository `maven-lab-hosted` vẫn tồn tại. Nếu đã deploy component mẫu, hãy kiểm tra component đó và tải lại để so sánh nội dung/checksum.

Xác nhận Docker vẫn giữ volume:

```bash
docker volume inspect nexus-data
```

**Điểm kiểm tra**

- Container mới có ID khác container cũ.
- Volume `nexus-data` vẫn tồn tại và được mount tại `/nexus-data`.
- Mật khẩu admin đã đổi vẫn có hiệu lực.
- Repository `maven-lab-hosted` và dữ liệu thử nghiệm vẫn còn.
- Component `lab.acme:persistence-check:1.0.0` và asset POM vẫn có thể được duyệt hoặc tải xuống.

Nếu repository biến mất sau khi tạo container mới, hãy kiểm tra tên volume thực tế, project Compose, mount đích `/nexus-data` và file `.env`. Hai project Compose khác nhau có thể tạo volume có tên khác nhau nếu không khai báo `name` cố định.

## 6. Tạo backup nhất quán của named volume

Named volume giúp dữ liệu tồn tại qua vòng đời container, nhưng không thay thế backup. Với lab một node dùng cấu hình mặc định, database và blob store file-based thường nằm trong `/nexus-data`. Để tạo một bản archive nhất quán, dừng Nexus một cách graceful trước khi đọc volume.

Trên Linux/macOS hoặc shell Bash có Docker CLI:

```bash
mkdir -p backups
docker compose stop -t 120 nexus

docker run --rm \
  --mount type=volume,source=nexus-data,target=/source,readonly \
  --mount type=bind,source="$(pwd)/backups",target=/backup \
  alpine:3.22 \
  sh -c 'tar -czf /backup/nexus-data-backup.tgz -C /source .'

docker compose start nexus
```

Trên Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force .\backups | Out-Null
docker compose stop -t 120 nexus

docker run --rm `
  --mount "type=volume,source=nexus-data,target=/source,readonly" `
  --mount "type=bind,source=$((Get-Location).Path)\backups,target=/backup" `
  alpine:3.22 `
  sh -c "tar -czf /backup/nexus-data-backup.tgz -C /source ."

docker compose start nexus
```

Kiểm tra file `backups/nexus-data-backup.tgz` tồn tại và có dung lượng hợp lý. Nếu lệnh backup thất bại, kiểm tra nguyên nhân và khởi động lại Nexus bằng `docker compose start nexus` sau khi đã xử lý. Giữ bản backup ở vị trí tách biệt với Docker host hoặc đồng bộ sang hệ thống backup của tổ chức.

Khi diễn tập restore, giải nén vào một named volume mới và khởi chạy một instance kiểm thử bằng đúng version Nexus tương ứng, trên cổng host khác. Xác minh repository, component, người dùng và cấu hình trước khi coi backup là dùng được. Không giải nén đè lên volume đang phục vụ.

Với triển khai dùng PostgreSQL bên ngoài hoặc blob store bên ngoài, archive `nexus-data` không bao gồm toàn bộ dữ liệu. Cần backup database và repository data tương ứng gần cùng thời điểm theo hướng dẫn Backup and Restore của Sonatype. Không sao chép riêng một phần blob store rồi coi đó là bản backup hoàn chỉnh.

## 7. Thử nghiệm bind mount và quyền truy cập

Named volume là lựa chọn phù hợp cho bài lab. Khi cần đặt dữ liệu trên một filesystem cụ thể của Linux host, có thể dùng bind mount. Ví dụ:

```bash
mkdir -p ./nexus-data
sudo chown -R 200 ./nexus-data
```

Thay phần `volumes` trong service bằng:

```yaml
    volumes:
      - ./nexus-data:/nexus-data
```

Tiến trình Nexus trong image chính thức chạy với UID `200`, vì vậy thư mục host phải cho phép user này ghi dữ liệu. Chỉ thay đổi owner trên thư mục lab đã xác định. Không dùng `chmod -R 777` và không chạy `chown` trên thư mục dùng chung.

Trên Docker Desktop với Windows/macOS, quyền và hiệu năng bind mount phụ thuộc lớp chia sẻ filesystem của Docker Desktop. Nếu mục tiêu chỉ là học cách giữ dữ liệu qua vòng đời container, tiếp tục dùng named volume sẽ đơn giản và ổn định hơn.

## 8. Cập nhật image và dọn dẹp lab

Trước khi cập nhật Nexus, tạo backup và đọc release notes cùng hướng dẫn upgrade để xác định đường nâng cấp được hỗ trợ. Cập nhật tag trong `.env`, sau đó tải image mới và tái tạo container:

```bash
docker compose pull
docker compose up -d
docker compose logs -f --tail=100 nexus
```

Không thay version bằng `latest` một cách tự động và không bỏ qua các bước nâng cấp bắt buộc giữa các version line. Giữ lại bản backup trước nâng cấp cho đến khi đã kiểm tra đăng nhập, repository, component và log sau nâng cấp.

Khi kết thúc lab, dừng project:

```bash
docker compose down
```

Lệnh trên giữ named volume để có thể tiếp tục lab sau này. Nếu muốn xóa hoàn toàn dữ liệu lab, cần hiểu rằng lệnh sau sẽ xóa volume và toàn bộ cấu hình, tài khoản, repository cùng artifact trong volume:

```bash
docker compose down --volumes
```

Chỉ chạy lệnh xóa volume khi chắc chắn dữ liệu lab không còn cần dùng. Không dùng lệnh này như một bước dọn dẹp thông thường sau mỗi lần dừng container.

## 9. Xử lý lỗi thường gặp

| Hiện tượng | Kiểm tra | Cách xử lý |
|---|---|---|
| Cổng `8081` đã được sử dụng | `docker compose ps`, kiểm tra tiến trình đang lắng nghe cổng host. | Dừng dịch vụ chiếm cổng hoặc đổi host port, ví dụ `127.0.0.1:8082:8081`. |
| Container thoát ngay sau khi tạo | `docker compose ps -a` và `docker compose logs nexus`. | Kiểm tra tài nguyên Docker Desktop, dung lượng đĩa, tag image, kiến trúc CPU và lỗi quyền volume. |
| Giao diện chưa sẵn sàng | `docker compose logs -f nexus`. | Chờ startup hoàn tất; không restart liên tục trong khi Nexus đang khởi tạo database. |
| `Permission denied` trên `/nexus-data` | Kiểm tra kiểu volume và owner của bind mount. | Với bind mount Linux, cấp quyền cho UID `200`; với named volume, kiểm tra volume có mount đúng không. |
| Mất repository sau khi tạo container mới | `docker inspect nexus` và `docker volume inspect nexus-data`. | Xác minh container mới đang mount đúng named volume cũ tại `/nexus-data`. |
| Không tìm thấy `admin.password` | Kiểm tra wizard đã đổi mật khẩu chưa. | Sau khi đổi mật khẩu, file được xóa; dùng mật khẩu mới đã lưu. |
| License biến mất sau khi tái tạo container | Kiểm tra `INSTALL4J_ADD_VM_PARAMS` và `/nexus-data/javaprefs`. | Đặt Java preferences dưới data volume và cài lại license theo hướng dẫn Sonatype. |
| Backup archive quá nhỏ hoặc thiếu repository | Kiểm tra thời điểm dừng container, mount source và blob store/database có nằm ngoài `/nexus-data` không. | Tạo lại backup nhất quán; backup riêng database và storage bên ngoài nếu kiến trúc dùng chúng. |

## 10. Bài tập mở rộng và tiêu chí hoàn thành

Thực hiện các thử thách sau sau khi lab cơ bản hoạt động:

1. Đổi host port sang `8082` nhưng giữ container port `8081`; xác nhận URL mới truy cập được.
2. Tạo thêm một hosted repository snapshot và so sánh cấu hình Version Policy với repository release.
3. Deploy một component thử nghiệm, tái tạo container và xác minh component vẫn tải được.
4. Tạo backup, khởi tạo named volume restore riêng và thực hành khôi phục trong một instance cô lập.
5. Thử dừng Docker Desktop rồi khởi động lại; xác minh container và named volume vẫn ở trạng thái mong đợi.

Lab hoàn thành khi bạn có thể chứng minh Nexus đang chạy từ image đã pin version, `/nexus-data` được mount vào named volume, đăng nhập bằng mật khẩu admin do bạn đặt, repository thử nghiệm tồn tại sau khi container được tái tạo và một bản backup dữ liệu đã được tạo thành công.

## Tài liệu tham khảo

- [Sonatype: Dockerized Nexus Repository 3](https://github.com/sonatype/docker-nexus3) — image chính thức, cổng 8081, UID 200, `/nexus-data`, named volume và các tham số runtime.
- [Sonatype: Container Deployment](https://help.sonatype.com/en/cloud-deployments.html) — image Docker chính thức, nền tảng Linux và biến thể Alpine/UBI.
- [Sonatype: Install Self-Hosted Nexus Repository](https://help.sonatype.com/en/install-nexus-repository.html) — mật khẩu admin ban đầu, post-install checklist và lưu Java preferences/license trên persistent storage.
- [Sonatype: Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html) — nguyên tắc backup database và repository data.
- [Sonatype: Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html) — backup blob store và database gần cùng thời điểm.
- [Sonatype: Nexus Repository 3 Versions Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html) — kiểm tra version line còn được hỗ trợ trước khi pin hoặc nâng cấp image.
