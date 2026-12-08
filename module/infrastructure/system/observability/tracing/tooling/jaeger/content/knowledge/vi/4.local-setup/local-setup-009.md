# Gắn tệp cấu hình, volume và kiểm tra quyền đọc tệp trong container

Jaeger v2 đọc cấu hình khi khởi động để biết receiver OTLP, processor, exporter, storage và query extension nào cần chạy. Khi triển khai cục bộ bằng Docker hoặc Kubernetes, tệp cấu hình thường nằm trên máy phát triển, ConfigMap hoặc Secret, còn tiến trình Jaeger chạy bên trong container. Muốn ứng dụng khởi động đúng, tệp phải được mount vào đúng đường dẫn, nội dung phải hợp lệ và user chạy tiến trình phải có quyền đọc tệp cũng như đi qua các thư mục cha.

Việc mount một volume chỉ làm cho dữ liệu xuất hiện trong filesystem của container. Nó không tự bảo đảm đường dẫn đúng, nội dung cấu hình hợp lệ hay quyền truy cập phù hợp. Bài này hướng dẫn cách gắn tệp cấu hình Jaeger v2, đặt volume ở chế độ chỉ đọc, cấp quyền tối thiểu và chẩn đoán các lỗi thường gặp trong môi trường local và Kubernetes.

## 1. Tệp cấu hình ở host và đường dẫn trong container

Có hai không gian đường dẫn khác nhau:

- **Đường dẫn nguồn (source):** vị trí tệp trên máy phát triển hoặc trong tài nguyên Kubernetes.
- **Đường dẫn đích (target/mountPath):** vị trí mà tiến trình nhìn thấy tệp bên trong container.

Ví dụ, file `./jaeger.yaml` ở thư mục dự án được mount vào `/etc/jaeger/config.yaml` trong container. Jaeger phải được khởi động với đường dẫn bên trong container; đường dẫn `./jaeger.yaml` trên máy host không có ý nghĩa với tiến trình ở trong container.

```text
Máy phát triển
project/
  jaeger.yaml
       |
       | bind mount (read-only)
       v
Container Jaeger
/etc/jaeger/config.yaml
       |
       v
Jaeger v2 đọc cấu hình khi khởi động
```

Trong Jaeger v2, chương trình Jaeger nhận đường dẫn cấu hình qua tùy chọn `--config`. Hãy truyền đường dẫn target đã mount, ví dụ:

```bash
jaeger --config=/etc/jaeger/config.yaml
```

Đường dẫn target phải khớp chính xác với đường dẫn được khai báo trong volume. Nếu mount file vào `/etc/jaeger/config.yaml` nhưng lại truyền `/etc/jaeger/jaeger.yaml`, tiến trình sẽ báo không tìm thấy file dù volume đã được khai báo.

## 2. Chuẩn bị một cấu hình local tối thiểu

Ví dụ sau dùng memory storage để kiểm tra luồng OTLP đến UI trong môi trường thử nghiệm. Memory backend không lưu dữ liệu bền vững qua lần khởi động lại và không phù hợp làm storage production.

Tạo file `jaeger.yaml` ở thư mục dự án:

```yaml
extensions:
  jaeger_storage:
    backends:
      local:
        memory:

  jaeger_query:
    storage:
      traces: local

receivers:
  otlp:
    protocols:
      grpc:
      http:

exporters:
  jaeger_storage_exporter:
    trace_storage: local

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [jaeger_storage_exporter]
```

Đây là cấu hình minh họa cho Jaeger v2 với các component tương ứng trong bản phân phối đang sử dụng. Khi thay đổi phiên bản, backend hoặc component, hãy kiểm tra tên component và schema cấu hình được hỗ trợ. Tệp có thể đọc được nhưng vẫn làm Jaeger khởi động thất bại nếu YAML sai cú pháp, component không tồn tại hoặc cấu hình backend không hợp lệ.

Trong ví dụ, OTLP receiver nhận trace qua gRPC và HTTP; storage exporter ghi trace vào backend `local`; query extension đọc từ cùng backend. Các cổng phổ biến của OTLP là `4317` cho gRPC và `4318` cho HTTP, còn HTTP UI/query thường dùng `16686`. Chỉ publish những cổng được cấu hình và cần thiết cho bài thực hành.

## 3. Mount tệp cấu hình bằng Docker

### Dùng bind mount ở chế độ chỉ đọc

Với Docker, bind mount nối một file hoặc thư mục trên host với một vị trí trong container. Đối với file cấu hình, nên mount đúng một file và đặt chế độ read-only để tiến trình không sửa cấu hình trên host.

Ví dụ dùng `docker run` trên shell Bash:

```bash
docker run --rm --name jaeger-local \
  --publish 16686:16686 \
  --publish 4317:4317 \
  --publish 4318:4318 \
  --mount type=bind,source="$(pwd)/jaeger.yaml",target=/etc/jaeger/config.yaml,readonly \
  jaegertracing/jaeger:2 \
  --config=/etc/jaeger/config.yaml
```

Image tag `2` trong ví dụ biểu thị nhánh major; với môi trường dùng chung hoặc CI, hãy pin một phiên bản Jaeger v2 cụ thể để có thể tái lập kết quả. Đảm bảo file `jaeger.yaml` tồn tại trước khi chạy. Cú pháp `--mount` báo lỗi khi source không tồn tại, giúp tránh trường hợp Docker vô tình tạo một thư mục ở vị trí dự kiến là file.

Nếu chỉ cần kiểm tra quyền mount, có thể bỏ qua các port không sử dụng. Publish cổng làm cho dịch vụ có thể truy cập từ host theo cấu hình Docker; hãy giới hạn phạm vi publish khi không cần truy cập từ mạng bên ngoài.

### Dùng Docker Compose

Compose giúp lưu cấu hình volume, command và port trong một file để các thành viên chạy cùng một cách. Ví dụ `compose.yaml`:

```yaml
services:
  jaeger:
    image: jaegertracing/jaeger:${JAEGER_VERSION}
    command: ["--config", "/etc/jaeger/config.yaml"]
    ports:
      - "127.0.0.1:16686:16686"
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
    volumes:
      - type: bind
        source: ./jaeger.yaml
        target: /etc/jaeger/config.yaml
        read_only: true
        bind:
          create_host_path: false
```

Đặt phiên bản image đã chọn trong file `.env` cạnh `compose.yaml`:

```dotenv
JAEGER_VERSION=2
```

Trong môi trường cần tái lập nghiêm ngặt, thay `2` bằng tag patch cụ thể đã được kiểm thử. `127.0.0.1` giới hạn các cổng publish vào loopback của host; bỏ phần địa chỉ này chỉ khi chủ đích cho phép truy cập từ các interface khác.

Khởi động và xem log:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs jaeger
```

`docker compose config` kiểm tra cấu trúc và biến nội suy của Compose. Nó không xác thực schema cấu hình Jaeger. Cần xem log khởi động để biết Jaeger đã đọc đúng file và khởi tạo component thành công hay chưa.

### Mount file hay mount cả thư mục?

Mount một file phù hợp khi container chỉ cần một cấu hình cụ thể. Mount cả thư mục phù hợp khi cấu hình tham chiếu nhiều file, ví dụ file chứng chỉ, CA hoặc cấu hình bổ trợ. Tuy nhiên, mount một thư mục vào đường dẫn đã có nội dung trong image sẽ che khuất nội dung cũ tại mount point. Hãy chọn thư mục đích riêng và kiểm tra tất cả file cần thiết đều có trong volume.

Nếu dùng `docker -v` hoặc cú pháp volume ngắn, một source path sai hoặc chưa tồn tại có thể được diễn giải thành thư mục tùy cách gọi. Xác minh file nguồn trước khi khởi chạy. Trên Docker Desktop, bảo đảm thư mục dự án được chia sẻ với Docker engine và đường dẫn Windows/WSL được chuyển đổi đúng theo shell đang dùng.

## 4. Kiểm tra file và quyền đọc bên trong container

### Xác nhận mount có đúng không

Sau khi container chạy, kiểm tra đường dẫn target. Ví dụ:

```bash
docker exec jaeger-local sh -c \
  'id; ls -l /etc/jaeger/config.yaml; test -r /etc/jaeger/config.yaml'
```

Lệnh `id` cho biết UID/GID của user thực thi lệnh trong container; `ls -l` hiển thị owner, group và mode; `test -r` kiểm tra khả năng đọc của user hiện tại. Nếu image không có shell hoặc các tiện ích này, dùng thông tin image/container inspect hoặc một công cụ debug phù hợp với môi trường.

Có thể xem user mặc định được khai báo trong image bằng:

```bash
docker image inspect \
  --format '{{.Config.User}}' jaegertracing/jaeger:2
```

Giá trị rỗng ở trường cấu hình user cho biết image không khai báo user mặc định tại metadata đó; hãy kiểm tra tiến trình đang chạy thực tế trước khi kết luận UID/GID. Không giả định mọi tag Jaeger v2 đều chạy cùng một user.

### Quyền đọc gồm quyền trên file và thư mục cha

Để mở file, tiến trình cần quyền đọc file và quyền execute/search trên từng thư mục cha của đường dẫn. Ví dụ, dù `/etc/jaeger/config.yaml` có mode `0444`, tiến trình vẫn không truy cập được nếu `/etc/jaeger` không cho phép đi qua. Khi điều tra `Permission denied`, kiểm tra cả file, thư mục cha, group, ACL và chính sách bảo mật của host.

Trên Linux, có thể kiểm tra ở host:

```bash
id
namei -l ./jaeger.yaml
stat -c '%A %a %U:%G %n' ./jaeger.yaml
```

Nếu cần cấu hình chỉ đọc cho mọi user trong container, mode `0444` thường cho phép đọc nhưng không cho ghi. Nếu file chứa thông tin nhạy cảm, không nên mở quyền toàn bộ như vậy; hãy dùng owner/group phù hợp hoặc cơ chế Secret và giới hạn user được phép đọc.

### UID/GID và user namespace

Container có thể chạy bằng UID/GID khác với user trên host. Với Docker Engine Linux thông thường, bind mount phản ánh quyền sở hữu và mode của filesystem host; tiến trình trong container phải có quyền tương ứng. Rootless Docker hoặc user namespace remapping có thể làm ánh xạ UID/GID khác đi. Docker Desktop trên Windows/macOS còn có lớp chia sẻ filesystem riêng, vì vậy không nên áp dụng máy móc cách sửa owner của Linux host.

Nguyên tắc xử lý:

1. Xác định UID/GID thực tế của tiến trình Jaeger.
2. Xác định owner, group và mode của file nguồn.
3. Cấp quyền đọc tối thiểu cho user hoặc group cần thiết.
4. Giữ mount read-only để tiến trình không sửa file cấu hình.
5. Khởi động lại container nếu cần để xác minh thay đổi.

Không chạy container bằng root chỉ để né lỗi permission. Cũng không dùng `chmod 777` làm cách khắc phục mặc định; cách này mở quyền ghi cho mọi user và che giấu vấn đề về ownership.

Trên host Linux có SELinux, bind mount có thể cần nhãn phù hợp để container được phép đọc file. Docker hỗ trợ tùy chọn relabel như `:Z` cho nội dung dành riêng một container hoặc `:z` cho nội dung chia sẻ; chỉ áp dụng khi chính sách SELinux và cách dùng volume yêu cầu. Không thay đổi nhãn tùy tiện trên thư mục dùng chung của hệ thống.

## 5. Mount cấu hình trong Kubernetes bằng ConfigMap

ConfigMap phù hợp với cấu hình không bí mật như receiver, processor, exporter và endpoint không chứa credential. Tạo ConfigMap từ nội dung `jaeger.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: jaeger-config
  namespace: observability
data:
  config.yaml: |
    extensions:
      jaeger_storage:
        backends:
          local:
            memory:
      jaeger_query:
        storage:
          traces: local
    receivers:
      otlp:
        protocols:
          grpc:
          http:
    exporters:
      jaeger_storage_exporter:
        trace_storage: local
    service:
      extensions: [jaeger_storage, jaeger_query]
      pipelines:
        traces:
          receivers: [otlp]
          exporters: [jaeger_storage_exporter]
```

Áp dụng manifest:

```bash
kubectl apply -f jaeger-configmap.yaml
```

ConfigMap được tạo trong namespace `observability`; Pod phải nằm cùng namespace để tham chiếu trực tiếp ConfigMap này. Kubernetes mount key `config.yaml` thành file trong volume.

### Khai báo volume và volumeMount

Ví dụ phần Pod template trong Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger
  namespace: observability
spec:
  replicas: 1
  selector:
    matchLabels:
      app: jaeger
  template:
    metadata:
      labels:
        app: jaeger
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 2000
        fsGroup: 2000
      containers:
        - name: jaeger
          image: jaegertracing/jaeger:2
          args: ["--config=/etc/jaeger/config/config.yaml"]
          volumeMounts:
            - name: jaeger-config
              mountPath: /etc/jaeger/config
              readOnly: true
      volumes:
        - name: jaeger-config
          configMap:
            name: jaeger-config
            defaultMode: 0440
            items:
              - key: config.yaml
                path: config.yaml
```

UID `10001` và GID `2000` chỉ là giá trị minh họa cho một chính sách user/group. Trước khi áp dụng, hãy xác nhận image Jaeger đã chọn có thể chạy bằng UID/GID đó và các thư mục cần ghi của tiến trình có quyền phù hợp. `fsGroup` giúp cấp quyền group trên volume được hỗ trợ; `defaultMode: 0440` đặt quyền đọc cho owner và group của file được chiếu từ ConfigMap. Volume được mount read-only.

Trong cấu hình này, ConfigMap được mount như một thư mục tại `/etc/jaeger/config`, vì vậy file xuất hiện ở `/etc/jaeger/config/config.yaml`. Đường dẫn trong `args` phải khớp với đường dẫn đó. Không mount volume vào một thư mục đang chứa file cần thiết khác nếu không muốn nội dung cũ bị che khuất.

### Dùng subPath hay mount cả thư mục?

Có thể mount một key ConfigMap thành một file cụ thể bằng `subPath`, nhưng file được mount theo cách này không nhận cập nhật ConfigMap tự động. Nếu muốn kubelet cập nhật nội dung được chiếu từ ConfigMap, mount cả thư mục thay vì dùng `subPath`. Việc cập nhật projected volume có độ trễ và phụ thuộc cơ chế đồng bộ của kubelet.

Dù file được cập nhật, không nên giả định Jaeger tự reload cấu hình. Nếu phiên bản và cách chạy không hỗ trợ reload, hãy rollout lại Pod sau khi cập nhật ConfigMap:

```bash
kubectl rollout restart deployment/jaeger -n observability
kubectl rollout status deployment/jaeger -n observability
```

Với môi trường production, có thể quản lý checksum cấu hình trong Pod template để mỗi thay đổi cấu hình tạo rollout có kiểm soát. Không sửa file trực tiếp bên trong container đang chạy vì thay đổi đó không phải nguồn cấu hình khai báo và có thể mất khi Pod được thay thế.

## 6. Phân biệt ConfigMap, Secret và dữ liệu bền vững

Không phải mọi file cần mount đều là cấu hình thông thường:

| Loại dữ liệu | Cơ chế phù hợp | Lưu ý |
|---|---|---|
| Cấu hình Jaeger không bí mật | ConfigMap hoặc bind mount | Có thể mount read-only |
| Username/password, token, private key | Secret hoặc secret manager | Hạn chế quyền đọc và tránh commit vào Git |
| CA certificate hoặc client certificate | Secret hoặc ConfigMap tùy mức độ nhạy cảm | Kiểm tra quyền đọc và đường dẫn được component tham chiếu |
| Dữ liệu trace cần giữ qua restart | Storage backend hoặc PersistentVolume theo kiến trúc backend | Không dùng ConfigMap để lưu dữ liệu runtime |

ConfigMap không phải nơi lưu credential. Kubernetes Secret cũng cần được bảo vệ bằng RBAC, mã hóa dữ liệu at rest theo cấu hình cluster và chính sách truy cập phù hợp. Khi Jaeger cần đọc chứng chỉ hoặc credential từ file, mount Secret thành volume riêng, đặt quyền đọc tối thiểu và tham chiếu đường dẫn theo cấu hình component tương ứng.

Không mount thư mục dữ liệu runtime của backend bằng ConfigMap. ConfigMap là nguồn cấu hình; dữ liệu trace cần storage có khả năng ghi, retention, backup và phục hồi phù hợp.

## 7. Chẩn đoán lỗi mount và quyền truy cập

### File không tồn tại trong container

Nguyên nhân thường gặp:

- Source path trên host sai hoặc file chưa được tạo.
- Source tương đối được tính từ thư mục khác với dự kiến.
- Compose hoặc Kubernetes mount vào target path khác với command của Jaeger.
- Tên key ConfigMap và `items.path` không khớp.
- Volume chưa được khai báo trong Pod template hoặc Pod chưa được tạo lại sau thay đổi.
- Mount cả thư mục đã che khuất file khác trong image.

Kiểm tra Docker:

```bash
docker inspect jaeger-local
docker exec jaeger-local ls -la /etc/jaeger
```

Kiểm tra Kubernetes:

```bash
kubectl describe pod -n observability <jaeger-pod>
kubectl get configmap jaeger-config -n observability -o yaml
kubectl exec -n observability <jaeger-pod> -- \
  ls -la /etc/jaeger/config
```

Tên Pod trong lệnh là placeholder; thay bằng Pod thực tế. Nếu container không có `ls` hoặc shell, xem Pod events, volume mount trong manifest đã render và dùng phương pháp debug được cluster cho phép.

### Lỗi Permission denied

Kiểm tra theo thứ tự:

1. User và group đang chạy tiến trình Jaeger.
2. Owner, group và mode của file trong container.
3. Quyền execute/search trên các thư mục cha.
4. `runAsUser`, `runAsGroup`, `fsGroup`, `defaultMode` và securityContext của Pod.
5. ACL, SELinux label, user namespace hoặc cơ chế chia sẻ file của Docker Desktop.
6. Volume có bị mount read-only hay không; read-only không cản việc đọc, nhưng sẽ cản việc ghi.

Với ConfigMap volume, file thường chỉ đọc. Đây là hành vi mong muốn cho cấu hình. Không cố `chmod` file ConfigMap bên trong container; hãy sửa `defaultMode`, group hoặc securityContext tại manifest rồi tạo Pod mới.

### Jaeger báo lỗi parse hoặc component không hợp lệ

Nếu file đã tồn tại và user đọc được nhưng Jaeger vẫn không khởi động, lỗi có thể nằm trong nội dung:

- YAML thụt lề sai hoặc sai kiểu dữ liệu.
- Tên receiver, processor, exporter hoặc extension không có trong bản Jaeger v2 đang chạy.
- Query extension tham chiếu storage backend khác với exporter.
- File tham chiếu chứng chỉ hoặc file bổ trợ bằng đường dẫn host thay vì đường dẫn mount trong container.
- Biến môi trường hoặc tham số cấu hình cần thiết chưa được truyền vào Pod/container.

Đọc log khởi động để phân biệt lỗi parse, lỗi khởi tạo component, lỗi kết nối backend và lỗi quyền đọc. `docker compose config` chỉ kiểm tra Compose; `kubectl apply` thành công chỉ xác nhận API server chấp nhận manifest, không chứng minh Jaeger đọc được cấu hình.

### Thay đổi file nhưng cấu hình không đổi

Kiểm tra cách mount. Docker bind mount phản ánh thay đổi file nguồn theo hành vi filesystem/runtime, nhưng ứng dụng vẫn có thể chỉ đọc cấu hình lúc khởi động. ConfigMap mount cả thư mục được kubelet cập nhật theo chu kỳ; `subPath` không nhận cập nhật tự động. Sau khi thay đổi, kiểm tra nội dung file bên trong container và thực hiện restart/rollout nếu Jaeger không reload cấu hình.

## 8. Quy trình kiểm tra nhanh từ host đến Jaeger

Thực hiện tuần tự để tách lỗi đường dẫn, quyền và nội dung:

1. **Xác nhận file nguồn tồn tại.** Kiểm tra tên, kích thước và nội dung `jaeger.yaml` trên host hoặc key trong ConfigMap.
2. **Xác nhận mount được khai báo.** Kiểm tra source/target của Docker hoặc `volumes`/`volumeMounts` trong Pod template.
3. **Xác nhận đường dẫn target.** Đối chiếu đường dẫn trong command `--config` với file thực tế trong container.
4. **Xác nhận quyền đọc.** Kiểm tra UID/GID, mode file, quyền thư mục cha và securityContext.
5. **Xác nhận nội dung hợp lệ.** Đọc log khởi động để tìm lỗi YAML hoặc component không được hỗ trợ.
6. **Xác nhận Jaeger khởi tạo thành công.** Kiểm tra trạng thái container/Pod và log của receiver, exporter, storage, query extension.
7. **Kiểm tra luồng chức năng.** Gửi một trace thử qua OTLP và mở UI/query để xác nhận cấu hình được áp dụng.

| Dấu hiệu | Khu vực cần kiểm tra đầu tiên |
|---|---|
| `no such file` hoặc `config file not found` | Source path, target path, tên file và command |
| `permission denied` | UID/GID, mode, thư mục cha, fsGroup, ACL hoặc SELinux |
| YAML parse error | Cú pháp, thụt lề và kiểu dữ liệu |
| Unknown component/type | Component có trong bản Jaeger v2 image đang dùng hay không |
| Jaeger chạy nhưng không nhận OTLP | Receiver, protocol, port và Service mapping |
| Jaeger chạy nhưng UI không có trace | Exporter, storage backend, query extension và time range |
| Cập nhật ConfigMap không có tác dụng | subPath, chu kỳ projected volume và việc rollout/reload |

## 9. Thực hành local với Docker Compose

Giả sử thư mục dự án có cấu trúc:

```text
jaeger-local/
  compose.yaml
  .env
  jaeger.yaml
```

Thực hiện:

1. Tạo `jaeger.yaml` theo cấu hình local ở phần đầu bài.
2. Đặt một tag Jaeger v2 cụ thể trong `.env`.
3. Chạy `docker compose config` và xác nhận source `./jaeger.yaml` được phân giải đúng.
4. Chạy `docker compose up -d` rồi kiểm tra `docker compose ps`.
5. Xem log bằng `docker compose logs jaeger`; xác nhận không có lỗi đọc file hoặc khởi tạo component.
6. Kiểm tra file trong container và user đang chạy bằng `docker exec` nếu image có các tiện ích cần thiết.
7. Mở UI tại `http://127.0.0.1:16686` và gửi một trace thử đến OTLP endpoint đã publish.
8. Thử đổi cấu hình trong file nguồn, restart container và xác nhận hành vi mới. Không dùng việc file host đã đổi làm bằng chứng rằng tiến trình đã reload.

Khi hoàn tất bài thực hành, dừng stack nếu không còn dùng:

```bash
docker compose down
```

Lệnh trên dừng và xóa các container/network do Compose tạo; nó không xóa file cấu hình nguồn. Nếu stack dùng volume lưu dữ liệu, không thêm tùy chọn xóa volume trừ khi chủ đích loại bỏ dữ liệu thử nghiệm.

## 10. Nguyên tắc cần nhớ

- Jaeger đọc đường dẫn cấu hình bên trong container; đường dẫn host chỉ dùng làm source của volume.
- Mount phải khớp cả source, target và command `--config`.
- Mount read-only giúp bảo vệ cấu hình khỏi bị tiến trình sửa trong runtime.
- Quyền đọc phụ thuộc UID/GID, mode file và quyền đi qua thư mục cha; không mặc định tiến trình chạy bằng root.
- Docker bind mount chịu ảnh hưởng bởi quyền host, user namespace, Docker Desktop và đôi khi SELinux.
- Kubernetes ConfigMap dành cho cấu hình không bí mật; Secret dành cho credential/chứng chỉ nhạy cảm; dữ liệu trace cần backend hoặc volume phù hợp.
- Mount cả thư mục và mount qua `subPath` có hành vi cập nhật khác nhau. Jaeger cũng có thể cần restart để đọc lại cấu hình.
- File mount thành công chưa chứng minh YAML hợp lệ hoặc component đã khởi tạo; hãy đọc log và kiểm tra một trace thực tế.

Khi triển khai Jaeger v2 cục bộ, hãy xác nhận lần lượt file nguồn, volume, đường dẫn target, quyền đọc và nội dung cấu hình. Cách kiểm tra theo từng lớp giúp phân biệt lỗi Docker/Kubernetes với lỗi cấu hình Jaeger, đồng thời giữ file cấu hình được quản lý rõ ràng và chỉ đọc trong container.
