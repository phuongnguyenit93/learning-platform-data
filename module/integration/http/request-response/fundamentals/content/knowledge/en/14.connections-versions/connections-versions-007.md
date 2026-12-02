# HPACK và QPACK: vai trò nén trường trong HTTP/2 và HTTP/3

Khi client gọi hàng chục endpoint của cùng một API, các request thường lặp đi lặp lại `:authority`, `accept`, `accept-language`, `user-agent`, `cookie` hoặc `authorization`. Việc gửi nguyên các chuỗi này ở mọi request có thể tốn nhiều byte, nhất là với những request có body rất nhỏ. **HPACK** trong HTTP/2 và **QPACK** trong HTTP/3 giải quyết một phần chi phí đó bằng cách **mã hóa/nén các trường HTTP (*header fields*)**.

Tuy nhiên, chúng **không nén JSON body thay cho `gzip`**, **không phải HTTP cache**, **không thay đổi ý nghĩa URL, method và status**, và **không bảo đảm mọi request sẽ nhanh hơn**. Điểm thú vị là HPACK và QPACK cùng hướng tới nén trường hiệu quả nhưng phải thiết kế khác nhau vì HTTP/2 truyền trên **một TCP byte stream**, còn HTTP/3 đặt các thông điệp trên **nhiều QUIC streams độc lập**.

Bài thuộc chương **Kết nối và phiên bản** của module **HTTP request–response fundamentals**. Để nối kiến thức với hành trình request–response đầy đủ, ta sẽ quan sát URL, method, status, fields, body, cache, redirect, content negotiation, proxy và lỗi truyền tải. Trọng tâm là biết **field nào được nén, bảng nén nằm ở đâu, phụ thuộc nào có thể khiến việc giải mã chờ đợi và cách đọc lỗi đúng tầng**.

## 1. Mục tiêu học tập

Sau bài học, bạn sẽ có thể:

1. Giải thích **vì sao nén header fields hữu ích** khi nhiều HTTP requests dùng chung một connection.
2. Phân biệt **header field**, **header field section**, **header block đã mã hóa**, **DATA/body**, **HTTP cache** và **TLS encryption**.
3. Mô tả **HPACK**: static table, dynamic table, indexed/literal representations, Huffman coding và ngữ cảnh encoder–decoder.
4. Hiểu vì sao HTTP/2 có thể sử dụng HPACK khi các header blocks có **thứ tự truyền/giải mã thống nhất trên một connection**.
5. Mô tả **QPACK** trong HTTP/3: static table, dynamic table, **encoder stream**, **decoder stream** và field sections trên request streams.
6. Giải thích **Required Insert Count**, **Base** và **blocked stream** khi field section tham chiếu entry chưa đến decoder.
7. Hiểu cách `SETTINGS_QPACK_MAX_TABLE_CAPACITY`, `SETTINGS_QPACK_BLOCKED_STREAMS` và decoder acknowledgments giới hạn phụ thuộc.
8. So sánh HPACK/QPACK về cơ chế truyền, lỗi, tài nguyên và các vấn đề bảo mật như compression side channel.
9. Phân tích đúng HTTP semantics qua proxy: method, pseudo-header, status, `ETag`/`304`, `Vary`, redirect và content negotiation.
10. Kiểm tra version/response với Java `HttpClient` và `curl` mà không nhầm output có header đã giải mã với wire bytes.

## 2. Một HTTP request nhỏ nhưng lặp nhiều metadata

Xét request JSON quen thuộc:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
User-Agent: ProductMobile/2.0
Authorization: Bearer <redacted>

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, max-age=30
ETag: "product42-v7"
Vary: Accept-Language

{"id":42}
```

Nếu client tiếp tục `GET /v1/products/43`, những field như `Host`, `Accept` và `User-Agent` có thể giữ nguyên. Trong HTTP/1.1, chúng thường vẫn được biểu diễn dưới dạng dòng văn bản ở mỗi request. HTTP/2/3 có cách biểu diễn tiết kiệm byte hơn bằng **tham chiếu các field phổ biến hoặc từng xuất hiện trong ngữ cảnh nén phù hợp**.

**Không dùng token thật trong ví dụ học tập.** `<redacted>` là placeholder; dữ liệu credential là thông tin nhạy cảm và cần chính sách riêng khi mã hóa/logging.

### 2.1. Nén trường chỉ là một lớp của request–response

```mermaid
flowchart TB
    A["HTTP semantics\nGET, URL, 200/404, Content-Type, ETag"] --> B["Header field section\nPseudo-headers + regular fields"]
    B --> C{"HTTP version?"}
    C --> D["HTTP/2\nHPACK"]
    C --> E["HTTP/3\nQPACK"]
    D --> F["HEADERS/CONTINUATION frames\nHTTP/2 streams trên TCP"]
    E --> G["HEADERS frames\nHTTP/3 streams trên QUIC"]
    A --> H["Representation body\nJSON, HTML, PDF, bytes"]
    H --> I["Content-Encoding nếu có\ngzip/br"]
    I --> F
    I --> G
```

Sơ đồ tách hai nhánh:

- **Header field compression:** HPACK/QPACK xử lý metadata của HTTP messages.
- **Content coding:** `gzip`/`br` xử lý representation body khi được thương lượng và sử dụng.

Một request có thể có **cả hai** cơ chế, hoặc chỉ một, hoặc không cơ chế nào.

## 3. Bốn khái niệm nền tảng

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Header field** | Một tên trường và giá trị theo HTTP semantics | `accept: application/json` |
| **Header field section** | Tập/chuỗi field của một message section, gồm pseudo-headers phù hợp | Request HEADERS của stream 1 |
| **Header compression context** | Trạng thái encoder/decoder, gồm dynamic table và các giới hạn | Các entry được thêm sau những field sections trước |
| **Encoded field block** | Cách biểu diễn compact của field section để truyền qua framing | HPACK/QPACK bytes trong HEADERS |

Không đồng nhất **field section** với một **frame**: field section có thể có nhiều fields, và ở HTTP/2 có thể chiếm HEADERS cộng CONTINUATION frames. Trên HTTP/3, HEADERS frame chứa field section được QPACK mã hóa, nhưng việc giải mã có thể còn phụ thuộc vào **QPACK encoder-stream instructions**.

### 3.1. Một field name có thể lặp với nhiều value

Ví dụ:

```text
Stream 1 request:
  :method = GET
  :authority = api.example.test
  accept = application/json
  accept-language = vi

Stream 3 request:
  :method = GET
  :authority = api.example.test
  accept = application/json
  accept-language = en
```

Không phải field nào cũng trùng hoàn toàn:

- `:method=GET` và `accept=application/json` có thể trùng.
- `accept-language` có **giá trị khác**, nên có thể cần encoding khác.
- `:path` thường khác giữa các tài nguyên.
- `authorization` có thể khác theo user và là thông tin nhạy cảm, không nên tham chiếu/indexing tùy tiện.

Nén trường làm giảm overhead biểu diễn, **không bỏ field đi về mặt HTTP semantics**. Server sau khi giải mã vẫn phải nhìn thấy thông tin chính xác cho từng request.

## 4. Vì sao HTTP/1.1 không có HPACK?

HTTP/1.1 biểu diễn request/status line và header fields bằng text:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Nó có cơ chế persistent connection và framing body, nhưng **không tích hợp HPACK hay QPACK**. Nếu bạn thấy response `Content-Encoding: gzip` ở HTTP/1.1, đó là nén **representation body** (ví dụ HTML/JSON) chứ không phải HPACK cho header fields.

HTTP/2 thay textual start line bằng pseudo-headers và binary framing; vì phải lặp nhiều header fields khi multiplexing, nó định nghĩa **HPACK**. HTTP/3 giữ HTTP semantics và nhiều khái niệm frame/stream nhưng dùng QUIC, nên chọn **QPACK** được thiết kế cho cách các QUIC streams có thể nhận dữ liệu theo tiến độ khác nhau.

### 4.1. Phiên bản được chọn theo từng chặng

```mermaid
flowchart LR
    B["Browser"] -->|"HTTP/3 + QPACK"| E["CDN Edge"]
    E -->|"HTTP/2 + HPACK"| G["Gateway"]
    G -->|"HTTP/1.1 text headers"| O["Origin"]
```

Ở kiến trúc này, **một request HTTP logic** có thể được **giải mã và mã hóa lại nhiều lần**:

1. CDN giải mã QPACK từ browser.
2. CDN chuyển message thành HTTP/2 tới gateway bằng HPACK.
3. Gateway chuyển thông điệp sang HTTP/1.1 cho origin.

Không có một **HPACK/QPACK dynamic table end-to-end** xuyên tất cả các proxy. Dynamic table thuộc ngữ cảnh kết nối/hướng truyền tương ứng.

## 5. HPACK là gì?

**HPACK** là cơ chế nén **header field sections** cho HTTP/2. Nó khai thác những field lặp lại bằng cách kết hợp:

- **Static table:** bảng field phổ biến được định nghĩa sẵn, giống nhau ở encoder và decoder.
- **Dynamic table:** bảng các field entries được bổ sung trong quá trình trao đổi theo cùng connection/hướng truyền.
- **Indexed representations:** tham chiếu field name/value đã nằm trong bảng.
- **Literal representations:** gửi tên/giá trị (hoặc phần giá trị) khi chưa có entry phù hợp.
- **Huffman coding:** một phương án mã hóa chuỗi để giảm kích thước trong những trường hợp hữu ích.
- **Kích thước bảng và quy tắc eviction:** tránh dynamic table tăng vô hạn.

HPACK được mô tả trong **RFC 7541**. Nó là phần của HTTP/2 framing ecosystem, không phải một HTTP method, status code hay header field có tên `HPACK`.

### 5.1. Static table

HPACK có một **static table** với các mục phổ biến như một số pseudo-header fields và regular header names/values. Encoder và decoder **đều biết bảng này từ đặc tả**, nên không cần gửi lại định nghĩa bảng qua mạng.

Ví dụ ở mức ý tưởng:

```text
Header field cần biểu diễn: :method = GET
=> HPACK có thể biểu diễn bằng một indexed static-table entry.

Header field cần biểu diễn: content-type = application/json
=> Có thể dùng tên từ bảng phù hợp + literal value,
   hoặc một cách mã hóa khác do encoder chọn.
```

**Không suy index number từ ví dụ text này**. Những chỉ số, quy tắc đánh dấu và byte thực cần bộ giải mã HPACK tuân đặc tả; đây chỉ là diễn giải logic.

### 5.2. Dynamic table

Dynamic table chứa các entry được encoder chọn đưa vào ngữ cảnh để những header blocks **sau đó** có thể tham chiếu:

```text
Header section A:
  :authority = api.example.test
  accept = application/json
  x-client-version = 2.0

Encoder có thể chọn lập chỉ mục một số entries phù hợp.

Header section B:
  :authority = api.example.test
  accept = application/json
  x-client-version = 2.0

Có thể tham chiếu entry đã biết, giảm bytes truyền.
```

Có chữ “có thể” vì **không bắt buộc encoder phải index mọi header**. Nó có thể chọn static-table references, literal without indexing, hoặc hạn chế index các field thay đổi liên tục và nhạy cảm.

### 5.3. Kích thước một dynamic table entry

Một entry có chi phí quản lý không chỉ bằng số byte text:

```text
Entry size trong mô hình HPACK:
  32 + byte_length(field_name) + byte_length(field_value)
```

Phần **32 byte overhead** dùng cho accounting theo đặc tả. Nếu entry vượt khả năng của bảng, encoder/decoder xử lý theo quy tắc capacity/eviction; không thể cứ thêm vô hạn.

**Chú ý:** đây là cách tính kích thước **dynamic table entry**, không phải `Content-Length` của HTTP body hay dung lượng HTTP cache.

### 5.4. Eviction và vòng đời bảng

Bảng động hoạt động theo chính sách kích thước và loại bỏ entry cũ khi cần:

```mermaid
flowchart TD
    A["Encoder muốn thêm field entry"] --> B{"Entry phù hợp capacity?"}
    B -->|"Không"| X["Không thể giữ entry đó trong bảng theo quy tắc"]
    B -->|"Có"| C{"Bảng còn chỗ?"}
    C -->|"Có"| D["Thêm entry"]
    C -->|"Không"| E["Evict entry cũ theo quy tắc"]
    E --> D
    D --> F["Header blocks sau có thể tham chiếu entry"]
```

Điều cần nhớ:

- Entry có thể tồn tại qua **nhiều HTTP requests** trên cùng connection/hướng.
- Entry có thể bị evict khi bảng cần chỗ.
- Một connection mới có **ngữ cảnh nén mới**; không được coi bảng cũ đã tự chuyển sang connection mới.
- Dynamic table là **công cụ nén**, không phải cơ chế duy trì user session hay HTTP response cache.

## 6. HPACK encoding: indexed, literal và never-indexed

Một HPACK encoder có nhiều cách biểu diễn một field.

### 6.1. Indexed field

Khi một field name/value đầy đủ đã có entry phù hợp trong bảng, encoder có thể phát **tham chiếu theo index**. Thay vì gửi lại tên và giá trị dưới dạng raw strings, nó gửi cách biểu diễn ngắn hơn.

```text
Trước:
  :method = GET

Mô hình encoded:
  INDEX(static-table entry cho :method=GET)

Sau giải mã:
  :method = GET
```

Đây là pseudocode để học, **không phải HPACK wire syntax**.

### 6.2. Literal với indexing

Khi một field có thể được lặp ở những request sau, encoder có thể **gửi literal name/value và thêm entry vào dynamic table**. Decoder thực hiện cập nhật tương ứng khi giải mã, giữ hai phía đồng bộ.

```text
Field: x-client-version = 2.0
Encoder: literal with incremental indexing
Decoder: khôi phục field + cập nhật dynamic table

Header section kế tiếp:
Encoder: có thể tham chiếu dynamic entry đó
```

Việc index trường custom như `x-client-version` chỉ là ví dụ. Trong production, việc field có nên index hay không phụ thuộc tần suất lặp, kích thước, độ biến thiên và bảo mật.

### 6.3. Literal không indexing

Một số field ít lặp hoặc không muốn lưu vào bảng có thể được mã hóa dạng literal **without indexing**. Nó vẫn được truyền và khôi phục ở decoder, nhưng không tạo một dynamic entry dùng cho tương lai theo cơ chế đó.

### 6.4. Never indexed và thông tin nhạy cảm

HPACK có dạng literal **never indexed**, giúp chỉ ra rằng field không nên được tái mã hóa có indexing ở những bước trung gian tương ứng. Điều này hữu ích khi dữ liệu nhạy cảm có thể gây rủi ro nếu đi vào bảng nén dùng chung.

```text
Authorization: Bearer <redacted>

Mục tiêu thiết kế:
  Tránh đưa secret vào dynamic table để dùng lại về sau.
  Cân nhắc hình thức never-indexed/literal an toàn.

Không đồng nghĩa:
  Secret tự được mã hóa end-to-end.
  Không tồn tại mọi compression side channel.
  Không cần TLS hoặc chính sách tránh ghi log.
```

**Never indexed không phải magic privacy switch.** Nó giảm một số rủi ro tham chiếu/indexing nhưng **không thay TLS, giới hạn dữ liệu và kiểm soát side channel theo threat model**.

### 6.5. Huffman coding

HPACK có cơ chế Huffman để mã hóa các chuỗi khi có lợi. Huffman ở đây là **cách mã hóa ký tự của tên/giá trị field trong header block**, không có nghĩa server sẽ tự động nén JSON response body.

Encoder được phép chọn cách biểu diễn phù hợp; không kết luận một field “đã Huffman” chỉ từ việc request chạy trên HTTP/2.

## 7. HPACK có trạng thái theo connection và chiều truyền

Một HTTP/2 connection truyền dữ liệu **hai chiều**. Mỗi chiều header compression có **ngữ cảnh encoder–decoder riêng**, bởi client và server có thể gửi những tập headers khác nhau.

```mermaid
flowchart LR
    CE["Client encoder\nBảng cho chiều C→S"] -->|"HPACK header blocks"| SD["Server decoder\nBảng tương ứng C→S"]
    SE["Server encoder\nBảng cho chiều S→C"] -->|"HPACK header blocks"| CD["Client decoder\nBảng tương ứng S→C"]
```

Không có một bảng động duy nhất “chung cho mọi hướng” mà cả client lẫn server cùng ghi lẫn lộn. Có ngữ cảnh cho request headers theo một chiều và response headers theo chiều ngược, mỗi chiều với trạng thái phù hợp.

### 7.1. Đồng bộ trạng thái qua thứ tự header blocks

Ở HTTP/2, các frames của nhiều streams cùng đi trên **một TCP byte stream có thứ tự**. Các header blocks được nhận/giải mã theo thứ tự áp dụng trên connection. Nếu encoder thêm entry trong một header block và tham chiếu nó ở header block sau, decoder có thể xây bảng tương ứng theo trình tự.

```mermaid
sequenceDiagram
    participant C as HTTP/2 Encoder
    participant S as HTTP/2 Decoder

    Note over C,S: Một hướng của một TCP connection
    C->>S: Stream 1 HEADERS: literal + indexing entry A
    Note over S: Decode và cập nhật dynamic table A
    C->>S: Stream 3 HEADERS: index tham chiếu A
    Note over S: Đã có A nên khôi phục header field
```

Ví dụ logic cho thấy HPACK dựa vào **thứ tự đồng bộ trạng thái**. Không đồng nghĩa mỗi request phải chờ **final response** của request trước: HTTP/2 vẫn multiplex requests và responses bằng stream IDs.

### 7.2. HTTP/2 HEADERS và CONTINUATION

Một header block có thể cần nhiều frames:

```text
Stream 1:
  HEADERS (chứa phần đầu header block, chưa END_HEADERS)
  CONTINUATION (phần tiếp)
  CONTINUATION (phần cuối, END_HEADERS)
```

Trong HTTP/2, khi header block còn dang dở, các CONTINUATION frames cần thiết phải xuất hiện **liên tục theo quy tắc**; không chèn DATA của stream khác giữa một chuỗi chưa kết thúc `END_HEADERS`.

Điều đó giúp decoder tiếp nhận header blocks theo trình tự rõ ràng, dù các **streams** vẫn có thể multiplex ở những thời điểm hợp lệ.

### 7.3. HEADERS khác DATA

```text
HTTP/2 request stream 1:
  HEADERS (HPACK field section)    :method GET, :path /v1/products/42
  END_STREAM cho chiều request không body

HTTP/2 response stream 1:
  HEADERS (HPACK field section)    :status 200, content-type application/json
  DATA                             {"id":42}
  END_STREAM
```

Đừng đọc bytes của DATA bằng HPACK decoder. **Header compression chỉ áp dụng field section**, không phải message body.

## 8. Giới hạn của HPACK: table size, header size và CPU

### 8.1. SETTINGS_HEADER_TABLE_SIZE

HTTP/2 có `SETTINGS_HEADER_TABLE_SIZE` để thông báo **giới hạn kích thước dynamic table của peer theo quy tắc**. Giá trị mặc định thường được đặc tả là **4096 octets** trước khi áp các SETTINGS thay đổi; giá trị dùng thực tế có thể khác theo cấu hình và hướng.

Bảng càng lớn **không mặc nhiên càng nhanh**:

- Có thể tận dụng nhiều entries lặp.
- Tốn thêm memory.
- Có chi phí duy trì/evict và xử lý.
- Các field thay đổi liên tục có thể làm bảng “thrash”, giảm hiệu quả nén.
- Trường nhạy cảm cần cách biểu diễn thận trọng, không nên “index tất cả để tiết kiệm byte”.

### 8.2. Nén nhỏ không có nghĩa header section ít field

Một header block đã mã hóa có thể **rất ngắn** vì tham chiếu bảng, nhưng khi giải mã có thể trở thành **nhiều fields hoặc giá trị dài**. Server phải áp giới hạn tài nguyên đối với **header list đã giải mã**, không chỉ nhìn số byte nén trên wire.

Các giới hạn liên quan gồm:

- Maximum field section/header list size theo HTTP version/stack.
- Số lượng fields.
- Kích thước tên/giá trị.
- CPU giải mã và memory cấp phát.
- Header count/metadata policy tại CDN, gateway và origin.

Response `431 Request Header Fields Too Large` có thể được dùng khi server thực sự tạo HTTP response cho request có trường quá lớn, nhưng một số lỗi protocol/framing cũng có thể dẫn đến stream/connection error **không có status HTTP**.

### 8.3. Kích thước trên wire khác chi phí xử lý ứng dụng

Nén header giúp giảm **bytes truyền** nhưng server vẫn cần:

1. Giải mã header block.
2. Xác minh pseudo-headers và field syntax.
3. Xác thực, phân quyền, route.
4. Chọn content negotiation/cache policy.
5. Xử lý business logic và trả response.

HPACK không xóa chi phí kiểm tra authorization, deserialize body hay query database.

## 9. Tại sao HTTP/3 cần QPACK thay vì giữ nguyên HPACK?

HTTP/3 chạy trên **QUIC qua UDP** và dùng nhiều QUIC streams. QUIC cho phép dữ liệu của một stream được giao lên ứng dụng **độc lập hơn** so với dữ liệu thuộc stream khác, dù chúng chia sẻ một QUIC connection và congestion control.

Nếu dùng một cơ chế header compression dựa hoàn toàn vào “header block A luôn phải được giải mã trước header block B” qua những streams độc lập, có thể xuất hiện tình huống:

- Request B tới trước request A vì các QUIC streams tiến triển khác nhau.
- B tham chiếu dynamic entry mà decoder chỉ biết sau khi xử lý A.
- B phải chờ A, vô tình đưa một dạng **head-of-line blocking ở tầng nén header** trở lại HTTP/3.

**QPACK** được thiết kế để phù hợp việc header sections và các cập nhật bảng có thể đến **không cùng thứ tự trên các QUIC streams**. Nó tách thông tin cập nhật dynamic table khỏi các HEADERS field sections bằng **encoder stream riêng**, kèm cơ chế xác nhận/giới hạn phụ thuộc.

QPACK được mô tả trong **RFC 9204**. QPACK và HPACK không phải hai tên cho cùng một byte format: **chúng khác cơ chế đồng bộ, bảng static và wire representation**.

### 9.1. Đường truyền thay đổi

```mermaid
flowchart TB
    H["HTTP semantics như nhau\nGET, :status, ETag, body"] --> V{"Phiên bản"}
    V --> A["HTTP/2: HPACK"]
    A --> T["HEADERS/CONTINUATION\nMột TCP byte stream"]
    V --> B["HTTP/3: QPACK"]
    B --> Q["HTTP/3 HEADERS frames trên QUIC request streams"]
    B --> E["QPACK encoder stream\nCập nhật bảng"]
    B --> D["QPACK decoder stream\nACK/feedback"]
    Q --> U["QUIC trên UDP"]
    E --> U
    D --> U
```

HTTP/3 có HEADERS frames, nhưng **không dùng HTTP/2 CONTINUATION frames** cho header blocks theo cách cũ. Một HTTP/3 HEADERS frame chứa QPACK-encoded field section; decoder có thể cần đợi dữ liệu bảng tương ứng.

## 10. QPACK: ba thành phần vận hành

QPACK dựa trên:

1. **Static table** của QPACK: tập field phổ biến được định nghĩa sẵn, encoder/decoder đều biết.
2. **Dynamic table**: field entries có thể được thêm/nhân bản và tham chiếu để giảm bytes header sections sau.
3. **Hai unidirectional streams chuyên dụng** cho mỗi hướng nén: **encoder stream** gửi lệnh quản lý bảng và **decoder stream** gửi phản hồi liên quan header sections/table state.

### 10.1. Static table của QPACK

QPACK có **static table riêng**, không thể áp index values của HPACK sang QPACK. Nó chứa các entry phổ biến cho HTTP/3 như pseudo-headers và regular header values thường gặp.

```text
Ví dụ ý tưởng:
  :method = GET
  :status = 200
  content-type = application/json

QPACK encoder có thể dùng static-table references
nếu entry tương ứng tồn tại, hoặc mã hóa literal phù hợp.
```

Không cần gửi dynamic-table update để dùng static table. Vì thế static references thường hữu ích khi muốn **tránh phụ thuộc vào lệnh chưa tới decoder**.

### 10.2. Dynamic table của QPACK

Tương tự về mục tiêu, dynamic table lưu entries có thể được tham chiếu lại. Tuy nhiên, QPACK gửi **các instruction cập nhật bảng trên encoder stream**, không chỉ ngầm cập nhật bảng theo thứ tự giải mã header blocks như HPACK.

Đây là khác biệt kiến trúc quan trọng.

### 10.3. Encoder stream

Một endpoint gửi **encoder instructions** trên một **unidirectional QUIC stream riêng** tới phía nhận. Các instruction có thể thực hiện:

- Thêm field entry bằng **name reference**.
- Thêm entry với **literal name**.
- **Duplicate** một dynamic table entry.
- **Set Dynamic Table Capacity** phù hợp với giới hạn đã thương lượng.

Encoder stream **không mang HTTP response JSON** và không phải QUIC request stream.

### 10.4. Decoder stream

Phía giải mã dùng một **unidirectional QUIC stream theo chiều ngược** để phản hồi cho encoder, ví dụ:

- **Section Acknowledgment:** báo field section đã giải mã được theo quy tắc.
- **Stream Cancellation:** báo việc field section/stream tương ứng bị hủy và có thể giải phóng tham chiếu.
- **Insert Count Increment:** cho encoder biết tiến độ những dynamic table inserts đã nhận/áp dụng.

Feedback giúp encoder theo dõi decoder có thể tham chiếu các entries nào và quản lý eviction, blocked-stream budget phù hợp.

### 10.5. Mỗi hướng có bộ encoder/decoder riêng

```mermaid
flowchart LR
    CE["Client QPACK encoder"] -->|"Encoder stream C→S"| SD["Server QPACK decoder"]
    SD -->|"Decoder stream S→C: ACK/cancel/increment"| CE
    SE["Server QPACK encoder"] -->|"Encoder stream S→C"| CD["Client QPACK decoder"]
    CD -->|"Decoder stream C→S: ACK/cancel/increment"| SE
```

Client có encoder để nén **request field sections** và decoder để giải nén **response field sections**. Server có vai trò ngược lại. Những ngữ cảnh này **không chia một bảng động toàn cục cho tất cả user hoặc tất cả connections**.

## 11. QPACK field section được gửi trên HTTP/3 request stream

Một HTTP/3 request thông thường có thể chứa:

```text
HTTP/3 request stream:
  HEADERS frame:
    QPACK-encoded field section
    :method    GET
    :scheme    https
    :authority api.example.test
    :path      /v1/products/42
    accept     application/json

  DATA frames nếu request có body
```

Một HTTP/3 response tương ứng:

```text
Cùng HTTP/3 request stream:
  HEADERS frame:
    QPACK-encoded field section
    :status       200
    content-type  application/json

  DATA frame:
    {"id":42}

  Kết thúc stream theo HTTP/3/QUIC rules.
```

Các field names/values hiển thị ở đây là **dạng logic sau giải mã**. QPACK field section thực tế là bytes được mã hóa, không phải các dòng văn bản với dấu `:` gửi nguyên qua UDP.

### 11.1. Field section có thể chỉ dùng static/literal

Một encoder có thể chọn **không tham chiếu dynamic entries**:

```text
HEADERS on stream 0 (mô hình request stream):
  static reference   :method=GET
  literal            :authority=api.example.test
  literal            :path=/v1/products/42
  static/literal     accept=application/json

Decoder có đủ thông tin để xử lý mà không chờ dynamic inserts.
```

Các giá trị “stream 0” ở đây là ký hiệu **QUIC stream minh họa**, không phải HTTP/2 stream 0 dành cho connection frames. QUIC stream IDs có cách đánh số riêng; không áp quy tắc “HTTP/2 stream 0 không mang request” sang QUIC một cách máy móc.

### 11.2. Field section tham chiếu dynamic table

Khi một field section tham chiếu entry động:

```text
Encoder stream:
  INSERT entry A: :authority = api.example.test

HTTP/3 request stream:
  HEADERS: reference dynamic entry A
```

Decoder phải có entry A trước khi có thể khôi phục field đó. Nếu HEADERS đến **trước** instruction tạo A, decoder sẽ cần **chờ** theo quy tắc QPACK. Đây là nguồn gốc của **QPACK blocked stream**.

## 12. Required Insert Count và Base: ý nghĩa cần hiểu

QPACK field section có **prefix** để decoder biết thông tin cần thiết khi diễn giải dynamic references, đặc biệt là:

- **Required Insert Count:** số lượng insert mà decoder phải nắm được để giải mã field section có tham chiếu dynamic entries.
- **Base:** mốc tham chiếu để diễn giải các index tương đối của dynamic table trong field section.

Các giá trị thực tế được mã hóa theo QPACK rules, gồm những phép biến đổi và giới hạn cần thiết; bài học này tập trung ý nghĩa, **không giả lập raw wire bytes**.

### 12.1. Vì sao Required Insert Count quan trọng?

```text
Decoder đã biết dynamic entries sau 5 inserts.

Một HEADERS field section cần entry thuộc insert #7:
  Required Insert Count tương ứng vượt trạng thái đang biết.

=> Chưa giải mã được đầy đủ field section.
=> Đợi encoder-stream instructions còn thiếu,
   trong giới hạn cấu hình blocked streams.
```

Không thể bỏ qua entry chưa biết rồi route request với `:authority` thiếu dữ liệu: việc đó có thể làm sai tài nguyên, sai phân quyền hoặc tạo parsing ambiguity.

### 12.2. Base không phải HTTP base URL

Tên **Base** trong QPACK **không phải** base URL của HTML, scheme/authority của request hoặc `Content-Base` trong hệ thống ứng dụng. Nó là mốc dùng để tính các dynamic-table references tương đối trong header field section.

Phân biệt:

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| QPACK **Base** | Mốc giải mã dynamic table indices |
| URL scheme | `http`/`https` của target URI |
| URI authority | Host/port của tài nguyên |
| `:path` | Path và query của request |
| Required Insert Count | Mức dynamic table insert cần có để giải mã |

### 12.3. Không tự tính index bằng số thứ tự request

Không phải request thứ hai thì QPACK index bằng 2; không phải stream ID 5 nghĩa là đã có năm dynamic inserts. **Stream IDs**, **insert counts** và **HTTP request IDs** là những không gian định danh độc lập.

## 13. Một tình huống QPACK blocked stream: vì sao nó xảy ra?

Giả sử client gửi hai QUIC streams liên quan cùng authority. Encoder quyết định thêm entry động A rồi tham chiếu nó trong một HEADERS field section.

```mermaid
sequenceDiagram
    participant CE as Client QPACK encoder
    participant ES as QUIC encoder stream C→S
    participant RS as QUIC request stream C→S
    participant SD as Server QPACK decoder

    CE->>ES: INSERT A (:authority=api.example.test)
    CE->>RS: HEADERS field section tham chiếu A
    Note over RS,SD: HEADERS tới trước instruction INSERT A
    RS->>SD: Field section cần dynamic entry A
    Note over SD: Chưa biết A → stream bị blocked cho tới khi có entry
    ES->>SD: INSERT A tới và được xử lý
    Note over SD: Field section có thể giải mã tiếp
    SD-->>CE: Section Acknowledgment qua decoder stream
```

Sơ đồ này **không diễn đạt chính xác thứ tự packet thật**. Nó minh họa rằng encoder-stream data và request-stream data có thể đến decoder theo tiến độ khác nhau trong QUIC, nên HEADERS có thể cần chờ cập nhật bảng.

**Blocked stream** ở đây có nghĩa **QPACK decoder chưa thể giải mã field section của stream đó**. Nó không đồng nghĩa:

- Database chậm.
- Gateway đã trả HTTP `504`.
- TCP-level HOL trên một byte stream.
- Tất cả QUIC streams cùng bị kẹt.
- Ứng dụng bị deadlock vĩnh viễn.

Nếu cập nhật bảng tới kịp thời và các giới hạn cho phép, decoder tiếp tục bình thường.

## 14. QPACK giảm phụ thuộc bằng nhiều lựa chọn encoding

QPACK không cố nén cực đại bằng mọi giá. Encoder có thể cân bằng **compression ratio**, **nguy cơ chờ**, **băng thông** và **tài nguyên**.

### 14.1. Dùng static table hoặc literal

Khi không muốn tạo phụ thuộc động, có thể mã hóa một số field bằng **static reference** hoặc **literal**. Field section đó dễ giải mã hơn vì không phải đợi một dynamic table entry chưa đến.

### 14.2. Chỉ tham chiếu entries decoder đã biết

Encoder có thể chọn các dynamic entries mà nó đã có đủ thông tin xác nhận rằng decoder nắm được, giảm nguy cơ blocked stream.

### 14.3. Giới hạn số streams có thể bị blocked

HTTP/3/QPACK có `SETTINGS_QPACK_BLOCKED_STREAMS`. Nó thông báo mức tối đa của các streams có thể bị blocked do tham chiếu dynamic entries chưa được decoder biết theo cơ chế QPACK.

**Giá trị mặc định khi không quảng bá là 0** theo quy tắc. Điều này có nghĩa encoder không được tạo các phụ thuộc làm xuất hiện blocked streams vượt giới hạn. Khi peer quảng bá giới hạn lớn hơn, encoder có thể tận dụng dynamic referencing tích cực hơn trong phạm vi cho phép.

### 14.4. Điều kiện dùng dynamic table

`SETTINGS_QPACK_MAX_TABLE_CAPACITY` thông báo giới hạn dynamic table capacity phía decoder có thể hỗ trợ. Nếu không có SETTINGS cho phép dynamic table capacity, **giới hạn mặc định là 0**.

Điều đó không có nghĩa HTTP/3 không có nén header: **QPACK vẫn có static table và các cách literal**. Nó chỉ giới hạn khả năng dùng **dynamic table** khi chưa được cấp capacity.

### 14.5. Ba tình huống chọn chiến lược

| Tình huống | Lựa chọn khả dĩ | Đánh đổi |
| --- | --- | --- |
| Request đầu, nhiều field chưa lặp | Static + literal | Ít phụ thuộc, có thể tốn bytes hơn |
| Một authority và client metadata lặp nhiều | Dynamic entries thích hợp | Tiết kiệm bytes về sau, cần table state |
| Mạng có packet loss, yêu cầu latency thấp | Hạn chế refs chưa được xác nhận | Ít blocked streams, có thể giảm compression ratio |
| Field nhạy cảm/biến thiên mạnh | Literal/never-indexed policy thích hợp | Tránh lưu secret, có thể mất một phần lợi ích nén |
| Decoder dynamic capacity = 0 | Static/literal | Không dùng dynamic table |
| Max blocked streams = 0 | Không tạo blocked refs | Phụ thuộc ACK/known state hoặc static/literal |

**Không có một cấu hình phù hợp mọi tải.** Tối ưu cho HTML nhiều header fields có thể khác với API có request body nhỏ và mức mất gói cao.

## 15. Decoder acknowledgments và eviction trong QPACK

Một encoder gửi dynamic entries cần biết khi nào nó có thể **xóa/evict** hoặc tái sử dụng bộ nhớ mà không làm những field sections đang outstanding mất tham chiếu cần thiết.

### 15.1. Section Acknowledgment

Khi một field section được decoder xử lý theo quy tắc, decoder có thể gửi **Section Acknowledgment** trên decoder stream. Encoder dùng phản hồi để theo dõi tham chiếu và trạng thái outstanding.

### 15.2. Stream Cancellation

Nếu request/response stream bị hủy, decoder có thể gửi **Stream Cancellation** để giúp encoder biết những tham chiếu liên quan không còn cần giữ theo tình huống đó.

### 15.3. Insert Count Increment

Thông tin **Insert Count Increment** cho phép encoder biết tiến triển áp dụng dynamic table inserts ở decoder, hỗ trợ quyết định referencing và blocked-stream budget.

```mermaid
sequenceDiagram
    participant E as QPACK encoder
    participant D as QPACK decoder

    E->>D: Encoder stream: Insert entry A
    E->>D: Request stream: HEADERS tham chiếu A
    D-->>E: Decoder stream: Insert Count Increment (khi phù hợp)
    D-->>E: Decoder stream: Section Acknowledgment
    Note over E: Có thông tin để quản lý refs/eviction
```

Sơ đồ là minh họa. **Không bắt buộc mỗi insert tương ứng đúng một ACK riêng**, hoặc mọi sequence diễn ra theo thứ tự giản lược này. Encoder/decoder thực tế tuân cơ chế QPACK về known received count, acknowledgments và trạng thái tham chiếu.

### 15.4. Không xóa entry đang cần cho field section chưa hoàn tất

Dynamic table entries có thể bị evict để giải phóng capacity, nhưng encoder phải quản lý những entries còn được các field sections outstanding tham chiếu. Nếu làm mất entry cần giải mã trước khi decoder xử lý, QPACK state bị sai và có thể gây lỗi giao thức.

## 16. HPACK và QPACK: bảng so sánh trọng tâm

| Tiêu chí | HPACK (HTTP/2) | QPACK (HTTP/3) |
| --- | --- | --- |
| Giao thức sử dụng | HTTP/2 | HTTP/3 |
| Transport nền | TCP (thường TLS nếu HTTPS) | QUIC trên UDP, TLS 1.3 tích hợp |
| Chuyên nén | Header field sections | Header field sections |
| Body JSON/PDF | **Không nén trực tiếp** | **Không nén trực tiếp** |
| Static table | Có, bảng HPACK riêng | Có, bảng QPACK riêng |
| Dynamic table | Có | Có nếu được cấp capacity |
| Ngữ cảnh | Theo connection và chiều | Theo QUIC connection và chiều |
| Header data | HEADERS/CONTINUATION frames | HTTP/3 HEADERS frames |
| Cập nhật bảng | Trong dòng mã hóa header blocks có thứ tự | Trên **QPACK encoder stream** riêng |
| Phản hồi trạng thái decoder | Không có decoder stream như QPACK | **QPACK decoder stream** riêng |
| Vấn đề thứ tự | Header blocks giải mã tuần tự theo connection | Header section có thể đến trước dynamic inserts |
| Bảo vệ blocking do bảng | Dựa thứ tự ordered TCP/HPACK state | Required Insert Count, settings, feedback, blocked-stream limit |
| Chiến lược tránh phụ thuộc | Literal/static hoặc điều chỉnh indexing | Static/literal hoặc chỉ tham chiếu entries đã biết |
| Lỗi | HPACK/HTTP/2 protocol/compression errors | QPACK decoder/encoder stream errors, blocked dependencies |
| Điểm giống | Giảm bytes metadata khi fields lặp | Giảm bytes metadata khi fields lặp |

**Không hoán đổi HPACK-encoded bytes và QPACK-encoded bytes.** Proxy nối HTTP/2 với HTTP/3 phải giải mã HTTP message fields và mã hóa lại theo protocol của từng chặng.

## 17. Compression ratio không phải chỉ số hiệu năng duy nhất

Một nhóm request nhỏ có thể tiết kiệm đáng kể header bytes, nhưng **latency** không chỉ bằng lượng byte metadata:

```text
Tổng thời gian cảm nhận ≈
  thiết lập kết nối (nếu có)
+ thời gian truyền request / header / body
+ thời gian chờ giải mã nén (nếu có blocked dependency)
+ route / auth / cache / business logic
+ thời gian gửi response / body
+ mất gói, retry, queue, flow/congestion control
```

Đây là mô hình phân tích, **không phải một công thức đo thời gian chính xác**; một số giai đoạn có thể chồng lấn.

### 17.1. Khi nén header có giá trị cao

- Nhiều requests tới cùng authority.
- Các fields như `accept`, `user-agent`, `content-type` lặp lại.
- Request/response body nhỏ, khiến metadata chiếm tỷ trọng lớn.
- Mạng có bandwidth hạn chế; giảm bytes có ích.
- Connection được tái sử dụng đủ lâu để dynamic table có ích.

### 17.2. Khi nén ít lợi ích hoặc có chi phí

- Connection mở xong chỉ gửi một request rồi đóng.
- Header fields thay đổi rất nhiều, ít entry lặp.
- Nhiều fields nhạy cảm phải hạn chế indexing.
- Server decoder bị giới hạn capacity hoặc blocked streams.
- QPACK phụ thuộc dynamic inserts chưa tới, làm HEADERS chờ.
- CPU/memory giải mã header hoặc quá nhiều fields trở thành bottleneck.
- Body rất lớn hoặc database query chiếm phần lớn latency.

**HPACK/QPACK không thay việc tối ưu query, cache key, request body size và retry policy.**

## 18. Bảo mật: nén trường có thể tạo side channel

Header compression giảm bytes trên wire, nhưng việc **độ dài thông điệp thay đổi tùy dữ liệu bí mật** có thể tiết lộ thông tin trong một số threat models. Đây là một họ rủi ro gọi chung là **compression side channel**.

### 18.1. Vì sao có nguy cơ?

Giả sử attacker có cách điều khiển một phần giá trị field hoặc gửi requests có metadata biến thiên, đồng thời quan sát độ dài/đặc tính truyền dưới các điều kiện phù hợp. Nếu secret và dữ liệu attacker kiểm soát tác động tới trạng thái nén chung, **chênh lệch kích thước** có thể cung cấp tín hiệu rò rỉ.

Không phải **mọi** hệ thống dùng HPACK/QPACK đều có một lỗ hổng khai thác được, nhưng encoder cần tính đến ranh giới tin cậy, mức độ quan sát và loại field.

### 18.2. Thực hành an toàn

- **Không index tùy tiện secrets** như `authorization`, session cookies, API keys.
- Dùng cách biểu diễn **never indexed**/literal phù hợp khi thiết kế HTTP stack hỗ trợ.
- Tách ngữ cảnh nén/connections khi ranh giới security yêu cầu; không coi shared compression context là chỗ chia sẻ session.
- Giới hạn field count, field list size, dynamic table memory, blocked streams và decoder CPU.
- Dùng TLS/QUIC security phù hợp, nhưng hiểu **mã hóa không xóa side channel do độ dài**.
- Không đưa token/secret vào query string, logs, traces hoặc các test công khai.
- Tránh ghép dữ liệu attacker kiểm soát với secret vào cùng một giá trị field nếu không có lý do/biện pháp kiểm soát.
- Cập nhật HTTP libraries và reverse proxies để xử lý các trường hợp protocol malformed và nén không hợp lệ.

### 18.3. Phân biệt an toàn transport, HTTP và nghiệp vụ

| Lớp | Mục tiêu | Không thay thế |
| --- | --- | --- |
| TLS/QUIC | Bảo vệ kênh truyền, xác thực endpoint theo chính sách | Authorization từng resource |
| HPACK/QPACK policies | Giảm overhead, hạn chế nén secret/side channel | Encryption, session management |
| HTTP parser/limits | Từ chối malformed fields, ngăn lạm dụng tài nguyên | Business validation |
| Authentication/authorization | Xác định ai được làm gì với tài nguyên | Connection/stream ID |
| Idempotency key | Tránh lặp side effect theo hợp đồng API | Compression và transport |

## 19. Header compression và lỗi: đọc đúng tầng

Một request HTTP/2 hoặc HTTP/3 có thể thất bại **trước khi ứng dụng nhìn thấy headers đã giải mã**.

### 19.1. HTTP/2: lỗi HPACK/compression

Nếu decoder HPACK không thể giải mã một header block hợp lệ vì encoded data hoặc dynamic state bất nhất, peer có thể báo **HTTP/2 compression/protocol error** theo quy tắc. Lỗi này **không phải tự động một response `400`**, bởi có thể chưa xây được HTTP message hợp lệ.

Người triển khai cần phân biệt:

- **Encoded header block bị lỗi** → xử lý tại protocol decoder.
- **Headers giải mã được nhưng pseudo-header sai quy tắc** → malformed HTTP/2 message/stream error theo trường hợp.
- **Request hợp lệ nhưng JSON body lỗi** → application có thể trả HTTP `400`.
- **Request hợp lệ nhưng không có tài nguyên** → application có thể trả HTTP `404`.

### 19.2. HTTP/3: lỗi QPACK hoặc blocked dependency

Ở QPACK, có thể gặp:

- **Encoder stream error:** lệnh cập nhật bảng từ phía encoder không hợp lệ hoặc vi phạm giới hạn.
- **Decoder stream error:** feedback từ decoder không hợp lệ.
- **Decompression failure:** field section không thể được giải mã hợp lệ.
- **Stream tạm blocked:** chưa đủ dynamic inserts, **chưa hẳn là một lỗi**.
- **Connection error nghiêm trọng:** có thể ảnh hưởng nhiều request streams.

Không đánh đồng blocked stream với HTTP status `504 Gateway Timeout`. `504` là **HTTP response** do gateway tạo khi không nhận upstream response kịp thời; còn QPACK blocked là trạng thái giải mã field section ở giao thức.

### 19.3. HTTP status khác error code của framing

| Quan sát | Có HTTP response status? | Diễn giải |
| --- | --- | --- |
| `:status=200` + body đầy đủ | Có | Response thành công |
| `:status=304`, không body | Có | Cache revalidation semantics |
| `:status=404` | Có | Tài nguyên không tìm thấy/ẩn theo chính sách |
| `:status=429` | Có | Rate limiting |
| HTTP/2 `RST_STREAM` do lỗi framing | Không bắt buộc | Lỗi/hủy stream, có thể không có HTTP response |
| HPACK decode error | Không bắt buộc | HTTP/2 compression/protocol issue |
| QPACK decompression failure | Không bắt buộc | HTTP/3/QPACK protocol issue |
| QPACK stream tạm blocked | Chưa thể kết luận | Đợi trạng thái bảng |
| QUIC connection error | Không bắt buộc | Transport/HTTP3-level issue |
| DNS/TLS failure | Không | Trước khi nhận HTTP response |
| Gateway `502`/`504` | Có nếu gateway đã gửi response | Lỗi upstream/timeout được biểu diễn thành HTTP status |

Một status `200` được nhận trước khi DATA body bị reset **không bảo đảm** response body hoàn chỉnh. Không cần tìm một lỗi “HTTP status 0” chuẩn khi transport thất bại; nếu SDK dùng 0, đó là quy ước riêng.

### 19.4. Vì sao lỗi nén có thể ảnh hưởng nhiều request?

HPACK và QPACK dynamic table đều có **trạng thái dùng chung trong một chiều connection**. Nếu trạng thái nén không còn nhất quán, lỗi có thể ảnh hưởng nhiều field sections. Điều này khác với lỗi business handler chỉ trả `404` cho một product ID.

Do đó cần metrics:

- Số lỗi HPACK/QPACK decoder.
- Số blocked streams/giới hạn QPACK.
- Số connection closures/GOAWAY/retries.
- Kích thước field sections đã giải mã và table capacity.
- Protocol distribution theo từng chặng.
- HTTP status distribution tách khỏi transport/protocol errors.

## 20. Request–response thật: cache, redirect và content negotiation

HPACK/QPACK không đổi **ngữ nghĩa HTTP**. Cùng một trường có thể được nén khác nhau trên các chặng, nhưng origin/gateway vẫn phải hiểu request như nhau.

### 20.1. Conditional GET và ETag

Lần đầu client nhận response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product42-v7"
Vary: Accept-Language

{"id":42}
```

Lượt sau cache có thể gửi:

```text
HTTP/2 hoặc HTTP/3 request field section (đã giải mã):
  :method       GET
  :scheme       https
  :authority    api.example.test
  :path         /v1/products/42
  if-none-match "product42-v7"
```

Origin có thể trả:

```text
Response field section:
  :status 304
  etag    "product42-v7"

Không có response body.
```

`ETag`/`If-None-Match` có ý nghĩa validator cho **representation**. HPACK/QPACK có thể nén tên/giá trị các field ấy nhưng **không tự biến chúng thành cache entries**.

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as CDN Cache
    participant O as Origin

    C->>E: GET /v1/products/42 (có thể h3 + QPACK)
    Note over E: Bản cache stale, ETag còn lưu
    E->>O: Conditional GET If-None-Match (h2 + HPACK hoặc h1)
    O-->>E: 304 Not Modified (không body)
    E-->>C: 200 OK + body đã lưu
```

Client trong sơ đồ **không gửi precondition**, nên CDN có thể trả `200` với body cache sau khi revalidation. Nếu chính client gửi conditional GET, nó cũng có thể nhận `304` theo semantics.

### 20.2. Content negotiation và Vary

Hai request:

```text
Stream A:
  :method = GET
  :path = /v1/reports/7
  accept = application/pdf
  accept-language = vi

Stream B:
  :method = GET
  :path = /v1/reports/7
  accept = application/json
  accept-language = en
```

Dù dùng chung HTTP/2/3 connection và nén header fields, **hai requests có thể nhận hai representations khác nhau**. Server dùng `content-type` và `content-language` phù hợp; cache dùng `Vary` để phân biệt các request fields ảnh hưởng lựa chọn.

Không có một “`Accept` chung của connection” chỉ vì static/dynamic table có entry `accept=application/json`.

### 20.3. Redirect

Một HTTP/3 response có thể chứa:

```text
:status   = 308
location  = /v2/products/42
```

Client nếu theo redirect sẽ tạo **HTTP request mới**, có thể trên một QUIC stream mới của cùng connection nếu đích và policy phù hợp. `307`/`308` yêu cầu giữ method/body khi tự theo; `303` thường dẫn đến GET trừ HEAD. `301`/`302` có hành vi tương thích lịch sử đối với một số POST. Cần kiểm soát credential khi redirect sang host khác.

HPACK/QPACK chỉ nén metadata như `location`, **không thực hiện redirect thay client**.

### 20.4. Status và content coding

`Content-Encoding: gzip` có thể áp dụng cho JSON/HTML ở HTTP/1.1, HTTP/2 hoặc HTTP/3. `Accept-Encoding` giúp client thương lượng content coding. Trong khi đó:

- HPACK/QPACK: **nén HTTP field section**.
- gzip/br: **nén representation body**.
- HTTPS/TLS/QUIC security: **bảo mật truyền tải**.
- ETag/Vary/Cache-Control: **HTTP caching semantics**.

## 21. Minh họa proxy chuyển QPACK sang HPACK

Giả sử browser gọi một REST API qua CDN:

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant E as CDN Edge
    participant G as API Gateway
    participant O as Java Origin

    Note over B,E: HTTP/3 + QPACK / QUIC
    B->>E: GET /v1/products/42, QPACK field section
    Note over E: QPACK decode → HTTP request fields
    Note over E,G: HTTP/2 + HPACK / TCP
    E->>G: HEADERS (HPACK), GET /v1/products/42
    Note over G: HPACK decode → method, URI, headers
    Note over G,O: HTTP/1.1
    G->>O: GET /v1/products/42 + Host + headers
    O-->>G: HTTP/1.1 200 + JSON
    G-->>E: HTTP/2 :status=200 + DATA (HPACK for fields)
    E-->>B: HTTP/3 :status=200 + DATA (QPACK for fields)
```

Trong sơ đồ này:

1. Browser và CDN có **QPACK contexts riêng cho chặng**.
2. CDN và gateway có **HPACK contexts riêng cho chặng**.
3. Gateway ↔ Java origin dùng HTTP/1.1, không có HPACK/QPACK wire compression.
4. `:method`/`:authority`/`:path` và `:status` được **map sang biểu diễn phù hợp**; HTTP semantics còn nguyên khi không rewrite.
5. Connection-specific fields HTTP/1.x như `Connection`/`Transfer-Encoding: chunked` phải xử lý theo từng chặng, **không copy nguyên vào HTTP/2/3**.
6. Gateway/edge có thể tự tạo `401`/`429`/`502`/`504` khi cần, vì vậy status browser thấy không luôn do origin tạo.
7. CDN có thể trả **cache HIT**, lúc đó có thể không có mũi tên nào tới gateway/origin cho lượt request ấy.

**Dynamic table không vượt qua ranh giới proxy**. Một giá trị field có thể được HPACK-indexed trên chặng E→G và QPACK-literal trên chặng B→E mà vẫn mang cùng semantics.

## 22. Ví dụ Java 17: header fields và HTTP version quan sát được

Java `java.net.http.HttpClient` của JDK 17 hỗ trợ HTTP/1.1/HTTP/2, **không cung cấp HTTP/3 trong API chuẩn của ví dụ này**. App tạo URI, method và regular header fields; HTTP stack lo HPACK, pseudo-headers, frames và connection pool.

### 22.1. Yêu cầu HTTP/2 và đọc response

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class Http2HeaderCompressionDemo {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/42"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Preferred: HTTP_2");
        System.out.println("Actual version: " + response.version());
        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Content-Type: " +
            response.headers().firstValue("Content-Type")
                .orElse("(absent)"));
        System.out.println("Body: " + response.body());
    }
}
```

Điểm rút ra:

1. `Version.HTTP_2` là version mong muốn/ưu tiên, **không chắc chắn server chọn h2**; hãy xem `response.version()`.
2. `Accept` và `Accept-Language` là **regular HTTP fields**; thư viện mã hóa chúng bằng HPACK khi thực tế dùng h2.
3. `response.statusCode()` đọc **HTTP status**, không phải HPACK index hoặc frame error code.
4. `BodyHandlers.ofString()` nhận body thành chuỗi, **không phải HPACK decoder API**.
5. `Redirect.NEVER` giúp thấy `3xx` đầu tiên thay vì tự động theo redirect.
6. `api.example.test` là host minh họa; muốn chạy phải đổi sang endpoint HTTPS thực được phép thử.
7. Response `200` không nói rằng HPACK đạt compression ratio bao nhiêu. Java API chuẩn không trực tiếp trả raw header-block bytes/indexing decisions cho ứng dụng.

### 22.2. Nhiều requests và khả năng dùng dynamic table

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;

public final class RepeatedHttp2HeadersDemo {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        List<String> urls = List.of(
            "https://api.example.test/v1/products/42",
            "https://api.example.test/v1/products/43",
            "https://api.example.test/v1/products/44"
        );

        var futures = urls.stream().map(url -> {
            HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .timeout(Duration.ofSeconds(6))
                .header("Accept", "application/json")
                .header("Accept-Language", "vi")
                .GET()
                .build();
            return client.sendAsync(
                req, HttpResponse.BodyHandlers.ofString());
        }).toList();

        CompletableFuture.allOf(
            futures.toArray(new CompletableFuture[0])
        ).join();

        for (int i = 0; i < futures.size(); i++) {
            HttpResponse<String> response = futures.get(i).join();
            System.out.println(urls.get(i) + ": " +
                response.statusCode() + " / " +
                response.version());
        }
    }
}
```

**Điều ví dụ này minh họa được:** một HTTP client object có thể quản lý connection reuse và nhiều HTTP/2 requests có header fields lặp lại.

**Điều chưa thể kết luận:** cả ba requests chắc chắn dùng **cùng TCP connection**, dynamic table chắc chắn chứa `accept-language=vi`, hoặc header bytes của request thứ hai chắc chắn nhỏ hơn request đầu. Những điều đó thuộc **quyết định encoder, pool, negotiated version, server settings và trace thực tế**.

### 22.3. Không tự gán HPACK/QPACK index qua regular API

Không làm:

```java
// Sai về ý tưởng: ứng dụng không đặt compression index bằng HTTP header.
HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/v1/products/42"))
    .header("HPACK-Index", "7")
    .GET();
```

Header custom tên `HPACK-Index` (nếu được thư viện cho phép) chỉ là **regular HTTP metadata** không có tác dụng điều khiển HPACK decoder. Không dùng custom `:method` hoặc `:status`; pseudo-headers và compression format do HTTP stack quản lý.

### 22.4. Spring controller không cần biết index

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProductController {
    @GetMapping("/v1/products/{id}")
    Map<String, Object> get(@PathVariable long id) {
        return Map.of("id", id, "name", "Product " + id);
    }
}
```

HTTP/2-capable server runtime giải mã HPACK trước khi controller thấy request; HTTP/3-capable edge/runtime giải mã QPACK theo chặng. Controller làm việc với **method, path, headers và body đã được HTTP stack chuẩn hóa**, không trực tiếp tìm bảng dynamic entry.

## 23. Thực hành curl: phân biệt HTTP/2 và HTTP/3

### 23.1. Kiểm tra curl build

```bash
curl --version
```

Xem tính năng **HTTP2** và **HTTP3**/QUIC nếu có. Một số binary không được build hỗ trợ HTTP/3; lỗi khi chạy `--http3` có thể là **giới hạn của binary**, không phải server không hỗ trợ.

### 23.2. Quan sát version thật

```bash
# Thay endpoint minh họa bằng URL HTTPS thật, được phép kiểm thử.
curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42'

curl --verbose --http2 \
  'https://api.example.test/v1/products/42'

# Chỉ chạy nếu curl có hỗ trợ HTTP/3/QUIC:
curl --verbose --http3 \
  'https://api.example.test/v1/products/42'

# Chế độ ép HTTP/3 (nếu bản curl hỗ trợ):
curl --verbose --http3-only \
  'https://api.example.test/v1/products/42'
```

**`--http3` và `--http3-only` không tương đương**: chế độ cho phép fallback và chế độ chỉ HTTP/3 có hành vi khác tùy công cụ. Nếu mạng chặn UDP/QUIC, HTTP/3 có thể không thiết lập được dù HTTPS/TCP tới server vẫn thành công.

Một cách in version/status:

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version}\n' \
  --http2 'https://api.example.test/v1/products/42'
```

Đây là **HTTP version của chặng curl kết nối tới endpoint**, không phải các chặng proxy → origin.

### 23.3. Log hiển thị headers đã giải mã, không phải raw HPACK/QPACK

Với HTTP/2/3, verbose output có thể hiển thị:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/products/42
accept: application/json
```

Đây là **dạng trình bày đã diễn giải** để con người đọc. Không phải các dòng văn bản này được gửi nguyên xi qua TCP/UDP. Muốn đo chính xác số byte header block, entries và blocking, cần tooling HTTP/2/HTTP/3 frame/encoder-level đủ tin cậy trong môi trường cho phép, không suy từ số ký tự của verbose text.

### 23.4. Quan sát cache và content coding độc lập

```bash
# Quan sát conditional request ở tầng HTTP semantics:
curl --include --http2 \
  --header 'If-None-Match: "product42-v7"' \
  'https://api.example.test/v1/products/42'

# Content coding response khác header compression:
curl --include --compressed --http2 \
  'https://api.example.test/v1/products/42'
```

`--compressed` liên quan khả năng nén/decode **response representation**, **không bật HPACK** (nếu HTTP/2 được dùng, HPACK thuộc framing protocol). Không suy từ `Content-Encoding: gzip` rằng QPACK đang dùng dynamic table.

### 23.5. Giữ an toàn trong debug

`curl --verbose`/trace có thể in `Authorization`, cookies, URL query hoặc thông tin cá nhân. Không chia sẻ raw logs chứa secret. Nếu làm lab so sánh bytes/headers, dùng dữ liệu giả và endpoint bạn sở hữu/được phép kiểm thử.

## 24. Tình huống tổng hợp: header compression, cache và lỗi

Xét tình huống browser gọi API giỏ hàng qua HTTP/3 tới CDN, CDN chuyển HTTP/2 tới gateway:

```mermaid
sequenceDiagram
    participant B as Browser h3/QPACK
    participant E as CDN h3/h2
    participant G as Gateway h2/HPACK
    participant O as Order Origin

    B->>E: GET /v1/cart (QPACK HEADERS)
    Note over E: QPACK decode + kiểm tra cache policy
    E->>G: GET /v1/cart (HPACK HEADERS)
    G->>O: GET /v1/cart (upstream HTTP)
    O-->>G: 200 JSON, Cache-Control: private
    G-->>E: 200 JSON (h2, HPACK fields)
    E-->>B: 200 JSON (h3, QPACK fields)
```

Những câu hỏi cần trả lời:

1. `Cache-Control: private` liên quan gì? Nó **hạn chế shared cache** lưu response, không liên quan capacity QPACK dynamic table.
2. Nếu request tiếp theo của user B dùng cùng QUIC connection, có cần gửi lại `:authority` nguyên text không? **Không nhất thiết**; QPACK encoder chọn encoding phù hợp.
3. Nếu QPACK dynamic entry chưa đến CDN decoder, chuyện gì xảy ra? **Header field section có thể bị blocked** trong giới hạn QPACK, chưa phải HTTP `504`.
4. Nếu gateway trả `401` vì token không hợp lệ, HPACK có làm token thành hợp lệ không? **Không**.
5. Nếu origin đã commit thao tác ghi rồi response thất lạc, QPACK có tạo exactly-once không? **Không**; cần idempotency.
6. Nếu CDN nhận h3, origin có biết QPACK của browser không? **Không**, trừ khi hệ thống chủ động cung cấp thông tin observability; protocol/nén là theo chặng.

## 25. Checklist chẩn đoán HPACK/QPACK trong thực tế

1. **Protocol per hop:** client ↔ CDN là h2/h3? CDN ↔ gateway, gateway ↔ origin dùng gì?
2. **Negotiated version:** xác minh thực tế bằng log/DevTools/`curl`, không suy từ cờ cấu hình.
3. **Kích thước encoded header:** đo bằng tooling phù hợp, phân biệt với **decoded header list size**.
4. **HPACK state:** dynamic table size, SETTINGS_HEADER_TABLE_SIZE, decoder errors và thời điểm connection reset.
5. **QPACK settings:** `SETTINGS_QPACK_MAX_TABLE_CAPACITY` và `SETTINGS_QPACK_BLOCKED_STREAMS`.
6. **QPACK blocked streams:** có field section chờ encoder inserts không? Chờ bao lâu và vì sao?
7. **Encoder/decoder stream health:** có instructions/ACK phù hợp, lỗi stream hay connection?
8. **Sensitive fields:** authorization/cookies có được xử lý với chính sách không index phù hợp không?
9. **Pseudo-header validity:** `:method`/`:scheme`/`:authority`/`:path`/`:status` đúng ngữ cảnh và thứ tự không?
10. **Hop-by-hop conversion:** proxy có loại `Connection`/`Transfer-Encoding` khi sang h2/h3 không?
11. **Flow control vs compression:** HTTP/2 WINDOW_UPDATE hoặc QUIC congestion có làm body đứng không?
12. **Status vs error:** client có thật sự nhận `:status` hay chỉ stream/connection error?
13. **Cache/revalidation:** request tới origin thật hay CDN trả HIT/`304`?
14. **Redirect/content negotiation:** `Location`, `Accept`, `Vary` có đúng semantics không?
15. **Retry/idempotency:** POST/PATCH có side effect chưa; có được phép retry sau mất response không?
16. **Security:** logs/trace có lộ credential, token, dữ liệu cá nhân hoặc nội dung nhạy cảm không?
17. **Impact metrics:** latency p50/p95/p99, request success, header bytes, CPU/memory decoder và tỷ lệ fallback.
18. **Giới hạn tài nguyên:** kiểm tra max header list size, số fields, table capacity và QPACK blocked-stream budget.

### 25.1. Khi nào nên nghi ngờ nén header là nguyên nhân?

| Hiện tượng | Nghi vấn phù hợp | Không nên kết luận vội |
| --- | --- | --- |
| HTTP/3 HEADERS đến nhưng request vào handler muộn | QPACK decoder blocked waiting for insert | “Database chắc chắn chậm” |
| Bản HTTP/2 có lỗi compression sau proxy deploy | HPACK state/codec/SETTINGS mismatch | “Client gửi JSON sai” |
| QPACK connection error và nhiều streams fail | Encoder/decoder stream instruction/state issue | “Mọi endpoint trả HTTP 500” |
| Header bytes lớn dù nhiều requests | Encoder chọn literals, ít fields lặp, capacity nhỏ | “HPACK/QPACK không hoạt động” |
| Nhiều HEADERS refs nhưng table size nhỏ | Eviction/trashing, header variability | “Càng tăng table size càng nhanh chắc chắn” |
| Server trả `431` | Decoded header list quá lớn theo policy | “Nén thất bại vì `431`” |
| Có HTTP `504` | Gateway/upstream timeout | “Đây là lỗi QPACK theo định nghĩa” |
| Client thấy `200` và body thiếu | Stream/transport reset hoặc truncated transfer | “Nén header thiếu nên body thiếu” |

## 26. Các nhầm lẫn phổ biến

- **“HPACK và QPACK nén JSON body.”** Sai. Chúng nén header field sections; `Content-Encoding` xử lý body coding.
- **“Có HPACK là có HTTP cache.”** Sai. Dynamic table giúp nén metadata, không lưu representation.
- **“HPACK dùng trong HTTP/3.”** Sai. HTTP/3 dùng QPACK.
- **“QPACK chỉ là đổi tên HPACK, bytes tương thích.”** Sai. State synchronization và wire format khác.
- **“QPACK không có dynamic table.”** Sai. Có, nhưng phụ thuộc capacity/settings/feedback.
- **“HPACK dynamic table là một bảng global của cả ứng dụng.”** Sai. Nó thuộc connection/hướng nén.
- **“Client và server dùng một bảng động chung cho cả hai hướng.”** Sai. Có contexts riêng cho mỗi chiều.
- **“Đổi HTTP method từ GET sang POST làm compression tự đảm bảo idempotent.”** Sai. Nghiệp vụ/method semantics không đổi.
- **“Mọi header phải được index vào dynamic table.”** Không. Encoder có thể dùng static/literal/never-indexed.
- **“Huffman của HPACK giống `gzip` response.”** Sai. Huffman là cách mã hóa chuỗi field.
- **“HPACK/QPACK đã mã hóa secret nên không cần TLS.”** Sai. Compression không thay encryption.
- **“Never indexed bảo đảm hết mọi compression side channel.”** Sai. Chỉ là một biện pháp phù hợp với mối đe dọa.
- **“Một header block đã nén nhỏ thì decoder không thể tốn RAM.”** Sai. Decoded field list vẫn có thể lớn.
- **“QPACK encoder stream là HTTP request stream.”** Sai. Đây là QUIC unidirectional stream chuyên dụng.
- **“QPACK decoder stream chứa JSON response.”** Sai. Nó chứa feedback về field sections/table state.
- **“Required Insert Count là số HTTP requests đã gửi.”** Sai. Nó liên quan dynamic table insert state.
- **“Base là base URL.”** Sai. Base là mốc tham chiếu dynamic table indexes.
- **“QPACK blocked stream nghĩa là HTTP 504.”** Sai. Nó có thể chỉ đang đợi inserts.
- **“QPACK có thể tạo số blocked streams vô hạn.”** Sai. SETTINGS_QPACK_BLOCKED_STREAMS giới hạn.
- **“QPACK static table giống hệt HPACK static table.”** Sai. Hai bảng khác, indexes không hoán đổi.
- **“HTTP/3 HEADERS cần CONTINUATION frames của HTTP/2.”** Sai. Framing khác nhau.
- **“HTTP/2/3 cho phép `Transfer-Encoding: chunked` như regular field.”** Sai. Body framing dùng DATA/stream rules.
- **“HTTP/2 có multiplexing nên TCP packet loss không ảnh hưởng streams khác.”** Sai. TCP-level HOL vẫn có thể xảy ra.
- **“HTTP/3 giải quyết mọi head-of-line blocking.”** Sai. QPACK references có thể tạo chờ ở tầng header decode, congestion/flow control vẫn tồn tại.
- **“`RST_STREAM` có nghĩa đã nhận HTTP status 500.”** Sai. Có thể chỉ có protocol/stream error.
- **“CDN h3 nghĩa là origin cũng dùng QPACK.”** Sai. Proxy có thể chuyển h3 → h2 → h1.
- **“ETag là dynamic table index.”** Sai. ETag là HTTP representation validator.
- **“Vary không quan trọng vì HPACK đã biết accept-language.”** Sai. Vary điều khiển cache key, không phải compression.
- **“Retry POST sau mất kết nối luôn an toàn nếu HTTP/3.”** Sai. Cần idempotency contract và đối soát.

## 27. Bài tập tự kiểm tra

**Tình huống A.** Một HTTP/2 client gửi 50 GET cùng `:authority` và `accept`. HPACK có thể giúp gì? Có bắt buộc phải index cả hai fields vào bảng động không?

**Tình huống B.** Response JSON có `content-encoding: gzip` và HTTP/2 header block dùng HPACK. Cơ chế nào tác động lên body? Cơ chế nào tác động lên headers?

**Tình huống C.** HPACK encoder gửi một literal field có incremental indexing, rồi header block sau tham chiếu dynamic entry đó. Vì sao decoder có thể khôi phục đúng entry trên cùng HTTP/2 connection?

**Tình huống D.** Browser mở TCP connection mới tới CDN. Dynamic table HPACK của connection cũ có tự chuyển sang connection mới không?

**Tình huống E.** Một field `authorization` chứa token thật. Vì sao không nên index tùy tiện và không nên đưa token vào `curl --verbose` logs?

**Tình huống F.** HTTP/3 request HEADERS tham chiếu entry A nhưng decoder chưa nhận QPACK INSERT A. Trạng thái gì xảy ra? Có phải server bắt buộc trả HTTP `504`?

**Tình huống G.** Trong QPACK, dữ liệu nào đi trên encoder stream, dữ liệu nào đi trên decoder stream, và HTTP request body đi ở đâu?

**Tình huống H.** QPACK `SETTINGS_QPACK_MAX_TABLE_CAPACITY=0` (hoặc setting này không được quảng bá). Client có thể dùng dynamic table không? Có thể vẫn nén bằng static/literal không?

**Tình huống I.** `SETTINGS_QPACK_BLOCKED_STREAMS=0` có nghĩa tất cả HTTP/3 request streams đều bị chặn không?

**Tình huống J.** Decoder stream gửi Section Acknowledgment. Vì sao encoder quan tâm đến thông tin này?

**Tình huống K.** `Required Insert Count` là số request đồng thời hay số insert table entries mà field section cần biết? `Base` có phải URI base không?

**Tình huống L.** Một response bị HTTP/3 stream reset sau khi client thấy `:status=200` và mới nhận nửa body. Kết quả response có hoàn chỉnh không?

**Tình huống M.** CDN nhận QPACK HEADERS từ browser, forward request sang gateway bằng HPACK, rồi origin dùng HTTP/1.1. Có một dynamic table chung xuyên ba chặng không?

**Tình huống N.** Cache nhận `304 Not Modified` sau `If-None-Match`. Dynamic table HPACK/QPACK có vai trò gì trong việc quyết định representation còn fresh không?

**Tình huống O.** Hai requests cùng `:authority` nhưng `accept-language` là `vi` và `en`. Shared cache dùng gì để phân biệt representation?

**Tình huống P.** HTTP/2 field section malformed gây compression error trước khi được giải mã. Client có nhất thiết nhận JSON `400 Bad Request` không?

**Tình huống Q.** Java `HttpClient.Version.HTTP_2` được đặt, nhưng `response.version()` hiển thị HTTP_1_1. Có thể kết luận HPACK đang được dùng không?

**Tình huống R.** Curl chạy `--http3` báo lỗi không hỗ trợ. Có đủ bằng chứng rằng server không hỗ trợ HTTP/3 không? Bước đầu nên xem gì?

**Tình huống S.** Một response `308 Permanent Redirect` có `Location`. QPACK có tự tạo request theo redirect không?

**Tình huống T.** Trong HTTP/3, decoder nhận field section đã đủ static references, không có dynamic references. Nó có cần chờ QPACK encoder stream insert mới để giải mã không?

**Tình huống U.** Header list rất lớn nhưng compress tốt nên trên wire chỉ vài trăm byte. Server có cần giới hạn decoded header size không?

**Tình huống V.** Một app `POST /v1/orders` commit thành công nhưng QUIC connection bị lỗi trước khi response đến client. Có thể retry dựa trên việc dùng QPACK và HTTP/3 không?

**Tình huống W.** HTTP/2 có thể bị TCP-level HOL; HTTP/3 giảm HOL ở QUIC transport. Vì sao QPACK vẫn cần cơ chế blocked-stream budget?

**Tình huống X.** Một HTTP/3 HEADERS frame chứa QPACK field section; developer tự cố thêm field `qpack-index: 5` vào request. Field này có buộc encoder tham chiếu entry 5 không?

### Gợi ý đáp án

1. **A:** HPACK có thể giảm bytes lặp bằng static/dynamic references. Không bắt buộc index cả hai; encoder chọn cách mã hóa phù hợp.
2. **B:** `gzip` nén representation/body; HPACK nén header field section.
3. **C:** Header blocks HPACK được xử lý theo trình tự state trên connection; decoder cập nhật bảng khi giải mã literal indexed, nên tham chiếu sau có thể dùng entry đó.
4. **D:** Không. Connection/hướng mới có compression context mới.
5. **E:** Indexing có thể làm secret tham gia trạng thái nén chung và gây side-channel risk. Log verbose có thể lộ token; phải che.
6. **F:** Field section có thể bị **blocked** chờ insert A trong giới hạn QPACK; không tự tạo HTTP `504`.
7. **G:** Encoder stream có lệnh cập nhật dynamic table; decoder stream có ACK/cancel/increment; HTTP body đi trên DATA frames của request/response stream.
8. **H:** Không được dùng dynamic table nếu capacity không được cấp; vẫn có static/literal encoding.
9. **I:** Không. Nó có nghĩa encoder không được tạo các refs làm blocked streams vượt 0; không phải tất cả streams đều bị block.
10. **J:** ACK giúp quản lý outstanding dynamic references, table entry lifecycle và khả năng evict/encode tiếp an toàn.
11. **K:** Required Insert Count liên quan số inserts cần biết; Base là mốc dynamic reference, không phải URI base.
12. **L:** Không. Đã thấy status không bảo đảm body hoàn chỉnh; stream reset giữa body phải được xử lý.
13. **M:** Không. Mỗi chặng có compressor/decoder state riêng và có thể mã hóa lại hoàn toàn.
14. **N:** HPACK/QPACK có thể nén `etag`/`if-none-match` nhưng không xác định freshness; caching semantics và validator quyết định.
15. **O:** `Vary: Accept-Language` khi lựa chọn representation phụ thuộc field ấy.
16. **P:** Không. Protocol/compression error có thể xảy ra khi chưa có HTTP response/status.
17. **Q:** Không. Nếu thực tế là HTTP/1.1, không dùng HPACK framing cho response đó.
18. **R:** Chưa. Kiểm tra `curl --version` và khả năng HTTP3/QUIC của bản build trước.
19. **S:** Không. Redirect tạo request mới nếu client chọn theo; QPACK chỉ mã hóa field `location`.
20. **T:** Không cần chờ dynamic insert để giải mã một field section chỉ dùng static/literal hợp lệ.
21. **U:** Có. Encoded bytes nhỏ không loại trừ decoded header list size lớn và CPU/memory risk.
22. **V:** Không. Compression không làm POST idempotent; phải có idempotency key/đối soát theo hợp đồng.
23. **W:** Vì field sections có thể tham chiếu dynamic entries đến sau trên encoder stream, tạo phụ thuộc chờ ở tầng QPACK dù QUIC streams độc lập.
24. **X:** Không. `qpack-index` là regular field tự đặt (nếu được chấp nhận), không phải lệnh cho QPACK encoder.

---

**Ghi nhớ:** **HPACK** nén **header field sections của HTTP/2** bằng static/dynamic table và các cách indexed/literal encoding, dựa trên khả năng đồng bộ bảng theo thứ tự truyền header blocks của **một TCP connection/hướng**. **QPACK** nén **header field sections của HTTP/3** nhưng tách lệnh dynamic table sang **encoder stream** và feedback sang **decoder stream** để phù hợp QUIC; khi field section cần insert chưa tới decoder, request stream có thể **bị blocked tạm thời** trong giới hạn settings. Cả hai **không nén JSON thay `Content-Encoding`**, **không phải HTTP cache**, **không thay đổi ngữ nghĩa HTTP** và **không tự bảo đảm an toàn bí mật hay retry**. Khi điều tra, hãy phân biệt **header compression state**, **transport/stream errors**, **HTTP response status** và **kết quả nghiệp vụ**, đồng thời luôn xác định **protocol của từng chặng** từ client qua proxy tới origin.
