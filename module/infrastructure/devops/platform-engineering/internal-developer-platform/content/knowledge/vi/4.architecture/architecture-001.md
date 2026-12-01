# Phân lớp giao diện, API, điều phối công việc và hệ thống cung cấp tài nguyên

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được xem như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai thông qua những lộ trình chuẩn. Service catalog, template, self-service API, chính sách bảo vệ và hoạt động vận hành nền tảng cùng tạo nên trải nghiệm đó. Kiến trúc IDP cần nối được yêu cầu của lập trình viên với các hệ thống hạ tầng phía sau, đồng thời giữ cho quy trình dễ hiểu, có kiểm soát và có thể vận hành lâu dài.

Một cách tổ chức hữu ích là chia kiến trúc thành bốn lớp: **giao diện**, **API**, **điều phối công việc** và **cung cấp tài nguyên**. Mỗi lớp chịu trách nhiệm cho một phần khác nhau của yêu cầu. Giao diện giúp người dùng diễn đạt nhu cầu; API tiếp nhận và kiểm tra yêu cầu; bộ điều phối thực hiện quy trình nhiều bước; lớp cung cấp tài nguyên chuyển các bước đó thành thay đổi cụ thể trên cloud, Kubernetes, hệ thống CI/CD hoặc các dịch vụ dùng chung.

## Vì sao cần phân lớp?

Một thao tác tưởng như đơn giản, chẳng hạn tạo một dịch vụ mới, thường kéo theo nhiều công việc: kiểm tra quyền của nhóm, xác thực tên dịch vụ, chọn template, tạo repository, cấp namespace, thiết lập pipeline, tạo secret reference, đăng ký dịch vụ vào catalog và trả lại đường dẫn truy cập. Các công việc này có thời gian chạy, cách xử lý lỗi và yêu cầu bảo mật khác nhau.

Nếu giao diện trực tiếp gọi từng hệ thống hạ tầng, logic cấp tài nguyên sẽ bị phân tán trong portal, CLI và plugin IDE. Khi quy trình thay đổi, từng giao diện phải được cập nhật. Nếu API xử lý tất cả các bước trong một request đồng bộ, kết nối có thể hết thời gian chờ trong khi tài nguyên vẫn đang được tạo. Nếu bộ điều phối gọi thẳng API riêng của từng nhà cung cấp ở mọi nơi, quy trình nghiệp vụ sẽ phụ thuộc chặt vào chi tiết của hạ tầng.

Phân lớp giúp đặt mỗi trách nhiệm ở một nơi có hợp đồng rõ ràng. Giao diện có thể thay đổi mà không làm thay đổi quy trình phía sau; API có thể được dùng bởi nhiều loại client; bộ điều phối quản lý trạng thái của công việc dài; adapter cung cấp tài nguyên cô lập khác biệt giữa các nhà cung cấp. Ranh giới này cũng giúp nhóm nền tảng phân quyền sở hữu và xử lý sự cố theo từng phần.

## Bức tranh kiến trúc tổng thể

Sơ đồ dưới đây thể hiện các lớp logic và một số năng lực dùng chung. Trong một triển khai thực tế, chúng có thể nằm trong một ứng dụng hoặc được tách thành nhiều dịch vụ; điều quan trọng là trách nhiệm và hợp đồng giữa chúng phải rõ ràng.

```mermaid
flowchart TB
    DEV["Lập trình viên"] --> UI["Lớp giao diện<br/>Portal · CLI · IDE"]
    UI --> API["Lớp API<br/>Hợp đồng · Xác thực · Kiểm tra"]
    API --> IAM["Danh tính và chính sách"]
    API --> JOB["Kho yêu cầu và trạng thái job"]
    API --> ORCH["Lớp điều phối công việc<br/>Workflow / State machine"]
    ORCH <--> CAT["Service catalog"]
    ORCH --> TPL["Template và cấu hình chuẩn"]
    ORCH --> PROV["Lớp cung cấp tài nguyên<br/>Adapter / Controller / IaC"]
    PROV --> TARGET["Cloud · Kubernetes · CI/CD<br/>Registry · Database · DNS"]
    TARGET --> PROV
    ORCH --> OBS["Audit · Log · Metric · Event"]
    API --> OBS
    JOB --> UI
```

Luồng chính đi từ trên xuống: người dùng khởi tạo yêu cầu qua một giao diện, API tiếp nhận yêu cầu, bộ điều phối thực thi quy trình và lớp cung cấp tài nguyên tác động lên hệ thống đích. Trạng thái job, sự kiện và dữ liệu catalog giúp giao diện hiển thị tiến độ cũng như kết quả. Danh tính, chính sách và quan sát hệ thống là các năng lực xuyên suốt, không nên chỉ được triển khai ở một màn hình.

## 1. Lớp giao diện: nơi lập trình viên sử dụng nền tảng

Lớp giao diện là điểm tiếp xúc giữa lập trình viên và IDP. Nó có thể gồm:

- **Developer portal:** nơi khám phá service catalog, xem tài liệu, chọn template, khai báo tham số và theo dõi yêu cầu.
- **CLI:** hỗ trợ thao tác nhanh trong terminal và tích hợp vào script hoặc quy trình phát triển.
- **Plugin IDE:** đưa các hành động thường dùng vào môi trường viết mã, chẳng hạn tạo dịch vụ từ template hoặc mở trang theo dõi deployment.
- **Tài liệu và hướng dẫn:** giải thích đường đi chuẩn, điều kiện sử dụng và cách xử lý lỗi thường gặp.

Các giao diện này nên dùng chung hợp đồng API và mô hình quyền. Một thao tác tạo dịch vụ qua portal cần có ý nghĩa tương đương thao tác tạo dịch vụ qua CLI. Nếu mỗi client tự diễn giải chính sách hoặc tự quyết định cách cấp tài nguyên, kết quả sẽ khác nhau và khó kiểm soát.

Giao diện có trách nhiệm thu thập đầu vào, trình bày lựa chọn hợp lệ, kiểm tra định dạng cơ bản để cải thiện trải nghiệm và hiển thị trạng thái. Nó có thể ẩn các chi tiết hạ tầng không cần thiết, nhưng phải cho người dùng biết những thông tin ảnh hưởng đến quyết định như owner, môi trường, chi phí dự kiến, thời gian xử lý hoặc yêu cầu phê duyệt.

Giao diện không nên giữ credential có quyền quản trị hạ tầng hoặc tự gọi API của cloud và cluster. Những thao tác đó cần đi qua lớp API được bảo vệ. Cách tổ chức này giúp áp dụng cùng một chính sách khi yêu cầu đến từ portal, CLI, plugin IDE hay một hệ thống tự động.

## 2. Lớp API: hợp đồng self-service ổn định

Lớp API là cổng vào có kiểm soát của nền tảng. Nó cung cấp các thao tác theo khái niệm mà lập trình viên hiểu, ví dụ `service`, `environment`, `deployment`, `resource` hoặc `job`, thay vì buộc client phải biết từng lệnh riêng của nhà cung cấp hạ tầng.

Một API self-service thường thực hiện các trách nhiệm sau:

1. **Xác thực danh tính:** xác định người gọi là ai thông qua cơ chế đăng nhập hoặc token của tổ chức.
2. **Ủy quyền:** kiểm tra người gọi có quyền thực hiện hành động trên team, service hoặc môi trường được chọn hay không.
3. **Kiểm tra dữ liệu:** xác nhận tên, định dạng, phiên bản template và các tham số bắt buộc.
4. **Đánh giá chính sách:** kiểm tra quota, môi trường được phép, vùng triển khai, loại tài nguyên và các ràng buộc bảo vệ.
5. **Tạo yêu cầu có thể truy vết:** ghi nhận người yêu cầu, thời điểm, tham số đã chuẩn hóa và mã tương quan.
6. **Chuyển giao công việc:** gọi bộ điều phối hoặc phát sự kiện để workflow bắt đầu.

API nên phân biệt lỗi có thể trả ngay với công việc cần xử lý lâu. Lỗi xác thực, thiếu tham số hoặc vi phạm chính sách có thể được trả đồng bộ. Việc tạo repository, cấp database hay triển khai workload thường mất nhiều thời gian; API nên trả mã job và cung cấp endpoint hoặc event để client theo dõi.

Ví dụ dưới đây minh họa một hợp đồng API, không phải endpoint bắt buộc của mọi IDP:

```http
POST /v1/services
Authorization: Bearer <access-token>
Idempotency-Key: create-orders-api-2026-001
Content-Type: application/json

{
  "name": "orders-api",
  "owner": "team-commerce",
  "templateRef": "service-api-node@3.2.0",
  "environment": "development",
  "parameters": {
    "runtime": "nodejs",
    "database": "postgres"
  }
}
```

Nếu yêu cầu hợp lệ và được tiếp nhận, API có thể trả `202 Accepted` cùng thông tin theo dõi:

```json
{
  "requestId": "req-8f31",
  "jobId": "job-51ac",
  "status": "queued",
  "statusUrl": "/v1/jobs/job-51ac"
}
```

Client dùng `statusUrl` để lấy tiến độ. Header `Idempotency-Key` giúp API nhận ra lần gửi lại của cùng một yêu cầu, tránh tạo hai dịch vụ khi client bị timeout rồi thử lại. API cần lưu hoặc truyền mã tương quan xuyên suốt workflow để log và sự kiện ở các lớp có thể liên kết với nhau.

Hợp đồng API cần được version hóa và tài liệu hóa. Khi thay đổi schema, tên trạng thái hoặc quy tắc xác thực, nhóm nền tảng phải xem xét ảnh hưởng đến portal, CLI, plugin IDE và các hệ thống tích hợp. API ổn định giúp các client phát triển độc lập với cách nền tảng triển khai bên dưới.

## 3. Lớp điều phối công việc: quản lý quy trình nhiều bước

Lớp điều phối nhận yêu cầu đã được API chấp nhận và quản lý toàn bộ vòng đời xử lý. Một workflow có thể gồm nhiều bước tuần tự, song song hoặc phụ thuộc lẫn nhau. Ví dụ, nền tảng có thể tạo repository và namespace song song, sau đó cấu hình pipeline khi cả hai bước hoàn tất.

Bộ điều phối thường chịu trách nhiệm:

- Chọn workflow phù hợp với loại yêu cầu, template và môi trường.
- Lưu trạng thái hiện tại, dữ liệu đầu vào đã chuẩn hóa và kết quả của từng bước.
- Quản lý thứ tự thực hiện, điều kiện phụ thuộc và các điểm cần phê duyệt.
- Retry những bước có thể thử lại khi gặp lỗi tạm thời, với giới hạn và khoảng chờ phù hợp.
- Thực hiện hành động bù trừ hoặc đánh dấu cần can thiệp khi một quy trình chỉ hoàn thành một phần.
- Phát sự kiện tiến độ và kết quả để API, giao diện và hệ thống quan sát sử dụng.

Với công việc kéo dài, trạng thái workflow phải được lưu bền vững. Nếu tiến trình điều phối khởi động lại, nó cần khôi phục được công việc đang chạy mà không tạo trùng tài nguyên. Vì vậy, mỗi bước nên có định danh ổn định, kết quả được ghi nhận và cách xử lý khi nhận lại cùng một lệnh.

Một workflow minh họa cho việc tạo dịch vụ có thể là:

1. Kiểm tra lại quyền, quota và các điều kiện của template tại thời điểm thực thi.
2. Kết xuất cấu trúc repository từ template đã chọn.
3. Tạo repository và cấu hình quyền truy cập cho nhóm sở hữu.
4. Yêu cầu lớp cung cấp tài nguyên tạo namespace hoặc môi trường chạy.
5. Cấu hình pipeline, registry và các tham chiếu secret cần thiết.
6. Kiểm tra kết quả, đăng ký metadata vào service catalog và đánh dấu job hoàn tất.

Không phải workflow nào cũng cần mọi bước trên. Điều phối viên chọn các bước dựa trên loại dịch vụ và template. Các bước có thể yêu cầu phê duyệt hoặc chờ một hệ thống bên ngoài phản hồi. Trong thời gian đó, job nên có trạng thái rõ ràng để người dùng hiểu yêu cầu đang chờ điều gì.

Các trạng thái ví dụ gồm `queued`, `running`, `waiting_approval`, `succeeded`, `failed` và `cancelled`. Tên trạng thái cụ thể tùy hợp đồng của nền tảng; điều quan trọng là ý nghĩa chuyển trạng thái phải nhất quán. Một job đã `succeeded` cần có kết quả đủ để người dùng tiếp tục, chẳng hạn repository URL, môi trường được tạo và liên kết đến tài liệu vận hành.

### Retry, idempotency và hành động bù trừ

Không phải lỗi nào cũng có cùng cách xử lý. Lỗi mạng tạm thời có thể retry; lỗi quyền hoặc tham số không hợp lệ cần dừng và trả thông tin có thể hành động; lỗi do quota có thể chờ người quản trị thay đổi cấu hình. Retry vô hạn có thể làm cạn tài nguyên hoặc che giấu sự cố, nên mỗi bước cần giới hạn số lần thử, backoff và phân loại lỗi.

Một bước idempotent có thể được thực hiện lại mà không làm phát sinh thêm tác dụng ngoài mong muốn. Ví dụ, thao tác “đảm bảo namespace tồn tại với cấu hình X” an toàn hơn thao tác “tạo namespace mới” mỗi lần chạy. Với hệ thống không hỗ trợ idempotency, adapter cần kiểm tra tài nguyên hiện có hoặc lưu mã thao tác để nhận biết yêu cầu đã được thực hiện.

Khi một workflow thất bại giữa chừng, không phải lúc nào cũng có thể hoàn tác mọi thay đổi. Tạo repository có thể không cần xóa khi bước cấp database lỗi; thay vào đó, nền tảng có thể giữ repository, ghi nhận trạng thái chưa hoàn tất và cho phép tiếp tục. Với tài nguyên tạm thời hoặc nhạy cảm về chi phí, workflow có thể cần hành động bù trừ như thu hồi tài nguyên đã cấp. Quyết định này phải được thiết kế theo từng loại tài nguyên và có audit trail.

## 4. Lớp cung cấp tài nguyên: kết nối với hệ thống thực thi

Lớp cung cấp tài nguyên biến yêu cầu ở mức khái niệm thành thao tác cụ thể trên các hệ thống phía sau. Các đích thường gặp gồm cloud account/project, Kubernetes cluster, hệ thống CI/CD, source control, container registry, database, DNS, secret manager và nền tảng quan sát.

Lớp này có thể sử dụng:

- **Infrastructure as Code (IaC):** tạo và quản lý hạ tầng bằng cấu hình có phiên bản.
- **Controller hoặc operator:** liên tục đối chiếu trạng thái thực tế với trạng thái mong muốn trong môi trường như Kubernetes.
- **Adapter hoặc provider:** chuyển một thao tác chuẩn của IDP thành lời gọi phù hợp với API của từng hệ thống.
- **Pipeline tự động:** thực hiện các bước cấu hình hoặc triển khai đã được chuẩn hóa.

Adapter tạo ranh giới giữa workflow và chi tiết nhà cung cấp. Chẳng hạn, workflow yêu cầu “cấp database PostgreSQL cho service A ở môi trường development”; adapter quyết định cần gọi dịch vụ nào, chọn cấu hình mặc định nào và trả lại endpoint hoặc resource identifier. Workflow không cần chứa logic riêng cho từng cloud provider.

Để abstraction hữu ích, hợp đồng adapter phải mô tả rõ đầu vào, đầu ra, lỗi và khả năng hỗ trợ. Không nên giả định mọi nhà cung cấp có tính năng giống nhau. Nếu một provider không hỗ trợ một thuộc tính, adapter cần trả lỗi có cấu trúc hoặc công bố capability tương ứng thay vì âm thầm bỏ qua cấu hình.

Một mô hình phổ biến là khai báo **trạng thái mong muốn** rồi để controller liên tục đối chiếu với **trạng thái thực tế**. Nếu namespace bị xóa ngoài dự kiến hoặc cấu hình drift, controller có thể phát hiện và đưa tài nguyên về trạng thái đã khai báo, tùy chính sách. Cách tiếp cận này hữu ích cho các tài nguyên cần duy trì lâu dài. Với thao tác một lần như tạo repository, workflow có thể dùng job và kết quả thực thi thay vì vòng reconcile liên tục.

Credential có quyền truy cập cloud hoặc cluster phải được quản lý ở lớp thực thi an toàn, thông qua workload identity, service account hoặc secret manager phù hợp. Không đưa secret thô vào template, log, catalog hay phản hồi API. API và workflow chỉ nên truyền tham chiếu đến secret hoặc định danh cần thiết, theo quyền tối thiểu.

## Các năng lực xuyên suốt bốn lớp

Bốn lớp chính không tự tạo nên một IDP hoàn chỉnh. Một số năng lực phải hỗ trợ nhiều lớp và được quản lý thống nhất.

### Service catalog và metadata

Service catalog là nguồn thông tin về các thành phần và dịch vụ do tổ chức quản lý. Metadata có thể gồm tên, mô tả, owner, vòng đời, repository, phụ thuộc, môi trường, liên kết tài liệu và trạng thái vận hành. Giao diện dùng catalog để khám phá dịch vụ; API dùng metadata để kiểm tra quyền và liên kết yêu cầu; workflow cập nhật catalog sau khi tạo hoặc thay đổi dịch vụ.

Catalog cần có quy tắc về quyền sở hữu và độ mới của dữ liệu. Nếu một service được tạo thành công nhưng không được đăng ký, người dùng và đội vận hành có thể không tìm thấy nó. Ngược lại, metadata lỗi thời có thể dẫn đến quyết định sai về owner hoặc trạng thái của dịch vụ.

### Template và đường đi chuẩn

Template đóng gói cấu trúc ban đầu và các lựa chọn đã được nền tảng kiểm chứng, chẳng hạn cấu trúc repository, cấu hình build, kiểm thử, container, pipeline và tài liệu. Template giúp người dùng bắt đầu nhanh và tạo ra các dịch vụ có cách vận hành tương đồng.

Template cần có phiên bản, owner, mô tả tham số, giá trị mặc định và quy tắc tương thích. Workflow phải ghi nhận phiên bản template đã dùng để có thể giải thích hoặc tái tạo kết quả. Thay đổi template mới không nên làm thay đổi hồi tố những dịch vụ đã được tạo trước đó nếu không có một quy trình nâng cấp rõ ràng.

### Danh tính, chính sách và audit

Chính sách cần được thực thi ở phía server và lớp thực thi. Việc ẩn một nút trên portal không đủ để ngăn người dùng gọi API trực tiếp. Các quy tắc quan trọng gồm quyền theo team và môi trường, quota, vùng lưu trữ, loại máy, network boundary, yêu cầu phê duyệt và quy tắc xử lý dữ liệu.

Audit log nên ghi lại ai đã yêu cầu hành động gì, trên tài nguyên nào, khi nào, kết quả ra sao và mã job liên quan. Log cần tránh chứa secret hoặc dữ liệu nhạy cảm. Khi một workflow chạy bằng danh tính dịch vụ, hệ thống vẫn cần giữ được liên kết tới người hoặc hệ thống đã khởi tạo yêu cầu.

### Quan sát và phản hồi

Nền tảng cần đo cả sức khỏe kỹ thuật lẫn trải nghiệm lập trình viên. Một số chỉ số hữu ích gồm:

| Nhóm đo lường | Ví dụ | Ý nghĩa |
|---|---|---|
| Trải nghiệm self-service | Tỷ lệ yêu cầu hoàn tất không cần can thiệp thủ công | Cho biết đường đi chuẩn có thực sự tự phục vụ được hay không |
| Thời gian cung cấp | Trung vị thời gian từ lúc gửi yêu cầu đến khi sẵn sàng | Cho biết người dùng phải chờ bao lâu |
| Độ tin cậy | Tỷ lệ job lỗi, retry, timeout và job tồn đọng | Cho biết workflow và tích hợp có ổn định không |
| Hiệu năng API | Độ trễ xác thực, kiểm tra và tiếp nhận yêu cầu | Giúp phân biệt thời gian phản hồi API với thời gian thực thi workflow |
| Chất lượng catalog | Tỷ lệ service có owner và metadata hợp lệ | Cho biết dữ liệu nền tảng có đáng tin cậy không |

Nên tách thời gian API tiếp nhận khỏi thời gian workflow hoàn thành. Một API trả `202 Accepted` trong vài trăm mili giây vẫn có thể đi cùng một workflow mất nhiều phút. Hai phép đo này giúp xác định đúng nơi cần cải thiện.

## Theo dõi một yêu cầu qua các lớp

Khi cần điều tra một yêu cầu bị treo, người vận hành nên có thể lần theo một mã tương quan từ giao diện đến API, workflow và adapter. Mỗi lớp cần ghi nhận các mốc có ý nghĩa: yêu cầu được tiếp nhận, chính sách được đánh giá, job bắt đầu, từng bước hoàn tất, tài nguyên được xác nhận và kết quả được trả về.

Ví dụ, nếu giao diện hiển thị `running` quá lâu, mã job có thể cho biết workflow đang chờ provider tạo database hay đang retry vì lỗi mạng. Nếu adapter báo thành công nhưng catalog chưa cập nhật, lỗi nằm ở bước đồng bộ metadata hoặc bước hoàn tất workflow. Cách quan sát xuyên suốt giúp nhóm nền tảng xử lý theo bằng chứng thay vì phỏng đoán.

Các sự kiện nên có schema ổn định và chứa định danh cần thiết như `requestId`, `jobId`, `serviceId`, `stepId` và `correlationId`. Log kỹ thuật, audit log và metric phục vụ mục đích khác nhau; cần liên kết được chúng nhưng không nhất thiết gộp vào một kho dữ liệu duy nhất.

## Lựa chọn cách triển khai các lớp

Phân lớp là cách phân chia trách nhiệm logic, không bắt buộc mỗi lớp phải là một microservice. Một nhóm nhỏ có thể bắt đầu bằng một ứng dụng modular monolith với module API, workflow và adapter được tách rõ trong mã nguồn. Cách này giảm chi phí vận hành ban đầu và vẫn giữ được ranh giới để kiểm thử.

Khi nhu cầu tăng, một số phần có thể được tách riêng vì có yêu cầu mở rộng, độ tin cậy hoặc quyền sở hữu khác nhau. Ví dụ, worker điều phối có thể mở rộng độc lập với API; adapter cho một provider có thể do nhóm hạ tầng quản lý; portal có thể triển khai theo nhịp riêng. Việc tách dịch vụ làm tăng yêu cầu về giao tiếp mạng, xác thực giữa dịch vụ, tracing và vận hành, nên cần có lý do rõ ràng.

Khi thiết kế, hãy ưu tiên các quyết định sau:

- Dùng một hợp đồng API nhất quán cho portal, CLI, plugin IDE và tích hợp tự động.
- Xử lý xác thực, phân quyền, quota và chính sách ở phía server.
- Dùng job bền vững cho tác vụ dài và công bố trạng thái có ý nghĩa.
- Thiết kế workflow và adapter theo hướng idempotent, có giới hạn retry và cách phục hồi.
- Quản lý template, workflow và API bằng phiên bản để có thể truy vết thay đổi.
- Giữ credential ở hệ thống quản lý bí mật và áp dụng quyền tối thiểu.
- Đo thời gian, tỷ lệ thành công và mức độ cần can thiệp thủ công của từng đường đi chuẩn.

## Những lỗi kiến trúc thường gặp

| Lỗi | Hệ quả | Hướng xử lý |
|---|---|---|
| Mỗi giao diện tự gọi API hạ tầng | Logic và quyền bị phân tán; các client cho kết quả khác nhau | Đưa thao tác qua API self-service chung |
| API giữ request mở trong toàn bộ quá trình cấp tài nguyên | Dễ timeout và khó phục hồi khi tiến trình bị dừng | Trả mã job, lưu trạng thái và xử lý bất đồng bộ |
| Workflow không lưu trạng thái bền vững | Khó tiếp tục sau khi worker khởi động lại | Lưu trạng thái từng bước và kết quả thực thi |
| Retry thao tác tạo tài nguyên mà không kiểm tra trùng lặp | Có thể tạo nhiều tài nguyên và tăng chi phí | Dùng idempotency key và thao tác idempotent |
| Chính sách chỉ được kiểm tra ở giao diện | Có thể bị bỏ qua khi gọi API trực tiếp | Thực thi chính sách ở server và lớp thực thi |
| Workflow phụ thuộc trực tiếp vào API của một provider | Khó thay đổi hoặc bổ sung hệ thống hạ tầng | Đặt adapter với hợp đồng và capability rõ ràng |
| Tạo tài nguyên nhưng quên cập nhật catalog | Dịch vụ khó được khám phá và quản lý | Đưa cập nhật metadata vào workflow hoàn tất |

## Câu hỏi kiểm tra kiến trúc

Khi đánh giá một thiết kế IDP, có thể dùng các câu hỏi sau để kiểm tra ranh giới giữa các lớp:

1. Portal, CLI và plugin IDE có dùng cùng một hợp đồng API và cùng mô hình quyền không?
2. API có phân biệt lỗi tiếp nhận tức thời với lỗi xảy ra trong workflow không?
3. Người dùng có thể theo dõi job sau khi đóng trình duyệt hoặc mất kết nối không?
4. Workflow có thể tiếp tục an toàn sau khi worker khởi động lại hoặc provider phản hồi chậm không?
5. Adapter có mô tả rõ capability, đầu vào, đầu ra và lỗi của từng hệ thống đích không?
6. Chính sách, audit và secret có được áp dụng xuyên suốt cả yêu cầu thủ công lẫn tự động không?
7. Nhóm nền tảng có đo được thời gian cung cấp, tỷ lệ hoàn tất self-service và số lần cần can thiệp thủ công không?

Khi trả lời được các câu hỏi này, nhóm nền tảng có thể xác định lớp nào đang chịu trách nhiệm cho từng hành vi, nơi cần bổ sung khả năng phục hồi và cách cải thiện đường đi chuẩn. Kiến trúc tốt giúp lập trình viên hoàn thành công việc qua một trải nghiệm nhất quán, trong khi nền tảng vẫn kiểm soát được quyền truy cập, tài nguyên, trạng thái và chất lượng vận hành.
