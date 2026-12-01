# Theo dõi vòng đời đối tượng bằng docker events

## 1. Mục tiêu và bối cảnh

Khi triển khai một ứng dụng bằng Docker, câu hỏi thường không chỉ là **container đang chạy hay đã dừng**, mà còn là **điều gì đã xảy ra trước đó**: container được tạo lúc nào, ai yêu cầu dừng, có bị kill do thiếu bộ nhớ không, image vừa được pull hay volume vừa được tạo/xóa? Lệnh `docker ps` và `docker inspect` cho biết chủ yếu trạng thái tại thời điểm kiểm tra; `docker logs` cho biết đầu ra chương trình; còn **`docker events` cho phép quan sát các thay đổi vòng đời của đối tượng Docker Engine**.

Bài thuộc chương **Kiểm tra và nhật ký** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**. Kiến thức về sự kiện hỗ trợ quan sát hoạt động của Docker Engine, image, container, network, volume, liên hệ đến Dockerfile, BuildKit và Compose, cũng như xử lý lỗi khi triển khai/vận hành, kiểm soát tài nguyên và bảo mật chuỗi cung ứng.

Sau bài học, người học có thể:

- Giải thích **Docker event** là gì và phân biệt event với trạng thái hiện tại, application log, metric và audit log.
- Theo dõi sự kiện thời gian thực bằng `docker events`; lọc theo đối tượng, hành động, tên/ID hoặc nhãn phù hợp.
- Đọc các trường cơ bản của sự kiện: `Type`, `Action`, `Actor.ID`, `Actor.Attributes`, dấu thời gian và phạm vi Engine.
- Dùng `--since`, `--until` và `--format` để khai thác các sự kiện gần đây và xuất dữ liệu có cấu trúc.
- Diễn giải chuỗi sự kiện để khoanh vùng container crash/restart, healthcheck, thao tác network, volume và cập nhật image.
- Hiểu giới hạn của luồng sự kiện và thiết kế quy trình giám sát/lưu trữ thích hợp khi cần điều tra lâu dài.

## 2. Docker events hoạt động ở đâu?

**`docker events`** là lệnh CLI gọi **Docker Engine API** để đăng ký nhận sự kiện từ **Docker daemon (`dockerd`)**. Daemon phát sự kiện khi các đối tượng mà nó quản lý thay đổi hoặc có hoạt động được hỗ trợ ghi nhận.

```mermaid
flowchart LR
    U["Người vận hành / CI"] --> CLI["Docker CLI: docker events"]
    CLI -->|"Kết nối Engine API"| D["Docker daemon"]
    D -->|"Luồng sự kiện"| CLI
    D --> C["Container lifecycle"]
    D --> I["Image operations"]
    D --> N["Network operations"]
    D --> V["Volume operations"]
    CLI --> O["Terminal / bộ thu thập sự kiện"]
    O --> A["Tìm kiếm, tương quan, cảnh báo"]
```

Sơ đồ cho thấy nguồn sự kiện là **Engine đích**, không nhất thiết là máy đặt terminal. Nếu CLI đang chọn một Docker context từ xa, `docker events` trả về sự kiện từ daemon ở đầu xa. Mỗi Engine có phạm vi sự kiện riêng; chạy một lệnh trên một Engine không cho bạn cái nhìn toàn cục về mọi máy trong hạ tầng.

Ví dụ kiểm tra nơi CLI đang kết nối:

```bash
docker context show
docker context ls
docker version
```

`docker version` chỉ hiện thông tin Server khi kết nối daemon thành công. Nếu lệnh này báo lỗi quyền truy cập socket hoặc endpoint, `docker events` cũng không thể nhận luồng sự kiện của Engine đó.

### 2.1 Event, log, inspect, stats khác nhau thế nào?

| Nguồn thông tin | Trả lời câu hỏi | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **`docker events`** | *Đã có thay đổi vòng đời hoặc thao tác gì?* | `create`, `start`, `die`, `destroy`, `oom`, `health_status: unhealthy` | Không lưu toàn bộ lịch sử vĩnh viễn; không chứa đầy đủ nguyên nhân nghiệp vụ |
| **`docker logs`** | *Tiến trình ứng dụng đã ghi gì ra log được Docker thu thập?* | Stack trace, thông báo kết nối DB lỗi | Phụ thuộc logging driver và cách ứng dụng ghi log |
| **`docker inspect`** | *Đối tượng hiện đang có metadata và trạng thái gì?* | `State.ExitCode`, `State.OOMKilled`, mount, network | Chụp trạng thái hiện tại; đối tượng đã xóa có thể không còn inspect được |
| **`docker ps -a`** | *Container nào đang chạy, đã thoát hoặc tồn tại?* | Danh sách container và trạng thái | Không tái hiện đầy đủ các chuyển trạng thái trước đó |
| **`docker stats`** | *Tài nguyên container đang dùng ở mức nào?* | CPU, memory, network I/O, PIDs | Chỉ số tại thời điểm đo; không phải lịch sử metric |
| **Hệ thống metrics/traces/audit** | *Mức độ ảnh hưởng, thời điểm, truy vết hoặc trách nhiệm thao tác?* | Tỷ lệ lỗi, latency, trace ID, audit actor | Cần cấu hình và thu thập riêng |

Ví dụ, sự kiện `die` xác nhận container đã kết thúc; `docker inspect` có thể cho biết exit code; `docker logs` có thể đưa ra stack trace. Chỉ nhìn `die` không đủ chứng minh container bị OOM, lỗi xác thực hay ứng dụng tự kết thúc hợp lệ.

## 3. Cấu trúc một sự kiện Docker Engine

Một sự kiện thường có **loại đối tượng**, **hành động**, **thông tin đối tượng thực hiện/đối tượng bị ảnh hưởng**, **thuộc tính bổ sung** và **dấu thời gian**.

Ví dụ minh họa một bản ghi JSON được đơn giản hóa (ID và thời gian là dữ liệu giả định):

```json
{
  "Type": "container",
  "Action": "start",
  "Actor": {
    "ID": "0123456789abcdef",
    "Attributes": {
      "name": "demo-api",
      "image": "nginx:alpine"
    }
  },
  "scope": "local",
  "time": 1790000000,
  "timeNano": 1790000000000000000
}
```

Lược đồ thực tế có thể có thêm những trường tương thích ngược như `status`/`id` hoặc các thuộc tính khác; không nên coi bản ghi minh họa là output bắt buộc của mọi phiên bản Engine.

| Trường | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| `Type` | Loại đối tượng, ví dụ `container`, `image`, `network`, `volume` | Nhóm các sự kiện liên quan |
| `Action` | Hành động/trạng thái ghi nhận, ví dụ `create`, `start`, `die` | Phân biệt chuyển trạng thái |
| `Actor.ID` | ID đối tượng liên quan; ý nghĩa theo từng loại event | Tương quan event giữa các bước |
| `Actor.Attributes` | Thuộc tính liên quan như `name`, `image`, `exitCode`, labels khi có | Hiểu ngữ cảnh; không phải mọi event đều có cùng bộ thuộc tính |
| `time` | Thời điểm theo Unix epoch, đơn vị **giây** | Sắp xếp, tìm kiếm theo khoảng thời gian |
| `timeNano` | Thời điểm theo Unix epoch, đơn vị **nanogiây** | Phân biệt các event gần nhau với độ phân giải cao hơn |
| `scope` | Phạm vi, chẳng hạn `local` hoặc loại khác trong môi trường hỗ trợ | Diễn giải nguồn, không thay cho định danh máy chủ |

Không giả định `Actor.Attributes.name` luôn có mặt hoặc luôn là tên mới nhất của đối tượng. Tên container có thể đổi; **container ID** thường đáng tin hơn để theo dấu vòng đời của đúng container. Trong môi trường nhiều Engine, cần ghép thêm **Engine ID/endpoint** để tránh trùng hoặc nhầm đối tượng.

### 3.1 Một sự kiện không đồng nghĩa nguyên nhân cuối cùng

Sự kiện nói rằng một thao tác được daemon ghi nhận, ví dụ `container die`. Nó không tự trả lời **vì sao** ứng dụng thoát. Ngay cả event `kill` cũng cần đối chiếu tín hiệu, thời điểm và người/cơ chế gửi lệnh nếu điều tra nguyên nhân. Một thao tác cấp cao như `docker compose up` có thể dẫn đến **nhiều sự kiện** từ image, network, volume và container.

Dấu thời gian thuộc dữ liệu Engine và đồng hồ hệ thống nguồn. Khi so sánh với log ứng dụng từ máy khác, cần thống nhất múi giờ, xem đồng bộ thời gian (NTP) và phân biệt `time` với `timeNano`. Độ phân giải nanogiây không bảo đảm hai sự kiện độc lập được ghi và nhận theo thứ tự tuyệt đối của toàn bộ hệ thống phân tán.

## 4. Theo dõi sự kiện thời gian thực

### 4.1 Lệnh đơn giản nhất

```bash
docker events
```

Theo mặc định, CLI mở luồng và chờ sự kiện mới từ Engine. Lệnh thường **tiếp tục chạy** cho đến khi người dùng ngắt bằng `Ctrl+C` hoặc kết nối bị đóng; không nên coi màn hình chưa xuất hiện dòng nào là lỗi nếu Engine không có sự kiện mới.

Ví dụ minh họa về dạng trình bày mặc định, các ID/dấu thời gian dưới đây chỉ để đọc cấu trúc:

```text
2026-11-30T10:00:00.000000000+07:00 container create 0123456789ab (image=alpine:3.21, name=events-lab-010)
2026-11-30T10:00:00.100000000+07:00 container start 0123456789ab (image=alpine:3.21, name=events-lab-010)
2026-11-30T10:00:04.000000000+07:00 container die 0123456789ab (exitCode=0, image=alpine:3.21, name=events-lab-010)
```

Mỗi dòng mang thông tin của **một event**, không phải bản ghi log của ứng dụng. Tùy daemon, cài đặt và thao tác, bạn có thể thấy thêm event `attach`, `kill`, `stop` hoặc những hành động khác. Không dùng ví dụ này làm cam kết về đầy đủ và thứ tự của các event thực tế.

### 4.2 Chạy đồng thời lệnh quan sát và lệnh tạo sự kiện

Dùng **hai terminal** kết nối cùng Docker Engine:

- Terminal A chạy `docker events` (có thể lọc theo container).
- Terminal B chạy `docker run`, `docker stop` hoặc `docker rm` để tạo thay đổi trạng thái.

Nếu mỗi terminal chọn context khác nhau, lệnh tạo container có thể chạy ở Engine A còn lệnh theo dõi lại kết nối Engine B, dẫn đến tưởng nhầm không có event. Trước khi thực hành, chạy `docker context show` ở cả hai nơi.

### 4.3 CLI chỉ hiển thị event của daemon được chọn

Trong môi trường triển khai có ba Docker Engine riêng, một phiên `docker events` trên Engine số 1 không tự gom event từ Engine số 2 và số 3. Muốn giám sát tập trung cần tổ chức bộ thu thập trên từng Engine hoặc sử dụng nền tảng quan sát hỗ trợ nhiều nguồn. Việc đổi Docker context của một terminal cũng không làm một phiên stream đang mở tự chuyển sang daemon khác; cần mở phiên kết nối mới.

## 5. Bộ lọc `--filter`: thu hẹp đúng đối tượng

Khi Engine có nhiều hoạt động, `docker events` không lọc sẽ tạo luồng rất ồn. Docker hỗ trợ lặp tùy chọn `--filter` để chọn các sự kiện phù hợp. Các bộ lọc thường dùng gồm `type`, `event`, `container`, `image`, `network`, `volume` và `label` theo loại đối tượng và phiên bản hỗ trợ.

### 5.1 Chỉ xem sự kiện container

```bash
docker events --filter 'type=container'
```

Trong Docker Engine đang chạy, command này sẽ bỏ qua event image/network/volume không thuộc loại container. Khi dùng PowerShell, cách truyền argument có dấu nháy có thể khác shell Unix, nhưng phần `type=container` vẫn là biểu thức lọc.

### 5.2 Chỉ xem sự kiện của một container

```bash
docker events --filter 'type=container' --filter 'container=events-lab-010'
```

Khi container có tên phù hợp, các event liên quan có thể bao gồm `create`, `start`, `die` và `destroy`. Bộ lọc container hỗ trợ đối tượng theo tên hoặc ID; chọn ID khi cần theo dấu đúng lần tạo container, vì tên có thể được tái sử dụng sau khi xóa.

Nếu kết nối stream **sau khi** container đã bị xóa hoặc tên được đổi, khả năng truy hồi event phụ thuộc cửa sổ thời gian và bộ đệm lịch sử mà daemon còn giữ. Không coi việc không thấy event là bằng chứng thao tác chưa từng xảy ra.

### 5.3 Lọc theo hành động

```bash
docker events --filter 'type=container' --filter 'event=die'
```

Lệnh chỉ quan sát các lần container kết thúc được daemon ghi nhận. Khi cần theo dõi cả `start` và `die`, có thể truyền nhiều filter cùng khóa:

```bash
docker events \
  --filter 'type=container' \
  --filter 'event=start' \
  --filter 'event=die'
```

Các filter **cùng một khóa** thường được ghép theo logic **OR**; filter **khác khóa** ghép theo logic **AND**. Ví dụ `type=container` cộng với `event=die` nghĩa là event `die` **của container**, không phải mọi event của mọi đối tượng. Hỗ trợ và ngữ nghĩa một số giá trị lọc có thể khác theo loại đối tượng và phiên bản; kiểm tra thực tế nếu biểu thức không trả kết quả.

### 5.4 Lọc theo nhãn (label)

Nhãn giúp nhận diện những container được tạo bởi một dự án hoặc một nhóm chức năng:

```bash
docker events --filter 'type=container' --filter 'label=team=payments'
```

Ví dụ chỉ hoạt động khi container có label phù hợp; Compose còn gắn các nhãn dự án/dịch vụ của mình. Filter label được áp dụng theo hỗ trợ của Engine và loại event tương ứng, không mặc nhiên có mặt trên mọi loại object. Không dùng tên label để thay thế hoàn toàn ID khi cần phân biệt các lần deploy.

Bộ lọc có ích trong môi trường nhiều dịch vụ vì giảm nhiễu ngay tại yêu cầu theo dõi. Dù vậy, luồng đã lọc vẫn không phải nguồn lịch sử bền vững hoặc hệ thống cảnh báo hoàn chỉnh.

## 6. Chọn cửa sổ thời gian: `--since` và `--until`

### 6.1 Xem các sự kiện gần đây

```bash
docker events --since 10m --filter 'type=container'
```

`--since 10m` yêu cầu event kể từ khoảng **10 phút trước**. Sau khi trả event còn lưu được trong khoảng đó, luồng có thể tiếp tục hiển thị event mới nếu không đặt giới hạn kết thúc. Trong phiên theo dõi trực tiếp, ngắt bằng `Ctrl+C` khi đủ dữ liệu.

Docker hỗ trợ nhiều cách diễn đạt thời gian, gồm **duration** như `10m`, timestamp RFC 3339 và một số định dạng timestamp/Unix epoch theo CLI. Nên dùng dạng rõ múi giờ nếu trao đổi giữa các máy, tránh hiểu nhầm “10 giờ” theo đồng hồ nào.

### 6.2 Khoảng thời gian có điểm kết thúc

```bash
docker events \
  --since 15m \
  --until 1m \
  --filter 'type=container' \
  --filter 'event=die'
```

Ví dụ truy vấn các event `die` của container trong khoảng từ **15 phút trước** tới **1 phút trước** tại thời điểm lệnh được diễn giải. Khi hết giới hạn kết thúc, lệnh sẽ kết thúc thay vì tiếp tục chờ mãi. Khoảng này cố ý **không** bao gồm event mới nhất trong một phút vừa qua.

Khi truy vấn thời gian tuyệt đối trong pipeline, nên dùng timestamp RFC 3339 có offset, ví dụ `2026-11-30T10:00:00+07:00`, nhưng phải thay bằng mốc của sự cố thật. Đừng mặc định cùng một chuỗi thời gian không có múi giờ được cả CLI, daemon và người phân tích diễn giải giống nhau.

### 6.3 Giới hạn bộ nhớ lịch sử của daemon

`docker events` **không phải kho lưu trữ lịch sử dài hạn**. Docker Engine giữ một lượng hữu hạn event gần đây cho việc truy vấn quá khứ; tài liệu Docker mô tả giới hạn gần nhất ở mức hàng trăm event (thường được dẫn là 256 event trong bộ đệm), không bảo đảm mọi event của khoảng `--since` còn truy xuất được. Sau daemon restart, gián đoạn kết nối hoặc khi lượng event tăng cao, dữ liệu quá khứ có thể không còn.

Vì thế, `--since 24h` không có nghĩa Docker bảo đảm trả đầy đủ 24 giờ lịch sử. Muốn điều tra sự cố, đánh giá thay đổi hoặc cung cấp bằng chứng audit cần **thu thập liên tục và lưu ra hệ thống bên ngoài** với chính sách lưu giữ phù hợp.

## 7. Định dạng event cho người đọc và chương trình

### 7.1 Chọn các trường quan trọng

```bash
docker events \
  --filter 'type=container' \
  --format '{{.Time}} {{.Type}} {{.Action}} {{.Actor.ID}}'
```

`--format` nhận biểu thức Go template do Docker CLI hỗ trợ. Ví dụ in thời điểm Unix, loại đối tượng, hành động và ID. Dấu thời gian `.Time` có thể biểu diễn dưới dạng Unix epoch; muốn ngày giờ dễ đọc cần chuyển đổi ở công cụ phân tích hoặc dựa vào định dạng mặc định.

Nếu cần tên container và thuộc tính image, dữ liệu có thể nằm trong `.Actor.Attributes`. Không giả định mọi loại event đều có khóa `name` hoặc `image`, nhất là với event liên quan network/volume/daemon.

### 7.2 Xuất JSON từng dòng

```bash
docker events --format '{{json .}}'
```

Lệnh xuất dữ liệu event ở dạng JSON cho từng event, thuận tiện để chuyển vào chương trình thu thập và phân tích. Tên khóa có thể phản ánh cấu trúc event của phiên bản API/CLI, vì vậy bộ phân tích nên xử lý thiếu trường và mở rộng schema. Cần thận trọng khi chia sẻ JSON vì attributes có thể chứa tên nội bộ, label hoặc thông tin vận hành nhạy cảm.

Ví dụ quan sát riêng các event container:

```bash
docker events --filter 'type=container' --format '{{json .}}'
```

Một số hệ thống giám sát nhận luồng dạng dòng JSON để gắn thêm hostname/Engine ID, phân tích action, đếm restart/exit và gửi cảnh báo khi nhiều lần `die` liên tiếp. Tuy nhiên, **nhận JSON không tự tạo cơ chế lưu giữ**; bộ thu thập phải chủ động đọc liên tục, ghi bền vững, xử lý mất kết nối và đánh dấu khoảng trống dữ liệu.

## 8. Vòng đời của các loại đối tượng Docker

### 8.1 Container

Một chuỗi thường gặp khi tạo, chạy và xóa container:

```mermaid
flowchart LR
    C["create"] --> S["start"]
    S --> R["running"]
    R --> D["die"]
    D --> X["destroy"]
    D --> RS["restart theo policy, nếu phù hợp"]
    RS --> S
```

Đây là sơ đồ khái niệm. Trên luồng thực tế có thể có event bổ sung như `attach`, `exec_create`, `exec_start`, `kill`, `stop`, `pause`, `unpause`, `update`, `oom` và `health_status: healthy/unhealthy` tùy hoạt động và phiên bản Docker. Không phải mọi lần kết thúc đều phát **đúng** chuỗi duy nhất như sơ đồ.

| Event container | Ý nghĩa thường gặp | Điều chưa thể kết luận |
| --- | --- | --- |
| `create` | Engine đã tạo đối tượng container | Chưa chứng minh ứng dụng chạy thành công |
| `start` | Container bắt đầu chạy | Chưa chứng minh dịch vụ đã sẵn sàng nhận request |
| `die` | Tiến trình chính/container kết thúc | Chưa xác định nguyên nhân; cần exit code và log |
| `destroy` | Đối tượng container bị xóa | Không chứng minh image/named volume cũng bị xóa |
| `kill` | Docker ghi nhận thao tác gửi tín hiệu tới container | Cần xem tín hiệu và ngữ cảnh; không đồng nghĩa luôn là OOM |
| `oom` | Ghi nhận tình huống hết bộ nhớ liên quan container | Cần đối chiếu `State.OOMKilled`, metric và kernel log khi cần |
| `health_status: unhealthy` | Healthcheck đã chuyển sang không khỏe | Docker Engine standalone không tự restart chỉ vì unhealthy |
| `pause` / `unpause` | Container được tạm dừng/tiếp tục | Không giống stop và start; trạng thái tiến trình bị đóng băng theo cơ chế hỗ trợ |
| `rename` / `update` | Thay đổi tên hoặc cấu hình có hỗ trợ cập nhật | Không mặc định tái tạo image/container |

Đối với lỗi khó truy vết, hãy liên hệ chuỗi `create → start → die → start` với `RestartCount` và restart policy. Một container restart sau crash có thể giữ nguyên **container ID** qua các lần restart, khác với việc công cụ triển khai **xóa và tạo lại container** có ID mới.

### 8.2 Image

Docker có thể ghi nhận các event liên quan image, ví dụ `pull`, `tag`, `untag`, `delete` hoặc các hành động được hỗ trợ khác.

```bash
docker events --filter 'type=image'
```

Event image giúp nhận biết Engine đã thao tác gì với image ở một thời điểm. Nó **không tự chứng minh** rằng image an toàn, đã được quét lỗ hổng hoặc phù hợp chính sách supply chain. Muốn xác minh nguồn image cần kết hợp digest, chữ ký/attestation, SBOM và quy trình bảo mật tương ứng.

### 8.3 Network

Khi tạo network hoặc gắn container vào network, có thể có sự kiện như `create`, `connect`, `disconnect` và `destroy`:

```bash
docker events --filter 'type=network'
```

Đọc tên network và các attributes liên quan để biết thay đổi kết nối ở Engine đích. Event `connect` chứng minh Engine đã thực hiện thao tác nối endpoint theo cơ chế được hỗ trợ, **không chứng minh** truy cập HTTP/TCP giữa hai ứng dụng thành công. Để giải thích lỗi kết nối cần đối chiếu network inspect, DNS, published port, routing/firewall và app logs.

### 8.4 Volume

Đối tượng volume có thể tạo hoặc bị xóa độc lập với container; các thao tác mount/unmount còn phụ thuộc driver và vòng đời container:

```bash
docker events --filter 'type=volume'
```

Một event `destroy` liên quan volume là tín hiệu cần chú ý vì có thể ảnh hưởng dữ liệu. Tuy nhiên, không coi event stream là cơ chế backup hoặc audit không thể sửa đổi. Khi điều tra mất dữ liệu phải đối chiếu loại volume, driver, lịch sử thao tác, lưu trữ host và bản sao lưu.

### 8.5 Compose, BuildKit và lớp điều phối

`docker compose` là plugin phía client gửi nhiều yêu cầu tới Engine. Một lần `docker compose up -d` có thể kéo image, tạo network/volume rồi tạo và start nhiều container; luồng event phản ánh các **đối tượng Engine** được thao tác, chứ không nhất thiết xuất hiện một event tên “Compose up” bao trùm toàn bộ hoạt động.

Quá trình `docker build` có thể dùng builder riêng (BuildKit/Buildx); **event stream của một daemon không bảo đảm chứa đầy đủ từng bước build hoặc nội dung build cache**. Muốn quan sát build cần xem output của BuildKit/Buildx và hệ thống CI tương ứng.

Trong Swarm hoặc các hệ thống điều phối khác, còn có sự kiện liên quan đối tượng điều phối nhưng ý nghĩa và phạm vi khác container event cục bộ. Không dùng Docker Engine events của một node làm nguồn sự thật toàn cục cho toàn cluster.

## 9. Thực hành A: theo dõi vòng đời container bằng hai terminal

**Mục tiêu:** nhìn thấy các sự kiện khi tạo, chạy, dừng và xóa một container thử nghiệm. Không cần sửa daemon hay ứng dụng. Điều kiện: Docker CLI có thể kết nối Engine thử nghiệm và pull `alpine:3.21` nếu image chưa tồn tại. Dùng tên `events-lab-010` và kiểm tra trước để tránh trùng đối tượng có sẵn.

### Bước 1 — Kiểm tra context trên cả hai terminal

```bash
docker context show
docker version
docker ps -a --filter 'name=^/events-lab-010$'
```

Nếu đã có container cùng tên, không được xóa ngay vì có thể thuộc người khác. Chọn một tên lab riêng rồi thay vào toàn bộ lệnh bên dưới. Hai terminal cần trỏ tới **cùng Engine**.

### Bước 2 — Terminal A: mở luồng trước

```bash
docker events \
  --filter 'type=container' \
  --filter 'container=events-lab-010' \
  --format '{{.Time}} {{.Type}} {{.Action}} {{.Actor.ID}}'
```

Terminal A tiếp tục chờ. Bộ lọc theo tên container nhằm giảm nhiễu; nếu môi trường không trả event như mong muốn, hãy thử bỏ filter `container=...` rồi quan sát/tìm event tương ứng theo tên/ID. Dấu gạch chéo ngược ở cuối dòng trong ví dụ là cú pháp nối dòng của shell kiểu Unix. Trên PowerShell, nhập lệnh trên **một dòng** hoặc dùng cú pháp nối dòng riêng của PowerShell.

### Bước 3 — Terminal B: tạo, dừng, xóa container

```bash
docker run -d --init --name events-lab-010 alpine:3.21 sleep 120
docker ps --filter 'name=^/events-lab-010$'
docker stop --time 5 events-lab-010
docker rm events-lab-010
```

Các thao tác thường tạo event liên quan `create`, `start`, tín hiệu/dừng, `die`, `stop` và `destroy`. Danh sách/chi tiết event thực tế có thể khác nhau; vì dùng `--init`, init nhỏ giúp chuyển tiếp tín hiệu dừng tới `sleep`. Khi dùng `docker stop`, đây là **dừng chủ động**, không phải mô phỏng ứng dụng crash.

Trong output Terminal A, ghi lại ID của container và thứ tự thời gian. Có thể thấy thêm event `image pull` trên Engine nếu chưa có image, nhưng nó **không hiện ra** khi filter `type=container`.

### Bước 4 — Đối chiếu và kết thúc quan sát

Sau `docker rm`, `docker inspect events-lab-010` có thể báo không tồn tại; event `destroy` cho biết đối tượng đã bị xóa, nhưng không cho phép inspect lại toàn bộ metadata cũ. Vì vậy hãy thu thập `docker inspect` **trước** khi xóa nếu cần điều tra cấu hình. Với bài thử này, thông tin container ID và event là đủ.

Ngắt Terminal A bằng `Ctrl+C`. Container thử nghiệm đã được xóa ở Terminal B, nhưng image Alpine có thể vẫn ở Engine. Không dùng `docker system prune` để dọn một container đã xóa.

### Bước 5 — Trả lời

1. Event nào chứng tỏ Docker **tạo** container? `create`.
2. Event nào chỉ container đã bắt đầu chạy nhưng **chưa chắc** ứng dụng sẵn sàng? `start`.
3. Khi bạn xóa container, vì sao `docker ps -a` không còn nó? Vì đối tượng đã bị hủy; `destroy` có thể còn trong luồng event gần đây.
4. Event `die` có cho biết ứng dụng đã lỗi nghiệp vụ nào không? Không; cần log và các nguồn chẩn đoán khác.
5. Nếu Terminal A và B dùng Docker context khác nhau, vì sao không thấy sự kiện? Hai phiên đang kết nối **hai daemon khác nhau**.

## 10. Thực hành B: network và volume có vòng đời riêng

**Mục tiêu:** thấy rằng network/volume là các đối tượng Engine độc lập với container. Chỉ thực hiện trên Engine thử nghiệm và chọn tên chưa được sử dụng.

### Bước 1 — Terminal A: quan sát loại đối tượng

Nếu chỉ muốn nhìn network:

```bash
docker events --filter 'type=network'
```

Để nhìn volume, mở một phiên thứ hai hoặc thay bộ lọc:

```bash
docker events --filter 'type=volume'
```

Đây là các phiên theo dõi thời gian thực; mở trước khi tạo đối tượng để thấy các thay đổi mới.

### Bước 2 — Terminal B: tạo đối tượng

```bash
docker network create events-net-010
docker volume create events-vol-010
docker network inspect events-net-010
docker volume inspect events-vol-010
```

Các event `create` phù hợp có thể xuất hiện trên từng luồng. Lệnh `inspect` cho biết cấu hình và metadata hiện tại, bổ sung thông tin mà event không mang đầy đủ.

### Bước 3 — Tạo và xóa một container dùng các đối tượng này

```bash
docker run --rm --name events-use-010 \
  --network events-net-010 \
  --mount type=volume,src=events-vol-010,dst=/data \
  alpine:3.21 sh -c 'echo event-demo > /data/example.txt'
```

Container dùng network và volume rồi tự xóa khi kết thúc; named volume **vẫn còn**. Tùy Engine/driver, có thể quan sát các event liên quan đến kết nối network, mount hoặc unmount volume. Không giả định mọi môi trường phát đúng cùng một chuỗi sự kiện.

### Bước 4 — Dọn hai đối tượng đã tạo

Chỉ sau khi xác nhận đó là đối tượng thí nghiệm và không chứa dữ liệu cần giữ:

```bash
docker network rm events-net-010
docker volume rm events-vol-010
```

`docker volume rm` xóa dữ liệu của volume thành công, bao gồm `example.txt` vừa ghi. Các event liên quan có thể gồm `destroy`. **Không** sử dụng những lệnh này với volume đang chứa dữ liệu thực tế. Kết thúc các phiên `docker events` bằng `Ctrl+C`.

Từ thí nghiệm rút ra: **container đã bị xóa không đồng nghĩa named volume bị xóa**; network và volume có vòng đời riêng. Để xác định một đối tượng đã từng bị xóa, phải có event/nhật ký lịch sử được thu thập; không thể suy ra chỉ bằng `docker volume ls` tại thời điểm hiện tại.

## 11. Kịch bản điều tra sự cố bằng sự kiện

### 11.1 Container crash rồi liên tục restart

Quan sát:

```bash
docker events --filter 'type=container' --filter 'event=die'
```

Nếu thấy cùng một container ID liên tục có `die` rồi `start`, đây là dấu hiệu phù hợp với restart loop. Đối chiếu:

```bash
docker ps -a
docker inspect --format 'RestartCount={{.RestartCount}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}' my-container
docker inspect --format '{{json .HostConfig.RestartPolicy}}' my-container
docker logs --tail 100 my-container
```

Nếu container đã bị xóa, `inspect`/`logs` có thể thất bại; cần dựa vào log tập trung, event đã lưu và dữ liệu giám sát trước đó.

Phân tích có thể cho thấy exit code khác 0, OOM hoặc cấu hình restart policy. **Không** kết luận chính sách restart là nguyên nhân lỗi gốc: chính sách có thể đang phản ứng đúng với tiến trình thường xuyên crash.

### 11.2 Container chạy nhưng ứng dụng vẫn lỗi

Nếu API liên tục trả HTTP 500 nhưng không có `die`, điều này **không** chứng minh API khỏe. Docker event theo dõi vòng đời đối tượng, không theo dõi kết quả từng request. Cần kết hợp application log, healthcheck, metric lỗi và trace.

Khi có `HEALTHCHECK`, một số chuyển đổi sức khỏe có thể tạo event `health_status: unhealthy` hoặc `health_status: healthy`. Docker Engine standalone **không tự restart container chỉ vì trạng thái unhealthy**; cần thêm giám sát, xử lý lỗi trong ứng dụng hoặc hệ thống điều phối phù hợp.

### 11.3 OOM, kill và tín hiệu

Event `oom` hoặc chuỗi `kill`/`die` là tín hiệu hữu ích để điều tra. Tuy vậy, exit code `137` thường gắn với SIGKILL và **không đủ để xác nhận OOM**. Kiểm tra `State.OOMKilled`, giới hạn bộ nhớ, kernel/host logs và metric trước khi quyết định tăng memory limit hay sửa memory leak.

Tương tự, `docker stop` có thể sinh các event liên quan `kill` (gửi SIGTERM), `die` và `stop`. Chỉ thấy `kill` không đủ kết luận có người đã chủ động cưỡng bức kết thúc trái phép.

### 11.4 Dịch vụ Compose được tạo lại

Khi cập nhật một service bằng Compose, container cũ có thể dừng/bị xóa và container mới được tạo với **ID khác**, dù tên dịch vụ không đổi. Bộ lọc `container=<tên>` hoặc theo nhãn dự án giúp theo dõi, nhưng phải ghi nhận **container ID + image reference + thời điểm** để không nhầm một lần restart của cùng container với một lần recreate.

Nếu cần tìm nguyên nhân vì sao deploy tạo lại container, dùng event để dựng trình tự, sau đó đối chiếu config Compose, image digest, CI deployment log và thay đổi hạ tầng. Event riêng lẻ không chỉ ra commit hoặc người thực hiện deployment.

### 11.5 Network/volume “biến mất”

Nếu container không truy cập được dịch vụ, event network `disconnect` có thể giúp xác định thời điểm endpoint bị ngắt. Nếu một volume không còn trong `docker volume ls`, event `destroy` được lưu có thể hỗ trợ điều tra, nhưng không khôi phục dữ liệu. Cần kết hợp bằng chứng từ host/volume driver và bản sao lưu.

Không thực hiện thao tác `prune` phạm vi rộng khi mới thấy lỗi; các lệnh dọn dẹp có thể xóa đối tượng và làm mất dấu vết đang cần phân tích.

## 12. Đưa docker events vào giám sát tập trung

Với môi trường vận hành nhiều Engine, đọc trực tiếp trong terminal chỉ phù hợp điều tra tức thời. Một pipeline quan sát có thể dùng bộ thu thập kết nối Engine API hoặc `docker events --format '{{json .}}'`, sau đó gắn thêm metadata và gửi sự kiện đến nơi lưu trữ.

```mermaid
flowchart LR
    E1["Docker Engine A"] --> C1["Collector A"]
    E2["Docker Engine B"] --> C2["Collector B"]
    C1 --> Q["Hệ thống nhận sự kiện"]
    C2 --> Q
    Q --> ST["Lưu trữ / tìm kiếm"]
    ST --> AL["Cảnh báo / dashboard"]
    ST --> IR["Điều tra sự cố"]
```

### 12.1 Thu thập gì?

Một bản ghi hữu ích thường cần:

- **Engine/host ID** và môi trường (dev/staging/production), vì cùng một tên container có thể xuất hiện trên nhiều Engine.
- **Object Type, Action, Actor.ID, Attributes**, gồm container name, image và labels nếu có.
- **Thời điểm gốc từ daemon** và **thời điểm collector nhận**, giúp nhận diện trễ, lệch đồng hồ hoặc khoảng thời gian mất kết nối.
- **Nguồn phiên bản/collector** và thông tin phân tích để tránh gộp nhầm event.
- Trạng thái thu thập như kết nối lại, mất luồng hoặc quá giới hạn bộ đệm; cần theo dõi cả **chất lượng nguồn dữ liệu**.

### 12.2 Giới hạn cần thiết kế

- **Tính bền vững:** event stream chỉ cung cấp dữ liệu còn trong bộ đệm/phiên; muốn lưu dài hạn phải ghi ra hệ thống riêng, có retention.
- **Gián đoạn:** collector có thể rớt kết nối hoặc daemon restart. Khi kết nối lại có thể thử `--since` theo mốc gần nhất, nhưng do bộ đệm có giới hạn nên **không bảo đảm** thu hồi mọi event đã bỏ lỡ.
- **Trùng lặp:** khi đọc lại một khoảng thời gian có thể nhận event đã xử lý. Bộ thu thập cần hỗ trợ deduplication hoặc xử lý idempotent. Không coi luồng này tự có bảo đảm exactly-once.
- **Thứ tự:** không trộn sự kiện của nhiều Engine rồi suy ra thứ tự nhân quả tuyệt đối chỉ bằng timestamp. Đồng bộ đồng hồ và liên hệ deployment/trace ID khi có.
- **Bảo mật:** Docker socket là API quyền cao, đặc biệt với daemon rootful; không mount socket vào collector một cách tùy tiện hoặc cấp quyền rộng cho người dùng. Chọn cơ chế kết nối an toàn và quyền tối thiểu khả thi.
- **Dữ liệu nhạy cảm:** attributes, label, tên image, tên hệ thống hoặc ID nội bộ có thể tiết lộ kiến trúc. Bảo vệ luồng event, kiểm soát truy cập và lọc dữ liệu trước khi lưu công khai.
- **Tải hệ thống:** lọc từ nguồn khi thích hợp; giới hạn số lượng session và lượng event được đẩy tới nơi nhận, đặc biệt khi hoạt động tự động tạo/xóa nhiều container.

### 12.3 Alert có cơ sở

Một số ví dụ cảnh báo thiết thực:

| Tín hiệu event | Kết hợp gì để tránh báo động sai? | Hành động |
| --- | --- | --- |
| Nhiều lần `die` của cùng container trong thời gian ngắn | `RestartCount`, restart policy, exit code, application logs | Điều tra restart loop, rollback nếu deploy mới gây lỗi |
| `oom` hoặc `OOMKilled` | Mức dùng RAM theo thời gian, limits, kernel logs | Phân tích memory leak/đặt limit |
| `health_status: unhealthy` kéo dài | Endpoint health, app metrics, dependency status | Xác định ảnh hưởng tới readiness và xử lý nguyên nhân |
| `destroy` của volume quan trọng | Lịch sử triển khai, volume name/driver, backup | Điều tra mất dữ liệu và khôi phục theo quy trình |
| Container bất ngờ được tạo ở môi trường production | Nhãn dự án, image digest, audit/deploy records | Xác minh thao tác có được phê duyệt và hợp lệ |
| Tạo/xóa container quá thường xuyên | Scheduler/CI, job loại ngắn hạn, cơ chế auto-scale | Phân biệt hoạt động dự kiến với bất thường |

Một event có thể là **tín hiệu đầu vào** cho alert, nhưng phải có ngữ cảnh workload và các nguồn quan sát khác để kết luận. Không dùng Docker Engine events làm **bằng chứng audit duy nhất** cho yêu cầu pháp lý hoặc truy cứu người thao tác.

## 13. Những hiểu lầm phổ biến

| Nhận định sai | Giải thích đúng |
| --- | --- |
| “`docker events` in không ra gì nghĩa là Docker không chạy.” | Có thể đang chờ event mới; kiểm tra `docker version`, context và tạo event thử. |
| “`docker events --since 1d` trả đủ mọi event một ngày qua.” | Bộ đệm lịch sử hữu hạn; event cũ có thể đã mất. |
| “Có `start` nghĩa là ứng dụng đã sẵn sàng phục vụ.” | `start` chỉ phản ánh container bắt đầu; cần readiness/health và kiểm tra ứng dụng. |
| “Không thấy `die` thì ứng dụng chắc chắn không lỗi.” | Ứng dụng có thể lỗi nghiệp vụ hoặc treo khi PID 1 vẫn chạy. |
| “Container `destroy` nghĩa là volume cũng đã bị xóa.” | Named volume có vòng đời riêng, chỉ xóa khi có thao tác phù hợp. |
| “Event `kill` luôn là OOM hoặc bị tấn công.” | Tín hiệu có thể được gửi trong quy trình stop bình thường; cần xem metadata và bằng chứng khác. |
| “`docker logs` và `docker events` giống nhau.” | Log phản ánh đầu ra chương trình, event phản ánh thay đổi đối tượng Engine. |
| “Theo dõi một Engine là đủ cho cả cluster.” | Mỗi daemon có phạm vi riêng; cần gom nhiều nguồn hoặc quan sát orchestrator. |
| “Sự kiện JSON có trường `name` cố định ở mọi loại event.” | Attributes khác nhau theo loại/action; code parser cần chịu được thiếu trường. |
| “Chỉ cần event là biết ai đã bấm xóa container.” | Engine event không tự cung cấp danh tính người thao tác cho mọi trường hợp; cần audit/CI/SSH log riêng. |

## 14. Câu hỏi tự kiểm tra

1. **`docker events` nhận dữ liệu từ đâu?** Từ Docker daemon của Engine mà CLI đang kết nối qua Engine API.
2. **Khác nhau giữa `docker events` và `docker logs` là gì?** Events phản ánh thay đổi vòng đời đối tượng; logs phản ánh đầu ra ứng dụng được Docker thu thập theo logging driver.
3. **Vì sao cần kiểm tra `docker context show` trước khi theo dõi?** Để biết stream lấy từ Engine nào; hai Engine khác nhau có lịch sử sự kiện riêng.
4. **Lọc chỉ các container `die` như thế nào?** `docker events --filter 'type=container' --filter 'event=die'`.
5. **`--since 10m` có bảo đảm trả toàn bộ event mười phút qua không?** Không, vì daemon chỉ giữ bộ đệm lịch sử hữu hạn.
6. **`--until` có tác dụng gì?** Đặt mốc kết thúc truy vấn thời gian, giúp lệnh chấm dứt sau khoảng yêu cầu.
7. **Trường nào giúp liên kết event của cùng một container?** `Actor.ID`; nên kết hợp ID Engine nếu tổng hợp nhiều daemon.
8. **Container có event `start` nhưng HTTP 500 liên tục, cần làm gì?** Xem application logs, healthcheck, metrics/traces và cấu hình runtime; event `start` không nói ứng dụng khỏe.
9. **Event `oom` hoặc exit code 137 đã đủ kết luận memory leak chưa?** Chưa; cần metric, `OOMKilled`, giới hạn tài nguyên và log phù hợp.
10. **Sự kiện `destroy` của container có xóa named volume không?** Không mặc nhiên; volume cần được quản lý và xóa riêng theo vòng đời của nó.
11. **Khi collector mất kết nối một giờ, dùng `--since 1h` có luôn khôi phục đủ dữ liệu không?** Không; buffer hữu hạn, có nguy cơ thiếu event. Collector phải báo khoảng trống dữ liệu.
12. **Tại sao Docker events không phải hệ thống audit hoàn chỉnh?** Nó không cung cấp đầy đủ danh tính, ngữ cảnh phê duyệt, lưu trữ bất biến và bảo đảm giữ mọi event.

**Ghi nhớ:** `docker events` là công cụ quan sát **các thao tác và chuyển trạng thái của đối tượng trên Docker Engine**. Hãy chọn đúng context, lọc theo type/action/object, đọc ID và timestamp, rồi **tương quan với inspect, logs, metrics và nguồn triển khai** để tìm nguyên nhân. Khi cần lịch sử lâu dài hoặc cảnh báo đáng tin cậy, phải thu thập và lưu event bên ngoài daemon, với khả năng nhận diện mất kết nối và kiểm soát truy cập.

