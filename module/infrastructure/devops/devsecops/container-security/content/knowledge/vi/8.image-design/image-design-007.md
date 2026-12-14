# Quyền sở hữu tệp, thư mục làm việc và người dùng mặc định

## Mục tiêu học tập và bối cảnh

Trong chương **Thiết kế image** của module `DEVSECOPS_CONTAINER_SECURITY`, bài học này giải thích cách thiết kế **quyền sở hữu tệp/thư mục, `WORKDIR` và người dùng mặc định `USER` ngay từ Dockerfile**, sau đó kiểm chứng những quyền ấy khi image được chạy trong Docker hoặc Kubernetes. Đây là một mắt xích quan trọng của bảo mật container: một image có thể được quét lỗ hổng, có SBOM và được phân phối qua registry đáng tin cậy, nhưng nếu ứng dụng mặc định chạy UID 0 hoặc có thể tự ghi đè binary/config của chính mình, một lỗ hổng ứng dụng vẫn có khả năng gây hậu quả lớn hơn cần thiết.

Module bao quát hành trình **thiết kế/build image → kiểm tra lỗ hổng/SBOM → registry/phát hành → hạn đặc quyền Linux → secrets → chính sách Pod/Kubernetes → giám sát runtime và ứng phó sự cố**. Phần thiết kế image tập trung các điều kiện có thể chủ động kiểm soát từ lúc build, đồng thời phân biệt **metadata và filesystem của image** với **thực tế khi runtime, volume, user namespace, admission policy và node permissions tham gia**.

Sau bài học, người học có thể:

1. Giải thích `USER`, `WORKDIR`, `COPY --chown`/`--chmod`, file owner và các bit quyền Unix theo chuỗi build–run.
2. Phân biệt UID/GID **trong image**, UID/GID process **trong container**, UID/GID **ở host** và các trường hợp có user namespace/rootless.
3. Thiết kế image **non-root mặc định**, trong đó mã thực thi/cấu hình thường **chỉ đọc** và thư mục cần ghi được cấp quyền **riêng, tối thiểu**.
4. Xác định các lỗi thường gặp: `WORKDIR` không tạo đúng owner, bind mount che mất file image, thiếu group permission, thiếu quyền `x` trên thư mục cha, `chown` lúc startup, file executable thiếu quyền chạy.
5. Viết ví dụ Dockerfile multi-stage và manifest Kubernetes sử dụng `runAsNonRoot`, `runAsUser`, `runAsGroup`, `readOnlyRootFilesystem`, `fsGroup`, volume và seccomp đúng mục đích.
6. Thiết kế positive/negative tests, CI gates, threat scenarios, playbook chẩn đoán và tiêu chí chấp nhận cho quyền file và người dùng mặc định.

> **Nguyên tắc cốt lõi:** Người dùng ứng dụng chỉ cần **quyền đọc/chạy mã đã được duyệt và ghi vào đúng vùng dữ liệu cần thiết**. Không để image chạy root theo mặc định chỉ để tránh sửa quyền file; cũng không `chown -R` toàn bộ mã nguồn cho ứng dụng nếu ứng dụng không cần sửa mã.

## 1. Ba lớp phải đánh giá riêng: image, process và filesystem runtime

Để biết một ứng dụng có thể làm gì, không đủ chỉ xem Dockerfile. Cần phân biệt:

| Lớp | Ai hoặc cái gì quyết định? | Ví dụ | Điều không được tự suy ra |
| --- | --- | --- | --- |
| **Image configuration** | Dockerfile và image manifest/config cuối cùng | `USER 10001:10001`, `WORKDIR /opt/app` | Không khẳng định runtime không thể override user, hoặc volume đã writable |
| **Image filesystem** | Base image, `RUN`, `COPY`, `ADD`, các layer và metadata file | `/opt/app/server` owner `root:root`, mode `0555` | Không khẳng định mount runtime giữ nguyên file/owner tại cùng path |
| **Container process** | Image default + `docker run --user` hoặc Pod `securityContext`/runtime | Process thực tế chạy UID/GID 10001 | Không khẳng định UID trên host bằng UID trong container khi có user namespaces |
| **Runtime filesystem** | Overlay writable layer, `--read-only`, tmpfs, bind mounts, volumes, CSI | `/tmp` là `emptyDir`, `/data` là PVC | Không khẳng định permission của volume giống image layer bị che |
| **Host/kernel controls** | User namespace mapping, DAC/ACL, capabilities, LSM, seccomp | Host file owner, SELinux type, UID map | Không khẳng định non-root loại bỏ mọi lỗ hổng kernel hoặc secret exposure |

```mermaid
flowchart TD
    SRC[Source, dependency, Dockerfile] --> BUILD[Build image layers]
    BUILD --> META[Image Config: User / WorkingDir / Entrypoint]
    BUILD --> FS[Filesystem: owner / mode / symlink]
    META --> RUN[Container runtime / PodSpec]
    FS --> RUN
    RUN --> UID[Process UID, GID, groups, capabilities]
    RUN --> MOUNT[Overlay / read-only rootfs / volumes]
    UID --> K[Host kernel: DAC / LSM / seccomp / UID mapping]
    MOUNT --> K
    K --> ACCESS[Tài nguyên thực sự đọc / ghi / chạy được]
```

**Ví dụ:** Image ghi `USER 10001`, nhưng Pod gắn volume vào `/opt/app/cache` có owner khác và mode `0700`. Ứng dụng có thể **không ghi được** dù Dockerfile đúng. Ngược lại, nếu API được phép ghi toàn bộ `/opt/app` hoặc được gắn Docker socket, non-root không đủ để bảo vệ image code hay các tài sản có quyền riêng.

### 1.1. `USER` và quyền truy cập file là hai cơ chế khác nhau

`USER` xác định danh tính mặc định của process trong image. Hệ điều hành đánh giá khả năng truy cập file theo **UID/GID, supplementary groups, permission bits, ACL, mount flags và LSM**. Việc ứng dụng chạy bằng UID 10001 không tự làm `/var/cache/app` thuộc sở hữu UID 10001 hoặc cấp quyền vào path ấy.

Một Dockerfile cũng có thể khai `WORKDIR /app` nhưng file của ứng dụng vẫn thuộc `root:root`; đó **không nhất thiết là lỗi** nếu ứng dụng chỉ cần đọc/chạy. Mô hình thường an toàn hơn là **mã và cấu hình không cho user ứng dụng ghi**, chỉ tạo một vài thư mục writable theo đúng nhu cầu.

## 2. Threat model: tại sao quyền file và user mặc định làm thay đổi tác động?

### 2.1. Tài sản và đường tấn công

| Tài sản | Actor / foothold giả định | Điều kiện làm rủi ro tăng | Điều kiện giảm tác động |
| --- | --- | --- | --- |
| **Binary, script và thư viện** | Actor khai thác RCE trong API | Process có quyền ghi file thực thi, startup script hoặc thư viện dùng ở lần chạy sau | File code/config do root sở hữu, process app chỉ đọc/chạy, rootfs read-only khi khả thi |
| **Dữ liệu nghiệp vụ** | RCE hoặc dependency độc hại | App được mount volume read-write rộng hơn nghiệp vụ cần | Tách volume, role/ACL, phạm vi dữ liệu, read-only khi phù hợp |
| **Secrets** | RCE đọc file/config/env | Token nằm trong image hoặc mount chung với data công khai | Secret manager, danh tính hẹp, không bake secret vào layer, hạn path/permission |
| **Host files** | Process có mount host path | Bind mount chứa file nhạy cảm và mapping/permission cho phép | Không mount hostPath tùy ý, quyền host/LSM, user namespace và read-only mounts |
| **Docker/CRI socket** | Actor chiếm quyền app | Socket được mount và app có quyền truy cập | Không mount socket vào app; kênh quản trị độc lập có authorization |
| **Tính sẵn sàng** | Lỗi app hoặc actor tạo file vô hạn | Cả rootfs/volume có thể ghi, không có quota/resource limit | Writables tách riêng, quota, `emptyDir.sizeLimit` khi phù hợp, cgroups và monitoring |

Ví dụ threat statement:

> **T-IMAGE-OWN-01:** Actor khai thác một lỗi trong endpoint nhận file của `invoice-api`, thực thi mã dưới danh tính process ứng dụng. Nếu user đó có quyền ghi vào binary hoặc cấu hình khởi động trong image, actor có thể sửa artefact trong container đang chạy, làm sai xử lý hoặc ảnh hưởng lần process khởi chạy lại khi file sửa vẫn tồn tại ở writable layer/volume tương ứng. Nếu code do root sở hữu và root filesystem read-only, đường ghi đè code này bị hạn, dù actor vẫn có thể thao tác trên những volume/secret mà ứng dụng được phép dùng.

Không mặc định sửa một file code đồng nghĩa kiểm soát host. Ngược lại, không tuyên bố `readOnlyRootFilesystem: true` ngăn mọi thay đổi nếu `/data`, `/tmp` hoặc ConfigMap/volume khác vẫn có quyền ghi. **Đánh giá phải dựa trên quyền thực tế của process và mount cụ thể**.

### 2.2. Sai lầm thiết kế phổ biến

Ba kiểu cấu hình sau cần đặt câu hỏi:

```dockerfile
# Chỉ minh họa CÁC MẪU CẦN REVIEW, không phải Dockerfile khuyến nghị.
FROM example/base:tag
WORKDIR /app
COPY . .
# Không khai USER: nếu base image mặc định root, app sẽ chạy root.
CMD ["./app"]
```

```dockerfile
# Chỉ minh họa lỗi thiết kế: mở mọi quyền để không gặp permission error.
RUN chmod -R 777 /app /data
```

```dockerfile
# Chỉ minh họa anti-pattern: mọi thư mục code đều writable bởi app.
RUN chown -R app:app /app
USER app
```

Trường hợp cuối **không phải lúc nào cũng sai** về kỹ thuật: có hệ thống cần tạo artefact ở `/app`. Nhưng nếu `/app` chứa chương trình, runtime user có thể sửa file chương trình nếu cùng được cấp quyền ghi; nên **tách code read-only và state writable**. Đồng thời, dùng root trong build stage để cài package hoặc tạo account không đồng nghĩa final image phải chạy root. Cần xem **stage cuối và image config cuối cùng**.

## 3. Hiểu đúng `USER`: UID, GID và người dùng mặc định

### 3.1. `USER` đặt danh tính cho các bước tiếp theo và lúc chạy

Trong Dockerfile, `USER` chỉ định user (và tùy chọn group) mặc định cho các chỉ thị chạy về sau như `RUN`, và cho chương trình khi container khởi chạy nếu không có runtime override. Ví dụ:

```dockerfile
FROM example/runtime:tag

# Lệnh ở build stage cần root có thể chạy trước khi hạ quyền.
RUN mkdir -p /opt/app /var/lib/myapp \
    && chown 10001:10001 /var/lib/myapp \
    && chmod 0750 /var/lib/myapp

WORKDIR /opt/app
COPY --chown=0:0 ./bin/myapp ./myapp
RUN chmod 0555 ./myapp

USER 10001:10001
ENTRYPOINT ["/opt/app/myapp"]
```

**Chú ý:** Đây là ví dụ cú pháp; `example/runtime:tag` và `./bin/myapp` là placeholder cần thay bằng image/artefact được duyệt. Quyền chạy thực tế còn phụ thuộc kiến trúc binary, dynamic libraries, filesystem và Pod/runtime config.

Thứ tự chỉ thị rất quan trọng: sau `USER 10001`, một `RUN apt-get install ...` thông thường có thể lỗi vì không có quyền package manager; sau `USER 10001`, một `COPY` **không tự** đổi owner file theo người dùng đang active. Việc `RUN` chạy bằng user nào và `COPY` tạo file owner gì phải được kiểm tra độc lập.

### 3.2. UID/GID dạng số và dạng tên

| Cách khai | Ý nghĩa | Lợi ích / điều kiện |
| --- | --- | --- |
| `USER 10001` | Chọn UID 10001; group mặc định phụ thuộc image/runtime | Không cần tra tên user; vẫn phải xác minh GID/groups thực tế |
| `USER 10001:10001` | Chọn UID và primary GID tường minh | Thường dễ kiểm thử tính dự đoán được của permission |
| `USER app` | Tên user phải được resolve phù hợp trong image | Dễ đọc, nhưng phụ thuộc `/etc/passwd`/identity backend |
| `USER app:app` | Tên user/group phải tồn tại trong image | Có ý nghĩa cho debug nhưng nên pin numeric IDs ở nơi cần đối chiếu volume |

**Ưu tiên UID/GID số cho image production** khi cần tính nhất quán giữa các cluster và công cụ policy, nhất là với image distroless hoặc runtime admission kiểm tra UID dạng số. Không có một UID “an toàn” áp dụng cho mọi tổ chức. UID 10001, 65532 hoặc giá trị khác là quy ước; phải tránh xung đột với thiết kế volume/user namespace, và không dùng UID 0 nếu không có lý do được duyệt.

Không thể kết luận chính xác primary GID, supplementary groups hay quyền file chỉ từ `USER 10001`; cần kiểm tra process thực tế. Một số runtime/phiên bản Kubernetes có cơ chế group merge và policy bổ sung tùy cấu hình. Vì vậy **`USER 10001:10001` làm rõ primary group nhưng không tự chứng minh process không có supplementary groups**.

### 3.3. Người dùng trong image không giống người dùng trên host

`/etc/passwd` trong image ánh xạ **tên → UID/home/shell**, còn `/etc/group` ánh xạ nhóm theo tên; chúng **không tạo host user**. Process trong container có thể chạy UID 10001 dù image không có entry `/etc/passwd` tương ứng, nhưng các thư viện gọi `getpwuid`, home directory lookup hoặc một số chương trình có thể lỗi hoặc hiển thị tên rỗng.

Với Docker rootless hoặc user namespace, UID 10001 **bên trong** có thể map thành host UID số khác. Trên Kubernetes, `runAsUser` xác định UID process ở container theo cơ chế runtime; không được suy rằng UID trên underlying host-mounted filesystem trùng 10001. Khi phân tích quyền volume, phải xét **ID mapping thực tế**, CSI/storage, DAC/ACL, LSM và các lớp permission.

### 3.4. Image default `USER` không phải chính sách bất biến

Docker CLI có thể override user được khai trong image bằng `docker run --user ...`; Kubernetes có thể đặt `securityContext.runAsUser`. Người có quyền điều khiển đầy đủ rootful Docker daemon có thể tạo container với cấu hình quyền khác, dù image default là non-root. Vì vậy:

- **Image:** khai `USER` non-zero và đặt permission đúng từ build.
- **Admission/deployment:** yêu cầu non-root và cấm privileged/hostPath/host namespaces vượt chính sách; hạn quyền người có thể đổi PodSpec.
- **Runtime:** kiểm tra UID/GID, capabilities, mounts và namespace thực tế; không xem nhãn Dockerfile là đủ.

**Image non-root không đồng nghĩa rootless daemon.** Với Docker rootful, `dockerd` có thể vẫn chạy bằng host root. Rootless engine và Pod user namespace là cơ chế riêng, bổ sung một ranh giới UID mapping khác với `USER`.

## 4. Linux file ownership, permission bits và quyền đi qua thư mục

### 4.1. Cấu trúc kiểm soát DAC cơ bản

Một file Unix/Linux thông thường có **owner UID, owner GID và các bit quyền** dành cho owner (`u`), group (`g`) và others (`o`). Các ký hiệu `r`, `w`, `x` không hoàn toàn giống nhau giữa **file** và **directory**:

| Đối tượng | `r` | `w` | `x` |
| --- | --- | --- | --- |
| **File thường** | Đọc nội dung khi các điều kiện khác cho phép | Sửa nội dung file theo các kiểm tra còn lại | Thực thi file nếu format và môi trường cho phép |
| **Directory** | Liệt kê tên các entry trong thư mục | Tạo/xóa/đổi tên entry (thường cần **cả `w` và `x`** trên thư mục) | Đi qua/truy cập các entry bằng tên, xét tiếp quyền của entry |

Ví dụ:

```text
drwxr-xr-x  root root   /opt
drwxr-xr-x  root root   /opt/app
-r-xr-xr-x  root root   /opt/app/server
drwxr-x---  app  app    /var/lib/myapp
-rw-r-----  root app    /etc/myapp/config.yml
```

Các mode có thể viết theo bát phân: `0755` cho directory có owner ghi được và người khác đi qua/đọc được; `0555` cho binary chỉ đọc/chạy; `0750` cho state directory chỉ owner/group được vào theo các bit tương ứng; `0640` cho config chỉ owner đọc/ghi và group đọc. Mode **không thay thế ACL/SELinux/AppArmor** và không tự bảo vệ trước rootful daemon API.

**Điểm dễ nhầm:** file mode `0644` nhưng một thư mục cha thiếu quyền `x` cho process vẫn có thể **không mở được file**. Ngược lại, user có quyền ghi vào **thư mục cha** có thể đổi tên hoặc xóa entry trong các điều kiện cho phép, ngay cả khi không ghi nội dung file; vì vậy an toàn của code phụ thuộc cả **file lẫn thư mục chứa và đường dẫn cha**.

### 4.2. Permission của file không quyết định duy nhất khả năng ghi đè

Giả sử `/opt/app/server` có `0555` và owner `root:root`, nhưng `/opt/app` lại thuộc app và có mode `0775`. App có thể có quyền **đổi tên/xóa và thay entry** trong thư mục tùy sticky bit/ACL/LSM và điều kiện khác. Điều này làm suy yếu mục tiêu “code chỉ đọc” dù file binary tự thân không có bit `w`.

Do đó một baseline thường dùng là:

```text
/opt/app                 root:root    0755    # không writable bởi app
/opt/app/server          root:root    0555    # app đọc/chạy, không sửa
/etc/myapp               root:root    0755    # không writable bởi app
/etc/myapp/config.yml    root:root    0644    # không chứa secret
/var/lib/myapp           10001:10001 0750    # app ghi khi thật sự cần
```

Nếu config chứa secret, không áp `0644` công khai một cách máy móc: dùng **secret mount** và nhóm/quyền tối thiểu theo mô hình runtime, không bake secret vào layer. Nếu ứng dụng chỉ log ra stdout/stderr và không lưu dữ liệu tại filesystem, **có thể không cần tạo `/var/lib/myapp` writable nào cả**.

### 4.3. Quyền `setuid`, `setgid`, sticky bit và file capabilities

Ngoài `rwx`, Unix permissions có các mode đặc biệt. Chúng không nên được sao chép vô thức từ một base image hoặc tarball:

| Cơ chế | Ý nghĩa thường gặp | Câu hỏi review |
| --- | --- | --- |
| **setuid trên executable** | Có thể thay effective UID khi thực thi theo cơ chế kernel và các giới hạn liên quan | App thật sự cần binary setuid? Có thể xóa khỏi runtime image không? |
| **setgid trên executable/directory** | Với executable có thể ảnh hưởng effective GID; trên directory giúp các file mới kế thừa group tùy FS | Có phù hợp với vùng dữ liệu shared-group đã duyệt không? |
| **Sticky bit trên directory** | Ví dụ `/tmp` với mode `1777`, hạn việc xóa/đổi tên entry không thuộc sở hữu theo quy tắc kernel | Directory tạm dùng chung có sticky bit, quota và mount flags đúng không? |
| **Linux file capabilities** | Cho một executable quyền capability cụ thể theo chính sách kernel | Có cấp quyền kernel không cần thiết hoặc hoạt động khác khi `no_new_privs`/userns/LSM không? |

Không xóa hàng loạt các special bits khỏi system base image khi chưa hiểu ứng dụng/OS package cần gì; cũng không giữ mọi binary privileged “vì upstream đã có”. Chọn runtime image tối giản, review những executable có bit đặc biệt và giữ `allowPrivilegeEscalation: false`/capability drop khi phù hợp.

### 4.4. `umask` và quyền file được tạo tại runtime

`umask` ảnh hưởng những bit quyền **bị loại bỏ** khi ứng dụng tạo file/directory thông qua syscall. Ví dụ với `umask 0027`, một file xin tạo mode `0666` thường nhận mode `0640`, còn directory xin `0777` thường thành `0750` (trước các điều kiện ACL/FS khác). Tuy nhiên **không phải mọi ứng dụng đều dùng đúng những mode mặc định này**; ngôn ngữ/runtime có thể truyền mode cụ thể, `chmod` lại file hoặc áp ACL.

Không coi `umask` là cơ chế authorization cho container khác hoặc bảo vệ secret toàn diện. Khi một volume có nhiều process/user cùng viết, cần thống nhất **primary GID, supplemental groups, directory setgid/ACL và `umask`** theo chính sách, rồi thử read/write/cross-user behavior. `fsGroup` của Kubernetes không tự quyết định `umask` bên trong process.

### 4.5. Thử quyền đường dẫn bằng câu hỏi đúng

Khi gặp `Permission denied`, lần lượt hỏi:

1. UID, primary GID, supplementary groups **thực tế của process** là gì?
2. File thuộc owner nào, có ACL/xattrs/LSM label nào?
3. Tất cả thư mục cha có `x` không; thư mục chứa entry có `w`/`x` không?
4. File/path đến từ image layer, writable layer, bind mount, tmpfs, projected Secret hay PVC?
5. Mount có read-only, `noexec`, SELinux context, user namespace ID mapping hoặc storage restrictions không?
6. App đang cố **tạo file**, **sửa nội dung**, **rename**, **xóa entry**, **thực thi file**, hay **đọc secret**? Các quyền cần khác nhau.

Đây là bài kiểm tra **rủi ro truy cập thực tế**, không chỉ bài kiểm tra tên UID trong Dockerfile.

## 5. `WORKDIR`: xác định nơi thực thi, không tự cấp quyền sở hữu

### 5.1. `WORKDIR` ảnh hưởng điều gì?

`WORKDIR /opt/app` đặt thư mục làm việc cho các chỉ thị như `RUN`, `CMD`, `ENTRYPOINT`, `COPY`/`ADD` có đường dẫn tương đối, và có thể tạo directory nếu chưa tồn tại. Nhưng **tạo directory và đặt current working directory không phải yêu cầu chuyển ownership sang `USER`**, cũng không có nghĩa process được quyền ghi vào đó.

```dockerfile
FROM example/runtime:tag

# Directory có thể được tạo trong image bởi builder.
WORKDIR /opt/app
COPY ./build/server ./server
USER 10001:10001
ENTRYPOINT ["./server"]
```

Nếu `/opt/app` và `server` thuộc `root:root` với mode đọc/chạy thích hợp, app vẫn có thể chạy nhưng **không được ghi** file mới trong `/opt/app`. Đây thường là thiết kế tốt khi app chỉ thực thi binary. Nếu app bắt buộc viết relative path như `./logs` hoặc `./uploads`, app có thể lỗi. Cách giải quyết ưu tiên: **đổi ứng dụng sang đường dẫn state chuyên dụng** và tạo volume/folder có owner phù hợp, không đổi toàn bộ thư mục code thành writable.

### 5.2. Tránh `WORKDIR` tương đối không có chủ đích

Dockerfile cho phép nhiều lần `WORKDIR`; đường dẫn tương đối được resolve dựa trên `WORKDIR` hiện tại và có thể kế thừa một giá trị từ base image. Ví dụ:

```dockerfile
FROM example/base:tag
WORKDIR /opt/app
WORKDIR cache
# Current working directory giờ là /opt/app/cache, không phải /cache.
```

Thực hành tốt là dùng **đường dẫn tuyệt đối** trong stage runtime, ví dụ `/opt/app` hoặc `/srv/app`, và kiểm tra `Config.WorkingDir` của final image. Nếu một base image thay `WORKDIR` mặc định, Dockerfile không đặt rõ giá trị có thể khiến relative paths thay đổi sau nâng base image. Đối với Dockerfile multi-stage, kiểm tra **mỗi stage** vì `FROM` khởi đầu stage mới với metadata riêng của base stage ấy.

### 5.3. `WORKDIR` không phải vùng dữ liệu runtime

Tách ba vai trò:

| Path | Mục đích | Cách cấp quyền khuyến nghị |
| --- | --- | --- |
| `/opt/app` | Code/binary/template đã build | Owner root, read/execute cần thiết, không writable bởi app |
| `/etc/myapp` | Config tĩnh không chứa secret hoặc đường tham chiếu config | Read-only cho app; secrets được mount riêng theo policy |
| `/var/lib/myapp` hoặc `/data` | State cần bền vững nếu ứng dụng có | Volume riêng, owner/ACL đúng runtime UID/GID, quota và backup |
| `/tmp` hoặc `/run/myapp` | File tạm, socket/PID file hoặc runtime scratch | Tmpfs/`emptyDir`/volume có scope hẹp, giới hạn dung lượng, mount flags khi phù hợp |
| stdout/stderr | Logs ứng dụng | Ưu tiên stream log, không cần thư mục log writable trong image |

Không phải ứng dụng nào cũng cần tất cả path. Khi chạy rootfs read-only, runtime có thể cung cấp `/tmp`, `/run` hoặc một path khác dưới dạng tmpfs/volume, nhưng phải test nếu ứng dụng cần. Một số thư viện ghi cache vào **`$HOME`** hoặc relative working directory dù app chính không làm vậy; phải kiểm tra luồng khởi tạo và các tác vụ hiếm.

### 5.4. `HOME` không đồng nghĩa `WORKDIR`

`HOME` là biến môi trường hoặc thuộc tính trong user database; `WORKDIR` là thư mục hiện tại của process. Một số thư viện/CLI tìm cache, credential hoặc config theo `$HOME`, trong khi đường dẫn tương đối dựa vào `WORKDIR`. Một image có `USER 10001` nhưng `HOME=/root` hoặc một home directory không tồn tại có thể gây lỗi khó hiểu.

Không nên sửa bằng cách mở quyền `/root` cho app. Có thể tạo **home không chứa secret** dành riêng cho user ứng dụng và bảo đảm permission đúng, hoặc cấu hình cache/runtime path tường minh. Chọn path và mode theo nhu cầu thật của ứng dụng; đừng copy nguyên home của root hoặc developer vào image.

## 6. Quyền sở hữu file giữa các layer: `COPY`, `ADD`, `RUN` và multi-stage

### 6.1. `COPY` không mặc định dùng owner của `USER`

Trong các build Linux thông thường, file/directory được tạo bởi `COPY` từ build context sẽ có UID/GID mặc định **0:0** nếu không khai `--chown`, dù một số thao tác runtime `RUN` đã chuyển sang non-root. Đây là khác biệt quan trọng giữa **metadata do builder tạo** và **UID của process đang chạy**.

```dockerfile
FROM example/runtime:tag
WORKDIR /opt/app
USER 10001:10001
COPY ./app ./app
# Không suy rằng /opt/app/app thuộc 10001:10001 chỉ vì USER vừa được đặt.
```

Muốn đặt owner khi copy, dùng `COPY --chown=<uid>:<gid>`:

```dockerfile
FROM example/runtime:tag
WORKDIR /opt/app

# Code chỉ cần được app đọc/chạy: có thể giữ root ownership.
COPY --chown=0:0 --chmod=0555 ./build/server ./server

# Nếu một file/directory nhất định bắt buộc do app sở hữu, cấp riêng.
COPY --chown=10001:10001 --chmod=0640 ./sample-data.json /var/lib/myapp/sample-data.json

USER 10001:10001
ENTRYPOINT ["/opt/app/server"]
```

**Lưu ý của ví dụ:** Các path nguồn, image và cấu trúc app là giả định; thư mục đích cần tồn tại với permission phù hợp và nội dung `sample-data.json` không được chứa secret. Flag `--chmod` được hỗ trợ theo syntax/frontend Dockerfile và builder tương ứng; cần kiểm tra BuildKit/Dockerfile frontend thực tế. Không sao chép ví dụ thành Dockerfile production chưa kiểm thử.

### 6.2. Khi nào nên dùng `--chown`, khi nào không?

| Tài sản | Owner/runtime policy thường phù hợp | Lý do |
| --- | --- | --- |
| Binary và script bất biến | Root-owned, `0555`/`0755` hoặc `0644` tùy loại | Giảm khả năng app sửa code ngay trong container |
| Config tĩnh không chứa secret | Root-owned, read-only cho process được phép | Tránh RCE sửa config rồi thay hành vi app |
| Data/working state buộc phải ghi | App UID/GID hoặc group thích hợp theo volume/FS | Cho đúng thao tác, không mở quyền toàn filesystem |
| Runtime cache | App owner và mode hẹp, thường đi qua tmpfs/volume | Không làm code directory writable |
| Shared group data | Owner/group, setgid/ACL/umask theo policy | Cho các process được duyệt cùng truy cập mà không dùng `777` |
| Secret | Không bake vào image; mount do secret system quản lý | Giảm nguy cơ lộ qua layer, registry, cache và build logs |

Quy tắc **“`COPY --chown` tất cả về app user” không phải hardening tối ưu**. Nó có thể là giải pháp thực tế cho một số image/framework cần ghi, nhưng nên hỏi vì sao code cần writable. Với ứng dụng chỉ đọc code, **root-owned read-only code và app-owned state** tạo ranh giới hữu ích hơn.

### 6.3. `RUN chown` ảnh hưởng layer và kích thước image

Sử dụng `RUN chown -R 10001:10001 /opt/app` ở cuối build có thể làm thay đổi metadata của rất nhiều file và ảnh hưởng kích thước/layer behavior theo filesystem/builder. Với multi-stage, thay đổi owner ngay tại bước `COPY --chown` thường giúp tránh một số thao tác sửa hàng loạt. Một số lệnh `RUN` được phép ở build stage dưới root rồi kết quả runtime stage chỉ chứa artefact cần thiết.

Không `chown -R` vào **volume production lúc ứng dụng startup** như một cách sửa permission chung: startup bị chậm, có thể gây race trên volume dùng chung, quyền không hợp lệ hoặc làm hỏng dữ liệu của workload khác. Tốt hơn là **chuẩn bị volume bằng cơ chế provisioning/CSI/ACL đúng**, sử dụng `fsGroup` khi volume driver hỗ trợ và thử trên dữ liệu giả.

### 6.4. `ADD` và archive extraction cần review thêm

`ADD` có hành vi bổ sung so với `COPY`, ví dụ xử lý một số loại archive local theo semantics Dockerfile và source forms. Khi unpack archive/tar hoặc copy artefact từ stage khác, **metadata file (owner, mode, symlink, hardlink)** cần được kiểm tra. Không giả định mọi file trong archive đều có mode an toàn hoặc `ADD` sẽ tự chuẩn hóa quyền theo `USER`.

Ưu tiên `COPY` cho file/artefact thông thường; khi thực sự cần extract, xác minh đường dẫn, owner, file modes, links, special bits và nội dung không vượt phạm vi mong đợi. **Đừng lấy tarball không tin cậy rồi chấp nhận nguyên file capabilities/setuid hoặc symlink bất thường vào final runtime image** mà không kiểm soát.

### 6.5. Quyền từ base image và các stage có thể bị kế thừa

`FROM` có thể mang theo `USER`, `WORKDIR`, `ENV`, filesystem layout và entrypoint có sẵn của base image. Một base image `:nonroot` có thể đã đặt UID khác 0; một base image thông thường có thể mặc định root. **Mỗi lần nâng base image** cần kiểm tra lại final image config, file ownership và behavior, không chỉ tin tên tag hoặc README.

Với multi-stage:

- Build stage có thể dùng root để cài package/build dependencies nếu được phép trong builder cô lập.
- Final stage nên chỉ chứa artefact runtime cần thiết, owner/mode an toàn, `USER` tường minh hoặc default non-root được xác minh.
- `COPY --from=<stage>` sao chép file nhưng **không mặc định làm file mang UID của process final stage**; dùng `--chown` hoặc kiểm chứng owner.
- `USER` ở build stage **không tự chuyển** sang final stage nếu final `FROM` là base image khác.
- Build-time secrets phải dùng cơ chế secret mount/secret manager phù hợp; **không dùng `ARG`, `ENV` hoặc `COPY` để nhúng private key** vào layer rồi xóa ở bước sau.

### 6.6. `--chown` bằng tên phụ thuộc user database trong image

`COPY --chown=app:app` đòi builder resolve tên user/group trong môi trường image như được hỗ trợ; với image `scratch` hoặc distroless không có `/etc/passwd` phù hợp, lệnh có thể lỗi. Dùng **numeric `--chown=10001:10001`** giúp tránh phụ thuộc lookup tên trong image. Tương tự, `USER app` có thể khó dùng với runtime image tối giản nếu user record không được cung cấp.

Không dùng numeric IDs tùy tiện: team cần quy ước, file ownership phù hợp, kiểm tra khi chạy với Kubernetes/host volume và chủ động xét các nền tảng có **random UID** hoặc user namespace mapping.

## 7. Thiết kế mẫu 1: multi-stage Go với runtime non-root và code bất biến

### 7.1. Yêu cầu chức năng

Giả sử `catalog-api` được build thành một binary Go tĩnh, lắng nghe cổng 8080, không cần ghi code hoặc filesystem root, chỉ dùng stdout/stderr để log. Runtime sẽ cung cấp một vùng `/tmp` nếu có tác vụ cần file tạm. Image nên đạt:

- Final stage **không chứa compiler, package manager hoặc shell không cần thiết**.
- Binary có owner không phải app và không writable đối với app.
- `WORKDIR` là đường dẫn tuyệt đối dễ dự đoán.
- `USER` là UID/GID khác 0; ứng dụng không bind cổng thấp.
- Image không chứa signing key, registry token hay secret build.

### 7.2. Dockerfile minh họa

```dockerfile
# syntax=docker/dockerfile:1

# Phiên bản/tên image chỉ minh họa: trong CI cần pin digest đã được duyệt.
FROM golang:1.24-alpine AS build
WORKDIR /src

# Tách go.mod/go.sum nhằm tận dụng build cache khi hợp lý.
COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build \
    -trimpath -ldflags="-s -w" -o /out/catalog-api ./cmd/catalog-api

# Runtime tối giản có user non-root có sẵn; phải kiểm tra metadata thật.
FROM gcr.io/distroless/static-debian12:nonroot AS runtime
WORKDIR /opt/app

# Đặt code do root sở hữu và chỉ được đọc/chạy.
COPY --from=build --chown=0:0 --chmod=0555 \
    /out/catalog-api /opt/app/catalog-api

USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/opt/app/catalog-api"]
```

Đây là **mẫu cần điều chỉnh**, không phải artefact đã build ở bài học này. Nó giả định repository có `go.mod`, `go.sum`, `./cmd/catalog-api`; module dùng các dependency tương thích `CGO_ENABLED=0`; binary chạy trên nền Linux/kiến trúc mục tiêu và không cần dynamic libraries từ builder. Hãy pin cả builder và runtime base image theo **digest** trong build thực tế, review architecture/CGO và kiểm thử kết nối TLS/certificate trust đúng môi trường.

**Tại sao owner binary là `0:0` mà runtime user là `65532:65532`?** Process non-root chỉ cần **đọc/chạy** binary. Khi owner/rootFS không cho phép non-root sửa binary, một lỗi RCE không thể đơn giản ghi đè file code trong image layer (dù vẫn có nhiều đường tấn công khác). Ngược lại, `COPY --chown=65532:65532` cho mọi file code có thể cấp **quyền sở hữu** mà ứng dụng không cần; điều này chỉ trở thành quyền ghi khi permission bits/ACL hoặc cấu hình directory cũng cho phép. Mô hình tốt hơn là hạn cả owner lẫn mode.

**Đừng nhầm `EXPOSE 8080` với mở port mạng:** `EXPOSE` là metadata/documentation cho image; ingress và publish port được runtime/Pod/Service/proxy quyết định. Dù dùng 8080, vẫn cần auth/TLS/network policy riêng.

### 7.3. Kiểm tra permission sau build

Một image distroless không có shell hay `ls`, nên lệnh `docker run image sh -c 'ls -l /opt/app'` sẽ **không hoạt động**. Có thể kiểm tra từ **build stage/harness tin cậy** bằng một job kiểm thử filesystem metadata, `docker image inspect` cho cấu hình và test ứng dụng qua API. Nếu dùng một image debug riêng, tránh đưa shell và quyền debug không cần thiết vào final image chỉ để test dễ hơn.

Ví dụ kiểm tra image config:

```bash
# Thay image bằng ref digest/tag do CI vừa build trong môi trường lab.
docker image inspect catalog-api:lab \
  --format 'User={{.Config.User}} Workdir={{.Config.WorkingDir}}'

# Test app bình thường với rootfs read-only và tmpfs được giới hạn.
# Thực hiện trên daemon/lab được ủy quyền, dùng cổng loopback.
docker run --rm --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  --cap-drop ALL --security-opt no-new-privileges:true \
  -p 127.0.0.1:8080:8080 catalog-api:lab
```

Đầu ra inspect cho biết **image default**, không bảo đảm không có runtime override. Phép thử chạy app phải bao phủ health check, xử lý request, signal/shutdown và hành vi ghi temp. `--read-only` làm root filesystem read-only nhưng **tmpfs vẫn writable**, nên phải quản lý giới hạn dung lượng và quyền riêng. Rootless daemon là cơ chế khác, không được chứng minh chỉ bởi `--cap-drop ALL` hay `USER`.

### 7.4. Nếu ứng dụng cần ghi dữ liệu bền vững?

Không biến `/opt/app` thành writable. Đổi ứng dụng sử dụng `/var/lib/catalog` hoặc `/data`, sau đó **cấp volume riêng** tại runtime. Kiểm tra owner/GID và backup/restore theo volume driver. Trường hợp cần state trong image path cụ thể phải được phân tích: có thể cấu hình biến môi trường trỏ sang volume, chuẩn bị volume qua orchestration, hoặc dùng app-specific path có owner hẹp.

## 8. Thiết kế mẫu 2: Python runtime có home và state directory riêng

Không phải mọi ứng dụng có thể trở thành một binary tĩnh. Python, Node.js hoặc JVM có thể dùng thư viện, cache, temp files, home directory, dynamic linking hay JVM heap dumps theo đường chạy hiếm. Vì vậy cần **thiết kế writable paths có chủ đích**, thay vì dùng root để cho thư viện ghi mọi nơi.

### 8.1. Dockerfile minh họa

Giả sử repository có `requirements.txt` được quản lý/lock và package `src/myapp` có `__main__.py` để chạy `python -m myapp`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim AS runtime

# Các lệnh tạo group/user thực hiện ở build stage với quyền build cần thiết.
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 \
         --home-dir /home/app --create-home \
         --shell /usr/sbin/nologin app \
    && install -d -o 10001 -g 10001 -m 0750 /var/lib/myapp \
    && install -d -o 10001 -g 10001 -m 0750 /home/app/.cache

ENV HOME=/home/app \
    PYTHONPATH=/opt/app \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /opt/app

# Dependency phải được pin, quét và kiểm tra supply chain theo CI policy.
COPY --chown=0:0 --chmod=0644 requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Source là code read-only; không chuyển cả code directory thành app-owned.
COPY --chown=0:0 src/ /opt/app/
RUN find /opt/app -type d -exec chmod 0755 {} + \
    && find /opt/app -type f -exec chmod 0644 {} +

USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "myapp"]
```

**Giới hạn của mẫu:** `python:3.13-slim` là ví dụ tag; build production phải chọn bản được hỗ trợ và pin digest. Cần dùng lock/hashes và quy trình quản trị dependency tương ứng, kiểm tra private package credentials không nằm trong layer, review license/SBOM và thử mọi import/extension có thể cần hệ thống libraries. Mẫu đặt source `.py` mode `0644`, phù hợp khi chạy **thông qua Python module**, nhưng **không phù hợp** với script được gọi trực tiếp bằng executable bit; nếu cần shell/script chạy trực tiếp, phải giữ mode `0555`/`0755` đúng file.

Một số Python libraries có thể cần ghi cache/temp khác ngoài `/home/app/.cache` hoặc `/var/lib/myapp`; cần profiling chức năng thật. `PYTHONDONTWRITEBYTECODE=1` hạn chế `__pycache__` từ interpreter ở luồng bình thường nhưng **không** cấm mọi thư viện ghi file. Runtime rootfs read-only cần cung cấp tmpfs/volume cho path thực sự cần và kiểm chứng.

### 8.2. Khi tạo user trong image, điều gì quan trọng?

| Quyết định | Lý do | Lưu ý |
| --- | --- | --- |
| Tạo group và user với UID/GID **cố định** | Dễ kiểm tra permission và group ownership | Có thể xung đột với runtime random UID/userns mapping trong một số platform |
| Home `/home/app` tồn tại, mode hẹp | Thư viện có chỗ chứa cache đã được review | Không copy `.ssh`, `.docker` hoặc credentials vào home |
| Code nằm `/opt/app`, root-owned | App không cần sửa code | Cần bảo đảm thư mục cha không writable bởi app |
| State nằm `/var/lib/myapp`, app-owned | Cho phép ghi đúng vùng | Nếu runtime mount volume chồng lên path, **owner của volume mới quyết định** |
| `USER 10001:10001` là chỉ thị cuối gần runtime | Tránh final image mặc định root | Admission vẫn phải kiểm tra runtime override/Pod `runAsUser` |

### 8.3. Khi nào không nên tạo user account trong image?

Một số image distroless hoặc môi trường chạy **UID ngẫu nhiên** không yêu cầu một entry `/etc/passwd` giống runtime thông thường. Numeric `USER` vẫn có thể chạy, nhưng thư viện cần username/home lookup phải được kiểm tra. Một số nền tảng container orchestration chọn runtime UID không cố định để cô lập tenant; khi đó image cứng hóa `/data` chỉ cho UID 10001 viết có thể không tương thích.

Phương án tương thích thường dựa trên **group permission phù hợp, runtime volume ownership, path không hard-code UID**, và test với UID được cấp trong môi trường đích. Không phản ứng bằng `chmod 777` cho tất cả thư mục: cần làm rõ security policy và dữ liệu nào thật sự phải writable.

## 9. Quyền file trong image thay đổi thế nào khi chạy volume?

### 9.1. Bind mount hoặc volume có thể che nội dung image

Khi runtime mount một volume vào `/var/lib/myapp`, **đối tượng filesystem nhìn thấy tại path đó được quyết định bởi mount**, không đơn thuần bởi owner/mode của directory đã có trong image. Với bind mount, host file owner/ACL/LSM và ID mapping là đặc biệt quan trọng. Với Docker-managed volume, hành vi khởi tạo/sao chép dữ liệu lần đầu có thể khác theo loại volume và cấu hình; phải test thay vì giả định image `chown` luôn thắng.

```mermaid
flowchart LR
    IMG[Image: /data owner 10001, mode 0750] --> CONT[Container filesystem]
    VOL[Runtime volume: owner/mode/ACL riêng] -->|mount lên /data| CONT
    CONT --> PROC[Process chạy UID/GID thực tế]
    PROC --> CHECK[DAC + ACL + LSM + namespace mapping]
    CHECK --> RESULT[Read/write success hoặc EPERM/EACCES/EROFS]
```

**Ví dụ:** Dockerfile tạo `/data` owner 10001 và mode `0750`; Kubernetes mount PVC tại `/data` với files owner UID 0, mode `0700`. Process `runAsUser: 10001` có thể không đọc/ghi được. Không chữa bằng cách sửa Dockerfile rồi rebuild trong khi volume **đang che path** đó. Hãy kiểm tra driver, `fsGroup` support, node ACL, storage ownership và migration plan.

### 9.2. Volume được quản lý và bind mount không tương đương

| Loại filesystem/mount | Nguồn quyền chủ yếu | Điều cần test |
| --- | --- | --- |
| Image layer không bị mount che | Image file owner/mode và runtime rootfs policy | UID app đọc/chạy code, không ghi code nếu không cần |
| Docker named volume | Volume metadata và behavior của Docker volume driver | Lần đầu init, volume reuse, user mapping, backup/restore |
| Host bind mount | Host UID/GID/ACL/LSM, mount flags, user namespaces | Permission, data protection, không cho app sửa host config |
| Kubernetes `emptyDir` | Volume do kubelet cấp, Pod securityContext và driver behavior | Owner/group/mode, temp cleanup, `sizeLimit`, cgroup/disk pressure |
| Kubernetes PVC/CSI volume | Filesystem/CSI plugin, ownership policy, access modes và ID mapping | `fsGroup` support, multi-node/ReadWriteMany, migration/restore |
| ConfigMap/Secret/projected volume | Kubelet projection và mode policy, thường là read-only | File readable bởi intended UID/group, secret không bị tiết lộ ngoài scope |
| Tmpfs | Mount mode, size/quota, owner và options | App ghi đúng chỗ, không gây cạn memory, noexec nếu tương thích |

### 9.3. `VOLUME` trong Dockerfile có phù hợp không?

Chỉ thị `VOLUME` khai một mount point dự kiến ở runtime, nhưng **không thay thế việc orchestration cấp volume với quyền, quota, backup và retention phù hợp**. Với Docker, volume ẩn danh có thể được tạo theo cách chạy container, gây ngạc nhiên khi data root hoặc mount content không giống image. Nếu image được dùng qua nhiều platform, đôi khi nên **tài liệu hóa writable paths** và để deployment quyết định volume thay vì cứng hóa `VOLUME` mà không có mục đích rõ.

Không dựa vào `VOLUME /data` để cho rằng dữ liệu đã bền vững/được backup, hay rằng ownership của volume luôn là UID mà Dockerfile đã `chown`. Cần có test tạo container mới, restart, recreate, migration và restore.

### 9.4. `/tmp`, `/run`, cache và logs dưới root filesystem read-only

Khi chạy `--read-only` hoặc `readOnlyRootFilesystem: true`, app vẫn có thể cần writable runtime directories. Một số ngôn ngữ thư viện tạo temp files, Unix sockets, PID files, JIT caches, TLS session state hoặc heap dumps. Cần liệt kê từng path theo **mục đích và thời gian sống**:

- **Ephemeral:** `/tmp` hoặc `/run` được mount tmpfs/`emptyDir` có size limit, bảo vệ phù hợp, xóa khi Pod/container mất.
- **Persistent:** file data ở PVC/managed volume, có backup, encryption, ownership, quota.
- **Observability:** log ra stdout/stderr khi có thể, không mở writable `/var/log` chỉ để log collector đọc.
- **Sensitive:** secrets không được ghi xuống cache/temp không mã hóa nếu ứng dụng có thể tránh; dùng secret manager và hạn thời gian tồn tại.

**Read-only rootfs không phải read-only workload**: những volume đã mount writable vẫn writable. Kiểm thử negative “không sửa được `/opt/app/server`” và positive “ghi được `/tmp`” phải được thực hiện riêng.

### 9.5. Khi cần nhiều process cùng truy cập một volume

Trong một Pod có app, sidecar hoặc init container, mỗi container có thể chạy UID/GID riêng. Chia sẻ volume cần thiết kế **group access/ACL** đủ hẹp: có thể sử dụng `fsGroup` ở cấp Pod nếu storage hỗ trợ, primary/supplemental group cần thiết và `umask` phù hợp. Nhưng `fsGroup` không thay đổi quyền của mọi filesystem/CSI driver theo cùng cách và không chứng minh dữ liệu cross-tenant an toàn.

Không đặt tất cả process cùng UID 0 hoặc dùng `chmod 777` để cho dễ chạy. Nếu hai container không cần sửa dữ liệu của nhau, cân nhắc volume riêng hoặc mount read-only một phía.

## 10. Áp dụng vào Kubernetes: securityContext không thể thay một image thiết kế sai

### 10.1. Quyền ở cấp image, Pod và container

Kubernetes cho phép đặt `securityContext` ở **cấp Pod** và **cấp container**. Các trường như `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup`, seccomp và `readOnlyRootFilesystem` có mục đích khác nhau. Một cấu hình runtime đúng có thể hạn quyền process, nhưng **không tự sửa ownership của binary/config đã bake** hoặc các volume được mount.

| Trường | Vai trò | Không bảo đảm |
| --- | --- | --- |
| Image `USER 10001:10001` | Default UID/GID khi chạy image | Không ngăn Pod/container override hoặc rootful daemon client chọn user khác |
| `securityContext.runAsNonRoot: true` | Yêu cầu process container không chạy root theo cơ chế runtime/admission hỗ trợ | Không bắt image tự sửa permission; với user name không thể xác định numeric UID có thể cần khai UID rõ |
| `runAsUser` / `runAsGroup` | Chọn process UID và primary GID tại runtime | Không tự `chown` mọi file trong image/volume |
| `fsGroup` | Đặt group liên quan volume access và một số group membership theo Kubernetes/runtime | Không phải cơ chế universal `chmod/chown` cho tất cả volume/CSI/host files |
| `fsGroupChangePolicy` | Điều khiển một số hành vi thay đổi ownership khi mount volume được hỗ trợ | Không thay mọi backend volume hoặc sửa file từng thư mục image |
| `readOnlyRootFilesystem: true` | Làm root filesystem của container read-only | Không chặn ghi vào tmpfs/`emptyDir`/PVC mount writable |
| `allowPrivilegeEscalation: false` | Yêu cầu ngăn một số đường tăng đặc quyền process | Không làm file owner/mount/credential tự hẹp; kiểm tra tương tác với privileged/capabilities |
| `capabilities.drop: [ALL]` | Loại bỏ các Linux capabilities mặc định cho container theo runtime | Không làm UID non-root tự có quyền read/write host files |
| `seccompProfile: RuntimeDefault` | Chọn bộ lọc syscall mặc định của runtime | Không thay DAC/ACL, code integrity, RBAC hay secrets policy |

**Lưu ý về Pod Security Standards:** Mức `Restricted` có yêu cầu liên quan non-root, seccomp, privilege escalation và capabilities theo phiên bản Kubernetes, nhưng **không mặc định yêu cầu `readOnlyRootFilesystem: true` hoặc bảo đảm `WORKDIR`/file permissions của image an toàn**. Cần bổ sung image policy/CI verification và runtime tests.

### 10.2. Manifest Deployment ví dụ theo baseline hạn quyền

Giả sử `catalog-api` từ mẫu Go chỉ cần port 8080 và ghi file tạm trong `/tmp`; không cần Kubernetes API token, không dùng host mounts hoặc device. Một Deployment tham khảo:

```yaml
# Manifest MINH HỌA; pin image digest thật và điều chỉnh probe theo ứng dụng.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: security-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      automountServiceAccountToken: false
      hostPID: false
      hostIPC: false
      hostNetwork: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/catalog/api@sha256:REPLACE_WITH_VALID_DIGEST
          workingDir: /opt/app
          ports:
            - containerPort: 8080
              name: http
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 32Mi
```

**Giải thích giới hạn:** `REPLACE_WITH_VALID_DIGEST` chưa phải digest hợp lệ; `security-lab` phải tồn tại với namespace policy thích hợp; cần Service, probes, logging, traffic policy và image pull credentials theo kiến trúc thật. `emptyDir.sizeLimit` **không tự là một quota cứng giống nhau trên mọi backing medium/cluster**; cần theo dõi node ephemeral storage và kiểm chứng enforcement. Volume này không chứa dữ liệu cần bền vững.

Trong trường hợp ứng dụng cần một PVC ở `/var/lib/myapp`, phải **kiểm tra file owner/permissions của PVC thật** và chỉ bổ sung `fsGroup` khi volume/CSI hỗ trợ và semantics phù hợp. Không đặt `fsGroup: 65532` rồi kết luận mọi PVC sẽ writable; không dùng root init container `chown -R` trên production volume làm mặc định.

### 10.3. Ví dụ volume data và `fsGroup`

Giả sử một Pod khác có app UID/GID 10001 và cần ghi vào `/data`:

```yaml
# Trích đoạn THAM KHẢO của Pod spec; không phải manifest đầy đủ.
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    fsGroupChangePolicy: OnRootMismatch
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: registry.example.com/writer/app@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: approved-data-pvc
```

`fsGroup` không thay UID của process; nó hỗ trợ một số cơ chế truy cập theo group và volume ownership. Với CSI driver hỗ trợ ủy quyền `fsGroup` hoặc loại volume đặc thù, hành vi có thể khác và `fsGroupChangePolicy` có thể không có hiệu lực như kỳ vọng. **Hãy xác minh trực tiếp trên PVC, dùng dữ liệu giả và chú ý tác động thời gian mount với volume lớn.**

### 10.4. UID được chọn ngẫu nhiên bởi platform

Một số môi trường áp dụng chính sách chạy UID không cố định hoặc phân bổ range UID cho namespace. Image cần tránh giả định `USER 10001` đồng nghĩa `/data` sẽ do đúng 10001 sở hữu ở runtime. Tại đây có hai yêu cầu cần cân bằng:

- **App phải chịu được một UID ngoài cấu hình build** khi chính sách platform yêu cầu, có home/cache/volume permissions phù hợp và không cần ghi thư mục code.
- **Không mở quyền chung quá rộng** chỉ để mọi UID có thể ghi: tách writable path, dùng group/ACL/volume provisioner được quản lý và test trên platform mục tiêu.

Không thể giải quyết bài toán bằng cách đặt image `USER root` rồi hy vọng admission override sang user khác; dễ làm lỗi startup ở môi trường khác hoặc nới quyền ngoài kiểm soát. Tốt hơn là công bố **runtime UID/group compatibility contract** của image và có test trên các môi trường dự kiến.

### 10.5. `runAsNonRoot` và image `USER` dạng tên

Khi image ghi `USER app` nhưng không có numeric UID tường minh, một số đường xác minh non-root ở runtime/Kubernetes có thể không xác định được user name tương ứng; Pod có thể không khởi động theo chính sách. Khai `runAsUser` là một cách xác định UID thực tế nếu tương thích với image và filesystem. **Đừng thay bằng `runAsNonRoot: false` chỉ để qua admission**; cần sửa metadata image hoặc chính sách UID một cách có chủ đích.

### 10.6. Pod nhiều container hoặc init containers

Một Pod có thể chứa **init containers, sidecars và containers chính**, mỗi container có image user/workingDir riêng. Nếu một init container chạy root để `chown` volume, rủi ro cần review là quyền UID/capabilities/host volume của **init container**, không được bỏ qua vì main app chạy non-root. Đánh giá cả các image sidecar log agent, proxy và batch worker, kể cả khi workload Deployment/Pod được khai `runAsNonRoot` ở cấp Pod.

Hạn chế quyền của init container theo nhu cầu; ưu tiên volume provisioning/CSI thay việc sửa owner hàng loạt. `fsGroup`/group access có thể giúp, nhưng **phải thử behavior** khi init và main container đọc/ghi chung. Nếu sidecar cần đọc log, có thể dùng stdout/stderr hoặc volume đọc hẹp thay vì share cả filesystem writable.

## 11. Build context, layer hygiene và rủi ro file metadata từ nguồn không tin cậy

### 11.1. `COPY . .` có thể đưa file không mong muốn vào image

`COPY . .` tiện lợi nhưng có thể đưa vào runtime image những artefact **không cần cho ứng dụng**: `.git`, `.env`, cache dependency, SSH keys, local config, test fixtures chứa dữ liệu thật hoặc script debug. Kể cả khi runtime user non-root, file nào được copy với quyền đọc thích hợp vẫn có thể bị actor RCE truy cập. Nếu secret đã vào layer build, xóa ở layer sau không bảo đảm loại bỏ dấu vết khỏi lịch sử/layer cache theo chuỗi build và artefact lưu trữ.

Kiểm soát:

1. Dùng `.dockerignore` (được quản trị trong repository) và **COPY allowlist theo path** ở các stage cần thiết.
2. Tách build-time secrets bằng cơ chế secret mount phù hợp (ví dụ BuildKit secrets) thay vì `ARG`, `ENV` hoặc `COPY` file key.
3. Chỉ copy output từ build stage tin cậy sang final stage; tránh mang theo compiler, package cache hoặc debug tools không cần.
4. Kiểm tra file metadata trong final image theo path: owner, mode, executable bit, special bits, symlink, hardlink và xattrs khi phù hợp.
5. Gắn image digest với kết quả scan/SBOM/provenance, review khi dependency/base image và build context thay đổi.

Ví dụ `.dockerignore` nên loại `.git`, local secrets, caches và output test; cụ thể phải dựa vào source tree được giao cho pipeline. Vì bài học này chỉ được ghi đúng Markdown, **không tạo file `.dockerignore` thật**. Nội dung tham khảo:

```dockerignore
.git
.env
.env.*
**/.ssh
**/.docker
**/__pycache__
**/.pytest_cache
node_modules
*.pem
*.key
```

Đây là mẫu **không đủ cho mọi repository**: một số `.pem` có thể là CA certificate công khai cần dùng, còn secret có thể mang extension khác. Hơn nữa, `.dockerignore` không thay thế secret scanning, CI credential scoping hoặc review `COPY` rõ ràng.

### 11.2. Symlink và archive metadata không được xem là dữ liệu vô hại

Một symlink trong image có thể làm đường dẫn app mở/ghi trỏ sang vùng ngoài dự kiến **bên trong filesystem container hoặc mount**. Nếu writable directory chứa symlink do attacker kiểm soát, việc app ghi bằng đường dẫn cố định có thể bị hướng tới một file khác mà process có quyền thao tác, tùy cách app mở file và filesystem semantics. Đây là vấn đề **ứng dụng xử lý đường dẫn và DAC**, không chỉ quyền `USER`.

Đối với archive được giải nén khi build hoặc runtime, cần đánh giá path traversal, unexpected symlinks/hardlinks và permission bits. Dùng công cụ giải nén được quản trị, kiểm tra cây file kết quả và tránh cấp quyền thực thi/setuid không cần thiết. Không suy rằng `COPY --chown` một thư mục đủ loại bỏ mọi đường dẫn/capability rủi ro do nội dung bên trong tạo ra.

### 11.3. Binary/script có setuid hoặc file capabilities

Image tối giản giúp giảm số binary có các bit đặc biệt. Một executable có setuid/setgid hay capability không cần thiết có thể tạo đường tăng quyền trong những cấu hình cho phép; ảnh hưởng phụ thuộc `no_new_privs`, user namespace, runtime capabilities, LSM và mount options. Cần loại khỏi final image nếu không dùng, thay vì chỉ đổi `USER` non-root.

Không để tập lệnh khởi động tự chạy `sudo`, `su` hoặc utility cần root không có lý do: nó có thể làm app crash khi đã hạ quyền, hoặc khuyến khích người vận hành nới permission/privilege để startup thành công. Kiến trúc tốt là **mọi thao tác cần quyền build/host được xử lý trước khi runtime process bắt đầu**, hoặc qua một dịch vụ riêng có quyền được duyệt.

### 11.4. Cấu hình image được ký vẫn có thể không đáp ứng least privilege

Signature/provenance xác nhận artefact và nguồn phát hành theo trust policy, **không tự xác nhận `USER`, `WORKDIR`, file modes hoặc writable mounts là an toàn**. Cần cả hai loại kiểm tra: provenance và runtime permission tests. Nếu một bản release đổi `WORKDIR` về `/` hoặc đổi `USER` sang UID 0, phải kích hoạt CI/release policy gate ngay cả khi image được build/ký bởi hệ thống tin cậy.

## 12. Kiểm chứng image: metadata, process identity và quyền filesystem hiệu dụng

### 12.1. Ba nhóm bằng chứng không thay thế nhau

| Nhóm bằng chứng | Cần đo gì? | Có thể kết luận | Không thể tự kết luận |
| --- | --- | --- | --- |
| **Static / image config** | `Config.User`, `Config.WorkingDir`, entrypoint, image digest, file layer owner/mode | Image khai default user/workdir và filesystem phù hợp bản build | Runtime đã giữ default hoặc volume owner giống image |
| **Runtime process** | UID, primary GID, supplementary groups, capabilities, process working directory | Process thực sự chạy với danh tính nào tại thời điểm kiểm tra | Toàn bộ filesystem không có đường writable ngoài phạm vi |
| **Filesystem positive/negative** | Đọc/chạy code, ghi `/tmp`/`/data`, không sửa code/config hoặc host file ngoài quyền | Ranh giới cụ thể **đã được thử** cho workload/mount đó | Mọi đường hiếm đều an toàn hoặc không có kernel vulnerability |

Một pipeline đạt chỉ khi **các phép thử liên quan đến yêu cầu đã được thực hiện**, có image digest, runtime/kernel/node group và expected/observed. Metadata `USER 10001` hoặc `WORKDIR /opt/app` **không phải bằng chứng file/volume đã được cấp quyền đúng**.

### 12.2. Kiểm tra image metadata không chạy container

Ví dụ các lệnh dành cho Docker daemon/build pipeline được ủy quyền:

```bash
# Thay python-app:lab bằng image ref đã build từ nguồn được duyệt.
docker image inspect python-app:lab \
  --format 'User={{.Config.User}} Workdir={{.Config.WorkingDir}}'

# Xem entrypoint và command, để biết process nào được tạo khi chạy.
docker image inspect python-app:lab \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'

# Xem image ID/digest theo thông tin mà daemon/registry cung cấp.
docker image inspect python-app:lab \
  --format 'ImageID={{.Id}} RepoDigests={{json .RepoDigests}}'
```

Nếu `Config.User` **rỗng**, image có thể kế thừa default root theo OCI/runtime behavior hoặc phụ thuộc base config chưa được đánh giá; **không coi rỗng là non-root an toàn**. Nếu `Config.User` là tên như `app`, kiểm tra user database và effective UID thay vì tin tên. Kiểm tra cuối cùng là **final image** sau tất cả stage và `FROM`, không phải chỉ Dockerfile đầu tiên.

### 12.3. Kiểm tra UID/GID mà không cần `id` trong image Python

Với image Python mẫu có interpreter, dùng một chương trình **chỉ đọc** thông tin process và permission:

```bash
# Chỉ chạy trong môi trường lab được phép.
docker run --rm --entrypoint python python-app:lab -c \
  'import os,stat; print("uid=",os.getuid(),"gid=",os.getgid(),"groups=",os.getgroups()); print("cwd=",os.getcwd()); print("code_mode=",oct(stat.S_IMODE(os.stat("/opt/app").st_mode)))'
```

Phép thử này không yêu cầu root hoặc shell và **không cần override `--user`**, nhờ đó quan sát người dùng mặc định của image theo runtime đang dùng. Nếu orchestration thêm securityContext, cần kiểm tra **Pod/container thực tế** vì Docker lab chưa phản ánh hoàn toàn cấu hình Kubernetes. Nếu image distroless Go không có Python, không thêm interpreter chỉ để chạy lệnh này trên production; dùng CI image-layer inspection hoặc test harness được duyệt.

### 12.4. Positive test: vùng scratch được cấp quyền hoạt động

```bash
# Chỉ trên image Python được duyệt ở LAB, với rootfs read-only.
# Vùng /tmp được mount riêng và giới hạn để kiểm chứng đường ghi hợp lệ.
docker run --rm --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  --entrypoint python python-app:lab -c \
  'from pathlib import Path; p=Path("/tmp/permission-smoke-test"); p.write_text("ok"); assert p.read_text()=="ok"; print("PASS: writable scratch")'
```

**Kết quả kỳ vọng:** Test thành công khi `/tmp` có quyền ghi phù hợp với UID/GID của process, rootfs đang read-only và không có control khác gây lỗi. Một test như vậy **không chứng minh** app có quyền vào PVC thật hoặc quota sẽ được enforce ở mọi node; phải kiểm tra riêng. Có thể bổ sung test tệp ở `/var/lib/myapp` khi volume được mount đúng ở môi trường target.

### 12.5. Negative test: ứng dụng không được ghi mã ở `/opt/app`

```bash
# LỆNH CỐ Ý GHI SAI VỊ TRÍ — chỉ chạy trên image LAB được phép.
# Kỳ vọng exit code khác 0 do không được ghi vào thư mục mã bất biến.
docker run --rm --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  --entrypoint python python-app:lab -c \
  'from pathlib import Path; Path("/opt/app/unauthorized-change").write_text("must-fail")'
```

**Giải thích mức bằng chứng:** Khi rootfs `--read-only`, lệnh có thể báo `Read-only file system` (`EROFS`) ngay cả nếu directory permissions quá rộng. Vì vậy test trên **chỉ chứng minh readonly-rootfs đang chặn ghi**, chưa tự chứng minh permission mode/owner là đúng. Để kiểm tra **DAC của image** một cách độc lập, cần một test tương đương trong **container lab không bật read-only rootfs**, với file giả và UID mặc định, rồi kỳ vọng `EACCES`/`Permission denied` nếu `/opt/app` không writable. Không dùng kết quả của một lớp để ghi PASS cho cả hai lớp.

**Không thực hiện negative test trên volume production hoặc host bind mount chứa dữ liệu thật.** Với mục tiêu chứng minh mã bất biến, cũng cần kiểm tra quyền **tạo/xóa/rename entry ở thư mục chứa**, không chỉ `chmod` trên file.

### 12.6. Kiểm tra file mode/owner cần một nguồn quan sát đáng tin

Docker CLI `docker image inspect` cung cấp image config nhưng **không hiển thị chi tiết owner/mode từng file**. Có thể:

- Dùng image test có công cụ quan sát (`stat`, Python `os.stat`) và giữ cùng filesystem artefact cần kiểm tra.
- Dùng một **CI image filesystem analyzer**/OCI layer inspection đã được phê duyệt; đối chiếu merged filesystem semantics khi cần.
- Dùng test harness hoặc ephemeral debug workflow của platform với quyền hạn hẹp; không gắn rootful Docker socket vào ứng dụng để đọc một file.

Ví dụ với Python image mẫu, chỉ xem metadata:

```bash
docker run --rm --entrypoint python python-app:lab -c \
  'import os,stat; paths=("/opt/app","/var/lib/myapp","/home/app"); [(lambda s,p: print(p,"uid",s.st_uid,"gid",s.st_gid,"mode",oct(stat.S_IMODE(s.st_mode))))(os.stat(p),p) for p in paths]'
```

Lệnh chỉ đọc này diễn giải **container filesystem hiện tại**. Nếu runtime có mount chồng path, kết quả là metadata của mount tại thời điểm đó, **không phải chắc chắn metadata trong image layer**. Cần có cả static artifact inspection và test runtime tương ứng khi quyết định về ownership quan trọng.

### 12.7. Kiểm tra trong Kubernetes

```bash
# Lệnh chỉ đọc, thay placeholder bằng tên được phép truy cập.
kubectl -n security-lab get deployment catalog-api -o yaml
kubectl -n security-lab get pod <pod-name> -o yaml
kubectl -n security-lab describe pod <pod-name>
kubectl -n security-lab get events --sort-by=.lastTimestamp
```

Đối chiếu `image`, `securityContext.runAsUser`, `runAsGroup`, `runAsNonRoot`, `readOnlyRootFilesystem`, `volumeMounts`, Pod-level `fsGroup` và trạng thái process/volume. Deployment template là cấu hình **dự kiến**; phải kiểm tra Pod thực tế sau admission/mutation/controller rollout. Khi AppArmor/SELinux/CSI có thay đổi quyền, dữ liệu runtime logs và permission tests cần được liên kết với node/volume driver.

**Không mặc định `kubectl exec -- sh` luôn hoạt động**: image distroless không có shell, policy có thể chặn exec hoặc binary ứng dụng có khả năng ít. Một hệ thống đáng tin cần test hooks/observability chính thức, không bắt ứng dụng production mang shell/debug tools để thuận tiện.

## 13. Chẩn đoán `Permission denied` và lỗi khởi động sau khi hạ quyền

### 13.1. Triage theo loại thao tác, không theo tên công cụ

Trước khi sửa, thu **đường dẫn chính xác, operation, UID/GID, filesystem type/mount, errno hoặc log, image digest, Pod/container spec và lần thay đổi gần nhất**. Sau đó xác định ranh giới gây lỗi:

```mermaid
flowchart TD
    E[Ứng dụng lỗi file/khởi động] --> OP{Đang làm thao tác gì?}
    OP -->|Đọc/chạy code| A[Kiểm tra file + parent dirs + binary interpreter]
    OP -->|Tạo/ghi/rename/xóa| B[Kiểm tra directory w+x, owner, ACL, volume]
    OP -->|Mở socket/temp/cache| C[Kiểm tra HOME, WORKDIR, /tmp, /run]
    A --> R{Mount/namespace/LSM/capability có ảnh hưởng?}
    B --> R
    C --> R
    R --> V[So sánh image permission với volume runtime]
    V --> T[Test nhỏ trong lab, sửa tối thiểu]
    T --> P[Positive + negative tests và canary]
```

### 13.2. Bảng triệu chứng và phương án an toàn

| Triệu chứng | Nguyên nhân **có thể** | Cách phân biệt | Sửa đúng lớp |
| --- | --- | --- | --- |
| `EACCES`/`Permission denied` khi đọc config | File/parent directory thiếu `r`/`x`, ACL hoặc LSM deny | `stat` file và tất cả parent dirs, UID/GID/groups, audit | Cấp read/traverse cho intended identity; không `chmod 777` |
| Không thể thực thi binary | Thiếu `x` trên file/parent, `noexec` mount, interpreter/linker khác hoặc LSM | File mode, mount flags, binary format/dependency, runtime logs | Sửa mode/path/artefact, không đổi app sang root |
| `EROFS` khi ghi cache | Root filesystem read-only | Xem `readOnlyRootFilesystem`/mount và path đang ghi | Chuyển cache sang tmpfs/volume được duyệt |
| `EACCES` khi ghi `/data` | Volume mount che image directory; owner/`fsGroup` không tương thích | Xem PVC/CSI/host ACL, actual UID map | Provision volume/ACL/group đúng, backup và test |
| Ghi được file nhưng không xóa/rename được | Quyền trên directory/sticky bit/ACL/LSM khác quyền file | Test từng operation, owner thư mục và sticky bit | Cấp đúng `w+x`/ownership ở thư mục, không mở toàn tree |
| Image chạy local nhưng lỗi trên Kubernetes | Pod override UID, CSI volume, SELinux, PSA, read-only rootfs khác | So PodSpec hiệu dụng với Docker config; node/CSI events | Sửa policy/volume compatibility theo môi trường |
| Chạy được dưới UID 0 nhưng lỗi non-root | Code giả định root-owned path, privileged port, config/home không có quyền | Trace file paths, kiểm tra UID/GID thật | Tách writable path, đổi port/ingress, cấp permission hẹp |
| Thêm `USER app` khiến image không build | `RUN` sau đó cần cài package/ghi vào thư mục root | Chỉ thị Dockerfile theo stage, build logs | Chuyển build dependencies lên trước `USER`, multi-stage |
| `COPY --chown=app:app` không chạy ở final image | Image tối giản không resolve tên user/group | `/etc/passwd`/`/etc/group`, builder error | Dùng numeric IDs có quy ước hoặc tạo user database phù hợp |
| Lỗi `No such file or directory` dù binary có tồn tại | Thiếu dynamic loader/shared library, sai architecture/shebang hoặc đường dẫn | File/ELF metadata, build stage, runtime image | Build đúng runtime dependency, không đổ lỗi USER vội |
| App không tạo được file trong `$HOME` | HOME sai/chưa có hoặc không writable, library cố ghi cache | `HOME`, user DB, path/ACL, logs | Dedicated home/cache hoặc cấu hình path tường minh |
| File có owner số lạ trên host | Rootless/user namespace ID mapping | `uid_map`/`gid_map`, host file owner, storage driver | Diễn giải mapping, không `chown -R` dữ liệu thật |
| Một số container cùng Pod ghi volume không được | Khác UID/GID, supplemental groups/`umask` hoặc CSI fsGroup behavior | `id`, group/ACL, volume logs, per-container tests | Group/ACL hợp lý hoặc tách volume; review fsGroup support |
| File quyền đúng nhưng app vẫn đọc không được | SELinux/AppArmor, mount flags, encryption/FS policy hoặc authz riêng | LSM/audit, mount info, context và access test | Sửa đúng policy; không disable LSM toàn host |

**Lỗi `Operation not permitted` (`EPERM`) có thể xuất hiện do capability/seccomp/LSM hoặc thao tác quyền bị kernel chặn; `Permission denied` (`EACCES`) thường gợi ý DAC/ACL nhưng không đủ xác định nguyên nhân một mình.** Không suy rằng thay `USER root` là sửa được các vấn đề do read-only mounts hoặc backend storage không hỗ trợ.

### 13.3. Vì sao không dùng init container chạy root để chown mọi PVC?

Một số hệ thống triển khai init container root với lệnh `chown -R` rồi chạy app non-root. Phương pháp này đôi khi được dùng trong môi trường cụ thể, nhưng mang các rủi ro:

- Init container có quyền mạnh hơn app, có thể bị lạm dụng nếu image/script/host mounts không được kiểm soát.
- `chown -R` trên volume lớn gây startup latency, I/O cao và có thể tác động dữ liệu dùng chung.
- NFS root-squash, CSI, immutable/projection volume, user namespaces hoặc ACL/LSM có thể làm nó thất bại hoặc tác động ngoài ý muốn.
- Đổi UID mapping khi migration có thể làm dữ liệu cũ mất khả năng truy cập.

Ưu tiên **provision ownership đúng từ storage**, group/ACL, CSI/`fsGroup` theo hỗ trợ và test. Nếu có ngoại lệ init container quyền cao thực sự cần, phải có owner/approval, phạm vi volume, image trust, thời hạn, kiểm thử và kế hoạch thay thế; không để một init container root với hostPath thành default cho toàn hệ thống.

## 14. Từ thiết kế image thành yêu cầu bảo mật và CI gates

### 14.1. Yêu cầu đo được cho image production

| ID | Yêu cầu | Static check | Runtime / negative test |
| --- | --- | --- | --- |
| `IMG-USER-01` | Final image có user default **non-zero**, được xác định rõ và tương thích môi trường | `Config.User` và Dockerfile final stage; UID/GID policy | Process UID/GID đúng; deployment trái policy UID 0 bị admission từ chối |
| `IMG-WD-01` | Final image có `WORKDIR` **tường minh, tuyệt đối**, không phụ thuộc base image ngầm | `Config.WorkingDir` và path inventory | App khởi động từ cwd dự kiến, không ghi vào code directory |
| `IMG-FS-01` | Code/binary/config tĩnh không writable bởi app | File owner/mode, parent dirs, ACL/xattrs/symlink review | Negative test không sửa/rename/replace code và config |
| `IMG-DATA-01` | Chỉ các writable paths đã duyệt có quyền app ghi | Runtime path inventory và volume spec | Positive test ghi/đọc cache/data/temp đúng, kiểm tra backup/restore khi cần |
| `IMG-LAYER-01` | Final image không chứa secrets, debug tools hoặc file setuid không cần | Build context allowlist, secret scan, filesystem inventory | App không nhìn thấy credentials ngoài scope; kiểm chứng image layers |
| `IMG-PRIV-01` | Runtime giữ non-root và giới hạn capabilities/privilege escalation | Pod/container securityContext và admission policies | Pod trái chính sách bị deny; container hợp lệ vẫn chạy |
| `IMG-STORAGE-01` | Volume owner/group/mount flags hợp lệ trên production driver | PVC/CSI/host volume inventory, ownership plan | File permission/restore tests pass trên volume thật hoặc staging tương đương |
| `IMG-SUPPLY-01` | Artefact có nguồn tin cậy, SBOM/scan/provenance gắn đúng digest | Release evidence và registry policy | Không được deploy image ngoài allowlist hoặc sai digest |
| `IMG-MON-01` | Thay đổi user/permission/runtime mount có telemetry và owner | CI report, audit pipeline, inventory | Test cảnh báo cấu hình drift và điều tra đúng nguyên nhân |

**Điều kiện nhận:** Đối với mỗi ID phải có **environment, image digest, policy revision, expected/observed, owner và evidence**. Một yêu cầu `IMG-FS-01` không được đánh dấu PASS chỉ vì `docker image inspect` hiển thị `USER 10001`; phải kiểm tra file owner/mode và quyền ghi/rename cụ thể.

### 14.2. CI gate kiểm tra metadata có chủ đích

Đối với một ứng dụng quy định cụ thể final image phải dùng `10001:10001` và `/opt/app`, CI có thể kiểm tra giá trị **chính xác**, không chỉ grep `USER` trong Dockerfile:

```bash
# Shell test minh họa trên CI runner được ủy quyền, sau khi đã build image.
IMAGE=python-app:lab

actual_user="$(docker image inspect "$IMAGE" --format '{{.Config.User}}')"
actual_workdir="$(docker image inspect "$IMAGE" --format '{{.Config.WorkingDir}}')"

if [ "$actual_user" != '10001:10001' ]; then
  echo 'FAIL: unexpected final image user' >&2
  exit 1
fi

if [ "$actual_workdir" != '/opt/app' ]; then
  echo 'FAIL: unexpected final image workdir' >&2
  exit 1
fi

echo 'PASS: declared final image user and workdir'
```

**Giới hạn của gate:** Test này chỉ hợp lý cho service có contract UID/GID cố định; không thể áp cứng cho image có runtime random UID hoặc một final image hợp lệ dùng UID khác. Nó **không kiểm tra owner/mode của từng file**, volume semantics, secret exposure hoặc quyền runtime override; cần policy/FS analyzer và functional/negative tests bổ sung.

### 14.3. Các lớp gate trong pipeline

```mermaid
flowchart TD
    SRC[Source + Dockerfile + build context] --> REVIEW[Review USER/WORKDIR/COPY/permissions]
    REVIEW --> BUILD[Build multi-stage image]
    BUILD --> STATIC[Inspect final Config + file metadata]
    STATIC --> SUPPLY[Scan/SBOM/provenance + secret leak checks]
    SUPPLY --> FUNC[Functional tests dưới UID mặc định]
    FUNC --> NEG[Negative tests: code/config deny, secret scope]
    NEG --> STAGE[Staging với volumes + admission/runtime policy]
    STAGE --> CANARY[Canary + monitoring + rollback]
    CANARY --> RELEASE[Pin digest và phê duyệt release]
```

Việc test nào chạy trước/sau ký/push image phụ thuộc pipeline thực tế; quan trọng là release cuối cùng chỉ triển khai **đúng digest đã qua gates**. Nếu team sửa `USER` bằng Pod override sau khi static image gate thất bại, nên coi đó là **độ lệch giữa artefact và deployment** cần review, không bỏ qua thiết kế image.

### 14.4. Ma trận positive/negative tests

| Kịch bản | Positive test | Negative test | Bằng chứng cần lưu |
| --- | --- | --- | --- |
| **Default user** | App chạy bằng UID/GID non-zero dự kiến | Pod yêu cầu UID 0 bị policy từ chối theo namespace target | Image config, PodSpec thực tế, runtime UID |
| **Code immutable** | App đọc/chạy binary, import modules bình thường | App user không tạo/sửa/rename file trong `/opt/app` | File owner/modes, test stderr/errno, rootfs mount status |
| **Cấu hình** | Đọc config non-secret được phép | Không sửa config tĩnh; không đọc secrets ngoài scope | Config/secret volume permissions, access test |
| **Temp/cache** | Ghi `/tmp` và cache được duyệt | Không ghi file vào `/`, `/etc`, code dir trái policy | Mount table, positive/negative result |
| **Volume state** | Đọc/ghi data volume và phục hồi sau recreate | Không thay đổi host files ngoài volume; cross-app permission deny | CSI/volume owner, UID map, backup/restore test |
| **Nhóm chia sẻ** | Main app và sidecar được phép đọc đúng phần dữ liệu | Process ngoài group không đọc/ghi được volume | Effective GIDs/groups, ACL/umask, test harness |
| **Multi-stage** | Final image khởi động và đủ runtime dependency | Final image không chứa builder secrets/compilers ngoài policy | Filesystem inventory, image digest, SBOM |
| **Runtime policy** | Pod image phù hợp PSS/admission được tạo | `privileged` hoặc unsafe Pod override bị reject đúng lý do | Policy revision, server admission result, audit |

Mỗi phép thử âm phải có **đối chứng**: file/đường dẫn thực sự tồn tại, user có quyền thao tác hợp lệ ở vùng được cấp, và lỗi phát sinh từ **đúng lớp mong đợi**. “Container không chạy” vì thiếu image hoặc sai kiến trúc **không phải** bằng chứng Docker/Kubernetes đã từ chối một lỗ hổng permission.

### 14.5. Negative admission test với namespace Restricted

Trong namespace lab được bật Pod Security Admission `enforce: restricted`, người học có thể thử một Pod khai **UID 0** để xác minh policy từ chối yêu cầu root khi các điều kiện khác được cấu hình phù hợp:

```yaml
# root-user-negative-test.yaml — chỉ dùng trong namespace LAB được phép.
apiVersion: v1
kind: Pod
metadata:
  name: root-user-negative-test
  namespace: security-lab
spec:
  securityContext:
    runAsUser: 0                 # VI PHẠM CHỦ ĐÍCH
    runAsNonRoot: false          # VI PHẠM CHỦ ĐÍCH
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: registry.example.com/security-lab/test@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

```bash
kubectl apply --dry-run=server -f root-user-negative-test.yaml
```

**Kỳ vọng:** Nếu PSS Restricted đúng phiên bản được enforce và không có exemption phù hợp, Pod bị từ chối **vì non-root requirement**. Cấu hình trên cố ý có hai trường liên quan root (`runAsUser: 0` và `runAsNonRoot: false`) nên lý do cụ thể có thể đề cập cả hai; đây không phải phép thử cô lập duy nhất một trường. Nếu bị từ chối do RBAC, namespace không tồn tại hoặc image policy, kết quả **chưa chứng minh** Restricted chặn UID 0. Nếu dry-run được chấp nhận, kiểm tra admission/namespace labels/exemptions rồi mới kết luận.

Server-side dry-run **không chạy image hoặc mount volume**, nên không thay thế tests image ownership/permissions trên node. Một Deployment có thể được API server lưu nhưng các Pod do controller tạo bị admission từ chối; theo dõi Pod events và rollout.

### 14.6. Evidence record mẫu

```yaml
# Mẫu quản trị kết quả kiểm thử — KHÔNG phải Kubernetes resource.
verification_id: IMG-PERMS-EXAMPLE-01
service: catalog-api
environment: staging-lab
image_digest: sha256:REPLACE_WITH_RELEASE_DIGEST
image_user: "65532:65532"
image_workdir: /opt/app
runtime_user: NOT_OBSERVED
runtime_groups: NOT_OBSERVED
rootfs_readonly: EXPECTED_TRUE
expected_writable_paths:
  - /tmp
expected_immutable_paths:
  - /opt/app
  - /opt/app/catalog-api
tests:
  - id: IMG-USER-01
    expected: PASS
    observed: NOT_RUN
  - id: IMG-FS-01
    expected: DENIED_FOR_APP_WRITE
    observed: NOT_RUN
  - id: IMG-DATA-01
    expected: SCRATCH_WRITE_SUCCESS
    observed: NOT_RUN
  - id: IMG-PRIV-01
    expected: ADMISSION_DENIES_UID0
    observed: NOT_RUN
decision: INCONCLUSIVE
owner: platform-security
evidence_reference: REPLACE_WITH_SECURE_REPORT
```

Không chuyển `NOT_RUN` thành `PASS` khi chưa có test. Bản ghi cần kèm thời gian, node/runtime/CRI, admission/volume policies, image digests và source revision để có thể tái hiện. Không lưu secrets, private key hoặc dữ liệu khách hàng trong log kiểm thử.

## 15. Bài thực hành tổng hợp: sửa thiết kế image `invoice-api`

### 15.1. Tình huống giả định

Nhóm phát triển triển khai `invoice-api` bằng Python. API nhận request để tạo hóa đơn PDF, đọc cấu hình không nhạy cảm, truy vấn database và lưu file export trong một PVC. Image được build trong CI, scan lỗ hổng, tạo SBOM và push vào private registry. Namespace Kubernetes đã áp chính sách non-root/least privilege.

Dockerfile cũ có cấu hình:

```dockerfile
# Dockerfile MÔ PHỎNG ANTI-PATTERN — không dùng để phát hành.
FROM python:3.13-slim
WORKDIR /app
COPY . .
RUN mkdir -p /data && chmod -R 777 /app /data
EXPOSE 8080
CMD ["python", "app.py"]
```

Quan sát ban đầu từ môi trường staging **chưa được xác minh đầy đủ**:

| Mã | Quan sát hoặc thông tin được cung cấp | Điều cần kiểm tra |
| --- | --- | --- |
| `F1` | Image không khai `USER` | Base image cuối mặc định UID nào? Pod có override? Process runtime thật là ai? |
| `F2` | `/app` mode writable rộng | File binary/script và parent directory có thực sự writable bởi app/actor? |
| `F3` | CI dùng `COPY . .` | Có `.env`, key, test fixture, cache hoặc `.git` đi vào image layer không? |
| `F4` | `/data` được tạo mode 777 trong image | PVC mount có che nó? Owner/group trên CSI volume thật là gì? |
| `F5` | Khi đặt `runAsUser: 10001`, upload trả `Permission denied` | Lỗi ở `/data`, `/tmp`, `/app`, config hay volume ACL/LSM? |
| `F6` | Một nhân viên đề nghị bật `privileged: true` hoặc đổi user về root | Có lý do chức năng nào cần quyền kernel/host cao không? |
| `F7` | Thư viện PDF ghi file tạm | Nó ghi vào `$HOME`, `WORKDIR`, `/tmp` hay path riêng nào? |
| `F8` | Worker cleanup cần xóa file PDF cũ | UID/group/ACL của các file cũ và sticky bit directory có phù hợp không? |
| `F9` | Một sidecar cần đọc export để đồng bộ storage | Có nên cùng UID, chung group, read-only mount hay API trung gian không? |

**Yêu cầu:** cải thiện bảo mật mà vẫn chạy chức năng export, không sửa file production hoặc bật privileged để làm test xanh. Phải phân biệt dữ kiện confirmed/assumed/unknown; đánh giá trên lab/staging được cấp quyền.

### 15.2. Các nhiệm vụ người học

1. Viết **threat model**: actor RCE qua API, quyền T0 của process, khả năng sửa `/app`, đọc secrets, ghi PVC và tương tác kernel/host theo mount hiện có. Nêu những điều chưa biết.
2. Chỉ ra ít nhất **năm lỗi hoặc điểm chưa đạt** của Dockerfile cũ; không đưa lệnh `chmod 777` hoặc `chown -R /` thành giải pháp.
3. Thiết kế image final với `WORKDIR` tuyệt đối, `USER` non-zero, source read-only và writable paths riêng; giải thích nên giữ code `root:root` hay chuyển owner cho app.
4. Đề xuất `.dockerignore`/`COPY` allowlist, multi-stage khi phù hợp, tránh đưa `.env`/registry token và tool build không cần vào final image.
5. Xác định **runtime UID/GID contract** và cách Kubernetes `runAsNonRoot`, `runAsUser`, `runAsGroup`, `fsGroup`, read-only rootfs, seccomp, volumes cùng đáp ứng. Nếu CSI không hỗ trợ `fsGroup`, nêu phương án chuẩn bị volume có kiểm soát.
6. Lập danh sách mọi operation của ứng dụng: đọc config, import Python code, tạo temp PDF, ghi export, rename file, cleanup, sidecar read, graceful shutdown và backup/restore.
7. Đề xuất **positive tests** cho chạy API, ghi `/tmp`, đọc/ghi PVC, sidecar chỉ đọc dữ liệu được cấp; **negative tests** cho sửa code, đọc secret ngoài scope và ghi host path.
8. Thiết kế CI gate kiểm tra final `Config.User`/`WorkingDir`, file metadata, dependency scan/SBOM, secret-in-layer, image digest và admission policy.
9. Lập kế hoạch canary và rollback với dữ liệu PDF, quyền file mới, monitoring và phương pháp xác minh migration không phá file cũ.
10. Viết một playbook ngắn khi phát hiện image production bất ngờ đổi default UID sang 0 hoặc thư mục code trở thành writable.

### 15.3. Bảng phân tích lỗi–nguyên nhân–quyết định tham khảo

| Vấn đề | Tại sao sai/chưa đủ | Hướng sửa và test |
| --- | --- | --- |
| Không khai `USER` | Có thể khiến process dùng default root của base image | Đặt UID/GID non-zero, xác minh final image config và runtime process |
| `WORKDIR /app` | Chỉ xác định cwd, không tự tạo owner/permission an toàn | Tách `/opt/app` code, `/tmp` scratch, `/data` persistent; kiểm tra paths |
| `chmod -R 777 /app` | Cho code/entry directory writable ngoài nhu cầu | Root-own code/config, mode chỉ đọc/chạy, negative test tạo/rename/ghi file |
| `chmod -R 777 /data` | Mở quyền cho mọi UID process trong cùng filesystem boundary | Provision volume group/ACL theo workload, test cross-user và sidecar |
| `COPY . .` | Có thể mang secret/test/cache/artefact thừa vào final image | COPY allowlist, `.dockerignore`, secret scanning/layer review |
| App ghi temp vào code dir | Non-root hoặc read-only rootfs làm thất bại, nhưng đó là thiết kế app lỗi | Chuyển temp sang tmpfs `/tmp`, cấu hình thư viện, giới hạn dung lượng |
| PVC không writable dưới UID 10001 | Image folder ownership bị volume che | Review CSI/`fsGroup`/ACL/UID map, thay volume provisioning; test trên dữ liệu giả |
| `privileged: true` được đề xuất | Mở quyền kernel/devices không liên quan đến lỗi permission | Bác bỏ nếu không có functional requirement; sửa đúng path/permissions |
| Sidecar cần đọc export | Không nhất thiết cả hai process cùng được quyền xóa/sửa | Shared group/read-only mount hoặc service API, đúng data contract |
| File cũ có numeric UID khác | Migration có thể tạo lỗi cleanup/backup | Mapping plan, integrity test, restore drill, rollback an toàn |

### 15.4. Mục tiêu thiết kế filesystem của image sau khi sửa

```text
PATH                       OWNER          MODE      RUNTIME PURPOSE
/opt/app                   root:root      0755      code directory, read/traverse
/opt/app/myapp             root:root      0755      Python package directory
/opt/app/myapp/*.py        root:root      0644      read-only Python source
/home/app                  10001:10001    0750      home/cache if required
/tmp                       runtime mount  depends   ephemeral scratch (size-limited)
/data                      CSI/volume     depends   persistent export with tested ACL
```

Giá trị owner/mode phía image là **mong muốn thiết kế**; test trên volume runtime mới xác định giá trị thực. Không dùng bảng này để sửa file host tự động. Trường hợp cleanup sidecar phải đọc/xóa file, thiết kế quyền group/ACL và test theo operation cần thiết; không dùng `777` để né bài toán ownership.

### 15.5. Ma trận acceptance criteria

| ID | Kết quả mong đợi | Dấu hiệu không đạt | Evidence bắt buộc |
| --- | --- | --- | --- |
| `A-USER` | Final image có non-root default và Pod không override sang root | Config.User rỗng/UID0, Pod root hoặc lỗi non-root policy | Image inspect, PodSpec, runtime UID/GID |
| `A-CODE` | App import code/chạy bình thường; không sửa code | Actor test có thể tạo/xóa/rename code file dưới app UID | File/dir metadata, negative write test |
| `A-TEMP` | Render PDF sử dụng scratch hợp lệ | `EROFS`/`EACCES` khi tạo temp hoặc không giới hạn scratch | App logs, tmpfs/emptyDir spec, positive test |
| `A-DATA` | PDF được ghi/đọc/xóa đúng quyền và qua recreate | CSI owner/ACL không tương thích hoặc mất dữ liệu | PVC permissions, data checksums, restore test |
| `A-SIDECAR` | Sidecar chỉ đọc/đồng bộ file được cấp theo policy | Có thể sửa/xóa ngoài nhiệm vụ hoặc không đọc được file hợp lệ | Group/ACL, mount modes, cross-container tests |
| `A-SUPPLY` | Image không chứa build secrets và nguồn artefact được duyệt | `.env`, private keys hoặc artefact chưa review trong layers | Image scan, SBOM/provenance, secret review |
| `A-RUNTIME` | Read-only rootfs, caps drop và policy admission đáp ứng chức năng | Pod bị deny do không chuẩn hoặc phải bật privileged để chạy | Manifest, events, allow/deny tests |

### 15.6. Bài tập Gherkin

```gherkin
Feature: Safe ownership, working directory and runtime user for invoice-api

Scenario: The application works using its intended non-root identity
  Given a reviewed invoice-api image and approved storage volume
  And the image defines an explicit workdir and non-zero default UID/GID
  When the API starts, creates a PDF and stores it in its permitted volume
  Then the API and cleanup functions succeed
  And the effective process UID/GID and mounts match the approved policy

Scenario: The application cannot alter its own code
  Given the container process has only application-level permissions
  When a lab test tries to create or replace a file in the code directory
  Then the operation is denied by the intended filesystem control
  And a separate scratch-directory write test succeeds

Scenario: A volume ownership mismatch is not bypassed by privilege escalation
  Given a lab volume with ownership incompatible with the app user
  When the application attempts its approved write operation
  Then the error is diagnosed using UID/GID, ACL, mount and CSI evidence
  And the remediation changes the volume permission contract
  And the remediation does not enable a privileged container
```

Đây là **test specification**, không phải kết quả thực thi. Với test quyền âm, kết quả chỉ đáng tin khi xác định **deny do đâu**, môi trường nào và file/volume thử nghiệm có thật; không đánh dấu PASS nếu command không chạy vì sai image hoặc thiếu entrypoint.

### 15.7. Rubric đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| Mô hình chính xác | Phân biệt Dockerfile `USER`, actual UID/GID, host mapping và rootless engine |
| Ownership/DAC | Hiểu file/dir `rwx`, parent `x`, group/ACL, read-only mounts và symlink risk |
| WORKDIR | Biết current working directory không tự tạo writable state hoặc chuyển owner |
| Multi-stage build | Final image ít file/thành phần, code không writable, không lưu secret trong layers |
| Runtime volumes | Biết volume che image metadata và phải kiểm chứng CSI/`fsGroup`/owner |
| Kiểm thử | Có positive và negative test, evidence, expected/observed, điều kiện deny chính xác |
| Bảo mật nhiều lớp | Kết hợp image trust, admission, non-root, seccomp, secrets và runtime monitoring |
| Vận hành | Có canary/rollback, data migration/restore, owner và playbook xử lý permission lỗi |

## 16. Giám sát, phát hiện drift và ứng phó khi quyền file thay đổi

### 16.1. Các tín hiệu cần theo dõi

| Nguồn | Tín hiệu rủi ro | Cách phản ứng |
| --- | --- | --- |
| Git/CI/Dockerfile diff | `USER` đổi về root, bỏ `WORKDIR`, thêm `chmod 777`, `chown -R` code, `COPY . .` không giới hạn | Chặn gate hoặc yêu cầu security review và bổ sung tests |
| Image registry/OCI metadata | Final image config user/workdir không còn giống release contract | So digest/signer/provenance; dừng deploy sai artefact |
| Admission/Kubernetes audit | Pod override `runAsUser: 0`, bật privileged, thêm hostPath/socket, đổi mount | Xác minh actor, approval, scope; rollback nếu ngoài policy |
| Runtime process/LSM | UID/GID khác dự kiến, filesystem write attempts, SELinux/AppArmor denials | Phân loại bug permission hay hành vi đáng ngờ, thu evidence |
| Application errors | `EACCES`, `EPERM`, `EROFS`, restart, readiness failures | Triage theo path/operation/volume; không đổi root tùy tiện |
| Storage/CSI telemetry | Ownership drift, mount errors, inode/disk pressure, dữ liệu mất khi recreate | Phân tích volume driver, backup/restore, quota và dữ liệu tác động |
| Supply chain | Secret lộ trong image/layer, runtime dependency bị thay | Revoke credential, sửa build context, phát hành lại image đáng tin |

### 16.2. Quy trình khi phát hiện cấu hình quyền vượt chính sách

**Tình huống:** Sau release, inventory cho thấy `invoice-api` chạy UID 0 hoặc `/opt/app` trở thành writable bởi app user. Đây là **security configuration drift** cần xác minh, chưa phải bằng chứng attacker đã chiếm container.

1. **Xác nhận scope:** image digest, Dockerfile revision, PodSpec/Deployment template, container runtime UID/GID, node, mount table và thời điểm thay đổi.
2. **Phân loại:** do image build pipeline, manual Pod override, init container, CSI volume mount, một chown script hay thao tác bất thường?
3. **Dừng mở rộng rollout** nếu ngoài chuẩn; kiểm tra các workload dùng cùng image/digest, cùng Deployment/Helm template hoặc CI artefact.
4. **Bảo toàn bằng chứng:** Git/CI/registry/admission audit, image manifests, file metadata, runtime logs và test results. Không trích secret hoặc dữ liệu khách hàng vào ticket công khai.
5. **Giảm rủi ro:** quay về image/manifest được duyệt, giới hạn quyền deploy; nếu nghi bị khai thác, áp IR tương ứng cho Pod/node/credential và artefact.
6. **Sửa nguyên nhân:** cập nhật Dockerfile/file modes, volume ACL/CSI provisioning hoặc policy gate; không dựa vào `chmod 777` hay privileged như chữa tạm không phê duyệt.
7. **Tái kiểm chứng:** functional positive tests, code-write negative tests, image `Config.User`/workdir, UID process và volume persistence/restore.
8. **Rút kinh nghiệm:** cập nhật threat model, quyền review, CI gates, runtime monitoring và kế hoạch giảm quyền dài hạn.

Nếu có dấu hiệu actor đã sửa code hoặc đọc secrets, cần điều tra **image/volume integrity, credential validity, registry push history và các node/workload liên quan**; chỉ restart Pod chưa đủ để khẳng định loại bỏ hậu quả. Ngược lại, khi `EACCES` xảy ra do PVC mới mount sai owner nhưng không có dấu hiệu compromise, xử lý như **sự cố cấu hình/availability** với change management phù hợp.

### 16.3. Quyền file và bản vá image là hai rủi ro bổ trợ

Quyền code không writable giúp hạn một số thay đổi sau RCE, nhưng **không sửa bug RCE**. Một image đã scan CVE thấp nhưng để UID 0 và mount host filesystem vẫn có rủi ro runtime. Một image non-root và read-only rootfs nhưng chứa secret trong layer vẫn có rủi ro supply chain/data exposure. Vì vậy phải liên kết:

```text
Image digest + SBOM + scan/provenance
       +
USER/WORKDIR + file owner/mode + immutable code
       +
Pod admission + no privilege escalation + least capabilities + seccomp/LSM
       +
Secret/RBAC/NetworkPolicy + scoped volumes + resource limits
       +
Runtime/audit telemetry + tested incident-response workflow
```

Chỉ số hữu ích là **tỷ lệ final image có default UID non-zero được kiểm chứng**, **tỷ lệ workload có rootfs read-only khi tương thích**, **tỷ lệ permission tests/CSI volume tests PASS**, **số ngoại lệ root/privileged/host mounts còn hiệu lực**, và **thời gian xử lý config drift**. Báo cáo phải kèm mẫu số/phạm vi và không gộp non-root app với rootless daemon thành một chỉ số.

## 17. Những nhầm lẫn thường gặp về ownership, WORKDIR và USER

| Nhầm lẫn | Vì sao sai hoặc chưa đủ | Thực hành đúng |
| --- | --- | --- |
| “Có `USER 10001` thì file ứng dụng thuộc 10001.” | `USER` đặt danh tính process, không tự `chown` image filesystem | Xem final file metadata, `COPY --chown` khi cần, test quyền ghi |
| “`WORKDIR /app` tự tạo thư mục app-owned.” | Nó đặt cwd và có thể tạo path, nhưng không cam kết ownership/writability cho user ứng dụng | Kiểm tra owner/mode của `/app` và các thư mục cha |
| “App non-root thì phải `chown -R app:app /app`.” | Không cần cấp quyền sửa binary/source nếu app chỉ đọc/chạy | Root-own code, writable dirs riêng với app UID/GID |
| “`chmod 777` là cách nhanh và an toàn để hết lỗi.” | Mở quyền đọc/ghi/chạy ngoài nhu cầu, có thể làm mất integrity/secret isolation | Dùng owner/group/ACL và từng path tối thiểu |
| “Binary `0555` thì không thể bị thay.” | Thư mục cha writable có thể cho phép đổi/xóa entry theo điều kiện | Kiểm tra quyền directory, mount policy và rootfs read-only |
| “`COPY` dùng owner của `USER` đã khai ngay trước đó.” | Owner mặc định khi COPY từ context không tự lấy process user | Kiểm tra `COPY --chown` và final image filesystem |
| “Có `COPY --chown=app:app` luôn chạy với distroless.” | Image tối giản có thể không có user/group database để resolve tên | Dùng numeric IDs hoặc cung cấp identity data phù hợp |
| “Chạy root ở build stage là vi phạm non-root runtime.” | Build-time và runtime có trust boundaries khác nhau | Cô lập builder, hạ quyền ở final stage, test image cuối |
| “File mode `0644` nghĩa mọi user đều đọc được.” | Còn quyền `x` của parent dirs, ACL, SELinux, mount flags và UID mapping | Kiểm tra toàn bộ path và policy hiệu dụng |
| “Không viết được file do file mode sai.” | Có thể do **directory** thiếu `w+x`, `EROFS`, volume owner/LSM hoặc secret projection | Xác định operation và filesystem source trước khi sửa |
| “`readOnlyRootFilesystem` biến mọi filesystem thành read-only.” | Tmpfs/`emptyDir`/PVC mount vẫn có thể writable | Inventory mounts, kiểm thử code deny và data allow riêng |
| “Đã `chown /data` trong Dockerfile thì PVC writable.” | Volume mount có thể che hoàn toàn image path | Review CSI/PVC owner, `fsGroup`, UID map và actual write test |
| “`fsGroup` sửa owner mọi file trên host.” | Tùy backend/CSI/runtime, không phải `chown -R` universal | Kiểm tra driver support, test trên volume và backup |
| “`runAsNonRoot` là bằng chứng binary/config không writable.” | Chỉ giới hạn danh tính process; file permissions có thể vẫn rộng | Kết hợp image FS inspection và negative tests |
| “Image `USER app` luôn qua Kubernetes Restricted.” | Một số runtime cần biết numeric UID hoặc Pod phải đặt `runAsUser` | Kiểm tra admission/runtime user và dùng UID contract rõ |
| “`USER` non-zero nghĩa daemon Docker rootless.” | Daemon và app process là hai lớp quyền khác | Kiểm tra rootful/rootless daemon identity/socket riêng |
| “UID 10001 trong container bằng UID 10001 trên host.” | User namespace/rootless có thể map UID sang số khác | Đối chiếu `uid_map`, `gid_map`, host ACL và CSI behavior |
| “`VOLUME /data` bảo đảm có backup và permissions đúng.” | Volume lifecycle/owner/retention do runtime/orchestrator quyết định | Volume provisioning, access controls, backup/restore test |
| “`COPY . .` an toàn vì đã xóa `.env` sau đó.” | File có thể còn trong layer/cache/artefact và đã đi qua build | COPY allowlist, `.dockerignore`, secret mounts, scan layers |
| “Distroless không có `sh` nên không thể kiểm thử ownership.” | Có thể dùng image filesystem inspection hoặc trusted QA harness | Không bổ sung shell vào production chỉ để debug |
| “Bật privileged sẽ giải quyết mọi lỗi permission.” | Mở nhiều quyền kernel/host không liên quan; read-only mount vẫn có thể chặn | Phân tích đúng DAC/ACL/CSI/LSM, giữ least privilege |
| “Scan image PASS là đủ an toàn.” | Scanner không xác minh code writable, UID override hoặc host mounts | Kết hợp image trust, file permission và runtime tests |
| “Một test thất bại là bằng chứng security policy chặn đúng.” | Fail có thể do thiếu file, sai image/architecture hoặc app crash | Negative test có expected denial reason và đối chứng hợp lệ |

## 18. Checklist thiết kế và triển khai image với quyền tối thiểu

### 18.1. Dockerfile, user mặc định và working directory

- [ ] Đã xác định image final stage, base image/digest, default `USER`, `WORKDIR`, entrypoint/command theo artifact build thật.
- [ ] Final image có UID/GID non-zero phù hợp hoặc một mô hình runtime UID được phê duyệt; không mặc định root chỉ vì dependency cần quyền ghi.
- [ ] `WORKDIR` tường minh và là đường dẫn tuyệt đối; không phụ thuộc cwd kế thừa từ base image không kiểm soát.
- [ ] `HOME`, cache path và temp path tương thích UID/runtime; không mở `/root` cho app để sửa lỗi.
- [ ] Đã phân biệt root ở build stage với non-root runtime stage; final image không chứa tool/build secrets không cần thiết.
- [ ] Numeric UID/GID và các tên user/group được kiểm tra theo image/cluster; image random-UID compatibility được test nếu platform yêu cầu.
- [ ] Không có `chmod -R 777`, chown toàn rootfs/host hoặc thao tác privilege escalation không được duyệt để chữa lỗi permission.

### 18.2. Owner, mode, directories và artefact integrity

- [ ] Binary/source/config tĩnh có owner/mode hạn chế ghi, đồng thời directory cha không writable bởi app.
- [ ] Quyền `rwx` được kiểm tra **riêng cho file và directory**; có lưu ý `w+x` của directory, sticky bit/ACL và special bits.
- [ ] Dùng `COPY --chown`/`--chmod` đúng đối tượng; không suy `COPY` tự nhận owner của `USER`.
- [ ] Các file thực thi cần executable bit và runtime dependency/interpreter tương ứng; config data không bị cấp quyền execute ngoài nhu cầu.
- [ ] Symlink/hardlink, archive extraction và setuid/setgid/file capabilities không làm rộng phạm vi không cần thiết.
- [ ] `COPY` paths được allowlist và `.dockerignore`/secret scan đã xét file `.env`, SSH keys, caches và tài liệu nhạy cảm.
- [ ] Image digest/SBOM/scan/provenance gắn với đúng final artefact; file owners/modes được kiểm tra sau mỗi thay base image/build tool.

### 18.3. Runtime mounts, volumes và policy Kubernetes

- [ ] Có inventory mọi writable path; code và config bất biến được giữ read-only, log ra stdout/stderr khi có thể.
- [ ] Chỉ cấp tmpfs/`emptyDir`/PVC cho đường ghi cần thiết; có limit/quota/backup/retention tương ứng.
- [ ] Runtime readonly-rootfs đã được thử **cùng** tất cả đường khởi động, nghiệp vụ, lỗi và graceful shutdown.
- [ ] Volume mount che image path được nhận diện; owner/ACL/CSI/`fsGroup`/user namespace mapping được kiểm chứng trên môi trường thật.
- [ ] Nếu shared volume, UID/GID/supplementary groups/`umask`/ACL được thiết kế theo nhiệm vụ của từng process.
- [ ] Pod/containers/init containers có `runAsNonRoot`, `runAsUser`/`runAsGroup` theo policy; không bỏ qua quyền của init và sidecars.
- [ ] Không bật privileged, host mounts, runtime socket hay host namespaces để tránh sửa image/volume permissions.
- [ ] Capabilities drop, `allowPrivilegeEscalation: false`, seccomp/LSM và service account/RBAC được áp theo risk model.
- [ ] Đã kiểm tra Pod Security Standards/admission **và** security requirements ngoài PSS như readonly-rootfs, image default user và file ownership.
- [ ] Dữ liệu trên volume được backup/restore thử; thay đổi UID mapping hoặc image runtime user có kế hoạch migration/rollback.

### 18.4. CI, kiểm thử và vận hành

- [ ] CI check final image `Config.User`/`Config.WorkingDir` và artefact file metadata, không chỉ grep text Dockerfile.
- [ ] Positive tests chứng minh application startup, read/execute code, cache/temp/data writes và shutdown đúng với UID mặc định.
- [ ] Negative tests chứng minh không ghi/rename/replace code/config, không đọc secret hoặc host data ngoài quyền.
- [ ] Mỗi phép thử ghi expected, observed, deny reason, image digest, runtime/node/volume policy và owner; không ghi PASS giả.
- [ ] Test volume/`fsGroup`/CSI thực hiện trên backend tương đương production; không suy từ Docker local run.
- [ ] Có pipeline gate cho root user/privileged override, insecure file modes, secret-in-layer và image provenance drift.
- [ ] Có canary và guardrails theo lỗi permission, restart, latency, write failures, disk quota và resource pressure.
- [ ] Có alert về thay đổi UID/GID, rootfs/mount policy, writable code path, release digest, Pod securityContext và init container quyền cao.
- [ ] Playbook sự cố phân biệt lỗi DAC/LSM/volume với dấu hiệu RCE/tampering, có bảo toàn evidence, rollback và credential rotation khi cần.
- [ ] Mọi ngoại lệ dùng UID 0 hoặc file/path writable ngoài baseline có lý do chức năng, owner, phê duyệt, thời hạn, test và kế hoạch giảm quyền.

## Kết luận

**Thiết kế image an toàn đòi hỏi phân định chính xác ai là process đang chạy, file nào được đọc/chạy và thư mục nào thật sự cần ghi.** `USER` xác định người dùng mặc định; `WORKDIR` đặt current working directory; `COPY --chown` và các thao tác tạo file quyết định metadata của image. Không có chỉ thị nào trong số đó thay thế cho việc kiểm tra **Linux DAC/ACL, quyền directory cha, runtime UID/GID, volumes, user namespaces hoặc read-only root filesystem**.

Trong `DEVSECOPS_CONTAINER_SECURITY`, nguyên tắc hiệu quả là **build bằng quyền phù hợp, chạy bằng non-root, giữ code/config bất biến, tách writable state, loại secret khỏi layers, kiểm thử các quyền được phép và bị cấm, rồi enforce bằng deployment/admission/runtime monitoring**. Một image có default non-root nhưng cho ứng dụng sửa toàn bộ code, một PVC sai ownership hoặc một Pod được override sang privileged vẫn cần khắc phục. Bằng chứng đáng tin phải bao phủ **image cuối cùng, process thực tế, filesystem đã mount và chức năng ứng dụng**; chỉ như vậy việc giảm quyền mới vừa bảo mật vừa vận hành được.
