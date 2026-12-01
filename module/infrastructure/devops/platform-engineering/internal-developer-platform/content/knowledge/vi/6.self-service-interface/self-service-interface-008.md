# Thiết kế đường dẫn đến tài liệu, log và hỗ trợ có ngữ cảnh

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một giao diện tự phục vụ hữu ích cần giúp người dùng tiếp tục công việc khi họ gặp câu hỏi, lỗi triển khai hoặc sự cố vận hành. Từ trang service catalog, chi tiết deployment hay kết quả một yêu cầu cấp phát, người dùng nên có thể mở đúng tài liệu, xem đúng log và liên hệ đúng kênh hỗ trợ với thông tin liên quan đã được chuẩn bị.

Một liên kết có ngữ cảnh làm nhiều hơn việc đưa người dùng đến trang chủ của một công cụ khác. Nó mang theo hoặc tham chiếu những thông tin cần thiết như dịch vụ, môi trường, phiên bản, deployment, khoảng thời gian và mã tương quan. Nhờ đó, người dùng không phải tự tìm lại dịch vụ, chọn bộ lọc, sao chép mã lỗi hoặc giải thích từ đầu khi cần hỗ trợ.

Thiết kế tốt phải cân bằng ba mục tiêu: giảm số bước tìm kiếm, giữ thông tin chính xác theo vòng đời dịch vụ và tôn trọng quyền truy cập. Liên kết không được làm lộ dữ liệu nhạy cảm, dẫn tới tài liệu lỗi thời hoặc mở ra một trang mà người dùng không có quyền xem.

## 1. Đường dẫn có ngữ cảnh là gì?

Đường dẫn có ngữ cảnh là một liên kết từ nơi người dùng đang làm việc đến tài nguyên hỗ trợ có liên quan trực tiếp đến đối tượng và tác vụ hiện tại. Ví dụ:

- Từ service catalog, mở tài liệu hướng dẫn vận hành của đúng dịch vụ.
- Từ deployment thất bại, mở log của lần triển khai đó với khoảng thời gian và bộ lọc phù hợp.
- Từ cảnh báo của một workload, mở dashboard hoặc trace tương ứng với service và môi trường.
- Từ lỗi cấp phát tài nguyên, mở hướng dẫn khắc phục đúng loại lỗi.
- Từ trang chi tiết ứng dụng, tạo yêu cầu hỗ trợ đã điền sẵn chủ sở hữu, môi trường và mã yêu cầu.

Một đường dẫn thông thường có thể chỉ đưa người dùng tới hệ thống tài liệu hoặc hệ thống log. Đường dẫn có ngữ cảnh đưa họ tới đúng trang và đúng đối tượng trong hệ thống đó.

Ví dụ, liên kết “Mở log” chung chung yêu cầu người dùng tự tìm service, môi trường và thời gian. Liên kết được tạo từ deployment có thể đưa tới trang log với service `orders-api`, môi trường `staging`, deployment ID và khoảng thời gian triển khai. Người dùng bắt đầu điều tra ngay từ dữ liệu liên quan.

Ngữ cảnh có thể được truyền qua tham số URL, một mã tham chiếu ngắn được backend phân giải, hoặc một hành động điều hướng do API thực hiện. Dù chọn cách nào, giao diện cần hiển thị rõ người dùng đang mở tài nguyên nào để họ xác nhận trước khi tiếp tục.

## 2. Bắt đầu từ ngữ cảnh của dịch vụ và tác vụ

Muốn tạo liên kết hữu ích, IDP cần xác định ngữ cảnh hiện tại một cách nhất quán. Một bộ ngữ cảnh phổ biến có thể gồm:

| Thành phần | Ví dụ | Mục đích |
|---|---|---|
| Service identity | `orders-api` hoặc service ID ổn định | Xác định đúng dịch vụ |
| Environment | `development`, `staging`, `production` | Phân biệt dữ liệu giữa các môi trường |
| Workload/resource | Tên deployment, pod hoặc job | Thu hẹp đối tượng cần điều tra |
| Version | Commit SHA, image digest hoặc release version | Liên hệ lỗi với phiên bản đang chạy |
| Deployment/request ID | Mã deployment hoặc yêu cầu cấp phát | Truy xuất đúng lần thực thi |
| Time range | Khoảng thời gian bắt đầu và kết thúc | Giới hạn log, metric và sự kiện |
| Trace/correlation ID | Trace ID hoặc request ID | Kết nối các bản ghi qua nhiều thành phần |
| Owner/team | Nhóm chịu trách nhiệm | Tìm tài liệu và kênh hỗ trợ phù hợp |

Không phải liên kết nào cũng cần tất cả trường. Liên kết tới hướng dẫn onboarding có thể chỉ cần service type và phiên bản template. Liên kết tới log sau deployment cần môi trường, deployment ID và thời gian. Liên kết hỗ trợ cần thêm chủ sở hữu, mức độ ảnh hưởng và mã lỗi nếu đã biết.

Nên dùng định danh ổn định thay vì tên hiển thị có thể thay đổi. Tên dịch vụ có thể được đổi hoặc trùng giữa các nhóm; service ID hoặc định danh catalog giúp backend phân giải đúng đối tượng. Tên hiển thị vẫn hữu ích để người dùng nhận biết, nhưng không nên là căn cứ duy nhất để định tuyến.

### Thu thập ngữ cảnh tại thời điểm phát sinh

Giao diện nên thu thập ngữ cảnh từ nguồn có thẩm quyền. Ví dụ, deployment ID và commit SHA nên lấy từ hệ thống triển khai; service owner nên lấy từ catalog; môi trường nên lấy từ đối tượng deployment hoặc resource request. Tránh để người dùng tự nhập lại những thông tin hệ thống đã biết.

Nếu một trường chưa có hoặc không chắc chắn, giao diện nên bỏ qua hoặc yêu cầu xác nhận thay vì tự suy đoán. Ví dụ, nếu không có thời gian kết thúc sự cố, có thể dùng khoảng thời gian bắt đầu từ thời điểm sự kiện và một khoảng mở rộng được xác định rõ; giao diện cần cho phép người dùng điều chỉnh.

Ngữ cảnh cũng cần có nguồn và thời điểm cập nhật. Owner trong catalog có thể đã cũ; trạng thái deployment có thể vừa thay đổi. Trước khi tạo yêu cầu hỗ trợ, hệ thống nên lấy lại dữ liệu quan trọng hoặc cho người dùng xem và xác nhận.

## 3. Thiết kế đường dẫn đến tài liệu phù hợp

Tài liệu trong IDP có nhiều loại: hướng dẫn khởi tạo, quy ước phát triển, hướng dẫn triển khai, runbook, tài liệu kiến trúc, hướng dẫn xử lý lỗi và thông tin quyền sở hữu. Người dùng cần được đưa tới tài liệu phù hợp với tác vụ đang làm, không phải một danh sách tài liệu dài không có thứ tự.

### Gắn tài liệu với service catalog

Một service catalog hữu ích nên liên kết dịch vụ với các tài liệu mà người dùng thường cần:

- README hoặc hướng dẫn bắt đầu của repository.
- Hướng dẫn build, test và triển khai.
- Runbook cho cảnh báo và sự cố phổ biến.
- Sơ đồ kiến trúc và danh sách phụ thuộc.
- Quy trình rollback, phục hồi và liên hệ người phụ trách.
- Chính sách dữ liệu, bảo mật và vận hành áp dụng cho dịch vụ.

Mỗi liên kết nên có nhãn mô tả rõ mục đích, chẳng hạn “Hướng dẫn triển khai”, “Runbook: lỗi kết nối cơ sở dữ liệu” hoặc “Quy trình rollback”. Nhãn “Tài liệu” quá chung khi có nhiều loại tài liệu.

Catalog có thể lưu metadata thay vì nhúng toàn bộ nội dung. Ví dụ:

~~~yaml
service:
  id: orders-api
  owner: team-commerce
  documentation:
    getting_started: docs/orders-api/getting-started
    deployment: docs/orders-api/deployment
    runbook: docs/orders-api/runbook
~~~

Đây là cấu trúc minh họa. Nguồn dữ liệu thực tế cần quy định schema, cách xác thực đường dẫn và cách kiểm tra liên kết. Việc lưu tài liệu trong repository của dịch vụ có thể giúp thay đổi tài liệu đi cùng thay đổi mã nguồn; tài liệu dùng chung có thể được quản lý ở kho riêng. Điều quan trọng là catalog trỏ tới nguồn có chủ sở hữu và quy trình cập nhật rõ ràng.

### Chọn tài liệu theo loại tác vụ và phiên bản

Một người mới tạo dịch vụ cần hướng dẫn khởi tạo; người đang triển khai cần hướng dẫn release; người xử lý cảnh báo cần runbook. Giao diện có thể ưu tiên tài liệu theo ngữ cảnh:

| Ngữ cảnh hiện tại | Tài liệu nên ưu tiên |
|---|---|
| Chọn template | Mô tả template, đầu vào, tài nguyên tạo ra và điều kiện sử dụng |
| Khởi tạo service | Getting started, cấu trúc repository và bước tiếp theo |
| Pipeline thất bại | Hướng dẫn lỗi build/test, chính sách liên quan và cách sửa |
| Deployment thất bại | Runbook triển khai, rollback và kiểm tra sức khỏe |
| Cảnh báo runtime | Runbook của cảnh báo, dashboard và người phụ trách |
| Yêu cầu truy cập | Quy trình cấp quyền, lý do cần quyền và thời hạn |
| Onboard ứng dụng hiện hữu | Checklist kiểm kê, tích hợp và mức độ sẵn sàng |

Tài liệu cũng cần gắn với phiên bản. Hướng dẫn của template phiên bản cũ có thể không còn đúng với dịch vụ vừa tạo. Với tài liệu liên quan runtime, có thể cần phân biệt phiên bản ứng dụng, phiên bản nền tảng hoặc môi trường. Nếu không tìm thấy tài liệu chính xác, giao diện nên đưa người dùng tới tài liệu chung và nói rõ phạm vi áp dụng.

### Kiểm soát chất lượng liên kết

Liên kết tài liệu cần được kiểm tra định kỳ. Một đường dẫn có thể hỏng khi repository được đổi tên, tài liệu được di chuyển hoặc quyền truy cập thay đổi. Có thể thực hiện kiểm tra tự động khi cập nhật catalog hoặc trong pipeline tài liệu:

- Xác minh định dạng và miền được phép.
- Kiểm tra tài nguyên tồn tại và người dùng mục tiêu có thể truy cập.
- Phát hiện liên kết trùng, thiếu nhãn hoặc thiếu chủ sở hữu.
- Kiểm tra tài liệu bắt buộc cho từng loại dịch vụ.
- Theo dõi thời điểm xác minh gần nhất.

Không nên coi HTTP 200 là bằng chứng duy nhất rằng tài liệu hữu ích. Trang có thể tồn tại nhưng nội dung đã lỗi thời. Nên có owner, ngày cập nhật, phiên bản áp dụng và cơ chế phản hồi khi người dùng phát hiện sai lệch.

## 4. Đưa người dùng đến đúng log, metric và trace

Khi xảy ra lỗi, người dùng thường phải chuyển từ IDP sang một hoặc nhiều công cụ quan sát. Nếu phải tự tìm dịch vụ, môi trường, workload và khoảng thời gian, quá trình điều tra sẽ chậm và dễ chọn nhầm dữ liệu.

Một liên kết quan sát có ngữ cảnh nên mang đủ thông tin để mở đúng tập dữ liệu. Với log, những trường thường hữu ích gồm:

- Service hoặc workload identity.
- Môi trường và cluster/namespace nếu cần.
- Khoảng thời gian liên quan.
- Deployment ID, version hoặc commit.
- Mã lỗi, severity hoặc tên logger nếu đã biết.
- Trace ID hoặc correlation ID khi có.

Với metric, liên kết có thể mở dashboard đã chọn service và môi trường, đồng thời đặt khoảng thời gian phù hợp. Với trace, liên kết nên mở đúng trace hoặc truy vấn liên quan đến request ID. Không nên tạo dashboard riêng cho từng dịch vụ nếu có thể dùng dashboard chuẩn với biến lọc và metadata rõ ràng.

### Ví dụ về liên kết log

Một deployment thất bại có thể cung cấp nút “Xem log của lần triển khai này”. Backend xây dựng URL theo schema đã được cấu hình cho hệ thống log:

~~~text
https://logs.example.internal/explore
  ?service=orders-api
  &environment=staging
  &deployment_id=dep-4821
  &from=2026-12-01T08:00:00Z
  &to=2026-12-01T08:30:00Z
~~~

Tên miền và tham số trên chỉ minh họa. Mỗi công cụ log có cách biểu diễn truy vấn riêng; IDP nên dùng một adapter hoặc URL builder được kiểm thử thay vì nối chuỗi tùy tiện trong frontend.

Khoảng thời gian nên dựa trên thời điểm sự kiện, có thể thêm phần đệm trước và sau để người dùng thấy nguyên nhân dẫn tới lỗi và tác động tiếp theo. Giao diện cần hiển thị khoảng thời gian đang áp dụng và cho phép mở rộng. Không nên giới hạn cứng khiến người dùng bỏ lỡ sự kiện xuất hiện chậm.

### Kết nối log, metric và trace

Một lỗi có thể xuất hiện ở nhiều lớp. Log cho biết sự kiện và thông điệp; metric cho thấy xu hướng và mức độ ảnh hưởng; trace cho thấy đường đi của một request qua các thành phần. Đường dẫn hỗ trợ nên giúp người dùng chuyển giữa các loại dữ liệu với cùng ngữ cảnh.

Ví dụ, từ trang deployment có thể mở:

- Log của workload trong khoảng thời gian rollout.
- Dashboard tỷ lệ lỗi và độ trễ của service.
- Trace của request gặp lỗi nếu có trace ID.
- Sự kiện thay đổi liên quan tới phiên bản hoặc cấu hình.

Mối liên kết này phụ thuộc vào chất lượng instrumentation. Nếu ứng dụng không phát ra service identity, environment hoặc trace context nhất quán, IDP không thể tự tạo liên kết chính xác chỉ bằng giao diện. Do đó, template và golden path nên cung cấp chuẩn telemetry, bao gồm cách truyền trace context, gắn resource attributes và chuẩn hóa tên dịch vụ.

### Không đưa dữ liệu nhạy cảm vào URL

URL có thể xuất hiện trong lịch sử trình duyệt, proxy log, analytics hoặc hệ thống hỗ trợ. Không đưa token, secret, nội dung payload nhạy cảm hoặc thông tin cá nhân vào query string. Chỉ truyền các định danh và bộ lọc cần thiết; quyền truy cập phải được kiểm tra lại tại hệ thống đích.

Nếu ngữ cảnh quá phức tạp hoặc có dữ liệu nhạy cảm, IDP có thể tạo một mã tham chiếu ngắn, có thời hạn và ràng buộc quyền. Hệ thống đích phân giải mã này sau khi xác thực người dùng. Mã tham chiếu không nên trở thành bearer token cho phép bất kỳ ai có URL truy cập dữ liệu.

## 5. Tạo đường dẫn hỗ trợ ngay tại nơi phát sinh vấn đề

Khi lập trình viên gặp lỗi, họ thường cần biết: lỗi có phổ biến không, cách khắc phục ở đâu, ai chịu trách nhiệm và làm thế nào để nhận hỗ trợ. Một nút “Liên hệ hỗ trợ” chung chung có thể mở ticket rỗng, khiến người dùng phải nhập lại nhiều thông tin.

Đường dẫn hỗ trợ nên xuất hiện gần nơi người dùng gặp vấn đề. Ví dụ:

- Template không tạo được repository: mở hướng dẫn template hoặc yêu cầu hỗ trợ cho service bootstrap.
- Cấp phát môi trường thất bại: mở runbook cấp phát và tạo ticket có request ID.
- Pipeline bị chặn bởi policy: mở giải thích policy, cách khắc phục và quy trình xin ngoại lệ.
- Deployment thất bại: mở runbook release, log đã lọc và thông tin người sở hữu.
- Cảnh báo production: mở quy trình incident phù hợp với mức độ ảnh hưởng và ca trực.

### Tạo yêu cầu hỗ trợ có thông tin sẵn

Một biểu mẫu hỗ trợ được mở từ trang service hoặc lỗi workflow có thể tự điền:

| Trường | Nguồn gợi ý | Lợi ích |
|---|---|---|
| Dịch vụ và chủ sở hữu | Service catalog | Định tuyến đúng nhóm |
| Môi trường | Deployment/resource request | Xác định mức độ ảnh hưởng |
| Loại vấn đề | Tác vụ hoặc mã lỗi hiện tại | Phân loại yêu cầu |
| Request/deployment ID | Workflow hoặc hệ thống release | Truy xuất sự kiện |
| Thời điểm xảy ra | Timestamp của sự kiện | Tìm log và audit |
| Version/commit | Artifact hoặc deployment metadata | Liên hệ thay đổi gần nhất |
| Mô tả và bước đã thử | Người dùng bổ sung | Hiểu triệu chứng và cách tái hiện |

Giao diện cần cho người dùng xem lại nội dung trước khi gửi. Một số trường có thể đã cũ hoặc không đầy đủ; người dùng phải sửa được mô tả và bổ sung ảnh chụp, log đã lọc hoặc bước tái hiện khi phù hợp.

Không nên tự động đính kèm toàn bộ log. Chỉ nên đính kèm những đoạn được chọn, đã loại bỏ secret và dữ liệu nhạy cảm, hoặc cung cấp liên kết tới hệ thống quan sát mà người nhận có quyền truy cập. Việc chia sẻ cần tuân theo chính sách lưu giữ và phân quyền của tổ chức.

### Định tuyến theo quyền sở hữu và mức độ ảnh hưởng

Service catalog có thể cung cấp owner team và kênh hỗ trợ. Nhưng định tuyến cần xét thêm loại vấn đề và mức độ ảnh hưởng. Lỗi template dùng chung có thể thuộc đội nền tảng; lỗi logic nghiệp vụ có thể thuộc đội dịch vụ; sự cố cluster có thể thuộc đội hạ tầng.

Một yêu cầu nên có trạng thái và kỳ vọng phản hồi rõ ràng. Người dùng cần biết ticket đã được tiếp nhận, ai đang xử lý và thông tin nào còn thiếu. Nếu catalog chưa có owner, hệ thống cần chuyển tới hàng đợi hỗ trợ chung thay vì gửi tới một địa chỉ không còn hoạt động.

## 6. Mô hình hóa ngữ cảnh xuyên suốt hành trình tự phục vụ

Đường dẫn tài liệu, log và hỗ trợ hiệu quả khi các thành phần cùng hiểu một mô hình ngữ cảnh. Một đối tượng context có thể được xây dựng từ thông tin dịch vụ, tác vụ và sự kiện:

~~~json
{
  "serviceId": "orders-api",
  "owner": "team-commerce",
  "environment": "staging",
  "workload": "orders-api-7f8c",
  "version": "sha256:example",
  "deploymentId": "dep-4821",
  "requestId": "req-4821",
  "occurredAt": "2026-12-01T08:15:00Z",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

Đây là ví dụ dữ liệu minh họa. Mô hình thực tế nên định nghĩa trường bắt buộc, trường tùy chọn, nguồn dữ liệu, độ tin cậy và thời hạn lưu giữ. Không phải trường nào cũng có trong mọi hành trình; một yêu cầu tạo template chưa có workload hay deployment ID.

Context có thể được hình thành theo các bước:

1. Người dùng mở trang service hoặc một workflow.
2. IDP lấy service identity, owner và metadata từ catalog.
3. Khi tác vụ chạy, backend ghi nhận request ID, thời điểm, trạng thái và các định danh liên quan.
4. Khi có deployment, hệ thống liên kết version, artifact, môi trường và deployment ID.
5. Khi có log hoặc trace, telemetry liên kết với service identity, môi trường và trace context.
6. Giao diện tạo các đường dẫn tới tài liệu, log, dashboard, trace và hỗ trợ dựa trên các trường có sẵn.

~~~mermaid
flowchart TD
    A[Service Catalog] --> C[Context Builder]
    B[Workflow and Deployment Events] --> C
    T[Telemetry: Logs, Metrics, Traces] --> C
    C --> D[Service Detail and Task View]
    D --> E[Relevant Documentation]
    D --> F[Filtered Logs and Dashboards]
    D --> G[Trace Details]
    D --> H[Support Request with Context]
    C --> I[Access and Data Policy Checks]
    I --> E
    I --> F
    I --> G
    I --> H
~~~

Context builder có thể là một thư viện dùng chung hoặc dịch vụ backend, tùy quy mô hệ thống. Dù triển khai theo cách nào, cần tránh để mỗi trang tự ghép URL và tự định nghĩa tên trường. Một nơi quản lý schema và cách tạo liên kết sẽ giảm lỗi và giúp thay đổi công cụ đích dễ hơn.

## 7. Phân quyền và bảo vệ dữ liệu khi điều hướng

Người dùng có thể có quyền truy cập IDP nhưng không có quyền xem log production hoặc dữ liệu nhạy cảm. Vì vậy, việc hiển thị một liên kết không có nghĩa là người dùng được phép đọc nội dung phía sau.

Các nguyên tắc cần tuân thủ:

- **Quyền được kiểm tra tại hệ thống đích:** log, dashboard, tài liệu riêng tư và ticket phải xác thực lại người dùng hoặc workload.
- **Ngữ cảnh không thay thế quyền:** service ID, deployment ID hay trace ID chỉ xác định đối tượng; chúng không cấp quyền truy cập.
- **Tối thiểu hóa dữ liệu:** chỉ đưa các trường cần thiết vào liên kết và ticket.
- **Loại bỏ secret:** không đưa token, mật khẩu, key, cookie hoặc payload nhạy cảm vào URL, log hỗ trợ hay analytics.
- **Giới hạn chia sẻ:** liên kết tham chiếu cần có thời hạn, phạm vi và quyền phù hợp nếu được dùng để chia sẻ dữ liệu.
- **Ghi nhận truy cập:** các hành động xem dữ liệu nhạy cảm hoặc tạo yêu cầu hỗ trợ cần được audit theo chính sách.
- **Kiểm tra quyền ở cả nguồn và đích:** IDP có thể ẩn hoặc vô hiệu hóa liên kết khi biết người dùng không có quyền, nhưng hệ thống đích vẫn phải là nơi quyết định cuối cùng.

Nếu người dùng không có quyền xem log production, giao diện nên giải thích rằng quyền truy cập bị giới hạn và chỉ cách yêu cầu quyền theo quy trình. Không nên hiển thị một trang lỗi kỹ thuật chung khiến người dùng tưởng rằng log không tồn tại.

## 8. Xử lý liên kết hỏng, dữ liệu thiếu và công cụ đích không sẵn sàng

Một liên kết có ngữ cảnh có thể thất bại vì tài liệu đã di chuyển, log hết thời hạn lưu, deployment đã bị xóa hoặc hệ thống đích đang bảo trì. Trải nghiệm tự phục vụ cần xử lý những trường hợp này có chủ đích.

| Tình huống | Cách giao diện nên phản hồi |
|---|---|
| Không có tài liệu theo service | Hiển thị tài liệu chung phù hợp và báo chưa có tài liệu riêng |
| Liên kết tài liệu đã hỏng | Báo liên kết không còn hợp lệ, cung cấp đường dẫn catalog hoặc cách báo lỗi |
| Log đã hết thời hạn lưu | Nêu rõ giới hạn lưu giữ và cung cấp metadata sự kiện còn được phép truy cập |
| Thiếu deployment ID | Mở truy vấn theo service, môi trường và khoảng thời gian đã biết |
| Không có trace ID | Mở log hoặc dashboard theo service và thời gian |
| Người dùng thiếu quyền | Giải thích quyền cần thiết và dẫn tới quy trình yêu cầu quyền |
| Hệ thống đích đang lỗi | Báo dịch vụ đích tạm thời không khả dụng, giữ lại mã tham chiếu để thử lại |
| Owner chưa được khai báo | Định tuyến tới hàng đợi hỗ trợ chung và yêu cầu cập nhật catalog |

Khi một trường ngữ cảnh thiếu, nên giảm độ chính xác của truy vấn một cách minh bạch. Ví dụ, không có trace ID thì có thể mở log theo service và thời gian, nhưng cần nói rõ kết quả có thể chứa nhiều request. Không nên tạo một URL trông có vẻ chính xác nhưng thực tế dùng bộ lọc sai.

Nếu công cụ đích thay đổi URL hoặc API, adapter của IDP nên được cập nhật tại một điểm chung. Các trang giao diện không nên phụ thuộc trực tiếp vào cấu trúc URL nội bộ của từng công cụ. Có thể lưu loại đích và định danh tài nguyên, rồi để adapter tạo liên kết theo phiên bản tích hợp hiện tại.

## 9. Thiết kế trải nghiệm hiển thị liên kết

Liên kết có ích khi người dùng nhận biết được họ sẽ đi đâu và vì sao đường dẫn đó liên quan. Giao diện nên dùng nhãn mô tả hành động, kèm thông tin ngữ cảnh quan trọng.

Ví dụ, trong chi tiết deployment:

- **Runbook triển khai:** hướng dẫn xử lý lỗi rollout của dịch vụ.
- **Xem log deployment:** log của `orders-api` trên `staging`, từ 08:00 đến 08:30 UTC.
- **Mở dashboard service:** tỷ lệ lỗi và độ trễ của `orders-api`.
- **Tạo yêu cầu hỗ trợ:** gửi thông tin deployment `dep-4821` tới nhóm `team-commerce`.

Nên đặt liên kết gần trạng thái hoặc thông báo liên quan. Nếu pipeline thất bại, các hướng dẫn xử lý và log nên nằm ngay cạnh thông tin lỗi. Nếu người dùng đang xem service catalog, tài liệu onboarding, kiến trúc và kênh hỗ trợ nên xuất hiện ở phần thông tin dịch vụ.

Một số nguyên tắc trải nghiệm:

- Hiển thị tên dịch vụ, môi trường và khoảng thời gian đang được dùng.
- Cho phép điều chỉnh bộ lọc trước khi mở công cụ đích khi dữ liệu có thể rộng.
- Phân biệt liên kết tài liệu, dữ liệu quan sát và hành động hỗ trợ bằng nhãn rõ ràng.
- Mở liên kết ngoài trong cách thức phù hợp với ứng dụng, đồng thời giữ lại trang IDP để người dùng quay lại.
- Thông báo khi liên kết được tạo từ ngữ cảnh chưa đầy đủ.
- Hỗ trợ bàn phím, trình đọc màn hình và nhãn dễ hiểu.
- Không phụ thuộc hoàn toàn vào màu sắc hoặc icon để biểu thị trạng thái.

Đường dẫn sâu có thể mở trong tab mới, nhưng cần cân nhắc chính sách điều hướng của sản phẩm. Với một số ứng dụng tích hợp, có thể mở panel hoặc trang nhúng; tuy nhiên, việc nhúng công cụ quan sát không nên làm suy yếu xác thực, cookie hoặc chính sách bảo mật của công cụ đích.

## 10. Ví dụ: điều tra deployment thất bại từ service catalog

Giả sử dịch vụ `orders-api` vừa triển khai lên môi trường staging nhưng rollout thất bại. Lập trình viên mở trang service catalog và thấy deployment gần nhất có trạng thái failed.

IDP đã nhận được từ hệ thống triển khai các thông tin: service ID, owner, môi trường, deployment ID, commit SHA, thời điểm bắt đầu và mã lỗi. Từ đây, giao diện có thể đưa ra một hành trình điều tra:

1. **Đọc nguyên nhân ban đầu:** hiển thị thông báo lỗi đã được chuẩn hóa từ deployment controller.
2. **Mở runbook:** liên kết tới hướng dẫn xử lý rollout thất bại áp dụng cho loại workload này.
3. **Xem log:** mở công cụ log với service, staging, deployment ID và khoảng thời gian liên quan.
4. **Kiểm tra metric:** mở dashboard với tỷ lệ lỗi, độ trễ và trạng thái workload.
5. **Theo dõi trace:** nếu có trace ID, mở trace liên quan để xác định thành phần gây lỗi.
6. **Yêu cầu hỗ trợ:** tạo ticket với owner, deployment ID, commit SHA, thời điểm, mã lỗi và các liên kết chẩn đoán.

Người dùng có thể nhận ra rằng lỗi bắt đầu ngay sau khi thay đổi một cấu hình. Họ xem runbook, khắc phục và triển khai lại. Nếu vẫn cần hỗ trợ, đội nhận ticket đã có đủ thông tin để truy xuất sự kiện mà không phải hỏi lại tên dịch vụ, môi trường và thời điểm xảy ra lỗi.

Trong toàn bộ hành trình, IDP chỉ truyền những định danh và bộ lọc cần thiết. Log và trace vẫn được bảo vệ bởi quyền của hệ thống quan sát; ticket chỉ chứa thông tin được phép chia sẻ.

## 11. Đo hiệu quả của đường dẫn có ngữ cảnh

Đội nền tảng cần đo xem liên kết có giúp người dùng hoàn thành công việc nhanh hơn và giảm số lần chuyển giao hay không. Số lượng link được tạo hoặc số lần nhấp chỉ là tín hiệu sử dụng, chưa phản ánh kết quả.

| Nhóm kết quả | Chỉ số có thể theo dõi | Câu hỏi đánh giá |
|---|---|---|
| Khả năng tìm thấy | Tỷ lệ service có tài liệu và owner hợp lệ; tỷ lệ link hoạt động | Người dùng có tìm được đúng tài nguyên không? |
| Tốc độ chẩn đoán | Thời gian từ lỗi đến khi mở đúng log/runbook; thời gian xác định owner | Người dùng có bắt đầu điều tra nhanh hơn không? |
| Hiệu quả hỗ trợ | Tỷ lệ ticket có đủ context; số lần yêu cầu bổ sung thông tin | Đội hỗ trợ có giảm trao đổi lặp lại không? |
| Chất lượng liên kết | Tỷ lệ deep link mở đúng service/environment; tỷ lệ lỗi hoặc hết hạn | Ngữ cảnh có chính xác và được duy trì không? |
| Trải nghiệm | Số bước từ lỗi đến tài liệu/log; điểm nỗ lực sau tác vụ | Người dùng có ít phải tìm kiếm thủ công hơn không? |
| An toàn dữ liệu | Số trường nhạy cảm bị phát hiện trong URL/ticket; sự kiện truy cập không hợp lệ | Liên kết có tuân thủ chính sách bảo mật không? |

Cần đo theo loại hành trình và nhóm người dùng. Người mới có thể cần tài liệu nhiều hơn; người vận hành có thể thường xuyên mở log và runbook. Một tỷ lệ nhấp cao có thể cho thấy liên kết hữu ích, nhưng cũng có thể do người dùng phải mở đi mở lại vì trang đích không đúng. Nên kết hợp telemetry điều hướng với phản hồi và kết quả công việc.

Có thể dùng một số câu hỏi ngắn sau tác vụ:

- Bạn có tìm được tài liệu hoặc dữ liệu cần thiết không?
- Ngữ cảnh được điền sẵn có chính xác không?
- Bạn có phải tìm lại service, môi trường hoặc khoảng thời gian không?
- Khi yêu cầu hỗ trợ, đội nhận yêu cầu có đủ thông tin để bắt đầu xử lý không?

Dữ liệu analytics cần được tối thiểu hóa và tuân theo chính sách riêng tư. Không ghi nội dung log, secret hoặc payload nhạy cảm vào sự kiện đo lường. Có thể đo loại liên kết, trạng thái mở, loại tác vụ và mã tham chiếu đã được giảm thiểu dữ liệu.

## 12. Lộ trình triển khai trong IDP

Có thể xây dựng khả năng điều hướng có ngữ cảnh theo từng giai đoạn để tránh tạo một hệ thống liên kết phức tạp trước khi hiểu nhu cầu:

1. **Chuẩn hóa metadata:** xác định service ID, owner, môi trường, version, deployment ID và request ID; quy định nguồn dữ liệu chính thức.
2. **Liên kết tài liệu:** bổ sung tài liệu onboarding, deployment và runbook vào catalog; kiểm tra owner và tình trạng liên kết.
3. **Tích hợp quan sát:** tạo adapter cho log, metric và trace; chuẩn hóa bộ lọc và cách truyền thời gian, service identity.
4. **Tích hợp hỗ trợ:** xây dựng mẫu yêu cầu theo loại tác vụ, tự điền metadata được phép và định tuyến theo owner.
5. **Bổ sung kiểm soát:** kiểm tra quyền ở hệ thống đích, loại bỏ dữ liệu nhạy cảm và audit các hành động liên quan.
6. **Đo lường và cải tiến:** theo dõi liên kết hỏng, thời gian tìm tài nguyên, chất lượng ticket và phản hồi người dùng.

Nên bắt đầu với một vài hành trình có tần suất cao, chẳng hạn pipeline thất bại hoặc yêu cầu cấp môi trường không thành công. Chọn nhóm thử nghiệm, thống nhất dữ liệu đầu vào và so sánh thời gian tìm thông tin trước và sau khi có deep link. Sau khi xác nhận hiệu quả, có thể mở rộng sang cảnh báo runtime, yêu cầu quyền và onboarding ứng dụng hiện hữu.

## 13. Những sai lầm cần tránh

- **Chỉ liên kết tới trang chủ công cụ:** người dùng vẫn phải tự chọn service, môi trường và thời gian.
- **Dùng tên hiển thị làm định danh duy nhất:** tên có thể đổi hoặc trùng; nên dùng service ID ổn định.
- **Tạo URL bằng cách nối chuỗi ở từng màn hình:** dễ sai encoding, tham số và quy tắc; nên dùng adapter hoặc URL builder chung.
- **Đính kèm toàn bộ log vào ticket:** có thể làm lộ secret hoặc dữ liệu nhạy cảm; chỉ chia sẻ phần được phép hoặc liên kết có kiểm soát.
- **Giả định có link là có quyền:** hệ thống đích phải xác thực và phân quyền độc lập.
- **Không gắn tài liệu với phiên bản:** hướng dẫn cũ có thể gây lỗi khi áp dụng cho runtime hoặc template mới.
- **Bỏ qua trạng thái thiếu dữ liệu:** không nên tạo bộ lọc giả chính xác khi deployment ID hoặc trace ID không tồn tại.
- **Không có chủ sở hữu tài liệu và liên kết:** catalog nhanh chóng chứa tài nguyên lỗi thời.
- **Đo lượt nhấp thay cho kết quả:** cần xem người dùng có tìm đúng thông tin và giải quyết được vấn đề hay không.

## 14. Tiêu chí của một trải nghiệm tự phục vụ có ngữ cảnh

Một IDP có điều hướng tốt thường đáp ứng những tiêu chí sau:

- Mỗi service có định danh, owner và metadata cần thiết để điều hướng.
- Tài liệu được phân loại theo tác vụ, có phiên bản và người chịu trách nhiệm.
- Từ deployment hoặc cảnh báo, người dùng có thể mở log, dashboard và trace với bộ lọc phù hợp.
- Yêu cầu hỗ trợ được điền sẵn thông tin liên quan và cho phép người dùng xác nhận trước khi gửi.
- Các liên kết không chứa secret hoặc dữ liệu nhạy cảm.
- Quyền truy cập được kiểm tra tại hệ thống đích và có hướng dẫn khi người dùng thiếu quyền.
- Liên kết hỏng, dữ liệu thiếu và công cụ đích không sẵn sàng được xử lý rõ ràng.
- Đội nền tảng đo được chất lượng điều hướng và tác động tới thời gian chẩn đoán, hỗ trợ.

Khi các đường dẫn tài liệu, log và hỗ trợ được thiết kế quanh ngữ cảnh thực tế của dịch vụ và tác vụ, giao diện tự phục vụ giúp lập trình viên chuyển từ câu hỏi hoặc lỗi sang thông tin có thể hành động. Người dùng dành ít thời gian tìm kiếm và cung cấp lại dữ liệu; đội hỗ trợ có đủ manh mối để xử lý; đội nền tảng có thể cải tiến trải nghiệm dựa trên kết quả đo được.

