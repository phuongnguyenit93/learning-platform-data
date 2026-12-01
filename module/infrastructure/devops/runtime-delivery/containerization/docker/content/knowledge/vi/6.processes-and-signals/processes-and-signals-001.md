# PID 1 trong container và trách nhiệm thu gom tiến trình con

Trong Docker, container thường được xem là một “ứng dụng đóng gói sẵn”. Nhưng ở góc nhìn Linux, container chủ yếu là **nhóm tiến trình được cô lập bằng namespace và được quản lý tài nguyên qua cgroups**. Khi một ứng dụng trong container tạo tiến trình con, nhận tín hiệu dừng hoặc bị lỗi, hành vi của **PID 1** quyết định container có thể kết thúc gọn gàng và có để lại tiến trình *zombie* hay không.

Bài học thuộc chương **Tiến trình và tín hiệu** của module Docker về triển khai và vận hành. Hiểu PID 1 giúp bạn viết Dockerfile và entrypoint đúng, chọn cơ chế chạy nhiều tiến trình khi thật sự cần, sử dụng `docker stop`/`docker kill` có chủ đích, cấu hình Compose, giới hạn PID và xử lý lỗi khi hệ thống không dừng, mất dữ liệu hoặc tích lũy zombie. Những nguyên tắc này hỗ trợ vận hành ổn định, kiểm soát tài nguyên và giảm rủi ro khi sử dụng image từ chuỗi cung ứng phần mềm.

## 1. PID 1 trong container thực chất là gì?

Linux gán **Process ID (PID)** để quản lý tiến trình. Với **PID namespace**, cùng một tiến trình có thể mang PID khác nhau tùy namespace được quan sát. Một container Linux được Docker chạy với PID namespace riêng theo mặc định; tiến trình đầu tiên trong namespace đó thường có **PID 1** khi nhìn từ bên trong container.

Ví dụ, với một container Nginx:

~~~bash
docker run -d --name pid1-nginx nginx:alpine
docker exec pid1-nginx ps
docker inspect pid1-nginx --format 'host-pid={{.State.Pid}}'
~~~

Trong output `docker exec ... ps`, tiến trình chính Nginx hoặc trình bao/entrypoint trung gian sẽ xuất hiện tại PID 1, tùy image thực tế. Trong output `docker inspect`, `.State.Pid` là PID của tiến trình chính từ góc nhìn **Linux host của Docker Engine**. Nếu dùng Docker Desktop, “host” của Engine có thể là Linux VM; số PID này không nhất thiết là một tiến trình Windows/macOS có cùng số.

Dọn container thử nghiệm:

~~~bash
docker rm -f pid1-nginx
~~~

### 1.1. Vì sao PID 1 đặc biệt?

PID 1 trong mỗi PID namespace được kernel coi là tiến trình **init** của namespace ấy. Nó có các đặc tính cần lưu ý:

- **Vòng đời:** khi tiến trình init của PID namespace kết thúc, Linux kết thúc các tiến trình còn lại trong namespace đó. Vì thế, không thể coi các tiến trình con là độc lập với vòng đời container sau khi PID 1 thoát.
- **Tín hiệu:** PID 1 có quy tắc đặc biệt với những tín hiệu mà hành động mặc định vốn sẽ kết thúc tiến trình; nếu ứng dụng PID 1 chưa cài đặt signal handler phù hợp, nó có thể không chấm dứt trước một `SIGTERM` như một tiến trình thông thường.
- **Thu gom tiến trình con:** khi tiến trình cha chết, những tiến trình con còn sống có thể được gán cha mới là init của PID namespace hoặc một **child subreaper** được đăng ký. Tiến trình được nhận làm cha phải xử lý việc thu gom những con đã thoát.
- **Kết thúc có trật tự:** trong container thường có một tiến trình chính chịu trách nhiệm điều phối shutdown, dừng nhận yêu cầu mới, đóng kết nối và giải phóng tài nguyên.

“PID 1” ở đây là **vai trò trong PID namespace**, không nhất thiết là chương trình `systemd` hay một hệ thống init đầy đủ. Một tiến trình ứng dụng như Node.js, Java, Python hoặc Nginx hoàn toàn có thể là PID 1. Một init nhỏ như **Tini** cũng có thể làm PID 1 rồi khởi động ứng dụng bên dưới.

### 1.2. PID namespace khác container và VM như thế nào?

Docker Engine chạy Linux container bằng các cơ chế của Linux kernel. Container có thể có PID namespace riêng, còn máy ảo Linux có kernel của hệ điều hành khách. Nếu Docker chạy trong WSL 2 hoặc VM trên Windows/macOS, tiến trình PID 1 của container vẫn thuộc **PID namespace trong kernel Linux phía Docker Engine**, không phải PID 1 của toàn bộ Windows/macOS host.

Có thể thay đổi kiểu chia sẻ PID namespace bằng các tùy chọn như `--pid=host` hoặc `pid: "host"`, nhưng khi ấy mức cô lập PID khác mặc định. **Không sử dụng chia sẻ PID với host chỉ để sửa lỗi zombie hoặc xem tiến trình**; hãy chẩn đoán và sửa cách quản lý vòng đời của ứng dụng trước.

## 2. Vòng đời một tiến trình con: fork, exec, exit và wait

Khi chương trình tạo tiến trình con, Linux duy trì quan hệ **cha–con**. Trên Linux, quy trình thường liên quan đến `fork()`/`clone()` để tạo tiến trình mới và `execve()` để nạp chương trình khác vào một tiến trình. Khi tiến trình con kết thúc bằng `exit` hoặc do tín hiệu, kernel vẫn phải giữ một phần thông tin trạng thái để cha nhận kết quả kết thúc.

Tiến trình cha thường gọi `wait()`/`waitpid()` hoặc API tương ứng để nhận exit status và **thu gom (reap)** tiến trình con đã thoát. `SIGCHLD` thường được kernel gửi để báo một tiến trình con đã thay đổi trạng thái, nhưng **nhận tín hiệu thôi chưa đồng nghĩa đã thu gom**: chương trình vẫn cần xử lý trạng thái con đúng cách, trừ những cơ chế đặc biệt được cấu hình có chủ đích.

~~~mermaid
flowchart TD
    P["Tiến trình cha"] -->|"fork / spawn"| C["Tiến trình con đang chạy"]
    C -->|"exit / bị tín hiệu kết thúc"| Z["Con đã thoát<br/>còn trạng thái zombie"]
    Z -->|"cha gọi wait / waitpid"| R["Được reap<br/>PID/trạng thái được giải phóng"]
    P -->|"cha chết trước khi con kết thúc"| O["Con trở thành orphan"]
    O -->|"reparent tới subreaper<br/>hoặc init của PID namespace"| I["Cha mới"]
    I -->|"con thoát, cha mới wait"| R
~~~

Sơ đồ giản lược: trong một số trường hợp Linux có thể tránh để lại zombie nếu `SIGCHLD` được đặt thành `SIG_IGN` một cách tường minh hoặc sử dụng `SA_NOCLDWAIT`. Tuy nhiên, với ứng dụng thông thường, **gọi wait đúng cách** vẫn là hành vi nền tảng cần hiểu và kiểm chứng.

### 2.1. Zombie là gì?

**Zombie** là tiến trình **đã kết thúc thực thi**, nhưng cha chưa thu thập exit status. Zombie không tiếp tục chạy CPU và cũng không còn là ứng dụng sống, nhưng vẫn chiếm một mục quản lý tiến trình/PID cho tới khi được reap.

Nếu cha liên tục sinh tiến trình con mà không reap, số zombie có thể tăng, làm cạn hạn mức PID hoặc gây lỗi tạo tiến trình (`fork`/`spawn` thất bại). Tình trạng này có thể xuất hiện khi script tạo background job, ứng dụng chạy tác vụ ngoài bằng `subprocess`, worker process chết bất thường hoặc chương trình làm cha không xử lý `SIGCHLD`/`wait`.

### 2.2. Orphan khác zombie như thế nào?

**Orphan (tiến trình mồ côi)** là tiến trình **vẫn có thể đang chạy** nhưng tiến trình cha ban đầu đã chết. Kernel sẽ gán nó về một cha khác: **subreaper** phù hợp nếu có, hoặc init trong PID namespace. Khi orphan đó sau này kết thúc, cha mới có trách nhiệm reap.

Một zombie có thể tồn tại dù cha **vẫn đang sống**. Đây là khác biệt rất quan trọng:

| Trường hợp | Tiến trình con còn chạy? | Cha ban đầu còn sống? | Ai có thể reap? |
|---|---|---|---|
| Con đang chạy bình thường | Có | Có | Cha sẽ wait khi con kết thúc |
| **Zombie** vì cha quên wait | Không | Có | **Cha đang sống** phải xử lý; init bên ngoài không thể tự wait thay cho con của cha đó |
| **Orphan** vì cha chết | Có hoặc đã thoát | Không | Cha mới nhận nuôi: init hoặc subreaper |
| Orphan đã thoát, được init/subreaper thu gom | Không | Không | Init/subreaper gọi wait để hoàn tất |

Vì vậy, khi nói **“PID 1 phải thu gom tiến trình con”**, cần hiểu đúng: PID 1 cần reap **những tiến trình nó trực tiếp làm cha** và **những tiến trình mồ côi được nhận nuôi**. Nó **không thể tùy ý wait** một child vẫn thuộc quyền quản lý của một tiến trình cha khác còn sống.

### 2.3. Subreaper giải quyết vấn đề gì?

Linux hỗ trợ cơ chế **child subreaper**: một tiến trình có thể đăng ký bằng `prctl(PR_SET_CHILD_SUBREAPER, ...)` để nhận nuôi các tiến trình cháu/chắt bị mồ côi trong cây tiến trình. Khi đó, trách nhiệm reap có thể nằm ở subreaper gần nhất, không nhất thiết chuyển thẳng tới PID 1.

Các trình quản lý tiến trình và init nhỏ có thể dùng cơ chế này khi cần. Tuy nhiên, trong mô hình Docker phổ biến với **Tini làm PID 1**, bản thân PID 1 đã có vai trò nhận nuôi và thu gom orphan trong namespace; không cần tự triển khai một init đầy đủ chỉ để có hành vi này.

## 3. PID 1, tín hiệu Linux và quy trình dừng Docker

**Signal** là thông báo do kernel hoặc tiến trình khác gửi tới một tiến trình. Các tín hiệu quan trọng khi chạy container gồm:

| Tín hiệu | Ý nghĩa điển hình | Ứng xử mong muốn |
|---|---|---|
| `SIGTERM` | Yêu cầu tiến trình kết thúc có trật tự | Ứng dụng ngừng nhận việc mới, hoàn tất/dừng công việc dở, đóng tài nguyên |
| `SIGINT` | Thường phát sinh khi người dùng nhấn Ctrl+C trong terminal tương tác | Dừng theo logic mà ứng dụng đã cài đặt |
| `SIGQUIT` | Thường dùng cho yêu cầu quit hoặc lấy thông tin debug tùy ứng dụng | Phụ thuộc chương trình; có thể tạo core dump hoặc được xử lý riêng |
| `SIGHUP` | Tín hiệu thường được nhiều daemon dùng cho reload cấu hình, nhưng không bắt buộc | Chỉ reload nếu ứng dụng có hỗ trợ |
| `SIGCHLD` | Thông báo trạng thái tiến trình con thay đổi | Cha cần kiểm tra/reap child thích hợp |
| `SIGKILL` | Yêu cầu kernel chấm dứt ngay tiến trình | Không thể catch, block hoặc xử lý cleanup trong tiến trình bị kill |

Không nên mặc định mọi ứng dụng đều hỗ trợ reload qua `SIGHUP` hoặc graceful shutdown trong cùng một khoảng thời gian. Phải kiểm tra tài liệu và hành vi thực tế của tiến trình được đóng gói.

### 3.1. `docker stop` làm gì?

Khi bạn chạy:

~~~bash
docker stop my-container
~~~

Docker yêu cầu tiến trình chính của container dừng bằng **stop signal** được cấu hình (mặc định thường là `SIGTERM`, có thể được image đặt qua `STOPSIGNAL` hoặc cấu hình tạo container). Docker chờ một **grace period**; nếu tiến trình không kết thúc, Docker buộc kết thúc bằng `SIGKILL`.

Trong môi trường Linux container, thời gian chờ mặc định thường là **10 giây** khi không có cấu hình khác; có thể chủ động đặt thời gian chờ cho một lần stop:

~~~bash
docker stop -t 20 my-container
~~~

Lệnh yêu cầu chờ tối đa 20 giây. Khoảng chờ cần đủ cho ứng dụng kết thúc kết nối, flush buffer hoặc hoàn tất công việc an toàn. Docker Engine gửi stop signal đến **tiến trình chính/PID 1 của container**; không có bảo đảm rằng tín hiệu này tự truyền tới tất cả tiến trình con/cháu theo cách ứng dụng mong đợi.

~~~mermaid
sequenceDiagram
    participant CLI as docker CLI
    participant E as Docker Engine
    participant P1 as PID 1 / init
    participant APP as Ứng dụng
    CLI->>E: docker stop -t 20
    E->>P1: Stop signal (thường SIGTERM)
    P1->>APP: Chuyển tiếp nếu có cơ chế phù hợp
    APP-->>P1: Đóng kết nối, flush, thoát
    P1-->>E: PID 1 kết thúc
    Note over E,P1: Nếu hết grace period mà chưa thoát
    E->>P1: SIGKILL (ép dừng)
~~~

Cần phân biệt:

- `docker stop`: **thử dừng mềm**, sau đó ép dừng nếu hết thời gian chờ.
- `docker kill <container>`: mặc định gửi **SIGKILL**, không cho ứng dụng cơ hội dọn dẹp trong tiến trình.
- `docker kill --signal=SIGTERM <container>`: gửi tín hiệu chỉ định nhưng **không tự thực hiện toàn bộ quy trình chờ rồi SIGKILL của `docker stop`**.
- `docker restart`: áp dụng quy trình dừng rồi khởi động lại **cùng container**, không cập nhật image hay cấu hình đã tạo.

**Hệ quả vận hành:** dùng `docker kill` mặc định để “cho nhanh” có thể khiến ứng dụng chưa ghi xong dữ liệu, chưa đóng kết nối hay chưa hoàn tất transaction. Khi không cần ép dừng khẩn cấp, ưu tiên quy trình dừng có thời gian chờ được đo và cấu hình hợp lý.

### 3.2. Vì sao một ứng dụng làm PID 1 đôi khi không phản ứng với SIGTERM?

Trên Linux, PID 1 có **xử lý tín hiệu đặc biệt**: nhiều tín hiệu vốn có hành động mặc định là kết thúc sẽ bị bỏ qua nếu PID 1 chưa thiết lập handler tương ứng. Do đó, tiến trình chạy tốt ở PID khác có thể dừng khác đi khi đặt trực tiếp ở PID 1.

Ngoài ra, nếu PID 1 là **shell wrapper** còn ứng dụng thật chạy phía sau, tín hiệu gửi đến shell **không đương nhiên được forward** tới ứng dụng. Kết quả có thể là:

1. Docker gửi `SIGTERM` đến shell PID 1.
2. Shell không forward tín hiệu cho tiến trình con đang chạy, hoặc không xử lý signal theo mong đợi.
3. Ứng dụng không được yêu cầu shutdown mềm, tiếp tục chạy hoặc bị kết thúc khi container bị ép dừng.
4. Docker hết grace period và gửi `SIGKILL`.

Ngay cả khi thêm một init nhỏ, nếu phần tử ngay sau init là shell wrapper không forward tín hiệu xuống ứng dụng thì **chưa chắc** vấn đề graceful shutdown đã được giải quyết. Cần kiểm tra **toàn bộ cây tiến trình**, không chỉ xem có bật `--init` hay không.

## 4. Dockerfile, ENTRYPOINT, CMD và lựa chọn PID 1

Hai dạng thường gặp của `CMD`/`ENTRYPOINT` trong Dockerfile:

~~~dockerfile
# Exec form: truyền argv trực tiếp, không tự bọc bằng shell
CMD ["python", "-u", "/app/server.py"]

# Shell form: về bản chất chạy thông qua shell mặc định
CMD python -u /app/server.py
~~~

**Exec form** giúp tránh lớp `/bin/sh -c` không cần thiết. Nếu không có init/wrapper khác, tiến trình ứng dụng có thể trực tiếp làm PID 1 và nhận tín hiệu Docker gửi tới container.

**Shell form** được thực thi qua shell (thường `/bin/sh -c` trên Linux). Tùy shell và dạng lệnh, shell có thể tối ưu bằng `exec` cho lệnh cuối, nhưng **không nên dựa vào tối ưu ngầm** để bảo đảm hành vi signal. Những script có pipeline, lệnh phụ hoặc chạy background thường giữ shell trong cây tiến trình.

Nếu thật sự cần script entrypoint để chuẩn bị môi trường, có thể dùng:

~~~sh
#!/bin/sh
set -eu

# Công việc chuẩn bị cần thiết, ví dụ tạo thư mục tạm
mkdir -p /tmp/app-runtime

# Thay tiến trình shell bằng ứng dụng; giữ PID hiện tại
exec "$@"
~~~

Với Dockerfile:

~~~dockerfile
ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["python", "-u", "/app/server.py"]
~~~

Dòng `exec "$@"` thay chính tiến trình shell bằng lệnh ứng dụng nhận được từ `CMD` hoặc tham số lúc chạy container. Vì không còn một shell wrapper thừa, tín hiệu gửi tới PID 1 sẽ đến ứng dụng trực tiếp (nếu không có init đứng trước). **Ứng dụng vẫn phải có khả năng xử lý tín hiệu đúng**; dùng `exec` không tự viết thay signal handler.

Không nên dùng `&` để đưa server chính chạy nền rồi để shell thoát ngay. Nếu tiến trình PID 1 kết thúc, container sẽ kết thúc, bất kể người viết script nghĩ server con “đã chạy nền”.

## 5. Thực hành A — Chứng minh tác động của shell wrapper tới SIGTERM

Thí nghiệm này dùng Python chuẩn, hai script entrypoint và một Dockerfile nhỏ. Bạn sẽ so sánh một shell PID 1 **không forward SIGTERM** với một entrypoint dùng **exec** để ứng dụng nhận SIGTERM.

Điều kiện: Docker Engine đang chạy ở chế độ Linux container. Tạo một thư mục lab, ví dụ `pid1-lab`, với các file sau. Trên Windows, lưu script `.sh` với **LF** để tránh lỗi `/bin/sh^M`.

### 5.1. Tạo file `signal_demo.py`

~~~python
import os
import signal
import time

stopping = False

def on_term(signum, frame):
    global stopping
    print(f"got={signal.Signals(signum).name} pid={os.getpid()}", flush=True)
    stopping = True

signal.signal(signal.SIGTERM, on_term)
print(f"service-start pid={os.getpid()} ppid={os.getppid()}", flush=True)

while not stopping:
    time.sleep(0.2)

print("graceful-cleanup-complete", flush=True)
~~~

Ứng dụng log PID và PPID, cài handler cho SIGTERM, rồi kết thúc gọn khi nhận tín hiệu.

### 5.2. Tạo file `bad-entrypoint.sh`

~~~sh
#!/bin/sh
python -u /app/signal_demo.py &
child=$!
wait "$child"
~~~

Script cố tình chạy Python nền rồi chờ bằng `wait`. Shell là tiến trình bao ngoài; ví dụ này **không cài handler hoặc forward SIGTERM** tới Python. Cần xem nó như lỗi thiết kế để học, không dùng cho production.

### 5.3. Tạo file `good-entrypoint.sh`

~~~sh
#!/bin/sh
set -eu
exec python -u /app/signal_demo.py
~~~

Ở đây `exec` thay shell bằng Python. Nếu container không dùng init riêng, ứng dụng Python trở thành PID 1 và nhận stop signal trực tiếp.

### 5.4. Tạo file `Dockerfile`

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY signal_demo.py bad-entrypoint.sh good-entrypoint.sh ./
RUN chmod 755 /app/bad-entrypoint.sh /app/good-entrypoint.sh
ENTRYPOINT ["/app/bad-entrypoint.sh"]
~~~

Build một image từ bốn file:

~~~bash
docker build -t pid1-lab:dev .
~~~

Image nhỏ này chỉ phục vụ minh họa. Khi phát hành thật, cần kiểm soát phiên bản/digest image nền, kiểm tra dependency và cân nhắc chạy bằng user không phải root; bài lab giữ tối thiểu các thành phần để dễ quan sát hành vi tiến trình.

### 5.5. Chạy entrypoint chưa đúng

~~~bash
docker run -d --name pid1-bad pid1-lab:dev
docker exec pid1-bad ps
docker logs pid1-bad
docker stop -t 3 pid1-bad
docker logs pid1-bad
docker inspect pid1-bad --format 'exit={{.State.ExitCode}}'
~~~

Ở `docker exec pid1-bad ps`, thường thấy shell ở PID 1 và Python là tiến trình con. Khi stop, Docker gửi SIGTERM tới **shell**. Python có thể **không log `got=SIGTERM` hay `graceful-cleanup-complete`** vì shell không forward tín hiệu. Sau grace period 3 giây, container có thể bị ép dừng bằng SIGKILL; trạng thái/exit code phụ thuộc phản ứng thực tế của shell và kernel.

Điểm cần kiểm chứng là **Python có nhận SIGTERM và dọn dẹp được không**, không phải chỉ nhìn thấy container đã chuyển sang Exited.

Dọn container này:

~~~bash
docker rm pid1-bad
~~~

### 5.6. Chạy entrypoint đúng bằng `exec`

Chỉ thay entrypoint khi tạo container mới:

~~~bash
docker run -d --name pid1-good --entrypoint /app/good-entrypoint.sh pid1-lab:dev
docker exec pid1-good ps
docker logs pid1-good
docker stop -t 3 pid1-good
docker logs pid1-good
docker inspect pid1-good --format 'exit={{.State.ExitCode}}'
~~~

Ở container này, thông thường `ps` cho thấy Python làm PID 1. Log sau khi stop dự kiến có:

~~~text
got=SIGTERM pid=1
graceful-cleanup-complete
~~~

Handler đặt `stopping=True` và vòng lặp thoát; ứng dụng có cơ hội kết thúc trước khi hết grace period. Nếu môi trường hoặc phiên bản image thay đổi làm log khác đi, hãy dựa vào `ps`, log và exit code để giải thích.

Dọn container:

~~~bash
docker rm pid1-good
~~~

**Tự giải thích:** cả hai container đều dùng **cùng image**. Vì sao quy trình stop khác nhau khi chỉ đổi entrypoint? Nguyên nhân nằm ở cây tiến trình, việc **ai giữ PID 1** và **ai thực sự nhận SIGTERM**, chứ không nằm ở BuildKit, volume hay network.

## 6. Thực hành B — Zombie, orphan và khả năng reap của init

Thí nghiệm tiếp theo chứng minh rằng **init nhỏ có thể thu gom tiến trình mồ côi khi chúng kết thúc**. Để tránh tạo nhiều zombie, script chỉ sinh **một** tiến trình cháu có thời gian sống ngắn.

### 6.1. Viết `orphan_demo.py`

Đặt file sau trong **cùng thư mục lab**:

~~~python
import os
import time

child = os.fork()
if child == 0:
    # Tiến trình con trung gian: sinh một cháu rồi thoát sớm
    grandchild = os.fork()
    if grandchild == 0:
        time.sleep(2)
        os._exit(0)
    os._exit(0)

# Cha đợi con trực tiếp để tránh tạo zombie từ chính con đó
os.waitpid(child, 0)
print(f"service pid={os.getpid()}; orphan grandchild created", flush=True)

# Không gọi wait cho cháu đã được nhận nuôi bởi init/subreaper
while True:
    time.sleep(1)
~~~

Sơ đồ cây tiến trình lúc bắt đầu và sau khi cha trung gian thoát:

~~~mermaid
flowchart LR
    A["Ứng dụng Python"] -->|"fork"| B["Con trung gian"]
    B -->|"fork"| C["Cháu chạy 2 giây"]
    B --> D["Con trung gian thoát"]
    C --> E["Orphan được nhận nuôi"]
    E --> F["Thoát"]
    F --> G{"Cha mới có reap?"}
    G -->|Có| H["Không để lại zombie"]
    G -->|Không| I["Zombie tồn tại cho đến khi cha mới reap/thoát"]
~~~

Trong trường hợp Python **là PID 1**, cháu mồ côi sẽ được chuyển về Python, nhưng Python trong ví dụ cố tình không `wait` cho cháu. Sau khi cháu thoát, zombie có thể tồn tại. Với `--init`, PID 1 là init nhỏ và Python là tiến trình con; cháu mồ côi được nhận nuôi rồi reap bởi init nhỏ.

### 6.2. Rebuild image để có script mới

Sửa lệnh `COPY` trong Dockerfile ở mục 5 thành:

~~~dockerfile
COPY signal_demo.py orphan_demo.py bad-entrypoint.sh good-entrypoint.sh ./
~~~

Sau đó build lại:

~~~bash
docker build -t pid1-lab:dev .
~~~

### 6.3. So sánh hai container

Chạy một container **không init** và một container **có init**:

~~~bash
docker run -d --name orphan-no-init --entrypoint python pid1-lab:dev -u /app/orphan_demo.py
docker run -d --name orphan-with-init --init --entrypoint python pid1-lab:dev -u /app/orphan_demo.py
~~~

Đợi qua thời gian ngủ 2 giây của cháu rồi quan sát:

~~~bash
docker exec orphan-no-init ps -o pid,ppid,stat,args
docker exec orphan-with-init ps -o pid,ppid,stat,args
docker logs orphan-no-init
docker logs orphan-with-init
~~~

Kỳ vọng khi môi trường hỗ trợ các cột `ps` của BusyBox/Alpine:

- **orphan-no-init:** Python làm PID 1 và có thể xuất hiện một tiến trình đã thoát ở trạng thái `Z`/`<defunct>`, với PPID đã chuyển về 1. Python không gọi wait cho cháu được nhận nuôi.
- **orphan-with-init:** init nhỏ (thường Tini do Docker cung cấp khi bật `--init`) làm PID 1; Python là tiến trình con của init. Khi cháu mồ côi kết thúc, init thu gom nên không còn zombie ấy.

Nếu `ps -o ...` không có các cột như mong đợi trên image khác, có thể dùng `docker exec <name> ps` rồi xem trạng thái qua `/proc/<pid>/status` đối với PID đang nghi vấn. Trạng thái phụ thuộc thời điểm lấy mẫu và khả năng xử lý của init; hãy kiểm tra log trước khi kết luận lab đã chạy đúng.

Dọn hai container:

~~~bash
docker rm -f orphan-no-init orphan-with-init
~~~

**Phạm vi của `--init`:** init chỉ có thể reap những tiến trình **trực tiếp thuộc cây con mà nó có quyền đợi**, gồm orphan được nhận nuôi. Nếu một tiến trình cha bên dưới init **vẫn còn sống nhưng không wait child của chính nó**, zombie của child ấy **vẫn thuộc cha đó**. Không thể giải quyết mọi zombie bằng cách bật `--init`. Phải sửa hành vi tạo/reap child của ứng dụng khi nguyên nhân nằm trong chính ứng dụng.

## 7. Ba giải pháp quản lý PID 1 và tiến trình con

### 7.1. Chạy một ứng dụng làm PID 1 và tự quản lý child

Chọn cách này khi ứng dụng có thể:

- Bắt và xử lý `SIGTERM` phù hợp trong vai trò PID 1.
- Reap các child do chính nó tạo (ví dụ `waitpid`, `subprocess.wait` hoặc worker supervisor).
- Thoát với exit code đúng, đóng kết nối và giải phóng tài nguyên.
- Không để tiến trình phụ chạy ngoài vòng đời ứng dụng.

Dockerfile thường có dạng:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY server.py .
CMD ["python", "-u", "/app/server.py"]
~~~

Đây chỉ là khung mẫu; `server.py` phải tự thực hiện logic signal/reaping khi cần. Nếu ứng dụng không tạo child hay orphan, chạy trực tiếp PID 1 có thể đủ. Nhưng **không nên suy từ “một Dockerfile có một CMD” rằng chắc chắn không có child**: web server có thể tự tạo worker, subprocess, thread hoặc tiến trình trợ giúp.

### 7.2. Sử dụng init nhỏ: `--init`, Tini hoặc dumb-init

Docker cung cấp tùy chọn:

~~~bash
docker run --init --rm alpine:3.21 sh -c 'echo pid-of-shell=$$; ps'
~~~

Với `--init`, Docker chèn một init nhỏ làm PID 1, sau đó chạy lệnh ứng dụng như tiến trình con. Công việc điển hình của init nhỏ là:

- Chuyển tiếp các tín hiệu phù hợp tới tiến trình ứng dụng trực tiếp.
- Wait và reap các orphan/zombie được nhận nuôi để tránh tích lũy trạng thái chết.
- Chuyển exit status phù hợp để Docker Engine biết ứng dụng kết thúc thế nào.

**Giới hạn:** init nhỏ không tự sửa logic `subprocess` bị rò rỉ, không tự forward signal xuyên qua shell wrapper kém thiết kế, không tạo thêm bản sao dữ liệu, và không thay thế healthcheck/restart policy. Những init như Tini và dumb-init có thể khác về cách xử lý process group, tùy cờ/cấu hình, nên phải kiểm tra hành vi thực tế của image và lệnh khởi chạy.

Với Docker Compose:

~~~yaml
services:
  app:
    image: your-registry/your-app:1.0.0
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 20s
    restart: unless-stopped
~~~

File minh họa dùng tên image thay thế; cần đổi thành image thật có trong môi trường. `init: true` yêu cầu runtime dùng init nhỏ. `stop_signal` chỉ định tín hiệu dừng; `stop_grace_period` cho thời gian ứng dụng shutdown trước khi bị ép dừng. `restart: unless-stopped` quản lý khởi động lại container khi phù hợp, **không tự sửa zombie hoặc cập nhật image**.

### 7.3. Dùng supervisor khi thật sự cần nhiều tiến trình

Phần lớn ứng dụng có thể tách thành **nhiều container**, ví dụ ứng dụng web và Redis chạy trong các service Compose khác nhau, mỗi container có vòng đời riêng. Nếu một container bắt buộc phải chạy nhiều daemon liên quan mật thiết, cần một process supervisor phù hợp để:

- Khởi động và theo dõi các tiến trình.
- Forward signal và dừng các tiến trình đúng thứ tự.
- Thu gom child/orphan.
- Báo exit code và trạng thái sức khỏe phù hợp.
- Kiểm soát log và shutdown timeout.

Một shell script tự viết có `&` và `wait` đôi khi đủ cho lab, nhưng khi vận hành nhiều tiến trình thì lỗi signal forwarding, xử lý exit và zombie rất dễ xảy ra. Đừng đưa một hệ thống init nặng vào container chỉ vì quen quản trị VM nếu không có yêu cầu rõ ràng.

## 8. PID 1 và những cấu hình Docker/Compose liên quan

| Cấu hình/lệnh | Tác động đến quá trình dừng và reaping | Không làm được điều gì? |
|---|---|---|
| `docker run --init ...` | Đưa init nhỏ thành PID 1 để forward signal và reap orphan | Không tự wait thay cho cha còn sống bị lỗi |
| `init: true` trong Compose | Yêu cầu cùng ý tưởng cho container của service | Không tự sửa shell wrapper không forward signal |
| Exec-form `ENTRYPOINT`/`CMD` | Tránh lớp shell không cần thiết, giúp xác định tiến trình chính | Không tự bảo đảm ứng dụng có signal handler |
| `exec "$@"` trong entrypoint script | Thay shell bằng ứng dụng trong cùng PID | Không tự reap child do ứng dụng sinh |
| `STOPSIGNAL SIGTERM` trong Dockerfile | Đặt stop signal mặc định trong metadata image | Không tự triển khai graceful shutdown |
| `docker stop -t 20` | Cho tiến trình thời gian dừng mềm trước khi ép dừng | Không gửi signal đến từng child nếu PID 1 không quản lý |
| `stop_grace_period: 20s` trong Compose | Quy định khoảng chờ khi Compose dừng service | Không thay thế logic xử lý signal trong ứng dụng |
| `--pids-limit 100` | Giới hạn số task/PID trong phạm vi cgroup theo cấu hình | Không thu gom zombie; giới hạn quá thấp có thể chặn worker |
| `docker stats` và `docker top` | Quan sát tài nguyên/tiến trình | Không tự sửa tiến trình lỗi |
| Healthcheck và restart policy | Phát hiện tình trạng dịch vụ/điều khiển một số hành vi restart | Không tự chữa rò rỉ PID khi PID 1 vẫn sống |

Nếu cần cấu hình giới hạn PID trong Compose, có thể dùng `pids_limit` (tính khả dụng tùy môi trường chạy):

~~~yaml
services:
  app:
    image: your-registry/your-app:1.0.0
    init: true
    pids_limit: 100
    stop_grace_period: 20s
~~~

Giới hạn PID là **biện pháp hạn chế tác động**, không phải sửa lỗi thiết kế. Docker `stats` thường báo số task/PID (có thể tính cả thread), vì vậy con số này không phải lúc nào cũng đúng bằng số dòng tiến trình nhìn thấy qua một lệnh `ps` đơn giản.

## 9. Quan sát và xử lý sự cố liên quan PID 1

### 9.1. Lệnh chẩn đoán cơ bản

Khi có container tên `my-app`:

~~~bash
docker ps -a
docker top my-app
docker exec my-app ps
docker exec my-app sh -c 'cat /proc/1/status'
docker logs --tail 100 my-app
docker inspect my-app --format 'pid={{.State.Pid}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'
docker stats --no-stream
~~~

Một số image tối giản không cài `ps` hoặc shell. Khi đó, có thể dùng log, `docker top`, `docker inspect` hoặc công cụ chẩn đoán được phép trong môi trường tương ứng; không nên sửa image production trực tiếp chỉ để cài thêm gói debug.

Trong `/proc/<pid>/status`, trường `State` dùng các ký hiệu như `S` (sleeping), `R` (running), `Z` (zombie). Trường `PPid` cho biết cha nhìn từ PID namespace đang quan sát. Có thể kiểm tra danh tính tiến trình PID 1:

~~~bash
docker exec my-app sh -c 'cat /proc/1/comm; cat /proc/1/task/1/children'
~~~

Tệp `children` thể hiện các PID con trực tiếp của PID 1 ở thời điểm đọc, không có nghĩa mọi tiến trình thuộc container đều là con trực tiếp. Đừng kết luận có zombie chỉ vì thấy nhiều child; phải xem **trạng thái của từng child** và biết tiến trình cha nào có trách nhiệm wait.

### 9.2. Bảng nhận diện nguyên nhân

| Triệu chứng | Khả năng thường gặp | Cách xác minh/giải quyết |
|---|---|---|
| `docker stop` chờ hết thời gian rồi container bị ép dừng | PID 1 không nhận/xử lý SIGTERM; shell wrapper không forward; shutdown bị treo | Xem PID 1, process tree, log; dùng exec form hoặc sửa handler/supervisor |
| Ứng dụng không ghi log graceful shutdown | Signal đến shell/init nhưng không đến ứng dụng, hoặc app không có handler | So sánh log và cây tiến trình; thử lab good/bad entrypoint |
| Container liên tục tăng số zombie `Z` | Cha tạo child nhưng không wait; orphan không được reap | Xác định PPID của zombie; sửa cha tương ứng, cân nhắc init cho orphan |
| Bật `--init` nhưng vẫn còn zombie | Cha trực tiếp của zombie vẫn sống và chưa wait | Chẩn đoán logic spawn/wait của app; init không thể reap child không thuộc nó |
| Không tạo thêm process/worker được | Vượt giới hạn PID/cgroup, zombie tích lũy hoặc cạn tài nguyên | `docker stats`, `ps`, hạn mức cgroups; sửa rò rỉ và điều chỉnh giới hạn có căn cứ |
| Lệnh `docker exec` thất bại trong container đang quá tải | Không còn chỗ cho task mới, daemon/runtime lỗi, container đã dừng | Kiểm tra `docker ps -a`, log và tài nguyên từ ngoài container; hạn chế thao tác xóa dữ liệu |
| `docker kill` làm mất dữ liệu chưa flush | SIGKILL không cho tiến trình cleanup | Dùng `docker stop` với grace phù hợp; ứng dụng thiết kế persistence/backup tốt |
| Container thoát dù một worker vẫn đang chạy | PID 1 đã thoát, làm namespace/container kết thúc | Giữ tiến trình điều phối sống, giám sát worker, xử lý vòng đời và exit code |
| Cấu hình `stop_grace_period` dài nhưng vẫn dừng cưỡng bức | Ứng dụng không shutdown, có lệnh treo hoặc signal forwarding sai | Đo thời gian thoát, kiểm tra nguồn tín hiệu, sửa logic trước khi tăng timeout |

Khi chẩn đoán hãy lần theo **PID 1 → cây tiến trình → signal nhận được → thao tác wait/reap → exit code → giới hạn tài nguyên**. Tránh dùng `docker rm -f` để che lỗi lặp lại trong production; ép xóa container chỉ loại bỏ đối tượng hiện tại, không giải quyết logic sinh zombie ở bản triển khai kế tiếp.

## 10. Bài tập tổng hợp và tiêu chí hoàn thành

**Tình huống:** một dịch vụ web trong container tạo worker để xử lý tác vụ. Mỗi lần cập nhật, `docker stop` chờ lâu rồi dịch vụ bị ép dừng. Sau nhiều giờ chạy, số tiến trình zombie tăng; cuối cùng không tạo được worker mới. Nhóm vận hành định “thêm `--init` là xong”. Hãy đưa ra phương án giải thích, đo lường và sửa đúng nguyên nhân.

Thực hiện các bước sau:

1. **Xác định PID 1:** xem `docker exec ... ps` và `/proc/1/comm`; phân biệt PID trong container với PID từ phía Engine host.
2. **Kiểm tra tín hiệu:** dùng lab mục 5 so sánh `bad-entrypoint.sh` với `good-entrypoint.sh`; ghi log trước/sau `docker stop -t 3`.
3. **Quan sát zombie:** dùng lab mục 6 tạo orphan duy nhất; so sánh trạng thái khi có và không có `--init`. Xác định tại sao zombie được reap khác nhau.
4. **Phân biệt nguyên nhân:** nếu zombie có PPID là tiến trình ứng dụng **đang sống**, cần bổ sung `wait`/`waitpid` trong ứng dụng hoặc trình quản lý worker; nếu là orphan được init nhận nuôi, init phải reap.
5. **Thiết kế triển khai:** viết Dockerfile dùng exec form hoặc wrapper có `exec`; quyết định có cần `init: true` trong Compose không; đặt stop grace period và PID limit theo đo lường thực tế.
6. **Kiểm tra vòng đời:** gửi yêu cầu dừng, xác nhận log cleanup, exit code, không còn zombie mới, dữ liệu được flush và các dịch vụ liên quan có thể reconnect bình thường.
7. **Nêu phương án vận hành:** theo dõi PID count, log và trạng thái dịch vụ; kiểm soát image nền/dependency, quyền tiến trình và tài nguyên; chuẩn bị rollback khi cập nhật phá vỡ shutdown hoặc quản lý worker.

| Minh chứng | Câu hỏi phải trả lời |
|---|---|
| Kết quả `docker exec ... ps` và `/proc/1/status` | PID 1 là ai? Tiến trình con có PPID và trạng thái nào? |
| Log của lab bad/good sau SIGTERM | Tín hiệu đi tới tiến trình nào? Có cleanup không? |
| Kết quả lab orphan có/không `--init` | Init đã reap orphan ra sao? Có giải quyết zombie thuộc cha còn sống không? |
| Cấu hình Dockerfile/Compose đã chỉnh | Vì sao exec form, `init: true`, stop grace period và pids_limit phù hợp? |
| Quan sát sau nhiều vòng start/stop | Số zombie có còn tăng? Container dừng đúng timeout và exit code không? |
| Kế hoạch backup và kiểm soát image | Cách hạn chế mất dữ liệu/gián đoạn khi buộc cập nhật hoặc rollback? |

Ba câu hỏi tự đánh giá cốt lõi:

- **Một tiến trình zombie có còn chạy code không?** Không. Nó đã thoát; còn thông tin trạng thái để cha có thể wait.
- **Bật `--init` có sửa mọi trường hợp zombie không?** Không. Init có thể reap orphan được nhận nuôi, nhưng không thể wait thay một cha đang sống chưa thu gom con của chính nó.
- **Dùng `exec` có thay thế hoàn toàn init không?** Không. `exec` giúp tránh shell wrapper thừa và khiến tín hiệu đi đúng tiến trình; nếu ứng dụng tạo orphan hoặc không reap child, vẫn cần thiết kế quản lý tiến trình phù hợp.

Khi bạn giải thích được **ai là PID 1, tín hiệu từ Docker đi đâu, tiến trình nào phải gọi wait và khi nào init nhỏ là cần thiết**, bạn đã nắm được nền tảng xử lý vòng đời Linux container. Những kiến thức này hỗ trợ lựa chọn Dockerfile, Compose, healthcheck, giới hạn tài nguyên và chiến lược cập nhật an toàn, đặc biệt khi ứng dụng có worker process hoặc shutdown phức tạp.
