# API nội bộ, API đối tác và API công khai

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **API nội bộ (internal API)**, **API đối tác (partner API)** và **API công khai (public API)** theo **đối tượng sử dụng và phạm vi công bố hợp đồng**.
- Nhận diện sự khác nhau về trách nhiệm đối với dữ liệu, bảo mật, khả năng tương thích, tài liệu, giới hạn truy cập và hỗ trợ vận hành.
- Thiết kế một chức năng nghiệp vụ cho các nhóm người dùng API khác nhau mà không vô tình làm lộ dữ liệu hoặc tạo phụ thuộc khó nâng cấp.
- Chọn phạm vi công bố phù hợp cho một nhu cầu tích hợp và diễn đạt quyết định bằng **hợp đồng API** rõ ràng.

## 1. Một chức năng nghiệp vụ có thể có nhiều nhóm người gọi

Giả sử một nền tảng thương mại điện tử quản lý sản phẩm, tồn kho, đơn hàng và tài khoản khách hàng. Nhiều thành phần cần lấy dữ liệu từ nền tảng:

- **Dịch vụ kho** và **dịch vụ đơn hàng** do cùng tổ chức phát triển cần trao đổi trạng thái giữ hàng.
- **Doanh nghiệp vận chuyển** đã ký kết tích hợp cần xem các đơn giao hàng được chỉ định và cập nhật trạng thái giao.
- **Nhà phát triển bên ngoài** muốn xây ứng dụng tra cứu sản phẩm hoặc tích hợp bán hàng theo một chương trình mở cho nhiều nhà phát triển.

Ba nhu cầu có thể đều sử dụng HTTPS, JSON, OAuth hoặc một API gateway. Điểm khác nhau chính là **ai được phép sử dụng hợp đồng**, **họ được truy cập phạm vi dữ liệu nào**, và **nhà cung cấp phải cam kết điều gì khi thay đổi API**.

**API là một hợp đồng giao tiếp**: nó xác định yêu cầu hợp lệ, dữ liệu và ý nghĩa trường, quy tắc truy cập, kết quả, lỗi, giới hạn và kỳ vọng vận hành. Việc gọi API là “nội bộ”, “đối tác” hay “công khai” chủ yếu phân loại **đối tượng tiêu thụ hợp đồng**, không phải kiểu cú pháp giao thức.

## 2. Ba nhóm API được hiểu như thế nào?

### 2.1. API nội bộ (internal API)

**API nội bộ** phục vụ các ứng dụng, dịch vụ hoặc nhóm phát triển **bên trong phạm vi quản trị của một tổ chức**. Ví dụ:

- Dịch vụ đơn hàng gọi dịch vụ tồn kho để kiểm tra hoặc giữ hàng.
- Backend chăm sóc khách hàng gọi dịch vụ hồ sơ để đọc thông tin được phân quyền.
- Công cụ vận hành truy vấn dữ liệu tổng hợp phục vụ nhân viên có quyền truy cập.

Đặc điểm thường gặp:

- Người dùng API là các nhóm phát triển và dịch vụ đã biết; có quy trình nội bộ để xác định **chủ sở hữu** và liên hệ khi gặp lỗi.
- Có thể triển khai trong mạng riêng, cụm Kubernetes hoặc nền tảng nội bộ, nhưng đôi khi cũng đi qua Internet hoặc mạng công ty. **Vị trí mạng không thay thế phân quyền.**
- Hai đội có thể phối hợp nâng cấp nhanh hơn so với khi phục vụ hàng nghìn bên ngoài; dù vậy API nội bộ được nhiều đội dùng vẫn cần tài liệu và kế hoạch tương thích.
- Các ràng buộc như tenant, quyền của người dùng cuối, dữ liệu nhạy cảm và giới hạn tải vẫn phải được kiểm tra.

Ví dụ hợp đồng nội bộ: `POST /internal/inventory/reservations` để giữ hàng theo định danh đơn; quyền thực thi chỉ cấp cho dịch vụ đặt hàng, với định danh dịch vụ được xác thực. Chữ `internal` trong đường dẫn chỉ là một quy ước đặt tên; nó **không tự tạo ranh giới bảo mật**.

### 2.2. API đối tác (partner API)

**API đối tác** dành cho **các tổ chức bên ngoài đã được lựa chọn, đăng ký hoặc ký thỏa thuận**. Họ dùng API để thực hiện quy trình tích hợp cụ thể: vận chuyển, đối soát, cung ứng hàng hóa, phân phối bảo hiểm, thanh toán hoặc đồng bộ dữ liệu.

Đặc điểm thường gặp:

- Cần **onboarding**: xác định tổ chức, ứng dụng/kết nối, môi trường thử nghiệm, quyền được cấp và đầu mối hỗ trợ.
- Hợp đồng chỉ công bố những thao tác phục vụ mối quan hệ hợp tác, chẳng hạn tra cứu **đơn hàng được giao cho chính đối tác đó**, không truy cập toàn bộ dữ liệu nội bộ.
- Có thể yêu cầu chính sách bảo mật và xác thực theo mức rủi ro: OAuth 2.0, mTLS, chữ ký thông điệp hoặc kết hợp các cơ chế này; không có một cơ chế phù hợp cho mọi bài toán.
- Dữ liệu trao đổi, cách xử lý sai lệch, độ trễ, lỗi, hạn mức và quy trình thay đổi có thể được quy định trong thỏa thuận tích hợp.
- Hệ thống của đối tác thường phát hành theo lịch riêng, nên thay đổi phá vỡ hợp đồng có thể gây gián đoạn kinh doanh.

Ví dụ: API dành cho hãng vận chuyển chỉ cho phép cập nhật trạng thái các kiện hàng thuộc **hợp đồng và tenant của hãng đó**. Không được tin một `partnerId` do client tự gửi nếu định danh đó chưa được kiểm tra với danh tính đã xác thực.

### 2.3. API công khai (public API)

**API công khai** là API có hợp đồng hoặc chương trình sử dụng **được công bố rộng rãi cho một cộng đồng nhà phát triển**, không giới hạn ở một danh sách đối tác được chọn sẵn. Ví dụ: API danh mục sản phẩm, API bản đồ hoặc API thanh toán dành cho các ứng dụng đăng ký qua developer portal.

Đặc điểm thường gặp:

- Có tài liệu dễ tiếp cận, quy trình đăng ký/sử dụng minh bạch, mẫu code, hạn mức, điều khoản và chính sách thay đổi.
- Người dùng API có thể dùng ngôn ngữ, nền tảng và phiên bản ứng dụng rất đa dạng; khó biết đầy đủ ai đang phụ thuộc vào trường dữ liệu nào.
- Cần xem hợp đồng là **sản phẩm được duy trì lâu dài**: khả năng tương thích, phiên bản, deprecation, lỗi nhất quán, metrics và hỗ trợ developer.
- Thường cần chống lạm dụng, giới hạn quota/rate, giám sát, quy trình xử lý khóa bị lộ và bảo vệ dữ liệu người dùng.

**“Công khai” không đồng nghĩa “không cần đăng nhập” hoặc “được xem mọi dữ liệu”.** Một API có tài liệu công khai vẫn có thể yêu cầu đăng ký ứng dụng, token, sự đồng ý của người dùng và kiểm tra quyền trên **từng tài nguyên**. Ngược lại, một endpoint đọc dữ liệu thực sự công khai có thể cho phép yêu cầu ẩn danh nhưng vẫn cần chống lạm dụng.

### 2.4. So sánh nhanh

| Tiêu chí | API nội bộ | API đối tác | API công khai |
| --- | --- | --- | --- |
| **Người sử dụng chính** | Dịch vụ, ứng dụng và đội ngũ trong tổ chức | Các tổ chức bên ngoài được cho phép tích hợp | Nhiều nhà phát triển hoặc ứng dụng có thể đăng ký sử dụng |
| **Cách cấp quyền** | Danh tính workload/người dùng, IAM, quy tắc tổ chức | Danh tính từng đối tác và từng ứng dụng; scopes, tài nguyên được gán | Đăng ký ứng dụng, token/API key theo mô hình; phân quyền theo người dùng hoặc ứng dụng |
| **Dữ liệu lộ ra** | Theo trách nhiệm và quyền của hệ thống nội bộ | Chỉ phần dữ liệu được thỏa thuận cho đối tác tương ứng | Chỉ dữ liệu và hành động được phép công bố cho nhóm sử dụng |
| **Tài liệu và onboarding** | Catalog nội bộ, owner, hợp đồng, runbook | Hướng dẫn tích hợp, sandbox, quy trình cấp credential, hỗ trợ | Developer portal, quickstart, reference, SDK nếu cần, chính sách sử dụng |
| **Thay đổi hợp đồng** | Có thể phối hợp qua các team; vẫn phải giữ tương thích cho consumer đang chạy | Thông báo theo đầu mối, lộ trình chuyển đổi và thỏa thuận | Khả năng tương thích ưu tiên cao; công bố phiên bản, deprecation và thời hạn hỗ trợ |
| **Hạn mức và vận hành** | Ngân sách giữa dịch vụ, timeout, SLO nội bộ | Hạn mức theo đối tác, theo ứng dụng, giám sát tích hợp | Quota/rate theo ứng dụng, chống lạm dụng, thông báo sự cố diện rộng |
| **Ví dụ** | Giữ tồn kho giữa hai service | Đối tác vận chuyển cập nhật giao hàng | Developer tra cứu catalog qua API được công bố |

Bảng mô tả **xu hướng thiết kế**, không phải các quy tắc bắt buộc tuyệt đối. Một API nội bộ có thể cần cam kết chặt chẽ hơn API công khai nếu xử lý giao dịch trọng yếu; API đối tác cũng có thể dùng chính tài liệu hoặc cơ sở hạ tầng chung với API công khai.

## 3. Những cách phân loại dễ bị nhầm

Ba nhóm trên trả lời câu hỏi **ai được phép sử dụng API như một consumer của hợp đồng?**. Chúng độc lập với một số trục phân loại khác:

| Trục phân loại khác | Các khả năng | Vì sao không đồng nhất với internal/partner/public? |
| --- | --- | --- |
| **Vị trí truy cập** | `localhost`, mạng riêng, Internet | API nội bộ có thể đi qua mạng công cộng với kết nối an toàn; API công khai có thể được phục vụ qua hạ tầng riêng sau gateway. |
| **Kiểu giao tiếp** | REST/HTTP, GraphQL, gRPC, SOAP, webhook | Cùng một giao thức có thể phục vụ bất kỳ nhóm consumer nào. |
| **Mô hình tương tác** | Đồng bộ request–response, job bất đồng bộ, event | Công khai API không có nghĩa request phải chờ kết quả ngay hoặc buộc dùng REST. |
| **Mô hình xác thực** | API key, OAuth 2.0, mTLS, chữ ký request | Cơ chế xác thực phụ thuộc nguy cơ và loại client, không chỉ nhãn phân loại. |
| **Mức nhạy cảm dữ liệu** | Dữ liệu công cộng, dữ liệu tenant, dữ liệu cá nhân | Một public API có thể cho phép chủ tài khoản xem thông tin riêng bằng token phù hợp; một internal API vẫn có thể chứa dữ liệu rất nhạy cảm. |
| **Hình thức triển khai** | Monolith, microservice, serverless, gateway | Cấu trúc code và nơi chạy không quyết định cộng đồng consumer. |

Hai lưu ý:

1. **Local API** (lời gọi trong cùng tiến trình) và **internal API** (API dành cho người sử dụng trong tổ chức) là hai ý khác nhau. Hai microservice nội bộ có thể trao đổi qua mạng.
2. **Public endpoint** (cho phép truy cập từ Internet) và **public API** (hợp đồng được mở cho nhiều developer) không đồng nghĩa. Một partner API có thể cần endpoint công khai trên Internet để đối tác kết nối, nhưng vẫn giới hạn chặt chẽ danh tính và quyền của từng đối tác.

## 4. Một tình huống có ba lớp hợp đồng

Giả sử công ty vận hành nền tảng bán lẻ. Hệ thống quản lý đơn hàng có dữ liệu chi tiết như giá vốn, địa chỉ khách, lịch sử kiểm soát rủi ro, mã vận đơn và trạng thái thanh toán.

Không nên đưa cùng một cấu trúc cơ sở dữ liệu lên tất cả API chỉ vì ba nhóm consumer đều cần xem “đơn hàng”. Có thể tổ chức thành các **bề mặt hợp đồng** riêng:

```mermaid
flowchart TB
    subgraph Clients[Nhóm người sử dụng]
      I[Ứng dụng nội bộ]
      P[Hệ thống đối tác vận chuyển]
      D[Ứng dụng developer bên ngoài]
    end
    subgraph Edges[Bề mặt hợp đồng và kiểm soát truy cập]
      IA[Internal API<br/>IAM / workload identity]
      PA[Partner API<br/>Định danh và phạm vi từng đối tác]
      PUB[Public API<br/>Đăng ký app, scope, quota]
    end
    subgraph Platform[Nền tảng nghiệp vụ]
      S[Dịch vụ đơn hàng]
      DB[(Kho dữ liệu nghiệp vụ)]
    end
    I --> IA
    P --> PA
    D --> PUB
    IA --> S
    PA --> S
    PUB --> S
    S --> DB
```

Các bề mặt hợp đồng này có thể được hiện thực bằng gateway, backend-for-frontend, adapter hoặc endpoint của cùng một service. Sơ đồ trình bày **ranh giới hợp đồng và phân quyền**, không bắt buộc mỗi hộp là một microservice hay một lần nhảy mạng.

### 4.1. Bề mặt nội bộ: thông tin đủ phục vụ phối hợp nghiệp vụ

Ví dụ, dịch vụ kho cần cập nhật khả năng giữ hàng theo đơn:

```http
POST /internal/v1/inventory/reservations HTTP/1.1
Host: inventory.internal.example.test
Authorization: Bearer <service-access-token>
Content-Type: application/json
Idempotency-Key: reserve-order-7821

{
  "orderId": "ord_7821",
  "items": [{"sku": "P-01", "quantity": 2}]
}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "res_618",
  "orderId": "ord_7821",
  "status": "reserved"
}
```

Hợp đồng này quy định thao tác giữ hàng, ngữ nghĩa `quantity`, `reservationId`, kết quả khi hết tồn, thời hạn giữ hàng, xử lý cạnh tranh và retry. Dù client nằm trong cùng công ty, server vẫn phải xác thực danh tính và phân quyền **dịch vụ nào có quyền giữ tồn**. `Idempotency-Key` trong ví dụ là một thỏa thuận do hai bên triển khai, không tự có tác dụng nếu backend không lưu và kiểm soát xử lý trùng.

### 4.2. Bề mặt đối tác: dữ liệu đúng phạm vi hợp đồng

Hãng vận chuyển chỉ cần nhận danh sách lô hàng **được giao cho họ**, thông tin nhận hàng cần thiết và quyền cập nhật trạng thái. Ví dụ:

```http
GET /partner/v1/shipments?status=ready&limit=20 HTTP/1.1
Host: partner-api.example.test
Authorization: Bearer <partner-access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "shipmentId": "shp_103",
      "reference": "ord_7821",
      "recipient": {"name": "Nguyen A", "district": "Quan 1"},
      "status": "ready"
    }
  ],
  "nextCursor": null
}
```

Điểm quyết định là **danh tính đối tác lấy từ thông tin được xác thực** và máy chủ giới hạn dữ liệu theo đối tác đã được phân công. Nếu query hỗ trợ `partnerId`, server vẫn phải đối chiếu với quyền; không được tin rằng `?partnerId=other-company` là hợp lệ chỉ vì client gửi tới. Không trả giá vốn, đánh giá rủi ro hay dữ liệu khách hàng không cần thiết cho việc giao hàng.

Địa chỉ thực tế có thể cần đầy đủ cho khâu giao hàng. Khi đó hợp đồng phải quy định chính xác **bên nào được đọc**, ở bước nào, dùng vào mục đích gì, lưu trong bao lâu và cách bảo vệ dữ liệu khi truyền, khi ghi log hoặc khi đối tác lưu trữ.

### 4.3. Bề mặt công khai: ổn định, tự khám phá và có giới hạn rõ

Một API danh mục có thể mở cho nhiều developer:

```http
GET /v1/catalog/products?limit=2 HTTP/1.1
Host: api.example.test
Authorization: Bearer <app-access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60

{
  "items": [
    {"id":"P-01","name":"Binh giu nhiet","price":{"amount":180000,"currency":"VND"}},
    {"id":"P-02","name":"So tay","price":{"amount":35000,"currency":"VND"}}
  ],
  "nextCursor": "cursor_sample_2"
}
```

Ví dụ cho thấy response chỉ chứa dữ liệu được phép công bố. `Cache-Control: public` **chỉ phù hợp khi response không chứa thông tin cá nhân, phân quyền theo người dùng hoặc dữ liệu nhạy cảm**; nếu catalog có giá cá nhân hóa, điều kiện quyền hoặc dữ liệu tenant, phải thiết kế cache key và chính sách cache phù hợp hơn, thậm chí `no-store`. Việc có `Bearer` ở request không tự làm mọi response đều riêng tư, nhưng tuyệt đối không đánh dấu dữ liệu riêng tư thành có thể dùng chung.

Đối với developer không có quan hệ hỗ trợ trực tiếp, tài liệu phải giải thích rõ `amount` là số nguyên theo đơn vị VND, `currency` sử dụng mã tiền tệ nào, `limit` tối đa bao nhiêu, cách dùng `nextCursor`, quyền cần thiết, lỗi có thể nhận và cách xử lý khi bị giới hạn lưu lượng.

## 5. Thiết kế bảo mật từ đối tượng và ranh giới tin cậy

### 5.1. Xác thực, phân quyền và phạm vi dữ liệu là ba câu hỏi riêng

- **Xác thực (authentication):** ai đang gọi? Ví dụ workload `order-service`, ứng dụng của đối tác vận chuyển `partner-a` hoặc một ứng dụng developer.
- **Phân quyền (authorization):** danh tính đó có được thực hiện hành động này trên tài nguyên này không?
- **Lọc phạm vi dữ liệu (data scoping):** kết quả trả về chỉ gồm những bản ghi/trường mà danh tính có quyền biết hay chưa?

Ví dụ, token của đối tác A được phép gọi `GET /partner/v1/shipments/shp_103` không có nghĩa họ được xem `shp_104` thuộc đối tác B. Backend phải kiểm tra quyền trên **đối tượng cụ thể**; chỉ kiểm tra token hợp lệ ở gateway là chưa đủ. Đây là dạng rủi ro truy cập tài nguyên sai quyền thường được gọi là **Broken Object Level Authorization (BOLA)**.

### 5.2. Biện pháp thường gặp theo nhóm

| Nhu cầu | Nội bộ | Đối tác | Công khai |
| --- | --- | --- | --- |
| Nhận diện bên gọi | Workload identity, token ngắn hạn, mTLS khi phù hợp | Credential riêng cho từng đối tác/ứng dụng, OAuth 2.0 hoặc mTLS theo hợp đồng | OAuth 2.0 cho truy cập có quyền; API key có thể phù hợp cho định danh ứng dụng/định mức ở chức năng ít nhạy cảm |
| Quyền thực hiện | Service scopes, RBAC/ABAC theo tài nguyên | Scopes và giới hạn tenant/đối tác; quyền cập nhật đối tượng được giao | Scopes, consent, kiểm tra resource owner/tenant |
| Bảo vệ đường truyền | TLS/mTLS hoặc bảo vệ tương đương theo kiến trúc | TLS, kiểm soát chứng chỉ, chữ ký webhook khi dùng | TLS, token/secret an toàn, chính sách CORS khi phục vụ trình duyệt |
| Chống lạm dụng | Network policy, quota, timeout, giới hạn concurrency | Rate limit và audit theo từng đối tác | Rate limit/quota, chống bot hoặc abuse, xử lý credential bị lộ |
| Quản lý dữ liệu | Phân loại dữ liệu, chỉ cấp quyền cần thiết, không log bí mật | Tối thiểu hóa dữ liệu, thỏa thuận sử dụng và lưu giữ | Chỉ công bố dữ liệu đúng quyền, bảo vệ dữ liệu người dùng và quyền thu hồi |

**API key** tự nó chủ yếu nhận diện ứng dụng hoặc dùng để áp hạn mức, không mặc nhiên thay thế được phân quyền theo người dùng hay đối tượng. **CORS** là cơ chế trình duyệt, không phải lớp xác thực của API. **IP allowlist** có thể là lớp phòng vệ bổ sung, nhưng không nên là căn cứ duy nhất để tin một đối tác.

### 5.3. Nguyên tắc dữ liệu tối thiểu

Một response nên phục vụ đúng nhu cầu của consumer:

- Internal API chỉ trả những trường cần cho nghiệp vụ được cấp phép.
- Partner API chỉ cung cấp bản ghi/chi tiết gắn với đối tác và mục đích hợp tác.
- Public API chỉ trả dữ liệu mà người dùng hoặc ứng dụng đã được cấp quyền xem.

Không sử dụng cách “trả nguyên model database rồi ẩn ở giao diện”. Client bên ngoài vẫn nhận toàn bộ payload. Nếu cần ba cách nhìn dữ liệu, hãy thiết kế DTO/schema riêng hoặc các lớp ánh xạ có kiểm thử quyền và hợp đồng.

## 6. Hợp đồng và vòng đời thay đổi theo cộng đồng consumer

### 6.1. API nội bộ: tốc độ phát triển đi kèm quản lý phụ thuộc

Trong một tổ chức, chủ dịch vụ có thể biết các consumer thông qua service catalog, telemetry hoặc trao đổi trực tiếp. Điều này giúp điều phối một thay đổi, nhưng không bảo đảm tất cả ứng dụng đều deploy cùng lúc.

Khi muốn bỏ trường `reservationId`, chủ API cần tìm những dịch vụ đang dùng, thông báo thay đổi, cập nhật test và theo dõi lưu lượng phiên bản cũ. Một API nội bộ phổ biến vẫn có nguy cơ phá vỡ hợp đồng như API bên ngoài.

### 6.2. API đối tác: biến thay đổi kỹ thuật thành thay đổi tích hợp có kiểm soát

Đối tác có thể không được phép hoặc không có nguồn lực nâng cấp ngay trong tuần. Một hợp đồng tốt nên mô tả:

1. Cách cấp credential, môi trường sandbox và dữ liệu thử nghiệm.
2. Tài liệu endpoint, schema, ngữ nghĩa field, lỗi và mẫu request/response.
3. Hạn mức, timeout, idempotency, chính sách retry và cách đối soát trạng thái.
4. Cơ chế trao đổi khi có sự cố, cách xử lý thay đổi API, thời gian chuyển tiếp và mốc ngừng hỗ trợ.
5. Quy tắc bảo mật dữ liệu, quyền theo đối tác, audit và quy trình thu hồi truy cập.

Chính sách hỗ trợ hoặc SLA là **thỏa thuận được công bố**, không thể tự suy ra chỉ từ việc API được gọi là “partner”.

### 6.3. API công khai: thiết kế tương thích là một phần của sản phẩm

Với nhiều consumer không được biết trực tiếp, provider cần đặc biệt cẩn trọng:

- **Thêm trường tùy chọn** thường ít gây gián đoạn hơn xóa trường hoặc đổi kiểu, nhưng vẫn nên kiểm tra consumer có parser quá chặt hay không.
- **Không thay đổi ngữ nghĩa âm thầm**: đổi `amount` từ VND sang đơn vị nghìn VND mà giữ tên và kiểu số là một thay đổi phá hợp đồng.
- Mã lỗi và khả năng retry là một phần hành vi quan trọng. Tránh chuyển một lỗi nghiệp vụ cụ thể thành `500` mơ hồ.
- Có thể dùng URI version như `/v1`, media type hoặc cách quản lý phiên bản khác; **đánh số phiên bản không thay thế việc duy trì tương thích**.
- Khi buộc phải phá hợp đồng, công bố hướng di chuyển, ví dụ đối chiếu trường cũ/mới, lịch deprecation và thời điểm ngừng phục vụ.

OpenAPI có thể mô tả HTTP endpoints, schema, authentication và response; gRPC/Protobuf dùng cơ chế mô tả dịch vụ và thông điệp riêng. Spec phải đi cùng **ngữ nghĩa nghiệp vụ** và ví dụ vì chỉ khai báo `type: integer` không nói rõ đó là tiền, đơn vị, phạm vi hay quy tắc làm tròn.

### 6.4. Độ tin cậy và trách nhiệm của provider

Những câu hỏi cần được giải đáp bằng hợp đồng hoặc vận hành:

| Chủ đề | Điều cần xác định |
| --- | --- |
| **Timeout/deadline** | Thời gian phản hồi được kỳ vọng; client nên kết thúc chờ sau bao lâu? |
| **Retry** | Những lỗi nào có thể thử lại? Có `Retry-After` hoặc idempotency key không? |
| **Kết quả không chắc chắn** | Client làm gì khi tạo đơn thành công phía server nhưng response bị mất? |
| **Rate limit/quota** | Giới hạn theo danh tính nào, cách tính, HTTP `429`, cách xin tăng quota? |
| **Mã lỗi** | Cấu trúc lỗi nhất quán, mã nghiệp vụ ổn định, thông điệp có thể hành động? |
| **Theo dõi** | Request ID, trace, metric, kênh thông báo sự cố và audit quyền truy cập? |
| **Phiên bản** | Những phiên bản nào còn hỗ trợ, thông báo thay đổi và thời hạn nâng cấp? |

Các câu hỏi này xuất hiện ở **cả ba nhóm API**. Điểm khác nằm ở việc chủ API có thể phối hợp với consumer bằng cách nào, mức độ tự phục vụ và phạm vi cam kết.

## 7. Chọn loại API khi thiết kế tích hợp

Thay vì gắn nhãn sau khi code xong, hãy xác định consumer và hợp đồng ngay từ đầu. Một quy trình ra quyết định:

1. **Liệt kê consumer**: những nhóm hoặc tổ chức nào cần gọi? Có bao nhiêu, ai quản trị họ?
2. **Xác định mục đích và quyền dữ liệu**: consumer cần thao tác gì, trên dữ liệu của ai? Ai được phép đại diện cho người dùng cuối?
3. **Chọn phạm vi công bố**: chỉ trong tổ chức, một tập đối tác được chọn, hay một chương trình dành cho cộng đồng developer?
4. **Thiết kế hợp đồng**: request, response, schema, lỗi, xác thực, scopes, kiểm soát tenant, idempotency và giới hạn lưu lượng.
5. **Thiết kế vòng đời**: cách onboarding, tài liệu, sandbox, test hợp đồng, versioning, support, deprecation.
6. **Kiểm tra an toàn và vận hành**: quyền từng đối tượng, rate limit, giám sát, log, deadline và kế hoạch khi phụ thuộc thất bại.

### 7.1. Ma trận lựa chọn

| Tình huống | Lựa chọn thường hợp lý | Lý do |
| --- | --- | --- |
| Dịch vụ kho dùng thông tin do dịch vụ đơn hàng quản lý trong cùng doanh nghiệp | **Internal API** | Consumer thuộc cùng tổ chức, nhưng vẫn cần contract và danh tính workload. |
| 12 nhà vận chuyển tích hợp nhận đơn được gán theo hợp đồng | **Partner API** | Cần onboarding riêng, quyền theo đối tác, dữ liệu tối thiểu và hỗ trợ thay đổi. |
| Nhiều developer tự đăng ký đọc danh mục sản phẩm | **Public API** | Cần tài liệu tự phục vụ, hợp đồng ổn định và chống lạm dụng. |
| Công cụ nội bộ cần tra sản phẩm từ dịch vụ catalog mở cho bên ngoài | **Có thể dùng public API**, hoặc một internal contract riêng nếu khác nhu cầu | Phân loại theo hợp đồng và quyền sử dụng, không ép mỗi hệ thống phải có một endpoint độc lập. |
| Một đối tác gọi endpoint từ Internet qua HTTPS | **Vẫn là partner API** nếu quyền sử dụng chỉ cấp cho đối tác cụ thể | Mạng công cộng không làm API trở thành public API. |
| API có tài liệu công khai nhưng chỉ dữ liệu của chủ tài khoản khi đăng nhập | **Public API có xác thực và phân quyền** | Công khai về chương trình tích hợp, không công khai dữ liệu riêng tư. |

### 7.2. Có nên dùng một endpoint cho cả ba nhóm?

Có thể chia sẻ **lõi logic nghiệp vụ** và thậm chí một số endpoint nếu hợp đồng, dữ liệu, chính sách và nhịp thay đổi thật sự giống nhau. Nhưng một API “mọi đối tượng đều dùng chung” dễ tạo các điều kiện phức tạp:

- Đối tác và developer công khai vô tình nhận trường nội bộ.
- Quy tắc phân quyền cho từng nhóm bị trộn, khó xác minh.
- Thay đổi nhanh phục vụ nội bộ làm gãy ứng dụng bên ngoài.
- Hạn mức chung khiến một nhóm chiếm tài nguyên của nhóm khác.
- Thông điệp lỗi vô tình chứa chi tiết kỹ thuật hoặc dữ liệu nhạy cảm.

Giải pháp thường là **tái sử dụng logic phía sau các hợp đồng riêng**, dùng gateway, facade hoặc adapter khi lợi ích lớn hơn chi phí vận hành. Không nhất thiết tách ba microservice; điều cần tách rõ là **quyền truy cập, dữ liệu được công bố và trách nhiệm tương thích**.

## 8. Những hiểu lầm thường gặp

| Khẳng định | Cách hiểu đúng |
| --- | --- |
| “API nội bộ nằm trong VPN nên không cần auth.” | Mạng riêng giảm khả năng truy cập từ bên ngoài, nhưng vẫn có tài khoản bị chiếm, dịch vụ lỗi cấu hình và truy cập ngang trái quyền. |
| “Partner API chạy trên Internet là public API.” | Đối tác được cấp quyền theo danh sách/thỏa thuận; vị trí endpoint không đổi đối tượng consumer. |
| “Public API tức là không cần token.” | Public API có thể yêu cầu đăng ký ứng dụng, token, scope, consent và giới hạn tài nguyên. |
| “Chỉ cần API key là đã phân quyền đầy đủ.” | API key có thể định danh ứng dụng; quyền theo tenant, người dùng và từng tài nguyên vẫn phải được kiểm tra riêng. |
| “Internal API có thể đổi bất cứ lúc nào.” | Các service deploy độc lập có thể đang phụ thuộc vào schema cũ; thay đổi cần thống kê consumer, test và phối hợp. |
| “Dùng chung database model làm response sẽ tiết kiệm nhất.” | Model nội bộ thường chứa trường không cần công bố và gắn chặt API vào cấu trúc dữ liệu, tăng nguy cơ rò rỉ và phá tương thích. |
| “Viết OpenAPI là đủ cho hợp đồng.” | Schema là khung kỹ thuật; vẫn cần giải thích ngữ nghĩa trường, quyền, lỗi, timeout, retry và quy trình thay đổi. |

## 9. Bài tập thực hành: thiết kế ba giao diện cho nền tảng đặt vé

Một nền tảng đặt vé có ba nhu cầu:

- Dịch vụ thanh toán nội bộ cần xác nhận thanh toán và cập nhật trạng thái giữ chỗ.
- Đại lý bán vé được ký hợp đồng cần tạo booking cho khách của đại lý, tra cứu trạng thái và hoàn vé theo điều kiện thương mại.
- Nhà phát triển bất kỳ có thể đăng ký để tìm sự kiện và xem số lượng vé còn khả dụng công khai.

**Yêu cầu:** Xác định nhóm API, các quyền dữ liệu tối thiểu và một rủi ro quan trọng của mỗi nhu cầu. Sau đó giải thích cách ngăn việc một đại lý truy vấn booking của đại lý khác bằng cách đổi `bookingId`.

**Gợi ý đáp án:**

| Consumer | Phạm vi API | Quyền tối thiểu | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| Dịch vụ thanh toán nội bộ | Internal API | Xác nhận thanh toán/tra cứu booking được phép, có workload identity | Xử lý thanh toán trùng khi timeout, quyền service quá rộng |
| Đại lý bán vé | Partner API | Tạo/tra booking thuộc đại lý, hoàn vé trong quyền đã cấp | Truy cập chéo tenant, lộ dữ liệu khách, retry tạo booking trùng |
| Developer tìm sự kiện | Public API | Đọc thông tin sự kiện và tồn vé được phép công bố | Quota, scraping/lạm dụng, dữ liệu tồn vé cũ hoặc cache sai |

Để ngăn đại lý A xem đơn của đại lý B, server xác thực danh tính đại lý A, xác định tenant và quyền từ token/credential đáng tin cậy, sau đó **đối chiếu quyền sở hữu `bookingId` tại nơi đọc dữ liệu**. Có thể áp dụng filter tenant tại truy vấn và kiểm tra quyền ở lớp nghiệp vụ. Không lấy `agencyId` do client tùy ý gửi làm bằng chứng truy cập. Với tài nguyên không được phép xem, trả lỗi phù hợp mà không tiết lộ dữ liệu của bên khác.

## 10. Checklist trước khi công bố một API

- Đã nêu rõ **ai là consumer**, ai sở hữu API và phạm vi được cấp phép chưa?
- Contract có mô tả **request, response, ngữ nghĩa, schema và lỗi** dễ hiểu chưa?
- Có kiểm tra **danh tính, quyền thao tác và quyền trên từng tài nguyên**, kể cả giữa các tenant, chưa?
- Có chủ động loại bỏ **trường không cần thiết hoặc nhạy cảm** khỏi response và log chưa?
- Đã định nghĩa **timeout, retry, idempotency, quota và hành vi khi lỗi mạng** chưa?
- Đã chọn **tài liệu, onboarding, sandbox, hỗ trợ và kênh thông báo** phù hợp với nhóm consumer chưa?
- Đã có cách **quản lý phiên bản, kiểm thử hợp đồng và thông báo ngừng hỗ trợ** chưa?
- Đã theo dõi **tỷ lệ lỗi, độ trễ, mức sử dụng theo consumer và truy cập bất thường** chưa?

## Tổng kết

**API nội bộ** hướng đến consumer trong cùng tổ chức; **API đối tác** phục vụ các tổ chức bên ngoài được lựa chọn và cấp quyền; **API công khai** công bố hợp đồng cho cộng đồng developer rộng hơn. Đây là cách phân loại theo **đối tượng tiêu thụ hợp đồng**, không phải theo HTTP/REST, địa chỉ mạng hoặc việc endpoint có yêu cầu token hay không.

Khi thiết kế API như hợp đồng giao tiếp giữa các hệ thống, cần chọn phạm vi công bố từ **nhu cầu tích hợp, chủ sở hữu dữ liệu và ranh giới tin cậy**. Từ đó xác định mức tài liệu, cơ chế xác thực và phân quyền, hành vi lỗi, giới hạn lưu lượng, khả năng tương thích và kế hoạch vận hành. Ba nhóm API có thể tái sử dụng cùng logic nghiệp vụ, nhưng luôn phải bảo vệ đúng những quyền và dữ liệu đã cam kết cho từng nhóm.
