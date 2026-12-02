# Đọc nhiều đường dẫn và xử lý kết quả không tồn tại với Redis JSON

## 1. Mục tiêu bài học

Trong nhiều ứng dụng Java, một đối tượng nghiệp vụ được lưu thành tài liệu JSON: hồ sơ người dùng, giỏ hàng, thông tin sản phẩm, cấu hình, trạng thái đơn hàng hoặc kết quả cache từ dịch vụ khác. Ứng dụng có thể chỉ cần một vài thuộc tính thay vì lấy toàn bộ tài liệu. Vấn đề là **thuộc tính đó có thể không tồn tại**, đã được đặt thành JSON `null`, hoặc đang có một mảng rỗng.

Với khả năng **Redis JSON** (RedisJSON trên những bản triển khai Redis có module JSON, hoặc tính năng JSON trên bản Redis hỗ trợ), lệnh `JSON.GET` đọc một hay nhiều **đường dẫn JSONPath** từ cùng một key. Nếu yêu cầu nhiều đường dẫn trong một lệnh, kết quả được tổ chức để client nhận diện từng đường dẫn và các giá trị khớp với nó.

Sau bài học, bạn có thể:

1. Phân biệt JSON được lưu **như một Redis String thông thường** với **key kiểu JSON** được quản lý bằng các lệnh `JSON.*`.
2. Dùng `JSON.GET key path1 path2 ...` để đọc nhiều đường dẫn trong **cùng một tài liệu**.
3. Giải thích cấu trúc kết quả của JSONPath: danh sách các giá trị khớp, kể cả khi một biểu thức khớp nhiều phần tử.
4. Phân biệt **Redis key vắng mặt**, **JSONPath không khớp**, **JSON `null`**, **mảng JSON rỗng** và **giá trị số 0 hoặc chuỗi rỗng**.
5. Viết logic Java xử lý kết quả an toàn, không bỏ dữ liệu do ép kiểu nhầm hoặc coi dữ liệu thiếu là `null`.
6. Nhận diện giới hạn về tính nguyên tử, cập nhật đồng thời, truy vấn theo cấu trúc sâu và hiệu năng.

> **Lưu ý về môi trường:** `JSON.GET` và `JSON.SET` không có nghĩa Redis tự hiểu JSON chứa trong một key `string` được ghi bằng `SET`. Muốn chạy các ví dụ, máy chủ phải hỗ trợ nhóm lệnh Redis JSON. Trong ứng dụng thật, hãy xác nhận phiên bản Redis, tính năng đã kích hoạt, quyền ACL và khả năng tương thích của Java client.

## 2. Mô hình dữ liệu: một key JSON, nhiều đường dẫn

Giả sử hệ thống bán hàng lưu hồ sơ khách hàng cùng địa chỉ và lịch sử đơn hàng:

```json
{
  "id": "u42",
  "name": "An",
  "active": true,
  "profile": {
    "email": null,
    "city": "Đà Nẵng"
  },
  "tags": [],
  "orders": [
    {"id": "o101", "totalVnd": 120000},
    {"id": "o102", "totalVnd": 250000}
  ]
}
```

Các trường nằm trong **một tài liệu**. Một vài đường dẫn có thể được hỏi:

| Đường dẫn JSONPath | Mục tiêu | Kết quả khớp về mặt nội dung |
| --- | --- | --- |
| `$.id` | Đọc mã khách hàng | `"u42"` |
| `$.name` | Đọc tên | `"An"` |
| `$.active` | Đọc boolean | `true` |
| `$.profile.email` | Đọc email có giá trị JSON null | `null` |
| `$.profile.phone` | Đọc thuộc tính chưa có | **Không có giá trị nào khớp** |
| `$.tags` | Đọc chính mảng tags | Mảng JSON rỗng `[]` |
| `$.orders[*].totalVnd` | Đọc tổng tiền của từng đơn | `120000` và `250000` |

Biểu thức bắt đầu bằng `$` sử dụng **cú pháp JSONPath hiện đại**, với `$` là gốc tài liệu, dấu chấm để truy cập thuộc tính và `[*]` để chọn mọi phần tử mảng. Đây là cú pháp chính của các ví dụ trong bài nhằm giữ **hình dạng phản hồi nhất quán**.

### 2.1. Redis JSON và JSON dưới dạng String khác nhau

Hai cách lưu sau không tương đương:

```redis
SET demo:json:text "{\"id\":\"u42\",\"name\":\"An\"}"
JSON.SET demo:json:doc $ '{"id":"u42","name":"An"}'
```

- `SET` tạo key Redis loại `string`, chứa văn bản JSON đã tuần tự hóa. Lệnh `GET` trả về toàn bộ văn bản, Redis không tự cung cấp thao tác truy cập theo field.
- `JSON.SET` tạo hoặc sửa **tài liệu JSON** tại đường dẫn, để các lệnh `JSON.GET` và các lệnh JSON khác hiểu cấu trúc.
- `JSON.GET demo:json:text $.name` không phải cách hợp lệ để truy vấn JSON trong key Redis `string` thường; cần chọn mô hình dữ liệu/kiểu key ngay từ đầu.

Không dùng cùng một tên key cho hai kiểu dữ liệu này trong các service khác nhau. Một key sai loại sẽ gây lỗi kiểu dữ liệu thay vì một kết quả “đường dẫn rỗng”.

## 3. Chuẩn bị dữ liệu nhất quán trên Redis CLI

Trong môi trường thực hành hỗ trợ Redis JSON, sử dụng prefix `demo:json:lab:` để không đụng dữ liệu khác.

```redis
DEL demo:json:lab:customer
JSON.SET demo:json:lab:customer $ '{"id":"u42","name":"An","active":true,"profile":{"email":null,"city":"Da Nang"},"tags":[],"orders":[{"id":"o101","totalVnd":120000},{"id":"o102","totalVnd":250000}]}'
JSON.TYPE demo:json:lab:customer $
JSON.GET demo:json:lab:customer $
```

Sau `JSON.SET` thành công, tài liệu có key `demo:json:lab:customer`. `JSON.TYPE ... $` cho biết node gốc là một object. `JSON.GET ... $` trả về **văn bản JSON** mô tả mảng các giá trị khớp với JSONPath `$`; với một tài liệu gốc là object, mảng này có **một object** bên trong.

Ví dụ nội dung logic của phản hồi `JSON.GET ... $`:

```json
[
  {
    "id": "u42",
    "name": "An",
    "active": true,
    "profile": {"email": null, "city": "Da Nang"},
    "tags": [],
    "orders": [
      {"id": "o101", "totalVnd": 120000},
      {"id": "o102", "totalVnd": 250000}
    ]
  }
]
```

Đây là phần **JSON bên trong giá trị trả về** của `JSON.GET`, không phải nhiều phản hồi Redis độc lập. Khi dùng Redis CLI, chuỗi JSON có thể xuất hiện thêm ký tự escape do cách CLI hiển thị bulk string; một chương trình nên parse JSON ở tầng client.

## 4. JSON.GET: cú pháp một và nhiều đường dẫn

### 4.1. Cú pháp

```redis
JSON.GET key [INDENT indent] [NEWLINE newline] [SPACE space] [path [path ...]]
```

Trong đó:

- `key`: Redis key có kiểu tài liệu JSON.
- `path`: đường dẫn dùng để chọn node trong tài liệu. Một lệnh có thể nhận **nhiều path**.
- `INDENT`, `NEWLINE`, `SPACE`: tùy chọn định dạng văn bản kết quả, không thay đổi dữ liệu trong Redis.
- Không cung cấp path nghĩa là đọc toàn bộ tài liệu, nhưng **hình dạng phản hồi** có thể khác so với đường dẫn JSONPath bắt đầu bằng `$`.

### 4.2. Đọc một JSONPath

```redis
JSON.GET demo:json:lab:customer $.name
```

Với JSONPath hiện đại, phần JSON trả về là:

```json
["An"]
```

Vì JSONPath có thể khớp **nhiều node**, Redis trả một mảng giá trị khớp, kể cả khi chỉ có một node. Đừng tự coi phản hồi là chuỗi `"An"` ngay lập tức; cần parse mảng rồi lấy phần tử nếu đáp ứng schema.

### 4.3. Đọc nhiều đường dẫn cùng một key

```redis
JSON.GET demo:json:lab:customer $.id $.name $.active
```

Phần JSON của kết quả có dạng một object ánh xạ **tên đường dẫn → mảng kết quả**:

```json
{
  "$.id": ["u42"],
  "$.name": ["An"],
  "$.active": [true]
}
```

**Hình dạng phản hồi quan trọng:**

1. Đây vẫn là **một** phản hồi Redis của `JSON.GET`, chứa một JSON text.
2. Mỗi khóa trong object phản hồi là **biểu thức path đã yêu cầu**, không phải tên field được chuẩn hóa.
3. Giá trị tại mỗi khóa là **mảng các node khớp** với JSONPath đó.
4. Không nên xây dựng ứng dụng phụ thuộc vào thứ tự các thuộc tính trong object JSON phản hồi.

Vì biểu thức JSONPath chứa những ký tự như `$`, `.`, `[*]`, client Java phải truy cập khóa đúng theo **chuỗi path đầy đủ**, không tự đổi `$.name` thành `name` khi parse kết quả.

### 4.4. Đọc mảng và phần tử được chọn bằng wildcard

```redis
JSON.GET demo:json:lab:customer $.orders $.orders[*].id $.orders[*].totalVnd
```

Phần JSON trả về có thể biểu diễn như:

```json
{
  "$.orders": [
    [
      {"id": "o101", "totalVnd": 120000},
      {"id": "o102", "totalVnd": 250000}
    ]
  ],
  "$.orders[*].id": ["o101", "o102"],
  "$.orders[*].totalVnd": [120000, 250000]
}
```

Đây là khác biệt rất quan trọng:

- `$.orders` khớp **một node là array**, nên mảng kết quả bên ngoài có **một phần tử**, và phần tử đó lại là một mảng: `[[...]]`.
- `$.orders[*].id` khớp **hai node chuỗi**, nên kết quả là `["o101","o102"]`.
- `$.orders[*].totalVnd` khớp **hai node số**, nên kết quả là `[120000,250000]`.

Không tự động “flatten” tất cả mảng lồng nhau. Việc làm phẳng có thể làm mất khác biệt giữa một node mảng và nhiều node đơn.

## 5. Bốn tình huống dễ nhầm: key thiếu, path thiếu, JSON null và mảng rỗng

Đây là phần quan trọng nhất khi xử lý kết quả không tồn tại.

### 5.1. Trường hợp A — Key Redis hoàn toàn không tồn tại

```redis
DEL demo:json:lab:not-exist
JSON.GET demo:json:lab:not-exist $.name $.profile.email
```

Nếu key không tồn tại, Redis trả **nil/null ở cấp phản hồi Redis**. Đây là trạng thái **không có tài liệu**, không phải văn bản JSON chứa một object có hai mảng rỗng.

Trong Java, tùy client, phản hồi có thể được biểu diễn bằng `null`. Phải kiểm tra **reply null trước khi parse JSON**.

### 5.2. Trường hợp B — Key có nhưng đường dẫn không khớp

```redis
JSON.GET demo:json:lab:customer $.profile.phone
```

Phần JSON trả về:

```json
[]
```

Với JSONPath bắt đầu bằng `$`, kết quả là **mảng rỗng** khi không có node nào khớp. Điều này biểu thị “truy vấn trả 0 node”, chứ không tự nói rằng nguyên nhân chỉ là field không tồn tại; đường dẫn cũng có thể không khớp vì cấu trúc tài liệu khác dự kiến.

Ví dụ một wildcard không khớp phần tử nào cũng có thể cho cùng kết quả:

```redis
JSON.GET demo:json:lab:customer $.orders[*].missingField
```

Nếu mọi object trong `orders` đều không có `missingField`, kết quả không có node khớp.

### 5.3. Trường hợp C — Path tồn tại và giá trị đúng là JSON null

```redis
JSON.GET demo:json:lab:customer $.profile.email
```

Phần JSON trả về:

```json
[null]
```

`[null]` **khác** `[]`:

- `[null]`: có **một node khớp**, giá trị của node đó là JSON `null`.
- `[]`: **không có node khớp**.

Nếu business logic quy định “email bị xóa” khác “chưa từng cung cấp email”, việc ép cả hai về Java `null` ngay từ đầu sẽ làm mất thông tin.

### 5.4. Trường hợp D — Path tồn tại và giá trị là mảng JSON rỗng

```redis
JSON.GET demo:json:lab:customer $.tags
```

Phần JSON trả về:

```json
[[]]
```

`[[]]` có **một node khớp là array rỗng**. Không được nhầm với `[]` nghĩa là không khớp node nào.

### 5.5. So sánh trực quan

| Trạng thái | Ví dụ lệnh | Phần kết quả cần diễn giải |
| --- | --- | --- |
| Key không tồn tại | `JSON.GET missing $.x` | Nil ở **cấp Redis** |
| Có key, path không khớp | `JSON.GET customer $.profile.phone` | JSON text biểu diễn `[]` |
| Có key, node có giá trị null | `JSON.GET customer $.profile.email` | JSON text biểu diễn `[null]` |
| Có key, node có mảng rỗng | `JSON.GET customer $.tags` | JSON text biểu diễn `[[]]` |
| Có key, node chứa boolean false | `JSON.GET customer $.active` nếu giá trị false | JSON text biểu diễn `[false]` |
| Có key, node chứa số 0 | `JSON.GET customer $.counter` nếu giá trị 0 | JSON text biểu diễn `[0]` |
| Có key, node chứa chuỗi rỗng | `JSON.GET customer $.name` nếu giá trị rỗng | JSON text biểu diễn `[""]` |

**Nguyên tắc:** ba tầng phải được phân biệt: **Redis reply**, **JSON text bên trong reply**, và **node được chọn bởi JSONPath**. Redis nil không phải JSON `null`; JSON `null` không phải “không có node”.

## 6. Một lệnh nhiều đường dẫn khi một số thuộc tính thiếu

`JSON.GET` đặc biệt hữu ích khi giao diện cần lấy nhiều field, trong đó có field tùy chọn.

```redis
JSON.GET demo:json:lab:customer $.id $.name $.profile.email $.profile.phone $.tags
```

Với dữ liệu đã khởi tạo, phần JSON phản hồi:

```json
{
  "$.id": ["u42"],
  "$.name": ["An"],
  "$.profile.email": [null],
  "$.profile.phone": [],
  "$.tags": [[]]
}
```

Cách diễn giải đúng:

1. `$.id` có một giá trị chuỗi.
2. `$.name` có một giá trị chuỗi.
3. `$.profile.email` **khớp node null**; không phải path thiếu.
4. `$.profile.phone` không khớp node nào; đó là thuộc tính tùy chọn đang vắng mặt trong tài liệu mẫu.
5. `$.tags` khớp một array có độ dài bằng 0.

### 6.1. Cách xử lý theo schema

Một API hồ sơ có thể áp dụng quy ước:

| Trường | Chính sách khi không khớp | Khi JSON null | Khi đúng kiểu |
| --- | --- | --- | --- |
| `id` (bắt buộc) | Báo dữ liệu không hợp lệ / cache miss | Báo dữ liệu không hợp lệ | Trả chuỗi ID |
| `name` (bắt buộc) | Không tự thay bằng chuỗi rỗng | Xử lý theo schema | Trả chuỗi |
| `profile.email` (tùy chọn) | Trạng thái *absent* | Trạng thái *explicit-null* | Trả email sau kiểm tra |
| `profile.phone` (tùy chọn) | Không có số điện thoại | Có node nhưng giá trị null | Trả số sau kiểm tra |
| `tags` | Quy định mặc định hoặc cảnh báo thiếu cấu trúc | Không tự coi null là mảng | Trả mảng, kể cả mảng rỗng |

Tránh viết quy tắc tổng quát “không có gì thì thay bằng `[]`” cho mọi field; làm vậy có thể che khuất lỗi schema quan trọng.

### 6.2. Đọc nhiều path có đảm bảo nhất quán không?

Một lời gọi `JSON.GET key path1 path2 ...` là **một lệnh Redis**, nên các đường dẫn được đọc ở trạng thái tài liệu tại lúc lệnh được thực thi, không có lệnh ghi khác xen giữa từng path bên trong cùng lệnh đó.

Nếu client gọi:

```redis
JSON.GET demo:json:lab:customer $.name
JSON.GET demo:json:lab:customer $.profile.email
```

thì một client khác có thể sửa tài liệu giữa hai lần đọc. Khi nhiều field phải tương ứng **cùng một phiên bản của cùng tài liệu**, đọc trong một lệnh nhiều path thường dễ kiểm soát hơn.

Giới hạn: điều này không tạo snapshot xuyên **nhiều Redis key**, nhiều database hay các hệ thống ngoài Redis.

## 7. Cú pháp JSONPath hiện đại và đường dẫn kiểu legacy

Redis JSON hỗ trợ đường dẫn bắt đầu bằng `$` theo JSONPath hiện đại, đồng thời còn có **cú pháp đường dẫn legacy** ở nhiều phiên bản/triển khai, ví dụ `.profile.email`.

Đối với `JSON.GET`, **hình dạng phản hồi phụ thuộc cách viết đường dẫn**:

- JSONPath hiện đại bắt đầu bằng `$` được thiết kế để có thể khớp nhiều node, vì vậy kết quả được mô tả qua **mảng các giá trị khớp**.
- Đường dẫn legacy có lịch sử trả một node đơn và có các khác biệt về hình dạng khi không khớp, nhất là ở biến thể không sử dụng JSONPath hiện đại.
- Khi **trộn legacy path và JSONPath trong một lời gọi**, phản hồi có thể phức tạp hơn và phụ thuộc ngữ nghĩa triển khai. Không nên trộn khi mới thiết kế parser.

**Khuyến nghị của bài:** chuẩn hóa mọi lệnh minh họa và API mới theo đường dẫn bắt đầu bằng `$`, đồng thời kiểm thử cụ thể với phiên bản Redis JSON đang chạy. Điều này giúp phân biệt rõ `[]`, `[null]`, `[[]]` và kết quả nhiều node.

### 7.1. Wildcard có thể trả nhiều giá trị hoặc không giá trị nào

```redis
JSON.GET demo:json:lab:customer $.orders[*].id
JSON.GET demo:json:lab:customer $.orders[*].discountCode
```

Lệnh đầu có thể trả:

```json
["o101", "o102"]
```

Lệnh sau trả:

```json
[]
```

Một truy vấn wildcard không khớp **không có nghĩa** mảng `orders` hoàn toàn rỗng. Nó có thể có phần tử nhưng các phần tử đó thiếu thuộc tính được hỏi. Để phân biệt các tình huống, cần đọc thêm path phù hợp hoặc dựa trên schema ứng dụng.

### 7.2. Nhiều path có thể có số lượng kết quả khác nhau

```redis
JSON.GET demo:json:lab:customer $.orders[*].id $.orders[*].totalVnd $.orders[*].discountCode
```

Với dữ liệu mẫu:

```json
{
  "$.orders[*].id": ["o101", "o102"],
  "$.orders[*].totalVnd": [120000, 250000],
  "$.orders[*].discountCode": []
}
```

Không giả định các mảng kết quả của những JSONPath khác nhau **luôn có cùng độ dài**. Nếu path chọn cấu trúc không đồng nhất, một số phần tử có thể không khớp. Việc ghép các mảng kết quả chỉ theo vị trí để dựng DTO có thể sai.

Nếu muốn đọc nhiều thuộc tính **của cùng một đơn hàng**, có thể chọn nguyên object như `$.orders[*]` rồi parse từng object, thay vì lấy từng thuộc tính riêng lẻ và tự “zip” các mảng.

## 8. So sánh JSON.GET nhiều path và JSON.MGET nhiều key

Hai lệnh có tên gần giống nhưng khác hướng truy vấn:

| Lệnh | Nhu cầu | Phạm vi |
| --- | --- | --- |
| `JSON.GET key path1 path2 ...` | Đọc **nhiều path trong cùng một tài liệu** | Một Redis key JSON |
| `JSON.MGET key1 key2 ... path` | Đọc **cùng một path** trên nhiều tài liệu JSON | Nhiều Redis key |

Ví dụ tạo hai tài liệu:

```redis
JSON.SET demo:json:lab:product:p101 $ '{"id":"p101","priceVnd":100000}'
JSON.SET demo:json:lab:product:p102 $ '{"id":"p102","priceVnd":200000}'
```

Đọc nhiều trường trên một sản phẩm:

```redis
JSON.GET demo:json:lab:product:p101 $.id $.priceVnd
```

Đọc cùng trường `priceVnd` trên hai sản phẩm:

```redis
JSON.MGET demo:json:lab:product:p101 demo:json:lab:product:p102 $.priceVnd
```

`JSON.MGET` trả một kết quả **ứng với mỗi key theo thứ tự key yêu cầu**. Với JSONPath, mỗi kết quả cho key tồn tại biểu diễn danh sách node khớp; key thiếu được biểu diễn bằng nil/null tương ứng ở vị trí đó theo phản hồi client.

Không nhầm **nhiều path trên một key** với **một path trên nhiều key**. Trong Redis Cluster, các lệnh đa key còn chịu ràng buộc hash slot tùy lệnh/triển khai; khi cần đọc nhiều key qua cluster, phải xem xét các quy tắc slot hoặc điều phối lệnh ở phía client. `JSON.GET` chỉ truy cập một key nên không mang vấn đề slot của thao tác đa key.

## 9. Xử lý lỗi và tình huống key không tồn tại

### 9.1. Phân biệt kết quả hợp lệ và lỗi Redis

| Trường hợp | Loại phản hồi | Cách xử lý |
| --- | --- | --- |
| Key không tồn tại | Nil ở cấp Redis | Trả not found/cache miss theo nghiệp vụ |
| Key JSON có nhưng path không khớp | JSON text chứa `[]` hoặc mảng rỗng trong object nhiều path | Đánh dấu *missing path* |
| Node hiện diện với JSON null | JSON text chứa `[null]` | Đánh dấu *explicit null* |
| Node hiện diện với giá trị sai kiểu | JSON text có node kiểu khác dự kiến | Kiểm tra schema, tránh ép kiểu im lặng |
| Key là Redis String thường hoặc kiểu khác JSON | Lỗi sai kiểu dữ liệu | Kiểm tra nguồn ghi/key namespace, không coi là cache miss |
| Client mất kết nối/timeout | Lỗi giao tiếp | Retry/backoff theo chính sách, không suy rằng path không có |
| Redis server không hỗ trợ `JSON.GET` | Lỗi unknown command | Kiểm tra phiên bản và tính năng JSON |
| Biểu thức JSONPath sai cú pháp | Lỗi path/query phù hợp | Kiểm tra và giới hạn biểu thức đầu vào |

Một request truy vấn thất bại vì Redis lỗi **không tương đương** với một truy vấn thành công có danh sách rỗng. Nếu hệ thống tự đổi mọi exception thành `[]`, dashboard có thể hiển thị như không có dữ liệu trong khi Redis thực tế đang lỗi.

### 9.2. Có nên gọi EXISTS trước JSON.GET?

`EXISTS key` giúp quan sát key đang có tồn tại tại thời điểm nó được gọi:

```redis
EXISTS demo:json:lab:customer
JSON.GET demo:json:lab:customer $.name
```

Nhưng đây là **hai lệnh khác nhau**. Key có thể bị xóa hoặc hết hạn giữa `EXISTS` và `JSON.GET`. Khi chỉ cần đọc, thường nên gọi `JSON.GET` trước và phân biệt nil ở cấp Redis với JSON text của key tồn tại; tránh một round-trip không cần thiết.

Nếu yêu cầu là **đọc và cập nhật có điều kiện**, phải xem xét transaction hoặc script phù hợp với công cụ Redis JSON/phiên bản máy chủ, chứ không dùng `EXISTS`/`JSON.GET` riêng như một khóa nguyên tử.

### 9.3. JSON null và giá trị mặc định

Việc chọn giá trị mặc định phải là **chính sách của schema ứng dụng**:

- `$.profile.phone` không khớp: có thể biểu thị người dùng chưa khai báo số.
- `$.profile.email` khớp `null`: có thể biểu thị trường tồn tại nhưng chưa có giá trị.
- `$.active` khớp `false`: đây là **giá trị hợp lệ**, không được coi là “thiếu”.
- `$.counter` khớp `0`: cũng là giá trị hợp lệ, không phải falsy để bỏ qua.

Trong Java/JavaScript, tránh các logic dựa đơn thuần vào truthiness hoặc `Optional.ofNullable` nếu bạn cần phân biệt missing với JSON null.

## 10. Java: đọc nhiều JSONPath bằng Spring Data Redis và Jackson

Ví dụ dùng **Spring Data Redis** để gửi lệnh JSON trực tiếp và **Jackson** để parse JSON text. Giả định dự án đã có `StringRedisTemplate` và `ObjectMapper`, máy chủ hỗ trợ JSON.GET, đồng thời quyền Redis cho phép đọc key.

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisJsonMultiPathReader {
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;

    public RedisJsonMultiPathReader(
            StringRedisTemplate redis, ObjectMapper mapper) {
        this.redis = Objects.requireNonNull(redis);
        this.mapper = Objects.requireNonNull(mapper);
    }

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public JsonNode read(String key) throws Exception {
        Object reply = redis.execute((RedisCallback<Object>) connection ->
            connection.execute(
                "JSON.GET",
                utf8(key),
                utf8("$.id"),
                utf8("$.name"),
                utf8("$.profile.email"),
                utf8("$.profile.phone"),
                utf8("$.tags")
            )
        );

        // Nil Redis: ca tai lieu khong ton tai.
        if (reply == null) {
            return null;
        }

        // Tuy driver, bulk string co the duoc tra ve duoi dang byte[].
        final String jsonText;
        if (reply instanceof byte[]) {
            jsonText = new String((byte[]) reply, StandardCharsets.UTF_8);
        } else if (reply instanceof String) {
            jsonText = (String) reply;
        } else {
            throw new IllegalStateException(
                "Unexpected JSON.GET reply type: " + reply.getClass()
            );
        }
        return mapper.readTree(jsonText);
    }
}
```

Đoạn mã này minh họa cách gửi **một `JSON.GET` với nhiều path**. API raw command và dạng trả về cụ thể phải được kiểm tra bằng test tích hợp với phiên bản Spring Data Redis/Lettuce/Jedis đang dùng; thư viện có thể cung cấp API JSON chuyên dụng thuận tiện hơn.

### 10.1. Diễn giải missing, null, empty array

Sau khi có `JsonNode` của kết quả nhiều path, ứng dụng có thể xử lý:

```java
JsonNode result = reader.read("demo:json:lab:customer");

if (result == null) {
    System.out.println("Redis key does not exist");
} else {
    JsonNode phoneMatches = result.path("$.profile.phone");
    JsonNode emailMatches = result.path("$.profile.email");
    JsonNode tagsMatches = result.path("$.tags");

    // Node ket qua cua path phai la mang.
    if (!phoneMatches.isArray() || !emailMatches.isArray()
            || !tagsMatches.isArray()) {
        throw new IllegalStateException("Unexpected JSON.GET result shape");
    }

    boolean phoneMissing = phoneMatches.size() == 0;
    boolean emailExplicitNull =
        emailMatches.size() == 1 && emailMatches.get(0).isNull();
    boolean tagsIsEmptyArray =
        tagsMatches.size() == 1
        && tagsMatches.get(0).isArray()
        && tagsMatches.get(0).size() == 0;

    System.out.println("phone missing = " + phoneMissing);
    System.out.println("email explicit null = " + emailExplicitNull);
    System.out.println("tags empty array = " + tagsIsEmptyArray);
}
```

Với dữ liệu mẫu, ba biến boolean ở trên đều là `true`. Đây là **ba tình trạng khác nhau**, không thể thay bằng một phép so sánh duy nhất với `null`.

### 10.2. Tạo kiểu kết quả rõ ràng ở ứng dụng

Một domain model có thể phân biệt:

```java
public enum JsonFieldState {
    MISSING,
    EXPLICIT_NULL,
    PRESENT_VALUE
}

public static JsonFieldState classify(JsonNode matches) {
    if (matches == null || !matches.isArray()) {
        throw new IllegalArgumentException("Expected JSONPath match array");
    }
    if (matches.isEmpty()) {
        return JsonFieldState.MISSING;
    }
    if (matches.size() == 1 && matches.get(0).isNull()) {
        return JsonFieldState.EXPLICIT_NULL;
    }
    return JsonFieldState.PRESENT_VALUE;
}
```

**Giới hạn của helper:** với một JSONPath wildcard trả **nhiều** giá trị, trong đó có cả `null` và giá trị khác, không thể phân loại toàn bộ path chỉ bằng một trạng thái ba giá trị mà không mất thông tin. Khi path có thể khớp nhiều node, ứng dụng nên giữ **danh sách kết quả** và kiểm tra từng node.

### 10.3. Parse object trả về dựa trên tên path

Không viết code kiểu:

```java
// Sai: ket qua nhieu path khong phai List<String> theo thu tu truyen path.
// List<String> fields = (List<String>) rawReply;
```

Thay vào đó, parse JSON object và gọi `result.path("$.id")`, `result.path("$.name")`. Nếu thư viện Redis trả sẵn một dạng Map, vẫn cần đối chiếu **JSONPath array shape** và không giả định mọi path chỉ có một match.

## 11. Xử lý nhiều path mà không làm sai DTO

### 11.1. Không ghép mảng nhiều path bằng vị trí khi cấu trúc không đều

Giả sử một tài liệu có:

```json
{
  "orders": [
    {"id": "o1", "discountCode": "SUMMER"},
    {"id": "o2"},
    {"id": "o3", "discountCode": "VIP"}
  ]
}
```

Nếu đọc:

```redis
JSON.GET demo:json:lab:variable-orders $.orders[*].id $.orders[*].discountCode
```

phản hồi JSONPath có thể chứa:

```json
{
  "$.orders[*].id": ["o1", "o2", "o3"],
  "$.orders[*].discountCode": ["SUMMER", "VIP"]
}
```

Hai mảng có **độ dài khác nhau**. Nếu client ghép phần tử ở cùng chỉ số, có thể gán nhầm `VIP` cho `o2` dù nó thuộc `o3`.

Giải pháp: nếu cần giữ liên hệ field trong từng phần tử, đọc **cả object**:

```redis
JSON.GET demo:json:lab:variable-orders $.orders[*]
```

Khi đó client duyệt từng object, xác định thuộc tính nào không có, thuộc tính nào null và thuộc tính nào có giá trị mà không mất mối quan hệ với `id`.

### 11.2. Tạo dữ liệu thử cho bài tập trên

```redis
JSON.SET demo:json:lab:variable-orders $ '{"orders":[{"id":"o1","discountCode":"SUMMER"},{"id":"o2"},{"id":"o3","discountCode":"VIP"}]}'
JSON.GET demo:json:lab:variable-orders $.orders[*]
```

Client có thể parse một mảng gồm ba object. Đây thường là mô hình an toàn hơn khi API cần trả danh sách DTO theo từng đơn hàng.

### 11.3. Mọi số không nhất thiết là số nguyên Java int

Redis JSON có thể chứa số nguyên lớn, số thực và các giá trị cần độ chính xác cao. Jackson có khả năng đọc các kiểu số khác nhau. Không tự động gọi `asInt()` cho mọi node vì có thể mất phần nguyên lớn hoặc sai kiểu với số thực.

Với tiền tệ, nên xác định đơn vị và quy tắc biểu diễn/độ chính xác từ schema: ví dụ `priceVnd` lưu số nguyên đồng Việt Nam hoặc số nguyên đơn vị nhỏ nhất. Redis JSON chỉ lưu dữ liệu; nó không thay thế kiểm soát giao dịch kế toán.

## 12. Hiệu năng và tính nhất quán khi đọc nhiều path

### 12.1. Một lệnh có thể giảm số round-trip

Nếu cần năm thuộc tính của **cùng một key**, một lời gọi:

```redis
JSON.GET demo:json:lab:customer $.id $.name $.active $.profile.city $.tags
```

giảm số lượt trao đổi mạng so với năm lời gọi độc lập. Nhưng không đồng nghĩa thao tác luôn nhanh gấp năm lần. Redis vẫn phải đánh giá các biểu thức path, duyệt cấu trúc phù hợp và serialize kết quả.

Khi hiệu năng quan trọng, cần đo dựa trên kích thước tài liệu, số lượng path, độ sâu path và số node khớp. Các wildcard có thể trả hàng nghìn node; một phản hồi lớn cũng gây tốn băng thông và RAM phía client.

### 12.2. Chỉ đọc một số field có thể phù hợp hơn GET toàn tài liệu

Đối với object JSON lớn, đọc một vài path thay vì toàn bộ tài liệu có thể giảm dữ liệu truyền. Tuy nhiên, nếu API cuối cùng cần cả một object hoàn chỉnh, việc hỏi hàng trăm path riêng có thể phức tạp và tốn chi phí hơn đọc nguyên object theo một path phù hợp.

**Thiết kế theo cách sử dụng thực tế:**

- API hồ sơ chỉ cần `id`, `name`, `active`: hỏi các path đó.
- API chi tiết đơn hàng cần object `orders[*]`: lấy các object để giữ mối quan hệ thuộc tính.
- API phân tích cần tìm kiếm/lọc trên rất nhiều tài liệu: cân nhắc công cụ index/search phù hợp thay vì lặp nhiều `JSON.GET` thủ công qua toàn bộ key.

### 12.3. TTL áp dụng cho key JSON

Nếu key JSON có TTL:

```redis
EXPIRE demo:json:lab:customer 300
JSON.GET demo:json:lab:customer $.name $.profile.email
TTL demo:json:lab:customer
```

`JSON.GET` là thao tác đọc và không tự gia hạn TTL. Khi key đã hết hạn trước lúc truy vấn, `JSON.GET` có thể trả nil ở cấp Redis, dù đường dẫn từng tồn tại trong bản cache trước đó.

Hạn dùng của **toàn key** không đồng nghĩa từng thuộc tính con tự có một TTL riêng. Nếu các field cần hạn dùng khác nhau, cần thiết kế metadata hoặc cách tổ chức nhiều key phù hợp.

### 12.4. Đọc từ replica có thể trả dữ liệu cũ

Nếu ứng dụng đọc qua replica bất đồng bộ, một lần `JSON.GET` vẫn có thể nhận phiên bản JSON chưa được cập nhật từ primary. Một lời gọi nhiều path bảo đảm các path thuộc cùng lần đọc trên server được truy vấn, nhưng không biến dữ liệu replica thành mới nhất.

Nếu cần read-after-write consistency, hãy quyết định routing đọc tới primary hoặc cơ chế nhất quán phù hợp với yêu cầu nghiệp vụ.

## 13. Bảo mật, kiểm tra path và xử lý lỗi tích hợp

### 13.1. Không để người dùng tùy ý truy vấn path nhạy cảm

Một API “đọc nhiều path” có thể vô tình cho phép client yêu cầu cả trường nhạy cảm như token nội bộ, cờ quyền hoặc thông tin thanh toán. Không nhận trực tiếp danh sách JSONPath tùy ý từ phía người dùng rồi gửi nguyên tới Redis nếu ứng dụng chưa có cơ chế phân quyền.

Nên:

1. Định nghĩa **allowlist path** phù hợp với từng endpoint/role.
2. Kiểm tra quyền truy cập tài liệu theo tenant và định danh người dùng.
3. Giới hạn số path, độ phức tạp wildcard và kích thước phản hồi.
4. Không ghi toàn bộ JSON text nhạy cảm vào log lỗi.
5. Sử dụng Redis ACL, TLS và cấu hình truy cập phù hợp; không coi namespace là cơ chế phân quyền.

### 13.2. Xử lý lỗi theo loại

Ví dụ một service Java có thể định nghĩa các tình trạng:

| Tình trạng ứng dụng | Nguồn phát hiện | Phản ứng gợi ý |
| --- | --- | --- |
| `DOCUMENT_NOT_FOUND` | Redis trả nil cho key | Cache miss/not found hoặc nạp lại dữ liệu |
| `PATH_NOT_FOUND` | JSONPath khớp 0 node | Xem field có tùy chọn không |
| `EXPLICIT_NULL` | JSONPath khớp JSON null | Theo quy tắc schema |
| `SCHEMA_MISMATCH` | Node sai kiểu hoặc path bắt buộc không khớp | Cảnh báo dữ liệu, không tự ép kiểu |
| `REDIS_WRONGTYPE` | Key không phải Redis JSON | Điều tra nguồn ghi và quy ước key |
| `REDIS_UNAVAILABLE` | Timeout/mất kết nối | Retry có kiểm soát, fallback phù hợp |

Tách các tình trạng này giúp hệ thống quan sát không báo sai rằng “không có khách hàng” chỉ vì Redis đang lỗi.

## 14. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Ghi JSON bằng `SET` rồi gọi `JSON.GET` | Sai loại key; lệnh JSON không tự parse String | Dùng `JSON.SET` hoặc tự parse String từ `GET` |
| Nghĩ `JSON.GET key $.name` trả chuỗi `"An"` đơn lẻ | Parser sai shape | JSONPath hiện đại trả mảng kết quả |
| Nghĩ nhiều path trả nhiều phản hồi Redis | Đọc/giải mã sai | Một JSON text object ánh xạ path → mảng |
| Coi `[]` và `[null]` như nhau | Mất thông tin absent vs explicit null | Kiểm tra số match trước, rồi kiểu node |
| Coi `[[]]` là “không có đường dẫn” | Mất thông tin mảng hiện diện nhưng rỗng | Phân biệt mảng match và mảng là giá trị |
| Coi Redis nil là văn bản `"null"` | Có thể gây lỗi parse hoặc trả dữ liệu giả | Kiểm tra reply nil trước khi parse |
| Trộn JSONPath hiện đại và legacy path tùy tiện | Kết quả khó dự đoán, parser phụ thuộc cú pháp | Chuẩn hóa theo `$` và test phiên bản |
| Dùng `$.orders[*].fieldA` và `fieldB` rồi ghép mảng theo index | Ghép sai thuộc tính khi object thiếu field | Lấy nguyên object `$.orders[*]` |
| Đọc 5 path qua 5 lệnh và nghĩ cùng snapshot | Client khác có thể cập nhật ở giữa | Đọc trong một `JSON.GET` khi cần nhất quán cùng key |
| Nghĩ `JSON.GET` gia hạn TTL | Cache hết hạn ngoài dự kiến | Thiết kế chính sách TTL ở cấp key riêng |
| Bắt mọi lỗi thành `[]` | Che giấu lỗi kết nối và WRONGTYPE | Phân biệt kết quả hợp lệ với exception |
| Trả dữ liệu JSONPath chưa kiểm tra quyền | Lộ field nhạy cảm | Allowlist path và phân quyền tài liệu |
| Giả định mọi node số là Java `int` | Tràn hoặc mất độ chính xác | Kiểm tra schema và kiểu số |

## 15. Bài thực hành Redis CLI

Chạy trên Redis có hỗ trợ JSON. Các ví dụ chỉ tác động key `demo:json:lab:`. Không sao chép các lệnh `DEL`/`JSON.SET` lên dữ liệu production.

### Bài 1. Đọc hai path đang có

```redis
JSON.GET demo:json:lab:customer $.id $.name
```

**Kỳ vọng:** kết quả là một object JSON có hai khóa `$.id` và `$.name`; mỗi khóa ánh xạ tới mảng một giá trị tương ứng `"u42"` và `"An"`.

### Bài 2. Phân biệt path thiếu và JSON null

```redis
JSON.GET demo:json:lab:customer $.profile.email $.profile.phone
```

**Kỳ vọng:** `$.profile.email` khớp `[null]`, còn `$.profile.phone` khớp `[]`. Vì sao client không nên đổi cả hai thành Java `null`?

### Bài 3. Mảng rỗng

```redis
JSON.GET demo:json:lab:customer $.tags
```

**Kỳ vọng:** phần kết quả là `[[]]`, vì path khớp một node có nội dung là mảng rỗng.

### Bài 4. Wildcard trả nhiều node

```redis
JSON.GET demo:json:lab:customer $.orders[*].id $.orders[*].totalVnd
```

**Kỳ vọng:** kết quả có các mảng `["o101","o102"]` và `[120000,250000]`. Một path có thể khớp nhiều node, không nhất thiết chỉ có một.

### Bài 5. Key Redis không tồn tại

```redis
DEL demo:json:lab:missing
JSON.GET demo:json:lab:missing $.id $.name
```

**Kỳ vọng:** nil ở cấp phản hồi Redis; không phải object `{"$.id":[],"$.name":[]}`.

### Bài 6. Node có giá trị false, 0 và chuỗi rỗng

```redis
JSON.SET demo:json:lab:values $ '{"enabled":false,"count":0,"label":""}'
JSON.GET demo:json:lab:values $.enabled $.count $.label
```

**Kỳ vọng:** ba giá trị hợp lệ tương ứng `[false]`, `[0]` và `[""]`. Không có path nào bị thiếu.

### Bài 7. JSON.MGET không phải JSON.GET nhiều path

```redis
JSON.SET demo:json:lab:product:p101 $ '{"id":"p101","priceVnd":100000}'
JSON.SET demo:json:lab:product:p102 $ '{"id":"p102","priceVnd":200000}'
JSON.MGET demo:json:lab:product:p101 demo:json:lab:product:p102 $.priceVnd
```

**Kỳ vọng:** kết quả gồm các phản hồi ứng với hai key, biểu diễn số tiền ở path giống nhau. So sánh với `JSON.GET key $.id $.priceVnd`: lệnh nào đọc nhiều key, lệnh nào đọc nhiều path?

### Bài 8. Đừng zip các mảng wildcard có độ dài khác nhau

```redis
JSON.SET demo:json:lab:variable-orders $ '{"orders":[{"id":"o1","discountCode":"SUMMER"},{"id":"o2"},{"id":"o3","discountCode":"VIP"}]}'
JSON.GET demo:json:lab:variable-orders $.orders[*].id $.orders[*].discountCode
JSON.GET demo:json:lab:variable-orders $.orders[*]
```

**Kỳ vọng:** lệnh đầu có ba ID nhưng chỉ hai discountCode. Lệnh cuối trả ba object hoàn chỉnh để client xử lý theo từng đơn.

### Bài 9. TTL và key biến mất

```redis
JSON.SET demo:json:lab:ttl $ '{"name":"An"}'
EXPIRE demo:json:lab:ttl 30
JSON.GET demo:json:lab:ttl $.name
TTL demo:json:lab:ttl
```

**Kỳ vọng:** đọc JSON không gia hạn TTL. Sau khi hết hạn, `JSON.GET` trả nil ở cấp Redis dù `$.name` từng tồn tại.

## 16. Tình huống thiết kế: API hồ sơ khách hàng

Một dịch vụ `shop` lưu document JSON tại:

```text
prod:shop:customer:u42:profile
```

Frontend cần `id`, `name`, `profile.email`, `profile.phone` và `tags`. Trong đó:

- `id`, `name` bắt buộc.
- `profile.email` có thể là `null` khi người dùng chưa xác nhận email.
- `profile.phone` có thể chưa tồn tại khi chưa đăng ký số điện thoại.
- `tags` nếu có thì phải là mảng, và mảng rỗng là hợp lệ.

Một lời gọi Redis phù hợp:

```redis
JSON.GET prod:shop:customer:u42:profile $.id $.name $.profile.email $.profile.phone $.tags
```

### 16.1. Hợp đồng xử lý ở API

1. Nếu Redis trả nil: xử lý như **không có tài liệu cache**, áp dụng quy trình lấy từ nguồn dữ liệu chính hoặc trả not found theo hợp đồng.
2. Nếu `$.id` hoặc `$.name` trả `[]`: báo dữ liệu thiếu/sai schema, thay vì phát hành response thiếu định danh.
3. Nếu `$.profile.email` trả `[null]`: giữ trạng thái explicit-null theo chính sách.
4. Nếu `$.profile.phone` trả `[]`: giữ trạng thái absent nếu nghiệp vụ cần phân biệt.
5. Nếu `$.tags` trả `[[]]`: trả danh sách tags rỗng; không coi là path thiếu.
6. Nếu JSONPath khác trả nhiều node ngoài dự kiến cho field đơn: coi là lỗi schema hoặc xử lý theo hợp đồng rõ ràng.
7. Nếu Redis lỗi: không trả “dữ liệu không có” như thể truy vấn thành công; phân loại lỗi để cảnh báo và fallback phù hợp.

### 16.2. Câu hỏi kiến trúc

- Nếu hồ sơ được cập nhật đồng thời, đọc năm path trong một `JSON.GET` giúp đảm bảo điều gì? Điều gì vẫn không được bảo đảm khi database chính và Redis được cập nhật độc lập?
- Nếu `tags` rỗng, vì sao `[[]]` khác `[]`?
- Nếu `orders[*].couponCode` khớp ít phần tử hơn `orders[*].id`, vì sao không thể ghép hai danh sách theo chỉ số?
- Khi nào nên đọc cả object thay vì nhiều path con?
- Nếu hệ thống chạy Redis không hỗ trợ JSON.GET, nên chọn giải pháp nào để vẫn lưu JSON: lưu trong String và parse ở Java, hay triển khai Redis JSON?
- Tại sao không nên cho frontend gửi một JSONPath bất kỳ để truy vấn toàn bộ document có dữ liệu nhạy cảm?

## 17. Checklist trước khi đưa vào production

1. **Đúng kiểu dữ liệu:** key được lưu dưới dạng Redis JSON, không phải JSON text thông thường trong Redis String.
2. **Hỗ trợ phiên bản:** server có `JSON.GET`; client và ACL hỗ trợ cách gọi hiện tại.
3. **Chuẩn hóa path:** ưu tiên JSONPath bắt đầu bằng `$` để mảng kết quả có ngữ nghĩa nhất quán.
4. **Phân biệt ba tầng:** Redis nil, JSON text và JSON node được chọn.
5. **Xử lý đầy đủ trạng thái:** path không khớp `[]`, node null `[null]`, node array rỗng `[[]]`.
6. **Không bỏ qua giá trị falsy:** `false`, `0` và `""` đều có thể là dữ liệu hợp lệ.
7. **Không zip mảng sai:** nhiều wildcard có thể trả số lượng match khác nhau.
8. **Chọn đúng lệnh:** `JSON.GET` nhiều path trên một key; `JSON.MGET` một path trên nhiều key.
9. **Gọi một lệnh khi cần snapshot cùng key:** nhiều JSONPath trong một `JSON.GET` thay vì các GET liên tiếp.
10. **Giới hạn truy vấn:** số path, wildcard, kích thước kết quả và độ trễ Redis phải được kiểm soát.
11. **Ánh xạ DTO có schema:** kiểm tra số lượng match, kiểu dữ liệu và yêu cầu bắt buộc trước khi trả API.
12. **Chính sách TTL:** đọc JSON không gia hạn key; khi hết hạn cần quy trình cache miss.
13. **Bảo mật:** allowlist path, kiểm soát tenant/role và không log payload nhạy cảm.
14. **Xử lý lỗi rõ ràng:** không đổi sai kiểu, timeout hoặc unknown command thành mảng rỗng.
15. **Kiểm thử tích hợp:** xác nhận dạng phản hồi của Redis JSON/RESP và driver Java thực tế, đặc biệt khi nâng cấp server.

**Kết luận:** Khi cần nhiều thuộc tính từ **một tài liệu Redis JSON**, `JSON.GET` với nhiều JSONPath giúp giảm số lần gọi và trả về kết quả có thể nhận diện theo từng đường dẫn. Phần khó không nằm ở cú pháp, mà ở việc phân biệt **key vắng mặt**, **không có node khớp**, **node mang giá trị null** và **node là mảng rỗng**. Với hợp đồng schema rõ ràng và parser Java xử lý đúng từng tầng kết quả, ứng dụng Redis có thể đọc JSON hiệu quả mà không đánh mất ý nghĩa dữ liệu.
