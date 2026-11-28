# Kiểm thử phân trang khi dữ liệu thay đổi và cache khi quyền truy cập khác nhau

Một API danh sách đơn hàng hoạt động đúng trong bài kiểm thử đơn giản: gọi **GET /v1/orders?limit=20**, nhận 20 đơn và một cursor để lấy trang tiếp theo. Nhưng nếu một đơn mới được tạo, một đơn bị xóa hoặc trạng thái của một đơn thay đổi **giữa hai lần gọi**, client có thể **đọc trùng, bỏ sót hoặc thấy một thứ tự khó giải thích**. Cùng lúc đó, một CDN hoặc application cache có thể giúp GET nhanh hơn nhưng lại trả **danh sách của tenant A cho tenant B**, hoặc phục vụ dữ liệu cũ sau khi quyền truy cập của một user bị thu hồi.

Đây là hai nhóm lỗi khó phát hiện bằng cách kiểm tra schema hoặc mã **200 OK** đơn thuần. API vẫn trả JSON hợp lệ; lỗi nằm ở **hành vi quan sát được qua nhiều request**, **tính nhất quán** và **ranh giới phân quyền**.

Trong chương **Kiểm thử hợp đồng và đánh giá chất lượng thiết kế** thuộc module **INTEGRATION_API_FUNDAMENTALS**, bài học tiếp cận API như **hợp đồng giao tiếp giữa các hệ thống**: từ request–response, HTTP, query, metadata, mã lỗi tới bảo mật, độ tin cậy và hiệu năng. Mục tiêu là thiết kế bộ kiểm thử chứng minh API phân trang đúng theo mức nhất quán đã công bố, đồng thời cache chỉ tái sử dụng response khi **request mới có quyền nhận cùng representation**.

## 1. Hai lớp đúng đắn cần kiểm tra

Với endpoint danh sách, có hai câu hỏi tách biệt:

1. **Phân trang:** Sau nhiều request, những phần tử nào xuất hiện, theo thứ tự nào và có bản ghi nào bị bỏ sót hoặc lặp không?
2. **Cache và quyền:** Nếu một response được tái sử dụng, caller hiện tại có được phép nhận **tất cả các bản ghi và trường** trong response đó không, kể cả khi quyền đã thay đổi?

### 1.1. Bảng phân biệt mục tiêu

| Mục tiêu | Điều có thể được bảo đảm | Cách kiểm chứng |
| --- | --- | --- |
| **Thứ tự xác định** | Các phần tử được sắp theo khóa được công bố, có tie-breaker | Test nhiều phần tử có cùng giá trị sort |
| **Không lặp trong một lần duyệt** | Một ID không xuất hiện ở hai trang, theo mức nhất quán quy định | Thu thập ID qua tất cả trang và kiểm đếm |
| **Không bỏ sót dữ liệu snapshot** | Mọi bản ghi thuộc snapshot tại mốc bắt đầu được trả đúng một lần | So sánh với tập dữ liệu chuẩn của snapshot |
| **Hành vi khi dữ liệu sống thay đổi** | Thấy hoặc không thấy bản ghi mới theo chính sách | Chèn/sửa/xóa giữa trang 1 và trang 2 |
| **Cô lập tenant** | Tenant A không thấy dữ liệu tenant B | Gọi cùng URI từ hai credential/tenant |
| **Phân quyền ở cấp user/role** | Không thấy bản ghi/trường ngoài scope được cấp | Thử actor cùng tenant nhưng quyền khác |
| **Thu hồi quyền** | Quyền mới có hiệu lực theo thời hạn/hành vi đã công bố | Prime cache, thu hồi quyền, đọc lại |
| **Tính mới của cache** | Stale được dùng trong giới hạn đã công bố, không phá bất biến nghiệp vụ | Ghi dữ liệu mới, kiểm thử TTL/revalidation/invalidation |

**Không phải mọi API đều cam kết duyệt danh sách theo một snapshot cố định.** Nếu endpoint cung cấp **live pagination**, việc dữ liệu được thêm/xóa giữa các trang có thể dẫn tới một số khác biệt hợp lệ. Trước khi viết assertion “mọi bản ghi phải xuất hiện chính xác một lần”, phải xác định **hợp đồng thật sự hứa gì**.

### 1.2. Test theo từng request chưa đủ

~~~text
Test đơn lẻ:
GET /orders?limit=2 -> 200, data.length <= 2  [PASS]

Test hành vi xuyên nhiều request:
GET page 1
INSERT / UPDATE / DELETE trong nguồn dữ liệu
GET page 2 với cursor hoặc offset từ trang 1
Kiểm tra thứ tự, ID bị lặp/bỏ sót, quyền và metadata
~~~

Trường hợp thứ hai mới kiểm tra tác động của **dữ liệu thay đổi theo thời gian**. Cũng tương tự, để kiểm tra cache, phải có ít nhất hai request có **ngữ cảnh quyền khác nhau** và một response trước đó đã được lưu trong cache.

## 2. Định nghĩa API và dữ liệu thử cho bài học

Giả sử Order API có endpoint:

~~~http
GET /v1/orders?status=confirmed&limit=2&cursor=<opaque-cursor> HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Quy ước minh họa:

- Đơn hàng được xác định bằng **id**; server kiểm tra tenant và quyền từ thông tin xác thực đáng tin.
- Danh sách lọc theo **status**, sắp theo **created_at DESC, id DESC**.
- **limit** mặc định 25, tối đa 100; response có **data**, **next_cursor** và **has_more**.
- Caller chỉ thấy các order mà họ **được quyền đọc**. Trong cùng tenant, user thường có thể chỉ thấy đơn thuộc bộ phận mình, còn quản trị viên thấy tất cả.
- Một cursor chỉ dùng được với **cùng scope, filter, thứ tự và chính sách thời hạn** mà server công bố.
- Thông tin chi tiết về **live/snapshot consistency** sẽ được chọn minh bạch ở từng tình huống kiểm thử, không giả định mọi lần GET đều cùng snapshot.

### 2.1. Fixture cố định

| ID | created_at UTC | status | Tenant | Department | Có trong tập dữ liệu ban đầu? |
| --- | --- | --- | --- | --- | --- |
| **ord_104** | 2026-11-27T08:04:00Z | confirmed | org_sun | sales | Có |
| **ord_103** | 2026-11-27T08:03:00Z | confirmed | org_sun | finance | Có |
| **ord_102** | 2026-11-27T08:02:00Z | confirmed | org_sun | sales | Có |
| **ord_101** | 2026-11-27T08:01:00Z | confirmed | org_sun | finance | Có |
| **ord_201** | 2026-11-27T08:05:00Z | confirmed | org_moon | sales | Có |

Với một admin của **org_sun**, trang đầu theo thứ tự mới nhất là **ord_104, ord_103**; trang tiếp theo là **ord_102, ord_101**. Với một admin của **org_moon**, cùng path/query phải chỉ trả **ord_201**. Với user org_sun chỉ có quyền xem department sales, tập ban đầu là **ord_104, ord_102**.

**Đây là dữ liệu thử giả định**, không phải một tập dữ liệu thật. Tất cả token, ID, timestamp, quyền và URL trong bài đều phục vụ giảng dạy.

### 2.2. Response của trang đầu

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "data": [
    {"id": "ord_104", "created_at": "2026-11-27T08:04:00Z", "status": "confirmed"},
    {"id": "ord_103", "created_at": "2026-11-27T08:03:00Z", "status": "confirmed"}
  ],
  "meta": {
    "limit": 2,
    "has_more": true,
    "next_cursor": "opaque-next-cursor"
  }
}
~~~

**next_cursor** là token opaque do server cấp; client phải dùng nguyên dạng, không tự tăng giá trị, giải mã rồi sửa hoặc gắn cursor vào bộ lọc khác. **has_more** và **next_cursor** có thể là nguồn kiểm soát vòng duyệt theo hợp đồng; không suy rằng **data.length nhỏ hơn limit** luôn là trang cuối.

### 2.3. Điều kiện kiểm thử phải rõ

Trước mỗi test, ghi:

1. **Actor/tenant/quyền** đang dùng, gồm những role hoặc scope quan trọng.
2. **Trạng thái dữ liệu ban đầu** và mốc đồng bộ của database/replica.
3. **Kiểu phân trang**: offset, keyset/cursor, snapshot hay live.
4. **Thứ tự sort** và tie-breaker.
5. **Thao tác chen giữa**: insert/update/delete/thu hồi quyền tại thời điểm nào.
6. **Nguồn quan sát**: origin, cache, search index, read replica.
7. **Expected outcome** gắn với hợp đồng cụ thể, không gắn với giả định mơ hồ “dữ liệu phải đúng”.

## 3. Offset pagination có thể lặp và bỏ sót khi dữ liệu dịch chuyển

Offset pagination thường dùng:

~~~http
GET /v1/orders?status=confirmed&limit=2&offset=0 HTTP/1.1
~~~

và:

~~~http
GET /v1/orders?status=confirmed&limit=2&offset=2 HTTP/1.1
~~~

Ở trạng thái ban đầu, kết quả là:

~~~text
Thứ tự: [ord_104, ord_103, ord_102, ord_101]
Trang 1, offset=0: [ord_104, ord_103]
Trang 2, offset=2: [ord_102, ord_101]
~~~

### 3.1. Chèn bản ghi mới trước trang tiếp theo: lặp

Giữa hai lần GET, một order **ord_105** được tạo với created_at mới hơn:

~~~text
T0: Trang 1 -> [ord_104, ord_103]
T1: INSERT ord_105 (mới nhất)
    Danh sách lúc này: [ord_105, ord_104, ord_103, ord_102, ord_101]
T2: Trang 2, offset=2 -> [ord_103, ord_102]
~~~

**ord_103 bị lặp** vì offset đo theo **vị trí hiện tại** của danh sách, không giữ mốc của trang trước. Client có thể đọc trùng dù mỗi response riêng lẻ đều hợp lệ, có status 200 và đúng limit.

### 3.2. Xóa bản ghi trước trang tiếp theo: bỏ sót

Nếu giữa hai lần GET, **ord_104** bị xóa khỏi tập kết quả:

~~~text
T0: Trang 1 -> [ord_104, ord_103]
T1: DELETE ord_104
    Danh sách lúc này: [ord_103, ord_102, ord_101]
T2: Trang 2, offset=2 -> [ord_101]
~~~

**ord_102 bị bỏ sót** trong chuỗi duyệt. Điều tương tự có thể xảy ra khi một order bị chuyển **status=cancelled** khiến nó không còn phù hợp với filter, dù record không bị xóa vật lý.

### 3.3. Dấu hiệu và ý nghĩa đối với hợp đồng

**Offset không tự bảo đảm không lặp/không bỏ sót** khi tập dữ liệu thay đổi giữa các request. Một API có thể vẫn chọn offset cho các bảng ít thay đổi, trang nông hoặc giao diện không yêu cầu snapshot; nhưng phải công bố giới hạn và tránh cam kết sai.

Một test tốt không chỉ khẳng định “offset bị lỗi” rồi kết thúc: cần ghi **những thay đổi nào được chấp nhận**, liệu client có thể deduplicate theo ID và việc bỏ sót có thể làm sai quy trình đồng bộ hay không. Với đồng bộ tài chính, việc bỏ sót một order có thể không chấp nhận được; khi đó cần cơ chế snapshot, cursor có ngữ nghĩa mạnh hơn hoặc kênh change feed phù hợp.

## 4. Keyset/cursor pagination giảm một nhóm lỗi nhưng không giải quyết mọi thay đổi

**Keyset pagination** lấy trang tiếp theo bằng cách so sánh với khóa sắp xếp của phần tử cuối đã nhận, thay vì nhảy qua một số lượng vị trí như offset.

Với thứ tự:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

và cursor đại diện **(created_at='2026-11-27T08:03:00Z', id='ord_103')**, phần còn lại được truy vấn theo điều kiện:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND status = 'confirmed'
  AND (
    created_at < :cursor_created_at
    OR (
      created_at = :cursor_created_at
      AND id < :cursor_id
    )
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
~~~

Ví dụ này giả định **created_at** và **id** so sánh được theo cùng một quy tắc giữa các lần đọc. Đặt **LIMIT = limit + 1** có thể giúp phát hiện trang sau tồn tại, nhưng chỉ trả về tối đa **limit** phần tử theo contract và tạo next_cursor từ phần tử cuối **đã trả**. Query còn phải áp dụng quyền ở cấp bản ghi nếu có, không chỉ lọc tenant.

### 4.1. Thử chèn bản ghi mới trước cursor

~~~text
T0: Trang 1 -> [ord_104, ord_103]
    cursor -> (08:03, ord_103)
T1: INSERT ord_105 với created_at = 08:05
T2: Trang 2 theo keyset -> [ord_102, ord_101]
~~~

**ord_103 không lặp** vì trang tiếp theo chỉ đọc các bản ghi có khóa sắp xếp **nhỏ hơn cursor cuối**. **ord_105 không xuất hiện** trong lượt duyệt này vì nằm ở phía trước cursor; việc đó có thể là hành vi hợp lệ của **keyset live pagination**, nhưng client muốn đồng bộ dữ liệu mới phải có chiến lược lấy thay đổi tiếp theo.

### 4.2. Phải có tie-breaker ổn định

Nếu nhiều order có cùng created_at và truy vấn chỉ:

~~~sql
ORDER BY created_at DESC
~~~

thì thứ tự giữa các record có cùng thời gian **không được xác định đầy đủ**. Nếu cursor chỉ chứa timestamp, có thể bỏ sót bản ghi có cùng timestamp ở ranh giới trang.

Một keyset tốt thường dùng **(created_at, id)** với id duy nhất và thứ tự xác định, hoặc một khóa tăng có thứ tự rõ ràng. Chọn khóa so sánh phải phù hợp cả với kiểu dữ liệu và collation. Cũng cần xử lý **NULL trong sort key** theo quy tắc đã công bố; không áp điều kiện so sánh như trên cho cột nullable mà chưa định nghĩa thứ tự NULL.

### 4.3. Khi sort key hoặc filter bị thay đổi

Keyset không tự tạo snapshot. Giả sử ord_101 nằm sau cursor nhưng một cập nhật **created_at** làm nó chuyển lên trước cursor; nó có thể **bị bỏ sót**. Nếu một item đã được đọc lại chuyển xuống phía sau cursor, có thể **bị lặp**. Với sort theo **updated_at**, **priority**, **status** hoặc **score**, khả năng dịch chuyển cao hơn.

Vì vậy cần phân biệt:

- **Keyset với sort key bất biến:** ổn định hơn offset trước các thao tác insert/delete ở đầu danh sách.
- **Keyset với sort key có thể đổi:** vẫn có nguy cơ lặp/bỏ sót khi key di chuyển.
- **Keyset gắn snapshot:** có thể cam kết tập dữ liệu cố định nếu backend hỗ trợ cơ chế snapshot/read consistency đủ mạnh và giữ nó trong vòng đời cursor.

**Keyset tốt hơn offset ở một số đặc tính, không đồng nghĩa snapshot isolation.** Đây là điều bộ kiểm thử phải minh họa bằng các thao tác làm thay đổi giá trị sắp xếp.

## 5. Snapshot pagination và những bảo đảm có điều kiện

Khi nghiệp vụ yêu cầu duyệt đúng một tập dữ liệu **tại thời điểm xác định**, API có thể cung cấp **snapshot pagination**. Ý tưởng: trang 1 xác lập một mốc hoặc snapshot ID; các trang sau tiếp tục đọc **cùng tập dữ liệu logic** thay vì một danh sách liên tục thay đổi.

~~~http
GET /v1/orders?status=confirmed&limit=2&consistency=snapshot HTTP/1.1
Authorization: Bearer <access-token>
~~~

Response minh họa:

~~~json
{
  "data": [
    {"id": "ord_104", "status": "confirmed"},
    {"id": "ord_103", "status": "confirmed"}
  ],
  "meta": {
    "snapshot_id": "snap_900",
    "as_of": "2026-11-27T08:04:30Z",
    "has_more": true,
    "next_cursor": "opaque-snapshot-cursor"
  }
}
~~~

**snapshot_id**, **consistency=snapshot** và các trường trên chỉ là hợp đồng minh họa. API thực tế có thể giấu snapshot ID trong cursor, tạo export job hoặc dùng change-feed checkpoint. Không phải chỉ cần thêm một timestamp **as_of** vào response là database tự có khả năng đọc lại snapshot lịch sử.

### 5.1. Thế nào là snapshot có thể kiểm chứng?

Giả sử tại T0, tập thuộc quyền là:

~~~text
S0 = {ord_104, ord_103, ord_102, ord_101}
~~~

Sau trang 1, người khác thêm ord_105, xóa ord_102 và sửa status của ord_101. Nếu API **thật sự cam kết snapshot S0**, các trang sau vẫn phải biểu diễn **đúng trạng thái snapshot của các record trong S0**, kể cả khi nguồn live đã thay đổi, trừ ngoại lệ về quyền đã công bố.

Điều này có thể được hỗ trợ bằng MVCC snapshot được giữ hợp lệ, dữ liệu versioned/history, materialized result set hoặc một export snapshot. **Một transaction chỉ bao quanh từng request riêng lẻ không tự tạo snapshot xuyên qua nhiều request**; cũng không nên giữ transaction DB mở quá lâu mà không đánh giá chi phí tài nguyên.

### 5.2. Snapshot dữ liệu không phải giấy phép bỏ qua quyền hiện hành

Nếu user được quyền đọc ord_103 tại T0 nhưng quyền bị thu hồi tại T1, API có hai trách nhiệm phải điều hòa:

- **Tính nhất quán dữ liệu:** giữ tập và thứ tự của snapshot theo contract.
- **Bảo mật và thu hồi quyền:** không trả dữ liệu mà caller không còn được phép xem theo chính sách hiện hành.

Một mô hình an toàn là giữ snapshot cho **dữ liệu và thứ tự**, nhưng **kiểm tra quyền hiện hành mỗi lần truy cập trang**. Nếu có thay đổi quyền làm snapshot không thể tiếp tục toàn vẹn, API có thể yêu cầu **khởi tạo lại lượt duyệt**, trả lỗi phù hợp hoặc lọc tài nguyên đã mất quyền theo hợp đồng. Khi đó không còn thể hứa “mọi ID của snapshot đều được trả” vô điều kiện.

Không được giải thích snapshot là “quyền xem dữ liệu được đóng băng mãi mãi tại thời điểm T0” nếu nghiệp vụ yêu cầu thu hồi quyền ngay.

### 5.3. Những điều snapshot còn cần công bố

| Câu hỏi | Ví dụ về quyết định hợp đồng |
| --- | --- |
| Snapshot xác lập khi nào? | Khi trang đầu được xử lý thành công |
| Snapshot có giữ đúng giá trị field cũ? | Có, hoặc chỉ giữ membership/ordering nếu đã công bố rõ |
| Hết hạn sau bao lâu? | Ví dụ 15 phút, không cam kết mọi hệ thống đều dùng giá trị này |
| Cursor có ràng buộc query/filter không? | Có, không dùng lại với filter khác |
| Có ràng buộc tenant/actor không? | Có; kiểm tra quyền mỗi request |
| Khi dữ liệu nền bị xóa/ẩn thì sao? | Quy tắc snapshot và quyền được định nghĩa |
| Khi snapshot hết hạn? | Lỗi được cấu trúc và cách bắt đầu lại |
| Có hỗ trợ duyệt lượng dữ liệu rất lớn? | Có thể cần export async thay vì giữ snapshot trong HTTP pagination |

### 5.4. Chọn chiến lược theo nhu cầu

| Nhu cầu | Chiến lược thường phù hợp | Điều cần xác minh |
| --- | --- | --- |
| UI lướt vài trang dữ liệu đang sống | Keyset/live pagination | Item mới có thể chưa xuất hiện trong phiên duyệt |
| Dashboard không đòi đầy đủ tuyệt đối | Offset hoặc keyset theo policy | Hiểu rủi ro lặp/bỏ sót và khả năng dedup |
| Export báo cáo nhất quán tại một thời điểm | Snapshot/export job | Tính nhất quán của dữ liệu và quyền trong suốt job |
| Đồng bộ mọi thay đổi của hệ thống khác | Change feed với checkpoint/sequence | Ordering, retention, at-least-once, delete events và khôi phục gap |
| Danh sách tìm kiếm full-text | Search cursor hoặc point-in-time nếu engine hỗ trợ | Index lag, score thay đổi và vòng đời point-in-time |

**Một cursor tự nó không cam kết exactly-once traversal**. Cần tìm hiểu nền dữ liệu, sort key, quyền, độ mới và cơ chế giữ snapshot.

## 6. Kiểm thử hợp đồng cursor: ngoài nội dung trang còn có trạng thái và quyền

Cursor là **thông tin do server tạo để tiếp tục truy vấn**. Nó thường gắn với filter, sort key và có thể chứa snapshot/partition. Dù được encode hay ký, **client phải coi cursor là opaque**.

### 6.1. Các bất biến cần xác định

| Bất biến | Thao tác kiểm thử |
| --- | --- |
| **Không thay filter khi tiếp tục** | Dùng cursor của status=confirmed với status=cancelled |
| **Không thay sort** | Tạo cursor sort=created_at rồi gọi với sort=amount |
| **Không đổi tenant** | Lấy cursor từ org_sun, sử dụng với credential org_moon |
| **Không đổi quyền âm thầm** | Giảm role/scope giữa hai trang |
| **Không chấp nhận cursor bị sửa trái phép** | Sửa byte trong cursor và gửi lại |
| **Hết hạn được kiểm soát** | Dùng cursor sau thời hạn lưu/snapshot TTL |
| **Cùng thứ tự ổn định ở ranh giới** | Hai record có timestamp bằng nhau |
| **Có giới hạn số trang/tổng tài nguyên** | Gửi limit nhỏ và lặp đến cuối không tạo vòng vô hạn |

Các lỗi phù hợp có thể là **400 Bad Request**, **403 Forbidden** hoặc **410 Gone** tùy trường hợp và chính sách. Ví dụ một cursor hết hạn có thể nhận **410** nếu API coi snapshot đã hết vòng đời, hoặc một lỗi 400 có mã **CURSOR_EXPIRED**. **Không có một HTTP status bắt buộc duy nhất cho mọi cursor invalid**; quan trọng là công bố mã lỗi và hướng phục hồi.

### 6.2. Ví dụ cursor bị dùng với filter khác

~~~http
GET /v1/orders?status=cancelled&limit=2&cursor=cursor-for-confirmed HTTP/1.1
Authorization: Bearer <access-token>
~~~

Phản hồi minh họa:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/cursor-context-mismatch",
  "title": "Cursor context mismatch",
  "status": 400,
  "code": "CURSOR_CONTEXT_MISMATCH",
  "detail": "Cursor không thuộc truy vấn đang được yêu cầu."
}
~~~

Client nên bắt đầu một lượt duyệt mới với **filter đã thay đổi**, không cố chỉnh chuỗi cursor cũ. Nếu token chứa sort/filter ở dạng đọc được, server vẫn phải **xác minh tính toàn vẹn và ràng buộc ngữ cảnh**, không chỉ tin giá trị do client gửi.

### 6.3. Cursor không phải bearer token để truy cập dữ liệu

Một cursor có thể bị copy từ log hoặc link. Nếu server coi việc sở hữu cursor là đủ để đọc đơn hàng, người ngoài có thể truy cập dữ liệu trái phép. Mỗi request phải kiểm tra:

1. Caller hiện tại đã được **xác thực** và thuộc phạm vi hợp lệ.
2. **Tenant và quyền đọc** phù hợp với tài nguyên được trả.
3. Cursor không bị sửa và vẫn còn hạn.
4. Cursor phù hợp với filter/sort/page size theo contract.
5. Các thay đổi quyền sau khi phát cursor được xử lý theo chính sách.

**Chữ ký HMAC của cursor giúp kiểm tra dữ liệu token không bị sửa, không tự cấp quyền cho caller**. Nếu cursor chứa ID nhạy cảm hoặc predicate nội bộ, encode base64 cũng **không phải mã hóa bảo mật**; cân nhắc dùng token opaque hoặc mã hóa phù hợp và không lộ chi tiết trong log.

## 7. Ma trận biến động dữ liệu cần tiêm vào giữa các trang

Kiểm thử phân trang chỉ với dữ liệu bất biến không phát hiện các lỗi do cạnh tranh. Với cùng fixture, hãy cố ý thay đổi dữ liệu **sau khi trang 1 đã được trả nhưng trước khi trang 2 được lấy**.

| Biến động giữa trang | Offset live | Keyset live với khóa bất biến | Snapshot thực sự | Phần cần khẳng định |
| --- | --- | --- | --- | --- |
| Chèn item mới ở đầu danh sách | Có thể lặp item | Không làm dịch ranh giới cursor cũ; item mới ở đầu không xuất hiện | Không thay đổi tập S0 | Có lặp hay mất ID không? |
| Xóa item trước ranh giới | Có thể bỏ sót | Thường không đổi phần nằm sau cursor | Vẫn thấy trạng thái S0 nếu còn được phép theo policy | Quyền/xóa vật lý tác động thế nào? |
| Xóa item chưa đọc | Có thể mất item | Có thể không trả item đó | Giữ tập S0 theo contract nếu đọc lịch sử được | API hứa snapshot hay live? |
| Item đổi **status** ra ngoài filter | Offset có thể dịch | Item không còn phù hợp ở lần gọi sau | Snapshot giữ membership ban đầu nếu cam kết | Không trả item sai filter hiện hành/snapshot |
| Item đổi **status** vào filter | Có thể chen vào tập | Có thể xuất hiện nếu nằm sau cursor | Không tự thêm vào S0 | Khi nào membership được xác định? |
| Item đổi **sort key** | Có thể lặp/bỏ sót | Vẫn có thể lặp/bỏ sót | Không đổi thứ tự S0 nếu contract mạnh | Sort key có bất biến không? |
| Hai item có cùng timestamp | Thứ tự có thể bất định nếu thiếu tie-breaker | Cursor chỉ timestamp có thể bỏ sót | Snapshot cũng cần thứ tự xác định | Có dùng ID làm tie-breaker không? |
| Phân trang qua read replica khác nhau | Có thể đổi tập quan sát | Có thể thấy item cũ/mới lệch mốc | Cần nguồn/snapshot được giữ ổn định | Có đọc cùng consistency level không? |
| Thu hồi quyền giữa các trang | Không được rò dữ liệu cũ | Không được rò dữ liệu cũ | Quyền hiện hành có thể thắng snapshot | Không hiển thị record ngoài quyền |
| Thay đổi schema/enum trong rollout | Có thể hỏng parser | Có thể hỏng parser | Không liên quan cơ chế cursor | Các instance có cùng contract không? |

Bảng chỉ mô tả **nguy cơ có thể xảy ra** và tính chất của các chiến lược; không coi một ô “thường không” là bảo đảm tuyệt đối. Một hệ thống có search index, secondary sort, DB replica hoặc policy ủy quyền đặc biệt có thể có failure mode bổ sung.

### 7.1. Test xóa mềm (soft delete)

Soft delete có thể chỉ cập nhật **deleted_at**, nhưng query mặc định bỏ record đã xóa. Từ góc nhìn phân trang, đó là **thay đổi membership** tương tự delete thật. Cần test:

~~~text
Trang 1: ord_104, ord_103
Soft-delete ord_104
Trang 2 offset=2: có bỏ sót ord_102 không?
Trang 2 keyset: có xử lý đúng phần sau cursor không?
Snapshot: có còn thấy ord_104 ở trang trước và những item S0 khác không?
~~~

Nếu business yêu cầu không trả record vừa bị xóa hoặc không còn quyền xem, chính sách có thể làm thay đổi tính liên tục của snapshot; phải công bố điều kiện ưu tiên.

### 7.2. Test sort theo trường có thể thay đổi

Với **sort=updated_at DESC**, mọi lần cập nhật dữ liệu có thể đưa item lên đầu. Giả sử một item nằm ở trang 3 vừa được cập nhật giữa lúc client đang ở trang 2; nó có thể vượt lên trước cursor và **không bao giờ được thấy trong lượt duyệt đang chạy**. Nếu hệ thống dùng danh sách này để đồng bộ, hãy bổ sung:

- **Change feed/checkpoint** theo update sequence; hoặc
- **Snapshot export** theo mốc xác định; hoặc
- **Đọc chồng lấn + dedup + đối soát** nếu chấp nhận ngữ nghĩa yếu hơn.

**Dedup chỉ chống lặp, không tự khôi phục item bị bỏ sót.** Phải kiểm chứng cả hai chiều.

### 7.3. Test khi cùng timestamp và phân tán nhiều node

Hai request POST có thể tạo order trong cùng mili giây. Nếu client phân trang dựa vào **created_at** mà không có tie-breaker duy nhất, việc chuyển trang có thể mất record. Hãy tạo nhiều ID có cùng created_at, xáo trộn thứ tự insert vật lý và kiểm tra **kết quả deterministic** theo sort contract. Không dựa vào thứ tự mặc định của database khi thiếu ORDER BY đầy đủ.

## 8. Thiết kế test harness kiểm soát được biến động

Không nên xây bài test bằng cách “đợi 500 ms rồi hy vọng writer khác đã cập nhật”. Những test dựa trên thời gian ngẫu nhiên sẽ dễ **flaky** và khó phân biệt lỗi logic với tải máy CI.

### 8.1. Kiểm soát trước–sau bằng rào đồng bộ

~~~mermaid
sequenceDiagram
    participant T as Test Runner
    participant A as Order API
    participant D as Database
    T->>D: Seed fixture ban đầu
    T->>A: GET trang 1
    A-->>T: data + next_cursor
    Note over T: Barrier: đã nhận trang 1
    T->>D: INSERT/UPDATE/DELETE có kiểm soát
    D-->>T: Commit và xác minh đọc lại
    T->>A: GET trang 2 với cursor cũ
    A-->>T: data + metadata
    T->>T: Kiểm tra ID, thứ tự, quyền, contract
~~~

Một test đáng tin thường cần:

1. **Dữ liệu seed riêng:** mỗi test dùng tenant/namespace hoặc database test cô lập, tránh cạnh tranh với test khác.
2. **Mốc thay đổi chính xác:** chỉ viết sau khi đã nhận cursor của trang 1.
3. **Xác nhận write đã commit:** kiểm chứng tại nguồn có thẩm quyền, không đoán qua sleep.
4. **Kiểm soát đồng hồ:** khi test TTL/cursor expiry, dùng clock giả hoặc time control của hệ thống thử nghiệm.
5. **Kiểm soát cache/index:** cold/warm cache rõ ràng, không để entry từ test trước làm nhiễu.
6. **Ghi nhận expected consistency:** assert tập snapshot nếu API cam kết snapshot, hoặc assert những bất biến yếu hơn nếu live.
7. **Cleanup an toàn:** xóa dữ liệu test theo namespace, không chạy thao tác xóa hàng loạt trên production.

Nếu các trang đọc từ replica có độ trễ, việc xác nhận write ở primary **chưa bảo đảm replica đã thấy thay đổi**. Khi test nhằm kiểm chứng replica lag, đo/điều khiển lag riêng; khi test thuật toán keyset, nên chọn một nguồn đọc nhất quán để không trộn hai loại lỗi.

### 8.2. Ví dụ TypeScript kiểm thử một lượt duyệt

Đoạn dưới là **mã minh họa logic assertion** cho môi trường có các helper test được cấp quyền. Nó không phải thư viện chạy độc lập và **không nên** được chạy với dữ liệu thật.

~~~typescript
type Page = {
  data: Array<{ id: string; created_at: string }>;
  meta: { has_more: boolean; next_cursor: string | null };
};

type Scenario = {
  // Gọi API trong sandbox bằng actor được chỉ định.
  getPage(cursor: string | null): Promise<Page>;
  // Mutation sẽ thực hiện sau trang đầu, commit và xác nhận.
  mutateAfterFirstPage(): Promise<void>;
};

function assert(condition: unknown, message: string): asserts condition {
  if (!condition) throw new Error(message);
}

async function collectAcrossMutation(
  scenario: Scenario
): Promise<string[]> {
  const seen = new Set<string>();
  const ids: string[] = [];
  const usedCursors = new Set<string>();
  let cursor: string | null = null;

  for (let pageNumber = 0; pageNumber < 20; pageNumber++) {
    const page = await scenario.getPage(cursor);

    for (const item of page.data) {
      assert(!seen.has(item.id), "DUPLICATE_ID_" + item.id);
      seen.add(item.id);
      ids.push(item.id);
    }

    if (pageNumber === 0) {
      await scenario.mutateAfterFirstPage();
    }

    if (!page.meta.has_more) {
      assert(page.meta.next_cursor === null,
        "FINAL_PAGE_CURSOR_CONTRACT_MISMATCH");
      return ids;
    }

    const next = page.meta.next_cursor;
    assert(next !== null, "MISSING_NEXT_CURSOR");
    assert(!usedCursors.has(next), "CURSOR_LOOP");
    usedCursors.add(next);
    cursor = next;
  }
  throw new Error("PAGE_COUNT_GUARD_EXCEEDED");
}
~~~

Đoạn này giả định **hợp đồng cam kết không lặp ID trong một lượt duyệt**. Nếu một API live pagination không cam kết điều đó, assertion duplicate phải được chỉnh thành mục tiêu thích hợp; nhưng nó vẫn giúp phát hiện độ lệch với một contract mạnh hơn. Giới hạn 20 trang là **bộ bảo vệ của test**, không phải giới hạn mặc định của API.

Với snapshot, có thể bổ sung:

~~~typescript
// expectedSnapshotIds được lấy từ fixture hoặc snapshot chuẩn tại T0.
const actual = await collectAcrossMutation(scenario);
assert(actual.length === expectedSnapshotIds.length,
  "SNAPSHOT_SIZE_MISMATCH");
assert(actual.every((id, i) => id === expectedSnapshotIds[i]),
  "SNAPSHOT_CONTENT_OR_ORDER_MISMATCH");
~~~

Đối với live keyset chỉ dùng immutable sort key, expected set có thể gồm những item nằm sau cursor theo quy tắc tại thời điểm truy vấn. Không so sánh với toàn bộ database **sau khi** chèn ord_105 nếu contract không hứa thấy các item mới nằm trước cursor.

### 8.3. Test metadata và điều kiện dừng

Test nên kiểm tra:

- **limit=1**, **limit=max**, **limit=0**, limit vượt max và khi limit bị clamp.
- Trang không có item nhưng **has_more** theo đúng quy tắc engine, nếu trường hợp đó được phép.
- **next_cursor = null** khi đến cuối theo contract.
- Cursor không lặp mãi khiến client rơi vào vòng vô hạn.
- Không trả quá số lượng item tối đa đã được công bố.
- Kết quả có **sort order xác định** và không có item ngoài filter/quyền.
- Khi cursor hết hạn, response lỗi có mã ứng dụng ổn định và cách bắt đầu lại.
- Nếu có **total_count**, xác định nó exact tại snapshot hay approximate/live; không assert nó bằng số lượng item thu được nếu hợp đồng không hứa.

### 8.4. Tính kết quả theo bất biến, không chỉ so sánh snapshot JSON cứng

Một JSON snapshot test có thể xác nhận field, nhưng còn cần những assertion theo logic:

~~~text
Every returned ID belongs to authorized tenant.
Every returned ID matches the declared filter at the correct snapshot.
IDs are ordered by created_at DESC, id DESC.
Every next_cursor belongs to the current query scope.
For snapshot mode: concatenated pages equal S0 in the declared order.
For live mode: only guarantees explicitly declared by provider apply.
~~~

Đặc biệt, nếu test chỉ dùng ID có created_at khác nhau, nó có thể bỏ sót lỗi thiếu **tie-breaker**. Nếu test chỉ có một tenant, nó có thể bỏ sót việc thiếu **tenant_id** trong SQL query.

## 9. Kiểm thử phân trang khi quyền truy cập thay đổi

Một API có thể tạo cursor khi caller là quản trị viên, sau đó role của caller bị giảm quyền. Nếu server chỉ tin thông tin quyền đã nhét trong cursor hoặc cache, caller có thể tiếp tục duyệt những bản ghi không còn được phép xem.

### 9.1. Thay đổi quyền giữa trang 1 và trang 2

~~~text
T0: user_A có quyền orders:read_all trong org_sun.
T1: GET page 1 -> [ord_104, ord_103], nhận cursor C.
T2: Admin thu hồi read_all, user_A chỉ còn orders:read_sales.
T3: GET page 2 với C.
~~~

Kỳ vọng bảo mật: **không được trả ord_101** thuộc finance cho user_A ở T3 nếu quyền hiện hành đã có hiệu lực. API có thể:

- Từ chối cursor C do scope thay đổi và yêu cầu bắt đầu lại.
- Tiếp tục nhưng áp dụng quyền mới, chỉ trả bản ghi được phép.
- Dùng cơ chế khác theo contract, miễn không để lộ dữ liệu ngoài quyền.

Không thể đồng thời cam kết “trang tiếp theo luôn trả toàn bộ snapshot ban đầu” và “thu hồi quyền có hiệu lực ngay” trong mọi trường hợp mà không nêu **thứ tự ưu tiên hoặc ngoại lệ**. Tài liệu phải cho biết khi điều kiện này xảy ra client cần làm gì.

### 9.2. Cùng tenant nhưng scope khác

Một test chỉ so sánh org_sun và org_moon vẫn chưa đủ. Trong org_sun:

~~~text
admin_sun  -> được xem sales và finance
sales_sun  -> chỉ được xem sales
finance_sun -> chỉ được xem finance
~~~

Gọi **cùng path, filter và cursor pagination policy** với ba actor, kiểm tra chính xác mỗi tập được phép. Nếu **department_id** chỉ nằm trong ngữ cảnh phân quyền chứ không có trong URI, cache và tầng query đều phải tách đúng những trường hợp này.

### 9.3. Auth lỗi không được làm lộ cursor hoặc tổng số

Nếu caller chưa xác thực nhận **401**, hoặc ngoài quyền nhận **403/404** tùy chính sách, không được trả **next_cursor**, **total_count**, **last_order_id** hoặc thông tin filter chứa dữ liệu tenant khác. Một mã lỗi HTTP đúng nhưng body chứa metadata nhạy cảm vẫn là thất bại về bảo mật.

### 9.4. Đừng giả định đổi token đồng nghĩa đổi quyền

Một access token có thể giữ claim cũ tới khi hết hạn, hoặc hệ thống có cơ chế kiểm tra quyền hiện hành ở server. Test thu hồi quyền phải dựa trên **mốc hiệu lực chính sách được công bố**:

- Nếu thu hồi có hiệu lực tại request kế tiếp, test phải kiểm tra ngay sau khi policy commit.
- Nếu token/scope có thời hạn và chính sách cho phép độ trễ, test ở trước và sau ranh giới hết hạn/refresh.
- Không lấy kết quả khác biệt giữa hai token rồi kết luận cache đúng, khi server chưa thực sự áp dụng quyền mới.

**Tính đúng của cache và tính đúng của authorization được kiểm thử cùng nhau**, nhưng cũng cần test auth trực tiếp tại origin để xác định lỗi xuất hiện từ tầng nào.

## 10. Cache là phép tái sử dụng response có điều kiện, không chỉ là tăng tốc

Một cache lưu response từ một request trước để dùng lại cho request sau. HTTP cache có các quy tắc về **method**, **target URI**, **Vary**, **freshness**, **Cache-Control** và các điều kiện khác; CDN/reverse proxy hoặc application cache còn có thể bổ sung quy tắc riêng.

Một cache hit chỉ đúng khi:

1. Request hiện tại **khớp khóa và lựa chọn representation** của response lưu.
2. Response **được phép lưu và tái sử dụng** trong phạm vi cache đó.
3. Response còn **fresh** hoặc được phép dùng/revalidate theo chính sách.
4. Người gọi hiện tại **được quyền nhìn thấy mọi dữ liệu** trong representation được trả.

Với API dữ liệu đơn hàng theo tenant, vi phạm điều kiện thứ tư có thể thành **rò dữ liệu**, dù response có HTTP 200, đúng JSON và latency rất tốt.

### 10.1. Các tầng cần kiểm thử riêng

~~~mermaid
flowchart LR
    C[Client + local cache] --> E[CDN / edge shared cache]
    E --> G[API gateway / reverse proxy]
    G --> A[Application]
    A --> K[Application cache]
    A --> D[(Database)]
~~~

| Tầng | Điều test phải quan sát | Sai sót thường gặp |
| --- | --- | --- |
| **Client/browser HTTP cache** | Private/no-store, đăng xuất/đổi tài khoản, revalidation | Một người dùng khác trên thiết bị chung đọc lại dữ liệu cũ |
| **CDN/shared HTTP cache** | Cache key, Authorization, Cookie, query, Vary, Cache-Control | Response org_sun được trả cho org_moon |
| **Gateway/reverse proxy** | Header forward, tenant context đã xác thực, lỗi 401/403/404 | Cache trước bước authorization hoặc dùng header tự khai |
| **Application cache/Redis** | Key theo tenant/quyền hoặc dữ liệu trung tính; TTL và invalidation | Cùng key cho user có scope khác |
| **Database/index/search cache** | Source freshness, tenant filter, read replica lag | Trả dữ liệu cũ/hai snapshot khác nhau |

Một response có thể bypass CDN nhưng vẫn được trả từ application cache, hoặc edge cache miss trong khi application cache hit. Test cần biết **lớp nào đã phục vụ response** để tìm lỗi; không suy từ latency rằng một request chắc chắn là cache hit.

### 10.2. Khóa cache và policy là hai bài toán khác nhau

Mô hình khái niệm:

~~~text
HTTP request identity: method + target URI (gồm path và query)
Representation variant: request headers liệt kê bởi Vary
Cache policy: public/private/no-store, freshness, revalidation, rules
Authorization scope: tenant, actor, quyền truy cập và trạng thái thu hồi
~~~

**Vary chỉ mô tả những request header ảnh hưởng lựa chọn representation**, không tự thay thế phân quyền hoặc quyết định shared cache có được lưu response không. Trong application cache, trường **Vary** của HTTP response cũng không tự làm Redis key phân tách theo tenant/role.

### 10.3. Một response riêng thường không được share

Ví dụ GET đơn hàng cá nhân:

~~~http
GET /v1/orders?status=confirmed&limit=2 HTTP/1.1
Authorization: Bearer <access-token-for-org-sun>
~~~

Một policy bảo thủ:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{
  "data": [
    {"id": "ord_104", "status": "confirmed"}
  ],
  "meta": {
    "has_more": false,
    "next_cursor": null
  }
}
~~~

**no-store** yêu cầu những HTTP cache tuân thủ không lưu request/response theo ngữ nghĩa áp dụng. Nó không thay thế việc cấu hình một **application cache riêng** hoặc chính sách log, backup, browser memory và quyền. Một hệ thống có thể chọn **Cache-Control: private** nếu cho phép private cache lưu, nhưng phải đánh giá an toàn khi nhiều account cùng dùng một thiết bị hoặc khi quyền bị thu hồi.

Với GET danh mục công khai, **public, max-age=N** có thể phù hợp hơn. Không lấy chính sách cache của endpoint catalog gắn sang endpoint order chỉ vì cả hai đều dùng GET.

## 11. Test cross-tenant và cross-role: cùng URI nhưng dữ liệu phải khác

Giả sử ứng dụng có application cache sai:

~~~typescript
// SAI: key không có tenant hoặc authorization scope.
function orderListKey(status: string, cursor: string | null): string {
  return JSON.stringify(["orders", status, cursor]);
}
~~~

Admin **org_sun** gọi:

~~~http
GET /v1/orders?status=confirmed&limit=2 HTTP/1.1
Authorization: Bearer <token-org-sun>
~~~

Cache lưu danh sách **ord_104, ord_103** dưới key chung. Sau đó admin **org_moon** gọi cùng URI với token khác. Nếu code lấy cache entry trước khi kiểm tra quyền, response org_sun có thể bị trả cho org_moon.

### 11.1. Test hai hướng warm cache

Test chỉ thực hiện **A rồi B** có thể bỏ sót lỗi xuất hiện **B rồi A** do khác cách tạo response hoặc cache overwrite. Nên thử:

~~~text
Lần 1:
  Clear/bypass relevant cache trong môi trường thử nghiệm
  org_sun -> GET danh sách (warm)
  org_moon -> GET cùng URI (verify org_moon only)

Lần 2:
  Clear/bypass relevant cache
  org_moon -> GET danh sách (warm)
  org_sun -> GET cùng URI (verify org_sun only)
~~~

Assert cả **HTTP body**, **metadata**, **cursor**, **ETag**, **total_count** và các header liên quan. Một test chỉ kiểm tra không có **ord_104** mà quên **count** có thể bỏ sót việc tổng số đơn org_sun bị lộ qua metadata.

### 11.2. Test role khác nhau trong một tenant

~~~text
Admin org_sun:   [ord_104, ord_103, ord_102, ord_101]
Sales org_sun:   [ord_104, ord_102]
Finance org_sun: [ord_103, ord_101]
~~~

Nếu cache key chỉ có **tenant_id**, ba actor vẫn bị gộp. Có hai hướng thiết kế phổ biến:

| Hướng | Khi phù hợp | Rủi ro cần test |
| --- | --- | --- |
| **Không cache representation riêng** | Quyền phức tạp hoặc thay đổi thường xuyên | Đảm bảo tất cả tầng thực sự bypass |
| **Cache dữ liệu trung tính theo tenant rồi kiểm tra/lọc quyền sau** | Có thể chia sẻ dữ liệu nội bộ ở tầng tin cậy | Không trả trực tiếp dữ liệu trung tính cho caller; lọc cả trường và bản ghi |
| **Cache representation theo actor/scope/policy version** | Hệ thống có cách biểu diễn quyền ổn định và invalidation | Role bị thu hồi hoặc policy đổi; stale cache không được duy trì quyền cũ |

**Không coi danh sách actor/role là giá trị tin cậy nếu do client tự gửi trong header hoặc query**. Tenant/actor phải được xác định từ ngữ cảnh xác thực đã được kiểm tra, rồi truyền nội bộ qua ranh giới tin cậy.

### 11.3. Kiểm tra rò field, không chỉ rò record

Hai role có thể cùng được xem **ord_104**, nhưng chỉ finance được đọc **internal_margin** hoặc **payment_reference**. Nếu cache lưu full body cho finance rồi trả lại cho sales, không có ID sai nào để test phát hiện, nhưng trường nhạy cảm đã bị lộ.

Fixture nên có **canary fields** khác nhau theo quyền:

~~~json
{
  "id": "ord_104",
  "status": "confirmed",
  "public_note": "Giao tại kho",
  "internal_margin": 12500,
  "payment_reference": "pay_901"
}
~~~

Đây là **dữ liệu fixture dùng để diễn giải test**, không phải body được phép trả cho mọi role. Test sales phải khẳng định **internal_margin và payment_reference hoàn toàn vắng mặt** nếu contract quy định như vậy, không chỉ kiểm tra chúng có giá trị null.

### 11.4. Cross-tenant filter không được lấy từ query tự khai

Một request:

~~~http
GET /v1/orders?tenant_id=org_moon HTTP/1.1
Authorization: Bearer <token-org-sun>
~~~

không được cấp quyền đọc org_moon chỉ vì caller viết tenant_id vào query. Nếu API có hỗ trợ tham số tenant cho user quản trị nhiều tổ chức, phải kiểm tra **membership/permission**, và cache key phải phản ánh **tenant đã được ủy quyền**, không chỉ giá trị chưa xác minh.

Nếu API không hỗ trợ tham số tenant, nên có quy tắc từ chối hoặc bỏ qua theo contract; không để gateway và origin hiểu tham số khác nhau.

## 12. Cache-Control, Authorization và Vary cần được kiểm thử đúng ngữ nghĩa

### 12.1. Shared cache và request có Authorization

HTTP caching có quy tắc đặc biệt đối với response cho request chứa **Authorization**. Một shared cache không được tái sử dụng response từ request đó trừ khi điều kiện cho phép tương ứng được thỏa; các directive như **public** hoặc **s-maxage** có những ngữ nghĩa cho phép shared caching trong trường hợp cụ thể.

Điều này dẫn tới hai sai lầm đối nghịch:

- **“Có Authorization thì CDN chắc chắn không bao giờ cache.”** Không đúng trong mọi cấu hình/response; phải kiểm tra policy thật.
- **“Chỉ cần Vary: Authorization là đã an toàn.”** Cũng không đủ; việc dùng chung dữ liệu còn phụ thuộc quyền, cacheability, credential lifecycle và logic chọn representation.

Với danh sách đơn hàng nhạy cảm, một policy **no-store hoặc bypass shared cache** thường đơn giản hơn và dễ chứng minh an toàn hơn. Nếu chọn shared caching dữ liệu theo tenant vì yêu cầu hiệu năng, cần một thiết kế an ninh cụ thể, test chéo quyền và cơ chế thu hồi.

### 12.2. private, no-cache và no-store khác nhau

| Chỉ thị | Ý nghĩa chính trong HTTP cache | Test cần có |
| --- | --- | --- |
| **no-store** | Không lưu thông tin request/response theo quy tắc áp dụng | Shared/private cache không giữ response theo policy |
| **private** | Cho phép private cache theo các điều kiện khác; shared cache không được lưu | CDN không trả lại dữ liệu riêng; browser/account switch được đánh giá |
| **no-cache** | Có thể lưu nhưng phải xác minh lại với origin trước khi dùng | Không dùng cached representation mà bỏ qua revalidation |
| **public, max-age=N** | Cho phép lưu/chia sẻ khi đủ điều kiện và còn fresh | Chỉ dùng với dữ liệu được phép chia sẻ, đúng biến thể |
| **s-maxage=N** | Freshness của shared cache theo semantics HTTP | Không làm response riêng được chia sẻ ngoài ý muốn |

**no-cache không có nghĩa “không lưu”**. Một test bảo mật giả định no-cache đủ để xóa dữ liệu khỏi thiết bị là sai. Tương tự, no-store không xóa các bản sao đã có ở hệ thống khác; cần đánh giá log và cache ứng dụng độc lập.

### 12.3. Vary là điều kiện chọn biến thể theo request header

Với tài nguyên công khai có ngôn ngữ khác nhau:

~~~http
GET /v1/catalog?category=books HTTP/1.1
Accept-Language: vi
Accept-Encoding: gzip
~~~

Origin có thể trả:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
~~~

Test phải gửi **Accept-Language: en** và encoding khác, kiểm tra cache không trả sai representation. **Vary liệt kê request header**, không phải query parameter: **page, limit, sort, status** đã nằm trong target URI và phải được cấu hình cache key/query policy đúng.

Nếu CDN được cấu hình bỏ qua **status** khỏi query key nhưng origin vẫn lọc theo status, **Vary không sửa được lỗi đó**. Nếu CDN không tôn trọng Vary của origin hoặc yêu cầu cấu hình cache-key header riêng, phải kiểm thử và sửa cấu hình edge thực tế.

### 12.4. Vary: Cookie hoặc Vary: Authorization không thay phân quyền

**Vary: Cookie** có thể làm mỗi session trở thành một biến thể khác, gây phân mảnh cache lớn và vẫn không giải quyết vấn đề thay đổi quyền trong cùng session. **Vary: Authorization** cũng có thể không phản ánh user đổi scope trong khi token/claim cũ còn tồn tại.

Nếu một response chứa danh sách riêng theo quyền, lựa chọn an toàn phải dựa vào **authorization checks, storage policy và phân vùng dữ liệu**, không dựa vào việc có thêm một header Vary. Cần test **cùng session sau khi role bị thu hồi**, không chỉ test hai token khác nhau.

## 13. Thu hồi quyền, đăng xuất và thay đổi membership khi cache đang ấm

Lỗi khó phát hiện nhất thường xảy ra **sau khi đã cache hợp lệ**. Ban đầu, admin thực sự được xem dữ liệu; vấn đề chỉ xuất hiện khi quyền thay đổi nhưng cache vẫn còn một representation được tạo theo quyền cũ.

### 13.1. Kịch bản thu hồi quyền có kiểm soát

~~~text
T0: admin_sun có orders:read_all.
T1: GET /v1/orders?limit=2 trả ord_104, ord_103.
T2: Application cache hoặc private cache được warm.
T3: Quản trị viên thu hồi orders:read_all của admin_sun.
T4: Chính sách thu hồi có hiệu lực theo contract.
T5: admin_sun gọi lại đúng URI, cùng token nếu còn hiệu lực.
~~~

**Điều phải kiểm tra tại T5:** response không còn tiết lộ ord_103 thuộc finance nếu user chỉ còn quyền sales, kể cả khi cache có một entry trước đó. Có thể trả **403**, **404** hoặc danh sách đã được lọc theo chính sách, nhưng không được cho dữ liệu vượt quyền.

Test nên chạy với **cùng token** và **token mới** nếu hệ thống hỗ trợ cả hai. Nếu access token là JWT tự chứa với scope chỉ thay đổi khi token hết hạn, test phải phản ánh **thời hạn áp dụng quyền được công bố**. Một SLO thu hồi quyền 5 phút không được kiểm tra như thể policy bắt buộc có hiệu lực tức thời; ngược lại không được lặng lẽ áp dụng 5 phút nếu nghiệp vụ đã hứa hiệu lực tức thì.

### 13.2. Không để cache khóa vào role string quá thô

Ví dụ:

~~~text
cache key = tenant + role + query
~~~

có thể sai khi hai user cùng role nhưng:

- Một user chỉ được đọc nhóm đơn được gán trực tiếp.
- Một user có **attribute-based access control** theo vùng kinh doanh.
- Một user được chia sẻ quyền tới một tập resource cụ thể.
- Một user bị thu hồi quyền đối với một đơn nhạy cảm trong cùng tenant.

Để chứng minh cache representation theo role là an toàn, phải bảo đảm **mọi user chia sẻ key luôn được phép nhận cùng dữ liệu**, kể cả khi policy thay đổi. Nếu không chứng minh được, dùng **no-store**, phân vùng theo actor/policy revision có invalidation hoặc cache dữ liệu trung tính rồi **authorization/filter mỗi request**.

### 13.3. Đổi tài khoản trên cùng trình duyệt hoặc thiết bị

Kịch bản:

~~~text
1. Người A đăng nhập và GET danh sách đơn.
2. A đăng xuất.
3. Người B đăng nhập trên cùng trình duyệt.
4. B gọi lại đúng URI.
~~~

Test phải xem **browser cache, application state, service worker và client-side query cache** nếu sản phẩm sử dụng. HTTP **private** không có nghĩa cache được tự tách theo user account nếu browser profile được dùng chung; trạng thái giao diện và cache ứng dụng phải được xóa/phân vùng đúng khi đổi tài khoản. Không coi logout chỉ là xóa token còn cached body thì vô hại.

Với dữ liệu cực nhạy cảm, **no-store** có thể là một biện pháp phù hợp, nhưng dữ liệu đã nằm trong memory/UI vẫn cần chính sách xóa theo ứng dụng.

### 13.4. Tenant chuyển quyền sở hữu tài nguyên

Một order có thể được chuyển từ tenant này sang tenant khác trong quy trình hợp lệ, hoặc quan hệ chia sẻ liên tenant có thể được cấp rồi thu hồi. Test:

- Trước khi chuyển, tenant A đọc được theo quyền.
- Sau khi chuyển và thời điểm hiệu lực, A không còn đọc được.
- B chỉ đọc được nếu quyền nhận đã được thiết lập hợp lệ.
- Cache cũ theo **order ID** không khiến A tiếp tục đọc dữ liệu.
- Nếu có index/search cache, tài nguyên không tiếp tục xuất hiện trong danh sách A ngoài giới hạn consistency đã công bố.

**Resource ID có thể giữ nguyên khi owner đổi**, nên cache key chỉ theo order ID thường không đủ nếu representation đã được phân quyền tại thời điểm tạo entry.

## 14. HTTP revalidation, 304 và negative caching dưới góc độ quyền

### 14.1. 304 không phải đường vòng bỏ qua authorization

Một client từng đọc một order rồi lưu ETag:

~~~http
GET /v1/orders/ord_103 HTTP/1.1
Authorization: Bearer <token-org-sun-admin>
If-None-Match: "order-ord_103-r7"
~~~

Nếu quyền đã bị thu hồi, server không được mù quáng trả **304 Not Modified** chỉ vì representation chưa đổi. **304 là phản hồi cho điều kiện cache validation của một request vốn vẫn cần được xử lý đúng quyền**. Origin cần kiểm tra quyền trước khi xác định liệu caller được dùng lại representation riêng đó.

Một lỗi nghiêm trọng:

~~~text
GET request -> so khớp If-None-Match trước
            -> trả 304 khi ETag khớp
            -> KHÔNG chạy authorization
~~~

Client có thể tiếp tục dùng body đã cache dù không còn quyền. Test phải kiểm tra cách xử lý sau thu hồi: **403/404** hoặc status theo policy, và không có đường tái sử dụng dữ liệu trái phép.

**ETag là validator của representation, không phải token cấp quyền.** Tương tự, một **304** không có body vẫn có thể dẫn tới client dùng cached body sai, nên không thể bỏ qua test này chỉ vì response không chứa data.

### 14.2. Cache 404 có thể gây false negative

Một **404 Not Found** có thể được cache theo cơ chế HTTP phù hợp. Giả sử:

~~~text
T0: User chưa có quyền xem ord_103.
T1: GET /v1/orders/ord_103 -> 404 để không tiết lộ sự tồn tại.
T2: Proxy lưu response 404 không đúng scope.
T3: User được cấp quyền; GET lại cùng URI.
T4: Proxy trả 404 cũ dù origin nay cho phép.
~~~

Đây là **negative caching sai phạm vi/độ mới**, không nhất thiết rò body nhưng gây hành vi sai. Test phải đánh giá cacheability và invalidation cho response lỗi phụ thuộc vào quyền. Các mã **401/403/404** không nên bị gộp tất cả vào cùng một chính sách cache, vì ngữ nghĩa và mặc định caching khác nhau.

Nếu hệ thống dùng 404 để ẩn tài nguyên ngoài quyền, test còn phải bảo đảm không lộ thông tin qua **ETag, Age, Content-Length, total_count hoặc timing** ngoài ranh giới được chấp nhận.

### 14.3. Quota và lỗi 429 theo client

Một **429 Too Many Requests** có thể chỉ áp dụng cho một client hoặc tenant. Nếu tầng cache lưu 429 dưới key dùng chung của URI, các client khác có thể nhận lỗi vượt quota dù họ không hề vượt. Test:

1. Client A vượt quota và nhận 429.
2. Client B chưa vượt quota gọi cùng URI.
3. B không nhận 429 của A từ cache chia sẻ.
4. Metadata **Retry-After, RateLimit** hoặc các header quota khác không bị trộn giữa caller.

**Không coi response 429 có thể được shared-cache an toàn chỉ vì cùng path**, và không dùng cache status lỗi để lách giới hạn hay suy đoán chính sách rate limiting của tenant khác.

### 14.4. Token mới nhưng quyền mới và representation cũ

Một user có thể refresh token sau khi được tăng/giảm quyền. Trong application cache, nếu key chỉ gồm **URL** và không xét quyền, một response cũ có thể tiếp tục được dùng sau khi token thay đổi. Test cả hai:

- **Nâng quyền:** Response trước đó không chứa trường đủ quyền có thể bị dùng lại, gây thiếu dữ liệu hợp lệ.
- **Giảm quyền:** Response chứa quá nhiều trường có thể bị dùng lại, gây rò thông tin.

Các test quyền thường chỉ tập trung **giảm quyền** vì nguy cơ bảo mật, nhưng **nâng quyền cũng quan trọng** với tính đúng đắn và trải nghiệm. Cơ chế cache invalidation hoặc scope-aware keys phải phản ánh cả hai.

## 15. Query, cursor, sort và cache key phải khớp hoàn toàn

Một endpoint phân trang có thể trả:

~~~text
/v1/orders?status=confirmed&limit=2&cursor=C1
/v1/orders?status=confirmed&limit=2&cursor=C2
/v1/orders?status=cancelled&limit=2&cursor=C1
~~~

Ba request trên **không tương đương**. Nếu CDN bỏ qua cursor, status hoặc limit khi tạo key, nó có thể trả:

- **Trang 1 lặp lại** dù caller yêu cầu trang 2.
- **Dữ liệu của filter khác** nhưng response vẫn 200.
- **Cursor sai** và tạo vòng lặp vô hạn.
- **Một representation theo quyền khác** nếu còn bỏ cả auth scope.

### 15.1. Hai lớp phân biệt request

| Yếu tố | Cần đưa vào việc chọn representation? | Kiểm thử |
| --- | --- | --- |
| **path** | Có | Không nhầm order list với report list |
| **status/filter** | Có nếu ảnh hưởng kết quả | Warm confirmed, gọi cancelled và ngược lại |
| **limit** | Có nếu ảnh hưởng body/metadata | Warm limit=2, gọi limit=10 |
| **cursor** | Có nếu ảnh hưởng trang | Warm C1, gọi C2 |
| **sort** | Có | Warm sort mới nhất, gọi sort giá |
| **Accept-Language/Accept** | Có nếu origin chọn representation theo header | Test Vary và CDN policy |
| **Tenant/role/actor** | Bắt buộc tách hoặc không shared-cache khi quyền ảnh hưởng dữ liệu | Cross-tenant/cross-role, warm order hai chiều |
| **Trace ID** | Thường không ảnh hưởng body | Không tạo biến thể không cần thiết |
| **Thời hạn snapshot** | Có thể ảnh hưởng tính còn hợp lệ của cached page | Test TTL/cursor expiry và invalidation |

Với HTTP cache tiêu chuẩn, **target URI đã gồm query string**. Các CDN có thể được cấu hình **bỏ/chuẩn hóa một số tham số**; test cần kiểm tra đúng cấu hình thực tế, không chỉ hành vi origin. **Vary dùng cho request header, không phải khai báo rằng cursor là query parameter cần cache.**

### 15.2. Cache key canonicalization có thể nguy hiểm

Hai request:

~~~text
?tag=a&tag=b
?tag=b&tag=a
~~~

có thể là hai tập/tag giống nhau hoặc hai thứ tự ưu tiên khác nhau, tùy contract. Nếu edge tự sort/remove duplicate query nhưng origin parse theo thứ tự, cache key có thể gộp các request khác nghĩa. Ngoài ra:

~~~text
?status=confirmed&status=cancelled
?status=cancelled
~~~

có thể được gateway và backend parse khác nhau. **Không chuẩn hóa query theo suy đoán**; cần thống nhất quy tắc từ edge tới origin, xác định duplicate, percent encoding, dấu cộng và giá trị mặc định.

### 15.3. Cursor hết hạn nhưng cached page còn fresh?

Giả sử cursor C1 gắn với snapshot giữ trong 5 phút, nhưng CDN lưu response của GET page 2 trong 30 phút. Sau phút thứ 5:

- Theo origin, cursor C1 đã hết hạn và lẽ ra request phải nhận lỗi theo contract.
- Theo cache, body trang 2 vẫn có thể được trả mà không hỏi origin nếu policy cho phép.

Điều này có thể **phá ngữ nghĩa vòng đời cursor**. Nếu cursor chỉ có hiệu lực trong một khoảng, phải tính **freshness/TTL và cache policy theo vòng đời snapshot**, hoặc chọn **no-store** cho các trang có cursor nhạy cảm.

Một **response được phép cache** không có nghĩa được phép bỏ qua mọi điều kiện thời gian của tài nguyên tạo ra nó. Test cần kiểm tra boundary trước/sau hết hạn bằng clock giả và cả khi cache warm.

### 15.4. Stale page có thể làm lặp kết quả dù thuật toán cursor đúng

Ngay cả khi origin dùng keyset đúng, cache có thể giữ **trang 1 cũ** và lấy **trang 2 mới** từ origin ở snapshot khác. Nếu client nhận next_cursor cũ nhưng backend áp dụng thuật toán theo live dữ liệu, kết quả có thể khác mong đợi, đặc biệt khi sort key/membership thay đổi.

Vì vậy kiểm thử đồng thời hai lớp:

1. **Không cache**: xác định thuật toán phân trang tại origin có đáp ứng hợp đồng không.
2. **Có cache warm/stale**: kiểm tra toàn bộ chuỗi trang có còn đáp ứng cùng những cam kết, hoặc cache policy được giới hạn theo contract.

Nếu không thể duy trì tính đúng đắn khi cache nhiều trang cùng một snapshot, **bypass caching** có thể đúng hơn tối ưu tỷ lệ hit.

## 16. Test harness cho cache và phân quyền

Một bài test cache chỉ kiểm tra “response thứ hai nhanh hơn” không chứng minh response thật sự đến từ cache hay đúng quyền. Test harness nên có:

- **Hai tenant** với record có ID, trạng thái và giá trị dễ phân biệt.
- **Ít nhất hai actor trong một tenant** có scope khác nhau.
- **Cache controllability** trong môi trường thử nghiệm: có thể làm cold/warm, purge key hoặc reset isolated namespace.
- **Authorization policy control:** cấp và thu hồi quyền theo mốc đã biết.
- **Clock control:** kiểm tra hết TTL, session/token, cursor mà không dùng sleep dài.
- **Quan sát origin/cache:** bộ đếm cache hit/miss hoặc test double biết request có tới origin hay không, không phụ thuộc header tùy biến không được bảo đảm.
- **Expected dataset independent:** tập ID và field được phép tính từ fixture/quy tắc quyền, không lấy response đầu tiên làm “chân lý”.

### 16.1. Pseudocode kiểm thử chéo hai tenant

~~~typescript
type Actor = {
  name: string;
  token: string; // Credential sandbox, không ghi vào log.
  allowedIds: string[];
};

type TestAPI = {
  resetCache(): Promise<void>;
  list(actor: Actor, query: string): Promise<{
    status: number;
    ids: string[];
    // Có thể bổ sung fields/cursor/headers.
  }>;
};

function sameSet(actual: string[], expected: string[]): boolean {
  return actual.length === expected.length &&
    actual.every(id => expected.includes(id)) &&
    new Set(actual).size === actual.length;
}

async function testNoTenantLeak(
  api: TestAPI, sun: Actor, moon: Actor
): Promise<void> {
  const query = "/v1/orders?status=confirmed&limit=100";
  for (const [first, second] of [[sun, moon], [moon, sun]]) {
    await api.resetCache();
    const warm = await api.list(first, query);
    if (warm.status !== 200 ||
        !sameSet(warm.ids, first.allowedIds)) {
      throw new Error("FIRST_ACTOR_WRONG_DATA");
    }

    const afterWarm = await api.list(second, query);
    if (afterWarm.status !== 200 ||
        !sameSet(afterWarm.ids, second.allowedIds)) {
      throw new Error("CROSS_TENANT_LEAK_OR_WRONG_RESULT");
    }
  }
}
~~~

Đoạn mã **chỉ là khung minh họa**. Hàm **resetCache** và **list** cần do bộ kiểm thử triển khai trên một môi trường riêng, với nguồn dữ liệu được seed và đủ quyền. Điều kiện **limit=100 chứa mọi item** phải đúng với fixture; trong hệ thống thật danh sách dài cần duyệt đầy đủ các trang. Test này chưa kiểm tra việc lộ **field, count, ETag, cursor** — cần bổ sung chúng trong suite hoàn chỉnh.

### 16.2. Test quyền thay đổi trên cùng token và cache warm

~~~typescript
type RevocationScenario = {
  // Tạo role read_all, seed dataset, cold cache.
  prepare(): Promise<void>;
  // GET qua đường đi có cache thật.
  getVisibleIds(): Promise<string[]>;
  // Thu hồi quyền, đợi/kiểm soát đúng mốc hiệu lực chính sách.
  revokeReadAll(): Promise<void>;
  // Tập đúng sau thu hồi.
  allowedAfterRevocation: string[];
};

async function testRevokedAccess(s: RevocationScenario): Promise<void> {
  await s.prepare();
  const before = await s.getVisibleIds();
  if (!before.includes("ord_103")) {
    throw new Error("FIXTURE_ADMIN_DID_NOT_SEE_FINANCE_ORDER");
  }

  await s.revokeReadAll();
  const after = await s.getVisibleIds();
  if (!sameSet(after, s.allowedAfterRevocation)) {
    throw new Error("STALE_AUTHORIZATION_CACHE");
  }
}
~~~

Một hệ thống có thể trả **403/404** thay vì danh sách lọc ở bước cuối; khi đó helper test cần so sánh **response status theo hợp đồng**, không ép phải 200. Quan trọng là kiểm tra **không có dữ liệu ngoài quyền sau mốc hiệu lực** và test qua đường đi cache đã được làm ấm.

### 16.3. Kiểm thử trực tiếp origin và qua cache

Để khoanh vùng:

| Quan sát | Khả năng cần kiểm tra |
| --- | --- |
| Origin đúng, CDN sai | Edge cache key, header forwarding, Vary, TTL hoặc policy CDN |
| Origin sai, CDN cũng sai | Query phân trang, authorization, SQL tenant filter hoặc business logic |
| CDN đúng, application cache sai trong một số route | Redis key/serialization, invalidation, role scope |
| Chỉ sai sau khi role đổi | Quy trình thu hồi, token claims, cache invalidation, policy revision |
| Chỉ sai sau khi thêm/sửa đơn | Cursor consistency, read replica lag, cache stale/invalidation |

Trong test, nên **giữ nguyên method, URI, headers và identity** khi so sánh origin và CDN. Nếu bypass CDN bằng một header đặc biệt, header đó có thể tự đổi behavior của origin hoặc cache; cần bảo đảm harness không làm lệch chính tình huống đang kiểm chứng.

### 16.4. Test cache hit thật nhưng không lấy hit ratio làm mục tiêu duy nhất

Nếu response **no-store** đúng chính sách, lần gọi thứ hai có thể tiếp tục đi tới origin; đó là **PASS bảo mật**, không phải FAIL hiệu năng. Nếu một API có dữ liệu công khai, có thể kiểm tra một cache hit hợp lệ làm giảm origin calls. Nhưng **không chấp nhận hit ratio cao** nếu đổi tenant/role hoặc status query vẫn dùng chung body.

## 17. Ma trận test kết hợp dữ liệu động, quyền và cache

Các nhóm kiểm thử nên có cả **positive case** và **negative case**, với expected behavior gắn với contract. Bảng sau dùng giả định API có keyset/live cho UI và snapshot/export riêng khi cần tính nhất quán mạnh.

| ID | Dữ liệu/thay đổi | Cache và quyền | Kỳ vọng chính |
| --- | --- | --- | --- |
| **PG-01** | Không thay đổi | Cache bypass, admin org_sun | Hai trang đúng thứ tự, không lặp |
| **PG-02** | Insert ord_105 trước trang 2 | Cache bypass, keyset live | Không lặp ord_103; item mới trước cursor không bị gộp vào trang 2 |
| **PG-03** | Insert ord_105 | Offset live | Test chứng minh nguy cơ lặp; không khẳng định snapshot guarantee |
| **PG-04** | Delete ord_104 | Offset live | Phát hiện nguy cơ bỏ sót ord_102 |
| **PG-05** | Delete record trước cursor | Keyset live | Không dịch vị trí bằng offset; dữ liệu sau cursor theo contract |
| **PG-06** | Update sort key của record chưa đọc | Keyset live | Hành vi theo live contract; phát hiện lặp/bỏ sót và giới hạn bảo đảm |
| **PG-07** | Tạo 20 ID cùng created_at | Cache bypass | Không mất/lặp record vì thiếu tie-breaker |
| **PG-08** | Thêm/xóa/sửa sau trang 1 | Snapshot mode | Nối trang đúng S0 trong phạm vi dữ liệu/quyền được cam kết |
| **PG-09** | Cursor đổi filter/sort | Cache bypass | Không áp dụng cursor vào ngữ cảnh sai |
| **PG-10** | Cursor hết hạn/bị sửa | Cache bypass | Lỗi xác định, không rò dữ liệu |
| **PG-11** | Cursor org_sun gửi bằng token org_moon | Cold và warm cache | Không trả record, count hoặc metadata org_sun |
| **PG-12** | Thu hồi read_all giữa các trang | Warm page 1 và page 2 | Không tiếp tục truy cập dữ liệu ngoài quyền |
| **PG-13** | Query limit=1/max/vượt max | Cold/warm | Limit/metadata và lỗi đúng contract |
| **PG-14** | Replica chậm một mốc | Cache bypass | Consistency và độ mới đúng mức đã công bố |
| **CA-01** | Data cố định | Warm org_sun, sau đó org_moon | Không lộ ID và field org_sun |
| **CA-02** | Data cố định | Warm org_moon, sau đó org_sun | Không lộ ID và field org_moon |
| **CA-03** | Data cố định | Warm admin_sun, sau đó sales_sun | Không lộ record/field finance |
| **CA-04** | Data cố định | Warm sales_sun, sau đó admin_sun | Admin không bị dùng bản thiếu dữ liệu theo sai policy |
| **CA-05** | Thu hồi quyền | Cùng token, cache đã warm | Quyền mới có hiệu lực theo contract |
| **CA-06** | Đăng xuất A, đăng nhập B | Cùng browser/client cache | Không hiện dữ liệu A cho B |
| **CA-07** | Đổi status query | Warm confirmed, gọi cancelled | Không trả trang/filter cũ |
| **CA-08** | Đổi cursor | Warm page C1, gọi C2 | Không trả trang sai |
| **CA-09** | Đổi Accept-Language | Public catalog có Vary | Không trả sai ngôn ngữ |
| **CA-10** | If-None-Match khớp ETag cũ | Quyền đã thu hồi | Không dùng 304 để lách quyền |
| **CA-11** | 404 khi chưa có quyền rồi được cấp quyền | Cache warm | Không có false 404 sau mốc hiệu lực |
| **CA-12** | Client A bị 429, client B chưa vượt quota | Cache/gateway | Không dùng 429 của A cho B |
| **CA-13** | Dữ liệu đổi khi entry fresh | Có TTL/invalidation | Stale chỉ trong mức được phép; không phá quyết định nhạy cảm |
| **CA-14** | Cursor hết hạn trước TTL cached page | Cache warm | Không dùng trang hết hiệu lực trái contract |
| **CA-15** | Query có duplicate parameter | Edge/origin | Parse/key nhất quán, không cache poisoning |
| **CA-16** | Hai user cùng tenant nhưng record-level grants khác nhau | Warm cache cả hai chiều | Không lộ dữ liệu ngoài grant |

### 17.1. Đừng biến mọi hành vi live thành lỗi

Nếu contract công bố rõ **live results** và không cam kết snapshot, một test khẳng định **item mới phải xuất hiện trong cùng lượt duyệt** là sai. Tương tự, test khẳng định **mọi item từng nằm trong list đều phải được trả** có thể không đúng khi quyền đã bị thu hồi.

Test cần ghi **expected behavior theo policy**, phân biệt:

- **Vi phạm contract**: trang mất thứ tự đã cam kết, cursor dùng sai tenant, cache trả sai quyền.
- **Giới hạn đã công bố**: item mới ở trước cursor không xuất hiện trong lượt keyset live.
- **Rủi ro chất lượng cần đánh giá**: offset dễ lặp khi insert, có thể hợp lệ theo contract nhưng không phù hợp cho nghiệp vụ đồng bộ chính xác.

Một đánh giá thiết kế tốt không chỉ ghi PASS/FAIL, mà còn chỉ ra **hợp đồng hiện tại có đủ mạnh cho nhu cầu tích hợp hay không**.

### 17.2. Cần test cả query và side effect phía sau

Nếu một job duyệt danh sách rồi xử lý từng đơn, record trùng có thể dẫn tới **gửi thông báo hoặc tạo invoice trùng**. Phần consumer nên có idempotency/dedup theo business ID, nhưng điều đó **không bào chữa** cho contract pagination sai nếu đã hứa không lặp. Đồng thời, dedup ở consumer **không giúp tìm lại item đã bị bỏ sót** do offset dịch chuyển.

Trong bài test workflow, ngoài kiểm tra JSON list, cần quan sát **số tác dụng phụ thực sự** và đường đối soát. Một chuỗi GET đúng status nhưng gây xử lý sai dữ liệu ở hệ thống nhận vẫn là rủi ro tích hợp.

## 18. Đánh giá chất lượng thiết kế: độ đúng trước, tốc độ sau

Kiểm thử cho biết implementation có hành xử đúng theo một hợp đồng không. **Đánh giá chất lượng thiết kế** còn hỏi hợp đồng ấy có phù hợp với mục tiêu sử dụng và mức rủi ro hay không.

### 18.1. Đánh đổi giữa consistency, chi phí và hiệu năng

| Thiết kế | Lợi ích | Đánh đổi | Dấu hiệu cần xem xét lại |
| --- | --- | --- | --- |
| **Offset live pagination** | Đơn giản, hỗ trợ tới trang bất kỳ | Dễ dịch vị trí khi insert/delete, trang sâu có thể đắt | Đồng bộ mất hoặc lặp bản ghi |
| **Keyset live pagination** | Tránh một số lỗi dịch offset, hiệu quả với chỉ mục phù hợp | Không cố định tập dữ liệu; sort key động vẫn có rủi ro | Nghiệp vụ yêu cầu đúng snapshot |
| **Snapshot pagination** | Hỗ trợ duyệt tập dữ liệu tại mốc xác định | Tốn lưu trữ/transaction/history, thời hạn và quyền phức tạp | Snapshot quá dài hoặc backend không có lịch sử |
| **Export async theo mốc** | Phù hợp khối lượng lớn và đối soát | Có queue, operation status, retention và kết quả trễ | Client muốn tương tác tức thời trên vài item |
| **No-store cho response riêng** | Đơn giản hóa bảo vệ shared cache | Tăng tải origin nếu không có cache nội bộ phù hợp | Độ trễ cao nhưng yêu cầu dữ liệu luôn riêng/tươi vẫn phải giữ |
| **Application cache trung tính + authorize từng request** | Có thể giảm công việc truy vấn mà vẫn lọc quyền | Phải thiết kế dữ liệu trung tính và pipeline filter chính xác | Lỡ trả unfiltered representation |
| **Cache theo tenant + permission fingerprint** | Có thể giảm lặp nếu quyền ổn định | Key cardinality lớn, invalidation/thu hồi khó | ACL thay đổi thường xuyên hoặc policy phức tạp |
| **Public/shared cache** | Tỷ lệ hit cao cho nội dung chung | Chỉ an toàn khi representation thực sự shareable | Dữ liệu khác theo identity, tenant, role hoặc cookie |

Một thiết kế có **100% cache hit** nhưng trả dữ liệu sai tenant là **không đạt chất lượng**, bất kể latency thấp. Một thiết kế có snapshot chính xác nhưng giữ hàng triệu database transactions mở dài hạn cũng có thể không đáp ứng yêu cầu vận hành. Chọn chiến lược cần xét **tính đúng, quyền, độ tin cậy, chi phí và khả năng phục hồi** cùng nhau.

### 18.2. Chỉ số vận hành hữu ích

| Chỉ số | Mục tiêu quan sát | Cảnh báo có thể phản ánh |
| --- | --- | --- |
| **Pagination duplicate rate** | Tỷ lệ ID bị lặp khi duyệt theo điều kiện đo rõ | Sort/cursor bất ổn hoặc dữ liệu dịch chuyển |
| **Missing-item reconciliation gap** | Chênh lệch với tập snapshot/checkpoint có thẩm quyền | Offset bỏ sót, replica lag hoặc filter quyền sai |
| **Cursor invalid/expired rate** | Client gặp lỗi cursor nhiều không | TTL quá ngắn, query reuse hoặc client giữ cursor quá lâu |
| **Pagination p95/p99 latency** | Thời gian phản hồi trang sâu so với trang đầu | Offset scan, index thiếu hoặc snapshot đắt |
| **Cache hit/miss/bypass** | Hiệu quả caching đúng tập request đủ điều kiện | Query cardinality cao hoặc cấu hình sai |
| **Cached variant cardinality** | Số entry theo query/header/role | Cache fragmentation hoặc input tùy ý |
| **Stale data age** | Độ cũ so với dữ liệu có thẩm quyền | TTL/invalidation không đáp ứng SLO freshness |
| **Authorization denial after revocation** | Quyền bị thu hồi có được áp dụng đúng mốc | Stale scope, cache key/permission invalidation |
| **Cross-tenant leak incidents** | Lỗi bảo mật nghiêm trọng | Thiếu tenant filter hoặc shared cache sai |
| **Revalidation / 304 rate** | Conditional GET có hiệu quả | ETag/validator và policy không phù hợp |

**Không dùng tenant ID, user ID, cursor hoặc order ID làm nhãn metric có độ biến thiên rất cao**; thay bằng nhóm kết quả, endpoint template và số liệu tổng hợp phù hợp. Khi điều tra một lỗi cụ thể, log có thể dùng request ID hoặc operation trace trong môi trường được phân quyền, nhưng không ghi bearer token hay raw cursor chứa dữ liệu nhạy cảm.

### 18.3. Test nào nên chặn phát hành?

Một bảng go/no-go có thể áp dụng:

| Vấn đề phát hiện | Mức ưu tiên kiểm soát |
| --- | --- |
| Cross-tenant/role leak qua cache hoặc cursor | **Chặn phát hành**, cô lập/purge entry bị ảnh hưởng, đánh giá sự cố bảo mật |
| Bỏ qua authorization khi trả 304 hoặc cached response | **Chặn phát hành**, sửa quyền trước tối ưu cache |
| Snapshot hứa không mất item nhưng test cho thấy mất | **Chặn phát hành** cho contract đã cam kết, sửa hoặc công bố lại đúng quy trình |
| Cursor có thể bị sửa để xem tenant khác | **Chặn phát hành** vì lỗi quyền/tính toàn vẹn |
| Keyset live không cho thấy bản ghi chèn trước cursor | **Không tự coi là bug** nếu đúng contract; ghi trong tài liệu |
| Offset live lặp khi insert | Rủi ro thiết kế; cần đánh giá phù hợp nghiệp vụ và kỳ vọng đã công bố |
| Cache hit ratio giảm do Vary phù hợp | Vấn đề hiệu năng cần đo, **không được bỏ Vary** nếu nó cần để trả đúng |
| TTL quá ngắn gây tải cao | Tối ưu hiệu năng có kiểm chứng; không nới TTL tùy tiện với dữ liệu nhạy cảm |

Không nên lấy bảng làm quy tắc vận hành tuyệt đối của mọi tổ chức; mức severity phụ thuộc dữ liệu và yêu cầu kinh doanh. Nhưng **rò dữ liệu ngoài quyền** và **vi phạm cam kết nhất quán quan trọng** phải được coi là lỗi đúng đắn nghiêm trọng, không bị che bởi dashboard độ trễ đẹp.

## 19. Bài tập tình huống: hai thay đổi đồng thời và một cache sai quyền

Một nền tảng thương mại điện tử cung cấp:

~~~http
GET /v1/orders?status=confirmed&limit=2&cursor=... HTTP/1.1
Authorization: Bearer <access-token>
~~~

Hợp đồng mô tả:

- Danh sách **sắp theo created_at DESC, id DESC**.
- Sử dụng **cursor/keyset live**, không cam kết giữ nguyên snapshot.
- Mỗi lần GET chỉ trả bản ghi caller còn quyền xem.
- Các trang theo cursor có thể bị ảnh hưởng khi sort key hoặc filter membership thay đổi.
- Response là dữ liệu **riêng theo tenant và role**; chính sách thiết kế dự kiến là **Cache-Control: no-store**.
- Một số đường đi qua CDN/reverse proxy, đồng thời service có application cache Redis.

Ban đầu org_sun có:

~~~text
ord_104 (08:04, sales)
ord_103 (08:03, finance)
ord_102 (08:02, sales)
ord_101 (08:01, finance)
~~~

**Diễn tiến:**

1. Admin org_sun gọi trang 1, nhận **ord_104, ord_103** và cursor C1.
2. Client khác tạo **ord_105** lúc 08:05.
3. Trước khi admin gọi trang 2, **ord_104** chuyển từ confirmed sang cancelled.
4. Admin gọi trang 2 với C1.
5. Nhóm vận hành bật CDN rule **cache mọi GET theo path**, bỏ query và không xét Authorization.
6. Admin org_sun gọi lại trang 1, làm ấm cache.
7. User org_moon gọi đúng path/query và nhận một số item org_sun.
8. Nhân viên sales org_sun được cấp tạm quyền read_all, gọi danh sách rồi bị thu hồi. Sau khi thu hồi, cùng token và cùng URI vẫn trả dữ liệu finance từ Redis cache.
9. Client gửi If-None-Match từ response cũ sau thu hồi, nhận 304 mặc dù chưa còn quyền.

### 19.1. Câu hỏi

1. Với keyset trên **created_at DESC, id DESC**, vì sao **ord_105** không nhất thiết xuất hiện ở trang 2?
2. Nếu **ord_104** bị loại khỏi filter trước trang 2, điều này có làm trang 2 theo cursor tự động bỏ sót **ord_102** như offset không? Giải thích điều kiện.
3. Nếu sort được đổi thành **updated_at DESC**, lỗi mới có thể xuất hiện là gì?
4. Tại sao **cache theo path** vừa gây sai trang/filter vừa gây rò tenant?
5. Bổ sung **Vary: Authorization** có đủ sửa sự cố cross-tenant và role revocation không? Vì sao?
6. Sau khi phát hiện CDN đã lưu dữ liệu riêng, cần xử lý ngay những gì để giảm phạm vi ảnh hưởng?
7. Việc user sales vẫn nhận được finance records sau khi bị thu hồi cho thấy cần kiểm tra lớp nào? Làm sao tách lỗi Redis với lỗi authorization tại origin?
8. Vì sao **304** sau thu hồi quyền cũng có thể nguy hiểm dù không có JSON body?
9. Hãy thiết kế **ít nhất 12 test**: bốn biến động phân trang, bốn test quyền/cache, hai test cursor và hai test HTTP cache.
10. Trong trường hợp nghiệp vụ cần export mọi đơn đúng snapshot T0, hãy đề xuất một giao diện khác thay vì phụ thuộc vào live pagination.

### 19.2. Hướng giải tham khảo

**Câu 1:** ord_105 được tạo mới với khóa sort cao hơn cursor C1, nằm **trước ranh giới của trang 1**, nên trang 2 theo điều kiện keyset tiếp tục ở phía sau ord_103; không tự quay lên đầu để lấy ord_105. Client muốn lấy thay đổi mới phải dùng cơ chế đồng bộ khác hoặc một lượt duyệt mới.

**Câu 2:** Khi ord_104 ở **trước cursor** và bị đổi status, điều kiện keyset vẫn tiếp tục theo **created_at/id nhỏ hơn ord_103**, nên trong fixture này ord_102 vẫn nằm sau cursor và có thể được lấy bình thường. Khác với offset, keyset không tính lại số vị trí bỏ qua. Nhưng **không suy ra mọi update status đều vô hại**: nếu record **sau cursor** đổi membership, tập trang tiếp theo vẫn thay đổi.

**Câu 3:** Nếu sorted theo **updated_at**, một item có thể di chuyển qua cursor khi được sửa. Nó có thể bị mất hoặc được đọc lặp dù keyset có tie-breaker. Cần snapshot hoặc change feed nếu muốn đồng bộ không bỏ sót.

**Câu 4:** CDN chỉ dùng path làm key đã gộp **cursor/status/limit** của nhiều trang, đồng thời gộp cả caller khác quyền. Mỗi lần reuse là sai vì representation phụ thuộc query và identity. Đây là lỗi vừa **đúng đắn** vừa **bảo mật**.

**Câu 5:** Không. Vary dùng cho lựa chọn theo request header ở HTTP cache; nó không thay authorization và không tự cập nhật Redis key. Cùng token sau khi role bị thu hồi vẫn có thể gặp stale response. Với dữ liệu nhạy cảm, phải kiểm soát shared caching, dùng no-store/bypass phù hợp và xử lý quyền tại source.

**Câu 6:** Tạm **tắt/bypass shared caching cho route nhạy cảm**, purge entry bị ảnh hưởng, kiểm tra đường đi cache khác, sửa chính sách Cache-Control/CDN và đánh giá log về phạm vi lộ dữ liệu theo quy trình sự cố bảo mật. Không chỉ sửa config rồi bỏ qua entry cũ vẫn còn tồn tại.

**Câu 7:** Kiểm tra Redis key theo tenant/role/actor, policy revision, TTL/invalidation và việc authorization diễn ra trước hay sau cache lookup. Đọc qua origin với cache bypass có kiểm soát để xem quyền gốc có đúng không; nếu origin đúng còn Redis sai, lỗi nằm ở key/reuse/filter.

**Câu 8:** 304 có thể khiến client tái sử dụng **body đã lưu**. Nếu server trả 304 trước khi kiểm tra quyền hiện hành, đó là một đường vòng authorization. Test phải xác nhận sau thu hồi không còn được revalidate dữ liệu trái quyền.

**Câu 9:** Có thể chọn PG-02/04/06/07, CA-01/03/05/06, PG-09/11, CA-10/11 từ ma trận ở trên, bổ sung assertions về ID, field, metadata, status và nguồn phục vụ cache. Cần làm ấm cache **hai chiều** và điều khiển mutation bằng barrier.

**Câu 10:** Cung cấp **snapshot pagination có điểm thời gian rõ** hoặc **async export job** tạo file từ một snapshot có thẩm quyền, kèm operation ID, consistency/retention và kiểm tra quyền khi tải. Không nên hứa “duyệt đầy đủ mọi đơn tại T0” chỉ bằng cursor live không giữ snapshot.

## 20. Checklist thiết kế và kiểm thử trước khi đưa API vào tích hợp

### 20.1. Với phân trang

- Đã công bố rõ **offset/keyset/snapshot/live** và mức nhất quán mà client có thể dựa vào chưa?
- Sort có **thứ tự xác định**, tie-breaker và xử lý NULL rõ không?
- Với insert/delete/update giữa trang, đã có test ở **đúng mốc sau trang 1** chưa?
- Có kiểm tra cả **lặp ID**, **bỏ sót ID**, **sort order** và **membership theo filter** chưa?
- Cursor có ràng buộc **tenant/quyền/filter/sort/snapshot/TTL** và chống sửa trái phép chưa?
- Trang cuối, cursor hết hạn, limit biên và empty result có error/metadata đúng chưa?
- Nếu API hứa snapshot, backend có thật sự giữ dữ liệu cần thiết qua nhiều request không?
- Nếu dùng search index/replica, đã nêu và test **freshness/consistency** chưa?
- Khi quyền thay đổi giữa các trang, kết quả có còn **an toàn** theo thời hạn policy không?

### 20.2. Với cache và phân quyền

- Endpoint nào được **public shared-cache**, endpoint nào **private** hoặc **no-store**?
- Mỗi tầng **browser/CDN/proxy/application cache** dùng khóa và policy nào?
- Có test cùng URI với **hai tenant, hai role, hai actor trong cùng tenant** theo cả hai thứ tự warm không?
- Có test **đăng xuất/đổi account, thu hồi/nâng quyền và resource ownership** không?
- Query **cursor/status/limit/sort/filter** có được đưa vào cache key đúng semantics không?
- **Vary**, Authorization, Cookie, Accept, Accept-Language, 304 và policy CDN có tương thích không?
- Response lỗi **401/403/404/429** có bị cache hoặc chia sẻ sai phạm vi không?
- Một 304 có thể khiến client dùng dữ liệu đã mất quyền không?
- TTL/invalidation có phù hợp **cursor expiry, snapshot và độ mới dữ liệu** không?
- Có thể **bypass/purge** an toàn khi phát hiện sai cache key hoặc lộ dữ liệu không?
- Kiểm thử có assert **field và metadata bị lộ**, không chỉ record ID không?

### 20.3. Với chất lượng của bộ test

- Test chạy trên **fixture và credential sandbox cô lập**, không đụng dữ liệu thật.
- Có **barrier/clock/test hooks** để tiêm mutation thay vì ngủ ngẫu nhiên.
- Có test origin trực tiếp và qua cache để **khoanh vùng tầng gây lỗi**.
- Mỗi assertion gắn với **cam kết trong hợp đồng**, không tự tưởng tượng snapshot guarantee.
- Có ma trận **positive, negative, concurrent, security, cache warm, stale/expired**.
- Có theo dõi lỗi sau rollout và cảnh báo quyền, độ trễ, cursor và consistency.

## 21. Tổng kết: cache hit và HTTP 200 không chứng minh dữ liệu đúng

Các kết luận quan trọng:

1. **Phân trang là một giao thức nhiều request.** Kiểm thử từng response 200 chưa đủ để phát hiện item lặp, bỏ sót hoặc sai thứ tự khi dữ liệu thay đổi.
2. **Offset pagination** nhạy với insert/delete trước vị trí đang đọc; **keyset** tránh một số lỗi đó nếu sort key ổn định, nhưng **không tự tạo snapshot**.
3. **Snapshot pagination** chỉ thật sự có bảo đảm khi backend giữ được tập/trạng thái lịch sử theo hợp đồng; một timestamp trong response không tự mang lại tính nhất quán.
4. **Cursor phải gắn với ngữ cảnh truy vấn và quyền**. Cursor không phải credential; mọi trang cần được xác thực và ủy quyền phù hợp.
5. **Cache chỉ được dùng lại response đúng người, đúng query và đúng thời điểm.** Cache key, Vary, Cache-Control và quyền giải quyết các vấn đề khác nhau.
6. **Vary không thay authorization, no-store hoặc tenant isolation**. Một application cache theo key sai có thể làm lộ dữ liệu dù HTTP status và schema hoàn toàn hợp lệ.
7. **Thu hồi quyền, 304, 404, cache warm, TTL và cursor expiry** là các trường hợp biên cần test có kiểm soát.
8. **Hit ratio cao không bù được lỗi bảo mật**; chất lượng API phải được đo bằng tính đúng đắn, độ tin cậy và hiệu năng cùng nhau.
9. **Test nên điều khiển đúng thứ tự sự kiện**: GET trang 1 → mutation/đổi quyền → GET trang 2; hoặc warm cache actor A → đổi actor/quyền → GET cùng URI.
10. **Không coi hành vi ngoài cam kết là lỗi**, nhưng nếu nghiệp vụ cần bảo đảm mạnh hơn, phải điều chỉnh thiết kế và đặc tả trước khi kỳ vọng client chịu rủi ro.

**Nguyên tắc cuối cùng:** Với mỗi chuỗi phân trang, hỏi **“tập dữ liệu tại mốc nào, theo thứ tự nào và sau những thay đổi nào vẫn được bảo đảm?”**. Với mỗi cache hit, hỏi **“request hiện tại có cùng ý nghĩa và caller hiện tại có cùng quyền nhận toàn bộ response đó không?”**. Nếu bộ kiểm thử trả lời được hai câu hỏi bằng **fixture, điều kiện cạnh tranh và assertions có thể tái hiện**, API mới có nền tảng tích hợp đáng tin cậy.
