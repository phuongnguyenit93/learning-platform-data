# Dạng shell, dạng exec và cách mở rộng biến trong chỉ thị

## 1. Vì sao cú pháp Dockerfile ảnh hưởng đến cách ứng dụng chạy?

Hai Dockerfile dưới đây có vẻ đều yêu cầu chạy một chương trình:

```dockerfile
# Ví dụ A: shell form
CMD echo "$APP_MODE"
```

```dockerfile
# Ví dụ B: exec form
CMD ["echo", "$APP_MODE"]
```

Tuy nhiên, chúng **không nhất thiết in cùng giá trị**. Trong môi trường Linux thông thường, ví dụ A chạy thông qua shell, shell có thể mở rộng `$APP_MODE`. Ví dụ B truyền chuỗi `$APP_MODE` trực tiếp làm tham số cho chương trình `echo`, không có shell nào tự thay biến. Sự khác nhau còn ảnh hưởng đến cách container nhận tín hiệu dừng, tiến trình PID 1, thời gian shutdown và khả năng ghi log.

Bài thuộc chương **Dockerfile** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Hiểu shell form, exec form và quy tắc mở rộng biến giúp tạo image đúng bằng Dockerfile/BuildKit, sử dụng image trong Compose, kiểm soát cấu hình runtime, cải thiện bảo mật và chẩn đoán các lỗi “biến không được thay”, “container không dừng” hoặc “lệnh chạy sai”.

Sau bài học, người học có thể:

- Phân biệt **shell form** và **exec form** của `RUN`, `CMD`, `ENTRYPOINT`.
- Giải thích khác biệt giữa lệnh chạy **khi build image** và **khi khởi động container**.
- Xác định biến được mở rộng bởi **Dockerfile builder** hay bởi **shell** trong tiến trình thực thi.
- Dùng `ARG` và `ENV` đúng phạm vi, hiểu tác động của `docker build --build-arg` và `docker run -e`.
- Viết `ENTRYPOINT`/`CMD` sao cho ứng dụng nhận tín hiệu và tham số một cách có thể dự đoán.
- Kiểm tra bằng `docker build`, `docker run`, `docker image inspect` và xử lý lỗi trích dẫn/escaping.

> **Phạm vi:** Ví dụ chủ yếu dùng Linux container, với shell mặc định là `/bin/sh -c` khi base image cung cấp shell. Windows container thường có shell mặc định và cách xử lý đường dẫn/biến khác; cần kiểm tra nền tảng trước khi áp dụng nguyên xi ví dụ Linux.

## 2. Ba tầng xử lý: Dockerfile parser, build process và container runtime

Để biết một chuỗi như `$HOME` được thay thế ở đâu, hãy phân biệt ba tầng:

1. **Dockerfile frontend/builder**: đọc và phân tích chỉ thị. Với những chỉ thị hỗ trợ thay biến, builder có thể xử lý `$NAME` hoặc `${NAME}` dựa trên `ARG`/`ENV` đang có hiệu lực ở thời điểm đó.
2. **Shell trong quá trình build**: khi một `RUN` ở dạng shell được thực thi, shell chạy bên trong môi trường build và mở rộng biến môi trường, wildcard, phép nối lệnh, chuyển hướng hoặc pipeline.
3. **Tiến trình khi container chạy**: `CMD`/`ENTRYPOINT` cung cấp command mặc định hoặc executable/arguments. Nếu có shell, shell có thể mở rộng biến **lúc container start**; nếu dùng exec form không có shell, Docker truyền chuỗi literal.

```mermaid
flowchart TB
    D["Dockerfile"] --> P["Dockerfile frontend / builder"]
    P --> B["ARG và ENV trong phạm vi build"]
    P --> I["Image config + filesystem layers"]
    B --> R["RUN: thực thi trong lúc build"]
    R --> I
    I --> C["docker run / Compose: tạo container"]
    C --> E{"CMD/ENTRYPOINT ở runtime"}
    E -->|Shell form| S["Shell mở rộng biến và thực thi lệnh"]
    E -->|Exec form| X["Thực thi trực tiếp executable + argv"]
    S --> PROC["Tiến trình ứng dụng"]
    X --> PROC
```

**Hai câu hỏi cần đặt khi đọc Dockerfile:** “Ai đang đọc biểu thức này?” và “Nó diễn ra khi build hay khi run?”. Không phải mọi vị trí chứa `$VAR` đều dùng cùng cơ chế mở rộng.

## 3. Dạng shell và dạng exec: quy tắc chung

### 3.1. Shell form là chuỗi lệnh

Ví dụ:

```dockerfile
RUN echo "building..."
CMD echo "starting..."
ENTRYPOINT echo "starting..."
```

Với Linux và thiết lập shell mặc định thông thường, shell form chạy qua `/bin/sh -c`. Vì có shell, cú pháp như `$VAR`, `&&`, `|`, `>`, `*` và trích dẫn shell được xử lý theo quy tắc của shell đó.

**Không mặc định shell là Bash.** Trên một số image, `/bin/sh` có thể là `dash` hoặc BusyBox `ash`. Cú pháp riêng của Bash như `[[ ... ]]`, `source` hoặc `set -o pipefail` có thể không hoạt động trong shell mặc định.

### 3.2. Exec form là mảng JSON

Ví dụ:

```dockerfile
RUN ["echo", "building..."]
CMD ["echo", "starting..."]
ENTRYPOINT ["/app/server", "--port", "8080"]
```

Exec form phải có cú pháp JSON hợp lệ, **dùng dấu nháy kép**, phân tách phần tử bằng dấu phẩy. Phần tử đầu tiên là executable hoặc lệnh được runtime/build environment tìm để chạy; các phần tử sau là arguments.

Exec form mặc định **không gọi shell**. Vì vậy:

- Không có shell expansion tự động cho `$VAR` hoặc `${VAR}` trong arguments.
- `&&`, `|`, `>` sẽ không tự trở thành phép nối, pipe hoặc redirection.
- Cấu trúc JSON xử lý escape như `\"` hoặc `\\` theo cú pháp JSON, trước khi chương trình nhận argument.
- Trong `ENTRYPOINT` exec form, tiến trình ứng dụng thường nhận tín hiệu dừng trực tiếp hơn so với shell-form wrapper.

### 3.3. Cùng chữ nhưng không cùng hành vi

| Ý định | Shell form | Exec form | Kết quả cần nhớ |
| --- | --- | --- | --- |
| In biến | `RUN echo "$COLOR"` | `RUN ["echo", "$COLOR"]` | Shell mở rộng; exec truyền literal nếu không tự gọi shell |
| Nối lệnh | `RUN cmd1 && cmd2` | `RUN ["cmd1", "&&", "cmd2"]` | Exec xem `&&` là argument, không tự nối lệnh |
| Redirect | `RUN echo hi > /tmp/a` | `RUN ["echo", "hi", ">", "/tmp/a"]` | Exec không tạo file chỉ nhờ ký tự `>` |
| Chạy chương trình lâu dài | `ENTRYPOINT /app/server` | `ENTRYPOINT ["/app/server"]` | Exec form thường phù hợp hơn để app nhận stop signal |
| Mở shell tương tác/logic phức tạp | `CMD echo "$COLOR"` | `CMD ["sh", "-c", "echo \\"$COLOR\\""]` | Exec form có thể **chủ động** gọi shell |

Cột exec ở dòng cuối cố ý gọi shell bằng executable `sh`. Điều đó không mâu thuẫn với quy tắc “exec form không tự có shell”: **shell chỉ xuất hiện vì bạn nêu rõ nó trong mảng**.

## 4. `RUN`: shell và exec đều thực thi khi build image

`RUN` chạy trong **quá trình build** để tạo ra thay đổi filesystem/layer hoặc kết quả build. Nó không phải lệnh mặc định sẽ chạy khi tạo container từ image sau này.

### 4.1. `RUN` shell form

```dockerfile
FROM alpine:3.21

ARG BUILD_LABEL=local
RUN echo "Built for $BUILD_LABEL" > /build-info.txt

CMD ["cat", "/build-info.txt"]
```

Trong build, shell mở rộng `$BUILD_LABEL` và ghi kết quả vào `/build-info.txt`. Tệp được đưa vào filesystem image; khi container chạy, `CMD` chỉ đọc nội dung tệp đã tạo.

Nếu dùng:

```bash
docker build --build-arg BUILD_LABEL=ci -t shell-lab:1 .
docker run --rm shell-lab:1
```

kết quả mong đợi chứa `Built for ci`. Thay `BUILD_LABEL` ở `docker run -e` sau build không thay đổi nội dung `/build-info.txt` đã ghi trước đó.

Shell form thích hợp khi cần phối hợp nhiều bước:

```dockerfile
RUN mkdir -p /opt/app \
    && printf 'ready\n' > /opt/app/status.txt \
    && chmod 644 /opt/app/status.txt
```

Mọi toán tử `&&`, chuyển hướng `>` và cú pháp escape ở đây được shell diễn giải.

### 4.2. `RUN` exec form

```dockerfile
FROM alpine:3.21
ARG BUILD_LABEL=local
RUN ["echo", "$BUILD_LABEL"]
```

Ở dạng trên, chương trình `echo` được chạy với **argument literal** `$BUILD_LABEL`. Không có `/bin/sh -c` để thay bằng `local`.

Nếu thực sự cần shell expansion nhưng muốn viết exec form:

```dockerfile
FROM alpine:3.21
ARG BUILD_LABEL=local
RUN ["/bin/sh", "-c", "echo \"$BUILD_LABEL\" > /build-info.txt"]
```

Đây vẫn là exec form ở cấp Dockerfile, nhưng phần tử đầu tiên trong JSON chỉ định `/bin/sh`, nên shell sẽ diễn giải chuỗi lệnh tiếp theo. Dấu `\"` trong JSON bảo vệ dấu nháy kép *bên trong argument* được đưa cho shell.

### 4.3. Hai giới hạn thường gây lỗi với `RUN`

Thứ nhất, lệnh `RUN` diễn ra ở **build time**, không phải container start. Ví dụ `RUN export APP_MODE=prod` chỉ đặt biến cho shell/lệnh trong bước `RUN` đó. Nó **không bảo đảm biến tồn tại trong `RUN` tiếp theo hoặc khi container chạy**. Muốn biến được lưu vào image config, dùng `ENV`.

Thứ hai, một lệnh build thành công chưa chứng minh startup command đúng. Docker có thể build image bình thường dù `CMD`/`ENTRYPOINT` cấu hình chạy sai; cần kiểm tra bằng `docker run` sau build.

## 5. `CMD`: lệnh mặc định khi chạy container

`CMD` mô tả command/arguments mặc định của container. Dockerfile có thể chứa nhiều `CMD` nhưng **chỉ `CMD` cuối cùng có hiệu lực**. Khác `RUN`, nó không được thực thi khi build.

### 5.1. CMD shell form: biến được shell mở rộng lúc run

```dockerfile
FROM alpine:3.21
ENV APP_MODE=dev
CMD echo "mode=$APP_MODE"
```

Khi container start, shell thực thi chuỗi `echo "mode=$APP_MODE"` và lấy giá trị môi trường hiện hành.

```bash
docker build -t cmd-shell-lab:1 .
docker run --rm cmd-shell-lab:1
docker run --rm -e APP_MODE=prod cmd-shell-lab:1
```

Kết quả kỳ vọng lần lượt là `mode=dev` và `mode=prod`. `docker run -e` thay giá trị môi trường runtime của container và shell thấy giá trị mới.

### 5.2. CMD exec form: tham số là literal

```dockerfile
FROM alpine:3.21
ENV APP_MODE=dev
CMD ["echo", "mode=$APP_MODE"]
```

Chạy container sẽ in **`mode=$APP_MODE`** chứ không phải `mode=dev`: không có shell tự thay `$APP_MODE` trong argument.

Muốn giữ exec form nhưng cần shell expansion:

```dockerfile
FROM alpine:3.21
ENV APP_MODE=dev
CMD ["/bin/sh", "-c", "echo \"mode=$APP_MODE\""]
```

Đoạn này khiến shell chạy *lúc container khởi động* và mở rộng `APP_MODE` từ môi trường runtime. Với dịch vụ thực, nếu dùng shell wrapper, cần cân nhắc PID 1 và `exec` để chuyển tiếp tín hiệu.

### 5.3. Người dùng có thể thay `CMD`

Ví dụ image có:

```dockerfile
FROM alpine:3.21
CMD ["echo", "default"]
```

Lệnh:

```bash
docker run --rm ten-image
docker run --rm ten-image echo override
```

thông thường in `default` ở lệnh đầu và `override` ở lệnh sau. Phần sau tên image trong `docker run IMAGE COMMAND ARG...` **thay CMD mặc định**. Nếu image có `ENTRYPOINT`, cách kết hợp command và arguments cần xem mục 6.

## 6. `ENTRYPOINT` và cách kết hợp với `CMD`

`ENTRYPOINT` xác định executable chính của container. `CMD` thường cung cấp **arguments mặc định** cho executable đó. Cách rõ ràng nhất cho ứng dụng chạy lâu là sử dụng **exec form cho cả hai**.

### 6.1. ENTRYPOINT exec form + CMD exec form

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--spring.profiles.active=prod"]
```

Dòng cuối chỉ đưa ra arguments mặc định; khi container start, lệnh thực tế tương đương:

```text
java -jar /app/app.jar --spring.profiles.active=prod
```

Người dùng có thể đổi arguments mà vẫn giữ executable:

```bash
docker run --rm ten-image --spring.profiles.active=dev
```

Khi đó `CMD` bị thay bởi arguments từ dòng lệnh; `ENTRYPOINT` exec-form vẫn được giữ. Ví dụ giả định `app.jar` đã có trong **build context**; đây là minh họa cú pháp và không thể build nếu tệp chưa tồn tại.

### 6.2. Vì sao shell-form ENTRYPOINT dễ gây nhầm?

```dockerfile
ENTRYPOINT java -jar /app/app.jar
```

Trên Linux, dạng shell chạy thông qua `/bin/sh -c`. Shell có thể ở vị trí PID 1 và không chuyển tiếp SIGTERM/SIGINT đúng cách cho JVM; container có thể không thoát sạch trong grace period và bị buộc dừng.

Ngoài ra, khi `ENTRYPOINT` ở shell form, Docker không ghép `CMD` và arguments từ `docker run IMAGE ...` theo cách trực quan của exec-form ENTRYPOINT; các arguments này có thể bị bỏ qua bởi shell command. Hãy tránh cấu hình mơ hồ và ưu tiên exec form:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--spring.profiles.active=prod"]
```

### 6.3. Nếu cần shell để mở rộng biến runtime thì sao?

Bạn có thể gọi shell **chủ động** trong exec form và dùng `exec` để shell tự thay bằng chương trình ứng dụng:

```dockerfile
FROM alpine:3.21
ENV GREETING=hello

ENTRYPOINT ["/bin/sh", "-c", "exec echo \"$GREETING\""]
```

Đây là ví dụ ngắn để minh họa; `echo` chạy xong container sẽ thoát. Với ứng dụng dài hạn, cấu trúc `exec /app/server` trong shell giúp chương trình trở thành tiến trình chính sau khi shell thực hiện mở rộng biến.

**Bẫy quan trọng:** Khi dùng `ENTRYPOINT ["sh","-c","..."]`, những phần tử/arguments nối thêm từ `CMD` có ngữ nghĩa riêng của `sh -c` (chẳng hạn đối số sau chuỗi command có thể trở thành `$0`, `$1`...). Chúng **không tự được nối vào command bên trong chuỗi**. Nếu muốn nhận arguments linh hoạt, nên viết entrypoint script có `exec /app/server "$@"` hoặc thiết kế exec-form trực tiếp.

### 6.4. Bảng kết hợp ENTRYPOINT và CMD

| Cấu hình | Lệnh chạy điển hình | Hành vi chính |
| --- | --- | --- |
| Chỉ `CMD ["echo","hi"]` | `echo hi` | CMD là executable mặc định |
| `ENTRYPOINT ["echo"]` + `CMD ["hi"]` | `echo hi` | CMD bổ sung argument |
| Hai dòng trên + `docker run IMAGE bye` | `echo bye` | `bye` thay CMD; ENTRYPOINT vẫn giữ |
| `ENTRYPOINT echo hi` (shell form) | `/bin/sh -c "echo hi"` | Shell giữ vai trò trung gian; arguments có thể không được dùng như mong đợi |
| `ENTRYPOINT ["/bin/sh","-c","exec echo \"$X\""]` | Shell mở rộng `X` rồi gọi echo | Có shell vì được chỉ định rõ, cần hiểu `sh -c` arguments |

Để đổi executable chính bất kể `ENTRYPOINT`, Docker CLI có `--entrypoint`; cần chú ý các arguments CMD hiện có. Việc chọn startup command phải được kiểm tra thực tế thay vì chỉ nhìn Dockerfile.

## 7. Mở rộng biến: builder replacement khác shell expansion

Một biến như `$APP_HOME` có thể được mở rộng theo **hai cơ chế**:

1. **Builder environment replacement**: Dockerfile frontend xử lý giá trị `ARG`/`ENV` tại các chỉ thị hỗ trợ, chẳng hạn `WORKDIR`, `COPY`, `ADD`, `USER` hoặc `EXPOSE` theo cú pháp được hỗ trợ.
2. **Shell expansion**: một shell đang chạy thực thi cú pháp `$NAME`, `${NAME}` hoặc biểu thức shell khác, ví dụ trong `RUN echo "$NAME"`.

Exec-form `RUN`/`CMD`/`ENTRYPOINT` không tự mở rộng biến chỉ vì được viết trong JSON.

### 7.1. Builder replacement ở WORKDIR và COPY

Ví dụ:

```dockerfile
FROM alpine:3.21
ENV APP_HOME=/opt/demo
WORKDIR ${APP_HOME}

COPY ./message.txt ${APP_HOME}/message.txt
CMD ["cat", "/opt/demo/message.txt"]
```

Giả định file `message.txt` tồn tại trong build context. Builder có thể thay `${APP_HOME}` trong `WORKDIR` và `COPY` khi xử lý Dockerfile; **không cần một shell chạy để làm việc đó**.

Biến trong `COPY` phải được khai báo và có phạm vi hợp lệ tại thời điểm Dockerfile frontend đọc chỉ thị. Không nhầm đường dẫn nguồn trong build context với đường dẫn tại máy host nằm ngoài context: mở rộng biến **không cấp quyền truy cập file ngoài build context**.

### 7.2. Shell expansion trong RUN và CMD

```dockerfile
FROM alpine:3.21
ENV APP_MODE=dev

# RUN: shell mở rộng lúc BUILD.
RUN echo "$APP_MODE" > /mode-at-build.txt

# CMD: shell mở rộng lúc CONTAINER START.
CMD echo "runtime=$APP_MODE"; cat /mode-at-build.txt
```

Nếu build image khi `APP_MODE=dev` rồi chạy với:

```bash
docker run --rm -e APP_MODE=prod ten-image
```

thì phần runtime có thể in `runtime=prod`, trong khi tệp `/mode-at-build.txt` vẫn chứa `dev`. Đây là **hai thời điểm khác nhau**. Cách giải thích đúng không phải “Docker tự mở rộng $VAR ở mọi nơi”, mà là shell của từng giai đoạn thực thi đang mở rộng biến.

### 7.3. Nhận biết nhanh ai mở rộng biểu thức

| Dockerfile | Ai xử lý `$VAR`? | Thời điểm |
| --- | --- | --- |
| `WORKDIR $APP_HOME` | Dockerfile builder | Build |
| `COPY $SOURCE /app/` | Dockerfile builder | Build |
| `RUN echo "$APP_MODE"` | Shell mặc định của RUN | Build |
| `RUN ["echo", "$APP_MODE"]` | Không có shell tự mở rộng | Build; argument literal |
| `RUN ["sh", "-c", "echo \"$APP_MODE\""]` | Shell được gọi tường minh | Build |
| `CMD echo "$APP_MODE"` | Shell của CMD shell form | Container start |
| `CMD ["echo", "$APP_MODE"]` | Không có shell tự mở rộng | Container start; literal |
| `ENTRYPOINT ["/app/server", "$APP_MODE"]` | Không có shell tự mở rộng | Container start; literal |
| `ENTRYPOINT ["sh","-c","exec /app/server \"$APP_MODE\""]` | Shell được gọi tường minh | Container start |

Không nên suy ra Dockerfile builder thay biến trong mọi chuỗi của mọi chỉ thị. **Tham số của RUN/CMD/ENTRYPOINT dạng exec là những trường hợp điển hình không có shell expansion tự động.**

## 8. `ARG`, `ENV` và phạm vi biến

Cùng một tên biến có thể xuất hiện trong `ARG`, `ENV`, tham số `docker build` và tham số `docker run`, nhưng vòng đời của chúng khác nhau.

### 8.1. ARG: tham số phục vụ build

```dockerfile
FROM alpine:3.21
ARG BUILD_CHANNEL=local

RUN echo "channel=$BUILD_CHANNEL" > /channel.txt
CMD ["cat", "/channel.txt"]
```

Giá trị mặc định của `BUILD_CHANNEL` là `local`. Người thực hiện build có thể truyền giá trị khác:

```bash
docker build --build-arg BUILD_CHANNEL=ci -t arg-demo:1 .
docker run --rm arg-demo:1
```

Lệnh `RUN` đã ghi `channel=ci` vào tệp trong **giai đoạn build**. `ARG` không tự trở thành biến môi trường runtime của container. Nếu một chương trình cần giá trị khi chạy, phải cung cấp qua cấu hình runtime hoặc lưu thành `ENV` có chủ đích.

**Lưu ý bảo mật:** Không truyền mật khẩu, API token hoặc private key bằng `ARG`. Giá trị build argument có thể bị lộ qua metadata, build history, provenance, cache hay log tùy quy trình. Đối với secret dùng lúc build, dùng cơ chế BuildKit secrets thay vì coi `ARG` hoặc `ENV` là nơi cất secret an toàn.

### 8.2. ENV: cấu hình tồn tại trong image và container

```dockerfile
FROM alpine:3.21
ENV APP_MODE=development

RUN echo "building with mode=$APP_MODE"
CMD ["/bin/sh", "-c", "echo \"running with mode=$APP_MODE\""]
```

`ENV` có hiệu lực ở các bước tiếp theo của stage và được lưu trong image config cho container sử dụng khi chạy. Người dùng có thể ghi đè giá trị runtime:

```bash
docker build -t env-demo:1 .
docker run --rm env-demo:1
docker run --rm -e APP_MODE=production env-demo:1
```

Giá trị in ở runtime thay đổi theo `-e`; điều đó **không làm build lại image**. `ENV` có thể được đọc bằng `docker image inspect`, nên cũng không phù hợp để chứa secret.

### 8.3. Khi ARG và ENV trùng tên

```dockerfile
FROM alpine:3.21
ARG APP_MODE=build-default
ENV APP_MODE=runtime-default

RUN echo "mode=$APP_MODE"
CMD ["sh", "-c", "echo \"mode=$APP_MODE\""]
```

Dù chạy `docker build --build-arg APP_MODE=ci ...`, sau dòng `ENV APP_MODE=runtime-default`, các lệnh dùng môi trường sẽ nhìn thấy `runtime-default`. Giá trị `ENV` có thể ghi đè giá trị cùng tên từ `ARG`.

Nếu muốn đưa giá trị build arg vào image config một cách có chủ đích:

```dockerfile
ARG APP_MODE=development
ENV APP_MODE=${APP_MODE}
```

Sau đó, người dùng **vẫn có thể** thay `APP_MODE` khi chạy container bằng `docker run -e APP_MODE=...`. Hãy làm rõ cái nào là giá trị mặc định của image, cái nào được quyết định bởi deployment.

### 8.4. ARG ở trước FROM và phạm vi stage

Dockerfile có thể khai báo `ARG` trước `FROM` để chọn base image:

```dockerfile
ARG BASE_IMAGE=alpine:3.21
FROM ${BASE_IMAGE}

# Khai báo lại để dùng giá trị ARG toàn cục trong stage này.
ARG BASE_IMAGE
RUN echo "selected base=$BASE_IMAGE"

CMD ["true"]
```

`BASE_IMAGE` được dùng khi builder phân tích `FROM`. Nếu muốn tham chiếu cùng ARG **bên trong stage**, hãy khai báo lại `ARG BASE_IMAGE` sau `FROM`. Không mặc định tất cả ARG toàn cục tự động tồn tại bên trong mọi stage.

Với multi-stage build, ARG/ENV có **phạm vi theo stage** và quan hệ kế thừa khi stage được xây dựng từ stage trước. Một stage mới bắt đầu từ base image độc lập không tự mang mọi biến mà bạn từng khai báo ở stage khác. Đặt `ARG` gần nơi dùng và đọc rõ thứ tự các `FROM` để tránh thiếu biến hoặc build sai platform.

### 8.5. RUN export không tương đương ENV

Ví dụ dễ hiểu nhầm:

```dockerfile
FROM alpine:3.21
RUN export TEMP_FLAG=hello
RUN echo "TEMP_FLAG=$TEMP_FLAG"
```

Mỗi `RUN` mặc định thực hiện ở một bước build riêng, nên biến shell xuất bởi `export` trong bước đầu **không tự được duy trì làm environment** cho bước `RUN` sau. Nếu muốn dùng cho các bước tiếp theo:

```dockerfile
FROM alpine:3.21
ENV TEMP_FLAG=hello
RUN echo "TEMP_FLAG=$TEMP_FLAG"
```

Nếu giá trị chỉ cần trong **một** bước, giữ nó trong một `RUN` để không làm thay đổi image config ngoài ý muốn:

```dockerfile
RUN TEMP_FLAG=hello sh -c 'echo "$TEMP_FLAG"'
```

## 9. Quy tắc thay biến trong Dockerfile: thời điểm và thứ tự

### 9.1. Biểu thức `$NAME` và `${NAME}`

Đối với những chỉ thị được builder hỗ trợ environment replacement, hai cách viết thường gặp là:

```dockerfile
FROM alpine:3.21
ENV APP_DIR=/opt/demo

WORKDIR $APP_DIR
WORKDIR ${APP_DIR}/runtime
```

Dấu ngoặc nhọn giúp phân định ranh giới tên biến: `${APP_DIR}/runtime` rõ ràng hơn khi ghép tên biến với văn bản liền sau. Dockerfile frontend có thể hỗ trợ một số dạng có giá trị thay thế mặc định hoặc giá trị bổ sung như `${NAME:-default}` / `${NAME:+alternative}`, tùy chỉ thị và phiên bản Dockerfile syntax/frontend. Không giả định mọi phép mở rộng của Bash như phép cắt chuỗi, regex hay command substitution đều được builder hỗ trợ.

**Phân biệt:** trong `RUN echo "${NAME:-default}"` dạng shell, biểu thức có thể được **shell** xử lý; trong `WORKDIR ${NAME:-default}`, nếu được hỗ trợ, việc thay thế do **builder** thực hiện. Hai cơ chế nhìn giống cú pháp nhưng không được đánh đồng hoàn toàn.

### 9.2. Cùng một lệnh ENV dùng giá trị biến cũ cho nhiều phép gán

Một trường hợp quan trọng trong Dockerfile:

```dockerfile
FROM alpine:3.21

ENV COLOR=blue
ENV COLOR=green PREVIOUS_COLOR=$COLOR
ENV CURRENT_COLOR=$COLOR
```

Sau khi builder xử lý, giá trị thường là:

```text
COLOR=green
PREVIOUS_COLOR=blue
CURRENT_COLOR=green
```

Lý do: các phép thay biến **trong cùng một chỉ thị ENV** sử dụng môi trường có hiệu lực **trước chỉ thị đó**. Ở dòng thứ hai, `PREVIOUS_COLOR=$COLOR` dùng giá trị `blue`; sang chỉ thị ENV tiếp theo mới thấy `green`.

Nếu bạn cần tạo nhiều biến phụ thuộc nhau, viết các `ENV` thành nhiều chỉ thị có thứ tự rõ ràng hoặc định nghĩa giá trị trực tiếp. Đừng giả định phép gán xuất hiện trước trong cùng một dòng ENV đã có hiệu lực cho phép gán tiếp theo.

### 9.3. Biến build và biến runtime không cùng thời điểm

Ví dụ:

```dockerfile
FROM alpine:3.21
ARG BUILD_LABEL=local
ENV RUNTIME_LABEL=default

RUN echo "$BUILD_LABEL" > /build-label.txt
CMD ["sh", "-c", "echo \"runtime=$RUNTIME_LABEL\"; cat /build-label.txt"]
```

Khi build:

```bash
docker build --build-arg BUILD_LABEL=ci -t timeline-demo:1 .
```

và chạy:

```bash
docker run --rm -e RUNTIME_LABEL=prod timeline-demo:1
```

kết quả logic là `runtime=prod` và `ci` từ `/build-label.txt`. Thay biến runtime không tự cập nhật file đã tạo ở build time; thay ARG rồi build lại tạo artifact khác nếu kết quả build/config khác.

### 9.4. Biến trong COPY/WORKDIR không đọc shell runtime

```dockerfile
FROM alpine:3.21
ARG OUTPUT_DIR=/opt/app
WORKDIR ${OUTPUT_DIR}
COPY ./app.txt ${OUTPUT_DIR}/app.txt
```

Builder phải xác định đường dẫn để làm việc **ngay khi build**, nên không thể chờ `docker run -e OUTPUT_DIR=...` mới quyết định vị trí copy. Biến runtime không thay đổi những đường dẫn đã được tính lúc tạo image.

Dockerfile không thể dùng `COPY ../private.txt /app` chỉ vì biến trỏ sang thư mục cha: nguồn được giới hạn bởi build context và quy tắc build. Dùng `.dockerignore`, BuildKit contexts và quyền truy cập hợp lệ để xác định tài nguyên đưa vào image; đừng biến environment replacement thành đường vòng lấy dữ liệu không được phép.

## 10. Trích dẫn, escaping, JSON và chỉ thị SHELL

### 10.1. Phân biệt trích dẫn của JSON và trích dẫn của shell

Ở shell form:

```dockerfile
RUN echo "$APP_MODE"
```

Dấu nháy kép là cú pháp **shell**. Nó thường vẫn cho phép shell mở rộng biến nhưng giữ các khoảng trắng trong giá trị không bị tách thành nhiều arguments.

Trong exec form:

```dockerfile
RUN ["echo", "$APP_MODE"]
```

Dấu nháy kép là cú pháp **JSON**, không tự tạo một shell. `$APP_MODE` ở đây là chuỗi literal.

Nếu gọi shell qua JSON:

```dockerfile
RUN ["/bin/sh", "-c", "echo \"$APP_MODE\""]
```

cần escape dấu nháy kép **bên trong chuỗi JSON** bằng `\"`, để khi shell nhận command, nó thấy `echo "$APP_MODE"`. Nếu thiếu escape, Dockerfile không phải JSON hợp lệ và build có thể báo lỗi parser.

### 10.2. Dấu nháy đơn ở shell bảo vệ biến literal

Trong shell, dấu nháy đơn thường ngăn biến được mở rộng:

```dockerfile
FROM alpine:3.21
ENV APP_MODE=dev
RUN echo '$APP_MODE' > /literal.txt
RUN echo "$APP_MODE" > /expanded.txt
CMD ["sh", "-c", "cat /literal.txt; cat /expanded.txt"]
```

Tệp `/literal.txt` chứa ký tự `$APP_MODE` nguyên văn; `/expanded.txt` chứa `dev`. Nhưng khi đọc Dockerfile có builder replacement, cần nhớ dấu nháy trong **chỉ thị không chạy shell** không nhất thiết có ngữ nghĩa giống shell; hãy xác định ai đang xử lý chỉ thị đó.

### 10.3. JSON escaping của đường dẫn và dấu gạch chéo ngược

Trong exec form, dấu `\` thuộc cú pháp escape của JSON. Ví dụ trên Windows, nếu cần truyền đường dẫn sử dụng backslash trong **chuỗi JSON**, dấu này thường phải viết gấp đôi:

```dockerfile
# Ví dụ cú pháp đường dẫn JSON Windows, không thực thi trên image Linux.
RUN ["powershell", "-Command", "Write-Output C:\\temp\\file.txt"]
```

Nếu dùng `C:\temp\file.txt` trực tiếp trong JSON, chuỗi `\t` có thể bị diễn giải thành tab hoặc `\f` thành form feed thay vì ký tự phân cách đường dẫn. Trên Linux, ưu tiên đường dẫn `/opt/app` để tránh những escape không cần thiết.

### 10.4. SHELL thay shell mặc định cho các chỉ thị shell form

Trên Linux, shell mặc định phổ biến của Dockerfile là `["/bin/sh", "-c"]`. Chỉ thị `SHELL` có thể đổi chương trình shell dùng cho các chỉ thị shell form sau đó.

Ví dụ trên Alpine có cài Bash:

```dockerfile
FROM alpine:3.21
RUN apk add --no-cache bash

SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN echo "Bash version: $BASH_VERSION"
RUN set -e; false | true
```

Ở cấu hình này, `RUN` dạng shell dùng Bash. Với `pipefail`, pipeline có một command thất bại có thể trả trạng thái thất bại, nên bước build sẽ fail trong tình huống `false | true`. Đây là cách quan sát vai trò của shell chứ không phải Docker tự hiểu cú pháp pipeline.

**Không giả định Bash có sẵn**: Alpine mặc định thường dùng BusyBox `ash`; ví dụ phải cài Bash trước khi đổi `SHELL`.

`SHELL` chỉ ảnh hưởng **shell form** của các chỉ thị tương ứng, chẳng hạn `RUN`, `CMD` hoặc `ENTRYPOINT` sau nó. Một exec form `RUN ["echo", "$X"]` vẫn không được Bash tự mở rộng chỉ vì Dockerfile đã có `SHELL ["/bin/bash", ...]`.

### 10.5. SHELL không chữa được vấn đề PID 1

Thay `SHELL` sang Bash không tự bảo đảm tín hiệu Docker được forward tới ứng dụng khi `ENTRYPOINT` được viết ở shell form. Đối với process dịch vụ dài hạn, ưu tiên:

```dockerfile
ENTRYPOINT ["/app/server"]
```

Hoặc nếu cần script khởi động:

```sh
#!/bin/sh
set -eu

# Chuẩn bị cấu hình/ngữ cảnh runtime nếu thực sự cần.
exec /app/server "$@"
```

Cùng với Dockerfile:

```dockerfile
COPY entrypoint.sh /usr/local/bin/entrypoint
RUN chmod +x /usr/local/bin/entrypoint
ENTRYPOINT ["/usr/local/bin/entrypoint"]
CMD ["--port", "8080"]
```

`exec` trong script khiến shell thay chính nó bằng tiến trình server để Docker theo dõi process thực, dễ nhận `SIGTERM` và thoát trong grace period. Script phải có shebang phù hợp và thực sự được copy vào image dưới dạng executable. Docker không tự tạo script này chỉ vì Dockerfile tham chiếu đến tên nó.

## 11. Ví dụ end-to-end: nhìn thấy build-time và runtime expansion

Tạo file `Dockerfile.lab` trong một thư mục thực hành có Docker Engine và Docker CLI. Ví dụ cố tình dùng Alpine cùng các tiện ích chuẩn, không yêu cầu project ứng dụng phức tạp.

```dockerfile
FROM alpine:3.21

# BUILD_LABEL có hiệu lực ở build time.
ARG BUILD_LABEL=local

# APP_MODE tồn tại trong image config và có thể override ở runtime.
ENV APP_MODE=dev
ENV APP_HOME=/opt/demo

# WORKDIR được builder mở rộng, không cần shell để làm việc này.
WORKDIR ${APP_HOME}

# Shell của RUN mở rộng BUILD_LABEL trong lúc build.
RUN printf 'build=%s\n' "$BUILD_LABEL" > build.txt

# Exec form chủ động gọi shell, để mở rộng APP_MODE khi container chạy.
CMD ["/bin/sh", "-c", "echo \"runtime=$APP_MODE\"; cat build.txt"]
```

Build:

```bash
docker build -f Dockerfile.lab \
  --build-arg BUILD_LABEL=ci \
  -t dockerfile-expansion-lab:1 .
```

Chạy lần thứ nhất:

```bash
docker run --rm dockerfile-expansion-lab:1
```

Kết quả kỳ vọng:

```text
runtime=dev
build=ci
```

Chạy lần thứ hai với environment runtime mới:

```bash
docker run --rm \
  -e APP_MODE=prod \
  dockerfile-expansion-lab:1
```

Kết quả kỳ vọng:

```text
runtime=prod
build=ci
```

**Giải thích:** `BUILD_LABEL` đã tác động đến tệp được tạo trong build, nên không đổi khi `docker run`; `APP_MODE` được shell trong CMD đọc ở runtime, nên `-e` làm kết quả thay đổi.

### 11.1. Thử thay CMD sang exec form không gọi shell

Đổi dòng cuối thành:

```dockerfile
CMD ["echo", "runtime=$APP_MODE"]
```

Build lại bằng tag khác:

```bash
docker build -f Dockerfile.lab -t dockerfile-expansion-lab:literal .
docker run --rm -e APP_MODE=prod dockerfile-expansion-lab:literal
```

Kết quả in là:

```text
runtime=$APP_MODE
```

Dù `APP_MODE=prod` nằm trong môi trường của container, `echo` không tự thay biến. Chỉ cần một thay đổi từ shell invocation sang executable trực tiếp là kết quả đã khác.

### 11.2. Kiểm tra config thực tế của image

```bash
docker image inspect \
  --format 'env={{json .Config.Env}} cmd={{json .Config.Cmd}}' \
  dockerfile-expansion-lab:1

docker image inspect \
  --format 'entrypoint={{json .Config.Entrypoint}}' \
  dockerfile-expansion-lab:1

docker image history --no-trunc dockerfile-expansion-lab:1
```

`docker image inspect` cho thấy các thông tin `ENV`, `CMD`, `ENTRYPOINT` được lưu trong image config. Lệnh `docker image history` giúp kiểm tra quá trình build, nhưng không nhất thiết cung cấp đầy đủ mọi thông tin runtime và có thể phơi bày dữ liệu build không nên đưa vào Dockerfile.

Dọn tên image lab nếu không còn container nào cần sử dụng:

```bash
docker image rm dockerfile-expansion-lab:1
docker image rm dockerfile-expansion-lab:literal
```

Đây là hai tên image của riêng bài thực hành. Nếu Docker báo image đang được sử dụng, xác nhận container tham chiếu trước khi gỡ; không ép xóa những artifact phục vụ công việc khác.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra/sửa |
| --- | --- | --- |
| `CMD ["echo","$HOME"]` in nguyên `$HOME` | Exec form không gọi shell | Dùng shell form hoặc `CMD ["sh","-c","echo \"$HOME\""]` khi cần expansion |
| `RUN ["echo","$COLOR"]` không thay biến | Không có shell trong exec form | Gọi shell tường minh hoặc dùng shell form |
| Build thất bại vì `&&` trong exec form | `&&` bị truyền như argument | Dùng `RUN cmd1 && cmd2` hoặc `RUN ["sh","-c","cmd1 && cmd2"]` |
| `COPY $SRC /app` dùng path sai | Biến chưa khai báo/sai scope hoặc context không có file | Kiểm tra `ARG`/`ENV` trước chỉ thị và file trong build context |
| `RUN export FOO=bar` nhưng `RUN echo "$FOO"` trống | Shell environment không được giữ qua hai RUN | Dùng `ENV` hoặc đặt các command trong cùng RUN |
| `docker run -e APP_MODE=prod` nhưng file vẫn ghi `dev` | File được tạo tại build time từ giá trị cũ | Phân biệt build artifact với runtime expansion |
| `CMD` biến mất khi thêm CMD thứ hai | Chỉ CMD cuối có hiệu lực | Gộp command đúng ý, tránh nhiều CMD mâu thuẫn |
| `docker run IMAGE arg` không tới app | Shell-form ENTRYPOINT hoặc xử lý `sh -c` arguments sai | Dùng exec ENTRYPOINT và exec CMD, hoặc entrypoint script `exec "$@"` phù hợp |
| Container không dừng sạch khi `docker stop` | Shell PID 1 không forward signal, app không xử lý SIGTERM | Dùng exec-form ENTRYPOINT/script có `exec`; kiểm tra timeout và app logs |
| `RUN [[ ... ]]` báo không tìm lệnh | Mặc định là `/bin/sh`, không phải Bash | Dùng cú pháp POSIX hoặc cài/chỉ định Bash |
| JSON exec form báo lỗi escape/parse | Dùng dấu nháy đơn JSON, thiếu escape nháy kép, backslash sai | Dùng JSON double quotes và `\\` khi cần backslash literal |
| Pipeline trả exit code 0 dù command đầu fail | Shell không bật `pipefail` | Dùng shell có pipefail và kiểm tra mã thoát pipeline |
| `ARG` trong `FROM` có giá trị nhưng `RUN` không thấy | ARG global chưa khai báo lại trong stage | Viết `ARG TÊN` sau `FROM` trước khi dùng |
| Secret lộ trong `docker inspect`/history | Dùng `ENV`/`ARG` cho secret | Chuyển sang BuildKit secret hoặc secret runtime phù hợp |
| Sau build biến vẫn chứa giá trị cũ | Cache và ARG/ENV/scope không như dự kiến | Kiểm tra input build, thứ tự chỉ thị, `docker image history` và output runtime |

### 12.1. Quy trình debug ba bước

**Bước 1 — Xem dữ liệu được lưu trong image config:**

```bash
docker image inspect \
  --format 'env={{json .Config.Env}} cmd={{json .Config.Cmd}} entrypoint={{json .Config.Entrypoint}}' \
  TEN_IMAGE
```

**Bước 2 — Xác định khi nào biến phải thay:** builder trong `COPY/WORKDIR`, shell trong `RUN` khi build, hay shell/ứng dụng trong `CMD/ENTRYPOINT` lúc container start. Kiểm tra `ARG`, `ENV` và `docker run -e` ở đúng giai đoạn.

**Bước 3 — Chạy test tối thiểu, quan sát argument thực tế:** dùng image thử nghiệm đơn giản (như Alpine) để in biến hoặc log command; tránh sửa đồng thời cả Dockerfile, Compose và entrypoint vì sẽ khó xác định nguyên nhân.

Nếu thay Dockerfile nhưng chạy container cũ, hãy build lại image và tạo container mới. `docker restart` không tự thay image/config của container đã tạo.

## 13. Thực hành thiết kế và câu hỏi tự kiểm tra

### Bài A — Dự đoán kết quả biến

Cho Dockerfile:

```dockerfile
FROM alpine:3.21
ARG LABEL=from-build
ENV COLOR=blue

RUN echo "$LABEL" > /label.txt
CMD ["sh", "-c", "echo \"COLOR=$COLOR\"; cat /label.txt"]
```

Hỏi: Nếu build với `--build-arg LABEL=ci` và chạy với `-e COLOR=red`, output sẽ là gì? Nếu thay CMD bằng `["echo","COLOR=$COLOR"]`, kết quả khác thế nào? Giải thích ai đang mở rộng từng biến.

### Bài B — Sửa lỗi tín hiệu

Một Dockerfile chạy API dùng:

```dockerfile
ENTRYPOINT java -jar /app/app.jar
CMD --server.port=8080
```

Hãy nêu hai rủi ro: tiến trình PID 1/forward SIGTERM và cách truyền tham số CMD. Viết lại thành:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--server.port=8080"]
```

Giải thích vì sao hai mảng JSON thường dễ quản lý hơn cho một service chạy lâu dài.

### Bài C — Builder replacement và phạm vi

Cho Dockerfile:

```dockerfile
ARG BASE=alpine:3.21
FROM ${BASE}
ENV OUT=/opt/results
WORKDIR ${OUT}
RUN echo hello > message.txt
```

Hỏi: Những giá trị nào được builder thay ngay khi build? Nếu sau đó chạy container với `-e OUT=/tmp`, file `message.txt` có tự chuyển từ `/opt/results` sang `/tmp` không? Vì sao?

### Câu hỏi ôn tập

1. Shell form và exec form khác nhau ở cách viết và cách thực thi thế nào?
2. `RUN`, `CMD`, `ENTRYPOINT` diễn ra ở giai đoạn nào trong vòng đời image/container?
3. Vì sao `RUN ["echo","$HOME"]` thường in chuỗi literal thay vì giá trị biến?
4. Làm sao dùng exec form nhưng vẫn yêu cầu shell expansion một cách chủ động?
5. `ARG` khác `ENV` ở phạm vi và ảnh hưởng đến runtime thế nào?
6. Vì sao `RUN export FOO=bar` không giống `ENV FOO=bar`?
7. Trong hai chỉ thị `ENV COLOR=blue` và `ENV COLOR=green OLD=$COLOR`, OLD sẽ nhận giá trị nào? Vì sao?
8. Vì sao ARG khai báo trước FROM đôi khi cần khai báo lại trong stage?
9. Khi dùng `CMD` dưới exec-form ENTRYPOINT, arguments của `docker run IMAGE ...` tác động thế nào?
10. Vì sao shell-form ENTRYPOINT có thể khiến ứng dụng nhận SIGTERM không đúng?
11. Dùng `SHELL ["/bin/bash", ...]` có khiến exec-form CMD tự mở rộng biến không?
12. Vì sao JSON exec form cần escape backslash và dấu nháy kép?
13. Vì sao `ENV API_TOKEN=...` không phải cách lưu secret an toàn?
14. Khi một biến không được mở rộng, bạn sẽ kiểm tra Dockerfile parser, build shell và runtime shell theo thứ tự nào?

**Bài vận dụng:** Chọn một Dockerfile ứng dụng đang học (Java, Node.js hoặc Python). Viết lại `CMD`/`ENTRYPOINT` bằng exec form, giải thích từng tham số, dùng `ARG` cho một lựa chọn chỉ có ý nghĩa tại build và `ENV` cho một giá trị mặc định runtime. Xác minh bằng `docker image inspect` và thử ghi đè giá trị với `docker run -e`. Ghi lại cách ứng dụng nhận stop signal và kế hoạch bảo đảm không lộ secret.

**Ghi nhớ:** **Shell form** có shell diễn giải cú pháp, biến và toán tử; **exec form** truyền executable/arguments trực tiếp và không tự thực hiện shell expansion. `RUN` thực thi khi build, còn `CMD`/`ENTRYPOINT` có hiệu lực lúc container start. Một số chỉ thị như `WORKDIR`/`COPY` được **builder** mở rộng biến trước khi chạy; `ARG` phục vụ build và `ENV` có thể tồn tại ở runtime. Hiểu đúng tầng xử lý giúp Dockerfile có kết quả dự đoán được, startup rõ ràng và shutdown an toàn.

