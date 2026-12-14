# Thiết lập quyền tệp bằng COPY --chown và --chmod

## 1. Vì sao quyền tệp phải được thiết kế ngay khi build image?

Một Dockerfile có thể chọn base image được xác minh, chạy non-root, dùng seccomp và giới hạn Linux capabilities. Tuy vậy, nếu file ứng dụng không có quyền thực thi, chương trình không khởi động; nếu cấu hình có quyền ghi quá rộng, một tiến trình không đáng tin có thể thay đổi những gì dịch vụ nạp vào bộ nhớ. **Ownership và permission bits của file là một phần của thiết kế bảo mật container**, không phải bước chỉnh sửa tùy hứng sau cùng.

Hãy xem ví dụ:

~~~dockerfile
FROM alpine:3.20
WORKDIR /opt/app
COPY app.sh ./app.sh
USER 10001:10001
CMD ["./app.sh"]
~~~

Image có thể build thành công nhưng script không chạy được vì thiếu execute bit. Sửa bằng `RUN chmod -R 777 /opt/app` có thể khiến chương trình chạy nhưng đồng thời mở quyền ghi và thực thi không cần thiết.

Dockerfile cung cấp hai cờ hữu ích cho lệnh `COPY` trong **Linux container builds**:

- **`--chown`**: chỉ định owner UID và group GID cho nội dung được copy vào image.
- **`--chmod`**: áp quyền truy cập theo mode octal khi dữ liệu được copy, không cần bước `RUN chmod` riêng cho chính file đó.

Hai cờ cho phép diễn đạt ý định: *file ứng dụng thuộc về ai, được đọc/ghi/thực thi bởi principal nào*, ngay ở bước đóng gói. Trong chương **Dockerfile an toàn** thuộc module **DEVSECOPS_CONTAINER_SECURITY**, chúng liên quan đến mục tiêu bảo vệ từ **build image, SBOM, registry, chạy workload non-root/rootless, Pod securityContext, mounted secrets, giám sát và ứng phó sự cố**.

**Thông điệp trọng tâm:** đặt quyền tối thiểu ngay ở `COPY`, xác minh bằng process không đặc quyền và phân biệt quyền trong image với quyền của volume được gắn tại runtime.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Hiểu cú pháp `COPY --chown`, `COPY --chmod`, nguồn file và đích copy.
2. Phân biệt UID/GID dạng số và dạng tên, hiểu cách builder tra `/etc/passwd` và `/etc/group`.
3. Chọn permission bits cho file cấu hình, executable, directory và dữ liệu cần ghi.
4. Sử dụng hai cờ đồng thời và trong multi-stage `COPY --from`.
5. Phân biệt owner/mode trong image với process identity, rootless user namespace và bind mount/PVC.
6. Viết Dockerfile an toàn cho ứng dụng non-root, kể cả final image tối giản.
7. Tự kiểm tra owner/mode, quyền đọc, ghi và thực thi bằng dữ liệu lab giả.
8. Đưa permission checks vào CI và phân tích lỗi `Permission denied` mà không bật `privileged` hay `chmod 777`.

## 2. Mô hình ba lớp: image, process và backing filesystem

~~~mermaid
flowchart TD
    A["COPY --chown / --chmod"] --> B["Owner + mode của file trong image"]
    C["USER / runAsUser / runAsGroup"] --> D["UID/GID của process"]
    U["Rootless / user namespace mapping"] --> D
    B --> E["Linux DAC + ACL"]
    D --> E
    V["Volume, bind mount, idmapped mount"] --> E
    E --> L["SELinux / AppArmor / mount flags"]
    L --> R{"Read / write / exec?"}
~~~

Cần phân biệt:

| Thành phần | Quyết định điều gì? | Ví dụ |
|---|---|---|
| `COPY --chown` | UID/GID lưu trong metadata của file đã copy | `0:10001` |
| `COPY --chmod` | Mode bits của file đã copy | `0440` |
| `USER` | UID/GID mặc định của tiến trình khi container chạy | `10001:10001` |
| Kubernetes `runAsUser/runAsGroup` | Runtime process identity; có thể override image `USER` | `10001` |
| User namespace | Ánh xạ UID/GID giữa namespace và host | Container UID 10001 có thể là host subordinate UID |
| Filesystem/ACL | Permission theo UID, GID và ACL thực tế | Owner/group/other, POSIX ACL |
| Volume mount | Có thể che path của image, đưa dữ liệu khác vào | PVC mount trên `/data` |
| LSM/mount flags | Ràng buộc bổ sung | SELinux, AppArmor, `ro`, `noexec` |

Ví dụ một file config trong image có metadata:

~~~text
/opt/app/settings.toml
UID owner: 0
GID group: 10001
Mode:      0440

Application:
UID:       10001
GID:       10001
~~~

Application không phải owner nhưng có thể **đọc nhờ group**; không có bit ghi theo mode. Nếu file có owner UID 10001 với mode `0644`, app lại có quyền ghi với tư cách owner. Cấu hình **root-owned, group-readable** thường thể hiện ý định “app được đọc nhưng không được sửa” rõ hơn.

Đây chỉ là DAC: quyền còn phụ thuộc capabilities, supplementary groups, mount, SELinux/AppArmor và trạng thái root filesystem.

### 2.1. Chown trong image không chỉnh quyền volume trên host

Giả sử image có `/data` thuộc UID 10001, mode `0750`. Khi Kubernetes/PVC hoặc Docker bind mount một filesystem khác vào `/data`, **quyền của backing volume** sẽ chi phối dữ liệu thực mà app thấy; metadata trong image bị che bởi mount không tự sửa volume.

### 2.2. Mode 0400 không bảo vệ secret đã bake vào image

Một private key được `COPY --chmod=0400` vào image vẫn có thể nằm trong layer blob. Người được phép pull/export image có thể phân tích các layer, bất kể process non-root không đọc được file lúc chạy. **Không COPY credential thật vào image**. Sử dụng BuildKit secret mounts cho bước build cần secret và secret delivery tại runtime theo chính sách.

## 3. Cú pháp của COPY --chown và --chmod

### 3.1. Mẫu cơ bản

~~~dockerfile
COPY --chown=10001:10001 --chmod=0644 app.conf /opt/app/app.conf
COPY --chown=10001:10001 --chmod=0755 start.sh /opt/app/start.sh
~~~

Ý nghĩa:

- `--chown=10001:10001` đặt owner UID và group GID của các entry được copy.
- `--chmod=0644` cho owner đọc/ghi, group và other chỉ đọc.
- `--chmod=0755` thêm execute bit cho owner/group/other.
- `app.conf` và `start.sh` phải có trong build context hoặc nguồn copy đã được chỉ định; `.dockerignore` có thể loại chúng.
- Đích là đường dẫn trong build stage hiện tại, không phải đường dẫn trên host.

Các dạng cú pháp khái niệm:

~~~text
COPY [--chown=<user>:<group>] [--chmod=<octal>] <src> ... <dest>
COPY --from=<stage> [--chown=<user>:<group>] [--chmod=<octal>] <src> <dest>
~~~

Các placeholder ở trên là mô tả cú pháp, không phải shell commands. Với Dockerfile frontend hiện đại, `--from` có thể trỏ tới stage, image hoặc named context theo cơ chế hỗ trợ.

### 3.2. Dùng tên user/group

~~~dockerfile
FROM alpine:3.20
RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app
WORKDIR /opt/app
COPY --chown=app:app --chmod=0644 config.yaml ./config.yaml
USER app:app
~~~

Khi dùng `app:app`, builder resolve tên từ thông tin tài khoản/nhóm **trong rootfs của image đích ở bước COPY**, thông thường là `/etc/passwd` và `/etc/group`. Nó **không** sử dụng username của máy developer. Nếu tên không tồn tại trong image, build có thể thất bại.

Việc tạo user phải xảy ra **trước bước dùng tên đó** trong image đích. Hơn nữa, base image được cập nhật có thể thay entry UID/GID hoặc tên tài khoản; vì vậy những dự án cần ID cố định thường dùng numeric IDs hoặc tạo account rõ ràng.

### 3.3. Dùng UID/GID dạng số

~~~dockerfile
COPY --chown=10001:10001 --chmod=0555 --from=build /out/service /service
USER 10001:10001
~~~

Numeric IDs không cần name lookup. Đây là lựa chọn hữu ích khi final image là `scratch` hoặc distroless tối giản không có account database đầy đủ.

Một số dạng `--chown` cho phép chỉ định user hoặc user:group, bằng tên hoặc số, với quy tắc mặc định khi thiếu group. Để dễ review và giảm ambiguity, **ưu tiên chỉ rõ cả UID và GID**.

### 3.4. Giới hạn nền tảng

- `--chown` và `--chmod` trong Dockerfile phục vụ chủ yếu **Linux container builds**; Windows container permissions/ACL khác về bản chất.
- `--chmod` dùng mode **octal** trong phạm vi Dockerfile frontend được hỗ trợ. Không mặc định cú pháp symbolic `u=rw,g=r` như lệnh shell `chmod` được chấp nhận.
- Không suy từ kết quả build của một builder rằng tất cả Docker/Buildx/BuildKit versions xử lý flags giống hệt.
- `COPY` chỉ đặt metadata cho các đối tượng được copy; nó không tự điều chỉnh tất cả files trong base, host path, PVC hay directory ngoài phạm vi copy.

## 4. Quyền octal: đọc, ghi, thực thi và traverse

### 4.1. Ba nhóm owner/group/other

~~~text
             Owner      Group      Other
Permission   rwx        rwx        rwx
Bit value    4+2+1      4+2+1      4+2+1
~~~

- `r = 4`: đọc file hoặc liệt kê tên mục của directory.
- `w = 2`: thay nội dung file; với directory, tạo/xóa/đổi tên entry khi có quyền khác phù hợp.
- `x = 1`: thực thi file; với directory, **đi qua/tìm entry** (traverse/search).

| Mode | Owner | Group | Other | Mục đích phổ biến |
|---|---|---|---|---|
| `0644` | rw | r | r | Tệp public config không thực thi |
| `0640` | rw | r | không | File owner ghi, group đọc |
| `0600` | rw | không | không | File riêng cho một owner |
| `0440` | r | r | không | Config chỉ đọc theo permission bits |
| `0400` | r | không | không | Chỉ owner đọc |
| `0755` | rwx | rx | rx | Executable/directory cần truy cập rộng |
| `0750` | rwx | rx | không | Directory có nhóm được duyệt |
| `0700` | rwx | không | không | Directory riêng của owner |
| `0555` | rx | rx | rx | Executable không có write bits |
| `0777` | rwx | rwx | rwx | Không nên là giải pháp mặc định cho lỗi permission |

Những mode trên phản ánh DAC cơ bản, không diễn tả hết ACL, LSM, filesystem mount flags hoặc quyền root/capabilities.

### 4.2. File và directory không dùng cùng một cách hiểu

Một directory có mode `0644` có thể có quyền đọc tên mục nhưng **không có bit traverse** để mở file bên trong. Nếu copy toàn bộ thư mục với `--chmod=0644`, các entry directory có thể trở nên không thể đi qua đối với process thiếu quyền đặc biệt, tùy cách builder áp mode.

Ví dụ trạng thái dễ review:

~~~text
/opt/app/                  0755 directory
/opt/app/config/           0755 directory
/opt/app/config/app.toml   0440 file (owner 0, group 10001)
/opt/app/bin/              0755 directory
/opt/app/bin/start.sh      0550 file (owner 0, group 10001)
~~~

App UID/GID 10001 có thể traverse directories, đọc config qua group và execute script qua group, nhưng không ghi vào file đó theo mode.

### 4.3. Quyền của mọi directory cha đều liên quan

Để mở `/opt/app/config/app.toml`, process cần quyền search/traverse trên `/opt`, `/opt/app` và `/opt/app/config`. Vì thế `stat` một file cuối chưa đủ để phân tích mọi `Permission denied`.

~~~bash
stat -c '%u:%g %a %n' /opt/app/config/app.toml
namei -l /opt/app/config/app.toml
~~~

`namei` có thể không có trong image tối giản; dùng môi trường debug được phê duyệt. Không cài thêm công cụ đặc quyền chỉ để sửa lỗi permission tạm thời.

### 4.4. Vì sao 0440 chưa đủ để đảm bảo bất biến?

Một file thuộc chính UID ứng dụng có thể bị owner thay mode nếu filesystem và policy cho phép, kể cả khi mode ban đầu không có write bit. Khi app phải đọc config nhưng **không được sửa**, xem xét owner UID 0, group GID của app, mode `0440`, application non-root, drop capabilities và rootfs read-only.

Dù vậy, đây vẫn không phải đảm bảo chống một container có host-level privileges hoặc khả năng truy cập artifact từ registry.

## 5. Những cơ chế khác không được thay thế bởi COPY flags

| Cơ chế | Ảnh hưởng | Điều COPY flags không làm |
|---|---|---|
| `USER` / `runAsUser` | Danh tính process | Không tự thay ownership của mọi file |
| `umask` | Mode mặc định khi process tạo file mới | Không thay mode file đã COPY từ trước |
| Supplementary groups | Có thể mở rộng quyền theo group | `--chown` không tự thêm process vào group |
| POSIX ACL | Quyền bổ sung và ACL mask | `--chmod` không thay một chính sách ACL phức tạp của PVC |
| SELinux/AppArmor | Kiểm tra mandatory access | Owner/mode đúng không loại bỏ denial LSM |
| `CAP_DAC_OVERRIDE`, `CAP_FOWNER` | Có thể ảnh hưởng kiểm tra DAC/chmod trong phạm vi hợp lệ | Phải giảm capabilities ở runtime riêng |
| Read-only rootfs | Chặn sửa root filesystem qua mount theo policy | Một mode read-only trên file không tương đương ro mount |
| User namespace | Ánh xạ UID/GID giữa container và host | Numeric ID trong image không luôn bằng numeric ID host |
| Backend NFS/SMB/CSI | Quyền từ storage server/driver | `COPY` không quản lý ACL/identity bên server |

Khi một lệnh đọc thất bại, xác định **process UID/GID + mapping + directory traverse + mode/ACL + LSM + mount** trước khi thay quyền.

## 6. Thiết kế config root-owned, group-readable cho app non-root

Ví dụ Dockerfile sử dụng file giả `settings.toml` và script không chứa secret:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app

RUN mkdir -p /opt/app/bin /opt/app/config \
 && chmod 0755 /opt/app /opt/app/bin /opt/app/config

COPY --chown=0:10001 --chmod=0440 config/settings.toml /opt/app/config/settings.toml
COPY --chown=0:10001 --chmod=0550 scripts/entrypoint.sh /opt/app/bin/entrypoint.sh

USER 10001:10001
WORKDIR /opt/app
ENTRYPOINT ["/opt/app/bin/entrypoint.sh"]
~~~

Nếu `entrypoint.sh` có shebang `#!/bin/sh`, Alpine có shell tương ứng. Trên image `scratch`, thiếu shell sẽ khiến script không chạy, dù mode `0550` đúng.

Quyết định:

- **Config:** UID 0/GID 10001/mode `0440`, app đọc qua group; không có write bit cho nhóm.
- **Entrypoint:** UID 0/GID 10001/mode `0550`, app execute qua group.
- **Directory:** đủ execute để app traverse, nhưng không có write đối với app trong ví dụ.
- **User:** UID/GID 10001, không phải UID 0.
- **Dữ liệu động:** không ghi trong `/opt/app`, mà dùng scratch/volume có quyền riêng.

Nếu app cần ghi log, ưu tiên stdout/stderr. Nếu app cần database/uploads/cache, bố trí writable mount riêng và kiểm tra owner/mode của mount khi chạy. **Không nâng app lên root để giải quyết file permission.**

## 7. Multi-stage và COPY --from

### 7.1. Đặt metadata khi chuyển output sang final stage

~~~dockerfile
# MẪU KIẾN TRÚC - digest và lệnh build phải thay bằng giá trị thật.
FROM example.registry/approved/compiler:release@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY . .
RUN build-command --output /out/service

FROM example.registry/approved/runtime:release@sha256:<RUNTIME_DIGEST> AS final
COPY --from=build --chown=10001:10001 --chmod=0555 /out/service /usr/local/bin/service
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/service"]
~~~

Đây là template **không chạy nguyên mẫu**. Mục tiêu là chứng minh output ở builder có thể thuộc root/mode khác, nhưng file ở final được đặt owner/mode theo yêu cầu non-root ngay tại bước `COPY --from`.

Nếu final dùng `scratch`, application binary phải phù hợp kiến trúc và có đủ các dependency cần thiết; các file CA/timezone có thể vẫn cần copy nếu ứng dụng sử dụng chúng.

### 7.2. So sánh với RUN chown/chmod

~~~dockerfile
# Cách A:
COPY service /service
RUN chown 10001:10001 /service && chmod 0555 /service
~~~

~~~dockerfile
# Cách B:
COPY --chown=10001:10001 --chmod=0555 service /service
~~~

Cách B rõ ý định hơn và thường tránh một lệnh `RUN`, có thể giảm một filesystem diff/layer bổ sung tùy builder. Trên một số storage drivers, `RUN chown/chmod` có thể kích hoạt copy-up metadata/file; cần đo thực tế, không hứa một mức tối ưu cố định.

**Giới hạn:** nếu nguồn `service` đã chứa secret hoặc private data, cả hai cách đều đưa **nội dung file đó** vào artifact. COPY flags không làm sạch nội dung.

### 7.3. Builder image vẫn là một phần chuỗi cung ứng

Builder cache, compiler, remote downloads và credentials có thể ảnh hưởng artifact. Chỉ copy binary cuối giúp giảm bề mặt runtime nhưng không tự chứng minh builder đáng tin. Cần provenance, SBOM, scan build/final output, quản lý build secrets và registry policy.

## 8. Chọn quyền riêng cho directory, file và binary

### 8.1. Tránh một chmod cho cả cây thư mục

~~~dockerfile
# RỦI RO: tất cả entry trong tree có thể chịu mode không phù hợp.
COPY --chown=10001:10001 --chmod=0644 assets/ /opt/app/assets/
~~~

`0644` không có execute bit để traverse directory. Nếu builder áp mode này cho directories được copy, app có thể không mở file bên dưới. Trường hợp cần copy tree hỗn hợp nên:

1. Chuẩn bị file tree với owner/mode đúng theo từng loại ở một builder stage.
2. Nếu chỉ có vài file, tách `COPY` riêng cho config, script và binary.
3. Giữ directory cha có mode cho phép traverse nhưng giới hạn quyền ghi.
4. Kiểm tra output image bằng `stat` và thử đọc/chạy với UID/GID production.
5. Tách writable data directory/volume khỏi application code.

### 8.2. Phân biệt execute permission và interpreter

`COPY --chmod=0755 start.sh ...` không bảo đảm script chạy. Nếu shebang trỏ `/bin/bash` mà final image chỉ có `/bin/sh`, runtime vẫn thất bại. Tương tự, ELF binary có thể cần dynamic linker/libs không có trong image. Permission đúng là **một điều kiện cần**, không phải toàn bộ điều kiện.

### 8.3. Đừng cấp execute cho config hoặc certificate

Config file cần đọc; executable cần execute. Việc đặt `0755` cho mọi file để “đảm bảo không lỗi” làm khó audit và không giảm rủi ro. Dùng mode theo nhiệm vụ của file, giải thích các ngoại lệ đặc biệt.

## 9. BuildKit và giá trị --chmod

### 9.1. Octal mode

Các dạng hay dùng:

~~~dockerfile
COPY --chmod=0644 public-config.yaml /opt/app/public-config.yaml
COPY --chmod=0440 private-settings.toml /opt/app/private-settings.toml
COPY --chmod=0755 tools/healthcheck.sh /usr/local/bin/healthcheck.sh
~~~

Permission là **giá trị bát phân**. Không mặc định một biểu thức như `--chmod=u=r,g=r,o=` sẽ được frontend hiện tại chấp nhận.

### 9.2. Nội suy ARG từ Dockerfile syntax phù hợp

Tài liệu Docker ghi nhận khả năng nội suy biến build trong `--chmod` từ Dockerfile syntax 1.10:

~~~dockerfile
# syntax=docker/dockerfile:1.10
FROM alpine:3.20
ARG FILE_MODE=0644
COPY --chmod=$FILE_MODE public.txt /opt/app/public.txt
~~~

Khi dùng tính năng này, pin/quản lý Dockerfile frontend và kiểm tra builder thực tế. **Build ARG không phải vị trí lưu secret**. Đừng mở cho bất kỳ caller truyền `FILE_MODE=0777` mà không có policy allowlist.

### 9.3. Special bits và rủi ro

Các mode như `04755` có setuid bit và có thể làm tăng rủi ro quyền nếu executable, filesystem, namespace và runtime policy cho phép. Không sử dụng special mode làm lối tắt. Giảm `CAP_SETUID`/`CAP_SETGID` và các quyền khác theo nhu cầu thực tế; xem xét `no-new-privileges` và `nosuid` mount khi phù hợp.

### 9.4. Source code / context phải được quản lý

`COPY --chmod` chỉ thao tác trên file đã nhận từ context/stage. Nó không ngăn `COPY . .` đưa `.env`, private keys hoặc local cache vào image. Cần `.dockerignore`, selective COPY, BuildKit secret mount, kiểm tra layer/history và CI rule độc lập.

## 10. Các lỗi thường gặp cần nhận biết

| Triệu chứng / anti-pattern | Vì sao sai hoặc nguy hiểm | Cách xử lý |
|---|---|---|
| `COPY --chown=app:app` nhưng chưa tạo user | Name lookup ở image đích có thể thất bại | Tạo account trước hoặc dùng numeric IDs |
| `COPY --chmod=0644 scripts/start.sh` | Script thiếu execute bit | Cấp đúng `0550`/`0755`, kiểm tra shebang |
| `COPY --chmod=0755 config.yaml` | Execute bit không cần thiết | Dùng `0440`, `0640` hay `0644` theo nhu cầu |
| `COPY --chmod=0644 directory/` | Directory có thể mất traverse permission | Tách mode file/dir, test từng path |
| `COPY --chown=10001:10001 --chmod=0644 config` | App là owner nên có thể ghi | Root-owned/group-readable config khi cần bất biến |
| `COPY secret.key` rồi `--chmod=0400` | Secret vẫn nằm trong image layer | Không bake secrets, dùng secret mounts |
| `RUN chmod -R 777 /app` | Writable/executable quá rộng | Chỉ cấp quyền đúng entry |
| `USER root` để chữa lỗi đọc config | Nâng toàn bộ quyền app | Sửa group/owner/mode phù hợp |
| Chỉ test lệnh với UID 0 | Che lỗi DAC của process production | Dùng UID/GID thực và negative tests |
| Đã `COPY --chown` nhưng PVC permission lỗi | PVC che image directory, owner storage khác | Kiểm tra PVC/CSI/ACL/`fsGroup` |
| Mode đúng mà vẫn `Permission denied` | ACL, directory cha, LSM hoặc mount có thể chặn | Đọc full permission context |
| Dùng `--chmod` không được parser chấp nhận | Frontend/builder chưa hỗ trợ hoặc mode sai cú pháp | Kiểm tra syntax directive và phiên bản |

Các lệnh chữa lỗi cần có **phạm vi tối thiểu**. Đừng chạy `chmod 777`, `chown -R` trên shared production volume, tắt SELinux hay chuyển sang privileged để ép test đi qua.

## 11. Rootless, user namespaces và quyền thực tế trên host

### 11.1. Ba UID khác nhau có thể cùng tồn tại

1. **UID trong image:** ví dụ file được `COPY --chown=10001:10001`.
2. **UID của process trong container:** ví dụ `USER 10001:10001`, có thể bị runtime override.
3. **UID nhìn từ initial user namespace của host:** có thể là subordinate UID nếu runtime sử dụng user namespace remapping.

Ví dụ **giả định**, không áp đặt lên mọi Docker/Podman:

~~~text
Host user chạy rootless engine: UID 1000
User namespace:
    container UID 0     -> host UID 1000
    container UID 10001 -> host UID 241072

OCI image file metadata: UID 10001 / GID 10001
Container process:       UID 10001 / GID 10001
Host backing store:      có thể sử dụng ánh xạ subordinate IDs
~~~

Vì thế khi kiểm tra file trực tiếp trong storage directory của rootless engine, người vận hành có thể thấy các owner số lớn. Đó không tự động là dấu hiệu bị chiếm quyền. Đọc mapping thật:

~~~bash
# Trong container/process được phép kiểm tra:
id
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

**Lưu ý:** cột ngoài của `uid_map`/`gid_map` là namespace cha trực tiếp; trong môi trường namespace lồng nhau, cần ghép ánh xạ nhiều cấp để suy ra host UID.

### 11.2. COPY --chown không biến application thành root host

Dùng `--chown=0:0` đặt file owner UID 0 **trong image**. Khi một container rootless có UID 0 ánh xạ thành host user UID 1000, điều đó không đồng nghĩa process có root privileges trong initial user namespace.

Ngược lại, nếu workload chạy rootful container không có user namespace và có đặc quyền cao, UID 0 bên trong có phạm vi nguy hiểm hơn. Vì thế dùng non-root process, drop capabilities, seccomp/LSM và mount controls dù image owner đã đặt hợp lý.

### 11.3. Đổi subordinate ranges có thể làm volume khác quyền

File trong OCI image theo mapping có thể được runtime quản lý khác với file trên host bind mount/PVC. Nếu chuyển rootless workload sang host có subordinate ranges khác, dữ liệu trên volume với numeric owners cũ có thể không còn thuộc process mới. `COPY --chown` ở image build **không phải công cụ migration filesystem ownership**.

Dữ liệu production cần inventory mapping, backup, migration/ACL hoặc idmapped mounts được backend hỗ trợ.

## 12. Kubernetes: runtime security context và volume mounts

### 12.1. Image default USER có thể bị override

Dockerfile:

~~~dockerfile
COPY --chown=0:10001 --chmod=0440 settings.toml /opt/app/settings.toml
USER 10001:10001
~~~

Pod security context:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 20002
  runAsGroup: 20002
~~~

Khi Pod dùng UID/GID 20002, file root-owned/group 10001/mode 0440 có thể **không đọc được** vì process không thuộc group 10001. Điều này có thể là một quyền bảo vệ đúng hoặc lỗi thiết kế deployment, tùy yêu cầu. Không sửa bằng `chmod 777`; thống nhất một **UID/GID contract** giữa image và manifests, xem supplementary groups nếu có.

### 12.2. Ví dụ Pod cho image có UID 10001

~~~yaml
# TEMPLATE: chỉ deploy sau khi thay image bằng digest hợp lệ đã được phê duyệt.
apiVersion: v1
kind: Pod
metadata:
  name: dockerfile-mode-lab
  namespace: image-permissions-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.org/approved/app@sha256:REPLACE_WITH_VERIFIED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
~~~

Mẫu này không tạo volume dữ liệu và không có secret; ứng dụng phải hoạt động được với root filesystem chỉ đọc. Nếu cần file tạm, cấp `emptyDir`/tmpfs hoặc volume đúng nhu cầu, không sửa toàn rootfs thành writable.

### 12.3. Kubernetes fsGroup là lớp quyền khác

`fsGroup` có thể ảnh hưởng quyền theo group trên một số loại volume, tùy kubelet/CSI driver và cluster. Nó **không phải công tắc sửa ownership của mọi file đã nằm trong OCI layers**.

Ví dụ:

~~~yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
~~~

Nếu file trong image có owner 0/group10001/mode 0440, hãy đánh giá process có đúng group 10001 không. Nếu PVC có owner và ACL riêng, hãy đánh giá `fsGroup` và storage backend. Đây là **hai đối tượng quyền riêng**.

### 12.4. Secret mount phải được review độc lập

Không dùng:

~~~dockerfile
# KHÔNG AN TOÀN:
COPY --chown=10001:10001 --chmod=0400 actual-database-password /opt/app/password
~~~

Mode 0400 không che file khỏi người có quyền pull image. Cấp secret bằng cơ chế runtime được phê duyệt, phân quyền tối thiểu, tránh log values và kiểm tra rotation/reload. Mount Secret có thể mang mode/owner khác với image; cần kiểm tra file thực tại runtime, không suy từ Dockerfile.

## 13. Khi nào chown một file cho app và khi nào giữ root-owned?

### 13.1. Ma trận lựa chọn

| Loại file | Owner/group ví dụ | Mode ví dụ | Giải thích |
|---|---|---|---|
| Config bất biến | `0:10001` | `0440` | App đọc bằng group, không là owner và không có bit ghi |
| Script chạy bởi app | `0:10001` | `0550` | App đọc/thực thi bằng group, không tự sửa script theo DAC |
| Public README/license | `0:0` | `0644` | Không nhạy cảm, không cần execute |
| Binary được chạy bởi app | `0:10001` | `0550` hoặc `0555` | Quyền execute đủ cho intended principals |
| Template cần app đọc | `0:10001` | `0440` | Hạn chế ghi tại runtime |
| File được app chủ động cập nhật | Owner app hoặc group hợp lệ | `0600`/`0660` tùy ngữ cảnh | **Thường nằm trong writable volume**, không phải bất biến trong image |
| Writable state directory | App/nhóm hợp lệ | `0700`/`0770` tùy chia sẻ | Đặt trong volume, kiểm tra backing store và quota |
| Secret thực | Không đưa vào image | Không áp dụng tại build | Sử dụng secret delivery runtime |

Đây là ví dụ thiết kế, không phải chuẩn bắt buộc cho mọi ứng dụng. Hệ thống có nhóm dùng chung, ACL và tenancy khác phải review cụ thể.

### 13.2. Vì sao owner UID 0 cho file config có thể hữu ích?

Nếu process ứng dụng là owner của file và rootfs writable, nó có thể được phép sửa file mode bằng `chmod` dù ban đầu không có write bit. Để giảm nguy cơ ứng dụng bị chiếm quyền thay đổi cấu hình, dùng file owner khác UID của app, hạn chế group, drop capabilities và đặt rootfs read-only khi phù hợp.

### 13.3. Không lạm dụng UID 0 trong image

Cho một file thuộc UID 0 **không bắt buộc** ứng dụng phải chạy UID 0. Đó là hai thuộc tính độc lập. Tuy nhiên một hệ thống yêu cầu tất cả file phải thuộc về app UID vì policy/platform cụ thể có thể chọn mô hình khác, miễn có biện pháp hạn chế quyền ghi và đã được đánh giá.

### 13.4. Để app ghi, cấp đúng directory

Không tạo file mutable trong `/opt/app` rồi `chmod 777` cả code directory. Tách:

~~~text
/opt/app/          code/config không writable
/tmp/              scratch, theo chính sách tmpfs/ephemeral
/var/lib/app/      writable volume/data, owner được quản trị
~~~

Nếu app cần lưu upload hoặc database lâu dài, xác minh volume/PVC, backup, encryption và quota; `COPY --chown` chỉ giải quyết phần file được bake vào image.

## 14. Lab A — Build image và xác minh file owner/mode

**Mục tiêu:** tự tạo một image lab có file config root-owned/group app/read-only và script thực thi; kiểm tra chúng với UID/GID không đặc quyền. Mọi dữ liệu chỉ là marker giả, không dùng credential thật.

### 14.1. Điều kiện an toàn

Thực hành trên Docker Engine/BuildKit đã được phép dùng. Không tự chuyển sang rootful Docker hoặc `sudo` khi nền tảng yêu cầu rootless. Image `alpine:3.20` mang tính minh họa; khi dùng cho sản phẩm thật cần pin digest đã được phê duyệt.

### 14.2. Tạo thư mục lab riêng

~~~bash
LAB_DIR="$(mktemp -d)"
chmod 700 "$LAB_DIR"
mkdir -p "$LAB_DIR/config" "$LAB_DIR/scripts"

cat > "$LAB_DIR/config/settings.toml" <<'EOF'
app_name = "permissions-lab"
environment = "demo"
EOF

cat > "$LAB_DIR/scripts/entrypoint.sh" <<'EOF'
#!/bin/sh
set -eu
id
stat -c '%u:%g %a %n' /opt/app/config/settings.toml
stat -c '%u:%g %a %n' /opt/app/bin/entrypoint.sh
cat /opt/app/config/settings.toml
echo "LAB_SUCCESS"
EOF
~~~

Không sử dụng `$HOME` hoặc một repository thật làm `LAB_DIR`; giữ đúng thư mục do `mktemp` tạo.

### 14.3. Dockerfile lab

~~~bash
cat > "$LAB_DIR/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app \
 && mkdir -p /opt/app/bin /opt/app/config \
 && chmod 0755 /opt/app /opt/app/bin /opt/app/config

COPY --chown=0:10001 --chmod=0440 config/settings.toml /opt/app/config/settings.toml
COPY --chown=0:10001 --chmod=0550 scripts/entrypoint.sh /opt/app/bin/entrypoint.sh

USER 10001:10001
WORKDIR /opt/app
ENTRYPOINT ["/opt/app/bin/entrypoint.sh"]
DOCKERFILE
~~~

File config không chứa token. `ENTRYPOINT` là script có shebang `#!/bin/sh`; Alpine cung cấp `/bin/sh`. Owner/group của script theo `0:10001` và mode `0550` cho phép app GID 10001 execute.

### 14.4. Build và chạy

~~~bash
docker build -t local/copy-permissions-lab:dev "$LAB_DIR"

docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/copy-permissions-lab:dev
~~~

Kết quả cần quan sát:

- `id` cho UID/GID 10001.
- `settings.toml` có UID 0, GID 10001, mode 440.
- `entrypoint.sh` có UID 0, GID 10001, mode 550.
- Ứng dụng đọc config được và in `LAB_SUCCESS`.
- Container chạy mà không cần root user hay writable root filesystem.

`stat -c %a` thường in mode không có số 0 dẫn đầu (ví dụ `440` và `550`). Điều đó không phải khác biệt quyền.

### 14.5. Negative test: không được đọc bằng user ngoài group

Thử với principal không được cấp quyền, vẫn bỏ capabilities:

~~~bash
docker run --rm --network none --cap-drop ALL \
  --security-opt no-new-privileges --user 20002:20002 \
  --entrypoint /bin/sh local/copy-permissions-lab:dev \
  -c 'if cat /opt/app/config/settings.toml >/dev/null 2>&1; then
        echo "FAIL: unauthorized user could read config"
        exit 1
      else
        echo "PASS: unauthorized user denied"
      fi'
~~~

Nếu test báo `FAIL`, cần xem owner/group, ACL, default capabilities và các thay đổi từ runtime. Không sửa bằng quyền world-readable nếu không có yêu cầu rõ ràng.

### 14.6. Negative test: app không được ghi config

~~~bash
docker run --rm --network none --cap-drop ALL \
  --security-opt no-new-privileges \
  --entrypoint /bin/sh local/copy-permissions-lab:dev \
  -c 'if printf "tamper\n" >> /opt/app/config/settings.toml 2>/dev/null; then
        echo "FAIL: app wrote readonly config"
        exit 1
      else
        echo "PASS: app write denied"
      fi'
~~~

Ở lần này không cần `--read-only` để thấy **DAC file mode** tự chặn ghi. Lần kiểm thử trước có `--read-only` xác minh tính tương thích với rootfs read-only. Hai test kiểm tra **hai lớp bảo vệ khác nhau**.

### 14.7. Dọn lab đúng phạm vi

~~~bash
printf 'Lab directory: %s\n' "$LAB_DIR"
ls -la "$LAB_DIR"
docker image rm local/copy-permissions-lab:dev

# Chỉ sau khi xác minh đây là thư mục lab chỉ chứa các file trên:
rm -f -- "$LAB_DIR/Dockerfile"
rm -f -- "$LAB_DIR/config/settings.toml"
rm -f -- "$LAB_DIR/scripts/entrypoint.sh"
rmdir -- "$LAB_DIR/config" "$LAB_DIR/scripts" "$LAB_DIR"
~~~

Không chạy phần dọn khi `LAB_DIR` bị mất hoặc trỏ sai. Không dùng `docker image prune -a` hay `docker system prune` trong môi trường dùng chung.

## 15. Lab B — Numeric UID thành công, tên chưa tồn tại thất bại

**Mục tiêu:** chứng minh tên user/group phải được resolve trong image tại thời điểm COPY, còn numeric IDs không cần tên. Dùng Dockerfile thử nghiệm; lỗi build dự kiến không phải lỗi bảo mật.

### 15.1. Context riêng

~~~bash
NAME_LAB="$(mktemp -d)"
chmod 700 "$NAME_LAB"
printf 'lab-public-data\n' > "$NAME_LAB/message.txt"

cat > "$NAME_LAB/Dockerfile.numeric" <<'EOF'
FROM alpine:3.20
COPY --chown=10001:10001 --chmod=0640 message.txt /message.txt
USER 10001:10001
CMD ["sh", "-c", "id; stat -c '%u:%g %a' /message.txt; cat /message.txt"]
EOF

cat > "$NAME_LAB/Dockerfile.name" <<'EOF'
FROM alpine:3.20
COPY --chown=missing_account:missing_group --chmod=0640 message.txt /message.txt
CMD ["sh"]
EOF
~~~

### 15.2. Build và so sánh

~~~bash
docker build -f "$NAME_LAB/Dockerfile.numeric" \
  -t local/numeric-owner-lab:dev "$NAME_LAB"
docker run --rm --network none --cap-drop ALL \
  local/numeric-owner-lab:dev

# Bước sau dự kiến FAIL vì tên account không tồn tại trong image:
docker build -f "$NAME_LAB/Dockerfile.name" \
  -t local/named-owner-lab:dev "$NAME_LAB"
~~~

Nếu builder nhận Dockerfile tên `missing_account` mà không có account database tương ứng, nó thường không thể xác định UID/GID, nên build thất bại. Mã lỗi/thông báo phụ thuộc builder version.

**Câu hỏi:** cách đúng là gì? Tạo account trước COPY trong image hoặc dùng numeric IDs phù hợp; không tạo account trên **host developer** để sửa lỗi name lookup của Dockerfile.

### 15.3. Dọn

Chỉ khi `NAME_LAB` còn là thư mục tạm đã kiểm tra, xóa đúng hai Dockerfiles và `message.txt`, rồi `rmdir`. Xóa image lab numeric bằng `docker image rm local/numeric-owner-lab:dev`. Không xóa image hoặc thư mục khác có tên gần giống.

## 16. Lab C — Quyền directory khác quyền file

**Mục tiêu:** phân biệt lỗi thiếu bit traverse (`x`) với lỗi file không có read permission.

### 16.1. Mẫu cần phân tích (không dùng dữ liệu nhạy cảm)

~~~dockerfile
FROM alpine:3.20
RUN mkdir -p /opt/app
COPY --chown=10001:10001 --chmod=0644 assets/ /opt/app/assets/
USER 10001:10001
CMD ["sh", "-c", "cat /opt/app/assets/public.txt"]
~~~

Nếu `--chmod=0644` được áp cho directories trong tree, process không có quyền đặc biệt có thể không traverse vào `/opt/app/assets`. **Owner là UID 10001 vẫn không thay thế execute bit của directory.**

### 16.2. Mẫu sửa bằng phân tách quyền

~~~dockerfile
FROM alpine:3.20
RUN mkdir -p /opt/app/assets \
 && chmod 0755 /opt/app /opt/app/assets

COPY --chown=0:10001 --chmod=0440 assets/public.txt /opt/app/assets/public.txt

USER 10001:10001
CMD ["sh", "-c", "cat /opt/app/assets/public.txt"]
~~~

Với file `assets/public.txt` nằm trong build context, app GID 10001 có thể đọc nội dung qua group. Directory cha cho phép traverse; app không có quyền ghi file. Sử dụng file mẫu không có secret thật.

### 16.3. Checklist kiểm tra

- `stat` directory phải thể hiện quyền `x` cần thiết cho intended user/group.
- `stat` file phải thể hiện read/execute riêng theo loại file.
- UID/GID của process phải khớp contract đã định.
- Negative test chứng minh UID/GID không được phép không đọc/ghi được.
- Nếu thiếu quyền dù mode đúng, xem ACL/LSM/mount flags thay vì nâng quyền.

## 17. Lab D — So sánh COPY metadata với bind mount ở runtime

**Mục tiêu:** thấy rằng một directory trong image có quyền đúng không tự sửa host data được mount lên nó.

### 17.1. Hai trạng thái khác nhau

~~~text
Image:
  /opt/app/data       owner 10001:10001, mode 0700

Host:
  /srv/application    owner khác, mode 0700

Runtime:
  bind mount /srv/application -> /opt/app/data
~~~

Ở runtime, filesystem mounted tại `/opt/app/data` có owner/mode thực tế của nguồn dữ liệu và mapping liên quan. `COPY --chown` đã áp cho một file trong image **không tự sửa backing directory host**.

### 17.2. Ví dụ chỉ với thư mục lab

~~~bash
MOUNT_LAB="$(mktemp -d)"
chmod 700 "$MOUNT_LAB"
printf 'fake-runtime-data\n' > "$MOUNT_LAB/message.txt"

# Chạy chỉ đọc, thay IMAGE_REF bằng image lab đã được phép dùng.
docker run --rm --network none --cap-drop ALL \
  --mount "type=bind,src=$MOUNT_LAB,dst=/mnt/lab,readonly" \
  IMAGE_REF \
  sh -c 'id; stat -c "%u:%g %a %n" /mnt/lab; cat /mnt/lab/message.txt'
~~~

Kết quả phụ thuộc UID/GID thực tế của process, rootless mapping, ACL và LSM. Nếu `Permission denied`, đó có thể là **kết quả hợp lý** của quyền host; không chạy `chmod 777` trên directory. Cần xác minh `MOUNT_LAB` trước khi dọn đúng file và directory lab.

## 18. Kiểm thử quyền trong CI mà không cần shell trong final image

### 18.1. Test tại build time và runtime

Nên có ít nhất:
 
1. **Build-time test:** owner/mode được tạo đúng theo Dockerfile và stage.
2. **Runtime functional test:** app UID/GID thực sự đọc file cần đọc và execute binary/script.
3. **Negative access test:** user/group không được phép bị từ chối.
4. **Rootfs read-only test:** app vẫn khởi động khi rootfs không writable.
5. **Volume test:** khi có mount, quyền được kiểm tra trên đúng storage backend.

### 18.2. Script kiểm tra trên image có shell

~~~bash
# Dùng image lab có /bin/sh và /usr/bin/stat hoặc BusyBox stat.
docker run --rm --network none --cap-drop ALL \
  --security-opt no-new-privileges --user 10001:10001 \
  --entrypoint /bin/sh IMAGE_REF \
  -c 'set -eu
      id
      stat -c "%u:%g %a %n" /opt/app/config/settings.toml
      test -r /opt/app/config/settings.toml
      test ! -w /opt/app/config/settings.toml'
~~~

Nếu thay `IMAGE_REF` bằng final distroless/scratch không có shell, **không cố ép container phải cài shell**. Có thể dùng stage test có tooling riêng, công cụ OCI image inspection được phê duyệt, hoặc kiểm tra file metadata từ image archive trong sandbox. Đừng thay final production artifact bằng bản debug rồi coi kết quả là hoàn toàn tương đương nếu test chạm các thành phần khác nhau.

### 18.3. Không chỉ tin vào Dockerfile source

Một `COPY --chown` trong Dockerfile không bảo đảm artifact đã được build với đúng Dockerfile/commit, không bị build args hoặc source contexts khác thay đổi. Bằng chứng CI cần gồm:
 
- Source commit, Dockerfile hash hoặc reference.
- Base digest, builder version/syntax.
- Final image manifest digest và platform.
- Output `stat`/positive-negative tests.
- Kết quả scan, SBOM/provenance và chữ ký theo chính sách.
- Deployment image digest/runtime identity khi kiểm tra production.

### 18.4. Multi-platform cần kiểm tra riêng

Một image index có thể chứa manifests cho `amd64` và `arm64`. Dockerfile không nhất thiết tạo output giống nhau nếu source/artifact/platform dependencies khác. Quyền file cần được kiểm tra trong từng platform artifact được phát hành; đừng dựa duy nhất trên kết quả từ máy builder `amd64`.

## 19. Chẩn đoán Permission denied theo từng lớp

~~~mermaid
flowchart TD
    A["Ứng dụng không đọc/ghi/chạy được file"] --> B{"Lỗi nào?"}
    B -->|"Permission denied"| C["id / uid_map / gid_map"]
    B -->|"Read-only file system"| RO["Kiểm tra mount ro/rootfs"]
    B -->|"Exec format error"| EX["Architecture / binary format"]
    B -->|"No such file/interpreter"| NF["Path, COPY, shebang, shared libraries"]
    C --> D["stat owner:group:mode + directory traverse"]
    D --> E{"DAC/group đúng?"}
    E -->|"Không"| F["Sửa --chown/--chmod cho đúng file hoặc storage policy"]
    E -->|"Có"| G["ACL, LSM, mount flags, capabilities, backend"]
    RO --> H["Dùng writable scratch/volume nếu nghiệp vụ cần"]
    EX --> T["Build/test đúng platform"]
    NF --> T
    F --> T
    G --> T
    H --> T
~~~

### 19.1. Các bước thu bằng chứng

~~~bash
# Trong container đang chạy, khi có các công cụ này:
id
cat /proc/self/uid_map
cat /proc/self/gid_map
stat -c '%u:%g %a %n' /opt/app/config/settings.toml
ls -ldn /opt /opt/app /opt/app/config
~~~

Nếu cần thông tin host/PVC, phối hợp với platform owner để xem `namei`, `getfacl`, mountinfo và logs SELinux/AppArmor. Không dump nội dung cấu hình chứa secret để debug permission.

### 19.2. Bảng lỗi điển hình

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| `COPY --chown=app:app` build fail | Image thiếu user/group `app` | Tạo account trong image hoặc numeric IDs |
| `COPY --chmod` bị parser từ chối | Syntax/frontend không hỗ trợ, mode sai | Kiểm tra Dockerfile syntax, builder docs |
| Script báo `Permission denied` | Thiếu execute bit trên file/directory hoặc mount `noexec` | Kiểm tra `stat`/mount; sửa đúng đối tượng |
| Script báo `not found` dù có file | Interpreter trong shebang hoặc dynamic linker thiếu | Kiểm tra shebang/libs, image family |
| App không đọc được config 0440 | Sai GID hoặc directory cha không traverse | Thống nhất group và parent permissions |
| Config 0644 vẫn bị sửa | App là file owner có write bit | Root-owned/group-readable hoặc read-only policy |
| App không ghi được /data | Bind/PVC che directory image, storage owner khác | Review mapping, CSI, ACL/`fsGroup` |
| Mode và UID đúng mà vẫn bị từ chối | SELinux/AppArmor, read-only mount, ACL | Kiểm tra policy/AVC/volume flags |
| File thấy UID số lớn ở host | Rootless subordinate ID mapping | Đọc `uid_map/gid_map`, không tự chown |
| CI pass nhưng Pod fail | Pod override UID/GID hoặc dùng volume khác | So sánh image test và actual securityContext |
| File config bị lộ trong image export | Đã COPY secret thật vào layer | Revoke/rotate và rebuild sạch; không đủ chỉ chmod |

## 20. Threat model: sai owner/mode tạo ra những đường tấn công nào?

### 20.1. Tài sản và đối thủ

Các tài sản cần bảo vệ trong final image:

- Executable và thư viện ứng dụng: không bị runtime process sửa trái phép.
- Cấu hình không nhạy cảm nhưng ảnh hưởng hành vi: endpoints, feature flags, certificate trust configuration.
- Templates, SQL migrations, policies và scripts được app sử dụng.
- File được quản lý trong writable data volume, nơi ứng dụng có quyền ghi có giới hạn.
- Runtime credentials và secrets **không được bake vào image**.
- Image digest, SBOM và provenance để xác minh artifact thực sự được dùng.

Đối thủ có thể là một attacker khai thác RCE trong application non-root, một thành phần khác trong cùng container/Pod, một principal được phép pull artifact, hoặc kẻ có quyền sửa Dockerfile/CI pipeline.

### 20.2. Các kịch bản cụ thể

| Kịch bản | Điều kiện | Hậu quả | Biện pháp phòng vệ |
|---|---|---|---|
| App bị RCE và sửa config | Config thuộc app UID, mode có owner-write | Persistence hoặc đổi đường gửi dữ liệu | Root-owned/group-readable, read-only rootfs, capability restrictions |
| App bị RCE và ghi script startup | Code directory writable | Chạy logic bị chỉnh khi process restart | Tách code/data, mode phù hợp, image immutable, monitoring |
| Người khác đọc config | Config có mode `0644` dù chứa dữ liệu nội bộ | Lộ thông tin cho process có cùng filesystem access | Group permission hẹp; secret phải đưa ra khỏi image |
| Builder cài binary có setuid bit | Build pipeline không review mode đặc biệt | Tăng attack surface ở môi trường cho phép | CI policy cấm special bits không cần thiết |
| Chown cho UID bất ngờ | Dockerfile sử dụng tên được base thay đổi | Sai principal truy cập | Numeric IDs có contract hoặc kiểm tra tên/ID sau build |
| Tên user thiếu trên scratch | `COPY --chown=app` nhưng không có passwd | Build fail | Numeric UID:GID |
| COPY directory với mode file | Directory mất traverse bit | App crash, SRE nới quyền sai | Tách quyền directory/file và positive/negative tests |
| Pod dùng UID khác image | `runAsUser` override, group sai | Permission denied hoặc phải mở quyền rộng | Image–manifest UID/GID contract |
| PVC che directory image | Volume owner khác image metadata | App không đọc/ghi được | Storage identity/ACL/fsGroup phù hợp |
| Rootless socket/user bị chiếm | Attacker kiểm soát engine hoặc host user | Có thể truy cập dữ liệu theo quyền user đó | Tách account, bảo vệ socket, mount minimal |
| Secret đưa vào COPY rồi chmod 0400 | Artifact chứa secret ở layer | Người có quyền pull vẫn có thể đọc blobs | BuildKit secret mount, runtime secret store, secret scanning |

### 20.3. Tại sao quyền tối thiểu giúp giảm blast radius?

Nếu attacker chỉ kiểm soát application process UID 10001, config owner UID 0/GID10001/mode0440 và executable owner0/mode0550, attacker có ít cơ hội sửa file ứng dụng theo DAC hơn so với mọi file mode0777. Tuy nhiên, attacker vẫn có thể:
 
- Đọc dữ liệu mà application hợp lệ được đọc.
- Gửi dữ liệu ra network nếu egress không được kiểm soát.
- Lạm dụng API tokens/secret mounts đã cấp.
- Ghi vào writable volume hợp lệ, làm cạn quota hoặc chèn nội dung độc hại.
- Khai thác lỗ hổng kernel/runtime nếu có.

**File permission là một lớp giảm hậu quả**, không thay thế ứng dụng an toàn, sandbox, mạng, secrets hay vulnerability management.

## 21. Policy as code cho file ownership/mode

### 21.1. Những quy tắc nên tự động hóa

- Final runtime image khai báo process non-root trừ ngoại lệ có đánh giá.
- Executables có execute bit cho intended UID/GID, không writable bởi app khi không cần.
- Config trong image không writable bởi process ứng dụng nếu mục tiêu là bất biến.
- Không có file world-writable `o+w` trong các application/config paths, trừ ngoại lệ cụ thể.
- Không có setuid/setgid executable không được duyệt.
- Các directories cho process chạy có traverse permission cần thiết.
- Không copy secret thật vào image; scan Dockerfile, build context, layers và history.
- Có test owner/mode cho **đúng artifact digest** và các target architectures.
- Pod runtime UID/GID nhất quán với image hoặc có supplementary groups phù hợp.
- Mount writable data được đánh giá độc lập với image `COPY`.

### 21.2. Ví dụ pseudo-policy

~~~yaml
# Đây là mẫu chính sách quản trị, không phải schema CI/Kubernetes chuẩn.
dockerfile_permissions_policy:
  runtime_user:
    require_non_root: true
    expected_uid: 10001
    expected_gid: 10001
  application_paths:
    - path: /opt/app/config/settings.toml
      expected_owner: 0
      expected_group: 10001
      expected_mode: "0440"
      required_read_by_uid: 10001
      forbid_write_by_uid: 10001
    - path: /opt/app/bin/entrypoint.sh
      expected_owner: 0
      expected_group: 10001
      expected_mode: "0550"
      required_execute_by_uid: 10001
      forbid_write_by_uid: 10001
  deny_world_writable: true
  deny_unapproved_setuid_setgid: true
  test_with_actual_runtime_identity: true
  test_directory_traversal: true
  verify_pod_security_context: true
  require_layer_secret_scan: true
~~~

Để triển khai, cần chuyển pseudo-policy sang các rule thật trong CI/admission/security testing, có người sở hữu và kiểm thử. Một số mode như `0755` của public executable hợp lệ nhưng không cần owner app. Không chặn máy móc tất cả file có owner UID 0: nhiều file root-owned lại được thiết kế an toàn khi app chạy non-root.

### 21.3. Mẫu kiểm tra shell trong lab

Với image Alpine đã build ở mục 14:

~~~bash
docker run --rm --network none --cap-drop ALL \
  --security-opt no-new-privileges \
  --entrypoint /bin/sh local/copy-permissions-lab:dev \
  -c 'set -eu
      [ "$(id -u)" = 10001 ]
      [ "$(id -g)" = 10001 ]
      [ "$(stat -c %u:%g /opt/app/config/settings.toml)" = 0:10001 ]
      [ "$(stat -c %a /opt/app/config/settings.toml)" = 440 ]
      [ "$(stat -c %u:%g /opt/app/bin/entrypoint.sh)" = 0:10001 ]
      [ "$(stat -c %a /opt/app/bin/entrypoint.sh)" = 550 ]
      test -r /opt/app/config/settings.toml
      test -x /opt/app/bin/entrypoint.sh
      test ! -w /opt/app/config/settings.toml
      echo POLICY_PASS'
~~~

Lệnh này cố ý sử dụng công cụ có sẵn trong lab image. Với final image không có shell hoặc `stat`, dùng image inspection/test runner được duyệt, không đưa shell/debug tools vào production chỉ để thỏa một test script.

### 21.4. Giới hạn của positive/negative tests

Một test `test ! -w` kiểm tra quyền theo trạng thái process và mount đang chạy, nhưng không chứng minh attacker với quyền rộng hơn, một user khác được cấp supplementary group, hoặc node đã bị compromise sẽ bị chặn. Vì thế:

- Test quyền với application principal.
- Test thêm một principal **không được phép**.
- Test môi trường production securityContext, không chỉ local Docker.
- Kiểm tra mount flags/LSM/capabilities khi cần.
- Đối chiếu file metadata với image digest đã được ký/promote.

## 22. Quy trình review Dockerfile trước khi merge

### 22.1. Đọc từ intent đến artifact

Một reviewer nên đi theo thứ tự:

1. **Xác định file classes:** executable, config, template, static assets, writable data.
2. **Xác định process identity:** image `USER` và runtime `runAsUser/runAsGroup`.
3. **Xác định nguồn copy:** build context, source stage, approved base, `.dockerignore`.
4. **Xác định owner/group:** dùng numeric IDs hoặc named user đã tạo trong image.
5. **Chọn mode riêng:** read, write, execute, directory traverse.
6. **Đánh giá LSM/ACL/mount:** quyền thực tế có thể khác image metadata.
7. **Kiểm tra bằng test:** cả hành vi cho phép và từ chối.
8. **Xác minh image được phát hành:** scan, SBOM/provenance, artifact digest, runtime rollout.

### 22.2. Bảng phân tích hai cách viết

**Cách A:**

~~~dockerfile
FROM alpine:3.20
COPY . /app
RUN chmod -R 777 /app
USER 10001
CMD ["/app/start.sh"]
~~~

Các điểm cần chặn/review:

- `COPY .` có thể kéo file dư/secret trong build context.
- `chmod -R 777` làm cả code và config world-writable/executable.
- `USER 10001` chỉ nêu UID; GID, owner file và directory traversal không được kiểm chứng.
- `start.sh` cần shebang/interpreter.
- Không có kiểm tra runtime read-only, scan hoặc policy đầy đủ.

**Cách B:**

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app \
 && mkdir -p /opt/app/config /opt/app/bin \
 && chmod 0755 /opt/app /opt/app/config /opt/app/bin

COPY --chown=0:10001 --chmod=0440 config/app.toml /opt/app/config/app.toml
COPY --chown=0:10001 --chmod=0550 bin/start.sh /opt/app/bin/start.sh

USER 10001:10001
WORKDIR /opt/app
ENTRYPOINT ["/opt/app/bin/start.sh"]
~~~

Cách B cho thấy owner, group và mode cụ thể cho từng file, không copy toàn bộ context. Nó vẫn cần `.dockerignore`, review base digest, kiểm thử nội dung script và mount policy. Những file `app.toml`/`start.sh` phải tồn tại trong context; `app.toml` không được chứa secret thật.

### 22.3. Dữ liệu thử nghiệm không phải dữ liệu production

Khi cần chứng minh file mode cho một file “nhạy cảm”, chỉ dùng marker giả như `LAB_ONLY_CONFIG`, không lấy token production. Permission checks nên kiểm tra **metadata và khả năng truy cập**, không in secret content vào logs.

## 23. Tình huống ứng dụng và câu hỏi ôn tập

### Tình huống 1 — Dockerfile dùng tên user chưa có

Dockerfile có `COPY --chown=service:service app.conf /app.conf` trước khi tạo account `service`.

**Câu hỏi:** Build lỗi có liên quan user host không?

**Gợi ý:** Không. Name lookup diễn ra trong image đích; tạo user trước hoặc dùng UID/GID số.

### Tình huống 2 — Script mode 0644

Process chạy non-root, file `entrypoint.sh` có mode 0644.

**Câu hỏi:** Lỗi thực thi khả dĩ và cách sửa nhỏ nhất?

**Gợi ý:** Thiếu execute bit cho process. Dùng `--chmod=0550` nếu script root-owned/group app, hoặc `0755` khi cần cho các principal khác; kiểm tra shebang.

### Tình huống 3 — Config thuộc app owner và mode 0644

Ứng dụng có quyền ghi config dù team định nghĩa “read-only”.

**Gợi ý:** Owner UID app có bit write. Đổi thành root-owned/group-readable và mode 0440, dùng readonly rootfs, drop capabilities; đánh giá yêu cầu thực.

### Tình huống 4 — Directory mode 0644

Team dùng `COPY --chmod=0644 templates/ /app/templates/` để “hạn chế ghi”. App không đọc được các file bên trong.

**Gợi ý:** Directory cần traverse bit. Tách quyền directory và file, kiểm tra kết quả builder và test runtime.

### Tình huống 5 — PVC che directory

Image đặt `/data` owner10001/mode0700, nhưng Pod `volumeMounts` gắn PVC vào `/data` và app không ghi được.

**Gợi ý:** Owner/mode của PVC quyết định; xem CSI, `fsGroup`, ACL, SELinux, userns. `COPY --chown` không sửa PVC.

### Tình huống 6 — Scratch và tên account

Final stage dùng `FROM scratch`, `COPY --chown=app:app`.

**Gợi ý:** `scratch` không có account database mặc định; dùng numeric IDs hoặc cung cấp/kiểm soát account database trước bước copy nếu kiến trúc thật sự cần.

### Tình huống 7 — Rootless UID lạ trên host

Trong container file owner10001 nhưng trên host storage có owner241072.

**Gợi ý:** Có thể do user namespace mapping. Đọc `uid_map`/`gid_map`, không tự `chown -R` host image storage.

### Tình huống 8 — Chỉ test trong container root

CI test bằng `docker run --user root` và báo thành công, nhưng Kubernetes `runAsUser: 10001` bị từ chối.

**Gợi ý:** Test phải dùng đúng UID/GID runtime, ít privileges và cùng volume/securityContext khi có thể. Root có thể che sai permission.

### Tình huống 9 — COPY secret với 0400

Team cho rằng token được bảo vệ vì `COPY --chmod=0400 token /app/token`.

**Gợi ý:** Nội dung vẫn nằm trong OCI layer, người được pull artifact có thể phân tích. Loại token khỏi image, rotate nếu đã lộ.

### Tình huống 10 — chmod trong build vs read-only rootfs

File config mode0440, nhưng Pod bị cấu hình chạy root với capabilities mở rộng và rootfs writable.

**Gợi ý:** Không thể chỉ dựa vào mode. Giảm quyền runtime, read-only rootfs, kiểm tra admission, capabilities và volume mount.

### Tình huống 11 — Multi-stage binary

Builder tạo binary với owner root/mode0755; final stage chạy UID10001.

**Gợi ý:** Dùng `COPY --from=build --chown=... --chmod=...` để đặt metadata đích; kiểm tra binary không chứa secrets và đủ runtime dependencies.

### Tình huống 12 — Đổi base image

Sau khi cập nhật base, tên `app` trỏ đến UID khác; build vẫn thành công nhưng filesystem khác số owner.

**Gợi ý:** Numeric IDs hoặc kiểm thử rõ contract `id`/`stat` trong CI. Review thay đổi base, SBOM và runtime compatibility.

## 24. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| “`--chown` quyết định user chạy ứng dụng.” | `USER`/runtime securityContext mới quyết định process identity. |
| “`--chmod=0400` biến secret trong image thành an toàn.” | Người có quyền pull/export image có thể lấy layer blobs. |
| “File owner UID 0 buộc app chạy root để đọc.” | Group-readable có thể cho non-root app đọc. |
| “`--chmod=0644` tốt cho mọi file.” | Executables và directories cần execute/traverse phù hợp. |
| “Chỉ cần chmod 777 khi gặp lỗi.” | Đây là mở rộng quyền quá mức, thường che nguyên nhân thật. |
| “Tên user luôn được resolve từ host.” | Builder dùng account database của image đích ở bước COPY. |
| “Có UID 10001 tức luôn là host UID 10001.” | User namespaces/rootless có thể remap sang subordinate IDs. |
| “Image /data owner đúng thì PVC /data cũng đúng.” | Volume có ownership và policy độc lập, có thể che image directory. |
| “`COPY --chmod` hỗ trợ mọi cú pháp của shell chmod.” | Hỗ trợ octal theo Dockerfile frontend; kiểm tra version trước khi dùng mở rộng. |
| “`--chmod=0440` đủ làm config bất biến trong mọi tình huống.” | Owner có thể chmod; mount writable, capabilities và LSM cũng liên quan. |
| “Multi-stage loại mọi rủi ro builder.” | Intermediate cache, toolchain và output vẫn cần kiểm soát. |
| “Pass test trên một UID nghĩa mọi principal bị giới hạn đúng.” | Cần positive và negative tests với đúng runtime context. |

## 25. Checklist bảo mật cho COPY flags

### Dockerfile và image

- [ ] Xác định nhóm file: config, script, binary, templates, static assets, state.
- [ ] Không dùng `COPY . .` khi có thể copy các nguồn chọn lọc.
- [ ] Có `.dockerignore` để loại credential/local cache/backups khỏi build context.
- [ ] Dùng UID/GID rõ ràng; tạo named account trước khi tham chiếu bằng tên.
- [ ] Với image tối giản/scratch, cân nhắc numeric IDs để không phụ thuộc passwd/group.
- [ ] Cấp mode octal phù hợp từng file, không dùng `0777` tùy tiện.
- [ ] Đảm bảo directories có traverse bit cho intended principal.
- [ ] Không cấp execute cho file chỉ là config nếu không cần.
- [ ] Cấu hình bất biến có owner/group/mode hạn chế quyền ghi của ứng dụng.
- [ ] Không COPY secrets thật vào image, bất kể mode.
- [ ] Khi multi-stage, xác minh owner/mode và nội dung artifact ở final stage.
- [ ] Chỉ dùng `COPY --chmod=$MODE` khi frontend hỗ trợ và CI kiểm soát mode hợp lệ.

### CI và build evidence

- [ ] Xác minh source commit, base digest và Dockerfile frontend version.
- [ ] Kiểm tra `stat` owner/group/mode trong **image đã build**.
- [ ] Test application non-root đọc/chạy file hợp lệ.
- [ ] Test principal không được cấp quyền bị từ chối.
- [ ] Test rootfs readonly khi kiến trúc yêu cầu.
- [ ] Với nhiều platform, có coverage cho từng artifact.
- [ ] Quét image layers/history/secrets và tạo SBOM/provenance khi phù hợp.
- [ ] Không log raw secret content để debug permission.
- [ ] Không deploy image khác digest với image đã test.

### Runtime và Kubernetes

- [ ] `USER` và `runAsUser/runAsGroup` thống nhất theo UID/GID contract.
- [ ] Drop capabilities thừa, dùng no-new-privileges và seccomp/LSM phù hợp.
- [ ] Phân biệt quyền image files và quyền PVC/host bind mounts.
- [ ] Xác minh `fsGroup`, supplementary groups, ACL và storage driver khi dùng volumes.
- [ ] Không tắt SELinux/AppArmor hoặc chuyển `privileged` chỉ để sửa lỗi.
- [ ] Writable state được tách khỏi code/config, có backup/quota khi cần.
- [ ] Secrets cấp tại runtime với least privilege và rotation.
- [ ] Có runbook để phân tích owner/mode/UID mapping/LSM/mount và khôi phục.

## 26. Tài liệu tham khảo

Các tài liệu chính thức sau giúp xác minh cú pháp và behavior theo phiên bản Docker/Kubernetes đang sử dụng:

1. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `COPY`, `--chown`, `--chmod`, `--from` và Dockerfile syntax directive.
2. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): copy artifacts giữa build và final stage.
3. [Docker — Building best practices](https://docs.docker.com/build/building/best-practices/): quản lý context, layer, cache và image tối thiểu.
4. [Docker — Build context](https://docs.docker.com/build/concepts/context/): `.dockerignore` và các nguồn file.
5. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts và SSH mounts thay cho bake token.
6. [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/): phạm vi quyền của engine/process trong user namespace.
7. [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `fsGroup`, capabilities và quyền volume.
8. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): giới hạn đặc quyền container ở cấp Pod.
9. [Linux man-pages — inode(7)](https://man7.org/linux/man-pages/man7/inode.7.html): metadata và file mode bits.
10. [Linux man-pages — chmod(2)](https://man7.org/linux/man-pages/man2/chmod.2.html): thay mode và quyền của chủ sở hữu.
11. [Linux man-pages — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): UID/GID mappings và capabilities scope.
12. [OCI Image Specification](https://github.com/opencontainers/image-spec): image filesystem layers và metadata.

## 27. Tổng kết

**`COPY --chown` đặt danh tính sở hữu của file được copy; `COPY --chmod` đặt các bit quyền tương ứng.** Hai cờ giúp Dockerfile thể hiện quyền tối thiểu ngay khi tạo filesystem layer, giảm nhu cầu dùng lệnh `RUN chown/chmod` phụ và hạn chế nguy cơ mở quyền theo kiểu `chmod 777`.

Ba nguyên tắc quan trọng nhất:

1. **Xác định process trước khi cấp quyền.** Biết UID/GID của application và Kubernetes securityContext, rồi đặt owner/group/mode cho từng file; không suy đoán từ tên `root` hoặc user host.
2. **Tách file bất biến khỏi dữ liệu writable.** Config root-owned/group-readable, executables có mode phù hợp, directories có traverse bit; writable state đặt ở volume có policy riêng.
3. **Kiểm tra artifact và runtime thực tế.** Dùng `stat`, positive/negative tests, rootfs readonly, kiểm tra bind/PVC và multi-stage output; không coi Dockerfile source là bằng chứng duy nhất.

Trong **DEVSECOPS_CONTAINER_SECURITY**, quyền file là một mắt xích của chuỗi **build an toàn → image có provenance/SBOM → registry được kiểm soát → Pod non-root và volumes hợp lý → runtime monitoring/ứng phó**. Mục tiêu cuối cùng không chỉ là “container chạy được” mà là **dịch vụ chỉ đọc, ghi và thực thi đúng những gì nó được phép**, có bằng chứng kiểm chứng được và không phải đánh đổi quyền host khi sửa lỗi.





