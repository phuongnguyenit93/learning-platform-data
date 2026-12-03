# Thiết kế để loại bỏ lớp lỗi có thể loại bỏ

Trong một hệ thống lớn, việc sửa từng lỗi bảo mật có thể trở thành vòng lặp bất tận: một endpoint bị SQL injection được vá, nhưng endpoint mới vẫn ghép chuỗi SQL; một API bị truy cập chéo tenant được sửa, nhưng tác vụ xuất dữ liệu lại quên kiểm tra quyền. Mỗi lỗi xuất hiện ở vị trí khác nhau, song **cùng bắt nguồn từ một kiểu quyết định thiết kế tạo điều kiện cho lỗi lặp lại**.

Tư duy *security by design* đặt ra câu hỏi sâu hơn việc “phát hiện và vá lỗi nhanh đến đâu”:

> Có thể thay đổi kiến trúc, giao diện lập trình, mô hình dữ liệu hoặc quyền truy cập để **cả một lớp lỗi trở nên không thể xảy ra trong đường đi được hỗ trợ**, hoặc ít nhất rất khó đưa trở lại hay không?

Đây là một cách áp dụng trực tiếp các nguyên tắc **mặc định an toàn, đặc quyền tối thiểu, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**. Muốn thực hiện được, ta phải nhận diện ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

## 1. “Lớp lỗi” là gì, và “loại bỏ” nghĩa là gì?

Một **lỗi cụ thể** là một sai sót ở một vị trí, ví dụ: handler `/search` ghép tham số `q` trực tiếp vào câu lệnh SQL. Một **lớp lỗi** là nhóm sai sót có cùng cơ chế hình thành, ví dụ: *SQL injection khi mã nguồn tạo câu truy vấn bằng cách nối dữ liệu không đáng tin vào cú pháp SQL*.

Hai cách xử lý khác nhau:

- **Vá lỗi đơn lẻ:** sửa một câu truy vấn nguy hiểm ở handler `/search`; câu truy vấn tương tự ở nơi khác vẫn có thể bị khai thác.
- **Loại bỏ nguyên nhân lặp lại:** tất cả truy vấn dữ liệu từ ứng dụng đi qua API hỗ trợ tham số hóa; không cung cấp đường dùng nối chuỗi SQL tùy ý cho các tác vụ thông thường; kiểm tra rằng đường truy cập khác không bỏ qua quy tắc này.

“Loại bỏ” ở đây có **phạm vi và điều kiện rõ ràng**, không phải lời hứa hệ thống đã hết mọi lỗ hổng. Truy vấn tham số hóa chặn một cơ chế SQL injection qua *giá trị dữ liệu*; nó không tự bảo vệ tên bảng/tên cột được ghép động, không giải quyết phân quyền truy cập và không bảo đảm cấu hình kết nối đúng.

Có thể phân biệt ba cấp độ kiểm soát:

| Cấp độ | Cách làm | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Phát hiện** | Tìm lỗi đã xuất hiện | SAST, review, kiểm thử fuzz, cảnh báo bất thường | Có thể bỏ sót đường đi và lỗi mới |
| **Giảm thiểu hậu quả** | Hạn chế tác động khi lỗi bị khai thác | Quyền DB tối thiểu, giới hạn truy cập mạng, giới hạn dữ liệu | Lỗi vẫn tồn tại; tác hại còn tùy quyền và cấu hình |
| **Ngăn lớp lỗi từ thiết kế** | Loại bỏ cơ chế dễ gây lỗi hoặc bắt buộc sử dụng cơ chế an toàn | API truy vấn tham số hóa, chính sách phân quyền tập trung, chỉ dùng mã định danh tệp thay cho đường dẫn tùy ý | Cần bảo đảm không có đường vòng; vẫn tồn tại rủi ro khác |

Ba cấp độ nên phối hợp. **Ưu tiên thiết kế tránh tạo lỗi**, sau đó kiểm thử và dùng lớp bảo vệ bổ sung cho rủi ro còn lại.

## 2. Từ triệu chứng đến nguyên nhân cấu trúc

Giả sử sau một đợt kiểm tra bảo mật, nhóm phát hiện các lỗi sau:

1. API A có SQL injection vì nối trực tiếp `email` vào SQL.
2. API B có SQL injection vì nối `sortBy` vào `ORDER BY`.
3. Công cụ xuất báo cáo tạo SQL bằng một chuỗi mẫu tự xây dựng.

Sửa từng dòng mã có thể giải quyết ba điểm trước mắt. Tuy nhiên, khi mã nguồn cho phép các nhóm tạo SQL tự do và không có API truy cập dữ liệu được kiểm soát, **khả năng tái xuất hiện vẫn cao**.

Cần truy ngược chuỗi nguyên nhân:

```text
Đầu vào không đáng tin
    ↓
Được dùng như một phần cú pháp/chỉ thị có đặc quyền
    ↓
Không có ranh giới API buộc tách dữ liệu khỏi chỉ thị
    ↓
Một lỗi nhỏ tại từng điểm gọi biến dữ liệu thành lệnh
    ↓
Cùng một lớp lỗ hổng lặp lại trên nhiều tính năng
```

Điểm cần thay đổi ở cấp thiết kế là **khả năng biến dữ liệu thành lệnh**. Điều này có thể được thực hiện bằng API truy vấn có tham số cho giá trị, danh sách cho phép đối với định danh SQL động, quyền cơ sở dữ liệu giới hạn, và quy tắc ngăn sử dụng các hàm tạo SQL thô không cần thiết.

Cách phân tích tương tự áp dụng với lỗi phân quyền, SSRF, path traversal, lộ bí mật qua log hoặc sai cấu hình. Tập trung vào **nguyên nhân chung** giúp chọn biện pháp có tác dụng trên nhiều đường đi.

## 3. Các đòn bẩy thiết kế để loại bỏ lớp lỗi

### 3.1. Loại bỏ chức năng nguy hiểm nếu không cần

Nếu sản phẩm chỉ cần lấy dữ liệu từ ba đối tác cố định, việc cung cấp tính năng “nhập URL bất kỳ để máy chủ tải về” tạo thêm lớp nguy cơ **Server-Side Request Forgery (SSRF)**. Thiết kế tốt hơn là chọn một đối tác đã tích hợp và sử dụng endpoint đã cấu hình phía máy chủ. Khi đó, người dùng không còn điều khiển trực tiếp điểm đến của yêu cầu từ hệ thống nội bộ.

Nếu không cần chạy plugin do bên ngoài cung cấp, đừng mở cơ chế thực thi mã tùy ý. Nếu không cần tải tệp bằng đường dẫn hệ thống, hãy nhận mã tài nguyên (opaque ID) và truy xuất qua kho lưu trữ có kiểm soát.

**Nguyên tắc:** chức năng không tồn tại thì không cần một cơ chế phòng thủ cho chính chức năng đó. Tuy nhiên, việc loại bỏ phải dựa trên nhu cầu nghiệp vụ thực tế, không làm mất chức năng cần thiết.

### 3.2. Biến thao tác an toàn thành đường đi mặc định

Một giải pháp an toàn sẽ thất bại nếu lập trình viên phải nhớ gọi nhiều hàm bảo vệ rời rạc trước khi thực hiện một thao tác phổ biến.

Ví dụ:

- Thay API `renderRawHtml(userText)` bằng component mặc định escape nội dung; chỉ cho phép HTML đã làm sạch qua một đường chuyên biệt, được review.
- Thay API `runSql(sqlString)` tại tầng nghiệp vụ bằng repository sử dụng truy vấn tham số hoặc query builder có cấu trúc.
- Thay việc mỗi handler tự phân tích token bằng middleware xác thực được kiểm thử và chính sách phân quyền yêu cầu chủ thể–hành động–tài nguyên.
- Thay cấu hình `public: true` hoặc quyền mở rộng làm mặc định bằng cấu hình riêng tư; muốn chia sẻ phải có quyết định rõ ràng.

Đường an toàn phải **dễ tìm, dễ sử dụng và có ví dụ chuẩn**. Đường nguy hiểm cần giới hạn phạm vi, gắn nhãn rủi ro, được kiểm tra hoặc bị loại khỏi API công khai của nội bộ.

### 3.3. Biểu diễn ràng buộc bằng cấu trúc dữ liệu hoặc kiểu

Một số trạng thái sai có thể bị ngăn bằng API hoặc kiểu dữ liệu:

- Hàm gửi thư đòi đối tượng `VerifiedRecipient` đã qua bước xác minh thay vì nhận chuỗi email tùy ý.
- Hàm xử lý file chỉ nhận `StoredObjectId` đã được kiểm tra ngữ cảnh truy cập thay vì đường dẫn filesystem.
- Chính sách chia sẻ dùng tập giá trị `private / organization / explicitly_shared`, không dùng nhiều cờ boolean có thể xung đột.
- Token truy cập bị giới hạn theo *audience*, *scope* và thời gian hết hạn thay vì credential dùng chung vô thời hạn.

Kiểu dữ liệu và enum cải thiện khả năng biểu đạt điều kiện, nhưng **không biến dữ liệu bên ngoài thành đáng tin**. Các giá trị này phải được tạo bởi thành phần có quyền kiểm tra; mã chạy lúc thực thi vẫn cần xác minh danh tính và chính sách ở đúng ranh giới.

### 3.4. Đưa bất biến bảo mật vào một điểm thực thi đáng tin

**Bất biến** là điều phải luôn đúng, kể cả khi thêm endpoint hoặc luồng tác vụ mới. Ví dụ:

> Một tiến trình thuộc tenant A không được đọc bản ghi riêng của tenant B, kể cả khi biết ID hợp lệ của bản ghi.

Nếu mỗi endpoint tự viết lại điều kiện `if (record.tenantId === user.tenantId)`, việc quên kiểm tra sẽ lặp lại. Thiết kế tốt hơn là gắn việc kiểm tra quyền với một thành phần chung và, khi phù hợp, áp dụng thêm chính sách tại tầng dữ liệu.

Tuy vậy, “tập trung hóa” chưa đủ nếu một đường khác vẫn truy cập thẳng đến kho dữ liệu. Cần khảo sát toàn bộ caller, quyền truy cập và những thao tác được phép bỏ qua kiểm soát để đảm bảo **không có lối đi ngoài dự kiến**.

### 3.5. Thu hẹp quyền, dữ liệu và ranh giới tin cậy

Ngay cả sau khi loại bỏ một lớp lỗi, các lớp lỗi khác vẫn có thể gây thiệt hại. Cấp quyền chính xác cho dịch vụ và phân tách chức năng giúp giới hạn hậu quả nếu một thành phần bị xâm nhập.

Ví dụ, dịch vụ xuất báo cáo không cần quyền sửa tài khoản; dịch vụ hiển thị ảnh không cần kết nối mạng đến database quản trị. Tương tự, API chỉ cần trả ba trường thông tin thì không nên lấy và serialize cả bản ghi chứa dữ liệu nhạy cảm.

Việc giảm quyền và bề mặt tấn công là **phòng vệ chiều sâu**, thường không thay thế kiểm soát loại bỏ lỗi gốc.

## 4. Ví dụ 1: thiết kế truy vấn để ngăn SQL injection do ghép giá trị

Xét API tra cứu tài khoản theo email.

**Mã dễ lỗi:**

```ts
// Minh họa đường nguy hiểm: KHÔNG dùng trong production.
async function findAccountByEmail(email: string) {
  const sql = "SELECT id, email FROM accounts WHERE email = '" + email + "'";
  return db.query(sql);
}
```

Dữ liệu do người dùng điều khiển được chèn vào cú pháp SQL, khiến đầu vào có thể làm thay đổi ý nghĩa truy vấn.

**Cách hiện thực an toàn hơn cho trường hợp giá trị động:**

```ts
// Ví dụ API truy vấn dùng tham số, cú pháp cụ thể tùy driver.
async function findAccountByEmail(email: string) {
  return db.query(
    "SELECT id, email FROM accounts WHERE email = $1",
    [email]
  );
}
```

Tuy nhiên, thay một hàm chưa phải loại bỏ lớp lỗi trên toàn hệ thống. Cần thiết kế tầng truy cập dữ liệu với các ràng buộc:

1. Tầng nghiệp vụ dùng hàm truy vấn có tham số hoặc query builder an toàn; không dùng helper ghép chuỗi SQL.
2. Truy vấn cần chọn cột hoặc thứ tự động phải ánh xạ yêu cầu vào **tập định danh được phép**; placeholder thường không thể thay thế cú pháp cho tên bảng, tên cột.
3. Cơ sở dữ liệu cấp quyền tối thiểu cho tài khoản ứng dụng, chia theo chức năng nếu cần.
4. Review, lint hoặc kiểm tra kiến trúc phát hiện nơi dùng API raw SQL không được phép.
5. Kiểm thử tích hợp đưa đầu vào có ký tự đặc biệt và payload gây hại vào các đường truy vấn được hỗ trợ.

Kết quả mong muốn không chỉ là “API tra cứu đã hết SQL injection”, mà là **lập trình viên triển khai tính năng tra cứu mới không có lý do hay cách thuận tiện để tạo lại lỗi ghép dữ liệu thành SQL**.

## 5. Ví dụ 2: thiết kế luồng nhiều tenant để ngăn bỏ sót phân quyền

Một nền tảng quản lý hóa đơn có nhiều tổ chức. Người dùng đăng nhập thuộc tổ chức A không được xem hóa đơn của tổ chức B.

### Thiết kế dễ tái phát lỗi

```text
API GET /invoices/:id
  → Load hóa đơn theo id
  → Từng handler tự nhớ kiểm tra tenant và vai trò
  → Trả hóa đơn
```

Một endpoint mới hoặc tác vụ export có thể bỏ qua bước phân quyền. Dù từng dòng code còn lại hoàn toàn đúng, hệ thống vẫn có lỗi **Broken Object Level Authorization (BOLA)**.

### Thiết kế giảm khả năng bỏ sót

```mermaid
flowchart TD
    A[Request từ người dùng] --> B[Xác minh danh tính]
    B --> C[Thiết lập ngữ cảnh truy cập phía máy chủ]
    C --> D[Chính sách quyền: chủ thể + hành động + tài nguyên]
    D -->|Không đủ quyền hoặc không xác định| E[Từ chối]
    D -->|Được phép| F[Truy cập dữ liệu có ràng buộc tenant]
    F --> G[(Kho dữ liệu)]
    G --> H[Chỉ trả trường dữ liệu được phép]
```

Những quyết định cần thiết kế từ đầu:

- **Nguồn tenant đáng tin:** quan hệ thành viên/ủy quyền được xác minh ở máy chủ; không mặc định tin header hoặc `tenantId` do client gửi.
- **Điểm kiểm tra quyền:** có API hoặc service chịu trách nhiệm ra quyết định `can(actor, action, resource)`, được dùng trên mọi đường truy cập nghiệp vụ liên quan.
- **Giới hạn truy vấn:** truy vấn thường được ràng buộc bởi ngữ cảnh tenant hoặc chính sách tương ứng; với mô hình thích hợp có thể dùng Row-Level Security (RLS) ở DB như một lớp bảo vệ bổ sung.
- **Đặc quyền tối thiểu:** tài khoản xử lý request thông thường không được sở hữu quyền đọc toàn bộ dữ liệu nhiều tenant; quyền quản trị phải tách biệt.
- **Lỗi phải từ chối:** khi thiếu danh tính, thiếu ngữ cảnh hoặc dịch vụ chính sách không xác định quyền, không tự động cho phép.

Cần xem xét kỹ **đường quản trị, background job, cache, search index, xuất báo cáo, CDN và đường đọc trực tiếp từ DB**. RLS không giúp ích nếu ứng dụng dùng vai trò có thể vượt qua chính sách mà không kiểm soát; middleware cũng không che phủ tác vụ nền nếu tác vụ đó không đi qua middleware.

Bất biến được kiểm chứng bằng kiểm thử truy cập **cùng tenant**, **khác tenant**, **không có quyền hành động**, **không có danh tính** và **khi thành phần phân quyền lỗi**. Mục tiêu thiết kế là mọi đường đi hợp lệ phải chủ động xác nhận quyền theo cùng quy tắc.

## 6. Ví dụ 3: thay API tải URL tùy ý để loại bỏ một nguồn SSRF

Một ứng dụng tạo hình thu nhỏ từ ảnh cho các sản phẩm. Thiết kế ban đầu nhận `imageUrl` từ người dùng và để server tải về. Đây là ranh giới nguy hiểm: server thường truy cập được các hệ thống mà trình duyệt người dùng không truy cập được.

**Luồng cũ:**

```text
Client gửi URL bất kỳ
     → Server fetch URL
     → Đọc response
     → Tạo thumbnail
```

Chỉ thêm danh sách chặn một vài địa chỉ nội bộ là chưa đủ. Có các trường hợp khó xử lý như redirect, hostname trỏ đến địa chỉ không mong muốn, DNS thay đổi, nhiều dạng biểu diễn IP và giao thức không cần thiết.

**Thay đổi ở cấp sản phẩm và kiến trúc:**

- Nếu tính năng chỉ cần ảnh do người dùng tải lên: dùng **upload trực tiếp vào kho lưu trữ kiểm soát**, quét/xác minh tệp và xử lý bằng `objectId`. Không cần API nhận URL tùy ý.
- Nếu bắt buộc lấy ảnh từ đối tác: chọn đối tác từ danh sách tích hợp, giữ endpoint phía server và không để client điều khiển host/port; kiểm soát redirect và giới hạn mạng đi ra.
- Nếu nghiệp vụ thực sự cần URL bất kỳ: không thể nói đã loại bỏ hoàn toàn lớp SSRF. Phải thiết kế bộ fetch chuyên trách với kiểm soát tên miền, phân giải DNS/IP, redirect, giao thức, kích thước, thời gian, quyền mạng và giám sát phù hợp.

Ví dụ này minh họa quyết định quan trọng: **đổi đặc tả tính năng** có thể loại bỏ một cơ chế khai thác hiệu quả hơn việc chỉ thêm validation vào implementation cũ. Dù vậy, xử lý ảnh upload vẫn phải kiểm soát kiểu tệp, kích thước, nội dung độc hại và quyền truy cập.

## 7. Ma trận lựa chọn cho các lớp lỗi thường gặp

| Lớp lỗi thường gặp | Quyết định thiết kế giúp giảm/loại bỏ cơ chế gây lỗi | Rủi ro còn phải xử lý |
| --- | --- | --- |
| SQL injection từ giá trị đầu vào | Truy vấn tham số hóa mặc định, hạn chế raw SQL và chỉ định danh SQL từ allowlist | SQL động ở vị trí không hỗ trợ tham số; quyền DB |
| XSS từ chèn HTML không đáng tin | Template/component mặc định escape; tránh API render HTML thô cho nội dung người dùng | HTML cần hỗ trợ có chủ đích, thuộc tính/URL nguy hiểm, DOM sink |
| BOLA/IDOR | Bất biến phân quyền theo tài nguyên; cơ chế bắt buộc kiểm tra trên mọi đường nghiệp vụ | Caller ngoài cơ chế, quyền quá rộng, truy cập DB trực tiếp |
| Path traversal | Thao tác bằng object ID và storage API, không chấp nhận đường dẫn tùy ý do client chọn | Kiểm tra owner của object, symbolic link nếu vẫn dùng filesystem, cấu hình storage |
| SSRF từ URL bất kỳ | Không cho client chỉ định điểm đến; tích hợp endpoint cố định hoặc upload tệp | Redirect, DNS/IP, cấu hình egress, dependency xử lý tệp |
| Lộ bí mật trong log | Log theo sự kiện và danh sách field cho phép; không truyền toàn bộ request/credential vào logger mặc định | Field nhạy cảm phát sinh mới, stack trace và trace ở hệ thống khác |
| Sai cấu hình mở quyền | Mặc định deny/private; cấu hình có schema và validate trước khi khởi động | Thay đổi quyền khi triển khai, chênh lệch môi trường |
| Quên kiểm tra lỗi phân quyền | Giao diện chính sách bắt buộc trả kết quả Allow/Deny; lỗi và trạng thái không xác định đều từ chối | Sẵn sàng dịch vụ, trải nghiệm lỗi, đường bypass ngoài chính sách |

Bảng không phải công thức áp dụng máy móc. Một biện pháp chỉ mang ý nghĩa “loại bỏ lớp lỗi” khi kiến trúc **thật sự không còn đường tương đương có thể tạo lại chính cơ chế nguy hiểm** trong phạm vi được tuyên bố.

## 8. Quy trình thực hành trước khi triển khai

### Bước 1 — Ghi rõ tài sản, luồng và ranh giới

Liệt kê dữ liệu nhạy cảm, hành động được phép, chủ thể thực hiện, các API liên quan, kho dữ liệu và nơi dữ liệu vượt qua ranh giới tin cậy. Vẽ ít nhất một đường đi từ đầu vào đến thao tác có đặc quyền.

Ví dụ: `client → API → service → database`. Xác định ngay chỗ nào input có thể trở thành câu lệnh, điểm đến mạng, đường dẫn file, quyền truy cập hoặc thông tin hiển thị.

### Bước 2 — Nhóm lỗi theo nguyên nhân lặp lại

Tránh lập danh sách chỉ theo tên CVE hay endpoint. Hỏi:

- Điều gì khiến *nhiều* lập trình viên có thể mắc cùng một lỗi?
- Có API nào trao khả năng nguy hiểm nhưng không kiểm soát cách dùng?
- Chính sách nào đang tồn tại dưới dạng “hãy nhớ làm đúng”?
- Có hành vi nào khiến hệ thống tự động cho phép khi thiếu thông tin?
- Một nhóm người dùng/dịch vụ có đang được cấp nhiều quyền hơn chức năng cần không?

Kết quả cần là mô tả có thể kiểm chứng, ví dụ: “mọi endpoint báo cáo có thể truy cập dữ liệu tenant khác vì bộ repository cho phép query theo ID mà không đòi ngữ cảnh tenant”.

### Bước 3 — Tìm điểm thay đổi có hiệu lực rộng nhất

Ưu tiên theo thứ tự cân nhắc:

1. **Xóa đường nguy hiểm** nếu sản phẩm không cần nó.
2. **Thu hẹp đầu vào và khả năng** nếu bắt buộc giữ chức năng.
3. **Thiết lập API mặc định an toàn** và ngăn dùng đường cũ.
4. **Bắt buộc thực thi chính sách tại ranh giới đáng tin** và có lớp bảo vệ độc lập khi phù hợp.
5. **Giảm quyền và tác động** nếu một đường bảo vệ vẫn bị vượt qua.

Thứ tự này là gợi ý lựa chọn, không phải bắt buộc áp dụng đủ năm cách cho mọi vấn đề.

### Bước 4 — Kiểm tra tác dụng phụ và đường vòng

Đánh giá một thay đổi thiết kế đối với cả hệ thống:

- API cũ, job nền, migration và công cụ vận hành có cần chuyển đổi không?
- Có đội nào vẫn dùng trực tiếp credential hoặc API nguy hiểm?
- Thành phần kiểm tra quyền gặp sự cố thì request bị từ chối hay tự cho phép?
- Mặc định mới có làm hỏng chức năng hợp lệ không; cần cơ chế ủy quyền rõ ràng nào?
- Hiệu năng, chi phí, tính sẵn sàng và khả năng xử lý lỗi thay đổi ra sao?

Dùng **ADR (Architecture Decision Record)** ngắn để ghi bối cảnh, phương án, lý do chọn, rủi ro còn lại và cách xác minh. Một quyết định không được kiểm tra đường bypass thường chỉ dời điểm phát sinh lỗi.

### Bước 5 — Mã hóa bất biến thành tiêu chí chấp nhận

Ví dụ cho thiết kế repository chỉ cho phép truy cập dữ liệu theo tenant:

```text
Given người dùng A thuộc tenant A và biết ID hợp lệ của bản ghi thuộc tenant B
When A gọi bất kỳ đường đọc dữ liệu thông thường nào
Then không có dữ liệu nhạy cảm của B được trả về

Given dịch vụ phân quyền lỗi hoặc không xác định được quyền
When API cần xác nhận quyền để tiếp tục
Then thao tác bị từ chối và không có tác dụng phụ trái phép

Given một developer triển khai API tra cứu mới
When sử dụng tầng truy cập dữ liệu được hỗ trợ
Then truy vấn bắt buộc đi qua tham số hóa và ngữ cảnh tenant phù hợp
```

Kiểm thử không chỉ đánh giá kết quả “đúng dữ liệu”, mà cần cố tình **đổi tenant, bỏ thông tin xác thực, thử input bất thường, tạo lỗi phụ thuộc và thử đường truy cập khác**. Với quy tắc mang tính kiến trúc, có thể thêm static check hoặc kiểm thử tích hợp để phát hiện việc sử dụng trực tiếp API không được phép.

### Bước 6 — Chuyển đổi có kiểm soát và theo dõi tái phát

Khi thay API cũ, liệt kê caller, sửa từng vị trí, ngăn thêm caller mới dùng đường cũ và loại bỏ đường cũ khi đã chuyển xong. Nếu phải giữ ngoại lệ, ghi rõ người sở hữu, lý do, thời hạn và kiểm soát bổ sung.

Sau triển khai, dùng code review, kiểm thử định kỳ và tín hiệu vận hành để phát hiện **đường mới không đi qua thiết kế**. Đánh giá lại khi có thay đổi hạ tầng, quyền IAM, luồng dữ liệu hoặc yêu cầu sản phẩm.

## 9. Đo lường hiệu quả đúng cách

Không thể kết luận đã loại bỏ một lớp lỗi chỉ vì công cụ quét báo “0 finding”. Bằng chứng thuyết phục hơn gồm:

| Câu hỏi kiểm chứng | Bằng chứng mong đợi |
| --- | --- |
| Cơ chế nguy hiểm có còn xuất hiện trên đường sản phẩm hỗ trợ? | Sơ đồ caller; danh sách API bị cấm hoặc đã gỡ; kết quả kiểm tra kiến trúc |
| Developer có vô tình đi vòng cơ chế an toàn được không? | API an toàn là mặc định; đường nguy hiểm bị hạn chế; kiểm thử caller mới |
| Các bất biến quan trọng có được thực thi nhất quán không? | Test cho quyền đúng/sai, tenant khác, dữ liệu bất thường, lỗi phụ thuộc |
| Nếu một cơ chế vẫn bị lỗi, phạm vi thiệt hại là gì? | Rà soát quyền service, phân đoạn mạng, giới hạn dữ liệu và giám sát |
| Phương án có giữ yêu cầu nghiệp vụ và khả năng vận hành? | Kiểm thử chức năng, đo độ trễ/tải và quy trình xử lý lỗi |

Một quyết định thiết kế tốt cần có **phạm vi loại bỏ cụ thể**, ví dụ: “mọi truy vấn tìm kiếm trong API khách hàng đều dùng binding cho giá trị và không được dùng ghép chuỗi tạo SQL”. Tránh kết luận chung chung như “đã hết SQL injection” nếu còn hệ thống báo cáo hoặc raw query khác.

## 10. Bài tập tình huống

**Tình huống A — Upload tài liệu.** Nhóm phát triển đang vá lỗi path traversal bằng cách loại bỏ chuỗi `../` khỏi tên tệp trước khi ghi vào thư mục. Hãy đề xuất một phương án thiết kế để người dùng không còn chọn đường dẫn thật trên máy chủ.

*Định hướng:* server phát sinh object ID; storage service quyết định vị trí lưu; ánh xạ ID–owner được kiểm tra khi truy cập; không coi tên tệp hiển thị là đường dẫn. Vẫn kiểm tra kích thước, nội dung và quyền lưu trữ.

**Tình huống B — Giao diện quản trị.** API quản trị đang dựa vào việc nút “Xóa người dùng” chỉ hiển thị cho admin. Có thể làm gì ở cấp thiết kế để giảm lớp lỗi “quên kiểm tra quyền ở một endpoint”?

*Định hướng:* xác định chính sách theo vai trò, hành động và tài nguyên; bắt buộc xác minh quyền phía server; dùng điểm thực thi chung cho route quản trị và kiểm thử từ chối với người không có quyền. Ẩn nút chỉ là hỗ trợ giao diện.

**Tình huống C — Tích hợp dịch vụ bên ngoài.** Sản phẩm chỉ cần tra cứu thông tin từ hai nhà cung cấp cố định, nhưng thiết kế API cho phép nhập URL tùy ý để tải dữ liệu. Phương án nào làm giảm bề mặt tấn công mạnh nhất?

*Định hướng:* thay URL tùy ý bằng lựa chọn nhà cung cấp và định danh yêu cầu; server tự chọn endpoint cố định, giới hạn egress và kiểm soát redirect. Nếu yêu cầu URL bất kỳ thực sự cần thiết, tài liệu phải nêu rõ rủi ro SSRF còn lại.

**Tình huống D — Chuyển đổi hệ thống cũ.** Một số service đã dùng repository an toàn, nhưng có một CLI vận hành vẫn được dùng tài khoản DB toàn quyền. Có thể tuyên bố đã loại bỏ lớp lỗi lộ dữ liệu liên tenant chưa?

*Định hướng:* chưa thể tuyên bố ở phạm vi toàn hệ thống; cần phân tích quyền và đường dữ liệu của CLI, thu hẹp credential, kiểm soát caller và giới hạn phạm vi kết luận vào những đường đã xác minh.

## Ghi nhớ

- Hãy tìm **cơ chế chung khiến lỗi tái diễn**, rồi xem có thể xóa, thu hẹp hoặc thay thế cơ chế đó bằng một giao diện an toàn hơn không.
- Làm cho thao tác an toàn trở thành **mặc định** và kiểm soát đường đi ngoài cơ chế; đừng phụ thuộc hoàn toàn vào trí nhớ của từng developer.
- Luôn xác định **ranh giới tin cậy**, **quyền tối thiểu**, **hành vi từ chối khi lỗi** và **các lớp bảo vệ độc lập**.
- Mọi tuyên bố “đã loại bỏ lớp lỗi” phải ghi rõ **phạm vi, giả định, đường bypass còn lại và bằng chứng kiểm thử**.

Trước khi triển khai một tính năng mới, hãy hỏi: **“Nếu người viết một endpoint tương lai quên một bước bảo mật, thiết kế hiện tại có vẫn ngăn được sai sót ấy không?”** Nếu câu trả lời là không, đó là tín hiệu cần xem lại kiến trúc để giảm khả năng cả lớp lỗi tiếp tục xuất hiện.
