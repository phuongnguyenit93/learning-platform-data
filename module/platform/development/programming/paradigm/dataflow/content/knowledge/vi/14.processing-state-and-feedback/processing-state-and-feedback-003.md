# Tích lũy giá trị theo chuỗi bản ghi trong Dataflow

Nhiều pipeline không thể xử lý mỗi bản ghi như một phép biến đổi độc lập. Kết quả của bản ghi hiện tại còn phụ thuộc vào những bản ghi đã đến trước đó. Ví dụ, số dư tài khoản phụ thuộc vào các giao dịch trước, tổng doanh thu tăng theo từng đơn hàng, bộ đếm lỗi tích lũy qua các request, và số lượng tồn kho thay đổi theo chuỗi nhập/xuất. Khi đó, pipeline cần giữ **trạng thái tích lũy (accumulated state)** và cập nhật trạng thái sau mỗi bản ghi.

Bài thuộc chương **Trạng thái và phản hồi** của module **DATAFLOW_PROGRAMMING**. Ta sẽ phân tích fold/reduce, scan/running aggregate, thứ tự bản ghi, trạng thái theo khóa và cửa sổ thời gian, tính kết hợp của phép gộp, xử lý bản ghi trùng hoặc đến muộn, checkpoint và phục hồi. Các ví dụ dùng Java 17 và liên hệ với CompletableFuture, Reactive Streams, backpressure và xử lý phân tán.

## 1. Tích lũy trạng thái là gì?

Một phép xử lý không trạng thái chỉ cần bản ghi hiện tại:

\[
y_i = f(x_i)
\]

Ví dụ, đổi nhiệt độ Celsius sang Fahrenheit không cần biết các bản ghi trước.

Với xử lý có trạng thái, kết quả phụ thuộc cả trạng thái trước đó:

\[
s_i = g(s_{i-1}, x_i)
\]

Trong đó:
- \(x_i\) là bản ghi thứ i.
- \(s_{i-1}\) là trạng thái sau khi xử lý bản ghi trước.
- \(g\) là hàm cập nhật trạng thái.
- \(s_i\) là trạng thái mới.

Nếu cần phát trạng thái sau mỗi bản ghi, ta có:

\[
y_i = h(s_i, x_i)
\]

Ví dụ với số dư tài khoản:
- Trạng thái ban đầu: 10.000.000 đồng.
- Giao dịch thứ nhất: trừ 2.000.000 đồng.
- Giao dịch thứ hai: cộng 500.000 đồng.
- Giao dịch thứ ba: trừ 1.000.000 đồng.

Số dư sau mỗi giao dịch là 8.000.000, 8.500.000 và 7.500.000 đồng. Bản ghi thứ ba không thể được tính đúng nếu bỏ qua trạng thái sau hai bản ghi đầu.

~~~mermaid
flowchart LR
    X1["Giao dịch 1: -2.000.000"] --> A1["Cập nhật số dư"]
    S0["Số dư ban đầu: 10.000.000"] --> A1
    A1 --> S1["Số dư: 8.000.000"]
    X2["Giao dịch 2: +500.000"] --> A2["Cập nhật số dư"]
    S1 --> A2
    A2 --> S2["Số dư: 8.500.000"]
    X3["Giao dịch 3: -1.000.000"] --> A3["Cập nhật số dư"]
    S2 --> A3
    A3 --> S3["Số dư: 7.500.000"]
~~~

Đây là một vòng phản hồi trong dataflow: trạng thái đầu ra của bước trước trở thành một phần input cho bước tiếp theo.

## 2. Fold, reduce và scan khác nhau thế nào?

Ba khái niệm thường xuất hiện khi tích lũy dữ liệu:

- **Fold:** bắt đầu từ một trạng thái khởi tạo và lần lượt cập nhật nó bằng từng phần tử.
- **Reduce:** gộp một tập phần tử thành một kết quả tổng hợp. Trong nhiều API, reduce yêu cầu phép gộp có tính kết hợp để hỗ trợ xử lý song song.
- **Scan:** phát ra giá trị tích lũy sau mỗi phần tử, thay vì chỉ trả kết quả cuối cùng.

Ví dụ chuỗi đầu vào:

~~~text
[5, 3, 7, 2]
~~~

Với phép cộng:

| Bản ghi | Giá trị | Running total |
| ---: | ---: | ---: |
| 1 | 5 | 5 |
| 2 | 3 | 8 |
| 3 | 7 | 15 |
| 4 | 2 | 17 |

Kết quả reduce hoặc fold là 17. Kết quả scan là [5, 8, 15, 17].

### 2.1. Fold có trạng thái khởi tạo

Fold có dạng tổng quát:

\[
s_0 = initial
\]

\[
s_i = accumulator(s_{i-1}, x_i)
\]

Pseudocode:

~~~text
state = initialState

for each record in input order:
    state = update(state, record)
    emit(state)
~~~

Trạng thái ban đầu rất quan trọng. Nếu tổng bắt đầu từ 0 thì phép cộng có ý nghĩa khác với số dư tài khoản bắt đầu từ số dư đã lưu trong database. Nếu không có trạng thái khởi tạo hợp lệ, kết quả tích lũy có thể sai ngay từ bản ghi đầu tiên.

### 2.2. Reduce chỉ cần kết quả cuối

Nếu chỉ cần tổng cuối cùng, không cần phát mọi prefix:

~~~text
total = reduce(records, identity = 0, combine = addition)
emit(total)
~~~

Ví dụ tính tổng doanh thu ngày có thể chỉ cần một kết quả sau khi cửa sổ đóng. Trong khi dashboard hiển thị doanh thu tăng dần cần running aggregate sau mỗi đơn hàng.

### 2.3. Scan phát trạng thái từng bước

~~~text
state = 0

for record in records:
    state = state + record.amount
    emit(state)
~~~

Scan phù hợp với:
- Số dư sau mỗi giao dịch.
- Tổng request theo thời gian thực.
- Bộ đếm số lỗi.
- Tồn kho sau mỗi lệnh nhập/xuất.
- Tổng lũy kế trong dashboard.
- Trung bình động hoặc thống kê cập nhật liên tục.

## 3. Tích lũy phụ thuộc thứ tự bản ghi

Không phải phép tích lũy nào cũng có thể đổi thứ tự input.

Phép cộng số nguyên thông thường có tính giao hoán và kết hợp về mặt toán học, nhưng nhiều cập nhật trạng thái khác phụ thuộc thứ tự:

~~~text
balance = balance + amount
text = text + fragment
status = transition(status, event)
inventory = inventory + received - shipped
~~~

Với số dư, nếu không có quy tắc kiểm tra hạn mức hoặc từ chối giao dịch thì tổng cuối có thể giống nhau khi đổi thứ tự. Nhưng nếu mỗi giao dịch phải kiểm tra số dư không âm, thứ tự có thể làm thay đổi việc giao dịch được chấp nhận hay từ chối.

Ví dụ:
- Số dư đầu: 100.
- Giao dịch A: trừ 120.
- Giao dịch B: cộng 50.

Nếu A đến trước, A bị từ chối vì thiếu số dư, sau đó B được chấp nhận; số dư cuối là 150. Nếu B đến trước, số dư thành 150 rồi A được chấp nhận, số dư cuối là 30. Cùng tập giao dịch nhưng kết quả nghiệp vụ khác nhau.

Vì vậy, phải xác định thứ tự được bảo toàn theo:
- Một luồng toàn cục.
- Một partition.
- Một khóa nghiệp vụ như accountId hoặc productId.
- Một cửa sổ thời gian.
- Một version hoặc sequence do nguồn cấp.

### 3.1. Sequence number theo khóa

Trong hệ thống nhiều tài khoản, không cần một bộ đếm toàn cục nếu chỉ yêu cầu thứ tự riêng từng tài khoản.

Ví dụ:

| Account | Sequence | Amount |
| --- | ---: | ---: |
| A | 1 | +100 |
| B | 1 | +500 |
| A | 2 | -30 |
| B | 2 | -100 |
| A | 3 | +20 |

Các giao dịch A phải được áp dụng theo 1, 2, 3; các giao dịch B theo 1, 2. Hai tài khoản có thể được xử lý song song vì trạng thái của chúng độc lập.

### 3.2. Bản ghi đến sai thứ tự

Nếu A/sequence 3 đến trước sequence 2, có vài cách:
- Buffer sequence 3 cho tới khi sequence 2 tới.
- Yêu cầu nguồn phát lại phần bị thiếu.
- Từ chối partition hoặc key cho tới khi khôi phục được thứ tự.
- Áp dụng event-time/watermark nếu thứ tự được xác định theo thời gian sự kiện.
- Chấp nhận cập nhật muộn và phát correction nếu nghiệp vụ hỗ trợ.

Không nên cập nhật trạng thái ngay bằng sequence 3 rồi sau đó áp dụng sequence 2 như thể chúng đến đúng thứ tự, trừ khi hàm cập nhật có semantics cho phép xử lý out-of-order.

## 4. Các loại trạng thái tích lũy

Phạm vi của trạng thái quyết định nơi lưu, cách chia partition và thời gian giữ dữ liệu.

| Phạm vi | Ví dụ | Vòng đời |
| --- | --- | --- |
| Toàn pipeline | Tổng số record đã xử lý | Từ lúc pipeline khởi động tới khi kết thúc |
| Theo key | Số dư từng tài khoản, tồn kho từng SKU | Theo vòng đời của key hoặc TTL |
| Theo partition | Tổng số record trong mỗi partition | Theo vòng đời partition |
| Theo cửa sổ | Doanh thu từng phút/giờ/ngày | Đóng sau watermark và allowed lateness |
| Theo session | Số hành động trong một phiên người dùng | Kết thúc khi session gap vượt ngưỡng |
| Theo workflow | Số bước đã hoàn thành trong một yêu cầu | Khi workflow kết thúc |

Ví dụ một bản ghi giao dịch có thể cập nhật đồng thời:
- Tổng số giao dịch toàn hệ thống.
- Số dư theo accountId.
- Tổng giao dịch theo ngày.
- Tổng giao dịch theo loại tiền.

Một event có thể cập nhật nhiều state store, nhưng cần xác định tính nguyên tử nếu các cập nhật phải nhất quán với nhau.

## 5. Các phép tích lũy phổ biến

### 5.1. Sum và count

Đây là hai trạng thái cơ bản:

\[
sum_i = sum_{i-1} + x_i
\]

\[
count_i = count_{i-1} + 1
\]

Trung bình được tính từ tổng và số lượng:

\[
average = \frac{sum}{count}
\]

Không nên cộng trực tiếp các giá trị trung bình từng nhóm nếu nhóm có số phần tử khác nhau. Ví dụ trung bình của nhóm 2 phần tử và nhóm 100 phần tử phải được cân theo count.

### 5.2. Min và max

\[
min_i = \min(min_{i-1}, x_i)
\]

\[
max_i = \max(max_{i-1}, x_i)
\]

Các trạng thái này chỉ cần lưu một giá trị hiện tại. Chúng hữu ích cho nhiệt độ thấp/cao, giá thấp/cao hoặc độ trễ lớn nhất.

### 5.3. Weighted average

Trung bình có trọng số cần tích lũy cả tổng trọng số và tổng giá trị nhân trọng số:

\[
weightedAverage =
\frac{\sum_i x_i w_i}{\sum_i w_i}
\]

Không được lấy trung bình đơn giản của các weighted average từng batch nếu trọng số batch khác nhau.

### 5.4. Running variance

Nếu cần phương sai, không nên chỉ lưu tổng bình phương rồi trừ hai số rất lớn khi dữ liệu có độ lớn gần nhau; phép tính có thể mất độ chính xác do sai số dấu phẩy động.

Có thể dùng thuật toán online như Welford, giữ:
- count: số quan sát.
- mean: trung bình hiện tại.
- M2: tổng bình phương độ lệch so với mean.

Với giá trị mới \(x\):

\[
n' = n + 1
\]

\[
\delta = x - mean
\]

\[
mean' = mean + \frac{\delta}{n'}
\]

\[
\delta_2 = x - mean'
\]

\[
M2' = M2 + \delta \cdot \delta_2
\]

Phương sai mẫu sau n quan sát là \(M2/(n-1)\) khi \(n>1\). Đây là ví dụ về accumulator có nhiều trường trạng thái, không chỉ một scalar.

## 6. Tích lũy theo key: giữ state riêng cho từng thực thể

Trong thực tế, nhiều pipeline xử lý hàng triệu key độc lập. Một state store thường ánh xạ key sang accumulator:

~~~mermaid
flowchart LR
    I["Record stream"] --> P["Partition by key"]
    P --> A["Accumulator A"]
    P --> B["Accumulator B"]
    P --> C["Accumulator C"]
    A --> O["Updated state"]
    B --> O
    C --> O
~~~

Ví dụ:
- accountId → số dư, số giao dịch.
- productId → tồn kho, số lượt bán.
- customerId → tổng chi tiêu, số đơn.
- deviceId → số lần cảnh báo, giá trị sensor gần nhất.

### 6.1. Cập nhật state theo key

~~~text
onRecord(record):
    key = record.entityId
    state = stateStore.get(key, initialState)

    newState = update(state, record)

    stateStore.put(key, newState)
    emit(key, newState)
~~~

Nếu hai worker đồng thời cập nhật cùng một key, cần bảo đảm tuần tự hóa hoặc cập nhật nguyên tử. Nếu mỗi worker có một bản state riêng và không merge đúng, một trong các cập nhật có thể bị ghi đè.

Các chiến lược phổ biến:
- Partition theo key để một worker sở hữu state của key trong một thời điểm.
- Dùng lock hoặc compare-and-set khi state nằm trong shared store.
- Dùng transaction khi cập nhật state và checkpoint cùng nhau.
- Dùng phép merge kết hợp được nếu có thể chấp nhận cập nhật phân tán.

### 6.2. State cardinality và TTL

Nếu mỗi user/device tạo một key mới và không bao giờ xóa state, số entry tăng theo thời gian. Cần:
- TTL theo thời gian không hoạt động.
- Xóa state khi key hoàn tất vòng đời.
- Giới hạn số key hoặc dung lượng store.
- Spill state ra disk hoặc external store.
- Theo dõi số key, kích thước state và tốc độ tạo key.

TTL chỉ phù hợp nếu nghiệp vụ cho phép quên trạng thái sau một khoảng thời gian. Không được xóa số dư hoặc trạng thái giao dịch còn hiệu lực chỉ vì key không hoạt động lâu.

## 7. Tích lũy theo cửa sổ thời gian

Một số giá trị chỉ có ý nghĩa trong một khoảng thời gian, ví dụ số request mỗi phút hoặc doanh thu mỗi giờ. Khi đó accumulator gắn với cả key và window.

### 7.1. Tumbling window

Cửa sổ tumbling có độ dài cố định và không chồng lấn:

~~~mermaid
flowchart LR
    A["00:00-00:01"] --> B["00:01-00:02"]
    B --> C["00:02-00:03"]
    C --> D["00:03-00:04"]
~~~

Mỗi event thuộc đúng một cửa sổ dựa trên timestamp được chọn.

Ví dụ cửa sổ một phút:
- Event 10:00:10 → window 10:00–10:01.
- Event 10:00:50 → cùng window.
- Event 10:01:03 → window kế tiếp.

### 7.2. Sliding window

Cửa sổ trượt có thể chồng lấn. Một event có thể thuộc nhiều cửa sổ, ví dụ tổng request trong 5 phút gần nhất được cập nhật mỗi phút.

Điều này cần lưu nhiều bucket hoặc cấu trúc thời gian như ring buffer, deque và timestamp. Khi cửa sổ trượt, dữ liệu cũ được loại khỏi aggregate theo quy tắc đã định.

### 7.3. Session window

Session window nhóm event theo hoạt động của một key. Nếu không có event mới trong một khoảng gap, session có thể đóng. Event đến sau gap có thể mở session mới, tùy semantics.

### 7.4. Event time và processing time

- **Event time:** thời điểm sự kiện thực sự xảy ra theo timestamp trong record.
- **Processing time:** thời điểm hệ thống xử lý record.

Nếu event đến trễ, hai cách tính cửa sổ có thể cho kết quả khác nhau. Pipeline analytics thường dùng event time và watermark để quyết định khi nào cửa sổ đủ hoàn chỉnh để phát kết quả.

Watermark không có nghĩa mọi event cũ hơn chắc chắn đã tới; nó là tín hiệu tiến độ dựa trên giả định và chính sách của hệ thống. Event đến sau watermark có thể bị bỏ, đưa vào side output hoặc làm phát correction trong allowed lateness.

## 8. Ví dụ Java 17: running total theo chuỗi bản ghi

Ví dụ đầu tiên minh họa scan trên một chuỗi giá trị. Dùng số nguyên để tránh sai số dấu phẩy động khi cộng tiền.

~~~java
import java.util.List;

public class RunningTotal {
    public static void main(String[] args) {
        List<Long> amountsMinor = List.of(500L, 300L, -100L, 250L);

        long total = 0L;
        for (int i = 0; i < amountsMinor.size(); i++) {
            total = Math.addExact(total, amountsMinor.get(i));
            System.out.printf(
                "record=%d amount=%d runningTotal=%d%n",
                i + 1, amountsMinor.get(i), total
            );
        }
    }
}
~~~

Kết quả:

~~~text
record=1 amount=500 runningTotal=500
record=2 amount=300 runningTotal=800
record=3 amount=-100 runningTotal=700
record=4 amount=250 runningTotal=950
~~~

Math.addExact ném ArithmeticException nếu phép cộng tràn kiểu long. Điều này giúp phát hiện lỗi số học thay vì âm thầm quay vòng. Với số tiền, nên lưu đơn vị nhỏ nhất bằng integer (long cents/đồng) hoặc dùng BigDecimal với scale và rounding policy được xác định.

### 8.1. Reduce cuối cùng và scan từng bước

Cùng dữ liệu trên, tổng cuối là 950. Nếu chỉ cần kết quả cuối, có thể dùng:

~~~java
long total = amountsMinor.stream()
    .reduce(0L, Math::addExact);
~~~

Còn nếu cần trạng thái sau từng record, phải duyệt và phát từng prefix như ví dụ trước. Stream.reduce không phải API scan; không nên dùng side effect trong accumulator của parallel stream để cố phát running total.

## 9. Ví dụ Java 17: tích lũy số dư theo từng tài khoản

Ví dụ sau dùng sequence riêng cho mỗi tài khoản. Nó giả định:
- Sequence bắt đầu từ 1 và liên tục theo từng tài khoản.
- Input đã được sắp theo sequence của từng tài khoản.
- Mỗi sequence đại diện một giao dịch bất biến.
- Bản ghi cũ hoặc trùng được bỏ qua; sequence bị thiếu được báo lỗi để chờ replay/reorder.

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class AccountAccumulator {
    record Transaction(
        String accountId,
        long sequence,
        long amountMinor
    ) {}

    record AccountState(
        long lastSequence,
        long balanceMinor,
        long transactionCount
    ) {}

    static final class StateStore {
        private final Map<String, AccountState> states = new TreeMap<>();

        public synchronized AccountState apply(Transaction tx) {
            AccountState current = states.getOrDefault(
                tx.accountId(),
                new AccountState(0L, 0L, 0L)
            );

            // Chỉ hợp lệ nếu một sequence luôn đại diện cùng một event.
            if (tx.sequence() <= current.lastSequence()) {
                return current; // duplicate hoặc event cũ đã được xử lý
            }

            if (tx.sequence() != current.lastSequence() + 1) {
                throw new IllegalStateException(
                    "Sequence gap for " + tx.accountId()
                        + ": expected " + (current.lastSequence() + 1)
                        + " but got " + tx.sequence()
                );
            }

            long newBalance = Math.addExact(
                current.balanceMinor(), tx.amountMinor()
            );
            long newCount = Math.addExact(
                current.transactionCount(), 1L
            );

            AccountState updated = new AccountState(
                tx.sequence(), newBalance, newCount
            );
            states.put(tx.accountId(), updated);
            return updated;
        }

        public synchronized Map<String, AccountState> snapshot() {
            return Map.copyOf(states);
        }
    }

    public static void main(String[] args) {
        List<Transaction> transactions = List.of(
            new Transaction("A", 1, 10_000),
            new Transaction("B", 1, 5_000),
            new Transaction("A", 2, -2_500),
            new Transaction("B", 2, -1_000),
            new Transaction("A", 3, 4_000)
        );

        StateStore store = new StateStore();

        for (Transaction tx : transactions) {
            AccountState state = store.apply(tx);
            System.out.printf(
                "account=%s seq=%d balance=%d count=%d%n",
                tx.accountId(), state.lastSequence(),
                state.balanceMinor(), state.transactionCount()
            );
        }

        System.out.println("Final states: " + store.snapshot());
    }
}
~~~

Output cập nhật theo thứ tự nhận:

~~~text
account=A seq=1 balance=10000 count=1
account=B seq=1 balance=5000 count=1
account=A seq=2 balance=7500 count=2
account=B seq=2 balance=4000 count=2
account=A seq=3 balance=11500 count=3
~~~

### 9.1. Vì sao phải phát hiện sequence gap?

Nếu tài khoản A nhận sequence 3 khi state mới chỉ tới sequence 1, hệ thống chưa thể biết giao dịch 2 có bị mất hay chỉ đến chậm. Áp dụng 3 trước 2 có thể làm sai quy tắc hạn mức, số dư tối thiểu hoặc trạng thái nghiệp vụ.

Trong hệ thống thực, có thể:
- Giữ sequence 3 trong pending buffer.
- Yêu cầu replay sequence 2.
- Đưa key A vào trạng thái tạm dừng.
- Timeout rồi phát cảnh báo hoặc cách ly partition.

Ví dụ code dùng synchronized để minh họa cập nhật nguyên tử trong một JVM. Nó không thay thế transaction hoặc partition ownership trong cluster.

## 10. Tính kết hợp và khả năng tích lũy song song

Một phép gộp có tính kết hợp nếu:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Nếu có phần tử đơn vị \(e\):

\[
e \oplus a = a \oplus e = a
\]

Ví dụ phép cộng số nguyên không tràn, phép min/max và phép nối chuỗi có tính kết hợp. Nhưng phép trừ và phép chia không có tính kết hợp.

### 10.1. Map rồi combine

Nếu phép gộp kết hợp, dữ liệu có thể chia partition, tính partial aggregate rồi gộp:

~~~mermaid
flowchart TD
    I["Input records"] --> P{"Partition"}
    P --> A["Partial aggregate A"]
    P --> B["Partial aggregate B"]
    P --> C["Partial aggregate C"]
    A --> M["Combine"]
    B --> M
    C --> M
    M --> O["Final aggregate"]
~~~

Ví dụ tổng doanh thu:
- Worker A tính tổng partition A.
- Worker B tính tổng partition B.
- Worker C tính tổng partition C.
- Coordinator cộng ba tổng.

Điều này giúp tăng khả năng mở rộng, nhưng chỉ phù hợp khi phép combine giữ nguyên semantics.

### 10.2. Associative không đồng nghĩa commutative

Phép nối chuỗi có tính kết hợp:

\[
("a" + "b") + "c" = "a" + ("b" + "c")
\]

Nhưng không có tính giao hoán:

\[
"a" + "b" \ne "b" + "a"
\]

Do đó có thể chia batch rồi nối kết quả nếu vẫn giữ thứ tự các batch. Không thể tùy tiện gộp theo thứ tự hoàn thành nếu output phải giữ thứ tự input.

### 10.3. Floating-point không kết hợp chính xác

Số thực dấu phẩy động có sai số làm tròn. Ví dụ:

\[
(10^{16} + (-10^{16})) + 1 = 1
\]

nhưng:

\[
10^{16} + ((-10^{16}) + 1) \approx 0
\]

Vì vậy parallel reduction có thể cho kết quả hơi khác sequential reduction. Nếu yêu cầu kết quả tài chính hoặc khoa học có tính tái lập, cần chọn biểu diễn số và quy tắc làm tròn phù hợp.

### 10.4. Running prefix trong tính toán phân tán

Tổng cuối có thể combine partial sum. Nhưng để tạo running total cho từng record theo thứ tự toàn cục, chỉ có partial sum là chưa đủ.

Một cách:
1. Chia input thành các partition có thứ tự.
2. Tính tổng mỗi partition.
3. Tính prefix offset của các partition trước.
4. Trong từng partition, scan cục bộ rồi cộng offset của partition.

Đây là parallel prefix scan. Nó cho phép tăng tốc nhưng cần bảo toàn thứ tự partition và xử lý ranh giới dữ liệu nhất quán.

## 11. Tích lũy với CompletableFuture và Reactive Streams

### 11.1. CompletableFuture

CompletableFuture phù hợp khi một kết quả bất đồng bộ cập nhật accumulator sau khi dependency hoàn tất. Tuy nhiên, nếu nhiều callback cùng sửa một state mutable, cần serialize theo key hoặc dùng cơ chế đồng bộ.

Một mẫu an toàn về mặt cấu trúc là tạo chuỗi future phụ thuộc nhau:

~~~java
CompletableFuture<Long> total = CompletableFuture.completedFuture(0L);

for (long amount : amountsMinor) {
    total = total.thenApply(previous ->
        Math.addExact(previous, amount)
    );
}
~~~

Mỗi bước chờ trạng thái của bước trước, nên giữ thứ tự. Nhưng chuỗi này tuần tự hóa phép cộng; nếu các phép tính độc lập, có thể tính song song trước rồi combine bằng phép gộp hợp lệ.

Không nên gọi join từ worker trong cùng executor để chờ task con cần chính worker đó; điều này có thể gây thread-pool starvation. Ưu tiên thenApply, thenCompose và các phép kết hợp bất đồng bộ.

### 11.2. Reactive Streams

Một stream có thể dùng operator:
- scan: phát trạng thái tích lũy sau từng phần tử.
- reduce: phát kết quả tổng hợp cuối khi stream hoàn tất.
- groupBy/keyed state: tích lũy riêng theo key, tùy thư viện.
- Window operators: tích lũy theo cửa sổ.

Các operator cụ thể phụ thuộc thư viện. Java Flow trong JDK cung cấp Publisher/Subscriber/Subscription nhưng không có sẵn operator scan hoặc reduce; cần tự xây processor hoặc dùng thư viện như Reactor/RxJava.

### 11.3. Backpressure khi state update chậm

Nếu state store chậm hơn tốc độ upstream:
- Giới hạn số update đang in-flight.
- Request thêm khi state update và checkpoint hoàn tất.
- Dùng queue có capacity.
- Tách batch update nếu semantics cho phép.
- Theo dõi độ trễ cập nhật và backlog theo key.

Không nên nhận vô hạn event rồi giữ mọi state update trong RAM. Backpressure phải gắn với năng lực cập nhật state, không chỉ năng lực đọc input.

## 12. Replay, duplicate và tính idempotent

Pipeline có state thường phải replay record sau crash hoặc khi phục hồi checkpoint. Nếu cộng cùng một giao dịch hai lần, số dư sẽ sai.

Ví dụ:
- State hiện tại: 1.000.
- Event deposit-42: +100.
- Lần đầu: state thành 1.100.
- Event được phát lại: state thành 1.200 nếu không chống duplicate.

### 12.1. Idempotency key

Mỗi event cần ID ổn định hoặc cặp partition/offset để phát hiện đã xử lý:

~~~text
process(event):
    if processed(event.id):
        return currentState

    newState = update(currentState, event)
    atomically:
        save(newState)
        markProcessed(event.id)
~~~

Việc cập nhật state và đánh dấu processed cần cùng transaction hoặc một giao thức phục hồi tương đương. Nếu lưu state xong nhưng chưa ghi dedupe marker rồi crash, event replay vẫn có thể được cộng lần nữa.

### 12.2. Exactly-once là bảo đảm xuyên suốt

Chỉ có dedupe ở consumer không tự bảo đảm exactly-once cho side effect ngoài hệ thống. Cần xem:
- Input offset/ack.
- State update.
- Database transaction.
- Output event.
- External API side effect.

Transactional outbox, idempotent sink hoặc transaction tích hợp có thể giúp đồng bộ các ranh giới. Nếu không, cần chấp nhận at-least-once và thiết kế side effect idempotent.

### 12.3. Snapshot và changelog

Với state lớn, replay toàn bộ lịch sử mỗi lần restart có thể quá chậm. Có thể:
- Ghi snapshot state tại checkpoint.
- Ghi changelog các cập nhật sau snapshot.
- Khi phục hồi, nạp snapshot rồi replay changelog.
- Chỉ xóa log cũ sau khi snapshot/checkpoint bền vững và không còn consumer cần replay.

Snapshot phải gắn với input offset/version tương ứng; nếu snapshot state ở offset 100 nhưng checkpoint nói đã xử lý tới 120, replay hoặc bỏ sót event có thể xảy ra.

## 13. Xử lý event đến muộn, sai thứ tự và correction

Với event-time aggregation, một cửa sổ có thể đã được phát kết quả rồi mới nhận event muộn. Hệ thống cần chọn:
- **Drop late event:** bỏ nếu vượt allowed lateness.
- **Side output:** đưa event muộn sang luồng riêng để xử lý.
- **Update/retraction:** phát correction hoặc kết quả mới thay thế.
- **Reopen window:** giữ state thêm thời gian để chấp nhận event muộn.

Nếu sink chỉ hỗ trợ append, phát correction cần một schema cho biết kết quả nào bị thay thế. Nếu sink hỗ trợ upsert theo key và window, có thể ghi phiên bản aggregate mới.

Đối với chuỗi giao dịch theo sequence, event muộn có thể làm sai mọi trạng thái phía sau. Nếu cho phép chèn event cũ, có thể phải replay lại từ sequence đó hoặc dùng cơ chế event sourcing để tái tạo state.

## 14. Checkpoint và phục hồi trạng thái

Một checkpoint thường cần lưu:
- State accumulator hiện tại.
- Input offset/sequence đã xử lý.
- Dedupe state hoặc high-water mark.
- Window và watermark nếu có.
- Version của schema và logic cập nhật.
- Metadata của partition/key ownership.

~~~mermaid
sequenceDiagram
    participant I as Input log
    participant P as Processor
    participant S as State store
    participant C as Checkpoint

    I->>P: Event offset 120
    P->>S: Update accumulator
    S-->>P: State committed
    P->>C: Commit offset 120
    Note over S,C: State và offset cần có ranh giới nhất quán
~~~

Nếu checkpoint offset trước khi state commit, crash có thể làm mất event vì lần phục hồi sẽ bỏ qua offset đó. Nếu state commit trước offset, crash có thể replay event; khi đó cần transaction hoặc idempotency để tránh cộng trùng.

Một số hệ thống commit state và offset trong cùng transaction; hệ thống khác dùng write-ahead log hoặc checkpoint barrier. Dù dùng cơ chế nào, phải xác định thứ tự ghi và khả năng replay.

## 15. Lỗi trong phép tích lũy

Một event có thể không cập nhật được state do:
- Payload sai schema.
- Giá trị null hoặc thiếu field.
- Tràn số.
- Sequence gap.
- Key không hợp lệ.
- State store unavailable.
- Event vi phạm invariant nghiệp vụ.
- Logic cập nhật phiên bản mới không tương thích state cũ.

Các chính sách:
- **Fail-fast:** dừng partition/workflow nếu không thể tiếp tục an toàn.
- **Quarantine/dead-letter:** cách ly event lỗi để điều tra.
- **Skip có audit:** chỉ khi nghiệp vụ cho phép bỏ event.
- **Retry:** với lỗi tạm thời như timeout hoặc storage unavailable.
- **Correction:** phát event bù nếu logic nghiệp vụ hỗ trợ.

Không nên biến mọi exception thành giá trị 0 hoặc bỏ qua event im lặng; một event bị bỏ có thể làm sai toàn bộ accumulator phía sau.

## 16. Quan sát state và tích lũy

Các metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| records_processed_total | Tổng record đã xử lý |
| state_updates_total | Tổng cập nhật state |
| state_keys | Số key đang giữ state |
| state_bytes | Kích thước state store |
| state_update_latency_seconds | Độ trễ cập nhật accumulator |
| state_checkpoint_age_seconds | Tuổi checkpoint gần nhất |
| state_restore_duration_seconds | Thời gian phục hồi state |
| duplicate_events_total | Event bị nhận diện trùng |
| sequence_gap_total | Số lần phát hiện thiếu sequence |
| late_events_total | Event đến muộn |
| window_state_count | Số cửa sổ còn mở |
| state_update_failures_total | Số cập nhật thất bại |

Tránh dùng accountId, customerId hoặc deviceId làm label metric nếu cardinality lớn. Dùng trace/log có cấu trúc để truy vết từng key.

Nên theo dõi thêm:
- Tốc độ producer và tốc độ cập nhật state.
- Số event đang chờ theo key/partition.
- Khoảng cách giữa input offset và checkpoint.
- Tỷ lệ replay/duplicate.
- Tuổi của state cũ nhất.
- Số window đã quá watermark nhưng chưa cleanup.

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng xử lý stateless cho dữ liệu cần lịch sử | Kết quả không phản ánh chuỗi bản ghi | Xây accumulator có state rõ ràng |
| Nhầm reduce với scan | Chỉ có tổng cuối, không có giá trị từng bước | Dùng scan/running aggregate |
| Cập nhật cùng key đồng thời không đồng bộ | Mất update hoặc ghi đè state | Partition theo key hoặc atomic update |
| Áp dụng event sai thứ tự | Sai số dư hoặc trạng thái nghiệp vụ | Sequence, reorder buffer hoặc replay |
| Không chống duplicate | Cộng một event nhiều lần | Idempotency key và transaction |
| Dùng average của các average | Kết quả sai khi batch có kích thước khác nhau | Gộp sum và count |
| Parallelize phép gộp không kết hợp | Kết quả phụ thuộc cách chia batch | Chứng minh associative hoặc giữ thứ tự |
| Dùng floating point cho tiền | Sai số làm tròn | Integer minor units hoặc BigDecimal |
| Giữ state mọi key vô thời hạn | State store tăng không giới hạn | TTL, lifecycle và quota |
| Xóa state quá sớm | Event tiếp theo không còn ngữ cảnh | TTL theo nghiệp vụ và watermark |
| Checkpoint offset trước state commit | Mất event sau crash | Transaction hoặc thứ tự commit an toàn |
| Bỏ event lỗi im lặng | Aggregate bị sai nhưng khó truy vết | Quarantine, audit và policy rõ |

## 18. Bài tập tự luyện

**Bài 1 — Running total.**

Chuỗi đầu vào là [4, -2, 7, 3]. Hãy tính running total sau từng bản ghi và tổng cuối.

*Gợi ý:* [4, 2, 9, 12]; tổng cuối là 12.

**Bài 2 — Average theo batch.**

Batch A có 2 giá trị với trung bình 10; batch B có 8 giá trị với trung bình 20. Trung bình của toàn bộ 10 giá trị là bao nhiêu?

*Gợi ý:* (2×10 + 8×20)/10 = 18. Không phải trung bình đơn giản của 10 và 20.

**Bài 3 — Sequence gap.**

State của tài khoản A đã xử lý tới sequence 5. Event sequence 7 đến trước sequence 6. Có nên áp dụng ngay event 7 không?

*Gợi ý:* Không nếu semantics yêu cầu tuần tự. Buffer 7, chờ/replay 6 hoặc áp dụng policy xử lý gap.

**Bài 4 — Duplicate.**

Một event nạp tiền +500 đã được cộng vào state, nhưng broker phát lại cùng event sau restart. Cần cơ chế nào để tránh cộng lần thứ hai?

*Gợi ý:* Event ID/idempotency key hoặc offset đã commit; cập nhật state và dedupe marker cần có ranh giới transaction nhất quán.

**Bài 5 — Associative hay không?**

Phép cộng, phép trừ và phép nối chuỗi có thể được combine song song như thế nào?

*Gợi ý:* Phép cộng có tính kết hợp; phép trừ không. Nối chuỗi có tính kết hợp nhưng không giao hoán, nên vẫn phải giữ thứ tự các phần.

**Bài 6 — State theo cửa sổ.**

Một hệ thống đếm request mỗi phút theo serviceName. Event đến trễ 30 giây sau khi cửa sổ đã được phát. Nêu hai policy có thể dùng.

*Gợi ý:* Allowed lateness rồi cập nhật lại aggregate; hoặc đưa event sang side output/drop theo contract.

**Bài 7 — Checkpoint.**

State đã cập nhật event offset 100, nhưng checkpoint mới chỉ lưu offset 99. Sau restart, event 100 được replay. Làm sao tránh cộng trùng?

*Gợi ý:* Dedupe/transaction hoặc lưu state và offset trong cùng một checkpoint commit. Nếu replay được thiết kế sẵn thì update phải idempotent theo event identity.

## Kết luận

**Tích lũy giá trị theo chuỗi bản ghi** là quá trình duy trì accumulator và cập nhật nó theo từng event. Fold/reduce thường tạo kết quả tổng hợp cuối; scan tạo running value sau mỗi bản ghi. Khi state phụ thuộc thứ tự, sequence và quy tắc xử lý event đến muộn là phần của hợp đồng dữ liệu.

Để tích lũy đúng và mở rộng được, cần xác định phạm vi state (toàn cục, theo key, partition hoặc window), phép gộp có tính kết hợp hay không, cách xử lý duplicate/gap/error, quota và TTL, cũng như ranh giới checkpoint với input offset. Java CompletableFuture có thể nối các bước cập nhật theo dependency; Reactive Streams có thể dùng scan/reduce và backpressure để điều tiết. Trong môi trường phân tán, partition ownership, idempotency và phục hồi state nhất quán giúp giữ kết quả tích lũy chính xác sau retry hoặc crash.
