# Tích lũy kết quả qua nhiều bản ghi

> **Chương:** Trạng thái xử lý  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Hiểu và thiết kế trạng thái (state) tích lũy để nhiều bản ghi đóng góp vào cùng một kết quả, xác định bất biến cập nhật, bảo đảm đúng khi lọc, loại trùng, xử lý sai thứ tự, chia nhánh và khôi phục.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **biến đổi độc lập từng bản ghi** với **phép xử lý có trạng thái** cần kết quả từ các bản ghi trước.
2. Mô hình hóa tích lũy bằng **trạng thái ban đầu, hàm cập nhật và trạng thái mới**; thiết kế trạng thái theo khóa, theo cửa sổ và theo toàn luồng.
3. Tích lũy `count`, `sum`, `min`, `max` và tính trung bình từ cặp `(sum,count)`; không cộng hoặc lấy trung bình các giá trị đã tổng hợp sai ngữ nghĩa.
4. Dùng **Java 17, Collections và Stream API** để cập nhật `Map<key, state>`, viết hàm gộp các trạng thái và kiểm tra kết quả so với phép tổng hợp lại.
5. Nhận biết ảnh hưởng của **thứ tự, bản ghi trùng, cập nhật bù, tràn số, tính kết hợp và tính giao hoán** tới kết quả.
6. Thiết kế state cho **batch, streaming và xử lý phân tán**, xét cửa sổ thời gian, TTL, checkpoint, retry, backpressure, lỗi và tính đúng đắn đầu ra.

## 1. Khi nào pipeline cần ghi nhớ kết quả đã xử lý?

Một phép **biến đổi không trạng thái (stateless transformation)** nhận một bản ghi và trả kết quả từ chính bản ghi ấy:

~~~java
long amount = Math.multiplyExact(quantity, unitPriceVnd);
~~~

Ngược lại, phép **tích lũy** cần kết quả đã xử lý từ những bản ghi trước. Ví dụ, sự kiện bán hàng:

~~~text
E-01: PEN, 2 chiếc, 5.000 VND/chiếc   → 10.000 VND
E-02: BOOK, 1 chiếc, 20.000 VND/chiếc → 20.000 VND
E-03: PEN, 3 chiếc, 5.000 VND/chiếc   → 15.000 VND
~~~

Để biết doanh thu hiện tại của `PEN`, ta phải kết hợp **10.000 + 15.000 = 25.000 VND**. Kết quả của E-03 không thể xác định **tổng PEN từ đầu batch** chỉ bằng cách nhìn E-03.

~~~mermaid
flowchart LR
    A["Sự kiện đã chuẩn hóa / validate"] --> B["Dedup + kiểm tra điều kiện"]
    B --> C["Tạo đóng góp của từng sự kiện"]
    C --> D["Tra trạng thái theo SKU"]
    D --> E["Kết hợp state cũ + đóng góp mới"]
    E --> F["State mới theo SKU"]
    F --> G["Báo cáo / sink có kiểm soát"]
    F -->|Sự kiện tiếp theo| D
    B -->|Sai hợp đồng| Q["Quarantine + reason"]
    B -->|Replay| R["Không cộng lại"]
~~~

Trong **DATA_PROCESSING**, tích lũy thường nằm sau các bước **đọc, chuẩn hóa, lọc, biến đổi hoặc join**, và trước bước **tổng hợp cuối và công bố**. Một phép cộng rất đơn giản vẫn có thể sai nếu khóa nhóm, phạm vi, thứ tự, idempotency hoặc trạng thái khôi phục không được xác định.

**Câu hỏi thiết kế trọng tâm:** “Mỗi bản ghi làm thay đổi trạng thái nào, theo quy tắc nào, và điều kiện gì chứng minh trạng thái sau khi cập nhật vẫn đúng?”

## 2. Mô hình toán học: trạng thái ban đầu và hàm cập nhật

Gọi:

- \(e_i\) là bản ghi thứ \(i\) đã được chấp nhận;
- \(S_i\) là trạng thái sau khi xử lý \(i\) bản ghi;
- \(S_0\) là trạng thái ban đầu;
- \(f\) là hàm cập nhật.

Ta có:

\[
S_{i+1}=f(S_i,e_{i+1})
\]

Với ví dụ chỉ tính doanh thu của một SKU:

\[
S_0=0,\qquad f(S_i,e)=S_i+e.quantity\times e.unitPrice
\]

Sau ba sự kiện `PEN` có các đóng góp 10.000, 15.000 và 5.000 VND:

\[
S_1=10000,\quad S_2=25000,\quad S_3=30000
\]

Đây là **running total** (tổng lũy kế). **Final aggregate** là \(S_n\) tại mốc kết thúc hợp đồng, chẳng hạn kết thúc batch hoặc khi cửa sổ streaming được chốt. Hai loại kết quả không giống nhau:

- Running total thay đổi theo mỗi sự kiện được áp dụng và có thể được xuất tạm.
- Final aggregate gắn với một phạm vi đã xác định rõ; nếu có dữ liệu muộn hoặc sửa chữa, cần chính sách version/revision.

### 2.1. Một trạng thái có thể chứa nhiều chỉ số

Thay vì chỉ giữ tổng tiền, đặt:

\[
S=(count,\ units,\ revenue,\ minAmount,\ maxAmount)
\]

Khi một sự kiện hợp lệ có `quantity=q`, `unitPrice=p`, `amount=q×p`, cập nhật:

\[
\begin{aligned}
count' &= count+1 \\
units' &= units+q \\
revenue' &= revenue+amount \\
minAmount' &= \min(minAmount,amount) \\
maxAmount' &= \max(maxAmount,amount)
\end{aligned}
\]

Nếu bắt đầu với **nhóm rỗng**, chưa có `minAmount` hay `maxAmount` thực tế. Có thể biểu diễn bằng `Optional`, một cờ `count==0`, hoặc dùng phần tử đóng góp đầu tiên để tạo trạng thái. **Không gán min=0 một cách ngầm định** khi mọi số tiền đều dương.

Từ trạng thái này:

\[
averageAmount=\frac{revenue}{count}\quad\text{khi }count>0
\]

Trung bình là **giá trị được suy ra ở bước xuất kết quả**, không bắt buộc là một số phải cập nhật và làm tròn sau mỗi sự kiện.

### 2.2. Trạng thái toàn luồng, theo khóa và theo cửa sổ

| Phạm vi state | Khóa trạng thái | Ví dụ |
| --- | --- | --- |
| **Toàn batch** | Một trạng thái chung | Tổng số giao dịch và doanh thu trong file |
| **Theo khóa nghiệp vụ** | `sku`, `customerId`, `orderId` | Doanh thu từng SKU; điểm số từng người dùng |
| **Theo khóa và cửa sổ** | `(sku,windowStart,windowEnd)` | Doanh thu từng SKU mỗi 5 phút |
| **Theo entity và phiên bản** | `(accountId,sequence)` hoặc state cuối theo account | Cập nhật số dư theo thứ tự |
| **Theo nhánh/partition** | `(partition,key)` trung gian | Partial aggregate trước fan-in |

Trong streaming, số khóa và cửa sổ đang hoạt động quyết định kích thước state. **Không tự đồng nhất “thời điểm mới nhất” với “trạng thái cuối cùng đã đúng”** nếu dữ liệu có thể đến muộn, bị phát lại hoặc thay đổi.

## 3. Lựa chọn nội dung state: đủ để gộp, không lưu thừa

Khi thiết kế một accumulator, hãy hỏi: **Đầu ra cuối cùng cần thông tin gì và có thể tái tạo nó từ state đang giữ không?**

| Yêu cầu | Trạng thái thường đủ | Quy tắc gộp |
| --- | --- | --- |
| Đếm bản ghi hợp lệ | `count` | Cộng các count |
| Tổng số lượng | `units` | Cộng các units |
| Tổng doanh thu | `revenueVnd` | Cộng số tiền cùng đơn vị |
| Nhỏ nhất/lớn nhất | `min`, `max`, cờ nhóm rỗng | `min(minA,minB)`, `max(maxA,maxB)` |
| Trung bình tiền/giao dịch | `(sum,count)` | Cộng sum và count, rồi chia |
| Tỷ lệ thành công | `(successCount,totalCount)` | Cộng từng số đếm, chia ở đầu ra |
| Phân vị p95 | Giá trị gốc, histogram hoặc sketch phù hợp | Merge dữ liệu hoặc trạng thái hỗ trợ |
| Số khóa khác nhau chính xác | Tập khóa hoặc cấu trúc chính xác khác | Hợp tập, có chi phí tăng theo số khóa |
| Top-k | Tập ứng viên top-k và quy tắc tie-break | Gộp ứng viên, chọn top-k lại |
| Số dư có lệnh SET/ADD | Trạng thái và thứ tự/version | Không thể tùy tiện cộng các kết quả cục bộ |

### 3.1. Không lấy trung bình của các trung bình một cách tùy tiện

Giả sử nhánh A có **2 giao dịch** giá trị 10.000 và 20.000, nên trung bình là 15.000 VND. Nhánh B có **1 giao dịch** 40.000 VND, nên trung bình là 40.000 VND.

Sai:

\[
\frac{15000+40000}{2}=27500
\]

Đúng:

\[
\frac{(15000\times2)+(40000\times1)}{2+1}
=\frac{70000}{3}\approx23333{,}33\ \text{VND}
\]

Một state **`(sum,count)`** đủ để hợp nhất đúng, còn chỉ lưu `average` thì không đủ nếu không biết kích thước nhóm.

### 3.2. Phần tử trung hòa và trạng thái nhóm rỗng

Với phép cộng có state `sum`:

\[
0+x=x+0=x
\]

Với `count` và `units`, 0 cũng là phần tử trung hòa. Với `min`, `max` cần xử lý nhóm rỗng có chủ đích; không nên đưa giá trị min/max giả vào báo cáo.

Ví dụ một cấu trúc `Metric` có thể bắt đầu từ **đóng góp đầu tiên** của nhóm, rồi dùng phương thức `plus()` để kết hợp những đóng góp tiếp theo. Khi đó không cần tạo một giao dịch “giả” mang các giá trị cực trị.

## 4. Cộng dồn tuần tự, gom nhóm và quét lũy kế

### 4.1. Biến đổi từng sự kiện khác với fold

~~~java
// Stateless: moi su kien cho ra mot so tien doc lap.
List<Long> amounts = acceptedSales.stream()
    .map(s -> Math.multiplyExact(
        s.quantity(), s.unitPriceVnd()))
    .toList();

// Stateful reduction: nhieu su kien tao mot tong cuoi.
long totalVnd = amounts.stream()
    .reduce(0L, Math::addExact);
~~~

Đây là **đoạn minh họa**; `acceptedSales` là danh sách đã qua validation/dedup, có `quantity()` và `unitPriceVnd()`. `reduce` giữ một giá trị tích lũy và kết hợp lần lượt các đóng góp theo ngữ nghĩa phép gộp. Phép cộng `Math.addExact` ném lỗi khi tổng vượt `long`, tránh công bố giá trị bị wraparound.

### 4.2. Gom nhóm với `Map.merge`

~~~java
Map<String, Long> revenueBySku = new TreeMap<>();
for (Sale sale : acceptedSales) {
    long amount = Math.multiplyExact(
        sale.quantity(), sale.unitPriceVnd());
    revenueBySku.merge(
        sale.sku(), amount, Math::addExact);
}
~~~

`Map.merge(key, value, remappingFunction)` dùng `value` khi khóa chưa có, hoặc kết hợp giá trị cũ với giá trị mới khi đã có. Nó thuận tiện khi cần **state theo khóa**.

Nếu dùng `HashMap`, thứ tự duyệt các khóa khi in báo cáo không được cam kết. `TreeMap` sắp xếp khóa, hữu ích khi cần đầu ra có thứ tự xác định; chi phí thao tác thường khác `HashMap`. Thứ tự hiển thị **không phải** bất biến nghiệp vụ của phép cộng.

### 4.3. `Collectors.toMap` và `groupingBy`

Có thể biểu diễn kết quả cuối mà không tự tạo vòng lặp:

~~~java
Map<String, Long> bySku = acceptedSales.stream()
    .collect(Collectors.toMap(
        Sale::sku,
        s -> Math.multiplyExact(
            s.quantity(), s.unitPriceVnd()),
        Math::addExact,
        TreeMap::new
    ));
~~~

Khi cần giữ toàn bộ bản ghi mỗi nhóm:

~~~java
Map<String, List<Sale>> grouped = acceptedSales.stream()
    .collect(Collectors.groupingBy(Sale::sku));
~~~

**Đánh đổi:** `groupingBy` thành `List` giữ nhiều bản ghi trong bộ nhớ; nếu chỉ cần tổng và count, giữ **state tổng hợp gọn** có thể phù hợp hơn. Một hệ thống streaming vô hạn thường không thể giữ mãi mọi phần tử của mỗi nhóm.

### 4.4. Running total khác báo cáo tổng cuối

Nếu hiển thị trạng thái sau **từng sự kiện**, cần một phép **scan** hoặc vòng lặp cập nhật state theo thứ tự đã xác định. `Stream.reduce()` chỉ trực tiếp trả **kết quả cuối**, không tạo toàn bộ chuỗi trạng thái trung gian.

~~~java
long runningTotal = 0L;
for (Sale sale : acceptedSales) {
    long amount = Math.multiplyExact(
        sale.quantity(), sale.unitPriceVnd());
    runningTotal = Math.addExact(runningTotal, amount);
    System.out.printf(
        "after=%s total=%d VND%n",
        sale.eventId(), runningTotal);
}
~~~

Nếu sự kiện được duyệt theo thứ tự khác, **giá trị tổng cuối** vẫn có thể như nhau nhưng **chuỗi running total** và thời điểm xuất bản từng giá trị sẽ khác. Khi đầu ra yêu cầu thứ tự tăng theo event time, cần sắp xếp hoặc bảo đảm thứ tự trước khi scan.

## 5. Điều kiện để gộp trạng thái từ nhiều nhánh

Batch phân tán thường có sơ đồ:

~~~mermaid
flowchart LR
    A["Input đã validate + dedup"] --> B["Partition A"]
    A --> C["Partition B"]
    B --> D["Partial state theo SKU"]
    C --> E["Partial state theo SKU"]
    D --> F["Merge state tương thích"]
    E --> F
    F --> G["Một kết quả theo SKU"]
    G --> H["Đối soát và công bố"]
~~~

### 5.1. Tính kết hợp và tính giao hoán

Với phép cộng số nguyên **theo toán học**:

\[
(a+b)+c=a+(b+c),\qquad a+b=b+a
\]

Hai tính chất này lần lượt là:

- **Tính kết hợp (associativity):** có thể nhóm các phép gộp theo cách khác.
- **Tính giao hoán (commutativity):** có thể đổi thứ tự hai đóng góp.

Với state chứa `count`, `units`, `revenue`, `min`, `max` trên cùng đơn vị và cùng tập sự kiện, có thể gộp partial state theo quy tắc:

~~~text
merge(A,B):
    count   = A.count + B.count
    units   = A.units + B.units
    revenue = A.revenue + B.revenue
    min     = min(A.min, B.min)
    max     = max(A.max, B.max)
~~~

**Điều kiện:** Hai partial state đại diện **những sự kiện không bị tính trùng**, dùng cùng khóa nhóm, kỳ, currency, phiên bản quy tắc và phép toán có miền đủ lớn. Cộng kết quả của cùng một partition **hai lần** do retry không phải merge đúng.

### 5.2. Tính idempotent là một yêu cầu khác

Một phép toán idempotent thỏa:

\[
f(f(S,e),e)=f(S,e)
\]

Phép **cộng doanh thu** thường **không idempotent**: áp dụng sự kiện giá trị 10.000 VND hai lần sẽ cộng 20.000 VND. Vì vậy tính kết hợp/giao hoán của phép cộng **không hề bảo đảm** an toàn khi replay.

Muốn không tính hai lần:

- Khử trùng lặp bằng khóa nghiệp vụ trong phạm vi phù hợp.
- Hoặc ghi sink có khóa idempotency/unique constraint cùng transaction.
- Hoặc tái tính từ nguồn chuẩn rồi **thay thế** aggregate có version, không cộng chồng vào kết quả cũ.

### 5.3. Khi nào **không** được tùy ý đổi thứ tự?

Phép toán cập nhật số dư thường có lệnh `SET` và `ADD`:

~~~text
Ban đầu: balance = 0
SET(100) → ADD(20) → balance = 120
ADD(20) → SET(100) → balance = 100
~~~

Đây là ví dụ **phụ thuộc thứ tự**. Không thể chia các lệnh SET/ADD tùy tiện cho nhiều worker rồi cộng “tổng kết quả” như với sum/count.

Những trường hợp tương tự:

- `last-write-wins` phụ thuộc version/timestamp và quy tắc đồng hạng.
- Tính trạng thái đơn hàng `PENDING → PAID → REFUNDED`.
- Tính tồn kho theo chuỗi lệnh có điều kiện, giới hạn không âm.
- Phân tích phiên/session dựa trên thứ tự thời gian.

Với các thuật toán ấy, phải có **hợp đồng thứ tự theo khóa, sequence, gap và quy tắc xử lý sự kiện đến muộn**. Một DAG có nhánh song song không cho phép tự bỏ qua phụ thuộc thứ tự của nghiệp vụ.

### 5.4. Số thực và tràn số làm phép gộp tinh tế hơn

Với `double`, phép cộng có thể cho sai số khác nhau theo thứ tự do làm tròn dấu phẩy động:

~~~java
double a = 1.0e16;
double b = -1.0e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
~~~

Do đó, khi gộp parallel bằng số thực, tính kết hợp **toán học** không đồng nghĩa kết quả bit-for-bit giống nhau. Với tiền, ưu tiên số nguyên đơn vị nhỏ nhất có kiểm tra overflow hoặc `BigDecimal`.

Với số nguyên `long`, `Math.addExact` phát hiện overflow. Nếu đóng góp có cả âm và dương, một tổng trung gian có thể vượt `long` dù tổng cuối cùng vừa miền. Khi cần kết quả độc lập thứ tự trên các số rất lớn, cân nhắc **`BigInteger`** cho phép gộp và chỉ chuyển sang `long` bằng `longValueExact()` ở ranh giới đích.

## 6. Bài toán ví dụ: lũy kế doanh thu theo SKU

**Yêu cầu:** Từ một batch sự kiện bán hàng đã được decode/parse thành kiểu Java, chuẩn hóa SKU, kiểm tra số lượng và giá, loại trùng theo `eventId`; sau đó **tích lũy từng SKU theo thứ tự nhận** và kiểm tra lại kết quả cuối bằng phép gom nhóm độc lập.

### 6.1. Hợp đồng dữ liệu

- `eventId` là định danh duy nhất trong **toàn bộ batch hai SKU**, phân biệt hoa/thường; nếu nhiều hệ nguồn có ID trùng nhau, cần thêm `source` vào khóa.
- `sku` được cắt khoảng trắng, viết hoa bằng `Locale.ROOT`; chỉ `PEN` và `BOOK` thuộc danh mục ví dụ.
- `quantity > 0`; `unitPriceVnd >= 0`; số tiền của từng dòng là `quantity × unitPriceVnd` và phải vừa `long`.
- `occurredAt` là `Instant` hợp lệ và thuộc nguồn đã được kiểm tra. Trong ví dụ này không gom theo window.
- Cùng `eventId` và **nội dung chuẩn hóa hoàn toàn giống nhau** là replay; cùng ID nhưng payload khác là `EVENT_ID_CONFLICT`.
- Nhánh aggregate chỉ nhận các sự kiện **hợp lệ, duy nhất**. Trạng thái lũy kế cần kiểm tra overflow của cả phép nhân lẫn phép cộng.
- Batch dùng dữ liệu trong RAM; để bảo toàn kết quả qua restart hoặc qua nhiều batch phải thêm state bền vững và sink idempotent.

### 6.2. Dữ liệu minh họa

| Dòng | Event ID | SKU | Lượng | Đơn giá VND | Ý nghĩa |
| --- | --- | --- | ---: | ---: | --- |
| R-01 | E-01 | ` pen ` | 2 | 5.000 | Accepted; chuẩn SKU thành PEN |
| R-02 | E-02 | BOOK | 1 | 20.000 | Accepted |
| R-03 | E-03 | PEN | 3 | 5.000 | Accepted |
| R-04 | E-02 | BOOK | 1 | 20.000 | Duplicate R-02, không cộng lại |
| R-05 | E-04 | BOOK | 2 | 20.000 | Accepted |
| R-06 | E-05 | PEN | 1 | 5.000 | Accepted |
| R-07 | E-06 | PEN | **−1** | 5.000 | INVALID_QUANTITY |
| R-08 | E-01 | PEN | **4** | 5.000 | EVENT_ID_CONFLICT |
| R-09 | E-07 | BOOK | 1 | 20.000 | Accepted |

R-04 sử dụng cùng timestamp và nội dung sau chuẩn hóa như R-02. R-08 cùng timestamp với R-01 nhưng số lượng khác, nên **xung đột**.

### 6.3. Tính lũy kế bằng tay

Thứ tự nhận các sự kiện được chấp nhận là: `E-01, E-02, E-03, E-04, E-05, E-07`.

| Sau sự kiện | Doanh thu riêng của sự kiện | Tổng PEN | Tổng BOOK | Tổng toàn batch đến lúc đó |
| --- | ---: | ---: | ---: | ---: |
| E-01 | 10.000 | 10.000 | 0 | 10.000 |
| E-02 | 20.000 | 10.000 | 20.000 | 30.000 |
| E-03 | 15.000 | 25.000 | 20.000 | 45.000 |
| E-04 | 40.000 | 25.000 | 60.000 | 85.000 |
| E-05 | 5.000 | 30.000 | 60.000 | 90.000 |
| E-07 | 20.000 | 30.000 | 80.000 | **110.000** |

Kết quả cuối:

| SKU | Số sự kiện | Tổng sản phẩm | Doanh thu | Nhỏ nhất/lớn nhất mỗi giao dịch | Trung bình/giao dịch |
| --- | ---: | ---: | ---: | --- | ---: |
| PEN | 3 | 6 | 30.000 VND | 5.000 / 15.000 VND | 10.000,00 VND |
| BOOK | 3 | 4 | 80.000 VND | 20.000 / 40.000 VND | 26.666,67 VND |
| **Tổng** | **6** | **10** | **110.000 VND** | 5.000 / 40.000 VND | 18.333,33 VND |

**Đối soát đầu vào:**

\[
9_{\mathrm{received}}
=6_{\mathrm{accepted}}
1_{\mathrm{duplicate}}
2_{\mathrm{invalid/conflict}}
\]

**Đối soát số liệu:**

\[
110000
=30000_{\mathrm{PEN}}
+80000_{\mathrm{BOOK}}
=\sum_{\mathrm{accepted}}amount(e)
\]

Đây là tổng của **sáu sự kiện đã chấp nhận**, không phải bằng chứng mọi giao dịch ngoài nguồn đều đã được phản ánh nếu còn dữ liệu lỗi/chưa tới.

## 7. Java 17: state bất biến, cập nhật theo khóa và tổng hợp đối chứng

Chương trình sau dùng:

- `record Sale`: bản ghi typed trước tổng hợp.
- `record Metric`: **state tích lũy bất biến**, giữ count, units, revenue, min và max.
- `Metric.of(sale)`: chuyển một sự kiện thành **đóng góp**.
- `Metric.plus(other)`: gộp hai state với `Math.addExact`.
- `Map<String,Metric>`: trạng thái theo SKU.
- `Collectors.toMap`: phép **tổng hợp lại độc lập** để so với cập nhật từng bản ghi.

### 7.1. Chương trình hoàn chỉnh

Lưu thành **AccumulatedStateDemo.java**, chạy với **Java 17 trở lên**:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class AccumulatedStateDemo {
    record Sale(
        String eventId, String sku,
        long quantity, long unitPriceVnd, Instant occurredAt
    ) {}

    record Issue(int rowNo, String reasonCode) {}

    // Mot state bat bien: ket qua cua nhieu su kien da chap nhan.
    record Metric(
        long events,
        long units,
        long revenueVnd,
        long minLineVnd,
        long maxLineVnd
    ) {
        static Metric of(Sale s) {
            long amount = Math.multiplyExact(
                s.quantity(), s.unitPriceVnd());
            return new Metric(
                1L, s.quantity(), amount, amount, amount
            );
        }

        Metric plus(Metric other) {
            return new Metric(
                Math.addExact(events, other.events),
                Math.addExact(units, other.units),
                Math.addExact(revenueVnd, other.revenueVnd),
                Math.min(minLineVnd, other.minLineVnd),
                Math.max(maxLineVnd, other.maxLineVnd)
            );
        }

        BigDecimal averageLineVnd() {
            if (events == 0L) {
                throw new IllegalStateException("NO_DATA");
            }
            return BigDecimal.valueOf(revenueVnd).divide(
                BigDecimal.valueOf(events),
                2,
                RoundingMode.HALF_UP
            );
        }
    }

    static Sale normalize(Sale raw) {
        if (raw == null) return null;
        return new Sale(
            raw.eventId() == null ? null : raw.eventId().trim(),
            raw.sku() == null ? null :
                raw.sku().trim().toUpperCase(Locale.ROOT),
            raw.quantity(),
            raw.unitPriceVnd(),
            raw.occurredAt()
        );
    }

    static String validationError(Sale s) {
        if (s == null) return "NULL_RECORD";
        if (s.eventId() == null || s.eventId().isBlank()) {
            return "MISSING_EVENT_ID";
        }
        if (s.sku() == null ||
            !Set.of("PEN", "BOOK").contains(s.sku())) {
            return "UNKNOWN_SKU";
        }
        if (s.quantity() <= 0L) return "INVALID_QUANTITY";
        if (s.unitPriceVnd() < 0L) return "INVALID_PRICE";
        if (s.occurredAt() == null) return "MISSING_EVENT_TIME";
        try {
            Math.multiplyExact(s.quantity(), s.unitPriceVnd());
        } catch (ArithmeticException ex) {
            return "AMOUNT_OVERFLOW";
        }
        return null;
    }

    public static void main(String[] args) {
        Instant t0 = Instant.parse("2026-11-01T10:00:00Z");
        List<Sale> input = List.of(
            new Sale("E-01", " pen ", 2, 5_000, t0),
            new Sale("E-02", "BOOK", 1, 20_000, t0.plusSeconds(1)),
            new Sale("E-03", "PEN", 3, 5_000, t0.plusSeconds(2)),
            new Sale("E-02", "BOOK", 1, 20_000, t0.plusSeconds(1)),
            new Sale("E-04", "BOOK", 2, 20_000, t0.plusSeconds(4)),
            new Sale("E-05", "PEN", 1, 5_000, t0.plusSeconds(5)),
            new Sale("E-06", "PEN", -1, 5_000, t0.plusSeconds(6)),
            new Sale("E-01", "PEN", 4, 5_000, t0),
            new Sale("E-07", "BOOK", 1, 20_000, t0.plusSeconds(8))
        );

        // Buoc 1: chuan hoa/kiem tra; dedup truoc aggregate.
        Map<String, Sale> firstById = new LinkedHashMap<>();
        List<Issue> issues = new ArrayList<>();
        int duplicates = 0;
        for (int i = 0; i < input.size(); i++) {
            Sale sale = normalize(input.get(i));
            String error = validationError(sale);
            if (error != null) {
                issues.add(new Issue(i + 1, error));
                continue;
            }

            Sale first = firstById.putIfAbsent(
                sale.eventId(), sale);
            if (first != null) {
                if (first.equals(sale)) {
                    duplicates++;
                } else {
                    issues.add(new Issue(
                        i + 1, "EVENT_ID_CONFLICT"));
                }
            }
        }
        List<Sale> accepted = List.copyOf(firstById.values());

        // Buoc 2: fold tung su kien vao state theo khoa.
        Map<String, Metric> stateBySku = new TreeMap<>();
        Metric runningAll = null;
        for (Sale sale : accepted) {
            Metric delta = Metric.of(sale);
            Metric before = stateBySku.get(sale.sku());
            Metric nextGroup =
                before == null ? delta : before.plus(delta);
            Metric nextAll =
                runningAll == null ? delta : runningAll.plus(delta);

            // Tinh ca hai gia tri moi truoc khi thay state.
            // Neu overflow, khong publish trang thai dang do.
            stateBySku.put(sale.sku(), nextGroup);
            runningAll = nextAll;
            System.out.printf(
                Locale.ROOT,
                "after=%s total=%d VND%n",
                sale.eventId(), runningAll.revenueVnd());
        }

        // Buoc 3: tinh lai bang Stream API de doi chung.
        Map<String, Metric> recomputed = accepted.stream()
            .collect(Collectors.toMap(
                Sale::sku,
                Metric::of,
                Metric::plus,
                TreeMap::new
            ));

        Metric finalAll = stateBySku.values().stream()
            .reduce(Metric::plus)
            .orElseThrow(() ->
                new IllegalStateException("NO_ACCEPTED_SALES"));

        if (!stateBySku.equals(recomputed)
            || !finalAll.equals(runningAll)
            || input.size() !=
                accepted.size() + duplicates + issues.size()
            || accepted.size() != 6
            || duplicates != 1 || issues.size() != 2
            || !new Metric(3, 6, 30_000, 5_000, 15_000)
                .equals(stateBySku.get("PEN"))
            || !new Metric(3, 4, 80_000, 20_000, 40_000)
                .equals(stateBySku.get("BOOK"))
            || finalAll.events() != 6
            || finalAll.units() != 10
            || finalAll.revenueVnd() != 110_000L) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        // Buoc 4: chi cong bo khi da doi soat thanh cong.
        stateBySku.forEach((sku, m) ->
            System.out.printf(
                Locale.ROOT,
                "%s events=%d units=%d revenue=%d"
                    + " min=%d max=%d avg=%s%n",
                sku, m.events(), m.units(),
                m.revenueVnd(), m.minLineVnd(), m.maxLineVnd(),
                m.averageLineVnd().toPlainString())
        );
        System.out.printf(
            Locale.ROOT,
            "input=%d accepted=%d duplicates=%d quarantined=%d%n",
            input.size(), accepted.size(), duplicates, issues.size());
        System.out.printf(
            Locale.ROOT,
            "all events=%d units=%d revenue=%d avg=%s%n",
            finalAll.events(), finalAll.units(),
            finalAll.revenueVnd(),
            finalAll.averageLineVnd().toPlainString());
        issues.forEach(issue ->
            System.out.printf(
                Locale.ROOT, "issue.row=%d reason=%s%n",
                issue.rowNo(), issue.reasonCode()));
        System.out.println("recomputedStateCheck=PASS");
    }
}
~~~

Chạy:

~~~bash
javac AccumulatedStateDemo.java
java AccumulatedStateDemo
~~~

Đầu ra dự kiến:

~~~text
after=E-01 total=10000 VND
after=E-02 total=30000 VND
after=E-03 total=45000 VND
after=E-04 total=85000 VND
after=E-05 total=90000 VND
after=E-07 total=110000 VND
BOOK events=3 units=4 revenue=80000 min=20000 max=40000 avg=26666.67
PEN events=3 units=6 revenue=30000 min=5000 max=15000 avg=10000.00
input=9 accepted=6 duplicates=1 quarantined=2
all events=6 units=10 revenue=110000 avg=18333.33
issue.row=7 reason=INVALID_QUANTITY
issue.row=8 reason=EVENT_ID_CONFLICT
recomputedStateCheck=PASS
~~~

### 7.2. Vì sao dùng `Metric` bất biến?

Mỗi phép `plus()` trả một `Metric` **mới**, không chỉnh sửa state cũ trong lúc tính. Lợi ích:

- Dễ xem xét phép cập nhật như một hàm từ hai giá trị vào thành một kết quả.
- Có thể tính `nextGroup` và `nextAll` trước, rồi mới thay giá trị lưu trong Map.
- Khi `Math.addExact` phát hiện overflow ở một phép cộng, không tự làm hỏng đối tượng state cũ.
- Có thể kiểm thử tính kết hợp của phép merge trên những dữ liệu nằm trong miền hỗ trợ.

Đây là **khả năng kiểm soát lỗi trong bộ nhớ**, chưa phải transaction với DB hoặc sink. Nếu ghi kết quả ra ngoài giữa chừng, chỉ dùng immutable record **không bảo đảm** rollback hoặc exactly-once.

### 7.3. `Metric.plus()` có thể gộp partial state

Với state của từng SKU:

~~~java
Metric merged = partialA.plus(partialB);
~~~

Miễn hai nhánh xử lý **hai tập sự kiện không chồng lấn** và có cùng hợp đồng đơn vị, `merged` có thể đại diện tổng của hai nhánh. Tính chất này làm nền tảng cho partial aggregation trong batch phân tán.

**Đừng tự gộp `averageLineVnd()` của các nhánh.** `Metric` giữ `revenueVnd` và `events`, cho phép tính trung bình có trọng số đúng sau merge.

### 7.4. Giới hạn của mã minh họa

- Đây là **batch hữu hạn**; `LinkedHashMap` và `TreeMap` chỉ tồn tại trong RAM, không tự checkpoint hoặc chống trùng xuyên restart.
- Bản ghi đầu vào đã có `Instant`, `long`; dữ liệu thực phải decode, parse và kiểm tra schema/đơn vị trước.
- `eventId` được giả định duy nhất trên hai SKU; nếu mỗi nguồn dùng một namespace ID riêng, phải xây khóa ghép phù hợp.
- So `Sale` để nhận diện replay dựa vào tất cả trường, bao gồm event time. Nếu hệ thống thay đổi metadata giao nhận `receivedAt`, không nên đưa trường ấy vào phép so payload nghiệp vụ.
- Kịch bản này là **sự kiện SALE độc lập và số tiền không âm**. Hoàn tiền/correction cần quy tắc nghiệp vụ khác, không được đổi dấu hoặc xử lý tùy tiện.
- Nhánh `issues` chỉ ghi row number và reason trong RAM; production cần lưu bền vững, có tham chiếu nguồn, kiểm soát truy cập, vòng đời xử lý lỗi.
- Đầu ra in trên console sau khi đối soát; production phải phối hợp ghi sink, version, retry và idempotency.
- Không có state theo event-time window trong chương trình; phần tiếp theo mô tả những yêu cầu cần thêm.

## 8. Khử trùng lặp, sửa sự kiện và lỗi tổng hợp

### 8.1. Replay là một lần nhận, không phải đóng góp mới

Nếu `E-02` được gửi lại nguyên vẹn, **số lần nhận** tăng nhưng **số sự kiện nghiệp vụ duy nhất** không đổi. Vì phép cộng không idempotent, replay phải được xử lý **trước** bước cập nhật:

~~~text
Lần đầu E-02 → accepted → BOOK +20.000
Replay E-02  → duplicate → BOOK +0
~~~

“+0” ở đây là **không thực thi thêm phép cập nhật**, không phải tạo một giao dịch số tiền 0. Nếu chỉ đơn giản chèn `amount=0` vào state, `events` có thể bị đếm thêm và làm sai trung bình.

### 8.2. Cùng khóa nhưng payload khác cần quy tắc correction

`E-01` ban đầu có số lượng 2; sau đó cùng ID lại có số lượng 4. Có ít nhất hai khả năng:

1. **Nguồn phát mâu thuẫn:** cần cách ly `EVENT_ID_CONFLICT` và điều tra.
2. **Bản sửa có thẩm quyền:** cần `revision` hoặc `correctionOf`, quy tắc thay thế và đối soát tác động cũ.

Nếu sửa số tiền đã đóng góp từ 10.000 lên 20.000 VND, một mô hình cập nhật đúng theo sự kiện có thể cần:

\[
\Delta=20000-10000=10000\ \text{VND}
\]

Nhưng chỉ cộng delta khi nguồn xác nhận đây là **bản sửa hợp lệ của cùng sự kiện**, state còn biết giá trị cũ và hành động thay thế được áp dụng đúng một lần. Cần điều chỉnh `min`, `max`, `distinct count` hoặc phân vị cẩn trọng: phép trừ tổng **không đủ** để khôi phục mọi thống kê.

Ví dụ, nếu giá trị nhỏ nhất đang là 5.000 VND và bản ghi tạo nên min bị thu hồi, không thể biết min mới từ **một số min duy nhất** nếu không có thêm state hoặc khả năng tái tính từ lịch sử.

### 8.3. Overflow của phép cập nhật

Một sự kiện có thể có `quantity × price` vừa `long`, nhưng doanh thu lũy kế nhóm vẫn vượt `long` khi cộng nhiều sự kiện. Cần kiểm tra ở **cả hai ranh giới**:

~~~java
long line = Math.multiplyExact(quantity, price);
long nextTotal = Math.addExact(currentTotal, line);
~~~

Nếu aggregate overflow:

- Không âm thầm bỏ sự kiện cuối cho vừa giới hạn.
- Không công bố state bị wraparound.
- Cân nhắc `BigInteger` cho tổng hoặc thay đổi hợp đồng kiểu số.
- Cần báo **lỗi tổng hợp** riêng với lỗi một record không hợp lệ.

Trong xử lý song song có thể có thứ tự gộp khác nhau. Đối với số âm/dương lớn, một tổng trung gian có thể overflow dù tổng cuối vừa `long`; để tránh phụ thuộc thứ tự, có thể gộp bằng kiểu rộng rồi chỉ thu hẹp có kiểm tra ở đích.

## 9. Trạng thái trong streaming: cửa sổ và dữ liệu đến muộn

Với luồng liên tục, “tổng doanh thu từ khi bắt đầu chạy” có thể tăng không giới hạn. Thay vào đó, nghiệp vụ thường muốn:

- **Tổng theo cửa sổ** 5 phút/1 giờ/mỗi ngày.
- **Tổng liên tục theo entity** với state và retention có kiểm soát.
- **Tổng theo phiên (session)** với khoảng ngắt được định nghĩa.

Ví dụ cửa sổ event time nửa kín:

\[
[10{:}00,10{:}05),\quad[10{:}05,10{:}10)
\]

State có thể được khóa theo:

~~~text
key = (sku, windowStart, windowEnd)
state = (events, units, revenueVnd, minAmount, maxAmount)
~~~

### 9.1. Event time khác processing time

Một giao dịch xảy ra lúc **10:04** nhưng được nhận lúc **10:08**:

- Nếu dùng **event time**, nó thuộc cửa sổ **[10:00,10:05)**.
- Nếu dùng **processing time**, nó có thể bị tính vào cửa sổ đến sau.

Cần chốt cách phân nhóm thời gian từ hợp đồng, không để mỗi worker tùy chọn.

~~~mermaid
flowchart TD
    A["Sự kiện có eventTime"] --> B["Validate eventTime + dedup"]
    B --> C["Tính windowId"]
    C --> D["Tra state (sku, windowId)"]
    D --> E["Cập nhật metric"]
    E --> F{"Window được phép công bố?"}
    F -->|Bản tạm| G["Upsert PROVISIONAL + version"]
    F -->|Đã đủ điều kiện chốt| H["Upsert FINAL + version"]
    B -->|Late ngoài chính sách| I["Late-event policy / quarantine"]
~~~

### 9.2. Watermark và allowed lateness

**Watermark** là cơ chế ước tính mức tiến độ event time của luồng; nó **không phải bằng chứng tuyệt đối** rằng mọi sự kiện cũ đã tới.

Hợp đồng cần quy định:

| Vấn đề | Câu hỏi cần trả lời |
| --- | --- |
| **Window** | Tumbling, sliding hay session? Biên `[start,end)` theo vùng giờ nào? |
| **Watermark** | Dựa trên nguồn/partition nào; xử lý nguồn không có dữ liệu thế nào? |
| **Allowed lateness** | Sau mốc nào vẫn chấp nhận sửa cửa sổ? |
| **Revision** | Khi late event tới, phát update/upsert/retraction hay giữ kết quả cuối? |
| **State retention** | Khi nào xóa `(sku,window)` và trạng thái dedup liên quan? |
| **Late beyond policy** | Bỏ theo hợp đồng, cách ly hay yêu cầu batch backfill? |

Nếu window đã công bố tổng 100.000 VND mà nhận thêm sự kiện 10.000 VND hợp lệ, không được phát tổng **110.000 như một bản ghi bổ sung** nếu downstream đang cộng các bản công bố. Sink cần hiểu đó là **phiên bản thay thế** của cùng `(sku,window)`, hoặc nhận đúng **delta** theo một hợp đồng khác.

### 9.3. TTL là đánh đổi bộ nhớ với tính đúng

State theo khóa và cửa sổ cần được giữ đủ lâu để xử lý retry, dữ liệu đến muộn hoặc backfill đã cam kết. Nếu xóa quá sớm:

- Một replay có thể được tính như sự kiện mới.
- Một cửa sổ đã mất state không thể cập nhật chính xác.
- Một bản sửa có thể không biết giá trị cũ để tạo delta.

Giữ mãi mọi state cũng không thực tế với luồng vô hạn. Có thể dùng **TTL + checkpoint + lưu trữ bền vững + idempotency ở sink**, nhưng phải ghi rõ lớp nào bảo vệ tính đúng đến mốc nào.

## 10. Trạng thái, checkpoint và exactly-once ở hệ thống phân tán

Một bản ghi thường tác động ít nhất ba đối tượng:

1. **Tiến độ đọc nguồn**: offset/checkpoint cho biết đến đâu.
2. **State nội bộ**: số liệu theo khóa và tập dedup đã thấy.
3. **Kết quả bên ngoài**: DB, bảng báo cáo, message downstream.

Nếu ba thành phần không được phối hợp, một lần crash có thể làm kết quả mất hoặc bị áp dụng hai lần.

### 10.1. Sự cố sau khi cập nhật nhưng trước checkpoint

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant C as Consumer
    participant S as Sink
    P->>C: E-01
    C->>C: state PEN += 10.000
    C->>S: Ghi PEN=10.000
    S-->>C: Ghi thành công
    Note over C: Crash trước checkpoint/ack
    P->>C: Replay E-01
    C->>C: State khôi phục có thể chưa biết E-01
    C->>S: Nguy cơ cộng trùng nếu ghi không idempotent
~~~

**Checkpoint state** không tự chứng minh sink đã ghi exactly-once. Khi ứng dụng retry sau crash, cần thiết kế:

- Checkpoint và offset của nguồn nhất quán với state đã lưu.
- Dedup theo khóa với trạng thái bền vững trong phạm vi replay.
- Ghi sink bằng **upsert/version**, ràng buộc unique hoặc transaction phù hợp.
- Nếu sink nhận **delta** thay vì **giá trị snapshot**, phải có idempotency cho từng lần thay đổi.
- Nếu dùng transactional sink, xác nhận rõ transaction phối hợp với tiến độ nguồn và state theo bảo đảm của framework.

Thuật ngữ **“exactly-once”** phải ghi **phạm vi**: exactly-once ở phép xử lý nội bộ, ở state store, hay ở tác động nghiệp vụ cuối cùng? Java Collections và Stream API tự nó **không cung cấp checkpoint hoặc exactly-once với sink bên ngoài**.

### 10.2. Trạng thái theo khóa trên nhiều worker

Ở hệ thống phân tán, các bản ghi có cùng `sku` thường cần được định tuyến tới **cùng vùng trạng thái** hoặc gộp qua giao thức có quy tắc:

| Vấn đề | Điều kiện thiết kế |
| --- | --- |
| **Partition key** | Chọn khóa phù hợp với mục tiêu nhóm; chuẩn hóa trước phân vùng |
| **Keyed state** | Một khóa có một nguồn cập nhật được điều phối hoặc kho chung an toàn |
| **Partial aggregate** | Gộp theo hàm merge tương thích, dữ liệu không chồng lấn |
| **Rebalance** | Di chuyển state an toàn khi tăng/giảm worker |
| **Hot key** | SKU có tải lớn có thể làm một partition quá tải |
| **Backpressure** | Khi state store/sink chậm, nguồn phải điều tiết hoặc buffer có giới hạn |
| **Checkpoint/recovery** | State, dedup và offset khôi phục nhất quán |
| **Version/contract** | Mọi worker dùng cùng định nghĩa đơn vị, key và window |

Đừng chia các bản ghi cùng khóa cho hai worker rồi lấy **mỗi worker một `HashMap`** và cho rằng đó là một state toàn cục. Cần cơ chế phân vùng hoặc fan-in đúng.

### 10.3. Dữ liệu nóng, trạng thái lớn và backpressure

Số lượng state thường tăng theo:

\[
N_{\mathrm{state}}\approx
N_{\mathrm{activeKeys}}\times
N_{\mathrm{activeWindowsPerKey}}
\]

Đây là **ước lượng**, không phải công thức chi phí byte chính xác: còn overhead key, index, state backend, checkpoint, buffer và replica.

Nếu có một SKU cực nóng, nó có thể nghẽn dù các SKU khác rải đều. Cân nhắc:

- **Local/partial aggregation** rồi merge, chỉ khi phép gộp hợp lệ.
- Tách tải theo subkey và fan-in cùng window/version, bảo đảm không tính trùng.
- Hạn mức queue/buffer, backpressure, điều chỉnh số worker hoặc backend state.
- Theo dõi độ trễ cập nhật, thời gian checkpoint, heap/GC, I/O và consumer lag.

Tăng worker **không tự sửa** một phép update phụ thuộc thứ tự theo cùng entity, cũng không giải quyết lỗi state thiếu, trùng hoặc không tương thích.

## 11. Đặt ranh giới giữa state nội bộ và công bố kết quả

Một accumulator có thể thay đổi hàng nghìn lần trước khi một bản kết quả được công bố. Cần phân biệt:

- **Working state:** trạng thái đang được cập nhật, có thể còn phụ thuộc dữ liệu chờ.
- **Snapshot:** ảnh chụp state tại một offset/batch/window đã xác định.
- **Provisional result:** kết quả tạm, có thể có bản sửa.
- **Final result:** kết quả được đánh dấu chốt theo hợp đồng, chưa chắc không bao giờ bị backfill nếu quy trình cho phép sửa lịch sử.

Ví dụ sink lưu:

~~~json
{
  "sku": "PEN",
  "windowStart": "2026-11-01T10:00:00Z",
  "windowEndExclusive": "2026-11-01T10:05:00Z",
  "version": 3,
  "status": "PROVISIONAL",
  "events": 3,
  "units": 6,
  "revenueVnd": 30000,
  "sourceCheckpoint": "partition-2:offset-240"
}
~~~

Đây là **mẫu kết quả minh họa**, không phải cấu hình bắt buộc của một framework. Điều quan trọng là các trường cho biết **state này thuộc khóa/kỳ nào, tính từ dữ liệu tới đâu, phiên bản nào và người đọc có được coi là cuối chưa**.

### 11.1. Upsert snapshot khác append delta

| Cách ghi | Ý nghĩa | Yêu cầu |
| --- | --- | --- |
| **Upsert snapshot** | Thay tổng hiện tại của cùng `(key,window)` | Version và idempotency, tránh bản cũ ghi đè bản mới |
| **Append delta** | Phát từng thay đổi tiền hoặc count | ID duy nhất cho delta, đúng một lần, kiểm tra thứ tự nếu cần |
| **Append-only final** | Mỗi `(key,window)` có một bản cuối | Không công bố trước khi đủ điều kiện; backfill phải có quy tắc |

Nếu mỗi sự kiện phát `PEN=10000`, rồi `PEN=25000`, sau đó downstream cộng **cả hai snapshot**, kết quả sẽ thành 35.000 dù state thật là 25.000. **Hợp đồng của sink phải chỉ rõ kết quả là snapshot hay delta.**

### 11.2. Khi nào cần tái tính thay vì cập nhật delta?

Có những thống kê dễ cập nhật bằng delta (`count`, `sum`) và những thống kê khó sửa sau khi thu hồi bản ghi (`min`, `max`, distinct, p95). Nếu nghiệp vụ cho phép correction, cần cân nhắc:

- Giữ dữ liệu gốc trong một cửa sổ để **recompute**.
- Giữ state bổ sung như multiset/counters theo giá trị.
- Dùng sketch có hỗ trợ deletion/retraction, nếu framework và thuật toán có bảo đảm phù hợp.
- Chỉ cho phép sửa trong một horizon, sau đó thực hiện batch backfill có version.

Không phải phép aggregation nào cũng có **phép nghịch đảo** để hủy đóng góp một cách chính xác.

## 12. Kiểm thử tích lũy và đối soát

### 12.1. Bất biến sau từng sự kiện

Với sự kiện SALE hợp lệ, không âm, ta có:

1. `events` của nhóm tăng **đúng 1** cho mỗi sự kiện mới được chấp nhận.
2. `units` tăng đúng `quantity`.
3. `revenueVnd` tăng đúng `quantity × unitPriceVnd`.
4. `minLineVnd` không tăng khi thêm phần tử; `maxLineVnd` không giảm.
5. Replay nguyên vẹn **không làm thay đổi bất kỳ state nào**.
6. Bản ghi không hợp lệ **không đi vào accumulator**.
7. Khi mỗi sự kiện thuộc đúng một SKU, tổng doanh thu các SKU bằng tổng doanh thu của mọi sự kiện accepted.

Với nghiệp vụ có hoàn tiền hoặc phép tính không đơn điệu, một số bất biến thay đổi: doanh thu có thể giảm, min/max có thể phải tái tính và count có thể điều chỉnh theo event type. Bài kiểm thử phải phản ánh **hợp đồng thực tế**, không áp đặt bất biến của SALE không âm cho mọi luồng.

### 12.2. Các tình huống nên thử

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Batch rỗng | Không có state theo SKU; không chia trung bình cho 0 |
| Một SKU, một sự kiện | State khởi tạo từ đóng góp đầu tiên |
| Nhiều SKU xen kẽ | Mỗi state chỉ nhận bản ghi đúng khóa |
| Bản ghi trùng hoàn toàn | Không tăng count/units/revenue |
| Cùng ID nhưng payload khác | Cách ly conflict, không ghi đè không có version |
| `quantity=0` hoặc âm khi contract yêu cầu dương | Báo invalid, không góp vào số liệu |
| Từng line amount vừa `long`, tổng nhiều line overflow | Ném lỗi, không công bố state wraparound |
| Trung bình các nhóm kích thước khác nhau | Gộp `(sum,count)`, không lấy trung bình các trung bình |
| Đảo thứ tự sự kiện độc lập | Final sum/count/min/max không đổi theo miền hợp lệ |
| Đảo thứ tự `SET` và `ADD` | Phát hiện state thay đổi; cần thứ tự theo khóa |
| Hai partition không trùng | Partial merge bằng kết quả tổng hợp trực tiếp |
| Hai partition có cùng eventId | Dedup xuyên partition trước hoặc trong hợp nhất |
| Retry sau crash | Không áp dụng cùng sự kiện hai lần tại sink |
| Late event cùng window | Cập nhật version/kết quả theo allowed lateness |
| Xóa state vì TTL | Hành vi replay/correction đúng hợp đồng retention |
| Tăng/giảm worker | State được di chuyển/khôi phục không bỏ sót |
| Một hot key có tải cao | Quan sát lag, state size, backpressure và fan-in |

### 12.3. Chỉ số vận hành

| Chỉ số | Ý nghĩa |
| --- | --- |
| `input_count`, `accepted_count` | Phạm vi đầu vào và số sự kiện đóng góp |
| `duplicate_count`, `conflict_count` | Replay và xung đột khóa |
| `invalid_count_by_reason` | Chất lượng dữ liệu trước state |
| `active_keys`, `active_windows`, `state_bytes` | Ngân sách state hiện tại |
| `state_update_duration_p95` | Chi phí mỗi lần cập nhật |
| `aggregate_overflow_count` | Tổng hợp không còn biểu diễn được |
| `checkpoint_duration`, `recovery_time` | Khả năng khôi phục state |
| `consumer_lag`, `backpressure_events` | Luồng xử lý có theo kịp nguồn không |
| `late_event_count`, `revision_count` | Mức thay đổi báo cáo do dữ liệu đến muộn |
| `sink_upsert_failure`, `idempotency_conflict_count` | Rủi ro công bố thiếu/trùng |
| `reconciliation_mismatch_count` | Phát hiện state đầu ra khác tổng từ dữ liệu accepted |

**Lưu ý về đối soát:** đối chiếu các count ở **cùng batch/window, cùng rule version và cùng trạng thái snapshot**. Nếu lấy `accepted_count` tích lũy sau retry nhưng `input_count` chỉ cho một đoạn offset khác, việc chênh lệch không tự chứng minh mất dữ liệu.

## 13. Các nhầm lẫn thường gặp

| Nhầm lẫn | Điều đúng |
| --- | --- |
| “`map()` và `reduce()` đều không cần state.” | `map` thường độc lập bản ghi; `reduce` kết hợp nhiều bản ghi vào một state. |
| “Running total và final total luôn giống nhau tại mọi thời điểm.” | Running total là trạng thái tạm sau từng bước; final gắn phạm vi hoàn tất. |
| “Trung bình của hai trung bình chính là trung bình toàn bộ.” | Chỉ khi trọng số/số phần tử phù hợp; nên merge `(sum,count)`. |
| “Một số `min` đủ để hoàn tác khi xóa bản ghi nhỏ nhất.” | Không; cần thêm state hoặc tái tính. |
| “Cộng có tính kết hợp nên retry không thể nhân đôi tiền.” | Kết hợp khác idempotent; replay vẫn cộng thêm. |
| “Cùng `eventId` nhưng payload khác cứ giữ bản đến cuối.” | Cần hợp đồng correction/version hoặc cách ly conflict. |
| “Hai worker có `HashMap` riêng đã là keyed state toàn hệ thống.” | Cần partition routing, merge và checkpoint nhất quán. |
| “`parallelStream()` an toàn khi dùng chung một `HashMap` mutable.” | Side effect lên Map không thread-safe có thể sai; dùng collector phù hợp hoặc đồng bộ có thiết kế. |
| “Mọi phép stateful đều có thể merge tùy ý.” | `SET/ADD`, last-write-wins và session phụ thuộc thứ tự. |
| “Checkpoint state là đủ bảo đảm exactly-once ở DB.” | Sink, source offset và state phải phối hợp theo cơ chế có bảo đảm. |
| “Chỉ có giá trị final thì không cần version.” | Late event/backfill/correction có thể sửa kết quả; cần hợp đồng phát hành. |
| “`LongStream.sum()` luôn báo overflow.” | Không; cần reduce exact hoặc kiểu số rộng. |
| “Giữ state mãi sẽ tránh mọi lỗi.” | Tốn tài nguyên, không tự giải quyết sai key, replay đa nguồn hoặc lỗi sink. |
| “TTL hết hạn nghĩa là sự kiện cũ không còn hợp lệ.” | TTL chỉ là chính sách nhớ state; late/replay là quyết định nghiệp vụ khác. |

## 14. Tự kiểm tra

### Câu hỏi

1. Hãy mô tả \(S_{i+1}=f(S_i,e_{i+1})\) với state doanh thu theo SKU. Vì sao đây là xử lý **có trạng thái**?
2. Có ba sự kiện PEN có amount 10.000, 15.000, 5.000 VND. Tổng lũy kế sau từng sự kiện và tổng cuối là gì?
3. Nhánh A có 2 giao dịch, tổng 30.000 VND; nhánh B có 1 giao dịch, tổng 40.000 VND. Trung bình chung đúng là bao nhiêu?
4. Vì sao phép cộng kết hợp được không có nghĩa là idempotent?
5. Hai worker cập nhật cùng SKU nhưng chứa một sự kiện trùng. Chỉ cộng hai partial total có đúng không?
6. Kết quả của `SET(100) → ADD(20)` và `ADD(20) → SET(100)` có giống nhau không? Điều đó ảnh hưởng thiết kế partition thế nào?
7. `Math.multiplyExact` bảo vệ line amount. Vì sao vẫn phải `Math.addExact` khi gộp theo SKU và gộp tổng toàn batch?
8. Có thể tính running total sau từng sự kiện chỉ bằng kết quả cuối của `Stream.reduce()` không?
9. Nếu dùng `Map<String,Metric>` trong RAM, điều gì có thể xảy ra sau restart trước checkpoint?
10. Sự kiện có event time 10:04 nhưng tới lúc 10:08 nên góp vào cửa sổ nào nếu hợp đồng dùng event time? Cần quy định gì để cập nhật kết quả đã công bố?
11. Một kết quả PEN được xuất `10000`, rồi `25000`. Downstream cộng cả hai số thành 35.000. Lỗi thuộc loại nào?
12. Bản ghi tạo ra `min=5000` bị thu hồi. Vì sao chỉ giữ `min=5000` không đủ tính min mới?
13. Với batch ví dụ có 9 lần nhận: 6 accepted, 1 duplicate, 2 invalid/conflict. Phép đối soát là gì? Tổng doanh thu theo SKU bằng bao nhiêu?
14. Tại sao không nên dùng một `HashMap` mutable chung trong `parallelStream().forEach(...)`?

### Gợi ý trả lời

1. Với mỗi sự kiện của SKU \(k\), đọc state \(S_k\) hiện tại rồi cộng amount vào doanh thu và cập nhật count/units; kết quả phụ thuộc những sự kiện trước, nên **có trạng thái**.
2. **10.000 → 25.000 → 30.000 VND**, tổng cuối **30.000 VND**.
3. \((30000+40000)/(2+1)=23333{,}33\) VND; không lấy trung bình đơn giản của hai trung bình nếu số phần tử khác nhau.
4. Vì phép cộng một đóng góp hai lần làm tổng tăng hai lần, dù thứ tự nhóm phép cộng không ảnh hưởng kết quả toán học.
5. **Không** nếu cùng event được tính ở cả hai worker. Phải dedup hoặc dùng hợp đồng hợp nhất/sink ngăn trùng.
6. **120 và 100**; cần giữ thứ tự/version theo entity và không merge kiểu cộng đối với cập nhật phụ thuộc thứ tự.
7. Vì tổng nhiều dòng có thể vượt `long` dù mọi dòng riêng lẻ vừa miền.
8. **Không trực tiếp.** `reduce` trả kết quả cuối; muốn dãy prefix cần scan hoặc vòng lặp/stateful operator phù hợp.
9. Có thể mất trạng thái đã cập nhật rồi **áp dụng replay lần hai**; phải phối hợp checkpoint, nguồn và sink.
10. Thuộc **[10:00,10:05)**; cần watermark, allowed lateness, TTL state và upsert/revision hoặc chính sách late-event rõ ràng.
11. Downstream đã **cộng hai snapshot** thay vì thay thế bản cũ. Cần hợp đồng snapshot-vs-delta, version và sink idempotent.
12. Vì không biết phần tử nhỏ thứ hai từ một giá trị min; cần dữ liệu hoặc cấu trúc bổ sung để recompute.
13. **9 = 6 + 1 + 2**; PEN **30.000 VND**, BOOK **80.000 VND**, tổng **110.000 VND**.
14. `HashMap` không an toàn cho nhiều luồng ghi đồng thời; còn kết quả có thể phụ thuộc lịch chạy. Dùng collector/state partition thích hợp và phép merge hợp lệ.

## Ghi nhớ

- **Tích lũy là cập nhật state qua nhiều bản ghi**; hãy xác định state ban đầu, khóa, hàm cập nhật, thời điểm công bố và bất biến.
- **Giữ đủ state để gộp đúng:** trung bình cần `(sum,count)`, còn min/max và các phép thống kê phức tạp cần xử lý đặc biệt khi có sửa/xóa.
- **Kết hợp và giao hoán không phải idempotent.** Replay có thể làm tăng tổng; phải dedup hoặc ghi sink có cơ chế chống trùng.
- **Running total phụ thuộc thứ tự cập nhật; final aggregate của các phép gộp phù hợp có thể không phụ thuộc thứ tự.** Trạng thái SET/ADD và chuỗi phiên bản cần tôn trọng thứ tự.
- **Java Collections và Stream API** giúp biểu diễn fold, `Map.merge`, `Collectors.toMap`, `groupingBy` trên batch, nhưng không tự có state checkpoint, backpressure, watermark hay exactly-once.
- **Batch, streaming và phân tán** phải bổ sung state backend, window/TTL, late-event policy, checkpoint, retry, idempotency, kiểm soát overflow và đối soát đầu ra.

Trong **DATA_PROCESSING**, tích lũy kết quả không chỉ là phép cộng các con số. Một pipeline đáng tin cậy phải biết **bản ghi nào được đóng góp, thuộc khóa/kỳ nào, state biến đổi ra sao, khi nào có thể gộp an toàn và làm thế nào khôi phục/công bố kết quả mà không bỏ sót hay nhân đôi dữ liệu**.
