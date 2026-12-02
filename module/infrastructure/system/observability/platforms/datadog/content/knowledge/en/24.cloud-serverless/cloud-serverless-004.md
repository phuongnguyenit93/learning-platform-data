# Thu thập metrics, events, tags và logs từ cloud

Một dịch vụ cloud có thể cung cấp biểu đồ CPU, thông báo bảo trì, nhãn môi trường và nhật ký lỗi. Những dữ liệu này cùng mô tả một hệ thống, nhưng chúng có cách phát sinh, đường vận chuyển và cách kiểm chứng khác nhau.

Trong Datadog, một cloud integration đã kết nối thành công không có nghĩa cả metrics, events, tags và logs đều đã đến đầy đủ. Chẳng hạn, bạn có thể thấy CPU của máy ảo nhưng chưa có logs ứng dụng; thấy một event lỗi integration nhưng chưa có event thay đổi tài nguyên; hoặc có metric mà chưa có tag nghiệp vụ mong đợi.

Bài học thuộc phần **Cloud và serverless** của chương trình học Datadog. Bạn sẽ thiết kế các đường thu thập, kiểm tra dữ liệu từ nguồn đến nơi sử dụng và liên kết tín hiệu để điều tra hệ thống. Trọng tâm là chất lượng dữ liệu vận hành: biết dữ liệu nào đã có, đến từ đâu, đến lúc nào và còn thiếu điều gì.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt vai trò của metrics, events, tags và logs trong một tình huống điều tra cloud.
- Vẽ đường đi riêng cho từng loại dữ liệu từ AWS, Azure hoặc Google Cloud vào Datadog.
- Hiểu vì sao lấy metrics qua cloud API chưa tự tạo đường logs hoặc instrumentation cho ứng dụng.
- Kiểm chứng metric, event, tag và log bằng bằng chứng tại nguồn.
- Phân biệt không phát sinh dữ liệu với mất dữ liệu, dữ liệu đến chậm và truy vấn sai.
- Giảm thu thập thừa, phát hiện đường gửi trùng và theo dõi sức khỏe của pipeline.

Bạn có thể thực hành trên một cloud duy nhất. Những phần so sánh giữa ba cloud giúp nhận ra điểm chung mà không mặc định chúng có cùng kiến trúc hoặc cùng cú pháp cấu hình.

## 2. Bốn loại dữ liệu trả lời bốn nhóm câu hỏi

| Loại dữ liệu | Câu hỏi chính | Ví dụ | Điểm cần nhớ |
|---|---|---|---|
| Metrics | Mức độ, xu hướng hoặc tần suất đang như thế nào? | CPU, độ dài hàng đợi, số lỗi, thời gian xử lý | Phải hiểu đơn vị, loại metric và cách tổng hợp |
| Events | Thay đổi hoặc sự kiện đáng chú ý nào đã xảy ra? | Bảo trì, triển khai, thay đổi cấu hình, lỗi integration | Một event cần có nguồn, thời điểm và đối tượng rõ ràng |
| Tags | Dữ liệu thuộc tài nguyên, môi trường hoặc đội nào? | Môi trường production, project, vùng, đội sở hữu | Là ngữ cảnh để lọc và nhóm; mức hỗ trợ khác nhau theo nguồn |
| Logs | Chi tiết từng hoạt động hoặc lỗi là gì? | Thông báo exception, kết quả tác vụ, bản ghi truy cập | Cần nguồn sinh log, đường chuyển tiếp và cấu hình xử lý phù hợp |

Giả sử hàng đợi thanh toán tăng liên tục:

- Metric cho biết độ dài hàng đợi tăng từ khi nào.
- Event có thể cho biết một thay đổi triển khai vừa xảy ra.
- Tags giúp khoanh vùng vào dịch vụ và môi trường liên quan.
- Logs cho biết tác vụ bị từ chối vì lỗi quyền hoặc lỗi dữ liệu cụ thể.

Không loại dữ liệu nào tự chứng minh toàn bộ nguyên nhân. Chúng bổ sung bằng chứng cho nhau.

### 2.1. Một hoạt động có thể được biểu diễn bằng nhiều tín hiệu

Một lần thay đổi cấu hình có thể xuất hiện trong audit log và cũng được đưa vào Datadog dưới dạng event nếu đường event tương ứng được cấu hình.

Tuy nhiên, **bản ghi có nội dung về một sự kiện** và **một event trong Events Explorer** là hai cách lưu và sử dụng dữ liệu khác nhau. Chuyển audit logs vào Log Management không tự chứng minh rằng bạn sẽ tìm thấy từng bản ghi đó trong Events Explorer.

Tương tự, metric đếm số lần triển khai không thay thế nội dung chi tiết của từng lần triển khai. Con số “3” không cho biết ai triển khai, phiên bản nào hoặc thay đổi nào xảy ra.

## 3. Vẽ đường dữ liệu trước khi bật thu thập

Sơ đồ dưới đây mô tả các nhóm đường đi, không phải cam kết rằng mọi cloud đều cung cấp tất cả nhánh theo cùng một cách:

```mermaid
flowchart LR
    A[Tài nguyên và dịch vụ cloud] --> B[API giám sát của cloud]
    B --> C[Cloud integration]
    C --> D[Metrics và metadata]

    A --> E[Nguồn thông báo hoặc thay đổi]
    E --> F[Đường thu events phù hợp]
    F --> G[Events Explorer]

    A --> H[Nguồn logs]
    H --> I[Router hoặc forwarder]
    I --> J[Log intake và xử lý]
    J --> K[Log Management]

    D --> L[Điều tra theo tài nguyên và thời gian]
    G --> L
    K --> L
```

Với mỗi đường, ghi năm yếu tố:

1. **Nguồn:** dịch vụ nào tạo dữ liệu?
2. **Quyền:** identity nào đọc hoặc chuyển dữ liệu?
3. **Phạm vi:** account, subscription, project, vùng và loại tài nguyên nào được chọn?
4. **Vận chuyển:** API polling, stream, topic, storage hay forwarder nào tham gia?
5. **Đích kiểm chứng:** metric, event hoặc log sẽ được tìm ở đâu?

Ví dụ, một đường logs có thể tồn tại dù cloud metrics bị tắt, vì logs được chuyển bằng một forwarder độc lập. Ngược lại, metrics vẫn có thể hoạt động khi credential của đường logs bị sai.

Nếu không tách các đường này, bạn dễ dùng trạng thái của một thành phần để kết luận về cả hệ thống.

## 4. Chuẩn bị bảng nguồn và mục đích sử dụng

Không cần thu mọi dữ liệu có sẵn. Hãy bắt đầu với câu hỏi vận hành.

Giả sử đội checkout cần xác định vì sao tác vụ xử lý thanh toán chậm. Một bảng lập kế hoạch có thể là:

| Tín hiệu | Nguồn chọn ban đầu | Mục đích | Cách kiểm chứng |
|---|---|---|---|
| Metrics | Dịch vụ hàng đợi và dịch vụ thực thi tác vụ | Phân biệt dồn hàng đợi với thiếu năng lực xử lý | Đối chiếu metric cùng tài nguyên tại cloud console |
| Events | Thay đổi triển khai hoặc cấu hình liên quan | Đặt thay đổi lên cùng trục thời gian | Tạo hoặc chọn một thay đổi đã được ghi nhận |
| Tags | Định danh cloud và nhãn vận hành | Giới hạn điều tra vào checkout production | So sánh tag tại nguồn và dữ liệu nhận |
| Logs | Lỗi xử lý tác vụ của nhóm tài nguyên được chọn | Tìm thông báo và mã lỗi cụ thể | Phát log kiểm chứng có mã nhận diện |

Bảng nên có thêm chủ sở hữu. Một identity đọc metrics và một forwarder logs có thể do hai đội khác nhau quản lý.

Trong đợt đầu, chọn một tài nguyên đang hoạt động và một tài nguyên đối chứng ngoài phạm vi. Điều này cho phép kiểm tra cả “đã lấy được phần cần lấy” và “không vô tình lấy thêm phần đã loại”.

Không dùng tên hiển thị làm định danh duy nhất. Ghi account ID, subscription ID hoặc project ID cùng resource ID phù hợp với cloud.

## 5. Thu metrics: kiểm tra ý nghĩa trước khi so biểu đồ

### 5.1. Metrics lấy từ cloud không đồng nghĩa metrics bên trong ứng dụng

Cloud metrics phản ánh những gì dịch vụ cloud công bố. Chúng hữu ích với máy ảo, cơ sở dữ liệu được quản lý, hàng đợi, load balancer hoặc chức năng serverless.

Trong AWS, integration có thể lấy CloudWatch metrics mà chưa cài Agent lên EC2. Dữ liệu này khác với mức quan sát bên trong workload do Agent hoặc instrumentation cung cấp. AWS integration cũng cung cấp các loại events và thông tin gắn tag được hỗ trợ theo cấu hình. [AWS integration của Datadog](https://docs.datadoghq.com/integrations/amazon_web_services/).

Ví dụ, CPU do cloud công bố có thể cho biết tài nguyên chịu tải, nhưng không trực tiếp chỉ ra method Java nào tiêu tốn CPU. Muốn trả lời câu hỏi đó, cần tín hiệu bên trong ứng dụng phù hợp như tracing hoặc profiling.

Đối với serverless, không cần kỳ vọng lúc nào cũng có một host truyền thống để lọc dữ liệu. Hãy dùng định danh chức năng, dịch vụ, project, subscription hoặc resource ID mà đường thu thực sự cung cấp.

### 5.2. Kiểm tra năm thuộc tính của một metric

| Thuộc tính | Câu hỏi kiểm tra |
|---|---|
| Tên và nguồn | Metric đại diện cho phép đo nào và đến từ integration nào? |
| Đơn vị | Phần trăm, byte, giây, mili giây hay số lần? |
| Loại metric | Gauge, count, rate hoặc loại khác được hiển thị là gì? |
| Khoảng và thống kê | Giá trị trung bình, tổng, cực đại hay percentile trong khoảng nào? |
| Dimensions/tags | Những tài nguyên và chiều dữ liệu nào tạo thành chuỗi này? |

Loại metric ảnh hưởng cách truy vấn và biểu diễn. Chẳng hạn, count mô tả số lần trong khoảng, còn rate mô tả tần suất theo thời gian. Không tự đổi metadata loại metric chỉ để biểu đồ trông giống cloud console; thay đổi loại có thể ảnh hưởng các truy vấn hiện có. [Metric Types](https://docs.datadoghq.com/metrics/types/).

Ví dụ về lỗi so sánh:

```text
Cloud console:
  tổng số request trong 5 phút

Datadog:
  số request mỗi giây trong cùng giai đoạn

Kết luận đúng:
  Phải đưa hai biểu diễn về cùng ý nghĩa trước khi so giá trị.
```

Với latency, không lấy trung bình các giá trị p95 của nhiều tài nguyên rồi gọi đó là p95 toàn hệ thống. Nếu nguồn chỉ cung cấp các thống kê đã tổng hợp, giới hạn đó phải được giữ trong cách diễn giải.

### 5.3. Độ trễ là thuộc tính của cả đường thu

Một điểm dữ liệu thường trải qua nhiều mốc:

```text
t0: hoạt động xảy ra
t1: nhà cung cấp cloud công bố dữ liệu
t2: integration hoặc stream lấy được dữ liệu
t3: dữ liệu đến và có thể sử dụng trong Datadog
```

Theo tài liệu Datadog, crawler mặc định được mô tả khoảng 10 phút với AWS, riêng RDS khoảng 3 phút; Azure khoảng 2 phút và Google Cloud khoảng 5 phút. Đây là chu kỳ thu, không phải độ trễ đầu cuối được bảo đảm. Thời gian công bố tại nguồn và giới hạn API cũng ảnh hưởng dữ liệu nhìn thấy. [Cloud Metric Delay](https://docs.datadoghq.com/integrations/guide/cloud-metric-delay/).

Khi kiểm tra, ghi cả thời gian mẫu và thời gian bạn thấy mẫu xuất hiện. Không coi một khoảng chưa có điểm mới là lỗi ngay sau khi lưu cấu hình.

Một metric chỉ phát khi có hoạt động cũng không phù hợp để xác nhận đường thu bằng việc chờ một hệ thống đang hoàn toàn nhàn rỗi.

## 6. Những đường thu cần biết trên từng cloud

### 6.1. AWS: polling và Metric Streams

Có thể lấy CloudWatch metrics qua API polling hoặc sử dụng CloudWatch Metric Streams cùng Amazon Data Firehose. Stream có mục tiêu giảm độ trễ, nhưng không làm mất nhu cầu lấy tags và metadata qua API.

Trong quá trình chuyển từ polling sang streaming, Datadog tự phát hiện stream và điều chỉnh polling cho các namespace tương ứng. Có thể có khoảng chồng lấn dữ liệu; một số metrics công bố chậm vẫn cần polling. Vì vậy, giữ cấu hình integration theo hướng dẫn và kiểm tra giai đoạn chuyển đổi thay vì tự tắt mọi quyền API. [AWS CloudWatch Metric Streams với Amazon Data Firehose](https://docs.datadoghq.com/integrations/guide/aws-cloudwatch-metric-streams-with-kinesis-data-firehose/).

Khi quyết định dùng stream, viết rõ:

- Account và region nào cần độ trễ thấp hơn.
- Namespace hoặc metric nào cần đưa vào.
- Cách nhận biết stream thực sự có dữ liệu đến đích.
- Khoảng thời gian thay đổi có thể ảnh hưởng phép so sánh.
- Người phụ trách Firehose và các thành phần liên quan.

Không chỉ nhìn trạng thái “running”. Một thành phần chạy được nhưng không chuyển dữ liệu thành công vẫn tạo khoảng trống quan sát.

### 6.2. Azure: metrics và metadata theo scope được cấp

Azure integration khám phá tài nguyên trong phạm vi có quyền, lấy Azure Monitor metrics và metadata tương ứng, bao gồm các Azure tags được hỗ trợ. Metrics và cấu hình tài nguyên là những khía cạnh cần phân biệt khi kiểm tra kết quả thu thập. [Azure Advanced Configuration](https://docs.datadoghq.com/integrations/guide/azure-advanced-configuration/).

Dùng một subscription và tài nguyên mẫu để kiểm chứng. Nếu metric có nhưng tag nghiệp vụ thiếu, kiểm tra đường metadata trước khi kết luận metrics của cả subscription không hoạt động.

Ngoài ra, lỗi nghiêm trọng của Azure integration có thể tạo events trong Events Explorer, chẳng hạn khi việc xác thực hoặc gọi API bị ảnh hưởng. Đây là events về **sức khỏe integration**; không đồng nghĩa toàn bộ hoạt động trong Azure đã được xuất thành events. [Theo dõi trạng thái Azure integration](https://docs.datadoghq.com/getting_started/integrations/azure/#monitor-the-integration-status).

### 6.3. Google Cloud: Cloud Monitoring và đường logs độc lập

Google Cloud integration lấy metrics từ Cloud Monitoring API. Các API cần thiết phải được bật ở từng project được quan sát, cùng với quyền của identity tại phạm vi đó. Logs sử dụng đường thu riêng. [Getting Started with Google Cloud](https://docs.datadoghq.com/getting_started/integrations/google_cloud/).

Trong bài thực hành, không dùng “service account xác thực được” làm bằng chứng mọi project đã có metrics. Xác nhận thêm project đích, quyền đọc, API và một metric tại nguồn.

Nếu một project đang tổng hợp metrics của nhiều project khác qua metrics scope, cần ghi rõ kiến trúc nguồn để tránh kết nối các đường cùng mang dữ liệu của một tài nguyên mà không nhận ra.

## 7. Thu events: xác định rõ loại và chiều dữ liệu

### 7.1. Chọn event có giá trị điều tra

Các nhóm sự kiện đáng quan tâm có thể gồm:

| Nhóm | Giá trị sử dụng |
|---|---|
| Bảo trì hoặc tình trạng dịch vụ | Giải thích tác động từ nền tảng cloud |
| Thay đổi tài nguyên hoặc cấu hình | Đối chiếu với thời điểm hệ thống bắt đầu khác thường |
| Triển khai ứng dụng | Liên hệ một phiên bản với thay đổi về lỗi hoặc độ trễ |
| Lỗi của integration | Phát hiện khả năng quan sát đang bị ảnh hưởng |

Không giả định một integration hỗ trợ mọi nhóm. Kiểm tra mục events và đường thiết lập của dịch vụ đang dùng.

Trong bản khai, ghi tên nhóm cụ thể: “resource change events của nhóm tài nguyên A” rõ hơn “bật cloud events”.

### 7.2. Ví dụ AWS: events vào Datadog khác thông báo đi ra AWS

Với AWS App Runner, tài liệu mô tả việc chuyển các sự kiện thay đổi trạng thái dịch vụ và thao tác từ EventBridge vào Datadog bằng API Destination và rule phù hợp. Đây là một đường event cần được cấu hình riêng. [AWS App Runner integration](https://docs.datadoghq.com/integrations/amazon-app-runner/).

Trong khi đó, integration có tên Amazon EventBridge cũng có chức năng gửi thông báo cảnh báo từ Datadog sang event bus trong AWS. Vì vậy, không suy luận chiều dữ liệu chỉ từ chữ “EventBridge”. [Amazon EventBridge integration](https://docs.datadoghq.com/integrations/amazon-event-bridge/).

Khi đọc sơ đồ, luôn viết mũi tên:

```text
Nguồn thay đổi trong AWS → Datadog Events Explorer

hoặc

Datadog monitor notification → AWS EventBridge
```

Hai mục đích có thể cùng tồn tại, nhưng nghiệm thu và quyền cần thiết của chúng khác nhau.

### 7.3. Ví dụ Google Cloud: resource change events

Google Cloud integration có đường thu thay đổi tài nguyên từ Cloud Asset Inventory feed qua Pub/Sub. Cần thiết lập feed, subscription theo hướng dẫn, quyền đọc subscription cho identity của integration và bật Resource Changes Collection. Events tương ứng có thể được kiểm tra với nguồn `google_cloud_asset_inventory`. Đây là thiết lập riêng cần kiểm chứng, không suy ra từ việc metrics đã có dữ liệu. [Google Cloud resource changes collection](https://docs.datadoghq.com/integrations/google_cloud_platform/#resource-changes-collection).

Với phạm vi thử nghiệm, chọn một loại tài nguyên hoặc nhóm tài nguyên đã xác định. Không cần mở feed cho mọi tài nguyên chỉ để chứng minh một event có thể đi qua đường thu.

### 7.4. Kiểm chứng một event

Một phép kiểm tra tốt có:

1. Một thay đổi hoặc sự kiện biết trước.
2. Định danh tài nguyên liên quan.
3. Thời điểm xảy ra tại nguồn.
4. Loại event và chiều dữ liệu mong đợi.
5. Event nhận được ở Datadog cùng thông tin đối chiếu.

Nếu chỉ thấy nhiều events nhưng chưa đối chiếu được một event cụ thể, bạn mới chứng minh “có dữ liệu event nào đó”, chưa chứng minh đường cần kiểm tra hoạt động đúng.

Sự kiện xảy ra gần thời điểm metric tăng là một giả thuyết nguyên nhân. Cần logs, kiểm tra cấu hình hoặc dữ liệu khác để củng cố kết luận.

## 8. Thu tags: giữ ngữ cảnh đúng cho từng tín hiệu

### 8.1. Tag dùng để lọc, nhóm và liên kết

Datadog sử dụng tags như các chiều ngữ cảnh. Những khóa như `service`, `env` và `version` hỗ trợ tổ chức dữ liệu ứng dụng; `team` thể hiện quyền sở hữu. Dạng `key:value` giúp ý nghĩa rõ và thuận tiện khi nhóm dữ liệu. [Getting Started with Tags](https://docs.datadoghq.com/getting_started/tagging/).

Ví dụ bộ từ vựng chung của đội:

```text
env:production
service:checkout
team:payments
cost_center:commerce
```

Đây là quy ước minh họa, không phải lời bảo đảm mọi nguồn cloud tự tạo đủ bốn tag.

Phân biệt ba việc:

- Gắn tag hoặc label tại cloud.
- Integration lấy và chuyển ngữ cảnh đó vào dữ liệu phù hợp.
- Log pipeline hoặc instrumentation ứng dụng thiết lập các trường cần thiết cho tín hiệu của chúng.

Hoàn thành bước đầu chưa chứng minh hai bước sau đã đúng.

### 8.2. Không ép các cloud có cùng tên trường nguồn

Một hệ thống có thể có AWS account, Azure subscription và Google Cloud project. Chúng đều giúp định danh phạm vi, nhưng không phải cùng một loại đối tượng.

Bạn có thể dùng quy ước nghiệp vụ chung để nhóm dữ liệu, đồng thời giữ các định danh cloud gốc để điều tra. Đừng xóa hoặc thay thế định danh nguồn chỉ để mọi màn hình trông giống nhau.

Google Cloud integration bổ sung `project_id` vào metrics; các tags khác phụ thuộc loại metric và metadata có sẵn. Do đó, không mặc định metric nào cũng có toàn bộ labels của tài nguyên. [Tags của Google Cloud integration](https://docs.datadoghq.com/integrations/google_cloud_platform/#tags).

### 8.3. Kiểm tra tag bằng một thay đổi có kiểm soát

Chọn một tài nguyên thử nghiệm, ghi lại tag hiện tại và thực hiện thay đổi nhãn đã được phép trong môi trường đó. Sau đó kiểm tra:

| Điểm quan sát | Điều cần ghi |
|---|---|
| Cloud console/API | Tag mới đã thực sự được lưu chưa? |
| Metadata tài nguyên trong Datadog | Thông tin mới đã được khám phá chưa? |
| Metric mới | Tag có xuất hiện trên dữ liệu cần sử dụng không? |
| Logs mới | Đường logs có mang hoặc bổ sung ngữ cảnh đó không? |
| Truy vấn | Đang lọc đúng tên khóa và giá trị thực tế không? |

Không mặc định các đường cập nhật tag đồng thời hoặc viết lại toàn bộ lịch sử. Một tag vừa sửa không phải bằng chứng rằng logs cũ phải có tag mới.

Nếu tag được dùng làm bộ lọc thu thập, thay đổi tag cũng có thể làm tài nguyên được đưa vào hoặc loại khỏi đường thu. Khi đó cần xem nó là thay đổi phạm vi, không chỉ thay đổi cách trình bày.

## 9. Thu logs: kiểm tra cả nguồn, tuyến và xử lý

Một đường logs hoàn chỉnh có ít nhất các câu hỏi sau:

1. Dịch vụ đã được cấu hình tạo loại logs mong muốn chưa?
2. Logs có xuất hiện tại nguồn cloud không?
3. Router, subscription, diagnostic setting hoặc sink có chọn chúng không?
4. Forwarder có đọc và gửi thành công không?
5. Dữ liệu đến đúng Datadog site và organization không?
6. Sau xử lý, timestamp, service, status và các thuộc tính có đúng không?
7. Chính sách tìm kiếm và lưu giữ có cho phép thấy log trong cửa sổ đang xem không?

Tạo forwarder mà không nối nguồn không làm logs tự xuất hiện. Bật logging ở nguồn nhưng chưa có tuyến đến Datadog cũng chưa hoàn thành đường thu.

### 9.1. AWS logs

Datadog Forwarder là một Lambda dùng để chuyển logs từ những nguồn được hỗ trợ như CloudWatch Logs hoặc S3. Phải có nguồn logs và trigger tương ứng. Với telemetry bên trong Lambda, hướng dẫn hiện hành ưu tiên Datadog Lambda Extension cho các khả năng serverless mới; không chọn Forwarder chỉ vì mọi dữ liệu đều có chữ “Lambda”. [Datadog Forwarder](https://docs.datadoghq.com/logs/guide/forwarder/).

Một phương án khác là Amazon Data Firehose với destination Datadog, phù hợp để xem xét cho CloudWatch logs có lưu lượng lớn. Cần cấu hình đúng endpoint theo site, credential, buffering và đường xử lý lỗi hoặc backup. [Gửi AWS logs qua Amazon Data Firehose](https://docs.datadoghq.com/logs/guide/send-aws-services-logs-with-the-datadog-kinesis-firehose-destination/).

Trong bản kê nguồn, chỉ định một đường chính cho cùng một tập logs. Nếu cả Forwarder và Firehose cùng nhận cùng nguồn, phải hiểu rõ điều kiện chia nhánh hoặc khả năng gửi trùng.

### 9.2. Azure logs

Với Azure commercial cloud, luồng automated log forwarding hiện hành dùng các thành phần như Azure Container Apps jobs và storage để tổ chức chuyển logs, cùng control plane quản lý diagnostic settings và forwarders. Phương án này có thay đổi qua các thế hệ triển khai; không coi Event Hub cùng Function là kiến trúc mặc định cho mọi triển khai mới. [Azure Automated Log Forwarding Setup](https://docs.datadoghq.com/logs/guide/azure-automated-log-forwarding/).

Khi nghiệm thu, kiểm tra nguồn có diagnostic settings hoặc cơ chế xuất logs phù hợp, vùng và nơi lưu trung gian đúng, cùng tài nguyên chuyển tiếp thực sự xử lý dữ liệu.

Nếu đã có control plane, việc cập nhật cấu hình có thể tác động đến các phạm vi đang quản lý. Ghi lại subscription và nguồn logs bị ảnh hưởng trước khi thay đổi.

Không suy ra mọi loại logs Azure dùng chung một thiết lập. Logs tài nguyên, logs ứng dụng và các nguồn liên quan identity có thể cần bước cấu hình riêng.

### 9.3. Google Cloud logs

Đường được tài liệu Datadog mô tả sử dụng Cloud Logging, Pub/Sub và Dataflow để đưa logs vào Datadog. Các bộ lọc bao gồm hoặc loại trừ quyết định logs nào đi vào đường đó. Dataflow thực hiện chuyển tiếp với batching và compression theo template được hỗ trợ. [Google Cloud Log Forwarding Setup](https://docs.datadoghq.com/logs/guide/google-cloud-log-forwarding/).

Khi kiểm tra, tách các chặng:

```text
Có log tại Cloud Logging?
    ↓
Log được chọn vào tuyến xuất?
    ↓
Pub/Sub nhận dữ liệu và có consumer?
    ↓
Dataflow xử lý và gửi thành công?
    ↓
Datadog nhận và hiển thị đúng?
```

Dữ liệu bị thiếu ở chặng nào thì điều tra chặng đó. Không tạo thêm sink hoặc consumer thứ hai ngay khi chưa xác định lỗi của đường đang có.

### 9.4. Dữ liệu đã đến nhưng chưa dễ tìm

Datadog có thể parse JSON logs và dùng pipelines cùng processors để xử lý, bổ sung ngữ cảnh. Nếu bộ lọc pipeline không khớp hoặc trường nằm bên trong một envelope khác dự kiến, một thuộc tính có thể chưa xuất hiện ở vị trí bạn đang tìm. [Log Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

Ngoài ra, index có cấu hình lọc, thời gian lưu và quota riêng. Không tìm thấy một log trong tập indexed logs chưa đủ chứng minh intake không nhận log đó. Cần phân biệt trạng thái nhận, xử lý và khả năng truy vấn theo chính sách hiện tại. [Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

Một bản archive cũng không tự được tạo chỉ vì bạn có forwarder. Nếu cần lưu trữ và phục hồi dữ liệu, phải xác nhận kiến trúc đó riêng.

## 10. Tạo dữ liệu kiểm chứng có thể truy ngược

### 10.1. Một mẫu log có mã nhận diện

Ứng dụng thử nghiệm có thể phát một log JSON như sau:

```json
{
  "timestamp": "2026-11-29T10:00:00Z",
  "status": "info",
  "service": "checkout",
  "env": "staging",
  "message": "Cloud collection probe",
  "obs_probe_id": "cloudprobe20261129a",
  "cloud_resource_ref": "resource được chọn cho bài thử"
}
```

Đây là nội dung log minh họa, không phải payload API bắt buộc của một cloud. Khi thực hành, thay timestamp bằng thời gian hiện tại và dùng định danh tài nguyên thực tế không chứa thông tin nhạy cảm.

Xác nhận log có tại nguồn trước. Sau đó tìm mã nhận diện trong Datadog. Nếu JSON đã được parse và `obs_probe_id` là thuộc tính có thể tìm kiếm, sử dụng:

```text
@obs_probe_id:cloudprobe20261129a
```

Khi đã xác minh service được ánh xạ đúng, có thể thu hẹp:

```text
service:checkout @obs_probe_id:cloudprobe20261129a
```

Cú pháp `@` dùng cho tìm theo thuộc tính log; không cần tạo facet chỉ để tìm một thuộc tính. Các trường dành riêng như `service` có cách truy vấn riêng. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

Nếu log nằm trong một trường văn bản chưa parse, truy vấn thuộc tính chưa có sẽ không khớp. Hãy kiểm tra bản ghi nhận được trước khi thay đổi cả đường vận chuyển.

### 10.2. Một mẫu metric có nguồn đối chiếu

Chọn một metric dịch vụ cloud có dữ liệu hiện tại. Ghi:

```text
Tài nguyên:
Cloud/account hoặc subscription/project:
Tên metric tại nguồn:
Tên metric trong Datadog:
Đơn vị:
Thống kê và khoảng tổng hợp:
Cửa sổ thời gian:
Tags dùng để tìm:
Thời điểm mẫu xuất hiện ở Datadog:
```

Đây là mẫu biên bản, không phải truy vấn cần nhập nguyên văn.

Bắt đầu bằng tài nguyên cụ thể. Sau khi chắc chắn đã tìm đúng chuỗi, mới nhóm nhiều tài nguyên và xây dựng dashboard.

### 10.3. Một mẫu event biết trước

Dùng một thay đổi nhỏ, được phép và có thể truy vết trong môi trường thử nghiệm, hoặc chọn một sự kiện đã được ghi nhận.

Không thực hiện thay đổi production chỉ để có event kiểm chứng. Mục đích là kiểm tra đường event phù hợp với môi trường, không tạo thêm sự cố.

Ghi loại event mong đợi, nguồn, resource ID, thời gian nguồn và event nhận được. Nếu đường mới không thu lịch sử, chọn sự kiện phát sinh sau khi đường được thiết lập thay vì chờ một thay đổi cũ tự xuất hiện.

## 11. Chứng minh độ đầy đủ bằng số liệu phù hợp

Không phải mọi nguồn đều có thể đối chiếu số lượng tuyệt đối đơn giản.

Ví dụ:

- Một log nguồn có thể chứa nhiều dòng nhưng được nhận như một bản ghi.
- Một batch vận chuyển có thể chứa nhiều bản ghi.
- Retry có thể tạo khả năng nhận lại dữ liệu tùy cơ chế của đường thu.
- Một event có thể được tổng hợp hoặc lặp lại theo cách của integration.
- Metrics thường là số liệu đã tổng hợp theo khoảng, không phải từng hoạt động riêng lẻ.

Vì vậy, trước khi so sánh “100 ở nguồn” với “95 ở đích”, xác định 100 và 95 đang đếm cùng đối tượng, cùng khoảng thời gian và cùng bộ lọc hay chưa.

Một bảng nghiệm thu nên tách:

| Kiểm tra | Cách đánh giá |
|---|---|
| Có dữ liệu | Tìm thấy mẫu biết trước |
| Đúng danh tính | Định danh cloud và tài nguyên khớp |
| Đúng ngữ nghĩa | Đơn vị, loại dữ liệu và timestamp đúng |
| Đúng ngữ cảnh | Tags hoặc thuộc tính cần dùng xuất hiện |
| Đúng phạm vi | Tài nguyên đối chứng được xử lý như thiết kế |
| Đủ độ mới | Độ trễ đo được phù hợp mục đích vận hành |
| Không gửi trùng ngoài dự kiến | Kiểm tra các tuyến cùng nguồn và bản ghi mẫu |
| Có người quản lý | Biết ai xử lý khi đường thu lỗi |

Một phép thử thành công chỉ xác nhận đường và phạm vi đã thử. Nó không chứng minh mọi account, region hoặc loại tài nguyên khác đều hoạt động.

## 12. Theo dõi sức khỏe đường thu

Đường thu dữ liệu cũng là một hệ thống cần được quan sát.

### 12.1. Những điểm nên theo dõi

| Điểm | Tín hiệu cần xem xét |
|---|---|
| Cloud integration | Lỗi gọi API, xác thực, quyền và giới hạn |
| Nguồn logs | Logging còn bật, nguồn còn phát dữ liệu |
| Router hoặc queue | Dữ liệu vào, backlog, độ tuổi và lỗi |
| Forwarder hoặc job | Lỗi xử lý, retry, dung lượng và trạng thái gửi |
| Đích Datadog | Dữ liệu thực sự xuất hiện, sử dụng và kết quả kiểm chứng |
| Ngữ cảnh | Tỷ lệ thiếu định danh hoặc tag cần thiết |

Ưu tiên bằng chứng có dữ liệu đi qua thành công, không chỉ trạng thái tiến trình còn chạy.

Với hệ thống nhàn rỗi, việc không có log lỗi có thể hoàn toàn bình thường. Nếu cần kiểm tra đường logs đều đặn, thiết kế một probe hoặc heartbeat phù hợp và phân biệt nó với logs nghiệp vụ.

### 12.2. Không đồng nhất “không có lỗi” với “khỏe”

Các tình huống sau khác nhau:

```text
Có request, không có log lỗi:
  Có thể ứng dụng hoạt động tốt.

Không có request, không có log lỗi:
  Chưa đánh giá được đường lỗi bằng dữ liệu này.

Có log tại nguồn, không có log tại đích:
  Cần kiểm tra đường thu và chính sách xử lý.

Không có metric mới từ mọi tài nguyên:
  Có thể đường integration gặp lỗi, nhưng phải kiểm tra nguồn và độ trễ.
```

Monitor mất dữ liệu cần dựa vào tín hiệu vốn được kỳ vọng báo đều. Không đặt điều kiện mất dữ liệu trên một loại event chỉ xảy ra vài lần mỗi tháng rồi coi đó là health check liên tục.

### 12.3. Chuẩn bị cho lỗi vận chuyển

Tùy kiến trúc, xác định:

- Nơi dữ liệu được giữ khi đích tạm thời không nhận.
- Retry diễn ra bao lâu và do thành phần nào thực hiện.
- Khi nào dữ liệu bị bỏ hoặc chuyển sang nơi khác.
- Ai kiểm tra phần dữ liệu chưa chuyển thành công.
- Cách phát hiện gửi lại gây trùng.
- Giới hạn thời gian có thể phục hồi theo chính sách lưu giữ.

Không mặc định dữ liệu trong storage backup sẽ tự được nhập lại, hoặc khôi phục forwarder sẽ tự bù toàn bộ khoảng mất. Hành vi đó phải được xác nhận trong thiết kế của đường đang dùng.

## 13. Kiểm soát chi phí theo đúng vị trí lọc

Có nhiều vị trí giảm dữ liệu, và tác động của chúng khác nhau:

| Vị trí | Tác động cần hiểu |
|---|---|
| Tắt nguồn logs không cần thiết | Giảm việc tạo dữ liệu nguồn, tùy dịch vụ |
| Bộ lọc trước khi chuyển tiếp | Giảm tập dữ liệu đi vào các chặng sau |
| Xử lý tại forwarder hoặc pipeline trung gian | Có thể giảm payload hoặc loại bản ghi trước intake |
| Chính sách indexing | Điều khiển phần indexed và thời gian tìm kiếm tương ứng |
| Bộ lọc truy vấn dashboard | Chỉ giới hạn cách xem dữ liệu theo truy vấn |

Một dashboard chỉ hiển thị production không tự làm logs staging ngừng được thu.

Các nhóm dữ liệu nên được đánh giá theo mục đích:

- Logs lỗi và logs cần cho điều tra quan trọng.
- Logs thông tin phục vụ truy vết hoạt động.
- Logs debug cần giới hạn theo môi trường hoặc thời gian.
- Events thay đổi cần đối chiếu với sự cố.
- Metrics phục vụ vận hành với tần suất và độ trễ phù hợp.
- Tags có giá trị nhóm dữ liệu và nhận diện chủ sở hữu.

Không đưa request ID, mã giao dịch hoặc giá trị thay đổi theo từng bản ghi thành dimensions của cloud metrics chỉ vì chúng hữu ích trong logs. Mỗi loại dữ liệu có chi phí và cách sử dụng khác nhau.

Đánh giá mức sử dụng ở cả cloud, thành phần vận chuyển và Datadog. Lượng logs giảm ở Datadog nhưng storage hoặc backlog tăng liên tục ở cloud có thể là dấu hiệu đường thu lỗi, không phải tối ưu thành công.

## 14. Quy trình điều tra dữ liệu thiếu, chậm hoặc trùng

### 14.1. Bắt đầu bằng một mẫu cụ thể

Chọn một resource ID, một log probe hoặc một event biết trước. Cố định cửa sổ thời gian và ghi rõ múi giờ.

Sau đó đi theo đường nguồn đến đích:

1. Xác nhận dữ liệu có tại nguồn.
2. Xác nhận nguồn nằm trong phạm vi được chọn.
3. Xem quyền và lỗi tại chặng đọc.
4. Kiểm tra router, queue, storage hoặc stream.
5. Kiểm tra forwarder và đích theo site.
6. Kiểm tra xử lý, timestamp và chính sách tìm kiếm.
7. Kiểm tra truy vấn cuối cùng.

### 14.2. Bảng phân loại nhanh

| Hiện tượng | Giả thuyết cần kiểm tra |
|---|---|
| Có metrics nhưng không có logs | Đường logs chưa thiết lập, nguồn chưa bật hoặc forwarder lỗi |
| Có logs nhưng không có events mong đợi | Log chưa được đưa qua đường event; event nguồn hoặc phạm vi không khớp |
| Có dữ liệu nhưng thiếu tag | Metadata chưa được lấy, loại dữ liệu không hỗ trợ hoặc mapping khác dự kiến |
| Dữ liệu có ở khoảng thời gian khác | Timestamp hoặc múi giờ bị diễn giải khác |
| Metric khác cloud console | Khác đơn vị, thống kê, chiều dữ liệu, khoảng hoặc loại metric |
| Đột ngột tăng số logs | Có nguồn mới, thay đổi mức logging hoặc nhiều tuyến cùng nguồn |
| Cùng probe xuất hiện nhiều lần | Kiểm tra retry, gửi lại, nhiều subscription/sink hoặc hai forwarders |
| Tên tài nguyên vẫn thấy sau khi loại | Phân biệt dữ liệu cũ, metadata và dữ liệu mới từ các đường khác |
| Không có tín hiệu nào mới | Kiểm tra nguồn, identity, site, sự thay đổi gần đây và sức khỏe pipeline |

Sửa đúng chặng có bằng chứng. Nếu log đã đến intake nhưng bị tìm trong sai index hoặc sai thời gian, tạo thêm một forwarder thường chỉ làm vấn đề phức tạp hơn.

## 15. Tình huống thực tế: hàng đợi tăng sau một thay đổi

Giả sử dashboard checkout cho thấy độ dài hàng đợi tăng, trong khi tốc độ xử lý giảm.

### 15.1. Khoanh vùng bằng metrics và tags

Nhóm lọc theo môi trường và tài nguyên hàng đợi đã xác minh. Họ kiểm tra rằng metric không bị đổi đơn vị hoặc cách tổng hợp trong khoảng sự cố.

Sau đó, nhóm so dữ liệu của thành phần thực thi tác vụ với cùng cửa sổ thời gian. Các tag hoặc định danh cloud giúp tránh trộn staging với production.

### 15.2. Đặt events lên trục thời gian

Nhóm tìm thấy một event thay đổi cấu hình gần thời điểm tốc độ xử lý giảm.

Đây là đầu mối. Nhóm đối chiếu resource ID và nội dung thay đổi để xác định event có liên quan đến thành phần thực thi hay chỉ là một tài nguyên khác trong cùng project.

### 15.3. Dùng logs để kiểm tra giả thuyết

Logs của thành phần thực thi chứa lỗi truy cập vào một dịch vụ phụ thuộc. Nhóm xác nhận lỗi bắt đầu sau thay đổi và xuất hiện trên đúng nhóm tài nguyên.

Lúc này, bằng chứng đã cụ thể hơn:

| Bằng chứng | Điều nó hỗ trợ |
|---|---|
| Hàng đợi tăng | Tác vụ đến nhanh hơn khả năng hoàn tất |
| Tốc độ xử lý giảm | Thành phần xử lý bị ảnh hưởng |
| Event thay đổi cấu hình | Có một thay đổi cần kiểm tra |
| Logs lỗi truy cập | Có lỗi cụ thể ở đường phụ thuộc |
| Resource ID và tags khớp | Các tín hiệu thuộc cùng phạm vi điều tra |

Nếu cần biết một request bị chậm ở span nào, nhóm bổ sung APM traces theo phương án instrumentation của ứng dụng. Cloud metrics và logs chưa tự tạo ra trace.

### 15.4. Điều gì xảy ra nếu thiếu một tín hiệu?

- Thiếu events: khó xác định thay đổi nào cần ưu tiên kiểm tra.
- Thiếu logs: metric mô tả tác động nhưng chưa có thông báo lỗi cụ thể.
- Thiếu tags hoặc định danh: dễ liên hệ nhầm dữ liệu của hai môi trường.
- Metrics đến quá chậm so với yêu cầu: cần điều chỉnh cách phát hiện hoặc chọn đường thu phù hợp.

Bài học từ tình huống là chọn tín hiệu theo câu hỏi điều tra, đồng thời biết giới hạn của mỗi đường thu.

## 16. Bài thực hành và tiêu chí hoàn thành

### Nhiệm vụ

Chọn một dịch vụ cloud đang có trong môi trường thực hành. Lập bảng sau và kiểm chứng những đường được chọn:

| Loại dữ liệu | Nguồn | Đường thu | Mẫu kiểm chứng | Kết quả |
|---|---|---|---|---|
| Metrics | Dịch vụ và tài nguyên cụ thể | Polling hoặc stream | Một metric có dữ liệu nguồn | Chưa kiểm chứng/đã kiểm chứng |
| Events | Loại sự kiện được hỗ trợ | Integration hoặc tuyến riêng | Một event biết trước | Chưa triển khai/chưa kiểm chứng/đã kiểm chứng |
| Tags | Tags hoặc labels nguồn | Metadata/mapping tương ứng | Một khóa và giá trị đã xác nhận | Chưa kiểm chứng/đã kiểm chứng |
| Logs | Nguồn logs cụ thể | Router và forwarder đã chọn | Log có probe ID | Chưa triển khai/chưa kiểm chứng/đã kiểm chứng |

Thực hiện theo trình tự:

1. Ghi định danh cloud, tài nguyên và mục đích thu thập.
2. Vẽ đường dữ liệu của từng tín hiệu.
3. Xác nhận identity, quyền, scope và Datadog site.
4. Chọn tài nguyên dương tính và tài nguyên đối chứng.
5. Đối chiếu một metric với cloud console.
6. Kiểm tra một tag hoặc label trên dữ liệu nhận được.
7. Nếu có đường event, đối chiếu một event biết trước.
8. Nếu có đường logs, tìm probe từ nguồn đến Datadog.
9. Đo thời gian xuất hiện thay vì chỉ ghi “nhanh” hoặc “chậm”.
10. Liệt kê khả năng gửi trùng, vị trí lọc và người phụ trách khi lỗi.

Nếu chưa có môi trường, hoàn thành phần thiết kế và ghi rõ trạng thái “chưa kiểm chứng”. Không đổi trạng thái chỉ vì đã đọc hướng dẫn hoặc tạo được sơ đồ.

### Tiêu chí hoàn thành

Bài thực hành hoàn thành khi:

- Có một câu hỏi vận hành giải thích vì sao cần các tín hiệu đã chọn.
- Mỗi tín hiệu có nguồn, đường thu và chủ sở hữu rõ ràng.
- Metric mẫu được đối chiếu đúng đơn vị, thống kê và khoảng thời gian.
- Tag được kiểm tra trên dữ liệu thực tế, không chỉ trên tài nguyên cloud.
- Events và logs được nghiệm thu độc lập theo đường tương ứng.
- Tài nguyên đối chứng giúp đánh giá phạm vi loại trừ.
- Có cách phát hiện đường thu mất dữ liệu hoặc ngừng chuyển tiếp.
- Có ghi chú về dữ liệu chưa triển khai và giới hạn còn lại.

Kết quả này tạo nền cho dashboard, cảnh báo và điều tra: mỗi biểu đồ hay bản ghi đều có nguồn rõ ràng, ngữ cảnh đủ dùng và bằng chứng rằng đường thu đang hoạt động đúng mục đích.
