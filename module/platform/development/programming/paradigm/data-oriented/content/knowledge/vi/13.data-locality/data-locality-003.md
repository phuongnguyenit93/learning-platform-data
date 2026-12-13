# Giảm lần theo chuỗi tham chiếu trong đường xử lý thường chạy

Trong **DATA_ORIENTED_PROGRAMMING**, hiệu năng thường được quyết định bởi cách dữ liệu được tổ chức và truy cập, không chỉ bởi số phép cộng hay phép nhân trong mã nguồn. Một đường xử lý có thể phải đi từ đơn hàng tới khách hàng, từ khách hàng tới địa chỉ, từ địa chỉ tới khu vực rồi mới tìm được quy tắc tính phí. Mỗi bước phụ thuộc vào kết quả của bước trước tạo ra một **chuỗi lần giải tham chiếu** (*pointer chasing*). Khi các đối tượng nằm ở nhiều vị trí bộ nhớ, CPU có thể phải chờ nhiều lần để lấy dữ liệu.

Bài học thuộc chương **Tính cục bộ**. Ta sẽ nhận diện chuỗi tham chiếu trong đường xử lý nóng, phân biệt chi phí độ trễ với băng thông, gom những trường thường dùng vào một biểu diễn thuận tiện cho phép tính và đo hiệu quả của thay đổi. Mục tiêu là làm cho dữ liệu cần thiết được truy cập có trật tự, đồng thời giữ hợp đồng rõ ràng, quyền sở hữu được kiểm soát và tính đúng đắn của mô hình nghiệp vụ.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Nhận diện **pointer chasing** và giải thích vì sao một chuỗi tải dữ liệu phụ thuộc có thể làm CPU khó tận dụng song song bộ nhớ.
- Phân biệt số lần giải tham chiếu, cache miss, TLB miss và page fault; không gộp chúng thành một khái niệm “truy cập RAM chậm”.
- Chuyển một đường xử lý từ nhiều lần đi theo object sang một **hot projection** hoặc các cột dữ liệu liên tiếp khi điều đó phù hợp.
- So sánh AoS, SoA, mảng phẳng, ID/index và cache dữ liệu dẫn xuất.
- Thiết kế snapshot hoặc batch với hợp đồng về nguồn dữ liệu, phiên bản, thứ tự, quyền ghi và thời điểm làm mới.
- Đánh giá cải tiến bằng benchmark và profiling trên workload đại diện, thay vì chỉ đếm số dấu chấm trong mã.

## 2. Pointer chasing là gì?

Xét mô hình đơn hàng:

```text
Order
  └── Customer
        └── Address
              └── Region
                    └── TaxRule
```

Nếu mỗi lần tính tổng phải đọc thuế, chương trình có thể lần theo chuỗi:

1. Đọc tham chiếu `order.customer`.
2. Từ Customer, đọc `address`.
3. Từ Address, đọc `regionCode`.
4. Dùng mã khu vực để tra cứu `TaxRule`.
5. Đọc `taxBasisPoints` rồi mới thực hiện phép tính.

Đây là một chuỗi **tải phụ thuộc**: chưa biết địa chỉ của bước kế tiếp cho đến khi đã đọc được dữ liệu ở bước hiện tại. CPU có thể thực hiện một số công việc độc lập khác trong lúc chờ, nhưng khó bắt đầu tải tiếp theo của chính chuỗi đó trước khi biết con trỏ cần dùng.

Pointer chasing không có nghĩa mọi truy cập object đều chậm. Nếu dữ liệu đã nằm trong cache, object được cấp phát gần nhau, hoặc JIT tối ưu tốt, chi phí có thể thấp. Vấn đề cần quan tâm là một đường xử lý nóng phải thực hiện nhiều lần tải phụ thuộc trên dữ liệu phân tán, khiến **độ trễ** khó được che giấu.

### Sơ đồ hai kiểu truy cập

```mermaid
flowchart TD
    subgraph P["Chuỗi tham chiếu phụ thuộc"]
      A["Order"] --> B["Customer"]
      B --> C["Address"]
      C --> D["Region"]
      D --> E["TaxRule"]
    end
    subgraph F["Dữ liệu đã gom cho phép tính"]
      X["Hot row / cột dữ liệu"] --> Y["Giá, số lượng, thuế"]
      Y --> Z["Tính theo lô"]
    end
```

Hình thứ hai là một cách tổ chức dữ liệu sau bước chuẩn bị. Nó không khẳng định nguồn dữ liệu phải được lưu phẳng như vậy trong mọi hệ thống. Ta có thể giữ mô hình nghiệp vụ giàu ý nghĩa ở nguồn, rồi tạo một **projection** phù hợp cho phép tính lặp lại nhiều lần.

## 3. Vì sao chuỗi tải phụ thuộc có thể đắt?

CPU hiện đại có nhiều tầng lưu trữ và cơ chế dự đoán để tránh phải chờ RAM cho mỗi lần đọc:

| Thành phần | Vai trò khái quát | Điều có thể xảy ra trong đường xử lý |
| --- | --- | --- |
| Thanh ghi và cache L1 | Giữ dữ liệu/lệnh gần lõi CPU | Truy cập rất nhanh khi dữ liệu đã có sẵn |
| Cache L2/L3 | Giữ thêm dữ liệu với dung lượng lớn hơn, thường có độ trễ cao hơn L1 | Một lần tải có thể phải đi xuống tầng cache khác |
| RAM | Chứa các trang bộ nhớ đang cư trú | Truy cập có độ trễ cao hơn cache |
| TLB | Cache thông tin dịch địa chỉ ảo sang vật lý | TLB miss có thể cần page-table walk |
| Bộ dự đoán và prefetch | Dự đoán nhánh hoặc yêu cầu dữ liệu sắp cần | Dễ tận dụng hơn với mẫu truy cập có trật tự |

**Độ trễ (latency)** là thời gian chờ một lần truy cập hoặc thao tác hoàn tất. **Băng thông (bandwidth)** là lượng dữ liệu có thể chuyển trong một đơn vị thời gian. Một thuật toán quét mảng lớn có thể đọc rất nhiều byte nhưng đạt băng thông tốt vì các yêu cầu tuần tự và có thể được prefetch. Một thuật toán lần theo hàng triệu con trỏ có thể đọc tổng số byte ít hơn nhưng vẫn chậm vì từng lần tải tiếp theo phụ thuộc lần trước.

Đây là lý do “ít byte hơn” và “ít phép toán hơn” chưa đủ để dự đoán tốc độ. Cần xem dữ liệu có được truy cập theo cụm không, có tái sử dụng không, và CPU có thể giữ nhiều yêu cầu độc lập đang chờ hay không.

## 4. Bốn hiện tượng không nên nhầm lẫn

| Hiện tượng | Cái gì bị thiếu hoặc phải xử lý? | Hệ quả thường gặp |
| --- | --- | --- |
| **Pointer chasing** | Chương trình cần đọc tham chiếu để biết địa chỉ dữ liệu tiếp theo | Tạo chuỗi tải phụ thuộc; khó khai thác song song bộ nhớ |
| **Cache miss** | Dòng dữ liệu không có trong cấp cache đang tra cứu | Phải lấy từ cấp cache thấp hơn hoặc RAM |
| **TLB miss** | Bản dịch trang ảo chưa có trong TLB | Có thể cần tra bảng trang để hoàn tất dịch địa chỉ |
| **Page fault** | Ánh xạ hoặc quyền trang cần hệ điều hành xử lý | Có thể cấp trang, xử lý copy-on-write, đọc dữ liệu lưu trữ hoặc báo lỗi |

Một chuỗi tham chiếu có thể gây cache miss, nhưng không phải lần giải tham chiếu nào cũng là cache miss. Tương tự, một cache miss không nhất thiết đi kèm TLB miss; page fault cũng không phải tên khác của cache miss. Khi profiling, hãy xem đúng bộ đếm và điều kiện của nền tảng.

## 5. Nhìn vào một đường xử lý nóng

Giả sử ứng dụng tính tổng tiền sau thuế cho nhiều dòng đơn hàng. Mỗi dòng có giá và số lượng, còn thuế phụ thuộc khu vực của khách hàng. Mô hình object dễ đọc:

```java
record TaxRule(int taxBasisPoints) {}
record Region(String code, TaxRule taxRule) {}
record Address(Region region) {}
record Customer(Address address) {}
record OrderLine(Customer customer, int unitPriceCents, int quantity) {}
```

Một vòng lặp có thể lần theo nhiều trường:

```java
static long totalWithTaxNested(java.util.List<OrderLine> lines) {
    long total = 0;
    for (OrderLine line : lines) {
        int taxBps = line.customer()
                         .address()
                         .region()
                         .taxRule()
                         .taxBasisPoints();
        long subtotal = (long) line.unitPriceCents() * line.quantity();
        long tax = subtotal * taxBps / 10_000;
        total += subtotal + tax;
    }
    return total;
}
```

Đoạn mã giả định các tham chiếu không null và các giá trị đã được kiểm tra. Với mỗi dòng, nó đi qua Customer → Address → Region → TaxRule. Nếu hàng nghìn dòng cùng dùng một khách hàng, một số dữ liệu có thể được tái sử dụng trong cache; nếu dòng trải trên nhiều khách hàng/đối tượng phân tán, các lần tải phụ thuộc có thể khó được che giấu.

Điểm cần xem xét không phải là xóa toàn bộ mô hình object. Ta cần hỏi: **đường xử lý nóng có thực sự cần cả chuỗi đối tượng ở mỗi phần tử không?** Nếu thuế đã được xác định theo snapshot khi chuẩn bị đơn, phép tính lặp có thể chỉ cần ba số: giá, số lượng và thuế suất.

## 6. Tạo hot projection thay vì lần lại chuỗi mỗi lần

Một **hot projection** là biểu diễn dẫn xuất chứa những trường mà một nhóm phép xử lý thường xuyên cần. Ví dụ:

```text
OrderLine + Customer + Address + Region + TaxRule
                    │
                    │ resolve một lần
                    ▼
HotLine:
  unitPriceCents
  quantity
  taxBasisPoints
```

Phần chuẩn bị cần tra cứu thông tin khu vực và kiểm tra tham chiếu. Sau đó, vòng lặp tính tổng đọc các giá trị đã được đặt cạnh nhau hoặc theo các cột liên tiếp. Ta đổi một số chi phí tra cứu ban đầu lấy đường xử lý lặp lại đơn giản hơn.

Một ví dụ Java 17 rút gọn:

```java
record HotLine(int unitPriceCents, int quantity, int taxBasisPoints) {}

static long totalWithTaxHot(java.util.List<HotLine> lines) {
    long total = 0;
    for (HotLine line : lines) {
        long subtotal =
            (long) line.unitPriceCents() * line.quantity();
        long tax =
            subtotal * line.taxBasisPoints() / 10_000;
        total += subtotal + tax;
    }
    return total;
}
```

Đường tính toán không còn phải đi qua Customer, Address và Region. Tuy nhiên, `HotLine` vẫn là mảng/list tham chiếu tới record nếu được lưu như `List<HotLine>`; nó chưa phải SoA primitive arrays. Ta đã **giảm độ sâu truy cập**, nhưng nếu dữ liệu cực lớn và vòng lặp chỉ dùng một vài trường số, có thể tiếp tục đánh giá layout theo cột.

### Khi nào projection có ích?

- Một nhóm phép tính chạy lặp đi lặp lại trên cùng snapshot.
- Việc tra cứu chuỗi tham chiếu có chi phí đáng kể so với bước tính.
- Chỉ một số trường trong mô hình lớn được dùng trên đường nóng.
- Có ranh giới rõ về thời điểm tạo snapshot và khi nào cần làm mới.

### Khi nào projection có thể gây hại?

- Chỉ xử lý dữ liệu một lần, nên chi phí tạo projection không được bù lại.
- Dữ liệu nguồn thay đổi liên tục, projection phải xây lại quá thường xuyên.
- Projection sao chép quá nhiều trường hoặc tạo một cache không có chính sách vô hiệu hóa.
- Quy tắc nghiệp vụ cần dữ liệu thời gian thực, nhưng projection cũ vẫn được dùng như dữ liệu hiện hành.

## 7. Java 17: chuyển một batch sang các cột primitive

Nếu phép tính chỉ cần giá, số lượng và thuế suất, có thể lưu chúng trong các mảng primitive song song. Ví dụ dưới đây có một lớp bao đóng để giữ quyền sở hữu các buffer; không công khai trực tiếp mảng nội bộ.

```java
import java.util.List;
import java.util.Objects;

record TaxRule(int taxBasisPoints) {}
record Region(String code, TaxRule taxRule) {}
record Address(Region region) {}
record Customer(Address address) {}
record OrderLine(Customer customer, int unitPriceCents, int quantity) {}

final class HotBatch {
    private final int[] prices;
    private final int[] quantities;
    private final int[] taxBasisPoints;

    // Các mảng phải mới được tạo hoặc được chuyển quyền sở hữu vào đây.
    private HotBatch(int[] prices, int[] quantities, int[] taxBasisPoints) {
        if (prices.length != quantities.length ||
            prices.length != taxBasisPoints.length) {
            throw new IllegalArgumentException("Column length mismatch");
        }
        this.prices = prices;
        this.quantities = quantities;
        this.taxBasisPoints = taxBasisPoints;
    }

    static HotBatch from(List<OrderLine> source) {
        Objects.requireNonNull(source, "source");
        int size = source.size();
        int[] prices = new int[size];
        int[] quantities = new int[size];
        int[] tax = new int[size];

        for (int i = 0; i < size; i++) {
            OrderLine line = Objects.requireNonNull(source.get(i), "line");
            Customer customer = Objects.requireNonNull(line.customer(), "customer");
            Address address = Objects.requireNonNull(customer.address(), "address");
            Region region = Objects.requireNonNull(address.region(), "region");
            TaxRule rule = Objects.requireNonNull(region.taxRule(), "taxRule");

            if (line.unitPriceCents() < 0 || line.quantity() < 0) {
                throw new IllegalArgumentException("Negative price or quantity");
            }
            int bps = rule.taxBasisPoints();
            if (bps < 0 || bps > 100_000) {
                throw new IllegalArgumentException("Invalid tax rate");
            }

            prices[i] = line.unitPriceCents();
            quantities[i] = line.quantity();
            tax[i] = bps;
        }
        return new HotBatch(prices, quantities, tax);
    }

    int size() {
        return prices.length;
    }

    long totalWithTaxCents() {
        long total = 0;
        for (int i = 0; i < prices.length; i++) {
            long subtotal = Math.multiplyExact(
                (long) prices[i], quantities[i]
            );
            long tax = Math.multiplyExact(
                subtotal, taxBasisPoints[i]
            ) / 10_000;
            total = Math.addExact(total, Math.addExact(subtotal, tax));
        }
        return total;
    }
}
```

Đây là ví dụ về **batch projection**: mỗi dòng chỉ đi qua chuỗi tham chiếu một lần trong `from`; vòng tính tổng sau đó đọc ba mảng primitive. Các mảng được tạo mới bên trong và không thoát ra ngoài, nên lớp giữ quyền sở hữu độc quyền. Lớp không có thao tác sửa, và các phương thức chỉ đọc dữ liệu; nếu cần công bố snapshot cho nhiều nơi, có thể bổ sung API đọc an toàn hoặc tạo bản sao theo hợp đồng.

Các giới hạn ví dụ cần hiểu rõ:

- `taxBasisPoints` dùng đơn vị điểm cơ bản, 10.000 = 100%; ví dụ cho phép tối đa 100.000 (1.000%). Miền thật phải đến từ nghiệp vụ.
- Phép tính dùng số nguyên cent và chia nguyên, nên phần thuế lẻ dưới một cent bị bỏ theo quy tắc làm tròn xuống. Nếu nghiệp vụ cần làm tròn gần nhất hoặc theo từng dòng/tổng hóa đơn, phải định nghĩa chính xác.
- `Math.multiplyExact` và `Math.addExact` báo tràn số thay vì âm thầm cuộn vòng; chính sách lỗi và kích thước tối đa của batch cần được quy định.
- `HotBatch.from` giả định nguồn là snapshot không bị thay đổi đồng thời trong lúc duyệt. Nếu một thread khác có thể thay danh sách hoặc object con, cần snapshot/đồng bộ trước khi chuẩn bị batch.

## 8. AoS, SoA và mức độ lần theo tham chiếu

Ba dạng biểu diễn thường được cân nhắc:

| Dạng | Minh họa | Truy cập phù hợp | Đánh đổi |
| --- | --- | --- | --- |
| **AoS theo object** | `OrderLine[]` hoặc `List<OrderLine>` | Xử lý một bản ghi với nhiều trường và hành vi liên quan | Có tham chiếu và object; các trường có thể phân tán |
| **Hot record** | `HotLine[]` chỉ chứa trường cần cho phép tính | Giảm chuỗi object và bỏ dữ liệu lạnh | Vẫn có mảng tham chiếu tới record; projection tốn bước tạo |
| **SoA** | `int[] prices`, `int[] quantities`, `int[] tax` | Quét cột, vector hóa và xử lý hàng loạt | Phải giữ độ dài/chỉ số đồng bộ; không tự biểu diễn danh tính |

Không nên gọi mọi SoA là “không có pointer chasing”. Một phép truy cập theo ID vẫn có thể cần tra index hoặc hash map. SoA giúp đường quét theo chỉ số liên tiếp tránh giải tham chiếu object cho từng trường; nếu chỉ số được lấy ngẫu nhiên từ một bảng tra cứu, locality có thể vẫn kém.

### Mảng phẳng và index

Với dữ liệu có ID ổn định, có thể tạo ánh xạ `entityId → index`, sau đó truy cập các cột theo cùng index. Cần bảo đảm:

- Index hợp lệ trong miền của tất cả các cột.
- Việc xóa/thêm entity không làm ID cũ vô tình trỏ sang entity khác.
- Mọi cột được cập nhật đồng bộ; không xóa phần tử ở cột này mà quên cột kia.
- Snapshot và mapping có cùng phiên bản.

Nếu ID là chuỗi hoặc thưa, có thể cần map từ ID sang index. Tra cứu map vẫn có chi phí hash và indirection, nhưng sau khi có index, một batch có thể xử lý tuần tự các cột. Không nên giả định chi phí tra ID biến mất; ta chỉ **đưa nó ra khỏi vòng lặp nóng** nếu có thể.

## 9. Hot/cold splitting: chỉ mang theo dữ liệu cần thiết

Một object nghiệp vụ có thể chứa nhiều trường:

```text
Customer:
  customerId
  displayName
  avatarUrl
  address
  taxRegion
  supportNotes
  marketingPreferences
  auditMetadata
```

Nếu vòng tính thuế chỉ cần `taxRegion`, việc kéo toàn bộ Customer và các trường UI/ghi chú vào đường xử lý nóng có thể tạo nhiều truy cập không cần thiết. **Hot/cold splitting** tách các trường được dùng thường xuyên trong phép tính khỏi dữ liệu ít dùng:

```text
Hot customer data:
  customerIndex
  taxBasisPoints

Cold customer data:
  displayName
  avatarUrl
  supportNotes
  marketingPreferences
  auditMetadata
```

Không nhất thiết phải sao chép tất cả trường nóng thành một object mới cho mỗi đơn. Có thể tra cứu và gom chúng theo batch, hoặc tạo snapshot cột được tái sử dụng trong một khoảng thời gian. Điều quan trọng là ghi rõ **projection lấy từ phiên bản nào**, và dữ liệu nào được phép stale.

Hot/cold splitting cũng không đồng nghĩa xóa dữ liệu lạnh. Khi cần hiển thị hoặc audit, hệ thống vẫn lấy dữ liệu từ nguồn phù hợp. Một projection nóng không nên bị dùng thay nguồn sự thật nếu nó không chứa đủ hợp đồng và vòng đời của dữ liệu gốc.

## 10. Gom thao tác và tái sử dụng kết quả tra cứu

Một mẫu gây tốn kém là lặp qua từng dòng, tra cùng một dữ liệu tham chiếu nhiều lần:

```java
for (OrderLine line : lines) {
    // Có thể lặp lại nhiều lần việc giải chuỗi Customer -> Region -> Rule.
    process(line.customer().address().region().taxRule(), line);
}
```

Nếu nhiều dòng dùng cùng khách hàng hoặc khu vực, có thể gom theo khóa hoặc tạo cache cục bộ cho một batch:

```text
Batch đầu vào
  ├── resolve customer/region/rule
  ├── lưu kết quả tra cứu theo khóa
  └── tính từng dòng bằng dữ liệu đã resolve
```

Đây là **memoization/projection trong phạm vi batch**, không phải lý do để thêm cache toàn cục mặc định. Cache cục bộ có vòng đời ngắn, dễ gắn với snapshot; cache lâu dài cần chính sách hết hạn, vô hiệu hóa và phiên bản. Nếu quy tắc thuế thay đổi giữa lúc batch chạy, phải quyết định batch dùng snapshot cũ hay hủy và tính lại.

Có thể gom các dòng theo khu vực, tính phần dùng chung một lần, hoặc sắp xếp dữ liệu theo khóa để xử lý các phần tử liên quan gần nhau. Nhưng việc sắp xếp cũng có chi phí và có thể thay đổi thứ tự đầu ra; nếu thứ tự là một phần hợp đồng, phải lưu chỉ số nguồn hoặc dùng một cấu trúc nhóm giữ thứ tự tương ứng.

## 11. ECS: giảm chuỗi tham chiếu trong hệ thống cập nhật thực thể

Trong **Entity Component System (ECS)**, một entity thường là ID; các component như Position, Velocity, Health được lưu riêng; system xử lý tập entity có các component cần thiết. Thay vì đi từ entity tới một object tổng hợp rồi truy cập nhiều trường lồng nhau, system có thể duyệt các component theo một nhóm dữ liệu.

Ví dụ hệ thống chuyển động chỉ cần:

```text
Position: x[], y[]
Velocity: vx[], vy[]

for each active entity i:
    x[i] += vx[i] * dt
    y[i] += vy[i] * dt
```

Các mảng liên tiếp có thể cải thiện locality và tạo điều kiện cho vectorization. Tuy nhiên, ECS cần giải quyết **archetype/chunk**, thêm/xóa component, ánh xạ ID sang slot, di chuyển entity giữa nhóm, và quy tắc khi nhiều system đọc/ghi cùng component. Nếu một system phải nhảy từ entity tới các object tùy ý ngoài ECS, pointer chasing vẫn xuất hiện.

ECS là một mô hình tổ chức dữ liệu và xử lý, không phải một bảo đảm hiệu năng. Với ứng dụng CRUD nhỏ, mô hình object thông thường có thể đơn giản hơn và đáp ứng tốt yêu cầu.

## 12. SIMD và giới hạn của việc giảm tham chiếu

**SIMD** cho phép một lệnh thực hiện phép toán trên nhiều lane dữ liệu cùng lúc, tùy CPU và cách mã được biên dịch/thực thi. Các mảng số đồng nhất và liên tiếp thường thuận lợi cho SIMD hơn một vòng lặp phải đi theo object, kiểm tra nhiều trạng thái và lấy dữ liệu từ các địa chỉ phụ thuộc.

Nhưng:

- Dữ liệu liên tiếp chỉ là một điều kiện thuận lợi; JIT hoặc compiler còn phải nhận diện được vòng lặp vector hóa.
- Phép toán có nhánh phức tạp, truy cập ngẫu nhiên, phụ thuộc giữa vòng lặp hoặc xử lý lỗi có thể hạn chế vectorization.
- SIMD có thể làm thay đổi thứ tự cộng số thực, vì vậy sai số làm tròn có thể khác. Hợp đồng số học phải nêu dung sai hoặc quy tắc chính xác cần giữ.
- Một phép tính vector vẫn có thể chậm nếu dữ liệu không nằm trong cache hoặc phải liên tục dịch nhiều trang.

Vì thế, trình tự hợp lý là **giảm truy cập dư thừa → gom dữ liệu → cải thiện locality → đo → mới tối ưu vector hóa**. Không nên thêm SIMD trước khi xác định nút thắt thực sự.

## 13. Các lỗi thiết kế khi tối ưu đường xử lý nóng

1. **Đếm dấu chấm rồi kết luận:** số lần truy cập trong mã nguồn không tương đương số cache miss hay số chu kỳ chờ; JIT có thể tối ưu và dữ liệu có thể nằm trong cache.
2. **Flatten mọi thứ:** làm mất ranh giới nghiệp vụ, khiến các cột khó đồng bộ và tăng chi phí chuyển đổi ở những đường không nóng.
3. **Dùng hot projection cũ như nguồn sự thật:** giá hoặc thuế suất có thể không còn đúng khi dữ liệu gốc thay đổi.
4. **Tạo projection cho tác vụ chỉ chạy một lần:** chi phí tra cứu và cấp phát có thể lớn hơn phần tiết kiệm ở vòng tính.
5. **Giữ cache không có phiên bản:** kết quả tính dựa trên các quy tắc hoặc metadata từ thời điểm khác nhau có thể không nhất quán.
6. **Tách SoA nhưng để lệch index:** các cột có thể đều đúng kiểu nhưng ghép sai thực thể.
7. **Bỏ qua null và dữ liệu thiếu:** chuyển sang primitive array cần quy tắc rõ cho giá trị vắng mặt, không dùng sentinel tùy tiện.
8. **Cho nhiều worker cùng sửa buffer:** cải thiện locality không giải quyết tranh chấp ghi; cần quyền sở hữu hoặc đồng bộ.
9. **Cho rằng object luôn rải rác:** vị trí cấp phát và GC có thể khiến object gần nhau; layout thực tế phải đo.
10. **Cho rằng SoA luôn nhanh hơn AoS:** workload đọc toàn bộ trường hoặc cập nhật liên tục có thể hợp với AoS hơn.
11. **Đo chỉ vòng lặp cuối:** bỏ qua chi phí tạo projection, sắp xếp, tra index, chuyển dữ liệu và công bố snapshot.
12. **Nhầm cache, TLB và page fault:** mỗi cơ chế có vai trò riêng; chọn bộ đếm phù hợp khi profiling.

## 14. Đo hiệu năng có kiểm soát

Để biết việc giảm pointer chasing có thực sự cải thiện hệ thống:

1. **Chọn đường nóng thật:** ví dụ tính thuế cho 100.000 dòng, cập nhật vị trí của 2 triệu entity hoặc quét nhiệt độ của 1 triệu cảm biến.
2. **Giữ cùng hợp đồng:** cùng dữ liệu đầu vào, cùng quy tắc làm tròn, cùng thứ tự kết quả và cùng chính sách lỗi.
3. **So sánh các biến thể:** object lồng; hot record; SoA; batch với cache cục bộ. Đo cả thời gian tạo projection.
4. **Dùng warm-up và nhiều lần chạy:** trên JVM, dùng JMH khi phù hợp để xử lý JIT, dead-code elimination và nhiễu benchmark.
5. **Đo nhiều chỉ số:** throughput, độ trễ, bytes allocated/op, GC, CPU cycles, cache misses, TLB misses/page walks nếu CPU và công cụ hỗ trợ.
6. **Thử kích thước khác nhau:** nhỏ hơn cache, xấp xỉ cache và lớn hơn cache/TLB reach; kết quả có thể thay đổi theo working set.
7. **Xác nhận tính đúng:** kiểm tra kết quả, nguồn dữ liệu không bị sửa ngoài hợp đồng và snapshot có phiên bản nhất quán.

Một số bộ đếm phần cứng phụ thuộc model CPU và hệ điều hành. Benchmark chạy trong máy ảo hoặc container có thể không được quyền truy cập PMU; thiếu bộ đếm không có nghĩa không có miss. Cũng cần tránh kết luận từ một lần chạy ngắn bị ảnh hưởng bởi JIT, GC, nhiệt độ CPU hoặc lịch hệ thống.

### Bảng ghi nhận thử nghiệm

| Biến thể | Thời gian tạo dữ liệu | Thời gian xử lý | Bytes cấp phát | GC | Cache/TLB counters | Kết quả đúng |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Object lồng | Đo | Đo | Đo | Đo | Nếu có | Có/Không |
| Hot record | Đo | Đo | Đo | Đo | Nếu có | Có/Không |
| SoA | Đo | Đo | Đo | Đo | Nếu có | Có/Không |
| Batch + lookup cục bộ | Đo | Đo | Đo | Đo | Nếu có | Có/Không |

Không điền số liệu giả định vào bảng. Chỉ kết luận sau khi chạy cùng môi trường, dữ liệu và quy trình đo.

## 15. Bài tập vận dụng

Một nền tảng phân tích vận chuyển xử lý **500.000 kiện hàng** mỗi đợt. Mỗi kiện có `shipmentId`, `customer`, `address`, `region`, `weightGrams`, `shippingMethod` và `status`. Phần tính phí thường chạy nhiều lần cho cùng một batch, nhưng màn hình quản trị cần đọc đầy đủ dữ liệu.

1. Vẽ chuỗi tham chiếu mà phép tính phí hiện tại phải đi qua. Đánh dấu trường nào thực sự cần cho phép tính và trường nào chỉ phục vụ UI/audit.
2. Đề xuất một **hot projection** chứa các giá trị cần thiết để tính phí. Xác định đơn vị đo, miền giá trị, quy tắc làm tròn và snapshot của bảng giá/khu vực.
3. Viết phác thảo Java chuyển từ object lồng sang SoA hoặc hot record. Giữ nguyên dữ liệu nguồn và kiểm tra mọi cột có cùng số phần tử.
4. Nếu 40% kiện dùng cùng một khu vực, đề xuất cách gom/tra cứu quy tắc khu vực một lần cho batch. Nêu chính sách khi quy tắc đổi trong lúc xử lý.
5. So sánh object lồng, hot record và SoA bằng JMH. Đo cả chi phí tạo projection và phần tính phí lặp lại.
6. Nếu batch có thể được xử lý song song, xác định ai sở hữu buffer, cách chia vùng ghi và thời điểm công bố kết quả cho các reader.
7. Mô tả trường hợp nên giữ nguyên mô hình object dù có thể tối ưu thêm; ví dụ khối lượng nhỏ, đường xử lý không nóng hoặc projection làm tăng nguy cơ dữ liệu stale.

**Tự kiểm tra:** cải tiến tốt phải chỉ ra chuỗi truy cập nào đã được rút ngắn, dữ liệu nào được gom, chi phí chuẩn bị và làm mới snapshot là bao nhiêu, và hợp đồng nào giữ cho kết quả đúng. Nếu chỉ đổi cấu trúc mà không đo đường xử lý hoàn chỉnh, chưa thể kết luận hiệu năng tốt hơn.

**Ghi nhớ:** giảm lần theo chuỗi tham chiếu là giảm những lần tải phụ thuộc không cần thiết trên đường xử lý nóng. Hot projection, SoA, batch và ECS có thể đưa dữ liệu thường dùng lại gần nhau theo cách truy cập, nhưng đều có chi phí chuẩn bị, đồng bộ và quản lý phiên bản. Hãy giữ nguồn dữ liệu và hợp đồng nghiệp vụ rõ ràng, tổ chức vùng dữ liệu nóng có chủ đích, rồi đo cache, TLB, GC và throughput trên workload thật.
