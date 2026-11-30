# Sử dụng Unix Domain Socket và nhận diện nguồn gửi khi được hỗ trợ

Trong hệ thống container, ứng dụng có thể gửi được custom metric nhưng metric vẫn thiếu thông tin về workload đã tạo ra nó. Một đường truyền hoạt động và một danh tính nguồn gửi đúng là hai kết quả cần kiểm tra riêng. Bài này hướng dẫn gửi DogStatsD qua Unix Domain Socket, sau đó xác minh khả năng bổ sung tag từ container hoặc pod.

Sau bài học, bạn có thể chọn UDS cho một mô hình triển khai phù hợp, cấu hình hai đầu socket, kiểm tra lỗi quyền và mount, đồng thời giải thích vì sao đổi từ UDP sang UDS chưa đủ để nhận diện đúng nguồn gửi. Các ví dụ dùng môi trường Linux thử nghiệm và tên metric bắt đầu bằng `learning.uds.`.

## 1. UDS nằm ở đâu trong luồng dữ liệu?

DogStatsD là thành phần nhận metric của Agent. Client trong ứng dụng tạo bản tin; DogStatsD nhận, xử lý và chuyển dữ liệu qua luồng gửi của Agent đến Datadog. UDS thay đổi đoạn truyền từ ứng dụng tới Agent, còn dashboard và monitor vẫn truy vấn metric đã vào nền tảng.

```mermaid
flowchart LR
    A["Ứng dụng: tạo metric và tag nghiệp vụ"] --> B["DogStatsD client"]
    B -->|"Datagram qua socket cục bộ"| C["DogStatsD trong Agent"]
    M["Metadata container hoặc pod"] -->|"Bổ sung tag khi nhận diện được nguồn"| C
    C --> D["Luồng gửi của Agent"]
    D --> E["Datadog: truy vấn, dashboard, monitor"]
```

UDS dùng một đường dẫn socket trên máy thay cho cặp IP và port. DogStatsD hỗ trợ UDS từ Agent 6; đường truyền này cục bộ trên host và không được hỗ trợ trên Windows. Vì vậy, ứng dụng trên node A không thể dùng socket nằm riêng trên node B. [DogStatsD qua Unix Domain Socket](https://docs.datadoghq.com/extend/dogstatsd/unix_socket/).

Ví dụ, hai container có thể cùng nhìn thấy một thư mục được mount từ host:

```text
Host Linux
└── /var/run/datadog/
    └── dsd.socket
         ↑ Agent tạo và lắng nghe
         ↑ ứng dụng gửi bản tin
```

Đây không phải tệp để ứng dụng mở rồi ghi các dòng bằng thao tác ghi file thông thường. Client phải sử dụng kiểu socket được DogStatsD hỗ trợ. Trong bài này, đó là UDS dạng datagram; không đổi sang stream chỉ vì cả hai cùng có một đường dẫn.

## 2. Chọn đường truyền theo mô hình triển khai

| Câu hỏi triển khai | UDS phù hợp khi | Điều phải xác minh |
|---|---|---|
| Ứng dụng chạy trực tiếp trên Linux host | Có Agent cục bộ và truy cập được socket | Đúng đường dẫn, quyền của tài khoản chạy ứng dụng |
| Agent và ứng dụng ở hai container | Cùng host và cùng mount thư mục socket | Hai đường dẫn trong container cùng trỏ đến một thư mục host |
| Kubernetes dùng Agent trên mỗi node | Pod ứng dụng truy cập socket của node đang chạy | Agent có mặt trên node, chính sách cho phép volume cần dùng |
| Agent chạy sidecar | Các container chia sẻ được volume socket | Cách chia sẻ volume và phương án nhận diện nguồn của môi trường đó |
| Ứng dụng cần gửi tới Agent trên máy khác | Cần một giải pháp truyền qua mạng | Không dùng một đường dẫn socket cục bộ để thay thế kết nối liên máy |
| Nền tảng hạn chế namespace hoặc host volume | Chỉ chọn sau khi kiểm tra khả năng được hỗ trợ | Không sao chép cấu hình của host Linux sang serverless một cách máy móc |

Khi đánh giá lựa chọn, ghi lại cả đường truyền và cách gắn danh tính. Chẳng hạn: “UDS đến Agent cùng node, tag `env` và `service` do ứng dụng gửi, tag Kubernetes do origin detection bổ sung”. Mô tả này giúp người vận hành biết cần tìm bằng chứng ở đâu nếu metric thiếu tag.

UDS có thể giảm chi phí xử lý truyền cục bộ và cung cấp thông tin lỗi gửi tốt hơn UDP. Điều đó không biến metric thành một giao dịch có xác nhận lưu thành công trên Datadog. Không dùng việc hàm gửi trả về thành công làm bằng chứng duy nhất cho toàn bộ luồng.

## 3. Cấu hình Agent trên Linux host

Giả sử Agent đã được cài, kết nối đúng organization và có quyền quản trị cấu hình trong môi trường lab. Trước tiên, kiểm tra cấu hình đang có; một số phương thức cài đặt đã bật sẵn socket. Không thêm hai khóa trùng nhau vào cùng file.

Đoạn cấu hình mục tiêu trong `datadog.yaml`:

```yaml
use_dogstatsd: true
dogstatsd_socket: /var/run/datadog/dsd.socket
```

Thư mục cha phải tồn tại và cho phép tài khoản dịch vụ Agent tạo socket. Sau khi thay đổi cấu hình, khởi động lại Agent theo cơ chế quản lý dịch vụ của bản cài đặt. Agent tạo endpoint socket; không tạo một file thường tên `dsd.socket` để thay thế.

Các khóa `dogstatsd_socket` và `dogstatsd_origin_detection` thuộc cấu hình DogStatsD. Một khóa socket khác, `dogstatsd_stream_socket`, dành cho stream và không phải endpoint được các ví dụ datagram của bài này sử dụng. [Cấu hình mẫu Agent trên Linux](https://github.com/DataDog/datadog-agent/blob/main/pkg/config/example/datadog-agent_linux.yaml.example).

Trên Linux có công cụ GNU, có thể kiểm tra loại đối tượng và quyền bằng:

```bash
stat -c '%F %A %U:%G %n' /var/run/datadog
stat -c '%F %A %U:%G %n' /var/run/datadog/dsd.socket
sudo datadog-agent status
```

Cần nhìn từ tài khoản thực sự chạy ứng dụng, không chỉ từ tài khoản quản trị. Agent có thể tạo được socket nhưng ứng dụng vẫn không có quyền đi qua thư mục cha hoặc gửi tới socket. Với container, tiếp tục kiểm tra UID/GID và chính sách bảo mật của runtime.

Không dùng `chmod 777` như một bước cấu hình mặc định. Xác định nhóm hoặc cơ chế cấp quyền thích hợp, giữ thay đổi đó trong cấu hình triển khai và kiểm tra lại sau khi Agent khởi động lại. Quyền trên một socket tạm thời có thể khác với quyền sẽ được áp dụng khi endpoint được tạo lại.

## 4. Gửi một metric bằng Go client

Ví dụ dưới đây dùng module `github.com/DataDog/datadog-go/v5/statsd`. Dự án cần khai báo một phiên bản thư viện đã được đội vận hành chấp thuận. Đường dẫn trong địa chỉ là đường dẫn **nhìn từ tiến trình ứng dụng**.

```go
package main

import (
    "log"

    "github.com/DataDog/datadog-go/v5/statsd"
)

func main() {
    client, err := statsd.New("unix:///var/run/datadog/dsd.socket")
    if err != nil {
        log.Printf("Không khởi tạo được DogStatsD client: %v", err)
        return
    }
    defer client.Close()

    tags := []string{
        "env:lab",
        "service:checkout-worker",
        "version:uds-demo-1",
        "transport_test:socket",
    }

    if err := client.Gauge("learning.uds.queue_depth", 7, tags, 1); err != nil {
        log.Printf("Không gửi được gauge thử nghiệm: %v", err)
    }

    if err := client.Flush(); err != nil {
        log.Printf("Không flush được dữ liệu thử nghiệm: %v", err)
    }
}
```

Go client hỗ trợ địa chỉ `unix:///...`. Khi khởi tạo với địa chỉ rỗng, client có thể lấy endpoint từ `DD_DOGSTATSD_URL`; cách này thuận tiện khi cùng một image ứng dụng được triển khai ở nhiều nơi. [Hướng dẫn Go client](https://github.com/DataDog/datadog-go/blob/master/README.md).

Ví dụ dùng địa chỉ tường minh để dễ nhìn thấy endpoint. Nếu chuyển sang đọc biến môi trường, chọn một nguồn cấu hình rõ ràng; tránh vừa hardcode địa chỉ vừa mong biến môi trường ghi đè nó. Cũng không mặc định mọi thư viện ngôn ngữ đều dùng cùng tên biến hoặc cùng quy tắc ưu tiên.

`Gauge` và `Flush` có thể trả lỗi; `Flush` đẩy dữ liệu đang chờ trong client. Nó không xác nhận Datadog đã lưu hoặc lập chỉ mục metric. Trong dịch vụ chạy dài, tái sử dụng client và quản lý việc đóng client trong vòng đời ứng dụng thay vì tạo một client mới cho từng request. [Giao diện Go client](https://github.com/DataDog/datadog-go/blob/master/statsd/statsd.go).

Trong chương trình thử nghiệm ngắn, flush giúp tách vấn đề “tiến trình thoát quá sớm” khỏi vấn đề socket. Trong đường xử lý request thật, không thêm flush đồng bộ sau từng metric; việc đó có thể đưa công việc thu thập vào đường xử lý có yêu cầu độ trễ thấp.

## 5. Chia sẻ thư mục socket trong Docker

Xem bảng sau như hợp đồng giữa hai container:

| Thành phần | Giá trị mẫu | Vai trò |
|---|---|---|
| Agent: biến môi trường | `DD_DOGSTATSD_SOCKET=/var/run/datadog/dsd.socket` | Endpoint Agent lắng nghe trong container Agent |
| Agent: volume | Host `/var/run/datadog` đến container `/var/run/datadog`, đọc ghi | Tạo và thay thế socket |
| Ứng dụng: volume | Cùng thư mục host đến `/var/run/datadog`, chỉ đọc theo mô hình được hỗ trợ | Nhìn thấy endpoint mà không quản lý file của Agent |
| Client Go nếu đọc biến môi trường | `DD_DOGSTATSD_URL=unix:///var/run/datadog/dsd.socket` | Chọn endpoint bên trong container ứng dụng |

Phải mount **thư mục cha**, thay vì chỉ bind mount file socket. Agent có thể thay socket khi khởi động lại; mount thư mục giúp ứng dụng nhìn thấy endpoint mới. [Thiết lập UDS cho Docker](https://docs.datadoghq.com/extend/dogstatsd/unix_socket/#setup).

Một lỗi dễ bỏ sót là mount `/var/run/datadog` của host vào `/sockets` trong ứng dụng nhưng vẫn cấu hình client gửi đến `/var/run/datadog/dsd.socket`. Hai container không bắt buộc dùng cùng đường dẫn nội bộ; nếu dùng khác nhau, địa chỉ của client phải tương ứng với đường dẫn của chính nó.

Một volume gắn ở chế độ chỉ đọc không tự chứng minh ứng dụng có quyền gửi. Vẫn cần quyền trên socket và thư mục, cùng các điều kiện của hệ điều hành và runtime. Kiểm tra trong container ứng dụng bằng đúng tài khoản chạy chương trình; việc host nhìn thấy socket chưa đủ.

Khi socket đã hoạt động, thử khởi động lại Agent trong lab và gửi lại metric từ ứng dụng vẫn đang chạy. Quan sát cả lỗi client, thời gian phục hồi và dữ liệu phía Datadog. Bài thử này phát hiện cách mount sai hoặc thư viện cũ xử lý endpoint được tạo lại không phù hợp.

## 6. Kubernetes: socket phải thuộc đúng node

Với Agent dạng DaemonSet, Pod ứng dụng cần dùng Agent trên node mà Pod đang chạy. Một Kubernetes Service cân bằng tải không thay thế điều kiện chia sẻ socket cục bộ.

Ví dụ đoạn values dành cho Datadog Helm chart có hỗ trợ các khóa sau:

```yaml
datadog:
  useHostPID: true
  dogstatsd:
    useSocketVolume: true
    socketPath: /var/run/datadog/dsd.socket
    hostSocketPath: /var/run/datadog
    originDetection: true
    tagCardinality: low
```

Đây là phần bổ sung vào bản cấu hình Agent đã có, không phải bộ cài đặt hoàn chỉnh. Xác minh các khóa theo phiên bản chart đang dùng. Chart hiện hành dùng `datadog.useHostPID`; khóa `datadog.dogstatsd.useHostPID` cũ được đánh dấu deprecated. [Values chính thức của Datadog Helm chart](https://github.com/DataDog/helm-charts/blob/main/charts/datadog/values.yaml).

Ví dụ phần Pod template của workload để ứng dụng nhìn thấy thư mục host:

```yaml
spec:
  template:
    spec:
      containers:
        - name: checkout-worker
          image: registry.example.com/checkout-worker:uds-demo-1
          env:
            - name: DD_DOGSTATSD_URL
              value: unix:///var/run/datadog/dsd.socket
          volumeMounts:
            - name: dogstatsd-socket
              mountPath: /var/run/datadog
              readOnly: true
      volumes:
        - name: dogstatsd-socket
          hostPath:
            path: /var/run/datadog
            type: Directory
```

Thay image mẫu bằng image có chương trình và client phù hợp. Đoạn này giả định thư mục đã được Agent tạo trên node và client thật sự đọc `DD_DOGSTATSD_URL`. Ví dụ Go ở mục trước dùng địa chỉ tường minh nên không cần biến môi trường này.

Không đặt `hostPID: true` lên mọi workload ứng dụng để xử lý việc nhận diện. Trong cơ chế dựa vào tiến trình của Agent, quyền nhìn namespace tiến trình thuộc phía Agent. Nếu chính sách cluster không cho phép cách triển khai đó, chọn cơ chế được hỗ trợ khác và kiểm tra khả năng thực tế; không coi quyền bổ sung là điều kiện có thể tự động bỏ qua.

Một `emptyDir` của Pod không chia sẻ dữ liệu với Agent DaemonSet trong Pod khác. `emptyDir` chỉ phù hợp khi các container cần dùng socket cùng nằm trong một Pod và được cấu hình volume tương ứng, chẳng hạn một mô hình sidecar đã được thiết kế rõ ràng.

## 7. Hai cơ chế nhận diện nguồn gửi cần phân biệt

“Origin detection” là việc tìm nguồn tạo metric để Agent bổ sung tag phù hợp. Nguồn đó thường là container hoặc pod, không phải người dùng cuối của request.

| Cơ chế | Agent dựa vào đâu? | Điều kiện quan trọng |
|---|---|---|
| Nhận diện ở phía nhận UDS | Thông tin tiến trình gửi và metadata container mà Agent truy cập được | `dogstatsd_origin_detection` và khả năng nhìn tiến trình phù hợp của Agent |
| Nhận diện từ thông tin client gửi | Container ID, thông tin cgroup hoặc dữ liệu nhận diện được client cung cấp | Client hỗ trợ và Agent cho phép sử dụng thông tin nguồn từ client |
| Tag do ứng dụng khai báo | Ví dụ `service:checkout-worker`, `operation:consume` | Ứng dụng gửi đúng tag; đây là khai báo trực tiếp, không chứng minh đã suy ra container |

Ở cơ chế phía nhận UDS, biến `DD_DOGSTATSD_ORIGIN_DETECTION` tương ứng tùy chọn `dogstatsd_origin_detection`. Khi Agent nằm trong container, tài liệu cấu hình yêu cầu khả năng nhìn PID namespace của host cho mô hình này. Cơ chế client cung cấp nguồn sử dụng tùy chọn khác: `dogstatsd_origin_detection_client`, tương ứng `DD_DOGSTATSD_ORIGIN_DETECTION_CLIENT`. Hai tên gần giống nhau nhưng không thay thế nhau. [Các tùy chọn nhận diện trong cấu hình Agent](https://github.com/DataDog/datadog-agent/blob/main/pkg/config/example/datadog-agent_linux.yaml.example).

Với client hiện đại, thông tin nguồn có thể được suy ra từ cgroup. Kubernetes còn có phương án truyền UID của Pod qua `DD_ENTITY_ID` hoặc thông tin được Admission Controller cung cấp qua `DD_EXTERNAL_ENV`. Khả năng này phụ thuộc client và Agent; việc client bật phát thông tin nguồn không tự bật xử lý tương ứng ở Agent. [Origin detection trong DogStatsD](https://docs.datadoghq.com/extend/dogstatsd/#origin-detection).

Để vận hành rõ ràng, ghi thành một chuỗi bằng chứng:

1. Ứng dụng gửi từ container nào?
2. Client có phát thông tin nhận diện, hay Agent nhận diện từ tiến trình gửi?
3. Agent có metadata của container đó không?
4. Tag nào sẽ được bổ sung với mức cardinality đã chọn?
5. Metric thực tế nhận được có các tag đó không?

Tag `service` có thể xuất hiện vì ứng dụng gửi nó trực tiếp. Vì vậy, chỉ nhìn thấy `service:checkout-worker` chưa chứng minh Agent đã xác định được container. Cần chọn thêm một tag do môi trường tạo và đối chiếu với workload.

Tương tự, origin detection không tự biết một request thuộc khách hàng, đơn hàng hay tenant nào. Những thông tin đó phải được thiết kế ở lớp ứng dụng; tránh đưa định danh biến đổi không giới hạn vào tag của metric tổng hợp.

## 8. Bài kiểm tra đường truyền và danh tính

Dùng hai workload lab, chẳng hạn `checkout-worker` và `payment-worker`, cùng gửi metric `learning.uds.queue_depth`. Mỗi workload gửi tag `service` khác nhau, giá trị gauge khác nhau và một tag cố định `transport_test:socket`.

### Bước 1: Xác nhận endpoint từ phía ứng dụng

Kiểm tra đường dẫn trong container ứng dụng và chạy client thử nghiệm bằng cùng tài khoản với dịch vụ. Ghi lại lỗi socket nếu có. Không dùng một lần gửi từ host để kết luận container ứng dụng cũng có quyền tương tự.

### Bước 2: Xác nhận Agent nhận bản tin

Xem phần DogStatsD trong `datadog-agent status`, log Agent và các thông tin chẩn đoán hiện có của phiên bản đang dùng. So sánh trước và sau khi phát dữ liệu thử. Một chỉ số tổng số bản tin tăng chứng minh có lưu lượng tới Agent; nó chưa chứng minh mọi metric đúng cú pháp hoặc mọi nguồn đã được gắn tag.

Nếu cần tách lỗi client khỏi lỗi endpoint, có thể dùng bản `netcat` hỗ trợ UDS datagram trong lab:

```bash
printf '%s' 'learning.uds.probe:1|g|#env:lab,service:socket-probe' |
  nc -U -u -w1 /var/run/datadog/dsd.socket
```

Các tùy chọn phụ thuộc bản netcat. Thử gửi từ shell chỉ chứng minh nguồn là tiến trình thử đó; muốn kiểm tra nhận diện container, phải thử từ đúng container cần khảo sát. [Kiểm tra UDS bằng netcat](https://docs.datadoghq.com/extend/dogstatsd/unix_socket/#test-with-netcat).

### Bước 3: Xác nhận dữ liệu trên Datadog

Chọn đúng organization và khoảng thời gian bao phủ lúc phát metric. Trong Metrics Explorer, bắt đầu bằng tên metric và bộ lọc tối thiểu:

```text
avg:learning.uds.queue_depth{env:lab,transport_test:socket} by {service}
```

Sau đó xem các tag thực tế có sẵn. Chọn một tag môi trường phù hợp với cơ chế triển khai, chẳng hạn `kube_namespace`, `kube_container_name` hoặc tag workload đã cấu hình trích xuất. Chỉ group theo tag đã xác nhận có mặt.

### Bước 4: Xác nhận không gắn nhầm nguồn

Đối chiếu giá trị, service và metadata với từng workload. Nếu hai workload cùng báo một tag container, xem lại cách client cung cấp ID, client có được khởi tạo trước khi tách tiến trình hay không, endpoint dùng có đúng Agent cùng node và metadata có tương ứng không.

Trong Kubernetes, mức cardinality ảnh hưởng những tag được thêm. Ví dụ `kube_namespace` thuộc mức low, còn `pod_name` thuộc orchestrator và `container_id` thuộc high. Không thấy `pod_name` ở mức low không đủ để kết luận nhận diện thất bại. [Kubernetes Tag Extraction](https://docs.datadoghq.com/containers/kubernetes/tag/).

## 9. Phân biệt triệu chứng để khoanh vùng lỗi

| Triệu chứng | Giả thuyết cần kiểm tra | Bằng chứng tiếp theo |
|---|---|---|
| Không tìm thấy socket | DogStatsD chưa tạo endpoint, sai đường dẫn hoặc thiếu mount | Cấu hình Agent, loại volume, đường dẫn từ cả hai container |
| Có socket nhưng báo permission denied | UID/GID, quyền thư mục, quyền socket hoặc chính sách runtime | Kiểm tra bằng tài khoản ứng dụng, xem log hệ điều hành/runtime |
| Connection refused sau lần restart | Endpoint cũ, Agent chưa nghe lại hoặc client chưa phục hồi | Kiểu mount thư mục, thời điểm Agent sẵn sàng, phiên bản client |
| Không có lỗi gửi nhưng metric chưa xuất hiện | Client còn buffer, dữ liệu chưa được xử lý, sai nơi hoặc thời gian truy vấn | Flush thử trong lab, status Agent, log gửi dữ liệu và bộ lọc |
| Metric xuất hiện, thiếu tag container | Chưa bật đúng cơ chế, metadata thiếu, namespace không phù hợp | Hai tùy chọn origin detection, thông tin client, metadata Agent |
| Metric thiếu đúng `pod_name` | Mức tag cardinality không gồm tag đó | Đối chiếu danh sách tag với mức low/orchestrator/high |
| Một số nguồn mất metric khi tải cao | Hàng đợi, gói bị bỏ, Agent thiếu tài nguyên hoặc bản tin quá lớn | Telemetry client, tài nguyên Agent và số liệu trước/sau thay đổi |
| Tag service sai hoặc có nhiều giá trị | Ứng dụng và môi trường khai báo không nhất quán | Tag trực tiếp, tag toàn cục, metadata của container được nhận diện |

Giữ cách điều tra theo lớp: endpoint → quyền và mount → bản tin → Agent nhận → Agent gửi → Datadog có dữ liệu → danh tính đúng. Cách này tránh thay đổi tag cardinality để xử lý một lỗi vốn do sai đường dẫn socket.

Một socket tồn tại chỉ là bằng chứng về đối tượng filesystem. Một lời gọi gửi thành công chỉ là bằng chứng tại chặng client. Một biểu đồ có điểm chỉ là bằng chứng đã có dữ liệu phù hợp truy vấn. Kết luận “luồng chạy đúng” cần nối các bằng chứng này với cùng workload và cùng thời gian thử.

## 10. Hiệu năng và mất dữ liệu vẫn cần được quan sát

Ở tải lớn, UDS vẫn có thể gặp hàng đợi đầy hoặc phía nhận xử lý không kịp. Trước khi điều chỉnh buffer, giữ một mức tải thử có thể lặp lại và ghi lại tần suất gọi, số tag, tài nguyên Agent, lỗi client cùng số liệu mất gói.

Client chính thức có các lựa chọn buffering và telemetry. Những metric như `datadog.dogstatsd.client.packets_sent`, `datadog.dogstatsd.client.packets_dropped` và tag `client_transport:uds`, khi được thư viện hỗ trợ và bật, giúp kiểm tra chặng phát. Tăng buffer có thể tăng mức dùng bộ nhớ; phải đo thay vì coi đó là cách chữa mọi lỗi. [Gửi số lượng lớn metric](https://docs.datadoghq.com/extend/dogstatsd/high_throughput/).

Không đặt tiêu chí thành công chỉ là “không có exception”. Với đường gửi bất đồng bộ, lỗi có thể xuất hiện ở telemetry hoặc log thay vì ngay tại lời gọi tạo metric. Cũng cần cân nhắc trường hợp đường truyền thu thập đang hỏng khiến chính telemetry của client không tới được Datadog.

Nếu đổi từ UDP sang UDS, giữ nguyên một bài thử nhỏ trước khi tăng tải. So sánh cùng nguồn, cùng tên metric và cùng quy tắc tag; nếu đồng thời thay cả transport, client, loại metric và tag thì rất khó giải thích nguyên nhân thay đổi.

## 11. Nhận diện nguồn và chi phí tag

Nguồn được nhận diện chính xác giúp tìm lỗi theo workload, nhưng thêm định danh của từng instance có thể tạo thêm nhiều chuỗi thời gian. Hãy tách nhu cầu “biết ứng dụng nào bị lỗi” khỏi nhu cầu “giữ mọi container ID trong mọi metric lâu dài”.

Ví dụ giả định có ba dịch vụ, hai môi trường và một metric. Nếu mỗi dịch vụ có nhiều replica thay đổi liên tục, thêm tag container ID sẽ làm các replica không còn gộp vào cùng bộ tag ổn định. Đây là mô hình lý giải sự tăng số chuỗi, không phải công thức tính hóa đơn.

Một thiết kế thực tế có thể dùng `env`, `service`, `operation` với tập giá trị hữu hạn cho dashboard tổng quan. Khi cần điều tra instance, sử dụng tập tag được hỗ trợ và đã cân nhắc theo nhu cầu vận hành. Không đặt tất cả sang high chỉ để làm xuất hiện một tag chưa hiểu nguồn gốc.

Quyết định cardinality cần được kiểm tra với dữ liệu thật: tag nào được thêm, số tổ hợp nào tăng và dashboard hoặc monitor nào thực sự dùng chúng. Sau khi rollout, quan sát cả khả năng điều tra lẫn lượng custom metric thay đổi; chuyển sang UDS không tự giảm số chuỗi phát sinh từ thiết kế tag.

## 12. Bài thực hành có thể lặp lại

Chuẩn bị một host Linux hoặc cluster lab có Agent đang hoạt động. Chỉ thay đổi cấu hình của môi trường thử nghiệm đã được cho phép.

1. Ghi lại phiên bản Agent, client, mô hình host/container và đường dẫn socket nhìn từ ứng dụng.
2. Bật hoặc xác minh endpoint UDS; kiểm tra loại đối tượng và quyền.
3. Phát gauge thử từ ứng dụng và tìm metric theo `env:lab`.
4. Xác nhận tag do ứng dụng gửi xuất hiện, sau đó kiểm tra riêng tag do môi trường bổ sung.
5. Chạy nguồn gửi thứ hai với service và giá trị khác; đối chiếu dữ liệu hai nguồn.
6. Khởi động lại Agent trong lab, tiếp tục phát metric và ghi lại khả năng phục hồi.
7. Tạo một lỗi có chủ ý bằng cách dùng đường dẫn socket sai ở một nguồn thử; xác nhận vị trí lỗi được quan sát.
8. Khôi phục cấu hình đúng, gửi lại và chứng minh cả đường truyền lẫn danh tính nguồn đã phục hồi.

Kết quả thực hành nên ghi bằng bảng ngắn:

| Bằng chứng | Nội dung cần lưu |
|---|---|
| Cấu hình endpoint | Đường dẫn trong Agent và trong ứng dụng |
| Điều kiện nền tảng | Cùng host/node, cách mount, tài khoản chạy |
| Lần gửi thử | Thời điểm, tên metric, giá trị, service |
| Nhận diện nguồn | Cơ chế sử dụng, tag kỳ vọng và tag thực tế |
| Phục hồi | Kết quả sau Agent restart và sau khi sửa đường dẫn sai |
| Giới hạn | Tag không có ở mức cardinality đang chọn hoặc tính năng chưa được môi trường hỗ trợ |

Không ghi API key vào báo cáo. Ứng dụng gửi qua DogStatsD cục bộ không cần chứa API key của Agent chỉ để phát các metric trong bài.

## 13. Câu hỏi tự kiểm tra

- Vì sao mount một file socket có thể hoạt động ban đầu nhưng hỏng sau khi Agent khởi động lại?
- Endpoint tồn tại trên host có chứng minh tiến trình trong container truy cập được không?
- `DD_DOGSTATSD_ORIGIN_DETECTION` khác `DD_DOGSTATSD_ORIGIN_DETECTION_CLIENT` ở điểm nào?
- Vì sao tag `service` xuất hiện chưa chứng minh origin detection hoạt động?
- Nếu metric có `kube_namespace` nhưng không có `pod_name`, cần kiểm tra điều gì trước khi kết luận lỗi?
- Khi cả Agent và ứng dụng đều không báo lỗi nhưng metric vắng trên Datadog, bạn sẽ kiểm tra những chặng nào?
- Tại sao tăng cardinality có thể cải thiện khả năng điều tra nhưng cũng làm tăng lượng custom metric?
- Với nền tảng không cho host PID namespace hoặc host volume, bạn cần xác minh khả năng hỗ trợ nào trước khi chọn giải pháp?

Một cấu hình có thể vận hành được cần trả lời rõ ba điểm: ứng dụng gửi đến endpoint nào, Agent dùng thông tin gì để nhận diện nguồn và bằng chứng nào xác nhận metric có đúng tag trên Datadog.