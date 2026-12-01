# Quản lý thiết bị, capabilities và tùy chọn đặc quyền khi thật sự cần trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Khai báo service  
> **Bài học:** Quản lý thiết bị, capabilities và tùy chọn đặc quyền khi thật sự cần

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt quyền truy cập **thiết bị** trên host với **Linux capabilities**, quyền người dùng và chế độ `privileged`.
2. Biết lúc nào nên dùng `devices`, `group_add`, `cap_add`, `cap_drop`, `device_cgroup_rules` và `security_opt`.
3. Chọn mức quyền nhỏ nhất đủ đáp ứng yêu cầu của một service, thay vì bật `privileged: true` ngay khi xuất hiện lỗi quyền.
4. Khai báo, kiểm tra và chẩn đoán quyền của container bằng Docker Compose CLI cùng `docker inspect`.
5. Hiểu các giới hạn khi chạy Linux container trên Docker Desktop, Docker rootless, CI hoặc host có phần cứng chuyên dụng.
6. Giữ các chức năng khác của stack như network, volume, secret, healthcheck và phụ thuộc service hoạt động mà không mở rộng đặc quyền không cần thiết.

## 1. Vì sao một số container cần quyền đặc biệt?

Trong mô hình Docker Compose, mỗi **service** xác định cách tạo và vận hành một hoặc nhiều container. Hầu hết service ứng dụng, ví dụ API HTTP, worker hàng đợi hay PostgreSQL, có thể chạy với quyền mặc định của Docker và không cần truy cập trực tiếp thiết bị của máy chủ.

Tuy nhiên, có một số trường hợp đặc thù:

- Worker đọc dữ liệu từ **USB serial** hoặc thiết bị đo gắn vào máy Linux.
- Service xử lý hình ảnh cần quyền truy cập **GPU** qua cơ chế runtime và driver tương thích.
- Công cụ giám sát mạng cần thao tác trong **network namespace** của container.
- Trình gỡ lỗi cần theo dõi tiến trình bằng `ptrace`, khi chính sách hệ điều hành và cơ chế sandbox cho phép.
- Công cụ xây dựng hoặc kiểm thử cấp hệ thống cần thao tác vốn vượt quá quyền mặc định của container.

Container Linux cùng chia sẻ kernel với host, nhưng Docker tạo **namespaces**, áp dụng **cgroups**, danh sách **Linux capabilities**, chính sách **seccomp**, cơ chế **LSM** như AppArmor/SELinux (nếu có), và kiểm tra quyền người dùng/file. Chỉ cấp đường dẫn thiết bị cho container **chưa chắc** tiến trình bên trong đã sử dụng được thiết bị; chỉ cấp capability cũng **chưa chắc** vượt qua tất cả các lớp kiểm soát khác.

Đó là lý do cần phân tích **hành động thực tế mà ứng dụng phải làm** trước khi chỉnh quyền.

### Quy tắc thiết kế

> Chỉ cấp **thiết bị, capability hoặc quyền truy cập cần thiết** cho một service cụ thể. Nếu cần thay đổi cơ chế bảo vệ rộng hơn, phải xác định lý do kỹ thuật và phạm vi môi trường áp dụng.

Một cấu hình Compose hợp lý có thể cho service truy cập đúng một thiết bị serial, trong khi API và database của cùng stack vẫn chạy với quyền hạn chế. Không cần và không nên nâng quyền cho toàn bộ stack chỉ vì một service phụ trợ có nhu cầu riêng.

## 2. Sáu lớp thường quyết định thao tác có được phép hay không

| Lớp | Câu hỏi cần trả lời | Compose/Docker liên quan |
| --- | --- | --- |
| Thiết bị có nhìn thấy không? | Node `/dev/...` có được đưa vào container không? | `devices` hoặc cơ chế phân bổ GPU/CDI phù hợp |
| Device cgroup có cho phép không? | Loại và số major/minor của thiết bị có được phép đọc/ghi/tạo không? | `devices`, `device_cgroup_rules` |
| Quyền UNIX có đủ không? | UID/GID tiến trình có quyền với node thiết bị hoặc file không? | `user`, `group_add` và quyền host |
| Capability có đủ không? | Kernel operation có yêu cầu capability riêng? | `cap_add`, `cap_drop` |
| Bộ lọc hệ thống có chặn không? | Syscall, profile LSM hoặc user namespace có ngăn thao tác không? | `security_opt`, cấu hình Engine/host |
| Môi trường chạy hỗ trợ không? | Phần cứng, driver, runtime và context có đúng? | Docker Engine, Docker Desktop, rootless, GPU toolkit |

**Ví dụ:** service đọc `/dev/ttyUSB0`. Nếu container không thấy node này, cần kiểm tra `devices`. Nếu thấy node nhưng nhận `Permission denied`, nguyên nhân có thể là quyền sở hữu GID thiết bị; cần xem `group_add` và quyền host trước khi nghĩ tới `privileged`. Nếu `Operation not permitted` xảy ra với thao tác mạng, có thể liên quan capability, seccomp, namespace hoặc giới hạn runtime.

Thông báo lỗi giống nhau không nhất thiết dẫn tới cùng một cách sửa.

## 3. `devices`: cấp một thiết bị host cho service

### 3.1. Cú pháp cơ bản

Trên Docker Engine Linux có thiết bị serial `/dev/ttyUSB0`:

~~~yaml
services:
  serial-reader:
    image: alpine:3.21
    command: ["sh", "-c", "ls -l /dev/ttyUSB0; sleep 3600"]
    devices:
      - "/dev/ttyUSB0:/dev/ttyUSB0:rw"
~~~

Dòng `devices` theo dạng:

~~~text
HOST_DEVICE_PATH:CONTAINER_DEVICE_PATH:CGROUP_PERMISSIONS
~~~

Trong đó:

- `HOST_DEVICE_PATH`: đường dẫn node thiết bị thực sự có trên máy **chạy Docker Engine**.
- `CONTAINER_DEVICE_PATH`: đường dẫn thiết bị mà tiến trình bên trong container thấy.
- `CGROUP_PERMISSIONS`: tổ hợp các chữ cái `r` (read), `w` (write), `m` (mknod). Trường này có thể được bỏ qua để dùng quyền mặc định theo cách Docker xử lý thiết bị.

`rw` cho phép yêu cầu đọc/ghi qua device cgroup trong cấu hình này. Nó **không tự thay đổi** quyền file `crw-rw----` trên node thiết bị, quyền UID/GID, driver hoặc chính sách seccomp.

### 3.2. Chọn thiết bị cụ thể, không mở toàn bộ `/dev`

Nếu service chỉ cần một thiết bị, hãy cấp **đúng node đó**. Việc bind mount cả thư mục `/dev` hoặc mở tất cả thiết bị tạo ra quyền truy cập rộng hơn nhiều. Những đường dẫn như `/dev/ttyUSB0` có thể thay đổi sau khi cắm lại thiết bị; nếu hệ thống có udev symlink ổn định như `/dev/serial/by-id/...`, hãy kiểm tra đường dẫn đó và quy tắc Docker/host giải quyết symlink trước khi dùng.

Trong một ví dụ hoàn chỉnh, không cần thêm `privileged: true` chỉ để làm cho `devices` có hiệu lực.

### 3.3. Không phải mọi host đều có cùng thiết bị

**Docker trên Linux:** `/dev/ttyUSB0` phải tồn tại trên host của Docker Engine; thiết bị gắn trực tiếp với máy có thể được cấp qua `devices` nếu driver, quyền và cơ chế container cho phép.

**Docker Desktop trên Windows/macOS:** Linux container chạy qua lớp ảo hóa. Một thiết bị USB của hệ điều hành máy tính **không mặc nhiên** xuất hiện tại `/dev/ttyUSB0` của Linux VM. Cần cơ chế chuyển tiếp hoặc tích hợp phần cứng phù hợp với môi trường; không thể sửa một đường dẫn YAML để biến thiết bị không có trong Engine thành thiết bị có thật.

**Docker context từ xa:** đường dẫn nguồn được hiểu theo nơi Engine hoạt động, không nhất thiết theo laptop chạy lệnh `docker compose`.

**CI dùng runner chia sẻ:** thiết bị có thể không tồn tại, hoặc runner không cho phép pass-through. Đối với kiểm thử logic nghiệp vụ, cân nhắc mock/emulator thiết bị khi không cần kiểm thử phần cứng thật.

## 4. `user` và `group_add`: xử lý quyền node thiết bị

Trên nhiều hệ thống Linux, thiết bị serial có quyền tương tự:

~~~text
crw-rw---- root dialout ... /dev/ttyUSB0
~~~

Nghĩa là tiến trình thuộc nhóm quản lý thiết bị có thể đọc/ghi, còn tiến trình UID/GID không phù hợp có thể bị từ chối.

### 4.1. Xác định GID trên host Linux

~~~bash
ls -l /dev/ttyUSB0
stat -c '%g' /dev/ttyUSB0
~~~

`ls -l` cho biết chủ sở hữu, nhóm và mode; `stat -c '%g'` in GID dạng số trên Linux dùng GNU coreutils. Hãy lấy **GID thật** từ host, không giả định mọi bản phân phối đều dùng cùng số GID cho nhóm `dialout`.

### 4.2. Ví dụ thêm nhóm phụ cho tiến trình

Khi đã biết GID phù hợp, bạn có thể đưa nó vào `.env`:

~~~dotenv
SERIAL_GID=20
~~~

**`20` chỉ là số minh họa**; thay bằng GID vừa đo được trên host của bạn. Trong `compose.yaml`:

~~~yaml
services:
  serial-reader:
    image: alpine:3.21
    user: "10001:10001"
    group_add:
      - "${SERIAL_GID:?SERIAL_GID is required}"
    devices:
      - "/dev/ttyUSB0:/dev/ttyUSB0:rw"
    command: ["sh", "-c", "id; ls -l /dev/ttyUSB0; sleep 3600"]
~~~

Diễn giải:

- `user: "10001:10001"` chạy tiến trình bằng UID/GID cụ thể, không mặc định chạy root.
- `group_add` thêm supplementary group với GID của thiết bị. Docker truyền thông tin nhóm cho tiến trình; không nhất thiết phải tạo tên nhóm tương ứng trong image nếu dùng numeric GID.
- `${SERIAL_GID:?...}` yêu cầu đặt biến nội suy trước khi chạy; nếu không có, Compose báo lỗi cấu hình.
- `devices` vẫn cần thiết để node thiết bị xuất hiện và được device cgroup cho phép.

Không tự động mở quyền thiết bị thành `chmod 666` trên host để sửa nhanh. Việc thay đổi mode/owner của thiết bị trên host ảnh hưởng cả những tiến trình khác, và có thể bị udev ghi đè.

### 4.3. Hai loại “quyền” khác nhau

| Thành phần | Kiểm soát | Nếu thiếu |
| --- | --- | --- |
| `devices` / device cgroup | Container có thể thấy và thao tác với loại thiết bị được cấp | Không thấy node, hoặc thao tác bị chặn ở tầng device |
| `user` / `group_add` / mode trên host | Tiến trình có đủ quyền UNIX với node thiết bị hay không | Thường thấy node nhưng đọc/ghi bị `Permission denied` |

Giải quyết quyền ở một lớp không tự động giải quyết lớp còn lại.

## 5. `device_cgroup_rules`: trường hợp cần quy tắc thiết bị động

`devices` phù hợp khi biết **chính xác một node thiết bị**. Trong một số bài toán cấp hệ thống, thiết bị có thể được tạo động, hoặc một service cần quyền với nhiều node thuộc cùng lớp thiết bị. Compose hỗ trợ `device_cgroup_rules` để đặt quy tắc device cgroup.

Ví dụ minh họa cho loại thiết bị ký tự có major `188` (thường gặp với USB serial trên Linux):

~~~yaml
services:
  serial-service:
    image: alpine:3.21
    command: ["sleep", "3600"]
    device_cgroup_rules:
      - "c 188:* rw"
~~~

Giải thích biểu thức:

~~~text
c 188:* rw
│  │   │
│  │   └─ Quyền read và write
│  └───── Major 188, mọi minor (*)
└──────── Character device (c)
~~~

Các quy tắc cgroup quy định **loại/major/minor và quyền**, nhưng **không tự đưa node /dev/... vào container**. Ứng dụng còn cần cách tiếp cận node thiết bị, ví dụ mount một đường dẫn phù hợp, và quyền UNIX tương ứng.

Vì `188:*` áp dụng cho nhiều minor, phạm vi quyền **rộng hơn** một `devices` chỉ cấp node cụ thể. Chỉ dùng khi bài toán thật sự cần nhiều thiết bị động và đã kiểm soát cách mount, quyền và sự thay đổi device ở host. Major/minor thực tế cần được xác minh bằng công cụ hệ điều hành như `ls -l` và `stat`; không áp dụng ví dụ một cách máy móc cho thiết bị khác.

Trên Docker rootless, các cấu hình cgroups hoặc runtime đặc thù, khả năng áp dụng device rules có thể hạn chế. Lỗi từ Engine cần được chẩn đoán theo môi trường, không nên tự chuyển sang `privileged` như giải pháp mặc định.

## 6. Linux capabilities: quyền kernel chia nhỏ thay vì một quyền root toàn năng

### 6.1. Capability là gì?

Kernel Linux chia nhiều đặc quyền truyền thống của root thành các **capabilities**. Docker mặc định cấp cho container một tập capability giới hạn. Compose cho phép **thêm** hoặc **bỏ** capability ở cấp service:

~~~yaml
services:
  network-tool:
    image: alpine:3.21
    command: ["sleep", "3600"]
    cap_add:
      - NET_ADMIN
    cap_drop:
      - NET_RAW
~~~

Ví dụ này bổ sung `CAP_NET_ADMIN` và bỏ `CAP_NET_RAW` khỏi tập quyền theo cơ chế Docker. Đây chỉ là minh họa cú pháp; một công cụ thực tế cần được kiểm tra xem thao tác nào yêu cầu quyền nào. Không nên thêm `NET_ADMIN` khi chương trình chỉ cần kết nối TCP thông thường.

Một số capability hay gặp:

| Capability | Ví dụ thao tác thường liên quan | Lưu ý phạm vi |
| --- | --- | --- |
| `NET_ADMIN` | Thay đổi cấu hình mạng, route, interface, một số thao tác firewall | Thường tác động trong network namespace mà container sử dụng; rủi ro lớn nếu chia sẻ network host |
| `NET_RAW` | Tạo raw sockets và một số thao tác packet-level | Không cần cho phần lớn HTTP API hoặc database |
| `NET_BIND_SERVICE` | Bind cổng TCP/UDP đặc quyền trên hệ thống có áp dụng ngưỡng cổng đặc quyền | Mức ngưỡng có thể thay đổi theo sysctl; không nên giả định mọi container bắt buộc cần quyền này cho cổng 80 |
| `SYS_PTRACE` | Truy vết hoặc gỡ lỗi tiến trình bằng ptrace | Còn chịu ràng buộc seccomp, PID namespace và chính sách kernel khác |
| `MKNOD` | Tạo special file bằng mknod | Tạo node không tự cấp quyền truy cập thiết bị trên host |
| `SYS_ADMIN` | Rất nhiều thao tác quản trị kernel, mount và namespace | Phạm vi rất rộng; cần xem xét đặc biệt trước khi cấp |

Tên trong `cap_add`/`cap_drop` thường được ghi như `NET_ADMIN`, `SYS_PTRACE`, `ALL`; Docker áp dụng vào các capability set thích hợp của container. Việc nhìn thấy tên capability được khai báo **không tự chứng minh** một syscall cụ thể sẽ thành công, vì còn lớp sandbox và cấu hình hệ thống.

### 6.2. Bỏ quyền thay vì thêm quyền

Với một ứng dụng không cần capability nào:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    cap_drop:
      - ALL
~~~

`cap_drop: [ALL]` là biện pháp giảm tập capability mà Docker sẽ cấp. Nhiều service xử lý dữ liệu và giao tiếp qua socket thông thường vẫn có thể hoạt động; nhưng không nên áp dụng mù quáng nếu ứng dụng cần quyền thực sự như chuyển UID, thay quyền file, bind đặc biệt hoặc thao tác hệ thống.

Có thể thêm lại **một capability cụ thể** sau khi đã xác định nhu cầu:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    cap_drop:
      - ALL
    cap_add:
      - NET_BIND_SERVICE
~~~

Ví dụ này cho thấy cách mô tả tập quyền đích theo nguyên tắc tối thiểu. Khả năng tác vụ thực tế sử dụng capability còn phụ thuộc UID, capability set của tiến trình, kernel và runtime; cần kiểm thử trên môi trường đích.

### 6.3. `cap_add: ALL` khác `privileged: true`

`cap_add: [ALL]` yêu cầu cấp thêm tất cả Linux capabilities mà runtime hỗ trợ. Nó đã là thay đổi quyền rất lớn, **nhưng không giống hệt** `privileged: true`: container còn có device cgroups, profiles và những ranh giới khác. Ngược lại, `privileged` điều chỉnh nhiều lớp bảo vệ cùng lúc. Không dùng một trong hai chỉ vì một câu lệnh báo `Operation not permitted` mà chưa xác định nguyên nhân.

## 7. `privileged: true` và các tùy chọn làm yếu cô lập

### 7.1. `privileged` thay đổi những gì?

Khai báo:

~~~yaml
services:
  system-tool:
    image: alpine:3.21
    command: ["sleep", "3600"]
    privileged: true
~~~

tạo container trong chế độ đặc quyền, cho phép phạm vi truy cập rất rộng đến thiết bị và các thao tác kernel; Docker cũng điều chỉnh một số cơ chế cô lập như capability, device policy và các cấu hình bảo vệ khác. Đây là sự nâng quyền đáng kể **đối với host**, không chỉ với ứng dụng trong container.

**Ví dụ trên chỉ để nhận diện cú pháp, không phải cấu hình khuyên dùng cho ứng dụng thường ngày.**

Chế độ này có thể xuất hiện trong một số công việc cấp hệ thống, như công cụ cần thao tác sâu với runtime hoặc môi trường kiểm thử đặc thù đã được cô lập. Khi ấy cần hiểu chính xác lý do kỹ thuật, kiểm soát image chạy và giới hạn host/runner dùng riêng. Trên một số môi trường rootless hoặc Docker Desktop, hiệu lực thực tế còn bị giới hạn bởi lớp ảo hóa và quyền của Engine.

### 7.2. Thứ tự lựa chọn thực dụng

| Nhu cầu thực tế | Nên đánh giá đầu tiên | Có cần `privileged` không? |
| --- | --- | --- |
| API gọi HTTP, worker xử lý job, database | Mặc định Docker; `user`, `cap_drop` nếu tương thích | Thông thường không |
| Đọc USB serial cụ thể | `devices` + `group_add` / quyền host | Thông thường không |
| Thao tác cấu hình mạng bên trong container | Capability `NET_ADMIN` nếu chứng minh được cần | Thông thường không |
| Công cụ debug cần ptrace | `SYS_PTRACE` + kiểm tra seccomp/PID namespace | Không mặc định |
| Xử lý GPU | Tích hợp GPU runtime/toolkit và cơ chế gán GPU phù hợp | Không mặc định |
| Thực thi công cụ cấp hệ thống đặc biệt | Phân tích từng syscall, capability, thiết bị và namespace | Chỉ cân nhắc nếu các lựa chọn hẹp không đáp ứng được và môi trường đã được cô lập |

Một lỗi thường gặp là chuyển ngay sang `privileged: true` sau khi thấy `Permission denied`. Cách này làm mất thông tin chẩn đoán: quyền thiếu có thể chỉ là GID của thiết bị hoặc một capability duy nhất.

### 7.3. `security_opt`

Compose có `security_opt` để truyền các tùy chọn bảo mật đến Docker Engine, ví dụ:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    security_opt:
      - no-new-privileges:true
~~~

`no-new-privileges:true` yêu cầu tiến trình không được nhận **đặc quyền mới** qua các cơ chế nâng quyền khi thực thi chương trình, như setuid/setgid trong phạm vi áp dụng. Nó **không xóa** quyền mà tiến trình đã có trước đó.

Bạn có thể bắt gặp các cấu hình như `seccomp=unconfined` hoặc `apparmor=unconfined` trong ví dụ debug trên mạng. Các cấu hình đó nới lỏng lớp bảo vệ syscall/LSM; không nên coi là bước sửa lỗi thông thường. Chỉ xem xét khi đã xác định profile nào chặn thao tác, có lý do kiểm thử rõ ràng và chính sách môi trường cho phép.

### 7.4. Những tùy chọn giảm quyền nên cân nhắc cùng service

~~~yaml
services:
  worker:
    image: alpine:3.21
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp
    command: ["sleep", "3600"]
~~~

- `user` chạy tiến trình bằng UID/GID không phải root.
- `cap_drop: ALL` giảm capability; phải xác nhận image không cần những quyền bị bỏ.
- `no-new-privileges` giảm đường nâng quyền khi exec.
- `read_only: true` làm filesystem gốc của container ở chế độ chỉ đọc.
- `tmpfs: /tmp` cung cấp chỗ ghi tạm vào bộ nhớ cho tiến trình cần file tạm.

Khi ứng dụng cần ghi dữ liệu bền vững, hãy gắn named volume/bind mount vào đúng thư mục ghi cần thiết, quản lý quyền tương ứng và backup. `read_only` không biến volume có thể ghi thành chỉ đọc. Phân biệt **filesystem gốc** và **các mount bổ sung**.

## 8. Thực hành an toàn: so sánh capability mặc định và service giảm quyền

Ví dụ này **không cần thiết bị thật** và không yêu cầu `privileged`. Nó giúp quan sát cách Compose áp dụng cấu hình bảo mật tới từng service.

### 8.1. Tệp `compose.yaml`

Trong thư mục bài thực hành, tạo:

~~~yaml
name: service-permissions-lab

services:
  baseline:
    image: alpine:3.21
    command:
      - sh
      - -c
      - "id; grep '^Cap' /proc/self/status; sleep 3600"

  reduced:
    image: alpine:3.21
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp
    command:
      - sh
      - -c
      - "id; grep '^Cap' /proc/self/status; sleep 3600"
~~~

Hai service dùng cùng image, nhưng:

| Thuộc tính | `baseline` | `reduced` |
| --- | --- | --- |
| Người dùng | Mặc định của image (`root` trong Alpine ví dụ này) | UID/GID 10001 |
| Linux capabilities | Tập mặc định do Docker cấp | Bỏ toàn bộ bằng `cap_drop: ALL` |
| No-new-privileges | Không khai báo riêng | Có |
| Root filesystem | Theo mặc định container | Chỉ đọc |
| `/tmp` | Theo filesystem container | Mount tmpfs để ghi tạm |

Không dùng `ports` vì bài này không chạy server HTTP; không cần `volumes` vì không lưu dữ liệu bền vững. Mỗi service là một container độc lập và có quyền được áp dụng riêng.

### 8.2. Khởi động và quan sát

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose exec baseline id
docker compose exec reduced id
docker compose exec baseline grep Cap /proc/self/status
docker compose exec reduced grep Cap /proc/self/status
~~~

`id` cho biết UID/GID/group hiện tại. Trong `/proc/self/status`, các dòng `CapInh`, `CapPrm`, `CapEff`, `CapBnd` và `CapAmb` mô tả capability sets dạng bitmask hệ thập lục phân.

Kết quả `CapEff` của tiến trình mặc định có thể khác `reduced`. Giá trị chính xác phụ thuộc Docker Engine, runtime, bản kernel và tiến trình bạn đang kiểm tra. Không ghi cứng một bitmask làm kết quả phải có ở mọi máy.

Thử ghi file:

~~~bash
docker compose exec reduced touch /tmp/probe.txt
docker compose exec reduced touch /etc/probe.txt
~~~

Lệnh đầu dự kiến thành công vì `/tmp` là tmpfs ghi được. Lệnh thứ hai dự kiến thất bại vì root filesystem chỉ đọc và người dùng không có quyền sửa `/etc`. Đây là phép thử về **filesystem và quyền người dùng**, không phải bằng chứng trực tiếp về capability cụ thể.

### 8.3. Đối chiếu cấu hình hiệu lực qua inspect

Lấy container ID:

~~~bash
docker compose ps -q reduced
~~~

Thay `CONTAINER_ID` bằng ID vừa nhận rồi chạy:

~~~bash
docker container inspect CONTAINER_ID --format '{{json .HostConfig.CapDrop}}'
docker container inspect CONTAINER_ID --format '{{json .HostConfig.CapAdd}}'
docker container inspect CONTAINER_ID --format '{{.HostConfig.Privileged}}'
docker container inspect CONTAINER_ID --format '{{.HostConfig.ReadonlyRootfs}}'
docker container inspect CONTAINER_ID --format '{{json .HostConfig.SecurityOpt}}'
~~~

Bạn sẽ thấy thông tin Compose đã chuyển đến Docker Engine, trong đó `Privileged` của `reduced` phải là `false`. Nếu cấu hình đã đúng nhưng thao tác trong container vẫn lỗi, tiếp tục kiểm tra UID/GID và các giới hạn runtime khác.

Dọn môi trường:

~~~bash
docker compose down
~~~

Ví dụ không tạo named volume nên không có dữ liệu database phải giữ. Trong dự án có volume, `down` thông thường vẫn giữ named volume; chỉ dùng `down -v` khi có chủ đích xóa dữ liệu.

### 8.4. Vì sao không thêm capability ngay trong ví dụ?

Mục tiêu của bài này là **quan sát và phân biệt quyền**. Nếu thêm `NET_ADMIN` hoặc `SYS_ADMIN` khi service chỉ chạy `sleep`, ta không chứng minh được nhu cầu thực sự. Trong dự án, bước thêm capability phải bắt đầu từ một thao tác xác định đang thất bại, có thể tái hiện được và có bằng chứng nó thật sự cần capability nào.

## 9. Tình huống thực tế: service thu thập dữ liệu cảm biến qua serial

Giả sử một stack tích hợp có các service:

- `api` nhận truy vấn và ghi dữ liệu vào PostgreSQL.
- `db` lưu dữ liệu bằng named volume.
- `collector` đọc cảm biến thông qua `/dev/ttyUSB0` và gửi dữ liệu đến API qua mạng nội bộ.

Chỉ `collector` cần thiết bị host. Điều đó **không kéo theo** `api` hoặc `db` phải nhận cùng quyền. Mô hình cô lập:

~~~mermaid
flowchart LR
    D["Thiết bị host /dev/ttyUSB0"] -->|"devices: rw"| C["collector"]
    C -->|"HTTP qua backend"| A["api"]
    A -->|"Kết nối DB qua tên service"| P["db"]
    P --> V[("Named volume data")]
    subgraph B["Compose network backend"]
      C
      A
      P
    end
~~~

Phần khai báo liên quan đến quyền của `collector`:

~~~yaml
services:
  collector:
    image: example/serial-collector:1.0.0
    user: "10001:10001"
    group_add:
      - "${SERIAL_GID:?Set SERIAL_GID}"
    devices:
      - "/dev/ttyUSB0:/dev/ttyUSB0:rw"
    networks:
      - backend
    environment:
      API_URL: http://api:8080

networks:
  backend: {}
~~~

**Đây là trích đoạn thiết kế, không phải stack chạy độc lập:** image `example/serial-collector:1.0.0` chỉ minh họa, còn service `api` phải được khai báo và triển khai riêng. Khi dùng trong ứng dụng thật, thay image bằng image collector có driver/thư viện phù hợp.

Điều đáng chú ý là **không có `privileged` và không có `cap_add`** trong cấu hình collector. Trong nhiều trường hợp chỉ đọc/ghi thiết bị serial đã được pass-through và cấp đúng quyền group là đủ.

Nếu ứng dụng yêu cầu token để gọi API, cung cấp qua secret hay cơ chế quản lý bí mật thích hợp. Việc có token **không thay** cho quyền đọc device node, và quyền thiết bị cũng **không thay** cho xác thực ứng dụng.

### 9.1. Trạng thái sẵn sàng của thiết bị

`depends_on` kết hợp `healthcheck` có thể giúp bảo đảm API hoặc database sẵn sàng ở thời điểm khởi động, nhưng **không bảo đảm** thiết bị vật lý luôn cắm và đang phát dữ liệu.

Collector nên có logic:

1. Phát hiện thiết bị được cấu hình có tồn tại.
2. Mở thiết bị với timeout và xử lý lỗi quyền.
3. Nhận biết khi thiết bị ngắt kết nối hoặc được cắm lại.
4. Retry có kiểm soát, log lý do thất bại và xuất trạng thái health phản ánh chức năng đọc dữ liệu.
5. Tránh gây mất dữ liệu hoặc gửi trùng khi kết nối lại.

Một container được đánh dấu `unhealthy` **không mặc nhiên bị Docker khởi động lại** chỉ vì healthcheck thất bại. Cần thiết kế restart policy, cơ chế phục hồi trong ứng dụng và giám sát thích hợp.

## 10. GPU và Container Device Interface (CDI): trường hợp thiết bị chuyên biệt

Không phải mọi thiết bị đều nên ánh xạ bằng một đường dẫn `/dev/...` đơn lẻ. GPU thường cần **driver kernel trên host**, thư viện người dùng và tích hợp container runtime phù hợp.

Với Compose plugin hỗ trợ thuộc tính `gpus` và host đã có tích hợp GPU thích hợp, có thể gặp cấu hình minh họa:

~~~yaml
services:
  gpu-worker:
    image: your-gpu-ready-image:tested-tag
    gpus: all
~~~

Cấu hình trên chỉ thể hiện yêu cầu GPU. Image `your-gpu-ready-image:tested-tag` là chỗ giữ vị trí cần thay bằng image đã chuẩn bị; `gpus: all` sẽ không tự cài driver, không biến máy không có GPU thành có GPU. Với yêu cầu chặt chẽ hơn, hệ sinh thái Docker/Compose còn hỗ trợ khai báo reservation thiết bị theo khả năng và runtime, tùy phiên bản triển khai.

**CDI** (Container Device Interface) là cơ chế mô tả thiết bị theo định danh do nhà cung cấp/runtime cung cấp; Compose có thể sử dụng định danh CDI phù hợp trong những trường hợp được hỗ trợ. Cách cấp quyền sẽ phụ thuộc runtime và driver thiết bị. Không tự sao chép tên CDI từ máy khác nếu host chưa cấu hình thiết bị đó.

### Điều cần kiểm tra trước khi debug Compose

- Docker Engine và Compose plugin ở phiên bản có hỗ trợ cú pháp dự kiến.
- Host thật sự có GPU và driver hoạt động.
- Container runtime/toolkit hỗ trợ GPU đã được cài và cấu hình đúng.
- Image ứng dụng có thư viện và chương trình tương thích.
- Runner CI có được phân bổ GPU hay chỉ chạy trên máy dùng CPU.

Không sửa lỗi GPU bằng `privileged: true` khi lỗi gốc là thiếu driver/toolkit hoặc sai yêu cầu thiết bị.

## 11. Những lỗi và hướng xử lý thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra / xử lý |
| --- | --- | --- |
| `error gathering device information` hoặc `no such file` | Đường dẫn thiết bị host không tồn tại | Kiểm tra thiết bị trên host Engine, không chỉ trên máy chạy CLI |
| Container thấy `/dev/ttyUSB0` nhưng mở bị `Permission denied` | UID/GID hoặc mode trên node không cho phép | Xem `id` trong container, quyền `ls -l` và GID thực của thiết bị; dùng `group_add` phù hợp |
| `Operation not permitted` khi sửa route/interface | Có thể thiếu `NET_ADMIN` hoặc bị sandbox/namespace giới hạn | Xác nhận thao tác và network namespace, kiểm tra capabilities/Engine; chỉ thêm capability cần thiết |
| Debugger không attach được | Có thể thiếu `SYS_PTRACE`, seccomp hoặc kernel policy đang chặn | Kiểm tra thông báo và cấu hình PID namespace/host; không tự tắt toàn bộ sandbox |
| `cap_add` đã có nhưng thao tác vẫn lỗi | Quyền file, seccomp, LSM, cgroup hoặc user namespace vẫn hạn chế | Kiểm tra từng lớp, không kết luận capability là nguyên nhân duy nhất |
| `devices` không hoạt động trên Docker Desktop | Thiết bị vật lý chưa được chuyển tiếp vào Linux VM | Kiểm tra khả năng passthrough và đường dẫn trên Engine |
| `device_cgroup_rules` đã cấu hình nhưng vẫn không thấy device | Quy tắc cgroup không tạo node thiết bị | Cần cách đưa node vào container và kiểm tra quyền UNIX |
| GPU không được nhận diện | Thiếu host driver/toolkit, sai image hoặc runtime | Kiểm tra host/runtime trước khi đổi Compose |
| Bật `privileged` thì chạy được nhưng vẫn không rõ nguyên nhân | Quyền được mở rất rộng, che khuất thiếu quyền cụ thể | Thu hẹp dần và đo lại; ghi nhận nhu cầu thật và loại bỏ `privileged` nếu có thể |
| Container không tạo được vì chính sách CI | Shared runner cấm thiết bị/privileged | Dùng runner chuyên dụng hoặc thiết kế test với mock thiết bị |
| Service báo `unhealthy` khi sensor bị rút | Healthcheck phản ánh thiết bị không sẵn sàng | Kiểm tra log và trạng thái device; thiết kế reconnect/recovery |
| Đổi quyền trong Compose nhưng container cũ chưa nhận | Chưa tái tạo container theo cấu hình mới | Kiểm tra `docker compose config`, `up -d` và `docker inspect` |

### Quy trình chẩn đoán từ hẹp đến rộng

~~~text
Xác định syscall / device / hành động thất bại
                 │
                 ▼
Xác nhận host/Engine thật sự có device hoặc tính năng đó
                 │
                 ▼
Kiểm tra devices và device cgroup
                 │
                 ▼
Kiểm tra UID/GID, permission, group_add
                 │
                 ▼
Kiểm tra cap_add / cap_drop cần thiết
                 │
                 ▼
Kiểm tra seccomp, LSM, namespaces, rootless
                 │
                 ▼
Thử lại trên môi trường kiểm soát và ghi nhận thay đổi tối thiểu
~~~

Khi không biết container được tạo từ service nào hoặc đang dùng cấu hình nào, bắt đầu bằng:

~~~bash
docker compose config --quiet
docker compose ps
docker compose logs --tail=100 SERVICE_NAME
docker compose ps -q SERVICE_NAME
~~~

Thay `SERVICE_NAME` bằng tên service thực, rồi dùng ID để `docker container inspect`. `config` xác minh cú pháp; `inspect` và phép thử bên trong container mới xác nhận quyền runtime.

## 12. Checklist trước khi chấp nhận một thay đổi đặc quyền

Khi một service yêu cầu chỉnh `devices`, `cap_add`, `security_opt` hoặc `privileged`, hãy ghi lại tối thiểu những thông tin sau để người review hiểu sự cần thiết:

| Câu hỏi | Ví dụ câu trả lời tốt |
| --- | --- |
| Service nào cần quyền? | Chỉ `collector`, không phải toàn bộ stack |
| Hành động cụ thể nào thất bại? | Mở `/dev/ttyUSB0` để đọc sensor |
| Host/runtime đang dùng là gì? | Docker Engine trên Linux có USB serial thật |
| Đã kiểm tra quyền file và group chưa? | Đã xác minh GID từ `stat`; dùng `group_add` |
| Có cần capability riêng không? | Không cần nếu chỉ đọc/ghi serial thông thường |
| Có phải mở `privileged` không? | Không; `devices` với `rw` đã đáp ứng yêu cầu |
| Làm sao xác minh? | `compose config`, `inspect`, kiểm tra mở device và health ứng dụng |
| Nếu thiết bị biến mất thì sao? | Collector log lỗi, trả health phù hợp và thử kết nối lại |

Một thiết kế Compose tốt giải thích được **vì sao quyền được cấp**, **chỉ service nào nhận quyền**, **cách kiểm chứng** và **cách thu hẹp lại nếu không còn dùng**. Điều đó đặc biệt quan trọng khi stack được tái sử dụng trên laptop, runner kiểm thử tích hợp hoặc server triển khai lâu dài.

## 13. Câu hỏi tự kiểm tra và bài tập

**Bài 1 — Phân biệt quyền.** Service đã khai báo `devices: ["/dev/ttyUSB0:/dev/ttyUSB0:rw"]` nhưng chạy với UID không thuộc nhóm được phép mở thiết bị. Vì sao `devices` chưa đủ? Bạn sẽ kiểm tra và sửa ở lớp nào?

**Bài 2 — Capabilities.** So sánh `cap_add: [NET_ADMIN]`, `cap_drop: [ALL]` và `privileged: true`. Nêu trường hợp nào có thể phù hợp với một công cụ cần chỉnh cấu hình mạng trong network namespace riêng và vì sao không nên dùng `privileged` theo mặc định.

**Bài 3 — Đọc kết quả runtime.** Dựng stack mục 8, dùng `docker compose exec` và `docker container inspect` để so sánh UID, `CapDrop`, `Privileged` và `ReadonlyRootfs` của hai service. Giải thích vì sao cấu hình `read_only` khác với `cap_drop`.

**Bài 4 — Tìm lỗi device cgroup.** Một service có `device_cgroup_rules: ["c 188:* rw"]` nhưng không thấy `/dev/ttyUSB0`. Quy tắc cgroup đã làm gì, và còn thiếu bước nào để node thiết bị xuất hiện?

**Bài 5 — Docker Desktop.** Một thiết bị serial được cắm trên laptop Windows nhưng Engine Linux của Docker Desktop không có node `/dev/ttyUSB0`. Vì sao sao chép một khai báo `devices` từ máy Linux có thể không chạy? Bạn cần xác minh khả năng nào của môi trường?

**Bài 6 — Thiết kế stack.** Một API, PostgreSQL và collector cùng chạy trong một Compose project. Chỉ collector đọc thiết bị serial. Viết cấu hình `services.collector` với `devices`, `user` và `group_add`; chỉ ra phần nào nên để tại `.env` và cách xác minh nó hoạt động mà không bật `privileged`.

**Bài 7 — Quyết định đặc quyền.** Một công cụ debug thất bại với `Operation not permitted`. Viết thứ tự kiểm tra từ quyền người dùng, capability, namespace đến seccomp/LSM; giải thích vì sao việc tắt tất cả bộ lọc ngay lập tức khiến kết quả khó đánh giá.

**Tiêu chí hoàn thành:** Bạn nêu được quyền cần thiết cho một use case cụ thể, cấu hình ở cấp **service** trong Compose, kiểm tra runtime bằng CLI/inspect, và giải thích được vì sao chỉ cấp thiết bị hay capability cần thiết sẽ phù hợp hơn bật đặc quyền toàn diện.

## Kết luận

`devices`, `group_add`, `cap_add`, `cap_drop`, `device_cgroup_rules` và `security_opt` giải quyết **những lớp quyền khác nhau** của container. `privileged: true` là lựa chọn nâng quyền rộng, chỉ phù hợp với trường hợp đặc biệt được xác định rõ và môi trường kiểm soát thích hợp. Đối với module `DEVOPS_DOCKER_COMPOSE`, mục tiêu là khai báo service chính xác, kết nối network và volume phù hợp, cấp secrets đúng chỗ, theo dõi healthcheck và xử lý sự cố có căn cứ. Hiểu các ranh giới quyền giúp stack nhiều container hoạt động tái tạo được mà vẫn giữ nguyên tắc chỉ cấp những quyền thật sự cần thiết.
