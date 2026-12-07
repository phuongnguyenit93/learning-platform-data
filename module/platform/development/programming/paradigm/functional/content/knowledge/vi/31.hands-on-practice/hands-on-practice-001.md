# Chuyển vòng lặp lọc và ánh xạ dữ liệu thành các hàm thuần

Một vòng lặp đi qua danh sách, kiểm tra điều kiện rồi tạo dữ liệu đầu ra là công việc quen thuộc trong mọi ứng dụng. Bản thân `for` không sai, và **dùng `stream()` không tự động khiến chương trình trở thành lập trình hàm**. Giá trị của việc chuyển đổi nằm ở chỗ ta tách được hai quyết định rõ ràng: **phần tử nào được giữ** (*filter*) và **mỗi phần tử được biến đổi thành gì** (*map*); cả hai có thể được biểu diễn bằng những **hàm thuần khiết**, kiểm thử độc lập và hợp thành mà không cần trạng thái ngoài.

Bài thực hành thuộc chương **Thực hành** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ chuyển từng bước một đoạn xử lý danh sách sản phẩm thành hàm `eligible`, `toCard` và pipeline `filter → map → collect` trong Java 8. Qua đó, người học vận dụng **pure function, dữ liệu bất biến, hàm bậc cao, hợp thành**, đồng thời phân biệt tính thuần khiết với cú pháp lambda, cách duyệt dữ liệu, lazy evaluation và các tác dụng phụ có thể bị giấu trong callback. Phần nâng cao mở rộng sang `Optional`, xử lý lỗi, phép tổng hợp và song song.

Điểm quan trọng của bài này là **giữ nguyên hành vi đã được quy định** trong khi refactor. Nếu phiên bản Stream đẹp hơn nhưng vô tình bỏ sản phẩm, đổi thứ tự, sửa dữ liệu đầu vào hoặc làm mất một lỗi cần báo, quá trình chuyển đổi vẫn thất bại.

> **Phạm vi:** Các ví dụ chính chạy trên **Java 8 trở lên**, không cần thư viện ngoài. Một chương trình đầy đủ, có kiểm tra bằng assertion tự viết, xuất hiện ở phần 10. Mã có nhãn “phản ví dụ” dùng để nhận diện lỗi, không phải lời khuyên triển khai production.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc một vòng lặp truyền thống và phân tách **nguồn dữ liệu, điều kiện giữ phần tử, phép ánh xạ và cách tạo kết quả**.
2. Viết một **predicate thuần khiết** `Product × Policy → boolean` và một **mapper thuần khiết** `Product → ProductCard`.
3. Tạo pipeline `stream().filter(...).map(...).collect(...)` mà không làm thay đổi nguồn hoặc ghi dữ liệu ngoài.
4. Giải thích vì sao **biến cục bộ mutable, không thoát ra ngoài** có thể là một chi tiết triển khai hợp lệ của một hàm thuần khiết theo hành vi quan sát.
5. Dùng **value object bất biến**, kiểm soát `null`, dữ liệu không hợp lệ và tràn số trước khi refactor.
6. Viết kiểm thử đối chiếu kết quả của **vòng lặp ban đầu**, **các hàm thuần** và **Stream pipeline**.
7. Phân biệt `filter → map` với `map → filter`, đặc biệt khi mapper tốn chi phí hoặc có thể ném lỗi.
8. Nhận diện và cô lập **logging, thời gian, random, database, I/O và mutable state** khỏi phép lọc/ánh xạ.
9. Biết khi nào nên dùng vòng lặp rõ ràng thay vì Stream, và khi nào một phép xử lý **song song** đòi thêm điều kiện.
10. Tự thực hiện bài refactor có yêu cầu, checkpoint, tiêu chí nghiệm thu và bài tập mở rộng.

## 1. Bài toán thực hành và hợp đồng đầu ra

Một cửa hàng có danh sách sản phẩm để xuất các thẻ hiển thị trên trang giới thiệu. Mỗi **`Product`** gồm:

- `sku`: mã sản phẩm, chuỗi không rỗng.
- `name`: tên hiển thị, có thể có khoảng trắng thừa ở hai đầu.
- `active`: sản phẩm đang được niêm yết hay không.
- `stock`: số lượng tồn kho, số nguyên không âm.
- `unitPriceCents`: giá một đơn vị theo **cent**, số nguyên không âm.

Chính sách lựa chọn **`SelectionPolicy`** gồm:

- `minStock`: số lượng tồn tối thiểu, là số dương.
- `minPriceCents`: đơn giá tối thiểu, không âm.

**Yêu cầu nghiệp vụ:** Chỉ giữ sản phẩm có `active == true`, `stock >= minStock` và `unitPriceCents >= minPriceCents`. Với sản phẩm được giữ, tạo một **`ProductCard`** gồm:

- `sku` gốc, không tự đổi mã.
- `title` là `name.trim()`, bỏ khoảng trắng đầu/cuối theo ngữ nghĩa `String.trim` của Java 8.
- `stockValueCents = stock × unitPriceCents`, tính bằng `Math.multiplyExact` để báo lỗi nếu tràn `long`.

Danh sách thẻ phải **giữ thứ tự xuất hiện của sản phẩm trong danh sách nguồn**. Nếu có hai sản phẩm trùng `sku` trong nguồn, bài này **không tự loại trùng**; mỗi phần tử vẫn được đánh giá độc lập. Nguồn rỗng hoặc không có sản phẩm đủ điều kiện cho **danh sách rỗng**.

### 1.1. Ví dụ mong đợi

| STT | SKU | Tên gốc | Active | Stock | Giá (cent) | Kết quả |
|---:|---|---|---|---:|---:|---|
| 1 | P-01 | `"  Sổ tay  "` | true | 4 | 1.200 | Giữ: `("P-01","Sổ tay",4.800)` |
| 2 | P-02 | `"Bút chì"` | true | 0 | 200 | Bỏ: hết hàng và dưới ngưỡng |
| 3 | P-03 | `"Bình nước"` | false | 8 | 3.500 | Bỏ: không active |
| 4 | P-04 | `"  Túi vải"` | true | 3 | 6.500 | Giữ: `("P-04","Túi vải",19.500)` |
| 5 | P-05 | `"Sticker"` | true | 2 | 400 | Bỏ: dưới ngưỡng giá |

Với `minStock = 2` và `minPriceCents = 1_000`, kết quả đúng là **hai thẻ P-01 rồi P-04**. Giá trị tồn kho lần lượt là **4.800** và **19.500 cent**.

### 1.2. Những điều KHÔNG được thay đổi trong lúc refactor

- Không cập nhật `stock`, `active`, `name` hay `unitPriceCents` của sản phẩm.
- Không tự gọi database, API, đồng hồ, random hoặc logging trong `eligible`/`toCard`.
- Không thay đổi điều kiện lọc thành `>` nếu nghiệp vụ yêu cầu `>=`.
- Không đổi thứ tự hai thẻ còn lại.
- Không tính `stock × price` cho dòng bị loại nếu điều đó gây lỗi không cần thiết: **lọc trước, ánh xạ sau**.
- Không ngầm chuyển chính sách tràn từ **ném `ArithmeticException`** sang **quay vòng số `long`**.
- Không biến dữ liệu không hợp lệ thành một giá trị mặc định mà không có yêu cầu.
- Không loại trùng SKU, tự sort hoặc biến mọi chuỗi thành chữ hoa chỉ vì dễ làm trong Stream.

**Checkpoint 1:** Trước khi nhìn vào đoạn code, hãy tự trả lời: nếu stock đúng bằng `minStock` và giá đúng bằng `minPriceCents` thì sản phẩm **được giữ** hay bị bỏ? Theo hợp đồng, nó **được giữ**.

## 2. Xác định những thành phần của một vòng lặp

Xét đoạn mã sử dụng kiểu `Product`, `SelectionPolicy` và `ProductCard` sẽ được định nghĩa đầy đủ ở phần 10:

```java
List<ProductCard> cards = new ArrayList<>();

for (Product product : products) {
    if (!product.isActive()) {
        continue;
    }
    if (product.stock() < policy.minStock()) {
        continue;
    }
    if (product.unitPriceCents() < policy.minPriceCents()) {
        continue;
    }

    String title = product.name().trim();
    long inventoryValue = Math.multiplyExact(
            (long) product.stock(),
            product.unitPriceCents()
    );

    cards.add(new ProductCard(
            product.sku(), title, inventoryValue
    ));
}
```

Đây là một vòng lặp tuần tự **rõ ràng và có thể đúng**. Ta cần nhận diện cấu trúc:

| Thành phần | Đoạn mã | Vai trò |
|---|---|---|
| Nguồn | `products` | Dãy các `Product` |
| Điều kiện | Ba câu `if`/`continue` | Chọn phần tử cần giữ |
| Ánh xạ | Tạo `title` và `inventoryValue` | Chuyển `Product` thành `ProductCard` |
| Bộ gom | `cards.add(...)` | Tạo danh sách kết quả |
| Thứ tự | `for-each` theo `products` | Giữ encounter order |

Một phép chuyển đổi hợp lý là:

```text
Nguồn                  Predicate               Mapper            Kết quả
List<Product> --filter(eligible)--> Product --map(toCard)--> ProductCard
                        |                              |
                 false: bỏ qua                   collect thành List
```

Ta vẫn giữ **bốn trách nhiệm** đó sau khi refactor; chỉ làm chúng **rõ ràng hơn** trong chữ ký hàm và pipeline.

### 2.1. Vòng lặp không đồng nghĩa với tác dụng phụ nghiệp vụ

`cards.add(...)` sửa một danh sách **cục bộ**, không được chia sẻ ra ngoài trong khi xây kết quả. Nếu chương trình chỉ trả kết quả mới, không thay đổi input hay môi trường, việc dùng biến cục bộ mutable **không tự làm cả hàm bị coi là không thuần khiết theo hành vi quan sát**.

Ngược lại, code dùng Stream nhưng làm:

```java
products.stream()
        .filter(p -> {
            auditLogger.send(p.sku()); // I/O ẩn.
            return p.isActive();
        })
        .collect(java.util.stream.Collectors.toList());
```

thì **không pure** chỉ vì có `filter`. `auditLogger` là dịch vụ ngoài giả định; lời gọi I/O thuộc một ranh giới khác.

### 2.2. Hai mức đánh giá purity

**Hàm xử lý một phần tử:** `eligible(product, policy)` và `toCard(product)` có thể thuần khiết vì chỉ đọc các **giá trị bất biến** đã được truyền vào.

**Hàm xử lý cả danh sách:** `selectCards(products, policy)` có thể được suy luận như hàm thuần khiết nếu **nguồn và phần tử không bị sửa trong khi chạy** và nó trả một kết quả mới không làm lộ accumulator mutable. Nếu `products` là `ArrayList` được một luồng khác cập nhật đồng thời, purity của hai helper **không tự bảo đảm** toàn bộ việc duyệt nguồn là nhất quán.

## 3. Bước 1 — Trích predicate thuần khiết

Một predicate trả kết quả đúng/sai:

\[
\operatorname{eligible}:
(\mathrm{Product},\mathrm{SelectionPolicy})
\rightarrow\mathrm{boolean}.
\]

Ta viết thành hàm riêng:

```java
static boolean eligible(
        Product product, SelectionPolicy policy
) {
    return product.isActive()
            && product.stock() >= policy.minStock()
            && product.unitPriceCents() >= policy.minPriceCents();
}
```

### 3.1. Vì sao đây là hàm thuần khiết trong miền dữ liệu đã chọn?

- `Product` và `SelectionPolicy` là các **value object bất biến** theo mô hình bài học.
- Hàm không đọc `static mutable`, đồng hồ, random hay I/O.
- Hàm không gọi setter hoặc ghi trạng thái ngoài.
- Với cùng hai **giá trị đầu vào**, kết quả boolean không đổi.
- Ba điều kiện được kết hợp bằng `&&`, giúp diễn đạt đúng “đều phải thỏa”.

Nếu một getter như `product.stock()` lại gọi API tồn kho live mỗi lần, giả thiết trên **không còn đúng**. Tên getter không làm dữ liệu tự động bất biến; phần 10 dùng trường `final` với kiểu dữ liệu bất biến để bảo đảm ý nghĩa này.

### 3.2. Phải giữ ngữ nghĩa ranh giới

```java
// Đúng theo yêu cầu:
product.stock() >= policy.minStock()

// Thay đổi yêu cầu, không phải refactor tương đương:
product.stock() > policy.minStock()
```

Một test chỉ dùng số tồn kho 5 và ngưỡng 2 sẽ không phát hiện sự khác biệt này. Cần test **đúng bằng ngưỡng**.

### 3.3. Dùng `&&` thay vì `&`

Với boolean, `&&` **short-circuit**: nếu điều kiện trước đã sai, điều kiện sau không cần đánh giá. `&` cũng có thể tính AND boolean nhưng **đánh giá cả hai vế**.

Ở predicate thuần khiết trên dữ liệu hợp lệ, kết quả logic có thể giống nhau, nhưng chi phí và khả năng ném lỗi ở biểu thức sau có thể khác. Dùng `&&` ở đây vừa dễ đọc vừa đúng ý “chỉ kiểm tra tiếp nếu còn khả năng hợp lệ”.

### 3.4. Test nhỏ cho predicate

```java
SelectionPolicy policy = new SelectionPolicy(2, 1_000L);

Product exact = new Product(
        "P-X", "Đúng ngưỡng", true, 2, 1_000L
);

Product inactive = new Product(
        "P-Y", "Ngừng bán", false, 5, 2_000L
);

if (!eligible(exact, policy)) {
    throw new AssertionError("Giá trị bằng ngưỡng phải hợp lệ");
}
if (eligible(inactive, policy)) {
    throw new AssertionError("Sản phẩm inactive phải bị loại");
}
```

Đây là các câu lệnh đặt trong một phương thức Java hoặc test; ở phần 10 sẽ có một chương trình chạy độc lập với những trường hợp tương tự.

**Checkpoint 2:** Liệu có cần kiểm tra `active` bằng một lời gọi database ngay trong `eligible`? **Không**. Nếu trạng thái active đến từ database, tầng I/O nên đọc rồi tạo `Product` snapshot trước khi gọi predicate.

## 4. Bước 2 — Trích mapper thuần khiết

Mapper chuyển một giá trị `Product` đã được chọn thành một giá trị `ProductCard`:

\[
\operatorname{toCard}:
\mathrm{Product}\rightarrow\mathrm{ProductCard}.
\]

```java
static ProductCard toCard(Product product) {
    String title = product.name().trim();
    long stockValueCents = Math.multiplyExact(
            (long) product.stock(),
            product.unitPriceCents()
    );
    return new ProductCard(
            product.sku(), title, stockValueCents
    );
}
```

### 4.1. Mapper không phải là nơi lọc

Không nên dùng `null` làm tín hiệu “sản phẩm này không đủ điều kiện”:

```java
// PHẢN VÍ DỤ: nhập nhằng giữa filter và map.
static ProductCard unclear(Product product) {
    if (!product.isActive()) {
        return null;
    }
    return new ProductCard(
            product.sku(), product.name().trim(),
            Math.multiplyExact(
                    (long) product.stock(), product.unitPriceCents()
            )
    );
}
```

Một pipeline `map(unclear)` lúc đó có thể phát sinh phần tử `null`; các bước sau phải đoán null có nghĩa “bỏ qua” hay “lỗi”. Cách rõ ràng là:

```java
source.stream()
        .filter(p -> eligible(p, policy))
        .map(YourClass::toCard)
        .collect(java.util.stream.Collectors.toList());
```

`YourClass` ở ví dụ ngắn là tên lớp chứa hàm `toCard`. Chương trình đầy đủ sử dụng tên lớp thực `FunctionalFilterMapLab`.

### 4.2. Không sửa input khi chuẩn hóa

```java
// PHẢN VÍ DỤ: thay đổi sản phẩm nguồn.
product.setName(product.name().trim());
return new ProductCard(...);
```

Với `Product` bất biến, không tồn tại `setName`. Tạo `title` mới bằng `trim()` là đủ. Một thẻ hiển thị có thể dùng tên đã chuẩn hóa trong khi input vẫn giữ bản gốc dùng cho audit hoặc xử lý khác.

### 4.3. Tính giá trị tồn kho cần kiểm tra tràn

Nếu `stock` rất lớn và `unitPriceCents` cũng lớn, phép nhân có thể vượt miền `long`. `Math.multiplyExact` ném `ArithmeticException` thay vì im lặng quay vòng.

```java
long amount = Math.multiplyExact(
        (long) product.stock(), product.unitPriceCents()
);
```

**Chính sách của bài:** lỗi tràn trên một sản phẩm **được giữ** phải được báo. Không được đổi thành phép nhân thường rồi tuyên bố hai cách tương đương.

### 4.4. Vì sao cần lọc trước khi map?

Giả sử một sản phẩm `inactive` có `stock` và `unitPriceCents` đủ lớn để nhân tràn.

```java
// Đúng: dòng inactive bị loại trước khi tính tồn kho quy tiền.
source.stream()
        .filter(p -> eligible(p, policy))
        .map(FunctionalFilterMapLab::toCard);
```

Nếu chuyển `map` lên trước rồi mới lọc trên `ProductCard`, ta có thể **tính phép nhân không cần thiết** và ném lỗi trên phần tử vốn phải bỏ. Hơn nữa, `ProductCard` không nhất thiết chứa các trường `active`, `stock` và `unitPriceCents` để kiểm tra lại chính sách.

**Checkpoint 3:** Nếu hai thẻ được chọn có cùng SKU, `map` có tự loại một thẻ không? **Không**. `map` giữ **số lượng và thứ tự phần tử** trong mô hình tuần tự, chỉ đổi giá trị tương ứng.

## 5. Bước 3 — Thay phần điều phối bằng một pipeline khai báo

Sau khi có hai hàm thuần:

```java
static boolean eligible(Product product, SelectionPolicy policy);
static ProductCard toCard(Product product);
```

ta mô tả công việc:

```java
List<ProductCard> cards = products.stream()
        .filter(product -> eligible(product, policy))
        .map(FunctionalFilterMapLab::toCard)
        .collect(java.util.stream.Collectors.toList());
```

`Stream.filter` nhận một `Predicate<Product>`; lambda:

```java
product -> eligible(product, policy)
```

biến hàm hai tham số `eligible` thành một predicate một tham số bằng cách **giữ cố định `policy`**.

`Stream.map` nhận một `Function<Product,ProductCard>`; method reference:

```java
FunctionalFilterMapLab::toCard
```

có cùng ý nghĩa với:

```java
product -> toCard(product)
```

trong ngữ cảnh này.

### 5.1. `filter` và `map` là thao tác trung gian

`filter` và `map` trong Stream là **intermediate operations**. Chúng mô tả pipeline nhưng không tự trả về một `List`. Terminal operation:

```java
.collect(java.util.stream.Collectors.toList())
```

tiêu thụ Stream để tạo danh sách kết quả. Java Stream có thể xử lý pipeline theo từng phần tử mà không dựng một List tạm sau `filter` rồi một List tạm khác sau `map`.

**Không nên suy ra** “Stream không cấp phát gì”: bản thân pipeline, collector và danh sách kết quả vẫn có thể cần cấp phát.

### 5.2. `Collectors.toList()` không cam kết danh sách bất biến

`Collectors.toList()` không bảo đảm loại List, khả năng sửa, tính thread-safe hay serialization của kết quả. Nếu API bài này muốn trả danh sách **không thể sửa qua tham chiếu được trả**, hãy bảo vệ kết quả:

```java
List<ProductCard> cards = products.stream()
        .filter(p -> eligible(p, policy))
        .map(FunctionalFilterMapLab::toCard)
        .collect(java.util.stream.Collectors.toList());

return java.util.Collections.unmodifiableList(
        new java.util.ArrayList<>(cards)
);
```

Với các `ProductCard` **bất biến**, một bản sao cấu trúc đủ để giữ một snapshot kết quả có thể đọc. Nếu phần tử kết quả vẫn mutable, unmodifiable container **không làm chúng bất biến sâu**.

### 5.3. Giữ nguyên encounter order

Nguồn `List` có encounter order xác định. Pipeline trên không dùng `sorted`, `unordered` hay `distinct` nên khi collect vào List, các thẻ vẫn có **thứ tự như những phần tử được giữ trong nguồn**.

Lưu ý **thứ tự kết quả** khác với **thứ tự thực thi callback** khi dùng parallel stream. Trong bài này ta dùng Stream **tuần tự** để làm chủ ngữ nghĩa trước.

### 5.4. Nếu chỉ cần đếm, không nên map rồi tạo List

```java
long eligibleCount = products.stream()
        .filter(p -> eligible(p, policy))
        .count();
```

Nếu mục tiêu chỉ là count, không cần ánh xạ thành `ProductCard` hay tạo danh sách. Việc chọn terminal operation phải theo **hợp đồng đầu ra**.

## 6. Bước 4 — Phân biệt phép tính thuần với ranh giới I/O

Một phiên bản cũ có thể vừa lọc/ánh xạ vừa gửi log hoặc gọi repository:

```java
// PHẢN VÍ DỤ: ví dụ về mã trộn hai trách nhiệm.
for (Product product : products) {
    if (product.isActive()) {
        auditGateway.record(product.sku());
        if (product.stock() >= policy.minStock()) {
            cards.add(toCard(product));
        }
    }
}
```

Đoạn này vừa khác chính sách lọc của bài vì thiếu ngưỡng giá, vừa gọi một gateway ngoài. Không nên “sửa” bằng cách đưa `auditGateway.record` vào `filter` hay `peek`:

```java
// PHẢN VÍ DỤ: I/O ẩn trong callback.
products.stream()
        .filter(p -> {
            auditGateway.record(p.sku());
            return eligible(p, policy);
        })
        .map(FunctionalFilterMapLab::toCard);
```

Pipeline có thể chưa chạy vì **chưa có terminal operation**, và Java không cam kết mọi intermediate callback luôn chạy với số lần/thứ tự phù hợp cho nghiệp vụ khi pipeline bị tối ưu hoặc short-circuit.

### 6.1. Một ranh giới đơn giản

```text
IMPERATIVE SHELL           FUNCTIONAL CORE          IMPERATIVE SHELL
đọc ProductSnapshot  -->  selectCards(input,policy) --> ghi/gửi cards
đọc policy snapshot        eligible, toCard          audit, HTTP, DB
```

Viết theo mã minh họa:

```java
List<Product> snapshot = productRepository.loadSnapshot();
SelectionPolicy policy = configReader.snapshotPolicy();

List<ProductCard> cards =
        FunctionalFilterMapLab.selectCards(snapshot, policy);

cardPublisher.publish(cards);
```

`productRepository`, `configReader` và `cardPublisher` là các port I/O **giả định**, không thuộc chương trình mẫu. Mục đích là cho thấy **đầu vào được đọc ở ranh giới**, core trả giá trị, và tác dụng phụ gửi dữ liệu xảy ra **sau quyết định**.

### 6.2. Snapshot có nghĩa gì?

Nếu repository trả một `List<Product>` có các Product bất biến nhưng **List bị sửa đồng thời**, pipeline vẫn có thể gặp lỗi hoặc đọc dữ liệu không nhất quán. Tầng I/O cần cung cấp **snapshot hoặc giao thức sở hữu/đồng bộ** thích hợp; chỉ thêm chữ “snapshot” vào tên phương thức không tạo ra tính nhất quán.

Nếu chính sách thay đổi giữa hai request, hai kết quả **có thể khác** dù cả hai lần gọi core đều pure trên bộ input của chính lần đó. Purity không có nghĩa “kết quả của mọi request phải giống nhau”.

### 6.3. Logger thông thường và audit nghiệp vụ

Log phục vụ quan sát có thể được thiết kế ở biên hoặc qua instrumentation riêng, nhưng **audit cần đúng một lần**, email, thanh toán hay ghi database là **hành vi nghiệp vụ** phải có hợp đồng rõ về retry, lỗi và thứ tự. Đừng dùng `peek` hay side effect trong `map` như một cơ chế exactly-once.

**Checkpoint 4:** Bài test cho `eligible` có cần một HTTP server thật không? **Không**. Bài test cho adapter `productRepository.loadSnapshot()` có thể cần integration test riêng, nhưng không thuộc pure core.

## 7. Bước 5 — Giữ input và output ổn định

Một danh sách bất biến ở **cấp container** có thể được biểu diễn trong Java 8 bằng:

```java
List<Product> sourceSnapshot =
        java.util.Collections.unmodifiableList(
                new java.util.ArrayList<>(products)
        );
```

Nhưng đây là **shallow copy**. Để kết quả lặp lại được, các phần tử `Product` cũng phải bất biến theo những trường mà `eligible` và `toCard` sử dụng.

### 7.1. Chỉ dùng `final` trên List chưa đủ

```java
final List<Product> products =
        new java.util.ArrayList<>();

products.add(product); // Hợp lệ; final chỉ khóa biến tham chiếu.
```

Nếu một worker khác sửa `products` trong lúc Stream duyệt, việc map/filter không tự bảo đảm snapshot. Trong chương trình mẫu, `Product` dùng trường `private final` cùng các kiểu bất biến và được kiểm tra khi tạo.

### 7.2. Kết quả mới và không lộ bộ tích lũy

Một hàm thuần có thể **dùng mutation cục bộ**:

```java
static List<ProductCard> withLoop(
        List<Product> products, SelectionPolicy policy
) {
    List<ProductCard> out = new ArrayList<>();
    for (Product product : products) {
        if (eligible(product, policy)) {
            out.add(toCard(product));
        }
    }
    return java.util.Collections.unmodifiableList(out);
}
```

Biến `out` được tạo mới mỗi lần gọi, không truyền ra ngoài trước khi xong, và chỉ có thể đọc qua kết quả không sửa được. Với các đối tượng đầu vào bất biến/ổn định, vòng lặp này **có hành vi quan sát của hàm thuần khiết**.

Điều đó giải thích vì sao **mục tiêu không phải cấm `for` hoặc mọi local mutation**, mà là kiểm soát **tác dụng phụ bên ngoài, aliasing và dữ liệu vào**.

### 7.3. Nếu output cần mutable theo hợp đồng?

Một hàm vẫn có thể tạo một **danh sách mới** rồi giao quyền sở hữu cho caller. Nhưng khi caller thay đổi danh sách đó, giá trị kết quả **không còn là snapshot bất biến** để cache/chia sẻ tùy ý. Hãy quyết định rõ hợp đồng trả kết quả là:

- Một **snapshot không thể sửa**.
- Một **builder mutable thuộc về caller**.
- Một **Stream chỉ tiêu thụ một lần**.

Không nên tự tuyên bố `Collectors.toList()` trả immutable hoặc việc trả mutable List luôn vi phạm purity mà không phân tích **phạm vi sở hữu và hành vi quan sát**.

## 8. Bước 6 — Lập bộ kiểm thử trước khi đổi implementation

Trước khi viết Stream pipeline, ta cần một bộ kết quả mong đợi **độc lập** để tránh hai implementation cùng mắc một lỗi.

### 8.1. Ma trận kiểm thử tối thiểu

| Trường hợp | Input quan trọng | Kỳ vọng |
|---|---|---|
| Nguồn rỗng | `[]` | `[]` |
| Không có sản phẩm hợp lệ | Toàn inactive hoặc stock = 0 | `[]` |
| Đúng ngưỡng | Stock = min, price = min | Giữ |
| Dưới ngưỡng | Stock = min − 1 hoặc price = min − 1 | Bỏ |
| Active = false | Stock và price rất cao | Bỏ |
| Tên có khoảng trắng | `"  Sổ tay  "` | `"Sổ tay"` |
| Hai phần tử hợp lệ | P-01 trước P-04 | Giữ đúng thứ tự |
| SKU trùng | Hai dòng hợp lệ cùng SKU | Hai thẻ vẫn được giữ |
| Tích tràn trên dòng được chọn | Stock × price vượt long | Ném `ArithmeticException` |
| Tích tràn trên dòng bị loại | `active=false`, số rất lớn | Không cần tính mapper, không ném tràn |
| Lặp lại cùng input | Dữ liệu snapshot không đổi | Danh sách bằng nhau về giá trị |
| Sửa nguồn sau khi xử lý | Caller `clear()` nguồn mutable | Kết quả đã trả không tự mất thẻ |

### 8.2. So sánh giá trị thay vì tham chiếu

Hai lần gọi tạo **hai List mới** và có thể tạo những `ProductCard` mới. Do đó:

```java
List<ProductCard> a = selectCards(products, policy);
List<ProductCard> b = selectCards(products, policy);

// Đúng: so sánh giá trị của các thẻ và thứ tự.
if (!a.equals(b)) {
    throw new AssertionError("Results must match");
}

// Không yêu cầu a == b (cùng object reference).
```

`ProductCard` trong ví dụ hoàn chỉnh định nghĩa `equals` và `hashCode` theo các trường giá trị để `List.equals` có ý nghĩa đúng.

### 8.3. Vì sao test chỉ chạy song song/tuần tự một lần không đủ?

Nếu lọc/ánh xạ có side effect, một lần chạy tình cờ đúng không chứng minh kết quả ổn định. Cần kiểm tra **quy luật**: đúng ranh giới, giữ thứ tự, không sửa input, không ghi global, không phụ thuộc đồng hồ và xử lý ngoại lệ thống nhất.

**Checkpoint 5:** Bạn có thể viết expected list bằng tay mà không gọi `eligible` hoặc `toCard` để tính expected không? **Có**, và nên làm vậy cho ít nhất một tập mẫu chuẩn, để test thực sự độc lập với implementation đang kiểm tra.

## 9. Bước 7 — Tổ chức hàm thuần theo chữ ký rõ ràng

Một thiết kế dễ kiểm thử không nhất thiết tạo một interface cho mỗi thao tác nhỏ. Các chữ ký dưới đây đã cho biết luồng dữ liệu:

```java
static boolean eligible(Product product, SelectionPolicy policy);

static ProductCard toCard(Product product);

static List<ProductCard> selectCards(
        List<Product> products,
        SelectionPolicy policy
);
```

### 9.1. Hợp đồng của từng hàm

| Hàm | Đầu vào | Đầu ra | Tác dụng phụ ngoài |
|---|---|---|---|
| `eligible` | Một sản phẩm và chính sách bất biến | boolean | Không |
| `toCard` | Một sản phẩm bất biến | Thẻ mới bất biến | Không |
| `selectCards` | Nguồn ổn định và chính sách bất biến | List thẻ mới, không sửa qua API trả về | Không |
| `readProducts` (shell) | Port repository | Snapshot hoặc lỗi I/O | Có đọc I/O |
| `publishCards` (shell) | List thẻ đã tạo | Trạng thái ghi hoặc lỗi | Có ghi I/O |

Nếu cần ghi audit hoặc cập nhật thông tin tồn kho, đó là một **hành động khác** ở shell. Không dùng setter trong `toCard` để “tiện thể” trừ hàng sau khi xuất thẻ.

### 9.2. Predicate có thể được truyền như giá trị

`filter` nhận `Predicate<Product>` — một **hàm bậc cao**:

```java
java.util.function.Predicate<Product> selected =
        product -> eligible(product, policy);

List<ProductCard> cards = products.stream()
        .filter(selected)
        .map(FunctionalFilterMapLab::toCard)
        .collect(java.util.stream.Collectors.toList());
```

`policy` được capture bởi lambda. Trong Java, biến cục bộ được capture phải **final hoặc effectively final**. Điều đó **không có nghĩa** mọi đối tượng được capture đều bất biến; trong bài này `SelectionPolicy` là value object bất biến nên predicate không nhìn thấy cấu hình bị đổi trong lúc chạy.

### 9.3. Có nên tạo `Predicate<Product>` bằng method reference trực tiếp?

`eligible` cần **hai tham số**, còn `filter` muốn một tham số. Có thể dùng:

```java
product -> eligible(product, policy)
```

để cố định chính sách. Đây là một dạng **partial application theo thực hành**: khóa một đối số, nhận hàm mới nhận đối số còn lại. Java 8 không có syntax currying bắt buộc; lambda là đủ.

### 9.4. Hàm nhỏ có tên dễ thay đổi hơn lambda quá dài

Không nên biến toàn bộ nghiệp vụ thành:

```java
// Phản ví dụ về khả năng bảo trì: logic sẽ khó đọc
// khi mọi điều kiện/map được nhét vào một biểu thức lớn.
products.stream()
        .filter(p -> p.isActive() && p.stock() >= 2
                && p.unitPriceCents() >= 1000)
        .map(p -> new ProductCard(
                p.sku(), p.name().trim(),
                Math.multiplyExact(
                        (long) p.stock(), p.unitPriceCents()
                )));
```

Ngay cả khi đoạn rút gọn đang đúng với một cấu hình, nó **hard-code ngưỡng** và chưa có terminal operation. Các hàm `eligible`, `toCard` với tên và đầu vào rõ giúp kiểm thử/đổi chính sách độc lập hơn.

## 10. Chương trình Java 8 hoàn chỉnh

Tạo một tệp duy nhất **`FunctionalFilterMapLab.java`** và đặt toàn bộ đoạn sau vào tệp. Mã có **ba lớp kết quả**: vòng lặp gốc đã tổ chức thành hàm, pipeline thuần với `Stream`, và danh sách expected do test tạo độc lập. Chương trình cố ý không dùng thư viện JUnit để có thể chạy bằng Java 8 chuẩn.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

public final class FunctionalFilterMapLab {
    private FunctionalFilterMapLab() {}

    // Value object: không có setter hoặc collection mutable bên trong.
    static final class Product {
        private final String sku;
        private final String name;
        private final boolean active;
        private final int stock;
        private final long unitPriceCents;

        Product(
                String sku,
                String name,
                boolean active,
                int stock,
                long unitPriceCents
        ) {
            this.sku = Objects.requireNonNull(sku, "sku");
            this.name = Objects.requireNonNull(name, "name");
            if (sku.trim().isEmpty() || name.trim().isEmpty()
                    || stock < 0 || unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid product"
                );
            }
            this.active = active;
            this.stock = stock;
            this.unitPriceCents = unitPriceCents;
        }

        String sku() { return sku; }
        String name() { return name; }
        boolean isActive() { return active; }
        int stock() { return stock; }
        long unitPriceCents() { return unitPriceCents; }
    }

    static final class SelectionPolicy {
        private final int minStock;
        private final long minPriceCents;

        SelectionPolicy(int minStock, long minPriceCents) {
            if (minStock <= 0 || minPriceCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid policy"
                );
            }
            this.minStock = minStock;
            this.minPriceCents = minPriceCents;
        }

        int minStock() { return minStock; }
        long minPriceCents() { return minPriceCents; }
    }

    static final class ProductCard {
        private final String sku;
        private final String title;
        private final long stockValueCents;

        ProductCard(
                String sku, String title, long stockValueCents
        ) {
            this.sku = Objects.requireNonNull(sku, "sku");
            this.title = Objects.requireNonNull(title, "title");
            if (stockValueCents < 0L) {
                throw new IllegalArgumentException(
                        "Negative stock value"
                );
            }
            this.stockValueCents = stockValueCents;
        }

        String sku() { return sku; }
        String title() { return title; }
        long stockValueCents() { return stockValueCents; }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof ProductCard)) return false;
            ProductCard other = (ProductCard) obj;
            return sku.equals(other.sku)
                    && title.equals(other.title)
                    && stockValueCents == other.stockValueCents;
        }

        @Override
        public int hashCode() {
            return Objects.hash(sku, title, stockValueCents);
        }

        @Override
        public String toString() {
            return "ProductCard(" + sku
                    + ", " + title
                    + ", " + stockValueCents + ")";
        }
    }

    // Hàm thuần: chỉ sử dụng Product và Policy đã truyền vào.
    static boolean eligible(
            Product product, SelectionPolicy policy
    ) {
        Objects.requireNonNull(product, "product");
        Objects.requireNonNull(policy, "policy");
        return product.isActive()
                && product.stock() >= policy.minStock()
                && product.unitPriceCents() >= policy.minPriceCents();
    }

    // Hàm thuần: ánh xạ thành một value object mới.
    static ProductCard toCard(Product product) {
        Objects.requireNonNull(product, "product");
        String title = product.name().trim();
        long stockValueCents = Math.multiplyExact(
                (long) product.stock(),
                product.unitPriceCents()
        );
        return new ProductCard(
                product.sku(), title, stockValueCents
        );
    }

    // Giữ cách dùng vòng lặp, nhưng đã tách predicate/mapper.
    static List<ProductCard> selectWithLoop(
            List<Product> products, SelectionPolicy policy
    ) {
        Objects.requireNonNull(products, "products");
        Objects.requireNonNull(policy, "policy");

        List<ProductCard> output = new ArrayList<>();
        for (Product product : products) {
            if (eligible(product, policy)) {
                output.add(toCard(product));
            }
        }
        return Collections.unmodifiableList(output);
    }

    // Pipeline thuần ở cấp tính toán khi input ổn định.
    static List<ProductCard> selectCards(
            List<Product> products, SelectionPolicy policy
    ) {
        Objects.requireNonNull(products, "products");
        Objects.requireNonNull(policy, "policy");

        List<ProductCard> result = products.stream()
                .filter(product -> eligible(product, policy))
                .map(FunctionalFilterMapLab::toCard)
                .collect(Collectors.toList());

        // Copy bảo vệ, trả snapshot không sửa qua tham chiếu này.
        return Collections.unmodifiableList(
                new ArrayList<>(result)
        );
    }

    static void assertEquals(
            Object expected, Object actual, String label
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                    label + ": expected " + expected
                            + " but got " + actual
            );
        }
    }

    static void assertTrue(boolean value, String label) {
        if (!value) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        SelectionPolicy policy = new SelectionPolicy(
                2, 1_000L
        );

        List<Product> products = Arrays.asList(
                new Product(
                        "P-01", "  Sổ tay  ", true, 4, 1_200L),
                new Product(
                        "P-02", "Bút chì", true, 0, 200L),
                new Product(
                        "P-03", "Bình nước", false, 8, 3_500L),
                new Product(
                        "P-04", "  Túi vải", true, 3, 6_500L),
                new Product(
                        "P-05", "Sticker", true, 2, 400L)
        );

        // Expected được viết bằng tay, không tính từ hàm đang test.
        List<ProductCard> expected = Arrays.asList(
                new ProductCard("P-01", "Sổ tay", 4_800L),
                new ProductCard("P-04", "Túi vải", 19_500L)
        );

        List<ProductCard> byLoop = selectWithLoop(
                products, policy
        );
        List<ProductCard> byStream = selectCards(
                products, policy
        );
        assertEquals(expected, byLoop, "Loop result");
        assertEquals(expected, byStream, "Stream result");
        assertEquals(byLoop, byStream, "Equivalence");

        // Bằng đúng ngưỡng phải được giữ.
        Product atBoundary = new Product(
                "P-B", " Ngưỡng ", true, 2, 1_000L
        );
        assertTrue(eligible(atBoundary, policy),
                "Boundary must pass");
        assertEquals(
                new ProductCard("P-B", "Ngưỡng", 2_000L),
                toCard(atBoundary),
                "Boundary mapping"
        );

        // Nguồn rỗng và nguồn bị lọc hết.
        assertEquals(
                Collections.emptyList(),
                selectCards(Collections.<Product>emptyList(), policy),
                "Empty source"
        );
        assertEquals(
                Collections.emptyList(),
                selectCards(Arrays.asList(
                        new Product(
                                "P-O", "Hết hàng", true, 0, 2_000L
                        )
                ), policy),
                "No eligible item"
        );

        // Lọc phải diễn ra trước phép nhân có thể bị tràn.
        Product ineligibleOverflow = new Product(
                "P-S", "Đã ngừng bán", false,
                Integer.MAX_VALUE, Long.MAX_VALUE
        );
        assertEquals(
                Collections.emptyList(),
                selectCards(Arrays.asList(
                        ineligibleOverflow
                ), policy),
                "Skip before mapping"
        );

        Product eligibleOverflow = new Product(
                "P-E", "Cần báo tràn", true,
                2, Long.MAX_VALUE
        );
        boolean overflowThrown = false;
        try {
            selectCards(
                    Arrays.asList(eligibleOverflow), policy
            );
        } catch (ArithmeticException expectedOverflow) {
            overflowThrown = true;
        }
        assertTrue(overflowThrown,
                "Selected overflow must be reported");

        // Trùng SKU không bị tự loại.
        Product duplicateSku = new Product(
                "P-01", "Phiên bản khác", true, 2, 1_500L
        );
        List<ProductCard> duplicates = selectCards(
                Arrays.asList(products.get(0), duplicateSku),
                policy
        );
        assertTrue(duplicates.size() == 2,
                "Do not deduplicate by SKU");

        // Gọi lại trên cùng giá trị đầu vào phải cho cùng kết quả.
        assertEquals(
                byStream,
                selectCards(products, policy),
                "Repeatability"
        );

        // Thay đổi cấu trúc nguồn SAU khi tính không đổi output cũ.
        List<Product> editableSource = new ArrayList<>(products);
        List<ProductCard> priorResult = selectCards(
                editableSource, policy
        );
        editableSource.clear();
        assertEquals(expected, priorResult, "Result snapshot");

        // API kết quả không cho caller tự thêm thẻ.
        boolean unmodifiable = false;
        try {
            priorResult.add(
                    new ProductCard("NEW", "New", 0L)
            );
        } catch (UnsupportedOperationException ok) {
            unmodifiable = true;
        }
        assertTrue(unmodifiable, "Result must be unmodifiable");

        System.out.println(
                "PASS: pure filter/map lab; cards=" + byStream
        );
    }
}
```

### 10.1. Cách chạy

Nếu Java Development Kit đã được cài và lệnh `javac`/`java` khả dụng:

```bash
javac -encoding UTF-8 FunctionalFilterMapLab.java
java FunctionalFilterMapLab
```

Tùy nền tảng dòng lệnh, đầu ra thành công có dạng:

```text
PASS: pure filter/map lab; cards=[ProductCard(P-01, Sổ tay, 4800), ProductCard(P-04, Túi vải, 19500)]
```

Chương trình **không cần kết nối database, truy cập mạng hoặc chờ thời gian thực**. Dòng in trong `main` là thông báo kiểm tra ở **biên chạy thử**, không nằm trong `eligible`, `toCard` hoặc `selectCards`.

### 10.2. Tại sao chương trình sử dụng các trường `private final`?

`Product`, `SelectionPolicy` và `ProductCard` chứa các kiểu bất biến như `String` cùng primitive, không có setter, và đều được validate khi tạo. Giá trị đầu vào không đổi sau khi xây dựng giúp các helper trở thành phép tính trên **value object**.

Nếu thêm một trường `List<MutableAttribute>`, `final` chỉ làm tham chiếu cố định, không làm các attribute bất biến; khi ấy phải xem lại defensive copy/snapshot sâu phù hợp.

### 10.3. `ProductCard.equals` có ý nghĩa gì?

Hai lần gọi `toCard` tạo **hai đối tượng khác nhau** nhưng cùng `sku/title/stockValueCents`. `equals` so sánh **giá trị**, còn `==` so sánh identity tham chiếu. Kiểm thử tương đương nên quan tâm **giá trị và thứ tự** của output, không yêu cầu cùng object instance.

### 10.4. Vì sao `selectWithLoop` cũng được coi là thuần trong phạm vi bài?

Nó sửa danh sách `output` do chính lời gọi tạo, không sửa `products` và không xuất danh sách khi chưa hoàn thành. Với đầu vào ổn định, caller không thể quan sát các bước mutation trung gian. Tính thuần khiết **không đồng nhất với việc cấm mọi biến cục bộ mutable**.

### 10.5. Vì sao việc dùng `Collections.unmodifiableList` không đủ cho mọi trường hợp?

Nó chỉ ngăn sửa **qua wrapper trả về**. Trong chương trình này, danh sách bên dưới là một bản sao mới không có reference mutable bị rò, và `ProductCard` cũng bất biến; vì vậy kết quả ổn định theo các trường quan tâm. Không nên suy rộng rằng wrapper ấy luôn bảo đảm **deep immutability** với mọi loại phần tử.

### 10.6. Vì sao không dùng `List.of` hay `Stream.toList`?

`List.of` được thêm ở Java 9 và `Stream.toList` xuất hiện ở Java 16. Bài này chọn Java 8 để người học có thể chạy trên môi trường phổ biến với `Collectors.toList` và `Collections.unmodifiableList`. Các API ở phiên bản mới có **hợp đồng null/mutability riêng**, không phải luôn thay thế không cần suy nghĩ.

### 10.7. Lưu ý phạm vi biên dịch

Chương trình trên là **một lớp công khai** chứa tất cả kiểu phụ trợ, nên không cần tạo thêm file Java. Các snippet ở những phần khác dùng các biến `products` và `policy` theo ngữ cảnh; **không ghép chúng liên tiếp thành một file ngoài chương trình hoàn chỉnh** nếu có các biến/kiểu được minh họa lại.

## 11. Bước 8 — Kiểm chứng tính tương đương theo nghĩa nghiệp vụ

Ta so sánh hai cách tính:

```text
Phương án A: vòng lặp + continue + add
Phương án B: stream + filter + map + collect

Input chung:
  List<Product> ổn định
  SelectionPolicy bất biến

Kết quả cần so sánh:
  danh sách ProductCard theo cùng thứ tự và giá trị
  nguồn không bị thay đổi
  cùng quy tắc loại phần tử, boundary và overflow
```

### 11.1. Đặc tả bằng toán học

Với dãy `D=[p_1,\ldots,p_n]`, điều kiện `q(p,policy)` và mapper `f(p)`:

\[
\operatorname{selectCards}(D,policy)=
\operatorname{map}\bigl(
  f,\operatorname{filter}(p\mapsto q(p,policy),D)
\bigr).
\]

Ở đây `map` và `filter` bảo toàn **thứ tự tương đối** của những phần tử được giữ; `filter` có thể giảm số lượng phần tử, còn `map` tạo một kết quả cho mỗi phần tử vượt điều kiện.

### 11.2. Chứng minh ngắn bằng quy nạp trên danh sách

Gọi `L(D)` là đầu ra của vòng lặp, `F(D)` là đầu ra của pipeline.

**Cơ sở:** `D=[]`. Cả hai trả `[]`.

**Bước quy nạp:** Giả sử `L(D)=F(D)`. Với phần tử cuối `p`:

- Nếu `eligible(p,policy)=false`, cả hai **bỏ `p`**, nên đầu ra không đổi.
- Nếu `eligible(p,policy)=true`, cả hai **nối `toCard(p)` vào cuối** kết quả của `D`.

Vì hai nhánh đều cho cùng dãy đầu ra, `L(D++[p])=F(D++[p])`. Theo quy nạp, hai cách tương đương cho mọi dãy hữu hạn trên **miền input được quy định**.

### 11.3. Giả thiết của chứng minh cần được công bố

- Predicate và mapper là **hàm thuần** trên Product/Policy bất biến.
- Dãy nguồn không bị sửa trong thời gian thực thi.
- Không có lỗi I/O hoặc trạng thái ngoài làm thay đổi phép tính.
- Các phép số học/ngoại lệ theo **cùng chính sách**, và mapper chỉ chạy với phần tử được giữ.
- Đầu ra được so sánh theo **giá trị và thứ tự**, không phải cùng identity object.

Nếu một mapper ghi log hoặc gọi random, chứng minh về **giá trị dãy** không đủ để khẳng định toàn bộ hành vi bên ngoài tương đương.

### 11.4. Tính đúng của tuần tự khác tính đúng của song song

Chứng minh trên giả định **duyệt và ghép theo thứ tự**. Với `parallelStream`, mặc dù API có hợp đồng về encounter order cho nhiều thao tác, thời điểm thực thi callback khác nhau và phép thu gom phải đáp ứng luật collector. Một phép tổng hợp như `reduce` còn cần **associativity, identity và combiner compatibility**.

Vì vậy hãy **refactor đúng tuần tự trước**, rồi đánh giá riêng tính đúng và hiệu năng nếu thật sự cần song song.

## 12. Những biến đổi tưởng tương đương nhưng thực ra sai

Sau khi quen với `filter` và `map`, người học dễ nghĩ có thể đảo, gộp hoặc xóa bất kỳ bước nào chỉ để pipeline ngắn hơn. **Không phải mọi phép biến đổi đều giao hoán**, và một số bước còn quyết định xem mapper có ném lỗi hay không.

### 12.1. Không tự đảo thứ tự `filter` và `map`

Với một dãy số đơn giản:

```java
List<Integer> numbers = Arrays.asList(-3, 1, 4);

List<Integer> first = numbers.stream()
        .filter(x -> x > 0)
        .map(Math::abs)
        .collect(java.util.stream.Collectors.toList());
// [1, 4]

List<Integer> second = numbers.stream()
        .map(Math::abs)
        .filter(x -> x > 0)
        .collect(java.util.stream.Collectors.toList());
// [3, 1, 4]
```

Trong phiên bản đầu, lọc các số dương **trước** khi lấy trị tuyệt đối. Trong phiên bản sau, các số âm đã thành số dương **trước** khi lọc. Kết quả khác nhau.

Với bài sản phẩm, `toCard` không chứa trường `active` hoặc `stock` để kiểm tra đủ điều kiện, nên không thể đơn giản đổi chỗ hai bước mà giữ nguyên hợp đồng.

### 12.2. Không gộp filter với map bằng cách trả `null`

```java
List<ProductCard> wrong = products.stream()
        .map(p -> eligible(p, policy) ? toCard(p) : null)
        .collect(java.util.stream.Collectors.toList());
```

Kết quả có thể chứa **`null`** ở các vị trí sản phẩm không hợp lệ, trong khi hợp đồng yêu cầu **bỏ** các vị trí ấy. `Stream.map` không mặc định bỏ null. Thêm `filter(Objects::nonNull)` về sau có thể làm được nhưng ở đây chỉ khiến ý định và chính sách dữ liệu rối hơn so với `filter → map`.

### 12.3. Đừng dựa vào `peek` để làm ánh xạ

```java
// PHẢN VÍ DỤ: sửa đối tượng nguồn trong peek.
products.stream()
        .peek(p -> p.setName(p.name().trim()))
        .filter(p -> eligible(p, policy))
        .collect(java.util.stream.Collectors.toList());
```

`peek` được thiết kế chủ yếu cho mục đích quan sát/debug pipeline; callback này làm **mutation**. Trong chương trình hoàn chỉnh, `Product` không có setter nên lỗi sẽ lộ ngay ở mức API.

Khi cần đổi giá trị, dùng `map` tạo **đối tượng mới**. Khi cần tác dụng phụ nghiệp vụ, điều phối nó **ngoài lõi tính toán** và quản lý lỗi/số lần gửi riêng.

### 12.4. Không dùng `forEach` để lén ghi một danh sách bên ngoài

```java
List<ProductCard> output = new ArrayList<>();

products.stream()
        .filter(p -> eligible(p, policy))
        .map(FunctionalFilterMapLab::toCard)
        .forEach(output::add);
```

Đoạn trên có thể hoạt động khi Stream tuần tự, nhưng:

- Kết quả nằm trong một danh sách mutable **được callback sửa qua tham chiếu ngoài**.
- Nếu đổi sang `parallelStream()`, `ArrayList` không an toàn khi nhiều worker gọi `add`.
- `forEach` không phải terminal operation để bảo toàn **encounter order** trong parallel stream.

Với yêu cầu **tạo danh sách**, `collect(Collectors.toList())` diễn đạt rõ ý định hơn. Nếu cần thứ tự side effect trong ordered stream, `forEachOrdered` có hợp đồng khác, nhưng điều đó **không biến I/O trong callback thành pure**.

### 12.5. Không tự thêm `distinct` hay `sorted`

```java
// Đã đổi hợp đồng nếu nghiệp vụ muốn giữ SKU trùng và thứ tự nguồn.
products.stream()
        .distinct()
        .sorted(someComparator);
```

`distinct` còn phụ thuộc `equals`/`hashCode` của phần tử; `sorted` thay đổi thứ tự và có thể cần buffer. Một refactor tương đương **không nên thêm bước làm thay đổi cardinality hoặc encounter order** nếu chưa có yêu cầu.

### 12.6. Không đưa `limit` tùy ý lên trước filter

```java
products.stream()
        .filter(p -> eligible(p, policy))
        .limit(2)
```

nghĩa là “lấy **hai sản phẩm đủ điều kiện đầu tiên**”. Còn:

```java
products.stream()
        .limit(2)
        .filter(p -> eligible(p, policy))
```

nghĩa là “chỉ xem **hai sản phẩm đầu nguồn**, trong đó giữ những dòng hợp lệ”. Nếu hai dòng đầu không đủ điều kiện, kết quả sẽ khác hoàn toàn. Tối ưu không được tự biến đổi ý nghĩa vị trí.

## 13. Điều kiện thiếu dữ liệu: chọn chính sách trước khi lọc

Trong nhiều ứng dụng thật, dữ liệu đầu vào không đẹp như ví dụ:

- `Product` có thể bằng `null`.
- Tên rỗng hoặc chỉ chứa khoảng trắng.
- `stock` âm do dữ liệu nhập lỗi.
- `unitPriceCents` chưa có giá.
- Quy tắc lọc thay đổi theo tenant hoặc loại khách hàng.

Không nên **dùng filter để âm thầm xóa dữ liệu lỗi** nếu hợp đồng yêu cầu báo lỗi. Có ít nhất ba chính sách khác nhau:

### 13.1. Chính sách A — Từ chối dữ liệu không hợp lệ

Đây là chính sách của `FunctionalFilterMapLab`:

```java
new Product(
        "P-X", "", true, 1, 1_000L
);
// IllegalArgumentException: tên rỗng.
```

Constructor kiểm tra dữ liệu, giúp cả `eligible` và `toCard` chỉ cần xử lý **Product hợp lệ**. Một `null` trong nguồn vẫn là lỗi đầu vào và không được biến thành “không đủ điều kiện” theo mặc định.

### 13.2. Chính sách B — Báo lỗi theo từng phần tử

Với dữ liệu CSV hoặc API có lỗi ở từng dòng nhưng ta muốn xử lý phần còn lại, nên mô hình hóa:

```text
RawProduct
   |
   v
validate(raw)
   |
   +--- Valid(Product) -> filter -> map
   |
   +--- Invalid(ErrorDetail) -> danh sách lỗi riêng
```

Một kiểu miền `Result<Product, ValidationError>` có thể phù hợp. `Result` **không phải type chuẩn Java 8**; ứng dụng cần tự định nghĩa hoặc dùng thư viện có hợp đồng tương ứng.

Ưu điểm là người gọi biết **dữ liệu nào bị từ chối và vì sao**, không chỉ nhận một danh sách kết quả ngắn hơn mong đợi.

### 13.3. Chính sách C — Bỏ thiếu dữ liệu có chủ đích

Nếu hợp đồng thực sự cho phép bỏ dòng null:

```java
List<ProductCard> cards = products.stream()
        .filter(java.util.Objects::nonNull)
        .filter(p -> eligible(p, policy))
        .map(FunctionalFilterMapLab::toCard)
        .collect(java.util.stream.Collectors.toList());
```

Điều này **đổi hợp đồng** của chương trình đầy đủ (từ báo lỗi khi có null sang bỏ qua), nên chỉ làm khi sản phẩm/đề bài yêu cầu.

### 13.4. `Optional` và một phép ánh xạ có thể thiếu giá trị

Nếu mỗi input có thể tạo **0 hoặc 1** thẻ theo một quy tắc chủ động:

```java
static java.util.Optional<ProductCard> maybeCard(
        Product product, SelectionPolicy policy
) {
    return eligible(product, policy)
            ? java.util.Optional.of(toCard(product))
            : java.util.Optional.empty();
}
```

Đây là một cách diễn đạt khác hợp lệ: output có **ngữ cảnh “có hoặc không”**. Nhưng nếu ta đã có điều kiện `eligible` và API Stream, `filter → map` thường sáng sủa hơn.

Trong Java 8, để chuyển `Stream<Optional<ProductCard>>` thành `Stream<ProductCard>` có thể dùng:

```java
List<ProductCard> cards = products.stream()
        .map(p -> maybeCard(p, policy))
        .filter(java.util.Optional::isPresent)
        .map(java.util.Optional::get)
        .collect(java.util.stream.Collectors.toList());
```

Ví dụ này an toàn vì đã lọc `isPresent` trước `get`; nó **không cần thiết phải phức tạp** cho bài toán hiện tại. Java 9 bổ sung `Optional.stream()`, nhưng đó không phải API Java 8.

## 14. Hợp thành predicate mà vẫn giữ tính thuần khiết

Một predicate phức tạp có thể được chia nhỏ thành những hàm đơn giản:

```java
static boolean isActive(Product p) {
    return p.isActive();
}

static boolean hasEnoughStock(
        Product p, SelectionPolicy policy
) {
    return p.stock() >= policy.minStock();
}

static boolean meetsPriceFloor(
        Product p, SelectionPolicy policy
) {
    return p.unitPriceCents() >= policy.minPriceCents();
}
```

Ghép bằng `Predicate.and`:

```java
java.util.function.Predicate<Product> active =
        FunctionalFilterMapLab::isActive;

java.util.function.Predicate<Product> enoughStock =
        p -> hasEnoughStock(p, policy);

java.util.function.Predicate<Product> expensiveEnough =
        p -> meetsPriceFloor(p, policy);

java.util.function.Predicate<Product> eligiblePredicate =
        active.and(enoughStock).and(expensiveEnough);
```

Cả ba hàm đều có thể thuần khiết khi input bất biến. `Predicate.and` sử dụng **đánh giá short-circuit**: nếu một điều kiện sai, các predicate phía sau không được gọi cho phần tử đó.

### 14.1. Khi nào nên tách như vậy?

Thích hợp khi các quy tắc:

- Có tên miền nghiệp vụ quan trọng.
- Được dùng lại trong nhiều luồng xử lý.
- Có kiểm thử độc lập ở các điểm ranh giới.
- Cần cấu hình một cách rõ ràng.

Nếu ba điều kiện chỉ dùng đúng một nơi và đều rất ngắn, một `eligible` duy nhất có thể **dễ đọc hơn** ba phương thức nhỏ. Không nên biến mỗi phép so sánh thành một abstraction chỉ để “trông giống FP”.

### 14.2. `or` và `negate` phải phản ánh đúng nghiệp vụ

`Predicate.or` cho phép giữ sản phẩm thỏa **một trong hai** điều kiện; `negate` đảo kết quả predicate. Nếu mục đích là “active **và** đủ kho **và** đủ giá”, đổi sang `or` làm **thay đổi logic**.

Những phép ghép này hỗ trợ **hàm bậc cao và hợp thành**, nhưng người viết vẫn cần hiểu luật logic và các điều kiện kiểm tra null/ngoại lệ.

### 14.3. Gắn chính sách vào hàm là một sự phụ thuộc rõ ràng

```java
java.util.function.Predicate<Product> eligibleForPolicy(
        SelectionPolicy policy
) {
    return p -> eligible(p, policy);
}
```

Đây là đoạn chữ ký minh họa nằm trong một lớp. Lambda capture **reference tới policy**, nhưng vì `SelectionPolicy` bất biến nên cùng product/policy cho cùng kết quả. Nếu policy là đối tượng mutable được cập nhật runtime, việc capture tham chiếu **không tự tạo snapshot**.

## 15. Map fusion: kết hợp nhiều phép biến đổi mà không tạo danh sách tạm

Đôi khi thẻ còn cần mã hiển thị, slug hoặc nhãn được chuẩn hóa:

```java
static String trimTitle(String title) {
    return title.trim();
}

static String upperSku(String sku) {
    return sku.toUpperCase(java.util.Locale.ROOT);
}
```

Ta có thể chia mapper thành những phép biến đổi nhỏ hoặc giữ một `toCard` duy nhất. Ở mức toán học, nếu `f: A → B` và `g: B → C` là các hàm thuần, ta có:

\[
\operatorname{map}(g,\operatorname{map}(f,xs))
=\operatorname{map}(g\circ f,xs).
\]

Với Java:

```java
java.util.function.Function<String, String> trim =
        String::trim;
java.util.function.Function<String, Integer> length =
        String::length;

java.util.List<Integer> lengths =
        java.util.Arrays.asList(" Sổ tay ", "  Bút ").stream()
                .map(trim.andThen(length))
                .collect(java.util.stream.Collectors.toList());
// [6, 3] nếu String.length đếm số đơn vị UTF-16.
```

`String.length()` trong Java đếm **UTF-16 code units**, không phải “số ký tự hiển thị” theo mọi tiêu chuẩn Unicode; ở ví dụ này các chuỗi được chọn có ký tự tiếng Việt ở dạng code unit đơn phù hợp với kết quả bình thường. Nếu nghiệp vụ cần đếm **code point** hoặc grapheme, phải chọn API và định nghĩa khác.

### 15.1. Cẩn thận với thay đổi ngữ nghĩa ánh xạ

Với bài hiện tại, `sku` phải **giữ nguyên**, không được tự gọi `upperSku` chỉ vì đã viết helper. Thêm bước:

```java
product -> new ProductCard(
        upperSku(product.sku()),
        product.name().trim(),
        Math.multiplyExact(
                (long) product.stock(), product.unitPriceCents()
        )
)
```

**không còn tương đương** với `toCard` gốc trên mã SKU có chữ thường.

### 15.2. Stream lazy không có nghĩa zero allocation

Việc nối `filter` và `map` có thể tránh vật hóa hai danh sách trung gian, nhưng:

- Stream pipeline và lambda có overhead triển khai.
- `String.trim` có thể tạo chuỗi mới khi cần.
- Mỗi `ProductCard` kết quả là một đối tượng mới.
- Terminal `collect(toList())` phải tạo cấu trúc kết quả vì API yêu cầu List.

Nếu chỉ cần count hay tổng, một terminal reduction có thể tiết kiệm hơn việc xây thẻ rồi đếm. Nếu cần thẻ để hiển thị, các thẻ là **kết quả cần thiết**, không phải “allocation xấu”.

## 16. Thực hành thêm: chuyển vòng lặp tính tổng sau khi lọc

Cho cùng nguồn sản phẩm và chính sách, muốn tính **tổng giá trị tồn kho** của các sản phẩm đủ điều kiện. Một vòng lặp:

```java
long total = 0L;
for (Product product : products) {
    if (eligible(product, policy)) {
        long value = Math.multiplyExact(
                (long) product.stock(),
                product.unitPriceCents()
        );
        total = Math.addExact(total, value);
    }
}
```

Một pipeline không cần tạo `ProductCard`:

```java
long total = products.stream()
        .filter(p -> eligible(p, policy))
        .mapToLong(p -> Math.multiplyExact(
                (long) p.stock(), p.unitPriceCents()
        ))
        .reduce(0L, Math::addExact);
```

Đây là mở rộng từ **filter/map** sang **fold/reduce**. Nó minh họa cách hợp nhất nhiều phép biến đổi trong một luồng dữ liệu mà không dựng List trung gian.

### 16.1. Có thể dùng `sum()` không?

```java
long total = products.stream()
        .filter(p -> eligible(p, policy))
        .mapToLong(p -> Math.multiplyExact(
                (long) p.stock(), p.unitPriceCents()
        ))
        .sum();
```

`LongStream.sum()` dùng phép cộng kiểu `long`; khi tràn, nó **không báo lỗi như `Math.addExact`**. Nếu hợp đồng yêu cầu phát hiện tràn, phiên bản `sum()` **không tương đương** trên mọi đầu vào.

### 16.2. Giữ cùng phép lọc

Không được quên `active` chỉ vì mục tiêu cuối là tổng. Một bug phổ biến là viết mapper chính xác nhưng dùng predicate khác giữa **danh sách thẻ** và **báo cáo tổng**. Tách `eligible` giúp hai API có thể chia sẻ **cùng chính sách lựa chọn**.

### 16.3. Đếm và tổng trong một lượt

Nếu cần cả số thẻ và tổng giá trị tồn kho, có thể xây một **Summary** chứa `count` và `total`, sau đó gộp với collector phù hợp. Lúc ấy phải chứng minh accumulator/combiner đúng nếu muốn xử lý song song; không nên đưa một đối tượng mutable dùng chung làm `reduce` identity.

## 17. Tư duy kiểm thử bằng các tính chất bất biến

Ví dụ ở phần 10 dùng nhiều assertion cụ thể. Để phát hiện lỗi sâu hơn, có thể phát biểu **property** đúng cho toàn bộ miền đầu vào:

### 17.1. Tính chất giữ thứ tự

Nếu sản phẩm `A` đứng trước `B` trong input và **đều được giữ**, thì thẻ của `A` đứng trước thẻ của `B` trong output. Đây là điều kiện mạnh hơn “output chứa đủ SKU”.

### 17.2. Tính chất không sửa nguồn

Lưu một snapshot giá trị của các trường sản phẩm trước khi xử lý, sau đó kiểm tra chúng vẫn giống sau khi xử lý. Với value object bất biến theo thiết kế, property này gần như được bảo đảm bởi API, nhưng vẫn hữu ích khi refactor từ legacy mutable class.

### 17.3. Tính chất thêm phần tử không đủ điều kiện

Nếu thêm một sản phẩm `x` không đủ điều kiện vào input (không có hiệu ứng khác và vẫn giữ thứ tự các phần tử cũ), kết quả `selectCards` **không thay đổi**:

\[
\neg eligible(x,policy)
\Longrightarrow
\operatorname{selectCards}(D,policy)
=\operatorname{selectCards}(D++[x],policy).
\]

Trong ví dụ, chọn sản phẩm `inactive` với số lớn cũng giúp xác minh việc **lọc trước mapper**.

### 17.4. Tính chất đổi ngưỡng

Khi tăng `minPriceCents` và giữ nguyên mọi input khác, **tập vị trí được giữ** chỉ có thể giữ nguyên hoặc giảm; không thể xuất hiện một sản phẩm mới vốn bị loại bởi ngưỡng thấp hơn. Đây là một tính chất *monotonicity* của predicate theo **ngưỡng giá**.

Nếu kết quả được trả theo List, việc so sánh ở đây nên là “dãy mới là một **subsequence** của dãy cũ”, không chỉ so sánh số lượng.

### 17.5. Tính chất kết quả lặp lại

Với input bất biến và không ném lỗi:

```java
selectCards(products, policy).equals(
        selectCards(products, policy))
```

phải là `true` vì equality theo giá trị. Không cần danh sách/đối tượng thẻ ở hai lần gọi có cùng tham chiếu.

### 17.6. Property-based testing nên sinh dữ liệu thế nào?

Một bộ sinh dữ liệu test có thể tạo:

- `active` true/false.
- `stock` bằng 0, đúng min, lớn hơn min, gần `Integer.MAX_VALUE`.
- `unitPriceCents` bằng 0, đúng min, nhỏ hơn min một đơn vị, gần `Long.MAX_VALUE`.
- Tên có hoặc không có khoảng trắng đầu/cuối.
- Dãy rỗng, một phần tử, nhiều phần tử, SKU trùng.

Nếu sinh trường hợp có thể gây tràn, test nên **mong đợi ngoại lệ đúng hợp đồng** thay vì tùy tiện bỏ qua mẫu đó. Nếu chỉ kiểm tra tính tương đương về giá trị thành công, có thể giới hạn miền tổng/tích để không tràn nhưng phải **ghi rõ giới hạn**.

## 18. Khi nào Stream không phải lựa chọn tốt nhất?

Một vòng lặp có tên hàm `eligible` và `toCard` có thể đạt cùng độ trong sáng:

```java
for (Product product : products) {
    if (eligible(product, policy)) {
        output.add(toCard(product));
    }
}
```

Nó thích hợp khi:

- Nhóm phát triển dễ đọc vòng lặp hơn.
- Có nhu cầu **break/continue phức tạp** hoặc trạng thái điều khiển khó biểu diễn bằng pipeline đơn giản.
- Cần kiểm soát chặt một cơ chế tài nguyên/lỗi theo trình tự.
- Kết quả đo hiệu năng cho thấy overhead của Stream quan trọng với dữ liệu nhỏ, thao tác rất nhẹ.
- Thuật toán không còn là biến đổi phần tử độc lập mà cần **quan hệ giữa nhiều vị trí**.

Trong các trường hợp này, hãy **giữ pure helpers và value objects**, rồi chọn vòng lặp nếu nó rõ ràng hơn. **Functional Programming là cách tổ chức phụ thuộc và suy luận, không phải một cuộc thi xóa từ khóa `for`.**

### 18.1. Tối ưu có điều kiện

Với dữ liệu lớn, Stream pipeline stateless có thể tránh danh sách tạm; nhưng JVM có chi phí lambda, collector và cấp phát. Muốn biết cách nào nhanh hơn, phải benchmark với:

- Kích thước nguồn đại diện.
- Tỷ lệ sản phẩm được giữ.
- Độ nặng của mapper.
- Allocation, GC và latency.
- Cả vòng lặp và pipeline có **cùng hợp đồng**.

Nếu sử dụng benchmark JVM, công cụ như JMH hỗ trợ warm-up, iterations và nhiều lần đo. Không kết luận từ một lần đo bằng `System.nanoTime()` dưới một tải bất kỳ.

### 18.2. Đừng thay pure helper bằng shared mutable state để “nhanh hơn”

`static List<ProductCard> cache`, shared builder hoặc counter global có thể gây race, dữ liệu cũ và những phụ thuộc ẩn. Trước khi tối ưu, hãy chứng minh nơi nào thực sự tốn tài nguyên; không phá một hợp đồng rõ ràng chỉ vì giảm được vài ký tự.

## 19. Bài thực hành có hướng dẫn: tự triển khai từng chặng

Để thực sự nắm cách chuyển đổi, hãy làm lại bài trên **mà chưa nhìn toàn bộ `FunctionalFilterMapLab`**. Mỗi chặng có đầu vào, yêu cầu và checkpoint rõ ràng.

### 19.1. Chặng A — Viết đặc tả trước

**Đầu vào:** một danh sách `Product` và một `SelectionPolicy`.

**Nhiệm vụ:** viết ba câu đơn giản:

1. Khi nào sản phẩm được giữ?
2. Kết quả thẻ chứa những trường nào và tính như thế nào?
3. Những điều gì **không được thay đổi**?

**Điều kiện đạt:** đặc tả ghi đủ active, stock, price, trim, phép nhân kiểm tra tràn, giữ thứ tự, không sửa input, không loại trùng.

Một đặc tả thiếu câu “stock **bằng** ngưỡng được giữ” thường dẫn đến bug `>`/`>=`.

### 19.2. Chặng B — Viết vòng lặp tham chiếu

Từ đặc tả, viết:

```java
static List<ProductCard> baseline(
        List<Product> products, SelectionPolicy policy
) {
    List<ProductCard> result = new ArrayList<>();

    // TODO: for-each.
    // TODO: bỏ phần tử không đủ điều kiện.
    // TODO: tạo ProductCard cho phần tử hợp lệ.
    // TODO: trả danh sách mới.

    return result;
}
```

Đây là **khung bài tập**, không phải implementation đầy đủ. Ở lượt đầu, bạn có thể để logic trực tiếp trong vòng lặp. Sau đó chụp expected của một bộ dữ liệu và chạy test. Không thêm I/O logging vào vòng lặp.

**Điều kiện đạt:** với năm sản phẩm mẫu, output là đúng P-01 rồi P-04 với giá trị tồn kho tương ứng 4.800 và 19.500.

### 19.3. Chặng C — Trích predicate riêng

Refactor ba phép so sánh thành:

```java
static boolean eligible(
        Product product, SelectionPolicy policy
) {
    // TODO: trả boolean theo đặc tả.
    throw new UnsupportedOperationException("Implement me");
}
```

Viết test **đúng bằng ngưỡng**, **dưới ngưỡng stock**, **dưới ngưỡng giá**, **inactive** và **đủ cả ba điều kiện** trước khi chuyển sang Stream.

**Điều kiện đạt:** không còn copy ba biểu thức điều kiện trong nhiều API khác nhau.

### 19.4. Chặng D — Trích mapper riêng

```java
static ProductCard toCard(Product product) {
    // TODO: chuẩn hóa title; nhân stock x price có kiểm tra tràn.
    throw new UnsupportedOperationException("Implement me");
}
```

Test mapper với tên có khoảng trắng, stock/price hợp lệ và phép nhân tràn. Kiểm tra nguồn không bị sửa.

**Điều kiện đạt:** không có `setName`, không đọc clock/config, không trả `null` để báo bị lọc.

### 19.5. Chặng E — Thay vòng lặp bằng Stream

```java
static List<ProductCard> selectCards(
        List<Product> products, SelectionPolicy policy
) {
    // TODO:
    // 1. kiểm tra input phù hợp.
    // 2. products.stream()
    // 3. filter với eligible(p, policy).
    // 4. map với toCard.
    // 5. collect thành List.
    // 6. bảo vệ output theo hợp đồng.
    throw new UnsupportedOperationException("Implement me");
}
```

**Điều kiện đạt:** `selectCards` không sửa `products`, không dùng một danh sách ngoài lambda để gọi `add` trong `forEach`, và cho kết quả bằng vòng lặp tham chiếu.

### 19.6. Chặng F — Viết kiểm thử đối chiếu

Tạo bộ dữ liệu:

```text
P-01: active, stock=4, price=1200
P-02: active, stock=0, price=200
P-03: inactive, stock=8, price=3500
P-04: active, stock=3, price=6500
P-05: active, stock=2, price=400
```

và expected:

```text
[
  ProductCard(P-01, "Sổ tay", 4800),
  ProductCard(P-04, "Túi vải", 19500)
]
```

So sánh **baseline với expected**, **pipeline với expected**, rồi so sánh **baseline với pipeline**.

**Điều kiện đạt:** test phải đỏ khi bạn cố ý đổi `>=` thành `>` trên case đúng ngưỡng, hoặc khi bạn đổi vị trí hai thẻ được giữ.

### 19.7. Chặng G — Thử lỗi để hiểu ranh giới

Thực hiện hai biến thể:

1. Dòng `inactive` với `stock=Integer.MAX_VALUE` và `price=Long.MAX_VALUE`. Vì phải lọc trước, mapper không được gọi và không có `ArithmeticException` từ phép nhân.
2. Dòng `active` với `stock=2`, `price=Long.MAX_VALUE` và policy cho phép. Mapper phải phát hiện tràn bằng `ArithmeticException`.

**Điều kiện đạt:** hai trường hợp cho **hai kết quả khác nhau đúng chủ đích**. Đây là kiểm thử quan trọng để bảo vệ **thứ tự thao tác filter/map**.

### 19.8. Chặng H — Giải thích lại chương trình bằng lời

Sau khi hoàn thành, hãy tự giải thích:

> “Tôi không làm chương trình thuần khiết bằng việc thay từ khóa `for` bằng `stream`; tôi làm các quyết định phụ thuộc đúng input tường minh, tạo output mới và chuyển các thao tác I/O ra ngoài pipeline.”

Nếu chưa giải thích được câu trên, hãy thử so sánh:

```java
products.stream().filter(p -> p.isActive());
```

với:

```java
products.stream().filter(p -> {
    externalCounter.incrementAndGet();
    return p.isActive();
});
```

Hai callback dùng cùng API `filter` nhưng chỉ một callback **không mang phụ thuộc hiệu ứng ngoài**. Cú pháp không thay thế phân tích purity.

## 20. Tự gỡ lỗi từ những implementation sai

Dưới đây là các “bug ticket” thường gặp sau khi refactor.

### 20.1. Ticket A — Sản phẩm ngừng bán vẫn được xuất

```java
.filter(p ->
        p.stock() >= policy.minStock()
        && p.unitPriceCents() >= policy.minPriceCents()
)
```

**Lỗi:** quên `p.isActive()`. Một sản phẩm có đủ stock và giá nhưng đã ngừng bán vẫn được giữ.

**Cách sửa:** dùng lại `eligible(p,policy)` đã được test.

### 20.2. Ticket B — Sản phẩm đúng ngưỡng bị loại

```java
.filter(p -> p.stock() > policy.minStock())
```

**Lỗi:** dùng `>` thay vì `>=`.

**Cách sửa:** so sánh theo hợp đồng và viết test `stock == minStock`.

### 20.3. Ticket C — Kết quả chứa ba phần tử null

```java
.map(p -> eligible(p, policy) ? toCard(p) : null)
.collect(java.util.stream.Collectors.toList());
```

**Lỗi:** dùng `null` thay vì loại phần tử.

**Cách sửa:** `filter(eligible)` trước rồi mới `map(toCard)`.

### 20.4. Ticket D — Chạy tuần tự đúng, song song thiếu hoặc lộn thứ tự

```java
List<ProductCard> cards = new ArrayList<>();

products.parallelStream()
        .filter(p -> eligible(p, policy))
        .map(FunctionalFilterMapLab::toCard)
        .forEach(cards::add);
```

**Lỗi:** nhiều worker cùng ghi vào `ArrayList` qua `forEach`; không có bảo đảm thread safety và thứ tự kết quả.

**Cách sửa:** dùng `collect(toList())` với nguồn/order phù hợp; trước khi parallel, kiểm tra callback stateless/non-interfering và chi phí song song. Không dùng việc “đổi sang synchronizedList” để thay thế chứng minh về đúng thứ tự/đúng số lần I/O.

### 20.5. Ticket E — Tên sản phẩm nguồn bị đổi sau khi xuất thẻ

```java
// PHẢN VÍ DỤ trong mô hình Product mutable:
product.setName(product.name().trim());
```

**Lỗi:** dùng input như nơi chứa output chuẩn hóa.

**Cách sửa:** đặt `String title = product.name().trim()` rồi tạo `ProductCard` mới.

### 20.6. Ticket F — Có bug tràn tiền nhưng không thấy ngoại lệ

```java
long value = (long) product.stock()
        * product.unitPriceCents();
```

**Lỗi:** phép nhân `long` có thể quay vòng khi overflow.

**Cách sửa:** `Math.multiplyExact` hoặc chọn kiểu số đáp ứng miền dữ liệu. Không tự đổi sang `double` vì tiền đòi hợp đồng độ chính xác rõ.

### 20.7. Ticket G — Cùng input nhưng hai lần gọi cho kết quả khác

```java
static boolean eligible(Product p) {
    return p.isActive()
            && p.unitPriceCents()
                    >= liveConfig.currentMinPrice();
}
```

**Lỗi:** chính sách là **đầu vào ẩn có thể thay đổi**. Đây là ranh giới I/O/config, không phải pure predicate theo `Product`.

**Cách sửa:** đọc `SelectionPolicy` một lần ở shell và truyền vào `eligible(Product,SelectionPolicy)`. Nếu cần chính sách cập nhật trong batch, định nghĩa **đơn vị nhất quán** thay vì để từng callback đọc live.

### 20.8. Ticket H — Không thấy log được in như mong đợi

```java
products.stream()
        .peek(System.out::println)
        .filter(p -> eligible(p, policy));
```

**Lỗi:** chưa có terminal operation; pipeline lazy **chưa được tiêu thụ**. Kể cả có terminal, không dùng `peek` cho audit nghiệp vụ bắt buộc vì số lần gọi callback có thể chịu tối ưu hóa/short-circuit.

**Cách sửa:** với debug, dùng công cụ quan sát phù hợp; với audit nghiệp vụ, thiết kế một bước I/O có hợp đồng bên ngoài pure pipeline.

## 21. Mở rộng bài thực hành: thời gian, cấu hình và kết quả có lỗi

Sau khi thành thạo bài chính, hãy thử ba biến thể có ranh giới khó hơn.

### 21.1. Bài mở rộng A — Thêm ngày hết hạn

Mỗi `Product` có thêm `Instant expiresAt`. Sản phẩm chỉ được chọn khi:

\[
now \le expiresAt.
\]

**Chữ ký nên có:**

```java
static boolean eligible(
        Product product,
        SelectionPolicy policy,
        java.time.Instant now
);
```

Đọc `now` tại **shell**:

```java
java.time.Instant now = clock.instant();

List<ProductCard> cards = products.stream()
        .filter(p -> eligible(p, policy, now))
        .map(FunctionalFilterMapLab::toCard)
        .collect(java.util.stream.Collectors.toList());
```

Đây là **biến thể giả định**: `Product` và `eligible` của bài hoàn chỉnh chưa có trường/hàm ba tham số; hãy mở rộng cả model và test nếu thực hiện. Không gọi `Instant.now()` **trong predicate**.

**Yêu cầu test:** trước hạn 1 nano giây, đúng hạn, sau hạn 1 nano giây, cùng input và same `now` cho cùng kết quả.

### 21.2. Bài mở rộng B — Chính sách thay đổi giữa hai lần xuất

Thêm version cho `SelectionPolicy`. Shell có một `PolicyProvider` cung cấp snapshot bất biến.

```text
Request 1: policy version 1 -> selectCards(input, v1)
Admin: cập nhật version 2
Request 2: policy version 2 -> selectCards(input, v2)
```

**Câu hỏi:** hai lần xuất ra danh sách khác nhau có phủ định tính thuần của `selectCards` không?

**Đáp án:** không, vì **policy là một phần của input**. Nếu giữ cùng sản phẩm và cùng version policy, phép tính phải giữ kết quả. Tầng shell quyết định khi nào đọc version mới.

### 21.3. Bài mở rộng C — Dòng sản phẩm lỗi

Dữ liệu đầu vào là `RawProduct`, trong đó có thể thiếu SKU hoặc giá không hợp lệ. Thiết kế:

```text
List<RawProduct>
        |
        v
parse/validate (pure)
        |
        +---- Valid(Product) ----> filter eligible -> map toCard
        |
        +---- Invalid(Error) ----> error report
```

**Mục tiêu:** giữ **danh sách lỗi có vị trí dòng** và các thẻ hợp lệ, không im lặng lọc mất dữ liệu lỗi. Có thể dùng một kiểu kết quả miền gồm hai danh sách bất biến hoặc `Result` có nhãn.

**Đánh đổi:** pipeline đơn giản hơn khi dữ liệu đã được validate; khi đầu vào có lỗi theo dòng, cần một giai đoạn xác thực rõ ràng trước khi map/filter nghiệp vụ.

### 21.4. Bài mở rộng D — Thêm một phép tổng hợp

Yêu cầu trả đồng thời:

- List thẻ đã chọn.
- Số sản phẩm đủ điều kiện.
- Tổng giá trị tồn kho.

**Giải pháp ban đầu:** chạy `selectCards` rồi tính count/sum từ các thẻ, với chính sách overflow rõ ràng.

**Giải pháp tối ưu:** thiết kế một accumulator/collector có ba phần dữ liệu và một phép combine đúng, không cấp phát danh sách thẻ rồi quét lại nếu chưa cần. Nếu xử lý song song, phải kiểm tra **combiner có tính kết hợp**, identity, ownership container và bảo toàn encounter order.

Không phải vì có nhiều chỉ số mà cần ngay một collector phức tạp; hãy bắt đầu bằng cách dễ hiểu và đo hiệu năng khi có nhu cầu.

## 22. Tiêu chí nghiệm thu và rubric tự đánh giá

Một bài refactor chỉ hoàn thành khi **đúng cả ngữ nghĩa lẫn ranh giới tác dụng phụ**.

| Tiêu chí | Trọng số gợi ý | Điều cần chứng minh |
|---|---:|---|
| Đặc tả và ranh giới lọc | 20% | Đủ active/stock/price, dùng `>=` đúng |
| Mapper và kiểu dữ liệu | 15% | Tạo Card mới, trim name, nhân kiểm tra tràn |
| Tính thuần khiết | 20% | Không sửa nguồn, không đọc mutable global/I/O trong helper |
| Pipeline đúng | 15% | `filter → map → collect`, giữ thứ tự và số phần tử |
| Kiểm thử | 20% | Expected độc lập, rỗng/biên/trùng SKU/overflow |
| Thiết kế và giải thích | 10% | Hàm có tên rõ, phân biệt Stream với purity, biết đánh đổi |

**Điều kiện tối thiểu để đạt:**

- Không có lỗi làm **mất sản phẩm hợp lệ** hoặc **giữ sản phẩm không hợp lệ**.
- Không có tác dụng phụ làm thay đổi **input**.
- Kết quả giữ **thứ tự** và không chứa `null` phát sinh do cách lọc.
- Test có ít nhất một ca **đúng bằng ngưỡng**, một ca **lỗi tràn ở dòng được chọn**, một ca **dòng bị loại trước mapper**.
- Code chạy với đúng phiên bản Java được công bố, hoặc lỗi build được báo cụ thể nếu môi trường không đáp ứng.

### 22.1. Ba cấp độ chất lượng

**Cấp cơ bản:** vòng lặp được tách thành `eligible` và `toCard`, có pipeline Stream trả đúng hai thẻ mẫu.

**Cấp khá:** model bất biến, output được bảo vệ, kiểm thử dữ liệu rỗng/trùng/ngưỡng/lỗi, giải thích đúng vì sao vòng lặp cục bộ cũng có thể thuần khiết.

**Cấp tốt:** phân tích ranh giới I/O, lazy/callback, dữ liệu đồng thời và sự khác biệt giữa **refactor tuần tự đúng** với **xử lý song song đúng**; có kiểm thử property và kế hoạch benchmark hợp lý.

### 22.2. Câu hỏi phản biện trước khi nộp

> Nếu sau này một lập trình viên thay `Product` thành class có setter, chuyển policy sang config service hoặc bật `parallelStream()`, những giả thiết nào của phép tính và bộ kiểm thử sẽ cần được xem lại?

Một câu trả lời chất lượng nên nhắc tới **bất biến/snapshot, đầu vào ẩn, thread safety, ownership, encounter order, lỗi và luật tổng hợp**.

## 23. Bài tập tự kiểm tra

Hãy làm các câu sau sau khi đã tự hoàn thành phần lập trình. Một số câu kiểm tra kiến thức, số khác yêu cầu **suy luận ngữ nghĩa cụ thể**, không chỉ nhớ tên API.

**Câu 1.** Trong vòng lặp ban đầu, chỉ ra **bốn vai trò**: nguồn, điều kiện lọc, phép ánh xạ và nơi xây kết quả.

**Câu 2.** Vì sao gọi `list.add(...)` trên một List **cục bộ, không thoát ra ngoài trong lúc xử lý** chưa đủ để kết luận cả hàm không thuần khiết?

**Câu 3.** Viết chữ ký `eligible` phù hợp với bài và nêu vì sao `SelectionPolicy` nên là đầu vào tường minh.

**Câu 4.** Với `minStock=2` và `minPriceCents=1000`, một sản phẩm `active=true, stock=2, price=1000` có được giữ không? Nếu một implementation dùng `stock > minStock` thì sai ở đâu?

**Câu 5.** Viết chữ ký `toCard` và mô tả ba trường của `ProductCard`. Tại sao nên tạo Card mới thay vì sửa Product nguồn?

**Câu 6.** Cho danh sách sản phẩm mẫu gồm P-01, P-02, P-03, P-04, P-05 ở phần 1. Hãy viết List output theo thứ tự và tính hai `stockValueCents`.

**Câu 7.** Viết pipeline Java 8 `stream/filter/map/collect` bằng cách dùng `eligible` và `toCard` có sẵn. Vì sao `filter` cần lambda một tham số dù `eligible` nhận hai tham số?

**Câu 8.** Vì sao `ProductCard::new` không đương nhiên thay thế được `toCard` trong bài này?

**Câu 9.** Nếu map trước filter trên một sản phẩm inactive có phép nhân gây overflow, điều gì có thể khác so với filter trước map?

**Câu 10.** `Stream.map` có tự bỏ `null` do mapper trả về không? Một pipeline trả `null` để báo sản phẩm bị loại có thể tạo kết quả sai như thế nào?

**Câu 11.** Vì sao `Collectors.toList()` không nên được mô tả là “luôn trả danh sách immutable”? Muốn kết quả không sửa được qua tham chiếu trả về trong Java 8, có thể dùng cách nào?

**Câu 12.** Hai sản phẩm hợp lệ có cùng SKU. Có nên mặc định dùng `distinct()` không? Cần biết điều gì trước khi thay đổi?

**Câu 13.** Một lambda trong `filter` gọi `System.currentTimeMillis()` để quyết định điều kiện. Tại sao nó không còn là predicate thuần khiết theo Product/Policy? Cách sửa?

**Câu 14.** Một mapper gọi `logger.info` rồi tạo Card. Vì sao code này có tác dụng phụ ngay cả khi chỉ chạy tuần tự? Logging phục vụ debug có thể được tổ chức khác đi thế nào?

**Câu 15.** Vì sao dùng `parallelStream().forEach(output::add)` với `ArrayList` ngoài là nguy hiểm? `collect(toList())` khác ở đâu về hợp đồng?

**Câu 16.** Phân biệt “giữ đúng **encounter order của kết quả**” với “callback chạy theo **execution order**”. Trên ordered parallel stream, hai thứ tự này có bắt buộc trùng không?

**Câu 17.** Viết một phép tính tổng tồn kho bằng `mapToLong` và `reduce(0L, Math::addExact)` từ nguồn sản phẩm sau khi lọc. Vì sao `sum()` không hoàn toàn thay thế được trong mọi trường hợp?

**Câu 18.** Nếu mã mới được viết thành `products.stream().filter(...).map(...)` mà không có terminal operation, kết quả có được tạo và mapper có bắt buộc đã chạy không?

**Câu 19.** Một `List<Product>` được bọc bằng `Collections.unmodifiableList`, nhưng thread khác vẫn giữ danh sách gốc và sửa nó. List mới có phải snapshot ổn định không? Nếu dùng `new ArrayList<>(source)`, còn phải xét điều gì?

**Câu 20.** Một phiên bản `selectCards` tạo một `ProductCard` mới cho mỗi phần tử được giữ. Nếu hai lần gọi có cùng input trả hai List bằng nhau theo `equals` nhưng khác nhau theo `==`, điều đó có vi phạm purity không?

**Câu 21.** Trong bài mở rộng có `expiresAt`, hãy viết predicate hết hạn với `Instant now` theo quy tắc “được hiển thị tới đúng thời điểm expiresAt”. Nêu ba mốc test.

**Câu 22.** Một hệ thống có chính sách lọc từ database có thể đổi trong lúc chạy. Vì sao không nên để từng callback của `parallelStream` tự đọc policy hiện tại? Cách nào giúp batch dùng một phiên bản?

**Câu 23.** Với một bộ dữ liệu có SKU trùng, so sánh `List<ProductCard>` theo `List.equals` và so sánh `Set<ProductCard>` có gì khác về thông tin được bảo toàn?

**Câu 24.** Phát biểu tính chất “thêm một sản phẩm không đủ điều kiện không làm thay đổi kết quả”. Giả thiết nào phải giữ để tính chất đó đúng?

**Câu 25.** Khi chỉ cần đếm số sản phẩm đủ điều kiện, vì sao nên dùng `filter(...).count()` thay vì `filter(...).map(toCard).collect(toList).size()`?

**Câu 26.** Một thành viên nhóm đề nghị đổi toàn bộ pipeline thành vòng lặp vì chạy nhanh hơn trong một lần thử. Bạn cần thêm bằng chứng gì để quyết định?

**Câu 27.** Cho hai API:

```java
List<ProductCard> exportCards(List<Product> products);

List<ProductCard> exportCards(
        List<Product> products, SelectionPolicy policy
);
```

Nếu phiên bản thứ nhất đọc một biến global `currentPolicy` có thể đổi, phiên bản nào dễ chứng minh thuần khiết hơn? Vì sao?

**Câu 28.** Vì sao việc refactor từ `for` sang Stream **không tự chứng minh** chương trình an toàn khi bật `parallel()`? Hãy nêu ít nhất ba điều kiện cần xem lại.

<details>
<summary>Đáp án và lời giải gợi ý</summary>

1. Nguồn là `products`; predicate là active/stock/price; mapper tạo `ProductCard(sku,trim(name),stock×price)`; bộ gom là `cards.add` trên List kết quả.
2. Vì mutation chỉ nằm trong trạng thái triển khai cục bộ của lời gọi, không làm đổi input hoặc thế giới ngoài và không rò accumulator trong lúc xây. Nếu output được tạo mới và đầu vào ổn định, kết quả có thể suy luận như một hàm theo giá trị. **Local mutation khác shared mutable state**.
3. `boolean eligible(Product p, SelectionPolicy policy)`. Policy là input tường minh để cùng Product và cùng Policy cho cùng kết quả; đọc config sống bên trong sẽ khiến đầu vào ẩn có thể đổi.
4. **Được giữ** vì cả hai điều kiện dùng `>=`. Dùng `>` loại sản phẩm nằm chính xác trên ranh giới và thay đổi nghiệp vụ.
5. `ProductCard toCard(Product product)`. Thẻ gồm `sku`, `title=name.trim()` và `stockValueCents=Math.multiplyExact(stock,price)`. Tạo Card mới bảo toàn dữ liệu nguồn và cho output có trách nhiệm riêng.
6. `[ProductCard("P-01","Sổ tay",4800), ProductCard("P-04","Túi vải",19500)]`. P-02 hết stock, P-03 inactive, P-05 dưới ngưỡng giá.
7. `products.stream().filter(p -> eligible(p,policy)).map(FunctionalFilterMapLab::toCard).collect(Collectors.toList())`. `filter` cần `Predicate<Product>` một tham số; lambda capture `policy` bất biến.
8. Vì constructor `ProductCard` nhận ba trường đã được chuẩn hóa/tính toán; `toCard` còn thực hiện `trim` và phép nhân kiểm tra tràn. Constructor reference chỉ phù hợp nếu chữ ký/luồng biến đổi tương thích.
9. Mapper có thể ném `ArithmeticException` trên sản phẩm inactive vốn phải bị loại. Filter trước map tránh đánh giá mapper cho dòng không được chọn; thứ tự còn liên quan đến dữ liệu nào được dùng để lọc.
10. Không. `map` có thể tạo phần tử null; một terminal `collect(toList())` có thể giữ chúng, tạo danh sách khác về số phần tử. Dùng `filter` trước, `map` sau.
11. `Collectors.toList()` không hứa loại List hoặc mutability. Có thể `Collections.unmodifiableList(new ArrayList<>(collected))`; cần biết phần tử bên trong có immutable không.
12. Không theo hợp đồng bài chính: SKU trùng có thể là hai dòng riêng. `distinct` dùng equality của Product, không nhất thiết equality theo SKU; và việc loại trùng làm thay đổi số phần tử.
13. Thời gian hiện tại là input ẩn. Đọc `Instant now` ở shell rồi truyền vào `eligible(product,policy,now)`, đồng thời test với thời gian cố định.
14. Logger là thao tác I/O/trạng thái ngoài có thể quan sát, nên mapper không pure. Logging debug có thể do instrumentation ở ranh giới hoặc test riêng; audit bắt buộc nên thiết kế I/O command với hợp đồng rõ, không nhét vào mapper.
15. `ArrayList` không an toàn khi nhiều worker cùng `add`; `forEach` trên parallel stream không bảo đảm thứ tự callback. `collect(toList())` có hợp đồng collector tạo/gộp accumulator phù hợp với stream; vẫn phải giữ callback stateless/non-interfering.
16. Encounter order là thứ tự logic của dữ liệu/kết quả; execution order là thứ tự callback thực tế. Parallel worker có thể chạy phần tử sau trước phần tử đầu, nhưng ordered collection result vẫn được giữ đúng theo hợp đồng.
17. `products.stream().filter(p -> eligible(p,policy)).mapToLong(p -> Math.multiplyExact((long)p.stock(),p.unitPriceCents())).reduce(0L,Math::addExact)`. `sum()` không phát hiện overflow như `Math.addExact`.
18. Không. `filter` và `map` là intermediate lazy operations; Stream chưa có terminal không nhất thiết được tiêu thụ và callback chưa phải chạy.
19. Unmodifiable **view** có thể nhìn thấy thay đổi của nguồn bên dưới. Một shallow copy giữ cấu trúc tại lúc copy nếu quá trình copy an toàn, nhưng phải xét việc source bị sửa đồng thời khi copy và đối tượng phần tử mutable.
20. Không. Một pure function có thể trả đối tượng mới bằng nhau về **giá trị**; identity tham chiếu không phải yêu cầu. Nên định nghĩa `equals` đúng theo giá trị nghiệp vụ.
21. `boolean valid = !now.isAfter(expiresAt)`; thử `expiresAt.minusNanos(1)`, chính `expiresAt`, `expiresAt.plusNanos(1)`. Chú ý đây là biến thể chưa có trong Product mẫu.
22. Các callback có thể đọc những policy version khác nhau tùy lịch thực thi và nguồn có thể bị cạnh tranh. Đọc một snapshot policy bất biến **trước pipeline**, truyền nó vào predicate và xác định đơn vị nhất quán của batch.
23. List giữ **thứ tự và số lần xuất hiện** (bao gồm các bản ghi trùng). Set có thể mất thông tin lặp/trật tự vì mục tiêu là tính duy nhất theo equality và thường không hứa encounter order.
24. Nếu `eligible(x,policy)=false` thì `selectCards(D,policy)=selectCards(D++[x],policy)` theo giá trị List, với chính sách/nguồn ổn định, predicate/mapper thuần khiết và không có tác dụng phụ hoặc lỗi bất thường khi thêm phần tử bị bỏ.
25. `count()` không cần tạo các `ProductCard` hoặc danh sách chỉ để lấy size. Nó làm đúng nhiệm vụ cần thiết. Lưu ý Java có thể tối ưu pipeline theo hợp đồng, nên không dựa vào mapper side effect.
26. Cần benchmark có warm-up và nhiều lần đo trên dữ liệu đại diện, theo dõi allocation/GC/latency, và chắc chắn hai phiên bản giữ cùng kết quả/ngữ nghĩa lỗi. Cũng cân nhắc khả năng đọc và bảo trì.
27. API hai tham số dễ suy luận hơn vì `policy` đã hiện ra ở input. API một tham số có thể đọc `currentPolicy` thay đổi giữa hai lời gọi, nên không pure theo `products` đơn lẻ.
28. Cần kiểm tra nguồn ổn định, callback stateless/non-interfering, thứ tự kết quả, collector và combiner hợp lệ, không dùng shared mutable state, chi phí song song, ngoại lệ và I/O. Một refactor tuần tự đúng chưa chứng minh mọi cây chia/gộp song song đúng.

</details>

## 24. Tổng kết bài thực hành

Hãy nhìn lại ba dạng triển khai:

```java
// 1. Logic nằm ngay trong vòng lặp.
for (Product product : products) {
    if (/* điều kiện */) {
        // tạo thẻ rồi đưa vào output.
    }
}

// 2. Logic được tách thành các pure helper.
for (Product product : products) {
    if (eligible(product, policy)) {
        output.add(toCard(product));
    }
}

// 3. Logic được hợp thành thành Stream pipeline.
List<ProductCard> cards = products.stream()
        .filter(p -> eligible(p, policy))
        .map(FunctionalFilterMapLab::toCard)
        .collect(java.util.stream.Collectors.toList());
```

Dạng thứ hai và thứ ba **cùng dùng những hàm thuần khiết**. Stream giúp diễn đạt rõ luồng biến đổi và tránh một số cấu trúc trung gian, nhưng vòng lặp vẫn là lựa chọn đúng trong nhiều tình huống. Điều cốt lõi là **đầu vào đủ rõ, phép lọc đúng, ánh xạ không sửa nguồn, kết quả có hợp đồng được kiểm thử**.

### Những điểm cần nhớ

- **Tách predicate và mapper** là bước quan trọng nhất: `eligible(Product,Policy)` chọn phần tử; `toCard(Product)` tạo giá trị mới.
- **Pure function không đồng nghĩa “không có `for`”**; mutation cục bộ không rò rỉ có thể là chi tiết triển khai phù hợp.
- **Hợp đồng đứng trước cú pháp**: giữ thứ tự, đúng ngưỡng `>=`, không tự loại trùng, không trả null thay cho lọc, giữ chính sách báo tràn.
- **Dữ liệu bất biến và snapshot ổn định** giúp phép tính có thể lặp lại; `final` trên một tham chiếu hoặc wrapper unmodifiable không tự bảo đảm bất biến sâu.
- **Stream là lazy**: `filter` và `map` chưa chạy chỉ vì pipeline được khai báo; terminal operation mới tiêu thụ dữ liệu.
- **Không giấu tác dụng phụ trong callback**: thời gian, random, database, audit, HTTP và mutable state phải có ranh giới rõ.
- **Kiểm thử theo giá trị và tính chất**: expected độc lập, trường hợp rỗng, đúng ngưỡng, bị lọc trước mapper, overflow, trùng SKU, không sửa input và tính lặp lại.
- **Đúng tuần tự trước khi nghĩ đến song song**: parallel stream đòi callback non-interfering, nguồn ổn định và các hợp đồng reduction/collector tương ứng.
- **Đo hiệu năng thay vì đoán**: pipeline khai báo có thể dễ đọc và ít List tạm, nhưng không phải luôn nhanh nhất.

Kết quả mong muốn sau bài thực hành không chỉ là một pipeline ngắn. Đó là khả năng **chuyển một thao tác xử lý dữ liệu có nhiều bước thành những quy tắc độc lập, thuần khiết, có thể kiểm thử và hợp thành**, đồng thời biết chính xác phần nào vẫn cần xử lý trạng thái và tác dụng phụ ngoài thế giới thực.
