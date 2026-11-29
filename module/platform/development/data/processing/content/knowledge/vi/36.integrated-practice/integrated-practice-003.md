# Khử trùng lặp theo khóa nghiệp vụ và phiên bản

## 1. Bài toán thực hành tổng hợp

Một hệ thống bán hàng phát các bản cập nhật đơn hàng vào pipeline dữ liệu. Mỗi bản cập nhật chứa **khóa nghiệp vụ** của đơn hàng, **số phiên bản** và trạng thái tại phiên bản đó. Producer có thể gửi lại bản ghi sau lỗi mạng; message broker có thể giao lại khi consumer restart; một số phân vùng hoặc lô dữ liệu có thể đến không đúng thứ tự. Báo cáo phải phản ánh **phiên bản mới nhất của mỗi đơn hàng**, không đếm mỗi lần cập nhật như một đơn hàng mới.

Bài thực hành thuộc chương **Thực hành tổng hợp** của module **DATA_PROCESSING**. Người học kết hợp chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; đồng thời xem xét batch, streaming, xử lý phân tán, trạng thái, cửa sổ thời gian, backpressure, lỗi và kiểm chứng kết quả. Mục tiêu là hoàn thành một pipeline nhỏ nhưng có thể mở rộng các nguyên tắc sang thực tế.

Sau bài này, người học cần:

- Phân biệt **trùng bản phát lại**, **bản cập nhật mới**, **bản cũ đến muộn** và **xung đột cùng khóa + phiên bản**.
- Chọn đúng **khóa nghiệp vụ** và quy tắc so sánh phiên bản, tránh chọn nhầm theo thứ tự đến.
- Cài đặt pipeline Java 17 để giữ phiên bản mới nhất, tính tổng hợp và phát hiện đầu vào mâu thuẫn.
- Viết kiểm thử cho replay, hoán vị thứ tự, nhiều tenant, cập nhật trạng thái, xóa/hủy và xung đột.
- Giải thích cách chuyển thuật toán batch trong bộ nhớ sang streaming/distributed với state, transaction, idempotent sink và theo dõi vận hành.

## 2. Hợp đồng dữ liệu và ngữ nghĩa khử trùng lặp

Giả sử một đơn hàng được định danh duy nhất bởi cặp:

~~~text
businessKey = (tenantId, orderId)
revisionKey = (tenantId, orderId, version)
~~~

Dữ liệu cho mỗi phiên bản có các trường:

| Trường | Kiểu | Ý nghĩa và điều kiện |
| --- | --- | --- |
| `tenantId` | Chuỗi | Mã tenant đã được chuẩn hóa; không rỗng |
| `orderId` | Chuỗi | Mã đơn hàng duy nhất **trong một tenant**; không rỗng |
| `version` | Số nguyên dương | Phiên bản tăng đơn điệu theo từng `businessKey` từ nguồn có thẩm quyền |
| `status` | Enum | `PENDING`, `PAID` hoặc `CANCELLED` |
| `amountVnd` | `long` | Số tiền VND không âm; dùng số nguyên để tránh sai số dấu phẩy động |

Trong bài, `version` là thứ tự phiên bản **do hệ thống nguồn cấp**, không phải timestamp nhận tại consumer. Quy tắc bắt buộc của nguồn là: một `revisionKey` đại diện cho **một payload nghiệp vụ bất biến**. Nếu cùng `revisionKey` mang hai payload khác nhau, pipeline phải phát hiện xung đột, thay vì ngầm chọn bản đến sau.

Cần phân biệt ba cấp định danh:

1. **Khóa nghiệp vụ** `(tenantId, orderId)` xác định thực thể cần giữ trạng thái cuối cùng.
2. **Khóa phiên bản** `(tenantId, orderId, version)` xác định một revision của thực thể đó.
3. **Message ID/attempt ID** của broker nếu có chỉ phục vụ vận chuyển; bản phát lại có thể có message ID khác nhưng vẫn là cùng revision.

Không dùng mỗi `orderId` làm khóa nếu nhiều tenant có thể trùng ID. Cũng không dùng `status`, `amountVnd` hoặc thời gian nhận làm khóa: hai đơn hàng độc lập có thể có cùng số tiền, còn thời gian nhận thay đổi khi replay.

### Bảng quyết định cho một bản ghi đến

| Bản ghi mới so với trạng thái đã biết của cùng khóa nghiệp vụ | Xử lý đề xuất | Tác động đến bản chụp hiện tại |
| --- | --- | --- |
| Chưa có khóa nghiệp vụ này | Chấp nhận revision | Thêm thực thể mới |
| `version` lớn hơn phiên bản đã giữ | Chấp nhận revision, thay trạng thái mới nhất | Cập nhật thực thể, tính lại đóng góp tổng hợp |
| `version` bằng, payload giống hệt | Bản phát lại; bỏ qua thay đổi nghiệp vụ | Không đổi |
| `version` bằng, payload khác | **Xung đột dữ liệu**; báo lỗi/cách ly | Không âm thầm ghi đè |
| `version` thấp hơn | Bản cũ đến muộn; không thay bản mới nhất | Không đổi |
| Revision mới có `status=CANCELLED` | Cập nhật trạng thái như phiên bản mới nhất | Loại đơn hàng khỏi chỉ tiêu `PAID` nếu trước đó đã tính |

Trong batch đầy đủ, có thể xác minh mọi revision riêng biệt trước khi chọn bản mới nhất. Trong streaming chỉ giữ trạng thái mới nhất, việc phát hiện xung đột **ở một phiên bản lịch sử đã bị bỏ khỏi bộ nhớ** cần có revision log hoặc kho fingerprint/retention bổ sung; không nên tuyên bố khả năng phát hiện đó nếu không lưu bằng chứng.

## 3. Dữ liệu mẫu và kết quả mong đợi

Xem lô đầu vào theo **thứ tự nhận**, cố ý có bản phát lại và bản cũ đến sau bản mới:

| Dòng | Tenant | Order | Version | Status | amountVnd | Vai trò |
| ---: | --- | --- | ---: | --- | ---: | --- |
| 1 | T1 | O-101 | 1 | PENDING | 120000 | Trạng thái ban đầu |
| 2 | T1 | O-101 | 2 | PAID | 120000 | Cập nhật mới |
| 3 | T1 | O-101 | 2 | PAID | 120000 | Phát lại dòng 2 |
| 4 | T1 | O-102 | 1 | PAID | 80000 | Trạng thái đã thanh toán |
| 5 | T1 | O-103 | 2 | PAID | 50000 | Phiên bản 2 đến trước |
| 6 | T1 | O-103 | 1 | PENDING | 50000 | Phiên bản cũ đến muộn |
| 7 | T1 | O-102 | 2 | CANCELLED | 80000 | Đơn bị hủy |
| 8 | T2 | O-101 | 1 | PAID | 30000 | Trùng orderId, khác tenant |
| 9 | T1 | O-104 | 1 | PAID | 60000 | Đơn hàng mới |

Từ chín dòng đầu vào, có **tám revision duy nhất** theo `revisionKey` và **năm khóa nghiệp vụ**. Sau khi chọn phiên bản lớn nhất theo từng khóa, trạng thái cuối cùng là:

| Business key | Version giữ lại | Status | Đóng góp vào doanh thu PAID |
| --- | ---: | --- | ---: |
| T1/O-101 | 2 | PAID | 120000 |
| T1/O-102 | 2 | CANCELLED | 0 |
| T1/O-103 | 2 | PAID | 50000 |
| T1/O-104 | 1 | PAID | 60000 |
| T2/O-101 | 1 | PAID | 30000 |

Kết quả **tính theo trạng thái mới nhất**, không cộng từng revision:

| Tenant | Số đơn PAID | Tổng tiền PAID (VND) |
| --- | ---: | ---: |
| T1 | 3 | 230000 |
| T2 | 1 | 30000 |
| **Tổng** | **4** | **260000** |

Nếu cộng mọi dòng có `status=PAID`, đơn O-101 bị tính hai lần do replay, còn O-102 phiên bản 1 vẫn bị tính dù đã hủy ở phiên bản 2. Đây là lỗi rất thường gặp khi pipeline dùng `filter(PAID)` trước khi quyết định phiên bản cuối cùng.

## 4. Thứ tự các bước trong pipeline

Một luồng xử lý phù hợp với yêu cầu bài:

~~~mermaid
flowchart TD
    A["Đọc bản cập nhật từ source"] --> B["Chuẩn hóa và kiểm tra hợp đồng"]
    B --> C{"Revision key đã xuất hiện?"}
    C -->|"Có, payload giống"| D["Bỏ bản replay"]
    C -->|"Có, payload khác"| E["Báo conflict / quarantine"]
    C -->|"Chưa"| F["Giữ revision duy nhất"]
    F --> G["Nhóm theo business key"]
    G --> H["Chọn version lớn nhất mỗi nhóm"]
    H --> I["Lọc trạng thái PAID"]
    I --> J["Tổng hợp theo tenant"]
    J --> K["Ghi snapshot/upsert vào sink"]
~~~

Thứ tự quan trọng:

- **Chuẩn hóa trước khi so khóa**: nếu quy ước nguồn coi `"O-101"` và `" O-101 "` là một mã, phải chuẩn hóa thống nhất trước khi dedup. Không tự ý gộp chữ hoa/thường nếu nghiệp vụ phân biệt chúng.
- **Phát hiện xung đột ở tầng revision**: cùng `tenantId + orderId + version`, khác payload là lỗi hợp đồng.
- **Chọn latest trước khi lọc trạng thái**: nếu lọc `PAID` trước, bản `CANCELLED` mới hơn bị bỏ, gây giữ doanh thu đã hủy.
- **Tổng hợp sau khi có một trạng thái cuối cùng mỗi khóa nghiệp vụ**: tránh cộng lại các phiên bản cũ và replay.
- **Ghi sink theo snapshot hoặc thao tác idempotent**: chạy lại cùng đầu vào phải cho kết quả bằng nhau.

Đối với một lô đầu vào cần tính nhất quán, chính sách minh họa trong bài là **báo lỗi toàn lô nếu có revision conflict**, trước khi ghi sink. Hệ thống vận hành có thể chọn cách ly theo khóa và tiếp tục xử lý các khóa không bị ảnh hưởng, nhưng phải định nghĩa rõ tính nhất quán và cách công bố kết quả một phần.

## 5. Cài đặt Java 17 bằng Collections và Stream API

Đoạn code dưới đây có thể đặt tại `src/main/java/example/OrderRevisionDedup.java`. Nó minh họa cách dựng snapshot từ **một tập bản ghi đầu vào đầy đủ trong bộ nhớ**.

~~~java
package example;

import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Collectors;

public final class OrderRevisionDedup {

    private OrderRevisionDedup() {}

    public enum Status { PENDING, PAID, CANCELLED }

    public record BusinessKey(String tenantId, String orderId) {}

    public record RevisionKey(BusinessKey businessKey, long version) {}

    public record OrderRevision(
            String tenantId,
            String orderId,
            long version,
            Status status,
            long amountVnd) {

        public OrderRevision {
            if (tenantId == null || tenantId.isBlank()
                    || orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("Business key is blank");
            }
            if (version <= 0) {
                throw new IllegalArgumentException("Version must be positive");
            }
            Objects.requireNonNull(status, "status");
            if (amountVnd < 0) {
                throw new IllegalArgumentException("Amount must be >= 0");
            }

            // Ví dụ chỉ chuẩn hóa khoảng trắng ở rìa mã định danh.
            tenantId = tenantId.strip();
            orderId = orderId.strip();
        }

        public BusinessKey businessKey() {
            return new BusinessKey(tenantId, orderId);
        }

        public RevisionKey revisionKey() {
            return new RevisionKey(businessKey(), version);
        }
    }

    public record Summary(long paidOrders, long totalPaidVnd) {
        public Summary plus(Summary another) {
            return new Summary(
                    Math.addExact(paidOrders, another.paidOrders),
                    Math.addExact(totalPaidVnd, another.totalPaidVnd));
        }
    }

    // 1. Một revision key chỉ được ánh xạ đến một payload.
    public static Map<RevisionKey, OrderRevision> uniqueRevisions(
            Collection<OrderRevision> input) {

        Objects.requireNonNull(input, "input");

        return input.stream()
                .map(row -> Objects.requireNonNull(row, "row"))
                .collect(Collectors.toMap(
                        OrderRevision::revisionKey,
                        Function.identity(),
                        (existing, incoming) -> {
                            if (!existing.equals(incoming)) {
                                throw new IllegalStateException(
                                        "Conflicting payload for "
                                        + existing.revisionKey());
                            }
                            return existing; // Replay y hệt: chỉ giữ một.
                        }));
    }

    // 2. Mỗi business key chỉ còn revision có version lớn nhất.
    public static Map<BusinessKey, OrderRevision> latestByBusinessKey(
            Collection<OrderRevision> input) {

        return uniqueRevisions(input).values().stream()
                .collect(Collectors.toMap(
                        OrderRevision::businessKey,
                        Function.identity(),
                        (left, right) ->
                                left.version() > right.version()
                                        ? left : right));
    }

    // 3. Chỉ những đơn PAID ở snapshot cuối được cộng doanh thu.
    public static Map<String, Summary> paidByTenant(
            Map<BusinessKey, OrderRevision> latest) {

        return latest.values().stream()
                .filter(row -> row.status() == Status.PAID)
                .collect(Collectors.toMap(
                        OrderRevision::tenantId,
                        row -> new Summary(1, row.amountVnd()),
                        Summary::plus));
    }

    public static List<OrderRevision> sampleInput() {
        return List.of(
                new OrderRevision("T1", "O-101", 1, Status.PENDING, 120000),
                new OrderRevision("T1", "O-101", 2, Status.PAID, 120000),
                new OrderRevision("T1", "O-101", 2, Status.PAID, 120000),
                new OrderRevision("T1", "O-102", 1, Status.PAID, 80000),
                new OrderRevision("T1", "O-103", 2, Status.PAID, 50000),
                new OrderRevision("T1", "O-103", 1, Status.PENDING, 50000),
                new OrderRevision("T1", "O-102", 2, Status.CANCELLED, 80000),
                new OrderRevision("T2", "O-101", 1, Status.PAID, 30000),
                new OrderRevision("T1", "O-104", 1, Status.PAID, 60000));
    }

    public static void main(String[] args) {
        List<OrderRevision> input = sampleInput();

        Map<RevisionKey, OrderRevision> unique = uniqueRevisions(input);
        Map<BusinessKey, OrderRevision> latest =
                latestByBusinessKey(input);
        Map<String, Summary> report = paidByTenant(latest);

        System.out.println("Input rows: " + input.size());
        System.out.println("Unique revisions: " + unique.size());
        System.out.println("Business keys: " + latest.size());
        System.out.println("Paid by tenant: " + report);
    }
}
~~~

Kết quả được kỳ vọng:

~~~text
Input rows: 9
Unique revisions: 8
Business keys: 5
Paid by tenant: {T1=Summary[paidOrders=3, totalPaidVnd=230000], T2=Summary[paidOrders=1, totalPaidVnd=30000]}
~~~

Thứ tự các phần tử trong `Map.toString()` **không được bảo đảm**, vì vậy dòng cuối có thể in tenant T2 trước T1. Khi kiểm thử, hãy so `Map` theo nội dung thay vì so nguyên chuỗi đã in.

Giải thích một số lựa chọn quan trọng:

- `record` cung cấp cách so sánh payload dựa trên các thành phần dữ liệu. Vì vậy hai revision có cùng khóa phiên bản nhưng khác `status` hoặc `amountVnd` bị phát hiện.
- `Collectors.toMap` với merge function cho phép hợp nhất các bản replay trùng hệt, đồng thời **ném lỗi** nếu cùng revision key chứa payload khác.
- Bước lấy latest chạy **sau** khi đã loại trùng và kiểm tra xung đột, nên cùng `businessKey` không thể có hai giá trị khác nhau tại cùng `version`. Hàm merge chọn `version` lớn hơn, bất kể thứ tự đầu vào.
- `Math.addExact` giúp báo lỗi nếu tổng số tiền vượt giới hạn `long`, thay vì âm thầm tràn số.
- Dữ liệu `PENDING` và `CANCELLED` được giữ trong snapshot nhưng không cộng vào chỉ tiêu `PAID`; cách này ngăn phiên bản thanh toán cũ bị tính sau khi hủy.
- Đây là mã batch chạy trong bộ nhớ; nó không giữ trạng thái qua restart và không trực tiếp chứng minh tính nguyên tử ở nhiều worker hay nơi lưu trữ.

### Thứ tự Stream API cần chú ý

Cách sai về mặt nghiệp vụ là:

~~~java
input.stream()
        .filter(row -> row.status() == Status.PAID)
        .collect(Collectors.groupingBy(
                OrderRevisionDedup.OrderRevision::tenantId,
                Collectors.summingLong(
                        OrderRevisionDedup.OrderRevision::amountVnd)));
~~~

Đoạn này cộng tiền của **tất cả revision PAID**, gồm cả bản replay và các phiên bản cũ đã bị hủy. `distinct()` chỉ loại được các object mà `equals()` coi là giống nhau; nó không chọn version lớn nhất và không tự giải quyết revision conflict.

Thứ tự hợp lý là **validate → dedup revision → chọn latest business key → filter PAID → aggregate → ghi kết quả**.

## 6. Kiểm thử các bất biến của thuật toán

Có thể đặt test JUnit 5 tại `src/test/java/example/OrderRevisionDedupTest.java` (project cần cấu hình JUnit Jupiter). Test nên dựa trên **bất biến nghiệp vụ**, thay vì kiểm tra máy in theo thứ tự nào.

~~~java
package example;

import static example.OrderRevisionDedup.latestByBusinessKey;
import static example.OrderRevisionDedup.paidByTenant;
import static example.OrderRevisionDedup.sampleInput;
import static example.OrderRevisionDedup.uniqueRevisions;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;

import example.OrderRevisionDedup.BusinessKey;
import example.OrderRevisionDedup.OrderRevision;
import example.OrderRevisionDedup.Status;
import example.OrderRevisionDedup.Summary;

class OrderRevisionDedupTest {

    @Test
    void keepsOnlyLatestRevisionAndCountsPaidOrdersOnce() {
        List<OrderRevision> input = sampleInput();
        Map<BusinessKey, OrderRevision> latest =
                latestByBusinessKey(input);

        assertEquals(9, input.size());
        assertEquals(8, uniqueRevisions(input).size());
        assertEquals(5, latest.size());
        assertEquals(2, latest.get(
                new BusinessKey("T1", "O-101")).version());

        assertEquals(Status.CANCELLED, latest.get(
                new BusinessKey("T1", "O-102")).status());

        assertEquals(Map.of(
                "T1", new Summary(3, 230000),
                "T2", new Summary(1, 30000)),
                paidByTenant(latest));
    }

    @Test
    void replayAndReorderingDoNotChangeSnapshot() {
        Map<BusinessKey, OrderRevision> expected =
                latestByBusinessKey(sampleInput());

        List<OrderRevision> replay = new ArrayList<>(sampleInput());
        Collections.reverse(replay);
        replay.addAll(sampleInput()); // Phát lại tất cả revision.

        Map<BusinessKey, OrderRevision> actual =
                latestByBusinessKey(replay);

        assertEquals(expected, actual);
        assertEquals(paidByTenant(expected), paidByTenant(actual));
    }

    @Test
    void olderRevisionDoesNotOverrideNewerRevision() {
        List<OrderRevision> input = List.of(
                new OrderRevision("T1", "O-200", 8, Status.PAID, 5000),
                new OrderRevision("T1", "O-200", 2, Status.PENDING, 5000));

        OrderRevision latest = latestByBusinessKey(input)
                .get(new BusinessKey("T1", "O-200"));

        assertEquals(8, latest.version());
        assertEquals(Status.PAID, latest.status());
    }

    @Test
    void detectsDifferentPayloadForSameBusinessKeyAndVersion() {
        List<OrderRevision> conflict = List.of(
                new OrderRevision("T1", "O-200", 3, Status.PAID, 5000),
                new OrderRevision("T1", "O-200", 3, Status.PAID, 9000));

        assertThrows(IllegalStateException.class,
                () -> latestByBusinessKey(conflict));
    }

    @Test
    void sameOrderIdInDifferentTenantsRemainsSeparate() {
        List<OrderRevision> input = List.of(
                new OrderRevision("T1", "SAME", 1, Status.PAID, 7000),
                new OrderRevision("T2", "SAME", 1, Status.PAID, 4000));

        assertEquals(2, latestByBusinessKey(input).size());
    }

    @Test
    void repeatedNewCancellationStillRemovesOldPaidRevision() {
        List<OrderRevision> input = List.of(
                new OrderRevision("T1", "O-300", 1, Status.PAID, 7000),
                new OrderRevision("T1", "O-300", 2, Status.CANCELLED, 7000),
                new OrderRevision("T1", "O-300", 2, Status.CANCELLED, 7000));

        assertEquals(Map.of(), paidByTenant(latestByBusinessKey(input)));
    }
}
~~~

Một bộ kiểm thử mở rộng nên sinh ngẫu nhiên tập revision hợp lệ, thêm các bản sao, xáo thứ tự và chia lô thành nhiều phần. Với **cùng tập revision không mâu thuẫn**, đầu ra phải giống nhau:

~~~text
latest(S) == latest(shuffle(S + copiesOf(S)))
aggregate(latest(S)) == aggregate(latest(shuffle(S + copiesOf(S))))
~~~

Nếu có revision conflict, thuật toán phải báo xung đột theo chính sách, **không chọn một payload ngẫu nhiên**. Trường hợp này khác với replay bình thường và nên có cảnh báo chất lượng dữ liệu riêng.

Các kiểm thử trên kiểm chứng ngữ nghĩa của hàm thuần trên batch, không thay thế integration test về concurrent upsert, checkpoint/offset, transaction, cửa sổ, lỗi ghi sink hoặc khôi phục sau crash.

## 7. Từ batch sang streaming: cần giữ trạng thái gì?

Trong batch, ta có thể đọc đầy đủ tập revision rồi chọn latest. Với streaming, pipeline phải cập nhật từng khi message đến:

~~~text
Nhận revision R của businessKey K
    |
    v
Xác thực + chuẩn hóa R
    |
    v
Đọc trạng thái latest[K] đang được commit
    |
    +-- Chưa có K --> thử commit R làm latest
    |
    +-- R.version > latest.version --> thử cập nhật latest bằng R
    |
    +-- R.version = latest.version:
    |       payload giống --> bỏ qua replay
    |       payload khác --> báo conflict
    |
    +-- R.version < latest.version --> không làm giảm latest
~~~

Mỗi lần cập nhật thành công cần gắn với một cơ chế **atomic** hoặc transaction: nếu worker nhận cùng khóa qua nhiều partition/instance, việc kiểm tra rồi ghi riêng rẽ có thể gây race. Nếu thứ tự nguồn không được bảo đảm theo khóa, vẫn phải dùng compare-and-set hoặc điều kiện `version` ở sink, không dựa vào “bản đến sau là mới nhất”.

### 7.1. State chỉ giữ latest khác với revision log

| Phương án lưu state | Lợi ích | Giới hạn |
| --- | --- | --- |
| Chỉ `latest[K] = (version, payload)` | Ít bộ nhớ, đủ để chặn revision thấp hơn và replay cùng version mới nhất | Không so được payload của revision cũ từng xử lý nhưng đã bỏ |
| Lưu `revisionKey → fingerprint/payload` theo thời hạn | Phát hiện xung đột nhiều revision trong khoảng giữ state | Tốn bộ nhớ và cần TTL/hợp đồng replay rõ ràng |
| Revision log bền vững + latest snapshot | Có thể kiểm toán, phát hiện conflict lịch sử và dựng lại snapshot | Tăng lưu trữ/chi phí truy vấn, cần nhất quán transaction |
| Snapshot định kỳ của input đã chuẩn hóa | Dễ tính lại output cuối cùng và so đối chiếu | Độ trễ batch, phải kiểm soát mốc dữ liệu/vùng dữ liệu đầy đủ |

Chọn cách lưu dựa trên yêu cầu: chỉ cần trạng thái mới nhất cho báo cáo, hay cần lịch sử thay đổi để kiểm toán và nhận diện sửa dữ liệu không hợp lệ.

### 7.2. TTL, watermark và dữ liệu đến muộn

Không thể tùy ý xóa trạng thái `latest[K]` sau 15 phút nếu producer có thể replay bản v1 của đơn hàng sau một ngày: khi state đã hết hạn, bản cũ có nguy cơ được hiểu thành một đơn hàng mới. Chỉ đặt TTL khi có **cam kết về độ muộn, khoảng replay/retention và vòng đời khóa nghiệp vụ**, hoặc có kho bền vững khác dùng để chặn revision cũ.

Watermark phục vụ tính hoàn tất theo **event time** của cửa sổ; nó **không tự làm cho phiên bản nghiệp vụ tăng đơn điệu**. Nếu báo cáo chỉ tính doanh thu theo ngày, cần định nghĩa rõ revision mới của đơn thuộc ngày cũ có được phép sửa lại cửa sổ đã đóng hay không. Khi cho phép correction, việc điều chỉnh tổng hợp phải dựa trên thay đổi trạng thái cũ → mới, không cộng toàn bộ giá trị lần nữa.

### 7.3. Backpressure và replay

Nếu sink chậm, hàng đợi tăng và consumer retry, có thể nhận trùng nhiều lần. Pipeline nên giới hạn concurrency, retry có backoff, ghi checkpoint/offset **sau ranh giới xử lý bền vững theo thiết kế**, và theo dõi lag + số bản trùng. Không coi việc “đọc được message” là “đã ghi thành công vào sink”.

Một tiến trình restart có thể phát lại message chưa ACK. Để đảm bảo kết quả cuối ổn định, nguồn state và thao tác cập nhật sink phải phối hợp theo transaction hoặc idempotent upsert; chỉ dùng `HashMap` trong JVM sẽ mất trạng thái khi restart.

## 8. Ghi sink an toàn với phiên bản

Với PostgreSQL, bảng snapshot có thể bảo vệ **mỗi khóa nghiệp vụ chỉ có một trạng thái**:

~~~sql
CREATE TABLE latest_orders (
    tenant_id  TEXT   NOT NULL,
    order_id   TEXT   NOT NULL,
    version    BIGINT NOT NULL CHECK (version > 0),
    status     TEXT   NOT NULL,
    amount_vnd BIGINT NOT NULL CHECK (amount_vnd >= 0),
    PRIMARY KEY (tenant_id, order_id)
);
~~~

Một thao tác upsert có điều kiện chỉ thay trạng thái khi phiên bản đến lớn hơn phiên bản hiện tại:

~~~sql
INSERT INTO latest_orders (
    tenant_id, order_id, version, status, amount_vnd
) VALUES (
    :tenant_id, :order_id, :version, :status, :amount_vnd
)
ON CONFLICT (tenant_id, order_id)
DO UPDATE SET
    version = EXCLUDED.version,
    status = EXCLUDED.status,
    amount_vnd = EXCLUDED.amount_vnd
WHERE latest_orders.version < EXCLUDED.version;
~~~

Dấu `:name` là **placeholder minh họa**; khi triển khai JDBC, dùng tham số của `PreparedStatement` (ví dụ `?`) hoặc cú pháp bind của framework, không ghép chuỗi từ input vào SQL.

Hành vi của upsert:

- Version mới hơn: cập nhật một lần, độc lập thứ tự nhận.
- Version cũ hơn: không ghi đè trạng thái mới.
- Cùng version: không ghi; giúp tránh cộng thêm khi retry.

**Giới hạn quan trọng:** câu SQL này **không phân biệt** replay payload giống với bản cùng version **khác payload**: cả hai đều không cập nhật. Muốn bảo đảm quy tắc conflict, cần kiểm tra so sánh với trạng thái đã lưu và/hoặc ghi một **revision log** có khóa duy nhất `(tenant_id, order_id, version)`, kiểm tra payload/fingerprint nhất quán trong transaction. Không dùng một câu `ON CONFLICT DO NOTHING` đơn độc rồi tuyên bố đã phát hiện sửa đổi bất hợp lệ.

### 8.1. Không cộng lại bảng tổng hợp khi upsert

Nếu sau mỗi message đều thực hiện:

~~~sql
UPDATE tenant_totals
SET total_paid_vnd = total_paid_vnd + :incoming_amount
WHERE tenant_id = :tenant_id;
~~~

thì replay cùng revision sẽ tăng tổng sai. Cũng không thể chỉ trừ/ cộng trên snapshot sau khi đã ghi đè vì có thể mất trạng thái cũ cần tính delta.

Hai hướng đúng hơn:

1. **Tính lại tổng hợp từ bảng `latest_orders`** khi xây dựng report, view/materialized view hoặc theo lô snapshot. Khi input ổn định, kết quả là hàm của trạng thái mới nhất.
2. **Cập nhật tăng dần bằng delta trong transaction**: khóa bản ghi latest, so revision và payload, xác định đóng góp cũ vào tổng (ví dụ PAID 80.000) và đóng góp mới (CANCELLED → 0), chỉ khi cập nhật latest thực sự thành công thì áp dụng delta `newContribution - oldContribution` đúng một lần.

Nếu vừa ghi DB vừa phát event sang broker, dùng transactional outbox và khóa idempotency phù hợp; riêng outbox không bảo đảm đích nhận ngoài transaction không chạy tác dụng phụ hai lần. Những quyết định này cần kiểm thử sau crash ở ranh giới commit/ACK, đặc biệt với streaming nhiều worker.

### 8.2. Tình huống chạy đồng thời

Hai worker có thể đồng thời nhận v7 và v8. Nếu cả hai đọc latest=v6 rồi lần lượt ghi không có điều kiện, v7 có thể ghi **sau** v8 và kéo phiên bản lùi. Với điều kiện `WHERE latest_orders.version < EXCLUDED.version`, DB quyết định cập nhật dựa trên trạng thái hiện tại khi lock/đụng hàng, nên không cho bản thấp hơn thay bản cao hơn. Cần kiểm tra thêm transaction isolation, constraint, retry sau deadlock/timeout và conflict detection để hoàn chỉnh hợp đồng.

## 9. Lỗi phổ biến và cách nhận biết

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `distinct()` rồi tính tổng tất cả bản ghi | Cộng các phiên bản khác nhau của cùng đơn | Chọn latest theo business key trước khi tổng hợp |
| Dedup chỉ theo `orderId` | Gộp nhầm đơn của hai tenant | Dùng khóa tổng hợp `(tenantId, orderId)` |
| Chọn bản có `receivedAt` mới nhất | Replay bản cũ có thể thắng bản mới | Dùng version có thứ tự ổn định theo hợp đồng nguồn |
| Lọc `PAID` trước khi chọn latest | Giữ doanh thu đơn đã bị hủy | Chọn latest, sau đó áp dụng điều kiện PAID |
| Cùng khóa + version khác payload thì “last write wins” | Kết quả thay đổi theo thứ tự đến, che lỗi nguồn | Reject/quarantine hoặc dùng hợp đồng resolution chính thức |
| Xóa state tùy ý theo TTL | Bản cũ đến muộn trở thành bản mới | Gắn TTL với replay horizon và snapshot bền vững |
| Ghi tổng bằng `total = total + amount` mỗi lần nhận | Tăng doanh thu do redelivery | Recompute hoặc transaction delta đúng một lần |
| Chỉ lưu `HashMap` trong process | Restart làm mất dedup state | Durable state/DB, checkpoint và idempotent sink |
| Dùng `double` cho tiền | Sai số khi tổng hợp | Dùng đơn vị nguyên nhỏ nhất hoặc `BigDecimal` |
| Chỉ test batch thứ tự thuận | Bỏ sót lỗi khi replay, out-of-order | Thử hoán vị, replay, conflict và concurrency |

Cũng cần xác định xem **version có phải tăng tuần tự** (v1, v2, v3) hay chỉ **tăng đơn điệu** (v1 → v4). Thuật toán chọn max chỉ cần tăng đơn điệu; nếu nghiệp vụ bắt buộc không thiếu phiên bản, cần thêm quy tắc kiểm tra khoảng trống. Nếu một order bị xóa rồi tạo lại cùng `orderId`, phải có quy tắc **generation/epoch** hoặc bảo đảm version tiếp tục tăng, nếu không khóa có thể tái sử dụng sai vòng đời.

## 10. Quan sát và đối soát khi vận hành

Bộ metric gợi ý:

- `source_rows_total`: tổng số dòng đã nhận, kể cả bản lặp.
- `unique_revisions_total`: số revision duy nhất được chấp nhận trong phạm vi đo.
- `replay_dropped_total`: số bản trùng hoàn toàn bị bỏ.
- `stale_revision_total`: số revision đến thấp hơn latest đang lưu.
- `revision_conflict_total`: số lần phát hiện cùng revision key nhưng payload khác.
- `latest_update_total`: số lần latest thực sự được thay bằng version cao hơn.
- `sink_upsert_error_total`, `checkpoint_age_seconds`, `consumer_lag`: lỗi ghi, độ trễ checkpoint và tồn đọng.

Tên metric chỉ là đề xuất. Phân biệt **số lần nhận** với **số thực thể nghiệp vụ duy nhất**; metric tăng sau replay không nhất thiết là lỗi, nhưng tổng tiền/kết quả đích tăng trùng là lỗi. Không gắn orderId, tenantId có cardinality lớn hoặc dữ liệu nhạy cảm làm label không kiểm soát; giữ correlation ID ở log đã bảo vệ quyền đọc.

Khi xuất kết quả theo tenant hoặc ngày, cần đối soát số business key trong latest, số PAID, tổng tiền, số CANCELLED và số conflict với nguồn theo cùng cut-off. Nếu kết quả không khớp, kiểm tra quy tắc chuẩn hóa key, version, các revision đến muộn, trạng thái sink và tính đầy đủ của batch/stream.

## 11. Mở rộng thành bài thực hành có đánh giá

### Yêu cầu triển khai

1. Tạo lớp `OrderRevision` và các khóa theo ví dụ; chặn khóa rỗng, version không hợp lệ, số tiền âm.
2. Nhập dữ liệu chín dòng đã nêu, dùng Stream API để tạo tập revision duy nhất; phát hiện conflict.
3. Chọn bản có version cao nhất cho từng `(tenantId, orderId)`, không phụ thuộc thứ tự input.
4. Tổng hợp số đơn PAID và tiền PAID theo tenant. Đối chiếu chính xác T1=3 đơn/230.000 VND, T2=1 đơn/30.000 VND.
5. Thêm một revision v3 cho O-101 hủy thanh toán, chứng minh tổng T1 giảm 120.000 VND sau khi tính lại latest; replay v3 không làm giảm lần thứ hai.
6. Thử `shuffle`, duplicate và conflict; chứng minh mỗi tình huống có hành vi theo hợp đồng.
7. Mô tả cách upsert có version guard ở DB, cách khôi phục state sau restart và cơ chế tránh cập nhật tổng hai lần khi retry.

### Tình huống mở rộng

**Bài A – hai nguồn có version không cùng thứ tự.** Một nguồn CDC dùng số sequence nội bộ, một nguồn API gửi `updatedAt`. Không thể so trực tiếp hai trường để quyết định ai mới hơn. Đề xuất một *nguồn có thẩm quyền* hoặc định nghĩa version/sequence chung, nêu cách xử lý khi hai bản cập nhật đến đồng thời.

**Bài B – sự kiện đến muộn sau cửa sổ.** Một đơn được thanh toán ngày D nhưng hủy ngày D+2. Chỉ tiêu theo ngày D phải giữ nguyên theo snapshot lúc chốt hay được phép điều chỉnh? Viết rõ hợp đồng nghiệp vụ trước khi chọn watermark, thời gian giữ state và cách công bố correction.

**Bài C – tối ưu batch lớn.** Với hàng triệu bản cập nhật, `Collectors.toMap` giữ nhiều dữ liệu trong RAM. Đề xuất partition theo business key, sort/merge ngoài bộ nhớ, database staging với unique revision key hoặc processing phân tán theo key. Nêu cách xử lý conflict, memory/backpressure và đối soát kết quả.

**Bài D – kiểm thử race.** Tạo hai writer đồng thời cập nhật cùng order với version 7 và 8; xác nhận DB cuối cùng luôn giữ version 8. Sau đó gửi cùng version 8 với payload khác: yêu cầu phát hiện conflict, không coi là replay bình thường.

### Tiêu chí hoàn thành

| Tiêu chí | Kết quả quan sát được |
| --- | --- |
| Đúng khóa | Hai tenant có cùng orderId vẫn là hai đơn |
| Đúng phiên bản | Mỗi business key giữ version cao nhất, kể cả khi input đảo thứ tự |
| Đúng replay | Bản trùng không làm tăng số đơn hoặc doanh thu |
| Đúng conflict | Cùng khóa + version, khác payload được báo lỗi/cách ly |
| Đúng hủy | Latest=CANCELLED không còn đóng góp vào số PAID |
| Đúng tổng hợp | Bộ dữ liệu mẫu cho 4 đơn PAID và tổng 260.000 VND |
| Đúng khôi phục | Có phương án state bền vững, idempotent sink và test retry |
| Đúng quan sát | Có metric/đối soát nhận diện trùng, stale, conflict và lỗi sink |

**Kết quả mong đợi:** Người học có thể triển khai và giải thích một pipeline khử trùng lặp dựa trên **khóa nghiệp vụ + phiên bản**, kiểm thử được tính bất biến trước replay và đảo thứ tự, và chỉ rõ các bảo đảm bổ sung cần có khi chuyển sang streaming hoặc xử lý phân tán.
