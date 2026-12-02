# Chọn thuật toán ghép lồng, ghép băm hoặc ghép trộn

Trong pipeline xử lý dữ liệu, **join** (ghép dữ liệu) kết hợp các bản ghi từ hai nguồn theo điều kiện xác định. Ví dụ, sự kiện bán hàng chỉ chứa `productId`; để phân tích doanh thu theo danh mục, ta phải ghép sự kiện với bảng sản phẩm chứa `categoryCode`. Cùng một phép ghép về mặt nghiệp vụ có thể được triển khai bằng nhiều thuật toán vật lý khác nhau: **nested-loop join** (ghép lồng), **hash join** (ghép băm) hoặc **sort-merge join** (ghép trộn). Chọn sai thuật toán có thể khiến một phép join vốn đơn giản trở thành nút nghẽn CPU, bộ nhớ, đĩa hoặc mạng.

Bài học thuộc chương **Ghép và làm giàu** của module **DATA_PROCESSING**. Kiến thức sẽ được đặt trong toàn bộ pipeline: đọc, chuẩn hóa và lọc dữ liệu; biến đổi và đối chiếu khóa; join; gom nhóm và tổng hợp bằng Java Collections/Stream API; đồng thời xem xét batch, streaming, xử lý phân tán, trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **ngữ nghĩa join** (inner, left outer, một-một, một-nhiều, nhiều-nhiều) trước khi chọn thuật toán thực thi.
2. Diễn giải cách hoạt động của nested-loop, hash và sort-merge join, bao gồm yêu cầu về khóa, thứ tự và bộ nhớ.
3. So sánh chi phí tính toán theo kích thước hai phía và **số dòng kết quả thực tế**.
4. Dùng Java Collections và Stream API triển khai ba cách ghép trên cùng dữ liệu, rồi kiểm chứng kết quả tương đương.
5. Lựa chọn chiến lược phù hợp với bảng tham chiếu nhỏ, bảng lớn, dữ liệu đã sắp xếp, điều kiện bất đẳng thức và phân bố khóa lệch.
6. Nhận diện sự khác nhau giữa join batch, join trong streaming và join phân tán, nhất là quản lý state, watermark, skew và lỗi.
7. Đối soát số bản ghi, tính đúng đắn của khóa, kết quả join và các phép tổng hợp phía sau.

## 2. Hiểu yêu cầu join trước khi tối ưu

Giả sử có hai tập đầu vào:

**Sự kiện bán hàng (phía trái):**

| `eventId` | `productId` | `quantity` |
|---|---|---:|
| E-01 | P-1 | 1 |
| E-02 | P-1 | 2 |
| E-03 | P-2 | 1 |
| E-04 | P-X | 1 |

**Dữ liệu danh mục sản phẩm (phía phải):**

| `productId` | `categoryCode` |
|---|---|
| P-1 | PHONE |
| P-1 | ACCESSORY |
| P-2 | LAPTOP |

Nếu thực hiện `INNER JOIN` theo `productId`, kết quả gồm:

| `eventId` | `productId` | `categoryCode` |
|---|---|---|
| E-01 | P-1 | PHONE |
| E-01 | P-1 | ACCESSORY |
| E-02 | P-1 | PHONE |
| E-02 | P-1 | ACCESSORY |
| E-03 | P-2 | LAPTOP |

**Có năm dòng**, dù phía trái có bốn dòng: mỗi bản ghi P-1 ghép được **hai** dòng phía phải. E-04 không có mã P-X ở bảng sản phẩm nên không xuất hiện trong `INNER JOIN`. Với `LEFT JOIN`, E-04 vẫn còn một dòng, nhưng các trường từ phía phải không có giá trị (thường là `NULL` trong SQL).

> Đừng xem bảng tham chiếu chứa hai dòng P-1 là chuyện nhỏ. Nếu nghiệp vụ đòi **một sản phẩm có đúng một danh mục**, đây là lỗi chất lượng dữ liệu cần xử lý trước join. Cả ba thuật toán đều có thể tạo cùng kết quả **sai nghiệp vụ** nếu dữ liệu mapping trùng.

### 2.1. Tính số dòng kết quả

Với equi-join (ghép theo điều kiện bằng khóa), gọi `L_k` là số dòng phía trái có khóa `k`, `R_k` là số dòng phía phải có khóa `k`. Với các khóa hợp lệ:

```text
Số dòng INNER JOIN = tổng trên mọi khóa k của (L_k × R_k)
```

Trong ví dụ, `L_P-1 = 2`, `R_P-1 = 2`; `L_P-2 = 1`, `R_P-2 = 1`; `L_P-X = 1`, `R_P-X = 0`:

```text
2 × 2 + 1 × 1 + 1 × 0 = 5 dòng
```

Nếu một khóa xuất hiện 100.000 lần ở cả hai phía, chỉ riêng khóa đó có thể sinh **10.000.000.000 cặp khớp**. Không thuật toán join chính xác nào có thể xuất toàn bộ kết quả ấy với ít công việc hơn kích thước đầu ra. Đây là **độ nở kết quả** (join fanout), cần kiểm tra trước khi vội thay thuật toán.

### 2.2. Những dạng join và điều kiện

| Dạng | Ngữ nghĩa | Ảnh hưởng đến lựa chọn thuật toán |
|---|---|---|
| Inner join | Chỉ giữ các cặp thỏa điều kiện | Cả ba thuật toán có thể áp dụng cho equi-join |
| Left outer join | Giữ mọi dòng trái; phía phải thiếu thì trả giá trị trống | Phải theo dõi bản ghi trái không có match |
| Semi join | Giữ dòng trái nếu tồn tại ít nhất một match; không nhân bội theo số dòng phải | Có thể dùng lookup membership hoặc existence check |
| Anti join | Giữ dòng trái không có match | Có thể dùng hash set hoặc kiểm tra tồn tại |
| Equi-join | Điều kiện bằng khóa, ví dụ `a.productId = b.productId` | Phù hợp hash join và sort-merge join |
| Range / non-equi join | Ví dụ `a.amount BETWEEN b.min AND b.max` | Nested loop linh hoạt; merge/range join có thuật toán riêng và phụ thuộc điều kiện |
| Temporal/as-of join | Khớp bản ghi tham chiếu có hiệu lực tại thời điểm sự kiện | Cần khóa **và** khoảng hiệu lực, không phải lookup mã hiện tại đơn giản |

**Ngữ nghĩa** phải được giữ khi thay thuật toán. Chuyển từ `INNER JOIN` sang `LEFT JOIN` hoặc từ nhiều-nhiều sang lookup một-một không phải một tối ưu thuần túy: đó là thay đổi kết quả.

## 3. Thuật toán 1: Nested-loop join (ghép lồng)

Nested-loop join xét lần lượt mỗi bản ghi trái, rồi kiểm tra bản ghi phải để tìm match:

```text
for each leftRow in LEFT:
    for each rightRow in RIGHT:
        if match(leftRow, rightRow):
            emit(leftRow, rightRow)
```

Nếu trái có `N` dòng, phải có `M` dòng, số kết quả là `K`, dạng lồng vòng lặp thuần thường cần `O(N × M + K)` công việc và chỉ `O(1)` bộ nhớ phụ cho thao tác ghép, **không tính** bộ nhớ đầu vào hoặc kết quả. Đổi thứ tự hai phía không làm thay đổi tích `N × M` nếu phải quét toàn bộ hai phía.

### Khi nào nên dùng?

- Cả hai phía **rất nhỏ**, ví dụ danh sách vài chục dòng, nên chi phí tạo hash table hoặc sort có thể không đáng kể.
- Điều kiện ghép **không chỉ là bằng khóa**, ví dụ quan hệ khoảng thời gian phức tạp hoặc predicate không có chiến lược index/hash phù hợp.
- Phía phải có **index** hỗ trợ truy vấn theo khóa: **indexed nested-loop join** dùng lookup index thay vì quét toàn bộ M dòng; chi phí phụ thuộc số lần lookup, selectivity, cache và cấu trúc index, không còn mặc định là `O(N × M)`.
- Một phía có rất ít dòng sau khi lọc sớm, phía kia có cơ chế tìm kiếm hiệu quả.

### Hạn chế

Nếu `N = 1.000.000` và `M = 100.000`, quét lồng thuần phải kiểm tra tới khoảng **100 tỷ cặp**, trước khi tính chi phí tạo đầu ra. Với dữ liệu lớn, đây thường là lựa chọn không phù hợp nếu tồn tại equi-join có thể băm hoặc trộn.

Nested loop cũng không tự giải quyết tải do một khóa nóng: dù không cần hash table, việc sinh hàng triệu cặp khớp vẫn tốn thời gian.

## 4. Thuật toán 2: Hash join (ghép băm)

Hash join thường gồm hai pha:

1. **Build:** đọc một phía (thường là phía nhỏ hơn) và xây dựng `HashMap<JoinKey, List<Row>>`.
2. **Probe:** duyệt phía còn lại, lấy danh sách bản ghi theo khóa, rồi phát tất cả cặp khớp.

```text
RIGHT:
  P-1 -> [PHONE, ACCESSORY]
  P-2 -> [LAPTOP]

LEFT E-01 / P-1 --> lookup P-1 --> 2 cặp
LEFT E-03 / P-2 --> lookup P-2 --> 1 cặp
LEFT E-04 / P-X --> lookup P-X --> 0 cặp
```

Với hàm băm phân bố hợp lý, khóa có quy tắc `equals/hashCode` nhất quán, thời gian kỳ vọng là `O(N + M + K)` cho equi-join, và bộ nhớ build khoảng `O(M)` nếu build phía phải. Các hằng số, va chạm băm, kích thước bản ghi, GC và chi phí phát `K` dòng vẫn rất quan trọng.

**Không được lưu `Map<Key, Row>` với `put()` ghi đè** khi phía phải có thể có nhiều dòng cùng khóa. Cách đó âm thầm làm mất kết quả của join nhiều-nhiều. Cần `Map<Key, List<Row>>` hoặc một cấu trúc multimap thích hợp.

### Khi nào nên dùng?

- Điều kiện join là **bằng khóa** và đầu vào chưa có thứ tự sắp phù hợp.
- Có thể đưa phía build vào bộ nhớ, hoặc engine hỗ trợ **partitioned/grace hash join** và spill khi dữ liệu vượt RAM.
- Một bảng tra cứu nhỏ có thể được **broadcast** tới nhiều worker để mỗi worker join cục bộ với phần sự kiện của mình.
- Cần nhiều phép lookup theo khóa, chi phí tạo index hash được bù bởi số lần probe.

### Hạn chế

- Phải cấp bộ nhớ cho bảng băm; khi build quá lớn có thể spill, thrash hoặc out-of-memory nếu không giới hạn.
- Hash join không tạo **thứ tự kết quả** theo khóa; nếu nghiệp vụ cần sắp xếp, phải có bước `sort` riêng.
- Hash key có nhiều bản ghi trùng có thể tạo bucket lớn, đặc biệt với **hot key**. Việc chọn một hàm băm tốt không tự chia nhỏ một khóa được xử lý theo cùng key.
- Hash chỉ giúp tìm **ứng viên**; kết quả phải tuân thủ đầy đủ điều kiện so khớp, nhất là với khóa tổng hợp, null hoặc predicate bổ sung.

## 5. Thuật toán 3: Sort-merge join (ghép trộn)

Sort-merge join trước hết bảo đảm hai đầu vào được sắp theo **cùng khóa join và cùng quan hệ so sánh**. Sau đó dùng hai con trỏ duyệt lần lượt:

```text
LEFT  đã sắp: [P-1/E-01, P-1/E-02, P-2/E-03, P-X/E-04]
RIGHT đã sắp: [P-1/PHONE, P-1/ACCESSORY, P-2/LAPTOP]

i ở LEFT, j ở RIGHT
- Nếu leftKey < rightKey: tăng i
- Nếu leftKey > rightKey: tăng j
- Nếu bằng nhau: tìm cả hai nhóm có cùng khóa,
  phát tích Descartes của hai nhóm, rồi tiến qua hai nhóm
```

Nếu **chưa có thứ tự**, chi phí sắp xếp trong bộ nhớ thường vào khoảng `O(N log N + M log M)`, tiếp theo là merge khoảng `O(N + M + K)`. Nếu **hai phía đã có thứ tự phù hợp**, pha merge có thể chạy tuyến tính theo số dòng đầu vào cộng số kết quả: `O(N + M + K)`.

Khi dữ liệu vượt RAM, engine có thể dùng **external sort**: tạo các run đã sắp trên đĩa rồi merge; nên chi phí I/O và spill phải được tính, không chỉ nhìn độ phức tạp CPU.

### Cần xử lý khóa trùng đúng cách

Nếu trái có 2 dòng P-1 và phải có 2 dòng P-1, merge phải phát **4 cặp** cho P-1. Cách triển khai chỉ so một cặp rồi tăng cả hai con trỏ sẽ **làm thiếu kết quả**. Một merge join đúng phải giữ hoặc duyệt lại cả nhóm bản ghi cùng khóa ở ít nhất một phía, tùy chiến lược engine.

### Khi nào nên dùng?

- Hai nguồn **đã được sắp theo khóa join**, ví dụ do bước sort/range partition trước đó hoặc nguồn lưu trữ đáp ứng hợp đồng thứ tự.
- Join dữ liệu lớn mà sort/external merge phù hợp hơn việc giữ toàn bộ build-side trong RAM.
- Kế hoạch xử lý sau join cũng có thể tận dụng thứ tự theo khóa, **nếu** framework bảo toàn thứ tự đó và kế hoạch thực thi thực sự phù hợp.
- Engine có hỗ trợ merge join cho một số điều kiện phạm vi; điều này phụ thuộc hệ thống, không nên mặc định mọi non-equi join đều là merge join.

**Quan trọng:** hai tập “mỗi tập được sắp cục bộ theo partition” chưa đồng nghĩa với **thứ tự toàn cục tương thích** để thực hiện một phép merge join đơn lẻ. Với hệ phân tán cần thêm chiến lược phân vùng theo khóa và phạm vi, shuffle hoặc merge riêng trong từng partition đúng cặp.

## 6. Bảng so sánh ba thuật toán

Ký hiệu `N` là số dòng trái, `M` là số dòng phải và `K` là số dòng kết quả. Bảng sau mô tả **triển khai cơ bản**, không thay cho cost model của engine:

| Tiêu chí | Nested-loop | Hash join | Sort-merge |
|---|---|---|---|
| Ý tưởng | Thử cặp bản ghi | Tạo bảng băm và probe | Sắp theo khóa rồi duyệt đồng bộ |
| Điều kiện phù hợp | Mọi predicate kiểm tra được; tốt khi dữ liệu nhỏ hoặc có index | Chủ yếu equi-join | Thường equi-join; biến thể range tùy engine |
| Thời gian tham khảo | `O(N×M + K)` khi quét thuần | Kỳ vọng `O(N+M+K)` | Sort `O(NlogN+MlogM)`, merge `O(N+M+K)` |
| Bộ nhớ phụ | Nhỏ nếu quét trực tiếp | Build-side; có thể lớn | Phụ thuộc sort/spill và kích thước nhóm trùng khóa |
| Cần input sorted? | Không | Không | Có, hoặc phải sort trước |
| Dữ liệu phía phải trùng khóa | Phát mọi cặp nếu vòng lặp đúng | Phải lưu nhiều bản ghi mỗi khóa | Phải xử lý cả nhóm khóa trùng |
| Thứ tự đầu ra | Không nên dựa vào nếu không có hợp đồng | Không bảo đảm thứ tự nghiệp vụ | Có thể theo khóa trong một kế hoạch merge cụ thể, nhưng vẫn cần `ORDER BY` ở đầu ra khi yêu cầu |
| Rủi ro lớn | `N×M` quá lớn | RAM và bucket khóa nóng | Sort/spill, nhóm khóa lớn |
| Tình huống điển hình | Bảng bé, điều kiện đặc biệt, indexed lookup | Equi-join với bảng build vừa bộ nhớ | Nguồn lớn có thứ tự hoặc sort hợp lý |

**Không có thuật toán luôn tốt nhất.** Cost model phải tính cả **số dòng sau lọc**, **số khóa phân biệt**, **tỷ trọng khóa nóng**, **kích thước mỗi dòng**, **selectivity**, **K**, thứ tự hiện có, tài nguyên RAM/đĩa/mạng và kiểu join.

## 7. Java 17: ba cách join cho cùng một bộ dữ liệu

Ví dụ sau minh họa **inner equi-join nhiều-nhiều** trên dữ liệu trong mục 2. Ba phương thức trả về danh sách cặp khớp; vì thứ tự duyệt có thể khác nhau, mã kiểm chứng so sánh **đa tập kết quả** (mỗi cặp và số lần xuất hiện), không đòi thứ tự dòng giống nhau.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.function.Function;

public class JoinAlgorithmsDemo {
    record Sale(String eventId, String productId, long quantity) {}
    record Product(String productId, String categoryCode) {}
    record Match(Sale sale, Product product) {}

    // INNER JOIN với predicate bằng khóa, bỏ khóa null giống SQL '='.
    static List<Match> nestedLoop(
            List<Sale> left, List<Product> right) {
        List<Match> out = new ArrayList<>();
        for (Sale sale : left) {
            if (sale.productId() == null) continue;
            for (Product product : right) {
                if (product.productId() != null
                        && sale.productId().equals(product.productId())) {
                    out.add(new Match(sale, product));
                }
            }
        }
        return out;
    }

    static List<Match> hashJoin(
            List<Sale> left, List<Product> right) {
        Map<String, List<Product>> index = new HashMap<>();
        for (Product product : right) {
            if (product.productId() == null) continue;
            index.computeIfAbsent(
                    product.productId(), key -> new ArrayList<>()
            ).add(product);
        }

        List<Match> out = new ArrayList<>();
        for (Sale sale : left) {
            if (sale.productId() == null) continue;
            for (Product product : index.getOrDefault(
                    sale.productId(), List.of())) {
                out.add(new Match(sale, product));
            }
        }
        return out;
    }

    static List<Match> sortMerge(
            List<Sale> left, List<Product> right) {
        List<Sale> sortedLeft = left.stream()
                .filter(s -> s.productId() != null)
                .sorted(Comparator.comparing(Sale::productId))
                .toList();
        List<Product> sortedRight = right.stream()
                .filter(p -> p.productId() != null)
                .sorted(Comparator.comparing(Product::productId))
                .toList();

        List<Match> out = new ArrayList<>();
        int i = 0;
        int j = 0;
        while (i < sortedLeft.size() && j < sortedRight.size()) {
            String leftKey = sortedLeft.get(i).productId();
            String rightKey = sortedRight.get(j).productId();
            int cmp = leftKey.compareTo(rightKey);

            if (cmp < 0) {
                i++;
            } else if (cmp > 0) {
                j++;
            } else {
                // Xác định trọn nhóm trùng khóa ở mỗi phía.
                int endI = i;
                while (endI < sortedLeft.size()
                        && sortedLeft.get(endI).productId()
                                .equals(leftKey)) {
                    endI++;
                }
                int endJ = j;
                while (endJ < sortedRight.size()
                        && sortedRight.get(endJ).productId()
                                .equals(rightKey)) {
                    endJ++;
                }

                // Equi-join nhiều-nhiều: phát mọi cặp trong hai nhóm.
                for (int a = i; a < endI; a++) {
                    for (int b = j; b < endJ; b++) {
                        out.add(new Match(
                                sortedLeft.get(a), sortedRight.get(b)));
                    }
                }
                i = endI;
                j = endJ;
            }
        }
        return out;
    }

    static Map<Match, Long> asMultiset(List<Match> matches) {
        return matches.stream().collect(Collectors.groupingBy(
                Function.identity(), Collectors.counting()));
    }

    public static void main(String[] args) {
        List<Sale> sales = List.of(
                new Sale("E-01", "P-1", 1),
                new Sale("E-02", "P-1", 2),
                new Sale("E-03", "P-2", 1),
                new Sale("E-04", "P-X", 1)
        );
        List<Product> products = List.of(
                new Product("P-1", "PHONE"),
                new Product("P-1", "ACCESSORY"),
                new Product("P-2", "LAPTOP")
        );

        List<Match> loop = nestedLoop(sales, products);
        List<Match> hash = hashJoin(sales, products);
        List<Match> merge = sortMerge(sales, products);

        if (!asMultiset(loop).equals(asMultiset(hash))
                || !asMultiset(hash).equals(asMultiset(merge))) {
            throw new AssertionError("Ba thuật toán cho kết quả khác nhau");
        }

        System.out.println("left=" + sales.size());   // 4
        System.out.println("right=" + products.size()); // 3
        System.out.println("matches=" + loop.size());  // 5
        System.out.println("sameMultiset=true");
    }
}
```

Kết quả mong đợi:

```text
left=4
right=3
matches=5
sameMultiset=true
```

Ví dụ đơn giản hóa một số vấn đề để tập trung vào thuật toán:

- Dữ liệu đã nằm trong `List`; các phương thức còn tạo `List<Match>`, nên bộ nhớ chứa **toàn bộ K cặp kết quả**. Trong pipeline lớn, nên đẩy cặp khớp sang consumer/sink theo batch hoặc một API iterator thay vì luôn tạo danh sách khổng lồ.
- `sortMerge` tạo bản sao đã sort của hai danh sách, nên dùng bộ nhớ thêm `O(N + M)` trong ví dụ. Một merge join trên nguồn đã sắp hoặc external sort có chi phí bộ nhớ/I/O khác.
- `hashJoin` dùng phía phải làm build-side vì ví dụ giả định phía phải nhỏ; thực tế chọn build-side dựa trên **số byte và số dòng sau lọc**, kiểu outer join và các ràng buộc của engine.
- Khóa `null` không khớp khóa `null`, nhằm mô phỏng equi-join bằng dấu `=` trong SQL. Các engine và API khác có thể cung cấp phép so sánh null-safe với ngữ nghĩa khác.
- `Match` là `record`; dùng `groupingBy(identity(), counting())` để so sánh **cả cặp dòng và số lần lặp**, không chỉ so số lượng kết quả.

### 7.1. Vì sao không dùng `Map<String, Product>`?

Giả sử code:

```java
Map<String, Product> index = new HashMap<>();
for (Product product : products) {
    index.put(product.productId(), product);
}
```

Khi gặp P-1 lần thứ hai, `put` sẽ ghi đè bản P-1 trước. Kết quả là hai event P-1 chỉ ghép một dòng sản phẩm mỗi event, trái với ngữ nghĩa **nhiều-nhiều** của dữ liệu. Nếu nghiệp vụ cam kết bảng sản phẩm có **một** dòng cho mỗi `productId`, phải **kiểm tra tính duy nhất** rồi mới dùng `Map<String, Product>`. Không được “sửa” dữ liệu trùng bằng cách vô tình làm mất match.

### 7.2. Stream API hỗ trợ lập index

Cách viết hash index gọn hơn bằng Stream API:

```java
Map<String, List<Product>> index = products.stream()
        .filter(p -> p.productId() != null)
        .collect(Collectors.groupingBy(Product::productId));
```

`Collectors.groupingBy` tạo nhóm từ bộ khóa, rất phù hợp xây dựng index tra cứu khi phía build nhỏ. Nhưng nếu chỉ cần `EXISTS`/semi-join, có thể tạo `Set<String>` thay vì lưu toàn bộ danh sách; nếu chỉ cần một dòng duy nhất theo khóa, phải kiểm tra ràng buộc unique hoặc dùng chính sách chọn rõ ràng.

`parallelStream()` không tự tạo một distributed join hoặc làm một `HashMap` mutable bất kỳ an toàn khi được cập nhật từ nhiều thread. Muốn tối ưu song song phải xét đặc tính collector, trạng thái chia sẻ, chi phí đồng bộ, khả năng phân vùng và số dòng đầu ra.

## 8. Quy trình lựa chọn thuật toán

```mermaid
flowchart TD
    A[Hiểu ngữ nghĩa và điều kiện join] --> B{Chủ yếu equi-join?}
    B -->|Không| C[Đánh giá nested-loop có index hoặc thuật toán range chuyên dụng]
    B -->|Có| D{Một phía nhỏ sau lọc và vừa RAM?}
    D -->|Có| E[Đánh giá build/hash hoặc broadcast hash join]
    D -->|Không| F{Hai phía đã sorted cùng khóa?}
    F -->|Có| G[Đánh giá sort-merge join]
    F -->|Không| H[So cost của repartition hash, spill và external sort + merge]
    C --> I[Ước lượng fanout, skew, network và tính đúng]
    E --> I
    G --> I
    H --> I
    I --> J[Đo thử, đọc execution plan, kiểm chứng kết quả]
```

Các bước nên làm theo thứ tự:

1. **Xác định kết quả nghiệp vụ:** điều kiện join, kiểu inner/outer/semi/anti, khóa có duy nhất không và hành vi với `null`.
2. **Chuẩn hóa khóa trước join:** thống nhất kiểu dữ liệu, mã danh mục, định dạng thời gian, nguồn/tenant; không dùng các biến đổi làm mất ý nghĩa như bỏ số 0 đầu chuỗi khi mã `"01"` khác `"1"`.
3. **Lọc sớm khi hợp lệ:** tính `N` và `M` sau các bước lọc được phép đẩy xuống; 100 triệu dòng thô có thể còn vài nghìn dòng sau lọc.
4. **Đo kích thước và phân bố:** số dòng, byte, cardinality khóa, top khóa nóng, tỷ lệ thiếu khóa, mức trùng khóa hai phía và ước lượng `K`.
5. **Xem hạ tầng thực thi:** dữ liệu đã có thứ tự/index chưa, giới hạn RAM/spill, số worker, chi phí network và khả năng broadcast.
6. **Thử nghiệm trên tập đại diện**, xem execution plan của engine, đo thời gian/byte shuffle/state/GC và đối chiếu kết quả.

**Ví dụ định hướng:**

| Tình huống | Thuật toán/chiến lược nên xem xét | Lý do |
|---|---|---|
| 100 dòng trái, 10 dòng phải; predicate đặc biệt | Nested-loop | Chi phí quét có thể rất thấp và code đơn giản |
| 1 triệu sự kiện và 10 nghìn sản phẩm, mapping nhỏ đủ RAM | Hash join, có thể broadcast | Build một lần và probe nhiều lần |
| Hai tập rất lớn đã có thứ tự theo khóa | Sort-merge | Duyệt đồng bộ, tránh build hash table quá lớn |
| Bảng lớn nhưng có index hiệu quả; phía outer rất nhỏ | Indexed nested-loop | Mỗi lần lookup có thể rẻ hơn quét/sort toàn bộ |
| Equi-join rất lớn, không phía nào vừa RAM | Hash partition/spill hoặc external sort-merge | Phụ thuộc số byte, đĩa và hệ quản trị |
| Khóa nóng ở cả hai phía, phát hàng tỷ cặp | Kiểm tra lại ngữ nghĩa/fanout trước | Không thuật toán nào loại chi phí xuất K cặp đúng |

Không coi những ví dụ này là ngưỡng tối ưu cố định. Hệ quản trị cơ sở dữ liệu và engine phân tán có **cost-based optimizer** với thống kê và kỹ thuật riêng; phương án mặc định tốt nhất có thể thay đổi khi thống kê, bộ nhớ, dữ liệu hoặc index thay đổi.

## 9. Join trong SQL và cách kiểm chứng kế hoạch thực thi

Phép ghép làm giàu sự kiện với sản phẩm:

```sql
SELECT
    s.event_id,
    s.product_id,
    s.quantity,
    p.category_code
FROM sales_event AS s
LEFT JOIN product_reference AS p
    ON s.product_id = p.product_id;
```

`LEFT JOIN` giữ mọi dòng trái, nhưng nếu bảng phải có hai dòng cùng productId, dòng trái vẫn có thể bị nhân lên. **LEFT không đồng nghĩa một-một.** Nếu muốn đếm số sự kiện không match, có thể dùng `WHERE p.product_id IS NULL` trên kết quả left join *khi phía phải bảo đảm khóa join không null và điều kiện rõ ràng*; cũng có thể dùng `NOT EXISTS`/anti join.

### 9.1. Predicate trong `ON` và `WHERE`

Ví dụ chỉ ghép thông tin sản phẩm đang hoạt động nhưng vẫn giữ mọi event:

```sql
SELECT s.event_id, p.category_code
FROM sales_event AS s
LEFT JOIN product_reference AS p
    ON s.product_id = p.product_id
   AND p.is_active = TRUE;
```

Nếu chuyển điều kiện `p.is_active = TRUE` xuống `WHERE` mà không bổ sung ngữ nghĩa phù hợp, những dòng không match của `LEFT JOIN` có `p.is_active = NULL` sẽ bị loại, làm thay đổi tập kết quả. Tối ưu thực thi không được làm sai điều kiện outer join.

### 9.2. Đọc execution plan

Khi dùng SQL engine, cần xem phương án thực thi thực tế bằng công cụ như `EXPLAIN`; có thể dùng `EXPLAIN ANALYZE` nếu được phép chạy truy vấn thật trong môi trường kiểm soát. Những thông tin hữu ích:

- **Join strategy:** nested loop, hash join, merge join, broadcast/shuffle hoặc biến thể.
- **Estimated vs actual rows:** thống kê sai có thể khiến engine chọn build-side quá lớn hoặc đánh giá sai fanout.
- **Build/probe side, sort, index scan:** có tận dụng được dữ liệu đã sắp và index không.
- **Memory, spill, shuffle, bytes read:** join có vượt bộ nhớ hoặc tốn mạng quá mức không.
- **Skew, task duration:** có partition/worker chạy lâu hơn hẳn các phần còn lại không.

Các tên operator và cách thể hiện phụ thuộc engine. Không đưa gợi ý ép `HASH JOIN` hoặc `MERGE JOIN` vào query khi chưa có đo đạc cụ thể: optimizer có thể có lý do tốt để chọn kế hoạch khác.

## 10. Xử lý phân tán: broadcast, shuffle và khóa nóng

Trong hệ nhiều worker, chi phí join không chỉ là so khóa. Dữ liệu phải được **đưa về đúng nơi có thể so khớp**:

| Chiến lược | Mô tả | Đánh đổi |
|---|---|---|
| Broadcast hash join | Phát bảng nhỏ đến các worker; worker build hash rồi probe sự kiện cục bộ | Ít shuffle bảng lớn; dùng RAM nhân với số worker |
| Repartition/hash join | Phân phối hai phía theo cùng hàm hash của khóa, join tại partition tương ứng | Shuffle lớn; hot key có thể dồn vào một worker |
| Sort-merge phân tán | Repartition/range tương thích, sort mỗi phía trong partition rồi merge | Cần shuffle/sort/spill; có thể hợp lý với bảng lớn |
| Indexed/lookup join | Các worker tra dịch vụ hoặc index bên ngoài | Có thể tăng request mạng, latency và áp lực lên database/pool |

### 10.1. Skew ảnh hưởng thế nào?

Một khóa `P-1` xuất hiện rất nhiều ở phía trái và nhiều ở phía phải sẽ:

- Đẩy nhiều bản ghi cùng khóa về một partition nếu hash theo khóa.
- Tạo bucket lớn trong hash join hoặc nhóm trùng khóa lớn trong sort-merge.
- Phát số cặp khớp bằng `L_P-1 × R_P-1`, có thể gây áp lực lớn lên sink.

Nếu bảng phải là dimension **duy nhất theo khóa**, broadcast bảng nhỏ thường tránh phải shuffle toàn bộ sự kiện. Nếu cả hai phía có khóa nóng và join nhiều-nhiều, cần xem chiến lược skew-aware, tách khóa có kiểm soát và sao chép phía đối ứng đúng quy tắc để **không làm mất hoặc nhân đôi cặp khớp**. Không tự ý salt một phía rồi dùng equi-join như cũ.

### 10.2. Giới hạn tài nguyên và backpressure

Ngay cả khi CPU join nhanh, số dòng `K` rất lớn có thể làm downstream không theo kịp. Cần kiểm soát kích thước batch, số result in-flight, băng thông shuffle, dung lượng spill và queue. Không lưu toàn bộ kết quả trong `List` chỉ vì ví dụ Java làm vậy. Với phép join làm giàu một-một, validate bảng tra cứu trước join có thể là biện pháp hiệu quả nhất để tránh nhân bội ngoài ý muốn.

## 11. Streaming join: cửa sổ, trạng thái và thời gian hiệu lực

Join **hai luồng sự kiện** khác với việc ghép một luồng sự kiện với một bảng tham chiếu nhỏ đã có snapshot.

### 11.1. Stream–table join

Một luồng order event có thể tra bảng sản phẩm, khách hàng hoặc tỷ giá để làm giàu:

- Với bảng nhỏ, worker có thể giữ snapshot/cache theo khóa và thực hiện lookup tương tự hash join.
- Với bảng cập nhật theo thời gian, phải chọn rõ dùng **bản hiện tại tại processing time** hay **bản có hiệu lực tại event time**.
- Nếu cần báo cáo lịch sử có thể tái lập, sự kiện quá khứ thường phải được join với phiên bản tham chiếu phù hợp tại thời điểm được định nghĩa, không tùy tiện dùng bản mới nhất.
- Cache có TTL không tự bảo đảm đúng lịch sử khi reference data thay đổi; cần snapshot/version hoặc lưu lịch sử.

Ví dụ mapping danh mục P-1 thay đổi tại 2026-01-01. Sự kiện có `eventTime = 2025-12-31` được xử lý lại vào 2026-02-01: nếu nghiệp vụ yêu cầu danh mục **tại ngày sự kiện**, lookup phải xét `validFrom <= eventTime < validTo`, không chỉ dùng danh mục mới của ngày xử lý.

### 11.2. Stream–stream join

Giả sử cần ghép luồng `OrderCreated` với `PaymentCompleted` theo `orderId` trong tối đa 30 phút kể từ thời điểm tạo đơn. Không thể giữ mọi bản ghi mãi; hệ thống thường cần **state có khóa** cho hai phía, điều kiện thời gian và chính sách late event:

```mermaid
flowchart LR
    A[OrderCreated stream] --> C[Chuẩn hóa và partition theo orderId]
    B[PaymentCompleted stream] --> D[Chuẩn hóa và partition theo orderId]
    C --> E[State đơn hàng theo khóa/thời gian]
    D --> F[State thanh toán theo khóa/thời gian]
    E --> G[Kiểm tra khóa và khoảng thời gian]
    F --> G
    G --> H[Phát các cặp hợp lệ]
    H --> I[Sink / tổng hợp]
    E --> J[Watermark / TTL / checkpoint]
    F --> J
```

Với interval join, chỉ các cặp thỏa **khóa và điều kiện thời gian** được ghép. **Watermark** giúp quyết định khi nào bản ghi đã quá cũ để còn cần giữ cho khả năng match hợp lệ; **allowed lateness** quyết định xử lý sự kiện đến muộn và thời điểm chốt/thu hồi kết quả. Nếu dọn state sớm, một bản ghi đến muộn đúng hợp đồng có thể không tìm được phía đối ứng.

Với **outer join streaming**, muốn khẳng định “không có match” đôi khi phải **chờ hết khoảng thời gian có thể xuất hiện đối ứng**, thay vì lập tức xuất `NULL` như xử lý batch. Một số framework có thể phát kết quả tạm rồi cập nhật/retract; cần xem hợp đồng sink và chính sách công bố.

### 11.3. Checkpoint, retry và tính đúng

Join streaming thường phải đồng bộ:

1. Vị trí đọc từ hai nguồn.
2. State đang chờ match của hai phía.
3. Cặp kết quả đã phát và trạng thái ghi sink.
4. Phiên bản dữ liệu tham chiếu hoặc cấu hình điều kiện join.

Nếu tiến trình chết sau khi ghi kết quả nhưng trước khi commit/checkpoint, replay có thể tạo cặp trùng. Hash join, merge join hay nested loop đều không **tự tạo exactly-once**. Cần checkpoint nhất quán với state/sink, transaction hoặc cơ chế idempotency theo khóa cặp ghép. Không gộp các bản ghi thanh toán khác nhau chỉ vì cùng `orderId` nếu nghiệp vụ cho phép nhiều lần thanh toán hợp lệ.

## 12. Chuẩn hóa khóa, null và lỗi dữ liệu

Trước khi chọn thuật toán, hãy kiểm tra hợp đồng dữ liệu:

- **Kiểu dữ liệu:** `"001"` có thể là mã khác `"1"`; ép sang số rồi quay lại chuỗi có thể làm hỏng khóa.
- **Nguồn/tenant:** cùng `customerId` có thể xuất hiện ở nhiều hệ thống; cần khóa ghép gồm phạm vi khi cần.
- **Chữ hoa/thường và Unicode:** chuẩn hóa đồng nhất hai phía theo quy tắc đã được xác nhận. Không tự bỏ dấu hoặc dấu nối nếu có nguy cơ gộp nhầm mã.
- **Khóa thiếu:** trong SQL, `NULL = NULL` không cho kết quả true; các API Java như `Objects.equals(null, null)` có ngữ nghĩa khác, nên phải quyết định tường minh.
- **Bảng tham chiếu trùng:** nếu nghiệp vụ cần mapping một-một, phát hiện trước khi join. Nếu có lịch sử hiệu lực, phải kiểm tra chồng lấn khoảng thời gian.
- **Sự kiện trùng:** áp dụng dedup đúng khóa trước khi join nếu mỗi sự kiện chỉ được phép đóng góp một lần; tránh loại mất các cập nhật hợp lệ.
- **Bản ghi sai cấu trúc:** đưa vào luồng lỗi/quarantine có thống kê hoặc chặn batch theo chính sách; không bỏ âm thầm rồi tuyên bố join đúng.

### Join theo nhiều cột

Nếu khóa là `(tenantId, productId)`, trong Java nên dùng một `record JoinKey(String tenantId, String productId)` làm khóa map; trong SQL phải đưa **cả hai** cột vào điều kiện `ON`. Ghép chuỗi bằng dấu phân cách không escape có thể gây va chạm. Các phép so khóa và comparator phải nhất quán trên cùng miền khóa.

## 13. Kiểm chứng kết quả của join

### 13.1. Bất biến cho dữ liệu mẫu

| Chỉ số | Giá trị kỳ vọng |
|---|---:|
| Dòng sự kiện bên trái | 4 |
| Dòng tham chiếu bên phải | 3 |
| Dòng inner join | 5 |
| Dòng trái có ít nhất một match | 3 |
| Dòng trái không match | 1 |
| Dòng left join | 6 |

Với `LEFT JOIN` trên dữ liệu mẫu, E-04 được giữ thêm một dòng `(E-04, NULL)`, còn các match khác giữ nguyên, nên số dòng là 6. **Không có công thức tổng quát `leftJoinRows = leftRows + rightRows`**.

Đối với left join, mỗi dòng trái có ít nhất một match đóng góp bằng **số dòng match của nó**; mỗi dòng trái không có match đóng góp một dòng giá trị trống. Vì vậy:

```text
LEFT JOIN rows
  = INNER JOIN matched pairs
    + number of left rows with zero matches
```

Số dòng left join luôn **ít nhất bằng số dòng trái** với ngữ nghĩa left join chuẩn, nhưng có thể lớn hơn rất nhiều nếu phía phải trùng khóa.

### 13.2. Đối chiếu bằng đa tập và khóa

Khi so sánh ba thuật toán, **không** chỉ so `count` vì hai kết quả sai có thể cùng số dòng. Cần so sánh:

1. Tập các cặp `(leftRecordId, rightRecordId)` và **số lần mỗi cặp xuất hiện**.
2. Số dòng trái có match/không match; số giá trị khóa `null` hoặc chưa map.
3. Tổng số match theo từng khóa, nhất là các khóa top-frequency.
4. Các bất biến của phép tổng hợp phía sau: chẳng hạn doanh thu **sau join làm giàu một-một** phải bằng doanh thu của tập sự kiện hợp lệ trước join nếu không loại dòng.
5. Độ ổn định khi thay đổi thứ tự đầu vào, partition, số worker và khi retry/replay.

Trong ví dụ, một sales record E-01 sẽ được xuất hai lần vì phía phải có hai danh mục P-1. Nếu mục tiêu nghiệp vụ là “mỗi event thuộc đúng một danh mục”, tổng `quantity` sau inner join là `1×2 + 2×2 + 1×1 = 7`, trong khi tổng đầu vào là `1+2+1+1 = 5`. Chênh lệch này là dấu hiệu **mô hình mapping không hợp lệ cho mục tiêu báo cáo**, không phải lỗi ngẫu nhiên do thuật toán hash hay merge.

### 13.3. Các trường hợp kiểm thử

| Bộ dữ liệu | Điều cần kiểm tra |
|---|---|
| Một hoặc cả hai phía rỗng | Inner trả rỗng; left giữ đúng các dòng trái nếu phải rỗng |
| Khóa duy nhất ở cả hai phía | Số match đúng và không nhân bội |
| Một khóa xuất hiện nhiều lần ở cả hai phía | Phát đủ tích số dòng `L_k × R_k` |
| Khóa `null` hoặc rỗng | Theo đúng hợp đồng null/invalid; không ghép vô tình |
| Khóa khác chữ hoa/thường hoặc mã có số 0 đầu | Chuẩn hóa đồng nhất, không gộp sai |
| Một phía có nhiều key nóng | Đo fanout, thời gian xử lý, skew và trạng thái |
| Hai nguồn đã sắp nhưng có nhóm khóa trùng | Sort-merge không bỏ sót cặp |
| Join many-to-many sau dedup | Phân biệt bản trùng do gửi lại với kết quả nhân bội hợp lệ |
| Phân vùng lại/sắp lại thứ tự nguồn | Đa tập kết quả không đổi dù thứ tự xuất có thể đổi |
| Streaming có late event và restart | Match và trạng thái sink đúng theo watermark/checkpoint |
| Lookup bảng phiên bản lịch sử | Event time chọn đúng bản ghi có hiệu lực |

### 13.4. Các chỉ số khi vận hành

Theo dõi `input_left_count`, `input_right_count`, `output_count`, `matched_left_count`, `unmatched_left_count`, `match_rate`, fanout lớn nhất/theo percentile, top khóa trùng, RAM của build-side, spill bytes, shuffle bytes, thời gian chờ nguồn lookup, lag, state size, checkpoint latency và p95/p99 thời gian xử lý.

Một **output_count** tăng mạnh có thể do dữ liệu tham chiếu bị lặp, một sự kiện có nhiều bản sao, hoặc thay đổi hợp lệ trong nghiệp vụ; phải điều tra theo khóa và phiên bản mapping, không chỉ đặt ngưỡng lỗi trên số dòng tổng.

## 14. Những sai lầm thường gặp

1. **Chọn thuật toán chỉ từ tên, không xem số dòng sau lọc và kích thước kết quả.** Fanout có thể lớn hơn rất nhiều đầu vào.
2. **Dùng nested-loop quét toàn bộ hai bảng lớn khi có equi-join tốt hơn.** Công việc `N×M` nhanh chóng bùng nổ.
3. **Dùng `Map<Key, Row>` và ghi đè khóa trùng.** Vô tình biến many-to-many thành lookup tùy tiện, mất match.
4. **Coi hash join luôn có bộ nhớ nhỏ.** Build-side lớn có thể tràn RAM hoặc phải spill.
5. **Coi sort-merge chỉ cần so một cặp cho mỗi khóa.** Bỏ mất tích các nhóm có khóa trùng.
6. **Tưởng rằng hai partition sorted có thể nối trực tiếp thành sorted toàn cục.** Thiếu ràng buộc phân vùng và merge.
7. **Mong hash join hoặc SQL join mặc định xuất dòng theo thứ tự nguồn.** Kết quả cần `ORDER BY`/sort riêng nếu thứ tự là yêu cầu.
8. **Không kiểm tra khóa nguồn và phiên bản mapping.** Join sai hoặc không tái lập được báo cáo lịch sử.
9. **Dùng `LEFT JOIN` nhưng đặt điều kiện bảng phải ở `WHERE` làm rơi dòng không match.**
10. **Hash theo khóa nóng mà không đo skew.** Một worker thành nút nghẽn, nhất là với kết quả many-to-many.
11. **Đánh đồng join streaming với join batch.** Thiếu watermark, TTL, quản lý state và kết quả outer join chờ match.
12. **Dựa vào đúng số lượng dòng mà không so nội dung cặp ghép.** Hai thuật toán có thể cùng số dòng nhưng ghép sai khóa.

## 15. Bài tập vận dụng

**Bài 1 — Tính fanout.** Phía trái có 3 dòng khóa A, 2 dòng khóa B và 1 dòng khóa C. Phía phải có 4 dòng khóa A, 1 dòng khóa B, không có C. Tính số dòng inner join, số dòng left join và số dòng trái không match.

**Bài 2 — Lựa chọn thuật toán.** Có 5 triệu sự kiện và 8.000 dòng tham chiếu nhỏ đủ RAM; hai phía chưa sorted, điều kiện là bằng `productId`. Hãy phân tích vì sao hash/broadcast hash join thường đáng xem xét; liệt kê những kiểm tra còn thiếu trước khi kết luận.

**Bài 3 — Nested loop có index.** Có 200 order sau lọc và bảng sản phẩm rất lớn có index trên `productId`. Khi nào indexed nested loop có thể cạnh tranh với hash join? Cần đo số lần lookup, selectivity và độ trễ I/O ra sao?

**Bài 4 — Sort-merge và khóa trùng.** Hai phía đều sorted; khóa X xuất hiện 5 lần bên trái và 7 lần bên phải. Thuật toán merge phải phát bao nhiêu cặp? Một triển khai tăng đồng thời cả hai con trỏ sau mỗi match sẽ sai thế nào?

**Bài 5 — Tính đúng đắn.** Sửa `JoinAlgorithmsDemo` để xuất `LEFT JOIN`, biểu diễn dòng không match bằng `Optional<Product>` hoặc một record có trạng thái rõ ràng. Chứng minh số dòng của dữ liệu mẫu là 6.

**Bài 6 — Streaming.** Luồng OrderCreated và PaymentCompleted join trong 30 phút theo event time. Mô tả state cần lưu ở hai phía, khi nào được dọn và tác động của payment đến muộn sau khi watermark tiến qua ngưỡng.

**Bài 7 — Khóa lịch sử.** Bảng danh mục của P-1 thay đổi theo thời gian. Chọn cách join một sự kiện phát sinh trước ngày thay đổi nhưng được xử lý sau ngày thay đổi, nếu mục tiêu là báo cáo theo danh mục ở thời điểm phát sinh.

**Bài 8 — Skew và đối soát.** Một khóa xuất hiện 50.000 lần ở mỗi phía. Tại sao chỉ tăng số partition không giải quyết hết vấn đề? Nếu nghiệp vụ đòi mỗi sản phẩm có đúng một dòng tham chiếu, nên sửa dữ liệu hoặc thuật toán?

### Gợi ý cho bài 1

`INNER JOIN` tạo `3×4 + 2×1 + 1×0 = 14` cặp. Có một dòng trái khóa C không match, nên `LEFT JOIN` tạo `14 + 1 = 15` dòng. Các dòng thuộc khóa A và B vẫn giữ fanout tương ứng; left join không tự khử trùng.

## 16. Ghi nhớ

**Nested-loop join** thích hợp khi tập dữ liệu nhỏ, có index hữu ích hoặc điều kiện ghép đặc biệt; **hash join** thường hiệu quả với equi-join khi có thể xây dựng bảng băm phù hợp; **sort-merge join** phát huy lợi thế khi dữ liệu đã sắp hoặc có kế hoạch sort/merge tốt. Cả ba là **chiến lược thực thi**, không thay thế hợp đồng về khóa, null, cardinality, inner/outer join và thời gian hiệu lực.

Trong DATA_PROCESSING, hãy **chuẩn hóa khóa và kiểm tra bảng tham chiếu trước**, đo `N`, `M`, số khóa phân biệt và fanout `K`; sau đó đánh giá RAM, thứ tự, index, shuffle, skew và khả năng spill. Với streaming cần thêm state, watermark, late event và checkpoint. Cuối cùng, kiểm chứng **đa tập cặp kết quả** và các bất biến nghiệp vụ sau join, bởi một pipeline ghép nhanh nhưng làm mất hoặc nhân đôi dữ liệu vẫn là pipeline không đúng.
