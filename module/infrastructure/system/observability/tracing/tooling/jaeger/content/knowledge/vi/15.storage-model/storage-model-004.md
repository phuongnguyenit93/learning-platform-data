# Badger: lưu trữ nhúng, volume và giới hạn triển khai một nút

Badger là cơ sở dữ liệu key-value nhúng được tích hợp trong Jaeger. Thay vì gửi trace đến một cụm Elasticsearch, OpenSearch hoặc Cassandra bên ngoài, Jaeger ghi dữ liệu vào các thư mục trên hệ thống tệp cục bộ. Cách triển khai này giảm số dịch vụ phải cài đặt và có thể đạt throughput tốt trên một máy, phù hợp với môi trường phát triển, thử nghiệm hoặc hệ thống có lưu lượng vừa phải.

Điểm quan trọng là Badger lưu dữ liệu bền vững trên đĩa nhưng vẫn gắn với một tiến trình và một nút lưu trữ. Nó không phải cơ sở dữ liệu phân tán và không tự nhân bản dữ liệu giữa các Pod. Muốn dữ liệu còn sau khi container hoặc Pod được tạo lại, cần mount thư mục Badger lên volume bền vững. Muốn tách Collector và Query thành nhiều tiến trình, cần thêm Remote Storage component làm điểm truy cập chung; nếu không, Badger chỉ có thể dùng trực tiếp trong all-in-one.

## 1. Badger là gì và Jaeger sử dụng nó như thế nào?

Badger là embedded persistent key-value database. Jaeger binary tích hợp backend này, vì vậy không cần một dịch vụ database riêng. Khi nhận span, Jaeger storage exporter ghi dữ liệu vào Badger; Jaeger Query đọc cùng backend để tìm trace và hiển thị trong UI.

Trong cấu hình Jaeger v2, Badger được khai báo dưới `extensions.jaeger_storage.backends`. Mỗi backend có một tên để các thành phần khác tham chiếu. Badger sử dụng hai thư mục dữ liệu:

- `directories.keys`: nơi lưu cấu trúc key/index của database.
- `directories.values`: nơi lưu value log chứa dữ liệu.

Hai thư mục này là một phần của cùng một database logic. Cần bảo vệ, backup và restore chúng như một bộ nhất quán. Không nên chỉ sao chép một trong hai thư mục rồi coi đó là bản backup đầy đủ.

Ví dụ cấu hình rút gọn:

```yaml
extensions:
  jaeger_storage:
    backends:
      badger_local:
        badger:
          directories:
            keys: /var/lib/jaeger/badger/keys
            values: /var/lib/jaeger/badger/values
          ephemeral: false
          ttl:
            spans: 48h

  jaeger_query:
    storage:
      traces: badger_local

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: badger_local

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Đây là cấu hình minh họa cho all-in-one. `badger_local` là tên backend được khai báo một lần rồi tham chiếu từ Query và storage exporter. `ephemeral: false` chọn chế độ lưu dữ liệu trong các thư mục đã cấu hình thay vì chỉ dùng vùng lưu tạm. `ttl.spans: 48h` đặt thời hạn lưu span theo cấu hình ví dụ; hãy chọn retention dựa trên dung lượng và nhu cầu điều tra thực tế.

Các khóa cấu hình và package backend phụ thuộc phiên bản Jaeger v2. Hãy đối chiếu sample config của đúng release đang chạy trước khi triển khai. Không sao chép cấu hình Jaeger v1 với biến môi trường hoặc command-line flags cũ vào Jaeger v2; v2 sử dụng file YAML theo mô hình OpenTelemetry Collector.

## 2. Vì sao Badger cần volume bền vững?

`ephemeral: false` chỉ yêu cầu Badger dùng thư mục lưu trữ đã cấu hình. Nó không tự biến filesystem của container thành persistent storage. Nếu thư mục nằm trong writable layer của container hoặc filesystem tạm của Pod, dữ liệu vẫn có thể mất khi container bị xóa hoặc Pod được tạo lại trên node khác.

Để dữ liệu tồn tại qua vòng đời container, mount một volume bền vững vào đường dẫn cha chứa cả `keys` và `values`:

```text
Jaeger process
    |
    +-- /var/lib/jaeger/badger/keys
    |
    +-- /var/lib/jaeger/badger/values
              |
              v
       Persistent volume
              |
              v
       Disk / block storage
```

Trong Docker, có thể dùng bind mount hoặc named volume. Trong Kubernetes, dùng PersistentVolumeClaim (PVC) và gắn vào Pod. Khi Pod được reschedule, volume phải được attach lại vào Pod mới tại đúng đường dẫn. Nếu dùng `emptyDir`, dữ liệu chỉ tồn tại trong vòng đời Pod và không đáp ứng mục tiêu persistence khi Pod bị xóa.

Một volume bền vững bảo vệ dữ liệu trước việc tạo lại container hoặc Pod trong phạm vi khả năng của storage platform. Nó không bảo vệ khỏi mọi sự cố như hỏng đĩa, xóa nhầm PVC, mất node cùng local disk, filesystem corruption hoặc thao tác xóa volume. Cần có backup và quy trình restore riêng.

## 3. Cấu hình Badger với Docker volume

Giả sử file cấu hình Jaeger đã khai báo Badger với hai thư mục bên dưới `/var/lib/jaeger/badger`. Có thể mount thư mục dữ liệu từ host vào container:

```bash
mkdir -p ./jaeger-data

docker run --rm --name jaeger \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  -v "$PWD/jaeger-data:/var/lib/jaeger/badger" \
  -v "$PWD/config.yaml:/etc/jaeger/config.yaml:ro" \
  jaegertracing/jaeger:2.23.0 \
  --config /etc/jaeger/config.yaml
```

Đường dẫn `./jaeger-data` nằm trên host; `/var/lib/jaeger/badger` là mount point trong container. Khi container bị xóa và tạo lại với cùng bind mount, dữ liệu Badger vẫn nằm trên host. Tag `2.23.0` là ví dụ; hãy pin image tag hoặc digest đã kiểm thử thay vì dùng `latest`.

Nếu chạy image với user không phải root, user đó phải có quyền đọc, ghi và tạo file trong thư mục mount. Các Jaeger container image hiện hành chạy bằng non-root user; tài liệu image Jaeger ghi nhận UID/GID `10001` cho trường hợp được mô tả. Kiểm tra user thực tế của image tag đang dùng và cấp ownership/quyền tương ứng trên host. Không giải quyết lỗi permission bằng cách chạy Jaeger lâu dài dưới quyền root.

Ví dụ kiểm tra thư mục trên Linux:

```bash
ls -ld ./jaeger-data
ls -ln ./jaeger-data
```

Nếu cần sửa ownership, thực hiện bằng tài khoản quản trị trên host theo chính sách của môi trường, sau đó xác minh Jaeger có thể tạo file trong cả hai thư mục `keys` và `values`. Không thay đổi quyền rộng như `chmod 777` trên volume dùng chung.

## 4. Triển khai Badger trên Kubernetes với một replica

Badger phù hợp với mô hình một Jaeger instance sở hữu database cục bộ. Trong Kubernetes, thường dùng StatefulSet với một replica và PVC riêng để giữ danh tính Pod cùng volume ổn định. Không tăng `replicas` của StatefulSet lên nhiều Pod cùng mount và mở chung một thư mục Badger.

Ví dụ PVC:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: jaeger-badger-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  storageClassName: fast-ssd
```

Ví dụ phần StatefulSet quan trọng:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: jaeger
spec:
  serviceName: jaeger
  replicas: 1
  selector:
    matchLabels:
      app: jaeger
  template:
    metadata:
      labels:
        app: jaeger
    spec:
      containers:
        - name: jaeger
          image: jaegertracing/jaeger:2.23.0
          args: ["--config", "/etc/jaeger/config.yaml"]
          volumeMounts:
            - name: badger-data
              mountPath: /var/lib/jaeger/badger
            - name: jaeger-config
              mountPath: /etc/jaeger
              readOnly: true
      volumes:
        - name: jaeger-config
          configMap:
            name: jaeger-config
  volumeClaimTemplates:
    - metadata:
        name: badger-data
      spec:
        accessModes: [ReadWriteOnce]
        storageClassName: fast-ssd
        resources:
          requests:
            storage: 20Gi
```

Đây là các phần cấu hình minh họa, cần ghép với ConfigMap, Service, probe, resource requests/limits và security context của môi trường. Nếu dùng `volumeClaimTemplates`, StatefulSet tạo PVC gắn với ordinal của Pod; không cần đồng thời khai báo một PVC tĩnh cùng tên `badger-data` như ví dụ độc lập phía trên. Chọn một cách cấp PVC phù hợp với quy trình vận hành.

`ReadWriteOnce` thường giới hạn volume được mount read-write trên một node tại một thời điểm; nó không phải cơ chế khóa database cho nhiều process. Mục tiêu vẫn là chỉ có một Jaeger process truy cập bộ dữ liệu Badger. Nếu Pod bị reschedule, storage class cần hỗ trợ detach/attach volume sang node mới. Với local PersistentVolume gắn cứng một node, cần chấp nhận rủi ro node failure và có kế hoạch phục hồi riêng.

### Không scale ngang bằng cách tăng replicas

Badger không đồng bộ dữ liệu giữa các Pod và không hỗ trợ nhiều Jaeger instance cùng truy cập một thư mục như một cluster database. Nếu tăng replicas, mỗi Pod có thể có volume và database riêng, khiến dữ liệu bị phân mảnh: Collector ghi vào volume của Pod này trong khi Query có thể đọc volume khác. Nếu nhiều process cố mở cùng database files, có thể gặp xung đột truy cập hoặc lỗi khóa.

Vì vậy, với Badger:

- Giữ một chủ sở hữu database và một replica Jaeger all-in-one.
- Không dùng load balancing giữa nhiều Pod Badger độc lập rồi kỳ vọng Search hợp nhất trace.
- Không gắn một thư mục Badger chung cho nhiều Pod để tạo HA.
- Nếu cần tách Collector và Query, dùng Remote Storage component như phần tiếp theo.
- Nếu cần mở rộng ngang và HA cho storage, chuyển sang backend phân tán như Elasticsearch/OpenSearch hoặc Cassandra theo yêu cầu hệ thống.

## 5. All-in-one và Remote Storage khi tách Collector/Query

Badger được nhúng trong tiến trình. Nếu bật Badger trực tiếp trong Collector, một tiến trình Query riêng không thể tự mở cùng backend cục bộ; điều ngược lại cũng đúng. Vì vậy, cấu hình Badger trực tiếp chỉ phù hợp với all-in-one, nơi Collector và Query cùng nằm trong một Jaeger process.

Nếu muốn giữ một backend Badger nhưng tách vai trò Collector và Query thành các tiến trình riêng, có thể triển khai **Jaeger Remote Storage**:

```text
Ứng dụng
   |
   v
Collector replicas
   |
   | Jaeger Remote Storage gRPC API
   v
jaeger-remote-storage (một chủ sở hữu Badger)
   |
   v
Badger trên persistent volume
   ^
   |
Query replicas
```

Remote Storage component triển khai Remote Storage gRPC API và proxy các thao tác vào backend Jaeger thông thường. Collector và Query kết nối đến dịch vụ này thay vì tự mở Badger directory. Cách này cho phép tách vai trò ở tầng ứng dụng nhưng storage vẫn là một backend single-node; Remote Storage service và Badger host vẫn là điểm cần bảo vệ về availability và throughput.

Remote Storage không biến Badger thành distributed database, không tự nhân bản dữ liệu và không loại bỏ giới hạn dung lượng/IO của một nút. Nếu Remote Storage service dừng, các thành phần phụ thuộc không thể truy cập storage cho đến khi dịch vụ được phục hồi. Cần quản lý volume, backup và giám sát cho tiến trình sở hữu Badger như một thành phần stateful riêng.

## 6. TTL và quản lý dung lượng đĩa

Badger có thể cấu hình TTL cho span. Ví dụ:

```yaml
badger:
  directories:
    keys: /var/lib/jaeger/badger/keys
    values: /var/lib/jaeger/badger/values
  ephemeral: false
  ttl:
    spans: 72h
```

`spans: 72h` đặt thời hạn lưu trace/span là 72 giờ theo cấu hình. Đây là ví dụ, không phải giá trị phù hợp cho mọi hệ thống. Chọn TTL dựa trên thời gian điều tra sự cố, lưu lượng span, dung lượng volume, yêu cầu tuân thủ và ngân sách lưu trữ.

TTL không có nghĩa dữ liệu hết hạn sẽ biến mất khỏi đĩa đúng tại giây cuối cùng của thời hạn. Việc dọn dẹp và thu hồi dung lượng có thể diễn ra theo chu kỳ bảo trì và cơ chế nội bộ của storage. Hãy quan sát dung lượng filesystem trong thời gian thực tế trước khi ước lượng dung lượng cần cấp.

Ước lượng ban đầu:

\[
\text{Dung lượng thô} \approx \text{bytes/span} \times \text{spans/second} \times \text{retention seconds}
\]

Ví dụ, nếu trung bình một span chiếm 1,5 KB, hệ thống nhận 200 span/giây và TTL là 72 giờ:

\[
1.5\text{ KB} \times 200 \times 72 \times 3600 \approx 77.8\text{ GB}
\]

Đây chỉ là ước lượng dung lượng dữ liệu thô. Dung lượng thực tế còn phụ thuộc index/key overhead, value log, compaction, metadata, trace shape, mức nén, dữ liệu hết hạn chưa được thu hồi và không gian dự phòng cho hoạt động ghi. Cần benchmark bằng trace thực tế, theo dõi tăng trưởng volume và giữ headroom an toàn.

### Theo dõi filesystem

Theo dõi tối thiểu:

- Dung lượng đã dùng và còn trống của volume.
- Tốc độ tăng dữ liệu theo giờ/ngày.
- IOPS, latency đọc/ghi và lỗi filesystem.
- Số lần Jaeger restart, OOMKilled hoặc không ghi được file.
- Log Badger về compaction, lock, corruption hoặc lỗi truy cập.
- Thời gian Query tìm trace và tình trạng lỗi khi volume gần đầy.

Nếu volume gần đầy, đừng xóa thủ công file trong `keys` hoặc `values` khi Jaeger đang chạy. Việc xóa một phần database files có thể làm hỏng cấu trúc lưu trữ. Hãy điều chỉnh TTL/dung lượng theo quy trình hỗ trợ, dừng tiến trình có kiểm soát khi cần thao tác ở cấp filesystem và có backup trước khi thay đổi.

## 7. Backup và restore Badger

Badger lưu dữ liệu trên filesystem, vì vậy backup cần bảo toàn nhất quán cả thư mục keys và values. Phương án đơn giản cho môi trường single-node là dừng Jaeger có kiểm soát, chờ tiến trình đóng database, sau đó snapshot hoặc sao chép toàn bộ thư mục dữ liệu. Không nên dùng `cp` để sao chép các file database đang được ghi mà không có cơ chế snapshot nhất quán đã được kiểm chứng.

Quy trình backup tham khảo:

1. Xác định chính xác volume và cả hai thư mục `keys`/`values`.
2. Ghi lại Jaeger version, cấu hình TTL và đường dẫn dữ liệu.
3. Dừng Jaeger hoặc Remote Storage owner bằng quy trình graceful shutdown.
4. Tạo filesystem/storage snapshot nhất quán hoặc sao chép toàn bộ thư mục khi database đã đóng.
5. Lưu bản backup ở vị trí độc lập với volume gốc, có quyền truy cập hạn chế.
6. Ghi checksum, thời điểm backup và thông tin phiên bản.
7. Định kỳ thử restore vào môi trường cô lập và tìm một số trace đã biết.

Với Kubernetes, có thể dùng CSI VolumeSnapshot nếu storage class hỗ trợ. Để tránh snapshot chứa trạng thái ghi dở, cách an toàn đơn giản là scale Jaeger/Remote Storage về 0 hoặc dừng tiến trình stateful trước khi tạo snapshot, sau đó xác nhận trạng thái dừng hoàn tất. Nếu nền tảng có cơ chế application-consistent snapshot được Jaeger/Badger hỗ trợ và đã kiểm chứng, có thể dùng theo quy trình đó.

### Restore

1. Tạo volume mới hoặc phục hồi snapshot vào volume riêng.
2. Đảm bảo cả thư mục keys và values được phục hồi cùng một snapshot.
3. Kiểm tra ownership và quyền truy cập của user chạy Jaeger.
4. Gắn volume vào đúng đường dẫn đã khai báo trong YAML.
5. Khởi động cùng Jaeger version hoặc theo lộ trình nâng cấp tương thích đã kiểm chứng.
6. Kiểm tra log storage, mở Jaeger UI và tìm các trace có ID đã ghi nhận trước backup.
7. Chỉ chuyển traffic trở lại sau khi xác nhận Query đọc được dữ liệu và ingestion hoạt động.

Không phục hồi dữ liệu vào một Badger directory đang được tiến trình khác mở. Không ghép `keys` từ backup này với `values` từ backup khác. Backup filesystem không tự thực hiện chuyển đổi schema giữa các phiên bản Jaeger; khi nâng cấp, đọc release notes và làm theo hướng dẫn migration nếu có thay đổi storage schema.

## 8. Quyền filesystem và chạy non-root

Lỗi `permission denied` là một vấn đề thường gặp khi Jaeger chạy bằng user non-root nhưng volume được tạo với ownership khác. Có thể tiến trình đọc được file cấu hình nhưng không tạo được file Badger trong thư mục dữ liệu.

Kiểm tra:

- UID/GID thực tế của container image.
- Ownership và mode của mount point trên host hoặc PVC.
- Quyền ghi trên cả thư mục keys và values, bao gồm quyền traverse trên các thư mục cha.
- `securityContext.runAsUser`, `runAsGroup` và `fsGroup` trong Kubernetes.
- CSI driver có áp dụng ownership/permission thay đổi theo `fsGroup` hay không.

Nếu cần, dùng init container có quyền phù hợp để tạo thư mục và đổi ownership trước khi khởi động Jaeger. Sau đó chạy tiến trình chính bằng non-root user. Cách triển khai init container phải tuân theo chính sách bảo mật cluster; không cấp quyền root cho Jaeger process chỉ để né lỗi mount.

Ví dụ kiểm tra trong Pod:

```bash
id
ls -ld /var/lib/jaeger/badger
ls -ld /var/lib/jaeger/badger/keys
ls -ld /var/lib/jaeger/badger/values
```

Nếu user hiện tại không thể tạo file ở cả hai thư mục, Jaeger có thể thất bại khi khởi tạo storage hoặc khi ghi trace. Sửa ownership ở volume, sau đó khởi động lại và kiểm tra log.

## 9. Các giới hạn vận hành của Badger

Badger đơn giản và có thể đạt throughput cao trên một node, nhưng giới hạn single-node cần được xem là một ràng buộc kiến trúc:

| Giới hạn | Tác động | Cách ứng phó |
|---|---|---|
| Không scale ngang storage | Một node phải phục vụ toàn bộ ghi/đọc và dung lượng dữ liệu | Giới hạn tải và retention; chuyển sang Elasticsearch/OpenSearch/Cassandra khi cần mở rộng |
| Không có replication cluster tích hợp | Mất node hoặc volume có thể làm Jaeger ngừng phục vụ | Dùng persistent disk, backup, snapshot và kế hoạch phục hồi |
| Collector và Query không chia sẻ trực tiếp cùng Badger process-local backend | Tách hai role mà không có remote storage sẽ không hoạt động như mong muốn | Dùng all-in-one hoặc Remote Storage component |
| Disk I/O trở thành nút cổ chai | Ghi span và truy vấn có thể chậm khi đĩa bận | Chọn storage nhanh, theo dõi IOPS/latency và benchmark |
| Volume có giới hạn dung lượng | Hết đĩa có thể làm ingestion thất bại | Đặt TTL, capacity alert và headroom |
| Một tiến trình sở hữu database | Bảo trì/restart có thể làm gián đoạn truy vấn và ingestion | Lên lịch maintenance, graceful shutdown và restore test |
| Dữ liệu cục bộ gắn với volume | Chuyển node phụ thuộc khả năng attach volume và storage class | Dùng block storage hỗ trợ reattach hoặc có quy trình khôi phục từ backup |

All-in-one với Badger có thể dùng trong production ở quy mô dữ liệu vừa phải, nhưng không phù hợp khi cần nhiều replica storage, HA ở tầng database hoặc dung lượng tăng ngang. Nếu cần scale độc lập Collector và Query, cân nhắc Remote Storage hoặc chuyển sang distributed backend. Nếu mục tiêu là chịu lỗi node và duy trì truy vấn liên tục, Badger đơn lẻ không đáp ứng yêu cầu đó.

## 10. Khi nào nên chọn Badger và khi nào nên chọn backend phân tán?

| Tiêu chí | Badger | Elasticsearch/OpenSearch/Cassandra |
|---|---|---|
| Độ phức tạp ban đầu | Thấp, không cần dịch vụ database riêng | Cao hơn, cần triển khai và vận hành cluster hoặc dịch vụ managed |
| Vị trí dữ liệu | Filesystem cục bộ/volume gắn với node | Backend bên ngoài, có thể triển khai phân tán |
| Scale ngang | Không | Có, tùy backend và cấu hình cluster |
| HA storage | Không có replication cluster tích hợp | Có thể thiết kế replication và failover theo backend |
| Phù hợp | Local, staging nhỏ, demo, production modest single-node | Hệ thống cần mở rộng, nhiều replica, lưu lượng hoặc retention lớn |
| Backup | Snapshot/copy nhất quán của local database files | Snapshot/export theo cơ chế của database cluster |

Chọn Badger khi ưu tiên sự đơn giản, dữ liệu có giới hạn, một node đủ sức xử lý tải và chấp nhận thời gian gián đoạn khi bảo trì hoặc phục hồi. Chọn backend phân tán khi cần tách vai trò, tăng năng lực lưu trữ ngang, chịu lỗi node hoặc phục vụ nhiều Query/Collector replica.

## 11. Chẩn đoán sự cố Badger

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Jaeger khởi động nhưng trace biến mất sau khi tạo lại container | Dữ liệu nằm trong writable layer hoặc `ephemeral` đang bật | Xác nhận `ephemeral: false`, đường dẫn Badger và volume mount thực tế |
| Lỗi `permission denied` | UID/GID tiến trình không có quyền ghi volume | Kiểm tra `id`, ownership, mode và security context; sửa quyền cho đúng user |
| Jaeger không mở được Badger directory | Đường dẫn sai, mount thiếu hoặc volume chưa attach | Kiểm tra mount point và log khởi động |
| Collector nhận trace nhưng Query không tìm thấy | Collector và Query dùng Badger ở hai tiến trình riêng, hoặc backend name không khớp | Dùng all-in-one hoặc Remote Storage; kiểm tra tên backend và cấu hình Query |
| Dữ liệu bị phân mảnh giữa các Pod | Nhiều replica dùng các volume Badger độc lập | Giữ một owner; không scale ngang bằng nhiều Badger local |
| Volume nhanh đầy | TTL dài, lưu lượng tăng, kích thước span lớn hoặc dữ liệu hết hạn chưa được thu hồi | Theo dõi tăng trưởng, kiểm tra TTL, dung lượng thực tế và kế hoạch mở rộng backend |
| Ghi trace chậm | Disk I/O thấp, volume bị throttling hoặc storage quá tải | Kiểm tra IOPS/latency, node disk pressure và throughput ingestion |
| Database không mở sau restore | Backup không nhất quán, thiếu một thư mục hoặc quyền sai | Phục hồi cả keys/values từ cùng snapshot, kiểm tra ownership và log |
| Pod mới không attach được PVC | Storage class, zone hoặc node affinity không phù hợp | Kiểm tra PVC/PV events, khả năng attach và topology của storage |

Khi điều tra, giữ nguyên thư mục dữ liệu gốc cho đến khi xác định được nguyên nhân và có backup. Không xóa file database thủ công để giải phóng dung lượng hoặc xử lý lỗi mở database. Nếu nghi ngờ corruption, dừng tiến trình có kiểm soát, snapshot volume và thực hiện khôi phục trên bản sao trong môi trường cô lập.

## 12. Bài thực hành: chạy Jaeger v2 với Badger trên PVC

Thực hiện trong môi trường Kubernetes thử nghiệm:

1. Tạo PVC dung lượng phù hợp và xác nhận trạng thái `Bound`.
2. Tạo ConfigMap chứa Jaeger v2 YAML, cấu hình Badger với `ephemeral: false`, hai thư mục keys/values dưới `/var/lib/jaeger/badger` và TTL phù hợp.
3. Triển khai StatefulSet một replica, mount PVC vào `/var/lib/jaeger/badger` và mount ConfigMap read-only.
4. Xác nhận user Jaeger có quyền ghi vào hai thư mục dữ liệu.
5. Gửi trace qua OTLP/gRPC hoặc OTLP/HTTP đến Jaeger và tìm trace trong UI.
6. Ghi lại một Trace ID để xác minh sau restart.
7. Thực hiện rollout hoặc xóa Pod theo cách có kiểm soát, giữ PVC và đợi Pod mới mount lại volume.
8. Tìm lại Trace ID đã ghi; xác nhận dữ liệu còn sau khi Pod được tạo lại.
9. Kiểm tra dung lượng PVC, log Badger và thời gian truy vấn.
10. Thử backup bằng snapshot theo quy trình dừng tiến trình, restore vào volume riêng và xác minh trace trên bản phục hồi.

Kết quả đạt yêu cầu khi trace tồn tại sau khi Pod được tạo lại nhờ PVC, Jaeger Query đọc được dữ liệu từ cùng Badger backend, volume có quyền đúng và triển khai chỉ có một process sở hữu database. Bài thực hành không chứng minh HA hoặc scale ngang; các yêu cầu đó cần backend phân tán.

## 13. Checklist trước khi đưa Badger vào vận hành

- [ ] Phiên bản Jaeger v2 hỗ trợ Badger và cấu hình đã đối chiếu sample của đúng release.
- [ ] `ephemeral: false` được đặt khi cần lưu dữ liệu bền vững.
- [ ] `directories.keys` và `directories.values` nằm dưới volume bền vững.
- [ ] Storage exporter và Query tham chiếu cùng tên backend.
- [ ] Chỉ một tiến trình sở hữu Badger directory; dùng all-in-one hoặc Remote Storage đúng cách.
- [ ] Kubernetes chỉ triển khai một Badger owner và PVC có khả năng reattach theo kế hoạch.
- [ ] UID/GID và quyền ghi của container phù hợp với volume.
- [ ] TTL, dung lượng, tốc độ tăng dữ liệu và headroom đã được tính toán.
- [ ] Có cảnh báo dung lượng, disk latency và lỗi storage.
- [ ] Có backup nhất quán cho cả keys và values, được lưu độc lập.
- [ ] Đã thử restore và xác minh trace bằng Trace ID đã biết.
- [ ] Đã đánh giá giới hạn single-node và kế hoạch chuyển backend khi cần scale/HA.

Badger là lựa chọn lưu trữ nhúng gọn nhẹ cho Jaeger v2 khi một nút có thể đáp ứng tải và dung lượng. Muốn dữ liệu tồn tại qua vòng đời container, phải dùng volume bền vững, đặt `ephemeral: false` và bảo đảm quyền filesystem chính xác. Cần giữ một chủ sở hữu database, cấu hình TTL, backup/restore nhất quán và theo dõi disk. Khi cần nhiều replica storage hoặc HA thực sự, hãy chuyển sang backend phân tán thay vì nhân bản các Pod Badger độc lập.

## Tài liệu tham khảo

- [Jaeger v2 - Badger storage](https://www.jaegertracing.io/docs/2.23/storage/badger/)
- [Jaeger v2 - Storage backends](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger v2 - Remote Storage component](https://www.jaegertracing.io/docs/2.23/operations/tools/)
- [Jaeger v2 - Badger file permissions as non-root service](https://github.com/jaegertracing/jaeger/blob/v2.23.0/internal/storage/v1/badger/docs/storage-file-non-root-permission.md)
