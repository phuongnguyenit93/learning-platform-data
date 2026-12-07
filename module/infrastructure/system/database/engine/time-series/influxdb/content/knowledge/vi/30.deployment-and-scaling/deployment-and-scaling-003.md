# Volume bền vững, quyền tệp và khởi động lại an toàn

> **Chương:** Triển khai và mở rộng  
> **Học phần:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Bảo đảm dữ liệu và metadata InfluxDB tồn tại qua lần restart, recreate container hoặc reschedule pod; cấp quyền đọc/ghi đúng cho process; và dừng/khởi động lại mà không làm mất WAL hoặc tạo node identity ngoài ý muốn. Bài phân biệt InfluxDB 1.x, 2.x, 3 Core và 3 Enterprise.

## 1. Vì sao volume và quyền tệp quyết định độ bền dữ liệu?

InfluxDB ghi dữ liệu vào các vùng lưu trữ có vai trò khác nhau: WAL giữ các write gần nhất, engine files lưu dữ liệu đã persist, còn metadata store giữ thông tin database, bucket, user, task, table hoặc node tùy thế hệ. Nếu container chỉ ghi vào writable layer, dữ liệu có thể biến mất khi container bị xóa và tạo lại. Nếu volume được mount nhưng process không có quyền ghi, server có thể không khởi động, không tạo shard/file mới hoặc dừng khi flush WAL.

Một triển khai bền vững cần thỏa mãn đồng thời:

1. **Đúng đường dẫn:** volume phải được mount vào đúng thư mục mà cấu hình InfluxDB sử dụng.
2. **Đúng phạm vi dữ liệu:** persist cả data, WAL và metadata/config cần thiết của phiên bản đang chạy.
3. **Đúng danh tính process:** user/group chạy InfluxDB có quyền traverse thư mục cha, đọc file hiện hữu và tạo/sửa/xóa file trong thư mục dữ liệu.
4. **Đúng vòng đời:** container/pod/service phải có đủ thời gian dừng graceful trước khi bị force-kill.
5. **Đúng identity:** khi khởi động lại cùng node, giữ node ID, cluster ID và object-store configuration tương ứng.

Volume bền vững không thay thế backup. Volume bảo vệ dữ liệu trước việc thay container hoặc host process; backup độc lập bảo vệ trước xóa nhầm, hỏng storage, lỗi vận hành và thảm họa.

## 2. Phân biệt layout lưu trữ theo thế hệ InfluxDB

Không dùng một đường dẫn volume chung cho mọi phiên bản. InfluxDB 1.x và 2.x dùng TSM trên filesystem; InfluxDB 3 tổ chức dữ liệu qua object store và có thể dùng local filesystem làm object store.

| Phiên bản | Thành phần chính | Đường dẫn thường gặp trên Linux |
| --- | --- | --- |
| InfluxDB 1.x OSS | TSM data, WAL, metastore | /var/lib/influxdb/data, /var/lib/influxdb/wal, /var/lib/influxdb/meta |
| InfluxDB 2.x package | Engine data/WAL, BoltDB, SQLite | /var/lib/influxdb/engine, /var/lib/influxdb/influxd.bolt, /var/lib/influxdb/influxd.sqlite |
| InfluxDB 2.x Docker Hub | Engine data/WAL, BoltDB, SQLite | /var/lib/influxdb2/engine, /var/lib/influxdb2/influxd.bolt, /var/lib/influxdb2/influxd.sqlite |
| InfluxDB 3 Core/Enterprise dùng file object store | Object files, catalog và WAL trong data directory; plugin directory riêng | Thường dùng /var/lib/influxdb3/data và /var/lib/influxdb3/plugins |
| InfluxDB 3 Core/Enterprise dùng S3/GCS/Azure | Time-series objects và catalog trong object storage; plugin directory tùy triển khai | Bucket/container là nơi persist dữ liệu; data-dir dành cho file object store |

### 2.1. InfluxDB 1.x: TSM, WAL và metastore

InfluxDB 1.x OSS dùng ba vùng chính:

- [data].dir: TSM files và shard data. Mặc định package Linux là /var/lib/influxdb/data.
- [data].wal-dir: Write-Ahead Log. Mặc định là /var/lib/influxdb/wal.
- [meta].dir: metastore, gồm thông tin database, retention policy, shard, user và continuous query. Mặc định là /var/lib/influxdb/meta.

Nếu đổi vị trí lưu trữ, cập nhật cả cấu hình và volume mount. Chỉ mount data mà bỏ wal hoặc meta có thể khiến hệ thống khởi động với trạng thái không đầy đủ hoặc mất dữ liệu gần nhất.

Ví dụ cấu hình:

~~~toml
[meta]
  dir = "/srv/influxdb/meta"

[data]
  dir = "/srv/influxdb/data"
  wal-dir = "/srv/influxdb/wal"
~~~

Các biến môi trường tương ứng gồm INFLUXDB_META_DIR, INFLUXDB_DATA_DIR và INFLUXDB_DATA_WAL_DIR. Kiểm tra giá trị runtime trước khi tạo volume; không suy ra đường dẫn chỉ từ tên package.

### 2.2. InfluxDB 2.x: engine, BoltDB và SQLite

InfluxDB 2.x vẫn dùng TSM engine cho time-series data. Engine path có:

- engine/data/: TSM data, bucket và shard files.
- engine/wal/: WAL files.
- influxd.bolt: metadata dạng key-value, gồm các đối tượng quản trị như organization, bucket, user, token và task.
- influxd.sqlite: metadata SQL như notebooks và annotations.
- configs/: cấu hình kết nối của CLI; đường dẫn có thể khác theo cách cài đặt.

Đường dẫn package Linux thường nằm dưới /var/lib/influxdb/. Docker Hub image dùng /var/lib/influxdb2/, khác với package để hỗ trợ tách dữ liệu v1 và v2 khi migration. Nếu chỉ mount engine/, file Bolt và SQLite vẫn có thể nằm trong container và mất khi container bị recreate.

Khi cần đổi đường dẫn, kiểm tra engine-path, bolt-path và sqlite-path trong cấu hình/CLI của đúng bản InfluxDB 2.x. Với Docker, mount toàn bộ data root /var/lib/influxdb2 thường dễ bảo toàn đầy đủ state hơn việc chỉ mount một thư mục con.

### 2.3. InfluxDB 3 Core và Enterprise: local file hay remote object store

InfluxDB 3 lưu dữ liệu time-series ở dạng Parquet và dùng object storage. Có hai kiểu triển khai quan trọng:

- **File object store:** dữ liệu persist trên local filesystem. data-dir là bắt buộc và thư mục này phải nằm trên volume bền vững.
- **Remote object store:** dùng S3/S3-compatible, Google Cloud Storage hoặc Azure Blob Storage. Dữ liệu và catalog được persist trong object store; không cần mount một local data directory làm nơi chứa Parquet files như file object store.

memory và memory-throttled là object store không persist dữ liệu qua shutdown; chỉ dùng cho development/test. Không chọn các mode này khi yêu cầu dữ liệu tồn tại sau restart.

Ví dụ Core dùng local file object store:

~~~bash
influxdb3 serve \
  --node-id=node0 \
  --object-store=file \
  --data-dir=/var/lib/influxdb3/data \
  --plugin-dir=/var/lib/influxdb3/plugins
~~~

node-id là một phần của storage path. Giữ nguyên node ID khi restart với cùng data directory hoặc object store. Enterprise còn có cluster-id; mọi node trong cluster dùng cùng cluster ID, còn mỗi process có node ID riêng và ổn định qua các lần restart.

## 3. Thiết kế volume bền vững

### 3.1. Quy tắc chung

- Mount volume vào đúng path đã cấu hình; mount sai path có thể khiến server tạo một database mới trong filesystem của container.
- Với TSM, giữ data và WAL trên storage có durability và fsync semantics phù hợp. Nếu tách data/WAL thành hai volume, phải persist cả hai.
- Với InfluxDB 2.x, giữ engine, BoltDB và SQLite cùng vòng đời backup/restore.
- Với InfluxDB 3 file object store, mount thư mục được truyền vào data-dir; mount plugin directory riêng nếu sử dụng plugin.
- Mỗi process cần data directory riêng. Không cho hai InfluxDB process cùng ghi một TSM engine directory hoặc cùng dùng một file-object-store directory.
- Không dùng emptyDir hoặc container writable layer làm nơi lưu dữ liệu production cần tồn tại qua pod/container recreation.
- Kiểm tra mount là read-write và dung lượng/inode đủ trước khi khởi động.

### 3.2. Docker bind mount và named volume

Bind mount lưu dữ liệu ở một đường dẫn host xác định; named volume do Docker quản lý. Cả hai đều có thể tồn tại sau khi container bị xóa nếu không chủ động xóa volume/host directory.

Ví dụ InfluxDB 1.x:

~~~bash
mkdir -p ./influxdb1-data
sudo chown -R 1500:1500 ./influxdb1-data

docker run -d \
  --name influxdb1 \
  --restart unless-stopped \
  --publish 8086:8086 \
  --volume "$(pwd)/influxdb1-data:/var/lib/influxdb" \
  influxdb:1.13.2
~~~

Image InfluxDB 1.x Docker được tài liệu hóa chạy bằng user influxdb với UID/GID 1500:1500. Host directory cần cho UID/GID đó quyền ghi. Nếu dùng image khác hoặc image tùy biến, kiểm tra user thực tế thay vì áp dụng máy móc con số này.

Ví dụ InfluxDB 2.x Docker Hub:

~~~bash
mkdir -p ./influxdb2-data

docker run -d \
  --name influxdb2 \
  --restart unless-stopped \
  --publish 8086:8086 \
  --volume "$(pwd)/influxdb2-data:/var/lib/influxdb2" \
  influxdb:2.10.1
~~~

Mount root /var/lib/influxdb2 để bảo toàn engine/, influxd.bolt và influxd.sqlite. Không giả định UID/GID của image v2 giống image v1 hoặc v3; xác minh user của image đang pin và cấp quyền tương ứng.

### 3.3. Docker InfluxDB 3 Core với file object store

Docker image InfluxDB 3 chạy bằng user non-root mặc định có UID/GID 1500:1500. Tạo host directories và cấp quyền trước khi khởi động container:

~~~bash
mkdir -p "$HOME/.influxdb3/core/data" \
  "$HOME/.influxdb3/core/plugins"

docker run --rm --user root \
  --volume "$HOME/.influxdb3/core:/var/lib/influxdb3" \
  --entrypoint chown \
  influxdb:3.12.3-core \
  1500:1500 /var/lib/influxdb3/data /var/lib/influxdb3/plugins
~~~

Khởi động server với hai mount riêng:

~~~bash
docker run -d \
  --name influxdb3-core \
  --restart unless-stopped \
  --publish 127.0.0.1:8181:8181 \
  --volume "$HOME/.influxdb3/core/data:/var/lib/influxdb3/data" \
  --volume "$HOME/.influxdb3/core/plugins:/var/lib/influxdb3/plugins" \
  influxdb:3.12.3-core \
  influxdb3 serve \
  --node-id=node0 \
  --object-store=file \
  --data-dir=/var/lib/influxdb3/data \
  --plugin-dir=/var/lib/influxdb3/plugins
~~~

Ví dụ pin image 3.12.3-core để tránh một lần pull image mới làm thay đổi version ngoài kế hoạch. Chọn patch version đã được kiểm thử trong môi trường của tổ chức. Nếu dùng remote object store thay cho file, thay các object-store options theo provider và không mount local data volume như nơi chứa Parquet files.

Không chạy hai container cùng lúc với cùng data directory. Compose và Docker CLI là hai cách khởi động thay thế nhau, không phải hai process có thể chia sẻ cùng một volume.

### 3.4. Docker Compose

Ví dụ Compose cho InfluxDB 3 Core:

~~~yaml
services:
  influxdb3-core:
    image: influxdb:3.12.3-core
    container_name: influxdb3-core
    restart: unless-stopped
    ports:
      - "127.0.0.1:8181:8181"
    command:
      - influxdb3
      - serve
      - --node-id=node0
      - --object-store=file
      - --data-dir=/var/lib/influxdb3/data
      - --plugin-dir=/var/lib/influxdb3/plugins
    volumes:
      - ./data:/var/lib/influxdb3/data
      - ./plugins:/var/lib/influxdb3/plugins
    stop_grace_period: 5m
~~~

Trước docker compose up, tạo ./data và ./plugins, sau đó cấp ownership 1500:1500 như bước chuẩn bị Docker ở phần trước. stop_grace_period cần lớn hơn thời gian shutdown thực đo được; giá trị 5 phút chỉ là ví dụ khởi đầu, không thay cho việc quan sát WAL và thời gian flush.

### 3.5. Kubernetes PersistentVolumeClaim

Với Kubernetes, dùng StatefulSet và PersistentVolumeClaim để mỗi instance có storage riêng, ổn định qua pod recreation. emptyDir chỉ tồn tại theo vòng đời pod và không phù hợp cho dữ liệu cần bền vững.

Các nguyên tắc:

- Mỗi InfluxDB 1.x/2.x instance có PVC cho toàn bộ data root hoặc cho tất cả data/WAL/metadata paths đã cấu hình.
- InfluxDB 3 dùng PVC cho data-dir khi chọn file object store; remote object store dùng bucket/container làm nơi persist dữ liệu.
- Dùng volumeClaimTemplates của StatefulSet để mỗi ordinal có PVC riêng.
- Đặt runAsUser, runAsGroup hoặc fsGroup phù hợp với UID/GID thực tế của image và CSI driver.
- Nếu cần initContainer để đổi ownership, chỉ thực hiện trên PVC của pod tương ứng; xác nhận storage class hỗ trợ chown/POSIX permissions.
- Không giả định fsGroup luôn sửa ownership đệ quy trên mọi CSI driver. Kiểm tra hành vi thực tế của volume plugin.

Ví dụ khung StatefulSet cho một node InfluxDB 3 file object store:

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: influxdb3-core
spec:
  serviceName: influxdb3-core
  replicas: 1
  selector:
    matchLabels:
      app: influxdb3-core
  template:
    metadata:
      labels:
        app: influxdb3-core
    spec:
      terminationGracePeriodSeconds: 300
      containers:
        - name: influxdb3
          image: influxdb:3.12.3-core
          args:
            - influxdb3
            - serve
            - --node-id=node0
            - --object-store=file
            - --data-dir=/var/lib/influxdb3/data
          volumeMounts:
            - name: data
              mountPath: /var/lib/influxdb3/data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 100Gi
~~~

Đây là khung minh họa một replica, chưa bao gồm Service, Secret, token, TLS, resource requests/limits và storage class của môi trường thực tế. node0 phải ổn định khi pod restart; trong StatefulSet nhiều replica, tạo node ID duy nhất từ ordinal/pod name thay vì dùng cùng một node ID cho mọi pod.

## 4. Quyền tệp trên Linux, container và Windows

### 4.1. Quyền truy cập cần có

Process InfluxDB cần:

- Quyền x trên mọi thư mục cha để traverse tới data path.
- Quyền đọc file hiện hữu khi mở lại TSM, WAL, metadata hoặc catalog.
- Quyền ghi và tạo file trong data/WAL/metadata directories.
- Quyền rename/unlink khi engine snapshot, compact hoặc xoay file.
- Quyền ghi vào plugin directory nếu processing engine cần cài/cập nhật plugin.

Chỉ cấp quyền cho service account hoặc group cần thiết. Không dùng chmod 777 để xử lý lỗi permission; cách đó mở dữ liệu cho mọi user và che khuất nguyên nhân thật.

### 4.2. InfluxDB 1.x package

Package Linux tạo user/group influxdb. Các directory mode được tài liệu file-system layout nêu làm baseline:

| Thư mục | Mode tham khảo | Mục đích |
| --- | --- | --- |
| /var/lib/influxdb/ | 755 | Thư mục gốc |
| data/ | 755 | TSM files |
| meta/ | 755 | Metastore |
| wal/ | 700 | WAL, chỉ service account cần truy cập |

Ownership phải thuộc user/group chạy influxd, thường là influxdb:influxdb khi cài package. Ví dụ tạo các thư mục tùy chỉnh:

~~~bash
sudo install -d -o influxdb -g influxdb -m 0755 /srv/influxdb/data
sudo install -d -o influxdb -g influxdb -m 0755 /srv/influxdb/meta
sudo install -d -o influxdb -g influxdb -m 0700 /srv/influxdb/wal

sudo -u influxdb test -r /srv/influxdb/data
sudo -u influxdb test -w /srv/influxdb/data
sudo -u influxdb test -w /srv/influxdb/meta
sudo -u influxdb test -w /srv/influxdb/wal
~~~

Các mode này là baseline theo layout v1, không thay thế chính sách bảo mật nội bộ. Nếu dùng filesystem path khác, cấp quyền cho đúng account thực sự chạy service.

### 4.3. InfluxDB 2.x

InfluxDB 2.x khuyến nghị data directory không world-readable. Hướng dẫn cài đặt đề xuất umask 0027 để các file mới không cấp quyền đọc cho mọi user; ví dụ thư mục home data có mode 0750.

Ví dụ:

~~~bash
chmod 0750 "$HOME/.influxdbv2"
~~~

Khi chạy bằng systemd, đặt umask trong service override nếu phù hợp:

~~~ini
[Service]
UMask=0027
~~~

Không đổi ownership sang một user tùy ý nếu systemd service đang chạy bằng account khác. Kiểm tra unit và process trước khi sửa:

~~~bash
systemctl show influxdb -p User -p Group -p UMask
ps -o pid,user,group,args -C influxd
~~~

### 4.4. InfluxDB 3 Docker image

Core và Enterprise Docker images chạy bằng user non-root có UID/GID 1500:1500. Cấp quyền cho data và plugin directories trước khi start container. Không cần chạy database bằng root chỉ để tránh lỗi permission.

Nếu volume được copy từ host hoặc image cũ, kiểm tra owner của toàn bộ data root. Chỉ chạy chown -R khi container đã dừng và trên đúng volume; với dữ liệu lớn, thao tác này có thể kéo dài và tạo I/O đáng kể. Không chạy đệ quy trên volume đang được server ghi.

### 4.5. InfluxDB 3 package và systemd sandbox

DEB/RPM install của InfluxDB 3 Core/Enterprise cung cấp systemd unit có security sandboxing. Cấu hình Linux mặc định đặt data directory dưới /var/lib/influxdb3/ và plugin directory dưới /var/lib/influxdb3/plugins.

Trước khi thay path:

~~~bash
systemctl cat influxdb3-core
systemctl show influxdb3-core
~~~

Kiểm tra user/group, environment, ReadWritePaths, filesystem restrictions và các đường dẫn đã được phép ghi. Nếu chuyển data-dir hoặc plugin-dir ra ngoài path được sandbox cho phép, service có thể bị từ chối ghi dù UNIX ownership đúng. Điều chỉnh unit override theo hướng dẫn hardening của phiên bản đang cài; không tắt toàn bộ sandbox để né một lỗi path.

### 4.6. Windows ACL

Trên Windows, cấp quyền Modify cho account chạy Windows service trên data directory, WAL và metadata directory. Đường dẫn USERPROFILE của tiến trình service có thể khác user đăng nhập tương tác; với service production, nên dùng đường dẫn dữ liệu tuyệt đối và kiểm tra account trong tab Log On của service.

Ví dụ cấp Modify cho service account đã xác định:

~~~powershell
icacls "D:\InfluxDB\data" /grant "HOST\svc-influxdb:(OI)(CI)M"
icacls "D:\InfluxDB\wal" /grant "HOST\svc-influxdb:(OI)(CI)M"
icacls "D:\InfluxDB\meta" /grant "HOST\svc-influxdb:(OI)(CI)M"
~~~

Thay HOST\svc-influxdb bằng account thực tế. (OI)(CI) áp dụng quyền kế thừa cho file và thư mục con; chỉ dùng trên đúng data root đã chọn.

## 5. Kiểm tra mount và quyền trước khi start

### 5.1. Xác nhận đường dẫn

Trên Linux:

~~~bash
findmnt /srv/influxdb
df -h /srv/influxdb
df -i /srv/influxdb
namei -l /srv/influxdb/data
stat -c '%U:%G %a %n' /srv/influxdb /srv/influxdb/data
~~~

Với Docker:

~~~bash
docker inspect influxdb3-core --format '{{json .Mounts}}'
docker inspect influxdb3-core --format '{{.Config.User}}'
~~~

Với Kubernetes:

~~~bash
kubectl get pod -o wide
kubectl describe pod influxdb3-core-0
kubectl get pvc
kubectl describe pvc data-influxdb3-core-0
~~~

Xác nhận host path/PVC đang mount đúng vị trí, không phải một thư mục rỗng ngoài ý muốn. Một bind mount vào path đã chứa data trong image sẽ che nội dung cũ tại path trong container; hãy xác minh nguồn mount trước khi start.

### 5.2. Kiểm tra quyền dưới đúng identity

Ví dụ package v1:

~~~bash
sudo -u influxdb test -r /var/lib/influxdb/data
sudo -u influxdb test -w /var/lib/influxdb/data
sudo -u influxdb test -w /var/lib/influxdb/wal
~~~

Ví dụ container:

~~~bash
docker run --rm --user 1500:1500 \
  --volume "$HOME/.influxdb3/core/data:/data" \
  --entrypoint sh influxdb:3.12.3-core \
  -c 'test -r /data && test -w /data'
~~~

Nếu command trả exit code khác 0, xử lý ownership, mode, ACL, read-only mount hoặc storage policy trước khi chạy server. Không kiểm tra bằng root rồi kết luận service user cũng có quyền ghi.

### 5.3. Kiểm tra không có hai process dùng cùng data path

Chỉ một process được ghi một local data directory/TSM engine directory tại một thời điểm. Trước khi start container mới hoặc đổi service:

~~~bash
pgrep -a influxd
docker ps --filter name=influx
~~~

Nếu process cũ còn chạy, xác định nó thuộc service/container nào và dừng graceful. Không chạy một bản mới trên cùng volume để thử nhanh.

## 6. Khởi động lại an toàn theo phiên bản

### 6.1. InfluxDB 1.x và 2.x

Với single-node TSM, dùng service manager hoặc gửi tín hiệu shutdown chuẩn để process hoàn tất dừng. Không xóa WAL, data hoặc metadata files khi service còn chạy.

Ví dụ package Linux:

~~~bash
# InfluxDB 1.x and InfluxDB 2.x package service
sudo systemctl stop influxdb
sudo systemctl status influxdb
~~~

Chờ service dừng hẳn và log xác nhận shutdown sạch trước khi đổi binary, di chuyển volume hoặc chỉnh path. Sau thay đổi, start lại và kiểm tra log, health, bucket/database và query. Hướng dẫn upgrade chính thức của InfluxDB 2.x cũng yêu cầu initiate shutdown và wait for a clean shutdown trước khi nâng binary.

### 6.2. InfluxDB 3 Core

SIGTERM, SIGINT hoặc Ctrl-C bắt đầu graceful shutdown. Core:

1. Ngừng nhận writes mới.
2. Flush WAL buffer vào object storage.
3. Chờ snapshot đang chạy hoàn tất.
4. Đánh dấu node stopped trong catalog.

Các write đã được acknowledge được giữ trong WAL; khi restart, WAL replay khôi phục các write chưa nằm trong snapshot. Khi restart, dùng cùng node-id, object store và data directory/bucket tương ứng.

Với package systemd:

~~~bash
sudo systemctl stop influxdb3-core
sudo systemctl status influxdb3-core
sudo journalctl --unit influxdb3-core -n 100 --no-pager

sudo systemctl start influxdb3-core
sudo systemctl status influxdb3-core
sudo journalctl --unit influxdb3-core -n 100 --no-pager
~~~

Core không có lệnh quản lý node như Enterprise. Dùng service manager hoặc tín hiệu graceful; không dùng kill -9 hay docker kill.

Từ InfluxDB 3.10.6, --shutdown-timeout đặt giới hạn chờ drain các active connections khi shutdown; default là 30s. Đây là timeout cho connection drain, khác với thời gian systemd/Kubernetes cho phép process hoàn tất shutdown. Đặt cả hai theo workload và thời gian dừng quan sát được; không nhầm TimeoutStopSec với --shutdown-timeout.

### 6.3. InfluxDB 3 Enterprise: restart và decommission là hai việc khác nhau

Để restart một node tại chỗ, gửi SIGTERM, SIGINT hoặc Ctrl-C. Node ngừng nhận writes, flush WAL buffer lên object storage, chờ snapshot đang chạy rồi chuyển sang stopped. Khi restart, giữ nguyên node ID để instance ID hiện hữu được tái sử dụng.

Không gọi influxdb3 remove node trong routine restart, rolling upgrade hoặc reschedule. Removal xóa catalog entry và object-store files của node.

Khi muốn decommission node vĩnh viễn, quy trình khác:

1. Gọi influxdb3 stop node --node-id NODE_ID trên cluster còn hoạt động.
2. Chờ node đạt trạng thái stopped; lệnh mặc định chờ tối đa 5 phút nếu không đổi timeout.
3. Xác minh node state.
4. Chỉ sau đó mới gọi influxdb3 remove node --node-id NODE_ID.

stop node drain WAL tail và ghi final snapshot. Không kill process trước rồi mới gọi stop node; process đã chết không thể drain phần WAL còn lại. Với routine restart, gửi signal graceful và giữ node ID.

### 6.4. Docker stop timeout

docker stop gửi tín hiệu dừng tới process và sau thời gian chờ sẽ force-kill container. Đặt thời gian chờ đủ dài cho WAL flush và snapshot:

~~~bash
docker stop --time 300 influxdb3-core
docker inspect influxdb3-core --format '{{.State.Status}}'
docker start influxdb3-core
docker logs --tail 100 influxdb3-core
~~~

Giá trị 300 giây là ví dụ; đo thời gian shutdown thực tế. Không dùng docker kill cho restart thường lệ vì thao tác này bỏ qua graceful shutdown. Khi dùng Compose, cấu hình stop_grace_period thay vì dựa vào timeout mặc định.

### 6.5. Kubernetes và StatefulSet

Kubernetes gửi SIGTERM, chờ terminationGracePeriodSeconds rồi mới gửi SIGKILL. Default 30 giây có thể không đủ nếu WAL lớn hoặc snapshot đang chạy. Đặt grace period cao hơn thời gian shutdown đo được; ví dụ:

~~~yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 300
~~~

Đối với Enterprise cluster:

- Dùng StatefulSet để pod name ổn định và ánh xạ pod name thành node-id.
- Không dùng Deployment tạo pod name ngẫu nhiên cho node cần identity ổn định.
- Dùng PodDisruptionBudget để giới hạn số node bị voluntary disruption cùng lúc; với chart Enterprise, cấu hình theo từng node mode và kiểm tra behavior khi chỉ có một replica.
- Roll từng node/mode theo thứ tự triển khai đã được kiểm thử; đợi node cũ dừng sạch và node mới running trước khi tiếp tục.
- Không đặt influxdb3 remove node trong preStop hook hoặc routine rollout.

Sau khi pod khởi động, giữ nguyên PVC, node ID và object-store configuration. Nếu PVC mới hoặc node ID mới xuất hiện sau mỗi rollout, kiểm tra StatefulSet, volumeClaimTemplates và cách tạo node ID.

## 7. Quy trình restart có kiểm soát

Dùng quy trình này cho thay đổi cấu hình, cập nhật patch, reboot host hoặc thay container:

1. **Xác định state:** ghi version, edition, engine, service/container name, node ID, cluster ID, data path và object-store config.
2. **Xác nhận persistence:** kiểm tra volume/PVC hoặc remote object store; xác nhận không dùng writable layer/emptyDir cho data production.
3. **Kiểm tra quyền:** kiểm tra UID/GID, owner, mode, ACL và mount read-write bằng đúng service identity.
4. **Kiểm tra tài nguyên:** bảo đảm còn disk space/inode và không có filesystem error.
5. **Giảm tải:** nếu có thể, chuyển ingest/query traffic hoặc thông báo maintenance để client retry/backoff có kiểm soát.
6. **Dừng graceful:** dùng systemd stop, docker stop với timeout phù hợp hoặc Kubernetes termination grace period đủ dài.
7. **Đợi process thoát:** kiểm tra service/container/pod state và log; không tiếp tục nếu vẫn đang flush hoặc restart loop.
8. **Thay đổi:** sửa cấu hình hoặc image tag trong khi process đã dừng. Không thay node ID, cluster ID hay mount path ngoài kế hoạch migration.
9. **Khởi động:** start process với cùng storage identity và version đã phê duyệt.
10. **Xác minh:** kiểm tra log, readiness/health, WAL replay, database/table, query dữ liệu cũ và write mới.
11. **Khôi phục traffic:** chỉ gửi traffic trở lại sau khi node sẵn sàng và dữ liệu mong đợi truy vấn được.
12. **Ghi nhận:** lưu version, thời gian dừng, thời gian replay, log lỗi và kết quả kiểm tra.

Với Enterprise multi-node, thực hiện từng node một và giữ đủ quorum/capacity theo kiến trúc cluster. Không restart đồng thời mọi ingest/query/compactor nodes nếu chưa có kế hoạch outage được xác nhận.

## 8. Troubleshooting volume và permission

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Data biến mất sau recreate container | Không mount volume; mount nhầm path; dùng writable layer | docker inspect mounts, cấu hình data-dir, kiểm tra host directory |
| Service báo permission denied | Owner/group sai, parent thiếu execute, volume read-only | ps, stat, namei -l, findmnt, test write dưới service user |
| InfluxDB 1.x không mở được series file | Files được tạo thủ công dưới root rồi service chạy bằng influxdb | Kiểm tra owner dưới /var/lib/influxdb; sửa owner offline |
| InfluxDB 2.x không thấy bucket/user/task | Chỉ mount engine/, không persist BoltDB/SQLite | Kiểm tra bolt-path, sqlite-path và mount root |
| InfluxDB 3 container exit ngay | Host path không writable cho UID/GID 1500; data-dir sai | Kiểm tra owner, mount target và container logs |
| systemd báo permission dù owner đúng | systemd sandbox không cho ghi path mới | systemctl cat/show, kiểm tra ReadWritePaths |
| Restart tạo node mới trong catalog | Node ID được sinh theo hostname/pod name thay đổi | Pin node-id, dùng StatefulSet stable identity |
| Pod bị SIGKILL khi restart | Grace period ngắn hơn thời gian flush WAL | Tăng terminationGracePeriodSeconds, xem pod events/log |
| WAL replay kéo dài | WAL tail lớn hoặc lần dừng trước không sạch | Đợi recovery hoàn tất, kiểm tra log và storage latency; không xóa WAL |
| Data path trống sau mount | Bind mount che thư mục cũ hoặc sai host source | Kiểm tra mount source/target trước khi start |

Khi sửa ownership trên dữ liệu hiện hữu, dừng service trước. Không xóa WAL hoặc TSM files để làm service khởi động được; việc đó có thể làm mất các write chưa được compact. Nếu storage bị hỏng hoặc WAL replay lỗi, giữ nguyên bản dữ liệu và dùng backup/recovery runbook của đúng engine.

## 9. Bài lab: volume bền vững và graceful restart

Lab dùng Docker và InfluxDB 3 Core file object store. Thực hiện trong môi trường thử nghiệm.

### Bước 1 — Tạo persistent directory

~~~bash
mkdir -p "$HOME/influx-lab/data" "$HOME/influx-lab/plugins"
docker run --rm --user root \
  --volume "$HOME/influx-lab:/var/lib/influxdb3" \
  --entrypoint chown influxdb:3-core \
  1500:1500 /var/lib/influxdb3/data /var/lib/influxdb3/plugins
~~~

### Bước 2 — Khởi động với node ID cố định

~~~bash
docker run -d \
  --name influx-lab \
  --publish 127.0.0.1:8181:8181 \
  --volume "$HOME/influx-lab/data:/var/lib/influxdb3/data" \
  --volume "$HOME/influx-lab/plugins:/var/lib/influxdb3/plugins" \
  influxdb:3.12.3-core \
  influxdb3 serve \
  --node-id=lab-node \
  --object-store=file \
  --data-dir=/var/lib/influxdb3/data \
  --plugin-dir=/var/lib/influxdb3/plugins
~~~

Tạo admin token theo hướng dẫn Core trước khi cho phép truy cập từ mạng khác.

### Bước 3 — Ghi dữ liệu thử

Tạo database và ghi một số points vào table thử nghiệm. Lưu lại query xác nhận dữ liệu và timestamp mới nhất.

### Bước 4 — Kiểm tra volume và quyền

~~~bash
docker inspect influx-lab --format '{{json .Mounts}}'
docker inspect influx-lab --format '{{.Config.User}}'
ls -ld "$HOME/influx-lab" "$HOME/influx-lab/data"
~~~

Xác nhận data path của server trùng với mount target và process user có quyền ghi.

### Bước 5 — Restart graceful

~~~bash
docker stop --time 300 influx-lab
docker start influx-lab
docker logs --tail 100 influx-lab
~~~

Giữ nguyên lab-node, mount và object-store config.

### Bước 6 — Xác minh dữ liệu

Chạy lại query ở bước 3, kiểm tra dữ liệu cũ và ghi thêm một point mới. Xác nhận node trở lại trạng thái hoạt động và không có permission/recovery error.

### Bước 7 — Thử nghiệm mất volume có kiểm soát

Không xóa volume chứa dữ liệu thật. Tạo một container lab thứ hai không mount volume, ghi dữ liệu thử rồi xóa/recreate container để quan sát dữ liệu trong writable layer không được bảo toàn. So sánh với container đầu tiên có bind mount.

### Bước 8 — Báo cáo

Ghi lại image version, node ID, volume source/target, UID/GID, quyền directory, shutdown duration, restart duration và kết quả query trước/sau restart.

## 10. Checklist production

- [ ] Đã xác định đúng InfluxDB 1.x, 2.x, 3 Core hay 3 Enterprise.
- [ ] Đã ghi lại mọi data, WAL, metadata, BoltDB, SQLite, plugin và config path cần persist.
- [ ] Docker/Kubernetes không lưu dữ liệu production trong writable layer hoặc emptyDir.
- [ ] Volume/PVC mount đúng path mà cấu hình server đang sử dụng.
- [ ] InfluxDB 1.x persist cả data, wal và meta.
- [ ] InfluxDB 2.x persist engine, influxd.bolt và influxd.sqlite.
- [ ] InfluxDB 3 file object store dùng persistent data-dir; remote object store dùng bucket/container đúng cấu hình.
- [ ] Mỗi process có data directory riêng; không share một local engine directory cho nhiều process.
- [ ] Service account/container UID/GID có quyền đọc/ghi; không dùng chmod 777.
- [ ] Đã kiểm tra parent directory traversal, ACL, SELinux/AppArmor và systemd sandbox.
- [ ] Với v1 Docker image đã kiểm tra UID/GID 1500:1500; với v3 image đã cấp ownership 1500:1500.
- [ ] Với v2 đã hạn chế quyền data directory và dùng umask phù hợp.
- [ ] Node ID và cluster ID ổn định qua restart.
- [ ] Docker stop timeout, systemd TimeoutStopSec và Kubernetes grace period đủ cho shutdown thực tế.
- [ ] Routine restart dùng graceful signal/service manager; không dùng kill -9 hoặc docker kill.
- [ ] Enterprise decommission dùng stop node, xác minh stopped, rồi mới remove node.
- [ ] Enterprise Kubernetes dùng StatefulSet và disruption policy phù hợp.
- [ ] Sau restart đã kiểm tra log, WAL replay, health, query dữ liệu cũ và write mới.
- [ ] Có backup độc lập và đã diễn tập restore; volume không được xem là backup.

## 11. Tài liệu chính thức để kiểm chứng

1. [InfluxDB 1 OSS — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/): data.dir, wal-dir, meta.dir và TSM settings.
2. [InfluxDB 1 OSS — File system layout](https://docs.influxdata.com/influxdb/v1/concepts/file-system-layout/): data/WAL/metastore paths và directory permissions.
3. [InfluxDB 1 OSS — Docker installation](https://docs.influxdata.com/influxdb/v1/introduction/install/docker/): persistent volume và UID/GID 1500.
4. [InfluxDB 1 OSS — Troubleshoot systemd errors](https://docs.influxdata.com/influxdb/v1/troubleshooting/systemd/): service user và lỗi file ownership.
5. [InfluxDB OSS 2.x — File system layout](https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/): engine, WAL, BoltDB, SQLite và Docker/package paths.
6. [InfluxDB OSS 2.x — Install InfluxDB](https://docs.influxdata.com/influxdb/v2/install/): systemd service, umask và quyền data directory.
7. [InfluxDB 3 Core — Set up InfluxDB](https://docs.influxdata.com/influxdb3/core/get-started/setup/): Docker volumes, UID/GID 1500, file/object store và node ID.
8. [InfluxDB 3 Core — Install](https://docs.influxdata.com/influxdb3/core/install/): Linux config, systemd service và sandbox.
9. [InfluxDB 3 Core — Manage node lifecycle](https://docs.influxdata.com/influxdb3/core/admin/node-lifecycle/): graceful shutdown, WAL flush, node ID và orchestrator timeouts.
10. [InfluxDB 3 Enterprise — Manage node lifecycle](https://docs.influxdata.com/influxdb3/enterprise/admin/node-lifecycle/): restart so với removal, final snapshot, StatefulSet và systemd timeout.
11. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/): shutdown-timeout theo version.

**Ghi nhớ:** InfluxDB 1.x cần persist data/WAL/metastore; 2.x cần persist engine, BoltDB và SQLite; 3.x cần giữ file object-store data directory hoặc remote object store, cùng node identity và plugin/config cần thiết. Quyền phải khớp user thực tế của process. Restart bằng graceful signal, cấp đủ thời gian flush WAL và giữ nguyên node ID; chỉ decommission Enterprise node khi đã thực hiện stop/remove theo đúng thứ tự.
