# Tạo người dùng thường và áp dụng USER đúng thời điểm

Một container không có nhân Linux riêng: tiến trình của nó sử dụng kernel của host và được kiểm tra quyền thông qua UID/GID, Linux capabilities, namespaces, seccomp, AppArmor/SELinux và cấu hình runtime. Nếu tiến trình ứng dụng chạy với **UID 0 (root) trong container** dù chức năng chỉ cần đọc mã nguồn và phục vụ HTTP, tổ chức đã cấp một mức quyền không cần thiết. Một lỗ hổng thực thi mã trong ứng dụng có thể khiến kẻ tấn công sử dụng chính danh tính và quyền mà tiến trình đang có.

Trong chương **Dockerfile an toàn** của học phần **DEVSECOPS_CONTAINER_SECURITY**, bài này hướng dẫn **tạo danh tính không đặc quyền và đặt lệnh `USER` ở đúng giai đoạn** để image có quyền mặc định hợp lý khi chạy. Nội dung liên hệ với thiết kế image, quét lỗ hổng, SBOM, registry, giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes và giám sát runtime: việc chạy non-root là một lớp bảo vệ quan trọng, nhưng **không thay thế** kiểm chứng nguồn image hoặc bảo mật host.

> **Nguyên tắc cốt lõi:** *Chỉ dùng root khi một thao tác build thật sự đòi hỏi; chuẩn bị sẵn quyền file và thư mục; chuyển về UID/GID không đặc quyền trước các bước thực thi ứng dụng và đặt danh tính non-root làm mặc định của final image.* Xác minh danh tính **đang chạy thực tế**, không chỉ tin Dockerfile.

Các tên registry và digest có dấu `<...>` trong ví dụ là placeholder nhằm minh họa cấu trúc. Chỉ build hoặc chạy image trong môi trường được cấp phép, bằng base image đã qua chính sách nguồn gốc, chữ ký/provenance, SBOM và vulnerability scanning của tổ chức. Một image có `USER 10001` không tự chứng minh rằng image đó đáng tin hay không chứa CVE.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **root trong container**, UID/GID số, primary/supplementary groups, user namespace và mối quan hệ với quyền file/capabilities.
2. Phân biệt **user được tạo trong image**, **giá trị `USER` trong image config** và **UID/GID thực tế của tiến trình do runtime thiết lập**.
3. Thiết kế thứ tự `FROM` → cài đặt package/tạo thư mục và user → `COPY --chown`/đặt permission → `USER` → lệnh chạy, tránh phải chuyển lại root sau khi harden.
4. Chọn giữa tên user và numeric UID/GID, xử lý các image không có `/etc/passwd` hoặc công cụ tạo user (distroless, `scratch`), và hiểu nhu cầu hỗ trợ arbitrary UID.
5. Thiết lập quyền file, thư mục ghi, volume/Secret và các điểm runtime như `/tmp`, `HOME`, log, cache và cổng mạng.
6. Phối hợp Dockerfile `USER` với `docker run --user` và Kubernetes `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup`, capabilities và `allowPrivilegeEscalation`.
7. Kiểm tra bằng chứng runtime, xử lý lỗi `permission denied` mà không nới đặc quyền tùy tiện, và đưa kiểm tra non-root vào CI/CD.

## 1. Vì sao chạy root trong container là một rủi ro?

### 1.1. UID 0 là đặc quyền theo ngữ cảnh, không phải “root host” trong mọi trường hợp

Trên Linux, UID 0 có những semantics đặc biệt gắn với các kiểm tra quyền; khả năng thực hiện từng thao tác còn phụ thuộc **Linux capabilities**, namespaces, LSM, seccomp, mount flags và cấu hình kernel. Container có thể chạy UID 0 nhưng thiếu nhiều capabilities, hoặc root bên trong **user namespace** được ánh xạ sang UID không đặc quyền trên host. Vì vậy hai câu sau đều quá đơn giản:

- “Root trong container luôn có toàn quyền root của host.”
- “Root trong container hoàn toàn an toàn vì đã có namespace.”

Điều cần đánh giá là **tiến trình có thể làm gì với những quyền thực sự được cấp**. Chạy non-root giảm một nhóm khả năng không cần thiết, nhưng không ngăn tiến trình đọc secret mà UID/GID/ACL cho phép, sử dụng token cloud được cấp hoặc gửi request qua network mà policy cho phép.

### 1.2. Một kịch bản đe dọa có điều kiện

Giả sử một API phục vụ HTTP trên cổng 8080 có lỗi xử lý input và tác nhân bên ngoài điều khiển được một phần luồng thực thi. Nếu process chạy root và có một mount writable, nó có thể sửa những file mà root được quyền ghi trong phạm vi namespace/mount. Nếu process chạy UID 10001 và chỉ có quyền ghi một thư mục dữ liệu cần thiết, nhiều thay đổi hệ thống có thể bị ngăn bởi quyền file; mức bảo vệ còn tùy capabilities và các cơ chế còn lại.

| Thành phần | Nếu quyền được cấp quá rộng | Giới hạn mong muốn |
| --- | --- | --- |
| UID/GID | Có thể truy cập file không phục vụ nghiệp vụ | Chạy UID/GID dành riêng, quyền file tối thiểu |
| Capabilities | Có thể thực hiện một số thao tác đặc quyền kernel | Drop mặc định và chỉ thêm quyền được chứng minh cần |
| Root filesystem | File chương trình/config có thể bị sửa | Rootfs read-only khi tương thích; code/config immutable |
| Volumes | Ghi/xóa dữ liệu ngoài phạm vi ứng dụng | Mount đúng dữ liệu và đặt ownership/ACL theo nhu cầu |
| Secrets | Đọc/ghi dữ liệu định danh nếu được mount quá rộng | Secret scope và ServiceAccount/RBAC tối thiểu |
| Host mounts/socket | Đường điều khiển host/runtime có thể được lộ | Không mount Docker/CRI socket, hostPath nhạy cảm |
| Network | Có thể gửi dữ liệu đến endpoint ngoài mục đích | Egress policy và kiểm soát API ứng dụng |

**Mục tiêu non-root:** hạ thấp hậu quả khi ứng dụng bị chiếm quyền và buộc những thao tác không cần thiết phải thất bại theo nguyên tắc least privilege. Không dùng non-root làm lý do bỏ quét CVE, kiểm soát registry hay runtime monitoring.

### 1.3. Thứ tự bảo vệ theo đường thực thi

~~~mermaid
flowchart TD
    A["Image base từ nguồn được kiểm chứng"]
    B["Build: chuẩn bị package và account"]
    C["Đặt owner/mode cho code và data"]
    D["Final image USER non-root"]
    E["Runtime: Pod/Docker securityContext"]
    F["Process effective UID/GID và capabilities"]
    G["DAC/ACL + LSM + seccomp + mount checks"]
    H["Ứng dụng và tài nguyên được phép"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

Sơ đồ cho thấy các **lớp quyết định quyền**, không phải thứ tự hook chính xác trong kernel. Một giá trị `USER` chỉ có hiệu lực mong muốn khi đường thực thi image → runtime → process không bị override và quyền tài nguyên tương thích.

## 2. UID/GID, tên user và quyền file: nền tảng để hiểu `USER`

### 2.1. Kernel xét numeric ID, tên chỉ là dữ liệu ánh xạ

Linux lưu UID/GID dưới dạng **số**. Tên như `app` hoặc `svc-orders` được tra qua `/etc/passwd`, `/etc/group` hoặc cơ chế NSS thích hợp. Ví dụ file passwd minh họa:

~~~text
app:x:10001:10001:App Service:/home/app:/usr/sbin/nologin
~~~

Các trường cho biết tên user, UID 10001, primary GID 10001, home và login shell theo dữ liệu user database. Dòng này **không tự cấp quyền lên file**; quyền vẫn dựa vào UID/GID, mode/ACL, mount và kiểm soát bổ sung.

Một process có thể chạy numeric UID 10001 dù image không chứa một tên user tương ứng trong `/etc/passwd`, nếu runtime chấp nhận numeric identity. Tuy nhiên thư viện/framework có thể gọi `getpwuid()`, tìm `HOME` hoặc dựa vào tên user, gây lỗi nếu không có bản ghi hoặc biến môi trường tương thích.

### 2.2. Mode file và thư mục quyết định thao tác nào

Ví dụ:

~~~text
drwxr-xr-x root root  /app
-r-xr-xr-x root root  /app/server
drwxr-x--- app  app   /var/lib/app
-rw------- app  app   /var/lib/app/state.json
~~~

Diễn giải:

- Process UID 10001 không cần sở hữu binary để **chạy** file khi quyền file/đường dẫn cho phép.
- Code/executable thuộc root và chỉ đọc/execute có thể tốt hơn việc cho app user tự sửa code.
- Directory cần quyền **execute/traverse** để đi qua path; quyền ghi directory liên quan tạo/xóa/đổi tên entry.
- Directory dữ liệu thực sự writable nên thuộc user/group thích hợp hoặc có ACL phù hợp; không cần `chmod 777`.

Người học cần phân biệt **owner của code** với **owner của nơi dữ liệu thay đổi**. Không nên `chown -R 10001:10001 /` hoặc cho ứng dụng sở hữu mọi file hệ thống.

### 2.3. Primary GID và supplementary groups

Process có một hoặc nhiều trường danh tính: UID thực/effective, GID thực/effective, và danh sách supplementary groups. Quyền group trên volume hoặc socket có thể mở đường truy cập mà UID không có. Hai tiến trình cùng UID nhưng khác supplementary groups không nhất thiết có quyền giống nhau.

Trong Dockerfile, `USER user:group` chỉ định user và group mặc định theo semantics builder/runtime. Khi chỉ định group rõ, đừng mặc định tất cả supplementary groups mà user có trong image vẫn được áp; hành vi có thể bị thay bởi runtime/config. Hãy quan sát `id`/`/proc/<pid>/status` và cấu hình platform thật.

### 2.4. Các UID/GID không phải một “chỉ số bảo mật” cố định

UID 1000, 10001 hoặc 65532 đều có thể là **non-root** nếu khác 0, nhưng không tồn tại một con số luôn an toàn hơn trong mọi môi trường. Nên:

- Chọn numeric ID theo quy ước tổ chức và tránh đụng ID đặc biệt/ứng dụng khác khi chia sẻ volume.
- Nếu có user namespace mapping, hiểu rằng **UID bên trong container không nhất thiết giống UID trên host**.
- Nếu nền tảng chỉ cấp arbitrary UID khi chạy, image phải hỗ trợ UID không biết trước.
- Không dựa riêng vào tên user để quyết định non-root; kiểm tra UID số.
- Tránh cấp cùng group có quyền vào socket quản trị hoặc volume nhạy cảm cho process ứng dụng.

## 3. `USER` trong Dockerfile: thời điểm nào ảnh hưởng điều gì?

### 3.1. Cú pháp và phạm vi

Dockerfile hỗ trợ dạng:

~~~dockerfile
USER app
USER 10001
USER app:app
USER 10001:10001
~~~

Đây là **các lựa chọn cú pháp**, không phải chỉ thị phải dùng cả bốn. Câu lệnh `USER` đặt **mặc định user/group cho các lệnh `RUN` tiếp theo trong stage** và danh tính mặc định khi container khởi chạy từ image, trừ khi runtime override. Nó không hồi tố thay owner file được copy trước đó và không thay đổi nội dung image bằng cách tự tạo bản ghi user.

Lưu ý:

- `USER app` yêu cầu user có thể được resolve ở ngữ cảnh cần thiết; image thiếu user database có thể gặp vấn đề.
- `USER 10001:10001` dùng numeric identity, có thể phù hợp với image không có user-management utilities.
- `USER` không tự tạo thư mục `/home/app`, không tự thay permission của `/app`, và không đảm bảo có writable `/tmp` hoặc `HOME`.
- `FROM` mới bắt đầu stage mới; cấu hình user của stage trước không được sao chép tự động nếu stage mới bắt đầu từ base độc lập.

### 3.2. `USER` ảnh hưởng `RUN`, không tự thay owner của `COPY`

Ví dụ gây lỗi:

~~~dockerfile
# MẪU lỗi logic, không dùng làm final image.
FROM registry.example.test/approved/runtime@sha256:<DIGEST>
USER 10001:10001
RUN apt-get update && apt-get install -y curl
COPY app.py /app/app.py
~~~

Với nhiều distro image, cài package cần quyền root và `RUN` sau `USER` có thể bị từ chối. Lệnh `COPY` theo hành vi mặc định vẫn có thể tạo file thuộc root (hoặc quyền được quy định bởi builder) ngay cả khi `USER` hiện tại là 10001; không tự động trở thành chủ sở hữu của UID trong `USER`.

**Thứ tự tốt hơn:** thao tác hệ thống khi thực sự cần root → tạo user và thư mục → chuẩn bị ownership/permissions → chuyển `USER` non-root → chỉ làm những bước phù hợp non-root.

### 3.3. `USER` sau `CMD`/`ENTRYPOINT` vẫn tác động image config, nhưng khó review

Dockerfile xử lý instruction theo thứ tự, và cấu hình image cuối phản ánh giá trị cuối cùng của những thuộc tính tương ứng. Tuy `CMD`/`ENTRYPOINT` là metadata runtime, quy ước dễ hiểu là đặt `USER` **sau các bước cần root và trước `CMD`/`ENTRYPOINT`**. Khi người review nhìn phần cuối Dockerfile, họ thấy ngay identity mặc định của tiến trình ứng dụng.

Đặt `USER root` gần cuối để chạy một tác vụ rồi quên quay lại non-root là lỗi rất thường gặp. Mỗi lần chuyển user cần có lý do và xác minh **giá trị sau cùng ở final stage**.

### 3.4. Chuyển qua lại root chỉ khi thật sự cần

Ví dụ hạn chế quyền trong build:

~~~dockerfile
FROM registry.example.test/approved/debian-runtime@sha256:<DIGEST>

# Những bước hệ thống dưới root nếu image cho phép và thật sự cần.
USER root
RUN groupadd --gid 10001 app && \
    useradd --uid 10001 --gid 10001 --create-home \
      --home-dir /home/app --shell /usr/sbin/nologin app

RUN install -d -m 0750 -o 10001 -g 10001 /var/lib/app
WORKDIR /app
COPY --chown=0:0 server /app/server

# Image cuối chạy không đặc quyền.
USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

Đây là **mẫu cấu trúc**, base/digest và binary đều chưa có thật. Các công cụ `groupadd`, `useradd`, `install` và đường `/usr/sbin/nologin` cần có trong base được chọn. Quyền execute của `/app/server` phải được kiểm tra và có thể phải thiết lập riêng. Không dùng một câu lệnh tạo user của Debian cho Alpine hoặc distroless mà không xác minh cú pháp/tính khả dụng.

### 3.5. Chỉ cần root ở build, không cần root ở runtime

Phần lớn ứng dụng web/API có thể được build với công cụ chạy đặc quyền trong môi trường build riêng, rồi đóng gói dưới dạng runtime image non-root. **Build-time root** không mặc định là **runtime root**. Nhưng build pipeline vẫn có rủi ro riêng: script cài package, compiler, cache, Docker socket và secret đều cần được kiểm soát; không coi multi-stage là bằng chứng builder an toàn tuyệt đối.

## 4. Tạo user thường trong image: lựa chọn theo base

### 4.1. Vì sao tạo user thay vì chỉ ghi `USER 10001`?

Tạo user trong image có thể giúp:

- Cung cấp tên account, primary group và home directory rõ ràng.
- Cho phép thư viện gọi user lookup và các công cụ log/diagnostics hiển thị tên.
- Thiết lập quyền thư mục, cấu hình shell không đăng nhập và quản lý các file thuộc ứng dụng.
- Dễ diễn giải Dockerfile hơn khi team có quy ước user app cố định.

Tuy nhiên **không phải mọi image đều cần hoặc có thể tạo account**. Với distroless/`scratch`, runtime chỉ cần UID/GID số và các file cần thiết; có thể không có shell hay lệnh `useradd`.

### 4.2. Debian/Ubuntu-derived image với user-management utilities

Ví dụ theo kiểu công cụ `groupadd`/`useradd` thường có trên nhiều image Debian/Ubuntu phù hợp:

~~~dockerfile
# Chỉ mô tả phần instruction; base phải chứa hoặc cài tiện ích phù hợp.
RUN groupadd --gid 10001 app && \
    useradd --uid 10001 \
      --gid app \
      --home-dir /home/app \
      --create-home \
      --shell /usr/sbin/nologin \
      app
~~~

**Điều cần kiểm tra:**

- UID/GID 10001 có đang bị sử dụng bởi account khác trong base không?
- `/home/app` có cần thật không? Nếu không, có thể tránh tạo để giảm dữ liệu và giảm chỗ ghi.
- User có quyền ghi vào thư mục ứng dụng/volume đúng nhu cầu không?
- `nologin` có tồn tại không? Đây là phần cấu hình shell cho đăng nhập, **không phải** cơ chế ngăn process thực thi lệnh.
- Base có `groupadd`/`useradd` không? Một số image tối giản không cung cấp.

Không mặc định việc tạo tên user là đủ để chạy non-root: Dockerfile vẫn cần `USER` đúng, và runtime có thể override.

### 4.3. Alpine/BusyBox dùng công cụ và option khác

Trong image Alpine, `addgroup` và `adduser` có thể có flags khác với shadow-utils trên Debian. Một ví dụ thường gặp với BusyBox toolchain được cung cấp trong một số image Alpine:

~~~dockerfile
# Kiểm tra đúng phiên bản Alpine/BusyBox trước khi chạy.
RUN addgroup -S app && \
    adduser -S -D -H -u 10001 -G app app
~~~

Các option có thể thay đổi theo package và phiên bản. `-H` hoặc `-D` ở một công cụ không nhất thiết có nghĩa giống ở công cụ khác. Nếu tổ chức dùng image Alpine chính thức/đã được kiểm chứng, hãy đối chiếu trợ giúp của phiên bản `adduser`/`addgroup` cụ thể thay vì copy nguyên Dockerfile từ một distro khác.

### 4.4. Không cần shell tương tác cho service

Một dịch vụ thường không cần login shell và tài khoản có mật khẩu. Việc dùng account hệ thống hoặc shell như `nologin` là lựa chọn hygiene, nhưng container vẫn chạy ứng dụng theo `ENTRYPOINT`; nếu attacker đã điều khiển code trong process thì shell setting không thay capability/permission của process.

Đừng nghĩ “đã tạo user không có login shell” đồng nghĩa ứng dụng không thể chạy lệnh. Bảo vệ thực tế vẫn dựa vào UID/GID, capabilities, filesystem, LSM, seccomp, admission và thiết kế ứng dụng.

## 5. Chuẩn bị quyền file trước khi hạ đặc quyền

### 5.1. Phân biệt tài nguyên chỉ đọc với dữ liệu cần ghi

Không phải mọi đường dẫn trong image đều nên thuộc user ứng dụng. Khi chạy non-root, ta thường muốn **file mã nguồn và executable không writable** đối với process, trong khi các thư mục dữ liệu cần thiết có phạm vi ghi được kiểm soát.

| Loại tài nguyên | Ví dụ đường dẫn | Quyền mong muốn | Giải thích |
| --- | --- | --- | --- |
| Mã nguồn / executable | `/app/server`, `/app/src` | Root-owned, app đọc/execute, không tự ghi | Giảm khả năng sửa code khi process bị chiếm |
| Cấu hình public (không chứa secret) | `/etc/app/config.yaml` | App đọc, chỉ owner quản trị ghi | Tránh sửa cấu hình runtime trái ý muốn |
| State/data ứng dụng | `/var/lib/app` | UID/GID ứng dụng được ghi đúng phạm vi | Chỉ dữ liệu nghiệp vụ hợp lệ mới writable |
| Thư mục tạm | `/tmp` hoặc `/run/app` | Writable có giới hạn/mount riêng nếu cần | Hỗ trợ file tạm, socket cục bộ, PID file |
| Cache | `/var/cache/app` hoặc `$XDG_CACHE_HOME` | Writable nếu ứng dụng thật sự cần | Cache nên tách khỏi code, tránh quyền rộng |
| Secrets được mount | `/var/run/secrets/...` | Đọc bởi process được cấp, không cho sửa | Ngăn secret thừa/quyền đọc rộng ngoài workload |
| Log | stdout/stderr | Không cần ghi file trong image | Hỗ trợ log collector và rootfs chỉ đọc |
| System binaries/certificates | `/usr/bin`, `/etc/ssl/certs` | Thường chỉ đọc từ app user | Giảm sửa binary/CA trust store |

**Không áp `chown -R app:app /`**. Làm vậy vừa tốn thời gian/layer, vừa có thể khiến executable, thư viện hệ thống hoặc CA store bị process ứng dụng sửa được. Thay vào đó cấp quyền ghi **chỉ cho những đường cần ghi**.

### 5.2. Tạo thư mục dữ liệu và cấp owner cụ thể

Ví dụ trong một base hỗ trợ `install` của coreutils:

~~~dockerfile
RUN install -d -m 0750 -o 10001 -g 10001 /var/lib/app && \
    install -d -m 0755 -o root -g root /app
~~~

`0750` cho phép owner đọc/ghi/đi qua và group đọc/đi qua, không cho others. Như vậy dữ liệu trong `/var/lib/app` được giới hạn hơn so với `0777`. Nếu ứng dụng không cần group khác đọc, có thể áp quyền hẹp hơn theo phân tích. Hãy bảo đảm đường cha và mount không cản truy cập.

Các công cụ `install` hoặc option `-o`/`-g` không có trong mọi image; cần kiểm tra base. Một số hệ thống sử dụng `mkdir` + `chown`/`chmod` hoặc cơ chế tạo file của builder.

### 5.3. `COPY --chown` để đặt owner ngay khi copy

Dockerfile cho phép chỉ định ownership khi sao chép:

~~~dockerfile
# File executable được bảo vệ khỏi sửa đổi bởi user thường.
COPY --chown=0:0 server /app/server

# Dữ liệu cần ghi có thể được sở hữu bởi app user.
COPY --chown=10001:10001 initial-data/ /var/lib/app/
~~~

`COPY --chown` giúp tránh một lệnh `RUN chown -R` tiếp theo trên toàn bộ cây file, có thể giảm bước build/layer và làm ý định rõ ràng. Tuy vậy **owner không quyết định mọi quyền**: mode file, mount flags, ACL và LSM vẫn quan trọng.

Chọn owner theo vai trò:

- Executable/config cần bất biến: thường để `root:root` và app chỉ đọc/execute.
- Thư mục/app data cần cập nhật: `app` sở hữu hoặc có group/ACL phù hợp.
- Secret: ưu tiên cơ chế secret mount và policy ở runtime, không dùng `COPY` để bake vào image.

### 5.4. `COPY --chmod` và các giới hạn

Trên các Dockerfile frontend/builder hỗ trợ, `COPY --chmod` có thể chỉ định permission mode khi copy:

~~~dockerfile
# Ví dụ cú pháp khi BuildKit/frontend hỗ trợ.
COPY --chown=0:0 --chmod=0555 server /app/server
COPY --chown=0:0 --chmod=0444 config.yaml /etc/app/config.yaml
~~~

Không dùng `0555` cho mọi file một cách máy móc: executable cần bit execute, file cấu hình thường không. Tên `chmod` không tự bảo đảm file nằm trên filesystem/mount writable hay không; `readOnlyRootFilesystem` của runtime là một kiểm soát khác.

### 5.5. `WORKDIR` và thư mục cha

Nếu `WORKDIR /app` trỏ tới path chưa tồn tại, builder có thể tạo thư mục đó. Việc khai báo `WORKDIR` **không có nghĩa thư mục được tạo thuộc user hiện tại theo mọi trường hợp hoặc sẽ writable bởi app**. Hãy thiết lập ownership/mode tường minh nếu ứng dụng cần ghi. Trong thiết kế an toàn, phần lớn code ở `/app` nên chỉ đọc, còn write path nên tách riêng.

Ví dụ:

~~~dockerfile
WORKDIR /app
# Không yêu cầu app ghi vào /app: chỉ đặt file chương trình.
COPY --chown=0:0 --chmod=0555 server /app/server
RUN install -d -m 0750 -o 10001 -g 10001 /var/lib/app
USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

Nếu `WORKDIR` đã được tạo root-owned, điều đó **không phải lỗi** khi app chỉ đọc/traverse. Đừng thêm `chown -R /app` trừ khi có nhu cầu ghi và đã đánh giá rủi ro.

## 6. Đặt `USER` đúng thời điểm: Dockerfile Python hoàn chỉnh theo cấu trúc

### 6.1. Bản mẫu có giải thích

Giả sử API Python phục vụ ở cổng 8080, đọc code/config dưới `/app` và ghi một số dữ liệu nghiệp vụ ở `/var/lib/app`. Image base đã được nhóm platform duyệt, pin digest, và có các công cụ user management thích hợp.

~~~dockerfile
# MẪU: thay bằng nguồn/digest base thật và đã verify.
FROM registry.example.test/approved/python-runtime:3.12@sha256:<BASE_DIGEST>

# 1. Những việc cần root được thực hiện trước khi hạ quyền.
USER root
RUN groupadd --gid 10001 app && \
    useradd --uid 10001 --gid 10001 \
      --home-dir /home/app --create-home \
      --shell /usr/sbin/nologin app

# 2. Tạo thư mục ứng dụng và dữ liệu với quyền phù hợp.
WORKDIR /app
RUN install -d -m 0750 -o 10001 -g 10001 /var/lib/app

# 3. Đưa metadata dependency vào trước để tối ưu cache có kiểm soát.
COPY --chown=0:0 requirements.txt /app/requirements.txt
RUN python -m pip install --no-cache-dir -r /app/requirements.txt

# 4. Code thuộc root, app user chỉ đọc/execute.
COPY --chown=0:0 . /app/

# 5. Cấu hình runtime không yêu cầu privilege cao.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/home/app

# 6. Từ đây các RUN tiếp theo và container mặc định dùng non-root.
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "orders_api"]
~~~

**Chưa thể chạy nguyên trạng:** registry/digest chỉ là mẫu, `orders_api` và `requirements.txt` phải có thật, và base phải có Python, pip cùng các công cụ tạo user. Đây là một cấu trúc học thuật, không phải image production đã được scan hoặc bảo đảm tái lập.

### 6.2. Tại sao đặt `USER` ở bước 6?

| Bước | Danh tính cần thiết | Lý do |
| --- | --- | --- |
| Cài package hoặc chuẩn bị runtime | Root **chỉ nếu cần** | Một số package manager ghi thư mục hệ thống |
| Tạo user/group | Root hoặc công cụ build có quyền tương ứng | Tạo entry trong user/group database và home |
| Tạo thư mục state | Root trước khi drop quyền | Định nghĩa owner/mode mà runtime không cần tự sửa |
| Cài dependency Python | Có thể root trong image build theo thiết kế | Ghi vào runtime site-packages mà app chỉ cần đọc |
| Copy application code | Ownership bảo vệ code | Tránh process runtime tự sửa code |
| Chạy API | UID/GID 10001 | App không cần root để bind 8080 và phục vụ yêu cầu |

Nếu dependency có post-install script không tin cậy thì việc cài dưới root cũng có rủi ro **trong môi trường build**. Có thể dùng virtual environment thuộc user build không đặc quyền hoặc multi-stage build để giảm khả năng script ảnh hưởng build environment. Việc chọn phương án cần cân nhắc toolchain, isolation và nguồn package.

### 6.3. Các chi tiết cần chỉnh trong triển khai thực

1. **Khóa dependencies:** `requirements.txt` cần pin/lock package theo policy, dùng index được phê duyệt và kiểm soát hash nếu cần; một bản base digest không đủ cố định `pip install`.
2. **Giới hạn build context:** `COPY . /app/` cần `.dockerignore` để loại `.env`, private key, local caches và file không cần. Không bake secrets vào layers.
3. **Quyền code:** files copy theo mode từ context hoặc Dockerfile; cần xác minh file có quyền app đọc và các binary cần thiết có execute.
4. **Cache và temp:** Python hoặc thư viện có thể ghi vào `__pycache__`, `~/.cache`, `/tmp` hoặc file lock. `PYTHONDONTWRITEBYTECODE` giúp giảm tạo bytecode, không loại bỏ mọi write.
5. **Home directory:** nếu runtime cần ghi cache vào `$HOME`, phải quyết định có cho phép hay chuyển sang volume/cache directory. Khi rootfs read-only, home trong image cũng không ghi được trừ khi mount riêng.
6. **Logs:** ghi stdout/stderr thay vì mặc định tạo log file trong `/var/log` thuộc root.
7. **UID collision:** nếu base đã có UID/GID 10001 thì lệnh tạo user sẽ lỗi; cần chọn ID theo kiểm kê image và quy ước môi trường.
8. **Quyền runtime:** image `USER` có thể bị override bởi Docker/Kubernetes; luôn xác minh process thực.

### 6.4. Phát hiện lỗi thứ tự bằng Dockerfile đối chứng

Ví dụ chưa tốt:

~~~dockerfile
# ANTI-PATTERN: tạo account nhưng không đặt USER cuối.
FROM registry.example.test/approved/runtime@sha256:<DIGEST>
RUN groupadd -g 10001 app && useradd -u 10001 -g app app
COPY . /app
CMD ["/app/server"]
~~~

Trong image này, **tạo account không có nghĩa CMD chạy dưới account đó**. Nếu base mặc định root và không có `USER` về sau, ứng dụng vẫn có thể chạy root.

Ví dụ thứ hai:

~~~dockerfile
# ANTI-PATTERN: USER được đặt rồi lại đổi về root.
USER 10001:10001
# ...
USER root
CMD ["/app/server"]
~~~

Lệnh `USER root` cuối cùng làm mất mục tiêu non-root, bất kể user trước đó đã được tạo đúng. Quy tắc review phải kiểm tra **USER hiệu lực ở cuối final stage**, không chỉ sự tồn tại của chuỗi `USER 10001` ở bất cứ dòng nào.

## 7. Multi-stage build: builder có thể root, final runtime vẫn non-root

### 7.1. Hai stage có vòng đời quyền độc lập

Multi-stage build thường chứa toolchain/compiler trong stage builder, sau đó chỉ copy binary/runtime artifacts sang stage cuối. Điều này giúp giảm công cụ không cần thiết trong runtime image.

~~~dockerfile
# MẪU: hai digests phải được kiểm chứng độc lập.
FROM registry.example.test/approved/go-builder@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/server ./cmd/server

# Runtime image được chọn độc lập, có thể không chứa compiler.
FROM registry.example.test/approved/static-runtime@sha256:<RUNTIME_DIGEST> AS runtime
WORKDIR /app
COPY --from=build --chown=0:0 /out/server /app/server
USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

Đây là mẫu, không thể build nếu không có source, digests thật và base tương thích. Cần kiểm tra quyền execute của binary, CGo, DNS, TLS CA, target architecture và các quyền file runtime. **Builder base cũng cần được kiểm chứng** vì compiler có thể thay output cuối, dù không xuất hiện trong filesystem runtime.

### 7.2. `USER` của stage build không tự truyền sang stage khác

Nếu stage build đặt `USER builduser`, stage final `FROM một image khác` sẽ lấy default user của base mới rồi áp những instruction của chính stage đó. Vì vậy:

- Xem mọi `FROM` như một ranh giới cần review user/permissions.
- Đặt `USER` cuối **trong final stage**, không dựa vào stage build.
- Kiểm tra nguồn artifact được `COPY --from`; file ownership có thể được định nghĩa lại bằng `--chown`.
- Nếu stage final bắt đầu từ stage trước qua `FROM build AS ...`, các cấu hình có thể được kế thừa theo semantics stage; phải kiểm tra cụ thể.

### 7.3. Root ở builder có gây rủi ro không?

Có. Một lệnh `RUN` trong builder có thể thực thi mã từ dependency, repository hoặc script không tin cậy. Nếu builder có Docker socket, cloud credentials, registry push token hoặc quyền host rộng, hậu quả có thể vượt xa image cuối.

Kiểm soát bổ sung:

- Cách ly CI runner/build sandbox và không mount runtime socket của host vào job không tin cậy.
- Tách nguồn mã PR khỏi signing/release credentials.
- Verify builder base, lock dependencies, giới hạn network egress.
- Dùng secret mounts có phạm vi phù hợp, không đưa secrets vào layers/`ARG`/`ENV`.
- Ký/attest final artifact với provenance về source, builder và base digests.

### 7.4. Phân biệt user của trình build và user của process runtime

Một lệnh `RUN whoami` trong builder chỉ cho biết danh tính **ở build step đó**. Nó không chứng minh `CMD` của final stage chạy dưới user nào. Ngược lại `USER 10001` ở final stage không cho biết build scripts trước đó từng chạy với quyền gì.

Khi review cần hai câu hỏi riêng:

1. **Build trust:** builder và mọi scripts có quyền/capabilities/credentials nào?
2. **Runtime trust:** final image và orchestration thiết lập effective UID/GID/capabilities nào?

Mỗi câu hỏi cần bằng chứng khác nhau.

## 8. Distroless, `scratch` và image không có user-management tools

### 8.1. Không có `useradd` không đồng nghĩa không chạy được non-root

Các image minimal/distroless có thể không chứa shell, package manager, `adduser` hoặc `/etc/passwd` theo cấu hình. Với `scratch`, nền image trống hoàn toàn. Để chạy non-root, có thể dùng **numeric identity**:

~~~dockerfile
# Mẫu final stage với runtime rất tối giản.
FROM registry.example.test/approved/minimal-runtime@sha256:<DIGEST>
COPY --chown=0:0 server /app/server
USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

Image runtime không nhất thiết phải có tên `app` để kernel nhận numeric UID/GID. Nhưng cần test user lookup, `HOME`, TLS CA, thư viện động, timezone, quyền file và đường dẫn runtime, bởi một số ứng dụng không hoạt động đúng nếu không có user database hoặc các file môi trường tối thiểu.

### 8.2. Mẫu `scratch` cho binary phù hợp

~~~dockerfile
# Builder base/digest cần được xác minh.
FROM registry.example.test/approved/go-builder@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -o /out/server ./cmd/server

FROM scratch AS runtime
COPY --from=build --chown=0:0 /out/server /server
USER 10001:10001
ENTRYPOINT ["/server"]
~~~

**Giới hạn của ví dụ:** `CGO_ENABLED=0` có thể giúp tránh liên kết tới libc trong trường hợp phù hợp, nhưng không đảm bảo mọi ứng dụng Go chạy đúng, và không tự tạo CA bundle/timezone file. Nếu cần HTTPS outbound, phải quyết định nguồn CA đáng tin, cách cung cấp/refresh và kiểm thử xác minh chứng chỉ — **không tắt certificate validation** để làm ứng dụng chạy.

`FROM scratch` không có một publisher/base digest upstream để pin; tuy nhiên **builder base, compiler, dependencies, binary được copy và final digest** vẫn là supply-chain inputs phải kiểm chứng.

### 8.3. Bản ghi `/etc/passwd` khi ứng dụng thực sự cần

Một số thư viện yêu cầu user lookup, home hoặc username để tạo cache/log. Lựa chọn:

1. Dùng runtime base có sẵn tài khoản non-root phù hợp.
2. Đặt numeric UID/GID và cấu hình `HOME`/cache path tường minh, nếu thư viện không cần NSS.
3. Nếu thật sự cần bản ghi user, đưa vào image một **user database nhỏ được build có kiểm soát**, đúng owner/mode và không chứa thông tin nhạy cảm.
4. Chọn base khác nếu minimal runtime làm chi phí duy trì và debug quá cao.

Đừng copy nguyên `/etc/passwd` hoặc `/etc/group` từ host/node vào image. Những file đó có thể chứa account mapping không liên quan, thay đổi theo môi trường hoặc gây nhầm UID/GID. Nếu copy từ builder, phải biết file nào được tạo, UID/GID và mối liên hệ với image cuối.

### 8.4. Default user có thể đã tồn tại trong base

Một số base minimal đã cấu hình user non-root (thường là numeric UID riêng của publisher). Không tự giả định image nào cũng root; cần đọc **image config hiện tại** và chính sách publisher. Nếu base đã dùng non-root, việc thêm `USER root` để thao tác package có thể tạo đường lệch chính sách không cần thiết.

Hỏi trước khi sửa:

- Base hiện tại có `Config.User` là gì?
- Có home/cache/runtime file phù hợp user đó không?
- UID/GID đó có tương thích volume và Pod security policy không?
- Có lý do bắt buộc phải tạo user mới hay có thể tái sử dụng?

### 8.5. Không nhầm “không có shell” với “không có quyền”

Distroless không có `/bin/sh` có thể khiến việc chạy lệnh debug trực tiếp khó hơn, nhưng process ứng dụng vẫn gọi syscall và dùng network, volumes, secrets theo quyền được cấp. Một lỗ hổng logic/RCE có thể ảnh hưởng dữ liệu mà process có quyền truy cập ngay cả khi không có shell.

Thiết kế non-root nên đi cùng log, metrics, health, runtime telemetry và runbook debug bằng môi trường được phép, thay vì đưa shell trở lại production image hoặc nâng quyền Pod để chẩn đoán.

## 9. `USER` trong image khác quyền thực tế của process runtime

### 9.1. Ba lớp danh tính cần đối chiếu

| Lớp | Nơi khai báo | Ý nghĩa |
| --- | --- | --- |
| **Image account database** | `/etc/passwd`, `/etc/group` trong image khi có | Tra tên user/group, home, shell; không tự quyết định process sẽ chạy ai |
| **Image default user** | Lệnh `USER` cuối của final stage → `Config.User` | Danh tính mặc định mà image đề nghị khi container chạy |
| **Runtime credentials** | Docker/Compose/Kubernetes/CRI và kernel | UID/GID/groups/capabilities thật của process đang chạy |

Ví dụ một image đã đặt `USER 10001:10001`, nhưng administrator chạy container với `--user 0` hoặc Pod `runAsUser: 0`. Khi đó **runtime có thể override mặc định** (subject to admission/runtime policy), và process không còn chạy theo UID mặc định của image.

Ngược lại, một image có `Config.User` rỗng có thể vẫn chạy non-root nếu Kubernetes đặt `runAsUser: 10001`; tuy vậy image vẫn nên có default an toàn để tránh phụ thuộc hoàn toàn vào cấu hình runtime.

### 9.2. Quan sát image config — chỉ đọc

Trên máy có Docker Engine và image đã có trong local image store, người được cấp quyền có thể xem riêng `Config.User`:

~~~sh
# Thay IMAGE bằng reference đã được phê duyệt và có trong local image store.
docker image inspect IMAGE --format 'DefaultUser={{.Config.User}}'
~~~

**Giới hạn:** Docker CLI kết nối daemon, có thể là daemon rootful có quyền cao. Chỉ dùng trên môi trường được phép; không thêm user vào group `docker` để chạy lab. Nếu không có quyền daemon, nhờ owner hạ tầng cung cấp metadata image đã lọc hoặc dùng OCI image inspector được phê duyệt.

Output:

| `Config.User` | Có thể suy ra | Không thể kết luận |
| --- | --- | --- |
| `10001:10001` | Image đề nghị numeric UID/GID non-root | Runtime có override không, user có thể đọc/ghi file nào |
| `app` | Image đề nghị account tên `app` | UID thực sau resolve, Kubernetes có xác nhận non-root được không |
| `root` hoặc `0` | Image đề nghị root theo giá trị này | Có bao nhiêu capabilities, user namespace, runtime override |
| Rỗng | Không đặt user mặc định tường minh trong config đang đọc | Process chắc chắn root trong mọi môi trường; runtime có thể set user |

Không dùng `Config.User` như phép đo duy nhất của bảo mật container. **Kiểm tra process đang chạy** và các lớp policy khác.

### 9.3. Kiểm tra process với `/proc`

Trên Linux hoặc bên trong một container lab có quyền đọc procfs:

~~~sh
# Danh tính và supplementary groups của shell hiện tại.
id

# Danh tính của PID 1 (nếu procfs được mount và cho phép đọc).
grep -E '^(Name|Pid|Uid|Gid|Groups|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):' \
  /proc/1/status
~~~

Cần nhìn **UID và GID thực/effective** của đúng process ứng dụng. `id` ở debug shell có thể khác PID 1; khi dùng Kubernetes `kubectl exec` có thể chạy một process mới với credential tương ứng nhưng không thay PID 1. Với distroless/`scratch`, có thể thiếu `id`/`grep`; khi đó cần runtime metadata, telemetry hoặc công cụ debug được cấp quyền, không đổi image thành root chỉ để quan sát.

### 9.4. Process con và thay đổi danh tính

Một process thường truyền credentials cho process con theo kernel semantics trừ khi có cơ chế chuyển danh tính/đặc quyền trong quá trình thực thi. Những file setuid, file capabilities, `no_new_privs`, user namespaces, LSM và runtime policy ảnh hưởng khả năng nhận thêm quyền.

Chạy ứng dụng với UID 10001 **không bảo đảm mọi process về sau luôn có đúng UID đó** nếu phần mềm được cấp cơ chế chuyển user hoặc entrypoint thực hiện thao tác tương ứng. Vì thế cần hạn chế setuid binaries/file capabilities không cần, đặt `allowPrivilegeEscalation: false` khi phù hợp và kiểm tra trạng thái process thực tế.

## 10. Docker và Compose có thể ghi đè `USER`

### 10.1. Docker CLI

Docker hỗ trợ tùy chọn `--user` hoặc `-u` để chọn user/group khi chạy container:

~~~sh
# Chỉ minh họa cú pháp; thay IMAGE bằng image lab đáng tin.
docker run --rm --network none --user 10001:10001 IMAGE id
~~~

Lệnh giả định image có binary `id`, daemon đã được cấp quyền và image cho phép chạy `id`. Không thử chạy trên production host/daemon chỉ để xác minh bài học. Với image không có `id`, dùng cách quan sát khác.

**Ý nghĩa bảo mật:** runtime override được phép bởi engine có thể thay image default. Do đó người dùng có quyền quản trị daemon hoặc có quyền tạo Pod cũng phải được kiểm soát; Dockerfile an toàn không thể ngăn người quản trị runtime cấp quyền khác nếu policy cho phép.

### 10.2. Docker Compose

Compose có thể dùng trường `user` trong service:

~~~yaml
services:
  api:
    image: registry.example.test/approved/orders-api@sha256:<FINAL_DIGEST>
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
~~~

Đây là mẫu cấu hình, digest chưa hợp lệ. `read_only` giới hạn root filesystem trong phạm vi engine; `tmpfs` cấp nơi ghi tạm. Nếu ứng dụng ghi các đường khác, nó có thể lỗi và cần xác định mount dữ liệu phù hợp, **không bỏ non-root/read-only một cách mặc định**.

### 10.3. User namespace và rootless daemon không phải `USER`

Docker rootless chạy daemon dưới user không đặc quyền; user namespace remapping có thể ánh xạ UID 0 bên trong container sang UID khác trên host. Hai cơ chế này khác với Dockerfile `USER`:

- `USER` chọn danh tính mặc định của **process trong container**.
- User namespace quy định cách UID/GID trong namespace ánh xạ với UID/GID ngoài namespace.
- Rootless mode thay đổi mô hình đặc quyền của **daemon và runtime**.

Chúng có thể phối hợp, nhưng không thay thế nhau. Rootless daemon vẫn cần image non-root khi thích hợp; non-root image vẫn có thể gây hại nếu được mount socket quản trị host hoặc được cấp cloud token rộng.

## 11. Kubernetes: phối hợp `USER` với `securityContext`

### 11.1. Pod spec là ý định runtime

Trong Kubernetes, `securityContext` ở cấp Pod/container có thể yêu cầu UID/GID và các kiểm soát khác. Ví dụ sau giả định image cuối đã có binary/app phù hợp với UID 10001:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.test/approved/orders-api@sha256:<FINAL_DIGEST>
          ports:
            - containerPort: 8080
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: app-data
              mountPath: /var/lib/app
            - name: temporary
              mountPath: /tmp
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
      volumes:
        - name: app-data
          emptyDir: {}
        - name: temporary
          emptyDir:
            medium: Memory
            sizeLimit: 32Mi
~~~

Mẫu không thể triển khai trực tiếp khi digest placeholder chưa được thay. `emptyDir` là dữ liệu gắn với vòng đời Pod, **không phải persistent storage**; nếu ứng dụng cần state bền vững phải dùng volume phù hợp. Volume mới có thể cần cấu hình ownership/permissions riêng; `runAsUser` **không tự chown** mọi mounted volume.

### 11.2. Ý nghĩa và giới hạn từng trường

| Trường | Vai trò | Không tự bảo đảm |
| --- | --- | --- |
| `runAsNonRoot: true` | Yêu cầu workload không chạy với UID root theo kiểm tra Kubernetes khi áp dụng | App chạy được; quyền volume và toàn bộ process an toàn |
| `runAsUser: 10001` | Yêu cầu UID thực thi cho container | Image có account name tương ứng hoặc file được phép |
| `runAsGroup: 10001` | Yêu cầu primary GID | Supplementary groups không tạo đường quyền ngoài ý muốn |
| `fsGroup` | Có thể cấp group và điều chỉnh một số quyền volume theo hỗ trợ | Mọi CSI/volume đều được chown hoặc mọi vấn đề DAC biến mất |
| `allowPrivilegeEscalation: false` | Yêu cầu ngăn một số cách tăng quyền khi exec (gắn với no-new-privs khi áp dụng) | Thu hồi quyền đã có hoặc loại bỏ mọi đường xâm nhập |
| `capabilities.drop: ["ALL"]` | Yêu cầu bỏ capabilities khỏi tập được cấp mặc định | App không đọc được secret được cấp hợp lệ |
| `readOnlyRootFilesystem: true` | Yêu cầu rootfs chỉ đọc | `emptyDir`/PVC mounts cũng tự read-only |
| `seccompProfile: RuntimeDefault` | Yêu cầu seccomp profile mặc định runtime | Mọi node có cùng rule hoặc rule chặn mọi syscall nguy hiểm |

### 11.3. `runAsNonRoot` khi image dùng tên user

Kubernetes có thể không suy được numeric UID từ một giá trị tên trong image config trong một số tình huống. Nếu `runAsNonRoot: true` và image dùng tên `app` nhưng Pod không khai `runAsUser` rõ ràng, kubelet/runtime có thể không xác minh được image không chạy root và container không khởi động.

Để giảm bất định:

- Đặt numeric `USER 10001:10001` trong final image khi phù hợp.
- Ở Pod/Deployment, khai `runAsUser` và `runAsNonRoot` tương thích.
- Xác định rõ base/runtime user và kiểm tra startup trên cluster thật.
- Không “sửa lỗi” bằng cách bỏ `runAsNonRoot` nếu nguyên nhân là thiếu mapping hoặc file permissions.

### 11.4. SecurityContext và admission phải phối hợp

Pod Security Standards mức Restricted hướng tới non-root, hạn chế capabilities và những cấu hình đặc quyền khác theo phiên bản chuẩn. Namespace có thể chỉ được gắn nhãn `warn`/`audit` mà không `enforce`; đừng coi mọi Pod đã bị chặn nhờ securityContext mẫu.

Kiểm soát cần có:

- Admission policy từ chối root/privileged hoặc ngoại lệ không được phê duyệt.
- RBAC hạn chế ai có thể sửa `securityContext`, Pod templates, DaemonSets và policy.
- Node/runtime kiểm chứng thực tế UID/GID/capabilities/LSM/seccomp.
- Runtime telemetry/alert khi workload chạy UID 0 ngoài allowlist.

Dockerfile `USER` tạo **mặc định an toàn**; Kubernetes policy giúp bảo đảm bản triển khai không vô tình hoặc cố ý override theo cách làm yếu mặc định đó.

## 12. Volume, `fsGroup` và quyền ghi dữ liệu ở runtime

### 12.1. Vì sao image đã `chown` mà volume vẫn lỗi?

Khi mount một volume vào `/var/lib/app`, nội dung và quyền của mount có thể **che nội dung của path có sẵn trong image**. Vì vậy `RUN chown -R 10001:10001 /var/lib/app` trong Dockerfile không bảo đảm PVC hoặc bind mount tại cùng đường dẫn có owner tương ứng.

Ví dụ:

~~~text
Image filesystem:
  /var/lib/app       owner 10001:10001, mode 0750

Runtime volume mounted at /var/lib/app:
  /var/lib/app       owner 0:0, mode 0755

Process:
  UID 10001, GID 10001

Kết quả có thể xảy ra:
  process đọc hoặc đi vào directory được
  nhưng KHÔNG tạo được /var/lib/app/state.db
~~~

Đây là minh họa DAC, không bao gồm ACL/LSM/storage driver. Không nên sửa bằng `chmod -R 777`. Cần xác định **volume source**, owner/mode/ACL, khả năng remap UID/GID, tính tương thích CSI và cách kubelet/runtime thực thi policy.

### 12.2. `fsGroup` giải quyết bài toán nào?

Trong Pod securityContext, `fsGroup` yêu cầu một **group ID dùng cho truy cập một số volume** và có thể được runtime/kubelet/volume driver sử dụng để đặt quyền phù hợp, tùy loại volume và cơ chế hỗ trợ. Nó không giống `runAsUser` hay `runAsGroup`:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
~~~

Ý tưởng là volume dữ liệu có thể được cấp group 2000, và process có group phù hợp để truy cập theo mode bits. Nhưng **không được mặc định** mọi `hostPath`/NFS/CSI/secret/projected volume đều được chown/chmod như nhau. Một số storage driver quản lý permissions riêng, có cơ chế `fsGroupPolicy` hoặc delegation và có thể không cho phép thay owner.

### 12.3. Những giới hạn quan trọng của `fsGroup`

| Tình huống | Điều cần kiểm chứng |
| --- | --- |
| PVC tạo sẵn có dữ liệu cũ | UID/GID và ACL hiện tại, thời gian thay quyền nếu hỗ trợ |
| Network filesystem như NFS | Root squash, server-side ownership/ACL, quyền đổi owner |
| CSI driver | Có hỗ trợ/ủy quyền xử lý fsGroup không, semantics cụ thể |
| Volume dùng chung nhiều Pod | Group phù hợp có làm lộ dữ liệu giữa workloads không? |
| Secret/ConfigMap mounts | Thường có semantics read-only/mode riêng; không chown tùy tiện |
| `fsGroupChangePolicy` | Chỉ ảnh hưởng các trường hợp/volume được hỗ trợ; không bảo đảm mọi mount |
| SELinux enforcing | Process/object labels vẫn phải phù hợp, DAC group chưa đủ |

Đừng để một nhóm dùng chung tất cả workloads chỉ để tránh lỗi `permission denied`; đó có thể làm mất phân tách dữ liệu. Chọn group theo tài sản/namespace và threat model.

### 12.4. Bind mount Docker và numeric UID của host

Khi chạy container với bind mount trên Linux host, quyền ghi phụ thuộc numeric UID/GID mà kernel thấy theo user namespace mapping. Process UID 10001 bên trong không tự trở thành owner của một thư mục host thuộc UID 1000. Nếu userns-remap/rootless được dùng, còn phải xét mapping vào UID/GID host và cấu hình mount.

Vì vậy không nên:

- Đưa thẳng `--user $(id -u):$(id -g)` từ môi trường developer vào Dockerfile production rồi mặc định đó là UID đúng cho cluster.
- `chown -R` dữ liệu host production theo một UID mà không hiểu owner hiện tại.
- Chạy container privileged hoặc root chỉ để bypass quyền volume.
- Cho mọi người quyền group giống nhau trên PVC chứa dữ liệu nhạy cảm.

Nên thiết kế ownership ở volume provisioning, filesystem ACL hoặc storage interface, đồng thời giới hạn quyền ghi của process theo nghiệp vụ.

### 12.5. Khác biệt giữa file trong image và dữ liệu mới sinh

`COPY --chown` áp lên **artifact được copy trong quá trình build**; `USER` quyết định credentials của process; `fsGroup`/volume permissions ảnh hưởng **dữ liệu runtime bên ngoài image**. Đây là ba thời điểm độc lập. Một thiết kế đúng phải khớp cả ba:

~~~mermaid
flowchart LR
    B["Build: COPY --chown và mode"]
    I["Image Config.User"]
    R["Runtime runAsUser/runAsGroup"]
    V["Mounted volume owner/mode/ACL"]
    L["LSM labels / mount flags"]
    A["Process access succeeds only if applicable checks allow"]
    B --> I --> R
    V --> A
    L --> A
    R --> A
~~~

## 13. Arbitrary UID: khi platform không cho cố định UID 10001

### 13.1. Thế nào là arbitrary UID?

Một số nền tảng/quy định bảo mật chỉ định UID cho container lúc triển khai từ một dải được phép, thay vì chạy UID cố định đã khai trong image. Mô hình này giúp giảm phụ thuộc vào ID do image tác giả tự chọn, nhưng đòi hỏi ứng dụng không dựa vào việc **chỉ một UID cụ thể** có quyền ghi.

Ví dụ: image được build với `USER 10001` và dữ liệu dưới `/var/lib/app` thuộc UID 10001; runtime gán UID 101234. Process có thể đọc code world-readable nhưng không ghi được thư mục dữ liệu nếu không có group/ACL/volume thích hợp.

### 13.2. Thiết kế image hỗ trợ arbitrary UID

Nguyên tắc:

1. **Code và executable đọc/execute được** bởi danh tính runtime hợp lệ, nhưng không nên writable.
2. Những nơi cần ghi được cấu hình qua **volume, group policy hoặc ACL** được nền tảng phê duyệt.
3. Ứng dụng không hard-code `/home/app` làm nơi writable; cho phép `HOME`/XDG paths hoặc chỉ định state/temp directory rõ ràng.
4. Không cần tạo account trong `/etc/passwd` cho mọi UID có thể phát sinh; test hành vi thư viện khi `getpwuid` không tìm thấy user.
5. Nếu dùng user database động hoặc cơ chế NSS wrapper, đánh giá phụ thuộc, quyền file, khối lượng vận hành và không ghi file hệ thống ngoài quyền.
6. Không giả định supplementary groups/UID mappings giống nhau giữa local Docker và Kubernetes cluster.

### 13.3. Cân nhắc group-write thay vì owner-write cố định

Một số nền tảng cho phép thiết kế thư mục dùng **group chung đã quy định** để arbitrary UID có thể ghi, ví dụ đưa quyền group phù hợp cho directory writable. Tuy nhiên không nên mặc định group 0 hoặc group dùng chung là lựa chọn an toàn cho mọi cluster.

Nếu nhiều workload cùng mang một group với quyền ghi vào các paths nhạy cảm, một Pod có thể chạm tới dữ liệu không thuộc nó khi được mount. Chỉ sử dụng pattern shared-group theo tài liệu/nền tảng cụ thể, với namespace/volume isolation và policy kiểm soát bổ sung. **Không cấp quyền world-writable 0777** như cách thay thế việc thiết kế quyền.

### 13.4. Cách kiểm tra tương thích

Trên môi trường lab được cấp quyền, thử application với UID/GID khác UID cố định dự kiến, đồng thời kiểm tra:

- Ứng dụng khởi động mà không đòi chown runtime dưới root.
- TLS/DNS/timezone và user lookup hoạt động.
- Không ghi vào `/app` hoặc thư mục hệ thống.
- File tạm/cache/log vào đúng path được cấp.
- Pod không cần `privileged`, `CAP_CHOWN` hoặc `CAP_DAC_OVERRIDE` để khởi động.
- Volume shared access tuân theo tenant và bảo mật dữ liệu.

Nếu ứng dụng chỉ chạy được dưới một UID cụ thể, phải ghi điều kiện đó vào compatibility matrix và cân nhắc có phù hợp nền tảng đích không.

## 14. Những vấn đề vận hành thường bị lộ khi chuyển sang non-root

### 14.1. Bind cổng thấp

Một ứng dụng HTTP không nhất thiết phải bind cổng 80 trực tiếp trong container. Trên Linux, bind các cổng thấp có thể yêu cầu quyền đặc biệt như `CAP_NET_BIND_SERVICE` theo thiết lập kernel/user namespace; các môi trường container có thể thay đổi ngưỡng `ip_unprivileged_port_start`.

**Giải pháp ưu tiên:** để app lắng nghe cổng cao (ví dụ 8080), rồi dùng Kubernetes Service/Ingress hoặc reverse proxy để cung cấp cổng 80/443 ra ngoài.

~~~yaml
# Mẫu Service chuyển cổng service 80 tới cổng container 8080.
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: lab
spec:
  selector:
    app: orders-api
  ports:
    - port: 80
      targetPort: 8080
~~~

`EXPOSE 8080` trong Dockerfile chỉ là metadata, không tự tạo firewall rule hay Service. Không thêm `CAP_SYS_ADMIN` hoặc chạy root để giải quyết một yêu cầu cổng HTTP thông thường.

### 14.2. `/tmp`, `/run` và rootfs chỉ đọc

Sau khi bật `readOnlyRootFilesystem`, ứng dụng không thể ghi vào layer rootfs kể cả khi owner/mode cho phép. Nếu cần file tạm:

- Dùng `emptyDir`/tmpfs có size limits cho `/tmp`.
- Tạo path runtime như `/run/app` trên volume phù hợp nếu app dùng Unix socket/PID file.
- Giới hạn dung lượng/memory của tmpfs; không để thiếu kiểm soát tài nguyên.
- Cân nhắc cleanup và lifecycle; không lưu secret vào temp không cần thiết.

Một lỗi ghi `/tmp` **không chứng minh UID 10001 sai** nếu rootfs đang read-only. Chẩn đoán phải xét cả DAC và mount.

### 14.3. `HOME`, XDG và cache

Thư viện có thể tự động ghi vào `$HOME/.cache`, `$HOME/.config`, pip cache, matplotlib font cache hoặc các thư mục tương tự. Với non-root và read-only rootfs, cần:

1. Xác định cache có cần giữ không.
2. Nếu không cần, vô hiệu hóa trong cấu hình theo semantics thư viện.
3. Nếu cần, đặt `XDG_CACHE_HOME`/path tương ứng vào volume được cấp riêng.
4. Không cho ứng dụng ghi vào `/root` hay `/usr/local/lib` chỉ để cache.
5. Test startup và những đường code ít dùng; không chỉ test readiness.

Đặt `HOME=/home/app` không tự tạo home hay cấp quyền ghi. `COPY --chown`/`RUN install -d` hoặc volume cần được cấu hình phù hợp.

### 14.4. Ghi log và metrics

Một số ứng dụng có cấu hình mặc định ghi log vào `/var/log/app.log`. Thông thường trên container runtime, xuất log ra **stdout/stderr** sẽ phù hợp hơn. Nếu bắt buộc lưu file vì audit/nghiệp vụ, chọn volume/hệ thống log chuyên biệt, có retention/rotation/permissions và phân quyền đọc.

Không thay sang UID 0 chỉ để viết log; đó là triệu chứng cấu hình file path chưa phù hợp môi trường container.

### 14.5. File permissions khi giải nén/copy artifact

`COPY` hoặc thao tác giải nén có thể tạo file với owner/mode không như dự kiến. Nếu build pipeline copy archive được tạo trên máy khác, cần xác minh:

- File có bit executable cho đúng binary.
- Mode không world-writable hoặc setuid/setgid ngoài nhu cầu.
- Directory cha cho phép process traverse.
- Code/config immutable, state/cache có đường ghi riêng.
- Symlink không dẫn vào path nhạy cảm hoặc ra ngoài mount boundary.

**Đừng sửa bằng `chmod -R 777`**. Kiểm tra một path cụ thể và cấp quyền tối thiểu để chức năng hoạt động.

### 14.6. Secret volume và Kubernetes ServiceAccount

Non-root process có thể đọc secret nếu các mount permissions cho phép. UID/GID không kiểm soát phạm vi token đã được cấp thông qua API. Khi triển khai:

- Mount đúng secret cần thiết, không mount toàn bộ directory chia sẻ.
- Giữ secret read-only theo semantics volume/CSI và đặt file mode thích hợp.
- Không bake secret vào Docker image trong `COPY`/`RUN`.
- Nếu không gọi Kubernetes API, cân nhắc `automountServiceAccountToken: false`.
- Giới hạn ServiceAccount/RBAC, audience/expiry và network/egress.

Nếu process không đọc được secret hợp lệ, giải quyết qua file permissions và cơ chế secret volume được hỗ trợ; không nâng toàn Pod lên root hoặc gắn quyền admin cluster.

## 15. Non-root vẫn cần defense-in-depth

### 15.1. Lớp bảo vệ và phạm vi

| Cơ chế | Kiểm soát gì? | Điều không được ngộ nhận |
| --- | --- | --- |
| Dockerfile `USER` | Danh tính mặc định của các RUN tiếp theo và container runtime | Không ngăn override và không tự đặt quyền files/volumes |
| Kubernetes `runAsNonRoot`/UID/GID | Yêu cầu runtime identity theo cấu hình Pod | Không ngăn ứng dụng lạm dụng token/secret được cấp |
| Linux capabilities | Một số đặc quyền kernel chia nhỏ | Không thay DAC/ACL, seccomp hoặc MAC |
| Seccomp | Giới hạn syscalls/điều kiện theo profile | Không hiểu logic nghiệp vụ hoặc mọi path/file |
| AppArmor/SELinux | Mandatory access control theo profile/label | Không thay quản lý dependency, secrets, RBAC |
| Read-only rootfs | Ngăn ghi vào image rootfs khi được thực thi | Không ngăn ghi vào volume writable |
| NetworkPolicy/egress | Giới hạn một số đường network theo CNI/policy | Không sửa lỗi business-logic hoặc API authorization |
| Secrets/workload identity | Giới hạn credential được cấp cho process | Không giảm tự động quyền đọc khi token đã lộ |
| Image scanning/SBOM/signatures | Xác định thành phần, lỗ hổng và nguồn artifact theo policy | Không chứng minh process non-root thực tế |
| Runtime monitoring | Phát hiện hành vi/cấu hình bất thường | Không thay các chính sách ngăn chặn khi chạy |

### 15.2. Quy tắc phê duyệt năng lực đặc biệt

Nếu một ứng dụng yêu cầu root hoặc capabilities đặc biệt, cần **chứng minh thao tác kỹ thuật cụ thể** thay vì cấp mặc định:

1. Tác vụ nào thất bại, trên file/syscall/socket/volume nào?
2. Có thay đổi thiết kế để tránh đặc quyền không (cổng cao, volume owner, sidecar/controller chuyên dụng)?
3. Nếu cần `CAP_NET_BIND_SERVICE`, có thể cấp riêng capability đó thay vì root không?
4. Đặc quyền có thể tách thành một job/init task được kiểm soát với phạm vi rất hẹp không?
5. Ai phê duyệt, thời hạn ngoại lệ, log/audit và tiêu chí gỡ bỏ?

Ngay cả khi một quyền riêng cần thiết, phải thử với **capabilities tối thiểu, seccomp và LSM đang enforce**; không mặc định `--privileged` là cách sửa.

### 15.3. Docker socket là ngoại lệ nguy hiểm

Một app chạy UID 10001 vẫn có thể điều khiển Docker daemon rootful nếu nó được mount `/var/run/docker.sock` và có quyền kết nối. Tên group hoặc numeric GID phù hợp với socket có thể trao quyền hạ tầng rất rộng. Vì vậy non-root không đủ để bảo vệ host khi mount/runtime socket bị cấp không cần thiết.

**Nguyên tắc:** không đưa Docker/CRI/containerd socket vào workload ứng dụng thông thường; dùng API nghiệp vụ, Kubernetes API với RBAC hẹp hoặc builder/agent riêng nếu cần quản lý runtime. Không dùng socket để chẩn đoán lỗi `USER`.

## 16. Bài thực hành A — Kiểm tra USER và quyền file trên image lab

### 16.1. Mục đích và điều kiện

Trong một môi trường Linux/Docker lab do tổ chức quản lý, người học được giao một image ứng dụng đã qua bước kiểm chứng nguồn và có quyền sử dụng daemon lab. Bài tập **không yêu cầu** chạy container privileged, mount host filesystem nhạy cảm hoặc thêm người dùng vào group `docker` trên production.

Mục tiêu kiểm chứng:

1. Image config có khai báo default user không?
2. User đó có numeric UID/GID nào khi process khởi chạy?
3. Process có quyền đọc/execute code nhưng không thể sửa code không?
4. Process có thể ghi đúng data directory và temp directory được cấp không?
5. Khi chạy rootfs read-only, ứng dụng có tiếp tục hoạt động hay cần bổ sung mount có giới hạn?

### 16.2. Đọc image config trước khi chạy

Khi image đã có trong local image store:

~~~sh
# IMAGE: tên/digest đã được phê duyệt, KHÔNG phải một image công khai tùy ý.
IMAGE="registry.example.test/approved/orders-api@sha256:<FINAL_DIGEST>"

# Chỉ quan sát default user, working directory và lệnh khởi động.
docker image inspect "$IMAGE" \
  --format 'User={{.Config.User}} Workdir={{.Config.WorkingDir}}'

docker image inspect "$IMAGE" \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
~~~

Ví dụ output có thể là:

~~~text
User=10001:10001 Workdir=/app
Entrypoint=["/app/server"] Cmd=[]
~~~

Những dòng output là **giả định**. Nếu `Config.User` là chuỗi rỗng, phải xem base image/runtime policy; không tự kết luận Pod thực tế chắc chắn đang chạy root. Nếu `User` là tên, phải xác định numeric UID khi chạy bằng một nguồn đáng tin.

### 16.3. Quan sát process từ trong container lab có công cụ

Với image lab chứa shell, `id` và `grep`, sau khi xác nhận image tin cậy và có quyền chạy, có thể sử dụng lệnh thử nghiệm **không có network, không mount host**:

~~~sh
# MẪU TÙY CHỌN: thay IMAGE bằng image lab đã được cho phép.
docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  IMAGE \
  sh -c 'id; grep -E "^(Uid|Gid|Groups|CapEff|NoNewPrivs|Seccomp):" /proc/self/status'
~~~

Lệnh này chỉ phù hợp nếu image có `sh`, `id` và `grep`, entrypoint cho phép override command theo runtime semantics và ứng dụng không cần network. Nếu image dùng `ENTRYPOINT` cố định, truyền `sh -c` có thể trở thành **argument cho binary** thay vì shell; người học phải dùng image lab được thiết kế cho bài hoặc cơ chế được chủ sở hữu cho phép. **Không thêm privileged/host mounts** để ép lệnh chạy.

Với distroless/`scratch` không có shell, dùng metadata từ runtime, agent quan sát node hoặc endpoint ứng dụng kiểm tra danh tính được thiết kế riêng cho lab; không đưa debug shell vào image production chỉ vì bài thực hành.

### 16.4. Kiểm thử đường đọc và ghi có giới hạn

Trong một image lab có shell và file quyền phù hợp, người học có thể kiểm tra các đường giả định:

~~~sh
# Chỉ chạy BÊN TRONG container lab đã được phép, không trên host.
id
stat -c '%a %u:%g %n' /app /app/server /var/lib/app
test -r /app/server && echo "app can read binary"
test -x /app/server && echo "app can execute binary"
test -w /app/server && echo "WARN: app can write executable"
test -w /var/lib/app && echo "app can write state directory"
~~~

`test -w` phụ thuộc kiểm tra quyền mà shell/runtime thực hiện và **không xác nhận mọi thao tác ghi thật** (mount read-only, ACL, LSM và điều kiện khác vẫn có thể tác động). Nếu cần thử tạo file, chỉ làm trong temp/state directory **của lab**, tránh file production và dọn đúng file được tạo; không thay owner/chmod host.

### 16.5. Bảng ghi nhận kết quả

| Kiểm tra | Nguồn bằng chứng | Kỳ vọng | Đã đo / chưa xác minh |
| --- | --- | --- | --- |
| Image default user | `Config.User` | Numeric non-root hoặc user rõ UID | ... |
| Process UID/GID | `id`/`/proc/.../status` | UID không phải 0, group theo thiết kế | ... |
| Capabilities | `CapEff`/`CapBnd`, runtime config | Không có capability rộng ngoài nhu cầu | ... |
| Code owner/mode | `stat /app/server` | App không writable code | ... |
| Data owner/mode | `stat /var/lib/app` | App có thể ghi đúng state | ... |
| Temp access | `/tmp`/tmpfs metadata | Ghi được theo giới hạn | ... |
| Read-only rootfs | Runtime mount config và test | Không ghi vào image rootfs | ... |
| No-new-privs/seccomp | `NoNewPrivs`/`Seccomp` | Theo policy runtime | ... |
| Startup/health | Log/health endpoint | Ứng dụng chạy đúng dưới UID non-root | ... |

**Tiêu chí đạt:** phân biệt được **giá trị khai báo**, **trạng thái chạy** và **thành công của thao tác nghiệp vụ**; không gắn PASS khi chưa có quan sát. Nếu image không có shell, biết chọn bằng chứng tương đương mà không nới quyền.

## 17. Bài thực hành B — Review Dockerfile và sửa theo least privilege

### 17.1. Dockerfile có nhiều vấn đề

Đây là bản cố ý chưa tốt để người học phân tích, **không dùng cho release**:

~~~dockerfile
# ANTI-PATTERN: nhiều vấn đề về quyền và chuỗi cung ứng.
FROM python:latest
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
RUN useradd -u 10001 app
RUN chmod -R 777 /app
CMD ["python", "main.py"]
~~~

Hãy tìm **ít nhất tám vấn đề**. Các điểm gợi ý:

1. `FROM python:latest` không pin digest, cần verify publisher và platform.
2. `COPY . .` có thể đem secret/artifact không cần từ context vào image.
3. Dependency không được kiểm tra đã khóa, `pip install` có thể thay package giữa các lần build.
4. Tạo user `app` nhưng **không có `USER` cuối**, process có thể vẫn root.
5. `chmod -R 777 /app` khiến nhiều file bất cứ user nào cũng có quyền ghi; tăng nguy cơ sửa code.
6. Không xác định primary GID/home của user hoặc đường dữ liệu ghi hợp lệ.
7. App có thể ghi cache/temp/log vào đường thuộc root hoặc rootfs read-only.
8. Không rõ cách ứng dụng chạy dưới `runAsNonRoot`, seccomp/LSM/capabilities và volume policy.
9. Không có kiểm tra final image config và runtime process.
10. Build/layer có thể chứa package/script/secret không thuộc chính sách.

### 17.2. Nhiệm vụ cải thiện

Viết lại Dockerfile với:

- Base image từ registry/repository được phép, **pin digest đã verify** và ghi platform.
- Tạo UID/GID hoặc chọn numeric UID phù hợp với base và runtime.
- Các thao tác package/user creation được bố trí **trước `USER`** khi cần root.
- Code/config không writable bởi process ứng dụng.
- State/cache/temp được thiết kế tách biệt, không `chmod 777`.
- `USER` đặt trong final stage trước lệnh chạy; final image có owner/mode phù hợp.
- Không mang secrets vào image, có `.dockerignore` và quản lý dependency.
- Các bước kiểm tra image config, process UID và startup/health.

### 17.3. Mẫu sửa có cấu trúc

~~~dockerfile
# TEMPLATE: phải thay digest bằng artifact đã được phê duyệt.
FROM registry.example.test/approved/python-runtime@sha256:<BASE_DIGEST>

USER root
RUN groupadd --gid 10001 app && \
    useradd --uid 10001 --gid 10001 --no-create-home \
      --shell /usr/sbin/nologin app
WORKDIR /app
RUN install -d -m 0750 -o 10001 -g 10001 /var/lib/app

COPY --chown=0:0 requirements.txt /app/requirements.txt
RUN python -m pip install --no-cache-dir -r /app/requirements.txt
COPY --chown=0:0 . /app/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "orders_api"]
~~~

Mẫu vẫn đòi kiểm tra base có `groupadd`/`useradd`/`install`/`pip`, có source module, hash/lock dependencies và `.dockerignore`; chưa giải quyết mọi package CVE, khả năng log, temp hay runtime storage. Điểm đánh giá là **cách phân tích ranh giới quyền**, không phải copy mẫu và tuyên bố production đã an toàn.

### 17.4. Bài tập quyền volume

Giả định Pod chạy UID 10001, primary GID 10001, nhưng thư mục gắn PVC có mode `0755` và owner `0:0`. Ứng dụng không ghi được file `state.db`. Trả lời:

1. Vì sao `RUN chown /var/lib/app` trong Dockerfile không nhất thiết giải quyết được?
2. Những thông tin cần kiểm tra từ storage, mount, ACL, SELinux và user namespace là gì?
3. Nếu CSI hỗ trợ `fsGroup`, nhóm nào nên được cấp? Có ảnh hưởng Pod khác dùng chung PVC không?
4. Có cần nâng Pod lên root hoặc `CAP_DAC_OVERRIDE` không? Vì sao?
5. Phương án nào vừa hoạt động vừa giữ quyền tối thiểu trong môi trường thật?

**Đáp án định hướng:** volume mount có thể che quyền file image; cần xử lý permission qua volume provisioning/`fsGroup`/ACL/CSI phù hợp, hạn chế chia sẻ group, và kiểm chứng process thực sự có quyền. Không đưa ra một lệnh `chown -R` production chung cho mọi storage.

## 18. Chẩn đoán lỗi `permission denied` sau khi chuyển sang non-root

### 18.1. Một lỗi, nhiều nguyên nhân

Lỗi `EACCES`/`EPERM` hoặc “permission denied” có thể đến từ DAC/ACL, LSM, seccomp, mount read-only, capabilities, user namespace mapping hoặc thậm chí quyền API/ServiceAccount. Cần xác định **operation** thất bại và lớp kiểm tra liên quan, không mặc định do `USER`.

~~~mermaid
flowchart TD
    A["Ứng dụng lỗi sau khi chạy non-root"]
    B["Xác định file, syscall, port, API và thời điểm"]
    C["Xác minh UID/GID/Groups của process"]
    D{"Lỗi filesystem?"}
    E["Xem file owner/mode/ACL, mount, volume, LSM labels"]
    F["Xem low port, capabilities, seccomp, API/RBAC"]
    G{"Nghiệp vụ có thật sự cần thao tác?"}
    H["Bỏ thao tác hoặc sửa đường dẫn/chức năng"]
    I["Cấp ngoại lệ tối thiểu đúng resource, test lại"]
    A --> B --> C --> D
    D -->|Có| E --> G
    D -->|Không hoặc chưa rõ| F --> G
    G -->|Không| H
    G -->|Có| I
~~~

### 18.2. Ma trận sự cố phổ biến

| Triệu chứng | Giả thuyết | Cách xử lý an toàn |
| --- | --- | --- |
| `pip install` lỗi trong build sau `USER` | Lệnh ghi system site-packages khi process non-root | Cài trước `USER` hoặc dùng virtualenv/build stage riêng có quyền phù hợp |
| App không khởi động vì binary permission | File mode thiếu execute hoặc directory thiếu traverse | Xem owner/mode, đặt `COPY --chmod`/`chmod` hẹp đúng file |
| Không ghi được `/app/logs` | Code directory root-owned/read-only | Ghi stdout hoặc mount log path có quyền; không chown toàn code |
| Không ghi `/tmp` | Rootfs read-only hoặc tmp mount thiếu | Dùng tmpfs/`emptyDir` có giới hạn, kiểm tra mode |
| Không ghi PVC dù image đã chown | Volume che đường trong image; CSI permissions khác | Kiểm tra owner/ACL/`fsGroup`/SELinux/storage |
| Thư viện lỗi `getpwuid`/`HOME` | Numeric UID không có account entry hoặc home không tồn tại | Dùng user database/ENV/volume thích hợp hoặc base khác |
| Không bind port 80 | Port privilege/sysctl, capability liên quan | Chuyển app sang 8080 và Service/Ingress |
| Không đọc được ConfigMap/Secret | File mode/group, volume policy, LSM | Điều chỉnh secret projection/group đúng nhu cầu, không cấp root mặc định |
| Pod `runAsNonRoot` không khởi động | Image dùng named user không thể xác minh UID hoặc UID root | Đặt numeric `runAsUser`, điều chỉnh image default và test |
| App chạy khi `docker run --user 0` nhưng lỗi non-root | Quyền file/volume chưa chuẩn bị hoặc app yêu cầu đặc quyền | Xác định thao tác cần thiết, sửa scope quyền, không giữ override root |
| Startup script `chown` báo Operation not permitted | Entrypoint cố sửa owner khi chạy non-root | Chuyển provisioning vào build/storage/init workflow phù hợp |
| App chỉ lỗi khi bật seccomp/LSM | Profile syscall/MAC hoặc quy tắc file thiếu | Thu thập audit, test chức năng, cấp rule hẹp có owner |
| Local chạy được nhưng cluster lỗi | Platform UID mapping, mounts, Pod Security, CSI, SELinux khác | So sánh config và runtime evidence, tránh suy từ local |

### 18.3. Trình tự chẩn đoán

1. Ghi đúng container, image digest, Pod/node hoặc Docker daemon, thời điểm và thao tác lỗi.
2. Xác minh `Config.User` và các override trong Docker/Compose/Pod.
3. Lấy UID/GID/groups của **process ứng dụng**, không chỉ terminal của người điều tra.
4. Với file: xem đường cha, owner, mode, ACL, mount source/read-only, SELinux/AppArmor context.
5. Với volume: xác định driver, `fsGroup`, user namespace mapping, shared access và khả năng chown/chmod.
6. Với syscall/socket/port: xem capabilities, seccomp, LSM, sysctl và resource policy.
7. Hỏi thao tác có cần thiết cho nghiệp vụ không. Nếu không, sửa ứng dụng; nếu có, cấp quyền hẹp vào đúng resource.
8. Test lại startup, chức năng ít dùng, load, shutdown, rotation of secrets và recovery.
9. Ghi kết quả và chủ sở hữu; không dùng root/privileged/`chmod 777` làm fix vĩnh viễn.

### 18.4. Một số cách “sửa nhanh” không nên dùng

~~~text
Không khuyến nghị:
  USER root             # để bỏ qua mọi lỗi ghi file
  chmod -R 777 /app      # cấp quyền ghi cho bất kỳ UID nào
  privileged: true      # mở rộng quyền runtime
  CAP_DAC_OVERRIDE      # vượt nhiều kiểm tra DAC thay vì sửa path
  mount docker.sock     # trao đường quản trị host không liên quan
  bỏ readOnlyRootFilesystem / seccomp / SELinux mà không phân tích
~~~

Lỗi `permission denied` là một **tín hiệu về ranh giới quyền**. Phương pháp tốt là hiểu ranh giới, xác định nhu cầu hợp lệ và mở đúng ngoại lệ nhỏ nhất — không xóa toàn bộ ranh giới.

## 19. Những kịch bản đe dọa khi `USER` bị dùng sai

Các kịch bản là **giả thuyết có điều kiện**, không phải bằng chứng rằng một container cụ thể đã bị xâm phạm. Chúng dùng để lựa chọn biện pháp kiểm soát theo tài sản, đường truy cập và quyền thực tế.

### 19.1. Kịch bản A — Tạo user nhưng bỏ quên `USER`

**Bối cảnh:** image chứa account `app` có UID 10001 nhưng Dockerfile final stage không có `USER`; base runtime mặc định root. CI kiểm tra bằng cách tìm chuỗi `useradd` và gắn nhãn “đã harden”.

- **Điểm yếu:** có user database không đồng nghĩa process chạy dưới user đó.
- **Đường tác động:** nếu ứng dụng có lỗ hổng và runtime process là UID 0, kẻ tấn công được hưởng những quyền process root thực sự có trong namespace và mount.
- **Bằng chứng cần có:** final `Config.User`, Pod/Compose override và `Uid/Gid` của process.
- **Giảm thiểu:** khai báo `USER 10001:10001` trong final stage, có runtime policy và test process identity, không chỉ regex sự hiện diện của `useradd`.

### 19.2. Kịch bản B — `USER` đúng nhưng code writable bởi app user

**Bối cảnh:** image chạy UID 10001, toàn bộ `/app` cũng được `chown -R 10001` và mount writable. Ứng dụng cho phép upload hoặc có lỗi thao tác path.

- **Điểm yếu:** process có thể sửa chính executable/script/config trong những nơi mà nó có quyền ghi.
- **Hậu quả có điều kiện:** sự cố của một tiến trình có thể làm thay đổi ứng dụng trong cùng runtime instance hoặc ảnh hưởng lần thực thi tiếp theo, tùy mount/persistence.
- **Bằng chứng:** owner/mode `/app`, rootfs mount flags, application upload paths, entrypoint và file execution behavior.
- **Giảm thiểu:** giữ code/config root-owned/read-only, tách state upload/cache vào thư mục hoặc volume có quyền hẹp, kiểm soát path.

**Điểm tinh tế:** non-root không tương đương immutable code. Một user không đặc quyền vẫn có toàn quyền trên những file nó sở hữu và được phép ghi.

### 19.3. Kịch bản C — Runtime override chạy root dù Dockerfile an toàn

**Bối cảnh:** final image đặt `USER 10001`, nhưng manifest hoặc Compose thêm `user: "0"` để sửa nhanh lỗi volume. Ngoại lệ vẫn tồn tại sau rollout.

- **Điểm yếu:** runtime identity thực tế khác image default.
- **Hậu quả:** một số thao tác vốn bị DAC từ chối có thể được phép tùy quyền, capabilities và namespace; rủi ro ảnh hưởng khi bị khai thác tăng.
- **Bằng chứng:** effective Pod/Compose spec, admission decisions, `Config.User`, process Uid/Gid, change ticket.
- **Giảm thiểu:** sửa quyền volume đúng nguồn, áp `runAsNonRoot`/admission, cảnh báo runtime UID 0 ngoài allowlist và đặt expiry cho ngoại lệ.

### 19.4. Kịch bản D — Non-root có quyền group nhạy cảm

**Bối cảnh:** process non-root có supplementary GID trùng group của Docker/CRI socket hoặc thư mục chứa secrets chung; một hostPath/socket được mount vào workload.

- **Điểm yếu:** UID không phải root nhưng group có thể cho phép truy cập tài nguyên quản trị/nhạy cảm.
- **Hậu quả:** container có thể gửi request tới daemon quản trị hoặc đọc dữ liệu mà group được phép, tùy runtime/LSM/ACL.
- **Bằng chứng:** `/proc/<pid>/status` Groups, socket owner/GID/mode, mounts, Pod `supplementalGroups` và RBAC/admission.
- **Giảm thiểu:** không mount socket quản trị, không gán group hạ tầng cho app, phân tách volumes và scope ServiceAccount; review numeric GID chứ không chỉ tên group.

### 19.5. Kịch bản E — Entrypoint root tự `chown` dữ liệu để chạy được

**Bối cảnh:** image dùng `ENTRYPOINT` là shell script, mặc định chạy root để `chown -R /data` rồi mới chuyển user. Storage là PVC lớn, được dùng chung nhiều Pod.

- **Điểm yếu:** startup cần root, có thể đổi ownership của dữ liệu không thuộc riêng app, và thời gian khởi động tăng theo số file.
- **Rủi ro:** quyền file bị thay rộng, ảnh hưởng workloads khác, có thể làm mất khả năng phục hồi và mở cửa khi script xử lý path không đúng.
- **Bằng chứng:** script entrypoint, mount path/source, user lúc PID 1 khởi động, owner/ACL PVC, runtime constraints.
- **Giảm thiểu:** provisioning ownership/ACL qua storage/CSI/`fsGroup` phù hợp, tránh recursive chown mỗi startup, chạy app non-root từ đầu.

### 19.6. Kịch bản F — Image chạy non-root nhưng có credential quá rộng

**Bối cảnh:** API chạy UID 10001 nhưng được mount Kubernetes ServiceAccount token có quyền sửa mọi secrets trong namespace và cho egress rộng.

- **Điểm yếu:** file/UID isolation không giới hạn quyền của token ở API server.
- **Hậu quả:** khi ứng dụng bị chiếm, attacker có thể lạm dụng quyền **hợp lệ của token**, bất kể user không phải root.
- **Bằng chứng:** service account, RBAC bindings, token scope, Secret mounts, network policy và audit.
- **Giảm thiểu:** automount token khi thật sự cần, RBAC tối thiểu, service account riêng theo workload, short-lived credentials và monitoring.

### 19.7. Xếp mức ưu tiên

| Phát hiện | Mức ưu tiên rà soát định hướng | Vì sao? |
| --- | --- | --- |
| Image final ứng dụng public chạy UID 0 không có lý do | Cao | Tăng quyền sẵn có trong nhiều đường thao tác |
| App non-root nhưng mount socket daemon rootful | Cấp thiết | Non-root không chặn đường quản trị host |
| `/app` writable bởi runtime user và nhận input không tin cậy | Cao | Tăng nguy cơ thay đổi code/config |
| PVC mismatch owner khiến app không chạy | Ưu tiên vận hành cao | Có thể gây outage; sửa hẹp chứ không nâng quyền |
| UID số không có passwd entry nhưng app vẫn chạy đúng | Theo bối cảnh | Không phải lỗi nếu dependency không cần NSS |
| Image có user account nhưng chưa có `USER` cuối | Cao | Mặc định runtime có thể không bảo vệ như review kỳ vọng |

Mức độ thực tế còn phụ thuộc độ nhạy workload, mount, capabilities, LSM, secret/API scope và điều kiện exploit. Không kết luận “đã thoát container” chỉ vì thấy root, hoặc “an toàn tuyệt đối” chỉ vì thấy non-root.

## 20. Kiểm tra tự động trong CI/CD và admission

### 20.1. Điều kiện chấp nhận image

Trước khi ký/promote final image, một pipeline có thể yêu cầu:

| Kiểm soát | Bằng chứng cần | Không nên chỉ làm |
| --- | --- | --- |
| Base provenance | Registry/repository/digest đã verify signer/provenance/scan | Tin tên image hoặc tag |
| User creation | UID/GID không trùng ID nhạy cảm, account semantics đúng base | Grep có chuỗi `useradd` |
| Final `Config.User` | Numeric UID/GID non-root theo policy hoặc exception rõ | Grep có bất kỳ `USER` ở builder |
| Runtime process | Test PID process thật chạy UID/GID dự kiến | Chạy `id` trong builder stage |
| File owner/mode | Code/config không writable, write paths tối thiểu | `chown -R app:app /app` toàn bộ |
| Volumes | Test data/temp/secret paths trên storage đại diện | Chỉ tin permission trong image |
| Privilege controls | Capabilities, `no-new-privs`, seccomp/LSM, read-only rootfs | Chỉ đặt `USER` rồi bỏ policy |
| Compatibility | Startup, health, DNS/TLS, load, shutdown và recovery | Chỉ chạy `--version` |
| Supply chain | Lock dependencies, SBOM/CVE, final signature/provenance | Cho image chưa verify vào production |
| Policy drift | Admission từ chối `runAsUser: 0` ngoài ngoại lệ | Tin mọi deployment tuân image default |

### 20.2. Một pipeline có các bước rõ ràng

~~~mermaid
flowchart TD
    A["Review Dockerfile / source / dependencies"]
    B["Verify base digests / provenance / SBOM"]
    C["Build image trong builder phù hợp"]
    D["Inspect final Config.User và permissions"]
    E["Chạy smoke tests non-root trên lab"]
    F["Test read-only rootfs, volumes, caps/seccomp"]
    G{"Bằng chứng PASS theo policy?"}
    H["Block + issue/exemption review"]
    I["Scan, attest, sign final image digest"]
    J["Admission: enforce runtime identity"]
    K["Quan sát UID/GID thực sau deploy"]
    A --> B --> C --> D --> E --> F --> G
    G -->|Không| H
    G -->|Có| I --> J --> K
~~~

**Không trao quyền tự chứng nhận cho mã không tin cậy:** script từ pull request có thể in `PASS` nhưng không chạy kiểm tra. Các bước policy và phát hành nên do job/service được bảo vệ thực thi, với logs/audit, owner và quyền sử dụng signing credentials riêng.

### 20.3. Kiểm tra static bằng linter

Các Dockerfile linters/build checks có thể phát hiện một phần các lỗi về thứ tự, cú pháp hoặc policy:

- Final stage không có `USER` non-root khi tổ chức yêu cầu.
- `USER root` xuất hiện sau lần chuyển non-root và không được thay lại.
- `COPY` dữ liệu có khả năng nhạy cảm, `chmod 777` hoặc chown quá rộng.
- Tham chiếu base không pin digest hoặc không thuộc registry allowlist.
- Build-stage và final-stage user bị nhầm, `ARG` làm thay đổi effective base.

Tuy nhiên **đừng dùng grep đơn giản để xem chữ `USER` là PASS**. Cần parse Dockerfile theo builder semantics, các `FROM` mới, `ARG`/`COPY --from`, stage target và image config cuối; với image không có account database, tên user có thể cần resolve.

### 20.4. Kiểm tra metadata của final image

Một kiểm tra đơn giản trong môi trường được cấp quyền:

~~~sh
# Mẫu inspection image đã có; không thay policy runtime.
docker image inspect "IMAGE" --format '{{.Config.User}}'
~~~

Kiểm tra này chỉ trả về **mặc định của image**. CI còn cần test runtime trên image/target platform phù hợp và lưu kết quả kèm final digest. Trường rỗng không phải PASS mặc định; nếu tổ chức chấp nhận image thiếu `USER` vì Pod ép `runAsUser`, đó phải là ngoại lệ có giải thích và policy cưỡng chế ở deployment.

### 20.5. Pseudocode policy non-root

~~~text
INPUT: final image digest, intended runtime spec, platform, policy

require image.publisher_and_digest_verified
require image.scan_and_sbom_policy_passed

default_user = inspect_final_image_config(image, platform).User
require default_user resolves to numeric non-root UID
       OR documented exception with enforced runtime UID

require code_and_config_are_not_writable_by_application_uid
require write_paths_are_scoped_and_have_compatible_permissions
require no_unnecessary_setuid_or_file_capabilities

run representative tests with:
    UID/GID from intended deployment policy
    read-only rootfs and required volumes
    minimal capabilities, seccomp and applicable LSM
    no host runtime socket and no extra secrets

require startup, health, data/write and shutdown tests pass
require effective UID/GID and capabilities match policy
require deployment admission rejects unauthorized UID 0

approve and sign final artifact digest, store evidence/owner/date
~~~

Đây là **pseudocode**, không phải API có sẵn. Kiểm tra file owner/mode có thể làm qua image filesystem inspection hoặc test runtime phù hợp. Nếu image distroless không có shell, không được xem “không chạy được `id`” là không đạt; dùng quan sát từ runtime/agent và bằng chứng thay thế.

### 20.6. Quản lý ngoại lệ cần root

Một số system agents, init tasks hoặc workload đặc thù có thể cần quyền cao. Chính sách nên yêu cầu:

1. Chức năng nào không thể chạy non-root?
2. Có thể chuyển công việc đặc quyền sang thành phần riêng không?
3. Quyền có giới hạn bởi node pool, ServiceAccount, seccomp/LSM, network và mount không?
4. Có kiểm thử cho cả tính đúng chức năng và blast radius không?
5. Ai phê duyệt, expiry khi nào, và điều kiện gỡ ngoại lệ?

Không tự coi mọi workload hệ thống có lý do mặc định để chạy `privileged`; cũng không “làm khó” chức năng hợp lệ bằng một rule chung không có quy trình đánh giá ngoại lệ.

## 21. Những ngộ nhận phổ biến về `USER` và chạy non-root

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Chỉ cần `RUN useradd app` là ứng dụng sẽ chạy non-root.” | Tạo account không tự đặt runtime identity; cần `USER` hoặc runtime securityContext. |
| “Dòng `USER 10001` xuất hiện ở bất kỳ stage nào cũng đủ.” | Phải kiểm tra **final stage** và những override khi chạy. |
| “`USER` sẽ chown mọi file đã `COPY` trước đó.” | `USER` thay danh tính process, không hồi tố thay file ownership. |
| “`COPY` sau `USER app` mặc định thuộc user app.” | File copy có ownership theo builder semantics/`--chown`; không suy từ `USER`. |
| “Non-root phải sở hữu toàn bộ code trong `/app`.” | Code/config thường nên root-owned/read-only đối với app user; chỉ state cần writable. |
| “`chmod 777` là cách tiêu chuẩn để hỗ trợ non-root.” | Nó mở quyền quá rộng; phải cấu hình UID/GID/ACL và đúng path. |
| “UID 10001 là chuẩn an toàn duy nhất.” | Có nhiều UID non-root hợp lệ; phải phù hợp platform, volumes, namespace và policy. |
| “User có tên trong `/etc/passwd` thì chắc chắn đang chạy.” | Database và runtime process credentials là hai thứ khác nhau. |
| “Image không có `/etc/passwd` không thể chạy non-root.” | Numeric UID/GID có thể chạy không cần tên user; một số thư viện vẫn cần NSS. |
| “Shell `nologin` ngăn ứng dụng thực thi mọi lệnh.” | Shell setting chủ yếu liên quan đăng nhập; không thu hồi quyền code/process đã có. |
| “`USER app` luôn tốt hơn `USER 10001`.” | Tên dễ đọc nhưng runtime/Kubernetes có thể khó xác định numeric identity; chọn theo nhu cầu. |
| “`USER` ở builder stage tự truyền sang final stage.” | Stage mới từ base độc lập có user config riêng; phải kiểm tra final. |
| “Build-time root nghĩa production image chạy root.” | Đây là hai giai đoạn; final `USER` và runtime policy quyết định danh tính thực. |
| “Runtime chạy non-root nên Docker daemon chắc cũng non-root.” | Dockerfile `USER` khác rootless daemon và userns-remap. |
| “Image `USER 10001` thì không ai có thể override sang root.” | Docker/Compose/Kubernetes có thể cấu hình user khác nếu quyền/admission cho phép. |
| “`runAsNonRoot` tự sửa mọi lỗi permission.” | Nó ràng buộc identity theo phạm vi hỗ trợ, không chown image/PVC hoặc thêm quyền cần thiết. |
| “`fsGroup` chown mọi volume của Kubernetes.” | Còn tùy loại volume/CSI, policy và điều kiện storage. |
| “Chown path trong Dockerfile sẽ sửa owner PVC mount vào cùng path.” | Volume có thể che filesystem image và có ownership riêng. |
| “Rootfs read-only nghĩa process không ghi vào bất kỳ đâu.” | Volume/tmpfs writable vẫn cho ghi ở các mount được cấp. |
| “Non-root không thể bind một cổng HTTP bất kỳ.” | Cổng cao như 8080 thường phù hợp; cổng thấp phụ thuộc capability/sysctl và network design. |
| “Non-root chặn toàn bộ credential theft.” | Process vẫn có thể đọc secret và dùng API token được cấp hợp lệ. |
| “Image nhỏ/distroless và có `USER` thì không cần seccomp.” | System calls, capabilities, LSM, volumes và API permissions vẫn cần kiểm soát. |
| “Không có shell trong image nghĩa không có nguy cơ RCE.” | Ứng dụng vẫn có thể thực thi logic và truy cập tài nguyên được cấp. |
| “Kiểm tra `docker image inspect .Config.User` đủ để tuyên bố runtime non-root.” | Phải xem override và UID/GID của đúng process đang chạy. |
| “Nếu app lỗi khi non-root, production nên dùng root cho ổn định.” | Cần xác định lỗi file/volume/cache/port rồi sửa quyền hẹp, có ngoại lệ được review nếu thật sự cần. |

## 22. Câu hỏi ôn tập kèm giải thích

**Câu 1. `USER` trong Dockerfile tác động đến những thành phần nào?**  
Nó thiết lập danh tính mặc định cho các `RUN` tiếp theo trong build stage và user/group mặc định khi container chạy từ final image. Runtime có thể override, và lệnh không tự tạo user hay chown file.

**Câu 2. Vì sao `useradd app` không đủ để chứng minh image chạy non-root?**  
Nó chỉ tạo bản ghi account. Nếu image không đặt `USER app` hoặc `USER <UID>`, và base mặc định root, process runtime vẫn có thể chạy root.

**Câu 3. Cần đặt `USER` trước hay sau khi cài package bằng root?**  
Thông thường thực hiện thao tác đòi root ở các bước build được kiểm soát trước, chuẩn bị ownership/mode, rồi đặt `USER` non-root trước các bước chạy ứng dụng và lệnh final. Nếu dùng build stage riêng có thể giảm nhu cầu root trong runtime image.

**Câu 4. Tại sao code nên root-owned nhưng app user vẫn đọc/execute được?**  
Process không cần quyền ghi lên code để chạy. Giữ code không writable bởi runtime user giúp giảm hậu quả khi ứng dụng bị điều khiển, trong khi state/data được ghi vào path riêng.

**Câu 5. `COPY --chown=10001:10001` có tự làm file executable không?**  
Không. Owner và mode là hai thuộc tính khác nhau; cần bảo đảm execute bit và quyền traverse trên directory. Có thể dùng `COPY --chmod` khi builder hỗ trợ.

**Câu 6. Nếu `USER 10001:10001` không có bản ghi `/etc/passwd` thì điều gì có thể xảy ra?**  
Kernel vẫn có thể chạy process với numeric UID/GID, nhưng chương trình gọi user lookup hoặc dùng home/cache theo tên có thể lỗi. Cần test và bổ sung user database/cấu hình khi thật sự cần.

**Câu 7. Tại sao đặt `USER` trong builder stage không đảm bảo final image non-root?**  
Vì `FROM` bắt đầu một stage mới có base config riêng. Final stage phải đặt user và kiểm tra `Config.User`/runtime identity của chính image cuối.

**Câu 8. Có thể dùng `USER 10001` trên `scratch` không?**  
Có thể chọn numeric UID/GID mà không cần user-management tools. Tuy nhiên binary/runtime files, CA, timezone, user lookup và file permissions phải tương thích; builder/source cũng phải đáng tin.

**Câu 9. Vì sao `WORKDIR /app` chưa bảo đảm app ghi được vào `/app`?**  
`WORKDIR` chủ yếu đặt thư mục làm việc và có thể tạo path; owner/mode và mount flags quyết định khả năng ghi. Thực tế thường **không cần** app ghi vào code directory.

**Câu 10. Tại sao chown `/var/lib/app` lúc build có thể vô hiệu với PVC?**  
Mount PVC ở path đó có thể che nội dung/permissions của image. Volume có owner/ACL và policy CSI riêng, cần xử lý tại provisioning/runtime.

**Câu 11. `fsGroup` khác `runAsGroup` ở đâu?**  
`runAsGroup` chọn primary GID của process. `fsGroup` liên quan group truy cập một số volume và việc xử lý permissions theo hỗ trợ của kubelet/CSI; không phải một cơ chế chown universal.

**Câu 12. `runAsNonRoot: true` có tự sửa image đặt user tên `app` không?**  
Không. Nếu platform không suy numeric UID của image user, nó có thể từ chối khởi động. Nên khai `runAsUser` rõ khi cần và đảm bảo file/volume tương thích.

**Câu 13. Vì sao dùng cổng 8080 thường phù hợp hơn cổng 80 cho app non-root?**  
Cổng cao tránh nhu cầu một số đặc quyền bind cổng thấp trên Linux trong nhiều cấu hình. Service/Ingress có thể nhận cổng 80/443 bên ngoài và chuyển tới container 8080.

**Câu 14. Nếu app cần ghi `/tmp` nhưng rootfs read-only, có nên bỏ non-root không?**  
Không. Cần cấp tmpfs hoặc volume tạm có quyền, size limit và mount path đúng. UID root cũng không tự làm writable một rootfs đã được mount read-only.

**Câu 15. Một image có `USER 10001` nhưng Compose đặt `user: "0"`. Process chạy ai?**  
Runtime có thể override image default bằng user được chỉ định, nếu engine/policy cho phép. Phải quan sát process hiệu lực thay vì chỉ xem Dockerfile.

**Câu 16. Nếu process non-root thuộc group có quyền trên docker.sock thì có an toàn không?**  
Không thể kết luận an toàn chỉ vì UID không phải 0. Khi socket daemon rootful được mount và group cho phép kết nối, process có thể có quyền API hạ tầng rất cao.

**Câu 17. Tại sao `chmod -R 777 /app` nguy hiểm?**  
Nó mở quyền đọc/ghi/thực thi quá rộng trên code và dữ liệu, có thể cho process khác hoặc identity không mong muốn sửa file; cần cấp đúng path và quyền tối thiểu.

**Câu 18. `NoNewPrivs: 1` và `CapEff: 0` có làm mọi secret an toàn không?**  
Không. Chúng giảm một số đường đặc quyền kernel, nhưng không thu hồi quyền ứng dụng đọc Secret volume, token hoặc API. Cần scope credentials và network/API policy.

**Câu 19. Tại sao `docker image inspect` và `/proc/1/status` đều cần khi đánh giá non-root?**  
Image inspect cho biết **default user trong artifact**; `/proc/1/status` cho biết **process thực tế** trong môi trường chạy. Runtime có thể override, và mount/capabilities chỉ có thể đánh giá thêm bằng bằng chứng khác.

**Câu 20. Một app cần root để chown volume khi startup. Lựa chọn nào hợp lý hơn?**  
Xem liệu owner/ACL có thể được quản lý ở storage provisioning, CSI/`fsGroup` hoặc một bước chuẩn bị được phân quyền riêng không. Không biến root entrypoint thành mặc định nếu có phương án ít đặc quyền hơn.

**Câu 21. Nếu platform gán arbitrary UID, Dockerfile cần thiết kế khác gì?**  
Code/config phải đọc/execute được theo policy, nơi ghi phải được cấp quyền qua group/ACL/volume phù hợp, không hard-code home/writable path gắn với một UID cố định, và phải test khi không có passwd entry tương ứng.

**Câu 22. Vì sao cần scan SBOM/CVE và verify base dù image đã non-root?**  
UID/GID chỉ giới hạn một phần đặc quyền khi chạy. Image vẫn có thể chứa dependency lỗi, mã độc hoặc artifact không đúng nguồn; cần các kiểm soát supply chain độc lập.

## 23. Checklist hoàn thành một Dockerfile non-root an toàn

### 23.1. Trước khi viết `USER`

- [ ] **Nguồn image:** base/runner/builder nằm trong registry/repository được phép, pin digest và có bằng chứng signer/provenance/SBOM/CVE theo chính sách.
- [ ] **Yêu cầu quyền:** biết app cần đọc file nào, ghi file nào, mở cổng nào, dùng Secret/API/volume nào.
- [ ] **UID/GID:** chọn ID không đặc quyền phù hợp base, volume, user namespace và chính sách runtime.
- [ ] **User database:** xác định cần tên user, primary group, `HOME`, NSS hay chỉ numeric UID/GID.
- [ ] **Hệ điều hành/base:** biết công cụ tạo user có tồn tại và cú pháp Debian/Alpine/distroless có khác không.
- [ ] **Arbitrary UID:** xác định cluster có thể gán UID không biết trước hay yêu cầu fixed UID.

### 23.2. Trong Dockerfile

- [ ] **Thứ tự:** thao tác cần root được thực hiện trước khi đặt `USER` final non-root.
- [ ] **Không quên chuyển về non-root:** final stage có `USER <UID>:<GID>` (hoặc phương án default khác đáp ứng policy).
- [ ] **Không chỉ tạo user:** có kiểm tra `Config.User`; tạo account không được coi là mục tiêu cuối.
- [ ] **Code immutable:** app không có quyền ghi vào executable/source/config không cần thiết.
- [ ] **Write paths riêng:** tạo owner/mode/ACL cho đúng data/cache/temp paths thay vì `chown -R`/`chmod 777` toàn bộ.
- [ ] **COPY semantics:** dùng `--chown`/`--chmod` theo mục đích, không suy owner từ `USER`.
- [ ] **Multi-stage:** kiểm tra user của final stage riêng; builder và runtime base đều được verify.
- [ ] **Secrets:** không bake token/key vào image layers, `ENV`, `ARG` hay logs.
- [ ] **Entrypoint:** không cần chạy shell script root rồi đổi user nếu có thể chuẩn bị mọi thứ tại build/provisioning.
- [ ] **Port:** ứng dụng ưu tiên cổng cao, tránh capability đặc biệt nếu không cần.

### 23.3. Trước khi promote và triển khai

- [ ] **Image metadata:** final `Config.User` là non-root theo policy hoặc ngoại lệ được kiểm soát.
- [ ] **Process runtime:** UID/GID/groups của ứng dụng đã được đo trên platform mục tiêu, không chỉ từ debug shell.
- [ ] **Filesystem:** code đọc/execute được nhưng không writable; data/volume chỉ ghi theo đúng nhu cầu.
- [ ] **Read-only rootfs:** đã thử với mounts temp/state cần thiết và giới hạn tài nguyên.
- [ ] **Kubernetes/Compose:** runtime không override sang root ngoài policy; `runAsNonRoot`/`runAsUser`/`runAsGroup` tương thích.
- [ ] **Volume:** `fsGroup`/CSI/ACL/SELinux được kiểm chứng, không chown tùy tiện dữ liệu host.
- [ ] **Capabilities/LSM/seccomp:** quyền kernel và MAC theo baseline, không cần privileged hoặc runtime socket.
- [ ] **Ứng dụng:** startup, TLS/DNS, health, logging, shutdown, tải cao và trường hợp lỗi được test.
- [ ] **Chuỗi cung ứng:** final image có SBOM/scan, provenance/signature và digest triển khai đúng artifact đã approve.
- [ ] **Audit:** có owner, thời điểm, bằng chứng và nơi theo dõi runtime UID 0/exception.
- [ ] **Recovery:** có kế hoạch rollback an toàn, xử lý UID mismatch và rotation credentials mà không mở quyền quá rộng.

### 23.4. Mẫu báo cáo quyết định

| Hạng mục | Ghi nhận mẫu | Trạng thái |
| --- | --- | --- |
| Final image | `registry.example.test/approved/orders-api@sha256:<FINAL_DIGEST>` | Chưa xác minh nếu còn placeholder |
| Image default user | `10001:10001` | Đối chiếu với final `Config.User` |
| Effective runtime UID/GID | `10001/10001` | Đo trên process thật |
| Code owner/mode | `root:root`, app chỉ đọc/execute | Đối chiếu `stat`/image filesystem |
| Writable directories | `/var/lib/app` và `/tmp` theo policy | Test đúng volume/mount |
| Pod securityContext | `runAsNonRoot`, `runAsUser`, `runAsGroup`, capabilities drop | Đối chiếu effective spec |
| ServiceAccount/Secrets | Chỉ những quyền app cần | Review RBAC và mount scope |
| Test result | Startup/health/data/TLS/permissions | Có logs/evidence |
| Exception | Owner, phạm vi, expiry, biện pháp bù | Không có nếu không cần |

Bảng là **khung báo cáo**, không phải kết quả kiểm chứng của một deployment cụ thể. Không ghi PASS khi chỉ dựa vào code mẫu chưa chạy, image tag chưa resolve, hoặc user không có quyền xem đúng process/volume.

### Kết luận

**Tạo user thường và đặt `USER` đúng thời điểm** là một thay đổi nhỏ về cú pháp nhưng có ảnh hưởng lớn đến kiến trúc quyền của container: tách việc chuẩn bị image có thể cần root ra khỏi việc thực thi ứng dụng không đặc quyền; bảo vệ code/config khỏi bị sửa; chỉ cấp nơi ghi cần thiết; và đặt danh tính mặc định rõ ràng cho final image.

Trong DevSecOps, quy trình hoàn chỉnh là **kiểm chứng base → chuẩn bị account và filesystem → đặt `USER` non-root trong final stage → kiểm tra runtime UID/GID và volume → kết hợp seccomp/capabilities/LSM/RBAC → giám sát và cập nhật image**. Giá trị thực tế của lệnh `USER` được chứng minh bằng **process và tài nguyên đang chạy đúng policy**, không phải chỉ bằng một dòng Dockerfile.
