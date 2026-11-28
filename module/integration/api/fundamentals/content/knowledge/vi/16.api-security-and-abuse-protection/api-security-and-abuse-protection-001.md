# Xác định bề mặt tấn công và ranh giới tin cậy của API

## 1. API là hợp đồng giao tiếp, đồng thời là một cửa nhận dữ liệu không tin cậy

Giả sử nền tảng bán hàng cung cấp API để đối tác vận chuyển tạo kiện hàng, tra cứu trạng thái và nhận thông báo. API mô tả rất rõ `POST /v1/shipments`, schema JSON, mã HTTP và cách phân trang. Tuy nhiên, chỉ cần một endpoint cho phép đọc kiện hàng của đối tác khác, một trường URL khiến server kết nối tới địa chỉ nội bộ, hoặc một webhook không kiểm tra chữ ký là dữ liệu và hệ thống có thể bị ảnh hưởng nghiêm trọng.

Để thiết kế API an toàn, trước hết phải trả lời:

1. **Tài sản nào cần bảo vệ?** Dữ liệu khách hàng, đơn hàng, secret, khả năng ghi trạng thái, dung lượng xử lý, độ sẵn sàng và tính toàn vẹn thông điệp.
2. **Những đầu vào và điểm tương tác nào có thể bị lợi dụng?** URL, query, body, header, file, token, webhook, hàng đợi, kết nối ra ngoài và cả cổng quản trị.
3. **Dữ liệu đi qua những thành phần nào?** Client, CDN, gateway, service, database, cache, message broker và bên thứ ba.
4. **Ở đâu thông tin đi từ miền ít được tin cậy sang miền có quyền lớn hơn?** Đó là các **ranh giới tin cậy** (*trust boundaries*) cần kiểm tra và kiểm soát.
5. **Ai chịu trách nhiệm xác minh điều gì tại mỗi ranh giới?** Không để một lớp xác thực tạo cảm giác mọi dữ liệu phía sau tự động an toàn.

Trong chương **Bảo vệ API trước đầu vào và lưu lượng không tin cậy** thuộc mô-đun `INTEGRATION_API_FUNDAMENTALS`, bài học tập trung vào tư duy xác định phạm vi bảo vệ. Các kỹ thuật như xác thực, phân quyền, validation, giới hạn lưu lượng, bảo mật HTTP và kiểm thử chỉ thực sự có hiệu quả khi được đặt **đúng điểm dữ liệu vượt qua ranh giới tin cậy**.

> **Nguyên tắc nền tảng:** Một request có thể đến từ client đã đăng nhập, đi qua HTTPS và mang JSON đúng schema, nhưng dữ liệu hoặc hành động bên trong vẫn **không được mặc nhiên tin cậy**.

## 2. Phân biệt bề mặt tấn công, điểm vào và ranh giới tin cậy

### 2.1. Bề mặt tấn công là gì?

**Bề mặt tấn công** (*attack surface*) là tập các điểm giao tiếp, thành phần và hành vi mà một tác nhân có thể tương tác để tác động tới tính **bí mật, toàn vẹn hoặc sẵn sàng** của hệ thống. Nó rộng hơn danh sách URL public.

Ví dụ bề mặt tấn công của một API gồm:

- Endpoint nghiệp vụ như `GET /v1/orders/{id}`, `POST /v1/shipments` và `PATCH /v1/shipments/{id}`.
- Cấu trúc request: path parameter, query, header, cookie, JSON body, multipart upload và thông điệp lớn.
- Cơ chế xác thực: API key, bearer token, TLS/mTLS, cookie phiên, chữ ký webhook và bước cấp lại token.
- Tài nguyên gián tiếp: file tải xuống, signed URL, object storage, callback URL và tài liệu nhúng.
- Kênh bất đồng bộ: webhook, message queue, event stream, batch import, lịch chạy job.
- Giao diện vận hành: dashboard quản trị, endpoint debug/metrics, cấu hình gateway, CI/CD và secret manager.
- Các kết nối **đi ra từ server** tới dịch vụ nội bộ hoặc hệ thống đối tác.

Một endpoint chỉ truy cập được trong mạng nội bộ vẫn có bề mặt tấn công nếu workload khác, đối tác qua VPN, người vận hành hoặc một thành phần đã bị chiếm quyền có thể gửi dữ liệu tới nó.

### 2.2. Ranh giới tin cậy là gì?

**Ranh giới tin cậy** là điểm mà dữ liệu, danh tính hoặc yêu cầu hành động đi giữa hai vùng có **mức quyền, nguồn gốc hay mức bảo đảm khác nhau**. Khi vượt ranh giới, các giả định ở phía nguồn phải được **xác minh lại theo yêu cầu của phía nhận**.

Ví dụ:

| Bước giao tiếp | Điểm vượt ranh giới | Vì sao cần kiểm soát |
| --- | --- | --- |
| Ứng dụng đối tác → API Gateway | Internet/đối tác → hạ tầng công khai | Client kiểm soát nhiều phần của HTTP request |
| Gateway → dịch vụ nghiệp vụ | Vùng edge → vùng service | Header nhận diện có thể bị giả mạo nếu không được gateway chuẩn hóa |
| Shipments Service → Orders Service | Một service identity → service khác | Danh tính service không tự chứng minh quyền trên đơn khách hàng |
| Service → database | Input được diễn giải → quyền đọc/ghi dữ liệu | Tránh injection, truy vấn ngoài tenant và ghi trái nghiệp vụ |
| Service → message broker | Dữ liệu yêu cầu → event bất đồng bộ | Cần hợp đồng event, quyền publish và tính chống trùng |
| Worker → URL callback đối tác | Hạ tầng server → đích do bên khác ảnh hưởng | Cần ngăn kết nối tới nơi không được phép và kiểm soát dữ liệu gửi đi |
| Admin/operator → cấu hình production | Người vận hành → quyền quản trị cao | Cần MFA, phân quyền, phê duyệt, nhật ký và quản lý thay đổi |

**Ranh giới không nhất thiết trùng subnet, container, namespace Kubernetes hay hostname.** Hai service cùng cluster có thể có quyền khác nhau; một gateway công khai có thể được phép xác thực token nhưng không được phép trực tiếp sửa tồn kho.

### 2.3. Bốn khái niệm dễ bị trộn lẫn

| Khái niệm | Trả lời câu hỏi | Không đồng nghĩa với |
| --- | --- | --- |
| **Nguồn dữ liệu (provenance)** | Thông tin đến từ đâu? | Nội dung chắc chắn đúng hoặc an toàn |
| **Danh tính (identity)** | Chủ thể đã được xác minh là ai? | Chủ thể có quyền thực hiện mọi hành động |
| **Phân quyền (authorization)** | Chủ thể được làm gì với đối tượng này? | Dữ liệu của họ không chứa nội dung độc hại |
| **Validation** | Dữ liệu có thỏa định dạng và ràng buộc hợp đồng? | Hành động được phép hoặc dịch vụ còn đủ tài nguyên |

Một đối tác có quyền tạo kiện hàng có thể cố ý hoặc vô tình gửi một chuỗi rất dài, một URL sai hoặc ID đơn thuộc bên khác. API phải kiểm tra **đúng cả nguồn, quyền, dữ liệu và mức sử dụng tài nguyên**.

## 3. Xây dựng ví dụ hệ thống xuyên suốt

Giả sử có bốn luồng:

1. Đối tác gọi `POST /v1/shipments` để tạo kiện cho một đơn.
2. Đối tác gọi `GET /v1/shipments/{shipmentId}` để xem trạng thái.
3. Carrier gửi `POST /v1/webhooks/carrier-events` để thông báo đã nhận/giao kiện.
4. Nền tảng gửi thông báo tới callback URL mà đối tác đăng ký trước.

Một request tạo kiện minh họa:

```http
POST /v1/shipments HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Idempotency-Key: create-SHP-9027
Content-Type: application/json
Accept: application/json

{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17",
  "pickupAddressId": "ADDR-81",
  "packages": [
    {"weightGrams": 800},
    {"weightGrams": 1200}
  ]
}
```

Các chuỗi, URL, ID và quy tắc trong ví dụ chỉ nhằm giảng dạy; chúng không phải credential hoặc dữ liệu của một hệ thống thật.

### 3.1. Sơ đồ luồng dữ liệu và ranh giới

```mermaid
flowchart LR
    subgraph EXT["Miền bên ngoài / không tin mặc định"]
        C["Consumer / đối tác"]
        P["Carrier webhook sender"]
        R["Callback endpoint đối tác"]
    end
    subgraph EDGE["Ranh giới ingress: Edge"]
        G["API Gateway, TLS, auth và giới hạn tải"]
    end
    subgraph APP["Miền nghiệp vụ"]
        S["Shipments Service"]
        O["Orders Service"]
        W["Event Worker"]
    end
    subgraph DATA["Miền dữ liệu và tác vụ"]
        D[("Database")]
        Q[("Message Broker")]
        F[("Object Storage")]
    end
    C -->|"HTTPS API request"| G
    P -->|"HTTPS webhook"| G
    G -->|"Identity đã xác minh + request"| S
    S <-->|"Internal API, identity riêng"| O
    S -->|"Query/transaction có quyền"| D
    S -->|"Event đã kiểm tra"| Q
    S -->|"File metadata đã kiểm soát"| F
    Q -->|"Event có hợp đồng"| W
    W -->|"HTTPS callback kiểm soát egress"| R
```

Sơ đồ không ngụ ý mọi thành phần nằm cùng một miền tin cậy. **Mỗi mũi tên là một chỗ cần hỏi:** bên nhận biết nguồn gửi bằng gì, trường nào được tin, có quyền hành động nào, dữ liệu được xác minh đến đâu và nếu thông điệp bị lặp hoặc thất lạc thì sao?

### 3.2. Các tài sản cần bảo vệ trong ví dụ

| Tài sản | Bí mật (confidentiality) | Toàn vẹn (integrity) | Sẵn sàng (availability) |
| --- | --- | --- | --- |
| Đơn và địa chỉ khách hàng | Không lộ cho carrier/tenant khác | Không cho sửa owner/địa chỉ trái quyền | Truy cập hợp lệ không bị gián đoạn |
| Trạng thái kiện | Không lộ metadata nhạy cảm | Chỉ carrier được giao cập nhật hợp lệ | Truy vấn theo SLA |
| Access token và API key | Không xuất vào log/URL | Không bị giả, thay hoặc dùng sai audience | Có quy trình cấp lại khi cần |
| Hàng đợi sự kiện | Không lộ thông điệp đa tenant | Không nhận sự kiện giả hoặc xử lý trùng sai | Không bị backlog vô hạn |
| Object storage | Không lộ file qua ID hoặc signed URL | Không cho ghi đè file tùy ý | Chống upload/download quá tải |
| Hệ thống callback | Không gửi dữ liệu tới URL sai | Đảm bảo sự kiện và đích chính xác | Giới hạn retry và kết nối ra ngoài |

Ba trục trên giúp tránh tư duy “bảo mật chỉ là ngăn người lạ đọc dữ liệu”. Một API có thể giữ bí mật tốt nhưng bị spam request tới mức không phục vụ được; hoặc luôn sẵn sàng nhưng chấp nhận cập nhật sai trạng thái.

## 4. Lập bản đồ đầu vào: dữ liệu có thể đến từ đâu?

Chỉ quan sát JSON body là không đủ. Một request HTTP có nhiều phần do phía gọi tác động được.

### 4.1. HTTP path và query parameters

Ví dụ:

```http
GET /v1/shipments/SHP-9027?expand=documents&limit=20 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
```

Cần xác định:

- `shipmentId` đúng cấu trúc chưa, nhưng quan trọng hơn **caller có quyền trên kiện này không**?
- `expand=documents` có khiến service trả những file nhạy cảm vốn không nằm trong quyền xem shipment thông thường?
- `limit` có giới hạn từ 1 tới một mức tối đa để tránh quét hàng triệu đối tượng không?
- Query lặp như `limit=20&limit=100000` được parser xử lý thế nào, và gateway/backend có hiểu giống nhau không?
- Có cho caller chỉ định `tenantId`, `ownerId`, tên trường sort hoặc biểu thức query tùy ý không?

**ID không phải credential**. Dù ID là UUID khó đoán, quyền vẫn phải kiểm tra ở cấp đối tượng. Tương tự, một filter từ client không được biến thành ranh giới phân quyền.

### 4.2. HTTP headers và cookie

Những trường như `Authorization`, `Content-Type`, `Host`, `Origin`, `Forwarded`, `X-Forwarded-For`, `X-Tenant-Id` và `X-Request-Id` có ý nghĩa khác nhau. Một số được client gửi, một số đáng lẽ do proxy đáng tin tạo ra.

| Header/nguồn | Có thể tin trực tiếp? | Cần làm gì? |
| --- | --- | --- |
| `Authorization: Bearer ...` | Không tin chỉ vì có header | Xác minh issuer, audience, thời hạn, scope và policy |
| `Content-Type` | Không | Chỉ parse các media type được hỗ trợ, giới hạn body |
| `Host`/authority | Không tự dùng làm nguồn sinh URL nhạy cảm | Dùng cấu hình host/canonical origin đáng tin, kiểm tra host cho phép |
| `X-Forwarded-For` | Không nếu đến từ client trực tiếp | Chỉ dùng chain proxy được tin, chuẩn hóa tại ingress |
| `X-Tenant-Id` | Không nếu caller tự đặt | Ánh xạ tenant bằng identity/policy đã xác minh |
| `Origin` | Không thay thế auth | Dùng phù hợp với CORS/CSRF và origin policy |
| `Idempotency-Key` | Không phải credential | Scope theo principal/operation và kiểm tra payload |
| Cookie phiên | Là credential nếu hệ thống dùng session | Bảo vệ session, CSRF và cookie attributes theo ngữ cảnh |

Một mẫu lỗi là backend tin header `X-Authenticated-User` do caller đặt vì nghĩ gateway đã xác thực sẵn. **Chỉ header do gateway đã loại bỏ/ghi đè và truyền qua kênh tin cậy mới có thể là ngữ cảnh đáng tin**, đồng thời backend vẫn phải kiểm tra quyền nghiệp vụ.

### 4.3. JSON body, multipart và file

Ở body mẫu `POST /shipments`, các trường `orderId`, `carrierId` và `pickupAddressId` đều là **tham chiếu đến tài nguyên khác**. Ngoài đúng kiểu dữ liệu, server phải kiểm tra quan hệ:

- Đơn có thuộc phạm vi được phép tạo kiện không?
- Carrier có được phân công/hỗ trợ tuyến này không?
- Địa chỉ có được sử dụng cho đơn và tenant đó không?
- Tổng `weightGrams` có hợp lệ không; số phần tử có vượt giới hạn không?
- Có field không được phép ghi như `tenantId`, `ownerId` hoặc `internalStatus` không?

Với file upload, ranh giới còn bao gồm content type khai báo, nội dung thực, kích thước nén/giải nén, metadata, tên tệp và cách lưu/tải. **Không cho người gọi dùng tên tệp hoặc path để chọn tùy ý vị trí trên filesystem hay object storage**, và không tin đuôi file là chứng cứ nội dung an toàn.

### 4.4. Các nguồn không xuất hiện trực tiếp trong request

Một event trong queue, kết quả từ API đối tác, record trong database hoặc dòng log cũng có thể chứa **dữ liệu bắt nguồn từ bên không tin cậy**. Dữ liệu đã được lưu không tự biến thành an toàn khi đọc lại. Ví dụ tên người nhận do client nhập hôm qua vẫn cần encode đúng ngữ cảnh khi hiển thị trong trang quản trị hôm nay.

Đó là nguy cơ **second-order**: dữ liệu đầu vào được chấp nhận/lưu ở bước một nhưng gây lỗi khi được dùng trong SQL, template, báo cáo hoặc lệnh xử lý ở bước sau. Sơ đồ dòng dữ liệu phải theo được nguồn dữ liệu tới **điểm sử dụng có quyền**.

## 5. Nhận diện các điểm có quyền mạnh hơn đầu vào

Không phải điểm tiếp nhận nào cũng nguy hiểm như nhau. Rủi ro tăng khi dữ liệu ít tin cậy ảnh hưởng tới:

1. **Chọn đối tượng nhạy cảm:** ID đơn, ID tài liệu, tenant, account hoặc danh sách recipients.
2. **Chọn hành động có tác dụng phụ:** tạo, xóa, hoàn tiền, đổi trạng thái, cấp quyền hay gửi thông báo.
3. **Chọn nơi chạy/tải:** URL callback, địa chỉ proxy, đường dẫn file, tên bucket hoặc truy vấn database.
4. **Chọn tài nguyên tính toán:** kích thước phân trang, độ sâu JSON, thời gian truy vấn, số job, số kết nối.
5. **Thay đổi ngữ cảnh tin cậy:** xác thực nhầm token, tin header giả, chuyển tiếp credential sai audience, sử dụng service account quá rộng.

Một cách lập bản đồ thực tế là đặt cạnh mỗi trường đầu vào câu hỏi **“Trường này có thể ảnh hưởng tới quyền gì ở bước tiếp theo?”**. `callbackUrl` dù chỉ là chuỗi trong JSON có thể khiến server gửi HTTP tới một đích do client chọn; đây là bề mặt khác về bản chất so với `recipient.note` chỉ được lưu và hiển thị.

## 6. Ranh giới 1: Internet → TLS, edge và API gateway

### 6.1. TLS bảo vệ kênh, không xác nhận ý định nghiệp vụ

HTTPS giúp bảo vệ tính bí mật và toàn vẹn HTTP **trên chặng TLS**, đồng thời cho client xác minh máy chủ theo chứng thư và quy tắc hostname. Nếu TLS kết thúc tại gateway, luồng gateway → service phía sau là một **chặng mới** cần chính sách bảo vệ riêng.

HTTPS **không chứng minh** client có quyền sửa đơn hàng, JSON đúng schema hoặc file không độc hại. Với mTLS, xác thực peer ở lớp kết nối vẫn không thay thế phân quyền trên đối tượng.

### 6.2. Gateway nên làm gì?

Một ingress phù hợp có thể thực hiện:

- Chỉ hỗ trợ các phiên bản giao thức, phương thức và kích thước request theo chính sách.
- Thiết lập TLS, kiểm soát host/route và chuẩn hóa request trước khi chuyển tiếp.
- Kiểm tra token/API key hoặc chuyển request tới cơ chế xác thực được thiết kế.
- Giới hạn tốc độ, burst, số request đồng thời và kích thước body trước khi tiêu thụ tài nguyên đắt đỏ.
- Chuẩn hóa/loại bỏ header danh tính nội bộ do client tự khai; chuyển tiếp ngữ cảnh đã xác minh qua đường tin cậy.
- Gán correlation ID không chứa bí mật; thu thập log tối thiểu và chuyển tiếp status/`Retry-After` phù hợp.

**Gateway không tự hiểu đầy đủ nghiệp vụ.** Nó có thể biết `token có scope shipments:write`, nhưng khó biết `SHP-9027` hiện được carrier nào phụ trách hoặc đơn đã bị hủy chưa. Service sở hữu đối tượng phải tiếp tục kiểm tra quyền và bất biến.

### 6.3. Các parser/phần mềm trung gian phải thống nhất

Nếu CDN, reverse proxy và backend **diễn giải khác nhau** về ranh giới request, header trùng lặp, cách mã hóa URL hoặc độ dài body, có thể xuất hiện lỗi định tuyến, cache hoặc lẫn request giữa người dùng. Đây là lý do cần:

- Cấu hình đồng nhất và cập nhật thành phần HTTP parser/gateway.
- Loại bỏ cú pháp request mơ hồ và header không được hỗ trợ.
- Đặt giới hạn rõ cho số lượng/kích thước header, body và thời gian đọc.
- Có kiểm thử giao tiếp qua từng tầng proxy, không chỉ gọi thẳng backend.

Không nên tự phát minh một cách parse HTTP riêng ở mỗi service khi có thư viện/gateway được kiểm chứng. Về bảo mật API, **mơ hồ giao thức là một dạng ranh giới tin cậy bị xử lý không nhất quán**.

## 7. Ranh giới 2: credential → danh tính và phân quyền

### 7.1. Xác thực không đồng nghĩa phân quyền đối tượng

Ví dụ:

```http
GET /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <token-cua-tenant-B>
```

Giả sử shipment thuộc `TENANT-A`, còn token hợp lệ của `TENANT-B` có scope `shipments:read`. Nếu service chỉ kiểm tra token và scope rồi `findById("SHP-9027")` thì có thể lộ dữ liệu. Đây là **BOLA/IDOR**, ngay cả khi ID không thể đoán dễ dàng.

Một mô hình quyết định:

```text
allow = token hợp lệ cho API này
    AND principal có action "shipments:read"
    AND shipment thuộc phạm vi tenant/quan hệ được phép
    AND chính sách đối tượng và trường dữ liệu cho phép
```

Tùy hệ thống còn có thuộc tính thời gian, địa điểm, phân công carrier, trạng thái đơn hoặc ủy quyền tạm thời. **Deny-by-default** khi không có đủ bằng chứng cho phép.

### 7.2. Dữ liệu từ token cũng cần đúng ngữ cảnh

Với access token, phải kiểm tra issuer, audience, chữ ký/trạng thái token, thời gian hiệu lực và chính sách sử dụng theo loại token. Không dùng ID token hoặc refresh token thay access token chỉ vì nó cũng có vẻ là JWT. Không dùng token cấp cho API A để gọi API B nếu audience/ủy quyền không cho phép.

Một API key có thể đại diện cho **ứng dụng**, không nhất thiết biết người dùng cuối. Nếu nghiệp vụ cần quyết định theo người dùng, phải có luồng danh tính/ủy quyền thích hợp; không tin `userId` trong body tự khai.

### 7.3. Chọn phản hồi từ chối có chủ đích

| Tình huống | HTTP response thường phù hợp |
| --- | --- |
| Thiếu hoặc credential HTTP không hợp lệ | `401 Unauthorized` cùng `WWW-Authenticate` phù hợp |
| Caller được xác thực nhưng không có quyền action | `403 Forbidden` |
| API cố ý che giấu việc tài nguyên tồn tại | `404 Not Found` theo chính sách |
| Body sai schema | `400` hoặc `422` theo hợp đồng |
| Trạng thái tài nguyên xung đột với thao tác hợp lệ | `409 Conflict` có thể phù hợp |

Không trả body kiểu “`SHP-9027 thuộc TENANT-A còn bạn thuộc TENANT-B`” nếu mục tiêu là che giấu tài nguyên. Kiểm tra quyền cũng phải áp dụng với `HEAD`, `If-None-Match`/`304`, dữ liệu cache, link download và kết quả tìm kiếm, không riêng `GET` chi tiết.

## 8. Ranh giới 3: dữ liệu HTTP → mô hình nghiệp vụ và database

### 8.1. Kiểm tra định dạng trước khi sử dụng

Với `POST /shipments`, hợp đồng có thể yêu cầu:

| Field | Kiểm tra tĩnh | Kiểm tra ngữ nghĩa và quyền |
| --- | --- | --- |
| `orderId` | Chuỗi đúng pattern, độ dài giới hạn | Đơn tồn tại, caller có quyền, trạng thái đơn cho phép |
| `carrierId` | Định danh hợp lệ | Carrier được phép tiếp nhận đơn này |
| `pickupAddressId` | ID đúng hình dạng | Địa chỉ thuộc phạm vi phù hợp |
| `packages` | Mảng 1–10 phần tử | Các loại hàng/kiện phù hợp đơn |
| `weightGrams` | Integer từ 1 đến 30.000 | Tổng khối lượng và giới hạn thực tế thỏa |

Ví dụ schema rút gọn:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["orderId", "carrierId", "packages"],
  "properties": {
    "orderId": {
      "type": "string",
      "pattern": "^ORD-[A-Z0-9]{4,12}$"
    },
    "carrierId": {
      "type": "string",
      "pattern": "^CAR-[0-9]{2,6}$"
    },
    "packages": {
      "type": "array",
      "minItems": 1,
      "maxItems": 10,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["weightGrams"],
        "properties": {
          "weightGrams": {
            "type": "integer",
            "minimum": 1,
            "maximum": 30000
          }
        }
      }
    },
    "pickupAddressId": {
      "type": "string",
      "pattern": "^ADDR-[0-9]{2,8}$"
    }
  }
}
```

**Schema chỉ bảo vệ một phần.** Nó không tự kiểm tra quyền trên `orderId` hay `carrierId`. Một payload đúng schema vẫn có thể là yêu cầu thao tác trên tài nguyên của người khác hoặc gây tác dụng phụ sai do trạng thái nghiệp vụ.

### 8.2. Ngăn injection tại điểm sử dụng dữ liệu

Một chuỗi JSON có thể được dùng trong SQL, truy vấn tìm kiếm, HTML, shell hoặc template. Mỗi ngữ cảnh có cơ chế xử lý khác nhau:

- **Database:** dùng truy vấn parameterized hoặc thư viện query builder an toàn; không nối trực tiếp input vào SQL.
- **Sort/filter:** chỉ chấp nhận tên trường, phép toán hoặc biểu thức từ allowlist; parameterization của giá trị không tự an toàn hóa tên cột do client quyết định.
- **HTML:** encode/escape đúng ngữ cảnh đầu ra; dữ liệu được lưu vẫn có thể là dữ liệu không tin cậy.
- **Lệnh hệ điều hành:** tránh shell khi có API thao tác trực tiếp; nếu phải gọi công cụ bên ngoài, tách tham số và giới hạn input/chức năng được phép.
- **Template/tài liệu:** không đưa dữ liệu khách hàng vào vị trí có thể trở thành mã/lệnh mà không có sandbox và xử lý phù hợp.

Không có một regex “loại ký tự nguy hiểm” áp dụng đúng cho mọi trường hợp. **Validation schema, parameterization, output encoding và phân quyền giải quyết các lớp rủi ro khác nhau.**

### 8.3. Không mass-assign field có quyền cao

Nếu model có `tenantId`, `ownerId`, `isAdmin`, `internalStatus` nhưng API cho phép bind mọi JSON field vào model, caller có thể cố thay các trường quyền sở hữu. Cần dùng DTO/allowlist cho từng operation và gán các field có quyền từ **server-side policy**, không từ body do caller tự khai.

Ngay cả khi field xuất hiện trong response, không có nghĩa client được gửi lại để ghi. `PUT`, `PATCH` và lệnh chuyển quyền phải có **schema và field-level authorization riêng**.

### 8.4. Kiểm tra quyền khi ghi để chống race

Nếu quyền phân công carrier hoặc trạng thái đơn thay đổi giữa lúc đọc và lúc ghi, kiểm tra quyền một lần ở đầu request có thể không đủ. Một transaction hoặc điều kiện cập nhật nguyên tử phải bảo vệ những bất biến cần thiết tại điểm ghi.

Ví dụ `If-Match` và ETag có thể giúp phát hiện phiên bản tài nguyên đã thay đổi, nhưng **ETag không phải chứng cứ phân quyền**. Backend vẫn phải kiểm tra người gọi có quyền thực hiện hành động trên đối tượng ở trạng thái hiện tại.

## 9. Ranh giới 4: service này → service khác

### 9.1. Mạng nội bộ không mặc định đáng tin

Một service đã vượt qua gateway có thể gọi `Orders Service` hoặc `Documents Service`. Không nên mặc định “request đến từ pod nội bộ” là được phép đọc mọi dữ liệu. Workload có thể bị cấu hình sai, bị chiếm quyền hoặc chỉ có quyền với một tập tác vụ hẹp.

Một API nội bộ cần xác định:

- **Service identity:** ai đang gọi, được chứng minh bằng gì (workload identity, mTLS, token phù hợp...)?
- **Audience:** credential có được cấp cho service này không?
- **Hành động:** service có quyền gọi method/route này không?
- **Ngữ cảnh người dùng gốc:** nếu gọi thay mặt một người, quyền của người đó có được bảo toàn không?
- **Đối tượng:** đơn/tài liệu đang được truy cập có thuộc scope hợp lệ không?
- **Giới hạn tải:** backend có chống request fan-out quá mức không?

### 9.2. Tránh tình huống “confused deputy”

Giả sử `Shipments Service` có service token đọc mọi tài liệu, còn người dùng chỉ được xem shipment thuộc tenant của họ. Nếu service nhận `documentId` từ caller rồi dùng quyền quản trị để tải tài liệu bất kỳ, nó có thể trở thành **confused deputy**: một thành phần có quyền rộng bị lợi dụng để thực hiện hành động mà caller không được phép.

Các biện pháp gồm giới hạn service account, chuyển context ủy quyền đáng tin, kiểm tra quyền ở service sở hữu tài nguyên và tránh lạm dụng một token có quyền quá rộng cho mọi luồng.

### 9.3. Tách ranh giới dữ liệu và ranh giới quản trị

Một account vận hành có quyền triển khai, đổi cấu hình hoặc xem log production là **control plane**, khác với quyền đọc/ghi nghiệp vụ thường ngày ở **data plane**. Không nên để một access token chỉ được đọc shipment có thể gọi endpoint debug, đổi routing, tăng quota hoặc truy cập secret.

Admin API phải có chính sách danh tính mạnh, phạm vi mạng hợp lý, MFA/phê duyệt khi phù hợp và audit. “Chỉ có trong VPN” có thể là một lớp bảo vệ, **không thay thế xác thực và phân quyền**.

## 10. Ranh giới 5: request đồng bộ → queue, event và webhook

### 10.1. Dữ liệu đã vào queue không tự trở thành đáng tin

Sau khi tạo shipment, service phát event:

```json
{
  "eventId": "EVT-0192",
  "eventType": "shipment.created",
  "shipmentId": "SHP-9027",
  "tenantId": "TENANT-A",
  "occurredAt": "2026-11-27T10:00:00Z"
}
```

Worker nhận event cần kiểm tra **producer đáng tin**, schema/version, quyền subscribe, mức độ tin cậy của các trường và khả năng event bị gửi trùng, trễ hoặc sai thứ tự. Không mặc định mọi event hợp lệ chỉ vì nó đến từ một queue “nội bộ”.

Các điểm cần xác định:

- Ai được **publish** và **subscribe** topic chứa dữ liệu tenant?
- Event có nội dung cá nhân nào không thực sự cần thiết?
- Có event ID hoặc khóa nghiệp vụ để chống xử lý trùng không?
- Khi không xử lý được, retry, backoff, dead-letter queue và retention được quy định ra sao?
- Event cũ có được phép ghi đè trạng thái mới hơn không?

### 10.2. Webhook đến từ đối tác

Đối tác có thể gửi:

```http
POST /v1/webhooks/carrier-events HTTP/1.1
Host: logistics.example.test
Content-Type: application/json
X-Webhook-Id: evt-carrier-001
X-Webhook-Timestamp: 2026-11-27T10:05:00Z
X-Webhook-Signature: <signature-placeholder>

{
  "shipmentId": "SHP-9027",
  "status": "DELIVERED"
}
```

**Không tin chỉ vì request đến đúng webhook URL**. Nếu hợp đồng dùng chữ ký HMAC/chữ ký số, server cần xác minh chữ ký trên **đúng thông điệp và canonicalization/raw body theo quy tắc ký**, sử dụng secret/public key tương ứng của đúng đối tác, kiểm tra cửa sổ thời gian và chống replay theo event ID nếu được thiết kế.

Một HTTP request có chữ ký hợp lệ vẫn phải kiểm tra **quan hệ carrier–shipment và chuyển trạng thái có được phép không**. Ví dụ carrier chưa từng được giao kiện không được báo “đã giao” chỉ vì nó có credential hợp lệ của chính nó.

### 10.3. Webhook gửi đi từ server

Ngược chiều, nền tảng có thể gửi sự kiện tới callback URL của đối tác. Đây là một **ranh giới egress**: server chủ động kết nối tới địa chỉ chịu ảnh hưởng của dữ liệu/cấu hình từ bên ngoài.

Nếu cho đối tác đăng ký URL tùy ý, phải ngăn nguy cơ **SSRF** (*Server-Side Request Forgery*) và rò rỉ dữ liệu: chỉ chấp nhận đích theo chính sách, kiểm tra scheme/host/địa chỉ mạng, kiểm soát DNS và redirect, hạn chế cổng/phương thức, áp dụng outbound network policy, timeout và giới hạn kích thước response.

Không chuyển tiếp `Authorization` của request inbound sang một callback URL do đối tác chỉ định. Credential dành cho API nguồn không mặc nhiên được gửi tới API đích.

**Chặn ở lớp validation URL là chưa đủ** nếu DNS có thể đổi, redirect tới một địa chỉ không được phép hoặc đường mạng vẫn cho kết nối tới metadata service/nội bộ. Cần **bảo vệ theo nhiều lớp tại thời điểm kết nối thực tế**.

## 11. Ranh giới 6: file, storage, cache và dữ liệu được tái sử dụng

### 11.1. File upload và xử lý hậu kỳ

Upload ảnh chứng từ, PDF hoặc CSV tạo ra nhiều điểm sử dụng sau khi request kết thúc:

1. HTTP gateway tiếp nhận upload và kiểm tra giới hạn kích thước.
2. Service kiểm tra quyền tạo/đính kèm tài liệu cho shipment.
3. Backend xác minh loại nội dung thực tế theo các kiểm soát phù hợp, không chỉ tin `Content-Type`/đuôi tên.
4. File được lưu ở vị trí do server chọn, với quyền truy cập tối thiểu.
5. Worker có thể tạo thumbnail, trích xuất metadata hoặc đọc bảng tính; từng parser cũng là bề mặt tấn công.
6. Endpoint download phải kiểm tra quyền với **file và shipment liên quan**, hoặc dùng capability URL có phạm vi/thời hạn được quản lý.

Không cho người dùng gửi tên file có ý nghĩa đường dẫn hệ thống để chọn nơi ghi tùy ý. Một file được scan/validate ở lúc upload cũng cần được xử lý an toàn khi render, index hoặc tải ở bước sau.

### 11.2. Cache có thể vượt qua ranh giới principal

Nếu cache key chỉ là `/v1/shipments/SHP-9027` nhưng response chứa dữ liệu riêng của tenant A, cache dùng chung có nguy cơ trả lại bản của A cho B. Cần chính sách cache theo danh tính/quyền, `Cache-Control` phù hợp và chỉ lưu public content khi thật sự được phép.

**`304 Not Modified` không có nghĩa bỏ qua authorization**. Khi quyền bị thu hồi, server không nên trả `304` để client tiếp tục dùng một biểu diễn nhạy cảm đã cache như thể vẫn còn quyền.

### 11.3. Log, trace và công cụ giám sát là nơi dữ liệu có thể bị lộ

Log cần đủ dữ liệu để điều tra nhưng không nên chứa:

- Bearer token, API key, refresh token, private key hoặc mật khẩu.
- Số thẻ, địa chỉ nhận hàng đầy đủ, tài liệu cá nhân nếu không có nhu cầu/quyền cụ thể.
- Toàn bộ query string hoặc callback URL có chữ ký nếu chứa bearer credential.
- Toàn bộ request/response body chỉ để “debug dễ hơn”.

Các công cụ logging và APM cũng là **một miền tin cậy riêng**: ai có quyền đọc log, thời gian lưu bao lâu, có chia sẻ sang bên xử lý dữ liệu thứ ba không? Cần redaction, retention và access control tương ứng.

## 12. Ranh giới 7: browser, cross-origin và phiên người dùng

Không phải API nào cũng được gọi từ browser, nhưng khi có SPA hoặc giao diện quản trị:

- **CORS** là cơ chế do browser thực thi để kiểm soát cách một origin đọc response cross-origin; **không phải xác thực API và không thay thế phân quyền**. Server-to-server client không bị ràng buộc giống browser.
- Với cookie phiên được browser tự động gửi, API thay đổi trạng thái có thể cần bảo vệ **CSRF** bằng SameSite, anti-CSRF token và kiểm tra Origin/Referer phù hợp theo mô hình. CORS cấu hình đúng **không tự giải quyết mọi CSRF**.
- Dữ liệu hiển thị trên trang cần chống XSS bằng escaping/encoding, cơ chế template an toàn và chính sách phù hợp. XSS có thể làm lộ dữ liệu/phiên hoặc kích hoạt thao tác bằng quyền của người dùng.
- Không đặt secret của server vào mã JavaScript tải xuống cho người dùng rồi kỳ vọng giữ kín.

Một access token có thể đúng khi dùng trong backend nhưng không phù hợp để nhúng cố định vào frontend công khai. **Mô hình client quyết định cách lưu và chứng minh credential**, chứ không chỉ tên endpoint.

## 13. Bảo vệ tính sẵn sàng: lưu lượng cũng là đầu vào không tin cậy

Lưu lượng lạm dụng không nhất thiết chứa payload độc hại. Một triệu request `GET` hợp lệ về schema hoặc nhiều yêu cầu tìm kiếm quá tốn tài nguyên vẫn có thể làm hệ thống không còn khả năng phục vụ.

### 13.1. Những loại chi phí cần quản lý

| Nguồn chi phí | Ví dụ | Kiểm soát thường phù hợp |
| --- | --- | --- |
| Request rate/burst | Một key gửi 10.000 request trong vài giây | Rate limit/quota theo phạm vi thích hợp |
| Đồng thời | Hàng nghìn truy vấn chờ kết nối DB | Concurrency limit, pool và queue giới hạn |
| Body lớn | JSON/file quá nhiều byte | Giới hạn kích thước sớm, `413` |
| JSON lồng sâu | Parse/validation dùng nhiều CPU/stack | Giới hạn chiều sâu và số phần tử |
| Query đắt | Sort/filter không index, tìm wildcard rộng | Query budget, timeout, allowlist, pagination |
| Fan-out | Một request gọi hàng trăm service khác | Giới hạn số call, timeout, circuit breaker |
| Retry storm | Các client gửi lại cùng lúc sau `503` | `Retry-After`, backoff+jitter, retry budget |
| Queue backlog | Producer nhanh hơn consumer | Backpressure, quota, retention và DLQ |

**Rate limit không phải authorization.** Để một tenant đọc chậm dữ liệu của tenant khác vẫn là lỗ hổng dù mỗi phút chỉ cho 10 request. Ngược lại, phân quyền đúng không ngăn request hợp lệ làm quá tải hạ tầng.

### 13.2. `429` và `503` diễn đạt điều gì?

Khi một client vượt chính sách kiểm soát lượng request, `429 Too Many Requests` thường phù hợp. Khi service tạm không thể phục vụ vì quá tải/bảo trì, `503 Service Unavailable` có thể phù hợp. Cả hai có thể đi với `Retry-After`, nhưng **header này chỉ hướng dẫn thời gian chờ, không chứng minh request ghi trước đó chưa xảy ra**.

Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Too many requests",
  "status": 429,
  "detail": "Giảm tốc độ gửi yêu cầu trước khi thử lại"
}
```

Client cần giữ **deadline, retry budget và backoff có jitter**. Với `POST` có tác dụng phụ, phải dùng cơ chế idempotency/đối chiếu được API cam kết khi kết quả trước đó không rõ, không tự retry mù chỉ vì nhận `5xx`.

## 14. Từ bề mặt tấn công tới biện pháp kiểm soát

Một bảng **threat modeling** ngắn giúp đội dự án nối đầu vào, điều gì có thể sai và kiểm soát tương ứng:

| Điểm tương tác | Tình huống rủi ro | Thuộc tính bị ảnh hưởng | Kiểm soát chính |
| --- | --- | --- | --- |
| `GET /shipments/{id}` | Token tenant B đọc ID của A | Bí mật | Object-level authorization, tenant scoping |
| `PATCH /shipments/{id}` | Carrier sửa field owner/status ngoài quyền | Toàn vẹn | Action + field-level authorization; kiểm tra tại điểm ghi |
| JSON body | Giá trị sai kiểu/siêu lớn hoặc chứa nội dung chèn lệnh | Toàn vẹn/sẵn sàng | Schema, giới hạn, parameterization và output encoding |
| Query sort/filter | Input được ghép thành biểu thức truy vấn tùy ý | Bí mật/sẵn sàng | Allowlist, giới hạn chi phí, truy vấn an toàn |
| Header danh tính | Client giả `X-User-Id` | Bí mật/toàn vẹn | Gateway chuẩn hóa và backend tin nguồn đã xác minh |
| Access token | Token lộ, sai audience hoặc hết hạn | Bí mật/toàn vẹn | Bảo vệ secret, validation token, scope/tenant policy |
| Callback URL | Server gửi request tới đích nội bộ hoặc không hợp lệ | Bí mật/toàn vẹn | Egress policy, xác minh đích, giới hạn redirect/DNS |
| Webhook inbound | Event giả hoặc gửi lại nhiều lần | Toàn vẹn | Chữ ký, replay defense, event id, business auth |
| File upload | Tài liệu bất thường làm lỗi parser hoặc ghi sai nơi | Sẵn sàng/toàn vẹn | Loại file, kích thước, sandbox, storage policy |
| Cache/CDN | Response riêng tư bị dùng chung giữa caller | Bí mật | Cache key, `Cache-Control`, re-check authorization |
| Queue | Worker xử lý trùng event hoặc sai thứ tự | Toàn vẹn/sẵn sàng | Idempotent consumer, state transition, DLQ |
| Admin/debug endpoint | Credential nghiệp vụ gọi chức năng vận hành | Bí mật/toàn vẹn | Phân tách control plane, quyền tối thiểu, audit |

### 14.1. STRIDE như bộ câu hỏi, không phải checklist máy móc

STRIDE là một cách gợi ý nhóm mối đe dọa:

- **Spoofing:** có ai giả được principal, gateway hoặc nhà phát hành token?
- **Tampering:** có ai thay request, event, trạng thái hoặc tham số vượt quyền?
- **Repudiation:** hệ thống có đủ audit để đối chiếu một hành động nhưng không log secret?
- **Information Disclosure:** có lộ dữ liệu qua body, mã lỗi, search count, log hoặc cache?
- **Denial of Service:** có input hoặc lưu lượng nào làm cạn tài nguyên?
- **Elevation of Privilege:** có bước nào biến user thường thành admin hoặc dùng service quyền rộng thay caller?

Cách làm có ích là **đặt từng câu hỏi lên từng mũi tên của data-flow diagram**, sau đó xác định bằng chứng kiểm soát và bộ kiểm thử. Không cần cho rằng mỗi endpoint phải có đúng sáu lỗ hổng; STRIDE là phương tiện đặt câu hỏi có hệ thống.

### 14.2. Dạng bảng kiểm kê có thể dùng trong buổi thiết kế

| Trường cần ghi | Câu hỏi mẫu |
| --- | --- |
| Asset | Dữ liệu/quyền/tài nguyên nào cần bảo vệ? |
| Entry point | Ai gọi được endpoint, webhook, queue hoặc job này? |
| Trust boundary | Dữ liệu vừa chuyển từ miền nào sang miền nào? |
| Principal | Danh tính có được xác minh; user/service/tenant nào? |
| Authorization | Action và đối tượng có được phép không? |
| Input constraints | Schema, max size, range, enum, file type, query cost? |
| Side effects | Request có thể tạo/sửa/xóa/gửi dữ liệu gì? |
| Egress | Server có gọi URL/host do bên ngoài kiểm soát không? |
| Failure behavior | Khi auth fail, timeout, partial failure và retry thì sao? |
| Observability | Có request ID, audit và redaction phù hợp không? |
| Test evidence | Test âm tính nào chứng minh kiểm soát này hoạt động? |

## 15. Trình tự thực hành xác định bề mặt và ranh giới cho API mới

### Bước 1 — Khoanh phạm vi và tài sản

Liệt kê dữ liệu nhạy cảm, tài nguyên nghiệp vụ, credential, khả năng quản trị và các yêu cầu độ sẵn sàng. Với API shipment, tài sản quan trọng gồm đơn, địa chỉ, quyền carrier và hệ thống callback.

### Bước 2 — Vẽ luồng dữ liệu, không chỉ vẽ box service

Ghi rõ request đến từ browser/server/carrier, cách qua gateway, service nào đọc database, event đi tới broker và callback được gửi tới đâu. Gắn từng luồng với **chủ thể và quyền dự kiến**.

### Bước 3 — Đánh dấu mọi điểm vượt ranh giới

Phân biệt Internet → edge, edge → service, service → database, service → service, sync → async, server → bên thứ ba và user → admin. Đánh dấu cả chỗ file/event/log được tái sử dụng sau đó.

### Bước 4 — Xác định điều gì là dữ liệu, điều gì là quyết định quyền

`orderId`, `carrierId` và `tenantId` do caller gửi chỉ là **giá trị đầu vào**. Principal và danh sách tenant được phép phải lấy từ một nguồn đã xác minh, có quyền trên từng tài nguyên theo chính sách server.

### Bước 5 — Đặt kiểm soát đúng lớp

Gateway kiểm soát ingress, TLS, identity nền và tải; service bảo vệ đối tượng, trường và bất biến nghiệp vụ; database bảo vệ truy vấn/transaction; worker bảo vệ event và kết nối ra ngoài. Mỗi kiểm soát cần có **owner** và cách xác minh hoạt động.

### Bước 6 — Xác định hành vi lỗi và retry

Ví dụ `401` cho credential thiếu/sai, `403` hoặc `404` theo chính sách quyền, `400`/`422` cho dữ liệu sai, `413` cho body quá lớn, `429` cho rate limit và `503` cho tạm không khả dụng. Phải mô tả khi nào request có thể đã gây tác dụng phụ, và cơ chế idempotency/truy vấn kết quả khi response bị mất.

### Bước 7 — Kiểm thử cả phía bị từ chối

Với mỗi thành công mong đợi, tạo ít nhất một ca **caller khác, tenant khác, action khác, dữ liệu biên và điều kiện quá tải**. Đọc response, log và side effect; một status 403 đúng nhưng database đã bị sửa vẫn là thất bại.

### Bước 8 — Cập nhật bản đồ khi kiến trúc đổi

Thêm một webhook, cho upload file, chuyển TLS termination hoặc dùng search index mới là **thay đổi bề mặt tấn công**. Cần đánh giá ranh giới tin cậy lại, không chờ đến khi có sự cố bảo mật mới vẽ lại sơ đồ.

## 16. Ma trận kiểm thử bảo mật API và ranh giới tin cậy

Ma trận sau là bộ kiểm thử minh họa cho Logistics API, ưu tiên các hành vi quan sát được thay vì chi tiết công nghệ nội bộ.

| Mã test | Trường hợp | Kết quả cần khẳng định |
| --- | --- | --- |
| I01 | Không gửi token trên route yêu cầu auth | `401`/challenge phù hợp, không thực hiện nghiệp vụ |
| I02 | Token hết hạn hoặc sai audience | Bị từ chối, không dùng token sai cho API |
| I03 | Token hợp lệ của tenant B đọc `SHP-9027` thuộc A | `403`/`404` theo hợp đồng, không lộ dữ liệu |
| I04 | Client tự gửi `X-Tenant-Id: TENANT-A` | Không được cấp quyền dựa vào header tự khai |
| I05 | Client tự gửi `ownerId`/`internalStatus` trong body | Không mass-assign, không sửa field cấm |
| I06 | Carrier chưa được giao cố sửa trạng thái kiện | Bị từ chối; trạng thái không đổi |
| I07 | ID con không thuộc ID cha trong nested URI | Không truy cập được bằng cách thay ID con |
| I08 | Query collection/search với ID tenant khác | Không lộ record, count, facets hoặc cursor ngoài quyền |
| I09 | `HEAD`/`304` sau khi quyền bị thu hồi | Không lộ metadata/cache đã cũ trái quyền |
| V01 | JSON sai cú pháp hoặc media type | `400`/`415` theo hợp đồng; không tạo tài nguyên |
| V02 | `weightGrams=0`, mảng quá giới hạn | Lỗi validation đúng trường/giới hạn |
| V03 | Body quá lớn | Bị từ chối sớm, không tiêu thụ tài nguyên không giới hạn |
| V04 | Filter/sort chứa tên trường không hỗ trợ | Không biến input thành truy vấn DB tùy ý |
| V05 | Chuỗi từ client được hiển thị lại trên dashboard | Được encode đúng ngữ cảnh, không thực thi như HTML/script |
| W01 | Webhook không có/không đúng chữ ký | Không cập nhật shipment |
| W02 | Webhook hợp lệ nhưng event bị gửi lại | Không tạo tác dụng phụ nghiệp vụ trùng |
| W03 | Webhook ký hợp lệ của carrier khác | Không cập nhật kiện ngoài phân công |
| E01 | Callback URL dẫn tới vùng mạng bị cấm | Server không kết nối tới đích không được phép |
| E02 | Callback redirect sang đích không được phép | Chính sách egress vẫn được thực thi |
| E03 | Callback lỗi/timeout nhiều lần | Backoff, giới hạn retry và queue không vô hạn |
| F01 | Người không có quyền dùng `documentId` tải file | Không đọc được tài liệu |
| F02 | Upload sai kiểu/kích thước hoặc file bất thường | Bị từ chối/xử lý cô lập theo chính sách |
| C01 | Cache có bản A, B gọi cùng URI | Không trả dữ liệu A cho B |
| R01 | Quá quota ứng dụng | `429`/`Retry-After` theo hợp đồng, không làm quá tải |
| R02 | Search/backend tạm không khả dụng | Trả lỗi vận hành phù hợp, không biến thành “không có dữ liệu” |
| R03 | `POST` có thể đã thực hiện rồi mất response | Retry/đối chiếu không tạo hai shipment ngoài ý định |
| S01 | Service nội bộ dùng quyền rộng đọc tài liệu theo ID client | Không vượt quyền caller do confused deputy |
| S02 | Token nghiệp vụ gọi route admin/debug | Bị từ chối theo phân tách control plane |
| L01 | Log request có bearer token hoặc signed URL | Secret được redaction, log không phát tán dữ liệu |

### 16.1. Một số kịch bản kiểm thử bằng Gherkin

```gherkin
Feature: Ranh giới tin cậy của Logistics API

  Scenario: Token hợp lệ không cho đọc kiện của tenant khác
    Given shipment SHP-9027 thuộc TENANT-A
    And caller tenant B có access token hợp lệ với scope shipments:read
    When caller gọi GET /v1/shipments/SHP-9027
    Then API từ chối theo chính sách 403 hoặc 404 được công bố
    And response không lộ dữ liệu TENANT-A
    And cache không trả bản ghi từng cấp cho TENANT-A

  Scenario: Header tenant tự khai không vượt được phân quyền
    Given caller đã xác thực thuộc TENANT-B
    When caller gửi X-Tenant-Id là TENANT-A
    And gọi GET /v1/shipments
    Then danh sách chỉ nằm trong phạm vi mà caller được phép

  Scenario: Carrier gửi lặp sự kiện đã giao hàng
    Given webhook được xác minh đúng đối tác và đúng chữ ký
    And event EVT-0192 đã được xử lý
    When cùng event được giao lại
    Then hệ thống không phát sinh tác dụng phụ nghiệp vụ sai do lặp

  Scenario: Endpoint callback không được truy cập mạng nội bộ
    Given đối tác đăng ký URL callback không nằm trong chính sách egress
    When hệ thống chuẩn bị gửi webhook
    Then URL bị từ chối hoặc kết nối bị chặn theo chính sách
    And không có credential nội bộ nào bị gửi tới đích đó
```

### 16.2. Đo đúng hậu điều kiện

Không chỉ kiểm tra mã HTTP. Với request không có quyền phải xác nhận **không có bản ghi bị đọc/lộ**, **không có thay đổi trạng thái**, **không có event được phát trái phép**, **không có file được tải** và **không có callback được gửi** ngoài chính sách.

Với rate limit và quá tải, kiểm tra số request được chuyển tới backend, backoff và số job còn tồn tại. Với auth, kiểm tra cả trường hợp token có chữ ký đúng nhưng **sai audience, sai tenant hoặc sai quan hệ đối tượng**.

## 17. Bài tập tình huống: mở thêm tính năng thông báo giao hàng

Nền tảng triển khai hai endpoint mới:

```text
POST /v1/notification-subscriptions
GET  /v1/shipments/{shipmentId}/documents/{documentId}
```

Request đăng ký thông báo:

```json
{
  "shipmentId": "SHP-9027",
  "callbackUrl": "https://partner.example.test/hooks/shipments",
  "events": ["shipment.delivered"]
}
```

Hệ thống sẽ lưu callback, gửi webhook khi trạng thái đổi, cho tải tài liệu giao hàng và ghi log sự kiện.

**Yêu cầu:** tự vẽ một data-flow diagram và ghi ít nhất sáu ranh giới cần kiểm tra. Trả lời những câu hỏi:

1. Nếu tenant B biết `SHP-9027` của tenant A, có được tạo subscription cho kiện của A không? Phải kiểm tra ở bước nào?
2. `callbackUrl` là chuỗi hợp lệ theo định dạng URL đã đủ an toàn để server thực hiện HTTP request chưa?
3. Nếu URL ban đầu hợp lệ nhưng redirect sang một đích nội bộ, lớp nào phải chặn?
4. Nếu đối tác chuyển tiếp một signed URL tài liệu, vì sao phải coi URL đầy đủ như credential và giới hạn thời hạn/phạm vi?
5. Nếu webhook được gửi hai lần do retry, consumer dựa vào đâu để không xử lý trùng?
6. Nếu một worker bị chiếm quyền và có quyền gọi `Documents Service`, cần gì để nó không đọc tài liệu của mọi tenant?
7. `X-Tenant-Id` từ request có phải nguồn tin cậy để xác định tenant không?
8. Những dữ liệu nào tuyệt đối không nên đưa nguyên vào log request hoặc error response?
9. Khi tenant A thu hồi quyền của một carrier, cursor, cache và token đang còn hiệu lực cần được xử lý thế nào?
10. Khi callback thất bại hoặc service quá tải, retry nên giới hạn ra sao để tránh làm sự cố lớn hơn?

**Gợi ý phân tích:** phân quyền phải gắn với principal–action–shipment, không chỉ token có chữ ký; egress cần validation và network policy; signed URL là capability cần quản lý; webhook cần xác thực nguồn và chống replay/lặp; service downstream không được dùng quyền rộng để bỏ qua caller; cache và cursor phải theo quyền hiện tại; callback và retry là bề mặt tấn công **về cả dữ liệu lẫn độ sẵn sàng**.

## 18. Những nhầm lẫn dễ gây thiết kế thiếu an toàn

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “API chạy qua HTTPS nên input đã tin được.” | TLS bảo vệ kênh, không xác minh quyền/ngữ nghĩa nội dung |
| “Đã xác thực ở gateway thì backend không cần kiểm tra gì.” | Gateway có thể xác minh principal; backend vẫn cần object/action policy |
| “ID là UUID ngẫu nhiên nên không cần phân quyền.” | ID có thể bị tiết lộ; biết ID không cấp quyền |
| “Header `X-Tenant-Id` tới từ gateway thì chắc chắn đáng tin.” | Cần chứng minh gateway đã ghi đè header tự khai và kết nối backend được bảo vệ |
| “Tài nguyên trong private subnet đều an toàn.” | Dịch vụ nội bộ có quyền khác nhau và có thể bị cấu hình sai/chiếm quyền |
| “JSON đúng schema thì không thể gây lỗi.” | Còn quyền, trạng thái, injection ở sink và chi phí xử lý |
| “Dữ liệu trong database đã được kiểm tra một lần nên an toàn để hiển thị.” | Dữ liệu vẫn cần encode và phân quyền tại điểm sử dụng |
| “Chữ ký webhook đúng tức carrier được sửa mọi kiện.” | Chữ ký chứng minh nguồn theo hợp đồng; vẫn cần quyền trên đối tượng |
| “URL callback bắt đầu bằng https là chắc chắn an toàn.” | Cần egress allowlist/policy, kiểm tra đích thực tế và redirect |
| “CORS chặn mọi client không được phép gọi API.” | CORS là kiểm soát browser, không thay thế auth/API policy |
| “Đã rate limit thì không cần object authorization.” | Hai loại kiểm soát bảo vệ hai mục tiêu khác nhau |
| “`503` cho biết chắc chắn thao tác ghi chưa chạy.” | Gateway có thể trả lỗi sau khi backend đã xử lý; phải đối chiếu |
| “Log càng nhiều raw payload càng tốt.” | Secret và dữ liệu cá nhân có thể bị phát tán qua hệ thống giám sát |
| “Bảo vệ endpoint GET chi tiết là đủ.” | Collection, search, batch, file, export, cache và webhook cũng có thể rò rỉ |

## 19. Checklist trước khi bàn giao một API tích hợp

1. **Có bản đồ thành phần và luồng dữ liệu:** Internet, gateway, service, database, queue, storage, log và kết nối ra ngoài.
2. **Đã liệt kê asset:** bí mật, dữ liệu khách hàng, quyền thao tác, tính toàn vẹn sự kiện và năng lực phục vụ.
3. **Đã chỉ ra mọi trust boundary:** không dùng “nội bộ” làm lời bảo đảm duy nhất.
4. **Đã phân loại đầu vào không tin cậy:** path/query/header/body/file/event/callback/config và dữ liệu được đọc lại.
5. **Đã xác định danh tính thực:** token/API key/mTLS, issuer/audience, nguồn header tin cậy và quyền delegated.
6. **Đã kiểm tra quyền object và field:** tenant, owner, quan hệ, action và trạng thái hiện tại, kể cả nested/batch/list.
7. **Đã kiểm soát parsing và validation:** schema, kích thước, thời gian, số phần tử, media type và input mơ hồ qua proxy.
8. **Đã bảo vệ dữ liệu tại điểm sử dụng:** parameterized query, output encoding, allowlist field và kiểm soát nội dung file.
9. **Đã bảo vệ async và egress:** producer/consumer identity, webhook signature/replay, callback destination, timeout và network policy.
10. **Đã quản lý cache và dữ liệu phụ:** ETag, signed URL, cursor, facets, count, export và log theo quyền hiện tại.
11. **Đã giới hạn chi phí:** quota, concurrent calls, fan-out, queue, retry budget và `Retry-After` phù hợp.
12. **Đã quy định lỗi an toàn:** `401`/`403`/`404`, `400`/`422`/`413`, `429`/`503`; không làm lộ chi tiết nhạy cảm.
13. **Đã bảo vệ thay đổi trạng thái:** điều kiện ở điểm ghi, transaction, idempotency và kiểm tra race.
14. **Đã kiểm thử âm tính và hậu điều kiện:** caller khác/tenant khác, ID tham chiếu, file, webhook, callback, cache và service trung gian.
15. **Đã phân công owner và quản lý thay đổi:** thêm endpoint, proxy, plugin, service hoặc kho dữ liệu phải đánh giá lại bản đồ bề mặt tấn công.

## 20. Tổng kết

**Bề mặt tấn công của API** không chỉ là tập endpoint public; nó bao gồm mọi nơi dữ liệu hoặc yêu cầu có thể đi vào, được lưu, biến đổi, phát lại hay khiến hệ thống kết nối ra ngoài. **Ranh giới tin cậy** là nơi cần chứng minh rằng dữ liệu, danh tính, hành động và mức quyền được sử dụng ở phía nhận thực sự phù hợp với hợp đồng.

Thiết kế an toàn bắt đầu từ **bản đồ asset và luồng dữ liệu**, tiếp tục bằng phân loại input, xác thực nguồn, phân quyền đối tượng, validation, bảo vệ dữ liệu tại sink, kiểm soát egress, chống lạm dụng tài nguyên và kiểm thử âm tính. Một API có thể sử dụng HTTP và schema rất đúng nhưng vẫn không an toàn nếu bỏ sót bất kỳ đường truy cập phụ nào. Nhận diện đúng bề mặt và ranh giới giúp các hệ thống tích hợp bảo vệ dữ liệu, giữ đúng trạng thái nghiệp vụ và vận hành tin cậy khi mở rộng.
