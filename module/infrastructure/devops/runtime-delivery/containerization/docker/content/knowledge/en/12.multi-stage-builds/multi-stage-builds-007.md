# Quyền sở hữu tệp khi sao chép giữa các giai đoạn

## Mục tiêu và bối cảnh

Trong chương **Build đa giai đoạn** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, chúng ta dùng Dockerfile và BuildKit để tạo artifact ở một giai đoạn build rồi chỉ đưa các tệp cần thiết sang image runtime. Cách này giúp loại compiler, package manager và công cụ kiểm thử khỏi image triển khai. Tuy nhiên, **nội dung tệp** không phải thuộc tính duy nhất cần quan tâm: file trong Linux còn có **UID, GID, permission bits và vị trí trong cây thư mục**.

Một lỗi thường gặp là stage builder tạo `app.jar`, binary Go hoặc thư mục static dưới quyền của user riêng, nhưng stage cuối chạy bằng `USER` khác và gặp `Permission denied`. Một nhóm khác chạy image thành công nhưng nhận ra file cấu hình hoặc artifact bị để dưới quyền root; họ cố chữa bằng `chmod 777`, làm mất tính bảo mật. Để build có thể tái lập và vận hành an toàn, cần quyết định **ai sở hữu artifact khi đi vào stage cuối**, **ai chỉ được đọc/thực thi** và **đường dẫn nào được phép ghi**.

Kiến thức này gắn trực tiếp với kiến trúc Docker Engine, image layers, Dockerfile, BuildKit/Buildx, Compose, giới hạn tài nguyên và bảo mật chuỗi cung ứng. Nội dung tập trung vào **Linux containers**; một số cờ như `COPY --chown` và `COPY --chmod` không được hỗ trợ theo cùng cách khi build Windows containers.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt tên người dùng, **UID/GID số**, ownership, file mode và `USER` runtime của image.
2. Giải thích `COPY --from=builder` lấy **nội dung từ stage nguồn** nhưng mặc định tạo tệp ở stage đích với **UID/GID `0:0`** khi không có `--chown`.
3. Dùng `COPY --chown=<uid>:<gid>`, `COPY --chmod=<mode>` để đặt ownership/mode ngay lúc sao chép, thay vì thêm `RUN chown -R` không cần thiết.
4. Hiểu việc tra cứu tên trong `/etc/passwd` và `/etc/group` của **root filesystem stage đích**, và chọn UID/GID số cho `scratch`, distroless hoặc image tối giản.
5. Nhận diện trường hợp root-owned binary vẫn **chạy được** bằng non-root user nhưng root-owned data directory **không ghi được**.
6. Phân biệt ownership trong image với quyền ở bind mount, named volume, rootless Docker và user namespaces.
7. Kiểm chứng bằng `stat`, `id`, `docker image inspect`, kiểm thử runtime, rồi giải quyết lỗi quyền mà không cần chạy production container bằng root.

> **Điểm cốt lõi:** `COPY --from` chọn *tệp từ đâu*; `--chown` đặt *ai sở hữu bản sao trong image đích*; `--chmod` đặt *quyền truy cập của bản sao*; còn `USER` chọn *UID/GID dùng cho các lệnh và tiến trình*. Bốn điều này có liên quan nhưng **không thay thế nhau**.

## 1. Hệ thống quyền trong Linux container

Một tệp trong Linux filesystem có những thuộc tính quan trọng:

- **UID (user ID):** số định danh chủ sở hữu, ví dụ `0` hoặc `10001`.
- **GID (group ID):** số định danh nhóm sở hữu.
- **Mode bits:** các quyền đọc `r`, ghi `w`, thực thi/truy cập `x` dành cho owner, group và others; có thể kèm setuid/setgid/sticky.
- **Đường dẫn và thư mục cha:** để mở `/opt/app/bin/run`, tiến trình thường cần quyền **search/execute (`x`) trên từng thư mục cha**, và quyền phù hợp trên file đích.
- **Process credentials:** effective UID/GID, supplementary groups, Linux capabilities, user namespace và các chính sách bảo mật có thể ảnh hưởng quyền cuối cùng.

Ví dụ kết quả:

```text
$ stat -c '%u:%g %a %n' /opt/app/run
0:0 755 /opt/app/run
```

Nghĩa là file thuộc UID `0`/GID `0`, mode `0755`: owner được đọc/ghi/thực thi, group và others được đọc/thực thi. File **không cần** thuộc UID `10001` để người dùng `10001` chạy nó; mode và quyền truy cập đường dẫn vẫn có thể cho phép.

### 1.1. Quyền sở hữu khác quyền truy cập

| Tệp / thư mục | UID:GID | Mode | Người dùng `10001:10001` (không thuộc nhóm khác) |
| --- | --- | --- | --- |
| `/usr/local/bin/app` | `0:0` | `0755` | Có thể đọc và thực thi, thường không ghi |
| `/usr/local/bin/app` | `0:0` | `0700` | Thường không đọc/thực thi được |
| `/app/config.yaml` | `0:0` | `0644` | Có thể đọc, không ghi |
| `/app/config.yaml` | `0:0` | `0600` | Thường không đọc được |
| `/var/lib/app` | `0:0` | `0755` | Có thể đi vào và đọc danh sách theo quyền, nhưng không tạo file |
| `/var/lib/app` | `10001:10001` | `0750` | Owner có thể tạo file, đọc, đi vào |

Bảng giả định không có ACL, capabilities hay security policy đặc biệt. Khi `chmod` một file, ta thay **mode**, không đổi UID/GID. Khi `chown`, ta thay **ownership**, không tự bảo đảm tệp có mode phù hợp.

### 1.2. Tên account không phải định danh duy nhất

Trong Linux, kernel áp dụng quyền qua **số UID/GID**; tên như `app`, `node`, `nobody` chỉ được ánh xạ từ `/etc/passwd` và `/etc/group` của môi trường. Hai stage khác base image có thể định nghĩa cùng tên `app` nhưng UID khác, hoặc cùng UID nhưng tên khác.

```text
Stage build:    app  -> UID 1000, GID 1000
Stage runtime:  app  -> UID 10001, GID 10001
```

Không nên dự đoán ownership sau copy chỉ dựa vào tên account ở builder. Khi dùng `COPY --chown=app:app`, việc tra tên diễn ra trong **stage đích**, không phải một phép “mang tên người dùng từ stage nguồn sang”.

## 2. `COPY --from` sao chép tệp, không sao chép user của builder

Mỗi `FROM ... AS <stage>` bắt đầu một stage với image nền, filesystem và metadata riêng. Dockerfile có thể chọn tệp từ stage trước:

```dockerfile
FROM alpine:3.22 AS build
RUN mkdir -p /out \
    && printf '#!/bin/sh\necho hello\n' > /out/start.sh \
    && chmod 0755 /out/start.sh \
    && chown 2345:2345 /out/start.sh

FROM alpine:3.22 AS runtime
COPY --from=build /out/start.sh /usr/local/bin/start.sh
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/start.sh"]
```

Stage `build` đã đổi owner của `/out/start.sh` thành `2345:2345`. Dù vậy, theo semantics của `COPY --chown` trong Dockerfile dành cho Linux, **nếu không truyền `--chown`, tệp sao chép được tạo với UID/GID `0:0`** ở đích. Metadata `USER 10001:10001` của stage cuối không tự đổi owner tệp đã `COPY`.

Với mode `0755`, tiến trình non-root `10001:10001` vẫn có thể thực thi script. Ngược lại, nếu đó là tệp dữ liệu `0600` hoặc thư mục chỉ root được ghi, tiến trình có thể không sử dụng được. Đây là lý do phải xác định **quyền nào ứng dụng thật sự cần**, thay vì chown toàn bộ image một cách máy móc.

```mermaid
flowchart LR
    B["Stage build<br/>/out/start.sh<br/>2345:2345, 0755"] --> C["COPY --from=build<br/>không --chown"]
    C --> R["Stage runtime<br/>/usr/local/bin/start.sh<br/>0:0, 0755"]
    B --> C2["COPY --from=build<br/>--chown=10001:10001"]
    C2 --> R2["Stage runtime<br/>/usr/local/bin/start.sh<br/>10001:10001, 0755"]
    U["USER 10001:10001"] -. "Chọn process credentials;<br/>không chown file" .-> R
    U -. "Chọn process credentials" .-> R2
```

### 2.1. `COPY --from` lấy đường dẫn từ đâu?

```dockerfile
FROM alpine:3.22 AS build
WORKDIR /src
RUN echo demo > /src/result.txt

FROM alpine:3.22 AS runtime
WORKDIR /opt/app
COPY --from=build /src/result.txt ./result.txt
```

Khi dùng `--from`, **đường dẫn nguồn** được giải quyết từ root filesystem của stage nguồn, không phải relative với `WORKDIR /src` trong builder. **Đường dẫn đích** có thể tương đối với `WORKDIR` của stage đích; ở đây nó trở thành `/opt/app/result.txt`.

Nên dùng tên stage (`AS build`) thay vì chỉ số stage (`--from=0`) để hạn chế lỗi khi thêm hoặc sắp xếp lại các stage. `COPY --from` cũng có thể lấy từ một image hoặc named build context, nên luôn kiểm tra nguồn được chỉ định.

### 2.2. `USER` có tác dụng trong phạm vi nào?

| Chỉ thị | Ảnh hưởng |
| --- | --- |
| `USER builder` trước `RUN` trong stage build | Các bước `RUN` sau đó chạy bằng identity ấy nếu không override |
| `RUN chown ... /out` trong stage build | Đổi owner **trong filesystem stage build** |
| `FROM ... AS runtime` | Tạo stage mới có base image/user/config riêng |
| `COPY --from=build /out/file /app/file` | Copy file tới stage đích, mặc định root-owned nếu không `--chown` |
| `COPY --chown=10001:10001 --from=build ...` | Đặt owner của **bản sao** trong stage đích |
| `USER 10001:10001` ở stage runtime | Đặt identity mặc định cho các bước `RUN` sau đó và tiến trình container runtime |
| `docker run --user 20002:20002 ...` | Override identity chạy trong container, **không đổi owner file image** |

Tương tự, `WORKDIR` có thể tạo thư mục và thay nơi lệnh chạy/copy tương đối, nhưng không có nghĩa mọi file bên dưới tự được chown cho `USER`. Khi thư mục đích cần ghi, tạo nó với owner/mode chủ đích.

## 3. `COPY --chown`: đặt UID và GID ở thời điểm copy

### 3.1. Cú pháp chuẩn

```dockerfile
# Đặt UID:GID bằng số — không cần tra tên.
COPY --from=build --chown=10001:10001 /out/app /usr/local/bin/app

# Nếu stage runtime có account/group tên app:
COPY --from=build --chown=app:app /out/app /usr/local/bin/app

# Chỉ định một UID dạng số:
COPY --from=build --chown=10001 /out/app /usr/local/bin/app
```

`--chown` áp dụng cho file/thư mục được sao chép, kể cả nội dung khi copy directory. Không dùng `USER` thay thế `--chown`. Với UID số đơn lẻ (`--chown=10001` hoặc `--chown=10001:`), GID cũng được đặt thành **cùng số** `10001`, không tự tra primary GID từ `/etc/passwd`.

Một số dạng hợp lệ:

| Flag | Cách xác định UID/GID |
| --- | --- |
| `--chown=10001:10001` | Cả hai là số, không cần account name |
| `--chown=10001` | UID/GID đều là số `10001` |
| `--chown=app:app` | Tra tên user và group ở stage đích |
| `--chown=app` | Tra UID và primary GID của user trong stage đích |
| `--chown=10001:staff` | UID số và group name từ stage đích |

Lệnh sẽ **fail build** nếu dùng tên không thể tra được trong filesystem của stage đích. Dùng UID/GID số giúp phù hợp image `scratch`/distroless, nhưng vẫn phải quyết định số ID tương ứng với runtime user và storage bên ngoài.

### 3.2. Tên được giải quyết trong `/etc/passwd` và `/etc/group` của **đích**

Ví dụ:

```dockerfile
FROM alpine:3.22 AS builder
RUN mkdir -p /out && echo data > /out/output.txt

FROM alpine:3.22 AS runtime
RUN addgroup -g 10001 appgroup \
    && adduser -D -H -u 10001 -G appgroup app
COPY --from=builder --chown=app:appgroup /out/output.txt /app/output.txt
USER app
```

Ở image runtime Alpine, tên `app`/`appgroup` được tạo trước bước `COPY`, nên BuildKit có thể tra UID/GID qua `/etc/passwd` và `/etc/group` của **stage runtime**. Cần bảo đảm cú pháp tạo user phù hợp base image: `adduser` của Alpine/BusyBox, `useradd` của Debian và image distroless có thể khác nhau.

Nếu dùng `FROM scratch` hoặc base image không có entry tương ứng, `COPY --chown=app:appgroup` **không được kỳ vọng hoạt động**. Không có account name cũng không nhất thiết ngăn chạy bằng **UID/GID số**; Linux vẫn chấp nhận process credentials dạng số trong các cấu hình phù hợp.

### 3.3. Trường hợp `COPY --link` cần chú ý

BuildKit hỗ trợ `COPY --link` để tách layer copy cho mục đích tái sử dụng cache/rebase trong những trường hợp phù hợp. Khi kết hợp `--link` với `--chown`, Dockerfile frontend xử lý copy trong filesystem đích rỗng; do vậy **không thể dựa vào `/etc/passwd` để giải tên** tại bước đó. Dùng **UID/GID số**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22 AS build
RUN mkdir -p /out && echo demo > /out/data.txt

FROM alpine:3.22 AS runtime
COPY --link --from=build --chown=10001:10001 /out/data.txt /app/data.txt
```

`COPY --link` còn có hạn chế riêng về đường dẫn đích và symlink; hãy dùng khi cần lợi ích cache và đã xác minh hành vi thực tế, không xem nó là một cờ tăng tốc luôn đúng. Việc đặt owner bằng số vẫn cần được kiểm tra bằng `stat` sau build.

## 4. `COPY --chmod`: quyền truy cập không được giải quyết bằng `--chown`

`--chown` đổi UID/GID, còn `--chmod` đặt **permission mode**. Chúng có thể dùng cùng `COPY --from`:

```dockerfile
# syntax=docker/dockerfile:1
COPY --from=build --chown=10001:10001 --chmod=0755 \
    /out/launcher /usr/local/bin/launcher

COPY --from=build --chown=10001:10001 --chmod=0640 \
    /out/config.yaml /etc/myapp/config.yaml
```

Ví dụ đầu dành cho executable mà runtime user cần thực thi. Ví dụ sau dành cho file cấu hình chỉ owner có quyền ghi, group được đọc. Không dùng mode `0777` để “chữa” lỗi quyền: nó cho mọi user trong container khả năng ghi và có thể mở rộng bề mặt tấn công.

### 4.1. Octal mode thường gặp

| Mode | Tác dụng phổ biến | Trường hợp phù hợp |
| --- | --- | --- |
| `0644` | Owner đọc/ghi; group/others đọc | Artifact/static config không nhạy cảm |
| `0600` | Chỉ owner đọc/ghi | File nhạy cảm, nhưng secret **không nên đóng gói vào image** |
| `0755` | Owner đọc/ghi/thực thi; others đọc/thực thi | Binary/script được runtime user gọi |
| `0750` | Owner đầy đủ; group đọc/thực thi; others không | Binary/thư mục chỉ dành cho nhóm ứng dụng |
| `0700` | Chỉ owner có quyền vào/chạy | Thư mục dữ liệu riêng của runtime user |

Chế độ `x` trên **thư mục** cho phép đi qua/search đường dẫn, khác với chạy file executable. Để mở `/opt/app/config/settings.yaml`, runtime user có thể cần `x` trên `/`, `/opt`, `/opt/app`, `/opt/app/config` và quyền đọc trên file. Vì thế chỉ xem mode của file đích đôi khi chưa đủ giải thích `Permission denied`.

### 4.2. `--chmod` có thể thay thế một số lệnh `RUN chmod`

Thay vì:

```dockerfile
COPY --from=build /out/start.sh /usr/local/bin/start.sh
RUN chmod 0755 /usr/local/bin/start.sh && chown 10001:10001 /usr/local/bin/start.sh
```

có thể viết:

```dockerfile
COPY --from=build --chown=10001:10001 --chmod=0755 \
    /out/start.sh /usr/local/bin/start.sh
```

Đặt metadata ngay lúc copy giúp Dockerfile dễ đọc, thường tránh một bước/layer sửa ownership sau đó và giúp cache rõ ràng hơn. Tuy nhiên, **không phải mọi nhu cầu permission đều giải quyết bằng `COPY`**: thư mục cần tạo riêng, dữ liệu trên mounted volume, ACL hoặc quyền do runtime platform áp đặt có thể cần cơ chế khác.

Tùy Dockerfile frontend version, `--chmod` hỗ trợ dạng octal và dạng symbolic (`+x`, `u=rwX,go=rX`); cú pháp symbolic yêu cầu frontend phù hợp. Để tài liệu/CI tương thích rộng, các ví dụ bài này chủ yếu dùng octal, đồng thời khuyến nghị pin/kiểm tra Dockerfile frontend theo chính sách.

## 5. Bài thực hành: một file, hai cách sao chép giữa các stage

**Môi trường:** Docker Engine chạy Linux containers, Buildx/BuildKit hoặc Docker builder hỗ trợ Dockerfile hiện hành, có thể pull `alpine:3.22`. Các lệnh dành cho terminal Linux/Bash và daemon thử nghiệm. Bài tạo hai image local, không sửa volume hoặc ứng dụng production. Không chạy Docker CLI vào remote context ngoài dự định.

### 5.1. Chuẩn bị một Dockerfile có ba stage

Tạo thư mục `ms07-lab/`, trong đó tạo một file `Dockerfile` với nội dung:

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: tạo hai artifact, chủ sở hữu builder = 2345:2345.
FROM alpine:3.22 AS build
RUN mkdir -p /out \
    && printf '#!/bin/sh\nprintf "uid=%%s gid=%%s\\n" "$(id -u)" "$(id -g)"\ncat /opt/demo/settings.txt\n' > /out/start.sh \
    && printf 'stage=build\n' > /out/settings.txt \
    && chmod 0755 /out/start.sh \
    && chmod 0600 /out/settings.txt \
    && chown 2345:2345 /out/start.sh /out/settings.txt
RUN stat -c '%u:%g %a %n' /out/start.sh /out/settings.txt

# Stage 2: copy mặc định, KHÔNG đặt --chown.
FROM alpine:3.22 AS defaultowner
COPY --from=build /out/ /opt/demo/
RUN stat -c '%u:%g %a %n' \
    /opt/demo/start.sh /opt/demo/settings.txt
USER 10001:10001
ENTRYPOINT ["/opt/demo/start.sh"]

# Stage 3: chỉ sao chép những artifact cần và đặt owner/mode.
FROM alpine:3.22 AS fixedowner
COPY --from=build --chown=10001:10001 --chmod=0755 \
    /out/start.sh /opt/demo/start.sh
COPY --from=build --chown=10001:10001 --chmod=0600 \
    /out/settings.txt /opt/demo/settings.txt
RUN stat -c '%u:%g %a %n' \
    /opt/demo/start.sh /opt/demo/settings.txt
USER 10001:10001
ENTRYPOINT ["/opt/demo/start.sh"]
```

Các lệnh `stat`, `id` và `cat` có sẵn trong image Alpine được dùng ở đây. Dấu xuống dòng trong `printf` tạo script shell và file cấu hình minh họa, không chứa secret. Ba stage dùng tên rõ ràng để có thể build từng `--target`.

**Lưu ý về cuối Dockerfile:** stage cuối mặc định là `fixedowner`. Để so sánh chính xác, bài sẽ dùng `--target defaultowner` và `--target fixedowner`, chứ không phụ thuộc vị trí stage cuối.

### 5.2. Build hai image để so sánh

Từ thư mục cha của `ms07-lab`:

```bash
docker context show
docker buildx version

docker buildx build --load --target defaultowner \
  -t local/ms07-default:1.0 ./ms07-lab

docker buildx build --load --target fixedowner \
  -t local/ms07-fixed:1.0 ./ms07-lab
```

`--load` dành cho build một nền tảng ở bài thực hành, nhằm đảm bảo image xuất hiện trong image store của Docker Engine để `docker run` dùng ngay. Nếu builder đang chọn là backend ở xa hoặc không hỗ trợ load image theo cách này, hãy chọn builder Docker thích hợp hoặc kiểm tra exporter; không được suy ra build thành công đồng nghĩa đã có image local.

Khi các bước `RUN stat` in ra output, kỳ vọng:

| Stage | Tệp | Owner sau `COPY` | Mode |
| --- | --- | --- | --- |
| `build` | `/out/start.sh` | `2345:2345` | `755` |
| `build` | `/out/settings.txt` | `2345:2345` | `600` |
| `defaultowner` | `/opt/demo/start.sh` | `0:0` | `755` |
| `defaultowner` | `/opt/demo/settings.txt` | `0:0` | `600` |
| `fixedowner` | `/opt/demo/start.sh` | `10001:10001` | `755` |
| `fixedowner` | `/opt/demo/settings.txt` | `10001:10001` | `600` |

Nhận xét: mode của file nguồn vẫn có thể được giữ khi copy nếu không đặt `--chmod`; **owner mặc định** thì là root. Stage `fixedowner` đặt cả hai thuộc tính chủ động nên kết quả dễ kiểm chứng.

### 5.3. Kiểm tra image metadata và runtime

```bash
docker image inspect local/ms07-default:1.0 \
  --format 'User={{.Config.User}}'
docker image inspect local/ms07-fixed:1.0 \
  --format 'User={{.Config.User}}'

docker run --rm local/ms07-default:1.0
docker run --rm local/ms07-fixed:1.0
```

**Kết quả dự kiến:**

- Cả hai image đều có `Config.User` là `10001:10001`.
- `local/ms07-default:1.0`: script có thể thực thi nhờ mode `0755`, in `uid=10001 gid=10001`, nhưng `cat /opt/demo/settings.txt` bị **Permission denied** vì file `0600` thuộc UID 0; lệnh cuối trả exit status khác 0.
- `local/ms07-fixed:1.0`: cũng chạy bằng `10001:10001`, nhưng đọc được file cấu hình `stage=build` nhờ file thuộc chính UID đó.

Đây là ví dụ cho thấy **`USER` không bảo đảm đọc được mọi file** và **root-owned executable không luôn là lỗi**. Kết quả thực tế có thể khác nếu host dùng cấu hình runtime đặc biệt; hãy kiểm tra bằng các lệnh dưới đây.

### 5.4. Kiểm chứng quyền mà không sửa image

Tùy chính sách trên daemon thử nghiệm, có thể override user bằng UID 0 **chỉ để quan sát**:

```bash
docker run --rm --user 0:0 --entrypoint stat \
  local/ms07-default:1.0 \
  -c '%u:%g %a %n' /opt/demo/start.sh /opt/demo/settings.txt

docker run --rm --user 0:0 --entrypoint stat \
  local/ms07-fixed:1.0 \
  -c '%u:%g %a %n' /opt/demo/start.sh /opt/demo/settings.txt

# Đọc lại identity thật từ image có shell/id, không thay file.
docker run --rm --entrypoint id local/ms07-fixed:1.0
```

`--user 0:0` thay identity của **tiến trình kiểm tra**, không làm thay đổi owner của file trong image, và không dùng để bypass quyền trên production. Việc dùng user 0 trong image minimal cũng cần cân nhắc security policy.

### 5.5. Dọn tài nguyên chỉ thuộc bài lab

```bash
docker image rm local/ms07-default:1.0 local/ms07-fixed:1.0
```

Lệnh dọn chỉ dùng khi các image được tạo trong lab này, không còn container nào dùng chúng và không cần giữ bằng chứng. Không dùng `docker system prune -a` để dọn toàn daemon. Nếu cần lặp lại thí nghiệm, giữ `Dockerfile` trong thư mục học của người dùng và build lại thay vì sửa file trong container đang chạy.

## 6. Phân biệt artifact chỉ đọc với dữ liệu cần ghi

Mục tiêu của stage runtime không phải mọi file đều có owner `app`. **Nguyên tắc ít đặc quyền** có thể đạt được khi mã thực thi được sở hữu bởi root và chỉ cho runtime user **đọc/thực thi**, còn các thư mục cần ghi được cấp quyền riêng.

```mermaid
flowchart TB
    R["Runtime process UID=10001"] --> B["/usr/local/bin/app<br/>0:0, 0755<br/>Đọc/thực thi"]
    R --> C["/etc/app/config.yaml<br/>0:0, 0644<br/>Đọc"]
    R --> D["/var/lib/app<br/>10001:10001, 0700<br/>Ghi dữ liệu"]
    R --> E["/tmp<br/>tmpfs theo policy<br/>File tạm"]
    V["Volume/storage backend"] --> D
```

### 6.1. Khi giữ binary root-owned là lựa chọn đúng

Nếu binary không tự ghi lại chính nó, root ownership kết hợp mode `0755` có thể là cấu hình tốt: runtime user không được phép sửa nội dung executable. Trong môi trường tấn công, điều này hạn chế khả năng ghi đè binary trong image root filesystem khi thiếu đặc quyền.

Tương tự, config không nhạy cảm chỉ cần đọc có thể thuộc `0:0` mode `0644`. Với config chứa bí mật, **không nên bake secret vào image** chỉ để đặt mode `0600`; nên dùng cơ chế cấp secret runtime và quyền truy cập thích hợp.

### 6.2. Khi runtime user phải sở hữu thư mục

Ứng dụng cần ghi upload, cache hoặc state. Có thể tạo thư mục trước khi chuyển sang non-root:

```dockerfile
FROM alpine:3.22 AS runtime
RUN mkdir -p /var/lib/myapp \
    && chown 10001:10001 /var/lib/myapp \
    && chmod 0700 /var/lib/myapp
USER 10001:10001
```

Đây là quyền trên **thư mục có trong image**. Nếu sau đó mount named volume hoặc bind mount vào `/var/lib/myapp`, nội dung và quyền của storage được mount có thể che metadata vừa đặt. Không coi `RUN chown` trong Dockerfile là cách bảo đảm quyền trên mọi volume đang tồn tại ở production.

### 6.3. Quyền thư mục cha có thể chặn file đúng owner

Giả sử `/opt/app/config.yml` có `10001:10001, 0600`, nhưng `/opt/app` là thư mục `root:root, 0700`. Runtime UID 10001 vẫn không mở được config vì không có quyền đi qua `/opt/app`.

Khi điều tra, kiểm tra từng thành phần đường dẫn:

```bash
stat -c '%u:%g %a %n' /opt /opt/app /opt/app/config.yml
id
```

Lệnh trên dành cho môi trường có `stat`/`id` sẵn và người chạy có quyền quan sát phù hợp. Khi image `scratch`/distroless không có shell, đọc metadata bằng một stage kiểm thử có công cụ hoặc một image debug riêng được cho phép, không cố cài package trực tiếp vào image runtime.

### 6.4. Sao chép cả thư mục: `--chmod=0755` có thể quá rộng

Nếu dùng:

```dockerfile
COPY --from=build --chown=10001:10001 --chmod=0755 /out/ /app/
```

thì cờ mode có thể được áp dụng cho nhiều entry được copy, kể cả những file dữ liệu vốn không cần thực thi. Tương tự, `--chmod=0644` cho cả cây thư mục có thể làm thư mục thiếu bit `x`, khiến runtime user không duyệt vào được. Hãy **phân loại file/directory** và copy riêng nhóm executable, config và static assets; hoặc dùng cơ chế frontend phù hợp với symbolic mode được kiểm thử kỹ.

Việc `chown -R` mọi file sang runtime user có thể khiến ứng dụng **sửa được chính binary/logic của mình**, trong khi thực tế chỉ cần quyền trên `/var/lib/app`. Giảm khả năng tự ghi đè mã là một lớp phòng vệ hữu ích.

## 7. Stage `scratch`, distroless và account name

### 7.1. `scratch` thường không có `/etc/passwd`

Stage `FROM scratch` bắt đầu từ filesystem trống, không có shell, `chown`, `stat`, user database hay thư viện dùng chung mặc định. Vì vậy, nếu sao chép binary đã biên dịch tĩnh, nên dùng numeric ownership:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/server ./cmd/server

FROM scratch AS runtime
COPY --from=build --chown=10001:10001 --chmod=0755 \
    /out/server /server
USER 10001:10001
ENTRYPOINT ["/server"]
```

Ví dụ yêu cầu **dự án Go có thật** (`go.mod`, `go.sum`, `./cmd/server`), compiler hỗ trợ target và binary không cần file runtime ngoài những thứ được copy. Khi chương trình gọi HTTPS hoặc thao tác thời gian múi giờ, bạn có thể phải cấp CA certificates/timezone data hoặc dùng runtime base phù hợp. `CGO_ENABLED=0` không bảo đảm mọi dự án đều build/run đúng nếu sử dụng native dependencies.

**Điều cần nhớ:** `COPY --chown=10001:10001` không yêu cầu account `10001` có tên trong `/etc/passwd`. Nhưng `COPY --chown=app:app` sẽ lỗi nếu stage đích không có user/group tương ứng.

### 7.2. Distroless có thể có user nhưng không có shell

Một số distroless images có identity `nonroot` hoặc UID cố định, nhưng tên và con số phụ thuộc biến thể/base image. Không suy đoán `nonroot` luôn là `10001`; hãy đọc tài liệu của image và metadata rồi kiểm tra. Nếu cần định danh chắc chắn khi copy, đặt numeric UID/GID khớp runtime user thực tế.

Đừng thêm `RUN chown -R` **sau `FROM scratch`**: không có shell hoặc tiện ích `chown` để chạy. Phải tạo/copy đúng ownership từ trước hoặc qua `COPY --chown`. Muốn debug, xây một `--target debug` riêng có công cụ Linux phù hợp, thay vì đưa shell và package manager vào image final chỉ để kiểm tra.

### 7.3. Multi-platform build và quyền

Khi dùng Buildx phát hành `linux/amd64` và `linux/arm64`, hãy kiểm tra binary **đúng kiến trúc** và ownership/mode trong từng artifact. Numeric UID/GID vẫn là metadata Linux filesystem; chúng không tự đổi theo CPU architecture. Lỗi `exec format error` thường liên quan binary sai architecture/OS hoặc thiếu runtime tương ứng, khác với `Permission denied` do mode/path/user.

Ví dụ Dockerfile cross-compilation dùng `BUILDPLATFORM`, `TARGETOS`, `TARGETARCH` chỉ là một phương án. Các dự án Java, Node.js, Python có native extensions hoặc Go CGO cần quy trình riêng để tạo runtime artifact phù hợp target. Ownership đúng **không cứu** được một binary sai kiến trúc.

## 8. Khi runtime mount volume hoặc bind mount

Các bước `COPY --chown` và `RUN chown` thao tác lên **filesystem thuộc image**. Khi Docker Engine tạo container và gắn volume hoặc bind mount vào một đường dẫn, nội dung từ nguồn mount có thể **che** cả file lẫn ownership đã cấu hình ở image tại đường dẫn đó.

Ví dụ một image định nghĩa:

```dockerfile
RUN mkdir -p /var/lib/myapp \
    && chown 10001:10001 /var/lib/myapp \
    && chmod 0700 /var/lib/myapp
USER 10001:10001
```

Khi triển khai bằng Compose:

```yaml
services:
  api:
    image: example/myapp:1.0
    user: "10001:10001"
    volumes:
      - appdata:/var/lib/myapp
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,size=64m

volumes:
  appdata: {}
```

`example/myapp:1.0` là image **giả định** để minh họa quyền, chưa phải ứng dụng có thể chạy ngay. `user` ở Compose chỉ định process credentials khi chạy, không tự `chown` `appdata`. `read_only: true` đặt root filesystem ở chế độ read-only, nhưng mounted volume vẫn có thể ghi được theo policy của riêng nó. `tmpfs` cung cấp scratch storage có giới hạn theo cấu hình.

### 8.1. Named volume rỗng và đã có dữ liệu có hành vi khác nhau

Khi gắn **named volume rỗng** lên đường dẫn có sẵn nội dung trong image, Docker thường copy dữ liệu khởi tạo từ image vào volume theo quy tắc volume population (trừ khi chọn `volume-nocopy`). Metadata/ownership được khởi tạo có thể ảnh hưởng quyền ban đầu trên volume.

Nhưng với **volume đã có dữ liệu**, Docker không tự ghi đè/chown toàn bộ nội dung chỉ vì image mới chứa `COPY --chown` hoặc `RUN chown`. Nếu UID/GID trong runtime stage thay đổi từ `1000` sang `10001`, ứng dụng mới có thể không ghi được dữ liệu cũ.

Vì vậy:

- Đừng dùng `COPY --chown` để “sửa” ownership của một volume đã tồn tại ngoài image.
- Thiết kế thủ tục migration quyền nếu thay UID/GID runtime, sau khi backup và kiểm tra tác động tới các service cùng dùng volume.
- Tách thay đổi file code/image khỏi thay đổi dữ liệu ứng dụng; image rollback không tự rollback UID/GID trên storage.
- Đừng đặt niềm tin vào tên volume: trên nhiều host, volume local cùng tên có thể là storage khác nhau.

### 8.2. Bind mount: số UID/GID phải được hiểu qua host

Một bind mount trỏ tới file/thư mục cụ thể trên host. Process trong container ghi theo credentials và quyền thực tế được ánh xạ bởi kernel. Nếu host path thuộc UID/GID không phù hợp với process UID `10001`, `COPY --chown=10001:10001` trong image **không thay đổi** ownership của host path.

Khi gặp lỗi, cần kiểm tra:

```bash
# Kiểm tra từ phía container, nếu có shell/tiện ích phù hợp.
id
stat -c '%u:%g %a %n' /var/lib/myapp

# Từ host Linux (chỉ với đường dẫn bạn được phép quản trị).
stat -c '%u:%g %a %n' /path/to/mounted/directory
```

Nếu Docker chạy ở **rootless mode** hoặc dùng `userns-remap`, UID/GID nhìn thấy bên trong container có thể được ánh xạ sang những số khác trên host. Đừng mặc định UID `10001` trong container luôn là UID `10001` trên host. Docker Desktop còn dùng VM/file-sharing abstraction, nên phải kiểm tra môi trường thật thay vì dựa vào một ví dụ Linux thuần.

Không chữa lỗi bằng cách chạy `chown -R` trên toàn thư mục bind mount của production nếu chưa xác định ai đang dùng nó; lệnh có thể sửa quyền của dữ liệu nghiệp vụ ngoài phạm vi container.

### 8.3. Quyền `:ro` / `readonly` không tương đương ownership

Mount read-only ngăn ghi qua mount dù UID/GID trùng nhau. Ngược lại, mount read-write **chỉ cho phép thao tác ghi xét ở cấp mount**; tiến trình vẫn có thể không ghi được do mode/ACL/SELinux/AppArmor.

Phân biệt hai lỗi:

| Thông báo điển hình | Khả năng chính |
| --- | --- |
| `Read-only file system` | Root filesystem hoặc mount bị đặt read-only |
| `Permission denied` | UID/GID, mode, ACL, user namespace hoặc policy bảo mật không cho phép |

Không chuyển `:ro` thành `:rw` chỉ để che giấu lỗi không liên quan; xem lại yêu cầu nghiệp vụ của đường dẫn đó.

## 9. Xây dựng image runtime an toàn mà không `chown -R` mọi thứ

Một Dockerfile tốt phân biệt **artifact bất biến** với **state cần ghi**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22 AS build
RUN mkdir -p /out \
    && printf '#!/bin/sh\necho ready\n' > /out/app \
    && chmod 0755 /out/app

FROM alpine:3.22 AS runtime
# Binary được giữ root-owned, nhưng ai cũng có thể thực thi.
COPY --from=build --chown=0:0 --chmod=0755 /out/app /usr/local/bin/app

# Chỉ thư mục thực sự cần ghi mới thuộc runtime user.
RUN mkdir -p /var/lib/app \
    && chown 10001:10001 /var/lib/app \
    && chmod 0700 /var/lib/app

USER 10001:10001
ENTRYPOINT ["/usr/local/bin/app"]
```

File `/usr/local/bin/app` không cần ownership `10001` vì ứng dụng chỉ **thực thi** nó; trong khi `/var/lib/app` cần ownership phù hợp nếu tiến trình sẽ ghi. Nếu sau này gắn volume vào `/var/lib/app`, quyền trên volume phải được xử lý theo mục 8.

### 9.1. Vì sao hạn chế `RUN chown -R /app` ở cuối?

Giả sử một image đã copy hàng nghìn file và dependency. Lệnh:

```dockerfile
RUN chown -R 10001:10001 /app
```

có thể làm tăng thời gian build, tạo thay đổi metadata lớn trong một layer sau và làm runtime user sở hữu cả file không cần sửa. Với OverlayFS/cơ chế layer, việc thay đổi metadata có thể gây copy-up hoặc sinh thêm dữ liệu trong layer tùy driver. Cách tốt hơn là:

1. Sắp xếp artifact theo nhóm runtime chỉ đọc và writable.
2. Dùng `COPY --chown=...` cho các tệp **cần** owner cụ thể.
3. Giữ binary/config bất biến root-owned nếu quyền đọc/thực thi đã đủ.
4. Chỉ `chown`/`chmod` những thư mục dữ liệu cần ghi.
5. Đặt `USER` non-root và test quyền ở runtime sau khi build.

Không khẳng định `COPY --chown` luôn làm image nhỏ hơn trong mọi trường hợp; cần đo theo image layers và storage driver. Nhưng nó làm **ý định ownership hiển thị ngay nơi sao chép**, giúp code review và xử lý lỗi dễ hơn.

### 9.2. Mẫu Java: quyền của JAR và dữ liệu

Với ứng dụng Java đã được Maven/Gradle build trong stage builder, stage runtime có thể:

```dockerfile
# Ví dụ phần runtime stage; cần stage build đã tạo /out/service.jar.
FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
COPY --from=build --chown=0:0 --chmod=0644 \
    /out/service.jar /app/service.jar
RUN mkdir -p /var/lib/service \
    && chown 10001:10001 /var/lib/service
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
```

JAR thường chỉ cần **quyền đọc**, không phải executable bit; tiến trình chạy `java` để mở JAR. Dữ liệu upload/cache của ứng dụng nếu ghi ở `/var/lib/service` thì cần quyền riêng. Ví dụ chỉ thể hiện stage runtime, phải có stage `build` thật và lựa chọn JVM tương thích.

### 9.3. Mẫu Node.js: tên user có sẵn trong base image

Một số official Node images có sẵn tài khoản `node` trong stage runtime. Khi đã kiểm tra base image thực tế, có thể dùng:

```dockerfile
# Phần runtime minh họa, yêu cầu stage build có /workspace/dist.
FROM node:24-alpine AS runtime
WORKDIR /app
COPY --from=build --chown=node:node /workspace/dist ./dist
USER node
CMD ["node", "dist/server.js"]
```

Nếu code chỉ cần đọc và thực thi, để root-owned cũng có thể phù hợp; ví dụ `--chown=node:node` không phải lựa chọn mặc định bắt buộc. Đảm bảo stage final có những dependency thật sự cần chạy, không copy tất cả công cụ build. Không dựa vào user `node` nếu đổi base image sang distroless/scratch hoặc một image không có account này.

### 9.4. BuildKit secret mounts và quyền secret

Nếu builder cần token để lấy dependency, đừng `COPY credentials.json` vào image rồi `rm` ở stage sau. Dù file không xuất hiện trong runtime stage, việc quản lý secrets trong build cần quy trình riêng: tránh lưu vào image layers, cache/log và đừng chia sẻ builder với code không tin cậy.

BuildKit secret mount có tùy chọn `uid`, `gid`, `mode` khi cấp secret cho một bước `RUN`, khác hoàn toàn `COPY --chown`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22 AS build
RUN --mount=type=secret,id=repo_token,uid=10001,gid=10001,mode=0400 \
    sh -c 'test -r /run/secrets/repo_token && echo secret-present'
```

Ví dụ chỉ kiểm tra file tồn tại để giải thích mount, **không** in nội dung secret và không tạo artifact. Phải cấp secret trong câu lệnh build phù hợp; nếu không, `test -r` sẽ thất bại. Các tùy chọn của secret mount điều khiển ownership/mode của **file tạm ở bước build**, không phải owner của artifact runtime. Và nếu chính Dockerfile thực thi mã không tin cậy, mã đó vẫn có thể cố tình đọc/xuất secret đã được cấp.

## 10. Checklist rà soát ownership khi phát hành image

| Câu hỏi | Bằng chứng hoặc quyết định |
| --- | --- |
| Source artifact từ stage nào? | `COPY --from=build` trỏ đúng stage, dùng tên ổn định |
| Runtime process chạy UID/GID nào? | `USER` trong Dockerfile, `docker image inspect .Config.User`, Compose `user` |
| Có cần `--chown` không? | Xác định artifact chỉ đọc hay file cần ghi; tránh chown máy móc |
| Nếu có `--chown=name`, tên ở đâu? | `/etc/passwd`/`/etc/group` của **stage đích** |
| Nếu image tối giản không có user DB? | Dùng numeric UID:GID, kiểm tra khả năng runtime |
| Binary có executable bit không? | `COPY --chmod=0755` hoặc mode nguồn, test `ENTRYPOINT` |
| JAR/static/config có cần exec không? | Thường chỉ đọc, dùng mode phù hợp |
| Thư mục cha có quyền `x` không? | `stat` thư mục cha tới file |
| Thư mục ghi có nằm trên volume? | Kiểm tra `.Mounts`, quyền storage thực, không chỉ metadata image |
| Rootless/userns có mapping khác? | Kiểm tra runtime và host IDs |
| Build nhiều kiến trúc? | Đọc platform/digest, thử binary ở runtime phù hợp |
| Có secret bị bake trong image? | Dùng runtime secret hoặc BuildKit secret mount; kiểm tra artifact |
| Có phép kiểm tự động? | Build target và thử chạy bằng UID/GID thật với dữ liệu đại diện |

## 11. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Giả thuyết phù hợp | Cách kiểm chứng và xử lý |
| --- | --- | --- |
| Builder dùng `USER app` nhưng runtime file là root-owned | `COPY --from` không có `--chown` | `stat` trong stage đích; thêm `--chown` nếu cần |
| `COPY --chown=app:app` báo không tìm được user/group | Stage **đích** thiếu entry trong passwd/group | Tạo account trước COPY hoặc dùng numeric ID |
| Dùng `COPY --link --chown=app:app` thất bại | Không có name lookup trong filesystem copy rỗng | Dùng numeric `--chown=10001:10001` |
| `FROM scratch` không chạy được `RUN chown` | Không có shell hoặc công cụ `chown` | Đặt metadata bằng `COPY --chown`, không dùng `RUN` trong scratch |
| File có owner đúng nhưng không thực thi | Mode thiếu `x`, thiếu quyền trên thư mục cha, script interpreter không tồn tại | `stat`, kiểm tra `ENTRYPOINT`, interpreter và platform |
| File executable `755` nhưng vẫn `exec format error` | Binary sai CPU/OS hoặc interpreter không tương thích | `docker image inspect .Os/.Architecture`, build flags và binary thật |
| Script chạy báo `no such file` dù file tồn tại | Shebang trỏ interpreter không có; CRLF trong script hoặc loader thiếu | Kiểm tra shebang và base image, line endings |
| `Permission denied` khi đọc config `0600` | File thuộc UID 0 còn runtime user là UID khác | `stat` file, quyết định `--chown`/mode thích hợp |
| File có `10001:10001, 0600` nhưng vẫn không mở được | Thư mục cha thiếu quyền search (`x`) | `stat` từng thư mục từ root tới file |
| Sau `USER 10001`, `RUN chown` báo Operation not permitted | Bước build đang chạy non-root | Chuyển bước tạo/chown thư mục trước `USER`, hạn chế thay đổi quyền không cần |
| `COPY --chmod=0644` cả directory làm path không truy cập được | Mode directory thiếu bit `x` | Đặt mode cho file/dir riêng, kiểm tra sau build |
| `COPY --chown` đúng nhưng container không ghi được `/data` | `/data` là volume/bind mount che metadata từ image | Xem `.Mounts`, `RW`, quyền source trên storage |
| Trên host thấy UID lạ, container thấy `10001` | Rootless/userns UID mapping | Xác minh user namespace và quyền host, không `chown -R` bừa bãi |
| Lỗi `Read-only file system` | Rootfs hoặc mount read-only | `ReadonlyRootfs` và `.Mounts`, xác nhận vùng ghi dự kiến |
| Build đúng mà production lỗi | Compose `user:`, `group_add`, volume hoặc security policy khác test | So sánh metadata runtime, mount, policy, test như production |
| Binary sửa được bởi user ứng dụng | Quá nhiều file được chown cho runtime user | Giữ code root-owned với mode đọc/chạy; chỉ cấp quyền ghi cho state |

### 11.1. Chuỗi kiểm tra tối thiểu

Khi một container không chạy hoặc báo lỗi quyền:

```bash
# 1. Xác nhận Docker context/daemon.
docker context show
docker ps -a

# 2. Xem process identity cấu hình và trạng thái gần nhất.
docker image inspect <image:tag> --format 'User={{.Config.User}}'
docker inspect <container-id> \
  --format 'User={{.Config.User}} OOM={{.State.OOMKilled}}'

# 3. Kiểm tra các mount thực tế, không dựa vào Dockerfile.
docker inspect <container-id> --format '{{json .Mounts}}'

# 4. Kiểm tra log thực tế.
docker logs --tail 100 <container-id>
```

`docker image inspect` cho biết cấu hình image; `docker inspect` cho biết cấu hình container, có thể khác do `--user`/Compose. `docker logs` có thể cho thấy `Permission denied`, nhưng **không tự chỉ ra** mode và owner của file gây lỗi.

Nếu image có tiện ích `stat`/`id` và container có thể chạy lệnh kiểm tra, dùng một container thử riêng:

```bash
docker run --rm --entrypoint id <image:tag>
docker run --rm --entrypoint stat <image:tag> \
  -c '%u:%g %a %n' /opt/app /opt/app/bin/service
```

Các đường dẫn là placeholder, phải thay bằng file thật. Với image `scratch` hoặc distroless không có tiện ích này, nên kiểm thử ownership trong **stage có công cụ trước khi phát hành** hoặc bằng công cụ inspect artifact được cấp phép. Tránh sửa trực tiếp filesystem runtime container để cài thêm `stat` rồi lấy trạng thái đó làm nguồn sự thật.

### 11.2. Chọn đúng vị trí sửa

```mermaid
flowchart TD
    A["Lỗi quyền khi chạy image multi-stage"] --> B{"Đường dẫn có mount không?"}
    B -- "Có" --> C["Kiểm tra source volume/bind,<br/>mount RW/ro, UID mapping"]
    B -- "Không" --> D{"File hay thư mục?<br/>Need read/execute/write?"}
    D --> E{"Owner/mode của bản sao<br/>trong image final đúng?"}
    E -- "Không" --> F["Sửa COPY --chown/--chmod,<br/>thư mục cha hoặc step build"]
    E -- "Có" --> G["Kiểm tra USER, supplementary groups,<br/>ACL/policy, interpreter"]
    C --> H["Thử lại trong môi trường đại diện"]
    F --> H
    G --> H
    H --> I["Review, test, build lại,<br/>rollout image mới"]
```

Nếu lỗi chỉ có trên host A mà không xuất hiện trên host B, so sánh **image digest, Compose config, user namespace, mount source và quyền storage**, không chỉ so sánh image tag. Cùng tag không bảo đảm các host đang chạy cùng image bytes.

## 12. Bài tập vận dụng và tiêu chí kiểm chứng

### Bài tập A — Dự đoán ownership

Xét Dockerfile:

```dockerfile
FROM alpine:3.22 AS build
RUN mkdir -p /out \
    && echo hello > /out/report.txt \
    && chmod 0600 /out/report.txt \
    && chown 2000:3000 /out/report.txt

FROM alpine:3.22
COPY --from=build /out/report.txt /app/report.txt
USER 10001:10001
CMD ["cat", "/app/report.txt"]
```

Hãy trả lời:

1. File `/app/report.txt` thuộc UID/GID nào trong image final nếu không có `--chown`?
2. Mode file là bao nhiêu nếu không có `--chmod`?
3. Lệnh `cat` ở runtime có đọc được file không?
4. Thêm cờ `COPY` nào để UID `10001` đọc file trong khi giữ mode `0600`?
5. Nếu file chỉ là tài liệu công khai cần đọc, có cần đổi owner hay chỉ cần mode `0644`?

**Gợi ý đáp án:** owner mặc định `0:0`, mode `0600`, non-root thường không đọc được; dùng `--chown=10001:10001` là một hướng, hoặc đặt mode đọc cho nhóm/others nếu phù hợp mức độ nhạy cảm và yêu cầu bảo mật.

### Bài tập B — Tên giống nhau, UID khác nhau

Stage builder có user `app` UID 1000, stage runtime có user `app` UID 10001. Dockerfile final dùng:

```dockerfile
COPY --from=builder --chown=app:app /out/server /usr/local/bin/server
```

Hãy giải thích vì sao kết quả ownership phụ thuộc **user/group database stage runtime**, không phải UID 1000 của builder. Nếu stage runtime là `scratch`, thay `--chown` bằng cách nào? Nêu lý do nên dùng UID/GID số khi triển khai trên nhiều runtime images.

### Bài tập C — Phân biệt lỗi mode với lỗi ownership

Cho các trường hợp:

- `app` thuộc `0:0, 0755`; runtime UID `10001`.
- `config.yml` thuộc `10001:10001, 0600`; thư mục cha `/opt/app` thuộc `0:0, 0700`.
- `run.sh` thuộc `10001:10001, 0644`.
- `/data` trong image thuộc `10001:10001`, nhưng một host bind mount `0:0, 0700` lên đó.

Hãy xác định trường hợp nào sẽ có thể hoạt động, trường hợp nào bị lỗi và phải sửa **mode, owner hay mount** ở đâu. Không đề xuất `chmod 777` như giải pháp chung.

### Bài tập D — Thiết kế stage runtime an toàn

Một dịch vụ xử lý tài liệu có:

- Binary được tạo bởi stage build.
- Cấu hình chỉ đọc được cung cấp qua image hoặc Compose.
- Upload tồn tại trên named volume.
- File tạm trong `/tmp`.
- Process chạy UID/GID `10001:10001`.

Hãy đề xuất đoạn Dockerfile runtime và cấu hình Compose phù hợp. Xác định binary có cần chown không, đường nào nên read-only, đường nào cần volume/tmpfs, ownership và backup của volume do ai quản lý. Thêm bước test `docker run --user` để chắc chắn runtime không cần đặc quyền root.

### Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Phân biệt source và dest | Giải thích `COPY --from` lấy nội dung nhưng ownership mặc định ở stage đích |
| Dùng đúng `--chown` | Build với UID/GID số, có kết quả `stat` như mong đợi |
| Dùng đúng `--chmod` | File executable và config có mode đúng mục đích |
| Hiểu `USER` | Runtime non-root chạy và chỉ truy cập được những file được cấp quyền |
| Hiểu name lookup | Biết `/etc/passwd`/`/etc/group` ở stage đích, `scratch` dùng numeric |
| Tách code và state | Binary/root-owned, data writable theo UID/GID cần thiết |
| Hiểu mount | Phân biệt quyền image với storage được gắn khi chạy |
| Khả năng khôi phục | Build lại image và chạy được không cần sửa/chown container bằng tay |
| Bảo mật | Không cấp write permission toàn bộ code hoặc bake secrets vào image |

## 13. Kết luận

Sao chép artifact giữa các stage là cơ sở của multi-stage builds, nhưng việc **file nằm đúng chỗ** chưa đủ. Với Linux Dockerfile, `COPY --from` không có `--chown` tạo bản sao root-owned theo mặc định; `--chown` cho phép đặt UID/GID, còn `--chmod` điều khiển mode. `USER` quyết định process credentials của stage/runtime, không tự chuyển owner những file đã có.

Khi vận hành, chỉ định đúng owner cho **những gì cần ghi**; file code/binary chỉ cần đọc/thực thi có thể giữ root-owned để giảm quyền sửa đổi. Đối với `scratch`/distroless và `COPY --link`, numeric UID/GID rõ ràng thường dễ tương thích hơn name lookup. Và khi một đường dẫn được mount, phải kiểm tra **quyền trên storage thật**, không chỉ Dockerfile.

Quy trình đáng tin cậy là xác định process UID/GID → chọn ownership/mode của artifact → build và đo bằng `stat` → chạy thử container non-root với cấu hình storage đại diện → triển khai artifact đã kiểm chứng. Nhờ đó, image có thể tái tạo, giảm lỗi quyền khi lên production và giữ nguyên tắc đặc quyền tối thiểu.

## Tài liệu tham khảo

- [Docker Docs — Dockerfile reference: `COPY`, `--from`, `--chown`, `--chmod`, `--link`](https://docs.docker.com/reference/dockerfile/#copy): quy tắc owner mặc định, tra tên user/group, numeric IDs và chmod.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): stage, `AS`, `COPY --from`, `--target` và tách artifact build/runtime.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/): chọn base image, cache, giảm image runtime và user non-root.
- [Docker Docs — `USER` Dockerfile instruction](https://docs.docker.com/reference/dockerfile/#user): identity dùng cho các bước build sau `USER` và tiến trình runtime.
- [Docker Docs — BuildKit secrets](https://docs.docker.com/build/building/secrets/): secret mounts có owner/mode riêng, không để secret trong image.
- [Docker Docs — Resource constraints and storage](https://docs.docker.com/engine/storage/): phân biệt writable layer, volumes và mounts.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): dữ liệu host, source path, read-only và quyền truy cập.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): volume population, lifecycle và quyền storage độc lập.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): ranh giới quyền Docker daemon và user mapping.
- [Docker Docs — Isolate containers with user namespaces](https://docs.docker.com/engine/security/userns-remap/): UID/GID container và cách ánh xạ tới host.
