# Phân biệt nối tập bản ghi với ghép theo khóa

> **Chương:** Ghép và làm giàu  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **nối các tập bản ghi** (append/concatenate/union) với **ghép theo khóa** (keyed join/enrichment): một thao tác nối thêm **hàng**, thao tác còn lại kết hợp các bản ghi **có quan hệ**.
2. Giải thích `UNION ALL`, `UNION DISTINCT`, `Stream.concat` và các biến thể `INNER JOIN`, `LEFT JOIN`, `RIGHT JOIN`, `FULL OUTER JOIN` trong những phạm vi phù hợp.
3. Xác định **schema, grain, khóa định danh, cardinality, nullability, nguồn dữ liệu chuẩn và quy tắc phiên bản** trước khi nối/ghép.
4. Viết ví dụ **Java 17 + Collections/Stream API** để nối hai tập đơn hàng, lập lookup có kiểm tra khóa trùng, thực hiện left/inner enrichment và đối soát.
5. Tránh các lỗi thường gặp: **coi append là join**, sử dụng `UNION` để “xóa trùng nghiệp vụ”, nhân hàng trong join một-nhiều, bỏ mất bản ghi qua inner join và làm sai tổng tiền.
6. Chọn thuật toán phù hợp với dữ liệu lớn, batch, micro-batch, streaming hoặc phân tán; xử lý **state, thời gian hiệu lực, dữ liệu đến muộn, backpressure, checkpoint và replay**.
7. Kiểm chứng dữ liệu trước/sau biến đổi bằng số hàng, khóa, tổng giá trị và khả năng truy vết nguồn.

## 2. Một ví dụ xuyên suốt

Hệ thống có hai tập đơn hàng hợp lệ, theo hai ngày. Mỗi dòng trong tập nguồn mang **một đơn hàng** và `amountVnd` là giá trị đơn (không mặc nhiên là khoản đã thanh toán thành công).

**Nguồn A — đơn ngày 28/11:**

| orderId | customerId | amountVnd |
| --- | --- | ---: |
| O100 | A01 | 100000 |
| O101 | A02 | 200000 |

**Nguồn B — đơn ngày 29/11:**

| orderId | customerId | amountVnd |
| --- | --- | ---: |
| O102 | A01 | 80000 |
| O103 | A99 | 50000 |

Có bảng khách hàng để làm giàu dữ liệu:

| customerId | segment |
| --- | --- |
| A01 | VIP |
| A02 | REGULAR |
| A03 | VIP |

Mục đích thứ nhất: **gộp các đơn của hai ngày** để tính số đơn và tổng giá trị. Mục đích thứ hai: **gắn phân khúc khách hàng vào từng đơn**, giữ lại cả đơn có mã khách chưa tìm thấy.

Kết quả nối tập nguồn A và B:

~~~text
O100  A01  100000
O101  A02  200000
O102  A01   80000
O103  A99   50000
------------------
4 đơn, tổng 430000 VND
~~~

Kết quả làm giàu bằng bảng khách hàng:

| orderId | customerId | amountVnd | segment | Tìm được khách? |
| --- | --- | ---: | --- | --- |
| O100 | A01 | 100000 | VIP | Có |
| O101 | A02 | 200000 | REGULAR | Có |
| O102 | A01 | 80000 | VIP | Có |
| O103 | A99 | 50000 | null | Không |

Đây là **LEFT JOIN** theo `customerId`, với bảng đơn hàng bên trái và bảng khách hàng bên phải. Cấu trúc đích giữ **bốn đơn**, tổng vẫn **430000 VND**, trong khi số đơn tìm được bản ghi khách hàng là **ba**.

Nếu dùng **INNER JOIN**, đơn O103 bị loại vì A99 không có trong bảng khách. Kết quả chỉ còn **ba dòng**, tổng của các dòng còn lại là **380000 VND**. INNER JOIN không sai về kỹ thuật, nhưng có thể **sai KPI** nếu yêu cầu phải tính mọi đơn, bao gồm các đơn chưa có dữ liệu tham chiếu.

## 3. Nối tập bản ghi là gì?

### 3.1. Phép nối dọc: append/concatenate

Nối tập bản ghi là đưa các bản ghi từ nhiều tập vào **một tập đầu ra cùng kiểu/ngữ nghĩa**.

~~~text
Tập A: [O100, O101]
Tập B: [O102, O103]

Append A + B:
[O100, O101, O102, O103]
~~~

Về mặt khái niệm, số dòng của phép **nối giữ mọi dòng** là:

\[
|A \mathbin{+\!\!+} B| = |A| + |B|.
\]

Trong ví dụ: \(2 + 2 = 4\) dòng. Ký hiệu `++` ở đây nói về **nối chuỗi các bản ghi**, không phải phép cộng số tiền hay phép join theo một khóa.

Các công cụ thường dùng:

- SQL: `UNION ALL` khi muốn giữ tất cả dòng của các truy vấn có cột tương thích.
- Java Stream API: `Stream.concat(a.stream(), b.stream())` để nối hai stream.
- Bộ xử lý batch: append các phân vùng/tập dữ liệu có schema được chuẩn hóa.
- Event streaming: hợp nhất nhiều nguồn sự kiện vào một luồng xử lý, kèm **metadata về nguồn, schema version và offset**.

**Không cần hai dòng có cùng `customerId` để append chúng.** Đơn O100 và O101 vẫn nằm trong output dù không có khóa chung. Append không hỏi “khách hàng là ai?” để quyết định ghép dòng.

### 3.2. `UNION ALL` khác `UNION`

Trong SQL:

- `UNION ALL` giữ tất cả các dòng kết quả từ hai nhánh truy vấn, **kể cả các dòng có giá trị giống hệt nhau**.
- `UNION` (thường tương đương `UNION DISTINCT` theo dialect) loại các dòng **trùng toàn bộ các cột được chọn** theo ngữ nghĩa so sánh của hệ quản trị.

Ví dụ:

~~~text
A: (O100, A01, 100000)
B: (O100, A01, 100000)

UNION ALL -> 2 dòng
UNION     -> 1 dòng giống nhau
~~~

Tuy nhiên, giả sử nguồn B mang bản điều chỉnh:

~~~text
A: (O100, A01, 100000, revision=1)
B: (O100, A01,  90000, revision=2)
~~~

`UNION` **không thể tự quyết định** đâu là phiên bản hiện hành của đơn O100; hai dòng có giá trị khác nhau nên có thể đều còn. Ngược lại, hai đơn thực sự khác nhau nhưng bị bỏ hết ID/khóa khỏi projection rồi trùng các cột còn lại có thể bị `UNION` loại nhầm.

Vì vậy:

> **Loại dòng trùng theo toàn bộ giá trị không đồng nghĩa với deduplication theo khóa nghiệp vụ và phiên bản.**

Để xử lý bản gửi lặp, CDC hoặc bản cập nhật, phải xác định `eventId`, `orderId`, `revision`, trạng thái và chính sách chọn bản ghi theo **hợp đồng dữ liệu**, không dùng `UNION DISTINCT` như công cụ sửa lỗi tổng quát.

### 3.3. Điều kiện trước khi nối

Hai tập có thể được append khi các bản ghi **được hiểu cùng kiểu dữ liệu đích**. Cần kiểm tra:

| Chủ đề | Câu hỏi |
| --- | --- |
| **Schema** | Hai nguồn có cùng tên trường, kiểu và nullability theo hợp đồng đích không? |
| **Đơn vị** | `amountVnd` ở cả hai nguồn đều là VND hay một bên là cent/USD? |
| **Ngữ nghĩa** | Một bên chứa giá trị đơn đặt, một bên chứa khoản tiền đã thu? Nếu vậy có thật sự được nối? |
| **Định danh** | `orderId` có duy nhất giữa các ngày/tenant không? |
| **Thời gian** | `occurredAt`, `businessDate` và timezone có cùng định nghĩa không? |
| **Nguồn gốc** | Có thể truy ra bản ghi thuộc nguồn/ngày/phiên xử lý nào không? |
| **Phiên bản** | Hai nguồn có schema version khác nhau và cần mapping trước khi nối không? |
| **Lặp dữ liệu** | Có cùng giao dịch xuất hiện ở hai snapshot hay lần gửi lại không? |

Khi nối tập, có thể cần thêm `sourceSystem`, `sourcePartition` hoặc `ingestionBatchId` ở metadata để truy vết. Không nên dùng một trường mới khiến output mất tính tương thích với consumer mà không cập nhật hợp đồng.

### 3.4. Nối tập không bảo đảm thứ tự nghiệp vụ

`Stream.concat` có thể bảo toàn thứ tự encounter theo đặc điểm của hai stream có thứ tự, nhưng **không tự sắp xếp toàn bộ bản ghi theo thời gian**. A có sự kiện lúc 11:00 và B có sự kiện lúc 10:00 thì append A trước B vẫn có thể đưa bản 11:00 ra trước 10:00.

Tương tự, `UNION ALL` trong SQL **không đảm bảo thứ tự trả kết quả** nếu không có `ORDER BY` ngoài cùng. Khi cần cửa sổ event time hoặc sắp hiển thị, hãy sắp xếp/tạo khóa thời gian rõ ràng, không suy ra từ thứ tự nhận nguồn hay thứ tự nối.

## 4. Ghép theo khóa là gì?

### 4.1. Phép kết hợp ngang dựa trên quan hệ

`JOIN` dùng **điều kiện ghép** để xác định bản ghi ở tập bên trái liên quan tới bản ghi nào ở tập bên phải.

Trong ví dụ:

~~~text
Orders (trái)              Customers (phải)

O100  A01  100000   ---->  A01  VIP
O101  A02  200000   ---->  A02  REGULAR
O102  A01   80000   ---->  A01  VIP
O103  A99   50000   -X->  không tìm thấy

Điều kiện: Orders.customerId = Customers.customerId
~~~

Không như append, join **có thể thay đổi số cột** và **số dòng**. Một dòng bên trái có thể tìm được không, một hoặc nhiều dòng bên phải.

**Làm giàu (enrichment)** là một trường hợp join dùng dữ liệu tham chiếu để bổ sung thuộc tính: tên phân khúc, khu vực, trạng thái sản phẩm, danh mục, tỷ giá được phê duyệt, v.v. Nhưng không phải mọi enrichment đều là phép join bảng đơn giản: có thể cần lookup API, temporal join hoặc quy tắc xử lý thiếu dữ liệu tham chiếu.

### 4.2. Các loại join phổ biến

| Loại | Giữ bản ghi nào? | Với O103/A99 của ví dụ |
| --- | --- | --- |
| **INNER JOIN** | Chỉ các cặp có điều kiện ghép đúng | O103 không xuất hiện |
| **LEFT JOIN** | Mọi bản ghi trái; thêm thuộc tính phải nếu tìm thấy | O103 còn, `segment=null` |
| **RIGHT JOIN** | Mọi bản ghi phải; thêm bản ghi trái nếu tìm thấy | A03 có thể xuất hiện dù không có đơn |
| **FULL OUTER JOIN** | Mọi bản ghi của hai bên, ghép nơi có match | Giữ O103 và cả khách A03 không có đơn |
| **CROSS JOIN** | Mọi cặp trái × phải, không yêu cầu khóa | 4 đơn × 3 khách = 12 cặp |

Đối với RIGHT/FULL JOIN, kết quả có thể xuất hiện các bản ghi **không có orderId**; không được coi mọi dòng đầu ra là một đơn hàng. Khi làm giàu dữ liệu đơn, `LEFT JOIN` thường phù hợp nếu yêu cầu **giữ tất cả các đơn**.

Một `LEFT JOIN` cũng có thể sinh **nhiều dòng cho một đơn** nếu khóa bên phải không duy nhất. Nó không tự bảo đảm “đầu ra bằng số đơn” nếu hợp đồng bảng tham chiếu không được kiểm tra.

### 4.3. Cardinality: điều kiện quyết định độ đúng

Với `Orders.customerId = Customers.customerId`, ta mong đợi:

- Một khách hàng có thể có **nhiều đơn hàng**.
- Mỗi đơn hàng, tại thời điểm được chọn, tra được **tối đa một dòng khách hàng** hợp lệ.

Đó là quan hệ **nhiều-một** từ đơn sang khách. Nếu bảng khách chứa hai dòng A02 trùng khóa và cả hai cùng được join, O101 sẽ có hai dòng kết quả.

| Khóa trái | Số dòng khớp ở phải | INNER JOIN tạo | LEFT JOIN tạo |
| --- | ---: | ---: | ---: |
| O100 → A01 | 1 | 1 | 1 |
| O103 → A99 | 0 | 0 | 1 dòng, thuộc tính phải null |
| O101 → A02 | 2 | 2 | 2 |

Nếu A02 xuất hiện hai lần trong bảng customers, tổng sau `LEFT JOIN` sẽ trở thành **630000 VND** nếu ta cộng `amountVnd` trên tất cả hàng kết quả (tăng thêm 200000 từ O101). Đây là **nhân hàng do join**, không phải thanh toán mới.

**Quy tắc:** trước khi cộng tiền sau join, cần biết **grain và cardinality** của tập dữ liệu sau join. Với làm giàu nhiều-một, phải đảm bảo lookup một giá trị duy nhất cho mỗi khóa/thời điểm; nếu không hãy cách ly hoặc chọn bản có thẩm quyền theo version/time.

## 5. So sánh append và keyed join

| Tiêu chí | Nối tập bản ghi (append/union) | Ghép theo khóa (join/enrichment) |
| --- | --- | --- |
| **Hướng kết hợp** | Chủ yếu tăng số **hàng** | Chủ yếu bổ sung **thuộc tính**, nhưng hàng cũng có thể thay đổi |
| **Điều kiện ghép** | Không cần khóa chung | Cần điều kiện quan hệ/khóa rõ ràng |
| **Schema** | Các nhánh cần schema tương thích/canonical | Hai phía có thể khác schema, thường chọn các cột cần thiết |
| **Grain đầu ra** | Thường giữ grain mỗi bản ghi nguồn | Phụ thuộc cardinality và loại join |
| **Số hàng** | Với giữ mọi dòng: \(|A|+|B|\) | Có thể 0, nhỏ hơn, bằng hoặc lớn hơn \(|A|\) |
| **Dữ liệu không match** | Không có khái niệm match | Inner loại, left giữ và gắn null theo chính sách |
| **Trùng lặp** | `UNION ALL` giữ cả dòng lặp | Join trùng khóa bên phải có thể nhân hàng |
| **Ứng dụng** | Gộp log/tệp theo ngày, hợp nhất các phần dữ liệu | Gắn phân khúc khách, thông tin sản phẩm, tỷ giá |
| **Bộ nhớ** | Có thể xử lý từng record, không nhất thiết giữ state lớn | Hash join phải giữ phía build; streaming join cần state/chờ |
| **Khả năng đối soát** | Count/đóng góp từ từng tập nguồn | Count match/unmatched, cardinality, tổng trước/sau |

Có thể **append trước, join sau**, hoặc join từng nguồn rồi append kết quả. Hai cách **không tự tương đương**: nếu bảng tham chiếu thay đổi giữa các lần join, hoặc các nguồn dùng schema/định nghĩa khóa khác nhau, kết quả có thể khác. Thứ tự thao tác phải theo hợp đồng dữ liệu và thời điểm hiệu lực.

## 6. Ví dụ Java 17: từ `Stream.concat` đến left/inner join

Chương trình Java 17 sau mô phỏng:

1. **Nối** hai `List<Order>` bằng `Stream.concat`.
2. Xây bảng tra cứu `Map<customerId, Customer>`; **từ chối ID khách trùng** thay vì ghi đè.
3. **LEFT JOIN** giữ mọi đơn; trường segment null nếu không tìm thấy khách.
4. **INNER JOIN** chỉ giữ đơn đã làm giàu thành công.
5. Đối soát số đơn và tổng tiền giữa các giai đoạn.

~~~java
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class AppendVsJoinExample {

    record Order(String orderId, String customerId, long amountVnd) {
        Order {
            if (orderId == null || orderId.isBlank()
                    || customerId == null || customerId.isBlank()
                    || amountVnd < 0) {
                throw new IllegalArgumentException("Invalid order");
            }
        }
    }

    record Customer(String customerId, String segment) {
        Customer {
            if (customerId == null || customerId.isBlank()
                    || segment == null || segment.isBlank()) {
                throw new IllegalArgumentException("Invalid customer");
            }
        }
    }

    // segment=null chỉ khi không tìm thấy khách, với matched=false.
    record EnrichedOrder(Order order, String segment, boolean matched) {}

    static long totalAmount(List<Order> orders) {
        return orders.stream()
            .mapToLong(Order::amountVnd)
            .reduce(0L, Math::addExact);
    }

    public static void main(String[] args) {
        List<Order> day28 = List.of(
            new Order("O100", "A01", 100_000),
            new Order("O101", "A02", 200_000)
        );
        List<Order> day29 = List.of(
            new Order("O102", "A01", 80_000),
            new Order("O103", "A99", 50_000)
        );

        // NỐI DỌC: không tra theo khóa.
        List<Order> appended = Stream
            .concat(day28.stream(), day29.stream())
            .toList();

        List<Customer> customers = List.of(
            new Customer("A01", "VIP"),
            new Customer("A02", "REGULAR"),
            new Customer("A03", "VIP")
        );

        // Lookup phía phải: một khách có đúng một dòng hiện hành.
        // Nếu có customerId trùng thì báo lỗi thay vì chọn tùy ý.
        Map<String, Customer> customerById = customers.stream()
            .collect(Collectors.toMap(
                Customer::customerId,
                Function.identity(),
                (first, second) -> {
                    throw new IllegalStateException(
                        "Duplicate customerId: " + first.customerId()
                    );
                }
            ));

        // LEFT JOIN: mọi đơn hàng đều được giữ.
        List<EnrichedOrder> leftJoined = appended.stream()
            .map(order -> {
                Customer customer = customerById.get(
                    order.customerId()
                );
                return new EnrichedOrder(
                    order,
                    customer == null ? null : customer.segment(),
                    customer != null
                );
            })
            .toList();

        // INNER JOIN: chỉ giữ các đơn tìm thấy khách.
        List<EnrichedOrder> innerJoined = leftJoined.stream()
            .filter(EnrichedOrder::matched)
            .toList();

        System.out.println(
            "Appended=" + appended.size()
                + ", amount=" + totalAmount(appended)
        );

        leftJoined.forEach(row -> System.out.println(
            row.order().orderId() + " -> "
                + (row.matched() ? row.segment() : "<UNMATCHED>")
        ));

        long leftAmount = leftJoined.stream()
            .mapToLong(row -> row.order().amountVnd())
            .reduce(0L, Math::addExact);
        long innerAmount = innerJoined.stream()
            .mapToLong(row -> row.order().amountVnd())
            .reduce(0L, Math::addExact);

        System.out.println(
            "LEFT count=" + leftJoined.size() + ", amount=" + leftAmount
        );
        System.out.println(
            "INNER count=" + innerJoined.size() + ", amount=" + innerAmount
        );
    }
}
~~~

Kết quả dự kiến:

~~~text
Appended=4, amount=430000
O100 -> VIP
O101 -> REGULAR
O102 -> VIP
O103 -> <UNMATCHED>
LEFT count=4, amount=430000
INNER count=3, amount=380000
~~~

### 6.1. Giải thích từng phép

- `Stream.concat` **nối** hai stream mà không quan tâm `customerId`. Đơn O100 và O102 cùng khách A01 nhưng vẫn là **hai đơn khác nhau**.
- `Collectors.toMap` xây **hash lookup** cho phía khách hàng; hàm gộp từ chối khách trùng ID. Nếu không kiểm tra, một phần code có thể chọn một bản theo thứ tự nhận dữ liệu, làm kết quả khó tái lập.
- `map` tra `customerById.get(order.customerId())` và **làm giàu** thuộc tính segment. Với bảng phải một dòng cho mỗi khóa, mỗi order tạo một output; đây là tính chất của dữ liệu và lookup đã xác nhận, không phải bảo đảm chung cho mọi join.
- `leftJoined` giữ O103, với `segment=null` và `matched=false` để **phân biệt thiếu dữ liệu tham chiếu với một nhãn phân khúc thực sự**.
- `innerJoined` bỏ O103; vì thế tổng bị giảm từ 430000 xuống 380000. Đây là **phạm vi khác**, không nên đem tổng inner join đối soát với mọi đơn mà không giải thích.
- `toList()` trong ví dụ giữ toàn bộ kết quả của tập nhỏ, **không phù hợp trực tiếp với dữ liệu không giới hạn**. Với input lớn cần stream/batch/chunk và sink có buffer giới hạn.
- `Math.addExact` phát hiện overflow khi tính tổng `long`. Cần kiểm soát miền số và đơn vị tiền từ đầu.

**Giới hạn rõ ràng của ví dụ:** bảng khách là một **snapshot hiện hành**, chưa có thời gian hiệu lực/phiên bản. Chương trình chưa tự loại trùng `orderId` hay xử lý cập nhật CDC, không truy vấn broker/database, không có checkpoint và không mô phỏng lưu trữ phân tán. Đây là ví dụ **Java Stream API trên Collections**, không phải event streaming engine.

### 6.2. Không nên dùng `Stream.concat` để giả lập một phép join

Mã dưới đây chỉ **nối hai tập loại dữ liệu**; nó không ghép hai hàng tương ứng:

~~~java
// Không tạo ra Order kèm Customer tương ứng.
// Ví dụ khái niệm: nếu cùng kiểu Object, chỉ nối các object.
Stream<Object> mixed = Stream.concat(
    orders.stream().map(x -> (Object) x),
    customers.stream().map(x -> (Object) x)
);
~~~

Nếu consumer muốn trường `segment` trong đơn, cần **tra theo khóa** và quy định join type. Cũng không nên dựa vào chỉ số dòng `orders.get(i)` và `customers.get(i)` trừ khi có hợp đồng căn chỉnh theo vị trí rất đặc biệt; hai tập có thể khác số hàng/thứ tự.

## 7. SQL: `UNION ALL` và `JOIN` giải quyết hai việc khác nhau

### 7.1. Nối tập theo schema tương thích

~~~sql
SELECT order_id, customer_id, amount_vnd
FROM orders_2026_11_28

UNION ALL

SELECT order_id, customer_id, amount_vnd
FROM orders_2026_11_29;
~~~

Điều kiện thông thường là các nhánh `UNION ALL` có **cùng số cột**, kiểu tương thích ở từng vị trí và giá trị cùng nghĩa. **Tên cột hiển thị thường do nhánh đầu quyết định**, nhưng cần kiểm tra theo dialect cụ thể.

Ví dụ nguy hiểm:

~~~sql
-- Nguy cơ sai khi hai cột đều là chuỗi:
SELECT order_id, customer_id, amount_vnd FROM orders_day_1
UNION ALL
SELECT customer_id, order_id, amount_vnd FROM orders_day_2;
~~~

Hai cột `order_id` và `customer_id` cùng kiểu chuỗi có thể được **ghép sai vị trí mà không có lỗi kiểu**. Phải dùng **projection/alias đúng thứ tự**, không suy schema từ thứ tự ngẫu nhiên của nguồn.

Nếu nguồn có hai tên field khác nhau cho cùng một giá trị, cần chuyển về **schema canonical** trước khi `UNION ALL`. Nếu một bên `amount_vnd` nhưng bên khác `amount_usd`, không được append các giá trị dưới một tên đơn vị mà chưa có quy tắc đổi tiền tệ.

### 7.2. Ghép theo khóa sau khi nối

~~~sql
WITH all_orders AS (
    SELECT order_id, customer_id, amount_vnd
    FROM orders_2026_11_28
    UNION ALL
    SELECT order_id, customer_id, amount_vnd
    FROM orders_2026_11_29
)
SELECT
    o.order_id,
    o.customer_id,
    o.amount_vnd,
    c.segment
FROM all_orders AS o
LEFT JOIN customers AS c
    ON o.customer_id = c.customer_id
ORDER BY o.order_id;
~~~

Với ví dụ, `LEFT JOIN` có bốn dòng. Thay `LEFT JOIN` bằng `INNER JOIN` sẽ bỏ O103 nếu `customers` không có A99.

**Cảnh báo cardinality:** đoạn SQL giả định `customers.customer_id` là duy nhất **trong snapshot được sử dụng**. Nếu bảng khách có nhiều phiên bản cho cùng ID, cần thêm điều kiện hiệu lực hoặc chọn bản phù hợp; không dùng `DISTINCT` tùy tiện để che dữ liệu nhân hàng.

### 7.3. `LEFT JOIN` cộng với `WHERE` có thể làm mất unmatched

~~~sql
-- Chỉ lấy các đơn có khách thuộc VIP:
SELECT o.order_id, c.segment
FROM all_orders o
LEFT JOIN customers c ON c.customer_id = o.customer_id
WHERE c.segment = 'VIP';
~~~

`WHERE c.segment='VIP'` loại các dòng mà cột từ phía phải là null; với mục tiêu **giữ mọi đơn**, truy vấn này không còn bảo toàn các đơn chưa match. Nếu cần **giữ mọi đơn nhưng chỉ gắn thuộc tính khách khi khách VIP**, có thể đặt điều kiện tương ứng ở `ON` (và phải phân biệt “không tìm thấy khách” với “khách không VIP” theo nghiệp vụ).

Không có quy tắc cố định “điều kiện bên phải phải luôn ở ON”: vị trí đúng phụ thuộc muốn **lọc đầu ra** hay **hạn chế bản ghi được ghép nhưng vẫn giữ phía trái**.

### 7.4. Anti-join để kiểm tra dữ liệu thiếu tham chiếu

Có thể truy những đơn chưa tìm được khách:

~~~sql
SELECT o.order_id, o.customer_id
FROM all_orders o
WHERE NOT EXISTS (
    SELECT 1
    FROM customers c
    WHERE c.customer_id = o.customer_id
);
~~~

`NOT EXISTS` diễn đạt bài toán **“không có bản ghi tương ứng”**, thường tránh được các bẫy liên quan tới `NULL` của một số cách viết `NOT IN`. Trong ví dụ, kết quả là O103/A99. Đây là một bước đo **unmatched count**, không nhất thiết là lỗi: tùy hợp đồng có thể chấp nhận một số bản ghi chờ enrichment hoặc để `segment=null`.

## 8. Khóa join và độ hạt dữ liệu (grain)

### 8.1. Chọn khóa theo nghiệp vụ

Khóa join không chỉ là “hai trường có cùng tên”:

| Câu hỏi | Ví dụ |
| --- | --- |
| Hai tập cùng nói về **thực thể nào**? | `orders.customerId` ↔ `customers.customerId` |
| Khóa có duy nhất theo **phạm vi tenant** không? | Có thể cần `(tenantId, customerId)` |
| Có cần **schema/version** không? | Nguồn đã đổi ID hoặc alias giữa các version |
| Khóa có thể null/blank không? | Thiếu khóa thì không nên tự gán một khách bất kỳ |
| Kiểu/cách so sánh có nhất quán không? | `"001"` có thể khác `"1"` nếu là mã định danh |
| Có phải join theo **thời gian hiệu lực** không? | Segment khách tại lúc đặt đơn |
| Có nhiều bản ghi ở mỗi phía không? | Nhiều-đa có thể làm nổ số cặp |

Với nhiều tenant, `customerId=A01` ở tenant X không nhất thiết là cùng người với A01 ở tenant Y. Join thiếu `tenantId` có thể **ghép sai thực thể** ngay cả khi không phát sinh duplicate.

### 8.2. Grain trước và sau phép join

- `orders`: **một dòng cho mỗi đơn**.
- `customers`: giả định **một dòng cho mỗi khách** trong snapshot.
- `orders LEFT JOIN customers`: có thể giữ **một dòng cho mỗi đơn** nếu bên phải duy nhất theo khóa tra.
- `orders JOIN order_items`: **một dòng cho mỗi cặp đơn–dòng sản phẩm**; một đơn có hai item thành hai hàng.

Nếu join payment với item rồi tính `SUM(payment.amountVnd)`, khoản thu có thể bị **lặp theo số item**. Để tính doanh thu theo sản phẩm, cần quy tắc **phân bổ** tiền xuống item, không thể sao nguyên số tiền khoản thu vào mọi dòng và cộng.

Đừng đánh giá phép join chỉ bằng việc nó “chạy được”. Phải đo **số dòng trước/sau**, số khóa duy nhất, unmatched, số match trên mỗi khóa, sự khác biệt tổng tiền và **độ hạt đầu ra**.

### 8.3. Khi bên phải có nhiều phiên bản

Giả sử khách A01 chuyển phân khúc theo lịch sử:

| customerId | segment | validFrom (UTC) | validTo (UTC) |
| --- | --- | --- | --- |
| A01 | REGULAR | 2026-01-01 | 2026-11-01 |
| A01 | VIP | 2026-11-01 | null (hiện hành) |

Với báo cáo “segment **tại lúc đơn phát sinh**”, chỉ join theo `customerId` là thiếu: cả hai dòng lịch sử có thể match. Phải có `order.occurredAt` và điều kiện kiểu:

~~~text
customerId trùng nhau
AND validFrom <= order.occurredAt
AND (validTo IS NULL OR order.occurredAt < validTo)
~~~

Đây là **temporal/as-of join** theo khoảng hiệu lực nửa mở `[validFrom, validTo)`. Hợp đồng phải bảo đảm các khoảng hiệu lực của cùng ID **không chồng lấn** hoặc có quy tắc ưu tiên/phát hiện xung đột.

Nếu KPI muốn “toàn bộ doanh thu lịch sử của khách hiện là VIP”, dùng snapshot hiện hành lại có thể phù hợp. Hai truy vấn phục vụ **hai định nghĩa nghiệp vụ khác nhau**; không coi một là sửa lỗi của một kia.

## 9. Bộ nhớ, thuật toán join và dữ liệu lớn

### 9.1. Append thường rẻ hơn join về trạng thái

Để append hai nguồn có schema đã được xác thực, ta có thể **đọc từng bản ghi và ghi từng bản ghi** vào sink phù hợp mà không cần giữ cả hai tập trong RAM.

Join theo khóa thường cần **trạng thái của một hoặc hai phía**, hoặc cơ chế tra cứu ngoài bộ nhớ:

| Tình huống | Cách thường dùng | Chi phí cần xét |
| --- | --- | --- |
| Bảng tham chiếu nhỏ, tập fact lớn | Hash lookup trong RAM / broadcast nhỏ | Bộ nhớ theo kích thước dimension |
| Cả hai phía lớn, có thể sắp xếp | Sort-merge join | Sort/spill, I/O đĩa, buffer merge |
| Cả hai phía lớn chưa sort | Partitioned hash join / shuffle | Mạng, skew, phân vùng, spill |
| Reference có index sẵn | Lookup theo khóa / batched lookups | Latency, QPS, timeout, phiên bản |
| Stream với snapshot bảng hiện hành | Stream-table lookup/join | State của bảng, consistency |
| Hai stream cần chờ ghép | Stream-stream join có cửa sổ | State phía trái/phải, dữ liệu muộn, TTL |

`java.util.stream.Stream` có thể giúp viết `map`/`filter`/`concat` trên collection, nhưng **không tự làm một join phân tán với checkpoint**. Đối với dữ liệu lớn, dùng engine/cơ chế lưu trữ phù hợp, tránh gọi `collect(toList())` cho toàn bộ dataset.

### 9.2. Chống nổ số cặp do nhiều-nhiều

Giả sử một khóa xuất hiện 500.000 lần ở phía trái và 200.000 lần ở phía phải. Join đầy đủ có thể tạo:

\[
500000 \times 200000 = 100000000000
\]

tức **100 tỷ cặp bản ghi** cho riêng khóa đó. Chỉ tăng RAM hoặc thêm worker không làm kết quả này nhỏ đi nếu nghiệp vụ thật sự yêu cầu mọi cặp.

Cần:

1. Kiểm tra **cardinality dự kiến** trước khi join.
2. Xác minh phía được coi là dimension thực sự duy nhất theo khóa/phiên bản.
3. Chọn đúng **grain**; đôi khi chỉ cần aggregate phía nhiều trước khi ghép.
4. Dùng giới hạn, spill, partition hoặc join có ràng buộc thời gian/phiên bản.
5. Báo lỗi khi cardinality vượt hợp đồng thay vì âm thầm nhân tổng.

### 9.3. Ngân sách bộ nhớ và backpressure

Một join batch có thể đẩy bản ghi qua buffer/shuffle; một streaming join có thể lưu **unmatched events đang chờ** trong state. Nếu nguồn nhận 10.000 record/giây nhưng đích chỉ xử lý 7.000, backlog tăng 3.000 record/giây nếu không có điều tiết.

Cần giới hạn queue/batch size, kiểm soát số worker, theo dõi state size, heap/RSS, spill, network lag, checkpoint duration và số khóa nóng. **Một queue giới hạn số phần tử nhưng không giới hạn kích thước byte của mỗi record**; vẫn cần record size limit.

Phân tán theo khóa có thể làm các bản ghi cần join hội tụ về một nơi xử lý, nhưng **hot key** có thể khiến một partition quá tải. Cần kế hoạch xử lý skew và đảm bảo kết quả cuối không bị tách thành hai bản ghi cùng khóa không được hợp nhất.

## 10. Batch, micro-batch và streaming: khác nhau ở thời gian và trạng thái

### 10.1. Batch: nhiều tập hữu hạn

Batch thường nhận nhiều tệp/snapshot theo ngày rồi append, normalize và join với snapshot dimension.

Quy trình minh họa:

~~~mermaid
flowchart LR
    A["Orders ngày 28"] --> U["UNION ALL / append"]
    B["Orders ngày 29"] --> U
    U --> V["Validate + dedup theo hợp đồng"]
    V --> J["Join customers theo khóa/thời gian"]
    C["Customers snapshot / lịch sử"] --> J
    J --> O["Output + unmatched metrics"]
    V --> Q["Quarantine record lỗi"]
~~~

Khi chạy lại cùng snapshot, cần tạo kết quả giống nhau. Với sink, nên dùng **overwrite partition/upsert theo khóa và output version** thay vì append mù làm các dòng bị ghi đôi. Nếu hai tệp nguồn chồng phạm vi, phải có chính sách **dedup hoặc chọn phiên bản** trước khi công bố.

### 10.2. Micro-batch: dữ liệu liên quan nằm ở nhiều lô

Trong micro-batch, một đơn hàng có thể đến ở batch 1, thông tin khách hàng xuất hiện ở batch 2. Nếu mục tiêu yêu cầu enrichment đầy đủ, pipeline phải quyết định:

- Đơn hàng có được **xuất tạm với segment=null** không?
- Khi khách hàng tới sau, có **cập nhật bản đã xuất** không?
- Giới hạn chờ một khách chưa match là bao lâu?
- Nếu phát lại batch 1, cơ chế nào ngăn xuất bản ghi trùng?
- Khi dimension đã đổi version, bản cần ghép theo **thời gian đơn** hay **giá trị hiện tại**?

Batch riêng biệt không tự tạo ra **join xuyên các lô** nếu không duy trì state/kho tham chiếu bền vững.

### 10.3. Stream–table join và stream–stream join

**Stream–table join**: mỗi sự kiện đơn hàng được tra vào trạng thái bảng khách tại thời điểm theo chính sách. Cần biết lookup là **snapshot hiện tại**, snapshot tại thời điểm xử lý hay **bản lịch sử theo event time**. Lookup bất đồng bộ cần cơ chế retry, timeout, giới hạn request và chính sách khi bảng tham chiếu không sẵn sàng.

**Stream–stream join**: hai dòng sự kiện đến độc lập, có thể **khác thứ tự hoặc bị trễ**. Ví dụ `OrderCreated` và `PaymentCaptured` ghép theo `orderId` trong khoảng thời gian cho phép. Bộ xử lý phải giữ state chờ của hai phía, có khóa join và quy tắc thời gian, đồng thời quyết định khi nào bản ghi được coi là unmatched cuối cùng.

Một giới hạn join theo thời gian ví dụ:

~~~text
joinKey = orderId
match if payment.eventTime >= order.eventTime
     and payment.eventTime < order.eventTime + 30 minutes
~~~

Quy tắc trên chỉ là **giả định học tập**; thời lượng 30 phút và việc có được phép thanh toán trước giờ tạo đơn hay không phải được xác nhận với nghiệp vụ thực. Nếu không giới hạn thời gian chờ hoặc retention, state của hai stream có thể tăng mãi.

### 10.4. Watermark, dữ liệu muộn và sửa bản ghi

Nếu một `PaymentCaptured` xảy ra lúc 10:01 nhưng đến consumer lúc 10:10, join theo **event time** vẫn cần xét khoảng hiệu lực hợp đồng, không tự chuyển bản ghi sang cửa sổ 10:10.

- **Watermark** ước lượng tiến triển event time theo chính sách để quyết định đóng trạng thái; nó **không bảo đảm mọi event cũ đã đến**.
- **Allowed lateness** và **state retention** quyết định dữ liệu muộn có được ghép bổ sung hay phải đi correction/backfill/quarantine.
- **CDC update/delete** của khách hàng làm thay đổi dimension; nếu đầu ra đại diện trạng thái hiện hành, có thể cần update/retract những kết quả enrichment trước đó.
- Nếu yêu cầu **lịch sử tại event time**, cần versioned dimension hoặc temporal lookup; việc chỉ giữ trạng thái khách hàng mới nhất không đủ để tái dựng lịch sử.

Điểm khác biệt với append: việc hợp nhất dòng từ hai topic có thể không cần duy trì một bảng tra cứu lớn, nhưng **join cần giữ/tra quan hệ giữa hai phía theo khóa và thời gian**.

### 10.5. Exactly-once và idempotency

Giả sử chương trình xuất O100 kèm VIP thành công nhưng gặp lỗi trước khi commit checkpoint. Sau restart, nguồn gửi lại O100.

Nếu sink chỉ **append** kết quả join, O100 có thể xuất hiện **hai lần** dù nguồn nghiệp vụ chỉ có một đơn. Thiết kế có thể dùng:

1. **Định danh nguồn ổn định** (`orderId`, `eventId`, `revision` tùy loại event).
2. **Khóa đầu ra ổn định** cho một kết quả enrichment, ví dụ `(orderId, referenceVersion)` hoặc `(orderId, outputRevision)` theo hợp đồng.
3. **Upsert/transaction** khi sink hỗ trợ, hoặc dedup bền vững và checkpoint nhất quán.
4. **Manifest/offset/batch ID** để truy vết phạm vi đã đọc và phát lại có kiểm soát.
5. **Chính sách correction** khi dimension thay đổi hoặc bản ghi đến muộn.

Chỉ vì engine có xử lý exactly-once cho state nội bộ không có nghĩa **mọi API bên ngoài đều đúng một lần**. Cần xác minh end-to-end qua nguồn, state, outbox/broker và sink.

## 11. Chất lượng dữ liệu, lineage và quyền truy cập

### 11.1. Cần giữ thông tin truy vết nào?

Đối với output `EnrichedOrder`, ngoài các field nghiệp vụ, nên có metadata hoặc liên kết truy vết tới:

- Nguồn fact, ngày/phân vùng, `orderId`, schema version và batch/offset.
- Nguồn dimension, `customerId`, snapshot/version hoặc khoảng hiệu lực.
- `joinType`, `joinKey`, rule version, thời điểm enrichment.
- `matched/unmatched`, trạng thái cần bổ sung hoặc đã được hiệu chỉnh.
- Run ID/checkpoint/output revision để phục vụ replay và đối soát.

Không nhất thiết nhân bản toàn bộ bản ghi raw hoặc thông tin khách hàng nhạy cảm vào mọi output. Áp dụng **projection/allowlist**, quyền truy cập và thời gian lưu theo yêu cầu thực tế. **Lineage** có thể dùng manifest, source IDs và metadata bền vững thay vì lưu payload nhạy cảm ở mọi nơi.

### 11.2. Ba loại tình huống không khớp

| Tình huống | Ví dụ | Cách xử lý phải định nghĩa |
| --- | --- | --- |
| **Fact thiếu khóa** | Order không có `customerId` | Reject/quarantine; không tự ghép khách |
| **Khóa hợp lệ nhưng chưa tìm được dimension** | O103 → A99 | Giữ unmatched, chờ bổ sung, hoặc loại theo KPI đã phê duyệt |
| **Khóa khớp nhiều dòng dimension** | A02 trùng hoặc có hai version chồng hiệu lực | Conflict/cách ly hoặc chọn bản theo quy tắc version/thời gian |

Không được mặc định mọi unmatched là lỗi nguồn: ví dụ đơn có thể xuất hiện trước khi hệ khách hàng đồng bộ. Nhưng cũng không được âm thầm đổi null thành `"REGULAR"` nếu đó không phải chính sách nghiệp vụ, vì việc đó làm báo cáo phân khúc sai.

### 11.3. Metric nên theo dõi

| Chỉ số | Mục đích |
| --- | --- |
| Số dòng mỗi nguồn trước append | Xác nhận phạm vi đọc và số lượng dữ liệu |
| Số dòng sau append, số dòng trùng business key | Phát hiện chồng phạm vi, retry |
| Số dòng fact trước join | Mốc đối soát |
| Match/unmatched count/rate | Đánh giá độ đầy đủ enrichment |
| Max/average matches per key | Phát hiện cardinality không mong muốn |
| Số dimension key trùng, version conflict | Phát hiện dữ liệu tham chiếu hỏng |
| Tổng tiền trước/sau join | Phát hiện mất/nhân bản khoản tiền |
| Latency/lag mỗi phía join | Theo dõi dữ liệu chờ và đến muộn |
| State size/spill/checkpoint duration | Đảm bảo giới hạn tài nguyên và khôi phục |
| Output revision/retraction count | Theo dõi các lần enrichment bị hiệu chỉnh |

Những số đo này giúp phân biệt **lỗi dữ liệu**, **lỗi thực thi**, **thay đổi hợp đồng** và **độ trễ đồng bộ giữa các nguồn**.

## 12. Kiểm thử đúng đắn và bất biến

### 12.1. Bất biến của append

Nếu dùng `UNION ALL`/nối giữ mọi dòng với hai tập có 2 bản ghi:

\[
N_{\text{appended}}=N_A+N_B=2+2=4.
\]

Với dữ liệu VND hợp lệ và **không có lọc/dedup/chuyển đổi khác**:

\[
\operatorname{sum}(A \mathbin{+\!\!+} B)
=\operatorname{sum}(A)+\operatorname{sum}(B)
=300000+130000=430000.
\]

Nếu chọn `UNION DISTINCT` hoặc dedup theo business key, số dòng và tổng có thể giảm; khi đó phải giải thích **vì sao loại một bản ghi và theo hợp đồng nào**.

### 12.2. Bất biến của left join nhiều-một hợp lệ

Nếu mỗi `customerId` trong dimension có **tối đa một bản match**, và dữ liệu fact được giữ nguyên:

- Số dòng `LEFT JOIN` bằng số dòng fact: **4**.
- Mỗi `orderId` xuất hiện đúng một lần ở output.
- Tổng `amountVnd` trong các dòng order không đổi: **430000 VND**.
- Match count = **3**, unmatched count = **1**.
- Inner join count = **3**, tổng của phần match = **380000 VND**.

Những bất biến này **không đúng theo cùng dạng** khi dimension nhiều-một bị vi phạm, fact có dữ liệu trùng hoặc join là một-nhiều có chủ đích. Khi đó cần viết lại KPI theo **grain thực tế**, không ép kết quả qua một phép `DISTINCT`.

### 12.3. Ma trận kiểm thử

| Tình huống | Kỳ vọng | Lỗi cần bắt |
| --- | --- | --- |
| 2 tập đơn mỗi tập 2 dòng | Append 4 dòng, tổng 430000 | Bỏ mất một tập hoặc đọc sai schema |
| Hai nguồn cùng tên cột nhưng đảo vị trí | Chuẩn hóa trước khi `UNION ALL` | Ghép sai order/customer mà vẫn qua type check |
| Một bản ghi xuất hiện lại trong tập B | Giữ khi `UNION ALL`; dedup theo contract ở bước riêng | Nhầm `UNION` là business dedup |
| O103/A99 không có khách | LEFT giữ O103, `segment=null` | Dùng INNER khiến mất O103 |
| INNER trên tập ví dụ | 3 dòng, tổng 380000 | Báo tổng của mọi đơn là 380000 |
| A02 trùng hai dòng trong dimension | Phát hiện xung đột hoặc join có chủ đích; không tự nhân KPI | Tổng lên 630000 |
| Join thiếu `tenantId` khi ID lặp giữa tenant | Không ghép chéo tenant | Gán nhầm phân khúc |
| Dimension có hai version chồng hiệu lực | Conflict hoặc xử lý theo contract | Một đơn match hai segment |
| Order timestamp có offset khác nhưng cùng instant | Temporal join chọn cùng version | So chuỗi thời gian sai |
| Phía dimension cập nhật sau khi đã công bố | Correction/replay theo hợp đồng | Dùng bản mới để sửa lịch sử không đúng |
| Join hai phía đến khác thứ tự | Kết quả theo chính sách chờ/late event | Bỏ fact hợp lệ vì dimension đến sau |
| Restart sau ghi sink | Không ghi trùng output đã xác nhận | Append lặp |
| Join với bảng item một-nhiều | Không nhân tổng đơn sai nghĩa | Cộng đơn một lần cho mỗi item |
| Dataset lớn hơn heap | Bounded state, spill/partition, kiểm soát skew | `toList()` gây OOM |

### 12.4. Kiểm tra số liệu tập mẫu

~~~text
Orders ngày 28: 2 dòng, tổng 300000
Orders ngày 29: 2 dòng, tổng 130000
Append:          4 dòng, tổng 430000

Customers có: A01, A02, A03
LEFT JOIN:
  O100 -> VIP
  O101 -> REGULAR
  O102 -> VIP
  O103 -> null (unmatched)
  Count=4, Sum=430000

INNER JOIN:
  O100 -> VIP
  O101 -> REGULAR
  O102 -> VIP
  Count=3, Sum=380000

LEFT JOIN nếu A02 trùng trong dimension:
  O101 bị nhân thêm một dòng
  Count=5, Sum=630000 (sai nếu KPI vẫn ở grain đơn)
~~~

**Chú ý:** 630000 là tổng các hàng sau join sai cardinality, không phải tổng thực của các đơn. Đây là tín hiệu cần điều tra dữ liệu tham chiếu và điều kiện ghép.

## 13. Bài tập vận dụng

**Bài 1 — Append hay join?** Bạn có các tệp giao dịch tháng 10 và tháng 11, cùng schema. Bạn muốn một tập giao dịch gồm cả hai tháng, chưa bổ sung thuộc tính mới. Chọn phép gì?

**Gợi ý đáp án:** Append/`UNION ALL` sau khi kiểm tra schema và phạm vi; xác định quy tắc xử lý bản ghi trùng nếu hai nguồn chồng lịch sử. Không cần join theo ID.

**Bài 2 — Enrichment.** Bạn muốn thêm `customerSegment` vào từng đơn bằng `customerId` và giữ mọi đơn kể cả khi chưa có khách. Dùng join nào?

**Đáp án:** `LEFT JOIN` từ đơn sang bảng khách hoặc lookup tương đương. Cần kiểm tra dimension có tối đa một bản hợp lệ cho mỗi khóa/thời điểm.

**Bài 3 — Hai nguồn bị trùng `orderId` nhưng khác số tiền.** `UNION` có giải quyết được bản sửa không?

**Đáp án:** Không. Nếu giá trị khác, cả hai dòng có thể vẫn tồn tại. Cần xác định business key/revision, nguồn chuẩn, ngữ nghĩa snapshot/delta và chính sách chọn phiên bản.

**Bài 4 — Join nhân bản.** Một đơn 200000 VND match hai dòng khách hàng có cùng ID. `SUM(amountVnd)` sau join bằng bao nhiêu, và có đúng không?

**Đáp án:** Có thể thành 400000 VND cho riêng đơn đó; đây là **nhân hàng do join** và sai với KPI tổng giá trị đơn. Phải làm rõ dimension uniqueness/version trước khi tổng hợp.

**Bài 5 — Lọc sau left join.** Vì sao `WHERE c.segment='VIP'` khiến đơn có khách không tồn tại biến mất?

**Đáp án:** Giá trị `c.segment` là null ở hàng unmatched; điều kiện WHERE không đúng nên hàng bị lọc. Nếu muốn giữ mọi đơn nhưng chỉ match phân khúc VIP, phải tổ chức điều kiện ở ON hoặc xử lý rõ trạng thái matched/unmatched.

**Bài 6 — Temporal join.** Khách A01 là REGULAR trước ngày 01/11 rồi VIP sau ngày đó. Đơn tháng 10 cần gắn nhóm nào khi báo cáo “phân khúc tại thời điểm đặt”?

**Đáp án:** REGULAR, theo phiên bản có hiệu lực lúc đặt đơn. Join chỉ theo ID với snapshot hiện tại có thể gắn VIP sai quá khứ.

**Bài 7 — Streaming join.** `OrderCreated` đến trước `CustomerUpdated` hoặc `PaymentCaptured` nhiều phút. Cần thiết kế điều gì?

**Gợi ý:** Join key, giới hạn trạng thái chờ, event time, watermark/allowed lateness, snapshot/version của dimension, checkpoint, cách xử lý unmatched và sink idempotent khi replay.

**Bài 8 — Dữ liệu lớn.** Một bảng fact có 500 triệu dòng, bảng dimension có 20.000 dòng. Có nhất thiết nạp toàn fact vào RAM để join không?

**Đáp án:** Không. Có thể nạp **dimension nhỏ đã validate** thành map rồi quét fact theo từng record, hoặc dùng hash/broadcast join của engine. Vẫn phải đo kích thước thực và kiểm soát buffer/parallelism.

---

**Ghi nhớ:** **Nối tập bản ghi** đưa các dòng từ nhiều nguồn thành một luồng/tập có schema tương thích; **ghép theo khóa** liên kết các bản ghi dựa trên quan hệ nghiệp vụ để bổ sung thuộc tính hoặc kết hợp dữ kiện. `UNION ALL` và `Stream.concat` không thay thế `JOIN`; `JOIN` không tự bảo đảm cardinality hay bảo toàn tổng. Trong DATA_PROCESSING, kết quả chỉ đáng tin khi chốt rõ **grain, khóa, loại join, phiên bản dữ liệu, thời gian hiệu lực, chính sách unmatched, bộ nhớ/trạng thái và khả năng replay/đối soát**.
