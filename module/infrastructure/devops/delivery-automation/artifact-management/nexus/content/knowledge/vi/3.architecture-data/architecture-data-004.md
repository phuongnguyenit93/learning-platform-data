# Phân biệt thư mục cài đặt và thư mục dữ liệu

> **Chương:** Kiến trúc và dữ liệu
> **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Ngữ cảnh:** Sonatype Nexus Repository là kho quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành. Bài này tập trung vào Nexus Repository 3, đồng thời chỉ ra các khác biệt có thể phát sinh theo phiên bản, cách cài đặt và loại lưu trữ.

Khi vận hành Nexus, một trong những phân biệt quan trọng nhất là **đâu là chương trình được cài đặt** và **đâu là dữ liệu phải giữ lại**. Nhầm hai vị trí này dễ dẫn đến mất artifact khi nâng cấp, mount sai volume trong container, phục hồi thiếu dữ liệu hoặc cấp quyền không phù hợp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích chức năng và vòng đời khác nhau của **thư mục cài đặt** (installation directory) và **thư mục dữ liệu** (data/work directory).
2. Nhận diện hai loại thư mục ở cài đặt Linux dạng archive, Docker và Kubernetes; xác minh vị trí thật bằng cấu hình đang chạy.
3. Phân loại các thành phần: mã chạy, thư viện, cấu hình khởi động, cấu hình ứng dụng, metadata, blob artifact, log, cache và dữ liệu tạm.
4. Lựa chọn vị trí mount persistent volume, phân quyền hệ thống tệp và lập kế hoạch nâng cấp/di chuyển có kiểm soát.
5. Xác định phạm vi backup/restore và xử lý các lỗi liên quan đến đường dẫn, dung lượng hoặc quyền ghi.

## 2. Hai thư mục, hai trách nhiệm khác nhau

**Thư mục cài đặt** chứa các thành phần được phân phối cùng phiên bản Nexus: lệnh chạy, thư viện, module, tài nguyên chương trình và một số cấu hình khởi động. Đây là phần có thể được **thay thế bằng bản phần mềm tương ứng khi nâng cấp**.

**Thư mục dữ liệu** chứa trạng thái được Nexus tạo ra và thay đổi trong quá trình hoạt động: cấu hình bền vững, thông tin repository, metadata/database tùy cấu hình, tệp blob của artifact khi dùng file blob store nội bộ, log và dữ liệu phục vụ tác vụ chạy. Đây là phần phải **được bảo toàn, sao lưu và khôi phục nhất quán**.

| Tiêu chí | Thư mục cài đặt | Thư mục dữ liệu |
| --- | --- | --- |
| Tên thường dùng trong tài liệu | `NEXUS_HOME`, installation directory | `NEXUS_DATA`, data directory, work directory |
| Mục đích | Cung cấp phần mềm để Nexus chạy | Lưu trạng thái thay đổi trong quá trình sử dụng |
| Nguồn hình thành | Bản phân phối, gói cài đặt hoặc container image | Nexus khởi tạo, quản trị viên cấu hình, pipeline publish và người dùng tải artifact |
| Đặc tính thay đổi | Chủ yếu thay theo phiên bản và cấu hình khởi động | Thay đổi thường xuyên khi chạy, publish, tạo repository, cleanup, ghi log |
| Khi nâng cấp | Thường dùng bản cài đặt/image mới | Phải giữ dữ liệu; có thể cần migration theo phiên bản |
| Khi thay container/pod | Có thể tạo lại từ image | Cần persistent volume hoặc dịch vụ lưu trữ ngoài |
| Phân quyền | Chỉ thành phần cần thiết được sửa; tránh chỉnh tùy tiện file chương trình | Tài khoản chạy Nexus phải có quyền phù hợp để ghi |
| Chính sách backup | Giữ package/image, file cấu hình tùy biến và quy trình dựng lại | Backup dữ liệu nghiệp vụ bền vững và các phụ thuộc bên ngoài theo cách nhất quán |
| Nếu mất | Có thể khôi phục từ đúng phiên bản phần mềm và bản ghi cấu hình | Có thể mất repository, metadata, artifact hoặc trạng thái cần để khởi động |

**Quy tắc nhớ:** *Bản cài đặt trả lời “chạy chương trình gì, phiên bản nào?”; thư mục dữ liệu trả lời “instance Nexus này đang có gì và ở trạng thái nào?”.*

Một số cấu hình liên quan đến khởi động nằm trong khu vực cài đặt; một số cấu hình vận hành nằm trong thư mục dữ liệu; cấu hình bên ngoài qua environment variable, container orchestrator hoặc hệ thống quản lý secret cũng có thể tham gia. Vì vậy, không kết luận rằng “mọi cấu hình đều nằm ở một thư mục”.

## 3. Minh họa cấu trúc ở Nexus Repository 3

### 3.1. Cài đặt Linux từ bản phân phối dạng archive

Ví dụ người quản trị giải nén một bản Nexus tại `/opt/nexus/nexus-3.x.y-zz`. Nexus dùng một thư mục dữ liệu riêng là `/opt/nexus/sonatype-work/nexus3`:

```text
/opt/nexus/
├── nexus-3.x.y-zz/                 ← Thư mục CÀI ĐẶT, ví dụ
│   ├── bin/                        ← Lệnh khởi động, cấu hình JVM
│   ├── etc/                        ← Cấu hình của bản phân phối
│   ├── system/                     ← Thành phần, module chương trình
│   └── ...                         ← Nội dung phụ thuộc phiên bản
└── sonatype-work/
    └── nexus3/                     ← Thư mục DỮ LIỆU, ví dụ
        ├── etc/                    ← Cấu hình ứng dụng bền vững
        ├── log/                    ← Nhật ký hoạt động
        ├── blobs/                  ← Blob store dạng tệp nếu cấu hình tại đây
        ├── db/                     ← Dữ liệu DB cục bộ nếu phiên bản/backend sử dụng
        ├── tmp/                    ← Tệp tạm
        └── ...                     ← Các thành phần do Nexus quản lý
```

Đây là **sơ đồ minh họa**, không phải danh sách bắt buộc của mọi phiên bản. Tên thư mục, file cấu hình và backend database có thể khác nhau. Không tự tạo hoặc sửa các thư mục nội bộ dựa trên hình minh họa.

Ở nhiều bản cài Nexus Repository 3 kiểu archive, tùy chọn JVM `-Dkaraf.data` trong `bin/nexus.vmoptions` chỉ ra nơi Nexus dùng làm data directory. Đường dẫn có thể là tương đối (ví dụ `../sonatype-work/nexus3`) hoặc tuyệt đối; muốn biết **nơi thực sự được dùng**, phải đối chiếu cấu hình của instance hiện tại với cách dịch vụ được khởi chạy. Không được mặc định tên `sonatype-work/nexus3` luôn đúng nếu quản trị viên đã đổi đường dẫn.

### 3.2. Cài đặt trong Docker container

Trong cách chạy phổ biến bằng image `sonatype/nexus3`, phần chương trình thuộc filesystem của image, còn đường dẫn dành cho dữ liệu thường là `/nexus-data`:

```text
Container Nexus
├── /opt/sonatype/nexus/       ← Mã và thành phần chương trình trong image
└── /nexus-data/               ← Dữ liệu phải tồn tại qua vòng đời container
       ↑
       └── Docker volume hoặc bind mount ra persistent storage
```

Ví dụ lệnh chạy minh họa:

```bash
docker volume create nexus-data
docker run -d \
  --name nexus \
  -p 8081:8081 \
  --mount source=nexus-data,target=/nexus-data \
  sonatype/nexus3:<phien-ban-da-chon>
```

Thay `<phien-ban-da-chon>` bằng tag image có thật, được tổ chức chấp thuận; ví dụ trên chỉ mô tả cách gắn volume, không phải lệnh đã gắn sẵn một phiên bản cụ thể. Khi container bị xóa và tạo lại, volume `nexus-data` vẫn có thể được gắn lại cho container mới. Nếu chạy container không có persistent mount, dữ liệu nằm trong lớp filesystem gắn với container và có nguy cơ mất khi tái tạo container.

**Điểm dễ nhầm:** việc có thư mục `/nexus-data` *bên trong* container không chứng minh nó đã persistent. Cần kiểm tra mount thực tế bằng `docker inspect` hoặc cấu hình Docker Compose, và xác nhận storage phía host có được sao lưu hay không.

### 3.3. Cài đặt trên Kubernetes

Kubernetes thay pod thường xuyên; vì vậy dữ liệu bền vững phải gắn với PersistentVolumeClaim (PVC) hoặc một phương án lưu trữ được kiến trúc lựa chọn. Một trích đoạn cấu hình volume cho container Nexus có thể là:

```yaml
volumeMounts:
  - name: nexus-data
    mountPath: /nexus-data
volumes:
  - name: nexus-data
    persistentVolumeClaim:
      claimName: nexus-data-pvc
```

Trích đoạn này chỉ minh họa cách mount, không phải manifest Deployment/StatefulSet hoàn chỉnh. Phải thiết kế cả StorageClass, quyền ghi của process trong container, chính sách reclaim, sao lưu, độ bền của storage và phương án nâng cấp. **Không mount một cùng data directory cho hai instance Nexus độc lập cùng ghi**, trừ khi kiến trúc HA và backend lưu trữ của phiên bản/edition đang dùng được nhà sản xuất hỗ trợ rõ ràng.

### 3.4. Mô hình tổng quát

```mermaid
flowchart LR
    subgraph INST["Thư mục cài đặt / container image"]
      BIN["Binary, scripts, modules"]
      JVM["Tùy chọn JVM và khởi động"]
    end
    subgraph DATA["Thư mục dữ liệu / persistent volume"]
      CFG["Cấu hình vận hành"]
      META["Metadata/database cục bộ nếu áp dụng"]
      BLOB["File blob store nếu lưu tại đây"]
      LOG["Log, cache, tmp"]
    end
    BIN --> NEXUS["Nexus Repository process"]
    JVM --> NEXUS
    NEXUS <-->|Đọc/ghi| DATA
    NEXUS <-->|Nếu có| EXDB["Database bên ngoài"]
    NEXUS <-->|Nếu có| OBJ["Object/blob storage bên ngoài"]
    CI["CI / Maven / npm / Docker"] <-->|Publish, download| NEXUS
```

Điểm cần nhớ từ sơ đồ: **thư mục dữ liệu là một phần quan trọng, nhưng không phải toàn bộ trạng thái của mọi hệ thống Nexus**. Nếu instance dùng database hoặc blob store bên ngoài, backup/migration còn phải bao gồm các dịch vụ đó.

## 4. Những loại tệp nào thuộc mỗi nơi?

### 4.1. Bên trong thư mục cài đặt

Tùy phiên bản, bạn thường gặp:

- **`bin/`:** launcher/script của Nexus, tệp tùy chọn JVM như `nexus.vmoptions`, một số thiết lập dành cho service.
- **`system/` hoặc thư mục thư viện/module tương đương:** mã Java, module và dependency của sản phẩm.
- **`etc/` của bản phân phối:** cấu hình đi cùng chương trình; mục đích khác với `etc` trong data directory.
- **Các tệp đóng gói/phiên bản:** thuộc bản phân phối và có thể thay đổi hoặc bị thay thế khi nâng cấp.

Không nên lưu JAR đã build, npm package, Docker layer hay bản backup dữ liệu trong cây cài đặt. Không sửa nội dung module của Nexus để giải quyết lỗi cấu hình hoặc thiếu dung lượng: thao tác đó thường không bền vững, khó nâng cấp và có thể khiến bản cài đặt không nhất quán.

### 4.2. Bên trong thư mục dữ liệu

Những thành phần thường gặp ở Nexus Repository 3 gồm:

| Thành phần | Ý nghĩa | Có cần giữ qua lần khởi động lại? |
| --- | --- | --- |
| `etc/nexus.properties` (khi được cấu hình tại đây) | Cấu hình ứng dụng, ví dụ hostname/port/context path tùy phiên bản | **Có** khi chứa thiết lập cần khôi phục |
| Metadata / database cục bộ (nếu có) | Repository, component, asset, quyền và trạng thái khác theo backend | **Có**; phải đồng bộ với nội dung artifact |
| `blobs/` hoặc đường dẫn file blob store được cấu hình | Nội dung nhị phân artifact khi lưu trên filesystem | **Có**; dữ liệu cốt lõi để tải artifact |
| `log/` | Nhật ký chẩn đoán, bảo mật, tác vụ tùy cấu hình | Cần retention phù hợp yêu cầu vận hành/audit |
| `tmp/` và một số vùng cache | Dữ liệu tạm, trung gian, tối ưu hiệu năng | Không nhất thiết cần sao lưu như dữ liệu nghiệp vụ; xử lý theo hướng dẫn phiên bản |
| Secret/khóa liên quan (nếu lưu trong data dir) | Giải mã thông tin hoặc giữ kết nối/cấu hình nhạy cảm | **Có**, cần phương án backup bảo mật phù hợp |
| `admin.password` (ở các lần khởi tạo có tạo tệp này) | Mật khẩu quản trị ban đầu để thiết lập lần đầu | Nhạy cảm, không đưa vào log/tài liệu công khai |

Cấu trúc chi tiết không cố định: một số bản Nexus 3 dùng database nhúng, một số triển khai dùng database ngoài; file blob store có thể đặt tại vị trí tùy chỉnh ngoài data directory, hoặc dùng object storage được sản phẩm hỗ trợ. Vì vậy **không suy ra đã backup đủ chỉ vì đã chép một thư mục có tên `nexus3`**.

### 4.3. Hai thư mục `etc` không có cùng vai trò

Một lỗi phổ biến là thấy `etc/` trong cả hai cây thư mục và nghĩ có thể thay thế lẫn nhau.

- `NEXUS_HOME/etc/` hoặc vị trí cấu hình của bản phân phối thuộc **môi trường thực thi**. Một số cài đặt có thiết lập JVM, Karaf hoặc file mẫu đi cùng phiên bản.
- `NEXUS_DATA/etc/` thuộc **trạng thái cấu hình của instance**, có thể chứa `nexus.properties` và tài nguyên vận hành khác tùy phiên bản.

Khi đổi cổng hoặc sửa cấu hình hệ thống, hãy xác định **đúng tệp được phiên bản đang chạy hỗ trợ** trước khi chỉnh. Không sao chép nguyên cây `etc` từ bản cài Nexus cũ đè lên bản mới vì có thể ghi đè cấu hình đi kèm phiên bản mới. Nếu cấu hình ở Kubernetes ConfigMap/Secret hoặc biến môi trường, còn phải xem quy trình cấp cấu hình đó.

## 5. Luồng dữ liệu thực tế khi publish và download artifact

Giả sử pipeline Maven build `com.acme:orders-api:1.7.3` và publish vào hosted repository `maven-releases`:

1. Maven kết nối đến endpoint HTTP(S) của Nexus bằng credential được cấp quyền publish.
2. Nexus xác thực/kiểm tra quyền, định tuyến request tới repository và xử lý metadata/tọa độ artifact.
3. Nội dung của file `.jar`/`.pom` được ghi vào **blob store được cấu hình cho repository**.
4. **Metadata/database** ghi mối quan hệ giữa repository, component, asset, đường dẫn logic, checksum và blob theo cấu trúc nội bộ của phiên bản.
5. Khi ứng dụng khác tải dependency, Nexus dùng metadata để tìm nội dung trong blob store và trả qua HTTP(S).

```mermaid
sequenceDiagram
    participant CI as CI / Maven deploy
    participant NX as Nexus process
    participant DB as Metadata/DB
    participant BS as Blob store
    participant CD as CD / Maven download
    CI->>NX: Publish orders-api:1.7.3
    NX->>BS: Ghi nội dung artifact
    NX->>DB: Lưu metadata/tham chiếu
    NX-->>CI: Kết quả publish
    CD->>NX: Yêu cầu artifact
    NX->>DB: Tìm artifact/tham chiếu
    DB-->>NX: Metadata
    NX->>BS: Đọc nội dung
    BS-->>NX: Bytes
    NX-->>CD: Artifact
```

Sơ đồ đơn giản hóa thứ tự nội bộ của một lần giao dịch; Nexus có thể dùng cơ chế xử lý khác theo phiên bản/backend. Điều quan trọng trong vận hành là **metadata và blob có quan hệ nhất quán**. Backup chỉ blob sẽ thiếu bản đồ/metadata; backup chỉ database sẽ không chứa bytes của các artifact đã publish. Cả hai cần được bảo vệ bằng cách nhất quán được hỗ trợ.

**Một Maven package, npm package và Docker image có giao thức/format khác nhau nhưng cùng đặt ra yêu cầu tương tự về metadata và artifact bytes.** Việc đổi thư mục cài đặt không làm xuất hiện lại các dữ liệu đó nếu data store đã bị mất.

## 6. Cách xác định đường dẫn thật trước khi thao tác

Các ví dụ lệnh dưới đây là **kiểm tra chỉ đọc**. Thay đường dẫn, tên service và namespace bằng giá trị đã được xác nhận tại môi trường của bạn.

### 6.1. Linux dùng systemd hoặc archive

```bash
# Xem service gọi launcher nào, user nào và đặt working directory ra sao.
systemctl cat nexus

# Đọc chỉ dẫn data directory nếu phiên bản dùng nexus.vmoptions.
grep '^-Dkaraf.data=' /opt/nexus/current/bin/nexus.vmoptions

# Kiểm tra hai vị trí mẫu và quyền sở hữu của chúng.
ls -ld /opt/nexus/current /srv/nexus-data

# Xem filesystem và dung lượng tại nơi chứa dữ liệu.
df -h /srv/nexus-data
```

`/opt/nexus/current` và `/srv/nexus-data` chỉ là **giả định minh họa**. Có thể instance được chạy bằng script khác, một service manager khác hoặc tùy chọn JVM được truyền từ nơi khác. Nếu `grep` không thấy `-Dkaraf.data`, chưa thể kết luận Nexus không có data dir; tiếp tục kiểm tra cấu hình launch thực tế và tài liệu của phiên bản đã cài.

Cần xác minh tối thiểu: tiến trình đang chạy từ bản cài đặt nào, cài đặt đó tham chiếu data directory nào, tài khoản hệ thống nào đang vận hành, đường dẫn data trỏ đến filesystem nào và liệu filesystem đó có đủ dung lượng/inode để chứa artifact.

### 6.2. Docker

```bash
# Xác định bind mount/volume thực sự đang gắn vào container.
docker inspect nexus --format '{{range .Mounts}}{{println .Source " -> " .Destination}}{{end}}'

# Quan sát user đang chạy và quyền của thư mục dữ liệu trong container.
docker exec nexus sh -c 'id; ls -ld /nexus-data'
```

Nếu lệnh inspect không hiển thị mount cho `/nexus-data`, cần điều tra cách dữ liệu được lưu trước khi tạo lại container. Nếu mount có tồn tại nhưng Nexus khởi động báo `Permission denied`, kiểm tra quyền trên volume/bind mount **theo UID/GID thực tế trong container**, ACL, SELinux/AppArmor và cơ chế lưu trữ của host. Không vội thay toàn bộ quyền sở hữu recursive khi chưa biết volume đang chứa dữ liệu gì.

### 6.3. Kubernetes

```bash
# Quan sát volume mount, user, event lỗi và trạng thái pod.
kubectl -n artifact describe pod nexus-0

# Kiểm tra các PVC trong namespace.
kubectl -n artifact get pvc

# Ví dụ kiểm tra đường dẫn bên trong pod, nếu image có shell.
kubectl -n artifact exec nexus-0 -- sh -c 'id; ls -ld /nexus-data'
```

Đổi `artifact` và `nexus-0` thành namespace/pod của hệ thống thực tế. Một pod ở trạng thái `Running` chưa đủ chứng minh dữ liệu persistent: xem `volumeMounts`, PVC tương ứng, trạng thái `Bound`, StorageClass/PV phía sau và quy trình backup/restore của storage. Nếu Nexus chạy với backend database/blob bên ngoài, kiểm tra thêm kết nối và quy trình bảo vệ các backend đó.

## 7. Tại sao phân biệt này quyết định cách nâng cấp?

### 7.1. Nâng cấp trên máy ảo hoặc máy chủ Linux

Một quy trình tổng quát có kiểm soát:

1. **Kiểm kê** phiên bản Nexus hiện tại, vị trí cài đặt, data directory, database/backend, blob store, extension và cấu hình JVM/service.
2. **Kiểm tra đường nâng cấp được hỗ trợ** từ phiên bản cũ sang mới, yêu cầu Java, thay đổi schema/database, plugin và bản backup/rollback tương ứng.
3. **Lập bản backup nhất quán và kiểm chứng khả năng restore**, bao gồm cả dữ liệu ngoài data directory nếu có.
4. **Dừng ghi hoặc dừng dịch vụ theo hướng dẫn nâng cấp**; tránh đồng thời chạy hai phiên bản trên cùng data directory.
5. **Triển khai bản cài đặt mới** ở đường dẫn phiên bản mới; cấu hình cho nó tham chiếu đúng data directory hiện có. Chỉ chuyển các thiết lập cần thiết theo hướng dẫn phiên bản, không đè nguyên file chương trình cũ.
6. **Khởi động và xác minh** log, health, danh sách repository, publish/download Maven/npm/Docker, quyền truy cập, scheduled task, dung lượng và tình trạng blob/database.

Ví dụ về ý tưởng bố trí nhiều phiên bản cài đặt:

```text
/opt/nexus/
├── nexus-3.old/            ← Bản cài đặt cũ, không chạy đồng thời
├── nexus-3.new/            ← Bản cài đặt mới
└── sonatype-work/nexus3/   ← Data directory được bảo vệ và nâng cấp theo quy trình
```

**Cảnh báo vận hành:** phần mềm mới có thể thực hiện migration dữ liệu một chiều. Vì vậy việc giữ bản cài đặt cũ **không đủ để rollback**. Khôi phục phải dựa trên phương án được hỗ trợ và bản backup nhất quán trước nâng cấp, gồm cả external DB/blob store nếu có.

### 7.2. Nâng cấp Docker và Kubernetes

Trong container, bản cài đặt đi theo **image tag/digest**, còn trạng thái cần giữ gắn với volume và các backend ngoài. Thay image/pod là thao tác thường lệ; nếu volume không gắn đúng hoặc quyền thay đổi, instance mới có thể khởi tạo data directory rỗng và hiển thị như một Nexus mới.

Trước nâng cấp, kiểm tra:

- Image cũ/mới và đường nâng cấp được hỗ trợ; cách image truyền tham số JVM và khởi tạo dữ liệu.
- Tên volume/PVC, chính xác vị trí `mountPath`, UID/GID hoặc `securityContext` và quyền lưu trữ.
- Khả năng sao lưu nhất quán cả PVC, database và blob store ngoài.
- Quy trình dừng tiến trình cũ trước khi cho tiến trình mới ghi vào cùng dữ liệu.
- Chính sách khôi phục nếu migration mới làm dữ liệu không còn tương thích với phiên bản cũ.

**Tách thư mục không biến nâng cấp thành việc “đổi binary là xong”; nó giúp quản lý rõ phần có thể thay thế và phần phải bảo toàn.**

## 8. Backup, restore và khôi phục sau sự cố

### 8.1. Không nhầm “sao lưu folder” với “sao lưu hệ thống có thể khôi phục”

Phạm vi backup tối thiểu phải được thiết kế từ **kiến trúc lưu trữ đang dùng**:

| Thành phần | Nguồn có thể nằm ở đâu? | Yêu cầu backup/restore |
| --- | --- | --- |
| Cấu hình ứng dụng và state của Nexus | Data directory, database, external configuration | Lưu được thiết lập repository, role, task, cấu hình liên quan |
| Artifact bytes | File blob store nội bộ/đường dẫn ngoài hoặc object storage | Bảo vệ toàn bộ nội dung và mapping với metadata |
| Database/metadata | Database nhúng/cục bộ hoặc database bên ngoài | Chụp nhất quán theo backend và hướng dẫn của phiên bản |
| Khóa mã hóa, secret, chứng chỉ | Data dir hoặc secret manager | Sao lưu an toàn, kiểm soát quyền truy cập, bảo đảm restore giải mã được |
| Cấu hình khởi động | Service file, environment, JVM option, container manifest | Có khả năng dựng đúng process, version, port, resource và storage mappings |
| Log/audit | Data dir, hệ thống log tập trung | Giữ theo chính sách điều tra và kiểm toán, không đồng nhất với dữ liệu artifact |

Nếu instance hoạt động liên tục, lệnh copy đệ quy thư mục dữ liệu bất kỳ thời điểm nào **không tự đảm bảo nhất quán** giữa database và blob. Dùng phương thức backup/snapshot theo hướng dẫn hỗ trợ cho phiên bản và storage, phối hợp dừng ghi hoặc cơ chế consistent backup khi cần.

### 8.2. Ví dụ kịch bản khôi phục

**Tình huống:** máy chủ Nexus bị hỏng ổ đĩa, nhưng đội vận hành còn bản backup gần nhất, gói cài đặt đúng phiên bản và cấu hình truy cập storage bên ngoài.

1. Chuẩn bị host hoặc môi trường mới với đúng phiên bản/phương pháp khôi phục đã được kiểm chứng.
2. Phục hồi data directory và từng thành phần database/blob ngoài theo **cùng mốc nhất quán**, giữ quyền sở hữu và tham chiếu đường dẫn.
3. Cấu hình dịch vụ trỏ tới đúng data directory; kết nối lại secret, chứng chỉ, reverse proxy và backend.
4. Chỉ cho một instance thích hợp khởi động trên tập dữ liệu đó, rồi đọc log khởi tạo và kết quả migration nếu có.
5. Kiểm tra bằng các thao tác **đọc** artifact đã biết: một JAR/version Maven, package npm và Docker image/digest, cùng cấu hình repository/role.
6. Sau khi xác nhận trạng thái, mới mở lại luồng publish CI/CD. Ghi nhận RPO thực tế (dữ liệu mất tối đa tới thời điểm backup) và RTO (thời gian phục hồi).

**Ví dụ kiểm chứng:** nếu metadata cho thấy `orders-api:1.7.3` tồn tại nhưng download trả lỗi do thiếu blob, đó là dấu hiệu khôi phục dữ liệu chưa đủ hoặc không nhất quán; không tự sửa database bằng tay để “lấp” tham chiếu.

## 9. Những lỗi thực tế do nhầm thư mục

| Triệu chứng | Giải thích có thể xảy ra | Cách kiểm tra và xử lý an toàn |
| --- | --- | --- |
| Sau khi đổi container, danh sách repository trống | `/nexus-data` mới/rỗng, mount nhầm volume hoặc Nexus trỏ sang data dir khác | Đối chiếu mount, image config, `-Dkaraf.data` (nếu áp dụng) và volume cũ; tránh publish thêm vào instance sai |
| Sau khi nâng cấp, Nexus không lên | Data directory không tương thích, quyền ghi lỗi, option JVM sai, migration/database lỗi | Kiểm tra hướng dẫn nâng cấp, log, đường dẫn và backup; không xóa data để thử khởi động |
| Startup báo `Permission denied` | Tài khoản process không ghi được data dir, ACL hoặc nhãn bảo mật host không phù hợp | Kiểm tra UID/GID, ownership, quyền mount/SELinux, rồi chỉnh đúng phạm vi đã xác nhận |
| Ổ đĩa cài đặt còn trống nhưng Nexus hết dung lượng | Blob store hoặc database nằm trên filesystem khác đầy | Dùng `df -h`, kiểm tra inode, mount thực tế, chính sách cleanup và lưu trữ ngoài |
| Đã xóa một số artifact nhưng dung lượng chưa giảm | Cleanup logic và thu hồi vật lý/compaction là các bước khác nhau | Kiểm tra scheduled task và cơ chế thu hồi dung lượng mà phiên bản/backend hỗ trợ |
| Backup restore lên được UI nhưng package tải không được | Thiếu blob store hoặc metadata không khớp | Rà soát phạm vi backup, kết quả restore, log và các blob store ngoài |
| Thay file ở `NEXUS_HOME/etc` không có tác dụng | Tham số bị override bởi data dir, env, service hoặc config khác | Xác định nguồn cấu hình có hiệu lực và file được phiên bản hỗ trợ |
| Hai pod cùng dùng một PVC ghi dữ liệu gây lỗi | Kiến trúc chia sẻ data directory không được bảo đảm hỗ trợ | Ngừng truy cập ghi đồng thời, kiểm tra tính nhất quán và thiết kế HA theo tài liệu sản phẩm |
| Disk chứa log/tệp tạm tăng nhanh | Log rotation, task, lỗi lặp lại, cache/tmp hoặc điều kiện bất thường | Dùng metric/log xác định nguyên nhân; áp dụng retention và tác vụ cleanup được hỗ trợ |

Khi có sự cố, hãy thu thập evidence ở mức **đường dẫn được cấu hình, volume, quyền, log và backend**, thay vì thao tác trực tiếp trên cấu trúc nội bộ. Tránh xóa thư mục `db`, `blobs` hoặc sửa database bằng tay: các thao tác này có thể làm hỏng mối liên hệ metadata–artifact.

## 10. Quyết định lưu trữ theo môi trường

| Môi trường | Thư mục cài đặt nên được quản lý bằng | Dữ liệu nên được quản lý bằng | Rủi ro cần ưu tiên |
| --- | --- | --- | --- |
| Máy chủ vật lý/VM | Package archive có version, cơ chế triển khai và cấu hình service | Filesystem/volume bền vững và backend được hỗ trợ | Quyền truy cập, dung lượng, backup nhất quán, nâng cấp |
| Docker | Container image đã pin version | Named volume hoặc bind mount có backup | Mất dữ liệu khi thay container, sai mount/UID |
| Kubernetes | Image + manifest/Helm release có version | PVC/PV hoặc dịch vụ lưu trữ ngoài được hỗ trợ | Pod bị tạo lại, storage lifecycle, nhiều writer, restore |
| Hệ thống có database hoặc blob store ngoài | Binary/image của Nexus và cấu hình kết nối | Backup phối hợp data dir với external DB/object store | Mốc backup không nhất quán, thiếu credentials/khóa, thay đổi endpoint |

Việc dùng storage nhanh, có snapshot và có backup hỗ trợ hiệu năng, nhưng không thay thế việc xác minh chức năng **restore được bản artifact cụ thể**. Với pipeline CI/CD, khả năng tải lại đúng version/digest quyết định việc triển khai lại hoặc rollback.

## 11. Bài tập tình huống

### Tình huống A: Container chạy bình thường nhưng mất repository sau khi recreate

Người vận hành chạy Nexus bằng Docker, thêm một hosted repository, publish hai JAR thử nghiệm rồi xóa và tạo lại container với cùng image. Giao diện Nexus mở lại nhưng repository biến mất.

**Câu hỏi:** Phần nào của kiến trúc có khả năng đã sai? Hãy nêu ba điểm cần kiểm tra.

<details>
<summary>Gợi ý đáp án</summary>

Khả năng cao dữ liệu tồn tại trong filesystem của container cũ nhưng chưa được gắn persistent volume, hoặc container mới gắn nhầm volume. Kiểm tra: (1) mount đích `/nexus-data` trong container cũ/mới; (2) volume nguồn trên host và dữ liệu còn hay không; (3) quyền và cấu hình data directory đang được process mới sử dụng. Dừng publish vào instance mới cho đến khi xác định được nguồn dữ liệu cần khôi phục. Bản cài đặt/container image trùng nhau không có nghĩa là hai instance chia sẻ trạng thái.

</details>

### Tình huống B: Migrate Nexus sang VM mới

VM cũ dùng `/opt/nexus/nexus-3.x` cho cài đặt, data dir `/srv/nexus-data`, đồng thời có database ngoài. Đội vận hành chỉ copy `/srv/nexus-data` sang VM mới.

**Câu hỏi:** Đã đủ cơ sở tuyên bố khôi phục thành công chưa?

<details>
<summary>Gợi ý đáp án</summary>

Chưa. Cần biết phạm vi dữ liệu trong thư mục copy, backend blob store ở đâu, database ngoài có backup nhất quán cùng thời điểm không, và còn thiếu secret/chứng chỉ/config khởi động nào. Trước khi mở publish, phải restore được trạng thái database và blob liên quan, chạy với phiên bản/đường nâng cấp được hỗ trợ, kiểm tra quyền ghi rồi tải thử artifact đã biết để xác nhận tính toàn vẹn.

</details>

### Tình huống C: Nâng cấp thành công nhưng không thể rollback bằng binary cũ

Đội vận hành giữ lại folder cài đặt của phiên bản Nexus trước đó, sau khi nâng cấp phát hiện lỗi và muốn trỏ dịch vụ ngay về binary cũ trên chính data directory đã chạy với phiên bản mới.

**Câu hỏi:** Tại sao thao tác này có rủi ro?

<details>
<summary>Gợi ý đáp án</summary>

Phiên bản mới có thể đã migration schema/metadata và thay đổi cách lưu trữ; dữ liệu được nâng cấp có thể không tương thích ngược. Folder cài đặt cũ chỉ cung cấp chương trình cũ. Cần quy trình rollback theo hỗ trợ của sản phẩm, thường kèm bản backup đầy đủ, nhất quán ở mốc trước nâng cấp và kế hoạch khôi phục backend ngoài.

</details>

## 12. Checklist khi kiểm kê một instance Nexus

- [ ] Xác định phiên bản/edition và vị trí **thư mục cài đặt thực tế**; ghi lại cách process được khởi động.
- [ ] Xác định **data directory thực tế** từ cấu hình đang có hiệu lực, không suy đoán theo tên folder.
- [ ] Xác nhận user/UID, quyền ghi, owner/ACL và filesystem của data dir.
- [ ] Trên container/Kubernetes: xác nhận volume/PVC thật sự mount đúng đích, có vòng đời và backup rõ ràng.
- [ ] Liệt kê mọi backend chứa metadata/database, file blob store và object storage, kể cả phần nằm ngoài data dir.
- [ ] Lập bản đồ vị trí cấu hình ứng dụng, tham số JVM/service, secret/chứng chỉ và nơi giữ log.
- [ ] Theo dõi dung lượng, inode, I/O và lỗi read/write tại các filesystem liên quan.
- [ ] Thiết kế backup nhất quán và diễn tập restore với Maven JAR, npm package hoặc Docker digest cụ thể.
- [ ] Kiểm tra lộ trình nâng cấp, cơ chế migration và phương án rollback thực tế **trước** khi thay binary/image.
- [ ] Tránh thao tác trực tiếp vào metadata/blob hoặc cho nhiều process ghi cùng một data dir nếu kiến trúc không hỗ trợ.

## 13. Kết luận

Trong Nexus Repository, **thư mục cài đặt cung cấp phần mềm để chạy**; **thư mục dữ liệu giữ trạng thái của instance**. Sự phân tách này cho phép thay phiên bản chương trình mà vẫn bảo toàn repository và artifact, nhưng điều kiện là data directory được xác định chính xác, mount bền vững, có quyền phù hợp và được backup/restore cùng database, blob store bên ngoài nếu có. Khi triển khai Nexus làm kho Maven, npm và Docker phục vụ CI/CD, xác minh được hai đường dẫn và toàn bộ backend lưu trữ là bước nền tảng để nâng cấp an toàn và bảo đảm khả năng phát hành, tái triển khai, rollback.
