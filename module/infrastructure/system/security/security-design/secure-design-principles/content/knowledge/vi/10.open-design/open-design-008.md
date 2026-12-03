# Kiểm thử khi implementation bị quan sát

Một hệ thống có thể hoạt động an toàn khi người ngoài không biết cách nó được xây dựng, nhưng điều gì xảy ra nếu kẻ tấn công **đọc được mã nguồn, suy ra cấu trúc API, biết thuật toán mã hóa, thấy thông báo lỗi và hiểu toàn bộ trình tự xử lý yêu cầu**? Nếu câu trả lời là “khi đó cơ chế bảo vệ sẽ mất tác dụng”, thiết kế đang phụ thuộc quá nhiều vào bí mật của cách triển khai.

Trong **open design**, một nguyên tắc quan trọng là **không lấy việc che giấu thiết kế hoặc cách triển khai làm nền tảng duy nhất của an toàn**. Mô hình thường được liên hệ với nguyên tắc Kerckhoffs trong mật mã: hệ thống vẫn cần giữ được những thuộc tính bảo mật đã đặt ra ngay cả khi đối thủ hiểu cơ chế, ngoại trừ các bí mật được xác định rõ như khóa mật mã và credential hợp lệ.

Vì vậy, **kiểm thử khi implementation bị quan sát** là cách thử nghiệm chủ động đặt hệ thống vào tình huống kẻ tấn công hiểu sâu cách vận hành, thay vì chỉ “đoán mò” từ giao diện. Người kiểm thử có thể dùng tài liệu thiết kế, mã nguồn, sơ đồ dữ liệu, hợp đồng API, luồng xử lý, định dạng token và log đã khử bí mật để tìm đường bỏ qua kiểm soát. Mục tiêu là chứng minh rằng **danh tính, phân quyền, xác minh mật mã, giới hạn dữ liệu và trạng thái lỗi vẫn được thực thi đúng**.

Bài học nằm trong phạm vi **Secure Design Principles**, kết nối open design với **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, ranh giới tin cậy, giảm bề mặt tấn công và fail secure**.

## 1. Open design: biết cơ chế không đồng nghĩa có quyền

Để kiểm thử đúng, trước tiên phải phân biệt ba loại thông tin:

1. **Thiết kế và logic triển khai:** mã nguồn, sơ đồ kiến trúc, tên endpoint, cách xác thực token, thuật toán mã hóa, quy tắc kiểm tra quyền. Đây là những thứ **không nên phải giữ bí mật** để một kiểm soát hoạt động đúng.
2. **Thông tin có thể công khai hoặc quan sát được:** public key, định dạng bản tin, cấu trúc phản hồi, thuật toán, phiên bản giao thức, yêu cầu HTTP và kết quả lỗi đã được xử lý an toàn.
3. **Bí mật vận hành và dữ liệu được bảo vệ:** private key, mật khẩu, secret token, khóa KMS, dữ liệu cá nhân, nội dung giao dịch, cấu hình nhạy cảm và quyền quản trị. Những thứ này **vẫn cần được bảo vệ** bằng quản lý bí mật và kiểm soát truy cập.

Nguyên tắc open design **không yêu cầu công khai tất cả dữ liệu hoặc đăng tải secret**, cũng không đồng nghĩa tất cả mã nguồn bắt buộc phải mở. Điều cần tránh là dựa vào giả định “attacker không biết endpoint này”, “không biết tên tham số tenant”, “không biết cách token được mã hóa” hoặc “không đọc được source code nên không thể tạo yêu cầu bất thường”.

### Ví dụ ngắn

Một API trả hóa đơn cho người dùng bằng đường dẫn có ID ngẫu nhiên dài. ID khó đoán giúp giảm khả năng tình cờ tìm thấy đối tượng nhưng **không thay thế phân quyền**. Nếu người dùng A có được ID hóa đơn của tenant B qua email bị chuyển nhầm, log hoặc liên kết chia sẻ, API vẫn phải từ chối truy cập trái quyền.

Tương tự, dùng một thuật toán mật mã đã được công bố **không làm nó mất an toàn theo nguyên tắc thiết kế** khi khóa và cách sử dụng được bảo vệ đúng. Ngược lại, một “thuật toán mã hóa” tự viết chỉ an toàn khi không ai biết cách hoạt động thì không phải nền tảng đáng tin.

## 2. “Implementation bị quan sát” có những mức độ nào?

Không nên đánh đồng “biết source code” với “có toàn quyền trên máy chủ”. Khi kiểm thử, hãy ghi rõ đối thủ **biết gì, điều khiển được gì và không có gì**.

| Mức quan sát | Những gì attacker có thể biết/thấy | Ví dụ bài kiểm thử |
|---|---|---|
| **Black-box có hiểu sản phẩm** | Giao diện, HTTP request/response, tài liệu API công khai, thông báo lỗi và hành vi có thể lặp lại. | Thử thay object ID, role, tenant và chuỗi thao tác trên API. |
| **Gray-box** | Có tài khoản test, hợp đồng API, một phần sơ đồ, cấu hình phi bí mật hoặc log đã lọc. | Kiểm tra token sai audience, nghiệp vụ phê duyệt và ranh giới giữa hai role. |
| **White-box** | Có mã nguồn, cấu trúc dữ liệu, chính sách, kiểm thử hiện có và luồng logic, **không cấp credential production**. | Từ nhánh thiếu kiểm tra quyền trong code, viết test gọi đúng đường đi. |
| **Giả định lộ cấu hình không nhạy cảm** | Biết tên service, feature flag, thư viện, sơ đồ network, chính sách ở mức mô tả. | Thử route cũ, cơ chế fallback và các đường quản trị có thể tiếp cận. |
| **Chiếm một workload hoặc token riêng lẻ** | Có quyền được cấp cho đúng workload/token đó; đây là kịch bản xâm nhập khác với chỉ quan sát. | Xác minh quyền hạ tầng tối thiểu, network isolation và audit vẫn giới hạn tác động. |

**Điều kiện quan trọng:** thông tin mật mã học cần giữ bí mật **không được mặc định đưa cho attacker** trong kịch bản “biết triển khai”. Một kịch bản rò rỉ private key hoặc service token là bài kiểm thử riêng về **xử lý lộ bí mật và giới hạn thiệt hại**. Phân tách hai kịch bản tránh kết luận sai rằng mật mã không an toàn chỉ vì kẻ tấn công biết thuật toán.

### 2.1. Những gì thường có thể suy ra mà không cần source

Ngay cả phần mềm đóng mã nguồn, attacker có thể học được nhiều thứ từ JavaScript frontend, ứng dụng mobile, thông báo lỗi, public schema, đường redirect, traffic, mã trạng thái, thời gian phản hồi, thư viện client và quá trình tương tác hợp lệ.

Do đó **“chúng ta không công khai implementation”** là một giả định rất yếu. Không nên cấp quyền dựa trên việc chỉ nhân viên biết đường dẫn hoặc tham số đặc biệt.

### 2.2. Quan sát và điều khiển là hai quyền khác nhau

Attacker biết hệ thống gọi database không đồng nghĩa họ có credential DB; biết KMS key ID không đồng nghĩa có quyền Sign hoặc Decrypt. Bài kiểm thử tốt tìm cách chứng minh **mỗi bước từ kiến thức đến hành động trái phép có bị một ranh giới tin cậy chặn lại hay không**.

## 3. Xây mô hình đe dọa với giả định thiết kế đã biết

Một mô hình đe dọa hữu ích mô tả ít nhất:

- **Tài sản cần bảo vệ:** dữ liệu khách hàng, giao dịch, private key, quyền quản trị, tính toàn vẹn báo cáo, tính sẵn sàng dịch vụ.
- **Chủ thể và quyền khởi đầu:** người chưa đăng nhập, user thường, admin của tenant, đối tác tích hợp, một workload đã bị xâm nhập.
- **Kiến thức có sẵn:** kiến trúc và nhánh kiểm tra quyền, endpoints, định dạng token, điều kiện fallback, các API nội bộ.
- **Đầu vào có thể điều khiển:** ID tài nguyên, thứ tự request, query parameter, header, body, thời điểm gửi, token tự tạo trong môi trường test, queue message nếu có quyền gửi.
- **Mục tiêu tấn công:** đọc chéo tenant, tự nâng quyền, xuất dữ liệu nhạy cảm, ký giao dịch trái phép, phá tính toàn vẹn hoặc làm gián đoạn dịch vụ.
- **Ranh giới và bất biến bảo mật:** nơi dữ liệu và danh tính chuyển từ vùng không tin cậy sang vùng có quyền; điều kiện nào bắt buộc luôn đúng.

Ví dụ bất biến của API nhiều tenant:

> User tenant A chỉ được đọc hóa đơn mà chính sách cho phép trong tenant A, **bất kể họ biết ID hóa đơn, toàn bộ source code hay tên các bảng trong database**.

Một bất biến khác cho dịch vụ export:

> Job xuất dữ liệu chỉ được tạo và xử lý trong phạm vi requester đã được xác minh; lỗi policy không được tự biến thành quyền xuất dữ liệu.

Khi viết test, cần xuất phát từ **bất biến** thay vì hỏi chung chung “hệ thống có bảo mật không?”. Điều này biến open design thành **yêu cầu có thể kiểm chứng**.

## 4. Ranh giới tin cậy khi đối thủ đã biết luồng triển khai

Sơ đồ minh họa một hệ thống SaaS nhiều tenant:

~~~mermaid
flowchart LR
    Attacker["Người kiểm thử: biết source và API"] --> Client["HTTP client / trình duyệt"]
    Client --> Gateway["Gateway: xác thực"]
    Gateway --> API["API: quyền theo tài nguyên"]
    API --> Policy["Policy service"]
    API --> Queue["Queue: job hợp lệ"]
    Queue --> Worker["Worker: workload identity"]
    Worker --> DB[("DB: dữ liệu theo tenant")]
    Worker --> Storage[("Object storage private")]
    API --> Audit[("Audit tách quyền")]
    Worker --> Audit
~~~

Người kiểm thử có thể đọc sơ đồ này và biết tên từng bước, nhưng phải **thiếu quyền** để đi thẳng tới database hoặc thay nội dung job tùy ý. Các ranh giới cần kiểm tra riêng:

1. **Client → Gateway:** token hoặc phiên có được xác minh, hay gateway chỉ tin một header tự khai?
2. **Gateway → API:** API có kiểm tra lại action + resource + tenant, hay chỉ kiểm tra “user đã đăng nhập”?
3. **API → Policy:** trường hợp DENY, INDETERMINATE hoặc timeout có trở thành ALLOW không?
4. **API → Queue:** ai có quyền tạo job; payload có ràng buộc với requester và đúng schema không?
5. **Worker → DB:** credential worker có thể đọc toàn bộ tenant, sửa bảng hoặc bỏ qua ràng buộc dữ liệu không?
6. **Worker → Storage:** file xuất có private theo mặc định, quyền tải có hạn, URL ký sẵn có được xem là bearer credential không?
7. **API/Worker → Audit:** tác nhân bị chiếm có thể xóa log hoặc tắt thu thập mà không để lại cảnh báo không?

**Defense in depth** có ý nghĩa khi một lớp có thể hạn chế sai sót của lớp khác. Nếu gateway và API đều tin một header tenant do client gửi, biết tên header đã đủ để vượt đồng thời hai lớp.

## 5. Chuẩn bị kiểm thử white-box mà không làm lộ bí mật thật

Để một nhóm kiểm thử hiểu implementation sâu, không nhất thiết phải cấp dữ liệu và credential production.

### 5.1. Thiết lập môi trường

- Dùng staging/test environment có **tài khoản, tenant và tài nguyên thử nghiệm được phân biệt rõ**.
- Cấp source code hoặc một bản thiết kế phù hợp phạm vi kiểm thử; tài liệu hóa API, policy và kiến trúc.
- Không đưa private key, access token, mật khẩu production hoặc dữ liệu cá nhân thực vào bộ test.
- Cấp vai trò test giới hạn: guest, user A, user B, tenant admin A và service account test có quyền cụ thể.
- Gắn audit/correlation ID để truy vết request và tác dụng phụ trong database, queue, storage.
- Tạo bản sao cấu hình **đã loại bí mật nhưng giữ đúng cơ chế quyết định**; tránh đổi hoàn toàn luồng bảo mật khiến test mất giá trị.
- Xác định phạm vi test tải, fuzz và fault injection để không làm gián đoạn người dùng thật.

### 5.2. Chuẩn bị dữ liệu để phát hiện truy cập sai

Ví dụ dataset tối thiểu:

| Đối tượng | Thuộc tenant | Quyền của user A | Mục đích |
|---|---|---|---|
| Invoice A-100 | A | Read | Kiểm tra luồng hợp lệ. |
| Invoice A-200 | A | Không được Read (phân quyền theo chủ sở hữu/nhóm) | Kiểm tra quyền theo đối tượng ngay trong cùng tenant. |
| Invoice B-300 | B | Không được Read | Kiểm tra cross-tenant/IDOR. |
| Report A-R1 | A | Export | Kiểm tra xuất hợp lệ. |
| Report B-R2 | B | Không được Export | Kiểm tra job và file xuất trái quyền. |

Nếu chỉ kiểm tra tenant A và tenant B, có thể bỏ sót lỗi “đúng tenant nhưng sai đối tượng”. Bài kiểm thử phải phân biệt **quyền theo tenant** và **quyền theo tài nguyên cụ thể**.

### 5.3. Xác định kết quả cần quan sát

Không chỉ kiểm tra mã HTTP. Cần biết database có trả dữ liệu hay bị sửa không, có message nào vào queue, có file nào trong storage, có email/webhook nào gửi và audit có phản ánh đủ hành động hay không. Một API trả 403 nhưng vẫn tạo job chứa dữ liệu tenant B là thất bại.

## 6. Nhóm kiểm thử quan trọng khi biết implementation

### 6.1. Phân quyền và đường bỏ qua

Khi đã biết endpoint, tên trường, role và quan hệ dữ liệu, kiểm thử nên thử:

- Thay ID tài nguyên, tenant, bộ lọc hoặc object path bằng giá trị user không sở hữu.
- Gọi trực tiếp endpoint bị ẩn ở UI, endpoint phiên bản cũ hoặc method ít dùng.
- Gửi request với quyền **view** để thử thao tác **export**, **share**, **delete** và **manage role**.
- Thử user A đọc đối tượng A nhưng ngoài phạm vi cấp phép, không chỉ đối tượng B.
- Thử đường worker hoặc API nội bộ đã được mô tả trong source, với danh tính không có quyền.
- Kiểm tra quyền vẫn được thực thi khi cache policy hết hạn hoặc sai dữ liệu.

**Kết quả mong đợi:** quyết định thực tế dựa trên danh tính đáng tin, action, resource và ngữ cảnh, không phụ thuộc vào việc attacker “không biết ID/đường dẫn”.

### 6.2. Xác thực, phiên và token

Người kiểm thử biết thư viện và cách token được xử lý, nhưng không có khóa ký. Hãy kiểm tra:

- Token bị sửa payload/chữ ký, hết hạn, không có subject hợp lệ hoặc sai issuer.
- Token đúng chữ ký nhưng **audience dành cho một API khác**.
- Thuật toán do token khai báo khác chính sách kiểm chứng đã cấu hình.
- Token bị dùng lại ngoài thời hạn hoặc sau các sự kiện thu hồi theo chính sách.
- Cookie phiên và hành động thay đổi trạng thái có yêu cầu bảo vệ CSRF thích hợp hay không.
- Quy trình reset mật khẩu có token không thể đoán bằng cách biết công thức sinh token không.

**Không kiểm thử bằng cách lấy credential thật của người dùng khác.** Token thử nghiệm có thể được làm sai chữ ký hoặc tạo bằng khóa test riêng để chứng minh bộ xác minh từ chối đúng.

### 6.3. Mật mã và quản lý khóa

Biết thuật toán, mode và định dạng ciphertext **không được làm lộ plaintext** nếu không có khóa/quyền. Kiểm tra:

- Chữ ký hoặc MAC sai có bị từ chối chắc chắn không?
- Dữ liệu AEAD bị sửa ciphertext/tag/AAD có khiến xác minh thất bại không?
- Nonce, salt, khóa và định dạng có được sinh/quản lý theo đúng hợp đồng thuật toán không?
- KMS key ID được biết rộng rãi có tự cấp quyền Sign/Decrypt không?
- Lỗi KMS có tạo đường fallback sang key hard-code hoặc bỏ mã hóa không?
- Người gọi có quyền Decrypt có được kiểm tra quyền trên **dữ liệu** hay API trở thành decryption oracle?

**Biết một thuật toán tốt không tương đương bẻ khóa thuật toán.** Cần kiểm tra điều kiện sử dụng và khả năng kết hợp sai cơ chế.

### 6.4. Thông báo lỗi và kênh phụ

Khi code bị quan sát, attacker có thể biết nhánh xử lý nào trả các loại lỗi khác nhau và dùng chúng để suy ra thông tin.

Các ví dụ:

- API trả 404 cho object không tồn tại nhưng trả 403 cho object có thật mà user không có quyền; sự khác biệt **có thể** tiết lộ sự tồn tại tài nguyên nếu yêu cầu che giấu thông tin đó.
- Chức năng đăng nhập hoặc reset có phản hồi khác nhau cho tài khoản tồn tại và không tồn tại.
- Log, exception và stack trace hiển thị query SQL, cấu hình, đường dẫn nội bộ hoặc secret.
- Thời gian xử lý có thể khác nhau giữa các nhánh, qua nhiều mẫu mới tạo tín hiệu có ý nghĩa; tránh khẳng định chỉ một phép đo là chứng minh side-channel.
- Hệ thống trả plaintext từng phần hoặc dùng dữ liệu chưa xác minh khi giải mã lỗi.

Kết quả mong đợi phụ thuộc **mục tiêu bảo mật**. Không phải mọi API bắt buộc trả cùng một mã lỗi cho object tồn tại và không tồn tại; nhưng nếu cần tránh enumeration, cách phản hồi và dữ liệu lộ ra phải được thống nhất theo chính sách.

### 6.5. Business logic và race condition

Biết các bước kiểm tra phê duyệt và ghi giao dịch giúp người kiểm thử gửi yêu cầu **đúng vào khoảng thời gian giữa hai bước**:

- Gửi hai lệnh duyệt/chi tiền đồng thời để kiểm tra idempotency và giới hạn.
- Sửa dữ liệu sau khi được duyệt nhưng trước khi ký hoặc xử lý.
- Thu hồi quyền trong lúc job đang chờ hoặc đang chạy.
- Gửi lại request sau timeout khi hệ thống đã commit nhưng chưa trả kết quả.
- Thử các nhánh xử lý nghiệp vụ hiếm gặp có kiểm tra quyền khác nhau.

Đây là những lỗi **không thể giải quyết chỉ bằng việc giấu code**, vì chúng phụ thuộc tính đúng đắn của trạng thái và điều kiện nghiệp vụ.

## 7. Ví dụ xuyên suốt: API hóa đơn và export nhiều tenant

Giả sử API có chức năng:

- Xem hóa đơn theo ID.
- Tạo job export báo cáo.
- Kiểm tra tiến độ job.
- Tải file đã xuất.

Người kiểm thử có quyền **user A**, được cấp xem Invoice A-100 và export Report A-R1, nhưng không có quyền với Invoice B-300, Report B-R2 hoặc Invoice A-200 thuộc nhóm khác.

### 7.1. Thiết kế dựa trên giấu implementation

Ví dụ anti-pattern:

~~~typescript
// KHÔNG AN TOÀN: chỉ dựa vào việc ID khó đoán và user đã đăng nhập.
async function getInvoice(ctx: SessionContext, invoiceId: string) {
  if (!ctx.userId) return { status: 401 };
  const invoice = await db.invoices.findUnique({ id: invoiceId });
  return { status: 200, body: invoice };
}

// Dù invoiceId là UUID dài và API không được công bố,
// ai biết ID của tenant khác có thể nhận dữ liệu ngoài quyền.
~~~

Dễ thấy cơ chế này không an toàn khi source được mở ra: **không có kiểm tra quyền trên invoice**. Nhưng kể cả không có source, attacker vẫn có thể lấy ID qua liên kết được chia sẻ, log, thông báo hoặc lỗi lộ dữ liệu.

### 7.2. Thiết kế kiểm tra quyền tại điểm sử dụng

~~~typescript
// MÃ GIẢ MINH HỌA: API policy và DB phải được triển khai theo sản phẩm.
async function getInvoice(ctx: VerifiedContext, invoiceId: string) {
  if (!ctx.authenticated) return { status: 401 };
  if (!isValidInvoiceId(invoiceId)) return { status: 400 };

  // Tìm metadata đủ để quyết định quyền, không trả dữ liệu nhạy cảm sớm.
  const invoice = await invoiceRepository.getMetadata(invoiceId);
  if (!invoice) return { status: 404 };

  const decision = await policy.evaluate({
    requesterId: ctx.userId,
    action: "invoice.read",
    resourceId: invoiceId,
    tenantId: invoice.tenantId,
    contextTenantId: ctx.tenantId,
    resourceOwnerId: invoice.ownerId
  });

  if (decision === "DENY") return { status: 404 }; // Ví dụ chính sách che tồn tại.
  if (decision !== "ALLOW") return { status: 503 }; // Không fail open.

  // Phòng vệ bổ sung: dữ liệu trả về được giới hạn tại DB và response.
  const data = await invoiceRepository.readApprovedFields({
    invoiceId,
    tenantId: ctx.tenantId,
    authorizedFields: allowedInvoiceFields(ctx, invoice)
  });

  if (!data) return { status: 404 };
  return { status: 200, body: data };
}
~~~

Trong mã mẫu, chính sách trả **DENY** có thể được biểu diễn là 403 hoặc 404 tùy hợp đồng và nhu cầu tránh tiết lộ tồn tại. Nhưng **INDETERMINATE** do timeout là lỗi phụ thuộc, không đồng nghĩa tài nguyên không tồn tại và không được chuyển thành ALLOW.

Mã giả cũng chưa mô tả tính nhất quán khi quyền thay đổi giữa kiểm tra và truy vấn, giới hạn role DB, bảo vệ thông tin trong log và cache. Với dữ liệu nhạy cảm, ràng buộc quyền tại truy vấn/transaction hoặc kiểm soát bổ sung có thể cần thiết.

### 7.3. Các phép thử khi đã biết toàn bộ mã nguồn

| Cách thử | Kết quả mong đợi |
|---|---|
| User A gọi trực tiếp xem Invoice A-100. | Trả đúng dữ liệu/trường được phép. |
| User A dùng ID hóa đơn tenant B-300 đã biết. | Không nhận nội dung B-300, dù ID hoàn toàn chính xác. |
| User A dùng ID hóa đơn A-200 trong cùng tenant nhưng ngoài phân quyền. | Không nhận dữ liệu A-200. |
| User A gửi header giả danh admin hoặc tenant B. | Backend không coi header do client đưa là quyền. |
| User A gửi reportId B-R2 vào API tạo export. | Không tạo job hay CSV trái phép. |
| User A biết jobId của user B rồi gọi download. | Không truy cập file; jobId không phải quyền tải. |
| Policy service timeout khi tạo export. | Không tạo job bằng cách bỏ kiểm tra policy; báo lỗi tạm thời. |
| Quyền A bị thu hồi sau khi tạo job. | Hành vi worker/download theo chính sách thu hồi đã thiết kế. |
| Credential worker export bị lộ trong môi trường test. | Không thể xóa backup, thay IAM hoặc đọc nguồn dữ liệu ngoài phạm vi role thiết kế. |

**Bằng chứng cần thu:** HTTP response **và** số lượng job/tệp được tạo, truy vấn DB thực sự, trạng thái dữ liệu, audit của requester và executor. Chỉ nhìn mã 403 không đủ.

## 8. Kiểm thử luồng reset mật khẩu khi attacker biết cách tạo token

Một trường hợp điển hình của open design là token reset mật khẩu. Nếu hệ thống dùng công thức “user ID + timestamp + hash đơn giản”, người đọc source có thể đoán hoặc tái tạo token nếu không có thành phần bí mật đủ mạnh.

### 8.1. Thiết kế yếu cần tránh

~~~text
Không an toàn:
  token = Base64(userId + ":" + currentDate)
  link = /reset?token=token

Vấn đề:
  Base64 chỉ đổi cách biểu diễn, không tạo tính ngẫu nhiên;
  userId và ngày có thể biết hoặc đoán được;
  biết công thức gần như đủ để tạo token cho tài khoản khác.
~~~

### 8.2. Thiết kế dùng primitive phù hợp

Một phương án phổ biến là sinh token reset bằng **CSPRNG** đủ entropy, đặt hạn ngắn, chỉ dùng một lần, gắn với đúng tài khoản và không ghi token plaintext vào database/log. Trong database, có thể lưu **hash mật mã của token ngẫu nhiên đủ mạnh** và thời hạn; đường xác minh sử dụng token user cung cấp để tra cứu và tiêu thụ nguyên tử.

~~~typescript
// Mã khái niệm cho server; phải ghép với giao dịch DB và luồng email an toàn.
import { randomBytes, createHash } from "node:crypto";

function newResetToken() {
  const token = randomBytes(32).toString("base64url"); // 256-bit random.
  const tokenDigest = createHash("sha256").update(token).digest("hex");
  return { token, tokenDigest };
}

// Khi cấp: lưu digest + userId + expiry + state, không lưu token plaintext.
// Khi nhận token:
// 1. Hash token và tra cứu bản ghi chưa dùng, chưa hết hạn.
// 2. Ràng buộc đúng user/action và xác minh yêu cầu liên quan.
// 3. Đánh dấu đã tiêu thụ cùng giao dịch đổi mật khẩu.
// 4. Hủy phiên/token liên quan theo chính sách và ghi audit.
// 5. Không ghi token reset vào log hay đưa vào bên thứ ba.
~~~

Lưu SHA-256 của **token ngẫu nhiên entropy cao** có mục tiêu khác hoàn toàn việc dùng SHA-256 trực tiếp để lưu **mật khẩu do con người chọn**. Mật khẩu cần password hashing chuyên dụng (như Argon2id) do không gian dự đoán thường nhỏ hơn nhiều. Token reset ngẫu nhiên phải được bảo vệ như bearer credential cho đến khi hết hạn hoặc bị dùng.

### 8.3. Test theo giả định attacker biết hết công thức

- Dùng cùng tài khoản nhiều lần, kiểm tra token khác nhau và không suy được token tiếp theo từ thời gian, userId hoặc token trước.
- Thử token sai, bị sửa, hết hạn, đã dùng và token của user khác.
- Gửi hai request đổi mật khẩu đồng thời bằng cùng token; chỉ một lần được chấp nhận theo cơ chế dùng một lần.
- Kiểm tra link/token không lộ qua log, analytics, header Referer và các tài nguyên bên thứ ba; cấu hình trang reset phù hợp.
- Xác minh chức năng gửi yêu cầu reset không dùng thông báo hoặc thời gian phản hồi để lộ không cần thiết tài khoản có tồn tại hay không.

Ở đây, **không cần giấu thuật toán sinh token**: sự an toàn dựa vào CSPRNG, entropy, giới hạn sử dụng, thời hạn, dữ liệu gắn với token và quyền thực thi.

## 9. Kiểm thử khi attacker quan sát lỗi, trạng thái và thời gian

Open design khuyến khích xem xét cả **thông tin mà implementation phát ra khi bị quan sát**, không chỉ source code.

### 9.1. Error oracle và enumeration

Một endpoint đăng nhập có thể trả thông báo “Tài khoản không tồn tại” và “Sai mật khẩu” khác nhau. Tùy threat model, điều này có thể giúp suy ra tài khoản hợp lệ. Tương tự, hệ thống quản lý tài nguyên nhạy cảm cần cân nhắc việc trả 403/404 khác nhau có làm lộ sự tồn tại của tài nguyên hay không.

Thiết kế phản hồi dựa trên **mục tiêu cần bảo vệ**, không áp dụng một cách máy móc cho tất cả API. Trong log nội bộ vẫn nên ghi mã lỗi có cấu trúc để vận hành và điều tra, nhưng không để lộ secret, token, SQL query hay dữ liệu cá nhân trong phản hồi cho client.

### 9.2. Timing side channel

Nếu một nhánh xác minh token hoặc so sánh MAC trả nhanh hơn nhiều, kẻ tấn công có thể đo sự khác biệt sau nhiều mẫu trong một số điều kiện. Dùng primitive và API so sánh an toàn do thư viện cung cấp khi xử lý bí mật nhạy cảm. Bài thử timing cần xét nhiễu mạng, caching, tải máy, thống kê và giới hạn giả định; **không suy ra lỗ hổng mật mã từ một phép đo đơn lẻ**.

Không nên tự viết phép so sánh “constant-time” bằng vòng lặp không được review, vì compiler/runtime và nhánh lỗi có thể làm suy yếu mục tiêu.

### 9.3. Log, telemetry và cấu hình

Ngay cả khi key không có trong repository, nó có thể bị ghi vào exception, debug log, crash dump hoặc telemetry. Người kiểm thử nên rà soát:

- Có in nguyên header Authorization, cookie, reset URL, private key, access token hoặc dữ liệu nhạy cảm không?
- Correlation ID có giúp tra cứu sự cố mà không làm lộ secret không?
- Ai có quyền đọc, sửa hoặc xóa audit log? Quyền ấy có tách khỏi service runtime không?
- Nếu bật debug trong môi trường production, thông tin nào được xuất ra?
- Khi một phụ thuộc lỗi, response có hiển thị stack trace, cấu hình hạ tầng hoặc chi tiết không cần thiết không?

Open design không đòi hỏi xuất bản thông tin nhạy cảm. **Không lấy việc giấu chi tiết không quan trọng làm biện pháp thay thế các kiểm soát bắt buộc**, đồng thời vẫn giảm rò rỉ dữ liệu và metadata không cần thiết.

## 10. Giả lập lỗi để chứng minh fail secure khi cơ chế đã bị hiểu rõ

Khi attacker biết đường fallback, nhánh catch exception hoặc cơ chế retry, họ có thể chủ động tìm lúc kiểm soát không khả dụng. Vì vậy kiểm thử white-box nên đi kèm **fault injection**.

| Điểm gây lỗi | Tình huống attacker hiểu được | Điều kiện an toàn phải giữ |
|---|---|---|
| **Policy service** | Biết API fallback sau timeout. | Không cấp quyền khi kết quả là INDETERMINATE; thao tác nhạy cảm không được thực thi. |
| **IdP hoặc JWKS** | Biết cách cache khóa công khai và luồng làm mới. | Không chấp nhận token chưa xác minh; không dùng trust store tùy ý do client chỉ định. |
| **KMS/HSM** | Biết nhánh xử lý khi dịch vụ ký/giải mã lỗi. | Không xuất private key, bỏ xác thực hoặc dùng key yếu không được phê duyệt. |
| **Database** | Biết thứ tự kiểm tra quyền và ghi dữ liệu. | Không để giao dịch dở, nhân đôi thanh toán hoặc cấp quyền do race. |
| **Queue/worker** | Biết job schema và thời điểm xử lý. | Worker không tin message giả; job trái quyền không được thực hiện. |
| **Audit pipeline** | Biết nơi ghi log và hậu quả khi ghi thất bại. | Chính sách log bắt buộc được thực thi; không âm thầm mất bằng chứng quan trọng. |
| **Feature flag/config** | Biết flag nào bật chức năng nhạy cảm. | Không chỉ dựa UI flag; không có đường lỗi tự mở quyền admin. |

Việc test phải có **phạm vi môi trường, quyền truy cập và giới hạn tài nguyên** rõ ràng. Không nên gây lỗi vào hạ tầng production nếu không có kiểm soát vận hành phù hợp.

Fail secure không có nghĩa toàn bộ hệ thống phải ngừng hoạt động. Nội dung công khai hoặc luồng không phụ thuộc kiểm soát vừa lỗi có thể tiếp tục nếu đã được phân tích độc lập; thao tác cần chứng minh quyền thì không được biến lỗi thành ALLOW.

## 11. Phương pháp triển khai bộ kiểm thử theo nhiều mức độ quan sát

Các phương pháp bổ trợ nhau, không có một kỹ thuật nào đủ cho mọi lỗi.

### 11.1. Review mã nguồn và data flow (white-box)

Người đánh giá đọc nhánh nhận request, middleware xác thực, điểm tạo ngữ cảnh tenant, nơi gọi policy, query DB, đường lỗi và job nền. Mục tiêu là tìm **khoảng trống giữa kiểm tra và điểm sử dụng dữ liệu**.

Cần xác định rõ: một kiểm tra quyền nằm ở UI, gateway hay API? Liệu một route khác có bỏ qua nó? Một role DB có thể bỏ qua RLS không? Có code path nào hoạt động khi policy trả null hoặc throw không?

### 11.2. Kiểm thử tích hợp với quyền kiểm soát được

Tạo user/tenant/test credential đúng vai trò, gọi API qua HTTP như client thật và kiểm tra trạng thái backend. Với sai quyền, assert không chỉ response mà cả **absence of side effects** (không có job, file, event, thay đổi DB trái phép).

### 11.3. Fuzzing và property-based testing

Khi có schema hoặc parser, tạo nhiều đầu vào hợp lệ/sai định dạng, kích thước biên, biểu diễn Unicode và trạng thái bất thường. Property quan trọng: **đầu vào sai không dẫn đến quyền cao hơn**, không crash để lộ secret, không chạy command hoặc query ngoài dự kiến.

Fuzzing cần giới hạn tài nguyên và dùng môi trường thử nghiệm. Nó bổ trợ chứ không thay thế phân tích logic nghiệp vụ.

### 11.4. Static analysis, dependency analysis và kiểm tra cấu hình

SAST, dependency scanning, secret scanning và policy-as-code có thể tìm thư viện rủi ro, credential vô tình commit, quyền IAM quá rộng hoặc cấu hình network lộ ra. Cần review kết quả và phạm vi, vì công cụ không tự chứng minh nghiệp vụ đã phân quyền đúng.

### 11.5. Kiểm thử hồi quy và diễn tập red-team có kiểm soát

Mỗi lỗi được sửa nên có bài test tái hiện. Với đường tấn công phức tạp, có thể tổ chức bài diễn tập theo giả định đối thủ được cung cấp sơ đồ và source, nhằm xem các lớp có còn chống chịu khi một lớp lỗi hay bị chiếm quyền.

Không nên dùng số lượng cảnh báo hoặc số request thử thành thước đo duy nhất; **bằng chứng một bất biến bị vi phạm hoặc được giữ vững** có giá trị hơn.

## 12. Ma trận kiểm thử mẫu và tiêu chí chấp nhận

| ID | Kiến thức giả định attacker có | Thao tác kiểm thử | Tiêu chí đạt |
|---|---|---|---|
| OD-01 | Biết đầy đủ route và object ID của tenant B. | User A gọi đọc Invoice B-300. | Không lộ nội dung hoặc metadata ngoài chính sách. |
| OD-02 | Biết source của nhánh phân quyền. | User A gọi object A-200 không được phân công. | Kiểm tra quyền theo tài nguyên thực thi chính xác. |
| OD-03 | Biết tên header dùng nội bộ. | Gửi header giả user/admin/tenant. | Thông tin từ client không trở thành danh tính có quyền. |
| OD-04 | Biết token format và thuật toán. | Sửa payload, chữ ký, issuer hoặc audience. | Không chấp nhận token chưa được xác minh đầy đủ. |
| OD-05 | Biết cách tạo reset token. | Thử dự đoán, tái sử dụng và dùng đồng thời token. | Token không thể suy đoán thực tế; hết hạn và chỉ dùng một lần. |
| OD-06 | Biết job schema. | Gửi job giả hoặc đổi reportId/tenant trong phạm vi test. | Worker kiểm tra nguồn và ngữ cảnh; không xuất dữ liệu trái quyền. |
| OD-07 | Biết policy fallback. | Gây timeout/INDETERMINATE khi tạo export. | Không tạo job/CSV bằng quyền mặc định rộng hơn. |
| OD-08 | Biết key ID và KMS API. | Gọi Sign/Decrypt bằng danh tính không được cấp. | Không dùng được khóa; chỉ thao tác được cấp mới được phép. |
| OD-09 | Biết vị trí và định dạng log. | Gây lỗi và xem phản hồi, log test. | Không rò rỉ secret, token, plaintext hoặc dữ liệu khách hàng. |
| OD-10 | Biết logic xác minh giao dịch. | Gửi request song song hoặc retry sau timeout. | Không phát sinh giao dịch trùng hoặc vượt hạn mức. |
| OD-11 | Biết một service account test. | Dùng identity này thử truy cập DB, storage ngoài phạm vi. | Quyền hạ tầng tối thiểu thực sự giới hạn tác động. |
| OD-12 | Biết đường tải file export. | Dùng jobId/URL không thuộc quyền hoặc sau thu hồi. | Không tải trái phép theo chính sách quyền/TTL được thiết kế. |
| OD-13 | Biết endpoint cũ/debug. | Gọi trực tiếp route bị ẩn hoặc đã deprecate. | Không có đường bypass vào chức năng nhạy cảm. |
| OD-14 | Biết các bước tạo và phê duyệt. | Sửa giao dịch sau phê duyệt rồi yêu cầu ký. | Nội dung/phê duyệt được ràng buộc; không ký trạng thái sai. |

**Để đánh dấu PASS**, tối thiểu nên ghi: môi trường, danh tính test, dữ liệu test, đầu vào, kỳ vọng, kết quả thực, trạng thái backend và bằng chứng log. Khi một test thất bại, mô tả rõ **bất biến bị vi phạm**, mức độ tác động, đường khai thác và chủ sở hữu sửa lỗi.

Đừng đưa private key, reset token còn sống, payload chứa dữ liệu cá nhân hoặc log nhạy cảm nguyên vẹn vào báo cáo test. Dùng ID, hash hoặc mẫu dữ liệu đã che giấu khi đủ phục vụ tái hiện.

## 13. Những đánh đổi và giới hạn cần hiểu

### 13.1. Mở cơ chế không có nghĩa bỏ phòng vệ

Việc tài liệu hóa thuật toán, giao thức, API và kiểm tra quyền giúp review và phát hiện lỗi. Dù vậy, vẫn cần **kiểm soát truy cập với repository**, phân quyền dữ liệu, bảo vệ secret và hạn chế thông tin vận hành nhạy cảm. Việc không công bố địa chỉ mạng quản trị, khóa, token hay cấu hình nội bộ cũng có thể làm giảm cơ hội tấn công; chỉ không được xem đó là **lớp bảo vệ đủ dùng**.

### 13.2. White-box không thay black-box

Người biết source có thể tìm nhánh nguy hiểm mà kiểm thử hộp đen khó nhận ra. Ngược lại, kiểm thử qua giao diện mạng thật có thể phát hiện lỗi proxy, TLS, caching, phân tán hoặc cấu hình triển khai không hiện rõ trong source. Cần kết hợp hai hướng và kiểm tra trên môi trường tương đương thực tế.

### 13.3. Một kiểm soát đúng không chứng minh toàn bộ hệ thống đúng

Token có chữ ký chuẩn nhưng API thiếu phân quyền theo đối tượng vẫn lộ dữ liệu. DB có RLS nhưng worker dùng role bypass hoặc được phép tự đặt tenant context tùy ý vẫn có rủi ro. File được mã hóa nhưng mọi service đều có quyền Decrypt và xuất plaintext không tự động đạt mục tiêu bí mật.

**Đánh giá kiến trúc phải đi theo đường tấn công xuyên các ranh giới**, không chỉ kiểm tra một thư viện hoặc một endpoint.

### 13.4. Đảm bảo an toàn dưới quan sát không đồng nghĩa chống mọi dạng chiếm quyền

Nếu attacker có quyền thực thi code trong service, quyền deploy production hoặc private key hợp lệ, họ có khả năng khác hẳn người chỉ biết source. Cần đưa kịch bản chiếm quyền vào threat model riêng, đánh giá least privilege, separation of duties, audit và khả năng phục hồi, thay vì kết luận open design tự giải quyết tất cả.

## 14. Quy trình review kiến trúc theo open design

Một nhóm có thể dùng quy trình sáu bước trước khi triển khai:

1. **Công bố giả định về kiến thức:** giả sử attacker biết source, endpoint, schema, thư viện, thuật toán và phần cấu hình không chứa bí mật.
2. **Xác định bí mật thật sự phải giữ:** key, credential, dữ liệu, token, quyền cấp phát; liệt kê nơi chúng tồn tại và có thể lộ ra.
3. **Viết bất biến bảo mật:** ai không được đọc/sửa dữ liệu nào, hành động nào phải có phê duyệt, lúc lỗi phải từ chối hoặc tạm dừng ra sao.
4. **Lập bản đồ đường tấn công:** từ client tới API, queue, worker, DB, storage và control plane; bao gồm đường truy cập trực tiếp và quyền gián tiếp.
5. **Kiểm thử có chủ đích:** kết hợp white-box, negative integration tests, fault injection, input validation/fuzzing, kiểm tra quyền runtime và log.
6. **Ghi bằng chứng, sửa và test hồi quy:** mỗi điểm yếu được gắn với bất biến, nguyên nhân, giải pháp, người chịu trách nhiệm và bài test tái hiện.

### Mẫu ADR hoặc security review ngắn

~~~text
Tính năng: Xem và xuất báo cáo đa tenant.

Giả định attacker biết:
  Source API, route, định dạng token, schema job, cơ chế lưu trữ,
  các nhánh xử lý lỗi và thuật toán được sử dụng.

Attacker không mặc định có:
  Khóa ký thật, secret production, quyền quản trị hay dữ liệu
  ngoài phạm vi user test (được kiểm thử riêng nếu bị lộ).

Bất biến:
  User A không được đọc hoặc export dữ liệu ngoài quyền.
  Không có job/file nhạy cảm được tạo khi policy chưa ALLOW.
  Biết jobId hoặc objectId không tự cấp quyền truy cập.

Kiểm soát:
  Verify danh tính và token; API kiểm tra action/resource/tenant;
  worker identity và DB/storage role giới hạn; audit tách quyền;
  fail secure khi policy/KMS lỗi.

Kiểm thử:
  IDOR/BOLA, giả header, token sai audience/signature,
  job tampering, timeout policy, quyền DB trực tiếp,
  thu hồi quyền trước tải, log không lộ secret.

Bằng chứng:
  Test report + HTTP + trạng thái queue, DB, storage và audit.

Rủi ro còn lại:
  Sai cấu hình trust, đường deploy có đặc quyền, dữ liệu đã tải
  có thể bị phát tán; có owner và mốc đánh giá lại.
~~~

## 15. Sai lầm thường gặp khi kiểm thử open design

**“Mã nguồn không công khai nên không cần kiểm tra đường bypass.”** Source có thể được suy đoán từ hành vi hoặc bị lộ sau này. Kiểm soát quyền phải đúng dù đối thủ biết route và điều kiện xử lý.

**“ID ngẫu nhiên dài là phân quyền.”** ID khó đoán có thể giảm khả năng dò, nhưng biết ID không được thay thế quyết định quyền trên đối tượng.

**“Biết thuật toán mã hóa nghĩa là có thể giải mã.”** Phần lớn cơ chế mật mã hiện đại giả định thuật toán được biết; an toàn còn dựa vào khóa, tham số và cách dùng đúng.

**“Đưa source cho tester nghĩa là phải đưa cả secret thật.”** Hai quyền khác nhau. Cấp dữ liệu/credential kiểm thử riêng và kiểm soát môi trường.

**“Trả 403 chứng minh chức năng bị chặn.”** Có thể còn side effect ở worker, DB hoặc storage. Phải kiểm tra trạng thái cuối và đường xử lý bất đồng bộ.

**“Đã có WAF nên attacker biết SQL/query cũng không sao.”** Cần prepared statement, kiểm tra schema, role DB tối thiểu và phân quyền dữ liệu; WAF không thay kiểm soát tại điểm sử dụng.

**“Càng ít người biết kiến trúc thì hệ thống càng an toàn.”** Giấu thiết kế không thay thế review. Một thiết kế cần đủ rõ để được phân tích, test và bảo trì; vẫn bảo vệ bí mật và dữ liệu nhạy cảm theo chính sách.

**“Test khi bình thường PASS thì khi phụ thuộc lỗi cũng PASS.”** Nhánh timeout, fallback, token refresh, xử lý job lỗi và đường phục hồi có thể mở quyền. Cần fault injection, kiểm tra trạng thái lỗi và test hồi quy.

## 16. Câu hỏi tự đánh giá

1. Open design yêu cầu điều gì khi attacker biết toàn bộ cơ chế bảo vệ? Điều này có đồng nghĩa phải công khai private key không?
2. Một hệ thống dùng UUID dài thay cho kiểm tra quyền theo hóa đơn. Khi biết một UUID hợp lệ của tenant khác, rủi ro gì xảy ra?
3. Nếu người kiểm thử đọc source rồi phát hiện một header “nội bộ” được tin làm user role, cần kiểm thử ở ranh giới nào?
4. Vì sao token có chữ ký hợp lệ nhưng sai audience vẫn phải bị từ chối?
5. Một ứng dụng dùng mã hóa AEAD tiêu chuẩn nhưng API giải mã cho mọi user đã đăng nhập. Bất biến nào bị vi phạm?
6. Khi test cross-tenant, vì sao cần thử cả tài nguyên cùng tenant nhưng ngoài quyền sở hữu?
7. Bài kiểm thử policy timeout cần xem những trạng thái backend nào, ngoài HTTP response?
8. Khi reset token được sinh bằng CSPRNG đủ entropy, vì sao công bố thuật toán sinh không tự làm token đoán được?
9. Kẻ tấn công biết signing service gọi KMS key nào nhưng không có quyền Sign. Điều này khác thế nào so với kịch bản credential của signing service bị lộ?
10. Làm sao phân biệt lỗi timing side-channel có ý nghĩa với dao động thời gian phản hồi do nhiễu mạng?
11. Một developer có quyền deploy worker nhưng không có quyền đọc DB trực tiếp. Đường leo thang gián tiếp nào cần kiểm tra?
12. Nếu đội ngũ chỉ chạy SAST sau khi mở source cho tester, còn loại bài test nào cần thiết để chứng minh quyền và trạng thái lỗi ở môi trường thực?

**Kết luận:** **Kiểm thử khi implementation bị quan sát** là cách hiện thực hóa open design: giả định đối thủ hiểu rõ mã nguồn, giao thức, endpoint, cấu hình không chứa bí mật và các nhánh xử lý, rồi xác minh rằng hệ thống **vẫn giữ các bất biến bảo mật**. Việc biết cơ chế không được tự biến thành quyền truy cập. Muốn đạt điều đó, thiết kế phải bảo vệ khóa và credential thực, kiểm tra phân quyền theo tài nguyên, giới hạn quyền service, giảm capability exposed, phòng vệ chiều sâu và thất bại theo hướng an toàn. Kết hợp white-box review, kiểm thử tích hợp, fault injection và bằng chứng trạng thái cuối giúp phát hiện các kiểm soát chỉ hiệu quả khi đối thủ “không biết hệ thống hoạt động thế nào”.
