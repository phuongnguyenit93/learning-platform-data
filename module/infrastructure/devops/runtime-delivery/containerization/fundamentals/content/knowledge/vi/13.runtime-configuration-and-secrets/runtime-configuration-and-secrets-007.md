# Cấp secret lúc chạy qua tệp mount với quyền truy cập tối thiểu

Trong chương **Cấu hình runtime và quản lý thông tin nhạy cảm**, bài học này trình bày cách cung cấp secret cho container tại thời điểm chạy bằng tệp được mount vào filesystem của container. Ứng dụng đọc secret từ một đường dẫn được xác định, còn người vận hành kiểm soát container nào được nhận tệp, tệp được nhìn thấy ở đâu, tiến trình nào có quyền đọc và secret được thay mới như thế nào.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Quản lý secret qua tệp mount giúp tách thông tin nhạy cảm khỏi image và cấu hình công khai, đồng thời giới hạn phạm vi truy cập theo nguyên tắc đặc quyền tối thiểu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt secret với cấu hình runtime thông thường.
- Giải thích vì sao secret nên được cấp lúc chạy thay vì đóng gói vào image.
- Mount một tệp secret vào đúng container và đúng đường dẫn.
- Giới hạn quyền đọc bằng owner, group, mode và danh tính tiến trình.
- Dùng Docker Compose secrets, Docker Swarm secrets hoặc Podman secrets theo khả năng của môi trường.
- Phân biệt runtime secret mount với BuildKit build secret.
- Kiểm tra ứng dụng đọc secret từ tệp mà không in giá trị ra log.
- Lập quy trình cấp mới, xoay vòng, thu hồi và kiểm toán secret.
- Nhận diện giới hạn bảo mật của bind mount và các rủi ro từ host, daemon hoặc tiến trình có quyền cao.

## 1. Secret là gì và vì sao cấp lúc chạy?

Secret là dữ liệu nhạy cảm mà ứng dụng cần để xác thực hoặc bảo vệ một hoạt động. Ví dụ:

- Mật khẩu kết nối database.
- API token dùng gọi dịch vụ bên ngoài.
- Private key hoặc client certificate.
- Credential để truy cập message broker.
- Token truy cập package registry hoặc object storage.
- Khóa mã hóa dùng trong một chức năng của ứng dụng.

Secret khác cấu hình thông thường ở mức độ nhạy cảm. Các giá trị như port, log level hoặc tên service thường có thể lưu trong cấu hình triển khai. Password, token và private key cần kiểm soát chặt hơn vì người có được chúng có thể giả mạo danh tính hoặc truy cập dữ liệu.

Một cách cấp secret không an toàn là ghi trực tiếp vào Dockerfile:

~~~dockerfile
ENV DB_PASSWORD=example-password
~~~

Giá trị này có thể trở thành một phần metadata của image và được kế thừa vào container. Tương tự, truyền secret qua build argument, command line, label hoặc file cấu hình được commit có thể làm lộ giá trị qua history, inspect, log hoặc hệ thống lưu trữ source.

Cấp secret lúc chạy cho phép dùng cùng một image ở nhiều môi trường. Mỗi môi trường gắn secret phù hợp vào container khi triển khai:

~~~text
Image bất biến
    |
    +-- môi trường test  --> secret test
    |
    +-- môi trường staging --> secret staging
    |
    +-- môi trường production --> secret production
~~~

Nhờ đó, image không cần chứa password của từng môi trường. Việc thay secret cũng có thể thực hiện qua quy trình triển khai mà không phải build lại image.

## 2. Mô hình tệp secret được mount

Runtime hoặc nền tảng điều phối cung cấp một tệp trong filesystem của container. Ứng dụng đọc tệp tại một đường dẫn cố định, ví dụ /run/secrets/db_password.

~~~mermaid
flowchart LR
    A["Secret manager hoặc tệp nguồn được bảo vệ"] --> B["Runtime / orchestrator"]
    B --> C["Mount read-only vào container A"]
    B -. "Không cấp" .-> D["Container B"]
    C --> E["Ứng dụng đọc /run/secrets/db_password"]
    E --> F["Kết nối database"]
~~~

Các quyết định bảo mật cần được xác định trước:

1. **Nguồn secret:** secret đến từ secret manager, secret object của orchestrator hay tệp được bảo vệ trên host?
2. **Phạm vi cấp:** container hoặc service nào thực sự cần secret?
3. **Đường dẫn đích:** ứng dụng đọc secret từ tệp nào?
4. **Quyền truy cập:** UID, GID và mode nào cho phép tiến trình cần thiết đọc?
5. **Quyền ghi:** container có cần sửa secret không? Thông thường câu trả lời là không.
6. **Vòng đời:** ai tạo, cập nhật, xoay vòng và thu hồi secret?
7. **Kiểm chứng:** làm sao xác nhận secret được mount đúng mà không in nội dung?

Mount một tệp riêng lẻ thường giới hạn phạm vi tốt hơn mount cả thư mục chứa nhiều credential. Nếu container chỉ cần password database, chỉ cấp tệp password đó; không mount toàn bộ thư mục secret của host.

## 3. Nguyên tắc đặc quyền tối thiểu cho secret file

Nguyên tắc đặc quyền tối thiểu yêu cầu mỗi thành phần chỉ nhận đúng quyền và dữ liệu cần để thực hiện nhiệm vụ.

Với secret file, nên áp dụng các nguyên tắc sau:

- Chỉ mount secret vào container/service cần sử dụng.
- Mount tại đường dẫn cụ thể, ổn định và dễ kiểm soát.
- Dùng chế độ read-only để tiến trình trong container không sửa nguồn secret.
- Chọn UID/GID và file mode đủ để ứng dụng đọc, không mở quyền rộng cho mọi user.
- Chạy ứng dụng bằng user không đặc quyền nếu image và ứng dụng hỗ trợ.
- Không mount cả thư mục chứa nhiều secret khi chỉ cần một tệp.
- Không đưa secret vào biến môi trường, command argument, label, image layer hoặc log.
- Giới hạn quyền truy cập tệp nguồn trên host và quyền quản trị Docker/Podman daemon.
- Thu hồi secret khi workload không còn cần hoặc khi credential bị lộ.

Ví dụ về mức quyền thường gặp trên Linux:

| Mode | Ý nghĩa | Nhận xét |
|---|---|---|
| 0400 | Owner được đọc | Lựa chọn chặt nếu owner là UID ứng dụng |
| 0440 | Owner và group được đọc | Hữu ích khi tiến trình thuộc group chuyên biệt |
| 0444 | Mọi user được đọc | Thường rộng hơn nhu cầu |
| 0600 | Owner được đọc và ghi | Tệp nguồn có thể cần ghi khi quản lý, nhưng mount trong container nên read-only |
| 0644 | Owner ghi, mọi user đọc | Không phù hợp cho secret cần giữ kín |

Mode không phải lớp bảo vệ duy nhất. Cần xét cả owner, group, parent directory permission, user namespace, rootless mode, SELinux/AppArmor và quyền quản trị host.

## 4. Chuẩn bị tệp nguồn an toàn trên Linux host

Với cách dùng bind mount trực tiếp, tệp nguồn phải tồn tại trên host trước khi tạo container. Nên đặt tệp ngoài source repository và thư mục build context, trong một vị trí có quyền truy cập hạn chế.

Ví dụ tạo thư mục riêng:

~~~bash
sudo install -d -o root -g app-secrets -m 0750 /srv/app-secrets
~~~

Giả sử ứng dụng chạy trong container với UID 10001 và GID 10001. Có thể đặt owner/group phù hợp theo cách ánh xạ user của host và runtime:

~~~bash
sudo install -o 10001 -g 10001 -m 0400 \
  /secure/input/db_password \
  /srv/app-secrets/db_password
~~~

Lệnh install tạo bản sao với owner, group và mode đã chỉ định. Đường dẫn /secure/input/db_password chỉ là ví dụ; nguồn thật phải đến từ secret manager hoặc quy trình cấp credential được tổ chức phê duyệt.

Nếu UID trong container được ánh xạ qua user namespace hoặc rootless runtime, UID nhìn thấy trên host có thể khác UID bên trong container. Cần kiểm tra mapping thực tế trước khi chọn owner. Không nên mặc định UID 10001 trong container luôn là UID 10001 trên host.

Kiểm tra metadata, không in nội dung secret:

~~~bash
sudo stat -c '%A %a %U:%G %n' /srv/app-secrets/db_password
~~~

Kết quả mong đợi có mode chặt như 400, owner/group đúng theo cấu hình. Đồng thời, các thư mục cha cần quyền execute/search để runtime có thể truy cập đường dẫn. Không cấp quyền đọc rộng cho thư mục cha chỉ để khắc phục lỗi mount.

Không dùng cat, echo hoặc lệnh in giá trị secret vào terminal, CI log hay output chia sẻ. Nếu cần kiểm tra tệp, chỉ xem metadata, kích thước hoặc checksum trong quy trình đã được phê duyệt; checksum cũng cần được xem là thông tin có thể nhạy cảm nếu secret có entropy thấp.

## 5. Mount secret bằng Docker bind mount khi chạy container

Docker có thể bind mount một tệp từ host vào container. Dùng --mount với tùy chọn readonly để container chỉ đọc:

~~~bash
docker run -d \
  --name orders-api \
  --user 10001:10001 \
  --mount type=bind,source=/srv/app-secrets/db_password,target=/run/secrets/db_password,readonly \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  orders-api:2.4.1
~~~

Giải thích:

- --user 10001:10001: chạy tiến trình container bằng UID/GID đã chọn.
- type=bind: dùng tệp nguồn trên host.
- source: đường dẫn tệp nguồn trên host.
- target: đường dẫn tệp mà ứng dụng đọc trong container.
- readonly: mount không cho container ghi vào nguồn.
- --read-only: đặt root filesystem của container ở chế độ chỉ đọc.
- --tmpfs /tmp: cấp vùng tạm có thể ghi nếu ứng dụng cần.

Đây là ví dụ cho Docker Engine trên Linux. Với Docker Desktop, remote daemon hoặc môi trường Windows/macOS, đường dẫn source được hiểu theo môi trường daemon và cơ chế chia sẻ filesystem của nền tảng. Hãy xác minh daemon có thể truy cập đúng tệp nguồn.

Docker --mount yêu cầu source tồn tại; nếu source sai hoặc không truy cập được, thao tác tạo container có thể thất bại. Dùng đường dẫn tuyệt đối giúp tránh phụ thuộc working directory.

### Vì sao mount từng tệp?

Nếu mount cả /srv/app-secrets vào /run/secrets, container có thể nhìn thấy mọi tệp trong thư mục. Mount riêng db_password giúp giảm phạm vi dữ liệu được cấp. Nếu ứng dụng cần thêm API token, cấp một mount riêng với quyền tương ứng.

### Read-only mount bảo vệ điều gì?

Read-only mount ngăn tiến trình trong container ghi hoặc thay đổi nội dung qua mount đó. Nó không ngăn tiến trình được phép đọc secret sao chép giá trị vào bộ nhớ, gửi qua mạng hoặc ghi vào log. Quyền đọc và hành vi của ứng dụng vẫn là phần quan trọng của mô hình bảo vệ.

## 6. Đảm bảo UID, GID và mode khớp với tiến trình

Một mount có thể thành công nhưng ứng dụng vẫn nhận Permission denied. Nguyên nhân thường là user chạy trong container không có quyền đọc tệp.

Ví dụ:

- Tệp có owner UID 10001, mode 0400.
- Ứng dụng chạy UID 10002.
- Không có group permission phù hợp.

Trong trường hợp này, ứng dụng không thể đọc tệp. Không nên giải quyết bằng cách đổi thành 0444 ngay lập tức. Hãy xác minh user thực tế và chọn một trong các cách:

1. Gán owner cho UID của tiến trình.
2. Gán group chuyên biệt và cấp mode 0440.
3. Dùng cơ chế secret mount cho phép chỉ định UID/GID/mode.
4. Điều chỉnh user mapping phù hợp với rootless/user namespace.

Kiểm tra user của container:

~~~bash
docker inspect --format '{{.Config.User}}' orders-api
docker exec orders-api id
~~~

Kiểm tra quyền mount từ trong container mà không in secret:

~~~bash
docker exec orders-api stat -c '%A %a %u:%g %n' /run/secrets/db_password
docker exec orders-api test -r /run/secrets/db_password
~~~

Lệnh test -r trả exit code 0 nếu user hiện tại có thể đọc tệp. Không dùng cat để xác minh vì sẽ làm lộ giá trị vào terminal hoặc log.

Nếu dùng SELinux, bind mount có thể bị từ chối dù Unix mode trông đúng. Cần xem audit log và nhãn SELinux; chỉ dùng tùy chọn relabel phù hợp với chính sách của host. Không tắt SELinux như một cách sửa mặc định.

## 7. Ứng dụng đọc secret từ tệp như thế nào?

Runtime mount chỉ đưa tệp vào filesystem. Ứng dụng phải biết đường dẫn và chủ động đọc nội dung.

Một số image và ứng dụng hỗ trợ quy ước biến môi trường hậu tố _FILE, ví dụ DB_PASSWORD_FILE=/run/secrets/db_password. Đây là quy ước do ứng dụng hoặc entrypoint triển khai, không phải hành vi tự động của Docker. Cần kiểm tra tài liệu image hoặc mã khởi động.

Ví dụ shell entrypoint đọc file và truyền đường dẫn cho tiến trình:

~~~sh
#!/bin/sh
set -eu

secret_file=/run/secrets/db_password

if [ ! -r "$secret_file" ]; then
  echo "Required database secret file is unavailable or unreadable" >&2
  exit 1
fi

exec /app/orders-api --password-file "$secret_file"
~~~

Ví dụ này yêu cầu ứng dụng hỗ trợ tùy chọn password-file. Ứng dụng nhận đường dẫn và tự mở tệp, thay vì entrypoint đọc secret rồi đưa giá trị vào command argument hoặc environment.

Mẫu cấu hình thường gặp:

~~~text
DB_PASSWORD_FILE=/run/secrets/db_password
~~~

Ứng dụng mở tệp, đọc nội dung vào bộ nhớ cần thiết, đóng file và không ghi giá trị ra log. Nếu thư viện database chỉ nhận password dạng chuỗi, ứng dụng có thể phải giữ chuỗi trong bộ nhớ; cần giảm thời gian tồn tại và tránh sao chép không cần thiết.

Ví dụ Java khái niệm:

~~~java
Path secretPath = Path.of("/run/secrets/db_password");
String databasePassword = Files.readString(secretPath).stripTrailing();

DataSource dataSource = createDataSource(databasePassword);
~~~

Mã ví dụ cần được tích hợp với cơ chế cấu hình và xử lý lỗi của ứng dụng. Không log databasePassword, không đưa vào exception message và không lưu lại trong file tạm.

### Xử lý newline cuối file

Secret file thường được tạo bằng công cụ có thể thêm newline cuối tệp. Ứng dụng cần biết định dạng credential có cho phép newline hay không. Không tự động trim mọi whitespace nếu password có thể chứa khoảng trắng hợp lệ. Hãy thống nhất định dạng lúc tạo secret và xử lý đúng một newline kết thúc nếu quy trình yêu cầu.

## 8. Cấp secret bằng Docker Compose secrets

Docker Compose hỗ trợ khai báo secret ở cấp project và chỉ cấp cho service cần dùng.

Ví dụ:

~~~yaml
services:
  orders-api:
    image: orders-api:2.4.1
    user: "10001:10001"
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: /srv/app-secrets/db_password
~~~

Compose mặc định mount secret được cấp vào service tại /run/secrets/<secret_name>, trừ khi khai báo target khác. Service orders-api nhận secret db_password; service khác không khai báo secret này sẽ không được Compose cấp cùng mount đó.

Có thể dùng long syntax:

~~~yaml
services:
  orders-api:
    image: orders-api:2.4.1
    secrets:
      - source: db_password
        target: db_password
        mode: 0400

secrets:
  db_password:
    file: /srv/app-secrets/db_password
~~~

Cần lưu ý khác biệt triển khai: với secret nguồn là file trong Compose chạy local, Compose thường hiện thực bằng bind mount. Các thuộc tính uid, gid và mode của long syntax không được áp dụng như một secret object độc lập trong mọi trường hợp; tài liệu Compose nêu hạn chế này đối với file-backed secret. Vì vậy, phải đặt owner/mode đúng trên tệp nguồn của host và kiểm tra quyền thực tế bên trong container. Không dựa riêng vào mode: 0400 trong YAML để kết luận quyền đã được áp dụng.

Chạy Compose:

~~~bash
docker compose up -d
docker compose ps
docker compose exec orders-api test -r /run/secrets/db_password
~~~

Không dùng debug output có thể mở rộng biến chứa secret nếu file cấu hình của bạn vô tình đặt secret trực tiếp vào environment. Với file-backed secret, Compose cần đọc source file và bind mount nó; quyền của user chạy Docker daemon và quyền filesystem trên host vẫn có ý nghĩa.

### Tách cấu hình khỏi giá trị secret

Compose file chỉ nên mô tả tên secret và đường dẫn nguồn được bảo vệ. Không ghi giá trị thật vào YAML:

~~~yaml
secrets:
  db_password:
    file: /srv/app-secrets/production-password
~~~

Đường dẫn ví dụ trên cần được bảo vệ khỏi commit và chỉ tồn tại trong môi trường triển khai. .gitignore giúp tránh commit nhầm nhưng không thay thế quyền filesystem, secret manager hoặc quy trình cấp phát.

## 9. Docker Swarm secrets

Docker Swarm có secret object được quản lý bởi Swarm và chỉ cấp cho service được khai báo. Đây là cơ chế runtime secrets riêng của Swarm, khác với bind mount file thủ công trong Docker standalone.

Tạo secret:

~~~bash
docker secret create db_password /srv/app-secrets/db_password
~~~

Liệt kê secret:

~~~bash
docker secret ls
~~~

Thông tin inspect không hiển thị nội dung secret:

~~~bash
docker secret inspect db_password
~~~

Cấp secret cho service với target, UID, GID và mode:

~~~bash
docker service create \
  --name orders-api \
  --secret source=db_password,target=db_password,uid=10001,gid=10001,mode=0400 \
  orders-api:2.4.1
~~~

Trong container của task, secret xuất hiện dưới dạng file tại /run/secrets/db_password theo target đã chọn. Secret chỉ được cấp cho service được khai báo. Swarm quản lý phân phối secret tới node chạy task; secret được bảo vệ trong quá trình truyền và lưu trữ trong trạng thái quản lý của Swarm theo cơ chế mã hóa của nền tảng. Trong container, secret được cung cấp qua filesystem trong bộ nhớ thay vì được đóng vào image layer.

Các thao tác quản lý:

~~~bash
docker service inspect orders-api
docker service update --secret-add db_password orders-api
docker service update --secret-rm db_password orders-api
docker secret rm db_password
~~~

Không thể xóa secret đang được service sử dụng cho đến khi service không còn tham chiếu nó. Khi xoay vòng, thường tạo secret mới với tên/version mới, cập nhật service, xác minh rollout rồi mới gỡ secret cũ.

Swarm secrets phù hợp khi workload được triển khai như Swarm service. Không thể dùng docker secret create rồi mặc định mount secret đó vào một container standalone bằng docker run; cần đúng mô hình service hoặc cơ chế bind mount/secret manager khác.

## 10. Cấp secret bằng Podman secrets

Podman có cơ chế quản lý secret cho container. Tạo secret object từ một file nguồn:

~~~bash
podman secret create db_password /srv/app-secrets/db_password
~~~

Liệt kê metadata:

~~~bash
podman secret ls
podman secret inspect db_password
~~~

Chạy container và mount secret:

~~~bash
podman run -d \
  --name orders-api \
  --user 10001:10001 \
  --secret db_password,type=mount,target=/run/secrets/db_password,uid=10001,gid=10001,mode=0400 \
  orders-api:2.4.1
~~~

Cú pháp và tùy chọn chi tiết có thể thay đổi theo phiên bản Podman. Kiểm tra podman run --help và tài liệu đúng phiên bản trước khi đưa vào pipeline. Một số cấu hình có thể dùng target mặc định /run/secrets/<name> nếu không chỉ định.

Podman hỗ trợ cả rootful và rootless. Với rootless, cần xét user namespace và cách runtime ánh xạ UID/GID. Không giả định quyền trên host và quyền nhìn thấy trong container giống nhau. Ngoài ra, mức bảo vệ dữ liệu secret trong storage của Podman phụ thuộc phiên bản và backend; không suy ra rằng mọi cấu hình Podman có cùng mô hình mã hóa như Docker Swarm hoặc một secret manager chuyên dụng.

Sau khi tạo secret object mới, kiểm tra mount bằng metadata và phép thử đọc:

~~~bash
podman exec orders-api id
podman exec orders-api stat -c '%A %a %u:%g %n' /run/secrets/db_password
podman exec orders-api test -r /run/secrets/db_password
~~~

## 11. Runtime secret mount khác BuildKit build secret

Build secret và runtime secret phục vụ hai giai đoạn khác nhau.

| Cơ chế | Thời điểm | Mục đích | Vòng đời |
|---|---|---|---|
| BuildKit RUN mount type=secret | Khi build image | Cho build step truy cập credential, ví dụ tải dependency private | Chỉ tồn tại trong build step theo cơ chế mount |
| Runtime secret file mount | Khi container chạy | Cho ứng dụng truy cập password/token/certificate | Tồn tại theo cấu hình container/service |
| Environment variable | Khi container chạy | Cấu hình ứng dụng; có thể dùng cho giá trị không nhạy cảm | Được đưa vào môi trường tiến trình |
| Secret manager integration | Lúc deploy hoặc runtime | Cấp phát, xoay vòng và kiểm soát secret tập trung | Theo policy của secret manager và runtime |

Ví dụ BuildKit:

~~~dockerfile
# syntax=docker/dockerfile:1.7
RUN --mount=type=secret,id=package_token \
    ./download-private-dependencies.sh
~~~

Build command:

~~~bash
docker buildx build \
  --secret id=package_token,src=/secure/package-token \
  -t orders-api:2.4.1 \
  .
~~~

Secret này phục vụ bước build. Nó không tự xuất hiện trong container chạy từ image. Nếu ứng dụng runtime cần password database, cần cấp một runtime secret riêng qua Compose, Swarm, Podman hoặc bind mount.

## 12. Vì sao không nên truyền secret qua environment hoặc command line?

Environment variable tiện dụng nhưng có thể bị lộ qua docker inspect, công cụ giám sát tiến trình, crash dump, debug endpoint hoặc log nếu ứng dụng in toàn bộ environment. Mức độ quan sát phụ thuộc quyền của người dùng và nền tảng, nhưng đây không phải kênh mặc định tốt nhất cho secret có giá trị cao.

Command line cũng có rủi ro:

~~~bash
docker run orders-api:2.4.1 --db-password "actual-secret"
~~~

Giá trị có thể xuất hiện trong shell history, process listing, audit log hoặc telemetry. Không truyền secret trực tiếp qua command argument.

Cách tốt hơn là truyền đường dẫn tệp:

~~~bash
docker run \
  --mount type=bind,source=/srv/app-secrets/db_password,target=/run/secrets/db_password,readonly \
  orders-api:2.4.1
~~~

Ứng dụng nhận biết đường dẫn cố định và đọc khi cần. Không nên tự động chuyển nội dung file thành biến môi trường nếu ứng dụng có thể đọc trực tiếp file.

Tệp mount không làm secret tuyệt đối không thể bị lộ. Tiến trình có quyền đọc vẫn có thể sao chép hoặc gửi nội dung đi. Cần kiểm soát hành vi ứng dụng, quyền truy cập container, logging, network egress và quyền quản trị host.

## 13. Giới hạn bảo mật và ranh giới tin cậy

Mount read-only và mode chặt giúp giảm khả năng sửa đổi hoặc đọc nhầm, nhưng không bảo vệ secret khỏi mọi thành phần.

Các giới hạn cần hiểu:

- Người có quyền root trên host hoặc quyền quản trị Docker daemon thường có khả năng truy cập dữ liệu mount hoặc điều khiển container.
- Tiến trình root trong container có thể đọc secret nếu mount cho phép và không có lớp kiểm soát bổ sung ngăn truy cập.
- Các tiến trình khác trong cùng container có thể đọc secret nếu chúng chạy với cùng user hoặc được cấp quyền phù hợp.
- Secret có thể bị ứng dụng ghi ra log, file tạm, crash dump hoặc gửi đến endpoint không mong muốn.
- Bind mount file từ host phụ thuộc quyền filesystem, SELinux label, user namespace và daemon context.
- Read-only chỉ chặn ghi qua mount; nó không chặn đọc hoặc sao chép dữ liệu.
- Container privileged hoặc có capability quá rộng có thể làm suy yếu ranh giới cô lập.

Do đó, bảo vệ secret cần kết hợp nhiều lớp:

1. Giới hạn danh tính được phép tạo, đọc và cập nhật secret.
2. Cấp secret riêng theo service và môi trường.
3. Mount read-only, đúng target và đúng owner/mode.
4. Chạy container bằng user không đặc quyền, hạn chế capability.
5. Dùng read-only root filesystem nếu ứng dụng hỗ trợ.
6. Giới hạn log, debug và crash dump.
7. Giới hạn network egress và quyền truy cập các dịch vụ nhạy cảm.
8. Bảo vệ host, daemon, secret manager và pipeline.

## 14. Xoay vòng secret (rotation)

Secret thường có thời hạn hoặc cần thay khi nhân sự rời nhóm, token bị nghi ngờ lộ hoặc policy yêu cầu đổi định kỳ. Rotation cần phối hợp giữa hệ thống cấp credential, runtime mount và ứng dụng.

Một quy trình tổng quát:

~~~mermaid
flowchart TD
    A["Tạo credential mới ở hệ thống đích"] --> B["Lưu secret version mới"]
    B --> C["Cấp secret mới cho workload"]
    C --> D["Rollout / restart hoặc reload ứng dụng"]
    D --> E["Kiểm tra xác thực bằng credential mới"]
    E --> F{"Hoạt động ổn định?"}
    F -->|Không| G["Giữ credential cũ và điều tra"]
    F -->|Có| H["Thu hồi credential cũ"]
    H --> I["Gỡ secret version cũ"]
~~~

### Với bind mount file trên host

Có thể cập nhật source file theo quy trình được bảo vệ, sau đó recreate container hoặc dùng cơ chế reload mà ứng dụng hỗ trợ. Không nên giả định việc ghi đè file luôn làm mọi process đang chạy đọc được phiên bản mới. Trên Linux, thay file bằng atomic rename có thể khiến file bind mount hiện tại vẫn tham chiếu inode cũ; vì vậy, recreate container sau khi thay source thường là cách rõ ràng hơn nếu không có cơ chế reload đã được kiểm chứng.

### Với Docker Swarm

Swarm secret object thường được quản lý như artifact bất biến. Tạo secret mới với tên/version mới, cập nhật service để mount secret mới, chờ rollout ổn định, xác minh ứng dụng rồi gỡ tham chiếu secret cũ và xóa object cũ khi không còn sử dụng.

### Với Podman

Tạo secret object mới và recreate container hoặc service theo cấu hình mới. Xác minh container mới đang đọc đúng secret, sau đó xóa object cũ khi không còn workload tham chiếu. Chi tiết vòng đời phụ thuộc phiên bản và cách triển khai.

### Tránh gián đoạn dịch vụ

Nếu hệ thống đích hỗ trợ hai credential đồng thời, có thể cấp credential mới, triển khai ứng dụng dùng credential mới, xác nhận thành công rồi thu hồi credential cũ. Nếu chỉ cho phép một credential tại một thời điểm, cần phối hợp cửa sổ bảo trì hoặc cơ chế chuyển đổi có kiểm soát.

## 15. Kiểm toán và vận hành secret

Một quy trình quản lý secret cần trả lời được:

- Ai tạo secret?
- Ai được đọc hoặc cấp secret cho workload?
- Secret đang được mount vào service/container nào?
- Secret thuộc môi trường nào?
- Secret được tạo hoặc xoay vòng khi nào?
- Credential ở hệ thống đích đã được thu hồi chưa?
- Workload cũ còn giữ mount hoặc bản sao trong memory/file tạm không?

Nên lưu metadata không nhạy cảm như secret ID, owner, purpose, environment, version, ngày cấp và ngày hết hạn. Không lưu giá trị secret vào ticket, log hoặc tài liệu vận hành.

Log audit nên ghi nhận hành động tạo, cập nhật, cấp quyền, sử dụng hoặc thu hồi theo khả năng của nền tảng. Không ghi nội dung secret. Với hệ thống có yêu cầu tuân thủ, kết nối runtime với secret manager chuyên dụng để quản lý identity, rotation, audit và policy tập trung.

## 16. Xử lý lỗi thường gặp

### Container không tìm thấy secret file

Kiểm tra đường dẫn target, source path và service có được khai báo secret hay không:

~~~bash
docker inspect orders-api
docker exec orders-api ls -l /run/secrets
~~~

Với Compose, kiểm tra service có khai báo secrets và top-level secret có source hợp lệ. Với Swarm, kiểm tra service spec và secret attachment. Với Podman, kiểm tra tùy chọn --secret.

### Permission denied khi ứng dụng đọc file

Kiểm tra UID/GID của tiến trình và owner/mode của tệp:

~~~bash
docker exec orders-api id
docker exec orders-api stat -c '%A %a %u:%g %n' /run/secrets/db_password
docker exec orders-api test -r /run/secrets/db_password
~~~

Kiểm tra cả thư mục cha trên host, user namespace, SELinux label và rootless mapping. Tránh đổi mode thành 0444 nếu chưa xác định nguyên nhân.

### Ứng dụng đọc được file nhưng xác thực thất bại

Kiểm tra định dạng secret, newline cuối file, encoding, secret version và credential có còn hiệu lực ở hệ thống đích không. Không in password ra log để so sánh. Dùng metadata version hoặc phép thử xác thực an toàn.

### Secret mới không được ứng dụng nhận

Container có thể vẫn giữ mount hoặc process đã đọc secret cũ vào memory. Xác định cơ chế reload của ứng dụng. Nếu không hỗ trợ reload, recreate/rollout container sau khi cập nhật mount.

### Bind mount hoạt động trên host này nhưng không trên host khác

Kiểm tra daemon context, đường dẫn source trên host chạy daemon, file sharing của Docker Desktop, SELinux, user namespace và quyền filesystem. Đường dẫn nhìn thấy từ terminal client không nhất thiết là đường dẫn daemon có thể truy cập.

### Secret vô tình xuất hiện trong log

Ngừng ghi log giá trị, giới hạn quyền truy cập log, xác định phạm vi đã bị lộ và xoay vòng credential. Xóa log theo quy trình retention và incident response; việc xóa log không thay thế thu hồi secret.

### Không thể xóa secret object

Với Swarm hoặc runtime quản lý secret, object có thể vẫn đang được service/container tham chiếu. Cập nhật workload để bỏ secret trước, xác nhận rollout rồi mới xóa object.

## 17. Ví dụ triển khai theo nguyên tắc đặc quyền tối thiểu

Giả sử service orders-api cần đọc một password database. Một thiết kế triển khai có thể gồm:

- Image orders-api:2.4.1 không chứa credential.
- Tiến trình chạy với UID/GID 10001:10001.
- Tệp nguồn nằm ngoài repository tại /srv/app-secrets/db_password.
- Tệp nguồn chỉ cho UID/GID cần thiết đọc.
- Runtime mount riêng tệp đó vào /run/secrets/db_password.
- Mount ở chế độ read-only.
- Root filesystem của container read-only nếu ứng dụng hỗ trợ.
- Ứng dụng đọc file và không log nội dung.
- Chỉ service orders-api nhận secret.
- Rotation được thực hiện qua version mới và rollout có kiểm chứng.

Ví dụ Docker standalone trên Linux:

~~~bash
docker run -d \
  --name orders-api \
  --user 10001:10001 \
  --read-only \
  --mount type=bind,source=/srv/app-secrets/db_password,target=/run/secrets/db_password,readonly \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  -e DB_PASSWORD_FILE=/run/secrets/db_password \
  orders-api:2.4.1
~~~

Trong ví dụ này, DB_PASSWORD_FILE chỉ chứa đường dẫn, không chứa giá trị password. Ứng dụng phải hỗ trợ đọc biến đường dẫn này. Nếu không, cấu hình entrypoint hoặc ứng dụng để đọc đường dẫn trực tiếp.

Sau khi chạy, kiểm tra metadata và quyền đọc:

~~~bash
docker exec orders-api id
docker exec orders-api stat -c '%A %a %u:%g %n' /run/secrets/db_password
docker exec orders-api test -r /run/secrets/db_password
docker logs --tail 50 orders-api
~~~

Không chạy lệnh in nội dung file. Kiểm tra log để chắc chắn ứng dụng không ghi credential hoặc cấu hình nhạy cảm.

## 18. Checklist trước khi triển khai

- [ ] Image không chứa secret trong Dockerfile, layer, label hoặc metadata.
- [ ] Secret được cấp tại runtime từ nguồn được bảo vệ.
- [ ] Chỉ container/service cần thiết nhận secret.
- [ ] Mỗi secret được mount tại target cụ thể.
- [ ] Mount read-only nếu ứng dụng không cần ghi.
- [ ] UID/GID và mode cho phép đúng tiến trình đọc.
- [ ] Parent directory trên host không mở quyền rộng.
- [ ] User namespace, rootless mapping và SELinux được xem xét.
- [ ] Secret không truyền qua command line hoặc log.
- [ ] Ứng dụng đọc file trực tiếp nếu có thể.
- [ ] Có quy trình rotation, rollout và thu hồi credential cũ.
- [ ] Có metadata/audit nhưng không lưu giá trị secret.
- [ ] Host, daemon, CI identity và secret manager được bảo vệ.
- [ ] Đã kiểm tra quyền đọc mà không in nội dung secret.

## Những nhầm lẫn thường gặp

### Mount read-only nghĩa là secret không thể bị lộ

Read-only chỉ ngăn ghi qua mount. Tiến trình có quyền đọc vẫn có thể sao chép, log hoặc gửi dữ liệu ra ngoài.

### Secret file tự động được ứng dụng sử dụng

Runtime chỉ mount tệp. Ứng dụng hoặc entrypoint phải đọc đúng đường dẫn và xử lý nội dung.

### Chỉ cần chmod 0400 là mọi container đều đọc được

Mode 0400 chỉ owner đọc được. UID/GID, user namespace, rootless mapping và quyền thư mục cha quyết định tiến trình có thể truy cập hay không.

### Docker Compose secrets luôn có quyền file giống Swarm secrets

File-backed Compose secret chạy local thường được hiện thực bằng bind mount; một số thuộc tính UID/GID/mode không được áp dụng như secret object của Swarm. Cần kiểm tra quyền trên source file và trong container.

### Docker Swarm secret dùng được trực tiếp với docker run

Swarm secrets được cấp cho Swarm service. Container standalone cần cơ chế phù hợp khác như bind mount, Compose hoặc secret manager integration.

### BuildKit secret là runtime secret

BuildKit secret chỉ phục vụ build step. Ứng dụng chạy từ image cần runtime secret riêng.

### Đổi nội dung file nguồn luôn cập nhật ngay trong ứng dụng

Ứng dụng có thể đã đọc secret vào memory, và thay file bằng atomic rename có thể không thay nội dung inode đang được bind mount. Cần có quy trình reload hoặc recreate container.

### Secret trong private registry hoặc private image đã an toàn

Quyền truy cập registry không thay thế quản lý secret. Không đưa credential runtime vào image; giới hạn quyền mount và bảo vệ host/runtime.

## Tự kiểm tra

1. Vì sao nên cấp secret lúc chạy thay vì đóng gói vào Docker image?
2. Bind mount read-only bảo vệ điều gì và không bảo vệ điều gì?
3. Vì sao mount một tệp secret riêng lẻ thường tốt hơn mount cả thư mục?
4. UID, GID, mode và quyền thư mục cha ảnh hưởng việc đọc secret như thế nào?
5. Docker Compose secrets file-backed khác Swarm secrets ở điểm nào?
6. Vì sao mode 0400 trong Compose không phải lúc nào cũng thay đổi quyền của file nguồn?
7. Docker Swarm cấp secret cho service như thế nào và vì sao không dùng trực tiếp với docker run?
8. Podman rootless cần lưu ý điều gì về UID/GID mapping?
9. Runtime secret mount khác BuildKit build secret như thế nào?
10. Vì sao ứng dụng đọc file trực tiếp thường tốt hơn chuyển secret sang environment?
11. Mô tả quy trình rotation để workload chuyển sang credential mới mà vẫn kiểm soát rollback.
12. Hãy thiết kế cách cấp database password cho một service chỉ với quyền đọc tối thiểu và nêu cách kiểm chứng mà không in secret.

Khi cấp đúng secret cho đúng workload, mount tại đường dẫn cụ thể với quyền đọc tối thiểu và có quy trình rotation rõ ràng, người học có thể tách credential khỏi image và giảm nguy cơ lộ thông tin nhạy cảm trong vòng đời container.

