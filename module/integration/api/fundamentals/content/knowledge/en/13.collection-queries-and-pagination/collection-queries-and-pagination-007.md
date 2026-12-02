# Thiết kế cursor không trong suốt và phạm vi hiệu lực của cursor

## 1. Một con trỏ phân trang không chỉ là vị trí trong danh sách

Một hệ thống bán hàng cung cấp API đọc đơn hàng theo thứ tự từ mới đến cũ:

~~~http
GET /v1/orders?status=PAID&pageSize=3&sort=createdAt:desc HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <token>
~~~

Giả sử lúc đầu danh sách có sáu đơn đã thanh toán, sắp theo thời điểm tạo:

| Thứ tự hiện tại | Đơn | createdAt |
| --- | --- | --- |
| 1 | ord_106 | 2026-11-27T10:06:00Z |
| 2 | ord_105 | 2026-11-27T10:05:00Z |
| 3 | ord_104 | 2026-11-27T10:04:00Z |
| 4 | ord_103 | 2026-11-27T10:03:00Z |
| 5 | ord_102 | 2026-11-27T10:02:00Z |
| 6 | ord_101 | 2026-11-27T10:01:00Z |

Trang đầu trả về **ord_106, ord_105, ord_104**. Ngay sau đó, một đơn **ord_107** được tạo ở đầu danh sách.

Nếu client chuyển sang trang thứ hai bằng **offset=3**, trang thứ hai theo trạng thái mới có thể bắt đầu bằng **ord_104**. Đơn này đã xuất hiện ở trang đầu: client bị **lặp kết quả** vì thứ tự vị trí đã dịch chuyển. Ngược lại, xóa hoặc loại bỏ phần tử ở đầu danh sách có thể khiến offset bỏ sót một đơn.

Một **cursor** có thể diễn đạt ranh giới đã duyệt: “trang tiếp theo bắt đầu sau **ord_104** theo thứ tự của truy vấn hiện tại”, thay vì “bỏ qua ba hàng đầu tiên của danh sách mới”. Nếu khóa sắp xếp ổn định và backend thực hiện đúng, cách tiếp cận này thường ít bị ảnh hưởng bởi thao tác chèn/xóa ở đầu danh sách hơn offset.

Tuy nhiên, một câu hỏi mới xuất hiện:

> Client có thể lấy cursor của **status=PAID**, rồi dùng nó cho **status=CANCELLED**? Có thể chuyển cursor giữa hai tenant? Có thể sửa giá trị cursor để đọc dữ liệu khác? Cursor tồn tại vĩnh viễn không?

Những câu hỏi đó chính là phạm vi của bài **“Thiết kế cursor không trong suốt và phạm vi hiệu lực của cursor”**, thuộc chương **Thiết kế truy vấn, tập hợp và phân trang** của module **INTEGRATION_API_FUNDAMENTALS**. Bởi API là hợp đồng giao tiếp giữa các hệ thống, cursor phải được thiết kế nhất quán với dữ liệu trao đổi, request-response, lỗi HTTP, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích.

**Sau bài học, người học có thể:**

1. Giải thích vì sao cursor cần là **opaque token** đối với client, thay vì offset hoặc một khóa có thể tự sửa.
2. Thiết kế thứ tự phân trang **toàn phần và ổn định**, bao gồm tie-breaker khi nhiều hàng có cùng thời gian.
3. Gắn cursor với **phạm vi truy vấn**: bộ lọc, sắp xếp, tenant/quyền truy cập, phiên bản hợp đồng và dữ liệu/snapshot khi cần.
4. Chọn cơ chế bảo vệ cursor phù hợp: token lưu trạng thái ở server, token được xác thực tính toàn vẹn, hoặc token mã hóa.
5. Định nghĩa thời hạn, thu hồi, lỗi cursor và cách client khởi động lại an toàn.
6. Kiểm thử tính đúng đắn khi dữ liệu chèn/xóa/cập nhật, khi retry, khi đổi quyền, khi nhiều vùng dữ liệu và khi cursor hết hạn.

## 2. Cursor không trong suốt (opaque cursor) là gì?

**Opaque cursor** là một giá trị mà **client phải xem như chuỗi không thể diễn giải về mặt hợp đồng**. Client nhận nó từ server, lưu trong phạm vi phiên phân trang cần thiết và gửi lại **nguyên trạng** khi muốn lấy trang tiếp theo.

Ví dụ hợp đồng response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {"id":"ord_106","createdAt":"2026-11-27T10:06:00Z","status":"PAID"},
    {"id":"ord_105","createdAt":"2026-11-27T10:05:00Z","status":"PAID"},
    {"id":"ord_104","createdAt":"2026-11-27T10:04:00Z","status":"PAID"}
  ],
  "pageInfo": {
    "hasMore": true,
    "nextCursor": "cur_v1_R4d7qM2xopaque"
  }
}
~~~

Giá trị **cur_v1_R4d7qM2xopaque** chỉ là chuỗi minh họa, không phải token hợp lệ hay thuật toán mã hóa được khuyến nghị. Client phải sử dụng chính giá trị server trả về, không dựa vào tiền tố **cur_v1**, không tách chữ số và không đoán ranh giới thời gian từ token.

Request tiếp theo:

~~~http
GET /v1/orders?status=PAID&pageSize=3&sort=createdAt:desc&cursor=cur_v1_R4d7qM2xopaque HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <token>
~~~

Trong ví dụ này, endpoint yêu cầu các tham số còn lại của truy vấn được giữ nguyên. Một thiết kế khác có thể chỉ yêu cầu **cursor** vì toàn bộ tham số truy vấn đã được mã hóa trong token; lựa chọn nào cũng cần được công bố rõ.

### 2.1. “Opaque” nói về hợp đồng client–server

Opaque **không có nghĩa** server không biết bên trong token. Server có thể:

- Tra token ngẫu nhiên trong một kho lưu trạng thái.
- Giải mã một payload đã được mã hóa an toàn.
- Xác minh chữ ký/MAC của một payload chứa khóa sắp xếp và phạm vi.
- Dùng một cơ chế cursor có trạng thái của backend nếu đáp ứng yêu cầu vận hành.

Điểm chung là **client không được biết và không được phụ thuộc cấu trúc nội bộ**. Server có thể thay cách tạo cursor mà vẫn giữ hợp đồng public, miễn token đã phát hành được xử lý đúng trong thời hạn hiệu lực.

### 2.2. Opaque không tự đồng nghĩa với bí mật

Một chuỗi Base64 khó đọc **không bảo vệ dữ liệu**. Nếu payload chỉ được Base64URL-encode, ai có token có thể giải mã và đọc nội dung.

Ngược lại, một token có chữ ký chống sửa đổi **vẫn có thể lộ nội dung** nếu payload được mã hóa kiểu encoding chứ không được **mã hóa bảo mật**. Và một token khó đoán **không thay thế authorization** khi server tra dữ liệu.

**Hãy tách ba thuộc tính:**

| Thuộc tính | Câu hỏi | Cơ chế thường dùng |
| --- | --- | --- |
| **Opaque ở mức hợp đồng** | Client có phải hiểu cấu trúc không? | Không công bố cấu trúc, coi token là một chuỗi nguyên vẹn |
| **Toàn vẹn/chống sửa** | Client có thể đổi filter/tenant/lastKey trong token mà vẫn được nhận không? | MAC/chữ ký an toàn hoặc token stateful không đoán được |
| **Bí mật nội dung** | Người giữ token có đọc được ID/filter/timestamp bên trong không? | Mã hóa được xác thực (AEAD) hoặc chỉ lưu trạng thái ở server |

## 3. Cursor khác offset, page number và database cursor

### 3.1. Offset dựa trên số lượng hàng được bỏ qua

~~~http
GET /v1/orders?limit=50&offset=100 HTTP/1.1
~~~

Ý nghĩa thường gặp: bỏ qua 100 hàng đầu theo thứ tự hiện tại rồi lấy 50 hàng. Đây là phương pháp đơn giản, nhưng có các rủi ro:

- Chèn/xóa ở đầu danh sách khi client chuyển trang có thể làm lặp/bỏ sót.
- OFFSET sâu có thể khiến database phải đọc/sắp xếp/bỏ qua nhiều hàng.
- Số thứ tự trang thường không thể ổn định nếu tập dữ liệu thay đổi liên tục.
- Sort không xác định thứ tự toàn phần có thể làm kết quả thay đổi ngay cả khi dữ liệu không đổi.

Offset không “luôn sai”: nó có thể phù hợp với tập dữ liệu nhỏ, gần như tĩnh, báo cáo snapshot hoặc giao diện cần nhảy tới trang N. Nhưng phải cân nhắc semantics và tải.

### 3.2. Keyset/seek pagination dùng khóa của hàng cuối đã trả

Với sắp xếp **createdAt DESC, id DESC**, server có thể nhớ cặp khóa của hàng cuối trang trước: **(2026-11-27T10:04:00Z, ord_104)**. Trang tiếp theo chỉ lấy hàng **đứng sau cặp khóa này** trong cùng thứ tự.

Cách này thường được gọi là **keyset pagination** hoặc **seek pagination**. Một opaque cursor có thể chứa hoặc ánh xạ tới cặp khóa đó. Nhưng **opaque cursor không buộc backend phải dùng keyset**: server có thể dùng snapshot hoặc stateful cursor. Đây là hai khái niệm có liên quan nhưng không đồng nhất.

### 3.3. Database cursor không nhất thiết là API cursor

Một database có thể hỗ trợ cursor nằm trong phiên giao dịch/kết nối. Không nên tự hiểu HTTP cursor là đối tượng DB phải giữ nguyên connection mở qua nhiều request.

Giữ transaction và connection trong nhiều phút chỉ vì user đang lật trang có thể làm tăng tài nguyên, giữ snapshot cũ và làm hệ thống khó mở rộng. API thường nên **chuyển trạng thái cần thiết thành token an toàn hoặc trạng thái server có TTL**, thay vì để client chi phối một DB transaction lâu dài.

## 4. Trước khi có cursor, phải định nghĩa thứ tự kết quả

Cursor chỉ có nghĩa khi server biết chính xác **“hàng nào đứng sau hàng nào”**.

Giả sử có ba đơn cùng thời điểm tạo:

| createdAt | id |
| --- | --- |
| 2026-11-27T10:04:00Z | ord_104 |
| 2026-11-27T10:04:00Z | ord_103 |
| 2026-11-27T10:04:00Z | ord_102 |

Nếu API chỉ dùng:

~~~sql
ORDER BY created_at DESC
~~~

thì thứ tự của ba hàng có cùng created_at **không được xác định đầy đủ**. Database có thể trả chúng theo thứ tự khác ở các lần query, nhất là khi kế hoạch thực thi, index hoặc số node thay đổi.

Giải pháp thường dùng là **khóa sắp xếp kép**:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

Trong đó **id** phải duy nhất trong phạm vi tập dữ liệu đang truy vấn. Khi so sánh được và không có trùng cặp **(createdAt, id)**, thứ tự trở thành **toàn phần** đối với các hàng trong phạm vi đó.

### 4.1. Tie-breaker quan trọng hơn trực giác “timestamp đủ chính xác”

Ngay cả timestamp có microsecond, hai bản ghi vẫn có thể cùng giá trị do batch import, đồng hồ hoặc ứng dụng cấp giá trị. Không dựa vào xác suất ít trùng để bỏ tie-breaker.

**Tốt:** **ORDER BY created_at DESC, id DESC**, với ID so sánh được và duy nhất.

**Chưa đủ:** **ORDER BY created_at DESC**, nếu created_at có thể trùng.

**Không ổn định:** **ORDER BY RANDOM()** hoặc một hàm có kết quả thay đổi giữa các request nếu muốn phân trang xuyên nhiều lần gọi.

### 4.2. Cột sắp xếp có thể thay đổi là một rủi ro riêng

Nếu dùng **updatedAt DESC**, một đơn vừa được cập nhật có thể nhảy lên đầu danh sách trong khi client đang chuyển trang. Keyset giảm rủi ro dịch chuyển do chèn/xóa ở đầu, nhưng **không tự bảo đảm không lặp/không bỏ sót khi khóa sắp xếp của hàng thay đổi**.

Do đó, chọn khóa bất biến như **createdAt** cộng ID thường dễ lý giải hơn cho một danh sách lịch sử. Nếu yêu cầu sort theo cột mutable như **amount** hoặc **updatedAt**, phải mô tả consistency và cân nhắc snapshot hoặc cơ chế khác.

### 4.3. NULL, kiểu dữ liệu và collation cũng quyết định thứ tự

Nếu trường sort có thể **null**, cần công bố cách xếp null trước/sau và cursor encoding hỗ trợ giá trị null. Nếu sort trên string, collation, Unicode normalization và phân biệt chữ hoa/thường có thể làm thay đổi thứ tự qua DB/version khác nhau.

**Không dùng phép so sánh khác với ORDER BY**: keyset predicate phải sử dụng cùng ngữ nghĩa thứ tự, bao gồm NULLS FIRST/LAST, collation và tie-breaker.

## 5. Từ trang đầu tới trang tiếp theo bằng keyset

Giả sử endpoint lọc **status=PAID**, **sort=createdAt:desc** và có **id** làm tie-breaker.

### 5.1. Query trang đầu

~~~sql
-- Ví dụ SQL kiểu PostgreSQL, với tham số bind.
SELECT id, created_at, status, customer_id
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
~~~

Nếu client yêu cầu **pageSize=3**, server đọc tối đa **4 hàng** (**pageSize + 1**) để xác định có còn phần tử tiếp theo trong kết quả query hay không.

Ví dụ server nhận 4 hàng:

~~~text
ord_106, ord_105, ord_104, ord_103
~~~

Server trả **3 hàng đầu**. Dấu mốc cho cursor tiếp theo phải là **hàng cuối thực sự trả cho client**, tức **ord_104**, không phải hàng đọc dư **ord_103**.

### 5.2. Query trang tiếp theo

Với sort giảm dần trên cặp **(createdAt, id)**:

~~~sql
SELECT id, created_at, status, customer_id
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (
    created_at < :after_created_at
    OR (
      created_at = :after_created_at
      AND id < :after_id
    )
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
~~~

**after_created_at** và **after_id** đến từ cursor đã được server kiểm tra, không lấy trực tiếp từ giá trị do client tùy ý đổi.

Nếu database có tuple comparison với ngữ nghĩa tương thích, predicate có thể viết gọn:

~~~sql
AND (created_at, id) < (:after_created_at, :after_id)
~~~

Dạng gọn này chỉ phù hợp khi kiểu dữ liệu, collation, xử lý null và chiều sort cho phép so sánh nhất quán. Với nhiều cột có chiều sort khác nhau, hoặc NULLS FIRST/LAST, cần predicate tương ứng; không sao chép máy móc dấu **<**.

### 5.3. Lần trả kết quả với createdAt trùng

Giả sử trang đầu kết thúc bằng:

~~~json
{
  "id": "ord_103",
  "createdAt": "2026-11-27T10:04:00Z"
}
~~~

Trong dữ liệu còn một hàng **ord_102** có cùng timestamp. Predicate:

~~~sql
created_at < :after_created_at
OR (created_at = :after_created_at AND id < :after_id)
~~~

vẫn bao gồm **ord_102** vì **ord_102 < ord_103** theo thứ tự id của ví dụ. Nếu chỉ dùng **created_at < :after_created_at**, hệ thống sẽ **bỏ sót** ord_102.

### 5.4. Không đổi sort direction giữa hai trang

Nếu trang đầu dùng **createdAt DESC**, trang sau dùng **createdAt ASC**, dấu mốc “sau” đổi nghĩa. Cursor phải được ràng buộc vào thứ tự truy vấn ban đầu hoặc bị từ chối khi client đổi sort.

## 6. hasMore, nextCursor và ranh giới trang

Response ví dụ:

~~~json
{
  "items": [
    {"id":"ord_106","createdAt":"2026-11-27T10:06:00Z"},
    {"id":"ord_105","createdAt":"2026-11-27T10:05:00Z"},
    {"id":"ord_104","createdAt":"2026-11-27T10:04:00Z"}
  ],
  "pageInfo": {
    "pageSize": 3,
    "hasMore": true,
    "nextCursor": "cur_v1_R4d7qM2xopaque"
  }
}
~~~

### 6.1. Những quy tắc cần thống nhất

- **items** là các hàng được phép xuất hiện theo bộ lọc và quyền truy cập.
- **pageSize** phản ánh số phần tử tối đa client yêu cầu hoặc page size server áp dụng, tùy contract; nên đặt tên rõ.
- **hasMore** biểu thị còn ít nhất một hàng tiếp theo tại **thời điểm truy vấn** trong phạm vi snapshot/consistency được áp dụng.
- **nextCursor** là giá trị opaque do server tạo từ **mốc cuối trang thực sự trả**.
- Khi không còn trang, có thể trả **hasMore=false** và **nextCursor=null** hoặc bỏ nextCursor theo schema đã công bố.

### 6.2. Dùng LIMIT pageSize + 1 đúng cách

Nếu backend trả **pageSize + 1 hàng**, server biết có hàng bổ sung trong tập kết quả vừa query. Server chỉ xuất **pageSize hàng đầu** và tạo cursor từ **hàng cuối đã xuất**.

**Sai:** lấy hàng thứ pageSize+1 làm mốc cursor. Hàng đó chưa được client thấy, nên trang sau dùng mốc của nó sẽ bỏ sót hàng này.

**Sai:** trả **hasMore=true** chỉ vì vừa lấy đủ pageSize hàng. Có thể đó chính xác là cuối danh sách; cần đọc thêm một hàng hoặc cơ chế tương đương để biết chắc.

**Cần xem xét:** lọc quyền truy cập **sau khi** lấy LIMIT trong DB có thể khiến số item trả ra không đủ pageSize hoặc hasMore sai. Tốt hơn là áp đúng filter và authorization trong truy vấn có thẩm quyền, hoặc có cơ chế fill và dừng có giới hạn.

### 6.3. Tập dữ liệu thay đổi sau lúc tính hasMore

hasMore không phải lời hứa rằng trang tiếp theo luôn còn hàng vào lúc client gọi. Một hàng có thể bị xóa hoặc mất quyền trước request sau; client nên xử lý được trang trống hoặc kết thúc sớm theo contract.

## 7. “Phạm vi hiệu lực” của cursor bao gồm những gì?

Một cursor chỉ có ý nghĩa khi server biết **nó được tạo cho truy vấn nào, người gọi nào, tập dữ liệu nào và thời điểm nào**.

Ví dụ cursor được sinh từ:

~~~http
GET /v1/orders?status=PAID&customerId=cus_8&pageSize=50&sort=createdAt:desc HTTP/1.1
Authorization: Bearer <tenant-a-user-token>
~~~

Đặt ra các câu hỏi sau:

- Nếu client đổi **status=PAID** thành **CANCELLED**, cursor có còn hợp lệ?
- Nếu đổi **customerId=cus_8** thành **cus_9**, kết quả có bị bỏ sót hoặc lộ dữ liệu không?
- Nếu đổi sort từ createdAt DESC sang amount ASC, afterKey được hiểu ra sao?
- Nếu người dùng đổi từ tenant A sang tenant B, token có bị từ chối không?
- Nếu người dùng bị thu hồi quyền xem khách hàng cus_8 sau trang đầu, quyền có được kiểm tra lại không?
- Nếu client chờ 24 giờ trong khi data retention đã dọn dữ liệu, token có còn được hỗ trợ?
- Nếu backend chuyển dữ liệu từ vùng/shard này sang vùng khác, còn đủ thông tin để nối trang không?

**Một bảng chính sách phạm vi** có thể là:

| Thành phần | Khuyến nghị ràng buộc/kiểm tra | Lý do |
| --- | --- | --- |
| API/collection | **orders** hoặc query identifier | Không dùng cursor của orders cho invoices |
| API version / cursor format version | **v1** và quy tắc tương thích | Backend biết cách đọc token |
| Filter | status, customerId, createdFrom/createdTo... đã chuẩn hóa | Tránh dùng mốc của truy vấn khác |
| Sort | Tập cột và chiều sort cùng tie-breaker | AfterKey chỉ có nghĩa trong một thứ tự |
| Tenant / data partition | Tenant/scoped dataset identity tin cậy | Tránh lẫn dữ liệu đa tenant |
| Principal hoặc authorization scope | Theo yêu cầu bảo mật của sản phẩm | Không chuyển token như quyền truy cập |
| Page size | Chọn ràng buộc hoặc cho đổi có quy tắc | Không vô tình thay semantics khi nối trang |
| Projection / include | Theo lựa chọn hợp đồng | Tránh sai mapping hoặc thay truy vấn |
| Snapshot/watermark | Khi có bảo đảm consistency tương ứng | Xác định tập kết quả được phép duyệt |
| issuedAt/expiresAt | TTL/expiration | Giới hạn thời gian hiệu lực và chi phí lưu state |
| Backend/index generation | Khi quá trình tái xây index có thể làm cursor sai | Biết khi nào cần từ chối để khởi động lại |

Không bắt buộc **mọi** cursor phải khóa **mọi** giá trị ở bảng. Ví dụ, một cursor chỉ gắn vào cặp khóa có thể vẫn hoạt động khi client đổi pageSize nếu server thiết kế cho phép. Quan trọng là **chính sách có lý do, an toàn, nhất quán và được công bố**, không phụ thuộc một payload token tình cờ có gì.

## 8. Gắn cursor với bộ lọc: tránh tiếp tục ở một danh sách khác

Trang đầu:

~~~http
GET /v1/orders?status=PAID&customerId=cus_8&pageSize=20&sort=createdAt:desc HTTP/1.1
~~~

Trang tiếp theo bị client đổi:

~~~http
GET /v1/orders?status=CANCELLED&customerId=cus_8&pageSize=20&sort=createdAt:desc&cursor=cur_v1_R4d7qM2xopaque HTTP/1.1
~~~

Nếu server lấy mốc từ danh sách **PAID** nhưng truy vấn **CANCELLED**, dấu mốc không đại diện cho phần đã duyệt của danh sách mới. Kết quả có thể bỏ sót các đơn CANCELLED “mới hơn” mốc đó, dù client chưa từng nhìn thấy chúng.

### 8.1. Hai cách thiết kế hợp đồng phổ biến

**Cách A — Client gửi lại các tham số ban đầu.**

~~~http
GET /v1/orders?status=PAID&customerId=cus_8&sort=createdAt:desc&pageSize=20&cursor=<opaque> HTTP/1.1
~~~

Server kiểm tra các tham số đó **khớp với scope đã lưu trong cursor**. Nếu không khớp, trả lỗi cursor/query không hợp lệ.

**Cách B — Cursor mang toàn bộ thông tin truy vấn cần thiết.**

~~~http
GET /v1/orders?cursor=<opaque> HTTP/1.1
~~~

Server khôi phục filter/sort/page size từ token hoặc trạng thái lưu. Một số API cấm gửi thêm các filter khi có cursor để tránh mơ hồ.

Cả hai cách đều có thể phù hợp. Chọn một cách và ghi rõ **tham số nào bắt buộc, được bỏ qua, được phép thay đổi hoặc khiến request bị từ chối**.

### 8.2. Hash của truy vấn chuẩn hóa

Một lựa chọn với token stateless là đưa **queryFingerprint** — digest của dạng truy vấn đã chuẩn hóa — vào token:

~~~json
{
  "v": 1,
  "collection": "orders",
  "sort": "createdAt:desc,id:desc",
  "queryFingerprint": "digest-of-canonical-query",
  "after": {
    "createdAt": "2026-11-27T10:04:00Z",
    "id": "ord_104"
  }
}
~~~

Đây là **payload logic minh họa**, **không phải cursor công khai an toàn nếu chỉ Base64-encode và gửi đi**. Hệ thống thật phải bảo vệ tính toàn vẹn và cân nhắc bí mật của payload.

**Fingerprint phải bao phủ các điều kiện ảnh hưởng tập kết quả**, như tenant scope, status, customerId, createdFrom/createdTo, include/visibility khi chúng ảnh hưởng truy vấn. Không dùng một hash tự đặt không có bảo vệ tính toàn vẹn để thay authorization hoặc MAC.

## 9. Chuẩn hóa truy vấn trước khi ràng buộc cursor

Hai URI trông khác nhau có thể có ý nghĩa logic giống nhau:

~~~text
/v1/orders?status=PAID&customerId=cus_8&pageSize=20
/v1/orders?customerId=cus_8&pageSize=20&status=PAID
~~~

Nếu hệ thống coi **thứ tự query parameters** không quan trọng cho endpoint này, chúng nên có cùng dạng canonical để ràng buộc cursor. Nhưng phải thận trọng: **query parameters có thể lặp**, nhiều API xử lý mảng bằng thứ tự xuất hiện hoặc cách nối danh sách; không được sort/rewrite tất cả mà không xem semantics.

### 9.1. Quy tắc canonicalization cần được định nghĩa

Một canonicalization theo hợp đồng có thể:

1. Parse query theo URI syntax và quy tắc encoding đã công bố.
2. Kiểm tra tên parameter được hỗ trợ; reject unknown nếu đó là chính sách.
3. Áp default một cách xác định, chẳng hạn **status=ALL** khi thiếu.
4. Chuyển timestamp về một biểu diễn nhất quán, ví dụ UTC theo format được công bố.
5. Chuẩn hóa enum value theo policy **không tự lowercase một cách nguy hiểm**.
6. Với filter dạng tập hợp không quan tâm thứ tự, sắp xếp phần tử đã chuẩn hóa; nếu filter là danh sách có thứ tự, giữ thứ tự.
7. Kiểm tra duplicate parameters và lựa chọn rõ **reject/first/last/list**, không tùy lớp parser.
8. Tạo biểu diễn canonical có cấu trúc, sau đó hash/sign hoặc lưu cùng cursor.

### 9.2. Ba lỗi canonicalization hay gặp

- **pageSize=020** và **pageSize=20** có thể cùng nghĩa nếu đây là integer; đừng hash chuỗi thô rồi vô cớ xem khác, trừ khi contract yêu cầu giữ spelling.
- **customerId=cus_8** và **customerId=CUS_8** không được tự coi cùng ID nếu ID case-sensitive.
- **createdFrom=2026-11-27T09:00:00Z** và **2026-11-27T16:00:00+07:00** có thể là cùng thời điểm; nếu domain dùng instants, canonicalization nên phản ánh điều đó. Nếu domain dùng local date/time không offset, lại là trường hợp khác.

**Kết luận:** “Khớp query” nghĩa là **khớp ngữ nghĩa truy vấn đã chuẩn hóa**, không nhất thiết là chuỗi URL giống từng byte.

## 10. Tenant, danh tính và quyền truy cập là phạm vi bảo mật riêng

Với API đa tenant, server cần bảo đảm cursor không làm mất ranh giới dữ liệu:

~~~text
Tenant A -> GET /orders -> cursor A
Tenant B -> GET /orders?cursor=<cursor A> -> phải bị từ chối hoặc xử lý an toàn
~~~

### 10.1. Tenant scope phải đến từ ngữ cảnh đáng tin cậy

Không dựa vào:

~~~json
{
  "tenantId": "tenant-a"
}
~~~

nằm trong một token do client tự chỉnh để “chứng minh” caller thuộc tenant A. Server cần lấy tenant được phép từ **credential/authorization context** và ràng buộc cursor với phạm vi đó.

Ngay cả khi cursor có MAC hợp lệ chứng minh do server phát hành, **điều đó không chứng minh người gửi hiện có quyền đọc dữ liệu**.

### 10.2. Ràng buộc vào principal hay vào role/scope?

Có nhiều lựa chọn:

| Cách ràng buộc | Ưu điểm | Chi phí/hạn chế |
| --- | --- | --- |
| **tenantId** | Cho phép các user cùng tenant dùng cursor theo policy | Cần kiểm tra lại quyền chi tiết của user hiện tại |
| **principalId** | Hạn chế chuyển cursor giữa user | Không phù hợp nếu workflow cần chuyển giao giữa service account; phải quản lý identity rotation |
| **authorization scope/permission version** | Nhận biết thay đổi quyền quan trọng | Thiết kế quyền/version phức tạp và có thể nhanh hết hiệu lực |
| **Chỉ dựa vào kiểm tra auth mỗi lần** | Đơn giản hóa token và luôn tái đánh giá | Vẫn phải chặn việc dùng cursor làm mốc vào query khác hoặc thông tin cross-tenant |

Không có lựa chọn duy nhất đúng cho mọi tổ chức. API chứa dữ liệu nhạy cảm có thể ràng buộc chặt vào principal và chính sách version. API nội bộ ít nhạy cảm có thể ràng buộc tenant/query và kiểm tra quyền mỗi request.

**Dù chọn gì, quyền truy cập phải được kiểm tra lại ở request hiện tại.** Cursor không phải một “vé vượt qua authentication”.

### 10.3. Thu hồi quyền trong lúc phân trang

Giả sử user đọc được trang 1 của **customerId=cus_8**, sau đó quyền của user bị thu hồi. Trang 2 **không được tiếp tục trả dữ liệu chỉ vì cursor chưa hết TTL**.

Server có thể:

- Trả **403** hoặc **404** theo chính sách tiết lộ tồn tại.
- Trả lỗi cursor-scope không còn hợp lệ, nhưng phải bảo đảm không tiết lộ quyền/đối tượng của người khác.
- Bắt client thực hiện truy vấn lại sau khi có quyền thích hợp.

Không gửi raw role claims hoặc danh sách quyền nội bộ trong thông báo lỗi để “giải thích” tại sao cursor bị thu hồi.

## 11. Page size là một phần của hợp đồng hiệu lực

Giả sử trang 1 dùng **pageSize=20**, trang 2 đổi thành **pageSize=100**.

**Có hai thiết kế hợp lệ:**

1. **Bind pageSize** vào cursor. Client phải dùng cùng kích thước cho đến cuối chuỗi, nếu đổi thì nhận lỗi.
2. **Cho phép thay đổi pageSize** trong giới hạn và giữ cùng afterKey/filter/sort; server dùng số hàng mới nhưng không làm thay đổi mốc logic.

Lựa chọn thứ hai có thể phù hợp với keyset vì mốc “sau hàng X” không phụ thuộc số hàng lấy tiếp. Nhưng với stateful snapshot paging hoặc token chứa offset nội bộ, thay pageSize có thể làm thay đổi semantics. Vì vậy không tự động cho phép.

### 11.1. Server áp giới hạn được hay phải từ chối?

Có thể quy định:

~~~text
pageSize mặc định: 50
pageSize tối thiểu: 1
pageSize tối đa: 200
~~~

Nếu client gửi **pageSize=10000**, API có thể trả **400/422** theo chính sách hoặc clamp về 200 nếu đã công bố. Với clamp, response nên cho biết **effectivePageSize** hoặc biểu diễn rõ size server áp dụng; không để caller tưởng đã nhận đủ 10000.

### 11.2. Không coi pageSize là bảo đảm số item trả về

Ngay cả khi pageSize=50, trang cuối có thể có 7 phần tử. Trong hệ thống có filtering quyền/phân mảnh, có thể ít hơn 50 trước khi kết thúc theo chính sách; cần tránh làm client suy ra **“ít hơn 50 nghĩa là hết”** nếu contract dùng nextCursor/hasMore để quyết định.

## 12. Thời hạn hiệu lực, hết hạn và thu hồi cursor

Cursor không nên mặc nhiên có hiệu lực vô thời hạn.

### 12.1. Những lý do cursor hết hạn

- Cơ chế server-side token có TTL và state bị dọn.
- Dataset snapshot hoặc point-in-time view đã hết thời gian giữ.
- Backend nâng cấp làm cursor format cũ không còn được hỗ trợ.
- Index/collection được tái tạo khiến mốc trước đó không còn áp dụng an toàn.
- Quyền truy cập hoặc tenant scope thay đổi.
- Chính sách retention đã loại bỏ dữ liệu cần để nối trang.
- Khóa xác thực token được thu hồi/rotate theo chính sách.
- Client đã vượt quá thời gian cho phép để duyệt cùng một tập kết quả.

### 12.2. Cần định nghĩa issuedAt và expiresAt hay chỉ TTL?

Ví dụ trạng thái logic:

~~~json
{
  "issuedAt": "2026-11-27T09:00:00Z",
  "expiresAt": "2026-11-27T09:15:00Z",
  "cursorVersion": 1
}
~~~

Đây là metadata **nội bộ/token minh họa**, không phải một chuẩn HTTP bắt buộc. Với token stateful, TTL có thể nằm trong DB/cache; client không nhất thiết phải thấy expiresAt.

Nếu client cần dự đoán deadline, API có thể cung cấp **cursorExpiresAt** trong pageInfo hoặc tài liệu một TTL tối đa. Nhưng không cần tiết lộ cấu trúc token để công bố thời gian hiệu lực.

### 12.3. Sliding expiration hay expiration cố định?

Có hai chính sách:

- **Fixed TTL:** chuỗi phân trang chỉ hợp lệ tới một thời điểm từ lúc bắt đầu. Dễ giới hạn tài nguyên/snapshot.
- **Sliding TTL:** mỗi lần lấy trang hợp lệ gia hạn thời gian; tiện cho người đọc chậm, nhưng cần giới hạn tổng để không giữ trạng thái vô hạn.

Nếu hỗ trợ gia hạn, phải xác định token cũ có còn hợp lệ không, server phát token mới thế nào và giới hạn tổng là gì.

### 12.4. Hết hạn cần lỗi máy đọc được

Response có thể là:

~~~http
HTTP/1.1 410 Gone
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/cursor-expired",
  "title": "Cursor đã hết hiệu lực",
  "status": 410,
  "code": "CURSOR_EXPIRED",
  "action": "RESTART_QUERY"
}
~~~

**410 Gone** chỉ là một lựa chọn thiết kế khi cursor hết hạn, không phải mã HTTP bắt buộc cho mọi API cursor. Một số API dùng **400 Bad Request** hoặc **422** với mã **CURSOR_EXPIRED**. Quan trọng là cùng API phải phân biệt được lỗi cursor do client sửa, do scope mismatch và do TTL theo cách ổn định, nếu an toàn để công bố.

Khi hết hạn, client thường **bắt đầu lại từ trang đầu** theo query hiện tại, không tự chỉnh timestamp hoặc ID bên trong token.

## 13. Cursor được xác thực bằng HMAC và vấn đề bí mật dữ liệu

Một token stateless có thể chứa payload logic:

~~~json
{
  "v": 1,
  "queryId": "orders",
  "tenantScope": "tenant-a",
  "queryFingerprint": "sha256-of-canonical-query",
  "sort": "createdAt:desc,id:desc",
  "after": {
    "createdAt": "2026-11-27T10:04:00Z",
    "id": "ord_104"
  },
  "issuedAt": 1795770000,
  "expiresAt": 1795770900
}
~~~

**Payload ở đây chỉ để giải thích những thông tin server có thể cần.** Không đưa trực tiếp JSON này lên query string rồi xem đó là một cursor đã bảo vệ.

### 13.1. Payload + MAC

Một thiết kế điển hình:

~~~text
canonicalPayload = serializeDeterministically(payload)
payloadPart = base64url(canonicalPayload)
mac = HMAC-SHA256(secretKey, domainSeparator || payloadPart)

token = "cur1." + keyId + "." + payloadPart + "." + base64url(mac)
~~~

**Đây là pseudocode kiến trúc, không phải đặc tả mật mã hoàn chỉnh.** Cần triển khai bằng thư viện mật mã đáng tin cậy, định nghĩa serialization không mơ hồ, giới hạn token size, quản lý key rotation và chống nhầm lẫn giữa các loại token.

Server xác minh MAC bằng cách so sánh an toàn, sau đó kiểm tra **v, expiresAt, tenant, quyền, query scope và mốc sort** trước khi dùng bất kỳ afterKey nào để truy vấn.

**HMAC bảo vệ tính toàn vẹn và nguồn phát hành theo khóa**, không giấu payload. Người giữ token có thể giải mã Base64URL để xem tenant, timestamp, ID hoặc bộ lọc nếu chúng được đưa vào dạng rõ.

### 13.2. Nếu payload chứa dữ liệu nhạy cảm, cân nhắc AEAD

Nếu việc tiết lộ **customerId**, tenant, cấu trúc index, filter nhạy cảm hoặc khóa nội bộ không được phép, dùng:

- **Token ngẫu nhiên stateful** và lưu payload ở server; hoặc
- **Authenticated encryption** (AEAD) bằng thư viện được kiểm chứng, cùng quản lý nonce/key/associated data và version thích hợp.

Không tự mã hóa bằng XOR, mã dịch ký tự, “encrypt rồi Base64” theo thuật toán tự nghĩ hoặc chỉ nén để ẩn. **Mã hóa mà không có xác thực tính toàn vẹn** có thể làm token dễ bị sửa đổi theo cách nguy hiểm.

### 13.3. Không dùng cursor như bearer authorization token

Ngay cả khi token được ký và khó đoán, server vẫn phải xác thực caller hiện tại, kiểm tra tenant/resource permissions và áp filter phù hợp. Nếu người A gửi token cho người B, **B không tự có quyền xem đơn của A**.

### 13.4. Giới hạn tài nguyên trước khi giải mã/parse

Một client có thể gửi cursor dài hàng MB hoặc payload được nén thành dữ liệu khổng lồ. Trước khi verify/decrypt/deserialize, cần:

- Giới hạn độ dài cursor.
- Giới hạn định dạng ký tự và số thành phần.
- Giới hạn kích thước payload sau decode.
- Không log token thô vào error response.
- Phân loại lỗi mà không ném exception ra public response.
- Dùng xử lý thư viện an toàn và tránh các tình huống parser DoS.

## 14. Stateful cursor: token ngẫu nhiên và trạng thái ở server

Một cách khác là server phát token ngẫu nhiên đủ khó đoán:

~~~text
cur1.5Pq9kS2tR7nH8mX4
~~~

Server lưu trạng thái theo token hoặc hash của token:

~~~json
{
  "cursorId": "server-state-42",
  "collection": "orders",
  "tenantScope": "tenant-a",
  "queryFingerprint": "digest-of-canonical-query",
  "after": {
    "createdAt": "2026-11-27T10:04:00Z",
    "id": "ord_104"
  },
  "expiresAt": "2026-11-27T09:15:00Z"
}
~~~

### 14.1. Ưu điểm

- Không đưa payload nội bộ ra cho client.
- Có thể thu hồi cursor ngay bằng cách xóa trạng thái.
- Có thể lưu snapshot/iterator metadata lớn mà không làm token dài.
- Dễ thay backend implementation mà không thay public token.

### 14.2. Chi phí

- Cần một kho lưu trạng thái đủ bền vững/khả dụng trong TTL.
- Scale đa vùng đòi truy cập chung hoặc định tuyến được tới đúng state.
- Số lượng cursor đang hoạt động có thể lớn; phải giới hạn và dọn rác.
- Cache bị xóa có thể làm các cursor chưa đến hạn trở nên vô hiệu.
- Nếu mọi page request phải truy DB + cache state, cần đo latency và chi phí.

**Không có chiến lược nào luôn tối ưu.** Stateless giảm nhu cầu lưu state nhưng token có thể dài và khó thu hồi từng cái. Stateful giúp quản lý snapshot/revocation nhưng đòi hạ tầng state và quota.

## 15. Cursor có phải snapshot hay chỉ là vị trí duyệt?

Đây là điểm dễ gây hiểu nhầm nhất về **phạm vi hiệu lực dữ liệu**.

### 15.1. Keyset live query không phải snapshot

Giả sử trang đầu trả các đơn mới nhất. Trước trang sau:

- Một đơn mới được thêm ở phía trước mốc.
- Một đơn cũ bị xóa.
- Một đơn đổi trạng thái từ PAID sang CANCELLED.
- Một đơn đổi createdAt vì migration/import.
- Phân quyền của caller thay đổi.

Keyset chỉ nói **hàng nào đứng sau mốc** theo query lúc thực hiện. Nó không tự “đóng băng” toàn bộ danh sách tại thời điểm đầu.

**Không được hứa “không bỏ sót, không trùng bất kỳ hàng nào dù có cập nhật” chỉ vì dùng cursor.** Bảo đảm đó cần định nghĩa dữ liệu/snapshot và điều kiện thay đổi cụ thể.

### 15.2. Khóa sort bất biến giúp gì?

Nếu **createdAt** và **id** bất biến, danh sách chỉ có append và không có update filter, keyset thường cho hành vi tốt:

- Hàng mới có createdAt mới hơn mốc đã duyệt không bị chèn vào các trang sau.
- Những hàng đã trả không tự quay về sau mốc do thay đổi khóa.
- Phân trang có thể tiếp tục tới các hàng cũ hơn mà ít bị xê dịch vị trí như offset.

Nhưng **xóa bản ghi**, **đổi filter status** hoặc **đổi quyền** vẫn làm tập kết quả thay đổi. Bảo đảm phải phát biểu với điều kiện rõ ràng.

### 15.3. Khi cần snapshot chính xác

Một nghiệp vụ **xuất tất cả giao dịch trong kỳ để đối soát** có thể yêu cầu tập kết quả cố định để bảo đảm không thiếu/trùng. Có thể dùng:

1. **Snapshot materialization**: tạo danh sách ID/kết quả tại thời điểm bắt đầu và lưu tạm trong TTL.
2. **Point-in-time search snapshot**: dùng cơ chế PIT/scroll được backend hỗ trợ, có TTL và resource limit.
3. **Read version/snapshot ID**: truy vấn trên một phiên bản dữ liệu bất biến hoặc MVCC snapshot được quản lý phù hợp.
4. **High-watermark**: cố định cận dữ liệu lúc bắt đầu, nếu mô hình dữ liệu đảm bảo các field liên quan bất biến và không có backfill làm phá điều kiện.

**High-watermark không tự tương đương snapshot.** Nếu cố định **createdAt <= firstPageTime**, các bản ghi có timestamp cũ được backfill sau đó vẫn có thể xuất hiện; cập nhật status hoặc xóa hàng vẫn thay kết quả. Muốn bảo đảm snapshot nghiêm ngặt cần một cơ chế thực sự cố định tập dữ liệu hoặc version đọc.

### 15.4. Snapshot có chi phí và hạn chế

- Lưu nhiều ID kết quả tốn dung lượng.
- Giữ MVCC snapshot/transaction lâu có thể ảnh hưởng vacuum/retention.
- Search PIT có thời hạn và giới hạn tài nguyên.
- Dữ liệu bị xóa hoặc quyền bị thu hồi vẫn cần chính sách: snapshot có được tiếp tục trả những dữ liệu ấy không?
- Multi-region/shard có thể không cung cấp snapshot toàn cục dễ dàng.

**Ưu tiên nói rõ guarantee trong contract**: live-consistent, read-committed keyset, bounded snapshot, hoặc export job bất đồng bộ. Đừng dùng từ “consistent” chung chung nếu chưa định nghĩa phạm vi.

## 16. Chèn, xóa và cập nhật: so sánh ba kịch bản

### 16.1. Chèn một hàng mới ở đầu danh sách

Trang 1: **106, 105, 104**. Sau đó chèn **107** mới hơn. Trang 2 keyset bắt đầu **sau 104** nên thường trả **103, 102, 101**. Không lặp 104 như offset=3 có thể gặp.

Nhưng client cũng **không thấy 107** trong chuỗi đang duyệt: điều đó phù hợp với việc đã đi qua phần đầu của danh sách live. Nếu client cần “từ thời điểm bắt đầu tới hết dữ liệu” chính xác, phải định nghĩa snapshot/watermark.

### 16.2. Xóa một hàng chưa đọc

Nếu **ord_103** bị xóa trước trang sau, trang 2 có thể trả **ord_102, ord_101**. Cursor vẫn có thể có nghĩa, nhưng **hasMore** và số item thay đổi. Không tự coi “số hàng ít hơn pageSize” là một lỗi máy chủ.

### 16.3. Cập nhật một hàng làm thay đổi sort/filter

Nếu một đơn chuyển **status=PAID → CANCELLED**, nó không còn thuộc query PAID. Nếu một đơn khác chuyển **CANCELLED → PAID** với createdAt cũ hơn mốc, nó có thể xuất hiện ở trang sau mặc dù không thuộc tập đầu tiên.

Nếu sort theo **updatedAt DESC**, một hàng đã thấy ở trang 1 được cập nhật và nhảy lên đầu thì có thể không xuất hiện ở trang sau; một hàng chưa thấy nhảy lên trước mốc có thể bị bỏ qua trong chuỗi. Trong mô hình khác, thay đổi sort có thể làm hàng được nhìn thấy hai lần.

**Hành vi này không giải quyết chỉ bằng ký token.** Chữ ký bảo vệ cursor khỏi bị sửa, không đóng băng dataset.

## 17. Cursor tiến và lùi: không tự suy diễn prevCursor

Một API có thể chỉ hỗ trợ **đi tiếp** bằng nextCursor. Đây là thiết kế đủ tốt cho streaming và duyệt lịch sử.

Nếu hỗ trợ **prevCursor**, cần định nghĩa cách đảo thứ tự:

~~~text
nextCursor: lấy hàng "sau" mốc theo thứ tự chính thức.
prevCursor: lấy hàng "trước" mốc theo thứ tự chính thức,
            thường cần truy vấn đảo sort rồi đảo mảng kết quả.
~~~

### 17.1. Hướng cursor là một phần của scope

Token có thể cần:

~~~json
{
  "direction": "next",
  "sort": "createdAt:desc,id:desc",
  "anchor": {
    "createdAt": "2026-11-27T10:04:00Z",
    "id": "ord_104"
  }
}
~~~

Không dùng nextCursor cho request đi ngược nếu backend hiểu ranh giới khác. **Direction** và anchor convention là một phần phiên bản/hợp đồng token.

### 17.2. Có thể lưu stack cursor phía client

Với UI “Quay lại”, một client có thể giữ lịch sử token từng trang và gọi lại trang trước theo policy. Nhưng với **live dataset**, gọi lại cùng cursor ở thời điểm khác không nhất thiết trả cùng bộ item; nếu cần quay lại đúng snapshot, phải dùng cơ chế snapshot.

### 17.3. Đừng hứa nhảy tới trang N nếu cursor chỉ hỗ trợ đi tuần tự

Một opaque cursor thường không hỗ trợ client tự tạo token cho trang 100. Nếu sản phẩm cần **random access** theo số trang, cân nhắc endpoint/filter khác hoặc snapshot + index, thay vì khuyến khích client giải mã cursor và tự tăng offset.

## 18. HTTP status và error contract cho cursor

Cursor do client gửi là **đầu vào không đáng tin cậy**, cần validate và có lỗi máy đọc được. Một error contract có thể tách:

| Tình huống | Status ví dụ | Mã lỗi công khai | Client làm gì? |
| --- | --- | --- | --- |
| Cursor sai cú pháp/không verify được | **400 Bad Request** | **INVALID_CURSOR** | Bỏ token, bắt đầu lại nếu phù hợp |
| Cursor được tạo cho filter/sort khác | **400** hoặc **409** theo contract | **CURSOR_SCOPE_MISMATCH** | Dùng query ban đầu hoặc bắt đầu lại |
| Cursor hết TTL | **400** hoặc **410 Gone** | **CURSOR_EXPIRED** | Bắt đầu lại |
| Cursor format cũ bị ngừng hỗ trợ | **400/410** theo contract | **CURSOR_UNSUPPORTED_VERSION** | Bắt đầu lại/nâng cấp client nếu cần |
| Cursor của tenant khác | **400/403/404** theo chính sách bảo mật | Mã lỗi chung an toàn | Không tiết lộ dữ liệu của tenant khác |
| Caller hết quyền truy cập collection | **403** hoặc **404** | **ACCESS_DENIED** hoặc mã che tồn tại | Không tiếp tục truy cập |
| pageSize vượt giới hạn | **400/422** theo contract | **INVALID_PAGE_SIZE** | Dùng giới hạn cho phép |
| Backend tạm không sẵn sàng | **503** hoặc lỗi gateway | **SERVICE_UNAVAILABLE** | Retry có giới hạn theo policy |
| Rate limit cho các request trang | **429** | **RATE_LIMIT_EXCEEDED** | Backoff, xét Retry-After |

**Không có mã HTTP chuẩn chuyên biệt bắt buộc cho “cursor expired”.** Các ví dụ trên là lựa chọn thiết kế; điều quan trọng là status, code, hành động, quyền tiết lộ và tài liệu phải nhất quán.

### 18.1. Problem Details an toàn

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_cursor_42

{
  "type": "https://api.example.test/problems/invalid-cursor",
  "title": "Không thể tiếp tục phân trang",
  "status": 400,
  "code": "INVALID_CURSOR",
  "requestId": "req_cursor_42",
  "action": "RESTART_QUERY"
}
~~~

**code/requestId/action** là extension do API ví dụ tự định nghĩa dựa trên **RFC 9457 Problem Details**. Không echo token nhận được hoặc nội dung payload đã decode vào response lỗi.

### 18.2. Khi nào tránh phân biệt quá chi tiết?

Nếu token của tenant khác có MAC hợp lệ nhưng caller không có quyền, public response quá cụ thể kiểu **"tenant scope mismatch: tenant-b"** có thể tiết lộ thông tin. Có thể dùng mã chung **INVALID_CURSOR** hoặc 404/403 tùy policy, trong khi log nội bộ phân loại sâu để điều tra.

### 18.3. Không lạm dụng 500 cho cursor sai

Một token bị sửa hoặc hết hạn là đầu vào không còn hợp lệ theo hợp đồng, không phải lý do để throw exception chưa bắt rồi trả **500 với stack trace**. Thiết kế cần bắt lỗi decode/verify/scope/expiration và chuyển thành public error an toàn.

## 19. Ví dụ một API có hợp đồng cursor rõ ràng

### 19.1. Trang đầu

~~~http
GET /v1/orders?status=PAID&sort=createdAt:desc&pageSize=2 HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
Accept: application/json
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {"id":"ord_106","createdAt":"2026-11-27T10:06:00Z","status":"PAID"},
    {"id":"ord_105","createdAt":"2026-11-27T10:05:00Z","status":"PAID"}
  ],
  "pageInfo": {
    "pageSize": 2,
    "hasMore": true,
    "nextCursor": "cur_v1_demoA"
  }
}
~~~

### 19.2. Trang tiếp theo

~~~http
GET /v1/orders?status=PAID&sort=createdAt:desc&pageSize=2&cursor=cur_v1_demoA HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
Accept: application/json
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"ord_104","createdAt":"2026-11-27T10:04:00Z","status":"PAID"},
    {"id":"ord_103","createdAt":"2026-11-27T10:03:00Z","status":"PAID"}
  ],
  "pageInfo": {
    "pageSize": 2,
    "hasMore": true,
    "nextCursor": "cur_v1_demoB"
  }
}
~~~

### 19.3. Trang cuối

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"ord_102","createdAt":"2026-11-27T10:02:00Z","status":"PAID"},
    {"id":"ord_101","createdAt":"2026-11-27T10:01:00Z","status":"PAID"}
  ],
  "pageInfo": {
    "pageSize": 2,
    "hasMore": false,
    "nextCursor": null
  }
}
~~~

Lưu ý: trong ví dụ, **cur_v1_demoA** và **cur_v1_demoB** không phải token thật. Chúng minh họa **mối quan hệ request–response**, không mô tả format nội bộ. Client không được tự tạo token tiếp theo từ tên các đơn hoặc số trang.

### 19.4. Những cam kết còn cần ghi trong tài liệu

- Cursor được dùng cho **cùng tenant và truy vấn** hay có thể chia sẻ?
- **sort=createdAt:desc** có ngầm thêm **id DESC** không?
- Khi pageSize đổi, token còn hợp lệ không?
- Cursor tồn tại bao lâu; client có biết expiresAt không?
- Mức consistency là live keyset hay snapshot?
- Khi token hết hạn/scope sai, status và code gì?
- Có hỗ trợ prevCursor hoặc chỉ nextCursor?
- Có bảo đảm totalCount chính xác tại mọi trang không?
- Khi dữ liệu thay đổi hoặc quyền bị thu hồi, hành vi ra sao?

Đừng chỉ ghi một câu “cursor là token dùng cho trang tiếp theo” rồi để các câu hỏi trên thành hành vi không xác định.

## 20. OpenAPI 3.1 mô tả cursor như dữ liệu opaque

Ví dụ đặc tả rút gọn:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Collection API
  version: 1.0.0
paths:
  /v1/orders:
    get:
      summary: Liệt kê đơn hàng theo cursor
      description: >
        Cursor là opaque token. Client không được tự phân tích,
        sửa đổi hoặc dùng với bộ lọc/sắp xếp khác. Cursor có
        thời hạn hiệu lực và quyền được kiểm tra ở mỗi request.
        Sắp xếp mặc định createdAt DESC, id DESC.
        Đây là keyset live pagination, không cam kết snapshot.
      parameters:
        - in: query
          name: status
          schema:
            type: string
            enum: [PAID, CANCELLED, PENDING]
          description: Giá trị phải giữ nguyên giữa các trang.
        - in: query
          name: sort
          schema:
            type: string
            enum: ['createdAt:desc']
            default: 'createdAt:desc'
          description: Server dùng id DESC làm tie-breaker.
        - in: query
          name: pageSize
          schema:
            type: integer
            minimum: 1
            maximum: 200
            default: 50
          description: >
            Kích thước trang có thể thay đổi giữa các lần gọi
            trong phạm vi 1-200 theo chính sách API ví dụ.
        - in: query
          name: cursor
          schema:
            type: string
            minLength: 1
            maxLength: 2048
          description: >
            Opaque token do server cấp. Không tự decode hay chỉnh sửa;
            chỉ dùng để tiếp tục cùng truy vấn và cùng phạm vi quyền.
      responses:
        '200':
          description: Một trang dữ liệu.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderPage'
        '400':
          description: Cursor hoặc tham số truy vấn không hợp lệ.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '403':
          description: Không đủ quyền đọc tập dữ liệu.
        '410':
          description: Cursor đã hết thời hạn theo chính sách ví dụ.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '429':
          description: Vượt hạn mức request.
        '503':
          description: Dịch vụ tạm thời không sẵn sàng.
components:
  schemas:
    OrderPage:
      type: object
      required: [items, pageInfo]
      properties:
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderSummary'
        pageInfo:
          $ref: '#/components/schemas/PageInfo'
    OrderSummary:
      type: object
      required: [id, createdAt, status]
      properties:
        id:
          type: string
        createdAt:
          type: string
          format: date-time
        status:
          type: string
    PageInfo:
      type: object
      required: [pageSize, hasMore, nextCursor]
      properties:
        pageSize:
          type: integer
          minimum: 1
          maximum: 200
        hasMore:
          type: boolean
        nextCursor:
          type: [string, 'null']
          description: >
            Opaque token để lấy trang kế tiếp; null khi không còn
            hàng theo truy vấn vừa thực hiện.
    Problem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
        requestId:
          type: string
        action:
          type: string
~~~

### 20.1. OpenAPI có thể công bố điều gì?

- Tham số query **cursor**, pageSize, status, sort và giới hạn.
- Schema của **items/pageInfo/nextCursor**.
- Status/error schema khi cursor sai/hết hạn.
- Mô tả “opaque” và phạm vi filter/sort/tenant.
- Giới hạn độ dài token để bảo vệ parser và hạ tầng.

### 20.2. OpenAPI không tự chứng minh điều gì?

- Predicate keyset đúng với ORDER BY.
- Token có MAC/AEAD an toàn và quản lý key đúng.
- Quyền/tenant được kiểm tra lại mỗi request.
- Snapshot thực sự được giữ nếu đã hứa.
- Không lộ token/PII trong log, cache, URL.
- Backend không bỏ sót khi sort key trùng.
- Client cũ xử lý được cursor version mới.

Những điều này cần implementation, test, đo tải và kiểm tra bảo mật.

## 21. Thực hành với curl và kiểm tra request nối trang

Địa chỉ **api.example.test** là ví dụ; thay bằng endpoint staging hoặc lab được phép sử dụng. Không gọi trực tiếp vào dịch vụ sản xuất với token thật chỉ để thử log.

### 21.1. Trang đầu

~~~bash
curl -i --get 'https://api.example.test/v1/orders' \
  --data-urlencode 'status=PAID' \
  --data-urlencode 'sort=createdAt:desc' \
  --data-urlencode 'pageSize=50' \
  -H 'Accept: application/json'
~~~

Nếu endpoint cần Authorization, hãy dùng cơ chế cung cấp token an toàn của môi trường; không in hoặc commit token trong tài liệu/debug log.

### 21.2. Trang sau với cursor server trả về

~~~bash
curl -i --get 'https://api.example.test/v1/orders' \
  --data-urlencode 'status=PAID' \
  --data-urlencode 'sort=createdAt:desc' \
  --data-urlencode 'pageSize=50' \
  --data-urlencode 'cursor=cur_v1_R4d7qM2xopaque' \
  -H 'Accept: application/json'
~~~

**--data-urlencode** giúp mã hóa cursor an toàn trong query parameter, thay vì nối chuỗi token tùy ý có ký tự đặc biệt.

### 21.3. Khi debug, đừng cố “giải mã token”

Dùng **curl -i** để xem status, Content-Type và body. Dùng **curl -v** khi cần đối chiếu request target/headers, nhưng nhớ rằng URL chứa cursor và Authorization có thể xuất hiện trong trace. Hãy **che cursor và secret** trước khi chia sẻ log.

Nếu response báo **INVALID_CURSOR**, kiểm tra các khả năng:

1. Client có dùng nguyên token không, hay bị URL decode hai lần/cắt chuỗi?
2. Có đổi status/customerId/sort/pageSize trái policy không?
3. Token đã hết TTL chưa?
4. Client có đổi tenant hoặc người dùng không?
5. Có backend version/region không hiểu token cũ không?
6. Có copy nhầm token từ endpoint khác không?
7. Có gateway/proxy giới hạn URL length hoặc biến đổi query không?

Trả lời bằng **HTTP status, error code, requestId và log đã bảo vệ**, không đưa decoded payload raw vào ticket công khai.

## 22. Bảo mật: cursor trong URL, log, browser và cache

Cursor thường đi qua **query string**, nên có thể xuất hiện ở nhiều nơi:

~~~text
Client -> Browser history -> Reverse proxy access logs
       -> API gateway -> Application logs -> Tracing
       -> Monitoring / APM -> Screenshot / support ticket
~~~

Nếu cursor chứa ID, filter nhạy cảm hoặc một snapshot key, đó có thể là thông tin cần bảo vệ. Kể cả token opaque ngẫu nhiên, nó vẫn có thể là **định danh có giá trị vận hành**, không nên phát tán tùy tiện.

### 22.1. Không coi query string là nơi chứa credential

Không biến cursor thành bearer token cấp quyền truy cập. Nếu URL bị lộ, token không được đủ để đọc dữ liệu ngoài quyền caller. Dùng HTTPS và kiểm tra auth/authorization mỗi request.

### 22.2. Logging theo nguyên tắc tối thiểu

**Không log full URL/query** của mọi request nếu nó chứa cursor và bộ lọc có khả năng nhạy cảm. Ghi route template, status, page size hiệu lực, query type, hash hoặc ID chẩn đoán được phép thay vì token raw.

Ví dụ log an toàn ở mức minh họa:

~~~json
{
  "event": "orders_page_read",
  "route": "GET /v1/orders",
  "status": 200,
  "pageSize": 50,
  "hasMore": true,
  "cursorPresent": true,
  "cursorValidation": "VALID",
  "durationMs": 24,
  "requestId": "req_page_42"
}
~~~

Không đưa **token raw**, **externalOrderId** hoặc **customerId** vào metric label có cardinality cao. Nếu cần liên kết nhiều requests của một chuỗi trang, cân nhắc một identifier nội bộ được quản lý quyền thay vì lạm dụng toàn bộ cursor.

### 22.3. Cache và phân quyền

Response chứa dữ liệu theo user/tenant cần chính sách cache phù hợp:

~~~http
Cache-Control: private, no-store
~~~

Đây là **lựa chọn bảo thủ** cho dữ liệu nhạy cảm trong ví dụ, không phải quy tắc bắt buộc cho mọi collection. Nếu API dùng shared cache, cache key phải phản ánh filter, quyền, cursor và các yếu tố cần thiết, tránh trả trang của user A cho user B.

**Không tự cache một trang private chỉ dựa vào URL có cursor** rồi bỏ qua Authorization.

### 22.4. Chống dò cursor và token giả mạo

- Token stateful phải có entropy đủ mạnh và lưu/tra an toàn.
- Token stateless phải được xác thực bằng MAC/chữ ký; dùng AEAD khi cần bí mật.
- Giới hạn tốc độ thử token sai; giám sát lỗi bất thường.
- Không tiết lộ “token này thuộc tenant X” cho caller không có quyền.
- Không cho parser token vô hạn kích thước gây CPU/RAM DoS.
- Không coi cursor là CSRF token, session token, API key hoặc khóa idempotency.

### 22.5. Cursor không phải Idempotency-Key

**GET** theo semantics HTTP là phương thức safe và idempotent: client có thể gửi lại cùng yêu cầu đọc mà không chủ đích tạo side effect nghiệp vụ. Tuy nhiên, **gửi lại cùng cursor của live collection ở hai thời điểm khác nhau không bảo đảm hai response có cùng items** nếu dữ liệu, filter membership hoặc quyền truy cập đã đổi. Tính idempotent của phương thức và khả năng đọc lại một snapshot giống hệt nhau là hai thuộc tính khác nhau.

**Idempotency-Key** thường là header được một API ghi hỗ trợ để liên kết các attempt của cùng một ý định tạo/sửa dữ liệu. Cursor không nhận diện ý định ghi, không bảo vệ POST khỏi tạo trùng và không thay thế khóa nghiệp vụ. Ngược lại, Idempotency-Key không chỉ ra ranh giới trang hay bảo đảm thứ tự kết quả GET. Không tráo đổi hai token chỉ vì cả hai đều là chuỗi opaque.

## 23. Hiệu năng: index, seek, token size và số lần gọi

Keyset pagination thường có lợi ở offset sâu, nhưng không tự động nhanh nếu query không có index phù hợp.

### 23.1. Index tương thích filter và sort

Với query:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (
    created_at < :after_created_at
    OR (created_at = :after_created_at AND id < :after_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
~~~

Một index ứng viên trong database hỗ trợ thứ tự này:

~~~sql
CREATE INDEX idx_orders_tenant_status_created_id
ON orders (
  tenant_id,
  status,
  created_at DESC,
  id DESC
);
~~~

Không phải index này luôn tối ưu: selectivity, phân bố tenant/status, projection, điều kiện phụ, query planner và cách lưu trữ đều ảnh hưởng. Đo bằng **EXPLAIN/ANALYZE trên dữ liệu và tải đại diện**, không mặc định “có index là xong”.

### 23.2. Tải và pageSize

Nếu một client đọc 1 triệu đơn với pageSize 50, cần tối đa khoảng **20.000 requests** để duyệt hết nếu không có thay đổi/sự cố. Với pageSize 200, khoảng **5.000 requests**, nhưng mỗi response lớn hơn và có thể tốn nhiều bộ nhớ hoặc mạng hơn.

Cần cân bằng:

- Số round-trip.
- Thời gian query p95/p99.
- Kích thước JSON/body.
- Chi phí xác thực và kiểm tra quyền mỗi trang.
- Độ lớn metadata token và cache state.
- Giới hạn rate và concurrency theo tenant.
- Deadline toàn chuỗi và khả năng phục hồi nếu cursor hết hạn.

Với export hàng triệu bản ghi, một **async export job** trả **202 Accepted** rồi tải một artifact có thể phù hợp hơn hàng chục nghìn GET trang. Trên một hệ thống khác, streaming hoặc batch nhỏ có thể đáp ứng tốt hơn. Chọn theo nhu cầu tích hợp.

### 23.3. Stateless token có chi phí URL length

Một token chứa toàn bộ bộ lọc, mốc sort, snapshot và quyền có thể dài. Hệ thống proxy/browser có giới hạn URL thực tế khác nhau; đừng dựa vào một ngưỡng cố định áp dụng cho mọi môi trường. Có thể dùng:

- Chỉ lưu hash của canonical query thay vì toàn bộ query khi có thể khôi phục và kiểm tra đúng.
- Server-side state để token ngắn.
- Giới hạn độ dài token và số filter.
- Endpoint POST tạo “search session” khi truy vấn quá phức tạp, rồi GET resource kết quả theo hợp đồng, nếu thực sự cần.

Nhưng POST search chỉ vì “URL quá dài” cũng cần cân nhắc cache semantics, idempotency và an toàn của truy vấn. Không dùng POST một cách tùy tiện mà không tài liệu hóa.

## 24. Multi-region, replica và index thay đổi

Một cursor có thể hợp lệ về chữ ký nhưng không còn phù hợp với backend thực tế.

### 24.1. Đọc qua replica với replication lag

Trang đầu đọc từ replica A đã thấy đơn mới, trang sau chuyển sang replica B chậm hơn. Nếu B chưa có đủ dữ liệu hoặc trạng thái filter đã thay đổi, chuỗi trang có thể không ổn định.

Giải pháp tùy hệ thống:

- Ràng buộc session vào một vùng/replica theo policy khi cần.
- Dùng consistency token hoặc read watermark được backend hỗ trợ.
- Chọn một snapshot/point-in-time view nếu yêu cầu mạnh.
- Công bố rằng danh sách là live eventually consistent và không hứa snapshot.

Không thể chỉ thêm **regionId** vào cursor rồi xem lag đã được xử lý.

### 24.2. Phân trang trên nhiều shard

Với dữ liệu phân mảnh, một trang có thể là kết quả **merge các stream đã sort**. Cursor có thể cần:

- Một mốc toàn cục với thứ tự so sánh được giữa shard.
- Hoặc nhiều per-shard positions/state để không bỏ sót.
- Quy tắc tie-breaker duy nhất trên toàn tập.
- Thông tin routing/version dữ liệu để xử lý shard migration.
- Chính sách khi một shard lỗi hoặc kết quả không đầy đủ.

Nếu không thể đọc đồng nhất tất cả shard, API phải quyết định **fail request, trả trạng thái partial, hay tiếp tục theo một model eventual consistency đã công bố**. Không tự trả hasMore=false khi một shard tạm không trả dữ liệu.

### 24.3. Reindex và schema migration

Đổi collation, datatype, thứ tự sort hoặc thuật toán sinh ID có thể làm mốc cursor cũ sai nghĩa. Hợp đồng nên có **cursor version** và chiến lược hỗ trợ token cũ trong TTL, hoặc trả lỗi **CURSOR_UNSUPPORTED_VERSION/CURSOR_EXPIRED** rõ ràng để client bắt đầu lại.

## 25. Versioning cursor mà không buộc client hiểu version

Một token có thể có phiên bản nội bộ để server biết cách verify/decode:

~~~text
cur1.<opaque>
cur2.<opaque>
~~~

Đây chỉ là ví dụ biểu diễn. Client vẫn phải coi toàn bộ token là opaque, không dùng **cur1/cur2** để quyết định query.

### 25.1. Thay đổi nào làm cursor cũ nguy hiểm?

- Đổi **sort/tie-breaker**.
- Đổi semantics của một filter, ví dụ status=PAID.
- Chuyển từ live keyset sang snapshot mà không tương thích.
- Đổi kiểu/độ chính xác timestamp của afterKey.
- Đổi tenant/routing/shard scope.
- Dừng hỗ trợ key xác thực cũ ngay lập tức.
- Đổi TTL hoặc chính sách authorization mà client không được thông báo.
- Đổi encoding gây lỗi parse ở phiên bản cũ.

### 25.2. Nâng cấp an toàn

1. Bổ sung decoder cho version mới.
2. Nếu phù hợp, giữ decoder version cũ trong TTL tối đa của các token còn hiệu lực.
3. Đảm bảo semantics được giữ đúng; không “decode được” mà đọc sai thứ tự.
4. Thử với token phát trước deploy.
5. Quản lý key rotation có thời gian overlap hợp lý và chính sách thu hồi an toàn.
6. Công bố chính sách hết hạn; client luôn có nhánh restart query.
7. Đo lỗi CURSOR_EXPIRED/INVALID_CURSOR theo route/version mà không log token raw.

**Cursor format version nội bộ** khác với **API version**. Có thể nâng cấp thuật toán token mà không đổi API v1 nếu hành vi hợp đồng không đổi.

## 26. Phân trang ngược, totalCount và Link header: đừng mở rộng cam kết vô tình

### 26.1. totalCount có thể đắt hoặc không ổn định

Một response có thể thêm:

~~~json
{
  "items": [],
  "totalCount": 125000,
  "pageInfo": {
    "hasMore": false,
    "nextCursor": null
  }
}
~~~

Nhưng cần nói rõ **totalCount là số chính xác hay ước lượng, tại thời điểm nào, có theo cùng filter/quyền không**. Với danh sách live, totalCount có thể thay giữa các trang và gây hiểu nhầm “đã đọc đủ tất cả”.

Nếu không có nhu cầu thực tế, không bắt buộc phải có totalCount. Cursor-based API thường chỉ cần nextCursor/hasMore.

### 26.2. Link header là lựa chọn bổ sung

HTTP có cơ chế liên kết qua **Link** (RFC 8288). Một API có thể cung cấp:

~~~http
Link: </v1/orders?status=PAID&pageSize=50&cursor=cur_v1_demoA>; rel="next"
~~~

Nếu sử dụng Link header:

- Phải percent-encode query đúng và giữ nguyên scope.
- Không vô tình để link chứa token nhạy cảm vào môi trường log/cache không phù hợp.
- Client có thể dùng link như URI điều hướng, nhưng vẫn phải chứng thực theo policy.
- Không bắt buộc mọi API cursor phải dùng Link; JSON pageInfo thường đủ nếu đã công bố.

### 26.3. ETag và caching của page

ETag của một **trang** không giống cursor của **vị trí tiếp theo**. ETag có thể dùng validation cache cho biểu diễn trang tại một thời điểm, nhưng **không thay thế afterKey, query scope hay snapshot**. Đừng dùng ETag như cursor nếu không có hợp đồng riêng và bảo vệ tương ứng.

## 27. Ma trận kiểm thử cursor và phạm vi hiệu lực

Một bộ test tốt phải xác minh **thứ tự, tính toàn vẹn, quyền truy cập, lifecycle và hiệu năng**, không chỉ assert “response có nextCursor”.

| # | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | GET trang đầu với query hợp lệ | 200, items đúng filter/sort, pageInfo đúng schema |
| 2 | Dùng nguyên nextCursor với cùng query | Trả trang kế tiếp đúng ranh giới |
| 3 | Trang cuối không còn hàng | hasMore=false; nextCursor=null hoặc không có theo contract |
| 4 | Có đúng pageSize hàng trong dataset | Không báo hasMore=true chỉ vì đủ pageSize |
| 5 | Backend đọc pageSize+1 | Cursor neo ở hàng **cuối được trả**, không ở hàng đọc dư |
| 6 | Nhiều hàng trùng createdAt | Không bỏ sót nhờ tie-breaker id |
| 7 | Hai trang với sort đổi chiều | Reject scope mismatch hoặc hành vi được công bố |
| 8 | Đổi status=PAID sang CANCELLED | Reject, không dùng mốc của tập khác |
| 9 | Đổi customerId | Reject hoặc không tiết lộ dữ liệu |
| 10 | Đổi thứ tự query params nhưng cùng nghĩa | Canonicalization xử lý nhất quán |
| 11 | Duplicate query param khác giá trị | Chính sách reject/parse rõ, không mơ hồ |
| 12 | Đổi pageSize trong giới hạn | Theo policy bind/allow đúng, không bỏ sót |
| 13 | pageSize âm, 0 hoặc quá max | Lỗi input đúng contract |
| 14 | Gửi token đã bị thay một ký tự | Không verify được; không dùng afterKey giả mạo |
| 15 | Gửi Base64 rác hoặc cấu trúc dài bất thường | Trả lỗi an toàn, không 500/DoS |
| 16 | Sửa tenantScope trong payload chưa ký | Bị chặn bởi MAC/lookup + authorization |
| 17 | Dùng token tenant A dưới tenant B | Không trả dữ liệu A |
| 18 | User bị thu hồi quyền sau trang đầu | Trang sau áp quyền hiện tại |
| 19 | Cursor hết TTL | Mã CURSOR_EXPIRED hoặc tương đương, hướng dẫn restart |
| 20 | Stateful token bị xóa khỏi store | Lỗi theo contract, không throw stack |
| 21 | Rotate key trong TTL | Token cũ xử lý theo overlap policy hoặc revocation đã công bố |
| 22 | Gửi cursor của endpoint khác | Từ chối scope mismatch |
| 23 | Dùng cursor version cũ sau deploy | Hỗ trợ trong TTL hoặc lỗi version rõ |
| 24 | Thêm một hàng mới hơn mốc | Không tự lặp hàng cũ ở trang sau theo keyset |
| 25 | Xóa một hàng chưa đọc | Không rơi vào vòng lặp; contract live consistency đúng |
| 26 | Hàng đổi filter status giữa hai trang | Không hứa snapshot; behavior theo policy |
| 27 | Hàng đổi updatedAt làm thay sort | Test nhận biết rủi ro nếu không có snapshot |
| 28 | Đọc cùng token hai lần | Hành vi repeatability theo consistency policy, không ngầm chính xác như snapshot |
| 29 | Cursor có filter Unicode/percent encoding | Canonicalization bảo toàn nghĩa, không double decode |
| 30 | Tên ID có chữ hoa/số 0 đầu | Không tự đổi case/ép number |
| 31 | Sort có NULL | Predicate và ORDER BY thống nhất null order |
| 32 | Sort theo collation khác | Phạm vi/version ngăn đọc sai |
| 33 | Replica chậm hoặc chuyển vùng | Duy trì guarantee đã công bố hoặc báo lỗi rõ |
| 34 | Shard bị timeout khi merge | Không lặng lẽ báo hết danh sách |
| 35 | GET 429 trong lúc duyệt | Client backoff, dùng lại token theo policy |
| 36 | Proxy trả 502 HTML | Client fallback dựa status/content type, không coi là trang trống |
| 37 | Token nằm trong query/access log | Log redaction/allowlist hoạt động |
| 38 | Token quá dài trong URL | Giới hạn được xử lý an toàn, không crash |
| 39 | Cache dùng chung có user/tenant khác | Không trả dữ liệu cross-tenant |
| 40 | 1000 client đồng thời trên tập lớn | Đo latency, index, memory, state store và quota |
| 41 | Cursor random stateful có entropy yếu | Kiểm thử thiết kế chống đoán/duyệt token |
| 42 | API có prevCursor | Direction/anchor đảo đúng, không đổi sort ngầm |
| 43 | Snapshot hết hạn giữa chừng | Lỗi rõ; không âm thầm chuyển sang live query |
| 44 | High-watermark có backfill timestamp cũ | Test chứng minh watermark không đủ làm snapshot nghiêm ngặt |
| 45 | Error body của token tenant khác | Không tiết lộ tenant, filter, lastKey hay secret |
| 46 | Client gửi cursor và filter khác nhưng server bỏ qua filter | Hành vi phải đúng chính sách A/B, không âm thầm sai |
| 47 | Không có items ở trang đầu | items=[], hasMore=false, nextCursor=null theo contract |
| 48 | Client dùng ký tự đặc biệt trong cursor | URL-encode/parse không làm đổi token |

### 27.1. Thuộc tính quan trọng để kiểm thử trên dữ liệu bất biến

Với một dataset cố định, bộ lọc cố định và thứ tự toàn phần, có thể kiểm thử:

~~~text
orderedExpected = queryAllMatchingRowsSorted()
seen = []

cursor = null
repeat:
    page = getPage(query, cursor)
    assert page.items are sorted
    assert page.items.length <= pageSize
    append seen with page.items
    if page.pageInfo.hasMore == false:
        break
    assert page.pageInfo.nextCursor is not null
    cursor = page.pageInfo.nextCursor

assert seen == orderedExpected
assert all IDs in seen are unique
~~~

Đây là **pseudocode test** cho **dataset bất biến và khả năng truy cập không thay đổi**. Không dùng assertion “seen luôn bằng snapshot ban đầu” cho live dataset có update/delete nếu API không hứa snapshot.

### 27.2. Property-based và fault injection

Hãy sinh nhiều dữ liệu trùng timestamp, chuỗi ID có thứ tự khác nhau, bộ lọc chồng nhau, pageSize ở biên, token hỏng và thay đổi quyền. Kết hợp fault injection khi:

- Cache stateful cursor bị evict.
- Backend đọc từ replica khác.
- Request bị timeout giữa truy vấn.
- Token key rotation giữa hai trang.
- Index được rebuild.
- Client retry cùng cursor sau 429/503.

Theo dõi cả **data correctness**, **response status**, **không lộ dữ liệu** và **khả năng phục hồi**.

## 28. Bài tập tình huống: đơn hàng “biến mất” giữa hai trang

**Bối cảnh:** Một ứng dụng đối tác duyệt danh sách đơn **status=PAID**, sắp **createdAt DESC**, pageSize=3. Server dùng cursor là chuỗi Base64 của **createdAt** và **lastId**, không ký hoặc kiểm tra scope. Client thấy một đơn không xuất hiện ở các trang đã đọc.

Các sự kiện:

1. Trang đầu trả **ord_106, ord_105, ord_104**.
2. Trước trang 2, **ord_103** đổi từ **CANCELLED** sang **PAID**; createdAt của ord_103 nằm trước mốc ord_104.
3. Một request khác chèn **ord_107** ở đầu danh sách.
4. Client tự giải mã cursor, sửa lastId thành ord_102 để “đi nhanh”.
5. Một người dùng tenant B vô tình dùng cursor của tenant A trong yêu cầu của họ.
6. Sau deploy, backend đổi sort sang **updatedAt DESC** nhưng vẫn nhận token cũ.

### 28.1. Hãy xác định nguyên nhân theo từng lớp

| Sự kiện | Nguy cơ | Cách xử lý |
| --- | --- | --- |
| ord_103 chuyển trạng thái vào filter | Live dataset thay đổi; có thể xuất hiện dù không thuộc tập đầu | Công bố consistency; snapshot nếu cần |
| ord_107 được chèn ở đầu | Offset dễ lặp; keyset có thể bỏ qua hàng mới khi đã đi qua đầu | Tránh hứa snapshot không có |
| Client sửa lastId | Bỏ sót hàng theo ý client, token giả mạo | Opaque + bảo vệ integrity |
| Token tenant A dùng ở tenant B | Nguy cơ cross-tenant nếu scope/auth sai | Bind scope và recheck authorization |
| Đổi sort sau deploy | AfterKey không còn cùng semantics | Versioning/token invalidation an toàn |

**Không phải tất cả sai lệch đều do một bug duy nhất.** Cần phân biệt **tập dữ liệu thay đổi hợp lệ**, **token bị sửa trái contract**, **lỗ hổng bảo mật** và **breaking change của sort semantics**.

### 28.2. Một hợp đồng sửa đổi phù hợp

Nhóm quyết định:

- JSON response dùng **items/pageInfo.hasMore/nextCursor**.
- Thứ tự thực là **createdAt DESC, id DESC**.
- Filter/status/sort được bind theo canonical query fingerprint.
- Tenant và authorization được kiểm tra ở mỗi trang; token có integrity.
- Cursor có TTL 15 phút (con số ví dụ).
- Khi scope sai/hết hạn, trả Problem Details với mã và hướng dẫn restart.
- Dataset là **live keyset**, không cam kết snapshot; nghiệp vụ export cần job/snapshot riêng.
- Deploy hỗ trợ cursor format cũ trong TTL nếu tương thích; nếu không, từ chối rõ.
- Client gửi lại token nguyên trạng và không tự tăng page number hay giải mã.

### 28.3. Câu hỏi tự đánh giá

1. Vì sao **Base64-encode** không bảo vệ cursor khỏi sửa?
2. Vì sao thêm **id** làm tie-breaker giúp tránh bỏ sót khi nhiều đơn cùng createdAt?
3. Vì sao cursor tạo từ status=PAID không nên tự động dùng được cho status=CANCELLED?
4. HMAC có che nội dung payload khỏi người giữ token không?
5. Nếu đã ký cursor thì có thể bỏ kiểm tra authorization không?
6. Vì sao keyset live không luôn trả cùng một tập khi có update status?
7. Khi nào high-watermark không đủ bảo đảm snapshot?
8. Nếu pageSize+1 đọc thêm một hàng, cursor nên neo ở hàng nào?
9. Client nên làm gì khi nhận CURSOR_EXPIRED?
10. Vì sao backend đổi sort qua deploy cần xét cursor version và thời hạn token?

**Gợi ý:** (1) Encoding không phải MAC/mã hóa. (2) Khóa kép tạo thứ tự toàn phần. (3) Mốc thuộc một truy vấn khác. (4) Không. (5) Không. (6) Membership có thể đổi. (7) Có backfill/update/delete hoặc dữ liệu mutable. (8) Hàng cuối đã **trả**, không phải hàng lookahead. (9) Bắt đầu lại query theo hướng dẫn. (10) AfterKey cũ có thể sai semantics và bỏ sót/lặp.

## 29. Checklist thiết kế và review cursor

1. **Opaque contract:** client có được yêu cầu coi cursor là chuỗi nguyên vẹn và không giải mã/sửa không?
2. **Thứ tự toàn phần:** sort có tie-breaker duy nhất, thứ tự null/collation rõ không?
3. **Predicate:** afterKey được so sánh đúng theo mọi cột và chiều ORDER BY?
4. **Last returned row:** nextCursor neo ở hàng cuối trả, không phải hàng đọc dư?
5. **Page semantics:** hasMore/pageSize/nextCursor có được xác định nhất quán?
6. **Filter scope:** cursor gắn với status, customerId, time range và filter khác đúng không?
7. **Query canonicalization:** duplicate params, default, timezone, ID case và phần tử lặp được xử lý rõ?
8. **Sort scope:** đổi sort làm cursor bị từ chối hoặc xử lý đúng contract?
9. **Page size:** có bind hay cho đổi, và có giới hạn rõ?
10. **Tenant/auth:** lấy quyền từ context tin cậy, kiểm tra mỗi trang, không coi cursor là credential?
11. **Privacy:** payload chứa ID/filter nhạy cảm có bị lộ nếu chỉ Base64/sign không?
12. **Integrity:** token có MAC/AEAD hoặc stateful random ID đủ mạnh, version và key rotation?
13. **TTL:** hết hạn, thu hồi, state eviction, snapshot retention và restart policy được công bố?
14. **Consistency:** live keyset, high-watermark hay snapshot thật; có bảo đảm nào được chứng minh?
15. **Mutability:** sort key, filter membership và quyền thay đổi có thể làm hàng xuất hiện/lệch ra sao?
16. **Multi-region/shard:** replication lag, per-shard positions, reindex và failover có được xét?
17. **Error contract:** invalid/scope mismatch/expired/auth/backend error có code an toàn và hành động rõ?
18. **Logging:** token raw có bị lộ trong query, browser history, proxy log hoặc trace không?
19. **Caching:** private dữ liệu có bị shared cache đưa cho caller khác không?
20. **Performance:** index, LIMIT + 1, page size, p95/p99, state store và request budget đã được đo?
21. **Compatibility:** SDK có xử lý null nextCursor, cursor version mới, lỗi hết hạn và enum/error code mới?
22. **Testing:** có test sort ties, insert/update/delete, concurrent writes, key rotation, tenant swap và snapshot expiry?
23. **Export requirements:** nếu cần liệt kê chính xác toàn bộ dữ liệu, đã chọn snapshot/export job thay cho live paging khi cần?
24. **Documentation:** ví dụ request/response và semantics qua nhiều trang đủ để client tích hợp không đoán mò?

## 30. Ghi nhớ

- **Opaque cursor** là một **token để nối trang mà client không được diễn giải**, không phải một số trang hoặc offset mà client tự tính.
- **Opaque không tự bảo đảm bí mật hay chống giả mạo**. Base64 chỉ là encoding; HMAC bảo vệ toàn vẹn nhưng không giấu payload; AEAD hoặc stateful token giúp giữ bí mật khi cần.
- **Một cursor chỉ có nghĩa trong phạm vi đã tạo ra nó**: collection, filter, sort, tenant/quyền, page-size policy, version, snapshot/watermark và thời hạn.
- **Sort phải có thứ tự toàn phần**. Với createdAt DESC, thêm tie-breaker ID và dùng predicate keyset khớp ORDER BY.
- **Dùng pageSize + 1** để xác định hasMore khi phù hợp, nhưng neo nextCursor ở **hàng cuối đã trả**.
- **Keyset live không phải snapshot**. Insert/delete/update và đổi quyền có thể làm tập kết quả thay đổi; muốn cam kết chính xác tập ban đầu, cần snapshot hoặc một cơ chế dữ liệu bất biến phù hợp.
- **Quyền luôn được kiểm tra ở mỗi request**; một token hợp lệ không cấp quyền truy cập tenant khác.
- **Cursor cần chính sách hết hạn và phục hồi**. Lỗi INVALID_CURSOR, CURSOR_EXPIRED hay scope mismatch phải có HTTP response ổn định và hướng dẫn client bắt đầu lại, không làm lộ payload nội bộ.
- **Hiệu năng và tương thích phụ thuộc backend**: index, số request, state TTL, replica/shard, key rotation và migration có thể quyết định chất lượng hệ thống.
- Cursor là **một phần của hợp đồng API**, không phải mẹo implementation bị giấu khỏi thiết kế request-response, bảo mật và test.

**Tài liệu tham khảo:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986), [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288), [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457), [RFC 4648 — Base Encodings](https://www.rfc-editor.org/rfc/rfc4648), [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0). Không có một định dạng opaque cursor bắt buộc chung cho mọi API: thuật toán, bảo mật và phạm vi hiệu lực phải được thiết kế theo yêu cầu hệ thống.

Thiết kế cursor tốt giúp một chuỗi đọc danh sách **có thể tiếp tục đúng chỗ, đúng truy vấn và đúng quyền**, đồng thời giữ được khả năng xử lý khi dữ liệu thay đổi, token hết hạn hoặc hạ tầng được nâng cấp.
