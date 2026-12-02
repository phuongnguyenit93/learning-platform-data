# Quy định sắp xếp nhiều trường và thứ tự mặc định ổn định

Khi một API trả về danh sách đơn hàng, nhiều bên tích hợp sẽ đặt câu hỏi: **“Bản ghi nào xuất hiện trước?”** Nếu hợp đồng không trả lời rõ, cùng một request có thể cho kết quả khác nhau giữa các lần gọi, giữa các replica hoặc giữa hai trang dữ liệu. Điều này gây khó khăn cho giao diện, đồng bộ dữ liệu, kiểm thử, phân trang và đối soát nghiệp vụ.

Giả sử client yêu cầu:

~~~http
GET /v1/orders?status=confirmed&limit=3 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

Backend có thể trả ba đơn bất kỳ nếu truy vấn không có một **thứ tự được xác định rõ**. Nếu client gọi trang tiếp theo bằng offset, các bản ghi cùng thời điểm tạo có thể đổi chỗ và xuất hiện lặp hoặc bị bỏ sót. Chỉ viết “sắp xếp theo ngày tạo mới nhất” cũng chưa đủ, vì nhiều đơn có thể có cùng giá trị `createdAt`.

Bài học thuộc chương **Thiết kế truy vấn, tập hợp và phân trang** của module **INTEGRATION_API_FUNDAMENTALS**. Trọng tâm là coi sắp xếp như một phần của **hợp đồng giao tiếp giữa các hệ thống**, bao gồm cú pháp nhiều trường, chiều sắp xếp, quy tắc phá hòa, xử lý giá trị đặc biệt, kết hợp với bộ lọc và phân trang, cũng như tính tương thích, độ tin cậy, bảo mật và hiệu năng.

Mục tiêu sau bài học:

1. Mô tả chính xác một phép sắp xếp nhiều trường theo thứ tự ưu tiên.
2. Thiết kế thứ tự mặc định có tính xác định, không phụ thuộc thứ tự vật lý của database.
3. Phân biệt **thứ tự ổn định tại một thời điểm** với **tính nhất quán khi dữ liệu thay đổi giữa các lần gọi**.
4. Kết hợp sorting, filtering và pagination mà không tạo mất/lặp dữ liệu ngoài ý muốn.
5. Thiết kế cursor, giới hạn trường sort, chỉ mục và các trường hợp biên.
6. Công bố và kiểm thử quy tắc như một hợp đồng công khai.

## 1. Vì sao danh sách không có `ORDER BY` đáng lo?

Một endpoint tập hợp:

~~~text
GET /v1/orders
~~~

không tự bảo đảm thứ tự bản ghi. Nếu backend dùng SQL:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE status = 'confirmed'
LIMIT 20;
~~~

thì **không có điều khoản `ORDER BY`**, hệ quản trị không cam kết trả theo khóa chính, thứ tự chèn hay thời điểm tạo. Kế hoạch thực thi, chỉ mục được chọn, phân vùng dữ liệu và phiên bản database có thể làm thay đổi thứ tự quan sát được.

Thậm chí nếu kết quả “thường đúng theo ngày tạo” trong môi trường thử nghiệm, điều đó vẫn không trở thành bảo đảm của hợp đồng.

### Ba rủi ro thực tế

- **Giao diện nhảy dòng:** người dùng tải lại danh sách nhưng đơn hàng cùng bộ lọc đổi chỗ, dù không có thay đổi nghiệp vụ rõ ràng.
- **Phân trang bị lặp hoặc thiếu:** trang 1 và trang 2 không chia một tập hợp theo thứ tự nhất quán.
- **Đồng bộ khó đối soát:** client lấy dữ liệu theo nhiều trang và không xác định được đã xử lý đủ các ID chưa.

Một sắp xếp có định nghĩa rõ giúp giảm các vấn đề trên, nhưng cần thêm cách xử lý dữ liệu thay đổi liên tục. Phần sau sẽ phân biệt hai tầng bảo đảm này.

## 2. Định nghĩa cú pháp sắp xếp nhiều trường trong API

Một quy ước dễ áp dụng là query parameter `sort`, trong đó các trường được phân tách bằng dấu phẩy; tiền tố `-` biểu thị giảm dần.

~~~text
GET /v1/orders?sort=-createdAt
GET /v1/orders?sort=priority,-createdAt
GET /v1/orders?sort=customerName,-totalAmountMinor
~~~

Trong **quy ước minh họa của bài này**:

- `sort=field` nghĩa là sắp xếp **tăng dần** theo `field`.
- `sort=-field` nghĩa là sắp xếp **giảm dần** theo `field`.
- Các mục được áp dụng **từ trái sang phải**; mục đứng trước có ưu tiên cao hơn.
- Các tên trường phân biệt chữ hoa/thường và phải thuộc danh sách cho phép.
- Khi client không truyền `sort`, server dùng **mặc định đã công bố**.
- Nếu các khóa được yêu cầu chưa xác định thứ tự hoàn toàn, server thêm **khóa phá hòa duy nhất**.

Ví dụ:

~~~http
GET /v1/orders?status=confirmed&sort=priority,-createdAt&limit=20 HTTP/1.1
Accept: application/json
~~~

Ý nghĩa:

1. Lọc các đơn `confirmed` theo quyền và điều kiện truy vấn.
2. Sắp theo `priority` **tăng dần** (ví dụ `1` là ưu tiên cao nhất).
3. Khi `priority` bằng nhau, sắp `createdAt` **giảm dần**.
4. Nếu cả hai vẫn bằng nhau, thêm khóa phá hòa, chẳng hạn `id` **giảm dần**.
5. Sau cùng mới giới hạn còn 20 phần tử của trang.

Cú pháp `sort` ở trên là **lựa chọn thiết kế của API**, không phải một cú pháp sắp xếp chung bắt buộc của HTTP. API khác có thể dùng `orderBy`, danh sách tham số lặp hoặc JSON; không được tự suy diễn khi tích hợp.

### Bảng quy ước đề xuất

| Chủ đề | Quy tắc công bố | Ví dụ |
| --- | --- | --- |
| Cú pháp nhiều trường | Danh sách phân tách bằng dấu phẩy | `sort=priority,-createdAt` |
| Chiều mặc định của một trường | Không có dấu `-` nghĩa là ASC | `sort=priority` |
| Chiều giảm | Dấu `-` đứng đầu tên trường | `sort=-createdAt` |
| Ưu tiên | Từ trái sang phải | `priority` trước `createdAt` |
| Mặc định của endpoint | `createdAt DESC, id DESC` | Không truyền `sort` |
| Phá hòa | Thêm `id DESC` nếu chưa có khóa duy nhất trong sort | `sort=priority,-createdAt` hiệu lực thêm `-id` |
| Tên trường | Chỉ các tên trong allowlist, đúng chữ hoa/thường | `createdAt`, không phải `CreatedAt` |
| Trường lặp | Từ chối là request không hợp lệ | `sort=priority,-priority` |
| Trường không hỗ trợ | Lỗi `400` với mã ổn định | `sort=internalCost` |
| Số trường tối đa | Giới hạn rõ, ví dụ 3 trường do client nêu | Tránh truy vấn quá nặng |
| Tham số rỗng | Từ chối `sort=` theo quy ước minh họa | Phân biệt với không gửi `sort` |

Phần xử lý sai đầu vào cần được triển khai nhất quán. Không nên để một service bỏ qua trường lạ trong khi service khác âm thầm chuyển thành mặc định, vì client có thể tưởng rằng đã yêu cầu một thứ tự mà server chưa thực hiện.

## 3. Sắp xếp nhiều trường là so sánh từ trái sang phải

Xét danh sách đơn hàng trong cùng tổ chức, với quy tắc `priority` càng nhỏ càng quan trọng:

| ID | Priority | CreatedAt (UTC) | Tổng tiền |
| --- | ---: | --- | ---: |
| `ord_901` | 1 | `2026-11-27T10:00:00Z` | 450.000 |
| `ord_906` | 1 | `2026-11-27T09:00:00Z` | 900.000 |
| `ord_902` | 2 | `2026-11-27T12:00:00Z` | 150.000 |
| `ord_903` | 2 | `2026-11-27T12:00:00Z` | 210.000 |
| `ord_904` | 2 | `2026-11-27T08:00:00Z` | 100.000 |

Với:

~~~text
sort=priority,-createdAt
~~~

và khóa phá hòa mặc định `-id`, thứ tự hiệu lực là:

~~~text
priority ASC → createdAt DESC → id DESC
~~~

Kết quả:

| Vị trí | ID | Vì sao đứng ở đây? |
| ---: | --- | --- |
| 1 | `ord_901` | `priority = 1`, tạo mới hơn `ord_906` |
| 2 | `ord_906` | `priority = 1` |
| 3 | `ord_903` | `priority = 2`, cùng `createdAt` với `ord_902` nhưng ID lớn hơn theo quy tắc khóa |
| 4 | `ord_902` | `priority = 2`, cùng timestamp, ID đứng sau |
| 5 | `ord_904` | `priority = 2`, tạo sớm hơn |

Nếu đổi thành `sort=-createdAt,priority`, kết quả khác vì **createdAt trở thành khóa ưu tiên cao nhất**. Hai chuỗi sort không được coi tương đương chỉ vì dùng cùng một tập trường.

### Phép so sánh theo bộ khóa (lexicographic ordering)

Có thể hình dung mỗi đơn mang một bộ khóa:

~~~text
(priority, createdAt, id)
~~~

Server so khóa thứ nhất; chỉ khi bằng mới dùng khóa thứ hai; tiếp tục cho đến khi tìm được điểm khác biệt. Chiều ASC/DESC áp dụng **độc lập** cho từng khóa.

Không được hiểu `sort=priority,-createdAt` là “sắp priority và createdAt riêng rồi trộn kết quả”, cũng không phải “tính một điểm ưu tiên tổng hợp” nếu hợp đồng chưa định nghĩa phép tính đó.

## 4. Thứ tự mặc định phải rõ và không phụ thuộc bản ghi đến từ đâu

Một API tốt công bố một thứ tự khi client **không truyền `sort`**. Ví dụ:

~~~text
GET /v1/orders

Thứ tự mặc định:
createdAt DESC, id DESC
~~~

Trong SQL:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :page_size;
~~~

Ở đây `created_at` bắt buộc có giá trị và `id` là duy nhất trong tập được truy vấn. Với một tập dữ liệu **không thay đổi** và cùng quy tắc so sánh, hai khóa này xác định thứ tự của mọi bản ghi.

### Vì sao chỉ `createdAt DESC` chưa đủ?

Hai đơn có thể được tạo trong cùng một thời điểm với độ chính xác timestamp của hệ thống:

~~~text
ord_902: createdAt = 2026-11-27T12:00:00Z
ord_903: createdAt = 2026-11-27T12:00:00Z
~~~

Nếu chỉ sắp theo `createdAt DESC`, thứ tự hai đơn này **không được xác định**. Database có thể trả `ord_902` trước ở trang 1 nhưng `ord_903` trước ở lần truy vấn trang 2, tùy kế hoạch truy vấn.

Thêm một khóa duy nhất:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

giải quyết việc phá hòa giữa các timestamp trong một tập dữ liệu cố định.

**ID không cần phản ánh thời gian.** Nếu `id` là UUID hoặc chuỗi opaque, thứ tự lexicographic của nó vẫn có thể là khóa phá hòa hợp lệ miễn có thứ tự so sánh được xác định nhất quán. Không được quảng bá ID ngẫu nhiên là “đơn mới hơn” chỉ vì một số ID đứng trước trong phép so sánh.

### “Stable sort algorithm” không thay thế khóa phá hòa

Một thư viện có thể dùng thuật toán sắp xếp *stable* (giữ tương đối thứ tự đầu vào khi các khóa so sánh bằng nhau). Nhưng nếu thứ tự đầu vào từ database **không ổn định**, thuật toán stable cũng không tạo ra một **total order** có thể lặp lại.

Bảo đảm cần nói ở mức API: **các bản ghi được sắp theo một bộ khóa đủ để xác định thứ tự**, không chỉ “backend dùng stable sort”.

### Phạm vi tính duy nhất của khóa phá hòa

Nếu `id` chỉ duy nhất trong mỗi tenant hoặc dự án, hãy bảo đảm truy vấn đã được ràng buộc đúng tenant/dự án trước khi dùng `id` làm tie-breaker. Nếu API gộp dữ liệu từ nhiều tenant (ví dụ tài khoản quản trị), có thể cần bộ khóa duy nhất như `(tenantId, id)` hoặc một global ID. Không chọn khóa phá hòa dựa trên giả định uniqueness không đúng với phạm vi tập hợp.

## 5. Khi client chỉ định sort, server vẫn phải phá hòa

Một vấn đề thường bị bỏ sót: mặc định đã ổn định nhưng **sort do client chỉ định lại không ổn định**.

~~~text
GET /v1/orders?sort=priority
~~~

Nếu có hàng trăm đơn cùng `priority = 1`, thứ tự giữa chúng vẫn không xác định nếu chỉ sử dụng `priority`. Vì vậy cần chính sách:

> Mỗi phép sắp xếp hợp lệ đều được mở rộng thành một thứ tự hoàn toàn xác định bằng một khóa duy nhất được công bố.

Theo hợp đồng minh họa:

~~~text
Client gửi:      sort=priority
Thứ tự hiệu lực: priority ASC, id DESC

Client gửi:      sort=priority,-createdAt
Thứ tự hiệu lực: priority ASC, createdAt DESC, id DESC

Client gửi:      sort=-createdAt
Thứ tự hiệu lực: createdAt DESC, id DESC

Client gửi:      sort=id
Thứ tự hiệu lực: id ASC
~~~

Nếu client đã chỉ rõ `id`, server **không thêm lại** một khóa `id DESC` trái chiều. Nếu một tổ hợp khóa khác đã được chứng minh duy nhất, server có thể không cần bổ sung, nhưng cách đơn giản và dễ kiểm thử là có **quy tắc phá hòa cố định**.

### Khóa phá hòa có cần nằm trong query string?

Không nhất thiết. API có thể tự thêm `id DESC` và nêu trong tài liệu. Tuy nhiên, để hỗ trợ debug, response có thể công bố:

~~~json
{
  "sort": {
    "requested": ["priority", "-createdAt"],
    "effective": ["priority", "-createdAt", "-id"]
  }
}
~~~

Đây là metadata **tùy chọn theo hợp đồng**, không phải yêu cầu của HTTP. Nếu API có cursor, nó cần giữ nhất quán bộ khóa hiệu lực qua các trang, kể cả khóa phá hòa ngầm định.

## 6. Thứ tự mặc định ổn định không đồng nghĩa trang luôn bất biến

Có **hai khái niệm phải tách biệt**:

1. **Deterministic ordering:** cùng một tập dữ liệu, cùng bộ lọc, cùng phép so sánh và cùng sort keys sẽ cho cùng thứ tự.
2. **Snapshot consistency:** các trang trong một chuỗi phân trang quan sát một tập dữ liệu ở cùng trạng thái logic hoặc cùng snapshot đã được định nghĩa.

Thêm `id` làm tie-breaker giúp điều thứ nhất. Nó **không tự bảo đảm** điều thứ hai khi đơn hàng liên tục được tạo, xóa hoặc cập nhật.

Ví dụ:

~~~text
Tại t0, mặc định createdAt DESC, id DESC:
[A, B, C, D, E, F]

Client lấy trang 1, limit=3:
[A, B, C]

Tại t1, có đơn mới X với createdAt mới hơn A:
[X, A, B, C, D, E, F]

Client lấy trang 2 bằng offset=3:
[C, D, E]
~~~

Kết quả **C bị lặp** dù mỗi truy vấn riêng lẻ đều có ORDER BY hoàn toàn xác định. Nguyên nhân là **dataset đã thay đổi giữa hai request**, không phải thiếu khóa phá hòa.

Phân trang bằng cursor/keyset có thể giảm một số kiểu dịch chuyển do chèn ở phía trước, nhưng nếu bản ghi đổi sort key hoặc dữ liệu bị xóa, vẫn cần định nghĩa thêm kỳ vọng. Muốn “nhìn đúng cùng một tập” qua nhiều trang thì phải xem xét snapshot, watermark, phiên bản tập dữ liệu hoặc cơ chế xuất dữ liệu chuyên biệt.

## 7. Kết hợp filtering, sorting và pagination theo đúng thứ tự logic

Một truy vấn tập hợp thường có các bước logic:

~~~mermaid
flowchart TD
    A["Tập dữ liệu có thể truy cập"] --> B["Áp quyền và phạm vi tenant"]
    B --> C["Áp bộ lọc của client"]
    C --> D["Sắp xếp theo danh sách khóa hiệu lực"]
    D --> E["Chọn trang theo offset hoặc cursor"]
    E --> F["Tạo response + metadata phân trang"]
~~~

Ví dụ:

~~~http
GET /v1/orders?status=confirmed&customerId=cus_104&sort=-createdAt&limit=20 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

Server phải xác định **phạm vi dữ liệu caller được phép xem**, lọc theo `status` và `customerId`, sau đó áp sort và phân trang trong tập còn lại.

Không nên:

- Lấy 20 bản ghi bất kỳ trước rồi mới sort chúng trong bộ nhớ.
- Phân trang rồi mới lọc client-side làm các trang có số phần tử khó dự đoán.
- Dùng sort như một cách vượt qua tenant filter hoặc quyền truy cập.
- Trả một trường sort được yêu cầu nhưng không thực sự dùng nó.

### Sort khác filter

~~~text
?status=confirmed&sort=-createdAt
~~~

`status=confirmed` chọn **những bản ghi nào được xét**; `sort=-createdAt` quyết định **bản ghi nào đứng trước**. Thứ tự parameter trong URI không làm thay đổi mức ưu tiên hai thao tác này.

Nếu client muốn “đơn có giá trị lớn nhất trong số đơn confirmed”, quy trình đúng là lọc `confirmed` trước, rồi `sort=-totalAmountMinor` và lấy trang đầu. Chỉ sort một trang chưa lọc không đáp ứng yêu cầu.

### Total count không quyết định thứ tự

Response có thể cung cấp `totalCount` nếu API hỗ trợ, nhưng con số đó không thay thế quy tắc sort. Với dữ liệu lớn, tính tổng có thể tốn chi phí hoặc thay đổi theo thời gian; cần nói rõ `totalCount` là chính xác tại thời điểm nào, xấp xỉ hay không được cung cấp.

## 8. Offset pagination: phải có ORDER BY và hiểu giới hạn của nó

Một API có thể cho:

~~~text
GET /v1/orders?sort=-createdAt&limit=20&offset=0
GET /v1/orders?sort=-createdAt&limit=20&offset=20
~~~

Mỗi request áp bộ sort hiệu lực:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
~~~

### Những điều cần công bố

- `limit` mặc định và tối đa, ví dụ mặc định `20`, tối đa `100`.
- `offset` bắt đầu từ `0` hay một quy tắc khác.
- Thứ tự hiệu lực khi `sort` vắng mặt.
- `offset` là số vị trí sau khi **lọc và sắp xếp**, không phải ID.
- Bộ lọc và sort phải giữ nguyên khi client duyệt các trang của cùng một truy vấn.
- Hành vi khi offset vượt tập kết quả: thông thường trang rỗng, không phải lỗi 404 của tài nguyên tập hợp.

### Hạn chế trên dữ liệu đang ghi liên tục

Offset là vị trí trong **danh sách ở thời điểm truy vấn**, không phải con trỏ gắn với một bản ghi. Khi có bản ghi chèn/xóa/sửa sort key, các vị trí dịch chuyển. Điều này gây lặp hoặc thiếu dữ liệu qua nhiều trang.

Offset lớn cũng có thể làm database phải quét/bỏ qua nhiều dòng, phụ thuộc kế hoạch thực thi và chỉ mục. Với danh sách lớn được đọc tuần tự hoặc đồng bộ dữ liệu, cursor/keyset thường đáng cân nhắc hơn.

**Không khẳng định thêm `id` vào ORDER BY sẽ sửa mọi vấn đề của offset pagination**. Nó chỉ loại bỏ nhập nhằng thứ tự giữa các bản ghi cùng khóa trong tập dữ liệu đã cố định.

## 9. Keyset/cursor pagination phụ thuộc chặt vào sort keys

Với thứ tự mặc định:

~~~text
createdAt DESC, id DESC
~~~

một cursor có thể ghi nhớ **bộ khóa của phần tử cuối trang**. Giả sử trang đầu kết thúc ở:

~~~json
{
  "createdAt": "2026-11-27T10:00:00Z",
  "id": "ord_901"
}
~~~

Để lấy các phần tử đứng **sau** vị trí này theo cùng sort, predicate về mặt logic là:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (
       created_at < :last_created_at
       OR (
           created_at = :last_created_at
           AND id < :last_id
       )
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size;
~~~

Vì cả hai trường đều sắp **giảm dần**, những giá trị nhỏ hơn nằm phía sau cursor. Ví dụ giả định `created_at` không NULL, `id` duy nhất và cùng quy tắc so sánh ở các lần truy vấn.

### Vì sao phải lưu cả timestamp và ID?

Nếu cursor chỉ giữ `createdAt`:

~~~text
createdAt = 2026-11-27T10:00:00Z
~~~

và có nhiều đơn cùng timestamp, điều kiện `created_at < :last_created_at` sẽ bỏ qua **các đơn cùng timestamp chưa trả ở trang trước**. Nếu dùng `<=`, nó có thể trả lặp các đơn trước đó. Khóa `id` phá hòa giúp xác định ranh giới chính xác.

### Ví dụ response dùng opaque cursor

~~~http
GET /v1/orders?status=confirmed&sort=-createdAt&limit=2 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "data": [
    {
      "id": "ord_903",
      "createdAt": "2026-11-27T12:00:00Z",
      "status": "confirmed"
    },
    {
      "id": "ord_902",
      "createdAt": "2026-11-27T12:00:00Z",
      "status": "confirmed"
    }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "cur_opaque_example_1"
  }
}
~~~

Client lấy tiếp:

~~~http
GET /v1/orders?status=confirmed&sort=-createdAt&limit=2&cursor=cur_opaque_example_1 HTTP/1.1
~~~

`cur_opaque_example_1` chỉ là **placeholder minh họa**, không phải thuật toán mã hóa cursor. API nên tạo cursor thật có nội dung và cơ chế toàn vẹn phù hợp, đồng thời không yêu cầu client tự suy ra bộ khóa từ ID đã nhận.

### Cursor cần gắn với những gì?

Một cursor có thể mang hoặc tham chiếu:

- Phiên bản schema/format của cursor.
- Bộ sort **hiệu lực**, gồm các khóa phá hòa.
- Giá trị khóa cuối trang và cách xử lý NULL.
- Bộ lọc, phạm vi tenant/quyền hoặc một dấu xác nhận truy vấn tương ứng.
- Snapshot/watermark nếu API hỗ trợ nhất quán nhiều trang.
- Thời hạn hiệu lực và phiên bản thuật toán so sánh khi cần.

Không nhất thiết nhúng mọi thứ nguyên văn trong query parameter. Một cursor có thể là token được ký hoặc ánh xạ tới state lưu server-side. Nếu dùng Base64, **Base64 không phải mã hóa bảo mật**; nội dung vẫn đọc được sau giải mã. Nếu chứa dữ liệu nhạy cảm cần bảo mật, phải chọn cơ chế phù hợp, chẳng hạn authenticated encryption hoặc token tham chiếu server-side, bên cạnh cơ chế kiểm tra toàn vẹn.

**Không tin cursor do client tự sửa.** Nếu client thay giá trị khóa, tenant hoặc filter, server phải phát hiện hoặc ngăn việc vượt phạm vi dữ liệu được phép.

## 10. Cursor với nhiều trường và chiều sắp xếp khác nhau

Với sort hiệu lực:

~~~text
priority ASC, createdAt DESC, id DESC
~~~

cursor sau một đơn có các giá trị:

~~~text
lastPriority   = 2
lastCreatedAt  = 2026-11-27T12:00:00Z
lastId         = ord_902
~~~

Điều kiện lấy phần tử đứng sau cursor theo thứ tự từ trái sang phải:

~~~sql
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (
       priority > :last_priority
       OR (
            priority = :last_priority
            AND created_at < :last_created_at
          )
       OR (
            priority = :last_priority
            AND created_at = :last_created_at
            AND id < :last_id
          )
  )
ORDER BY priority ASC, created_at DESC, id DESC
LIMIT :page_size;
~~~

Giả định `priority` và `created_at` đều **NOT NULL**, `id` duy nhất và so sánh cùng kiểu dữ liệu/index. Hướng dấu so sánh phụ thuộc **ASC hay DESC của từng trường**:

- ASC: giá trị lớn hơn nằm phía sau.
- DESC: giá trị nhỏ hơn nằm phía sau.
- Chỉ xét trường thứ hai khi trường thứ nhất bằng nhau.
- Chỉ xét khóa ID khi các trường đứng trước đều bằng nhau.

Không thể áp máy móc một predicate kiểu `createdAt < lastCreatedAt` cho mọi sort, đặc biệt khi có ASC, DESC trộn nhau, NULL, collation không đơn giản hoặc sort theo giá trị tính toán.

### Kết hợp với giá trị NULL

Khi sort có trường nullable, predicate keyset cần xử lý **nhóm NULL** theo quy tắc cụ thể, thường bằng một thành phần thứ tự phụ hoặc nhánh điều kiện riêng. Không đơn thuần dùng `field > :lastValue` khi `lastValue IS NULL`, vì các phép so sánh với NULL trong SQL không hoạt động như số hay chuỗi thông thường.

Nếu API hỗ trợ nhiều dạng sort phức tạp, có thể cân nhắc sử dụng chức năng keyset của query builder được kiểm thử kỹ, hoặc **giới hạn những sort được phép dùng cùng cursor**. Đừng quảng cáo “cursor hoạt động với mọi sort” nếu implementation không bảo đảm điều đó.

## 11. Giá trị NULL, field thiếu và giá trị rỗng cần thứ tự rõ ràng

Một bảng đơn hàng có thể có `shippedAt = NULL` vì chưa giao hàng. Nếu cho:

~~~text
sort=shippedAt
sort=-shippedAt
~~~

API cần nói **NULL đứng đầu hay cuối** cho từng chiều. Thứ tự mặc định của NULL trong SQL khác nhau giữa database/kiểu truy vấn; không nên phụ thuộc vào tình cờ của hệ quản trị.

Một chính sách nhất quán có thể là:

> Giá trị NULL đứng cuối trong cả sắp tăng và giảm; các bản ghi có cùng giá trị hoặc đều NULL được phá hòa bằng `id DESC`.

Ví dụ SQL trong hệ quản trị hỗ trợ cú pháp tương ứng:

~~~sql
ORDER BY shipped_at ASC NULLS LAST, id DESC;
~~~

~~~sql
ORDER BY shipped_at DESC NULLS LAST, id DESC;
~~~

Cú pháp `NULLS LAST` không được hỗ trợ giống nhau ở mọi database; có thể cần biểu thức CASE hoặc cách viết khác. API phải cam kết **hành vi quan sát được**, không cam kết dùng một cú pháp SQL nhất định.

### Phân biệt các trường hợp

| Giá trị | Có giống nhau trong sắp xếp không? | Cần quyết định |
| --- | --- | --- |
| `null` | Biểu thị không có giá trị ở một field nullable | NULL first/last |
| Field vắng mặt trong JSON | Không luôn đồng nghĩa NULL trong dữ liệu gốc | Schema và projection |
| Chuỗi rỗng `""` | Là một chuỗi có độ dài 0 | Vị trí trong collation, có chấp nhận không |
| Khoảng trắng `" "` | Không giống chuỗi rỗng | Có trim trước sort không |
| `0` | Số hợp lệ, không phải null | Sort số học |
| Chuỗi `"0"` | Có kiểu string | Sort theo collation/chuỗi nếu schema cho phép |

Không tự “điền NULL bằng 0” cho số tiền hoặc ngày để dễ sort, nếu điều đó làm đổi ý nghĩa nghiệp vụ.

### JSON response cần trung thực

Nếu API trả `shippedAt: null` cho đơn chưa giao, hợp đồng sort phải dùng ngữ nghĩa của giá trị đó. Nếu API ẩn field theo quyền, việc cho phép sort trên field ẩn có thể tiết lộ thông tin gián tiếp; nên đánh giá cả chính sách phân quyền đối với các khóa sort.

## 12. Chuỗi Unicode, case, dấu và collation ảnh hưởng thứ tự

Sắp xếp theo `customerName` có thể phức tạp hơn sắp số nguyên.

~~~text
An
Án
anh
Bình
binh
Đạt
dat
~~~

Thứ tự phụ thuộc:

- So sánh theo mã điểm/byte hay quy tắc ngôn ngữ.
- Có phân biệt chữ hoa/thường không.
- Có phân biệt dấu tiếng Việt không.
- Có chuẩn hóa Unicode NFC/NFD hay không.
- Có loại bỏ khoảng trắng đầu/cuối hoặc ký tự đặc biệt không.
- Phiên bản Unicode/ICU hoặc collation của database.
- Quy tắc phá hòa khi collation coi hai tên khác nhau là tương đương.

Không có một thứ tự chữ cái “mặc nhiên đúng” cho mọi ngôn ngữ. Với một danh sách dùng để hiển thị cho người Việt, collation tiếng Việt có thể phù hợp. Với API tích hợp cần cursor ổn định, phải công bố hoặc kiểm thử chính xác cách so sánh và **luôn phá hòa bằng ID duy nhất**.

### Thứ tự hiển thị và thứ tự định danh không giống nhau

Hai tên `An` và `an` có thể bằng nhau dưới collation không phân biệt hoa thường. Nhưng chúng vẫn có thể thuộc hai khách hàng khác ID. Vì vậy:

~~~text
sort=customerName
→ customerName theo collation đã chọn, sau đó id DESC
~~~

Không dùng phép so sánh tên để suy ra rằng hai tài nguyên là một. Tương tự, một khóa search không dấu không nên thay thế khóa định danh.

### Thay collation là thay đổi có thể phá tương thích

Nếu backend đổi từ so sánh byte sang locale-aware collation, thứ tự nhiều bản ghi có thể đổi mà JSON schema không đổi. Cursor cũ có thể trỏ tới ranh giới không còn ý nghĩa giống trước. Đây là thay đổi hợp đồng về **ordering semantics**, có thể cần phiên bản cursor mới, hết hạn cursor cũ hoặc giai đoạn chuyển đổi.

## 13. Ngày giờ, số tiền, enum và trường tính toán

### Ngày giờ

Với `createdAt`:

- So sánh theo **thời điểm thực tế**, không theo chuỗi hiển thị tùy locale.
- Quy định độ chính xác (giây, mili giây, micro giây...) và không tự giả định timestamp luôn duy nhất.
- Chuẩn hóa timezone trong lưu trữ/so sánh (thường UTC) và biểu diễn theo một quy tắc thời gian rõ ràng.
- Nếu dữ liệu chỉ có ngày địa phương, cần xác định timezone/ngữ nghĩa ngày trước khi so sánh.
- Phá hòa bằng `id` hoặc khóa duy nhất khác.

Ví dụ hai timestamp `2026-11-27T10:00:00Z` và `2026-11-27T17:00:00+07:00` là **cùng thời điểm**, không nên được coi là hai thời điểm khác nhau chỉ do chuỗi khác.

### Số tiền và số thập phân

~~~text
"100" < "20"  (có thể đúng theo so sánh chuỗi)
100   > 20    (đúng theo so sánh số)
~~~

Nếu `totalAmountMinor` là số nguyên đơn vị nhỏ nhất của tiền tệ, sắp số học. Nếu số tiền ở dạng decimal, dùng kiểu chính xác phù hợp; không biến thành chuỗi rồi sắp lexicographic.

Với danh sách chứa nhiều tiền tệ, `sort=totalAmountMinor` có thể **không có ý nghĩa so sánh kinh tế trực tiếp** khi không quy đổi. Hợp đồng phải giải thích có sắp theo số thô, theo tiền tệ riêng hoặc theo giá trị quy đổi ở tỷ giá xác định.

### Enum trạng thái và độ ưu tiên nghiệp vụ

Các trạng thái như:

~~~text
draft
confirmed
fulfilled
cancelled
~~~

không mặc nhiên có thứ tự nghiệp vụ tương ứng với alphabet. Nếu API hỗ trợ `sort=status`, phải định nghĩa sắp theo tên enum hay thứ tự ưu tiên do nghiệp vụ đặt ra. Với `priority`, cần ghi rõ `1` cao hơn hay thấp hơn `3` để tránh client hiểu sai.

### Giá trị tính toán và dữ liệu biến động

Sort theo `estimatedDeliveryTime`, `stockAvailable` hay `riskScore` có thể tốn chi phí và thay đổi rất nhanh. Một record có thể di chuyển vị trí giữa hai trang vì **sort key được tính lại**. Nếu cho phép, API nên nói rõ tính mới của dữ liệu, giới hạn truy vấn và mức độ nhất quán; nếu không bảo đảm keyset pagination, có thể không hỗ trợ cursor cho kiểu sort đó.

## 14. Sort và hiệu năng: mọi trường đều có giá

Cho client sort theo bất kỳ thuộc tính nào có thể dẫn đến:

- Sắp xếp lượng lớn dữ liệu trong bộ nhớ hoặc trên đĩa.
- Không dùng được chỉ mục phù hợp với `WHERE` và `ORDER BY`.
- JOIN nhiều bảng chỉ để lấy giá trị sort.
- Dùng biểu thức/locale collation đắt và khó dùng index.
- Query latency tăng mạnh khi offset lớn.
- Gây tải cho toàn hệ thống nếu client cố ý tạo các sort phức tạp.

Ví dụ với truy vấn phổ biến:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :page_size;
~~~

Một chỉ mục có thể cân nhắc (cú pháp minh họa của một số database):

~~~sql
CREATE INDEX orders_tenant_status_created_id_idx
ON orders (tenant_id, status, created_at DESC, id DESC);
~~~

Chỉ mục cần được chọn theo **truy vấn thực tế**, tính chọn lọc, phiên bản database, kích thước dữ liệu và chi phí ghi. Đây không phải lời hứa rằng chỉ mục trên luôn tối ưu, cũng không đồng nghĩa phải tạo một chỉ mục cho mọi tổ hợp sort có thể có.

### Giới hạn bề mặt sort

Một hợp đồng thực tế có thể giới hạn:

- Tối đa **3 trường sort do client chỉ định**.
- Chỉ cho những field công bố, ví dụ `createdAt`, `priority`, `totalAmountMinor`, `id`.
- Không cho sort trên mảng, JSON blob, trường bí mật hoặc phép tính chưa được hỗ trợ.
- Dùng query timeout/rate limit phù hợp với tải.
- Giới hạn `limit` và không cho offset vượt ngưỡng nếu hiệu năng không đáp ứng.
- Theo dõi metric latency và plan của các kiểu sort phổ biến.

Hạn chế có chủ đích thường tốt hơn việc công bố “sort theo mọi field” nhưng chỉ hoạt động nhanh với một vài trường.

## 15. Bảo mật: không ghép tên trường sort thô vào SQL

Một lỗi nguy hiểm khi xử lý `sort` là coi input của client như một đoạn SQL:

~~~python
# Ví dụ sai, không sử dụng trong sản phẩm:
query = "SELECT * FROM orders ORDER BY " + user_sort
~~~

Ngay cả khi các giá trị query được bind bằng parameter, tên cột và chiều ASC/DESC **không thể được bind như một giá trị dữ liệu thông thường** trong hầu hết cách dùng SQL. Ghép thẳng `sort` vào chuỗi SQL có thể dẫn đến SQL injection, lỗi truy vấn hoặc thực thi một biểu thức tốn tài nguyên.

### Dùng allowlist và ánh xạ cố định

~~~python
SORT_COLUMNS = {
    "createdAt": "created_at",
    "priority": "priority",
    "totalAmountMinor": "total_amount_minor",
    "id": "id",
}

def parse_sort(raw: str | None):
    if raw is None:
        return [("createdAt", "DESC"), ("id", "DESC")]

    if not raw:
        raise ValueError("INVALID_SORT")

    tokens = raw.split(",")
    if len(tokens) > 3:
        raise ValueError("TOO_MANY_SORT_FIELDS")

    result = []
    seen = set()
    for token in tokens:
        if not token:
            raise ValueError("INVALID_SORT")

        descending = token.startswith("-")
        field = token[1:] if descending else token
        if field not in SORT_COLUMNS or field in seen:
            raise ValueError("INVALID_SORT_FIELD")

        seen.add(field)
        result.append((field, "DESC" if descending else "ASC"))

    if "id" not in seen:
        result.append(("id", "DESC"))

    return result

def order_by_sql(parsed_sort):
    # Những mảnh này chỉ được sinh từ bản đồ đáng tin và ASC/DESC cố định.
    return ", ".join(
        SORT_COLUMNS[field] + " " + direction
        for field, direction in parsed_sort
    )
~~~

Ví dụ:

~~~python
assert order_by_sql(parse_sort("priority,-createdAt")) == (
    "priority ASC, created_at DESC, id DESC"
)

assert order_by_sql(parse_sort(None)) == (
    "created_at DESC, id DESC"
)
~~~

Đây là **mã minh họa parser và xây phần ORDER BY**, không phải hàm thực thi truy vấn hoàn chỉnh. Query thực tế vẫn phải bind `tenantId`, `status`, `limit` và các giá trị khác, đồng thời giới hạn kiểu dữ liệu/số trường hợp lệ.

### Bảo vệ dữ liệu theo quyền

Một trường có thể tồn tại trong database nhưng không nên được công bố làm sort key nếu caller không được phép biết nó. Ví dụ `fraudRiskScore` hoặc `internalMargin` có thể bị suy ra tương đối thông qua thứ tự kết quả, dù field không xuất hiện trong body.

Quyền sort phải thống nhất với chính sách truy cập dữ liệu. Bộ lọc theo tenant và phân quyền tài nguyên cần được áp dụng **trước khi sắp xếp và phân trang**. Một cursor cũng không được phép mở lại tập dữ liệu của tenant khác.

## 16. Lỗi hợp đồng khi sort không hợp lệ

Một API cần quyết định phản hồi ra sao nếu client gửi:

~~~text
?sort=unknownField
?sort=createdAt,createdAt
?sort=-createdAt,
?sort=
?sort=createdAt,-id,priority,totalAmountMinor
~~~

Theo quy ước minh họa, server **từ chối yêu cầu sai** thay vì im lặng bỏ trường không được hỗ trợ.

~~~http
GET /v1/orders?sort=unknownField HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-sort",
  "title": "Tham số sắp xếp không hợp lệ",
  "status": 400,
  "code": "INVALID_SORT_FIELD",
  "detail": "Trường sắp xếp không được hỗ trợ.",
  "allowedFields": [
    "createdAt",
    "priority",
    "totalAmountMinor",
    "id"
  ]
}
~~~

`code` và `allowedFields` là extension do API định nghĩa, không phải thành viên chuẩn bắt buộc của Problem Details. Không trả chi tiết tên cột nhạy cảm hoặc SQL nội bộ trong lỗi. API khác có thể dùng `422` nếu nhất quán với chính sách validation; quan trọng là client có thể phân biệt lỗi request với tình trạng server tạm quá tải.

### Cursor không hợp lệ là lỗi khác sort không hợp lệ

Nếu client đổi sort/filter trong khi dùng cursor cũ:

~~~text
Trang 1: ?status=confirmed&sort=-createdAt&limit=20
Trang 2: ?status=cancelled&sort=priority&cursor=<cursor-cua-trang-1>
~~~

server nên từ chối hoặc có quy tắc xác minh hợp đồng rõ ràng, không tự sử dụng cursor không tương thích trong một truy vấn mới.

Tùy thiết kế, `400 Bad Request` có thể phù hợp cho cursor sai cú pháp/không khớp truy vấn, còn cursor hết hạn có thể dùng `400` hoặc một status khác **được công bố nhất quán**. Không mặc định `410 Gone` là bắt buộc cho mọi cursor hết hạn; đó là một lựa chọn API nếu phù hợp ngữ nghĩa tài nguyên.

## 17. Phân trang trên dữ liệu thay đổi: chọn mức bảo đảm

Một API đơn hàng thường không có danh sách bất biến: người dùng tạo, sửa, hủy đơn trong lúc client lật trang.

| Mức bảo đảm | Ý nghĩa | Hạn chế |
| --- | --- | --- |
| Thứ tự mặc định + unique tie-breaker | Cùng dữ liệu, cùng sort, cùng thứ tự | Không ngăn dịch chuyển qua thời gian |
| Offset pagination | Dễ nhảy tới trang số N | Dễ lặp/thiếu khi chèn/xóa trước offset |
| Keyset/cursor pagination | Duyệt theo ranh giới khóa, thường hiệu quả cho danh sách dài | Sort key biến động vẫn có thể gây lặp/thiếu |
| Snapshot/watermark | Đọc theo một trạng thái logic hoặc thời điểm cắt đã quy định | Cần hạ tầng/chi phí lưu hoặc truy vấn dữ liệu lịch sử |
| Export job | Tạo bản xuất có ID và thời điểm chốt | Không còn là phản hồi tức thời |

### Chèn bản ghi mới

Với cursor theo `createdAt DESC, id DESC`, một bản ghi mới có timestamp mới hơn vị trí đầu tiên thường nằm **trước cursor** và không chen vào trang tiếp theo. Điều này tránh kiểu lặp do offset dịch chuyển về sau, nhưng bản ghi mới ấy cũng **không xuất hiện trong đợt duyệt đang tiếp tục**. Đây có thể là hành vi mong muốn: client sẽ làm một lần tải mới sau đó.

### Cập nhật sort key

Nếu một đơn đang ở trang sau được tăng `priority` làm nó đứng trước cursor, client có thể không còn gặp đơn đó khi duyệt tiếp. Nếu một đơn đã được trả trước đó bị giảm ưu tiên làm nó đứng sau cursor, nó có thể xuất hiện lại. Cursor không biến một danh sách mutable thành snapshot.

### Snapshot và tính nhất quán của replica

Nếu quy trình yêu cầu **không lặp và không thiếu trên một tập dữ liệu được chốt**, cân nhắc:

- Truy vấn theo snapshot được backend duy trì hoặc có dữ liệu lịch sử.
- Watermark thời gian/phiên bản được định nghĩa rõ, đi cùng các điều kiện về thay đổi sau mốc đó.
- Export job tạo tài nguyên kết quả bất biến, dễ tải và đối soát.
- Cơ chế đồng bộ dựa trên event log hoặc change feed thay vì duyệt một danh sách mutable.

Một điều kiện `createdAt <= watermark` **không tự bảo đảm snapshot hoàn toàn** nếu các record cũ còn có thể bị cập nhật/xóa, hoặc dữ liệu được backfill với timestamp cũ. Phải định nghĩa rõ thời điểm/cơ chế đóng băng tập dữ liệu.

## 18. Sắp xếp giữa nhiều dịch vụ và replica

Đôi khi danh sách được hợp nhất từ nhiều nguồn: đơn hàng từ nhiều kho, chi nhánh hoặc khu vực.

~~~mermaid
flowchart LR
    A["Client"] --> G["Collection API"]
    G --> S1["Region A"]
    G --> S2["Region B"]
    G --> S3["Region C"]
    S1 --> M["Merge theo comparator chung"]
    S2 --> M
    S3 --> M
    M --> R["Kết quả đã sort + trang"]
~~~

Nếu mỗi region dùng collation khác nhau, timezone khác hoặc độ chính xác timestamp khác, việc chỉ ghép danh sách đã sort từ mỗi nguồn chưa đủ để tạo một thứ tự chung đúng.

Hợp đồng hợp nhất cần xác định:

- Comparator thống nhất cho mọi field.
- Kiểu dữ liệu và độ chính xác chung, nhất là timestamp và số.
- Khóa phá hòa duy nhất **trên toàn bộ tập hợp được hợp nhất**.
- Cách lấy đủ phần tử từ mỗi nguồn để chọn top-N toàn cục, thay vì lấy N bản ghi bất kỳ mỗi nơi.
- Chính sách khi một nguồn tạm lỗi: fail cả request hay trả dữ liệu không đầy đủ có gắn trạng thái rõ?
- Cursor chứa vị trí của từng nguồn hoặc một chiến lược toàn cục phù hợp.

**Không trả `200 OK` như thể kết quả là đầy đủ nếu hệ thống đã bỏ một vùng dữ liệu mà không có hợp đồng cho partial result.** Nếu có hỗ trợ partial success, phải công bố ý nghĩa status, metadata thiếu dữ liệu và hành vi tiếp tục.

### Phá hòa khi ID không duy nhất toàn hệ thống

Nếu region A và B đều có đơn `ord_17`, dùng `id` đơn lẻ không đủ làm tie-breaker. Có thể dùng global ID hoặc bộ `(regionId, id)` ổn định. Nếu quyền truy cập giới hạn theo vùng, phải tuân thủ điều đó xuyên suốt việc sort và phân trang.

## 19. Công bố sort trong OpenAPI và tài liệu tích hợp

Một trích đoạn OpenAPI 3.0.3 minh họa:

~~~yaml
openapi: 3.0.3
info:
  title: Orders Integration API
  version: 1.0.0

paths:
  /v1/orders:
    get:
      summary: Liệt kê đơn hàng
      parameters:
        - in: query
          name: status
          required: false
          schema:
            type: string
        - in: query
          name: sort
          required: false
          description: >
            Danh sách tối đa ba trường, phân tách bằng dấu phẩy.
            Không có tiền tố là ASC, dấu - là DESC.
            Các trường hợp lệ: createdAt, priority,
            totalAmountMinor, id.
            Nếu không truyền: -createdAt,-id.
            Khi sort chưa chứa id, server thêm -id để phá hòa.
            NULL đứng cuối ở cả hai chiều đối với trường nullable.
          schema:
            type: string
          example: priority,-createdAt
        - in: query
          name: limit
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - in: query
          name: cursor
          required: false
          description: >
            Cursor opaque nhận từ page.nextCursor.
            Chỉ dùng tiếp với cùng filter và sort.
          schema:
            type: string
      responses:
        '200':
          description: Danh sách theo thứ tự và phân trang đã công bố
        '400':
          description: Tham số sort hoặc cursor không hợp lệ
~~~

Đây là **trích đoạn học tập**, chưa đủ schema body, phân quyền và error contract. Khi xuất bản thực tế, nên có ví dụ request–response cho nhiều sort, quy tắc NULL, các trường hợp cursor hết hạn và tính nhất quán khi dữ liệu đổi.

### Tài liệu nên có bảng field thật sự cho phép sort

| Field | Kiểu | Chiều cho phép | Null policy | Ghi chú |
| --- | --- | --- | --- | --- |
| `createdAt` | Timestamp | ASC, DESC | Không NULL | So sánh theo thời điểm UTC |
| `priority` | Integer | ASC, DESC | NULLS LAST | Số nhỏ hơn là ưu tiên cao |
| `totalAmountMinor` | Integer | ASC, DESC | Không NULL | Giá trị đơn vị nhỏ nhất, cùng currency hoặc quy tắc rõ |
| `id` | Opaque string | ASC, DESC | Không NULL | Thứ tự lexical ổn định để phá hòa |

Nếu `customerName` được hỗ trợ, cần mô tả thêm collation/locale và tác động đến cursor. Không nên đưa `customerName` vào ví dụ sort nếu implementation thực tế chưa xác định cách so sánh.

## 20. Kiểm thử hợp đồng: không chỉ xem kết quả “có vẻ đúng”

Bộ test cần kiểm chứng cả **thứ tự cuối cùng** và khả năng phân trang qua tie:

| Test case | Đầu vào | Điều cần xác nhận |
| --- | --- | --- |
| Không truyền sort | `GET /orders` | Default `createdAt DESC, id DESC` |
| Một trường tăng | `sort=priority` | `priority ASC`, phá hòa `id DESC` |
| Một trường giảm | `sort=-createdAt` | Ngày mới trước, ID phá hòa |
| Hai trường trộn chiều | `sort=priority,-createdAt` | So sánh trái sang phải đúng |
| Đổi thứ tự trường | `sort=-createdAt,priority` | Kết quả có thể khác kiểu trước |
| Nhiều bản ghi cùng timestamp | Nạp 10 đơn cùng `createdAt` | Không đổi chỗ bất định khi dữ liệu cố định |
| ID là chuỗi opaque | Nạp ID gần giống, không tuần tự | Comparator nhất quán, không giả định ID là ngày |
| Trường NULL | `sort=priority` với NULL | NULLS LAST và ID phá hòa |
| Chuỗi Unicode/locale | `sort=customerName` nếu có | Comparator/collation đã công bố |
| Numeric vs string | Giá trị 2, 10, 100 | Sắp số học, không sắp chuỗi |
| Không có bản ghi | Filter không có kết quả | `200` với mảng rỗng theo hợp đồng |
| Sort không hợp lệ | `sort=unknownField` | Lỗi có cấu trúc, không im lặng bỏ qua |
| Sort lặp | `sort=priority,-priority` | Lỗi theo quy tắc đã chọn |
| Vượt số trường | 4 trường khi tối đa 3 | Lỗi giới hạn sort |
| Cursor và sort khác nhau | Cursor tạo từ sort khác | Không cho tiếp tục sai ngữ nghĩa |
| Keyset ở tie timestamp | Cursor sau một record trong nhóm tie | Không bỏ qua record còn lại cùng timestamp |
| Chèn bản ghi mới khi duyệt | Trang 1 rồi insert | Ghi rõ giới hạn live pagination |
| Cập nhật priority giữa trang | Thay sort key | Thấy hạn chế hoặc cơ chế snapshot đã cam kết |
| Nhiều replica | Gọi các replica khác nhau cùng dataset | Same effective order |
| Tenant filter | Dùng hai token tenant | Không rò record hoặc sort key không được phép |
| Query performance | Tập dữ liệu lớn, sort phổ biến | Latency và mức tài nguyên đáp ứng SLO |

### Kiểm thử thứ tự bằng comparator của hợp đồng

Đừng chỉ kiểm tra số phần tử hoặc status `200`. Có thể viết test tạo một bộ dữ liệu nhỏ **có chủ đích chứa các khóa trùng**, rồi khẳng định danh sách ID trả về đúng thứ tự mong đợi.

~~~python
# Fixture minh họa:
orders = [
    {"id": "ord_902", "priority": 2, "createdAt": 12},
    {"id": "ord_901", "priority": 1, "createdAt": 10},
    {"id": "ord_903", "priority": 2, "createdAt": 12},
    {"id": "ord_906", "priority": 1, "createdAt": 9},
]

# Theo priority ASC, createdAt DESC, id DESC:
expected_ids = ["ord_901", "ord_906", "ord_903", "ord_902"]

# Phần kiểm thử thực tế sẽ gọi API, gom các ID theo thứ tự,
# rồi so sánh với expected_ids; không chỉ kiểm tra 200.
~~~

Dữ liệu kiểm thử này đủ nhỏ để kiểm chứng bằng tay, nhưng chứa đúng trường hợp **tie** mà một truy vấn sai thiếu `id` dễ bỏ sót.

## 21. Khi nào thay đổi default sort là breaking change?

Một API từng trả mặc định:

~~~text
-createdAt,-id
~~~

Nếu sau đó đổi thành:

~~~text
priority,-createdAt,-id
~~~

thì client không truyền `sort` có thể nhận **danh sách đầu tiên hoàn toàn khác**. Dù response JSON có cùng schema, đây vẫn có thể là một **breaking change về hành vi** đối với dashboard, luồng đồng bộ, bot xử lý dữ liệu và những bên đang phụ thuộc vào quy tắc cũ.

Tương tự, các thay đổi sau có thể ảnh hưởng tính tương thích:

- Đổi từ ASC sang DESC.
- Đổi cách xử lý NULL từ đầu sang cuối.
- Đổi collation hoặc Unicode normalization.
- Đổi đơn vị số/timestamp dùng làm sort key.
- Loại bỏ field sort đang hỗ trợ.
- Đổi chính sách phá hòa khiến cursor hoặc các trang trả thứ tự khác.
- Đổi cấu trúc cursor mà không có cơ chế phiên bản hoặc thời hạn chuyển đổi.
- Đổi hành vi khi sort sai từ lỗi sang im lặng bỏ qua.

### Cách triển khai an toàn hơn

1. Mô tả hành vi hiện tại và những client đang sử dụng.
2. Thêm sort tùy chọn mới trước khi thay default nếu được.
3. Phân tích ảnh hưởng tới cursor, cache key và kết quả phân trang.
4. Công bố phiên bản API hoặc kế hoạch chuyển đổi khi cần.
5. Duy trì test của thứ tự cũ trong giai đoạn hỗ trợ.
6. Theo dõi lỗi, phản hồi từ đối tác và số request dùng kiểu cũ.
7. Không đổi dữ liệu/ngữ nghĩa sort ngầm định chỉ vì backend đổi database.

Việc thay đổi index nội bộ có thể không phá contract nếu **thứ tự quan sát được vẫn giống nhau**. Trái lại, đổi collation có thể phá contract dù không đổi endpoint hoặc DTO.

## 22. Case study: danh sách đơn hàng cho hệ thống bán hàng và kho

**Yêu cầu nghiệp vụ:** Hệ thống bán hàng cần hiển thị đơn confirmed theo ưu tiên xử lý. Hệ thống kho cần duyệt nhiều trang để đồng bộ các đơn đang chờ xuất; danh sách có thể được cập nhật liên tục.

### Hợp đồng đã chọn

- Endpoint: `GET /v1/orders`.
- Filter: `status`, `customerId`, theo quyền caller.
- Sort mặc định: `createdAt DESC, id DESC`.
- Sort hỗ trợ: `createdAt`, `priority`, `totalAmountMinor`, `id`.
- Cú pháp: `sort=priority,-createdAt`.
- Khóa phá hòa: `id DESC` nếu client chưa sắp theo ID.
- NULL của `priority`: luôn đứng cuối.
- Page limit: mặc định 20, tối đa 100.
- Cursor: opaque, gắn với filter và sort hiệu lực.
- Live pagination: thứ tự được xác định trên dữ liệu quan sát ở từng request; **không hứa snapshot toàn bộ danh sách** trừ khi client dùng cơ chế xuất dữ liệu được công bố.
- Export job: cung cấp khi cần bản dữ liệu được chốt để đối soát.

### Luồng hiển thị đơn hàng

~~~mermaid
sequenceDiagram
    participant C as Sales UI
    participant A as Orders API
    C->>A: GET /orders?status=confirmed&sort=priority,-createdAt&limit=2
    A-->>C: 200 + data + nextCursor
    C->>A: GET ... cùng filter/sort + cursor
    A-->>C: 200 + data tiếp theo
~~~

Khi hiển thị, UI giữ `sort` đã chọn để người dùng hiểu vì sao đơn ưu tiên cao đứng trước; nếu sort key được cập nhật trong lúc duyệt, UI có thể hiển thị lời nhắc tải lại danh sách để thấy thứ tự mới.

### Luồng đồng bộ đòi dữ liệu không thiếu

Nếu bên kho cần đảm bảo **đã xuất đầy đủ danh sách tại một mốc cố định**, không nên mặc định lặp GET offset trên tập hợp đang thay đổi là đủ. Có thể thiết kế:

~~~http
POST /v1/order-export-jobs HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "status": "confirmed",
  "sort": ["-createdAt", "-id"]
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-export-jobs/job_913
Content-Type: application/json

{
  "id": "job_913",
  "status": "queued"
}
~~~

Khi job hoàn tất, backend cung cấp tệp hoặc kết quả theo schema và snapshot policy. Đây là **một lựa chọn kiến trúc** khi yêu cầu đối soát mạnh; không phải mọi API phân trang đều cần export job.

Bài học lớn từ case study: **phân trang phục vụ trải nghiệm đọc dữ liệu sống** và **xuất/đồng bộ dữ liệu nhất quán** có thể cần hai cơ chế khác nhau.

## 23. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| “Không `ORDER BY` thì database vẫn trả theo khóa chính” | SQL không cam kết thứ tự không chỉ định | Công bố ORDER BY rõ |
| “Sắp theo createdAt là đủ vì timestamp luôn khác nhau” | Có thể trùng theo độ chính xác hoặc batch insert | Thêm tie-breaker duy nhất |
| “Thuật toán stable sort đã bảo đảm thứ tự API” | Input có thể bất định | Tạo total order bằng bộ khóa |
| “Thứ tự các trường trong sort không quan trọng” | Mức ưu tiên từ trái sang phải | Test đảo thứ tự |
| “Thêm id phá hòa sẽ sửa mọi vấn đề pagination” | Dữ liệu có thể đổi giữa request | Phân biệt deterministic order và snapshot |
| “Offset 20 luôn chỉ trang thứ hai của tập bất biến” | Chèn/xóa làm dịch chuyển vị trí | Xem xét cursor hoặc snapshot |
| “Cursor chỉ cần lưu createdAt” | Trùng timestamp làm bỏ sót/lặp | Lưu mọi sort key, gồm ID |
| “ASC/DESC có thể dùng cùng dấu so sánh cursor” | Hướng predicate khác nhau | Predicate lexicographic đúng chiều |
| “NULL mặc định giống nhau ở mọi DB” | Database có quy tắc khác nhau | Định nghĩa NULLS LAST/FIRST |
| “Case-insensitive luôn đồng nghĩa bỏ dấu” | Hai quy tắc khác nhau | Công bố collation rõ |
| “Sắp tiền dưới dạng string tương đương số học” | Thứ tự lexicographic khác numeric | Dùng kiểu dữ liệu đúng |
| “Mọi field DB đều an toàn cho sort” | Lộ thông tin và truy vấn nặng | Allowlists theo quyền |
| “Bind một string `ORDER BY` là đủ chống SQL injection” | Identifier/direction không phải giá trị bind thông thường | Ánh xạ tên trường cố định |
| “Cursor Base64 là bí mật và không bị sửa” | Base64 chỉ là encoding | Ký/xác thực và bảo vệ dữ liệu nhạy cảm |
| “Đổi mặc định sort là thay đổi giao diện không ảnh hưởng client” | Thứ tự là hành vi API | Đánh giá breaking change |

## 24. Checklist trước khi công bố truy vấn có sắp xếp

- [ ] Endpoint tập hợp có **thứ tự mặc định** được mô tả rõ.
- [ ] Mọi sort cho phép đều có **khóa phá hòa đủ duy nhất** theo phạm vi dữ liệu.
- [ ] Cú pháp field, dấu `-`, ưu tiên trái sang phải, field lặp và tham số rỗng được quy định.
- [ ] Có allowlist field/chiều, giới hạn số trường, page size và mức tải.
- [ ] Filter/quyền/tenant được áp dụng trước sort và pagination.
- [ ] Kiểu giá trị và comparator rõ: timestamp, số, enum, Unicode/collation.
- [ ] NULL, field vắng mặt, chuỗi rỗng và ký tự đặc biệt có chính sách nhất quán.
- [ ] Không giả định thứ tự vật lý của DB, hash map hay kết quả trả từ service khác.
- [ ] Offset pagination được mô tả với giới hạn khi dữ liệu thay đổi.
- [ ] Keyset cursor chứa/giữ đúng tất cả khóa cần để định vị trang.
- [ ] Cursor gắn với sort/filter/tenant và có bảo vệ toàn vẹn, thời hạn và phiên bản nếu cần.
- [ ] Không quảng cáo cursor ổn định khi sort key có thể biến động mà chưa nêu giới hạn.
- [ ] Có snapshot/export/change feed khi yêu cầu đồng bộ không thiếu/lặp.
- [ ] Index và query plan được đánh giá trên tập dữ liệu thực tế, không chỉ bảng thử nhỏ.
- [ ] Không đưa trực tiếp input `sort` vào SQL; dùng allowlist và bind giá trị.
- [ ] Có contract tests cho tie timestamp, nhiều chiều sort, NULL, cursor, dữ liệu thay đổi và nhiều replica.
- [ ] Đã đánh giá khả năng tương thích trước khi đổi default, collation, tie-breaker hoặc cursor format.
- [ ] Tài liệu/OpenAPI có ví dụ request–response và lỗi `INVALID_SORT`.

## 25. Tự luyện

**Tình huống A.** API dùng `ORDER BY created_at DESC`; 50 bản ghi có cùng timestamp. Test chạy trên DB dev luôn ra một thứ tự, nhưng production đôi khi bị đổi. Hãy giải thích.

**Gợi ý:** Các bản ghi hòa ở `created_at` chưa có thứ tự được bảo đảm. Thêm một khóa duy nhất như `id DESC`, với quy tắc comparator nhất quán.

**Tình huống B.** Client dùng `sort=priority,-createdAt`. Server chỉ sắp theo `createdAt DESC`, rồi ưu tiên record priority 1 bằng cách filter ở phía client. Có đúng hợp đồng không?

**Gợi ý:** Không. `priority` là khóa ưu tiên đầu tiên; phải sắp theo priority ASC rồi createdAt DESC khi bằng priority.

**Tình huống C.** Client tải `limit=3&offset=0`, sau đó có record mới tạo và tải `offset=3`. Một ID bị lặp dù backend có `ORDER BY created_at DESC, id DESC`. Đây là lỗi tie-breaker?

**Gợi ý:** Không nhất thiết. Offset dịch chuyển khi dữ liệu được chèn; deterministic order không phải snapshot consistency.

**Tình huống D.** Cursor theo `createdAt DESC` chỉ giữ thời điểm cuối. Trang sau bỏ sót record có cùng timestamp. Cần thay đổi gì?

**Gợi ý:** Thêm `id` hoặc khóa duy nhất khác vào thứ tự hiệu lực và cursor, rồi dùng predicate lexicographic tương ứng.

**Tình huống E.** Với `sort=priority,-createdAt` và tie-breaker `-id`, cursor đang ở priority 2, createdAt 12:00, ID `ord_902`. Record priority 3 có đứng sau không?

**Gợi ý:** Có, vì `priority ASC` là khóa ưu tiên nhất. Đối với cùng priority 2, timestamp sớm hơn đứng sau; khi timestamp bằng, ID nhỏ hơn đứng sau.

**Tình huống F.** Một người dùng gửi `sort=internalCost`. Backend có cột này nhưng không trả nó trong JSON. Có nên cho phép sort?

**Gợi ý:** Không mặc định. Thứ tự có thể tiết lộ dữ liệu hoặc gây tải; field sort phải qua allowlist và chính sách quyền.

**Tình huống G.** Sort theo `customerName` đổi thứ tự sau khi nâng cấp ICU, dù mọi ID và ngày tạo giữ nguyên. Có phải hợp đồng dữ liệu không đổi?

**Gợi ý:** Thứ tự là hành vi hợp đồng. Đổi collation/comparator có thể là breaking change, đặc biệt với cursor cũ.

**Tình huống H.** Một API hứa mọi record xuất hiện đúng một lần khi duyệt nhiều trang, nhưng sort key có thể bị cập nhật bất cứ lúc nào và API không có snapshot. Lời hứa có đáng tin?

**Gợi ý:** Không có bảo đảm như vậy chỉ từ unique tie-breaker và cursor. Cần giới hạn chặt dữ liệu đổi, hoặc bổ sung snapshot/export/change feed với định nghĩa nhất quán phù hợp.

## Ghi nhớ

**Sắp xếp nhiều trường là một phép so sánh có thứ tự ưu tiên từ trái sang phải.** Mỗi trường có chiều ASC/DESC rõ; **thứ tự mặc định** phải được công bố và cần một **khóa phá hòa duy nhất** để loại bỏ nhập nhằng trong cùng một tập dữ liệu. NULL, Unicode collation, timestamp, số tiền và enum đều có thể làm kết quả khác nhau nếu hợp đồng không định nghĩa đủ.

**Thứ tự xác định không đồng nghĩa snapshot.** Khi dữ liệu đổi giữa các request, offset có thể lặp/thiếu và cursor cũng có giới hạn nếu sort key biến động. Với API tích hợp đáng tin cậy, cần thiết kế cả **filter + sort + pagination**, kiểm soát cursor, bảo mật field sort, tối ưu truy vấn và quản lý tương thích khi đổi quy tắc. Khi những điều đó rõ ràng, client mới có thể duyệt danh sách, hiển thị kết quả và đồng bộ dữ liệu mà không phải suy đoán về thứ tự.
