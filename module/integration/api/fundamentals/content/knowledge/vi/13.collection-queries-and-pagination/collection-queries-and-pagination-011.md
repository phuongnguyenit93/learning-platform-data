# Tính nhất quán khi duyệt nhiều trang và nguy cơ bỏ sót hoặc trùng bản ghi

## 1. Một danh sách có thể thay đổi ngay khi client đang đọc

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API là **hợp đồng giao tiếp giữa các hệ thống**. Với API danh sách, hợp đồng không chỉ quy định `GET`, bộ lọc, thứ tự và kích thước trang; nó còn phải mô tả **điều gì xảy ra nếu dữ liệu thay đổi trong lúc consumer đang duyệt từ trang đầu đến trang cuối**.

Giả sử một dịch vụ kế toán cần duyệt các đơn hàng để đối soát:

~~~http
GET /v1/orders?status=paid&limit=2&offset=0 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Hệ thống trả hai bản ghi đầu tiên, sau đó client yêu cầu trang kế. Trong khoảng thời gian giữa hai request, người dùng có thể tạo đơn mới, hủy đơn, sửa thời điểm hoặc thay đổi trạng thái thanh toán. Kết quả: **trang thứ hai không còn là phần tiếp theo của chính danh sách mà trang đầu đã nhìn thấy**.

Các hậu quả thường gặp:

- **Trùng bản ghi:** cùng một ID xuất hiện ở hai trang; consumer nhập hoặc xử lý lặp.
- **Bỏ sót bản ghi:** một ID thuộc tập dữ liệu cần duyệt không xuất hiện ở trang nào.
- **Đọc không nhất quán:** trường dữ liệu hoặc bộ lọc phản ánh nhiều thời điểm khác nhau.
- **Không có điểm kết thúc ổn định:** dữ liệu mới liên tục thêm khiến tiến trình duyệt kéo dài hoặc thay đổi.
- **Đếm sai:** `totalCount` lấy ở trang đầu không còn phản ánh số bản ghi khi đọc trang cuối.

**Thông điệp chính:** Phân trang giải quyết vấn đề **chia kết quả thành những phần nhỏ**. Nó **không tự bảo đảm** duyệt toàn bộ một tập dữ liệu nhất quán. Muốn có bảo đảm phải chọn chiến lược sắp xếp, cursor, mức nhất quán và cách phục hồi phù hợp.

### Hợp đồng cần trả lời những câu hỏi nào?

1. **Tập dữ liệu mục tiêu** là tại thời điểm nào: thời điểm bắt đầu, dữ liệu đang sống hay một phiên bản được cố định?
2. **Thứ tự** có ổn định và phân biệt được hai bản ghi có cùng giá trị khóa sắp xếp không?
3. **Cursor** xác định vị trí trong danh sách hay chỉ là một offset thay tên?
4. **Record được thêm/xóa/sửa** giữa các request có thể xuất hiện, biến mất, hoặc lặp lại không?
5. **Client phát hiện và xử lý** thiếu/trùng như thế nào, nhất là khi mỗi item có tác dụng phụ?
6. API có cần **snapshot consistency**, hay chấp nhận kết quả best-effort để đổi lấy hiệu năng và độ trễ thấp hơn?

## 2. Ba loại tính nhất quán cần phân biệt

Trong thực tế, từ “nhất quán” dễ bị dùng lẫn cho ba khái niệm:

| Loại | Câu hỏi trọng tâm | Ví dụ |
| --- | --- | --- |
| **Thứ tự ổn định (deterministic order)** | Với cùng dữ liệu, các bản ghi có một thứ tự xác định không? | `ORDER BY created_at DESC, id DESC` |
| **Ổn định vị trí duyệt (traversal stability)** | Thay đổi trước vị trí đã duyệt có làm trang tiếp theo bị dịch và trùng/bỏ sót không? | Keyset cursor dựa trên khóa cuối đã đọc |
| **Snapshot consistency** | Tất cả trang có phản ánh cùng một phiên bản/tập bản ghi tại một thời điểm logic không? | Đọc từ một snapshot/point-in-time được duy trì |

**Có thứ tự ổn định chưa đủ để có snapshot consistency.** Keyset giúp kháng hiện tượng offset drift trong một số tình huống, nhưng không tự đóng băng dữ liệu. Snapshot đúng nghĩa còn cần cơ chế lưu trữ/đọc có thể truy vấn lại cùng phiên bản dữ liệu.

### 2.1. Một số mức cam kết thường gặp

| Chính sách API | Cam kết có thể công bố | Đánh đổi |
| --- | --- | --- |
| **Live pagination / best effort** | Mỗi trang là kết quả của truy vấn tại thời điểm trang đó được phục vụ | Đơn giản, dữ liệu mới; có thể trùng/bỏ sót khi thay đổi |
| **Keyset trên khóa bất biến** | Duyệt theo một thứ tự định danh ổn định; thay đổi trước cursor ít làm dịch vị trí | Hiệu quả, nhưng tập lọc và các trường có thể thay đổi |
| **Snapshot pagination** | Các trang truy xuất cùng một tập/phiên bản dữ liệu theo thời điểm logic đã cam kết | Cần snapshot token, lưu phiên bản, TTL hoặc tài nguyên bổ sung |
| **Export/job cố định** | Tạo một kết quả xuất dữ liệu bền vững rồi tải từng phần | Có chi phí lưu trữ/xử lý và thời gian chuẩn bị |
| **Incremental sync/change feed** | Theo dõi các thay đổi kể từ checkpoint, gồm cả xóa nếu cần | Cần cơ chế sự kiện/version/tombstone và deduplication |

**Lựa chọn phải xuất phát từ nhu cầu:** một màn hình xem danh sách có thể chấp nhận live results, trong khi đối soát giao dịch hoặc xuất dữ liệu phục vụ kiểm toán thường cần định nghĩa chặt chẽ hơn về tập bản ghi.

## 3. Offset pagination và hiện tượng dịch trang

**Offset pagination** thường dùng tham số `limit` và `offset` hoặc `page`:

~~~http
GET /v1/orders?sort=-createdAt&limit=2&offset=0 HTTP/1.1
~~~

~~~http
GET /v1/orders?sort=-createdAt&limit=2&offset=2 HTTP/1.1
~~~

Ở một truy vấn quan hệ, ý tưởng tương ứng:

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT 2 OFFSET 2;
~~~

Offset chỉ nói **bỏ qua N hàng đầu của kết quả truy vấn hiện tại**. Nó **không mang nghĩa “tiếp tục sau bản ghi B mà tôi vừa đọc ở trang trước”**.

### 3.1. Trùng bản ghi khi có insert ở đầu danh sách

Giả sử thứ tự ban đầu:

~~~text
Thời điểm T1:
Vị trí:     0   1   2   3   4   5
Bản ghi:    A   B   C   D   E   F

Trang 1: limit=2, offset=0
Client nhận: [A, B]
~~~

Trước khi gọi trang 2, một đơn mới X được thêm vào đầu:

~~~text
Thời điểm T2:
Vị trí:     0   1   2   3   4   5   6
Bản ghi:    X   A   B   C   D   E   F

Trang 2: limit=2, offset=2
Client nhận: [B, C]
~~~

**B bị lặp**: trang đầu đã có B, trang sau lại có B. Cả hai truy vấn đều có thể hoàn toàn đúng theo `OFFSET` và `ORDER BY`; lỗi nằm ở **giả định của consumer rằng offset vẫn chỉ cùng vị trí sau biến động**.

### 3.2. Bỏ sót bản ghi khi có delete ở đầu danh sách

Cũng từ danh sách ban đầu:

~~~text
Thời điểm T1:
A   B   C   D   E   F
Trang 1 -> [A, B]

Giữa hai trang, A bị xóa.

Thời điểm T2:
B   C   D   E   F
Trang 2: offset=2 -> [D, E]
~~~

**C bị bỏ sót**: ban đầu C nằm ở vị trí tiếp theo sau B, nhưng khi A biến mất, C chuyển lên offset 1. Trang 2 bỏ qua hai hàng đầu của danh sách mới, tức là bỏ qua cả C.

### 3.3. Chỉ cần thay đổi bộ lọc cũng đủ gây dịch trang

Không cần tạo hay xóa bản ghi vật lý. Nếu API lọc `status=paid`, một đơn từ `pending` đổi sang `paid` có thể **chèn vào danh sách kết quả**; đơn từ `paid` chuyển sang `refunded` có thể **rời tập kết quả**. Với offset, vị trí trang thay đổi tương tự insert/delete.

### 3.4. Vì sao `totalCount` không giải quyết được?

Ngay cả khi trang đầu trả:

~~~json
{"totalCount":6,"items":[{"id":"A"},{"id":"B"}]}
~~~

thì trang tiếp theo có thể được truy vấn khi tổng đã thành 5 hoặc 7. Một con số tổng **không khóa tập kết quả**. Nếu client đọc đúng sáu item nhưng có trùng một ID và thiếu một ID khác, kiểm tra số lượng đơn thuần cũng có thể cho kết quả giả.

### 3.5. Offset vẫn có chỗ dùng

Offset thuận tiện cho:

- Giao diện bảng dữ liệu nhỏ hoặc ít thay đổi.
- Người dùng muốn nhảy tới một trang gần bất kỳ.
- Tập dữ liệu được cố định hoặc truy vấn từ một snapshot có bảo đảm.
- Báo cáo nội bộ không yêu cầu bảo đảm duyệt chính xác mọi ID.

Nhưng với danh sách lớn, `OFFSET` sâu thường tốn tài nguyên vì hệ quản trị phải đi qua/bỏ qua nhiều hàng. Điều này phụ thuộc database, chỉ mục và query plan; cần đo thực tế.

**Không dùng offset mặc định cho luồng đồng bộ đầy đủ cần hạn chế bỏ sót/trùng bản ghi khi dữ liệu thay đổi liên tục.**

## 4. Thứ tự xác định: điều kiện nền tảng của mọi chiến lược

Trước khi nói cursor, phải định nghĩa **thứ tự toàn phần (total order)**: bất kỳ hai bản ghi khác nhau trong tập đều phải có thể phân biệt vị trí.

### 4.1. Sắp theo timestamp một mình là chưa đủ

Ví dụ:

~~~sql
ORDER BY created_at DESC
~~~

Hai đơn có thể có cùng `created_at` do tạo trong cùng mili giây hoặc timestamp có độ phân giải thấp. Database không nhất thiết trả hai hàng cùng khóa theo thứ tự giống nhau ở mọi request. Trang có thể lặp/bỏ sót **ngay cả khi dữ liệu không đổi** nếu hệ thống cắt trang giữa nhóm có khóa trùng.

Nên có khóa phụ **duy nhất và ổn định**:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

Nếu `id` là duy nhất, cặp `(created_at, id)` tạo thứ tự phân biệt được mọi hàng trong tập.

### 4.2. Định nghĩa chiều sort, xử lý null và tie-breaker

Hợp đồng cần mô tả:

| Yếu tố | Ví dụ | Vì sao quan trọng |
| --- | --- | --- |
| Khóa chính | `createdAt` | Xác định mục đích sắp xếp |
| Chiều | `DESC` | Cursor so sánh theo chiều đúng |
| Tie-breaker | `id DESC` | Phân biệt các hàng cùng `createdAt` |
| Null handling | Không cho `createdAt` null, hoặc quy tắc rõ | Null ordering có thể khác giữa backend |
| Collation | Quy tắc so sánh chuỗi nếu sort theo tên | Locale/case có thể làm thay thứ tự |
| Stability | `createdAt` và `id` không đổi khi cập nhật | Khóa di chuyển làm thay vị trí đã duyệt |

**Sort ổn định phải được triển khai ở server**, không thể chỉ nói “client tự sắp xếp kết quả trang”. Client không nhìn toàn bộ tập dữ liệu nên không thể sửa thứ tự phân trang đã sai.

### 4.3. Sắp xếp theo dữ liệu có thể sửa là rủi ro đặc biệt

`updatedAt DESC` thuận tiện để hiển thị item mới sửa. Nhưng khi đang duyệt, một item có thể được cập nhật và **nhảy lên đầu**, làm vị trí trong sort thay đổi. Ngay cả keyset cursor cũng không bảo đảm không bỏ sót mọi item nếu dùng **khóa sắp xếp có thể đổi**.

Với đồng bộ, có thể cần **change feed** hoặc snapshot; với UI thì hiển thị gần đúng và refresh thường đủ.

## 5. Keyset/cursor pagination: tiếp tục sau một khóa, không sau offset

**Keyset pagination** (còn gọi là seek pagination) dùng giá trị sắp xếp của phần tử cuối đã đọc làm ranh giới cho trang sau.

Ví dụ thứ tự giảm dần:

~~~text
A(10:05, ID=9)
B(10:04, ID=8)
C(10:03, ID=7)
D(10:02, ID=6)
E(10:01, ID=5)
~~~

Trang 1 trả A, B. Cursor ứng với **khóa của B**. Trang sau truy vấn các bản ghi có khóa **nhỏ hơn khóa B** theo cùng thứ tự, nên nhận C, D.

### 5.1. SQL minh họa

Trang đầu:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'paid'
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
~~~

Trang sau, dựa trên khóa cuối của trang trước:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'paid'
  AND (
    created_at < :last_created_at
    OR (created_at = :last_created_at AND id < :last_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
~~~

Điều kiện so sánh này tương ứng với **sort giảm dần trên cả timestamp và ID**. Với sort tăng dần, null ordering, mixed directions hoặc collation phức tạp, predicate phải thay đổi phù hợp; không được sao chép mù quáng.

`page_size_plus_one` là kỹ thuật hỏi **limit + 1** để xem còn hàng sau trang hiện tại hay không, rồi chỉ trả tối đa `limit` item. Ví dụ nếu page size = 2, query tối đa 3 hàng; khi nhận 3, server trả hai hàng và biết **có ít nhất một hàng phía sau tại thời điểm query**.

### 5.2. Response API với opaque cursor

~~~http
GET /v1/orders?status=paid&sort=-createdAt&limit=2 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"ORD-19","createdAt":"2026-11-27T10:05:00Z","status":"paid"},
    {"id":"ORD-18","createdAt":"2026-11-27T10:04:00Z","status":"paid"}
  ],
  "page": {
    "limit": 2,
    "nextCursor": "opaque-cursor-token",
    "hasMore": true
  }
}
~~~

Client tiếp tục:

~~~http
GET /v1/orders?status=paid&sort=-createdAt&limit=2&cursor=opaque-cursor-token HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

`nextCursor` là **chuỗi không công bố cấu trúc bên trong**. Client phải dùng **nguyên văn** token do server trả, qua URL encoding đúng quy tắc, và không tự suy diễn timestamp hay sửa ID trong token.

**Cursor không bắt buộc phải là Base64 của khóa cuối.** Server có thể ký token, mã hóa hoặc lưu state phía server. Điều cần công bố là **cách sử dụng, thời hạn, phạm vi và lỗi của cursor**.

## 6. Keyset chống được gì, và không chống được gì?

### 6.1. Insert trước vị trí đã duyệt

Ban đầu:

~~~text
Thứ tự DESC: [A, B, C, D, E]
Trang 1: [A, B]
Cursor: sau B
~~~

Nếu thêm X **trước B**:

~~~text
Danh sách mới: [X, A, B, C, D, E]
Truy vấn tiếp sau B: [C, D]
~~~

**Không lặp B** do vị trí offset bị đẩy xuống. Đây là lợi ích rõ ràng so với offset.

Nhưng X mới **không xuất hiện** trong lần duyệt đang đi xuống phía sau B. Điều đó có thể:

- **Hợp lý** nếu ý định là duyệt các bản ghi đã nằm trước thời điểm bắt đầu.
- **Không phù hợp** nếu client kỳ vọng thấy mọi đơn mới được tạo trong lúc duyệt.

Muốn có tiêu chí “không bỏ sót mọi thay đổi mới”, cần mô hình **đồng bộ incremental/change feed** hoặc các vòng quét với checkpoint, không chỉ dùng keyset.

### 6.2. Delete trước vị trí đã duyệt

Nếu A bị xóa sau khi trang 1 trả [A, B], keyset tiếp tục với khóa **sau B**. C vẫn nằm sau B và không bị bỏ sót **chỉ vì A biến mất**. Cursor không phụ thuộc offset của danh sách mới.

Tuy nhiên, nếu chính C bị xóa trước khi trang 2 được đọc, trang 2 tất nhiên không thể trả C từ nguồn live hiện tại. Keyset **không khôi phục một hàng đã bị xóa**.

### 6.3. Thay đổi khóa sắp xếp gây trùng hoặc bỏ sót

Giả sử đang sort `updatedAt DESC`:

~~~text
Trang 1: [A(updated=10:00), B(updated=09:00)]
Cursor = 09:00 / B
Trang kế dự kiến: C(08:00), D(07:00)
~~~

Trước khi đọc trang 2, C được cập nhật thành `11:00` và nhảy **lên trước cursor**:

~~~text
Thứ tự mới: C(11:00), A(10:00), B(09:00), D(07:00)
Truy vấn sau B -> [D, ...]
~~~

**C bị bỏ sót** trong lượt duyệt, dù không có thao tác xóa. Ngược lại, một bản ghi đã trả có thể bị đổi khóa và di chuyển xuống sau cursor, làm nó xuất hiện **thêm lần nữa**.

**Keyset không tạo snapshot.** Nó chỉ dùng một ranh giới thứ tự; nếu khóa thay đổi, bản ghi có thể vượt qua ranh giới.

### 6.4. Thay đổi điều kiện lọc

Nếu query lọc `status=paid`, một đơn đang `pending` chuyển sang `paid` **sau khi client đã qua vị trí khóa của nó**, nó có thể không xuất hiện. Một đơn rời tập `paid` sẽ không còn được trả ở các trang sau.

Ngay cả khi sắp bằng `createdAt` bất biến, **tập kết quả thay đổi** vì trạng thái lọc có thể đổi. Keyset kháng offset drift, nhưng không cam kết tập thành viên ổn định.

### 6.5. Chỉ mục và unique tie-breaker

Keyset thường hiệu quả khi có chỉ mục phù hợp với **tenant/filter + sort keys**, nhưng cần đo query plan. Nếu `created_at` không duy nhất mà cursor chỉ chứa timestamp, các hàng có cùng thời điểm có thể bị bỏ sót. Cursor phải chứa **đủ khóa định vị duy nhất**, ví dụ `(created_at, id)`.

## 7. Snapshot pagination: mọi trang cùng nhìn một phiên bản logic

Khi nghiệp vụ yêu cầu duyệt một tập chính xác tại thời điểm T, một **snapshot consistency contract** là lựa chọn phù hợp hơn.

Ví dụ:

> Mọi trang của một phiên duyệt dùng chung một snapshot được thiết lập khi lấy trang đầu. Các bản ghi được tạo, sửa hoặc xóa sau snapshot không làm thay đổi tập kết quả và representation của phiên duyệt đó, trong phạm vi các trường được cam kết.

### 7.1. Chuỗi trao đổi

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant A as Orders API
    participant S as Snapshot Store
    C->>A: GET /orders?limit=2&consistency=snapshot
    A->>S: Tạo/mở snapshot tại T0
    S-->>A: snapshotId = S-91
    A-->>C: items[A,B], nextCursor K1, snapshotId S-91
    Note over C: Dữ liệu live vẫn có thể thay đổi
    C->>A: GET /orders?cursor=K1
    A->>S: Đọc snapshot S-91 sau khóa B
    S-->>A: items[C,D]
    A-->>C: items[C,D], nextCursor K2
    C->>A: GET /orders?cursor=K2
    A->>S: Đọc snapshot S-91 sau khóa D
    S-->>A: items[E,F]
    A-->>C: items[E,F], nextCursor=null
~~~

Snapshot có thể được triển khai bằng:

- Cơ chế **MVCC/time travel/AS OF** của data store khi hỗ trợ truy cập lại phiên bản đã chốt.
- Một **point-in-time search context** được hệ thống tìm kiếm quản lý trong thời hạn cho phép.
- Bản **materialized result** gồm tập ID và/hoặc dữ liệu đã được lưu để các trang sau truy xuất.
- Một **export job** tạo file hoặc tập kết quả cố định rồi cho client tải theo phần.

**Không nên mặc định giữ một database transaction đang mở xuyên nhiều request HTTP của người dùng.** Điều đó có thể giữ lock/phiên bản, tiêu thụ connection và tài nguyên quá lâu. Snapshot thường cần kiến trúc có TTL, retention và chính sách giải phóng rõ ràng.

### 7.2. Chỉ đóng dấu thời gian chưa chắc đủ

Một cách làm ngây thơ:

~~~sql
WHERE created_at <= :snapshot_time
~~~

Điều kiện này loại bớt bản ghi **mới tạo sau T0**, nhưng **không tự khôi phục** trạng thái của bản ghi đã sửa/xóa sau T0. Nếu một đơn đổi `status` hoặc bị hard-delete sau thời điểm đó, query live vẫn có thể trả tập khác.

Vì vậy, **snapshot thực sự** cần data store có **version history**, point-in-time read, hoặc một bản chụp vật lý đủ dữ liệu. Một tham số tên `snapshotTime` trong API **không phải bằng chứng** đã có snapshot consistency.

### 7.3. Snapshot có thể có thời hạn

Giữ snapshot lâu có thể tốn storage, phiên bản lịch sử, search context, memory và chi phí dọn dẹp. API nên công bố:

| Quy tắc | Ví dụ minh họa |
| --- | --- |
| Thời hạn sống | Snapshot hợp lệ 15 phút kể từ khi tạo |
| Gia hạn | Không gia hạn, hoặc gia hạn có giới hạn theo chính sách |
| Trang cuối | `nextCursor: null`; snapshot có thể tự giải phóng |
| Hết hạn | Lỗi `SNAPSHOT_EXPIRED` với cách bắt đầu lại |
| Thay bộ lọc/sort | Không cho dùng cursor snapshot cũ với query mới |
| Quyền truy cập | Kiểm tra tenant/scope trên mỗi trang, không dựa chỉ vào token |
| Giới hạn tài nguyên | Max snapshots theo user/tenant và quota tương ứng |

Các con số như “15 phút” chỉ là **giá trị giả định**, phải lựa chọn theo SLA, retention và thời gian duyệt thực tế.

### 7.4. Snapshot có thay thế phân quyền không?

Không. Snapshot cố định dữ liệu không có nghĩa client được giữ quyền xem mãi mãi. Nếu quyền của consumer bị thu hồi trong khi duyệt, server phải có chính sách an toàn: **kiểm tra quyền hiện tại trên mỗi request** và không tiếp tục tiết lộ dữ liệu ngoài phạm vi được phép. Khi quyền thay đổi khiến snapshot không thể duy trì nguyên vẹn theo hợp đồng, API có thể **từ chối/huỷ phiên duyệt** thay vì rò rỉ thông tin.

### 7.5. Snapshot xuyên nhiều dịch vụ khó hơn một database

Nếu Order API tổng hợp đơn hàng từ Order DB, Payment Service và Shipment Service, mỗi hệ thống có một thời điểm nhìn thấy dữ liệu khác nhau. Snapshot ở Order DB **không tự bảo đảm** representation tổng hợp của cả ba nguồn thuộc một thời điểm logic.

Khi yêu cầu consistency toàn tuyến, cần:

- Một kiến trúc hỗ trợ **global consistent read** nếu có.
- Snapshot/export đã vật hóa đủ dữ liệu cần báo cáo.
- Hoặc công bố rõ rằng **ID/tập đơn hàng là snapshot**, còn `paymentStatus`/`shipmentStatus` là dữ liệu live có thể thay đổi.

**Phạm vi của bảo đảm** phải rõ: cố định danh sách ID, cố định thứ tự, hay cố định cả các thuộc tính được trả?

## 8. Thiết kế opaque cursor đủ thông tin để giữ hợp đồng

Một cursor thường cần mang hoặc tham chiếu tới ngữ cảnh duyệt:

~~~text
Cursor context (minh họa nội bộ):
  version: 2
  tenantId: tenant-81
  subject/scope binding: caller policy
  queryFingerprint: hash(filter + sort + projection)
  sortKeys: [lastCreatedAt, lastId]
  snapshotId: S-91 (nếu dùng snapshot)
  issuedAt: ...
  expiresAt: ...
  integrityProof: signature/MAC
~~~

Đây là **mô hình dữ liệu nội bộ**, không phải cấu trúc token bắt buộc. API có thể dùng một opaque ID tham chiếu tới trạng thái được lưu phía server thay vì nhúng các trường này.

### 8.1. Vì sao cần gắn cursor với bộ lọc và sort?

Trang đầu:

~~~http
GET /v1/orders?status=paid&sort=-createdAt&limit=50 HTTP/1.1
~~~

Trang sau bị client đổi thành:

~~~http
GET /v1/orders?status=cancelled&sort=-createdAt&limit=50&cursor=K1 HTTP/1.1
~~~

Nếu `K1` được sinh từ tập `paid` nhưng áp dụng vào `cancelled`, ranh giới và kỳ vọng tập kết quả có thể sai. Server nên **từ chối cursor không tương thích** hoặc ràng buộc toàn bộ ngữ cảnh query trong token để client không thể thay đổi tùy ý.

Tương tự, đổi `sort=-createdAt` thành `sort=createdAt` làm thay ý nghĩa của “sau cursor”. Việc đổi `limit` có thể được phép trong một giới hạn nếu hợp đồng công bố; không mặc định cả cho phép lẫn cấm.

### 8.2. Cursor phải chống giả mạo và không làm lộ dữ liệu

Nếu token chứa tenant ID, timestamp hoặc record ID, **Base64 không phải mã hóa bảo mật**. Token cần được ký hoặc bảo vệ integrity, và nếu có dữ liệu nhạy cảm thì cần mã hóa hoặc dùng token ngẫu nhiên tham chiếu state ở server.

Không:

- Tin rằng cursor hợp lệ tức là client được quyền đọc mọi item trong đó.
- Cho client sửa `tenantId` hoặc sort key rồi truy xuất dữ liệu của tenant khác.
- Đưa API key, access token hoặc PII vào URL/cursor; URL có thể bị log.
- Ghi nguyên cursor vào telemetry công khai nếu nó có khả năng cấp quyền hoặc chứa metadata nhạy cảm.

### 8.3. Version và expiration của cursor

Hợp đồng cần quy định:

- Cursor cũ có còn hợp lệ khi backend triển khai phiên bản mới?
- Token hết hạn sẽ trả status/mã lỗi nào?
- Client có thể **bắt đầu lại** hay **tiếp tục từ checkpoint riêng**?
- Một cursor có được dùng hai lần để retry một trang GET không?
- Có giới hạn tốc độ/tuổi đời snapshot để tránh giữ tài nguyên vô hạn không?

Đừng định nghĩa token là “không bao giờ hết hạn” nếu backend không thể duy trì dữ liệu hoặc index cũ mãi mãi.

## 9. Phản hồi HTTP và lỗi pagination

### 9.1. Ví dụ response thống nhất

~~~http
GET /v1/orders?status=paid&sort=-createdAt&limit=2 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"ORD-19","createdAt":"2026-11-27T10:05:00Z","status":"paid"},
    {"id":"ORD-18","createdAt":"2026-11-27T10:04:00Z","status":"paid"}
  ],
  "page": {
    "nextCursor":"opaque-cursor-token",
    "hasMore":true,
    "consistency":"live"
  }
}
~~~

`consistency` trong ví dụ là **field nghiệp vụ do API định nghĩa**, không phải metadata bắt buộc của HTTP. Nếu cam kết snapshot, có thể thêm `snapshotId`/`asOf` hoặc đặt ngữ cảnh bên trong cursor.

### 9.2. Những lỗi thường gặp

| Trường hợp | Phản hồi có thể phù hợp | Điều client cần biết |
| --- | --- | --- |
| `limit` không hợp lệ hoặc vượt max | **400** hoặc **422** theo hợp đồng | Giới hạn hợp lệ và cách sửa |
| Cursor sai cú pháp/chữ ký | **400 Bad Request** | Không tiếp tục với token đó |
| Cursor không khớp filter/sort | **400/422** theo contract | Phải dùng đúng ngữ cảnh hoặc bắt đầu lại |
| Snapshot hết hạn | **410 Gone** cho phiên duyệt đã hết hiệu lực, hoặc mã khác được định nghĩa rõ | Không thể đọc tiếp cùng snapshot |
| Thiếu quyền truy vấn | **401/403**, hoặc **404** theo chính sách không tiết lộ | Không cho phép vượt tenant |
| Quota bị giới hạn | **429 Too Many Requests** | Retry có giới hạn; xét `Retry-After` nếu được trả |
| Service/data store tạm thời lỗi | **503 Service Unavailable** hoặc lỗi tương ứng | Retry an toàn đối với GET, giữ deadline |
| Backend đổi version không đọc được cursor cũ | Mã lỗi cursor/version rõ ràng | Cần chính sách migrate hoặc khởi tạo lượt duyệt mới |

Các cách chọn 400/410/422 là **phương án thiết kế**, không có quy tắc HTTP bắt buộc rằng mọi cursor hỏng hay hết hạn phải dùng duy nhất một status.

### 9.3. Problem Details minh họa

~~~http
HTTP/1.1 410 Gone
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/pagination-snapshot-expired",
  "title":"Pagination snapshot expired",
  "status":410,
  "code":"SNAPSHOT_EXPIRED",
  "detail":"Start a new traversal or use a supported resume mechanism."
}
~~~

`code` là **trường mở rộng do API tự định nghĩa**, không phải field bắt buộc của Problem Details. Client nên xử lý theo status và mã máy ổn định, không parse câu tiếng Anh ở `detail`.

### 9.4. Thế nào là trang cuối?

Chọn một quy tắc nhất quán:

~~~json
{
  "items": [],
  "page": {
    "nextCursor": null,
    "hasMore": false
  }
}
~~~

Nếu `hasMore=false`, không nên đồng thời phát `nextCursor` còn hợp lệ để yêu cầu trang kế **trừ khi API đã định nghĩa một semantics đặc biệt**. Một API có thể bỏ `hasMore` và chỉ dựa vào `nextCursor`, nhưng không nên để hai tín hiệu mâu thuẫn.

**Không luôn suy “items rỗng là kết thúc”.** Một số hệ thống phân trang theo chỉ mục trung gian hoặc lọc quyền sau khi lấy dữ liệu có thể trả trang rỗng nhưng cursor vẫn tiến. Nếu cho phép điều đó, phải tài liệu hóa và bảo đảm cursor tiến lên, không tạo vòng lặp vô hạn.

## 10. Snapshot và live khác nhau cả ở trường dữ liệu trả về

Để thiết kế hợp đồng chính xác, cần xác định **độ nhất quán ở cấp nào**:

| Phạm vi | Mô tả | Điều chưa được bảo đảm |
| --- | --- | --- |
| **ID set** | Tập ID trong phiên duyệt cố định | Các thuộc tính của ID có thể đổi |
| **Ordering** | Thứ tự các ID cố định | Nội dung item có thể là live |
| **Full representation** | Nội dung item được đọc như tại snapshot T | Dữ liệu ngoài phạm vi snapshot có thể đổi |
| **Cross-service joined view** | Snapshot bao gồm dữ liệu gộp nhiều nguồn | Khó/đắt hơn, cần cơ chế phối hợp |
| **Best-effort live** | Mỗi request nhìn trạng thái phù hợp lúc phục vụ | Không có cùng một thời điểm logic toàn phiên |

Ví dụ hệ thống có thể công bố:

> Tập ID đơn hàng và thứ tự là snapshot tại T0. Giá giao hàng dự kiến và `paymentStatus` là dữ liệu live tại thời điểm mỗi page request.

Điều này vẫn có thể hữu ích, miễn là consumer **không nhầm** rằng mọi field đều ở cùng T0.

### 10.1. ETag của trang không phải snapshot toàn phiên

Response có thể mang:

~~~http
ETag: "orders-page-1-v7"
~~~

ETag giúp **cache validation/conditional GET** cho một representation của request tương ứng. Nhưng mỗi trang có ETag riêng không có nghĩa tất cả trang tạo thành một snapshot nhất quán.

Nếu cần snapshot traversal, hãy công bố **snapshot ID/token và cơ chế phục vụ** thực sự; không gán cho `ETag` ý nghĩa mà nó không bảo đảm.

## 11. Client duyệt trang an toàn: pseudocode tham khảo

Consumer phải xử lý:

- URL và cursor do server trả.
- Mã lỗi và snapshot expiration.
- Duplicates trong chế độ live.
- Checkpoint để tiếp tục sau crash.
- Retry GET có giới hạn.
- Các thao tác có tác dụng phụ phải **idempotent riêng**.

Ví dụ pseudocode:

~~~text
query = {
    status: "paid",
    sort: "-createdAt",
    limit: 100
}

cursor = null
seenIds = set()   # minh họa; tập lớn cần lưu trữ/chính sách dung lượng

while true:
    response = GET /v1/orders(query, cursor)

    if response.error == "SNAPSHOT_EXPIRED":
        stopAndRestartOrReconcileAccordingToContract()

    if response.isTransientError:
        retryGETWithBackoffWithinDeadline()

    require(response.status == 200)
    requireValidPageSchema(response.body)

    for item in response.body.items:
        if item.id not in seenIds:
            seenIds.add(item.id)
            consumeItemIdempotently(item)

    nextCursor = response.body.page.nextCursor

    persistCheckpoint(nextCursor, query, processedState)

    if nextCursor is null:
        break

    require(nextCursor != cursor)
    cursor = nextCursor
~~~

Đây là **mã giả minh họa**, không phải thuật toán đảm bảo “exactly once” trên mọi hệ thống.

### 11.1. Vì sao dùng `seenIds` chưa đủ?

Giữ toàn bộ ID trong RAM có thể tốn bộ nhớ nếu tập hàng triệu bản ghi. Ngoài ra:

- Nếu một ID được cập nhật nhiều lần và consumer cần nhận mọi version, dedup theo **ID duy nhất** sẽ làm mất cập nhật hợp lệ.
- Nếu consumer đã ghi dữ liệu downstream rồi crash trước khi lưu `seenIds`/checkpoint, nó có thể thực hiện lại.
- Nếu cursor và trạng thái đã xử lý không được lưu trong cùng một ranh giới đáng tin, có thể bị **checkpoint quá sớm** dẫn đến bỏ sót.

Phải chọn dedup key theo mục đích:

| Mục đích | Dedup key gợi ý |
| --- | --- |
| Import danh sách ID một lần trong một snapshot | `(traversalId, resourceId)` |
| Xử lý một phiên bản tài nguyên | `(resourceId, version)` |
| Tiếp nhận event thay đổi | `eventId` hoặc `(resourceId, sequence)` theo contract |
| Gọi thao tác nghiệp vụ có tác dụng phụ | `operationId`/idempotency key theo ý định |

Không dùng cơ chế client-side dedup để che giấu lỗi contract một cách vĩnh viễn; nó là **lớp phòng vệ bổ sung** và cần metrics để phát hiện duplicates.

### 11.2. Lưu checkpoint sau khi xử lý đủ trang

Ví dụ consumer lấy trang [A, B, C], nhưng chỉ xử lý thành công A và B rồi crash. Nếu đã lưu cursor **sau C**, khởi động lại ở trang sau sẽ **bỏ sót C**.

Một chiến lược:

- Chỉ commit cursor sau khi mọi item trong trang được xử lý đúng.
- Hoặc lưu trạng thái từng item/cursor trong một cơ chế transaction/checkpoint nhất quán.
- Khi khôi phục, cho phép **đọc lại trang cũ** và xử lý idempotent theo ID/operation.

**Duyệt GET không gây tác dụng phụ**, nhưng hành động **consumeItem** phía client có thể ghi database, gửi email hoặc thanh toán; idempotency cần được thiết kế ở đó, không thể trông chờ pagination tránh trùng tuyệt đối.

## 12. Thêm mới, xóa, sửa: bảng tình huống so sánh

| Biến động giữa các trang | Offset | Keyset trên khóa bất biến | Snapshot thật |
| --- | --- | --- | --- |
| Insert một hàng trước vị trí đã duyệt | Có thể **trùng** hàng trước | Thường không làm lặp do dịch offset; hàng mới trước cursor **không được duyệt** | Không xuất hiện trong snapshot cũ |
| Delete một hàng trước vị trí đã duyệt | Có thể **bỏ sót** hàng kế | Không làm dịch ranh giới khóa | Vẫn có thể đọc bản ghi theo phiên bản tại T0 nếu snapshot giữ được |
| Delete một hàng chưa duyệt | Hàng không còn trong live view | Hàng không còn trong live view | Vẫn thuộc snapshot cũ nếu cam kết và lưu trữ hỗ trợ |
| Thay đổi khóa sort của một hàng | Có thể trùng/bỏ sót | **Vẫn có thể trùng/bỏ sót** khi hàng vượt cursor | Không đổi thứ tự nếu snapshot đúng |
| Thay đổi field lọc `status` | Tập kết quả dịch, có thể trùng/bỏ sót | Tập thay đổi, không bảo đảm quét đúng mọi thành viên cũ | Tập thành viên theo T0 ổn định |
| Thay đổi field không nằm trong sort/filter | Trang sau có thể thấy dữ liệu mới | Trang sau có thể thấy dữ liệu mới | Chỉ thấy phiên bản T0 nếu snapshot full representation |
| Request trang bị retry | Có thể nhận trang khác nếu dữ liệu thay đổi | Có thể nhận nội dung khác do live set | Cùng phiên bản logic trong TTL nếu cam kết |
| Thao tác kéo dài hàng giờ | Có thể chậm ở offset sâu | Thường hiệu quả hơn nhưng không có ảnh chụp | Cần TTL/retention hoặc export job phù hợp |

**Bảng mô tả khuynh hướng, không phải bảo đảm tuyệt đối cho mọi backend.** Ví dụ một keyset query dùng khóa được quảng bá “bất biến” nhưng thực tế bị backfill/sửa vẫn gặp rủi ro như khóa mutable.

## 13. Tài nguyên có nhiều phiên bản và điểm giao nhau của update

API tích hợp thường cần **đọc toàn bộ danh sách**, đồng thời đảm bảo **không mất cập nhật trong lúc đọc**. Đây là hai mục tiêu khác nhau:

1. Một snapshot list giúp thấy **tập dữ liệu tại T0**.
2. Một incremental sync giúp thấy **các thay đổi sau T0**.

Nếu cần cả hai, có thể dùng mẫu **snapshot + change feed từ watermark**:

~~~mermaid
flowchart LR
    A["Bắt đầu đồng bộ"] --> B["Đăng ký checkpoint/watermark"]
    B --> C["Đọc snapshot danh sách từ T0"]
    C --> D["Xử lý và checkpoint snapshot"]
    D --> E["Đọc change feed sau watermark"]
    E --> F["Áp dụng upsert/delete theo version"]
    F --> E
~~~

### 13.1. Watermark phải có nghĩa rõ

Không đủ nếu chỉ dùng:

~~~text
lastSyncTime = clientCurrentTime()
~~~

Vì đồng hồ client/server có thể lệch, commit có thể trễ, và cập nhật có thể đến sau khi client chốt mốc. Watermark tốt thường do **nguồn dữ liệu có thẩm quyền** phát hành dưới dạng version, sequence, log position hoặc token change feed.

### 13.2. Thay đổi và xóa phải được biểu diễn

Nếu sau snapshot một đơn bị xóa, incremental feed chỉ có các bản ghi còn hiện diện sẽ **không cho consumer biết phải xóa bản sao local**. Một feed phù hợp cần biểu diễn **delete/tombstone**:

~~~json
{
  "changeId":"CH-9281",
  "resourceId":"ORD-42",
  "version":18,
  "operation":"deleted",
  "occurredAt":"2026-11-27T11:00:00Z"
}
~~~

Schema trên là ví dụ. Change feed cần quy định:

- Thứ tự và tính duy nhất của version/sequence.
- Liệu sự kiện có thể lặp, đến trễ hoặc đến sai thứ tự không.
- Cách deduplicate và so sánh version.
- Retention và điều gì xảy ra nếu consumer để checkpoint quá cũ.
- Quyền truy cập dữ liệu trước/sau thay đổi.

### 13.3. Vấn đề khoảng hở giữa snapshot và feed

Nếu tạo snapshot tại T0, nhưng chỉ bắt đầu subscribe event tại T1 sau khi duyệt xong, những thay đổi từ **T0 đến T1** có thể bị bỏ sót. Thiết kế đúng cần **watermark liên kết với snapshot hoặc khả năng replay các thay đổi từ T0**, theo ranh giới nhất quán mà hệ thống cung cấp.

**Không có công thức chung cho mọi data store.** Cần kiểm tra khả năng lưu version, log retention và thứ tự sự kiện của backend trước khi cam kết không mất thay đổi.

## 14. Phân trang xuyên shard, replica và search index

Trong hệ thống có nhiều node, cùng một query có thể được phục vụ từ các replica hoặc shard khác nhau.

### 14.1. Replication lag

Nếu trang 1 đọc từ replica A đã áp dụng các cập nhật mới, còn trang 2 đọc từ replica B chậm hơn, consumer có thể nhìn hai trạng thái khác nhau. Ngay cả khi không có insert trực tiếp giữa hai HTTP calls, **sự khác nhau về độ mới giữa replica** cũng tạo ra bất nhất.

Một số cách thiết kế:

- Route cùng phiên duyệt tới nguồn có mức nhất quán phù hợp.
- Dùng **read timestamp/snapshot** mà các replica có thể phục vụ.
- Trả **consistency token** nếu hệ thống có cơ chế read-after-write/monotonic reads.
- Công bố mức độ mới của dữ liệu và bảo đảm thực tế, thay vì nói “consistent” chung chung.

### 14.2. Sort xuyên shard

Ví dụ hai shard cùng có bản ghi `createdAt=10:00:00`. Nếu thứ tự chỉ dùng timestamp, kết quả merge từ các shard có thể thay đổi giữa các request.

Một keyset cursor xuyên shard cần:

- Thứ tự **toàn cục xác định** với tie-breaker duy nhất.
- Quy tắc tổng hợp kết quả từ các shard.
- Cơ chế giữ/khôi phục trạng thái vị trí cần thiết cho mỗi shard, nếu backend yêu cầu.
- Chính sách đối với shard rebalance và version của cursor.

Không mặc định một timestamp “gần như duy nhất” đủ để làm khóa toàn cục trong hệ thống phân tán.

### 14.3. Search index và point-in-time

Một search backend có thể thay đổi thứ tự kết quả khi refresh index hoặc khi tài liệu được cập nhật. Với các bộ máy có **point-in-time (PIT) search context**, cần giữ context và sort cursor cùng nhau để duyệt nhất quán trong thời hạn PIT.

Nếu PIT hết hạn, không thể tự dùng sort key cũ trên live index mà vẫn tuyên bố bảo đảm snapshot cũ còn nguyên.

## 15. Thiết kế API theo nhu cầu: UI, báo cáo, đồng bộ, xử lý từng ID

| Consumer | Mục tiêu chính | Chiến lược thường hợp lý |
| --- | --- | --- |
| **Danh sách trên UI** | Xem trang hiện tại, có thể refresh, không cần xử lý mọi bản ghi chính xác một lần | Offset hoặc cursor live, sort ổn định, báo người dùng khi dữ liệu đổi |
| **Infinite scroll** | Cuộn tiếp mà ít bị lặp do insert ở đầu | Keyset/cursor theo khóa ổn định, có dedup UI |
| **Báo cáo cuối ngày** | Tập dữ liệu tại mốc đóng sổ nhất định | Snapshot/as-of hoặc export job |
| **Import/đối soát hàng triệu bản ghi** | Không bỏ sót/trùng tác dụng phụ | Snapshot/export + checkpoint và idempotency |
| **Đồng bộ state liên tục** | Phản ánh cả tạo/sửa/xóa kể từ phiên gần nhất | Snapshot ban đầu + incremental change feed |
| **Job gửi thông báo tới từng khách** | Tránh gửi trùng khi retry hoặc resume | Tập ID cố định + per-recipient idempotency |

**Không nên giải quyết mọi nhu cầu bằng một endpoint `GET /items?page=...` với lời hứa “trả đủ dữ liệu chính xác”.** Tính đúng đắn phải được chứng minh theo workload và các biến động có thể xảy ra.

## 16. Bảo mật của query, cursor và kết quả xuyên trang

### 16.1. Phân quyền phải áp dụng trên mỗi trang

Giả sử client được cấp quyền xem đơn hàng của tenant A và nhận cursor từ trang 1. Sau đó quyền bị thu hồi. Server **không được** coi việc sở hữu cursor là quyền truy cập còn hiệu lực.

Với mỗi request:

- Xác thực người gọi.
- Kiểm tra tenant và object-level permissions phù hợp.
- Kiểm tra cursor có thuộc phạm vi query và caller hay không.
- Không đưa thông tin của tenant khác vào response hoặc lỗi.

### 16.2. Cursor không phải token xác thực

Ngay cả cursor được ký MAC cũng chỉ xác minh **tính toàn vẹn ngữ cảnh**. Nó không tự thay thế authorization. Nếu cursor vô tình lộ qua log hoặc link, một người khác không được dùng nó để đọc dữ liệu không thuộc quyền.

### 16.3. Query parameter và dữ liệu nhạy cảm

URL có thể bị ghi trong access log, monitoring và lịch sử trình duyệt. Không đặt **access token, mật khẩu hoặc dữ liệu riêng tư nhạy cảm** vào cursor/query trừ khi đã có thiết kế bảo mật cụ thể. Với filter nhạy cảm, cân nhắc mô hình request khác hoặc mã hóa/ẩn thông tin trong hệ thống vận hành.

### 16.4. Giới hạn tài nguyên

Cursor/snapshot mở có thể giữ tài nguyên server. Cần giới hạn số phiên duyệt, TTL, tốc độ đọc, max page size và số thao tác đồng thời. Không để một client tạo vô hạn PIT snapshots mà không dọn dẹp.

## 17. Hiệu năng và backpressure khi duyệt nhiều trang

### 17.1. Kích thước trang không phải càng lớn càng tốt

Một trang lớn:

- Giảm số round trip HTTP.
- Nhưng tăng body size, RAM, thời gian serialize/parse.
- Có thể làm request vượt deadline hoặc gây áp lực cho gateway.
- Làm checkpoint ít thường xuyên hơn, tăng lượng công việc phải làm lại sau crash.

Một trang nhỏ:

- Ít RAM, phản hồi sớm, checkpoint thường xuyên.
- Nhưng tạo nhiều HTTP request và nhiều query, tăng overhead.

Chọn `limit` dựa trên **payload size, p95 latency, tốc độ consumer, giới hạn hệ thống và chi phí retry**. Server phải công bố **limit mặc định, limit tối đa** và có thể áp dụng giới hạn chặt hơn với query đắt.

### 17.2. Deep offset thường đắt

Query `OFFSET 1_000_000` có thể buộc database đi qua rất nhiều hàng trước khi trả một trang nhỏ. Keyset với index phù hợp thường hiệu quả hơn cho **duyệt tuần tự sâu**, nhưng không cho nhảy trực tiếp đến “trang 500.000” bằng số trang.

### 17.3. Tránh tự động prefetch vô hạn

Client có thể lấy trang sau khi đang xử lý trang hiện tại, nhưng nếu prefetch quá xa sẽ:

- Gửi nhiều request và giữ nhiều body chưa tiêu thụ.
- Tạo checkpoint khó quản lý khi các trang hoàn thành không theo thứ tự.
- Tăng tải khi API chậm hoặc có lỗi.

Nên giới hạn số trang in-flight, retry budget và chỉ cập nhật checkpoint tới **ranh giới đã xử lý chắc chắn**.

### 17.4. Total count có thể rất đắt

Với bảng rất lớn hoặc truy vấn phân tán, việc tính `totalCount` chính xác cho mỗi trang có thể gây tốn tài nguyên. Có thể:

- Chỉ trả `hasMore` và `nextCursor`.
- Trả số lượng ước lượng với field chỉ rõ là estimate.
- Tính total count cho **snapshot** khi có cơ sở dữ liệu hỗ trợ.

Không để client hiểu `estimatedTotal` là cam kết chính xác.

## 18. Tính đúng đắn khi client thực hiện tác dụng phụ trên từng item

Một tình huống quan trọng: hệ thống lấy danh sách đơn rồi gọi API khác để hoàn tiền hoặc gửi thông báo. Nếu duyệt có trùng ID, có thể gây tác dụng phụ lặp. Nếu bỏ sót, có thể bỏ quên nghĩa vụ nghiệp vụ.

### 18.1. Không dựa vào phân trang để bảo đảm exactly-once

Ngay cả snapshot nhất quán vẫn không ngăn được:

1. Client xử lý item A và gửi email thành công.
2. Client crash trước khi lưu checkpoint.
3. Client chạy lại cùng trang và thấy A lần nữa.
4. Nếu không có dedup/idempotency ở nghiệp vụ gửi email, A nhận hai email.

Giải pháp thuộc **hợp đồng thao tác ở downstream**, ví dụ:

~~~http
POST /v1/notifications HTTP/1.1
Content-Type: application/json
Idempotency-Key: notify-ORD-42-20261127

{"orderId":"ORD-42","template":"payment_receipt"}
~~~

Header trong ví dụ chỉ có tác dụng nếu server thông báo **hỗ trợ idempotency và thực thi đúng**. Không gửi idempotency key với payload khác để tái sử dụng một ý định cũ.

### 18.2. Tách hoàn thành một trang và hoàn thành công việc

Một trang đã được **GET thành công** không có nghĩa mọi item của trang đã được xử lý nghiệp vụ thành công. Nên theo dõi:

- `fetchedPageCount`.
- `processedItemCount`.
- `failedItemCount`.
- `lastCommittedCursor`.
- `deduplicatedItemCount`.

Mỗi metric có ý nghĩa khác nhau. Chỉ dựa vào `fetchedPageCount` để cho rằng đã đồng bộ đủ có thể gây mất dữ liệu.

## 19. Ví dụ hợp đồng API hoàn chỉnh

### 19.1. Bối cảnh

Order API cho consumer đọc các đơn đã thanh toán theo thứ tự tạo giảm dần. Hệ thống có nhiều đơn mới, nhưng trường `createdAt` và `id` của mỗi đơn **không bị sửa sau khi tạo**. `status` vẫn có thể thay đổi.

Thiết kế muốn hỗ trợ:

- Live traversal cho UI.
- Snapshot traversal cho export nghiệp vụ.
- Tối đa 100 item/trang.
- Một cursor opaque, gắn với `tenant`, filter, sort và snapshot nếu có.
- Từ chối cursor giả mạo hoặc hết hạn.

### 19.2. GET live

~~~http
GET /v1/orders?status=paid&sort=-createdAt&limit=2 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items":[
    {"id":"ORD-19","createdAt":"2026-11-27T10:05:00Z","status":"paid"},
    {"id":"ORD-18","createdAt":"2026-11-27T10:04:00Z","status":"paid"}
  ],
  "page":{
    "limit":2,
    "nextCursor":"K1",
    "hasMore":true,
    "consistency":"live"
  }
}
~~~

**Cam kết live:** Cursor tiếp tục theo `(createdAt DESC, id DESC)` tại thời điểm mỗi trang. Những đơn đổi trạng thái `paid` trong lúc duyệt có thể xuất hiện/bị bỏ sót tương đối với tập lúc bắt đầu; API **không cam kết snapshot** trong mode này.

### 19.3. GET snapshot

~~~http
GET /v1/orders?status=paid&sort=-createdAt&limit=2&consistency=snapshot HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items":[
    {"id":"ORD-19","createdAt":"2026-11-27T10:05:00Z","status":"paid"},
    {"id":"ORD-18","createdAt":"2026-11-27T10:04:00Z","status":"paid"}
  ],
  "page":{
    "limit":2,
    "nextCursor":"S1-K1",
    "hasMore":true,
    "consistency":"snapshot",
    "asOf":"2026-11-27T10:06:00Z",
    "expiresAt":"2026-11-27T10:21:00Z"
  }
}
~~~

**Cam kết snapshot minh họa:** Mọi trang trả cùng tập, thứ tự và representation của đơn hàng tại `asOf`, miễn truy vấn đúng token và chưa quá `expiresAt`. Backend phải có cơ chế snapshot thực thi được cam kết này.

### 19.4. Truy vấn trang kế

~~~http
GET /v1/orders?status=paid&sort=-createdAt&limit=2&cursor=S1-K1 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Trong triển khai thật, `S1-K1` chỉ là ký hiệu minh họa để người học nhìn thấy sự khác nhau giữa live và snapshot; cursor thực tế nên opaque và được bảo vệ integrity.

### 19.5. Thay đổi filter giữa chừng

~~~http
GET /v1/orders?status=cancelled&sort=-createdAt&limit=2&cursor=S1-K1 HTTP/1.1
Host: api.example.com

HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/cursor-query-mismatch",
  "title":"Cursor does not match query",
  "status":400,
  "code":"CURSOR_QUERY_MISMATCH"
}
~~~

Điều này tránh cho client áp dụng vị trí được tạo từ `paid` vào một tập `cancelled` khác. Mã lỗi và status là **quy ước ví dụ**, phải được ghi trong hợp đồng OpenAPI thật.

### 19.6. Trang cuối

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items":[
    {"id":"ORD-11","createdAt":"2026-11-27T09:58:00Z","status":"paid"}
  ],
  "page":{
    "limit":2,
    "nextCursor":null,
    "hasMore":false,
    "consistency":"snapshot"
  }
}
~~~

Khi client nhận cursor null, lượt duyệt hoàn tất **theo tập snapshot đã cam kết**. Điều đó không nghĩa toàn hệ thống không có đơn mới được tạo sau `asOf`.

## 20. Kiểm thử tập trung vào insert, delete và update giữa hai trang

Một bài load test chỉ kiểm tra rằng API trả 200 và mỗi trang có tối đa `limit` item là chưa đủ. Phải chủ động thay đổi dữ liệu **giữa hai request**.

| Kịch bản | Điều cần chứng minh |
| --- | --- |
| Không có thay đổi, nhiều bản ghi cùng `createdAt` | Không trùng/bỏ sót do thiếu tie-breaker |
| Offset: insert X trước trang 2 | Phơi bày/kiểm tra chính sách trùng theo offset |
| Offset: xóa A trước trang 2 | Phơi bày/kiểm tra chính sách bỏ sót theo offset |
| Keyset: insert X trước cursor | Không dịch vị trí gây lặp; X mới không nhất thiết thuộc lượt duyệt |
| Keyset: xóa hàng trước cursor | Không làm mất hàng kế chỉ vì offset thay đổi |
| Keyset: đổi `updatedAt` qua cursor | Có thể bỏ sót/trùng; không quảng bá snapshot |
| Filter `status` thay đổi giữa trang 1 và 2 | Kết quả live phản ánh đúng hợp đồng, snapshot giữ tập cũ |
| Snapshot: insert/update/delete sau T0 | Mọi trang trong TTL vẫn phản ánh tập/representation T0 |
| Snapshot hết TTL | Status và mã lỗi đúng, không âm thầm chuyển sang live |
| Cursor bị sửa | Bị từ chối, không lộ dữ liệu tenant khác |
| Cursor dùng sai filter/sort | Bị từ chối hoặc theo rule được công bố, không silently reuse |
| Hai record trùng timestamp trên các shard | Thứ tự toàn cục ổn định và cursor không bỏ sót nhóm tie |
| Trang 2 đọc từ replica chậm | Đáp ứng mức consistency cam kết hoặc báo không thể phục vụ |
| GET trang bị timeout rồi retry cùng cursor | Không làm client nhảy qua trang, không tạo checkpoint sai |
| Crash sau xử lý một phần item trong trang | Resume không bỏ sót; xử lý lặp có idempotency |
| Trả trang rỗng nhưng `hasMore=true` | Nếu contract cho phép, cursor vẫn tiến và không vòng lặp |
| Thay đổi quyền sau trang 1 | Không tiếp tục tiết lộ dữ liệu ngoài quyền hiện tại |
| Scan lượng lớn và offset sâu | Query latency, memory, snapshot resources trong giới hạn |

### 20.1. Một kiểm thử xác minh snapshot

Giả sử tập lúc T0 có ID `A,B,C,D`, mỗi trang có hai item:

1. Gọi trang 1, nhận `A,B` và snapshot cursor.
2. Thêm `X` (mới), xóa `C` ở live storage, sửa status của `D`.
3. Duyệt trang 2 cùng snapshot.
4. **Kỳ vọng theo full snapshot contract:** vẫn nhận representation tại T0 của `C,D`, không tự xuất hiện X.
5. Nếu C không thể truy vấn lại vì backend đã hard-delete và không có version history, kiểm thử phải **FAIL** đối với lời hứa snapshot.

### 20.2. Kiểm thử xử lý nghiệp vụ phía consumer

Với một worker đang duyệt để phát hành invoice:

1. Đọc trang [A,B].
2. Xử lý A thành công rồi crash.
3. Khởi động lại với checkpoint cuối đã commit.
4. Worker có thể đọc A lại, nhưng **không phát hành invoice trùng**.
5. Cuối cùng B và các trang kế được xử lý đầy đủ.

Đây là yêu cầu của **consumer checkpoint + idempotency**, không phải riêng của thuật toán phân trang.

## 21. Lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Hướng cải thiện |
| --- | --- | --- |
| `ORDER BY createdAt` không có khóa phụ duy nhất | Trùng/bỏ sót ở nhóm cùng timestamp | Thêm tie-breaker ổn định, duy nhất |
| Dùng offset để đồng bộ danh sách thay đổi liên tục | Insert/delete làm dịch trang | Keyset/snapshot/change feed tùy mục tiêu |
| Nghĩ keyset tự tạo snapshot | Cập nhật sort/filter vẫn gây bỏ sót/trùng | Công bố live semantics hoặc dùng snapshot thực |
| Dùng `createdAt <= T0` và gọi là snapshot | Không khôi phục được hàng sửa/xóa sau T0 | Versioned read/materialized export/PIT |
| Cursor không gắn với filter và sort | Client đổi query giữa trang gây kết quả sai | Bind query fingerprint trong token |
| Cursor chỉ chứa timestamp không duy nhất | Bỏ sót những hàng cùng timestamp | Dùng composite sort key |
| Cursor chỉ là Base64 không ký, chứa tenant | Có thể sửa và truy xuất sai phạm vi | Integrity protection + authorization |
| Dùng ETag từng trang để tuyên bố snapshot | Cache validator không khóa dữ liệu qua các request | Snapshot token và backend consistency thật |
| Trang cuối xác định bằng `items.length < limit` mọi lúc | Sai nếu backend có lọc muộn hoặc đặc tính đặc biệt | Tuân theo `nextCursor`/`hasMore` được công bố |
| Lưu checkpoint trước khi xử lý đủ trang | Crash làm bỏ sót item chưa xử lý | Commit tiến độ sau khi xử lý hoặc lưu per-item |
| Chỉ dedup theo ID khi cần mọi phiên bản | Mất cập nhật hợp lệ | Dedup theo `(ID,version)` hoặc event ID |
| Retry request ghi khi gặp ID lặp | Tác dụng phụ nghiệp vụ trùng | Idempotency theo operation |
| Snapshot hết hạn nhưng tự đọc tiếp live | Phá cam kết nhất quán và có thể thiếu/trùng | Báo hết hạn, bắt đầu lại hoặc đối soát |
| Giữ một DB transaction mở xuyên nhiều phút/phân trang | Cạn connection/phiên bản, ảnh hưởng dữ liệu khác | PIT/versioned reads/export job có TTL |
| Dựa vào đồng hồ client để làm watermark | Lệch giờ và commit trễ gây mất thay đổi | Token/sequence do nguồn dữ liệu phát hành |
| Không mô tả xóa trong change feed | Consumer giữ bản sao của tài nguyên đã xóa | Tombstone/delete event và retention |

## 22. Bài tập tình huống

### Bài 1 — Trùng bản ghi do offset

Danh sách ban đầu `[A,B,C,D,E]`, trang 1 dùng `limit=2, offset=0` và trả `[A,B]`. Có `X` được thêm ở đầu. Trang 2 dùng `offset=2` sẽ trả gì, và bản ghi nào bị lặp?

**Gợi ý:** Danh sách mới là `[X,A,B,C,D,E]`; trang 2 trả `[B,C]` và **B bị trùng**.

### Bài 2 — Bỏ sót do xóa

Cũng danh sách `[A,B,C,D,E]`, trang 1 trả `[A,B]`, sau đó A bị xóa. Trang 2 `offset=2` trả gì?

**Gợi ý:** Danh sách còn `[B,C,D,E]`, offset 2 trả `[D,E]`; **C bị bỏ sót**.

### Bài 3 — Thêm khóa phụ

Database sắp `ORDER BY created_at DESC` nhưng nhiều đơn có timestamp bằng nhau. Thêm gì để thứ tự toàn phần?

**Gợi ý:** Thêm khóa ổn định và duy nhất như `id DESC`; cursor cũng phải chứa giá trị của cả `createdAt` và `id`.

### Bài 4 — Keyset có loại bỏ mọi bản ghi mới không?

Trang 1 trả A, B, cursor sau B. Một đơn mới X có sort key **trước B**. Trang 2 keyset có bắt buộc trả X không?

**Gợi ý:** Không; trang sau tiếp tục sau B. Đây không phải snapshot, nhưng X mới ở trước cursor không được quét trong lượt này.

### Bài 5 — Sắp xếp theo `updatedAt`

Trang đầu đã qua timestamp 09:00. Một đơn chưa đọc có updatedAt=08:00 được cập nhật thành 11:00. Điều gì xảy ra với keyset?

**Gợi ý:** Đơn nhảy lên trước cursor và có thể **bị bỏ sót**. Keyset không tự bảo đảm snapshot khi sort key mutable.

### Bài 6 — Snapshot giả

API thêm filter `createdAt <= T0`, sau đó một bản ghi có status `paid` đổi sang `refunded`. Filter vẫn `status=paid`. API có còn nhìn trạng thái T0 không?

**Gợi ý:** Không, nếu backend chỉ đọc dữ liệu hiện tại. Cần time-travel/versioning hoặc snapshot đã materialize, không chỉ filter theo creation time.

### Bài 7 — Cursor sai ngữ cảnh

Client nhận cursor cho `status=paid&sort=-createdAt` rồi dùng cursor đó với `status=cancelled`. Nên xử lý thế nào?

**Gợi ý:** API nên từ chối cursor không khớp query hoặc quản lý ngữ cảnh trong token theo hợp đồng, không âm thầm trả dữ liệu sai.

### Bài 8 — Crash và checkpoint

Client đã lấy [A,B,C], xử lý A,B, lưu cursor sau C rồi crash. Khi chạy lại, điều gì nguy hiểm?

**Gợi ý:** C chưa xử lý nhưng bị bỏ qua. Chỉ checkpoint sau khi xử lý đầy đủ hoặc lưu kết quả từng item và dùng idempotency.

### Bài 9 — Duyệt và đồng bộ liên tục

Một client cần lấy dữ liệu tại T0, sau đó nhận mọi cập nhật/xóa tới thời điểm hiện tại. Chỉ dùng snapshot list có đủ không?

**Gợi ý:** Không; cần nối snapshot với change feed/watermark nhất quán, có tombstone cho xóa và xử lý lặp/sai thứ tự.

### Bài 10 — Dữ liệu đa nguồn

Order DB có snapshot tại T0, nhưng Payment Service trả trạng thái live. Có được tuyên bố response kết hợp là full snapshot tại T0 không?

**Gợi ý:** Không nếu chưa có cơ chế nhất quán xuyên hai nguồn. Cần giới hạn lời hứa snapshot chỉ cho trường/tập đã bảo đảm hoặc thiết kế materialized report.

## 23. Checklist trước khi công bố API phân trang

- [ ] Đã xác định **mục tiêu consumer**: UI, infinite scroll, xuất báo cáo, đối soát hay đồng bộ liên tục.
- [ ] Có **thứ tự xác định**, với khóa sắp xếp và tie-breaker đủ phân biệt từng item.
- [ ] Đã ghi rõ sort key nào **bất biến** và field lọc có thể thay đổi ra sao.
- [ ] Đã chọn có chủ đích giữa **offset, keyset/cursor, snapshot hoặc export/change feed**.
- [ ] Không tuyên bố keyset đồng nghĩa snapshot; mô tả các trường hợp live insert/update/delete.
- [ ] Nếu cung cấp snapshot, backend thực sự có **time-travel/PIT/versioned read/materialized result** phù hợp.
- [ ] Đã công bố **phạm vi snapshot**: ID set, thứ tự, representation hay dữ liệu nhiều nguồn.
- [ ] Cursor có **query fingerprint, sort context, tenant binding, expiration/version** hoặc tham chiếu state tương đương.
- [ ] Cursor được bảo vệ **tính toàn vẹn**, không để lộ bí mật và không thay thế kiểm tra authorization.
- [ ] Filter/sort/page size có quy tắc rõ khi dùng cursor từ trang trước.
- [ ] Response quy định **items, nextCursor, hasMore** nhất quán, kể cả trang cuối và trang rỗng.
- [ ] Có status/mã lỗi rõ cho cursor sai, hết hạn, vượt quyền, quota và backend failure.
- [ ] Snapshot có **TTL, resource limits, cleanup và cơ chế restart** được tài liệu hóa.
- [ ] Nếu dùng replica/shard/search, đã kiểm tra **ordering và consistency** giữa các request.
- [ ] Total count và ước lượng được gắn nhãn đúng; client không dựa vào count để chứng minh không trùng.
- [ ] Client lưu **checkpoint chỉ sau khi xử lý chắc chắn**, hỗ trợ retry GET và backoff có giới hạn.
- [ ] Consumer có **dedup/idempotency riêng** khi xử lý item tạo tác dụng phụ; không dựa vào pagination để đảm bảo exactly once.
- [ ] Với incremental sync, có watermark đáng tin cậy, xử lý update/delete, event trùng và retention.
- [ ] Có giới hạn page size, concurrency, query cost và metrics để bảo vệ hiệu năng.
- [ ] Đã kiểm thử **insert, delete, update sort/filter, tie keys, replica lag, snapshot expiry, crash, resume và quyền đổi giữa các trang**.

---

**Ghi nhớ:** **Offset pagination** có thể trả trùng hoặc bỏ sót khi insert/delete làm dịch vị trí trang. **Keyset/cursor pagination** giúp tiếp tục theo **khóa thứ tự ổn định**, giảm lỗi do dịch offset nhưng **không tự bảo đảm tập dữ liệu là snapshot**, đặc biệt khi khóa sort hoặc điều kiện lọc thay đổi. Nếu cần duyệt chính xác một tập tại thời điểm logic xác định, phải có **snapshot thật, thời hạn và ranh giới nhất quán được công bố**; nếu cần theo dõi mọi thay đổi về sau, cần thêm **change feed/checkpoint**. Hợp đồng API đáng tin cậy phải kết hợp **thứ tự xác định, cursor được bảo vệ, phân quyền, retry, deduplication và kiểm thử biến động giữa các trang**, để consumer biết rõ mình đã đọc được gì và còn có thể bỏ sót điều gì.
