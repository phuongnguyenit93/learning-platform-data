# Input từ mobile app: xác định ranh giới tin cậy và phòng chống injection

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chỉ ra các nguồn dữ liệu không đáng tin cậy đi qua một ứng dụng Android/iOS, kể cả khi chúng không xuất hiện trong ô nhập liệu.
2. Phân biệt kiểm tra phía mobile với kiểm tra và quyết định bảo mật phía máy chủ.
3. Lần theo luồng dữ liệu từ thiết bị đến API, dịch vụ và các bộ diễn giải như SQL, NoSQL, shell, template hoặc hệ thống AI.
4. Áp dụng kiểm tra dữ liệu, xác thực, phân quyền, truy vấn tham số hóa và biện pháp bảo vệ theo đúng ngữ cảnh.
5. Thiết kế ca kiểm thử chứng minh API vẫn an toàn khi yêu cầu được tạo ngoài ứng dụng chính thức.

## 1. Vì sao input từ mobile app nằm ngoài vùng tin cậy?

Ứng dụng mobile thường có giao diện được kiểm soát: bộ chọn ngày, bàn phím số, nút mua hàng, biểu mẫu đăng ký hoặc danh sách giá trị cố định. Tuy nhiên, **giao diện không phải là ranh giới bảo mật của máy chủ**. Người gửi yêu cầu có thể sử dụng thiết bị đã chỉnh sửa, một phiên bản ứng dụng bị thay đổi, công cụ gửi HTTP hoặc mã tự viết để tạo yêu cầu mà giao diện thông thường không cho phép.

Ví dụ, màn hình đặt hàng chỉ cho nhập số lượng từ 1 đến 10. Điều đó **không chứng minh** máy chủ sẽ chỉ nhận số lượng trong khoảng này. API có thể nhận `quantity: -1`, chuỗi thay vì số, trường thừa `role: "admin"`, hoặc một giá trị chứa cú pháp truy vấn. Trình kiểm tra ở mobile giúp người dùng nhập liệu đúng và giảm lỗi vô ý; API vẫn phải tự xác minh dữ liệu được dùng để xử lý nghiệp vụ.

Trong chủ đề *injection prevention*, vấn đề xảy ra khi dữ liệu từ vùng ít tin cậy bị đưa vào vị trí có quyền diễn giải thành **cú pháp điều khiển**: câu SQL, biểu thức NoSQL, lệnh hệ điều hành, LDAP/XPath, template, nội dung HTML/JavaScript hoặc chỉ dẫn cho mô hình ngôn ngữ. Việc dữ liệu xuất phát từ ứng dụng đã phát hành trên kho ứng dụng không làm mất đi nguy cơ đó.

## 2. Xác định các ranh giới và điểm chuyển giao dữ liệu

```mermaid
flowchart LR
    A["Người dùng / QR / deep link / tệp / thông báo"] --> B["Ứng dụng mobile"]
    B --> C["API công khai"]
    C --> D["Xác thực và phân quyền"]
    D --> E["Kiểm tra dữ liệu / xử lý nghiệp vụ"]
    E --> F["SQL / NoSQL / shell / template / AI"]
    F --> G["Dữ liệu hoặc tác động đầu ra"]
    X["Client tự viết / yêu cầu đã chỉnh sửa"] --> C
    classDef danger fill:#fff2e8,stroke:#dd7a42,color:#542b13
    class A,B,X,C danger
```

Sơ đồ nhấn mạnh ba ranh giới:

- **Nguồn ngoài → ứng dụng:** dữ liệu từ người dùng, deep link, QR, clipboard, WebView, tệp tải về và thông báo có thể do bên khác kiểm soát. Ứng dụng phải xử lý chúng như dữ liệu đầu vào.
- **Ứng dụng/thiết bị → API:** máy chủ không thể mặc định tin vào body, query string, header, cookie, tên tệp, thời điểm gửi hoặc thông tin về thiết bị. Đây là ranh giới quan trọng nhất cho kiểm soát nghiệp vụ.
- **Dịch vụ → bộ diễn giải:** ngay cả sau khi một yêu cầu đã được xác thực, trường dữ liệu vẫn không được tự biến thành một phần của câu lệnh, truy vấn, tên thuộc tính động hay chỉ dẫn có quyền cao.

**Xác thực danh tính không đồng nghĩa với tin cậy dữ liệu.** Một tài khoản hợp lệ vẫn có thể gửi chuỗi độc hại, cố truy cập tài nguyên của người khác, sửa giá tiền hoặc vô tình tải lên nội dung bị nhiễm injection.

### Những nguồn input dễ bị bỏ sót

| Nguồn | Ví dụ | Điều cần kiểm tra ở ranh giới |
| --- | --- | --- |
| Ô nhập, bộ chọn, bộ lọc | Từ khóa, số lượng, ngày, `sort`, `page` | Kiểu, kích thước, tập giá trị; giới hạn số bản ghi |
| JSON gửi đến API | `userId`, `orderId`, `price`, `role` | Schema, trường thừa, quyền của người dùng đối với đối tượng |
| URL và deep link | `https://app.example.com/redeem?code=...` | Nguồn URL, định dạng tham số; xác minh giao dịch tại máy chủ |
| QR, NFC, clipboard, chia sẻ từ app khác | Mã ưu đãi, URL, văn bản tìm kiếm | Coi nội dung là do bên ngoài cung cấp |
| Push notification và remote config | Mã chiến dịch, đường dẫn, tham số điều hướng | Kiểm tra dữ liệu trước khi dùng; không cấp quyền theo nội dung thông báo |
| Tệp và media | Tên tệp, ảnh, CSV, PDF, metadata EXIF | Kích thước, loại thực, nội dung, quyền truy cập, tên lưu trữ |
| WebView và JavaScript bridge | Thông điệp JS gọi hàm native | Giới hạn nguồn trang, API bridge và dữ liệu truyền qua |
| Dữ liệu lưu cục bộ, offline sync | Giỏ hàng, bản nháp, hàng đợi thao tác | Có thể bị sửa trước khi đồng bộ; kiểm tra lại ở server |
| Header và định danh thiết bị | `X-User-Id`, `X-Device-Id`, locale | Header tùy ý không chứng minh danh tính hay quyền hạn |

Vị trí dữ liệu trong một thành phần có tên “internal” cũng không tạo ra sự tin cậy. Chẳng hạn một deep link được hệ điều hành chuyển vào ứng dụng, hoặc tên tệp được thư viện upload đọc ra, vẫn có thể mang nội dung do kẻ khác kiểm soát.

## 3. Tình huống 1: sửa yêu cầu API để gây SQL injection

Giả sử mobile hiển thị lịch sử đơn hàng và gọi `GET /orders/123`. Một backend viết nhanh có thể tạo truy vấn bằng cách nối tham số vào SQL:

```js
// KHÔNG AN TOÀN: orderId được ghép trực tiếp thành cú pháp SQL.
app.get("/orders/:orderId", async (req, res) => {
  const sql =
    "SELECT id, owner_id, total FROM orders WHERE id = '" +
    req.params.orderId +
    "'";
  const result = await db.query(sql);
  res.json(result.rows);
});
```

Ứng dụng chính thức có thể chỉ truyền số, nhưng người gọi API khác có thể gửi giá trị như `' OR '1'='1`. Khi được nối chuỗi, phần đầu vào thay đổi ý nghĩa điều kiện truy vấn. Ngoài injection, ví dụ trên còn thiếu kiểm tra xem đơn hàng có thuộc người gọi hay không.

Một phương án an toàn hơn kết hợp **kiểm tra định dạng**, **truy vấn tham số hóa** và **phân quyền cấp đối tượng**:

```js
// Ví dụ Express + PostgreSQL; requireAuth đã kiểm tra
// token/session trên máy chủ và cung cấp req.user.id.
app.get("/orders/:orderId", requireAuth, async (req, res, next) => {
  const rawId = req.params.orderId;

  // Giả định ID đơn hàng là số nguyên dương, tối đa 15 chữ số.
  if (!/^[1-9][0-9]{0,14}$/.test(rawId)) {
    return res.status(400).json({ error: "orderId không hợp lệ" });
  }

  try {
    const result = await db.query(
      "SELECT id, owner_id, total FROM orders " +
        "WHERE id = $1 AND owner_id = $2",
      [Number(rawId), req.user.id]
    );

    if (result.rows.length === 0) {
      return res.sendStatus(404);
    }

    return res.json({
      id: result.rows[0].id,
      total: result.rows[0].total
    });
  } catch (error) {
    return next(error);
  }
});
```

Trong mã an toàn, `$1` và `$2` là placeholder do driver PostgreSQL xử lý. Giá trị `rawId` không thể trở thành toán tử SQL. Điều kiện `owner_id = $2` được gắn với danh tính đã xác thực ở máy chủ; backend không lấy `ownerId` từ JSON hoặc header do mobile gửi để quyết định quyền xem đơn hàng.

Kiểm tra `orderId` theo định dạng hỗ trợ thông báo lỗi rõ ràng nhưng **không thay thế** tham số hóa. Cũng vậy, tham số hóa bảo vệ cú pháp SQL nhưng **không thay thế** kiểm tra quyền truy cập đối tượng. Cả hai kiểm soát giải quyết các vấn đề khác nhau.

## 4. Tình huống 2: JSON hợp lệ vẫn có thể mang toán tử NoSQL

Điện thoại gửi JSON không có nghĩa mọi giá trị trong JSON là chuỗi hay số đơn giản. Ví dụ API đăng nhập hoặc tìm tài khoản có thể có cách truy vấn nguy hiểm:

```js
// KHÔNG AN TOÀN nếu username là một object.
const account = await users.findOne({
  username: req.body.username
});
```

Nếu bộ phân tích JSON chấp nhận `{"username":{"$ne":null}}`, giá trị `username` trở thành một object biểu đạt toán tử truy vấn MongoDB. Đây là **NoSQL operator injection**: server đã cho phép dữ liệu do client chọn thay đổi cấu trúc truy vấn.

Với endpoint yêu cầu username là chuỗi, kiểm tra kiểu trước khi dựng truy vấn:

```js
const username = req.body.username;
if (
  typeof username !== "string" ||
  username.length < 1 ||
  username.length > 64 ||
  !/^[A-Za-z0-9_.-]+$/.test(username)
) {
  return res.status(400).json({ error: "username không hợp lệ" });
}

const account = await users.findOne({ username });
```

Ở đây regex là **quy tắc miền dữ liệu minh họa** cho một username chỉ cho phép một số ký tự; không nên áp dụng cùng regex cho tên người, địa chỉ hay văn bản tự do. Khi xây dựng truy vấn NoSQL, tránh đưa nguyên `req.body`, đối tượng điều kiện hoặc toán tử từ client trực tiếp vào API truy vấn. Nếu client gửi bộ lọc, hãy ánh xạ từng trường được cho phép sang biểu thức truy vấn do server kiểm soát.

## 5. Tình huống 3: giá trị của mobile trở thành cú pháp động

Tham số hóa thường dùng cho **giá trị** trong SQL; không thể dựa vào placeholder để chọn tùy ý tên cột, tên bảng hoặc hướng `ORDER BY`. Chẳng hạn mobile cho người dùng chọn `newest` hoặc `oldest`, nhưng backend lại ghép thẳng `sort` vào SQL thì client có thể điều khiển phần cú pháp.

Ánh xạ giá trị bên ngoài vào một tập biểu thức cố định:

```js
const allowedSort = {
  newest: "created_at DESC",
  oldest: "created_at ASC"
};

const sort = typeof req.query.sort === "string"
  ? req.query.sort
  : "newest";
const orderBy = Object.prototype.hasOwnProperty.call(allowedSort, sort)
  ? allowedSort[sort]
  : allowedSort.newest;

const result = await db.query(
  "SELECT id, total FROM orders WHERE owner_id = $1 " +
    "ORDER BY " + orderBy + " LIMIT $2",
  [req.user.id, 20]
);
```

Chuỗi ghép vào `ORDER BY` trong ví dụ này luôn được lấy từ hai hằng số nằm ở server. Client chỉ chọn một **khóa nghiệp vụ**. Tương tự, tên template, đường dẫn, tùy chọn lệnh, tên thuộc tính LDAP, trường sắp xếp NoSQL và loại báo cáo cần ánh xạ theo danh sách cho phép, thay vì sử dụng trực tiếp chuỗi từ thiết bị.

## 6. Tình huống 4: deep link và dữ liệu được chuyển từ ứng dụng khác

Người dùng bấm `https://app.example.com/redeem?code=SUMMER24`, hệ điều hành mở ứng dụng và truyền URL cho Activity. Dù sử dụng Android App Links hoặc iOS Universal Links có xác minh miền, **giá trị tham số `code` vẫn là input bên ngoài**. Liên kết có thể được tạo hoặc chia sẻ bởi bất kỳ ai.

Ví dụ Android/Kotlin chỉ cho qua đường dẫn và dạng mã dự kiến:

```kotlin
val uri = intent?.data ?: return
if (
    uri.scheme != "https" ||
    uri.host != "app.example.com" ||
    uri.path != "/redeem"
) return

val code = uri.getQueryParameter("code") ?: return
if (code.length !in 1..64 || !code.matches(Regex("[A-Za-z0-9_-]+"))) {
    return
}

// Chuyển code đến API. Backend vẫn phải xác minh:
// mã có tồn tại, còn hạn, áp dụng cho tài khoản này và còn lượt sử dụng.
```

Đây là bước lọc đầu vào tại ứng dụng để tránh xử lý nhầm liên kết hoặc dữ liệu lỗi. Server phải kiểm tra điều kiện đổi mã, chống sử dụng lặp và áp dụng các quy tắc về quyền. Không dùng `code` để ghép câu SQL, mở đường dẫn tệp tùy ý hoặc tạo tên template.

Trên Android, dữ liệu từ `Intent`, `extras`, deep link và thành phần `exported` cần được kiểm tra theo quyền và mục đích của component. Trên iOS, dữ liệu từ URL scheme, Universal Link, pasteboard và extension cũng phải được đối xử tương tự. Với WebView, chỉ mở nội dung và JavaScript bridge cần thiết; tránh để một trang không đáng tin gọi trực tiếp chức năng native có đặc quyền. Không dựa vào kiểm tra tên miền đơn thuần để quyết định nội dung trang có được phép gọi mọi thao tác hay không.

## 7. Tránh nhầm lẫn giữa tin cậy kênh, thiết bị và dữ liệu

Các cơ chế sau có giá trị, nhưng phục vụ những mục tiêu khác nhau:

| Cơ chế | Bảo vệ điều gì? | Không đảm bảo điều gì? |
| --- | --- | --- |
| HTTPS/TLS | Bảo vệ truyền thông khỏi nghe lén hoặc sửa trên đường truyền trong mô hình đe dọa tương ứng | Người gọi gửi dữ liệu hợp lệ về mặt nghiệp vụ |
| Xác thực token/session | Xác định danh tính phiên theo quy trình xác thực đã được server kiểm tra | Người gọi có quyền với mọi `orderId` hoặc `userId` gửi đến |
| Certificate pinning | Tăng khả năng chống một số tình huống chặn/sửa luồng HTTPS | Request từ thiết bị hoặc ứng dụng đã bị can thiệp là đáng tin |
| Phát hiện root/jailbreak, app attestation | Cung cấp tín hiệu về tình trạng thiết bị hoặc tính toàn vẹn của ứng dụng | Tất cả input đều an toàn; có thể bỏ kiểm tra tại API |
| Validation ở UI | Cải thiện trải nghiệm nhập liệu và giảm lỗi vô ý | Không ai có thể gửi request ngoài giao diện |
| WAF/API gateway | Lọc một số mẫu tấn công và áp dụng chính sách chung | Thay thế truy vấn tham số hóa hoặc phân quyền ở dịch vụ |

Không chuyển quyết định về giá, quyền, hạn mức, chủ sở hữu tài nguyên hoặc kết quả thanh toán cho dữ liệu do mobile tự xác nhận. Ví dụ, client có thể gửi `productId` và `quantity`, nhưng server nên tra giá sản phẩm từ nguồn có thẩm quyền, tính tổng tiền và xác nhận trạng thái thanh toán bằng quy trình đáng tin cậy.

## 8. Thiết kế phòng vệ tại từng điểm tiêu thụ

Một luồng xử lý request có thể được tổ chức theo thứ tự:

1. **Giới hạn request ở biên:** đặt giới hạn kích thước body, số lượng phần tử, độ sâu JSON, kích thước tệp và tần suất yêu cầu. Việc giới hạn sớm ngăn dữ liệu bất thường tiêu tốn tài nguyên.
2. **Phân tích theo schema và kiểm tra kiểu:** phân biệt chuỗi, số, boolean, array và object; kiểm tra `null`, thiếu trường, trùng trường (nếu parser cho phép), trường không khai báo và khoảng giá trị. Không dựa vào ép kiểu ngầm như `"0"`, `0` và `false`.
3. **Chuẩn hóa có chủ đích:** chỉ chuẩn hóa những trường có quy tắc rõ ràng. Nếu đường dẫn hoặc Unicode cần chuẩn hóa, kiểm tra giá trị đã chuẩn hóa và tránh giải mã nhiều lần khiến kết quả kiểm tra khác kết quả sử dụng.
4. **Xác thực và phân quyền theo thao tác:** xác minh danh tính server-side, kiểm tra quyền đối với từng tài nguyên, trường có thể sửa và trạng thái nghiệp vụ. Không dùng `role`, `isAdmin`, `price` hay `ownerId` do client tự khai làm nguồn quyết định.
5. **Bảo vệ đúng sink:** dùng prepared statement cho SQL; dựng bộ lọc NoSQL theo schema; tránh shell khi có API thư viện; nếu phải chạy tiến trình, truyền tham số dưới dạng danh sách đối số với shell bị tắt và danh sách lệnh được cho phép; dùng API LDAP/XPath/templating an toàn theo ngữ cảnh.
6. **Bảo vệ đầu ra:** khi văn bản từ mobile được hiển thị lại, mã hóa đầu ra theo bối cảnh HTML/attribute/JavaScript/URL; tránh `innerHTML` hoặc tắt autoescape chỉ vì nguồn là mobile. Với nội dung đưa vào LLM, tách dữ liệu người dùng khỏi chỉ dẫn có đặc quyền và kiểm soát công cụ mà mô hình có thể gọi.
7. **Theo dõi và phản hồi an toàn:** trả mã lỗi nhất quán, không lộ câu truy vấn hay stack trace; log cấu trúc và metadata cần thiết để phát hiện bất thường, đồng thời hạn chế ghi token, mật khẩu, dữ liệu nhạy cảm hoặc toàn bộ payload không kiểm soát.

**Validation và output encoding không phải hai tên gọi cho cùng một biện pháp.** Validation quyết định trường dữ liệu có đáp ứng hợp đồng đầu vào; parameterization giữ dữ liệu không bị diễn giải là cú pháp truy vấn; output encoding bảo vệ lúc đưa dữ liệu vào một ngữ cảnh hiển thị hoặc thực thi khác.

### Ví dụ nghiệp vụ: gửi đơn hàng từ mobile

Giả sử thiết bị gửi:

```json
{
  "productId": "sku-42",
  "quantity": 2,
  "unitPrice": 1000,
  "userId": "another-user",
  "isAdmin": true
}
```

Một API thiết kế tốt chỉ tiếp nhận các trường cần thiết như `productId` và `quantity`, từ chối hoặc bỏ qua trường ngoài schema theo quy định rõ ràng, lấy `userId` từ phiên đã xác thực, lấy `unitPrice` từ cơ sở dữ liệu và tự tính tổng tiền. Kể cả `productId` là chuỗi hợp lệ, nó vẫn phải được dùng làm **giá trị tham số** trong truy vấn và được kiểm tra sản phẩm có thể mua hay không. Nếu client gửi `quantity` với giá trị âm, quá lớn hoặc sai kiểu, server phải từ chối trước khi thực hiện xử lý nghiệp vụ.

Với dữ liệu đồng bộ khi offline, nguyên tắc không thay đổi. Một đơn hàng được lưu trong SQLite trên điện thoại có thể bị sửa trước khi gửi; thời điểm lưu cục bộ không phải bằng chứng về giá, tồn kho, quyền hay thời gian giao dịch. Server phải đánh giá lại điều kiện tại lúc tiếp nhận hoặc hoàn tất thao tác.

## 9. Kiểm thử theo hướng vượt qua UI

Chỉ kiểm thử thao tác trên màn hình mobile sẽ không phát hiện đầy đủ lỗi ở trust boundary. Hãy dùng một môi trường thử nghiệm được phép, gửi request trực tiếp đến API với token và dữ liệu kiểm thử phù hợp, quan sát cả mã trạng thái lẫn tác động lên dữ liệu.

| Thử nghiệm | Input kiểm thử | Kết quả kỳ vọng |
| --- | --- | --- |
| Sai kiểu | `quantity: "2"`, `quantity: null`, `username: {"$ne":null}` | Schema xử lý đúng hợp đồng; không đưa object thành toán tử NoSQL |
| Ngoài miền giá trị | `quantity: -1`, giá trị vượt hạn mức, chuỗi rất dài | Trả lỗi kiểm tra; không ghi giao dịch bất hợp lệ |
| Cú pháp injection | Chuỗi chứa dấu nháy và toán tử trong `orderId` hoặc từ khóa tìm kiếm | Được coi là dữ liệu hoặc bị từ chối theo schema; không thay đổi cú pháp truy vấn |
| Sửa chủ sở hữu | Đổi `ownerId`/`userId` hoặc truy cập ID tài nguyên của tài khoản khác | Server dùng danh tính thật và chặn truy cập trái quyền |
| Trường bổ sung | Thêm `role`, `isAdmin`, `discount`, `unitPrice` | Không làm thay đổi quyền hoặc giá trị có thẩm quyền |
| Bộ lọc/sắp xếp | Giá trị `sort` hoặc tên trường không thuộc allowlist | Bị từ chối hoặc dùng lựa chọn mặc định an toàn |
| Deep link/tệp | URL sai host/path, tham số dài, tên tệp bất thường | Client kiểm tra; server vẫn từ chối hành động không hợp lệ |
| Phát lại yêu cầu | Gửi lại thao tác thanh toán/đổi mã bằng cùng định danh giao dịch | Không ghi nhận trùng nếu nghiệp vụ đòi hỏi tính duy nhất/idempotency |
| Kiểm soát tài nguyên | JSON sâu, nhiều phần tử, tệp lớn, gọi quá nhanh | Giới hạn hoạt động và trả lỗi phù hợp |

Khi kiểm thử injection, không chỉ tìm chuỗi báo lỗi. Một truy vấn bị thay đổi nhưng trả HTTP 200 vẫn có thể là lỗi. Hãy xác nhận thêm rằng số hàng trả về, tài nguyên được phép truy cập và trạng thái trong database không bị ảnh hưởng bởi dữ liệu ngoài ý muốn. Kiểm thử nên bao gồm cả endpoint được gọi từ deep link, notification, WebView và đồng bộ offline vì chúng thường ít được kiểm tra hơn biểu mẫu chính.

## 10. Bài tập tình huống

Một ứng dụng giao đồ ăn gửi `POST /coupons/apply` với JSON:

```json
{
  "cartId": "cart-831",
  "couponCode": "WELCOME",
  "discountPercent": 90,
  "customerId": "user-42"
}
```

Hãy xác định ít nhất ba ranh giới tin cậy và đề xuất cách xử lý ở backend trước khi tính tiền.

**Gợi ý đáp án:** (1) Mã giảm giá có thể đến từ deep link hoặc QR nên là input ngoài; kiểm tra định dạng rồi đối chiếu mã tại server. (2) Toàn bộ body từ mobile qua API là không đáng tin; lấy customer từ phiên xác thực và kiểm tra quyền đối với `cartId`. (3) Truy vấn dữ liệu khuyến mại phải tham số hóa và tuân thủ schema; không đưa chuỗi `couponCode` trực tiếp vào SQL/NoSQL. (4) `discountPercent` phải được tính bởi máy chủ từ quy tắc khuyến mại, không dùng giá trị phía client. (5) Nếu nghiệp vụ chỉ cho áp dụng mã một lần, cần kiểm soát đồng thời và chống gửi lại request.

## Ghi nhớ

Input từ mobile app là **dữ liệu đi qua một thiết bị mà phía máy chủ không kiểm soát hoàn toàn**. Mọi API công khai phải được thiết kế để đứng vững khi request không đi qua giao diện chính thức. Xác thực xác định ai gửi yêu cầu; phân quyền quyết định họ được thao tác tài nguyên nào; validation kiểm tra hợp đồng dữ liệu; và biện pháp riêng cho từng sink ngăn dữ liệu bị diễn giải thành lệnh. Phòng thủ hiệu quả đòi hỏi kết hợp đầy đủ các lớp đó tại đúng ranh giới tin cậy.
