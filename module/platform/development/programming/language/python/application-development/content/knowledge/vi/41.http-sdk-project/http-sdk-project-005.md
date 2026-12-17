# Viết contract test với máy chủ mẫu cho cả hai client: phân trang, dữ liệu sai, rate limit, timeout và đóng pool

> **Trọng tâm bài học:** thiết kế cùng một hợp đồng quan sát được cho client đồng bộ và bất đồng bộ, từ query phân trang đến dữ liệu, lỗi và vòng đời tài nguyên. **Nguyên tắc cốt lõi:** đặt kỳ vọng tĩnh độc lập với SDK, thay thế ở biên transport bằng fixture hữu hạn và chỉ kết luận trong giới hạn bằng chứng của mô hình trong bộ nhớ.

## Mục tiêu học tập

- Đặc tả đầu vào, kết quả miền, lỗi công khai và số tương tác của cùng một ca cho hai client.
- Thiết kế fixture riêng theo từng cặp ca–chế độ, giữ bộ dựng yêu cầu và bộ giải mã của SDK trong phạm vi quan sát.
- Phân biệt kết thúc phân trang hợp lệ với schema lỗi, rate limit và timeout bằng kỳ vọng cụ thể.
- Xác định assertion về quyền sở hữu, đóng response và hoàn tất đóng async trước cleanup dự phòng.
- Lập hồ sơ contract test bằng bảng và giả mã, nêu rõ điều không được suy ra về mạng hoặc pool thật.

Một SDK có thể trả đúng sản phẩm trong ví dụ đơn giản nhưng vẫn sai hợp đồng: bỏ qua trang thứ hai, biến dữ liệu thiếu thành danh sách rỗng, coi `429` là thành công hoặc giữ tài nguyên sau khi người dùng thoát. Khi cung cấp cả client đồng bộ và bất đồng bộ, cùng một hợp đồng còn có thể bị triển khai lệch ở hai nhánh.

Bài học thiết kế bộ contract test cho SDK danh mục sản phẩm thông thường trong dự án ứng dụng Python. SDK có thể được dùng từ công cụ dòng lệnh hoặc trong dịch vụ web. Trọng tâm là xác định đầu vào cố định, hành vi quan sát được và kết quả mong đợi độc lập với mã SDK.

**Phạm vi:** mọi máy chủ mẫu trong bài chỉ là fixture trong bộ nhớ, nối qua fake transport. Các khối minh họa là dữ liệu khai báo hoặc giả mã không thực thi. Không khởi động máy chủ, mở cổng, gửi yêu cầu mạng, chạy test hay chờ thời gian thật. Không dùng dịch vụ bên ngoài hoặc dữ liệu người dùng. Các ca dữ liệu sai chỉ là sai khác schema thông thường đã xác định trước, không phải dò tìm lỗi bảo mật.

## 1. Bối cảnh và ranh giới kiểm tra

Sau bài học, người học cần thiết kế được:

- Một hợp đồng chung cho `CatalogClient` và `AsyncCatalogClient`.
- Máy chủ mẫu có kịch bản hữu hạn, nhật ký tương tác logic và kỳ vọng viết sẵn.
- Các ca phân trang, schema không khớp, `429`, timeout và vòng đời tài nguyên.
- Assertion kiểm tra cả dữ liệu trả về lẫn việc SDK **không** tiếp tục thao tác ngoài hợp đồng.
- Báo cáo nêu đúng điều fixture chứng minh được, không suy diễn thành kết quả kiểm tra mạng hoặc pool thật.

Cần biết trước JSON, ngoại lệ Python, context manager, iterator và `async`/`await`. Không cần cơ sở dữ liệu hoặc một ứng dụng web đang hoạt động.

### Contract test khác unit test và kiểm tra triển khai thế nào?

| Cấp kiểm tra | Câu hỏi chính | Ví dụ trong SDK |
| --- | --- | --- |
| Unit test của bộ giải mã | Một hàm xử lý một giá trị đúng không? | Kiểm tra kiểu của `price_vnd` |
| Contract test ở biên SDK–HTTP | Giao diện công khai có biến thông điệp HTTP giả định thành kết quả hoặc lỗi đúng không? | Hai trang cố định tạo đúng ba sản phẩm theo thứ tự |
| Kiểm tra tích hợp với triển khai thật | Client, dịch vụ và hạ tầng có phối hợp đúng trong môi trường được phép không? | Không thuộc phạm vi bài này |

Không thay `list_products` bằng một mock trả sẵn `ProductPage`: như vậy đã bỏ qua phần đang cần kiểm tra. Điểm thay thế nằm **dưới** SDK, tại transport. Bộ dựng yêu cầu, bộ giải mã, ánh xạ lỗi và điều phối phân trang vẫn thuộc hệ thống cần quan sát.

Một fixture tự viết cũng có thể cùng sai với SDK. Vì thế kết quả mong đợi phải được duyệt từ hợp đồng, không tính bằng chính hàm giải mã hay thuật toán phân trang của SDK. Bộ này chứng minh sự phù hợp với **hợp đồng mẫu**, không tự chứng minh nhà cung cấp thật đang tuân thủ hợp đồng đó.

## 2. Chốt hợp đồng mẫu trước khi thiết kế ca

Mọi tên lớp và chính sách SDK dưới đây là quy ước của ví dụ học tập, không phải API sẵn có của HTTPX.

### 2.1. Hai giao diện, một ý nghĩa

| Thao tác | Client đồng bộ | Client bất đồng bộ |
| --- | --- | --- |
| Lấy một trang | `client.list_products(limit=2, cursor=None)` | `await client.list_products(limit=2, cursor=None)` |
| Duyệt sản phẩm | `for product in client.iter_products(limit=2)` | `async for product in client.iter_products(limit=2)` |
| Đóng SDK | `client.close()` | `await client.aclose()` |
| Quản lý phạm vi | `with CatalogClient(...)` | `async with AsyncCatalogClient(...)` |

`list_products` trả một `ProductPage`. `iter_products` trả iterator lười; nhánh async trả async iterator, không phải danh sách và không cần `await` chính đối tượng iterator. Chỉ khi tiêu thụ iterator mới phát sinh tương tác với fixture. Trong bài, mỗi iterator đọc tuần tự từng trang, không tải trước trang tiếp theo.

Đối tượng miền gồm:

```text
Product:
  id: chuỗi không rỗng
  name: chuỗi không rỗng
  price_vnd: số nguyên JSON không âm, không nhận boolean hoặc chuỗi số

ProductPage:
  items: danh sách Product, có thể rỗng
  next_cursor: chuỗi không rỗng hoặc null; field này bắt buộc có
```

Ví dụ chọn kiểm tra kiểu nghiêm ngặt cho field đã khai báo, nhưng bỏ qua field chưa biết để chấp nhận thông tin bổ sung. Vì vậy `price_vnd: "35000"` là sai kiểu, còn thêm `display_label` không làm trang mất hợp lệ. Đây là chính sách của SDK mẫu; không suy từ hành vi ép kiểu mặc định của một thư viện validation.

### 2.2. Hợp đồng thông điệp logic

- Phương thức: `GET`; đường dẫn: `/v1/products`.
- Query có `limit` dạng chuỗi; khi không có cursor thì **bỏ hẳn** tham số `cursor`, không gửi chữ `None` hoặc `null`.
- Cursor từ trang trước được truyền nguyên vẹn vào tham số `cursor` của trang sau.
- Header liên quan đến hợp đồng là `Accept: application/json`; so sánh tên header không phân biệt hoa thường. Không khóa toàn bộ header tự động của thư viện.
- `200` với JSON đúng schema tạo `ProductPage`.
- SDK kiểm tra mã trạng thái trước khi giải mã schema của trang sản phẩm.
- Chỉ `next_cursor = null` biểu thị kết thúc; không suy ra kết thúc từ số phần tử nhỏ hơn `limit`.
- Một trang được xác thực đầy đủ trước khi bất kỳ phần tử nào của trang đó được trả cho người dùng.

### 2.3. Lỗi công khai và chính sách không thử lại

| Tình huống đã định nghĩa | Kết quả công khai của SDK mẫu |
| --- | --- |
| `200`, JSON không hợp lệ hoặc không đúng schema | `ResponseSchemaError` |
| `429`, có `Retry-After` hợp lệ | `RateLimited`, giữ `status_code=429` và thời gian gợi ý |
| `429`, không có thời gian gợi ý hợp lệ | `RateLimited`, thời gian gợi ý là `None` |
| Timeout transport | `CatalogTimeout`, có field `phase` |
| Dùng SDK sau khi đã đóng | `ClientClosedError` trước khi chạm transport |

**SDK mẫu không tự retry**, kể cả với `GET`. Gặp `429` hoặc timeout, nó dừng thao tác hiện tại và báo lỗi. Ứng dụng gọi SDK quyết định lịch làm việc tiếp theo. Không có retry ngầm ở transport mẫu. Điều này giúp kiểm tra rõ việc tôn trọng rate limit, thay vì tạo thêm lưu lượng để chờ một lần thành công.

Với iterator, các phần tử từ trang hợp lệ trước đó có thể đã được giao cho người gọi. Nếu trang sau lỗi, iterator phát lỗi chứ không biến lỗi thành kết thúc bình thường. SDK không thể thu hồi các phần tử đã giao; bài không hứa tính nguyên tử cho toàn bộ danh mục.

## 3. Máy chủ mẫu trong bộ nhớ và fake transport

### 3.1. Kiến trúc và phần không được giả lập

```mermaid
flowchart TD
    SPEC["Đặc tả ca và kỳ vọng độc lập"] --> SYNC["CatalogClient"]
    SPEC --> ASYNC["AsyncCatalogClient"]
    SYNC --> SLOGIC["Dựng yêu cầu, giải mã, ánh xạ lỗi và phân trang sync"]
    ASYNC --> ALOGIC["Dựng yêu cầu, giải mã, ánh xạ lỗi và phân trang async"]
    SLOGIC --> ST["Fake transport sync"]
    ALOGIC --> AT["Fake transport async"]
    ST --> FIX["FixtureServer: kịch bản hữu hạn trong bộ nhớ"]
    AT --> FIX
    FIX --> OBS["Phản hồi cố định, tín hiệu timeout và sổ vòng đời"]
    OBS --> CHECK["Đối chiếu từng nhánh với kỳ vọng tĩnh"]
    SPEC --> CHECK
```

Hai đường đến `FixtureServer` biểu thị cùng định nghĩa ca; mỗi đường dùng một trạng thái mới, không dùng chung hàng đợi hay response đang mở.

`FixtureServer` ở đây là tên một thành phần của thiết kế, không phải web server được cài hay chạy. Nó nhận bản mô tả yêu cầu logic từ transport giả và trả thông điệp đã khai báo. Không có DNS, TCP, TLS hay thời gian chờ mạng.

HTTPX cho phép tiêm transport; `MockTransport` ánh xạ thông điệp sang phản hồi định trước. Nếu cần adapter riêng, giao diện transport đồng bộ dùng `BaseTransport`, còn nhánh bất đồng bộ dùng `AsyncBaseTransport`. Thiết kế này chọn biên transport thay vì dựng máy chủ nghe cổng. Xem [tài liệu transport chính thức của HTTPX](https://www.python-httpx.org/advanced/transports/).

Không dùng một handler trả `200` cho mọi đường dẫn. Làm vậy khiến lỗi sai path hoặc cursor vẫn được che đi. Với mỗi ca, fixture phải mô tả:

1. Các bước mong đợi theo thứ tự.
2. Phương thức, path, query và header cần so khớp ở mỗi bước.
3. Phản hồi hoặc sự kiện lỗi cố định của từng bước.
4. Số lần tương tác chính xác và các sự kiện đóng cần có.

Không khớp bước nào thì báo **lỗi kịch bản fixture**, không giả thành `404` rồi để SDK ánh xạ sang một lỗi hợp lệ. Tuyệt đối không chuyển tiếp sang mạng làm phương án dự phòng.

### 3.2. Trạng thái riêng cho mỗi ca và mỗi client

Một fixture được tạo mới cho từng cặp `(case_id, client_mode)`. Không dùng chung hàng đợi phản hồi, con trỏ trang hoặc bộ đếm giữa nhánh sync và async.

```text
FixtureState, chỉ là mô hình dữ liệu:
  remaining_steps: các bước chưa tiêu thụ
  interactions: nhật ký method/path/query đã thấy
  events: nhật ký tạo client, đọc/đóng response, đóng transport
  response_leases: số response giả đang còn mở
  transport_close_count: số lần thực sự hoàn tất đóng
  async_close_awaited: đánh dấu kết thúc đóng async, không chỉ tạo coroutine
```

`response_leases` là phép đo mô phỏng quyền giữ tài nguyên của response, **không phải** số kết nối TCP. Trạng thái này giúp diễn đạt assertion về giải phóng tài nguyên mà không đụng vào thuộc tính pool riêng tư của thư viện.

Dữ liệu phản hồi và kết quả mong đợi là hai phần riêng. Có thể tái sử dụng dữ liệu JSON bất biến giữa hai chế độ, nhưng không dùng chung đối tượng response có vòng đời đọc/đóng. Mỗi lượt logic nhận một response giả mới.

## 4. Phân trang: dùng kỳ vọng tĩnh, không tự tính lại từ SDK

### 4.1. Bộ dữ liệu chuẩn

Phản hồi trang đầu:

```json
{
  "items": [
    {"id": "CAT-101", "name": "Sổ tay", "price_vnd": 35000},
    {"id": "CAT-102", "name": "Bút bi", "price_vnd": 12000}
  ],
  "next_cursor": "page-2"
}
```

Phản hồi trang tiếp theo:

```json
{
  "items": [
    {"id": "CAT-103", "name": "Thước", "price_vnd": 8000}
  ],
  "next_cursor": null
}
```

Bảng kỳ vọng viết sẵn, không nhập từ SDK:

| Bước | Method | Path | Query chính xác | Kết quả fixture |
| --- | --- | --- | --- | --- |
| 1 | `GET` | `/v1/products` | `limit=2`, không có `cursor` | Trang đầu |
| 2 | `GET` | `/v1/products` | `limit=2`, `cursor=page-2` | Trang tiếp theo |

Kết quả miền mong đợi:

```text
expected_products = [
  Product("CAT-101", "Sổ tay", 35000),
  Product("CAT-102", "Bút bi", 12000),
  Product("CAT-103", "Thước", 8000)
]
expected_ids = ["CAT-101", "CAT-102", "CAT-103"]
expected_interaction_count = 2
```

Không chỉ kiểm tra `len(actual) == 3`: SDK có thể trả lặp một sản phẩm mà vẫn đủ ba phần tử. Không chuyển kết quả sang `set` hoặc sắp xếp trước khi so sánh, vì sẽ mất bằng chứng về thứ tự và phần tử lặp. So sánh toàn bộ danh sách sản phẩm, rồi so sánh nhật ký yêu cầu logic.

### 4.2. Tách lấy một trang khỏi duyệt hết

Với `list_products`, kỳ vọng chỉ có **một** tương tác: SDK trả hai phần tử và `next_cursor="page-2"`, không tự đi tiếp.

Với `iter_products`, kỳ vọng ban đầu chưa có tương tác; tiêu thụ hết tạo đúng hai tương tác và ba sản phẩm ở trên. Sau khi gặp `null`, không có bước thứ ba. Hai hành vi này không được gộp thành một ca mơ hồ tên “pagination works”.

Giả mã cho cả hai nhánh:

```text
CA P-ALL, bản mô tả không thực thi
  CHUẨN BỊ: một FixtureServer mới với hai bước trong bảng
  SYNC:
    vào phạm vi CatalogClient sở hữu client HTTP giả
    lấy iterator bằng iter_products(limit=2)
    đối chiếu nhật ký tương tác hiện còn rỗng
    tiêu thụ iterator bằng vòng for để thu actual_products
    ra khỏi phạm vi SDK
  ASYNC:
    vào phạm vi AsyncCatalogClient sở hữu client HTTP giả
    lấy async iterator bằng iter_products(limit=2)
    đối chiếu nhật ký tương tác hiện còn rỗng
    tiêu thụ bằng async for để thu actual_products
    thoát phạm vi async và chờ đóng hoàn tất
  ĐỐI CHIẾU CHUNG:
    actual_products bằng expected_products viết sẵn
    nhật ký có đúng hai bước đã định nghĩa
    không còn bước bắt buộc nào chưa dùng
    không còn response giả đang mở
```

Mỗi nhánh dùng fixture riêng. Hai nhánh “đều ra cùng dữ liệu” chưa đủ, vì chúng có thể cùng sai. Mỗi nhánh phải tự bằng kỳ vọng tĩnh.

### 4.3. Các biên phân trang hữu ích

| Mã ca | Dữ kiện cố định | Kỳ vọng |
| --- | --- | --- |
| P-ONE | Trang đầu của bộ chuẩn, chỉ gọi `list_products` | Hai sản phẩm, giữ cursor, một tương tác |
| P-ALL | Hai trang chuẩn | Ba sản phẩm đúng thứ tự, hai tương tác |
| P-EMPTY | `items=[]`, `next_cursor=null` ở trang đầu | Danh sách kết quả rỗng, một tương tác |
| P-SHORT | Trang đầu chỉ có `CAT-101`, vẫn có `next_cursor=page-2`; trang hai có `CAT-103`, cursor `null` | Kết quả đúng `CAT-101`, `CAT-103`; vẫn có hai tương tác dù trang đầu ít hơn `limit` |
| P-STOP | Người gọi chỉ lấy sản phẩm đầu rồi chủ động đóng iterator | Một tương tác, không tải trước trang hai, không giữ response giả mở |

Không suy số trang dựa trên tổng số sản phẩm do fixture vừa trả về. Với từng ca, viết trước danh sách kết quả và số bước riêng. Các ca độc lập không cộng dồn nhật ký hoặc số liệu.

## 5. Dữ liệu sai: phân biệt schema không khớp với danh mục rỗng

Một trang `items=[]` là thành công hợp lệ. Một trang không có field `items` là vi phạm hợp đồng mẫu. Cả hai không thể cùng được biến thành `[]`.

### 5.1. Chỉ thay một điểm để biết nguyên nhân

Bắt đầu từ trang hợp lệ, mỗi ca thay đúng một chi tiết. Đây là dữ liệu minh họa lỗi tương thích thông thường, hữu hạn và được chọn thủ công.

| Mã ca | Dữ liệu fixture thay đổi | Kỳ vọng của cả hai client |
| --- | --- | --- |
| D-MISSING | `{"next_cursor": null}` | `ResponseSchemaError`, vị trí `items` |
| D-TYPE | `items` là chuỗi `"không có"` | `ResponseSchemaError`, vị trí `items` |
| D-PRICE | Một sản phẩm có `price_vnd: "35000"` | `ResponseSchemaError`, vị trí `items[0].price_vnd` |
| D-CURSOR | `next_cursor` là số `2` | `ResponseSchemaError`, vị trí `next_cursor` |
| D-JSON | Body văn bản cố định `khong-phai-json`, header JSON, status `200` | `ResponseSchemaError`, nhóm nguyên nhân giải mã JSON |
| D-EXTRA | Trang hợp lệ được thêm `display_label: "Danh mục"` | Thành công, dữ liệu miền không đổi theo chính sách bỏ qua field chưa biết |

Trong thiết kế lỗi công khai, `location` là chuỗi ổn định như trên và `reason` là mã ngắn của SDK, chẳng hạn `missing_field`, `wrong_type`, `invalid_json`. Không kiểm tra nguyên văn thông báo của thư viện validation vì câu chữ có thể thay đổi giữa các phiên bản.

Với D-JSON, fixture giữ body văn bản thô; không dùng tiện ích tạo JSON cho một đối tượng chuỗi, bởi tiện ích đó sẽ tạo ra JSON hợp lệ chứa một chuỗi. Với D-PRICE, không cho fixture tự ép kiểu trước khi trả dữ liệu.

### 5.2. Lỗi ở trang thứ hai không được che mất

Kịch bản D-PAGE2 gồm trang đầu chuẩn và trang thứ hai có một sản phẩm sai kiểu giá. Khi tiêu thụ iterator, kỳ vọng:

1. Người gọi đã nhận `CAT-101` và `CAT-102` từ trang đầu.
2. Lần tiếp tục duyệt phát `ResponseSchemaError` tại vị trí đã định nghĩa.
3. Không trả bất kỳ phần tử nào từ trang thứ hai chưa xác thực đầy đủ.
4. Có đúng hai tương tác, không có trang thứ ba và không tự retry.
5. Response giả của trang lỗi vẫn được đóng; khi thoát phạm vi SDK, tài nguyên sở hữu được giải phóng.

Không dùng một thao tác gom danh sách rồi chỉ kiểm tra “có ngoại lệ”. Cần thiết kế việc quan sát từng phần tử để xác minh prefix đã được giao và ranh giới xác thực trang. Cũng không biến lỗi thành `StopIteration` hay `StopAsyncIteration`, vì như vậy người dùng sẽ tưởng đã tải đủ danh mục.

## 6. Rate limit: dừng đúng chỗ, giữ thông tin cần thiết

Mã `429` biểu thị giới hạn tần suất; phản hồi có thể kèm `Retry-After`. Đây không phải bảo đảm rằng header luôn có. Xem [RFC 6585, mục 4](https://www.rfc-editor.org/rfc/rfc6585#section-4). `Retry-After` có thể là số giây hoặc HTTP-date, theo [RFC 9110, mục 10.2.3](https://www.rfc-editor.org/rfc/rfc9110#section-10.2.3).

### 6.1. Kịch bản dừng sau một lần

Fixture R-SECONDS được khai báo như sau:

```text
bước duy nhất:
  thông điệp mong đợi: GET /v1/products, query {limit: "2"}
  phản hồi: status 429
  header: Retry-After = "3"
  body JSON: {"error": "rate_limited"}

kỳ vọng công khai:
  loại lỗi: RateLimited
  status_code: 429
  retry_after_seconds: 3
  số tương tác: 1
  số lần ngủ/chờ do SDK tự yêu cầu: 0
  tương tác tiếp theo: không có
```

Body không có `items` và `next_cursor` là cố ý: nhánh xử lý status phải tạo `RateLimited` trước bộ giải mã `ProductPage`. Nếu ca này tạo `ResponseSchemaError`, thứ tự ánh xạ lỗi đang sai.

Bằng chứng tôn trọng giới hạn trong hợp đồng mẫu là **không tự thử lại và không tiếp tục phân trang**, đồng thời giữ thông tin để ứng dụng lập lịch phù hợp. Không thiết kế vòng gọi liên tục cho đến khi nhận `429`; trạng thái đó đã nằm sẵn trong fixture.

### 6.2. Các biến thể header đã định nghĩa

SDK mẫu công khai thời gian gợi ý dưới dạng số giây không âm hoặc `None`. Những lựa chọn dưới đây là chính sách cụ thể của ví dụ:

| Mã ca | Giá trị header và đồng hồ cố định | Kỳ vọng |
| --- | --- | --- |
| R-SECONDS | `Retry-After: 3` | `retry_after_seconds=3` |
| R-DATE | Đồng hồ UTC là `2025-01-01T00:00:00Z`; header `Wed, 01 Jan 2025 00:00:03 GMT` | `retry_after_seconds=3` |
| R-MISSING | Không có header | `retry_after_seconds=None` |
| R-INVALID | Header là `sau-do` | `retry_after_seconds=None`, vẫn là `RateLimited` |

Không đọc đồng hồ máy trong R-DATE. Dùng đồng hồ fixture để phép trừ luôn cho kết quả ba giây. Header không hợp lệ không làm SDK chuyển thành thành công và cũng không cấp quyền thử lại ngay.

Ở ca R-PAGE2, trang đầu chuẩn thành công, bước hai trả `429` với header `3`. Prefix được giao là `CAT-101`, `CAT-102`; sau đó phát `RateLimited`, tổng hai tương tác. Không phát sinh bước thứ ba. Ứng dụng dùng SDK chỉ được lập lịch lượt làm việc sau phù hợp với thời gian gợi ý; bài không tạo hoặc chạy lịch đó.

## 7. Timeout: kiểm tra ánh xạ và cấu hình, không giả vờ đo mạng

HTTPX phân biệt timeout kết nối, đọc, ghi và chờ lấy kết nối từ pool. Timeout đọc áp dụng cho việc chờ một phần dữ liệu; không đồng nghĩa với hạn chót tổng cho toàn bộ nghiệp vụ. Tham khảo [tài liệu timeout HTTPX](https://www.python-httpx.org/advanced/timeouts/).

Hợp đồng mẫu chọn cấu hình rõ ràng:

```text
TimeoutPolicy của ví dụ, đơn vị giây:
  connect = 1.0
  read    = 2.0
  write   = 2.0
  pool    = 0.5
```

Các giá trị này phục vụ thiết kế ca, không phải khuyến nghị hiệu năng cho mọi hệ thống. Tách hai câu hỏi:

- **Truyền cấu hình:** SDK có chuyển đúng bốn giá trị đến điểm tạo client HTTP không? Một factory giả ghi nhận tham số khởi tạo, không tạo client mạng.
- **Xử lý lỗi:** khi transport giả phát một loại timeout xác định, SDK có đưa ra lỗi công khai đúng và dọn tài nguyên không?

HTTPX có các lớp `ConnectTimeout`, `ReadTimeout`, `WriteTimeout` và `PoolTimeout`. Dùng đúng tên loại khi thiết kế ánh xạ; đừng nhầm với `HTTPStatusError`. Xem [phân cấp ngoại lệ HTTPX](https://www.python-httpx.org/exceptions/).

| Mã ca | Sự kiện fixture tại biên transport | Kỳ vọng miền |
| --- | --- | --- |
| T-CONNECT | `ConnectTimeout` | `CatalogTimeout(phase="connect")` |
| T-READ | `ReadTimeout` | `CatalogTimeout(phase="read")` |
| T-WRITE | `WriteTimeout` | `CatalogTimeout(phase="write")` |
| T-POOL | `PoolTimeout` | `CatalogTimeout(phase="pool")` |

Mỗi ca có đúng một lần SDK chạm transport giả, không có phản hồi HTTP thành công, không ngủ và không retry. `status_code` của lỗi timeout mẫu là `None`; không gán một mã HTTP hư cấu. Nếu SDK giữ nguyên nguyên nhân bằng exception chaining, assertion có thể đối chiếu loại nguyên nhân mà không khóa nội dung câu thông báo.

Đối với phép đọc danh mục `GET` không có body, T-WRITE chỉ kiểm tra nhánh ánh xạ ngoại lệ đã cam kết, không chứng minh nghiệp vụ đó sẽ thường gặp timeout ghi ngoài thực tế.

### Điều fixture không chứng minh được

Phát `ReadTimeout` trực tiếp trong fake transport chứng minh cách SDK xử lý **tín hiệu timeout**. Nó không chứng minh bộ đếm thời gian thật hoạt động. Tương tự, T-POOL không tạo pool cạn hay làm đầy tài nguyên; nó chỉ kiểm tra ánh xạ `PoolTimeout`.

Không dùng “handler chờ lâu hơn hai giây” để kết luận timeout đọc HTTPX đúng. Từ ranh giới không có I/O mạng của thiết kế này, không thể suy ra phép đo thời gian mạng. Không cần `sleep`, cổng tạm hay tải đồng thời. Giới hạn đó phải xuất hiện trong báo cáo kết quả thay vì bị che bằng một assertion thời gian mơ hồ.

## 8. Đóng pool: chuyển yêu cầu thành hợp đồng vòng đời quan sát được

### 8.1. Phân biệt ba việc

1. Đóng response đang giữ quyền sử dụng tài nguyên.
2. Đóng client/transport do SDK sở hữu khi hết phạm vi.
3. Giữ nguyên client mượn từ ứng dụng, để bên sở hữu tự đóng sau đó.

HTTPX khuyến khích dùng `Client` qua context manager hoặc gọi `.close()` để dọn pool. Tham khảo [hướng dẫn client HTTPX](https://www.python-httpx.org/advanced/clients/). Nhánh bất đồng bộ dùng `async with` hoặc `await client.aclose()`; đóng response trong chế độ streaming thủ công cũng cần được bảo đảm. Xem [hướng dẫn async HTTPX](https://www.python-httpx.org/async/).

SDK mẫu không công khai streaming HTTP. Mỗi trang được đọc, xác thực rồi trả về dưới dạng dữ liệu miền; response giả không được giữ mở cho đến tận lúc người dùng dùng xong `Product`. Vì vậy P-STOP không được giữ tài nguyên trang đầu chỉ vì iterator chưa tiêu thụ hết.

### 8.2. Quy tắc quyền sở hữu

| Chế độ tạo SDK | Khi SDK đóng | Khi kết thúc toàn bộ fixture |
| --- | --- | --- |
| SDK tự tạo client HTTP qua factory giả | SDK phải đóng client/transport đó | Không còn tài nguyên sở hữu nào mở |
| SDK nhận client HTTP do ứng dụng truyền vào | SDK chỉ đóng wrapper của mình, không đóng client được mượn | Fixture đóng client mượn với vai trò bên sở hữu |

Wrapper đã đóng thì mọi thao tác mới phát `ClientClosedError` trước transport, kể cả khi client HTTP bên dưới còn mở do được mượn. SDK mẫu cho phép gọi đóng lặp lại an toàn; số lần **thực sự giải phóng** transport sở hữu vẫn là một.

Chính sách sở hữu phải được nêu rõ trong API trước khi viết assertion. Không mặc định rằng nhận một client qua tham số đồng nghĩa với được quyền đóng nó.

### 8.3. Ma trận vòng đời cho hai chế độ

| Mã ca | Đường thoát | Assertion sau khi ra khỏi phạm vi SDK |
| --- | --- | --- |
| L-OK | Trang hợp lệ | Response giả không còn mở; transport sở hữu đã đóng một lần |
| L-SCHEMA | Giải mã trang phát lỗi | Response giả của trang lỗi đã đóng; lỗi schema vẫn đến người gọi |
| L-RATE | Nhận `429` | Response giả đã đóng; lỗi rate limit không bị mất |
| L-TIMEOUT | Transport phát timeout trước khi có response | Không có response giả để rò rỉ; client sở hữu vẫn được đóng |
| L-EARLY | Người gọi đóng iterator sau phần tử đầu | Không tải trước trang hai; không giữ response giả mở |
| L-REPEAT | Gọi đóng thêm sau khi đã đóng | Không giải phóng lần hai; không thêm tương tác |
| L-AFTER | Gọi lại thao tác sau khi SDK đóng | `ClientClosedError`; số tương tác không tăng |
| L-BORROW | SDK dùng client mượn | Client mượn chưa bị SDK đóng; bên sở hữu fixture đóng sau |

Nhánh async phải quan sát dấu hiệu **đã hoàn tất** `aclose`, không chỉ việc hàm được gọi. Một coroutine đóng được tạo ra nhưng không được `await` không phải bằng chứng tài nguyên đã được dọn. Trong mô hình fixture, `async_close_awaited` chỉ được ghi khi thao tác đóng giả đã hoàn tất.

### 8.4. Thứ tự assertion không được che lỗi vòng đời

```text
CA L-OK, giả mã không thực thi
  fixture tạo một transport sở hữu có sổ sự kiện riêng
  vào phạm vi SDK
    lấy và đối chiếu một trang hợp lệ
    ghi nhận response_leases đã trở về 0
  thoát phạm vi SDK
  đối chiếu transport_close_count == 1 ngay tại đây
  đối chiếu SDK không cho phép thao tác mới
  cuối cùng fixture thu hồi phần tài nguyên còn sót để cô lập ca khác
```

Đừng để fixture đóng client thay SDK **trước** khi kiểm tra bộ đếm. Bộ test khi đó chỉ chứng minh fixture dọn giỏi, không chứng minh SDK có đóng pool.

Một phép đo `transport_close_count=1` chứng minh SDK đã chuyển tiếp việc đóng đến biên transport giả. Vì không có socket hay pool mạng thật, báo cáo không được ghi “đã chứng minh mọi kết nối TCP được đóng”. Đây là giới hạn bằng chứng, không phải lý do bỏ ca vòng đời.

## 9. Tổ chức cùng bộ ca cho sync và async

Có thể chia thiết kế thành ba phần:

- **Định nghĩa ca dùng chung:** JSON cố định, chuỗi tương tác mong đợi, dữ liệu miền và lỗi mong đợi.
- **Bộ điều khiển riêng:** một driver đồng bộ, một driver bất đồng bộ. Mỗi driver chỉ khác cách vào phạm vi, gọi API, tiêu thụ iterator và đóng tài nguyên.
- **Phép đối chiếu dùng chung:** so sánh dữ liệu đã thu, loại lỗi/field công khai, nhật ký và sổ vòng đời.

```text
Ma trận thiết kế, không phải lệnh chạy:
  với mỗi case_id đã duyệt:
    nhánh sync  -> trạng thái fixture mới -> driver sync  -> đối chiếu độc lập
    nhánh async -> trạng thái fixture mới -> driver async -> đối chiếu độc lập
```

Không dùng `asyncio.run` ẩn trong driver đồng bộ để giả vờ đã có hai triển khai. Không gọi hàm sync gây chặn bên trong nhánh async của thiết kế. Cũng không gom mọi thao tác thành một lớp tiện ích quá rộng khiến lỗi thiếu `await` bị che đi.

Đối với iterator, driver chỉ chuẩn hóa **kết quả quan sát**, không tự thêm logic phân trang. Nếu driver tự nối trang khi SDK không làm, lỗi của SDK sẽ bị bộ test sửa hộ.

Một ca lỗi nên tạo bản ghi quan sát kiểu sau:

```text
observation:
  delivered_products: danh sách phần tử đã giao trước lỗi
  error_type: tên lỗi công khai hoặc không có
  error_fields: các field ổn định đã thỏa thuận
  interaction_log: các tương tác logic thực tế
  lifecycle_log: các sự kiện đóng đã hoàn tất
```

Bản ghi này phải được so với kỳ vọng viết sẵn của chính ca đó, không chỉ so hai nhánh với nhau. Log không cần lưu toàn bộ đối tượng transport hoặc chi tiết nội bộ không thuộc hợp đồng.

## 10. Fixture, cleanup và thông tin thất bại

Nếu sau này hiện thực bằng pytest, fixture có thể tách phần cấp phát và thu hồi bằng `yield`. pytest thực hiện teardown cho fixture đã thiết lập thành công; nếu lỗi xảy ra trước `yield`, phần phía sau `yield` của fixture đó không tự chạy. Thiết kế cần đặt bảo vệ thu hồi ngay sau bước đã cấp phát tài nguyên và dùng phạm vi phù hợp. Xem [tài liệu fixture và safe teardown của pytest](https://docs.pytest.org/en/stable/how-to/fixtures.html#safe-teardowns).

Trong bài này chỉ thiết kế các nguyên tắc, không chạy pytest:

- Mỗi ca có trạng thái riêng và cleanup riêng; một lỗi assertion không làm bẩn ca tiếp theo.
- Tách “kiểm tra SDK đã tự đóng chưa” khỏi “thu hồi dự phòng của fixture”. Cần cả hai, theo đúng thứ tự.
- Ca mượn client có cleanup của bên sở hữu, nhưng kiểm tra SDK không đóng nhầm phải xảy ra trước cleanup đó.
- Fixture không bắt rồi nuốt lỗi test. Lỗi kịch bản không khớp phải được phân biệt với lỗi miền dự kiến.
- Nhánh async phải giữ bước thu hồi trong đúng phạm vi thực thi async của nó; không lưu client sống xuyên các phạm vi không được thiết kế để dùng chung.

Thông báo thất bại nên trả lời được bốn câu: ca nào, nhánh nào, kỳ vọng gì, thực tế khác ở đâu. Ví dụ minh họa, không phải kết quả một lần chạy:

```text
case=P-ALL, mode=async
expected interaction[1].query = {limit: "2", cursor: "page-2"}
observed interaction[1].query = {limit: "2"}
meaning: trang tiếp theo đã không giữ cursor của hợp đồng
```

Không báo mỗi “hai danh sách khác nhau” nếu khác biệt chính là query. Không dùng snapshot khổng lồ chứa header tự động hoặc biểu diễn đối tượng nội bộ; chúng tạo nhiễu khi đổi phiên bản phụ thuộc.

## 11. Hồ sơ thiết kế đủ để bàn giao

Một bộ contract test đáng tin cần có đặc tả và giới hạn bằng chứng, không chỉ danh sách tên test.

| Hạng mục | Điều phải có trong hồ sơ |
| --- | --- |
| Giao diện | Tên API sync/async, kiểu kết quả, iterator và ngoại lệ công khai |
| Dữ liệu | Các trang JSON và biến thể schema cố định, không sinh ngẫu nhiên |
| Phân trang | Kỳ vọng từng query, thứ tự sản phẩm và điều kiện dừng |
| Lỗi | Loại lỗi, field ổn định, prefix đã giao trước lỗi |
| Rate limit | Một phản hồi mẫu `429`, chính sách không tự retry, thông tin thời gian gợi ý |
| Timeout | Cấu hình ghi nhận tại factory giả và ánh xạ từng phase |
| Vòng đời | Quyền sở hữu, đóng response, đóng client, đóng lặp và dùng sau đóng |
| Tính cô lập | Fixture mới cho từng ca và từng chế độ |
| Báo cáo | Assertion theo hợp đồng, không suy diễn thành bằng chứng mạng thật |

## 12. Sản phẩm mẫu: hồ sơ bàn giao ca D-PAGE2

**Bối cảnh:** nhóm làm SDK danh mục cần bảo đảm hai client không che mất lỗi schema ở trang sau và vẫn giải phóng tài nguyên sở hữu. Đầu vào là trang đầu chuẩn có `CAT-101`, `CAT-102`, cursor `page-2`; trang hai chỉ có `CAT-103` với giá dạng chuỗi. Sản phẩm dưới đây là hồ sơ ca hoàn chỉnh để duyệt tĩnh, không phải mã chạy hay kết quả test đã thực hiện.

### 12.1. Đầu ra khai báo đầy đủ

```text
CONTRACT_CASE D-PAGE2
  phạm vi: fixture trong bộ nhớ, không có đường chuyển tiếp ra mạng
  API: iter_products(limit=2), tiêu thụ đến khi kết thúc hoặc có lỗi
  chế độ áp dụng: sync và async, mỗi chế độ có fixture mới
  sở hữu: SDK tự tạo client HTTP giả qua factory giả
  tải trước: không
  retry và chờ: không

  BƯỚC 1
    request:
      method: GET
      path: /v1/products
      query: {limit: "2"}; cursor phải vắng mặt
      header bắt buộc: Accept = application/json
    response:
      status: 200
      header: Content-Type = application/json
      body:
        {"items": [
          {"id": "CAT-101", "name": "Sổ tay", "price_vnd": 35000},
          {"id": "CAT-102", "name": "Bút bi", "price_vnd": 12000}
        ], "next_cursor": "page-2"}

  BƯỚC 2
    request:
      method: GET
      path: /v1/products
      query: {limit: "2", cursor: "page-2"}
      header bắt buộc: Accept = application/json
    response:
      status: 200
      header: Content-Type = application/json
      body:
        {"items": [
          {"id": "CAT-103", "name": "Thước", "price_vnd": "8000"}
        ], "next_cursor": null}

  EXPECTED_OBSERVATION, viết tay từ hợp đồng
    delivered_products:
      [Product("CAT-101", "Sổ tay", 35000),
       Product("CAT-102", "Bút bi", 12000)]
    error_type: ResponseSchemaError
    error_fields: {location: "items[0].price_vnd", reason: "wrong_type"}
    interaction_log: đúng request bước 1 rồi request bước 2
    interaction_count: 2
    remaining_required_steps: 0
    tự retry: 0
    tự ngủ hoặc chờ: 0
    response_leases ngay sau lỗi: 0
    transport_close_count sau thoát SDK, trước cleanup fixture: 1
    async_close_awaited sau thoát SDK async: true
    thao tác mới sau đóng: ClientClosedError, interaction_count vẫn là 2
```

Tên header được so không phân biệt hoa thường; các header ngoài hợp đồng không tham gia đối chiếu. Vị trí `items[0]` tính trong **trang lỗi**, không phải chỉ mục thứ ba của toàn danh mục. `remaining_required_steps=0` nghĩa là đã dùng hết hai bước khai báo, không có nghĩa thao tác nghiệp vụ thành công.

### 12.2. Trình tự đầu-cuối cho hai driver

```text
HỒ SƠ THAO TÁC, chỉ để đọc và duyệt
  với từng chế độ độc lập:
    tạo sổ fixture rỗng và hai bước khai báo của D-PAGE2
    vào phạm vi SDK sở hữu client HTTP giả
    lấy iterator nhưng chưa tiêu thụ; interaction_count phải là 0
    lấy phần tử đầu; đối chiếu Product CAT-101 đầy đủ
    lấy phần tử tiếp; đối chiếu Product CAT-102 đầy đủ
    tiếp tục duyệt; ghi nhận ResponseSchemaError và hai field đã định nghĩa
    đối chiếu prefix, hai request và response_leases bằng 0
    thoát phạm vi SDK; nhánh async phải chờ đóng hoàn tất
    đối chiếu transport_close_count bằng 1 trước cleanup dự phòng
    thử thao tác list_products trên wrapper đã đóng
    đối chiếu ClientClosedError và interaction_count vẫn bằng 2
    cuối cùng fixture thu hồi tài nguyên còn sót, kể cả khi đối chiếu thất bại

  driver sync dùng with, for và close theo giao diện SDK
  driver async dùng async with, async for và await aclose theo giao diện SDK
  mỗi driver chỉ thu quan sát, không tự nối trang hoặc giải mã thay SDK
```

**Tiêu chí nghiệm thu tĩnh:** chỉ duyệt hồ sơ là đủ xác định từng thông điệp, dữ liệu đã giao, lỗi kế tiếp và trách nhiệm đóng; không cần gọi mạng hoặc thực thi để điền chỗ trống. Nếu sau này hiện thực, kết quả quan sát của mỗi nhánh phải tự khớp toàn bộ hồ sơ, không chỉ khớp nhánh còn lại.

### 12.3. Phân tích lựa chọn và nhánh ngoại lệ

1. **Kỳ vọng độc lập:** prefix và field lỗi được viết trực tiếp, không gọi parser của SDK để tạo expected. Nhờ vậy lỗi ép kiểu ở SDK không được fixture vô tình chấp nhận cùng.
2. **Quan sát từng phần tử:** thu hai phần tử rồi quan sát lỗi, thay vì chỉ gom danh sách và kiểm tra có ngoại lệ. Cách này giữ bằng chứng rằng trang đầu đã được giao và trang lỗi không bị coi là kết thúc bình thường.
3. **Tách trạng thái hai nhánh:** sync và async dùng cùng nội dung hồ sơ nhưng khác hàng đợi và sổ đóng. Async không thể thừa hưởng bộ đếm đã đạt từ sync.
4. **Kiểm tra trước cleanup:** đo đóng SDK trước thu hồi dự phòng. Cleanup vẫn cần để cô lập ca, nhưng không được dùng để che việc SDK quên đóng.

**Nhánh ngoại lệ chủ đạo:** giá `"8000"` ở bước hai vi phạm chính sách kiểu nghiêm ngặt. Không trả `CAT-103`, không tự ép kiểu, không retry và không thêm bước ba; lỗi schema phải tới người gọi sau prefix hai sản phẩm. Nếu SDK quên cursor, fixture báo lỗi kịch bản ở bước hai, không trả trang lỗi như thể request hợp lệ. Nếu SDK cố gọi thêm sau hai bước, fixture báo tương tác thừa và tuyệt đối không tìm phản hồi từ dịch vụ thật. Đây là các tiêu chí duyệt của hồ sơ, không phải hướng dẫn tái hiện lỗi hay dò tìm dịch vụ.

## Lỗi thường gặp và cách sửa

Mỗi dòng dưới đây gồm biểu hiện thiết kế sai, hệ quả và cách chỉnh cụ thể:

| Thiết kế yếu | Vì sao không đủ | Điều chỉnh |
| --- | --- | --- |
| Fake trả thành công cho mọi lời gọi | SDK sai path vẫn được chấp nhận | Khớp kịch bản hữu hạn, báo lỗi khi thừa/sai bước |
| Chỉ kiểm tra số sản phẩm | Không phát hiện sai thứ tự hoặc lặp dữ liệu | So toàn bộ danh sách miền tĩnh |
| Dùng SDK parser để tạo expected | Cùng một lỗi xuất hiện ở hai phía | Viết expected trực tiếp từ hợp đồng |
| Chỉ kiểm tra nhánh sync | Chưa quan sát tiêu thụ async và đóng async | Áp cùng ma trận lên driver async riêng |
| Chỉ kiểm tra đóng lúc thành công | Bỏ lọt đường schema lỗi, rate limit, timeout | Có ca vòng đời cho từng đường thoát |
| Dùng fixture cleanup làm bằng chứng đóng | Cleanup che lỗi SDK | Kiểm tra trước thu hồi dự phòng |
| Đặt timeout nhưng không có ca lỗi | Không biết SDK ánh xạ timeout ra sao | Tách ca cấu hình và ca tín hiệu timeout giả |
| Để transport thật làm phương án dự phòng | Vượt phạm vi fixture và mất tính quyết định | Thiết kế không có đường chuyển tiếp ra mạng |

## Bài thực hành

Chỉ lập bảng và giả mã, không thực thi. Các bài độc lập, có fixture mới cho từng nhánh; không cộng dồn tương tác hoặc trạng thái giữa các bài.

1. **Cơ bản, P-ONE:** gọi `list_products(limit=2)` với đúng trang đầu chuẩn chứa `CAT-101`, `CAT-102`, `next_cursor="page-2"`. Lập bảng kết quả `ProductPage`, query, số tương tác và response còn mở trước khi thoát SDK. Nêu rõ có hay không lấy trang hai, áp dụng riêng cho sync và async.
2. **Schema sai, Q2:** gọi `list_products(limit=2)` và nhận D-PRICE ngay trang đầu: sản phẩm `CAT-101` có `price_vnd: "35000"`, các field khác hợp lệ. Viết loại lỗi, field `location`, số tương tác và cleanup; giải thích vì sao không chấp nhận chuỗi giá và không trả danh sách rỗng.
3. **Lỗi khi đang phân trang, Q1:** tiêu thụ `iter_products(limit=2)`; trang đầu chuẩn thành công, trang thứ hai trả `429`, `Retry-After: 3`, body `{"error": "rate_limited"}`. Ghi prefix đã giao, loại lỗi, field ổn định, số tương tác và yêu cầu cleanup cho cả hai client; xác định SDK có tự chờ hoặc thử tiếp không.
4. **Quyền sở hữu, Q3:** SDK mượn một client HTTP giả, lấy thành công P-ONE rồi đóng SDK. Lập thứ tự kiểm tra bộ đếm đóng client mượn, gọi lại wrapper đã đóng và cleanup cuối cùng. Ghi ai chịu trách nhiệm đóng client mượn và số tương tác ở từng thời điểm.
5. **Thiết kế tổng hợp, T-READ:** mỗi nhánh SDK sở hữu client HTTP giả; factory nhận cấu hình `connect=1.0`, `read=2.0`, `write=2.0`, `pool=0.5` giây, transport phát `ReadTimeout` ngay lần tương tác đầu, trước khi tạo response. Lập hai nhóm kỳ vọng cho cấu hình và lỗi/vòng đời; thêm một câu giới hạn bằng chứng về timeout thật. Không dùng đồng hồ thật hoặc trì hoãn.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. P-ONE trả `ProductPage` có hai `Product` đầy đủ: `CAT-101`/Sổ tay/35000 và `CAT-102`/Bút bi/12000, cursor `page-2`. Query chỉ có `limit="2"`, không có cursor; có một tương tác và `response_leases=0` sau khi trả trang. Không lấy trang hai vì `list_products` chỉ lấy một trang; async khác ở việc `await` lời gọi, không khác kết quả. Khi thoát SDK sở hữu, đóng transport một lần; async chờ đóng hoàn tất.
2. Q2 theo chính sách kiểu nghiêm ngặt phải phát `ResponseSchemaError` tại `items[0].price_vnd`, không tự ép chuỗi thành số. Rỗng là dữ liệu hợp lệ khác nghĩa với dữ liệu sai; trả `[]` sẽ che lỗi hợp đồng. Có một tương tác, không retry, response giả được đóng; nếu SDK sở hữu client thì đóng nó khi ra khỏi phạm vi, nhánh async chờ hoàn tất.
3. Q1 có prefix `CAT-101`, `CAT-102`, sau đó là `RateLimited(status_code=429, retry_after_seconds=3)`, đúng hai tương tác và không có bước ba. Response giả ở cả hai bước được đóng; SDK tự tạo client thì phải đóng client khi ra khỏi phạm vi. Nhánh async cần chờ cleanup hoàn tất. Không ngủ, retry hoặc giải mã body lỗi thành `ProductPage`, vì status được xử lý trước schema và lịch làm việc thuộc ứng dụng gọi.
4. Q3 có một tương tác P-ONE; response đã đóng. Kiểm tra ngay sau khi SDK đóng và trước cleanup của fixture: client mượn có bộ đếm đóng bằng không, nhưng wrapper SDK đã ngừng nhận thao tác mới. Gọi lại wrapper phát `ClientClosedError`, số tương tác vẫn một. Bên sở hữu fixture đóng client mượn sau phép đối chiếu; kết thúc toàn bộ ca không còn tài nguyên giả mở. Thứ tự này phân biệt SDK tôn trọng quyền sở hữu với fixture thu hồi hộ.
5. Nhóm cấu hình so bốn giá trị factory ghi nhận với `1.0/2.0/2.0/0.5`, không tạo client mạng. Nhóm lỗi yêu cầu `CatalogTimeout(phase="read", status_code=None)`, không sản phẩm đã giao, đúng một tương tác, không retry hay chờ, `response_leases=0` vì chưa có response; transport sở hữu đóng một lần sau thoát SDK và trước cleanup dự phòng. Nhánh async có `async_close_awaited=true`. Ca này chỉ kiểm tra chuyển cấu hình và ánh xạ tín hiệu giả, không đo bộ đếm timeout mạng thật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mock `list_products` trả sẵn `ProductPage` chưa kiểm tra được hợp đồng ở biên SDK–HTTP?
2. Tại sao một trang có ít sản phẩm hơn `limit` chưa đủ để dừng iterator?
3. Hai client đều trả cùng một danh sách có đủ chứng minh chúng tuân thủ hợp đồng không? Vì sao?
4. Phân tích nhận định: “T-POOL đạt thì giới hạn pool thật đã được xác minh.” Kết luận chính xác hơn là gì?
5. Một người viết ca P-ALL bằng cách sắp xếp hai danh sách ID trước khi so sánh. Tính chất nào của hợp đồng bị bỏ qua?
6. Nếu `aclose` đã được gọi nhưng coroutine đóng chưa được `await`, sổ vòng đời async có thể kết luận đã hoàn tất đóng không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cách mock đó bỏ qua bộ dựng request, giải mã JSON và ánh xạ status/lỗi. Cần đặt fixture dưới SDK ở biên transport để các phần này vẫn được quan sát với thông điệp đã định nghĩa.
2. Hợp đồng chỉ dùng `next_cursor=null` để kết thúc. P-SHORT vẫn phải lấy trang sau khi cursor còn giá trị, nếu không sẽ bỏ mất sản phẩm dù trang đầu ngắn.
3. Không. Hai nhánh có thể cùng sai cursor hoặc cùng ép kiểu trái chính sách. Mỗi nhánh phải tự khớp dữ liệu, lỗi và nhật ký kỳ vọng tĩnh viết từ hợp đồng.
4. T-POOL chỉ xác minh SDK chuyển tín hiệu `PoolTimeout` giả thành lỗi miền đúng. Không có kết nối thật, nên chưa có bằng chứng về giới hạn hoặc tranh chấp pool thật.
5. Việc sắp xếp bỏ qua thứ tự trả sản phẩm; nếu chuyển sang tập hợp còn mất cả số lần xuất hiện. Cần đối chiếu trực tiếp danh sách theo thứ tự và chuỗi query đã định nghĩa.
6. Chưa. Việc tạo coroutine không đồng nghĩa bước đóng đã hoàn tất; `async_close_awaited` phải chỉ được ghi sau khi đóng giả hoàn tất, trước cleanup dự phòng của fixture.

</details>

## Checklist nghiệm thu

- [ ] Mọi ca chỉ dùng thông điệp cố định, fake transport trong bộ nhớ; không có server nghe cổng, mạng dự phòng hay lệnh thực thi.
- [ ] Kỳ vọng dữ liệu, query và lỗi được viết từ hợp đồng, không tạo bằng parser hoặc thuật toán phân trang của SDK.
- [ ] Mỗi cặp ca–chế độ có trạng thái fixture và đối tượng response vòng đời riêng.
- [ ] P-ONE chỉ có một tương tác; P-ALL có đúng hai và giữ nguyên danh sách sản phẩm theo thứ tự.
- [ ] P-SHORT tiếp tục khi cursor còn giá trị; P-STOP không tải trước và không giữ response giả mở.
- [ ] Dữ liệu sai sinh lỗi schema có vị trí ổn định; trang rỗng hợp lệ không bị đánh đồng với thiếu field.
- [ ] Ca lỗi trang hai ghi rõ prefix đã giao và không trả phần tử chưa được xác thực của trang lỗi.
- [ ] Ca `429` xử lý status trước schema, giữ gợi ý `Retry-After` và không tự ngủ, retry hay tải trang kế.
- [ ] Các ca timeout tách việc ghi nhận bốn cấu hình với ánh xạ tín hiệu giả, không tuyên bố đo thời gian hoặc pool thật.
- [ ] Mọi đường thoát kiểm tra đóng response và transport sở hữu trước cleanup; client mượn do bên sở hữu thu hồi.
- [ ] Nhánh async chứng minh bước đóng hoàn tất; thao tác sau đóng không chạm transport và đóng lặp không giải phóng lần hai.
- [ ] Hồ sơ phân biệt lỗi kịch bản fixture với lỗi miền dự kiến, ghi rõ giới hạn bằng chứng và không trình bày kỳ vọng như kết quả đã chạy.

## Kết luận

Thiết kế contract test bắt đầu từ lời hứa của SDK, không từ cấu trúc mã triển khai. Một máy chủ mẫu trong bộ nhớ có dữ liệu cố định và biên transport rõ ràng đủ để đặc tả cách hai client phân trang, báo lỗi schema, dừng khi bị giới hạn, ánh xạ timeout và chuyển tiếp việc đóng tài nguyên.

Điểm quyết định là kỳ vọng độc lập, hai nhánh được quan sát riêng, và báo cáo không nói quá điều fixture chứng minh. Bài này hoàn thành ở mức thiết kế với dữ liệu và giả mã; không có test, máy chủ hoặc yêu cầu mạng thực tế nào được thực thi.

## Tài liệu tham khảo

- [HTTPX — Transports](https://www.python-httpx.org/advanced/transports/): tra biên tiêm transport, `MockTransport` và hai giao diện transport đồng bộ/bất đồng bộ; bài chỉ dùng chúng làm cơ sở thiết kế fixture.
- [HTTPX — Timeouts](https://www.python-httpx.org/advanced/timeouts/): tra bốn loại timeout và phân biệt timeout từng thao tác I/O với thời hạn tổng của nghiệp vụ.
- [HTTPX — Async Support](https://www.python-httpx.org/async/): tra cách quản lý phạm vi async, `aclose` và trách nhiệm đóng response.
- [RFC 6585 — 429 Too Many Requests, mục 4](https://www.rfc-editor.org/rfc/rfc6585#section-4): tra ý nghĩa `429` và việc phản hồi có thể kèm `Retry-After`.
- [RFC 9110 — Retry-After, mục 10.2.3](https://www.rfc-editor.org/rfc/rfc9110#section-10.2.3): tra hai dạng thời gian gợi ý là số giây và HTTP-date để lập kỳ vọng tĩnh.
- [pytest — Safe teardowns](https://docs.pytest.org/en/stable/how-to/fixtures.html#safe-teardowns): tra giới hạn của teardown dùng `yield`, phục vụ phân biệt assertion vòng đời SDK với cleanup dự phòng khi thiết kế.
