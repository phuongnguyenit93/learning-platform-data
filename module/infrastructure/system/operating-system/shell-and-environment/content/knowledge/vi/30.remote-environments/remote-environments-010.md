# Tiến trình đầu container và việc chuyển tiếp tín hiệu

Một ứng dụng chạy ổn khi mở trực tiếp trên máy phát triển nhưng không thoát đúng cách khi Docker hoặc Kubernetes yêu cầu dừng. Scheduler chờ hết thời gian cho phép rồi buộc dừng container; kết nối đang xử lý bị ngắt, dữ liệu chưa kịp ghi, request bị cắt. Ở một tình huống khác, tiến trình chính đã kết thúc nhưng những chương trình phụ mà nó khởi chạy không được quản lý đúng, dẫn đến tiến trình zombie, pipe chưa đóng hoặc log tưởng rằng shutdown thành công dù công việc còn dở dang.

Nguyên nhân có thể nằm ở **tiến trình đầu tiên trong PID namespace của container**, cách `ENTRYPOINT` khởi chạy chương trình, sự khác biệt giữa **gửi tín hiệu** và **chuyển tiếp tín hiệu**, hoặc trách nhiệm **chờ/thu hồi tiến trình con**. Tên gọi “PID 1” thường xuất hiện trong thảo luận Docker nhưng không có nghĩa mọi công việc bên trong container đều tự nhận `SIGTERM` khi dừng container.

Bài thuộc chương **Môi trường từ xa** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** — tìm hiểu shell, đường dẫn, quoting, biến môi trường, pipeline, mã thoát, tiến trình và thực thi chương trình một cách độc lập với ngôn ngữ lập trình. Ở đây chúng ta tập trung vào Linux containers, đồng thời phân biệt Docker, Docker Compose, Kubernetes, Windows containers và các API của ứng dụng.

> **An toàn:** chỉ quan sát container hoặc process do bạn sở hữu. Các lệnh dừng container trong bài là cú pháp/thử nghiệm dành riêng cho **container demo**. Không gửi `kill` vào PID 1 của host, không chạy `docker stop`, `kubectl delete` hoặc `taskkill` trên dịch vụ đang dùng chỉ để học về tín hiệu. Không có thực hành nào yêu cầu đặc quyền root.

## 1. Ba trách nhiệm thường bị gộp làm một

Một container ứng dụng có thể có cây tiến trình:

```mermaid
flowchart TD
    H["Container runtime / orchestrator"] --> I["PID 1 trong PID namespace"]
    I --> A["Ứng dụng chính"]
    A --> B["Worker con"]
    A --> C["Helper / subprocess"]
    C --> D["Tiến trình cháu"]
```

Khi môi trường điều phối cần dừng container, có ít nhất ba vấn đề khác nhau:

1. **Nhận yêu cầu dừng:** đối tượng nào nhận tín hiệu hoặc thông báo shutdown đầu tiên?
2. **Chuyển tiếp yêu cầu:** tiến trình đó có yêu cầu ứng dụng/worker bên dưới dừng không?
3. **Thu hồi và hoàn tất:** tiến trình chính có chờ children, đóng tài nguyên, trả exit status và không để lại công việc dang dở không?

**Nhận tín hiệu** không đồng nghĩa **chuyển tiếp tín hiệu**. **Chuyển tiếp tín hiệu** không đồng nghĩa **đã chờ toàn cây tiến trình hoàn tất**. **PID 1** không tự động thực hiện cả ba trách nhiệm.

### 1.1. Từ vựng thiết yếu

| Thuật ngữ | Nghĩa | Lưu ý |
| --- | --- | --- |
| **PID** | Định danh một tiến trình trong phạm vi PID namespace. | PID có thể khác giữa container và host. |
| **PID namespace** | Cơ chế Linux cô lập cách các process nhìn thấy ID/quan hệ process. | Không phải filesystem namespace hay cgroup. |
| **PID 1** | Tiến trình đầu tiên trong một PID namespace, giữ vai trò đặc biệt. | Không nhất thiết là chương trình nghiệp vụ; có thể là shell/init. |
| **Direct child** | Tiến trình con trực tiếp do parent tạo. | Không bao gồm mọi grandchild. |
| **Descendant** | Tiến trình hậu duệ nhiều cấp. | Có thể đổi PPID do reparenting. |
| **Signal delivery** | Kernel gửi một tín hiệu tới đối tượng được chỉ định theo luật OS. | Không mặc định lan theo cây. |
| **Signal forwarding** | Một chương trình nhận tín hiệu rồi chủ động gửi yêu cầu tương ứng tới process khác. | Cần thiết kế và kiểm tra đối tượng nhận. |
| **Reaping** | Thu trạng thái những child đã kết thúc bằng cơ chế wait. | Giúp tránh zombie trên POSIX. |
| **Subreaper** | Một process nhận trách nhiệm parent thay thế cho orphan descendants theo cơ chế Linux. | Không tự động làm kill-tree. |
| **Grace period** | Khoảng cho chương trình tự dừng trước khi runtime cưỡng bức theo policy. | Không hứa luôn đủ thời gian hoàn tất. |

## 2. PID 1 trong container không phải PID 1 của máy chủ

Trên Linux dùng PID namespaces, tiến trình có thể mang **nhiều PID nhìn từ các namespace khác nhau**. Một chương trình là PID 1 trong container có thể có PID khác khi quan sát từ host.

```text
Host PID namespace                Container PID namespace
--------------------------------------------------------
PID 1: host init/system manager   (không hiển thị như PID 1 ở đây)
PID 4801: container's main app    PID 1: container's main app
PID 4820: worker child            PID 7: worker child
```

Các số chỉ để minh họa. Trong một container khác hoặc khi dùng tùy chọn chia sẻ PID namespace, cách quan sát sẽ khác.

### 2.1. Vì sao “PID 1” quan trọng?

Linux đối xử với **namespace init process** khác tiến trình thông thường trong một số ngữ cảnh signal và vòng đời:

- Nó là điểm khởi đầu của process hierarchy trong PID namespace.
- Nó nhận trách nhiệm thu trạng thái những children được gán/reparent theo mô hình namespace.
- Nó có những quy tắc đặc biệt với **signal có default action**.
- Khi namespace init kết thúc, các process còn lại trong PID namespace không được phép tiếp tục như một namespace đang hoạt động bình thường; kernel có cơ chế chấm dứt chúng.

Điều này không đồng nghĩa “PID 1 là hệ quản lý tiến trình đầy đủ”. Một ứng dụng đơn giản được khởi chạy làm PID 1 có thể **không đăng ký handler** và **không gọi wait** cho mọi child.

### 2.2. Một container không phải lúc nào cũng là một process

Container thường có **một tiến trình chính** mà runtime theo dõi, nhưng ứng dụng chính có thể tạo nhiều children, một pipeline, process pool hoặc các helper.

Những process phụ có thể có:

- Working directory và environment kế thừa từ parent.
- File descriptors (stdin/stdout/stderr, sockets, pipes).
- Quan hệ PID/PPID/PGID/SID riêng.
- Cơ chế nhận tín hiệu khác với process chính.
- Quyền và user IDs khác theo cấu hình.

Vì thế cấu hình `ENTRYPOINT` vừa quyết định **chương trình nào được runtime theo dõi**, vừa ảnh hưởng **ai có thể nhận và truyền tín hiệu**.

## 3. Tín hiệu trên POSIX: gửi cho PID không tự lan toàn cây

Trong Linux/Unix-like, các tín hiệu thường liên quan shutdown:

| Tín hiệu | Ý nghĩa thường gặp | Có thể bắt/điều khiển? |
| --- | --- | --- |
| `SIGTERM` | Yêu cầu kết thúc theo cách ứng dụng cho phép. | Có thể cài handler, xử lý hoặc bỏ qua tùy điều kiện. |
| `SIGINT` | Thường xuất hiện khi terminal gửi yêu cầu ngắt (Ctrl+C). | Có thể xử lý theo cơ chế signal. |
| `SIGHUP` | Có lịch sử liên quan mất terminal; ứng dụng có thể dùng cho reload. | Phụ thuộc ứng dụng, không phải tín hiệu reload mặc định cho tất cả. |
| `SIGCHLD` | Thông báo có trạng thái thay đổi của child. | Có thể dùng để kích hoạt reaping; còn cần wait đúng. |
| `SIGKILL` | Buộc chấm dứt process theo luật kernel. | Không thể bắt/bỏ qua/chặn theo cách handler thông thường. |
| `SIGSTOP` | Dừng lịch thực thi process theo luật kernel. | Không thể bắt hoặc bỏ qua. |

Ví dụ mô hình:

```text
PID 1   shell wrapper
  |
  +-- PID 8   web server
        |
        +-- PID 21  worker
```

Nếu runtime gửi **SIGTERM chỉ tới PID 1**, kernel không tự tìm và gửi `SIGTERM` tới PID 8 và 21 chỉ vì chúng là descendants.

Chuyển tiếp cần một trong những cơ chế: shell/init chủ động forward, ứng dụng xử lý và thông báo children, signal tới **process group** được sở hữu đúng, hoặc một supervisor/orchestrator quản lý cả job theo OS policy.

## 4. Điểm đặc biệt của PID 1: không giả định default SIGTERM đủ dùng

Với tiến trình Linux thông thường, `SIGTERM` khi không có handler thường có default action kết thúc process. Nhưng **namespace init (PID 1)** có cơ chế signal đặc biệt: một số tín hiệu có default action vốn kết thúc process có thể không làm PID 1 kết thúc theo cách bạn suy từ process thường, nếu PID 1 không cài handler tương ứng.

**Hệ quả thực tế:** một ứng dụng đặt làm PID 1 mà không xử lý `SIGTERM` phù hợp có thể không dừng theo yêu cầu mềm, khiến runtime phải đợi hết grace period và chuyển sang cưỡng bức.

### 4.1. Quy tắc có điều kiện, không phải mọi signal đều bị bỏ qua

- `SIGKILL` và cơ chế kernel/runtime có semantics khác với `SIGTERM`.
- Linux áp dụng quy tắc đặc biệt cho namespace init; việc gửi từ **ancestor PID namespace** và sự kiện kernel có thể có những ngoại lệ riêng.
- Signal disposition còn phụ thuộc program runtime, thread mask, handler và thư viện.
- Nếu có handler cho `SIGTERM`, PID 1 có thể xử lý graceful shutdown như thiết kế.

Không dùng phát biểu “PID 1 không bao giờ nhận signal” hoặc “PID 1 sẽ luôn phớt lờ SIGTERM”. Cần quan sát hành vi của **đúng chương trình và runtime**.

### 4.2. Một ứng dụng làm PID 1 vẫn cần tự quản lý children

Dù đã xử lý `SIGTERM` và thoát gọn, ứng dụng có thể chưa `wait` các children mà nó tạo. Nếu child chết nhưng chưa được thu trạng thái, nó có thể trở thành **zombie**.

Vì vậy, chỉ thêm signal handler **không tự giải quyết** bài toán thu hồi zombies.

## 5. `ENTRYPOINT` và `CMD`: executable thật hay shell trung gian?

Dockerfile hỗ trợ dạng **exec form** (JSON array) và **shell form** (chuỗi lệnh). Chúng khác nhau về parser và process tree.

### 5.1. Exec form: executable được gọi trực tiếp

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY app.py /app/app.py

ENTRYPOINT ["python", "-u", "/app/app.py"]
```

Đây là Dockerfile **minh họa**; `app.py` phải là file do người triển khai cung cấp. Dạng exec gọi executable với danh sách arguments, không tự thêm `/bin/sh -c` để phân tích nguyên dòng.

Với container Linux thông thường không dùng init wrapper của runtime, Python process có thể là **PID 1 trong namespace**. Khi đó Python phải xử lý signal và children nếu ứng dụng có tạo children.

**Exec form không tự giúp Python xử lý đúng SIGTERM**; nó chỉ loại bỏ một shell trung gian không cần thiết.

### 5.2. Shell form: thường có shell ở giữa

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY app.py /app/app.py

ENTRYPOINT python -u /app/app.py
```

Trong mô hình Dockerfile Linux thông dụng, shell form đi qua shell mặc định của image, thường tương đương:

```text
/bin/sh -c 'python -u /app/app.py'
```

Sơ đồ:

```mermaid
flowchart TD
    R["Runtime / stop request"] -->|"SIGTERM"| S["PID 1: /bin/sh -c ..."]
    S -->|"spawn"| P["Python ứng dụng, PID khác"]
    P --> W["Worker nếu có"]
```

Shell **có thể** không chuyển tiếp SIGTERM theo cách ứng dụng mong đợi. Một số shell/phiên bản/optimization có thể thay đổi topology (ví dụ tối ưu `exec` khi phù hợp); **không dựa vào ngoại lệ** để thiết kế.

### 5.3. `CMD` và `ENTRYPOINT` thường phối hợp

Ví dụ:

```dockerfile
ENTRYPOINT ["/usr/local/bin/report-worker"]
CMD ["--config", "/etc/report/config.yml"]
```

Với hai khai báo exec form thông dụng, arguments từ `CMD` trở thành phần bổ sung của lời gọi `ENTRYPOINT`, có thể bị override theo cách runtime hỗ trợ.

Nhưng nếu dùng **shell form ENTRYPOINT**, cách xử lý `CMD` không còn tương đương đơn giản với nối hai mảng argv. Đọc tài liệu format và test `argv` thật trong image.

### 5.4. Quoting và expansion cũng khác

Exec form JSON không tự chạy một shell để expand:

```dockerfile
ENTRYPOINT ["echo", "$HOME"]
```

Thông thường `$HOME` là **dữ liệu đối số** cho executable chứ không được shell mở rộng. Nếu bạn cần một biến môi trường ở runtime, ứng dụng tự đọc hoặc dùng wrapper có chủ đích.

Còn shell form có thể diễn giải `$HOME`, pipes, redirect và quoting theo `/bin/sh` hoặc shell được chỉ định bằng `SHELL` trong Dockerfile. Điều đó làm tăng **parser boundary** và rủi ro khi command string chứa input không tin cậy.

## 6. Wrapper shell đúng trách nhiệm: ưu tiên `exec` khi không cần supervise

Nếu chỉ cần chuẩn bị vài biến, kiểm tra cấu hình rồi chạy một executable duy nhất, wrapper shell có thể chuyển quyền làm tiến trình chính cho ứng dụng qua builtin `exec`.

Ví dụ nội dung `/usr/local/bin/entrypoint.sh`:

```sh
#!/bin/sh
set -eu

# Chỉ làm thao tác cấu hình nhẹ, đáng tin trước khi chạy ứng dụng.
# Không ghi secret ra stdout và không chạy side effects không idempotent.

if [ "$#" -eq 0 ]; then
  printf 'Missing command\n' >&2
  exit 64
fi

exec "$@"
```

Dockerfile minh họa:

```dockerfile
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 0755 /usr/local/bin/entrypoint.sh

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["/usr/local/bin/report-worker", "--config", "/etc/report/config.yml"]
```

### 6.1. `exec "$@"` làm gì?

- `"$@"` giữ **từng argument** từ command line wrapper, kể cả argument có khoảng trắng hoặc chuỗi rỗng trong phạm vi shell hỗ trợ.
- `exec` thay shell hiện tại bằng executable được chỉ định; không tiếp tục giữ shell làm một parent chỉ để chờ.
- PID của process được thay thế thường được giữ nguyên trong namespace theo cơ chế exec.
- Signal hướng tới PID 1 lúc này tới **ứng dụng thật**, không phải shell trung gian.

Đây là lợi ích lớn với container chạy **một ứng dụng chính**.

### 6.2. `exec` không phải supervisor

`exec` không:

- Tự gửi SIGTERM tới worker con của ứng dụng.
- Tự gọi wait cho grandchildren.
- Tạo process group mới.
- Tự thực hiện retry, health check hoặc timeout.
- Làm ứng dụng hỗ trợ `SIGTERM` nếu chương trình chưa xử lý.
- Khắc phục lỗi output buffering và deadlock pipes.

Nếu ứng dụng tạo nhiều processes và không tự reap children, hãy cân nhắc **init/supervisor thích hợp** hoặc chỉnh vòng đời ứng dụng.

### 6.3. Phân biệt `exec "$@"` với `$@` không quote

Sai:

```sh
# Dễ làm tách tham số hoặc glob ngoài ý muốn:
# exec $@
```

Đúng cho shell POSIX khi muốn forward từng argument:

```sh
exec "$@"
```

Không xây chuỗi command rồi `eval` chỉ để gọi tool; việc này thêm một lần shell parsing có thể thay đổi dữ liệu và gây command injection.

## 7. Vì sao `sh -c` dễ làm hỏng signal forwarding?

Một entrypoint thường gặp:

```dockerfile
ENTRYPOINT ["/bin/sh", "-c", "python /app/app.py"]
```

Điều đó vẫn **tạo shell process**. Chuyển từ shell form sang JSON array nhưng vẫn chạy `sh -c` **không loại bỏ** shell trung gian.

Nếu thật sự cần dùng shell để khai báo biến hoặc chạy logic ngắn:

```dockerfile
ENTRYPOINT ["/bin/sh", "-c", "exec python /app/app.py"]
```

Trong ví dụ này, `exec` loại bỏ shell sau khi nó phân tích command string. Tuy nhiên, dạng có `-c` vẫn phải được thiết kế cẩn thận với quoting và dữ liệu động.

**Ưu tiên:** chuyển logic chuẩn bị vào ứng dụng hoặc wrapper file đơn giản, rồi kết thúc bằng `exec "$@"`. Cách này dễ kiểm tra hơn một command string nhiều tầng trong Dockerfile.

## 8. Hành trình dừng container của Docker

Một lệnh dừng container ở mức khái niệm thường có luồng:

```mermaid
flowchart TD
    A["docker stop / runtime stop"] --> B["Gửi stop signal đến main container process"]
    B --> C{"Main process xử lý và thoát?"}
    C -->|"Có"| D["Runtime ghi nhận container exit"]
    C -->|"Chưa, hết grace"| E["Runtime cưỡng bức kết thúc theo policy"]
    E --> D
```

Trong Linux Docker thông thường, `docker stop` gửi tín hiệu dừng được cấu hình (thường mặc định `SIGTERM`) tới **main container process**, chờ một khoảng grace theo thiết lập, rồi cưỡng bức dừng nếu chưa kết thúc.

### 8.1. Stop signal không đồng nghĩa tín hiệu tới mọi descendant

Runtime nhắm vào tiến trình chính và thực thi lifecycle cho container; nó không hứa rằng mọi child của ứng dụng nhận **chính cùng SIGTERM** theo cách ứng dụng có thể cleanup.

Nếu PID 1 là shell không forward, app không được nhắc dừng mềm. Khi runtime hết grace và cưỡng bức container, nhiều process có thể biến mất, nhưng điều này **không phải graceful shutdown**.

### 8.2. `STOPSIGNAL` trong Dockerfile

Có thể khai báo stop signal thích hợp với chương trình:

```dockerfile
STOPSIGNAL SIGTERM
```

`STOPSIGNAL` không cài đặt signal handler. Nó chỉ ảnh hưởng tín hiệu runtime dùng khi yêu cầu dừng theo cơ chế hỗ trợ.

Không đổi `STOPSIGNAL` thành tín hiệu tùy ý để “sửa” một ứng dụng không biết xử lý nó. Ứng dụng phải công bố/hỗ trợ stop protocol rõ.

### 8.3. Grace period có thể cấu hình

Docker CLI có tùy chọn timeout cho việc dừng container, ví dụ:

```bash
# CHỈ minh họa trên container demo do chính bạn tạo.
# docker stop --time 10 pid1-lab-own
```

Không thực thi lên container production. **Tăng timeout không giải quyết việc app không bao giờ nhận stop signal**, và grace period quá dài có thể làm rollout hoặc job cleanup vượt SLA.

### 8.4. `docker kill` khác `docker stop`

Một số thao tác Docker `kill` có thể gửi tín hiệu chỉ định, hoặc mặc định cưỡng bức theo CLI. Không xem `docker kill` là đồng nghĩa graceful stop.

Với hệ thực, chỉ sử dụng công cụ dừng sau khi xác nhận container name/ID, ownership, trạng thái dữ liệu và policy của runtime.

## 9. Compose và việc chọn init

Docker Compose có thuộc tính cấu hình dịch vụ để thêm một init process theo khả năng runtime, ví dụ:

```yaml
services:
  report-worker:
    image: example.invalid/report:placeholder
    init: true
```

Đây là **ví dụ cấu trúc**, không phải file triển khai chạy được: image placeholder và thiếu nhiều cấu hình vận hành.

Trong môi trường hỗ trợ, `init: true` đặt một **init process** làm PID 1 để forward signals và reap orphaned children theo cách triển khai.

### 9.1. `init: true` không làm mọi ứng dụng shutdown đúng

- Init thông dụng chủ yếu chuyển tín hiệu cho **direct child** hoặc nhóm theo configuration.
- Ứng dụng vẫn phải ngừng nhận việc, đóng socket, flush dữ liệu và chờ workers.
- Descendant có thể tách nhóm hoặc bỏ qua tín hiệu.
- Hết grace period, runtime có thể cưỡng bức.
- Một process bị kẹt ở I/O không nhất thiết thoát chỉ vì nhận SIGTERM.

**Init helper là giải pháp một phần cho signal forwarding và reaping, không phải business transaction manager.**

## 10. Tiny init, reaping và công cụ như Tini

Một thiết kế phổ biến có dạng:

```text
PID 1: tiny init
    |
    +-- PID N: ứng dụng
           |
           +-- subprocesses
```

Tiny init thường làm hai nhiệm vụ cốt lõi:

1. **Signal forwarding:** nhận tín hiệu ở PID 1 và gửi tiếp tới child hoặc nhóm thích hợp.
2. **Child reaping:** thu trạng thái những descendants được reparent/children theo thiết kế.

Một ví dụ mô tả (đường dẫn và options phụ thuộc image/tool):

```dockerfile
# Cần chủ động cung cấp executable tini đáng tin trong image.
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/report-worker"]
```

**Không sao chép mà không kiểm tra:** `/usr/bin/tini` không có sẵn trong mọi image, và mỗi phiên bản/triển khai có cách forward group khác nhau.

### 10.1. Tini có tác dụng ở đâu?

Khi chạy như PID 1 của namespace thích hợp, init có thể reaping children được gán lại cho nó và forward stop signal tới ứng dụng chính. Khi dùng ngoài vai trò PID 1, một số init tools cần cơ chế subreaper hoặc có giới hạn khác.

### 10.2. Forward tới direct child hay process group?

Một init có thể chỉ gửi signal tới **child trực tiếp**; tùy cấu hình, có lựa chọn hướng tới **process group**. Hai lựa chọn không đồng nhất:

- Direct-child forwarding: đơn giản, dựa vào ứng dụng truyền yêu cầu cho workers.
- Process-group forwarding: có thể tới nhiều processes cùng PGID.
- Group **không phải cây hậu duệ**: grandchildren có thể đổi group/session.
- Chọn nhầm group có thể làm tín hiệu tới process không thuộc công việc.

Kiểm tra tài liệu và test topology ứng dụng thực. Không chỉ thấy `--init` rồi kết luận “toàn cây đều nhận SIGTERM”.

### 10.3. Init không đồng nghĩa systemd

PID 1 của Linux host có thể là systemd hoặc init khác, quản lý nhiều services, dependencies và cgroups. Tiny init trong container **không được kỳ vọng cung cấp đầy đủ** tính năng của một service manager.

Mỗi container nên có vòng đời công việc rõ; không đưa nhiều daemon không liên quan vào cùng container chỉ vì có tiny init.

## 11. Zombie và lý do PID 1 cần thu trạng thái

Trên POSIX, child đã kết thúc nhưng chưa được parent thu exit status bằng `wait`/`waitpid` phù hợp có thể tồn tại tạm như **zombie**.

```text
PID 1: shell/init
   |
   +-- PID 12: app
         |
         +-- PID 25: helper (đã exit)
```

Nếu app còn sống nhưng chưa wait PID 25, helper có thể là zombie. Nếu app chết và helper được reparent theo luật namespace/subreaper, một process khác chịu trách nhiệm reaping.

### 11.1. Zombie khác orphan

- **Zombie** đã kết thúc, thường không tiêu thụ CPU như một process đang chạy, nhưng vẫn giữ metadata để được wait.
- **Orphan** là process mà parent ban đầu đã kết thúc; nó có thể **vẫn đang chạy**.
- Zombie **không thể được sửa bằng cách gửi thêm SIGKILL cho chính nó**.
- Một orphan sống lâu có thể tiếp tục giữ pipe, socket hoặc file, ngay cả sau khi wrapper parent thoát.

### 11.2. Chương trình có children trực tiếp phải quản lý chúng

Nếu ứng dụng tạo workers, nó nên:

1. Lưu process handles/PIDs trong vòng đời thích hợp.
2. Chờ và thu return codes của direct children.
3. Không bỏ qua cả stdout/stderr khi dùng pipes.
4. Xử lý hủy hoặc timeout.
5. Đóng descriptors/handles đúng lúc.
6. Khi cần, dùng supervisor/init để reap những children trở thành orphan.

Chỉ thêm `SIGCHLD` handler không tự thực hiện wait đúng. Nếu một ứng dụng dùng `SIGCHLD`/`waitpid(-1, ...)` thì phải hiểu interactions với event loops, thread models và libraries khác.

## 12. PID 1 là process chạy ứng dụng không phải lúc nào cũng sai

Không có quy tắc “mọi container bắt buộc cần Tini”.

Một **ứng dụng đơn-process** có thể chạy ổn làm PID 1 nếu:

- Có handler cho stop signals thích hợp.
- Không tạo children hoặc tự quản lý wait/reaping đúng.
- Có graceful shutdown và bounded deadline.
- Tách dữ liệu stdout/stderr và trả exit code đúng.
- Không giữ inherited handles gây treo.
- Được kiểm thử ở đúng runtime/container topology.

Dùng init helper đặc biệt hữu ích khi ứng dụng hoặc wrapper sinh nhiều children và không tự chịu được trách nhiệm reaping/forwarding. Nhưng việc có init không cứu một ứng dụng chỉ dừng bằng SIGKILL, không thể flush transaction.

## 13. Ứng dụng cần phản hồi SIGTERM như thế nào?

Với web server hoặc worker, một shutdown êm thường có các giai đoạn:

```mermaid
flowchart TD
    A["Nhận SIGTERM / stop request"] --> B["Đánh dấu shutting down"]
    B --> C["Ngừng nhận công việc mới"]
    C --> D["Yêu cầu workers dừng hoặc hoàn tất"]
    D --> E{"Hoàn tất trong deadline?"}
    E -->|"Có"| F["Flush, đóng tài nguyên, wait/reap"]
    E -->|"Không"| G["Rollback / checkpoint / quyết định escalation"]
    G --> F
    F --> H["Exit với status rõ"]
```

### 13.1. Trình tự phụ thuộc ứng dụng

- HTTP: ngừng nhận connection/request mới, cho request đang chạy hoàn tất theo deadline.
- Queue worker: không lấy message mới, ack/nack đúng contract, có thể đưa message chưa xong trở lại queue.
- Database writer: commit hoặc rollback transaction, không để partial write.
- File writer: flush/sync/rename atomic khi thích hợp, xác minh artifact.
- Child process manager: gửi stop tới direct children, wait và quản lý toàn job nếu có grandchildren.

Không có một signal handler chung làm đúng mọi kiểu resource.

### 13.2. Handler nên ngắn và an toàn

Trong nhiều runtime, OS signal handler có giới hạn về những thao tác được phép làm. Một thiết kế thông thường: handler chỉ **đánh dấu cờ/cancel token** hoặc thông báo event loop; logic dọn dẹp phức tạp diễn ra ở luồng bình thường.

Đừng đặt một chuỗi network I/O không giới hạn trong low-level signal handler và kỳ vọng `SIGTERM` luôn được xử lý kịp.

## 14. Python: ví dụ tự chứa về graceful signal

Ví dụ Python sau là một vòng làm việc giả hữu hạn (tối đa ba giây) và có handler yêu cầu dừng. Chỉ cần Python 3; không gọi network và không ghi file.

```python
import signal
import time

shutdown_requested = False

def ask_to_stop(signum, frame):
    global shutdown_requested
    shutdown_requested = True

signal.signal(signal.SIGTERM, ask_to_stop)
signal.signal(signal.SIGINT, ask_to_stop)

deadline = time.monotonic() + 3.0

while time.monotonic() < deadline:
    if shutdown_requested:
        print("Shutdown requested; finishing cleanup")
        break

    # Công việc thử, thay bằng logic kiểm tra cancel của ứng dụng.
    time.sleep(0.1)

print("Application stopped")
```

### 14.1. Demo chứng minh gì?

- Ứng dụng đăng ký handler thay vì chỉ dựa vào default disposition.
- Handler đặt cờ; vòng xử lý kiểm tra cờ.
- Thời lượng hữu hạn, không tạo child hoặc file.
- Ứng dụng có một đường kết thúc bình thường khi yêu cầu dừng tới.

### 14.2. Giới hạn

- Python signal handlers thường chạy trong **main Python thread** ở thời điểm interpreter có thể xử lý, không hứa ngắt một native call đang kẹt vô hạn.
- Chương trình thật cần stop listener, worker pool, connection và transaction.
- In log không chứng minh mọi dữ liệu đã flush/durable.
- Có thể có shutdown từ runtime theo cách khác với SIGTERM trên Windows.
- Đoạn code không tự reap grandchildren vì nó không tạo chúng.

Khi dùng Python làm PID 1, hãy kiểm tra exit status và hành vi đúng trong container runtime thực.

## 15. Node.js: đăng ký tín hiệu nhưng phải đóng server

Trong Node.js trên nền tảng có hỗ trợ signals tương ứng:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  res.end("ok\n");
});

let shuttingDown = false;

process.on("SIGTERM", () => {
  if (shuttingDown) return;
  shuttingDown = true;

  console.log("SIGTERM received: stop accepting new connections");
  server.close((err) => {
    if (err) {
      console.error("Shutdown error:", err);
      process.exitCode = 1;
    }
  });
});

server.listen(8080);
```

### 15.1. Điểm cần hiểu

- Đăng ký listener `SIGTERM` thường làm thay đổi hành vi mặc định: event loop cần **thực sự kết thúc** khi resources được đóng.
- `server.close()` là một bước graceful server shutdown, nhưng worker threads, timers, child processes và các connection còn hoạt động có thể cần xử lý thêm.
- `process.exitCode` đặt code khi process cuối cùng thoát, không giống gọi `process.exit()` ngay.
- Một callback có thể không chạy trước khi runtime cưỡng bức container nếu hết grace.
- Không copy đoạn này thành service hoàn chỉnh mà bỏ health/readiness, deadline và lỗi request in-flight.

### 15.2. `process.kill(pid, signal)` không tự kill-tree

Nếu Node tạo subprocess bằng `child_process.spawn`, gửi signal cho direct child **không tự chuyển tới descendants**. Cần process group/supervisor hoặc child hợp tác chuyển tiếp tới workers.

`child.unref()` cũng không phải shutdown: nó tác động vòng đời event loop/handle tracking trong điều kiện phù hợp, không tự gửi SIGTERM.

## 16. Go: signal.NotifyContext cho yêu cầu dừng có kiểm soát

Go hỗ trợ xây cancellation context từ signals trên những nền tảng phù hợp.

Ví dụ **hữu hạn**:

```go
package main

import (
    "context"
    "fmt"
    "os/signal"
    "syscall"
    "time"
)

func main() {
    ctx, stop := signal.NotifyContext(
        context.Background(),
        syscall.SIGTERM,
        syscall.SIGINT,
    )
    defer stop()

    select {
    case <-ctx.Done():
        fmt.Println("Shutdown requested")
    case <-time.After(3 * time.Second):
        fmt.Println("Demo work completed")
    }

    fmt.Println("Cleanup path completed")
}
```

Điều này chỉ mô tả signal → context cancellation. Ứng dụng thật cần truyền context tới HTTP server, I/O và workers; chờ chúng dừng theo deadline; quản lý child process nếu có.

### 16.1. Context không phải kill-tree

Nếu Go dùng `exec.CommandContext` cho một child, cancellation theo cơ chế mặc định thường chỉ nhắm **process trực tiếp**. Descendants có thể tiếp tục; stdout pipe có thể chưa EOF nếu grandchild còn giữ handle.

Khi cần quản lý cả công việc, phải xác định group/session/cgroup hoặc supervisor riêng. **`NotifyContext` không phải cơ chế quản lý process tree của container.**

## 17. Bash entrypoint: ví dụ sai và bài học về `wait`

Một shell script có thể khởi chạy ứng dụng ở background:

```sh
#!/bin/sh
# Minh họa hành vi sai khi thiết kế init.
myapp &
wait
```

Vấn đề:

- `wait` chỉ quản lý child/job thuộc shell, không phải toàn bộ descendants tùy ý.
- Shell PID 1 có thể không forward tín hiệu dừng cho `myapp`.
- `wait` có thể bị gián đoạn khi signal/trap; phải xử lý trạng thái đúng.
- Nếu app chạy lâu, PID 1 shell tồn tại để đợi nhưng không chắc có chính sách stop.
- Shell không tự reaping mọi orphan children như một init chuyên dụng trong tất cả tình huống.

### 17.1. Nếu không cần nhiều children, đừng background

Thay:

```sh
myapp &
wait
```

bằng:

```sh
exec myapp
```

khi đáp ứng đúng các điều kiện: executable tin cậy, app tự xử lý stop, và không cần shell làm supervisor.

### 17.2. Nếu bắt buộc dùng shell để supervise

Một supervisor thực sự cần:

1. Cài handler/trap cho tín hiệu mà runtime gửi.
2. Ghi nhớ PID/handles của children nó tạo.
3. Gửi yêu cầu dừng tới **đúng phạm vi sở hữu**.
4. Đợi children, phân biệt wait bị interrupt với child exit.
5. Thu exit status chính xác.
6. Giới hạn grace period và escalation theo policy.
7. Quản lý grandchildren nếu child có spawn chúng.
8. Không để process con kế thừa FD/pipe trái ý định.
9. Reap orphans được giao theo cơ chế OS.

Đối với ứng dụng có nhiều processes, viết supervisor POSIX shell đủ an toàn **khó hơn** thêm một `trap`. Hãy dùng init/service manager phù hợp và vẫn kiểm tra ứng dụng.

## 18. Vì sao `trap` không luôn đủ?

Một pattern phổ biến:

```sh
trap 'kill -TERM "$child"' TERM
myapp &
child=$!
wait "$child"
```

Nó minh họa ý tưởng forwarding, **không phải implementation production an toàn**:

- `trap` có thể chạy khi `wait` bị signal ngắt; code có thể thoát trước khi child thực sự dừng.
- Variable `child` có thể chưa gán khi tín hiệu đến.
- `kill "$child"` chỉ nhắm direct PID, không tự nhắm process group.
- PID có thể đã thoát; việc dùng PID stale hoặc không xác minh rất nguy hiểm.
- `SIGKILL` không thể bị trap.
- Nếu `myapp` spawn grandchild, cần chính sách riêng.
- Nếu app bỏ qua SIGTERM, wrapper cần deadline/escalation được quản lý.

**Không khuyên người học sao chép pattern này vào production rồi tin rằng đã giải quyết PID 1.**

## 19. Bash/POSIX process group không bằng process tree

Một process có thể thuộc **process group (PGID)**, phục vụ job control và việc gửi signal tới nhóm.

Trên POSIX, thao tác gửi signal nhóm là một cơ chế khác gửi signal vào PID của một process. Nhưng:

- Child/grandchild có thể đổi group/session khi được phép.
- Group có thể chứa process không còn quan hệ cha–con trực tiếp.
- Một process tách session có thể không nhận tín hiệu của group ban đầu.
- Nếu chọn nhầm PGID, có thể dừng cả shell hoặc chương trình không liên quan.

Ví dụ **chỉ để minh họa, không thực thi**:

```bash
# CHI KHI CHINH UNG DUNG TAO GROUP RIENG VA XAC MINH OWNERSHIP.
# kill -TERM -- "-$pgid"
```

Không lấy PGID bằng cách parse bừa output của `ps` rồi gọi `kill -TERM -- -...` trên host thật. Nếu cần nhóm riêng, tạo ngay khi spawn và giữ ownership/lifecycle rõ.

## 20. Init forwarding tới group có giới hạn nào?

Giả sử:

```text
Tiny init PID 1
  |
  +-- App PID 9 (PGID 9)
        |
        +-- Worker PID 14 (PGID 9)
        +-- Daemon PID 20 (PGID 20)
```

Nếu init forward signal tới PGID 9, App và Worker có thể nhận, còn Daemon ở PGID 20 không nhất thiết nhận. Nếu init chỉ forward tới App PID 9, App phải tự yêu cầu Worker/Daemon dừng.

Chọn cách forward cần căn cứ vào **ownership nghiệp vụ**:

- Worker là một phần request/container cần dừng cùng app?
- Daemon đã được trao ownership cho supervisor khác?
- Có process nào không nên bị kill theo group?
- Những subprocess có biết xử lý SIGTERM và trả kết quả?
- Có cách kiểm tra job còn chạy sau khi main process exit?

Không đồng nhất “mọi descendant” với “mọi member cùng process group”.

## 21. Reaping và `SIGCHLD`: đừng tự triển khai init bằng một trap đơn giản

Khi children kết thúc, parent cần **wait** để thu status theo POSIX model. `SIGCHLD` có thể giúp biết khi nào một child thay đổi trạng thái; nhưng:

- Một tín hiệu có thể ứng với **nhiều children** đã kết thúc.
- Signal có thể bị coalesced; không được giả định “một SIGCHLD = một child”.
- Handler và `waitpid` cần đúng các quy tắc async-signal-safety/race.
- Runtime ngôn ngữ có thể đã tự quản lý SIGCHLD và wait cho children mà thư viện tạo.
- Một init/subreaper phải xử lý children được **reparent** chứ không chỉ child ban đầu.

Nhiều init helpers có mã đã được thử nghiệm cho việc forward/reap. Nếu viết init tùy chỉnh, cần test exit storms, signal storms, grandchild crash, reparenting và shutdown race; đó là một bài toán hệ thống riêng.

## 22. Khi PID 1 thoát thì container hoàn tất chưa?

Trên Linux với PID namespace riêng, việc namespace init kết thúc khiến **các process còn lại trong namespace bị kết thúc** theo cơ chế kernel. Runtime theo dõi lifecycle container dựa trên process chính và các quy tắc của nó.

Nhưng câu “container đã dừng” chỉ phản ánh **lifecycle hệ thống**, không chứng minh:

- Request đã phản hồi thành công.
- Transaction đã commit/rollback đúng.
- File output đã flush.
- Queue message đã ack/nack đúng.
- API bên ngoài không bị gọi trùng khi retry.
- Worker đã có cơ hội chạy graceful cleanup.

Một process bị cưỡng bức dừng có thể để lại side effects và cần recovery. **Exit status chỉ là một tín hiệu**, không là chứng thư nhất quán dữ liệu.

## 23. Health checks không thay việc chuyển tiếp tín hiệu

Readiness và liveness checks trả lời các câu hỏi khác nhau:

| Cơ chế | Câu hỏi | Không tự làm gì? |
| --- | --- | --- |
| **Liveness** | Process/container có còn đáp ứng điều kiện sống? | Không chuyển tiếp SIGTERM tới workers. |
| **Readiness** | Có nên tiếp tục gửi lưu lượng mới tới Pod/app? | Không buộc tất cả request cũ hoàn tất. |
| **Startup check** | App đã có cơ hội khởi động đúng? | Không thay grace period của shutdown. |
| **Stop signal** | Có yêu cầu dừng nào được gửi tới process? | Không tự biết transaction đã hoàn tất. |
| **PreStop hook** | Có tác vụ chuẩn bị kết thúc được kubelet gọi không? | Không thay app signal handler và không bảo đảm chạy khi node crash. |

Một ứng dụng có thể **healthy** nhưng vẫn không xử lý `SIGTERM`; hoặc xử lý `SIGTERM` đúng nhưng endpoint readiness chưa được cập nhật khiến load balancer vẫn gửi request trong một khoảng chuyển trạng thái.

## 24. Kubernetes: thời gian dừng Pod có nhiều bước

Trong Kubernetes thông dụng, khi Pod được đánh dấu cần kết thúc một cách có trật tự, kubelet phối hợp lifecycle của containers với **termination grace period**.

Quy trình khái quát:

1. API/control plane ghi nhận Pod đang được kết thúc; endpoint/routing dần được cập nhật theo cơ chế cluster.
2. Kubelet bắt đầu cửa sổ grace period.
3. Nếu container có `preStop` hook và grace còn cho phép, hook được gọi theo cơ chế lifecycle.
4. Container runtime được yêu cầu gửi stop signal thích hợp tới main process.
5. Kubelet/runtime chờ process exit trong thời hạn.
6. Nếu hết grace, runtime/kubelet có thể cưỡng bức dừng các process còn lại theo policy.

**Đây là mô hình**, không phải một timeline hứa số giây tuyệt đối. Network, endpoint propagation, kubelet/version, container runtime, image/platform và cấu hình Pod ảnh hưởng hành vi.

### 24.1. Termination grace tính cả hook

Một hiểu nhầm nguy hiểm: “có 30 giây `preStop` rồi thêm 30 giây SIGTERM”. Trong Kubernetes thông dụng, `preStop` **tiêu thụ thời gian trong tổng termination grace period** chứ không được cộng thêm một grace đầy đủ tùy ý.

Nếu hook ngủ gần hết thời gian, ứng dụng có thể chỉ nhận stop signal sát deadline và bị cưỡng bức trước khi cleanup.

### 24.2. Một manifest minh họa

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: signal-demo-placeholder
spec:
  terminationGracePeriodSeconds: 30
  containers:
    - name: application
      image: example.invalid/signal-demo:placeholder
      command: ["/usr/local/bin/app"]
      args: ["--mode", "worker"]
      lifecycle:
        preStop:
          exec:
            command: ["/usr/local/bin/prepare-shutdown"]
```

Cả image và paths là **placeholders**, không có ý định deploy. Nếu `prepare-shutdown` tồn tại, nó phải hữu hạn và tôn trọng deadline. Một `preStop` bị treo có thể làm giảm thời gian dành cho ứng dụng xử lý tín hiệu.

### 24.3. Pod termination không tương đương một tín hiệu duy nhất tới mọi container

Trong một Pod có nhiều containers, mỗi container có main process/lifecycle riêng. Kubelet phối hợp chúng theo các quy tắc hiện hành; hành vi/order có thể bị ảnh hưởng bởi sidecar-container lifecycle và phiên bản Kubernetes.

Không dựa vào “container A chắc chắn nhận TERM trước B” nếu không dùng cơ chế được nền tảng công bố và test đúng phiên bản.

## 25. Readiness, drain và request đang hoạt động

Một service nhận HTTP traffic có thể cần:

1. Đánh dấu trạng thái shutting down.
2. Bỏ readiness để tránh request mới.
3. Cho hệ thống routing/load balancer thời gian cập nhật theo policy.
4. Ngừng nhận connection mới.
5. Đợi hoặc hủy request in-flight trong deadline.
6. Flush dữ liệu và đóng connection.
7. Trả exit status.

**Không thể đồng nhất thời điểm Pod có deletion timestamp với thời điểm mọi client đã ngừng gửi request.** Endpoint propagation, keep-alive connections, ingress và external load balancer có thể tạo độ trễ.

Dùng `preStop` sleep như một giải pháp mặc định có thể tốn thời gian dọn dẹp; nếu cần drain, hãy dựa vào observability và hợp đồng deployment. Không đặt một giấc ngủ dài rồi giả định graceful shutdown đã được giải quyết.

## 26. Grace period cần dựa vào hành vi thực

Một cửa sổ shutdown cần đủ cho những thao tác có thể hoàn tất an toàn, nhưng không nên vô hạn.

| Thành phần | Cần tính |
| --- | --- |
| Ngừng nhận traffic | Thời gian propagation và ngừng listener. |
| Request đang chạy | Tail latency, deadline hoặc cancellation. |
| Worker queue | Ack/nack/checkpoint. |
| File và database | Commit/rollback/flush phù hợp. |
| Child process | Signal forwarding, wait, thu trạng thái. |
| Orchestrator | Thời gian preStop, container stop và eventual force kill. |
| Recovery | Khả năng retry idempotent nếu bị cắt giữa chừng. |

Grace period **không phải cam kết được quyền chạy đủ từng giây trong mọi sự cố**. Node crash, OOM kill, process bị SIGKILL hoặc mất nguồn có thể cắt ngang mà không chạy handler/preStop.

### 26.1. Đừng dùng SIGKILL như graceful shutdown

`SIGKILL` không cho app chạy signal handler. Nó có thể làm:

- Mất phần log/output chưa flush.
- Bỏ dở file đang ghi.
- Không giải phóng lock theo logic ứng dụng (dù OS có thể thu hồi kernel resources).
- Không thông báo đến child/grandchild như app định thiết kế.
- Gián đoạn transaction hoặc external API calls.

Trong hệ thống production vẫn cần cưỡng bức khi deadline hết, nhưng phải có **recovery và idempotency**, không coi mọi lần cưỡng bức đều là kết thúc bình thường.

## 27. Tránh giữ pipe khi PID 1 hoặc wrapper đã thoát

Một shell wrapper có thể khởi chạy worker:

```text
PID 1: wrapper
  +-- app
       +-- helper
```

Nếu helper **kế thừa write-end của stdout/stderr pipe**, một process cha đang đọc pipe có thể không nhận EOF khi app đã thoát. Điều này có thể giữ log collector/subprocess supervisor đợi lâu.

Ngược lại, nếu pipe bị đóng quá sớm, logs của helper có thể bị cắt.

### 27.1. Thực hành đúng

- Xác định ai sở hữu stdout/stderr của child.
- Không để descendants không liên quan vô tình giữ pipes.
- Nếu worker cần tiếp tục, cấu hình log và ownership tách biệt.
- Nếu parent cần chờ, đợi **đúng phạm vi công việc**, không chỉ một PID.
- Có bounded buffer/streaming và deadline.
- Không suy rằng “wait PID 1 xong” là mọi output được flush.

Trong container, stdout/stderr thường được runtime thu để cung cấp logs, nhưng ứng dụng vẫn phải xác định encoding, flushing và giới hạn log.

## 28. Mã thoát: vì sao PID 1 có ảnh hưởng tới trạng thái container?

Process chính thường quyết định container exit status theo cách runtime ghi nhận. Một wrapper dễ gây sai nếu:

```sh
#!/bin/sh
myapp
echo "Done"
```

Nếu `myapp` trả nonzero nhưng shell chạy `echo` thành công và kết thúc không bảo toàn mã lỗi, runtime có thể thấy status `0` (tùy cấu hình và `set -e`).

### 28.1. Giữ exit status khi phải giữ wrapper

```sh
#!/bin/sh
myapp
status=$?
printf 'App exit status: %s\n' "$status"
exit "$status"
```

Đây chỉ minh họa một foreground child; nếu `myapp` cần signal forwarding/reaping, wrapper vẫn phải làm nhiều việc hơn. Với một executable, **`exec myapp` thường rõ hơn**.

### 28.2. `exec` giúp status đi thẳng hơn

Khi wrapper dùng:

```sh
exec myapp
```

wrapper không còn là process trung gian nhận return code; ứng dụng làm process chính, nên exit code của ứng dụng được runtime quan sát trực tiếp theo semantics thông thường.

Tuy nhiên `exec` thất bại (binary không có, permission denied, loader missing) cũng cần được chẩn đoán. Một command tìm được qua `PATH` chưa chứng minh dependency native hay quyền thực thi đúng.

## 29. `docker logs` có giúp xác nhận graceful shutdown không?

Logs có thể cho biết ứng dụng **đã ghi câu “Stopping”**, nhưng không chứng minh:

- SIGTERM đã tới mọi worker.
- Worker thực sự ngừng và được wait.
- Database đã commit.
- Không còn descendants ở thời điểm runtime cưỡng bức.
- Mọi logs đã flush trước exit.
- Side effects ngoài cluster không bị trùng.

Một log tốt nên mô tả:

```text
signal_received
readiness_disabled
new_work_stopped
workers_cancelled
workers_reaped
transactions_finalized
shutdown_complete
exit_status
```

Các dòng này phải phản ánh các sự kiện thực đã xảy ra. Không ghi `shutdown_complete` ở **đầu handler** rồi sau đó còn nhiều thao tác chưa xong.

## 30. Quan sát process topology trong container

Một số lệnh chỉ đọc, chạy **bên trong container demo** khi tiện ích có sẵn:

```sh
printf 'My PID: %s\n' "$$"
ps -o pid,ppid,pgid,sid,stat,args
```

`ps` và format flags phụ thuộc image. Một image tối giản có thể không chứa `ps`, `pstree`, `bash`, `sh` hoặc debugging tools.

### 30.1. Trên host Docker, có những công cụ quan sát

Ví dụ syntax **chỉ dành cho container bạn sở hữu**:

```bash
# CHI QUAN SAT, khong lam thay doi container.
# docker inspect --format '{{.Config.Entrypoint}}' pid1-lab-own
# docker inspect --format '{{.Config.Cmd}}' pid1-lab-own
# docker top pid1-lab-own
```

`docker top` cho snapshot process; `docker inspect` cho config/trạng thái. Chúng không chứng minh app có signal handler hoặc mọi children đã được reap.

### 30.2. PID nhìn từ host và container có thể khác

Nếu bạn quan sát `ps` từ host hoặc trong namespace khác, PID/PPID và available processes có thể khác. Đừng lấy PID 1 trong container rồi mặc định nó là PID 1 của **host**. Nếu dùng PID namespace sharing/hostPID thì cần hiểu phạm vi trước khi làm bất kỳ thao tác signal nào.

### 30.3. Không thêm debug tools vô tội vạ vào production image

Cài thêm shell/process tools để debug có thể thay surface tấn công và image size. Có thể dùng debug image/ephemeral container theo quy trình vận hành và quyền phù hợp. Nội dung bài chỉ yêu cầu hiểu các phép quan sát, không triển khai công cụ lên production.

## 31. Phân biệt `docker run --init` và đưa `tini` vào image

Hai cách phổ biến:

| Cách | Ai cung cấp init? | Cần kiểm chứng |
| --- | --- | --- |
| `docker run --init ...` | Runtime/container launcher theo hỗ trợ. | Runtime version/config, behavior forward/reap. |
| `ENTRYPOINT ["/usr/bin/tini", "--", ...]` | Image tự mang binary init. | Binary có thật, version, đường dẫn, flags và supply-chain trust. |
| Compose `init: true` | Compose/runtime theo engine và phiên bản. | Effective config và process tree thật. |
| App tự làm PID 1 | Chính app. | Signal handlers, wait/reaping, graceful workflow. |

**Không chọn theo khẩu hiệu “luôn cần init”**: một ứng dụng có vòng đời đơn giản và đúng có thể chạy trực tiếp làm PID 1. Ngược lại, khi nhiều tiến trình phụ xuất hiện, tiny init là một lớp hỗ trợ hữu ích nhưng không thay ứng dụng quản lý workers.

## 32. Tình huống: shell form làm ứng dụng chỉ bị kill cứng

**Triệu chứng:** Docker stop mất hết grace period; ứng dụng không ghi nhận SIGTERM.

Một Dockerfile có:

```dockerfile
ENTRYPOINT node /app/server.js
```

Các bước chẩn đoán:

1. Xác minh **effective entrypoint** của image, không chỉ Dockerfile nguồn.
2. Quan sát process PID 1 trong container demo.
3. Kiểm tra PID 1 có phải `/bin/sh -c` không.
4. Kiểm tra Node có đăng ký handler SIGTERM hoặc default behavior phù hợp trong namespace không.
5. Nếu shell là trung gian không cần thiết, chuyển sang exec form hoặc wrapper `exec "$@"`.
6. Test stop request và xem app có bắt đầu graceful shutdown trong grace.
7. Nếu Node sinh workers, kiểm tra forwarding/reaping và thời gian hoàn tất.

**Không tăng `docker stop --time` lên rất lớn trước khi biết ai thực nhận signal.**

## 33. Tình huống: dùng exec form rồi vẫn còn zombie

**Triệu chứng:** PID 1 giờ đã là ứng dụng thật, nhưng process list xuất hiện nhiều trạng thái `Z`.

Nguyên nhân có thể:

- App tạo children nhưng không `wait` khi chúng kết thúc.
- Một subprocess launcher tạo grandchildren rồi exit, làm orphan được reparent.
- App xử lý SIGTERM nhưng không xử lý lifecycle children.
- Một supervisor khác được kỳ vọng reap nhưng không thực sự nắm ownership.

Giải pháp:

1. Kiểm tra app có thực sự tạo children không.
2. Kiểm tra PID/PPID trong namespace, khác host view.
3. Kiểm tra wait/reaping theo chính runtime ngôn ngữ.
4. Khi phù hợp, thêm tiny init làm PID 1 hoặc sửa app xử lý child lifecycle.
5. Chạy test với nhiều child kết thúc nhanh.
6. Quan sát zombie count không tăng vô hạn trong thời gian test.

Không cố `kill -9` zombie: nó **đã kết thúc** và cần được reaped.

## 34. Tình huống: Kubernetes dừng Pod nhưng đang phục vụ request

**Triệu chứng:** rollout làm client nhận nhiều lỗi trong lúc ứng dụng đang shutdown.

Chẩn đoán:

- Readiness được chuyển trạng thái kịp thời không?
- Endpoint/ingress/load balancer propagation có độ trễ không?
- `preStop` có ngủ chiếm gần hết grace period không?
- Process có nhận SIGTERM không, hay shell wrapper chặn?
- Ứng dụng có ngừng nhận request mới và drain in-flight không?
- Grace period có đủ theo tail latency không?
- Liveness/auto-restart có gây shutdown chồng không?
- Có retry/idempotency cho requests bị gián đoạn không?

Giải pháp là kết hợp **routing drain + signal handling + bounded shutdown + retry safety**, không chỉ chọn một `terminationGracePeriodSeconds` lớn.

## 35. Tình huống: worker bị bỏ lại khi supervisor thoát

Một app khởi chạy tool nền và thoát trước khi tool kết thúc. Trong container Linux namespace riêng, khi PID 1 kết thúc, những process còn lại trong namespace sẽ bị kernel/runtime dừng theo quy tắc namespace; chúng **không được bảo đảm tiếp tục như daemon độc lập**.

Điều này khác với một shell trên host hoặc một launcher ngoài container, nơi orphan có thể được reparent và tiếp tục chạy.

Nếu công việc cần sống lâu hơn request/app:

- Đừng dựa vào orphan trong cùng PID namespace.
- Dùng worker service, job queue, Kubernetes Job hoặc process manager có ownership riêng.
- Tạo giao thức bàn giao, retry và trạng thái bền vững.
- Không để descendant giữ pipes/locks của app cũ.
- Phân biệt “tách process” với “được quản lý độc lập”.

## 36. Windows containers: không copy nguyên mô hình Linux PID 1

Windows containers dùng cơ chế Windows processes, job objects, service/container lifecycle và shutdown notifications theo nền tảng Windows. Các khái niệm PID namespace init đặc thù Linux, `SIGCHLD`, POSIX `waitpid` và `SIGTERM` **không áp dụng nguyên xi** cho một Windows container.

Nếu entrypoint là PowerShell hoặc CMD trong Windows container:

- Đường gọi chương trình, quoting và exit codes theo PowerShell/CMD/Windows API.
- `Stop-Process`/`TerminateProcess` nhắm process phù hợp, không tự đồng nghĩa terminate descendants.
- Một script PowerShell đợi child chưa chắc xử lý shutdown notification của Windows Service/app như một POSIX SIGTERM.
- Native Windows service cần shutdown protocol/Service Control Manager đúng kiểu nếu được sử dụng.
- Windows Job Object có thể hỗ trợ vòng đời nhóm process theo cấu hình.

**Không viết một shell trap SIGTERM trong Dockerfile Windows rồi kỳ vọng nó hoạt động giống Bash Linux.** Kiểm tra Windows container runtime, base image, process isolation và shutdown mechanism của phiên bản đang triển khai.

## 37. Security và quyền khi điều khiển tín hiệu

Trong một container, tài khoản chạy process có thể không phải root. Việc gửi signal giữa processes trên Linux có quy tắc quyền; Docker/rootless/user namespace có thêm ánh xạ danh tính và giới hạn.

Nguyên tắc:

- Chạy ứng dụng với user ít đặc quyền khi có thể.
- Không thêm `--privileged` chỉ để khiến SIGTERM hoạt động.
- Không đặt `--pid=host` hoặc `hostPID: true` chỉ để dễ debug process tree.
- Không cấp khả năng signal mọi PID trên host để dừng vài workers thuộc app.
- Không dùng PID được client gửi qua API làm target cho `kill`.
- Không đặt credentials trong argv/log dễ quan sát.
- Quản lý PID/process handles từ lúc spawn, không dựa vào tên binary.

Một logic signal sai chạy với quyền cao có thể làm dừng **cả tiến trình không thuộc ứng dụng**. Cần ownership và test phạm vi trước khi triển khai.

## 38. Kiểm thử shutdown: yêu cầu quan sát được, không chỉ thoát được

Một regression test tốt bao gồm:

| Test | Kỳ vọng |
| --- | --- |
| PID 1 có handler SIGTERM | Nhận yêu cầu dừng và bắt đầu shutdown. |
| Exec form không qua shell thừa | App đúng là target signal khi không dùng init. |
| Wrapper `exec "$@"` | Đối số và PID lifecycle đúng. |
| Shell background child | Phát hiện khi wrapper không forward/wait. |
| Có tiny init | Init forward và reap theo tài liệu/cấu hình. |
| Child/grandchild kết thúc nhanh | Không tích tụ zombie. |
| Grandchild giữ stdout pipe | Không khiến shutdown treo vô hạn. |
| App có request đang chạy | Drain, cancel và deadline đúng. |
| Pod có preStop | Hook không ăn hết thời gian app cần. |
| SIGTERM bị bỏ qua | Runtime escalation và recovery làm việc. |
| Forced kill/crash | Retry/transaction/idempotency giữ trạng thái nhất quán. |
| Windows container | Dùng shutdown protocol Windows phù hợp, không giả POSIX. |

### 38.1. Tiêu chí đo lường

- Thời gian từ **stop request** tới lúc app nhận tín hiệu.
- Thời gian từ lúc nhận tín hiệu tới **ngừng nhận việc mới**.
- Số in-flight requests còn lại qua từng thời điểm.
- Thời gian đóng sockets/transactions và wait children.
- Có phải chờ hết grace rồi force kill không?
- Exit code của process chính.
- Zombie count, descendants và pipe close behavior.
- Số side effects bị lặp khi retry.
- Tỷ lệ rollout/drain gây 5xx hoặc job bị mất.

Không chỉ test “container biến mất sau lệnh stop”, vì một container bị SIGKILL cũng sẽ biến mất.

## 39. Quy trình chẩn đoán 10 bước

1. **Xác định platform:** Linux container hay Windows container? Docker, Compose hay Kubernetes? Có PID namespace sharing không?
2. **Đọc effective startup configuration:** `ENTRYPOINT`, `CMD`, wrapper, `SHELL`, init configuration và user.
3. **Quan sát PID 1 thật** trong container demo, bao gồm argv và parent/child topology.
4. **Xác nhận target stop signal** và runtime grace period.
5. **Xác minh handler:** process chính có xử lý shutdown mềm theo runtime/language đúng không?
6. **Xác minh forwarding:** nếu PID 1 là wrapper/init, signal đi đến direct child hay group nào?
7. **Xác minh reaping:** child/grandchild có được wait không, có zombie hay orphan không?
8. **Xác minh stream/handle lifetime:** pipe stdout/stderr, sockets, locks có bị giữ không?
9. **Kiểm tra orchestration:** readiness/drain, Kubernetes preStop, multi-container ordering và deadline.
10. **Test failure modes:** kill cứng, node crash, retry, idempotency, exit code và log/metrics; sửa đúng tầng rồi đo lại.

Nếu bài toán chỉ là một chương trình đơn không tạo children, thường bắt đầu bằng **exec-form ENTRYPOINT + handler SIGTERM đúng**, không cần một hệ init lớn.

## 40. Checklist trước khi đưa container vào production

- [ ] Biết PID 1 thực sự là binary nào?
- [ ] `ENTRYPOINT` dùng exec form khi không cần shell?
- [ ] Nếu có wrapper, dùng `exec "$@"` khi không cần supervise?
- [ ] Không ghép user input vào `sh -c` hoặc `eval`?
- [ ] App đăng ký và xử lý stop signal thích hợp?
- [ ] Handler chỉ yêu cầu dừng, cleanup có deadline?
- [ ] Có ngừng nhận request/job mới khi shutdown?
- [ ] Có chờ, flush và commit/rollback công việc đang chạy?
- [ ] App có spawn child hoặc grandchildren không?
- [ ] Direct child exit status được thu/reaped?
- [ ] Có orphan/zombie do wrapper hoặc app không?
- [ ] Có cần tiny init để forward và reap không?
- [ ] Nếu dùng init, biết nó forward tới direct child hay group?
- [ ] Process group khác process tree đã được phân biệt?
- [ ] Pipe stdout/stderr và file handles không bị descendant giữ vô ý?
- [ ] `STOPSIGNAL` và grace period khớp ứng dụng?
- [ ] Nếu Kubernetes, `preStop` có nằm trong grace budget?
- [ ] Readiness/drain tránh request mới trong shutdown?
- [ ] Có retry và idempotency khi forced kill?
- [ ] Exit status của wrapper/app được báo chính xác?
- [ ] Có test PID namespace và host/container PID khác nhau?
- [ ] Không dùng `--privileged` hoặc hostPID không cần thiết?
- [ ] Windows containers có shutdown logic riêng phù hợp?
- [ ] Có logs/metrics cho signal nhận, workers dừng và shutdown complete?
- [ ] Có regression test stop/grace/forced-kill trên đúng runtime?

## 41. Bài thực hành

### Bài A — PID 1 của ai?

Trong một Linux container có PID namespace riêng, ứng dụng hiển thị PID 1; trên host cùng process có PID 4801. Giải thích vì sao không mâu thuẫn. Nếu container chia sẻ host PID namespace thì giả định nào thay đổi?

### Bài B — Ba trách nhiệm

Một Docker container PID 1 nhận SIGTERM, gửi SIGTERM cho child rồi exit. Child có một grandchild đang xử lý file. Nêu ba điều chưa được bảo đảm: signal forwarding đủ phạm vi, reaping và hoàn tất side effects.

### Bài C — Signal không tự lan

Vẽ cây PID 1 shell → PID 8 web server → PID 21 worker. Runtime gửi SIGTERM cho PID 1. Ai chắc chắn là target trực tiếp? Điều gì cần được thiết kế để PID 8 và 21 cũng bắt đầu graceful shutdown?

### Bài D — PID 1 và default SIGTERM

Vì sao một chương trình làm namespace init không nên dựa hoàn toàn vào default signal disposition? Phân biệt handler SIGTERM, SIGKILL và đặc thù namespace init trên Linux.

### Bài E — Docker exec form

So sánh:

```dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
ENTRYPOINT python -u /app/app.py
```

Phương án nào thường loại bỏ shell trung gian? Vì sao vẫn phải viết signal handler cho ứng dụng thật?

### Bài F — Shell có `-c` dù dùng JSON

Một Dockerfile viết:

```dockerfile
ENTRYPOINT ["/bin/sh", "-c", "python /app/app.py"]
```

Giải thích vì sao exec-form syntax ở đây **vẫn không loại bỏ** shell. Đề xuất cách sửa với wrapper hoặc `exec` tường minh.

### Bài G — `exec "$@"`

Vì sao phải quote `"$@"` thay vì `$@` khi forward arguments? `exec` thay đổi quan hệ PID/PPID thế nào? Điều gì nó **không** làm cho grandchildren?

### Bài H — `CMD` và arguments

Với `ENTRYPOINT ["/usr/local/bin/worker"]` và `CMD ["--mode", "daily"]`, diễn giải argument vector dự kiến của ứng dụng theo exec form. Điều gì khác nếu ENTRYPOINT dùng shell form?

### Bài I — Stop signal Docker

Trình bày các bước từ stop request tới graceful exit hoặc forced termination. Tại sao `STOPSIGNAL SIGTERM` không tự tạo handler và vì sao tăng timeout không sửa shell wrapper không forwarding?

### Bài J — Compose init

`init: true` có thể giúp signal forwarding và zombie reaping như thế nào? Tại sao không kết luận mọi grandchild đều nhận SIGTERM hoặc transaction đã hoàn thành?

### Bài K — Tiny init và systemd

So sánh một tiny init trong container với systemd trên host. Phân biệt vai trò reaping/forwarding và quản lý một tập services có dependencies.

### Bài L — Orphan và zombie

Một helper đã chết nhưng vẫn xuất hiện trạng thái `Z`; một worker còn chạy nhưng parent đã exit. Phân biệt trạng thái và cơ chế xử lý thích hợp. Tại sao gửi SIGKILL cho zombie không giải quyết reaping?

### Bài M — Python graceful stop

Đọc ví dụ Python phần 14. Vì sao handler chỉ đặt cờ? Điều gì xảy ra nếu phần công việc thật đang kẹt vô hạn trong native call? Cần xây deadline và cancellation ở đâu?

### Bài N — Node.js server

Một Node process đăng ký `process.on("SIGTERM", ...)` rồi chỉ log mà không đóng HTTP server. Nó có nhất thiết thoát không? Đề xuất shutdown sequence đúng, bao gồm requests đang chạy và worker children.

### Bài O — Go cancellation

`signal.NotifyContext` chuyển signal thành cancellation như thế nào? Vì sao `exec.CommandContext` không mặc định bảo đảm dừng mọi grandchildren của process được gọi?

### Bài P — Bash trap

Đánh giá pattern `trap 'kill "$child"' TERM; myapp &; wait`. Nêu các race và lỗi có thể có về PID, wait bị gián đoạn, process group và grandchildren. Vì sao nên dùng tiny init/supervisor khi phức tạp?

### Bài Q — Process group khác cây

Một app có hai descendants, một còn PGID của app và một đã tạo session mới. Nếu init forward signal tới PGID ban đầu, hai descendants có chắc cùng nhận không? Có nên gọi kill group dựa trên một PID đoán không?

### Bài R — PID 1 thoát

Khi namespace init của Linux container thoát, những processes còn lại trong namespace được xử lý thế nào? Vì sao không dựa vào orphan trong cùng container để chạy worker độc lập lâu dài?

### Bài S — Exit status wrapper

Một shell wrapper chạy `myapp` thất bại rồi `echo Done` và kết thúc. Runtime có thể thấy code nào? Viết cách lưu `$?` và `exit` đúng, sau đó giải thích vì sao `exec myapp` đơn giản hơn khi không cần shell.

### Bài T — Pipe và EOF

Một grandchild vẫn giữ đầu ghi stdout khi main process đã exit. Vì sao bộ đọc pipe có thể chưa nhận EOF? Cần quản lý FD inheritance/logging và đợi đúng đối tượng thế nào?

### Bài U — Kubernetes preStop

Pod có `terminationGracePeriodSeconds: 30`, `preStop` mất 25 giây. Có nên giả định ứng dụng còn đủ 30 giây nhận SIGTERM? Giải thích grace budget và nguy cơ forced stop.

### Bài V — Readiness và drain

Kubernetes đã đánh dấu Pod terminating nhưng một client vẫn gửi request qua keep-alive. Những tầng nào có thể tạo delay? Thiết kế readiness/draining/deadline/idempotency phù hợp.

### Bài W — Multi-container Pod

Một Pod gồm application và một sidecar xử lý logs. Có thể kết luận cả hai nhận stop signal cùng thời điểm không? Những yếu tố platform/version và sidecar lifecycle nào phải xác minh?

### Bài X — Windows container

Vì sao `SIGCHLD`, POSIX PID namespace init và `trap SIGTERM` không được áp dụng nguyên văn cho Windows container? So sánh Windows process/Job Object/shutdown protocol và PowerShell/CMD.

### Bài Y — Case study tổng hợp

Một container Linux chạy Python server qua `sh -c`, server sinh workers, Kubernetes có preStop sleep dài. Rollout thường mất hết grace rồi force kill, một số messages bị xử lý lặp.

Thiết kế phương án:

1. Kiểm tra PID 1 và effective ENTRYPOINT.
2. Đổi sang exec form hoặc wrapper `exec "$@"`.
3. Đăng ký handler SIGTERM cho server.
4. Ngừng nhận message mới và dùng readiness/drain.
5. Gửi cancellation tới workers và wait/reap.
6. Cân nhắc tiny init nếu có orphan/zombie.
7. Đặt grace budget gồm cả preStop.
8. Sửa idempotency/ack semantics cho messages.
9. Đo stop timeline, exit codes và forced-kill rate.
10. Test sự cố crash/kill mà không tác động container sản xuất.

Giải thích tại sao chỉ thêm `init: true` hoặc chỉ tăng `terminationGracePeriodSeconds` đều không đủ.

**Kết quả cần đạt:** người học hiểu được **PID 1 của Linux PID namespace**, sự khác nhau giữa `ENTRYPOINT` exec/shell form và wrapper dùng `exec "$@"`, biết vì sao SIGTERM không tự lan xuống descendants, phân biệt signal forwarding với wait/reaping, lý do dùng tiny init và giới hạn của nó; hiểu Docker stop/Compose init/Kubernetes preStop/grace/readiness, đặc thù Windows container; đồng thời có thể kiểm tra startup topology, quản lý shutdown/exit status/worker cancellation và kiểm chứng dừng container một cách an toàn, không làm mất dữ liệu hoặc dừng nhầm tiến trình.
