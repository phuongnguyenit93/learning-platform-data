# Phân loại lỗi cấu hình, quyền, mạng, hạn mức và lỗi API

Khi một pipeline Infrastructure as Code (IaC) thất bại, thông báo lỗi thường chỉ cho biết thao tác nào không hoàn tất. Để xử lý đúng, nhóm cần xác định lỗi xuất phát từ cấu hình, danh tính và quyền truy cập, kết nối mạng, hạn mức tài nguyên, API của nền tảng hay lớp quản lý state. Mỗi nhóm lỗi có nguyên nhân, bằng chứng và cách khắc phục khác nhau. Retry một lỗi cấu hình hoặc lỗi quyền thường không giúp ích; ngược lại, sửa mã khi API chỉ đang throttling có thể tạo thêm thay đổi không cần thiết.

Phân loại lỗi giúp rút ngắn thời gian chẩn đoán, tránh thao tác khắc phục sai và giữ an toàn cho state cùng tài nguyên đang vận hành. Một quy trình tốt bắt đầu bằng việc xác định phạm vi ảnh hưởng, lưu bằng chứng, kiểm tra đúng môi trường và danh tính, sau đó mới chọn cách sửa cấu hình, cấp quyền, khôi phục kết nối, xử lý quota hoặc retry API.

Trong module DEVOPS_IAC_FUNDAMENTALS, năng lực xử lý sự cố là phần tiếp nối của việc mô tả trạng thái mong muốn, quản lý dependency, rà soát plan và triển khai qua CI/CD. Mục tiêu là đưa pipeline và hạ tầng trở lại trạng thái kiểm soát được mà không làm mất dữ liệu hoặc tạo thêm thay đổi ngoài dự kiến.

## 1. Bản đồ các nhóm lỗi thường gặp

Một thao tác IaC có thể đi qua nhiều lớp: mã nguồn, parser và validator, Terraform CLI, provider, backend state, mạng, danh tính, API nền tảng và dịch vụ đích. Lỗi ở một lớp có thể xuất hiện dưới dạng thông báo từ lớp khác. Ví dụ, một lỗi DNS có thể hiện thành timeout khi provider gọi API; một quyền thiếu có thể được nền tảng biểu diễn như tài nguyên không tồn tại.

| Nhóm lỗi | Triệu chứng thường gặp | Nơi cần kiểm tra đầu tiên |
| --- | --- | --- |
| Cấu hình | Lỗi cú pháp, kiểu dữ liệu, biến thiếu, tham chiếu không hợp lệ, validation thất bại | Mã IaC, biến đầu vào, phiên bản CLI và module |
| Quyền và danh tính | Unauthorized, Forbidden, access denied, token hết hạn | Identity, role, trust policy, scope và thời hạn credential |
| Mạng và kết nối | DNS failure, timeout, TLS error, connection refused | DNS, route, proxy, firewall, endpoint và chứng thư |
| Hạn mức và năng lực | Quota exceeded, capacity unavailable, limit reached | Quota account/vùng, tài nguyên đang dùng, quota dịch vụ |
| API và provider | HTTP 4xx/5xx, throttling, conflict, lỗi provider | Request, response, API status, provider version và trạng thái dịch vụ |
| State và backend | State lock, backend unavailable, state mismatch, lỗi đọc/ghi | Backend, workspace, lock, quyền state và lịch sử thao tác |
| Dependency và vòng đời | Resource không sẵn sàng, thứ tự tạo sai, replace ngoài dự kiến | Dependency graph, module/provider, readiness và plan |

Các nhóm có thể chồng lấn. Chẳng hạn, API trả 403 có thể do role thiếu quyền hoặc do request nhắm sai account. Vì vậy, mã lỗi chỉ là một tín hiệu; cần đối chiếu với request, danh tính, môi trường và trạng thái thực tế.

## 2. Quy trình chẩn đoán trước khi sửa

Trước khi chạy lại pipeline hoặc thay đổi cấu hình, cần thu thập đủ thông tin để biết lỗi xảy ra ở đâu và tài nguyên nào có thể đã thay đổi.

### 2.1. Xác định phạm vi và tác động

Ghi nhận:

- Job, bước và lệnh bị lỗi: init, validate, plan, apply, refresh, import hay cleanup.
- Commit, branch, phiên bản CLI, provider và module đang dùng.
- Môi trường, account/project/subscription, region, backend và workspace.
- Resource address và thao tác đang thực hiện.
- Thời điểm lỗi, thời lượng chạy và số lần retry trước đó.
- Lỗi ảnh hưởng một tài nguyên, một module, toàn bộ state hay nhiều môi trường.

Nếu lỗi xuất hiện trong apply, không giả định rằng không có thay đổi nào được thực hiện. Một số resource có thể đã được tạo hoặc cập nhật trước khi thao tác khác thất bại. Cần đọc state và truy vấn nền tảng trước khi quyết định chạy lại.

### 2.2. Bảo toàn bằng chứng

Lưu log đã loại bỏ secret, thông báo lỗi đầy đủ, mã thoát, plan đã tạo và thông tin phiên bản. Với lỗi API, lưu status code, request ID hoặc correlation ID nếu nền tảng cung cấp. Với lỗi mạng, ghi lại hostname, port, thời điểm và loại lỗi kết nối.

Không đưa state, token, mật khẩu, private key hoặc plan có dữ liệu nhạy cảm vào kênh log công khai. Nếu cần chia sẻ để điều tra, tạo bản sao đã lọc và lưu ở nơi có quyền truy cập phù hợp.

### 2.3. Xác minh đúng đích trước mọi thao tác

Trước khi chạy lại init, plan, apply hoặc state command, xác nhận:

- Backend và workspace đúng môi trường.
- Provider đang dùng đúng account, project, subscription và region.
- Danh tính hiện tại là danh tính dự kiến.
- Không có pipeline khác đang ghi cùng state.
- Tài nguyên liên quan chưa bị thay đổi hoặc xóa bởi người khác.

Đây là bước quan trọng vì một thao tác sửa lỗi trong nhầm workspace có thể làm sự cố lan sang môi trường khác.

## 3. Lỗi cấu hình

Lỗi cấu hình xảy ra khi mã IaC hoặc đầu vào không mô tả được một trạng thái hợp lệ, hoặc cấu hình hợp lệ về cú pháp nhưng không phù hợp với yêu cầu của nền tảng.

### 3.1. Các dạng lỗi cấu hình

- Sai cú pháp HCL, YAML, JSON hoặc định dạng cấu hình.
- Thiếu biến bắt buộc hoặc truyền sai kiểu dữ liệu.
- Giá trị không thỏa validation, ví dụ CIDR không hợp lệ hoặc số lượng nằm ngoài giới hạn.
- Tham chiếu tới resource, module hoặc output không tồn tại.
- Dùng thuộc tính không được schema provider hỗ trợ.
- Kết hợp thuộc tính không tương thích hoặc vi phạm quy tắc dịch vụ.
- Chọn sai region, tên resource hoặc cấu hình endpoint.
- Dependency bị thiếu hoặc phiên bản module không tương thích.

### 3.2. Phân biệt lỗi cú pháp và lỗi ngữ nghĩa

Lỗi cú pháp thường được phát hiện khi parser đọc cấu hình. Lỗi ngữ nghĩa có thể chỉ xuất hiện khi validate, plan hoặc gọi API.

Ví dụ:

~~~hcl
variable "instance_count" {
  type    = number
  default = 2
}

resource "example_instance" "app" {
  count = var.instance_count
  size  = var.instance_size
}
~~~

Nếu biến instance_size chưa được khai báo, Terraform có thể phát hiện tham chiếu không hợp lệ khi validate. Nếu biến có tồn tại nhưng giá trị không được nền tảng hỗ trợ, lỗi có thể chỉ xuất hiện khi plan hoặc apply gọi provider/API.

### 3.3. Cách xử lý

1. Chạy formatter và validator với đúng phiên bản công cụ.
2. Kiểm tra tên biến, kiểu, default, validation và giá trị thực tế được truyền.
3. Kiểm tra module source, output và dependency.
4. Đối chiếu schema provider và tài liệu của phiên bản đang khóa.
5. Chạy plan trong môi trường phù hợp để xem tác động.
6. Sửa mã hoặc input, sau đó chạy lại các kiểm tra từ đầu.

Với Terraform, các lệnh thường dùng:

~~~bash
terraform fmt -check -recursive
terraform init -lockfile=readonly
terraform validate
terraform plan
~~~

Validate thành công không đảm bảo API sẽ chấp nhận mọi thuộc tính. Các điều kiện như quota, quyền, trạng thái tài nguyên và giới hạn dịch vụ thường cần được kiểm tra ở plan/apply hoặc bằng truy vấn nền tảng.

Không nên sửa trực tiếp state để che lỗi cấu hình. State không phải nơi lưu quy tắc mong muốn; nếu mã sai, cần sửa cấu hình hoặc input.

## 4. Lỗi danh tính và quyền truy cập

Provider cần danh tính hợp lệ để đọc tài nguyên, truy cập state hoặc gửi yêu cầu thay đổi. Một job có thể thất bại vì không xác thực được, token hết hạn, role không có quyền hoặc danh tính được cấp sai phạm vi.

### 4.1. Phân biệt lỗi xác thực và lỗi phân quyền

**Xác thực (authentication)** trả lời câu hỏi: hệ thống có xác định được danh tính không? Ví dụ token sai, hết hạn, issuer hoặc audience không khớp.

**Phân quyền (authorization)** trả lời câu hỏi: danh tính đã xác thực có được phép thực hiện hành động này trên tài nguyên này không? Ví dụ role không có quyền tạo subnet hoặc không được ghi state.

Các dấu hiệu thường gặp:

| Dấu hiệu | Khả năng cần kiểm tra |
| --- | --- |
| Token invalid hoặc expired | Credential, thời gian hệ thống, issuer, audience và quy trình cấp token |
| Unauthorized hoặc 401 | Token không hợp lệ, thiếu header xác thực hoặc session hết hạn |
| Forbidden hoặc 403 | Role, policy, scope, trust relationship hoặc điều kiện truy cập |
| Access denied khi đọc state | Quyền backend, key/path, encryption key hoặc danh tính backend |
| Chỉ một resource bị từ chối | Permission cụ thể, policy theo resource hoặc điều kiện tag |

Mã HTTP không phải lúc nào cũng có cùng ý nghĩa ở mọi dịch vụ. Một số nền tảng có thể trả 404 để không tiết lộ sự tồn tại của tài nguyên khi caller không có quyền đọc. Cần xem nội dung lỗi và audit log nếu được phép.

### 4.2. Kiểm tra chuỗi danh tính

Một pipeline có thể có nhiều danh tính khác nhau:

- Danh tính của runner hoặc workload identity.
- Danh tính dùng để truy cập secret manager.
- Danh tính provider cloud.
- Danh tính truy cập backend state.
- Danh tính gọi registry hoặc artifact store.

Không giả định rằng xác thực thành công với một dịch vụ nghĩa là mọi dịch vụ đều dùng cùng credential. Kiểm tra từng danh tính, role và phạm vi riêng.

### 4.3. Cách xử lý an toàn

1. Xác định danh tính thực tế mà job đang dùng, không in secret ra log.
2. Kiểm tra thời hạn token, issuer, audience và trust policy.
3. Kiểm tra role có đúng account/project và resource scope không.
4. Đối chiếu quyền cần thiết với hành động bị từ chối.
5. Cấp quyền tối thiểu cần thiết qua quy trình quản lý quyền.
6. Cấp lại credential ngắn hạn nếu token hết hạn hoặc session không còn hợp lệ.
7. Thử lại một bước đọc có phạm vi nhỏ trước khi chạy plan/apply.

Không giải quyết 403 bằng cách cấp quyền quản trị toàn account. Không ghi access key hoặc token vào mã nguồn, file biến được commit hay log để khắc phục nhanh. Nếu credential có dấu hiệu bị lộ, cần thu hồi và luân chuyển thay vì chỉ cấp thêm một credential khác.

## 5. Lỗi mạng và kết nối

Provider cần kết nối tới API nền tảng, registry, backend, secret manager và các dịch vụ phụ thuộc. Lỗi mạng có thể khiến thao tác thất bại dù cấu hình và quyền đều đúng.

### 5.1. Các loại lỗi mạng

| Triệu chứng | Nguyên nhân có thể |
| --- | --- |
| DNS lookup failed | Sai hostname, DNS resolver lỗi, record chưa cập nhật hoặc runner không truy cập được DNS |
| Connection refused | Dịch vụ không lắng nghe, port sai, firewall từ chối hoặc endpoint không hoạt động |
| Timeout | Route lỗi, firewall drop packet, API quá tải, proxy hoặc dịch vụ chậm |
| TLS/certificate error | Chứng thư hết hạn, CA không được tin cậy, hostname mismatch hoặc đồng hồ hệ thống sai |
| Proxy error | Proxy không sẵn sàng, cấu hình proxy sai hoặc thiếu quyền xác thực proxy |
| Network unreachable | Route, subnet, VPN, peering hoặc gateway không đúng |

### 5.2. Xác định vị trí kết nối bị lỗi

Kiểm tra theo từng chặng:

1. Runner có kết nối mạng và DNS hoạt động không?
2. Hostname có phân giải ra địa chỉ đúng không?
3. Route và firewall có cho phép kết nối tới endpoint/port không?
4. Proxy hoặc VPN có được cấu hình đúng không?
5. TLS handshake có hoàn tất và chứng thư có hợp lệ không?
6. Endpoint có phản hồi hay đang gặp sự cố?
7. Request có tới đúng region hoặc service endpoint không?

Có thể dùng công cụ kiểm tra DNS, TCP và TLS được phép trên runner. Ví dụ trên môi trường có sẵn công cụ:

~~~bash
nslookup api.example.internal
curl -I --connect-timeout 5 https://api.example.internal/health
~~~

Không gửi token hoặc header bí mật vào lệnh kiểm tra có thể bị ghi lại trong history hoặc process list. Chỉ kiểm tra endpoint và thông tin không nhạy cảm.

### 5.3. Phân biệt timeout với lỗi nghiệp vụ

Timeout không cho biết chắc chắn request đã không được thực hiện. API có thể đã nhận và hoàn tất thao tác nhưng response bị mất trên đường về. Nếu retry một yêu cầu tạo resource mà không kiểm tra trạng thái, có thể tạo trùng tài nguyên.

Trước khi retry thao tác ghi sau timeout:

- Truy vấn tài nguyên theo tên hoặc ID nếu có thể.
- Kiểm tra state và audit log.
- Xác định API có hỗ trợ idempotency key hay không.
- Chỉ gửi lại yêu cầu khi đã hiểu trạng thái lần gọi trước.

## 6. Lỗi hạn mức, quota và năng lực

Quota là giới hạn tài nguyên được phép sử dụng trong một account, project, region hoặc dịch vụ. Capacity là khả năng nền tảng thực sự cấp phát tài nguyên tại thời điểm yêu cầu. Hai khái niệm liên quan nhưng không giống nhau: quota có thể còn nhưng vùng không đủ capacity; hoặc vùng còn năng lực nhưng account đã chạm quota.

### 6.1. Triệu chứng

- Quota exceeded hoặc limit reached.
- Không thể tạo thêm instance, IP, volume hoặc load balancer.
- Yêu cầu tăng dung lượng bị từ chối.
- Tạo resource mới thất bại trong khi tài nguyên cũ vẫn đang chạy.
- Thay thế theo create-before-destroy cần chạy song song nhưng không đủ quota.
- API trả thông báo capacity unavailable hoặc SKU/zone không khả dụng.

### 6.2. Xác định loại giới hạn

Kiểm tra:

- Quota theo account/project và region.
- Tài nguyên đang dùng, tài nguyên pending và quota còn lại.
- Giới hạn theo loại instance, GPU, IP, storage hoặc database.
- Capacity của zone hoặc SKU tại thời điểm tạo.
- Giới hạn API request và concurrency.
- Tài nguyên tạm thời cần cho migration, backup hoặc create-before-destroy.

Một plan có thể đề xuất tạo bản mới trước khi xóa bản cũ. Khi đó, nhu cầu đỉnh trong giai đoạn overlap cao hơn số tài nguyên cuối cùng. Cần tính cả tài nguyên cũ, mới, dự phòng và thành phần phụ trợ.

### 6.3. Cách xử lý

1. Xác định quota hoặc capacity cụ thể bị chạm.
2. Kiểm tra tài nguyên không còn cần thiết có thể được thu hồi an toàn không.
3. Điều chỉnh batch size hoặc concurrency để giảm nhu cầu đỉnh.
4. Chọn SKU hoặc zone tương thích nếu chính sách cho phép.
5. Yêu cầu tăng quota qua quy trình quản trị khi cần.
6. Cập nhật kế hoạch triển khai và ước tính chi phí.
7. Chạy plan mới sau khi quota/capacity thay đổi.

Không xóa tài nguyên đang phục vụ chỉ để giải phóng quota nếu chưa đánh giá downtime, dependency và dữ liệu. Không retry liên tục một yêu cầu đã bị từ chối vì quota chưa thay đổi.

## 7. Lỗi API và provider

Provider chuyển cấu hình IaC thành request API và chuyển response thành state hoặc lỗi. Lỗi có thể đến từ request không hợp lệ, trạng thái xung đột, giới hạn tần suất, dịch vụ không sẵn sàng hoặc lỗi trong provider.

### 7.1. Nhóm mã phản hồi HTTP thường gặp

| Nhóm hoặc mã | Ý nghĩa thường gặp | Hướng điều tra |
| --- | --- | --- |
| 400 Bad Request | Request hoặc tham số không hợp lệ | Kiểm tra payload, schema, giá trị và thuộc tính |
| 401 Unauthorized | Xác thực không thành công | Kiểm tra token, session, issuer và audience |
| 403 Forbidden | Bị từ chối quyền hoặc policy | Kiểm tra role, scope, trust policy và điều kiện |
| 404 Not Found | Endpoint hoặc resource không được tìm thấy | Kiểm tra ID, region, account và khả năng ẩn resource do quyền |
| 409 Conflict | Xung đột trạng thái hoặc thao tác | Kiểm tra thao tác đồng thời, tên trùng và trạng thái resource |
| 429 Too Many Requests | Bị giới hạn tần suất | Giảm concurrency, tuân thủ Retry-After nếu có |
| 5xx | Lỗi phía dịch vụ hoặc gateway | Kiểm tra trạng thái dịch vụ, request ID và retry có kiểm soát |

Đây là cách diễn giải phổ biến, không phải hợp đồng thống nhất cho mọi API. Provider có thể chuyển đổi mã lỗi hoặc bổ sung thông tin riêng. Cần dựa vào tài liệu dịch vụ và thông báo thực tế.

### 7.2. Lỗi 4xx thường cần sửa nguyên nhân

Các lỗi 4xx thường cho thấy request, quyền, trạng thái hoặc giới hạn cần được xử lý. Retry cùng request mà không thay đổi điều kiện thường không giải quyết được:

- 400: sửa cấu hình hoặc input.
- 401: xác thực lại bằng danh tính đúng.
- 403: kiểm tra quyền và policy.
- 404: xác minh resource ID, endpoint và phạm vi.
- 409: kiểm tra xung đột, thao tác đồng thời hoặc trạng thái hiện tại.
- 429: điều tiết request và tuân thủ giới hạn.

Riêng 429 có thể tạm thời, nhưng vẫn cần giảm tốc độ hoặc điều chỉnh concurrency thay vì retry dồn dập.

### 7.3. Lỗi 5xx và retry

Lỗi 5xx có thể là tạm thời, nhưng không nên mặc định mọi thao tác đều an toàn để retry. API có thể đã thực hiện một phần request trước khi lỗi xảy ra.

Một chính sách retry an toàn cần:

- Giới hạn số lần thử.
- Dùng exponential backoff và jitter để tránh nhiều job retry cùng lúc.
- Tuân thủ Retry-After nếu API cung cấp.
- Phân biệt thao tác đọc với thao tác ghi.
- Dùng idempotency key nếu dịch vụ hỗ trợ.
- Truy vấn trạng thái resource trước khi gửi lại yêu cầu tạo hoặc thay thế.
- Dừng retry khi lỗi chuyển thành lỗi cấu hình, quyền hoặc quota.

Ví dụ về khoảng chờ tăng dần có thể là 1, 2, 4, 8 giây cộng một khoảng jitter ngẫu nhiên, với giới hạn tối đa. Giá trị thực tế cần phù hợp với API và timeout của pipeline.

### 7.4. Phân biệt lỗi provider và lỗi dịch vụ

Nếu API nền tảng hoạt động bình thường nhưng một phiên bản provider liên tục tạo request sai hoặc đọc thuộc tính không đúng, có thể là lỗi provider hoặc không tương thích schema.

Các bước điều tra:

1. Ghi lại phiên bản CLI và provider.
2. Đọc thông báo lỗi đầy đủ và request ID.
3. Kiểm tra ghi chú phát hành và issue đã biết của phiên bản provider.
4. So sánh hành vi trong môi trường thử nghiệm với phiên bản đã khóa khác nếu được phép.
5. Kiểm tra API trực tiếp bằng phương thức đọc được phê duyệt.
6. Nâng cấp hoặc pin phiên bản provider trong một thay đổi được review.

Không thay đổi provider version trực tiếp trong pipeline production để thử vận may. Thay đổi dependency cần được kiểm thử và tạo plan mới.

## 8. Lỗi state và backend

State là dữ liệu quản lý quan trọng. Lỗi state có thể khiến Terraform không biết chính xác tài nguyên nào đang được quản lý hoặc không thể phối hợp thao tác giữa các pipeline.

### 8.1. Các triệu chứng

- Không kết nối được backend hoặc không đọc/ghi state.
- State lock đang được giữ.
- State version hoặc schema không tương thích.
- State bị thiếu, hỏng hoặc có xung đột phiên bản.
- Workspace hoặc state key không tồn tại.
- Provider không thể ánh xạ resource trong state với tài nguyên thực tế.

### 8.2. Kiểm tra trước khi sửa

- Xác minh backend config, workspace và state key.
- Kiểm tra quyền đọc/ghi backend và khóa mã hóa nếu có.
- Kiểm tra pipeline khác có đang chạy hay không.
- Xác minh lock ID và tiến trình đang giữ lock.
- Đọc log backend và lịch sử phiên bản state.
- Kiểm tra phiên bản Terraform đang dùng.

Không dùng force-unlock chỉ vì muốn bỏ qua lỗi lock. Trước tiên phải xác minh tiến trình giữ lock đã kết thúc và không có apply đang chạy. Force-unlock sai có thể cho phép hai tiến trình cùng ghi state.

### 8.3. Không xóa hoặc sửa state để làm mất thông báo lỗi

State pull, state push, state rm và các lệnh chỉnh sửa state có thể ảnh hưởng nghiêm trọng tới cách Terraform quản lý tài nguyên. Chỉ sử dụng khi đã xác định rõ nguyên nhân, có bản sao lưu và quy trình review phù hợp.

Nếu tài nguyên đã tồn tại nhưng state mất ánh xạ, có thể cần import. Nếu địa chỉ resource thay đổi do refactor, có thể cần moved block hoặc state mv. Nếu state chỉ chưa phản ánh thay đổi ngoài luồng, refresh-only có thể phù hợp. Mỗi tình huống cần cách xử lý riêng.

## 9. Lỗi dependency và thứ tự triển khai

Một resource có thể phụ thuộc vào mạng, identity, secret, database hoặc một module khác. Nếu dependency chưa sẵn sàng, thao tác tạo resource có thể thất bại dù cấu hình riêng lẻ hợp lệ.

Triệu chứng:

- Resource báo endpoint hoặc subnet không tồn tại.
- Role vừa tạo chưa được hệ thống nhận diện.
- Dịch vụ chưa sẵn sàng khi resource phụ thuộc bắt đầu tạo.
- Module downstream nhận output rỗng hoặc chưa có giá trị.
- Tạo tài nguyên thất bại do dependency bị xóa hoặc thay thế đồng thời.

Cách xử lý:

1. Đọc dependency graph và tham chiếu giữa các resource.
2. Xác minh dependency tồn tại và đạt trạng thái sẵn sàng.
3. Kiểm tra provider/API có eventual consistency hay không.
4. Dùng waiter hoặc readiness check có timeout thay vì sleep tùy tiện.
5. Xem plan để kiểm tra thứ tự create/update/destroy.
6. Chạy lại bước phụ thuộc sau khi trạng thái nền tảng đã được xác minh.

Không thêm depends_on rộng khắp chỉ để che lỗi thứ tự. Phụ thuộc nên thể hiện quan hệ thực tế; dependency không cần thiết có thể làm giảm khả năng chạy song song và khiến plan khó hiểu.

## 10. Ma trận lựa chọn cách xử lý

| Nhóm lỗi | Retry ngay? | Hành động ưu tiên | Khi nào cần dừng triển khai |
| --- | --- | --- | --- |
| Cấu hình | Không | Sửa mã hoặc input, chạy validate và plan lại | Khi chưa hiểu thay đổi hoặc plan có thao tác phá hủy |
| Xác thực | Chỉ sau khi cấp lại credential hợp lệ | Kiểm tra identity, token và trust policy | Khi không xác định được danh tính thực tế |
| Phân quyền | Không lặp cùng request | Kiểm tra scope và cấp quyền tối thiểu | Khi quyền cần thiết vượt chính sách hoặc không được phê duyệt |
| DNS/TLS/route | Sau khi xác minh nguyên nhân và kết nối ổn định | Sửa DNS, firewall, proxy, route hoặc chứng thư | Khi endpoint đích hoặc môi trường chưa xác minh |
| Quota/capacity | Không nếu điều kiện chưa đổi | Giảm concurrency, tăng quota hoặc đổi phương án | Khi không đủ sức chứa hoặc chi phí overlap vượt giới hạn |
| 409 conflict | Không lặp mù quáng | Kiểm tra trạng thái resource và thao tác cạnh tranh | Khi có tiến trình khác đang thay đổi cùng resource |
| 429 throttling | Có giới hạn và backoff | Giảm tốc độ, tuân thủ Retry-After | Khi tiếp tục vượt rate limit hoặc thời gian chờ vượt cửa sổ |
| 5xx/timeout | Có điều kiện | Kiểm tra trạng thái request, retry có giới hạn | Khi không biết thao tác ghi đã hoàn tất hay chưa |
| State/backend | Chỉ sau khi backend và lock ổn định | Xác minh state, lock, quyền và backup | Khi state có nguy cơ xung đột hoặc không xác định được tiến trình đang chạy |
| Dependency | Sau khi dependency sẵn sàng | Sửa thứ tự, readiness hoặc cấu hình phụ thuộc | Khi resource nền chưa ổn định hoặc bị thay đổi đồng thời |

Ma trận này là hướng dẫn ban đầu. Người vận hành cần dựa vào thông báo cụ thể, tài liệu provider và chính sách môi trường để quyết định.

## 11. Quy trình xử lý sự cố IaC từ đầu đến cuối

Một runbook cơ bản có thể triển khai theo trình tự:

1. **Tiếp nhận cảnh báo:** ghi nhận job, môi trường, thời điểm và người chịu trách nhiệm.
2. **Đánh giá mức độ ảnh hưởng:** xác định dịch vụ có gián đoạn, dữ liệu có nguy cơ hoặc thay đổi có thể tiếp tục lan rộng không.
3. **Dừng thay đổi cạnh tranh:** tạm dừng pipeline khác đang thao tác cùng state hoặc tài nguyên nếu cần.
4. **Bảo toàn bằng chứng:** lưu log, plan, request ID, phiên bản công cụ và audit event; loại bỏ secret khỏi bản chia sẻ.
5. **Xác minh đích và danh tính:** backend, workspace, account, region và role.
6. **Phân loại lỗi:** cấu hình, quyền, mạng, quota, API/provider, state hoặc dependency.
7. **Chọn biện pháp khắc phục:** sửa đúng nguyên nhân, không áp dụng retry hoặc cấp quyền rộng theo phản xạ.
8. **Đánh giá plan mới:** kiểm tra create, update, replace, destroy và ảnh hưởng dữ liệu.
9. **Phê duyệt và thực hiện:** dùng đúng danh tính, state và cửa sổ thay đổi.
10. **Xác minh sau khắc phục:** đọc trạng thái API, chạy plan tiếp theo và kiểm tra dịch vụ.
11. **Đóng sự cố:** ghi nguyên nhân gốc, biện pháp sửa, tài nguyên bị ảnh hưởng và hành động phòng ngừa.

~~~mermaid
flowchart TD
    A["Pipeline IaC báo lỗi"] --> B["Đánh giá tác động và dừng thay đổi cạnh tranh"]
    B --> C["Thu thập log, plan, request ID"]
    C --> D["Xác minh môi trường, backend và identity"]
    D --> E["Phân loại lỗi"]
    E --> F{"Nhóm lỗi"}
    F -->|Cấu hình| G["Sửa mã hoặc input"]
    F -->|Quyền| H["Sửa identity hoặc policy"]
    F -->|Mạng| I["Khôi phục kết nối"]
    F -->|Quota| J["Điều chỉnh capacity hoặc quota"]
    F -->|API/provider| K["Kiểm tra trạng thái và retry có điều kiện"]
    F -->|State/dependency| L["Phục hồi state hoặc dependency có kiểm soát"]
    G --> M["Plan và review lại"]
    H --> M
    I --> M
    J --> M
    K --> M
    L --> M
    M --> N["Apply theo phê duyệt"]
    N --> O["Xác minh hạ tầng và dịch vụ"]
    O --> P["Ghi nhận nguyên nhân và đóng sự cố"]
~~~

## 12. Ví dụ tổng hợp: tạo máy chủ thất bại do nhiều lớp lỗi

Giả sử pipeline cần tạo một máy chủ trong subnet riêng nhưng apply thất bại. Log có thể cho thấy API trả lỗi khi tạo instance.

Nhóm điều tra theo thứ tự:

**Cấu hình:** xác minh instance type, image, subnet ID, region và biến đầu vào có hợp lệ không. Chạy validate và đọc plan.

**Danh tính/quyền:** xác định provider đang dùng role nào, role có quyền tạo instance, gắn network interface và đọc image không. Kiểm tra scope đúng account/project.

**Mạng:** nếu provider timeout khi gọi API, kiểm tra DNS, proxy, route và endpoint. Nếu API phản hồi rõ lỗi nghiệp vụ, không quy kết ngay là lỗi mạng.

**Quota/capacity:** kiểm tra quota instance, vCPU, IP trong subnet và khả năng cung cấp loại máy ở zone đã chọn.

**API/provider:** đọc status code, request ID và thông báo dịch vụ. Nếu là 429, giảm concurrency và backoff; nếu là 409, kiểm tra resource hoặc thao tác trùng; nếu là 5xx, truy vấn trạng thái instance trước khi retry.

**State:** nếu apply đã tạo một số resource phụ trợ trước khi thất bại, đọc state và truy vấn API để biết phần nào đã tồn tại. Không xóa state hoặc chạy apply lặp lại khi chưa biết trạng thái thực tế.

Sau khi sửa nguyên nhân, tạo plan mới và review toàn bộ thao tác. Chỉ apply khi xác nhận đúng môi trường và không có thao tác phá hủy ngoài dự kiến. Cuối cùng, kiểm tra instance, network interface, route, security group và health check.

## 13. Ghi nhận sự cố và ngăn tái diễn

Sau khi khôi phục, cần chuyển kinh nghiệm thành cải tiến có thể kiểm tra:

- Thêm validation cho input từng gây lỗi.
- Cập nhật module hoặc provider khi lỗi do schema hoặc bug đã biết.
- Thêm policy hoặc kiểm tra quyền trước plan/apply.
- Thêm kiểm tra DNS, endpoint hoặc kết nối trong bước preflight.
- Theo dõi quota và capacity trước khi tạo hoặc thay thế tài nguyên.
- Giới hạn concurrency và bổ sung retry/backoff cho lỗi tạm thời.
- Bổ sung readiness check cho dependency có eventual consistency.
- Cải thiện cảnh báo khi state lock hoặc backend gặp sự cố.
- Cập nhật runbook với request ID, dấu hiệu nhận biết và cách khắc phục.

Một báo cáo sự cố nên nêu tác động, timeline, nguyên nhân gốc, cách khôi phục, bằng chứng xác minh và hành động phòng ngừa. Không ghi secret hoặc dữ liệu nhạy cảm vào báo cáo.

## 14. Checklist trước khi retry hoặc apply lại

- Đã xác định bước và resource gây lỗi chưa?
- Có biết thao tác ghi trước đó đã hoàn tất một phần hay chưa?
- Backend, workspace, account, region và identity có đúng không?
- Log và request ID đã được lưu an toàn chưa?
- Lỗi thuộc cấu hình, quyền, mạng, quota, API/provider, state hay dependency?
- Điều kiện gây lỗi đã thực sự thay đổi chưa?
- Retry có giới hạn, backoff và kiểm tra trạng thái trước khi gửi lại không?
- State lock và tiến trình cạnh tranh đã được kiểm tra chưa?
- Plan mới có thao tác replace hoặc destroy ngoài dự kiến không?
- Credential và quyền có còn hợp lệ, đúng scope và không bị lộ không?
- Sau khi khắc phục có kiểm tra API, tài nguyên và dịch vụ không?
- Nguyên nhân gốc và biện pháp phòng ngừa đã được ghi nhận chưa?

## Kết luận

Lỗi trong pipeline IaC cần được phân loại theo lớp trước khi xử lý. Lỗi cấu hình thường cần sửa mã hoặc input; lỗi xác thực và phân quyền cần kiểm tra identity, token và scope; lỗi mạng cần kiểm tra DNS, route, proxy và TLS; lỗi quota cần đánh giá giới hạn cùng capacity; lỗi API/provider cần đọc status, request ID và trạng thái thao tác; lỗi state/backend cần bảo vệ state và xác minh lock.

Retry chỉ phù hợp khi nguyên nhân có tính tạm thời và trạng thái của thao tác trước đã được xác định. Với lỗi ghi hoặc timeout, cần kiểm tra tài nguyên thực tế trước khi gửi lại request. Sau khi sửa, tạo plan mới, review tác động, apply theo đúng quyền và xác minh hạ tầng lẫn dịch vụ. Cách làm này giúp khôi phục có kiểm soát, giảm sự cố lặp lại và giữ state cùng tài nguyên nhất quán.
