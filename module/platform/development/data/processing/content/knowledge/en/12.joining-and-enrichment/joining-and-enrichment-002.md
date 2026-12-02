# Ghép trong, ghép trái, ghép đầy đủ và ý nghĩa bản ghi không khớp

Một giao dịch thanh toán có thể chỉ lưu `customerId`, trong khi báo cáo cần phân khúc khách hàng `segment` từ một nguồn khác. Để làm giàu dữ liệu, ta **ghép (join)** giao dịch với bảng khách hàng bằng khóa tương ứng. Nhưng nếu một giao dịch không tìm thấy khách hàng thì nó phải biến mất, được giữ lại với phần thông tin còn thiếu, hay bị cách ly? Nếu bảng khách hàng có bản ghi chưa từng phát sinh giao dịch, có cần xuất hiện trong kết quả không? Các câu hỏi đó quyết định sự khác nhau giữa **ghép trong (inner join)**, **ghép trái (left outer join)** và **ghép đầy đủ (full outer join)**.

Bài nằm trong chương **Ghép và làm giàu** của module **DATA_PROCESSING**. Người học sẽ kết nối thao tác join với chuẩn hóa, lọc, biến đổi, nhóm và tổng hợp bằng Java Collections và Stream API; đồng thời xem xét ý nghĩa của bản ghi không khớp trong batch, streaming và xử lý phân tán — nơi còn phải quản lý trạng thái, cửa sổ thời gian, backpressure, phát lại, lỗi và kiểm chứng kết quả.

## 1. Bài toán minh họa: giao dịch bên trái, khách hàng bên phải

Giả sử ta đã chuẩn hóa và chống trùng các sự kiện thanh toán `PAID`. Dữ liệu giao dịch (ký hiệu **L**, phía trái) gồm:

| Dòng | `eventId` | `tenantId` | `customerId` | `amountVnd` |
| --- | --- | --- | --- | ---: |
| L1 | E1 | T1 | C1 | 100.000 |
| L2 | E2 | T1 | C2 | 80.000 |
| L3 | E3 | T1 | C9 | 40.000 |
| L4 | E4 | T1 | C1 | 20.000 |
| L5 | E5 | T2 | C1 | 50.000 |

Bảng tham chiếu khách hàng (ký hiệu **R**, phía phải) gồm:

| Dòng | `tenantId` | `customerId` | `segment` |
| --- | --- | --- | --- |
| R1 | T1 | C1 | VIP |
| R2 | T1 | C2 | NEW |
| R3 | T1 | C3 | TRIAL |
| R4 | T2 | C1 | NEW |
| R5 | T2 | C5 | VIP |

**Khóa ghép** là **`(tenantId, customerId)`**, không phải chỉ `customerId`. `T1/C1` và `T2/C1` là hai khách khác nhau ở hai tenant. Đây là dữ liệu minh họa với quy ước mỗi khóa của bảng khách hàng xuất hiện **đúng một lần**. Các sự kiện đều đã qua kiểm tra hợp đồng và cùng thuộc ngày báo cáo Việt Nam `2026-11-29`.

Quan sát ba điều quan trọng:

1. **L3** (`T1/C9`) không tìm thấy khách tương ứng ở R: đây là **bản ghi trái không khớp**.
2. **R3** (`T1/C3`) và **R5** (`T2/C5`) không được bất kỳ giao dịch nào tham chiếu: đây là **các bản ghi phải không khớp**.
3. **L1** và **L4** cùng ghép được với **R1**. Đây không phải lỗi: nhiều giao dịch có thể thuộc một khách. Một hàng R có thể được ghép với nhiều hàng L, mặc dù khóa khách ở R vẫn duy nhất.

Trong ví dụ, tổng tiền gốc ở L là **290.000 VND**. Điều này sẽ giúp kiểm tra xem một chiến lược join giữ lại bao nhiêu giao dịch và liệu join có làm nhân bản doanh thu hay không.

## 2. Ba kiểu join giữ những bản ghi nào?

### 2.1. Inner join — chỉ giữ các cặp tìm thấy nhau

**Inner join** sinh một hàng kết quả cho mỗi **cặp** bản ghi trái/phải thỏa điều kiện ghép. Nếu không có đối tác tương ứng, bản ghi không xuất hiện trong kết quả inner join.

```text
INNER JOIN = các cặp (L,R) có khóa khớp
```

Kết quả của bộ dữ liệu minh họa:

| Giao dịch trái | Khách bên phải | Phân khúc | Tiền VND |
| --- | --- | --- | ---: |
| L1 / E1 | R1 / T1-C1 | VIP | 100.000 |
| L2 / E2 | R2 / T1-C2 | NEW | 80.000 |
| L4 / E4 | R1 / T1-C1 | VIP | 20.000 |
| L5 / E5 | R4 / T2-C1 | NEW | 50.000 |

**4 cặp khớp**, với tổng tiền **250.000 VND**. L3 không có khách nên không hiện diện; R3 và R5 cũng không hiện diện. Inner join hữu ích khi chỉ số **chỉ được công bố cho dữ liệu đã làm giàu thành công**, nhưng không nên âm thầm coi 250.000 VND là tổng doanh thu nguồn nếu 40.000 VND không khớp chưa được giải thích.

### 2.2. Left outer join — giữ mọi bản ghi bên trái

**Left join** giữ mọi bản ghi L. Nếu có đối tác R, sinh các cặp khớp; nếu không có, sinh một hàng giữ nguyên L với các trường lấy từ R ở trạng thái **không có giá trị** (trong SQL thường là `NULL`).

```text
LEFT JOIN = các cặp (L,R) khớp + các L không khớp với R rỗng
```

Kết quả:

| Giao dịch trái | Khách bên phải | Phân khúc | Tiền VND | Trạng thái |
| --- | --- | --- | ---: | --- |
| E1 | T1-C1 | VIP | 100.000 | MATCHED |
| E2 | T1-C2 | NEW | 80.000 | MATCHED |
| E3 | — | — | 40.000 | LEFT_ONLY |
| E4 | T1-C1 | VIP | 20.000 | MATCHED |
| E5 | T2-C1 | NEW | 50.000 | MATCHED |

Ở đây có **5 hàng kết quả** vì R có khóa duy nhất: bốn cặp khớp và một hàng trái không khớp. Tổng số tiền từ L vẫn là **290.000 VND** nếu ta cộng cột tiền trên các hàng này. Tuy nhiên, doanh thu theo **phân khúc** chưa thể gán đúng 40.000 VND của E3; phải có chính sách cho nhóm thiếu thông tin.

**Left join không mặc nhiên đồng nghĩa dữ liệu đầu ra hợp lệ hoàn toàn.** Nó chỉ bảo toàn phía trái về mặt quan hệ. Sau join, một bước nghiệp vụ có thể quyết định cách ly `LEFT_ONLY`, gán nhãn “chưa xác định” nếu được phép, hoặc giữ bản ghi chờ tham chiếu.

### 2.3. Full outer join — giữ cả phần khớp và không khớp của hai phía

**Full outer join** sinh tất cả các cặp khớp, các hàng L không khớp và các hàng R không khớp:

```text
FULL OUTER JOIN
  = MATCHED_PAIRS + LEFT_ONLY + RIGHT_ONLY
```

Kết quả:

| Giao dịch trái | Khách bên phải | Phân khúc | Tiền VND | Trạng thái |
| --- | --- | --- | ---: | --- |
| E1 | T1-C1 | VIP | 100.000 | MATCHED |
| E2 | T1-C2 | NEW | 80.000 | MATCHED |
| E3 | — | — | 40.000 | LEFT_ONLY |
| E4 | T1-C1 | VIP | 20.000 | MATCHED |
| E5 | T2-C1 | NEW | 50.000 | MATCHED |
| — | T1-C3 | TRIAL | — | RIGHT_ONLY |
| — | T2-C5 | VIP | — | RIGHT_ONLY |

Có **7 hàng kết quả**: bốn cặp khớp, một trái không khớp và hai phải không khớp. Hai hàng `RIGHT_ONLY` chỉ cho biết khách hàng chưa được giao dịch nào trong tập nguồn tham chiếu; **không có giao dịch để cộng doanh thu** và không nên tự thay giá trị tiền thiếu bằng một giao dịch `0 VND`.

Full outer join đặc biệt hữu ích cho **đối soát hai nguồn, so sánh độ bao phủ dữ liệu và tìm phần dư ở cả hai phía**. Nó không có nghĩa “mọi hàng đều cần được tính vào chỉ số tiền”.

### 2.4. Bảng đối chiếu nhanh

| Tính chất | INNER | LEFT | FULL OUTER |
| --- | --- | --- | --- |
| Sinh cặp L–R khớp khóa | Có | Có | Có |
| Giữ bản ghi L không có R | Không | Có | Có |
| Giữ bản ghi R không có L | Không | Không | Có |
| Có giá trị R thiếu trên một hàng L? | Không | Có | Có |
| Có hàng chỉ chứa R, không có L? | Không | Không | Có |
| Mục đích thường gặp | Chỉ lấy dữ liệu đã liên kết | Làm giàu mà giữ toàn bộ phía nguồn chính | Đối soát/kiểm kê cả hai nguồn |

Tên **trái/phải phụ thuộc vị trí trong câu lệnh**, không phải thuộc tính cố hữu của bảng. Đổi thứ tự hai bảng và vẫn dùng LEFT JOIN thì tập bản ghi được giữ sẽ đổi.

## 3. “Không khớp” có phải là “dữ liệu lỗi” không?

Không thể quyết định chỉ bằng việc `join` trả ra `NULL`. **Không khớp là một quan sát kỹ thuật về quan hệ**, còn “lỗi” là kết luận dựa trên **hợp đồng và độ hoàn chỉnh của nguồn**.

| Tình huống | Diễn giải có thể đúng | Cách xử lý thích hợp |
| --- | --- | --- |
| Giao dịch `PAID` trỏ tới `T1/C9`, nhưng snapshot khách hoàn chỉnh không có khóa | Vi phạm tham chiếu hoặc nguồn phát mã sai | `REJECTED/UNKNOWN_CUSTOMER`, giữ raw và sourceRef |
| Giao dịch đến trước sự kiện tạo khách trong hệ streaming | Thiếu tham chiếu **tạm thời** | `PENDING_REFERENCE`, chờ có giới hạn và xử lý lại |
| Khách `T1/C3` không có giao dịch trong khoảng đang xét | Có thể là khách chưa mua hàng; hoàn toàn bình thường | `RIGHT_ONLY` cho đối soát, không tự đánh dấu lỗi |
| Khách có giao dịch nhưng dữ liệu phân khúc bị `null` | Cặp khóa vẫn có thể **khớp**, chỉ thiếu thuộc tính | Kiểm tra ràng buộc `segment` riêng, không nhầm với không tìm được khách |
| Bảng khách vừa đổi khóa/tenant, dữ liệu giao dịch vẫn ở mã cũ | Lỗi ánh xạ khóa hoặc yêu cầu phiên bản/alias | Truy vết nguồn và áp dụng chính sách tương thích khóa |
| Dịch vụ tra cứu khách HTTP 503 | Không biết liệu khách có tồn tại hay không | Retry/dừng ở tầng hạ tầng, không gán `UNKNOWN_CUSTOMER` |

Một bộ phân loại hữu ích ở phía trái:

```text
VALID_INPUT
  -> MATCHED                    # ghép đúng một bản ghi tham chiếu
  -> LEFT_ONLY_PENDING          # có thể chờ tham chiếu đến sau
  -> LEFT_ONLY_REJECTED         # thiếu tham chiếu trái hợp đồng đã chốt
  -> MULTIPLE_MATCHES           # trái hợp đồng join nhiều–một

INVALID_INPUT                    # sai khóa, schema, timestamp, ...
TECHNICAL_RETRY                 # dịch vụ join hoặc sink đang lỗi
```

Lưu ý: `MULTIPLE_MATCHES` là nhánh *kiểm tra bội số*; join quan hệ vẫn có thể sinh các cặp nhân bản trước khi được kiểm tra. Cần xác định quy tắc xử lý xung đột dimension, không chỉ dùng `distinct()` sau cùng để xóa dấu vết.

## 4. Kiểu quan hệ và bội số join: nguồn gốc của doanh thu bị nhân đôi

Kết quả join không phải một tập hợp các khóa duy nhất. SQL và cách triển khai theo danh sách thường có **ngữ nghĩa bag/multiset**: các hàng trùng giá trị có thể vẫn xuất hiện nhiều lần, và mỗi cặp hàng thỏa điều kiện join đều được sinh ra.

Cho một khóa `k`:

- `L(k)`: số hàng trái có khóa `k`;
- `R(k)`: số hàng phải có khóa `k`;
- `matchedPairs(k) = L(k) × R(k)` khi cả hai số đều dương.

| Số hàng L cùng khóa | Số hàng R cùng khóa | Số cặp INNER | Hàng LEFT cho khóa đó | Nhận xét |
| ---: | ---: | ---: | ---: | --- |
| 2 | 1 | 2 | 2 | Nhiều–một, thường là giao dịch → khách |
| 1 | 2 | 2 | 2 | Một–nhiều, có thể nhân đôi giao dịch |
| 2 | 2 | 4 | 4 | Nhiều–nhiều, tăng bội số |
| 1 | 0 | 0 | 1 | Một hàng `LEFT_ONLY` |
| 0 | 1 | 0 | 0 | Chỉ xuất hiện ở FULL như `RIGHT_ONLY` |

Trong ví dụ chính, `T1/C1` có **2 giao dịch** nhưng chỉ **1 hàng khách**, sinh 2 cặp đúng. Nếu bảng khách vô tình có thêm hàng thứ hai `T1/C1, VIP-ALT`, cùng hai giao dịch sẽ sinh **4 cặp** thay vì 2. Tổng cặp inner từ 4 tăng thành **6**; phép `SUM(amountVnd)` sau join có thể cộng thêm **120.000 VND** dù số tiền nguồn không thay đổi.

Trước khi ghép để làm giàu một giao dịch bằng **một phân khúc khách**, hợp đồng cần kiểm tra:

1. `(tenantId,customerId)` ở bảng tham chiếu có **duy nhất** tại phiên bản/điểm thời gian áp dụng?
2. Mỗi giao dịch dự kiến khớp **0 hoặc 1** hàng tham chiếu hay có thể khớp nhiều hàng?
3. Nếu có nhiều phiên bản khách, có chọn đúng **một phiên bản hiệu lực** tại `eventTime` chưa?
4. Nếu nguồn có các sự kiện thanh toán phát lại, đã chống trùng theo **định danh logic** chưa?
5. Nếu hệ thống chủ ý join nhiều–nhiều (ví dụ đơn hàng–danh mục), khoản tiền cần phân bổ theo nguyên tắc nào để không nhân đôi?

**Công thức số hàng tổng quát** trên các khóa hợp lệ là:

```text
matchedPairs = sum_k (L(k) * R(k))
leftOnly     = sum_k (L(k) nếu R(k) = 0)
rightOnly    = sum_k (R(k) nếu L(k) = 0)

innerRows = matchedPairs
leftRows  = matchedPairs + leftOnly
fullRows  = matchedPairs + leftOnly + rightOnly
```

Khi bảng R duy nhất theo khóa, `leftRows = số hàng L` nếu không có luật lọc phụ làm mất hàng. Khi R không duy nhất, **LEFT JOIN vẫn giữ tất cả hàng L nhưng số hàng kết quả có thể lớn hơn số hàng L**.

## 5. SQL: biểu diễn ba phép join và kiểm tra bản ghi không khớp

Giả sử có hai bảng `paid_events p` và `customer_snapshot c` với cặp khóa `tenant_id, customer_id`. Điều kiện join trong mọi truy vấn đều dùng cả tenant để tránh ghép nhầm khách.

### Inner join

```sql
SELECT p.event_id, p.tenant_id, p.customer_id,
       p.amount_vnd, c.segment
FROM paid_events AS p
INNER JOIN customer_snapshot AS c
  ON p.tenant_id = c.tenant_id
 AND p.customer_id = c.customer_id;
```

### Left outer join

```sql
SELECT p.event_id, p.tenant_id, p.customer_id,
       p.amount_vnd, c.segment
FROM paid_events AS p
LEFT JOIN customer_snapshot AS c
  ON p.tenant_id = c.tenant_id
 AND p.customer_id = c.customer_id;
```

Để tìm các sự kiện trái không khớp:

```sql
SELECT p.event_id, p.tenant_id, p.customer_id, p.amount_vnd
FROM paid_events AS p
LEFT JOIN customer_snapshot AS c
  ON p.tenant_id = c.tenant_id
 AND p.customer_id = c.customer_id
WHERE c.customer_id IS NULL;
```

Đây là cách thông dụng **khi khóa phải không được `NULL` ở một cặp ghép hợp lệ**. Nếu bảng R có trường khóa tùy chọn hoặc điều kiện `ON` đặc biệt, cần xác định lại cột kiểm tra/điều kiện `NOT EXISTS` để tránh phân loại sai.

### Full outer join

```sql
SELECT p.event_id,
       COALESCE(p.tenant_id, c.tenant_id) AS tenant_id,
       COALESCE(p.customer_id, c.customer_id) AS customer_id,
       p.amount_vnd,
       c.segment
FROM paid_events AS p
FULL OUTER JOIN customer_snapshot AS c
  ON p.tenant_id = c.tenant_id
 AND p.customer_id = c.customer_id;
```

`COALESCE` trong ví dụ giúp biểu diễn khóa chung khi chỉ một phía hiện diện; **không dùng `COALESCE(amount_vnd, 0)` để biến khách `RIGHT_ONLY` thành giao dịch 0 VND** nếu nghiệp vụ cần phân biệt “không có giao dịch” và “giao dịch trị giá 0”. Không phải mọi hệ SQL hỗ trợ cú pháp `FULL OUTER JOIN` trực tiếp: cần kiểm tra phương ngữ, hoặc thiết kế tương đương bằng các phần join/anti-join thích hợp.

### Cẩn thận với `WHERE` sau LEFT JOIN

```sql
SELECT p.event_id, c.segment
FROM paid_events p
LEFT JOIN customer_snapshot c
  ON p.tenant_id = c.tenant_id
 AND p.customer_id = c.customer_id
WHERE c.segment = 'VIP';
```

Điều kiện `WHERE c.segment = 'VIP'` loại cả những hàng có `segment IS NULL`, khiến các sự kiện `LEFT_ONLY` **biến mất khỏi kết quả**. Truy vấn này phù hợp nếu ta muốn **chỉ những sự kiện đã ghép được phân khúc VIP**, nhưng không còn bảo toàn mọi bản ghi trái như câu chuyện left join ban đầu.

Chuyển điều kiện `c.segment = 'VIP'` vào `ON` sẽ **giữ các hàng L** nhưng xem mọi khách không thuộc VIP là *không khớp điều kiện ghép mới*. Hai cách này có ý nghĩa khác nhau; phải chọn theo mục tiêu phân tích, không sửa theo thói quen.

### Khóa `NULL`: Java Map và SQL có thể khác nhau

Với phép so sánh chuẩn `p.customer_id = c.customer_id` trong SQL, `NULL = NULL` không đánh giá là đúng, nên hai khóa thiếu không được ghép với nhau. Một `Map` Java có thể chứa khóa `null` hoặc một đối tượng khóa ghép có thành phần `null`, và `equals` có thể coi hai khóa đó bằng nhau. Vì vậy, khi mô phỏng SQL bằng Collections phải có **quy tắc rõ ràng cho khóa thiếu**: cách ly, coi là không khớp hoặc thực hiện kiểu so sánh null-safe theo hợp đồng. Ví dụ Java bên dưới **từ chối khóa rỗng trước khi join** để tránh ghép nhầm.

## 6. Java 17: triển khai INNER, LEFT và FULL bằng Collections

Với dữ liệu vừa RAM, có thể tạo **chỉ mục băm phía R** theo `CustomerKey`, sau đó duyệt L để tìm đối tác. Để hỗ trợ FULL JOIN, cần biết **hàng R cụ thể nào đã từng khớp**, kể cả khi bảng R có nhiều hàng bằng nội dung. Vì vậy, ví dụ gán **vị trí dòng** cho mỗi hàng R, không chỉ dùng `Set<Customer>` (vốn có thể gộp hai hàng giống nhau).

Quy tắc và giới hạn ví dụ:

- Tất cả sự kiện trong danh sách L đều đã được kiểm tra là `PAID`, số tiền VND không âm, `eventId` ổn định và duy nhất. Ngày nhóm dùng `eventTime` theo `Asia/Ho_Chi_Minh`.
- `CustomerKey = (tenantId, customerId)`. Nếu thành phần khóa rỗng/`null`, chương trình **dừng với lỗi dữ liệu** thay vì tự ghép.
- Thuật toán join **bảo toàn mọi cặp** thỏa khóa, kể cả khi bảng R trùng khóa; riêng bước làm giàu doanh thu theo một phân khúc phải kiểm tra **tính duy nhất R** trước khi công bố kết quả.
- `JoinRow` có thể thiếu `payment` hoặc `customer` ở outer join. `MatchType` cho biết vì sao; không truy cập vào phía thiếu nếu chưa kiểm tra trạng thái.

Lưu tệp thành `JoinTypesDemo.java` khi muốn chạy riêng trong môi trường Java 17:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class JoinTypesDemo {
    record CustomerKey(String tenantId, String customerId) {}

    record Payment(String eventId, String tenantId, String customerId,
                   BigDecimal amountVnd, Instant eventTime) {
        CustomerKey key() { return new CustomerKey(tenantId, customerId); }
    }

    record Customer(String tenantId, String customerId, String segment) {
        CustomerKey key() { return new CustomerKey(tenantId, customerId); }
    }

    record IndexedCustomer(int position, Customer customer) {}

    enum JoinKind { INNER, LEFT, FULL }
    enum MatchType { MATCHED, LEFT_ONLY, RIGHT_ONLY }

    record JoinRow(Payment payment, Customer customer, MatchType type) {}

    record GroupKey(LocalDate day, String tenantId, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            if (byDay != 0) return byDay;
            int byTenant = tenantId.compareTo(other.tenantId);
            return byTenant != 0
                    ? byTenant : segment.compareTo(other.segment);
        }
    }

    static final ZoneId REPORT_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    static void requireKey(CustomerKey key) {
        if (key.tenantId() == null || key.tenantId().isBlank()
                || key.customerId() == null || key.customerId().isBlank()) {
            throw new IllegalArgumentException("INVALID_JOIN_KEY");
        }
    }

    // Chỉ gọi khi hợp đồng yêu cầu dimension một hàng/khóa.
    static void requireUniqueDimension(List<Customer> customers) {
        Set<CustomerKey> seen = new HashSet<>();
        for (Customer customer : customers) {
            requireKey(customer.key());
            if (!seen.add(customer.key())) {
                throw new IllegalArgumentException(
                    "DUPLICATE_CUSTOMER_KEY: " + customer.key());
            }
        }
    }

    // Hash join theo bag semantics: mỗi cặp thỏa khóa là một hàng.
    static List<JoinRow> join(
            List<Payment> payments,
            List<Customer> customers,
            JoinKind kind) {

        Map<CustomerKey, List<IndexedCustomer>> rightIndex =
            new HashMap<>();
        for (int i = 0; i < customers.size(); i++) {
            Customer customer = customers.get(i);
            requireKey(customer.key());
            rightIndex.computeIfAbsent(
                customer.key(), ignored -> new ArrayList<>()
            ).add(new IndexedCustomer(i, customer));
        }

        boolean[] matchedRight = new boolean[customers.size()];
        List<JoinRow> result = new ArrayList<>();

        for (Payment payment : payments) {
            requireKey(payment.key());
            List<IndexedCustomer> matches =
                rightIndex.getOrDefault(payment.key(), List.of());

            if (matches.isEmpty()) {
                if (kind != JoinKind.INNER) {
                    result.add(new JoinRow(
                        payment, null, MatchType.LEFT_ONLY));
                }
                continue;
            }

            for (IndexedCustomer match : matches) {
                result.add(new JoinRow(
                    payment, match.customer(), MatchType.MATCHED));
                matchedRight[match.position()] = true;
            }
        }

        // FULL JOIN thêm đúng những hàng R chưa tham gia cặp nào.
        if (kind == JoinKind.FULL) {
            for (int i = 0; i < customers.size(); i++) {
                if (!matchedRight[i]) {
                    result.add(new JoinRow(
                        null, customers.get(i), MatchType.RIGHT_ONLY));
                }
            }
        }
        return result;
    }

    static long countType(List<JoinRow> rows, MatchType type) {
        return rows.stream().filter(row -> row.type() == type).count();
    }

    static BigDecimal totalPayments(List<Payment> payments) {
        return payments.stream()
            .map(Payment::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public static void main(String[] args) {
        Instant time = Instant.parse("2026-11-28T17:05:00Z");
        List<Payment> payments = List.of(
            new Payment("E1", "T1", "C1", new BigDecimal("100000"), time),
            new Payment("E2", "T1", "C2", new BigDecimal("80000"), time),
            new Payment("E3", "T1", "C9", new BigDecimal("40000"), time),
            new Payment("E4", "T1", "C1", new BigDecimal("20000"), time),
            new Payment("E5", "T2", "C1", new BigDecimal("50000"), time)
        );
        List<Customer> customers = List.of(
            new Customer("T1", "C1", "VIP"),
            new Customer("T1", "C2", "NEW"),
            new Customer("T1", "C3", "TRIAL"),
            new Customer("T2", "C1", "NEW"),
            new Customer("T2", "C5", "VIP")
        );

        // Mỗi khách có một phân khúc trong snapshot này.
        requireUniqueDimension(customers);

        List<JoinRow> inner = join(payments, customers, JoinKind.INNER);
        List<JoinRow> left = join(payments, customers, JoinKind.LEFT);
        List<JoinRow> full = join(payments, customers, JoinKind.FULL);

        long matched = countType(full, MatchType.MATCHED);
        long leftOnly = countType(full, MatchType.LEFT_ONLY);
        long rightOnly = countType(full, MatchType.RIGHT_ONLY);

        // Chỉ lấy hàng có cả payment và customer để tính doanh thu
        // theo segment; không tạo giao dịch 0 VND cho RIGHT_ONLY.
        Map<GroupKey, BigDecimal> revenueByGroup = inner.stream()
            .collect(Collectors.groupingBy(
                row -> new GroupKey(
                    row.payment().eventTime()
                       .atZone(REPORT_ZONE).toLocalDate(),
                    row.payment().tenantId(),
                    row.customer().segment()
                ),
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    row -> row.payment().amountVnd(),
                    BigDecimal::add
                )
            ));

        BigDecimal sourceAmount = totalPayments(payments);
        BigDecimal matchedAmount = revenueByGroup.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal missingReferenceAmount = full.stream()
            .filter(row -> row.type() == MatchType.LEFT_ONLY)
            .map(row -> row.payment().amountVnd())
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        // Vì dimension là duy nhất, mỗi payment xuất hiện đúng một lần
        // trong LEFT JOIN (khớp hoặc LEFT_ONLY).
        if (inner.size() != 4 || left.size() != payments.size()
                || full.size() != 7
                || matched != 4 || leftOnly != 1 || rightOnly != 2
                || sourceAmount.compareTo(
                       matchedAmount.add(missingReferenceAmount)) != 0) {
            throw new IllegalStateException("JOIN_RECONCILIATION_FAILED");
        }

        System.out.printf("INNER=%d LEFT=%d FULL=%d%n",
            inner.size(), left.size(), full.size());
        System.out.printf("MATCHED_PAIRS=%d LEFT_ONLY=%d RIGHT_ONLY=%d%n",
            matched, leftOnly, rightOnly);
        revenueByGroup.forEach((key, value) ->
            System.out.printf("%s | %s | %s | %s VND%n",
                key.day(), key.tenantId(), key.segment(),
                value.toPlainString()));
        System.out.printf(
            "SOURCE_AMOUNT=%s MATCHED_AMOUNT=%s LEFT_ONLY_AMOUNT=%s%n",
            sourceAmount.toPlainString(), matchedAmount.toPlainString(),
            missingReferenceAmount.toPlainString());

        // Thử dữ liệu dimension sai cardinality để thấy nguy cơ nổ cặp.
        List<Customer> duplicatedDimension = new ArrayList<>(customers);
        duplicatedDimension.add(new Customer("T1", "C1", "VIP-ALT"));
        int inflatedRows = join(
            payments, duplicatedDimension, JoinKind.INNER).size();
        if (inflatedRows != 6) {
            throw new IllegalStateException("UNEXPECTED_JOIN_MULTIPLICITY");
        }
        System.out.println("DUPLICATE_DIMENSION_INNER_ROWS=" + inflatedRows);
        try {
            requireUniqueDimension(duplicatedDimension);
            throw new IllegalStateException("DUPLICATE_NOT_DETECTED");
        } catch (IllegalArgumentException expected) {
            System.out.println("DUPLICATE_DIMENSION_REJECTED=true");
        }
    }
}
```

Kết quả dự kiến:

```text
INNER=4 LEFT=5 FULL=7
MATCHED_PAIRS=4 LEFT_ONLY=1 RIGHT_ONLY=2
2026-11-29 | T1 | NEW | 80000 VND
2026-11-29 | T1 | VIP | 120000 VND
2026-11-29 | T2 | NEW | 50000 VND
SOURCE_AMOUNT=290000 MATCHED_AMOUNT=250000 LEFT_ONLY_AMOUNT=40000
DUPLICATE_DIMENSION_INNER_ROWS=6
DUPLICATE_DIMENSION_REJECTED=true
```

**Diễn giải:** `INNER` có 4 cặp vì E3 không tìm được khách; `LEFT` có 5 hàng vì giữ E3; `FULL` thêm 2 khách không được giao dịch tham chiếu. Ba nhóm doanh thu sau inner join cộng **250.000 VND**; 40.000 VND từ E3 nằm ở tuyến `LEFT_ONLY`. Khi thêm một bản ghi khách `T1/C1` trùng khóa, hai giao dịch E1/E4 đều ghép thêm một lần, làm số cặp inner tăng từ 4 lên **6**. `requireUniqueDimension` phát hiện và chặn dữ liệu tham chiếu không đạt hợp đồng.

### Giới hạn của ví dụ

Đây là **hash join trên RAM**: chỉ mục phía phải, các danh sách cặp và ba kết quả join đều được giữ trong bộ nhớ. Với nguồn lớn hoặc bảng tham chiếu rất lớn, thiết kế cần partition, spill, sort-merge join hoặc một engine hỗ trợ external join. Độ phức tạp kỳ vọng của hash join khi băm phân bố tốt là gần `O(|L| + |R| + số_cặp_kết_quả)`, còn RAM phụ thuộc kích thước chỉ mục và kết quả; trường hợp join nhiều–nhiều có thể khiến số cặp rất lớn.

Chương trình không triển khai parser, quarantine bền vững, checkpoint, replay hay database transaction. Nó giả định hai nguồn đã được chuẩn hóa, bảng khách hàng là một snapshot xác định và event ID ở L đã chống trùng. Các kiểm tra `null/blank` dừng khi gặp khóa lỗi để tránh ghép sai; production có thể **cách ly bản ghi theo nguồn và reason code** thay vì dừng toàn bộ lô, tùy hợp đồng.

## 7. Đối soát số lượng và giá trị sau join

Để phân biệt bản ghi không khớp với dữ liệu bị mất, cần đo **đúng đơn vị**: hàng trái, hàng phải, cặp ghép và giá trị nghiệp vụ.

### 7.1. Số lượng của từng phía

Trong bộ dữ liệu mẫu với dimension R duy nhất:

```text
leftInputRows = 5
rightInputRows = 5

matchedLeftRows = 4
unmatchedLeftRows = 1
matchedRightRows = 3     # R1, R2, R4
unmatchedRightRows = 2   # R3, R5

matchedPairs = 4         # R1 tham gia hai cặp L1-R1 và L4-R1
innerRows = 4
leftRows = 4 + 1 = 5
fullRows = 4 + 1 + 2 = 7
```

Hai phép cân đối **không được trộn lẫn**:

```text
leftInputRows  = matchedLeftRows  + unmatchedLeftRows
rightInputRows = matchedRightRows + unmatchedRightRows

fullOutputRows = matchedPairs + unmatchedLeftRows + unmatchedRightRows
```

`matchedRightRows=3` là số hàng R khác nhau **đã tham gia ít nhất một cặp**, không phải số cặp `matchedPairs=4`. Không được giả định hai giá trị này bằng nhau khi nhiều giao dịch cùng khách.

### 7.2. Bảo toàn tổng tiền trong trường hợp join nhiều–một

Khi mỗi giao dịch khớp **tối đa một** khách và mọi giao dịch đều đóng góp một lần vào hoặc `MATCHED` hoặc `LEFT_ONLY`:

```text
sourceAmount = matchedAmount + unmatchedLeftAmount
290000       = 250000       + 40000
```

Nếu inner join loại E3 mà dashboard vẫn ghi “tổng doanh thu nguồn 290.000”, kết quả bị thiếu **40.000 VND**. Cách xử lý phụ thuộc ý nghĩa chỉ số: có thể công bố “doanh thu đã làm giàu thành công: 250.000”, giữ tuyến lỗi 40.000 và một tỷ lệ đầy đủ; hoặc chặn công bố đến khi đối soát đạt điều kiện.

Nếu R có khóa trùng, `matchedAmount` tính từ **cặp ghép** có thể **lớn hơn** tổng tiền các giao dịch trái. Trong trường hợp này, không thể dùng đẳng thức trên để hợp thức hóa kết quả; phải kiểm tra hoặc giải quyết bội số join trước khi tổng hợp. Không dùng `SELECT DISTINCT` trên output một cách mù quáng: hai giao dịch thật có thể có cùng số tiền và phân khúc, trong khi các cặp join trùng có thể mang dữ liệu khác nhau.

### 7.3. Những metric nên có

| Metric | Ý nghĩa | Dấu hiệu bất thường |
| --- | --- | --- |
| `left_input_count` | Số sự kiện hợp lệ được đưa vào join | Không khớp tập đã chốt từ nguồn |
| `right_snapshot_count` | Số hàng dimension trong snapshot | Thay đổi mà không có version |
| `matched_left_count` | Số sự kiện L tìm thấy ít nhất một R | Giảm bất thường sau cập nhật bảng khách |
| `left_only_count` | Số L không có R | Nguồn gửi mã khách lạ, dimension đến chậm |
| `right_only_count` | Số R không có L | Có thể bình thường: khách chưa giao dịch |
| `matched_pair_count` | Số cặp ghép thực tế | Vượt số L khi kỳ vọng R nhiều–một |
| `duplicate_right_key_count` | Số khóa R vi phạm tính duy nhất | Nguy cơ nhân đôi tổng |
| `left_only_amount` | Giá trị giao dịch chưa làm giàu được | Mức doanh thu chưa được phân khúc |
| `retry_count`, `pending_age` | Tiến độ xử lý thiếu tham chiếu | Bản ghi chờ hoặc lỗi kỹ thuật kéo dài |

Các metric cần gắn `sourceVersion`, `referenceSnapshot`, `joinRuleVersion` và khoảng dữ liệu/offset phù hợp để so sánh đúng phạm vi. Một snapshot dimension mới có thể thay đổi tỷ lệ khớp mà **không phải** vì sự kiện thanh toán mới xuất hiện.

## 8. Join theo thời gian: cùng khóa nhưng khác phiên bản

Ở hệ thật, khách hàng có thể đổi phân khúc theo thời gian. Chỉ join `(tenantId, customerId)` với bảng hiện tại chưa đủ để định nghĩa báo cáo lịch sử.

Giả sử khách `T1/C1` thuộc `NEW` trước ngày 20/11 và `VIP` kể từ ngày 20/11:

| Khách | Hiệu lực từ | Hiệu lực đến (không bao gồm) | Phân khúc |
| --- | --- | --- | --- |
| T1/C1 | 2026-11-01T00:00Z | 2026-11-20T00:00Z | NEW |
| T1/C1 | 2026-11-20T00:00Z | — | VIP |

Một giao dịch ngày 15/11 và một giao dịch ngày 25/11 có cùng khóa khách nhưng **phân khúc tại event time khác nhau**. Có hai chỉ số hợp lệ nhưng trả lời câu hỏi khác nhau:

1. **Join theo snapshot hiện tại:** mọi giao dịch của C1 có thể được gán `VIP` vì tại lúc báo cáo C1 là VIP.
2. **Temporal/as-of join:** giao dịch được gán theo bản ghi khách **có hiệu lực tại thời điểm sự kiện**.

Với temporal join, điều kiện khái niệm là:

```sql
ON p.tenant_id = c.tenant_id
AND p.customer_id = c.customer_id
AND p.event_time >= c.valid_from
AND (p.event_time < c.valid_to OR c.valid_to IS NULL)
```

Các khoảng hiệu lực cần **không chồng nhau** cho cùng khóa nếu muốn mỗi sự kiện khớp tối đa một phiên bản khách. `eventTime`, `validFrom` và `validTo` phải có cùng ngữ nghĩa thời điểm, không lẫn giờ địa phương với UTC. Nếu bảng dimension chỉ có ngày và không có giờ, cần định nghĩa múi giờ cũng như ranh giới đầu/cuối ngày.

Trong streaming, bảng tham chiếu có thể đến muộn hoặc được sửa hồi tố. Hệ thống phải chọn giữa **giữ kết quả theo snapshot đã chốt**, **chờ đủ tham chiếu** hoặc **phát bản cập nhật** của giao dịch/nhóm trước đó. Nếu bản cập nhật đổi phân khúc, cần **rút đóng góp khỏi nhóm cũ rồi cộng vào nhóm mới**; không chỉ cộng thêm một khoản tiền.

## 9. Batch, streaming và xử lý phân tán

### 9.1. Batch: có thể chốt hai tập đầu vào và đối soát

Với batch, cả L và R có thể là snapshot đã chốt. Ta có thể thực hiện hash join (khi R vừa RAM), sort-merge join (khi cả hai đã sắp theo khóa), hoặc join theo phân vùng/đĩa. Sau khi hoàn tất, đối soát:

- Số hàng và số tiền L trước/sau join;
- Số cặp ghép, số hàng L/R chưa ghép;
- Số khóa R trùng và số bản ghi thiếu tham chiếu;
- Phiên bản bảng tham chiếu, quy tắc lọc và cách tính kết quả;
- Khả năng chạy lại cùng snapshot cho cùng kết quả, không ghi trùng ở sink.

Nếu R rất lớn, `Map<CustomerKey,...>` có thể vượt RAM. Có thể **external sort cả hai phía theo khóa và merge join**, hoặc dùng engine có spill/partitioned hash join. Với dữ liệu đã sort, cần đặc biệt xử lý đúng **nhóm khóa trùng** để không bỏ hoặc nhân đôi các cặp.

### 9.2. Streaming: bản ghi “không khớp” có thể chưa phải kết luận cuối

Trong streaming, một sự kiện L có thể đến trước bản ghi R tương ứng. Một **left outer join** theo event time và cửa sổ ghép chỉ được kết luận `LEFT_ONLY` cuối cùng sau khi đáp ứng chính sách về **cửa sổ, watermark, lateness và tính đầy đủ**. Nếu emit `LEFT_ONLY` ngay khi chưa thấy R, một R đến sau có thể buộc hệ thống **thu hồi hoặc sửa** kết quả đã phát.

Ví dụ:

```text
10:03  L: payment E1 cho T1/C1 đến
10:05  Chưa thấy R có hiệu lực trong cửa sổ: trạng thái tạm chờ
10:08  R: customer T1/C1 đến muộn
10:09  Join E1 với R, làm giàu segment; đóng trạng thái tạm theo chính sách
```

Nếu người dùng đã xem hàng E1 với `segment=NULL` lúc 10:05, hệ thống cần thay thế/kết toán lại bản ghi cũ khi ghép thành công, thay vì coi `E1 LEFT_ONLY` và `E1 MATCHED` là **hai giao dịch độc lập**. Điều kiện chốt phụ thuộc watermark và allowed lateness; watermark là tín hiệu tiến độ dựa trên giả định, **không chứng minh tuyệt đối không còn dữ liệu cũ**.

Với **full outer streaming join**, cả hai phía đều có thể xuất hiện trước hoặc sau. Cần lưu **state của L và R**, theo dõi những hàng nào đã khớp, và quyết định lúc nào phát `LEFT_ONLY`/`RIGHT_ONLY`. Một luồng vô hạn không có ranh giới thời gian hoặc giả định chốt phù hợp không thể xác định một hàng “sẽ không bao giờ có đối tác”.

### 9.3. Trạng thái, TTL, phát lại và backpressure

Hash state cho join streaming có thể tăng nhanh theo số khóa và số sự kiện chưa tìm được đối tác. **TTL** quá ngắn sẽ làm mất khả năng ghép với dữ liệu đến muộn; TTL vô hạn sẽ tiêu tốn bộ nhớ/đĩa không kiểm soát. Hợp đồng cần xác định độ trễ cho phép, ranh giới thời gian, TTL, và cách bù khi dữ liệu đến sau thời hạn.

Nếu worker xử lý được cặp L–R rồi crash trước khi commit offset, sự kiện có thể được phát lại. Cần kết hợp **event ID, checkpoint, state và ghi output idempotent/transactional** để không nhân đôi bản ghi kết quả. Một `HashSet` ID trong RAM không bảo đảm exactly-once khi restart.

Nếu nguồn nhanh hơn tốc độ join hoặc R đang ngừng cập nhật, backlog có thể tăng. Dùng **backpressure**, giới hạn buffer, bền vững hóa dữ liệu chờ, timeout/điều tiết tải và mở rộng worker phù hợp. Không tự xóa những bản ghi đang chờ rồi báo chúng là `LEFT_ONLY` cuối cùng khi hệ thống thực chất chưa có khả năng xác định.

### 9.4. Phân tán: đưa các khóa liên quan đến đúng nơi

Trong join phân tán, để các cặp cùng `(tenantId,customerId)` có thể gặp nhau, engine thường:

1. **Broadcast** một phía nhỏ (thường là dimension) tới các worker; hoặc
2. **Shuffle/repartition** cả hai phía theo **cùng khóa join**; hoặc
3. **Sort-merge join** trên các partition đã tổ chức tương thích.

Nếu L chia theo hash `eventId` nhưng R chia theo hash `customerId`, một worker không thể chỉ nhìn dữ liệu cục bộ mà kết luận khách không tồn tại. **Không khớp cục bộ không đồng nghĩa không khớp toàn cục**; phải thực hiện đầy đủ bước phân phối/đồng bộ trước khi phân loại.

Full outer join phân tán còn cần xác định bản ghi R nào đã ghép ở **bất kỳ worker nào**, rồi mới phát `RIGHT_ONLY`; phát `RIGHT_ONLY` trên từng shard mà không điều phối có thể tạo dư bản ghi hoặc bỏ sót. Khi dữ liệu lệch khóa (*skew*), một khách có quá nhiều giao dịch có thể gây nút nghẽn. Có thể dùng phân vùng phụ, broadcast, hoặc kỹ thuật phân phối được engine hỗ trợ nhưng vẫn phải bảo toàn bội số và khả năng đối soát.

## 10. Kiểm thử join và phát hiện kết quả sai

Một bộ kiểm thử tốt không chỉ xác nhận có hàng kết quả: nó phải có trường hợp **khớp, không khớp từng phía, khóa trùng, khóa thiếu, phiên bản tham chiếu và lỗi**.

| Trường hợp | Kỳ vọng |
| --- | --- |
| Một L khớp đúng một R | Một hàng INNER/LEFT/FULL mang đủ hai phía |
| Một L không có R | Không có trong INNER; có `LEFT_ONLY` ở LEFT và FULL |
| Một R không có L | Chỉ có `RIGHT_ONLY` trong FULL |
| Hai L có cùng khóa, một R | Hai cặp khớp, không chỉ một |
| Một L, hai R cùng khóa | Hai cặp theo bag semantics; phát hiện vi phạm nếu dimension yêu cầu duy nhất |
| Hai tenant có cùng `customerId` | Không ghép xuyên tenant |
| Khóa `NULL` hoặc rỗng | Theo hợp đồng: cách ly hoặc không ghép; không tự ghép hai khóa thiếu |
| Một hàng R khớp nhưng `segment=NULL` | Có cặp khóa khớp; kiểm tra thiếu thuộc tính riêng |
| `WHERE` lọc cột R sau LEFT JOIN | Kiểm tra liệu làm mất L không khớp ngoài ý muốn |
| Temporal join có hai khoảng hiệu lực chồng nhau | Phát hiện nhiều phiên bản khớp cùng event time |
| Sự kiện L đến trước R trong streaming | Chờ đúng chính sách, không kết luận thiếu tham chiếu quá sớm |
| Worker crash và phát lại event | Không nhân đôi cặp hoặc tổng cuối |
| Sự kiện bị trùng ở nguồn hoặc join nhiều–nhiều | Kiểm chứng số cặp và giá trị đầu ra đúng hợp đồng |

Đối với batch, nên có **golden dataset** nhỏ như bảng L/R đầu bài, tính tay số cặp và số tiền rồi so với Java/SQL. Với streaming, kiểm tra ở các checkpoint/offset và cửa sổ xác định, kể cả sự kiện đến muộn và kết quả cần sửa. Với phân tán, kiểm thử các khóa nằm ở worker khác nhau và trường hợp retry.

## 11. Bài tập thực hành

**Bài 1 — Phân loại kết quả.** Dùng đúng hai bảng L và R ở mục 1: hãy liệt kê sự kiện nào không có khách, khách nào chưa từng có giao dịch, và số hàng của inner/left/full join. Giải thích vì sao số hàng khớp không bằng số khách đã khớp.

**Bài 2 — Cardinality.** Bổ sung vào bảng R một hàng `(T1,C1,VIP-ALT)`. Có bao nhiêu cặp INNER, bao nhiêu hàng LEFT và FULL? Tổng doanh thu INNER nếu cộng `amountVnd` theo mọi cặp là bao nhiêu, và đã bị nhân lên bởi khoản nào?

**Bài 3 — Chọn kiểu join.** (a) Báo cáo chỉ hiển thị giao dịch đã làm giàu thành công; (b) bảng đối soát phải giữ toàn bộ giao dịch và đánh dấu thiếu khách; (c) kiểm kê cả giao dịch chưa có khách lẫn khách chưa có giao dịch. Hãy chọn inner, left hoặc full cho từng mục tiêu, và nêu thêm một kiểm tra chất lượng không thể thay thế bằng kiểu join.

**Bài 4 — SQL và `NULL`.** Vì sao `WHERE c.segment='VIP'` sau LEFT JOIN có thể làm mất bản ghi L không tìm thấy khách? Nếu `p.customer_id=NULL` và `c.customer_id=NULL`, điều kiện chuẩn `p.customer_id = c.customer_id` trong SQL có cho một cặp khớp không? So sánh với việc dùng đối tượng khóa trong `HashMap` Java.

**Bài 5 — Temporal join.** Khách `T1/C1` có phân khúc `NEW` trước ngày 20/11 và `VIP` sau đó. Một giao dịch xảy ra 15/11 và một giao dịch 25/11. Khi nào cả hai vào `VIP`, khi nào chúng vào hai phân khúc khác nhau? Điều kiện nào ngăn một giao dịch khớp hai phiên bản?

**Bài 6 — Streaming đến muộn.** Sự kiện thanh toán E1 đến lúc 10:03, khách tương ứng đến lúc 10:08, hệ thống phát kết quả `LEFT_ONLY` lúc 10:05. Hãy xác định rủi ro nếu dashboard cộng `LEFT_ONLY` và `MATCHED` như hai giao dịch; thiết kế một cách điều chỉnh với khóa ổn định, watermark và cập nhật kết quả.

**Gợi ý đối chiếu:** Bài 1 có `L3` trái không khớp, `R3/R5` phải không khớp, số hàng `INNER=4, LEFT=5, FULL=7`; ba hàng R khác nhau được dùng trong bốn cặp. Bài 2 có `INNER=6, LEFT=7, FULL=9` vì hai giao dịch `T1/C1` mỗi giao dịch ghép thêm một lần; doanh thu theo cặp `250.000 + 120.000 = 370.000 VND`, cao hơn doanh thu gốc của các giao dịch khớp. Bài 3 lần lượt inner, left, full; vẫn phải kiểm tra bội số và tỷ lệ không khớp. Bài 4 `WHERE` loại hàng có `c.segment=NULL`; so sánh SQL `NULL = NULL` không trả `TRUE`. Bài 5 snapshot hiện tại có thể cho cả hai `VIP`, temporal join tại event time sẽ chọn `NEW` rồi `VIP`; khoảng hiệu lực không chồng nhau. Bài 6 cần thu hồi/upsert kết quả tạm và không tính E1 hai lần.

### Ghi nhớ

- **Inner join** chỉ giữ những **cặp khớp**; **left join** giữ thêm **bản ghi trái không khớp**; **full outer join** giữ cả **bản ghi phải không khớp**.
- **Không khớp chưa chắc là lỗi**. Giao dịch thiếu khách cần xét hợp đồng và mức đầy đủ của dimension; khách không có giao dịch có thể hoàn toàn bình thường.
- **Bội số là yếu tố quyết định:** một khóa có `m` hàng ở L và `n` hàng ở R tạo `m×n` cặp. Phải xác định tính duy nhất và phiên bản tham chiếu trước khi tính tổng.
- **Đối soát hai phía và đối soát giá trị là hai bài kiểm tra khác nhau:** số cặp ghép không phải số hàng R đã khớp; chỉ có thể bảo toàn tổng tiền trực tiếp theo left join khi mỗi giao dịch không bị nhân bản.
- Trong batch, streaming và phân tán, phải kiểm soát **snapshot, event time, temporal join, trạng thái, watermark, checkpoint, backpressure, retry và idempotency**. Một phép join chạy xong không tự chứng minh kết quả đầy đủ hoặc chính xác.
