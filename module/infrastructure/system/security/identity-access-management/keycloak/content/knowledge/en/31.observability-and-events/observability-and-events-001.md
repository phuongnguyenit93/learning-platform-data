# User events và admin events

## Mục tiêu và phạm vi

Khi một người dùng báo không đăng nhập được, bạn cần biết luồng nào thất bại, ở realm/client nào và lỗi được Keycloak ghi nhận là gì. Khi quyền hoặc cấu hình đổi ngoài ý định, bạn lại cần biết ai đã thực hiện thao tác quản trị, tác động tới tài nguyên nào và bằng chứng còn nằm ở đâu. Hai câu hỏi này dẫn tới hai nhóm sự kiện: **user events** và **admin events**.

Sự kiện là nguồn quan sát quan trọng của nền tảng danh tính, nhưng chỉ có ích khi được thu thập đúng phạm vi, đọc đúng ngữ nghĩa và bảo vệ phù hợp. Một màn hình không có event chưa chứng minh không có hoạt động; một event lỗi cũng chưa đủ kết luận đang có tấn công.

Sau bài này, bạn có thể:

- Phân biệt user events và admin events theo loại hoạt động, thay vì chỉ theo người thực hiện.
- Đọc ngữ cảnh realm, client, user, actor, tài nguyên và kết quả.
- Phân biệt phát sinh event, lưu event và chuyển event ra listener/log/SIEM.
- Cấu hình và kiểm chứng việc thu thập theo realm.
- Truy vấn phục vụ điều tra mà không nhầm actor với đối tượng bị tác động.
- Đặt giới hạn lưu giữ, quyền truy cập và xử lý dữ liệu nhạy cảm.

Nội dung mở đầu chương **Quan sát và sự kiện**, áp dụng cho Keycloak như nền tảng danh tính tập trung với người dùng, role, group, OIDC/SAML, MFA, federation và nhiều tenant. Ví dụ độc lập ngôn ngữ/framework ứng dụng, không phụ thuộc Java hay Spring.

## 1. Phân biệt hai nhóm sự kiện

### 1.1. User events: hoạt động trên đường danh tính

User events mô tả những hoạt động trong các luồng danh tính/giao thức, chẳng hạn đăng nhập, đăng ký, logout, đổi credential, liên kết IdP hoặc xử lý token. Chúng không chỉ là các lần người dùng bấm nút trên giao diện.

Ví dụ các tên kỹ thuật có trong danh mục sự kiện của release được đối chiếu gồm `LOGIN`, `LOGIN_ERROR`, `CODE_TO_TOKEN`, `REFRESH_TOKEN`, `REGISTER`, `UPDATE_CREDENTIAL` và những loại lỗi liên quan. Danh mục cụ thể phải theo release; xem [Keycloak EventType](https://www.keycloak.org/docs-api/latest/javadocs/org/keycloak/events/EventType.html).

Một client làm tác vụ theo giao thức cũng có thể tạo sự kiện thuộc nhóm này. Không nên suy tên “user events” có nghĩa mọi bản ghi đều có một người dùng cuối đã xác định hoặc đều là thao tác tương tác trình duyệt.

### 1.2. Admin events: thao tác quản trị tài nguyên

Admin events giúp theo dõi các thao tác quản trị, ví dụ tạo client, sửa user, thay cấu hình realm hoặc thay ánh xạ quyền. Admin Console gọi giao diện quản trị phía server; automation hoặc công cụ quản trị cũng có thể thực hiện các thao tác tương tự qua API.

Các loại operation được mô hình hóa gồm `CREATE`, `UPDATE`, `DELETE` và `ACTION`; xem [Keycloak OperationType](https://www.keycloak.org/docs-api/latest/javadocs/org/keycloak/events/admin/OperationType.html). Phải đọc thêm loại tài nguyên và đường tài nguyên để hiểu thao tác cụ thể.

Không đồng nhất admin event với “một người quản trị con người”. Actor có thể là tài khoản dịch vụ hoặc một principal được dùng bởi automation. Việc đăng nhập Admin Console và việc sửa tài nguyên sau khi đăng nhập là các hoạt động khác nhau.

### 1.3. Bảng so sánh

| Tiêu chí | User events | Admin events |
|---|---|---|
| Câu hỏi chính | Luồng danh tính/giao thức nào đã xảy ra? | Ai thực hiện thao tác quản trị tài nguyên nào? |
| Trường phân loại thường dùng | Event type và error | Operation type, resource type/path và error |
| Ngữ cảnh quan trọng | Realm, client, user/session khi có | Realm đích, auth details của actor, tài nguyên đích |
| Tình huống điều tra | Login lỗi, token/refresh lỗi, credential hoặc liên kết thay đổi | Client bị sửa, quyền quản trị thay đổi, tài khoản bị tác động |
| Điểm dễ nhầm | Một luồng có thể tạo nhiều loại event | Actor không phải user bị sửa trong resource path |
| Giới hạn chung | Chỉ biết những gì được phát sinh và thu thập | Không mặc định là ảnh chụp trước/sau của mọi tài nguyên |

Chọn nguồn theo hành động cần chứng minh. Một quản trị viên tự đổi credential có thể đi qua luồng tài khoản; một automation sửa user có thể tạo admin event. Vai trò của người đó không tự quyết định nhóm sự kiện.

## 2. Event được phát sinh chưa có nghĩa đã được giữ lại

### 2.1. Ba lớp cần kiểm chứng riêng

```mermaid
flowchart LR
    A[Hoạt động được Keycloak xử lý] --> E[Event được phát sinh]
    E --> S[Lưu theo cấu hình event store]
    E --> L[Listener xử lý theo cấu hình]
    S --> Q[Console hoặc API truy vấn]
    L --> C[Log hoặc đầu ra tích hợp]
    C --> I[Collector và kho tập trung]
```

Sơ đồ diễn đạt các vai trò, không phải cam kết thứ tự transaction hay bảo đảm giao nhận của mọi provider.

Cần kiểm tra riêng:

1. Hành động có tạo loại event mong đợi trong release/flow này không?
2. Cấu hình có lưu loại đó để truy vấn lại không?
3. Listener/đường chuyển tiếp có xử lý và đưa bản ghi tới đích không?

Một bản ghi đã xuất hiện ở log chưa chứng minh nằm trong database event store. Ngược lại, tìm thấy trong Admin Console chưa chứng minh SIEM đã nhận được.

### 2.2. Không có bản ghi có nhiều nguyên nhân

Các khả năng gồm:

- Hành động chưa tới Keycloak, bị proxy hoặc hệ thống ngoài từ chối trước đó.
- Đang xem sai realm, thời gian hoặc loại event.
- Loại event không nằm trong tập được lưu.
- Chưa bật lưu, hoặc bật sau khi sự việc đã xảy ra.
- Bản ghi đã hết thời hạn, bị xóa hoặc chưa được chuyển tiếp thành công.
- Listener, mức log, parser hoặc pipeline không bao phủ đường đang điều tra.

Vì vậy, câu trả lời chính xác thường là “chưa tìm thấy trong nguồn đã kiểm tra”, kèm phạm vi và giới hạn, thay vì “hoạt động đó không xảy ra”.

### 2.3. Sự kiện, log kỹ thuật và metrics bổ sung cho nhau

| Nguồn | Điều nó giúp trả lời |
|---|---|
| User/admin events | Hoạt động danh tính hoặc quản trị cùng ngữ cảnh |
| Log server | Lỗi runtime, cấu hình, dependency hoặc thông tin chẩn đoán |
| HTTP access log/proxy log | Request đi tới đâu, trạng thái giao tiếp và đường truyền |
| Metrics | Tần suất, xu hướng, độ trễ hoặc tình trạng tổng hợp |
| Audit ứng dụng/IdP/LDAP | Điều đã xảy ra ở hệ thống bên ngoài Keycloak |

Ví dụ, `LOGIN_ERROR` giúp xác định nhóm lỗi, còn log dependency có thể giải thích kết nối LDAP bị lỗi. Metrics cho thấy lỗi tăng trên nhiều client; proxy log có thể cho thấy một phần request thậm chí chưa tới Keycloak.

Không bật log chi tiết cho mọi thứ như một cách thay thế thiết kế audit. Cần giữ đúng nguồn cho đúng mục tiêu và giới hạn dữ liệu nhạy cảm.

## 3. Đọc một user event

### 3.1. Những trường cần nhận diện

Mô hình [EventRepresentation](https://www.keycloak.org/docs-api/latest/javadocs/org/keycloak/representations/idm/EventRepresentation.html) có các trường như `id`, `time`, `type`, `realmId`, `clientId`, `userId`, `sessionId`, `ipAddress`, `error` và `details`. Trường có mặt và nội dung thực tế phụ thuộc event/release/nguồn xuất.

| Nhóm trường | Cách dùng khi điều tra |
|---|---|
| `time` | Xác định thời điểm theo định dạng nguồn, chuẩn hóa timezone khi đối chiếu |
| `type`, `error` | Phân biệt loại hoạt động và mã lỗi được ghi nhận |
| `realmId` | Giới hạn phạm vi danh tính; phân biệt ID với tên hiển thị |
| `clientId` | Tìm ứng dụng/giao thức liên quan, đối chiếu ý nghĩa định danh của nguồn |
| `userId`, `sessionId` | Liên kết hoạt động khi dữ liệu có mặt |
| `ipAddress` | Ngữ cảnh kết nối đã được hệ thống nhận diện |
| `details` | Thông tin bổ sung theo loại event, cần parser chịu được trường thiếu/mới |

Không ép mọi event phải có user ID hoặc session ID. Một lần thất bại trước khi xác định được tài khoản có thể thiếu định danh mà một lần login thành công có.

### 3.2. Ví dụ minh họa

JSON sau là mẫu đã đơn giản hóa với dữ liệu giả, không phải schema bắt buộc cho mọi event:

```json
{
  "id": "event-user-example-01",
  "time": 1795996800000,
  "type": "LOGIN_ERROR",
  "realmId": "realm-sales-example",
  "clientId": "learning-portal",
  "ipAddress": "192.0.2.24",
  "error": "invalid_user_credentials",
  "details": {
    "auth_method": "openid-connect",
    "auth_type": "code"
  }
}
```

Từ ví dụ, có thể nói Keycloak đã ghi một lỗi login cho client/ngữ cảnh được nêu. Chưa thể khẳng định:

- Tài khoản cụ thể nào đã bị chiếm quyền.
- Người gửi là ai chỉ từ địa chỉ IP.
- Một lần thử duy nhất là hành vi tấn công.
- API ứng dụng sau đó đã cho phép hay từ chối một thao tác nghiệp vụ.

Mã lỗi cần được đọc cùng event type, flow và các nguồn liên quan. Không biến một chuỗi trong `details` thành bằng chứng đã được xác thực về danh tính người gửi.

### 3.3. Một phiên không tương đương một event

Một luồng OIDC có thể gồm đăng nhập, đổi authorization code lấy token, refresh và logout. Flow broker/MFA có thêm các bước tùy cấu hình. Không dùng tổng số event làm tổng số người dùng hoặc số phiên mà không định nghĩa phép đếm.

Tương tự, một login thành công không tự chứng minh mọi yêu cầu phân quyền tại API đã thành công. Sự kiện trên đường xác thực và audit nghiệp vụ ở ứng dụng có phạm vi khác nhau.

## 4. Đọc một admin event: actor và target

### 4.1. Tách hai phía của thao tác

Mô hình [AdminEventRepresentation](https://www.keycloak.org/docs-api/latest/javadocs/org/keycloak/representations/idm/AdminEventRepresentation.html) bao gồm thời gian, realm, `authDetails`, loại thao tác, loại/đường tài nguyên, representation và lỗi khi có.

Hai câu hỏi cần giữ riêng:

```text
Actor: ai hoặc principal nào đã xác thực để thực hiện thao tác?
Target: tài nguyên nào trong realm nào bị tác động?
```

`authDetails.userId` không phải mặc định user đang bị sửa. `resourcePath` có thể chỉ tài nguyên đích, bao gồm định danh không phải tên hiển thị. Ngữ cảnh realm của actor cũng cần được phân biệt với realm đích, nhất là khi có quản trị từ một realm khác.

### 4.2. Ví dụ minh họa

```json
{
  "id": "event-admin-example-01",
  "time": 1795996860000,
  "realmId": "realm-sales-example",
  "authDetails": {
    "realmId": "realm-admin-example",
    "clientId": "admin-client-reference",
    "userId": "principal-automation-example",
    "ipAddress": "192.0.2.80"
  },
  "operationType": "UPDATE",
  "resourceType": "USER",
  "resourcePath": "users/user-target-example"
}
```

Đây là dữ liệu giả để minh họa cấu trúc. Actor là principal được ghi trong auth details; user ở cuối resource path là đối tượng bị tác động. Muốn biết những định danh đó tương ứng tài khoản hoặc client nào, cần tra đúng realm/nguồn thẩm quyền và thời điểm liên quan.

Bản ghi không có representation không nói rõ mọi thuộc tính đã đổi. Nếu đang điều tra việc cấp role, cần xem đúng resource path/type và thao tác liên quan, không chỉ một event `UPDATE` trên user rồi suy toàn bộ thay đổi quyền.

### 4.3. Một thao tác giao diện có thể tạo nhiều lời gọi

Admin Console có thể gọi nhiều endpoint để hoàn thành một tác vụ. Automation cũng có thể retry hoặc thực hiện nhiều bước. Vì vậy, đếm một nhóm admin events không tự cho ra số lần con người bấm nút.

Cũng không mặc định admin events là access log của mọi request GET hoặc của mọi thao tác bị chặn trước khi tới lớp audit. Kiểm chứng những endpoint/thao tác quan trọng trong release đang dùng nếu yêu cầu điều tra cần mức bao phủ đó.

Nếu một tài khoản dùng chung cho nhiều operator, audit chỉ ghi principal đó sẽ khó quy trách nhiệm đến từng người. Thiết kế danh tính cá nhân và tài khoản dịch vụ rõ chủ sở hữu giúp bằng chứng có ý nghĩa hơn.

## 5. Bật lưu sự kiện theo realm

### 5.1. Cấu hình user events

Trong giao diện của release được đối chiếu, vào **Realm settings → Events → User events settings**, bật **Save events**, chọn loại cần lưu và đặt **Expiration**. Sau đó xem/lọc ở trang **Events**. Cấu hình admin events nằm trong tab riêng và cần được bật riêng; xem [Server Administration Guide: Auditing](https://www.keycloak.org/docs/latest/server_admin/index.html#configuring-auditing-to-track-events).

Tên/vị trí giao diện có thể đổi theo release. Mục tiêu là xác nhận ba giá trị: có lưu không, lưu loại gì và giữ bao lâu.

Chọn tập event từ yêu cầu quan sát:

| Nhu cầu | Nhóm hoạt động cần kiểm chứng |
|---|---|
| Điều tra login | Thành công/lỗi login và bối cảnh client/flow |
| Vận hành token | Đổi code, refresh và lỗi liên quan nếu cần |
| An ninh tài khoản | Credential, recovery và liên kết danh tính |
| Federation | Các bước broker/federation thực sự dùng |
| Tác vụ giao thức đặc thù | Những loại event của tính năng đang bật |

Tập loại được lưu cần đủ cho câu hỏi đã cam kết, đồng thời có ước lượng volume. Chỉ lưu lỗi sẽ thiếu ngữ cảnh thành công trước/sau một chuỗi thất bại.

### 5.2. Cấu hình admin events và representation

Bật lưu admin events giúp giữ metadata thao tác quản trị. Tùy chọn **Include representation** thêm tài liệu JSON liên quan lời gọi quản trị theo cơ chế được hỗ trợ; nó có thể làm tăng đáng kể dữ liệu lưu. Xem phần [Auditing admin events](https://www.keycloak.org/docs/latest/server_admin/index.html#_auditing_admin_events).

Quyết định bật representation cần xét nhu cầu điều tra, độ nhạy cảm, giới hạn kích thước và retention. Không mặc định mọi trường đều đã che bí mật, đặc biệt khi có dữ liệu tùy chỉnh hoặc thành phần mở rộng.

Representation cũng không phải nhật ký diff trước/sau hoàn chỉnh. Nó có thể phản ánh payload hoặc biểu diễn liên quan thao tác; muốn tái dựng lịch sử cấu hình phải hiểu endpoint và kết hợp nguồn phiên bản cấu hình phù hợp.

### 5.3. Kiểm tra từng realm cần bao phủ

Với nhiều realm, cấu hình một realm không chứng minh toàn bộ nền tảng đã được audit như nhau. Cần inventory realm, chủ sở hữu, tập sự kiện và retention.

Nếu nhiều tenant chung một realm, quyền nhìn dữ liệu audit cần phản ánh ranh giới tenant. Một bộ lọc trên dashboard không thay kiểm soát truy cập ở API/kho dữ liệu. Không trao quyền đọc toàn realm chỉ vì người nhận chỉ được hướng dẫn nhập bộ lọc tenant của họ.

### 5.4. Không có khả năng ghi lại quá khứ bằng cách bật muộn

Bật Save events sau sự cố không tự tạo bản ghi cho những sự kiện trước đó chưa được lưu. Có thể còn bằng chứng ở log, IdP, proxy hoặc ứng dụng, nhưng đó là các nguồn cần tìm riêng.

Sau thay cấu hình, tạo hoạt động thử và kiểm chứng từ đầu tới cuối. Đừng đợi sự cố thật mới phát hiện tập saved types thiếu loại cần điều tra.

## 6. Listener và đường log cần cấu hình riêng

### 6.1. Save events không đồng nghĩa bật mọi đầu ra

Listener nhận sự kiện để thực hiện hành động theo cấu hình. Đường log còn chịu mức log của listener, category và handler. Tài liệu [Configuring logging](https://www.keycloak.org/server/logging) mô tả việc cấu hình các mức và đầu ra này.

Vì thế, khi muốn quan sát login thành công trong log, cần xác minh listener tương ứng và các mức lọc liên quan. Chỉ bật lưu database hoặc chỉ tăng root log level không chứng minh mọi bản ghi cần thiết sẽ tới collector.

Không dùng việc thay một log level làm bằng chứng rằng audit database cũng đã thay đổi.

### 6.2. Một chuỗi giao nhận cần được đo

Đối với pipeline tập trung, cần biết:

```text
Nguồn phát và cách nhận diện instance/realm
Đường chuyển tiếp và định dạng
Mốc event time và ingest time
Xử lý lỗi, retry và dữ liệu trùng nếu có
Hành vi khi đích không khả dụng
Giới hạn buffer/retention trên từng chặng
Quyền và mã hóa trên đường truyền/kho đích
```

Không tự gán bảo đảm exactly-once cho mọi listener hoặc cho việc scrape log. Mức tin cậy phải dựa trên cơ chế triển khai thực tế và phép thử lỗi.

Nếu cùng thu một event từ database API và log, cần tránh tính đôi. Dùng event ID khi nguồn có và phù hợp, kèm định danh môi trường/nguồn; chỉ ghép timestamp với user ID có thể gộp nhầm những hoạt động hợp lệ khác nhau.

### 6.3. Theo dõi cả sức khỏe pipeline

Một dashboard không có event có thể đang thiếu dữ liệu. Theo dõi độ trễ nhận, lỗi parser, backlog, tình trạng collector và những thay đổi cấu hình thu thập.

Có thể dùng một hoạt động kiểm chứng định kỳ phù hợp để biết nguồn đến kho vẫn thông. Đây là kiểm tra đường quan sát; không được tạo account/token thật rồi bỏ quên hoặc gửi thông báo ngoài ý định chỉ để tạo traffic.

## 7. Truy vấn bằng Console hoặc Admin REST API

### 7.1. Lọc nhỏ trước, mở rộng khi cần

Bắt đầu với realm, cửa sổ thời gian, loại event và định danh đã biết. Giữ múi giờ nhất quán giữa người điều tra, server và SIEM.

Admin REST API cung cấp các endpoint truy vấn user/admin events với bộ lọc và phân trang; tham chiếu [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html). Ví dụ đọc, dùng dữ liệu giả:

```http
GET /admin/realms/sales-example/events?type=LOGIN_ERROR&first=0&max=100
Authorization: Bearer <token-co-quyen-phu-hop>
```

```http
GET /admin/realms/sales-example/admin-events?operationTypes=UPDATE&first=0&max=100
Authorization: Bearer <token-co-quyen-phu-hop>
```

Đường dẫn dùng tên realm theo API, còn dữ liệu event có thể chứa realm ID. Xác minh tham số thời gian, cách encode tên và ý nghĩa định danh bộ lọc theo phiên bản API đang dùng. Không chép access token thật vào báo cáo hoặc lịch sử chia sẻ.

### 7.2. Phân trang không phải bảo đảm đã xuất đủ

Nếu nguồn vẫn có event mới trong lúc truy vấn bằng offset, dữ liệu có thể dịch chuyển giữa các trang tùy thứ tự và cửa sổ. Một trang đầy 100 dòng không chứng minh chỉ có 100 event.

Khi xây collector, cần chiến lược đọc lại cửa sổ phù hợp, kiểm soát trùng và phát hiện khoảng thiếu theo khả năng API. Thử các trường hợp burst, hết hạn và lỗi đọc. Không hứa không mất event chỉ vì đã dùng `first` và `max`.

Với điều tra một sự cố, ghi cả điều kiện truy vấn và thời điểm trích xuất. Nhờ vậy người khác có thể hiểu phần nào đã được kiểm tra và phần nào chưa.

### 7.3. Bộ lọc actor khác bộ lọc target

Khi hỏi “automation nào sửa user U”, cần tìm theo target/resource path rồi đọc actor. Nếu chỉ tìm auth user bằng U, bạn đang hỏi về hành động do U thực hiện, có thể bỏ sót chính thao tác đã sửa U.

Tương tự, hoạt động quản trị từ một realm khác cần được đối chiếu ngữ cảnh auth và realm đích. Đừng chỉ tìm trong nguồn login của realm đích rồi kết luận actor chưa xác thực.

## 8. Dùng sự kiện để phát hiện vấn đề có căn cứ

### 8.1. Login lỗi tăng không có một nguyên nhân duy nhất

Các khả năng gồm người dùng nhập sai, client cấu hình sai, thay đổi flow, credential ngoài hết hạn, IdP/LDAP gặp sự cố hoặc hoạt động tự động đáng ngờ.

Phân tích theo realm, client, loại lỗi, khoảng thời gian và các nguồn hạ tầng liên quan. Một IP có thể là proxy/NAT chung; nhiều IP cũng có thể cùng thuộc một chiến dịch. Không dùng duy nhất IP để gán trách nhiệm cho một con người.

Khi Keycloak ở sau proxy, độ tin cậy của IP còn phụ thuộc cấu hình nhận diện và nguồn header. Tài liệu [Configuring a reverse proxy](https://www.keycloak.org/server/reverseproxy) nêu các điều kiện tin cậy cần xét. Không chấp nhận header do client tự gửi như bằng chứng nguồn đáng tin nếu đường triển khai không bảo đảm điều đó.

### 8.2. Định nghĩa đúng phép đếm

Một tỷ lệ minh họa:

```text
Tỷ lệ LOGIN_ERROR quan sát được
= Số event LOGIN_ERROR
  / (Số event LOGIN + Số event LOGIN_ERROR)
```

Đây chỉ là tỷ lệ trên hai loại event được thu thập trong cùng phạm vi, không mặc định là tỷ lệ mọi lần xác thực thật hoặc mọi người dùng bị ảnh hưởng. Nếu thiếu một loại, đổi tập lưu hoặc thay parser, phép so sánh trước/sau có thể sai.

Đặt ngưỡng dựa trên baseline, lưu lượng và độ quan trọng của client. Một client ít traffic có thể có tỷ lệ lỗi cao chỉ từ vài sự kiện; một client lớn có thể có nhiều lỗi nhưng tỷ lệ thấp.

### 8.3. Những thay đổi quản trị đáng chú ý

Tùy mô hình vận hành, có thể ưu tiên quan sát:

- Thay đổi quyền quản trị, role/group hoặc policy quan trọng.
- Sửa client, redirect URI, mapper hoặc trust của IdP.
- Thay flow MFA hoặc cấu hình xác thực.
- Tác động tới nhiều tài khoản trong thời gian ngắn.
- Thay đổi cấu hình thu thập hoặc xóa dữ liệu audit.

Danh sách này là mục tiêu phân tích. Cần map sang operation/resource/event thực tế của release và thử tạo tình huống đại diện. Không bịa một tên event cho mỗi hành vi nghiệp vụ rồi giả định Keycloak tự phát sinh đúng tên đó.

## 9. Bảo vệ dữ liệu sự kiện và bằng chứng

### 9.1. Metadata vẫn có thể nhạy cảm

Event có thể chứa username, user ID, địa chỉ IP, client, đường tài nguyên, chi tiết giao thức hoặc dữ liệu representation. Định danh giả danh vẫn có thể giúp liên kết hoạt động cá nhân; không coi mọi metadata là dữ liệu công khai.

Chỉ lưu các trường cần cho mục tiêu đã xác định. Khi chuẩn hóa ra kho tập trung, áp dụng lọc/giảm dữ liệu phù hợp và bảo vệ bản raw nếu thực sự cần giữ.

Không lưu password, OTP, authorization code, access/refresh token hoặc private key vào bảng phân tích. Những thành phần tùy chỉnh và parser mới cần được kiểm tra để không đưa bí mật vào `details` hay representation.

### 9.2. Tách quyền xem, cấu hình và xóa

Người cần điều tra không nhất thiết cần quyền đổi tập thu thập hoặc xóa lịch sử. Thiết kế quyền tối thiểu theo cơ chế của release và kho dữ liệu.

Các chức năng Clear user events/Clear admin events là thao tác xóa, không phải refresh giao diện. Trên môi trường thật, phải theo chính sách lưu giữ và quyền được giao, đồng thời có nguồn bằng chứng phù hợp cho thay đổi nhạy cảm.

Một bảng event trong cùng hệ thống quản trị không tự trở thành kho chống sửa/xóa. Nếu yêu cầu bằng chứng đòi tính độc lập, cần kiến trúc và quyền ở kho ngoài phù hợp, rồi kiểm chứng đường chuyển tiếp.

### 9.3. Retention là quyết định vận hành và dữ liệu

Retention phải đủ cho các cửa sổ điều tra đã cam kết và phù hợp chính sách tổ chức. Đồng thời cần tính volume, tăng trưởng, chi phí index/query và khả năng dọn dữ liệu của nguồn.

Database event store, log file và SIEM có thể có retention khác nhau. Ghi rõ nguồn nào được dùng khi sự cố đã quá thời gian giữ ở Keycloak.

Không giữ vô hạn mọi representation chỉ vì có thể. Cũng không xóa sớm ở nguồn trước khi biết đích tập trung đã nhận đủ theo mục tiêu đã đặt.

## 10. Ví dụ điều tra nối user events với admin events

Lúc 09:10, một tenant báo nhiều người không đăng nhập được vào portal. Trước đó 09:00 có đợt automation cập nhật cấu hình client.

Quy trình phân tích:

1. Xác định realm/client, cửa sổ thời gian và flow bị ảnh hưởng.
2. Tìm user events lỗi trước/sau 09:00; nhóm theo type/error, tránh công bố dữ liệu cá nhân ngoài phạm vi.
3. Kiểm tra các client khác để biết lỗi riêng portal hay rộng hơn.
4. Tìm admin events liên quan client/flow trong cửa sổ đó.
5. Đọc auth details để xác định principal automation; đọc target để xác định tài nguyên bị sửa.
6. Đối chiếu revision cấu hình/payload được phép xem, log dependency và báo cáo triển khai.
7. Kiểm chứng giả thuyết bằng một luồng thử phù hợp; chưa kết luận nhân quả chỉ vì thời gian gần nhau.
8. Sau sửa, xác minh login hợp lệ thành công và request sai vẫn bị từ chối.

Nếu admin event không có representation, vẫn có thể có metadata chỉ ra actor và tài nguyên. Muốn biết giá trị trước/sau cần nguồn cấu hình hoặc bằng chứng bổ sung. Không tự suy một payload đầy đủ từ một event `UPDATE`.

Một báo cáo tốt tách rõ: điều đã quan sát, giả thuyết, bằng chứng xác nhận và những khoảng dữ liệu còn thiếu.

## 11. Bài thực hành kiểm chứng thu thập

Dùng realm và tài khoản thử được chuẩn bị trong môi trường phù hợp. Không dùng tài khoản production hoặc tạo hành động có tác động ngoài ý định.

### 11.1. Chuẩn bị

- Ghi release, realm và cấu hình lưu/listener hiện tại.
- Chọn tập user events cần thử và retention phù hợp môi trường.
- Bật admin events; quyết định representation theo độ nhạy cảm của bài thử.
- Xác định người có quyền xem và đường tới log/kho tập trung nếu có.
- Ghi timestamp và múi giờ làm mốc đối chiếu.

### 11.2. Tạo các tình huống nhỏ

| Tình huống | Điều cần quan sát |
|---|---|
| Login thành công/lỗi bằng tài khoản thử | Type, client, user khi có và error phù hợp |
| Refresh/logout theo luồng hỗ trợ | Sự kiện tương ứng nếu đã chọn và được phát sinh |
| Một thao tác quản trị vô hại trên đối tượng thử | Operation, resource và actor/target tách đúng |
| Automation thực hiện thao tác thử | Principal dịch vụ được nhận diện đúng |
| Người không có quyền xem audit thử truy cập | Bị từ chối theo policy |
| Chuyển tiếp tới kho tập trung nếu có | Nhận đúng, có thời gian/nguồn và kiểm soát trùng |

Không đòi mọi tình huống tạo đúng một event. Ghi kết quả thực tế, số bản ghi và giới hạn quan sát.

### 11.3. Tiêu chí hoàn thành

Bài thực hành đạt khi xác nhận được:

1. Loại event mong đợi được phát sinh và được lưu/đưa tới nguồn cần dùng.
2. Truy vấn đúng realm và thời gian trả về hoạt động thử.
3. Actor và target được đọc chính xác.
4. Không có secret trong dữ liệu được chia sẻ.
5. Quyền không phù hợp không đọc được audit ngoài phạm vi.
6. Retention và các điểm thiếu dữ liệu đã được ghi rõ.

Đối với hệ thống đang vận hành, tiếp tục kiểm tra lại sau thay release, flow, listener, parser hoặc kiến trúc thu thập. Một cấu hình audit tồn tại không tự chứng minh bằng chứng vẫn đi được từ hoạt động danh tính đến nơi người điều tra có thể sử dụng.