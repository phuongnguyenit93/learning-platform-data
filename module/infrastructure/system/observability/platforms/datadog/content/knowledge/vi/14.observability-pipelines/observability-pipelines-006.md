# Xử lý logs và metrics theo khả năng của phiên bản Worker

Observability Pipelines Worker là runtime thực thi pipeline. Những tín hiệu, giao thức, processors và destinations có thể dùng phụ thuộc phiên bản, thế hệ cấu hình và cách triển khai. Không nên lấy một ví dụ hỗ trợ logs hoặc một màn hình có số liệu Worker làm bằng chứng rằng runtime đó xử lý được mọi metrics ứng dụng.

Bài học xây dựng cách xác nhận khả năng trước khi đưa logs và metrics qua Worker. Mục tiêu là giữ ngữ nghĩa của từng loại dữ liệu, chọn tuyến thay thế rõ ràng khi chưa hỗ trợ và kiểm chứng đầu cuối theo đúng phiên bản đang chạy.

Không có số phiên bản Worker cụ thể được cố định trong bài. Khi thực hành, cần điền ma trận bằng thông tin của bản triển khai cùng tài liệu phát hành/tương thích áp dụng cho nó, thay vì suy từ tên sản phẩm chung.

## 1. Bốn ý nghĩa khác nhau của từ metrics

| Loại dữ liệu | Nguồn | Điều cần phân biệt |
| --- | --- | --- |
| Metrics nghiệp vụ/hạ tầng đi vào pipeline | Ứng dụng, Agent, collector hoặc nguồn metric khác | Cần source, cấu trúc metric và output được Worker hỗ trợ |
| Metrics tạo từ logs | Phép đếm hoặc đại lượng suy từ các bản ghi | Là biến đổi tạo tín hiệu mới, không đồng nghĩa nhận mọi metric đầu vào |
| Telemetry của Worker | Runtime báo throughput, lỗi, tài nguyên, buffer theo khả năng | Phục vụ vận hành Worker, không chứng minh pipeline metrics bên ngoài tồn tại |
| Metrics đi ngoài Worker | Agent hoặc nguồn gửi trực tiếp theo tuyến riêng | Có thể cùng hệ thống quan sát nhưng không qua processors của Worker |

Một dashboard có metrics Worker chỉ chứng minh một đường telemetry quản lý đang cung cấp dữ liệu tương ứng. Nó không tự chứng minh source metrics tùy chỉnh đã được nhận, biến đổi và chuyển tiếp.

## 2. Logs và metrics có mô hình khác nhau

### 2.1. Log là bản ghi có nội dung và ngữ cảnh

Ví dụ tổng hợp:

```json
{
  "service": "learning-checkout-api",
  "env": "lab",
  "event_name": "request_completed",
  "duration_ms": 1200,
  "message": "Synthetic checkout completed"
}
```

Đây vẫn là một log dù có field numeric. Một processor JSON đọc được `duration_ms` chưa tự biến nó thành distribution metric.

### 2.2. Metric cần hợp đồng số liệu

Một phép đo metric cần các thông tin như:

```text
Tên metric
Kiểu dữ liệu
Giá trị hoặc cấu trúc phân bố
Timestamp và interval khi có nghĩa
Nguồn/resource cùng tags
Đơn vị và cách tổng hợp
```

Gauge, phần tăng counter, tổng tích lũy và distribution không thể được chuyển đổi tùy ý như những chuỗi message.

### 2.3. Cùng dùng HTTP không có nghĩa cùng giao thức dữ liệu

Một source HTTP logs và một source metrics có thể yêu cầu endpoint, schema, xác thực hoặc content type khác nhau. Gửi JSON metric vào một cổng nhận logs có thể chỉ tạo một log chứa JSON hoặc bị từ chối, chưa phải metrics pipeline.

Phân loại theo tín hiệu và connector, không chỉ theo giao thức mạng ở lớp ngoài.

## 3. Xác định chính xác phiên bản đang chạy

Cần ghi nhiều lớp:

| Lớp | Nội dung |
| --- | --- |
| Runtime | Phiên bản/build Worker thực sự chạy |
| Artifact | Gói/image và thông tin cố định theo cơ chế triển khai |
| Nguồn cấu hình | Repository, chart/manifest hoặc quy trình quản lý tương ứng |
| Cấu hình pipeline | Revision/hash hoặc thông tin có thể đối chiếu nếu được cung cấp |
| Control plane | Khả năng cấu hình/tính năng và thế hệ schema đang dùng |
| Connector liên quan | Source, processor và destination cụ thể |

Image tag trong manifest không tự chứng minh mọi instance đã được thay. Một cấu hình lưu trong control plane không tự chứng minh runtime đã nạp.

Dùng thông tin phiên bản từ runtime và hệ thống triển khai theo cách bản cài hỗ trợ. Tránh dùng một nhãn thay đổi được như bằng chứng duy nhất khi cần tái tạo.

### 3.1. Fleet có nhiều phiên bản

Một nhóm Worker có thể đã nâng cấp còn nhóm khác chưa. Pipeline dùng một tính năng mới có thể chỉ chạy được ở một phần fleet.

Lập phạm vi theo phiên bản, OS/kiến trúc khi liên quan và nguồn cấu hình. Không kết luận toàn hệ thống hỗ trợ chỉ vì một canary nhận được dữ liệu.

### 3.2. Không suy khả năng từ số lớn hơn

Phiên bản/thế hệ mới có thể đổi schema, mặc định hoặc phạm vi tính năng. Cần đọc thông tin tương thích của bản thực tế, nhất là khi chuyển giữa các thế hệ triển khai.

Một file mẫu cũ chứa một component không tự bảo đảm component đó tồn tại hoặc có cùng semantics ở bản hiện tại.

## 4. Xây ma trận source–processor–destination

Một đường chỉ dùng được khi toàn chuỗi cần thiết được hỗ trợ.

```text
Tín hiệu + định dạng nguồn
  → source nhận được
  → processor hiểu đúng mô hình
  → destination phát được định dạng phù hợp
```

Bảng kiểm chứng:

| Tín hiệu | Source/giao thức | Processor cần | Destination | Trạng thái |
| --- | --- | --- | --- | --- |
| Logs JSON | Connector đã chọn | Parse/chỉnh field/lọc/che | Đích logs đã chọn | Đã xác nhận/chưa xác nhận/không hỗ trợ |
| Gauge ứng dụng | Connector metrics cụ thể | Xử lý metric tương ứng nếu có | Đích metrics | Theo bản triển khai |
| Counter/count/rate | Connector và temporality nguồn | Chuyển/giữ đúng nghĩa | Đích hỗ trợ loại đó | Theo bản triển khai |
| Histogram/distribution | Định dạng phân bố cụ thể | Khả năng giữ/chuyển cấu trúc | Đích tương thích | Theo bản triển khai |
| Metric sinh từ logs | Logs source | Processor tạo metric nếu được hỗ trợ | Tuyến đầu ra thích hợp | Theo bản triển khai |

Không đánh dấu “có” chỉ vì tên processor nghe tương tự. Cần biết nó nhận loại dữ liệu nào và tạo loại gì.

### 4.1. Tính năng thấy trong UI chưa đủ

Khả năng có trong control plane, quyền/tài khoản và runtime tương thích đều cần phù hợp. Nếu cấu hình mới hơn runtime, hành vi có thể là lỗi nạp hoặc một trạng thái khác theo hỗ trợ; không mặc định nó tự hạ cấp an toàn.

### 4.2. Ghi nguồn bằng chứng

Với mỗi ô quan trọng, ghi thông tin phiên bản/tài liệu áp dụng và một phép thử. Khi nâng cấp, biết những đường nào cần chạy lại thay vì kiểm tra ngẫu nhiên.

## 5. Thiết kế khi Worker chỉ xác nhận được tuyến logs

Một kiến trúc hợp lệ có thể tách tín hiệu:

```mermaid
flowchart LR
    A[Ứng dụng/Agent] -->|Logs| W[Worker có tuyến logs đã kiểm chứng]
    W --> L[Datadog Logs hoặc đích logs phù hợp]
    A -->|Metrics theo tuyến riêng| M[Datadog Metrics qua đường hỗ trợ]
    W -->|Telemetry runtime| T[Quan sát sức khỏe Worker]
```

Mô hình này giữ logs qua những bước lọc/che cần thiết nhưng không ép metrics vào một source chưa được xác nhận.

Cần ghi rõ processors của Worker không tác động metrics đi ngoài tuyến. Nếu cần cùng chính sách tag hoặc dữ liệu, thực hiện bằng cơ chế được hỗ trợ ở tuyến metrics và kiểm chứng riêng.

Không xem “tất cả đều vào Datadog” là bằng chứng tất cả đã qua cùng một pipeline.

## 6. Thiết kế khi một tuyến metrics được hỗ trợ

Nếu phiên bản thực tế đã xác nhận đủ khả năng, có thể thiết kế:

```text
Nguồn metrics được hỗ trợ
  → source connector tương ứng
  → các phép xử lý metric được hỗ trợ
  → destination metrics tương thích
```

### 6.1. Gauge

Gauge mô tả trạng thái. Bỏ hoặc đổi giá trị khi lỗi nguồn cần hợp đồng rõ; không gửi 0 chỉ vì một processor không lấy được số.

Nếu nhiều mẫu bị gộp, phải biết giữ cuối, trung bình, max hay cơ chế nào. Mỗi lựa chọn làm dữ liệu trả lời câu hỏi khác.

### 6.2. Counter, count và rate

Cần phân biệt:

```text
Tổng tích lũy từ lúc khởi động
Phần tăng trong một khoảng
Tốc độ đã chuẩn hóa theo thời gian
```

Giữ đúng timestamp, interval/temporality và reset theo khả năng nguồn/đích. Một tổng tích lũy bị gửi như phần tăng mới có thể làm số đếm sai lớn.

### 6.3. Histogram và distribution

Đây có thể là bucket, sketch hoặc dạng phân bố khác theo giao thức. Không thay mọi quan sát bằng mean rồi kỳ vọng vẫn tính được percentile toàn bộ.

Source nhận được một loại histogram không tự bảo đảm destination có thể nhận cùng cấu trúc mà không cần mapping. Kiểm tra tên, loại, count, sum, bucket/quantile hoặc cấu trúc tương ứng trong output thực tế.

### 6.4. Tags và resource

Đổi hoặc bỏ một chiều có thể gộp những chuỗi khác nhau. Nếu hai worker cùng đo một queue chung, cộng chúng không có cùng nghĩa với tổng hai queue độc lập.

Chuẩn hóa theo hợp đồng và kiểm tra số chuỗi. Không thêm một ID ngẫu nhiên mỗi lần gửi để tránh va chạm danh tính.

## 7. Metrics tạo từ logs là một đường khác

Giả sử log request kết thúc có `duration_ms`. Nếu phiên bản Worker có processor phù hợp, có thể thiết kế một phép biến đổi từ log sang metric theo khả năng hỗ trợ.

Cần định nghĩa:

| Mục | Câu hỏi |
| --- | --- |
| Tập đầu vào | Log nào đi tới bước tạo metric? |
| Đơn vị quan sát | Một log, một request hay một attempt theo hợp đồng? |
| Phép biến đổi | Count hoặc lấy giá trị numeric thành loại được hỗ trợ? |
| Tags | Những chiều nào được đưa sang metric? |
| Vị trí | Tạo metric trước hay sau filter/sampling logs? |
| Output | Metric được gửi bằng tuyến nào? |

### 7.1. Vị trí làm thay tập quan sát

Tạo count trước khi loại health check và tạo count sau bước đó cho hai nghĩa khác nhau. Nếu lấy mẫu logs trước, metric suy ra không tự là toàn traffic.

### 7.2. Một request có thể có nhiều log

Đếm mọi log error không tự là số request lỗi. Chọn sự kiện kết quả cuối hoặc đơn vị phù hợp và kiểm chứng retry/bản ghi lặp.

### 7.3. Không nhầm với telemetry Worker

Một bộ đếm throughput của Worker mô tả dòng dữ liệu ở runtime, không thay thế metric nghiệp vụ có hợp đồng riêng. Số record đi qua có thể khác số request ứng dụng.

## 8. Khác biệt giữa processor logs và processor metrics

| Thao tác | Trên logs | Trên metrics cần xem thêm |
| --- | --- | --- |
| Đổi field | Tạo/đổi thuộc tính bản ghi | Có tác động danh tính series, tên hoặc resource không? |
| Chuyển số thành string | Có thể phù hợp một trường phân loại | Có thể làm metric không còn hợp lệ |
| Lọc | Loại bản ghi khỏi nhánh | Mất mẫu/chuỗi, ảnh hưởng tỷ lệ và dữ liệu thiếu |
| Sampling | Chọn một phần logs | Cần ngữ nghĩa/trọng số theo loại metric và cơ chế hỗ trợ |
| Tổng hợp | Có thể nhóm/tạo dữ liệu mới nếu hỗ trợ | Phải giữ loại, cửa sổ, đơn vị và khả năng gộp |
| Che nội dung | Thay/remove trường hoặc message | Không thay giá trị numeric tùy ý để “che” mà vẫn gọi cùng metric |

Tên thao tác giống nhau không cho phép dùng cùng schema cấu hình. Không dán rule của Agent hoặc pipeline logs vào một component metric mà chưa xác nhận API/cú pháp.

## 9. Ma trận kiểm chứng đầu cuối

Một phép thử phải phù hợp từng tín hiệu, không chỉ kiểm tra cổng nhận đang mở.

### 9.1. Logs

Tạo vài bản ghi tổng hợp có event_name, field numeric và trường cần che. Xác nhận parse, filter, output cùng timestamp/service/env đúng.

### 9.2. Gauge

Gửi các giá trị trạng thái hữu hạn qua đúng source metrics, rồi kiểm tra tên, tag, đơn vị và cách gộp. Dữ liệu có số trong log không thay cho phép thử này.

### 9.3. Count/counter

Tạo số sự kiện biết trước trong khoảng biết trước. Kiểm tra loại đích, interval và biểu diễn count/rate phù hợp. Nếu nguồn tích lũy, kiểm tra reset trong lab khi đó là yêu cầu của tuyến.

### 9.4. Phân bố

Dùng tập nhỏ có độ lệch rõ, chẳng hạn 100, 100 và 1000 ms. Xác nhận số quan sát và thống kê được hỗ trợ, không chỉ một mean 400 ms.

Bài thử cần biết cơ chế lấy mẫu, buffer và giới hạn truyền có ảnh hưởng không. Một output chấp nhận dữ liệu không tự chứng minh cấu trúc phân bố đã giữ đúng.

### 9.5. Telemetry quản lý

Kiểm tra phiên bản, trạng thái cấu hình và sức khỏe Worker riêng với kết quả payload. Hai bằng chứng bổ sung cho nhau.

## 10. Ghi rõ điều chưa hỗ trợ hoặc chưa xác nhận

Ba trạng thái cần tách:

| Trạng thái | Hành động phù hợp |
| --- | --- |
| Đã xác nhận | Có thông tin tương thích và phép thử thành công cho đường cụ thể |
| Chưa xác nhận | Giữ đường hiện tại hoặc thử ở lab trước khi chuyển |
| Không hỗ trợ theo bản đang dùng | Chọn đường khác hoặc một thay đổi phiên bản có kế hoạch |

Không đưa traffic production vào một connector không rõ rồi chờ số liệu xuất hiện. Cũng không xem một lỗi cấu hình là bằng chứng phải đổi toàn bộ kiến trúc trước khi phân loại.

### Đường thay thế cần giữ hợp đồng

Có thể giữ metrics qua Agent/API/collector khác được hỗ trợ và chỉ đưa logs qua Worker. Nếu đổi tuyến, kiểm tra service/env/version, resource và kiểu dữ liệu để tránh tạo hai chuẩn.

Một fallback không nên bỏ qua bước che/lọc bắt buộc của logs. Quyết định đường thay thế phải theo từng tín hiệu và chính sách.

## 11. Nâng phiên bản có thể đổi điều gì?

- Source/destination mới hoặc thay schema.
- Processor và tùy chọn khác trước.
- Mặc định parse, buffer, retry hoặc tags thay đổi.
- Cách xử lý một loại metric hoặc dữ liệu lỗi khác.
- Khả năng cấu hình từ control plane thay đổi.
- Yêu cầu tương thích với artifact/cấu hình.

Chọn phiên bản đích có căn cứ, không tự lấy một nhãn “mới nhất” cho từng instance. Ghi bản đang chạy, cấu hình trước và bộ fixture cần kiểm tra.

### Quy trình theo nhóm

1. Lập ma trận các đường đang dùng.
2. Xác nhận thông tin tương thích cho phiên bản đích.
3. Chuẩn bị cấu hình và cách khôi phục được hỗ trợ.
4. Thử một Worker/nhóm nhỏ đại diện.
5. Kiểm tra logs, metrics hoặc tuyến riêng theo phạm vi thật.
6. Đối chiếu tên/kiểu/tag/đơn vị cùng sức khỏe runtime.
7. Mở rộng sau khi đạt tiêu chí.

Đừng chỉ xác nhận số phiên bản đổi. Một metric bị chuyển sai loại có thể vẫn có điểm và không làm Worker crash.

## 12. Một hồ sơ khả năng có thể duy trì

Ví dụ tài liệu thiết kế:

```yaml
capability_record:
  worker_build: "<BAN_RUNTIME_DA_XAC_NHAN>"
  configuration_revision: "<REVISION>"
  deployment_scope: lab
  logs_path:
    source: "<CONNECTOR_LOGS>"
    processors: "<CAC_BUOC_DA_THU>"
    destination: "<DICH_LOGS>"
    evidence: "<FIXTURE_VA_KET_QUA>"
  metrics_path:
    mode: "<QUA_WORKER_HOAC_TUYEN_RIENG>"
    supported_types: "<CAC_LOAI_DA_XAC_NHAN>"
    evidence: "<KET_QUA_THEO_TUNG_LOAI>"
  worker_telemetry:
    purpose: runtime_health
```

Đây không phải cấu hình Worker. Nó giúp người vận hành biết câu “hệ thống hỗ trợ metrics” đang nói về đường nào và bằng chứng gì.

## 13. Chẩn đoán các tình huống dễ nhầm

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| Có metrics Worker nhưng custom metrics không thấy | Telemetry quản lý khác payload; kiểm tra source/type/output metrics |
| Logs tới nhưng metric source lỗi | Hai connector và khả năng tín hiệu khác nhau |
| Numeric field có trong log nhưng không có metric | Chưa có phép tạo metric hoặc đường xuất tương ứng |
| Cấu hình có component không nạp | Phiên bản/thế hệ schema và tên/tùy chọn được hỗ trợ |
| Gauge có điểm nhưng counter sai lớn | Temporality, reset, interval và mapping loại |
| Percentile mất hoặc khác nghĩa | Phân bố bị rút gọn/chuyển sai cấu trúc |
| Một phần fleet hoạt động | Khác runtime build/cấu hình/phạm vi hỗ trợ |
| Tags mất sau chuyển tuyến | Mapping resource, origin và metadata theo đường mới |
| Dữ liệu lặp | Tuyến cũ và mới cùng phát hoặc nguồn bị đọc chồng |

## 14. Mức sử dụng và trách nhiệm vận hành

Mỗi tuyến được hỗ trợ vẫn tiêu thụ tài nguyên source, Worker/collector, mạng và destination. Xử lý nhiều tags/series hoặc phân bố có thể có workload khác với parse vài log đơn giản.

Theo dõi theo loại dữ liệu và từng component, không chỉ throughput tổng. Giữ số chuỗi/tag có chủ đích, tránh ID từng request trong metric tags.

Cách ghi nhận sử dụng và tính năng cụ thể phụ thuộc sản phẩm/tài khoản. Không kết luận hỗ trợ một tín hiệu đồng nghĩa được dùng vô hạn hoặc có cùng mô hình với telemetry nội bộ.

## 15. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Dùng tên Worker để suy mọi tín hiệu | Chọn sai tuyến hoặc mất dữ liệu | Ma trận theo runtime và connector |
| Nhầm telemetry Worker với metrics ứng dụng | Tưởng đã kiểm chứng payload | Thử từng đường đầu cuối |
| Gửi JSON metric vào logs receiver | Dữ liệu không thành metric đúng nghĩa | Đúng source/schema/tín hiệu |
| Dùng processor logs cho metrics | Mất kiểu hoặc danh tính | Kiểm tra phạm vi API component |
| Mean thay cho phân bố | Không còn percentile đúng | Giữ cấu trúc được hỗ trợ |
| Counter tích lũy bị coi là phần tăng | Count/rate sai | Hợp đồng temporality và reset |
| UI cấu hình được coi là runtime đã hỗ trợ | Lỗi nạp hoặc triển khai không đều | Xác nhận bản chạy và trạng thái thực |
| Nâng cấp chỉ thử một gauge | Bỏ sót loại dữ liệu khác | Bộ fixture theo mọi đường quan trọng |

## 16. Bài thực hành xác nhận khả năng phiên bản

Trong môi trường được phép:

1. Ghi phiên bản/build Worker, artifact và nguồn cấu hình thực.
2. Phân biệt logs, external metrics, metric từ logs và telemetry Worker.
3. Lập ma trận source–processor–destination cho nhu cầu cụ thể.
4. Đánh dấu bằng chứng đã có, chưa có và phần không hỗ trợ.
5. Thiết kế tuyến logs cùng tuyến metrics riêng nếu cần.
6. Tạo fixture theo từng loại tín hiệu được hỗ trợ.
7. Kiểm tra tên, kiểu, đơn vị, timestamp, resource và tags ở destination.
8. Nêu ảnh hưởng khi filter/sampling nằm trước bước tạo metric từ logs.
9. Mô tả một thay đổi phiên bản cần kiểm chứng lại ma trận.
10. Ghi chủ sở hữu, giới hạn và đường thay thế cho phần chưa xác nhận.

Bài học hoàn tất khi người học có thể nói chính xác phiên bản nào xử lý tín hiệu nào qua những component nào. Cách làm này giúp Observability Pipelines trong hệ thống Datadog mở rộng theo khả năng đã được chứng minh, đồng thời giữ ngữ nghĩa logs và metrics rõ ràng khi thay cấu hình hoặc nâng runtime.