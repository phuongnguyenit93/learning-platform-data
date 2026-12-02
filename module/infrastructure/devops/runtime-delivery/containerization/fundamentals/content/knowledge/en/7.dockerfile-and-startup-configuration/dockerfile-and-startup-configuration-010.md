# Thiết lập USER, quyền tệp và COPY với tùy chọn chown

## Bối cảnh và mục tiêu

Dockerfile không chỉ đóng gói mã nguồn và dependency thành image. Nó còn xác định danh tính người dùng chạy ứng dụng và quyền sở hữu của các file trong filesystem. Hai nhóm chỉ thị quan trọng là **USER** và **COPY --chown**.

USER xác định user và group mặc định cho các lệnh RUN tiếp theo trong quá trình build, đồng thời xác định danh tính mặc định của tiến trình khi container khởi chạy qua CMD hoặc ENTRYPOINT. COPY --chown đặt chủ sở hữu và nhóm sở hữu cho file hoặc thư mục được sao chép vào image. Kết hợp đúng hai chỉ thị này giúp ứng dụng chạy với quyền tối thiểu, đọc được file cần thiết và ghi dữ liệu vào đúng thư mục.

Nếu chỉ chuyển sang user không đặc quyền mà không chuẩn bị quyền thư mục, ứng dụng có thể không đọc được cấu hình, không ghi được log hoặc không tạo được file tạm. Ngược lại, nếu để ứng dụng chạy bằng root hoặc cấp quyền ghi quá rộng, một lỗi trong ứng dụng có thể gây ảnh hưởng lớn hơn đến filesystem của container và các volume được mount.

Bài học thuộc chương **Viết Dockerfile và cấu hình khởi chạy ứng dụng** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Giải thích USER tác động đến các lệnh build và tiến trình chạy container như thế nào.
- Phân biệt user/group bên trong image với tài khoản trên host.
- Hiểu quyền sở hữu UID/GID và các quyền đọc, ghi, thực thi của filesystem Linux.
- Dùng COPY --chown để đặt owner và group ngay khi sao chép file vào image.
- Phân biệt tên user/group với UID/GID số trong tùy chọn chown.
- Thiết kế Dockerfile tạo thư mục và cấp quyền cho ứng dụng chạy non-root.
- Nhận biết lỗi permission thường gặp với file trong image và bind mount.
- Áp dụng nguyên tắc least privilege cho image nhiều stage và môi trường triển khai.

## USER trong Dockerfile

### USER xác định danh tính thực thi

Chỉ thị USER có dạng:

    USER <user>[:<group>]
    USER <UID>[:<GID>]

Ví dụ:

    USER app
    USER app:app
    USER 10001
    USER 10001:10001

USER thiết lập user và group mặc định cho các lệnh RUN tiếp theo trong stage hiện tại, đồng thời là danh tính mặc định khi container chạy các lệnh CMD hoặc ENTRYPOINT. Nếu không có USER trong stage, mặc định thường là root.

Ví dụ:

    FROM alpine:3.20

    RUN addgroup -S app && adduser -S -G app app
    USER app

    RUN id

Lệnh RUN cuối được thực thi với danh tính app thay vì root. Khi container được tạo từ image này và không bị ghi đè user ở thời điểm chạy, tiến trình mặc định cũng chạy dưới user app.

USER không tạo user. User hoặc group được tham chiếu phải tồn tại hoặc được runtime hỗ trợ theo cách phù hợp. Với cách dùng tên, thông tin user/group thường được tra cứu từ cơ sở dữ liệu tài khoản trong filesystem của image, chẳng hạn /etc/passwd và /etc/group. Với UID/GID số, không cần tra cứu tên trong các file này để xác định ID.

### USER có phạm vi theo từng stage

Trong Dockerfile nhiều stage, mỗi stage có trạng thái cấu hình riêng. USER được đặt trong stage build không tự động trở thành USER của stage cuối nếu stage cuối bắt đầu bằng một FROM khác.

Ví dụ:

    FROM golang:1.24 AS build
    WORKDIR /src
    COPY . .
    RUN go build -o /out/server ./cmd/server

    FROM alpine:3.20
    COPY --from=build /out/server /usr/local/bin/server
    USER 10001:10001
    ENTRYPOINT ["/usr/local/bin/server"]

Stage cuối đặt USER riêng. Đây là nơi cần kiểm tra danh tính của tiến trình được triển khai. Không nên cho rằng việc builder chạy non-root tự động làm ứng dụng trong image cuối chạy non-root.

### USER không đổi quyền sở hữu file

USER chỉ thay đổi danh tính thực thi. Nó không tự động chown file hiện có, không thay đổi mode của file và không cấp quyền ghi vào thư mục.

Ví dụ:

    FROM alpine:3.20

    RUN addgroup -S app && adduser -S -G app app
    COPY config.yaml /app/config.yaml
    USER app

Nếu file được COPY mặc định thuộc root và thư mục không cho group/other đọc, user app có thể không đọc được file. Tương tự, nếu /app thuộc root và không có quyền ghi phù hợp, ứng dụng app không thể tạo file trong đó.

Cần thiết kế ownership và mode cho từng đường dẫn mà ứng dụng sử dụng. Chuyển sang USER non-root là một bước; chuẩn bị quyền file và thư mục là bước cần thiết đi kèm.

## User, group, UID và GID trong Linux

### Danh tính được kernel sử dụng là UID/GID

Linux dùng số định danh để kiểm tra quyền truy cập filesystem:

- **UID (user ID):** định danh người dùng sở hữu tiến trình hoặc file.
- **GID (group ID):** định danh nhóm chính hoặc nhóm bổ sung của tiến trình/file.
- **Owner:** UID sở hữu inode.
- **Group owner:** GID sở hữu inode.

Tên như app hoặc developers là nhãn dễ đọc được ánh xạ sang UID/GID thông qua cơ sở dữ liệu tài khoản. Kernel thực hiện kiểm tra quyền dựa trên ID số và các nhóm mà tiến trình đang mang.

Có thể xem danh tính của tiến trình trong container bằng:

    id
    id app
    cat /etc/passwd
    cat /etc/group

Ví dụ đầu ra của id có thể cho biết:

    uid=10001(app) gid=10001(app) groups=10001(app)

Số ID mới là giá trị kernel dùng để kiểm tra quyền. Tên user/group có thể khác nhau giữa các image dù ID số giống nhau.

### Quyền rwx

Quyền cơ bản trên file và thư mục Linux thường được biểu diễn bằng ba nhóm:

- Owner: quyền của UID sở hữu.
- Group: quyền của GID sở hữu.
- Other: quyền của các user/group còn lại.

Với file thông thường:

- r cho phép đọc nội dung.
- w cho phép sửa nội dung.
- x cho phép thực thi file, nếu định dạng và các điều kiện khác phù hợp.

Với thư mục:

- r cho phép liệt kê tên entry.
- w cho phép tạo, xóa hoặc đổi tên entry khi các điều kiện quyền liên quan được đáp ứng.
- x cho phép traverse/search thư mục, tức truy cập các entry bên trong khi biết tên.

Ví dụ:

    drwxr-x---  app app  /app
    -rw-r-----  app app  /app/config.yaml
    -rwxr-x---  app app  /app/bin/start.sh

User app có thể traverse và ghi vào /app, đọc config.yaml và thực thi start.sh. Thành viên group app có quyền đọc/traverse theo mode; user khác không có quyền truy cập tương ứng.

### Quyền trên file không giống quyền trên thư mục

Để đọc một file, tiến trình thường cần quyền traverse trên từng thư mục cha và quyền đọc trên file. Để tạo file mới, tiến trình cần quyền ghi và traverse trên thư mục chứa file. Chỉ cấp quyền ghi trên file hiện tại không đảm bảo ứng dụng có thể thay thế file bằng thao tác tạo file tạm rồi rename.

Ví dụ, ứng dụng ghi file /var/lib/app/state.db thường cần quyền ghi và traverse trên thư mục /var/lib/app. Nếu file đã tồn tại nhưng thư mục không cho phép tạo hoặc rename entry, một số kiểu cập nhật atomic có thể thất bại.

Khi chẩn đoán permission denied, hãy kiểm tra toàn bộ đường dẫn, không chỉ file cuối:

    namei -l /var/lib/app/state.db
    ls -ld /var /var/lib /var/lib/app
    ls -l /var/lib/app/state.db

Không phải image nào cũng có sẵn namei. Có thể dùng ls và stat hoặc công cụ tương đương trong môi trường debug.

## COPY --chown

### Đặt ownership ngay khi sao chép

COPY có thể nhận tùy chọn --chown:

    COPY --chown=<user>:<group> <src> <dest>

Ví dụ:

    COPY --chown=app:app ./config/ /app/config/

Các file và thư mục được sao chép vào đích sẽ có owner và group được chỉ định. Nếu không chỉ định --chown, nội dung được COPY vào image Linux thường có UID/GID là 0:0, tức root:root.

COPY --chown giúp tạo file với ownership đúng ngay trong bước sao chép. Cách này thường gọn hơn việc COPY file dưới quyền root rồi chạy thêm một lệnh chown -R ở layer sau.

### Dùng tên user/group

Ví dụ:

    FROM alpine:3.20

    RUN addgroup -S app && adduser -S -G app app
    WORKDIR /app
    COPY --chown=app:app ./src/ /app/src/
    USER app

Khi dùng tên user/group, builder cần tra cứu tên trong cơ sở dữ liệu tài khoản của filesystem đích, thường là /etc/passwd và /etc/group. Vì vậy, user và group cần được tạo trước bước COPY --chown nếu dùng tên.

Một lỗi thường gặp là đặt COPY --chown=app:app trước lệnh adduser/addgroup. Khi builder không tìm thấy tên được yêu cầu trong image stage, bước build có thể thất bại.

### Dùng UID/GID số

Có thể chỉ định ID số:

    COPY --chown=10001:10001 ./src/ /app/src/

Dạng số không cần tra cứu tên trong /etc/passwd hoặc /etc/group. Cách này hữu ích với image tối giản không có tiện ích quản lý user hoặc không chứa cơ sở dữ liệu tài khoản đầy đủ.

Tuy nhiên, dùng ID số đòi hỏi người viết Dockerfile biết ID nào được dành cho ứng dụng và bảo đảm các file, thư mục liên quan được tạo với cùng ID. Nếu image có /etc/passwd, có thể thêm user tương ứng để công cụ trong ứng dụng hiển thị tên thân thiện.

Không nên trộn tên và số tùy tiện trong cùng một biểu thức. Hãy dùng nhất quán dạng user:group hoặc UID:GID để tránh lỗi phân giải và khó đọc.

### Nếu bỏ group

Có thể chỉ định owner mà không nêu group:

    COPY --chown=10001 ./app/ /app/

Khi group bị bỏ qua, group được xác định theo quy tắc của Dockerfile builder và thông tin tài khoản tương ứng. Nếu cần kết quả có thể dự đoán, nên chỉ rõ cả UID và GID hoặc cả user và group.

### COPY --from kết hợp --chown

COPY có thể lấy file từ stage khác:

    FROM golang:1.24 AS build
    WORKDIR /src
    COPY . .
    RUN go build -o /out/server ./cmd/server

    FROM alpine:3.20
    RUN addgroup -S -g 10001 app && adduser -S -D -H -u 10001 -G app app
    COPY --from=build --chown=10001:10001 /out/server /usr/local/bin/server
    USER 10001:10001
    ENTRYPOINT ["/usr/local/bin/server"]

File được lấy từ stage build và được đặt owner/group theo giá trị chown tại stage đích. Ownership của file ở stage nguồn không tự động được giữ lại như một yêu cầu bảo đảm; chỉ thị --chown cho phép xác định ownership mong muốn trong image cuối.

Điều này đặc biệt hữu ích khi stage build chạy bằng root nhưng ứng dụng runtime cần chạy bằng UID không đặc quyền.

## COPY --chown và RUN chown khác nhau thế nào?

Có hai cách thường gặp để thay đổi ownership.

Cách 1: đặt ownership ngay khi COPY:

    COPY --chown=10001:10001 ./app/ /app/

Cách 2: COPY trước rồi đổi ownership trong một bước RUN:

    COPY ./app/ /app/
    RUN chown -R 10001:10001 /app/

Cách thứ hai tạo thêm một bước build. Trong mô hình layer image, file ở layer COPY vẫn tồn tại trong layer trước; layer RUN tiếp theo ghi nhận thay đổi ownership trong filesystem của image. Với tập file lớn, cách này có thể làm tăng kích thước image hoặc dữ liệu phải lưu trong các layer, tùy builder và cách tối ưu.

COPY --chown thường là lựa chọn trực tiếp khi biết trước ownership đích. RUN chown vẫn cần thiết khi ownership được quyết định trong lúc build, phụ thuộc vào thao tác runtime build, hoặc khi cần thay đổi file đã được tạo bởi lệnh RUN.

Không nên chạy chown -R trên toàn bộ filesystem một cách tùy tiện. Chỉ thay đổi quyền sở hữu ở những đường dẫn ứng dụng cần sử dụng.

## Thiết kế Dockerfile chạy non-root

Một mẫu Dockerfile có thể tổ chức theo các bước:

1. Chọn base image phù hợp.
2. Tạo user/group với UID/GID đã xác định.
3. Tạo các thư mục ứng dụng và thư mục dữ liệu.
4. COPY file với owner/group phù hợp.
5. Đặt mode cần thiết cho file thực thi và cấu hình.
6. Chuyển USER sang user không đặc quyền.
7. Khởi chạy ứng dụng bằng exec form.

Ví dụ:

    FROM alpine:3.20

    RUN addgroup -S -g 10001 app \
        && adduser -S -D -H -u 10001 -G app app \
        && install -d -o 10001 -g 10001 /app \
        && install -d -o 10001 -g 10001 /var/lib/app

    WORKDIR /app

    COPY --chown=10001:10001 ./app/ /app/
    COPY --chown=0:0 ./config/default.yaml /etc/app/default.yaml

    USER 10001:10001

    ENTRYPOINT ["/app/server"]

Trong ví dụ:

- User app có UID 10001 và group app có GID 10001.
- /app và /var/lib/app thuộc app để ứng dụng có thể ghi dữ liệu cần thiết.
- File cấu hình mặc định thuộc root:root; ứng dụng chỉ cần đọc.
- USER chuyển tiến trình chạy sang UID/GID 10001.
- ENTRYPOINT dùng exec form để ứng dụng trở thành tiến trình chính, nhận tín hiệu phù hợp hơn.

Nếu ứng dụng cần ghi vào thư mục khác, hãy tạo và cấp quyền cho đúng thư mục đó. Tránh đặt toàn bộ root filesystem ở chế độ ghi cho mọi user.

### Tách file chỉ đọc và thư mục cần ghi

Một image thường có nhiều loại nội dung:

| Nội dung | Quyền sở hữu/mode thường cân nhắc | Lý do |
|---|---|---|
| Binary ứng dụng | root:root, 0755 hoặc mode tối thiểu phù hợp | User ứng dụng chỉ cần thực thi |
| File cấu hình mặc định | root:root, 0644 hoặc chặt hơn | Ứng dụng chỉ cần đọc |
| Script khởi chạy | root:root, 0755 nếu cần chạy | Tránh user ứng dụng sửa script thực thi |
| Thư mục upload | app:app, quyền ghi giới hạn | Ứng dụng cần tạo file |
| Thư mục dữ liệu runtime | app:app, quyền ghi giới hạn | Lưu trạng thái ứng dụng |
| File secret | Quyền đọc giới hạn theo cơ chế secret | Không để user không liên quan đọc |

Đây là ví dụ định hướng. Mode và ownership thực tế cần dựa trên yêu cầu của ứng dụng, cách mount volume và chính sách bảo mật của môi trường.

## COPY --chmod và quyền thực thi

COPY có thể kết hợp --chmod để đặt mode file:

    COPY --chown=0:0 --chmod=755 ./entrypoint.sh /usr/local/bin/entrypoint.sh

Trong ví dụ, file thuộc root:root và có mode 0755. User không đặc quyền có thể thực thi file nếu quyền traverse của các thư mục cha cho phép.

Với cấu hình chỉ cần đọc:

    COPY --chown=0:0 --chmod=640 ./config.yaml /etc/app/config.yaml

Mode 0640 cho owner đọc/ghi và group đọc; other không có quyền. Nếu ứng dụng chạy bằng user app, group của tiến trình cần được cấu hình phù hợp để đọc được file. Nếu không, có thể chọn mode 0644 khi nội dung không nhạy cảm, hoặc dùng group/permission cụ thể.

COPY --chmod và COPY --chown giải quyết hai khía cạnh khác nhau:

- --chown đặt owner và group.
- --chmod đặt permission bits.

Một file có owner đúng nhưng mode không cho phép truy cập vẫn có thể gây permission denied. Ngược lại, mode rộng không nhất thiết là lựa chọn an toàn chỉ vì ứng dụng cần đọc được file.

## Quyền sở hữu trong multi-stage build

Mỗi stage có filesystem và cấu hình riêng. Một stage có thể chạy build tool dưới root, tạo artifact trong /out, rồi stage runtime sao chép artifact sang image cuối với ownership và mode mong muốn.

Ví dụ:

    FROM golang:1.24 AS build
    WORKDIR /src
    COPY . .
    RUN CGO_ENABLED=0 go build -o /out/api ./cmd/api

    FROM scratch AS runtime
    COPY --from=build --chown=65532:65532 /out/api /api
    USER 65532:65532
    ENTRYPOINT ["/api"]

Image scratch không có shell hoặc cơ sở dữ liệu user truyền thống. UID/GID số vẫn có thể được dùng làm danh tính tiến trình, và COPY --chown dạng số không cần tra cứu tên user/group. Tuy nhiên, ứng dụng phải tự đáp ứng các yêu cầu runtime khác như chứng thư CA, timezone data hoặc thư mục có thể ghi nếu cần.

Nếu ứng dụng cần thư mục ghi, phải tạo hoặc cung cấp thư mục đó theo cách phù hợp. Trong image scratch, có thể tạo thư mục ở stage build rồi sao chép thư mục với ownership mong muốn, hoặc dùng volume/bind mount được chuẩn bị ở runtime.

## USER và quyền ghi trong container runtime

USER trong image là danh tính mặc định. Người vận hành có thể ghi đè danh tính lúc chạy, ví dụ:

    docker run --user 20000:20000 my-app:1.0

Khi đó tiến trình có thể chạy với UID/GID 20000:20000 thay cho USER đã khai báo trong image. Nếu thư mục ứng dụng chỉ cấp quyền cho UID 10001, tiến trình mới có thể không đọc hoặc ghi được các đường dẫn đó.

Cần kiểm tra cấu hình runtime như --user, user trong Compose hoặc security context của nền tảng điều phối. Không nên chỉ kiểm tra Dockerfile mà bỏ qua cấu hình triển khai.

Trong Kubernetes, trường securityContext.runAsUser và runAsGroup có thể ghi đè danh tính mặc định của image. fsGroup có thể ảnh hưởng quyền truy cập volume theo loại volume và cách runtime/kubelet xử lý. Các trường này cần được thiết kế nhất quán với UID/GID và ownership đã tạo trong image.

### USER không quyết định quyền của bind mount

Nếu mount thư mục host vào container:

    docker run --rm \
      --user 10001:10001 \
      -v "$PWD/data:/var/lib/app" \
      my-app:1.0

quyền truy cập được kernel kiểm tra trên filesystem của host sau khi xét UID/GID mapping, user namespace, mode, ACL và các chính sách bảo mật liên quan. COPY --chown trong image không thay đổi ownership của thư mục host được bind mount lên đường dẫn đó.

Ví dụ, image có /var/lib/app thuộc UID 10001, nhưng thư mục data trên host thuộc UID 1000 và không cấp quyền ghi cho UID 10001. Ứng dụng vẫn có thể nhận permission denied. Cần chuẩn bị quyền thư mục host hoặc dùng volume được quản lý và cấu hình quyền phù hợp.

Rootless container và user namespace có thể ánh xạ UID/GID trong container sang ID khác trên host. Do đó, ID hiển thị bên trong container không phải lúc nào cũng bằng ID nhìn thấy từ host. Hãy kiểm tra mapping và quyền thực tế thay vì chỉ so sánh tên user.

## Các lỗi thường gặp và cách xử lý

### Build thất bại vì không tìm thấy user/group

Nguyên nhân thường là COPY --chown dùng tên trước khi user/group tồn tại trong stage đích.

Cách xử lý:

- Tạo user/group trước COPY --chown.
- Hoặc dùng UID/GID số nếu đã xác định ID cần dùng.
- Kiểm tra stage đích, đặc biệt khi COPY --from lấy artifact từ stage khác.

### Ứng dụng không đọc được file cấu hình

Kiểm tra owner, group, mode của file và quyền traverse trên thư mục cha:

    id
    ls -l /etc/app/default.yaml
    ls -ld /etc /etc/app

Nếu ứng dụng chỉ cần đọc, cấp quyền đọc tối thiểu cho user hoặc group phù hợp. Không cần chown file cấu hình cho user ứng dụng nếu chính sách muốn giữ file thuộc root và chỉ cho phép đọc.

### Ứng dụng không tạo được file

Kiểm tra thư mục chứa file có quyền ghi và traverse cho UID/GID đang chạy hay không. Nếu ứng dụng ghi file bằng cách tạo file tạm rồi rename, thư mục thường cần quyền ghi và traverse, không chỉ file đích có quyền ghi.

Tạo thư mục với ownership rõ ràng trong Dockerfile:

    RUN install -d -o 10001 -g 10001 /var/lib/app

### COPY --chown không giải quyết được lỗi volume

COPY --chown chỉ tác động file được sao chép vào image. Khi volume hoặc bind mount phủ lên cùng đường dẫn, nội dung và quyền truy cập của mount sẽ chi phối đường dẫn đó. Kiểm tra ownership, mode, ACL và user namespace của volume/host.

### Tiến trình chạy root dù Dockerfile có USER

Có thể cấu hình runtime đã ghi đè user, hoặc entrypoint/supervisor khởi chạy tiến trình con với danh tính khác nếu có quyền phù hợp. Kiểm tra:

    docker inspect --format '{{.Config.User}}' my-app
    docker exec my-app id
    docker top my-app

Config.User thể hiện cấu hình user của container; id cho biết danh tính của tiến trình trong phiên exec. Nếu entrypoint có cơ chế đổi user, cần kiểm tra process tree và cấu hình khởi chạy thực tế.

### File executable nhưng vẫn không chạy được

Mode có bit x chưa đủ. Cần quyền traverse trên thư mục cha, interpreter tồn tại nếu là script, định dạng binary tương thích và filesystem không bị mount với tùy chọn cấm thực thi. Kiểm tra shebang, đường dẫn interpreter, kiến trúc binary và quyền thư mục.

## Bài thực hành tổng hợp

Mục tiêu là build image có user không đặc quyền, đặt ownership cho source và cấu hình, rồi kiểm tra quyền trong container.

### Bước 1: Tạo cấu trúc dự án

    app/
      server.sh
    config/
      app.conf
    Dockerfile

Nội dung app/server.sh:

    #!/bin/sh
    set -e
    echo "running as:"
    id
    echo "configuration:"
    cat /etc/app/app.conf
    echo "writing data:"
    echo "started" >> /var/lib/app/state.log
    cat /var/lib/app/state.log
    exec sleep 3600

Nội dung config/app.conf:

    mode=lab
    message=hello-container

### Bước 2: Viết Dockerfile

    FROM alpine:3.20

    RUN addgroup -S -g 10001 app \
        && adduser -S -D -H -u 10001 -G app app \
        && install -d -o 10001 -g 10001 /app \
        && install -d -o 10001 -g 10001 /var/lib/app \
        && install -d -o 0 -g 10001 /etc/app

    COPY --chown=10001:10001 --chmod=755 app/server.sh /app/server.sh
    COPY --chown=0:10001 --chmod=640 config/app.conf /etc/app/app.conf

    USER 10001:10001
    WORKDIR /app
    ENTRYPOINT ["/app/server.sh"]

Script thuộc UID 10001 và có quyền thực thi. File cấu hình thuộc root và group app, mode 0640 để user app đọc qua group. Thư mục /var/lib/app thuộc app để ứng dụng ghi state.log.

### Bước 3: Build và chạy

    docker build -t user-permission-lab:local .
    docker run -d --name user-permission-lab user-permission-lab:local

Kiểm tra:

    docker logs user-permission-lab
    docker exec user-permission-lab id
    docker exec user-permission-lab ls -l /app /etc/app /var/lib/app

Ứng dụng cần chạy với UID/GID 10001, đọc được cấu hình và tạo state.log.

### Bước 4: Thử ghi vào thư mục không có quyền

    docker exec user-permission-lab sh -c 'touch /etc/app/should-fail'

Lệnh có thể thất bại vì /etc/app thuộc root và user app không có quyền ghi. Đây là kết quả mong đợi của thiết kế quyền tối thiểu: ứng dụng chỉ đọc cấu hình và ghi dữ liệu vào /var/lib/app.

### Bước 5: Ghi đè user lúc chạy

    docker run --rm --user 20000:20000 user-permission-lab:local

Tiến trình có thể không đọc được file cấu hình hoặc ghi được dữ liệu tùy mapping và quyền group. Quan sát thông báo lỗi và so sánh với lần chạy mặc định. Việc ghi đè USER cần đi kèm thiết kế ownership tương thích.

### Bước 6: Dọn dẹp

    docker rm -f user-permission-lab

Image có thể được giữ lại để thực hành tiếp; xóa image chỉ khi không còn cần dùng.

## Checklist thiết kế quyền trong Dockerfile

- Xác định user/group hoặc UID/GID cố định cho ứng dụng.
- Tạo user/group trước khi COPY --chown bằng tên.
- Dùng UID/GID số khi image tối giản không có /etc/passwd hoặc /etc/group.
- Đặt USER ở stage runtime cuối, không giả định USER của stage build được kế thừa.
- Tạo thư mục ghi với owner/group đúng trước khi chuyển sang USER non-root.
- Dùng COPY --chown để đặt ownership ngay khi sao chép file.
- Dùng COPY --chmod để đặt mode cần thiết, không cấp quyền rộng theo thói quen.
- Giữ binary và cấu hình bất biến thuộc root nếu ứng dụng chỉ cần đọc/thực thi.
- Đưa dữ liệu thay đổi thường xuyên vào volume hoặc bind mount có quyền phù hợp.
- Kiểm tra cấu hình --user hoặc securityContext có ghi đè USER của image không.
- Xem xét UID/GID mapping khi chạy rootless hoặc user namespace.
- Kiểm tra quyền toàn bộ đường dẫn, gồm thư mục cha và mount point.

## Ghi nhớ

USER xác định danh tính mặc định cho các lệnh RUN tiếp theo và tiến trình CMD/ENTRYPOINT trong stage hiện tại. USER không tạo tài khoản, không thay đổi ownership file và không cấp quyền truy cập. Vì vậy, khi chuyển ứng dụng sang non-root, cần tạo user/group, chuẩn bị thư mục và đặt quyền cho các file mà ứng dụng cần đọc, ghi hoặc thực thi.

COPY --chown đặt owner và group của file được sao chép vào image. Dùng tên user/group yêu cầu thông tin tài khoản có trong filesystem đích; dùng UID/GID số không cần tra cứu tên. Kết hợp --chown với --chmod để xác định cả ownership và mode. Đặt quyền ngay lúc COPY thường gọn hơn COPY rồi chown -R ở layer sau.

Quyền trong image không tự động quyết định quyền của bind mount hoặc volume. Runtime có thể ghi đè USER, còn rootless/user namespace có thể ánh xạ ID khác nhau giữa container và host. Hãy kiểm tra danh tính thực tế, ownership, mode, ACL và mount khi xử lý permission denied; chỉ cấp quyền tối thiểu cần thiết cho từng đường dẫn ứng dụng sử dụng.
