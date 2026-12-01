# Ranh giới giữa nền tảng dùng chung và logic nghiệp vụ của ứng dụng

Một Internal Developer Platform (IDP) giúp các nhóm phát triển tạo dịch vụ, cấp tài nguyên và đưa phần mềm đến môi trường chạy thông qua những lộ trình chuẩn. Để nền tảng thực sự hữu ích, tổ chức cần xác định rõ phần việc nào nên được cung cấp như năng lực dùng chung và phần việc nào phải thuộc về ứng dụng. Ranh giới này ảnh hưởng trực tiếp đến tốc độ phát triển, quyền tự chủ của nhóm, khả năng tái sử dụng và trách nhiệm vận hành.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, nền tảng được thiết kế như một sản phẩm nội bộ phục vụ lập trình viên. Nền tảng cung cấp các cơ chế và quy trình nhất quán để tạo, triển khai, bảo vệ và quan sát dịch vụ. Ứng dụng vẫn chịu trách nhiệm giải quyết bài toán nghiệp vụ của mình. Platform team xây dựng con đường để nhóm ứng dụng đi nhanh và an toàn; nhóm ứng dụng quyết định phần mềm của họ phải làm gì để tạo ra giá trị cho khách hàng và tổ chức.

## 1. Hai lớp trách nhiệm khác nhau

Có thể hình dung hệ thống gồm hai lớp có liên hệ chặt chẽ:

- **Nền tảng dùng chung (platform):** cung cấp năng lực kỹ thuật và quy trình được nhiều nhóm sử dụng, chẳng hạn service catalog, template khởi tạo, self-service API, môi trường chạy, pipeline triển khai, quản lý secret, identity, logging, metrics, tracing và các guardrail.
- **Ứng dụng (application):** hiện thực hóa năng lực nghiệp vụ cụ thể, chẳng hạn tính giá đơn hàng, kiểm tra điều kiện tín dụng, xử lý thanh toán, quản lý tồn kho hoặc gửi thông báo theo quy tắc của sản phẩm.

Platform hướng đến người dùng nội bộ là các nhóm phát triển. Application hướng đến người dùng và hệ thống tiêu thụ chức năng của sản phẩm. Một nền tảng tốt giúp lập trình viên tập trung vào logic tạo khác biệt cho sản phẩm, trong khi các công việc kỹ thuật lặp lại được thực hiện theo cách nhất quán.

Sự phân chia này không có nghĩa platform chỉ làm hạ tầng còn application chỉ viết code nghiệp vụ. Nền tảng có thể cung cấp thư viện, API, công cụ phát triển và chính sách ở nhiều lớp. Ứng dụng cũng phải cấu hình hạ tầng, bảo mật, khả năng quan sát và độ tin cậy phù hợp với đặc điểm nghiệp vụ. Điểm quyết định là **ai sở hữu mục tiêu, hành vi và kết quả cuối cùng của một năng lực**.

Ví dụ, nền tảng có thể cung cấp cơ chế tạo database, sao lưu, mã hóa và theo dõi dung lượng. Nhóm ứng dụng quyết định dữ liệu đơn hàng gồm những thực thể nào, quy tắc nhất quán ra sao và khi nào một đơn hàng được xem là hoàn tất. Platform quản lý cách cấp và vận hành năng lực database; ứng dụng quản lý ý nghĩa nghiệp vụ của dữ liệu.

## 2. Nền tảng nên sở hữu những gì?

Một năng lực phù hợp để đưa vào platform thường có một số đặc điểm: nhiều nhóm cần dùng; cách thực hiện có thể chuẩn hóa; việc tự xây dựng riêng ở từng nhóm gây lặp lại hoặc rủi ro; và có thể cung cấp qua một giao diện hoặc hợp đồng ổn định.

Các năng lực phổ biến gồm:

### 2.1. Khởi tạo và khám phá dịch vụ

Nền tảng cung cấp template để tạo cấu trúc repository, cấu hình build, kiểm tra chất lượng, khai báo metadata và tài liệu ban đầu. Service catalog giúp tìm kiếm dịch vụ, nhóm sở hữu, repository, quan hệ và trạng thái vòng đời.

Platform team chịu trách nhiệm về chất lượng template, schema catalog, quy trình xác thực metadata và trải nghiệm khám phá. Nhóm ứng dụng điền thông tin mô tả, chọn owner, xác định domain, khai báo API và duy trì các quan hệ thuộc phạm vi service của mình.

### 2.2. Cấp phát tài nguyên và môi trường

Nền tảng cung cấp các API hoặc workflow để yêu cầu namespace, database, queue, object storage, tài khoản dịch vụ, môi trường kiểm thử hoặc tài nguyên tính toán. Các workflow có thể áp dụng quota, naming convention, tagging, mã hóa và chính sách chi phí.

Nhóm ứng dụng chọn loại tài nguyên phù hợp với tải và yêu cầu nghiệp vụ, cung cấp cấu hình cần thiết, quản lý schema và sử dụng tài nguyên đúng mục đích. Nền tảng chịu trách nhiệm về cơ chế cấp phát, vòng đời kỹ thuật, giới hạn và các tiêu chuẩn dùng chung.

### 2.3. Build, kiểm thử và triển khai

Platform cung cấp pipeline mẫu, runner, artifact repository, cơ chế ký artifact, triển khai theo môi trường, quản lý cấu hình và các bước kiểm tra bảo mật. Nhờ vậy, nhóm ứng dụng không phải tự ghép một quy trình phân phối từ đầu.

Nhóm ứng dụng vẫn sở hữu mã nguồn, kiểm thử hành vi nghiệp vụ, tiêu chí chấp nhận, cấu hình riêng của dịch vụ và quyết định phát hành phù hợp với rủi ro sản phẩm. Pipeline chung có thể định nghĩa các bước bắt buộc; ứng dụng bổ sung kiểm thử và điều kiện chuyên biệt.

### 2.4. Identity, secret và chính sách bảo vệ

Nền tảng cung cấp tích hợp identity, xác thực workload, phân phối secret, chứng thư, mã hóa, kiểm tra dependency và guardrail bảo mật. Platform cũng có thể đưa ra mặc định an toàn và chặn cấu hình vi phạm chính sách tổ chức.

Ứng dụng xác định ai hoặc thành phần nào cần thực hiện hành động nghiệp vụ nào, dữ liệu nào cần được bảo vệ và quyền nào là cần thiết. Platform cung cấp cơ chế thực thi; application khai báo nhu cầu và áp dụng quyền đó đúng ngữ cảnh. Quyền truy cập tối thiểu cần được thể hiện ở cả hai lớp.

### 2.5. Quan sát và vận hành nền tảng

Platform cung cấp chuẩn tích hợp log, metrics, tracing, dashboard mẫu, cảnh báo kỹ thuật, thu thập telemetry và công cụ chẩn đoán. Nền tảng cũng có thể tạo liên kết từ service catalog đến dashboard, runbook và quy trình hỗ trợ.

Ứng dụng phát ra telemetry có ý nghĩa, đặt tên chỉ số theo ngữ cảnh nghiệp vụ, xác định ngưỡng cảnh báo phù hợp và duy trì runbook xử lý lỗi của service. Ví dụ, nền tảng có thể thu thập thời gian phản hồi HTTP; ứng dụng cần bổ sung số đơn hàng được xử lý, tỷ lệ thanh toán thành công hoặc số giao dịch bị từ chối theo quy tắc nghiệp vụ.

## 3. Ứng dụng phải sở hữu những gì?

Logic nghiệp vụ mô tả cách sản phẩm thực hiện mục tiêu của mình. Nó gắn với domain, quy tắc của tổ chức, hợp đồng với khách hàng và quyết định sản phẩm. Do đó, nhóm phát triển ứng dụng cần sở hữu các phần sau:

- **Quy tắc nghiệp vụ:** giá, chiết khấu, điều kiện đủ tư cách, trạng thái đơn hàng, hạn mức, quy trình phê duyệt và các quyết định thuộc domain.
- **Mô hình dữ liệu nghiệp vụ:** thực thể, quan hệ, bất biến dữ liệu, cách chuyển trạng thái và ý nghĩa của từng trường.
- **Hợp đồng chức năng:** API hoặc event mà sản phẩm cung cấp cho khách hàng và hệ thống khác, bao gồm ngữ nghĩa, tương thích và cách xử lý lỗi.
- **Trải nghiệm sản phẩm:** giao diện khách hàng, thông báo, luồng tương tác và các quyết định ảnh hưởng trực tiếp đến người dùng cuối.
- **Kiểm thử nghiệp vụ:** unit test, integration test, contract test và acceptance test chứng minh hành vi đáp ứng yêu cầu.
- **Mức dịch vụ của ứng dụng:** SLO, ngân sách lỗi, mục tiêu phục hồi và ưu tiên xử lý dựa trên tác động nghiệp vụ.
- **Dữ liệu và tuân thủ theo domain:** phân loại dữ liệu, thời hạn lưu trữ, quyền truy cập nghiệp vụ và quy trình xử lý dữ liệu theo quy định áp dụng.

Platform có thể cung cấp framework hoặc cơ chế để triển khai các trách nhiệm này. Tuy nhiên, nó không thể tự quyết định thay nhóm ứng dụng rằng một giao dịch có hợp lệ hay không, một khách hàng có được hưởng ưu đãi hay không hoặc dữ liệu nào biểu thị trạng thái nghiệp vụ đã hoàn tất.

Ví dụ, platform có thể cung cấp một thư viện gửi email và dịch vụ queue. Ứng dụng quyết định khi nào gửi email xác nhận, nội dung nào phù hợp, người nhận nào được phép nhận và cách xử lý khi một thông báo nghiệp vụ không thể gửi.

## 4. Bảng phân định trách nhiệm theo năng lực

Ranh giới rõ hơn khi xem từng năng lực qua hai câu hỏi: platform cung cấp cơ chế nào và ứng dụng quyết định hành vi nào?

| Năng lực | Platform sở hữu | Application sở hữu |
|---|---|---|
| Service catalog | Schema, API, giao diện tìm kiếm, kiểm tra metadata | Mô tả service, owner, domain, API và dependency của service |
| Template | Cấu trúc khởi tạo, công cụ và mặc định kỹ thuật | Lựa chọn template, mã nguồn và chức năng sản phẩm |
| Compute/runtime | Cluster, scheduler, runtime, quota, baseline cấu hình | Sizing, cấu hình workload và hành vi khi quá tải |
| Database | Cấp phát, backup, encryption, giám sát hạ tầng | Schema, transaction, retention nghiệp vụ và tính đúng đắn dữ liệu |
| API gateway | Gateway, TLS, routing, rate limit cơ sở | Hợp đồng API, xác thực quyền nghiệp vụ và ngữ nghĩa lỗi |
| Identity | Tích hợp identity, workload identity, secret broker | Vai trò nghiệp vụ, authorization theo tài nguyên và hành động |
| CI/CD | Pipeline chuẩn, runner, artifact, kiểm tra bắt buộc | Build logic riêng, test nghiệp vụ, điều kiện phát hành |
| Observability | Thu thập telemetry, nền tảng dashboard và alerting | Chỉ số nghiệp vụ, ngưỡng cảnh báo và runbook của ứng dụng |
| Reliability | Cơ chế triển khai an toàn, health check, autoscaling | SLO của service, degradation behavior và ưu tiên phục hồi |
| Cost management | Showback/chargeback, quota và báo cáo dùng tài nguyên | Dự báo nhu cầu, lựa chọn cấu hình và tối ưu chi phí của workload |

Bảng này là điểm xuất phát. Một tổ chức có thể phân chia khác nhau tùy quy mô, mức độ tập trung và năng lực của các nhóm. Điều quan trọng là mỗi phần có một chủ sở hữu chịu trách nhiệm và có hợp đồng rõ ràng giữa hai phía.

## 5. Những vùng giao nhau cần phối hợp

Một số chủ đề không thể giao hoàn toàn cho một phía. Platform và application cùng tham gia, nhưng chịu trách nhiệm ở các lớp khác nhau.

### 5.1. Bảo mật

Platform định nghĩa baseline như xác thực workload, mã hóa, quét image, quản lý secret, network policy và kiểm soát quyền. Ứng dụng xác định dữ liệu và thao tác nghiệp vụ cần bảo vệ, kiểm tra quyền của người dùng và xử lý các tình huống lạm dụng.

Ví dụ, platform cung cấp cơ chế workload identity và policy để service gọi một API nội bộ. Ứng dụng vẫn phải xác minh người dùng có quyền xem một đơn hàng cụ thể hay không. Xác thực service-to-service không thay thế authorization theo nghiệp vụ.

### 5.2. Khả năng quan sát

Platform định nghĩa cách phát telemetry, chuẩn nhãn, nơi lưu trữ, truy vấn và cảnh báo kỹ thuật. Ứng dụng bổ sung ngữ cảnh nghiệp vụ, trace qua các bước xử lý và liên kết lỗi kỹ thuật với kết quả sản phẩm.

Một HTTP request có thể trả về mã 200 nhưng nghiệp vụ vẫn thất bại, ví dụ hệ thống nhận yêu cầu thanh toán nhưng từ chối giao dịch theo quy tắc. Nếu chỉ nhìn metric HTTP, nhóm vận hành sẽ không thấy đầy đủ chất lượng dịch vụ.

### 5.3. Độ tin cậy và phục hồi

Platform cung cấp cơ chế health check, autoscaling, rollout, rollback, backup, failover và chaos testing khi phù hợp. Ứng dụng xác định điều gì có thể tiếp tục khi dependency lỗi, thao tác nào có thể retry, cách tránh xử lý trùng và trạng thái nào cần được bảo toàn.

Một nền tảng có thể tự động khởi động lại process, nhưng không thể tự quyết định một lệnh thanh toán có an toàn để gửi lại hay không. Quy tắc idempotency và tính nhất quán của giao dịch thuộc logic ứng dụng.

### 5.4. Chi phí và năng lực

Platform cung cấp quota, dữ liệu sử dụng, cảnh báo ngân sách, nhóm tài nguyên được phê duyệt và cơ chế phân bổ chi phí. Nhóm ứng dụng dự báo tải, chọn cấu hình, tối ưu truy vấn và quyết định mức chi phí phù hợp với giá trị nghiệp vụ.

Platform có thể phát hiện một workload sử dụng CPU cao bất thường. Nhóm ứng dụng cần xác định nguyên nhân đến từ thuật toán, truy vấn, lưu lượng tăng hay một hành vi nghiệp vụ mới.

### 5.5. Quản lý dữ liệu

Platform cung cấp dịch vụ database, queue, object storage, mã hóa, backup, khôi phục và công cụ quan sát. Application sở hữu mô hình domain, phân quyền dữ liệu, tính đúng đắn, quy tắc lưu trữ và vòng đời thông tin theo nghiệp vụ.

Nếu dữ liệu thuộc phạm vi tuân thủ đặc biệt, platform có thể cung cấp lựa chọn lưu trữ được phê duyệt và cơ chế thực thi. Nhóm ứng dụng cần phân loại dữ liệu đúng, chọn cấu hình tương ứng và đảm bảo luồng xử lý tuân thủ yêu cầu.

## 6. Ví dụ thực tế: xây dựng dịch vụ checkout

Giả sử một nhóm sản phẩm cần xây dựng dịch vụ checkout để tạo đơn hàng và phối hợp thanh toán. Nền tảng có thể cung cấp một template service, repository chuẩn, pipeline, namespace, secret integration, database được quản lý, queue, dashboard và bản ghi service catalog.

Nhóm checkout sử dụng những năng lực đó để phát triển phần việc riêng:

- Nhận yêu cầu đặt hàng và xác thực nội dung giỏ hàng.
- Tính giá, thuế, phí giao hàng và khuyến mại.
- Kiểm tra tồn kho và phối hợp với payment service.
- Quản lý trạng thái đơn hàng và bảo đảm thao tác không bị thực hiện lặp.
- Phát sự kiện khi đơn hàng được xác nhận hoặc bị hủy.
- Xác định các chỉ số như tỷ lệ checkout thành công, tỷ lệ thanh toán bị từ chối và thời gian hoàn tất đơn hàng.

Sơ đồ sau cho thấy cách hai lớp phối hợp:

~~~mermaid
flowchart TB
    subgraph APP["Application team: Checkout"]
        A1[Business rules and domain model]
        A2[Checkout API and event handling]
        A3[Business tests and application SLO]
    end

    subgraph PLATFORM["Platform team: Shared capabilities"]
        P1[Service template and catalog]
        P2[Self-service resource provisioning]
        P3[CI/CD and deployment workflow]
        P4[Identity, secrets and guardrails]
        P5[Logs, metrics, traces and dashboards]
        P6[Runtime, database and queue services]
    end

    A1 --> A2
    A2 --> A3
    P1 --> A2
    P2 --> P6
    P3 --> A2
    P4 --> A2
    P5 --> A3
    P6 --> A2
~~~

Trong ví dụ này, platform tạo ra con đường chuẩn để service được khởi tạo, cấp tài nguyên, kiểm tra và triển khai. Nhóm checkout quyết định hành vi nghiệp vụ và chịu trách nhiệm về kết quả checkout. Nếu payment provider gặp lỗi, platform có thể cung cấp telemetry và cơ chế retry ở mức hạ tầng; ứng dụng phải quyết định giao dịch nào được retry, khi nào cần chuyển trạng thái chờ và cách tránh trừ tiền hai lần.

Một cấu hình minh họa có thể thể hiện các năng lực nền tảng mà service yêu cầu và metadata mà nhóm ứng dụng chịu trách nhiệm:

~~~yaml
service:
  name: checkout-api
  owner: group:commerce
  domain: commerce
  description: Tạo đơn hàng và điều phối checkout

platform:
  template: backend-service
  runtime: standard-container
  resources:
    database: managed-postgres
    queue: managed-queue
  delivery:
    pipeline: standard-production
  security:
    workload_identity: enabled
    secret_integration: enabled
  observability:
    logs: enabled
    metrics: enabled
    tracing: enabled

application:
  api_contract: openapi/checkout.yaml
  business_tests: tests/checkout
  slo:
    availability: 99.9
    successful_checkout_rate: defined-by-team
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc của một sản phẩm cụ thể. Nó cho thấy sự khác nhau giữa việc chọn và cấu hình năng lực dùng chung với việc định nghĩa hợp đồng, kiểm thử và mục tiêu nghiệp vụ của service.

## 7. Cách quyết định một năng lực thuộc platform hay application

Khi xuất hiện một yêu cầu mới, không nên chỉ hỏi công nghệ đó nằm ở tầng nào. Một thư viện chạy trong ứng dụng vẫn có thể là năng lực platform nếu nhiều nhóm dùng chung và có cách hỗ trợ ổn định. Ngược lại, một thành phần hạ tầng chỉ phục vụ một quy tắc đặc thù có thể vẫn cần do nhóm ứng dụng sở hữu.

Có thể đánh giá theo các câu hỏi sau:

1. **Có bao nhiêu nhóm cần năng lực này?** Nếu nhiều nhóm gặp cùng một nhu cầu, khả năng chuẩn hóa thường cao.
2. **Phần nào có thể dùng chung mà không áp đặt domain?** Hãy tìm cơ chế chung, giữ các quyết định nghiệp vụ ở ứng dụng.
3. **Có thể mô tả bằng hợp đồng ổn định không?** Platform cần API, cấu hình hoặc workflow mà người dùng hiểu và có thể tự phục vụ.
4. **Ai là người dùng trực tiếp?** Nếu người dùng là lập trình viên đang tạo, triển khai hoặc vận hành service, năng lực có thể thuộc platform product.
5. **Ai chịu trách nhiệm về kết quả?** Nhóm quyết định hành vi và tiêu chí thành công cần sở hữu phần logic tương ứng.
6. **Chi phí vận hành và hỗ trợ nằm ở đâu?** Một năng lực dùng chung cần có đội ngũ, SLO, tài liệu và lộ trình phát triển rõ ràng.
7. **Mức độ khác biệt giữa các ứng dụng có lớn không?** Nếu quy tắc thay đổi theo domain, platform nên cung cấp extension point hoặc cơ chế cấu hình thay vì mã hóa các biến thể vào lõi.

Một quy tắc thực dụng là chuẩn hóa những phần lặp lại có ý nghĩa kỹ thuật và giữ lại quyền quyết định đối với hành vi sản phẩm. Platform nên cung cấp đường đi mặc định tốt, còn ứng dụng có thể mở rộng trong phạm vi được kiểm soát khi có yêu cầu hợp lệ.

## 8. Thiết kế hợp đồng giữa platform và application

Ranh giới chỉ có tác dụng khi hai bên hiểu cách sử dụng và trách nhiệm của nhau. Một năng lực platform nên có hợp đồng thể hiện:

- **Giao diện sử dụng:** API, CLI, portal, template hoặc cấu hình mà nhóm ứng dụng dùng để yêu cầu năng lực.
- **Đầu vào và đầu ra:** tham số được hỗ trợ, tài nguyên hoặc trạng thái được tạo ra, định dạng metadata và lỗi có thể gặp.
- **Mặc định và giới hạn:** quota, cấu hình chuẩn, vùng được phép, thời gian cung cấp và điều kiện sử dụng.
- **Chính sách:** kiểm tra bắt buộc, quyền truy cập, yêu cầu bảo mật và cách xin ngoại lệ.
- **Vận hành:** owner của năng lực, SLO, kênh hỗ trợ, thông báo thay đổi và quy trình xử lý sự cố.
- **Khả năng mở rộng:** điểm cấu hình, plugin hoặc cơ chế bổ sung hành vi mà không làm mất tính nhất quán của nền tảng.

Ví dụ, self-service API tạo database cần công bố loại database hỗ trợ, kích thước được phép, cách đặt tên, chính sách backup, thời gian cấp phát và cách thu hồi. Ứng dụng cung cấp tên service, môi trường, nhu cầu dung lượng và cấu hình nghiệp vụ liên quan. API không nên yêu cầu nhóm ứng dụng biết chi tiết nội bộ của từng cluster hoặc tự quản lý credential của control plane.

Hợp đồng cũng cần nói rõ điều gì xảy ra khi một yêu cầu thất bại, tài nguyên bị xóa hoặc phiên bản API thay đổi. Nếu giao diện platform thay đổi mà không có lộ trình tương thích, nhiều nhóm ứng dụng có thể bị ảnh hưởng cùng lúc.

## 9. Mô hình ownership và vận hành

Phân định trách nhiệm cần được phản ánh trong cách tổ chức làm việc. Platform team chịu trách nhiệm về sản phẩm platform: mức độ sẵn sàng của các năng lực dùng chung, trải nghiệm self-service, tài liệu, hỗ trợ và vòng đời các API/template. Application team chịu trách nhiệm về service và kết quả nghiệp vụ: tính đúng đắn, SLO, bảo mật theo domain, dữ liệu và phản ứng khi service gặp sự cố.

| Hoạt động | Platform team | Application team |
|---|---|---|
| Thiết kế template | Thiết kế và duy trì template chuẩn | Đề xuất nhu cầu, sử dụng và phản hồi |
| Tạo service | Cung cấp workflow và tự động hóa | Khai báo mục đích, owner, domain và mã nguồn |
| Cấp tài nguyên | Vận hành control plane và chính sách cấp phát | Chọn nhu cầu, cấu hình và sử dụng tài nguyên |
| Triển khai | Duy trì pipeline và cơ chế triển khai chung | Kiểm thử, phê duyệt và phát hành ứng dụng |
| Bảo mật | Cung cấp guardrail và cơ chế kiểm soát | Xử lý quyền và dữ liệu theo nghiệp vụ |
| Sự cố | Khắc phục lỗi năng lực platform | Khắc phục lỗi logic và vận hành service |
| Thay đổi API platform | Công bố phiên bản, tương thích và lộ trình chuyển đổi | Nâng cấp consumer theo hướng dẫn |
| Đo lường | Theo dõi độ tin cậy và trải nghiệm platform | Theo dõi kết quả và SLO ứng dụng |

Trong một sự cố có nhiều lớp, hai nhóm cần phối hợp theo bằng chứng. Ví dụ, request thất bại có thể bắt nguồn từ runtime, network, database, cấu hình secret hoặc logic xử lý. Catalog, tracing và runbook giúp xác định owner và lần theo dependency. Mỗi nhóm điều tra phần mình sở hữu, chia sẻ thông tin và cùng khôi phục dịch vụ.

Không nên hiểu rằng platform team chịu trách nhiệm cho mọi ứng dụng chỉ vì ứng dụng chạy trên platform. Đồng thời, platform team phải chịu trách nhiệm thực chất cho các năng lực mà họ công bố. Nếu pipeline chung hỏng hoặc API cấp phát không hoạt động, nhóm ứng dụng không thể tự sửa phần control plane mà không có quyền và kiến thức phù hợp.

## 10. Những sai lầm khi đặt ranh giới

### 10.1. Đưa logic nghiệp vụ vào platform

Nếu platform bắt đầu chứa quy tắc giá, phê duyệt, thanh toán hoặc trạng thái đơn hàng, nó sẽ phụ thuộc vào một domain cụ thể. Các nhóm khác phải mang theo logic không liên quan hoặc yêu cầu platform hỗ trợ nhiều biến thể. Platform dần trở thành một ứng dụng nghiệp vụ khó phát triển và khó sở hữu.

### 10.2. Mỗi nhóm tự xây mọi năng lực kỹ thuật

Nếu mỗi nhóm tự tạo pipeline, cách quản lý secret, dashboard và cơ chế cấp tài nguyên, tổ chức sẽ có nhiều biến thể khó kiểm soát. Những khác biệt không tạo ra giá trị sản phẩm làm tăng chi phí bảo trì và rủi ro bảo mật.

### 10.3. Chuẩn hóa quá mức

Không phải mọi service đều có cùng tải, yêu cầu độ trễ, mức độ quan trọng hoặc quy định dữ liệu. Một template duy nhất với cấu hình cứng có thể không đáp ứng được workload đặc thù. Nền tảng nên cung cấp lựa chọn có giới hạn và điểm mở rộng được quản lý, kèm tiêu chí rõ ràng.

### 10.4. Nhầm lẫn giữa cơ chế và quyết định

Một API gateway có thể thực thi rate limit, nhưng ngưỡng phù hợp với một API nghiệp vụ phụ thuộc vào năng lực xử lý và hợp đồng sản phẩm. Platform có thể cung cấp cơ chế đặt ngưỡng; nhóm ứng dụng xác định giá trị phù hợp, trong khuôn khổ chính sách chung.

### 10.5. Không xác định owner cho vùng giao nhau

Nếu không rõ ai chịu trách nhiệm về cảnh báo, dữ liệu hoặc thay đổi cấu hình, sự cố dễ bị chuyển qua lại giữa các nhóm. Mỗi năng lực cần owner chính, kênh phối hợp và quy trình chuyển giao rõ ràng.

## 11. Tiến hóa ranh giới theo mức trưởng thành

Ranh giới platform/application không phải quyết định bất biến. Khi số lượng nhóm tăng, một nhu cầu ban đầu chỉ xuất hiện ở một ứng dụng có thể trở thành năng lực dùng chung. Ngược lại, một năng lực từng được dùng rộng rãi có thể được thay thế bằng dịch vụ chuyên biệt hoặc giao diện mới.

Có thể tiến hóa theo các bước:

1. **Quan sát công việc lặp lại:** thu thập các thao tác mà nhiều nhóm phải tự thực hiện, như tạo repository, cấp database, thiết lập pipeline và cấu hình telemetry.
2. **Xác định phần chung:** tìm phần có thể chuẩn hóa mà không đưa quy tắc domain vào platform.
3. **Thử nghiệm với một nhóm người dùng:** xây template hoặc self-service workflow nhỏ, lấy phản hồi từ lập trình viên và đo thời gian hoàn thành.
4. **Công bố hợp đồng và ownership:** xác định API, cấu hình, chính sách, SLO, hỗ trợ và lộ trình thay đổi.
5. **Mở rộng có kiểm soát:** thêm lựa chọn khi có nhu cầu thực tế, theo dõi mức sử dụng và loại bỏ những đường đi cũ khi đã có lộ trình chuyển đổi.
6. **Đánh giá lại ranh giới:** kiểm tra xem năng lực có còn phục vụ nhiều nhóm hay đã trở thành logic đặc thù của một sản phẩm.

Mức trưởng thành không chỉ được đo bằng số lượng dịch vụ platform cung cấp. Một năng lực có ít tính năng nhưng ổn định, dễ dùng và được nhiều nhóm tin cậy có thể tạo ra giá trị lớn hơn một portal chứa nhiều workflow nhưng khó hiểu và thiếu owner.

## 12. Đo lường hiệu quả của sự phân định

Để biết ranh giới có hợp lý hay không, cần quan sát cả kết quả của platform và kết quả của application.

**Đối với platform**, có thể đo:

- Thời gian từ yêu cầu tạo service đến khi có repository và môi trường phát triển hoạt động.
- Tỷ lệ workflow self-service hoàn tất mà không cần can thiệp thủ công.
- Tỷ lệ sử dụng template và pipeline chuẩn.
- Độ sẵn sàng, thời gian phản hồi và tỷ lệ lỗi của API platform.
- Số lỗi cấu hình hoặc vi phạm guardrail được phát hiện trước khi triển khai.
- Mức hài lòng và thời gian lập trình viên dành cho các công việc nền tảng.

**Đối với application**, có thể đo:

- Thời gian đưa thay đổi nghiệp vụ đến production.
- Tỷ lệ phát hành thành công và tần suất triển khai.
- SLO về độ sẵn sàng, độ trễ và tỷ lệ lỗi của service.
- Chỉ số kết quả nghiệp vụ như tỷ lệ checkout thành công hoặc thời gian xử lý đơn hàng.
- Thời gian khôi phục và tỷ lệ sự cố do thay đổi.
- Chi phí vận hành trên mỗi giao dịch hoặc đơn vị giá trị phù hợp.

Khi thời gian tạo service giảm nhưng tỷ lệ sự cố tăng, có thể nền tảng đang tối ưu tốc độ mà thiếu guardrail hoặc hướng dẫn vận hành. Khi platform có nhiều tính năng nhưng lập trình viên vẫn tự tạo pipeline và secret integration, giao diện hoặc hợp đồng có thể chưa đáp ứng nhu cầu thực tế. Các chỉ số cần được đọc cùng nhau để tìm nguyên nhân thay vì tối ưu một con số riêng lẻ.

## 13. Nguyên tắc thực hành

- Platform sở hữu năng lực dùng chung và trải nghiệm mà lập trình viên sử dụng để tạo, triển khai và vận hành service.
- Application sở hữu quy tắc domain, dữ liệu nghiệp vụ, hợp đồng chức năng và kết quả sản phẩm.
- Platform cung cấp cơ chế bảo mật, quan sát, độ tin cậy và chi phí; ứng dụng áp dụng chúng theo ngữ cảnh và chịu trách nhiệm về hành vi của service.
- Mỗi năng lực cần có hợp đồng sử dụng, owner, giới hạn, SLO và lộ trình thay đổi.
- Chuẩn hóa những phần lặp lại có ích; cho phép khác biệt có lý do và có kiểm soát.
- Khi một nhu cầu trở nên phổ biến, đánh giá khả năng đưa phần cơ chế chung vào platform mà vẫn giữ quyết định nghiệp vụ ở ứng dụng.
- Đo cả trải nghiệm lập trình viên, độ tin cậy của platform và kết quả của ứng dụng để điều chỉnh ranh giới.

Ranh giới tốt giúp platform trở thành sản phẩm nội bộ đáng tin cậy và giúp các nhóm ứng dụng giữ quyền làm chủ domain của mình. Nền tảng cung cấp những năng lực kỹ thuật có thể tái sử dụng qua service catalog, template, self-service API, guardrail và công cụ vận hành. Ứng dụng kết hợp các năng lực đó để thực hiện logic nghiệp vụ, đáp ứng yêu cầu khách hàng và chịu trách nhiệm về chất lượng dịch vụ. Khi hai phía có hợp đồng và ownership rõ ràng, tổ chức có thể mở rộng số lượng nhóm và dịch vụ mà không nhân bản mọi công việc nền tảng hoặc tập trung toàn bộ quyết định sản phẩm vào một đội ngũ.

