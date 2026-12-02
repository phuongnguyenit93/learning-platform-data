# FT.CREATE, tiền tố khóa và khai báo trường

Redis thường được giới thiệu là cơ sở dữ liệu khóa–giá trị: biết khóa thì đọc hoặc cập nhật nhanh bằng các lệnh như `GET`, `HGET`, `HSET`. Nhưng nhiều ứng dụng cần tìm **theo nội dung hoặc thuộc tính**: sản phẩm có tên chứa “Redis”, giá dưới một mức nhất định, danh mục “books”, cửa hàng gần một vị trí, hoặc tài liệu có embedding giống câu hỏi. Khi đó, cách đọc từng khóa rồi tự lọc ở Java không còn phù hợp với tập dữ liệu lớn.

**Redis Search** cung cấp chỉ mục (*search index*) trên tài liệu Redis Hash hoặc JSON. Lệnh **`FT.CREATE`** khai báo chỉ mục, chọn **những khóa nào được đưa vào** bằng `ON` và `PREFIX`, sau đó mô tả **các trường được lập chỉ mục như thế nào** bằng `SCHEMA`. Đây là bước nền tảng trước khi sử dụng `FT.SEARCH`, `FT.AGGREGATE` hay truy vấn vector.

Bài học thuộc chương **Tìm kiếm và vector** trong mô-đun Redis. Mục tiêu không phải học hết các ngôn ngữ truy vấn, mà là thiết kế đúng một chỉ mục: phạm vi dữ liệu, kiểu trường, alias, tính năng tìm kiếm/sắp xếp, đặc điểm HASH/JSON và kiểm soát việc khởi tạo, thay đổi schema, giám sát.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích khác biệt giữa **dữ liệu nguồn** (Redis Hash/JSON) và **search index**.
- Viết một lệnh `FT.CREATE ... ON HASH PREFIX ... SCHEMA ...` hoàn chỉnh.
- Hiểu `PREFIX 1`, `PREFIX 2`, những trường hợp prefix khớp ngoài ý muốn và vì sao prefix **không phải wildcard/regex**.
- Chọn `TEXT`, `TAG`, `NUMERIC`, `GEO` và `VECTOR` theo nhu cầu truy vấn.
- Khai báo `SORTABLE`, `WEIGHT`, `SEPARATOR`, `NOINDEX`, `AS` và các tùy chọn phiên bản tương ứng.
- Phân biệt tên field của Hash với JSONPath và alias của document JSON.
- Kiểm tra index bằng `FT.INFO`, `FT.SEARCH`, xử lý initial scan và lỗi index dữ liệu.
- Thiết kế chỉ mục phù hợp cho ứng dụng Java sử dụng Redis làm cache, chỉ mục tra cứu hoặc kho tìm kiếm.

## 2. Mô hình tư duy: tài liệu nguồn và search index

Ví dụ một sản phẩm có dữ liệu nguồn dưới Redis Hash:

```redis
HSET demo:catalog:product:101 title "Redis Practical Guide" category "books,technology" price 299000 stock 12 status active
```

Và một sản phẩm khác:

```redis
HSET demo:catalog:product:102 title "Java Backend Handbook" category "books,java" price 450000 stock 8 status active
```

Mỗi Hash là một **document** đối với Redis Search. Khi khai báo schema:

```redis
FT.CREATE idx:demo:products ON HASH PREFIX 1 "demo:catalog:product:" SCHEMA title TEXT category TAG SEPARATOR "," price NUMERIC SORTABLE stock NUMERIC status TAG
```

Redis Search có thể lập chỉ mục các field của những Hash có tên bắt đầu bằng `demo:catalog:product:`. Khi gọi:

```redis
FT.SEARCH idx:demo:products "@category:{books}"
```

công cụ tìm kiếm tìm theo **chỉ mục**, không phải lặp qua từng Redis key bằng `KEYS` hoặc `SCAN` rồi `HGET` trong ứng dụng.

```mermaid
flowchart LR
    A["Hash: demo:catalog:product:101"] --> I["Index idx:demo:products"]
    B["Hash: demo:catalog:product:102"] --> I
    C["Hash: demo:other:101"] -.->|"Prefix không khớp"| X["Không vào index"]
    I --> Q["FT.SEARCH: TEXT / TAG / NUMERIC"]
    Q --> R["IDs và thuộc tính của documents phù hợp"]
```

Các thành phần cần phân biệt:

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| **Redis key** | `demo:catalog:product:101` | Định danh document nguồn |
| **Kiểu lưu trữ** | `HASH` hoặc `JSON` | Xác định cách Redis đọc dữ liệu gốc |
| **Tên index** | `idx:demo:products` | Định danh schema và cấu trúc tìm kiếm |
| **Key prefix** | `demo:catalog:product:` | Chọn nhóm key được theo dõi |
| **Field nguồn** | `price`, `title` | Nơi lấy giá trị từ document |
| **Field index / alias** | `price`, `title` | Tên dùng trong truy vấn |
| **Field type** | `NUMERIC`, `TEXT` | Cách phân tích và lập chỉ mục giá trị |

**Index không phải một Redis Hash mới chứa bản sao đơn giản của các field.** Redis Search duy trì các cấu trúc chỉ mục riêng có overhead bộ nhớ và chi phí cập nhật. Dữ liệu nguồn vẫn được lưu và cập nhật qua `HSET` hoặc `JSON.SET` theo kiểu document tương ứng.

## 3. Điều kiện môi trường trước khi dùng FT.CREATE

Các lệnh `FT.CREATE`, `FT.SEARCH` và `FT.INFO` thuộc khả năng **Redis Search**, không phải nhóm lệnh thao tác String/Hash cơ bản của mọi bản Redis cũ.

- Trên **Redis Open Source 8.x** có các chức năng tìm kiếm và truy vấn tích hợp theo cấu hình/phân phối tương ứng.
- Với môi trường **Redis Stack** hoặc Redis 7.x, Redis Search thường được cung cấp qua module RediSearch và dữ liệu JSON qua RedisJSON.
- Trên dịch vụ Redis được quản lý, khả năng Search/JSON phụ thuộc phiên bản, sản phẩm và cấu hình gói dịch vụ.

Kiểm tra khả năng hỗ trợ trên **server mà ứng dụng thật sự kết nối**:

```redis
PING
INFO server
COMMAND INFO FT.CREATE
```

Ở hệ thống có module, có thể tham khảo:

```redis
MODULE LIST
```

Tuy nhiên, **đừng coi `MODULE LIST` rỗng là bằng chứng chắc chắn Search không khả dụng** trên Redis có tính năng Search được tích hợp. Nếu `FT.CREATE` bị trả `unknown command`, phải kiểm tra server/distribution, quyền ACL và cách triển khai Search; không tự giả định cú pháp sai.

Ví dụ thực hành yêu cầu một Redis có hỗ trợ Search. Các lệnh được trình bày để người học có thể chạy trên **môi trường thử nghiệm riêng**, không thực hiện trên dữ liệu production.

## 4. Cú pháp FT.CREATE từ ngoài vào trong

Một mẫu tối giản:

```redis
FT.CREATE index_name ON HASH PREFIX 1 "prefix:" SCHEMA field1 TEXT field2 TAG field3 NUMERIC
```

Một mẫu khái quát có thêm tùy chọn:

```text
FT.CREATE <index_name>
  [ON HASH | ON JSON]
  [PREFIX <count> <prefix-1> ... <prefix-n>]
  [FILTER <expression>]
  [LANGUAGE <language>]
  [SKIPINITIALSCAN]
  SCHEMA
    <source-field> [AS <alias>] <field-type> [field-options...]
    ...
```

Khối trên nhằm giải thích cấu trúc; **không gõ nguyên các dấu `<...>` hoặc `[...]`** trong `redis-cli`. Với Redis CLI thông thường, đặt toàn lệnh trên một dòng hoặc tiếp dòng theo cú pháp của shell đang sử dụng.

### 4.1. Tên index không phải prefix

Ví dụ:

```redis
FT.CREATE idx:shop:products ON HASH PREFIX 1 "shop:product:" SCHEMA name TEXT
```

`idx:shop:products` là **tên index**; `shop:product:` là **điều kiện chọn Redis key**. Đặt tên index giống prefix không biến nó thành một key chứa tài liệu, và đặt tên khác cũng không làm thay đổi các Hash nguồn.

### 4.2. ON HASH và ON JSON

- `ON HASH`: lập chỉ mục các key có kiểu Redis **Hash**, thường lấy field trực tiếp theo tên.
- `ON JSON`: lập chỉ mục các tài liệu **JSON**, sử dụng JSONPath để trích giá trị.
- Nếu bỏ `ON`, hành vi mặc định của `FT.CREATE` là **HASH**.

Ví dụ:

```redis
FT.CREATE idx:shop:hash-products ON HASH PREFIX 1 "shop:product:" SCHEMA title TEXT
FT.CREATE idx:shop:json-products ON JSON PREFIX 1 "shop:json-product:" SCHEMA $.title AS title TEXT
```

Đây là hai index **khác nhau**. Một JSON document không tự được lập chỉ mục bởi một index khai báo `ON HASH` chỉ vì tên key khớp prefix; tương tự Hash sẽ không được xử lý như document JSON bởi một index `ON JSON`.

### 4.3. SCHEMA là phần bắt buộc

`SCHEMA` mô tả những field được lập chỉ mục cùng cách sử dụng. Việc key khớp `PREFIX` **không có nghĩa mọi field trong document đều trở thành field có thể tìm theo cú pháp Search**.

Ví dụ:

```redis
FT.CREATE idx:shop:thin ON HASH PREFIX 1 "shop:product:" SCHEMA title TEXT price NUMERIC
```

Nếu một Hash còn field `privateNotes`, nó không tự trở thành trường tìm kiếm chỉ vì Hash đã được index. Khi lập schema, nên **chọn các field thực sự được dùng để lọc, tìm, xếp hạng**, thay vì lập chỉ mục mọi thuộc tính cho “tiện”.

## 5. PREFIX: chọn key theo tên

`PREFIX` là cách giới hạn tập document mà Redis Search theo dõi. Cú pháp:

```text
PREFIX <number-of-prefixes> <prefix-1> ... <prefix-n>
```

Một ví dụ:

```redis
FT.CREATE idx:catalog ON HASH PREFIX 1 "catalog:product:" SCHEMA title TEXT
```

Những key phù hợp:

```text
catalog:product:101
catalog:product:102
catalog:product:sku-A
```

Những key **không khớp**:

```text
catalog:category:101
cart:product:101
other:catalog:product:101
```

### 5.1. PREFIX không phải glob/regex

`PREFIX 1 "catalog:product:"` nghĩa là **key bắt đầu bằng đúng chuỗi đó**. Không viết:

```redis
FT.CREATE idx:wrong ON HASH PREFIX 1 "catalog:product:*" SCHEMA title TEXT
```

rồi kỳ vọng dấu `*` sẽ được hiểu như wildcard chọn mọi sản phẩm. Trong `PREFIX`, Redis xử lý chuỗi prefix, không phải `MATCH` kiểu glob của `SCAN`.

Một lỗi khác:

```redis
FT.CREATE idx:too-wide ON HASH PREFIX 1 "catalog:product" SCHEMA title TEXT
```

Chuỗi này có thể khớp cả `catalog:products:summary` hoặc `catalog:productReviews:1`. Nếu quy ước key là `catalog:product:<id>`, nên thêm dấu phân cách kết thúc `catalog:product:` để giảm va chạm ngoài ý muốn.

### 5.2. Nhiều prefix: COUNT đếm số chuỗi

Muốn cùng một index theo dõi cả sản phẩm và dịch vụ có schema tương thích:

```redis
FT.CREATE idx:catalog:all ON HASH PREFIX 2 "catalog:product:" "catalog:service:" SCHEMA title TEXT category TAG
```

`PREFIX 2` nghĩa là có **hai chuỗi prefix theo sau**. Sai các trường hợp sau:

- Khai `PREFIX 1` nhưng truyền hai prefix rồi tưởng cả hai được áp dụng.
- Khai `PREFIX 2` nhưng chỉ truyền một prefix.
- Tưởng `PREFIX 2` nghĩa là có 2 document hoặc chỉ quét 2 key.

Các prefix là **điều kiện OR trên tên key**, không biểu diễn quan hệ join giữa các Hash. Khi gộp nhiều loại thực thể vào cùng index, phải bảo đảm ý nghĩa field `title`/`category` là tương thích và kết quả có thể được phân biệt theo loại document.

### 5.3. Nếu không khai PREFIX thì sao?

Trong `FT.CREATE`, `PREFIX` là tùy chọn; khi bỏ qua, phạm vi mặc định là **mọi tên key (`*`)** phù hợp kiểu tài liệu mà index đã khai báo. Đây là lựa chọn nguy hiểm ở database dùng chung:

- Index có thể thu nhận Hash/JSON không liên quan.
- Quá trình tạo index phải xét nhiều key hơn.
- Document có field trùng tên nhưng ý nghĩa khác có thể bị index ngoài dự kiến.
- Chi phí bộ nhớ/cập nhật tăng theo tập tài liệu lớn hơn.

**Nên khai báo PREFIX tường minh** cho môi trường có nhiều module, nhiều tenant hoặc nhiều loại thực thể.

### 5.4. Prefix là quy tắc tìm dữ liệu, không phải kiểm soát truy cập

`PREFIX "tenant:42:"` giúp hạn chế index nhìn vào các key tương ứng. Nó **không thay thế** ACL, xác thực người dùng, kiểm tra tenant trong API hoặc biện pháp cô lập dữ liệu.

Ứng dụng không nên cho người dùng tùy ý chọn tên index hoặc thay prefix để đọc tài liệu tenant khác. Nếu dữ liệu nhiều tenant có yêu cầu riêng tư, cần thiết kế ACL, database, schema và lớp kiểm soát truy cập theo ranh giới tin cậy thực tế.

### 5.5. PREFIX với Redis Cluster

Key được phân phối theo hash slot trong Redis Cluster, còn prefix là điều kiện logic để index tài liệu. **Cùng prefix không đồng nghĩa cùng slot**. Không tùy tiện dùng hash tag `{...}` để ép toàn bộ sản phẩm vào một slot vì có thể tạo hot spot; lựa chọn hash tag nên xuất phát từ yêu cầu thao tác nhiều key và kế hoạch phân phối tải.

## 6. SCHEMA: khai báo nguồn, alias và kiểu trường

Trong khai báo:

```text
<source-field> [AS <search-field-name>] <type> [options]
```

ta có ba khái niệm:

| Thành phần | HASH | JSON |
| --- | --- | --- |
| Source field | Tên field của Hash, ví dụ `title` | JSONPath, ví dụ `$.details.title` |
| Alias | Có thể bỏ nếu dùng đúng tên field | Nên khai `AS title` để truy vấn rõ ràng |
| Type | `TEXT`, `TAG`, `NUMERIC`, `GEO`, `VECTOR`… | Cùng họ type, với quy tắc ánh xạ từ JSON |

Ví dụ Hash:

```redis
FT.CREATE idx:books:hash ON HASH PREFIX 1 "books:hash:" SCHEMA title TEXT author TAG price NUMERIC
```

Ví dụ JSON có trường lồng:

```redis
FT.CREATE idx:books:json ON JSON PREFIX 1 "books:json:" SCHEMA $.book.title AS title TEXT $.book.author AS author TAG $.price AS price NUMERIC
```

Với JSON, `$.book.title` là đường dẫn lấy dữ liệu; `title` sau `AS` là tên trường logic dùng trong truy vấn, chẳng hạn `@title:Redis`. Đừng dùng tên JSONPath tùy tiện thay cho alias khi ứng dụng đã thống nhất truy vấn bằng tên logic.

### 6.1. Một field nguồn có thể được index theo hai cách

Giả sử `sku` đôi khi cần tìm theo từ khóa, đôi khi cần so khớp chính xác. Redis Search hỗ trợ khai cùng field nguồn với những alias khác nhau:

```redis
FT.CREATE idx:sku ON HASH PREFIX 1 "demo:sku:" SCHEMA sku AS sku_text TEXT sku AS sku_exact TAG
```

Sau đó:

```redis
FT.SEARCH idx:sku "@sku_exact:{ABC-123}"
```

Với mã có ký tự đặc biệt trong query TAG, cần áp dụng quy tắc escape hoặc dùng client/query builder phù hợp với dialect thực tế. Ví dụ ở trên minh họa sự khác biệt **alias và kiểu truy vấn**, không phải parser xử lý mọi mã sản phẩm có dấu cách, dấu ngoặc, ký hiệu đặc biệt.

Index hai cách có chi phí bộ nhớ/cập nhật nhiều hơn một cách, nên chỉ áp dụng khi pattern truy vấn thực sự cần.

### 6.2. Field không khai báo thì có truy vấn được không?

Nếu schema chỉ có `title TEXT` và `price NUMERIC`, nhưng Hash có field `brand`, ứng dụng vẫn có thể đọc Hash bằng `HGET`. Tuy nhiên, không được mặc định Redis Search sẽ cho truy vấn lọc `@brand` như một field đã index.

Quy tắc thực hành: **field được lưu trong document** và **field được khai trong search schema** là hai tập khái niệm khác nhau.

## 7. TEXT: tìm kiếm theo từ/ngôn ngữ

`TEXT` dành cho dữ liệu muốn truy vấn bằng **từ khóa, token, xử lý ngôn ngữ**:

```redis
FT.CREATE idx:articles ON HASH PREFIX 1 "demo:article:" SCHEMA title TEXT WEIGHT 3.0 body TEXT
```

Ví dụ:

```redis
HSET demo:article:1 title "Redis Search Tutorial" body "Learn how to index text fields"
FT.SEARCH idx:articles "@title:Redis"
```

Một số tùy chọn:

| Tùy chọn | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `TEXT` | Token hóa nội dung phục vụ tìm kiếm full-text | Không phải so khớp ID chính xác mặc định |
| `WEIGHT 3.0` | Tăng trọng số của field khi tính relevance | Không tự bảo đảm thứ hạng cuối trong mọi query |
| `NOSTEM` | Không stemming trên field | Hữu ích khi nội dung không nên biến đổi từ gốc |
| `SORTABLE` | Tối ưu trường cho `SORTBY` | Tăng bộ nhớ |
| `WITHSUFFIXTRIE` | Hỗ trợ tối ưu truy vấn hậu tố/chuỗi con tương ứng | Đánh đổi bộ nhớ và giới hạn trên field khác |

### 7.1. TEXT khác TAG như thế nào?

Nếu field `title` có giá trị `"Redis Search Tutorial"`, truy vấn full-text `@title:Redis` có thể khớp theo token. Nhưng nếu `sku` có giá trị `"RJ-2026-A"`, điều cần thường là **so khớp đúng mã**, không phải token hóa và stemming như một câu tự nhiên. Với SKU, trạng thái, mã loại, namespace, lựa chọn `TAG` thường phù hợp hơn.

### 7.2. Lưu ý với nội dung tiếng Việt

Redis Search có danh sách **ngôn ngữ/stemmer được hỗ trợ tùy phiên bản**. Không tự đặt:

```text
LANGUAGE vietnamese
```

nếu server đang dùng không hỗ trợ ngôn ngữ đó. Token hóa tiếng Việt (từ ghép nhiều âm tiết, dấu, chuẩn Unicode, tìm không dấu) có thể cần một chiến lược chuẩn hóa hoặc phân tích văn bản bổ sung ở tầng ứng dụng.

Nên kiểm thử trực tiếp các câu tiếng Việt thật như “bộ nhớ đệm”, “cấu hình”, “hệ thống”, với quy tắc xử lý Unicode và mục tiêu chất lượng tìm kiếm rõ ràng, thay vì suy từ ví dụ tiếng Anh rằng tokenizer đã xử lý mọi ngôn ngữ đúng.

## 8. TAG: phân loại và so khớp chính xác

`TAG` dành cho những giá trị như:

- Trạng thái: `active`, `archived`, `pending`.
- Danh mục: `books`, `technology`.
- ID dạng mã: `sku-001`.
- Tenant hoặc nhãn nghiệp vụ (với kiểm soát quyền truy cập riêng).

Ví dụ:

```redis
FT.CREATE idx:demo:tags ON HASH PREFIX 1 "demo:tagged:" SCHEMA title TEXT category TAG SEPARATOR "," status TAG
HSET demo:tagged:1 title "Redis Handbook" category "books,technology" status active
FT.SEARCH idx:demo:tags "@category:{books}"
FT.SEARCH idx:demo:tags "@status:{active}"
```

### 8.1. SEPARATOR đối với Hash

Với TAG field trong Redis Hash, mặc định dấu phân tách các tag là **dấu phẩy** (`,`). Ví dụ:

```text
category = "books,technology"
→ Hai tag: books và technology
```

Muốn dùng dấu chấm phẩy:

```redis
FT.CREATE idx:demo:semi ON HASH PREFIX 1 "demo:semi:" SCHEMA categories TAG SEPARATOR ";"
HSET demo:semi:1 categories "books;technology"
```

Tham số `SEPARATOR` nhận một ký tự. Đừng đổi separator chỉ ở bước ghi dữ liệu mà quên cập nhật schema; kết quả là Redis Search có thể coi toàn bộ giá trị thành một tag duy nhất.

### 8.2. CASESENSITIVE

Mặc định TAG thường được chuẩn hóa phục vụ tìm kiếm không phân biệt chữ hoa/thường. `CASESENSITIVE` yêu cầu phân biệt case, phù hợp một số hệ thống có mã định danh mà `ABC` và `abc` là hai giá trị khác nhau.

```redis
FT.CREATE idx:demo:case ON HASH PREFIX 1 "demo:case:" SCHEMA code TAG CASESENSITIVE
```

Trước khi bật, cần hiểu nguồn dữ liệu và query builder: biến đổi case không nhất quán giữa các service có thể khiến tài liệu không được tìm thấy như ý định.

### 8.3. TAG không tự thay thế validation

`TAG` không bảo đảm giá trị chỉ thuộc một enum đã được phê duyệt. Ứng dụng có thể lưu `status="unknown"`; Redis chỉ index theo nội dung được gửi, không tự từ chối trạng thái nghiệp vụ sai.

Ngoài ra TAG có cú pháp truy vấn đặc biệt cho dấu cách, dấu ngoặc, dấu gạch và ký tự phân tách. Trong production, hãy dùng API query có cơ chế escape/parameterization phù hợp, tránh nối trực tiếp chuỗi do người dùng nhập vào `FT.SEARCH`.

## 9. NUMERIC: lọc theo khoảng và sắp xếp

`NUMERIC` phục vụ các thuộc tính số như giá, số lượng, năm xuất bản, timestamp epoch:

```redis
FT.CREATE idx:demo:prices ON HASH PREFIX 1 "demo:price:" SCHEMA title TEXT price NUMERIC SORTABLE stock NUMERIC
HSET demo:price:1 title "Java Guide" price 250000 stock 3
HSET demo:price:2 title "Redis Guide" price 320000 stock 0
FT.SEARCH idx:demo:prices "@price:[200000 300000]"
```

Truy vấn trên lọc những document có `price` trong khoảng [200.000, 300.000]. Khác với TEXT, NUMERIC không dùng token hóa từ. Nếu Hash chứa `price="two-hundred"`, quá trình index field số có thể thất bại hoặc document không được index như kỳ vọng; cần kiểm tra `FT.INFO` và dữ liệu gốc.

### 9.1. SORTABLE chỉ khi cần

`SORTABLE` tối ưu truy vấn sắp xếp theo giá trị field:

```redis
FT.SEARCH idx:demo:prices "*" SORTBY price ASC LIMIT 0 10
```

Chi phí:

- Index cần giữ thêm dữ liệu phục vụ sắp xếp.
- Với nhiều document, các field `SORTABLE` không cần thiết gây tăng memory.
- Quy tắc sắp xếp số khác sắp xếp chuỗi: `"100"` và `"20"` theo thứ tự từ điển không phản ánh quan hệ 100 > 20.

Nếu ứng dụng hiển thị giá bằng đơn vị nhỏ nhất, hãy lưu `priceMinor` dưới dạng số nguyên trong phạm vi có thể diễn giải đúng; dùng `NUMERIC` khi cần lọc khoảng và cân nhắc nguồn dữ liệu có kiểu decimal chính xác cho giao dịch tài chính.

### 9.2. Field rỗng hoặc thiếu

Không đồng nhất:

- Field hoàn toàn **không tồn tại**.
- Field tồn tại với chuỗi **rỗng**.
- Field có nội dung **không đúng kiểu NUMERIC**.
- Field có giá trị số `0`.

Redis Search không mặc định index mọi trạng thái trên. Các phiên bản hỗ trợ `INDEXMISSING`/`INDEXEMPTY` có tùy chọn riêng để truy vấn thiếu/rỗng. Nếu nghiệp vụ cần trạng thái “chưa có giá”, hãy khai schema, dữ liệu và truy vấn một cách tường minh thay vì mặc định chuỗi rỗng là giá bằng 0.

## 10. GEO: trường vị trí trong Search khác GEOADD

Redis Search có field type `GEO` cho truy vấn bán kính địa lý. Với document Hash, giá trị thường là **chuỗi "longitude,latitude"**:

```redis
FT.CREATE idx:demo:locations ON HASH PREFIX 1 "demo:shop:" SCHEMA name TEXT location GEO
HSET demo:shop:1 name "Store A" location "106.700,10.800"
FT.SEARCH idx:demo:locations "@location:[106.700 10.800 5 km]"
```

Ý nghĩa:

- Chuỗi `"106.700,10.800"` trong Hash: **kinh độ trước, vĩ độ sau**.
- Query `@location:[106.700 10.800 5 km]`: tìm các document nằm trong bán kính 5 km theo cú pháp Redis Search.
- Không dùng giá trị `"10.800,106.700"` nếu nguồn dữ liệu ban đầu có thứ tự latitude/longitude.

### 10.1. GEO trong FT.CREATE và Redis GEO khác nhau

| Cơ chế | Dữ liệu nguồn | Lệnh tạo/ghi | Cách truy vấn |
| --- | --- | --- | --- |
| Redis GEO truyền thống | Sorted Set chứa geohash score | `GEOADD` | `GEOSEARCH`, `GEODIST` |
| Redis Search GEO field | Field của HASH/JSON | `FT.CREATE ... SCHEMA location GEO` rồi ghi document | `FT.SEARCH ... @location:[...]` |

Hai cơ chế có thể phục vụ những mục tiêu gần nhau nhưng không phải hai tên gọi của cùng một lệnh. Trường GEO trong search schema không có nghĩa Redis tự gọi `GEOADD` cho một ZSet khác.

## 11. VECTOR: khai báo vector trong SCHEMA

Một trường `VECTOR` được dùng để lập chỉ mục **embedding** của văn bản, hình ảnh hoặc đối tượng khác, phục vụ các truy vấn *nearest-neighbor* (tìm vector gần nhất) và tìm kiếm kết hợp. Bản thân `FT.CREATE` **không tạo embedding từ nội dung**: mô hình ML/embedding service hoặc ứng dụng phải tạo dữ liệu vector, sau đó ghi đúng định dạng vào Redis.

Ví dụ tài liệu có embedding gồm bốn chiều:

```text
documentId: 101
title: "Redis search concepts"
embedding: [0.12, -0.31, 0.07, 0.91]
```

### 11.1. Cấu trúc chung

```text
<field> VECTOR <algorithm> <attribute-count>
    TYPE <data-type>
    DIM <dimensions>
    DISTANCE_METRIC <metric>
    [more-attributes...]
```

Ví dụ với thuật toán `FLAT` và vector 4 chiều:

```redis
FT.CREATE idx:demo:vector ON HASH PREFIX 1 "demo:vector:doc:" SCHEMA title TEXT embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 4 DISTANCE_METRIC COSINE
```

Giải thích:

| Thành phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| `embedding` | Tên field | Chỗ lấy vector trong document |
| `VECTOR` | Kiểu trường | Dùng cho truy vấn tương đồng vector |
| `FLAT` | Thuật toán | Tìm kiếm chính xác theo phép duyệt phù hợp |
| `6` | Số token thuộc tính phía sau | Ba cặp tên–giá trị, **không phải 6 chiều** |
| `TYPE FLOAT32` | Kiểu phần tử vector | Mỗi thành phần là số thực 32-bit |
| `DIM 4` | Số chiều vector | Mỗi vector phải có đúng 4 phần tử |
| `DISTANCE_METRIC COSINE` | Thước đo | Độ xa/gần dựa trên cosine distance |

Lỗi phổ biến là tưởng `VECTOR FLAT 6` nghĩa là “vector 6 chiều”. **Số 6 đếm các tham số theo cặp**, còn số chiều do `DIM` quyết định.

Các distance metric phổ biến gồm `L2`, `IP` và `COSINE`. Phải dùng cùng định nghĩa khi tạo index và tạo/query embedding. Đổi thước đo có thể làm thay đổi thứ hạng kết quả và mức độ phù hợp của ứng dụng.

### 11.2. FLAT và HNSW

| Thuật toán | Đặc tính | Khi cân nhắc |
| --- | --- | --- |
| `FLAT` | Tìm kiếm exact trên những vector được lập chỉ mục | Tập dữ liệu vừa/nhỏ, cần chất lượng so khớp chính xác, kiểm thử |
| `HNSW` | Approximate nearest neighbors bằng đồ thị | Tập lớn, ưu tiên latency/tốc độ với đánh đổi bộ nhớ và recall |

Ví dụ HNSW:

```redis
FT.CREATE idx:demo:hnsw ON HASH PREFIX 1 "demo:hnsw:doc:" SCHEMA title TEXT embedding VECTOR HNSW 10 TYPE FLOAT32 DIM 384 DISTANCE_METRIC COSINE M 16 EF_CONSTRUCTION 200
```

Ở đây `10` biểu diễn **năm cặp tham số**, bao gồm `TYPE`, `DIM`, `DISTANCE_METRIC`, `M` và `EF_CONSTRUCTION`. `M`/`EF_CONSTRUCTION` là tham số thuật toán có ảnh hưởng tới bộ nhớ, thời gian xây index và chất lượng tìm kiếm. Không sao chép cấu hình HNSW sang mọi workload mà không đánh giá kích thước tập, recall, latency và memory.

Các thuật toán hoặc kiểu dữ liệu vector khác (ví dụ các cơ chế vector nén và SVS-VAMANA trên phiên bản hỗ trợ) có thể xuất hiện ở Redis mới hơn; cần kiểm tra khả năng của **server thực tế**. Bài này tập trung vào dạng schema nền tảng và không giả định mọi phiên bản hỗ trợ cùng tập tùy chọn.

### 11.3. HASH và JSON lưu embedding khác nhau

Với `ON HASH`, vector `FLOAT32` thường được gửi như **blob nhị phân** gồm các thành phần số thực theo đúng định dạng/endianness mà Redis Search yêu cầu; không thể viết:

```redis
HSET demo:vector:doc:1 embedding "0.12,-0.31,0.07,0.91"
```

rồi mặc định Redis Search sẽ đọc chuỗi CSV thành bốn số thực. Chuỗi đó không phải blob FLOAT32 hợp lệ. Client Java cần dùng một codec/bộ đóng gói `float[]` sang bytes đúng thứ tự, độ rộng và endian.

Với `ON JSON` ở phiên bản hỗ trợ, có thể lập chỉ mục một mảng số JSON:

```redis
FT.CREATE idx:demo:json-vectors ON JSON PREFIX 1 "demo:json-vector:" SCHEMA $.title AS title TEXT $.embedding AS embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 4 DISTANCE_METRIC COSINE
JSON.SET demo:json-vector:1 $ '{"title":"Redis search concepts","embedding":[0.12,-0.31,0.07,0.91]}'
```

Khai báo `DIM 4` yêu cầu mọi vector được lập chỉ mục có đúng bốn phần tử. Với một embedding model 384 chiều, schema phải là `DIM 384` và dữ liệu thực tế cũng phải có 384 thành phần. Không pha trộn embedding từ những model khác nhau vào cùng một field chỉ vì chúng đều là mảng số.

### 11.4. VECTOR field không phải tính năng bảo mật hay kiểm chứng ngữ nghĩa

Redis Search có thể tìm các vector gần nhau nhưng không tự hiểu một embedding có được tạo từ mô hình đúng, dữ liệu đúng quyền truy cập, hay nội dung có an toàn/chính xác hay không. Với RAG hoặc tìm kiếm tài liệu nội bộ, luôn kiểm tra quyền truy cập document khi xây index và trước khi trả kết quả; prefix không phải ranh giới bảo mật.

## 12. ON JSON: JSONPath và AS alias

Khác với Redis Hash phẳng, document JSON có thể chứa object lồng hoặc mảng:

```json
{
  "sku": "BK-101",
  "title": "Redis Search Essentials",
  "details": {
    "price": 299000,
    "stock": 12
  },
  "tags": ["books", "redis"]
}
```

Redis Search không tự lập chỉ mục mọi nút trong cây JSON. Cần xác định rõ JSONPath và alias:

```redis
FT.CREATE idx:demo:json-catalog ON JSON PREFIX 1 "demo:json-catalog:" SCHEMA $.sku AS sku TAG $.title AS title TEXT $.details.price AS price NUMERIC SORTABLE $.details.stock AS stock NUMERIC $.tags AS tags TAG
```

Sau đó:

```redis
JSON.SET demo:json-catalog:101 $ '{"sku":"BK-101","title":"Redis Search Essentials","details":{"price":299000,"stock":12},"tags":["books","redis"]}'
FT.SEARCH idx:demo:json-catalog "@tags:{redis}"
FT.SEARCH idx:demo:json-catalog "@price:[0 300000]"
```

Trong schema:

- `$.sku` là đường dẫn của `sku` trong JSON; alias là `sku`.
- `$.details.price` là đường dẫn lồng; alias `price` giúp truy vấn ngắn hơn.
- `$.tags` trỏ tới mảng tag; cách ánh xạ mảng được Redis Search quy định theo kiểu field và phiên bản.
- `ON JSON` yêu cầu khả năng RedisJSON tương ứng.

### 12.1. Khi nào dùng `$.tags`, khi nào dùng `$.tags[*]`?

JSONPath có thể trỏ tới **cả mảng** hoặc **các phần tử trong mảng**. Hỗ trợ và cách diễn giải phụ thuộc kiểu field:

- `TAG` thường có thể làm việc với mảng chuỗi trong JSON.
- `TEXT` có thể lập chỉ mục văn bản lấy từ nhiều vị trí theo quy tắc engine.
- `VECTOR` thường lấy một mảng số có `DIM` cố định.
- `NUMERIC` có thể cần chọn đúng đường dẫn đến số cần index.

Không viết mọi JSONPath dạng `$.field[*]` theo thói quen. Hãy kiểm thử với dữ liệu thật và xem hướng dẫn mapping JSON của Redis Search, nhất là khi một đường dẫn có thể khớp nhiều giá trị hoặc chứa `null`.

### 12.2. HASH hay JSON để triển khai tìm kiếm?

| Tiêu chí | HASH | JSON |
| --- | --- | --- |
| Cấu trúc | Field–value phẳng | Object/mảng lồng nhau |
| Khai báo nguồn field | Tên field, ví dụ `price` | JSONPath, ví dụ `$.details.price` |
| Giá trị vector | Blob nhị phân cho HASH | Có thể dùng mảng số JSON |
| Ghi dữ liệu | `HSET`, `HDEL` | `JSON.SET`, các lệnh RedisJSON |
| Truy cập lồng nhau | Thường tự mã hóa/flatten | Tự nhiên hơn |
| Trọng tâm thiết kế | Mô hình phẳng gọn, cập nhật field | Document cấu trúc, nested data |

Chọn một cách lưu theo **kiểu dữ liệu nguồn, nhu cầu cập nhật và hệ thống client**, không vì mọi giá trị của JSON đều trở thành searchable field tự động. Cả hai kiểu đều cần schema và prefix đúng.

## 13. Tùy chọn field: SORTABLE, NOINDEX, WEIGHT, INDEXEMPTY, INDEXMISSING

Khi thiết kế schema, nên tự trả lời từng field được dùng để **tìm kiếm, lọc, sắp xếp, hiển thị, hay tất cả**:

| Tùy chọn | Tác dụng | Đánh đổi |
| --- | --- | --- |
| `SORTABLE` | Chuẩn bị giá trị để `SORTBY` hiệu quả hơn | Tăng bộ nhớ index |
| `NOINDEX` | Không lập chỉ mục tìm kiếm cho field | Không thể dùng field như một trường lọc/search đã index |
| `WEIGHT n` | Tăng/giảm trọng số relevance của `TEXT` | Phải đánh giá ranking thực tế |
| `NOSTEM` | Vô hiệu stemming ở field TEXT | Ảnh hưởng khả năng match các biến thể |
| `SEPARATOR x` | Tách TAG trong HASH theo một ký tự | Cần thống nhất với nguồn dữ liệu |
| `CASESENSITIVE` | Phân biệt hoa/thường ở TAG | Query cần thống nhất cách viết |
| `INDEXEMPTY` | Index chuỗi rỗng với TEXT/TAG ở phiên bản hỗ trợ | Tăng khả năng truy vấn rỗng và chi phí tương ứng |
| `INDEXMISSING` | Cho truy vấn field không tồn tại ở phiên bản hỗ trợ | Thêm metadata chỉ mục |

Ví dụ minh họa field chỉ cần sắp xếp nhưng không cần tìm theo nội dung:

```redis
FT.CREATE idx:demo:sort-only ON HASH PREFIX 1 "demo:sort-doc:" SCHEMA title TEXT displayOrder NUMERIC SORTABLE NOINDEX
```

`displayOrder` có thể phục vụ sắp xếp, nhưng không được mặc định là trường NUMERIC index dùng để lọc khoảng. Nếu muốn cả lọc và sắp xếp, bỏ `NOINDEX`.

### 13.1. Tại sao không gắn SORTABLE cho tất cả?

`SORTABLE` tạo thêm cấu trúc hỗ trợ sắp xếp. Nếu một sản phẩm có hàng chục field TEXT dài nhưng chỉ sắp xếp theo `price` và `publishedAt`, hãy giới hạn `SORTABLE` ở những field thật sự cần thiết.

Nếu cần full-text trên `description` nhưng không bao giờ dùng `SORTBY description`, việc đánh dấu `description TEXT SORTABLE` có thể tốn bộ nhớ không cần thiết.

### 13.2. INDEXEMPTY và INDEXMISSING không có ở mọi phiên bản

Các tùy chọn `INDEXEMPTY` và `INDEXMISSING` được giới thiệu từ RediSearch **2.10**. Một server cũ hơn có thể từ chối lệnh `FT.CREATE` chứa những lựa chọn này.

Hai trạng thái khác nhau:

```text
Hash A: HSET demo:1 color ""
Hash B: không có field color
Hash C: HSET demo:3 color "red"
```

- `INDEXEMPTY` giải quyết việc index **giá trị rỗng** theo kiểu field được hỗ trợ.
- `INDEXMISSING` cho phép truy vấn **field thiếu hẳn** theo cú pháp/phiên bản tương ứng.

Không dùng chúng để thay thế quy tắc dữ liệu bắt buộc ở API: schema nghiệp vụ vẫn phải quy định field nào có thể thiếu, rỗng hoặc `null`.

### 13.3. Tùy chọn tổng thể khác tùy chọn field

Trong `FT.CREATE` còn có những tùy chọn cấp **index** như `LANGUAGE`, `STOPWORDS`, `NOOFFSETS`, `NOHL`, `NOFREQS`, `SKIPINITIALSCAN`, `FILTER` và `INDEXALL` (ở phiên bản hỗ trợ).

Không nhầm `NOOFFSETS` (ảnh hưởng khả năng highlight/exact search) với `NOINDEX` (không tạo inverted index cho một field). Các lựa chọn giảm metadata có thể tiết kiệm bộ nhớ nhưng làm mất một số khả năng truy vấn hoặc trình bày kết quả.

## 14. Ví dụ CLI hoàn chỉnh: tạo index trước khi ghi dữ liệu

Để kết quả dễ kiểm tra, tạo index trên một prefix thử nghiệm riêng:

### 14.1. Khai báo

```redis
FT.CREATE idx:demo:catalog:v1 ON HASH PREFIX 1 "demo:catalog:v1:product:" SCHEMA title TEXT WEIGHT 3.0 category TAG SEPARATOR "," brand TAG price NUMERIC SORTABLE stock NUMERIC status TAG
```

Nếu thành công, Redis trả:

```text
OK
```

Nếu index cùng tên đã tồn tại, Redis trả lỗi thay vì tự ghi đè schema hiện tại. Không xử lý lỗi “Index already exists” bằng cách lập tức xóa index production.

### 14.2. Ghi ba Hash nguồn

```redis
HSET demo:catalog:v1:product:101 title "Redis Practical Guide" category "books,technology" brand "ExamplePress" price 299000 stock 12 status active
HSET demo:catalog:v1:product:102 title "Java Backend Handbook" category "books,java" brand "ExamplePress" price 450000 stock 8 status active
HSET demo:catalog:v1:product:103 title "Redis Cookbook" category "books,technology" brand "OtherPress" price 390000 stock 0 status archived
```

Thêm một Hash **ngoài prefix**:

```redis
HSET demo:catalog:v1:category:books title "Books Category" category "books" price 100 stock 1
```

Key cuối không được index bởi `idx:demo:catalog:v1` vì tên khóa không bắt đầu bằng `demo:catalog:v1:product:`.

### 14.3. Kiểm tra các kiểu truy vấn

**Full-text TEXT:**

```redis
FT.SEARCH idx:demo:catalog:v1 "@title:Redis"
```

Trên dữ liệu mẫu, các sản phẩm có title chứa từ Redis gồm `101` và `103`.

**TAG theo danh mục:**

```redis
FT.SEARCH idx:demo:catalog:v1 "@category:{technology}"
```

**NUMERIC theo khoảng giá:**

```redis
FT.SEARCH idx:demo:catalog:v1 "@price:[250000 400000]"
```

**Kết hợp nhiều điều kiện:**

```redis
FT.SEARCH idx:demo:catalog:v1 "@category:{books} @status:{active} @price:[0 400000]" SORTBY price ASC LIMIT 0 10
```

Truy vấn này chọn sản phẩm thuộc danh mục `books`, trạng thái `active`, giá không quá 400.000 và sắp tăng theo giá. Với ba Hash ví dụ, `product:101` phù hợp; `102` vượt ngưỡng giá, `103` có trạng thái `archived`.

Đây là kiểm tra **ngữ nghĩa schema**, không phải một bài học toàn diện về parser của `FT.SEARCH`. Nếu truyền tên field, tag hay query chứa ký tự đặc biệt, cần dùng cú pháp escape/query dialect phù hợp.

### 14.4. Kiểm tra dữ liệu được index qua FT.INFO

```redis
FT.INFO idx:demo:catalog:v1
```

Các nhóm thông tin đáng xem:

- **index_definition**: `ON HASH`, prefix và các cấu hình liên quan.
- **attributes**: field nguồn, alias, kiểu và option.
- **num_docs**: số document đang được index.
- **indexing / percent_indexed** (khi có): tiến độ index dữ liệu nguồn đã tồn tại.
- **hash_indexing_failures** hoặc chỉ số lỗi tương đương (tùy phiên bản).
- Bộ nhớ của index, từ điển, các cấu trúc trường/sắp xếp.

Không bắt buộc mọi phiên bản trả đúng cùng danh sách key trong phản hồi `FT.INFO`; hãy đọc theo phiên bản server đang chạy.

### 14.5. Thử cập nhật và xóa

```redis
HSET demo:catalog:v1:product:101 price 350000 status archived
FT.SEARCH idx:demo:catalog:v1 "@status:{active} @price:[0 400000]"
DEL demo:catalog:v1:product:103
FT.SEARCH idx:demo:catalog:v1 "@title:Cookbook"
```

Với một index bình thường và hệ thống hoạt động đúng, Redis Search cập nhật kết quả khi các Hash nguồn được sửa hoặc xóa. Nhưng đây không phải lý do để bỏ qua xử lý lỗi ghi hoặc tin rằng mọi replica/failover đều có độ nhất quán mạnh tuyệt đối.

## 15. Tạo index khi document đã tồn tại: initial scan

Đây là khác biệt quan trọng giữa tạo index trên một database trống và tạo index trên dữ liệu đã chạy nhiều tháng.

Giả sử có hàng trăm nghìn Hash mang prefix `shop:product:` từ trước, sau đó mới gọi:

```redis
FT.CREATE idx:shop:products ON HASH PREFIX 1 "shop:product:" SCHEMA title TEXT price NUMERIC
```

Redis Search thường cần **quét và lập chỉ mục các document hiện có**; quá trình có thể chạy bất đồng bộ trong nền, nên `FT.CREATE` trả `OK` **không đồng nghĩa mọi dữ liệu lịch sử đã tìm được ngay**.

```mermaid
flowchart TD
    A["FT.CREATE thành công"] --> B["Index được định nghĩa"]
    B --> C["Quét các HASH/JSON đã có"]
    C --> D["Lập chỉ mục theo SCHEMA"]
    D --> E["FT.INFO: kiểm tra tiến độ và lỗi"]
    E --> F{"Đủ dữ liệu và không có lỗi quan trọng?"}
    F -->|"Chưa"| C
    F -->|"Đạt"| G["Cho phép ứng dụng sử dụng index mới"]
```

### 15.1. SKIPINITIALSCAN

`SKIPINITIALSCAN` chỉ thị Redis Search **không quét lại các document đã có tại lúc tạo index**:

```redis
FT.CREATE idx:demo:skip ON HASH PREFIX 1 "demo:skip:" SKIPINITIALSCAN SCHEMA title TEXT
```

Tùy chọn này hữu ích khi chủ động index dữ liệu mới hoặc có kế hoạch backfill riêng, nhưng dễ gây lỗi “document tồn tại trong Redis mà `FT.SEARCH` không tìm thấy”.

Không dùng `SKIPINITIALSCAN` chỉ để làm `FT.CREATE` trả kết quả nhanh hơn trong production nếu ứng dụng kỳ vọng tìm được toàn bộ dữ liệu cũ. Việc sửa/ghi lại document phù hợp sau đó có thể khiến nó được index; vì thế khi backfill, cần một quy trình xác định, có kiểm tra số lượng và lỗi.

### 15.2. Lỗi index một field có thể gây thiếu kết quả

Ví dụ:

```redis
FT.CREATE idx:demo:numeric-errors ON HASH PREFIX 1 "demo:numeric-error:" SCHEMA price NUMERIC
HSET demo:numeric-error:1 price 150000
HSET demo:numeric-error:2 price "one hundred"
FT.INFO idx:demo:numeric-errors
```

Hash thứ hai chứa chuỗi không thể parse thành số; Search có thể báo lỗi index tài liệu thay vì biến nó thành số hợp lệ. Cần kiểm tra thống kê lỗi và điều chỉnh dữ liệu/schema.

**Một index có `num_docs` thấp hơn số key có prefix không nhất thiết bị thiếu dữ liệu vì bug:** một phần key có thể sai kiểu dữ liệu, thiếu/không hợp lệ field, bị TTL xóa, quá trình initial scan chưa hoàn thành hoặc được loại bởi `FILTER`.

## 16. Quản lý vòng đời index và thay đổi schema

### 16.1. FT.INFO và kiểm tra schema thực tế

Khi deploy phiên bản ứng dụng mới, không chỉ kiểm tra “index tồn tại”, mà còn cần kiểm tra:

- `ON HASH/JSON` có đúng?
- `PREFIX` có đúng môi trường, tenant, loại entity?
- Danh sách field, alias và type có đúng mong đợi?
- Những field cần `SORTABLE` có được khai báo?
- Có lỗi index dữ liệu hoặc tiến độ initial scan chưa hoàn thành không?

Nếu schema thực tế không tương thích với ứng dụng, tìm kiếm có thể trả thiếu/sai kết quả mà không có exception trong từng query.

### 16.2. Thêm field bằng FT.ALTER

Redis Search có `FT.ALTER` để mở rộng schema bằng cách **thêm field** ở những phiên bản hỗ trợ:

```redis
FT.ALTER idx:demo:catalog:v1 SCHEMA ADD rating NUMERIC SORTABLE
```

Không coi `FT.ALTER` là cách thay đổi tùy ý mọi tính chất của field đã có, ví dụ đổi `price TEXT` thành `NUMERIC` mà không cần xây lại index. Những thay đổi lớn về type, prefix, thuật toán vector, số chiều vector và cách tổ chức dữ liệu thường cần **index mới** cùng kế hoạch backfill/migration.

### 16.3. Version hóa và đổi alias khi deploy

Một quy trình an toàn hơn cho thay đổi lớn:

```text
idx:products:v1    (schema cũ, đang phục vụ)
          |
          | tạo và kiểm tra song song
          v
idx:products:v2    (schema mới, đã index dữ liệu)
          |
          | chuyển alias ổn định
          v
products:search    (tên index logic mà ứng dụng truy vấn)
```

Redis Search hỗ trợ các lệnh quản lý alias như `FT.ALIASADD` và `FT.ALIASUPDATE` theo phiên bản. Thay vì buộc toàn bộ client đổi ngay tên index vật lý, có thể trỏ alias ổn định tới index mới sau khi đã xác minh dữ liệu và hiệu năng.

Không xóa `v1` ngay khi `FT.CREATE v2` vừa trả `OK`; cần đợi initial indexing hoàn tất, chạy thử query đại diện và có phương án rollback.

### 16.4. Cẩn trọng FT.DROPINDEX DD

```redis
FT.DROPINDEX idx:demo:catalog:v1
```

Lệnh trên **xóa index**, thông thường **không xóa các Hash/JSON nguồn**.

Ngược lại:

```redis
FT.DROPINDEX idx:demo:catalog:v1 DD
```

Tùy chọn `DD` yêu cầu xóa **các document nguồn được index**. Đây là thao tác nguy hiểm trên dữ liệu thật, nhất là khi index có prefix rộng hoặc quá trình indexing đang diễn ra. Không bao giờ dùng `DD` làm bước dọn index tự động nếu mục tiêu chỉ là thay schema.

Khi chỉ muốn xóa index thử nghiệm, không thêm `DD`. Muốn xóa luôn dữ liệu demo, hãy giới hạn và xác minh chính xác những key thử nghiệm cần xóa.

## 17. Ví dụ Java: tạo index cho Hash bằng Jedis

Ví dụ dưới đây theo nhóm API Jedis hiện đại được Redis hướng dẫn, với các lớp `RedisClient`, `FTCreateParams` và `SchemaField`. Tùy version Jedis, chữ ký và import có thể thay đổi; cần sử dụng version đã được dự án khóa trong dependency.

```java
import redis.clients.jedis.RedisClient;
import redis.clients.jedis.search.*;
import redis.clients.jedis.search.schemafields.*;

import java.util.Map;

public final class ProductSearchIndexExample {
    public static void main(String[] args) {
        RedisClient jedis = RedisClient.create("redis://localhost:6379");
        try {
            SchemaField[] schema = {
                TextField.of("title"),
                TagField.of("category"),
                NumericField.of("price")
            };

            String result = jedis.ftCreate(
                "idx:java:products",
                FTCreateParams.createParams()
                    .on(IndexDataType.HASH)
                    .addPrefix("demo:java:product:"),
                schema
            );

            System.out.println("Created index: " + result);

            jedis.hset(
                "demo:java:product:101",
                Map.of(
                    "title", "Redis Practical Guide",
                    "category", "books",
                    "price", "299000"
                )
            );

            SearchResult found = jedis.ftSearch(
                "idx:java:products",
                "@category:{books} @price:[0 300000]"
            );
            System.out.println("Matching documents: " + found.getTotalResults());
        } finally {
            jedis.close();
        }
    }
}
```

Ý nghĩa:

1. `FTCreateParams.on(IndexDataType.HASH)` tương ứng `ON HASH`.
2. `addPrefix("demo:java:product:")` tương ứng `PREFIX 1 "demo:java:product:"`.
3. `TextField.of`, `TagField.of` và `NumericField.of` khai báo field type.
4. `ftCreate` là thao tác **khởi tạo schema**, không phải lệnh nên gọi trong mọi request.
5. `hset` tạo document nguồn có key khớp prefix, Search tự theo dõi thay đổi.
6. `ftSearch` sử dụng **tên index**, không dùng Redis key của sản phẩm làm tên index.

Ví dụ giả định index chưa có. Nếu chạy lại chương trình, `FT.CREATE` cùng tên có thể báo lỗi đã tồn tại. Trong hệ thống thật, nên để một **migration/deployment step** có quyền rõ ràng tạo/đổi index, còn request path chỉ đọc/ghi document và truy vấn. Không làm `FT.DROPINDEX` để “sửa nhanh” mỗi khi gặp lỗi trùng tên index.

### 17.1. Kiểm soát kết nối và quyền

Connection URL chỉ là ví dụ local. Production cần cấu hình:

- Xác thực và TLS phù hợp;
- Timeout/retry theo loại lệnh;
- ACL tách quyền tạo/xóa index khỏi quyền truy vấn;
- Quản lý vòng đời `RedisClient` và kết nối theo khuyến nghị thư viện;
- Không log password, payload vector nhạy cảm hoặc query chứa dữ liệu cá nhân.

Khi phân quyền, `FT.CREATE` là thao tác quản trị index cần được hạn chế; không cấp cho mọi API user quyền tạo index tùy ý.

## 18. Kiểm thử schema và prefix

### 18.1. Kiểm thử đúng kiểu và đúng prefix

Tạo index:

```redis
FT.CREATE idx:test:products ON HASH PREFIX 1 "test:product:" SCHEMA title TEXT price NUMERIC
```

Ghi dữ liệu:

```redis
HSET test:product:1 title "Redis Essentials" price 100
HSET test:category:1 title "Redis Essentials" price 100
SET test:product:2 "Redis Essentials"
```

Kỳ vọng sau khi index có đủ dữ liệu:

- `test:product:1` có **prefix đúng và type HASH**, có thể được tìm theo `title`.
- `test:category:1` có type HASH nhưng **prefix sai**, không xuất hiện trong index.
- `test:product:2` có prefix đúng nhưng type **STRING**, không được xử lý như một Hash document.

```redis
FT.SEARCH idx:test:products "@title:Redis"
```

Với bộ dữ liệu này, document phù hợp là `test:product:1`.

### 18.2. Kiểm thử field được index và field không được khai

```redis
HSET test:product:1 privateNote "internal-only"
FT.SEARCH idx:test:products "@privateNote:internal-only"
```

Không được mong đợi truy vấn riêng trên `privateNote` hoạt động như một field có schema: nó không được khai trong `SCHEMA`. Ứng dụng vẫn có thể đọc field nguồn bằng `HGET` nếu có quyền, nhưng đó là thao tác khác với tìm kiếm bằng index.

### 18.3. Kiểm thử NUMERIC sai kiểu

```redis
HSET test:product:3 title "Invalid Price" price "not-a-number"
FT.INFO idx:test:products
```

Kiểm tra thống kê lỗi indexing thay vì giả định document thứ ba chắc chắn có mặt. Sau khi sửa `price` thành số hợp lệ, kiểm tra lại việc tài liệu có được đưa vào index và có truy vấn đúng bằng khoảng giá hay không.

### 18.4. Kiểm thử initial scan

Một kịch bản:

1. Tạo một số Hash `test:backfill:...` trước.
2. Tạo index mới `ON HASH PREFIX 1 "test:backfill:"`.
3. Theo dõi `FT.INFO` cho đến khi quá trình index dữ liệu cũ hoàn thành.
4. Xác nhận query tìm được dữ liệu đã có từ trước.
5. Tạo một index khác có `SKIPINITIALSCAN` và so sánh hành vi với các Hash cũ/chưa được ghi lại.

Không đánh dấu migration thành công chỉ vì server trả `OK` khi `FT.CREATE` mới được chấp nhận. Nếu index khởi tạo trên tập dữ liệu lớn, thời gian backfill có thể đáng kể.

### 18.5. Kiểm thử JSONPath và alias

Tạo document JSON có `details.price`, lập schema `$.details.price AS price NUMERIC`, rồi thử:

```redis
FT.SEARCH idx:demo:json-catalog "@price:[0 300000]"
```

Xác minh alias `price` trỏ đúng trường lồng và kết quả thay đổi khi `JSON.SET` sửa giá. Nếu phần lớn document thiếu `details`, đừng tự suy luận mọi document sẽ có `price=0`.

### 18.6. Kiểm thử vector schema

Với một field `VECTOR ... TYPE FLOAT32 DIM 4 DISTANCE_METRIC COSINE`, kiểm tra:

- Vector đúng **4 chiều** được index.
- Vector thiếu/thừa chiều bị phát hiện theo hành vi lỗi của server/client.
- Kiểu/định dạng blob của HASH và mảng số của JSON được mã hóa đúng.
- Vector query dùng cùng số chiều, kiểu dữ liệu và model đã thống nhất.
- Thay đổi embedding model hoặc metric có kế hoạch tạo index mới và đánh giá ranking.

Không cần chạy một mô hình ML lớn chỉ để kiểm tra syntax `FT.CREATE`; có thể dùng vector nhỏ trong bài test tích hợp độc lập.

## 19. Chẩn đoán: vì sao FT.SEARCH không thấy document?

Khi một document nằm trong Redis nhưng không xuất hiện trong kết quả, điều tra theo thứ tự:

1. **Đúng server và tên index?** Tránh truy vấn nhầm database, namespace hoặc index khác môi trường.
2. **`FT.INFO` có thấy index?** Nếu không, kiểm tra quá trình tạo schema và ACL.
3. **`ON HASH` hay `ON JSON`?** `TYPE key` giúp phân biệt key Hash với String; đối với JSON cần dùng lệnh RedisJSON tương ứng.
4. **Prefix có khớp nguyên văn?** Kiểm tra dấu phân cách `:`, tenant, environment prefix và lỗi đánh máy.
5. **Document có field được schema khai báo?** Alias JSONPath có đúng không, có field nested/mảng rỗng không?
6. **Giá trị có đúng kiểu?** `NUMERIC` có nhận số hợp lệ, `GEO` có tọa độ đúng, `VECTOR` có blob/dim/type đúng?
7. **Initial scan đã xong?** `FT.INFO` có đang báo indexing không; có dùng `SKIPINITIALSCAN` không?
8. **Query có đúng kiểu field?** TAG dùng cú pháp `@field:{value}`, NUMERIC dùng khoảng, TEXT có tokenization/stemming.
9. **Key có hết TTL hoặc bị xóa/eviction?** Dữ liệu nguồn không còn thì index có thể loại document.
10. **Có quy tắc `FILTER` hoặc giới hạn index khác không?** Prefix đúng nhưng filter có thể loại document.

### 19.1. Những lỗi dễ bị che giấu

| Dấu hiệu | Nguyên nhân phổ biến | Cách kiểm tra |
| --- | --- | --- |
| `unknown command 'FT.CREATE'` | Server không có Search hoặc quyền/cấu hình không phù hợp | Server version, feature, ACL |
| `Index already exists` | Migration chạy lại | Kiểm tra schema hiện tại, version hóa |
| Search thấy key ngoài loại thực thể | PREFIX quá rộng hoặc bỏ PREFIX | `FT.INFO` index_definition |
| Field `@status` không lọc được | Field không có schema, sai type hoặc alias | `FT.INFO` attributes |
| NUMERIC không tìm thấy vài Hash | Dữ liệu field không parse thành số | Kiểm tra field và indexing failures |
| JSON nested field không ra kết quả | JSONPath/AS sai | Kiểm tra document thực, schema và alias |
| VECTOR index báo lỗi | `DIM`/TYPE/bytes không khớp | Kiểm tra embedding và client codec |
| Dữ liệu có sẵn bị thiếu ngay sau FT.CREATE | Initial scan chưa hoàn thành | Quan sát tiến độ qua `FT.INFO` |
| Query tiếng Việt không đúng kỳ vọng | Tokenization, Unicode, stemming, query dialect | Test bộ dữ liệu tiếng Việt thực tế |
| Redis tăng RAM sau khi tạo index | Cấu trúc inverted/sort/vector index tốn bộ nhớ | `FT.INFO`, load test và memory budget |

## 20. Thiết kế hiệu năng, an toàn và vận hành

### 20.1. Index càng rộng càng tốn tài nguyên

Một chỉ mục theo mọi Hash trong database có thể vừa làm tăng thời gian index dữ liệu cũ, vừa tăng chi phí ghi khi document mới được cập nhật. Với các field `SORTABLE` và `VECTOR`, chi phí memory có thể đặc biệt đáng kể.

Nguyên tắc thực tế:

- Đặt **PREFIX hẹp** theo loại thực thể, namespace và nhu cầu tìm kiếm.
- Chỉ khai các field được sử dụng trong câu query quan trọng.
- Dùng `SORTABLE` cho field cần sắp xếp, không cho toàn bộ schema.
- Chọn `FLAT` hay `HNSW` dựa trên số vector, recall, latency và memory.
- Đo tốc độ ghi trước/sau khi tạo index, nhất là với Hash thay đổi thường xuyên.
- Theo dõi tiến độ backfill, lỗi index, memory của index và P95/P99 query latency.

### 20.2. Nhiều index trên cùng dữ liệu

Một Hash có thể khớp prefix của **nhiều index**. Mỗi index duy trì cấu trúc tìm kiếm riêng và có thể làm tăng chi phí write/memory. Tránh tạo nhiều index trùng mục đích chỉ để phục vụ từng endpoint nếu có thể dùng chung một schema mà vẫn hợp lý.

Ngược lại, gộp mọi loại tài liệu vào một index quá rộng có thể gây sai semantic field và làm khó phân quyền. Chọn điểm cân bằng theo truy vấn, tenant, độ lớn dữ liệu và vòng đời index.

### 20.3. Schema không phải cơ chế xác thực dữ liệu

`FT.CREATE` khai báo cách Search diễn giải field, **không tự biến Redis Hash thành một bảng quan hệ có khóa ngoại, unique constraint và validation nghiệp vụ**. Ví dụ, schema `price NUMERIC` không bảo đảm mọi producer đều gửi giá không âm. Những ràng buộc đó phải được kiểm tra ở ứng dụng hoặc nguồn dữ liệu chính.

### 20.4. Redis Search không tự bảo đảm quyền xem tài liệu

Một câu query trả ID của những document có thể chứa dữ liệu nhạy cảm. Nếu người dùng chỉ được xem sản phẩm/đơn hàng của tenant mình, không dựa duy nhất vào chuỗi prefix do client đưa vào.

Nên:

- Phân quyền truy vấn theo tenant ở tầng server/API.
- Dùng Redis ACL và cách cô lập phù hợp.
- Giới hạn dữ liệu được `RETURN` về client.
- Không đưa thông tin cá nhân bí mật vào vector/metadata không được phép hiển thị.
- Không cho untrusted input quyết định câu lệnh quản trị như `FT.CREATE` hoặc `FT.DROPINDEX`.

### 20.5. Index và độ tin cậy hệ thống

Index có thể cần tái tạo sau thay đổi cấu hình, schema hoặc phục hồi dữ liệu. Cần kế hoạch backup/restore, kiểm thử failover, migration theo version và đối soát nguồn dữ liệu. Nếu Redis đóng vai trò cache chỉ mục, xác định database nào là nguồn sự thật và cách xây lại index khi cần.

## 21. Bài tập và câu hỏi kiểm tra

### Bài 1 — Phân biệt tên index và prefix

Cho:

```redis
FT.CREATE idx:books ON HASH PREFIX 1 "shop:book:" SCHEMA title TEXT
```

**Câu hỏi:** `idx:books` và `shop:book:` có vai trò gì?

**Đáp án:** `idx:books` là tên index; `shop:book:` là chuỗi prefix để chọn Hash source key. Hai giá trị không hoán đổi cho nhau.

### Bài 2 — Prefix khớp sai

`PREFIX 1 "user"` có thể vô tình index những key nào ngoài `user:1`?

**Đáp án tham khảo:** `users:summary`, `username:1` hoặc `userSettings:1`, nếu là đúng kiểu dữ liệu. Nên dùng prefix có dấu phân cách rõ như `user:`.

### Bài 3 — Nhiều prefix

Viết phần `PREFIX` để index cả `shop:product:` và `shop:service:`.

**Đáp án:** `PREFIX 2 "shop:product:" "shop:service:"`.

### Bài 4 — Chọn type đúng

Một product có `name`, `sku`, `price`, `category`. Chọn type khi cần tìm theo tên, tìm đúng SKU, lọc khoảng giá và lọc danh mục.

**Đáp án:** `name TEXT`, `sku TAG`, `price NUMERIC`, `category TAG`. Nếu cần `SORTBY price` hiệu quả, thêm `SORTABLE` cho `price`.

### Bài 5 — JSONPath và alias

Tài liệu JSON có `{"details":{"price":199000}}`. Khai field để query bằng `@price`.

**Đáp án:** `$.details.price AS price NUMERIC` trong `SCHEMA`.

### Bài 6 — Vector

`FT.CREATE ... embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 384 DISTANCE_METRIC COSINE`: số `6` và `384` khác nhau thế nào?

**Đáp án:** `6` là số token thuộc tính của vector được khai (ba cặp tên–giá trị); `384` là số chiều của embedding.

### Bài 7 — Dữ liệu ngoài prefix

Index `ON HASH PREFIX 1 "product:"`, nhưng một document đang là `cart:product:123` với field `title` đúng schema. Nó có được index không?

**Đáp án:** Không. Key không bắt đầu bằng `product:`.

### Bài 8 — Dữ liệu đã tồn tại

Sau khi tạo index trên một database có một triệu Hash, `FT.CREATE` trả `OK`. Có chắc mọi document đã searchable ngay?

**Đáp án:** Không. Initial scan có thể chạy bất đồng bộ; phải theo dõi `FT.INFO` và kiểm tra hoàn tất trước khi chuyển production traffic.

### Bài 9 — SKIPINITIALSCAN

Ứng dụng cần index toàn bộ dữ liệu cũ, nhưng migration thêm `SKIPINITIALSCAN` để giảm thời gian tạo index. Điều gì có thể xảy ra?

**Đáp án:** Document cũ không được backfill tại thời điểm tạo, gây thiếu kết quả. Cần bỏ tùy chọn hoặc có kế hoạch backfill riêng.

### Bài 10 — NOINDEX và SORTABLE

Field `displayOrder NUMERIC SORTABLE NOINDEX` phù hợp cho nhu cầu gì? Có nên dùng nó để lọc khoảng với `@displayOrder:[0 10]` không?

**Đáp án:** Phù hợp khi cần sắp xếp theo trường nhưng không cần lập chỉ mục tìm/lọc theo NUMERIC; không nên kỳ vọng câu lọc khoảng hoạt động như field đã index.

### Bài 11 — FT.DROPINDEX

Khác nhau giữa `FT.DROPINDEX idx` và `FT.DROPINDEX idx DD`?

**Đáp án:** Lệnh đầu xóa index nhưng mặc định giữ document nguồn; lệnh có `DD` yêu cầu xóa cả các document nguồn được index. Không dùng `DD` khi chỉ muốn đổi schema.

### Bài 12 — Chọn mô hình lưu vector

Ứng dụng muốn lưu embedding như mảng số JSON và query similarity. Nên khai `ON HASH` hay `ON JSON`? Vì sao?

**Gợi ý:** `ON JSON` cho phép ánh xạ JSONPath tới mảng số vector trên phiên bản hỗ trợ. Với HASH, thường phải đóng gói embedding thành blob nhị phân theo định dạng TYPE/DIM của index.

## 22. Checklist trước khi đưa FT.CREATE vào production

- [ ] Server đang dùng hỗ trợ Redis Search và, nếu cần, RedisJSON.
- [ ] Đã chọn `ON HASH`/`ON JSON` đúng với kiểu lưu của document nguồn.
- [ ] Tên index có namespace/version phù hợp và không vô tình trùng schema cũ.
- [ ] `PREFIX` được khai tường minh, đủ dấu phân cách, không nhầm với wildcard.
- [ ] Các prefix trùng/chéo nhau đã được xem xét về chi phí index và dữ liệu nhạy cảm.
- [ ] Đã phân loại field theo pattern truy vấn: `TEXT`, `TAG`, `NUMERIC`, `GEO`, `VECTOR`.
- [ ] Với JSON, đường dẫn `JSONPath` và `AS alias` đúng, bao gồm nested field/mảng.
- [ ] Với TAG, đã thống nhất dấu phân cách và quy tắc chữ hoa/thường.
- [ ] Với TEXT, đã kiểm thử ngôn ngữ, Unicode, tokenization và trọng số `WEIGHT`.
- [ ] Với NUMERIC, đã xác thực dữ liệu nguồn và chỉ dùng `SORTABLE` khi cần.
- [ ] Với VECTOR, đã khớp `TYPE`, `DIM`, distance metric và cách serialize của HASH/JSON.
- [ ] Không nhầm `VECTOR FLAT 6` là embedding sáu chiều.
- [ ] Đã kiểm tra `FT.INFO` sau tạo index: định nghĩa, progress, số document, lỗi index.
- [ ] Không dùng `SKIPINITIALSCAN` khi vẫn cần dữ liệu cũ mà chưa có kế hoạch backfill.
- [ ] Đã tính chi phí RAM, CPU, tốc độ ghi và độ trễ query khi index nhiều field.
- [ ] Đã có kế hoạch migration/version/alias cho thay đổi schema lớn.
- [ ] Không dùng `FT.DROPINDEX ... DD` nếu không muốn xóa tài liệu nguồn.
- [ ] Đã kiểm soát ACL, tenant isolation, quyền tạo/xóa index và dữ liệu nhạy cảm.
- [ ] Đã kiểm thử kiểu sai, prefix sai, JSONPath sai, vector sai DIM, timeout và khởi tạo lại.

**Ghi nhớ:** `FT.CREATE` định nghĩa **một index tìm kiếm** chứ không tạo document nguồn. `ON` xác định kiểu document; `PREFIX` chọn những Redis key được index; `SCHEMA` quyết định field nào được lập chỉ mục và bằng kiểu gì. Đầu tư đúng vào prefix và schema từ đầu sẽ giúp tìm kiếm Redis đáng tin cậy hơn, giảm chi phí index và tránh những lỗi khó phát hiện khi tài liệu tồn tại trong Redis nhưng không thể tìm bằng `FT.SEARCH`.

## Tài liệu tham khảo

- [Redis — FT.CREATE: cú pháp, PREFIX và SCHEMA](https://redis.io/docs/latest/commands/ft.create/)
- [Redis — Schema definition: HASH, JSON, AS alias và nhiều prefix](https://redis.io/docs/latest/develop/ai/search-and-query/indexing/schema-definition/)
- [Redis — Field and type options](https://redis.io/docs/latest/develop/ai/search-and-query/indexing/field-and-type-options/)
- [Redis — Indexing JSON documents and vectors](https://redis.io/docs/latest/develop/ai/search-and-query/indexing/)
- [Redis — Vector search concepts, FLAT và HNSW](https://redis.io/docs/latest/develop/ai/search-and-query/vectors/)
- [Redis — Index management best practices](https://redis.io/docs/latest/develop/ai/search-and-query/best-practices/index-mgmt-best-practices/)
- [Redis — FT.DROPINDEX: lưu ý tùy chọn DD](https://redis.io/docs/latest/commands/ft.dropindex/)
- [Redis — Jedis: index and query HASH/JSON documents](https://redis.io/docs/latest/develop/clients/jedis/queryjson/)
