# Tokenize dữ liệu – Giảm quyền truy cập trực tiếp vào thông tin nhạy cảm

**Tokenize dữ liệu (data tokenization)** là kỹ thuật thay một giá trị dữ liệu nhạy cảm bằng **mã đại diện (token)** để những hệ thống không cần xem giá trị gốc vẫn có thể tham chiếu, lưu chuyển hoặc xử lý một phần nghiệp vụ. Thay vì phát tán số điện thoại, email, mã định danh hay thông tin thanh toán tới mọi service, hệ thống có thể giữ giá trị gốc trong một **vùng bảo vệ** và đưa các token đã được kiểm soát đến những nơi chỉ cần biết đối tượng tham chiếu.

Ví dụ, một nền tảng giao hàng có nhiều thành phần: đơn hàng, điều phối, kho hàng, thông báo, chăm sóc khách hàng và thống kê. Phần lớn các service chỉ cần biết **đơn nào liên quan đến người nhận nào**, không cần lưu số điện thoại đầy đủ. Một service chuyên trách quản lý kênh liên lạc có thể giữ số gốc và trả token cho các service còn lại. Khi thực sự cần gửi thông báo, hệ thống có quyền sẽ gọi một thao tác được ủy quyền, thay vì phân phối số điện thoại cho mọi consumer.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, tokenization là một biện pháp của **minimization truy cập**: sau khi kiểm kê và phân loại dữ liệu, xác định mục đích, phạm vi chia sẻ và mức cần thiết, ta giảm số người/service có thể đọc trực tiếp thông tin nhạy cảm. Nó phải đi cùng **masking, giới hạn thu thập, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử** trong toàn bộ vòng đời.

> **Điểm cốt lõi:** token không có giá trị thần kỳ. Nó chỉ làm giảm rủi ro khi thiết kế cấp phát, phạm vi, lưu trữ và đặc biệt là **quyền giải token (detokenization)** thật sự thu hẹp khả năng truy cập giá trị gốc.

## 1. Tokenize dữ liệu giải quyết vấn đề nào?

Giả sử một trường contactPhone được sao chép từ customer-service sang delivery-service, notification-service, analytics-service, queue, cache và log. Mỗi lần sao chép làm tăng số điểm cần phân quyền, bảo vệ bí mật, kiểm soát nhân sự và xóa dữ liệu khi hết mục đích.

**Tokenization** có thể đổi mô hình này: giá trị đầy đủ được quản lý tại một hệ thống chuyên trách; các service khác xử lý token hoặc sử dụng API tác vụ để hoàn thành nghiệp vụ.

| Trước tokenization | Sau tokenization được thiết kế đúng |
| --- | --- |
| Nhiều database đều có email/phone đầy đủ | Giá trị gốc tập trung trong phạm vi lưu được kiểm soát; nơi khác giữ token nếu cần. |
| Event truyền toàn bộ thông tin liên hệ | Event chủ yếu truyền reference hoặc token có phạm vi rõ. |
| Nhân viên hỗ trợ xem trực tiếp mọi số điện thoại | Giao diện hiển thị masked value; chỉ vai trò có mục đích hợp lệ mới xem đầy đủ. |
| Analytics join trên email thật | Có thể dùng token theo phạm vi cho phép, hoặc dùng dữ liệu tổng hợp ít chi tiết hơn. |
| Job gửi tin nhận cả số điện thoại và template | Service chuyên trách thực hiện gửi theo token, hạn chế tiết lộ số gốc. |
| Mỗi bản sao phải giữ và xóa nhiều thuộc tính nhạy cảm | Ít bản sao dữ liệu gốc hơn; vẫn cần quản trị token, mapping và các bản sao còn tồn tại. |

**Mục đích ưu tiên là giảm quyền truy cập**, không phải tăng số hệ thống có thể ghép nối danh tính qua một mã chung. Nếu tạo một token cố định dùng khắp doanh nghiệp, nhiều service có thể cùng theo dõi một người dù không nhìn thấy số điện thoại.

## 2. Tokenization khác hashing, masking và encryption

Thuật ngữ token dễ bị dùng lẫn với nhiều cơ chế khác. Đặc biệt, “token” ở đây là **mã đại diện dữ liệu**, không phải token từ vựng của mô hình ngôn ngữ hoặc access token dùng để xác thực API.

| Kỹ thuật | Bản chất | Khả năng lấy lại dữ liệu gốc | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| **Data tokenization** | Thay giá trị bằng token có mapping hoặc cơ chế giải được kiểm soát | Có thể, tùy kiến trúc; một số thiết kế không hỗ trợ hoàn nguyên | Token có thể cho phép liên kết hoặc bị giải bởi dịch vụ quá quyền. |
| **Masking** | Che một phần giá trị khi hiển thị hoặc tạo bản dùng hạn chế | Bản gốc vẫn có thể tồn tại ở nơi khác | Masking UI không loại dữ liệu gốc khỏi API, DB hoặc log. |
| **Redaction** | Loại/bôi bỏ phần nội dung khỏi bản dẫn xuất | Không thể lấy lại từ bản đã xử lý đúng nếu không có nguồn khác | PDF, ảnh, OCR và metadata có thể còn lớp nội dung chưa loại. |
| **Encryption** | Biến đổi dữ liệu bằng thuật toán mật mã và khóa | Giải mã được khi có khóa hợp lệ | Không tự thu hẹp ai có quyền giải mã; cần quản lý khóa và quyền. |
| **Hashing** | Tạo giá trị băm từ dữ liệu | Về nguyên tắc không giải ngược trực tiếp, nhưng có thể dò đoán | Email/phone ít entropy có thể bị đoán bằng dictionary/brute force; hash cố định cho phép liên kết. |
| **Pseudonymization** | Thay hoặc tách định danh trực tiếp để khó gắn với người khi không có thông tin phụ | Có thể liên kết lại qua thông tin bổ sung | Không mặc nhiên là anonymization; cần bảo vệ bảng ánh xạ và khóa. |
| **Anonymization** | Xử lý để không còn khả năng xác định cá nhân theo tiêu chí áp dụng | Không còn khả năng tái nhận diện ở mức cần thiết | Không thể tự tuyên bố chỉ vì đã tạo token, mask hoặc hash. |

**Tokenization thường là một hình thức bút danh hóa**, tùy thiết kế và ngữ cảnh. Ngay cả khi token trông như chuỗi ngẫu nhiên, token có thể liên kết nhiều giao dịch của cùng một cá nhân, hoặc có thể được giải về dữ liệu gốc. Vì vậy nó thường vẫn cần được phân loại và quản trị theo chính sách bảo vệ dữ liệu.

### Trường hợp không nên tạo token

Nếu service chỉ cần **số đơn hàng đã xử lý theo tháng**, tạo token cho từng email để service đó tiếp tục theo dõi khách hàng là dư thừa. Dùng aggregation và loại bỏ dữ liệu cá nhân khỏi luồng mới là cách tối thiểu hóa tốt hơn. Nếu không cần tra cứu lại giá trị gốc hoặc không cần liên kết bản ghi, nên xem xét **không giữ định danh ở consumer** thay vì token hóa mọi thứ.

## 3. Thành phần của hệ thống tokenization

Một thiết kế thông dụng gồm:

| Thành phần | Trách nhiệm | Điều cần bảo vệ |
| --- | --- | --- |
| **Sensitive data source** | Cung cấp giá trị đã được phép thu thập/xử lý | Xác thực nguồn, mục đích và độ cần thiết trước khi nhận. |
| **Tokenizer / token service** | Cấp token trong namespace và phạm vi được duyệt | Input validation, authorization, chống lạm dụng tạo token. |
| **Token vault** | Lưu mapping token ↔ dữ liệu gốc (trong kiến trúc vault-based) | Quyền hẹp, mã hóa, key management, audit, backup và xóa. |
| **Token registry / metadata** | Lưu scope, owner, purpose, expiry, version, trạng thái | Không phát tán danh mục có thể liên kết người dùng. |
| **Detokenization gateway** | Kiểm tra ai có thể nhận giá trị gốc | Actor, action, purpose, recipient, field, môi trường và giới hạn kết quả. |
| **Consumer** | Xử lý token cho chức năng đã được phép | Không tự yêu cầu toàn văn khi nhiệm vụ chỉ cần reference. |
| **Policy decision point** | Đưa ra quyết định có cấp/giải/chia sẻ token không | Policy version, nguồn nhãn có thẩm quyền và thông tin ngữ cảnh. |
| **Audit/monitoring** | Ghi hành động, tỷ lệ lỗi, bất thường và vòng đời | Log metadata tối thiểu; không lưu input hoặc output nhạy cảm. |

Không phải mọi kiến trúc đều có token vault rõ ràng. Một số thiết kế **vaultless** sử dụng phép biến đổi mật mã có khóa; chúng có đặc tính vận hành và bề mặt rủi ro riêng. Không được mặc định mọi cơ chế được tiếp thị là tokenization đều có cùng mức chống liên kết hoặc cùng quyền truy xuất.

## 4. Luồng tokenization theo hướng giảm truy cập

~~~mermaid
flowchart TD
    A["Kênh thu thập đã được phép"] --> B["API kiểm tra necessity, mục đích và quyền"]
    B --> C["Token service trong vùng bảo vệ"]
    C --> V["Vault lưu dữ liệu gốc + mapping, mã hóa và giới hạn quyền"]
    C --> T["Trả token + metadata phạm vi"]
    T --> O["Order service chỉ lưu token"]
    T --> Q["Event/queue DTO tối thiểu"]
    Q --> D["Delivery service dùng token"]
    Q --> N["Notification service dùng token"]
    D --> G["Gateway thực hiện thao tác được ủy quyền"]
    N --> G
    G --> P{"Actor + purpose + action + scope hợp lệ?"}
    P -->|Không| X["Từ chối, audit tối thiểu"]
    P -->|Có| V
    V --> Z["Trả giá trị tối thiểu hoặc thực thi tác vụ tại vùng tin cậy"]
    Z --> L["Audit không chứa dữ liệu gốc"]
    V --> R["Retention, thu hồi và xóa mapping có kiểm chứng"]
~~~

**Thực hiện thay cho tiết lộ** thường là lựa chọn tốt hơn detokenize cho mọi consumer. Ví dụ notification-service gửi lệnh “gửi thông báo theo contactToken” tới gateway; gateway có thể chuyển tiếp đến kênh gửi hợp lệ mà không trả số điện thoại đầy đủ cho notification-service.

Nếu một service cần detokenize, cần chứng minh **vì sao nó phải đọc giá trị gốc** và giới hạn thời gian, phạm vi trả về, người nhận, quyền kiểm tra và khả năng lưu bản sao mới.

## 5. Các kiểu token: random, deterministic và scoped

Không nên chọn cách sinh token chỉ dựa trên việc muốn chuỗi ngắn hoặc dễ nhớ.

| Kiểu | Tính chất | Trường hợp cần cân nhắc |
| --- | --- | --- |
| **Random opaque token** | Mã khó đoán, không tự mang dữ liệu gốc | Khi cần reference ổn định trong phạm vi giới hạn. |
| **Deterministic token** | Cùng đầu vào và cùng tham số/phạm vi tạo cùng token | Có thể hỗ trợ join/dedup, nhưng tăng khả năng liên kết. |
| **Scoped token** | Token phụ thuộc tenant, consumer, purpose hoặc domain | Giảm khả năng các hệ thống nối dữ liệu ngoài mục đích. |
| **Rotatable token** | Có thể phát lại mã đại diện mới và quản trị mapping cũ | Khi cần giảm tác động rò rỉ hoặc thay đổi phạm vi. |
| **Time-bound token** | Chỉ được dùng trong thời gian hoặc nghiệp vụ cụ thể | Cho những giao dịch ngắn hoặc quyền truy xuất có hạn. |
| **Format-constrained token** | Có cấu trúc phù hợp với hệ thống cũ | Cần đánh giá không gian mã, khả năng đoán/đụng và giả định định dạng. |

### Random token

Một token có thể được cấp bằng bộ sinh số ngẫu nhiên mật mã với đủ entropy, kiểm tra tính duy nhất và lưu mapping trong vault. **Không tạo token nhạy cảm bằng số tăng dần, timestamp đơn thuần hoặc chuỗi dễ dự đoán.** Random token giúp tránh suy đoán giá trị gốc từ hình thức nhưng không tự giải quyết mọi nguy cơ liên kết hoặc lạm dụng API.

### Deterministic token

Nếu dùng cùng token cho một email trên nhiều hệ thống, đối tác có thể nhận ra các bản ghi thuộc cùng một chủ thể mà không biết email. Điều này có thể cần cho một mục đích join được duyệt, nhưng tạo **linkability** và khả năng theo dõi. Nên giới hạn phạm vi hoặc dùng token riêng theo domain/purpose.

### Token có phạm vi

Ví dụ cùng contact point gốc có thể mang:

~~~text
support-service:      tok_support_opaque_A
delivery-service:     tok_delivery_opaque_B
external-processor:   tok_partner_opaque_C
~~~

Các giá trị mang tính minh họa. Trong thiết kế thật, không dựa vào tiền tố chuỗi để xác định quyền: **scope và quyền phải được kiểm tra từ metadata/phía server đáng tin cậy**, không chỉ từ token do client truyền. Mapping xuyên scope, nếu có, phải được kiểm soát và có bằng chứng nghiệp vụ.

## 6. Quyết định những trường nào đáng token hóa

Tokenization cũng là một hoạt động xử lý dữ liệu. Trước khi triển khai cần xác định:

1. Dữ liệu gốc có thực sự cần được thu thập hay có thể **bỏ hoàn toàn**?
2. Consumer chỉ cần **reference, trạng thái hoặc phép kiểm tra** hay thực sự cần giá trị đầy đủ?
3. Có cần cùng token giữa nhiều giao dịch hay nên phát token khác theo từng phạm vi?
4. Dữ liệu thuộc category nào và sensitivity bao nhiêu theo chính sách?
5. Ai được token hóa, tra cứu, detokenize, đổi và thu hồi?
6. Các service có thể hoàn thành tác vụ qua API chuyên trách mà không cần nhận plaintext không?
7. Token và mapping sẽ được giữ trong bao lâu, theo retention trigger nào?
8. Khi người dùng sửa/xóa thông tin hoặc purpose kết thúc, các token cũ có còn được dùng không?

| Dữ liệu hoặc nhu cầu | Giải pháp thường cần cân nhắc | Điều cần tránh |
| --- | --- | --- |
| Service chỉ cần biết đơn thuộc cùng người nhận | Scoped contact token hoặc opaque reference | Copy email/phone vào mọi bảng. |
| Gửi thông báo giao hàng | API gửi theo token từ service có quyền | Trả số điện thoại cho mọi worker thông báo. |
| Tính số đơn theo ngày | Aggregation không chứa định danh | Tạo token ổn định cho mỗi người chỉ để đếm. |
| Hiển thị kênh liên hệ cho nhân viên | Masked view và quyền reveal riêng nếu thật sự cần | Frontend nhận plaintext rồi dùng CSS che lại. |
| Dữ liệu thẻ/thanh toán | Cơ chế token của nhà cung cấp phù hợp và phạm vi được duyệt | Tự tạo chuỗi token rồi giả định đáp ứng tiêu chuẩn thanh toán. |
| Token truy cập API bị lộ trong log | Loại bí mật khỏi log và xử lý sự cố | “Tokenize” một access token lộ mà không xử lý bí mật gốc. |

Nếu liên quan hệ thống thanh toán, cần đánh giá yêu cầu của nhà cung cấp và các chuẩn/quy định hiện hành với chuyên gia tương ứng. Không tuyên bố một triển khai tokenization tùy ý làm hệ thống tự đạt chứng nhận tuân thủ.

## 7. Detokenization: ranh giới quyền quan trọng nhất

**Detokenization** là thao tác trả hoặc sử dụng lại giá trị gốc từ token. Đây thường là điểm rủi ro cao nhất: nếu ai cũng gọi được API giải token, tokenization gần như chỉ là một lớp tra cứu gián tiếp, không giảm thực chất khả năng tiếp xúc dữ liệu.

Một quyết định detokenize cần xét đủ các điều kiện:

| Điều kiện | Ví dụ câu hỏi |
| --- | --- |
| **Identity** | Ai hoặc service nào thực hiện yêu cầu, đã được xác thực chưa? |
| **Authorization** | Principal này có quyền đọc trường gốc hay chỉ có quyền dùng token? |
| **Purpose** | Tác vụ hiện tại là gửi thông báo, hỗ trợ được giao hay mục đích khác? |
| **Resource ownership** | Token có thuộc khách hàng/đơn/ticket trong phạm vi actor được xử lý? |
| **Recipient** | Kết quả sẽ gửi cho service/người/đối tác nào? |
| **Field scope** | Có cần toàn bộ dữ liệu hay chỉ phần đã mask/trạng thái? |
| **Token scope** | Token có đúng tenant, domain, môi trường và mục đích cấp? |
| **Lifetime/status** | Token còn hiệu lực, có bị thu hồi hoặc đến hạn xóa không? |
| **Request context** | Có bất thường, bị giới hạn tần suất hoặc cần phê duyệt bổ sung không? |
| **Policy version** | Chính sách hiện hành cho phép hành động này không? |

### Phân tách quyền thao tác

Không nên cấp một quyền TOKEN_ALL để mọi service có thể tạo token, liệt kê mapping, giải token, export hàng loạt và xóa tùy ý.

| Quyền minh họa | Tác vụ được phép | Giới hạn |
| --- | --- | --- |
| TOKEN_CREATE | Tạo token từ dữ liệu hợp lệ cho purpose xác định | Chỉ với loại dữ liệu và nguồn được duyệt. |
| TOKEN_RESOLVE_MASKED | Nhận giá trị đã che hoặc metadata trạng thái | Không được suy ra toàn bộ plaintext qua nhiều yêu cầu. |
| TOKEN_USE_FOR_ACTION | Yêu cầu gateway thực hiện tác vụ trên dữ liệu gốc | Không trả plaintext cho consumer. |
| TOKEN_DETOKENIZE | Xem giá trị gốc trong phạm vi đã được duyệt | Quyền đặc biệt, audit, purpose, giới hạn kết quả. |
| TOKEN_REVOKE | Thu hồi liên kết hoặc quyền dùng token | Không tự xóa nhầm hồ sơ đang có nghĩa vụ giữ. |
| TOKEN_ADMIN | Quản trị chính sách và mapping | Tách nhiệm vụ, giám sát quyền đặc quyền. |

Người có quyền xem một mã token trong log **không được mặc nhiên có quyền lấy giá trị gốc**. Tương tự, một service được phép gửi tin nhắn có thể chỉ cần thực hiện thao tác gửi, không cần nhận số điện thoại.

## 8. Thiết kế API tokenization không làm lộ dữ liệu gốc

Một API minh họa có thể chia thành ba loại endpoint hoặc hành động:

1. **Create token:** thực hiện trong phạm vi nội bộ được ủy quyền, sau khi kiểm tra dữ liệu gốc đã được phép nhận.
2. **Use token:** thực hiện nghiệp vụ bằng reference, không trả plaintext nếu không cần.
3. **Detokenize:** hành động đặc quyền, kiểm tra thêm quyền/ngữ cảnh và log an toàn.

### Ví dụ cấp token

~~~json
{
  "purposeRef": "DELIVERY_CONTACT",
  "tenantRef": "tenant-17",
  "scopeRef": "delivery-service",
  "fieldType": "PHONE",
  "sourceRecordRef": "contact-point-opaque-8"
}
~~~

Khi có nguồn gốc trong SoR, tốt hơn nên chuyển **sourceRecordRef đã kiểm tra quyền** tới service có thẩm quyền thay vì gửi lại số điện thoại qua request. Nếu cần nhận plaintext lần đầu, endpoint thu thập phải riêng biệt và kiểm soát hạn chế, không lưu giá trị thô vào access log.

### Ví dụ response chỉ có token

~~~json
{
  "tokenRef": "tok_delivery_opaque_B",
  "tokenType": "CONTACT_POINT",
  "scopeRef": "delivery-service",
  "purposeRef": "DELIVERY_CONTACT",
  "status": "ACTIVE",
  "vocabularyRef": "DATA_LABELS@2.0",
  "sensitivity": "CONFIDENTIAL"
}
~~~

### Ví dụ API tác vụ không trả số gốc

~~~json
{
  "action": "SEND_DELIVERY_NOTICE",
  "tokenRef": "tok_delivery_opaque_B",
  "orderRef": "ORD-204",
  "templateRef": "DELIVERY_DELAY_NOTICE",
  "purposeRef": "DELIVERY_CONTACT"
}
~~~

**Các trường purposeRef hay scopeRef do client gửi chỉ là dữ kiện yêu cầu**, không phải bằng chứng cho phép. Server phải đối chiếu với principal, đơn hàng, kênh liên lạc, policy và nguồn dữ liệu có thẩm quyền. Cần giới hạn template, recipient và nội dung thông báo để không biến API “send by token” thành công cụ spam hoặc lộ thông tin.

## 9. Token vault và kiểm soát dữ liệu gốc

Nếu dùng vault-based tokenization, vault là nơi tập trung rủi ro và phải được quản trị tương ứng.

### Yêu cầu thiết kế

- **Phân vùng:** theo tenant, môi trường và phạm vi nghiệp vụ; tránh dùng chung mapping không cần.
- **Phân quyền:** chỉ một số service hoặc luồng được quyền ghi giá trị gốc/đọc mapping; người vận hành không mặc định đọc plaintext.
- **Mã hóa:** bảo vệ dữ liệu khi lưu/truyền; quản lý và xoay khóa theo quy trình phù hợp.
- **Không ghi bí mật ra log:** request body, lỗi, exception, tracing và audit không chứa dữ liệu gốc.
- **Rate limiting và detection:** phát hiện lượng detokenize bất thường hoặc liệt kê token.
- **High availability và sự cố:** thiết kế vận hành để không mở rộng quyền trong chế độ degraded.
- **Backup/restore:** backup vault chứa giá trị nhạy cảm, cần quyền/retention và đối soát sau restore.
- **Data lineage:** biết mapping phục vụ dữ liệu nguồn nào và consumer nào đang giữ token.
- **Retention/deletion:** khi mục đích hoặc nghĩa vụ kết thúc, mapping và bản sao được xử lý có kiểm chứng.

**Vault tập trung không có nghĩa an toàn mặc định.** Nó giảm số điểm giữ plaintext, nhưng có thể trở thành mục tiêu hấp dẫn. Sự cố token service có thể ảnh hưởng nhiều nghiệp vụ; cần phân đoạn, rào chắn quyền, phát hiện truy cập bất thường và kế hoạch khôi phục.

## 10. Vaultless, định dạng và rủi ro tạo token đoán được

Một số hệ thống dùng phép biến đổi có khóa để tạo token mà không giữ bảng mapping theo từng giá trị. Lựa chọn này có thể phù hợp trong các kiến trúc nhất định nhưng cần đánh giá mật mã và quyền sử dụng khóa chuyên biệt.

### Những điều cần phân biệt

1. **Không có vault không đồng nghĩa không còn bí mật:** khóa, cấu hình hoặc service giải token vẫn là tài sản nhạy cảm.
2. **Format-preserving transformation** có thể tạo đầu ra cùng hình thức với số gốc, nhưng không mặc nhiên an toàn trước đoán, liên kết hoặc lặp lại.
3. **Đầu vào entropy thấp** như số điện thoại, mã bưu chính hoặc ngày sinh không nên chỉ hash trực tiếp rồi gọi là token an toàn.
4. **Mã token ngắn dễ dò** có thể bị liệt kê nếu API lookup thiếu authorization và rate limit.
5. **Kết quả deterministic** có thể cho phép so sánh bản ghi giữa các hệ thống, kể cả khi không giải được giá trị gốc.

Không tự phát minh thuật toán mật mã cho tokenization. Nếu dùng cơ chế mật mã, cần thiết kế và thư viện đã được đánh giá, quản lý khóa đúng, threat model và kiểm thử phù hợp. Những giá trị dễ đoán, đặc biệt khi kết hợp với API phản hồi khác nhau cho token hợp lệ/không hợp lệ, có thể làm lộ thông tin qua đường suy đoán.

## 11. Metadata và policy cho token có phạm vi

Một hệ thống tokenization cần lưu metadata đủ dùng để áp dụng chính sách mà không sao chép giá trị gốc sang catalog khác. Ví dụ YAML dưới đây là **cấu trúc minh họa**, không phải cấu hình dùng trực tiếp cho sản phẩm.

~~~yaml
dataTokenizationPolicy:
  policyId: CONTACT_TOKENIZATION
  version: "2.0"
  ownerRole: data_security
  businessPurposeRefs:
    - DELIVERY_CONTACT
    - SUPPORT_RESPONSE
  labelVocabularyRef: DATA_LABELS@2.0
  sourceOfRecordRef: contact-service

  tokenNamespaces:
    - id: DELIVERY_CONTACT_TOKENS
      scopeBy: [tenant, consumer, purpose]
      tokenKind: RANDOM_OPAQUE
      sourceCategory: CONTACT_DATA
      sensitivity: CONFIDENTIAL
      resolutionActions:
        - SEND_APPROVED_MESSAGE
      allowPlaintextReturn: false

    - id: SUPPORT_REVEAL_TOKENS
      scopeBy: [tenant, assigned_ticket]
      tokenKind: RANDOM_OPAQUE
      sourceCategory: CONTACT_DATA
      sensitivity: CONFIDENTIAL
      resolutionActions:
        - RESOLVE_MASKED
        - REVEAL_WHEN_APPROVED
      privilegedRevealPolicyRef: SUPPORT_CONTACT_REVEAL

  vault:
    encryptionPolicyRef: SENSITIVE_VAULT_ENCRYPTION
    accessPolicyRef: TOKEN_VAULT_ACCESS
    auditPolicyRef: TOKEN_USAGE_AUDIT
    backupPolicyRef: TOKEN_VAULT_BACKUP

  lifecycle:
    tokenRetentionPolicyRef: CONTACT_TOKEN_RETENTION
    mappingRetentionPolicyRef: CONTACT_SOURCE_RETENTION
    revokeOnSourceDeletion: true
    revokeOnPurposeEnd: true
    reconcileCopiesPolicyRef: TOKEN_LINEAGE_RECONCILIATION

  enforcement:
    denyUnknownToken: true
    denyCrossTenantResolution: true
    denyCrossScopeResolution: true
    requireAuthorizedPurpose: true
    requireFieldLevelAuthorization: true
    rateLimitPolicyRef: TOKEN_RESOLUTION_RATE_LIMIT
    logMode: METADATA_ONLY

  reviewTriggers:
    - new_consumer
    - new_purpose
    - new_sensitive_category
    - cross_border_recipient
    - source_record_changed
    - data_retention_changed
~~~

Các reference chỉ có ý nghĩa khi có registry, quyết định và enforcement thực sự. Ví dụ revokeOnSourceDeletion là yêu cầu chính sách, **không tự chứng minh các token và bản sao đã bị vô hiệu hóa hoặc xóa**. Với một số hồ sơ có nghĩa vụ lưu giữ, hành động phù hợp có thể là hạn chế quyền và xử lý có phạm vi thay vì xóa ngay mọi mapping.

### Metadata catalog cho một token

~~~yaml
tokenAsset:
  tokenRef: tok_delivery_opaque_B
  tokenNamespace: DELIVERY_CONTACT_TOKENS
  sourceAssetRef: contact-point-opaque-8
  tenantRef: tenant-17
  consumerRef: delivery-service
  purposeRef: DELIVERY_CONTACT
  sourceCategory: CONTACT_DATA
  sensitivity: CONFIDENTIAL
  vocabularyRef: DATA_LABELS@2.0
  createdAt: "2026-11-30T09:00:00Z"
  lifecycleState: ACTIVE
  retentionPolicyRef: CONTACT_TOKEN_RETENTION
  tokenPolicyRef: CONTACT_TOKENIZATION@2.0
  lineageRef: DELIVERY_CONTACT_TOKEN_COPIES
  lastReviewedAt: "2026-11-30T09:05:00Z"
~~~

TokenRef, sourceAssetRef và tenantRef đều có thể giúp liên kết hồ sơ nên không mặc nhiên là PUBLIC. Catalog cần có quyền xem metadata riêng và không lưu giá trị contact thực.

## 12. Ví dụ pseudocode cấp token và sử dụng an toàn

Mã giả sau nhấn mạnh kiểm tra thẩm quyền và tránh trả dữ liệu gốc. Nó không thay thế triển khai thật về xác thực, mã hóa, giao dịch, chống replay hay xử lý lỗi.

~~~text
function issueContactToken(actor, contactPointRef, consumerRef, purposeRef):
    assertAuthenticated(actor)
    contact = trustedContactSoR.getAuthorizedRecord(actor, contactPointRef)
    assertApprovedPurpose(actor, purposeRef, contact)
    assertAllowedConsumerAndScope(actor, consumerRef, purposeRef, contact.tenant)

    token = secureRandomOpaqueToken()
    while trustedVault.hasCollision(token):
        token = secureRandomOpaqueToken()

    trustedVault.storeMapping({
        tokenRef: token,
        sourceRef: contactPointRef,
        scope: { tenant: contact.tenant, consumer: consumerRef,
                 purpose: purposeRef },
        encryptedValueRef: trustedVault.protect(contact.value),
        policyRef: "CONTACT_TOKENIZATION@2.0",
        status: "ACTIVE"
    })

    safeAudit("TOKEN_CREATED", token, purposeRef, consumerRef)
    return { tokenRef: token, scopeRef: consumerRef }

function sendNoticeUsingToken(actorService, tokenRef, orderRef, templateRef):
    assertAuthenticatedService(actorService)
    order = trustedOrders.getAuthorizedOrder(actorService, orderRef)
    mapping = trustedVault.getTokenMetadata(tokenRef)

    if mapping is null or mapping.status != "ACTIVE":
        deny("UNKNOWN_OR_REVOKED_TOKEN")
    if mapping.scope.tenant != order.tenant:
        deny("TENANT_SCOPE_MISMATCH")
    if mapping.scope.consumer != actorService.identity:
        deny("CONSUMER_SCOPE_MISMATCH")
    if mapping.scope.purpose != "DELIVERY_CONTACT":
        deny("PURPOSE_SCOPE_MISMATCH")
    if not trustedPolicy.canSendNotice(actorService, order, mapping, templateRef):
        deny("NOT_AUTHORIZED")

    trustedNotificationGateway.sendFromVault(
        tokenRef, approvedTemplate = templateRef, orderRef = orderRef
    )
    safeAudit("TOKEN_USED_FOR_NOTICE", tokenRef, orderRef, templateRef)
    return { status: "ACCEPTED" }
~~~

Trong thực tế, không nhất thiết lưu nhiều bản encryptedValue cho cùng contact point: vault có thể giữ **một bản gốc được kiểm soát** và nhiều mapping/token theo scope. Thiết kế cụ thể phụ thuộc availability, tính nhất quán, yêu cầu xóa và khả năng xác thực giữa các service.

Với tình huống giao hàng, việc có orderRef không chứng minh actor có quyền liên hệ người nhận. Phải kiểm tra trạng thái đơn, phạm vi nhiệm vụ, giới hạn tần suất và template phù hợp. Token không được dùng làm cơ chế **xác thực thay thế** cho kiểm tra quyền nghiệp vụ.

## 13. Rủi ro linkability và khả năng tái nhận diện

Token hóa có thể giảm truy cập trực tiếp giá trị gốc nhưng vẫn cho phép nhận ra các hoạt động thuộc cùng một chủ thể.

### Các tình huống dễ liên kết

| Thiết kế | Rủi ro | Cách giảm |
| --- | --- | --- |
| Một token dùng trong tất cả service | Ghép hành vi mua sắm, hỗ trợ, giao hàng và quảng cáo | Token theo purpose/consumer hoặc không gửi định danh nếu không cần. |
| Token deterministic từ email/phone | So sánh token giữa nhiều bản ghi | Giới hạn scope và đánh giá nhu cầu join. |
| Token xuất hiện cùng mã đơn và timestamp | Khả năng liên kết với dữ liệu ngoài hệ thống | Giảm metadata, phân quyền log, hạn chế export. |
| API trả khác nhau khi token tồn tại | Enumeration và membership inference | Kiểm tra quyền trước, phản hồi phù hợp và giới hạn lạm dụng. |
| Analytics giữ mapping từ nhiều nguồn | Có thể tái tạo profile cá nhân | Hạn chế purpose, tránh mapping toàn cục và dùng aggregation. |
| Log chứa token cùng địa chỉ IP và userId | Truy vết cá nhân dù không có plaintext | Giữ log tối thiểu, hạn chế quyền, retention. |

**Token vẫn có thể là dữ liệu liên quan tới cá nhân**, đặc biệt khi một bên có khả năng dùng mapping, kết hợp nguồn hoặc theo dõi chuỗi sự kiện. Vì vậy không nên mặc định hạ nhãn từ CONFIDENTIAL xuống PUBLIC khi thay email bằng token.

### Token không tự là “anonymous ID”

Ví dụ một tập dữ liệu chỉ còn token khách hàng, danh sách địa điểm giao hàng và thời gian mua hàng. Dù đã bỏ tên/email, chuỗi sự kiện vẫn có thể nhận diện hoặc suy ra hoạt động cá nhân qua kết hợp nguồn. Cần đánh giá **bản dẫn xuất và người nhận cụ thể** trước khi nói dữ liệu đã được ẩn danh.

## 14. Token trong API, message queue, cache và log

Một lợi ích lớn của tokenization là giảm plaintext trong hệ thống phân tán, nhưng chính token cũng có vòng đời và rủi ro.

| Vị trí | Thiết kế phù hợp | Điều cần cảnh giác |
| --- | --- | --- |
| **API response** | Chỉ trả token hoặc masked value theo quyền | Frontend vẫn nhận toàn plaintext trong trường ẩn rồi mới che. |
| **Event/queue** | Token theo scope và thông tin nghiệp vụ tối thiểu | Consumer mới dùng token sai mục đích hoặc DLQ giữ mã quá hạn. |
| **Cache** | Cache reference/metadata khi cần, có TTL và invalidation | Cache plaintext sau detokenize không được bảo vệ hoặc không xóa. |
| **Search index** | Không index giá trị gốc nếu chỉ cần reference | Snippet, OCR output, bộ lọc tìm kiếm vẫn chứa dữ liệu nhạy cảm. |
| **Analytics** | Aggregate trước khi chia sẻ; token cho join chỉ khi có căn cứ | Token cố định tạo tracking vượt mục đích. |
| **Access/debug log** | Ghi action, outcome, policyRef, tokenRef đã cân nhắc | Log token như mật khẩu; lộ token kèm API không kiểm tra quyền. |
| **CSV/PDF export** | Token theo phạm vi export hoặc bản đã bỏ định danh khi phù hợp | Token toàn cục làm file dễ kết hợp với nguồn khác. |
| **External partner** | Token có scope riêng, hợp đồng xử lý và expiry | Đối tác giải token ngoài mục đích hoặc giữ lâu hơn. |

### Ví dụ audit tối thiểu

~~~json
{
  "event": "token_action_evaluated",
  "action": "SEND_APPROVED_MESSAGE",
  "tokenRef": "tok_delivery_opaque_B",
  "purposeRef": "DELIVERY_CONTACT",
  "principalRef": "notification-worker",
  "policyRef": "CONTACT_TOKENIZATION@2.0",
  "decision": "ALLOW",
  "correlationRef": "req-078"
}
~~~

Không ghi plaintext, key, mã OTP hoặc secret. Nếu token bản thân có quyền sử dụng rộng hoặc có thể được đem đi replay, **ngay cả tokenRef cũng cần được hạn chế hoặc thay bằng tham chiếu kiểm toán an toàn hơn**. Audit phải có retention và quyền riêng, không mặc định công khai.

## 15. Token lifecycle: phát hành, sử dụng, thu hồi và xóa

Tokenization chỉ bền vững nếu quản trị được cả token lẫn mapping.

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ACTIVE: Purpose và scope được duyệt
    REQUESTED --> REJECTED: Không đủ quyền / không cần
    ACTIVE --> ROTATING: Đổi mã theo chính sách
    ROTATING --> ACTIVE: Mã mới được cấp và consumer đồng bộ
    ACTIVE --> REVOKED: Thu hồi quyền sử dụng
    ACTIVE --> EXPIRED: Hết thời hạn được phép
    REVOKED --> DISPOSITION_REVIEW: Đánh giá mapping và bản sao
    EXPIRED --> DISPOSITION_REVIEW: Đánh giá mapping và bản sao
    DISPOSITION_REVIEW --> RETAINED_UNDER_HOLD: Hold/nghĩa vụ hợp lệ
    RETAINED_UNDER_HOLD --> DISPOSITION_REVIEW: Dỡ hold / review
    DISPOSITION_REVIEW --> DISPOSED: Xử lý các đích và xác minh
    REJECTED --> [*]
    DISPOSED --> [*]
~~~

### Thu hồi token khác xóa giá trị gốc

- **Revocation:** ngăn token tiếp tục được chấp nhận hoặc giải trong một phạm vi.
- **Detokenization disabled:** chặn trả giá trị gốc, nhưng mapping có thể vẫn tồn tại vì nghĩa vụ/vòng đời.
- **Mapping deletion:** loại liên kết token ↔ giá trị gốc trong vault theo chính sách.
- **Source deletion:** xóa hoặc xử lý bản gốc ở SoR và các bản sao phù hợp.
- **Copy cleanup:** xử lý token/giá trị gốc đã xuất sang cache, event, index, file, đối tác hoặc backup.

Xóa mapping có thể khiến token không thể giải qua vault nhưng **không tự xóa mọi bản ghi, log hoặc dữ liệu đã detokenize trước đó**. Ngược lại, xóa token ở consumer mà giữ nguyên plaintext nhiều nơi cũng không phải giảm truy cập hiệu quả.

### Rotation và idempotency

Khi cần đổi token, có thể tồn tại giai đoạn token cũ và token mới cùng hoạt động. Phải định nghĩa thời gian chuyển tiếp, khả năng mapping từ token cũ, quyền của consumer, chống replay và trạng thái sau khi revoke. Với API phát hành token, retry không nên tự tạo số lượng bản sao không kiểm soát; có thể dùng idempotency có giới hạn theo tác vụ và scope.

## 16. Retention và xóa theo mục đích, không theo hình thức token

Một token có thể trông vô nghĩa nhưng vẫn phục vụ kết nối tới dữ liệu cá nhân. Việc giữ token và mapping cần xác định:

1. **Nguồn có thẩm quyền và chủ sở hữu:** contact record nào, ai quản lý?
2. **Mục đích xử lý:** token phục vụ giao hàng, hỗ trợ, thanh toán hay thống kê?
3. **Điều kiện còn cần:** đơn đang mở, ticket đã đóng, quan hệ kết thúc hay token hết hạn?
4. **Retention policy và trigger:** thời hạn theo loại hồ sơ và nghĩa vụ, không suy từ sensitivity.
5. **Hold hợp lệ:** có phạm vi nào cần giữ mapping hoặc bằng chứng không?
6. **Các đích:** token tại consumer, mapping trong vault, plaintext đã detokenize, index, log, backup và nhà cung cấp.
7. **Hành động xử lý:** revoke, chặn quyền, xóa mapping, giảm metadata hoặc xóa bản sao theo chính sách.
8. **Bằng chứng:** trạng thái từng đích, tác vụ thất bại, ngoại lệ và quyết định được duyệt.

Ví dụ khi khách hàng thay số điện thoại, hệ thống phải đánh giá token cũ có còn được dùng cho đơn đang giao không. Không nên tự gửi thông báo đến số cũ vì consumer cache token cũ hoặc vì một job retry được chạy lại. Cũng không nên xóa dữ liệu lịch sử cần thiết mà không xét nghĩa vụ/hồ sơ liên quan.

### Backup và khôi phục mapping

Backup của token vault có thể chứa cả dữ liệu gốc, mapping và lịch sử. Khi restore snapshot cũ:

- Không tự kích hoạt lại token đã REVOKED/EXPIRED.
- Đối chiếu quyết định xóa/sửa/thu hồi sau thời điểm snapshot.
- Giữ quyền, phân vùng tenant và nhãn bảo vệ phù hợp với dữ liệu khôi phục.
- Ghi lại ngoại lệ nếu backup không hỗ trợ xóa từng mapping ngay.
- Bảo đảm chỉ service được phép mới gọi detokenization trong quá trình khôi phục.

Không tuyên bố token và mapping đã biến mất khỏi mọi backup nếu chưa có bằng chứng hoặc chính sách vòng đời snapshot tương ứng.

## 17. Những trường hợp tokenization không đủ

| Tình huống | Vì sao chưa đủ | Kiểm soát bổ sung |
| --- | --- | --- |
| Token được mọi service giải được | Không còn ranh giới thu hẹp truy cập | Policy gateway, phân quyền theo mục đích/field, hạn chế reveal. |
| Consumer nhận token rồi lập tức detokenize và lưu plaintext | Bản sao nhạy cảm vẫn xuất hiện | Ưu tiên API tác vụ, cấm lưu plaintext không cần, kiểm tra log/cache. |
| Một token ổn định dùng đa mục đích | Dễ liên kết dữ liệu giữa dịch vụ | Scoped token, purpose-specific reference, aggregation. |
| Token có cấu trúc đoán được | Bị liệt kê hoặc lạm dụng lookup | Entropy đủ, không suy ra số gốc, auth/rate limit. |
| Vault không có chính sách xóa | Định danh gốc còn được giữ không rõ thời hạn | Retention theo nguồn/mục đích, cleanup và audit. |
| Access token xác thực bị lộ | Data tokenization không xử lý giá trị bí mật đã lộ | Ngăn log, đánh giá thu hồi/đổi khóa hoặc token xác thực. |
| Dữ liệu thanh toán chịu yêu cầu đặc biệt | Không phải mọi giải pháp tokenization đều đáp ứng yêu cầu | Kiến trúc/phạm vi được kiểm định theo yêu cầu áp dụng. |
| Dữ liệu tokenized trong phân tích vẫn có hồ sơ chi tiết | Có thể tái nhận diện từ chuỗi hành vi | Giảm chiều dữ liệu, tổng hợp, đánh giá nguy cơ liên kết. |

**Phân lớp kiểm soát:** giảm dữ liệu thu thập → phân loại và xác định purpose → token hóa khi cần tham chiếu → bảo vệ vault và detokenization → giới hạn API/event/analytics → retention/xóa toàn vòng đời. Không nên dùng tokenization làm lý do bỏ bất kỳ lớp nào trước hoặc sau nó.

## 18. Kiểm thử tokenization và khả năng giảm truy cập thực tế

Một hệ thống chỉ đáng tin khi thử cả đường đúng, đường lỗi và hành vi giữa các service.

| Ca kiểm tra | Kết quả mong đợi |
| --- | --- |
| **Consumer không có quyền detokenize** | Không nhận plaintext, không có đường bypass qua log/index/cache. |
| **Service có quyền gửi thông báo** | Gửi qua gateway mà không cần trả số điện thoại đầy đủ. |
| **Cross-tenant token** | Không thể resolve token của tenant khác dù biết chuỗi token. |
| **Cross-purpose token** | Token DELIVERY_CONTACT không tự dùng cho MARKETING. |
| **Token lạ hoặc đã revoke** | Từ chối hoặc xử lý phù hợp, không tiết lộ mapping qua thông báo lỗi. |
| **Token được thử đoán/duyệt hàng loạt** | Rate limit, cảnh báo hành vi bất thường và không lộ membership. |
| **Retry tạo token** | Không sinh mapping thừa ngoài chính sách idempotency. |
| **Rotation trong khi có queue cũ** | Consumer xử lý đúng trạng thái và không hồi sinh token đã revoke. |
| **Frontend masked view** | Trình duyệt không nhận plaintext qua field ẩn hoặc SDK. |
| **Log/tracing lúc lỗi vault** | Không ghi contact value, khóa hoặc request/response thô. |
| **Export dữ liệu đã tokenized** | Không tạo token toàn cục ngoài purpose, có quyền và retention riêng. |
| **Source contact thay đổi** | Token/consumer được cập nhật hoặc vô hiệu hóa theo quy tắc, tránh gửi nhầm. |
| **Request xóa hợp lệ** | Xử lý SoR, mapping, token và bản sao theo policy; trạng thái ngoại lệ rõ. |
| **Restore backup vault** | Không kích hoạt lại token/metadata đã bị thu hồi hợp lệ. |
| **Test environment** | Dùng dữ liệu giả và mapping giả; không copy vault production không có ngoại lệ. |
| **Unknown label/policy version** | Không tự cho quyền detokenize hoặc coi token PUBLIC. |
| **Model/analyzer sử dụng token** | Chỉ nhận trường cần cho tác vụ, không lấy mapping gốc ngoài scope. |

### Metrics có ích

- Số service **có quyền đọc plaintext** trước và sau triển khai.
- Tỷ lệ nghiệp vụ hoàn thành **không cần trả dữ liệu gốc ra consumer**.
- Số lần detokenize theo purpose, principal, field và kết quả, không log plaintext.
- Số token/mapping không có owner, purpose hoặc retention hợp lệ.
- Số lần từ chối cross-tenant, cross-scope, unknown token và hành vi enumeration.
- Số bản sao plaintext còn tồn tại trong event, cache, log, analytics hoặc export.
- Tỷ lệ token đã revoke nhưng còn được consumer chấp nhận hoặc có thể resolve.
- Thời gian khắc phục và đối soát mapping/bản sao khi có yêu cầu xử lý hợp lệ.
- Tỷ lệ restore test phát hiện token cũ không được kích hoạt lại.

**Không lấy tổng số token đã sinh làm thước đo thành công.** Một hệ thống tạo nhiều token nhưng vẫn nhân bản plaintext ở mọi service có thể còn rủi ro tương đương hoặc lớn hơn ban đầu.

## 19. Bài tập tình huống: giảm quyền xem số điện thoại người nhận

Một nền tảng thương mại điện tử có luồng:

~~~text
customer-service:
  customerId, name, email, phone

order-service:
  orderId, customerId, shippingAddress, phone

delivery-service:
  orderId, driverId, shippingAddress, phone

notification-service:
  phone, messageTemplate, status

analytics-service:
  orderId, customerId, phone, deliveryStatus

shared-logs:
  request/response của nhiều service, một số có phone

backup-and-test:
  snapshot production và bản copy phục vụ test
~~~

Nhóm bảo mật muốn **giảm số service có thể đọc phone đầy đủ**, đồng thời vẫn cho phép liên hệ người nhận theo mục đích giao hàng. Nhóm phân tích chỉ cần thống kê tỷ lệ giao hàng thành công theo khu vực. Một thành viên đề xuất dùng **cùng token cố định cho email và phone trên mọi service** và cho phép bất cứ service nào gọi API giải token vì “đã không thấy số thật trong database”.

### Nhiệm vụ

1. Lập sơ đồ **data map trước/sau** tokenization và nhận diện nơi thực sự cần giá trị phone.
2. Xác định cách cấp **scope/purpose** cho token và những service nên **dùng tác vụ thay vì detokenize**.
3. Chỉ ra nguy cơ khi dùng một token toàn cục và khi API detokenize mở cho mọi service.
4. Thiết kế policy cho quyền tạo, dùng, reveal, revoke và xóa token.
5. Đưa ra hợp đồng API/metadata tối thiểu và cách ghi log an toàn.
6. Xử lý khi khách đổi số, đơn hoàn tất, token bị lộ hoặc khôi phục backup cũ.
7. Chọn test và metric chứng minh lượng plaintext thực tế đã giảm.

### Hướng giải tham khảo

**Câu 1 – Data map.** Giữ phone trong nguồn contact có thẩm quyền và các nơi thực sự cần theo nghiệp vụ. Order-service có thể lưu contactPointRef; notification-service nhận lệnh gửi theo token; analytics-service dùng trạng thái giao và khu vực đã giảm chi tiết, không cần phone hoặc token ổn định của người dùng.

**Câu 2 – Scope.** Cấp token theo tenant, purpose và consumer. Token phục vụ giao hàng không mặc nhiên dùng để quảng cáo. Với người giao hàng, cân nhắc API liên lạc trung gian nếu hệ thống hỗ trợ; chỉ reveal số khi có căn cứ nghiệp vụ và policy được duyệt.

**Câu 3 – Rủi ro.** Token toàn cục giúp ghép hồ sơ giữa giao hàng, hỗ trợ và phân tích; API detokenize mở rộng làm tokenization không còn giảm truy cập. Số người/service có quyền đọc gốc phải được thu hẹp và giám sát.

**Câu 4 – Quyền.** Tách CREATE, USE_FOR_ACTION, RESOLVE_MASKED, DETOKENIZE và REVOKE. Kiểm tra actor, order ownership, purpose, thời hạn, tenant và recipient; log quyết định mà không ghi plaintext. Token bị đoán hoặc gửi từ tenant khác không được trở thành bằng chứng quyền.

**Câu 5 – API.** Truyền tokenRef và orderRef thay vì phone; gateway xử lý nhiệm vụ trong vùng bảo vệ. Metadata ghi policyRef, category, scope và expiry nhưng không đưa contact thật vào event/trace. Nếu hệ thống cần hiển thị, ưu tiên masked value và chỉ reveal có kiểm soát.

**Câu 6 – Vòng đời.** Khi phone thay đổi, vô hiệu hóa hoặc cập nhật mapping phù hợp cho các luồng còn hiệu lực; khi mục đích kết thúc thì revoke và áp dụng retention/hold/xóa theo chính sách. Khi lộ token, đánh giá khả năng lạm dụng, phạm vi, hoạt động detokenize, rotation/revocation. Khi restore, không làm token cũ hoạt động trở lại ngoài phép.

**Câu 7 – Kiểm chứng.** Đo số service lưu phone plaintext, số lần detokenize, khả năng hoàn thành gửi tin chỉ qua token, kiểm thử cross-tenant/cross-purpose, hành vi lỗi, retry, log không chứa giá trị, cache/index/export và backup/test. Nếu analytics còn nhận phone thì mục tiêu minimization chưa đạt.

## 20. Các sai lầm phổ biến

| Sai lầm | Vì sao không đúng | Cách khắc phục |
| --- | --- | --- |
| Token hóa nghĩa là dữ liệu ẩn danh | Có mapping hoặc khả năng liên kết hoạt động | Tiếp tục phân loại và quản trị theo nội dung/ngữ cảnh. |
| Cùng token khắp doanh nghiệp để join cho tiện | Tạo khả năng theo dõi chéo mục đích | Token theo phạm vi hoặc bỏ định danh khi không cần. |
| Token trong mọi API nên an toàn | Detokenization quá rộng vẫn lộ plaintext | API tác vụ, quyền theo purpose/field và audit. |
| Sinh token bằng số tăng dần | Có thể bị suy đoán hoặc enumeration | Random token khó đoán, kiểm tra quyền và rate limit. |
| Hash email trực tiếp chính là token an toàn | Email dễ bị dò, hash cố định cho phép liên kết | Chọn cơ chế phù hợp với threat model, tránh hash thô. |
| Masking frontend là không có plaintext | JavaScript có thể đã nhận giá trị gốc | Không trả plaintext nếu không cần; mask từ nguồn có quyền. |
| Service có token tức là được đọc dữ liệu | Reference không thay authorization | Kiểm tra actor, resource, purpose, scope và trạng thái. |
| Thu hồi token tức xóa sạch dữ liệu | SoR, bản giải token cũ, log và backup có thể còn | Data map, retention, xử lý từng đích và đối soát. |
| Vault tập trung chắc chắn an toàn | Vault là mục tiêu rủi ro tập trung | Phân vùng, encryption, quyền hẹp, giám sát, backup. |
| Dữ liệu test không cần nhãn | Bản copy production vẫn có dữ liệu nhạy cảm | Ưu tiên dữ liệu giả, không tự hạ phân loại. |
| Tokenization thay thế minimization thu thập | Dữ liệu thừa vẫn đã được lấy và giữ trong vault | Kiểm tra necessity trước khi tạo token. |
| Dùng token có thể lưu vô hạn | Token vẫn có thể liên quan dữ liệu cá nhân | Retention theo purpose, record class và nghĩa vụ. |
| API sai version thì bỏ nhãn | Có thể vô tình mở rộng quyền detokenize | Unknown label/policy phải có fallback an toàn. |
| Không log plaintext nên không cần bảo vệ token log | Token có thể truy ra dữ liệu hoặc liên kết cá nhân | Kiểm soát quyền, hạn lưu, nội dung audit tối thiểu. |

## 21. Checklist tự đánh giá

- Tôi phân biệt được **data tokenization**, token xác thực API và tokenization trong NLP?
- Trước khi token hóa, đã xét **không thu, giảm trường, dùng tham chiếu hoặc aggregate**?
- Tôi biết hệ thống nào thật sự cần **giá trị gốc** và hệ thống nào chỉ cần token?
- Có ranh giới rõ giữa **vault, token service, consumer và detokenization gateway**?
- Token có scope theo **tenant, purpose, consumer hoặc giao dịch** phù hợp?
- Có đánh giá rủi ro **linkability, membership inference và enumeration**?
- Token có entropy đủ hoặc cơ chế mật mã được đánh giá, không dùng chuỗi dễ đoán?
- API detokenize có xác thực và **kiểm tra quyền từng resource/field/purpose/recipient**, không tin tokenRef như giấy phép?
- Có ưu tiên **USE_FOR_ACTION** thay vì trả plaintext cho consumer?
- Có phân tách quyền tạo, sử dụng, reveal, revoke và quản trị mapping?
- Có bảo vệ vault về **mã hóa, quản lý khóa, audit, rate limit, backup và restore**?
- Event, log, cache, index, export và third-party có **giảm plaintext thực**?
- Token và mapping có **owner, purpose, policy version, retention và điều kiện hết hiệu lực**?
- Khi đổi/xóa dữ liệu nguồn, có xử lý token, bản đã detokenize, cache, backup và đối tác?
- Khi khôi phục backup, có ngăn token đã revoke hoặc mapping không còn hợp lệ hoạt động trở lại?
- Môi trường kiểm thử có dùng **synthetic token và dữ liệu giả** khi phù hợp?
- Có test **cross-tenant, cross-purpose, unknown token, token rotation, replay và permission bypass**?
- Metric đo **số service được đọc plaintext và số bản sao nhạy cảm** thay vì chỉ đếm token?

**Kết quả học tập mong đợi:** người học có thể thiết kế tokenization như một biện pháp **tối thiểu hóa quyền truy cập**, xác định trường nào nên token hóa và trường nào nên loại bỏ, chọn token có phạm vi và threat model phù hợp, giới hạn detokenization theo quyền và mục đích, bảo vệ vault, API, log và hệ thống phân tán, đồng thời quản trị phiên bản, retention, thu hồi, xóa và các bản sao trong suốt vòng đời dữ liệu.
