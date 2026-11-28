# API version

Một sản phẩm có thể cung cấp API cho ứng dụng web, ứng dụng di động, đối tác và các hệ thống nội bộ. Theo thời gian, cấu trúc dữ liệu, quy tắc nghiệp vụ và cơ chế bảo mật của API sẽ thay đổi. Để hỗ trợ các client chưa thể nâng cấp cùng lúc, tổ chức thường duy trì nhiều phiên bản API song song. Cách làm này giúp tương thích, nhưng cũng làm tăng số endpoint và luồng xử lý cần được bảo vệ.

**API version (phiên bản API)** là cách xác định một tập hợp hợp đồng giao tiếp mà client và server cùng tuân theo, bao gồm đường dẫn, phương thức, cấu trúc request/response, quy tắc nghiệp vụ và hành vi lỗi. Một phiên bản có thể được thể hiện trong URL, header, media type hoặc cơ chế định tuyến khác.

Trong quản lý attack surface, mỗi phiên bản API đang hoạt động là một phần của bề mặt tiếp xúc. Phiên bản cũ có thể vẫn được truy cập qua Internet, dùng cơ chế xác thực đã lỗi thời, thiếu kiểm tra quyền được bổ sung ở phiên bản mới hoặc trả về nhiều dữ liệu hơn cần thiết. Vì vậy, cần kiểm kê phiên bản, xác định owner, so sánh kiểm soát giữa các phiên bản và quản lý vòng đời từ khi phát hành đến khi ngừng hỗ trợ.

## 1. Vì sao phiên bản API ảnh hưởng đến bảo mật?

API là hợp đồng giữa các thành phần. Khi hợp đồng thay đổi, cả bề mặt tấn công cũng có thể thay đổi:

- Một endpoint mới có thể tạo thêm điểm vào hoặc chức năng nhạy cảm.
- Một trường response mới có thể làm lộ dữ liệu nếu kiểm soát quyền không được cập nhật.
- Một phiên bản cũ có thể giữ lại cách xác thực, phân quyền hoặc xử lý lỗi đã không còn phù hợp.
- Một gateway có thể định tuyến phiên bản mới qua middleware bảo mật nhưng phiên bản cũ đi qua đường xử lý khác.
- Client cũ có thể tiếp tục gọi endpoint mà đội ngũ nghĩ rằng đã ngừng sử dụng.
- Một thay đổi về schema có thể làm lộ trường nội bộ hoặc cho phép client ghi vào thuộc tính không được phép.

Do đó, số lượng phiên bản đang được hỗ trợ, mức độ khác biệt giữa chúng và cách định tuyến đều ảnh hưởng trực tiếp đến khả năng quản lý attack surface.

### 1.1. API contract bao gồm những gì?

Một API contract không chỉ là danh sách URL. Nó thường xác định:

- Endpoint và HTTP method.
- Path parameter, query parameter, header và request body.
- Kiểu dữ liệu, trường bắt buộc, giá trị mặc định và giới hạn.
- Cấu trúc response và mã lỗi.
- Cơ chế xác thực và yêu cầu token.
- Quy tắc phân quyền trên chức năng, đối tượng và tenant.
- Quy tắc pagination, lọc, sắp xếp và giới hạn request.
- Hành vi idempotency, retry và xử lý trạng thái.
- Điều kiện tương thích và thời điểm hỗ trợ.

Khi rà soát bảo mật, cần so sánh toàn bộ hợp đồng và hành vi thực tế của các phiên bản, không chỉ so sánh chuỗi URL.

## 2. Các cách đánh số và định tuyến phiên bản

Không có một cách versioning duy nhất phù hợp cho mọi hệ thống. Điều quan trọng là cách chọn phiên bản phải rõ ràng, nhất quán và có thể quan sát.

### 2.1. Version trong URL path

Ví dụ:

~~~text
GET /api/v1/customers/123
GET /api/v2/customers/123
~~~

Ưu điểm:

- Dễ nhìn thấy phiên bản trong log, tài liệu và cấu hình gateway.
- Dễ định tuyến và quản lý chính sách theo phiên bản.
- Client có thể chọn phiên bản một cách tường minh.

Điểm cần lưu ý:

- Các route của phiên bản cũ vẫn có thể tồn tại và bị truy cập trực tiếp.
- Có thể phát sinh nhiều route trùng chức năng nhưng khác cách triển khai.
- Cần bảo đảm middleware xác thực, phân quyền và giới hạn request được áp dụng đồng nhất.

### 2.2. Version trong header

Client gửi thông tin phiên bản qua header riêng hoặc header được quy định trong hợp đồng.

Ví dụ:

~~~http
GET /api/customers/123 HTTP/1.1
Host: api.example.com
API-Version: 2
~~~

Ưu điểm là URL không cần thay đổi khi chuyển phiên bản. Tuy nhiên, phiên bản không thể hiện rõ trong URL; log, cache và gateway phải nhận biết header này. Nếu cache key hoặc chính sách định tuyến bỏ qua header, response của một phiên bản có thể bị trả cho client dùng phiên bản khác.

### 2.3. Version qua media type hoặc content negotiation

Client và server có thể dùng header Accept hoặc Content-Type để biểu diễn định dạng và phiên bản representation.

Ví dụ:

~~~http
Accept: application/vnd.example.customer-v2+json
~~~

Cách này có thể phù hợp khi các phiên bản chủ yếu khác nhau về representation. Cần bảo đảm server xử lý đúng negotiation, từ chối media type không hỗ trợ và ghi nhận phiên bản thực tế được chọn.

### 2.4. Version qua query parameter

Ví dụ:

~~~text
GET /api/customers/123?api_version=2
~~~

Cách này dễ triển khai trong một số hệ thống, nhưng cần đặc biệt chú ý cache, log và quy tắc mặc định. Nếu bỏ qua parameter hoặc dùng giá trị mặc định ngoài dự kiến, client có thể nhận hợp đồng khác với điều họ mong muốn.

### 2.5. So sánh cách biểu diễn phiên bản

| Cách biểu diễn | Ưu điểm | Rủi ro cần quản lý |
|---|---|---|
| URL path | Rõ ràng, dễ định tuyến và quan sát | Route cũ vẫn có thể truy cập; cần đồng nhất middleware |
| Header | URL ổn định, linh hoạt | Cache và gateway phải xét header; phiên bản khó thấy trong URL |
| Media type | Phù hợp thay đổi representation | Negotiation phức tạp; cần xử lý rõ media type không hỗ trợ |
| Query parameter | Dễ thêm vào endpoint hiện có | Giá trị mặc định, cache key và log có thể không nhất quán |

Chọn một quy ước chính cho API công khai và ghi rõ trong tài liệu. Nếu phải hỗ trợ nhiều cách chọn phiên bản, cần định nghĩa thứ tự ưu tiên và hành vi khi client gửi giá trị mâu thuẫn.

## 3. Phân biệt API version với các khái niệm gần nhau

- **API version:** phiên bản của hợp đồng hoặc hành vi mà client sử dụng.
- **Application release:** phiên bản phát hành của ứng dụng hoặc dịch vụ backend. Một backend release có thể phục vụ nhiều API version.
- **Schema version:** phiên bản cấu trúc dữ liệu hoặc message. Schema có thể thay đổi độc lập với API contract.
- **Protocol version:** phiên bản của giao thức nền, ví dụ HTTP hoặc TLS.
- **Endpoint revision:** thay đổi riêng của một endpoint hoặc một nhóm chức năng; không nhất thiết là phiên bản API mới.

Không nên suy ra API version từ số phiên bản của backend. Một backend có thể triển khai đồng thời v1 và v2; ngược lại, một API version có thể chạy trên nhiều release backend.

## 4. Nhiều phiên bản tạo ra những vùng rủi ro nào?

### 4.1. Kiểm soát bảo mật không đồng nhất

Phiên bản mới có thể được bổ sung xác thực mạnh, kiểm tra quyền trên từng đối tượng, giới hạn request hoặc lọc trường response. Nếu phiên bản cũ không được cập nhật tương ứng, nó có thể trở thành đường vòng để tiếp cận cùng dữ liệu hoặc chức năng.

Ví dụ, v2 kiểm tra người dùng có quyền trên từng hóa đơn, còn v1 chỉ xác nhận người dùng đã đăng nhập. Nếu cả hai cùng truy cập một kho dữ liệu, v1 có thể cho phép truy cập vượt quyền.

### 4.2. Phiên bản cũ bị bỏ quên

Một phiên bản được đánh dấu deprecated trong tài liệu vẫn có thể hoạt động trên gateway, load balancer hoặc backend. Nếu không có số liệu sử dụng và quy trình tắt rõ ràng, endpoint cũ có thể tồn tại nhiều năm.

### 4.3. Lộ dữ liệu do schema cũ

Phiên bản cũ có thể trả về nhiều trường hơn, bao gồm thuộc tính nội bộ, metadata vận hành hoặc thông tin không còn được phép chia sẻ. Việc ẩn trường ở frontend không bảo vệ response API.

### 4.4. Mass assignment và ghi thuộc tính không mong muốn

Khi schema request của phiên bản cũ cho phép bind trực tiếp JSON vào object nội bộ, client có thể gửi thêm thuộc tính mà giao diện không hiển thị. Nếu backend không dùng allowlist trường có thể ghi, client có thể thay đổi role, owner, trạng thái hoặc thuộc tính quản trị.

### 4.5. Định tuyến và cache không nhất quán

Gateway, reverse proxy và backend có thể hiểu phiên bản khác nhau nếu quy tắc chọn version không đồng nhất. Cache có thể trả response sai phiên bản nếu không đưa chiều version vào cache key khi cần.

### 4.6. Tích hợp và credential tồn tại lâu

Đối tác có thể dùng token hoặc API key chỉ được cấp cho phiên bản cũ. Nếu token đó có quyền rộng và không được thu hồi khi phiên bản ngừng hỗ trợ, đường truy cập cũ vẫn còn hiệu lực.

### 4.7. Khác biệt về xử lý lỗi và giới hạn

Phiên bản cũ có thể trả lỗi chi tiết hơn, thiếu rate limit, chấp nhận payload lớn hoặc cho phép truy vấn không giới hạn. Những khác biệt này có thể hỗ trợ dò tìm tài nguyên, lộ thông tin hoặc gây tiêu hao tài nguyên.

## 5. Xây dựng API version inventory

API inventory cần thể hiện phiên bản nào đang hoạt động, phiên bản được chọn như thế nào và mỗi phiên bản cung cấp những chức năng nào.

### 5.1. Trường thông tin cần có

| Trường | Mục đích |
|---|---|
| API name | Tên API hoặc sản phẩm |
| Version identifier | Phiên bản, ví dụ v1 hoặc v2 |
| Selection mechanism | URL, header, media type hoặc query |
| Base URL / route | Host và route thuộc phiên bản |
| Methods / operations | HTTP method và operation được công bố |
| Contract / schema | OpenAPI hoặc tài liệu schema tương ứng |
| Authentication | Cơ chế xác thực, issuer và loại credential |
| Authorization | Vai trò, scope, object-level và tenant checks |
| Data classification | Loại dữ liệu được đọc hoặc ghi |
| Exposure | Public, partner, internal hoặc admin |
| Consumers | Ứng dụng, đối tác và nhóm client đang sử dụng |
| Owner | Nhóm chịu trách nhiệm phiên bản |
| Lifecycle status | Active, deprecated, sunset hoặc retired |
| Rate / quota policy | Giới hạn request và chính sách sử dụng |
| Dependencies | Backend, service, database và tích hợp liên quan |
| Last observed | Thời điểm gần nhất ghi nhận traffic |
| Review evidence | Kết quả kiểm thử và ngày rà soát |

### 5.2. Ví dụ API version inventory

Ví dụ YAML minh họa:

~~~yaml
api_name: customer-api
version: v2
selection:
  type: url_path
  value: /api/v2
base_url: https://api.example.com
contract: openapi/customer-v2.yaml
exposure: public
authentication:
  type: oauth2
  issuer: approved-identity-provider
authorization:
  - customer:read
  - customer:update
  - object_level_check
data_classification:
  - confidential
owner: customer-platform-team
consumers:
  - web-app
  - mobile-app
lifecycle:
  status: active
  review_date: 2026-11-20
~~~

Ví dụ chỉ mô tả cấu trúc inventory. Không đưa token, client secret, private key hoặc dữ liệu khách hàng vào bản ghi.

### 5.3. Liên kết inventory với endpoint và asset

Mỗi API version nên được liên kết với:

- Hostname và domain công khai.
- Gateway, route và backend service.
- Danh sách endpoint, method và schema.
- Tài sản dữ liệu được đọc hoặc ghi.
- Tenant boundary và trust boundary liên quan.
- Danh tính máy, token scope và credential.
- Owner của API và owner của dữ liệu.
- Client đang sử dụng và nhà cung cấp phụ thuộc.

Liên kết này giúp xác định đường tấn công và phạm vi ảnh hưởng khi một phiên bản hoặc backend bị xâm phạm.

## 6. So sánh bảo mật giữa các phiên bản

Khi phát hành phiên bản mới, không nên chỉ kiểm thử phiên bản mới rồi giả định phiên bản cũ có mức bảo vệ tương đương. Cần so sánh có hệ thống.

### 6.1. Ma trận so sánh

| Hạng mục | Câu hỏi rà soát |
|---|---|
| Authentication | Các phiên bản có yêu cầu xác thực tương đương không? |
| Token validation | Issuer, audience, expiry, signature và algorithm có được xác minh nhất quán không? |
| Authorization | Có kiểm tra quyền trên từng operation và object không? |
| Tenant isolation | Truy vấn và response có giới hạn đúng tenant không? |
| Input validation | Kiểu, độ dài, miền giá trị và schema có được kiểm tra không? |
| Output filtering | Có trả trường nội bộ hoặc dữ liệu vượt quyền không? |
| Rate limiting | Có giới hạn theo client, user, token và tài nguyên không? |
| Error handling | Response lỗi có làm lộ stack trace hoặc thông tin nội bộ không? |
| Logging | Có ghi nhận version, actor, operation và kết quả một cách an toàn không? |
| Transport | TLS và cấu hình gateway có phù hợp không? |
| CORS | Origin và credential policy có giới hạn đúng không? |
| Lifecycle | Phiên bản có owner, ngày rà soát và kế hoạch sunset không? |

### 6.2. Kiểm soát dùng chung và kiểm soát riêng

Một số kiểm soát nên được dùng chung ở gateway hoặc middleware, ví dụ xác minh token, giới hạn request tổng thể và ghi nhận request ID. Những kiểm soát khác phải thực hiện tại backend vì phụ thuộc vào tài nguyên và nghiệp vụ, ví dụ quyền trên hóa đơn hoặc quan hệ tenant.

Không nên chỉ đặt toàn bộ bảo mật ở gateway. Backend vẫn cần xác minh context và quyền phù hợp với trách nhiệm của nó, đặc biệt khi có đường gọi nội bộ hoặc service-to-service.

### 6.3. Ngăn phiên bản cũ trở thành đường vòng

Khi có chức năng mới hoặc thay đổi chính sách, rà soát tất cả phiên bản đang hoạt động. Nếu v1 không thể đáp ứng yêu cầu bảo mật, cần giới hạn chức năng, chặn operation rủi ro hoặc lên kế hoạch ngừng hỗ trợ với thời hạn rõ ràng.

## 7. Quản lý schema và tương thích

Thay đổi API thường được chia thành thay đổi tương thích ngược và thay đổi phá vỡ tương thích. Tuy nhiên, một thay đổi được xem là tương thích về mặt kỹ thuật vẫn có thể ảnh hưởng bảo mật.

### 7.1. Thay đổi thường có thể tương thích

- Thêm endpoint mới không làm thay đổi endpoint hiện có.
- Thêm trường response tùy chọn không nhạy cảm và không phá vỡ client.
- Thêm giá trị enum nếu client được thiết kế để xử lý giá trị chưa biết.
- Bổ sung header hoặc metadata tùy chọn theo hợp đồng.

Mỗi thay đổi vẫn cần xem xét dữ liệu có được phép tiết lộ hay không, quyền có được áp dụng cho endpoint mới không và client có xử lý giá trị mới an toàn không.

### 7.2. Thay đổi có thể phá vỡ tương thích

- Xóa hoặc đổi tên endpoint, trường hoặc enum.
- Thay đổi kiểu dữ liệu hoặc ý nghĩa trường.
- Thay đổi xác thực, scope hoặc quyền bắt buộc.
- Thay đổi định dạng lỗi hoặc quy tắc pagination.
- Thay đổi mặc định khiến client nhận dữ liệu hoặc hành vi khác.

Thay đổi phá vỡ tương thích thường cần phiên bản mới hoặc một kế hoạch chuyển đổi có kiểm soát. Quyết định cần xét mức độ ảnh hưởng client và khả năng duy trì kiểm soát bảo mật.

### 7.3. Không để schema quyết định quyền một cách ngầm định

Schema mô tả dữ liệu có thể gửi hoặc nhận, nhưng không thay thế authorization. Backend nên dùng DTO hoặc allowlist trường có thể ghi; không bind trực tiếp request vào model nội bộ nếu có nguy cơ client thay đổi thuộc tính đặc quyền.

Response cũng cần được xây dựng theo quyền và mục đích. Không trả toàn bộ object rồi trông chờ client ẩn trường không cần thiết.

## 8. Vòng đời API version

Một phiên bản cần có vòng đời được quản lý rõ ràng:

| Trạng thái | Ý nghĩa | Trách nhiệm |
|---|---|---|
| Planned | Đang thiết kế hoặc chuẩn bị | Xác định owner, hợp đồng, threat model và kế hoạch kiểm thử |
| Preview / Beta | Cho phép thử nghiệm có giới hạn | Giới hạn client, dữ liệu và môi trường; ghi rõ mức hỗ trợ |
| Active | Được hỗ trợ chính thức | Duy trì bảo mật, tương thích, giám sát và tài liệu |
| Deprecated | Đã thông báo sẽ ngừng hỗ trợ | Hạn chế phát triển tính năng mới, hỗ trợ migration và theo dõi client còn dùng |
| Sunset scheduled | Đã xác định thời điểm ngừng phục vụ | Thông báo, kiểm tra mức sử dụng và chuẩn bị tắt |
| Retired | Không còn phục vụ | Chặn route, thu hồi credential và lưu bằng chứng đóng phiên bản |

Tên trạng thái có thể khác giữa các tổ chức, nhưng ý nghĩa, người quyết định và điều kiện chuyển trạng thái cần được định nghĩa.

### 8.1. Lập kế hoạch deprecation

Khi quyết định deprecated một phiên bản, cần:

1. Xác định owner và lý do ngừng hỗ trợ.
2. Thống kê client, đối tác và token còn sử dụng.
3. Đánh giá dữ liệu, chức năng và rủi ro nếu tiếp tục duy trì.
4. Chọn phiên bản thay thế và xác nhận các chức năng tương đương.
5. Công bố thời hạn, hướng dẫn migration và kênh hỗ trợ.
6. Theo dõi traffic theo version và consumer.
7. Xác nhận client đã chuyển hoặc có phương án ngoại lệ được phê duyệt.
8. Ngừng route, xóa cấu hình không còn cần và thu hồi credential liên quan.
9. Kiểm tra hostname, gateway và backend không còn phục vụ phiên bản cũ.
10. Cập nhật inventory và lưu bằng chứng hoàn tất.

### 8.2. Header thông báo deprecation

HTTP có các header hỗ trợ thông báo deprecation và thời điểm sunset theo chính sách triển khai của hệ thống. Có thể dùng header phù hợp để thông báo client, nhưng header không tự tắt phiên bản hoặc bảo đảm mọi consumer đã nhận thông tin.

Tổ chức cần kết hợp tài liệu, thông báo trực tiếp cho đối tác, dashboard usage và theo dõi log. Không nên dựa duy nhất vào một header để quản lý vòng đời.

### 8.3. Ngừng phục vụ an toàn

Khi đến thời điểm sunset:

- Chặn route hoặc version selector ở gateway và backend.
- Trả phản hồi lỗi nhất quán, không để request rơi sang phiên bản khác một cách âm thầm.
- Thu hồi hoặc thu hẹp credential chỉ dùng cho phiên bản cũ.
- Xóa cấu hình, route và policy không còn cần sau khi xác minh phụ thuộc.
- Kiểm tra cache, DNS, tài liệu và endpoint nội bộ có còn tham chiếu không.
- Theo dõi request bị chặn để phát hiện client còn sót.

Không được ngầm định chuyển request v1 sang v2 nếu hai phiên bản khác về ý nghĩa hoặc quyền. Chuyển đổi tự động có thể làm thay đổi hành vi, dữ liệu hoặc kết quả nghiệp vụ của client.

## 9. Thiết kế migration cho client

Migration tốt giúp client chuyển phiên bản mà không tạo ra khoảng thời gian sử dụng lẫn lộn hoặc bỏ qua kiểm soát.

### 9.1. Lập bảng ánh xạ chức năng

Với mỗi operation của phiên bản cũ, xác định:

- Operation tương đương trong phiên bản mới.
- Khác biệt về request và response schema.
- Khác biệt về xác thực, scope và quyền.
- Khác biệt về pagination, lọc, lỗi và retry.
- Trường dữ liệu bị loại bỏ hoặc được bảo vệ chặt hơn.
- Các chức năng không còn được hỗ trợ.

### 9.2. Kiểm thử client trước khi chuyển

Kiểm thử các luồng nghiệp vụ quan trọng, dữ liệu biên, xử lý lỗi và hành vi khi token hết hạn. Với đối tác, cần có môi trường thử nghiệm và xác nhận từ owner của tích hợp.

### 9.3. Chuyển đổi theo giai đoạn

Có thể chuyển một nhóm client trước, quan sát lỗi và hiệu năng, sau đó mở rộng. Dùng feature flag hoặc cấu hình định tuyến có kiểm soát nếu phù hợp. Mỗi bước cần có tiêu chí dừng và phương án khôi phục.

### 9.4. Tránh duy trì hai đường ghi không nhất quán

Nếu v1 và v2 cùng ghi dữ liệu, cần xác định quy tắc nhất quán, xử lý cạnh tranh, idempotency và thứ tự cập nhật. Không để client dùng hai phiên bản tạo ra trạng thái mà một phiên bản không hiểu hoặc không thể bảo vệ đúng.

## 10. Định tuyến, gateway và cache

API gateway thường chọn backend dựa trên host, path, header hoặc media type. Quy tắc này phải được kiểm tra cùng backend.

Các câu hỏi cần rà soát:

- Version được chọn ở thành phần nào?
- Nếu thiếu version, hệ thống trả lỗi hay dùng mặc định?
- Nếu client gửi hai tín hiệu version mâu thuẫn, tín hiệu nào được ưu tiên?
- Gateway và backend có cùng cách phân tích version không?
- Route nội bộ có thể gọi trực tiếp backend mà bỏ qua gateway không?
- Cache key có xét version selector và các header ảnh hưởng response không?
- CORS, rate limit và WAF policy có áp dụng cho mọi version không?
- Log có ghi version cuối cùng được phục vụ không?

Với cache, nếu response thay đổi theo version header hoặc Accept media type, cấu hình cache cần phân biệt các biến thể tương ứng. Có thể dùng cơ chế Vary phù hợp khi cần, đồng thời kiểm tra cấu hình CDN và reverse proxy thực tế.

## 11. Bảo mật xác thực và credential theo phiên bản

API version không nên trở thành lý do để duy trì credential yếu hoặc bỏ qua xác thực. Cần xác định rõ:

- Phiên bản có chấp nhận loại token nào?
- Issuer và audience được xác minh ra sao?
- Token có scope và thời hạn phù hợp không?
- API key được gắn với consumer nào và có thể thu hồi không?
- Credential cũ có quyền rộng hơn credential mới không?
- Service-to-service có xác minh danh tính workload không?
- Credential của đối tác còn hiệu lực sau khi phiên bản sunset không?

Không nên dùng một token đặc quyền chung cho nhiều client hoặc nhiều phiên bản nếu điều đó làm khó việc thu hồi và giới hạn phạm vi. Cần gắn credential với consumer, môi trường và quyền cần thiết.

Khi nâng cấp cơ chế xác thực, cần có kế hoạch chuyển token và thu hồi. Nếu phiên bản cũ bắt buộc dùng cơ chế không còn được chấp nhận, cần giới hạn hoặc ngừng phiên bản đó theo quy trình có kiểm soát.

## 12. Kiểm thử bảo mật API version

Kiểm thử phải bao phủ tất cả phiên bản đang hoạt động, kể cả phiên bản deprecated nhưng vẫn phục vụ traffic.

### 12.1. Ma trận kiểm thử

| Hạng mục | Tình huống kiểm thử | Kết quả mong đợi |
|---|---|---|
| Version selection | Thiếu hoặc sai version | Từ chối rõ ràng hoặc dùng mặc định đã công bố |
| Conflicting selectors | URL và header chỉ hai version khác nhau | Hành vi được định nghĩa và nhất quán |
| Authentication | Token sai issuer, audience, chữ ký hoặc hết hạn | Từ chối |
| Authorization | User gọi operation hoặc object ngoài quyền | Từ chối |
| Tenant isolation | Client truy cập dữ liệu tenant khác | Không lộ dữ liệu |
| Schema validation | Trường thừa, thiếu hoặc sai kiểu | Xử lý theo contract, không bind thuộc tính đặc quyền |
| Output filtering | Response chứa trường nội bộ | Chỉ trả trường được phép |
| Rate limiting | Gửi request vượt quota | Giới hạn nhất quán |
| Cache separation | Cùng URL nhưng version khác | Không trả response chéo phiên bản |
| CORS | Origin không được phép | Không cấp quyền ngoài policy |
| Deprecated version | Client tiếp tục gọi version cũ | Cảnh báo hoặc chặn theo lịch đã công bố |
| Retired version | Gọi version đã tắt | Không còn phục vụ |

### 12.2. Kiểm thử chéo phiên bản

Với cùng một danh tính và cùng một tài nguyên thử nghiệm, so sánh hành vi giữa v1 và v2:

1. Gọi cùng operation bằng token hợp lệ.
2. Thử truy cập đối tượng thuộc người dùng hoặc tenant khác.
3. So sánh trường dữ liệu trả về.
4. Thử gửi thuộc tính đặc quyền trong request body.
5. Kiểm tra giới hạn request và pagination.
6. Kiểm tra lỗi, log và cache.
7. Xác minh route và middleware được thực thi như thiết kế.

Khác biệt giữa các phiên bản cần có lý do được ghi nhận. Nếu phiên bản cũ yếu hơn, cần có hành động xử lý, owner và thời hạn.

### 12.3. Kiểm thử khi ngừng phiên bản

Sau khi retired, thử các đường gọi đã được phê duyệt để xác minh gateway, backend và route nội bộ đều từ chối. Kiểm tra client còn gọi phiên bản cũ qua log, nhưng không tạo traffic gây ảnh hưởng ngoài phạm vi.

## 13. Giám sát và chỉ số vòng đời

Để quản lý version hiệu quả, cần ghi nhận phiên bản được phục vụ trong log và telemetry. Các trường hữu ích gồm API name, version, operation ID, consumer ID, actor, kết quả xác thực, kết quả phân quyền, response code và thời gian xử lý. Tránh ghi token hoặc payload nhạy cảm.

Chỉ số nên theo dõi:

- Số phiên bản active, deprecated, sunset scheduled và retired.
- Số client hoặc đối tác đang gọi từng phiên bản.
- Traffic theo endpoint, method và consumer.
- Tỷ lệ lỗi và request bị từ chối theo phiên bản.
- Phiên bản chưa được rà soát bảo mật trong chu kỳ quy định.
- Số finding bảo mật khác biệt giữa các phiên bản.
- Số credential hoặc token còn hoạt động sau khi phiên bản retired.
- Tỷ lệ consumer đã chuyển sang phiên bản thay thế.

Không nên chỉ đếm tổng request. Một client có traffic thấp vẫn có thể gọi operation quản trị hoặc xử lý dữ liệu nhạy cảm. Cần phân tích theo consumer, quyền và tài sản đích.

## 14. Ví dụ thực hành: chuyển API khách hàng từ v1 sang v2

Giả sử API khách hàng có hai phiên bản:

- v1 dùng URL /api/v1/customers/{id}, xác thực bằng token cũ và trả về một object có nhiều trường.
- v2 dùng URL /api/v2/customers/{id}, yêu cầu OAuth scope rõ ràng, kiểm tra quyền trên từng khách hàng và trả response theo schema đã giới hạn.

Quy trình rà soát và chuyển đổi:

1. Lập inventory cho v1 và v2, gồm endpoint, method, schema, owner và consumer.
2. So sánh token, scope, object authorization và tenant isolation.
3. Kiểm tra trường response của v1 để tìm dữ liệu không còn cần chia sẻ.
4. Xác định consumer nào vẫn gọi v1 bằng log và API gateway metrics.
5. Cung cấp hướng dẫn mapping endpoint, schema và lỗi sang v2.
6. Thử migration với một nhóm consumer trong môi trường staging.
7. Theo dõi lỗi, quyền và dữ liệu trả về sau khi chuyển.
8. Công bố ngày deprecation và sunset, thông báo cho owner của từng consumer.
9. Theo dõi traffic v1 và xử lý ngoại lệ còn lại.
10. Tắt v1, thu hồi credential liên quan và xác minh mọi đường định tuyến đã đóng.
11. Cập nhật inventory, trạng thái phiên bản và bằng chứng hoàn tất.

Nếu phát hiện v1 vẫn được dùng bởi một đối tác quan trọng, cần đánh giá rủi ro và thống nhất thời hạn chuyển đổi. Không để ngoại lệ tồn tại vô thời hạn hoặc miễn trừ kiểm soát bảo mật.

## 15. Những sai lầm thường gặp

- **Chỉ kiểm thử phiên bản mới:** bỏ sót endpoint cũ vẫn được công khai.
- **Coi deprecated là đã tắt:** route và credential vẫn có thể hoạt động.
- **Không có inventory theo consumer:** không biết ai đang dùng phiên bản cũ.
- **Version selector không nhất quán:** gateway và backend có thể phục vụ hợp đồng khác nhau.
- **Cache không phân biệt phiên bản:** trả response sai schema hoặc sai dữ liệu.
- **Giữ credential cũ quá lâu:** token hoặc API key cũ tiếp tục có quyền truy cập.
- **Schema quyết định quyền ngầm định:** client có thể ghi thuộc tính đặc quyền qua mass assignment.
- **Không so sánh authorization:** v1 và v2 có thể áp dụng quyền khác nhau.
- **Không có kế hoạch sunset:** phiên bản cũ tiếp tục tồn tại vì không ai chịu trách nhiệm đóng.
- **Chuyển request âm thầm:** tự động chuyển v1 sang v2 có thể thay đổi hành vi hoặc kết quả nghiệp vụ.
- **Chỉ đo traffic tổng:** bỏ qua consumer ít request nhưng có quyền cao hoặc dữ liệu nhạy cảm.

## 16. Checklist quản lý API version

Trước khi phát hành hoặc tiếp tục hỗ trợ một phiên bản, hãy kiểm tra:

- [ ] Có quy ước versioning và cách chọn phiên bản được tài liệu hóa.
- [ ] API version có owner, contract và inventory riêng.
- [ ] Endpoint, method, schema và dữ liệu được liên kết với asset tương ứng.
- [ ] Authentication và token validation được áp dụng nhất quán.
- [ ] Authorization, object-level và tenant checks được kiểm thử trên mọi phiên bản.
- [ ] Request schema không cho phép mass assignment ngoài ý muốn.
- [ ] Response chỉ chứa trường được phép theo quyền và mục đích.
- [ ] Rate limit, CORS, WAF và logging áp dụng theo chính sách rõ ràng.
- [ ] Gateway, backend và cache thống nhất cách chọn version.
- [ ] Consumer và credential được gắn với owner và phạm vi quyền.
- [ ] Phiên bản deprecated có thông báo, thời hạn và kế hoạch migration.
- [ ] Phiên bản retired đã đóng mọi route và thu hồi credential liên quan.
- [ ] Có kiểm thử hồi quy và kiểm thử chéo phiên bản.
- [ ] Inventory và bằng chứng được cập nhật theo mỗi release.

## 17. Tự kiểm tra

1. Vì sao một phiên bản API cũ vẫn là một phần của attack surface dù đã được đánh dấu deprecated?
2. Version trong URL, header và media type khác nhau ở điểm nào cần lưu ý khi dùng gateway và cache?
3. Vì sao cần so sánh authentication và authorization giữa các phiên bản?
4. Những rủi ro nào có thể xuất hiện khi schema request được bind trực tiếp vào model nội bộ?
5. Cần thu thập dữ liệu gì trước khi quyết định sunset một phiên bản?
6. Sau khi retired, cần xác minh những đường truy cập và credential nào?

Quản lý API version là quản lý một tập hợp hợp đồng và điểm tiếp xúc cùng tồn tại theo thời gian. Khi từng phiên bản có inventory, owner, kiểm soát bảo mật nhất quán, số liệu consumer và kế hoạch deprecation rõ ràng, tổ chức có thể duy trì tương thích mà vẫn thu hẹp các đường truy cập cũ và kiểm soát thay đổi của API attack surface.
