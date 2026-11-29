# FT.SEARCH, bộ lọc, sắp xếp và phân trang

## 1. Bài toán: truy vấn nhiều điều kiện trên dữ liệu Redis

Redis là nền tảng dữ liệu khóa–giá trị với String, Hash, Set, Sorted Set, Streams, TTL và các khả năng vận hành như persistence, replication, clustering. Các lệnh truyền thống như GET, HGET, SMEMBERS hoặc ZRANGE đặc biệt hiệu quả khi **đã biết key** hoặc cấu trúc truy cập. Nhưng một ứng dụng bán hàng có thể cần trả lời:

> Tìm sản phẩm có tên chứa “mouse”, thuộc danh mục electronics, giá từ 100 đến 800, còn hàng; sắp xếp theo giá tăng dần và hiển thị 20 kết quả mỗi trang.

Nếu chỉ dùng các lệnh Hash thông thường, ứng dụng có thể phải duy trì nhiều chỉ mục thủ công, hoặc quét rất nhiều key rồi lọc ở phía Java. **Redis Search** cung cấp khả năng tạo chỉ mục tìm kiếm trên dữ liệu Redis và truy vấn bằng **FT.SEARCH**: kết hợp từ khóa, bộ lọc field, sắp xếp và phân trang ngay tại lớp tìm kiếm.

~~~mermaid
flowchart LR
    A["Hash/JSON dữ liệu sản phẩm"] --> B["Search index: idx:catalog"]
    C["Ứng dụng Java"] --> D["FT.SEARCH: query + filter + sort + limit"]
    D --> B
    B --> E["ID bản ghi + field được yêu cầu"]
    E --> C
~~~

**Phân biệt quan trọng:** FT.SEARCH **không phải** lệnh bắt buộc có trên mọi Redis server cũ hoặc bản Redis chỉ cung cấp lệnh dữ liệu lõi. Nó thuộc khả năng **Redis Search/RediSearch**: có thể được cung cấp qua Redis Stack, module Search hoặc các phiên bản/phân phối Redis tích hợp chức năng tìm kiếm. Tên lệnh, khả năng indexing, vector và phiên bản DIALECT phải được kiểm chứng trên **chính server triển khai**. Đừng giả định một Redis instance chỉ chạy SET/GET sẽ nhận FT.SEARCH.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Tạo index nhỏ với **FT.CREATE** trên Redis Hash và hiểu quan hệ giữa dữ liệu gốc và trường được lập chỉ mục.
2. Viết truy vấn **FT.SEARCH** kết hợp TEXT, TAG và NUMERIC, hiểu toán tử AND/OR/NOT và xử lý trường thiếu.
3. Dùng **SORTBY**, **RETURN**, **WITHSCORES** và **LIMIT** để nhận đúng dữ liệu cần hiển thị.
4. Thiết kế phân trang ổn định tương đối, nhận biết giới hạn của **offset pagination** khi dữ liệu liên tục thay đổi.
5. Hạn chế đầu vào không an toàn, sử dụng **PARAMS/DIALECT** và allowlist cho field/sort.
6. Quan sát kế hoạch truy vấn, thử lệnh từ redis-cli, gọi từ Java và hiểu phần mở rộng sang tìm kiếm vector.

## 2. Trước khi FT.SEARCH: cần có index tìm kiếm

### 2.1. FT.SEARCH tìm trong index, không tự quét mọi Redis key

Mô hình logic gồm hai phần:

- **Dữ liệu nguồn:** Hash hoặc JSON được ứng dụng ghi bằng các lệnh tương ứng, ví dụ **HSET lab:catalog:p1001 ...**.
- **Chỉ mục Search:** định nghĩa tập key cần lập chỉ mục và cách diễn giải các field là **TEXT**, **TAG**, **NUMERIC**, **GEO**, **VECTOR**... Các query FT.SEARCH dùng index này để tìm tài liệu phù hợp.

Nếu đã tạo Hash nhưng không có index bao phủ key hoặc field cần tìm, FT.SEARCH không tự động biết phải tìm ở đâu. Nếu trường không được khai báo trong schema chỉ mục, truy vấn lọc theo trường đó thường không thể thực hiện như mong muốn.

Các field có nhiều vai trò:

| Khai báo | Đặc tính | Ví dụ |
| --- | --- | --- |
| **TEXT** | Phân tích văn bản thành token để tìm từ khóa; có thể áp dụng trọng số/relevance | title, description |
| **TAG** | Lọc giá trị phân loại/tập nhãn, phù hợp ID/danh mục/brand chuẩn hóa | category, brand |
| **NUMERIC** | Truy vấn khoảng số và so sánh | price, rating, stock |
| **GEO** | Lọc theo khoảng cách địa lý | location |
| **VECTOR** | Truy vấn tương đồng trên embedding | embedding |
| **SORTABLE** | Chuẩn bị field để dùng SORTBY hiệu quả và đúng cấu hình | price, created_at |

**SORTABLE không thay thế kiểu trường.** Ví dụ **price NUMERIC SORTABLE** vừa hỗ trợ lọc số vừa hỗ trợ sắp xếp; **category TAG** chỉ giúp lọc TAG và nếu cần sắp xếp theo category thì phải xem khả năng/cấu hình SORTABLE của trường đó.

### 2.2. Bộ dữ liệu lab nhất quán cho cả bài

Chỉ chạy trên môi trường Redis Search dành cho học tập. Tên key và index được đặt dưới tiền tố **lab:** để tránh trùng với dữ liệu vận hành.

~~~bash
redis-cli -p 6379 HSET lab:catalog:p1001 title "Wireless Mouse" description "Compact wireless mouse" category electronics brand alfa price 299 rating 4.6 stock 12 created_at 1764300001
redis-cli -p 6379 HSET lab:catalog:p1002 title "Mechanical Keyboard" description "RGB mechanical keyboard" category electronics brand beta price 899 rating 4.8 stock 5 created_at 1764300002
redis-cli -p 6379 HSET lab:catalog:p1003 title "USB-C Hub" description "Multiport USB-C hub" category electronics brand alfa price 459 rating 4.3 stock 0 created_at 1764300003
redis-cli -p 6379 HSET lab:catalog:p1004 title "Office Chair" description "Ergonomic desk chair" category furniture brand gamma price 1290 rating 4.4 stock 9 created_at 1764300004
redis-cli -p 6379 HSET lab:catalog:p1005 title "Desk Lamp" description "LED adjustable lamp" category home brand gamma price 350 rating 4.2 stock 16 created_at 1764300005
redis-cli -p 6379 HSET lab:catalog:p1006 title "Wireless Headphones" description "Bluetooth wireless audio" category electronics brand beta price 799 rating 4.5 stock 8 created_at 1764300006
redis-cli -p 6379 HSET lab:catalog:p1007 title "Budget Mouse" description "Basic optical mouse" category electronics brand alfa price 149 rating 3.8 stock 25 created_at 1764300007
redis-cli -p 6379 HSET lab:catalog:p1008 title "Portable Monitor" description "Lightweight external display" category electronics brand beta price 2499 rating 4.7 stock 4 created_at 1764300008
~~~

Các trường số được lưu trong Hash dưới dạng chuỗi biểu diễn số nhưng được Search phân tích theo **NUMERIC**. Trong thực tế, chuẩn hóa đơn vị tiền, score, timestamp, tên field và kiểu dữ liệu ngay khi ghi để tránh lỗi indexing/truy vấn.

### 2.3. Tạo index với FT.CREATE

~~~bash
redis-cli -p 6379 FT.CREATE idx:lab:catalog ON HASH PREFIX 1 "lab:catalog:" SCHEMA title TEXT WEIGHT 2.0 description TEXT category TAG brand TAG price NUMERIC SORTABLE rating NUMERIC SORTABLE stock NUMERIC SORTABLE created_at NUMERIC SORTABLE
~~~

Diễn giải:

| Thành phần | Ý nghĩa |
| --- | --- |
| **idx:lab:catalog** | Tên logic của index; **không** phải một Hash key sản phẩm |
| **ON HASH** | Lập chỉ mục từ các Redis Hash |
| **PREFIX 1 "lab:catalog:"** | Chỉ theo dõi các key phù hợp tiền tố chỉ định |
| **SCHEMA title TEXT ...** | Khai báo các field và cách Search đánh chỉ mục |
| **WEIGHT 2.0** | Tăng trọng số của title khi tính mức liên quan của kết quả text |
| **price NUMERIC SORTABLE** | Cho phép truy vấn khoảng giá và SORTBY price |

Nếu đã tạo index từ trước, FT.CREATE cùng tên có thể báo lỗi index tồn tại; **không được FT.DROPINDEX tùy tiện trong production**. Trong môi trường lab, nếu muốn tái lập từ đầu phải chủ động dọn đúng index/key của lab và hiểu tác động của lựa chọn xóa index riêng hay xóa kèm tài liệu.

### 2.4. Kiểm tra index đã sẵn sàng

~~~bash
redis-cli -p 6379 FT.INFO idx:lab:catalog
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" LIMIT 0 10
~~~

FT.INFO có thể hiển thị số tài liệu, schema và thống kê indexing. Khi tạo index trên các Hash đã tồn tại, quá trình lập chỉ mục ban đầu có thể cần thời gian; **đừng kết luận dữ liệu bị mất chỉ vì vừa tạo xong index và chưa thấy đủ kết quả**. Xem tiến độ indexing/field lỗi trên đúng phiên bản server; ngoài ra kiểm tra tiền tố, tên field, kiểu key và schema.

Nếu dataset đã được lập chỉ mục đầy đủ và không có dữ liệu lab khác cùng tiền tố, truy vấn **"*"** có **8 tài liệu**. Ký tự sao ở đây là truy vấn match-all trong cú pháp Search, **không phải** glob Redis SCAN hay cách thay thế cho KEYs.

### 2.5. Dữ liệu Hash và Redis JSON

Ví dụ trên chọn **ON HASH** để tập trung vào cú pháp FT.SEARCH. Với tài liệu Redis JSON, một index có thể dùng **ON JSON**, khai báo JSONPath và alias:

~~~text
FT.CREATE idx:json:catalog ON JSON PREFIX 1 "json:catalog:"
  SCHEMA $.title AS title TEXT $.price AS price NUMERIC SORTABLE
~~~

Đây là **mẫu sơ đồ cú pháp**, không phải lệnh nhiều dòng paste trực tiếp vào redis-cli. JSONPath và cách trả trường có thể khác ví dụ Hash, nhưng các ý tưởng query TEXT/TAG/NUMERIC/SORTBY/LIMIT vẫn áp dụng tương ứng. Yêu cầu server hỗ trợ Search và JSON.

## 3. FT.SEARCH: cấu trúc câu lệnh và kết quả trả về

### 3.1. Cú pháp rút gọn

~~~text
FT.SEARCH index query
  [NOCONTENT] [WITHSCORES]
  [INKEYS count key ...] [INFIELDS count field ...]
  [RETURN count field ...]
  [SORTBY field [ASC|DESC]]
  [LIMIT offset num]
  [PARAMS nargs name value ...]
  [DIALECT dialect]
~~~

FT.SEARCH còn nhiều tùy chọn khác như FILTER, GEOFILTER, HIGHLIGHT, SUMMARIZE, VERBATIM, SCORER và TIMEOUT. Bài này tập trung vào **lọc, sắp xếp và phân trang**, sẽ giới thiệu những tùy chọn cần thiết rồi mở rộng ở phần vận hành/vector.

Ví dụ:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "mouse" RETURN 3 title category price LIMIT 0 10
~~~

Ở dữ liệu lab, truy vấn tìm các sản phẩm có TEXT chứa token **mouse** (ví dụ Wireless Mouse, Budget Mouse). **RETURN 3** yêu cầu trả chỉ ba field title/category/price, thay vì toàn bộ field của mỗi kết quả.

### 3.2. Đọc cấu trúc kết quả thay vì dựa vào vị trí hiển thị

Phản hồi phụ thuộc **RESP2/RESP3**, client và các tùy chọn:

- **Số lượng kết quả phù hợp** ở phần metadata đầu câu trả lời (total hits trong cách biểu diễn phổ biến).
- Danh sách **document ID / Redis key** của các kết quả trong trang đang lấy.
- Các field/value theo RETURN hoặc nội dung mặc định; nếu WITHSCORES thì có thể thêm thông tin score.

Ví dụ về ý nghĩa:

~~~text
total_matches: 2
results:
  - id: lab:catalog:p1001
    fields: {title: Wireless Mouse, category: electronics, price: 299}
  - id: lab:catalog:p1007
    fields: {title: Budget Mouse, category: electronics, price: 149}
~~~

Đây là **dạng diễn giải**, không phải JSON nguyên bản bắt buộc của Redis. **Total matches khác số kết quả trả trong trang**: LIMIT 0 1 có thể chỉ trả một tài liệu dù total là hai. Các cơ chế tối ưu/phiên bản nhất định có thể làm cách đếm total và chi phí tính total khác nhau; nếu nghiệp vụ phụ thuộc vào số chính xác cho mọi chế độ truy vấn, kiểm chứng với phiên bản và tùy chọn thực tế.

### 3.3. RETURN, NOCONTENT, WITHSCORES

| Tùy chọn | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **RETURN n field...** | Chỉ trả các field cần dùng | **RETURN 3 title price category** |
| **NOCONTENT** | Trả ID kết quả, bỏ payload field | **FT.SEARCH idx "*" NOCONTENT** |
| **WITHSCORES** | Kèm điểm mức liên quan của kết quả tìm kiếm | Dùng khi hiển thị/đánh giá thứ hạng text |
| **INKEYS n key...** | Giới hạn truy vấn trong các document key được nêu | Hữu ích cho truy vấn tập key giới hạn |
| **INFIELDS n field...** | Giới hạn phạm vi khớp toàn văn vào các field được nêu | Không phải một filter TAG/NUMERIC |

**NOCONTENT** hữu ích khi chỉ cần danh sách key rồi quyết định truy xuất dữ liệu theo cách khác, nhưng việc đọc lại nhiều key sau đó có thể tạo thêm round trip và không tạo snapshot đồng bộ với lần tìm kiếm. **RETURN** thường giảm payload mà vẫn giữ một lời gọi.

### 3.4. Chế độ match-all và query trống

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" LIMIT 0 3
~~~

Truy vấn **"*"** tìm mọi tài liệu trong index, sau đó áp dụng SORTBY/LIMIT/RETURN nếu có. Đừng đưa một chuỗi trống hoặc khoảng trắng chưa kiểm soát vào FT.SEARCH rồi cho rằng nó luôn có ngữ nghĩa match-all như **"*"**. Khi người dùng không nhập từ khóa, ứng dụng nên có quy tắc rõ ràng: dùng **"*"** nếu cho phép duyệt danh mục, hoặc từ chối tìm kiếm rỗng nếu đó là chính sách sản phẩm.

## 4. Lọc văn bản (TEXT), nhãn (TAG) và khoảng số (NUMERIC)

Một tìm kiếm thực tế thường gồm nhiều điều kiện khác kiểu. **Không nên dùng cùng một cú pháp cho mọi field**: TEXT có khái niệm token và relevance, TAG dùng so khớp nhãn, NUMERIC cho phép lọc khoảng theo số.

### 4.1. TEXT: tìm theo từ khóa và field cụ thể

~~~bash
# Tìm token "mouse" trong những trường TEXT được lập chỉ mục.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "mouse" RETURN 2 title price

# Chỉ tìm token "wireless" ở trường title.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "@title:wireless" RETURN 2 title price

# Tìm theo cụm từ trong trường title.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@title:"wireless mouse"' RETURN 2 title price
~~~

**TEXT không đồng nghĩa so sánh chuỗi chính xác từng byte.** Search có thể token hóa, chuẩn hóa chữ hoa/chữ thường, loại stopword, stemming hoặc áp dụng các tùy chọn khác tùy cấu hình/ngôn ngữ. Với tên sản phẩm, tìm text có thể giúp bắt được các biến thể từ ngữ; với mã định danh chính xác (SKU), thường nên dùng TAG được chuẩn hóa thay vì dùng TEXT.

Truy vấn **@title:wireless** giới hạn tìm từ khóa trong trường title. Truy vấn cụm từ trong dấu nháy có ngữ nghĩa vị trí/cụm từ; không nên giả định mọi cách cấu hình TEXT đều cho kết quả tương đương một phép so khớp substring.

### 4.2. TAG: lọc theo danh mục/nhãn

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' RETURN 3 title category price

redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@brand:{alfa}' RETURN 3 title brand price

# Một trong hai danh mục.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{furniture|home}' RETURN 3 title category price
~~~

Ở dữ liệu lab, **@category:{electronics}** phù hợp sáu sản phẩm; **@category:{furniture|home}** phù hợp hai sản phẩm (chair và lamp). Dấu **|** biểu diễn OR giữa các TAG value trong một field.

**TAG là lựa chọn thích hợp cho nhãn phân loại**, nhưng không tự giải quyết mọi dữ liệu phức tạp:

- Các TAG có thể được phân tách theo dấu phân cách cấu hình. Với Hash, mặc định phổ biến là dấu phẩy; giá trị chứa dấu phân cách có thể tạo thành nhiều tag nếu không thiết kế escaping/SEPARATOR rõ ràng.
- Dấu cách, dấu ngoặc, dấu nháy và các ký tự có ý nghĩa trong cú pháp query có thể cần escape theo DIALECT; tránh tự nối trực tiếp chuỗi người dùng vào biểu thức **@field:{...}**.
- Chữ hoa/chữ thường trong TAG có hành vi phụ thuộc cấu hình/phân phối; hãy chuẩn hóa value trong dữ liệu và test trên phiên bản Search thực tế, không coi TAG luôn giống TEXT.
- Nếu lưu danh mục dạng **home decor** hoặc SKU chứa ký tự đặc biệt, thiết kế slug/ID ổn định như **home_decor** có thể giảm nhập nhằng cú pháp.

Một field TAG giúp lọc nhãn, **không tạo full-text matching**. Truy vấn **@category:{elect}** không có nghĩa là tìm mọi TAG bắt đầu bằng chuỗi elect trừ khi bạn cố ý sử dụng cú pháp truy vấn prefix được phiên bản hỗ trợ.

### 4.3. NUMERIC: lọc khoảng, biên đóng và biên mở

~~~bash
# Giá từ 100 tới 800, bao gồm hai đầu.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@price:[100 800]' RETURN 2 title price

# Giá lớn hơn 100 (không tính 100), tới 800 (có tính 800).
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@price:[(100 800]' RETURN 2 title price

# Còn ít nhất một sản phẩm trong kho.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@stock:[1 +inf]' RETURN 2 title stock

# Không cần giới hạn dưới.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@price:[-inf 800]' RETURN 2 title price
~~~

Trong biểu thức NUMERIC:

| Thành phần | Diễn giải |
| --- | --- |
| **@price:[100 800]** | 100 ≤ price ≤ 800 |
| **@price:[(100 800]** | 100 < price ≤ 800 |
| **@price:[100 (800]** | 100 ≤ price < 800 |
| **@price:[-inf +inf]** | Trường NUMERIC có giá trị số hợp lệ, không đặt giới hạn số |
| **@stock:[1 +inf]** | stock ≥ 1; thường dùng lọc còn hàng |

**Không nhầm khoảng NUMERIC với khoảng từ điển**. Nếu trường price bị khai báo TEXT/TAG hoặc dữ liệu không parse thành số, lọc theo NUMERIC sẽ không có ngữ nghĩa mong muốn. Giá tiền nên dùng đơn vị nhất quán, ví dụ số nguyên **đồng** hoặc **cent** theo hợp đồng để tránh sai số số thực trong các phép so sánh tiền tệ.

### 4.4. Trường không tồn tại, giá trị rỗng và NULL

Truy vấn **@price:[100 800]** chỉ khớp tài liệu được index với trường price số phù hợp. Một Hash thiếu trường price không tự được xem là price=0. Giá trị TEXT rỗng, TAG rỗng hay trường bị thiếu cũng có thể có hành vi index khác nhau tùy schema và phiên bản.

Không dùng:

~~~text
@stock:[0 0]
~~~

để kết luận “field stock không tồn tại”: biểu thức này tìm **stock bằng 0**, khác với missing. Nếu ứng dụng cần lọc tài liệu **thiếu field**, hãy xác định chính sách dữ liệu và khả năng truy vấn missing/null của đúng phiên bản Redis Search. Một số phiên bản hỗ trợ tùy chọn lập chỉ mục missing field hoặc các truy vấn tồn tại/không tồn tại; không giả định mọi server đều có cú pháp giống nhau.

Khi cần hành vi nhất quán giữa các phiên bản, đôi khi nên ghi một trường trạng thái có ý nghĩa rõ (ví dụ **has_price TAG**) hoặc sửa schema dữ liệu để các record có field bắt buộc, thay vì suy luận từ một giá trị mặc định mơ hồ.

## 5. Kết hợp bộ lọc bằng AND, OR, NOT và tùy chọn riêng

### 5.1. AND: nhiều điều kiện phải cùng thỏa

Ví dụ tìm **sản phẩm electronics có giá trong [100,800] và còn hàng**:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[100 800] @stock:[1 +inf]' RETURN 4 title category price stock SORTBY price ASC LIMIT 0 10
~~~

Các biểu thức đặt cạnh nhau thường mang nghĩa **AND** (tùy query dialect); kết quả lab là:

| Key | title | price | stock |
| --- | --- | ---: | ---: |
| **lab:catalog:p1007** | Budget Mouse | 149 | 25 |
| **lab:catalog:p1001** | Wireless Mouse | 299 | 12 |
| **lab:catalog:p1006** | Wireless Headphones | 799 | 8 |

**USB-C Hub** có price 459 nhưng stock=0 nên bị loại; Mechanical Keyboard 899 và Portable Monitor 2499 vượt ngưỡng giá.

### 5.2. OR: chấp nhận nhiều nhánh

~~~bash
# Nhãn category là furniture HOẶC home.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{furniture|home}' RETURN 3 title category price

# Hai nhánh query, nhóm bằng ngoặc.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '(@category:{home}|@category:{furniture})' RETURN 3 title category price
~~~

Khi kết hợp OR với những điều kiện khác, **đặt dấu ngoặc rõ ràng**:

~~~text
(@category:{electronics}|@category:{home}) @price:[100 800]
~~~

Biểu thức trên yêu cầu thuộc một trong hai danh mục **và** nằm trong khoảng giá. Không nên dựa vào suy đoán thứ tự ưu tiên của AND/OR khi điều kiện được ghép động; hãy dùng query builder hoặc sinh biểu thức với nhóm ngoặc được kiểm thử.

### 5.3. NOT: loại một tập

~~~bash
# Tất cả document, ngoại trừ category furniture.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '* -@category:{furniture}' RETURN 3 title category price
~~~

**Lưu ý phiên bản/dialect:** cú pháp toán tử phủ định và cách query parser xử lý những biểu thức chỉ gồm NOT hoặc match-all có thể khác nhau. Chọn DIALECT đã được ứng dụng kiểm thử, dùng nhóm điều kiện rõ ràng và kiểm tra trên dataset chứa field thiếu. NOT trên field TAG **không** tự có nghĩa tài liệu phải có field; record thiếu category có thể được xem khác với record mang giá trị furniture tùy biểu thức.

### 5.4. FILTER và GEOFILTER: cú pháp tùy chọn ngoài query

Ngoài biểu thức NUMERIC trong query, FT.SEARCH còn có dạng lọc số:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" FILTER price 100 800 SORTBY price ASC LIMIT 0 10
~~~

**FILTER** là tùy chọn lọc theo **field NUMERIC**, không phải cách tổng quát để lọc TAG hoặc TEXT. Với mã mới, viết trực tiếp **@price:[100 800]** trong query thường dễ ghép với các điều kiện khác hơn. Nếu có dữ liệu tọa độ và schema **GEO**, Search cũng hỗ trợ lọc địa lý bằng biểu thức hoặc **GEOFILTER**, với longitude/latitude/radius/unit được xác định rõ.

Đừng tạo **GEOFILTER location ...** trên index lab ở bài này vì chưa có field location GEO; lỗi “field không tồn tại/không đúng kiểu” khi đó là bình thường.

### 5.5. INKEYS, INFIELDS và phân biệt phạm vi

~~~bash
# Chỉ xét hai Redis document key đã biết.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" INKEYS 2 lab:catalog:p1001 lab:catalog:p1007 RETURN 2 title price

# Chỉ tìm token mouse trong title, không tìm trong description.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "mouse" INFIELDS 1 title RETURN 2 title price
~~~

**INKEYS** giới hạn tập document key được xét; **INFIELDS** giới hạn trường dùng cho tìm kiếm TEXT. Chúng không thay thế ACL/kiểm tra quyền theo tenant và không phải cơ chế phân trang. Với hệ multi-tenant, chỉ được truy vấn dữ liệu mà caller có quyền nhìn thấy; một filter tenant do client tùy ý gửi không phải cơ chế ủy quyền đáng tin cậy.

## 6. Sắp xếp với SORTBY và mức liên quan tìm kiếm

### 6.1. SORTBY dùng field đã được thiết kế cho việc sắp xếp

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' SORTBY price ASC RETURN 2 title price LIMIT 0 10
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' SORTBY price DESC RETURN 2 title price LIMIT 0 10
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" SORTBY created_at DESC RETURN 2 title created_at LIMIT 0 10
~~~

Ở index lab, **price** và **created_at** được khai báo **NUMERIC SORTABLE**. Nếu muốn SORTBY một field mới, thường cần sửa/recreate schema index theo phương án phù hợp; **không** thể dựa vào HSET trường đó rồi mặc định nó đã SORTABLE.

| Cú pháp | Thứ tự |
| --- | --- |
| **SORTBY price ASC** | Giá thấp đến cao |
| **SORTBY price DESC** | Giá cao đến thấp |
| **SORTBY rating DESC** | Điểm đánh giá cao đến thấp |
| **SORTBY created_at DESC** | Mới nhất trước (khi timestamp tăng theo thời gian) |

Sắp xếp trên trường TEXT/TAG cũng cần kiểm tra schema **SORTABLE** và ngữ nghĩa đối chiếu chữ; nếu cần thứ tự ngôn ngữ tự nhiên tiếng Việt, đừng suy ra Redis tự dùng locale/collation như database SQL. Có thể cần một **sort_key** chuẩn hóa hoặc thực hiện ở hệ thống có hỗ trợ collation phù hợp.

### 6.2. Khi không dùng SORTBY, kết quả có thứ tự nào?

Với tìm kiếm TEXT, Search có thể dùng **mức liên quan (relevance)** dựa trên score, trọng số trường, và thuật toán chấm điểm. Ví dụ:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "wireless" WITHSCORES RETURN 2 title price LIMIT 0 10
~~~

**WITHSCORES** cho phép quan sát điểm liên quan, nhưng điểm đó **không phải** trường **rating** của sản phẩm và cũng không phải **score Sorted Set**. Giá trị/phương pháp tính score có thể thay đổi khi thay schema, WEIGHT, SCORER, dữ liệu và phiên bản engine.

Với truy vấn **"*"** hoặc lọc thuần TAG/NUMERIC, không nên phụ thuộc thứ tự “tình cờ” khi thiếu SORTBY. Nếu giao diện có nút “sắp xếp giá”, hãy truyền SORTBY rõ ràng và kiểm thử thứ tự trong dữ liệu lab.

### 6.3. SORTBY thay đổi ưu tiên relevance

Một truy vấn tìm **mouse** có thể muốn kết quả liên quan nhất đứng đầu. Nhưng:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "mouse" SORTBY price ASC RETURN 2 title price LIMIT 0 10
~~~

lại ưu tiên **giá tăng dần**, không bảo đảm thứ tự relevance mặc định. Ứng dụng cần xác định chế độ:

- **Best match:** dựa trên mức liên quan của query TEXT.
- **Cheapest:** SORTBY price ASC.
- **Newest:** SORTBY created_at DESC.

Không tự ghép nhiều SORTBY liên tiếp và giả định engine hỗ trợ sort nhiều field như một mệnh đề SQL ORDER BY nhiều cột. Nếu cần nhiều tiêu chí tie-break, phải xác nhận khả năng của phiên bản Search hoặc thiết kế một trường **khóa sắp xếp tổng hợp** phù hợp.

### 6.4. Trường thiếu và score bằng nhau

Hai sản phẩm có cùng **price** có thể được trả theo thứ tự phụ thuộc nội bộ nếu chỉ SORTBY price; không nên xem đó là thứ tự ổn định theo ID. Tương tự, tài liệu thiếu price có thể được xếp khác nhau tùy cấu hình. Nếu UI yêu cầu phân trang nhất quán, cần quy ước xử lý:

1. Dữ liệu được truy vấn phải có trường sắp xếp cần thiết (hoặc lọc loại những record thiếu).
2. Khóa sắp xếp nên có ý nghĩa và phân biệt đủ tốt trong phạm vi sản phẩm.
3. Với nhiều kết quả cùng giá trị, cần tie-break ổn định ở mô hình dữ liệu hoặc cách truy vấn được engine hỗ trợ.
4. Dữ liệu thay đổi trong lúc người dùng chuyển trang vẫn là một vấn đề khác, không được giải quyết chỉ bằng SORTBY.

## 7. Phân trang với LIMIT: offset, kích thước trang và tổng kết quả

### 7.1. Cú pháp LIMIT và giá trị mặc định

~~~text
FT.SEARCH index query [SORTBY field ASC|DESC] LIMIT offset num
~~~

- **offset:** số kết quả đầu tiên bỏ qua, đánh từ 0.
- **num:** số kết quả tối đa muốn trả sau offset.
- Nếu không truyền LIMIT, FT.SEARCH thông thường có mặc định **LIMIT 0 10**.
- **LIMIT 0 0** thường được dùng để lấy phần thông tin tổng số kết quả mà không trả danh sách tài liệu.

Ví dụ cùng filter và cùng SORTBY:

~~~bash
# Trang đầu: 2 kết quả.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[100 800] @stock:[1 +inf]' SORTBY price ASC RETURN 2 title price LIMIT 0 2

# Trang kế tiếp: bỏ qua 2 kết quả đầu, nhận tối đa 2.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[100 800] @stock:[1 +inf]' SORTBY price ASC RETURN 2 title price LIMIT 2 2
~~~

Với dữ liệu lab không đổi, có **3** tài liệu phù hợp: trang đầu gồm Budget Mouse (149), Wireless Mouse (299); trang sau gồm Wireless Headphones (799). Trong mỗi kết quả, total matches là 3 nhưng số record hiển thị trang có thể chỉ là 2 hoặc 1.

### 7.2. Tính offset từ số trang

Với trang đánh số bắt đầu từ **1**:

\[
\text{offset} = (\text{page} - 1)\times\text{pageSize}
\]

Ví dụ:

| page | pageSize | offset | Cú pháp LIMIT |
| ---: | ---: | ---: | --- |
| 1 | 10 | 0 | **LIMIT 0 10** |
| 2 | 10 | 10 | **LIMIT 10 10** |
| 3 | 20 | 40 | **LIMIT 40 20** |
| 5 | 25 | 100 | **LIMIT 100 25** |

Ở API Java, kiểm tra **page ≥ 1**, **pageSize > 0**, giới hạn pageSize theo chính sách và dùng phép tính chống tràn số khi tính offset. Không nhận pageSize hàng triệu từ người dùng rồi truyền thẳng vào Redis.

### 7.3. Offset pagination không tạo snapshot

Giả sử trang 1 của danh sách SORTBY price ASC được lấy tại T1. Trước khi người dùng lấy trang 2 ở T2, một sản phẩm mới rẻ hơn được thêm hoặc một sản phẩm hiện có bị đổi giá:

~~~text
T1: [A(100), B(200), C(300), D(400)]   -> trang 1 LIMIT 0 2 = A,B
T2: [X(50),  A(100), B(200), C(300), D(400)]
    -> trang 2 LIMIT 2 2 = B,C
~~~

**B xuất hiện ở cả hai trang.** Nếu một tài liệu bị xóa trước trang 2, người dùng cũng có thể **bỏ sót** một tài liệu. Đây là hệ quả chung của offset pagination khi tập tìm kiếm thay đổi; không phải Redis tự bảo đảm snapshot nhất quán giữa hai câu lệnh FT.SEARCH riêng.

Giải pháp tùy yêu cầu:

- Nếu chỉ là **catalog UI** và chấp nhận dữ liệu chuyển động: dùng LIMIT nhưng nói rõ phân trang mang tính thời điểm.
- Nếu cần **xuất toàn bộ tập kết quả không lặp/không sót**: cần thiết kế checkpoint/snapshot hoặc quy trình duyệt được hỗ trợ; xem xét **FT.AGGREGATE WITHCURSOR** cho một số workload, nhưng không suy ra cursor đó tạo snapshot bất biến tuyệt đối.
- Nếu dùng **seek/keyset pagination**: cần trường sắp xếp và điều kiện “sau item cuối” đủ chặt cùng tie-break duy nhất, và engine/query phải hỗ trợ biểu diễn điều kiện ấy. Không coi offset lớn có thể thay bằng một keyset đơn giản trong mọi truy vấn TEXT/relevance.

### 7.4. Offset sâu và chi phí truy vấn

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" SORTBY price ASC LIMIT 100000 20
~~~

Lệnh trên chỉ yêu cầu 20 record, nhưng engine vẫn có thể phải tìm và xử lý nhiều ứng viên để bỏ qua 100.000 kết quả trước đó. Chi phí thường tăng đáng kể với **offset lớn**, đặc biệt khi filter rộng và SORTBY cần xét nhiều tài liệu.

**Không** dùng LIMIT offset rất lớn như một giải pháp tổng quát để export hàng triệu document. Thay vào đó, đánh giá pipeline xuất dữ liệu, cursor/aggregation có kiểm soát, hoặc nguồn dữ liệu phù hợp cho scan. Luôn đo trên dataset gần production và cấu hình server cụ thể.

### 7.5. Số kết quả và LIMIT 0 0

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' LIMIT 0 0
~~~

Yêu cầu trên thường trả phần tổng số kết quả phù hợp mà không trả tài liệu. Có thể sử dụng để kiểm tra lượng kết quả cần trình bày, nhưng việc đếm có chi phí và có thể bị ảnh hưởng bởi timeout/các tối ưu của phiên bản. Khi chạy các truy vấn được tối ưu theo SORTBY/LIMIT trên Redis Search mới, hãy xem khả năng **WITHCOUNT** nếu cần ép tính số kết quả đầy đủ theo tài liệu của đúng DIALECT/server; không giả định đây là một lựa chọn miễn phí.

Một API có thể trả:

~~~json
{
  "page": 1,
  "pageSize": 2,
  "totalMatches": 3,
  "items": [
    {"id": "lab:catalog:p1007", "title": "Budget Mouse", "price": 149},
    {"id": "lab:catalog:p1001", "title": "Wireless Mouse", "price": 299}
  ]
}
~~~

Đây là **response API minh họa**, không phải output gốc của FT.SEARCH. Không cần gọi thêm FT.SEARCH LIMIT 0 0 nếu response tìm kiếm hiện tại đã có total cần thiết; truy vấn đếm riêng có thể làm tăng tải và trả số khác tại thời điểm khác khi dữ liệu đang được cập nhật.

## 8. DIALECT, PARAMS và cách dựng truy vấn an toàn

### 8.1. Vì sao phải biết query DIALECT?

Redis Search hỗ trợ **DIALECT** để chọn quy tắc phân tích truy vấn và một số khả năng của engine. Qua các phiên bản, cú pháp và hành vi của query parser, vector search, wildcard, matching và tối ưu truy vấn có thể thay đổi. Ứng dụng nên:

- Xác định rõ phiên bản Redis/Redis Search được triển khai.
- Chọn **DIALECT** phù hợp với các tính năng dùng; khi cần có thể truyền **DIALECT 2** hoặc dialect khác đã kiểm chứng.
- Không suy ra “client và server mới nhất” có chung mặc định. Nhiều cài đặt có cấu hình default dialect riêng.
- Kiểm thử cùng một corpus và các query phức tạp khi nâng phiên bản Redis hoặc module.

Ví dụ:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[100 800]' RETURN 2 title price SORTBY price ASC LIMIT 0 10 DIALECT 2
~~~

Trên một số phiên bản mới, **DIALECT 4** có tối ưu quan trọng cho SORTBY/LIMIT, đặc biệt lọc NUMERIC. Nhưng không nên thay dialect chỉ với mục tiêu giảm latency khi chưa kiểm tra kết quả, total count và chính sách timeout tương thích với API.

### 8.2. PARAMS giúp tách giá trị khỏi cú pháp query

Ví dụ truyền biên khoảng giá bằng **PARAMS**:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[$min $max]' SORTBY price ASC RETURN 2 title price LIMIT 0 5 PARAMS 4 min 100 max 800 DIALECT 2
~~~

**PARAMS 4** nghĩa là có bốn đối số **name value name value**, tức hai cặp biến **min=100** và **max=800**. Khi engine hỗ trợ trong DIALECT này, query dùng **$min** và **$max** để tham chiếu giá trị, thay vì ứng dụng ghép chuỗi số trực tiếp vào biểu thức tìm kiếm.

PARAMS cũng đặc biệt quan trọng với query vector, vì giá trị embedding là **binary blob**, không thể an toàn/đúng định dạng bằng cách coi nó là một chuỗi người dùng.

**Giới hạn cần nhớ:** PARAMS không thay thế việc kiểm tra quyền, không tự sửa mọi lỗi escaping ở mọi vị trí query, và không nhất thiết cho phép thay thế tên trường hay tên SORTBY tùy ý. Cần phân biệt rõ **value được phép truyền như tham số** với **cú pháp/field/schema** phải được kiểm soát ở phía server ứng dụng.

### 8.3. Chống query injection và lọc đầu vào

Không dựng query kiểu:

~~~text
query = "@category:{" + rawUserInput + "} @price:[100 800]"
~~~

khi rawUserInput do bên ngoài kiểm soát. Một TAG value chứa **}**, **|**, dấu ngoặc hoặc toán tử có thể làm sai cú pháp hoặc thay đổi nghĩa logic; văn bản tìm kiếm chứa ký tự đặc biệt cũng có thể được parser diễn giải thành toán tử.

Một cách triển khai an toàn hơn:

1. **Allowlist** tên field cho phép lọc, ví dụ category, brand, price, stock; không cho client gửi nguyên biểu thức **@arbitraryField:**.
2. Chuẩn hóa category/brand thành **ID hoặc slug** được xác thực, chẳng hạn chỉ chữ cái, số và dấu gạch dưới. Nếu cho phép giá trị tự do, sử dụng hàm escape tương thích với đúng DIALECT/cách mã hóa.
3. Kiểm tra biên min/max là số hợp lệ và min ≤ max; không chấp nhận NaN hoặc vô cực nếu API không định nghĩa.
4. Allowlist sort: priceAsc, priceDesc, newest, relevance; ánh xạ sang các field SORTABLE và chiều sắp xếp cố định.
5. Giới hạn LIMIT/page/offset, time budget và số field RETURN để ngăn truy vấn quá rộng.
6. Áp dụng **authorization** theo tenant/quyền truy cập ở tầng ứng dụng và nguồn dữ liệu; chỉ gửi filter tenant không phải biện pháp bảo mật nếu caller có thể vượt qua nó.

Ví dụ, client gửi **sort=priceAsc** thay vì gửi nguyên chuỗi **SORTBY price ASC**. Server ánh xạ giá trị enum này sang cú pháp đã kiểm chứng. Tương tự, client không được chọn tên index tùy ý để tìm dữ liệu ngoài phạm vi của mình.

### 8.4. Tìm kiếm từ khóa không nên bị nhầm với điều khiển cú pháp

Người dùng có thể nhập:

~~~text
USB-C hub
mouse (wireless)
summer sale: 2026
~~~

Dấu gạch nối, ngoặc và dấu hai chấm có ý nghĩa trong cú pháp Search. Nếu định truyền chúng như **text literal**, phải escape/quote theo dialect hoặc dùng API query builder có hỗ trợ, thay vì ghép trực tiếp vào query như mã nguồn.

Ngay cả khi escape cú pháp hoàn hảo, tokenization, stemming và stopwords vẫn ảnh hưởng nghĩa tìm kiếm. Bài toán “tìm substring chính xác từ khóa trong mọi ngôn ngữ” không tương đương với full-text search; hãy chọn TEXT/TAG/cấu hình analyzer theo dữ liệu thực.

## 9. Hiệu năng: index, filter, sort và số kết quả

### 9.1. Query rộng rồi lọc ở Java thường không hiệu quả

Một cách làm thiếu hiệu quả:

~~~text
FT.SEARCH idx "*"
  -> trả hàng nghìn sản phẩm
  -> Java lọc category/price/stock
  -> Java sắp xếp
  -> Java lấy 20 record đầu
~~~

Nhược điểm là:

- Redis phải gửi nhiều dữ liệu qua mạng không cần thiết.
- Java dùng RAM/CPU để xử lý kết quả, dù Search đã có index.
- Nếu FT.SEARCH mặc định chỉ trả một trang (ví dụ 10 record), phía Java thậm chí **lọc trên một tập không đầy đủ**, làm kết quả sai.
- Khó biết tổng số match thật khi việc lọc/sắp xếp được tách giữa server và client.

Thay bằng query có điều kiện và LIMIT:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[100 800] @stock:[1 +inf]' SORTBY price ASC RETURN 3 title price stock LIMIT 0 20
~~~

Đây là cách đưa **các điều kiện index có thể xử lý** xuống server. Tuy nhiên, không phải mọi phép tính Java/SQL đều có thể được diễn đạt bằng query Search; với các điều kiện phức tạp cần aggregation, JOIN hoặc transaction, hãy đánh giá hệ dữ liệu phù hợp.

### 9.2. Index không miễn phí

Khi tạo index với các field TEXT/TAG/NUMERIC/SORTABLE, Redis Search phải lưu cấu trúc phục vụ truy vấn. Điều đó tiêu thụ bộ nhớ và tăng công việc khi dữ liệu được cập nhật.

| Thiết kế | Lợi ích | Chi phí/đánh đổi |
| --- | --- | --- |
| TEXT cho title/description | Tìm từ khóa, xếp hạng relevance | Token index, chi phí cập nhật văn bản |
| TAG cho category/brand | Lọc nhanh theo nhãn | Chuẩn hóa/escaping, index TAG |
| NUMERIC cho price/stock | Lọc khoảng, thống kê | Tốn bộ nhớ index, cần kiểu số hợp lệ |
| SORTABLE cho price/created_at | SORTBY đúng chức năng, có thể tối ưu truy vấn | Metadata/index thêm; chi phí khi cập nhật field |
| RETURN vài field | Giảm dữ liệu trả về | Cần hợp đồng API rõ các field phải có |
| LIMIT nhỏ | Giảm payload/tránh đọc quá nhiều record | Offset sâu vẫn có thể tốn CPU |
| Index bao phủ mọi Hash trong Redis | Dễ query toàn hệ thống | Rủi ro tốn RAM và vô tình index dữ liệu ngoài mục tiêu |

Thiết kế **PREFIX** theo loại tài liệu/tenant hợp lý thay vì index mọi key bằng một prefix quá rộng. Mỗi field thêm vào schema nên phục vụ một nhóm truy vấn cụ thể, không mặc định cần lập chỉ mục mọi giá trị đang có.

### 9.3. FT.INFO, FT.EXPLAIN và FT.PROFILE

Những lệnh hữu ích để chẩn đoán trên server có Redis Search:

~~~bash
# Kiểm tra metadata, số tài liệu và lỗi lập chỉ mục.
redis-cli -p 6379 FT.INFO idx:lab:catalog

# Xem parser hiểu biểu thức query ra sao.
redis-cli -p 6379 FT.EXPLAIN idx:lab:catalog '@category:{electronics} @price:[100 800]' DIALECT 2

# Kiểm tra hồ sơ thực thi truy vấn (cú pháp phù hợp Redis Search hỗ trợ).
redis-cli -p 6379 FT.PROFILE idx:lab:catalog SEARCH QUERY '@category:{electronics} @price:[100 800]' SORTBY price ASC LIMIT 0 10
~~~

**FT.EXPLAIN** hữu ích khi AND/OR, nhóm ngoặc hoặc wildcard không cho kết quả như dự đoán. **FT.PROFILE** giúp quan sát các bước và thời gian thực thi query; dùng trên môi trường phù hợp và tránh chạy phân tích nặng không kiểm soát trong giờ cao điểm.

Cần kiểm tra trường **indexing status**, số tài liệu và các lỗi indexing/field trên đúng phiên bản FT.INFO, vì tên/định dạng metric có thể thay đổi. Index vừa tạo từ nhiều key có thể đang được xây dựng; một kết quả tìm kiếm thiếu lúc đầu không nhất thiết là bug trong query.

### 9.4. Bộ lọc selectivity và kế hoạch thực thi

Ví dụ hai filter:

~~~text
@category:{electronics}    -> trả 60% sản phẩm
@price:[100 200]           -> trả 2% sản phẩm
~~~

**Selectivity** là khả năng thu hẹp số tài liệu của một điều kiện. Engine Search có thể tối ưu giao các iterator/filter theo dữ liệu và kiểu index; người lập trình không nên nghĩ rằng thứ tự viết token trong query luôn quyết định thứ tự xử lý vật lý.

Để cải thiện hiệu năng:

- Dùng những field và điều kiện có index thích hợp thay vì lọc trễ ở Java.
- Chỉ RETURN field cần dùng.
- Chọn SORTABLE cho trường sắp xếp quan trọng.
- Giới hạn pageSize, độ sâu offset và chiều rộng query.
- Đo trên dữ liệu thực: tỷ lệ match, phân phối giá, tỷ lệ thiếu field và số record mỗi tenant.
- Khi query phức tạp, dùng profiling trước khi tạo thêm index hoặc đổi schema.

### 9.5. Timeout và kết quả không đầy đủ

FT.SEARCH có các cơ chế timeout và chính sách xử lý timeout phụ thuộc phiên bản/cấu hình. Một server có thể trả lỗi khi query vượt thời gian, hoặc có chính sách trả kết quả một phần trong tình huống giới hạn thời gian.

Ứng dụng nên phân biệt:

- **Kết quả hợp lệ có 0 match:** query thực sự không khớp tài liệu nào.
- **Lỗi cú pháp/field/index:** cần sửa query hoặc cấu hình, không retry mù.
- **Timeout phía Redis hoặc phía client:** chưa chắc query đã hoàn tất; không khẳng định total hoặc phân trang đầy đủ.
- **Kết quả một phần (nếu cấu hình cho phép):** không trình bày như danh sách hoàn chỉnh không có điều kiện.

Nếu yêu cầu kết quả chính xác để tính phí hoặc ra quyết định ràng buộc, phải chọn thiết kế dữ liệu/kiểm soát query phù hợp hơn, thay vì tin mọi phản hồi của search đều là snapshot hoàn chỉnh.

## 10. FT.SEARCH kết hợp tìm kiếm vector: vị trí của filter và LIMIT

Trong hệ thống đề xuất sản phẩm hoặc tìm kiếm ngữ nghĩa, Redis Search có thể lập chỉ mục **VECTOR** và dùng **FT.SEARCH** để kết hợp:

1. **Bộ lọc metadata:** category, tenant, price, trạng thái sản phẩm.
2. **Độ tương đồng embedding:** truy vấn các vector gần vector đại diện cho câu hỏi của người dùng.
3. **Sắp xếp theo khoảng cách vector** hoặc lựa chọn thứ hạng khác.
4. **LIMIT** để lấy số ứng viên cần hiển thị.

Sơ đồ:

~~~mermaid
flowchart LR
    A["Câu hỏi người dùng"] --> B["Embedding model"]
    B --> C["Vector truy vấn (binary)"]
    D["Filter category/price/tenant"] --> E["FT.SEARCH hybrid KNN"]
    C --> E
    E --> F["Top-K ứng viên"]
    F --> G["Sắp xếp, RETURN, LIMIT"]
    G --> H["Kết quả cho Java/UI"]
~~~

### 10.1. Cú pháp minh họa, không phải lệnh chạy độc lập

Một **mẫu logic** của truy vấn KNN kết hợp metadata filter:

~~~text
FT.SEARCH idx:semantic
  '(@category:{electronics} @price:[100 800])=>[KNN 20 @embedding $query_vec AS vector_distance]'
  PARAMS 2 query_vec <binary-blob>
  SORTBY vector_distance ASC
  LIMIT 0 10
  DIALECT 2
~~~

Mẫu này **không chạy trực tiếp** trên dataset catalog Hash của bài: index lab **chưa** có field VECTOR embedding, giá trị **binary-blob** là chỗ mô tả cần thay bằng mảng bytes được đóng gói đúng kiểu/dimension/endianness/distance metric của schema index. Với các phiên bản Search có hỗ trợ vector KNN, DIALECT phù hợp là điều kiện thiết yếu.

**KNN 20** là phạm vi ứng viên gần nhất theo ngữ nghĩa vector (sau điều kiện filter theo quy tắc của engine), còn **LIMIT 0 10** là số kết quả tối đa trả về trang hiện tại. Nếu muốn phân trang sâu trong tập KNN, việc chỉ tăng offset mà giữ K=20 có thể không đem lại kết quả kỳ vọng sau 20 ứng viên; phải cân nhắc K, filter selectivity và chi phí truy vấn.

### 10.2. Filter có thể thay đổi chất lượng và chi phí tìm kiếm vector

Nếu query vector tìm sản phẩm gần một embedding, nhưng filter category rất hẹp, số ứng viên khả dụng giảm. Tùy engine/index algorithm và selectivity, chiến lược pre-filter/post-filter hoặc hybrid iterator có thể ảnh hưởng đáng kể đến latency và recall. Đừng suy ra một cú pháp filter luôn có cùng chi phí với tìm kiếm TEXT/NUMERIC.

Với kết quả vector, khoảng cách nhỏ thường có nghĩa gần hơn ở nhiều metric như L2/COSINE, nhưng **đơn vị và chiều so sánh** phụ thuộc cấu hình metric; không coi vector distance là điểm relevance text hay rating sản phẩm.

Khi đưa tìm kiếm vector vào API, phải test đồng thời **recall@K, latency p95/p99, giới hạn tenant, độ chính xác filter và thứ tự sort**, không chỉ xem câu lệnh có chạy thành công hay không.

## 11. Java client: gọi FT.SEARCH và xây API phân trang

Ví dụ dưới đây dùng **Jedis** với API Redis Search, vì nó cung cấp lớp **Query** và **SearchResult** khá trực quan cho bài toán lọc/sort/page. Đây là một lựa chọn Java client, không phủ nhận Lettuce: với Lettuce, hãy dùng API Search tương thích phiên bản (nếu có) hoặc đường gửi lệnh module được client hỗ trợ, không giả định FT.SEARCH thuộc Redis core trong mọi API.

### 11.1. Dữ liệu đầu vào nên là cấu trúc, không phải raw query

Thay vì để frontend gửi một chuỗi FT.SEARCH hoàn chỉnh, một API có thể nhận:

~~~json
{
  "category": "electronics",
  "minPrice": 100,
  "maxPrice": 800,
  "inStock": true,
  "sort": "priceAsc",
  "page": 1,
  "pageSize": 2
}
~~~

Backend có trách nhiệm xác thực kiểu/miền dữ liệu, kiểm tra quyền, ánh xạ sort vào field được cho phép, rồi tạo **Query** tương ứng. Với hệ multi-tenant cần lấy tenant từ phiên đăng nhập/phân quyền đáng tin cậy thay vì tin rằng client có thể tự khai báo tenant tùy ý.

### 11.2. Ví dụ đầy đủ với Jedis

Ví dụ minh họa API Jedis phổ biến (các package/overload có thể khác giữa major version; khóa phiên bản dependency và đối chiếu JavaDoc):

~~~java
import redis.clients.jedis.JedisPooled;
import redis.clients.jedis.search.Document;
import redis.clients.jedis.search.Query;
import redis.clients.jedis.search.SearchResult;
import java.util.Set;

public final class ProductSearchExample {
    private static final String INDEX = "idx:lab:catalog";
    private static final Set<String> CATEGORIES =
            Set.of("electronics", "furniture", "home");

    private ProductSearchExample() {}

    static Query buildQuery(
            String category, long minPrice, long maxPrice,
            int page, int pageSize) {
        // Allowlist giúp category không biến thành cú pháp TAG do user nhập.
        if (!CATEGORIES.contains(category)) {
            throw new IllegalArgumentException("Unknown category");
        }
        if (minPrice < 0 || maxPrice < minPrice) {
            throw new IllegalArgumentException("Invalid price range");
        }
        if (page < 1 || pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Invalid pagination");
        }

        long offset = (page - 1L) * pageSize;
        if (offset > 10_000L) {
            throw new IllegalArgumentException("Page too deep");
        }

        String filter = "@category:{" + category + "} "
                      + "@price:[" + minPrice + " " + maxPrice + "] "
                      + "@stock:[1 +inf]";

        return new Query(filter)
                .returnFields("title", "category", "price", "stock")
                .setSortBy("price", true) // true = ascending
                .limit((int) offset, pageSize);
    }

    public static void main(String[] args) {
        Query query = buildQuery("electronics", 100, 800, 1, 2);

        try (JedisPooled jedis = new JedisPooled("127.0.0.1", 6379)) {
            SearchResult result = jedis.ftSearch(INDEX, query);

            System.out.println("Total matches: " + result.getTotalResults());
            for (Document doc : result.getDocuments()) {
                System.out.println("Key: " + doc.getId());
                System.out.println("Fields: " + doc.getProperties());
            }
        }
    }
}
~~~

Với dataset lab đã index đủ, **getTotalResults()** tương ứng ba sản phẩm thỏa filter, còn **getDocuments()** chỉ chứa tối đa hai document của trang 1. Không dựa vào thứ tự duyệt của Map các field; giao diện nên ánh xạ field theo tên, kiểm tra null/kiểu rồi tạo DTO ổn định.

Đoạn code cố ý chỉ allowlist category có ba lựa chọn và chỉ sử dụng **priceAsc** cố định. Nếu API hỗ trợ nhiều lựa chọn sort, dùng enum/whitelist ánh xạ sang:

~~~text
priceAsc   -> SORTBY price ASC
priceDesc  -> SORTBY price DESC
newest     -> SORTBY created_at DESC
relevance  -> không SORTBY khi dùng truy vấn TEXT
~~~

Không để frontend truyền tên SORTBY tùy ý hoặc toàn bộ chuỗi truy vấn Redis. Nếu category trong domain không phải slug an toàn, phải dùng PARAMS/escape tương thích hoặc cấu trúc mã định danh được chuẩn hóa.

### 11.3. Những trường hợp Java cần xử lý riêng

| Trường hợp | Tín hiệu | Hướng xử lý |
| --- | --- | --- |
| Không có match | Total=0, danh sách rỗng | Trả trang rỗng hợp lệ |
| Trang vượt số match | Total có thể >0 nhưng items rỗng | Không coi là Redis lỗi; quyết định UI |
| Field price không có | Document thiếu field trả về | DTO nullable hoặc coi dữ liệu không hợp lệ theo schema |
| Index chưa tồn tại | Redis Error reply | Kiểm tra cấu hình tạo index/triển khai |
| Filter sai cú pháp | Redis Error reply | Sửa query builder; tránh retry nguyên câu sai |
| Timeout/network | Exception hoặc không có kết quả chắc chắn | Chính sách retry có giới hạn, metric, circuit breaker |
| Thay đổi schema index | Query cũ có thể lỗi/sai kết quả | Kiểm thử tương thích và triển khai có migration |

Trong môi trường **Redis Cluster**, không dùng một client single-node thiếu khả năng cluster routing chỉ vì một seed endpoint đang hoạt động. Cần client/cấu hình tương thích Redis Search trong Cluster, cùng cơ chế topology, MOVED/ASK và quyền truy cập phù hợp.

### 11.4. Bài toán N+1 khi chỉ lấy ID

Nếu FT.SEARCH trả 20 ID và Java gọi HGETALL một lần trên từng ID, sẽ có thể phát sinh **20 round trip** (hoặc pipeline nếu được tổ chức đúng). Đôi khi vẫn cần đọc nguồn gốc để kiểm tra trạng thái mới nhất, nhưng phải tính đến chi phí mạng và nguy cơ dữ liệu thay đổi giữa search và fetch.

Với trang danh mục, **RETURN những field có thể hiển thị ngay** thường hợp lý hơn. Với dữ liệu nhạy cảm/quyền thay đổi liên tục, có thể vẫn cần kiểm tra lại ở nguồn có thẩm quyền; index Search không thay thế authorization.

## 12. Thực hành end-to-end: filter, sort, page trên 8 sản phẩm

Lab này dựa trên 8 Hash **lab:catalog:p1001...p1008** và index **idx:lab:catalog** được khởi tạo ở mục 2. Chỉ sử dụng Redis Search lab và dữ liệu do bạn kiểm soát. Nếu chưa có index, thực hiện các bước HSET/FT.CREATE đã hướng dẫn; sau đó kiểm tra FT.INFO cho đến khi tài liệu đã được lập chỉ mục đầy đủ trước khi so sánh số lượng.

### Bước 1 — Kiểm tra tình trạng index

~~~bash
redis-cli -p 6379 FT.INFO idx:lab:catalog
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" LIMIT 0 0
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" RETURN 2 title price SORTBY price ASC LIMIT 0 10
~~~

Kỳ vọng, nếu chỉ có tám Hash trong lab, total là **8**. Thứ tự giá tăng:

| Vị trí | Mã | Sản phẩm | Giá |
| ---: | --- | --- | ---: |
| 1 | p1007 | Budget Mouse | 149 |
| 2 | p1001 | Wireless Mouse | 299 |
| 3 | p1005 | Desk Lamp | 350 |
| 4 | p1003 | USB-C Hub | 459 |
| 5 | p1006 | Wireless Headphones | 799 |
| 6 | p1002 | Mechanical Keyboard | 899 |
| 7 | p1004 | Office Chair | 1290 |
| 8 | p1008 | Portable Monitor | 2499 |

Nếu không khớp, kiểm tra có key khác vô tình dùng tiền tố **lab:catalog:** hay không, index tạo trước/sau khi dữ liệu được ghi, hoặc trạng thái quá trình indexing.

### Bước 2 — Lọc một TAG

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' RETURN 3 title category price LIMIT 0 10
~~~

Kỳ vọng **6** tài liệu electronics. Chúng không được bảo đảm theo thứ tự giá nếu thiếu SORTBY. Tiếp tục so sánh:

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{furniture|home}' RETURN 3 title category price LIMIT 0 10
~~~

Kỳ vọng hai tài liệu: **Office Chair** và **Desk Lamp**. Dấu OR nằm bên trong giá trị TAG của cùng field.

### Bước 3 — Thêm khoảng giá và điều kiện còn hàng

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[100 800] @stock:[1 +inf]' RETURN 4 title category price stock SORTBY price ASC LIMIT 0 10
~~~

Kỳ vọng **3** tài liệu: p1007 (149), p1001 (299), p1006 (799). Lưu ý **USB-C Hub** có giá trong khoảng nhưng **stock=0**, nên không được trả về.

### Bước 4 — Thực hành hai trang

~~~bash
# Page 1: offset 0, pageSize 2.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[100 800] @stock:[1 +inf]' RETURN 2 title price SORTBY price ASC LIMIT 0 2

# Page 2: offset 2, pageSize 2.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics} @price:[100 800] @stock:[1 +inf]' RETURN 2 title price SORTBY price ASC LIMIT 2 2
~~~

Kỳ vọng trang 1 có **Budget Mouse**, **Wireless Mouse**, trang 2 có **Wireless Headphones**. Tổng số phù hợp vẫn là 3 trong snapshot dữ liệu lab chưa đổi.

### Bước 5 — So sánh TEXT và TAG

~~~bash
# Tìm token mouse trong các trường TEXT.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "mouse" WITHSCORES RETURN 2 title price LIMIT 0 10

# Tìm nhãn electronics theo TAG.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' RETURN 2 title category LIMIT 0 10

# Truy vấn TEXT chỉ trong title.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "mouse" INFIELDS 1 title RETURN 2 title price LIMIT 0 10
~~~

Truy vấn mouse thường khớp hai sản phẩm có **mouse** trong title/description. TAG electronics khớp theo danh mục chứ không dựa vào chữ trong title. WITHSCORES cho biết điểm liên quan của text, **không** phải giá hay rating.

### Bước 6 — Sắp xếp giá cao xuống thấp và mới nhất

~~~bash
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' RETURN 2 title price SORTBY price DESC LIMIT 0 3
redis-cli -p 6379 FT.SEARCH idx:lab:catalog "*" RETURN 2 title created_at SORTBY created_at DESC LIMIT 0 2
~~~

Kỳ vọng electronics giá cao nhất là **Portable Monitor**, **Mechanical Keyboard**, **Wireless Headphones**. Theo created_at DESC trên toàn dataset, hai bản ghi mới nhất theo giá trị đã ghi là **Portable Monitor** và **Budget Mouse**.

### Bước 7 — Đổi dữ liệu giữa hai trang để nhìn thấy bất ổn

Để thấy phân trang offset phụ thuộc dữ liệu tại thời điểm truy vấn, thử:

~~~bash
# Trước khi thay đổi: lấy trang đầu.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' RETURN 2 title price SORTBY price ASC LIMIT 0 2

# Đổi giá một sản phẩm electronics để nó chuyển lên đầu.
redis-cli -p 6379 HSET lab:catalog:p1008 price 99

# Sau khi index đã phản ánh cập nhật, lấy trang thứ hai.
redis-cli -p 6379 FT.SEARCH idx:lab:catalog '@category:{electronics}' RETURN 2 title price SORTBY price ASC LIMIT 2 2
~~~

Ban đầu nhóm electronics có các giá lần lượt 149, 299, 459, 799, 899, 2499. Sau khi p1008 đổi giá xuống 99, thứ tự chuyển thành 99,149,299,459,799,899. Nếu trang 1 cũ gồm p1007,p1001, trang 2 mới có thể lại chứa **p1001**, minh họa tài liệu bị lặp giữa hai trang. Khôi phục dữ liệu để các bước sau có kết quả cố định:

~~~bash
redis-cli -p 6379 HSET lab:catalog:p1008 price 2499
~~~

### Bước 8 — Xem metadata và giải thích truy vấn

~~~bash
redis-cli -p 6379 FT.EXPLAIN idx:lab:catalog '@category:{electronics} @price:[100 800]' DIALECT 2
redis-cli -p 6379 FT.INFO idx:lab:catalog
~~~

So sánh cách query được phân tích với dự đoán AND/TAG/NUMERIC. Không cần cố gắng đọc toàn bộ output FT.INFO bằng mắt trên một cluster lớn; tập trung schema, số document và lỗi indexing liên quan.

### Bước 9 — Dọn đúng phạm vi lab

**Chỉ chạy sau khi đã hoàn thành bài và chắc chắn index/key thuộc quyền của bạn.** Lệnh FT.DROPINDEX mặc định bỏ index, **không phải thao tác xóa dữ liệu Hash**, trừ khi dùng tùy chọn xóa document phù hợp:

~~~bash
redis-cli -p 6379 FT.DROPINDEX idx:lab:catalog
redis-cli -p 6379 DEL lab:catalog:p1001 lab:catalog:p1002 lab:catalog:p1003 lab:catalog:p1004
redis-cli -p 6379 DEL lab:catalog:p1005 lab:catalog:p1006 lab:catalog:p1007 lab:catalog:p1008
~~~

Không dùng **FT.DROPINDEX ... DD** hoặc **FLUSHDB/FLUSHALL** khi không có chủ đích xóa dữ liệu; đặc biệt không chạy trên index dùng chung.

## 13. Lỗi thường gặp và cách chẩn đoán theo từng lớp

### 13.1. Tách lỗi kết nối, lỗi index, lỗi query và lỗi dữ liệu

Một màn hình hiển thị “không tìm thấy sản phẩm” có thể do rất nhiều nguyên nhân khác nhau. Không nên đồng nhất mọi ngoại lệ hoặc danh sách rỗng với tình trạng “không có sản phẩm”.

| Tình huống | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| **Unknown command FT.SEARCH** | Server không cung cấp Redis Search hoặc feature chưa bật | Kiểm tra phiên bản/phân phối Redis và khả năng Search trên endpoint đó |
| **Unknown index name / index not found** | Chưa FT.CREATE, sai tên index, kết nối sai database/cluster | FT.INFO index, kiểm tra cấu hình index và endpoint |
| **Index có 0 document dù Hash đang tồn tại** | PREFIX không khớp, index chưa hoàn tất, trường/kiểu dữ liệu không phù hợp | TYPE/HGETALL một key lab, FT.INFO indexing status |
| **Syntax error** | Dấu ngoặc, dấu nháy, dấu ngoặc nhọn, toán tử hoặc DIALECT sai | FT.EXPLAIN, test biểu thức tối giản rồi thêm điều kiện |
| **Không lọc được category** | Field không có kiểu TAG, dữ liệu TAG khác chuẩn hoặc escaping sai | FT.INFO schema, kiểm tra value của key và query TAG |
| **Numeric filter trả thiếu kết quả** | Field chưa NUMERIC, value không parse được, đơn vị sai | Kiểm tra schema, HGET price, error indexing |
| **SORTBY lỗi hoặc không hoạt động** | Field chưa SORTABLE, sai field name/alias hoặc kiểu không hỗ trợ | Kiểm tra FT.INFO và schema FT.CREATE |
| **Trang sau có record lặp/thiếu** | Offset pagination trên dữ liệu đã thay đổi, tie sort không ổn định | Giữ filter/sort giống nhau, dùng trường sắp xếp nhất quán |
| **Trang luôn chỉ có 10 record** | Quên LIMIT, đang dùng giới hạn mặc định | Truyền LIMIT rõ ràng với pageSize kiểm soát |
| **Total khác số items** | Total là số match, items là trang sau LIMIT | Không coi đó là lỗi; đọc đúng cấu trúc phản hồi |
| **Query chậm ở trang sâu** | OFFSET lớn, nhiều match, SORTBY tốn CPU | FT.PROFILE, giới hạn độ sâu và đánh giá cách duyệt khác |
| **Query vector lỗi** | Chưa có VECTOR index, blob sai dimension/encoding, dialect không hỗ trợ | Kiểm tra VECTOR schema và client packing |
| **Timeout** | Query quá rộng, tải cao, network/client timeout | Đo latency, profile, giới hạn query và timeout thích hợp |
| **NOAUTH / NOPERM** | Thiếu xác thực/ACL | Sửa quyền theo lệnh và key/index ở môi trường thật |
| **OOM** | Index/dữ liệu hoặc workload vượt cấu hình bộ nhớ | INFO memory, số index/field, retention, chính sách capacity |

### 13.2. Quy trình tìm nguyên nhân khi filter trả 0

Ví dụ người dùng thấy kết quả rỗng với:

~~~text
@category:{electronics} @price:[100 800] @stock:[1 +inf]
~~~

Đừng lập tức sửa business code. Kiểm tra tuần tự:

1. **FT.INFO** cho thấy index tồn tại và có document không?
2. Truy vấn **"*"** có tìm được dataset không?
3. Chỉ **@category:{electronics}** có kết quả không?
4. Chỉ **@price:[100 800]** có kết quả không?
5. Chỉ **@stock:[1 +inf]** có kết quả không?
6. Kết hợp lần lượt hai điều kiện rồi ba điều kiện, so sánh tập document.
7. Đọc **HGETALL** một vài key mong đợi để xác nhận giá trị price/stock thực tế.
8. Kiểm tra query DIALECT, escaping và khả năng update/indexing phản ánh các ghi gần nhất.

Nếu từng điều kiện riêng có kết quả nhưng giao bằng AND rỗng, đó có thể đơn giản là **không có một tài liệu nào thỏa cả ba**; không nhất thiết Search bị hỏng. Sử dụng FT.EXPLAIN để xác nhận parser đã hiểu đúng nhóm điều kiện.

### 13.3. Không sửa index production bằng thao tác phá hủy tùy tiện

Khi muốn thêm field SORTABLE hoặc đổi TEXT thành TAG, có thể phải tạo index mới, thay schema hoặc xây lại chỉ mục theo khả năng của phiên bản Search. Quy trình an toàn cần đánh giá:

- Bộ nhớ tăng trong thời gian tồn tại đồng thời index cũ và mới.
- Thời gian indexing ban đầu, độ trễ ghi và mức độ ảnh hưởng tới traffic.
- Khả năng **dual-query/so sánh** kết quả từ index cũ và mới.
- Điểm chuyển API sang tên index mới và phương án rollback.
- Hành vi khi tài liệu được cập nhật/xóa trong quá trình chuyển đổi.
- Thao tác FT.DROPINDEX có hay không kèm xóa document (**DD**), tránh xóa dữ liệu nguồn ngoài ý muốn.

**Không coi Search index là database có quyền cập nhật dữ liệu nguồn độc lập.** Tùy sơ đồ, Hash/JSON là dữ liệu gốc, index phục vụ truy xuất. Nếu cần tính đúng đắn giao dịch, quyền truy cập hoặc tính bền vững ở cấp nghiệp vụ, vẫn phải thiết kế ở các tầng có thẩm quyền tương ứng.

## 14. Chọn FT.SEARCH hay công cụ Redis khác?

### 14.1. Ma trận lựa chọn

| Nhu cầu | Công cụ phù hợp | Lý do |
| --- | --- | --- |
| Biết chính xác Redis key và muốn đọc một field | **HGET/HMGET/GET** | Không cần tìm kiếm |
| Cần danh sách theo score đã xây thủ công | **Sorted Set + ZRANGE** | Rank/range khi biết sẵn tập và cách tính score |
| Lọc TEXT/TAG/NUMERIC trên nhiều document | **FT.SEARCH** | Có index field và query parser |
| Sắp xếp theo field và phân trang kết quả tìm kiếm | **FT.SEARCH SORTBY LIMIT** | Truy vấn trên tập match có thứ tự rõ |
| Thống kê nhóm/aggregation trên các document Search | **FT.AGGREGATE** | Hỗ trợ các pipeline/group/reduce thích hợp |
| Duyệt key để làm migration/bảo trì | **SCAN** | Không phải bộ máy tìm kiếm theo nội dung field |
| KNN trên embedding kèm bộ lọc metadata | **Search VECTOR + FT.SEARCH** | Kết hợp truy vấn tương đồng và các field index |
| SQL JOIN, giao dịch nhiều bảng, snapshot/report nghiêm ngặt | **Database phân tích/quan hệ phù hợp** | Không ép FT.SEARCH làm thay mọi khả năng SQL |

**SCAN** không thay thế FT.SEARCH trong một API tìm sản phẩm có filter/sort/page: SCAN chỉ duyệt key theo từng bước và không tự lọc TEXT/NUMERIC theo schema, không bảo đảm thứ tự kết quả hay snapshot nhất quán khi key thay đổi. Tương tự, **FT.AGGREGATE** cung cấp công cụ mạnh hơn cho pipeline phân tích nhưng không phải lúc nào cũng là lựa chọn cần thiết khi chỉ muốn danh sách sản phẩm.

### 14.2. Bảng quyết định thiết kế một endpoint tìm kiếm

| Câu hỏi | Quyết định nên ghi rõ |
| --- | --- |
| Những document nào cần tìm? | Index name, ON HASH/JSON, PREFIX và phạm vi quyền |
| Dữ liệu nào dùng làm từ khóa? | TEXT field, analyzer, LANGUAGE, WEIGHT |
| Dữ liệu nào là nhãn phân loại? | TAG field, chuẩn hóa ID/escaping |
| Dữ liệu nào dùng làm khoảng số? | NUMERIC field, đơn vị và miền số |
| Người dùng chọn sort gì? | Allowlist mode và các field SORTABLE |
| Có cần relevance không? | Khi không dùng SORTBY hoặc có chiến lược xếp hạng riêng |
| Bao nhiêu kết quả mỗi trang? | pageSize tối đa, offset tối đa và cách trả total |
| Dữ liệu thay đổi giữa các trang? | Chấp nhận danh sách động hay cần snapshot/cursor/seek |
| Có filter theo tenant/quyền? | Authorization ở ứng dụng, index phù hợp, không tin raw filter từ client |
| Có cần vector? | VECTOR schema, embedding dimension, KNN K và metric |
| Vận hành phiên bản nào? | Redis Search availability, DIALECT, client compatibility |
| Query nặng sẽ xử lý ra sao? | Timeout, profiling, quota, caching, backpressure |

### 14.3. Những khẳng định dễ gây lỗi

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Redis nào cũng có FT.SEARCH.” | Cần Redis Search/RediSearch hoặc bản Redis tích hợp Search. |
| “HSET field mới là tìm được ngay bằng FT.SEARCH.” | Field/key phải được index bao phủ; index có thể đang backfill hoặc gặp lỗi schema. |
| “TEXT và TAG giống nhau vì đều là chuỗi.” | TEXT được token hóa cho full-text, TAG phù hợp nhãn/giá trị phân loại. |
| “Có field price là SORTBY được ngay.” | Field thường cần khai báo SORTABLE trong schema. |
| “SORTBY price vẫn ưu tiên relevance text trước.” | Sắp xếp theo price là thứ tự ưu tiên chính đã yêu cầu. |
| “Thiếu SORTBY thì thứ tự luôn ổn định.” | Không được dựa vào thứ tự ngầm khi phân trang. |
| “LIMIT 20 10 nghĩa là trang 20.” | offset=20, num=10, tức bỏ qua 20 record đầu. |
| “Total trả về bằng số items trong trang.” | Total là metadata match, items bị giới hạn bởi LIMIT. |
| “LIMIT 0 0 nghĩa là truy vấn không chạy.” | Có thể vẫn thực hiện query để tính tổng match; chỉ không trả record. |
| “Offset page luôn không lặp/không sót.” | Dữ liệu/sort có thể đổi giữa hai lời gọi. |
| “PARAMS cho phép bỏ qua mọi validation/escaping.” | Phải kiểm soát field, kiểu, quyền, phạm vi và cú pháp query. |
| “Vector KNN K=10 thì có thể LIMIT 100 10 để lấy trang 11.” | Chỉ có K ứng viên trong tập top-K đã yêu cầu; phải thiết kế lại pagination/K. |
| “FT.DROPINDEX luôn xóa tất cả document.” | Mặc định drop index; tùy chọn DD có thể xóa cả document, cần đặc biệt thận trọng. |

## 15. Câu hỏi tự kiểm tra và bài tập thiết kế

### 15.1. Câu hỏi

1. Vì sao một Redis Hash đang tồn tại nhưng **FT.SEARCH** vẫn có thể không trả về nó?
2. Trong **FT.CREATE**, sự khác biệt giữa **price NUMERIC** và **price NUMERIC SORTABLE** là gì?
3. Truy vấn **@title:mouse** khác **@category:{electronics}** ở khía cạnh lập chỉ mục và so khớp như thế nào?
4. **@price:[100 800]** có bao gồm hai biên không? Viết cách loại giá đúng bằng 100.
5. Với dataset lab, có bao nhiêu sản phẩm thỏa **electronics + price [100,800] + stock ≥ 1**?
6. Khi trang đầu **LIMIT 0 2** và trang hai **LIMIT 2 2** trên tập ba kết quả, mỗi trang có bao nhiêu item?
7. Tại sao hai lần FT.SEARCH trên trang 1 và 2 có thể trả trùng sản phẩm dù dùng cùng SORTBY?
8. Khi chỉ cần title và price, vì sao nên RETURN hai trường thay vì trả toàn bộ nội dung?
9. Với TEXT search, **WITHSCORES** có trả rating của sản phẩm không?
10. Có nên cho client truyền tự do tên SORTBY, tên index và toàn bộ query Redis không? Vì sao?
11. Vì sao FT.SEARCH **"*"** khác với SCAN keyspace?
12. **FT.SEARCH LIMIT 0 0** phù hợp mục tiêu gì và tại sao nó vẫn có thể tiêu thụ tài nguyên?
13. Khi nào nên cân nhắc **FT.AGGREGATE WITHCURSOR** hoặc cơ chế xuất riêng thay vì offset rất sâu?
14. KNN 20 kèm LIMIT 0 10 khác gì KNN 10 kèm LIMIT 0 10?
15. Nếu server báo unknown command FT.SEARCH, bước đầu nên kiểm tra những gì?

### 15.2. Gợi ý trả lời

1. Index chưa có, tiền tố/schema không bao phủ, indexing chưa hoàn tất hoặc dữ liệu không đúng kiểu.
2. NUMERIC cho truy vấn khoảng; SORTABLE bổ sung khả năng sắp xếp theo field theo thiết kế Search.
3. TEXT được token hóa/tính relevance; TAG truy vấn giá trị phân loại theo biểu thức nhãn.
4. Có; dùng **@price:[(100 800]** để loại đúng 100.
5. **3**: p1007, p1001, p1006.
6. Trang đầu 2, trang hai 1, nếu dữ liệu và thứ tự không thay đổi.
7. Có sản phẩm mới/giá mới hoặc tie sort làm thứ tự thay đổi giữa hai lượt đọc.
8. Giảm payload mạng, chi phí giải mã và nguy cơ gửi field ngoài nhu cầu.
9. Không; đó là điểm relevance của engine tìm kiếm.
10. Không; cần allowlist, validation, escaping và authorization.
11. FT.SEARCH dựa trên chỉ mục dữ liệu/field; SCAN duyệt các key theo cursor, không có lọc/sort nội dung tương đương.
12. Lấy thông tin tổng số match mà không trả document, nhưng vẫn cần thực hiện công việc truy vấn/đếm.
13. Khi cần duyệt lượng kết quả rất lớn hoặc xuất dữ liệu, tránh chi phí và bất ổn của offset sâu.
14. KNN 20 có thể xem xét tối đa tập 20 ứng viên gần nhất trước khi LIMIT trả 10; KNN 10 chỉ chọn tập 10, còn hành vi filter/sort phụ thuộc query và engine.
15. Kiểm tra endpoint Redis, bản phân phối/module Search, quyền/cấu hình và khả năng lệnh trên server; không chỉ sửa câu query.

### 15.3. Bài tập thực tế

Thiết kế endpoint **GET /products/search** có bộ lọc **q**, **category**, **minPrice**, **maxPrice**, **inStock**, **sort**, **page**, **pageSize**. Nêu hợp đồng API cho các đầu vào bị bỏ trống, trường hợp không có kết quả, thứ tự tie-break, điều kiện phân trang sâu và sai lệch do cập nhật đồng thời. Sau đó viết ít nhất ba bộ kiểm thử:

- **Filter đúng:** tập ba sản phẩm electronics còn hàng có giá 100–800 trả đúng key và đúng thứ tự.
- **Validation:** category chứa toán tử query hoặc pageSize vượt giới hạn bị từ chối trước khi gửi Redis.
- **Tính nhất quán:** thay đổi price giữa hai lần lấy trang để chứng minh và giải thích khả năng trùng/bỏ sót do offset.

**Kết luận:** **FT.SEARCH** giúp truy vấn dữ liệu Redis đã được lập chỉ mục bằng Search theo **điều kiện TEXT/TAG/NUMERIC**, phối hợp **SORTBY** để xác định thứ tự và **LIMIT** để phân trang. Thiết kế đúng không chỉ là ghép một câu query chạy được: cần khai báo schema/index phù hợp, chuẩn hóa dữ liệu, giới hạn đầu vào, phân biệt total với số item trong trang, hiểu tính biến động của offset và theo dõi hiệu năng. Khi kết hợp vector, phải tiếp tục đánh giá embedding, KNN, filter selectivity và độ tương thích DIALECT. Với ứng dụng Java, hãy ưu tiên một query builder có validation/authorization rõ ràng và kiểm chứng kết quả trên phiên bản Redis Search thực tế.
