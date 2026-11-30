# Tokenization: Thay thế dữ liệu nhạy cảm bằng token

## 1. Tokenization giải quyết vấn đề gì?

Trong một hệ thống có nhiều dịch vụ, dữ liệu cá nhân thường được sao chép từ nơi thu thập sang cơ sở dữ liệu giao dịch, hệ thống phân tích, dịch vụ hỗ trợ khách hàng và các bên tích hợp. Mỗi bản sao làm tăng số nơi có thể lộ dữ liệu. Tuy nhiên, nhiều dịch vụ chỉ cần **tham chiếu ổn định đến một người hoặc một giá trị**, chứ không cần biết giá trị gốc đó là gì.

**Tokenization (token hóa)** là kỹ thuật thay một giá trị nhạy cảm bằng một giá trị đại diện gọi là **token**. Hệ thống tiếp tục xử lý, lưu trữ hoặc truyền token ở những nơi không cần dữ liệu gốc. Khi có nhu cầu hợp lệ và được cấp quyền, một thành phần chuyên trách có thể **detokenize (giải token)** để lấy lại giá trị gốc.

Ví dụ minh họa:

| Trường | Giá trị trước khi token hóa | Giá trị dùng trong dịch vụ đơn hàng |
| --- | --- | --- |
| Email khách hàng | `lan.nguyen@example.test` | `tok_email_W8sP2qvM6nY4` |
| Số điện thoại | `+84 901 234 567` | `tok_phone_B4eR9mK2vQ7x` |
| Mã khách hàng nội bộ | `CUS-48291` | `tok_customer_C7nQ5rT8sP2z` |

Các token trên chỉ là ví dụ, không phải kết quả của một thuật toán mã hóa cụ thể. Dịch vụ đơn hàng có thể liên kết các bản ghi bằng token mà không cần lưu email hay số điện thoại. Dịch vụ gửi thông báo, nếu được phép, sẽ yêu cầu hệ thống tokenization truy xuất email gốc đúng lúc cần gửi.

Trong phạm vi **bảo vệ dữ liệu và quyền riêng tư**, mục đích của tokenization là **giảm mức độ lan truyền dữ liệu cá nhân, giới hạn nơi nhìn thấy dữ liệu gốc và thu hẹp tác động của một sự cố lộ dữ liệu**. Kỹ thuật này hỗ trợ *Privacy by Design* nhưng không tự thay thế yêu cầu xác định mục đích xử lý, cơ sở xử lý phù hợp, minh bạch với chủ thể dữ liệu hay thực hiện các quyền của họ.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích cách tokenization hoạt động và phân biệt token với dữ liệu gốc.
2. Lựa chọn kiểu token phù hợp với mục đích sử dụng và mô hình đe dọa.
3. Phân biệt tokenization với mã hóa, hashing, masking và ẩn danh hóa.
4. Thiết kế luồng tokenization/detokenization có kiểm soát quyền truy cập và nhật ký kiểm toán.
5. Đưa tokenization vào quy trình thu thập, chia sẻ, lưu giữ và xóa dữ liệu cá nhân.

## 2. Các thành phần và nguyên lý hoạt động

Với mô hình **vault-based tokenization** (token hóa có kho ánh xạ), các thành phần chính gồm:

- **Dữ liệu gốc (plaintext/sensitive value):** giá trị thực cần được bảo vệ, chẳng hạn email hoặc số tài khoản.
- **Token:** mã đại diện được tạo ra để sử dụng thay dữ liệu gốc. Token an toàn thường được sinh bằng bộ tạo số ngẫu nhiên mật mã (CSPRNG), đủ khó đoán và khó liệt kê.
- **Tokenization service:** dịch vụ nhận yêu cầu token hóa hoặc giải token và thực thi chính sách truy cập.
- **Token vault:** nơi lưu quan hệ `token → dữ liệu gốc`, kèm ngữ cảnh như tổ chức, mục đích, thời hạn lưu giữ. Giá trị gốc trong vault vẫn cần mã hóa và bảo vệ.
- **Policy engine và audit log:** bộ phận quyết định ai được token hóa/giải token, trong hoàn cảnh nào, và ghi nhận sự kiện phục vụ kiểm toán.

Ví dụ một bản ghi ánh xạ *mang tính khái niệm*:

```json
{
  "token": "tok_email_W8sP2qvM6nY4",
  "tenant_id": "org_42",
  "purpose": "order_notification",
  "value_encrypted": "<ciphertext managed by vault>",
  "expires_at": "2027-06-30T00:00:00Z"
}
```

Thuộc tính `value_encrypted` biểu thị giá trị gốc đã được mã hóa trước khi lưu. Trong triển khai thực tế còn phải có metadata mật mã, cấu hình quản lý khóa và điều kiện truy cập phù hợp. Không đưa plaintext hoặc khóa mã hóa vào thông điệp hay nhật ký của dịch vụ nghiệp vụ.

### Luồng xử lý điển hình

```mermaid
sequenceDiagram
    actor U as Chủ thể dữ liệu
    participant A as Ứng dụng thu thập
    participant T as Dịch vụ tokenization
    participant V as Token vault
    participant O as Dịch vụ đơn hàng
    participant N as Dịch vụ gửi thông báo

    U->>A: Cung cấp email cho mục đích đã thông báo
    A->>T: Tokenize(email, mục đích, ngữ cảnh)
    T->>T: Kiểm tra quyền và chính sách
    T->>V: Lưu ánh xạ an toàn
    V-->>T: Xác nhận
    T-->>A: Trả token
    A->>O: Lưu token cùng đơn hàng
    O->>N: Yêu cầu gửi thông báo bằng token
    N->>T: Detokenize(token, mục đích gửi)
    T->>T: Xác thực, phân quyền, ghi audit
    T->>V: Đọc giá trị gốc theo quyền
    V-->>T: Giá trị được bảo vệ
    T-->>N: Email gốc qua kênh an toàn
    N-->>U: Gửi thông báo
```

Điểm cần chú ý: **token không phải phép che giấu có thể tự đảo ngược bằng cách nhìn vào chuỗi token**. Trong mô hình vault-based, việc truy xuất giá trị gốc phụ thuộc vào kho ánh xạ và quyền sử dụng dịch vụ. Đồng thời, email vẫn hiện diện tạm thời ở ứng dụng thu thập và dịch vụ gửi thông báo; hai điểm này cũng thuộc phạm vi cần bảo vệ.

## 3. Các biến thể tokenization

### 3.1. Token ngẫu nhiên và token ổn định

| Kiểu | Cách hoạt động | Lợi ích | Đánh đổi |
| --- | --- | --- | --- |
| **Ngẫu nhiên, mỗi lần một token** | Cùng một giá trị gốc có thể nhận token khác nhau ở mỗi lần gọi | Hạn chế việc suy ra hai bản ghi chứa cùng giá trị | Cần cơ chế liên kết riêng nếu nghiệp vụ muốn đối soát hoặc nhóm bản ghi |
| **Ổn định theo phạm vi** | Trong một phạm vi xác định, cùng giá trị nhận cùng token | Hỗ trợ tìm kiếm chính xác, đối soát, liên kết bản ghi | Làm lộ mẫu trùng lặp; nếu chia sẻ rộng có thể theo dõi một người qua nhiều hệ thống |
| **Ổn định theo mục đích/đối tác** | Cùng giá trị có token khác nhau giữa các mục đích hoặc đối tác | Giảm khả năng liên kết dữ liệu giữa các bên | Tăng số ánh xạ và độ phức tạp quản lý |

Ví dụ: một khách hàng có thể được gán `tok_crm_...` trong dịch vụ chăm sóc khách hàng và `tok_analytics_...` trong kho phân tích. Nếu không có quyền truy cập dịch vụ ánh xạ, hai bên khó tự động ghép dữ liệu theo cùng một token. Quy tắc sinh token phải dựa vào **phạm vi sử dụng thực sự cần thiết**, không mặc định dùng một token toàn doanh nghiệp.

Đối với token ổn định, không nên sinh token bằng cách lấy trực tiếp một phần dữ liệu gốc, mã hóa Base64 hay nối tiền tố với số định danh. Những cách đó tạo chuỗi thay thế dễ đoán và không mang lại mức bảo vệ mong muốn.

### 3.2. Có vault và không có vault

**Vault-based:** token là mã đại diện, còn giá trị gốc được giữ trong kho ánh xạ bảo mật. Cách này tách biệt dữ liệu gốc khỏi hệ thống nghiệp vụ, cho phép thu hồi ánh xạ và triển khai chính sách truy cập tập trung. Đổi lại, vault phải được bảo vệ nghiêm ngặt, duy trì tính sẵn sàng và mở rộng theo tải.

**Vaultless:** một số giải pháp tạo giá trị thay thế bằng phép biến đổi mật mã có thể đảo ngược nhờ khóa, không duy trì từng cặp ánh xạ. Chúng có thể dùng kỹ thuật như mã hóa giữ định dạng (*format-preserving encryption*, FPE). Thuật ngữ “vaultless tokenization” thay đổi theo nhà cung cấp; về mặt kỹ thuật, nhiều giải pháp thuộc nhóm mã hóa có thể đảo ngược. Cần xem cụ thể thuật toán, cách quản lý khóa và chính sách truy cập thay vì giả định mọi giải pháp mang nhãn “tokenization” đều có cùng đặc tính bảo mật.

### 3.3. Token giữ định dạng

Đôi khi một hệ thống cũ chỉ chấp nhận chuỗi số có độ dài cố định hoặc một định dạng xác định. Token giữ định dạng giúp tích hợp dễ hơn, nhưng **giữ định dạng không đồng nghĩa giữ tính bí mật**. Miền giá trị nhỏ, các quy tắc kiểm tra số hợp lệ và việc giữ lại vài ký tự của dữ liệu gốc có thể tạo thêm thông tin cho kẻ tấn công. Nếu mục đích nghiệp vụ không yêu cầu, nên ưu tiên token không mang đặc tính của giá trị gốc.

## 4. Phân biệt các kỹ thuật bảo vệ dữ liệu

| Kỹ thuật | Cơ chế | Có thể lấy lại dữ liệu gốc? | Điểm cần lưu ý |
| --- | --- | --- | --- |
| **Tokenization** | Thay giá trị bằng token, dùng vault hoặc cơ chế biến đổi được kiểm soát | Có thể, nếu thiết kế hỗ trợ và có quyền | Bảo vệ phụ thuộc vào vault/khóa, quyền giải token và phạm vi liên kết |
| **Encryption (mã hóa)** | Biến đổi dữ liệu bằng thuật toán mật mã và khóa | Có, khi có khóa phù hợp | Bảo vệ dữ liệu khi lưu/truyền; nơi giải mã vẫn thấy dữ liệu gốc |
| **Hashing (băm)** | Tạo giá trị băm từ dữ liệu | Không có thao tác giải băm trực tiếp | Giá trị có miền nhỏ như số điện thoại dễ bị dò bằng từ điển nếu băm đơn giản; việc dùng salt hoặc HMAC phải theo bài toán |
| **Masking (che dữ liệu)** | Ẩn một phần hoặc toàn bộ giá trị khi hiển thị | Bản hiển thị thường không khôi phục đủ; bản gốc có thể vẫn được giữ ở nơi khác | Thích hợp cho giao diện, báo cáo, log nhưng không tự bảo vệ kho dữ liệu gốc |
| **Anonymization (ẩn danh hóa)** | Loại bỏ hoặc làm giảm khả năng nhận diện cá nhân đến mức phù hợp với tiêu chí áp dụng | Không kỳ vọng tái định danh bằng phương tiện hợp lý trong bối cảnh đánh giá | Khó đạt nếu dữ liệu vẫn liên kết được với nguồn khác; cần đánh giá nguy cơ tái định danh |

Tokenization thường là một hình thức **giả danh hóa (pseudonymization)** khi vẫn tồn tại cách liên kết token với người cụ thể. Vì vậy, **token vẫn có thể là dữ liệu cá nhân** nếu có thể nhận diện hoặc liên kết đến một chủ thể trực tiếp hay gián tiếp. Không được mặc nhiên xem bộ dữ liệu chứa token là dữ liệu đã ẩn danh hoặc không còn nghĩa vụ bảo vệ quyền riêng tư.

Một ví dụ dễ nhầm lẫn: JSON Web Token (JWT) dùng trong xác thực cũng được gọi là “token”, nhưng thường là vật mang thông tin xác thực hoặc các claim và có thể giải mã phần payload theo chuẩn Base64URL; **JWT không tự động là một token dùng để thay thế dữ liệu cá nhân**. Không đưa dữ liệu cá nhân bí mật vào JWT chỉ vì chuỗi trông khó đọc.

## 5. Đặt tokenization trong vòng đời dữ liệu cá nhân

Tokenization có ích nhất khi được thiết kế từ trước, theo nguyên tắc **Privacy by Design**. Nó phải phục vụ một mục đích xử lý cụ thể, đồng thời phối hợp với giảm thiểu dữ liệu, giới hạn truy cập, thời gian lưu giữ và khả năng thực hiện quyền của chủ thể dữ liệu.

| Giai đoạn | Quyết định thiết kế | Vai trò của tokenization |
| --- | --- | --- |
| **Xác định mục đích** | Làm rõ tại sao cần email, số điện thoại, định danh; ai thực sự cần đọc | Chọn trường cần token hóa, phạm vi token, ai có quyền giải token |
| **Thu thập** | Chỉ yêu cầu các trường cần thiết và thông báo rõ cách sử dụng | Token hóa càng sớm càng hợp lý sau khi thu thập hợp lệ |
| **Lưu trữ** | Xác định nơi giữ bản gốc, nơi chỉ giữ bản đại diện | Giữ bản gốc trong kho được bảo vệ; các hệ thống khác lưu token |
| **Sử dụng** | Chỉ mở dữ liệu gốc cho tác vụ và thời điểm cần thiết | Detokenize có kiểm soát theo quyền, mục đích, ngữ cảnh |
| **Chia sẻ** | Đánh giá nhu cầu của từng đối tác và khả năng liên kết dữ liệu | Cấp token theo đối tác hoặc mục đích; hạn chế quyền giải token |
| **Lưu giữ** | Đặt thời hạn khác nhau cho dữ liệu gốc, ánh xạ và nhật ký | Hết mục đích thì thu hồi/xóa ánh xạ và bản sao theo chính sách |
| **Yêu cầu quyền dữ liệu** | Xác minh yêu cầu truy cập, chỉnh sửa, xóa, hạn chế xử lý | Duy trì cách tìm tất cả token liên quan đến chủ thể và thực hiện yêu cầu đúng phạm vi |

Hai nguyên tắc đặc biệt quan trọng:

1. **Giảm thu thập đi trước tokenization.** Nếu không cần trường dữ liệu thì không thu thập; không nên thu thập thêm chỉ vì có thể token hóa.
2. **Xóa ánh xạ không có nghĩa mọi bản sao đã biến mất.** Nếu email gốc còn nằm trong log, hàng đợi, bản sao lưu, cache hoặc hệ thống đối tác, phải xử lý những nơi đó theo chính sách áp dụng.

## 6. Thiết kế API và chính sách detokenization

Ví dụ một API token hóa có kiểm soát (chỉ minh họa hợp đồng, không phải tiêu chuẩn bắt buộc):

```http
POST /v1/tokens
Authorization: Bearer <short-lived-service-credential>
Content-Type: application/json

{
  "field_type": "email",
  "value": "lan.nguyen@example.test",
  "purpose": "order_notification",
  "tenant_id": "org_42"
}
```

Phản hồi thành công:

```json
{
  "token": "tok_email_W8sP2qvM6nY4",
  "scope": "org_42:order_notification"
}
```

Giải token là thao tác có rủi ro cao hơn: nó đưa dữ liệu gốc trở lại một hệ thống. Vì vậy, request phải mang danh tính dịch vụ, phạm vi tổ chức, lý do nghiệp vụ và đối tượng token; không được cho phép một dịch vụ tự khai “mình có quyền” trong body rồi tin ngay. Chính sách truy cập phải lấy từ danh tính đã xác thực và cấu hình được quản lý độc lập.

```http
POST /v1/tokens/resolve
Authorization: Bearer <short-lived-service-credential>
Content-Type: application/json

{
  "token": "tok_email_W8sP2qvM6nY4",
  "purpose": "send_order_notification",
  "request_id": "req_8127"
}
```

Luồng xử lý tối thiểu bên trong dịch vụ:

```text
tokenize(value, requester, purpose, tenant):
    assert authenticated(requester)
    assert policy.allows_collect_and_tokenize(requester, purpose, tenant)
    assert input_valid_for_field(value)
    token = "tok_" + cryptographically_secure_random_identifier()
    vault.store_unique(token, encrypt(value), tenant, purpose, retention_rule)
    audit.record("tokenize", requester, tenant, purpose, outcome="allowed")
    return token

detokenize(token, requester, purpose, tenant):
    assert authenticated(requester)
    record = vault.lookup_in_tenant(token, tenant)
    assert record.exists_and_not_expired()
    assert policy.allows_detokenize(requester, record, purpose)
    audit.record("detokenize", requester, tenant, purpose, outcome="allowed")
    return decrypt_in_protected_environment(record.encrypted_value)
```

Đây là **mã giả mô tả điểm kiểm soát**, chưa phải thư viện sẵn sàng vận hành. Hệ thống thực tế còn cần xử lý lỗi theo hướng từ chối mặc định (*fail closed*), ghi nhận cả truy cập bị từ chối, chống đoán token, giám sát bất thường, bảo vệ truy cập đồng thời và cơ chế mã hóa/quản lý khóa đạt yêu cầu. Tránh trả thông báo lỗi phân biệt quá chi tiết giữa “token có tồn tại” và “token thuộc chủ thể nào”, vì có thể tạo kênh dò dữ liệu.

### Quy tắc phân quyền thực dụng

- **Service-to-service authentication:** dùng danh tính dịch vụ và thông tin xác thực có thời hạn; không chia sẻ một khóa API toàn hệ thống.
- **Least privilege:** dịch vụ báo cáo chỉ đọc token thì không được giải token; dịch vụ gửi thông báo chỉ được giải loại thông tin phục vụ gửi.
- **ABAC/RBAC:** kết hợp vai trò với thuộc tính ngữ cảnh như tenant, môi trường, mục đích, loại trường, nguồn gọi và thời hạn.
- **Separation of duties:** tách quản trị ứng dụng, quản trị vault và quản trị khóa; tác vụ đặc quyền cần phê duyệt khi thích hợp.
- **Audit:** ghi ai, khi nào, token hoặc mã tham chiếu đã được bảo vệ, mục đích, kết quả và request ID; không ghi plaintext hay bí mật truy cập vào log.
- **Rate limiting và phát hiện bất thường:** hạn chế thử hàng loạt token hoặc số lượng yêu cầu giải token tăng đột biến.

## 7. Tokenization an toàn không dừng ở việc sinh token

### 7.1. Đủ ngẫu nhiên và không dự đoán được

Token dạng `USER-000001`, token tính từ số điện thoại hoặc token tạo bằng hàm random thông thường có thể dễ liệt kê. Nên tạo token với lượng ngẫu nhiên đủ lớn cho mô hình đe dọa, thường tối thiểu khoảng **128 bit entropy** cho định danh ngẫu nhiên có yêu cầu bảo mật cao, bằng CSPRNG; áp đặt ràng buộc duy nhất trong kho để kiểm soát va chạm. Dấu tiền tố mô tả loại token (như `tok_email_`) có thể hữu ích cho vận hành nhưng không nên chứa phần dữ liệu cá nhân gốc.

### 7.2. Tách vùng tin cậy

Dịch vụ nghiệp vụ, kho phân tích và token vault cần nằm trong các vùng quyền khác nhau. Nếu cùng một tài khoản kỹ thuật có thể đọc cơ sở dữ liệu nghiệp vụ và tải toàn bộ vault thì tokenization gần như mất tác dụng khi tài khoản đó bị xâm nhập.

Truyền dữ liệu phải qua kênh bảo mật thích hợp; dữ liệu gốc cần được mã hóa khi lưu trong vault; khóa cần quản lý riêng, có cơ chế luân chuyển và phục hồi theo chính sách. Các bản sao lưu vault cũng là tài sản nhạy cảm. Một sự cố mất vault có thể làm hệ thống mất khả năng giải token, vì vậy cần kế hoạch khả dụng và khôi phục được kiểm thử.

### 7.3. Tránh tạo khả năng liên kết ngoài ý muốn

Token ổn định có thể biến thành định danh theo dõi. Nếu hai đối tác cùng nhận `tok_customer_AAA` cho một người, họ có thể ghép dữ liệu dù không biết tên thật. Vì thế, cân nhắc token theo tenant, đối tác hoặc mục đích. Hạn chế công bố token toàn cục trong URL, công cụ phân tích, telemetry và hệ thống quảng cáo.

### 7.4. Phòng rò rỉ qua điểm đầu và điểm cuối

Tokenization không che được plaintext ở nơi nó vừa được nhập, nơi giải token hoặc trong bộ nhớ khi ứng dụng xử lý. Kiểm soát cần bao gồm trình duyệt, backend, hàng đợi, cache, tác vụ nền, email, log, APM và công cụ hỗ trợ khách hàng. Màn hình nhân viên chỉ nên hiển thị dữ liệu đã masking nếu không cần xem toàn bộ giá trị.

## 8. Các rủi ro và cách giảm thiểu

| Kịch bản | Vì sao có thể xảy ra | Biện pháp đề xuất |
| --- | --- | --- |
| Kẻ tấn công đọc được bảng đơn hàng chứa token | Dịch vụ nghiệp vụ bị xâm nhập | Token ngẫu nhiên khó đoán, vault tách biệt, không để dữ liệu gốc trong cùng bảng |
| Tài khoản dịch vụ gọi `detokenize` hàng loạt | Quyền cấp quá rộng hoặc khóa dịch vụ bị lộ | Giới hạn theo mục đích/trường/tenant, rate limit, cảnh báo và thu hồi quyền |
| Hai bên ghép hồ sơ bằng cùng một token | Token ổn định dùng xuyên hệ thống | Token hóa theo phạm vi và đánh giá rủi ro liên kết dữ liệu |
| Token xuất hiện trong URL, log hoặc công cụ bên thứ ba | Quy tắc logging và telemetry thiếu kiểm soát | Tránh đặt token nhạy cảm trong URL, lọc log, giới hạn truyền cho bên thứ ba |
| Kho ánh xạ hoặc khóa bị lộ | Vault không được cô lập hoặc vận hành sai | Mã hóa tại nơi lưu, quản lý khóa độc lập, phân quyền, giám sát, kiểm thử khôi phục |
| Dữ liệu gốc vẫn tồn tại trong cache và backup | Không kiểm kê toàn bộ vòng đời dữ liệu | Bản đồ luồng dữ liệu, chính sách TTL, quy trình xóa và xử lý backup |
| Token có cấu trúc đoán được | Sinh tuần tự hoặc giữ quá nhiều dữ liệu gốc | CSPRNG, kiểm tra va chạm, rà soát định dạng và kiểm thử khả năng liệt kê |
| Vault bị gián đoạn | Dịch vụ giải token phụ thuộc một điểm tập trung | Thiết kế HA, giới hạn phạm vi lỗi, khôi phục sau thảm họa, kế hoạch xử lý khi không truy xuất được |

Không đánh giá hiệu quả chỉ bằng việc “bảng dữ liệu không còn email”. Cần kiểm tra **kẻ tấn công giả định có quyền gì**, dữ liệu nào vẫn còn ở các điểm cuối, token có thể liên kết giữa nguồn dữ liệu nào và đường đi nào dẫn tới giải token.

## 9. Ví dụ thiết kế: Đặt hàng và thông báo giao hàng

Giả sử một nền tảng bán hàng cần lưu đơn hàng, cho khách tra cứu lịch sử mua sắm và gửi thông báo giao hàng. Chỉ dịch vụ thông báo được phép dùng địa chỉ email; kho phân tích chỉ cần thống kê số đơn theo nhóm khách.

**Thiết kế chưa giảm thiểu dữ liệu:** bảng đơn hàng giữ email, số điện thoại và địa chỉ đầy đủ; thông tin này bị sao chép sang phân tích, hệ thống chăm sóc và nhiều báo cáo. Mỗi bản sao phải được bảo vệ với mức tương ứng.

**Thiết kế có tokenization:**

1. Ứng dụng thu thập đúng thông tin cần thiết, hiển thị thông báo xử lý dữ liệu phù hợp và gửi trường nhạy cảm đến dịch vụ tokenization qua kênh được bảo vệ.
2. Vault giữ các ánh xạ và metadata về phạm vi xử lý. Dịch vụ đơn hàng chỉ nhận `customer_token`, `email_token` và thuộc tính giao dịch cần thiết.
3. Hệ thống phân tích sử dụng token theo phạm vi phân tích, cùng với dữ liệu đã được tổng hợp hoặc giảm chi tiết khi khả thi. Nó không có quyền giải token.
4. Khi cần gửi thông báo, dịch vụ gửi thông báo đã xác thực yêu cầu giải `email_token` trong phạm vi đơn hàng; kết quả chỉ dùng cho tác vụ gửi.
5. Khi hết thời hạn lưu giữ hoặc có yêu cầu hợp lệ của chủ thể dữ liệu, quy trình quản trị dữ liệu tìm các bản ghi liên quan, áp dụng điều kiện lưu giữ và xử lý cả ánh xạ, dữ liệu gốc, bản sao cùng token theo phạm vi cần thiết.

Ví dụ bảng nghiệp vụ:

```sql
CREATE TABLE orders (
    order_id         VARCHAR(40) PRIMARY KEY,
    customer_token   VARCHAR(120) NOT NULL,
    email_token      VARCHAR(120),
    created_at       TIMESTAMP NOT NULL,
    order_status     VARCHAR(30) NOT NULL
);

-- Dịch vụ đơn hàng chỉ tìm theo token, không lưu email gốc.
SELECT order_id, order_status
FROM orders
WHERE customer_token = :authorized_customer_token;
```

Lưu ý: token trong câu truy vấn là đầu vào đã được kiểm tra quyền của người yêu cầu, không phải giá trị tùy ý được tin tưởng chỉ vì nó có định dạng token. Cơ sở dữ liệu vẫn cần kiểm soát truy cập ở cấp tài khoản và bản ghi. Nếu bài toán yêu cầu tìm theo email, thiết kế phải quy định một điểm tra cứu được cấp quyền thay vì cho mọi dịch vụ truy cập vault.

**Giá trị đạt được:** sự cố lộ bảng `orders` làm lộ thông tin đơn hàng và các mối liên kết còn có thể suy ra từ token, nhưng không trực tiếp tiết lộ email gốc từ các cột đã token hóa. Mức giảm rủi ro thực tế phụ thuộc vào tính tách biệt của vault, quyền giải token và dữ liệu phụ trợ còn lại trong bảng.

## 10. Chia sẻ dữ liệu với bên thứ ba

Khi cung cấp dữ liệu cho đối tác vận chuyển, thanh toán, kiểm toán hoặc phân tích, cần phân biệt ba trường hợp:

- **Đối tác không cần nhận diện cá nhân:** ưu tiên dữ liệu tổng hợp hoặc đã được ẩn danh phù hợp, thay vì cung cấp token có thể dùng để theo dõi từng người.
- **Đối tác cần liên kết bản ghi nhưng không cần giá trị gốc:** có thể cấp token riêng cho đối tác, giới hạn phạm vi sử dụng và không cấp quyền giải token.
- **Đối tác cần thực hiện tác vụ đòi hỏi giá trị gốc:** cung cấp đúng trường cần thiết qua luồng được bảo vệ và ràng buộc mục đích, quyền truy cập, thời gian xử lý, lưu giữ và xóa dữ liệu.

Không xem việc gửi token là mặc nhiên an toàn để chia sẻ vô hạn. Một token cố định kết hợp thời gian, vị trí, lịch sử giao dịch hoặc nguồn thông tin bên ngoài có thể vẫn tái nhận diện được chủ thể. Với dịch vụ thanh toán, nên sử dụng cơ chế token do nhà cung cấp thanh toán có trách nhiệm vận hành khi phù hợp, thay vì tự xây kho thẻ thanh toán nếu không có nhu cầu và năng lực kiểm soát tương ứng.

## 11. Lưu giữ, thu hồi, chỉnh sửa và xóa dữ liệu

Vì token là tham chiếu, thay đổi dữ liệu gốc phải được xử lý bằng quy trình có quyền và có thể kiểm toán. Ví dụ đổi email có thể cập nhật ánh xạ hiện tại hoặc phát hành token mới tùy theo mục đích nghiệp vụ, quy tắc phạm vi và nguy cơ liên kết. Nếu token đã bị chia sẻ ra nhiều hệ thống, việc đổi hoặc thu hồi cần có quy trình đồng bộ để tránh tiếp tục dùng giá trị cũ.

Phân biệt ba hành động:

| Hành động | Tác động | Điều cần kiểm tra |
| --- | --- | --- |
| **Vô hiệu hóa token** | Không chấp nhận giải token hoặc sử dụng token trong luồng mới | Các bản sao token cũ có bị lạm dụng làm định danh hay không |
| **Xóa ánh xạ trong vault** | Không còn đường tra cứu giá trị gốc qua ánh xạ đã xóa | Giá trị gốc có còn trong nguồn khác, bản sao lưu hoặc cache không |
| **Xóa dữ liệu liên quan đến chủ thể** | Áp dụng yêu cầu xóa trên các hệ thống và bản sao thuộc phạm vi | Nghĩa vụ lưu giữ hợp lệ, chứng cứ xử lý và quy trình đối tác |

Một token không giải được nữa vẫn có thể xuất hiện trong các bản ghi giao dịch và vẫn có khả năng liên kết thông tin. Do đó, chính sách lưu giữ và xóa cần giải quyết cả **token lẫn dữ liệu gốc**. Với bản sao lưu không thể chỉnh sửa tức thời, cần xác định thời hạn lưu, cách cô lập, ngăn phục hồi dữ liệu đã xóa vào hệ thống hoạt động và quy trình xử lý khi khôi phục. Không hứa “xóa hoàn toàn” chỉ dựa trên thao tác xóa một dòng ánh xạ.

## 12. Tiêu chí lựa chọn và triển khai

Trước khi triển khai, đội sản phẩm, bảo mật và quản trị dữ liệu nên thống nhất:

1. **Trường và mục đích:** giá trị nào thực sự cần token hóa; giá trị nào nên bỏ thu thập hoặc tổng hợp ngay từ đầu?
2. **Phạm vi liên kết:** token có cần ổn định trong một phiên, một mục đích, một tenant hoặc một đối tác không?
3. **Nhu cầu giải token:** dịch vụ nào được phép xem giá trị gốc, vào thời điểm nào và để thực hiện hành động gì?
4. **Ranh giới bảo mật:** dữ liệu gốc đi qua những điểm nào; vault, khóa, log, cache và backup được bảo vệ ra sao?
5. **Hiệu năng và khả dụng:** tần suất token hóa/giải token, độ trễ, khả năng mở rộng, sự cố vault và phương án khôi phục?
6. **Vòng đời và quyền cá nhân:** làm thế nào tìm, cung cấp, sửa, thu hồi và xóa dữ liệu liên quan đến một chủ thể khi có yêu cầu hợp lệ?
7. **Đánh giá tác động quyền riêng tư:** token có tạo nguy cơ liên kết dữ liệu, suy đoán hành vi hoặc chia sẻ vượt mục đích không; các biện pháp giảm thiểu có đủ không?

Đối với hệ thống hiện hữu, nên lập bản đồ dữ liệu và luồng truy cập trước, sau đó chuyển từng nhóm trường sang tokenization bằng cơ chế tương thích có kiểm soát. Kiểm tra các dịch vụ gọi trực tiếp dữ liệu gốc, dữ liệu đã xuất ra báo cáo và tồn đọng trong log; nếu không, việc chuyển cột mới sang token có thể để lại bản sao nhạy cảm tại các hệ thống cũ.

### Tình huống tự đánh giá thiết kế

Một nhóm sản phẩm đề nghị dùng cùng một `customer_token` trong CRM, đơn hàng, quảng cáo và báo cáo đối tác vì thao tác liên kết sẽ dễ hơn. Đây là tín hiệu cần đánh giá lại mục đích và quyền liên kết: **một token toàn cục làm tăng khả năng hợp nhất hồ sơ cá nhân giữa các hệ thống**. Cách tiếp cận phù hợp hơn là đánh giá từng nhu cầu đối soát, cấp token theo phạm vi và chỉ cho phép dịch vụ được ủy quyền thực hiện phép nối khi có căn cứ và quyền thích hợp.

Một tình huống khác: đội phát triển đã thay số điện thoại trong cơ sở dữ liệu bằng token nhưng log API vẫn lưu request chứa số gốc. Kết luận đúng là việc token hóa **chưa giảm được rủi ro tương ứng cho toàn luồng dữ liệu**. Cần che hoặc loại trường nhạy cảm khỏi log, xử lý bản ghi cũ theo chính sách và kiểm tra thêm cache, hàng đợi, theo dõi lỗi cùng bản sao lưu.

## 13. Kết luận

Tokenization là cách **thay dữ liệu nhạy cảm bằng tham chiếu được quản lý**, nhờ đó các hệ thống không cần giá trị gốc có thể tiếp tục hoạt động mà không giữ thêm bản sao plaintext. Hiệu quả bảo vệ đến từ sự kết hợp giữa token khó đoán, kho ánh xạ/khóa an toàn, giới hạn quyền detokenization và phạm vi liên kết dữ liệu.

Trong chiến lược bảo vệ quyền riêng tư, hãy dùng tokenization cùng với **giảm thiểu thu thập, thông báo minh bạch, kiểm soát chia sẻ, lưu giữ có thời hạn, thực hiện quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư**. Token là một công cụ giảm rủi ro hữu ích; bản thân nó không chứng minh rằng dữ liệu đã được ẩn danh hay toàn bộ nghĩa vụ bảo vệ dữ liệu đã được đáp ứng.
