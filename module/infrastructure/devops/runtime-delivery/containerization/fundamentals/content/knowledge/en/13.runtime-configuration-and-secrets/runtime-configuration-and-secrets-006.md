# Rủi ro lộ thông tin nhạy cảm qua inspect, log và lịch sử lệnh

## 1. Mục tiêu và phạm vi

Container thường nhận cấu hình khi khởi chạy: URL dịch vụ, tên database, feature flag, token truy cập, mật khẩu, khóa API và chứng thư. Một số giá trị chỉ là cấu hình thông thường; một số khác là thông tin nhạy cảm có thể cho phép người khác truy cập hệ thống hoặc dữ liệu. Nếu đưa secret vào sai vị trí, chúng có thể xuất hiện trong metadata container, log ứng dụng, đầu ra lệnh, lịch sử shell, image layer hoặc hệ thống CI/CD.

Rủi ro không chỉ nằm ở việc ứng dụng in mật khẩu ra màn hình. Một giá trị được truyền qua tham số dòng lệnh có thể xuất hiện trong process list; một biến môi trường có thể được hiển thị qua inspect; một lệnh build có thể được lưu trong image history; một file secret bị xóa ở layer sau vẫn có thể tồn tại trong layer trước. Những bản sao này có thể tiếp tục tồn tại trong log tập trung, cache, artifact, bản sao lưu và lịch sử pipeline.

Bài học thuộc chương **Cấu hình runtime và quản lý thông tin nhạy cảm** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Quản lý secret đúng cách là một phần của bảo vệ cấu hình và chuỗi cung ứng container.

Sau bài học, người học có thể:

- Nhận diện các vị trí secret có thể xuất hiện qua inspect, log, process arguments, shell history và image history.
- Phân biệt rủi ro của ARG, ENV, CLI arguments, file cấu hình và secret mount.
- Thiết kế cách truyền secret phù hợp với Docker, Compose, BuildKit và Kubernetes.
- Hạn chế quyền đọc metadata, log, registry và hệ thống CI/CD.
- Phát hiện dấu hiệu secret bị lộ và thực hiện thu hồi, xoay vòng, điều tra.
- Thiết lập quy tắc logging, redaction và lưu trữ artifact an toàn.

## 2. Secret và cấu hình nhạy cảm

### 2.1. Những dữ liệu cần bảo vệ

Secret là dữ liệu mà người có được nó có thể xác thực, giải mã, ký hoặc thực hiện hành động được bảo vệ. Ví dụ:

- Mật khẩu database, tài khoản dịch vụ và thông tin đăng nhập registry.
- API key, access token, refresh token và session cookie.
- Private key TLS, SSH key, signing key và khóa mã hóa.
- Credential của cloud, message broker, object storage hoặc hệ thống thanh toán.
- Chuỗi kết nối có nhúng username/password.
- File cấu hình chứa credential hoặc đường dẫn đến kho secret.

Một số dữ liệu không phải secret theo nghĩa xác thực nhưng vẫn cần kiểm soát, ví dụ địa chỉ nội bộ, tên tenant, thông tin cá nhân, dữ liệu khách hàng, cấu hình topology và thông tin lỗi có thể tiết lộ kiến trúc hệ thống.

### 2.2. Phân loại trước khi truyền vào container

| Loại dữ liệu | Ví dụ | Cách xử lý điển hình |
|---|---|---|
| Cấu hình không nhạy cảm | PORT, LOG_LEVEL, tên feature | Environment variable hoặc config file |
| Tham số định tuyến | SERVICE_HOST, REGION | Config hoặc service discovery |
| Secret ngắn hạn | Access token, credential tạm | Secret manager hoặc secret mount có thời hạn |
| Secret dài hạn | Private key, credential tích hợp | Secret manager, rotation và quyền tối thiểu |
| Dữ liệu nhạy cảm | PII, payload nghiệp vụ | Hạn chế log, mã hóa và chính sách retention |

Không nên coi mọi biến môi trường đều là secret. Nhưng nếu biến có chứa credential, cần áp dụng chính sách bảo vệ như với secret. Ngược lại, không nên đưa toàn bộ cấu hình không nhạy cảm vào secret store nếu điều đó làm tăng độ phức tạp không cần thiết.

### 2.3. Nguyên tắc bảo vệ

Một số nguyên tắc xuyên suốt:

1. **Không đưa secret vào image:** image là artifact có thể được pull, cache, inspect, scan và phân phối đến nhiều nơi.
2. **Hạn chế secret trong command line:** tham số có thể xuất hiện trong process list, inspect hoặc lịch sử shell.
3. **Không ghi secret vào log:** cả log ứng dụng, log khởi động, debug output và CI log đều cần kiểm soát.
4. **Giảm quyền truy cập:** người có quyền đọc Docker daemon, Pod spec, log hoặc host có thể tiếp cận nhiều thông tin hơn người dùng ứng dụng.
5. **Dùng secret store hoặc secret mount:** cấp secret đúng workload, đúng thời điểm và theo quyền tối thiểu.
6. **Có thể xoay vòng:** credential phải có chủ sở hữu, thời hạn và quy trình thu hồi.
7. **Giả định dữ liệu có thể bị sao chép:** một khi secret xuất hiện trong log hoặc artifact, xóa bản gốc không bảo đảm mọi bản sao biến mất.

## 3. Secret có thể lộ qua docker inspect

### 3.1. Environment variable trong container config

Khi chạy container bằng tùy chọn -e hoặc --env, giá trị được đưa vào cấu hình môi trường của container:

~~~bash
docker run -d \
  --name orders-api \
  -e DB_HOST=db.internal \
  -e DB_PASSWORD='example-placeholder' \
  registry.example.com/team/orders-api:1.0
~~~

Có thể xem cấu hình container bằng:

~~~bash
docker inspect orders-api
~~~

Trong kết quả inspect, trường Config.Env có thể chứa các biến môi trường và giá trị của chúng. Người có quyền truy cập Docker daemon hoặc quyền inspect container có thể đọc được giá trị được truyền theo cách này.

Không nên đưa output inspect chưa lọc vào ticket, chat, log CI hoặc tài liệu hỗ trợ. Những nơi đó có thể có đối tượng đọc rộng hơn quyền truy cập runtime.

### 3.2. Inspect không chỉ hiển thị biến môi trường

Metadata container có thể bao gồm:

- Image reference, image ID, command và arguments.
- Environment variables trong cấu hình.
- Labels và annotations do hệ thống triển khai gắn vào.
- Mounts, đường dẫn host và cấu hình network.
- User, working directory, capability và security options.
- Thông tin trạng thái, thời điểm chạy và cấu hình runtime.

Các trường này có thể tiết lộ hostname nội bộ, tên tài khoản, đường dẫn dữ liệu, cấu trúc hệ thống hoặc tên secret. Ngay cả khi giá trị secret không xuất hiện, metadata vẫn có thể giúp kẻ tấn công lập bản đồ hệ thống.

### 3.3. Hạn chế cách xem inspect

Nếu chỉ cần một trường không nhạy cảm, hãy truy vấn đúng trường thay vì in toàn bộ JSON:

~~~bash
docker inspect --format '{{.State.Status}}' orders-api
docker inspect --format '{{.Config.Image}}' orders-api
~~~

Nếu cần mount hoặc network, chỉ xuất phần cần thiết và kiểm tra trước khi chia sẻ. Tuyệt đối không dùng lệnh format để in Config.Env vào log công khai hoặc pipeline output.

Có thể tạo bản báo cáo đã lọc trường nhạy cảm trong công cụ quản trị, nhưng cần bảo đảm redaction áp dụng cả nested field, label, error và giá trị được mã hóa trong chuỗi kết nối. Redaction không thay thế việc giới hạn quyền inspect.

### 3.4. Quyền Docker daemon là ranh giới quan trọng

Quyền truy cập Docker daemon có thể cho phép người dùng inspect container, tạo container mới, mount filesystem host hoặc chạy tiến trình với quyền cao tùy cấu hình. Vì vậy:

- Không cấp quyền truy cập Docker socket cho mọi ứng dụng hoặc user.
- Không mount /var/run/docker.sock vào container nếu không có nhu cầu và kiểm soát rõ.
- Hạn chế thành viên nhóm docker và tài khoản CI có quyền điều khiển daemon.
- Bảo vệ API endpoint của Docker daemon bằng xác thực và network policy.
- Dùng rootless mode hoặc môi trường build/runtime cô lập khi phù hợp.

Việc che output inspect không có ý nghĩa nếu bất kỳ người dùng nào cũng có quyền điều khiển Docker daemon.

## 4. Secret có thể lộ qua log

### 4.1. Log ứng dụng

Ứng dụng có thể vô tình ghi secret khi:

- In toàn bộ environment trong lúc khởi động.
- Log chuỗi kết nối database hoặc cấu hình đã resolve.
- Ghi header Authorization, cookie hoặc query string chứa token.
- Ghi request/response body có dữ liệu nhạy cảm.
- Log exception chứa URL có username/password.
- Bật debug mode làm lộ biến, object hoặc payload.

Ví dụ không an toàn:

~~~python
import os
print("Application environment:", dict(os.environ))
print("Database URL:", os.environ["DATABASE_URL"])
~~~

Ví dụ an toàn hơn là chỉ ghi trạng thái đã kiểm tra, không ghi giá trị:

~~~python
import os

configured = bool(os.environ.get("DATABASE_URL"))
print("Database configuration present:", configured)
~~~

Ngay cả log dạng trạng thái cũng cần tránh tiết lộ tên hệ thống hoặc thông tin nhạy cảm không cần thiết. Hãy log mã lỗi, correlation ID và tên dependency ở mức phù hợp.

### 4.2. docker logs và logging driver

Lệnh:

~~~bash
docker logs orders-api
~~~

đọc stdout/stderr mà container đã phát ra. Nếu ứng dụng ghi secret vào stdout/stderr, docker logs có thể hiển thị nó. Logging driver có thể chuyển nội dung đến journald, syslog, fluentd, cloud logging hoặc hệ thống tập trung khác.

Vì vậy, cần bảo vệ toàn bộ đường đi của log:

- Quyền đọc log trên host và nền tảng.
- Quyền truy cập hệ thống log tập trung.
- Retention, export và backup.
- Kênh tải log về máy cá nhân.
- Ticket, chat hoặc file đính kèm dùng để điều tra.

Xóa log khỏi giao diện không đồng nghĩa dữ liệu đã biến mất khỏi backend, bản sao lưu hoặc hệ thống export.

### 4.3. Log khởi động và debug

Một số framework tự in cấu hình lúc startup, ví dụ datasource URL, proxy settings hoặc toàn bộ environment khi bật debug. Thư viện HTTP có thể ghi request headers; SDK cloud có thể in thông tin credential khi bật trace quá chi tiết.

Cần kiểm tra log ở các chế độ:

- Khởi động bình thường.
- Khởi động khi thiếu secret.
- Kết nối dependency thất bại.
- Debug hoặc trace.
- Xử lý request lỗi.
- Shutdown và xử lý exception.

Không bật debug production chỉ để chẩn đoán nếu chưa đánh giá nội dung log và quyền đọc. Nếu cần bật tạm, đặt thời hạn, phạm vi và người chịu trách nhiệm, sau đó tắt lại.

### 4.4. Redaction cần được thiết kế ở nhiều lớp

Có thể áp dụng redaction tại ứng dụng, agent thu thập log và nền tảng lưu trữ. Ví dụ:

- Không log header xác thực hoặc cookie.
- Mask một phần định danh khi cần đối chiếu.
- Loại bỏ query parameter có token.
- Không serialize object cấu hình có trường secret.
- Chuẩn hóa exception để loại credential khỏi URL.
- Dùng allowlist trường log thay vì ghi toàn bộ request.

Không nên chỉ thay chuỗi theo regex đơn giản rồi coi mọi secret đã được che. Secret có thể được encode, viết hoa/thường, chia nhỏ, nhúng trong URL hoặc xuất hiện trong stack trace. Cách tốt nhất là tránh đưa secret vào dữ liệu log ngay từ đầu.

## 5. Secret có thể lộ qua process arguments

### 5.1. Tham số dòng lệnh có thể bị quan sát

Một số chương trình nhận credential qua tham số:

~~~bash
docker run --rm registry.example.com/team/tool:1.0 \
  --password='example-placeholder'
~~~

Giá trị được truyền như command argument có thể xuất hiện trong:

- docker inspect qua cấu hình command/path/args.
- Process listing trên host hoặc trong PID namespace.
- Công cụ giám sát tiến trình và crash diagnostic.
- Shell history hoặc terminal transcript.
- CI log nếu command được echo hoặc in khi lỗi.

Không nên truyền mật khẩu, token hoặc private key trực tiếp qua command-line option. Dùng file secret, stdin hoặc secret manager theo khả năng của ứng dụng.

### 5.2. Tránh lệnh có secret trong đối số

Ví dụ đăng nhập registry không nên viết:

~~~bash
docker login registry.example.com --username user --password 'example-placeholder'
~~~

Dùng --password-stdin:

~~~bash
printf '%s' "$REGISTRY_PASSWORD" | docker login registry.example.com \
  --username "$REGISTRY_USERNAME" \
  --password-stdin
~~~

Lệnh này tránh đặt mật khẩu trực tiếp trong đối số của docker login. Tuy nhiên, nguồn cung cấp biến REGISTRY_PASSWORD vẫn cần được bảo vệ; không echo biến, không bật shell trace và không ghi giá trị ra file log.

Nếu dùng CI, hãy lấy credential từ secret store của CI và truyền qua stdin theo cơ chế được nền tảng hỗ trợ. Hạn chế quyền của token và đặt thời hạn phù hợp.

### 5.3. Process environment cũng có rủi ro

Truyền secret qua environment tránh xuất hiện trực tiếp trong command argument, nhưng không làm secret trở nên vô hình. Giá trị có thể xuất hiện trong container config, inspect, diagnostic dump hoặc môi trường tiến trình. Người có quyền đủ cao trên host hoặc runtime có thể đọc được.

Do đó, environment variable phù hợp với cấu hình không nhạy cảm và một số tình huống secret có kiểm soát, nhưng cần cân nhắc secret file hoặc secret manager khi yêu cầu bảo vệ cao hơn. Không có phương thức nào an toàn nếu host, daemon hoặc tiến trình ứng dụng đã bị kiểm soát.

## 6. Shell history, terminal và lịch sử CI

### 6.1. Lịch sử shell

Lệnh nhập trực tiếp vào shell có thể được lưu trong history file như .bash_history hoặc lịch sử của PowerShell. Ví dụ:

~~~bash
docker run -e API_TOKEN='example-placeholder' app:1.0
~~~

Ngay cả khi shell không lưu history trong một số phiên, command vẫn có thể nằm trong terminal scrollback, recording, audit log hoặc công cụ quản trị phiên.

Không nên dựa vào việc xóa history sau khi đã nhập secret. Bản sao có thể đã được tạo trước đó và shell history có thể được đồng bộ hoặc backup.

### 6.2. Script và pipeline

Secret có thể bị lộ trong CI/CD khi:

- Script được chạy với chế độ trace như set -x.
- Pipeline in toàn bộ command sau khi nội suy biến.
- Job dump environment để debug.
- Lỗi command hiển thị tham số hoặc file tạm.
- Artifact lưu file cấu hình hoặc log chứa credential.
- Build step ghi secret vào cache hoặc image layer.

Dùng secret variable được masking của CI chỉ là một lớp bảo vệ. Masking có thể không nhận diện được giá trị đã encode, cắt nhỏ hoặc biến đổi. Không echo secret và không đưa nó vào artifact.

Ví dụ shell script nên tắt trace ở vùng xử lý secret:

~~~bash
set +x
printf '%s' "$REGISTRY_PASSWORD" | docker login registry.example.com \
  --username "$REGISTRY_USERNAME" \
  --password-stdin
~~~

Cấu hình masking và protected variable của CI cần được bật, nhưng không thay thế nguyên tắc không ghi secret ra output.

### 6.3. File tạm và workspace

Nếu pipeline ghi secret vào file để mount vào container, hãy:

- Tạo file trong workspace tạm được bảo vệ.
- Đặt quyền đọc tối thiểu.
- Không đưa file vào build context.
- Thêm đường dẫn phù hợp vào .dockerignore.
- Không upload file đó như artifact.
- Xóa file trong bước cleanup, kể cả khi job thất bại.
- Ưu tiên secret file hoặc cơ chế mount tạm của CI thay vì ghi file vào workspace dùng chung.

Xóa file sau khi sử dụng là biện pháp giảm tồn tại, không bảo đảm xóa an toàn khỏi SSD, snapshot, backup hoặc filesystem copy-on-write.

## 7. Secret trong Dockerfile, image history và layers

### 7.1. Không dùng ARG hoặc ENV để đóng gói secret

Ví dụ không an toàn:

~~~dockerfile
ARG NPM_TOKEN
ENV API_SECRET=example-placeholder
RUN npm config set //registry.example.com/:_authToken=$NPM_TOKEN
~~~

ARG được thiết kế cho tham số build; ENV đặt biến môi trường trong image config và container runtime. Cả hai không phải secret store. Giá trị có thể bị lưu trong metadata, build history, provenance hoặc layer tùy cách sử dụng và builder.

Không nên giả định rằng ARG luôn an toàn chỉ vì nó không được khai báo thành ENV. Nếu lệnh RUN mở rộng ARG thành command string, giá trị có thể xuất hiện trong lịch sử build hoặc các bản ghi khác.

### 7.2. Xóa file ở layer sau không xóa secret ở layer trước

Ví dụ không an toàn:

~~~dockerfile
COPY credentials.json /root/credentials.json
RUN tool --use-credentials /root/credentials.json
RUN rm -f /root/credentials.json
~~~

Mỗi bước có thể tạo filesystem layer riêng. Lệnh xóa ở layer sau che file trong filesystem cuối nhưng không xóa nội dung khỏi layer trước. Người có thể truy cập image layers hoặc registry có thể trích xuất dữ liệu cũ.

Cách đúng là không đưa credential vào build context hoặc image layer. Dùng BuildKit secret mount để cung cấp secret tạm thời cho đúng bước build.

### 7.3. Dùng BuildKit secret mount

Ví dụ dùng file secret trong bước build:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci

COPY . .
RUN npm run build
~~~

Build secret được cung cấp khi build:

~~~bash
docker build \
  --secret id=npmrc,src="$HOME/.npmrc" \
  -t web-app:1.0 .
~~~

BuildKit mount secret vào filesystem tạm của đúng lệnh RUN và không đưa nội dung secret vào layer image theo cơ chế mount này. Tuy vậy, lệnh được chạy vẫn có thể đọc và làm lộ secret nếu in nội dung, copy nó sang vị trí khác, đưa vào output hoặc gửi đến hệ thống ngoài.

Hãy kiểm tra .dockerignore để file secret không vô tình được gửi trong build context. Secret mount chỉ giải quyết việc cấp secret cho bước build; nó không thay thế kiểm soát quyền builder, log hoặc nguồn secret.

### 7.4. Kiểm tra image history và filesystem

Có thể xem lịch sử layer:

~~~bash
docker history --no-trunc web-app:1.0
~~~

Lệnh này hữu ích để tìm command build hoặc dấu vết cấu hình, nhưng không phải công cụ chứng minh image không có secret. Có thể kiểm tra filesystem của image bằng container chẩn đoán hoặc công cụ scan image. Cần lưu ý rằng việc kiểm tra filesystem cuối không nhất thiết phát hiện file đã bị xóa ở layer sau; phân tích layer đầy đủ có thể cần công cụ chuyên dụng.

Nếu phát hiện secret trong image đã push, cần coi secret đã bị lộ cho mọi đối tượng có quyền pull image hoặc truy cập cache/artifact liên quan. Xóa tag không làm mất mọi bản sao của layer.

## 8. Docker Compose và file cấu hình

### 8.1. Environment trong Compose

Compose cho phép khai báo biến môi trường:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    environment:
      LOG_LEVEL: info
      DB_PASSWORD: ${DB_PASSWORD}
~~~

Giá trị DB_PASSWORD có thể được nội suy từ môi trường hoặc file .env. File .env tiện cho cấu hình local nhưng không tự trở thành kho secret an toàn. Nếu file chứa credential, cần giới hạn quyền, tránh commit vào Git, loại khỏi artifact và quản lý backup.

Các lệnh sau có thể hiển thị cấu hình đã nội suy:

~~~bash
docker compose config
docker compose config --environment
~~~

Không gửi output chưa lọc vào log CI hoặc ticket nếu có biến nhạy cảm. Cần hiểu phiên bản Compose và cơ chế hiển thị/ẩn giá trị của nó; đừng dựa vào masking tự động như lớp bảo vệ duy nhất.

### 8.2. Compose secrets

Compose hỗ trợ khai báo secret và mount vào service dưới dạng file:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Trong container, secret thường được cung cấp dưới /run/secrets/db_password theo cơ chế Compose. Ứng dụng cần hỗ trợ đọc secret từ file hoặc wrapper phải chuyển file vào cấu hình ứng dụng mà không in giá trị.

Cần phân biệt Docker Compose chạy độc lập với Docker Swarm. Compose secrets trong môi trường local thường là cơ chế mount file và không tự cung cấp toàn bộ tính năng quản lý secret được mã hóa, phân phối và rotation của Swarm. Bảo vệ file nguồn, quyền host, workspace và quyền truy cập daemon vẫn là trách nhiệm của người vận hành.

### 8.3. Không commit file secret

Một số quy tắc thực tế:

- Đưa file secret local vào .gitignore và kiểm tra .dockerignore.
- Cung cấp file mẫu chỉ chứa tên biến hoặc placeholder.
- Không ghi credential thật trong Compose YAML, Dockerfile hoặc README.
- Dùng secret manager hoặc cơ chế CI protected file cho môi trường triển khai.
- Kiểm tra diff và artifact trước khi commit hoặc publish.

Nếu secret từng được commit, xóa file khỏi commit mới không làm secret biến mất khỏi Git history, fork, clone hoặc cache. Hãy thu hồi/rotate credential trước, sau đó xử lý lịch sử và bản sao theo quy trình của tổ chức.

## 9. Kubernetes và hệ thống điều phối

### 9.1. Không đặt giá trị secret trực tiếp trong Pod spec

Không nên khai báo password trực tiếp:

~~~yaml
env:
  - name: DB_PASSWORD
    value: "example-placeholder"
~~~

Pod spec có thể được đọc qua API bởi người có quyền phù hợp, hiển thị trong kubectl get -o yaml, audit log hoặc hệ thống quản lý cấu hình. Hãy tham chiếu Kubernetes Secret:

~~~yaml
env:
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-db
        key: password
~~~

Trong trường hợp này, Pod spec chứa tên Secret và key, không chứa trực tiếp giá trị secret. Tuy nhiên, người có quyền đọc Secret hoặc quyền exec vào container vẫn có thể tiếp cận giá trị tùy cách ứng dụng nhận secret.

### 9.2. Mount Secret thành file

Với ứng dụng hỗ trợ đọc file, có thể mount secret:

~~~yaml
volumes:
  - name: db-credentials
    secret:
      secretName: orders-db
      defaultMode: 0440

containers:
  - name: api
    image: registry.example.com/team/api:1.0
    volumeMounts:
      - name: db-credentials
        mountPath: /var/run/secrets/orders
        readOnly: true
~~~

Ứng dụng có thể đọc /var/run/secrets/orders/password. Cần bảo đảm UID/GID và quyền file cho phép tiến trình đọc nhưng không mở rộng quyền không cần thiết. Việc mount file tránh đưa giá trị vào Pod spec, nhưng tiến trình và người có quyền truy cập container/host vẫn có thể đọc file.

### 9.3. Kubernetes Secret không tự động là kho mã hóa hoàn chỉnh

Kubernetes Secret thường được biểu diễn bằng dữ liệu mã hóa Base64 trong API object. Base64 là encoding, không phải encryption. Tùy cấu hình cluster, dữ liệu trong etcd có thể chưa được mã hóa at rest nếu chưa bật encryption provider phù hợp.

Các biện pháp cần xem xét:

- Bật encryption at rest cho dữ liệu Secret trong etcd.
- Giới hạn RBAC quyền get, list, watch Secret theo namespace và workload.
- Hạn chế quyền đọc Pod spec, exec và ephemeral container.
- Dùng external secret manager hoặc CSI driver nếu phù hợp.
- Theo dõi audit log cho truy cập Secret.
- Xây dựng quy trình rotation và cập nhật workload.

Không nên cấp quyền list secrets rộng cho service account chỉ để một ứng dụng đọc một credential. Hãy cấp đúng phạm vi cần thiết.

### 9.4. kubectl describe và log điều phối

kubectl describe pod thường hiển thị trạng thái, event, image, volume, environment reference và thông tin cấu hình khác. Giá trị Secret được tham chiếu không nhất thiết hiển thị trực tiếp, nhưng output vẫn có thể tiết lộ tên resource, đường dẫn mount, image, node và cấu trúc triển khai.

Không chia sẻ output kubectl get -o yaml, describe, audit log hoặc event ra ngoài mà chưa xem xét dữ liệu nhạy cảm. Nếu cần điều tra, trích đúng trường và redact metadata không cần thiết.

## 10. Ma trận bề mặt lộ secret

| Bề mặt | Cách secret xuất hiện | Biện pháp chính |
|---|---|---|
| docker inspect | Config.Env, command, labels hoặc metadata | Hạn chế quyền daemon; không truyền secret qua ENV/args khi tránh được |
| Process list | Command-line arguments hoặc environment | Không đặt secret trong CLI; giảm quyền đọc process |
| docker logs | Ứng dụng in cấu hình, header, token hoặc exception | Không log secret; redact và giới hạn quyền đọc log |
| Logging backend | Log được chuyển tiếp, export hoặc backup | RBAC, retention, encryption và kiểm soát export |
| Shell history | Lệnh có giá trị secret được nhập trực tiếp | Không gõ secret literal; dùng stdin/secret manager |
| CI/CD logs | Trace command, echo biến, debug dump | Protected secret, tắt trace, không echo |
| Dockerfile/history | ARG/ENV hoặc RUN chứa secret | Không dùng ARG/ENV làm secret; dùng BuildKit secret mount |
| Image layers | File credential được COPY rồi xóa ở layer sau | Không đưa secret vào build context/image |
| Compose config | Giá trị đã nội suy hoặc file .env | Không dump config nhạy cảm; bảo vệ file nguồn |
| Kubernetes API | Secret object, Pod spec, audit log | RBAC, encryption at rest, external secret manager |
| Artifact/cache | File tạm, log, image hoặc build cache | Phân quyền, retention, scan và cleanup có kiểm soát |

Một secret có thể xuất hiện đồng thời ở nhiều bề mặt. Khi điều tra, hãy tìm theo nguồn gốc và đường đi của dữ liệu, không chỉ tìm trong một file cấu hình.

## 11. Thiết kế luồng truyền secret an toàn

### 11.1. Phân biệt cấu hình và secret

Đưa cấu hình thông thường vào environment variable hoặc config file nếu phù hợp. Đưa credential vào secret manager hoặc secret mount. Ứng dụng nên hỗ trợ đọc secret từ file, ví dụ qua biến chỉ chứa đường dẫn:

~~~text
DB_PASSWORD_FILE=/run/secrets/db_password
~~~

Biến DB_PASSWORD_FILE không chứa mật khẩu; nó chỉ chỉ ra vị trí file. Ứng dụng đọc file với quyền tối thiểu và không ghi nội dung ra log.

### 11.2. Dùng secret manager

Secret manager có thể cung cấp credential theo danh tính workload, policy và thời hạn. Luồng điển hình:

~~~mermaid
flowchart TD
    A["Workload khởi chạy"] --> B["Xác thực bằng workload identity"]
    B --> C["Secret manager kiểm tra policy"]
    C --> D["Cấp secret hoặc file mount"]
    D --> E["Ứng dụng đọc secret trong bộ nhớ"]
    E --> F["Ứng dụng kết nối dependency"]
    G["Rotation policy"] --> C
    H["Audit log"] --> C
~~~

Cần ưu tiên credential ngắn hạn, quyền tối thiểu và rotation tự động nếu nền tảng hỗ trợ. Secret manager cũng cần bảo vệ bằng RBAC, audit, encryption và quy trình phục hồi.

### 11.3. Không in secret trong quá trình khởi động

Thay vì log toàn bộ cấu hình:

~~~text
DB_PASSWORD=...
API_TOKEN=...
DATABASE_URL=...
~~~

hãy log trạng thái:

~~~text
Database configuration loaded
Database connection established
External API credential present
~~~

Nếu kết nối thất bại, log mã lỗi, hostname hoặc correlation ID cần thiết; loại bỏ password, token và phần URL chứa credential. Tránh đưa toàn bộ exception hoặc request headers vào log nếu thư viện có thể chứa secret.

### 11.4. Secret trong bộ nhớ và file

Secret mount dạng file thường giúp tránh đưa giá trị vào image config và command arguments. Nhưng khi ứng dụng đọc file, giá trị vẫn xuất hiện trong bộ nhớ tiến trình. Có thể tồn tại trong core dump, heap dump, debug dump hoặc swap tùy hệ thống.

Do đó:

- Hạn chế quyền đọc file secret và thư mục cha.
- Không bật core dump/heap dump không kiểm soát ở production.
- Bảo vệ host và quyền exec/debug.
- Xóa bản sao tạm khi không cần; tránh ghi secret vào thư mục world-readable.
- Không giả định secret file tự được mã hóa chỉ vì nó được mount read-only.

## 12. Quy trình kiểm tra và phòng ngừa

Có thể đưa các bước sau vào quy trình phát triển và vận hành:

1. **Phân loại dữ liệu:** xác định trường nào là secret, dữ liệu cá nhân hoặc cấu hình nội bộ.
2. **Kiểm tra nguồn cấp:** secret đến từ CI secret store, orchestrator secret, external manager hay file được bảo vệ?
3. **Kiểm tra command:** không có password/token literal trong Dockerfile, script, command line hoặc lệnh được ghi vào history.
4. **Kiểm tra image:** không có secret trong build context, image config, history hoặc layer.
5. **Kiểm tra inspect:** xác định ai có thể inspect container và liệu environment/metadata có chứa giá trị nhạy cảm.
6. **Kiểm tra log:** xem startup, debug, error, access log, trace và log tập trung.
7. **Kiểm tra artifact:** không lưu file secret, dump, cache hoặc log nhạy cảm trong artifact pipeline.
8. **Kiểm tra quyền:** giới hạn Docker daemon, registry, CI, Kubernetes API, log backend và secret manager.
9. **Kiểm tra rotation:** xác nhận credential có thể thu hồi và thay thế mà không phải rebuild image.
10. **Diễn tập sự cố:** thử quy trình xử lý khi một token test bị lộ và xác minh mọi bản sao được đánh giá.

## 13. Xử lý khi phát hiện secret bị lộ

Khi secret đã xuất hiện trong inspect output, log, history, image layer hoặc artifact, hãy coi credential đó đã bị lộ cho mọi đối tượng có thể đọc bề mặt tương ứng.

Thứ tự xử lý gợi ý:

1. **Thu hồi hoặc vô hiệu hóa credential:** ưu tiên ngăn sử dụng tiếp secret đã lộ.
2. **Tạo credential thay thế:** dùng quyền tối thiểu và thời hạn phù hợp.
3. **Cập nhật workload:** cấp secret mới qua secret manager hoặc secret mount, triển khai lại theo quy trình.
4. **Kiểm tra dấu hiệu sử dụng trái phép:** xem audit log, access log, registry access, CI run và hệ thống đích.
5. **Xác định phạm vi bản sao:** log tập trung, terminal transcript, shell history, artifact, image registry, cache, backup và ticket.
6. **Loại bỏ hoặc hạn chế bản sao theo chính sách:** phối hợp chủ sở hữu hệ thống để xử lý log, artifact và image cũ.
7. **Xác minh rotation:** kiểm tra workload mới dùng credential mới và credential cũ không còn hiệu lực.
8. **Ghi nhận nguyên nhân và biện pháp phòng ngừa:** sửa nguồn tạo log hoặc cách truyền secret để tránh lặp lại.

Xóa một dòng log hoặc tag image không đủ để kết luận secret đã biến mất. Secret có thể đã được sao chép sang hệ thống khác hoặc được tải về. Rotation là bước quan trọng nhất để làm credential cũ mất giá trị.

## 14. Ví dụ thiết kế trước và sau

### 14.1. Truyền mật khẩu qua command line

Không nên:

~~~bash
docker run --rm app:1.0 \
  --db-password='example-placeholder'
~~~

Nên cấp secret dưới dạng file:

~~~bash
docker run --rm \
  --mount type=bind,source=/secure/runtime/db_password,target=/run/secrets/db_password,readonly \
  -e DB_PASSWORD_FILE=/run/secrets/db_password \
  app:1.0
~~~

Đường dẫn /secure/runtime/db_password là ví dụ; cần bảo vệ file trên host, giới hạn quyền đọc và tránh đưa file vào source/build context. Nếu dùng nền tảng có secret manager tích hợp, ưu tiên cơ chế cấp secret của nền tảng.

### 14.2. Ghi secret vào Dockerfile

Không nên:

~~~dockerfile
FROM alpine:3.21
ARG API_TOKEN
RUN echo "$API_TOKEN" > /app/token.txt
~~~

Nên dùng BuildKit secret mount khi secret chỉ phục vụ một bước build:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
RUN --mount=type=secret,id=api_token \
    tool-that-needs-token
~~~

Giá trị secret được cung cấp cho builder bằng cơ chế --secret; không truyền nó qua ARG hoặc ENV. Công cụ được gọi vẫn phải được cấu hình để không in token ra output hoặc lưu nó vào artifact.

### 14.3. Log toàn bộ request

Không nên:

~~~python
logger.debug("request headers=%s body=%s", headers, body)
~~~

Nên chọn trường allowlist và loại bỏ header nhạy cảm:

~~~python
safe_headers = {
    "content_type": headers.get("Content-Type"),
    "request_id": headers.get("X-Request-ID"),
}
logger.debug("request metadata=%s", safe_headers)
~~~

Ví dụ chỉ minh họa nguyên tắc. Payload vẫn có thể chứa dữ liệu cá nhân hoặc token trong body; cần xác định schema và chính sách log của ứng dụng.

## 15. Checklist trước khi triển khai

- Secret không được hard-code trong Dockerfile, Compose YAML, source hoặc script.
- Không truyền password/token/private key dưới dạng CLI argument.
- Không dùng ARG hoặc ENV để lưu secret trong image build.
- Secret không nằm trong build context hoặc image layer.
- BuildKit secret mount được dùng cho bước build cần credential.
- docker inspect không tiết lộ secret qua Config.Env hoặc metadata không cần thiết.
- Ứng dụng không log environment, credential, auth header hoặc URL chứa password.
- CI không echo secret, không bật shell trace trong vùng xử lý secret.
- Shell history, terminal recording và artifact được bảo vệ.
- Log backend có RBAC, retention và kiểm soát export.
- Docker daemon/socket và quyền inspect được giới hạn.
- Kubernetes Secret có RBAC và encryption at rest phù hợp.
- Secret mount chỉ đọc được bởi workload cần dùng.
- Credential có thời hạn, chủ sở hữu và quy trình rotation.
- Đã biết cách thu hồi và điều tra nếu secret bị lộ.

## 16. Kết luận

Thông tin nhạy cảm có thể lộ qua nhiều bề mặt của vòng đời container. docker inspect có thể hiển thị environment và metadata; log có thể chứa cấu hình hoặc request; process arguments và shell history có thể lưu tham số; Dockerfile, image history và layer có thể giữ dữ liệu build; CI và hệ thống điều phối có thể lưu bản sao cấu hình.

Không nên truyền secret trực tiếp qua command line, ghi vào log hoặc đóng gói trong image bằng ARG, ENV hay file bị xóa ở layer sau. Hãy dùng secret manager, secret mount, BuildKit secret và cơ chế stdin phù hợp; đồng thời giới hạn quyền truy cập daemon, log, registry, CI và Kubernetes API. Mọi hệ thống vẫn cần kiểm soát quyền host và tiến trình vì secret phải được ứng dụng sử dụng ở một thời điểm nào đó.

Nếu phát hiện secret đã lộ, hãy thu hồi và xoay vòng credential trước, sau đó điều tra các bản sao trong log, history, artifact, registry và backup. Xóa dấu vết không làm credential cũ mất hiệu lực; rotation, audit và sửa nguồn phát sinh mới giúp giảm nguy cơ tái diễn.
