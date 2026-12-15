# Mô hình đồ thị: đỉnh, cạnh và quan hệ nhiều bước

> **Vị trí bài học:** **Các mô hình dữ liệu** · **DATABASE_FUNDAMENTALS**.  
> **Bài toán dẫn dắt:** cửa hàng trực tuyến cần tìm những khách hàng, đơn hàng, sản phẩm và danh mục có liên hệ với nhau, kể cả khi phải đi qua nhiều đối tượng trung gian.

Trong hệ quản trị cơ sở dữ liệu, mô hình quan hệ biểu diễn dữ liệu chủ yếu qua **bảng, hàng, cột và khóa ngoại**. Mô hình đồ thị (graph data model) đặt trọng tâm vào **thực thể và các kết nối giữa chúng**. Khi người dùng thường hỏi “A liên quan đến B thông qua những ai hoặc những gì?”, “Có đường đi nào từ A đến B?” hay “Đi qua tối đa ba bước thì gặp những đối tượng nào?”, cách biểu diễn dữ liệu dưới dạng đồ thị có thể rất tự nhiên.

Bài này tập trung vào **labeled property graph** (đồ thị thuộc tính có nhãn), một mô hình thông dụng trong cơ sở dữ liệu đồ thị. Ta sẽ dùng cú pháp **Cypher** của Neo4j để minh họa. Một số ngôn ngữ hoặc hệ quản trị đồ thị khác có cú pháp và khả năng hỗ trợ khác nhau; ý tưởng về đỉnh, cạnh, thuộc tính và đường đi vẫn là kiến thức cốt lõi.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích **đỉnh (node/vertex)**, **cạnh (relationship/edge)**, **nhãn**, **loại cạnh**, **thuộc tính** và **đường đi (path)**.
2. Thiết kế đồ thị nhỏ từ yêu cầu nghiệp vụ, thể hiện rõ **hướng** và **ý nghĩa** của quan hệ.
3. Phân biệt quan hệ **trực tiếp (một bước)** và **gián tiếp (nhiều bước/hop)**.
4. Đọc và viết những truy vấn Cypher cơ bản dùng `MATCH`, `WHERE`, `RETURN`, `WITH` và các mẫu đường đi.
5. Nhận diện trường hợp cơ sở dữ liệu đồ thị hữu ích, các giới hạn về tính toàn vẹn, hiệu năng, truy cập đồng thời và vận hành.
6. So sánh đồ thị thuộc tính với mô hình quan hệ và nhận biết vai trò của các mô hình phi quan hệ trong hệ sinh thái cơ sở dữ liệu.

## 2. Đặt vấn đề: quan hệ không chỉ nằm ở một bảng

Một cửa hàng có thể quản lý bốn nhóm dữ liệu:

- **Khách hàng** mua hàng.
- **Đơn hàng** được khách hàng tạo.
- **Sản phẩm** xuất hiện trong đơn hàng.
- **Danh mục** dùng để nhóm sản phẩm.

Một câu hỏi “Đơn `O101` của ai?” chỉ cần một mối liên hệ. Nhưng các câu hỏi sau đòi hỏi **duyệt qua chuỗi kết nối**:

- Khách hàng `C001` đã mua những sản phẩm thuộc danh mục nào?
- Hai khách hàng `C001` và `C002` từng mua chung sản phẩm gì?
- Từ lịch sử mua hàng, có sản phẩm nào được những khách hàng có hành vi tương tự mua mà `C001` chưa mua?
- Nếu một tài khoản hoặc thiết bị bị nghi gian lận, những tài khoản nào có liên hệ với nó qua tối đa hai hoặc ba bước?

Những câu hỏi đó vẫn có thể giải quyết bằng SQL và phép `JOIN` (hoặc truy vấn đệ quy cho đường đi linh hoạt). Điểm đáng chú ý ở đồ thị là **mối quan hệ trở thành thành phần hạng nhất của mô hình dữ liệu**: quan hệ có loại, hướng và có thể mang thuộc tính riêng.

## 3. Các thành phần của đồ thị thuộc tính

### 3.1. Đỉnh (node/vertex) biểu diễn thực thể

Một **đỉnh** là một đối tượng cần định danh: khách hàng, đơn hàng, sản phẩm, danh mục, tài khoản, thiết bị hoặc địa điểm.

Ví dụ:

```text
(:Customer {customerId: 'C001', name: 'Lan'})
(:Order    {orderId: 'O101'})
(:Product  {productId: 'P01', sku: 'KEY-01', name: 'Bàn phím'})
```

Trong cú pháp minh họa:

- `Customer`, `Order`, `Product` là **nhãn (label)**, giúp mô tả hoặc nhóm các đỉnh theo vai trò. Một đỉnh trong mô hình Neo4j có thể có nhiều nhãn.
- `customerId`, `name`, `sku` là **thuộc tính (properties)**, lưu giá trị của đối tượng.
- `C001`, `O101` và `P01` là **mã nghiệp vụ** do ứng dụng quản lý. Đừng dựa vào ID nội bộ của công cụ như một định danh nghiệp vụ lâu dài.

Một đỉnh có thể mang nhiều thuộc tính, nhưng không có nghĩa mọi thuộc tính đều bắt buộc hoặc duy nhất. Muốn bảo đảm tính duy nhất hay sự hiện diện của thuộc tính, hệ thống cần ràng buộc phù hợp hoặc kiểm tra ở tầng ứng dụng.

### 3.2. Cạnh (relationship/edge) biểu diễn kết nối

Một **cạnh** liên kết hai đỉnh. Trong property graph của Neo4j, mỗi relationship có **điểm đầu**, **điểm cuối**, **loại quan hệ** và có thể mang **thuộc tính**.

```text
(:Customer {customerId: 'C001'})-[:PLACED]->(:Order {orderId: 'O101'})

(:Order {orderId: 'O101'})
    -[:CONTAINS {quantity: 1, unitPriceVnd: 450000}]->
(:Product {productId: 'P01'})

(:Product {productId: 'P01'})-[:IN_CATEGORY]->(:Category {categoryId: 'CAT01'})
```

Các loại cạnh trả lời những câu hỏi khác nhau:

| Loại cạnh | Hướng trong mô hình | Ý nghĩa |
|---|---|---|
| `PLACED` | `Customer → Order` | Khách hàng đã đặt đơn. |
| `CONTAINS` | `Order → Product` | Đơn chứa một sản phẩm, kèm số lượng và giá chốt. |
| `IN_CATEGORY` | `Product → Category` | Sản phẩm được xếp vào danh mục. |
| `USED_DEVICE` | `Customer → Device` | Tài khoản đã sử dụng thiết bị; hữu ích khi nghiên cứu mạng lưới tài khoản. |

**Hướng của cạnh mang ý nghĩa.** `Customer -[:PLACED]-> Order` nói “khách đặt đơn”, không phải “đơn đặt khách”. Tuy nhiên khi truy vấn, người dùng có thể đi theo hướng thuận hoặc tìm ngược từ đơn về người đặt. Điều đó không thay đổi hướng thực tế đã lưu trên cạnh.

**Thuộc tính của cạnh** hữu ích khi giá trị thuộc về **sự tương tác**, không thuộc riêng một đầu mút. Ví dụ `quantity` và `unitPriceVnd` thuộc lần sản phẩm xuất hiện trong đơn; giá niêm yết hiện tại của sản phẩm lại thuộc đỉnh `Product`. Khi giá thay đổi, giá đã chốt của đơn không thay đổi.

### 3.3. Đường đi (path) và số bước (hop)

Một **đường đi** là chuỗi nối tiếp các đỉnh và cạnh:

```text
Lan (Customer C001)
    ──PLACED──▶ Đơn O101
                    ──CONTAINS──▶ Chuột (Product P02)
                                      ──IN_CATEGORY──▶ Phụ kiện (CAT01)
```

Đoạn từ Lan tới `O101` có **1 hop**; tới `P02` có **2 hop**; tới `CAT01` có **3 hop**. Số hop đếm **cạnh**, không đếm đỉnh.

Trong lý thuyết đồ thị, cần phân biệt:

- **Walk (chuỗi bước):** có thể đi qua lại một đỉnh hoặc cạnh, tùy định nghĩa và công cụ.
- **Path (đường đi):** thuật ngữ có thể được dùng khác nhau giữa lý thuyết và ngôn ngữ truy vấn; trong nhiều ngữ cảnh là một chuỗi kết nối, có điều kiện không lặp cạnh hoặc đỉnh.
- **Cycle (chu trình):** chuỗi kết nối quay về đỉnh xuất phát.

Khi làm việc với một hệ quản trị cụ thể, cần kiểm tra **quy tắc lặp đỉnh/cạnh của mẫu truy vấn**, thay vì mặc định mọi đường đi đều có các đỉnh duy nhất.

### 3.4. Quan hệ một–nhiều, nhiều–nhiều và bậc của đỉnh

Một khách hàng có thể đặt nhiều đơn; một đơn chứa nhiều sản phẩm; một sản phẩm xuất hiện trong nhiều đơn. Đồ thị biểu diễn trực tiếp các quan hệ đó bằng các cạnh. **Bậc của đỉnh (degree)** là số cạnh nối với nó; có thể xét bậc vào, bậc ra và bậc tổng.

Ví dụ sản phẩm phổ biến có thể có rất nhiều cạnh `CONTAINS` đi vào. Đây là **đỉnh có bậc cao (supernode)**. Khi truy vấn nhiều bước đi qua nó, lượng kết quả trung gian có thể tăng rất nhanh.

## 4. Thiết kế đồ thị cho cửa hàng

Ta thống nhất lược đồ khái niệm:

```mermaid
flowchart LR
    C["Customer<br/>customerId, name"] -->|PLACED| O["Order<br/>orderId, placedAt"]
    O -->|"CONTAINS<br/>quantity, unitPriceVnd"| P["Product<br/>productId, sku, name"]
    P -->|IN_CATEGORY| G["Category<br/>categoryId, name"]
```

Đây là **mô hình khái niệm**, không phải lệnh tạo bảng. Khác với lược đồ quan hệ thường xác định khóa ngoại trên cột, ở đây ta chọn **nhãn đỉnh**, **loại cạnh**, **hướng cạnh** và **thuộc tính nào đặt ở cạnh**.

Ta sẽ dùng bộ dữ liệu nhỏ sau:

**Khách hàng**

| ID | Tên |
|---|---|
| `C001` | Lan |
| `C002` | Minh |
| `C003` | Hoa |

**Đơn hàng và sản phẩm đã mua**

| Khách hàng | Đơn hàng | Sản phẩm trong đơn |
|---|---|---|
| Lan | `O101` | `P01` Bàn phím, `P02` Chuột |
| Minh | `O102` | `P02` Chuột, `P03` Lót chuột |
| Hoa | `O103` | `P03` Lót chuột, `P04` Màn hình |

**Danh mục**

| ID danh mục | Tên | Sản phẩm |
|---|---|---|
| `CAT01` | Phụ kiện | `P01`, `P02`, `P03` |
| `CAT02` | Màn hình | `P04` |

Ví dụ, Lan và Minh **có cùng sản phẩm đã mua là `P02` (Chuột)**. Minh còn mua `P03` (Lót chuột), trong khi Lan chưa mua. Đây sẽ là dữ liệu cơ sở cho ví dụ tìm gợi ý sản phẩm bằng đường đi nhiều bước.

## 5. Tạo dữ liệu mẫu với Cypher

Cypher là ngôn ngữ truy vấn đồ thị theo **mẫu kết nối (pattern matching)**. Các đoạn mã tiếp theo minh họa với Neo4j hiện đại. Các lệnh tạo dữ liệu dành cho **cơ sở dữ liệu thử nghiệm rỗng**; khi chạy lại không nên dùng `CREATE` để thêm trùng toàn bộ mẫu.

### 5.1. Tạo ràng buộc định danh

```cypher
CREATE CONSTRAINT customer_id IF NOT EXISTS
FOR (c:Customer) REQUIRE c.customerId IS UNIQUE;

CREATE CONSTRAINT order_id IF NOT EXISTS
FOR (o:Order) REQUIRE o.orderId IS UNIQUE;

CREATE CONSTRAINT product_id IF NOT EXISTS
FOR (p:Product) REQUIRE p.productId IS UNIQUE;

CREATE CONSTRAINT category_id IF NOT EXISTS
FOR (cat:Category) REQUIRE cat.categoryId IS UNIQUE;
```

Trong Neo4j, ràng buộc `IS UNIQUE` ngăn hai đỉnh **cùng nhãn** dùng chung ID không rỗng. Nó **không tự buộc thuộc tính phải tồn tại**; bảo đảm thuộc tính bắt buộc là một yêu cầu riêng, tùy tính năng và phiên bản/ấn bản hệ quản trị. Ràng buộc định danh cũng giúp truy vấn bắt đầu từ đúng một đỉnh rõ ràng.

### 5.2. Tạo đỉnh và cạnh

```cypher
CREATE
  (lan:Customer {customerId: 'C001', name: 'Lan'}),
  (minh:Customer {customerId: 'C002', name: 'Minh'}),
  (hoa:Customer {customerId: 'C003', name: 'Hoa'}),

  (o101:Order {orderId: 'O101', placedAt: date('2026-12-01')}),
  (o102:Order {orderId: 'O102', placedAt: date('2026-12-02')}),
  (o103:Order {orderId: 'O103', placedAt: date('2026-12-03')}),

  (p01:Product {
    productId: 'P01', sku: 'KEY-01',
    name: 'Bàn phím', currentPriceVnd: 450000
  }),
  (p02:Product {
    productId: 'P02', sku: 'MOU-01',
    name: 'Chuột', currentPriceVnd: 250000
  }),
  (p03:Product {
    productId: 'P03', sku: 'PAD-01',
    name: 'Lót chuột', currentPriceVnd: 150000
  }),
  (p04:Product {
    productId: 'P04', sku: 'MON-01',
    name: 'Màn hình', currentPriceVnd: 3000000
  }),

  (accessory:Category {categoryId: 'CAT01', name: 'Phụ kiện'}),
  (monitor:Category {categoryId: 'CAT02', name: 'Màn hình'}),

  (lan)-[:PLACED]->(o101),
  (minh)-[:PLACED]->(o102),
  (hoa)-[:PLACED]->(o103),

  (o101)-[:CONTAINS {quantity: 1, unitPriceVnd: 450000}]->(p01),
  (o101)-[:CONTAINS {quantity: 1, unitPriceVnd: 250000}]->(p02),
  (o102)-[:CONTAINS {quantity: 1, unitPriceVnd: 250000}]->(p02),
  (o102)-[:CONTAINS {quantity: 1, unitPriceVnd: 150000}]->(p03),
  (o103)-[:CONTAINS {quantity: 1, unitPriceVnd: 150000}]->(p03),
  (o103)-[:CONTAINS {quantity: 1, unitPriceVnd: 3000000}]->(p04),

  (p01)-[:IN_CATEGORY]->(accessory),
  (p02)-[:IN_CATEGORY]->(accessory),
  (p03)-[:IN_CATEGORY]->(accessory),
  (p04)-[:IN_CATEGORY]->(monitor);
```

Sau khi chạy một lần, đồ thị gồm **3 khách hàng + 3 đơn + 4 sản phẩm + 2 danh mục = 12 đỉnh** và **3 + 6 + 4 = 13 cạnh**. Một cạnh `CONTAINS` mang số lượng và giá tại thời điểm mua. Dữ liệu cố tình đơn giản: chưa có thanh toán, tồn kho, hoàn tiền hoặc hủy đơn.

Kiểm tra nhanh:

```cypher
MATCH (n)
RETURN labels(n) AS labels, count(*) AS numberOfNodes
ORDER BY labels;
```

Lệnh này nhóm theo tập nhãn của từng đỉnh. Trong bộ mẫu trên, mỗi đỉnh mang một nhãn nên kết quả gồm bốn nhóm `Customer`, `Order`, `Product`, `Category` với số lượng tương ứng.

## 6. Truy vấn quan hệ một bước

**Câu hỏi:** Lan đã đặt những đơn nào?

```cypher
MATCH (c:Customer {customerId: 'C001'})-[:PLACED]->(o:Order)
RETURN c.name AS customer, o.orderId AS orderId
ORDER BY orderId;
```

Kết quả:

| customer | orderId |
|---|---|
| Lan | `O101` |

Đọc từ trái sang phải: **tìm đỉnh Customer có ID C001** → đi theo cạnh `PLACED` → lấy đỉnh `Order` → trả về mã đơn hàng.

**Câu hỏi:** Đơn `O101` của khách nào? Có thể tìm ngược từ đơn về khách:

```cypher
MATCH (o:Order {orderId: 'O101'})<-[:PLACED]-(c:Customer)
RETURN o.orderId AS orderId, c.name AS customer;
```

Dấu `<-` cho biết phép tìm kiếm đi về **đỉnh nguồn** của cạnh `PLACED`. Cạnh đã lưu vẫn là `Customer → Order`.

## 7. Truy vấn nhiều bước: đi qua các quan hệ trung gian

### 7.1. Hai bước: khách hàng → đơn hàng → sản phẩm

**Câu hỏi:** Lan đã mua sản phẩm nào?

```cypher
MATCH (c:Customer {customerId: 'C001'})
      -[:PLACED]->(o:Order)
      -[item:CONTAINS]->(p:Product)
RETURN
    o.orderId AS orderId,
    p.productId AS productId,
    p.name AS product,
    item.quantity AS quantity,
    item.unitPriceVnd AS unitPriceVnd
ORDER BY productId;
```

| orderId | productId | product | quantity | unitPriceVnd |
|---|---|---|---:|---:|
| `O101` | `P01` | Bàn phím | 1 | 450000 |
| `O101` | `P02` | Chuột | 1 | 250000 |

Đây là mẫu **2 hop**. `item` là biến đại diện cho cạnh `CONTAINS`, nhờ vậy ta có thể đọc thuộc tính **của cạnh**, không chỉ thuộc tính đỉnh.

### 7.2. Ba bước: khách hàng → đơn → sản phẩm → danh mục

**Câu hỏi:** Lan đã mua các sản phẩm thuộc danh mục nào?

```cypher
MATCH (c:Customer {customerId: 'C001'})
      -[:PLACED]->(o:Order)
      -[:CONTAINS]->(p:Product)
      -[:IN_CATEGORY]->(cat:Category)
RETURN DISTINCT cat.categoryId AS categoryId,
                cat.name AS category
ORDER BY categoryId;
```

Kết quả chỉ có `CAT01 — Phụ kiện`. Tuy Lan mua hai sản phẩm thuộc danh mục này, `DISTINCT` giúp danh mục xuất hiện một lần.

Để xem rõ chính **đường đi**, ta có thể gán biến `path`:

```cypher
MATCH path = (c:Customer {customerId: 'C001'})
             -[:PLACED]->(:Order)
             -[:CONTAINS]->(:Product)
             -[:IN_CATEGORY]->(cat:Category)
RETURN cat.name AS category,
       length(path) AS hops,
       path
ORDER BY category;
```

Vì có hai sản phẩm của Lan trong danh mục `CAT01`, truy vấn trả **hai đường đi**, mỗi đường gồm **3 hop**, cho dù tên danh mục giống nhau. `length(path)` đếm số cạnh trên đường đi.

### 7.3. Đi qua các mối liên hệ của hai khách hàng

**Câu hỏi:** Lan và Minh có sản phẩm nào đã cùng mua?

```cypher
MATCH (a:Customer {customerId: 'C001'})
      -[:PLACED]->(:Order)-[:CONTAINS]->(p:Product)
MATCH (b:Customer {customerId: 'C002'})
      -[:PLACED]->(:Order)-[:CONTAINS]->(p)
RETURN DISTINCT p.productId AS productId,
                p.name AS sharedProduct
ORDER BY productId;
```

Kết quả: **`P02 — Chuột`**. Hai mẫu `MATCH` cùng sử dụng biến `p` nên bắt buộc nối tới **cùng một đỉnh Product**. Đó là khác biệt giữa “hai người đều mua sản phẩm thuộc danh mục Phụ kiện” và “hai người thực sự mua chung một sản phẩm”.

Nếu khách mua cùng sản phẩm qua nhiều đơn, cần `DISTINCT` hoặc gom nhóm thích hợp để tránh lặp kết quả.

### 7.4. Nhiều bước để gợi ý sản phẩm

Ta muốn tìm các sản phẩm mà **khách hàng mua cùng sản phẩm với Lan** đã mua nhưng **Lan chưa mua**. Với bộ mẫu, Minh và Lan cùng mua chuột `P02`; Minh còn mua lót chuột `P03`.

```cypher
// Gom những sản phẩm Lan đã mua.
MATCH (target:Customer {customerId: 'C001'})
      -[:PLACED]->(:Order)-[:CONTAINS]->(owned:Product)
WITH target, collect(DISTINCT owned) AS ownedProducts

// Tìm khách khác đã mua một sản phẩm giống Lan.
MATCH (target)-[:PLACED]->(:Order)-[:CONTAINS]->(shared:Product)
MATCH (peer:Customer)-[:PLACED]->(:Order)-[:CONTAINS]->(shared)
WHERE peer <> target

// Lấy những sản phẩm người đó mua mà Lan chưa mua.
MATCH (peer)-[:PLACED]->(:Order)-[:CONTAINS]->(candidate:Product)
WHERE NOT candidate IN ownedProducts

RETURN
    candidate.productId AS productId,
    candidate.name AS candidateProduct,
    count(DISTINCT peer) AS numberOfSimilarCustomers
ORDER BY numberOfSimilarCustomers DESC, productId;
```

Kết quả của dữ liệu mẫu:

| productId | candidateProduct | numberOfSimilarCustomers |
|---|---|---:|
| `P03` | Lót chuột | 1 |

Đây mới là một **quy tắc gợi ý sơ khai**, không phải mô hình đề xuất hoàn chỉnh. Hệ thống thực cần xét chất lượng tín hiệu, thời gian mua, quyền riêng tư, việc mua lặp và các ràng buộc sản phẩm; đếm người mua chung cũng dễ thiên lệch về sản phẩm quá phổ biến.

## 8. Truy vấn đường đi có độ dài thay đổi

Không phải câu hỏi nào cũng biết trước chính xác số bước. Ví dụ: “Từ khách hàng Lan, trong **tối đa ba cạnh đi theo hướng ra**, có thể gặp những đỉnh nào?”

Với kiểu cú pháp độ dài biến thiên thường gặp trong Cypher:

```cypher
MATCH path = (c:Customer {customerId: 'C001'})-[*1..3]->(v)
RETURN
    labels(v) AS destinationLabels,
    properties(v) AS destinationProperties,
    length(path) AS hops
ORDER BY hops
LIMIT 20;
```

Trong bộ mẫu, các đích có thể là:

- **1 bước:** đơn `O101`.
- **2 bước:** sản phẩm `P01` và `P02`.
- **3 bước:** danh mục `CAT01`, với **hai đường khác nhau**.

`*1..3` biểu diễn khoảng độ dài từ 1 đến 3 cạnh. **Đây là ví dụ cú pháp truyền thống; các phiên bản Cypher/Neo4j mới có thể khuyến nghị mẫu quan hệ định lượng mới.** Khi triển khai, hãy tra cú pháp đúng phiên bản đang dùng. Trong truy vấn thật nên **giới hạn số bước, hướng và loại cạnh** càng rõ càng tốt, vì mẫu `[*1..3]` không chọn loại cạnh cụ thể.

Một vài phân biệt quan trọng:

| Tình huống | Ý nghĩa |
|---|---|
| `[:PLACED]->` | Đi qua đúng một cạnh thuộc loại `PLACED` theo chiều ra. |
| `<-[:PLACED]-` | Tìm ngược qua cạnh `PLACED` theo chiều vào. |
| `-[:PLACED]-` | Khớp cạnh `PLACED`, bỏ qua hướng khi truy vấn. |
| `[*1..3]` | Duyệt một đến ba cạnh với loại quan hệ không bị hạn chế. |
| `length(path)` | Đếm số cạnh của một đường đi được khớp. |

Tìm “**có thể tới được hay không**” (reachability), tìm đường ngắn nhất (shortest path), tìm chu trình và tìm các nút trung tâm là những bài toán đồ thị thường gặp. Với cạnh **không trọng số**, có thể dùng ý tưởng duyệt theo chiều rộng (**BFS**) để tìm số bước ít nhất; với cạnh có trọng số không âm, thuật toán như **Dijkstra** giải quyết bài toán tối ưu tổng trọng số. Đây là nguyên lý thuật toán: cách gọi truy vấn hay thủ tục cụ thể phụ thuộc công cụ.

**Đường đi ngắn nhất theo số cạnh không nhất thiết là đường đi rẻ nhất hoặc có ý nghĩa nghiệp vụ nhất.** Ví dụ tuyến vận chuyển ít chặng có thể tốn tiền hơn tuyến nhiều chặng. Cần xác định trọng số, hướng, loại cạnh được phép, đích cần tìm và quy tắc loại trừ vòng lặp.

### Khi nào truy vấn nhiều bước trở nên đắt?

Nếu ở mỗi bước trung bình có khoảng `d` cạnh có thể đi tiếp, lượng đường tiềm năng qua `k` bước có thể tăng theo cỡ `d^k` trong trường hợp xấu. Đây là trực giác về **bùng nổ số nhánh**, không phải công thức chi phí chính xác cho mọi cơ sở dữ liệu.

Các cách kiểm soát chi phí gồm: bắt đầu từ **đỉnh có định danh chính xác**, giới hạn `k`, giới hạn loại cạnh, lọc điều kiện sớm, tránh supernode khi không cần, chỉ trả về các trường cần thiết và xem **execution plan** trước khi chạy truy vấn nặng.

## 9. Từ mô hình quan hệ sang mô hình đồ thị

Cùng dữ liệu cửa hàng, mô hình quan hệ có thể có các bảng:

- `customers(customer_id, name)`
- `orders(order_id, customer_id)`
- `order_items(order_id, product_id, quantity, unit_price_vnd)`
- `products(product_id, category_id, name, ...)`
- `categories(category_id, name)`

Để trả lời “Lan đã mua sản phẩm thuộc những danh mục nào?”, SQL có thể biểu diễn:

```sql
SELECT DISTINCT cat.category_id, cat.name
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
JOIN order_items AS oi ON oi.order_id = o.order_id
JOIN products AS p ON p.product_id = oi.product_id
JOIN categories AS cat ON cat.category_id = p.category_id
WHERE c.customer_id = 'C001';
```

Cypher tương đương về mặt ý tưởng:

```cypher
MATCH (:Customer {customerId: 'C001'})
      -[:PLACED]->(:Order)
      -[:CONTAINS]->(:Product)
      -[:IN_CATEGORY]->(cat:Category)
RETURN DISTINCT cat.categoryId, cat.name;
```

Cả hai đều có thể trả về **`CAT01 – Phụ kiện`**. Không có cơ sở nào để kết luận chỉ vì nhiều phép `JOIN` thì SQL sẽ luôn chậm hơn đồ thị: hiệu năng tùy khối lượng dữ liệu, chỉ mục, độ chọn lọc, cấu trúc lưu trữ và kế hoạch thực thi.

| Tiêu chí | Mô hình quan hệ | Mô hình đồ thị thuộc tính |
|---|---|---|
| Thành phần chính | Bảng, hàng, khóa, phép nối | Đỉnh, cạnh có hướng/loại, thuộc tính, đường đi |
| Quan hệ nhiều–nhiều | Thường dùng bảng liên kết | Thể hiện bằng nhiều cạnh, có thể có thuộc tính |
| Câu hỏi đường đi nhiều bước | `JOIN` nhiều lần hoặc truy vấn đệ quy | Mẫu đường đi và phép duyệt cạnh |
| Tổng hợp khối lượng lớn | SQL, nhóm, tổng hợp; thường mạnh và phổ biến | Có thể tổng hợp, nhưng phải đo theo engine và truy vấn |
| Ràng buộc tham chiếu | Khóa ngoại, ràng buộc bảng tương đối rõ ràng | Có kết nối thực giữa đỉnh; quy tắc số cạnh/loại kết nối có thể cần kiểm tra bổ sung |
| Thay đổi loại quan hệ | Thêm bảng/cột/liên kết tùy thiết kế | Có thể thêm loại cạnh; vẫn cần quản lý quy ước và schema |
| Thế mạnh thường gặp | Giao dịch và báo cáo dữ liệu có cấu trúc | Truy vấn quan hệ phức tạp, đường đi, phát hiện cụm hoặc liên kết |

Đặc biệt, **lựa chọn cơ sở dữ liệu đồ thị không tự động xóa bỏ nhu cầu chuẩn hóa, tính toàn vẹn và transaction**. Ví dụ, nếu một đơn chỉ được có một cạnh `PLACED` từ đúng một khách, hệ thống phải **thiết kế và kiểm soát** quy tắc đó. Một số quy tắc về số cạnh hoặc liên kết giữa nhãn không được ràng buộc tự động chỉ bằng việc định nghĩa loại cạnh.

Mô hình đồ thị có thể là **nguồn dữ liệu chính** cho bài toán coi mạng lưới quan hệ là trung tâm, hoặc là **mô hình đọc bổ sung** được đồng bộ từ cơ sở dữ liệu quan hệ để tối ưu truy vấn nhiều bước. Nếu có hai nơi lưu, cần xác định nguồn sự thật, độ trễ đồng bộ và cách xử lý lỗi.

## 10. Property graph và RDF/knowledge graph

Không phải mọi “graph database” đều dùng cùng một cách tổ chức.

| Khái niệm | Property graph có nhãn | RDF/semantic graph |
|---|---|---|
| Đơn vị biểu diễn | Đỉnh và cạnh có thể mang thuộc tính | Bộ ba **subject–predicate–object** |
| Diễn tả kiểu đối tượng | Thường bằng **label** | Thường dùng quan hệ `rdf:type` và các từ vựng/ontology |
| Dữ liệu kèm quan hệ | Có thể lưu thuộc tính ngay trên cạnh | Có kỹ thuật mô tả phát biểu và metadata, tùy chuẩn/công cụ |
| Ngôn ngữ ví dụ | Cypher, Gremlin tùy nền tảng | SPARQL |
| Trường hợp điển hình | Truy vấn tương tác, đường đi, tương tác thực thể | Tích hợp tri thức, dữ liệu liên kết, suy luận ngữ nghĩa |

Cả hai đều là cách biểu diễn dữ liệu dựa trên mạng lưới quan hệ. **Knowledge graph** còn là khái niệm rộng về hệ thống biểu diễn thực thể và tri thức; nó không đồng nghĩa mặc định với một engine hoặc một định dạng duy nhất.

## 11. Thiết kế đúng: định danh, cạnh, ràng buộc và nhất quán

### 11.1. Chọn đỉnh và cạnh theo sự thật nghiệp vụ

Hãy kiểm tra ba câu hỏi mỗi khi thiết kế:

1. **Đối tượng có tồn tại độc lập không?** Nếu có, thường là ứng viên cho một đỉnh: `Customer`, `Product`.
2. **Thông tin có thuộc về kết nối không?** Khi khách đặt đơn, cạnh `PLACED` diễn tả sự kiện liên kết khách–đơn; `quantity` thuộc quan hệ đơn–sản phẩm.
3. **Có cần truy vấn từ nhiều phía không?** Nếu cùng một tài khoản dùng nhiều thiết bị và một thiết bị xuất hiện ở nhiều tài khoản, biểu diễn `Device` là đỉnh giúp truy vấn hai chiều.

Đừng biến mọi trường thành đỉnh: một giá trị chỉ được dùng để hiển thị hoặc lọc đơn giản, như `Product.name`, thường là thuộc tính. Ngược lại, một thứ có quan hệ độc lập phức tạp (ví dụ `Supplier` hay `Device`) thường đáng được tách thành đỉnh riêng.

### 11.2. Phân biệt cạnh với sự kiện có vòng đời

Một lần thanh toán có ID, trạng thái, kết quả từ nhà cung cấp, khả năng retry và lịch sử riêng. Trong trường hợp này, biểu diễn `Payment` như **đỉnh riêng** rồi nối với `Order` bằng `HAS_PAYMENT` thường rõ hơn việc nhét toàn bộ vòng đời thanh toán vào một cạnh không định danh.

Tương tự, nếu một đơn có thể chứa nhiều dòng cùng sản phẩm nhưng khác cấu hình/khuyến mãi, việc dùng **đỉnh `OrderLine`** có ID riêng là lựa chọn đáng cân nhắc:

```text
(Order O101)-[:HAS_LINE]->(OrderLine L001)-[:FOR_PRODUCT]->(Product P01)
```

Mô hình `Order -[:CONTAINS {quantity, unitPriceVnd}]-> Product` ở phần trước cố ý giới hạn mỗi đơn–sản phẩm là một dòng để tập trung vào cấu trúc đồ thị.

### 11.3. Tránh dữ liệu trùng không kiểm soát

`CREATE` tạo thêm đỉnh/cạnh mới. Để tìm hoặc tạo đỉnh theo ID, có thể dùng `MERGE`:

```cypher
MERGE (p:Product {productId: 'P05'})
ON CREATE SET
    p.sku = 'CAM-01',
    p.name = 'Webcam',
    p.currentPriceVnd = 990000
RETURN p.productId, p.name;
```

`MERGE` khớp mẫu đang có hoặc tạo mới; **không thể thay thế ràng buộc duy nhất** nếu cần chống trùng khi nhiều giao dịch cùng chạy. Đồng thời, nếu có sẵn đỉnh `P05`, `ON CREATE SET` sẽ không cập nhật tên/giá: điều này phải được quyết định rõ trong quy trình đồng bộ.

Quan hệ cũng có thể bị tạo trùng nếu mọi lần xử lý đều dùng `CREATE`. Chọn một khóa nghiệp vụ cho **sự kiện có thể lặp lại** và tổ chức cập nhật trong transaction. Đối với thanh toán hoặc giữ tồn kho, cần kiểm soát ở cấp nghiệp vụ và giao dịch, không dựa riêng vào hình thức đồ thị.

### 11.4. Xóa và thay đổi kết nối

Xóa một đỉnh có các cạnh nối vào thường cần quyết định **các cạnh liên quan xử lý ra sao**. Chẳng hạn, trong Neo4j, `DETACH DELETE` xóa cả đỉnh và các cạnh đi kèm; đây là thao tác không phù hợp để tùy tiện xóa một khách hàng đã có lịch sử mua.

Dữ liệu vận hành cần chính sách lưu trữ, ẩn danh hoặc xóa có kiểm soát, quyền truy cập và audit. Các thao tác liên quan đến đơn, thanh toán, tồn kho vẫn cần tuân thủ ACID khi hệ quản trị hỗ trợ transaction phù hợp.

## 12. Chỉ mục và cách tối ưu truy vấn đồ thị

Mỗi truy vấn nhiều bước thường gồm hai phần:

**(1) Tìm đỉnh xuất phát (anchor).** Ví dụ tìm `Customer {customerId: 'C001'}`. Ràng buộc duy nhất/chỉ mục trên `customerId` giúp thu hẹp tập đỉnh khởi đầu.

**(2) Duyệt quan hệ.** Đi từ khách sang đơn, từ đơn sang sản phẩm, rồi tới danh mục. Số lượng cạnh được mở rộng và độ sâu sẽ quyết định chi phí đáng kể.

Trong Neo4j, có thể quan sát kế hoạch thực thi:

```cypher
EXPLAIN
MATCH (c:Customer {customerId: 'C001'})-[:PLACED]->(o:Order)
RETURN o.orderId AS orderId;
```

`EXPLAIN` cho xem kế hoạch mà không thực thi truy vấn; `PROFILE` thực thi và cung cấp thống kê thực tế. Khi dữ liệu lớn, nên kiểm tra số bản ghi trung gian, thao tác mở rộng cạnh, điểm bắt đầu truy vấn và ảnh hưởng của các bộ lọc.

Một số nguyên tắc:

- **Có khóa định danh rõ ràng:** khởi đầu từ đỉnh cụ thể thay vì quét mọi đỉnh.
- **Hạn chế độ sâu:** không truy vấn toàn đồ thị khi yêu cầu chỉ tối đa ba bước.
- **Chọn hướng và loại cạnh:** `PLACED`, `CONTAINS`, `IN_CATEGORY` thể hiện ngữ nghĩa và hạn chế đường đi không liên quan.
- **Phòng tránh siêu đỉnh:** một danh mục chung hoặc sản phẩm quá phổ biến có thể tạo ra số đường đi cực lớn.
- **Dùng `DISTINCT` đúng chỗ:** số lượng đường đi không nhất thiết bằng số lượng đỉnh đích. Chỉ khử trùng khi mục tiêu cần đỉnh duy nhất.
- **Đo trên dữ liệu thực tế:** số bước, độ chọn lọc, phân bố degree, bộ nhớ và chiến lược lưu trữ tác động mạnh tới kết quả.

Một đồ thị lớn không mặc nhiên chạy mọi truy vấn nhanh hơn bảng quan hệ. Truy vấn đơn giản như “tổng số lượng sản phẩm bán theo tháng” có thể phù hợp hơn với SQL/kho phân tích.

## 13. Các ứng dụng điển hình của quan hệ nhiều bước

| Bài toán | Đỉnh và cạnh có thể dùng | Câu hỏi |
|---|---|---|
| Gợi ý sản phẩm | Customer – Order – Product | Người có hành vi mua tương tự chọn thêm sản phẩm nào? |
| Phát hiện rủi ro gian lận | Account – Device – PaymentMethod | Hai tài khoản có chung thiết bị/phương thức thanh toán qua nhiều lớp liên kết không? |
| Phân tích phụ thuộc hệ thống | Service – Database – Queue | Nếu một dịch vụ lỗi, những thành phần nào có thể bị ảnh hưởng qua các quan hệ phụ thuộc? |
| Mạng tri thức | Person – Organization – Project | Một người liên quan dự án nào thông qua tổ chức, vai trò hoặc đồng tác giả? |
| Chuỗi cung ứng | Supplier – Part – Product | Nếu nhà cung ứng ngừng hoạt động, những sản phẩm nào có thể bị ảnh hưởng nhiều bước? |
| Định tuyến | Location – Route | Có đường đi nào đến đích? Ít chặng nhất hay tổng chi phí thấp nhất? |

Đối với gian lận, **có đường nối không tự động có nghĩa là có hành vi sai phạm**: nhiều người hợp pháp có thể dùng chung thiết bị hoặc địa chỉ. Mô hình phải kết hợp bằng chứng nghiệp vụ, trọng số quan hệ và quy trình kiểm tra.

## 14. Bài tập tự luyện

**Bài 1 — Đếm hop.** Đường `Customer C001 → Order O101 → Product P02 → Category CAT01` có bao nhiêu đỉnh và bao nhiêu cạnh?

<details>
<summary>Đáp án</summary>

Có **4 đỉnh** và **3 cạnh**, tức **3 hop**.

</details>

**Bài 2 — Dự đoán truy vấn.** Trong bộ dữ liệu mẫu, khách nào từng mua `P03` (Lót chuột)?

```cypher
MATCH (c:Customer)-[:PLACED]->(:Order)-[:CONTAINS]->(p:Product)
WHERE p.productId = 'P03'
RETURN DISTINCT c.customerId, c.name
ORDER BY c.customerId;
```

<details>
<summary>Đáp án</summary>

`C002` (Minh) và `C003` (Hoa).

</details>

**Bài 3 — Đặt thuộc tính đúng chỗ.** Trường `unitPriceVnd` trên cạnh `CONTAINS` có nên được thay bằng cách luôn lấy `Product.currentPriceVnd` không?

<details>
<summary>Đáp án</summary>

**Không.** Giá trong đơn là giá lịch sử được chốt tại lúc mua; giá hiện tại của sản phẩm có thể thay đổi.

</details>

**Bài 4 — Phân biệt hai câu hỏi.** Vì sao truy vấn “hai khách từng mua **cùng sản phẩm**” khác với “hai khách từng mua sản phẩm thuộc **cùng danh mục**”?

<details>
<summary>Đáp án</summary>

“Cùng sản phẩm” đòi hai đường đi cùng chạm tới **một đỉnh Product**. “Cùng danh mục” chỉ cần chạm tới một **đỉnh Category** chung và có thể là hai sản phẩm khác nhau.

</details>

**Bài 5 — Bảo đảm tính toàn vẹn.** Nếu một đơn phải thuộc đúng một khách hàng, chỉ tạo cạnh `PLACED` đã đủ bảo đảm không có hai khách cùng nối đến đơn đó chưa?

<details>
<summary>Đáp án</summary>

**Chưa.** Cần thêm kiểm soát nghiệp vụ hoặc cơ chế ràng buộc phù hợp để duy trì số cạnh cho phép và xử lý ghi đồng thời. Loại cạnh tự nó không bảo đảm quy tắc “đúng một”.

</details>

**Bài 6 — Chọn mô hình.** Ứng dụng chỉ có khách, đơn và sản phẩm, chủ yếu tạo đơn và tổng hợp doanh thu; không có truy vấn quan hệ nhiều bước phức tạp. Có bắt buộc chọn graph database không?

<details>
<summary>Đáp án</summary>

**Không.** Cơ sở dữ liệu quan hệ với bảng liên kết, khóa ngoại, transaction và chỉ mục có thể đáp ứng tốt. Cần dựa vào dạng truy vấn và yêu cầu vận hành thực tế trước khi quyết định.

</details>

## 15. Checklist thiết kế mô hình đồ thị

Trước khi triển khai một tập dữ liệu dạng đồ thị, hãy tự kiểm tra:

1. **Thực thể:** mỗi nhãn đỉnh đại diện cho đối tượng gì? ID nghiệp vụ nào là duy nhất?
2. **Quan hệ:** tên loại cạnh có động từ/ý nghĩa rõ ràng không? Hướng từ đâu tới đâu?
3. **Thuộc tính:** thông tin thuộc đỉnh, cạnh hay một sự kiện cần đỉnh riêng?
4. **Bất biến:** quy tắc nào phải đúng, ví dụ mỗi đơn thuộc đúng một khách? Ràng buộc hay transaction nào bảo đảm?
5. **Truy vấn:** cần tìm theo ID, một bước, nhiều bước, đường ngắn nhất, hay phép tổng hợp?
6. **Giới hạn:** có thể giới hạn độ sâu, loại cạnh, điểm xuất phát và số kết quả không?
7. **Vận hành:** cần backup, cấp quyền, kiểm tra truy vấn chậm, ghi nhật ký và đồng bộ với hệ thống khác ra sao?
8. **Chọn công cụ:** liệu quan hệ SQL, đồ thị, document hay mô hình kết hợp mới phù hợp với khối lượng và mục đích sử dụng?

## 16. Ghi nhớ cốt lõi

**Đỉnh** biểu diễn đối tượng; **cạnh** biểu diễn kết nối và có thể mang thuộc tính; **đường đi** là chuỗi cạnh nối các đỉnh. Một truy vấn **nhiều bước** theo dõi kết nối gián tiếp, chẳng hạn `Customer → Order → Product → Category` để trả lời khách mua danh mục nào.

Mô hình đồ thị đặc biệt hữu ích khi **cấu trúc và ý nghĩa của các mối liên hệ** quyết định cách tra cứu: phát hiện liên quan nhiều bước, tìm đường, mạng phụ thuộc hoặc gợi ý dựa vào mạng lưới. Trong nền tảng **DATABASE_FUNDAMENTALS**, đây là một lựa chọn thiết kế **bổ sung cho mô hình quan hệ**. Dù dùng bảng hay đồ thị, người thiết kế vẫn phải xác định đúng quy tắc nghiệp vụ, ràng buộc toàn vẹn, transaction, chỉ mục và cách vận hành dữ liệu.
