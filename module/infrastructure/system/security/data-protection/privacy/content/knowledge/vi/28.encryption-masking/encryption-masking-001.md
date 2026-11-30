# Encryption như một biện pháp bảo vệ privacy

> **Chương:** Mã hóa và che giấu dữ liệu  
> **Phạm vi:** Bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập và thông báo minh bạch đến chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Vì sao mã hóa quan trọng đối với quyền riêng tư?

Khi một hệ thống thu thập họ tên, địa chỉ, số điện thoại, lịch sử giao dịch hoặc thông tin sức khỏe, tổ chức phải hạn chế khả năng những người không có thẩm quyền đọc được dữ liệu đó. **Encryption (mã hóa)** chuyển dữ liệu có thể đọc được thành dạng không thể hiểu được nếu không có khóa giải mã phù hợp. Đây là một biện pháp kỹ thuật cốt lõi để giảm nguy cơ lộ dữ liệu khi đường truyền bị nghe lén, thiết bị lưu trữ bị mất hoặc bản sao lưu bị đánh cắp.

Tuy nhiên, **mã hóa không tự động đồng nghĩa với bảo vệ đầy đủ quyền riêng tư**. Một ứng dụng được cấp khóa vẫn có thể giải mã dữ liệu và sử dụng sai mục đích; một tổ chức vẫn có thể thu thập quá nhiều dữ liệu, lưu quá lâu hoặc chia sẻ không minh bạch dù toàn bộ cơ sở dữ liệu đã được mã hóa. Vì vậy, cần đặt mã hóa trong mô hình **Privacy by Design**: xác định mục đích xử lý hợp lệ, tối thiểu hóa dữ liệu, giới hạn quyền truy cập, kiểm soát chia sẻ, xác định thời hạn lưu giữ và hỗ trợ quyền của chủ thể dữ liệu.

Sau bài học, người học có thể:

- Giải thích cơ chế mã hóa và những rủi ro quyền riêng tư mà mã hóa có thể giảm thiểu.
- Phân biệt mã hóa khi truyền, khi lưu trữ, giữa hai đầu giao tiếp và giới hạn của mã hóa khi dữ liệu đang được xử lý.
- Phân biệt encryption với hashing, masking, tokenization và pseudonymization.
- Chọn lớp mã hóa phù hợp với luồng dữ liệu cá nhân và lập kế hoạch quản lý khóa.
- Đánh giá phần rủi ro còn lại và kết hợp mã hóa với các biện pháp Privacy by Design.

## 2. Encryption hoạt động như thế nào?

Các thành phần cơ bản gồm:

| Thành phần | Ý nghĩa trong hệ thống xử lý dữ liệu cá nhân |
| --- | --- |
| **Plaintext** | Dữ liệu gốc có thể đọc được, chẳng hạn địa chỉ giao hàng. |
| **Encryption key** | Khóa mật mã dùng trong phép mã hóa; phải được quản lý độc lập với dữ liệu cần bảo vệ. |
| **Ciphertext** | Dữ liệu sau khi mã hóa; không thể đọc được bằng cách thông thường nếu thiếu khóa. |
| **Nonce/IV** | Giá trị được dùng cùng khóa trong nhiều cơ chế mã hóa; phải tuân thủ yêu cầu về tính duy nhất hoặc tính ngẫu nhiên của thuật toán. |
| **Authentication tag** | Thành phần kiểm tra tính toàn vẹn và xác thực bản mã trong thuật toán mã hóa có xác thực (AEAD). |
| **Decryption** | Quá trình giải mã ciphertext về plaintext khi bên xử lý có khóa và quyền phù hợp. |

Ví dụ minh họa (không phải bản mã thật):

```text
Plaintext:         "Số 12, đường A, Quận B"
Khóa bí mật:       [chỉ dịch vụ được ủy quyền truy cập]
Mã hóa + nonce:    ciphertext = [các byte không đọc được]
Giải mã đúng khóa: "Số 12, đường A, Quận B"
Giải mã sai khóa:  thất bại
```

Hai nhóm cơ chế thường gặp là:

- **Mã hóa đối xứng:** Cùng một khóa bí mật (hoặc khóa có liên hệ trực tiếp) dùng để mã hóa và giải mã. Đây thường là lựa chọn cho dữ liệu ứng dụng và dữ liệu lưu trữ vì hiệu năng tốt. Ví dụ phổ biến là **AES-GCM** hoặc **ChaCha20-Poly1305**.
- **Mật mã khóa công khai:** Sử dụng cặp khóa công khai và khóa riêng. Các hệ thống như TLS thường dùng mật mã khóa công khai để xác thực hoặc thiết lập bí mật chung, sau đó dùng mã hóa đối xứng cho dữ liệu phiên. Không nên hiểu rằng toàn bộ dữ liệu truyền qua HTTPS đều được mã hóa trực tiếp bằng khóa công khai.

Với dữ liệu cá nhân cần cả bí mật và khả năng phát hiện sửa đổi trái phép, nên dùng **mã hóa có xác thực (AEAD)**. Chẳng hạn, AES-GCM tạo ciphertext và authentication tag; nếu ciphertext hoặc dữ liệu xác thực liên kết (AAD) bị thay đổi, bước giải mã phải thất bại. Mã hóa chỉ nhằm che giấu nội dung nếu dùng chế độ không có xác thực; nó không tự động bảo đảm toàn vẹn.

**Lưu ý thiết kế:** Không tự viết thuật toán mật mã, không sử dụng ECB cho dữ liệu cá nhân, không tái sử dụng nonce trái với yêu cầu của thuật toán (đặc biệt khi dùng GCM). Hãy dùng thư viện mật mã đã được kiểm chứng và cơ chế quản lý khóa của nền tảng.

## 3. Mã hóa bảo vệ dữ liệu ở những thời điểm nào?

Dữ liệu cá nhân đi qua nhiều trạng thái. Mỗi trạng thái có rủi ro và biện pháp bảo vệ riêng.

| Trạng thái | Giải pháp điển hình | Giảm thiểu rủi ro | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **Data in transit** — đang truyền | HTTPS/TLS cho ứng dụng, API và kết nối giữa dịch vụ | Nghe lén hoặc sửa đổi lưu lượng trên mạng | Dữ liệu có thể được giải mã tại đầu cuối hoặc điểm kết thúc TLS; TLS không quyết định bên nhận dùng dữ liệu vào việc gì. |
| **Data at rest** — đang lưu | Mã hóa ổ đĩa, database, object storage, bản sao lưu | Đọc dữ liệu từ đĩa, snapshot, bản sao lưu bị đánh cắp | Tài khoản ứng dụng hoặc database được cấp quyền có thể vẫn đọc được plaintext. |
| **Application/field-level** — mã hóa trường | Mã hóa địa chỉ, số giấy tờ hoặc trường nhạy cảm trước khi ghi vào database | Hạn chế lộ plaintext qua một số đường truy cập trực tiếp vào database | Dịch vụ giữ quyền giải mã và các bản ghi log vẫn có thể làm lộ dữ liệu. |
| **End-to-end encryption (E2EE)** | Mã hóa tại thiết bị gửi, chỉ thiết bị nhận được thiết kế mới giải mã | Máy chủ trung gian không thể đọc nội dung đã bảo vệ khi triển khai đúng | Quản lý khóa, khôi phục tài khoản, thiết bị đầu cuối và siêu dữ liệu vẫn là vấn đề. |
| **Data in use** — đang xử lý | Giới hạn quyền, cô lập tiến trình; trong một số trường hợp dùng confidential computing | Giảm khả năng quan sát dữ liệu khi tính toán | Hầu hết ứng dụng thông thường phải giải mã vào bộ nhớ để xử lý; mã hóa khi lưu/truyền không bảo vệ plaintext trong bộ nhớ. |

### 3.1. Mã hóa khi truyền: HTTPS/TLS

Khi người dùng gửi biểu mẫu đăng ký, trình duyệt và máy chủ nên giao tiếp qua HTTPS với TLS được cấu hình an toàn. Điều này giúp người khác trên mạng không dễ đọc được mật khẩu, địa chỉ hay các nội dung trao đổi. Các cuộc gọi API nội bộ, kết nối ứng dụng đến database hoặc dịch vụ bên thứ ba cũng cần bảo vệ phù hợp với rủi ro; không mặc định mạng nội bộ là đáng tin cậy.

Những việc cần kiểm tra gồm xác thực chứng chỉ của đầu cuối, cấu hình giao thức và bộ mã hiện đại, xử lý chuyển hướng HTTP sang HTTPS, cùng vị trí kết thúc TLS ở proxy, gateway hoặc load balancer. **TLS có thể kết thúc ở một điểm trung gian**: đoạn tiếp theo của luồng dữ liệu cần được xem xét riêng.

### 3.2. Mã hóa khi lưu: ổ đĩa, database và từng trường

**Mã hóa ổ đĩa hoặc mã hóa trong suốt ở database (TDE)** hữu ích khi đĩa và file lưu trữ bị lấy ra khỏi hệ thống. Nhưng nếu tài khoản database hợp lệ thực hiện truy vấn `SELECT address`, kết quả vẫn có thể là plaintext. Trong mô hình rủi ro có người truy cập được database nhưng không được phép xem nội dung một số trường, có thể cần **mã hóa ở tầng ứng dụng** với khóa nằm ngoài database.

Mã hóa từng trường đòi hỏi cân nhắc chức năng tìm kiếm và phân tích. Ví dụ, nếu địa chỉ email được mã hóa ngẫu nhiên đúng cách thì hai ciphertext của cùng một email thường khác nhau, vì thế không thể tìm kiếm bằng so sánh ciphertext trực tiếp. Có thể thiết kế **blind index** bằng HMAC với khóa bí mật riêng cho nhu cầu tra cứu chính xác, nhưng chỉ mục này vẫn có thể tiết lộ sự trùng nhau, cần quyền truy cập chặt chẽ và đánh giá nguy cơ suy luận. Tránh đánh đổi tùy tiện sang mã hóa xác định nếu chưa phân tích rò rỉ mẫu dữ liệu.

### 3.3. End-to-end encryption: ai thực sự có khóa?

Với E2EE đúng nghĩa, nội dung được mã hóa trước khi rời thiết bị gửi và chỉ các đầu cuối được chỉ định giữ khả năng giải mã. Máy chủ chuyển tiếp thường chỉ thấy ciphertext và một phần siêu dữ liệu. Nếu máy chủ vẫn giữ khóa để đọc nội dung người dùng thì không thể quảng bá cơ chế đó là E2EE theo nghĩa thông thường.

E2EE có thể phù hợp với tin nhắn riêng tư, nhưng cần thiết kế cẩn thận việc xác minh thiết bị, thêm người tham gia, đổi thiết bị và khôi phục khóa. E2EE cũng không mặc nhiên che giấu người gửi, người nhận, thời gian trao đổi hoặc dữ liệu bị lộ từ thiết bị đã mở khóa.

## 4. Encryption khác gì hashing, masking, tokenization và pseudonymization?

Đây là những công cụ phục vụ các mục đích khác nhau; chọn sai công cụ có thể tạo ra cảm giác an toàn giả.

| Kỹ thuật | Đặc tính chính | Ví dụ phù hợp | Giới hạn về privacy |
| --- | --- | --- | --- |
| **Encryption** | Khôi phục plaintext được nếu có khóa giải mã | Lưu địa chỉ giao hàng cần sử dụng lại | Khi khóa hoặc tài khoản được cấp quyền bị lộ, nội dung có thể bị đọc. |
| **Hashing** | Hàm một chiều, không thiết kế để giải mã | Lưu mật khẩu bằng thuật toán băm mật khẩu có salt và chi phí tính toán phù hợp | Hash của email, số điện thoại có miền giá trị dễ đoán có thể bị dò; hash không tự biến dữ liệu thành ẩn danh. |
| **Masking** | Chỉ hiển thị một phần hoặc thay thế dữ liệu khi trình bày | Hiển thị `***-***-1234` cho nhân viên hỗ trợ | Giá trị gốc có thể vẫn tồn tại trong database và log. |
| **Tokenization** | Thay dữ liệu thật bằng token, dùng hệ thống hoặc kho ánh xạ riêng để truy hồi | Đưa token vào quy trình thanh toán thay vì số thẻ gốc | Kho ánh xạ hoặc dịch vụ giải token vẫn phải được bảo vệ. |
| **Pseudonymization** | Thay định danh trực tiếp bằng mã hoặc giá trị khác nhưng còn khả năng liên kết lại | Dùng mã người tham gia trong tập dữ liệu phân tích | Vẫn có thể là dữ liệu cá nhân nếu còn khả năng liên kết với người thật. |
| **Anonymization** | Loại bỏ khả năng định danh theo đánh giá rủi ro tái định danh phù hợp với ngữ cảnh | Công bố thống kê tổng hợp đạt ngưỡng an toàn | Không thể chỉ đổi tên cột, hash ID hoặc mã hóa ID rồi mặc nhiên gọi là ẩn danh. |

**Base64, URL encoding và nén dữ liệu không phải mã hóa bảo mật.** Chúng thay đổi cách biểu diễn dữ liệu, không dựa vào khóa bí mật để ngăn người khác đọc.

Về nguyên tắc, **dữ liệu cá nhân đã mã hóa vẫn là dữ liệu cá nhân** nếu tổ chức hoặc bên liên quan còn khả năng giải mã hoặc nhận diện người qua dữ liệu và thông tin phụ trợ. Các nghĩa vụ quản lý mục đích, thời hạn lưu, chia sẻ và quyền của chủ thể dữ liệu vẫn cần được thực hiện theo quy định áp dụng.

## 5. Ví dụ: bảo vệ địa chỉ giao hàng trong một hệ thống thương mại điện tử

Giả sử một nền tảng chỉ cần tên người nhận, số điện thoại và địa chỉ để giao hàng. Nền tảng không cần thu thập ngày sinh chỉ để thực hiện đơn giao hàng. Đây là bước **giảm thu thập dữ liệu** trước khi nghĩ đến mã hóa.

Một thiết kế có thể theo luồng sau:

```mermaid
flowchart LR
    A[Khách hàng] -->|HTTPS/TLS| B[API nhận đơn hàng]
    B --> C[Kiểm tra mục đích và quyền xử lý]
    C --> D[Mã hóa trường nhạy cảm bằng khóa dữ liệu]
    K[KMS/HSM: quản lý khóa] <--> D
    D --> E[(Database: ciphertext + metadata)]
    E --> F[Đọc lại theo yêu cầu hợp lệ]
    K <--> F
    F --> G[Kiểm tra quyền và chỉ giải mã trường cần thiết]
    G --> H[Đơn vị giao hàng được phép nhận dữ liệu cần thiết]
```

1. **Thu thập có mục đích:** Biểu mẫu chỉ yêu cầu thông tin phục vụ giao hàng; thông báo quyền riêng tư giải thích mục đích, bên nhận và cách thực hiện các quyền liên quan.
2. **Truyền an toàn:** Trình duyệt gửi dữ liệu qua HTTPS; các kết nối từ API tới dịch vụ nội bộ, kho lưu trữ hoặc bên giao hàng được bảo vệ phù hợp.
3. **Mã hóa khi lưu:** Ứng dụng dùng cơ chế mã hóa có xác thực để bảo vệ trường địa chỉ và số điện thoại; cơ sở dữ liệu lưu ciphertext, nonce, thông tin phiên bản khóa và các giá trị cần thiết để giải mã.
4. **Kiểm soát giải mã:** Chỉ dịch vụ và vai trò có nhu cầu nghiệp vụ mới được phép thực hiện giải mã. Nhân viên phân tích có thể thấy số đơn hàng và trạng thái vận chuyển mà không cần xem địa chỉ đầy đủ.
5. **Chia sẻ tối thiểu:** Đối tác giao hàng chỉ nhận các trường thực sự cần để thực hiện giao hàng, qua kênh truyền bảo mật và theo thỏa thuận xử lý dữ liệu tương ứng. Việc dữ liệu được mã hóa trên đường truyền không kiểm soát được cách đối tác sử dụng sau khi nhận.
6. **Kết thúc vòng đời:** Khi hết thời hạn lưu giữ phù hợp, hệ thống xóa hoặc ẩn danh hóa theo quy trình đã định; bản sao lưu, dữ liệu xuất ra, cache và log cũng phải nằm trong kế hoạch xử lý.

### 5.1. Ví dụ pseudocode: mã hóa trường bằng envelope encryption

**Envelope encryption** là kỹ thuật mã hóa dữ liệu bằng một **data encryption key (DEK)** rồi bảo vệ DEK bằng **key encryption key (KEK)** do hệ thống quản lý khóa (KMS/HSM) quản lý. Cách này cho phép phân tách ciphertext với quyền truy cập khóa và quản lý phiên bản khóa linh hoạt hơn.

```text
function saveAddress(tenantId, userId, address):
    requirePurpose("giao_hang")
    requirePermission("order.address.write")

    # KMS tạo một DEK mới và trả cả DEK dùng tạm cùng DEK đã bọc.
    dek, wrappedDek, keyVersion = KMS.generateDataKey("pii-address")
    nonce = CSPRNG.generateNonceFor(AES_GCM)  # đúng yêu cầu duy nhất cho DEK
    aad = encode(tenantId, userId, "shipping_address", schemaVersion=1)

    ciphertext, tag = AES_GCM.encrypt(dek, nonce, utf8(address), aad)
    database.save(tenantId, userId, ciphertext, tag, nonce,
                  wrappedDek, keyVersion, schemaVersion=1)
    disposeSensitiveMaterial(dek)

function loadAddress(tenantId, userId, currentActor):
    requirePurpose("giao_hang")
    requirePermission(currentActor, "order.address.read", tenantId, userId)

    record = database.find(tenantId, userId)
    aad = encode(tenantId, userId, "shipping_address", record.schemaVersion)
    dek = KMS.unwrap(record.wrappedDek, record.keyVersion)
    address = AES_GCM.decryptAndVerify(dek, record.nonce,
                                      record.ciphertext, record.tag, aad)
    disposeSensitiveMaterial(dek)
    auditAccess(currentActor, "shipping_address", userId)  # không ghi address
    return address
```

Đây là **mã giả để minh họa kiến trúc**, không phải mã triển khai đầy đủ. Khi xây dựng thật, cần dùng SDK và thư viện đã được kiểm chứng, cơ chế định danh dịch vụ, giới hạn lỗi, phân quyền và cách bảo vệ dữ liệu trong bộ nhớ của nền tảng. Việc tạo DEK mới cho từng bản ghi như ví dụ giúp tránh dùng lại cặp khóa–nonce và hỗ trợ cô lập bản ghi, nhưng làm tăng nhu cầu quản lý metadata và số lần tương tác với KMS. AAD ràng buộc ciphertext với ngữ cảnh để phát hiện việc tráo bản ghi giữa tenant hoặc trường dữ liệu; AAD **không được mã hóa** và không nên chứa bí mật.

### 5.2. Những điểm vẫn có thể lộ dữ liệu

Địa chỉ vẫn có thể xuất hiện ở request log, trace, thông báo lỗi, hàng đợi xử lý, cache, bản xuất CSV, email xác nhận hoặc màn hình nhân viên. Một dịch vụ bị chiếm quyền có thể lạm dụng quyền giải mã nếu quyền KMS quá rộng. Vì vậy, việc kiểm tra rủi ro phải đi theo **luồng dữ liệu thực tế**, không dừng tại cột được mã hóa trong database.

## 6. Quản lý khóa: nơi quyết định hiệu quả bảo vệ

Mã hóa mạnh sẽ ít ý nghĩa nếu khóa bị lưu ngay cạnh dữ liệu, được chép trong mã nguồn hoặc có thể được mọi tài khoản đọc. Quy trình quản lý khóa cần bao phủ toàn bộ vòng đời:

| Giai đoạn | Thực hành phù hợp | Lỗi thường gặp |
| --- | --- | --- |
| **Tạo khóa** | Dùng bộ sinh số ngẫu nhiên an toàn mật mã; chọn thuật toán và độ dài khóa theo chuẩn hiện hành | Khóa tự đặt, dùng mật khẩu ngắn làm khóa trực tiếp. |
| **Lưu và bảo vệ khóa** | Dùng KMS/HSM hoặc secret-management phù hợp; phân tách quyền trên khóa khỏi quyền trên dữ liệu | Đưa khóa vào repository, biến cấu hình công khai, image hoặc log. |
| **Cấp quyền sử dụng** | Gắn với danh tính dịch vụ, vai trò, mục đích và môi trường; áp dụng quyền tối thiểu | Mọi ứng dụng và nhân viên cùng dùng một khóa toàn quyền. |
| **Sử dụng** | Dùng API mật mã được kiểm chứng; tránh xuất plaintext/key ra log; giới hạn thời gian tồn tại trong bộ nhớ | Giải mã hàng loạt chỉ để hiển thị vài trường. |
| **Luân chuyển khóa** | Duy trì phiên bản, lập kế hoạch mã hóa lại hoặc bọc lại khóa dữ liệu; bảo đảm có thể đọc bản ghi cũ trong giai đoạn chuyển đổi | Đổi khóa rồi làm mất khả năng giải mã dữ liệu đang cần giữ. |
| **Thu hồi và ứng phó** | Khóa bị lộ phải được cô lập, thay thế và đánh giá dữ liệu có nguy cơ bị đọc; xem lại quyền đã cấp | Tưởng rằng đổi khóa hôm nay sẽ tự bảo vệ toàn bộ ciphertext từng bị lộ. |
| **Hủy khóa** | Hủy có kiểm soát khi không còn cần dữ liệu và không có nghĩa vụ giữ lại; xét bản sao và quan hệ dùng chung khóa | Xóa khóa dùng chung khiến dữ liệu hợp lệ của nhiều người không thể phục hồi. |

Đặc biệt, **rotation không phải deletion**: khóa mới bảo vệ thao tác mới nhưng bản mã cũ vẫn cần khóa cũ cho tới khi được mã hóa lại hoặc giải quyết theo vòng đời lưu trữ. Việc thay khóa cũng không thu hồi được bản plaintext mà kẻ tấn công đã lấy trước đó.

Kỹ thuật **crypto-shredding** (hủy khóa để khiến ciphertext không còn khả năng giải mã trên thực tế) có thể hữu ích trong thiết kế xóa dữ liệu. Tuy nhiên, hiệu quả của nó phụ thuộc vào việc khóa có thực sự độc lập cho phạm vi muốn xóa, có còn bản sao khóa hoặc plaintext ở nơi khác hay không, và các yêu cầu lưu giữ đang áp dụng. Không coi việc xóa một khóa dùng chung là cách xóa riêng một người dùng.

## 7. Kết hợp mã hóa với Privacy by Design trong toàn bộ vòng đời

Mã hóa là một lớp bảo vệ. Mỗi giai đoạn xử lý cần thêm quyết định về quyền riêng tư:

| Giai đoạn | Quyết định về privacy | Vai trò của encryption |
| --- | --- | --- |
| **Xác định mục đích** | Nêu rõ vì sao cần dữ liệu, cơ sở xử lý áp dụng và mục đích được phép | Không hợp thức hóa mục đích thu thập không phù hợp. |
| **Thu thập và thông báo** | Chỉ lấy trường cần thiết; thông báo minh bạch về xử lý và bên nhận | TLS bảo vệ dữ liệu trên đường truyền vào hệ thống. |
| **Sử dụng và truy cập** | Xác minh danh tính, phân quyền theo vai trò/ngữ cảnh, giám sát truy cập | Mã hóa trường hạn chế một số đường đọc dữ liệu; giải mã chỉ sau kiểm tra quyền. |
| **Chia sẻ** | Xác định đúng bên nhận, mục đích, trường dữ liệu, trách nhiệm và giới hạn sử dụng | Mã hóa kênh hoặc nội dung giúp giảm rủi ro khi chuyển giao, nhưng bên nhận vẫn cần quản trị. |
| **Lưu giữ** | Quy định thời hạn theo mục đích và nghĩa vụ; kiểm kê các bản sao | Mã hóa database, file, snapshot, backup; quản lý khóa và quyền riêng biệt. |
| **Quyền của chủ thể dữ liệu** | Có khả năng tìm, truy xuất, sửa, hạn chế hoặc xóa dữ liệu theo quyền và điều kiện áp dụng | Thiết kế chỉ mục, khóa và luồng giải mã để thực thi yêu cầu hợp lệ; mã hóa không phải lý do để từ chối quyền. |
| **Kết thúc xử lý** | Xóa hoặc ẩn danh hóa theo quy trình, xử lý cả bản sao và bên nhận khi áp dụng | Hủy khóa có thể là biện pháp bổ trợ khi đã đánh giá kỹ điều kiện. |

Một hệ thống có thể mã hóa tốt nhưng vi phạm nguyên tắc tối thiểu hóa nếu giữ toàn bộ lịch sử vị trí của người dùng vô thời hạn. Ngược lại, một hệ thống thu thập rất ít dữ liệu vẫn có nguy cơ bị lộ nếu truyền qua HTTP hoặc lưu bản sao không được bảo vệ. **Privacy by Design yêu cầu cả thiết kế xử lý dữ liệu lẫn các kiểm soát an toàn kỹ thuật.**

### 7.1. Chủ thể dữ liệu vẫn cần được hỗ trợ thực hiện quyền

Giả sử một người yêu cầu xem hoặc sửa địa chỉ. Hệ thống phải xác thực yêu cầu, xác định đúng bản ghi, giải mã trong phạm vi cần thiết, thực hiện sửa đổi và ghi nhận thao tác mà không phát tán thêm plaintext. Nếu người đó yêu cầu xóa dữ liệu đủ điều kiện xóa, cần xem cả cache, bản sao lưu, hệ thống phân tích và bên nhận; lịch xóa bản sao lưu có thể khác dữ liệu trực tuyến và cần được quản lý, giải thích phù hợp.

Nếu dữ liệu được mã hóa E2EE và chỉ người dùng có khóa, hệ thống phải nêu rõ giới hạn kỹ thuật với các chức năng khôi phục hoặc truy xuất nội dung. Điều này cần được cân nhắc từ giai đoạn thiết kế trải nghiệm và thông báo minh bạch.

### 7.2. Đánh giá tác động quyền riêng tư (Privacy Impact Assessment)

Một đánh giá tác động hoặc hoạt động phân tích rủi ro tương tự nên trả lời các câu hỏi sau:

1. Dữ liệu nào, thuộc về ai, được xử lý vì mục đích gì? Có loại nào không cần thu thập không?
2. Dữ liệu đi qua những hệ thống, nhà cung cấp, vùng lưu trữ và bản sao nào?
3. Ai có thể truy cập ciphertext, ai có thể yêu cầu giải mã và ai quản trị khóa?
4. Cần bảo vệ trước nguy cơ nào: mất đĩa, lộ backup, nghe lén, nhân viên lạm quyền, tài khoản ứng dụng bị chiếm quyền hay rò rỉ log?
5. Nếu dữ liệu hoặc khóa bị lộ, tác động đến người liên quan và cách ứng phó là gì?
6. Cơ chế giải mã, thời hạn lưu, xóa dữ liệu và hỗ trợ quyền của chủ thể dữ liệu đã được kiểm chứng chưa?

Quyết định kỹ thuật nên được ghi nhận cùng **rủi ro còn lại**. Ví dụ, mã hóa đĩa làm giảm tác động của việc mất thiết bị lưu trữ, nhưng có thể ít giúp ích khi kẻ tấn công chiếm được tài khoản ứng dụng có thể giải mã hàng loạt.

## 8. Chọn biện pháp mã hóa theo tình huống

| Tình huống | Lựa chọn thường phù hợp | Kiểm soát bổ sung cần thiết |
| --- | --- | --- |
| Khách gửi biểu mẫu chứa thông tin cá nhân | HTTPS/TLS tại mọi chặng liên quan | Giảm trường thu thập, xác thực máy chủ, hạn chế lưu dữ liệu trong log. |
| Kẻ gian đánh cắp đĩa hoặc file snapshot | Mã hóa ổ đĩa/database và backup | Quản lý khóa độc lập, quyền truy cập kho backup, kiểm tra khôi phục. |
| Người có quyền đọc database không được xem địa chỉ | Mã hóa địa chỉ ở tầng ứng dụng | Phân tách dịch vụ giữ khóa, kiểm soát API giải mã, nhật ký kiểm toán. |
| Dịch vụ analytics chỉ cần số lượng người mua theo khu vực | Tối thiểu hóa, tổng hợp hoặc dữ liệu đã biến đổi phù hợp | Tránh gửi địa chỉ chi tiết rồi chỉ dựa vào mã hóa để hạn chế sử dụng. |
| Chia sẻ nội dung riêng tư qua máy chủ trung gian | E2EE nếu yêu cầu và chức năng cho phép | Bảo vệ thiết bị đầu cuối, thiết kế quản lý và khôi phục khóa, xử lý metadata. |
| Nhân viên hỗ trợ chỉ cần bốn số cuối số điện thoại | Masking ở giao diện kết hợp kiểm soát truy cập | Giới hạn API trả dữ liệu đầy đủ và giám sát truy cập. |
| Xóa một hồ sơ đã hết hạn lưu | Xóa có kiểm soát; có thể phối hợp crypto-shredding khi kiến trúc cho phép | Xử lý bản sao, khóa dùng chung, backup, log và nghĩa vụ lưu giữ. |

## 9. Sai lầm phổ biến và cách tránh

**“Database đã bật encryption at rest nên không thể bị lộ PII.”** Tính năng này chủ yếu giảm rủi ro từ phương tiện lưu trữ bị truy cập trái phép. Truy vấn bằng tài khoản hợp lệ, dữ liệu trong bộ nhớ, log và bản xuất có thể vẫn ở dạng rõ. Cần kiểm soát quyền, truy vết và có thể mã hóa thêm ở tầng ứng dụng.

**“Dùng HTTPS là đã có E2EE.”** HTTPS/TLS thường bảo vệ kết nối giữa hai đầu của từng chặng truyền; máy chủ hoặc proxy nơi TLS kết thúc có thể xem nội dung. E2EE có mô hình nắm giữ khóa khác và phải được chứng minh bằng thiết kế hệ thống.

**“Hash email hoặc mã hóa ID nghĩa là dữ liệu đã ẩn danh.”** Những giá trị này có thể được liên kết lại, đoán ra hoặc kết hợp với dữ liệu khác để nhận diện người. Phải đánh giá nguy cơ tái định danh trước khi tuyên bố ẩn danh.

**“Khóa mã hóa đặt trong cùng repository với ứng dụng cũng đủ an toàn.”** Khi mã nguồn, image hoặc cấu hình bị lộ, khóa có thể bị lộ theo. Khóa cần được quản lý và cấp quyền qua cơ chế chuyên dụng; môi trường production không nên chia sẻ khóa với test.

**“Mã hóa luôn ngăn người nội bộ dùng sai dữ liệu.”** Người hoặc dịch vụ được phép giải mã vẫn có thể lạm dụng quyền. Cần phân quyền theo mục đích, giới hạn truy vấn, giám sát hành vi bất thường, quy trình phê duyệt cho thao tác nhạy cảm và chế tài vận hành.

**“Xóa khóa là chắc chắn đã xóa hết thông tin của người dùng.”** Điều này chỉ đúng trong những điều kiện cụ thể về phạm vi khóa, bản sao dữ liệu, plaintext, backup và khả năng khôi phục. Quy trình xóa cần được thiết kế, thực thi và kiểm chứng ở toàn bộ vòng đời dữ liệu.

## 10. Checklist triển khai và kiểm tra

Trước khi đưa một tính năng xử lý dữ liệu cá nhân vào vận hành, nhóm sản phẩm, kỹ thuật và phụ trách quyền riêng tư có thể cùng rà soát:

- [ ] Đã xác định mục đích xử lý, loại dữ liệu thực sự cần, thời hạn lưu và các bên nhận.
- [ ] Đã vẽ luồng dữ liệu, kể cả log, cache, queue, bản sao lưu, file xuất và dịch vụ bên thứ ba.
- [ ] Đã áp dụng HTTPS/TLS và xác thực đầu cuối phù hợp trên các kết nối có dữ liệu cá nhân.
- [ ] Đã xác định lớp mã hóa khi lưu tương ứng với đối tượng tấn công cần phòng vệ; không chỉ dựa vào nhãn “encrypted”.
- [ ] Đã dùng thuật toán và thư viện đáng tin cậy, có xác thực dữ liệu khi thích hợp; quản lý nonce/IV đúng yêu cầu.
- [ ] Khóa được quản lý bằng KMS/HSM hoặc cơ chế tương đương, phân quyền tối thiểu, không nằm trong mã nguồn hay log.
- [ ] Có thiết kế phiên bản khóa, rotation, thu hồi, backup/restore và ứng phó nếu khóa bị lộ.
- [ ] Chỉ dịch vụ có thẩm quyền mới được giải mã; mỗi lần truy cập nhạy cảm có thể được kiểm toán mà không ghi plaintext.
- [ ] Người dùng được thông báo minh bạch, có quy trình xử lý các quyền phù hợp; dữ liệu được xóa khi không còn cần hoặc không còn căn cứ giữ lại.
- [ ] Đã thử tình huống truy cập không được phép, kiểm tra log và bản xuất, kiểm thử khôi phục backup, cũng như xem xét rủi ro còn lại trong đánh giá tác động.

### Bài tập áp dụng ngắn

Một ứng dụng lưu email, lịch sử mua hàng và địa chỉ của khách; toàn bộ database đã bật mã hóa ổ đĩa. Bộ phận phân tích được cấp quyền truy vấn database để làm báo cáo doanh số, còn bên vận chuyển nhận danh sách địa chỉ dưới dạng CSV qua một đường dẫn chia sẻ.

Hãy tự trả lời ba câu hỏi: (1) Mã hóa ổ đĩa đang giảm loại rủi ro nào và chưa giảm loại nào? (2) Làm sao tạo báo cáo doanh số mà bộ phận phân tích không cần thấy địa chỉ? (3) Cần điều chỉnh việc xuất và chia sẻ CSV như thế nào để giảm rủi ro quyền riêng tư?

**Hướng giải tham khảo:** Mã hóa ổ đĩa giảm nguy cơ đọc trực tiếp từ vật mang tin hoặc bản sao lưu bị lấy cắp, nhưng không ngăn tài khoản được cấp quyền đọc dữ liệu. Nên cấp cho analytics tập dữ liệu tổng hợp hoặc chỉ trường cần thiết, kết hợp kiểm soát truy cập và masking/pseudonymization theo rủi ro. Đối với vận chuyển, giới hạn bản xuất theo đơn cần giao, cấp quyền cho đúng đối tác, truyền bằng kênh an toàn, quy định thời hạn truy cập và xóa, hạn chế tải lại và kiểm toán việc chia sẻ. Nếu có yêu cầu mã hóa file, khóa giải mã phải được trao qua kênh quản lý độc lập, không gửi kèm file.

## 11. Ghi nhớ

**Encryption bảo vệ tính bí mật của dữ liệu bằng cách kiểm soát ai có thể biến ciphertext thành plaintext.** Hiệu quả thực tế phụ thuộc vào vị trí đặt lớp mã hóa, chất lượng thuật toán, quản lý khóa, phân quyền giải mã và các điểm dữ liệu tồn tại ngoài database. Đối với privacy, giải pháp tốt phải đồng thời giảm việc thu thập không cần thiết, ngăn sử dụng và chia sẻ sai mục đích, giới hạn lưu giữ, hỗ trợ quyền của chủ thể dữ liệu và đánh giá rủi ro còn lại. Mã hóa là thành phần quan trọng của Privacy by Design, nhưng chỉ phát huy đầy đủ tác dụng khi đi cùng quản trị vòng đời dữ liệu cá nhân.
