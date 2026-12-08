# Kết nối Pyroscope và đọc Flame graph theo tài nguyên được đo

## 1. Từ chỉ số bất thường đến hàm đang tiêu thụ tài nguyên

Dashboard Grafana có thể cho thấy CPU của dịch vụ checkout tăng, memory working set lớn dần hoặc latency tăng sau một lần triển khai. Metrics cho biết **điều gì đang xảy ra và mức độ thay đổi**, logs cung cấp sự kiện và thông báo lỗi, traces cho biết request đi qua những service/span nào. Để xác định **đoạn code hoặc call path nào đang tiêu thụ CPU, tạo nhiều allocation hay chờ lock**, cần thêm dữ liệu profiling.

**Grafana Pyroscope** thu thập và lưu profile theo thời gian. Grafana có thể truy vấn dữ liệu này, hiển thị timeline và **Flame graph** để xem các stack frames đóng góp vào tài nguyên được đo. Khi profile type là CPU, độ rộng của một nhánh thể hiện phần CPU time tương ứng; khi profile type là memory allocation, độ rộng thể hiện lượng allocation theo đơn vị của profile. Vì vậy, **đọc đúng profile type là điều kiện đầu tiên để diễn giải Flame graph**.

Bài học thuộc chương **Liên kết tín hiệu** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

### Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích continuous profiling và vai trò của Pyroscope bên cạnh metrics, logs, traces.
2. Chọn đúng profile type theo tài nguyên cần phân tích: CPU, wall time, memory allocation, in-use memory, goroutines, mutex, block hoặc lock.
3. Phân biệt **allocations** với **memory đang được giữ lại**, **CPU time** với **wall time**, **count** với **duration**.
4. Đọc Flame graph theo stack hierarchy, độ rộng, **self** và **total**.
5. Dùng Pyroscope data source trong Grafana Explore để chọn service, profile type, labels, time range và query type.
6. Chọn cách xem Flame graph, Top Table, timeline, Sandwich/Call tree và Diff flame graph khi phiên bản hỗ trợ.
7. Thiết kế dashboard có variables, metric/profile queries và links phù hợp.
8. Kết nối trace span với profile bằng **Trace to profiles** khi ứng dụng có SDK, tracing và span-profiling bridge tương thích.
9. Đối chiếu profile với Prometheus, Loki, Tempo để tìm bottleneck mà không suy diễn quá mức từ một mẫu.
10. Chẩn đoán No data, profile type sai, label không khớp, symbols thiếu, time range quá rộng và lỗi quyền.

> **Nguyên tắc:** Trước khi đọc Flame graph, hãy xác nhận **service, profile type, đơn vị, labels và time range**. Flame graph không tự cho biết “CPU”, “memory” hay “latency”; ý nghĩa của nó đến từ profile type đã chọn.

## 2. Continuous profiling và vị trí của Pyroscope trong observability

### 2.1. Profiling đo cách chương trình sử dụng tài nguyên

Profiling thu thập mẫu stack trace hoặc sự kiện tài nguyên từ lúc chương trình đang chạy. Mỗi mẫu mô tả call stack tại thời điểm được lấy mẫu hoặc theo cơ chế profiler tương ứng. Khi tổng hợp nhiều mẫu, hệ thống có thể chỉ ra:

- Hàm nào chiếm nhiều **CPU time**;
- Hàm nào tạo nhiều **bytes/objects allocation**;
- Vùng nào giữ nhiều **heap memory**;
- Goroutine/thread nào đang tồn tại hoặc chờ;
- Đường code nào chịu **mutex contention** hoặc block lâu;
- Một thay đổi triển khai làm cơ cấu tiêu thụ tài nguyên thay đổi ra sao.

**Continuous profiling** thu thập profile định kỳ trong môi trường chạy thật, lưu theo thời gian để có thể xem lại lúc xảy ra spike hoặc so sánh giữa hai giai đoạn. Đây là cách bổ sung cho profiling thủ công chỉ chạy khi đã biết lỗi.

### 2.2. Pyroscope không thay thế các tín hiệu khác

| Tín hiệu | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Metrics** | Mức độ, xu hướng và phạm vi ảnh hưởng? | CPU utilization, memory, p95, requests/s |
| **Logs** | Sự kiện hoặc thông báo cụ thể nào xảy ra? | Out of memory, timeout, exception |
| **Traces** | Một request đi qua những bước nào và mất thời gian ở đâu? | Checkout gọi payment rồi database |
| **Profiles** | Code path nào sử dụng tài nguyên được đo? | Hàm serialize chiếm nhiều CPU; parser tạo nhiều object |

Một metric CPU cao không chỉ ra ngay hàm nào tốn CPU. Một trace có span dài không chỉ ra chính xác dòng code nào tiêu tốn thời gian. Profile giúp drilldown xuống **call stack/function**, nhưng không thay thế latency/error metrics hoặc request context của trace.

### 2.3. Luồng dữ liệu tổng quát

```mermaid
flowchart LR
    A[Application runtime]
    B[Pyroscope SDK / Grafana Alloy]
    C[Pyroscope backend]
    D[Grafana Pyroscope data source]
    E[Explore / Profiles Drilldown]
    F[Flame graph / Top Table / Timeline]
    A -->|sampled stacks| B
    B -->|profiles + labels| C
    C --> D --> E --> F
```

Ứng dụng phải được instrument hoặc được profiler/collector thu thập profile. Chỉ thêm Pyroscope data source vào Grafana **không tự tạo profile** nếu chưa có dữ liệu gửi tới backend.

## 3. Chọn tài nguyên cần đo trước khi chọn Flame graph

Pyroscope hỗ trợ nhiều profile types. Tập profile type có sẵn phụ thuộc **ngôn ngữ, runtime, SDK/agent, profiler và cấu hình ingestion**. Không phải ứng dụng nào cũng có đủ CPU, memory, goroutine, mutex, block và exception profiles.

### 3.1. Bảng chọn profile type

| Profile type | Đại lượng được đo | Dùng để tìm | Không nên diễn giải thành |
|---|---|---|---|
| **CPU time** | CPU time/sample trong các call stacks | Hàm tính toán nặng, serialize, compression, GC work | Wall-clock latency của request |
| **Wall time** | Stack được lấy theo thời gian thực, tùy profiler/runtime | Chờ I/O, sleep, blocking hoặc thời gian sống của call path | CPU time thuần |
| **Alloc objects** | Số object được cấp phát | Tần suất tạo object, allocation churn | Số object còn sống trong heap |
| **Alloc space** | Bytes được cấp phát | Hàm tạo nhiều dữ liệu tạm, allocation pressure | Heap đang giữ lại tại thời điểm hiện tại |
| **In-use objects** | Số object còn được giữ | Nơi tạo object tồn tại trong heap | Tổng object từng được cấp phát |
| **In-use space** | Bytes đang được giữ trong heap | Nơi giữ memory lâu, nghi ngờ retention/leak | Tổng bytes đã cấp phát trong toàn khoảng |
| **Goroutines** | Số lượng/phân bố goroutine theo profile | Tăng goroutine, call path tạo goroutine | CPU utilization |
| **Mutex count** | Số mẫu/hoạt động liên quan mutex theo profiler | Tần suất contention/lock | Thời gian lock |
| **Mutex duration** | Thời gian chịu ảnh hưởng mutex | Lock contention gây chờ lâu | Số lần lock |
| **Block count** | Số hoạt động block | Nơi thường xuyên bị block | Tổng thời gian block |
| **Block duration** | Thời gian block | Điểm chờ I/O/channel/synchronization | CPU time |
| **Lock count/duration** | Sự kiện và thời lượng lock theo runtime | Tranh chấp lock ở JVM/.NET hoặc profiler hỗ trợ | Mutex profile của mọi ngôn ngữ |
| **Exceptions** | Exception profile theo runtime hỗ trợ | Vị trí phát sinh exception | Số HTTP 5xx trực tiếp |

### 3.2. CPU time và wall time khác nhau

**CPU profile** trả lời “CPU được dùng ở đâu?”. Nếu hàm xử lý dữ liệu chiếm nhiều CPU samples, tối ưu thuật toán, vòng lặp, serialization hoặc allocation liên quan có thể giảm CPU.

**Wall-time profile** quan sát stack theo thời gian thực và có thể cho thấy call path dành nhiều thời gian chờ. Một hàm có wall time cao nhưng CPU time thấp có thể đang chờ database, network, lock hoặc scheduler. Cách thu thập và khả năng có wall profile phụ thuộc runtime/profiler.

Không kết luận một span dài là CPU bottleneck nếu profile CPU không cho thấy cùng call path tiêu thụ CPU. Có thể request đang **chờ I/O**, khi đó cần xem wall profile, trace spans và logs.

### 3.3. Allocation khác memory retention

Hai profile memory thường được hỏi nhiều nhất:

- **Alloc space / alloc objects:** nơi chương trình tạo allocation trong khoảng thu thập. Một hàm tạo nhiều object tạm có thể có alloc space lớn dù GC thu hồi chúng nhanh.
- **In-use space / in-use objects:** nơi các object vẫn được giữ trong heap theo cách profiler đo. Đây là góc nhìn phù hợp hơn khi memory tăng và không giảm sau GC.

Ví dụ:

| Hàm | Alloc space | In-use space | Cách diễn giải |
|---|---:|---:|---|
| `decodeRequest` | 800 MiB | 40 MiB | Tạo nhiều dữ liệu tạm nhưng phần lớn không còn được giữ |
| `cacheStore` | 150 MiB | 620 MiB | Allocation trong khoảng ít hơn, nhưng giữ nhiều object |
| `formatResponse` | 300 MiB | 25 MiB | Có thể tạo string/buffer tạm thường xuyên |

Các con số là giả định. Nếu memory dashboard tăng liên tục, xem **in-use** để tìm retention; nếu GC/CPU tăng do allocation churn, xem **alloc**. Một Flame graph alloc lớn không tự chứng minh memory leak.

### 3.4. Count khác duration

Mutex count cao có thể chỉ ra lock được tranh chấp thường xuyên; mutex duration cao chỉ ra tổng thời gian bị ảnh hưởng lớn. Một lock ít lần nhưng mỗi lần chờ rất lâu vẫn có thể gây latency. Tương tự, block count và block duration trả lời hai câu hỏi khác nhau.

### 3.5. Kiểm tra profile type thực tế

Đừng tự đoán rằng mọi ứng dụng có tên profile giống nhau. Trong Grafana query editor hoặc Profiles Drilldown, chọn từ **Profile type** có sẵn. Một số ID đầy đủ thường gặp:

```text
process_cpu:cpu:nanoseconds:cpu:nanoseconds
memory:alloc_space:bytes:space:bytes
goroutine:goroutine:count:goroutine:count
```

Các ID trên là ví dụ phổ biến trong tài liệu Pyroscope. Những profile types khác có thể có tên/đơn vị khác theo ingestion. Hãy chọn từ danh sách datasource thay vì tự gõ một ID chưa xác minh.

## 4. Instrumentation và gửi profile tới Pyroscope

### 4.1. Ba hướng thu thập phổ biến

| Cách thu thập | Phù hợp khi | Ưu điểm | Giới hạn cần xem |
|---|---|---|---|
| **Grafana Alloy / eBPF profiling** | Muốn thu CPU profile từ workloads được hỗ trợ mà ít sửa ứng dụng | Có thể thu profile ở cấp hệ điều hành/runtime được hỗ trợ | Hỗ trợ ngôn ngữ/profile type khác nhau; không mặc định có span-level profile |
| **Pyroscope language SDK** | Cần tích hợp sâu theo runtime và profile types SDK cung cấp | Kiểm soát profile, labels và các loại đo theo ngôn ngữ | Cần cài đặt/cấu hình và kiểm tra overhead |
| **SDK gửi qua Alloy** | Muốn SDK thu dữ liệu nhưng collector xử lý routing/auth/metadata | Tách trách nhiệm ứng dụng và hạ tầng | Cần cấu hình cả SDK và Alloy |

Grafana Alloy là hướng collector hiện hành được Grafana khuyến nghị cho triển khai mới; Grafana Agent là công nghệ legacy đã bị deprecated và kết thúc vòng đời theo lịch công bố. Khi tiếp quản hệ thống cũ, kiểm tra phiên bản và kế hoạch migration trước khi thay đổi collector.

### 4.2. Điều kiện để profile hữu ích

Ứng dụng cần:

1. Có profiler/SDK/collector phù hợp với runtime và OS;
2. Thu đúng profile type cần phân tích;
3. Gửi profile tới Pyroscope endpoint;
4. Gắn labels ổn định để phân biệt service, environment, namespace, pod, version;
5. Đồng bộ thời gian giữa profile, metrics, logs và traces;
6. Có symbols/stack information đủ để nhận diện hàm, module hoặc file;
7. Được cấu hình sampling/retention và quyền truy cập phù hợp.

### 4.3. Labels nên mô tả service và môi trường

Ví dụ profile labels:

```text
service_name="checkout"
namespace="production"
cluster="cluster-a"
region="ap-southeast-1"
version="2026.12.08-1"
```

Các label này giúp lọc profile theo service, môi trường và phiên bản. Tên label phải thống nhất với cách Grafana dashboard và các tín hiệu khác ánh xạ dữ liệu.

Pyroscope có quy tắc về tên label; thông thường nên dùng ký tự ASCII, chữ/số và dấu gạch dưới, bắt đầu bằng chữ hoặc dấu gạch dưới. Nếu OpenTelemetry resource attribute là `service.name`, pipeline có thể ánh xạ thành `service_name` vì dấu chấm không phải tên label hợp lệ trong Pyroscope.

### 4.4. Tránh cardinality cao

Không gắn mọi request/user ID thành labels cho profile service-level:

- `request_id`;
- `trace_id`;
- `user_id`;
- URL chứa ID động;
- Session ID hoặc token.

Những giá trị này có thể tạo cardinality rất lớn và gây chi phí lưu trữ/truy vấn. **Span profiling** là trường hợp tích hợp riêng có cơ chế gắn profile sample với trace/span; không nên tự đưa trace ID vào bộ labels chung chỉ để làm dashboard lọc.

### 4.5. Sampling và overhead

Profiling thường dùng sampling để giảm chi phí so với ghi lại mọi sự kiện. Sampling rate, interval, profile types và runtime ảnh hưởng:

- Mức chi tiết stack;
- Khả năng thấy hàm hiếm;
- Sai số của ước lượng;
- CPU/memory overhead;
- Kích thước profile và lượng dữ liệu gửi.

Không có một con số overhead đúng cho mọi workload. Đo trong staging và theo dõi tài nguyên ứng dụng/collector/backend khi bật profiler. Nếu giảm sample interval hoặc bật allocation/lock profiling, mức chi tiết có thể tăng cùng chi phí.

## 5. Kết nối Pyroscope data source trong Grafana

### 5.1. Phiên bản và khả năng tích hợp

Theo tài liệu Grafana hiện hành, **Pyroscope data source được tích hợp sẵn từ Grafana v12.3 trở lên**, không cần cài plugin datasource riêng. Với phiên bản cũ hơn, giao diện và cách tích hợp có thể khác; có thể cần Pyroscope UI hoặc ứng dụng/plugin tương thích. Luôn xác minh Grafana version trước khi làm theo từng bước giao diện.

Pyroscope data source trả profiling data để hiển thị Flame graph và time-series metrics suy ra từ profiles. Nó không phải datasource logs/traces; correlation với Tempo được cấu hình qua tính năng Trace to profiles riêng.

### 5.2. Thêm datasource

1. Đăng nhập Grafana bằng tài khoản có quyền quản trị datasource.
2. Mở **Connections → Data sources** (tên menu có thể thay đổi).
3. Chọn **Add data source** và tìm **Pyroscope**.
4. Điền URL của Pyroscope backend hoặc endpoint được tổ chức cung cấp.
5. Cấu hình authentication, TLS, tenant và proxy theo môi trường.
6. Chọn **Save & test**.
7. Xác minh datasource truy cập được backend đang nhận profiles.

Không đưa token/credential vào dashboard variables hoặc query URL. Sử dụng secret management và quyền datasource của Grafana.

### 5.3. Provisioning datasource

Datasource có thể được provision bằng cấu hình Grafana-as-code. Cấu trúc và các trường phụ thuộc phiên bản; không sao chép một YAML từ bản Grafana khác mà không kiểm tra schema. Khi provision:

- Giữ datasource UID ổn định giữa dashboard và môi trường;
- Đặt endpoint theo môi trường qua secret/config management;
- Không commit token/password dạng rõ;
- Kiểm tra Save & test tương đương và health của backend;
- Đảm bảo viewer chỉ có quyền query profile data được phép.

## 6. Truy vấn profile trong Explore

### 6.1. Chọn profile type trước khi chạy query

Trong Grafana Explore:

1. Chọn Pyroscope datasource.
2. Chọn **Profile type** từ dropdown.
3. Chọn time range có profile data.
4. Thêm label selector để chọn service/environment/pod/version.
5. Chọn query type phù hợp: **Profile**, **Metric** hoặc **Both** nếu Explore hỗ trợ.
6. Chạy query và kiểm tra kết quả.

Nếu không chọn profile type hoặc app/service phù hợp, query có thể không trả dữ liệu. Một label selector rỗng có thể được phép trong một số giao diện, nhưng profile type vẫn phải hợp lệ.

### 6.2. Label selector có cú pháp kiểu Prometheus

Ví dụ lọc service:

```text
{service_name="checkout"}
```

Lọc theo service và namespace:

```text
{service_name="checkout", namespace="production"}
```

Lọc nhiều pod theo regex:

```text
{service_name="checkout", pod=~"checkout-.*"}
```

Toán tử label selector thường gồm:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| `=` | Bằng chính xác | `service_name="checkout"` |
| `!=` | Không bằng | `namespace!="staging"` |
| `=~` | Regex match | `pod=~"checkout-.*"` |
| `!~` | Regex không match | `cluster!~"test-.*"` |

Label names và values phải tồn tại trong profile type đã chọn. Dùng autocomplete/label browser để khám phá; không đoán tên label chỉ từ tên Kubernetes resource.

### 6.3. Chọn time range

Profile query tổng hợp dữ liệu trong khoảng thời gian được chọn. Bắt đầu với khoảng hẹp quanh spike, ví dụ 5–15 phút, rồi mở rộng khi cần:

- Khoảng quá ngắn có thể có ít samples;
- Khoảng quá rộng có thể tạo profile lớn, truy vấn chậm hoặc khó đọc;
- Timeline giúp xác định đoạn spike;
- Zoom vào đoạn ngắn để tăng độ chi tiết của profile trong cửa sổ đó;
- Khi so sánh hai giai đoạn, cần giữ cùng profile type và labels tương ứng.

### 6.4. Query Type: Profile, Metric và Both

| Query type | Kết quả | Dùng khi |
|---|---|---|
| **Profile** | Dữ liệu profile để hiển thị Flame graph | Tìm call stacks tiêu thụ tài nguyên |
| **Metric** | Time series được tổng hợp từ profile type | Xem xu hướng/spike theo thời gian |
| **Both** | Flame graph và time series cùng lúc | Vừa tìm thời điểm bất thường vừa xem call path |

Trong query editor hiện hành, **Both chỉ dùng được trong Explore**; dashboard panel chỉ có một visualization cho mỗi panel nên cần chọn loại kết quả phù hợp hoặc tạo hai panel riêng.

### 6.5. Các query options quan trọng

| Option | Ý nghĩa | Lưu ý |
|---|---|---|
| **Group by** | Nhóm metric time series theo labels | Chỉ áp dụng metric data, không thay đổi profile results |
| **Limit** | Giới hạn số time series trả về khi có Group by | Không áp dụng profile query |
| **Span ID** | Giới hạn profile gắn với span cụ thể trong Trace to profiles | Dùng khi đã cấu hình span profiling |
| **Max Nodes** | Giới hạn số node hiển thị trong Flame graph | Giảm số node giúp render nhẹ hơn nhưng có thể gộp chi tiết |
| **Annotations** | Hiển thị profiling annotations trên metric results khi hỗ trợ | Có thể giúp nhận biết sampling/throttling events |
| **Exemplars** | Liên kết profile mẫu với điểm trên metric graph | Từ spike đi tới một profile cụ thể |
| **Heatmap** | Hiển thị phân bố span-profile/resource theo hỗ trợ phiên bản | Cần profile span data và feature được bật |

Không nhập biến dashboard vào trường không hỗ trợ interpolation. Trong Pyroscope query editor, các trường như Profile type và Label selector hỗ trợ variables theo tài liệu hiện hành; Group by, Span ID, Max Nodes và Limit có thể không nội suy variables. Hãy kiểm tra behavior của version thực tế.

## 7. Đọc Flame graph theo tài nguyên được đo

### 7.1. Flame graph biểu diễn call stack

Flame graph là hình biểu diễn phân cấp của stack frames. Mỗi khối đại diện một hàm/frame trong call stack; chiều rộng biểu diễn lượng giá trị profile được gán cho frame theo profile type đang chọn; các tầng biểu diễn quan hệ caller/callee.

```mermaid
flowchart TB
    A[main / process root]
    B[HTTP handler]
    C[serialize response]
    D[compress]
    E[database query]
    F[allocate buffer]
    A --> B
    B --> C
    C --> D
    B --> E
    C --> F
```

Sơ đồ trên là cây call stack minh họa, không phải ảnh chụp Flame graph thực.

### 7.2. Chiều ngang không phải trục thời gian

Một hiểu lầm phổ biến là đọc Flame graph như timeline. Thực tế:

- **Chiều ngang:** tỷ trọng/giá trị tài nguyên trong profile;
- **Chiều dọc:** độ sâu và quan hệ của các hàm trong call stack;
- **Độ rộng khối:** càng rộng, giá trị profile gắn với nhánh/hàm càng lớn;
- **Vị trí trái/phải:** không có nghĩa hàm chạy sớm hay muộn.

Muốn xem thay đổi theo thời gian, dùng **timeline/time-series** bên cạnh Flame graph. Muốn xem một giai đoạn cụ thể, zoom vào timeline rồi đọc Flame graph được tính lại cho khoảng đó.

### 7.3. Root và stack frames

Khối root đại diện tổng dữ liệu của profile query. Các khối con thể hiện các call paths. Khi mở sâu, người đọc lần theo:

```text
HTTP server
  -> checkout handler
      -> build response
          -> json encoder
              -> escape string
```

Nếu nhánh `json encoder` rộng trong CPU profile, nó nhận phần đáng kể CPU samples trong query. Nhưng để biết **encoder tự tiêu tốn bao nhiêu** hay do các hàm con, cần xem self và total.

### 7.4. Self và Total

| Chỉ số | Ý nghĩa | Dùng để |
|---|---|---|
| **Self** | Tài nguyên được quy trực tiếp cho frame, không gồm các hàm con | Tìm hàm tự thực hiện công việc nặng |
| **Total** | Tổng tài nguyên của frame và các hàm con bên dưới | Tìm nhánh/call path có tác động tổng thể lớn |

Ví dụ:

| Frame | Self CPU | Total CPU | Diễn giải |
|---|---:|---:|---|
| `checkoutHandler` | 4% | 55% | Hàm cha tự làm ít việc nhưng nhánh bên dưới tốn nhiều |
| `jsonEncode` | 8% | 31% | Hàm và các hàm con chiếm 31% |
| `escapeString` | 18% | 18% | Hàm này trực tiếp tiêu thụ 18% |
| `dbQuery` | 2% | 12% | Tổng nhánh database thấp hơn nhánh encode |

Các phần trăm chỉ là ví dụ. Một frame total lớn không có nghĩa bản thân dòng code ở frame đó tiêu tốn toàn bộ giá trị; phần lớn có thể nằm ở child frames.

### 7.5. Flame graph theo profile type

Hình dạng trực quan tương tự nhau nhưng đại lượng khác:

- CPU Flame graph: width gắn với CPU time/samples;
- Alloc space: width gắn với bytes được cấp phát;
- In-use space: width gắn với bytes đang được giữ;
- Goroutine profile: width gắn với count theo profile;
- Mutex/block duration: width gắn với thời lượng được profiler ghi nhận.

Không so trực tiếp độ rộng của CPU graph với memory graph để kết luận loại tài nguyên nào “lớn hơn”. Mỗi graph có **đơn vị và population khác nhau**.

## 8. Chọn góc nhìn trong Flame graph

### 8.1. Flame Graph và Top Table

Tùy giao diện Pyroscope UI/Profiles Drilldown:

- **Flame Graph:** xem cấu trúc call stack và tỷ trọng;
- **Top Table:** bảng có thể sắp xếp theo function và giá trị;
- **Both:** bảng và Flame graph cùng hiển thị khi không gian panel đủ;
- **Call tree:** lần lượt mở một nhánh theo quan hệ gọi;
- **Sandwich view:** xem callers và callees quanh một function khi giao diện hỗ trợ.

Top Table phù hợp để tìm nhanh function có Self/Total lớn. Flame graph phù hợp để thấy function đó nằm trong nhánh nào. Khi đã chọn frame, Sandwich view giúp hiểu **ai gọi nó và nó gọi những hàm nào**.

### 8.2. Tìm function

Dùng ô Search để highlight tên hàm/package/file phù hợp. Khi tìm thấy frame:

1. Kiểm tra self và total;
2. Mở nhánh cha để hiểu context;
3. Xem các child frames;
4. Đối chiếu với source/symbol nếu tích hợp hỗ trợ;
5. Kiểm tra liệu frame có xuất hiện trong nhiều profiles/time windows hay chỉ một spike.

### 8.3. Màu sắc không tự biểu thị severity

Màu có thể được dùng để phân biệt package, nhóm frame hoặc giá trị theo thiết lập giao diện. Không mặc định màu nóng/đỏ là lỗi hoặc frame màu xanh là khỏe. Hãy đọc legend/setting, tooltip, self/total và profile type.

### 8.4. Max Nodes và mức chi tiết

Profile lớn có thể chứa rất nhiều stack nodes. Giới hạn **Max Nodes** giúp render nhanh hơn bằng cách gộp/bỏ bớt chi tiết theo behavior của hệ thống. Nếu graph không hiện một hàm nhỏ:

- Zoom time range hẹp hơn;
- Tăng Max Nodes nếu backend/browser đủ tài nguyên;
- Dùng Top Table để tìm function;
- Kiểm tra sampling và symbols;
- Không kết luận hàm không được chạy chỉ vì graph đã giới hạn node.

## 9. Profiles Drilldown và Pyroscope UI

### 9.1. Hai giao diện có mục đích gần nhau nhưng không đồng nhất

**Pyroscope UI** là giao diện của Pyroscope để chọn service, profile type, labels, timeline và Flame graph.

**Profiles Drilldown** trong Grafana cung cấp các view để khám phá profile theo service, type, labels, Flame graph và comparison. Tính năng/đường dẫn menu phụ thuộc Grafana version, edition và app availability.

Khi làm theo hướng dẫn:

- Dùng giao diện đang có trên instance;
- Nếu không thấy Drilldown > Profiles, kiểm tra version/app và quyền;
- Vẫn có thể dùng Explore với Pyroscope datasource khi query editor được hỗ trợ;
- Không coi tên menu giống nhau là mọi tính năng hoàn toàn giống nhau.

### 9.2. Chọn service, profile type và time range

Trong Profiles Drilldown hoặc Pyroscope UI:

1. Chọn service gửi profile;
2. Chọn profile type phù hợp câu hỏi;
3. Chọn time range;
4. Thêm label filters để giới hạn namespace, pod, version hoặc region;
5. Xem timeline;
6. Zoom vào spike;
7. Đọc Flame graph/Top Table;
8. Xuất profile hoặc lưu link nếu workflow hỗ trợ.

### 9.3. Diff Flame graph

Diff Flame graph so sánh hai bộ profile:

- **Baseline:** giai đoạn hoặc filter làm mốc;
- **Comparison:** giai đoạn hoặc filter cần đánh giá;
- Có thể đồng bộ time ranges hoặc chọn hai khoảng khác nhau;
- Diff view thể hiện thay đổi **tỷ trọng tương đối** của function giữa hai profile.

Ví dụ so sánh trước/sau deploy:

| Function | Baseline share | Comparison share | Thay đổi tỷ trọng |
|---|---:|---:|---:|
| `jsonEncode` | 18% | 31% | +13 điểm % |
| `compress` | 25% | 20% | -5 điểm % |
| `dbQuery` | 12% | 11% | -1 điểm % |

Đây là số minh họa. Diff được chuẩn hóa theo phần trăm/tỷ trọng, nên **tăng share không tự chứng minh absolute CPU time tăng**. Nếu tổng CPU giảm mạnh, share của một function có thể tăng dù nanoseconds tuyệt đối không tăng. Hãy đối chiếu metric CPU/time series và workload/traffic.

Để so sánh công bằng:

1. Chọn cùng service và profile type;
2. Giữ labels/population tương đương;
3. Chọn các time windows có ý nghĩa, lưu ý traffic khác nhau;
4. Xem diff để tìm nhánh thay đổi tỷ trọng;
5. Kiểm tra absolute CPU/memory metrics để xác nhận tác động thực;
6. Mở từng frame để xác định Self/Total và call path.

## 10. Dùng Pyroscope data source trong Grafana panel

### 10.1. Profile panel và Metric panel có mục tiêu khác nhau

Một dashboard có thể cần:

- Panel **Profile/Flame graph** để xem call stacks trong time range;
- Panel **Metric/time series** để xem giá trị profile theo thời gian;
- Panel Prometheus để xem CPU utilization, memory, latency, traffic;
- Panel Loki để xem errors;
- Panel Tempo/trace links để drilldown request.

Query type và visualization cần tương thích. Một query Profile không thể hiển thị đúng trong Time series nếu panel không nhận profile data; query Metric không tạo call stack.

### 10.2. Tạo panel profile

1. Mở dashboard và Add visualization/panel.
2. Chọn Pyroscope datasource.
3. Chọn profile type;
4. Chọn label selector;
5. Chọn Query Type **Profile**;
6. Chọn Flame graph/profile visualization nếu phiên bản hỗ trợ;
7. Đặt time range phù hợp;
8. Kiểm tra preview và tooltip;
9. Lưu panel với title ghi rõ service, resource và profile type.

Nếu panel editor không có loại visualization hoặc query mode tương ứng, dùng Explore/Profiles Drilldown và đặt link từ dashboard. Không giả định mọi phiên bản Grafana có cùng panel capabilities.

### 10.3. Tạo panel metric từ profile

Để hiển thị profile value theo thời gian:

1. Chọn profile type;
2. Chọn Query Type **Metric**;
3. Chọn Group by labels nếu muốn tách service/pod/namespace;
4. Đặt Limit hợp lý để tránh quá nhiều series;
5. Chọn Time series visualization;
6. Ghi đúng đơn vị theo profile type.

Group by chỉ áp dụng cho metric data; nó không làm thay đổi profile Flame graph. Không dùng Group by để giả định profile đã được phân tách theo từng hàm.

### 10.4. Dùng cả Profile và Metric trong Explore

Trong Explore, query type **Both** có thể hiển thị Flame graph cùng time series. Điều này hữu ích khi:

- Metric cho thấy spike ở một khoảng;
- Người dùng zoom vào đúng đoạn;
- Flame graph được tính lại theo khoảng mới;
- Người dùng tìm function đóng góp lớn.

Dashboard panel không có cùng chế độ Both trong mọi phiên bản; nếu cần, tách thành hai panel hoặc mở Explore.

## 11. Dashboard variables cho profile

Pyroscope datasource hỗ trợ query variables để tạo dropdown động. Các query variable thường có thể lấy:

| Variable query type | Trả về | Ví dụ |
|---|---|---|
| **Profile type** | Các profile type có trong datasource | CPU, alloc space, goroutine |
| **Label** | Các label names theo profile type | `service_name`, `namespace`, `region` |
| **Label value** | Values của label theo profile type | checkout, production, ap-southeast-1 |

Có thể xâu chuỗi:

1. Variable `profile_type` lấy danh sách profile types;
2. Variable `label` lấy label names theo `profile_type`;
3. Variable `label_value` lấy values theo `profile_type` và `label`;
4. Query panel dùng `profile_type` và selector chứa label/value phù hợp.

### 11.1. Multi-value và Include All

Khi variable cho phép nhiều giá trị hoặc All, giá trị có thể được nội suy thành regex như `checkout|payment`. Khi đó dùng matcher regex `=~` thay vì exact match `=`.

Ví dụ selector một service:

```text
{service_name="$service"}
```

Ví dụ variable Multi-value:

```text
{service_name=~"$service"}
```

Kiểm tra query sau interpolation, nhất là giá trị có ký tự regex đặc biệt. Selector All quá rộng có thể làm query profile nặng.

### 11.2. Những trường không hỗ trợ variable interpolation

Theo tài liệu datasource hiện hành, variables được hỗ trợ trong **Profile type** và **Label selector**; các trường như Group by, Span ID, Max Nodes và Limit có thể không hỗ trợ. Nếu gõ biến vào một trường không hỗ trợ, Grafana có thể gửi nguyên văn `$variable` tới backend. Hãy kiểm tra query editor của phiên bản đang chạy.

### 11.3. Filters variable

Một số phiên bản Grafana/Pyroscope hỗ trợ **Filters variable** để người xem thêm label filters bằng giao diện filter bar. Khi dùng, xác nhận filter áp dụng cho đúng các Pyroscope queries và không làm dashboard truy vấn quá rộng.

## 12. Kết nối Pyroscope với Tempo bằng Trace to profiles

### 12.1. Tại sao cần span profiling?

Profile service-level cho biết call paths tiêu thụ tài nguyên trong một service/time range. Trace cho biết một request đi qua spans nào. **Span profiling** kết hợp hai tín hiệu để xem profile gắn với một span cụ thể, giúp trả lời:

- Trong span payment, hàm nào tiêu thụ CPU?
- Một request chậm có call path nào khác với request bình thường?
- Phần code nào trong span cụ thể tạo nhiều CPU samples?

Đây là tích hợp riêng; chỉ có Pyroscope và Tempo datasource **chưa đủ** để liên kết từng span với profile.

### 12.2. Điều kiện bắt buộc

Thông thường cần đủ ba phần:

1. **Profiling:** Pyroscope SDK hoặc Grafana Alloy gửi profile tới Pyroscope;
2. **Tracing:** OpenTelemetry SDK gửi trace tới Tempo;
3. **Span profiling bridge:** package tích hợp theo ngôn ngữ liên kết profiling samples với trace spans và gắn attribute cần thiết lên span.

Nếu thiếu bridge, profile và trace vẫn tồn tại nhưng là hai tín hiệu độc lập, không có liên kết span-level.

### 12.3. Cấu hình Trace to profiles trong Tempo datasource

Trong Grafana:

1. Mở **Connections → Data sources**;
2. Chọn Tempo datasource;
3. Tìm phần **Traces to profiles / Trace to profiles**;
4. Chọn Pyroscope datasource;
5. Chọn tags sẽ dùng trong query, ví dụ service name/namespace nếu có trong span resource/attributes;
6. Chọn profile type có dữ liệu;
7. Dùng cấu hình mặc định hoặc custom query nếu cần;
8. Save & Test;
9. Mở một trace, chọn span có profiling link và kiểm tra **Profiles for this span** hoặc Flame graph nhúng trong span details nếu UI hỗ trợ.

Tên mục và thao tác có thể thay đổi theo Grafana version. Nếu datasource đã được provision và chỉ đọc trong UI, cần sửa file provisioning hoặc bản datasource editable theo quy trình quản trị.

### 12.4. Attribute pyroscope.profile.id

Span có thể mang attribute `pyroscope.profile.id` để đánh dấu span có profile liên kết; giá trị thường là span ID theo bridge contract, dù tên attribute chứa từ profile. Nếu attribute này không có, kiểm tra:

- Bridge package đúng ngôn ngữ và đúng version;
- Span được instrument và exported;
- Attribute xuất hiện trong Tempo span details;
- Profile data có label/time range phù hợp;
- Pyroscope datasource và profile type đã được chọn;
- Tags mapping khớp attributes/resources thật.

Không tự thêm một attribute giả vào span sau khi trace đã được ghi để tạo profile link; cần bridge/instrumentation tạo correlation đúng từ lúc thu thập.

### 12.5. Span profile thường chỉ hỗ trợ CPU

Theo tài liệu Pyroscope hiện hành, span profiles hỗ trợ **CPU profile type**. Không giả định mọi memory, goroutine, mutex hoặc block profiles đều có thể gắn trực tiếp vào từng span theo cùng cơ chế.

Một số integration mặc định gắn profile vào local root span của process; các span con có thể không có profile riêng. Khả năng gắn mọi span phụ thuộc ngôn ngữ/bridge và cấu hình.

### 12.6. eBPF profile và span-level correlation

eBPF profiling có thể thu CPU profiles theo service/process mà không cần thay đổi ứng dụng trong những môi trường được hỗ trợ. Tuy nhiên, liên kết profile với **một span cụ thể** cần context do SDK và span-profiling bridge cung cấp. eBPF-only collection không tự biết span đang active nên không tạo span profile tương đương. Khi dùng eBPF, vẫn có thể xem profile theo service/time range và liên kết ở mức tín hiệu phù hợp.

## 13. Đọc profile theo tài nguyên: các tình huống thực tế

### 13.1. CPU cao sau deploy

**Triệu chứng:** Prometheus cho thấy CPU usage của checkout tăng sau version mới; p95 latency cũng tăng.

Quy trình:

1. Chọn service checkout và profile type CPU;
2. So time range trước/sau deploy;
3. Lọc version label nếu có;
4. Xem timeline CPU profile;
5. Zoom vào đoạn spike;
6. Mở Flame graph, Top Table;
7. Tìm frame có Self CPU lớn;
8. Mở callers/callees để hiểu call path;
9. Đối chiếu với logs/trace spans và metric traffic.

Nếu total của một function lớn nhưng self nhỏ, bottleneck có thể nằm ở hàm con. Nếu function tự có self lớn, xem thuật toán/vòng lặp/serialization trực tiếp.

### 13.2. Memory tăng nhưng CPU không tăng

**Triệu chứng:** Memory working set tăng qua nhiều giờ, CPU tương đối ổn định.

Chọn profile type **In-use space** hoặc **In-use objects** nếu runtime cung cấp:

1. Xem timeline memory theo service/pod;
2. So sánh profile ở thời điểm memory thấp và cao;
3. Tìm các nhánh có total in-use lớn;
4. Mở callers để xem nơi tạo object được giữ;
5. Kiểm tra cache, global map, listener, session và reference lifecycle;
6. Đối chiếu heap/GC metrics và restart/rollout.

Nếu chỉ xem Alloc space, có thể thấy hàm tạo nhiều object tạm nhưng không tìm ra nơi giữ heap. In-use profile phù hợp hơn với câu hỏi retention.

### 13.3. GC pressure và allocation churn

**Triệu chứng:** CPU tăng cùng GC time/count, latency p95 dao động, heap sau GC không tăng quá nhiều.

Chọn **Alloc space** và/hoặc **Alloc objects**:

- Alloc space lớn: hàm tạo nhiều bytes;
- Alloc objects lớn: hàm tạo nhiều object;
- In-use thấp hơn nhiều so với alloc: nhiều object có thể được thu hồi;
- So với traffic để xác định allocation trên mỗi request nếu có metric tương ứng.

Đừng kết luận memory leak chỉ vì alloc space lớn. Một workload tạo nhiều object tạm có thể cần tối ưu allocation nhưng không giữ memory lâu.

### 13.4. Goroutine tăng dần

**Triệu chứng:** Go service có số goroutines tăng qua thời gian.

Chọn Goroutine profile nếu được thu thập:

1. So số goroutines theo thời gian;
2. Xem stack groups lớn;
3. Tìm nơi tạo goroutine và trạng thái chờ;
4. Đối chiếu channel receive, network I/O, worker queue và context cancellation;
5. So với số request/queue depth.

Goroutine profile có thể cho thấy nơi goroutines đang tồn tại/stack của chúng, nhưng cần hiểu profile semantics của runtime. Không suy luận deadlock chỉ từ một nhóm stack lớn.

### 13.5. Mutex contention hoặc blocking

**Triệu chứng:** Throughput giảm, p95 tăng, CPU không cao tương ứng.

Chọn profile type mutex/block duration hoặc count theo runtime:

- **Mutex duration** giúp tìm lock gây thời gian chờ;
- **Mutex count** giúp tìm contention xảy ra thường xuyên;
- **Block duration** cho thấy call paths chịu thời gian blocking;
- **Block count** cho thấy tần suất block.

Mở call stack và xác định lock/resource dùng chung. Đối chiếu traces để xem span nào kéo dài và logs để tìm timeout/retry. Một CPU flame graph có thể không làm nổi bật thời gian chờ lock nếu CPU không được tiêu thụ trong lúc chờ.

## 14. Correlate profiles với metrics, logs và traces

### 14.1. Metrics → Profiles

Từ Prometheus panel CPU/memory/latency:

1. Chọn service/namespace/pod đang bất thường;
2. Giữ cùng time range;
3. Mở Pyroscope query theo labels tương ứng;
4. Chọn profile type phù hợp tài nguyên;
5. Zoom vào đúng spike;
6. Tìm function/call path có contribution lớn.

Một profile có thể được tổng hợp cho nhiều pod; nếu cần tìm pod cụ thể, thêm label selector và kiểm tra population.

### 14.2. Profiles → Metrics

Profile metric/time series có thể cho thấy CPU samples/time hoặc allocation values theo profile type. Dùng group by labels để so service/namespace/pod khi query type Metric hỗ trợ. Đối chiếu với Prometheus metrics:

- Profile CPU value không nhất thiết cùng đơn vị với node/container CPU utilization;
- Alloc space là bytes allocated, không phải working set;
- In-use memory profile có thể khác memory RSS/cgroup working set;
- Khác biệt do sampling, aggregation và thời gian scrape cần được giải thích.

### 14.3. Profiles → Logs

Khi Flame graph chỉ ra hàm parser/serializer, dùng Loki logs cùng service/version/time range để xem input pattern, error hoặc payload shape. Logs không nhất thiết chứa function-level detail; profile cung cấp call stack, logs cung cấp sự kiện và ngữ cảnh.

### 14.4. Profiles ↔ Traces

Trace giúp chọn request/span; profile giúp thấy code tiêu thụ CPU. Với Trace to profiles đã cấu hình, mở span details trong Tempo và chọn link profile. Khi không có span-level link, có thể lọc profile theo service/version/time và đối chiếu với trace một cách thận trọng.

### 14.5. Quy trình đa tín hiệu

```mermaid
flowchart TD
    A[Prometheus: CPU / memory / latency spike]
    B[Pyroscope: chọn profile type]
    C[Timeline: zoom vào spike]
    D[Flame graph: self / total / call path]
    E[Loki: logs cùng service và thời gian]
    F[Tempo: trace/span request liên quan]
    G[Trace to profiles nếu bridge có hỗ trợ]
    H[Đối chiếu bằng chứng và xác định bước tối ưu]
    A --> B --> C --> D
    D --> E --> H
    D --> F --> H
    F --> G --> H
```

Correlation chỉ có giá trị khi service, environment, version, time range và labels tương ứng. Một Flame graph tổng hợp một giờ không thể gắn chắc chắn với một trace kéo dài 200 ms nếu không có span profiling hoặc profile ID liên kết.

## 15. Exemplar và đi từ spike tới profile cụ thể

Exemplar trong profiling có thể đại diện một profile mẫu tại timestamp/value cụ thể trên time-series graph. Khi hỗ trợ và được bật:

1. Xem metric profile timeline;
2. Bật Exemplars;
3. Chọn marker tại spike;
4. Kiểm tra profile ID, timestamp, value và labels;
5. Chọn View profile;
6. Flame graph chuyển sang profile cụ thể thay vì profile aggregate của toàn range.

Điều này giúp chuyển từ **xu hướng tổng hợp** sang **một profile mẫu**. Không phải mọi điểm trên time series đều có exemplar. Không thấy marker không chứng minh không có profiles; có thể do ingestion, sampling hoặc backend.

## 16. Performance và giới hạn khi truy vấn

### 16.1. Time range quá rộng

Flame graph trên khoảng thời gian dài cần backend merge nhiều profile, có thể tăng query time, memory và render cost. Bắt đầu với một khoảng ngắn, ví dụ vài phút quanh spike, rồi mở rộng dần.

### 16.2. Label selector quá rộng

Selector chỉ theo service có thể bao gồm nhiều pod/instances/versions. Nếu cần điều tra một rollout, thêm version/namespace/cluster. Nếu cần tổng quan service, đừng thêm pod selector khiến bỏ sót một phần population.

### 16.3. Max Nodes

Max Nodes giới hạn số node render. Giá trị mặc định hiển thị trong query editor có thể là 16384 theo tài liệu hiện hành, nhưng có thể thay đổi theo phiên bản/cấu hình. Tăng node limit có thể làm graph chi tiết hơn nhưng tăng chi phí render.

### 16.4. Limit và Group by

Khi query Metric và Group by nhiều labels, số time series có thể lớn. Đặt Limit để giới hạn series trả về; không nhầm option này với số nodes của Flame graph. Limit áp dụng metric series trong ngữ cảnh được hỗ trợ, không giới hạn profile query.

### 16.5. Profile annotations

Một số query options có thể hiển thị profiling annotations như sampling/throttling events trên metric results. Dùng chúng để hiểu khi nào ingestion/profile collection bị giới hạn; không coi chúng là application log hoặc deployment annotation nếu nguồn không nói vậy.

## 17. Troubleshooting: không thấy profile hoặc Flame graph sai

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| No data | Time range không có profile | Mở rộng time range vừa phải |
| No data | Ứng dụng chưa gửi profile | Kiểm tra SDK/Alloy và ingestion health |
| No data | Chọn sai profile type | Chọn type có sẵn cho service |
| No data | Selector quá chặt | Bỏ bớt labels, kiểm tra service_name |
| Flame graph trống dù query chạy | Query Type chỉ Metric | Chọn Profile hoặc Both trong Explore |
| Query trả dữ liệu nhưng graph render lỗi | Profile response không hợp lệ hoặc node count lớn | Query inspector, thu hẹp time range/Max Nodes |
| Graph timeout trên range dài | Backend merge nhiều profile | Bắt đầu với vài phút rồi mở rộng |
| Hàm hiển thị unknown/địa chỉ | Thiếu symbols hoặc stack unwinding | Kiểm tra debug symbols, frame pointers/unwind data và profiler |
| Flame graph không có chi tiết | Sampling rate hoặc max nodes thấp | Kiểm tra sampling và zoom time range |
| CPU profile không giải thích latency | Request có thể chờ I/O/lock | Xem wall profile, block/mutex và trace |
| Alloc space lớn nhưng heap ổn định | Nhiều allocation tạm được thu hồi | So alloc với in-use profiles |
| In-use memory cao | Object còn được giữ/reference | Xem in-use profile, heap/GC và object lifecycle |
| Profile type không có | Runtime/SDK không hỗ trợ hoặc chưa bật | Kiểm tra profile types/instrumentation |
| Trace-to-profiles link không xuất hiện | Thiếu bridge hoặc attribute | Kiểm tra pyroscope.profile.id và Tempo config |
| Span profile không có dữ liệu | Chưa có span profiling hoặc sai profile type | Kiểm tra bridge; span profiles hiện hỗ trợ CPU |
| eBPF profile không link tới span | eBPF không gắn active span context | Dùng profile service-level hoặc SDK + bridge |
| Profile không khớp trace | Clock/time range hoặc labels lệch | Kiểm tra timestamp, service tags, trace/span ID |
| Diff flame graph gây hiểu nhầm | So sánh khác profile type/population hoặc chỉ share | Chuẩn hóa baseline/comparison, xem absolute metrics |
| Dashboard variable không lọc | Sai label/value hoặc interpolation không hỗ trợ | Xem query sau interpolation |
| Không truy cập được profile | Sai endpoint, auth, tenant hoặc RBAC | Kiểm tra datasource, tenant và quyền |

### 17.1. Quy trình No data

```mermaid
flowchart TD
    A[Pyroscope query No data]
    B{Datasource và tenant đúng?}
    C[Kiểm tra URL, auth, tenant, Save & test]
    D{Service/profile type đúng?}
    E[Chọn service và profile type có dữ liệu]
    F{Time range và labels phù hợp?}
    G[Mở rộng time range, bỏ filter từng bước]
    H{Ứng dụng đang gửi profile?}
    I[Kiểm tra SDK/Alloy, collector và ingestion]
    J[Query inspector, backend health và retention]
    A --> B
    B -->|Không| C
    B -->|Có| D
    D -->|Không| E
    D -->|Có| F
    F -->|Không| G
    F -->|Có| H
    H -->|Không| I
    H -->|Có| J
```

Thử từng lớp một. Không đồng thời đổi datasource, profile type, time range và labels vì sẽ khó xác định nguyên nhân.

## 18. Bảo mật, privacy và vận hành

Profile data có thể tiết lộ tên hàm, package, cấu trúc code, endpoint, query database hoặc thông tin runtime. Khi thiết kế:

- Không ghi secrets/token/password vào profile labels;
- Tránh labels chứa user ID, session ID, raw URL hoặc payload nhạy cảm;
- Áp dụng RBAC/tenant isolation cho Pyroscope datasource và Grafana folders;
- Kiểm soát ai được xem source-level symbols và profile exports;
- Quản lý authentication qua secrets, không hard-code trong dashboard;
- Kiểm tra retention theo yêu cầu bảo mật và vận hành;
- Đánh giá profiler overhead ở môi trường đại diện;
- Ghi rõ profile types được bật và sampling settings.

Ẩn function/label ở dashboard không thay thế quyền backend. Người có quyền truy vấn datasource hoặc tải profile export có thể tiếp cận dữ liệu sâu hơn phần panel đang hiển thị.

## 19. Provisioning và duy trì dashboard profiling

Khi quản lý dashboard bằng provisioning/version control, cần kiểm tra:

1. Pyroscope datasource UID có ổn định không?
2. Profile type có sẵn trên tất cả môi trường không?
3. Label selector có dùng đúng schema labels của môi trường?
4. Time range mặc định có phù hợp để profile query không quá rộng?
5. Query Type Profile/Metric có khớp visualization không?
6. Group by/Limit/Max Nodes có được đặt đúng phạm vi?
7. Variables có hỗ trợ nội suy trong trường đang dùng không?
8. Trace to profiles mapping có trỏ đúng Pyroscope datasource và profile type?
9. Tempo spans có attribute/bridge data cần thiết không?
10. Quyền viewer có thể mở các datasource liên quan không?
11. Dashboard clone/import có giữ UID, panel links và datasource mapping không?
12. Grafana version đích có hỗ trợ Pyroscope datasource/Profiles Drilldown tương ứng không?

Không sao chép một cấu hình dashboard hoặc datasource từ phiên bản khác mà không kiểm tra schema. Provision trên staging, xác minh query, flame graph, variables và links trước khi promote.

## 20. Bài thực hành: tìm hàm gây CPU tăng và allocation pressure

**Bối cảnh giả định:** dịch vụ `checkout` có Pyroscope profiles, Prometheus metrics, Loki logs và Tempo traces. Sau một lần deploy, CPU tăng và p95 latency cao hơn. Mục tiêu là xác định call path tiêu thụ CPU, phân biệt allocation churn với memory retention, rồi liên kết profile với trace nếu bridge hỗ trợ.

### Phần A — Kiểm tra dữ liệu và profile types

1. Xác nhận Grafana version và Pyroscope datasource đã kết nối.
2. Mở Explore, chọn Pyroscope.
3. Chọn profile type CPU từ danh sách; xác minh có profile data cho checkout.
4. Kiểm tra labels service_name, namespace, cluster, version và pod.
5. Chọn time range ngắn quanh spike; chạy query không có filter quá chặt.
6. Kiểm tra query type Profile/Metric/Both theo khả năng Explore.

### Phần B — Đọc CPU Flame graph

7. Chọn Profile type CPU và label selector checkout/production.
8. Mở timeline, zoom vào đoạn CPU tăng.
9. Xem Flame graph và Top Table.
10. Tìm frame có Self CPU lớn; ghi lại Total CPU và caller/callee.
11. Mở Sandwich/Call tree nếu giao diện hỗ trợ.
12. Đối chiếu cùng thời điểm với Prometheus CPU utilization và requests/s.
13. Ghi giả thuyết code path có thể gây CPU, không kết luận chỉ từ một frame.

### Phần C — Phân biệt allocation và memory retention

14. Chọn Alloc space; tìm hàm tạo nhiều bytes.
15. Chọn Alloc objects nếu có; xác định nơi tạo nhiều object.
16. Chọn In-use space/objects nếu runtime cung cấp; tìm vùng giữ heap.
17. So sánh allocation với in-use, GC metrics và working set.
18. Viết kết luận phân biệt allocation churn với memory leak/retention.

### Phần D — So sánh trước và sau deploy

19. Mở Diff Flame graph/Comparison view nếu phiên bản hỗ trợ.
20. Chọn cùng service và profile type cho baseline và comparison.
21. Chọn hai time ranges tương ứng trước/sau deploy.
22. Giữ labels/population tương đương; so sánh function share.
23. Đối chiếu absolute CPU/memory metrics để tránh hiểu share là tổng tài nguyên.
24. Ghi function/call path có thay đổi lớn và bằng chứng đi kèm.

### Phần E — Correlate trace span và profile

25. Mở Tempo datasource và cấu hình Trace to profiles nếu môi trường có SDK + bridge.
26. Kiểm tra span có attribute `pyroscope.profile.id`.
27. Mở trace checkout, chọn span có profile link.
28. Chọn Profiles for this span và đọc CPU Flame graph nhúng/mở trong Explore.
29. Nếu không có link, kiểm tra bridge, tags, profile type và time range; nếu thu thập eBPF-only, ghi rõ chưa có span-level correlation.
30. Đối chiếu logs Loki và metrics Prometheus cùng service/time range.

### Phần F — Báo cáo

31. Ghi profile type, đơn vị, labels, time range và sampling/collection context.
32. Nêu function có Self/Total lớn và nhánh gọi liên quan.
33. Phân biệt profile evidence với giả thuyết nguyên nhân.
34. Đề xuất phép đo/benchmark hoặc thay đổi code cần kiểm chứng.
35. Ghi giới hạn: sampling, symbols, missing profile types, trace completeness và retention.

### Tiêu chí đạt

| Năng lực | Bằng chứng |
|---|---|
| Profile type | Chọn đúng CPU/alloc/in-use/lock theo câu hỏi |
| Labels | Lọc đúng service/environment/version/pod |
| Flame graph | Giải thích width, stack depth, Self và Total |
| CPU analysis | Tìm call path CPU-intensive và đối chiếu metrics |
| Memory analysis | Phân biệt allocation churn với retained heap |
| Diff | So sánh cùng profile type/population, hiểu normalized share |
| Explore | Dùng query type và time range phù hợp |
| Variables | Kiểm tra label/profile type interpolation |
| Trace correlation | Xác minh span bridge và profile link khi hỗ trợ |
| Multi-signal | Đối chiếu Prometheus, Loki, Tempo |
| Quality | Nhận biết sampling, symbols, retention và overhead |
| Security | Không lộ secrets/PII; quyền datasource đúng |

## 21. Câu hỏi tự kiểm tra

1. Continuous profiling khác một lần chạy profiler thủ công như thế nào?
2. Pyroscope Flame graph cần profile type để xác định đại lượng nào?
3. CPU time khác wall time ở câu hỏi điều tra nào?
4. Alloc space khác In-use space ra sao?
5. Alloc objects khác In-use objects ở điểm nào?
6. Mutex count khác mutex duration như thế nào?
7. Vì sao không phải mọi runtime đều có cùng profile types?
8. Trong Flame graph, chiều ngang và chiều dọc thể hiện điều gì?
9. Vì sao Flame graph không phải timeline?
10. Self và Total khác nhau như thế nào?
11. Frame Total lớn nhưng Self nhỏ gợi ý điều gì?
12. Vì sao không thể so độ rộng CPU graph và memory graph trực tiếp?
13. Query Type Profile, Metric và Both khác nhau thế nào?
14. Vì sao Both chỉ phù hợp Explore trong query editor hiện hành?
15. Group by và Limit áp dụng cho loại kết quả nào?
16. Max Nodes thấp có thể ảnh hưởng điều gì?
17. Diff Flame graph tăng share có chứng minh absolute CPU tăng không?
18. Vì sao phải giữ cùng profile type và labels khi so sánh baseline/comparison?
19. Trace to profiles cần những thành phần nào?
20. Attribute `pyroscope.profile.id` có vai trò gì?
21. Span profiles hiện hỗ trợ profile type nào theo tài liệu Pyroscope?
22. Vì sao eBPF-only profile không tự tạo link tới từng span?
23. Không tìm thấy profile có chứng minh ứng dụng không chạy không?
24. Vì sao trace dài không nhất thiết là CPU bottleneck?
25. Khi nào nên xem Alloc profile và khi nào xem In-use profile?

**Gợi ý:** (1) liên tục theo thời gian thay vì chỉ một lần; (2) CPU/memory/count/duration theo type; (3) CPU thực thi vs thời gian quan sát/chờ; (4) bytes cấp phát vs bytes đang giữ; (5) số object tạo vs còn tồn tại; (6) số lần vs thời gian; (7) SDK/runtime/profiler khác nhau; (8) tỷ trọng giá trị và call-stack depth; (9) trục ngang không phải thời gian; (10) exclusive vs inclusive; (11) child functions có thể tốn tài nguyên; (12) khác đơn vị; (13) flame graph, time series, cả hai; (14) dashboard panel chỉ một visualization; (15) metric series; (16) gộp/giảm chi tiết node; (17) không, diff normalized share; (18) để so sánh cùng đại lượng/population; (19) Pyroscope, Tempo, SDK, OTel và span bridge; (20) đánh dấu span có profile liên kết; (21) CPU; (22) không có active span context từ eBPF-only; (23) không; (24) có thể chờ I/O/lock; (25) allocation pressure vs memory retention.

## 22. Ghi nhớ

**Kết nối Pyroscope và đọc Flame graph theo tài nguyên được đo** bắt đầu bằng việc chọn đúng profile type. CPU profile giúp tìm call path tiêu thụ CPU; wall profile có thể cho thấy thời gian chờ; alloc profiles cho biết allocation churn; in-use profiles cho biết memory còn được giữ; goroutine, mutex và block profiles trả lời các câu hỏi concurrency khác nhau. Trong Flame graph, **chiều ngang biểu diễn giá trị profile, chiều dọc biểu diễn call-stack hierarchy**; **Self** là phần trực tiếp của frame, **Total** gồm cả các hàm con. Dùng Explore/Profiles Drilldown để lọc service, labels, profile type và time range; dùng Diff để so tỷ trọng nhưng luôn đối chiếu absolute metrics. Trace to profiles chỉ hoạt động khi profiling, tracing và span-profiling bridge được instrument đúng; eBPF profile service-level không tự tạo span link. Cuối cùng, liên kết profile với Prometheus, Loki và Tempo để kiểm chứng, đồng thời lưu ý sampling, symbols, retention, overhead và quyền. Flame graph có giá trị khi **đơn vị được hiểu đúng, call path được đọc đúng và kết luận được đối chiếu với workload thực tế**.

## 23. Tài liệu tham khảo chính thức

- [Grafana Pyroscope – Continuous profiling](https://grafana.com/docs/pyroscope/latest/introduction/continuous-profiling/)
- [Grafana Pyroscope – Profile types and instrumentation](https://grafana.com/docs/pyroscope/latest/configure-client/profile-types/)
- [Grafana – Pyroscope data source](https://grafana.com/docs/grafana/latest/datasources/pyroscope/)
- [Grafana – Query profile data](https://grafana.com/docs/grafana/latest/datasources/pyroscope/query-editor/)
- [Grafana – Pyroscope template variables](https://grafana.com/docs/grafana/latest/datasources/pyroscope/template-variables/)
- [Grafana – Flame graphs](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/profiles/concepts/flame-graphs/)
- [Pyroscope – Self vs. Total](https://grafana.com/docs/pyroscope/latest/view-and-analyze-profile-data/self-vs-total/)
- [Grafana – Configure Trace to profiles](https://grafana.com/docs/grafana/latest/datasources/pyroscope/configure-traces-to-profiles/)
- [Pyroscope – Link tracing and profiling with Span Profiles](https://grafana.com/docs/pyroscope/latest/configure-client/trace-span-profiles/)
- [Grafana – Troubleshoot Pyroscope data source](https://grafana.com/docs/grafana/latest/datasources/pyroscope/troubleshooting/)
