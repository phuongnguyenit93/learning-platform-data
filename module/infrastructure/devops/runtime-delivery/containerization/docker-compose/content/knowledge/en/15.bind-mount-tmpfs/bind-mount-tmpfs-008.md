# Sử dụng tmpfs cho dữ liệu tạm thời theo khả năng hỗ trợ

Trong chương **Bind mount và tmpfs** của module Docker Compose, không phải mọi dữ liệu phát sinh khi container chạy đều cần tồn tại trên ổ đĩa. File đệm, kết quả xử lý trung gian, socket, file tạm hoặc dữ liệu phiên làm việc ngắn hạn thường có vòng đời khác hẳn cơ sở dữ liệu và file người dùng tải lên. Với Docker Engine chạy container Linux, **tmpfs mount** là một lựa chọn để cấp vùng lưu trữ tạm thời có vòng đời gắn với container, không phải dữ liệu bền vững của stack.

Docker Compose có thể khai báo tmpfs cho service, nhưng cần hiểu **điều kiện nền tảng hỗ trợ, giới hạn bộ nhớ, quyền ghi, vòng đời dữ liệu và bảo mật**. Nhầm tmpfs với named volume hoặc bind mount dễ làm mất dữ liệu sau `restart`, khiến ứng dụng lỗi vì thiếu file, hoặc tạo cấu hình tưởng “chỉ ở RAM nên tuyệt đối bí mật” trong khi môi trường thực tế còn có swap, quyền truy cập process và cơ chế quản lý secret riêng.

Sau bài học, bạn có thể chọn đúng giữa **tmpfs**, **named volume**, **bind mount** và lớp ghi của container; khai báo tmpfs bằng Compose; quan sát dữ liệu trước/sau restart; kiểm tra khả năng hỗ trợ của Docker Engine; và đưa tmpfs vào một stack phát triển/kiểm thử tích hợp có thể tái tạo mà không dùng nó cho dữ liệu cần giữ lâu dài.

## 1. Tmpfs là gì và giải quyết bài toán nào?

Trên Linux, `tmpfs` là một filesystem tạm thời được quản lý bởi kernel. Dữ liệu của nó có thể sử dụng bộ nhớ và, tùy cấu hình host, **có thể được swap ra thiết bị lưu trữ**. Docker cho phép gắn tmpfs vào một đường dẫn **bên trong container Linux**, chẳng hạn `/run/scratch` hoặc `/tmp`.

Các đặc tính vận hành quan trọng:

- **Không gắn với thư mục host tùy ý**: khác bind mount `./cache:/cache`, tmpfs không yêu cầu một đường dẫn host để cất nội dung.
- **Không phải named volume bền vững**: file trong tmpfs không được giữ như dữ liệu volume qua lần container dừng và khởi động lại.
- **Phạm vi từng container**: hai container cùng có tmpfs tại `/run/scratch` không có nghĩa chúng cùng nhìn thấy dữ liệu; đó là **hai mount độc lập**.
- **Có giới hạn tài nguyên**: file tạm tiêu thụ bộ nhớ và có thể gây áp lực lên giới hạn memory/cgroup và host; không nên mặc định coi tmpfs là vô hạn.
- **Có ranh giới hỗ trợ**: Docker tmpfs mount dành cho **Linux containers**; nó không phải một cách lưu trữ tương đương cho Windows containers. Với Docker Desktop chạy Linux containers, tmpfs nằm trong môi trường Linux mà Docker vận hành, và hành vi cụ thể còn tùy backend/phiên bản.

Những trường hợp phù hợp có thể gồm: thư mục scratch khi giải nén/xử lý dữ liệu trung gian, file tạm của ứng dụng, một số runtime cache có thể tạo lại, hoặc thư mục làm việc ngắn hạn của bài kiểm thử. **Không** nên dùng tmpfs cho thư mục dữ liệu chính của PostgreSQL, Redis persistence, upload cần giữ, nhật ký audit bắt buộc hoặc artifact cần tồn tại sau lần container dừng.

### Vòng đời tmpfs gắn với container

~~~mermaid
flowchart TD
    C["Compose khai báo tmpfs /run/scratch"] --> S["Container bắt đầu chạy"]
    S --> W["Ứng dụng tạo file tạm"]
    W --> R{"Chuyện gì xảy ra?"}
    R -->|"Container đang chạy"| A["File còn trong tmpfs của container"]
    R -->|"Stop / restart / remove"| L["Dữ liệu tmpfs không được giữ"]
    L --> N["Start lại / container mới"]
    N --> E["Ứng dụng phải tạo lại file tạm cần thiết"]
    P["Named volume /data"] --> V["Dữ liệu có thể được giữ qua restart và recreate"]
~~~

Một lưu ý dễ gây nhầm: nếu script khởi động **tự tạo lại** `/run/scratch/ready.txt` sau restart, việc nhìn thấy file đó **không chứng minh** tmpfs đã giữ dữ liệu. Muốn kiểm tra tính tạm thời, hãy tạo một **file đánh dấu thủ công**, không nằm trong script khởi động, rồi xem nó có biến mất sau lần dừng/restart hay không.

## 2. So sánh tmpfs, named volume, bind mount và writable layer

| Lựa chọn | Nguồn dữ liệu | Vòng đời điển hình | Chia sẻ giữa container? | Dùng khi |
| --- | --- | --- | --- | --- |
| **Tmpfs** | Filesystem tạm do kernel quản lý | Mất khi container dừng; mount mới khi chạy lại | **Không tự chia sẻ** giữa các container | Scratch, cache không cần lưu, file tạm |
| **Named volume** | Dữ liệu do Docker Engine quản lý | Thường giữ qua `stop`, `restart`, `down` và tạo lại container | Có thể gắn vào nhiều container nếu cấu hình và ứng dụng cho phép | Dữ liệu DB, trạng thái cần giữ, artifact bền vững |
| **Bind mount** | Thư mục/file trên host hoặc môi trường daemon | Dữ liệu tồn tại theo vòng đời đường dẫn host | Có thể gắn cùng nguồn vào nhiều container | Source code dev, file cấu hình, đầu vào/đầu ra trên host |
| **Writable layer** | Lớp ghi riêng của container | Tồn tại cùng đối tượng container, có thể mất khi container bị xóa/tạo lại | Không mặc định chia sẻ | File tạm ít yêu cầu đặc biệt; không dùng cho dữ liệu bền vững |

**Tmpfs không phải “named volume lưu vào RAM”.** Named volume có tên, được quản lý và thường giữ dữ liệu sau khi xóa container; tmpfs là mount tạm của **một container**. Đặt cùng `target` ở hai service không biến chúng thành kho chung.

### Minh họa bằng Compose

~~~yaml
services:
  app:
    image: alpine:3.20
    tmpfs:
      - /run/scratch
    volumes:
      - app_data:/data
      - ./host-input:/mnt/input:ro

volumes:
  app_data: {}
~~~

Ba đường dẫn trong `app` khác hẳn nhau:

- `/run/scratch` là **tmpfs**; nội dung tạm, gắn với container.
- `/data` là **named volume** `app_data`; có thể giữ qua lần container bị thay thế.
- `/mnt/input` là **bind mount read-only** từ thư mục `./host-input` trên host; thay đổi bên host có thể được container nhìn thấy theo cơ chế chia sẻ file của nền tảng.
  
Dòng `:ro` ở bind mount chỉ định mount đó **không cho ghi từ container**; nó không khiến tmpfs hoặc named volume cũng trở thành read-only.

## 3. Điều kiện hỗ trợ trước khi chọn tmpfs

Không nên giả định một tệp Compose có `tmpfs` sẽ chạy giống nhau trên mọi máy. Trước khi đưa vào tài liệu triển khai hoặc CI, hãy kiểm tra các điều kiện sau.

### 3.1. Container Linux hay Windows?

- **Docker Engine với Linux containers**: tmpfs được hỗ trợ trong môi trường Linux phù hợp. Có thể dùng trên Linux host hoặc Docker Desktop đang chạy Linux containers.
- **Docker Desktop**: cần xem Docker đang chạy loại container nào và Linux backend/VM hiện có. Chức năng nằm ở môi trường Docker Linux, không phải một thư mục RAM “tự nhiên” của Windows/macOS host.
- **Windows containers**: không giả định `tmpfs` dùng được như trên Linux; nếu workflow cần Windows containers, phải thiết kế cách lưu tạm tương ứng và xác minh tài liệu/runtime của nền tảng.
- **Docker Engine chạy từ xa**: mount do daemon ở **máy từ xa** tạo. Việc gõ lệnh `docker compose` trên laptop không khiến tmpfs nằm trong môi trường filesystem của laptop.
- **Rootless, user namespace hoặc sandbox hạn chế**: quyền mount, cgroup, memory và một số tùy chọn của filesystem có thể bị giới hạn theo hệ thống. Khả năng tạo tmpfs cần được thử ngay trên môi trường thực.

Lệnh kiểm tra nền tảng:

~~~bash
docker compose version
docker info
docker context show
~~~

`docker info` cho biết thông tin daemon, bao gồm loại hệ điều hành/container runtime; `docker context show` giúp xác định bạn đang điều khiển Engine nào. Không cần thay đổi daemon chỉ để hoàn thành bài lab nếu nền tảng hiện tại chưa hỗ trợ: trường hợp đó, ghi nhận giới hạn và chọn thiết kế có thể chạy trên nền tảng được hỗ trợ.

### 3.2. Kiểm tra tính tương thích Compose

~~~bash
docker compose config -q
docker compose config
~~~

`config` phát hiện nhiều lỗi cú pháp hoặc trường cấu hình không hợp lệ **trước khi tạo container**. Tuy nhiên, `config` PASS **không chứng minh** daemon/kernel thực sự mount được tmpfs; cần tạo container rồi kiểm tra mount ở runtime.

Một số tùy chọn tmpfs (ví dụ kích thước, mode và các cờ mount) phụ thuộc phiên bản Compose/Engine, cách khai báo và hệ điều hành. Trên môi trường có yêu cầu tương thích rộng, hãy thử **cú pháp đơn giản** trước, kiểm tra lệnh `docker compose config` và `docker compose up`, rồi chỉ thêm tùy chọn nâng cao khi đã xác nhận hỗ trợ.

### 3.3. Không dùng tmpfs để che giấu thiếu bộ nhớ

Một tmpfs đặt kích thước tối đa không có nghĩa lượng bộ nhớ đó đã được cấp sẵn hoặc host chắc chắn có thể đáp ứng. Khi ứng dụng ghi dữ liệu, kernel dùng tài nguyên bộ nhớ/swap theo chính sách; nếu vượt giới hạn tmpfs, lỗi có thể là `No space left on device`; nếu chịu áp lực bộ nhớ/cgroup, ứng dụng còn có thể bị OOM-kill hoặc ảnh hưởng tới service khác.

Vì vậy cần theo dõi cả **kích thước file tạm**, **mức sử dụng bộ nhớ của container** và **tài nguyên host**. Với CI chạy đồng thời nhiều stack, mỗi container có tmpfs riêng và các mức dùng bộ nhớ cộng dồn là vấn đề cần tính trước.

## 4. Cách khai báo tmpfs trong Docker Compose

### 4.1. Dạng ngắn ở cấp service

Cách đơn giản:

~~~yaml
services:
  app:
    image: alpine:3.20
    tmpfs:
      - /run/scratch
      - /tmp/work
~~~

Khi tạo container, Docker gắn tmpfs vào hai điểm đích riêng biệt. Không cần khai báo một volume cấp project cho `/run/scratch`; nó **không phải named volume**.

Dạng `tmpfs` giúp người đọc thấy ý định “thư mục này dùng để lưu tạm”. Tuy nhiên, nếu ứng dụng phải ghi vào `/run/scratch`, hãy xem quyền thực tế của mount và user đang chạy trong container. Đường dẫn tmpfs có thể che nội dung đã nằm sẵn ở vị trí đó trong image.

### 4.2. Dạng dài trong `volumes`, có giới hạn kích thước

Trên các phiên bản Docker Compose hỗ trợ mount long syntax, có thể dùng `type: tmpfs`:

~~~yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: tmpfs
        target: /run/scratch
        tmpfs:
          size: 16777216
~~~

Giá trị `16777216` là **16 MiB tính theo byte**. Tham số này giới hạn kích thước tối đa của filesystem tạm; nó không phải lệnh cấp trước 16 MiB RAM. Ngoài `size`, một số phiên bản/nền tảng hỗ trợ cấu hình mode hoặc mount options; cần đọc tài liệu của đúng Compose/Engine và kiểm tra runtime. Không nên đặt đồng thời hai khai báo mount khác loại vào cùng `target` `/run/scratch` của một service.

**Hai ví dụ ở mục 4 là hai phương án thay thế**, không phải hai đoạn phải nối lại trong một service.

### 4.3. Quyền, mode và user của container

Một service có thể chạy bằng UID không đặc quyền:

~~~yaml
services:
  app:
    image: alpine:3.20
    user: "10001:10001"
    tmpfs:
      - /run/scratch
~~~

Dòng `user` chỉ định danh tính của tiến trình, **không bảo đảm** mọi tmpfs target được tạo với owner/mode mà tiến trình này ghi được. Với một mount tmpfs có quyền phù hợp, UID đó có thể tạo file; với mount có mode/owner không tương thích, nó sẽ nhận `Permission denied`.

Kiểm tra trước bằng `id`, `ls -ldn`, `mount` hoặc `stat` trong container, rồi đặt mode/ownership bằng một cơ chế khởi tạo phù hợp nếu cần. Các tùy chọn `mode` trong tmpfs mount có tính đặc thù theo hỗ trợ runtime/Compose; đừng chỉnh quyền toàn filesystem thành `777` chỉ để che giấu một lỗi quyền chưa được xác minh.

Nếu cần cho nhiều tiến trình cộng tác trên cùng tmpfs **trong một container**, thiết kế owner/group, umask, ACL hoặc cờ mount thích hợp. Điều đó **không** làm tmpfs được chia sẻ sang container khác.

## 5. Lab: quan sát tmpfs mất dữ liệu nhưng named volume và bind mount giữ lại

Ta xây dựng một stack Compose có hai service chạy Alpine Linux:

- **`app`** ghi một marker khi khởi động vào `/run/scratch` (**tmpfs**), duy trì file trạng thái trong `/data` (**named volume**) và đọc một file đầu vào từ `/mnt/input` (**bind mount read-only**). App có healthcheck để xác minh nó đã chuẩn bị các đường dẫn.
- **`observer`** cũng có tmpfs tại **chính đường dẫn `/run/scratch`** nhưng là mount **khác, độc lập**. Nó cùng network với app, nhờ đó bạn thấy rõ “cùng mạng/cùng đường dẫn” vẫn không đồng nghĩa “cùng filesystem”.
- Compose tạo network `labnet` để hai container nhận diện service theo tên; không cần publish cổng vì bài lab chỉ chạy lệnh kiểm tra bằng `docker compose exec`.

### 5.1. Điều kiện và cấu trúc file

Cần Docker Engine chạy Linux containers và Docker Compose CLI v2. Trên Windows/macOS, chọn Docker Desktop chế độ Linux containers hoặc môi trường tương đương hỗ trợ tmpfs.

Tạo thư mục lab:

~~~text
compose-tmpfs-lab/
├── compose.yaml
└── host-input/
    └── notice.txt
~~~

Tạo file `host-input/notice.txt` chứa:

~~~text
Host input survives container restart.
~~~

Bạn có thể tạo thư mục/file bằng trình soạn thảo. Với Bash:

~~~bash
mkdir -p host-input
printf '%s\n' 'Host input survives container restart.' > host-input/notice.txt
~~~

Với PowerShell:

~~~powershell
New-Item -ItemType Directory -Force host-input
Set-Content -Path host-input/notice.txt -Value "Host input survives container restart."
~~~

Các lệnh này chỉ dùng **trong thư mục lab do người học tự tạo**. Không ghi dữ liệu thử nghiệm vào thư mục có dữ liệu quan trọng.

### 5.2. File `compose.yaml` hoàn chỉnh

~~~yaml
name: tmpfs-lab

services:
  app:
    image: alpine:3.20
    environment:
      APP_MODE: "${APP_MODE:-lab}"
    command:
      - sh
      - -ec
      - |
        echo "boot marker from current start" > /run/scratch/boot.marker
        if [ ! -f /data/persist.marker ]; then
          echo "persistent marker" > /data/persist.marker
        fi
        exec tail -f /dev/null
    tmpfs:
      - /run/scratch
    volumes:
      - app_data:/data
      - ./host-input:/mnt/input:ro
    networks:
      - labnet
    healthcheck:
      test:
        - CMD-SHELL
        - "test -f /run/scratch/boot.marker && test -f /data/persist.marker && test -r /mnt/input/notice.txt"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  observer:
    image: alpine:3.20
    command: ["sh", "-c", "exec tail -f /dev/null"]
    tmpfs:
      - /run/scratch
    networks:
      - labnet

networks:
  labnet: {}

volumes:
  app_data: {}
~~~

**Lý do chọn thiết kế này:**

| Thành phần | Ý định |
| --- | --- |
| `name: tmpfs-lab` | Giúp nhận diện container, network và named volume của project. |
| `app.tmpfs: /run/scratch` | Lưu dữ liệu chỉ cần trong thời gian container chạy. |
| `app.volumes: app_data:/data` | Giữ marker bền vững qua restart/tạo lại container. |
| `./host-input:/mnt/input:ro` | Cấp dữ liệu đầu vào từ host ở chế độ chỉ đọc. |
| `observer.tmpfs: /run/scratch` | Chứng minh cùng đường dẫn trong hai container vẫn là hai tmpfs riêng. |
| `APP_MODE` | Minh họa biến môi trường Compose; không quyết định vòng đời mount. |
| `labnet` | Cho hai container chung network; **không** làm tmpfs trở thành tài nguyên chung. |
| `healthcheck` | Kiểm tra app đã có các file kỳ vọng; không phải test bảo mật hay chứng minh persistence. |

Các service Alpine chạy root trong lab để tập trung vào **vòng đời lưu trữ** và tránh yêu cầu init ownership cho named volume. Với ứng dụng thật, nên dùng UID/GID không đặc quyền và kiểm tra quyền ghi từng mount, thay vì giữ root theo thói quen.

**Tại sao không có `ports`?** Hai container không cung cấp dịch vụ HTTP cho host; việc publish cổng không giúp kiểm tra tmpfs. Nếu thêm service web thực tế, bạn vẫn cần quản lý port, network, healthcheck và biến môi trường riêng theo yêu cầu của hệ thống đó.

### 5.3. Kiểm tra cấu hình và khởi động

Chạy trong thư mục `compose-tmpfs-lab`:

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose up -d --wait
docker compose ps -a
~~~

`config -q` kiểm tra cấu hình cơ bản. `config` hiển thị các mount và cấu hình sau nội suy; nó **không tạo tmpfs**. `up -d --wait` tạo/khởi động hai container và chờ các trạng thái running/healthy theo healthcheck. Nếu phiên bản Compose không hỗ trợ `--wait`, dùng `docker compose up -d` rồi kiểm tra `ps`/`logs`.

Kết quả dự kiến:

- `app` ở trạng thái running và healthcheck có thể chuyển thành healthy sau khi command tạo `boot.marker`/`persist.marker`.
- `observer` ở trạng thái running; nó không tự có `boot.marker` của app.
- Named volume `tmpfs-lab_app_data` và network `tmpfs-lab_labnet` thường được tạo, trừ khi tên project bị ghi đè hoặc cấu hình khác.
- Thư mục host `host-input` vẫn nằm trên host và được bind vào `/mnt/input` của app.

Nếu `app` không healthy, xem `docker compose logs app` và kiểm tra source bind mount có tồn tại trước khi chạy không.

## 6. Thí nghiệm A: kiểm tra loại filesystem và ba dữ liệu

### 6.1. Xác nhận tmpfs thật sự được mount

~~~bash
docker compose exec app sh -c 'id; mount | grep "/run/scratch"; df -h /run/scratch'
docker compose exec app sh -c 'ls -ld /run/scratch /data /mnt/input'
docker compose exec app sh -c 'cat /run/scratch/boot.marker; cat /data/persist.marker; cat /mnt/input/notice.txt'
~~~

Trong môi trường hỗ trợ tmpfs, `mount` thường có dòng gắn loại `tmpfs` tại `/run/scratch`, và `df -h` hiển thị filesystem cùng dung lượng tương ứng. `df` không thể thay thế quan sát bộ nhớ/cgroup: nó chủ yếu cho thấy dung lượng filesystem, không phải tất cả áp lực RAM/swap.

Đoạn `cat` đọc ba vị trí:

1. `/run/scratch/boot.marker` thuộc tmpfs, do command của `app` tạo mỗi lần start.
2. `/data/persist.marker` thuộc named volume, chỉ tạo nếu file chưa tồn tại.
3. `/mnt/input/notice.txt` là file của host được bind read-only vào container.

Bạn có thể kiểm tra mount mà không làm thay đổi dữ liệu:

~~~bash
docker compose ps -q app
docker volume ls --filter "label=com.docker.compose.project=tmpfs-lab"
docker network ls --filter "label=com.docker.compose.project=tmpfs-lab"
~~~

Sử dụng container ID thực do lệnh đầu tiên trả về để gọi `docker container inspect <APP_CONTAINER_ID>`. Khi inspect, xem `HostConfig.Tmpfs` (với tmpfs cấu hình dạng tương ứng), `Mounts` và các trường cấu hình mount được Engine cung cấp; biểu diễn có thể khác nhau theo cú pháp và phiên bản Engine. Đối với named volume/bind mount, các trường như `Type`, `Source`, `Destination` và `RW` giúp xác định chính xác nơi lưu dữ liệu.

### 6.2. Thử ghi vào tmpfs

~~~bash
docker compose exec app sh -c 'echo "temporary data" > /run/scratch/manual.marker'
docker compose exec app sh -c 'cat /run/scratch/manual.marker'
~~~

Lệnh ghi dự kiến thành công vì lab chạy root và tmpfs được mount writable. Hãy nhớ file `manual.marker` **không có trong script khởi động**; vì thế nó là marker đáng tin cậy để quan sát sau restart.

### 6.3. Thử bind mount read-only

~~~bash
docker compose exec app sh -c 'cat /mnt/input/notice.txt'
docker compose exec app sh -c 'echo "should fail" > /mnt/input/blocked.txt'
~~~

Lệnh đọc thành công; lệnh ghi thứ hai **dự kiến thất bại** với lỗi như `Read-only file system`. Đây là tình huống chủ động để chứng minh mount mode, không phải lý do chạy `chmod 777` trên thư mục host.

Nếu yêu cầu ghi vào bind mount là thật, cần thiết kế mount `rw` và đánh giá quyền host/UID/GID. Trong lab này, file đầu vào chỉ cần đọc nên `:ro` là lựa chọn đúng.

## 7. Thí nghiệm B: tmpfs không chia sẻ giữa các container

Cả `app` và `observer` có một mount tại **`/run/scratch`**. Kiểm tra file chỉ có trong app:

~~~bash
docker compose exec app sh -c 'test -f /run/scratch/manual.marker && echo "app has marker"'
docker compose exec observer sh -c 'if [ -e /run/scratch/manual.marker ]; then echo "unexpected shared marker"; else echo "observer has no marker"; fi'
~~~

Kết quả mong đợi:

~~~text
app has marker
observer has no marker
~~~

Để tạo dữ liệu trong tmpfs của observer:

~~~bash
docker compose exec observer sh -c 'echo "observer only" > /run/scratch/observer.marker'
docker compose exec observer sh -c 'cat /run/scratch/observer.marker'
docker compose exec app sh -c 'if [ -e /run/scratch/observer.marker ]; then echo shared; else echo isolated; fi'
~~~

Kết quả cuối dự kiến là `isolated`.

**Vì sao?** Docker tạo **hai tmpfs mount riêng**. Tên đường dẫn giống nhau chỉ có nghĩa mỗi container có một đường dẫn như nhau. Việc hai service cùng tham gia network `labnet` chỉ hỗ trợ giao tiếp mạng/DNS giữa container, **không tạo ra một filesystem dùng chung**.

Nếu thật sự cần nhiều container cùng đọc/ghi một dữ liệu, cân nhắc named volume, bind mount hoặc storage service được thiết kế để chia sẻ, với quyền truy cập và đồng bộ dữ liệu phù hợp. **Đừng đổi sang tmpfs** chỉ vì muốn truy cập nhanh khi yêu cầu thực là chia sẻ trạng thái bền vững.

## 8. Thí nghiệm C: restart làm mất file tạm, nhưng volume vẫn còn

Sau thí nghiệm A/B, chạy:

~~~bash
docker compose restart app
docker compose ps -a
~~~

Container `app` được dừng và khởi động lại. Dữ liệu thuộc tmpfs cũ không được giữ; Docker mount một filesystem tạm mới cho lần chạy tiếp. Script khởi động sẽ tạo lại `boot.marker`. Kiểm tra:

~~~bash
docker compose exec app sh -c 'if [ -e /run/scratch/manual.marker ]; then echo "unexpected: still here"; else echo "tmpfs marker disappeared"; fi'
docker compose exec app sh -c 'test -f /run/scratch/boot.marker && echo "boot marker recreated"'
docker compose exec app sh -c 'test -f /data/persist.marker && echo "volume marker persisted"'
docker compose exec app sh -c 'cat /mnt/input/notice.txt'
~~~

Dự kiến:

~~~text
tmpfs marker disappeared
boot marker recreated
volume marker persisted
Host input survives container restart.
~~~

Đây là trọng tâm của bài học:

- `manual.marker` được tạo thủ công **trong tmpfs** nên biến mất sau restart.
- `boot.marker` có lại vì **application startup script tạo mới**, không phải tmpfs đã giữ dữ liệu.
- `persist.marker` còn vì nó nằm trong **named volume**.
- `notice.txt` còn vì nó thuộc **bind mount nguồn host**.

Nếu container chết bất ngờ hoặc bị OOM-kill rồi được restart tự động, bạn cũng **không được dựa vào tmpfs để phục hồi trạng thái**. Thiết kế ứng dụng phải chịu được việc thư mục tạm trống khi tiến trình khởi động.

### So sánh `restart` với `up` tạo lại container

`docker compose restart app` khởi động lại **container hiện có**; nhưng tmpfs vẫn là dữ liệu tạm và không được giữ. Khi đổi image/config khiến `docker compose up -d` tạo lại container, tmpfs của container cũ cũng mất; named volume có thể được gắn lại.

Vì vậy, vòng đời “file tạm” khác vòng đời “đối tượng container ID”. Không nên kết luận “container ID giữ nguyên thì dữ liệu tmpfs giữ nguyên”.

## 9. Thí nghiệm D: `down` giữ named volume, không giữ tmpfs

Có thể tạo thêm một marker trong tmpfs và một marker trong named volume:

~~~bash
docker compose exec app sh -c 'echo "throw away" > /run/scratch/before-down.marker'
docker compose exec app sh -c 'echo "keep me" > /data/after-down.marker'
docker compose down
~~~

`down` xóa container và network của project. Với cấu hình lab:

- Dữ liệu tmpfs ở `/run/scratch` không còn vì container đã dừng và bị xóa.
- Named volume `tmpfs-lab_app_data` **thường được giữ** vì `down` mặc định không xóa named volume.
- Thư mục/file `host-input/notice.txt` vẫn còn trên host vì bind mount không chuyển quyền sở hữu nguồn host cho Compose.

Chạy lại:

~~~bash
docker compose up -d --wait
docker compose exec app sh -c 'test -f /data/after-down.marker && echo "named volume kept"'
docker compose exec app sh -c 'if [ -e /run/scratch/before-down.marker ]; then echo unexpected; else echo "tmpfs reset"; fi'
~~~

Kết quả dự kiến là `named volume kept` và `tmpfs reset`. Nếu bạn đổi tên project hoặc volume, Compose có thể sử dụng một named volume khác dù volume cũ vẫn tồn tại trên Engine. Do đó hãy luôn kiểm tra tên project/volume thật trước khi kết luận dữ liệu bị mất.

**Cảnh báo mất dữ liệu:** `docker compose down --volumes` sẽ xóa thêm các named volume khai báo và anonymous volume liên quan. Chỉ dùng khi chắc chắn không cần giữ dữ liệu hoặc đã có bản sao lưu. Nó không phải phương pháp bắt buộc để dọn tmpfs: **tmpfs đã mất cùng container khi dừng/xóa**.

## 10. Chọn giới hạn kích thước và theo dõi áp lực bộ nhớ

Đối với ứng dụng xử lý nhiều file tạm, một cấu hình không giới hạn có thể gây áp lực tài nguyên. Dùng mount long syntax với `tmpfs.size` có thể giới hạn dung lượng tạm:

~~~yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: tmpfs
        target: /run/scratch
        tmpfs:
          size: 16777216
~~~

Với giới hạn 16 MiB, một phép ghi vượt khả năng còn lại có thể báo `No space left on device`. Lỗi này **không nhất thiết có nghĩa ổ đĩa persistent của host hết chỗ**. Khác với lỗi `Permission denied`, việc sửa `chown`/`chmod` không làm tmpfs có thêm dung lượng.

Lệnh quan sát trong lab (sau khi chuyển sang dạng mount có size và áp dụng lại container nếu muốn thử):

~~~bash
docker compose exec app df -h /run/scratch
docker compose exec app du -sh /run/scratch
docker stats
~~~

`df -h` cho thấy dung lượng filesystem; `du -sh` ước lượng dung lượng file đang nằm trong thư mục; `docker stats` giúp theo dõi tài nguyên container. Cách memory được tính và hiển thị còn tùy cgroup/runtime, vì vậy không nên dùng một con số `df` thay cho toàn bộ giám sát bộ nhớ.

### Thử tình huống đầy tmpfs một cách có kiểm soát

Không thử ghi file khổng lồ trên môi trường có dữ liệu thật. Nếu đang dùng **lab tách biệt**, đã thiết lập size nhỏ và muốn quan sát lỗi, có thể dùng công cụ có sẵn để tạo một file thử vừa phải, rồi xóa nó; nhớ rằng tùy chọn `size` phải được daemon hỗ trợ.

Ví dụ tạo file khoảng 8 MiB trong tmpfs có giới hạn lớn hơn mức này:

~~~bash
docker compose exec app sh -c 'dd if=/dev/zero of=/run/scratch/sample.bin bs=1M count=8'
docker compose exec app df -h /run/scratch
docker compose exec app rm -f /run/scratch/sample.bin
~~~

Lệnh trên chỉ nhằm minh họa mức sử dụng tài nguyên. Không tăng `count` đến mức nguy hiểm, nhất là khi CI runner có memory limit thấp. Nếu tmpfs đầy, hãy giảm dữ liệu tạm, xử lý theo luồng, xóa file sau sử dụng hoặc tăng giới hạn có đánh giá, **không** đặt kích thước vô hạn theo phản xạ.

### Tmpfs có chắc chắn chỉ tồn tại trong RAM vật lý không?

Không nên diễn đạt như vậy. Trên Linux, tmpfs có thể sử dụng swap theo chính sách host; nếu cần đảm bảo dữ liệu nhạy cảm không xuất hiện trên thiết bị lưu trữ, bạn cần đánh giá cả cấu hình kernel/swap, bảo mật host, mã hóa và chính sách của tổ chức. Cơ chế tmpfs không phải giải pháp bảo đảm “không thể lưu trên ổ đĩa trong mọi điều kiện”.

## 11. Quyền truy cập, read-only root filesystem và một số mount đặc biệt

### 11.1. Tmpfs có quyền filesystem thật

Một thư mục tmpfs vẫn có owner UID/GID, mode và các giới hạn truy cập như filesystem Linux khác. Nếu ứng dụng chạy bằng `user: "10001:10001"`, hãy thử ghi bằng **chính user đó** thay vì chỉ chạy `docker compose exec -u root ...` rồi kết luận mọi thứ ổn.

Ví dụ phép thử sau chỉ áp dụng với đường dẫn được mount writable và quyền phù hợp:

~~~bash
docker compose exec app sh -c 'id; ls -ldn /run/scratch; touch /run/scratch/write-check'
~~~

Nếu container dùng user không đặc quyền và phép thử thất bại, kiểm tra mode/owner và các tùy chọn mount trước khi đổi quyền. Việc set mode qua Compose/Engine có thể không giống nhau ở mọi nền tảng, nên không dựa duy nhất vào YAML khi yêu cầu bảo mật cao.

### 11.2. Kết hợp với root filesystem read-only

Một pattern dùng trong môi trường cần hạn chế ghi có thể là:

~~~yaml
services:
  app:
    image: example/app:1.0
    read_only: true
    tmpfs:
      - /tmp
      - /run/app
    volumes:
      - app_data:/var/lib/app

volumes:
  app_data: {}
~~~

`read_only: true` khiến **root filesystem** của container không cho ghi, còn các mount tách biệt vẫn có thể có quyền ghi theo cách đã khai báo. Trong ví dụ, file tạm có thể ở `/tmp`/`/run/app`; dữ liệu cần giữ ở named volume `/var/lib/app`.

Đây chỉ là **mẫu kiến trúc**, không phải Compose file hoàn chỉnh cho một image cụ thể. Ứng dụng thật có thể cần ghi vào các đường dẫn khác, tạo socket hoặc dùng UID/GID không có quyền trên mount. Cần liệt kê nhu cầu ghi và kiểm tra trước khi bật root filesystem read-only trong production.

### 11.3. `/dev/shm` không đồng nghĩa với mọi tmpfs

Docker thường cung cấp `/dev/shm` cho cơ chế shared memory của container và có thể cấu hình dung lượng qua `shm_size` khi image/ứng dụng yêu cầu. Tuy nhiên:

- `/dev/shm` là một mục đích riêng liên quan tới shared-memory APIs.
- `tmpfs: /run/scratch` là mount tạm ở đường dẫn ứng dụng chọn.
- Tăng `shm_size` không tự tăng giới hạn của mọi tmpfs mount khác.
- Muốn chia sẻ dữ liệu filesystem giữa hai service không thể chỉ đặt cùng tên thư mục `/dev/shm` hoặc `/run/scratch`; phải thiết kế cơ chế chia sẻ thích hợp.

Đừng chỉnh `shm_size` để sửa lỗi “tmpfs `/run/scratch` không đủ chỗ” khi hai filesystem không dùng chung giới hạn.

## 12. Tmpfs có nên dùng để chứa secrets?

Một số ứng dụng cần tạo file tạm có thể chứa thông tin nhạy cảm, ví dụ dữ liệu giải mã trong một bước xử lý. Dùng tmpfs cho đường dẫn tạm **có thể giảm việc tạo file thông thường trên persistent storage**, nhưng **không biến tmpfs thành secret manager**:

- Kernel có thể swap dữ liệu theo chính sách.
- Tiến trình/đối tượng có quyền trên cùng container hoặc host vẫn có thể đọc file.
- Log, crash dump, bản sao ở đường dẫn khác hoặc nội dung được truyền qua biến môi trường vẫn có thể làm lộ secret.
- Tmpfs mất khi dừng container; ứng dụng phải có cách cấp lại dữ liệu cần thiết.
- Hai container không tự chia sẻ nội dung tmpfs, nên không dùng tmpfs của một service làm “kho secret chung” cho service khác.

Docker Compose có cơ chế `secrets` để **cấp file secret tới những service được phép**, ví dụ:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Đây là ví dụ ngắn về **secret runtime**, không phải một biến thể của lab tmpfs. Với Docker Compose chạy local, một secret dựa trên file có thể được triển khai qua cơ chế mount của Engine/Compose; **không được mặc định coi mọi secret Compose là một tmpfs đã mã hóa**. File nguồn vẫn cần được bảo vệ, không commit lên Git; chính sách mã hóa/secret store phụ thuộc môi trường triển khai.

Khi cần file tạm nhạy cảm, hãy kết hợp: secret manager, phạm vi cấp quyền, file permissions, quy trình xóa, hạn chế log, cấu hình swap và chính sách host. Không chọn tmpfs chỉ vì một yêu cầu bảo mật chưa được phân tích.

## 13. Sự cố thường gặp khi dùng tmpfs trong Compose

Chẩn đoán theo thứ tự: **mô hình Compose → loại container/daemon → mount thực → quyền và tài nguyên → vòng đời ứng dụng**.

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 app
docker compose exec app sh -c 'id; mount | grep "/run/scratch"; df -h /run/scratch'
docker compose exec app sh -c 'ls -ldn /run/scratch /data /mnt/input'
docker volume ls --filter "label=com.docker.compose.project=tmpfs-lab"
~~~

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/giải quyết |
| --- | --- | --- |
| Docker báo lỗi khi tạo tmpfs mount | Windows container, daemon/kernel hoặc tùy chọn không hỗ trợ | Kiểm tra `docker info`, Docker context, phiên bản Engine/Compose; dùng môi trường Linux hỗ trợ hoặc chọn giải pháp khác. |
| `docker compose config` thành công nhưng `up` thất bại | Parser hiểu YAML nhưng runtime không mount được | Đọc log tạo container và thông báo từ Engine; giảm về cú pháp tmpfs đơn giản. |
| File tạm biến mất sau `restart` | **Hành vi đúng của tmpfs** | Tạo lại cache/file tạm khi start; chuyển dữ liệu cần giữ sang named volume/bind. |
| `observer` không thấy file của `app` tại cùng đường dẫn | Hai tmpfs là hai mount độc lập | Dùng cơ chế chia sẻ tường minh nếu thật sự cần dữ liệu chung. |
| Dữ liệu “mất” sau `down` | File được ghi trong tmpfs thay vì volume bền vững | Đọc `mount`/`inspect` và điều chỉnh đường dẫn lưu dữ liệu của ứng dụng. |
| `Permission denied` khi ghi tmpfs | UID/GID hoặc mode/mount flags không phù hợp | Xem `id`, `ls -ldn`, quyền thư mục cha; cấu hình quyền có kiểm soát. |
| `Read-only file system` ở `/mnt/input` | Bind mount khai báo `:ro` | Đây là kết quả chủ ý của lab; không ghi vào nguồn chỉ đọc. |
| `No space left on device` trong `/run/scratch` | Tmpfs đạt giới hạn dung lượng hoặc inode | Kiểm tra `df -h`/`df -i`, dung lượng dữ liệu tạm; dọn file và đánh giá size. |
| Container bị OOM-kill khi xử lý file tạm | Áp lực memory/cgroup/host | Kiểm tra `docker stats`, memory limits và log daemon; giảm bộ nhớ tạm. |
| `df` in dung lượng lạ so với RAM host | Tmpfs có logic size riêng, Engine/VM/cgroup khác nhau | Xác minh mount size thực và môi trường Docker Desktop/remote daemon. |
| Tmpfs che mất file có sẵn trong image | Mount gắn lên cùng đường dẫn chứa nội dung image | Chọn target khác hoặc copy/khởi tạo nội dung cần thiết khi start. |
| `down --volumes` làm mất DB data | Đã xóa named volume, không phải chỉ xóa tmpfs | Sao lưu; tránh dùng lệnh dọn destructive khi không cần. |
| Container healthy nhưng ứng dụng vẫn lỗi ghi file | Healthcheck không kiểm tra đường dẫn thật | Mở rộng phép kiểm tra phù hợp, dùng đúng UID và kiểm tra logs. |
| CI chạy được trên Linux nhưng lỗi trên Windows containers | Phạm vi hỗ trợ tmpfs khác nhau | Tách cấu hình theo OS/target runtime, không giả định portable tuyệt đối. |

### Quy trình quyết định có nên dùng tmpfs

1. **Dữ liệu có được phép mất ngay khi container dừng không?** Nếu không, chọn named volume/bind/object storage phù hợp.
2. **Dữ liệu có cần được chia sẻ giữa các container không?** Nếu có, tmpfs riêng mỗi container không đủ.
3. **Có hỗ trợ Linux tmpfs trên đúng Docker Engine/Compose của môi trường không?** Nếu chưa rõ, thử `config` và mount thật.
4. **Dữ liệu có tăng lớn/bất thường không?** Đặt giới hạn, theo dõi memory và cách xử lý khi đầy.
5. **Ứng dụng có quyền ghi và tự tạo lại file tạm không?** Kiểm tra UID/GID, mode, startup/recovery.
6. **Có yêu cầu bảo mật/secret không?** Xem xét swap, host access, logs, cơ chế secret và mã hóa; tmpfs không tự đảm bảo tất cả.
7. **Có cần backup/restore không?** Tmpfs không phải kho backup; đưa artifact cần giữ vào nơi lưu bền vững.

## 14. Bài tập thực hành và tự đánh giá

**Bài 1 — Phân loại nơi lưu.** Với các loại dữ liệu: cache parse JSON, kết quả biên dịch trung gian, database PostgreSQL, file người dùng tải lên, secret runtime, file cấu hình chỉ đọc, hãy chọn tmpfs/named volume/bind/secret và giải thích theo **vòng đời, chia sẻ, bảo mật và khả năng hỗ trợ**.

**Bài 2 — Kiểm tra mount.** Dựng lab `tmpfs-lab`, chạy `docker compose config` và `up -d --wait`. Dùng `mount`/`df -h` trong `app` chứng minh `/run/scratch` là tmpfs. Xem `docker volume ls` và `docker container inspect` để phân biệt named volume/bind với tmpfs.

**Bài 3 — Thử restart.** Tạo `/run/scratch/manual.marker` và `/data/manual.marker` từ `app`. Sau `docker compose restart app`, hãy dự đoán file nào còn và giải thích vì sao file `boot.marker` có thể xuất hiện lại.

**Bài 4 — Thử chia sẻ.** Cùng dùng `/run/scratch` nhưng ở hai container `app` và `observer`. Hãy viết phép thử chứng minh file tạo trong tmpfs của app không xuất hiện ở observer. Việc cùng network `labnet` có thay đổi kết quả không?

**Bài 5 — Kiểm tra bind read-only.** Đọc `/mnt/input/notice.txt` rồi cố tạo `/mnt/input/new.txt` từ app. Dự đoán lỗi và nêu lý do sửa `chmod 777` bên trong container không phải cách xử lý đúng cho mount `:ro`.

**Bài 6 — Đặt giới hạn.** Đổi mount `/run/scratch` sang dạng dài `type: tmpfs` với `size: 16777216`, áp dụng lại bằng `up`, rồi xem `df -h`. Vì sao giới hạn size không đồng nghĩa đã cấp trước 16 MiB RAM? Lỗi nào có thể xảy ra khi đầy?

**Bài 7 — User không đặc quyền.** Giả sử service chuyển sang UID:GID `10001:10001`. Hãy dùng `id`/`ls -ldn` và phép thử ghi để xác định tmpfs cùng named volume có writable không. Vì sao chỉ thêm `user:` chưa đủ?

**Bài 8 — Vòng đời dữ liệu.** Chạy `down` rồi `up`. So `/run/scratch`, `/data` và `/mnt/input`. Tại sao `down --volumes` có nguy cơ mất dữ liệu named volume nhưng không cần thiết để xóa tmpfs?

**Bài 9 — Khả năng hỗ trợ.** Một pipeline CI có Linux runner và Windows-containers runner. Hãy mô tả cách phát hiện môi trường hỗ trợ tmpfs, cách tạo fallback cho dữ liệu tạm khi không hỗ trợ và các giới hạn khi dùng Docker Desktop hoặc remote daemon.

**Bài 10 — Bảo mật.** Nhóm đề nghị đưa mật khẩu DB vào tmpfs của container app và gọi đó là “secret đã được mã hóa”. Hãy chỉ ra các giả định sai và đề xuất sử dụng Compose secrets/secret manager, quyền đọc tối thiểu và kiểm soát swap/logs.

**Bài 11 — Điều tra OOM.** Một service xử lý tệp tạm lớn trong `/run/scratch` bị restart do OOM. Hãy phân biệt giới hạn tmpfs, giới hạn RAM container, trạng thái `df` và `docker stats`; nêu cách giảm kích thước dữ liệu tạm và bảo đảm ứng dụng phục hồi sau restart.

**Tiêu chí đạt:** bạn hiểu tmpfs là mount tạm riêng cho container Linux, phân biệt được với named volume/bind, lựa chọn storage theo vòng đời dữ liệu, tạo và kiểm tra tmpfs qua Compose/Engine, chứng minh được dữ liệu mất qua restart, đánh giá giới hạn bộ nhớ/quyền ghi/bảo mật và xử lý đúng những nền tảng không hỗ trợ.

## Ghi nhớ

**Tmpfs phù hợp khi dữ liệu chỉ cần tồn tại trong lúc container chạy, có thể tạo lại và môi trường Docker thực sự hỗ trợ Linux tmpfs.** Khai báo qua `services.<service>.tmpfs` hoặc mount `type: tmpfs` khi cần tùy chọn thích hợp; kiểm tra trên runtime, không chỉ đọc YAML. Sau `stop`/`restart`/`down`, dữ liệu tmpfs không được giữ; named volume và bind mount có vòng đời khác. Tmpfs riêng mỗi container, có thể dùng memory/swap và chịu giới hạn/quyền filesystem; nó **không phải named volume dùng chung hay cơ chế quản lý secrets**. Với stack Compose bền vững, hãy để dữ liệu quan trọng ở kho lưu phù hợp, quản lý network/volume/healthcheck rõ ràng và dùng tmpfs có chủ đích cho đúng dữ liệu tạm.
