# Khám phá luồng yêu cầu bằng ứng dụng HotROD

## Mục tiêu

HotROD (Rides on Demand) là ứng dụng mẫu gồm nhiều microservice do dự án Jaeger cung cấp để thực hành truy vết phân tán. Ứng dụng mô phỏng một quy trình điều phối chuyến đi: giao diện nhận yêu cầu, backend gọi các service phụ thuộc để lấy thông tin khách hàng, tìm tài xế và tính tuyến đường. OpenTelemetry instrumentation tạo span xuyên qua các service, còn Jaeger v2 nhận dữ liệu qua OTLP và cho phép quan sát toàn bộ hành trình.

Bài học này hướng dẫn khởi chạy HotROD cùng Jaeger trên máy cá nhân, tạo traffic, tìm trace và đọc các span để hiểu quan hệ service, latency và lỗi. Đây là môi trường thực hành cho module `OBSERVABILITY_TRACING_TOOLING_JAEGER`, nơi Jaeger v2 đóng vai trò backend truy vết, xử lý dữ liệu qua pipeline và cung cấp khả năng truy vấn.

Sau khi hoàn thành, bạn có thể:

- Khởi chạy Jaeger v2 và HotROD bằng Docker Compose.
- Tạo request thực tế trong giao diện HotROD và xác nhận trace đã được gửi qua OTLP.
- Tìm trace theo service, operation và thời gian trong Jaeger UI.
- Đọc timeline, span cha con, attributes, events và trạng thái lỗi.
- Nhận diện các service phụ thuộc, tìm đoạn xử lý chậm và hiểu tác dụng của context propagation.
- Khoanh vùng lỗi khi ứng dụng chạy nhưng trace không xuất hiện trong Jaeger.

## HotROD mô phỏng điều gì?

HotROD là viết tắt của *Rides on Demand*. Ứng dụng có nhiều service và được instrument bằng OpenTelemetry API/SDK. Nó được thiết kế để người học quan sát kiến trúc qua dependency diagram, xem timeline và lỗi của request, tìm nguồn gây latency hoặc thiếu concurrency, đồng thời khám phá logging có ngữ cảnh và baggage propagation.

Các service thường xuất hiện trong trace hoặc dependency view gồm `frontend`, `customer`, `driver` và `route`; tùy luồng dữ liệu, có thể thấy thêm các dependency như `mysql` hoặc `redis-manual`. `frontend` là điểm vào của request từ trình duyệt. Các service phía sau thực hiện những phần việc khác nhau của quy trình điều phối. Sơ đồ dưới đây là mô hình khái niệm để định hướng khi đọc trace; thứ tự span cụ thể phụ thuộc request và phiên bản demo đang chạy.

```mermaid
flowchart TD
    U[Trình duyệt người dùng] --> F[frontend]
    F --> C[customer]
    C --> DB[(mysql)]
    F --> D[driver]
    D --> R[(redis hoặc dữ liệu driver)]
    F --> RT[route]
    RT --> F
    D --> F
    F --> U
```

Khi người dùng gửi yêu cầu điều phối, `frontend` tiếp nhận request rồi gọi các dependency cần thiết để lấy thông tin khách hàng, dữ liệu tài xế và thông tin tuyến đường. Những lời gọi HTTP hoặc RPC được instrument có thể tạo các span client ở phía gọi và span server ở phía nhận. Nhờ context propagation, các span này liên kết với cùng hành trình trace, giúp người vận hành lần từ request ban đầu tới operation chậm hoặc lỗi.

HotROD là ứng dụng minh họa instrumentation và tracing. Nó không đại diện cho một hệ thống production hoàn chỉnh, cũng không nhằm dạy cách thiết kế nghiệp vụ gọi xe. Hãy tập trung vào những tín hiệu quan sát được: service nào tham gia, span nào gọi span nào, thời gian được tiêu tốn ở đâu và context được truyền như thế nào.

## Chuẩn bị môi trường cục bộ

Bạn cần:

- Docker Desktop hoặc Docker Engine đang hoạt động.
- Docker Compose v2, dùng lệnh `docker compose`.
- Git để lấy repository Jaeger chứa ví dụ HotROD.
- Kết nối Internet trong lần tải source và container image đầu tiên.
- Các cổng localhost `8080` (HotROD), `16686` (Jaeger UI), `4317` (OTLP gRPC) và `4318` (OTLP HTTP) chưa bị chương trình khác chiếm.

Không cần cài Go nếu chỉ chạy bản HotROD đóng gói trong container. Nếu muốn đọc hoặc sửa mã nguồn demo, bạn sẽ cần Go toolchain phù hợp với phiên bản source.

### Lấy ví dụ HotROD

Mở PowerShell hoặc terminal và clone repository chính thức:

```powershell
git clone https://github.com/jaegertracing/jaeger.git jaeger
Set-Location .\jaeger\examples\hotrod
```

Thư mục `examples/hotrod` có Docker Compose file dùng để chạy Jaeger backend và HotROD trên cùng một network. Compose file hiện hành hỗ trợ biến `JAEGER_VERSION` và `HOTROD_VERSION` để chọn image version. Đối với bài học, hãy ghim phiên bản Jaeger v2 cụ thể thay vì phụ thuộc vào tag `latest`:

```powershell
$env:JAEGER_VERSION = "2.23.0"
docker compose config
```

Lệnh `docker compose config` hiển thị cấu hình đã nội suy biến môi trường. Kiểm tra image Jaeger dùng tag mong muốn và HotROD có image hợp lệ trước khi khởi động. Compose file có thể mặc định `HOTROD_VERSION` về `latest`; nếu cần tái lập tuyệt đối, hãy chọn một tag HotROD đã phát hành và đặt biến này theo hướng dẫn trong README của đúng source đang dùng. Không giả định hai image có cùng số phiên bản.

Nếu dùng Bash hoặc Zsh, thiết lập biến và kiểm tra cấu hình tương đương:

```bash
export JAEGER_VERSION=2.23.0
docker compose config
```

## Khởi chạy Jaeger v2 và HotROD

Trong thư mục `examples/hotrod`, chạy:

```powershell
docker compose up
```

Compose tải image nếu máy chưa có, tạo network dùng chung rồi khởi động Jaeger và các thành phần HotROD. HotROD được cấu hình gửi trace tới OTLP HTTP endpoint `http://jaeger:4318` trên network Compose. Tên `jaeger` được Docker Compose phân giải thành địa chỉ service container.

Giữ terminal mở để quan sát log khởi động. Khi các container đã sẵn sàng, mở hai địa chỉ sau:

| Thành phần | Địa chỉ cục bộ | Mục đích |
|---|---|---|
| HotROD | `http://localhost:8080` | Tạo request từ giao diện demo |
| Jaeger UI | `http://localhost:16686` | Tìm và phân tích trace |

Các cổng OTLP `4317` và `4318` được công bố để ứng dụng khác trên máy có thể gửi trace vào Jaeger. HotROD trong Compose sử dụng tên service nội bộ `jaeger`, không sử dụng `localhost` để gọi backend. Trong container, `localhost` chỉ chính container đó; dùng nhầm địa chỉ này là nguyên nhân phổ biến khiến ứng dụng không export được trace.

Kiểm tra trạng thái trong một terminal khác:

```powershell
docker compose ps
```

Nếu một service liên tục restart hoặc thoát, xem log riêng của service đó:

```powershell
docker compose logs --tail 100 jaeger
docker compose logs --tail 100 hotrod
```

Tên service phải khớp với tên trong Compose file. Nếu file được cập nhật ở một revision khác, kiểm tra danh sách service bằng `docker compose config --services`.

## Tạo request và sinh trace

1. Mở `http://localhost:8080`.
2. Chọn một khách hàng có sẵn trong giao diện.
3. Thực hiện hành động điều phối chuyến đi theo hướng dẫn trên trang.
4. Chờ kết quả hiển thị, ví dụ thông tin tài xế được chọn và thời gian dự kiến.
5. Thực hiện thêm một số request với khách hàng hoặc điều kiện khác để tạo nhiều trace có thể so sánh.

Mỗi thao tác tạo một request mới ở `frontend`. Khi các service gọi nhau và export span thành công, Jaeger nhận các span qua OTLP và lưu vào backend đang chạy. HotROD có thể tạo liên kết từ request trong giao diện demo tới trace tương ứng trong Jaeger UI. Nếu liên kết không mở được do Jaeger UI không ở địa chỉ mặc định, kiểm tra tùy chọn cấu hình địa chỉ UI của ứng dụng (`-j`) theo README HotROD.

Đừng chỉ tạo một request rồi kết luận toàn bộ hệ thống hoạt động. Hãy tạo nhiều request để thấy các trace khác nhau, sau đó thử lặp lại cùng một thao tác để so sánh latency. Trace có thể khác nhau về số span vì nhánh xử lý và các dependency được gọi có thể thay đổi.

## Tìm trace trong Jaeger UI

Mở `http://localhost:16686` và làm theo các bước:

1. Trong trang Search, chọn service `frontend` nếu đó là điểm vào request.
2. Chọn khoảng thời gian có chứa request vừa gửi, chẳng hạn Last 15 minutes.
3. Để trống operation ở lần tìm đầu tiên hoặc chọn operation được hiển thị trong danh sách.
4. Nhấn Find Traces để tải kết quả.
5. Chọn trace có thời gian gần với thao tác vừa thực hiện.
6. Mở trace và xem timeline cùng thông tin chi tiết của từng span.

Nếu không thấy `frontend`, thử làm mới trang và xác nhận HotROD đã gửi request sau khi Jaeger sẵn sàng. Kiểm tra service filter, time range và log exporter trước khi thay đổi cấu hình backend.

### Đọc timeline

Trace view trình bày các span theo trục thời gian. Mỗi hàng là một operation; vị trí bắt đầu và chiều dài thanh biểu thị thời điểm bắt đầu và thời lượng. Các span lồng nhau cho thấy quan hệ thực thi cha con. Khi mở một span, xem các trường:

- **Service và operation:** thành phần thực hiện công việc và tên operation.
- **Start time và duration:** thời điểm bắt đầu và thời lượng của span.
- **Span kind:** vai trò như server hoặc client nếu instrumentation cung cấp.
- **Parent:** span cha trực tiếp, giúp hiểu cấu trúc lời gọi.
- **Attributes:** metadata như HTTP method, route, status code hoặc thông tin RPC.
- **Events và status:** sự kiện trong vòng đời span và trạng thái operation.
- **Resource:** metadata nhận diện service phát ra telemetry, đặc biệt `service.name`.

Hãy bắt đầu từ span gốc hoặc span server ở `frontend`, sau đó lần theo các span con. Một lời gọi service thường có span client ở bên gọi và span server ở bên nhận. Nếu context được truyền đúng, chúng liên hệ trong cùng trace. Nếu trace có các nhánh chạy song song, những span có thời gian chồng lấn có thể giúp giải thích vì sao tổng latency không bằng tổng thời lượng từng operation.

### Tìm nguồn gây chậm

Một quy trình phân tích thực tế:

1. Chọn trace có tổng duration cao hơn các request cùng loại.
2. Xác định khoảng thời gian chiếm phần lớn timeline.
3. Mở span dài nhất và xem các span con, attributes và events.
4. Kiểm tra đó là thời gian xử lý nội bộ, thời gian chờ dependency hay khoảng chờ do concurrency.
5. So sánh với một trace nhanh hơn của cùng operation.
6. Xác định service hoặc dependency có bằng chứng rõ ràng nhất về latency.

Span dài nhất không nhất thiết là nguyên nhân gốc. Một span cha thường bao trùm thời gian của span con; cộng duration của cha với con sẽ đếm trùng thời gian. Hãy xem critical path, quan hệ lồng nhau và các khoảng chờ trước khi quy kết lỗi cho một service.

HotROD được thiết kế để giúp phát hiện nguồn latency và tình trạng thiếu concurrency. Hãy so sánh nhiều trace, quan sát các đoạn xử lý tuần tự và song song, rồi kiểm tra dependency cụ thể trước khi đưa ra kết luận.

## Khám phá service dependency

Jaeger có thể xây dựng dependency view từ các span đã lưu. Trong HotROD, sơ đồ này giúp nhận ra những service tham gia vào request và những lời gọi giữa chúng. Tên service thường gặp gồm `frontend`, `customer`, `driver` và `route`; một số dependency dữ liệu như `mysql` hoặc `redis-manual` có thể xuất hiện tùy instrumentation và cấu hình demo.

Hãy dùng dependency view để trả lời:

- Service nào nhận request từ trình duyệt?
- `frontend` phụ thuộc vào service nào để hoàn tất điều phối?
- Dependency nào được gọi trong nhiều trace?
- Một service có xuất hiện trong trace lỗi hoặc trace chậm không?
- Dependency graph có thay đổi sau khi thực hiện các request khác nhau không?

Dependency graph là góc nhìn tổng hợp từ dữ liệu đã quan sát, không phải bằng chứng rằng mọi request đều đi qua mọi cạnh. Một cạnh thể hiện quan hệ được thấy trong các trace; hãy mở trace cụ thể để xác nhận chuỗi gọi và thứ tự thực tế. Nếu service không xuất hiện, có thể chưa có request đi qua nó trong khoảng dữ liệu được lưu hoặc span tương ứng đã bị sampling/lọc.

## Baggage, logging và ngữ cảnh của request

HotROD còn minh họa baggage propagation và logging có ngữ cảnh. Baggage là metadata được truyền cùng context qua ranh giới service. Khi một giá trị baggage được thiết lập ở service đầu vào và các service sau nhận được giá trị đó, người học có thể quan sát cách metadata theo request đi xuyên qua hệ thống và hỗ trợ phân tích tình trạng contention hoặc thời gian xử lý.

Baggage không thay thế span attributes. Baggage được propagation qua các service; span attributes mô tả operation cụ thể đã được ghi nhận. Chỉ đưa các giá trị cần thiết vào baggage vì chúng có thể được truyền tới nhiều thành phần và làm tăng dữ liệu trên đường truyền. Không đưa mật khẩu, token, thông tin cá nhân hoặc dữ liệu nhạy cảm vào baggage hay span.

Log có ngữ cảnh giúp liên hệ thông điệp log với service và request đang xử lý. Khi điều tra, dùng timestamp, service name và trace context để đối chiếu log với span. Không giả định mọi dòng log đều chứa Trace ID; việc ghi trace context vào log phụ thuộc cách ứng dụng cấu hình logging.

## Thực hành có hướng dẫn

### Bài 1: theo dấu một request bình thường

1. Khởi chạy stack và chờ tất cả container sẵn sàng.
2. Tạo một request từ HotROD.
3. Tìm trace mới nhất của `frontend` trong Jaeger.
4. Ghi Trace ID, tổng duration và danh sách service xuất hiện.
5. Chọn một span client và tìm span server tương ứng ở service đích.
6. Mô tả đường đi từ frontend tới các dependency bằng các span quan sát được.

**Kết quả mong đợi:** có thể giải thích request được chia thành những operation nào và context liên kết chúng ra sao.

### Bài 2: so sánh hai request

1. Gửi hai request cùng loại, ghi lại thời điểm thực hiện.
2. Tìm hai trace và so sánh tổng duration.
3. So sánh duration của các operation chính và số lượng span.
4. Tìm dependency có thời gian xử lý khác biệt lớn nhất.
5. Nêu giả thuyết về nguyên nhân và bằng chứng cần kiểm tra tiếp.

**Kết quả mong đợi:** phân biệt được span dài do xử lý, chờ dependency hoặc do cấu trúc gọi song song.

### Bài 3: truy vết lỗi

HotROD hỗ trợ quan sát request và lỗi trong demo. Tạo hoặc chọn một trường hợp lỗi mà ứng dụng cung cấp, sau đó tìm trace tương ứng. Kiểm tra span có status lỗi, event hoặc attributes mô tả lỗi hay không. Xác định service đầu tiên ghi nhận lỗi và lần theo các span trước đó để tìm dependency liên quan.

Không suy luận rằng mọi lỗi hiển thị trên giao diện đều nhất thiết tạo một span có status ERROR. Cách ghi status phụ thuộc instrumentation và vị trí lỗi được xử lý. Nếu không thấy status lỗi, kiểm tra attributes, events và log có ngữ cảnh.

### Bài 4: quan sát ảnh hưởng của baggage

1. Mở các trace có baggage được demo truyền qua service.
2. Chọn một span ở frontend và một span ở service downstream.
3. Kiểm tra metadata liên quan được ghi trên span hoặc log.
4. Xác định metadata nào được propagation và metadata nào chỉ thuộc operation hiện tại.
5. Giải thích cách thông tin theo request có thể hỗ trợ phân tích contention.

**Kết quả mong đợi:** hiểu vai trò của context propagation và giới hạn của baggage trong điều tra phân tán.

## Chẩn đoán khi HotROD không gửi trace

Ứng dụng có thể hiển thị kết quả nghiệp vụ dù telemetry export gặp lỗi. Khi đó, tách kiểm tra giao diện HotROD khỏi đường gửi trace.

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| HotROD không mở được | Container chưa chạy hoặc cổng 8080 bị chiếm | `docker compose ps`, log `hotrod` và kiểm tra port mapping |
| Jaeger UI không mở được | Jaeger chưa sẵn sàng hoặc cổng 16686 bị chiếm | `docker compose ps`, log `jaeger` và kiểm tra port mapping |
| HotROD chạy nhưng không có service `frontend` | Exporter chưa gửi được span | Kiểm tra `OTEL_EXPORTER_OTLP_ENDPOINT`, log app và log Jaeger |
| OTLP export báo connection refused | Endpoint hoặc port sai, receiver chưa lắng nghe | Kiểm tra endpoint nội bộ `http://jaeger:4318` và trạng thái Jaeger |
| Container HotROD dùng `localhost:4318` | `localhost` trỏ về chính container HotROD | Dùng DNS service `jaeger` trên network Compose |
| Có service nhưng không thấy trace vừa tạo | Time range hoặc service filter không đúng | Mở rộng khoảng thời gian, chọn `frontend`, làm mới kết quả |
| Chỉ thấy một phần service | Một nhánh chưa được gọi, context propagation hoặc export gặp lỗi | Mở trace, xem span lỗi và kiểm tra log service downstream |
| Trace biến mất sau khi restart Jaeger | Demo mặc định dùng memory storage | Gửi request mới; dữ liệu cũ không được kỳ vọng tồn tại sau restart |

Quy trình kiểm tra theo thứ tự:

1. Chạy `docker compose ps` để xác nhận Jaeger và HotROD đều ở trạng thái running.
2. Xem log HotROD để xác nhận server frontend khởi động và request được nhận.
3. Xem log Jaeger để tìm lỗi receiver, OTLP hoặc storage.
4. Kiểm tra Compose environment để chắc chắn HotROD gửi tới `http://jaeger:4318`.
5. Xác nhận hai service cùng tham gia network Compose và Jaeger publish cổng OTLP.
6. Trong Jaeger UI, chọn đúng service và mở rộng time range.
7. Tạo request mới để xác minh sau khi khắc phục.

Nếu dùng image `latest`, Compose có thể tiếp tục chạy image cũ đã có trong local cache. Ghim `JAEGER_VERSION` và `HOTROD_VERSION` theo bản phát hành tương thích, rồi chủ động pull image khi cần cập nhật. Không xóa volume hoặc storage production để xử lý một lỗi tìm kiếm trong môi trường local.

## Dừng môi trường và dọn dẹp

Trong terminal đang chạy `docker compose up`, nhấn `Ctrl+C` để dừng stack. Sau đó, trong thư mục `examples/hotrod`, chạy:

```powershell
docker compose down
```

Lệnh này dừng và xóa các container cùng network do Compose tạo. Với cấu hình demo mặc định dùng memory storage, trace trong tiến trình không được giữ lại sau khi container kết thúc. Nếu đã thay đổi Compose file để gắn volume hoặc dùng backend ngoài, hãy kiểm tra tài nguyên đó trước khi dọn dẹp.

## Tiêu chí hoàn thành

- [ ] Jaeger v2 và HotROD khởi động thành công bằng Docker Compose.
- [ ] Giao diện HotROD mở được trên localhost:8080.
- [ ] Jaeger UI mở được trên localhost:16686.
- [ ] Đã tạo nhiều request từ giao diện demo.
- [ ] Tìm được trace của `frontend` trong Jaeger.
- [ ] Đọc được ít nhất một span client và span server liên quan.
- [ ] Xác định được các service xuất hiện trong một request cụ thể.
- [ ] So sánh được latency giữa hai trace và đưa ra nhận định có bằng chứng.
- [ ] Biết kiểm tra OTLP endpoint và log khi trace không xuất hiện.
- [ ] Dừng stack và dọn dẹp bằng Docker Compose.

## Tài liệu tham khảo

- [Jaeger v2 Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/) — chạy Jaeger và HotROD bằng Docker Compose.
- [HotROD README](https://github.com/jaegertracing/jaeger/blob/main/examples/hotrod/README.md) — tính năng demo, cách chạy, metrics và liên kết từ request tới trace.
- [HotROD Docker Compose](https://github.com/jaegertracing/jaeger/blob/main/examples/hotrod/docker-compose.yml) — image version, port mapping, network và OTLP endpoint.
- [Jaeger v2 Features](https://www.jaegertracing.io/docs/2.23/features/) — trace view, dependency graphs và khả năng phân tích dữ liệu truy vết.
