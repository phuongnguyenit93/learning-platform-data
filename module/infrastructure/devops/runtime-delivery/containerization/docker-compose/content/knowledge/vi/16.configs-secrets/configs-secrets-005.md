# Configs và secrets

## Kiểm tra đường dẫn đích, quyền truy cập và hỗ trợ UID hoặc GID thực tế

Trong Docker Compose, ứng dụng có thể nhận tệp cấu hình qua **configs** và dữ liệu nhạy cảm qua **secrets**. Cả hai thường được trình bày như những tệp xuất hiện ở đường dẫn xác định bên trong container. Tuy nhiên, việc khai báo một **target**, hoặc thêm **uid**, **gid**, **mode** trong Compose YAML **không tự chứng minh** rằng tiến trình ứng dụng có thể mở được tệp đó với đúng quyền bạn dự định.

Một lỗi điển hình: container chạy với user không phải root, tệp secret đã được mount tại **/run/secrets/api_token**, Compose không báo lỗi cấu hình, nhưng ứng dụng nhận **Permission denied**. Một lỗi khác: Docker mount tệp thành công tại **/etc/myapp/settings.ini** trong khi ứng dụng lại cố đọc **/etc/myapp/config.ini**, dẫn đến **No such file or directory**. Hai lỗi này không thể giải quyết bằng cách đổi cổng mạng hay restart container thật nhiều lần; cần kiểm tra **đúng đường dẫn**, **quyền đọc thực tế** và **UID/GID của tiến trình**.

Bài học thuộc chương **Configs và secrets** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu chung của module là khai báo và vận hành stack nhiều container có thể tái tạo bằng service, network, volume, biến môi trường, healthcheck và phụ thuộc; đồng thời xử lý dữ liệu bền vững, secrets và sự cố vận hành. Trong phạm vi bài này, ta tập trung vào **cách tệp đến được container và tiến trình có thật sự đọc được tệp hay không**, nhất là khi Docker Compose local dùng tệp nguồn từ host.

### 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **source**, **target**, tên resource và đường dẫn tệp thực trên host/container.
2. Đọc và viết đúng cú pháp ngắn/dài cho **configs** và **secrets**.
3. Dự đoán đường dẫn mặc định: secrets thường ở **/run/secrets/<tên-secret>**; configs trên Linux mặc định ở **/<tên-config>**, trừ khi khai báo target riêng.
4. Hiểu **UID**, **GID**, **mode** và điều kiện filesystem cho phép tiến trình đọc tệp.
5. Phân biệt **khả năng mô tả trong Compose Specification** với **mức hỗ trợ thực tế của Docker Compose local**, đặc biệt với resource lấy từ tệp host.
6. Kiểm tra **effective UID/GID**, owner, mode, sự tồn tại và **khả năng mở tệp thật** từ bên trong container mà không tiết lộ secret.
7. Gỡ lỗi missing file, permission denied, target sai, quyền thư mục và quyền host không tương thích.
8. Chọn giải pháp quyền an toàn, không vội chạy toàn bộ service bằng root hoặc biến secret thành tệp world-readable.

### 2. Ba lớp cấu hình cần phân biệt

~~~mermaid
flowchart LR
    File["Tệp nguồn trên host<br/>./secrets/api_token.txt"] --> Resource["Resource Compose<br/>secrets.api_token"]
    Resource --> Mount["Đường dẫn target<br/>/run/secrets/api_token"]
    Mount --> Process{"Tiến trình với UID/GID<br/>có quyền đọc không?"}
    Process -->|"Có"| Ready["Ứng dụng sử dụng secret"]
    Process -->|"Không"| Denied["Permission denied"]
    App["Ứng dụng tìm đường dẫn khác"] --> Missing["No such file or directory"]
~~~

Ví dụ cấu hình:

~~~yaml
services:
  api:
    image: example/api:dev
    secrets:
      - source: api_token
        target: /run/secrets/api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

Ở đây:

- **./secrets/api_token.txt** là **file nguồn trên host**, đường dẫn tương đối được giải quyết theo tệp Compose trong cấu hình thông thường.
- **api_token** dưới top-level **secrets** là **tên resource logic** mà service tham chiếu.
- **source: api_token** liên kết service tới resource được khai báo.
- **target: /run/secrets/api_token** là **đường dẫn đích trong filesystem container**.
- **Tiến trình ứng dụng** phải mở chính đường dẫn **/run/secrets/api_token**; nó không tự tìm thấy file host ở **./secrets/api_token.txt**.

**Target đúng nhưng không đọc được** và **target khác đường dẫn ứng dụng mong đợi** là hai kiểu lỗi khác nhau. Phải kiểm tra riêng.

### 3. So sánh configs, secrets, env_file và volume

| Cơ chế | Mục đích | Cách ứng dụng nhận dữ liệu | Lưu ý vận hành |
|---|---|---|---|
| **configs** | Tệp cấu hình **không nhạy cảm**, ví dụ cấu hình proxy hoặc thông số tính năng | Tệp được mount ở **target** | Kiểm tra đường dẫn, quyền đọc và cách cập nhật khi nguồn thay đổi |
| **secrets** | Cấp dữ liệu **nhạy cảm** tới service được cấp quyền | Tệp tại **target**, thường **/run/secrets/...** | Không log nội dung; nguồn file local vẫn cần bảo vệ |
| **env_file** | Nạp biến môi trường runtime cho service | Các biến có trong môi trường tiến trình | Không tự trở thành file secret; có thể bị lộ qua inspect/log |
| **environment** | Khai báo biến môi trường trực tiếp hoặc qua nội suy | Môi trường tiến trình | Không phù hợp để in hoặc lưu secret trong YAML |
| **volumes / bind mounts** | Lưu dữ liệu bền vững hoặc mount tệp/thư mục | Filesystem tại điểm mount | Quyền owner/mode, dữ liệu và lifecycle cần quản lý riêng |

**Configs không phải secrets.** Một tệp chứa hostname, timeout, route public có thể phù hợp với configs. Mật khẩu, token, private key nên đi qua cơ chế secrets phù hợp với môi trường và chính sách tổ chức.

**Secrets trong Docker Compose local không đồng nghĩa có kho mật mã tập trung.** Khi khai báo **file: ./secrets/api_token.txt**, dữ liệu vẫn tồn tại dưới dạng tệp nguồn trên host và được mount vào container theo triển khai Compose. Người có quyền đọc file nguồn hoặc quyền kiểm soát Docker Engine có thể có đường tiếp cận dữ liệu. Vẫn cần phân quyền host, backup an toàn, không commit secret, audit và quy trình rotation.

### 4. Cú pháp ngắn và đường dẫn mặc định

#### 4.1. Secrets: đường dẫn mặc định

~~~yaml
services:
  api:
    image: example/api:dev
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

Trên container Linux thông dụng, service sẽ được cấp tệp tại:

~~~text
/run/secrets/api_token
~~~

Tên file đích lấy theo **tên secret resource** khi dùng cú pháp ngắn. Ứng dụng có thể nhận đường dẫn qua biến môi trường chỉ chứa **path**:

~~~yaml
environment:
  API_TOKEN_FILE: /run/secrets/api_token
~~~

Ứng dụng phải chủ động **đọc nội dung tệp tại path đó**. Docker Compose không tự chuyển secret thành một biến môi trường có nội dung token.

#### 4.2. Configs: đường dẫn mặc định khác secrets

~~~yaml
services:
  api:
    image: example/api:dev
    configs:
      - app_settings

configs:
  app_settings:
    file: ./config/app.ini
~~~

Với container Linux, dạng ngắn của configs mặc định dùng đường dẫn như:

~~~text
/app_settings
~~~

**Không nhầm thành /run/secrets/app_settings.** Đường dẫn mặc định của configs khác secrets. Vì đường dẫn **/<tên-config>** thường không phải vị trí mà ứng dụng mong đợi, nên với configs, việc khai báo target tường minh thường giúp tài liệu và triển khai rõ ràng hơn.

Trong môi trường container Windows, vị trí mount mặc định có quy ước khác. Ví dụ và lab dưới đây dùng **Linux containers**.

#### 4.3. Cú pháp dài: target và metadata quyền

~~~yaml
services:
  api:
    image: example/api:dev
    configs:
      - source: app_settings
        target: /etc/myapp/app.ini
        uid: "10001"
        gid: "10001"
        mode: 0440
    secrets:
      - source: api_token
        target: /run/secrets/api_token
        uid: "10001"
        gid: "10001"
        mode: 0440

configs:
  app_settings:
    file: ./config/app.ini

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

| Trường | Ý nghĩa theo mô hình cấu hình | Điều cần xác nhận |
|---|---|---|
| **source** | Tên resource dưới top-level **configs** hoặc **secrets** | Resource tồn tại, tên đúng |
| **target** | Đường dẫn mount đích trong container | Ứng dụng mở đúng path, thư mục cha phù hợp |
| **uid** | UID chủ sở hữu mong muốn của tệp được cấp vào container | Có được runtime/nguồn resource hỗ trợ và thực sự áp dụng không? |
| **gid** | GID chủ sở hữu nhóm mong muốn | Nhóm của tiến trình có quyền đọc không? |
| **mode** | Bit quyền tệp được mô tả bằng dạng số bát phân, ví dụ **0440** | Mode thực tế sau mount là gì? Có bị giới hạn bởi cách mount không? |

**Quan trọng:** Việc YAML có thể biểu diễn **uid**, **gid**, **mode** không đồng nghĩa Docker Compose local sẽ tự đổi ownership/mode của **file-backed configs/secrets**. Trên đường triển khai local dùng bind mount từ file host, các thuộc tính này **không được triển khai đầy đủ như một cơ chế remap UID/GID hoặc chmod file nguồn**. Hãy đo owner/mode thực tế trong container và thử mở file bằng user ứng dụng. Không dựa vào giá trị đã viết trong YAML làm bằng chứng duy nhất.

**mode: 0440** mang nghĩa mong muốn “owner và group được đọc; không có quyền ghi”. Các bit ghi của secret không phải một cam kết writable được Compose thực hiện; secret phải được xử lý như dữ liệu chỉ đọc. Với mount bind, quyền và thuộc tính thực tế còn chịu ảnh hưởng file nguồn, driver, host OS và cơ chế chia sẻ filesystem.

### 5. UID, GID, mode và khả năng đọc một tệp

Trên hệ thống Linux:

- **UID (User ID):** mã số nhận diện user sở hữu tệp và user mà tiến trình chạy dưới.
- **GID (Group ID):** mã số group; tiến trình có thể có primary group và supplementary groups.
- **Mode:** các bit read/write/execute dành cho owner, group và others; hiển thị ví dụ **0644**, **0600**, **0440**.
- **Directory traversal:** để mở tệp tại một đường dẫn, tiến trình phải đi qua các thư mục cha có quyền truy cập cần thiết. Tệp có bit read nhưng không thể traverse thư mục cha vẫn có thể không mở được.
- **ACL, user namespace và filesystem backend:** có thể tạo hành vi khác so với chỉ kiểm tra ba nhóm bit UNIX truyền thống.

Ví dụ mode (đối với tệp thông thường):

| Mode | Owner | Group | Others | Phù hợp tình huống |
|---|---|---|---|---|
| **0644** | Đọc/ghi | Đọc | Đọc | Tệp config không nhạy cảm, trong môi trường được kiểm soát |
| **0600** | Đọc/ghi | Không | Không | Secret riêng cho đúng owner |
| **0640** | Đọc/ghi | Đọc | Không | Secret cho một nhóm được cấp phép rõ ràng |
| **0440** | Đọc | Đọc | Không | Dự kiến cho tệp chỉ đọc bởi owner/group |
| **0400** | Đọc | Không | Không | Dự kiến cho tệp chỉ owner được đọc |

Ví dụ **0640** không bảo đảm user ứng dụng đọc được nếu nó **không phải owner** và **không thuộc group sở hữu**. Trong Linux containers, khai báo:

~~~yaml
user: "10001:10001"
~~~

thường khiến tiến trình chính chạy với effective UID/GID tương ứng. Nhưng nếu mount secret source file có **owner UID khác 10001 và mode 0600**, tiến trình non-root có thể bị **EACCES / Permission denied**. Thêm **uid: "10001"** vào YAML không đủ để đổi owner của tệp file-backed trong một triển khai local không hỗ trợ remapping.

Ngược lại, một container chạy root có thể đọc nhiều tệp mà tiến trình non-root không đọc được. **Kiểm thử bằng root rồi kết luận ứng dụng non-root sẽ đọc được là một sai lầm**. Với rootless Docker, user namespace và các quyền host phức tạp, ngay cả cách quan sát quyền của root cũng cần được kiểm tra thực tế.

### 6. Phân biệt lỗi target với lỗi permissions

Cách kiểm tra nên chia hai bước độc lập:

1. **Tệp có nằm ở đúng đường dẫn ứng dụng mong đợi không?** Kiểm tra path, sự tồn tại và loại đối tượng (file hay directory).
2. **User ứng dụng có thực sự mở đọc được tệp đó không?** Thử mở file với effective UID/GID của tiến trình thực.

| Kết quả | Nguyên nhân thường gặp | Hướng tiếp theo |
|---|---|---|
| **FileNotFoundError / ENOENT** | Target khác đường dẫn ứng dụng, resource không được gán cho service, container chưa được cập nhật | Đối chiếu **source/target**, biến path và cấu hình service |
| **PermissionError / EACCES** | Owner/mode/ACL/namespace, hoặc thiếu quyền traverse thư mục cha | Kiểm tra UID/GID thực, mode file/dir, nguồn file-backed và policy host |
| **IsADirectoryError** | Đích đang là directory thay vì file, hoặc nguồn mount không đúng loại | Kiểm tra file nguồn, path target và cấu hình mount |
| **Đọc được nhưng nội dung sai** | Mount nhầm file, tệp cũ, secret chưa rotate hoặc ứng dụng cache giá trị | Xác nhận tên nguồn, phiên bản cấu hình và quy trình cập nhật |
| **Root đọc được, appuser không** | Cấu hình quyền không khớp user runtime | Sửa quyền/ownership ở nguồn hoặc quy trình cấp quyền được hỗ trợ |
| **YAML hợp lệ nhưng ứng dụng vẫn lỗi** | Compose chỉ kiểm tra cấu trúc; runtime path/permissions là câu chuyện khác | Dùng probe từ container, log ứng dụng và kiểm tra dữ liệu nguồn |

**Đặc biệt:** **docker compose config --quiet** kiểm tra cấu hình hiệu lực, **không chứng minh tiến trình đã mở được secret**. Tương tự, một healthcheck chỉ thử cổng HTTP có thể thành công trong khi một endpoint cần đọc secret vẫn lỗi.

### 7. Bài lab: kiểm tra file target và quyền bằng root/non-root

Ta dựng một lab tự chứa với hai service **root_probe** và **app_probe**. Cả hai được build từ cùng Dockerfile Python và nhận **cùng hai resource**:

- **Config**: tệp **config/app.ini** được mount vào **/etc/lesson/app.ini**.
- **Secret**: tệp **secrets/service_token.txt** được mount vào **/run/secrets/service_token**.

Điểm khác biệt là **root_probe chạy UID 0**, còn **app_probe chạy UID/GID 10001**. Cả hai in metadata filesystem và kết quả thử mở đọc, **không in nội dung secret**. Nhờ vậy, bạn thấy trực tiếp metadata đã khai báo có thật sự tạo ra quyền tương ứng trên Docker Engine đang dùng hay không.

#### 7.1. Chuẩn bị môi trường và thư mục

Cần Docker Engine và Docker Compose plugin v2 đang chạy, có thể tải image **python:3.12-slim**, terminal và trình soạn thảo. Lab dùng **Linux containers**, không publish cổng và không cần network giữa các service.

~~~bash
docker version
docker compose version
docker info
~~~

Tạo thư mục:

~~~text
compose-permission-lab/
├── compose.yaml
├── .gitignore
├── config/
│   └── app.ini
├── secrets/
│   └── service_token.txt
└── probe/
    ├── Dockerfile
    └── probe.py
~~~

Tất cả lệnh **docker compose** tiếp theo được gọi từ **compose-permission-lab**, nơi chứa **compose.yaml**.

Tạo **config/app.ini**:

~~~ini
[app]
name = permission-lab
mode = local
log_level = info
~~~

Tạo **secrets/service_token.txt** (chỉ dùng giá trị minh họa, không phải token thật):

~~~text
lab-only-token-not-for-production
~~~

Tạo **.gitignore**:

~~~gitignore
secrets/
.env
~~~

**Tệp secret không được đưa vào Git.** Có **.gitignore** chưa đủ bảo vệ nếu tệp đã từng được commit; cần xem lịch sử repository và quy trình rotate credential nếu có rò rỉ. Tệp config trong lab không nhạy cảm, có thể được quản lý bằng version control tùy chính sách dự án.

Trên Linux/WSL với filesystem hỗ trợ quyền POSIX, để tạo tình huống dễ quan sát:

~~~bash
chmod 0644 ./config/app.ini
chmod 0600 ./secrets/service_token.txt
ls -l ./config/app.ini ./secrets/service_token.txt
~~~

**Không chạy chmod 0777 hoặc chmod 0644 cho secret chỉ để “sửa nhanh” Permission denied.** Các lệnh chmod trên là dành cho **hai tệp lab** đã tạo. Trên Windows với Docker Desktop, cách biểu diễn permission/owner của file được chia sẻ vào Linux container có thể khác POSIX host; nếu kết quả không giống Linux native, vẫn dùng bước đo metadata/khả năng mở file để đưa ra kết luận trên runtime của bạn.

#### 7.2. Viết chương trình kiểm tra mà không tiết lộ nội dung

Tạo **probe/probe.py**:

~~~python
import json
import os
import stat
import sys
import time
from pathlib import Path


TARGETS = {
    "config": Path("/etc/lesson/app.ini"),
    "secret": Path("/run/secrets/service_token"),
}


def inspect_file(label: str, path: Path) -> None:
    result = {
        "name": label,
        "target": str(path),
        "effective_uid": os.geteuid(),
        "effective_gid": os.getegid(),
        "exists": False,
        "readable": False,
    }

    try:
        metadata = path.stat()
        result["exists"] = True
        result["is_file"] = stat.S_ISREG(metadata.st_mode)
        result["owner_uid"] = metadata.st_uid
        result["owner_gid"] = metadata.st_gid
        result["mode"] = format(stat.S_IMODE(metadata.st_mode), "04o")
    except OSError as exc:
        result["stat_error"] = type(exc).__name__
        print(json.dumps(result), flush=True)
        return

    try:
        with path.open("rb") as stream:
            first_byte = stream.read(1)
        result["readable"] = True
        result["nonempty"] = bool(first_byte)
    except OSError as exc:
        result["open_error"] = type(exc).__name__

    # Không in nội dung config hoặc secret.
    print(json.dumps(result), flush=True)


def inspect_targets() -> None:
    print(
        json.dumps({
            "process_uid": os.geteuid(),
            "process_gid": os.getegid(),
            "groups": os.getgroups(),
        }),
        flush=True,
    )
    for label, path in TARGETS.items():
        inspect_file(label, path)


if __name__ == "__main__":
    inspect_targets()
    if "--once" not in sys.argv:
        while True:
            time.sleep(60)
~~~

Đoạn chương trình:

- Dùng **os.geteuid**, **os.getegid**, **os.getgroups** để nhận diện quyền của tiến trình.
- Dùng **path.stat()** để quan sát owner UID/GID và mode mà container thực sự nhìn thấy.
- Dùng **path.open("rb")** đọc **một byte** để kiểm chứng quyền truy cập thực, nhưng **không đưa byte đó vào log**.
- Ghi rõ **FileNotFoundError**, **PermissionError** hoặc lỗi filesystem khác dưới tên exception.
- Giữ container chạy nếu không có **--once** để ta có thể dùng **docker compose exec**; lệnh **--once** in kết quả một lần rồi thoát.

**Đừng thay phép thử bằng cách log toàn bộ tệp secret hoặc in mọi biến môi trường.** Trong vận hành thực, dữ liệu nhạy cảm có thể đi vào log aggregation, issue và hệ thống quan sát.

Tạo **probe/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /opt/probe

# Tạo sẵn thư mục cha của config target.
RUN mkdir -p /etc/lesson

COPY probe.py /opt/probe/probe.py

CMD ["python", "-u", "/opt/probe/probe.py"]
~~~

Chúng ta tạo **/etc/lesson** trước khi mount để đường dẫn đích của config rõ ràng. Không cố **RUN chown /run/secrets/service_token** trong Dockerfile: tệp secret chỉ được mount **khi container chạy**, nên thao tác build image không thể đổi owner của tệp được cấp ở runtime.

#### 7.3. Khai báo Compose

Tạo **compose.yaml**:

~~~yaml
name: compose-permission-lab

services:
  root_probe:
    build:
      context: ./probe
    user: "0:0"
    configs:
      - source: app_config
        target: /etc/lesson/app.ini
        uid: "10001"
        gid: "10001"
        mode: 0440
    secrets:
      - source: service_token
        target: /run/secrets/service_token
        uid: "10001"
        gid: "10001"
        mode: 0440

  app_probe:
    build:
      context: ./probe
    user: "10001:10001"
    configs:
      - source: app_config
        target: /etc/lesson/app.ini
        uid: "10001"
        gid: "10001"
        mode: 0440
    secrets:
      - source: service_token
        target: /run/secrets/service_token
        uid: "10001"
        gid: "10001"
        mode: 0440

configs:
  app_config:
    file: ./config/app.ini

secrets:
  service_token:
    file: ./secrets/service_token.txt
~~~

Chỉ có hai tệp nguồn dưới **config/** và **secrets/**; service root và non-root đều nhận chúng tại cùng **target** trong namespace filesystem riêng của container.

**Tại sao khai báo uid/gid/mode = 10001/10001/0440?** Để kiểm chứng chênh lệch giữa **giá trị mong muốn trong YAML** với **owner/mode thực tế**. Trong Docker Compose local, file-backed configs/secrets có thể được triển khai bằng bind mounts và **không áp dụng UID/GID/mode theo kỳ vọng của long syntax**. Đây là **thí nghiệm để quan sát**, không phải ví dụ cam kết non-root chắc chắn đọc được secret sau khi thêm ba trường đó.

**Tại sao cả hai service cùng dùng một resource?** Để so sánh có kiểm soát: vị trí target giống nhau, nhưng effective UID/GID của tiến trình khác nhau. Kết quả có thể thay đổi theo Docker Engine, Docker Desktop, userns/rootless và quyền thực của file nguồn. Hãy tin **phép thử runtime**, không đoán từ YAML.

#### 7.4. Chạy và đọc kết quả

~~~bash
docker compose config --quiet
docker compose config --services
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=30 root_probe app_probe
~~~

Kỳ vọng **config --quiet** không báo lỗi và **config --services** liệt kê **root_probe**, **app_probe**. Hai container in metadata và trạng thái đọc file rồi tiếp tục sống bằng vòng **sleep**.

Kiểm chứng trực tiếp:

~~~bash
docker compose exec -T root_probe python /opt/probe/probe.py --once
docker compose exec -T app_probe python /opt/probe/probe.py --once
~~~

Ví dụ **dạng đầu ra** minh họa (không phải giá trị UID/mode cố định trên mọi môi trường):

~~~json
{
  "name": "secret",
  "target": "/run/secrets/service_token",
  "effective_uid": 10001,
  "effective_gid": 10001,
  "exists": true,
  "readable": false,
  "owner_uid": 1000,
  "owner_gid": 1000,
  "mode": "0600",
  "open_error": "PermissionError"
}
~~~

Kết quả cụ thể phụ thuộc file nguồn và cách mount của Docker Engine. Nếu người tạo file có owner UID **10001**, hoặc host filesystem cung cấp permission theo cách khác, app_probe có thể đọc được. **Việc đọc được cũng không chứng minh Compose đã áp dụng uid/gid khai báo**; hãy so owner/mode trước và sau, kiểm tra hành vi thực tế của backend đang dùng.

Những câu hỏi cần trả lời:

1. Cả hai service có thấy **/etc/lesson/app.ini** và **/run/secrets/service_token** không?
2. **effective_uid** của root_probe và app_probe khác nhau đúng như **user** đã khai báo không?
3. **owner_uid**, **owner_gid**, **mode** của tệp mount có bằng **10001, 10001, 0440** như mong muốn không?
4. App_probe có **open()** được cả config lẫn secret không? Nếu không, tên lỗi là gì?
5. Root_probe có đọc được file mà app_probe không đọc được không? Nếu có, vì sao không thể dùng kết quả từ root_probe để kết luận app_probe sẽ hoạt động?

### 8. Hỗ trợ UID/GID/mode trong thực tế: điều gì có thể và không thể dựa vào?

Đây là trọng tâm của bài học. **Compose Specification** cho phép mô tả **uid**, **gid** và **mode** trong cú pháp dài. Nhưng triển khai phụ thuộc vào loại resource và backend thực tế:

| Ngữ cảnh | Cách hiểu phù hợp | Cần kiểm chứng |
|---|---|---|
| **Docker Compose local + config từ file:** **configs.app_config.file** | Compose có thể mount tệp từ host; các yêu cầu UID/GID/mode không được áp dụng đầy đủ như metadata của một config độc lập | Owner/mode trong container và thử đọc bằng user thực |
| **Docker Compose local + secret từ file:** **secrets.service_token.file** | File-backed secret thường dựa trên bind mount; không giả định **uid/gid/mode** được remap/chmod theo YAML | Tệp nguồn, mount, effective UID/GID, quyền đọc |
| **Resource do hệ thống hỗ trợ cấp quyền riêng quản lý** | Một runtime/orchestrator có thể hỗ trợ ownership/mode theo cách khác | Tài liệu backend/phiên bản và phép thử runtime |
| **File source trên Windows/macOS qua Docker Desktop** | Quy tắc chia sẻ file/permission có thể khác Linux native | Kết quả stat/open trong Linux container, không suy chỉ từ host UI |
| **Rootless Docker hoặc userns-remap** | UID bên trong container có thể ánh xạ khác UID trên host | Owner/mapping, quyền mở file và filesystem backend |

**Không được suy:** “Tôi thêm **uid: "10001"**, vậy secret chắc chắn trở thành owner 10001.” Với file-backed secret trong local Compose, đây không phải bảo đảm đáng tin.

**Không được suy:** “Tôi thêm **mode: 0440**, vậy mọi người thuộc group 10001 đều đọc được.” Nếu GID thực tế khác hoặc quyền được host/backend xử lý khác, ứng dụng vẫn có thể gặp **Permission denied**.

**Không được suy:** “docker compose config --quiet thành công, vậy UID/GID và mode đã được enforce.” Lệnh đó kiểm tra cấu hình, không thay thế kiểm tra filesystem khi container chạy.

**Không được suy:** “Root có thể đọc, vậy non-root cũng có thể đọc.” Quyền phải được thử bằng chính tài khoản mà ứng dụng vận hành.

Trong cả trường hợp secret và config, việc read-only mount giúp hạn chế ghi qua mount, nhưng **read-only không đồng nghĩa readable**. Một file có thể chỉ đọc ở mức mount nhưng vẫn không có quyền **read** cho UID của ứng dụng.

### 9. Cách xử lý Permission denied mà không làm yếu bảo mật

Nếu **app_probe** hoặc service thật báo **Permission denied**, hãy chọn giải pháp theo loại dữ liệu và nền tảng:

**Bước A — kiểm tra đúng file, đúng service.** Xác nhận **source** trỏ đúng resource; **target** đúng path app đọc; service đã được cấp resource. Nếu nguồn nằm trên host, kiểm tra file nguồn và quyền truy cập thực.

**Bước B — xác nhận user runtime.** Xem **user:** dưới service, Dockerfile **USER**, lệnh entrypoint có tự chuyển user hay không, supplementary groups và kết quả **os.geteuid/getegid** trong tiến trình.

**Bước C — đo thay vì đoán.** Dùng **stat**, **open()** hoặc phép thử có kiểm soát. Một phép thử chạy dưới root thường chỉ dùng để phân biệt lỗi target với lỗi quyền, **không phải giải pháp vận hành lâu dài**.

**Bước D — cấp quyền tối thiểu theo cơ chế thực sự được hỗ trợ.** Trên Linux native, nếu nguồn file và group thuộc phạm vi bạn quản lý, có thể tổ chức quyền đọc theo một **UID/GID được đối chiếu thực tế**; tệp secret vẫn nên giữ mức đọc tối thiểu, chẳng hạn owner-only hoặc nhóm được phép. Nếu runtime hỗ trợ native secret ownership, có thể dùng tính năng đó. Với môi trường phức tạp, cân nhắc một bước init được kiểm soát để đọc secret từ mount và đặt vào vùng lưu trữ tạm có owner/mode phù hợp trước khi hạ quyền tiến trình — nhưng phải thiết kế tránh đưa secret vào image layer, log, biến môi trường hoặc vùng lưu trữ không mong muốn.

**Bước E — kiểm chứng end-to-end.** Sau khi thay đổi, recreate service nếu cần để áp dụng cấu hình mount mới, thử đọc file với đúng user và chạy chức năng ứng dụng thực sự cần secret.

**Những cách không nên làm để “cho nhanh”:**

- **chmod 777 secrets/service_token.txt** hoặc đặt secret public readable.
- Đổi toàn bộ application container thành **root** mà không đánh giá đặc quyền.
- **COPY secret vào Dockerfile** hoặc lưu token trong **build.args** để tránh lỗi mount.
- In nguyên secret bằng **cat**, **docker compose logs** hay HTTP endpoint để xem nó có tồn tại hay không.
- Dựa vào UID/GID khai báo trong Compose YAML mà không kiểm chứng runtime.

Nếu tệp nguồn đã bị lưu vào Git hoặc log, chỉ sửa chmod không làm token an toàn trở lại. Cần xử lý rò rỉ/rotation theo quy trình.

### 10. Kiểm chứng target path sai bằng một thay đổi có kiểm soát

Trong bài lab, **probe.py** tìm config ở:

~~~python
Path("/etc/lesson/app.ini")
~~~

Giả sử bạn thay **target của app_probe** trong Compose:

~~~yaml
configs:
  - source: app_config
    target: /etc/lesson/settings.ini
    uid: "10001"
    gid: "10001"
    mode: 0440
~~~

nhưng **không sửa probe.py**. Sau khi áp dụng:

~~~bash
docker compose config --quiet
docker compose up -d --force-recreate app_probe
docker compose exec -T app_probe python /opt/probe/probe.py --once
~~~

Kỳ vọng chương trình báo không tìm thấy **/etc/lesson/app.ini**. Tuy nhiên resource config thực tế đã được mount dưới tên **/etc/lesson/settings.ini**. Đây là **lỗi lệch target và đường dẫn ứng dụng**, không phải thiếu quyền đọc của tệp đúng.

Có hai phương án sửa:

1. Khôi phục **target: /etc/lesson/app.ini** để phù hợp mã hiện tại; hoặc
2. Sửa ứng dụng dùng **/etc/lesson/settings.ini**, build lại image, rồi cập nhật container.

Chọn phương án phù hợp quy ước runtime. Không thêm **chmod** để chữa **FileNotFoundError** khi ứng dụng đang mở sai đường dẫn.

Tương tự với secrets, nếu thay target thành **/run/secrets/token_v2** trong khi ứng dụng vẫn mở **/run/secrets/service_token**, hệ thống có thể vẫn khởi động nhưng chức năng cần token sẽ lỗi. Vì vậy nên truyền **đường dẫn token** thành cấu hình rõ ràng, chẳng hạn **SERVICE_TOKEN_FILE=/run/secrets/service_token**, và kiểm tra tệp đúng path khi chạy.

**Sau thí nghiệm, trả Compose về target ban đầu** và chạy **docker compose up -d app_probe** để tiếp tục với cấu hình nhất quán.

### 11. Thay source file, cập nhật runtime và vòng đời

Source của file-backed config/secret nằm trên host:

~~~yaml
configs:
  app_config:
    file: ./config/app.ini

secrets:
  service_token:
    file: ./secrets/service_token.txt
~~~

Nếu nội dung file nguồn đổi, việc container đang mở mount có nhìn thấy thay đổi hay không phụ thuộc vào cơ chế mount, cách thay file và cách ứng dụng đọc dữ liệu. Một số ứng dụng **chỉ đọc config/secret lúc startup**, nên dù bytes của file đã thay đổi, tiến trình vẫn dùng bản đã nạp trước đó. Ngoài ra, cách thay file bằng đổi tên atomically và các backend chia sẻ file có thể ảnh hưởng inode/mount.

**Quy trình an toàn khi cập nhật**:

1. Tạo/rotate giá trị mới ở nguồn secret đã được bảo vệ.
2. Kiểm tra quyền file, vị trí source và kế hoạch phân phối.
3. Áp dụng lại cấu hình Compose hoặc recreate service theo cơ chế mà runtime yêu cầu.
4. Kiểm tra **target**, owner/mode và khả năng mở file bằng user của ứng dụng.
5. Kiểm tra hành vi ứng dụng thực tế đã dùng giá trị mới, không chỉ thấy tệp tồn tại.
6. Thu hồi token cũ theo quy trình sau khi xác nhận chuyển đổi.

**docker compose restart** chỉ restart container hiện tại; nó không phải một cơ chế bảo đảm mount mới hoặc áp dụng thay đổi Compose YAML. Với thay đổi target/resource, **docker compose up -d** để Compose xét recreate là lựa chọn thích hợp hơn. Khi cần chắc chắn tạo container mới trong lab có thể dùng **--force-recreate**, nhưng tránh áp dụng máy móc trên hệ thống đang có traffic hoặc dữ liệu trạng thái.

### 12. Đọc metadata và quyền mà không để lộ secret

Một số lệnh kiểm chứng có thể hữu ích, tùy image container có tool tương ứng hay không:

~~~bash
docker compose ps -a
docker compose logs --tail=30 app_probe
docker compose exec -T app_probe id
docker compose exec -T app_probe ls -l /etc/lesson/app.ini /run/secrets/service_token
~~~

Lệnh **ls -l** hiển thị metadata, nhưng **không phải phép thử mở tệp thật**. Lab cung cấp Python để kiểm tra chính xác hơn:

~~~bash
docker compose exec -T app_probe python /opt/probe/probe.py --once
~~~

Nếu muốn kiểm tra riêng sự tồn tại mà không chạm tới nội dung:

~~~bash
docker compose exec -T app_probe python -c "from pathlib import Path; p=Path('/run/secrets/service_token'); print(p.exists(), p.is_file())"
~~~

Kết quả **exists=True** vẫn chưa chứng minh đọc được. Nếu cần kiểm chứng đọc, dùng chương trình đã bắt **PermissionError**, đọc một byte và **không log byte đó**.

Đừng dùng **docker compose config** để đăng nội dung cấu hình lên issue không kiểm tra trước: YAML có thể chứa đường dẫn source, các biến nội suy, mật khẩu vô tình đặt trong environment hoặc thông tin tổ chức nhạy cảm. Ngay cả output metadata cũng cần review theo chính sách bảo mật.

### 13. Tình huống thực tế: service non-root cần secret tại path cố định

Giả sử một HTTP API chạy theo nguyên tắc least privilege:

~~~yaml
services:
  api:
    image: example/orders-api:1.0
    user: "10001:10001"
    environment:
      API_TOKEN_FILE: /run/secrets/orders_token
    secrets:
      - source: orders_token
        target: /run/secrets/orders_token
        uid: "10001"
        gid: "10001"
        mode: 0440

secrets:
  orders_token:
    file: ./secrets/orders_token.txt
~~~

Đây là **ví dụ cú pháp**, không phải một stack tự chạy: cần thay **image** bằng artifact thực, có tệp secret được cấp, và ứng dụng phải biết đọc **API_TOKEN_FILE**. **Điểm cần kiểm tra trước khi dùng production**:

- Container thực tế có chạy dưới UID/GID **10001** không, hay entrypoint hạ quyền/đổi group?
- Có tồn tại file **/run/secrets/orders_token** hay không?
- Owner/mode runtime có đúng không, hay đang phản ánh host file?
- Effective user **10001** có thật sự mở được file không?
- Ứng dụng mở tệp ở startup hay đọc lại khi token thay đổi?
- Nếu token không thể đọc được, healthcheck có phát hiện đúng chức năng phụ thuộc token không?
- File nguồn có được bảo vệ, sao lưu/rotate và loại khỏi Git/log không?

Không có câu trả lời cho các câu hỏi đó chỉ nhờ ba dòng **uid/gid/mode**. Với các file-backed resource của Compose local, **sự hỗ trợ thực tế cần được xác minh trên chính môi trường triển khai**.

### 14. Config target, secret target và đường dẫn trên máy host

Cần tránh bốn nhầm lẫn phổ biến:

**Nhầm lẫn 1 — dùng đường dẫn host trong mã ứng dụng.**

~~~yaml
secrets:
  orders_token:
    file: ./secrets/orders_token.txt
~~~

Đường dẫn **./secrets/orders_token.txt** là phía **host**. Ứng dụng trong container không mặc nhiên thấy tệp ở path này. Nó thấy tệp ở **target** mà Compose cấp, ví dụ **/run/secrets/orders_token**.

**Nhầm lẫn 2 — cho rằng configs cũng nằm ở /run/secrets.** Nếu dùng short syntax config, Linux mặc định có thể là **/<tên-config>**. Chọn **target: /etc/myapp/app.ini** nếu ứng dụng cần đường dẫn đó.

**Nhầm lẫn 3 — khai báo resource top-level nhưng chưa cấp cho service.** Chỉ viết:

~~~yaml
secrets:
  orders_token:
    file: ./secrets/orders_token.txt
~~~

mà thiếu:

~~~yaml
services:
  api:
    image: example/orders-api:1.0
    secrets:
      - orders_token
~~~

thì service **api** không được cấp secret chỉ vì resource tồn tại ở top-level.

**Nhầm lẫn 4 — tạo sẵn file trong image rồi nghĩ nó không bị che khuất.** Khi mount config/secret vào một target tương ứng với file đã có trong image, nội dung mount sẽ được nhìn thấy tại target trong lúc container chạy và có thể che khuất file được đóng gói ở đó. Vì vậy hãy chọn đường dẫn có chủ đích, không mount chồng lên vị trí hệ thống/người dùng không kiểm soát.

### 15. Gỡ lỗi thường gặp theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách xử lý đúng |
|---|---|---|
| **No such file or directory** khi app đọc secret | Sai target, sai path app, service chưa được cấp secret | Đối chiếu **source**, **target**, path trong app, tên service và config hiệu lực |
| **Permission denied** với app non-root | UID/GID/mode thực tế không cho phép mở file | Đo **geteuid/getegid/stat/open**; sửa quyền nguồn hoặc cơ chế cấp secret có hỗ trợ |
| **Đã viết uid/gid=10001 nhưng file vẫn owner khác** | File-backed mount của Compose local không remap UID/GID như mong đợi | Không dựa vào YAML; kiểm tra backend và chọn giải pháp cấp quyền được hỗ trợ |
| **Đặt mode 0440 nhưng mode thực tế khác** | Quyền phản ánh source file/backend; metadata cấu hình không được enforce như nghĩ | Quan sát file thực, không sửa bằng chmod 777 |
| **Root mở được, non-root lỗi** | Quyền chưa cấp cho user ứng dụng | Dùng đúng user để thử; áp dụng least privilege |
| **docker compose config --quiet chạy thành công nhưng app lỗi** | Validate schema không đo filesystem và quyền runtime | Inspect mount/path và chạy probe trong container |
| **Secret được mount nhưng ứng dụng vẫn dùng token cũ** | Ứng dụng cache lúc startup hoặc mount chưa được cập nhật theo cách mong muốn | Lập quy trình rotate/recreate/reload và kiểm chứng hành vi ứng dụng |
| **Source config không tìm thấy trên host** | Đường dẫn **file:** sai hoặc tệp chưa tồn tại/thiếu quyền | Kiểm tra file nguồn theo vị trí Compose, quyền host và tên tệp |
| **Tệp xuất hiện thành thư mục** | Sai nguồn/đích mount hoặc đang trỏ thư mục thay vì file | Kiểm tra loại đối tượng nguồn và target trước khi chạy |
| **File đọc được trên Linux nhưng khác trên Docker Desktop** | Quy tắc file sharing, UID mapping hoặc permissions khác | Kiểm tra runtime thực tế; không áp dụng giả định POSIX một cách máy móc |
| **Container start nhưng endpoint cần secret trả lỗi** | Startup/healthcheck không kiểm tra đường đi cần secret | Thiết kế probe đúng chức năng và kiểm soát không lộ dữ liệu |
| **Secret bị lộ trong CI log** | In nội dung file, output env hoặc debug quá chi tiết | Ngừng log giá trị, revoke/rotate token, kiểm soát log/artifact |
| **config/secret target không thể mount** | Target path va chạm, thiếu quyền, image/read-only rootfs hoặc nền tảng mount giới hạn | Xem lỗi tạo container và cấu hình filesystem trong image; thử path thích hợp |

**Trình tự xử lý nên dùng:**

1. Xác định **service**, **resource** và **target path**.
2. Chạy **docker compose config --quiet**; kiểm tra resource đã được khai báo ở cả top-level và service.
3. Kiểm tra container có chạy không bằng **docker compose ps -a** và log startup.
4. Dưới đúng user runtime, đo **UID/GID**, **stat** target và **thử mở đọc**.
5. Nếu thiếu file, sửa **target/source**; nếu không có quyền, sửa **cơ chế cấp quyền**; nếu file đúng và đọc được nhưng app sai, xem logic ứng dụng/rotation.
6. Kiểm tra lại sau khi Compose áp dụng thay đổi và ghi nhận cách kiểm chứng không tiết lộ secret.

### 16. Các khác biệt nền tảng cần lưu ý

**Linux Docker Engine thông thường:** các file-backed configs/secrets của local Compose có thể phản ánh ownership/permissions của file trên host hoặc cách bind mount được triển khai. Thay đổi UID/GID trong YAML không nên được xem là đã thay đổi quyền thực.

**Rootless Docker / userns-remap:** UID/GID trong container có thể ánh xạ sang UID/GID khác trên host. Owner hiển thị bên trong container và khả năng mở file chịu ảnh hưởng namespace và quyền host. Không tự **chown** tệp nguồn production theo số UID container khi chưa hiểu mapping.

**Docker Desktop trên Windows/macOS:** tệp host có thể được chia sẻ vào Linux VM qua backend filesystem khác, nên kết quả stat/mode không nhất thiết giống chmod trên host. Thực hiện lab rồi kiểm chứng runtime thay vì hứa hẹn một owner/mode cố định trên mọi máy.

**Runtime/orchestrator khác Docker Compose local:** việc cấp configs/secrets do service manager thực hiện có thể hỗ trợ uid/gid/mode khác. Nếu môi trường deploy không giống local Compose, đọc tài liệu đúng backend và chạy một phép thử tương đương trong môi trường triển khai thật.

**Tệp nguồn là tệp local:** secret file vẫn có vòng đời host file, không tự được mã hóa ở rest hay xoay vòng. Có quyền quản trị Docker Engine thường là một đặc quyền mạnh; giới hạn quyền truy cập Engine và host là phần quan trọng của mô hình bảo mật.

### 17. Dữ liệu bền vững, mạng và healthcheck liên quan thế nào?

Mặc dù bài học nói về tệp cấu hình và secret, một stack thực tế có thể gồm PostgreSQL, Redis, API và reverse proxy:

- **Config** của reverse proxy có thể quyết định upstream hostname/port. Target sai khiến Nginx không load config; sửa DNS hoặc publish cổng không giải quyết được việc Nginx đọc nhầm file.
- **Secret** của API chứa DB password. Nếu file mount đúng nhưng UID của API không có quyền mở, API có thể start mà endpoint truy cập DB lỗi; **depends_on: condition: service_healthy** cho DB không sửa được permission của API.
- **Volume** của database bảo toàn dữ liệu qua recreate nhưng không chứa secret manager hoặc backup đáng tin theo mặc định. Không chạy **docker compose down -v** để sửa **Permission denied** của secret.
- **Healthcheck** nên đo chức năng phù hợp với mục đích. Một check chỉ gọi **/health** của HTTP server có thể không phát hiện lỗi đọc token ở một endpoint khác; cần bổ sung integration test hoặc readiness check phù hợp mà không lộ dữ liệu bí mật.
- **Mạng** và alias xác định cách service kết nối; không thay thế kiểm tra target path và quyền filesystem.

Để stack có thể tái tạo, cần quản lý **schema Compose**, **đường dẫn nguồn hợp lệ trên máy**, **phiên bản image**, **UID/GID runtime** và **quy trình cấp secrets** như các phần của cùng một hợp đồng triển khai.

### 18. Bài tập thực hành

**Bài A — Dự đoán target mặc định.** Với container Linux, nếu một service khai báo:

~~~yaml
configs:
  - app_settings
secrets:
  - api_token
~~~

hãy cho biết đường dẫn mặc định của hai resource. Đáp án định hướng: config thường ở **/app_settings**, secret thường ở **/run/secrets/api_token**. Không nên nhầm hai prefix và nên khai báo target tường minh khi ứng dụng cần path ổn định.

**Bài B — Giải thích tại sao uid/gid trong YAML chưa đủ.** Lab khai báo **uid/gid: "10001"** và **mode: 0440** cho secret nhưng **app_probe** không đọc được. Nêu ít nhất ba giả thuyết cần kiểm tra: owner/mode thật của file-backed bind mount, UID/GID thực của tiến trình, supplementary groups, quyền host/namespace hoặc đường dẫn target. Chỉ ra phép thử phù hợp bằng **os.stat** và **open()**.

**Bài C — Phân biệt target sai với permission sai.** Sửa target config thành **/etc/lesson/settings.ini** nhưng giữ probe mở **/etc/lesson/app.ini**. Dự đoán loại lỗi; so sánh với trường hợp đúng target nhưng appuser bị từ chối đọc file. Đáp án: trường hợp đầu là **FileNotFoundError** tại path ứng dụng; trường hợp sau là **PermissionError** khi mở đúng path.

**Bài D — Viết cấu hình cho ứng dụng.** Một service cần config không nhạy cảm tại **/etc/orders/app.ini** và token tại **/run/secrets/orders_token**. Hãy viết top-level resources, long syntax service và biến **ORDERS_TOKEN_FILE** chứa path. Trình bày vì sao vẫn phải kiểm chứng quyền đọc của user ứng dụng.

**Bài E — Phê bình cách sửa lỗi nguy hiểm.** Khi non-root không đọc được secret, đồng đội đề xuất **chmod 777** cho file nguồn rồi commit file vào Git. Hãy nêu hậu quả, cách phát hiện rò rỉ và phương án thay thế có quyền tối thiểu.

**Bài F — Kiểm tra ứng dụng thật.** Giả sử probe đọc file thành công nhưng endpoint thực tế vẫn báo authentication failed. Hãy liệt kê những khả năng ngoài filesystem: file chứa credential không đúng, newline/ký tự định dạng, database đã rotate password, ứng dụng đọc nhầm key, token hết hạn, ứng dụng chỉ nạp khi startup. Không in token để kiểm tra.

**Bài G — Sự khác nhau giữa local và CI.** Cùng Compose file chạy được trên máy Linux của một thành viên nhưng thất bại trên Docker Desktop. Hãy nêu vì sao không nên kết luận chỉ từ YAML, đề xuất bộ kiểm tra runtime UID/GID/mode và mô tả cách ghi nhận kết quả theo nền tảng.

**Bài H — Gắn với healthcheck.** Một API có healthcheck chỉ đo TCP 8000, trong khi chức năng chính cần đọc tệp **/run/secrets/api_token**. Vì sao API có thể healthy nhưng vẫn không chạy đúng nghiệp vụ? Đề xuất một integration test an toàn để xác nhận tác vụ sử dụng token mà không ghi secret vào log.

### 19. Checklist trước khi đưa stack vào sử dụng

- [ ] Tôi phân biệt được source file trên host với target path trong container.
- [ ] Tôi biết configs và secrets có đường dẫn mặc định khác nhau trên Linux.
- [ ] Tôi khai báo resource ở top-level **và** cấp cho đúng service.
- [ ] Tôi không dùng config thường để lưu token/password nhạy cảm.
- [ ] Tôi không đưa secret vào Dockerfile, Git, build args hoặc log.
- [ ] Tôi đã kiểm tra target là file đúng nơi ứng dụng đọc.
- [ ] Tôi biết effective UID/GID của tiến trình ứng dụng và các group bổ sung.
- [ ] Tôi đã quan sát owner UID/GID/mode thực tế của file mount trong container.
- [ ] Tôi hiểu file-backed configs/secrets trong Compose local không bảo đảm uid/gid/mode theo YAML.
- [ ] Tôi đã thử **open()** bằng user ứng dụng, không chỉ thử bằng root hoặc chạy **config --quiet**.
- [ ] Tôi đã đánh giá quyền host, user namespace hoặc Docker Desktop khi kết quả khác kỳ vọng.
- [ ] Tôi không dùng world-readable permissions hoặc root cho toàn service như giải pháp mặc định.
- [ ] Tôi biết việc sửa source/target hoặc rotate secret có thể cần reload/recreate ứng dụng.
- [ ] Tôi đã xác nhận healthcheck/integration test đo đúng đường chức năng cần secret.
- [ ] Tôi không xóa volume chứa dữ liệu chỉ để khắc phục lỗi secret/config.

Kết thúc lab, nếu không còn dùng hai container kiểm tra:

~~~bash
docker compose down
~~~

Lệnh này chỉ dọn container/network của project lab theo cấu hình; **không xóa hai tệp nguồn** trong thư mục **config/** và **secrets/**. Bạn phải quản lý việc giữ hoặc xóa các tệp nguồn theo chính sách bảo mật của dự án. Lab không sử dụng named volume; trong stack thật, **không thêm down -v** chỉ để dọn cấu hình vì có thể mất dữ liệu bền vững.

**Kết quả mong đợi:** Bạn có thể xác minh chính xác configs/secrets được mount **vào đâu**, tiến trình có **quyền đọc thật hay không** và liệu **uid/gid/mode** trong YAML có được môi trường triển khai hỗ trợ như mong đợi. Thay vì suy luận từ cấu hình, bạn dùng bằng chứng từ đường dẫn, metadata, effective UID/GID và phép thử mở tệp an toàn để xử lý sự cố, bảo vệ secret và xây dựng stack Compose có thể tái tạo.
