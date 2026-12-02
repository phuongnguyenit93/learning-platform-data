# Giới hạn kích thước, luân chuyển và theo dõi dung lượng log

## Bối cảnh và mục tiêu

Log giúp người vận hành hiểu ứng dụng đang làm gì, phát hiện lỗi và dựng lại diễn biến khi có sự cố. Container thường ghi log ra stdout và stderr để container runtime thu thập. Runtime hoặc nền tảng orchestration có thể lưu các dòng log vào file trên node, chuyển tiếp đến journald hoặc gửi đến hệ thống log tập trung.

Nếu log tăng liên tục mà không có giới hạn, file có thể chiếm hết filesystem của host hoặc node. Hậu quả không chỉ là mất khả năng ghi log: Docker daemon, kubelet, container runtime, database và workload khác cũng có thể không ghi được dữ liệu cần thiết. Node có thể rơi vào trạng thái thiếu dung lượng, Pod bị eviction hoặc dịch vụ ngừng hoạt động.

Quản lý log cần giải quyết đồng thời ba việc:

- **Giới hạn kích thước:** xác định một file hoặc một container được phép giữ bao nhiêu log cục bộ.
- **Luân chuyển (rotation):** đóng file hiện tại, mở file mới và giữ lại số lượng file theo chính sách.
- **Theo dõi dung lượng:** đo tốc độ tăng log, dung lượng còn trống, số inode, thời gian lưu và lượng log bị mất hoặc bị chặn.

Rotation không thay thế hệ thống log tập trung. Nó kiểm soát dung lượng cục bộ trên node; retention dài hạn, tìm kiếm và phân tích thường thuộc hệ thống lưu trữ log riêng.

Bài học thuộc chương **Quan sát trạng thái, log và dấu vết vận hành** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Phân biệt log stdout/stderr do runtime quản lý với file log do ứng dụng tự ghi.
- Hiểu logging driver và nơi log được lưu trên host.
- Cấu hình max-size, max-file và rotation cho Docker.
- Khai báo logging options theo từng service trong Compose.
- Phân biệt driver json-file, local, journald và remote logging.
- Hiểu tác động của blocking và non-blocking delivery.
- Đọc dung lượng log, dung lượng filesystem và số inode.
- Hiểu cơ chế rotation log container trong Kubernetes.
- Theo dõi ephemeral storage và nguy cơ node disk pressure.
- Thiết kế retention, tập trung log, cảnh báo và quy trình xử lý log tăng bất thường.

## Vòng đời log của container

### Ứng dụng ghi log ra stdout và stderr

Mô hình phổ biến trong container là ứng dụng ghi log ra hai luồng chuẩn:

- stdout cho thông tin vận hành hoặc kết quả xử lý theo quy ước của ứng dụng.
- stderr cho lỗi, cảnh báo hoặc thông tin chẩn đoán.

Container runtime thu thập các luồng này và chuyển cho logging driver. Driver quyết định log được lưu cục bộ, chuyển đến journald hay gửi đến hệ thống bên ngoài.

    Application
       |
       +---- stdout
       |
       +---- stderr
               |
               v
        Container runtime
               |
               v
          Logging driver
          /     |      \
         /      |       \
        v       v        v
     Local    Journald  Remote
     files              collector

Cách ghi stdout/stderr giúp runtime quản lý vòng đời log độc lập với filesystem bên trong container. Người vận hành có thể xem log bằng công cụ của runtime mà không cần đăng nhập vào container.

### File log bên trong container là trường hợp khác

Một số ứng dụng ghi trực tiếp vào file như /var/log/app/application.log. Khi đó, log nằm trong writable layer hoặc volume/bind mount tùy đường dẫn.

Docker logging driver không tự động rotate những file này. Nếu ứng dụng ghi file riêng, cần cấu hình rotation ở ứng dụng, logrotate hoặc hệ thống quản lý file log phù hợp. Nếu file nằm trong volume, dung lượng volume vẫn có thể tăng dù stdout/stderr đã được giới hạn.

Ưu tiên cấu hình ứng dụng ghi log ra stdout/stderr khi nền tảng chịu trách nhiệm thu thập log. Nếu bắt buộc ghi file, hãy quy định rõ:

- Thư mục và volume chứa log.
- Quy tắc rotate theo kích thước hoặc thời gian.
- Số file và thời gian lưu.
- Quyền đọc/ghi và user chạy ứng dụng.
- Cách agent thu thập file đã rotate.
- Cách dọn file cũ khi container được thay thế.

Không giả định rằng giới hạn log của Docker hoặc Kubernetes bao phủ mọi file được ứng dụng tạo bên trong container.

### Vì sao cần giới hạn cả file lẫn tổng dung lượng?

Một file log riêng lẻ có thể không quá lớn, nhưng nhiều container cùng ghi log vẫn có thể làm đầy node. Ví dụ, 40 container mỗi container giữ 5 file, mỗi file 20 MiB có thể cần khoảng 4.000 MiB trước khi tính metadata, file đang ghi, log khác và phần dự phòng.

Giới hạn theo container giúp ngăn một workload chiếm hết disk. Theo dõi tổng filesystem giúp phát hiện tổng lượng log từ nhiều workload đang vượt khả năng node.

Cần theo dõi cả byte và inode. Hàng triệu file nhỏ có thể làm cạn inode dù dung lượng byte còn nhiều.

## Logging driver trong Docker

### Kiểm tra driver đang dùng

Docker sử dụng logging driver để quản lý log stdout/stderr. Có thể xem driver mặc định của daemon:

    docker info --format '{{.LoggingDriver}}'

Để xem cấu hình log của một container cụ thể:

    docker inspect --format \
      'driver={{.HostConfig.LogConfig.Type}} options={{json .HostConfig.LogConfig.Config}}' \
      CONTAINER

Có thể xem đường dẫn log cục bộ nếu driver cung cấp:

    docker inspect --format '{{.LogPath}}' CONTAINER

Không phải logging driver nào cũng lưu log theo file thông thường. Với driver gửi log từ xa, LogPath có thể rỗng hoặc không đại diện cho nơi lưu dữ liệu cuối cùng.

Cấu hình daemon chỉ cho biết mặc định hoặc cấu hình hiện tại. Container đã được tạo có thể giữ driver và options riêng từ thời điểm tạo. Khi điều tra, hãy kiểm tra container cụ thể thay vì chỉ nhìn daemon default.

### json-file driver

json-file là driver phổ biến trong Docker Engine. Driver lưu từng bản ghi log dưới dạng JSON trong file trên host. Khi không cấu hình rotation, file có thể tiếp tục tăng và chiếm dung lượng.

Có thể cấu hình rotation ở cấp daemon trong daemon.json:

    {
      "log-driver": "json-file",
      "log-opts": {
        "max-size": "10m",
        "max-file": "5",
        "compress": "true"
      }
    }

Ý nghĩa:

- max-size: kích thước tối đa mục tiêu của một file trước khi rotate.
- max-file: số file log được giữ, gồm file hiện tại theo cách driver quản lý.
- compress: bật nén file đã rotate nếu phiên bản driver hỗ trợ.

Giá trị của log-opts trong daemon.json phải là chuỗi. Hãy kiểm tra tài liệu đúng phiên bản Docker Engine vì option hỗ trợ và hành vi có thể thay đổi.

Một cấu hình giới hạn cho mỗi container có thể được đặt trực tiếp khi tạo:

    docker run -d \
      --name api \
      --log-driver=json-file \
      --log-opt max-size=10m \
      --log-opt max-file=5 \
      my-api:1.0

Khi file đạt ngưỡng max-size, driver rotate theo chính sách và giữ số file giới hạn. Tổng dung lượng thực tế chỉ là ước lượng vì có metadata, file đang mở, thời điểm rotation và chi phí nén.

### local driver

Docker local logging driver được thiết kế để lưu log cục bộ với cơ chế rotation và nén nhằm giảm nguy cơ log chiếm hết disk. Driver này thường phù hợp cho nhiều môi trường đơn node khi không cần đọc trực tiếp định dạng JSON log file.

Có thể cấu hình:

    docker run -d \
      --name api \
      --log-driver=local \
      --log-opt max-size=20m \
      --log-opt max-file=5 \
      my-api:1.0

Local driver có mặc định riêng cho kích thước, số file và nén; các giá trị mặc định có thể phụ thuộc phiên bản. Nếu yêu cầu retention cụ thể, hãy khai báo rõ options và kiểm tra cấu hình đã áp dụng.

Ưu điểm của local driver là rotation được bật theo thiết kế và định dạng lưu trữ được tối ưu cho Docker. Một đánh đổi là file nội bộ không nên được đọc hoặc sửa trực tiếp bằng công cụ ngoài. Dùng docker logs để truy cập log khi driver và cấu hình hỗ trợ.

### journald và remote logging

Nếu dùng journald driver, log được chuyển cho systemd journal. Dung lượng và retention được quản lý bởi cấu hình journald, ví dụ giới hạn tổng dung lượng, kích thước file journal và thời gian lưu. Các option max-size/max-file của json-file không áp dụng cho journald.

Với remote driver như fluentd, syslog, gelf hoặc driver của nền tảng quan sát, dữ liệu được gửi đến đích bên ngoài. Khi đó cần quản lý:

- Dung lượng buffer phía container/daemon.
- Khả năng kết nối và độ sẵn sàng của collector.
- Retention ở hệ thống nhận log.
- Mã hóa đường truyền và xác thực.
- Hành vi khi collector chậm hoặc mất kết nối.
- Chính sách retry, drop và backpressure.

Rotation cục bộ không thể thay thế retention tại remote backend. Ngược lại, remote retention cũng không tự bảo đảm disk trên node không tăng nếu driver vẫn giữ buffer cục bộ hoặc ứng dụng ghi file riêng.

## Cấu hình rotation ở cấp Docker daemon

### Thiết lập mặc định cho container mới

Ví dụ daemon.json:

    {
      "log-driver": "local",
      "log-opts": {
        "max-size": "20m",
        "max-file": "5",
        "compress": "true"
      }
    }

Sau khi thay đổi cấu hình daemon, cần thực hiện quy trình áp dụng phù hợp với hệ điều hành và môi trường Docker. Việc restart daemon có thể ảnh hưởng workload; hãy lên lịch và kiểm tra tác động trước khi thực hiện trên host production.

Cấu hình logging driver mặc định chỉ được áp dụng cho container được tạo sau khi thay đổi. Container hiện có không tự đổi driver hoặc log options. Muốn áp dụng cho container cũ, cần recreate container với cấu hình mới.

### Xác minh sau khi đổi daemon config

Kiểm tra default:

    docker info --format '{{.LoggingDriver}}'

Tạo container thử nghiệm rồi inspect:

    docker inspect --format \
      '{{.HostConfig.LogConfig.Type}} {{json .HostConfig.LogConfig.Config}}' \
      api

Nếu container vẫn dùng driver cũ, có thể nó đã được tạo trước khi daemon config thay đổi hoặc Compose/service đang ghi đè cấu hình ở cấp container.

### Lưu ý về file cấu hình

Đường dẫn daemon.json phụ thuộc nền tảng và cách cài Docker. Trên Linux thường là /etc/docker/daemon.json; Docker Desktop quản lý cấu hình qua giao diện hoặc file cấu hình riêng. Không sao chép nguyên đường dẫn Linux sang Windows hoặc Docker Desktop mà không kiểm tra môi trường.

Nếu daemon.json chứa JSON không hợp lệ hoặc option logging không được hỗ trợ, daemon có thể không khởi động lại đúng cách. Kiểm tra cú pháp và tài liệu phiên bản trước khi áp dụng.

## Cấu hình rotation theo từng container và Compose

### Docker Compose

Có thể khai báo logging driver và options cho từng service:

    services:
      api:
        image: my-api:1.0
        logging:
          driver: "json-file"
          options:
            max-size: "10m"
            max-file: "5"
            compress: "true"

      worker:
        image: my-worker:1.0
        logging:
          driver: "local"
          options:
            max-size: "20m"
            max-file: "3"

Các giá trị options được viết dưới dạng chuỗi. Cấu hình theo service giúp workload có lượng log lớn dùng chính sách chặt hơn, trong khi service khác có thể dùng driver phù hợp với nhu cầu.

Nếu không khai báo logging cho service, Compose sử dụng mặc định của daemon. Cần xem cấu hình cuối cùng và inspect container thực tế để xác nhận.

### Kiểm tra cấu hình Compose

Xem mô hình:

    docker compose config

Sau khi tạo container, inspect logging config:

    docker compose ps -q api

Lấy container ID rồi chạy:

    docker inspect --format \
      '{{.HostConfig.LogConfig.Type}} {{json .HostConfig.LogConfig.Config}}' \
      CONTAINER_ID

docker compose config xác nhận YAML đã được parse và merge, còn docker inspect xác nhận cấu hình logging mà container thực tế được tạo với nó.

### Cập nhật cấu hình cho service đang chạy

Sửa logging options trong Compose file không làm container hiện tại tự thay đổi cấu hình log. Cần recreate service/container để áp dụng:

    docker compose up -d --force-recreate api

Lệnh này thay container của service theo mô hình mới. Trước khi thực hiện, hãy kiểm tra volume, dependency, downtime và khả năng rollback. Log cũ có thể vẫn còn trên host theo driver và vòng đời container; không giả định recreate tự xóa mọi file log cũ ngay lập tức.

## Blocking và non-blocking logging

### Blocking mode

Trong chế độ blocking, tiến trình ghi stdout/stderr có thể bị chặn khi logging driver hoặc đích nhận log không xử lý kịp. Điều này tạo backpressure: ứng dụng chậm lại vì việc ghi log phải chờ.

Blocking giúp tránh việc bỏ log trong một số tình huống, nhưng nếu collector bị treo hoặc mạng chậm, ứng dụng có thể bị ảnh hưởng latency hoặc throughput.

### Non-blocking mode

Docker hỗ trợ non-blocking delivery với buffer trong bộ nhớ:

    docker run -d \
      --name api \
      --log-opt mode=non-blocking \
      --log-opt max-buffer-size=4m \
      my-api:1.0

Khi driver/đích nhận không theo kịp, ứng dụng có thể tiếp tục ghi vào buffer. Khi buffer đầy, log mới có thể bị drop thay vì chặn tiến trình.

Đây là lựa chọn đánh đổi:

| Chế độ | Ưu điểm | Rủi ro |
|---|---|---|
| Blocking | Giảm nguy cơ mất log do buffer đầy | Có thể làm chậm ứng dụng khi logging backend chậm |
| Non-blocking | Giảm ảnh hưởng của logging backend lên ứng dụng | Có thể mất log khi buffer đầy |

Không có lựa chọn phù hợp cho mọi workload. Với log phục vụ audit hoặc yêu cầu lưu giữ chặt, cần thiết kế đường truyền và buffer phù hợp, theo dõi dropped logs. Với ứng dụng nhạy latency, non-blocking có thể phù hợp nếu chấp nhận và đo được lượng log bị drop.

Buffer non-blocking nằm trong bộ nhớ, không phải nơi lưu trữ bền vững. Nó không thay thế rotation hoặc remote retention.

## Ước tính dung lượng log

### Tính dung lượng theo tốc độ ghi

Một ước lượng cơ bản:

    Dung lượng log = tốc độ ghi trung bình x thời gian lưu

Ví dụ, một service ghi trung bình 2 MiB mỗi phút và giữ log cục bộ trong 6 giờ:

    2 MiB/phút x 60 phút/giờ x 6 giờ = 720 MiB

Nếu có 20 replica tương tự:

    720 MiB x 20 = 14.400 MiB

Đây là ước lượng trước khi tính compression, metadata, file đang mở và các loại log khác. Khi capacity planning, hãy dùng peak rate hoặc percentile cao thay vì chỉ dùng trung bình.

### Ước lượng theo rotation

Nếu một container dùng max-size 10 MiB và max-file 5, dung lượng log cục bộ mục tiêu có thể ước lượng khoảng 50 MiB cho container đó, chưa tính overhead và khác biệt của driver.

Với 100 container có cùng cấu hình:

    100 x 10 MiB x 5 = 5.000 MiB

Rotation theo từng container không đặt hard quota cho toàn host. Nếu số container tăng gấp đôi, tổng dung lượng log tối đa ước lượng cũng tăng tương ứng.

### Tính dung lượng dự phòng

Capacity plan nên dành phần dung lượng cho:

- File log hiện tại và file đang rotate.
- Log của container đã dừng nhưng chưa được dọn.
- Log daemon, kubelet và runtime.
- Writable layer, image và volume.
- Buffer hoặc spool của logging agent.
- File tạm trong quá trình nén hoặc chuyển log.
- Tăng trưởng bất thường khi ứng dụng gặp lỗi lặp.

Không sử dụng toàn bộ dung lượng filesystem làm ngân sách log. Cần giữ headroom để hệ điều hành và runtime hoạt động.

## Theo dõi dung lượng log trên Docker host

### Xác định đường dẫn log

Với driver lưu file cục bộ, có thể lấy đường dẫn qua inspect:

    docker inspect --format '{{.LogPath}}' CONTAINER

Trên Linux, có thể kiểm tra kích thước file bằng:

    sudo du -h /path/to/container-log

Đường dẫn thực tế phụ thuộc Docker root directory, storage driver, rootless mode và logging driver. Không giả định mọi host đều lưu ở cùng một thư mục.

### Kiểm tra filesystem và inode

Dùng:

    df -h
    df -i

df -h cho biết dung lượng byte còn lại. df -i cho biết inode còn lại. Nếu inode cạn, host có thể không tạo được file mới dù vẫn còn dung lượng byte.

Kiểm tra thư mục dữ liệu Docker ở cấp tổng quan:

    docker system df
    docker system df -v

Các lệnh này giúp xem dung lượng image, container, volume và build cache. Chúng không thay thế việc đo riêng log file của từng container hoặc dung lượng ở remote backend.

### Kiểm tra một container cụ thể

    docker inspect --format \
      'name={{.Name}} driver={{.HostConfig.LogConfig.Type}} log={{.LogPath}}' \
      CONTAINER

Sau đó đo file log nếu driver cung cấp LogPath. Lặp lại cho các container có lượng log cao để tìm workload chiếm dung lượng bất thường.

Có thể xem log gần đây mà không in toàn bộ file:

    docker logs --tail 200 --timestamps CONTAINER

Để theo dõi trực tiếp:

    docker logs --follow --tail 100 CONTAINER

Không dùng docker logs thay cho phép đo dung lượng. Một ứng dụng có thể tạo lượng log lớn trong thời gian ngắn dù chỉ đọc một phần log gần đây.

### Không chỉnh sửa file log do Docker quản lý

Không dùng truncate, rm hoặc editor để sửa trực tiếp file log do Docker logging driver quản lý khi container còn hoạt động. Việc sửa file bên dưới runtime có thể làm sai trạng thái file descriptor, rotation hoặc metadata của driver.

Để kiểm soát dung lượng, hãy cấu hình driver options, recreate container khi cần, hoặc dùng công cụ quản trị logging driver được hỗ trợ. Nếu dung lượng đã cạn, cần thực hiện quy trình khôi phục có kiểm soát theo tài liệu runtime và bảo đảm có bản sao log cần giữ trước khi dọn.

## Theo dõi log trong Kubernetes

### Log container và kubelet rotation

Trong Kubernetes, container runtime ghi log theo định dạng CRI trên node. Kubelet quản lý việc rotate log container theo cấu hình node.

Các thiết lập kubelet thường gặp:

- containerLogMaxSize: kích thước tối đa của một file log trước khi rotate.
- containerLogMaxFiles: số file log được giữ.
- containerLogMonitorInterval: chu kỳ kubelet kiểm tra log để rotate.

Giá trị mặc định thường được tài liệu Kubernetes mô tả là khoảng 10 MiB mỗi file và 5 file, nhưng cần xác nhận theo phiên bản, cấu hình kubelet và bản phân phối Kubernetes. Các tham số này được cấu hình ở node/kubelet, không phải thuộc tính tùy ý trong Pod spec.

Rotation của kubelet kiểm soát log container do runtime quản lý. File log do ứng dụng tự tạo trong volume hoặc writable layer cần chính sách riêng.

### Xem log bằng kubectl

Xem log container:

    kubectl logs POD_NAME -c CONTAINER_NAME

Theo dõi log:

    kubectl logs -f POD_NAME -c CONTAINER_NAME

Giới hạn số dòng gần nhất:

    kubectl logs --tail=200 POD_NAME -c CONTAINER_NAME

Xem log của instance trước khi container restart:

    kubectl logs --previous POD_NAME -c CONTAINER_NAME

--previous truy cập log của container instance trước đó nếu runtime còn giữ. Nó không phải giao diện để duyệt mọi file rotation cũ trên node.

Để lưu trữ và tìm kiếm log dài hạn, dùng node-level logging agent hoặc logging backend được cluster hỗ trợ. Agent thường đọc log file CRI trên node rồi chuyển đến hệ thống tập trung.

### Theo dõi ephemeral storage

Dung lượng local ephemeral storage của Pod có thể bao gồm writable layer, container logs và emptyDir. Nếu container ghi log quá nhiều, Pod có thể vượt ephemeral-storage limit hoặc góp phần làm node hết dung lượng.

Có thể khai báo request và limit:

    resources:
      requests:
        ephemeral-storage: "1Gi"
      limits:
        ephemeral-storage: "2Gi"

Request giúp scheduler tính toán tài nguyên ephemeral storage. Limit tạo ngưỡng cho lượng sử dụng mà kubelet theo dõi theo cơ chế hỗ trợ của node/runtime. Khi vượt limit hoặc node gặp disk pressure, kubelet có thể eviction Pod theo chính sách.

Kiểm tra:

    kubectl describe pod POD_NAME
    kubectl describe node NODE_NAME
    kubectl get events -A --sort-by=.lastTimestamp

Chú ý node condition DiskPressure, eviction event, Pod reason và thông tin ephemeral storage. Không kết luận Pod bị eviction chỉ vì log lớn nếu chưa đối chiếu event và trạng thái node.

## Thu thập log tập trung và retention

### Rotation cục bộ và retention tập trung

Rotation cục bộ giữ cho node không bị chiếm hết disk. Hệ thống log tập trung cung cấp tìm kiếm, phân quyền, retention dài hạn và phân tích trên nhiều node.

Một pipeline điển hình:

    Container stdout/stderr
             |
             v
       Runtime log files
             |
             v
       Node log agent
             |
             v
       Collector / queue
             |
             v
       Central log storage
             |
             v
       Search, alert, retention

Agent cần đọc log trước khi file cục bộ bị rotate hoặc xóa. Nếu agent chậm hơn tốc độ phát sinh log, có thể mất log cũ hoặc làm tăng buffer/spool. Theo dõi trạng thái agent, queue depth, retry và dropped records.

### Chọn retention theo nhu cầu

Retention nên dựa trên:

- Nhu cầu vận hành và thời gian điều tra sự cố.
- Yêu cầu audit hoặc quy định của tổ chức.
- Chi phí lưu trữ và truy vấn.
- Độ nhạy của dữ liệu.
- Mức độ quan trọng của service.
- Khả năng khôi phục và xuất log.

Không giữ log vô hạn. Log có thể chứa dữ liệu cá nhân, token hoặc thông tin nội bộ; thời gian lưu càng dài càng tăng phạm vi dữ liệu cần bảo vệ.

### Bảo vệ log

Cần kiểm soát:

- Không ghi password, access token, private key hoặc dữ liệu nhạy cảm không cần thiết.
- Mask hoặc redact thông tin nhận dạng trước khi gửi đi.
- Mã hóa đường truyền đến collector và kho lưu trữ.
- Phân quyền đọc log theo service, môi trường và vai trò.
- Ghi audit cho truy cập và export log quan trọng.
- Giới hạn quyền truy cập filesystem log trên node.
- Xóa log theo retention và chính sách dữ liệu.

Log là một nguồn dữ liệu có giá trị nhưng cũng có thể trở thành nơi rò rỉ bí mật.

## Cảnh báo dung lượng và tốc độ tăng log

### Các chỉ số cần theo dõi

Một dashboard log/storage nên có:

| Chỉ số | Ý nghĩa |
|---|---|
| Log bytes per container | Dung lượng log theo container |
| Log write rate | Tốc độ phát sinh log theo thời gian |
| Host filesystem free bytes | Dung lượng byte còn lại trên node |
| Filesystem free inodes | Số inode còn lại |
| Rotation count | Số lần rotate trong khoảng thời gian |
| Oldest retained log age | Tuổi của log cũ nhất còn được giữ |
| Dropped log records | Số bản ghi bị drop khi buffer hoặc backend không theo kịp |
| Logging queue depth | Mức backlog của agent/collector |
| Ephemeral storage usage | Mức dùng storage tạm của Pod/container |
| DiskPressure / eviction events | Tín hiệu node sắp hoặc đã thiếu dung lượng |

Đo theo cả container, node và backend. Một container có thể nằm trong giới hạn riêng nhưng tổng log của hàng trăm container vẫn làm đầy node.

### Đặt ngưỡng cảnh báo

Có thể đặt cảnh báo theo phần trăm dung lượng còn trống và tốc độ tăng:

- Cảnh báo sớm khi filesystem vượt ngưỡng sử dụng đã định.
- Cảnh báo khẩn khi dung lượng còn trống thấp hơn headroom vận hành.
- Cảnh báo khi log rate tăng nhiều lần so với baseline.
- Cảnh báo khi rotation diễn ra liên tục hoặc retention thực tế ngắn bất thường.
- Cảnh báo khi agent queue tăng hoặc dropped logs khác 0.
- Cảnh báo khi inode free giảm nhanh.

Không nên chỉ cảnh báo khi disk đã đầy. Cần đủ thời gian để xác định workload gây tăng log và xử lý trước khi runtime không thể ghi dữ liệu.

### Phân tích log tăng bất thường

Log rate tăng đột ngột có thể do:

- Error lặp trong vòng lặp retry.
- Health check thất bại liên tục.
- Debug logging bị bật trong production.
- Client gửi request lỗi với tần suất cao.
- Một dependency mất kết nối làm ứng dụng ghi stack trace liên tục.
- Log chứa payload quá lớn.
- Nhiều replica cùng ghi cùng một loại sự kiện.

Khắc phục gốc bằng cách giảm log lặp, sửa retry/backoff, điều chỉnh log level, sampling hoặc giới hạn payload. Chỉ tăng dung lượng rotation có thể trì hoãn sự cố nhưng không xử lý nguyên nhân.

## Quy trình xử lý khi log chiếm nhiều dung lượng

### Bước 1: Xác định filesystem đang đầy

    df -h
    df -i

Xác định mount point đầy là filesystem chứa Docker data, kubelet data, journald, volume ứng dụng hay root filesystem.

### Bước 2: Xác định nguồn log

Với Docker:

    docker ps -a
    docker inspect --format \
      '{{.Name}} {{.HostConfig.LogConfig.Type}} {{.LogPath}}' \
      CONTAINER

Với Kubernetes, xem node condition, Pod events và metrics ephemeral storage. Dùng log agent hoặc công cụ node-level được quản trị để xác định file CRI nào đang tăng.

### Bước 3: So sánh log rate

Đo kích thước tại hai thời điểm cách nhau một khoảng đã biết. Tốc độ tăng gần đúng:

    log rate = (size sau - size trước) / thời gian

So sánh với baseline của service. Một file tăng nhanh bất thường thường là dấu hiệu ứng dụng đang phát log lặp hoặc log payload lớn.

### Bước 4: Kiểm tra rotation policy

Xác nhận driver và options của container. Kiểm tra max-size, max-file, local driver hoặc cấu hình journald/remote backend tương ứng.

Nếu container được tạo trước khi daemon config thay đổi, hãy kiểm tra lại container-level config; nó có thể vẫn dùng options cũ.

### Bước 5: Giảm tốc độ phát sinh log

Nếu log đang tăng nhanh:

- Điều chỉnh log level về mức phù hợp.
- Sửa lỗi gây retry hoặc exception lặp.
- Tắt debug tạm thời sau khi thu thập đủ bằng chứng.
- Giới hạn payload và loại bỏ dữ liệu nhạy cảm.
- Dùng sampling cho loại sự kiện tần suất cao nếu chính sách cho phép.

Không tắt toàn bộ logging nếu vẫn cần bằng chứng vận hành hoặc audit.

### Bước 6: Khôi phục dung lượng có kiểm soát

Ưu tiên rotation policy và công cụ quản lý chính thức của driver. Nếu phải dọn dữ liệu cũ, xác định retention, backup và phạm vi file trước khi xóa. Không chỉnh sửa file đang được Docker quản lý trực tiếp.

Trong Kubernetes, xử lý theo chính sách node/kubelet và logging agent. Nếu node đã DiskPressure, giảm workload gây áp lực, mở rộng storage hoặc thực hiện biện pháp vận hành đã được phê duyệt.

### Bước 7: Xác minh sau khắc phục

Kiểm tra lại:

- Filesystem free bytes và inode.
- Log rate đã trở về baseline chưa.
- Rotation có tạo file mới và giữ đúng số lượng không.
- Agent queue và dropped records.
- Pod/container có restart hoặc eviction không.
- Backend có nhận log đầy đủ không.

Ghi nhận nguyên nhân và cập nhật capacity/alert policy để tránh lặp lại.

## Bài thực hành: giới hạn và theo dõi log Docker

Mục tiêu là tạo container thử nghiệm phát log, cấu hình rotation, quan sát file log và xác minh giới hạn được áp dụng.

### Bước 1: Chạy container phát log

    docker run -d \
      --name log-lab \
      alpine:3.20 \
      sh -c 'i=0; while true; do echo "log event $i"; i=$((i+1)); sleep 0.05; done'

Container tạo log đều đặn trên stdout. Đây chỉ là workload lab, không dùng để mô phỏng chính xác log rate của production.

### Bước 2: Quan sát log

    docker logs --tail 20 log-lab
    docker inspect --format '{{.HostConfig.LogConfig.Type}} {{.LogPath}}' log-lab

Ghi lại logging driver và đường dẫn log nếu driver cung cấp.

### Bước 3: Tạo container với rotation rõ ràng

Xóa container lab sau khi dừng:

    docker rm -f log-lab

Tạo lại với json-file rotation:

    docker run -d \
      --name log-lab \
      --log-driver=json-file \
      --log-opt max-size=1m \
      --log-opt max-file=3 \
      alpine:3.20 \
      sh -c 'i=0; while true; do echo "log event $i"; i=$((i+1)); sleep 0.01; done'

### Bước 4: Theo dõi kích thước và số file

Lấy log path:

    docker inspect --format '{{.LogPath}}' log-lab

Trên Linux host, dùng du và ls để quan sát file hiện tại và file đã rotate. Không mở hoặc sửa file log nội bộ bằng công cụ có thể làm thay đổi nội dung.

### Bước 5: Kiểm tra log vẫn đọc được

    docker logs --tail 50 log-lab

Xác nhận driver vẫn cung cấp log qua Docker CLI. Nếu dùng driver khác, khả năng đọc log qua docker logs phụ thuộc driver và cấu hình dual logging cache.

### Bước 6: Dừng lab và kiểm tra lại

    docker rm -f log-lab

Sau khi xóa container, log cục bộ có thể được dọn theo vòng đời container và driver. Không dùng lab để suy ra chính xác retention của production; hãy xác minh theo cấu hình và phiên bản runtime đang chạy.

### Bước 7: Thử cấu hình Compose

Tạo compose.yaml:

    services:
      log-lab:
        image: alpine:3.20
        command: sh -c 'i=0; while true; do echo "compose log $i"; i=$((i+1)); sleep 0.05; done'
        logging:
          driver: "json-file"
          options:
            max-size: "1m"
            max-file: "3"

Chạy:

    docker compose up -d
    docker compose ps
    docker compose logs --tail 20 log-lab

Kiểm tra cấu hình logging thực tế bằng docker inspect trên container được Compose tạo. Sau khi hoàn tất:

    docker compose down

## Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Docker tự động giới hạn mọi log | Driver và options quyết định rotation; json-file có thể tăng không giới hạn nếu không cấu hình |
| max-size giới hạn tổng log của host | Đây là giới hạn theo file/container; tổng host còn phụ thuộc số container và workload |
| max-file hoạt động độc lập với max-size | Với json-file, max-file cần max-size để rotation có ngưỡng |
| Đổi daemon.json làm container cũ đổi driver | Container hiện có thường giữ logging config khi được tạo; cần recreate để áp dụng |
| Docker rotation quản lý file /var/log bên trong ứng dụng | File do ứng dụng tự ghi cần rotation riêng |
| local, json-file và journald dùng cùng options | Mỗi driver có option và cơ chế retention riêng |
| Non-blocking không bao giờ mất log | Buffer đầy có thể khiến log mới bị drop |
| docker logs là kho lưu trữ dài hạn | Nó là giao diện đọc log runtime; retention dài hạn cần backend riêng |
| kubectl logs --previous xem mọi file rotation | Nó xem log instance container trước nếu runtime còn giữ |
| Rotation cục bộ thay thế logging agent | Rotation chỉ giới hạn local storage; agent/backend phục vụ tập trung và retention |
| Disk còn byte thì chắc chắn tạo file được | Inode có thể cạn trước dung lượng byte |
| Tăng max-file luôn là cách sửa log đầy disk | Cần xác định tốc độ log, tổng container và dung lượng filesystem |

## Ghi nhớ

Ứng dụng nên ghi log ra stdout/stderr để runtime thu thập. Docker logging driver quyết định cách lưu hoặc chuyển log. Với json-file, hãy đặt max-size và max-file; local driver có cơ chế rotation riêng; journald và remote driver cần quản lý retention ở hệ thống tương ứng. Thay đổi daemon default không tự cập nhật container đã tạo, nên cần inspect và recreate khi muốn áp dụng options mới.

Rotation giới hạn log cục bộ theo container, không đặt quota tổng cho host. Theo dõi dung lượng filesystem, inode, log rate, số lần rotate, queue và dropped records. Trong Kubernetes, kubelet rotate CRI container logs theo cấu hình node; container logs cũng góp phần vào ephemeral storage và có thể gây DiskPressure hoặc eviction.

Log tập trung cần retention, phân quyền và bảo vệ dữ liệu riêng. Khi dung lượng tăng bất thường, tìm container hoặc file gây tăng, kiểm tra driver/options, sửa nguyên nhân phát sinh log, khôi phục dung lượng có kiểm soát rồi xác minh rotation và collector. Không sửa trực tiếp file log do runtime quản lý và không xem rotation là thay thế cho observability tập trung.
