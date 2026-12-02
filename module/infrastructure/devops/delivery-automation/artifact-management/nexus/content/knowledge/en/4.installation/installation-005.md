# Gắn vùng lưu trữ bền vững và thiết lập quyền thư mục

> **Chương:** Cài đặt  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý và phân phối artifact trong chuỗi build/phát hành, bao gồm Maven, npm, Docker, hosted/proxy/group repository, CI/CD, quyền truy cập, lưu giữ, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao Nexus Repository cần vùng lưu trữ **bền vững** và xác định đúng thư mục dữ liệu cần giữ qua lần khởi động lại hoặc thay thế container.
2. Gắn Docker **named volume**, **bind mount** hoặc Kubernetes **PersistentVolumeClaim (PVC)** vào vị trí dữ liệu phù hợp.
3. Xác định tài khoản hệ điều hành chạy Nexus, kiểm tra **UID/GID**, quyền đọc–ghi–truy cập thư mục và xử lý lỗi **Permission denied** theo nguyên tắc quyền tối thiểu.
4. Kiểm chứng dữ liệu vẫn tồn tại sau khi khởi động lại/tạo lại dịch vụ, phân biệt thao tác gắn volume với một phương án **backup/restore**.
5. Nhận biết các vấn đề về hệ thống tệp, SELinux, dung lượng, nhiều tiến trình cùng ghi dữ liệu và tác động đến artifact đã publish.

## 1. Vì sao cần vùng lưu trữ bền vững?

Nexus Repository là nơi trung gian giữa **pipeline tạo ra artifact** và **công cụ tiêu thụ artifact**. Chẳng hạn CI publish JAR lên Maven hosted repository, push package lên npm hosted repository, hoặc đẩy Docker image vào Docker hosted registry. Các pipeline khác sẽ tải lại artifact đó để build hoặc triển khai.

Nexus cần giữ lại nhiều loại trạng thái:

- **Nội dung artifact**: JAR, POM, tarball npm, lớp/manifest của image Docker và các asset khác.
- **Metadata và thông tin quản trị**: danh sách repository, cấu hình, tài khoản/vai trò, các bản ghi thành phần và tài sản, tùy kiến trúc phiên bản Nexus.
- **Dữ liệu blob store**: phần nhị phân phục vụ lưu trữ artifact.
- **Thông tin phục vụ vận hành**: log, cấu hình runtime và các tệp trạng thái được sản phẩm đặt trong data directory.

Nếu chạy Nexus trong container mà chỉ dùng filesystem ghi được bên trong container, xóa hoặc tạo lại container có thể làm mất dữ liệu đó. Docker image **là phần mềm**, còn vùng dữ liệu bền vững là nơi giữ **trạng thái của hệ thống**. Một named volume/PVC có vòng đời độc lập với container hoặc Pod sẽ giải quyết phần lưu trữ khi dịch vụ bị thay thế.

### Bền vững không có nghĩa là đã sao lưu

| Biện pháp | Bảo vệ trước tình huống nào? | Giới hạn |
| --- | --- | --- |
| Docker named volume / bind mount | Container bị tạo lại trong khi volume và dữ liệu vẫn tồn tại | Không tự bảo vệ trước xóa nhầm dữ liệu, lỗi đĩa hoặc hỏng metadata |
| Kubernetes PVC và PersistentVolume | Pod bị thay thế nhưng claim và storage vẫn được giữ | Phụ thuộc reclaim policy, nhà cung cấp storage và các thao tác quản trị |
| Snapshot/backup nhất quán và thử phục hồi | Khôi phục khi dữ liệu bị mất/hỏng theo phạm vi sao lưu | Phải bao gồm cả metadata/database và blob; cần kiểm thử restore |
| Nhân bản/HA được sản phẩm hỗ trợ | Giảm gián đoạn khi một thành phần ngừng hoạt động | Không thay backup; cần kiến trúc/giấy phép/cấu hình phù hợp |

**Mục tiêu của bài:** giữ đúng dữ liệu Nexus qua vòng đời triển khai, đồng thời bảo đảm tiến trình Nexus có quyền truy cập dữ liệu một cách an toàn.

## 2. Xác định đúng data directory trước khi gắn volume

Đường dẫn cần gắn phụ thuộc cách cài đặt. Đừng dựa vào tên thư mục bạn tự đặt mà bỏ qua đường dẫn mà ứng dụng thật sự sử dụng.

| Cách triển khai | Vị trí quan trọng | Điểm cần xác minh |
| --- | --- | --- |
| **Container image chính thức** `sonatype/nexus3` | **`/nexus-data`** bên trong container | Mount volume vào chính `/nexus-data`, kiểm tra quyền của user chạy tiến trình |
| **Nexus cài trực tiếp trên Linux/VM** | **Nexus data/work directory** cấu hình cho phiên bản đã cài | Tìm đường dẫn hoạt động trong cấu hình chạy, ví dụ tham số JVM `-Dkaraf.data`; không nhầm với thư mục chứa executable |
| **Kubernetes sử dụng container image** | **`/nexus-data`** trong container | Gắn PVC tại `/nexus-data` và bảo đảm Pod có quyền trên volume |
| **Cấu hình blob store/file storage riêng** | Có thể có đường dẫn khác `/nexus-data` | Xác định tất cả nơi đang chứa blob; mount/sao lưu từng vùng cần thiết |

Trong nhiều cấu hình Nexus Repository 3 chạy Docker, `/nexus-data` chứa phần lớn dữ liệu ứng dụng, gồm các blob store dạng file mặc định. Tuy nhiên, nếu hệ thống dùng **cơ sở dữ liệu bên ngoài** (ví dụ PostgreSQL theo phiên bản/kiến trúc được hỗ trợ) hoặc **blob store bên ngoài** (ví dụ object storage theo tính năng được hỗ trợ), các thành phần đó có vòng đời và phương án sao lưu riêng. **Gắn `/nexus-data` không tự biến dữ liệu nằm ngoài nó thành dữ liệu bền vững.**

Một lỗi thường gặp là mount vào `/opt/sonatype/nexus` hoặc thư mục chứa chương trình. Việc này không giải quyết yêu cầu giữ dữ liệu nếu data directory thực tế là `/nexus-data`; nó còn có thể che khuất tệp chương trình trong image.

~~~mermaid
flowchart TD
    A["Docker image: chương trình Nexus"] --> C["Container đang chạy"]
    B["Persistent volume / host disk"] -->|mount vào /nexus-data| C
    C --> D["Nexus: cấu hình, metadata và blob store mặc định"]
    D --> E["CI publish JAR / npm package / Docker image"]
    F["Container mới sau khi nâng cấp"] -->|dùng lại cùng volume| B
~~~

Sơ đồ cho thấy **dữ liệu** được tái sử dụng qua các lần thay container. Khi nâng cấp phiên bản Nexus, cần đọc hướng dẫn tương thích và quy trình nâng cấp của phiên bản đích trước khi cho ứng dụng mới mở dữ liệu cũ.

## 3. Quyền thư mục: phải xác định user thực sự chạy Nexus

Trên Linux, quyền truy cập filesystem được kiểm soát bằng **owner UID**, **group GID** và mode của tệp/thư mục. Tên user hiển thị trong container có thể khác tên trên host, nhưng kernel kiểm tra quyền theo **UID/GID số** (có thêm ảnh hưởng từ user namespace, ACL và chính sách bảo mật của hệ điều hành).

Một tiến trình muốn tạo tệp bên trong `/nexus-data` cần:

- Có quyền **truy cập/traverse** (`x`) trên mỗi thư mục cha liên quan.
- Có quyền **ghi và traverse** (`wx`) trên thư mục đích.
- Có quyền đọc/ghi các tệp dữ liệu cần sử dụng theo cơ chế owner, group, other hoặc ACL.
- Không bị chặn bởi filesystem chỉ-đọc, SELinux/AppArmor, hạn ngạch hay cơ chế của storage backend.

Ví dụ mode phổ biến:

| Mode | Ý nghĩa | Khi nào phù hợp |
| --- | --- | --- |
| `750` trên thư mục | Owner có `rwx`, group có `r-x`, other không có quyền | Thư mục dữ liệu chủ yếu do đúng service user ghi |
| `770` trên thư mục | Owner và group cùng có `rwx` | Chỉ khi quy trình thực sự cần một nhóm tin cậy cùng ghi |
| `640` trên tệp | Owner có `rw`, group có `r`, other không có quyền | Một số tệp dữ liệu/cấu hình cần giới hạn truy cập |
| `777` trên thư mục | Mọi user có thể đọc, ghi và truy cập | **Không nên dùng** làm cách chữa lỗi permission |

**Không chạy Nexus dưới quyền root chỉ để vượt qua lỗi mount.** Trước tiên xác định UID/GID mà image/tiến trình sử dụng. Một số bản image `sonatype/nexus3` dùng user không đặc quyền với UID **200**, nhưng **phải kiểm tra tag image bạn thực sự triển khai**; không coi số 200 là cam kết áp dụng cho mọi phiên bản, nền tảng và cách chạy.

Có thể kiểm tra UID/GID trước khi cài đặt container (ví dụ sau khi pull image đã được phê duyệt):

~~~bash
# Thay <tag-da-kiem-tra> bằng tag image được nhóm phê duyệt.
NEXUS_IMAGE='sonatype/nexus3:<tag-da-kiem-tra>'
docker pull "$NEXUS_IMAGE"

# Hiển thị UID/GID mặc định bên trong image.
docker run --rm --entrypoint id "$NEXUS_IMAGE"
~~~

Nếu container đã chạy, kiểm tra bằng:

~~~bash
docker exec nexus id
docker exec nexus sh -c 'ls -ldn /nexus-data && test -w /nexus-data'
~~~

`ls -ldn` hiển thị owner/group dạng số. Trường hợp `id` hiển thị UID 200 nhưng thư mục host do root sở hữu với mode `750`, tiến trình UID 200 có thể không tạo được file. Cần kiểm tra thực tế trước khi thay đổi.

**Lưu ý:** Trong môi trường Docker rootless, Docker user namespace hoặc Kubernetes dùng UID tùy chỉnh, UID bên trong container có thể được ánh xạ sang UID khác trên host. Lúc đó không thể tùy tiện `chown 200:200` trên host rồi giả định đã đúng; phải dựa trên cơ chế ánh xạ và storage đang dùng.

## 4. Cách 1: Docker named volume — khởi đầu đơn giản

**Named volume** do Docker quản lý, phù hợp khi không cần chọn trực tiếp thư mục host cụ thể. Với Linux host và Docker Desktop, cách này thường tránh được nhiều khác biệt về ánh xạ quyền của bind mount từ Windows/macOS.

### 4.1. Tạo volume và chạy Nexus

~~~bash
NEXUS_IMAGE='sonatype/nexus3:<tag-da-kiem-tra>'
docker volume create nexus-data

docker run -d \
  --name nexus \
  --restart unless-stopped \
  -p 8081:8081 \
  --mount type=volume,source=nexus-data,target=/nexus-data \
  "$NEXUS_IMAGE"
~~~

Thay giá trị `<tag-da-kiem-tra>` bằng một **tag có thật và đã được kiểm thử** trước khi chạy. Không dùng một tag chưa kiểm chứng để nâng cấp môi trường đang chứa dữ liệu quan trọng.

Các thành phần:

- `source=nexus-data`: tên volume lưu dữ liệu.
- `target=/nexus-data`: data directory bên trong container.
- `-p 8081:8081`: publish cổng giao diện quản trị mặc định trong ví dụ.
- `--restart unless-stopped`: cho phép Docker khởi động lại container theo chính sách tương ứng; không tự tạo phương án backup.

Sau lần chạy đầu, Nexus có thể cần thời gian khởi tạo và tạo dữ liệu ban đầu. Hãy đọc log nếu dịch vụ chưa sẵn sàng, thay vì giả định việc map cổng thành công nghĩa là ứng dụng đã sẵn sàng.

### 4.2. Kiểm tra volume và quyền ghi

~~~bash
docker inspect nexus --format '{{json .Mounts}}'
docker logs --tail 100 nexus
docker exec nexus sh -c 'id && ls -ldn /nexus-data'
docker exec nexus sh -c 'touch /nexus-data/.write-check && rm /nexus-data/.write-check'
~~~

Kết quả mong đợi: thông tin mount chỉ ra volume `nexus-data` đến `/nexus-data`, không có lỗi `Permission denied` trong phép thử tạo/xóa tệp. Nếu container không chạy được, lệnh `docker exec` cũng sẽ thất bại; trước tiên đọc `docker logs` và kiểm tra trạng thái `docker ps -a`.

### 4.3. Kiểm tra dữ liệu còn sau khi tạo lại container

Với một môi trường thực hành, đã kiểm tra dịch vụ hoạt động:

~~~bash
docker exec nexus sh -c 'printf "persistent-volume-ok\n" > /nexus-data/.persist-check'
docker stop nexus
docker rm nexus

docker run -d \
  --name nexus \
  --restart unless-stopped \
  -p 8081:8081 \
  --mount type=volume,source=nexus-data,target=/nexus-data \
  "$NEXUS_IMAGE"

docker exec nexus sh -c 'cat /nexus-data/.persist-check'
docker exec nexus sh -c 'rm /nexus-data/.persist-check'
~~~

Nếu đọc được dòng `persistent-volume-ok`, volume đã tồn tại qua việc xóa và tạo lại container. **Đây là phép thử lưu trữ**, không thay thế kiểm thử rằng repository, metadata và artifact hoạt động đúng. Trong môi trường thật, nên tạo một package/artifact thử nghiệm, publish rồi tải lại qua endpoint Nexus để kiểm tra luồng ứng dụng.

**Đừng dùng `docker volume rm nexus-data` hoặc `docker compose down -v` trên dữ liệu cần giữ.** Những lệnh đó có thể xóa volume. Việc xóa container với `docker rm` trong ví dụ là có chủ đích, diễn ra sau khi dừng container và giữ nguyên named volume.

## 5. Cách 2: Docker bind mount — chọn thư mục lưu trữ trên Linux host

**Bind mount** hữu ích khi đội vận hành muốn quyết định rõ nơi dữ liệu nằm trên host, ví dụ `/srv/nexus/data`, để cấp đĩa, quản lý mount point và tích hợp công cụ backup của tổ chức.

### 5.1. Chuẩn bị đĩa và thư mục

Trên Linux host, trước tiên kiểm tra ổ đĩa/mount point:

~~~bash
df -h /srv
df -i /srv
mount | grep /srv
~~~

Lệnh kiểm tra mount không ra kết quả không nhất thiết là lỗi: `/srv` có thể nằm trên filesystem gốc. Quan trọng là xác định đúng phân vùng, đủ **dung lượng** và **inode**, đồng thời filesystem hỗ trợ cơ chế ghi, khóa và độ bền dữ liệu cần thiết. Storage từ xa (ví dụ NFS) cần được kiểm tra với tài liệu hỗ trợ của phiên bản Nexus, cách xử lý file locking, quyền và độ trễ I/O; không mặc định mọi cấu hình mạng đều an toàn.

Giả sử lệnh `id` ở phần 3 cho kết quả user chạy Nexus có **UID=200** và **GID=200**, có thể tạo thư mục **mới, còn trống** như sau:

~~~bash
sudo install -d -o 200 -g 200 -m 0750 /srv/nexus/data
ls -ldn /srv/nexus/data
~~~

**200:200 chỉ là ví dụ theo kết quả đã xác minh.** Phải thay bằng UID/GID thực tế nếu khác. Lệnh `install -d` phù hợp khi khởi tạo thư mục chưa có dữ liệu. Với volume đã tồn tại, cần kiểm tra hiện trạng và sao lưu trước khi quyết định đổi owner hoặc mode; tránh chạy `chown -R` trên một cây dữ liệu lớn mà chưa đánh giá tác động.

### 5.2. Gắn bind mount

~~~bash
NEXUS_IMAGE='sonatype/nexus3:<tag-da-kiem-tra>'

docker run -d \
  --name nexus \
  --restart unless-stopped \
  -p 8081:8081 \
  --mount type=bind,source=/srv/nexus/data,target=/nexus-data \
  "$NEXUS_IMAGE"
~~~

Ví dụ giả định chưa có container khác tên `nexus`. Docker không tạo tự động thư mục host bị thiếu khi dùng cú pháp `--mount type=bind`; hãy tạo và kiểm tra trước. Vì bind mount **che khuất nội dung vốn có** tại vị trí được mount trong container, không nên gắn một thư mục rỗng vào data directory đang có dữ liệu mà chưa có kế hoạch di chuyển đúng cách.

### 5.3. Host dùng SELinux

Trên một số Linux host có SELinux enforcing, UID/GID đúng vẫn có thể bị từ chối ghi do **security label**. Cần đọc thông tin audit để xác định nguyên nhân. Khi phù hợp với chính sách hệ thống và chỉ một container sử dụng vùng dữ liệu này, Docker hỗ trợ tùy chọn label `:Z` qua cú pháp `-v`:

~~~bash
docker run -d \
  --name nexus \
  -p 8081:8081 \
  -v /srv/nexus/data:/nexus-data:Z \
  "$NEXUS_IMAGE"
~~~

Tùy chọn `:Z` có thể **đổi nhãn SELinux** của thư mục host và các tệp bên trong. Chỉ áp dụng trên đúng thư mục dành riêng cho Nexus, sau khi xác nhận tác động; không áp dụng tùy tiện lên một thư mục dùng chung với ứng dụng khác. Trong trường hợp nhiều container được thiết kế để chia sẻ, việc gắn nhãn cần tuân thủ cơ chế/chính sách tương ứng. Không tắt SELinux toàn hệ thống như bước sửa lỗi mặc định.

### 5.4. Docker Compose

Ví dụ Compose dưới đây tách vòng đời container khỏi một named volume bền vững:

~~~yaml
services:
  nexus:
    image: sonatype/nexus3:TAG_DA_KIEM_TRA
    container_name: nexus
    restart: unless-stopped
    ports:
      - "8081:8081"
    volumes:
      - nexus_data:/nexus-data

volumes:
  nexus_data:
~~~

Thay `TAG_DA_KIEM_TRA` bằng tag image đã kiểm chứng rồi dùng:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 nexus
~~~

`docker compose down` thường giữ named volume, còn `docker compose down -v` yêu cầu xóa cả volume do Compose quản lý. Nếu cấu hình Compose có nhiều môi trường/project name, tên volume thực tế có thể được Compose thêm tiền tố; hãy kiểm tra bằng `docker volume ls` hoặc `docker inspect` để xác định volume đúng khi sao lưu/khôi phục.

## 6. Cách 3: Kubernetes PersistentVolumeClaim (PVC)

Trên Kubernetes, filesystem ghi của container thường gắn với vòng đời Pod. **PersistentVolumeClaim** yêu cầu cấp dung lượng từ PersistentVolume do StorageClass hoặc quản trị viên cung cấp. Sau đó Pod mount claim vào **`/nexus-data`**.

Ví dụ khởi đầu dưới đây minh họa **một replica** dùng PVC; thay các giá trị theo cluster của bạn:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: nexus-data
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-block  # Thay bằng StorageClass có thật trong cluster
  resources:
    requests:
      storage: 50Gi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nexus
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: nexus
  template:
    metadata:
      labels:
        app: nexus
    spec:
      securityContext:
        fsGroup: 200  # Ví dụ: xác minh GID phù hợp với image và volume
      containers:
        - name: nexus
          image: sonatype/nexus3:TAG_DA_KIEM_TRA
          ports:
            - containerPort: 8081
          volumeMounts:
            - name: nexus-data
              mountPath: /nexus-data
      volumes:
        - name: nexus-data
          persistentVolumeClaim:
            claimName: nexus-data
~~~

**Cần điều chỉnh trước khi áp dụng:**

- `fast-block`, dung lượng `50Gi`, image tag và `fsGroup: 200` đều là **giá trị ví dụ**; cần thay bằng StorageClass, dung lượng, tag và GID đã xác minh.
- `ReadWriteOnce` thường phù hợp với ổ đĩa gắn cho một nút trong mô hình đơn instance. Nó **không có nghĩa là chỉ một Pod trên cùng node có thể ghi**. Cấu hình một replica với `Recreate` nhằm tránh rollout tạo Pod Nexus thứ hai cùng truy cập data directory. Không nhân bản Nexus lên nhiều replica dùng chung dữ liệu khi chưa có kiến trúc HA được Sonatype hỗ trợ.
- `fsGroup` yêu cầu Kubernetes/storage provider cấu hình quyền nhóm phù hợp, nhưng khả năng áp dụng phụ thuộc CSI driver, filesystem, các tệp đã tồn tại và chính sách của cluster. `fsGroup` không luôn giải quyết được thư mục do UID khác sở hữu, ACL sai hoặc NFS root-squash.
- Nếu cluster áp đặt `runAsUser`/`runAsGroup`, phải đối chiếu với image và quyền dữ liệu. Tùy chính sách bảo mật, có thể cần provisioning thư mục đúng UID/GID hoặc một quy trình chuyển quyền được kiểm soát.
- Mẫu tập trung vào storage; môi trường sản xuất còn cần Service/Ingress, TLS, quản lý secret, resource requests/limits, health probes phù hợp, monitoring, backup và chính sách nâng cấp.

Có thể kiểm tra claim và mount với các lệnh:

~~~bash
kubectl get pvc nexus-data
kubectl describe pvc nexus-data
kubectl get pods -l app=nexus
kubectl exec deploy/nexus -- id
kubectl exec deploy/nexus -- sh -c 'ls -ldn /nexus-data && test -w /nexus-data'
~~~

Nếu PVC ở trạng thái `Pending`, cần kiểm tra StorageClass, quota, topology, chế độ bind và các sự kiện PVC/Pod trước khi sửa quyền trong container.

**Không dùng `emptyDir` cho dữ liệu cần tồn tại qua lần thay Pod.** `emptyDir` được tạo theo vòng đời Pod và có thể mất khi Pod bị xóa khỏi node.

## 7. Trường hợp cài trực tiếp trên máy Linux hoặc VM

Khi Nexus chạy dưới dịch vụ hệ điều hành thay vì container, cách tổ chức thông dụng là tách:

1. **Thư mục cài phần mềm:** nơi chứa executable và thư viện của phiên bản Nexus.
2. **Data/work directory:** nơi Nexus lưu trạng thái dài hạn.
3. **Filesystem/partition:** nơi lưu data directory, được mount khi boot và có dung lượng/hiệu năng phù hợp.

Không có một đường dẫn cài trực tiếp nào đúng cho mọi bản phát hành và cách đóng gói. Cần kiểm tra cấu hình của instance hiện tại (ví dụ tham số `-Dkaraf.data` trong cấu hình JVM khi phù hợp) và định danh tài khoản dịch vụ.

Ví dụ nếu quản trị viên chủ động cấu hình data directory tại `/srv/nexus/data` và dịch vụ chạy dưới user/group `nexus`, có thể chuẩn bị thư mục mới:

~~~bash
sudo install -d -o nexus -g nexus -m 0750 /srv/nexus/data
sudo -u nexus test -w /srv/nexus/data
~~~

Sau đó cấu hình đường dẫn data directory theo **tài liệu của đúng phiên bản Nexus và cách triển khai**, cấu hình dịch vụ phụ thuộc mount point nếu cần, rồi khởi động ứng dụng bằng account chuyên dụng. Tránh lưu data directory trên vùng tạm hoặc filesystem không được mount tự động. Đường dẫn dữ liệu phải tồn tại và được mount **trước khi dịch vụ khởi động**; nếu mount thất bại nhưng ứng dụng tự tạo một thư mục trống trên ổ gốc, người vận hành có thể lầm tưởng mất repository.

Với dịch vụ do systemd quản lý, có thể dùng các phụ thuộc mount phù hợp (chẳng hạn `RequiresMountsFor=/srv/nexus/data` trong unit hoặc drop-in do đội vận hành quản lý). Cách cấu hình cụ thể cần khớp tên dịch vụ và sơ đồ mount thực tế.

## 8. Kiểm tra đầu cuối sau khi gắn dữ liệu

Thử `touch` chỉ xác minh rằng tiến trình **có thể tạo tệp**. Một bài kiểm tra đúng với Nexus cần xác nhận cả vòng đời artifact.

### 8.1. Bài kiểm tra ở mức filesystem

~~~bash
docker exec nexus sh -c 'id; ls -ldn /nexus-data'
docker exec nexus sh -c 'echo ok > /nexus-data/.rw-smoke && cat /nexus-data/.rw-smoke && rm /nexus-data/.rw-smoke'
docker inspect nexus --format '{{json .Mounts}}'
~~~

Kiểm tra không xuất hiện lỗi ghi, mount đúng đích và dữ liệu nằm trong filesystem mong muốn. Ngoài quyền `rwx`, cần quan sát `df -h` và `df -i` để phát hiện thiếu dung lượng/inode.

### 8.2. Bài kiểm tra ở mức Nexus

Trong môi trường thử nghiệm:

1. Khởi động Nexus, kiểm tra trạng thái dịch vụ và đăng nhập với account được cấp.
2. Tạo một **hosted repository thử nghiệm** phù hợp với định dạng đã học (ví dụ Maven hosted) hoặc sử dụng repository lab đã có.
3. Publish một artifact nhỏ với tên và phiên bản phân biệt, ví dụ `com.example.lab:volume-check:1.0.0`.
4. Từ một client khác, tải artifact qua endpoint Nexus và đối chiếu checksum/nội dung.
5. Khởi động lại dịch vụ; với container, thử tạo lại container **trong khi giữ volume**.
6. Xác nhận repository, metadata và artifact vẫn còn, rồi tải lại cùng phiên bản.
7. Dọn artifact thử nghiệm theo quy trình cho phép, không xóa hàng loạt data directory bằng lệnh hệ điều hành.

**Tiêu chí đạt:** tiến trình không lỗi quyền, dữ liệu tồn tại qua vòng đời triển khai đã thử, artifact có thể publish và download trước/sau khi khởi động lại.

### 8.3. Kiểm tra giám sát và vận hành

Nên có cảnh báo ít nhất cho:

- Dung lượng còn lại và số inode còn lại của filesystem chứa Nexus data và blob store.
- Tình trạng mount, lỗi I/O, latency và quyền truy cập storage.
- Tình trạng Nexus service/pod, thông báo lỗi database/blob store, tỷ lệ upload/download thất bại.
- Dung lượng lớn dần do snapshot Maven, cache proxy, package npm và image Docker.
- Kết quả chạy backup, tuổi bản sao lưu mới nhất và kết quả restore diễn tập.

Việc tạo volume thường là bước **đầu tiên** của quản lý vòng đời dữ liệu; cleanup policy và chính sách lưu giữ artifact được áp dụng có kiểm soát mới giúp dung lượng không tăng vô hạn.

## 9. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xác minh và khắc phục |
| --- | --- | --- |
| `Permission denied` khi khởi động | Sai UID/GID, mode/ACL hoặc thiếu quyền traverse ở thư mục cha | Xem `id` trong container, `ls -ldn` các thư mục liên quan; sửa ownership/ACL đúng đối tượng và có kiểm soát |
| UID/GID đúng nhưng vẫn bị chặn | SELinux/AppArmor, rootless user mapping, storage policy | Kiểm tra audit log, nhãn, ánh xạ UID và chính sách của runtime; không mở `777` để che lỗi |
| `Read-only file system` | Mount đang read-only, storage gặp sự cố hoặc Pod đặt mount `readOnly` | Kiểm tra cấu hình mount, trạng thái thiết bị, sự kiện kernel/CSI |
| `No space left on device` | Hết dung lượng hoặc inode | `df -h`, `df -i`, xem blob store, cleanup/retention, khả năng mở rộng volume |
| Tạo lại container rồi không thấy repository | Container mới mount nhầm volume, sai data directory, dùng volume mới hoặc trước đây lưu trên writable layer | So sánh `docker inspect`, tên volume, đường dẫn thực tế; không tự tạo data trống rồi tiếp tục publish |
| PVC `Pending` | StorageClass không tồn tại, thiếu quota, topology/scheduling hoặc chưa provision được PV | `kubectl describe pvc` và sự kiện cluster; điều chỉnh cấp phát storage |
| Pod restart nhiều lần | Thiếu quyền, disk I/O, khóa dữ liệu, lỗi cấu hình hoặc tài nguyên | Đọc `kubectl logs`, `describe pod`, trạng thái filesystem và cấu hình runtime |
| Nexus báo lỗi DB/blob khi chạy hai instance | Hai tiến trình ghi trên cùng data directory ngoài kiến trúc được hỗ trợ | Dừng tiến trình thừa, kiểm tra cơ chế khóa và thực hiện recovery đúng quy trình; thiết kế HA theo tài liệu sản phẩm |
| Bind mount trên Windows/macOS chậm hoặc quyền khó hiểu | Đồng bộ filesystem và ánh xạ quyền của Docker Desktop/VM | Ưu tiên named volume cho dữ liệu Linux container; kiểm tra đặc tính filesystem và backup của môi trường |

**Quy trình điều tra thực dụng:**

1. Thu thập lỗi chính xác từ log Nexus và container/Pod; xác định nó xảy ra khi khởi động, publish hay tải artifact.
2. Xác nhận data directory và mount source/target: hệ thống đang dùng đúng volume cũ hay không?
3. Kiểm tra `id`, owner/group dạng số, mode, ACL và quyền traverse trên đường dẫn liên quan.
4. Kiểm tra trạng thái filesystem, dung lượng/inode, SELinux, storage backend và các tiến trình đang cùng truy cập.
5. Sau khi khắc phục nguyên nhân, kiểm thử `touch` + publish/download + restart. Ghi lại thay đổi quyền hoặc storage để có thể tái hiện.

Không thao tác trực tiếp xóa/sửa các tệp blob, database hoặc metadata để “sửa nhanh” lỗi storage. Một file nội bộ trông như không sử dụng vẫn có thể được Nexus tham chiếu.

## 10. Di chuyển dữ liệu, backup và nâng cấp

Việc di chuyển từ writable layer sang volume mới, chuyển bind mount sang đĩa khác hoặc nâng cấp Nexus đều đụng tới dữ liệu có trạng thái. Quy trình khuyến nghị:

1. **Kiểm kê:** xác định data directory hoạt động, blob store dạng file hoặc bên ngoài, database nhúng hay bên ngoài, phiên bản/edition Nexus, tổng dung lượng và UID/GID.
2. **Lập kế hoạch dừng ghi:** ngừng pipeline publish, chuẩn bị cửa sổ bảo trì; tránh hai Nexus cùng mở một data directory khi không có HA được hỗ trợ.
3. **Tạo bản sao lưu nhất quán:** theo quy trình backup/snapshot được hỗ trợ cho phiên bản đang chạy, bao gồm dữ liệu và metadata/database tương ứng. Với external database hoặc external blob store, phải phối hợp tính nhất quán giữa các thành phần.
4. **Chuẩn bị vùng đích:** filesystem, dung lượng, inode, quyền, nhãn bảo mật, thông số mount và giám sát.
5. **Sao chép/khôi phục dữ liệu:** theo trình tự phù hợp với trạng thái dịch vụ; bảo toàn owner, group, mode và các thuộc tính cần thiết. Không tự ý copy trực tiếp khi dịch vụ còn ghi nếu phương án đó không hỗ trợ snapshot nhất quán.
6. **Gắn đúng đường dẫn và khởi động một instance:** kiểm tra log, repository, quyền và tình trạng dữ liệu.
7. **Kiểm tra publish/download và rollback:** thử khôi phục một artifact đã có; lưu lại phương án quay về bản cũ trước khi thay đổi schema hoặc nâng cấp phiên bản.

Ví dụ: hệ thống có hosted Maven để giữ release, npm hosted cho package nội bộ và Docker hosted để triển khai qua CI/CD. Nếu chỉ sao chép blob store mà bỏ qua database/metadata, bản phục hồi có thể chứa tệp nhị phân nhưng repository không biết phải ánh xạ chúng vào component/version nào. Vì vậy, **backup nhất quán và diễn tập restore** quan trọng hơn việc chỉ xác nhận thư mục mount còn tồn tại.

Một vài rủi ro quản trị đáng tránh:

- Xóa Docker volume/PVC/PV mà chưa xác nhận dữ liệu đã được sao lưu và không còn dùng.
- Thực thi `chown -R` hoặc `chmod -R` bừa bãi trên một cây dữ liệu đang phục vụ production.
- Dùng chung volume để chạy nhiều instance Nexus độc lập.
- Khởi động Nexus trước khi ổ đĩa dữ liệu thật sự được mount.
- Nâng cấp image nhưng không kiểm tra yêu cầu chuyển đổi database, tương thích dữ liệu và phương án rollback.

## 11. Bài thực hành: volume bền vững cho artifact server

**Bối cảnh:** Bạn dựng Nexus phục vụ nhóm CI. Pipeline Maven sẽ publish release JAR, npm sẽ tải package nội bộ, còn Docker registry dùng để giữ image triển khai. Yêu cầu là dữ liệu không mất khi container bị xóa rồi tạo lại.

**Các nhiệm vụ:**

1. Chọn Docker named volume hoặc bind mount; ghi lại lý do chọn và đường dẫn data directory bên trong container.
2. Kiểm tra UID/GID bằng lệnh `id` với đúng image tag. Nếu dùng bind mount, tạo thư mục host và cấp quyền cho account đã xác minh.
3. Chạy Nexus với volume tại `/nexus-data`, kiểm tra log và quyền tạo tệp.
4. Tạo một hosted repository thử nghiệm, publish một artifact và tải nó xuống.
5. Dừng, xóa rồi tạo lại **container** với **cùng volume** và **cùng phiên bản image**; xác nhận artifact và cấu hình repository còn dùng được.
6. Ghi lại một phương án backup/restore bao gồm metadata/database và blob store, cùng dấu hiệu để phát hiện ổ đĩa sắp đầy.

**Câu hỏi tự đánh giá:**

- Vì sao map port `8081` thành công chưa chứng minh Nexus có thể ghi dữ liệu?
- Tại sao thư mục `/srv/nexus/data` thuộc owner `root` và mode `750` có thể khiến user không đặc quyền trong container không khởi động được?
- Nếu `touch /nexus-data/.test` thành công nhưng restart mất repository, cần kiểm tra gì tiếp theo?
- Vì sao một PVC `ReadWriteOnce` không đồng nghĩa an toàn để chạy nhiều Nexus đồng thời?
- Vì sao cần kiểm tra cả metadata/database và blob store khi sao lưu?

## 12. Ghi nhớ

- Với container image Nexus Repository 3 chính thức, **`/nexus-data`** là đường dẫn data directory quan trọng cần mount trên storage bền vững. Với cách cài đặt khác, phải xác nhận data directory thực tế.
- **Named volume** tiện cho môi trường Docker; **bind mount** cho phép chủ động chọn thư mục host; **PVC** giúp giữ dữ liệu qua vòng đời Pod Kubernetes.
- **Quyền filesystem** phụ thuộc UID/GID, quyền thư mục cha, mode/ACL, cơ chế ánh xạ và chính sách như SELinux. Dùng account ít quyền nhất có thể; không giải quyết bằng `chmod 777`.
- **Chỉ chạy một instance trên một data directory** trong cấu hình đơn instance; thiết kế nhiều instance theo kiến trúc HA được hỗ trợ.
- **Mount thành công chưa đủ:** phải xác minh quyền ghi, publish/download, giữ dữ liệu sau restart và khả năng **backup/restore** nhất quán.
