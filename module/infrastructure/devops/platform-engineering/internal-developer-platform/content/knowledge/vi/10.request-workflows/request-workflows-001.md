# Mô tả một hành động tự phục vụ bằng điều kiện, đầu vào và kết quả

Trong **Internal Developer Platform (IDP)**, lập trình viên thường muốn thực hiện một việc cụ thể: tạo dịch vụ mới, cấp cơ sở dữ liệu, mở môi trường thử nghiệm hoặc triển khai một phiên bản. Nếu mỗi việc đều phải mở ticket và trao đổi thủ công với đội hạ tầng, thời gian chờ tăng và mỗi nhóm có thể làm theo một cách khác nhau. IDP giải quyết vấn đề này bằng **hành động tự phục vụ** (self-service action): một thao tác có hợp đồng rõ ràng, được gọi từ portal, CLI hoặc API và được thực hiện thông qua lộ trình chuẩn (*golden path*).

Chương **Quy trình yêu cầu** tập trung vào câu hỏi cốt lõi: **ai được phép yêu cầu hành động nào, cần cung cấp thông tin gì, và làm thế nào biết kết quả đã thành công hoặc thất bại?** Mô tả tốt ba phần **điều kiện – đầu vào – kết quả** giúp người dùng biết trước mình sẽ nhận được gì, còn đội nền tảng có thể tự động hóa, kiểm soát và vận hành yêu cầu nhất quán.

## 1. Xem hành động tự phục vụ như một hợp đồng

Một hành động tự phục vụ không chỉ là nút “Tạo” trong giao diện hay một script chạy ở phía sau. Nó là **hợp đồng giữa người yêu cầu và nền tảng**, bao gồm:

| Thành phần | Câu hỏi phải trả lời | Ví dụ khi cấp PostgreSQL |
|---|---|---|
| Định danh và chủ sở hữu | Đây là hành động gì, phiên bản nào, ai duy trì? | `database.postgresql.create`, v1, Platform Team |
| Người yêu cầu | Ai có quyền khởi tạo? | Thành viên được ủy quyền của dịch vụ trong catalog |
| Điều kiện trước khi chạy | Khi nào yêu cầu hợp lệ và có thể thực hiện? | Dịch vụ tồn tại, môi trường hợp lệ, còn hạn mức tài nguyên |
| Đầu vào | Người dùng cần chọn hoặc khai báo gì? | Mã dịch vụ, môi trường, tên tài nguyên, cấu hình kích thước |
| Chính sách và phê duyệt | Quy tắc nào phải được tuân thủ? | Kích thước lớn trên staging cần người có thẩm quyền duyệt |
| Cách thực thi | Công việc chạy đồng bộ hay bất đồng bộ, ai xử lý? | Workflow cấp DB và đăng ký tài nguyên, chạy bất đồng bộ |
| Kết quả thành công | Dấu hiệu nào chứng minh mục tiêu đã đạt? | Có DB sẵn sàng, tham chiếu kết nối, chủ sở hữu và bản ghi catalog |
| Kết quả không thành công | Người dùng biết vì sao lỗi và làm gì tiếp? | Mã lỗi, bước thất bại, khả năng thử lại hoặc cần hỗ trợ |
| Vòng đời | Theo dõi, hủy, dọn dẹp và kiểm toán thế nào? | Mã yêu cầu, trạng thái, nhật ký kiểm toán, chính sách hết hạn |

Một hành động có thể xuất hiện ở nhiều kênh, nhưng **cùng một hợp đồng và cùng một quy tắc thực thi** phải áp dụng cho portal, CLI và API. Giao diện chỉ hỗ trợ nhập liệu; backend vẫn cần xác thực quyền và chính sách.

Hành động được liên kết với **service catalog** để biết dịch vụ, người sở hữu và tài nguyên liên quan; với **template** để dùng cấu hình chuẩn; với **self-service API** để nhận yêu cầu; và với **policy/guardrail** để ngăn những lựa chọn không hợp lệ. Nhờ vậy, IDP hoạt động như một sản phẩm nội bộ có trải nghiệm dự đoán được.

## 2. Mô tả điều kiện: khi nào được phép thực hiện?

“Điều kiện” không phải một danh sách lỗi chung chung. Cần phân biệt ba lớp kiểm tra:

1. **Điều kiện về danh tính và quyền:** người gọi đã đăng nhập, có quyền với dịch vụ hoặc môi trường mục tiêu, và không vượt phạm vi được ủy quyền.
2. **Điều kiện nghiệp vụ và hạ tầng:** dịch vụ có trong catalog, môi trường được hỗ trợ, tài nguyên còn hạn mức, phụ thuộc đã sẵn sàng, tên tài nguyên không trùng.
3. **Điều kiện chính sách:** cấu hình đáp ứng yêu cầu bảo mật, chi phí, phân vùng dữ liệu và quy trình phê duyệt. Chẳng hạn, cấu hình nhỏ trong `dev` được cấp tự động, còn cấu hình lớn trong `staging` phải được duyệt.

Cần mô tả điều kiện bằng quy tắc có thể kiểm tra, thay vì các câu mơ hồ như “người dùng phù hợp” hoặc “tài nguyên đủ”. Một mô tả tốt nêu rõ **đối tượng**, **phép kiểm tra**, **nguồn dữ liệu**, **thời điểm kiểm tra**, và **thông báo khi không đạt**.

| Mã điều kiện | Quy tắc minh họa | Nơi xác minh | Nếu không đạt |
|---|---|---|---|
| `SERVICE_EXISTS` | `serviceId` là dịch vụ đang hoạt động | Service catalog | Yêu cầu chọn hoặc đăng ký dịch vụ |
| `OWNERSHIP_VERIFIED` | Người gọi có quyền tạo tài nguyên cho dịch vụ | IAM và thông tin chủ sở hữu | Trả từ chối quyền, không tiết lộ dữ liệu nhạy cảm |
| `ENV_ALLOWED` | Môi trường thuộc danh sách hỗ trợ | Cấu hình nền tảng | Gợi ý môi trường hợp lệ |
| `QUOTA_AVAILABLE` | Tổng nhu cầu sau cấp phát không vượt quota | Quota service | Hiển thị hạn mức, gợi ý cấu hình nhỏ hơn |
| `APPROVAL_REQUIRED` | Cấu hình thuộc nhóm phải phê duyệt | Policy engine | Chuyển sang trạng thái chờ phê duyệt |

Điều kiện phải được **kiểm tra lại tại thời điểm thực thi hoặc trước thao tác cấp phát có tác động**, vì quota, quyền sở hữu và trạng thái hệ thống có thể thay đổi sau khi form được mở. Với kiểm tra quota và tài nguyên dùng chung, cần cơ chế giữ chỗ hoặc kiểm tra có tính nhất quán phù hợp để tránh hai yêu cầu cùng “nhìn thấy” một phần quota còn trống.

Phân biệt thêm:

- **Validation:** dữ liệu nhập đúng kiểu, đủ trường, đúng định dạng.
- **Authorization:** người gọi có quyền yêu cầu.
- **Policy/admission:** hành động với các đầu vào này có được cho phép hay phải phê duyệt.
- **Precondition:** trạng thái thực tế của các hệ thống phụ thuộc cho phép thực thi.

Những lớp này có thể chạy ở các bước khác nhau, nhưng đều phải có kết quả rõ ràng. Không được mặc định “đã nhập đúng form” đồng nghĩa với “được phép cấp phát”.

## 3. Mô tả đầu vào: yêu cầu tối thiểu nhưng đầy đủ

Đầu vào phải đủ để thực hiện hành động **mà không phải hỏi bổ sung qua tin nhắn**, đồng thời tránh bắt người dùng quyết định những chi tiết hạ tầng nền tảng đã có thể tiêu chuẩn hóa.

Với mỗi trường, nên xác định: tên và ý nghĩa, kiểu dữ liệu, bắt buộc hay tùy chọn, giá trị mặc định, tập giá trị hợp lệ, giới hạn, nguồn lấy dữ liệu, mức nhạy cảm, và quan hệ với trường khác.

| Trường ví dụ | Kiểu / ràng buộc | Lý do |
|---|---|---|
| `serviceId` | Bắt buộc; chọn từ service catalog | Gắn tài nguyên với dịch vụ và chủ sở hữu |
| `environment` | Bắt buộc; `dev` hoặc `staging` | Giới hạn phạm vi cấp phát |
| `resourceName` | Bắt buộc; tên chuẩn hóa và duy nhất trong phạm vi thích hợp | Định danh tài nguyên, tránh va chạm |
| `plan` | `small` hoặc `medium`; mặc định `small` | Dùng cấu hình chuẩn thay vì cho nhập tùy tiện CPU/RAM |
| `retentionDays` | Số nguyên 1–30; mặc định 7 | Có thời hạn dọn dẹp tài nguyên thử nghiệm |
| `reason` | Chuỗi ngắn; chỉ yêu cầu nếu chính sách cần phê duyệt | Giải thích mục đích xét duyệt |

**Nguyên tắc thiết kế đầu vào:**

- Ưu tiên **lựa chọn có kiểm soát** (từ catalog, danh sách môi trường, gói cấu hình) và **mặc định an toàn** để giảm sai sót.
- Chỉ yêu cầu thông tin có ảnh hưởng thực sự đến kết quả; lấy tên đội, chủ sở hữu hoặc thông số mạng mặc định từ hệ thống đáng tin cậy.
- Hiển thị trước vùng ảnh hưởng: môi trường mục tiêu, kích thước, thời hạn, chi phí ước tính nếu tính được, và yêu cầu phê duyệt.
- Không nhập mật khẩu, token hoặc khóa riêng tư trực tiếp qua form hoặc request body khi có thể sử dụng cơ chế quản lý secret và tham chiếu an toàn.
- Định nghĩa rõ sự khác biệt giữa “không truyền trường” và “truyền giá trị rỗng”; công bố mặc định theo từng phiên bản hợp đồng.
- Có thể kiểm tra tính tương thích giữa các trường, ví dụ `plan=medium` cùng `environment=staging` phải theo nhánh phê duyệt.

Một giao diện tốt giúp người dùng thấy lỗi ngay, nhưng **API phải tự kiểm tra lại toàn bộ đầu vào** để các lời gọi qua CLI hay automation cũng an toàn.

## 4. Mô tả kết quả: thành công phải kiểm chứng được

Kết quả cần nêu cả **trạng thái yêu cầu**, **tài nguyên hoặc thay đổi thực tế**, và **cách người dùng sử dụng hoặc khắc phục**. Hãy tách hai mốc:

- **Đã tiếp nhận (accepted):** nền tảng đã nhận một yêu cầu hợp lệ để xử lý; tài nguyên có thể **chưa được tạo**.
- **Hoàn tất (succeeded):** các điều kiện sau khi chạy (*postconditions*) đã được kiểm chứng, ví dụ database ở trạng thái sẵn sàng, được gắn owner, và tham chiếu kết nối truy cập được theo quyền đã cấu hình.

| Kết cục | Thông tin nên trả về | Việc tiếp theo của người dùng |
|---|---|---|
| Tiếp nhận | `requestId`, trạng thái, thời điểm tạo, URL theo dõi | Xem tiến độ hoặc chờ thông báo |
| Chờ phê duyệt | Vai trò/người phê duyệt, trạng thái, lý do chính sách | Bổ sung lý do nếu được yêu cầu |
| Thành công | ID tài nguyên, môi trường, owner, tham chiếu endpoint/secret, thời hạn, link catalog | Sử dụng hoặc quản lý tài nguyên |
| Bị từ chối | Mã điều kiện vi phạm và hướng dẫn phù hợp | Sửa yêu cầu hoặc xin quyền |
| Thất bại khi chạy | Mã lỗi, bước thất bại, `retryable`, tiến độ dọn dẹp, mã hỗ trợ | Thử lại có kiểm soát hoặc liên hệ vận hành |
| Đã hủy | Trạng thái hủy và số tài nguyên đã/đang được thu hồi | Kiểm tra ảnh hưởng và tạo yêu cầu mới nếu cần |

Trạng thái `FAILED` **không tự động có nghĩa mọi tác động đã được hoàn tác**. Một workflow có thể đã tạo xong database nhưng thất bại khi ghi catalog hoặc cấu hình mạng. Vì vậy, hợp đồng phải công bố cách **bù trừ/dọn dẹp**, trạng thái tài nguyên còn sót, và trách nhiệm xử lý. Không cam kết “nguyên tử” cho nhiều hệ thống nếu chưa thực sự bảo đảm được tính chất đó.

Kết quả trả về nên là **tham chiếu** đến secret trong hệ thống quản lý bí mật, thay vì trả mật khẩu vào response, log hay thông báo. Người dùng có thể xem tình trạng và truy cập tài nguyên thông qua cơ chế phân quyền hiện hành.

## 5. Ví dụ xuyên suốt: yêu cầu cấp PostgreSQL cho một dịch vụ

Giả sử IDP có hành động **“Cấp PostgreSQL cho dịch vụ”** phục vụ môi trường `dev` và `staging`. Người dùng chọn dịch vụ đã đăng ký, chọn gói chuẩn rồi gửi yêu cầu. Đội nền tảng định nghĩa hợp đồng minh họa sau.

> **Lưu ý:** YAML dưới đây là **đặc tả khái niệm** để minh họa hợp đồng, không phải schema chính thức có thể áp dụng trực tiếp vào một công cụ IDP cụ thể.

~~~yaml
action:
  id: database.postgresql.create
  version: 1
  title: "Cấp PostgreSQL cho dịch vụ"
  ownerTeam: platform-team
  execution: asynchronous
  idempotency: client-request-key

conditions:
  - code: SERVICE_EXISTS
    rule: "serviceId tồn tại trong service catalog"
  - code: OWNERSHIP_VERIFIED
    rule: "người gọi được ủy quyền cho serviceId"
  - code: ENV_ALLOWED
    rule: "environment thuộc dev hoặc staging"
  - code: QUOTA_AVAILABLE
    rule: "quota còn đủ cho plan được chọn"

inputs:
  serviceId:
    type: string
    required: true
    source: service-catalog
  resourceName:
    type: string
    required: true
    pattern: "^[a-z][a-z0-9-]{2,30}$"
  environment:
    type: string
    required: true
    enum: [dev, staging]
  plan:
    type: string
    enum: [small, medium]
    default: small
  retentionDays:
    type: integer
    minimum: 1
    maximum: 30
    default: 7

policies:
  - rule: "plan == medium && environment == staging"
    decision: require-approval
  - rule: "mọi tài nguyên phải có owner và thời hạn dọn dẹp"
    decision: enforce

execution:
  steps:
    - validate-and-authorize
    - evaluate-policy-and-approval
    - reserve-quota
    - provision-database
    - configure-access-and-backups
    - register-resource-in-catalog
    - verify-postconditions
  onFailure: "ghi nhận tài nguyên đã tạo; thử bù trừ hoặc chuyển xử lý"
  onCancel: "dừng bước có thể hủy, xử lý tài nguyên còn lại"

results:
  success:
    - resourceId
    - environment
    - endpointRef
    - secretRef
    - catalogUrl
    - expiresAt
  failure:
    - errorCode
    - message
    - retryable
    - cleanupStatus
~~~

### 5.1. Yêu cầu từ portal hoặc API

Một request có thể được tạo bằng API tương đương (đường dẫn và payload chỉ mang tính minh họa):

~~~http
POST /v1/actions/database.postgresql.create/requests
Authorization: Bearer <access-token>
Idempotency-Key: 0f7b8d9c-request-unique
Content-Type: application/json

{
  "serviceId": "billing-api",
  "resourceName": "billing-report-db",
  "environment": "dev",
  "plan": "small",
  "retentionDays": 7
}
~~~

Server xác minh danh tính từ access token; **không tin trường người gửi tự khai là owner**. Với workflow bất đồng bộ, API có thể phản hồi:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_1042
Content-Type: application/json

{
  "requestId": "req_1042",
  "status": "QUEUED",
  "statusUrl": "/v1/requests/req_1042"
}
~~~

`202 Accepted` chỉ xác nhận request đã được nhận để xử lý. Sau khi workflow hoàn tất và kiểm tra trạng thái tài nguyên, truy vấn `GET /v1/requests/req_1042` có thể nhận:

~~~json
{
  "requestId": "req_1042",
  "status": "SUCCEEDED",
  "result": {
    "resourceId": "pg_billing_report_dev",
    "serviceId": "billing-api",
    "environment": "dev",
    "endpointRef": "catalog://resources/pg_billing_report_dev",
    "secretRef": "secrets://billing-api/dev/report-db",
    "expiresAt": "2027-01-15T00:00:00Z"
  }
}
~~~

Ví dụ ngày hết hạn ở trên chỉ minh họa **định dạng kết quả**; hệ thống thật phải tính `expiresAt` từ thời điểm cấp phát, chính sách retention và múi giờ xác định. Để hỗ trợ kiểm tra, request cần có mã tương quan trong log/trace; thông tin audit ghi được người gọi, hành động, phiên bản hợp đồng, thời điểm, quyết định chính sách và kết quả mà không lộ secret.

### 5.2. Vòng đời của một request

~~~mermaid
flowchart TD
    A["RECEIVED: Nhận yêu cầu"] --> B["VALIDATING: Kiểm tra đầu vào, quyền, quota"]
    B -->|Không hợp lệ| R["REJECTED: Mã lỗi và hướng dẫn sửa"]
    B -->|Hợp lệ| C{"Cần phê duyệt?"}
    C -->|Có| D["WAITING_APPROVAL"]
    D -->|Từ chối hoặc hết hạn| R
    D -->|Được duyệt| E["QUEUED"]
    C -->|Không| E
    E --> F["RUNNING: Cấp phát và đăng ký"]
    F -->|Kiểm tra kết quả đạt| G["SUCCEEDED"]
    F -->|Lỗi| H["FAILED: Ghi lỗi, xử lý bù trừ"]
    E -->|Hủy hợp lệ| I["CANCELLED"]
    F -->|Yêu cầu hủy và có thể dừng| I
~~~

Đây là một **mô hình trạng thái tham khảo**, không phải bộ trạng thái bắt buộc cho mọi nền tảng. Trong triển khai thực tế, cần xác định chuyển trạng thái hợp lệ, quyền hủy, thời điểm hết hạn phê duyệt, và trường hợp đang thực thi không thể hủy ngay.

Các điểm vận hành cần ghi ngay trong hợp đồng:

- **Idempotency:** gửi lại cùng `Idempotency-Key` với cùng payload trong phạm vi lưu khóa phải trả cùng yêu cầu/kết quả; dùng lại khóa với payload khác cần báo xung đột. Đảm bảo này phụ thuộc kho lưu khóa và phạm vi/thời gian hiệu lực được công bố.
- **Retry:** lỗi tạm thời có thể thử lại với backoff và giới hạn lần thử; mỗi bước gây tác động cũng phải chống tạo trùng. Lỗi quyền, chính sách hoặc dữ liệu sai thường không phù hợp để thử lại tự động.
- **Timeout:** phân biệt thời hạn chờ tiếp nhận, thời hạn phê duyệt và thời gian tối đa chạy workflow. Hết thời gian phải báo trạng thái đủ chính xác để biết tài nguyên đã cấp một phần hay chưa.
- **Concurrency:** tránh hai yêu cầu tạo cùng tài nguyên hoặc cùng tranh quota bằng khóa, phiên bản trạng thái hoặc cơ chế đặt chỗ phù hợp.
- **Cancellation và cleanup:** hủy có thể yêu cầu thu hồi tài nguyên đã cấp, nhưng phải xử lý cẩn thận nếu có nguy cơ xóa dữ liệu đã được sử dụng; có nhật ký và quy trình xử lý thủ công khi bù trừ thất bại.

### 5.3. Kết quả thành công đo bằng điều kiện sau thực thi

Chỉ nên chuyển `SUCCEEDED` khi toàn bộ tiêu chí bắt buộc được kiểm chứng, ví dụ:

1. PostgreSQL tồn tại ở môi trường được yêu cầu và đã đạt kiểm tra sẵn sàng.
2. Chính sách truy cập, network boundary và backup chuẩn đã được áp dụng thành công.
3. Tài nguyên gắn đúng `serviceId`, owner và thời hạn; bản ghi service catalog tìm thấy được.
4. Tham chiếu endpoint/secret hợp lệ và được phân quyền đúng; không rò rỉ giá trị secret.
5. Hệ thống ghi request ID, kết quả kiểm tra, người yêu cầu và các mốc trạng thái để có thể truy vết.

“Lệnh tạo tài nguyên trả về mã thành công” chỉ là **một bước**, chưa đủ chứng minh tất cả điều kiện sau thực thi đã đạt. Trong hệ thống có tính nhất quán cuối cùng, workflow cần chờ/truy vấn trạng thái tới ngưỡng hợp lý rồi quyết định `SUCCEEDED` hoặc công bố trạng thái đang xử lý/lỗi.

## 6. Từ hợp đồng đến trải nghiệm người dùng

Một hành động tự phục vụ tốt có ba thời điểm cần truyền đạt thông tin:

| Thời điểm | Người dùng cần thấy | Nền tảng cần bảo đảm |
|---|---|---|
| **Trước khi gửi** | Mục đích, điều kiện, quyền, trường nhập, mặc định, ảnh hưởng, phê duyệt | Tài liệu và form nhất quán với policy và API |
| **Trong khi xử lý** | Mã request, trạng thái từng giai đoạn, mốc thời gian, lý do chờ, quyền hủy | Workflow có trạng thái bền vững, log/trace và xử lý retry |
| **Sau khi xử lý** | Tài nguyên, đường dẫn catalog, cách kết nối, mã lỗi hoặc phương án phục hồi | Postconditions được kiểm tra, audit hoàn chỉnh, ownership rõ ràng |

Portal có thể giúp người dùng chọn `serviceId` từ service catalog, khởi tạo form từ template và đưa liên kết sang trang quản lý kết quả. CLI và API phải trả thông tin tương đương để automation hoặc pipeline vẫn dùng được. Khi thay đổi input bắt buộc hoặc ý nghĩa kết quả, cần **quản lý phiên bản hợp đồng**, tương thích ngược khi có thể và thông báo chuyển đổi đến người dùng.

## 7. Viết tiêu chí chấp nhận và kiểm thử theo hợp đồng

Có thể chuyển mô tả điều kiện – đầu vào – kết quả thành tiêu chí kiểm chứng:

| Tình huống | Điều kiện/đầu vào | Kết quả mong đợi |
|---|---|---|
| Luồng chuẩn | Owner hợp lệ, `dev`, `small`, quota đủ | Request được theo dõi; sau xử lý tài nguyên đạt postconditions và hiện trong catalog |
| Sai input | `retentionDays = 90` | Từ chối kèm lỗi trường cụ thể; không cấp tài nguyên |
| Không có quyền | Người gọi không sở hữu dịch vụ | Từ chối quyền; không chạy tác vụ cấp phát |
| Cần phê duyệt | `staging` và `medium` | `WAITING_APPROVAL`; chưa cấp phát trước khi được duyệt |
| Hết quota | Nhu cầu vượt hạn mức tại thời điểm cấp phát | Không cấp vượt quota; thông báo hạn mức và hướng xử lý |
| Gửi trùng | Gửi lại cùng key và cùng payload | Không tạo database thứ hai; tham chiếu request trước đó |
| Lỗi giữa chừng | DB tạo thành công nhưng ghi catalog thất bại | Báo thất bại/đang khắc phục; có trạng thái cleanup và dữ liệu để xử lý |
| Hoàn thành | API cấp phát trả thành công nhưng DB chưa sẵn sàng | Chưa công bố `SUCCEEDED` cho tới khi đạt postconditions |
| Hủy yêu cầu | Hủy trong trạng thái hỗ trợ hủy | Trạng thái và tác động/dọn dẹp được công bố chính xác |

Kiểm thử nên bao phủ **cùng một policy qua portal, CLI và API**, các trường hợp cạnh tranh, mất kết nối và retry, cùng khả năng audit. Mọi trường hợp đều đối chiếu với một hợp đồng đã công bố thay vì phụ thuộc vào cách một giao diện đang hiển thị.

## 8. Vận hành và cải tiến như một sản phẩm nội bộ

Hành động tự phục vụ là một khả năng được **đội nền tảng sở hữu và duy trì**. Để biết nó có thực sự giảm ma sát cho lập trình viên, nên đo:

- **Tỷ lệ hoàn tất thành công** theo từng hành động, phiên bản và môi trường; phân biệt lỗi input/quyền/chính sách với lỗi hạ tầng.
- **Thời gian từ gửi yêu cầu đến tài nguyên sẵn sàng** (chẳng hạn p50/p95), đồng thời tách thời gian chờ phê duyệt và thời gian chạy.
- **Tỷ lệ phải hỗ trợ thủ công**, tỷ lệ yêu cầu bị bỏ dở, số lần retry và số trường hợp cleanup không hoàn tất.
- **Mức độ sử dụng và chất lượng trải nghiệm:** có bao nhiêu nhóm dùng template/lộ trình chuẩn, người dùng có tìm được hành động và hiểu thông báo lỗi không.
- **Hiệu quả guardrail:** số lần bị từ chối đúng chính sách, các trường hợp cấu hình sai được ngăn chặn, nhưng cũng theo dõi các chính sách gây cản trở không cần thiết.

Các số đo cần có định nghĩa và phạm vi rõ ràng. Ví dụ “tỷ lệ thành công 99%” sẽ gây hiểu nhầm nếu loại bỏ tất cả request lỗi quyền hoặc không tính workflow đang treo. Kết hợp số liệu hệ thống với phản hồi của lập trình viên để ưu tiên cải tiến contract, form, template và quy trình.

## 9. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Chỉ viết hướng dẫn “bấm nút và đợi” | Không có tiêu chí kiểm tra hay API contract | Ghi rõ preconditions, input schema, postconditions và state |
| Chỉ kiểm tra quyền trên portal | CLI/API có thể vượt qua guardrail | Kiểm tra quyền và policy ở backend tại thời điểm phù hợp |
| Cho nhập mọi cấu hình hạ tầng | Phức tạp, thiếu tiêu chuẩn, dễ vượt chính sách | Cung cấp các gói cấu hình chuẩn và giới hạn rõ |
| Trả `success` ngay khi job được đưa vào queue | Người dùng tưởng tài nguyên đã sẵn sàng | Phân biệt `ACCEPTED/QUEUED` với `SUCCEEDED` |
| Retry tạo thêm tài nguyên | Phát sinh trùng lặp và chi phí | Idempotency key và các bước thực thi có khả năng chạy lại an toàn |
| Gộp mọi thất bại thành “Internal error” | Không biết sửa đầu vào, xin quyền hay báo vận hành | Mã lỗi ổn định, thông tin đủ hành động và mã theo dõi |
| Bỏ qua tài nguyên cấp phát dở dang | Rò rỉ tài nguyên và khó kiểm soát chi phí | Theo dõi side effect, bù trừ, cảnh báo và cleanup |
| Không gắn owner/catalog khi cấp tài nguyên | Tài nguyên trở nên vô chủ | Bắt buộc đăng ký catalog và xác minh ownership |

## 10. Mẫu mô tả ngắn để áp dụng cho hành động khác

Khi xây dựng hành động “Tạo dịch vụ từ template”, “Cấp namespace”, “Tạo preview environment” hay “Triển khai lên staging”, có thể khởi đầu từ khung sau:

~~~text
Tên hành động và phiên bản:
Mục tiêu của người dùng:
Đội sở hữu / kênh hỗ trợ:
Ai được yêu cầu:
Điều kiện trước khi gửi và trước khi chạy:
Các đầu vào (kiểu, bắt buộc, mặc định, ràng buộc):
Quy tắc phê duyệt / chi phí / bảo mật:
Các bước thực hiện và phụ thuộc:
Trạng thái có thể xuất hiện, điều kiện chuyển trạng thái:
Kết quả thành công và cách kiểm chứng:
Kết quả thất bại, mã lỗi, cách thử lại:
Idempotency, timeout, hủy, cleanup:
Đường dẫn kết quả trong service catalog và audit:
Chỉ số theo dõi trải nghiệm và vận hành:
~~~

Một **hợp đồng tự phục vụ rõ ràng** cho phép lập trình viên dự đoán được yêu cầu của mình sẽ diễn ra thế nào, trong khi đội nền tảng có thể triển khai cùng một workflow chuẩn cho nhiều nhóm. Khi **điều kiện được thực thi**, **đầu vào có schema và mặc định hợp lý**, **kết quả có thể kiểm chứng**, IDP mới thực sự cung cấp self-service đáng tin cậy và có thể cải tiến liên tục.
