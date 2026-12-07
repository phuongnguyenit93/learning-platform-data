# Cân bằng giữa chia hàm nhỏ, tên gọi rõ ràng và độ dài pipeline

Một chương trình có thể được viết bằng nhiều hàm thuần, sử dụng `map`, `filter`, `andThen` và không có tác dụng phụ trong lõi tính toán, nhưng **vẫn rất khó đọc**. Nguyên nhân thường không nằm ở số lượng lambda: có thể chúng ta đã chia logic thành quá nhiều hàm một dòng thiếu ý nghĩa, đặt tên quá chung chung, hoặc xếp mọi bước xử lý vào một pipeline dài khiến người đọc mất dấu quy tắc nghiệp vụ.

Ngược lại, dồn mọi kiểm tra, chuyển đổi, sắp xếp và xử lý lỗi vào một lambda khổng lồ cũng khiến việc kiểm thử, tái sử dụng và đánh giá tính đúng trở nên khó khăn. **Cân bằng thiết kế** nghĩa là đặt đúng ranh giới giữa những bước đáng có tên riêng và những phép biến đổi đơn giản nên được đọc ngay tại chỗ.

Bài này thuộc chương **Hợp thành hàm** của module **FUNCTIONAL_PROGRAMMING**. Trọng tâm là tư duy lập trình hàm ở mức thiết kế: dùng **pure function**, dữ liệu bất biến, hàm bậc cao và phép hợp thành để tổ chức luồng biến đổi dễ suy luận; đồng thời cân nhắc chi phí trừu tượng hóa, debug, exception, hiệu năng và ranh giới tác dụng phụ. Ví dụ sử dụng Java 8 với `Function`, `Predicate` và Stream. Mục đích không phải viết pipeline ngắn nhất hoặc nhiều helper nhất, mà là **làm quy tắc quan trọng trở nên rõ ràng nhất**.

## Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Giải thích vì sao **chia nhỏ hàm** và **hợp thành hàm** không tự đảm bảo code dễ đọc.
2. Nhận diện một đoạn xử lý có **nhiều trách nhiệm nghiệp vụ** cần tách thành các hàm có tên.
3. Phân biệt tên hàm diễn đạt **ý nghĩa miền nghiệp vụ** với tên chỉ lặp lại thao tác kỹ thuật.
4. Dùng `Function.compose`, `Function.andThen`, `Predicate.and` và Stream đúng hướng luồng dữ liệu.
5. Quyết định khi nào nên giữ lambda ngắn ngay tại chỗ, khi nào nên trích helper, và khi nào nên đặt tên **cả một giai đoạn pipeline**.
6. Thiết kế pipeline theo các giai đoạn **kiểm tra đầu vào → lọc → tính toán → lựa chọn → trình bày**, với thứ tự có chủ đích.
7. Phân biệt một pipeline dài nhưng rõ nghĩa với một pipeline ngắn mà che giấu phụ thuộc hoặc tác dụng phụ.
8. Đánh giá đánh đổi về kiểu dữ liệu trung gian, cấp phát, lazy evaluation, exception, việc chạy lặp và thread safety.
9. Kiểm thử tính tương đương giữa vòng lặp, pipeline inline và pipeline đã tách giai đoạn, bao gồm trường hợp biên.
10. Áp dụng một checklist review để cải thiện code mà không rơi vào **over-abstraction** hoặc **god function**.

## 1. Độ dài code không phải thước đo chất lượng

Hãy xét ba cách xử lý danh sách sản phẩm:

```java
// A: Lambda dồn nhiều điều kiện.
List<Product> selected = products.stream()
        .filter(p -> p.active() && p.stock() >= policy.minStock()
                && p.unitPriceCents() >= policy.minUnitPriceCents())
        .collect(Collectors.toList());

// B: Đặt tên predicate theo nghiệp vụ.
List<Product> selected = products.stream()
        .filter(p -> isEligible(p, policy))
        .collect(Collectors.toList());

// C: Chia từng phép so sánh thành helper.
List<Product> selected = products.stream()
        .filter(p -> hasActiveFlag(p)
                && hasEnoughStock(p, policy)
                && meetsMinimumUnitPrice(p, policy))
        .collect(Collectors.toList());
```

Các kiểu `Product` và `Policy`, getter và helper ở đây là những ví dụ minh họa, không phải phần mã độc lập cần chép ngay vào một tệp. Cả ba có thể cho cùng kết quả **nếu các predicate có cùng ngữ nghĩa**. Tuy vậy, độ rõ ràng phụ thuộc ngữ cảnh:

- **A** có thể phù hợp khi quy tắc chỉ xuất hiện một nơi, rất ngắn và đủ dễ đọc.
- **B** phù hợp khi “đủ điều kiện” là một khái niệm nghiệp vụ cần một tên ổn định, được dùng lại hoặc được kiểm thử ở ranh giới.
- **C** phù hợp khi mỗi điều kiện có ý nghĩa riêng, có tên chuẩn được nhóm thảo luận, hoặc có nhiều nơi sử dụng độc lập. Nếu không, nó có thể khiến người đọc phải nhảy qua ba phương thức chỉ để hiểu ba phép so sánh.

**Không có luật “pipeline dài tối đa năm dòng” hoặc “mỗi hàm không quá mười dòng” bảo đảm thiết kế tốt.** Chúng là heuristic trình bày có thể hữu ích, không phải bất biến ngữ nghĩa.

### 1.1. Ba điều cần tối ưu cùng lúc

| Mục tiêu | Câu hỏi thực tế |
|---|---|
| **Khả năng hiểu** | Người đọc thấy ngay điều kiện nghiệp vụ, thứ tự và ý nghĩa kết quả không? |
| **Khả năng thay đổi** | Nếu ngưỡng, cách tính hoặc thứ tự thay đổi, có sửa một nơi rõ ràng không? |
| **Khả năng chứng minh đúng** | Có thể test những luật riêng và hành vi toàn pipeline không? |

Chia hàm nhỏ tạo lợi ích khi nó **giảm gánh nặng suy luận** ở một hoặc nhiều mục tiêu. Chia nhỏ chỉ để tăng số lượng hàm không đem lại giá trị tự động.

### 1.2. “Ngắn” có ít nhất ba nghĩa

Một pipeline có thể:

1. **Ít dòng nhưng rất nhiều logic trong lambda**.
2. **Nhiều dòng nhưng mỗi bước biểu đạt rõ một giai đoạn**.
3. **Ít dòng gọi helper tên mơ hồ**, khiến phải mở nhiều file mới hiểu.

Ví dụ:

```java
items.stream().filter(this::check).map(this::convert)
        .sorted(this::compare).collect(toList());
```

Code ngắn về số dòng nhưng `check`, `convert` và `compare` **không nói quy tắc nào đang được thực hiện**. Người đọc phải đoán hoặc tra implementation.

### 1.3. Mục tiêu là giảm “chi phí nhận thức”

Một pipeline dễ đọc thường cho phép người đọc mô tả bằng một câu:

> “Giữ sản phẩm đang bán có đủ tồn kho, tính giá trị tồn, loại giá trị dưới ngưỡng, tạo thẻ và sắp xếp theo giá trị giảm dần.”

Nếu người đọc chỉ có thể nói “gọi `f1` rồi `f2` rồi `f3`”, tên hàm đang làm mất ý nghĩa. Nếu người đọc phải phân tích một biểu thức dài chứa `?:`, cast, truy cập database và xử lý null, logic đang quá dày đặc.

## 2. Hợp thành hàm là gì và liên quan gì đến thiết kế?

Với:

\[
f:A\rightarrow B,\quad
g:B\rightarrow C,
\]

ta có thể hợp thành thành:

\[
g\circ f:A\rightarrow C,\qquad
(g\circ f)(x)=g(f(x)).
\]

Trong Java 8:

```java
Function<String, String> trim = String::trim;
Function<String, String> uppercase =
        text -> text.toUpperCase(Locale.ROOT);
Function<String, Integer> length = String::length;

Function<String, Integer> normalizeThenCount =
        trim.andThen(uppercase).andThen(length);

int size = normalizeThenCount.apply("  ab-12  ");
// size = 5.
```

Hàm trên diễn đạt một đường biến đổi rõ kiểu:

```text
String thô
   | trim
   v
String không có khoảng trắng đầu/cuối
   | uppercase
   v
String chữ hoa
   | length
   v
Integer độ dài
```

### 2.1. `andThen` và `compose` khác thứ tự đọc

```java
Function<String, String> clean = String::trim;
Function<String, String> upper =
        x -> x.toUpperCase(Locale.ROOT);

Function<String, String> leftToRight =
        clean.andThen(upper);

Function<String, String> sameResult =
        upper.compose(clean);
```

`clean.andThen(upper)` nghĩa là “làm `clean` **trước**, rồi `upper`”. `upper.compose(clean)` cũng nghĩa là “làm `clean` trước, rồi `upper`”. Chúng bằng nhau về giá trị trên cùng miền đầu vào nếu các callback tương ứng có ngữ nghĩa giống nhau.

### 2.2. Luật kết hợp và yếu tố tác dụng phụ

Với các hàm thuần khiết, đúng kiểu:

\[
h\circ(g\circ f)=(h\circ g)\circ f.
\]

Ta có thể đổi cách **nhóm** phép hợp thành mà không đổi kết quả:

```java
Function<String, Integer> a =
        trim.andThen(uppercase).andThen(length);
Function<String, Integer> b =
        trim.andThen(uppercase.andThen(length));
```

Nếu các callback có tác dụng phụ, việc chỉ thay **cách đặt ngoặc** của những lần gọi đã thực thi đúng một lần theo cùng thứ tự thường chưa làm đổi thứ tự side effect, nhưng những phép tối ưu rộng hơn như bỏ lời gọi, chạy lại, chạy song song hoặc tái sắp xếp **không còn an toàn**. Khi nói về luật hợp thành để suy luận, giả thiết hàm thuần khiết giúp loại bỏ phụ thuộc ẩn.

### 2.3. Hợp thành không đồng nghĩa giao hoán

\[
g\circ f\ne f\circ g
\]

trong tổng quát. Thứ tự rất quan trọng:

```java
Function<Integer, Integer> plusThree = x -> x + 3;
Function<Integer, Integer> timesTwo = x -> x * 2;

System.out.println(
        plusThree.andThen(timesTwo).apply(4)); // 14.
System.out.println(
        timesTwo.andThen(plusThree).apply(4)); // 11.
```

Một refactor đổi vị trí `filter`, `map`, `limit` hoặc `sorted` phải chứng minh không đổi nghiệp vụ, chứ không thể chỉ dựa vào việc “các hàm đều thuần khiết”.

### 2.4. Chữ ký là đường ray của phép hợp thành

Nếu `f: Product → StockFacts` và `g: StockFacts → Card`, ta có thể nối `f.andThen(g)`. Nếu `g` lại nhận `String`, Java không cho hợp thành trực tiếp vì **kiểu trung gian không khớp**. Đó là lợi ích lớn: chữ ký tốt giúp compiler loại được nhiều đường biến đổi không có nghĩa.

Tuy vậy, `Function<T,R>` không chứng minh một callback thuần khiết; code gọi I/O vẫn có thể nằm trong `apply`. Kiểu mô tả **hình dạng dữ liệu**, còn tác dụng phụ cần hợp đồng riêng.

## 3. Đặt tên theo “vì sao” thay vì chỉ “làm thế nào”

So sánh:

```java
boolean check(Product p, Policy policy);
boolean testStock(Product p, Policy policy);
boolean hasEnoughStock(Product p, Policy policy);
boolean eligibleForListing(Product p, Policy policy);
```

Tên `check` không đủ thông tin. `testStock` nói đến kỹ thuật kiểm tra. `hasEnoughStock` nói về một điều kiện độc lập. `eligibleForListing` diễn đạt một **quyết định nghiệp vụ tổng hợp**.

### 3.1. Các tên ở mức trách nhiệm

| Mức | Tên thiếu rõ ràng | Tên có ý nghĩa hơn |
|---|---|---|
| Điều kiện nguyên tử | `checkFlag` | `isActive` |
| Điều kiện chính sách | `testValue` | `meetsMinimumStockValue` |
| Quyết định tổng hợp | `validateProduct` | `eligibleForListing` |
| Biến đổi | `convert` | `toCatalogCard` |
| Phép tính | `doMath` | `calculateStockValueCents` |
| Giai đoạn | `process` | `buildEligibleStockFacts` |
| Kết quả nghiệp vụ | `run` | `selectCatalogCards` |

Tên **`validateProduct`** có thể còn gây nhập nhằng: nó trả boolean, trả lỗi validation hay ném exception? Khi dùng từ “validate”, nên công bố **kiểu kết quả** và loại lỗi. `eligibleForListing` nói rõ hơn đây là phép quyết định chọn/bỏ trong một luồng danh mục.

### 3.2. Tên hàm nói điều gì, chữ ký nói điều gì?

```java
static boolean hasEnoughStock(
        Product product, ListingPolicy policy);
```

Tên cho biết **ý nghĩa**: đủ hàng theo chính sách. Tham số cho biết **phụ thuộc**: Product và ListingPolicy. Kiểu trả về cho biết **kết quả**: boolean.

Nếu hàm lại bí mật đọc config global, chữ ký không còn đủ thông tin để hiểu luật. Đưa config thành input tường minh giúp code dễ kiểm thử và tên có ý nghĩa ổn định.

### 3.3. Tên không nên hứa quá mức

`isValid` nghe như “đã kiểm tra toàn bộ tính hợp lệ”, trong khi implementation chỉ so sánh số lượng tồn kho. `toSafeCard` có thể nghe như “đã được bảo mật và kiểm định mọi dữ liệu”; nếu thực tế chỉ trim title thì tên đó quá rộng.

Tên nên tương ứng với **invariant mà hàm thực sự bảo vệ**, không chỉ tạo cảm giác yên tâm.

### 3.4. Tên tốt còn giảm nhu cầu bình luận

So sánh:

```java
if (p.stock() >= policy.minStock()) {
    // Cho phép hiển thị nếu đủ hàng.
}
```

với:

```java
if (hasEnoughStock(p, policy)) {
    // Một nhánh có ý nghĩa nghiệp vụ rõ.
}
```

Đừng thêm comment lặp lại đúng tên hàm; hãy dùng comment cho **lý do khác thường** như “ngưỡng tính theo tồn kho đã xác nhận, không theo tồn kho dự kiến” hoặc “đúng thời điểm hết hạn vẫn được chấp nhận”.

## 4. Khi nào nên tách một đoạn thành hàm?

Một đoạn logic đáng có tên riêng khi ít nhất một điều sau là đúng:

1. Nó biểu diễn **khái niệm nghiệp vụ** cần thảo luận: “đủ điều kiện hiển thị”, “tính giá trị tồn”.
2. Nó có **hợp đồng riêng** về input, lỗi, đầu ra hoặc độ chính xác: cộng tiền có kiểm tra tràn.
3. Nó được dùng lại ở nhiều nơi **với cùng ý nghĩa**, không chỉ có vài dòng giống cú pháp.
4. Nó là một **ranh giới thay đổi**: chính sách tính phí có thể đổi độc lập với sắp xếp kết quả.
5. Nó có thể được **kiểm thử trực tiếp bằng ví dụ biên**.
6. Việc trích hàm làm pipeline đọc như một **câu mô tả quá trình xử lý**.
7. Nó giúp **tách side effect** khỏi pure core.

### 4.1. Ví dụ đáng tách: phép nhân có hợp đồng tràn

```java
static long calculateStockValueCents(Product product) {
    return Math.multiplyExact(
            (long) product.stock(),
            product.unitPriceCents());
}
```

`Math.multiplyExact` bảo đảm ném `ArithmeticException` khi tích vượt miền `long`. Đây là một **quyết định xử lý lỗi số học** đáng được giữ ở một nơi; dùng phép nhân `*` ở nơi khác có thể âm thầm tràn và đổi nghiệp vụ.

### 4.2. Ví dụ không nhất thiết đáng tách

```java
static String trimString(String value) {
    return value.trim();
}
```

Nếu wrapper này chỉ được gọi một lần và không bổ sung ý nghĩa domain, `String::trim` hoặc `s -> s.trim()` ngay tại chỗ có thể rõ hơn. Nhưng nếu tên `normalizeDisplayTitle` đi kèm quy tắc chuẩn hóa cụ thể, việc tách hàm lại có ích.

### 4.3. Số lần dùng không phải tiêu chí duy nhất

Một pure helper có thể đáng tồn tại dù chỉ được gọi ở **một nơi**, vì nó mang tên của một luật nghiệp vụ phức tạp và có test riêng. Ngược lại, một helper ba dòng được dùng ba lần nhưng có tên mơ hồ và phụ thuộc ẩn chưa chắc là abstraction tốt.

### 4.4. Tránh chia hàm ở “đường nối kỹ thuật” vô nghĩa

```java
static Stream<Product> openStream(List<Product> items) {
    return items.stream();
}

static Stream<Product> applyFilter(
        Stream<Product> stream, Predicate<Product> p) {
    return stream.filter(p);
}
```

Nếu các wrapper chỉ đổi tên thao tác chuẩn của Stream mà không thêm hợp đồng, chúng làm người đọc phải nhảy qua nhiều lớp code. Hãy trích hàm ở **ranh giới ngữ nghĩa**, không tách mọi lời gọi thư viện thành một phương thức mới.

## 5. Khi nào giữ lambda inline?

Lambda ngắn đặt ngay gần nơi dùng có thể truyền đạt thông tin rất nhanh:

```java
cards.sort(
        Comparator.comparing(Card::sku));
```

Không cần tạo `sortCardsBySkuComparatorFactory` nếu ordering chỉ là một dòng dễ hiểu và không có chính sách đặc biệt.

### 5.1. Tín hiệu nên giữ inline

- Phép biến đổi dễ đọc một lần nhìn: `x -> x * 2`.
- Không có ranh giới lỗi/validation độc lập.
- Không có tên nghiệp vụ cụ thể nào rõ hơn biểu thức.
- Không bị dùng lại ngoài ngữ cảnh hiện tại.
- Không phải callback chạy lại, chạy song song với shared state hoặc đọc I/O.

### 5.2. Tín hiệu nên tách

```java
.map(p -> new Card(
        p.sku(),
        p.name().trim(),
        Math.multiplyExact(
                (long) p.stock(), p.unitPriceCents())))
```

Mapper có nhiều quyết định: chọn field, chuẩn hóa tiêu đề, tính tiền có kiểm tra tràn và tạo output. `toCard` hoặc `createStockCard` có thể giúp đọc pipeline theo mục đích và test phép tính số học riêng.

### 5.3. Tránh tách quá sâu thành “súp helper”

Không nhất thiết cần:

```text
toCard
  -> getSku
  -> fetchName
  -> trimValue
  -> getStock
  -> getPrice
  -> multiplyValues
  -> createCard
```

Nếu `fetchName` thực chất chỉ là getter và `multiplyValues` chỉ là phép nhân không có luật gì riêng, số lượng hàm tăng mà **thông tin có ích không tăng**. Có thể giữ `toCard` làm một khối logic ngắn, đồng thời trích `calculateStockValueCents` nếu cần dùng lại hoặc kiểm tra overflow.

## 6. Pipeline dài: khi nào là vấn đề?

```java
List<Card> cards = products.stream()
        .filter(p -> p.active())
        .filter(p -> p.stock() >= policy.minStock())
        .map(p -> new StockFacts(
                p, calculateStockValueCents(p)))
        .filter(f -> f.valueCents() >= policy.minValueCents())
        .map(CatalogCompositionDemo::toCard)
        .sorted(byValueDescendingThenSku())
        .collect(Collectors.toList());
```

Đây là một pipeline **khá dài** nhưng vẫn có cấu trúc:

1. Lọc phần tử không đủ điều kiện rẻ và rõ.
2. Tính giá trị cho những phần tử cần dùng.
3. Áp điều kiện dựa trên giá trị đã tính.
4. Chuyển sang kiểu trình bày.
5. Sắp xếp và thu gom.

Pipeline này **không tự sai chỉ vì có nhiều dòng**. Điểm cần đánh giá là liệu các bước có tách rời được, có đặt tên rõ không, và thứ tự có đúng yêu cầu không.

### 6.1. Các dấu hiệu pipeline nên chia thành giai đoạn

- Người đọc cần cuộn màn hình nhiều lần để hiểu một expression.
- Có nhiều mức dữ liệu trung gian: `RawOrder → ValidatedOrder → PricedOrder → Receipt`.
- Một bước là I/O hoặc có chính sách exception khác các bước còn lại.
- Đoạn giữa được dùng lại hoặc có kiểm thử độc lập.
- Việc thay đổi một bước đòi hiểu toàn bộ chain.
- Những lambda lồng nhau đẩy mức indentation quá sâu.
- Code dùng `peek`/shared mutable accumulator để “đưa thông tin” sang các bước sau.

### 6.2. Nhóm theo giai đoạn ngữ nghĩa

```text
Danh sách nguồn
      |
      v
   lựa chọn đầu vào           [eligible basics]
      |
      v
   tính facts                 [derive]
      |
      v
   áp chính sách cuối         [decide]
      |
      v
   chiếu ra kết quả           [project]
      |
      v
   sắp xếp/thu gom            [present]
```

Ta có thể đặt tên các **giai đoạn ổn định**, chẳng hạn `deriveStockFacts` hoặc `selectCatalogCards`, thay vì chia mọi `map`/`filter` thành helper rời rạc.

### 6.3. “Một pipeline” không nhất thiết “một statement”

Một phương thức có thể tách thành các biến trung gian nếu điều đó giúp debug:

```java
List<StockFacts> derived = products.stream()
        .filter(p -> eligibleByStatusAndStock(p, policy))
        .map(StockFacts::fromProduct)
        .collect(Collectors.toList());

List<Card> result = derived.stream()
        .filter(f -> meetsMinimumValue(f, policy))
        .map(this::toCard)
        .sorted(cardOrder)
        .collect(Collectors.toList());
```

Đổi lại, ta đã **vật hóa danh sách trung gian**, tạo thêm allocation/duyệt nguồn; đôi khi chấp nhận được vì giai đoạn cần quan sát, được dùng lại hoặc cần fault isolation. Nếu không có nhu cầu đó, một Stream pipeline duy nhất với named helper cũng có thể đủ rõ.

### 6.4. Không nên kéo dài pipeline bằng các bước giả

```java
.map(Function.identity())
.filter(x -> true)
.peek(x -> {})
```

Những bước này không bổ sung quy tắc nào. Chúng làm tăng gánh nặng đọc và có thể gây hiểu sai về side effect/lazy evaluation. Nếu cần chèn một điểm debug, dùng công cụ test/quan sát có chủ đích, không để lại “bước noop” trong pipeline production mà không có lý do.

## 7. Thiết kế giai đoạn trung gian bằng kiểu dữ liệu

Một khó khăn thường gặp khi xây pipeline là **bước sau cần dữ liệu vừa tính ở bước trước**. Nếu chỉ dùng `Product` và `Card`, ta dễ phải tính lại số tiền hoặc chèn trạng thái mutable để mang kết quả qua các stage.

Giả sử ta cần:

- Lọc sản phẩm đang bán và đủ tồn kho.
- Tính `stockValueCents = stock × unitPriceCents`.
- Giữ sản phẩm có giá trị tồn kho ít nhất bằng một ngưỡng.
- Tạo `Card` hiển thị SKU, tên chuẩn hóa và giá trị tồn kho.
- Sắp xếp giá trị giảm dần; nếu bằng nhau, SKU tăng dần.

Một kiểu trung gian mang ý nghĩa:

```java
final class StockFacts {
    final Product product;
    final long stockValueCents;

    StockFacts(Product product, long stockValueCents) {
        this.product = product;
        this.stockValueCents = stockValueCents;
    }
}
```

Ví dụ trên chỉ mô tả cấu trúc; chương trình đầy đủ ở phần 9 sẽ dùng **lớp bất biến, validate input và factory tính toán**. Kiểu `StockFacts` giúp các bước sau có **tên cho số tiền đã tính**, tránh nhầm giữa đơn giá và tổng giá trị tồn.

### 7.1. Pipeline có các đoạn đọc như một câu

```java
return products.stream()
        .filter(p -> eligibleByStatusAndStock(p, policy))
        .map(StockFacts::fromProduct)
        .filter(f -> meetsMinimumValue(f, policy))
        .map(CatalogCompositionDemo::toCard)
        .sorted(CARD_ORDER)
        .collect(Collectors.toList());
```

`CatalogCompositionDemo` và `CARD_ORDER` là những tên của ví dụ hoàn chỉnh ở phần 9. Tên các bước thể hiện logic:

**Lọc rẻ → tính facts → lọc theo facts → dựng thẻ → sắp xếp.**

### 7.2. Vì sao không tính giá trị tồn trong cả `filter` và `map`?

```java
// Bất lợi nếu phép tính nặng hoặc có chính sách lỗi riêng.
.filter(p -> calculateStockValueCents(p)
        >= policy.minValueCents())
.map(p -> new Card(
        p.sku(), p.name().trim(),
        calculateStockValueCents(p)))
```

Phép tính bị lặp cho mỗi sản phẩm được giữ. Nếu phép tính thuần khiết, lặp lại có thể vẫn **đúng về giá trị** nhưng tốn thời gian; nếu bên trong có I/O, lần tính lại còn có thể cho kết quả khác nhau. Kiểu `StockFacts` giúp **tính một lần, dùng ở nhiều bước**.

### 7.3. Nhưng đừng tạo kiểu trung gian cho mọi primitive

`StockFacts` hữu ích vì gom dữ kiện nghiệp vụ có ý nghĩa. Nếu mỗi `map(x -> x + 1)` đều phải trả `IncrementedNumberContext`, ta đang tạo nhiều abstraction mà không tăng khả năng suy luận.

Tiêu chí nên là **lợi ích ngữ nghĩa**, không phải mọi phép biến đổi đều cần một type.

### 7.4. Kiểu trung gian giúp phát hiện thay đổi hợp đồng

Nếu chính sách sau này yêu cầu **giá trị tồn kho sau khi trừ số hàng đã giữ chỗ**, `StockFacts` có thể được mở rộng thành các trường `availableStock`, `reservedStock` và `stockValueCents` với invariant rõ. Bước chọn thẻ sử dụng đúng dữ kiện đã suy ra, thay vì tự áp công thức ở nhiều nơi.

Tuy nhiên, không nên thêm sẵn hàng chục trường “phòng khi tương lai cần”; thêm dữ liệu khi có yêu cầu cụ thể và test đi kèm.

## 8. Đừng để pipeline che việc xử lý lỗi và dữ liệu thiếu

Một pipeline ngắn có thể đánh mất lý do thất bại:

```java
products.stream()
        .map(this::parse)
        .filter(Objects::nonNull)
        .map(this::toCard)
        .collect(Collectors.toList());
```

Nếu `parse` trả `null` cho dòng sai, `filter` chỉ âm thầm bỏ dòng. Trong một báo cáo quản trị, điều đó có thể khiến **thiếu hàng hóa mà không có cảnh báo**.

### 8.1. Tách “kiểm tra dữ liệu” và “quy tắc lựa chọn”

Hai quyết định không giống nhau:

| Câu hỏi | Ví dụ | Kết quả phù hợp |
|---|---|---|
| Dữ liệu có hợp lệ để đưa vào domain không? | SKU rỗng, giá âm | Validation error hoặc exception đúng ranh giới |
| Sản phẩm hợp lệ có được hiển thị không? | Inactive, tồn kho dưới ngưỡng | `false` hoặc `Rejected(reason)` theo nghiệp vụ |

Không nên dùng một `Predicate<Product> isValid` gộp cả **dòng CSV lỗi** với **sản phẩm không đủ điều kiện hiển thị**, trừ khi hợp đồng thực sự cho phép mất các dòng ấy.

### 8.2. Dạng tổng quát của pipeline có lỗi

```text
Raw input
    |
    v
parse / validate
    |
    +---- Valid(Product) ---> filter business rules ---> project
    |
    +---- Invalid(Error) -----------------------------> error report
```

Một kiểu `Result<Product,ValidationError>` hoặc một danh sách kết quả có nhãn có thể giúp giữ lỗi; **Result không phải generic type chuẩn Java 8**. Hệ thống tự định nghĩa hoặc dùng thư viện phù hợp.

### 8.3. Không bắt exception tùy tiện trong `map` rồi trả giá trị giả

```java
.map(p -> {
    try {
        return calculate(p);
    } catch (RuntimeException e) {
        return 0L; // Sai nếu 0 là giá trị hợp lệ.
    }
})
```

Đoạn này đánh đồng tính toán thành công bằng 0 với lỗi, đồng thời có thể che lỗi lập trình. Nếu hàm số học có thể tràn, hãy **công bố chính sách**: ném exception có nghĩa, trả Result lỗi, hoặc thay kiểu số. Đừng làm pipeline ngắn hơn bằng cách giấu thông tin thất bại.

### 8.4. `Optional` phù hợp với thiếu giá trị, không phải mọi thất bại

`Optional.empty()` có thể diễn đạt “không tìm thấy dữ liệu” khi đó là trạng thái hợp lệ. Nhưng nếu repository timeout, đổi timeout thành empty làm sai ý nghĩa. Nếu nghiệp vụ cần **lý do từ chối**, một `Rejected(reason)` rõ hơn việc trả empty rồi để caller tự đoán.

### 8.5. Functional composition cần một chiến lược lỗi nhất quán

Với một pipeline, nên biết:

1. Lỗi validation của nguồn được báo ra sao?
2. Lỗi tính toán như overflow được lan truyền hay tích lũy?
3. Lỗi I/O xảy ra ở shell hay bên trong callback?
4. Nếu cần trả nhiều lỗi, có phải **thu thập tất cả** thay vì dừng ở lỗi đầu tiên?
5. Nếu một phần tử bị lỗi, có tiếp tục các phần tử khác không?

Đây là những câu hỏi cần được trả lời trước khi chọn `map`/`flatMap`/`filter` hay viết thêm một helper.

## 9. Chương trình Java 8 hoàn chỉnh: ba cách biểu diễn cùng quy tắc

Tạo **một tệp `CatalogCompositionDemo.java`** và đặt toàn bộ mã dưới đây vào tệp. Không cần thư viện ngoài. Ví dụ dùng ba cách triển khai:

- **`selectWithLoop`**: vòng lặp dễ theo dõi, là phương án tham chiếu.
- **`selectInline`**: Stream với điều kiện và phép tạo object viết trực tiếp trong callback.
- **`selectBalanced`**: Stream với những helper và kiểu trung gian có ý nghĩa nghiệp vụ.

Ba cách phải có **cùng đầu ra và cùng chính sách lỗi** trên miền đầu vào đã quy định.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

public final class CatalogCompositionDemo {
    private CatalogCompositionDemo() {}

    static final class Product {
        private final String sku;
        private final String name;
        private final boolean active;
        private final int stock;
        private final long unitPriceCents;

        Product(
                String sku, String name, boolean active,
                int stock, long unitPriceCents
        ) {
            this.sku = Objects.requireNonNull(sku, "sku");
            this.name = Objects.requireNonNull(name, "name");
            if (sku.trim().isEmpty()
                    || name.trim().isEmpty()
                    || stock < 0
                    || unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid Product");
            }
            this.active = active;
            this.stock = stock;
            this.unitPriceCents = unitPriceCents;
        }

        String sku() { return sku; }
        String name() { return name; }
        boolean active() { return active; }
        int stock() { return stock; }
        long unitPriceCents() { return unitPriceCents; }
    }

    static final class ListingPolicy {
        private final int minStock;
        private final long minValueCents;

        ListingPolicy(int minStock, long minValueCents) {
            if (minStock <= 0 || minValueCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid ListingPolicy");
            }
            this.minStock = minStock;
            this.minValueCents = minValueCents;
        }

        int minStock() { return minStock; }
        long minValueCents() { return minValueCents; }
    }

    // Kiểu trung gian mô tả dữ kiện đã tính, không chứa I/O.
    static final class StockFacts {
        private final Product product;
        private final long stockValueCents;

        private StockFacts(Product product, long valueCents) {
            this.product = Objects.requireNonNull(product);
            if (valueCents < 0L) {
                throw new IllegalArgumentException(
                        "Negative stock value");
            }
            this.stockValueCents = valueCents;
        }

        static StockFacts fromProduct(Product product) {
            Objects.requireNonNull(product, "product");
            long value = Math.multiplyExact(
                    (long) product.stock(),
                    product.unitPriceCents());
            return new StockFacts(product, value);
        }

        Product product() { return product; }
        long stockValueCents() { return stockValueCents; }
    }

    static final class Card {
        private final String sku;
        private final String title;
        private final long stockValueCents;

        Card(String sku, String title, long stockValueCents) {
            this.sku = Objects.requireNonNull(sku, "sku");
            this.title = Objects.requireNonNull(title, "title");
            if (stockValueCents < 0L) {
                throw new IllegalArgumentException(
                        "Negative value");
            }
            this.stockValueCents = stockValueCents;
        }

        String sku() { return sku; }
        String title() { return title; }
        long stockValueCents() { return stockValueCents; }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Card)) return false;
            Card that = (Card) other;
            return stockValueCents == that.stockValueCents
                    && sku.equals(that.sku)
                    && title.equals(that.title);
        }

        @Override
        public int hashCode() {
            return Objects.hash(sku, title, stockValueCents);
        }

        @Override
        public String toString() {
            return "Card(" + sku + ", " + title
                    + ", " + stockValueCents + ")";
        }
    }

    // Ordering theo nghiệp vụ: giá trị giảm, SKU tăng.
    private static final Comparator<Card> CARD_ORDER =
            Comparator.comparingLong(Card::stockValueCents)
                    .reversed()
                    .thenComparing(Card::sku);

    // Helper 1: chính sách lọc có thể áp trước phép nhân.
    static boolean eligibleByStatusAndStock(
            Product product, ListingPolicy policy
    ) {
        Objects.requireNonNull(product, "product");
        Objects.requireNonNull(policy, "policy");
        return product.active()
                && product.stock() >= policy.minStock();
    }

    // Helper 2: xét dữ kiện đã tính thay vì nhân lần nữa.
    static boolean meetsMinimumValue(
            StockFacts facts, ListingPolicy policy
    ) {
        Objects.requireNonNull(facts, "facts");
        Objects.requireNonNull(policy, "policy");
        return facts.stockValueCents()
                >= policy.minValueCents();
    }

    // Helper 3: chỉ chuyển một StockFacts thành Card.
    static Card toCard(StockFacts facts) {
        Objects.requireNonNull(facts, "facts");
        Product product = facts.product();
        return new Card(
                product.sku(),
                product.name().trim(),
                facts.stockValueCents()
        );
    }

    // Phương án 1: vòng lặp tuần tự rõ ràng.
    static List<Card> selectWithLoop(
            List<Product> source, ListingPolicy policy
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(policy, "policy");

        List<Card> cards = new ArrayList<>();
        for (Product product : source) {
            if (!product.active()
                    || product.stock() < policy.minStock()) {
                continue;
            }

            long stockValue = Math.multiplyExact(
                    (long) product.stock(),
                    product.unitPriceCents());
            if (stockValue < policy.minValueCents()) {
                continue;
            }
            cards.add(new Card(
                    product.sku(),
                    product.name().trim(),
                    stockValue
            ));
        }
        cards.sort(CARD_ORDER);
        return Collections.unmodifiableList(cards);
    }

    // Phương án 2: pipeline inline, tương đương về ngữ nghĩa.
    static List<Card> selectInline(
            List<Product> source, ListingPolicy policy
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(policy, "policy");

        List<Card> cards = source.stream()
                .filter(p -> p.active()
                        && p.stock() >= policy.minStock())
                .map(p -> new StockFacts(
                        p,
                        Math.multiplyExact(
                                (long) p.stock(),
                                p.unitPriceCents()
                        )
                ))
                .filter(f -> f.stockValueCents()
                        >= policy.minValueCents())
                .map(f -> new Card(
                        f.product().sku(),
                        f.product().name().trim(),
                        f.stockValueCents()
                ))
                .sorted(CARD_ORDER)
                .collect(Collectors.toList());

        return Collections.unmodifiableList(
                new ArrayList<>(cards));
    }

    // Phương án 3: pipeline với ranh giới có tên.
    static List<Card> selectBalanced(
            List<Product> source, ListingPolicy policy
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(policy, "policy");

        List<Card> cards = source.stream()
                .filter(p -> eligibleByStatusAndStock(p, policy))
                .map(StockFacts::fromProduct)
                .filter(f -> meetsMinimumValue(f, policy))
                .map(CatalogCompositionDemo::toCard)
                .sorted(CARD_ORDER)
                .collect(Collectors.toList());

        return Collections.unmodifiableList(
                new ArrayList<>(cards));
    }

    static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    static void checkEquals(
            Object expected, Object actual, String label
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                    label + ": expected " + expected
                            + " but got " + actual);
        }
    }

    public static void main(String[] args) {
        ListingPolicy policy = new ListingPolicy(
                2, 3_000L);

        List<Product> products = Arrays.asList(
                new Product("PR-01", "  Sổ tay  ",
                        true, 4, 1_200L),
                new Product("PR-02", "Bút chì",
                        true, 1, 500L),
                new Product("PR-03", "Bình nước",
                        false, 8, 7_000L),
                new Product("PR-04", "  Túi vải",
                        true, 3, 6_500L),
                new Product("PR-05", "Dây đeo",
                        true, 2, 600L),
                new Product("PR-06", "Hộp giấy",
                        true, 2, 2_400L)
        );

        // Expected thủ công để không dùng chính helper
        // đang kiểm tra làm oracle.
        List<Card> expected = Arrays.asList(
                new Card("PR-04", "Túi vải", 19_500L),
                new Card("PR-01", "Sổ tay", 4_800L),
                new Card("PR-06", "Hộp giấy", 4_800L)
        );

        List<Card> loop = selectWithLoop(products, policy);
        List<Card> inline = selectInline(products, policy);
        List<Card> balanced = selectBalanced(products, policy);

        checkEquals(expected, loop, "Loop");
        checkEquals(expected, inline, "Inline");
        checkEquals(expected, balanced, "Balanced");
        checkEquals(loop, balanced, "Equivalent results");

        // Tồn kho và giá trị đúng bằng ngưỡng được giữ.
        Product boundary = new Product(
                "PR-07", "  Đúng ngưỡng  ",
                true, 2, 1_500L);
        checkEquals(
                Arrays.asList(
                        new Card("PR-07", "Đúng ngưỡng", 3_000L)),
                selectBalanced(Arrays.asList(boundary), policy),
                "Boundary"
        );

        // Nguồn rỗng và không có phần tử hợp lệ.
        checkEquals(Collections.emptyList(),
                selectBalanced(
                        Collections.<Product>emptyList(), policy),
                "Empty");
        checkEquals(Collections.emptyList(),
                selectBalanced(Arrays.asList(products.get(1)), policy),
                "All filtered out");

        // Lọc inactive TRƯỚC khi phép nhân có thể tràn.
        Product excludedOverflow = new Product(
                "PR-X", "Ngừng bán", false,
                Integer.MAX_VALUE, Long.MAX_VALUE);
        checkEquals(Collections.emptyList(),
                selectBalanced(
                        Arrays.asList(excludedOverflow), policy),
                "Short-circuit before deriving");

        // Nếu được chọn qua bước lọc đầu, tràn phải báo lỗi.
        Product includedOverflow = new Product(
                "PR-Y", "Tràn giá trị", true,
                2, Long.MAX_VALUE);
        boolean overflowReported = false;
        try {
            selectBalanced(Arrays.asList(includedOverflow), policy);
        } catch (ArithmeticException expectedOverflow) {
            overflowReported = true;
        }
        check(overflowReported, "Overflow contract");

        // Kết quả cũ không đổi nếu caller sửa danh sách nguồn
        // SAU khi tính xong.
        List<Product> mutableSource = new ArrayList<>(products);
        List<Card> snapshot = selectBalanced(mutableSource, policy);
        mutableSource.clear();
        checkEquals(expected, snapshot, "Snapshot result");

        // Không sửa được danh sách kết quả từ API này.
        boolean unmodifiable = false;
        try {
            snapshot.add(new Card("X", "X", 0L));
        } catch (UnsupportedOperationException expectedError) {
            unmodifiable = true;
        }
        check(unmodifiable, "Unmodifiable result");

        // Cùng đầu vào bất biến cho cùng giá trị kết quả.
        checkEquals(
                balanced,
                selectBalanced(products, policy),
                "Repeatability");

        System.out.println(
                "PASS: composition balance; cards=" + balanced);
    }
}
```

### 9.1. Cách chạy

Với JDK 8 hoặc phiên bản mới hơn:

```bash
javac -encoding UTF-8 CatalogCompositionDemo.java
java CatalogCompositionDemo
```

Đầu ra mong đợi:

```text
PASS: composition balance; cards=[Card(PR-04, Túi vải, 19500), Card(PR-01, Sổ tay, 4800), Card(PR-06, Hộp giấy, 4800)]
```

Chương trình dùng **một lớp public**, không cần file Java bổ sung. Các lớp lồng và phương thức được định nghĩa đầy đủ trong cùng tệp. Dòng `System.out.println` chỉ nằm trong `main` để báo kết quả test, không thuộc pure pipeline.

### 9.2. Ba cách triển khai có ưu điểm gì?

| Cách | Ưu điểm | Đánh đổi |
|---|---|---|
| Vòng lặp | Thứ tự kiểm tra và nhánh `continue` rất rõ, dễ đặt breakpoint | Cần quản lý accumulator và bộ sắp xếp |
| Inline Stream | Tất cả thao tác nằm ở một chỗ, dễ thấy hình dạng luồng dữ liệu | Mapper dài và lặp truy cập field; thay đổi có thể khó review |
| Balanced Stream | Pipeline giống mô tả nghiệp vụ, phép tính có nơi kiểm thử riêng | Người đọc cần hiểu một số helper/kiểu trung gian |

Không có bảng xếp hạng hiệu năng hay độ dễ đọc chung cho mọi nhóm. Bài chọn **balanced** vì các helper tương ứng với **quy tắc có tên**; nếu phép tính thật đơn giản hơn, inline hoặc vòng lặp có thể hợp lý.

### 9.3. Thứ tự của pipeline là một phần của hợp đồng

Hai bộ lọc đầu tiên chỉ đọc status và stock, rồi mới tính giá trị tồn kho. Với sản phẩm inactive có lượng/giá cực lớn, ta **không thực hiện phép nhân có thể tràn**.

Nếu chuyển `map(StockFacts::fromProduct)` lên trước `filter(status/stock)`, ta có thể tạo `ArithmeticException` ở phần tử vốn phải bị bỏ. Vì vậy không được chỉ nhìn kết quả trên dữ liệu thường rồi tuyên bố hai pipeline luôn tương đương.

### 9.4. Comparator diễn đạt luật xếp hạng

`Comparator.comparingLong(Card::stockValueCents).reversed().thenComparing(Card::sku)` nghĩa là:

1. Xếp giá trị tồn **giảm dần**.
2. Nếu bằng nhau, SKU xếp **tăng dần** theo thứ tự tự nhiên `String`.

Không so sánh tiền bằng phép trừ như `(int)(b.value-a.value)` vì có thể **tràn/thu hẹp kiểu**, gây comparator không nhất quán. `Comparator.comparingLong` tránh lỗi đó.

### 9.5. Vì sao dùng `StockFacts` thay vì tính lại?

`StockFacts` giữ `Product` bất biến và `stockValueCents` đã tính. Predicate sau chỉ so sánh số tiền, mapper cuối tạo Card từ số đã tính. Cách này vừa **đặt tên một giai đoạn** vừa tránh lặp phép nhân.

Không nên suy rằng mọi kiểu trung gian đều phải materialize thành List: trong Stream tuần tự, `StockFacts` được tạo để chuyển phần tử qua các stage khi terminal operation tiêu thụ, và **không có List trung gian riêng** ở giữa `map` và `filter`.

### 9.6. Tính thuần khiết với local mutation

`selectWithLoop` tạo List cục bộ và gọi `add`/`sort`. Nó không sửa `source` hay trạng thái ngoài và trả List mới được bảo vệ. Với các input immutable và không có alias mutable rò ra, hành vi vẫn có thể được suy luận như một phép biến đổi theo giá trị.

**FP không bắt buộc xóa mọi từ khóa `for` hoặc mọi biến local mutable.**

### 9.7. `Collections.unmodifiableList` có giới hạn

Wrapper ngăn caller sửa danh sách **qua reference trả về**. Ở ví dụ này, danh sách bên dưới là bản mới và phần tử `Card` cũng bất biến, nên dữ liệu kết quả ổn định. Với phần tử mutable, wrapper **không tự tạo deep immutability**; với source bị sửa **đồng thời trong lúc duyệt**, chương trình chưa cung cấp snapshot nguyên tử.

### 9.8. Tính đúng khác biên dịch và benchmark

Chương trình chứa nhiều kiểm tra có tính quyết định, nhưng **không** đo tốc độ hoặc chứng minh mọi lịch chạy song song đúng. Khi một chương trình được đưa vào production, cần thêm test tích hợp cho dữ liệu đầu vào, logging, lỗi và version của chính sách, tùy miền ứng dụng.

## 10. Đặt tên cho cả một pipeline khi nào?

Nếu một pipeline trả kết quả có ý nghĩa nghiệp vụ, một **hàm cấp cao** có thể gom nó:

```java
static List<Card> selectCatalogCards(
        List<Product> source,
        ListingPolicy policy
) {
    return source.stream()
            .filter(p -> eligibleByStatusAndStock(p, policy))
            .map(StockFacts::fromProduct)
            .filter(f -> meetsMinimumValue(f, policy))
            .map(CatalogCompositionDemo::toCard)
            .sorted(CARD_ORDER)
            .collect(Collectors.toList());
}
```

Đây là **hình dạng minh họa** của helper đã triển khai trong phần 9; nếu API hứa kết quả không sửa được thì phải giữ bước bảo vệ như `selectBalanced` đầy đủ.

### 10.1. Tên cấp cao giữ ý nghĩa ổn định trước thay đổi nội bộ

`selectCatalogCards` thể hiện **ý định tạo danh mục hiển thị**. Nếu sau này chính sách cần thêm loại hàng được phép hiển thị, người gọi không cần biết pipeline nội bộ có bao nhiêu bước. Đây là một lợi ích của abstraction: **ổn định hợp đồng bên ngoài, cho phép tiến hóa cách triển khai**.

### 10.2. Nhưng đừng dùng `processCatalog` khi không rõ kết quả

Tên `process` thường che:

- Có đọc I/O không?
- Có làm thay đổi trạng thái tồn kho không?
- Kết quả trả về là gì?
- Xử lý những luật nào?

Tên `selectCatalogCards` + chữ ký `List<Product>,ListingPolicy → List<Card>` giúp hiểu hơn nhiều. Nếu hàm thật vừa đọc database vừa cập nhật inventory, tên và vị trí trong **imperative shell** phải diễn đạt trách nhiệm đó.

### 10.3. Giai đoạn nên có đầu vào/đầu ra riêng

```text
filterEligibleProducts:
  List<Product> × Policy -> List<Product>

deriveStockFacts:
  Product -> StockFacts

projectCatalogCard:
  StockFacts -> Card

selectCatalogCards:
  List<Product> × Policy -> List<Card>
```

Không phải mọi giai đoạn đều cần **vật hóa `List`**. Nếu helper dùng để biểu diễn phép biến đổi **một phần tử**, một `Product → StockFacts` đủ; nếu giai đoạn cần sort/group/toàn bộ nguồn, hàm nhận danh sách có thể phù hợp.

### 10.4. Cân nhắc tầng trừu tượng

Trong một phương thức, nên cố giữ các bước gần cùng mức ý nghĩa:

```java
// Cùng mức nghiệp vụ:
validateRequest(request);
Decision decision = decideQuote(request, policy);
return renderDecision(decision);
```

Ngược lại:

```java
// Trộn mức nghiệp vụ với chi tiết byte/HTTP.
validateRequest(request);
String code = request.code().substring(0, 3);
socket.write(bytes);
Decision decision = decideQuote(request, policy);
```

Đoạn sau nhảy từ policy sang substring rồi socket, khiến người đọc phải chuyển mô hình suy nghĩ liên tục. Tách I/O và mã hóa thành adapter có trách nhiệm rõ thường cải thiện thiết kế nhiều hơn việc tách thêm một `String::trim`.

## 11. Chiến lược đặt tên theo bản đồ dữ liệu

Một pipeline dễ hiểu có thể được phác trên giấy trước khi code:

```text
Product
  -- eligibleByStatusAndStock(Product,Policy) --> boolean
  -- StockFacts.fromProduct(Product) ----------> StockFacts
  -- meetsMinimumValue(StockFacts,Policy) -----> boolean
  -- toCard(StockFacts) -----------------------> Card
  -- CARD_ORDER(Card,Card) --------------------> thứ tự
```

Nhìn từ bảng này, từng tên có một vai trò:

- `eligible...` và `meets...` là **predicate**, không phải action.
- `fromProduct` và `toCard` là **transformation** tạo giá trị mới.
- `CARD_ORDER` là **ordering policy**.
- `selectBalanced` là **pipeline cấp nghiệp vụ**.

### 11.1. Các tiền tố tên gợi ý nhưng không phải ngữ pháp cứng

| Loại hàm | Tên thường hữu ích | Cần tránh |
|---|---|---|
| Predicate | `is...`, `has...`, `meets...`, `can...` | `check` khi không rõ trả boolean/lỗi |
| Biến đổi | `to...`, `normalize...`, `project...` | `convert` nếu không nói sang gì |
| Tính toán | `calculate...`, `derive...` | `doCalculation` |
| Xây giá trị | `create...`, `from...`, `of...` | `get` nếu tạo mới làm thay đổi hợp đồng |
| Giai đoạn | `select...`, `build...`, `aggregate...` | `process`/`handle` không rõ nghĩa |
| I/O | `load...`, `save...`, `publish...` | `get...` che truy cập mạng nếu tên không nói đủ |

Trong Java, tên `get...` cũng thường là accessor; tránh dùng nó để che một phép ghi DB hoặc request mạng bất ngờ. Tuy nhiên, naming convention của từng dự án có thể khác; tiêu chí cuối là **caller hiểu hợp đồng**.

### 11.2. Đừng đưa chi tiết implementation vào tên khi nó có thể đổi

`filterProductsUsingStreams` buộc tên public API phụ thuộc cách triển khai Stream. Nếu sau này chuyển sang vòng lặp hoặc truy vấn SQL mà hành vi nghiệp vụ giữ nguyên, tên ấy không còn đúng.

`selectEligibleProducts` hoặc `selectCatalogCards` bền hơn nếu nó diễn đạt **đầu ra đã được cam kết**.

### 11.3. Tên quá rộng và tên quá hẹp

`calculate` quá rộng. `multiplyLongStockByLongUnitPriceWithExact` mô tả quá nhiều cơ chế. `calculateStockValueCents` cân bằng giữa **ý nghĩa** và **đơn vị**, trong khi implementation dùng `Math.multiplyExact` là chi tiết chính sách lỗi cần ghi trong tài liệu/test.

### 11.4. Đọc tên có thể phát hiện ranh giới sai

Nếu một phương thức có tên `calculateDiscount` lại gửi email và cập nhật quota, đó là dấu hiệu nó **gộp phép tính với tác dụng phụ**. Nếu `loadProducts` chỉ tạo danh sách hằng trong bộ nhớ, tên có thể khiến người đọc tưởng có I/O; cân nhắc `sampleProducts` hoặc `buildProducts` theo mục đích thật.

## 12. Hợp thành predicate: khi một tên tổng hợp tốt hơn nhiều phép lọc

Giả sử một sản phẩm cần thỏa ba điều kiện đơn giản:

```java
Predicate<Product> active = Product::active;
Predicate<Product> inStock =
        p -> p.stock() >= policy.minStock();
Predicate<Product> minimumPrice =
        p -> p.unitPriceCents() >= policy.minUnitPriceCents();

Predicate<Product> eligible =
        active.and(inStock).and(minimumPrice);
```

`Product`, `policy` và `minUnitPriceCents` thuộc ví dụ riêng, không nằm trong `ListingPolicy` của chương trình phần 9. Ở đây minh họa **cơ chế hợp thành**, không phải mã ghép vào sample đầy đủ.

### 12.1. Predicate composition giữ short-circuit

`Predicate.and` **không gọi predicate thứ hai** nếu predicate đầu trả false. Với callback thuần khiết, điều này giảm phép tính không cần thiết. Với callback có side effect, số lần side effect phụ thuộc giá trị và thứ tự điều kiện, khiến việc đổi thứ tự có thể thay đổi hành vi.

### 12.2. Một predicate có tên tổng hợp giúp tránh sai khác chính sách

```java
boolean eligibleForListing(Product product, Policy policy) {
    return product.active()
            && product.stock() >= policy.minStock()
            && product.unitPriceCents()
                    >= policy.minUnitPriceCents();
}
```

Nếu kiểm tra ba điều kiện ấy xuất hiện ở nhiều nơi, một helper có tên có thể giảm nguy cơ một nơi quên `active` hoặc dùng nhầm `>` thay `>=`. Điều này thường có giá trị hơn việc phải dùng `Predicate.and` chỉ vì thích FP.

### 12.3. Khi nào không ghép tất cả predicate?

Có những điều kiện phụ thuộc **trạng thái trung gian**. Ví dụ `meetsMinimumValue` cần `StockFacts` đã tính. Ta không thể ép mọi predicate thành `Predicate<Product>` nếu sẽ phải tính lại giá trị tồn kho hoặc che exception.

Hợp thành tốt không có nghĩa **xóa ranh giới kiểu**; nó là cách giữ đúng luồng thông tin và luật nghiệp vụ.

### 12.4. Trả boolean có đủ không?

Nếu nghiệp vụ yêu cầu “giải thích vì sao không được hiển thị”, `boolean eligibleForListing` có thể chưa đủ. Khi đó thiết kế:

```text
ListingDecision =
    Accepted(StockFacts)
  | Rejected(Reason)
```

phù hợp hơn, vì không đánh mất lý do. Đây là vấn đề **kiểu đầu ra**, không phải chiều dài pipeline. Đừng dùng một chuỗi dài `filter` rồi sau đó cố đoán điều kiện nào đã loại sản phẩm.

## 13. Hợp thành `map` và `flatMap`: làm rõ hình dạng đầu ra

Với `Function<A,B> f` và `Function<B,C> g`:

```java
Function<A, C> combined = f.andThen(g);
```

Nếu `f` trả về một container, như `Optional<B>`, thì `g` không thể được áp dụng như một `B → C` trực tiếp mà không **mở container theo cách có hợp đồng**.

### 13.1. `Optional.map` và `flatMap`

```java
Optional<String> maybeCode =
        Optional.of("  ab-12  ");

Optional<String> normalized =
        maybeCode.map(String::trim)
                .map(x -> x.toUpperCase(Locale.ROOT));
```

Khi mapper trả `Optional<String>`:

```java
static Optional<String> validateSku(String raw) {
    if (raw == null) return Optional.empty();
    String code = raw.trim().toUpperCase(Locale.ROOT);
    return code.matches("[A-Z0-9_-]+")
            ? Optional.of(code)
            : Optional.empty();
}

Optional<String> result =
        maybeCode.flatMap(raw -> validateSku(raw));
```

Trong snippet, `validateSku` cần được định nghĩa trong cùng phạm vi lớp với lời gọi lambda hoặc được gọi qua một tên lớp thích hợp. Đây là ví dụ độc lập để minh họa `Optional.flatMap`, **không có helper ấy trong chương trình hoàn chỉnh ở phần 9**.

`flatMap` giúp tránh `Optional<Optional<String>>`. Nhưng `Optional.empty()` **không cho biết lý do thất bại**. Với validation có thông điệp hoặc nhiều lỗi, một kiểu Result/Validation riêng có thể phù hợp hơn.

### 13.2. `Stream.flatMap` với quan hệ một-nhiều

```java
List<Order> orders = ...; // Nguồn giả định.

List<OrderLine> lines = orders.stream()
        .flatMap(order -> order.lines().stream())
        .collect(Collectors.toList());
```

`flatMap` diễn đạt **mỗi đơn có nhiều dòng**, biến dòng con thành một luồng phẳng. Nếu mục tiêu là “tính tổng mỗi đơn”, việc flatten tất cả dòng trước có thể **làm mất ranh giới đơn hàng**; khi đó nên map `Order → OrderTotal` rồi mới aggregate.

Một pipeline càng dài càng cần **giữ đúng hình dạng dữ liệu và ranh giới nhóm**; không phải mọi `flatMap` đều làm code tốt hơn.

### 13.3. Loại giá trị khác không tự được chuyển đổi

`Optional<T>`, `Stream<T>`, `List<T>` và `CompletableFuture<T>` có **hợp đồng khác nhau** về số phần tử, số lần tiêu thụ, thời điểm thực thi và lỗi. Dù cùng có `map` hoặc continuation, không thể thay thế tùy ý mà bỏ qua nghĩa của container.

### 13.4. Hợp thành có thể làm che thứ tự đánh giá

Một chuỗi `flatMap` trên monadic result thường **dừng khi gặp lỗi**, còn một validation theo kiểu applicative có thể **thu thập nhiều lỗi độc lập**. Cần chọn theo yêu cầu hiển thị lỗi; đừng viết pipeline ngắn rồi để hành vi fail-fast tình cờ quyết định trải nghiệm người dùng.

## 14. Lazy evaluation và ảnh hưởng tới cách đặt tên

Trong Java Stream, `filter`, `map` và một số phép biến đổi trung gian có tính **lazy**: chúng được mô tả khi xây pipeline và thực hiện khi terminal operation tiêu thụ.

```java
Stream<Integer> pipeline = numbers.stream()
        .filter(x -> x > 0)
        .map(x -> x * 2);

// Các callback chưa nhất thiết chạy tại đây.
List<Integer> values =
        pipeline.collect(Collectors.toList());
```

### 14.1. Một helper trả Stream không có cùng hợp đồng với helper trả List

```java
static Stream<Card> streamCards(...);
static List<Card> selectCards(...);
```

Hai chữ ký có ý nghĩa khác:

- `streamCards` có thể chỉ **tạo pipeline**, thực thi khi caller tiêu thụ, và một Stream chỉ nên dùng một lần.
- `selectCards` trả **List đã tính**, phù hợp khi caller cần tái sử dụng kết quả nhiều lần.

Nếu hàm tên `buildCards` nhưng thực tế trả Stream chưa tiêu thụ, người gọi có thể hiểu nhầm rằng công việc đã hoàn tất. Tên và kiểu trả về nên phản ánh **lifecycle kết quả**.

### 14.2. Đừng ẩn I/O trong Stream lười rồi đóng resource quá sớm

```java
// PHẢN VÍ DỤ theo ý tưởng:
Stream<Row> loadRows() {
    ResultSet rs = openResultSet();
    return streamFromResultSet(rs);
}
```

Nếu caller tiêu thụ Stream **sau khi connection/result set đã đóng**, pipeline lỗi; nếu quên đóng thì có thể rò tài nguyên. Với nguồn I/O lười, API cần **cơ chế ownership/close rõ**, và thường là một chức năng imperative shell chuyên trách.

### 14.3. Callback có side effect phá tính thay thế

```java
Stream<Product> filtered = products.stream()
        .filter(p -> {
            auditPort.record(p.sku());
            return p.active();
        });
```

`auditPort` là cổng I/O giả định. Đoạn này không ghi audit khi chỉ **khai báo** Stream; terminal operation có thể short-circuit hoặc tối ưu hóa số callback. Không dùng pipeline lười làm nơi bảo đảm **một event audit cho mỗi sản phẩm**.

### 14.4. Một nguồn Stream không phải List bất biến

Ngay cả khi `Product` bất biến, nếu `products` là collection mutable bị sửa trong lúc duyệt, các callback có thể quan sát nguồn không ổn định hoặc gặp `ConcurrentModificationException` tùy implementation. Trước khi dựa vào purity, cần một **snapshot hoặc ownership** phù hợp.

## 15. Chi phí của trừu tượng hóa: hàm nhỏ, lambda, object trung gian

Một số người muốn “giảm overhead” bằng cách dồn tất cả logic vào một lambda; người khác muốn mọi thao tác thành helper. Cả hai có thể tối ưu sai mục tiêu nếu không có dữ liệu đo.

### 15.1. Hàm nhỏ không tự gây chậm đáng kể

JVM JIT có thể inline nhiều phương thức nhỏ và tối ưu một số lambda/temporary objects, tùy implementation và workload. Không nên kết luận “thêm một helper là thêm một lần gọi đắt đỏ” từ số dòng source.

### 15.2. Kiểu trung gian có chi phí thật

`new StockFacts(product,value)` tạo một value object về mặt ngữ nghĩa. Runtime có thể tối ưu cấp phát trong một số trường hợp, nhưng không có lời hứa **zero allocation**. Nếu xử lý hàng triệu phần tử và StockFacts chỉ lưu một số dễ tính, có thể đo allocation và xem xét thuật toán khác.

### 15.3. Tái tính toán có thể đắt hơn việc mang một giá trị qua stage

Nếu `calculateStockValueCents` trở thành phép tính thuế/tỷ giá phức tạp, viết lại nó trong `filter` và `map` để tránh một object trung gian có thể **tăng tổng công việc**. Cần xét **độ nặng phép tính** lẫn chi phí object trung gian.

### 15.4. Materializing từng stage là một lựa chọn

```text
Stream pipeline một lần:
  Product -> filter -> StockFacts -> filter -> Card -> List

Hai List trung gian:
  Product -> List<StockFacts>
          -> List<FilteredFacts>
          -> List<Card>
```

Cách thứ hai có thể rõ hơn khi cần checkpoint, reuse, retry hoặc test riêng giai đoạn, nhưng có thể dùng nhiều bộ nhớ và tạo nhiều lượt duyệt. **Không vật hóa chỉ để mỗi stage có một biến tên đẹp** nếu người đọc đã hiểu pipeline.

### 15.5. Tối ưu nên bắt đầu từ đặc tả đúng

Khi benchmark, so sánh những implementation có cùng:

- Điều kiện lọc và dấu so sánh ở ranh giới.
- Kiểu số và chính sách overflow.
- Thứ tự sắp xếp/tie-breaker.
- Cách xử lý nguồn rỗng, trùng SKU, invalid input.
- Chính sách unmodifiable output.
- Mức độ đồng bộ và tác dụng phụ.

Một phiên bản nhanh hơn vì **bỏ mất các bước kiểm tra** không phải tối ưu tương đương.

### 15.6. Benchmark cần đo trên JVM đúng cách

Một lần `System.nanoTime()` khi vừa chạy code không đủ để kết luận. Với workload quan trọng, dùng benchmark có warm-up, nhiều lượt đo và dữ liệu đại diện (ví dụ JMH), đồng thời theo dõi allocation/GC và throughput/latency. Không đưa **độ dài pipeline** làm proxy trực tiếp cho hiệu năng.

## 16. Debug và quan sát khi pipeline trở nên dài

Pipeline nhiều bước có thể khó đặt breakpoint hơn vòng lặp:

```java
products.stream()
        .filter(this::isEligible)
        .map(this::derive)
        .filter(this::isValuable)
        .map(this::toCard)
        .collect(Collectors.toList());
```

### 16.1. Named helper là điểm đặt breakpoint

Khi `derive` là một phương thức có tên, ta có thể:

- Đặt breakpoint tại đầu hàm.
- Dùng debugger quan sát input.
- Chạy unit test trực tiếp cho một giá trị.
- Kiểm tra lỗi overflow hoặc invariant riêng.

Đó là lợi ích thực tế của việc trích hàm có ý nghĩa, không chỉ là thẩm mỹ.

### 16.2. Thêm một bước debug tạm có thể phù hợp

Trong môi trường debug, đôi khi `peek` giúp quan sát thứ tự và giá trị đang đi qua pipeline tuần tự. Nhưng **`peek` không được thiết kế như audit quan trọng**, callback có thể không chạy trong một số tối ưu hoặc short-circuit. Sau khi tìm lỗi, nên loại bỏ instrumentation không cần thiết hoặc chuyển thành một cơ chế observability có hợp đồng.

### 16.3. Test giai đoạn tốt hơn log mọi phần tử

Nếu nghi `meetsMinimumValue` sai:

```java
StockFacts facts = StockFacts.fromProduct(
        new Product("P", "Sổ tay", true, 2, 1_500L));

boolean accepted = meetsMinimumValue(
        facts, new ListingPolicy(2, 3_000L));

// accepted == true ở đúng ngưỡng 3000.
```

Đoạn minh họa dùng các lớp lồng trong `CatalogCompositionDemo`; trong test đặt bên ngoài cần dùng tên lớp bao ngoài hoặc chỉnh access. Bài test **tập trung vào điều kiện biên**, không cần chạy cả pipeline mới biết vì sao `>=` đúng.

### 16.4. Khi nào vòng lặp dễ đọc/debug hơn?

Nếu mỗi phần tử có nhiều nhánh lỗi, trạng thái điều khiển phức tạp hoặc yêu cầu dừng/lặp đặc biệt, một vòng lặp với helper thuần khiết có thể dễ theo dõi hơn. Đừng ép một đồ thị điều khiển phức tạp vào chuỗi `flatMap`/`peek` chỉ để không thấy `for`.

### 16.5. Chia giai đoạn phải giữ ý nghĩa thông tin

Khi sửa lỗi, đừng “tạm” chia pipeline thành `Set`/`Map` nếu nguồn có duplicate/order có ý nghĩa. Loại container trung gian thay đổi **ngữ nghĩa**: `Set` loại trùng, Map theo key có thể gộp hoặc ghi đè; `List` giữ số lần xuất hiện và thứ tự.

## 17. Refactor pipeline mà không thay đổi hành vi

Đưa lambda ra helper thường là một thao tác **đổi cấu trúc**, nhưng **đổi thứ tự** hoặc **thêm/bớt stage** có thể đổi cả kết quả, số lần gọi, exception và tác dụng phụ.

### 17.1. `filter` và `map` không hoán đổi tự do

```java
List<Integer> numbers = Arrays.asList(-3, 1, 4);

List<Integer> a = numbers.stream()
        .filter(x -> x > 0)
        .map(Math::abs)
        .collect(Collectors.toList());
// [1, 4].

List<Integer> b = numbers.stream()
        .map(Math::abs)
        .filter(x -> x > 0)
        .collect(Collectors.toList());
// [3, 1, 4].
```

Hai pipeline dùng **cùng các phép tính thuần khiết** nhưng khác thứ tự nên cho hai kết quả khác nhau. Không thể dùng “cả hai đều pure” để chứng minh hoán đổi.

### 17.2. `filter` và `limit` không hoán đổi tự do

```java
List<Integer> a = numbers.stream()
        .filter(x -> x > 0)
        .limit(1)
        .collect(Collectors.toList());
// [1].

List<Integer> b = numbers.stream()
        .limit(1)
        .filter(x -> x > 0)
        .collect(Collectors.toList());
// [] vì phần tử đầu là -3.
```

Một cách là “lấy phần tử hợp lệ đầu tiên”, cách khác là “chỉ xem phần tử đầu rồi quyết định có giữ không”. Đây là khác biệt nghiệp vụ rõ rệt.

### 17.3. `sorted` và `limit` làm thứ tự thành hợp đồng

```java
List<Integer> topTwo = numbers.stream()
        .sorted(Comparator.reverseOrder())
        .limit(2)
        .collect(Collectors.toList());
// [4, 1].
```

Nếu `limit(2)` chạy trước `sorted`, ta chỉ sắp xếp **hai phần tử đầu nguồn**: `[-3,1]` trở thành `[1,-3]`. Kết quả không còn là hai số lớn nhất toàn nguồn.

### 17.4. `map` có thể ném lỗi ở phần tử sẽ bị lọc

Trong bài mẫu, tính giá trị tồn dùng `Math.multiplyExact`. Nếu làm:

```java
products.stream()
        .map(StockFacts::fromProduct)
        .filter(f -> f.product().active())
```

ta có thể ném `ArithmeticException` ở sản phẩm **inactive**. Trong phiên bản thiết kế, ta lọc inactive trước khi thực hiện phép nhân có thể tràn. Đó là một bảo đảm về **thứ tự đánh giá**, không chỉ về danh sách kết quả khi mọi input bình thường.

### 17.5. `distinct` có thể loại dữ liệu hợp lệ

```java
products.stream()
        .distinct()
        .map(StockFacts::fromProduct)
```

`distinct` sử dụng equality của `Product`. Nếu nghiệp vụ cần giữ hai dòng riêng dù cùng SKU, việc thêm `distinct` sẽ làm mất số lần xuất hiện hoặc tạo hành vi khác với mong muốn. Không “tối ưu tránh trùng” khi chưa có đặc tả về duplicate.

### 17.6. Hợp thành mapper có thể giảm code nhưng chưa chắc tương đương khi có hiệu ứng

Với hàm thuần khiết `f:A→B`, `g:B→C`:

\[
\operatorname{map}(g,\operatorname{map}(f,xs))
=\operatorname{map}(g\circ f,xs).
\]

Nếu callback ghi log hoặc sửa trạng thái ngoài, các phép biến đổi của Stream có thể có khác biệt về **thời điểm/số lần gọi**, đặc biệt khi có short-circuit, tối ưu hóa, nguồn song song hoặc terminal operation đặc biệt. Muốn dùng luật để refactor tự tin, giữ callback stateless/non-interfering và không dựa vào side effect.

### 17.7. Bảng kiểm trước/sau refactor

| Cần giữ | Ví dụ kiểm tra |
|---|---|
| Tập và số lần xuất hiện | Không tự thêm `distinct` |
| Encounter order | Đổi `sorted` cần cùng comparator/tie-breaker |
| Trường hợp biên | `>=` so với `>` |
| Chính sách lỗi | `Math.multiplyExact` không thành `*` âm thầm tràn |
| Thứ tự xử lý có thể lỗi | Không tính trên phần tử đã phải bị loại |
| Tính bất biến | Không sửa Product nguồn trong mapper |
| Ranh giới I/O | Không đưa audit/database vào `peek` |
| Kiểu output | Không đổi `List` thành `Set` hoặc `Map` khi chưa được phép |
| Lazy vs eager | Không thay ý nghĩa thời điểm tiêu thụ mà caller dựa vào |
| Tính tương đương | So sánh với expected độc lập và các property |

## 18. Tách giai đoạn và xử lý tác dụng phụ

Một pipeline trong ứng dụng thực có thể bắt đầu bằng **đọc dữ liệu** và kết thúc bằng **ghi kết quả**:

```text
Repository (I/O)
      |
      v
List<Product> snapshot
      |
      v
selectCatalogCards(snapshot, policy)  <- pure core
      |
      v
List<Card> immutable
      |
      v
Publish / audit / HTTP response       <- imperative shell
```

### 18.1. Không trộn I/O vào mapper chỉ để pipeline “một mạch”

```java
// PHẢN VÍ DỤ: callback đọc DB theo từng phần tử.
products.stream()
        .map(p -> repository.loadCurrentPrice(p.sku()))
        .map(this::toCard)
        .collect(Collectors.toList());
```

`repository` và `toCard` là các thành phần giả định. Đoạn mã có thể làm nhiều request, phụ thuộc network, data consistency, retry, exception và scheduling. Nó không còn là một pure pipeline chỉ vì cú pháp giống Stream.

Nếu cần giá hiện tại từ DB, shell nên quyết định:

- Đọc **snapshot cùng version** cho cả batch hay đọc từng dòng?
- Có thể batch query để tránh N+1 calls không?
- Timeout/lỗi một dòng có làm fail cả batch không?
- Nếu giá thay đổi giữa các lần đọc, kết quả có còn nhất quán không?

Sau đó core nhận **dữ kiện đã có**, với hợp đồng về sự nhất quán của chúng.

### 18.2. Tên helper phải cho biết ranh giới hiệu ứng

`calculateStockValueCents` hứa tính từ input; `loadStockValueFromDatabase` báo rõ I/O. Nếu method `toCard` lại gửi email, người đọc không thể đoán từ tên và chữ ký. Đặt tên phù hợp và tách cổng hiệu ứng là cách làm thiết kế có thể review.

### 18.3. `peek` và `forEach` không phải bước thay thế `collect`

```java
List<Card> out = new ArrayList<>();
products.stream()
        .filter(p -> eligibleByStatusAndStock(p, policy))
        .map(StockFacts::fromProduct)
        .map(CatalogCompositionDemo::toCard)
        .forEach(out::add);
```

Đoạn này ghi vào một accumulator bên ngoài. Trong Stream tuần tự nó có thể xây đúng List ở một số trường hợp, nhưng:

- Mất tính biểu đạt rõ của phép **thu gom**.
- Dễ xảy ra race khi ai đó thay thành `parallelStream`.
- `forEach` song song không hứa encounter order.
- Dễ đưa side effect ra khỏi phạm vi cục bộ của pipeline.

`collect(Collectors.toList())` thông thường rõ hơn khi yêu cầu **trả danh sách**. Khi cần output có hợp đồng immutable, bảo vệ kết quả và phần tử theo đúng mức.

### 18.4. “Pure helper” có thể ném exception xác định

Một hàm `Math.multiplyExact` có thể ném exception với một input nhất định. Nó không làm I/O hay sửa trạng thái ngoài, nên **có thể được suy luận là một phép tính xác định nhưng partial** trên miền `long`. Vấn đề cần giải quyết là **hợp đồng lỗi**, không tự kết luận mọi hàm ném exception đều có side effect theo nghĩa nghiệp vụ.

Với API muốn dùng kết quả như giá trị, có thể mô hình `Result<StockFacts,OverflowError>` thay vì exception, nhưng kiểu Result cần được định nghĩa/thư viện hóa và có đánh đổi về boilerplate.

## 19. Chia helper theo khả năng thay đổi, không theo số dòng

Giả sử hệ thống thay đổi yêu cầu:

> Không dùng `stock` tổng, mà dùng **tồn kho khả dụng** = stock − reserved. Sản phẩm được hiển thị khi tồn kho khả dụng đạt ngưỡng; giá trị tồn cũng dựa trên tồn kho khả dụng.

Nếu code trước đây dồn logic:

```java
.filter(p -> p.stock() >= policy.minStock())
.map(p -> new Card(
        p.sku(), p.name().trim(),
        Math.multiplyExact(
                (long) p.stock(), p.unitPriceCents())))
```

ta phải sửa **cả điều kiện** lẫn **cách tính**, và có nguy cơ một nơi còn dùng stock cũ.

### 19.1. Một mô hình facts có ý nghĩa giúp sửa nhất quán

```text
ProductSnapshot:
   sku, name, stock, reserved, unitPrice

StockFacts:
   availableStock = stock - reserved
   availableValue = availableStock * unitPrice
```

Một helper `deriveAvailableStockFacts(product)` có thể đảm bảo:

- `reserved >= 0`.
- `reserved <= stock` hoặc trả validation error nếu dữ liệu sai.
- Trừ và nhân có kiểu số phù hợp.
- Predicate ngưỡng và mapper dùng **cùng availableStock**, không tự tính lại theo các công thức khác.

### 19.2. Tên có thể cần đổi khi ý nghĩa đổi

Nếu `calculateStockValueCents` giờ tính **chỉ số dựa trên available stock**, tên cũ có thể trở nên nhập nhằng. `calculateAvailableStockValueCents` rõ hơn, hoặc mô hình `StockFacts` có field định nghĩa đủ ngữ nghĩa. Đừng cố giữ tên cũ khi hợp đồng đã thay.

### 19.3. Đừng tạo abstraction “phòng thủ” quá sớm

Một thiết kế với `InventoryAvailabilityStrategyFactoryProvider` chỉ để gọi `stock - reserved` có thể nặng hơn lợi ích thật. Tách helper và kiểu theo **yêu cầu đang có**, sau đó mở rộng khi có chứng cứ về biến thể. Tái sử dụng giả định thường dẫn đến interface rỗng, nhiều adapter và logic phân tán.

### 19.4. Trường hợp khác: đổi đơn vị tiền hoặc quy tắc rounding

Nếu `unitPriceCents` trở thành `Money(currency,amount)` và có tỷ giá, helper `calculateStockValueCents` cần trở thành phép tính **theo đơn vị/currency** với conversion policy rõ. Pipeline cấp cao `selectCatalogCards` có thể giữ hình dạng, nhưng **chữ ký trung gian** phải công bố thêm Currency/RateSnapshot; không nên bí mật gọi live FX service trong mapper.

## 20. Review code: ba phiên bản nào dễ duy trì?

Khi review, hãy áp dụng bộ câu hỏi cho ba cách ở phần 9:

### 20.1. Với vòng lặp

- Các nhánh `continue` có phản ánh đúng **thứ tự điều kiện** không?
- Accumulator có được tạo mới trong mỗi lời gọi không?
- Có sửa source hay dùng shared mutable state không?
- Có test một phần tử đúng bằng ngưỡng không?
- Có thể trích helper cho luật số học/phép quyết định nếu trở nên phức tạp không?

### 20.2. Với pipeline inline

- Có lambda nào phải đọc hơn một lần mới hiểu không?
- Có tính cùng một giá trị ở hai stage không?
- Có tác dụng phụ hoặc state capture mutable nào bị che trong callback không?
- Có phải thao tác lọc rẻ nên xảy ra trước phép tính có thể tràn/đắt không?
- Việc sort có comparator/tie-breaker đúng nghiệp vụ không?

### 20.3. Với pipeline balanced

- Tên helper có phản ánh **luật** thay vì chỉ lặp tên API không?
- Các kiểu trung gian có cung cấp nghĩa mới hay chỉ thêm wrapper vô dụng?
- Người đọc có phải nhảy qua quá nhiều file để hiểu một quy tắc rất ngắn không?
- Helper có đơn nhiệm, input rõ và kiểm thử được không?
- Đường từ nguồn đến kết quả có đủ ít tầng abstraction để vẫn theo dõi được không?

### 20.4. Chọn dựa trên ngữ cảnh nhóm phát triển

Nếu nhóm quen vòng lặp và thuật toán có nhiều điều kiện rẽ nhánh, vòng lặp + pure helper có thể là lựa chọn tốt. Nếu code chủ yếu là lọc/biến đổi dữ liệu và nhóm quen Stream, pipeline balanced thường biểu đạt rõ. Nếu biến đổi chỉ có hai phép map ngắn, inline lambda có thể hợp lý.

Điểm chung cần giữ là **đúng hợp đồng, dễ kiểm thử, side effect rõ, không có phụ thuộc ẩn**.

### 20.5. Một bảng chấm điểm định tính

| Tiêu chí | Tự hỏi khi review |
|---|---|
| Tên | Không đọc implementation có hiểu ý định bước không? |
| Cohesion | Helper thực hiện một quy tắc có ý nghĩa không? |
| Coupling | Helper có cần biết repository, UI, cache không? |
| Ranh giới type | Các bước có dùng đúng domain object/snapshot không? |
| Chiều dài hợp lý | Có thể theo dõi toàn luồng mà không giữ quá nhiều thông tin trong đầu không? |
| Testability | Luật biên và tính toán có thể kiểm tra riêng không? |
| Điều kiện đặc biệt | Đúng khi rỗng, overflow, duplicate, bằng ngưỡng, lỗi không? |
| Tác dụng phụ | I/O và logging có nằm ở shell, không lẫn trong mapper không? |
| Hiệu năng | Có số liệu đo nếu cần tối ưu không? |

Không cần chấm theo công thức “10/10” để ép mọi class cùng cấu trúc. Dùng bảng để **giải thích quyết định**, không làm checklist máy móc.

## 21. Những phản mẫu thường gặp

### 21.1. Pipeline một dòng quá dày

```java
list.stream().filter(x -> x.ok() && x.a() > 3 && !x.b())
    .map(x -> new Result(x.id(), expensive(x), normalize(x)))
    .sorted((a,b) -> complexCompare(a,b))
    .collect(Collectors.toList());
```

Nếu từng phép `expensive` và `normalize` có lỗi/đơn vị/nhánh đặc biệt, người đọc không thấy. Hướng sửa: đặt tên cho **luật thực**, không cần tách từng getter.

### 21.2. Một helper cho mọi lời gọi thư viện

```java
openStream(list);
applyMap(stream);
applyFilter(stream);
performCollect(stream);
```

Hướng sửa: xóa wrapper kỹ thuật nếu không có contract khác API chuẩn; giữ helper ở ranh giới nghiệp vụ.

### 21.3. Tên tạo cảm giác đúng nhưng giấu I/O

```java
static boolean isEligible(Product p) {
    return remoteApi.currentStock(p.sku()) >= 2;
}
```

`isEligible` là tên predicate, nhưng implementation phụ thuộc mạng. Nếu design yêu cầu live stock, hãy đặt I/O ở shell, định nghĩa snapshot consistency và truyền `StockSnapshot`/`Policy` vào pure predicate.

### 21.4. State mutation để nối hai stage

```java
AtomicLong computed = new AtomicLong();

products.stream()
        .filter(p -> {
            computed.set(calculateStockValueCents(p));
            return computed.get() >= policy.minValueCents();
        })
        .map(p -> new Card(
                p.sku(), p.name().trim(), computed.get()));
```

Đây là **phản ví dụ**. `computed` giữ một giá trị dùng chung, không gắn với từng Product. Ngay cả khi chạy tuần tự, thiết kế phụ thuộc thứ tự callback; nếu chuyển sang parallel hoặc đổi pipeline, có thể dùng **giá trị từ sản phẩm khác**. Dùng `StockFacts` để **mang kết quả trung gian trong chính phần tử**.

### 21.5. Sửa input trong `map`

```java
.map(p -> {
    p.setName(p.name().trim());
    return p;
})
```

Nếu `Product` mutable, đoạn này đổi input. Lần gọi thứ hai có thể thấy dữ liệu khác hoặc caller bị ảnh hưởng. Hướng sửa: tạo **value object mới** cho kết quả, giữ source bất biến trong phạm vi phép tính.

### 21.6. Lạm dụng `Optional` để biến lỗi thành thiếu giá trị

```java
Optional<Card> maybeCard = ...;
```

`Optional` tốt khi có/không là hai trạng thái đủ nghĩa; nhưng `null`/empty không cho biết **SKU sai**, **giá âm**, **repository timeout** hay **không đủ điều kiện**. Khi cần lý do, thiết kế một nhánh Result/Decision có kiểu.

### 21.7. Materialize List ở mỗi stage không lý do

```java
List<Product> active = products.stream()
        .filter(Product::active)
        .collect(Collectors.toList());
List<Product> stocked = active.stream()
        .filter(p -> p.stock() >= policy.minStock())
        .collect(Collectors.toList());
```

Việc tách giúp debug nếu có checkpoint độc lập, nhưng có thêm List trung gian. Nếu chỉ vì không thích pipeline dài hơn hai dòng, việc tạo nhiều List có thể làm code lẫn hiệu năng xấu đi. Nên nhóm theo giai đoạn **có mục đích**.

### 21.8. Dùng `parallelStream` để “đơn giản hóa”

`parallelStream` không giảm độ phức tạp của quy tắc, mà thêm lịch thực thi/phân phối. Nếu callback có shared mutable state hoặc reduction không kết hợp đúng, kết quả có thể sai. Chỉ cân nhắc song song khi **đúng về ngữ nghĩa** và có lý do đo được.

## 22. Thực hành có hướng dẫn: chia lại một pipeline khó đọc

Giả sử bạn nhận một đoạn code cũ dùng trong danh mục:

```java
List<Card> cards = products.stream()
        .filter(p -> p.active() && p.stock() >= minStock)
        .filter(p -> p.stock() * p.unitPriceCents() >= minValue)
        .map(p -> new Card(
                p.sku(), p.name().trim(),
                p.stock() * p.unitPriceCents()))
        .sorted((a, b) -> (int) (
                b.stockValueCents() - a.stockValueCents()))
        .collect(Collectors.toList());
```

Đây là **phản ví dụ** cần refactor, không phải code khuyến nghị. Có các vấn đề:

- Phép nhân có thể **tràn số**; nếu `stock`/`unitPriceCents` có kiểu khác, phép nhân cũng có thể bị thực hiện ở kiểu quá hẹp.
- Phép nhân được tính **hai lần** trên sản phẩm giữ lại.
- Comparator dùng phép trừ rồi cast sang `int` có thể **tràn và mất tính đúng**.
- Ngưỡng `minStock`/`minValue` không có tên kiểu hoặc đơn vị rõ.
- Mapper inline khó test độc lập.
- Đầu ra không có hợp đồng mutability rõ.
- Không có test cho sản phẩm inactive giá cực lớn, đúng ngưỡng hoặc tie-breaker.

Hãy làm từng chặng, **không vội thêm nhiều abstraction**.

### 22.1. Chặng A — Viết lại hợp đồng nghiệp vụ

Viết bằng lời:

> Chỉ xét sản phẩm đang hoạt động có tồn kho tối thiểu. Tính giá trị tồn kho bằng phép nhân có kiểm tra tràn, giữ giá trị lớn hơn hoặc bằng ngưỡng, tạo thẻ từ mã và tên đã trim, sắp xếp giá trị giảm dần, cùng giá trị thì SKU tăng dần. Trả List mới mà caller không thể sửa qua API.

**Checkpoint:** câu mô tả có nói rõ `>=`, thứ tự lọc trước phép nhân và tie-breaker chưa?

### 22.2. Chặng B — Đặt tên các dữ kiện và ngưỡng

Thay các tham số `minStock`, `minValue` rời rạc bằng:

```java
final class ListingPolicy {
    final int minStock;
    final long minValueCents;
    // Constructor validate và getters.
}
```

Đây là khung ý tưởng; chương trình ở phần 9 đã triển khai đầy đủ. Nếu chính sách đến từ database/config, nên chụp nó **trước khi gọi core** thay vì để mỗi lambda đọc trạng thái live.

### 22.3. Chặng C — Trích đúng ba helper quan trọng

```java
static boolean eligibleByStatusAndStock(
        Product product, ListingPolicy policy);

static StockFacts deriveStockFacts(Product product);

static boolean meetsMinimumValue(
        StockFacts facts, ListingPolicy policy);

static Card toCard(StockFacts facts);
```

Đây là các **chữ ký**, không phải những method body đầy đủ; ý tưởng trích là:

- `eligible...` che một **quy tắc lựa chọn đầu vào**.
- `derive...` thực hiện **phép tính có chính sách tràn**.
- `meets...` áp **ngưỡng lên dữ kiện đã suy ra**.
- `toCard` chỉ tạo **giá trị kết quả**.

Không cần thêm `getSku`/`getStock`/`runMap` vì chúng không tạo ra một khái niệm nghiệp vụ mới.

### 22.4. Chặng D — Viết pipeline dễ đọc

```java
List<Card> cards = products.stream()
        .filter(p -> eligibleByStatusAndStock(p, policy))
        .map(StockFacts::fromProduct)
        .filter(f -> meetsMinimumValue(f, policy))
        .map(CatalogCompositionDemo::toCard)
        .sorted(CARD_ORDER)
        .collect(Collectors.toList());
```

Code có **sáu stage chính** nhưng mỗi stage có một vai trò rõ ràng. Không cần chia thành sáu phương thức trả Stream chỉ để pipeline “ngắn hơn”.

### 22.5. Chặng E — Test với expected độc lập

Không dùng chính `selectBalanced` để tính expected rồi so sánh với `selectBalanced`. Với dữ liệu mẫu ở phần 9, expected bằng tay:

```text
[
  Card(PR-04, "Túi vải", 19500),
  Card(PR-01, "Sổ tay", 4800),
  Card(PR-06, "Hộp giấy", 4800)
]
```

Kiểm tra cả **giá trị, số lượng và thứ tự**. Một test chỉ so sánh `size()==3` sẽ bỏ lọt lỗi sort và lỗi giá trị.

### 22.6. Chặng F — Đặt test ở ranh giới

| Trường hợp | Kỳ vọng |
|---|---|
| Nguồn rỗng | List rỗng |
| Sản phẩm inactive | Không xuất hiện |
| `stock = minStock − 1` | Bị loại trước phép tính giá trị |
| `stock = minStock` | Không bị loại chỉ vì bằng ngưỡng |
| `value = minValueCents − 1` | Bị loại |
| `value = minValueCents` | Được giữ nếu các điều kiện khác đúng |
| Giá trị tồn bằng nhau | Thứ tự theo SKU tăng |
| Nguồn có SKU trùng | Không tự loại trùng |
| Inactive + phép nhân sẽ tràn | Bị bỏ mà không nhân |
| Active/đủ stock + phép nhân tràn | Báo lỗi theo hợp đồng |
| Sửa List nguồn sau khi đã tính | Không đổi output trước đó |
| Gọi lại với cùng dữ liệu bất biến | Kết quả bằng nhau theo giá trị |

### 22.7. Chặng G — Đánh giá khả năng đọc sau khi refactor

Hãy trả lời:

- Người chưa mở implementation của helper có thể mô tả luồng dữ liệu không?
- Có helper nào chỉ trả thẳng từ getter mà không thêm ý nghĩa không?
- Nếu đổi `minValueCents` hoặc công thức tính tồn, có chỗ sửa rõ không?
- Có side effect nào bị đẩy vào lambda để tiết kiệm dòng không?
- Có một List trung gian nào không cần thiết không?
- Có thể dùng vòng lặp nếu nó dễ hơn với tình huống cụ thể không?

**Điều kiện đạt:** pipeline có tên rõ, test bảo vệ hợp đồng, và người review có thể giải thích vì sao từng helper tồn tại.

## 23. Kiểm thử phép hợp thành và các giả thiết thiết kế

Đặt test cho từng pure helper chưa đủ; phải test **cách hợp thành** vì lỗi thường xuất hiện ở **thứ tự gọi** hoặc **kiểu trung gian**.

### 23.1. Test luật hợp thành của `Function`

```java
Function<Integer, Integer> f = x -> x + 2;
Function<Integer, Integer> g = x -> x * 3;
Function<Integer, String> h = x -> Integer.toString(x);

int x = 5;
String left = f.andThen(g).andThen(h).apply(x);
String right = f.andThen(g.andThen(h)).apply(x);

if (!left.equals(right)) {
    throw new AssertionError("Associative composition");
}
```

Đây là **một ví dụ test luật** trên các hàm thuần khiết. Nó không chứng minh mọi callback do người dùng viết đều pure hoặc không ném exception. Với chương trình production, nên test trên các miền input quan trọng và phân tích code phụ thuộc trạng thái ngoài.

### 23.2. Test identity

```java
Function<Integer, Integer> square = x -> x * x;
Function<Integer, Integer> identity = Function.identity();

int value = 7;
int a = identity.andThen(square).apply(value);
int b = square.andThen(identity).apply(value);
int expected = square.apply(value);

if (a != expected || b != expected) {
    throw new AssertionError("Composition identity");
}
```

Với đầu vào nhỏ này, `square` không tràn. Trên số lớn, phép nhân `int` Java có thể tràn theo semantics của Java, nhưng phép test identity vẫn cần diễn đạt đúng miền số/hợp đồng.

### 23.3. Test thứ tự lọc/biến đổi

```java
List<Integer> numbers = Arrays.asList(-3, 1, 4);

List<Integer> afterFilter = numbers.stream()
        .filter(x -> x > 0)
        .map(Math::abs)
        .collect(Collectors.toList());

if (!afterFilter.equals(Arrays.asList(1, 4))) {
    throw new AssertionError("Filter-before-map order");
}
```

Nếu một người refactor đổi sang `map(Math::abs).filter(x -> x > 0)`, test sẽ đỏ; đó là điều mong muốn vì ý nghĩa đã đổi.

### 23.4. Test tính lặp lại theo giá trị

```java
List<Card> first =
        CatalogCompositionDemo.selectBalanced(products, policy);
List<Card> second =
        CatalogCompositionDemo.selectBalanced(products, policy);

if (!first.equals(second)) {
    throw new AssertionError("Deterministic result");
}
```

Ví dụ này cần `products` và `policy` là dữ liệu bất biến/ổn định; `Card.equals` được định nghĩa theo giá trị. Không yêu cầu hai List có cùng identity tham chiếu.

### 23.5. Test không sửa input

Với value object bất biến, việc sửa trường Product bị chặn bởi API. Nhưng nếu refactor đang sử dụng class mutable legacy, nên chụp **giá trị các trường** trước và sau khi chạy pipeline rồi so sánh. Chỉ so sánh reference List không đủ để phát hiện mapper đã sửa phần tử.

### 23.6. Test dạng property

Với hàm `selectCatalogCards` trên miền dữ liệu có thể tính thành công, các property hữu ích:

- **Không có sản phẩm không đủ status/stock** trong output.
- **Mọi Card** tương ứng một phần tử được giữ ở nguồn, với giá trị tồn chính xác.
- **Số lượng output** không vượt số lượng nguồn.
- **Thứ tự kết quả** không tăng theo stockValue; tie-breaker theo SKU.
- **Thêm sản phẩm inactive** vào nguồn không làm đổi output (nếu không có side effect và nguồn giữ nguyên thứ tự phần tử cũ).
- **Tăng minValueCents** mà giữ các input khác sẽ không làm xuất hiện Card mới vốn bị loại trước đó.
- **Thay đổi List nguồn sau phép tính đã xong** không làm đổi List output đã trả.

Khi các trường hợp có thể overflow, phải chọn: property áp dụng trên **miền không tràn**, hoặc kiểm tra **ngoại lệ xác định** đúng chính sách. Không im lặng bỏ case lỗi khi đang tuyên bố correctness toàn miền.

### 23.7. Vì sao không tự động bật `parallelStream` để test?

`parallelStream` có thể làm thay đổi lịch callback và có các yêu cầu về stateless/non-interfering. Đối với pipeline thuần khiết với `sorted` và ordered collector, kết quả có thể giữ order theo contract, nhưng việc chứng minh **đúng về số học, comparator và side effect** vẫn cần làm trước. Một lần kết quả parallel bằng sequential không phải bằng chứng mọi lịch chạy đều đúng.

### 23.8. Test lỗi tại một ranh giới cụ thể

Khi `StockFacts.fromProduct` ném `ArithmeticException`, một unit test riêng có thể chỉ ra input gây tràn. Test cả pipeline còn bảo vệ **vị trí gọi helper**: sản phẩm inactive phải bị bỏ trước khi chạy phép nhân. Đây là hai mức kiểm thử bổ sung cho nhau.

## 24. Checklist quyết định mức độ chia hàm

Một kỹ thuật thực hành: trước mỗi ý định “extract method”, tự hỏi:

1. **Khái niệm:** Có một thuật ngữ nghiệp vụ mà helper diễn đạt rõ không?
2. **Hợp đồng:** Helper có một input/output/exception policy riêng đáng được kiểm tra không?
3. **Ranh giới thay đổi:** Một yêu cầu có thể thay đổi helper mà không làm thay đổi các bước khác không?
4. **Tái sử dụng:** Có những nơi khác cần **cùng ý nghĩa** chứ không chỉ cú pháp giống không?
5. **Tầng nghĩa:** Helper có giúp pipeline giữ một mức trừu tượng nhất quán không?
6. **Độ sâu:** Người đọc có phải mở nhiều helper lồng nhau cho một phép so sánh rất đơn giản không?
7. **Tên:** Có đặt được tên cụ thể hơn `process`, `transform`, `check` không?
8. **Purity:** Helper có thật sự chỉ phụ thuộc đầu vào tường minh, hay lén đọc config/clock/repository?
9. **Kiểu trung gian:** Có tính lại dữ liệu hoặc dùng shared state để chuyển giữa stage không?
10. **Lifecycle:** Nếu helper trả Stream, người dùng có hiểu nó còn lazy và chỉ tiêu thụ một lần không?
11. **Lỗi:** Một bước có thể thất bại nhưng pipeline đang xóa lý do bằng null/empty không?
12. **Thứ tự:** Việc tách/gộp có thay đổi short-circuit, thứ tự exception, sort hoặc limit không?
13. **Kiểm thử:** Có thể viết test biên độc lập, và vẫn kiểm tra toàn pipeline không?
14. **Hiệu năng:** Việc tạo List/objects trung gian có lý do và có số liệu nếu quan trọng không?
15. **Nhóm phát triển:** Abstraction mới giúp người đọc tiếp theo hiểu nhanh hơn hay chỉ thể hiện sở thích của người viết?

### 24.1. Một quyết định tốt thường có thể giải thích ngắn

Ví dụ:

> “Tách `StockFacts.fromProduct` vì giá trị tồn được dùng ở cả filter và mapper, phép nhân có chính sách overflow, và muốn mọi bước dùng cùng một kết quả đã tính.”

Đó là một **lý do ngữ nghĩa**. Còn “tách cho đủ mỗi hàm năm dòng” không chứng minh giá trị.

### 24.2. Những trường hợp nên giữ pipeline dài

Một pipeline 8–10 stage vẫn có thể rõ khi:

- Mỗi stage có **mục đích và kiểu rõ**.
- Không có lambda lồng nhau khó đọc.
- Không có side effect trong core.
- Thứ tự stage phản ánh quy trình nghiệp vụ.
- Người review có thể đọc từ trên xuống mà không phải truy nhiều file.

Vì vậy, độ dài là **tín hiệu để xem xét**, không phải quy tắc tự động tách.

### 24.3. Những trường hợp nên chia pipeline dù chỉ có vài stage

Một pipeline chỉ ba stage vẫn đáng chia nếu:

- Một stage làm I/O.
- Một stage xử lý lỗi phức tạp.
- Một stage có nhiều luật làm tròn hoặc overflow.
- Có logic nghiệp vụ cần được tái sử dụng và test riêng.
- Một stage làm thay đổi nghĩa của dữ liệu trung gian mà kiểu hiện tại không diễn đạt.

Độ ngắn không chứng minh đơn nhiệm.

### 24.4. Quy trình review nhanh trong nhóm

```text
1. Đọc yêu cầu, ghi expected + edge cases.
2. Đọc pipeline từ trên xuống, xác định input/output mỗi stage.
3. Đánh dấu các bước có tên nghiệp vụ hoặc lỗi riêng.
4. Trích helper ở đúng ranh giới; bỏ wrapper kỹ thuật thừa.
5. Giữ thứ tự, overflow, duplicate và output contract.
6. So sánh với reference/tests.
7. Benchmark chỉ khi có lý do hiệu năng.
```

Đây là một cách biến tranh luận về “sở thích code style” thành một quyết định có **căn cứ về hợp đồng và chi phí thay đổi**.

## 25. Bài tập tự kiểm tra

Những câu dưới đây kết hợp kiến thức về **hợp thành hàm** với quyết định **chia hàm, đặt tên và tổ chức pipeline**. Hãy thử trả lời trước khi mở phần giải thích.

**Câu 1.** Một pipeline chỉ có ba dòng có chắc dễ hiểu hơn pipeline mười dòng không? Hãy nêu hai yếu tố khác số dòng cần đánh giá.

**Câu 2.** Trong ba tên `check`, `testStock` và `hasEnoughStock`, tên nào diễn đạt rõ điều kiện nghiệp vụ hơn? Có trường hợp nào `eligibleForListing` phù hợp hơn không?

**Câu 3.** Cho `f(x)=x+3` và `g(x)=x×2`. Tính `f.andThen(g).apply(4)` và `g.andThen(f).apply(4)`. Chúng có bằng nhau không?

**Câu 4.** Phân biệt `f.andThen(g)` với `g.compose(f)` trong Java 8.

**Câu 5.** Luật kết hợp của hợp thành là gì? Vì sao các hàm thuần khiết giúp chúng ta sử dụng luật này để suy luận an toàn?

**Câu 6.** `Function<A,B>` và `Function<C,D>` có luôn hợp thành trực tiếp được không? Điều kiện gì về kiểu trung gian?

**Câu 7.** Trong pipeline, khi nào nên giữ một lambda `x -> x * 2` ngay tại chỗ thay vì tạo helper `multiplyByTwo`?

**Câu 8.** Một helper `getSku(p)` chỉ trả `p.sku()` và được dùng đúng một nơi. Vì sao việc tách helper này có thể làm code khó đọc hơn?

**Câu 9.** Một helper `calculateStockValueCents` dùng `Math.multiplyExact`. Vì sao nó đáng có tên riêng hơn một helper chỉ bọc `String.trim`?

**Câu 10.** Viết bằng lời vai trò của các stage `filter(status/stock) → map(StockFacts) → filter(minValue) → map(Card) → sorted → collect`.

**Câu 11.** Vì sao nên lọc sản phẩm inactive trước phép `Math.multiplyExact`? Đổi vị trí có thể thay đổi trường hợp lỗi nào?

**Câu 12.** Tại sao tính `stock × unitPrice` trong cả `filter` và `map` có thể là thiết kế kém, ngay cả khi phép nhân pure?

**Câu 13.** `StockFacts` giúp giải quyết vấn đề nào? Có cần tạo một type trung gian cho **mọi phép cộng 1** không?

**Câu 14.** So sánh `products.stream().filter(...).map(...).collect(toList())` với việc chia thành ba danh sách `filtered`, `mapped`, `result`. Khi nào materialization ở giữa có lý?

**Câu 15.** Một pipeline chạy `filter(x > 0).map(abs)` trên `[-3,1,4]`. Nếu đổi thành `map(abs).filter(x > 0)` thì kết quả thay đổi thế nào?

**Câu 16.** Trên danh sách `[-3,1,4]`, `filter(x>0).limit(1)` khác `limit(1).filter(x>0)` thế nào?

**Câu 17.** Vì sao `sorted(desc).limit(2)` không tương đương `limit(2).sorted(desc)` khi cần lấy top 2 toàn bộ nguồn?

**Câu 18.** Nếu thêm `distinct()` để pipeline ngắn hơn ở bước thu gom, những hợp đồng nào có thể bị đổi?

**Câu 19.** Một sản phẩm có `stock=minStock` và `stockValue=minValue`. Theo hợp đồng của chương trình ở phần 9, nó có được giữ không?

**Câu 20.** Với dữ liệu PR-01 = 4.800 cent, PR-04 = 19.500 cent và PR-06 = 4.800 cent, hãy viết đúng thứ tự thẻ theo comparator của bài.

**Câu 21.** Vì sao comparator kiểu `(int)(b.value-a.value)` có thể sai? Nên dùng cách so sánh nào?

**Câu 22.** Một `Product` inactive có `stock=Integer.MAX_VALUE` và `unitPriceCents=Long.MAX_VALUE`. Pipeline chuẩn ở phần 9 có nên ném lỗi nhân tràn cho phần tử đó không?

**Câu 23.** Một `Product` active, đủ stock, có phép nhân tràn. Pipeline nên trả thẻ với số tiền âm, bỏ sản phẩm hay báo lỗi theo hợp đồng hiện tại?

**Câu 24.** Tại sao `List` được bọc bởi `Collections.unmodifiableList` không tự bảo đảm deep immutability? Trong ví dụ `Card` bất biến, điều gì giúp output ổn định?

**Câu 25.** Một người dùng `AtomicLong lastValue` trong `filter` để `map` đọc lại kết quả phép nhân. Có rủi ro gì khi callback được thực thi trên parallel Stream?

**Câu 26.** Vì sao `peek(auditPort::record)` không phải phương tiện bảo đảm lưu audit cho mọi phần tử?

**Câu 27.** Một helper tên `isEligible` lại gọi database để đọc stock. Điều này ảnh hưởng đến giả thiết pure core và hiệu năng ra sao?

**Câu 28.** `Optional.empty()` có đủ để biểu diễn cả “sản phẩm không đủ điều kiện”, “SKU sai” và “database timeout” không? Nên làm gì?

**Câu 29.** Nếu lỗi validation phải được thu thập **tất cả** thay vì dừng ở lỗi đầu, một chuỗi `Result.flatMap` kiểu fail-fast có tự làm điều đó không?

**Câu 30.** Một helper trả `Stream<Card>` khác gì helper trả `List<Card>` về thời điểm thực thi và khả năng tái sử dụng?

**Câu 31.** Nếu nhóm muốn tách `selectCatalogCards` thành năm helper trả List trung gian, cần cân nhắc những chi phí/lợi ích nào?

**Câu 32.** Một pipeline được refactor thành `parallelStream` có các callback pure. Có thể tự kết luận hiệu năng sẽ tốt hơn và mọi luật thứ tự đều giữ nguyên không?

**Câu 33.** Với yêu cầu mới “tồn kho khả dụng = stock − reserved”, vì sao mô hình `StockFacts` và tên helper theo nghiệp vụ có thể hữu ích?

**Câu 34.** Có nên tạo một interface `InventoryAvailabilityStrategyFactory` chỉ vì hiện tại có một công thức `stock-reserved` không? Tiêu chí nào quyết định?

**Câu 35.** Một pipeline dùng `Map<Sku,Card>` thay vì `List<Card>` để lưu kết quả. Nếu có hai dòng cùng SKU, kết quả có thể đổi thế nào?

**Câu 36.** Vì sao chỉ test `output.size()` không đủ để chứng minh pipeline sắp xếp đúng?

**Câu 37.** Phát biểu tính chất “thêm một sản phẩm inactive không làm đổi output” và nêu các giả thiết cần có.

**Câu 38.** Trên một core function với input bất biến, hai lời gọi trả hai List khác reference nhưng bằng nhau theo `List.equals`. Điều đó có vi phạm purity không?

**Câu 39.** Một refactor chỉ thay các lambda có tên bằng một phương thức `processEverything` lớn. Có làm API dễ review hơn không? Hãy nêu ít nhất ba tiêu chí đánh giá.

**Câu 40.** Hãy tự đề xuất quy tắc ngắn gọn (3–5 câu) để quyết định giữa **vòng lặp**, **pipeline inline** và **pipeline với helper có tên** trong code review.

<details>
<summary>Đáp án và giải thích gợi ý</summary>

1. Không. Cần xem **mật độ logic trong lambda**, **tên hàm**, **kiểu trung gian**, **tác dụng phụ**, khả năng test và chiều sâu nhảy qua helper; mười dòng có thể rất rõ nghĩa.
2. `hasEnoughStock` nêu điều kiện cụ thể hơn. `eligibleForListing` phù hợp khi gộp các điều kiện thành **quyết định nghiệp vụ** với ý nghĩa ổn định; tên helper phải tương xứng việc nó thật sự kiểm tra.
3. `f.andThen(g)(4)=g(f(4))=(4+3)×2=14`. `g.andThen(f)(4)=f(g(4))=4×2+3=11`. Không bằng nhau: hợp thành không giao hoán.
4. `f.andThen(g)` làm `f` trước rồi `g`. `g.compose(f)` cũng làm `f` trước rồi `g`, với các kiểu đầu vào/đầu ra khớp.
5. `h∘(g∘f)=(h∘g)∘f`. Với hàm thuần khiết, không có side effect hoặc input ẩn làm việc tái nhóm/lập luận về kết quả trở nên khó đoán.
6. Không. Kết quả của hàm đầu phải phù hợp với kiểu đầu vào của hàm sau. Ví dụ `A→B` nối với `B→C`; nếu `C` ở vị trí đầu của hàm sau không tương thích `B` thì không thể nối trực tiếp.
7. Khi phép biến đổi một dòng dễ hiểu, không có chính sách lỗi riêng, không cần tái sử dụng và không có tên domain rõ hơn; tách ra có thể chỉ tăng điều hướng code.
8. Nó không thêm **ý nghĩa hoặc invariant**, khiến người đọc phải mở helper để biết chỉ có một getter. Nếu có chính sách truy xuất/canonicalization thật, khi ấy tên và abstraction có thể có ích.
9. Vì nó mang **nghĩa tiền tệ/đơn vị** và **chính sách overflow**, cần test ở biên và có thể dùng lại. `String::trim` đã diễn đạt rõ thao tác nếu không có luật chuẩn hóa domain bổ sung.
10. Lọc trạng thái và stock trước; tính dữ kiện giá trị tồn; áp ngưỡng giá trị; tạo Card hiển thị; sắp xếp; thu gom danh sách kết quả.
11. Vì inactive phải bị loại mà không tính. Đưa phép nhân lên trước có thể ném `ArithmeticException` ở một dòng vốn không được chọn; đây là thay đổi hợp đồng lỗi.
12. Lặp phép tính cho phần tử được giữ, gây CPU thừa hoặc sự không nhất quán nếu helper không pure. `StockFacts` giúp tính một lần rồi tái sử dụng giá trị.
13. Nó mang `Product` và `stockValueCents` đã suy ra qua những stage cần dữ kiện ấy; không cần tạo type riêng cho mọi phép cộng 1 không có ý nghĩa nghiệp vụ.
14. Pipeline một lần tránh nhiều List tạm. Materialization có ích khi cần checkpoint, reuse dữ liệu giữa nhiều nơi, phân tách lỗi, debug hoặc giai đoạn có lifecycle riêng; đánh đổi là memory/allocation và lượt duyệt.
15. Filter rồi abs cho `[1,4]`; abs rồi filter cho `[3,1,4]`. Các hàm thuần vẫn không có quyền hoán đổi không chứng minh.
16. Filter rồi limit cho `[1]`; limit rồi filter cho `[]`. Chọn một phần tử hợp lệ đầu tiên khác chỉ xem phần tử đầu nguồn.
17. Sort toàn nguồn rồi limit lấy top 2 đúng. Limit trước chỉ chọn hai dòng đầu, rồi sắp xếp chúng; có thể bỏ mất phần tử lớn nằm sau.
18. `distinct` có thể bỏ các phần tử bằng nhau theo `equals/hashCode`, làm thay đổi số lần xuất hiện và có thể thứ tự khi source khác/parallel; nó không phải rút gọn cú pháp trung tính.
19. Được giữ nếu active và các điều kiện khác đúng, vì dùng `stock>=minStock` và `value>=minValue`.
20. `[PR-04 (19500), PR-01 (4800), PR-06 (4800)]`. Với tie, SKU `PR-01` xếp trước `PR-06`.
21. Phép trừ có thể tràn `long`, cast `int` có thể làm mất độ lớn/dấu và phá comparator. Dùng `Comparator.comparingLong(...).reversed().thenComparing(...)` hoặc `Long.compare` với tie-breaker rõ.
22. Không. Lọc status/stock chạy trước derive, nên sản phẩm inactive bị loại và `Math.multiplyExact` không chạy cho nó.
23. Báo `ArithmeticException` theo chính sách của `Math.multiplyExact`; không âm thầm quay vòng số tiền, không mặc định loại sản phẩm khi đã đủ điều kiện đầu.
24. Wrapper không khiến phần tử mutable trở thành bất biến, và nếu chỉ bọc source thì view có thể thấy source đổi. Trong mẫu, List mới và `Card` bất biến được công bố sau khi tính, không có alias bên ngoài sửa nội dung.
25. `AtomicLong` chỉ làm thao tác nguyên tử, nhưng không gắn giá trị với từng Product; các worker có thể ghi/đọc lẫn dữ liệu của phần tử khác. Dùng `StockFacts` mang giá trị theo phần tử.
26. Stream lazy, có short-circuit/optimization và parallel scheduling có thể bỏ/đổi thời điểm callback; hơn nữa I/O thất bại/retry cần giao thức audit riêng. `peek` không hứa exactly-once business effect.
27. `isEligible` không còn thuần theo Product/Policy vì đọc trạng thái live và có I/O/exception ẩn. Pipeline có thể gây N+1 query, timeout, dữ liệu không nhất quán; nên đọc snapshot/batch ở shell rồi xử lý pure core.
28. Không. Thiếu giá trị, dữ liệu invalid và lỗi hạ tầng khác nghĩa; dùng validation error, Rejected reason, Result/Either hoặc exception theo hợp đồng phù hợp.
29. Không nhất thiết. Nhiều Result/Either dùng `flatMap` có semantics fail-fast. Muốn thu thập tất cả lỗi độc lập, cần kiểu/chiến lược validation có khả năng **tích lũy**.
30. Stream là pipeline lazy và thường chỉ tiêu thụ một lần, nên caller quyết định terminal operation/thời điểm. List là tập kết quả đã tính, có thể duyệt lại; độ mutable tùy List cụ thể/hợp đồng.
31. Đánh đổi độ rõ của checkpoint/test/reuse với allocation, số lần duyệt, rò trạng thái mutable và việc người đọc phải mở nhiều helper. Chỉ tách nơi có lý do ngữ nghĩa.
32. Không. Song song thêm overhead, thay execution order; cần callback stateless/non-interfering, collector/comparator đúng, source ổn định và benchmark. Không dùng side effect trong callback làm bảo đảm thứ tự.
33. `StockFacts` có thể định nghĩa một lần availableStock và availableValue, để cả predicate ngưỡng lẫn mapper dùng **cùng dữ kiện đã tính**. Tên helper có thể được cập nhật cho đúng nghĩa “khả dụng”.
34. Không tự động. Chỉ tạo chiến lược/abstraction khi có biến thể thực, nhu cầu thay đổi độc lập, test hoặc ranh giới module phù hợp; một pure helper có tên có thể đủ.
35. Map theo key SKU có thể giữ một giá trị cho mỗi key, bỏ/gộp/ghi đè dòng trùng, trong khi List giữ số lần xuất hiện. Phải có chính sách duplicate và merge rõ, không tự thay container.
36. Cùng kích thước vẫn có thể sai thứ tự, thiếu/thừa một dòng, giá trị tiền sai hoặc tie-breaker sai. Test so sánh List expected theo giá trị và thứ tự.
37. Với `inactive(x)`, thêm `x` vào nguồn không làm đổi danh sách kết quả nếu policy và phần tử cũ ổn định, callback pure, bộ lọc status chạy trước phép tính trên `x` và thứ tự các phần tử cũ giữ nguyên.
38. Không. Purity liên quan giá trị và tác dụng phụ, không bắt buộc memoize/cùng reference. Hai List mới bằng nhau theo `List.equals` là hợp lệ.
39. Không tự động. Đánh giá **tên có rõ**, các quy tắc có được tách/kiểm thử, side effect có được phân biệt, helper có quá nhiều nhiệm vụ và code có dễ thay đổi không. Một tên lớn che logic không cải thiện tính rõ.
40. Ví dụ: “Giữ lambda inline khi một biểu thức ngắn đủ rõ nghĩa. Trích helper khi có luật nghiệp vụ, chính sách lỗi hoặc biến đổi đáng đặt tên/kiểm thử. Nhóm pipeline theo kiểu và giai đoạn có ý nghĩa, đừng vật hóa List hoặc thêm abstraction chỉ để giảm số dòng. Chọn vòng lặp nếu nhánh điều khiển phức tạp làm Stream khó đọc; giữ tính đúng và tính thuần của helper trong cả hai cách.”

</details>

## 26. Ghi nhớ

- **Không tối ưu theo số dòng.** Code ngắn có thể che logic dày đặc; code nhiều dòng có thể rất rõ nếu mỗi bước có một ý nghĩa.
- **Tên hàm cần diễn đạt quy tắc và kết quả.** `eligibleForListing`, `calculateStockValueCents`, `toCard` và `selectCatalogCards` cung cấp nhiều thông tin hơn `check`, `convert` và `process`.
- **Trích helper ở ranh giới ngữ nghĩa**, khi có invariant, lỗi, đơn vị hoặc trách nhiệm độc lập; không bọc mọi getter hay thao tác Stream chỉ để tăng số lượng hàm.
- **Hợp thành là phép nối đúng kiểu**, không phải quyền đảo thứ tự. `andThen`, `compose`, `filter`, `map`, `limit` và `sorted` có hợp đồng thứ tự riêng.
- **Kiểu trung gian có thể làm luồng dữ liệu rõ hơn.** `StockFacts` giữ giá trị đã tính thay vì tính lặp hoặc dùng shared mutable state giữa các stage.
- **Pipeline có thể dài nếu rõ nghĩa.** Chia thành nhiều giai đoạn/List khi có lý do về test, reuse hoặc lifecycle; tránh tăng allocation không cần thiết.
- **Thuần khiết giúp suy luận về hợp thành.** Callback không đọc config/clock/database và không sửa input có thể được dùng lại, kiểm thử và ghép an toàn hơn.
- **Không giấu lỗi hay I/O vì muốn pipeline gọn.** Validation error, overflow, null, audit và commit cần hợp đồng riêng, đúng ranh giới.
- **So sánh refactor bằng hành vi**, bao gồm output, số lần xuất hiện, thứ tự, tie-breaker, ngưỡng, trường hợp tràn và tính bất biến; không chỉ so sánh số dòng hay thời gian một lần chạy.
- **Vòng lặp không đối lập với FP.** Một vòng lặp xây kết quả cục bộ từ các pure helper có thể dễ hiểu và đúng hơn một pipeline ép buộc.

Thiết kế tốt không nhằm đạt “hàm càng nhỏ càng tốt” hay “pipeline càng ngắn càng đẹp”. Mục tiêu là để người đọc thấy **đúng các quyết định nghiệp vụ**, nắm được **đường biến đổi dữ liệu**, nhận ra **những điều kiện và tác dụng phụ có thể thay đổi kết quả**, rồi kiểm chứng từng phần mà không phải giữ toàn bộ chương trình trong đầu.
