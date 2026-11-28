# Phân biệt tìm kiếm toàn văn với lọc theo thuộc tính

## 1. Hai nhu cầu tưởng giống nhau nhưng đòi hỏi hai hợp đồng khác nhau

Một ứng dụng bán hàng tích hợp API danh mục sản phẩm để hỗ trợ nhân viên chọn hàng. Có hai câu hỏi:

- “Tìm các sản phẩm có nội dung liên quan đến **tai nghe Bluetooth**.”
- “Lấy các sản phẩm có `category = AUDIO`, `status = ACTIVE` và giá từ 300.000 đến 1.500.000 VND.”

Câu thứ nhất yêu cầu **tìm kiếm toàn văn (full-text search)**: đối chiếu một cụm từ với các trường văn bản như tên, mô tả hoặc từ khóa, rồi có thể xếp kết quả theo **mức độ liên quan** (*relevance*). Câu thứ hai yêu cầu **lọc theo thuộc tính (attribute filtering)**: kiểm tra những điều kiện có ý nghĩa xác định trên các trường đã biết như danh mục, trạng thái, giá và thời gian.

Hai yêu cầu đều có thể được phục vụ qua `GET /v1/products`, nhưng **ngữ nghĩa điều kiện khớp, xếp thứ tự, phân trang, hiệu năng và các bảo đảm mà phía gọi có thể dựa vào là khác nhau**. API nên làm rõ sự khác biệt ngay trong hợp đồng thay vì coi mọi query parameter là “tìm kiếm”.

| Góc nhìn | Tìm kiếm toàn văn | Lọc theo thuộc tính |
| --- | --- | --- |
| Người dùng muốn gì? | Khám phá nội dung liên quan đến một từ/cụm từ | Chọn những bản ghi thỏa điều kiện cụ thể |
| Đầu vào điển hình | `q=tai nghe bluetooth` | `category=AUDIO&status=ACTIVE` |
| Trường xử lý | Tên, mô tả, văn bản được phép lập chỉ mục | Trường có kiểu và tập phép toán đã công bố |
| Ý nghĩa “khớp” | Phụ thuộc bộ phân tích văn bản và chính sách tìm kiếm | Phụ thuộc phép so sánh xác định: bằng, thuộc tập, khoảng... |
| Xếp hạng mặc định | Thường theo mức liên quan | Thường theo thứ tự ổn định được chỉ định |
| Bảo đảm cần mô tả | Token hóa, dấu tiếng Việt, trường tìm, mức khớp, độ tươi chỉ mục | Kiểu, đơn vị, biên khoảng, xử lý `null`/trường thiếu |
| Rủi ro chính | Kết quả khó đoán nếu phân tích/ranking không được công bố; chỉ mục trễ | Sai phép so sánh, sai múi giờ/đơn vị, lọc nhầm tenant |

**Ví dụ quan trọng:** tìm bằng từ `SKU-1024` trong ô “tìm kiếm sản phẩm” có thể cho ra kết quả tình cờ do mô tả chứa mã đó. Nếu hệ thống cần xác định **đúng một SKU**, nên có bộ lọc `sku=SKU-1024` hoặc endpoint truy cập bằng định danh theo hợp đồng, không dùng full-text làm phép so khớp chính xác.

## 2. Tập dữ liệu mẫu để suy luận kết quả

Giả sử API có những sản phẩm sau, cùng đơn vị giá là **VND**:

| ID | Tên | `category` | `status` | `priceAmount` |
| --- | --- | --- | --- | ---: |
| `P-100` | Tai nghe Bluetooth chống ồn | `AUDIO` | `ACTIVE` | 950000 |
| `P-101` | Tai nghe có dây | `AUDIO` | `ACTIVE` | 250000 |
| `P-102` | Loa Bluetooth mini | `AUDIO` | `ACTIVE` | 550000 |
| `P-103` | Tai nghe gaming | `GAMING` | `ACTIVE` | 1200000 |
| `P-104` | Tai nghe Bluetooth tiêu chuẩn | `AUDIO` | `INACTIVE` | 800000 |
| `P-105` | Tai nghe thể thao | `AUDIO` | `ACTIVE` | 1800000 |
| `P-106` | Adapter tai nghe | `ACCESSORY` | `ACTIVE` | 110000 |
| `P-107` | Tai nghe chụp tai | `AUDIO` | `ACTIVE` | 1250000 |

Trong hợp đồng ví dụ:

- `priceAmount` là **số nguyên đơn vị VND**, không phải số thực cần đoán đơn vị; mọi giá trong tập truy vấn này dùng cùng `currency = VND`.
- `category` và `status` là những giá trị có kiểm soát, không phải đoạn văn tự do.
- Các trường văn bản được lập chỉ mục tìm kiếm là `name` và `description`; thuộc tính như `sku`, `status`, `priceAmount` **không mặc nhiên** trở thành nội dung tìm kiếm toàn văn.
- Mỗi tài nguyên chỉ được trả về nếu caller có quyền nhìn thấy nó và nó thỏa chính sách công bố của API.
- Để giải thích các ví dụ, hãy giả định tìm kiếm `q=tai nghe` yêu cầu **cả hai từ** xuất hiện sau chuẩn hóa trong những trường được chỉ định. Đây là **quy tắc ví dụ**, không phải hành vi mặc định bắt buộc của mọi công cụ full-text.

Các sản phẩm có tên chứa “tai nghe” là `P-100`, `P-101`, `P-103`, `P-104`, `P-105`, `P-106` và `P-107`. Tuy nhiên, sau khi lọc thêm `category=AUDIO`, `status=ACTIVE` và giá trong đoạn đóng **[300000, 1500000]**, chỉ còn **`P-100` và `P-107`**. Tìm kiếm xác định **độ liên quan**, còn lọc xác định **đối tượng nào được phép tham gia tập kết quả**.

## 3. Tìm kiếm toàn văn thực sự làm gì?

### 3.1. Không phải chỉ là kiểm tra một chuỗi con

Một phép tìm kiếm toàn văn thông thường có nhiều bước:

1. Chọn các **trường văn bản được phép tìm** như tên và mô tả.
2. Chuẩn hóa văn bản theo chính sách: chữ hoa/thường, dấu câu, chuẩn Unicode, dấu tiếng Việt hoặc biến thể từ.
3. Tách thành **token** hoặc đơn vị tìm kiếm và lập **chỉ mục đảo** (*inverted index*) hay cấu trúc tìm kiếm phù hợp.
4. Phân tích câu truy vấn người dùng theo quy tắc tương ứng.
5. Tìm các tài liệu khớp, sau đó có thể tính điểm **mức độ liên quan** từ vị trí, tần suất từ, trọng số trường và các tín hiệu khác.
6. Áp dụng quyền và bộ lọc thuộc tính, xếp thứ tự, rồi phân trang.

```mermaid
flowchart LR
    D["Tên, mô tả sản phẩm"] --> N["Chuẩn hóa và phân tích văn bản"]
    N --> I[("Chỉ mục tìm kiếm")]
    Q["q=tai nghe"] --> P["Phân tích query"]
    P --> I
    I --> M["Tập tài liệu khớp và độ liên quan"]
    F["category, status, giá, quyền"] --> K["Áp dụng điều kiện bắt buộc"]
    M --> K
    K --> R["Sắp xếp + phân trang"]
    R --> O["Danh sách sản phẩm"]
```

Sơ đồ là mô hình khái niệm, **không bắt buộc mọi API phải dùng Elasticsearch, Solr, một cơ sở dữ liệu cụ thể hoặc hệ tìm kiếm tách biệt**. Dịch vụ có thể tận dụng full-text index của cơ sở dữ liệu, nhưng hành vi công khai vẫn phải được mô tả độc lập với công cụ triển khai.

### 3.2. Ví dụ về token và khác biệt ngôn ngữ

Một số câu truy vấn có thể thể hiện ý định gần nhau:

```text
tai nghe bluetooth
Tai Nghe Bluetooth
tai-nghe bluetooth
tai nghe không dây
```

Việc chúng **có cho kết quả tương đương hay không** phụ thuộc hợp đồng. Ví dụ, bộ phân tích có thể không phân biệt chữ hoa/thường, nhưng không mặc định hiểu “không dây” là “Bluetooth”. Hệ thống tiếng Việt còn phải xét dấu, khoảng trắng, từ ghép và cách tách từ.

| Lựa chọn phân tích | Câu hỏi cần công bố hoặc kiểm thử |
| --- | --- |
| Chữ hoa/thường | `Tai Nghe` có tương đương `tai nghe` không? |
| Dấu tiếng Việt | `dien thoai` có khớp `điện thoại` không? Nếu có thì phạm vi nào? |
| Tách từ tiếng Việt | “tai nghe” được hiểu là một cụm hay hai token? |
| Dấu nối và dấu câu | `tai-nghe` có được tách giống `tai nghe` không? |
| Từ dừng | Một số từ phổ biến có bị bỏ qua khi tính điểm không? |
| Dạng từ và từ đồng nghĩa | “không dây” có được mở rộng thành “Bluetooth” không? |
| Tìm cụm chính xác | Dấu ngoặc kép có là cú pháp phrase search được hỗ trợ không? |
| Sai chính tả | Có gợi ý sửa hoặc fuzzy matching không? Ngưỡng sai lệch là gì? |

**Full-text không đồng nghĩa tìm kiếm ngữ nghĩa bằng mô hình embedding.** Một hệ thống có thể dùng tìm từ vựng, fuzzy, synonym, semantic search hoặc kết hợp, nhưng API phải nói rõ các bảo đảm phù hợp; không được quảng bá rằng mọi từ đồng nghĩa sẽ khớp chỉ vì endpoint có tham số `q`.

### 3.3. Kết quả được xếp hạng chứ không luôn “bằng hoặc không bằng”

Đối với `q=tai nghe`, sản phẩm có cụm từ ở đầu tên có thể được xếp cao hơn sản phẩm chỉ nhắc tới trong mô tả. Thứ tự phụ thuộc thuật toán và trọng số mà server áp dụng.

**Không nên cho client phụ thuộc vào một điểm `relevanceScore` tuyệt đối hoặc thứ tự mặc định bất biến** nếu hợp đồng không hứa như vậy. Khi dữ liệu, chỉ mục hoặc thuật toán ranking thay đổi, hai kết quả đều khớp có thể đổi vị trí mà vẫn đáp ứng ý nghĩa tìm kiếm.

Khi cần hiển thị một danh sách có thứ tự nghiệp vụ cố định, như “giá tăng dần”, client nên yêu cầu kiểu sắp xếp được hỗ trợ rõ ràng, thay vì tin điểm relevance.

## 4. Lọc theo thuộc tính là một loại hợp đồng khác

### 4.1. Các phép so sánh phải được xác định

Ví dụ:

```http
GET /v1/products?category=AUDIO&status=ACTIVE&minPrice=300000&maxPrice=1500000 HTTP/1.1
Host: catalog.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

Hợp đồng minh họa hiểu các điều kiện là:

```text
category = "AUDIO"
AND status = "ACTIVE"
AND priceAmount >= 300000
AND priceAmount <= 1500000
AND caller có quyền xem sản phẩm
```

Không có xếp hạng full-text trong request này vì **không có `q`**. Nếu server không nhận `sort`, nó cần quy định thứ tự mặc định thay vì trả kết quả theo thứ tự database tình cờ.

| Loại lọc | Query minh họa | Ngữ nghĩa phải ghi |
| --- | --- | --- |
| Bằng chính xác | `sku=SKU-1024` | So khớp ID/SKU theo cách chuẩn hóa của hợp đồng |
| Giá trị enum | `status=ACTIVE` | Chỉ chấp nhận các giá trị công bố, không tự đoán |
| Khoảng số | `minPrice=300000&maxPrice=1500000` | Đơn vị VND, có bao gồm hai đầu hay không |
| Danh sách giá trị | `category=AUDIO&category=GAMING` | Cùng một trường là OR hay AND? Có cho phép lặp query key không? |
| Ngày giờ | `createdFrom=...&createdTo=...` | Múi giờ, biên và quy tắc khi thiếu thời điểm |
| Boolean | `available=true` | `true`, `false`, vắng mặt có ba nghĩa khác nhau không? |
| Rỗng hoặc chưa có giá trị | `brandMissing=true` | Trường thiếu, `null`, chuỗi rỗng có bị xem giống nhau không? |

**Không suy diễn từ ký hiệu query:** `minPrice`, `maxPrice` là tên do API ví dụ định nghĩa, không phải cú pháp chuẩn của HTTP bắt buộc mọi server phải hiểu.

### 4.2. Miền giá trị, đơn vị và biên số

Trong ví dụ này:

- `minPrice` và `maxPrice` là **số nguyên không âm** theo đơn vị VND.
- Các biên **được bao gồm**: giá đúng 300.000 hoặc đúng 1.500.000 vẫn hợp lệ.
- Khi gửi cả hai tham số, yêu cầu `minPrice <= maxPrice`.
- Nếu chỉ gửi `minPrice`, không áp dụng biên trên; nếu chỉ gửi `maxPrice`, không áp dụng biên dưới.
- `minPrice=abc` hoặc `minPrice=-1` không phải một điều kiện có nghĩa và cần nhận lỗi validation.

Ở API đa tiền tệ, so sánh `priceAmount` mà không chỉ định đơn vị sẽ gây nhầm lẫn. Cần buộc `currency` hoặc công bố một cách quy đổi rõ, cùng ngữ nghĩa của mức giá đang lọc (giá niêm yết, giá đã giảm, đã bao gồm thuế...). **Đúng kiểu số chưa đủ nếu ý nghĩa đơn vị chưa rõ**.

### 4.3. Lọc nhiều giá trị và logic AND/OR

Giả sử API cho phép lặp `category` và định nghĩa:

```text
category=AUDIO&category=GAMING&status=ACTIVE
```

nghĩa là:

```text
(category = AUDIO OR category = GAMING)
AND status = ACTIVE
```

Đây là lựa chọn **của hợp đồng ví dụ**, không phải ngữ nghĩa mặc định của các query key lặp. Server khác có thể chọn cú pháp dấu phẩy, biểu thức filter riêng hoặc từ chối lặp key. Nếu không công bố, các framework có thể lấy giá trị đầu, giá trị cuối hoặc tạo mảng, dẫn đến kết quả sai.

Nếu một nhóm filter cần OR lồng phức tạp, nên thiết kế ngôn ngữ biểu thức có giới hạn, hoặc endpoint truy vấn chuyên biệt, thay vì âm thầm cho client gửi SQL hoặc mã lập trình tùy ý.

### 4.4. Lọc `null`, trường thiếu và chuỗi rỗng

Ví dụ lọc thương hiệu không có dữ liệu:

- `brandMissing=true`: API có thể định nghĩa “không có thương hiệu được công bố”.
- `brand=`: có thể được hiểu là giá trị rỗng, không phải yêu cầu tìm missing.
- Không có tham số `brand`: không lọc theo thương hiệu.

Nếu các trạng thái này khác nhau trong mô hình dữ liệu, **phải giải thích cách biểu diễn**. Không nên tự hiểu query `brand=null` là JSON `null`; query string là ký tự văn bản và cách chuyển kiểu phụ thuộc hợp đồng.

## 5. Kết hợp tìm toàn văn và lọc mà không đánh tráo ý nghĩa

Trong thực tế, người dùng thường vừa nhập ô tìm kiếm vừa chọn bộ lọc. Một hợp đồng có thể quy định:

```http
GET /v1/products?q=tai%20nghe&category=AUDIO&status=ACTIVE&minPrice=300000&maxPrice=1500000&sort=relevance&limit=1 HTTP/1.1
Host: catalog.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

Trong query string, `%20` là cách mã hóa khoảng trắng; phía client nên dùng thư viện tạo URL/query parameters thay vì tự ghép chuỗi mà bỏ qua percent-encoding.

Quy tắc minh họa:

1. `q=tai nghe` xác định những tài liệu phù hợp với **phân tích văn bản** đã công bố.
2. `category=AUDIO`, `status=ACTIVE` và khoảng giá tạo những **điều kiện bắt buộc**. Một sản phẩm có relevance cao vẫn bị loại nếu không thỏa bất kỳ filter nào.
3. `sort=relevance` xếp những sản phẩm **đã qua bộ lọc** theo mức độ liên quan; khi điểm bằng nhau, server có thể dùng ID làm khóa phụ ổn định.
4. `limit=1` giới hạn số phần tử của **một trang**, không phải số sản phẩm thỏa điều kiện trong toàn bộ hệ thống.

Từ bảng ở mục 2, hai sản phẩm thỏa cả text và filter là **`P-100` và `P-107`**. Trong minh họa bên dưới, máy chủ đặt `P-100` trước; **đây là thứ tự giả định**, không khẳng định một thuật toán ranking cụ thể sẽ luôn chọn như vậy.

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private

{
  "data": [
    {
      "id": "P-100",
      "name": "Tai nghe Bluetooth chống ồn",
      "category": "AUDIO",
      "status": "ACTIVE",
      "priceAmount": 950000,
      "currency": "VND"
    }
  ],
  "page": {
    "limit": 1,
    "hasMore": true,
    "nextCursor": "opaque-next-page-token"
  },
  "query": {
    "q": "tai nghe",
    "sort": "relevance"
  }
}
```

`nextCursor` chỉ là **giá trị giả định để minh họa**, không phải một token có thể giải mã hoặc tái sử dụng với dịch vụ thật. Client cần gửi đúng giá trị server trả cùng **bộ điều kiện tìm/lọc/sắp xếp** đã tạo ra nó.

### 5.1. Không gộp ô tìm kiếm thành một bộ lọc chuỗi mơ hồ

Một API dùng `search=ACTIVE` để vừa tìm text, vừa đoán trạng thái có thể gây lỗi: nhân viên nhập tên sản phẩm “Active” sẽ nhận kết quả khác ý định, trong khi client không biết đây là text hay enum.

Cách tách rõ:

```text
q=active          -> tìm từ "active" trong các trường văn bản được tìm kiếm
status=ACTIVE     -> chỉ nhận sản phẩm có status đúng enum ACTIVE
sku=SKU-1024      -> tra cứu thuộc tính SKU chính xác theo quy tắc định danh
```

Đừng áp dụng regex/so khớp mờ cho `sku` nếu hợp đồng định nghĩa so khớp exact. Ngược lại, không ép `q` thành tên sản phẩm phải **bằng hệt** chuỗi nhập nếu mục tiêu là khám phá văn bản.

### 5.2. `q` không có và `q` rỗng có thể khác nhau

Trong ví dụ này, API chọn quy tắc:

- **Không có `q`:** chỉ dùng bộ lọc thuộc tính, mặc định sắp theo `updatedAt` giảm dần và `id` giảm dần.
- **`q` có nội dung:** dùng full-text và mặc định `sort=relevance` nếu client không cung cấp `sort`.
- **`q=` hoặc chỉ có whitespace:** trả `400 INVALID_QUERY` thay vì âm thầm biến thành “tất cả sản phẩm”.
- Sau chuẩn hóa khoảng trắng, độ dài `q` phải từ **2 đến 100 Unicode code point** theo chính sách minh họa.
- `sort=relevance` **chỉ hợp lệ khi có `q`**; với truy vấn chỉ lọc cần chọn sort khác như `price_asc` hoặc default đã công bố.

Các quyết định này không phải quy tắc bắt buộc của HTTP. Một dịch vụ khác có thể xem `q=` như không có `q`, nhưng phải công bố để client biết chính xác kết quả nào được mong đợi.

## 6. Sắp xếp: relevance khác thứ tự có thể tái lập

**Tìm kiếm toàn văn** thường ưu tiên những kết quả liên quan nhất. **Lọc thuộc tính** thường phục vụ duyệt danh sách và thao tác nghiệp vụ, nơi thứ tự phải dễ dự đoán.

| Tình huống | Sort phù hợp | Tác động |
| --- | --- | --- |
| Người dùng tìm `q=tai nghe` | `relevance` | Kết quả liên quan được ưu tiên, thứ tự có thể đổi khi chỉ mục/ranking đổi |
| Nhân viên xem sản phẩm giá thấp trước | `price_asc` | Giá tăng dần, cần khóa phụ khi bằng giá |
| Đồng bộ sản phẩm thay đổi gần đây | `updated_desc` hoặc thứ tự chuyên cho đồng bộ | Cần quy tắc xử lý bản ghi cập nhật giữa các trang |
| Danh sách API không có sort | Default được công bố, ví dụ `updatedAt DESC, id DESC` | Không phụ thuộc thứ tự vật lý trong database |
| Trang tìm kiếm cần sắp theo ngày tạo | `created_desc` nếu API hỗ trợ | Relevance không còn là khóa chính; cần nói rõ sự thay đổi ưu tiên |

### 6.1. Khóa phụ giải quyết vấn đề bằng nhau

Nếu `P-100` và `P-107` có cùng giá, chỉ `ORDER BY priceAmount ASC` chưa quyết định bản ghi nào đến trước. Một thiết kế rõ:

```text
sort=price_asc
Thứ tự thực: priceAmount ASC, id ASC
```

Khi nhiều sản phẩm cùng giá, `id` tạo thứ tự phụ **toàn phần và ổn định trong một snapshot dữ liệu**, giúp giảm rủi ro lặp/bỏ sót khi phân trang. Với relevance, cần một quy tắc xử lý điểm bằng nhau phù hợp, nhưng **không bảo đảm thứ tự giữ nguyên giữa hai lần tìm khi chỉ mục hoặc dữ liệu thay đổi**.

### 6.2. Client không nên nhận mọi tên trường để sort

Cho phép `sort=internalMargin` hoặc `sort=sqlExpression(...)` tùy ý có thể làm lộ dữ liệu nội bộ, gây truy vấn tốn chi phí hoặc rủi ro injection. Nên dùng **allowlist** kiểu `relevance`, `price_asc`, `price_desc`, `updated_desc`, mỗi lựa chọn có ngữ nghĩa rõ.

## 7. Phân trang kết quả tìm kiếm và kết quả lọc

Một collection có thể chứa hàng triệu tài nguyên. Dù `q` hay filter có chọn lọc, API không nên trả toàn bộ dữ liệu trong một response. Cần quy định kích thước trang, cách lấy trang tiếp theo và **tính nhất quán của tập kết quả**.

### 7.1. Phân trang offset và cursor

| Tiêu chí | `offset`/`limit` | Cursor |
| --- | --- | --- |
| Ví dụ | `?offset=20&limit=20` | `?cursor=opaque&limit=20` |
| Dễ nhảy đến trang số | Thường dễ hơn | Thường theo chuỗi trang kế tiếp |
| Khi dữ liệu chèn/xóa ở đầu danh sách | Dễ lặp/bỏ sót nếu không có snapshot | Có thể giảm vấn đề với khóa và ràng buộc phù hợp |
| Khi offset rất lớn | Có thể tốn chi phí quét/bỏ qua | Có thể hiệu quả hơn nếu dùng khóa và index phù hợp |
| Khi relevance thay đổi theo lần index | Vẫn có thể thay đổi thứ tự | Cursor cũng **không tự bảo đảm snapshot** |
| Yêu cầu hợp đồng | Offset bắt đầu từ đâu, limit và thứ tự | Cursor opaque, phạm vi ràng buộc, hạn dùng, lỗi cursor |

Trong ví dụ này, API dùng `limit` từ **1 tới 100** và cursor opaque. Mọi điều kiện tạo nên kết quả — `q`, filter, sort, phạm vi quyền và các tham số quan trọng — cần được gắn hoặc kiểm tra với cursor để client không dùng token của truy vấn này cho truy vấn khác.

Một lời gọi trang tiếp theo minh họa:

```http
GET /v1/products?q=tai%20nghe&category=AUDIO&status=ACTIVE&minPrice=300000&maxPrice=1500000&sort=relevance&limit=1&cursor=opaque-next-page-token HTTP/1.1
Host: catalog.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

Giả sử trang tiếp theo trả `P-107` thì:

```json
{
  "data": [
    {
      "id": "P-107",
      "name": "Tai nghe chụp tai",
      "category": "AUDIO",
      "status": "ACTIVE",
      "priceAmount": 1250000,
      "currency": "VND"
    }
  ],
  "page": {
    "limit": 1,
    "hasMore": false,
    "nextCursor": null
  }
}
```

Đừng sửa cursor, giải mã nó để đoán cấu trúc DB hoặc tự tăng `id`. **Cursor là một phần của giao thức truy vấn**, không phải một ID tài nguyên.

### 7.2. Cursor không tự tạo ra ảnh chụp dữ liệu bất biến

Giả sử sau trang đầu tiên, một sản phẩm được sửa tên, xóa, đổi trạng thái hoặc dịch vụ đánh chỉ mục lại. Kết quả tìm kiếm có thể đổi. Cursor chỉ duy trì đúng thứ tự và nội dung qua các trang **nếu server thực sự hỗ trợ cơ chế như snapshot, point-in-time search, search session hoặc một chiến lược nhất quán được công bố**.

Nếu API chỉ cung cấp *best-effort pagination* trên dữ liệu sống, nó phải nêu nguy cơ bản ghi bị bỏ sót/lặp khi dữ liệu thay đổi. Client cần thiết kế nghiệp vụ phù hợp, có thể khử trùng theo ID ở phía nhận; nhưng việc khử trùng **không thay thế** bảo đảm đầy đủ của một tiến trình đồng bộ yêu cầu chính xác.

### 7.3. Ví dụ keyset cho một filter có sort xác định

Với `sort=price_asc` và thứ tự phụ `id ASC`, server có thể phân trang bằng điều kiện:

```sql
-- Mã SQL mang tính minh họa, không phải một câu lệnh hoàn chỉnh cho mọi DB.
SELECT id, name, price_amount
FROM products
WHERE category = :category
  AND status = :status
  AND price_amount >= :min_price
  AND price_amount <= :max_price
  AND (
    price_amount > :last_price
    OR (price_amount = :last_price AND id > :last_id)
  )
ORDER BY price_amount ASC, id ASC
LIMIT :page_limit;
```

Trong thực tế, cần thêm **phân quyền ở tầng dữ liệu**, truy vấn được parameterize, kiểm soát snapshot/độ tươi, và xử lý trường giá trị rỗng nếu có. Client không nên tự dùng `last_price`/`last_id`; server có thể giấu chúng trong cursor được bảo vệ.

Đối với sort theo **relevance**, điểm xếp hạng thay đổi và có thể khó diễn tả dưới một khóa DB đơn giản. Engine tìm kiếm thường cung cấp cơ chế tiếp tục riêng; API cần kiểm tra sự phù hợp thay vì sao chép máy móc keyset ở trên.

### 7.4. Tổng số và facets không phải lúc nào cũng miễn phí

Một response có thể chỉ trả `hasMore` và `nextCursor`. Nếu cung cấp `totalCount`, hợp đồng cần cho biết số đếm **chính xác hay ước lượng**, có tính theo quyền và bộ lọc không, và tại thời điểm nào.

**Facets** là những phép tổng hợp hỗ trợ giao diện lọc, ví dụ số sản phẩm theo danh mục. Số đếm facets có thể được tính **sau khi áp dụng `q`, quyền và tất cả filters**, hoặc có thể cố ý **bỏ qua filter trên chính facet** để cho thấy các lựa chọn khác. Cả hai đều có thể hữu ích nhưng cho kết quả khác nhau; phải mô tả rõ, không tự cho phép client suy từ một con số rằng dữ liệu nhạy cảm tồn tại ngoài quyền của họ.

## 8. Định nghĩa hợp đồng query parameter chính xác

Một API nên công bố tên tham số, kiểu, ràng buộc, giá trị mặc định, tổ hợp hợp lệ và mã lỗi. Bảng cho ví dụ:

| Tham số | Kiểu sau parse | Ngữ nghĩa và ràng buộc |
| --- | --- | --- |
| `q` | Chuỗi tùy chọn | Full-text trên `name`, `description`; trim; dài 2–100 code point nếu xuất hiện; query token được AND trong ví dụ |
| `sku` | Chuỗi tùy chọn | Exact match; khi gửi cùng `q` thì áp dụng cả hai điều kiện |
| `category` | Enum có thể lặp | `AUDIO`, `GAMING`, `ACCESSORY`; nhiều giá trị là OR trong cùng trường |
| `status` | Enum | `ACTIVE` hoặc `INACTIVE` theo quyền và chính sách; default của ví dụ là chỉ `ACTIVE` |
| `minPrice` | Số nguyên không âm | VND, biên dưới được bao gồm |
| `maxPrice` | Số nguyên không âm | VND, biên trên được bao gồm; `minPrice <= maxPrice` |
| `sort` | Enum | `relevance`, `price_asc`, `price_desc`, `updated_desc`; `relevance` yêu cầu `q` |
| `limit` | Số nguyên | Từ 1 tới 100, mặc định 20 |
| `cursor` | Chuỗi opaque | Chỉ hợp lệ với cùng bộ điều kiện, sort và quyền; có thể có hạn dùng |

**Default `status=ACTIVE` phải được ghi rõ**: nếu client không gửi `status`, API không trả `INACTIVE` chỉ vì danh sách không có điều kiện status công khai. Nếu người gọi có quyền xem `INACTIVE` và muốn yêu cầu trạng thái đó, họ phải sử dụng tham số theo hợp đồng.

### 8.1. Quy ước kết hợp và thứ tự áp dụng

Có thể định nghĩa tập kết quả theo khái niệm:

```text
VisibleProducts = sản phẩm caller được phép xem
TextMatches     = tài liệu khớp q (nếu q có mặt; nếu không, coi là mọi tài liệu)
AttributeMatches = các điều kiện thuộc tính được AND với nhau

Candidates = VisibleProducts ∩ TextMatches ∩ AttributeMatches
Ordered    = sort(Candidates, sort đã công bố, khóa phụ ổn định)
Page       = paginate(Ordered, limit, cursor)
```

Đây là **mô hình ngữ nghĩa**, không yêu cầu backend phải vật lý chạy các phép giao theo thứ tự đó. Bộ máy có thể tối ưu hóa cách thực thi, nhưng **không được trả một bản ghi bị loại bởi filter** chỉ vì nó có điểm tìm kiếm cao.

### 8.2. API có thể dùng các endpoint riêng nếu mục đích khác nhau

Khi nhu cầu tách biệt rõ, có thể công bố:

```text
GET /v1/products?category=AUDIO&status=ACTIVE
GET /v1/products/search?q=tai%20nghe
```

Không có quy tắc HTTP bắt buộc phải dùng **chung** hay **riêng** endpoint. Điểm quyết định là hợp đồng rõ, quyền, caching, pagination và khả năng quản lý version. Nếu API duy nhất `GET /products` hỗ trợ cả hai, tên `q`/filters vẫn phải phân biệt ngữ nghĩa.

## 9. Validation và HTTP error khi query không hợp lệ

Một query string là **dữ liệu đầu vào không tin cậy**, giống body JSON. Server phải kiểm tra ngay cả khi URL có cú pháp hợp lệ.

| Truy vấn hoặc tình huống | Phản hồi thích hợp theo hợp đồng ví dụ | Lý do |
| --- | --- | --- |
| `q=` hoặc `q` chỉ có khoảng trắng | `400 INVALID_QUERY` | Query full-text không đạt độ dài tối thiểu |
| `q` dài quá 100 code point | `400 INVALID_QUERY` | Giới hạn chi phí và độ dài |
| `minPrice=abc` | `400 INVALID_FILTER` | Không parse được số nguyên |
| `minPrice=1500000&maxPrice=300000` | `400 INVALID_FILTER_COMBINATION` | Miền giá đảo ngược |
| `category=UNKNOWN` | `400 INVALID_FILTER` | Enum không hợp lệ |
| `sort=relevance` nhưng không có `q` | `400 INVALID_SORT` | Không có tiêu chí relevance |
| `limit=0` hoặc `limit=1000` | `400 INVALID_PAGINATION` | Ngoài khoảng 1–100 |
| `cursor` không hợp lệ/hết hạn/không khớp query | `400 INVALID_CURSOR` trong ví dụ | Không được áp dụng token cho truy vấn khác |
| Không có sản phẩm thỏa điều kiện | `200 OK` với `data: []` | Truy vấn hợp lệ nhưng tập kết quả rỗng |
| Không có quyền đọc danh mục | `403` hoặc chính sách phù hợp | Phân quyền, không phải lỗi từ khóa |
| Quá giới hạn gọi API | `429 Too Many Requests` | Cần điều tiết tải; có thể có `Retry-After` |
| Search backend tạm không khả dụng | `503 Service Unavailable` | Không được giả thành kết quả rỗng |

Ví dụ lỗi ở **query parameters**, không phải JSON body:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": {
    "code": "INVALID_FILTER_COMBINATION",
    "message": "Khoảng giá không hợp lệ",
    "violations": [
      {
        "location": "query",
        "name": "minPrice",
        "code": "GREATER_THAN_MAX_PRICE"
      },
      {
        "location": "query",
        "name": "maxPrice",
        "code": "LESS_THAN_MIN_PRICE"
      }
    ]
  }
}
```

Định dạng lỗi này là **quy ước của API ví dụ**, không phải một cấu trúc bắt buộc của HTTP. Khi cần báo lỗi nhiều tham số, có thể trả một mã quan hệ chung hoặc hai vi phạm như trên; phải chọn nhất quán. Client nên đọc `code` và `location/name`, không parse câu `message`.

### 9.1. Truy vấn rỗng không phải lỗi không tìm thấy URI

`GET /v1/products?category=AUDIO&maxPrice=100` có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [],
  "page": {
    "limit": 20,
    "hasMore": false,
    "nextCursor": null
  }
}
```

`404 Not Found` thường phù hợp hơn với việc một **tài nguyên được định danh** không tồn tại, ví dụ `GET /v1/products/P-999`. Đừng dùng `404` chỉ vì collection có **0 kết quả**, trừ khi API có một mô hình đặc biệt đã được công bố rõ.

`206 Partial Content` cũng **không phải mã mặc định** cho trang 1/20 của một collection. `206` thuộc ngữ nghĩa HTTP Range; pagination bằng `limit`/`cursor` thông thường vẫn có thể dùng `200 OK`.

## 10. Hiệu năng: full-text và filter có chi phí khác nhau

### 10.1. Vì sao `LIKE '%...%'` chưa tương đương full-text search?

Một phép SQL như:

```sql
SELECT *
FROM products
WHERE name LIKE :pattern;
-- pattern đã được tạo và escape an toàn từ input, ví dụ "%tai nghe%"
```

chủ yếu kiểm tra chuỗi con theo quy tắc so khớp của database và collation. Nó **không mặc nhiên** hỗ trợ token hóa, tìm cụm nhiều trường, ranking, synonym hoặc xử lý tiếng Việt như một hệ full-text. Một hệ thống nhỏ có thể chọn `LIKE` để triển khai hành vi tìm kiếm đơn giản, nhưng **hợp đồng phải gọi đúng khả năng** thay vì hứa “full-text” vượt quá những gì đã làm.

Đối với filter, các index trên `category`, `status`, `priceAmount` hoặc tổ hợp trường có thể tối ưu truy vấn. Với full-text, một chỉ mục đảo và pipeline phân tích/ranking có thể phù hợp hơn. Khi kết hợp, công cụ có thể đẩy filter vào giai đoạn chọn ứng viên hoặc lọc sau khi khớp; cần đo trên dữ liệu thực.

### 10.2. Mã giả pipeline phía server

```text
function listProducts(query, caller):
    parsed = validateQuery(query)
    # Không dùng trực tiếp query.sort làm tên cột hoặc expression tùy ý.
    sortSpec = allowedSorts[parsed.sort]

    authScope = accessPolicy.allowedProducts(caller)
    filters = buildTypedFilters(
        category=parsed.categories,
        status=parsed.status,
        minPrice=parsed.minPrice,
        maxPrice=parsed.maxPrice,
        sku=parsed.sku
    )

    if parsed.q exists:
        textQuery = analyzeAsText(parsed.q, configuredFields=["name", "description"])
        candidates = fullTextIndex.match(textQuery)
    else:
        candidates = allProductCandidates()

    candidates = intersect(candidates, authScope, filters)
    page = orderAndPaginate(candidates, sortSpec, parsed.limit, parsed.cursor)
    return projectPublicFields(page)
```

Đây là **mã giả về hợp đồng và trách nhiệm**, không phải code chạy được. Trong implementation:

- Filter phải dùng truy vấn parameterized hoặc API builder an toàn, **không nối chuỗi SQL** với input.
- Bộ phân tích query phải giới hạn độ phức tạp; không cấp quyền gửi trực tiếp regex hoặc cú pháp truy vấn engine nếu không chủ ý hỗ trợ và giới hạn.
- Phải enforce quyền trên từng ứng viên, kể cả khi dùng search index tách biệt và các result ID quay về database.
- Filter và toàn bộ dữ liệu public projection cần phản ánh ngữ nghĩa, đơn vị và chính sách theo hợp đồng.
- Cursor cần gắn với sort/query/quyền và có kiểm soát tính nhất quán.

### 10.3. Độ tươi dữ liệu và sự khác nhau giữa index và nguồn dữ liệu

Một sản phẩm mới tạo có thể đã có trong database nhưng chưa xuất hiện trong **chỉ mục tìm kiếm** vì indexing bất đồng bộ. Khi đó:

```text
GET /v1/products/P-108              -> có thể trả sản phẩm mới
GET /v1/products?q=tai%20nghe      -> có thể chưa trả P-108
```

Đây là vấn đề **độ trễ hiển thị của chỉ mục**, không phải vì `GET` bản thân là không đáng tin. API phải nêu mức độ tươi dữ liệu nếu consumer cần dùng kết quả để ra quyết định quan trọng. Một API dùng nguồn truy vấn trực tiếp có thể nhất quán hơn ở một số trường hợp; một engine riêng có thể có độ trễ nhưng xử lý tìm văn bản tốt hơn.

Nếu sản phẩm bị xóa hoặc quyền truy cập bị thu hồi, **không để một search index trễ tiếp tục tiết lộ tài nguyên không còn được phép xem**. Cần kiểm tra quyền và trạng thái phù hợp ở điểm trả dữ liệu, chứ không xem “đã được index” là bằng chứng cho phép truy cập.

## 11. Bảo mật và riêng tư khi thiết kế chức năng search

### 11.1. Filter phải được giới hạn bởi danh tính và quyền

Giả sử một đối tác chỉ được xem sản phẩm thuộc tenant của họ. Cả `q` lẫn filter đều phải được áp dụng **trong tập tài nguyên được phép truy cập**. Đừng để `q=ten-san-pham-bi-mat`, số đếm `totalCount` hoặc facets tiết lộ sản phẩm của tenant khác, kể cả khi body response không trả chi tiết.

Một filter như `tenantId=OTHER` do client truyền vào **không chứng minh quyền**. Server phải lấy hoặc xác minh tenant từ danh tính đáng tin cậy và kiểm tra quyền trên tài nguyên. Hạn chế ID đoán được chỉ là biện pháp bổ sung, không thay thế object-level authorization.

### 11.2. Query input và nguy cơ injection

Không ghép `q` thành một chuỗi SQL, regex, Lucene query DSL hoặc biểu thức shell do client toàn quyền điều khiển. Một dấu nháy kép, ký tự `*`, dấu gạch chéo, toán tử `OR` hay ký tự đặc biệt có thể có nghĩa khác nếu engine tự phân tích. Có hai mô hình:

- **Simple text mode:** `q` là chuỗi tìm kiếm, server escape/parse theo grammar cố định.
- **Advanced query mode:** API **công bố cú pháp có kiểm soát**, parser giới hạn phép toán, độ sâu, wildcard, fuzzy và chi phí.

Nếu không hỗ trợ advanced syntax, không nên tự cho phép bằng cách truyền nguyên input xuống engine. Dùng allowlist cho field, phép toán và sort; giới hạn độ dài và số điều kiện; chống denial-of-service do truy vấn quá rộng/đắt.

### 11.3. Dữ liệu tìm kiếm có thể nhạy cảm dù dùng HTTPS

Query string có thể xuất hiện trong browser history, analytics, reverse proxy logs hoặc công cụ giám sát. **HTTPS bảo vệ URL path/query trên chặng TLS**, nhưng những thành phần kết thúc TLS vẫn có thể nhìn thấy. Không đặt token hoặc thông tin riêng tư nhạy cảm vào `q` nếu có lựa chọn an toàn khác; cần chính sách logging, retention, redaction và hạn chế chia sẻ link.

Kết quả highlight có thể chứa nội dung do người dùng nhập. Nếu hiển thị trong HTML, client cần escape/encode đúng ngữ cảnh, **không render trực tiếp HTML không tin cậy** từ index hoặc field mô tả. API cũng phải bảo vệ body và metadata phù hợp với quyền truy cập.

### 11.4. Giới hạn tốc độ và kiểm soát chi phí

Một query text rất ngắn hoặc bộ lọc quá rộng có thể tạo nhiều kết quả và tốn tài nguyên. Chính sách như `q` tối thiểu 2 code point, `limit <= 100`, giới hạn số category hoặc query complexity giúp kiểm soát tải. Khi vượt rate limit, `429` và có thể `Retry-After` là tín hiệu phù hợp; khi backend search tạm không sẵn sàng, `503` có thể phù hợp.

Không nên chuyển lỗi `503` thành `200 {"data": []}` vì sẽ khiến client tin rằng **không có sản phẩm nào khớp**, một kết luận sai có thể ảnh hưởng nghiệp vụ.

## 12. Giám sát và kiểm thử hợp đồng tìm/lọc

### 12.1. Các chỉ số hữu ích

| Chỉ số/quan sát | Vì sao quan trọng |
| --- | --- |
| Tỷ lệ truy vấn có `q`, chỉ filter, kết hợp cả hai | Đo nhu cầu và ưu tiên tối ưu |
| Độ trễ phân tích query, tìm kiếm, lọc và phân trang | Xác định điểm nghẽn thay vì chỉ nhìn thời gian tổng |
| Tỷ lệ truy vấn 0 kết quả | Phát hiện mismatch từ vựng, filter quá chặt hoặc lỗi dữ liệu |
| Độ tươi chỉ mục | Đảm bảo sản phẩm mới/cập nhật xuất hiện theo cam kết |
| Tỷ lệ `400` theo tên param/rule | Phát hiện SDK/client hiểu sai hợp đồng |
| `429`, `503` và retry rate | Giám sát quá tải và cơ chế bảo vệ |
| Tỷ lệ dùng cursor lỗi/hết hạn | Phát hiện client đổi điều kiện giữa các trang |
| Phân phối kích thước trang và sort | Đo chi phí bộ lọc và nhu cầu của consumer |

Không nên đưa **toàn bộ giá trị `q`** hoặc URI có dữ liệu cá nhân làm nhãn metrics vì vừa gây cardinality cao vừa rò rỉ thông tin. Log có cấu trúc nên lưu request ID, tên nhóm truy vấn, thời gian xử lý, mã lỗi và các metadata đã qua giới hạn phù hợp.

### 12.2. Ma trận kiểm thử

| Mã | Truy vấn | Kỳ vọng |
| --- | --- | --- |
| Q01 | Không có `q`, không filter | Chỉ trả tập mặc định người gọi được xem, theo sort mặc định |
| Q02 | `q=tai%20nghe` | Kết quả khớp theo quy tắc full-text; dùng thứ tự relevance |
| Q03 | `q=Tai%20Nghe` | Kết quả theo chính sách chữ hoa/thường đã công bố |
| Q04 | `q=dien%20thoai` | Kết quả theo chính sách dấu tiếng Việt; không giả định khớp |
| Q05 | `q=` | `400 INVALID_QUERY` theo hợp đồng ví dụ |
| Q06 | `q` chỉ có whitespace | `400`, không trả toàn bộ catalog |
| F01 | `category=AUDIO&status=ACTIVE` | Chỉ trả sản phẩm đúng cả hai điều kiện |
| F02 | `minPrice=300000&maxPrice=1500000` | Giá đúng 300.000 và 1.500.000 **được bao gồm** |
| F03 | `minPrice=1500000&maxPrice=300000` | `400 INVALID_FILTER_COMBINATION` |
| F04 | `minPrice=abc` | `400 INVALID_FILTER` |
| F05 | `category=AUDIO&category=GAMING` | OR trong category theo hợp đồng |
| F06 | `sku=SKU-1024` | So khớp SKU chính xác; không full-text |
| C01 | `q=tai%20nghe&category=AUDIO&status=ACTIVE&minPrice=300000&maxPrice=1500000` | Chỉ `P-100` và `P-107` với dữ liệu mẫu và giả định tìm tất cả token |
| C02 | `q=tai%20nghe&category=GAMING` | Có thể trả `P-103`, không trả sản phẩm AUDIO |
| C03 | `q=bluetooth&category=AUDIO` | Áp dụng điều kiện full-text và filter, không chọn sản phẩm GAMING vì điểm cao |
| S01 | `sort=relevance` không có `q` | `400 INVALID_SORT` |
| S02 | `sort=price_asc` với giá bằng nhau | Thứ tự phụ `id ASC`, không lệ thuộc thứ tự DB |
| P01 | `limit=1` và còn kết quả | Có `nextCursor`, `hasMore=true` |
| P02 | Trang cuối | `nextCursor=null`, `hasMore=false` |
| P03 | Cursor bị sửa hoặc dùng với filter khác | `400 INVALID_CURSOR` theo hợp đồng |
| P04 | Sản phẩm được cập nhật giữa hai trang | Hành vi đúng cam kết snapshot/best-effort |
| E01 | Query hợp lệ nhưng không khớp | `200` và `data: []` |
| E02 | Search backend không khả dụng | Lỗi vận hành có cấu trúc, không trả “không có kết quả” |
| A01 | Caller không có quyền với sản phẩm | Không lộ record, count, facets hay highlight ngoài quyền |
| A02 | Query chứa cú pháp engine hoặc payload injection | Không thực thi như biểu thức tùy ý; validation và xử lý an toàn |

### 12.3. Kiểm thử mức độ liên quan nên tránh ràng buộc quá chặt

Với full-text, không nên viết bài test “`P-100` **luôn** đứng vị trí số 1” nếu hợp đồng không hứa một thuật toán ranking cố định. Thay vào đó:

- Kiểm tra một số tập **kết quả bắt buộc xuất hiện** theo quy tắc match đã công bố.
- Kiểm tra **filter luôn được tôn trọng**, dù document có relevance cao.
- Kiểm tra thứ tự nếu client yêu cầu `sort=price_asc`.
- Với ranking có chất lượng do sản phẩm cam kết, dùng tập truy vấn đánh giá relevance riêng, ngưỡng và bộ dữ liệu được kiểm soát.

Với dữ liệu nhạy cảm, còn cần kiểm thử quyền và tính nhất quán trước/sau khi sản phẩm bị ẩn hoặc đổi tenant; không chỉ test các trường hợp sản phẩm public.

## 13. Tình huống thực hành: thiết kế API tra cứu đơn giao

Một hệ thống giao vận có các tài nguyên `shipments` với `trackingCode`, `recipientName`, `status`, `carrierId`, `createdAt` và `deliveryCity`. Đối tác muốn:

1. Tìm gần đúng tên người nhận: “Nguyen An”.
2. Lấy **đúng** kiện có `trackingCode = SHP-9027`.
3. Liệt kê các kiện `status = IN_TRANSIT` được tạo trong ngày 27/11/2026 theo giờ UTC.
4. Kết hợp tìm tên với `carrierId` và `deliveryCity`.
5. Duyệt nhiều trang kết quả mà không lộ đơn của đối tác khác.

Hãy thiết kế các query parameter, quy tắc so khớp, sort và pagination. Một cách tiếp cận minh họa:

```text
GET /v1/shipments?q=Nguyen%20An
GET /v1/shipments?trackingCode=SHP-9027
GET /v1/shipments?status=IN_TRANSIT&createdFrom=2026-11-27T00:00:00Z&createdTo=2026-11-28T00:00:00Z
GET /v1/shipments?q=Nguyen%20An&carrierId=CAR-17&deliveryCity=HCM
```

Với filter ngày, hãy định nghĩa khoảng **nửa mở** `[createdFrom, createdTo)`, tức bao gồm đầu và **không bao gồm** cuối. Khoảng này tránh lỗi “23:59:59.999...” khi dữ liệu có độ chính xác thời gian khác nhau. Quy tắc nửa mở của bài tập **khác với khoảng giá đóng** trong hợp đồng sản phẩm, và chính vì thế mọi phép lọc cần được công bố rõ.

**Câu hỏi tự đánh giá:**

1. Tại sao `trackingCode` nên dùng so khớp chính xác thay vì mặc định tìm toàn văn?
2. Nếu không bật bỏ dấu tiếng Việt, tìm `Nguyen An` có bắt buộc khớp `Nguyễn An` không?
3. Nếu một kiện có trạng thái `DELIVERED`, nó có được xuất hiện trong tập lọc `IN_TRANSIT` vì tên rất liên quan không?
4. Khi chỉ mục tìm kiếm trễ 30 giây, client vừa tạo kiện có thể gặp hành vi gì với `GET /shipments/{id}` so với `q`?
5. Nếu một đối tác yêu cầu `carrierId` thuộc tenant khác, có thể dùng giá trị này để vượt quyền không?
6. Nếu trang 1 có 20 kết quả và trong lúc lấy trang 2 trạng thái nhiều kiện thay đổi, cursor có **tự bảo đảm** không bỏ sót kết quả không?

Gợi ý: định danh chính xác và bộ lọc có điều kiện cứng; full-text cho trường văn bản; quyền phải được thực thi cho cả kết quả và metadata; sự nhất quán giữa các trang phụ thuộc cam kết snapshot/cursor thực tế, không phải tên phương thức `GET`.

## 14. Checklist thiết kế hợp đồng tìm kiếm và lọc

1. **Tách ý định:** `q` tìm toàn văn, các thuộc tính như `status`, `category`, `sku` dùng bộ lọc có kiểu và phép toán rõ.
2. **Nêu phạm vi văn bản:** tìm ở trường nào, chuẩn hóa tiếng Việt/case/dấu ra sao, có phrase/fuzzy/synonym không.
3. **Nêu logic kết hợp:** cùng field OR hay AND, các field khác nhau kết hợp thế nào, trạng thái mặc định là gì.
4. **Giữ đơn vị và biên rõ ràng:** tiền VND, múi giờ, giới hạn đóng/nửa mở, quy tắc null/missing.
5. **Sắp xếp có hợp đồng:** sort mặc định, danh sách sort cho phép, relevance và khóa phụ khi bằng nhau.
6. **Phân trang an toàn:** limit tối đa, cursor opaque, gắn với query/quyền, hạn dùng và cam kết nhất quán.
7. **Trả response đầy đủ ngữ nghĩa:** `data`, metadata trang, kết quả rỗng với `200`; `totalCount`/facets nếu có phải giải thích độ chính xác.
8. **Validation nhất quán:** từ khóa rỗng, enum sai, khoảng giá đảo, sort không hợp lệ, cursor sai.
9. **Bảo vệ dữ liệu:** quyền theo tài nguyên, không lộ qua count/facets, không cho query engine DSL tùy ý, log/redact hợp lý.
10. **Cân nhắc vận hành:** độ tươi chỉ mục, độ trễ, quota, retry an toàn, các thay đổi ranking/analyzer và tương thích client.
11. **Kiểm thử kết hợp:** full-text riêng, filter riêng, đồng thời, trang tiếp, dữ liệu biến động và các trường hợp không có quyền.

## 15. Tổng kết

**Tìm kiếm toàn văn** trả lời “tài liệu nào liên quan đến nội dung tôi gõ?” thông qua phân tích văn bản, tập kết quả khớp và thường là **xếp hạng relevance**. **Lọc theo thuộc tính** trả lời “bản ghi nào thỏa những điều kiện được định nghĩa trên các trường có kiểu?” bằng các phép so sánh, tập giá trị và khoảng có ranh giới rõ ràng. Chúng **không thay thế nhau**: tìm kiếm không bảo đảm exact match, còn filter chính xác không tự hỗ trợ khả năng khám phá từ ngữ linh hoạt.

Trong một API tích hợp, có thể kết hợp hai cách truy vấn bằng **giao của tập kết quả text, filter và quyền truy cập**, sau đó sắp xếp và phân trang theo hợp đồng. Thiết kế tốt cần mô tả thêm **chuẩn hóa ngôn ngữ, giới hạn query, sort, cursor, độ tươi dữ liệu, mã lỗi, bảo mật và khả năng tương thích**. Khi những ranh giới này rõ ràng, bên tiêu thụ có thể tìm đúng dữ liệu, duyệt tập hợp ổn định theo mức cam kết và không phải phụ thuộc vào công cụ tìm kiếm hay cấu trúc lưu trữ nội bộ.
