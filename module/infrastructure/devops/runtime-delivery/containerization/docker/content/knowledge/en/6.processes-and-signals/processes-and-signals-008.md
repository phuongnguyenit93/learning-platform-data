# Một container, tiến trình chính và các tiến trình hỗ trợ

## 1. Mục tiêu và bối cảnh

Một container Docker **không có nghĩa chỉ có một tiến trình**. Bên trong cùng một container có thể có tiến trình chính, các worker, tiến trình con, chương trình được khởi chạy tạm thời bằng `docker exec` và đôi khi một tiến trình init rất nhỏ. Điều quan trọng là Docker theo dõi vòng đời của tiến trình khởi đầu của container, trong khi một lỗi ở tiến trình hỗ trợ chưa chắc làm container kết thúc.

Bài thuộc chương **Tiến trình và tín hiệu** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**. Hiểu mô hình tiến trình giúp cấu hình Dockerfile và Compose đúng cách, kiểm soát tài nguyên, vận hành các dịch vụ có worker, xử lý tín hiệu khi dừng/triển khai lại container và tìm nguyên nhân khi ứng dụng lỗi nhưng Docker vẫn hiển thị `running`.

Sau bài học, bạn có thể:

- Giải thích ý nghĩa của **tiến trình chính**, **PID 1**, **tiến trình con**, **tiến trình hỗ trợ** và sự khác nhau giữa PID trong container với PID trên host.
- Phân biệt `CMD`, `ENTRYPOINT`, dạng `exec` và dạng `shell` trong Dockerfile, đặc biệt tác động tới việc nhận tín hiệu.
- Mô tả thời điểm container kết thúc, cách `docker exec` tạo tiến trình bổ sung và giới hạn của restart policy.
- Biết khi nào cần xử lý tín hiệu, `wait`, thu dọn zombie hoặc bật `--init` / `init: true`.
- Dùng Docker CLI và Compose để quan sát các tiến trình, gửi tín hiệu và kiểm tra shutdown theo cách có thể lặp lại.

## 2. Container là môi trường thực thi cho tiến trình

Docker khởi tạo container từ image cùng cấu hình runtime, rồi yêu cầu runtime tạo tiến trình trong môi trường được cách ly. Trên Linux, các cơ chế quan trọng bao gồm:

- **PID namespace:** giới hạn góc nhìn về tiến trình và ánh xạ PID riêng trong container.
- **Mount namespace và filesystem:** cung cấp cây thư mục được gắn từ image, lớp ghi container và các mount.
- **Network namespace:** cung cấp giao diện mạng, địa chỉ, routing và không gian cổng theo cấu hình.
- **Cgroups:** theo dõi hoặc giới hạn tài nguyên như CPU, bộ nhớ và số lượng process/task theo các khả năng hỗ trợ.
- **User namespace, capabilities, seccomp và các cơ chế bảo mật khác:** thay đổi quyền và hành vi hệ thống tùy cấu hình.

Container dùng chung kernel của môi trường Linux chạy Docker Engine; nó không mang theo một kernel riêng như máy ảo đầy đủ. Trên Docker Desktop cho macOS/Windows, Linux containers thường chạy trong môi trường Linux được quản lý. Các ví dụ PID, tín hiệu POSIX và `/proc` trong bài hướng tới **Linux containers**; Windows containers có cơ chế riêng, không nên áp dụng nguyên xi.

Một image có thể tạo nhiều container; mỗi container có môi trường tiến trình và trạng thái riêng. Một container có thể chứa nhiều tiến trình, nhưng phần mềm nên có **một trách nhiệm vận hành rõ ràng** để dễ giám sát, khởi động lại và quản lý log.

### 2.1 Sơ đồ tiến trình trong một container

```mermaid
flowchart TB
    D["Docker daemon / container runtime"] --> P1
    subgraph NS["Container: PID namespace + cgroups"]
        P1["PID 1: tiến trình khởi đầu của container"]
        P1 --> W1["Worker A"]
        P1 --> W2["Worker B"]
        P1 --> H["Tiến trình hỗ trợ"]
        E["Tiến trình phát sinh từ docker exec"]
    end
    CLI["Docker CLI: run, top, exec, stop"] --> D
    K["Linux kernel"] --- NS
```

Sơ đồ minh họa một tiến trình chính tự tạo các tiến trình con; tiến trình khởi chạy qua `docker exec` có thể nằm trong cùng namespace mà **không nhất thiết là con trực tiếp** của tiến trình ứng dụng PID 1. Quan hệ cha–con thực tế cần xem bằng công cụ kiểm tra PID/PPID.

Không phải mọi container đều có cấu trúc như sơ đồ. Một ứng dụng đơn giản có thể chỉ chạy một tiến trình, trong khi Nginx có master và worker, hoặc một máy chủ ứng dụng có thể tạo nhiều tiến trình và luồng (threads). Luồng không đồng nhất với process, và cgroups/PID limits có thể tính các task theo cơ chế của kernel.

## 3. Tiến trình chính là gì, PID 1 quan trọng ra sao?

### 3.1 Tiến trình khởi đầu quyết định vòng đời container

Docker chạy lệnh được xác định bởi image và cấu hình khi tạo container. Trong một Linux container dùng PID namespace riêng, tiến trình đầu tiên được đánh số **PID 1 trong namespace đó**.

Ở mô hình thông thường:

1. Docker yêu cầu runtime khởi tạo tiến trình theo `ENTRYPOINT`/`CMD` hoặc lệnh được ghi đè khi `docker run`.
2. Tiến trình bắt đầu chạy; Docker coi container đang `running` khi khởi tạo thành công.
3. Tiến trình chính có thể tạo tiến trình con: worker, tác vụ giám sát, shell helper hoặc chương trình được fork/exec.
4. Khi tiến trình khởi đầu kết thúc, vòng đời thực thi của container kết thúc. Trong PID namespace Linux riêng, việc namespace init (PID 1) thoát cũng làm các tiến trình còn lại trong namespace bị kết thúc.
5. Docker ghi nhận trạng thái/exit code của container, rồi có thể áp dụng **restart policy** nếu được cấu hình và đáp ứng điều kiện.

Vì vậy, chỉ giữ một shell hoặc process supervisor sống, trong khi ứng dụng thật đã chết, có thể khiến Docker hiển thị container `running`. Docker không tự biết dịch vụ còn phục vụ request tốt hay không.

### 3.2 PID trong container có thể khác PID trên host

Một tiến trình có thể được hiển thị là PID 1 **bên trong** container nhưng mang PID khác khi xem từ **host**. Ví dụ:

```bash
docker exec demo ps
docker top demo
```

`docker exec ... ps` chạy công cụ bên trong namespace của container nên thường hiện PID theo góc nhìn của container. `docker top` truy vấn tiến trình container qua Docker daemon và thường hiển thị PID theo góc nhìn host trên Linux, tùy nền tảng và cách hiển thị. Hai bảng có thể dùng số PID khác nhau nhưng mô tả cùng một tiến trình.

Không mặc định lúc nào “tiến trình ứng dụng là PID 1”. Nếu dùng `--init`, một init nhỏ sẽ giữ PID 1 và ứng dụng là tiến trình con. Nếu cấu hình chia sẻ PID namespace như `--pid=host` hoặc `--pid=container:<tên>`, cách ánh xạ và phạm vi nhìn thấy tiến trình thay đổi; đây là cấu hình đặc biệt cần đánh giá quyền truy cập và mức cách ly.

### 3.3 PID 1 có trách nhiệm đặc biệt

Trong một PID namespace Linux riêng, PID 1 có những đặc tính không hoàn toàn giống tiến trình thông thường:

- **Tín hiệu:** các tín hiệu có hành động mặc định là kết thúc có thể bị bỏ qua đối với PID 1 khi tiến trình không cài signal handler. Vì vậy, ứng dụng ở PID 1 cần xử lý `SIGTERM`/`SIGINT` có chủ đích, hoặc dùng init có khả năng chuyển tín hiệu.
- **Thu dọn tiến trình con:** các tiến trình con kết thúc cần được tiến trình cha gọi `wait` để thu thập trạng thái, tránh zombie. PID 1 còn có thể nhận các tiến trình mồ côi khi cha của chúng thoát, trừ khi có subreaper phù hợp.
- **Vòng đời:** việc PID 1 thoát có ý nghĩa đặc biệt với container. Không nên để tiến trình chính thoát trong khi chỉ còn các tiến trình hỗ trợ đang chạy.

Tính năng `--init` của Docker và các init gọn nhẹ như Tini xử lý việc chuyển tiếp tín hiệu và thu dọn tiến trình con, nhưng không tự sửa lỗi nghiệp vụ của ứng dụng.

## 4. `ENTRYPOINT`, `CMD` và hình thức khởi chạy

### 4.1 Ai là tiến trình chính khi chạy một image?

Dockerfile định nghĩa lệnh mặc định:

```dockerfile
FROM alpine:3.21
CMD ["sleep", "300"]
```

Khi dùng:

```bash
docker run --name proc-main-008 alpine:3.21 sleep 300
```

Phần `sleep 300` ở cuối lệnh `docker run` ghi đè `CMD` mặc định của image Alpine. Trong ví dụ đơn giản không có init hoặc wrapper và dùng PID namespace riêng, `sleep` là tiến trình chính của container.

Khi image có cả `ENTRYPOINT` và `CMD`, `ENTRYPOINT` thường mô tả chương trình sẽ chạy, còn `CMD` cung cấp tham số mặc định (theo cách dùng exec form). Các đối số được truyền khi `docker run image ...` thường ghi đè phần `CMD`; `--entrypoint` là cơ chế thay entrypoint nếu thật sự cần.

### 4.2 Exec form và shell form

Hai dạng Dockerfile này có hệ quả khác nhau:

```dockerfile
# Exec form: tiến trình chương trình được chạy trực tiếp
CMD ["node", "server.js"]

# Shell form: thường được thực thi qua /bin/sh -c trên Linux
CMD node server.js
```

Đây là hai **phương án thay thế**, không nên đặt hai `CMD` như trên trong Dockerfile thật vì Docker chỉ dùng `CMD` cuối cùng. Cùng một nguyên tắc áp dụng cho `ENTRYPOINT`.

Ở **exec form**, runtime chạy chương trình được nêu trực tiếp; trong cấu hình không bật init và không chia sẻ PID namespace, chương trình thường là PID 1. Điều này giúp Docker gửi tín hiệu dừng tới chính chương trình và tránh một lớp shell không cần thiết.

Ở **shell form**, shell thường trở thành tiến trình khởi đầu và chạy ứng dụng như tiến trình con; Docker gửi tín hiệu tới tiến trình khởi đầu. Tùy shell, cách tối ưu hóa thực thi và script cụ thể, tín hiệu có thể không được chuyển tới ứng dụng đúng cách. Không dựa vào giả định rằng mọi shell tự chuyển tiếp mọi tín hiệu.

**Ưu tiên exec form** cho tiến trình chính của ứng dụng khi không cần xử lý cú pháp shell. Nếu cần một entrypoint script để chuẩn bị môi trường, nên bàn giao quyền kiểm soát tiến trình bằng `exec`.

### 4.3 Entrypoint script với `exec`

Ví dụ tệp `entrypoint.sh`:

```sh
#!/bin/sh
set -eu

echo "Kiểm tra cấu hình trước khi chạy ứng dụng"
# Có thể bổ sung thao tác kiểm tra hợp lệ, không ghi secrets ra log.
exec "$@"
```

Dockerfile minh họa một ứng dụng Node.js có sẵn file `server.js`:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY --chown=node:node server.js ./
COPY --chmod=755 entrypoint.sh /usr/local/bin/entrypoint.sh
USER node
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["node", "server.js"]
```

Với cấu hình này, script chuẩn bị ban đầu chạy trước. Lệnh `exec "$@"` **thay thế tiến trình shell** bằng `node server.js`, giúp ứng dụng trở thành tiến trình chính khi không dùng `--init`. Script không tiếp tục chạy đồng thời như một process manager.

Dockerfile minh họa yêu cầu Docker Engine/BuildKit hỗ trợ `COPY --chmod` và source có đủ hai tệp. Giá trị tag ở ví dụ có thể cần thay bằng base image đã được tổ chức xác thực, ghim digest và kiểm tra bảo mật khi đưa vào sản xuất. Không cần tạo các tệp thực tế để hiểu quy tắc tiến trình.

Khi một wrapper cần chạy nhiều tiến trình song song, chỉ `exec` ở cuối không đủ: wrapper hoặc init/supervisor phải xử lý tín hiệu, kết thúc, thu dọn tiến trình và trạng thái lỗi của **tất cả** tiến trình liên quan.

## 5. Tiến trình hỗ trợ có thể được sinh theo những cách nào?

| Nguồn sinh tiến trình | Ví dụ | Ai quản lý trực tiếp? | Lưu ý vòng đời |
| --- | --- | --- | --- |
| Ứng dụng tự tạo worker | Nginx master sinh worker | Ứng dụng/tiến trình cha | Worker lỗi có thể được ứng dụng tạo lại; Docker chỉ thấy trạng thái container |
| Script khởi chạy tác vụ con | Shell chạy một daemon rồi `wait` | Shell hoặc supervisor | Cần chuyển tiếp tín hiệu và gọi `wait` |
| Tiến trình init nhỏ | Docker `--init` | Init nhận tín hiệu và quản lý con | Init không phải healthcheck hay orchestrator |
| `docker exec` | Thực hiện `ps`, shell chẩn đoán hoặc lệnh bảo trì | Docker runtime và chính lệnh được exec | Lệnh bổ sung không thay thế ENTRYPOINT/CMD; không giữ container sống nếu tiến trình khởi đầu thoát |
| Runtime/healthcheck | Lệnh healthcheck định kỳ nếu cấu hình | Docker Engine và chương trình kiểm tra | Kết quả healthy/unhealthy riêng, không mặc nhiên làm container restart |

### 5.1 Tiến trình con và tiến trình độc lập trong cùng namespace

Ứng dụng có thể dùng fork/exec hoặc thư viện tương ứng để tạo tiến trình con. Những tiến trình này thường cùng chia sẻ namespace và cùng nhóm giới hạn tài nguyên của container, nhưng chúng có PID riêng. Khi một worker thoát, chính ứng dụng hoặc supervisor phải phát hiện và xử lý; Docker không áp dụng restart policy riêng cho từng worker.

Một tiến trình được khởi chạy bằng `docker exec` là **tiến trình bổ sung** trong container đã chạy. Nó chia sẻ phần lớn môi trường runtime của container (namespace, filesystem, giới hạn), nhưng lệnh exec có tiến trình và exit status riêng; nó không trở thành CMD/ENTRYPOINT mới.

```bash
docker exec -it my-container sh
docker exec my-container ps
```

Lệnh thứ nhất mở shell tương tác nếu image có `sh` và terminal hỗ trợ TTY. Thoát shell này thường **không làm container dừng** nếu tiến trình khởi đầu vẫn chạy. Ngược lại, nếu tiến trình khởi đầu đã kết thúc thì Docker không thể giữ container chạy chỉ nhờ shell được exec.

### 5.2 Có cần một process supervisor trong container?

Mô hình phổ biến là **mỗi container có một trách nhiệm dịch vụ chính**, nhưng trách nhiệm đó có thể cần nhiều tiến trình; ví dụ Nginx master quản lý worker. Nếu ứng dụng đã quản lý các tiến trình con, không nhất thiết phải thêm một supervisor riêng.

Khi buộc phải chạy nhiều ứng dụng độc lập trong cùng một container, một supervisor có thể quản lý việc khởi động, dừng, tín hiệu và báo lỗi; đổi lại, shutdown, log, tài nguyên và trạng thái sống sẽ phức tạp hơn. Một hướng khác là chia ứng dụng thành nhiều container/dịch vụ rồi dùng Compose hoặc orchestrator để quản lý quan hệ kết nối. Chọn mô hình dựa trên ranh giới trách nhiệm và nhu cầu triển khai, không dựa trên câu khẩu quyết “một container chỉ được có một process”.

## 6. Zombie, orphan và vai trò của init

### 6.1 Zombie hình thành như thế nào?

Khi một tiến trình con kết thúc, kernel giữ lại một mục trạng thái ngắn gọn để tiến trình cha đọc bằng `wait` hoặc API tương đương. Nếu cha không thu thập trạng thái, tiến trình con có thể còn hiện dưới dạng **zombie** (đã ngừng thực thi nhưng chưa được reap).

Zombie thường **không tiếp tục tiêu thụ CPU như một process đang chạy**, nhưng có thể chiếm các mục quản lý process/PID. Tích tụ nhiều zombie có thể gây vấn đề về tài nguyên và làm các công cụ quan sát khó hiểu.

Quy trình thông thường:

```text
Process cha tạo process con
           |
Process con kết thúc
           |
Kernel giữ exit status
           |
Cha gọi wait()/waitpid()
           |
Trạng thái được thu thập, zombie biến mất
```

Nếu cha kết thúc trước con, tiến trình con còn sống có thể được nhận nuôi bởi PID 1 hoặc một process được thiết lập làm subreaper trong namespace, tùy môi trường. Khi dùng một shell làm PID 1 mà shell không có hành vi thu dọn phù hợp, các tác vụ con có thể tích lũy zombie.

### 6.2 `--init` và `init: true` làm gì?

Docker có tùy chọn thêm init gọn nhẹ làm tiến trình đầu tiên:

```bash
docker run --rm --init alpine:3.21 sleep 3
```

Trong chế độ này, một tiến trình init nhỏ (thường là Docker init dựa trên Tini trong Docker Engine) giữ PID 1 và chạy chương trình `sleep` như tiến trình con. Init có thể:

- Nhận tín hiệu từ runtime, chuyển tiếp tín hiệu tới tiến trình ứng dụng được quản lý.
- Thu thập trạng thái những tiến trình con được nhận nuôi, giảm nguy cơ zombie tích tụ.
- Kết thúc khi tiến trình ứng dụng chính của nó kết thúc, duy trì vòng đời container nhất quán.

Trong Compose, tùy chọn tương ứng có thể là:

```yaml
services:
  worker:
    image: alpine:3.21
    init: true
    command: ["sleep", "300"]
```

`--init` **không thay thế** cơ chế xử lý lỗi của ứng dụng và không tự bảo đảm mọi child process được dừng hoàn hảo nếu ứng dụng tạo nhiều cây tiến trình phức tạp. Nếu chương trình có nhiều worker, cần thiết kế tín hiệu và cleanup ở ứng dụng/supervisor phù hợp.

## 7. Docker gửi tín hiệu như thế nào?

### 7.1 `docker stop`: yêu cầu dừng có kiểm soát

Khi dùng `docker stop`, Docker gửi tín hiệu dừng được cấu hình tới tiến trình khởi đầu của container, rồi chờ thời hạn grace period. Trên Linux, tín hiệu mặc định thường là **SIGTERM**; nếu vẫn chưa dừng khi hết thời hạn, Docker có thể gửi **SIGKILL** để cưỡng bức kết thúc.

```bash
docker stop --time 20 my-container
```

Ví dụ chờ tối đa 20 giây trước khi có thể cưỡng bức dừng. Mặc định thường là **10 giây với Linux containers**, trong khi Windows containers có hành vi/thời hạn mặc định riêng. Tùy cấu hình image, Dockerfile `STOPSIGNAL`, `--stop-signal` hoặc công cụ điều phối, tín hiệu dừng ban đầu có thể khác SIGTERM.

**SIGTERM** là yêu cầu chấm dứt có thể được ứng dụng bắt để shutdown sạch. **SIGKILL** không thể bị chặn hoặc xử lý theo cách tương tự; khi bị kill, ứng dụng có thể không kịp ghi checkpoint, đóng transaction hoặc giải phóng tài nguyên theo quy trình riêng.

### 7.2 `docker kill`, `docker restart` và tín hiệu

```bash
docker kill --signal=SIGTERM my-container
docker kill --signal=SIGKILL my-container
docker restart --time 20 my-container
```

Các dòng trên minh họa **những lựa chọn thay thế**, không phải một chuỗi lệnh nên chạy liên tiếp trên môi trường thật:

- `docker kill` mặc định dùng SIGKILL; với `--signal=SIGTERM` nó gửi tín hiệu được chỉ định thay vì cưỡng bức ngay.
- `docker restart` dừng container rồi khởi động lại, có tính đến tín hiệu/thời gian chờ tương ứng.
- Gửi SIGTERM không bảo đảm chương trình dừng nếu không có handler phù hợp hoặc nếu tiến trình chính không chuyển tiếp tín hiệu tới worker.

Khi gửi tín hiệu bằng `docker kill --signal`, hành vi khác với việc dùng `docker stop` có grace period mặc định. Không dùng `docker kill` để thay thế quy trình graceful shutdown khi cần bảo toàn giao dịch.

### 7.3 Graceful shutdown của ứng dụng

Một ứng dụng dịch vụ nên xử lý SIGTERM theo trình tự:

1. Nhận tín hiệu và thông báo trạng thái đang dừng; sẵn sàng loại khỏi luồng request mới nếu kiến trúc hỗ trợ.
2. Ngừng nhận công việc mới, dừng listener hoặc thay đổi readiness.
3. Cho phép các request hoặc tác vụ đang xử lý hoàn tất trong giới hạn thời gian.
4. Đóng connection pool, flush dữ liệu/log theo khả năng, xác nhận message đúng thời điểm.
5. Kết thúc tiến trình với exit code phản ánh kết quả shutdown.

Ví dụ Node.js giản lược để minh họa signal handler:

```javascript
const http = require('node:http');

const server = http.createServer((_req, res) => {
  res.writeHead(200, { 'content-type': 'text/plain' });
  res.end('ok\n');
});

server.listen(8080, '0.0.0.0');

function shutdown() {
  const timeout = setTimeout(() => process.exit(1), 15000);
  timeout.unref();
  server.close(() => {
    clearTimeout(timeout);
    process.exit(0);
  });
}

process.once('SIGTERM', shutdown);
process.once('SIGINT', shutdown);
```

Đây là ví dụ tối giản; ứng dụng thật còn phải quản lý request dài, database, queue, nhiều listener và trạng thái đóng lặp. Khi cấu hình `stop_grace_period` hoặc `--stop-timeout`, thời hạn Docker cho phép cần đủ cho ứng dụng thu dọn. Node.js trên Linux cần thực sự nhận được SIGTERM qua ENTRYPOINT, PID 1 hoặc init.

### 7.4 Cấu hình stop trong Dockerfile và Compose

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY --chown=node:node server.js ./
USER node
STOPSIGNAL SIGTERM
CMD ["node", "server.js"]
```

```yaml
services:
  api:
    build: .
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 20s
    restart: unless-stopped
```

Ví dụ Compose là một mô hình triển khai riêng; nó cần Dockerfile và source thích hợp ở thư mục dự án để chạy được. `init: true` thêm init nhỏ, còn `stop_grace_period` cho ứng dụng cơ hội shutdown trước khi Docker cưỡng bức dừng. `restart: unless-stopped` xử lý vòng đời container sau khi kết thúc theo chính sách, **không thay thế** việc ứng dụng xử lý SIGTERM.

## 8. Quan sát tiến trình, tín hiệu và tài nguyên

### 8.1 Bộ lệnh cần biết

| Lệnh | Đối tượng quan sát | Giới hạn cần nhớ |
| --- | --- | --- |
| `docker ps -a` | Container running, exited và trạng thái khác | Thể hiện trạng thái container, không liệt kê mọi worker nội bộ |
| `docker top <container>` | Tiến trình của container theo Engine | PID và định dạng phụ thuộc host/nền tảng |
| `docker exec <container> ps` | Danh sách tiến trình theo góc nhìn container | Cần container đang chạy và image có lệnh `ps` |
| `docker inspect <container>` | Metadata: entrypoint, args, PID host, exit code, health, mounts | Không nên chia sẻ ENV/secrets trong output |
| `docker logs <container>` | Log do logging driver thu thập | Không đảm bảo chứa stdout/stderr của mọi process được `docker exec` tạo ra |
| `docker stats <container>` | Số liệu CPU, bộ nhớ, mạng, PIDs tại thời điểm đo | Không thay thế metric lịch sử hoặc tracing lỗi |
| `docker events` | Sự kiện vòng đời container và tài nguyên | Cần lọc/giới hạn thời gian để tránh lượng dữ liệu lớn |
| `docker kill --signal=...` | Gửi tín hiệu tới tiến trình khởi đầu của container | Phải biết ứng dụng có xử lý tín hiệu và mục tiêu thực sự |

Các lệnh quan sát thường dựa vào daemon đang chọn qua Docker context. Nếu CLI trỏ tới Engine từ xa, các PID và số liệu thuộc host/Engine từ xa.

### 8.2 Kiểm tra tiến trình chính và container state

```bash
docker inspect --format '{{.Path}} {{json .Args}}' my-container
docker inspect --format '{{.State.Status}} {{.State.Pid}} {{.State.ExitCode}} {{.State.OOMKilled}}' my-container
docker top my-container
```

- `Path` và `Args` chỉ ra chương trình/đối số ở cấu hình khởi chạy do Engine ghi nhận.
- `State.Pid` thường là PID của tiến trình khởi đầu theo góc nhìn **host** trong Linux Engine; nó không nhất thiết bằng PID hiển thị bên trong namespace.
- `State.ExitCode` có ý nghĩa khi tiến trình/container đã kết thúc; `OOMKilled` là dấu hiệu cần xem khi nghi ngờ bị kill do bộ nhớ.
- Exit code `137` thường gắn với SIGKILL, nhưng không phải mọi `137` đều do OOM; cần đối chiếu `OOMKilled`, log và event.

### 8.3 Giới hạn tài nguyên áp dụng cho nhóm tiến trình

Trên Linux, cgroups thường áp dụng cho tập các tiến trình của container, không chỉ PID 1. Ví dụ:

```bash
docker run --rm --memory 256m --cpus 1 --pids-limit 128 alpine:3.21 sleep 30
```

Lệnh này minh họa các giới hạn theo cơ chế được Engine/kernel hỗ trợ. Nếu ứng dụng tạo nhiều worker hoặc luồng, tổng mức dùng tài nguyên vẫn có thể vượt giới hạn container và làm tiến trình bị kill hoặc không thể tạo thêm process/task.

- `--memory` giới hạn bộ nhớ theo cgroup, không tương đương bộ nhớ dành riêng cố định cho từng worker.
- `--cpus` quy định ngân sách CPU tương đối (ví dụ 1 CPU) theo cơ chế thực thi của runtime, không buộc chương trình chỉ có một thread.
- `--pids-limit` giúp hạn chế số lượng task/process, hữu ích nếu ứng dụng vô tình fork quá nhiều; giới hạn cụ thể phụ thuộc runtime/kernel.

Một process con chết vì OOM hoặc lỗi riêng có thể không làm PID 1 thoát ngay. Quan sát cả trạng thái ứng dụng và số liệu của toàn container trước khi quyết định đổi memory limit hoặc restart policy.

### 8.4 Healthcheck và restart policy không giám sát từng worker

Nếu tiến trình chính còn sống nhưng worker quan trọng đã chết, Docker có thể vẫn hiển thị `running`. Healthcheck tốt có thể phát hiện ứng dụng không phục vụ được, đánh dấu `unhealthy`; tuy nhiên Docker Engine độc lập **không tự restart container chỉ vì healthcheck chuyển sang unhealthy**.

Restart policy như `on-failure`, `always` và `unless-stopped` dựa trên điều kiện vòng đời container, không tự động áp dụng cho mọi child process. Nếu cần giám sát và tự phục hồi worker riêng lẻ, ứng dụng/supervisor hoặc nền tảng điều phối phải có cơ chế phù hợp.

## 9. Thực hành: PID 1, tiến trình bổ sung và dừng container

**Điều kiện:** Docker Engine thử nghiệm đang hoạt động, CLI có quyền sử dụng Engine, có thể pull `alpine:3.21` nếu cần. Các lệnh tương thích với terminal thông thường và dùng syntax CLI; ví dụ về PID tập trung vào Linux containers.

### Bước 1 — Xác minh Engine đang chọn

```bash
docker context show
docker version
```

Hãy xác định Engine trước khi tạo container. Nếu CLI đang dùng Docker context từ xa, container thí nghiệm sẽ xuất hiện trên **Engine từ xa**, không mặc nhiên nằm trên laptop.

### Bước 2 — Tạo container với tiến trình chính đơn giản

```bash
docker run -d --name proc-lab-008 alpine:3.21 sleep 300
docker ps --filter name=proc-lab-008
docker top proc-lab-008
docker exec proc-lab-008 ps
```

Quan sát:

- `docker run -d` tạo và khởi chạy container ở chế độ nền; `sleep 300` là tiến trình chính theo cấu hình lệnh.
- `docker top` hiển thị danh sách tiến trình container qua Engine.
- `docker exec proc-lab-008 ps` thực thi công cụ `ps` bên trong container. Trong PID namespace riêng, tiến trình `sleep` thường có PID 1, còn `ps` được thực thi tạm thời có PID khác.

Nếu `ps` không có trong image, cần dùng image hoặc công cụ chẩn đoán có sẵn; Alpine thường có phiên bản `ps` từ BusyBox. Kết quả PID có thể khác nhau khi bật init hoặc chia sẻ PID namespace.

### Bước 3 — Tạo một tiến trình hỗ trợ qua `docker exec`

```bash
docker exec -d proc-lab-008 sleep 60
docker top proc-lab-008
docker exec proc-lab-008 ps
```

Lúc này thường có hai tiến trình `sleep` (300 giây và 60 giây) cùng process `ps` ngắn hạn mỗi khi quan sát. Tiến trình `sleep 60` được tạo thêm **không thay thế** tiến trình chính. Nó cũng không làm container tồn tại độc lập nếu tiến trình khởi đầu kết thúc.

Để tránh nhầm lẫn, phân biệt **tiến trình con được ứng dụng tự tạo** và **tiến trình exec thêm vào container**; chúng cùng chia sẻ môi trường container nhưng không bắt buộc có chung quan hệ parent trực tiếp.

### Bước 4 — Dừng container và xem kết quả

```bash
docker stop --time 5 proc-lab-008
docker ps -a --filter name=proc-lab-008
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' proc-lab-008
```

Lệnh stop gửi tín hiệu dừng tới tiến trình khởi đầu; nếu tiến trình không phản hồi theo cách Docker yêu cầu trong 5 giây, Docker có thể cưỡng bức dừng. Vì một chương trình làm PID 1 trong Linux có thể bỏ qua tín hiệu mặc định nếu không cài handler, kết quả exit code **không nên được suy đoán chỉ từ việc dùng `sleep`**.

Container đã dừng không cho phép `docker exec` mới; dừng tiến trình khởi đầu cũng kết thúc các tiến trình còn lại trong PID namespace riêng.

### Bước 5 — So sánh với `--init`

```bash
docker run -d --init --name proc-init-008 alpine:3.21 sleep 300
docker exec proc-init-008 ps
docker top proc-init-008
```

Ở container này, init gọn nhẹ chiếm PID 1 và tiến trình `sleep` thường là con của init. Nhờ chuyển tiếp tín hiệu, init có thể hỗ trợ ứng dụng nhận tín hiệu và reaping khi phù hợp.

Kết thúc bài thử:

```bash
docker stop --time 5 proc-init-008
docker rm proc-lab-008 proc-init-008
```

Nếu một lệnh trước đó bị lỗi khiến container không được tạo hoặc đã bị xóa, lệnh cleanup có thể báo “No such container”; hãy kiểm tra bằng `docker ps -a` rồi chỉ xóa những đối tượng thí nghiệm còn tồn tại. Các image đã pull không bị xóa bởi `docker rm`.

### Bước 6 — Dự đoán trước khi chạy lại

1. Nếu PID 1 kết thúc nhưng một worker vẫn còn chạy, Docker sẽ còn giữ container `running` không? Với PID namespace riêng thông thường, **không**; vòng đời container kết thúc và các tiến trình còn lại bị kết thúc.
2. Nếu `docker exec -it proc-lab-008 sh` rồi thoát shell, container có dừng không? **Không**, nếu PID 1 vẫn chạy.
3. Nếu dùng `--init`, ứng dụng vẫn là PID 1 không? **Không**; init giữ PID 1 và ứng dụng thường là tiến trình con.
4. Nếu container `running` nhưng một worker chết, Docker restart policy có tự phục hồi worker đó không? **Không**; ứng dụng/supervisor hoặc điều phối phải thực hiện.

## 10. Khi nào nên tách các tiến trình hỗ trợ ra container riêng?

| Cách tổ chức | Ví dụ | Lợi ích | Đánh đổi |
| --- | --- | --- | --- |
| Một process chính tự quản lý worker con | Nginx master/worker, một server tạo worker subprocess | Đúng cách thiết kế của ứng dụng, dễ đóng gói | Phải giám sát worker và xử lý SIGTERM/reaping |
| Một container dùng init gọn nhẹ | Ứng dụng fork subprocess hoặc chạy qua wrapper | Chuyển tín hiệu và thu dọn orphan/zombie | Không tự xử lý lỗi nghiệp vụ hay health |
| Một container có supervisor quản lý nhiều process | Hệ thống cũ buộc chạy nhiều chương trình gắn chặt | Có thể triển khai nguyên khối | Dễ khó quản lý log, trạng thái lỗi và lifecycle từng chương trình |
| Nhiều container cho nhiều vai trò | API, background worker, scheduler | Triển khai, quan sát, giới hạn tài nguyên và phục hồi độc lập | Cần network, volume, Compose/orchestrator và quản lý dependency |

Chẳng hạn, hệ thống có API phục vụ HTTP và worker đọc queue. Nếu chúng có chu kỳ triển khai, mức tải và yêu cầu phục hồi khác nhau, tách thành **hai container** thường giúp scale worker riêng, đặt memory limit riêng và xác định rõ container nào lỗi. Chúng vẫn có thể dùng chung image với hai command khác nhau nếu phù hợp, kết nối qua network và dùng hệ thống dữ liệu/queue bên ngoài.

Ngược lại, không nên tách Nginx worker thành container riêng nếu Nginx master đã tự quản lý worker đúng mục đích. Ranh giới tốt là **đơn vị vận hành và trách nhiệm**, không phải số lượng PID tuyệt đối.

## 11. Chẩn đoán lỗi tiến trình và tín hiệu

| Hiện tượng | Nguyên nhân cần xem | Cách kiểm tra/hành động |
| --- | --- | --- |
| Container `running` nhưng API không trả lời | Worker chết, ứng dụng treo, listener lỗi hoặc dependency hỏng | `docker top`, `docker exec ... ps`, healthcheck, log và kiểm tra cổng |
| `docker stop` mất lâu rồi container bị kill | PID 1 không xử lý SIGTERM, wrapper không chuyển tín hiệu hoặc cleanup quá thời gian | Xem Dockerfile ENTRYPOINT/CMD, thêm `exec`/signal handler, xem thời hạn shutdown |
| Container dừng khi script khởi chạy thoát | Script làm tiến trình chính, chỉ khởi chạy app ở nền rồi tự kết thúc | Để script dùng `exec` cho app chính hoặc `wait`/supervise thích hợp |
| Container còn chạy dù ứng dụng quan trọng đã chết | PID 1 là shell/supervisor vẫn sống, không phát hiện child failure | Làm tiến trình chính phản ánh trạng thái workload, healthcheck/alert phù hợp |
| Nhiều process trạng thái `Z` | Tiến trình cha không reap con đã thoát | Kiểm tra PID/PPID, xử lý `wait`, cân nhắc `--init` |
| `docker exec` không hoạt động | Container dừng hoặc image thiếu chương trình được exec | `docker ps -a`, kiểm tra command và quyền; không dựa vào exec để giữ container sống |
| `docker logs` thiếu output của lệnh chẩn đoán qua exec | Output của exec có luồng riêng, không tự gom vào log container trong mọi cấu hình | Xem trực tiếp output exec, hoặc thiết kế log ứng dụng qua stdout/stderr/driver |
| Exit code 137 | SIGKILL do OOM hoặc nguyên nhân khác | Xem `State.OOMKilled`, Docker events, tài nguyên và lịch sử giám sát |
| Không tạo thêm được process hoặc thread | PIDs limit, memory limit hoặc hạn chế OS | `docker stats`, inspect `PidsLimit`, kiểm tra cgroups và ứng dụng |
| Child process vẫn không được shutdown sạch | Parent không chuyển tín hiệu hoặc không chờ con kết thúc | Thêm signal handling, quản lý process group và `wait`; dùng init/supervisor phù hợp |

Có thể thu thập thông tin tổng quát bằng:

```bash
docker ps -a
docker inspect --format '{{.State.Status}} {{.State.Pid}} {{.State.ExitCode}} {{.State.OOMKilled}}' my-container
docker top my-container
docker logs --tail 100 my-container
docker stats --no-stream my-container
```

Nếu `my-container` đã dừng, một số lệnh như `docker top` hoặc `docker stats` có thể không còn trả dữ liệu tiến trình đang chạy; dùng `docker inspect` và hệ thống log/metric đã thu thập trước đó để phân tích.

## 12. Bảo mật và vận hành ổn định

Tổ chức tiến trình ảnh hưởng trực tiếp đến bảo mật và tính tin cậy:

- **Quyền của tiến trình:** sử dụng `USER` trong Dockerfile hoặc `--user` khi phù hợp, hạn chế Linux capabilities, dùng seccomp/AppArmor/SELinux theo môi trường. Tiến trình bổ sung qua `docker exec` có thể chạy với tài khoản được chỉ định riêng; không tùy tiện exec với quyền root để sửa dữ liệu sản xuất.
- **PID namespace:** giữ cách ly PID mặc định trừ khi có nhu cầu rõ ràng. Các tùy chọn chia sẻ PID namespace có thể mở rộng tầm nhìn tiến trình và tăng tác động nếu bị xâm nhập.
- **Giới hạn tài nguyên:** đặt memory, CPU và `--pids-limit` phù hợp với toàn bộ process tree. Không chỉ tính bộ nhớ của tiến trình chính mà bỏ qua worker.
- **Tín hiệu và shutdown:** bảo đảm SIGTERM tới đúng chương trình, có khoảng dừng đủ để hoàn tất request và tránh mất trạng thái nghiệp vụ.
- **Secrets và log:** tránh in biến môi trường chứa credential, tham số nhạy cảm hoặc toàn bộ `docker inspect` lên kênh công khai. Debug bằng `docker exec` không nên làm thay đổi trạng thái ứng dụng nếu không có chủ đích.
- **Quản lý ứng dụng:** dùng healthcheck, metric, log và cảnh báo cho các worker quan trọng. Restart policy chỉ phản ứng theo vòng đời container, không tự chữa lỗi worker.
- **Tái lập triển khai:** định nghĩa CMD/ENTRYPOINT, user, signal và shutdown trong Dockerfile/Compose; hạn chế thay đổi thủ công bên trong container đang chạy.

Đối với ứng dụng cần bảo toàn tác vụ, cần kết hợp xử lý tín hiệu với transaction, idempotency, queue acknowledgement và lưu trữ bền vững bằng database/volume phù hợp. Một restart sạch không có nghĩa không mất dữ liệu đang nằm trong RAM.

## 13. Câu hỏi tự kiểm tra

1. **Một container có thể có nhiều process không?** Có. Docker thường quản lý vòng đời dựa trên tiến trình khởi đầu, còn ứng dụng có thể tự sinh worker hoặc chạy thêm tiến trình qua `docker exec`.
2. **PID 1 trong container có chắc là PID 1 trên host không?** Không. PID namespaces tạo góc nhìn riêng; host có thể gán PID khác.
3. **Điều gì xảy ra khi tiến trình khởi đầu thoát trong PID namespace Linux riêng?** Container kết thúc và các tiến trình còn lại trong namespace cũng bị kết thúc.
4. **`docker exec -it container sh` có đổi CMD/ENTRYPOINT của container không?** Không; đó là một tiến trình bổ sung, chỉ tồn tại khi container còn chạy.
5. **Tại sao shell form ENTRYPOINT có thể gây shutdown chậm?** Shell thường nhận tín hiệu thay cho ứng dụng; nếu không chuyển tiếp, chương trình có thể không nhận SIGTERM.
6. **`exec "$@"` trong entrypoint script có vai trò gì?** Thay shell bằng chương trình chính để tín hiệu và trạng thái thoát phản ánh trực tiếp chương trình đó.
7. **`--init` hỗ trợ vấn đề gì?** Chuyển tiếp tín hiệu tới chương trình được quản lý và thu dọn orphan/zombie khi phù hợp; nó không tự xử lý lỗi nghiệp vụ.
8. **Worker chết nhưng PID 1 vẫn chạy thì restart policy có tự restart container không?** Không, trừ khi tiến trình chính cũng kết thúc hoặc có cơ chế điều phối riêng thực hiện hành động.
9. **`SIGKILL` có thể cho ứng dụng thời gian flush transaction không?** Không. Cần graceful shutdown với SIGTERM và thời gian chờ phù hợp.
10. **Exit code 137 có chứng minh OOM không?** Không. Nó thường gắn với SIGKILL; phải kiểm tra `OOMKilled` và bằng chứng liên quan.
11. **Vì sao nhiều zombie không có nghĩa là nhiều CPU đang chạy?** Zombie là các tiến trình đã kết thúc nhưng chưa được cha reap; chúng chủ yếu giữ lại metadata quản lý tiến trình.
12. **Khi nào nên tách worker và API thành container riêng?** Khi chúng có ranh giới vận hành, khả năng scale, giới hạn tài nguyên hoặc yêu cầu phục hồi khác nhau và có thể giao tiếp qua network/queue phù hợp.

**Ghi nhớ:** **Container là đơn vị quản lý môi trường thực thi và vòng đời**, không phải ràng buộc “chỉ một process”. Tiến trình khởi đầu (thường là PID 1 trong PID namespace riêng) quyết định container còn chạy hay không; các tiến trình hỗ trợ cần được ứng dụng hoặc supervisor giám sát. Dockerfile dạng exec, chuyển tiếp tín hiệu đúng, reaping, `--init` và graceful shutdown giúp giảm lỗi khó chẩn đoán khi triển khai và vận hành.

