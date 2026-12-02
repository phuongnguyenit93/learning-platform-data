# Phân trang bằng offset và giới hạn khi dữ liệu thay đổi

Một API trả danh sách thường không nên gửi toàn bộ bản ghi trong một phản hồi. Với hàng nghìn đơn hàng, sự kiện hoặc sản phẩm, **phân trang** giúp client đọc từng phần, giảm kích thước phản hồi và kiểm soát thời gian xử lý. Cách phổ biến nhất là **offset pagination**: client chỉ định vị trí bắt đầu và số bản ghi muốn lấy.

Ví dụ, `GET /v1/orders?offset=20&limit=10` yêu cầu tối đa 10 đơn hàng kể từ vị trí thứ 21 theo thứ tự sắp xếp đã xác định. Cách này dễ hiểu, dễ xây dựng giao diện “trang 1, 2, 3”, nhưng cũng có giới hạn: **khi dữ liệu được thêm, xóa hoặc cập nhật giữa hai lần gọi, vị trí của các bản ghi có thể thay đổi**. Client có thể nhận bản ghi trùng, bỏ sót bản ghi hoặc nhìn thấy tổng số khác với dữ liệu trên trang.

Bài này thuộc chương **Thiết kế truy vấn, tập hợp và phân trang** của module **INTEGRATION_API_FUNDAMENTALS**. Mục tiêu là thiết kế API như một hợp đồng giao tiếp giữa các hệ thống: định nghĩa `offset`/`limit` rõ ràng, hiểu tương tác với sắp xếp và bộ lọc, đánh giá tính nhất quán, hiệu năng, bảo mật và lựa chọn giải pháp khác khi dữ liệu biến động mạnh.

Sau bài học, bạn có thể giải thích chính xác cơ chế offset, phân tích tình huống bản ghi bị trùng hoặc mất khi phân trang, xây dựng phản hồi có metadata hữu ích, xác định trường hợp nên dùng cursor/keyset hoặc snapshot, và thiết kế bộ kiểm thử phù hợp cho API danh sách.

## 1. Hợp đồng tối thiểu của một endpoint phân trang

Xét API quản lý đơn hàng:

```http
GET /v1/orders?offset=0&limit=3&sort=-createdAt,-id HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Các thành phần quan trọng:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| `offset` | Số bản ghi **bỏ qua** từ đầu tập kết quả đã lọc và sắp xếp; thường bắt đầu từ `0` | `offset=0`, `offset=3` |
| `limit` | Số bản ghi tối đa trả trong một lần gọi | `limit=3` |
| `sort` | Quy tắc sắp xếp quyết định thứ tự bản ghi trước khi bỏ qua | `-createdAt,-id` |
| Bộ lọc | Giới hạn tập bản ghi đủ điều kiện xuất hiện trong danh sách | `status=paid` |
| Quyền truy cập | Chỉ bản ghi người gọi được phép nhìn thấy mới thuộc tập kết quả | Phạm vi tenant từ access token |

Trong ví dụ, dấu `-` là **quy ước riêng của API minh họa** để chỉ sắp xếp giảm dần, tức mới trước cũ. Không phải mọi API đều dùng cú pháp `sort=-field`; cần công bố cú pháp chính thức của từng dịch vụ.

Để hiểu `offset` đúng, hãy tưởng tượng server thực hiện ba bước logic:

1. Lọc dữ liệu theo quyền truy cập và điều kiện truy vấn.
2. Sắp xếp tập kết quả bằng một thứ tự xác định.
3. Bỏ qua `offset` bản ghi đầu rồi trả tối đa `limit` bản ghi kế tiếp.

Cụ thể, với danh sách đã sắp xếp `[A, B, C, D, E, F, G]`:

| Request | Vị trí được lấy | Kết quả |
|---|---|---|
| `offset=0&limit=3` | 1–3 | `[A, B, C]` |
| `offset=3&limit=3` | 4–6 | `[D, E, F]` |
| `offset=6&limit=3` | 7–9 (nếu có) | `[G]` |
| `offset=9&limit=3` | Bắt đầu sau cuối danh sách | `[]` |

**`offset` là số bản ghi cần bỏ qua, không phải số trang.** Nếu API còn hỗ trợ `page`, phải nói rõ trang bắt đầu ở 0 hay 1 và không trộn lẫn hai quy ước.

Với trang bắt đầu từ **1**, công thức thông dụng là:

\[
\text{offset}=(\text{page}-1)\times\text{limit}
\]

Ví dụ trang 4, mỗi trang 25 bản ghi tương ứng `offset=75`. Công thức chỉ đúng khi `limit` không thay đổi giữa các trang, và phải kiểm tra số học để tránh tràn số.

## 2. Vì sao phải định nghĩa thứ tự sắp xếp ổn định?

Nếu query không có thứ tự rõ ràng, cơ sở dữ liệu **không bảo đảm** trả các bản ghi theo thứ tự mà client mong đợi. Chạy hai lần với cùng `offset` và `limit` có thể cho kết quả khác khi execution plan, dữ liệu hoặc hệ thống lưu trữ thay đổi.

Ngay cả `ORDER BY created_at DESC` cũng chưa đủ nếu nhiều bản ghi có cùng `created_at`. Giả sử:

| ID | `createdAt` |
|---|---|
| `ord_A` | `2026-11-27T09:00:00Z` |
| `ord_B` | `2026-11-27T09:00:00Z` |
| `ord_C` | `2026-11-27T09:00:00Z` |

Ba bản ghi bằng nhau trên trường sắp xếp chính; nếu server không định nghĩa cách phá hòa, thứ tự giữa A, B, C không được xác định. Tình trạng này càng dễ gây lệch trang khi hai bản ghi nằm ở ranh giới giữa các trang.

Giải pháp là định nghĩa **thứ tự toàn phần có tính xác định** trên các bản ghi được phép xem, thường bằng một trường duy nhất làm khóa phụ:

```sql
SELECT id, created_at, status, total_minor
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
```

Trong ví dụ này:

- `created_at DESC` đưa đơn tạo sau lên trước.
- `id DESC` là khóa phụ để phân biệt các dòng có cùng thời điểm.
- `id` phải duy nhất trong tập kết quả; nếu không, vẫn cần một khóa phá hòa khác.
- `tenant_id` lấy từ danh tính đã xác thực hoặc ngữ cảnh tin cậy, không tin một giá trị tenant do client tùy ý gửi.

Cần định nghĩa nhất quán cả thứ tự giá trị `null`, quy tắc so sánh chuỗi (collation), múi giờ và độ chính xác timestamp nếu dùng các trường đó để sắp xếp. Dấu `DESC` chỉ đảm bảo hướng so sánh của trường, không tự quyết định chính sách xử lý mọi giá trị biên.

**Thứ tự xác định là điều kiện cần nhưng chưa đủ**. Ngay cả khi có `ORDER BY created_at DESC, id DESC`, nếu tập dữ liệu thay đổi giữa hai lần gọi thì vị trí mỗi bản ghi vẫn có thể dịch chuyển.

## 3. Dữ liệu thay đổi làm bản ghi bị trùng như thế nào?

Giả sử client đọc đơn hàng theo thứ tự mới nhất trước. Ban đầu server có:

```text
Thời điểm T0 — dữ liệu:
Vị trí:    0  1  2  3  4  5
Bản ghi:   A  B  C  D  E  F
```

Client lấy trang đầu:

```http
GET /v1/orders?offset=0&limit=3 HTTP/1.1
```

```json
{
  "items": [{"id": "A"}, {"id": "B"}, {"id": "C"}],
  "pagination": {
    "offset": 0,
    "limit": 3,
    "hasMore": true
  }
}
```

Ngay sau đó, một hệ thống khác tạo đơn mới X. Vì X mới nhất nên nó đứng đầu:

```text
Thời điểm T1 — sau khi thêm X:
Vị trí:    0  1  2  3  4  5  6
Bản ghi:   X  A  B  C  D  E  F
```

Client yêu cầu trang tiếp theo theo cách thông thường:

```http
GET /v1/orders?offset=3&limit=3 HTTP/1.1
```

Kết quả bây giờ là:

```json
{
  "items": [{"id": "C"}, {"id": "D"}, {"id": "E"}],
  "pagination": {
    "offset": 3,
    "limit": 3,
    "hasMore": true
  }
}
```

Client đã nhận `C` ở **cả trang 1 và trang 2**:

| Trang | Dữ liệu client nhận |
|---|---|
| Trang 1 tại T0 | `A, B, C` |
| Trang 2 tại T1 | `C, D, E` |
| Gộp hai trang | `A, B, C, C, D, E` |

Nguyên nhân không phải do truy vấn SQL sai. **Offset là vị trí tương đối trong tập kết quả ở thời điểm chạy query**. Khi X được chèn vào đầu, C chuyển từ vị trí 2 sang 3. Client vẫn yêu cầu bỏ qua ba dòng, nên nhận lại C.

Việc hiển thị UI với khóa định danh duy nhất và loại trùng có thể che đi phần nào tác động đến người dùng, nhưng **không biến các trang thành ảnh chụp dữ liệu nhất quán** và không bảo đảm mọi bản ghi đều được duyệt.

## 4. Xóa dữ liệu có thể khiến client bỏ sót bản ghi

Giữ tập dữ liệu ban đầu:

```text
T0: A  B  C  D  E  F
Trang 1 (offset=0, limit=3): A, B, C
```

Sau trang 1, bản ghi B bị xóa hoặc không còn nằm trong tập lọc (ví dụ đổi trạng thái), còn:

```text
T1: A  C  D  E  F
          ↑
      D nay ở vị trí 2
```

Client gọi `offset=3&limit=3` và nhận:

```text
Trang 2 tại T1: E, F
```

D chưa từng nằm trong trang đã nhận, nhưng đã dịch từ vị trí 3 về vị trí 2; request tiếp theo bỏ qua ba dòng đầu `A, C, D`. Vì vậy **D bị bỏ sót**.

| Biến động giữa các request | Kết quả có thể xảy ra |
|---|---|
| Thêm bản ghi vào phía trước ranh giới trang | Một bản ghi cũ bị đẩy sang trang sau, có thể xuất hiện hai lần |
| Xóa bản ghi ở phía trước ranh giới trang | Một bản ghi chưa đọc dịch vào vùng đã bỏ qua, có thể bị mất |
| Thay đổi trường `sort` khiến bản ghi đổi vị trí | Có thể trùng hoặc bỏ sót, tùy hướng dịch chuyển |
| Thay đổi điều kiện lọc của một bản ghi | Bản ghi gia nhập/rời tập kết quả, làm các offset phía sau thay đổi |
| Thay đổi quyền/tenant visibility | Tập bản ghi nhìn thấy thay đổi, các vị trí trang không còn tương ứng |

Đặc biệt, **cập nhật dữ liệu** cũng có thể gây lệch trang ngay khi không thêm hoặc xóa bản ghi. Ví dụ sắp xếp theo `updatedAt DESC` thì mỗi lần sửa bản ghi sẽ đẩy nó lên đầu. Đối với feed có nhiều cập nhật, cách sắp xếp này khiến offset khó dùng để duyệt hết dữ liệu.

## 5. “Sắp xếp ổn định” khác “ảnh chụp nhất quán”

Cần phân biệt ba loại bảo đảm:

| Thuộc tính | Ý nghĩa | Một query có `ORDER BY ... id` đáp ứng? |
|---|---|---|
| **Thứ tự xác định** | Với cùng tập dữ liệu, thứ tự giữa các bản ghi là rõ ràng | Có, nếu khóa so sánh tạo được thứ tự toàn phần |
| **Kết quả nhất quán trong một request** | Một lần truy vấn đọc trên trạng thái dữ liệu phù hợp với mức cách ly của DB | Phụ thuộc DB và transaction/isolation |
| **Nhất quán xuyên nhiều trang** | Các lần gọi HTTP khác nhau cùng duyệt một tập bản ghi cố định | Không, nếu chỉ dùng offset và query độc lập |

Với database có cơ chế MVCC, một câu SQL có thể nhìn thấy một snapshot trong phạm vi transaction/cách ly tương ứng. Tuy nhiên, **hai request HTTP riêng biệt thường không tự động chia sẻ cùng snapshot**; một query đúng ở trang 1 không có nghĩa trang 2 sử dụng cùng trạng thái dữ liệu.

Giữ một transaction mở qua nhiều request HTTP trong thời gian người dùng bấm “Tiếp” có thể tốn kết nối, tài nguyên giữ phiên bản và gây vấn đề timeout. Nếu nghiệp vụ yêu cầu quét đúng một tập bản ghi tại một thời điểm, cần **một cơ chế snapshot có vòng đời được quản lý**, không giả định chỉ cần mở transaction rồi để người dùng duyệt tùy ý.

Các ví dụ thêm X và xóa B ở trên mô tả **các request chạy độc lập trên trạng thái mới nhất**, một cách triển khai rất phổ biến cho API danh sách.

## 6. Chọn giới hạn `limit` và quy tắc đầu vào

Hợp đồng API nên nói rõ:

- `offset` bắt đầu từ **0** và phải là số nguyên không âm.
- `limit` là số nguyên dương, có mặc định và giới hạn trên.
- Có cho phép `limit=0` hay không; thông thường không cần chấp nhận, trừ khi API có mục đích đặc biệt được công bố.
- Có giới hạn `offset` tối đa không; nếu có, client biết cách truy cập tập dữ liệu sâu hơn.
- Nếu `limit` vượt mức tối đa, API **từ chối** hay tự **giảm xuống ngưỡng**; chỉ chọn một chính sách rõ ràng.
- Các tham số lọc, sắp xếp cần giữ nguyên khi chuyển trang.

Giả sử endpoint minh họa có chính sách:

| Tham số | Mặc định | Hợp lệ | Hành vi khi sai |
|---|---:|---|---|
| `offset` | 0 | Số nguyên từ 0 đến 100.000 | `400 Bad Request` |
| `limit` | 20 | Số nguyên từ 1 đến 100 | `400 Bad Request` |
| `sort` | `-createdAt,-id` | Các thứ tự được cho phép | `400 Bad Request` |
| `status` | Không lọc | Một giá trị trạng thái đã công bố | `400 Bad Request` nếu không hợp lệ |

Các con số là **lựa chọn thiết kế minh họa**. API báo cáo lớn, bảng quản trị hay feed thời gian thực có thể có giới hạn hoàn toàn khác.

Nếu `offset=100001` trong hợp đồng trên, server trả lỗi đầu vào theo chính sách. Nếu `offset=90000` vẫn hợp lệ nhưng vượt số bản ghi hiện có, một API trả **`200 OK` với `items: []`** thường hợp lý: đó là một trang trống trong truy vấn hợp lệ. Không nên mặc định dùng `404 Not Found` chỉ vì trang offset cao không có kết quả.

### 6.1. Kiểm tra tràn số

Khi đổi số trang thành offset hoặc tính `offset + limit`, cần kiểm tra giới hạn kiểu số nguyên của runtime/DB. Ví dụ request `page=999999999999` có thể gây tràn kiểu 32-bit hoặc mất chính xác nếu JavaScript xử lý số nguyên vượt `Number.MAX_SAFE_INTEGER`.

Với API HTTP, query param ban đầu là **chuỗi**. Hãy parse nghiêm ngặt và từ chối giá trị như `-1`, `2.5`, `1e309`, khoảng trắng/định dạng không được hỗ trợ, hoặc số vượt ngưỡng, thay vì ép kiểu ngầm rồi nhận kết quả bất ngờ.

### 6.2. Tài liệu OpenAPI minh họa

Đoạn sau mô tả tham số `offset` và `limit` theo cú pháp OpenAPI; đây chỉ là **phần trích** từ định nghĩa operation:

```yaml
parameters:
  - name: offset
    in: query
    required: false
    description: Số bản ghi bỏ qua sau khi lọc và sắp xếp; bắt đầu từ 0.
    schema:
      type: integer
      minimum: 0
      maximum: 100000
      default: 0
  - name: limit
    in: query
    required: false
    description: Số bản ghi tối đa trả về mỗi lần gọi.
    schema:
      type: integer
      minimum: 1
      maximum: 100
      default: 20
```

`default` trong schema mô tả hành vi mong đợi, nhưng việc tự điền giá trị vắng mặt là trách nhiệm của logic ứng dụng/công cụ đã cấu hình; đừng giả định mọi validator đều tự áp dụng default.

## 7. Thiết kế phản hồi và metadata phân trang

Một phản hồi có thể gồm danh sách và một object metadata:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {"id": "ord_A", "createdAt": "2026-11-27T09:30:00Z"},
    {"id": "ord_B", "createdAt": "2026-11-27T09:29:00Z"},
    {"id": "ord_C", "createdAt": "2026-11-27T09:28:00Z"}
  ],
  "pagination": {
    "offset": 0,
    "limit": 3,
    "returned": 3,
    "hasMore": true,
    "nextOffset": 3
  }
}
```

Ý nghĩa các trường:

| Metadata | Vai trò | Điều cần hiểu |
|---|---|---|
| `offset` | Offset mà server thực sự sử dụng | Không nhầm với chỉ số trang |
| `limit` | Giới hạn bản ghi đã áp dụng | Có thể khác giá trị client yêu cầu nếu hợp đồng cho phép clamp |
| `returned` | Số phần tử thực sự nằm trong `items` | Có thể nhỏ hơn `limit` |
| `hasMore` | Có ít nhất một phần tử sau trang tại thời điểm truy vấn không? | Có thể thay đổi ngay sau khi trả response |
| `nextOffset` | Offset gợi ý để đọc trang kế tiếp | Chỉ có ý nghĩa với cùng filter/sort/limit |
| `totalCount` (tùy chọn) | Tổng số bản ghi khớp điều kiện lọc/quyền | Có chi phí và có thể thay đổi giữa các request |

Nếu `hasMore: false`, có thể bỏ `nextOffset` hoặc trả `null` theo một quy ước nhất quán. Client không nên mặc định có trang kế tiếp chỉ vì `returned === limit`; trường hợp tổng số bản ghi đúng bằng bội số của `limit` cần một cách xác định “có thêm” đáng tin.

### 7.1. Dùng `limit + 1` để xác định trang kế

Một cách phổ biến để có `hasMore` mà không phải chạy `COUNT(*)`:

1. Nhận `limit = 3`.
2. Truy vấn tối đa **4 dòng** tại `offset` hiện tại.
3. Chỉ trả 3 dòng đầu.
4. Nếu thực tế đọc được dòng thứ tư thì `hasMore = true`.

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one OFFSET :offset;
```

Ví dụ request lấy ba bản ghi, truy vấn nội bộ thấy `[A, B, C, D]` thì trả `[A, B, C]` cùng `hasMore: true`. Nếu nội bộ chỉ thấy `[A, B, C]` thì `hasMore: false` **tại thời điểm truy vấn**.

Cách này tránh một query đếm tổng cho mỗi trang, nhưng vẫn chịu chi phí bỏ qua offset sâu và vẫn không ngăn dữ liệu thay đổi trước lần gọi tiếp theo. Hạn mức `limit + 1` cũng phải được tính trong ngân sách nội bộ.

### 7.2. `totalCount` có thể đắt và nhanh cũ

Một số giao diện cần hiển thị “1.240 kết quả” hoặc “trang 3/62”. Nhưng `COUNT(*)` trên tập nhiều bản ghi, có nhiều bộ lọc hoặc quyền truy cập phức tạp có thể tốn tài nguyên. Thêm vào đó:

- `totalCount` có thể là ảnh chụp tại thời điểm đếm, không phải cam kết cho tất cả các trang sau.
- Truy vấn dữ liệu và truy vấn đếm chạy độc lập có thể nhìn thấy trạng thái khác nhau tùy transaction/isolation.
- Nếu bộ lọc thay đổi, tổng cũ không còn phản ánh tập mới.
- Không nên công bố tổng bản ghi mà người gọi **không được phép biết**; COUNT phải áp cùng phạm vi quyền như danh sách.

API có thể không cung cấp `totalCount`, hoặc công bố `totalCountIsApproximate`/`countedAt` nếu dùng ước lượng hoặc cache. Cần tránh gọi một số đếm xấp xỉ là “chính xác” mà không có mô tả.

Với ứng dụng chỉ cần nút “Xem thêm”, `hasMore` thường đủ. Với báo cáo yêu cầu tổng chính xác tại một thời điểm, có thể cần snapshot hoặc job riêng.

### 7.3. Link điều hướng và giữ nguyên tham số

API có thể cung cấp liên kết `next`, ví dụ trong JSON hoặc HTTP `Link` header:

```http
Link: </v1/orders?status=paid&sort=-createdAt,-id&offset=3&limit=3>; rel="next"
```

Nếu client gọi `GET /v1/orders?status=paid&offset=0&limit=3`, liên kết trang tiếp theo cần duy trì `status=paid`, `sort` và mọi điều kiện lọc còn hiệu lực. Thay đổi filter mà giữ offset cũ không được xem là “chuyển trang”; cần bắt đầu lại tại `offset=0`.

Liên kết chỉ là **điều hướng**, không chứng minh kết quả trang kế tiếp thuộc cùng snapshot. Nếu có cơ chế snapshot, liên kết cũng phải truyền thông tin snapshot theo cách an toàn.

## 8. Triển khai backend: kiểm soát đầu vào, sort và quyền

Ví dụ mã giả gần với JavaScript/TypeScript, dùng một repository có thể áp truy vấn có phân trang:

```javascript
const MAX_LIMIT = 100;
const MAX_OFFSET = 100_000;

function parseDecimalInteger(value, fallback) {
  if (value === undefined) return fallback;
  if (typeof value !== "string" || !/^(0|[1-9]\d*)$/.test(value)) {
    throw badRequest("INVALID_PAGINATION");
  }
  const n = Number(value);
  if (!Number.isSafeInteger(n)) {
    throw badRequest("INVALID_PAGINATION");
  }
  return n;
}

async function listOrders(request, principal) {
  const offset = parseDecimalInteger(request.query.offset, 0);
  const limit = parseDecimalInteger(request.query.limit, 20);

  if (offset > MAX_OFFSET || limit < 1 || limit > MAX_LIMIT) {
    throw badRequest("PAGINATION_OUT_OF_RANGE");
  }

  // API minh họa chỉ cho phép một sort cố định.
  // Nếu hỗ trợ sort tùy chọn, phải dùng danh sách trường cho phép.
  const sort = "-createdAt,-id";
  if (request.query.sort !== undefined &&
      request.query.sort !== sort) {
    throw badRequest("UNSUPPORTED_SORT");
  }

  const status = validateOptionalStatus(request.query.status);

  const rows = await orderRepository.findVisibleOrders({
    tenantId: principal.tenantId,
    principal,
    status,
    orderBy: [
      {field: "createdAt", direction: "desc"},
      {field: "id", direction: "desc"}
    ],
    offset,
    limit: limit + 1
  });

  const hasMore = rows.length > limit;
  const items = rows.slice(0, limit).map(toPublicOrderSummary);

  return {
    items,
    pagination: {
      offset,
      limit,
      returned: items.length,
      hasMore,
      nextOffset: hasMore ? offset + limit : null
    }
  };
}
```

Mục đích của ví dụ:

- Parse query param nghiêm ngặt, không cho offset âm hoặc số vượt giới hạn.
- `limit + 1` giúp xác định `hasMore` mà không phải đếm toàn bộ.
- `sort` sử dụng danh sách được phép thay vì ghép tên cột tùy ý từ input vào SQL, tránh rủi ro injection và truy vấn không có index.
- Repository luôn áp filter theo quyền/tenant. Một client không được tự chọn tenant khác chỉ bằng cách đổi query string.
- Tạo response từ DTO công khai, tránh trả các trường nhạy cảm chỉ vì đang có sẵn trong entity.

**Đây là mã giả**, không phải implementation đầy đủ cho production. Cần xử lý giới hạn tốc độ, query timeout, kiểm soát index, phân quyền ở mức bản ghi, lỗi DB và chính sách cache theo công nghệ thực tế.

## 9. Hiệu năng: vì sao offset sâu thường đắt?

Trong nhiều hệ quản trị CSDL quan hệ, query có `LIMIT 20 OFFSET 100000` vẫn phải đi qua, tìm hoặc bỏ qua lượng bản ghi tương ứng trước khi trả 20 dòng mong muốn. Chi phí thực tế phụ thuộc vào index, cấu trúc truy vấn, bộ lọc, kế hoạch thực thi, dữ liệu và công nghệ lưu trữ; **OFFSET không bảo đảm truy cập trực tiếp bản ghi thứ 100.001 với chi phí cố định**.

Một quan sát điển hình:

| Truy vấn | Khối lượng bỏ qua theo logic | Rủi ro |
|---|---:|---|
| `OFFSET 0 LIMIT 20` | 0 | Thường phù hợp để hiển thị trang đầu |
| `OFFSET 100 LIMIT 20` | 100 | Có thể chấp nhận với dataset vừa |
| `OFFSET 10000 LIMIT 20` | 10.000 | Có thể tốn nhiều công việc hơn |
| `OFFSET 1000000 LIMIT 20` | 1.000.000 | Có thể gây độ trễ và tải lớn |

Các con số chỉ mô tả quy mô cần bỏ qua, **không phải số lần truy vấn, số dòng vật lý chắc chắn được scan hay benchmark hiệu năng**. Phải đo trên dữ liệu và index thật.

### 9.1. Tối ưu có ích

- **Index phù hợp filter và sort**. Ví dụ với truy vấn theo tenant và `created_at DESC, id DESC`, cân nhắc index theo `(tenant_id, created_at DESC, id DESC)` khi hệ quản trị và workload phù hợp.
- **Giới hạn `limit` và `offset`**, tránh một request quét quá sâu.
- Chỉ lấy các trường cần cho danh sách; tránh truy vấn thêm dữ liệu lớn cho mỗi dòng.
- Khi lọc theo `status` và tenant thường xuyên, đo plan để quyết định index kết hợp; không tạo index theo phỏng đoán.
- Dùng `limit + 1` cho `hasMore` khi không cần tổng số, giảm nhu cầu `COUNT(*)`.
- Với luồng “cuộn vô hạn” hoặc quét dài, đánh giá **keyset/cursor pagination**.

Giới hạn offset sâu là một phần của hợp đồng. Nếu đã công bố `MAX_OFFSET = 100000`, client cần có phương án khác khi tập dữ liệu vượt ngưỡng, chẳng hạn thêm bộ lọc thời gian, dùng cursor, hoặc export async.

### 9.2. Bảo mật và cô lập tài nguyên

Một request offset rất lớn có thể dùng CPU/IO đáng kể dù `limit` nhỏ. Đó là một dạng rủi ro **tiêu thụ tài nguyên không giới hạn**. Hệ thống nên có:

- Giới hạn độ sâu, tốc độ và số truy vấn đồng thời.
- Timeout và ngân sách truy vấn cho endpoint danh sách.
- Kiểm soát bộ lọc/sort cho phép để tránh những kế hoạch truy vấn quá đắt.
- Metrics theo endpoint, offset bucket, độ trễ và DB work; log hạn chế dữ liệu nhạy cảm.
- Phân quyền nhất quán khi tính `totalCount`, khi lấy danh sách và khi sinh liên kết.

Phân trang cũng không phải cơ chế bảo mật dữ liệu. Có offset/limit đúng không thay thế kiểm tra quyền cho từng bản ghi.

## 10. Có thể làm gì khi dữ liệu liên tục thay đổi?

Không có một thủ thuật đơn lẻ khiến offset phân trang “đúng tuyệt đối” cho mọi tình huống. Hãy xuất phát từ **mức nhất quán mà sản phẩm cần**.

### 10.1. Chấp nhận danh sách “sống” và xử lý UX phù hợp

Phù hợp với màn hình quản trị, danh mục hoặc tra cứu thông thường khi dữ liệu ít biến động và việc một bản ghi xuất hiện lặp không gây lỗi nghiêm trọng.

Các cách giảm tác động:

- Dùng thứ tự xác định, khóa phụ duy nhất, hạn mức trang hợp lý.
- Cho phép người dùng tải lại danh sách từ đầu.
- Khi đổi filter/sort, đưa `offset` về 0.
- Có thể loại trùng theo ID ở UI khi gộp các trang được tải thêm.
- Hiển thị “Dữ liệu có thể đã thay đổi” nếu ngữ cảnh phù hợp.

Cách này **không giải quyết hoàn toàn việc bỏ sót**. Loại trùng giúp trải nghiệm nhìn dễ chịu hơn nhưng không khôi phục bản ghi đã bị nhảy qua do xóa hay thay đổi thứ tự.

### 10.2. Cố định một thời điểm tham chiếu

Một số danh sách có thể hỗ trợ tham số `asOf` hoặc `snapshotId`:

```http
GET /v1/orders?offset=0&limit=3&snapshotId=snap_9F2 HTTP/1.1
```

Nếu server thực sự duy trì **cùng tập dữ liệu và thứ tự** cho mọi trang thuộc snapshot, offset có thể duyệt các vị trí ổn định trong phạm vi snapshot đó.

Cần xác định hợp đồng snapshot:

- Snapshot được tạo khi nào và tồn tại bao lâu?
- Nó cố định **danh sách ID và thứ tự** hay cả nội dung từng bản ghi?
- Người gọi có quyền đọc snapshot nào, và quyền bị thu hồi thì xử lý thế nào?
- Khi snapshot hết hạn, client nhận mã lỗi gì và có được tạo lại không?
- Backend lưu snapshot, dùng dữ liệu lịch sử hoặc khả năng versioning nào để thực hiện được lời hứa?

Chỉ thêm `asOf=2026-11-27T09:00:00Z` vào query mà backend vẫn đọc bảng hiện tại **không đủ**. Một filter `createdAt <= asOf` có thể loại những bản ghi mới được tạo sau thời điểm đó, nhưng **không giữ được bản ghi đã xóa, giá trị đã cập nhật hay thứ tự bị thay đổi**. Muốn đảm bảo quét đúng tập tại thời điểm, hệ thống cần dữ liệu lịch sử hoặc vật hóa tập kết quả/snapshot với chính sách cụ thể.

Một thao tác export lớn có thể dùng job tạo snapshot và trả tệp kết quả sau khi hoàn tất, thuận tiện hơn giữ kết nối HTTP/DB transaction mở lâu.

### 10.3. Chuyển sang cursor/keyset cho duyệt tuần tự

Nếu mục tiêu là cuộn liên tục qua feed lớn theo một thứ tự phù hợp, **keyset pagination** thường tránh được chi phí bỏ qua offset sâu và giảm một số loại trùng/thiếu do chèn ở đầu.

Thay vì “bỏ qua 3 dòng”, client nói “lấy những dòng nằm **sau khóa sắp xếp cuối cùng của trang trước**”. Ví dụ sắp xếp giảm dần bằng khóa ghép `(created_at, id)`:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
```

Biểu thức so sánh tuple ở đây minh họa cú pháp của hệ quản trị hỗ trợ row-value comparison; với DB khác cần triển khai predicate tương đương, ví dụ:

```sql
AND (
  created_at < :last_created_at
  OR (created_at = :last_created_at AND id < :last_id)
)
```

Khi client đã nhận C ở cuối trang 1, thêm X vào **phía trước** C không làm thay đổi điều kiện “lấy dữ liệu sau C”. Nhờ đó việc chèn ở đầu không tự gây trùng C trong trang tiếp theo. Tuy nhiên:

- Nếu các trường dùng để sắp xếp có thể thay đổi, bản ghi vẫn có thể dịch chuyển qua ranh giới cursor.
- Bản ghi bị xóa sau trang trước sẽ không được đọc nữa nếu chưa kịp xuất hiện; cursor không phục hồi dữ liệu đã biến mất.
- Cursor **không tự cung cấp snapshot nhất quán** cho mọi thay đổi; muốn tập dữ liệu cố định cần snapshot/versioning bổ sung.
- Cursor nên là chuỗi opaque (thường được ký/mã hóa có kiểm soát) gắn với filter, sort, giới hạn quyền và thời hạn phù hợp; không nên để client sửa ID/tenant tùy ý.
- Keyset không thuận tiện bằng offset khi cần nhảy trực tiếp đến “trang 50”.

**Keyset là phương án thay thế khi kiểu truy cập phù hợp**, không phải lời khẳng định offset luôn sai. Mỗi cách đáp ứng một mục tiêu sử dụng khác nhau.

### 10.4. Đánh đổi giữa các phương án

| Tiêu chí | Offset/limit | Keyset/cursor | Snapshot hoặc export |
|---|---|---|---|
| Nhảy trực tiếp đến trang số N | Thuận tiện | Thường khó | Tùy cách lưu chỉ mục snapshot |
| Client dễ xây dựng | Rất dễ | Cần lưu/đi theo cursor | Cần quản lý phiên/job |
| Offset sâu | Có thể chậm | Thường hiệu quả hơn với index phù hợp | Phụ thuộc cơ chế truy cập snapshot |
| Chèn bản ghi mới ở đầu | Có thể tạo trùng giữa trang | Thường không làm lặp mốc đã qua khi khóa bất biến | Không ảnh hưởng tập ID đã cố định |
| Xóa/cập nhật bản ghi | Có thể bỏ sót/trùng | Vẫn chịu thay đổi tùy trường sort và điều kiện | Có thể nhất quán nếu snapshot thật sự bảo đảm |
| Tổng số trang | Dễ biểu diễn nếu có count | Thường không có trang số tự nhiên | Có thể biết chính xác trong tập đã chốt |
| Bảo đảm quét toàn bộ tập tại thời điểm T | Không tự có | Không tự có | Có thể có nếu thiết kế và duy trì đúng |

## 11. Phân biệt nhu cầu giao diện với nhu cầu đồng bộ dữ liệu

Với **giao diện người dùng**, một danh sách đang thay đổi có thể là điều bình thường. Người dùng không nhất thiết yêu cầu nhìn đúng từng bản ghi tại T0, mà muốn xem nội dung mới nhất. Phân trang offset kết hợp sắp xếp và cách làm mới giao diện có thể đủ.

Với **đồng bộ liên hệ thống**, việc bỏ sót một bản ghi có thể tạo sai lệch kéo dài. Ví dụ hệ thống A định kỳ quét 10.000 đơn để sao chép sang B. Nếu trong lúc quét có các cập nhật trạng thái, đơn có thể đi qua ranh giới trang và biến mất khỏi lần duyệt. **Không nên xem quét offset qua tập dữ liệu sống là giao thức đồng bộ có bảo đảm “mỗi thay đổi được thấy một lần”.**

Tùy mục tiêu, cân nhắc:

- Đồng bộ ban đầu bằng **snapshot/export** có định danh và thời điểm chốt rõ ràng.
- Sau đó nhận thay đổi qua **event stream, change log hoặc cơ chế incremental sync** với sequence/checkpoint đáng tin.
- Thiết kế xử lý trùng, retry, out-of-order và đối soát định kỳ ở hệ thống nhận.
- Cung cấp cursor/checkpoint riêng cho sự kiện thay đổi; cursor này không đồng nghĩa offset của danh sách thực thể hiện tại.

Việc phát sự kiện và đồng bộ có thể dùng bảo đảm at-least-once và yêu cầu client khử trùng theo event ID; cơ chế cụ thể phải được tài liệu hóa. Điều quan trọng là chọn giao thức có thể chứng minh được tính đầy đủ dữ liệu, thay vì chỉ tăng `limit` của truy vấn offset.

## 12. Cache, ETag và tính “mới” của trang

`GET` thường có thể được cache theo chính sách HTTP, nhưng cache trang không đồng nghĩa cố định toàn bộ danh sách.

Ví dụ:

- Trang 1 `offset=0` được cache tại T0.
- Trang 2 `offset=3` được truy vấn mới tại T1, sau khi thêm bản ghi X.
- Client ghép trang 1 cũ và trang 2 mới, có thể thấy C trùng như ví dụ trước.

Ngay cả khi mỗi trang có `ETag` riêng và sử dụng conditional request hợp lệ, **ETag bảo vệ phiên bản của một representation/URI cụ thể**, không tự tạo snapshot nhất quán **xuyên nhiều URI phân trang**. Muốn có tập kết quả chung tại T0 phải có snapshot token/version hoặc một quy tắc dữ liệu lịch sử đáng tin.

Với danh sách riêng tư, cache phải tuân thủ quyền và tính riêng tư; chỉ sử dụng shared cache nếu chính sách xác thực, quyền truy cập và cache key đảm bảo không rò rỉ dữ liệu giữa người dùng/tenant. Nếu dữ liệu nhạy cảm và yêu cầu luôn chính xác theo quyền hiện tại, có thể dùng `Cache-Control: no-store` hoặc chính sách cache chặt phù hợp.

## 13. Lỗi thường gặp trong triển khai

**Thiếu `ORDER BY` hoặc khóa phá hòa.** Trang trước và sau không có thứ tự xác định ngay cả khi không có thay đổi nghiệp vụ đáng kể.

**Giả định offset bảo đảm duyệt hết.** Thêm/xóa/cập nhật giữa hai request có thể làm bản ghi trùng hoặc bỏ sót.

**Thay filter/sort mà giữ offset.** Client đang duyệt một tập kết quả mới nhưng vẫn bắt đầu ở vị trí cũ.

**Dùng `COUNT(*)` mọi lần gọi mà chưa đo chi phí.** Count có thể làm chậm truy vấn trên tập lớn và không bảo đảm đúng với các trang sau.

**Đưa `offset` vào SQL không kiểm tra.** Giá trị âm, lớn bất thường hay kiểu không hợp lệ có thể gây lỗi hoặc làm tăng tải; cần parse nghiêm ngặt và giới hạn.

**Cho phép sort theo mọi trường do client truyền.** Dễ tạo query quá đắt, bộc lộ trường không được công bố hoặc mở đường cho SQL injection khi ghép tên cột trực tiếp.

**Coi `limit=100` là bảo đảm an toàn dù `offset` rất sâu.** Một trang nhỏ vẫn có thể đắt vì bước bỏ qua và các bộ lọc phức tạp.

**Trả `404` khi offset vượt số phần tử hiện có.** Đối với một truy vấn tập hợp hợp lệ, trang rỗng thường nên là `200` với `items: []`.

**Coi `hasMore` hay `totalCount` là bất biến.** Chúng phản ánh quan sát của query/đếm tại một thời điểm, trừ khi có snapshot bảo đảm.

**Nhầm cursor với snapshot.** Cursor giảm phụ thuộc vào offset, nhưng không tự tránh được mọi trường hợp xóa, đổi khóa sort hoặc đổi quyền truy cập.

**Bỏ quên giới hạn quyền và tenant khi đếm tổng.** Có thể làm lộ sự tồn tại hoặc quy mô dữ liệu không được phép xem.

## 14. Kịch bản kiểm thử cần có

Một API dùng offset nên được kiểm thử cả khi dữ liệu cố định và khi có thay đổi đồng thời:

| Ca kiểm thử | Thiết lập | Kỳ vọng |
|---|---|---|
| Trang đầu | 7 bản ghi, `offset=0&limit=3` | Trả 3 bản ghi đầu theo sort |
| Trang giữa | `offset=3&limit=3` | Trả vị trí 4–6 |
| Trang cuối | `offset=6&limit=3` | Trả 1 bản ghi, `hasMore=false` |
| Ngoài cuối | `offset=9&limit=3` | `200` và `items=[]` |
| Trùng khóa sort | Nhiều bản ghi có `createdAt` giống nhau | Thứ tự phụ `id` tạo trật tự xác định |
| Chèn đầu danh sách | Gọi trang 1, thêm X, gọi trang 2 | Ghi nhận khả năng trùng; hành vi theo hợp đồng |
| Xóa trước ranh giới | Gọi trang 1, xóa B, gọi trang 2 | Ghi nhận khả năng bỏ sót D |
| Đổi `updatedAt` | Sửa bản ghi khiến vị trí sort đổi | Kiểm tra kết quả và giới hạn bảo đảm đã tài liệu hóa |
| Đổi filter/sort | Gọi lại với điều kiện mới | Client bắt đầu offset=0 |
| Tham số sai | `offset=-1`, `limit=0`, `limit=1000` | Lỗi `400` theo chính sách ví dụ |
| Tràn số | Offset hoặc page vượt kiểu số an toàn | Từ chối, không wrap/truncate |
| Offset sâu | Gọi gần giới hạn tối đa | Độ trễ/DB work trong ngân sách đã xác định |
| Total count | Cập nhật dữ liệu giữa count và list | Không tuyên bố snapshot nếu thực tế không có |
| Khác tenant | Hai caller có quyền khác nhau | Cả danh sách, count và liên kết đúng phạm vi |
| Snapshot | Các trang dùng cùng `snapshotId` | Thứ tự/tập bản ghi không đổi theo cam kết snapshot |
| Cursor | Chèn X phía trước mốc sau khi lấy trang 1 | Truy vấn keyset không lặp mốc vì chèn đầu, với khóa sort bất biến |
| Cache | Trang đầu cũ và trang sau mới | Không diễn giải nhầm thành dữ liệu snapshot |

### 14.1. Bài tập suy luận

Giả sử tập dữ liệu tại T0 là `[H, G, F, E, D, C, B, A]` theo mới nhất trước và client dùng `limit=4`:

1. Trang đầu có những bản ghi nào?
2. Ngay sau trang đầu, bản ghi X mới được chèn vào đầu. Trang hai với `offset=4` sẽ gồm những bản ghi nào?
3. Nếu thay vì thêm X, bản ghi G bị xóa sau trang đầu, trang hai sẽ gồm những bản ghi nào?
4. Một client đang xuất báo cáo và bắt buộc không bỏ sót bản ghi trong tập T0 nên dùng offset độc lập, cursor hay snapshot?

**Gợi ý đáp án:**

1. Trang đầu: `[H, G, F, E]`.
2. Sau khi thêm X, tập là `[X, H, G, F, E, D, C, B, A]`; trang hai bắt đầu tại offset 4, nhận `[E, D, C, B]`. E bị lặp.
3. Sau khi xóa G, tập là `[H, F, E, D, C, B, A]`; trang hai nhận `[C, B, A]`. D bị bỏ sót.
4. Dùng **snapshot/export bảo đảm tập dữ liệu cố định** (hoặc một cơ chế đọc lịch sử tương đương). Cursor riêng lẻ chưa đủ nếu dữ liệu và quyền có thể thay đổi.

Bài tập cho thấy ngay cả khi server tuân thủ hoàn toàn `offset`, `limit` và `sort`, dữ liệu biến động vẫn khiến trải nghiệm hoặc tính đầy đủ của quá trình quét thay đổi.

## 15. Checklist thiết kế API dùng offset

- [ ] `offset` được định nghĩa là **số bản ghi bỏ qua**, bắt đầu từ 0.
- [ ] `limit` có mặc định, giá trị tối đa, chính sách xử lý giá trị sai và giới hạn số học.
- [ ] Bộ lọc và thứ tự sắp xếp được công bố; thứ tự có khóa phá hòa duy nhất.
- [ ] Client giữ nguyên filter/sort/limit khi chuyển trang và reset offset khi đổi điều kiện.
- [ ] Response trả metadata có ý nghĩa rõ ràng, như `returned` và `hasMore`.
- [ ] Nếu cung cấp `totalCount`, đã định nghĩa tính chính xác, quyền truy cập và chi phí.
- [ ] Có kiểm thử khi thêm, xóa, cập nhật và thay đổi quyền giữa hai trang.
- [ ] Có giới hạn offset sâu, rate limit và quan sát hiệu năng.
- [ ] Cả danh sách và COUNT đều dùng cùng chính sách phân quyền/tenant.
- [ ] Đã mô tả khả năng trùng/bỏ sót khi dữ liệu sống thay đổi.
- [ ] Nếu yêu cầu duyệt đầy đủ, đã chọn snapshot/export hoặc cơ chế đồng bộ có checkpoint.
- [ ] Nếu dùng cursor thay offset, đã xác định khóa sort, vòng đời token và hạn chế khi dữ liệu đổi.
- [ ] Cache và liên kết phân trang không làm client hiểu nhầm về tính nhất quán xuyên các request.
- [ ] Đã cân nhắc tương thích client khi đổi sort mặc định, hạn mức hoặc cấu trúc metadata.

**Phân trang bằng offset phù hợp khi mục tiêu là điều hướng đơn giản trong một tập kết quả và có thể chấp nhận dữ liệu thay đổi giữa các lần đọc.** Thứ tự xác định, giới hạn hợp lý và metadata rõ ràng giúp cách này dễ sử dụng và vận hành. Khi yêu cầu chuyển sang quét dữ liệu lớn hoặc đồng bộ có tính đầy đủ nghiêm ngặt, cần xem xét keyset/cursor, snapshot hoặc giao thức thay đổi chuyên biệt thay vì giả định các offset liên tiếp tạo ra một ảnh chụp bất biến.

### Tài liệu tham khảo

- **RFC 9110 — HTTP Semantics** (GET, representation, cache semantics): https://www.rfc-editor.org/rfc/rfc9110
- **RFC 8288 — Web Linking** (liên kết `next` và `prev` khi API công bố điều hướng): https://www.rfc-editor.org/rfc/rfc8288
- **RFC 9111 — HTTP Caching** (phản hồi được cache và tính mới): https://www.rfc-editor.org/rfc/rfc9111
- **OpenAPI Specification 3.1** (mô tả query parameter và response schema): https://spec.openapis.org/oas/v3.1.1.html
- **PostgreSQL Documentation — LIMIT and OFFSET** (ngữ nghĩa và lưu ý sắp xếp): https://www.postgresql.org/docs/current/queries-limit.html
- **OWASP API Security Top 10 (2023) — API4: Unrestricted Resource Consumption**: https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/
