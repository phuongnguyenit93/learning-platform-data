# Tìm cùng dịch vụ qua metrics, logs và traces

Một service có thể xuất hiện trong Datadog dưới nhiều hình thức: metric đếm request, log lỗi và span trong APM. Nếu các tín hiệu mang tên service hoặc môi trường khác nhau, người điều tra phải tự ghép dữ liệu và dễ bỏ sót bằng chứng. Nếu ngữ cảnh được thống nhất, có thể đi từ một biểu hiện ở metrics sang nhóm trace liên quan, rồi tìm log của một thao tác cụ thể.

Bài học hướng dẫn tìm cùng một service qua ba tín hiệu, bắt đầu từ danh tính chung rồi đi sâu đến một request hoặc công việc. Mục tiêu là chứng minh các dữ liệu đang nói về đúng workload, đúng môi trường và đúng khoảng thời gian, đồng thời hiểu mức độ liên kết mà mỗi tín hiệu cho phép.

## 1. Hai mức liên hệ cần phân biệt

### 1.1. Liên hệ ở cấp service và khoảng thời gian

Metrics, logs và traces cùng có:

```text
service:learning-checkout-api
env:lab
version:lab-v1
```

Khi lọc cùng khoảng thời gian, người học có thể xem hành vi của cùng một nhóm workload. Đây là liên hệ ở cấp dịch vụ hoặc phiên bản.

Ví dụ, metric cho thấy tỷ lệ lỗi tăng từ 10:05 đến 10:10; logs của service trong khoảng đó chứa lỗi timeout; traces trong khoảng đó có các lời gọi phụ thuộc kéo dài. Các dữ liệu này hỗ trợ một hướng điều tra nhưng chưa tự chứng minh từng dòng log thuộc request nào trong biểu đồ.

### 1.2. Liên kết theo một công việc cụ thể

Để nối một log với đúng trace hoặc span, thường cần ngữ cảnh tracing được đưa vào log theo cơ chế tương thích. Trace ID nhận diện trace; span ID giúp nhận diện thao tác bên trong trace.

Một `request_id` do ứng dụng tạo cũng có ích cho việc tìm bản ghi liên quan, nhưng không tự trở thành trace ID. Đặt hai trường cùng giá trị một cách tùy ý không tạo ra một trace hợp lệ hoặc liên kết đúng.

| Mức liên hệ | Ngữ cảnh thường dùng | Điều có thể kết luận |
| --- | --- | --- |
| Service | `service`, `env`, thời gian | Dữ liệu thuộc cùng phạm vi dịch vụ cần điều tra |
| Phiên bản | Thêm `version` | Dữ liệu thuộc nhóm triển khai hoặc bản phát hành đã chọn |
| Trace | Trace ID hợp lệ | Bản ghi có ngữ cảnh liên quan đến trace đó theo cách được instrument |
| Span | Trace ID và span ID phù hợp | Bản ghi liên quan đến một thao tác cụ thể trong trace |

Metric tổng hợp thường không giữ một ID cho từng request. Không kỳ vọng mỗi điểm metric đều có một đường dẫn duy nhất đến đúng request đã tạo nên nó.

## 2. Điều kiện đầu vào

Cần có một service thử nghiệm với những phần đã được cấu hình:

- Ít nhất một metric có ngữ cảnh service và môi trường phù hợp.
- Logs được thu thập, có timestamp và dữ liệu đủ để nhận diện service.
- APM instrumentation tạo được trace cho các thao tác cần quan sát.
- Nếu muốn chuyển trực tiếp log sang trace, cơ chế tương quan đã được thiết lập.
- Quyền truy cập các loại dữ liệu trong đúng organization/site.

Nếu một tín hiệu chưa được bật, vẫn có thể kiểm tra các tín hiệu đang có, nhưng phải ghi rõ khoảng trống đó. Không nên tạo giả một trường trace trong log để làm giao diện trông như đã có APM.

Ví dụ xuyên suốt bài:

| Thành phần | Giá trị minh họa |
| --- | --- |
| Service | `learning-checkout-api` |
| Environment | `lab` |
| Version | `lab-v1` |
| Route chuẩn hóa | `/demo/checkout` |
| Hành vi thử | Bình thường, chậm hoặc lỗi tổng hợp |
| Phạm vi dữ liệu | Dữ liệu tạo riêng cho học tập |

Các tên metric và log bên dưới là ví dụ để hiểu cách lọc. Nếu môi trường dùng tên khác, thay bằng dữ liệu thực sự được phát và đã được kiểm chứng.

## 3. Thống nhất danh tính bằng service, env và version

Datadog sử dụng các tag `service`, `env` và `version` trong cách gắn tag thống nhất để hỗ trợ liên hệ dữ liệu. Chúng cần được cấp đúng qua từng tuyến thu thập.

```mermaid
flowchart TD
    C[Danh tính workload: service, env, version] --> M[Metrics có ngữ cảnh phù hợp]
    C --> L[Logs được nhận diện đúng]
    C --> T[Traces và spans được instrument]
    T -->|Ngữ cảnh trace được chèn đúng| L
```

### 3.1. Service phải nhận diện đúng ứng dụng

Giữ tên ổn định giúp tìm cùng một ứng dụng giữa các môi trường. Ví dụ, có thể dùng `learning-checkout-api` cho cả lab và production, rồi phân biệt bằng `env`.

Một service không nên đổi thành nhiều tên như `checkout`, `checkout-api` và `checkout-prod` do từng đội cấu hình theo cách riêng mà không có quy ước. Ngược lại, nhiều ứng dụng khác nhau cũng không nên bị gán một tên service chỉ để chúng xuất hiện cùng chỗ.

Trace phân tán có thể chứa span của nhiều service. Không cần đổi tên mọi service thành tên của service gốc để giữ liên kết; quan hệ trace được tạo bởi ngữ cảnh tracing.

### 3.2. Môi trường cần có một nghĩa thống nhất

`env:lab`, `env:test` và `env:prod` giúp phân tách traffic có mục đích khác nhau. Trước khi so sánh dữ liệu, xác nhận chúng không bị trộn giữa các nguồn.

Nếu metrics dùng `env:lab` nhưng logs dùng `env:development`, cùng một bộ lọc sẽ cho kết quả khác nhau. Nếu một nguồn bị gắn hai giá trị môi trường mâu thuẫn từ các lớp cấu hình, cần xử lý xung đột thay vì thêm mọi giá trị vào truy vấn để che vấn đề.

### 3.3. Version giúp so sánh thay đổi

`version` nên nhận diện phiên bản triển khai có ý nghĩa. Khi độ trễ tăng sau deploy, lọc theo version có thể giúp đối chiếu nhóm mới và nhóm cũ.

Không phải mọi metric hạ tầng đều gắn được version ứng dụng một cách chính xác. Một host phục vụ nhiều service không nên bị gán một version duy nhất để ép mọi dữ liệu vào cùng nhóm. Chỉ liên hệ theo version khi nguồn có quan hệ đó rõ ràng.

### 3.4. Kiểm tra dữ liệu nhận được

Một file cấu hình đã khai báo `service` chưa đủ. Cần mở dữ liệu thực tế ở mỗi tín hiệu và xác nhận:

| Tín hiệu | Cần quan sát |
| --- | --- |
| Metrics | Tag có trên metric đang dùng hay không |
| Logs | Service/env/version có được phân tích và nhận diện theo cấu hình không |
| Traces | Service/env/version của span hoặc nhóm trace đang xem có đúng không |

Các tuyến có thể dùng Agent, thư viện và pipeline khác nhau. Giá trị đúng ở logs không tự sửa một tracer đang gửi tên service khác.

## 4. Chuẩn bị một cửa sổ thử chung

Tạo một nhóm thao tác nhỏ, hữu hạn trong môi trường được phép. Ví dụ:

1. Ghi lại thời điểm bắt đầu.
2. Gửi vài request bình thường.
3. Tạo một số request chậm hoặc lỗi tổng hợp theo thiết kế lab.
4. Ghi lại thời điểm kết thúc và phiên bản đang chạy.
5. Nếu có `request_id` từ response, giữ một giá trị để tìm chi tiết.

Chọn cùng khoảng thời gian trong các giao diện Datadog. Nếu một tín hiệu đến muộn, mở rộng cửa sổ có kiểm soát và kiểm tra timestamp nguồn.

### 4.1. Đồng hồ và thời gian tiếp nhận

Thời điểm sự kiện xảy ra, thời điểm Agent đọc và thời điểm dữ liệu có thể truy vấn không nhất thiết trùng nhau. Độ trễ vận chuyển hoặc parse timestamp sai có thể khiến các tín hiệu trông không cùng thời gian.

Một log hiển thị ngoài khoảng thử chưa chắc thuộc request khác. Kiểm tra timezone và cách timestamp được nhận diện trước khi dùng thời gian làm cơ sở ghép dữ liệu.

### 4.2. Không kéo cửa sổ quá rộng ngay từ đầu

Một khoảng dài có thể trộn nhiều deploy, nhiều đợt traffic và tài nguyên đã thay đổi. Bắt đầu từ khoảng đủ chứa phép thử, sau đó mở rộng khi cần bối cảnh.

Giữ bộ lọc service và môi trường rõ ràng. Nếu đang tìm một lỗi production, dữ liệu lab có cùng thông báo lỗi không phải bằng chứng về sự cố đó.

## 5. Bước 1: tìm service qua metrics

Trong chức năng khám phá hoặc truy vấn metrics, chọn một metric thực sự do service phát hoặc có quan hệ rõ với service. Kiểm tra tag trước khi dùng nó làm điểm xuất phát.

Giả sử ứng dụng có metric đếm request `learning.checkout.requests`, với mỗi thao tác hoàn tất tăng một lần và có tag service/env/outcome phù hợp. Một truy vấn minh họa để xem số lượng theo khoảng là:

```text
sum:learning.checkout.requests{service:learning-checkout-api,env:lab}.as_count()
```

Tên metric và hợp đồng đếm phải tồn tại trong môi trường. Với counter qua DogStatsD, dữ liệu có thể được biểu diễn ở dạng rate; phép `.as_count()` được dùng theo ngữ nghĩa của dữ liệu đếm để xem số lượng theo khoảng. Không áp dụng máy móc phép này cho một gauge không cùng ý nghĩa.

Nếu metric hiện có là gauge, chọn truy vấn và phép tổng hợp phù hợp với đại lượng đó. Mục tiêu của bước này là tìm đúng service, không phải ép mọi metric vào một kiểu biểu đồ.

### 5.1. Những điều cần ghi nhận

- Tên và ý nghĩa metric.
- Đơn vị, kiểu dữ liệu và nguồn phát.
- `service` và `env` có trong phạm vi truy vấn.
- Có tách được version hoặc nguồn tài nguyên không.
- Khoảng nào xuất hiện biểu hiện cần điều tra.
- Lưu lượng có đủ để so sánh không.

Metrics cho biết mức độ và phạm vi: bao nhiêu request, tỷ lệ lỗi, phân bố độ trễ hoặc tình trạng tài nguyên. Từ đó chọn nhóm thao tác và khoảng thời gian cần xem sâu.

### 5.2. Tránh dùng host metric như metric duy nhất của service

CPU của một host có thể bao gồm nhiều tiến trình. Một tag host liên quan đến service không biến toàn bộ CPU thành CPU chỉ của service đó.

Khi điều tra, dùng metrics ở phạm vi phù hợp: tiến trình, container, service hoặc metric ứng dụng. Nếu chỉ có dữ liệu host, ghi rõ giới hạn và đối chiếu các nguồn khác.

### 5.3. Không diễn giải quá mức một điểm tổng hợp

Một điểm p95 mô tả phân vị của tập quan sát theo cơ chế nguồn và tổng hợp được dùng; nó không phải một request cụ thể tên “request p95”. Một điểm count có thể gom nhiều request từ nhiều instance.

Nếu giao diện hỗ trợ mở traces từ một biểu đồ, kết quả cần được hiểu theo phạm vi truy vấn và khả năng liên kết được cung cấp. Đừng mặc định trace đầu tiên chính là nguồn duy nhất của điểm metric đã chọn.

## 6. Bước 2: tìm logs của cùng service

Trong Logs Explorer hoặc chức năng tìm logs tương ứng, bắt đầu với cùng thời gian và phạm vi:

```text
service:learning-checkout-api env:lab
```

Đây là ví dụ dùng các trường/tag service và env đã được nhận diện đúng. Cú pháp cho một thuộc tính tùy chỉnh có thể khác với tag hoặc trường chuẩn; kiểm tra dữ liệu và cách nó được phân tích.

Một log ứng dụng có thể có nội dung như sau:

```json
{
  "timestamp": "2026-11-29T03:05:10.250Z",
  "level": "ERROR",
  "service": "learning-checkout-api",
  "env": "lab",
  "version": "lab-v1",
  "message": "Synthetic payment dependency timed out",
  "route": "/demo/checkout",
  "outcome": "dependency_error",
  "duration_ms": 1200,
  "request_id": "lab-demo-001"
}
```

Các giá trị là minh họa, không phải dữ liệu thực trong tài khoản. Pipeline cần phân tích timestamp, mức độ và các trường theo cấu hình để chúng hoạt động như kỳ vọng trong truy vấn.

### 6.1. Thu hẹp bằng thuộc tính có ý nghĩa

Nếu có `request_id` tổng hợp từ response và thuộc tính đó đã được phân tích, có thể tìm bằng cú pháp thuộc tính tương ứng, ví dụ:

```text
service:learning-checkout-api env:lab @request_id:"lab-demo-001"
```

Nếu đang điều tra một nhóm lỗi, có thể lọc theo mức độ hoặc loại lỗi đã được nhận diện. Tránh chỉ tìm một chuỗi `timeout` trên mọi service rồi coi mọi kết quả đều liên quan.

### 6.2. Đọc logs để thêm ngữ cảnh

Logs có thể giúp xác định:

- Lỗi hoặc trạng thái nghiệp vụ cụ thể.
- Phụ thuộc nào được gọi.
- Retry có xảy ra không.
- Kết quả cuối cùng có khác lỗi trung gian không.
- Phiên bản hoặc thuộc tính nào gắn với tình huống.

Một request có thể tạo nhiều log hoặc không có log ở một nhánh. Số dòng log lỗi không tự bằng số request thất bại. Nếu một request timeout rồi retry thành công, log lỗi trung gian và kết quả cuối cùng cần được đọc cùng nhau.

### 6.3. Không có log cần được kiểm tra như một khoảng trống bằng chứng

Không tìm thấy log có thể do nguồn không ghi, bộ lọc sai, timestamp ngoài cửa sổ, lấy mẫu/lọc, độ trễ hoặc chính sách dữ liệu. Cần lần theo tuyến thu thập khi chưa biết nguyên nhân.

Tăng độ rộng thời gian chỉ giúp một số tình huống. Nó không sửa được service bị gắn sai hay nguồn log chưa được bật.

## 7. Bước 3: tìm traces của cùng service

Trong APM hoặc Trace Explorer, lọc theo service, môi trường và cùng khoảng thời gian. Nếu version có sẵn, tiếp tục lọc phiên bản của lượt thử.

Một phạm vi tìm minh họa:

```text
service:learning-checkout-api env:lab
```

Tên trường, bộ lọc và cách hiển thị có thể phụ thuộc góc nhìn đang dùng. Xác nhận trong chi tiết span rằng service/env/version đúng, thay vì chỉ dựa vào tên trang đang mở.

### 7.1. Chọn trace phù hợp với câu hỏi

Từ biểu hiện ở metrics, lựa chọn nhóm cần xem:

- Request chậm để tìm thao tác chiếm thời gian.
- Request lỗi để tìm nơi lỗi phát sinh hoặc được ghi nhận.
- Route cụ thể để tránh trộn nhiều loại công việc.
- Phiên bản mới để đối chiếu thay đổi triển khai.

Dùng nhiều trường hợp đại diện khi cần hiểu mẫu lặp. Một trace chậm nhất có thể là tình huống hiếm và không mô tả toàn bộ traffic.

### 7.2. Đọc span và quan hệ thời gian

Ví dụ:

```text
learning-checkout-api: xử lý checkout
├─ kiểm tra dữ liệu đầu vào
├─ gọi payment dependency
│  ├─ lần gọi đầu bị timeout
│  └─ lần retry
└─ ghi kết quả tổng hợp
```

Trace giúp định vị đường đi và phần thời gian. Không cộng tất cả span để suy ra độ trễ vì span có thể lồng nhau hoặc chạy song song.

Nếu service có một span bao ngoài dài nhưng không có chi tiết bên trong, ghi nhận instrumentation còn thiếu. Không suy ra chắc chắn CPU, database hay khóa là nguyên nhân chỉ từ một khoảng trống span.

### 7.3. Hiểu ảnh hưởng của lấy mẫu và lưu giữ

Một request đã xảy ra có thể không có trace được giữ để tìm. Các cơ chế thu thập, lấy mẫu, lựa chọn và lưu giữ phụ thuộc cấu hình.

Vì vậy:

- Không thấy trace không chứng minh request không tồn tại.
- Số trace lỗi trong tập tìm kiếm không mặc nhiên là tổng số request lỗi.
- Tập ưu tiên giữ trace chậm hoặc lỗi có thể không đại diện cho toàn bộ traffic.

Dùng metrics phù hợp để đo mức phổ biến, còn traces để hiểu cơ chế và đường thực thi của những trường hợp quan sát được.

## 8. Bước 4: chuyển từ log sang đúng trace

### 8.1. Ngữ cảnh tracing phải được đưa vào log

Instrumentation và thư viện logging có thể phối hợp để chèn các định danh tương quan. Khi tích hợp hỗ trợ, log có thể chứa các trường dạng như:

```json
{
  "service": "learning-checkout-api",
  "env": "lab",
  "version": "lab-v1",
  "message": "Synthetic dependency timeout",
  "request_id": "lab-demo-001",
  "dd.trace_id": "<TRACE_ID_DO_TRACER_CUNG_CAP>",
  "dd.span_id": "<SPAN_ID_DO_TRACER_CUNG_CAP>"
}
```

Đây là minh họa ngữ cảnh tương quan, không phải các ID dùng được. Tên trường và định dạng thực tế cần theo thư viện cùng cách xử lý logs đang dùng. Không sao chép placeholder vào log hoạt động để tạo liên kết.

Định danh cần được giữ nguyên theo định dạng được hỗ trợ. Các thao tác như chuyển qua kiểu số không giữ đủ độ chính xác, cắt chuỗi hoặc tự đổi biểu diễn có thể làm liên kết sai.

### 8.2. Kiểm tra đúng ngữ cảnh thực thi

Log phải được ghi trong ngữ cảnh request hoặc tác vụ mà nó mô tả. Với xử lý bất đồng bộ, thread pool hoặc tác vụ nền, ngữ cảnh có thể cần được truyền bằng cơ chế instrumentation phù hợp.

Nếu log được ghi sau khi ngữ cảnh span đã kết thúc hoặc trong công việc khác, nó có thể không có ID hoặc có ID không như dự kiến. Đây là vấn đề truyền ngữ cảnh, không nhất thiết là lỗi giao diện Datadog.

### 8.3. Xác nhận liên kết hai chiều khi được hỗ trợ

Trong chi tiết log, dùng đường dẫn tương quan đến trace nếu nó được cung cấp. Sau đó kiểm tra service, thời gian, thao tác và các span để xác nhận đây là cùng tình huống.

Từ trace, tìm logs liên quan trong cùng ngữ cảnh nếu khả năng đó được hỗ trợ. Nếu không có đường chuyển trực tiếp, có thể dùng ID cùng truy vấn phù hợp, nhưng vẫn cần kiểm tra trường đã được nhận diện đúng.

Một liên kết có ID đúng vẫn có thể không mở được dữ liệu nếu trace hoặc log không được giữ, đã hết thời gian lưu giữ hoặc người dùng thiếu quyền. Cần phân biệt lỗi tương quan với việc đích liên kết không còn sẵn có.

## 9. Một quy trình điều tra hoàn chỉnh

Giả sử lượt thử tổng hợp cho thấy checkout chậm và có lỗi ở một số request.

### Giai đoạn A: đo biểu hiện

Metrics cho biết trong khoảng thử có lưu lượng, lỗi và độ trễ thay đổi. Lọc `service:learning-checkout-api`, `env:lab`, rồi version nếu có.

Ghi lại quy mô và khoảng thời gian. Nếu có nhiều instance, kiểm tra một nhóm cụ thể có khác các nhóm còn lại không.

### Giai đoạn B: tìm đường thực thi

Mở traces của cùng service, môi trường và khoảng thử. Các trace chậm cho thấy thời gian tập trung ở lời gọi phụ thuộc. Kiểm tra việc retry và thời gian chờ.

Kết luận ở giai đoạn này là đường thực thi có một phần chậm đáng chú ý, chưa phải toàn bộ request của service đều có vấn đề đó.

### Giai đoạn C: đọc ngữ cảnh chi tiết

Tìm logs theo trace hoặc dùng bộ lọc chung nếu liên kết chưa có. Log cho biết timeout ở lần gọi đầu và lần retry sau đó thành công hoặc thất bại.

Đối chiếu response cuối cùng. Không nhầm một log lỗi trung gian với kết quả cuối cùng của người dùng.

### Giai đoạn D: kiểm tra phiên bản và thay đổi

Nếu có deploy trong khoảng đó, so sánh version và cấu hình liên quan. Thời điểm gần nhau tạo giả thuyết, cần thêm bằng chứng về phạm vi và cơ chế.

Sau thay đổi thử hoặc khôi phục theo quy trình lab, tạo dữ liệu mới và kiểm tra cả metrics, traces cùng logs. Việc một thông báo lỗi biến mất chưa đủ nếu traffic cũng đã dừng.

### Giai đoạn E: ghi kết luận cùng giới hạn

Ví dụ cách trình bày có căn cứ:

> Trong khoảng thử, metrics ghi nhận số request lỗi tăng. Các trace được quan sát của cùng service và phiên bản cho thấy retry đến phụ thuộc kéo dài thao tác. Logs liên quan xác nhận timeout ở lần gọi đầu. Chưa xác nhận mọi request chậm đều có cùng nguyên nhân do tập trace tìm được chịu chính sách lựa chọn dữ liệu.

Cách ghi này tách rõ quy mô đo bằng metrics, cơ chế thấy trong trace và chi tiết từ logs.

## 10. Bảng xử lý các liên kết bị thiếu

| Hiện tượng | Khả năng cần kiểm tra | Bằng chứng cần có |
| --- | --- | --- |
| Có metrics nhưng tìm logs cùng service không thấy | Service/env khác, nguồn logs chưa bật, sai thời gian | Log tại nguồn, trạng thái thu, ngữ cảnh log nhận được |
| Có logs nhưng APM không có service tương ứng | Tracer chưa hoạt động hoặc đặt tên khác | Cấu hình instrumentation, span thực tế và đầu nhận tracing |
| Có ba tín hiệu nhưng version khác nhau | Nhiều phiên bản cùng chạy hoặc cấu hình lệch | Phiên bản deployment và ngữ cảnh từng tín hiệu |
| Log có request ID nhưng không có liên kết trace | Request ID chưa phải ngữ cảnh tracing | Trace/span ID do tracer cung cấp, cách chèn và parse |
| Log có ID nhưng không mở được trace | Định dạng sai, trace không được giữ hoặc quyền | Giá trị ID, cấu hình tương quan, thời gian lưu và quyền |
| Metric không có tag service | Metric chỉ ở phạm vi host hoặc chưa được gắn ngữ cảnh | Ý nghĩa nguồn metric và thiết kế tag |
| Trace gồm nhiều service | Có thể là trace phân tán bình thường | Quan hệ span và danh tính đúng của từng service |
| Dữ liệu cùng service nhưng lệch thời gian | Clock, timestamp parse hoặc độ trễ | Timestamp nguồn và thời điểm tiếp nhận |
| Số log, trace và request không bằng nhau | Nhiều log mỗi request, lấy mẫu, lưu giữ hoặc định nghĩa đếm | Hợp đồng từng nguồn và chính sách xử lý |
| Bấm biểu đồ mở tập trace không giống một điểm duy nhất | Metric đã tổng hợp nhiều quan sát | Phạm vi truy vấn, nhóm nguồn và khả năng liên kết đang dùng |

## 11. Giữ dữ liệu hữu ích và chi phí có kiểm soát

Để liên hệ ba tín hiệu, cần ngữ cảnh đúng hơn là thêm mọi trường vào mọi nơi.

- Dùng `service`, `env`, `version` khi chúng có nghĩa với nguồn.
- Giữ tag metric ở tập giá trị phù hợp; tránh trace ID hoặc request ID trong metric tags.
- Đưa chi tiết điều tra vào logs hoặc traces theo mục đích và chính sách dữ liệu.
- Thu thập đủ để phát hiện và giải thích các tình huống quan trọng.
- Kiểm tra tác động của sampling, lập chỉ mục và lưu giữ lên khả năng chuyển giữa tín hiệu.

Không cần log toàn bộ body hoặc headers để nối một request. Ngữ cảnh tracing hợp lệ cùng các thuộc tính đã chọn thường phục vụ tương quan tốt hơn và giảm dữ liệu không cần thiết.

Khi thay service name, pipeline hoặc thư viện tracing, kiểm tra lại đường liên kết. Một thay đổi nhỏ ở ngữ cảnh có thể làm dashboard và truy vấn cũ bỏ sót dữ liệu mới.

## 12. Bài thực hành tìm cùng service

Chọn một service thử nghiệm đã có các tuyến dữ liệu được phép sử dụng. Hoàn thành bảng sau bằng dữ liệu quan sát được:

| Nội dung | Kết quả cần ghi |
| --- | --- |
| Organization/site | Phạm vi đang xem |
| Service/env/version | Giá trị ở mỗi loại tín hiệu |
| Khoảng thời gian | Thời điểm bắt đầu và kết thúc lượt thử |
| Metric | Tên, ý nghĩa, đơn vị, tag và truy vấn |
| Log đại diện | Thời điểm, kết quả, request ID nếu có |
| Trace đại diện | Service, thao tác, span đáng chú ý |
| Tương quan | Liên kết bằng ngữ cảnh nào, đã kiểm chứng hay chưa |
| Giới hạn | Sampling, lưu giữ, dữ liệu thiếu hoặc quyền còn ảnh hưởng |

Sau đó thực hiện:

1. Tạo một lượt thử nhỏ có hành vi đã biết.
2. Tìm service trong metrics và xác định biểu hiện ở cùng khoảng thời gian.
3. Tìm logs với cùng service/env, rồi thu hẹp bằng version hoặc thuộc tính phù hợp.
4. Tìm traces và giải thích một thao tác dài hoặc lỗi trong trace đại diện.
5. Nếu tương quan đã bật, chuyển giữa log và trace rồi xác nhận chúng cùng ngữ cảnh.
6. Nếu chưa liên kết được, chỉ ra mắt xích thiếu thay vì tự gán ID.
7. Giải thích vì sao số log, trace và request không mặc nhiên bằng nhau.
8. Chọn một thay đổi nhỏ về tag hoặc instrumentation giúp cuộc điều tra rõ hơn.

Bài học hoàn tất khi người học tìm được cùng service trong các tín hiệu hiện có và mô tả chính xác mức liên hệ giữa chúng. Metrics giúp đo biểu hiện và phạm vi; traces làm rõ đường thực thi; logs bổ sung chi tiết. Ngữ cảnh chung cùng các định danh được truyền đúng biến ba nguồn dữ liệu thành một quá trình điều tra có thể kiểm chứng.