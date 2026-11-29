# Dữ liệu dạng bảng, cấu trúc lồng nhau và đồ thị

> **Chương:** Mô hình dữ liệu  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả **dữ liệu dạng bảng (tabular)**, **cấu trúc lồng nhau (nested/hierarchical)** và **đồ thị (graph)** bằng cùng một ví dụ nghiệp vụ.
2. Phân biệt **cách biểu diễn dữ liệu** với **công nghệ lưu trữ** và **cách thực thi pipeline**: một cơ sở dữ liệu quan hệ có thể lưu JSON, còn cạnh đồ thị có thể nằm trong bảng.
3. Xác định khóa, quan hệ, schema, tính bắt buộc của trường và số lượng phần tử (cardinality) của từng mô hình.
4. Chuyển đổi giữa các mô hình có chủ đích, đặc biệt là **flatten/explode**, **join**, xây **edge list/adjacency list**, mà không đếm trùng hay làm mất thông tin.
5. Dùng Java Collections và Stream API để xử lý dữ liệu, biết lúc nào cần trạng thái, cửa sổ thời gian, phân vùng và cơ chế khôi phục khi chuyển sang batch hoặc streaming phân tán.
6. Kiểm chứng kết quả bằng các bất biến: bảo toàn định danh, bảo toàn tổng tiền, kiểm tra cardinality và phát hiện cạnh/trạng thái bất thường.

## 2. Một nghiệp vụ, ba cách nhìn dữ liệu

Xét hệ thống bán hàng với **khách hàng**, **đơn hàng**, **các dòng sản phẩm** và **quan hệ giới thiệu khách hàng**.

Giả sử dữ liệu có hai đơn hàng:

| Đơn hàng | Khách | Thời gian phát sinh (UTC) | Dòng sản phẩm | Giá trị |
| --- | --- | --- | --- | ---: |
| O100 | C1 | 10:00:05 | P1 × 2 × 100.000 VND | 200.000 VND |
| O100 | C1 | 10:00:05 | P2 × 1 × 50.000 VND | 50.000 VND |
| O101 | C2 | 10:00:50 | P1 × 1 × 100.000 VND | 100.000 VND |

Có **2 đơn hàng**, **3 dòng sản phẩm**, tổng giá trị các dòng là **350.000 VND**. Ví dụ giả định tất cả giá trị đều hợp lệ và đã thống nhất đơn vị VND; đây là **giá trị dòng hàng của đơn đặt**, chưa mặc nhiên là số tiền thanh toán đã thu.

Quan hệ giới thiệu khách hàng được mô tả bằng ba cạnh có hướng:

- C1 giới thiệu C2.
- C2 giới thiệu C3.
- C3 giới thiệu C1.

Ba dạng biểu diễn cùng tồn tại:

~~~mermaid
flowchart LR
    subgraph "Dữ liệu dạng bảng"
      T["orders(order_id, customer_id, occurred_at)\norder_items(order_id, sku, qty, unit_price)"]
    end
    subgraph "Cấu trúc lồng nhau"
      N["{orderId, customerId, items:[...]}"]
    end
    subgraph "Đồ thị"
      G["(C1) → (C2) → (C3) → (C1)"]
    end
    T <-->|"Chuyển đổi có quy tắc"| N
    T <-->|"Nút/cạnh và quan hệ"| G
~~~

**Không có mô hình nào luôn tốt nhất.** Với câu hỏi “doanh thu theo phút” thì bảng hoặc phép tổng hợp trên sự kiện phù hợp; với “lấy nguyên đơn cùng các sản phẩm” thì cấu trúc lồng nhau thuận tiện; với “khách nào liên hệ gián tiếp với C1 qua nhiều lượt giới thiệu” thì đồ thị giúp thể hiện truy vấn đường đi.

Lưu ý: **mô hình dữ liệu** trả lời “thông tin được tổ chức thành gì và quan hệ ra sao”; **batch, micro-batch và streaming** trả lời “dữ liệu được xử lý khi nào và bằng cách nào”. Có thể dùng cả ba chiến lược thực thi cho cùng mô hình.

## 3. Dữ liệu dạng bảng: dòng, cột, khóa và quan hệ

### 3.1. Cấu trúc cơ bản

Dạng bảng sắp xếp dữ liệu thành **hàng (row)** và **cột (column)**. Mỗi cột có tên, kiểu và ý nghĩa; mỗi hàng biểu diễn một thực thể, một sự kiện hoặc một quan hệ theo **đơn vị quan sát (grain)** đã định nghĩa.

Một thiết kế quan hệ tối giản:

~~~sql
-- Ví dụ mô tả schema; cú pháp cụ thể có thể khác theo hệ quản trị.
CREATE TABLE orders (
    order_id      VARCHAR(32) PRIMARY KEY,
    customer_id   VARCHAR(32) NOT NULL,
    occurred_at   TIMESTAMP NOT NULL
);

CREATE TABLE order_items (
    order_id        VARCHAR(32) NOT NULL,
    line_no         INT NOT NULL,
    sku             VARCHAR(32) NOT NULL,
    quantity        INT NOT NULL,
    unit_price_vnd  BIGINT NOT NULL,
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
    CHECK (quantity > 0),
    CHECK (unit_price_vnd >= 0)
);
~~~

Điểm cốt lõi là phân biệt:

- **Grain của `orders`:** một dòng cho **một đơn hàng**.
- **Grain của `order_items`:** một dòng cho **một dòng sản phẩm trong đơn**.
- **Khóa `orders.order_id`:** định danh duy nhất của đơn.
- **Khóa `(order_id, line_no)`:** định danh dòng sản phẩm trong đơn; `sku` đơn lẻ không đủ vì một SKU có thể xuất hiện trong nhiều đơn, thậm chí trong nhiều dòng của cùng đơn.
- **Khóa ngoại `order_items.order_id`:** chỉ ra quan hệ mỗi dòng sản phẩm thuộc về đơn nào.

Dữ liệu mẫu:

**Bảng `orders`**

| order_id | customer_id | occurred_at (UTC) |
| --- | --- | --- |
| O100 | C1 | 10:00:05 |
| O101 | C2 | 10:00:50 |

**Bảng `order_items`**

| order_id | line_no | sku | quantity | unit_price_vnd |
| --- | ---: | --- | ---: | ---: |
| O100 | 1 | P1 | 2 | 100000 |
| O100 | 2 | P2 | 1 | 50000 |
| O101 | 1 | P1 | 1 | 100000 |

Thiết kế này tránh phải lặp lại toàn bộ thông tin đơn hàng cho từng sản phẩm. Nếu cần phân tích theo dòng sản phẩm, ta **join** bảng cha và bảng con.

### 3.2. Join và bẫy nhân bản hàng

Ví dụ tổng giá trị dòng hàng theo đơn:

~~~sql
SELECT
    o.order_id,
    SUM(i.quantity * i.unit_price_vnd) AS total_vnd
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id
GROUP BY o.order_id;
~~~

Kết quả O100 = 250000 VND và O101 = 100000 VND. Tuy nhiên, sau khi join, số hàng là **3** vì O100 có **2 dòng sản phẩm**. Vì vậy:

~~~sql
-- Đây là số hàng sau join, KHÔNG phải số đơn hàng.
SELECT COUNT(*) AS rows_after_join
FROM orders o JOIN order_items i ON i.order_id = o.order_id;
-- 3

-- Nếu yêu cầu đếm số đơn có sản phẩm, hãy đếm khóa đơn duy nhất.
SELECT COUNT(DISTINCT o.order_id) AS orders_with_items
FROM orders o JOIN order_items i ON i.order_id = o.order_id;
-- 2
~~~

Nếu yêu cầu đếm **tất cả đơn**, bao gồm đơn chưa có dòng sản phẩm, phải xuất phát từ `orders` hoặc dùng phép nối phù hợp như `LEFT JOIN`. `INNER JOIN` sẽ bỏ các đơn không có dòng con.

**Quy tắc cần nhớ:** sau mọi phép join, kiểm tra **cardinality**: một-một, một-nhiều, nhiều-một hay nhiều-nhiều. Một phép join không được ràng buộc tốt có thể làm số hàng tăng lên và **nhân đôi tổng tiền** dù dữ liệu gốc không trùng.

### 3.3. Ưu điểm và giới hạn

**Phù hợp khi** dữ liệu có schema tương đối rõ, cần lọc/sắp xếp/nhóm/join theo trường, truy vấn tổng hợp hoặc đảm bảo ràng buộc khóa. SQL, bảng trong kho dữ liệu và `List<Record>` trong Java đều thể hiện lối nhìn theo dòng/cột.

**Cần chú ý khi** một đối tượng có nhiều cấp con, schema thay đổi thường xuyên hoặc truy vấn đường đi qua số lượng quan hệ không cố định. Dạng bảng vẫn xử lý được, nhưng có thể cần nhiều join, bảng phụ hoặc truy vấn đệ quy.

Dạng bảng **không đồng nghĩa với dữ liệu đã chuẩn hóa**: một bảng rộng có thể lặp thông tin khách hàng ở từng dòng, một bảng có thể chứa cột JSON, và một bảng tổng hợp có thể mang grain khác dữ liệu nguồn.

## 4. Cấu trúc lồng nhau: đối tượng chứa đối tượng, danh sách và thuộc tính

### 4.1. Ví dụ JSON

Một đơn hàng có thể được truyền dưới dạng một tài liệu JSON:

~~~json
{
  "orderId": "O100",
  "customerId": "C1",
  "occurredAt": "2026-11-29T10:00:05Z",
  "currency": "VND",
  "items": [
    {"lineNo": 1, "sku": "P1", "quantity": 2, "unitPriceVnd": 100000},
    {"lineNo": 2, "sku": "P2", "quantity": 1, "unitPriceVnd": 50000}
  ]
}
~~~

Ở đây `items` là **mảng các đối tượng**; mọi dòng sản phẩm nằm trong phạm vi một đơn. Cách tổ chức này phù hợp với API trả về “chi tiết đơn”, tài liệu JSON hoặc Avro/Protobuf có trường lồng nhau, và sự kiện gửi đi kèm phần dữ liệu con cần thiết.

Khác với hai bảng `orders` và `order_items`, dữ liệu lồng nhau giữ **ranh giới của đối tượng cha** ngay trong cấu trúc, nên người đọc không cần join thêm để lấy các dòng hàng của một đơn.

Một cấu trúc có thể lồng nhiều tầng: `order → shipments[] → packages[] → items[]`. Mức lồng càng sâu, việc thống kê trên phần tử con càng phải cẩn thận về số lượng và ngữ nghĩa.

### 4.2. Object, array, null, missing và empty

Các giá trị sau **không đồng nghĩa**:

| JSON | Ngữ nghĩa có thể có | Hành động phải định nghĩa |
| --- | --- | --- |
| `"items": []` | Có danh sách sản phẩm, hiện không có dòng nào | Có cho phép đơn rỗng hay không? |
| `"items": null` | Có trường nhưng không có giá trị | Hợp đồng cho phép null hay chuyển lỗi? |
| Không có khóa `items` | Producer không gửi trường, có thể khác phiên bản schema | Lấy default, chờ bổ sung hay cách ly? |
| `"quantity": 0` | Số lượng bằng 0 | Hợp lệ hay vi phạm ràng buộc? |
| `"unitPriceVnd": "100000"` | Giá là chuỗi thay vì số | Chuyển kiểu có kiểm soát hay từ chối? |

Không nên tự động biến mọi trường thiếu hoặc null thành `0`. Trong phân tích dữ liệu, **“không biết” khác “bằng không”**; việc điền mặc định sai có thể làm sai báo cáo mà không tạo exception.

### 4.3. Flatten / explode

**Flatten** biến các phần tử bên trong một đối tượng thành những hàng có cấu trúc phẳng. Với O100 và O101, kết quả có thể là:

| order_id | customer_id | line_no | sku | quantity | line_amount_vnd |
| --- | --- | ---: | --- | ---: | ---: |
| O100 | C1 | 1 | P1 | 2 | 200000 |
| O100 | C1 | 2 | P2 | 1 | 50000 |
| O101 | C2 | 1 | P1 | 1 | 100000 |

Để có kết quả trên, phép chuyển đổi phải:

1. Giữ **khóa cha** (`orderId`) và **khóa dòng con** (`lineNo`), không chỉ giữ `sku`.
2. Phát ra một hàng **cho mỗi phần tử** trong `items[]`.
3. Lặp thuộc tính cha cần dùng, ví dụ `customerId` và `occurredAt`, **có chủ đích**.
4. Tính `lineAmount = quantity × unitPrice` theo kiểu tiền đã chọn; xử lý overflow, kiểu sai và đơn vị tiền.
5. Ghi rõ cách xử lý đơn có `items=[]`: phép explode thông thường không tạo dòng con, nên nếu cần giữ số đơn phải lưu tập `orders` riêng hoặc áp dụng outer explode/left join có kiểm soát.

**Bẫy nhân hàng khi explode nhiều mảng:**

~~~json
{
  "orderId": "O100",
  "items": [{"sku": "P1"}, {"sku": "P2"}],
  "coupons": [{"code": "A"}, {"code": "B"}, {"code": "C"}]
}
~~~

Nếu explode `items[]` rồi explode `coupons[]` trực tiếp trên cùng bản ghi, ta có thể tạo **2 × 3 = 6 hàng**. Khi đó việc tính tổng tiền theo hàng sẽ bị nhân lên 3 lần nếu không thiết kế lại grain. Cách xử lý an toàn thường là **tách thành các bảng con độc lập**, hoặc tổng hợp từng mảng trước khi join theo `orderId`; chỉ dùng tích Descartes khi bản thân yêu cầu nghiệp vụ cần mọi cặp item-coupon.

### 4.4. Chuẩn hóa ngược và biến đổi không mất mát

Từ `orders` + `order_items` có thể dựng lại JSON đơn hàng bằng cách nhóm dòng theo `orderId` và sắp xếp theo `lineNo`. Nhưng để khôi phục đúng, phải giữ:

- Khóa cha, thứ tự cần thiết hoặc khóa từng phần tử trong mảng.
- Khác biệt giữa danh sách rỗng, null và trường thiếu **nếu chúng có nghĩa nghiệp vụ**.
- Schema/version, định dạng thời gian, đơn vị tiền và các trường chọn lọc đã bị bỏ khi flatten.
- Ngữ nghĩa cardinality: một dòng sản phẩm không được tự biến thành hai dòng hoặc bị bỏ chỉ vì join thiếu khóa.

Vì vậy flatten thường là **phép biến đổi một-nhiều**, không phải chỉ đổi tên cột; có thể mất thông tin nếu không bảo toàn metadata quan trọng.

## 5. Đồ thị: nút, cạnh và đường đi

### 5.1. Cấu trúc đồ thị

Mô hình đồ thị thể hiện dữ liệu qua:

- **Node (đỉnh/nút):** thực thể như khách hàng, sản phẩm, tài khoản, thiết bị.
- **Edge (cạnh):** quan hệ giữa các nút; có thể **có hướng** hoặc **vô hướng**, có nhãn/loại quan hệ, thuộc tính và thời gian hiệu lực.
- **Path (đường đi):** chuỗi nút/cạnh liên tiếp, dùng để hỏi về liên kết trực tiếp hoặc gián tiếp.

Trong ví dụ, các cạnh có hướng `C1 → C2`, `C2 → C3`, `C3 → C1` biểu diễn quan hệ **“giới thiệu”**. Đường đi C1 → C2 → C3 gồm **hai cạnh**. Cạnh C3 → C1 tạo ra **chu trình (cycle)**.

~~~mermaid
flowchart LR
    A["C1"] -->|"giới thiệu"| B["C2"]
    B -->|"giới thiệu"| C["C3"]
    C -->|"giới thiệu"| A
~~~

Không được tùy tiện đảo chiều: nếu `C1 → C2` nghĩa là C1 giới thiệu C2 thì điều đó **không có nghĩa** C2 giới thiệu C1.

Đồ thị còn có thể là **đa đồ thị (multigraph)** với nhiều cạnh cùng cặp đỉnh nhưng khác loại hoặc thời điểm. Nếu chỉ giữ `(from, to)`, thông tin “giới thiệu vào lần nào” hoặc “theo chương trình nào” có thể bị mất.

### 5.2. Edge list và adjacency list

Có thể lưu chính đồ thị trong **bảng cạnh**:

| from_customer_id | to_customer_id | relation |
| --- | --- | --- |
| C1 | C2 | REFERRAL |
| C2 | C3 | REFERRAL |
| C3 | C1 | REFERRAL |

Hoặc tổ chức theo **danh sách kề (adjacency list)**:

~~~text
C1 -> [C2]
C2 -> [C3]
C3 -> [C1]
~~~

Đây là hai **biểu diễn cùng một đồ thị**, không nhất thiết cần cơ sở dữ liệu graph chuyên dụng. Từ bảng cạnh ta có thể nhóm theo `from_customer_id` bằng Java `Collectors.groupingBy`. Từ adjacency list, có thể duyệt BFS/DFS để tìm các đỉnh có thể đến được.

Ví dụ các câu hỏi đặc trưng của đồ thị:

| Câu hỏi | Cách suy nghĩ |
| --- | --- |
| Ai được C1 giới thiệu trực tiếp? | Hàng xóm đi ra từ C1, một cạnh |
| C1 có thể kết nối đến ai qua tối đa 2 lượt? | Duyệt các đường đi giới hạn 2 cạnh |
| Có vòng giới thiệu nào không? | Phát hiện chu trình |
| Hai tài khoản có chung thiết bị nào? | Đường đi tài khoản → thiết bị ← tài khoản |
| Cụm tài khoản liên quan mạnh với nhau? | Thành phần liên thông/cộng đồng, theo định nghĩa |

**Cạm bẫy:** một nút có nhiều hàng xóm có thể tạo cực nhiều đường đi; truy vấn không giới hạn độ sâu trên đồ thị lớn có nguy cơ bùng nổ tổ hợp. Cần xác định **loại cạnh, hướng, độ sâu tối đa, thời gian hiệu lực, giới hạn kết quả và mục tiêu nghiệp vụ**.

### 5.3. Duyệt chu trình an toàn

Với các cạnh C1 → C2 → C3 → C1, phép duyệt không có tập `visited` sẽ quay vòng. Thuật toán BFS thường:

1. Bắt đầu từ C1, thêm C1 vào hàng đợi và tập đã thấy.
2. Lấy một nút từ hàng đợi, duyệt các cạnh hướng ra của nút đó.
3. Chỉ thêm nút kề **chưa từng thấy** vào hàng đợi.
4. Tiếp tục đến khi hàng đợi rỗng hoặc đạt giới hạn độ sâu/kết quả.

Kết quả các nút có thể đến được **kể cả nút bắt đầu** là `{C1, C2, C3}`. Nếu câu hỏi là “khách khác được kết nối”, phải **loại C1 ở bước báo cáo**, không phải ở cơ chế tránh vòng.

Với đồ thị trong bộ nhớ được lưu bằng danh sách kề, BFS toàn bộ thành phần có độ phức tạp xấp xỉ **O(V + E)** theo số đỉnh V và cạnh E được duyệt; trên hệ thống phân tán, chi phí gửi thông điệp giữa phân vùng, lưu trạng thái và node có bậc cao còn là vấn đề riêng.

### 5.4. Thời gian và độ tin cậy của cạnh

Một quan hệ “khách A giới thiệu B” có thể xuất hiện từ event, bị thu hồi hoặc được sửa. Một hệ thống phân tích cần phân biệt:

- **Snapshot hiện tại:** những cạnh còn hiệu lực ở thời điểm truy vấn.
- **Đồ thị lịch sử:** những cạnh có hiệu lực tại một thời điểm nghiệp vụ (`validFrom`, `validTo`).
- **Chuỗi thay đổi:** sự kiện thêm/xóa/sửa cạnh, có thể đến trễ hoặc bị phát lại.

Khi tìm quan hệ tại thời điểm đơn hàng phát sinh, dùng đồ thị hiện hành có thể dẫn đến kết luận sai về quá khứ. Tương tự, không nên diễn giải quan hệ `usesSameDevice` như bằng chứng hai khách hàng là một người; một cạnh chỉ có ý nghĩa đúng với **định nghĩa và chất lượng của nguồn**.

## 6. Bảng so sánh và quy tắc chọn mô hình

| Tiêu chí | Dạng bảng | Cấu trúc lồng nhau | Đồ thị |
| --- | --- | --- | --- |
| **Đơn vị tổ chức** | Hàng/cột, grain xác định | Đối tượng gốc và các trường con/mảng | Nút/cạnh/thuộc tính |
| **Quan hệ** | Khóa chính/ngoại, join | Bao chứa (parent-child), tham chiếu ID | Cạnh có hướng/loại, đường đi |
| **Tác vụ tự nhiên** | Lọc, group-by, tổng hợp, join | Đọc/ghi nguyên đối tượng, xử lý cây | Tìm kết nối, lân cận, đường đi, chu trình |
| **Thay đổi schema** | Thường cần quản lý cột và ràng buộc | Dễ thêm trường tùy chọn nhưng phải version | Dễ bổ sung loại cạnh/nút nhưng cần quản lý ngữ nghĩa |
| **Rủi ro tính đúng** | Join nhân bản, grain không rõ | Explode mất cha, nhân hàng, null/missing | Nhầm hướng cạnh, chu trình, đường đi bùng nổ |
| **Kiểm chứng quan trọng** | Unique key, foreign key, cardinality, tổng | Số phần tử, khóa cha-con, bảo toàn aggregate | Node/edge ID, loại/hướng/thời gian, traversal limit |
| **Ví dụ** | Tổng giá trị theo khách hàng/thời gian | Payload API đơn hàng với `items[]` | Mạng quan hệ giới thiệu hoặc thiết bị |

**Không gắn mô hình với một vendor hay định dạng tệp cụ thể.** Bảng có thể ở SQL, CSV, Parquet; nested có thể trong JSON/Avro hoặc cột struct/array; đồ thị có thể nằm ở edge table, bộ nhớ Java hoặc cơ sở dữ liệu graph. Mô hình và công cụ được chọn theo **yêu cầu truy vấn, quy mô, ràng buộc dữ liệu và khả năng vận hành**.

Một luồng dữ liệu thực tế thường kết hợp cả ba:

~~~text
Sự kiện JSON lồng nhau (raw)
  -> kiểm tra schema + chuẩn hóa đơn vị/thời gian
  -> tách order + order_items thành các bảng theo grain
  -> lọc và join dữ liệu tham chiếu
  -> tính tổng theo khách hàng và cửa sổ event time
  -> tạo cạnh quan hệ customer/referral khi có sự kiện hợp lệ
  -> duyệt đồ thị để phát hiện mẫu quan hệ cần kiểm tra
  -> ghi kết quả kèm khóa, phiên bản và nguồn gốc
~~~

## 7. Java 17: từ đơn lồng nhau sang bảng, từ cạnh sang đồ thị

Ví dụ sau **chạy trong một JVM** bằng Collections và Stream API. Chúng ta sử dụng record biểu diễn đơn hàng lồng nhau; `flatMap` để tạo bảng dòng hàng; `groupingBy` để dựng adjacency list; BFS để duyệt đồ thị có chu trình.

~~~java
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class DataModelsExample {
    record Item(int lineNo, String sku, int quantity, long unitPriceVnd) {
        Item {
            if (lineNo < 1 || sku == null || sku.isBlank()
                    || quantity <= 0 || unitPriceVnd < 0) {
                throw new IllegalArgumentException("Invalid item");
            }
        }

        long amountVnd() {
            return Math.multiplyExact(quantity, unitPriceVnd);
        }
    }

    record Order(
        String orderId,
        String customerId,
        Instant occurredAt,
        List<Item> items
    ) {
        Order {
            if (orderId == null || orderId.isBlank()
                    || customerId == null || customerId.isBlank()
                    || occurredAt == null || items == null) {
                throw new IllegalArgumentException("Invalid order");
            }
            items = List.copyOf(items);
        }
    }

    record ItemRow(
        String orderId,
        String customerId,
        Instant occurredAt,
        int lineNo,
        String sku,
        long amountVnd
    ) {}

    record Referral(String fromCustomerId, String toCustomerId) {}

    static Set<String> reachable(
        String start,
        Map<String, List<String>> adjacency
    ) {
        Set<String> visited = new LinkedHashSet<>();
        Deque<String> queue = new ArrayDeque<>();
        visited.add(start);
        queue.addLast(start);

        while (!queue.isEmpty()) {
            String current = queue.removeFirst();
            for (String next : adjacency.getOrDefault(current, List.of())) {
                if (visited.add(next)) {
                    queue.addLast(next);
                }
            }
        }
        return visited;
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order(
                "O100", "C1", Instant.parse("2026-11-29T10:00:05Z"),
                List.of(
                    new Item(1, "P1", 2, 100_000),
                    new Item(2, "P2", 1, 50_000)
                )
            ),
            new Order(
                "O101", "C2", Instant.parse("2026-11-29T10:00:50Z"),
                List.of(new Item(1, "P1", 1, 100_000))
            )
        );

        // Grain: một row cho mỗi dòng hàng, KHÔNG phải mỗi đơn.
        List<ItemRow> rows = orders.stream()
            .flatMap(order -> order.items().stream().map(item ->
                new ItemRow(
                    order.orderId(),
                    order.customerId(),
                    order.occurredAt(),
                    item.lineNo(),
                    item.sku(),
                    item.amountVnd()
                )
            ))
            .toList();

        // Trong bài ví dụ: các orderId được giả định là duy nhất.
        long uniqueOrders = orders.stream()
            .map(Order::orderId)
            .distinct()
            .count();

        Map<String, Long> totalByCustomer = rows.stream()
            .collect(Collectors.toMap(
                ItemRow::customerId,
                ItemRow::amountVnd,
                (a, b) -> Math.addExact(a, b),
                TreeMap::new
            ));

        List<Referral> edges = List.of(
            new Referral("C1", "C2"),
            new Referral("C2", "C3"),
            new Referral("C3", "C1")
        );

        Map<String, List<String>> adjacency = edges.stream()
            .collect(Collectors.groupingBy(
                Referral::fromCustomerId,
                Collectors.mapping(
                    Referral::toCustomerId,
                    Collectors.toList()
                )
            ));

        System.out.println("Order count: " + uniqueOrders);
        System.out.println("Item rows: " + rows.size());
        System.out.println("Total by customer: " + totalByCustomer);
        System.out.println("Reachable from C1: " + reachable("C1", adjacency));
    }
}
~~~

Kết quả:

~~~text
Order count: 2
Item rows: 3
Total by customer: {C1=250000, C2=100000}
Reachable from C1: [C1, C2, C3]
~~~

Ở đây:

- `flatMap` là phép **explode `items[]`**: một `Order` phát ra nhiều `ItemRow`.
- `distinct().count()` đếm **khóa đơn duy nhất**, trong khi `rows.size()` là **số dòng hàng**.
- `Collectors.toMap` có hàm gộp cộng theo khách hàng; `Math.addExact` báo lỗi khi tổng vượt giới hạn `long`. Ví dụ dùng VND dạng số nguyên; nếu nghiệp vụ có phần lẻ hoặc nhiều tiền tệ, phải dùng đơn vị/kiểu số chính xác được hợp đồng quy định.
- `groupingBy` và `mapping` chuyển **edge list** thành **adjacency list**.
- `LinkedHashSet` giữ thứ tự phát hiện nút trong BFS, còn `visited.add(next)` đảm bảo **không duyệt vô hạn** khi có chu trình.
- `List.copyOf` tạo bản sao không sửa được của danh sách item; điều này giúp giảm lỗi do thay đổi list bên ngoài sau khi tạo đơn.

**Giới hạn cố ý của ví dụ:** chương trình không kết nối nguồn ngoài, không giải mã JSON, không xử lý đơn trùng hoặc phiên bản sửa đơn, không lưu checkpoint và không tính toán phân tán. Đây là ví dụ minh họa các phép biến đổi trên tập hữu hạn; `java.util.stream.Stream` **không đồng nghĩa** với hệ thống event streaming.

## 8. Thiết kế pipeline theo mô hình dữ liệu

### 8.1. Chuẩn hóa và lọc

Trước khi biến đổi giữa các dạng, phải xác định **hợp đồng dữ liệu**:

| Điều kiện | Dạng bảng | Nested | Đồ thị |
| --- | --- | --- | --- |
| Định danh | `orderId` và `(orderId,lineNo)` duy nhất theo phạm vi | `orderId` của cha và `lineNo` của con | `nodeId`, `edgeId` hoặc khóa cạnh phù hợp |
| Trường bắt buộc | `NOT NULL` hoặc validation | Missing/null/empty phân biệt | Đầu cạnh phải trỏ đến nút hợp lệ theo chính sách |
| Kiểu / đơn vị | Số lượng, VND, UTC | Kiểu JSON, trường con, schema version | Loại cạnh, hướng, trọng số, timestamp |
| Khả năng kiểm toán | Dòng gốc, khóa, version | Payload gốc, đường dẫn trường | Nguồn cạnh, phiên bản, khoảng hiệu lực |
| Dữ liệu lỗi | Reject hoặc quarantine | Trường thiếu, kiểu sai, mảng bất thường | Cạnh tự nối, nút mồ côi, hướng sai, cạnh không hợp lệ |

Không phải mọi cạnh tự nối (self-loop) đều sai: ví dụ “tài khoản tự liên kết với tài khoản” có thể bị cấm, nhưng chu trình trong một số đồ thị nghiệp vụ lại hợp lệ. **Ràng buộc phải đến từ ý nghĩa quan hệ**, không từ một quy tắc đồ thị áp dụng đại trà.

### 8.2. Batch và streaming khác nhau ở cách duy trì trạng thái

Với **batch**, chương trình có thể đọc toàn bộ snapshot đơn và dòng hàng trong một phạm vi chốt, kiểm tra khóa, tính tổng rồi ghi kết quả. Khi sửa dữ liệu, có thể **chạy lại phân vùng** theo phiên bản dữ liệu nguồn và chính sách backfill.

Với **micro-batch**, nhiều sự kiện đơn hàng có thể được nhận thành từng lô nhỏ. Một đơn có thể phát sinh trong lô 1 rồi được bổ sung dòng hàng trong lô 2; nếu báo cáo cần chờ đơn hoàn tất, pipeline phải có **trạng thái qua các lô**, hoặc chấp nhận phát và cập nhật kết quả tạm thời.

Với **event streaming**, dữ liệu đến liên tục và có thể không theo thứ tự. Một sự kiện `OrderCreated`, nhiều `OrderItemAdded` và `OrderCancelled` cần được diễn giải bằng **phiên bản và ngữ nghĩa sự kiện**. Không nên cộng mọi bản cập nhật như thể đó là đơn mới.

Trong cả ba mô hình, cần thống nhất:

1. **Grain và khóa trạng thái:** theo `orderId`, `(orderId,lineNo)`, `customerId` hoặc cạnh `(from,to,type)`.
2. **Nguồn thời gian:** `eventTime` hay `processingTime`; cửa sổ `[10:00,10:01)` có lấy các bản ghi phát sinh muộn hay không?
3. **Chiến lược dedup và correction:** delivery lặp khác với phiên bản mới; một dòng bị xóa/sửa phải rút đóng góp cũ khỏi phép tổng hợp nếu có hiệu lực.
4. **Quy tắc join:** đơn và item có thể đến khác lô, khác phân vùng; thiếu phía còn lại phải được chờ, cách ly hay gắn nhãn theo hợp đồng.
5. **Checkpoint/ghi đích:** kết quả phải an toàn khi đọc lại dữ liệu sau crash; upsert theo khóa và phiên bản thường phù hợp hơn “cộng thêm bất kể đã xử lý hay chưa”.
6. **Chính sách dữ liệu muộn:** watermark chỉ hỗ trợ quyết định đóng/hiệu chỉnh cửa sổ theo quy tắc, không bảo đảm tuyệt đối rằng sự kiện cũ không xuất hiện nữa.

Ví dụ `OrderItemAdded` của O100 có `eventTime=10:00:05` nhưng đến bộ xử lý lúc 10:02:00. Nếu yêu cầu tính theo thời điểm tạo đơn, dòng hàng đó vẫn thuộc cửa sổ phút 10:00 **khi chính sách late event cho phép**; nếu cửa sổ đã chốt thì cần correction hoặc backfill. Khi dữ liệu đơn và dòng sản phẩm thuộc các topic khác nhau, phải xét cả độ trễ của **hai phía join**, không chỉ phía đơn.

### 8.3. Phân vùng và backpressure

Việc phân tán theo `orderId` có thể giúp tất cả cập nhật của một đơn được xử lý tại cùng phân vùng trạng thái. Nếu phân vùng theo `customerId` để tổng hợp theo khách, phải tính đến bước chuyển khóa hoặc trao đổi dữ liệu. Với đồ thị, các cạnh nối hai nút ở những phân vùng khác nhau có thể làm việc duyệt nhiều bước đắt đỏ; **nút có bậc rất cao** có thể gây lệch tải.

Giả sử nguồn tạo 12.000 dòng hàng/giây nhưng pipeline chỉ hoàn thành 9.000 dòng/giây. Backlog tăng khoảng **3.000 dòng/giây** nếu tình trạng kéo dài. Explode các mảng lớn hoặc join nhiều-nhiều sai grain có thể khuếch đại số bản ghi sau biến đổi, làm bộ xử lý quá tải dù tốc độ sự kiện nguồn không đổi.

Các chỉ số nên đo gồm: số bản ghi vào/ra từng bước, **tỷ lệ khuếch đại sau explode/join**, số dòng lỗi, state size, lag, thời gian xử lý, số cạnh/nút sinh mới, số đỉnh bậc cao và số cập nhật muộn. Có thể giới hạn kích thước mảng, kiểm tra cardinality, điều tiết tốc độ nguồn hoặc tăng năng lực xử lý theo yêu cầu nghiệp vụ.

## 9. Kiểm chứng khi chuyển đổi giữa các mô hình

Một pipeline không phát sinh exception vẫn có thể cho kết quả sai. Bảng kiểm thử sau gắn trực tiếp với tập dữ liệu minh họa:

| Tình huống | Kỳ vọng | Lỗi thường gặp |
| --- | --- | --- |
| Có 2 đơn và 3 dòng sản phẩm | `orderCount=2`, `itemRowCount=3` | Đếm 3 dòng sau join thành 3 đơn |
| O100 có 2 dòng, tổng 250000 | Flatten ra 2 dòng, tổng giữ 250000 | Nhân bản order total trên mỗi item |
| O101 có 1 dòng trị giá 100000 | Tổng toàn tập 350000 | Bỏ sót đơn/dòng khi lọc |
| Một đơn có `items=[]` | Vẫn được tính là đơn nếu báo cáo đếm đơn | `flatMap` tạo 0 dòng, làm biến mất cha |
| Một item có `quantity=null` | Xử lý theo contract, không âm thầm coi là 0 | Tổng tiền thấp giả tạo |
| O100 có 2 items và 3 coupons | Không nhân tổng lên ba lần | Double explode thành 6 hàng rồi cộng tiền |
| C1 → C2 → C3 → C1 | BFS kết thúc, phát hiện đủ 3 nút | Lặp vô hạn nếu không có `visited` |
| Thử đi ngược cạnh C1 → C2 | Chỉ cho đi nếu cạnh ngược hoặc quan hệ vô hướng được định nghĩa | Xem cạnh có hướng như vô hướng |
| Phát lại cùng một `OrderItemAdded` | Không làm tăng tổng hai lần | Thiếu khóa idempotency |
| Sửa item P1 từ qty 2 xuống qty 1 | Cập nhật lại đóng góp và kết quả | Cộng thêm bản snapshot sửa đổi |
| Join với dữ liệu khách hàng có 2 phiên bản | Chọn version hợp lệ ở thời gian được yêu cầu | Join nhân đôi dòng hoặc lấy nhầm lịch sử |

### 9.1. Các bất biến hữu ích

**Bất biến 1 — Bảo toàn định danh:** mọi dòng con sau flatten phải truy về đúng `orderId` và định danh dòng (`lineNo`). Nếu một dòng con không có cha, phải có chính sách dữ liệu mồ côi.

**Bất biến 2 — Bảo toàn số tiền:** với tập dòng hợp lệ, cùng đơn vị và chưa có phép lọc nghiệp vụ khác,

\[
\sum_{\text{orders}}\sum_{\text{items of order}}(\text{quantity}\times\text{unit price})
=
\sum_{\text{flattened rows}}\text{line amount}.
\]

Trong ví dụ: `200000 + 50000 + 100000 = 350000` VND. Điều kiện của bất biến phải được nêu rõ nếu có hoàn tiền, chiết khấu, thuế hoặc đổi tiền tệ.

**Bất biến 3 — Không tự nhân cardinality:** sau join một-nhiều, số hàng có thể tăng theo số dòng con; sau join với bảng tham chiếu được quy định nhiều-một, số hàng chính **không nên tăng**. Nếu tăng, có thể bảng tham chiếu có bản ghi trùng/đa phiên bản.

**Bất biến 4 — Đồ thị được duyệt theo hợp đồng:** với đồ thị có hướng, kết quả phải tôn trọng hướng, loại cạnh, khoảng hiệu lực và giới hạn độ sâu. Đồ thị có chu trình không được làm thuật toán chạy vô hạn.

**Bất biến 5 — Replay cho cùng trạng thái cuối:** xử lý lại tập sự kiện và phiên bản theo hợp đồng phải cho cùng bảng tổng hợp và đồ thị trạng thái cuối, trừ khi có thay đổi dữ liệu nguồn được ghi nhận hoặc chính sách tính toán đã đổi.

### 9.2. Giải pháp khi dữ liệu có lỗi

- **Schema lỗi / giá trị không hợp lệ:** cách ly bản ghi cùng nguyên nhân và thông tin truy vết; tránh tiếp tục tính với giá trị tự suy đoán.
- **Thiếu bảng cha hay nút tham chiếu:** áp dụng quy tắc chờ, orphan queue hoặc reject đã định nghĩa; tránh tự tạo quan hệ sai.
- **Bản ghi trùng hoặc đến sai thứ tự:** loại trùng theo khóa sự kiện, áp dụng phiên bản nghiệp vụ; cần trạng thái bền vững trong streaming.
- **Join phát sinh nhiều bản ghi hơn dự kiến:** đo số hàng trước/sau, xác định cardinality, chọn version phù hợp rồi mới tính tổng.
- **Trạng thái đồ thị không đồng bộ:** xử lý thao tác thêm/xóa cạnh có định danh và phiên bản, có thể dựng lại từ nhật ký nguồn hoặc snapshot đã chốt.
- **Crash giữa ghi sink và checkpoint:** dùng transaction hoặc cơ chế ghi idempotent với khóa/phiên bản để tránh ghi đôi khi replay.

## 10. Bài tập vận dụng

**Bài 1 — Chọn mô hình.** Bạn cần thiết kế ba endpoint: (a) lấy chi tiết một đơn và toàn bộ item, (b) tổng hợp số lượng bán theo SKU trong ngày, (c) tìm các tài khoản nối với một tài khoản qua tối đa ba bước quan hệ thiết bị dùng chung. Mô hình nào diễn đạt thuận tiện nhất?

**Gợi ý:** (a) nested document, có thể dựng từ bảng; (b) bảng hoặc dòng dữ liệu phẳng với `groupBy`; (c) graph với cạnh có kiểu và BFS giới hạn độ sâu. Công nghệ lưu trữ cuối cùng có thể khác mô hình biểu diễn dùng cho phép tính.

**Bài 2 — Bẫy explode.** Một đơn có 4 item và 2 coupon. Nếu explode đồng thời cả hai mảng, có bao nhiêu hàng? Tại sao phải cẩn thận khi tổng hợp tiền?

**Đáp án:** Tối đa **8 hàng (4 × 2)** nếu mỗi item ghép với mọi coupon. Mỗi item lặp hai lần, khiến tổng tiền bị nhân hai nếu cộng theo hàng mà không xử lý grain. Nên tách, tổng hợp hoặc join có điều kiện rõ ràng.

**Bài 3 — Bẫy đếm đơn.** Dataset có một đơn với hai item và một đơn không có item. Chạy `flatMap(items)` rồi `count()` có phải số đơn không?

**Đáp án:** Không. Kết quả bằng **2 dòng item**, còn số đơn thực là **2**, trùng số chỉ do tình cờ. Nếu có ba item trong đơn đầu, `count()` thành 3; đơn rỗng cũng biến mất. Hãy đếm khóa đơn trên dữ liệu cha hoặc dùng phép duy trì cha có kiểm soát.

**Bài 4 — Đồ thị có chu trình.** Với C1 → C2 → C3 → C1, cần gì để tìm tất cả khách có thể đến từ C1 mà không bị vòng lặp?

**Đáp án:** BFS/DFS có tập `visited`, đi đúng hướng, và với đồ thị lớn nên giới hạn độ sâu, số nút, thời gian hoặc mức tiêu thụ tài nguyên. Tập đạt được kể cả C1 là `{C1,C2,C3}`.

**Bài 5 — Streaming.** Một sự kiện sửa số lượng item đã được tính vào phút 10:00 đến lúc 10:03. Cần quyết định gì trước khi viết code?

**Gợi ý:** Loại sự kiện (delta hay snapshot thay thế), khóa idempotency, version, cách rút đóng góp cũ, event time, watermark và chính sách late event, cùng việc sink có hỗ trợ correction/upsert hay không.

---

**Ghi nhớ:** Dạng bảng làm rõ **grain và khóa để join/tổng hợp**; cấu trúc lồng nhau giúp giữ **ranh giới đối tượng cha–con**; đồ thị giúp mô tả **quan hệ và đường đi**. Việc chuyển đổi giữa chúng chỉ đáng tin khi bảo toàn **định danh, cardinality, đơn vị, thời gian, phiên bản và khả năng đối soát** trong toàn bộ pipeline DATA_PROCESSING.
