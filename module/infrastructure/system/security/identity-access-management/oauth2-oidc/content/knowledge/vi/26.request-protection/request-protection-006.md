# Rich Authorization Requests và quyền có cấu trúc

OAuth 2.0 thường dùng scope để mô tả phạm vi truy cập mà client yêu cầu. Scope phù hợp với các quyền tương đối tổng quát như đọc hồ sơ hoặc xem danh sách đơn hàng. Tuy nhiên, nhiều nghiệp vụ cần quyền chi tiết hơn: truy cập một tài khoản cụ thể, thực hiện một hành động trên một nhóm tài nguyên, chỉ đọc một loại dữ liệu, hoặc tạo giao dịch trong một giới hạn xác định.

**Rich Authorization Requests (RAR)** là phần mở rộng OAuth 2.0 được định nghĩa trong RFC 9396. RAR cho phép client mô tả yêu cầu cấp quyền bằng dữ liệu JSON có cấu trúc thông qua tham số authorization_details. Authorization server có thể dùng thông tin này để đánh giá chính sách, hiển thị consent phù hợp và xác định phạm vi quyền được cấp.

Quyền có cấu trúc giúp diễn đạt ý định của client rõ hơn scope đơn giản, nhưng bản thân một JSON request không cấp quyền. Authorization server vẫn phải quyết định quyền dựa trên người dùng, client, tài nguyên, chính sách và sự đồng ý cần thiết. Resource server cũng phải kiểm tra quyền đã được cấp trước khi thực hiện hành động.

Trong module OAuth 2.0 và OpenID Connect (OIDC), RAR bổ sung cách diễn đạt ủy quyền chi tiết cho các ứng dụng web, mobile và dịch vụ. Bài học tập trung vào mô hình dữ liệu, luồng yêu cầu và cấp quyền, cách kiểm tra quyền ở API, cũng như các lỗi có thể dẫn tới cấp quyền vượt phạm vi.

Sau bài học, người học có thể:

- Giải thích vấn đề của scope tổng quát và vai trò của RAR.
- Mô tả cấu trúc authorization_details và ý nghĩa của trường type.
- Thiết kế quyền có cấu trúc theo tài nguyên, hành động, dữ liệu và giới hạn nghiệp vụ.
- Phân biệt quyền client yêu cầu với quyền authorization server thực sự cấp.
- Mô tả cách consent và resource server sử dụng quyền có cấu trúc.
- Kiểm tra token hoặc introspection result để áp dụng quyền theo nguyên tắc từ chối mặc định.
- Nhận diện các lỗi về schema, audience, tenant, giới hạn giao dịch và cách diễn giải JSON.

## 1. Vì sao scope đơn giản chưa đủ?

Scope là một chuỗi hoặc tập chuỗi biểu diễn phạm vi quyền. Ví dụ:

- profile:read: đọc hồ sơ.
- orders:read: đọc đơn hàng.
- orders:write: tạo hoặc cập nhật đơn hàng.
- payments:create: khởi tạo thanh toán.

Scope hữu ích vì dễ yêu cầu, cấp và kiểm tra. Nhưng khi nghiệp vụ có nhiều loại tài nguyên và điều kiện, số lượng scope có thể tăng nhanh hoặc scope trở nên quá rộng.

Giả sử một ứng dụng tài chính cần truy cập dữ liệu tài khoản của người dùng. Quyền thực tế có thể cần diễn đạt:

- Chỉ tài khoản account-4821.
- Chỉ được đọc số dư và giao dịch.
- Không được tạo lệnh chuyển tiền.
- Chỉ được truy cập dữ liệu trong một khoảng thời gian hoặc một phạm vi nhất định.

Nếu chỉ dùng scope accounts:read, API vẫn cần một cách khác để biết tài khoản nào và loại dữ liệu nào được phép. Nếu tạo scope cho từng tổ hợp như account-4821:balance:read, account-4821:transactions:read, số lượng scope sẽ khó quản lý và khó mở rộng.

RAR cho phép mô tả các điều kiện đó dưới dạng dữ liệu có cấu trúc. Thay vì mã hóa mọi tổ hợp vào tên scope, client gửi một hoặc nhiều đối tượng authorization details có loại và trường dữ liệu được định nghĩa theo hợp đồng giữa client, authorization server và resource server.

### 1.1. Scope và RAR bổ sung cho nhau

| Tiêu chí | Scope | Rich authorization details |
|---|---|---|
| Cách biểu diễn | Chuỗi hoặc tập chuỗi | Mảng đối tượng JSON |
| Phạm vi điển hình | Quyền tổng quát ở API hoặc nhóm chức năng | Quyền chi tiết theo tài nguyên, hành động, dữ liệu và điều kiện |
| Ví dụ | accounts:read | Đọc số dư và giao dịch của một số tài khoản được chỉ định |
| Khả năng mở rộng | Có thể phát sinh nhiều scope khi quyền có nhiều chiều | Có thể thêm trường theo schema của từng loại quyền |
| Kiểm tra | So khớp scope được cấp | Phân tích và áp dụng từng trường theo schema và chính sách |
| Vai trò | Thường là điều kiện cấp quyền ở mức chức năng | Diễn đạt ngữ cảnh và giới hạn quyền chi tiết |

RAR không yêu cầu loại bỏ scope. Một hệ thống có thể dùng scope để giới hạn API hoặc chức năng ở mức tổng quát, đồng thời dùng authorization details để xác định chính xác tài nguyên và điều kiện được phép. Cách kết hợp phải được định nghĩa rõ trong hợp đồng của hệ thống.

Không được suy luận rằng có scope tổng quát thì mọi quyền chi tiết đều được cấp. Ví dụ, payments:create không tự động cho phép tạo thanh toán với mọi người thụ hưởng, mọi tài khoản hoặc mọi số tiền.

## 2. Cấu trúc authorization_details

RAR sử dụng tham số authorization_details trong authorization request. Giá trị của tham số là một mảng JSON gồm một hoặc nhiều đối tượng mô tả các quyền mà client muốn yêu cầu.

Mỗi đối tượng phải có trường type là chuỗi. Trường type xác định loại quyền và schema tương ứng. Các trường còn lại phụ thuộc vào loại đó và thỏa thuận giữa các thành phần trong hệ thống.

Ví dụ minh họa cho ứng dụng quản lý tài khoản:

~~~json
{
  "response_type": "code",
  "client_id": "mobile-banking-client",
  "redirect_uri": "https://app.example.com/oauth/callback",
  "scope": "openid",
  "state": "transaction-state",
  "code_challenge": "challenge-value",
  "code_challenge_method": "S256",
  "authorization_details": [
    {
      "type": "account_access",
      "resource_ids": ["account-4821", "account-9130"],
      "actions": ["read_balance", "read_transactions"],
      "data_types": ["balance", "transaction"],
      "constraints": {
        "transaction_period_days": 30
      }
    }
  ]
}
~~~

Trong ví dụ, account_access là một giá trị type do hệ thống giả định định nghĩa. Các trường resource_ids, actions, data_types và constraints cũng thuộc schema riêng của loại quyền này. Chúng không tự trở thành trường chuẩn dùng chung chỉ vì xuất hiện trong JSON. Authorization server và resource server phải hiểu cùng một schema, cách xác thực giá trị và ý nghĩa của từng trường.

### 2.1. Trường type

type là thành phần bắt buộc để xác định cách diễn giải một đối tượng authorization details. Ví dụ, một hệ thống có thể quy định:

- account_access: quyền truy cập dữ liệu tài khoản.
- payment_initiation: quyền khởi tạo một loại thanh toán.
- document_access: quyền xem hoặc tải tài liệu.
- inventory_operation: quyền thực hiện thao tác trên hàng tồn kho.

Các giá trị trên chỉ là ví dụ về tên type có thể được hệ thống định nghĩa. RFC 9396 quy định cơ chế truyền authorization details và các nguyên tắc cấu trúc; nó không định nghĩa một schema nghiệp vụ chung cho mọi loại tài nguyên. Các bên cần thống nhất type và các trường đi kèm.

Một type không được hiểu chỉ dựa vào tên gần giống. Ví dụ, payment_initiation ở hai authorization server có thể mang semantics khác nhau nếu không dùng cùng một profile. Cần xác định issuer, tài liệu schema, version và phạm vi áp dụng.

### 2.2. Các trường thường gặp trong mô hình quyền

RAR cho phép các loại quyền định nghĩa trường theo nhu cầu. Một số tên trường thường xuất hiện trong mô hình quyền có cấu trúc gồm:

| Trường | Ý nghĩa có thể được schema quy định |
|---|---|
| locations | Các vị trí, endpoint hoặc vùng tài nguyên liên quan |
| actions | Những hành động được yêu cầu, ví dụ đọc, liệt kê hoặc khởi tạo |
| datatypes | Các loại dữ liệu được phép truy cập |
| identifier | Định danh tài nguyên hoặc đối tượng nghiệp vụ |
| privileges | Các quyền chi tiết hơn theo mô hình của hệ thống |

Tên trường và ý nghĩa cụ thể phải theo schema của type. Không giả định mọi type đều hỗ trợ tất cả trường, hoặc một giá trị như read có cùng nghĩa ở mọi API.

Các trường tùy chỉnh có thể mô tả giới hạn như số tiền tối đa, loại tiền, thời hạn, người thụ hưởng hoặc số lượng giao dịch. Khi dùng các trường này, hệ thống phải định nghĩa rõ kiểu dữ liệu, đơn vị, độ chính xác, cách chuẩn hóa và cách so sánh.

### 2.3. Một request có thể chứa nhiều đối tượng

Mảng authorization_details có thể biểu diễn nhiều yêu cầu quyền trong một lần authorization. Ví dụ, ứng dụng cần quyền đọc tài khoản và quyền khởi tạo thanh toán:

~~~json
{
  "authorization_details": [
    {
      "type": "account_access",
      "resource_ids": ["account-4821"],
      "actions": ["read_balance", "read_transactions"],
      "data_types": ["balance", "transaction"]
    },
    {
      "type": "payment_initiation",
      "source_account": "account-4821",
      "actions": ["initiate"],
      "constraints": {
        "currency": "VND",
        "maximum_amount": 5000000,
        "beneficiary_ids": ["merchant-73"]
      }
    }
  ]
}
~~~

Trong ví dụ này, cả hai type và các trường đều là schema giả định của hệ thống. Quyền đọc tài khoản không tự cấp quyền thanh toán. Authorization server cần đánh giá từng phần theo chính sách và consent tương ứng.

Việc gộp nhiều quyền vào một request giúp client trình bày ý định tổng thể trong một luồng. Tuy nhiên, hệ thống cần quyết định cách xử lý khi chỉ một phần yêu cầu hợp lệ: từ chối toàn bộ, cấp một phần nếu giao thức và chính sách hỗ trợ, hoặc yêu cầu người dùng điều chỉnh. Client phải sử dụng quyền được xác nhận cuối cùng, không tự coi mọi đối tượng đã gửi là quyền được cấp.

## 3. Luồng yêu cầu và cấp quyền với RAR

RAR được sử dụng trong quy trình OAuth 2.0, thường cùng Authorization Code Flow và PKCE cho public client. Các bước tổng quát như sau:

~~~mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization server
    participant U as User
    participant API as Resource server

    C->>C: Xây dựng authorization_details
    C->>AS: Authorization request + scope + authorization_details
    AS->>AS: Xác thực client và kiểm tra schema
    AS->>AS: Đánh giá policy và tài nguyên
    AS->>U: Hiển thị yêu cầu consent chi tiết
    U-->>AS: Chấp thuận hoặc từ chối
    AS-->>C: Authorization response
    C->>AS: Token request theo grant đã được cấp
    AS-->>C: Token và quyền được cấp theo profile
    C->>API: Request với access token
    API->>API: Xác minh token và kiểm tra quyền chi tiết
    API-->>C: Cho phép hoặc từ chối thao tác
~~~

### 3.1. Client xây dựng yêu cầu

Client xác định hành động mà ứng dụng cần thực hiện và tạo authorization details theo schema được authorization server hỗ trợ. Dữ liệu nên được lấy từ ngữ cảnh nghiệp vụ đã biết, ví dụ tài khoản người dùng chọn hoặc giao dịch đang chuẩn bị.

Client không nên gửi quyền rộng hơn nhu cầu thực tế. Yêu cầu quá rộng có thể khiến consent khó hiểu, bị từ chối hoặc tạo nguy cơ khi quyền được cấp. Một client cũng không nên tự tạo trường tùy ý rồi kỳ vọng authorization server hiểu chúng.

Nếu authorization server công bố metadata hoặc tài liệu cấu hình cho các loại quyền được hỗ trợ, client cần dùng đúng type và schema tương ứng. Khi hệ thống dùng profile riêng, cần quản lý version và tương thích giữa client, authorization server và resource server.

### 3.2. Authorization server kiểm tra yêu cầu

Authorization server cần xác thực client và kiểm tra authorization details trước khi dùng chúng trong quyết định. Các kiểm tra thường gồm:

- JSON hợp lệ và đúng cấu trúc mảng.
- Mỗi phần tử là object và có type hợp lệ.
- Type được hỗ trợ cho client, API và luồng hiện tại.
- Các trường bắt buộc có mặt và đúng kiểu dữ liệu.
- Giá trị nằm trong giới hạn được phép, chẳng hạn số lượng tài nguyên hoặc hạn mức.
- Định danh tài nguyên tồn tại và thuộc phạm vi có thể cấp quyền.
- Các hành động được yêu cầu phù hợp với client và chính sách người dùng.
- Không có trường không được hỗ trợ làm thay đổi cách diễn giải ngoài dự kiến.

Sau kiểm tra cú pháp và schema, authorization server áp dụng chính sách: người dùng có quyền đối với tài nguyên không, client có được yêu cầu quyền này không, consent có cần thiết không, và các điều kiện nghiệp vụ có được thỏa mãn không.

Không được coi việc JSON parse thành công là bằng chứng request hợp lệ về mặt bảo mật.

### 3.3. Consent trình bày quyền dễ hiểu

Nếu cần consent, giao diện phải giúp người dùng hiểu ứng dụng sẽ truy cập tài nguyên nào và thực hiện hành động gì. Ví dụ, màn hình consent nên phân biệt:

- Đọc số dư và lịch sử giao dịch của tài khoản nào.
- Khởi tạo thanh toán cho người thụ hưởng nào.
- Giới hạn số tiền hoặc khoảng thời gian nào.
- Quyền có hiệu lực trong phạm vi nào và theo thời hạn nào nếu chính sách hỗ trợ.

Không nên hiển thị một thông điệp mơ hồ như “Cho phép ứng dụng truy cập tài khoản” khi request thực tế bao gồm nhiều tài khoản hoặc quyền thanh toán. Nội dung consent phải được tạo từ dữ liệu đã được xác thực và diễn giải theo schema có kiểm soát.

Một nguy cơ là consent screen hiển thị nội dung ít quyền hơn so với authorization details thực tế. Điều này có thể khiến người dùng đồng ý mà không hiểu tác động. Authorization server cần dùng cùng một biểu diễn quyền đã chuẩn hóa cho bước hiển thị và bước cấp quyền, tránh khác biệt giữa dữ liệu được xem và dữ liệu được lưu.

### 3.4. Quyền được cấp có thể khác quyền được yêu cầu

Yêu cầu của client là đề nghị. Authorization server có thể từ chối, yêu cầu consent, giới hạn hoặc chỉ cấp một phần tùy chính sách và khả năng của hệ thống. Vì vậy:

- Client không được giả định mọi authorization details gửi đi đều đã được chấp thuận.
- Nếu server trả lại authorization details được cấp, client cần sử dụng chính kết quả đó.
- Resource server phải dựa vào quyền đã được cấp và thông tin tin cậy từ token hoặc introspection.
- Nếu phản hồi không cung cấp chi tiết quyền theo profile mà client/API cần, các thành phần phải dùng cơ chế đã thỏa thuận để xác định quyền hiệu lực; không tự suy diễn từ request ban đầu.

Trong các triển khai RAR, authorization details có thể được phản hồi qua các tham số hoặc được biểu diễn trong thông tin token theo profile. Cách truyền và vị trí lưu quyền được cấp phải được xác định trong hợp đồng của authorization server và API. RAR không bắt buộc mọi access token phải là JWT hay phải dùng một claim cụ thể với cùng cách triển khai.

## 4. Resource server áp dụng quyền có cấu trúc

Authorization server quyết định quyền được cấp, nhưng resource server là nơi thực hiện kiểm soát truy cập tại thời điểm API được gọi. API phải xác minh access token và đọc quyền từ nguồn tin cậy, ví dụ claim đã được xác minh trong JWT hoặc dữ liệu introspection của opaque token.

Không lấy authorization details từ request body của API hoặc từ header do client tự đặt để quyết định quyền. Client có thể gửi dữ liệu nghiệp vụ như tài khoản đích, số tiền hoặc mã tài nguyên, nhưng API phải so sánh các giá trị đó với quyền đã được cấp.

### 4.1. Kiểm tra từng chiều của quyền

Giả sử quyền được cấp có cấu trúc:

~~~json
{
  "type": "account_access",
  "resource_ids": ["account-4821"],
  "actions": ["read_balance"],
  "data_types": ["balance"]
}
~~~

Khi client gọi endpoint đọc số dư, API cần xác minh:

1. Access token hợp lệ và được phát hành cho đúng API.
2. Chủ thể trong token được xác định theo issuer và subject.
3. Quyền có type account_access được cấp cho token hoặc grant hiện tại.
4. Tài khoản yêu cầu là account-4821 hoặc thuộc tập định danh được cấp.
5. Hành động read_balance được cho phép.
6. Loại dữ liệu balance nằm trong phạm vi được cấp.
7. Các ràng buộc bổ sung như tenant, trạng thái tài khoản hoặc chính sách hiện hành vẫn được thỏa mãn.

Nếu request yêu cầu read_transactions nhưng quyền chỉ có read_balance, API phải từ chối. Nếu request nhắm tới account-9130 nhưng quyền chỉ có account-4821, API cũng phải từ chối.

### 4.2. Kiểm tra giới hạn nghiệp vụ

Quyền có cấu trúc có thể bao gồm điều kiện nghiệp vụ như hạn mức, tiền tệ, người thụ hưởng hoặc thời gian. API phải so sánh các giá trị theo semantics được định nghĩa:

- Số tiền phải được so sánh bằng kiểu số thập phân chính xác hoặc đơn vị nhỏ nhất của tiền tệ, tránh sai số dấu phẩy động.
- Mã tiền tệ phải được chuẩn hóa theo quy ước đã thống nhất.
- Người thụ hưởng phải được đối chiếu bằng định danh ổn định, không chỉ bằng tên hiển thị.
- Thời hạn phải dùng múi giờ và quy tắc thời gian thống nhất.
- Giới hạn số lượng phải được kiểm tra tại thời điểm thực hiện, không chỉ khi tạo authorization request.

Ví dụ, token có quyền tạo thanh toán tối đa 5.000.000 VND cho merchant-73. Một request thanh toán 6.000.000 VND hoặc gửi tới merchant khác phải bị từ chối, dù scope tổng quát payments:create có mặt.

### 4.3. Kết hợp với scope và quyền hiện tại

Một chính sách có thể yêu cầu cả scope và authorization details:

~~~text
allow =
    valid_access_token
    AND expected_audience
    AND required_scope
    AND matching_authorization_detail
    AND current_resource_policy
~~~

Trong đó:

- valid_access_token: token đã được xác minh và còn hiệu lực.
- expected_audience: token dành cho API hiện tại.
- required_scope: chức năng tổng quát được cấp.
- matching_authorization_detail: type, tài nguyên, hành động và giới hạn khớp với request.
- current_resource_policy: chính sách hiện tại như tenant, ownership, trạng thái tài khoản và quy tắc nghiệp vụ.

Cách kết hợp này giúp tránh trường hợp scope rộng làm mất tác dụng của quyền chi tiết. Nếu một điều kiện bắt buộc không thỏa mãn, API từ chối theo chính sách và không trả dữ liệu vượt quyền.

## 5. Ví dụ thiết kế quyền theo nghiệp vụ

### 5.1. Quyền đọc tài khoản

Một ứng dụng quản lý tài chính muốn đọc số dư và giao dịch gần đây của một tài khoản. Schema của type account_access có thể quy định:

~~~json
{
  "type": "account_access",
  "account_ids": ["acc-1008"],
  "actions": ["read_balance", "read_transactions"],
  "data_types": ["balance", "transaction"],
  "constraints": {
    "transaction_days": 30
  }
}
~~~

Resource server chỉ cho phép đọc tài khoản acc-1008, hai loại dữ liệu đã nêu và giao dịch trong khoảng thời gian tối đa 30 ngày. Nếu client yêu cầu dữ liệu tài khoản khác, dữ liệu nhạy cảm hơn hoặc thời gian dài hơn, API phải kiểm tra quyền và từ chối phần vượt phạm vi.

### 5.2. Quyền khởi tạo thanh toán

Một ứng dụng thanh toán muốn tạo giao dịch cho một người thụ hưởng cụ thể. Schema minh họa:

~~~json
{
  "type": "payment_initiation",
  "source_account": "acc-1008",
  "actions": ["initiate"],
  "constraints": {
    "currency": "VND",
    "maximum_amount": 5000000,
    "beneficiary_ids": ["merchant-73"]
  }
}
~~~

API thanh toán phải kiểm tra tài khoản nguồn, hành động, tiền tệ, số tiền và người thụ hưởng. Nếu ứng dụng gửi thêm trường không có trong schema, API không được âm thầm bỏ qua trường đó nếu việc bỏ qua có thể làm thay đổi ý nghĩa giao dịch.

Việc quyền cho phép khởi tạo thanh toán không có nghĩa giao dịch tự động được phê duyệt. API vẫn cần áp dụng kiểm soát nghiệp vụ như số dư, trạng thái tài khoản, xác thực tăng cường, hạn mức hiện tại và quy trình phê duyệt theo yêu cầu.

### 5.3. Quyền truy cập tài liệu

Một ứng dụng quản lý hồ sơ muốn đọc một số tài liệu đã được chia sẻ:

~~~json
{
  "type": "document_access",
  "document_ids": ["doc-210", "doc-211"],
  "actions": ["view", "download"],
  "constraints": {
    "expires_at": "2026-12-31T23:59:59Z"
  }
}
~~~

API chỉ cho phép xem hoặc tải hai tài liệu được nêu trước thời hạn. Quyền này không cấp khả năng sửa, xóa, chia sẻ lại hoặc truy cập thư mục cha. Nếu chính sách tài liệu thay đổi hoặc quyền chia sẻ bị thu hồi, API cần kiểm tra trạng thái hiện tại theo yêu cầu của hệ thống.

Các ví dụ trên dùng schema minh họa do ứng dụng giả định định nghĩa. Trong triển khai thực tế, phải dùng type và schema được authorization server cùng resource server hỗ trợ.

## 6. Bảo vệ schema và dữ liệu quyền

Authorization details là dữ liệu đầu vào có thể ảnh hưởng trực tiếp đến quyền truy cập. Cần xử lý chúng như dữ liệu bảo mật, không phải JSON thông thường.

### 6.1. Kiểm tra schema nghiêm ngặt

Với từng type, xác định:

- Danh sách trường bắt buộc và tùy chọn.
- Kiểu dữ liệu chính xác: string, array, number, object hoặc boolean.
- Giá trị enum được phép.
- Giới hạn kích thước mảng, chuỗi và số lượng đối tượng.
- Quy tắc xử lý trường không nhận diện.
- Đơn vị, precision và cách chuẩn hóa dữ liệu.
- Quan hệ phụ thuộc giữa các trường.

Không tự động ép kiểu tùy tiện. Ví dụ, nếu maximum_amount yêu cầu số nguyên theo đơn vị VND, không chấp nhận chuỗi "5000000" rồi chuyển đổi ngầm trừ khi schema quy định rõ. Không dùng giá trị mặc định quyền rộng khi trường bắt buộc bị thiếu.

### 6.2. Kiểm tra định danh tài nguyên

Một giá trị resource_id hợp lệ về cú pháp chưa chắc thuộc người dùng hoặc tenant hiện tại. Authorization server và resource server phải kiểm tra quyền sở hữu, phạm vi quản lý và trạng thái của tài nguyên theo nguồn dữ liệu có thẩm quyền.

Không tin URL hoặc location chỉ vì chúng nằm trong authorization details. Nếu type cho phép locations, hệ thống cần kiểm tra chúng thuộc tập endpoint/resource được quản trị, tránh SSRF hoặc truy cập nhầm máy chủ khi thành phần backend dùng URL đó để gọi tiếp.

### 6.3. Không mở rộng quyền khi gặp dữ liệu lạ

Nếu type không được hỗ trợ, trường bắt buộc bị thiếu, giá trị sai kiểu hoặc schema version không tương thích, hành vi an toàn là từ chối yêu cầu hoặc từ chối phần quyền liên quan theo chính sách đã công bố.

Không diễn giải trường lạ thành quyền mặc định. Không bỏ qua ràng buộc không hiểu rồi vẫn cấp quyền rộng hơn. Nếu có yêu cầu tương thích ngược, phải định nghĩa rõ phiên bản schema và cách xử lý trước khi triển khai.

### 6.4. Bảo vệ dữ liệu trong token và log

Authorization details có thể chứa định danh tài khoản, tài liệu, giao dịch hoặc dữ liệu nhạy cảm. Vì vậy:

- Chỉ đưa thông tin cần thiết vào token.
- Chọn thời hạn token phù hợp với độ nhạy của quyền.
- Không ghi toàn bộ token hoặc authorization details nhạy cảm vào log.
- Che định danh và dữ liệu nghiệp vụ trong telemetry khi không cần giá trị đầy đủ.
- Giới hạn quyền truy cập log và dữ liệu introspection.
- Tránh để authorization details lộ trong URL, lịch sử trình duyệt hoặc hệ thống analytics.

Nếu access token là JWT, payload thường có thể đọc được dù chữ ký hợp lệ. Chữ ký bảo vệ tính toàn vẹn, không tự mã hóa nội dung. Nếu cần che giấu dữ liệu, hãy dùng thiết kế token và kênh trao đổi phù hợp, hoặc giữ chi tiết quyền phía server và dùng token tham chiếu/opaque theo kiến trúc.

## 7. Vòng đời quyền và cập nhật consent

Quyền có cấu trúc không phải lúc nào cũng có hiệu lực vĩnh viễn. Tài khoản có thể bị đóng, người dùng có thể thu hồi consent, người thụ hưởng có thể bị vô hiệu hóa hoặc hạn mức có thể thay đổi.

Authorization server có thể lưu grant và phát token chứa hoặc tham chiếu quyền đã được cấp. Resource server cần hiểu cách kiểm tra trạng thái quyền hiện tại trong kiến trúc:

- Với JWT được xác minh cục bộ, claim quyền phản ánh trạng thái tại thời điểm phát hành token. Nếu quyền thay đổi nhanh, cần token ngắn hạn hoặc cơ chế kiểm tra trạng thái bổ sung.
- Với opaque token, introspection có thể cung cấp trạng thái active và thông tin quyền theo hợp đồng của authorization server.
- Khi refresh token được dùng, authorization server có thể áp dụng chính sách hiện tại, yêu cầu consent lại hoặc giới hạn quyền trong token mới.
- Khi người dùng thu hồi consent, hệ thống cần thu hồi grant/token liên quan theo cơ chế đã triển khai và bảo đảm API không tiếp tục chấp nhận quyền đã bị thu hồi ngoài khoảng trễ được chấp nhận.

Không nên giả định mọi thay đổi trong authorization details sẽ tự động cập nhật vào các access token đã phát hành. Cần thiết kế rõ cách thu hồi, thời hạn, cache introspection và trạng thái quyền ở resource server.

## 8. Những lỗi thường gặp

### Coi yêu cầu authorization_details là quyền đã cấp

**Lỗi:** Client gửi authorization_details và API tin rằng mọi trường trong request đều đã được người dùng chấp thuận.

**Rủi ro:** Client có thể tự yêu cầu quyền rộng hơn hoặc thay đổi request body để truy cập tài nguyên ngoài phạm vi.

**Cách sửa:** Authorization server đánh giá và quyết định quyền. API chỉ dùng quyền đã cấp được xác minh từ token hoặc introspection, không dùng bản request ban đầu.

### Dùng scope tổng quát thay cho kiểm tra quyền chi tiết

**Lỗi:** Chỉ cần scope accounts:read là API trả số dư của mọi tài khoản.

**Rủi ro:** Quyền truy cập vượt quá tài khoản, dữ liệu hoặc hành động mà người dùng đã đồng ý.

**Cách sửa:** Kết hợp scope với authorization details theo tài nguyên, hành động, loại dữ liệu và giới hạn. Kiểm tra trên từng request.

### Không xác thực type và schema

**Lỗi:** API chấp nhận mọi type hoặc bỏ qua trường không hiểu.

**Rủi ro:** Các thành phần diễn giải cùng một JSON theo cách khác nhau, dẫn tới cấp quyền không nhất quán.

**Cách sửa:** Duy trì schema có version cho từng type; từ chối type không hỗ trợ, trường sai kiểu và dữ liệu ngoài giới hạn.

### So sánh định danh bằng chuỗi gần đúng

**Lỗi:** API kiểm tra resource_id bằng tìm chuỗi con hoặc so khớp tên hiển thị.

**Rủi ro:** Một tài nguyên có định danh gần giống hoặc tên tương tự có thể bị truy cập nhầm.

**Cách sửa:** Dùng định danh chuẩn hóa và so sánh chính xác theo namespace/tenant. Xác minh tài nguyên từ nguồn dữ liệu có thẩm quyền.

### Bỏ qua giới hạn giao dịch

**Lỗi:** Quyền thanh toán cho phép số tiền tối đa nhưng API chỉ kiểm tra scope payments:create.

**Rủi ro:** Người gọi có thể tạo giao dịch vượt hạn mức hoặc gửi tới người thụ hưởng khác.

**Cách sửa:** Kiểm tra số tiền, đơn vị tiền, tài khoản nguồn, người thụ hưởng và hạn mức hiện tại ở phía server.

### Consent screen hiển thị khác quyền thực tế

**Lỗi:** Giao diện chỉ ghi “đọc tài khoản” nhưng quyền được yêu cầu bao gồm cả giao dịch và thanh toán.

**Rủi ro:** Người dùng không hiểu phạm vi đồng ý.

**Cách sửa:** Tạo nội dung consent từ authorization details đã chuẩn hóa, hiển thị rõ tài nguyên, hành động và giới hạn.

### Dùng quyền cũ sau khi bị thu hồi

**Lỗi:** API tiếp tục tin claim trong JWT dài hạn sau khi consent hoặc membership đã bị thu hồi.

**Rủi ro:** Quyền đã thu hồi vẫn có hiệu lực đến khi token hết hạn.

**Cách sửa:** Chọn thời hạn token phù hợp, hỗ trợ revocation/introspection hoặc kiểm tra trạng thái quyền hiện tại đối với thao tác nhạy cảm.

### Để dữ liệu quyền rò rỉ qua log

**Lỗi:** Ghi toàn bộ authorization request, token response hoặc access token vào log debug.

**Rủi ro:** Lộ định danh tài nguyên, giao dịch, thông tin cá nhân và bearer credential.

**Cách sửa:** Che dữ liệu nhạy cảm, chỉ log mã giao dịch và kết quả quyết định cần thiết; không ghi token.

## 9. Checklist triển khai RAR

Trước khi đưa RAR vào môi trường thật, nhóm phát triển nên thống nhất:

| Khu vực | Câu hỏi cần xác nhận |
|---|---|
| Type registry | Các giá trị type nào được hỗ trợ? Ai quản lý schema và version? |
| Schema | Trường bắt buộc, kiểu dữ liệu, enum và giới hạn của mỗi type đã được định nghĩa chưa? |
| Client | Client có chỉ yêu cầu quyền cần thiết cho tác vụ hiện tại không? |
| Authorization server | Server có xác thực client, kiểm tra schema, tài nguyên và policy trước khi cấp quyền không? |
| Consent | Người dùng có nhìn thấy đúng tài nguyên, hành động và giới hạn không? |
| Granted details | Client/API có biết cách xác định quyền được cấp cuối cùng không? |
| Token | Quyền được thể hiện trong JWT, opaque token, introspection hay kho grant phía server? |
| Resource server | API có xác minh token và so khớp từng chiều quyền trên từng request không? |
| Tenant/resource | Định danh tài nguyên có được xác minh với tenant và trạng thái hiện tại không? |
| Revocation | Consent hoặc quyền bị thu hồi được phản ánh tới API trong thời gian nào? |
| Logging | Token và authorization details nhạy cảm có được loại khỏi log không? |

Các kiểm thử nên bao gồm:

1. JSON sai cú pháp, thiếu type hoặc dùng type không được hỗ trợ.
2. Trường bắt buộc thiếu, sai kiểu hoặc vượt giới hạn.
3. Client yêu cầu tài nguyên thuộc người dùng hoặc tenant khác.
4. Client yêu cầu hành động không được phép trong schema.
5. Quyền được cấp hẹp hơn quyền client yêu cầu.
6. Request API dùng tài nguyên khác với authorization details đã cấp.
7. Request vượt số tiền, tiền tệ, thời gian hoặc người thụ hưởng cho phép.
8. Token sai audience, hết hạn hoặc bị thu hồi.
9. Consent bị thu hồi trong khi access token cũ còn hiệu lực.
10. Trường lạ hoặc version schema không tương thích không làm mở rộng quyền.

## 10. Tình huống thực tế

Một ứng dụng quản lý tài chính cho phép người dùng xem số dư và tạo thanh toán cho các nhà cung cấp đã lưu. Ban đầu, ứng dụng chỉ xin scope accounts:read và payments:create. API dựa vào hai scope này để cho phép đọc tài khoản và khởi tạo thanh toán.

Cách làm đó chưa thể hiện tài khoản nào được đọc hoặc thanh toán cho người thụ hưởng nào. Một lỗi ở giao diện hoặc API có thể khiến client gửi yêu cầu tới tài khoản khác mà scope tổng quát vẫn hợp lệ.

Nhóm triển khai RAR với hai type được định nghĩa rõ: account_access và payment_initiation. Với quyền đọc, authorization details liệt kê tài khoản và loại dữ liệu. Với quyền thanh toán, details nêu tài khoản nguồn, hành động, tiền tệ, hạn mức và tập người thụ hưởng được phép.

Authorization server kiểm tra người dùng có quyền với tài khoản, client có được yêu cầu loại quyền đó và các giới hạn có phù hợp không. Consent screen trình bày riêng quyền đọc dữ liệu và quyền tạo thanh toán. Server chỉ cấp những quyền được chính sách và người dùng chấp thuận.

Khi API nhận yêu cầu thanh toán, nó xác minh access token, audience, scope và authorization details đã được cấp. API so sánh tài khoản nguồn, người thụ hưởng, tiền tệ và số tiền thực tế với quyền. Một request vượt hạn mức hoặc dùng người thụ hưởng ngoài danh sách bị từ chối, kể cả khi client vẫn có scope payments:create.

Sau đó, người dùng thu hồi quyền thanh toán nhưng vẫn giữ quyền đọc số dư. Hệ thống cập nhật grant và áp dụng cơ chế thu hồi hoặc kiểm tra trạng thái phù hợp để API ngừng chấp nhận quyền thanh toán. Quyền đọc còn hiệu lực theo grant mới. Cách này giúp quyền của từng nghiệp vụ được quản lý độc lập và thể hiện rõ hơn ý định mà người dùng đã đồng ý.

## 11. Tự kiểm tra

**Tình huống 1:** Client gửi authorization_details yêu cầu đọc hai tài khoản. Điều đó có nghĩa client đã được cấp quyền đọc cả hai tài khoản chưa?

Chưa. Đây mới là yêu cầu. Authorization server phải xác thực client, kiểm tra tài nguyên và policy, xử lý consent nếu cần rồi quyết định quyền được cấp.

**Tình huống 2:** API nhận access token có scope accounts:read. API có thể trả số dư của mọi tài khoản không?

Không. Scope có thể chỉ xác định chức năng tổng quát. API còn phải kiểm tra authorization details đã được cấp và quyền của chủ thể trên tài khoản cụ thể.

**Tình huống 3:** Một authorization detail có type hợp lệ nhưng trường maximum_amount là chuỗi thay vì kiểu số được schema yêu cầu. Có nên tự chuyển đổi và tiếp tục cấp quyền không?

Không, trừ khi schema quy định rõ phép chuyển đổi đó. Dữ liệu sai kiểu cần bị từ chối hoặc xử lý theo chính sách tương thích đã định nghĩa; không tự diễn giải theo cách có thể mở rộng quyền.

**Tình huống 4:** Authorization server chỉ cấp quyền đọc số dư, dù client yêu cầu cả đọc số dư và đọc giao dịch. Client có được tiếp tục gọi endpoint đọc giao dịch vì request ban đầu đã có quyền đó không?

Không. Client phải dùng quyền được cấp cuối cùng. Resource server chỉ cho phép đọc số dư và từ chối đọc giao dịch.

**Tình huống 5:** Người dùng thu hồi quyền thanh toán nhưng JWT cũ vẫn chứa authorization details cho phép thanh toán. API có nên tiếp tục chấp nhận token đó đến khi hết hạn không?

Điều này phụ thuộc kiến trúc thu hồi và khoảng trễ được chấp nhận, nhưng với thao tác nhạy cảm cần phản ánh việc thu hồi kịp thời, API phải kiểm tra trạng thái hiện tại hoặc dùng cơ chế thu hồi/introspection phù hợp. Không giả định JWT cũ tự cập nhật khi grant thay đổi.

## 12. Nguyên tắc cần ghi nhớ

- RAR cho phép OAuth client mô tả yêu cầu quyền chi tiết bằng mảng JSON authorization_details.
- type xác định schema và semantics của từng loại quyền; các trường còn lại phải được định nghĩa rõ giữa các thành phần.
- Authorization details client gửi là yêu cầu, không phải quyền đã được cấp.
- Authorization server kiểm tra client, schema, tài nguyên, policy và consent trước khi cấp quyền.
- Resource server xác minh token và so khớp quyền đã cấp với tài nguyên, hành động và giới hạn của request thực tế.
- Scope và RAR có thể bổ sung cho nhau: scope giới hạn chức năng tổng quát, authorization details mô tả quyền chi tiết.
- Khi dữ liệu thiếu, sai kiểu, không tương thích hoặc quyền đã bị thu hồi, áp dụng chính sách từ chối an toàn.

