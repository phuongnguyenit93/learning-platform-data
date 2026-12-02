# Quản lý timeout, retry và hạn mức dịch vụ theo tài liệu provider

Terraform giao tiếp với cloud API thông qua provider để tạo, đọc, cập nhật và xóa resource. Những thao tác này có thể kéo dài, bị giới hạn tốc độ, gặp lỗi tạm thời hoặc thất bại vì quota của dịch vụ. Một cluster có thể mất nhiều phút để sẵn sàng; API có thể trả về throttling khi nhiều resource được xử lý đồng thời; một lần tạo resource có thể đã thành công trên cloud nhưng provider chưa kịp nhận kết quả trước khi timeout.

Để pipeline ổn định, cần phân biệt timeout của từng thao tác resource, timeout của request HTTP, thời gian chờ state lock và giới hạn thời gian của job CI. Retry cũng cần được hiểu đúng: chỉ lỗi có khả năng hồi phục mới nên thử lại, với số lần và khoảng chờ có giới hạn. Hạn mức API và quota tạo resource phải được kiểm tra theo tài liệu của đúng provider, đúng phiên bản và đúng dịch vụ.

Không có một cấu hình timeout hoặc retry áp dụng cho mọi resource. Provider có thể cung cấp timeout block, tham số retry riêng, polling behavior hoặc giá trị mặc định khác nhau. Tài liệu provider và schema của resource là căn cứ để chọn cấu hình.

## 1. Phân biệt các loại timeout

Từ “timeout” thường được dùng cho nhiều giới hạn thời gian khác nhau:

| Loại timeout | Phạm vi | Ví dụ khi hết thời gian |
|---|---|---|
| Resource operation timeout | Một thao tác create/read/update/delete của resource | Provider ngừng chờ resource chuyển sang trạng thái mong đợi |
| HTTP/API request timeout | Một request cụ thể giữa provider và API | Request không nhận phản hồi trong thời hạn |
| Polling timeout | Khoảng thời gian provider theo dõi một long-running operation | Resource chưa đạt trạng thái ready trước deadline |
| State lock timeout | Thời gian chờ lấy khóa state từ backend | Terraform dừng vì state đang bị process khác giữ khóa |
| CI job timeout | Toàn bộ job hoặc pipeline stage | Runner kết thúc job dù provider vẫn đang chờ |
| Application/service timeout | Thời gian chờ của workload hoặc health check | Request của ứng dụng không hoàn tất đúng hạn |

Các timeout này không thay thế nhau. Tăng resource operation timeout không nhất thiết tăng HTTP request timeout. Tăng state lock timeout không làm cloud API có quota cao hơn. Tăng CI job timeout cũng không sửa được một request bị từ chối do quyền hoặc cấu hình sai.

## 2. Resource operation timeout trong Terraform

Một số resource của provider hỗ trợ block tên là timeouts để điều chỉnh thời gian chờ cho các thao tác được tài liệu liệt kê. Resource khác có thể không hỗ trợ block này hoặc chỉ hỗ trợ một số thao tác.

Ví dụ cú pháp minh họa:

~~~hcl
resource "example_service" "main" {
  # Các thuộc tính resource do provider định nghĩa.

  timeouts {
    create = "45m"
    update = "30m"
    delete = "45m"
  }
}
~~~

Đây là ví dụ cấu trúc, không phải resource có thật để sao chép trực tiếp. Chỉ dùng block và các thuộc tính timeout mà tài liệu của resource cụ thể xác nhận. Một resource có thể hỗ trợ create/delete nhưng không hỗ trợ update hoặc read.

Timeout thường điều khiển thời gian provider chờ operation hoàn tất, chẳng hạn cloud API trả operation ID rồi provider polling tới khi resource chuyển sang trạng thái active. Nó không nhất thiết là thời gian tối đa cho từng HTTP request bên trong operation.

## 3. Đọc tài liệu đúng phiên bản provider

Khi tra cứu timeout, retry hoặc quota, kiểm tra đồng thời:

- Tên provider và source address.
- Phiên bản provider được chọn trong dependency lock file.
- Phiên bản Terraform CLI mà pipeline sử dụng.
- Tên resource/data source và thao tác đang thực hiện.
- Phiên bản API hoặc loại dịch vụ cloud liên quan.
- Mặc định, giá trị tối thiểu/tối đa và đơn vị thời gian.
- Hành vi khi hết timeout và khả năng retry của provider.

Ví dụ, tài liệu của một phiên bản provider mới có thể mô tả thêm timeout hoặc thay đổi mặc định so với phiên bản đang pin trong repository. Không sao chép cấu hình từ tài liệu phiên bản khác mà không kiểm tra tính tương thích.

Khai báo version constraint trong cấu hình và commit file dependency lock để các môi trường chọn cùng provider version theo quy trình:

~~~hcl
terraform {
  required_providers {
    example = {
      source  = "example/vendor"
      version = "~> 2.4"
    }
  }
}
~~~

Tên provider và version trong ví dụ chỉ minh họa. Dùng source address và constraint thực tế của dự án. Khi nâng version, review changelog, migration notes, resource schema và thay đổi về retry/timeout trước khi rollout.

## 4. Chọn timeout dựa trên thời gian provisioning thực tế

Không chọn timeout chỉ bằng cách tăng thật lớn để làm pipeline hết lỗi. Cần hiểu thời gian bình thường và thời gian bất thường của dịch vụ:

- Thời gian API chấp nhận yêu cầu.
- Thời gian resource được provision.
- Thời gian network, identity hoặc policy hội tụ.
- Thời gian provider polling và kiểm tra trạng thái.
- Thời gian health check hoặc readiness đạt.
- Độ biến động giữa region, account và kích thước workload.

Thu thập thời gian từ nhiều lần triển khai thành công. Dùng percentile như p50, p95 và p99 để hiểu phân phối; chọn deadline có khoảng dự phòng hợp lý theo mức độ quan trọng và giới hạn của pipeline. Nếu p99 tăng liên tục, cần điều tra capacity, quota hoặc dependency thay vì chỉ kéo dài timeout.

Timeout quá ngắn tạo false failure khi resource đang provisioning bình thường. Timeout quá dài làm feedback chậm, giữ state lock lâu và khiến lỗi cấu hình mất nhiều thời gian mới được phát hiện.

## 5. Phân biệt request timeout với polling timeout

Một số cloud API trả về ngay operation handle rồi xử lý resource bất đồng bộ. Provider có thể:

1. Gửi request tạo hoặc cập nhật resource.
2. Nhận operation ID hoặc resource ID.
3. Poll API trạng thái theo chu kỳ.
4. Kiểm tra trạng thái terminal như ready, failed hoặc deleted.
5. Đưa resource vào state khi thao tác được xác nhận theo logic của provider.

HTTP request ở bước đầu có thể chỉ mất vài giây, trong khi provisioning kéo dài nhiều phút. Request timeout giới hạn một lần gọi; polling/operation timeout giới hạn tổng thời gian chờ. Đọc tài liệu để biết timeout block áp dụng cho phần nào.

Nếu request timeout xảy ra sau khi cloud đã nhận yêu cầu, kết quả có thể không rõ ràng. Kiểm tra resource ID, operation status và cloud inventory trước khi gửi lại yêu cầu tạo, để tránh tạo resource trùng hoặc phát sinh chi phí ngoài dự kiến.

## 6. Retry dành cho lỗi tạm thời

Retry có ích khi lỗi có khả năng tự hết sau một khoảng ngắn, ví dụ:

- HTTP 429 hoặc thông báo throttling/rate limit.
- HTTP 500, 502, 503 hoặc 504 trong một số trường hợp.
- Connection reset hoặc lỗi mạng tạm thời.
- Resource chưa xuất hiện ngay do eventual consistency.
- Một operation đang ở trạng thái pending và provider cần polling tiếp.

Khả năng retry phụ thuộc provider, SDK, loại request và trạng thái operation. Không phải mọi mã 5xx đều an toàn để retry, và không phải mọi lỗi mạng đều có nghĩa request chưa được thực thi.

## 7. Lỗi không nên retry mù quáng

Các lỗi sau thường cần sửa nguyên nhân trước khi thử lại:

- Cấu hình HCL không hợp lệ hoặc thiếu thuộc tính bắt buộc.
- Authentication thất bại hoặc credential hết hạn.
- Authorization denied hoặc thiếu IAM/RBAC permission.
- Resource name, region hoặc identifier không hợp lệ.
- Quota cứng đã hết và cần giải phóng tài nguyên hoặc xin tăng quota.
- Policy hoặc validation của dịch vụ từ chối yêu cầu.
- CIDR, SKU, machine type hoặc cấu hình không được hỗ trợ.
- Resource đang ở trạng thái không cho phép thao tác.

Retry liên tục một lỗi 403 hoặc lỗi validation chỉ làm pipeline chậm và có thể tạo thêm log, request hoặc lock contention. Hãy phân loại lỗi trước khi quyết định retry.

## 8. Exponential backoff và jitter

Khi API trả throttling hoặc lỗi transient, các lần thử nên cách nhau lâu dần. Exponential backoff tăng khoảng chờ theo cấp số nhân; jitter thêm độ ngẫu nhiên để nhiều client không đồng loạt retry cùng thời điểm.

Ví dụ chính sách minh họa:

~~~text
attempt = 1
base_delay = 1 second
max_delay = 30 seconds
max_attempts = 6

while attempt <= max_attempts:
    send request
    if request succeeds:
        stop successfully
    if error is not retryable:
        stop with diagnostic
    delay = min(base_delay * 2^(attempt - 1), max_delay)
    wait(delay with jitter)
    attempt = attempt + 1
~~~

Đây là mô hình giải thích, không phải cấu hình có thể đặt trực tiếp vào mọi provider. Provider có thể đã triển khai retry và backoff bên trong SDK. Tránh bọc thêm vòng retry ở shell hoặc CI nếu chưa hiểu retry tích hợp, vì nhiều lớp retry có thể nhân số request và kéo dài thời gian vượt dự kiến.

## 9. Giới hạn retry và retry budget

Retry cần có giới hạn:

- Số lần thử tối đa.
- Deadline tổng thể.
- Khoảng chờ tối đa.
- Danh sách lỗi được retry.
- Điều kiện dừng ngay khi lỗi không thể hồi phục.
- Log số lần thử và nguyên nhân.

Retry budget giúp tránh một sự cố API nhỏ biến thành đợt request dồn dập. Khi dịch vụ đang quá tải, giảm tốc độ và cho hệ thống phục hồi thường hiệu quả hơn việc tăng số lần retry không giới hạn.

Nếu provider có tôn trọng header Retry-After hoặc cơ chế backoff riêng, ưu tiên hành vi được tài liệu mô tả. Không giả định mọi provider đều xử lý header hoặc dùng cùng thuật toán.

## 10. Idempotency và nguy cơ tạo resource trùng

Retry một thao tác create cần cẩn trọng. Nếu request đầu đã được cloud chấp nhận nhưng response bị mất, lần retry có thể:

- Nhận lỗi resource already exists.
- Tạo resource thứ hai nếu tên hoặc API cho phép.
- Tạo operation mới trong khi operation cũ vẫn chạy.
- Gây xung đột với state vì Terraform chưa ghi nhận ID.

Provider có thể dùng client token hoặc API idempotency key để nhận diện request lặp, nhưng điều này phụ thuộc dịch vụ. Không tự thêm idempotency token nếu provider schema không hỗ trợ.

Sau timeout không rõ kết quả, kiểm tra resource ID, operation ID, tag và audit event. Nếu resource đã tồn tại nhưng chưa được state quản lý, xác định quy trình import hoặc refresh phù hợp trước khi chạy lại apply.

## 11. Phân biệt API rate limit và service quota

Hai loại giới hạn thường bị nhầm lẫn:

| Giới hạn | Ý nghĩa | Ví dụ |
|---|---|---|
| API rate limit | Giới hạn số request trong một khoảng thời gian | Số lần gọi API create/list/describe mỗi giây |
| Concurrent operation limit | Giới hạn số operation đang chạy đồng thời | Số tác vụ tạo cluster hoặc snapshot đang pending |
| Resource/service quota | Giới hạn số lượng hoặc dung lượng resource được cấp | Số VM, IP, volume hoặc cluster trong một region |
| Capacity limit | Khả năng cung cấp tài nguyên thực tế tại thời điểm yêu cầu | SKU hoặc instance capacity không sẵn có ở zone |
| Account/project limit | Giới hạn áp dụng cho account hoặc project | Tổng vCPU hoặc tổng số load balancer |

Giảm request rate có thể giải quyết throttling nhưng không giải phóng quota resource đã sử dụng. Xin tăng quota không nhất thiết làm API rate limit cao hơn. Cần xác định chính xác loại limit trong error message và tài liệu dịch vụ.

## 12. Tìm hiểu quota theo scope

Quota có thể áp dụng theo:

- Account, subscription hoặc project.
- Region hoặc availability zone.
- Resource type hoặc SKU.
- API method/action.
- User, service principal hoặc credential.
- Thời điểm hoặc cửa sổ thời gian.
- Tổng dung lượng, số lượng hoặc số operation đang chạy.

Một pipeline có thể chạy thành công ở staging nhưng bị throttling ở production vì production có nhiều resource và nhiều team dùng chung quota. Một region khác có thể có capacity khác dù quota account vẫn còn.

Khi điều tra, ghi lại account/project, region, resource type, API operation, request ID và quota dimension được nhắc trong thông báo lỗi.

## 13. Giảm song song bằng Terraform

Terraform có tùy chọn parallelism để giới hạn số graph operation được thực hiện đồng thời trong một lần plan/apply:

~~~bash
terraform plan -parallelism=5
terraform apply -parallelism=5
~~~

Giá trị mặc định thường là 10. Giảm parallelism có thể giảm áp lực đồng thời lên provider và API, nhất là khi một root module quản lý nhiều resource cùng loại.

Parallelism không phải rate limiter chính xác theo số request mỗi giây. Một graph operation có thể tạo nhiều API request; provider có thể polling hoặc retry bên trong operation. Vì vậy, giảm parallelism có thể giúp nhưng không bảo đảm nằm dưới quota API.

Tăng parallelism có thể rút ngắn thời gian triển khai khi API còn capacity, nhưng có thể làm tăng throttling và retry. Chọn giá trị dựa trên quan sát và thử nghiệm có kiểm soát.

## 14. Điều phối nhiều pipeline cùng dùng quota

Tùy chọn parallelism chỉ kiểm soát một lần chạy Terraform. Nhiều pipeline độc lập, nhiều root module hoặc nhiều repository vẫn có thể đồng thời gọi cùng API trong một account/region.

Các biện pháp điều phối:

- Dùng CI concurrency group hoặc semaphore theo account/region/service.
- Giới hạn số pipeline có thể apply cùng lúc.
- Xếp lịch cho các đợt tạo resource lớn.
- Phân tách account/project khi cần isolation.
- Tránh chạy refresh, plan và apply hàng loạt không cần thiết.
- Theo dõi throttling theo API operation và workload.

State lock chỉ bảo vệ state cụ thể theo backend. Hai state khác nhau vẫn có thể cùng tiêu thụ một API quota; backend lock không phải quota coordinator.

## 15. Provider retry và cấu hình provider-specific

Một số provider cho phép điều chỉnh retry count, request timeout, polling interval hoặc behavior khi gặp throttling thông qua provider configuration hay biến môi trường. Tên tham số và semantics khác nhau giữa provider và phiên bản.

Trước khi cấu hình:

1. Mở tài liệu provider version đang pin.
2. Tìm phần provider configuration và resource timeout.
3. Xác định giá trị mặc định và giới hạn được hỗ trợ.
4. Kiểm tra biến môi trường, nếu có, và thứ tự ưu tiên cấu hình.
5. Xác định tham số áp dụng cho mọi request hay chỉ một loại operation.
6. Thử trên môi trường ít rủi ro và quan sát request volume.

Không đoán tên thuộc tính như max_retries, request_timeout hoặc polling_interval rồi thêm vào provider block. Nếu provider không hỗ trợ tham số đó, Terraform sẽ báo schema/configuration error hoặc giá trị không có tác dụng như mong muốn.

## 16. State lock timeout là một vấn đề khác

Khi dùng remote backend, Terraform có thể phải chờ state lock trước khi đọc/ghi state. Có thể đặt thời gian chờ khóa bằng tùy chọn CLI phù hợp:

~~~bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
~~~

Lock timeout chỉ quy định Terraform chờ bao lâu để lấy state lock. Nó không tăng timeout tạo resource, không thay đổi retry API và không mở rộng quota cloud.

Nếu lock thường xuyên bị giữ lâu, tìm nguyên nhân: apply chạy lâu, pipeline bị treo, thao tác thủ công đồng thời hoặc lock chưa được giải phóng sau sự cố. Không dùng force-unlock nếu chưa xác minh process giữ lock đã dừng và không có operation đang ghi state.

## 17. Thiết kế timeout theo tầng

Một pipeline nên có deadline phù hợp theo thứ tự:

~~~text
CI job deadline
  └── Terraform operation deadline
        └── Provider polling / request deadline
              └── Individual network request timeout
~~~

CI job cần đủ thời gian cho init, plan, policy, approval và apply. Resource operation timeout phải nhỏ hơn hoặc bằng phần thời gian còn lại của job. Request timeout cần phù hợp với một lần gọi; polling deadline bao phủ nhiều lần gọi.

Nếu CI job kết thúc trước provider timeout, runner có thể bị dừng giữa operation và kết quả cloud không rõ ràng. Nếu provider timeout quá ngắn, job còn thời gian nhưng resource vẫn bị đánh dấu thất bại. Hãy thiết kế deadline theo toàn bộ chuỗi thay vì chỉnh từng giá trị riêng lẻ.

## 18. Eventual consistency và thời gian hội tụ

Một số API cập nhật resource không đồng bộ giữa các thành phần control plane. Sau khi tạo resource, request đọc ngay có thể trả not found hoặc trạng thái cũ trong một khoảng thời gian.

Provider có thể xử lý bằng retry có giới hạn khi gặp trạng thái tạm thời. Khi tài liệu mô tả eventual consistency:

- Xác định API nào có độ trễ.
- Phân biệt not found tạm thời với identifier sai.
- Chờ theo polling/backoff mà provider hỗ trợ.
- Kiểm tra trạng thái terminal và deadline.
- Không tạo resource khác chỉ vì lần đọc đầu tiên chưa thấy resource.

Không dùng sleep cố định dài trong provisioner để thay thế cơ chế polling của provider. Sleep không kiểm tra trạng thái và có thể làm pipeline chậm mà vẫn không bảo đảm resource đã sẵn sàng.

## 19. Phân loại lỗi từ log và request ID

Khi operation thất bại, thu thập:

- Resource address và operation đang chạy.
- Provider name/version.
- Account/project và region.
- API method hoặc service operation.
- HTTP status và provider error code.
- Request ID/correlation ID.
- Số lần retry và khoảng chờ nếu log có cung cấp.
- Thời điểm bắt đầu, thời điểm timeout và trạng thái resource trên cloud.

Request ID giúp đội cloud/platform tra cứu log phía dịch vụ. Không gửi credential, token, state JSON hoặc toàn bộ debug log vào ticket công khai.

Terraform có thể bật log debug bằng biến môi trường như TF_LOG và ghi ra file bằng TF_LOG_PATH. Chỉ bật trong thời gian điều tra, giới hạn quyền đọc file và rà soát dữ liệu nhạy cảm trước khi chia sẻ; debug log có thể chứa request detail hoặc giá trị cấu hình.

## 20. Hành động theo nhóm lỗi

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Operation timeout khi create | Provisioning chậm, dependency chưa sẵn sàng hoặc quota/capacity | Kiểm tra operation status, resource inventory và timeout docs |
| HTTP 429/throttling | Request rate vượt hạn mức | Giảm concurrency, backoff và điều phối pipeline |
| Quota exceeded | Hết quota resource hoặc dung lượng | Kiểm tra quota dimension, giải phóng hoặc xin tăng quota |
| 403/AccessDenied | Thiếu quyền hoặc policy chặn | Sửa IAM/RBAC/policy; không retry liên tục |
| Resource already exists sau timeout | Request trước có thể đã thành công | Xác minh ID, state và import path trước khi thử lại |
| Read trả not found ngay sau create | Eventual consistency hoặc sai identifier | Kiểm tra operation và retry theo tài liệu |
| State lock timeout | Một process khác đang giữ lock | Xác minh process và backend lock |
| CI job timeout | Deadline job ngắn hơn chuỗi operation | Điều chỉnh pipeline sau khi đo thời gian thực tế |
| Capacity unavailable | Dịch vụ không có capacity tại zone/SKU | Kiểm tra region/SKU và phương án được phê duyệt |

Không xử lý mọi lỗi bằng cách tăng timeout và retry count. Xác định đúng lớp lỗi trước khi thay đổi cấu hình.

## 21. Ví dụ điều chỉnh an toàn khi gặp throttling

Giả sử một root module tạo nhiều node pool và network resource trong cùng region. Pipeline gặp HTTP 429 trong lúc apply:

1. Ghi lại API operation, request ID, region và thời điểm.
2. Kiểm tra provider version và tài liệu về throttling/retry.
3. Xem provider đã tự retry hay chưa.
4. Giảm Terraform parallelism trong lần chạy tiếp theo nếu graph concurrency là nguyên nhân.
5. Giới hạn số pipeline khác cùng apply vào account/region.
6. Chạy plan mới để kiểm tra trạng thái sau lần apply trước.
7. Tiếp tục apply saved plan mới sau review theo quy trình.

Không tự động chạy lại apply liên tục trong vòng lặp shell. Apply trước có thể đã tạo một phần resource và state có thể đã cập nhật một phần; cần plan lại và xác minh resource thực tế.

## 22. Ví dụ chọn timeout cho resource provisioning lâu

Giả sử tài liệu resource xác nhận có timeout create và delete. Dữ liệu triển khai cho thấy create thường hoàn tất trong 12 phút, p95 là 24 phút và p99 là 38 phút. Nhóm có thể cân nhắc deadline create khoảng 50 phút, nếu CI job và giới hạn provider cho phép; delete có phân phối khác nên cần đo và chọn riêng.

Không lấy timeout create để áp dụng cho delete hoặc update. Mỗi operation có hành vi và thời gian riêng. Nếu p99 đột ngột tăng từ 38 lên 70 phút, điều tra API latency, quota, dependency và capacity trước khi nâng timeout.

Các con số trên chỉ minh họa cách ra quyết định; không phải khuyến nghị chung cho mọi dịch vụ.

## 23. Hạn mức dịch vụ và quy trình xin tăng quota

Khi resource quota đã hết, cần:

1. Xác định quota name và scope chính xác.
2. Đọc giới hạn hiện tại, usage và mức tăng còn cần.
3. Kiểm tra quota có thể tự phục vụ hay cần support request.
4. Ước lượng nhu cầu peak, growth và môi trường dự phòng.
5. Gửi yêu cầu qua quy trình cloud account owner.
6. Chờ xác nhận quota mới có hiệu lực.
7. Điều chỉnh rollout/concurrency và kiểm tra lại.

Không giả định quota tăng ngay khi ticket được chấp thuận. Một số quota có hiệu lực theo region hoặc loại resource cụ thể; một số capacity limit không thể giải quyết chỉ bằng quota request.

## 24. Theo dõi và đo lường hiệu quả

Để tinh chỉnh timeout và retry, theo dõi:

- Tỷ lệ operation thành công ở lần đầu.
- Tỷ lệ retry theo provider, API và resource type.
- Số lần HTTP 429/5xx.
- Thời gian create/update/delete p50, p95 và p99.
- Thời gian polling và số lần poll.
- Số lần state lock wait/timeout.
- CI job duration và tỷ lệ job timeout.
- Quota utilization và số lần quota exceeded.
- Số pipeline đồng thời theo account/region.

Nếu retry tăng nhưng success rate không cải thiện, có thể retry policy không phù hợp hoặc lỗi không phải transient. Nếu operation timeout tăng cùng lúc với p99 provisioning, xem xét capacity/quota và dependency. Nếu chỉ CI timeout tăng, kiểm tra deadline job và queue time.

## 25. Thực hành tốt trong repository Terraform

- Pin provider version và commit dependency lock file.
- Ghi lại nguồn tài liệu provider version dùng để chọn timeout/retry.
- Chỉ cấu hình timeout block khi resource schema hỗ trợ.
- Đặt timeout riêng theo operation và theo số liệu thực tế.
- Ưu tiên retry tích hợp của provider/SDK đã được tài liệu xác nhận.
- Giới hạn retry bằng attempt count, backoff, jitter và deadline.
- Không retry lỗi validation, permission hoặc quota cứng mà chưa xử lý nguyên nhân.
- Dùng parallelism để giảm concurrency khi có bằng chứng throttling.
- Điều phối các pipeline cùng tiêu thụ quota chung.
- Tách state lock timeout khỏi resource timeout và CI job timeout.
- Bảo vệ debug log và request metadata.
- Sau timeout không rõ kết quả, xác minh resource/state trước khi apply lại.

## 26. Checklist review trước khi tăng timeout hoặc retry

- [ ] Đã xác định đúng provider version và resource operation.
- [ ] Tài liệu xác nhận resource hỗ trợ timeout block và thuộc tính đang dùng.
- [ ] Đã phân biệt request timeout, polling timeout, operation timeout và CI timeout.
- [ ] Đã đo thời gian provisioning thực tế theo percentile.
- [ ] Đã phân loại lỗi là transient hay non-retryable.
- [ ] Đã kiểm tra provider có retry tích hợp hay chưa.
- [ ] Backoff, jitter, retry count và deadline có giới hạn.
- [ ] Đã phân biệt API rate limit với resource/service quota.
- [ ] Đã xem xét parallelism và các pipeline chạy đồng thời.
- [ ] Đã xác minh resource thực tế khi lần apply trước timeout.
- [ ] Có request ID/log đủ để điều tra mà không lộ secret.
- [ ] CI job có đủ thời gian cho toàn bộ operation và bước hậu kiểm.

## 27. Thực hành tốt

Đọc tài liệu của đúng provider version và resource trước khi cấu hình timeout, retry hoặc quota. Chọn operation timeout từ số liệu provisioning thực tế; phân biệt nó với HTTP request timeout, polling deadline, state lock timeout và CI job timeout. Dùng retry có giới hạn cho lỗi transient, kết hợp backoff và jitter; sửa lỗi validation, quyền hoặc quota trước khi thử lại.

Khi gặp throttling, xem provider retry behavior, giảm concurrency có kiểm soát và điều phối các pipeline cùng dùng quota. Khi gặp timeout không rõ kết quả, kiểm tra operation, cloud inventory và Terraform state trước khi gửi lại thao tác create. Sau mỗi thay đổi, đo tỷ lệ thành công, retry, thời gian operation và quota utilization để điều chỉnh có bằng chứng.

Quản lý timeout, retry và hạn mức theo tài liệu provider giúp pipeline Terraform ổn định hơn mà vẫn phát hiện lỗi thật sớm. Cấu hình đúng không phải là kéo dài mọi deadline, mà là chọn giới hạn phù hợp với semantics của API, vòng đời resource và khả năng vận hành của hệ thống.
