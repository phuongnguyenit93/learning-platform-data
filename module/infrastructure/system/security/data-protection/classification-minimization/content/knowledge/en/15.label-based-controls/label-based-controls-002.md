# Encryption policy theo label

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **encryption policy theo label**: cách ánh xạ nhãn phân loại dữ liệu thành các yêu cầu mã hóa, quản lý khóa và kiểm chứng áp dụng ở những nơi dữ liệu được xử lý.
- Phân biệt **mã hóa dữ liệu** với gắn nhãn, phân quyền, masking, tokenization, pseudonymization, giảm thu thập và xóa dữ liệu; hiểu giới hạn của từng biện pháp.
- Thiết kế ma trận yêu cầu mã hóa cho dữ liệu **lúc lưu trữ, lúc truyền và lúc được ứng dụng sử dụng**, kể cả file, event, log, backup, export và môi trường kiểm thử.
- Mô tả kiến trúc **envelope encryption** và vai trò của khóa mã hóa dữ liệu, khóa bao bọc, hệ quản lý khóa, dịch vụ được phép giải mã và metadata chính sách.
- Xây dựng quy tắc xử lý khi nhãn thiếu, bị hạ sai, mâu thuẫn hoặc mất khi chuyển định dạng; ngăn việc client tự khai nhãn để làm yếu cơ chế bảo vệ.
- Đề xuất kiểm soát về **quyền sử dụng khóa, vòng đời khóa, rotation, backup, phục hồi, giám sát và xử lý ngoại lệ** theo rủi ro và chính sách được phê duyệt.
- Phân tích tình huống tích hợp vận chuyển để xác định trường cần mã hóa, nơi nào cần giữ bản rõ trong điều kiện được phép, cách hạn chế bản sao và bằng chứng thực thi.

## 1. Encryption policy theo label là gì?

**Encryption policy theo label** là tập quy tắc dùng **nhãn phân loại đáng tin cậy** của dữ liệu để xác định **yêu cầu bảo vệ bằng mật mã** trong suốt những hoạt động lưu trữ, truyền, xử lý, xuất, chia sẻ và phục hồi dữ liệu.

Ví dụ, tổ chức có nhãn `PUBLIC`, `INTERNAL`, `CONFIDENTIAL` và `RESTRICTED`. Một bảng giao hàng chứa tên, số điện thoại, địa chỉ nhận có thể được Data Owner phân loại theo chính sách ở mức `RESTRICTED`. Hệ thống từ đó có thể yêu cầu **mã hóa lưu trữ, bảo vệ đường truyền, sử dụng khóa được quản lý tập trung, chỉ cho dịch vụ được ủy quyền giải mã và kiểm soát các bản xuất**.

Nhãn đưa ra **yêu cầu**; mã hóa và quản lý khóa là **cơ chế thực hiện**. Một badge `RESTRICTED` trên giao diện không mã hóa tự động nội dung. Tương tự, dữ liệu được mã hóa vẫn có thể bị lộ nếu một dịch vụ có quyền giải mã và xuất sai phạm vi.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, encryption policy theo label bổ sung cho kiểm kê, gắn nhãn và tối thiểu hóa. Mục đích không phải “mã hóa mọi thứ để được giữ vô thời hạn”, mà là **chỉ xử lý dữ liệu cần thiết, dùng mã hóa phù hợp cho những bản dữ liệu thực sự cần giữ và bảo vệ cả khóa lẫn các nơi có bản rõ**.

> **Nguyên tắc:** Nhãn phải dẫn đến chính sách mã hóa **có thể thực thi và kiểm tra**; mã hóa không thay thế kiểm soát quyền, mục đích, thời hạn lưu và xóa dữ liệu.

### 1.1. Vì sao phải gắn chính sách mã hóa với phân loại?

Không phải mọi dữ liệu có cùng giá trị, nguy cơ hay yêu cầu sử dụng. Đối với một tài sản, cần cân nhắc:

- **Loại nội dung:** thông tin liên hệ, định danh gián tiếp, bí mật kinh doanh, token, dữ liệu rất riêng tư hay bản tổng hợp.
- **Tác động:** nếu bị đọc, sửa, giả mạo, mất khả dụng hoặc chia sẻ sai, ai bị ảnh hưởng và ra sao?
- **Mục đích:** thông tin cần dùng để giao hàng, đối soát, xử lý sự cố hay phân tích?
- **Điểm lưu và truyền:** database, object storage, cache, queue, log, vendor, backup, thiết bị đầu cuối.
- **Ai cần bản rõ:** service nào và trong bước nghiệp vụ nào thực sự cần giải mã?
- **Vòng đời:** khi nào dữ liệu hết mục đích, nơi nào phải xóa, khóa có còn dùng cho dữ liệu khác không?

Một chính sách dựa trên nhãn giúp **nhất quán yêu cầu bảo vệ** giữa các hệ thống, đồng thời giữ khả năng bổ sung biện pháp theo ngữ cảnh. Nó không nên được thiết kế như bảng “mỗi nhãn chỉ tương ứng đúng một thuật toán”.

### 1.2. Nhãn dữ liệu không đồng nhất với cấp bảo vệ mật mã

Có thể có mức nền chung: **mọi dữ liệu production đều được bảo vệ bằng mã hóa phù hợp khi lưu và truyền**, kể cả nhiều dữ liệu gắn `INTERNAL`. Những nhãn cao hơn có thể làm phát sinh yêu cầu **bổ sung** về phân tách khóa, quyền giải mã, kiểm soát xuất và bằng chứng.

Vì vậy, “`PUBLIC` thì không cần TLS” là một kết luận sai: đường truyền và hệ thống vẫn có yêu cầu bảo vệ tính toàn vẹn, xác thực, bảo vệ phiên và rủi ro khác, độc lập với mức riêng tư của nội dung.

## 2. Phân biệt encryption với các kiểm soát liên quan

| Kiểm soát | Mục đích chính | Không tự giải quyết điều gì? |
|---|---|---|
| **Classification label** | Mô tả mức bảo vệ cần thiết theo chính sách | Không tự mã hóa hay chặn truy cập |
| **Encryption** | Làm dữ liệu không đọc được nếu không có khóa/khả năng giải mã phù hợp | Không tự giới hạn mục đích sử dụng của một bên đã được giải mã |
| **Authorization** | Quyết định ai/service nào được thực hiện hành động trên dữ liệu | Không tự bảo vệ nội dung nếu ổ đĩa hoặc bản sao ngoài quyền bị lộ |
| **Masking** | Che dữ liệu ở UI, báo cáo, đường trả về | Bản gốc vẫn có thể tồn tại ở nguồn hoặc API khác |
| **Pseudonymization/tokenization** | Giảm lộ định danh trực tiếp, thay bằng mã hoặc token | Có thể liên kết trở lại; không mặc nhiên là ẩn danh hóa |
| **Data minimization** | Không thu, truyền, lưu hoặc sao chép dữ liệu không cần thiết | Không bảo vệ những dữ liệu cần giữ nếu thiếu control khác |
| **Retention/deletion** | Giới hạn thời gian tồn tại, xử lý khi hết mục đích hoặc có yêu cầu hợp lệ | Không bảo vệ dữ liệu trong thời gian còn phải giữ |
| **Key management** | Quản lý quyền dùng, lưu, luân chuyển, thu hồi và phục hồi khóa | Không giúp nếu ứng dụng cố ý log bản rõ hoặc cấp quyền giải mã quá rộng |
| **Audit/monitoring** | Ghi nhận và phát hiện thao tác bất thường, chứng minh kiểm soát | Không tự ngăn đọc dữ liệu nếu quyền và khóa cấp sai |

**Ví dụ:** Service giao hàng có quyền giải mã số điện thoại người nhận để liên hệ. Nếu service xuất toàn bộ các đơn khác vào một CSV không đúng mục đích, bản mã hóa ở database **không ngăn được** việc dùng sai sau khi giải mã. Cần giới hạn đơn được xử lý, field trả về, người nhận, quyền export, retention và bản sao.

### 2.1. Mã hóa bảo vệ mạnh nhất ở ranh giới nào?

Mã hóa phù hợp có thể làm giảm tác động khi một **bản sao dữ liệu mã hóa** bị đọc mà bên đọc không có khóa. Nhưng nếu kẻ tấn công kiểm soát ứng dụng đã được cấp quyền giải mã, hoặc dữ liệu đang hiện thành bản rõ trong bộ nhớ/log, hiệu quả có thể giảm nhiều.

Do đó phải nêu **threat model**: cần chống thất lạc ổ đĩa, đọc object trái phép, nghe lén đường truyền, truy cập của quản trị hạ tầng, đánh cắp backup hay một service có quyền sử dụng sai? Không thể đánh giá “đã mã hóa” mà không nêu ranh giới tin cậy.

## 3. Ma trận chính sách mã hóa theo nhãn

Ma trận bên dưới là **ví dụ đào tạo**. Các tên nhãn và yêu cầu cụ thể phải được tổ chức phê duyệt theo khả năng kỹ thuật, rủi ro, hợp đồng và nghĩa vụ áp dụng. Mã hóa nền tảng cho production có thể bắt buộc ở mọi mức.

| Nhãn nội bộ minh họa | Lưu trữ (*at rest*) | Truyền (*in transit*) | Khóa và quyền dùng khóa | Kiểm soát bổ sung |
|---|---|---|---|---|
| `PUBLIC` | Bảo vệ nền tảng phù hợp; không suy ra được miễn mã hóa | Kết nối xác thực/bảo vệ theo chuẩn nền tảng áp dụng | Khóa nền tảng nếu có, quyền quản trị tối thiểu | Kiểm tra tính toàn vẹn và phạm vi được công bố |
| `INTERNAL` | Mã hóa lưu trữ cho môi trường production theo baseline | Bảo vệ khi truyền giữa các thành phần | Quản lý khóa và quyền theo dịch vụ | Kiểm soát export, log và retention |
| `CONFIDENTIAL` | Baseline + đánh giá vùng lưu, key scope và bản sao | Mã hóa truyền tới các hệ thống và bên nhận được phép | Phân tách quyền giải mã, theo dõi sử dụng khóa | Phân quyền chi tiết, giảm field, kiểm thử khôi phục |
| `RESTRICTED` | Baseline + xem xét mã hóa cấp ứng dụng/field, phân tách khóa và vùng lưu theo threat model | Bảo vệ đường truyền và xác thực đầu cuối, review boundary ngoài tổ chức | Khóa được quản lý chặt, least privilege, kiểm soát thay đổi, giám sát/khôi phục | Giới hạn nơi có bản rõ, hạn chế export, masking, retention ngắn theo mục đích khi phù hợp |

Không khẳng định rằng `RESTRICTED` **luôn** bắt buộc mã hóa từng cột trong mọi database. Mã hóa cấp trường có chi phí phức tạp, rủi ro vận hành và có thể không cần nếu threat model đã được xử lý thỏa đáng bằng các tầng bảo vệ khác. Ngược lại, một trường `CONFIDENTIAL` có thể cần cấp ứng dụng/field nếu tình huống yêu cầu.

### 3.1. Chính sách nên mô tả yêu cầu, không chỉ tên thuật toán

Thay vì viết “`RESTRICTED = AES`”, một policy có khả năng triển khai nên nêu:

1. Đối tượng được áp dụng: field, dataset, object, event, file hay toàn bộ hệ thống.
2. Mục đích và dữ liệu cần bảo vệ: bí mật, tính toàn vẹn, chống giả mạo, xác thực kênh.
3. Những điểm phải mã hóa: lưu, truyền, sao chép và xuất.
4. Cơ chế hoặc hồ sơ mật mã được tổ chức phê duyệt, cùng tiêu chí cập nhật khi thuật toán yếu đi.
5. Hệ quản lý khóa, phân cấp key scope, vai trò được dùng khóa và cách cấp quyền.
6. Trường hợp ứng dụng được giải mã, dữ liệu bản rõ đi đâu, tồn tại bao lâu?
7. Yêu cầu sao lưu, phục hồi khóa, rotation, thu hồi và xử lý sự cố.
8. Bằng chứng, owner, trạng thái và ngoại lệ có thời hạn.

Không xây dựng mật mã tự chế. Chọn thư viện, dịch vụ và cấu hình đã được phê duyệt; các chi tiết kỹ thuật phải theo tiêu chuẩn và tài liệu được kiểm chứng của nền tảng đang sử dụng.

### 3.2. Những ràng buộc không nên hạ theo nhãn

Một số baseline cần áp dụng **không phụ thuộc nhãn**, như bảo vệ giao tiếp quản trị, xác thực service, giới hạn bí mật trong log, quyền tối thiểu cho hệ quản lý khóa và xử lý cập nhật lỗ hổng. Không dùng việc “dữ liệu công khai” để cho phép gửi credential, session token hoặc metadata nội bộ trên kết nối không được bảo vệ.

## 4. Ba trạng thái dữ liệu: at rest, in transit, in use

| Trạng thái | Ví dụ | Cách bảo vệ thường gặp | Giới hạn |
|---|---|---|---|
| **At rest** | Hàng trong database, object, file, backup, snapshot | TDE/disk encryption, object storage encryption, application/field encryption | Người/app có quyền vẫn có thể đọc hoặc giải mã dữ liệu |
| **In transit** | API, message broker, replication, trao đổi với đối tác | TLS theo cấu hình phù hợp, xác thực peer, mTLS khi phù hợp, bảo vệ message | Sau khi TLS kết thúc, dữ liệu có thể ở bản rõ tại proxy hoặc service nhận |
| **In use** | Dữ liệu trong memory của service, worker xử lý đơn, query result | Giảm bản rõ, phân quyền theo nhu cầu, bảo vệ runtime, xử lý an toàn buffer | Phần lớn ứng dụng cần giải mã để xử lý; mã hóa at rest/TLS không bảo vệ tất cả memory |

Một yêu cầu có thể đi từ browser qua gateway, API, database, queue và đối tác. Mỗi **điểm TLS termination**, serialization, cache, log, background job hoặc export là nơi cần xác định trạng thái dữ liệu và mức bảo vệ.

### 4.1. Vì sao mã hóa at rest chưa đủ?

Database có mã hóa ổ đĩa không ngăn truy vấn SELECT hợp lệ của một tài khoản ứng dụng. Nếu tài khoản này được lạm dụng hoặc một endpoint trả quá nhiều field, dữ liệu có thể đi ra dưới dạng bản rõ.

Mã hóa cấp ứng dụng hoặc cấp trường có thể giúp cách ly khỏi một số vai trò hạ tầng, nhưng dịch vụ được cấp quyền giải mã vẫn phải bị giới hạn mục đích, bản ghi và trường. Không nên nói “database encrypted” là toàn bộ yêu cầu bảo vệ đã hoàn tất.

### 4.2. Vì sao TLS chưa đủ?

TLS bảo vệ kênh giữa hai endpoint đã thiết lập kết nối phù hợp. Khi dữ liệu đến service nhận, nó có thể được ghi vào log, file tạm, queue hoặc gửi tiếp tới bên thứ ba. Cần biết **từng hop**, đặc biệt tại gateway, service mesh, proxy, load balancer và collector.

Với dữ liệu nhạy cảm, hợp đồng tích hợp nên xác định rõ **bên nhận được phép**, endpoint nào có bản rõ, việc chuyển tiếp và lưu giữ. Mã hóa đường truyền không tự tạo điều kiện xử lý hợp lệ.

### 4.3. Dữ liệu “in use” không phải lúc nào cũng mã hóa được

Một thuật toán phân tích hoặc dịch vụ giao hàng có thể cần bản rõ để tính toán hoặc hiển thị đúng chức năng. Những công nghệ xử lý dữ liệu được bảo vệ khi tính toán có đặc tính và giới hạn riêng; không nên giả định mọi workload có thể dùng chúng ngay.

Trong thiết kế thông thường, giảm rủi ro bằng cách **giảm phạm vi giải mã**: chỉ service cần thiết, chỉ field và bản ghi cần thiết, tại thời điểm cần thiết, không log bản rõ và không tạo cache/bản xuất ngoài mục đích.

## 5. Lựa chọn tầng mã hóa theo nhãn và threat model

### 5.1. Mã hóa ổ đĩa, volume và database

**Volume/disk encryption** giúp bảo vệ dữ liệu lưu trên phương tiện lưu trữ khi không có khả năng truy cập khóa phù hợp. **Transparent Data Encryption (TDE)** bảo vệ các tệp dữ liệu của database ở tầng mà nhà cung cấp hỗ trợ.

Ưu điểm là áp dụng rộng mà ứng dụng ít thay đổi. Giới hạn là database hoặc process đã có quyền vẫn có thể cung cấp dữ liệu bản rõ qua câu truy vấn hợp lệ; đôi khi backup, dump, replication hoặc logs cần cấu hình riêng.

### 5.2. Mã hóa object và file

Đối với object storage, có thể dùng cơ chế **server-side encryption** hoặc **client-side encryption** theo threat model. Chính sách gắn với nhãn cần xác định bucket, object metadata, vùng lưu, khóa sử dụng, quyền tải/giải mã và retention của bản sao.

Không mặc định rằng một object được mã hóa ở bucket nguồn sẽ **giữ nguyên cách mã hóa, quyền dùng khóa và nhãn** khi copy sang bucket khác, export, gửi email hoặc tải về thiết bị. Phải kiểm chứng trong đường thực tế.

### 5.3. Mã hóa cấp ứng dụng hoặc cấp trường

Mã hóa trường trước khi ghi database có thể giảm khả năng người chỉ đọc raw storage thấy bản rõ; đồng thời có thể tăng khả năng phân tách quyền giữa các ứng dụng. Tuy nhiên, nó ảnh hưởng đến:

- Query, tìm kiếm, sắp xếp, index và đối soát.
- Cơ chế xác thực dữ liệu và khả năng phát hiện sửa đổi.
- Migration, schema change và serialization.
- Khả năng rotate/re-encrypt dữ liệu lịch sử.
- Backup, khôi phục, tính sẵn sàng của key service.
- Cách giới hạn giải mã trong logging, analytics và export.

Không tự phát minh chế độ mã hóa để “vẫn query được”. Các phương án như mã hóa tất định hoặc chỉ số tra cứu riêng có thể làm rò mối quan hệ bằng nhau, tần suất hoặc metadata; cần đánh giá và phê duyệt theo threat model.

### 5.4. Mã hóa message hoặc payload

Một hàng đợi có thể bảo vệ dữ liệu khi lưu và truyền, nhưng consumer có quyền đọc queue có thể nhận bản rõ sau giải mã của broker. Nếu cần bảo vệ giữa các miền tin cậy, có thể cân nhắc mã hóa payload tại producer cho consumer được phê duyệt, nhưng sẽ làm tăng phức tạp khóa, retry, DLQ và quan sát lỗi.

Cần kiểm tra: **ai cần bản rõ**, header metadata nào phải ở dạng có thể đọc để route, bí mật nào không nên nằm trong header và cách xác thực nguồn message. Không coi việc “queue đã bật encryption” là đủ nếu nhiều consumer hoặc hệ thống replay có quyền rộng.

## 6. Envelope encryption và phân tách trách nhiệm khóa

**Envelope encryption** là mô hình phổ biến trong đó dữ liệu được mã hóa bằng **Data Encryption Key (DEK)**; DEK được bảo vệ bằng một khóa khác, thường gọi **Key Encryption Key (KEK)**, do hệ quản lý khóa hoặc HSM quản lý theo dịch vụ và chính sách.

```mermaid
flowchart LR
    O[Data Owner phê duyệt nhãn] --> R[(Classification Registry)]
    R --> P[Policy Decision]
    A[Authorized Producer] --> P
    P -->|Policy, key scope| K[Key Management Service]
    K -->|Key operation/DEK theo cơ chế được duyệt| A
    A -->|Encrypt with approved library| C[(Ciphertext + encrypted DEK + metadata)]
    B[Authorized Consumer] --> P
    P -->|Access decision| K
    C --> B
    K -->|Unwrap/decrypt permission| B
    B -->|Chỉ bản rõ cần dùng| U[Business Operation]
```

Sơ đồ mang tính khái niệm: không biểu diễn chi tiết nghi thức, số lần gọi, vùng memory hoặc cách một nhà cung cấp cụ thể xử lý DEK. Một implementation nên dùng thư viện hoặc SDK có **xác thực mã hóa (authenticated encryption)** phù hợp và cơ chế envelope được nhà cung cấp hỗ trợ, thay vì tự kết hợp các primitive không được kiểm thử.

### 6.1. DEK, KEK và key reference

- **DEK:** khóa dùng để mã hóa một đối tượng, một nhóm đối tượng hoặc một phạm vi dữ liệu theo thiết kế.
- **KEK:** khóa giúp bảo vệ/bao bọc DEK; thường được quản lý ở KMS/HSM với policy và audit riêng.
- **Key ID/reference:** tham chiếu tới khóa dùng, thường được giữ trong metadata để hỗ trợ giải mã đúng phiên bản.
- **Encryption context/AAD:** thông tin xác thực đi kèm ciphertext khi cơ chế hỗ trợ; có thể ràng buộc một số thuộc tính như tenant, asset ID hoặc mục đích/phiên bản đã được xác minh.

Không đưa **DEK bản rõ, KEK bản rõ, secret, token giải mã** vào metadata, log hoặc file bên ngoài. Key ID và encryption context cũng có thể tiết lộ cấu trúc tổ chức nếu phơi công khai, nên cần phân quyền phù hợp.

### 6.2. Nhãn nên ảnh hưởng key scope như thế nào?

Chính sách có thể quy định:

- Dữ liệu cấp thấp dùng khóa nền tảng theo phạm vi dịch vụ/vùng lưu khi phù hợp.
- Dữ liệu `CONFIDENTIAL` cần tách key scope theo hệ thống hoặc miền nghiệp vụ.
- Dữ liệu `RESTRICTED` có thể cần tách theo tenant, loại tài sản, nhóm đối tác hoặc mục đích, tùy threat model và khả năng quản lý.
- Một service chỉ được dùng khóa cần thiết; quyền sử dụng khóa của hệ thống không mặc nhiên kéo theo quyền đọc mọi record.
- Hoạt động khôi phục phải có lối truy cập khóa được quản lý, không tạo một tài khoản “all decrypt” không kiểm soát.

**Không có quy tắc “mỗi record phải có một KMS key riêng” áp dụng cho mọi môi trường.** Quá nhiều khóa có thể tăng chi phí, thời gian xử lý, gánh nặng phục hồi và xác suất cấu hình sai. Chọn phạm vi khóa theo yêu cầu cách ly và khả năng vận hành.

### 6.3. Gắn nhãn vào metadata xác thực

Có thể ghi metadata như:

```yaml
asset_id: orders.shipping_details
classification: RESTRICTED
classification_policy_version: classification-v1
encryption_policy_ref: encryption-policy-v2
encryption_profile: sensitive-field-protection
key_ref: kms-key-scope-shipping
ciphertext_format_version: 2
label_verification_state: verified
```

Ví dụ chỉ mô tả **định danh và tham chiếu**. Phải có cách bảo vệ tính xác thực hoặc kiểm tra nguồn metadata, bởi nếu một client sửa nhãn từ `RESTRICTED` thành `PUBLIC` rồi gửi lại, hệ thống không được bỏ qua bảo vệ.

Nếu sử dụng dữ liệu nhãn/asset ID làm **associated data**, bảo đảm dữ liệu cần cho giải mã có thể tái tạo và được version, không thay đổi tùy tiện khi rename asset. Thay đổi nhãn hoặc policy cần quy trình migration, không phải sửa metadata rồi khiến ciphertext không thể giải mã.

### 6.4. Rotation không đồng nghĩa re-encryption toàn bộ

Cần phân biệt:

- **Đổi phiên bản KEK/rotate wrapping key:** tùy cơ chế, có thể thay cách bao bọc DEK mà không phải giải mã/mã hóa lại toàn bộ nội dung.
- **Đổi DEK/re-encrypt dữ liệu:** có thể cần đọc, giải mã bằng khóa cũ, mã hóa lại theo khóa mới và cập nhật metadata.
- **Thu hồi/khóa quyền sử dụng key:** ngăn những thao tác mới nhưng không tự thu hồi bản rõ hoặc khóa đã được cache/export trước đó.
- **Xử lý khi nghi ngờ key bị lộ:** đánh giá phạm vi ciphertext, bên có quyền, khả năng truy cập, bản sao và các bước khắc phục thích hợp.

Không tuyên bố “rotation đã bảo vệ tất cả dữ liệu cũ” nếu chưa kiểm tra cơ chế cụ thể và vòng đời key version.

## 7. Enforcement: nhãn trở thành quyết định mã hóa như thế nào?

Một mô hình thực thi cần phân biệt **nguồn nhãn**, **policy decision** và **policy enforcement**.

```mermaid
flowchart TD
    D[Asset / Field / Object] --> M[Lookup nhãn đáng tin]
    M --> V{Label hợp lệ và còn hiệu lực?}
    V -->|Không| R[Fallback thận trọng, cần review]
    V -->|Có| P[Resolve encryption policy]
    P --> C{Operation / context}
    C -->|Write| W[Chọn profile mã hóa trước khi lưu]
    C -->|Read| Q[Xác thực quyền, mục đích và giải mã nếu được phép]
    C -->|Export| E[Giảm field, bảo vệ bản xuất và bên nhận]
    C -->|Transform| T[Đánh giá lại tập dẫn xuất và propagation]
    W --> A[(Audit metadata an toàn)]
    Q --> A
    E --> A
    T --> A
```

### 7.1. Nguồn nhãn phải đáng tin

Không cho request tự khai `classification=PUBLIC` để vượt mã hóa. Nguồn tin cậy có thể là classification registry, metadata asset đã được phê duyệt hoặc thuộc tính được xác thực từ producer. Khi chuyển đổi, cần kiểm tra provenance và version.

Nếu một hệ thống đọc nhãn từ tag của object storage, phải kiểm tra ai được phép **sửa tag**. Nếu người có quyền upload cũng có quyền gỡ nhãn để truy xuất bằng policy thấp hơn, việc gắn label không còn là ranh giới tin cậy.

### 7.2. Tham số quyết định không chỉ là nhãn

Một quyết định hoàn chỉnh có thể xét:

| Tham số | Câu hỏi |
|---|---|
| `classification` | Dữ liệu cần mức bảo vệ nào? |
| `data_category` | Có thông tin cá nhân, tài chính, secret hoặc loại đặc thù không? |
| `asset_id`, `field_id` | Đúng đối tượng nào, nằm ở đâu? |
| `environment` | Production, staging, backup hay archive? |
| `operation` | Ghi, đọc, export, replicate, backup, restore hay delete? |
| `purpose_id` | Dữ liệu được xử lý vì mục đích nào? |
| `identity/role` | Service hoặc người thực hiện là ai, có quyền trong phạm vi không? |
| `destination/recipient` | Có chuyển dữ liệu sang vùng/đối tác khác không? |
| `policy_version` | Quy tắc nào đang có hiệu lực, có cần migration không? |
| `exception_state` | Có ngoại lệ hợp lệ, còn hiệu lực và có biện pháp bù không? |

Nhãn có thể dẫn tới **mức kiểm soát tối thiểu**, trong khi điều kiện rủi ro hoặc pháp lý cụ thể đòi hỏi bổ sung. Chính sách không được mặc định rằng dữ liệu cùng nhãn luôn được chia sẻ hoặc giải mã như nhau.

### 7.3. Chính sách đối với nhãn thiếu và xung đột

Các trường hợp cần xử lý: `UNLABELED`, `STALE`, nhãn khác nhau giữa registry và file, dataset mới do join, header event bị mất, hoặc object copy không giữ tag.

Với thao tác có khả năng phơi lộ, có thể áp **default bảo vệ thận trọng**, ngăn export ngoài phạm vi hoặc đưa vào quy trình review; nhưng chính sách fallback cần được thiết kế để tránh làm gián đoạn không cần thiết các hoạt động thiết yếu. Mọi ngoại lệ phải có owner, phạm vi và thời hạn.

**Tuyệt đối không định nghĩa “nếu lookup label lỗi thì coi là PUBLIC và giải mã không hạn chế”.**

## 8. Chính sách mẫu: mapping nhãn sang encryption profile

Ví dụ dưới đây là **metadata chính sách giả định**, không phải cấu hình trực tiếp của một nhà cung cấp hay tiêu chuẩn pháp lý. Nó chỉ thể hiện nguyên tắc ánh xạ.

```yaml
policy_id: encryption-by-classification
policy_version: 2
owner: security-architecture
status: example_only

baseline:
  production_storage_encryption: required
  authenticated_transport: required
  access_control: required
  secrets_in_logs: prohibited
  key_material_in_application_config: prohibited

profiles:
  standard:
    storage: managed_encryption
    transport: approved_secure_channel
    key_scope: service_or_storage_boundary
    audit_key_use: baseline
  sensitive:
    storage: managed_encryption
    field_encryption_review: required_by_threat_model
    transport: approved_secure_channel
    key_scope: separate_business_domain
    audit_key_use: elevated
  highly_sensitive:
    storage: managed_encryption
    field_encryption_review: mandatory_assessment
    transport: approved_secure_channel
    key_scope: restricted_authorized_workload
    audit_key_use: elevated
    plaintext_export: explicit_approval_required

label_mapping:
  PUBLIC: standard
  INTERNAL: standard
  CONFIDENTIAL: sensitive
  RESTRICTED: highly_sensitive

on_missing_or_unverified_label:
  high_risk_export: deny_pending_review
  ordinary_write: apply_approved_conservative_profile
  alert_owner: true

review_triggers:
  - added_sensitive_field
  - new_recipient
  - new_data_store
  - new_export_path
  - key_scope_change
  - classification_change
  - cryptography_profile_change
```

Chính sách trên **không chứa thuật toán/cấu hình an toàn đủ để triển khai ngay**. Tên `managed_encryption` hay `approved_secure_channel` phải được ánh xạ sang nền tảng và profile mật mã đã được kiểm chứng bởi nhóm phụ trách. `status: example_only` nhấn mạnh đây không phải policy đang có hiệu lực.

### 8.1. Pseudocode điều phối chính sách

```text
onPersist(asset, data, actor, context):
    trustedLabel = classificationRegistry.lookup(asset.id)
    profile = encryptionPolicy.resolve(trustedLabel, context)
    authorization.require(actor, "write", asset, context.purpose)
    encrypted = approvedEncryptionService.encrypt(data, profile, context)
    storage.write(asset, encrypted)
    audit.writeMetadataOnly(asset.id, profile.id, outcome)

onExport(asset, actor, purpose, destination):
    authorization.require(actor, "export", asset, purpose)
    trustedLabel = classificationRegistry.lookup(asset.id)
    rules = policy.resolveExport(trustedLabel, destination, purpose)
    fields = purposeRegistry.minimumApprovedFields(purpose, destination)
    result = dataService.readApprovedFields(asset, fields)
    protectedCopy = exportProtection.apply(result, rules)
    exportService.deliver(protectedCopy, destination)
    audit.writeMetadataOnly(asset.id, destination.id, outcome)
```

Đoạn trên là **pseudocode về thứ tự kiểm soát**, không phải triển khai mật mã hoặc API thực tế. Ở hệ thống có giao dịch hoặc truy cập bất đồng bộ, phải xử lý race, policy version, timeout, xác thực service, error handling và cơ chế audit sao cho không vô tình phát tán bản rõ.

**Lưu ý:** `approvedEncryptionService.encrypt` phải dùng cơ chế được chứng nhận/phê duyệt trong ngữ cảnh, không đồng nghĩa gọi một hàm tự xây bất kỳ có tên “encrypt”.

## 9. Phân quyền giải mã: key access không phải data access

Một nguyên tắc quan trọng là **quyền đọc ciphertext, quyền gọi decrypt và quyền đọc dữ liệu nghiệp vụ là những quyền khác nhau**.

### 9.1. Một luồng giải mã hợp lệ cần nhiều điều kiện

Giả sử Shipping Service cần đọc điện thoại và địa chỉ người nhận của **một đơn đang giao**. Một thiết kế có thể đòi hỏi:

1. Service đã được xác thực đúng danh tính workload.
2. Operation phục vụ mục đích giao hàng đã được phê duyệt.
3. Service có quyền đọc **đơn cụ thể**, không phải mọi dữ liệu trong bảng.
4. Service được sử dụng key scope phù hợp.
5. Chỉ những trường cần được giải mã và đưa vào response.
6. Bản rõ không được ghi vào log/trace ngoài nhu cầu; event export theo policy riêng.
7. Việc dùng khóa và truy cập được ghi nhận bằng **metadata tối thiểu**.

Một chính sách KMS cấp `Decrypt` cho workload là **điều kiện cần nhưng không đủ** để cho phép ứng dụng đọc mọi hồ sơ. Ngược lại, chỉ phân quyền ở ứng dụng mà không bảo vệ khóa có thể khiến một tài khoản hạ tầng dùng khóa ngoài ý muốn.

### 9.2. Phân tách vai trò và trách nhiệm

| Vai trò | Quyền nên cân nhắc | Không nên mặc định |
|---|---|---|
| Data Owner | Quyết định mục đích/nhãn, xem trạng thái kiểm soát | Có quyền lấy DEK hoặc đọc mọi bản rõ |
| Security/Key Administrator | Quản lý policy, giám sát key lifecycle | Tự được đọc dữ liệu nghiệp vụ của mọi khách |
| Application Service | Dùng khóa trong phạm vi workflow được phép | Dùng một key cho mọi tenant, mọi mục đích |
| SRE/Infrastructure | Vận hành hạ tầng và phục hồi có phê duyệt | Tự giải mã dữ liệu khách chỉ vì quản trị storage |
| Auditor/Governance | Xem bằng chứng policy/usage phù hợp | Được xem raw secret hoặc plaintext |
| Export Worker | Bảo vệ bản xuất theo người nhận và field | Giải mã toàn bảng rồi ghi CSV ra thư mục chia sẻ |
| Vendor/Partner | Nhận dữ liệu tối thiểu theo thỏa thuận | Dùng toàn bộ key nội bộ hoặc truy cập KMS của tổ chức mặc định |

Quyền thực tế phụ thuộc kiến trúc và dịch vụ KMS được chọn. Mục tiêu là **least privilege, tách nhiệm vụ và khả năng kiểm tra**.

### 9.3. Không ghi bí mật khóa vào biến môi trường hoặc log một cách tùy tiện

Các hệ thống thường cần cấu hình để truy cập dịch vụ KMS, nhưng **không nên nhúng key material bản rõ vào source control, image, ticket, log hoặc file cấu hình dễ sao chép**. Ưu tiên cơ chế danh tính workload và secrets management phù hợp. Cần rà soát cả debug dump, exception message, APM baggage và crash report.

## 10. Vòng đời khóa: tạo, sử dụng, xoay, thu hồi và phục hồi

Khóa mã hóa cũng có vòng đời riêng. Một policy theo nhãn không hoàn chỉnh nếu chỉ ghi “encrypt at rest” mà không giải thích **ai quản lý khóa, khóa còn hiệu lực bao lâu và nếu khóa bị mất thì dữ liệu sẽ ra sao**.

### 10.1. Quy trình quản trị khóa

1. **Cấp phát:** chọn key scope, owner, mục đích và chính sách sử dụng; tạo bằng dịch vụ/phương pháp đã được phê duyệt.
2. **Vận hành:** cấp quyền tối thiểu cho workload, kiểm tra thao tác encrypt/decrypt/unwrap và hạn chế công cụ quản trị.
3. **Giám sát:** ghi nhận key use, thay đổi quyền, thao tác nhạy cảm và các sự kiện bất thường, không ghi bản rõ khóa.
4. **Rotation/renewal:** xem lịch rotation, cách xử lý DEK cũ, key version và tính tương thích của dữ liệu lịch sử.
5. **Thu hồi hoặc chặn quyền:** quy trình ứng cứu khi quyền hoặc khóa bị lộ, cân nhắc tác động đến dịch vụ.
6. **Backup và recovery:** bảo đảm các bản dữ liệu cần khôi phục có **đường khôi phục khóa được phép**, không tạo một bản khóa bí mật không được kiểm soát.
7. **Kết thúc vòng đời:** xóa/hủy khóa và ciphertext theo chính sách, kiểm tra các dữ liệu khác dùng chung khóa trước khi vô hiệu hóa.

### 10.2. Điều gì xảy ra khi KMS không sẵn sàng?

Nếu một service cần KMS để giải mã đơn hàng trong production, sự cố KMS có thể ảnh hưởng availability. Phải cân bằng bảo mật với khả năng phục hồi:

- Xác định SLO, retry/backoff, timeout và cơ chế cache key theo khả năng dịch vụ/phân tích rủi ro.
- Không tự động hạ yêu cầu mã hóa hoặc ghi plaintext xuống đĩa khi KMS lỗi.
- Thiết kế chế độ lỗi rõ ràng: từ chối hoạt động nhạy cảm, chuyển luồng xử lý hoặc dùng cơ chế dự phòng đã được phê duyệt.
- Kiểm thử khả năng khôi phục service, quyền và key sau incident.
- Có runbook cho rotation, rollback an toàn, key compromise và phục hồi vùng lưu.

**Không nên mặc định “fail open”** trong kịch bản giải mã. Một hệ thống có thể cần duy trì một số tính năng không nhạy cảm, nhưng thao tác truy cập bản rõ phải tuân thủ policy và threat model.

### 10.3. Cryptographic erasure không phải đáp án mặc định

**Cryptographic erasure** thường chỉ việc làm dữ liệu mã hóa không còn khả năng giải mã bằng cách hủy/thay trạng thái khả dụng của khóa phù hợp. Nó có thể hữu ích trong một số thiết kế, nhưng cần xác minh:

- Mọi bản sao liên quan có thực sự ở dạng ciphertext dưới key scope cần hủy không?
- Có plaintext trong cache, log, export, memory, snapshot hoặc bên nhận không?
- Khóa có dùng chung cho dữ liệu khác vẫn cần giữ không?
- Có bản backup key, key version, wrapped DEK hoặc bản khôi phục nào còn khả dụng không?
- Có nghĩa vụ giữ hoặc yêu cầu phục hồi nào cản trở việc hủy khóa không?

**Không tuyên bố “đã xóa dữ liệu hoàn toàn” chỉ vì vô hiệu hóa một khóa** nếu chưa xác minh các nơi tồn tại bản rõ hoặc khóa khác. Cryptographic erasure không tự thay thế workflow xóa thông thường.

## 11. Nhãn và mã hóa qua data map: không bỏ sót bản sao

Một hệ thống có thể mã hóa đúng database nguồn nhưng tạo bản sao ít được kiểm soát hơn trong export, log, cache, queue, analytic store hoặc môi trường test.

```mermaid
flowchart TD
    I[Inventory + Classification] --> P[Encryption Policy]
    P --> D[(Database / Object Store)]
    D --> A[Business API / Worker]
    A -->|Có bản rõ khi cần| B[Business Operation]
    A --> Q[(Queue / Retry / DLQ)]
    A --> L[(Log / Trace)]
    D --> X[Export / BI / Analytics]
    D --> S[(Snapshot / Backup)]
    D --> T[Staging / Test]
    X --> V[Vendor / External Recipient]
    Q --> C[Consumer Services]
    P -.-> Q
    P -.-> L
    P -.-> X
    P -.-> S
    P -.-> T
```

Các đường chấm chỉ **yêu cầu đánh giá bảo vệ**, không ngụ ý một key được dùng chung cho tất cả nơi. Mỗi nơi phải xác định data category, classification, trường/bản ghi thực nhận, key scope, người được giải mã, retention và người chịu trách nhiệm.

### 11.1. Log và trace

**Log không nên là kho plaintext dự phòng**. Trước khi giải mã hoặc xuất dữ liệu, cần kiểm tra các nơi log có thể ghi:

- Raw request/response hoặc exception chứa object khách hàng.
- SQL parameter, URL query, header xác thực và token.
- Tracing attribute, baggage hoặc body được SDK thu tự động.
- Thông tin từ key service, lỗi decrypt, key material hoặc ciphertext nhạy cảm.

Với log vận hành, có thể dùng request reference và mã lỗi thay cho thông tin liên hệ. Cần kiểm tra **happy path, error path, timeout, retry và exception handler**. Mã hóa log at rest không biện minh cho việc ghi dữ liệu thừa.

### 11.2. Cache và search index

Cache có thể giữ bản rõ để tăng hiệu năng, làm suy yếu lợi ích của encryption at rest ở database. Search index có thể cần khả năng truy vấn trên các thuộc tính đã giải mã. Trước khi chọn giải pháp, hỏi:

- Có cần giữ dữ liệu định danh trong cache/index hay chỉ reference?
- Có thể che, tokenization hoặc giảm độ chi tiết không?
- Cache có TTL, quyền, mã hóa phù hợp và cách invalidation khi sửa/xóa?
- Search query có khiến người dùng chưa có quyền tìm được thông tin không?
- Index/replica/backup có khóa và retention riêng không?

Không nên mặc định rằng một field đã encrypted ở nguồn **sẽ encrypted trong mọi index và file tạm**.

### 11.3. Message broker, retry và DLQ

Payload có thể được mã hóa bởi cơ chế storage của broker và kênh truyền, nhưng vẫn cần xác định **consumer nào được đọc**, dữ liệu trong retry/DLQ tồn tại bao lâu và khi nào nó được giải mã để xử lý.

Nếu header chứa nhãn, ID tenant hay key reference, cần xác thực nguồn và chống sửa metadata. Nếu có biến đổi hoặc replay, phải kiểm tra label/policy version còn hiệu lực, tránh giải mã bởi consumer không được phép.

### 11.4. Export và bên thứ ba

Khi xuất dữ liệu `RESTRICTED` cho đối tác vận chuyển:

1. Xác định purpose và bộ field được phép.
2. Áp quyền theo đơn, người nhận và mục đích.
3. Chỉ giải mã những trường cần thiết khi chuẩn bị payload.
4. Chuyển qua kênh bảo vệ và xác thực người nhận.
5. Xác định ai giữ key sau khi gửi file, nếu file được mã hóa cho bên nhận.
6. Ghi owner, vòng đời, bên nhận và cơ chế xóa/theo dõi bản sao.
7. Tránh lưu file plaintext tạm trong thư mục rộng quyền hoặc email nội bộ.

Không chuyển **khóa KMS nội bộ** cho đối tác chỉ để đối tác giải mã một file. Thiết kế cơ chế bảo vệ dữ liệu trao đổi và quản lý quyền khóa riêng theo thỏa thuận và các công cụ phù hợp.

### 11.5. Backup và restore

Backup được mã hóa nhưng không có quyền khôi phục khóa phù hợp có thể **không thể phục hồi dữ liệu**. Ngược lại, giữ một key dự phòng không được kiểm soát là rủi ro lớn.

Yêu cầu đối với backup gồm: nơi lưu, nhãn, vùng khóa, người có quyền restore/decrypt, retention, version, thử nghiệm khôi phục và xử lý dữ liệu đã hết hạn/xóa hợp lệ sau khi phục hồi snapshot cũ.

Một bản backup mã hóa có thể nằm ngoài tuyến nghiệp vụ bình thường, nhưng **không được bỏ qua khỏi inventory và data map**.

### 11.6. Staging và dữ liệu kiểm thử

Dữ liệu production được mã hóa ở database không có nghĩa khi sao chép sang staging sẽ luôn được bảo vệ tương đương. Trước tiên cần hỏi **có thể dùng synthetic data không**. Nếu phải dùng một tập được biến đổi hoặc dữ liệu thật theo ngoại lệ, cần đánh giá quyền, key scope, khả năng liên kết, retention và cơ chế xóa.

Không tái sử dụng một bộ khóa production trên mọi môi trường một cách mặc định. Tách môi trường và quyền giải mã nhằm giảm phạm vi tác động khi tài khoản test hoặc môi trường phát triển bị lộ.

## 12. Gắn mã hóa với minimization, masking, retention và xóa

### 12.1. Không thu thập dữ liệu thừa rồi mã hóa để “an toàn”

Giả sử để giao hàng chỉ cần tên, điện thoại và địa chỉ nhận. Nếu form còn thu ngày sinh, sở thích marketing và lịch sử duyệt web, việc mã hóa toàn bộ trường **không biến chúng thành cần thiết cho giao hàng**.

Thứ tự suy nghĩ nên là:

1. Xác định mục đích và điều kiện xử lý cần đánh giá.
2. Chọn trường và phạm vi bản ghi tối thiểu.
3. Xác định nơi nhận và thời gian cần sử dụng.
4. Gắn nhãn cho tập dữ liệu thực sự cần.
5. Áp mã hóa, quyền và masking phù hợp.
6. Quản lý bản sao, retention và xóa có bằng chứng.

### 12.2. Masking trước khi đưa dữ liệu ra UI

Để hỗ trợ khách hàng, API có thể chỉ trả điện thoại đã che và trạng thái đơn, thay vì giải mã toàn bộ hồ sơ rồi gửi xuống frontend để che bằng CSS/JavaScript. Cần bảo đảm quyền được kiểm tra ở server và dữ liệu thừa không nằm trong response hoặc cache client.

Mã hóa trường ở database không thay thế **field projection**, còn masking không thay thế mã hóa bản nguồn khi cần.

### 12.3. Retention không chỉ là thời gian giữ khóa

Một record có thể đến hạn xóa theo mục đích, trong khi key vẫn dùng để giải mã nhiều record khác. Vì thế phải thiết kế deletion ở nơi lưu và bản sao, không lấy lịch rotation key làm retention cho mọi dữ liệu.

Tương tự, hủy key một cách không kiểm soát có thể khiến dữ liệu vẫn cần giữ vì nghĩa vụ hợp lệ **không thể truy cập**, tạo rủi ro availability và pháp lý. Cần phân biệt retention policy, data deletion, key lifecycle và disaster recovery.

### 12.4. Khi dữ liệu được khôi phục từ backup

Dữ liệu đã xóa/hết hạn ở primary có thể xuất hiện lại khi restore snapshot cũ. Quy trình khôi phục phải xét yêu cầu xóa hoặc thay đổi quyền đã phát sinh sau thời điểm backup, tái áp dụng chính sách trước khi đưa bản khôi phục vào sử dụng bình thường.

Một backup được mã hóa đúng không tự bảo đảm rằng dữ liệu bên trong **còn được phép giữ hoặc sử dụng**.

## 13. Ví dụ xuyên suốt: ứng dụng giao hàng

Một nền tảng bán hàng quản lý `orders.shipping_details` gồm `shipment_id`, `recipient_name`, `recipient_phone`, `delivery_address` và `shipment_status`. Người dùng muốn xem tiến độ giao đơn; Shipping Worker cần gửi thông tin cần thiết tới đối tác; BI cần báo cáo số đơn theo vùng.

### 13.1. Xác định mục đích, nhãn và phạm vi

**Purpose statement mẫu:** “Sử dụng thông tin người nhận và đơn đang xử lý để điều phối vận chuyển, liên hệ khi giao và cập nhật trạng thái giao hàng”.

Một chính sách nội bộ **giả định** có thể đánh giá:

| Tài sản/trường | Nội dung và mức cần xét | Chính sách mã hóa và kiểm soát minh họa |
|---|---|---|
| `recipient_phone`, `delivery_address` | Liên quan cá nhân, dùng cho giao đơn; nhãn hạn chế theo policy | Mã hóa storage, xem xét field encryption; service giải mã theo đơn và mục đích |
| `recipient_name` | Liên quan người nhận | Bảo vệ phù hợp; chỉ đưa vào payload khi cần |
| `shipment_id` | Mã tham chiếu có thể liên kết tới cá nhân | Không coi là public mặc định; kiểm tra quyền ánh xạ |
| `shipment_status` | Trạng thái giao hàng; có thể nhạy cảm khi gắn cá nhân | API kiểm tra quyền theo đơn; không chỉ nhìn tên trường |
| `shipping.dispatch_event` | Payload gửi queue và vendor | Bảo vệ kênh/lưu, giới hạn consumer; tránh copy raw profile |
| `shipping_error_log` | Request reference, error code | Không ghi điện thoại, địa chỉ hoặc key material |
| `shipping_export.csv` | File nhiều đơn gửi bên nhận | Field-minimized, quyền xuất, mã hóa trao đổi theo tích hợp và lifecycle |
| `shipping_metrics` | Số đơn đã tổng hợp | Đánh giá lại khả năng nhận diện; bảo vệ baseline theo môi trường |
| `orders_backup` | Snapshot chứa dữ liệu nguồn | Mã hóa phù hợp, key recovery, quyền restore, retention/xóa sau restore |

**Không có kết luận pháp lý hay ngưỡng nhãn cố định** từ bảng này. Việc chọn field encryption, key scope, thời hạn lưu và quyền đối tác cần dựa trên threat model và policy được phê duyệt.

### 13.2. Một thiết kế dễ sai

Một đội bật TDE trên database và mã hóa toàn bộ backup, sau đó cho một service dùng quyền giải mã rộng để xuất bảng khách hàng. API export không lọc theo đơn và nhân viên có quyền xem dashboard có thể tải mọi địa chỉ.

**Phân tích:** TDE giải quyết một số tình huống mất quyền kiểm soát ở tầng storage nhưng **không ngăn truy cập quá mức qua ứng dụng**. Khóa được dùng đúng kỹ thuật vẫn có thể phục vụ hành động không được phép.

**Khắc phục:** kiểm tra actor, purpose và phạm vi đơn ở server; giảm trường, cấp quyền giải mã giới hạn; bảo vệ file xuất và người nhận; ghi audit metadata; cập nhật data map; áp retention và xóa theo workflow. Nếu dữ liệu thừa đã bị log hoặc copy, xử lý các bản sao lịch sử theo chính sách.

### 13.3. Kiểm tra cho từng vai trò

| Vai trò | Cần biết/được làm | Không nên được phép mặc định |
|---|---|---|
| Support Agent | Xem trạng thái đơn và liên hệ đã masking khi cần | Tải toàn bộ thông tin giao hàng của mọi khách |
| Shipping Worker | Giải mã trường cần cho đơn đang giao, gửi cho vendor hợp lệ | Giải mã dữ liệu mục đích marketing |
| BI Analyst | Xem số liệu đã tổng hợp và phù hợp | Sử dụng key để truy cập hồ sơ gốc |
| SRE | Theo dõi lỗi và khả năng phục hồi, thao tác hạ tầng theo quyền | Xem mọi bản rõ chỉ vì có quyền quản trị database |
| Key Administrator | Quản trị KMS/key lifecycle theo quy trình | Được tự quyền đọc nội dung khách |
| Vendor | Nhận đúng trường, dùng đúng mục đích trong thỏa thuận | Nhận key nội bộ hoặc truy cập dataset nguồn |

## 14. Đánh giá ngoại lệ và tình huống đặc biệt

### 14.1. Hệ thống cũ chưa hỗ trợ mã hóa cấp trường

Nếu threat model chỉ ra yêu cầu bảo vệ mà hệ thống cũ chưa đáp ứng, cần hồ sơ ngoại lệ: tài sản, nhãn, tác động, ràng buộc kỹ thuật, biện pháp bù, thời hạn, owner, người có thẩm quyền và kế hoạch khắc phục.

Không dùng việc “legacy system” để mặc định miễn tất cả yêu cầu. Có thể cần hạn chế quyền, giảm dữ liệu lưu, tách môi trường, bảo vệ access path và theo dõi thời hạn xử lý.

### 14.2. Bài toán tìm kiếm trên dữ liệu đã mã hóa

Một service muốn tra cứu theo email hoặc điện thoại nhưng dữ liệu lưu ở dạng ciphertext. Không nên mặc định chuyển sang một chế độ mã hóa yếu hơn hoặc dùng hash thuần của dữ liệu dễ đoán rồi coi như ẩn danh.

Có thể cân nhắc redesign nghiệp vụ, tìm kiếm qua service có quyền, index riêng được bảo vệ, tokenization có quản lý hoặc giải pháp được đánh giá. Mỗi phương án có trade-off về leakage, chi phí và khả năng kiểm toán; phải đánh giá theo threat model.

### 14.3. Chia sẻ cho bên ngoài nhưng không chia sẻ khóa

Khi đối tác cần bản rõ để giao hàng, không phải mọi tình huống đều yêu cầu đối tác có quyền giải mã dữ liệu lưu trữ của tổ chức. Có thể gửi **payload tối thiểu** qua kênh an toàn và quản trị nghĩa vụ bên nhận, thay vì cấp quyền KMS nội bộ.

Nếu cần trao đổi file được mã hóa, phải có quy trình xác thực người nhận, phân phối/khôi phục khóa phù hợp, xoay và thu hồi quyền, nhưng không đưa khóa vào cùng email hoặc file một cách không kiểm soát.

### 14.4. Nâng/hạ nhãn sau khi dữ liệu đã mã hóa

Khi dataset đổi từ `CONFIDENTIAL` sang `RESTRICTED`, không chỉ sửa badge. Cần đánh giá:

- Profile hiện tại có còn phù hợp không?
- Có phải chuyển key scope hoặc tái mã hóa không?
- Bản copy cũ, cache, backup và export còn theo chính sách trước không?
- Client/service nào có quyền giải mã và có cần thu hẹp?
- Dữ liệu đã chia sẻ bên ngoài cần cập nhật nghĩa vụ, xử lý hoặc hạn chế thế nào?
- Có đủ khả năng phục hồi dữ liệu sau chuyển đổi không?

Việc hạ nhãn lại càng cần phê duyệt rõ; không mặc nhiên giải mã rộng hoặc bỏ mã hóa chỉ vì một công cụ gợi ý nhãn thấp hơn.

## 15. Kiểm chứng và bằng chứng về encryption policy theo label

### 15.1. Bằng chứng ở cấp thiết kế

- Mapping từ label tới profile và policy version.
- Asset/data map đầy đủ, gồm nơi chứa ciphertext, bản rõ và bản sao.
- Threat model và quyết định vì sao chọn mã hóa cấp lưu trữ, ứng dụng hay trường.
- Danh sách key scope, owner và quyền encrypt/decrypt/unwrap.
- Quy trình rotation, recovery, compromise, retention, deletion và ngoại lệ.

### 15.2. Kiểm chứng kỹ thuật

| Kiểm tra | Trường hợp | Kết quả mong đợi |
|---|---|---|
| **Label-policy resolution** | Asset `RESTRICTED` được ghi mới | Policy đúng version và profile được chọn từ nguồn nhãn đáng tin |
| **Client spoofing** | Client tự gửi `classification=PUBLIC` | Không làm yếu mã hóa hoặc bypass quyền |
| **Missing/stale label** | Catalog lỗi hoặc nhãn xung đột | Fallback theo policy, không tự mở export/bản rõ |
| **At-rest coverage** | Database, object, backup, replica | Các nơi liên quan có cơ chế mã hóa phù hợp; không bỏ sót file tạm |
| **In-transit coverage** | API/gateway/broker/vendor | Xác thực kết nối và bảo vệ trên các hop theo thiết kế |
| **Unauthorized decrypt** | Workload/role không có quyền gọi giải mã | Bị từ chối; ghi audit metadata an toàn |
| **Record-level access** | Service có key nhưng xin đơn ngoài phạm vi | Bị từ chối bởi authorization nghiệp vụ |
| **Export** | Xuất file hạn chế | Chỉ field và bản ghi cần, có protection người nhận và TTL |
| **Log/error path** | Error, timeout, retry, decrypt failure | Không lộ plaintext, token, key material hoặc payload dư |
| **Key rotation** | Đổi key version/rewrap/re-encrypt | Dữ liệu hợp lệ vẫn đọc được theo quyền, bản cũ xử lý đúng |
| **KMS outage** | Key service không sẵn sàng | Không fallback ghi plaintext; hành vi fail được thiết kế và kiểm thử |
| **Backup restore** | Khôi phục snapshot và khóa | Phục hồi được khi có quyền; quyền/lifecycle/xóa sau restore đúng |
| **Staging** | Copy dữ liệu hoặc fixture kiểm thử | Ưu tiên synthetic data, không dùng key production không kiểm soát |
| **Label upgrade/downgrade** | Thay classification | Policy, key scope, quyền và bản sao được review lại |

Không thể chỉ nhìn biểu tượng “Encrypted” trên console rồi kết luận toàn bộ luồng bảo vệ đã hoàn tất. Cần ghi **phạm vi asset, môi trường, phiên bản, phương thức kiểm tra và những ngoại lệ**.

### 15.3. Theo dõi drift sau phát hành

Các thay đổi có thể làm mất hiệu lực chính sách:

- Thêm trường nhạy cảm, dataset mới hoặc join với nguồn khác.
- Thêm object bucket, cache, search index, log collector, backup hoặc nơi nhận.
- Thay đổi key policy/IAM, workload identity, service account hoặc vendor.
- Nâng cấp thư viện crypto, SDK hay cấu hình TLS/KMS.
- Thay policy classification, nhãn hoặc version.
- Thêm đường export, report, test hoặc migration.
- Thay đổi retention, yêu cầu xóa hoặc cách khôi phục backup.

Có thể tự động đối chiếu registry với cấu hình hạ tầng, schema và kết quả test; tuy nhiên **phát hiện tự động chỉ là tín hiệu**, không thay thế đánh giá bởi owner và kiểm tra trường hợp biên.

## 16. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Hướng xử lý |
|---|---|---|
| “`RESTRICTED` là một thuật toán mã hóa.” | Không biết tầng bảo vệ, khóa và phạm vi thực thi | Định nghĩa profile và threat model rõ |
| “`PUBLIC` không cần TLS.” | Bỏ qua bảo vệ phiên, xác thực và tính toàn vẹn | Có baseline chung theo môi trường |
| “Đã bật TDE là an toàn khi API bị lạm dụng.” | Service hợp lệ vẫn có thể trả dữ liệu bản rõ ngoài quyền | Authorization theo record/field/purpose |
| “Mã hóa là thay thế minimization.” | Vẫn thu và giữ dữ liệu không cần thiết | Loại field, giảm bản sao trước khi mã hóa |
| “Người có key được xem mọi dữ liệu.” | Mất phân tách nhiệm vụ, quyền quá rộng | Tách key permission với business authorization |
| “Client gửi label gì thì dùng label đó.” | Có thể hạ chính sách bằng cách giả mạo metadata | Lookup nhãn từ nguồn đáng tin và xác thực |
| “Nhãn thiếu thì cứ coi là PUBLIC.” | Dữ liệu chưa phân loại có thể bị xử lý quá rộng | Fallback thận trọng, review và cảnh báo |
| “Encryption at rest bảo vệ cả log plaintext.” | Bản rõ vẫn được phát tán qua pipeline | Không log dữ liệu thừa; áp bảo vệ log riêng |
| “Key rotation tự đổi mọi ciphertext.” | Dữ liệu lịch sử có thể còn theo version cũ | Phân biệt rewrap, re-encrypt và revoke |
| “Hủy KMS key là đã xóa mọi dữ liệu.” | Bản rõ, cache, export, key backup hoặc key dùng chung còn | Inventory, key scope và deletion verification |
| “Backup encrypted không cần test restore.” | Mất key có thể khiến dữ liệu không phục hồi | Kiểm thử key recovery/restore có kiểm soát |
| “Field encryption giải quyết mọi tìm kiếm.” | Có thể tạo leak hoặc mất khả năng query | Đánh giá kiến trúc tìm kiếm và trade-off |
| “CSV tải xuống tự giữ nhãn và key policy.” | File mất metadata hoặc lưu bản rõ rộng quyền | Quản trị export và người nhận, mapping bản sao |
| “Staging an toàn vì dùng mạng nội bộ.” | Dữ liệu/khóa production có thể lộ trong môi trường test | Synthetic data, tách môi trường và quyền |
| “Nhãn cao có nghĩa giữ lâu hơn.” | Dữ liệu tồn đọng làm tăng rủi ro | Retention theo mục đích/nghĩa vụ, không theo nhãn đơn lẻ |

## 17. Bài thực hành: thiết kế encryption policy cho dịch vụ giao hàng

**Bối cảnh:** Nền tảng bán hàng quản lý thông tin người nhận ở Order DB, gửi yêu cầu giao qua queue tới Shipping Worker, lưu log tập trung, đưa số liệu vào BI, sao lưu database và gửi một số trường cho đối tác. Nhóm Security đã phê duyệt taxonomy `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`; bảng thông tin giao hàng được đề xuất nhãn hạn chế, chưa thống nhất có cần mã hóa từng field hay không.

### 17.1. Yêu cầu

1. Viết một **threat model ngắn** cho trường điện thoại và địa chỉ người nhận, chỉ rõ rủi ro khi mất storage, lộ backup, service bị lạm dụng, xuất CSV sai quyền hoặc dữ liệu đi vào log.
2. Lập bảng **asset/field → nhãn → trạng thái at rest/in transit/in use → key scope → người được phép giải mã → retention/deletion**.
3. Đề xuất **baseline mã hóa chung** và các yêu cầu bổ sung khi tài sản được đánh giá `CONFIDENTIAL`/`RESTRICTED`; không tự khẳng định một thuật toán cụ thể là bắt buộc.
4. Giải thích sự khác biệt giữa TDE và field encryption: mỗi loại bảo vệ ranh giới nào, hạn chế nào còn tồn tại?
5. Vẽ luồng từ Order DB qua API, queue, Shipping Worker, đối tác, log, BI, backup và staging; đánh dấu nơi có thể xuất hiện bản rõ.
6. Phân quyền service và KMS: ai có thể mã hóa, ai có thể giải mã, ai chỉ xem metadata, ai được export; nêu cách ngăn service có key đọc đơn ngoài phạm vi.
7. Đề xuất xử lý khi label lookup lỗi, key service không sẵn sàng và khi client thử tự hạ nhãn.
8. Trình bày kế hoạch rotation/restore, cùng lý do không nên hủy một key dùng chung chỉ để xóa một đơn.
9. Đề xuất cách giới hạn trường gửi đối tác, ngăn plaintext trong log và thay production dump bằng synthetic test data.
10. Nêu tối thiểu **sáu bằng chứng kiểm thử** về mapping policy, quyền decrypt, at rest, in transit, log, backup và bản xuất.

### 17.2. Gợi ý lời giải

Một bảng quyết định rút gọn:

| Tài sản | Chính sách cần đánh giá | Điểm bản rõ có thể xuất hiện | Bằng chứng |
|---|---|---|---|
| `orders.shipping_details` | Storage encryption, đánh giá field encryption và key isolation theo threat model | Service được phép truy cập trường | Config, quyền key, test record-level access |
| `shipping.dispatch_event` | Bảo vệ queue và kết nối, giới hạn consumer, payload tối thiểu | Producer/consumer khi xử lý | Contract test, broker ACL, schema |
| `shipping_error_log` | Không ghi thông tin liên hệ hoặc secret, bảo vệ log theo nội dung | Exception formatter/SDK | Test normal/error/retry, redaction config |
| `shipping_export.csv` | Field projection, bảo vệ file/kênh và người nhận, TTL | Export worker, đối tác được phép | Export authorization test, mapping asset, lifecycle |
| `backup.orders_snapshot` | Encryption, quyền restore, khả năng khôi phục khóa | Restore workflow có phê duyệt | Restore test và policy key recovery |
| `ops.shipping_metrics` | Đánh giá mức tổng hợp/khả năng nhận diện, baseline storage/transit | Aggregator khi đọc nguồn | Query/schema và quyền BI |
| `staging.orders_fixture` | Ưu tiên synthetic data, tách môi trường và khóa | Test worker | Fixture review, access test |

**Nhận định chính:** Mã hóa database giải quyết một số nguy cơ ở tầng lưu trữ nhưng không ngăn service được phép tạo bản xuất ngoài mục đích. Cần tách quyền giải mã với quyền kinh doanh, giảm trường, quản lý bản sao và vòng đời.

### 17.3. Tình huống nâng cao: nhãn thay đổi

Giả sử đội phân tích bổ sung `customer_behavior_score` gắn với tài khoản vào bảng giao hàng. Trước khi áp policy, người học phải đánh giá lại loại dữ liệu, mục đích, độ liên kết, tác động của tập kết hợp, quyền, key scope và các bản sao.

Không tự dùng profile cũ chỉ vì một vài field vẫn giữ nguyên. Ngược lại, không tự tăng mức mã hóa mọi nơi mà chưa phân tích **nơi nào lưu field mới và ai thật sự cần sử dụng**.

### 17.4. Tiêu chí tự chấm

Một bài làm đạt khi:

- Mô tả rõ threat model, ranh giới tin cậy và nơi cần bản rõ.
- Phân biệt nhãn, policy, thuật toán, key use và business authorization.
- Không đưa raw dữ liệu, secret hoặc key material vào log/metadata kiểm tra.
- Bao phủ queue, export, vendor, log, backup, test và quy trình xóa.
- Có fallback khi mất nhãn hoặc KMS lỗi, không tự hạ mã hóa.
- Nêu được bằng chứng từ triển khai thực tế thay vì chỉ tuyên bố “đã mã hóa”.

## 18. Checklist triển khai encryption policy theo label

- [ ] Taxonomy nhãn và tiêu chí gán nhãn đã được phê duyệt, có asset/data map và owner.
- [ ] Có baseline bảo vệ storage/transit áp dụng theo môi trường, không miễn trừ máy móc chỉ vì nhãn thấp.
- [ ] Mỗi label ánh xạ tới yêu cầu mã hóa và quản lý khóa có giải thích, version và review.
- [ ] Có threat model cho lựa chọn TDE, storage, application/field hoặc message encryption khi cần.
- [ ] Sử dụng dịch vụ/thư viện mật mã được phê duyệt, tránh tự tạo thuật toán hoặc protocol.
- [ ] Nguồn nhãn đáng tin; client không tự hạ nhãn hoặc làm yếu profile qua metadata giả mạo.
- [ ] Có fallback cho nhãn thiếu, stale, conflict và sự cố policy/KMS theo mức rủi ro.
- [ ] Quyền đọc dữ liệu, quyền gọi decrypt và quyền quản trị key được phân tách.
- [ ] Chỉ những service/actor có nhiệm vụ thực sự mới được truy cập bản rõ theo record, field và purpose.
- [ ] DEK/KEK, key scope, version, rotation, recovery và revocation có owner và runbook.
- [ ] Không log key material, credential, raw payload hoặc plaintext không cần thiết.
- [ ] Đã kiểm tra cache, queue/DLQ, search index, object, archive, backup, export và vendor như những nơi lưu riêng.
- [ ] Bản xuất được giới hạn field và bản ghi, kiểm soát người nhận, quyền, retention và xóa.
- [ ] Staging/test ưu tiên synthetic data; không dùng khóa và dữ liệu production ngoài ngoại lệ được phê duyệt.
- [ ] Có cơ chế xử lý dữ liệu hết hạn và yêu cầu xóa hợp lệ, kể cả bản sao sau restore.
- [ ] Đã phân biệt cryptographic erasure với data deletion và không hủy key dùng chung thiếu kiểm soát.
- [ ] Có kiểm thử truy cập trái quyền, label spoofing, KMS outage, rotation, log redaction và restore.
- [ ] Có bằng chứng phiên bản, môi trường, phạm vi test, ngoại lệ và trigger đánh giá lại.

**Ghi nhớ:** **Encryption policy theo label** giúp chuyển kết quả phân loại thành **yêu cầu mật mã và quản lý khóa cụ thể, có thể kiểm chứng**. Để bảo vệ dữ liệu thực chất, chính sách phải xét **threat model, quyền dùng bản rõ, key scope, từng điểm lưu/truyền và tất cả bản sao**, đồng thời duy trì các nguyên tắc **chỉ thu thập đủ, chỉ chia sẻ đúng mục đích, masking phù hợp, retention và xóa đúng vòng đời**.
