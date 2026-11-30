# Tiếp nhận log từ AWS, Azure và Google Cloud

Logs của dịch vụ cloud thường xuất hiện trước trong hệ thống logging hoặc lưu trữ của nhà cung cấp. Để đưa chúng vào Datadog, cần chọn nguồn, thiết lập tuyến chuyển tiếp, cấp quyền cho từng chặng và xác nhận dữ liệu mới đi hết đường.

Kết nối cloud account để lấy metrics hoặc metadata không tự bảo đảm mọi logs đã được thu. Logs có thể cần bật tại dịch vụ nguồn, chọn category, tạo subscription/sink hoặc chạy một thành phần forwarder riêng.

Bài học mô tả các tuyến tiêu biểu của AWS, Azure và Google Cloud. Đây là các mẫu kiến trúc, cần đối chiếu khả năng của nguồn, site Datadog, template và phiên bản thành phần thực tế trước khi triển khai.

## 1. Mô hình chung cho cloud logs

```mermaid
flowchart LR
    S[Dịch vụ cloud tạo logs] --> P[Nơi tiếp nhận hoặc lưu logs của cloud]
    P --> R[Rule chọn và định tuyến]
    R --> B[Luồng, queue hoặc trigger]
    B --> F[Forwarder/processor được hỗ trợ]
    F --> D[Datadog]
```

Một tuyến có thể gộp hoặc thay một số chặng. Các câu hỏi vẫn giữ nguyên:

1. Nguồn có phát loại log cần thiết không?
2. Rule chọn đúng phạm vi nào?
3. Dữ liệu được giữ ở đâu khi đầu ra chậm?
4. Ai có quyền đọc, publish, subscribe và gửi ra ngoài?
5. Forwarder giữ timestamp và nguồn gốc thế nào?
6. Organization/site nào nhận dữ liệu?
7. Có thể chứng minh bằng một bản ghi mới không?

### 1.1. Ba ranh giới tài khoản

Cần phân biệt:

| Ranh giới | Mục đích |
| --- | --- |
| Cloud account/project/subscription | Nơi tài nguyên và quyền cloud được quản lý |
| Phạm vi chuyển tiếp | Topic, hub, stream, function/job và danh tính của tuyến logs |
| Datadog organization/site | Nơi dữ liệu quan sát được tiếp nhận và sử dụng |

Một người có quyền xem log nguồn chưa chắc có quyền tạo route. Một API key Datadog không tự cấp quyền đọc logs cloud. Cần xác định từng quan hệ xác thực.

## 2. AWS: CloudWatch Logs và nguồn từ S3

### 2.1. Tuyến CloudWatch Logs qua forwarder

Một mẫu phổ biến:

```text
Dịch vụ AWS hoặc ứng dụng
  → CloudWatch Logs log group
  → subscription/filter được cấu hình
  → Datadog Forwarder chạy theo cách triển khai được hỗ trợ
  → Datadog
```

Forwarder thường được triển khai dưới dạng hàm Lambda theo cơ chế tương ứng. Nó nhận dữ liệu từ nguồn được cấu hình, xử lý lớp bao của sự kiện và chuyển tiếp đến Datadog.

Không phải log group nào cũng tự được kết nối chỉ vì forwarder đã tồn tại. Cần kiểm tra subscription, phạm vi log group, quyền gọi và cấu hình đích.

### 2.2. Tuyến từ S3

Một số dịch vụ có thể xuất logs vào S3 theo khả năng riêng. Một mẫu chuyển tiếp là:

```text
Dịch vụ hỗ trợ xuất logs
  → S3 object
  → cơ chế thông báo/kích hoạt được hỗ trợ
  → forwarder
  → Datadog
```

Cần xác nhận loại log và định dạng được thành phần chuyển tiếp hỗ trợ. Không mặc định mọi object bất kỳ trong bucket đều là log hợp lệ hoặc cần được chuyển.

Phạm vi có thể được chọn bằng bucket/prefix, sự kiện hoặc cấu hình nguồn tương ứng. Chọn đủ cụ thể để không đọc nhầm dữ liệu không thuộc quan sát.

### 2.3. Những điều cần chuẩn bị ở AWS

| Chặng | Cần xác nhận |
| --- | --- |
| Nguồn | Loại logs đã bật và xuất đến đúng nơi |
| CloudWatch/S3 | Đúng account, region, log group/bucket/prefix |
| Trigger/subscription | Có liên kết thực tới forwarder và chọn đúng bản ghi |
| Quyền nguồn | Thành phần liên quan có quyền đọc/nhận dữ liệu cần thiết |
| Quyền kích hoạt | Nguồn được phép gọi hoặc chuyển sự kiện tới thành phần đích |
| Bí mật | Forwarder lấy được thông tin xác thực Datadog bằng cơ chế được chọn |
| Egress | DNS, TLS, proxy/mạng nếu liên quan và endpoint đúng site |
| Kết quả | Bản ghi mới xuất hiện đúng metadata trong Datadog |

Một log group có dữ liệu chưa chứng minh subscription hoạt động. Một Lambda invocation thành công cũng cần được đối chiếu với số bản ghi và phản hồi gửi, không chỉ trạng thái hàm.

### 2.4. Ứng dụng trên EC2 hoặc container có thể có nhiều tuyến

Một ứng dụng có thể gửi cùng logs qua Agent và qua CloudWatch rồi forwarder. Nếu cả hai tuyến đều hoạt động, có nguy cơ bản ghi lặp.

Chọn tuyến chính theo nguồn và mục đích. Nếu chạy chồng để kiểm tra chuyển đổi, giới hạn thời gian/phạm vi và ghi rõ kết quả có thể lặp.

Với workload serverless hoặc managed, chọn cơ chế được nguồn hỗ trợ. Không giả định có thể cài Agent bên trong mọi dịch vụ managed.

## 3. Azure: Diagnostic settings và Event Hubs

### 3.1. Tuyến tiêu biểu

Một mẫu thu logs Azure:

```text
Azure resource hoặc phạm vi Activity Log
  → diagnostic/export settings phù hợp
  → Event Hubs
  → thành phần log forwarding được hỗ trợ, ví dụ Azure Function tương ứng
  → Datadog
```

Tùy tài khoản và sản phẩm, có thể có cách quản lý kết nối native hoặc đường triển khai khác được hỗ trợ. Cần xác định tuyến thực tế thay vì gộp mọi khả năng dưới tên Azure integration.

### 3.2. Bật đúng loại dữ liệu

Resource logs, Activity Log và metrics có phạm vi khác nhau. Chọn metric export không tự tương đương đã bật mọi resource log.

Category được hỗ trợ phụ thuộc loại tài nguyên. Trước khi cấu hình, ghi loại sự kiện cần quan sát và nơi nó được phát. Một resource đang chạy không bảo đảm đã xuất log chi tiết theo yêu cầu.

### 3.3. Event Hubs là một chặng vận hành

Cần biết dữ liệu đi vào hub nào, thành phần nào tiêu thụ và cách quản lý tiến độ đọc/checkpoint theo triển khai.

| Nội dung | Câu hỏi |
| --- | --- |
| Phạm vi hub | Namespace/hub nào nhận logs của nguồn? |
| Quyền gửi | Nguồn diagnostic/export có quyền phù hợp không? |
| Quyền đọc | Forwarder được phép nhận dữ liệu từ hub nào? |
| Tiến độ tiêu thụ | Có backlog hoặc lỗi xử lý lặp không? |
| Khả năng giữ | Dữ liệu còn trong phạm vi lưu giữ đủ cho lỗi tạm thời không? |
| Forwarder | Có công suất và cấu hình đầu ra đúng không? |

Tên Event Hubs namespace là một khái niệm của Azure, không phải Kubernetes namespace hay namespace tên metric.

### 3.4. Cấu hình ở đúng phạm vi

Diagnostic settings của tài nguyên và cấu hình ở cấp subscription có thể phục vụ những nguồn khác nhau. Không cấu hình một nơi rồi giả định đã bao phủ mọi loại logs của subscription.

Khi nhân rộng, cần theo dõi tài nguyên mới có được cấu hình theo chính sách tổ chức không. Danh sách tài nguyên thấy trong metrics không tự chứng minh danh sách nguồn logs đã đầy đủ.

### 3.5. Tránh chuyển tiếp chồng nhau

Một nguồn có thể có nhiều diagnostic/export settings hoặc tuyến khác nhau. Nếu cùng bản ghi đến nhiều hub rồi cùng gửi Datadog, số log có thể tăng ngoài ý định.

Đối chiếu rule nguồn, hub/consumer và nơi nhận, đặc biệt sau một lần thay forwarder hoặc chuyển từ cấu hình thủ công sang quản lý tập trung.

## 4. Google Cloud: Cloud Logging, Pub/Sub và Dataflow

### 4.1. Tuyến tiêu biểu

Một mẫu được dùng cho logs Google Cloud:

```text
Dịch vụ hoặc ứng dụng
  → Cloud Logging
  → log sink có filter
  → Pub/Sub topic và subscription
  → Dataflow/template hoặc thành phần chuyển tiếp Datadog được hỗ trợ
  → Datadog
```

Template hoặc phương thức cụ thể cần phù hợp với môi trường và khả năng đang được hỗ trợ. Không tự dựng một payload API từ message cloud mà bỏ qua lớp bao/định dạng nguồn nếu đã có đường chuyển tiếp phù hợp.

### 4.2. Sink xác định tập đầu vào

Filter của sink quyết định log nào được định tuyến. Cần kiểm tra project/phạm vi, loại resource, log name, mức độ hoặc thuộc tính theo câu hỏi quan sát.

Một filter quá hẹp có thể bỏ sự kiện quan trọng. Một filter quá rộng có thể đưa dữ liệu ngoài nhu cầu và tăng khối lượng.

Tạo sink không nên được hiểu là tự động replay toàn bộ lịch sử Cloud Logging. Khả năng xử lý dữ liệu cũ phải được xác nhận riêng.

### 4.3. Danh tính ghi và danh tính xử lý

Sink cần quyền publish tới đích theo cơ chế của nền tảng. Thành phần xử lý cần quyền đọc subscription, truy cập bí mật và những tài nguyên liên quan của tuyến.

Danh tính của sink và danh tính chạy job không nhất thiết là cùng một chủ thể. Phân biệt chúng giúp xử lý lỗi publish khác với lỗi consume.

### 4.4. Pub/Sub backlog là bằng chứng quan trọng

Nếu nguồn tiếp tục publish nhưng subscriber/forwarder không xử lý kịp, backlog và tuổi message có thể tăng. Khả năng phục hồi phụ thuộc cấu hình lưu giữ, retry và tiến độ xử lý.

Không chỉ kiểm tra job Dataflow đang có trạng thái chạy. Cần xem nó đọc, xử lý và gửi thành công theo nhịp dữ liệu thực tế.

### 4.5. Ba loại vị trí khác nhau

Một log có thể liên quan đến:

- Vị trí tài nguyên phát log.
- Region của thành phần xử lý như job chuyển tiếp.
- Datadog site nhận dữ liệu.

Không gán region của forwarder làm region ứng dụng nếu điều đó làm sai ngữ cảnh. Tag nguồn và cấu hình điểm đến phải được xác định riêng.

## 5. So sánh các tuyến tiêu biểu

| Khía cạnh | AWS | Azure | Google Cloud |
| --- | --- | --- | --- |
| Nguồn trung gian thường gặp | CloudWatch Logs hoặc S3 theo dịch vụ | Diagnostic/export settings tới Event Hubs | Cloud Logging sink tới Pub/Sub |
| Chuyển tiếp tiêu biểu | Datadog Forwarder theo nguồn hỗ trợ | Function hoặc cơ chế forwarding tương ứng | Dataflow/template hoặc thành phần được hỗ trợ |
| Điểm chọn dữ liệu | Log group/filter, bucket/prefix hoặc phạm vi nguồn | Resource/category/settings | Sink scope/filter |
| Tiến độ cần theo dõi | Trigger, xử lý sự kiện, lỗi/retry | Ingress, consumer/checkpoint, backlog | Publish, subscription, backlog, job output |
| Lỗi quyền dễ phân biệt | Đọc nguồn/gọi forwarder/lấy bí mật | Xuất nguồn/đọc hub/lấy bí mật | Sink publish/job subscribe/lấy bí mật |

Bảng là bản đồ khái niệm. Không dùng nó thay cho chi tiết triển khai của một nguồn cụ thể hoặc giả định đây là các tuyến duy nhất.

## 6. Giữ hợp đồng log qua các lớp bao cloud

Nguồn cloud thường có envelope chứa bản ghi hoặc một batch. Forwarder cần xử lý đúng lớp đó rồi giữ nội dung và metadata cần thiết.

### 6.1. Số message không tự bằng số log

Một sự kiện gọi function có thể chứa nhiều bản ghi. Một message có thể mang một tập record. Số lần job/hàm chạy không nên được dùng trực tiếp làm số application logs.

Khi kiểm chứng, đếm đơn vị bản ghi theo định dạng nguồn, không chỉ số invocation hoặc request đầu ra.

### 6.2. Timestamp

Có thể có nhiều mốc:

```text
Sự kiện tại ứng dụng
  → ghi vào hệ thống cloud
  → được chuyển tiếp
  → Datadog tiếp nhận
```

Cần biết timestamp nào được pipeline nhận làm thời điểm log. Độ trễ xử lý hoặc backlog không nên bị che bằng cách tự đổi mọi timestamp thành giờ forwarder gửi.

### 6.3. Service, source và tài nguyên

Giữ được ngữ cảnh như service/env/version khi phù hợp, account/project/subscription, region và định danh nguồn giúp tìm log đúng nơi.

`source` cần phù hợp với tích hợp/pipeline đang dùng. Một lớp bao cloud được parse không có nghĩa nội dung ứng dụng bên trong đã được nhận diện đầy đủ.

Không đổi service của mọi log thành tên forwarder. Forwarder là thành phần vận chuyển; bản ghi cần giữ danh tính của ứng dụng hoặc dịch vụ nguồn theo hợp đồng.

## 7. Quyền, bí mật và ranh giới dữ liệu

### 7.1. Cấp quyền theo từng chặng

Một tuyến có thể cần các nhóm quyền khác nhau:

- Bật/xuất logs tại nguồn.
- Định tuyến hoặc publish sự kiện.
- Đọc nguồn/stream/subscription.
- Chạy function/job và dùng tài nguyên phụ trợ.
- Đọc bí mật cần cho kết nối đầu ra.
- Gửi dữ liệu tới organization Datadog.

Cấp đúng phạm vi account, resource hoặc loại dữ liệu theo thiết kế. Khi lỗi, xác định chủ thể và hành động thất bại thay vì tăng mọi quyền cùng lúc.

### 7.2. Thông tin xác thực Datadog

Forwarder cần cơ chế lấy khóa/credential theo phương thức triển khai. Không đặt giá trị thật trong tài liệu hoặc log chẩn đoán.

Khi luân chuyển khóa, cần biết thành phần đọc lại bí mật lúc nào và có cần áp dụng lại workload hay cấu hình không. Một tham chiếu bí mật trong template không tự chứng minh tiến trình đang dùng giá trị mới.

### 7.3. Chọn dữ liệu trước khi chuyển

Logs cloud có thể chứa nội dung ứng dụng hoặc dữ liệu quản trị nhạy cảm. Chọn category/filter và các bước xử lý theo nhu cầu.

Nếu một trường không nên rời một ranh giới, đặt xử lý ở vị trí đáp ứng yêu cầu đó. Chính sách không lập chỉ mục ở phía nhận không đồng nghĩa trường chưa từng được gửi.

Không dùng khóa hoặc dữ liệu thật của khách hàng làm fixture. Một chuỗi thử có schema rõ đủ để kiểm tra tuyến.

## 8. Buffer, retry và dữ liệu đến muộn

Các dịch vụ trung gian có thể giữ hoặc thử lại dữ liệu trong giới hạn cấu hình. Những khả năng đó không tạo bộ đệm vô hạn hoặc bảo đảm đúng một lần cho mọi tuyến.

Cần xác định:

| Câu hỏi | Tác động |
| --- | --- |
| Dữ liệu được giữ ở chặng nào? | Biết phạm vi phục hồi khi đích lỗi |
| Thời gian/giới hạn giữ là gì? | Backlog kéo dài có thể vượt khả năng đọc lại |
| Retry ở nguồn hay forwarder? | Có thể có nhiều lớp thử lại |
| Kết quả không rõ được xử lý thế nào? | Có nguy cơ gửi lại một bản ghi đã nhận |
| Dữ liệu lỗi parse đi đâu? | Không nên bị mất âm thầm |
| Có tín hiệu dữ liệu bị bỏ không? | Giúp đánh giá tính đầy đủ |

Sau khi output phục hồi, logs cũ có thể đến cùng dữ liệu mới. Dashboard, truy vấn và monitor cần đọc theo timestamp cùng độ trễ thực tế.

Một trạng thái “running” của function/job không chứng minh backlog đang giảm. Xem tốc độ vào/ra, lỗi và tuổi dữ liệu khi thông tin được hỗ trợ.

## 9. Tránh thu trùng giữa nhiều tuyến

Các tình huống điển hình:

| Tình huống | Nguy cơ |
| --- | --- |
| Agent thu app logs, đồng thời cloud log stream gửi cùng nội dung | Hai bản sao của cùng sự kiện |
| Nhiều subscription/rule chuyển cùng log group | Forwarding lặp |
| Diagnostic settings chồng nhau | Cùng log đến nhiều tuyến rồi cùng Datadog |
| Nhiều sink khớp cùng tập logs | Cùng bản ghi được publish/forward nhiều lần |
| Giữ tuyến cũ sau khi chuyển sang tuyến mới | Khối lượng và count tăng ngoài dự kiến |

Metadata hơi khác nhau không làm hai bản sao trở thành hai sự kiện nghiệp vụ riêng. Cần xác định nguồn và một tuyến chính cho mỗi tập bản ghi.

Nếu có chạy chồng để đối chiếu, ghi thời gian, nguồn cùng cách đánh dấu phép thử. Không giả định Datadog tự dedup mọi log giống message.

## 10. Kiểm chứng đầu cuối bằng bản ghi tổng hợp

Chuẩn bị một sự kiện mới ở nguồn được phép, ví dụ:

```json
{
  "event_name": "cloud_log_route_test",
  "sequence": 1,
  "service": "learning-checkout-api",
  "env": "lab",
  "message": "Synthetic cloud log forwarding test"
}
```

Đây là nội dung ứng dụng minh họa, không phải payload trigger hay schema API của mọi nhà cung cấp.

### Bước 1: xác nhận ở hệ thống cloud nguồn

Tìm bản ghi mới tại log group, resource log hoặc Cloud Logging tương ứng. Ghi timestamp, tài nguyên và phạm vi account/project/subscription.

Nếu chưa có ở nguồn, kiểm tra việc bật log/category hoặc cách ứng dụng gửi, chưa cần sửa Datadog pipeline.

### Bước 2: xác nhận rule định tuyến

- AWS: đúng log group/subscription hoặc object/prefix và trigger.
- Azure: đúng diagnostic/export settings cùng hub nhận.
- Google Cloud: đúng sink scope/filter và đích topic.

Dùng một bản ghi có thể khớp điều kiện một cách rõ ràng. Không sửa filter rộng toàn tài khoản chỉ vì một fixture chưa được chọn.

### Bước 3: xác nhận thành phần chuyển tiếp

Kiểm tra lỗi quyền, parse, bí mật, mạng và phản hồi output. Nếu có backlog hoặc dữ liệu lỗi, xác định vị trí cùng tuổi dữ liệu.

Một lần chạy thành công chỉ là một bằng chứng. Cần biết nó có chứa và xử lý bản ghi thử không theo khả năng chẩn đoán của thành phần.

### Bước 4: tìm trong Datadog

Chọn đúng organization/site, khoảng thời gian và service/env. Nếu trường đã parse phù hợp, một truy vấn logs minh họa:

```text
service:learning-checkout-api env:lab @event_name:cloud_log_route_test
```

Cú pháp giả định `event_name` là thuộc tính tùy chỉnh được nhận diện. Nếu nội dung còn ở một lớp message chưa parse, kiểm tra pipeline tương ứng.

### Bước 5: kiểm tra nội dung và metadata

Xác nhận:

- Đúng sự kiện mới, không chỉ dữ liệu cũ.
- Timestamp hợp lý.
- Service/env và resource nguồn đúng.
- Source/pipeline nhận diện phù hợp.
- Không có bản sao ngoài kế hoạch.
- Không có nội dung thật hoặc bí mật trong dữ liệu thử.

Nếu không tìm thấy, kiểm tra cả chính sách tìm kiếm/lưu giữ và quyền ở phía Datadog. Sự vắng mặt trong Explorer không đủ để kết luận chặng cloud forwarding chắc chắn chưa gửi.

## 11. Theo dõi chất lượng và khối lượng khi vận hành

Một danh mục tuyến nên có:

| Mục | Nội dung |
| --- | --- |
| Nguồn | Dịch vụ, loại logs và phạm vi tài nguyên |
| Rule chọn | Subscription/filter/category/sink tương ứng |
| Thành phần chuyển tiếp | Tên logic, nơi chạy và phiên bản/template được quản lý |
| Chủ sở hữu | Nhóm nguồn và nhóm vận hành tuyến |
| Điểm đến | Organization/site Datadog |
| Bí mật | Tham chiếu cùng quy trình luân chuyển, không chứa giá trị |
| Kiểm chứng | Fixture và query dữ liệu mới |
| Giới hạn | Độ trễ, lưu giữ trung gian, retry và khả năng đọc lại |

Theo dõi khối lượng theo service/tài khoản/tuyến phù hợp, lỗi gửi, backlog, tuổi dữ liệu và nguồn im lặng ngoài dự kiến.

Một nguồn không có log mới có thể vì không có hoạt động, bị tắt xuất logs, mất quyền hoặc tuyến lỗi. Cần dữ liệu sức khỏe để phân biệt thay vì tự xem bằng 0.

## 12. Chi phí cần nhìn trên toàn tuyến

Có thể có sử dụng ở logging nguồn, lưu trữ, luồng/hàng đợi, function/job chuyển tiếp, mạng và Datadog. Cách tính cụ thể phụ thuộc nhà cung cấp, sản phẩm và cấu hình thực tế.

Các quyết định có ý nghĩa:

- Chọn loại logs cần cho câu hỏi vận hành.
- Tránh rule chuyển tiếp chồng nhau.
- Loại log lặp hoặc trường không cần ở vị trí phù hợp.
- Giữ khả năng điều tra cho những sự kiện quan trọng.
- Theo dõi thay đổi khối lượng khi thêm category/tài nguyên mới.
- Hiểu lọc trước một chặng khác với giảm indexing/lưu giữ sau intake.

Không giảm dữ liệu chỉ bằng cách làm mất mọi bằng chứng của lỗi hiếm. Cần cân bằng khối lượng với khả năng phát hiện và giải thích sự cố.

## 13. Những lỗi thường gặp

| Triệu chứng | Hướng kiểm tra |
| --- | --- |
| Metrics cloud có nhưng logs không có | Nguồn logs, category và tuyến forwarding riêng |
| Log có ở cloud nhưng không được chuyển | Subscription/sink/filter, trigger và quyền theo chặng |
| Function/job chạy nhưng không có dữ liệu mới | Tập sự kiện, lỗi parse/output, backlog và đích |
| Có backlog tăng | Công suất, lỗi downstream, retry hoặc giới hạn |
| Logs đến sai service | Mapping nguồn, envelope và cấu hình pipeline |
| Region hiển thị là nơi forwarder chạy | Metadata nguồn bị thay bằng metadata vận chuyển |
| Số log cao hơn kỳ vọng | Nhiều tuyến chồng, batch nhiều records hoặc retry tạo bản sao |
| Logs cũ chưa xuất hiện sau tạo route | Không có khả năng backfill tự động như giả định |
| Dữ liệu ngoài cửa sổ | Timestamp nguồn, độ trễ và cách parse thời gian |
| Đổi khóa xong tuyến lỗi | Cách đọc bí mật và cấu hình tiến trình thực tế |

## 14. Bài thực hành thiết kế một tuyến cloud logs

Chọn một trong ba nền tảng hoặc một tình huống được giao:

1. Xác định nguồn và loại logs cần lấy.
2. Vẽ từng chặng từ nguồn tới Datadog.
3. Ghi phạm vi account/project/subscription và region liên quan.
4. Liệt kê rule chọn cùng danh tính/quyền ở từng chặng.
5. Mô tả cách cấp bí mật và chọn site đúng.
6. Xác định buffer, retry, dữ liệu lỗi và khả năng đọc lại.
7. Tạo hoặc thiết kế một bản ghi tổng hợp mới.
8. Đối chiếu nguồn, route, forwarder và dữ liệu nhận được.
9. Kiểm tra một nguy cơ thu trùng và một nguy cơ bỏ sót.
10. Ghi chủ sở hữu, tín hiệu sức khỏe và cách dừng/chuyển tuyến.

Kết quả đạt yêu cầu khi người học giải thích được bản ghi đi qua những ranh giới nào và chặng nào đã có bằng chứng. AWS, Azure và Google Cloud có các thành phần khác nhau, nhưng việc thu logs vào Datadog đều cần nguồn đúng, tuyến đúng, quyền đúng cùng kiểm chứng dữ liệu mới đầu cuối.