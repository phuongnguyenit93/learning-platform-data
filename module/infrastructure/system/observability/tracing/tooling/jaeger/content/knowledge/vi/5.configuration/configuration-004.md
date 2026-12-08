# Khai báo kho dữ liệu và tham chiếu tên kho từ phía ghi, đọc

Jaeger cần một kho dữ liệu để lưu trace và phục vụ truy vấn. Trong Jaeger v2, cấu hình storage được tổ chức theo tên logic: phần khai báo backend tạo một hoặc nhiều kho có tên, exporter ghi trace tham chiếu tên kho đích, còn Jaeger Query tham chiếu tên kho cần đọc. Cách tổ chức này tách chi tiết kết nối lưu trữ khỏi pipeline nhận OTLP và giúp một cấu hình quản lý nhiều backend theo vai trò.

Điểm cần giữ nhất quán là tên kho được dùng ở cả hai phía. Nếu exporter ghi vào kho `traces_primary` nhưng Jaeger Query đọc từ `traces_archive`, trace vẫn có thể được tiếp nhận và ghi thành công nhưng không xuất hiện trong màn hình tìm kiếm thông thường. Bài viết giải thích cấu trúc cấu hình Jaeger v2, cách khai báo backend, cách nối tham chiếu ghi/đọc và cách kiểm tra khi dữ liệu không được truy vấn như mong đợi.

## 1. Phân biệt khai báo backend và tham chiếu kho

Trong Jaeger v2, phần cấu hình storage có ba vai trò:

1. **Khai báo backend:** mô tả loại kho và thông tin kết nối hoặc tùy chọn của nó. Ví dụ, một backend thử nghiệm có thể lưu trace trong bộ nhớ; môi trường production thường dùng backend lưu trữ bền vững được bản phân phối hỗ trợ.
2. **Tham chiếu từ phía ghi:** exporter nhận trace từ pipeline và chỉ định tên kho sẽ nhận dữ liệu.
3. **Tham chiếu từ phía đọc:** Jaeger Query chỉ định kho chứa trace mà nó cần tìm kiếm và đọc chi tiết.

Sơ đồ khái quát:

```mermaid
flowchart TB
    A["OTLP receiver"] --> B["Trace pipeline"]
    B --> C["Jaeger storage exporter"]
    D["jaeger_storage extension"] --> E["Backend được khai báo<br/>name: traces_primary"]
    C -->|"trace_storage: traces_primary"| E
    F["Jaeger Query extension"] -->|"storage.traces: traces_primary"| E
    E --> G["Jaeger UI / API truy vấn"]
```

Tên `traces_primary` trong sơ đồ là bí danh do người vận hành đặt trong cấu hình. Nó không nhất thiết là tên database, tên cluster hay tên Service Kubernetes. Backend bên dưới mới chứa loại storage và chi tiết kết nối. Exporter và Query dùng bí danh để cùng trỏ tới backend đã khai báo.

Cấu trúc này giúp thay đổi backend mà không phải thay đổi logic instrumentation của ứng dụng. Ứng dụng vẫn gửi OTLP đến receiver; pipeline vẫn export qua exporter; phần cấu hình backend quyết định trace được lưu ở đâu và Query đọc từ đâu.

## 2. Các thành phần cấu hình storage trong Jaeger v2

Một cấu hình Jaeger v2 thường dùng các thành phần sau:

| Thành phần | Vai trò | Phần tham chiếu quan trọng |
|---|---|---|
| `jaeger_storage` extension | Khai báo các backend lưu trữ theo tên logic | `backends` |
| Backend name | Bí danh của một cấu hình storage | Ví dụ `traces_primary` |
| Backend implementation | Loại kho cụ thể và cấu hình của nó | Ví dụ `memory` trong cấu hình thử nghiệm |
| `jaeger_storage_exporter` | Ghi trace từ Collector pipeline vào storage | `trace_storage` |
| `jaeger_query` extension | Cung cấp truy vấn trace | `storage.traces` |

Phần khai báo backend thường nằm trong `extensions.jaeger_storage.backends`. Mỗi key dưới `backends` là tên kho mà các thành phần khác có thể tham chiếu. Bên dưới key đó là cấu hình của implementation storage tương ứng.

Phía ghi dùng exporter `jaeger_storage_exporter` với trường `trace_storage`. Phía đọc dùng extension `jaeger_query` với trường `storage.traces`. Cả hai trường này phải trỏ tới cùng tên backend nếu mục tiêu là đọc lại dữ liệu vừa được ghi vào kho đó.

Không nhầm tên component với tên backend. `jaeger_storage` là extension quản lý cấu hình storage; `jaeger_storage_exporter` là exporter ghi dữ liệu; `jaeger_query` là extension truy vấn. `traces_primary` chỉ là tên kho do cấu hình định nghĩa. Việc đổi tên alias yêu cầu cập nhật mọi nơi đang tham chiếu alias đó.

## 3. Ví dụ tối thiểu với backend memory

Ví dụ sau dùng backend `memory` để minh họa cách khai báo một kho có tên `traces_primary`, rồi tham chiếu tên đó từ exporter ghi và Query đọc:

```yaml
extensions:
  jaeger_storage:
    backends:
      traces_primary:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: traces_primary

receivers:
  otlp:
    protocols:
      grpc:
      http:

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_primary

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [jaeger_storage_exporter]
```

Cấu hình này thể hiện mối liên hệ giữa các thành phần:

- `extensions.jaeger_storage.backends.traces_primary` tạo backend có tên `traces_primary`.
- `memory` chọn implementation lưu trace trong bộ nhớ; `max_traces` giới hạn số trace được giữ theo cấu hình backend.
- `exporters.jaeger_storage_exporter.trace_storage` trỏ exporter tới backend `traces_primary`.
- `extensions.jaeger_query.storage.traces` trỏ Query tới cùng backend `traces_primary`.
- `service.extensions` kích hoạt các extension được cấu hình.
- `service.pipelines.traces` nối OTLP receiver với exporter ghi trace.

Backend memory hữu ích cho thử nghiệm, học cấu trúc cấu hình hoặc kiểm tra pipeline đầu cuối. Dữ liệu chỉ tồn tại trong bộ nhớ của tiến trình; khi Jaeger khởi động lại, dữ liệu có thể mất. Đây không phải lựa chọn lưu trữ bền vững cho production. Khi triển khai thực tế, thay implementation memory bằng backend bền vững được image Jaeger v2 đang sử dụng hỗ trợ, đồng thời cấu hình endpoint, xác thực, TLS, index và chính sách lưu giữ theo yêu cầu vận hành.

Tên alias vẫn có thể giữ nguyên khi đổi implementation, miễn là các tham chiếu ghi và đọc cùng trỏ tới alias đó. Nhờ vậy, thay đổi backend không buộc ứng dụng thay đổi endpoint OTLP hay tên service.

## 4. Tham chiếu kho từ phía ghi

Exporter là thành phần ghi trace từ pipeline Collector vào storage. Trong Jaeger v2, `jaeger_storage_exporter` nhận tên kho qua `trace_storage`. Giá trị của trường này phải khớp với một key đã khai báo trong `jaeger_storage.backends`.

Ví dụ, nếu backend được khai báo như sau:

```yaml
extensions:
  jaeger_storage:
    backends:
      traces_primary:
        memory:
          max_traces: 100000
```

thì exporter tham chiếu bằng:

```yaml
exporters:
  jaeger_storage_exporter:
    trace_storage: traces_primary
```

Nếu `trace_storage` trỏ tới alias không tồn tại, cấu hình không thể liên kết exporter với backend hợp lệ. Nếu có nhiều backend, phải chọn rõ backend nhận trace. Không nên dùng tên gần giống hoặc tự suy luận rằng exporter sẽ tự chọn backend đầu tiên.

Pipeline trace cần liệt kê exporter trong `service.pipelines.traces.exporters`. Chỉ khai báo exporter mà không nối nó vào pipeline thì dữ liệu nhận từ receiver sẽ không đi qua exporter đó. Tương tự, chỉ định `trace_storage` không tự tạo backend; backend vẫn phải được khai báo và extension quản lý storage phải được kích hoạt.

Trong vận hành, cần phân biệt lỗi cấu hình với lỗi ghi dữ liệu. Lỗi cấu hình thường khiến Jaeger không khởi động hoặc pipeline không được xây dựng. Lỗi ghi dữ liệu có thể xuất hiện sau khi tiến trình chạy, ví dụ backend không kết nối được, hết dung lượng, từ chối xác thực hoặc gặp lỗi index. Hãy kiểm tra log exporter và metric Collector để xác định trace đã tới bước ghi hay chưa.

## 5. Tham chiếu kho từ phía đọc

Jaeger Query cần biết backend nào chứa trace để thực hiện tìm kiếm và tải chi tiết trace. Trong cấu hình Jaeger v2, extension `jaeger_query` dùng trường `storage.traces` để tham chiếu kho trace.

Ví dụ:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: traces_primary
```

Nếu exporter ghi vào `traces_primary` và Query cũng đọc `traces_primary`, dữ liệu có thể được truy vấn qua Jaeger Query sau khi backend hoàn tất thao tác ghi và index theo cơ chế của nó. Nếu Query đọc một backend khác, UI có thể hiển thị không có kết quả dù pipeline ghi vẫn hoạt động.

Phía đọc còn phụ thuộc backend có hỗ trợ các thao tác mà Jaeger Query cần hay không. Khả năng tìm kiếm theo service, operation, tag, thời gian hoặc các trường khác có thể khác nhau giữa các storage implementation và cấu hình index. Không nên giả định mọi backend đều hỗ trợ cùng một tập truy vấn hoặc có độ trễ index giống nhau.

Nếu cấu hình có thêm kho archive hoặc một backend chuyên cho dữ liệu khác, cần xác định rõ vai trò của từng kho và trường truy vấn tương ứng mà bản Jaeger v2 hỗ trợ. Không tự thêm trường cấu hình chỉ dựa trên tên gọi; hãy kiểm tra schema và component của đúng phiên bản Jaeger v2 đang triển khai. Với bài toán trace thông thường, hãy bắt đầu bằng một kho trace chính được dùng chung ở cả phía ghi và đọc.

## 6. Dùng nhiều backend và đặt tên rõ nghĩa

Jaeger v2 cho phép định nghĩa nhiều backend theo tên khác nhau. Cách này hữu ích khi cần tách môi trường thử nghiệm, tách dữ liệu theo miền vận hành hoặc chuyển đổi backend có kiểm soát. Tuy nhiên, định nghĩa nhiều backend không tự động sao chép dữ liệu giữa chúng. Mỗi exporter và Query chỉ làm việc với backend mà cấu hình tham chiếu.

Ví dụ khái niệm về hai backend:

| Alias | Vai trò dự kiến | Thành phần tham chiếu |
|---|---|---|
| `traces_primary` | Kho trace đang hoạt động | Exporter ghi và Query đọc trace hiện hành |
| `traces_archive` | Kho lưu trữ riêng nếu deployment có cấu hình hỗ trợ | Thành phần ghi/đọc archive tương ứng |

Tên alias nên mô tả vai trò, không nên mã hóa hostname hoặc mật khẩu. Những tên như `traces_primary`, `traces_archive` hoặc `traces_test` giúp người vận hành hiểu mục đích của backend khi đọc cấu hình. Nếu đổi alias, hãy tìm và cập nhật tất cả tham chiếu trong exporter, Query và các thành phần liên quan.

Tránh khai báo hai alias cùng trỏ tới một backend với mục đích làm dự phòng nhưng không có quy trình đồng bộ hoặc failover thực sự. Alias chỉ là tên tham chiếu; nó không cung cấp replication, backup, phân vùng dữ liệu hoặc chuyển đổi dự phòng. Những khả năng này phải được cấu hình ở backend hoặc ở kiến trúc lưu trữ bên ngoài.

Trong môi trường nhiều tenant, không dùng alias như cơ chế phân quyền. Việc tách backend bằng tên không tự xác thực tenant hoặc ngăn truy cập chéo. Cần kết hợp xác thực, phân quyền, cấu hình endpoint và cơ chế cô lập mà storage backend hỗ trợ.

## 7. Chọn backend và cấu hình kết nối

Backend phù hợp phụ thuộc quy mô trace, yêu cầu thời gian lưu giữ, năng lực vận hành và các component được đóng gói trong Jaeger v2 image. Khi chọn backend, đánh giá:

- **Tính bền vững:** dữ liệu có cần tồn tại qua restart hoặc mất node không?
- **Dung lượng và retention:** lưu lượng span mỗi giây, kích thước trace và thời gian lưu giữ cần bao lâu?
- **Tìm kiếm và index:** truy vấn theo service, operation, tag và thời gian có đáp ứng độ trễ mong muốn không?
- **Khả năng mở rộng:** backend có đáp ứng tăng trưởng về ghi, đọc và dung lượng không?
- **Độ sẵn sàng:** có replication, backup, restore và quy trình phục hồi không?
- **Bảo mật:** có TLS, xác thực, quản lý secret và phân quyền theo yêu cầu không?
- **Tương thích:** Jaeger v2 distribution đang chạy có chứa storage component và exporter tương ứng không?

Không nên coi mọi cấu hình storage của Jaeger phiên bản cũ là có thể sao chép nguyên trạng sang Jaeger v2. Jaeger v2 sử dụng kiến trúc Collector và các component được đóng gói theo distribution; tên component, schema và tùy chọn có thể phụ thuộc phiên bản. Trước khi đưa backend vào production, kiểm tra tài liệu cấu hình của đúng bản phát hành và xác nhận component có trong image đang chạy.

Thông tin nhạy cảm như mật khẩu, token và chứng chỉ không nên ghi trực tiếp vào file cấu hình được commit. Dùng secret store hoặc cơ chế inject secret của nền tảng, giới hạn quyền đọc file và bảo vệ biến môi trường. Khi cấu hình TLS, xác minh cả chứng chỉ phía server lẫn CA tin cậy; không tắt xác minh TLS chỉ để làm cho kết nối thử nghiệm hoạt động.

Với backend bên ngoài, endpoint DNS, cổng, network policy và firewall phải cho phép Jaeger truy cập. Trong Kubernetes, Service name cần đúng namespace và port. Nếu backend yêu cầu index hoặc schema migration, thực hiện theo hướng dẫn của backend trước khi bật exporter và Query.

## 8. Cấu hình trong Kubernetes

Trong Kubernetes, cấu hình Jaeger v2 thường được cung cấp qua ConfigMap hoặc cơ chế cấu hình do chart/operator triển khai. Secret chứa thông tin xác thực nên được quản lý riêng. Pod Jaeger cần mount đúng file cấu hình, nhận đúng biến môi trường và có quyền truy cập backend.

Một quy trình triển khai điển hình:

1. Chuẩn bị backend storage và xác nhận Jaeger pod có thể phân giải DNS, kết nối đúng port.
2. Tạo cấu hình Jaeger v2 với alias backend rõ ràng.
3. Khai báo cùng alias ở `jaeger_storage_exporter.trace_storage` và `jaeger_query.storage.traces`.
4. Mount cấu hình vào container Jaeger và bảo đảm lệnh khởi động sử dụng đúng file.
5. Cấp secret và CA certificate qua cơ chế an toàn; không đưa credential vào ConfigMap công khai.
6. Kiểm tra log khởi động để xác nhận storage extension, exporter và Query extension được tạo thành công.
7. Gửi trace thử nghiệm qua OTLP, sau đó tìm trace trên Jaeger UI để xác minh đường ghi và đọc.

Nếu cấu hình được cập nhật qua ConfigMap, không phải mọi tiến trình đều tự nạp lại cấu hình khi file thay đổi. Có thể cần rollout restart hoặc cơ chế reload được hỗ trợ. Sau rollout, kiểm tra pod mới đã dùng đúng cấu hình và backend vẫn giữ dữ liệu cũ theo kỳ vọng.

Cần cấp resource request/limit phù hợp cho Jaeger và storage client. Backend chậm có thể làm queue tăng, gây áp lực bộ nhớ hoặc tăng độ trễ export. Theo dõi tài nguyên của Jaeger cùng metric backend để xác định nút thắt nằm ở Collector, mạng hay storage.

## 9. Chẩn đoán lỗi khi ghi và đọc không khớp

Khi trace không xuất hiện trên Jaeger UI, hãy kiểm tra từng bước theo thứ tự thay vì chỉ xem trạng thái pod:

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Jaeger không khởi động | Alias backend không tồn tại, component không có trong image hoặc schema sai | Đọc lỗi cấu hình trong log khởi động; đối chiếu tên backend và component |
| Receiver nhận trace nhưng exporter không ghi | Exporter tham chiếu sai `trace_storage`, backend không kết nối được hoặc từ chối xác thực | Kiểm tra log exporter, endpoint, TLS, credential và metric lỗi export |
| Exporter ghi thành công nhưng UI không tìm thấy trace | Query tham chiếu alias khác hoặc backend index chưa sẵn sàng | So sánh `trace_storage` với `storage.traces`; kiểm tra trạng thái index |
| Chỉ một số trace xuất hiện | Sampling, filter, queue đầy hoặc lỗi ghi theo thời điểm | Kiểm tra sampling processor, số span drop, retry và queue |
| Truy vấn chậm hoặc timeout | Backend quá tải, index thiếu, mạng chậm hoặc thời gian lưu giữ/dung lượng không phù hợp | Kiểm tra metric backend, index, latency và tài nguyên |
| Mất dữ liệu sau restart | Đang dùng memory backend hoặc storage không bền vững | Xác nhận loại backend và chính sách persistence |

Một phép kiểm tra quan trọng là so sánh alias ở hai phía:

```yaml
# Phía ghi
exporters:
  jaeger_storage_exporter:
    trace_storage: traces_primary

# Phía đọc
extensions:
  jaeger_query:
    storage:
      traces: traces_primary
```

Hai giá trị phải trùng với key được khai báo trong `jaeger_storage.backends`. Nếu chúng khác nhau, sửa alias hoặc cấu hình lại vai trò của từng backend theo thiết kế. Sau khi thay đổi, xác nhận exporter đã ghi vào backend đích và Query đọc cùng backend đó.

Để khoanh vùng sâu hơn, gửi một trace thử nghiệm có trace ID đã biết. Xác nhận SDK export thành công tới receiver, pipeline có gọi exporter, backend xác nhận ghi dữ liệu, rồi Query tìm đúng trace ID hoặc service trong khoảng thời gian tương ứng. Nếu exporter báo thành công nhưng không tìm được trace, kiểm tra alias phía đọc, index và clock/time range. Nếu exporter báo lỗi, kiểm tra kết nối, xác thực, TLS, quyền ghi và giới hạn backend.

## 10. Quy tắc quản lý cấu hình storage

Để tránh sai lệch giữa các thành phần, hãy duy trì một quy ước quản lý:

- Mỗi backend có một alias duy nhất, có ý nghĩa và được ghi rõ trong tài liệu vận hành.
- Khai báo backend trước khi tham chiếu nó từ exporter hoặc Query.
- `jaeger_storage_exporter.trace_storage` và `jaeger_query.storage.traces` cùng trỏ tới backend chứa trace cần ghi/đọc.
- Không đổi alias ở một phía mà quên cập nhật phía còn lại.
- Phân biệt alias logic với tên database, endpoint và tên Kubernetes Service.
- Quản lý credential và certificate bằng secret, giới hạn quyền truy cập.
- Kiểm tra storage component và schema của đúng Jaeger v2 distribution/version.
- Có kế hoạch backup, retention, capacity và khôi phục cho backend production.
- Theo dõi lỗi export, queue, latency, dung lượng và tình trạng index.
- Kiểm tra end-to-end bằng trace thử nghiệm sau mỗi thay đổi cấu hình.

Khi khai báo backend một lần và tham chiếu alias nhất quán từ phía ghi lẫn phía đọc, Jaeger v2 có thể tiếp nhận trace qua OTLP, lưu vào đúng kho và phục vụ truy vấn từ cùng nguồn dữ liệu. Cấu hình rõ ràng cũng giúp người vận hành phân biệt lỗi tiếp nhận, lỗi export, sai tham chiếu và sự cố backend khi trace không xuất hiện trên Jaeger UI.
