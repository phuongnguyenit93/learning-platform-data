# Định danh bản ghi, khóa nghiệp vụ và khóa nhóm

Trong pipeline dữ liệu, các thao tác tưởng như đơn giản như lọc, `join`, `groupingBy` và tính tổng có thể trả về kết quả sai nếu không xác định rõ **bản ghi nào là bản ghi nào, hai bản ghi có cùng thực thể nghiệp vụ hay không, và những bản ghi nào phải được gom chung**. Ba quyết định này liên quan nhưng không tương đương: **định danh bản ghi**, **khóa nghiệp vụ** và **khóa nhóm**.

Bài nằm trong chương **Mô hình dữ liệu** của module **DATA_PROCESSING**. Ta sẽ sử dụng Java Collections và Stream API để chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp; đồng thời xét tác động của khóa đối với batch, streaming và xử lý phân tán, bao gồm trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Cùng là “khóa”, nhưng ba câu hỏi khác nhau

| Khái niệm | Câu hỏi phải trả lời | Ví dụ trong hệ bán hàng | Phạm vi duy nhất |
| --- | --- | --- | --- |
| **Định danh bản ghi/sự kiện** (*record/event identity*) | *Đây có phải chính bản ghi/sự kiện đã thấy trước đó không?* | `eventId = E-101` định danh một sự kiện thay đổi trạng thái đơn | Theo hợp đồng nguồn phát sự kiện, có thể cần kèm `sourceId` hoặc `tenantId` |
| **Khóa nghiệp vụ** (*business key*) | *Bản ghi nói về thực thể nghiệp vụ nào?* | `(tenantId, orderId) = (T1, O-42)` định danh một đơn hàng | Duy nhất cho thực thể trong miền nghiệp vụ đã xác định |
| **Khóa nhóm** (*grouping key*) | *Những bản ghi nào thuộc cùng nhóm để tính toán?* | `(tenantId, businessDay, segment)` để tổng doanh thu theo ngày và phân khúc | Không cần duy nhất ở đầu vào; **phải lặp lại** để nhiều bản ghi có thể gom chung |

Một đơn hàng có thể phát ra nhiều sự kiện khác nhau, nên **nhiều `eventId` có thể cùng một khóa nghiệp vụ**. Hàng nghìn đơn hàng có thể thuộc cùng một ngày và phân khúc, nên **nhiều khóa nghiệp vụ có thể cùng một khóa nhóm**.

```mermaid
flowchart LR
    A["E-101: tạo đơn"] --> D["Đơn T1 / O-42"]
    B["E-102: thanh toán"] --> D
    C["E-103: cập nhật số tiền"] --> D
    D --> G["T1 / 2026-11-28 / VIP"]
    E["Đơn T1 / O-43"] --> G
    F["Đơn T2 / O-42"] --> H["T2 / 2026-11-28 / VIP"]
```

Sơ đồ minh họa quan hệ giữa các khóa, **không ngụ ý mọi sự kiện đều được cộng vào doanh thu**. Chỉ các bản ghi thỏa quy tắc nghiệp vụ và chính sách phiên bản mới được chọn để tổng hợp.

## 2. Định danh bản ghi: phân biệt bản ghi mới với lần nhận lại

**Định danh** là một giá trị hoặc tổ hợp giá trị dùng để tham chiếu đến đúng một đối tượng trong một **phạm vi rõ ràng**. Với dữ liệu sự kiện, cần phân biệt ít nhất ba lớp định danh:

| Loại | Chỉ điều gì? | Có dùng để chống trùng nghiệp vụ không? |
| --- | --- | --- |
| `eventId` / `recordId` | Một sự kiện hoặc bản ghi logic do nguồn tạo ra | Thường có, **nếu** nguồn cam kết ổn định khi gửi lại và duy nhất trong phạm vi xác định |
| `deliveryId` / `ingestionId` | Một lần gửi, một lần nhận hoặc một hàng log do tầng thu thập tạo | Thường **không**: cùng sự kiện phát lại có thể có `deliveryId` mới |
| `rowId` / surrogate key | Khóa nội bộ do nơi lưu trữ tự sinh cho một hàng | Hữu ích cho lưu trữ, nhưng không tự chứng minh hai lần nhập có cùng sự kiện nghiệp vụ |

Ví dụ broker gửi sự kiện `E-102` hai lần vì consumer bị lỗi trước khi xác nhận offset. Hai lần nhận có thể có thời điểm nhận khác nhau, nhưng **vẫn là một sự kiện logic** nếu `eventId` và nội dung không thay đổi. Đếm theo số lần nhận sẽ làm tăng doanh thu sai; đếm theo `eventId` hợp lệ giúp nhận diện bản sao.

Tuy nhiên, không thể chỉ viết `seenIds.add(id)` rồi kết luận mọi trùng ID đều an toàn. Nếu cùng `eventId` nhưng **payload khác nhau**, cần phát hiện xung đột và có chính sách xử lý: cách ly, cảnh báo, yêu cầu nguồn sửa hoặc chặn việc công bố kết quả. Cách “giữ bản ghi đầu tiên” chỉ hợp lệ khi hợp đồng tuyên bố như vậy và có cơ chế theo dõi bản ghi bị bác bỏ.

### 2.1. Phạm vi duy nhất phải được nêu ra

`eventId = 123` có thể duy nhất trên toàn tổ chức, duy nhất trong một topic hoặc chỉ duy nhất bên trong một tenant. Nếu hai nguồn độc lập đều phát `123`, dùng riêng `eventId` làm khóa sẽ vô tình gộp hai sự kiện khác nhau.

Một định danh toàn cục an toàn hơn có thể là `(sourceId, eventId)`. Với nguồn nhiều tenant, có thể là `(tenantId, sourceId, eventId)`. **Không tự thêm hoặc bỏ thành phần khóa**: chọn theo cam kết của nguồn, nếu không sẽ vừa có nguy cơ đếm trùng, vừa có nguy cơ loại nhầm dữ liệu hợp lệ.

Một offset của broker là **vị trí đọc** và thường chỉ duy nhất trong một partition cụ thể. `(topic, partition, offset)` định danh một vị trí log; nó không luôn tương đương một sự kiện nghiệp vụ khi dữ liệu được phát lại, sao chép sang topic khác hoặc tái tạo từ nguồn.

### 2.2. Định danh ổn định khi khôi phục

Một yêu cầu quan trọng của pipeline là **idempotency**: xử lý lại cùng một sự kiện theo hợp đồng không làm hiệu ứng cuối thay đổi ngoài dự kiến. Để đạt điều này, định danh phải ổn định qua retry, và trạng thái nhận diện đã xử lý phải được lưu với vòng đời phù hợp. Một `HashSet` trong RAM có thể minh họa khử trùng một lô, nhưng **mất hết trạng thái khi tiến trình khởi động lại**.

Trong xử lý liên tục, hệ thống thường cần thêm checkpoint/offset và cơ chế ghi sink idempotent hoặc transaction thích hợp. Lưu một `eventId` trong `Set` không tự bảo đảm kết quả *exactly-once* khi lỗi xảy ra giữa lúc cập nhật trạng thái, ghi bảng kết quả và commit offset.

## 3. Khóa nghiệp vụ: xác định thực thể mà bản ghi mô tả

**Khóa nghiệp vụ** biểu diễn danh tính của thực thể trong thế giới nghiệp vụ, ví dụ một đơn hàng, khách hàng, hợp đồng hoặc giao dịch thanh toán. Nó có thể là khóa đơn (`customerId`) hoặc **khóa ghép** (`tenantId`, `orderId`).

Trong hệ nhiều tenant, `O-42` ở tenant `T1` và `O-42` ở tenant `T2` **không phải cùng đơn**. Nếu dùng `orderId` đơn lẻ, mọi phép join, cập nhật trạng thái, khử trùng hoặc gom nhóm theo đơn có thể trộn dữ liệu của hai tenant.

### 3.1. Khóa nghiệp vụ khác mã định danh hàng lưu trữ

Giả sử bảng `orders` có cột tự tăng `row_id = 9187`, nhưng nghiệp vụ nói đến đơn `(T1, O-42)`. `row_id` thuận tiện cho tham chiếu nội bộ, index và quan hệ khóa ngoại. Tuy nhiên, một bản ghi được nhập lại có thể được cấp `row_id` mới dù nói về **cùng đơn hàng**. Nếu mục tiêu là cập nhật thay vì chèn trùng đơn, nơi ghi phải kiểm tra khóa nghiệp vụ hoặc một khóa duy nhất tương ứng.

Ngược lại, một khóa nghiệp vụ có thể cần thêm **phiên bản** để định danh trạng thái theo thời gian. Với đơn hàng được cập nhật, cấu trúc thường gặp là:

```text
BusinessKey = (tenantId, orderId)
VersionKey  = (tenantId, orderId, revision)
EventKey    = (sourceId, eventId)
```

`BusinessKey` xác định đơn; `VersionKey` xác định **một phiên bản** của đơn; `EventKey` xác định **một sự kiện** phát sinh. Ba khóa phục vụ ba nhiệm vụ khác nhau. Có thể có nhiều sự kiện cho cùng một đơn ở các revision khác nhau; việc chọn revision mới nhất không giống việc khử trùng sự kiện.

### 3.2. Cập nhật, thay thế và bản ghi lịch sử

Giả sử dữ liệu nhận được:

| Thứ tự nhận | `eventId` | Khóa nghiệp vụ | `revision` | Số tiền | Ý nghĩa |
| --- | --- | --- | ---: | ---: | --- |
| 1 | `E-1` | `(T1,O-42)` | 1 | 100.000 VND | Trạng thái thanh toán lần đầu |
| 2 | `E-2` | `(T1,O-42)` | 2 | 120.000 VND | Điều chỉnh số tiền của cùng đơn |
| 3 | `E-2` | `(T1,O-42)` | 2 | 120.000 VND | Gửi lại **cùng sự kiện** |
| 4 | `E-3` | `(T2,O-42)` | 1 | 40.000 VND | Đơn khác ở tenant khác |

Nếu hợp đồng tính **doanh thu theo trạng thái mới nhất của mỗi đơn**, kết quả từ `(T1,O-42)` là **120.000 VND**, không phải `100.000 + 120.000 = 220.000 VND`. Sự kiện `E-2` gửi lại cũng không được cộng thêm 120.000. Đơn `(T2,O-42)` vẫn được tính độc lập.

Đây là phép **chọn trạng thái hiện hành theo khóa nghiệp vụ và phiên bản**, không phải phép cộng tất cả các sự kiện nhận được. Nếu bài toán thực tế dùng mô hình *ledger* với các khoản điều chỉnh tăng/giảm, hợp đồng sẽ khác: mỗi dòng điều chỉnh có định danh và dấu tiền riêng, và tổng phải áp dụng đúng các khoản bút toán được phép. **Không tráo đổi hai mô hình** vì kết quả sẽ khác nhau dù cùng nhìn thấy một danh sách sự kiện.

### 3.3. Khi khóa nghiệp vụ thay đổi

Một số thuộc tính như số điện thoại, email, tên hiển thị hoặc phân khúc khách hàng **không ổn định** và thường không phù hợp làm khóa nghiệp vụ lâu dài. Nếu cần thay đổi khóa thực sự, phải định nghĩa ánh xạ từ khóa cũ sang khóa mới, cách chuyển tham chiếu, cách phát hiện trùng và liệu dữ liệu lịch sử có được gộp hay không.

Đối với dữ liệu nhiều phiên bản, cần xác định `revision` có tăng đơn điệu theo từng `BusinessKey`, có thể nhận sai thứ tự không và điều gì xảy ra khi **hai payload khác nhau có cùng `(BusinessKey, revision)`**. Nếu không có quy tắc phân xử có thể kiểm chứng, nên cách ly xung đột thay vì chọn tùy ý bản ghi đến trước hoặc có `eventTime` lớn hơn.

## 4. Khóa nhóm: mô tả chiều phân tích, không định danh thực thể

**Khóa nhóm** quyết định hai bản ghi có được đặt cùng nhóm trong `groupBy` hoặc `GROUP BY` không. Ví dụ báo cáo doanh thu theo ngày, tenant và phân khúc dùng:

```text
GroupKey = (tenantId, businessDay, customerSegment)
```

Nếu loại `tenantId` khỏi khóa nhóm, báo cáo sẽ trộn doanh thu giữa các tenant. Nếu loại `customerSegment`, số liệu trở thành tổng theo tenant và ngày. Nếu thay `businessDay` bằng `yearMonth`, số liệu trở thành tổng theo tháng. **Khóa nhóm là một phần của định nghĩa chỉ số**, không phải chi tiết triển khai không ảnh hưởng kết quả.

| Yêu cầu báo cáo | Khóa nhóm | Điều cần lưu ý |
| --- | --- | --- |
| Tổng doanh thu toàn hệ thống | Không có chiều nhóm; một tổng toàn cục | Cần xác định phạm vi tenant và thời gian |
| Doanh thu mỗi ngày | `businessDay` | Ngày tính theo múi giờ nào? |
| Doanh thu theo ngày và tenant | `(tenantId, businessDay)` | Có phân biệt tenant trong đầu vào không? |
| Doanh thu theo ngày, tenant, phân khúc | `(tenantId, businessDay, segment)` | Bảng phân khúc lấy tại thời điểm nào? |
| Đếm lượt thanh toán trong cửa sổ 5 phút | `(tenantId, windowStart)` | Window theo `eventTime` hay thời điểm nhận? |

### 4.1. Chuẩn hóa khóa nhóm trước khi gom

`"VIP"`, `"vip"` và `" VIP "` có thể cùng là một phân khúc trong nghiệp vụ nhưng Java coi là **ba chuỗi khác nhau** nếu dùng trực tiếp làm khóa. Tương tự, chuỗi ngày `"2026-11-28"` và thời điểm `"2026-11-27T17:00:00Z"` có thể cùng thuộc ngày Việt Nam sau khi chuyển múi giờ.

Hợp đồng phải xác định quy tắc chuẩn hóa. Chẳng hạn:

- Chuẩn hóa mã enum bằng `trim()` và `toUpperCase(Locale.ROOT)` nếu miền nghiệp vụ chấp nhận không phân biệt hoa/thường.
- Parse timestamp có offset thành `Instant`, rồi chuyển sang `LocalDate` ở `Asia/Ho_Chi_Minh` khi định nghĩa báo cáo theo ngày Việt Nam.
- Dùng khóa ghép có tên trường rõ ràng (`record GroupKey(...)`) thay vì ghép chuỗi bằng dấu `|`, vì thành phần khóa có thể chứa dấu phân cách hoặc giá trị rỗng.
- Định nghĩa rõ chính sách cho `null`, phân khúc chưa biết và giá trị mới; tránh gộp mọi dữ liệu lỗi vào nhóm `"Unknown"` rồi che mất lỗi đầu vào.

**Không chuẩn hóa định danh một cách tùy tiện.** Nếu hệ thống phát `customerId` phân biệt hoa/thường, `c-1` và `C-1` có thể là hai khách khác nhau. Quy tắc viết hoa enum không mặc nhiên được áp dụng cho mọi ID.

### 4.2. Khóa nhóm là kết quả của quá trình xử lý

Khóa nhóm có thể chưa có sẵn trong sự kiện nguồn. Ví dụ, để tính `(tenantId, businessDay, segment)`, pipeline cần:

1. Chuẩn hóa và kiểm tra `tenantId`, `customerId`, `eventTime`.
2. Chọn đúng **một trạng thái nghiệp vụ** cho mỗi đơn theo quy tắc phiên bản.
3. Lọc các đơn được phép tính doanh thu (`PAID`).
4. Join `(tenantId, customerId)` với bảng tham chiếu phân khúc ở phiên bản đã định.
5. Tạo `businessDay`, `segment` rồi mới `groupingBy` và `reducing`.

Đổi thứ tự sai có thể thay đổi kết quả. Ví dụ, **gom doanh thu trước khi khử trùng hoặc chọn trạng thái mới nhất** sẽ cộng thêm các lần gửi lại hoặc các phiên bản cũ.

## 5. Khóa join và khóa phân vùng liên quan thế nào?

Khi thiết kế pipeline, còn gặp **khóa join** và **khóa phân vùng** (*partition key*). Chúng không nhất thiết giống ba khóa ở trên.

| Loại khóa | Nhiệm vụ | Ví dụ |
| --- | --- | --- |
| Khóa join | Chỉ ra bản ghi từ hai nguồn nào có thể ghép nhau | `(tenantId, customerId)` của đơn và bảng khách |
| Khóa phân vùng | Xác định bản ghi đi đến partition/worker nào | Hash của `(tenantId, orderId)` để cập nhật trạng thái mỗi đơn |
| Khóa chống trùng | Chỉ ra một lần gửi có tương ứng sự kiện đã xử lý không | `(sourceId, eventId)` |
| Khóa nghiệp vụ | Xác định đối tượng được cập nhật | `(tenantId, orderId)` |
| Khóa nhóm | Xác định nhóm tính kết quả | `(tenantId, businessDay, segment)` |

### Bội số join có thể phá hỏng tổng hợp

Giả sử `orders` có một hàng của khách `C-1`, nhưng bảng `customers` lại có **hai hàng cùng `(tenantId, customerId)`** không được phân biệt phiên bản. Một join một–nhiều có thể nhân đôi đơn và doanh thu. Vì vậy, trước khi join cần xác định quan hệ mong đợi: **một–một**, **nhiều–một** hay **một–nhiều**, chính sách với bản ghi không tìm thấy và cách chọn snapshot của bảng tham chiếu.

Ở bài toán theo thời gian, phân khúc khách có thể thay đổi. Join với **phân khúc hiện tại** trả lời “phân loại doanh thu lịch sử theo nhóm hiện nay”, còn join với **phân khúc hiệu lực tại thời điểm giao dịch** trả lời “nhóm khách tại thời điểm phát sinh”. Đây là **hai chỉ số khác nhau**; cần ghi rõ trong hợp đồng và giữ phiên bản tham chiếu khi muốn tái tính được kết quả.

### Phân vùng để cập nhật state

Đối với streaming, nếu muốn theo dõi **trạng thái hiện hành của từng đơn**, chia partition theo `(tenantId, orderId)` giúp các sự kiện của một đơn đi đến cùng đơn vị xử lý. Sau khi đã chọn phiên bản, nếu muốn tổng hợp theo ngày và phân khúc, hệ thống có thể phải **phân phối lại** theo `GroupKey`.

```mermaid
flowchart LR
    A["Sự kiện đơn hàng"] --> B["Partition theo BusinessKey"]
    B --> C["Chống trùng; chọn revision mới nhất"]
    C --> D["Join phân khúc; tạo GroupKey"]
    D --> E["Partition theo GroupKey"]
    E --> F["Tổng hợp theo nhóm"]
    F --> G["Lưu/hiển thị kết quả"]
```

Nếu một khóa nhóm rất phổ biến, worker của khóa đó có thể bị **skew** và trở thành nút nghẽn. Có thể tính tổng cục bộ rồi hợp nhất theo khóa khi phép tổng cho phép, nhưng phải bảo đảm mỗi **đơn đủ điều kiện** chỉ đóng góp đúng số lần theo hợp đồng. Với nghiệp vụ cập nhật revision, còn cần xử lý việc **rút đóng góp cũ** và cộng đóng góp mới khi bản ghi thay đổi nhóm hoặc số tiền; không thể chỉ cộng sự kiện update vào tổng.

## 6. Ví dụ Java 17: từ sự kiện, qua khóa nghiệp vụ, đến khóa nhóm

Ta xây dựng báo cáo **doanh thu từ trạng thái mới nhất của mỗi đơn**, chia theo `(tenantId, ngày Việt Nam, phân khúc)`. Quy tắc minh họa:

- `eventId` duy nhất trong tập sự kiện đang xét; cùng ID và cùng nội dung chuẩn hóa là bản gửi lại; cùng ID khác nội dung bị cách ly, giữ phiên bản đã chấp nhận trước đó.
- `BusinessKey = (tenantId, orderId)`; `revision` là số dương tăng theo một đơn. Hai sự kiện khác ID nhưng có cùng khóa nghiệp vụ và cùng `revision` là **xung đột phiên bản**, cần cách ly **cả đơn** khỏi kết quả đến khi xử lý.
- `businessTime` là **thời điểm nghiệp vụ của đơn** được giữ ổn định giữa các revision của cùng đơn. Ngày báo cáo tính theo `Asia/Ho_Chi_Minh`.
- Chọn revision lớn nhất cho mỗi `BusinessKey`; chỉ trạng thái `PAID` mới đóng góp doanh thu. `CANCELLED` hợp lệ nhưng không góp tổng.
- Join khách qua `(tenantId, customerId)` theo **một snapshot phân khúc** cố định. Nếu không tìm thấy khách, cách ly đơn khỏi báo cáo, không tự gán phân khúc.
- Tiền là số VND nguyên không âm, dùng `BigDecimal`. Các ID giữ đúng chữ hoa/thường theo hợp đồng nguồn; chỉ `status` được chuẩn hóa hoa/thường.

Chương trình Java 17 độc lập dưới đây thể hiện cả ba loại khóa. Đây là batch hữu hạn minh họa cách xác định trạng thái; chưa có cơ chế nguồn streaming hoặc checkpoint thực tế.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class DataKeysDemo {
    record BusinessKey(String tenantId, String orderId) {}
    record CustomerKey(String tenantId, String customerId) {}
    record VersionKey(BusinessKey businessKey, int revision) {}

    record GroupKey(String tenantId, LocalDate businessDay, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byTenant = tenantId.compareTo(other.tenantId);
            if (byTenant != 0) return byTenant;
            int byDay = businessDay.compareTo(other.businessDay);
            return byDay != 0 ? byDay : segment.compareTo(other.segment);
        }
    }

    record RawEvent(String eventId, String tenantId, String orderId,
                    String customerId, String amountVnd, String status,
                    String businessTime, int revision) {}

    record OrderEvent(String eventId, BusinessKey businessKey,
                      String customerId, BigDecimal amountVnd,
                      String status, Instant businessTime, int revision) {}

    static final ZoneId ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("MISSING_FIELD");
        }
        return value.trim();
    }

    static OrderEvent normalize(RawEvent raw) {
        String eventId = required(raw.eventId());
        String tenant = required(raw.tenantId());
        String order = required(raw.orderId());
        String customer = required(raw.customerId());
        String amountText = required(raw.amountVnd());
        if (!amountText.matches("[0-9]+") || raw.revision() <= 0) {
            throw new IllegalArgumentException("INVALID_AMOUNT_OR_REVISION");
        }
        String status = required(raw.status()).toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new IllegalArgumentException("INVALID_STATUS");
        }
        Instant time = OffsetDateTime.parse(required(raw.businessTime()))
                .toInstant();
        return new OrderEvent(eventId, new BusinessKey(tenant, order),
                customer, new BigDecimal(amountText), status, time,
                raw.revision());
    }

    public static void main(String[] args) {
        // Snapshot bảng tham chiếu: tenant là một phần của khóa join.
        Map<CustomerKey, String> segments = Map.of(
            new CustomerKey("T1", "C1"), "VIP",
            new CustomerKey("T1", "C2"), "NEW",
            new CustomerKey("T2", "C1"), "VIP"
        );

        List<RawEvent> received = List.of(
            new RawEvent("E-1", "T1", "O-101", "C1", "100000", "paid",
                         "2026-11-28T09:00:00+07:00", 1),
            new RawEvent("E-2", "T1", "O-102", "C2", "250000", "PAID",
                         "2026-11-28T10:00:00+07:00", 1),
            new RawEvent("E-3", "T1", "O-101", "C1", "120000", "PAID",
                         "2026-11-28T09:00:00+07:00", 2), // sửa tiền
            new RawEvent("E-4", "T1", "O-103", "C2", "30000", "CANCELLED",
                         "2026-11-29T11:00:00+07:00", 1),
            new RawEvent("E-5", "T2", "O-101", "C1", "40000", "PAID",
                         "2026-11-28T08:00:00+07:00", 1), // khác tenant
            new RawEvent("E-2", "T1", "O-102", "C2", "250000", "PAID",
                         "2026-11-28T10:00:00+07:00", 1), // gửi lại
            new RawEvent("E-6", "T1", "O-102", "C2", "260000", "PAID",
                         "2026-11-28T10:00:00+07:00", 2), // sửa tiền
            new RawEvent("E-7", "T1", "O-104", "C9", "50000", "PAID",
                         "2026-11-28T11:00:00+07:00", 1), // thiếu khách
            new RawEvent("E-8", "T1", "O-105", "C1", "-500", "PAID",
                         "2026-11-28T12:00:00+07:00", 1), // tiền lỗi
            new RawEvent("E-3", "T1", "O-101", "C1", "999000", "PAID",
                         "2026-11-28T09:00:00+07:00", 2)  // trùng ID khác nội dung
        );

        // A. Định danh sự kiện: một logical event chỉ nhận một lần.
        Map<String, OrderEvent> byEventId = new LinkedHashMap<>();
        List<String> rejected = new ArrayList<>();
        int duplicateDeliveries = 0;
        for (RawEvent raw : received) {
            OrderEvent event;
            try {
                event = normalize(raw);
            } catch (RuntimeException ex) {
                rejected.add(raw.eventId() + ": INVALID_INPUT");
                continue;
            }
            OrderEvent previous = byEventId.putIfAbsent(event.eventId(), event);
            if (previous != null) {
                if (previous.equals(event)) {
                    duplicateDeliveries++;
                } else {
                    rejected.add(event.eventId() + ": CONFLICTING_EVENT_ID");
                }
            }
        }

        // B. Khóa nghiệp vụ + revision: chọn trạng thái hiện hành của mỗi đơn.
        Map<VersionKey, OrderEvent> byVersion = new HashMap<>();
        Set<BusinessKey> conflictingBusinesses = new HashSet<>();
        Map<BusinessKey, Instant> businessTimes = new HashMap<>();
        for (OrderEvent event : byEventId.values()) {
            BusinessKey key = event.businessKey();
            Instant earlierTime = businessTimes.putIfAbsent(key,
                    event.businessTime());
            if (earlierTime != null && !earlierTime.equals(event.businessTime())) {
                conflictingBusinesses.add(key); // ngày nghiệp vụ bất nhất
            }
            VersionKey versionKey = new VersionKey(key, event.revision());
            OrderEvent prior = byVersion.putIfAbsent(versionKey, event);
            if (prior != null && !prior.equals(event)) {
                conflictingBusinesses.add(key); // cùng revision, khác event
            }
        }

        Map<BusinessKey, OrderEvent> latestByBusiness = new HashMap<>();
        for (OrderEvent event : byVersion.values()) {
            BusinessKey key = event.businessKey();
            if (conflictingBusinesses.contains(key)) continue;
            latestByBusiness.merge(key, event,
                    (oldValue, newValue) -> oldValue.revision() >= newValue.revision()
                            ? oldValue : newValue);
        }

        // C. Join khóa khách và tạo khóa nhóm từ trạng thái đã chọn.
        List<OrderEvent> eligible = new ArrayList<>();
        int cancelled = 0;
        int missingCustomer = 0;
        for (OrderEvent event : latestByBusiness.values()) {
            if (!event.status().equals("PAID")) {
                cancelled++;
            } else if (!segments.containsKey(new CustomerKey(
                    event.businessKey().tenantId(), event.customerId()))) {
                missingCustomer++;
            } else {
                eligible.add(event);
            }
        }

        // D. Grouping key: nhiều đơn khác nhau được gom cùng một nhóm.
        Map<GroupKey, BigDecimal> totals = eligible.stream()
            .collect(Collectors.groupingBy(event -> {
                BusinessKey b = event.businessKey();
                String segment = segments.get(new CustomerKey(
                        b.tenantId(), event.customerId()));
                LocalDate day = event.businessTime().atZone(ZONE).toLocalDate();
                return new GroupKey(b.tenantId(), day, segment);
            }, TreeMap::new, Collectors.reducing(
                    BigDecimal.ZERO, OrderEvent::amountVnd, BigDecimal::add)));

        // Kiểm tra các bất biến của phạm vi batch đã chốt.
        if (received.size() != byEventId.size()
                + duplicateDeliveries + rejected.size()) {
            throw new IllegalStateException("SAI_CAN_DOI_SO_LAN_NHAN");
        }
        if (latestByBusiness.size() != eligible.size()
                + cancelled + missingCustomer) {
            throw new IllegalStateException("SAI_CAN_DOI_DON_HANG");
        }
        BigDecimal expected = eligible.stream().map(OrderEvent::amountVnd)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal actual = totals.values().stream()
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        if (expected.compareTo(actual) != 0) {
            throw new IllegalStateException("SAI_TONG_DOANH_THU");
        }

        totals.forEach((key, amount) -> System.out.printf(
                "%s | %s | %s | %s VND%n",
                key.tenantId(), key.businessDay(), key.segment(),
                amount.toPlainString()));
        System.out.printf("received=%d uniqueEvents=%d duplicates=%d rejected=%d%n",
                received.size(), byEventId.size(), duplicateDeliveries,
                rejected.size());
        System.out.printf("currentOrders=%d cancelled=%d missingCustomer=%d "
                + "groupedOrders=%d total=%s VND%n",
                latestByBusiness.size(), cancelled, missingCustomer,
                eligible.size(), actual.toPlainString());
    }
}
```

Kết quả dự kiến, đã sắp theo `GroupKey` nhờ `TreeMap`:

```text
T1 | 2026-11-28 | NEW | 260000 VND
T1 | 2026-11-28 | VIP | 120000 VND
T2 | 2026-11-28 | VIP | 40000 VND
received=10 uniqueEvents=7 duplicates=1 rejected=2
currentOrders=5 cancelled=1 missingCustomer=1 groupedOrders=3 total=420000 VND
```

**Đọc kết quả theo từng khóa:**

- `E-2` được gửi hai lần nhưng chỉ có một logical event được giữ. Một lượt nhận `E-3` có cùng ID nhưng số tiền khác bị cách ly; ví dụ chọn **giữ lần chấp nhận trước** theo hợp đồng minh họa.
- `(T1,O-101)` có revision 1 và 2; chỉ revision 2 góp **120.000 VND**. `(T1,O-102)` cũng chỉ góp **260.000 VND** từ revision 2. Đây là **thay thế trạng thái**, không cộng dồn các revision.
- `(T2,O-101)` là đơn riêng dù `orderId = O-101` giống ở `T1`, nên góp **40.000 VND** cho tenant `T2`.
- `O-103` bị loại khỏi chỉ số vì trạng thái `CANCELLED`; `O-104` chưa có khách tham chiếu nên tạm không vào báo cáo. Bản ghi số tiền âm bị từ chối trước khi chọn khóa nghiệp vụ.
- Bất biến số lần nhận: `10 = 7 sự kiện logic + 1 lượt gửi trùng + 2 lượt từ chối`. Bất biến số đơn đã chọn: `5 = 3 đơn được tính + 1 đơn hủy + 1 đơn thiếu tham chiếu`. Tổng các nhóm là `120000 + 260000 + 40000 = 420000 VND`.

Code trên dùng `Map`, `Set`, `record` và Stream API để minh họa. Nó giả định `eventId` duy nhất trong tập, snapshot bảng khách hàng cố định và số revision tăng có ý nghĩa nhất quán. Trong hệ thực tế, tập `byEventId` và `byVersion` không thể tăng vô hạn; cần state bền vững, hạn lưu, lưu bản ghi lỗi và chính sách phục hồi. Chương trình chưa xử lý mọi xung đột nghiệp vụ như thay đổi `customerId` giữa các revision của cùng đơn, hay thứ tự nghiệp vụ khi có hoàn tiền; phải bổ sung hợp đồng tương ứng trước khi dùng cho sản xuất.

## 7. Những bất biến khóa cần giữ xuyên suốt pipeline

Để kiểm chứng các thao tác chuẩn hóa, lọc, join và tổng hợp, nên viết các điều kiện kiểm tra được ngay từ thiết kế:

| Bất biến | Cách diễn đạt rõ ràng | Có thể hỏng khi nào? |
| --- | --- | --- |
| **Tính ổn định của định danh** | Cùng logical event được phát lại vẫn mang cùng `EventKey` | Source sinh ID mới mỗi lần retry |
| **Phạm vi duy nhất** | `EventKey` và `BusinessKey` có đủ tenant/source theo hợp đồng | Hai tenant dùng cùng mã đơn |
| **Một phiên bản trên một khóa** | Mỗi `(BusinessKey, revision)` chỉ có một trạng thái nghiệp vụ hợp lệ | Hai bản cập nhật xung đột cùng revision |
| **Một trạng thái hiện hành** | Sau lựa chọn revision, có tối đa một bản ghi hiện hành cho mỗi `BusinessKey` | Dùng `join` hoặc `groupBy` trước khi chọn bản mới |
| **Không nhân bản sau join** | Join nhiều–một theo snapshot tham chiếu duy nhất | Bảng dimension có khóa trùng |
| **Thuộc đúng nhóm** | Mỗi đơn đủ điều kiện thuộc chính xác một `GroupKey` khi dùng tumbling/daily grouping | Múi giờ sai; phân khúc chưa chuẩn hóa |
| **Bảo toàn tổng hợp** | Tổng các nhóm bằng tổng đóng góp từ các trạng thái được chọn | Retry cộng hai lần, revision cũ chưa được rút |
| **Idempotency đầu ra** | Ghi lại cùng một kết quả của cùng khóa không tạo bản ghi nhóm thứ hai | `INSERT` vô điều kiện mỗi lần chạy lại |

**Điều kiện về số lượng** cũng phải nêu phạm vi. Trong ví dụ, `received = uniqueEvents + duplicateDeliveries + rejectedDeliveries`. Sau khi chọn trạng thái: `currentOrders = groupedOrders + cancelledOrders + missingCustomerOrders` vì chưa có xung đột phiên bản ở tập ví dụ. Nếu có **đơn bị cách ly do xung đột phiên bản**, đơn đó phải được đếm trong một nhóm trạng thái riêng khi đối soát **toàn bộ khóa nghiệp vụ đã thấy**; không thể âm thầm loại khỏi mẫu số.

Với phép tổng hợp từ những bản ghi mỗi bản ghi đóng góp đúng một lần vào một nhóm, ta có:

\[
\sum_{g \in G}\mathrm{revenue}(g)
=\sum_{b \in B_{\mathrm{eligible}}}\mathrm{amount}(b)
\]

Trong đó `G` là tập khóa nhóm của kết quả và `B_eligible` là tập **khóa nghiệp vụ hiện hành, hợp lệ, đủ điều kiện**, mỗi khóa xuất hiện một lần. Nếu dùng **sliding window** chồng nhau, một sự kiện được phép thuộc nhiều cửa sổ, nên bất biến phải được điều chỉnh theo số cửa sổ mà sự kiện đóng góp.

## 8. Khi dữ liệu đến liên tục: khóa đi kèm thời gian và trạng thái

Trên tập hữu hạn, ta có thể thu thập toàn bộ rồi chọn bản mới nhất. Trong streaming, sự kiện của cùng đơn có thể đến **sai thứ tự**, bị gửi lại hoặc đến sau khi báo cáo đã phát kết quả. Hệ thống cần một quy tắc nhất quán cho khóa và phiên bản.

### 8.1. Phải tách thời điểm và phiên bản

Thông tin thời gian có các vai trò khác nhau:

- **Business/event time:** thời điểm nghiệp vụ, dùng để chia ngày hoặc cửa sổ tính chỉ số.
- **Ingestion time:** lúc hệ thống tiếp nhận, giúp đo độ trễ.
- **Processing time:** lúc worker xử lý, thay đổi theo tải và retry.
- **Revision/sequence:** thứ tự thay đổi trạng thái do nguồn xác nhận cho một `BusinessKey`.

Không thể mặc định `processingTime` lớn hơn thì trạng thái nghiệp vụ mới hơn. Một sự kiện revision 1 có thể đến **sau** revision 3 do retry. Khi hợp đồng có revision tăng đơn điệu, chọn bản có revision lớn hơn; nếu revision nhảy hoặc lặp với nội dung khác, xử lý theo chính sách xung đột và tính đầy đủ của nguồn.

### 8.2. Khóa nhóm có cửa sổ thời gian

Với phép tính doanh thu theo cửa sổ tumbling 5 phút, khóa nhóm có thể là:

```text
GroupKey = (tenantId, windowStart, segment)
windowStart = floor(eventTime / 5 phút) * 5 phút
window = [windowStart, windowStart + 5 phút)
```

Ký hiệu `[start, end)` nghĩa là bao gồm thời điểm đầu, không bao gồm thời điểm cuối. Sự kiện đúng 10:05 thuộc cửa sổ `[10:05,10:10)`, không thuộc `[10:00,10:05)`. Khi dùng **sliding window** chồng nhau, một sự kiện có thể thuộc nhiều khóa nhóm theo thiết kế; không được áp dụng giả định “đóng góp đúng một nhóm” của cửa sổ tumbling cho sliding window.

### 8.3. Watermark, dữ liệu đến muộn và thay đổi khóa nhóm

**Watermark** biểu thị tiến độ xử lý theo thời gian sự kiện, dựa trên giả định của engine và nguồn. Nó hỗ trợ xác định khi nào có thể phát một kết quả cửa sổ và dọn trạng thái; **không chứng minh tuyệt đối không còn sự kiện cũ**. Hợp đồng phải nói rõ độ trễ cho phép, cách ứng xử với dữ liệu đến muộn và liệu một nhóm có thể bị cập nhật sau khi hiển thị hay không.

Nếu revision mới thay đổi **số tiền**, engine phải trừ đóng góp cũ rồi cộng đóng góp mới (hoặc tái tính nhóm theo trạng thái hiện hành). Nếu revision mới thay đổi **khóa nhóm** — chẳng hạn sửa `businessDay` hoặc `segment` theo hợp đồng cho phép — phải **rút đóng góp ở nhóm cũ và thêm vào nhóm mới**. Chỉ dùng `Map.merge(newGroupKey, newAmount, BigDecimal::add)` sẽ nhân đôi doanh thu.

Đối với state dài hạn, cần quy định thời gian giữ `EventKey` để chống trùng, trạng thái hiện hành theo `BusinessKey`, tổng theo `GroupKey` và dữ liệu join. **TTL chống trùng ngắn hơn khả năng replay của nguồn** có thể cho phép bản cũ được tính lại; TTL quá dài hoặc không dọn trạng thái sẽ làm bộ nhớ/dung lượng tăng không giới hạn.

### 8.4. Điều tiết tải và phân tán không thay đổi ý nghĩa khóa

Khi nguồn gửi nhanh hơn năng lực xử lý, hệ thống cần backpressure, giới hạn hàng đợi, tăng năng lực tiêu thụ hoặc buffer bền vững phù hợp. Không nên bỏ sự kiện tài chính âm thầm chỉ vì partition bị chậm. Partition theo khóa nghiệp vụ giúp quản lý state mỗi đơn, còn partition theo khóa nhóm giúp tổng hợp; chuyển giữa hai bước có thể phát sinh shuffle và skew.

Nếu worker lỗi sau khi ghi tổng nhưng trước khi commit offset, cùng `eventId` có thể được phát lại. Để kết quả giữ đúng, phải phối hợp **định danh ổn định, state/checkpoint và cách ghi idempotent**. `HashSet` trong ví dụ chỉ minh họa logic, không cung cấp cơ chế exactly-once cho toàn hệ phân tán.

## 9. Kiểm thử khóa và kiểm chứng kết quả

Hãy tạo bộ dữ liệu nhỏ mà đáp án đã biết trước, rồi kiểm tra theo từng ranh giới:

| Trường hợp kiểm thử | Kết quả mong đợi |
| --- | --- |
| Cùng `eventId`, cùng payload, gửi hai lần | Một sự kiện logic; metric `duplicateDelivery` tăng một |
| Cùng `eventId`, payload khác nhau | Phát hiện xung đột theo chính sách; không âm thầm cộng cả hai |
| Cùng `orderId`, khác `tenantId` | Hai `BusinessKey` khác nhau |
| Cùng `BusinessKey`, revision 1 và 2 | Chọn đúng revision mới nhất cho chỉ số trạng thái hiện hành |
| Revision 2 đến trước revision 1 | Kết quả cuối vẫn chọn revision 2 |
| Cùng `(BusinessKey, revision)` nhưng nội dung khác | Cách ly khóa nghiệp vụ hoặc giải quyết theo quy tắc xác định |
| Cùng khách nhưng bảng tham chiếu có hai hàng | Phát hiện sai cardinality, tránh nhân đôi sau join |
| `segment = "vip"`, `" VIP "` | Chỉ gộp nếu hợp đồng cho phép chuẩn hóa chung |
| Event tại đúng 00:00 giờ Việt Nam | Thuộc ngày Việt Nam tương ứng, bất kể offset biểu diễn |
| Cập nhật làm thay đổi nhóm hoặc số tiền | Rút đóng góp cũ; nhóm mới và tổng toàn cục vẫn đúng |
| Retry ghi bảng tổng hợp | Không sinh thêm hàng cho cùng khóa kết quả |
| Dữ liệu đến muộn hoặc worker restart | Cập nhật/checkpoint/replay đúng chính sách, không mất hoặc nhân đôi doanh thu |

### Các phép đối soát nên triển khai

1. **Theo lượt nhận:** `received = uniqueAcceptedEvents + duplicates + rejectedDeliveries` khi các nhánh được định nghĩa loại trừ nhau và kiểm tra tại cùng mốc.
2. **Theo thực thể:** mỗi `BusinessKey` có tối đa một trạng thái hiện hành; mọi xung đột phiên bản phải có dấu vết cách ly.
3. **Theo phép join:** số trạng thái được phép tính trước và sau join không thay đổi nếu hợp đồng join là nhiều–một có đủ tham chiếu; bản ghi thiếu tham chiếu cần được đếm riêng.
4. **Theo phép tổng:** tổng các nhóm bằng tổng đóng góp của các trạng thái hiện hành đã chọn; so `BigDecimal` bằng `compareTo(...) == 0` nếu thang chữ số thập phân có thể khác nhau.
5. **Theo kết quả lưu:** một khóa đầu ra như `(tenantId, businessDay, segment, metricVersion)` chỉ có một giá trị hiện hành; chạy lại lô đã chốt không tạo bản ghi nhóm trùng.

Với streaming, mọi phép đối soát cần gắn cùng offset/checkpoint, cùng phiên bản bảng tham chiếu và trạng thái watermark; nếu không sẽ so sánh hai tập dữ liệu khác nhau rồi kết luận sai. Nên theo dõi thêm backlog, độ trễ, số khóa state, số xung đột ID, số join không tìm thấy, số bản cập nhật hồi tố và tỷ lệ nhóm được công bố tạm thời.

## 10. Bài tập tự thực hành

**Bài 1 — Phân loại khóa.** Hệ thống có `messageId`, `eventId`, `tenantId`, `orderId`, `customerId`, `warehouseId`, `businessDate`, `status`. Hãy chọn khóa chống trùng sự kiện, khóa nghiệp vụ của đơn, khóa join với khách và khóa nhóm để báo cáo số đơn theo ngày, tenant và kho. Nêu rõ phạm vi duy nhất và trường nào có thể thay đổi qua thời gian.

**Bài 2 — Tính kết quả khi cập nhật.** Với đơn `(T1,O-10)`, lần lượt nhận revision 1 (`PAID`, 100.000 VND), revision 2 (`PAID`, 130.000 VND), revision 2 gửi lại, và revision 3 (`CANCELLED`). Nếu hợp đồng tính doanh thu theo **trạng thái mới nhất**, tổng đóng góp của đơn sau mỗi bước là bao nhiêu? Vì sao không thể chỉ cộng từng sự kiện `PAID` vào một biến tổng?

**Bài 3 — Khóa nhóm theo thời gian.** Hai sự kiện có thời điểm `2026-11-28T23:59:30+07:00` và `2026-11-28T17:00:10Z`. Khi chuyển về giờ Việt Nam, chúng thuộc ngày nào và có vào cùng khóa nhóm theo ngày không? Câu trả lời thay đổi thế nào nếu nhóm theo cửa sổ 5 phút?

**Bài 4 — Join và phân tán.** Dữ liệu đơn chia partition theo `(tenantId, orderId)`, bảng khách có hai dòng cho `(T1,C1)` với phân khúc khác nhau. Hãy xác định vấn đề join, cách chọn phiên bản dimension và lý do có thể phải repartition theo `(tenantId, businessDay, segment)` trước khi tổng hợp.

**Gợi ý kiểm tra:** Bài 1 cần phân biệt định danh lần nhận và logical event; Bài 2 lần lượt có đóng góp `100.000`, `130.000`, `130.000`, `0` VND; Bài 3 sự kiện đầu thuộc ngày 28/11, sự kiện sau là `00:00:10` ngày 29/11 giờ Việt Nam nên khác ngày và khác cửa sổ; Bài 4 phải xử lý tính duy nhất/phiên bản của bảng khách để join không làm nhân đôi doanh thu.

### Ghi nhớ

- **Định danh bản ghi/sự kiện** trả lời “đây có phải cùng một sự kiện đã thấy?” và thường được dùng để chống nhận lại.
- **Khóa nghiệp vụ** trả lời “sự kiện này liên quan đến thực thể nào?” và giúp chọn trạng thái hoặc phiên bản đúng của thực thể đó.
- **Khóa nhóm** trả lời “những thực thể đủ điều kiện nào được cộng vào cùng chỉ số?”; nó thường được tạo ra sau chuẩn hóa, lọc, chọn phiên bản và join.
- **Khóa join**, **khóa phân vùng** và **khóa ghi kết quả** phải được chọn theo nhiệm vụ, với phạm vi duy nhất, phiên bản, múi giờ và chính sách `null` được ghi rõ.
- Khi chuyển từ Java Collections và Stream API sang batch lớn, streaming hoặc phân tán, ý nghĩa khóa vẫn giữ nguyên; cần thêm checkpoint, state, watermark, backpressure, xử lý replay và đối soát để chứng minh kết quả không bị nhân đôi, thiếu hoặc đưa sai nhóm.
