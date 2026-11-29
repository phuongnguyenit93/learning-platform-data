# Cửa sổ theo số lượng bản ghi và giới hạn áp dụng

## 1. Khi một cửa sổ được đóng bằng số bản ghi, điều gì thực sự được bảo đảm?

Trong **DATA_PROCESSING**, dữ liệu đi qua kiểm tra hợp đồng, chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp. Java Collections/Stream API thích hợp để minh họa các phép toán trên tập hữu hạn; trong streaming và xử lý phân tán, cùng phép toán còn phải quản lý trạng thái, cửa sổ, backpressure, retry và checkpoint.

Không phải phép tổng hợp nào cũng cần khoảng thời gian cố định. Có những yêu cầu như:

- Tính trung bình **mỗi 100 phép đo hợp lệ** của một cảm biến.
- Tính trung bình trượt trên **10 giao dịch gần nhất** của từng tài khoản.
- Chia luồng bản ghi thành các đợt **500 phần tử đã được kiểm tra**, rồi phát một kết quả cho mỗi đợt.
- Phát cảnh báo khi **5 lần quan sát liên tiếp** của một thiết bị vượt một tiêu chí.

Đây là nhóm bài toán **cửa sổ dựa trên số lượng bản ghi** (*count-based windows* hoặc *count windows*): ranh giới được xác định bằng **vị trí tương đối của phần tử trong chuỗi đã được chấp nhận**, không phải tự động bằng đồng hồ.

Ví dụ cửa sổ cố định kích thước 3:

~~~text
Đầu vào hợp lệ theo thứ tự: A B C D E F G H
Cửa sổ 0:               [A B C]
Cửa sổ 1:                     [D E F]
Cửa sổ 2:                           [G H]  <- dở dang
~~~

Nếu đầu vào còn tiếp tục, cửa sổ cuối có thể đợi bản ghi I. Nếu nguồn thực sự kết thúc và hợp đồng cho phép, ta có thể công bố cửa sổ dở dang gồm G và H. **Mốc kết thúc lô và mốc tạm dừng đọc không giống nhau**: không được mặc nhiên đóng cửa sổ chỉ vì một micro-batch hoặc một lần `poll` chưa nhận thêm dữ liệu.

Cửa sổ đếm đặc biệt hữu ích khi **mỗi phần tử là một đơn vị quan sát có ý nghĩa như nhau** và nghiệp vụ quan tâm “N mẫu gần nhất”. Tuy nhiên, nó **không bảo đảm một khoảng thời gian cụ thể**, không tự xử lý sự kiện đến muộn, và không tạo thứ tự toàn cục chỉ vì nhiều worker đang xử lý cùng nguồn.

Bài học này đi từ hợp đồng đếm, các dạng cửa sổ, thuật toán Java 17, đến giới hạn ứng dụng trong batch, streaming và phân tán.

## 2. Phân biệt count window, time window và batch size

| Tiêu chí | Cửa sổ theo số bản ghi | Cửa sổ theo thời gian | Batch/buffer theo kích thước |
| --- | --- | --- | --- |
| Ranh giới chính | Phần tử thứ 1…N, N+1…2N, hoặc N phần tử cuối | Khoảng event time/processing time, ví dụ 5 phút | Ngưỡng I/O/lập lịch, ví dụ gom 100 phần tử để ghi |
| Cần thứ tự? | **Có**, để xác định phần tử thuộc cửa sổ | Cần thời gian và quy tắc cửa sổ; thứ tự nhận có thể khác event time | Có thể chỉ cần gom đủ dung lượng |
| Cần đồng hồ? | Không cần để **xác định ranh giới số lượng** | Có, theo loại thời gian đã chốt | Có thể thêm timeout flush |
| Một cửa sổ bao lâu? | Không cố định: có thể vài ms hoặc nhiều giờ | Cố định/biến đổi theo định nghĩa thời gian | Phụ thuộc tải và timeout |
| Dữ liệu đến muộn | Có thể đổi thứ tự/đơn vị cửa sổ nếu phải chèn lại | Xử lý bằng event time, watermark, allowed lateness | Chủ yếu ảnh hưởng thời điểm flush |
| Phù hợp với | N mẫu/giao dịch gần nhất, nhóm theo số lượng | KPI theo phút, giờ, ngày; SLA theo thời gian | Hiệu quả I/O, giới hạn tải, micro-batch |

**Điểm dễ nhầm:** “mỗi khi đủ 100 sự kiện thì ghi một batch” là **chính sách ghi**. Nó có thể trùng với cửa sổ đếm 100 phần tử nếu ta còn định nghĩa **tập phần tử, phép tính, thứ tự và khóa cửa sổ**. Nhưng hai khái niệm không tự tương đương: batch vật lý có thể đổi kích thước sau retry hoặc khi scale, còn kết quả nghiệp vụ của một cửa sổ phải giữ cùng ngữ nghĩa.

### 2.1. Ví dụ độ dài thời gian không bị chặn

Cảm biến T1 gửi 100 phép đo trong một giây, cảm biến T2 chỉ gửi một phép đo mỗi 30 phút.

- Với cửa sổ **100 bản ghi**, T1 có thể hoàn tất gần như tức thì.
- T2 có thể cần khoảng **50 giờ** để nhận đủ 100 mẫu khi tốc độ ổn định và tính cả thời gian từ mẫu đầu tới mẫu thứ 100.
- Nếu T2 ngừng gửi ở mẫu 99, cửa sổ có thể **không bao giờ đầy**.

Do đó **count window không phù hợp làm cam kết “cứ 5 phút phải có báo cáo”** nếu không có thêm một chính sách thời gian để phát kết quả tạm/timeout. Khi thêm timeout, đây đã là **thiết kế kết hợp số lượng và thời gian**, với ý nghĩa riêng cần ghi rõ.

## 3. Hợp đồng đầu vào: “đếm bản ghi nào?”

Trước khi tính bất cứ cửa sổ nào, phải xác định **đơn vị được đếm**. Với một pipeline có các bước:

~~~mermaid
flowchart TD
    A["Sự kiện đọc từ nguồn"] --> B["Parse và validate"]
    B --> C["Chuẩn hóa khóa, kiểu số, thời gian"]
    C --> D["Giải quyết retry / duplicate"]
    D --> E["Lọc theo điều kiện nghiệp vụ"]
    E --> F["Partition theo khóa"]
    F --> G["Đánh số thứ tự các bản ghi được chấp nhận"]
    G --> H["Cửa sổ theo số lượng"]
    H --> I["Aggregate và phát kết quả"]
~~~

Quy trình trên chọn **các bản ghi hợp lệ, không trùng và đủ điều kiện** làm đơn vị đếm. Đó là một hợp đồng phổ biến, **không phải quy tắc bắt buộc**: nếu đang đo “tỷ lệ bản ghi lỗi trong 100 thông điệp vật lý”, ta phải đếm cả thông điệp lỗi ở tầng thích hợp, thay vì bỏ trước bước cửa sổ.

Ví dụ dữ liệu theo thứ tự nguồn:

~~~text
E01: value=10, hợp lệ
E02: value=20, hợp lệ
E02: được gửi lại cùng nội dung
E03: thiếu trường quan trọng
E04: value=30, hợp lệ
E05: value=40, hợp lệ
~~~

Nếu định nghĩa cửa sổ 3 **bản ghi hợp lệ duy nhất**, cửa sổ đầu là `[E01,E02,E04]`; cửa sổ tiếp theo hiện chỉ có `E05`. Nếu đếm thông điệp thô, cách nhóm sẽ khác. **Lọc và khử trùng phải được đặt đúng trước hoặc sau điểm đếm theo mục tiêu nghiệp vụ**.

### 3.1. Không dùng cùng một khóa để thay mọi khái niệm

| Khái niệm | Ví dụ | Công dụng |
| --- | --- | --- |
| Khóa event | `(sourceId,eventId)` | Nhận diện bản gửi lại |
| Khóa thực thể | `(tenantId,orderId)` | Chọn ảnh đơn hiện hành/revision |
| Khóa partition/cửa sổ | `(tenantId,deviceId)` | Mỗi thiết bị có chuỗi đếm riêng |
| Số thứ tự trong một khóa | `ordinal = 1,2,3,…` | Xác định vị trí cửa sổ theo số mẫu đã nhận |
| Vị trí nguồn | `(topic,partition,offset)` | Đọc lại sau checkpoint |
| Thời gian sự kiện | `eventTime` | Xác định sự kiện xảy ra khi nào, nếu yêu cầu |

Hai event thuộc cùng `orderId` có thể là hai thay đổi hợp lệ khác nhau; không được coi là duplicate chỉ vì trùng orderId. Ngược lại, cùng `eventId` được retry có thể không nên chiếm thêm một vị trí đếm.

## 4. Các dạng cửa sổ theo số lượng bản ghi

Chọn một khóa `k`. Gọi chuỗi các bản ghi đã được chấp nhận và đặt theo thứ tự có thẩm quyền là:

\[
x_{k,1},x_{k,2},\ldots,x_{k,m}.
\]

Chỉ số `i` ở đây là **thứ tự đếm đã chấp nhận theo khóa**, không bắt buộc bằng Kafka offset, sequence gốc hay timestamp. Một nguồn có thể có các offset cách quãng do các bản ghi thuộc khóa khác hoặc bị lọc.

### 4.1. Cửa sổ cố định theo số lượng (tumbling count window)

Chọn kích thước `N>0`. Cửa sổ thứ `j` (đánh số từ 0) gồm:

\[
W_{k,j}=\left\{x_{k,i}\mid jN+1\le i\le (j+1)N\right\}.
\]

Với `N=3`:

~~~text
Ordinal đã nhận của khóa A:  1   2   3 | 4   5   6 | 7   8   9
Observation:                  10  20  30 | 40  50  60 | 70  80  90
Window index:                   0       |     1       |     2
Sum:                           60       |    150      |    240
Count:                          3       |      3      |      3
~~~

Công thức tính chỉ số cửa sổ của bản ghi có ordinal `i≥1`:

\[
windowIndex=\left\lfloor\frac{i-1}{N}\right\rfloor.
\]

**Các cửa sổ không chồng nhau** và mỗi bản ghi hợp lệ chỉ đóng góp vào **một** cửa sổ. Nếu luồng chỉ có 8 bản ghi, cửa sổ thứ 2 chưa đủ 3. Chính sách cuối nguồn quyết định có phát `(sum=150,count=2,complete=false)` cho bản ghi 7 và 8 hay không (ở ví dụ này là `70+80=150`).

### 4.2. Cửa sổ trượt theo số lượng (sliding/rolling count window)

Chọn kích thước `N=3` và quy tắc **mỗi khi có một bản ghi mới**, trả kết quả từ **3 bản ghi gần nhất của cùng khóa** khi đủ 3 bản ghi:

~~~text
Thứ tự:       1   2   3   4   5
Giá trị:     10  20  30  40  50
Sau #3:     [10  20  30]         sum=60
Sau #4:         [20  30  40]     sum=90
Sau #5:             [30  40  50] sum=120
~~~

Với `i≥N`, cửa sổ kết thúc tại ordinal `i` gồm `x_(i-N+1), …, x_i`.

Mỗi phần tử có thể thuộc **nhiều** cửa sổ trượt. Do đó không được cộng các tổng cửa sổ rồi nghĩ đó là tổng của mọi sự kiện duy nhất. Ở ví dụ trên, `60+90+120=270` không phải tổng năm giá trị `150`.

Một lựa chọn khác là **phát kết quả tạm trước khi đủ N bản ghi**, ví dụ sau mẫu 1 trả trung bình trên một mẫu, sau mẫu 2 trên hai mẫu. Nếu chọn cách này phải gắn cờ **partial**, bởi kết quả “trung bình 3 mẫu gần nhất” chưa thực sự có đủ ba mẫu.

### 4.3. Cửa sổ nhảy bước theo số lượng (hopping count window)

Chọn **kích thước N** và **bước H**. Ví dụ `N=4, H=2`:

~~~text
Ordinal:     1  2  3  4  5  6  7  8
Window 0:   [1  2  3  4]
Window 1:         [3  4  5  6]
Window 2:               [5  6  7  8]
~~~

Với cửa sổ được đánh số từ 0, điểm bắt đầu là `jH+1` và có tối đa N phần tử:

\[
W_j=\left\{x_i\mid jH+1\le i\le jH+N\right\}.
\]

- `H=N`: tương đương cửa sổ cố định, không chồng.
- `H<N`: các cửa sổ chồng; một bản ghi có thể góp vào nhiều kết quả.
- `H>N`: có **khoảng trống** giữa các cửa sổ, một số bản ghi không nằm trong cửa sổ nào; chỉ dùng nếu đây là ý nghĩa có chủ đích.

Tùy engine, “sliding count window” có thể dùng để gọi cửa sổ với N phần tử và bước 1, hoặc một cơ chế khác. **Luôn ghi cả N, H, điều kiện phát kết quả và chính sách partial**, thay vì chỉ viết “sliding window”.

### 4.4. Cửa sổ đếm theo khóa hay toàn nguồn?

Nếu có hai thiết bị A và B gửi xen kẽ:

~~~text
Nguồn đọc:    A1 B1 A2 B2 A3 A4 B3
Theo A:       A1 A2 A3 | A4...
Theo B:       B1 B2 B3
~~~

Với `N=3` **theo thiết bị**, A có cửa sổ `[A1,A2,A3]`, B có `[B1,B2,B3]`. Nếu một người dùng lại chia **mọi sự kiện thô** thành các nhóm 3 phần tử toàn cục, ta sẽ có `[A1,B1,A2]` và `[B2,A3,A4]`, một kết quả **khác hẳn**.

Cần ghi rõ **partition key**. Trong đa tenant, khóa thường phải gồm `tenantId` để không trộn các thiết bị hoặc tài khoản có cùng mã ở tenant khác nhau.

## 5. Ví dụ thực tế: số đo của hai cảm biến

Ta muốn tính **tổng giá trị mỗi 3 phép đo hợp lệ** theo khóa `(tenantId,sensorId)`, đồng thời xem **tổng của 3 phép đo gần nhất**.

Nguồn sau chuẩn hóa, khử retry và sắp thứ tự **riêng cho mỗi khóa**:

| Thứ tự nhận tổng thể | Tenant | Sensor | Sequence trong sensor | Giá trị |
| ---: | --- | --- | ---: | ---: |
| 1 | A | S1 | 1 | 10 |
| 2 | B | S2 | 1 | 7 |
| 3 | A | S1 | 2 | 20 |
| 4 | B | S2 | 2 | 8 |
| 5 | A | S1 | 3 | 30 |
| 6 | B | S2 | 3 | 9 |
| 7 | A | S1 | 4 | 40 |
| 8 | A | S1 | 5 | 50 |

### 5.1. Kết quả tumbling count, N=3

| Khóa | Window | First sequence | Last sequence | Sum | Count | Complete |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| (A,S1) | 0 | 1 | 3 | 60 | 3 | true |
| (B,S2) | 0 | 1 | 3 | 24 | 3 | true |
| (A,S1) | 1 | 4 | 5 | 90 | 2 | **false**, chỉ khi kết thúc hữu hạn và cho phép phát phần dư |

Nếu đây là stream **đang chạy liên tục**, không được tự phát cửa sổ cuối của A/S1 như kết quả hoàn chỉnh. Nó vẫn có thể nhận thêm mẫu thứ 6.

### 5.2. Kết quả rolling last 3, N=3

| Khóa | Lần phát | First sequence | Last sequence | Sum | Count |
| --- | ---: | ---: | ---: | ---: | ---: |
| (A,S1) | 0 | 1 | 3 | 60 | 3 |
| (B,S2) | 0 | 1 | 3 | 24 | 3 |
| (A,S1) | 1 | 2 | 4 | 90 | 3 |
| (A,S1) | 2 | 3 | 5 | 120 | 3 |

Kết quả rolling mới sẽ được phát khi **có thêm một mẫu cho cùng khóa**. Tần suất A cao hơn B, nên A cập nhật nhiều hơn; không có lời hứa “cảm biến nào cũng xuất kết quả mỗi phút”.

## 6. Bộ trạng thái tối thiểu và độ phức tạp

### 6.1. Tumbling count với sum/count

Nếu chỉ tính **sum/count** theo cửa sổ cố định N, không nhất thiết lưu cả N bản ghi. Mỗi khóa có thể giữ:

~~~text
key -> {
  completedWindowIndex,
  countInsideCurrentWindow,
  sumInsideCurrentWindow,
  firstSourcePosition,
  latestSourcePosition
}
~~~

Khi nhận phần tử hợp lệ:

1. Kiểm tra thứ tự/vị trí nguồn theo hợp đồng.
2. Tính `sumNew = sumOld + value` và `countNew = countOld + 1`.
3. Nếu countNew = N, phát một kết quả hoàn chỉnh.
4. Bắt đầu trạng thái cửa sổ kế tiếp, đồng thời bảo toàn checkpoint nguồn.

Với `K` khóa đang hoạt động, số ô trạng thái tổng hợp cơ bản có thể gần **`O(K)`**; chi phí cập nhật cho `sum/count` gần **`O(1)` mỗi phần tử**. Điều kiện là aggregate có phép cập nhật đủ đơn giản và **không cần lưu phần tử cũ để retract**.

### 6.2. Rolling last N

Khi mỗi mẫu mới làm mẫu cũ nhất **rời cửa sổ**, muốn cập nhật tổng trong `O(1)` ta cần biết giá trị bị loại:

\[
sum_{new}=sum_{old}-oldest+incoming.
\]

Một `ArrayDeque` (ring buffer/deque) chứa tối đa N phần tử cho mỗi khóa là cách triển khai đơn giản. Với K khóa đang hoạt động, bộ nhớ có thể là **`O(KN)`** nếu mỗi khóa giữ đủ N mẫu, chưa tính overhead và kết quả đã phát.

Với phép toán như `min/max`, không thể luôn trừ một giá trị ra khỏi min hiện hành; có thể dùng **monotonic deque**, ordered multiset hoặc lưu các mẫu để tính lại. Với **median, distinct count hoặc percentile**, cách cập nhật/rút khỏi cửa sổ còn phụ thuộc cấu trúc dữ liệu và ngữ nghĩa duplicate.

### 6.3. Hopping count có thể yêu cầu nhiều state

Khi `N=100` và `H=1`, mỗi bản ghi có thể đóng góp vào tối đa 100 cửa sổ hoàn chỉnh khác nhau theo định nghĩa; triển khai ngây thơ giữ một accumulator trên mỗi cửa sổ hoạt động sẽ tốn tài nguyên. Với phép cộng, có thể dùng rolling sum/ring buffer để tính hiệu quả hơn. Với toán tử không thể đảo hoặc không cho phép retract, có thể cần lưu nhiều phần tử hay cấu trúc phụ.

Tối ưu hiệu năng **không được làm thay đổi** kích thước, bước trượt, cách chọn các mẫu và kết quả phát.

## 7. Java 17: tumbling count và rolling last-N theo khóa

Ví dụ tự chứa sau chạy trên **danh sách hữu hạn**, mô phỏng thứ tự đã được chốt của mỗi khóa. Nó dùng `Map` để giữ state theo `(tenantId,sensorId)`, `ArrayDeque` cho rolling window và `Math.addExact/subtractExact` để không âm thầm tràn `long`.

**Hợp đồng của code:**

- `sequence` tăng **nghiêm ngặt theo mỗi khóa** và đã do nguồn/ingestion có thẩm quyền cấp. Không yêu cầu các sequence phải liên tiếp; gap có thể chứa sự kiện bị lọc.
- Đầu vào đã giải quyết duplicate, không có sự kiện bị chèn muộn vào vị trí trước đó. Nếu sequence cũ hoặc lặp xuất hiện, **mã báo lỗi**, không tự đoán phải sửa cửa sổ lịch sử ra sao.
- Cửa sổ được tính từ **bản ghi được chấp nhận** sau validation và chuẩn hóa; giá trị đo có thể âm hoặc dương.
- Với tumbling, phương thức `finishPartial=true` chỉ dùng khi **biết chắc đầu vào hữu hạn đã kết thúc** hoặc có quy tắc công bố phần dư. Rolling phát kết quả **chỉ khi đủ N mẫu**, không phát phần đầu thiếu mẫu.
- Mã không có source connector, sink transaction, checkpoint bền vững hay state TTL. Các kết quả được gom vào `List` để học; một stream thật phải phát kết quả ra sink thay vì giữ toàn bộ kết quả trong RAM.

~~~java
import java.util.*;

public final class CountWindowExample {
    private CountWindowExample() {}

    public record Key(String tenantId, String sensorId) {}

    public record Observation(
            Key key,
            long sequence,
            long value) {}

    public record WindowResult(
            Key key,
            long windowIndex,
            long firstSequence,
            long lastSequence,
            long sum,
            long count,
            boolean complete) {}

    private static final class TumbleState {
        long lastSeenSequence = Long.MIN_VALUE;
        long firstSequence;
        long lastSequence;
        long completedWindows;
        long sum;
        int count;
    }

    private static final class RollingState {
        long lastSeenSequence = Long.MIN_VALUE;
        long emittedWindows;
        long sum;
        final ArrayDeque<Observation> buffer = new ArrayDeque<>();
    }

    private static void requireValid(
            Observation observation, int size) {
        Objects.requireNonNull(observation, "observation");
        Objects.requireNonNull(observation.key(), "key");
        if (size <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }
        Key key = observation.key();
        if (key.tenantId() == null || key.tenantId().isBlank()
                || key.sensorId() == null || key.sensorId().isBlank()
                || observation.sequence() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid key or sequence: " + observation);
        }
    }

    // Tumbling: [1..N], [N+1..2N], ... theo từng Key.
    public static List<WindowResult> tumbling(
            List<Observation> input,
            int size,
            boolean finishPartial) {

        Objects.requireNonNull(input, "input");
        if (size <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }

        Map<Key, TumbleState> states = new LinkedHashMap<>();
        List<WindowResult> output = new ArrayList<>();

        for (Observation e : input) {
            requireValid(e, size);
            TumbleState state = states.computeIfAbsent(
                    e.key(), unused -> new TumbleState());

            if (e.sequence() <= state.lastSeenSequence) {
                throw new IllegalArgumentException(
                        "Duplicate/out-of-order sequence: " + e);
            }

            // Tính trước để không ghi nhầm giá trị khi tràn số.
            long newSum = Math.addExact(state.sum, e.value());
            if (state.count == 0) {
                state.firstSequence = e.sequence();
            }
            state.lastSeenSequence = e.sequence();
            state.lastSequence = e.sequence();
            state.sum = newSum;
            state.count++;

            if (state.count == size) {
                output.add(new WindowResult(
                        e.key(),
                        state.completedWindows,
                        state.firstSequence,
                        state.lastSequence,
                        state.sum, state.count, true));
                state.completedWindows =
                        Math.addExact(state.completedWindows, 1L);
                state.count = 0;
                state.sum = 0L;
            }
        }

        // Chỉ đóng các cửa sổ dở dang khi nguồn hữu hạn đã
        // thật sự kết thúc, KHÔNG phải ở một micro-batch bất kỳ.
        if (finishPartial) {
            for (var entry : states.entrySet()) {
                TumbleState state = entry.getValue();
                if (state.count > 0) {
                    output.add(new WindowResult(
                            entry.getKey(),
                            state.completedWindows,
                            state.firstSequence,
                            state.lastSequence,
                            state.sum, state.count, false));
                }
            }
        }
        return List.copyOf(output);
    }

    // Rolling: phát kết quả cho N quan sát gần nhất sau mỗi
    // quan sát mới, chỉ khi buffer đã đủ N phần tử.
    public static List<WindowResult> rolling(
            List<Observation> input, int size) {

        Objects.requireNonNull(input, "input");
        if (size <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }

        Map<Key, RollingState> states = new HashMap<>();
        List<WindowResult> output = new ArrayList<>();

        for (Observation e : input) {
            requireValid(e, size);
            RollingState state = states.computeIfAbsent(
                    e.key(), unused -> new RollingState());

            if (e.sequence() <= state.lastSeenSequence) {
                throw new IllegalArgumentException(
                        "Duplicate/out-of-order sequence: " + e);
            }

            Observation oldest =
                    state.buffer.size() == size
                            ? state.buffer.peekFirst() : null;

            long base = oldest == null
                    ? state.sum
                    : Math.subtractExact(
                            state.sum, oldest.value());
            long newSum = Math.addExact(base, e.value());

            if (oldest != null) {
                state.buffer.removeFirst();
            }
            state.buffer.addLast(e);
            state.sum = newSum;
            state.lastSeenSequence = e.sequence();

            if (state.buffer.size() == size) {
                output.add(new WindowResult(
                        e.key(),
                        state.emittedWindows,
                        state.buffer.peekFirst().sequence(),
                        e.sequence(),
                        state.sum, size, true));
                state.emittedWindows =
                        Math.addExact(state.emittedWindows, 1L);
            }
        }
        return List.copyOf(output);
    }

    public static void main(String[] args) {
        Key a = new Key("A", "S1");
        Key b = new Key("B", "S2");

        List<Observation> observations = List.of(
                new Observation(a, 1, 10),
                new Observation(b, 1, 7),
                new Observation(a, 2, 20),
                new Observation(b, 2, 8),
                new Observation(a, 3, 30),
                new Observation(b, 3, 9),
                new Observation(a, 4, 40),
                new Observation(a, 5, 50));

        System.out.println("TUMBLING (with final partial):");
        tumbling(observations, 3, true)
                .forEach(System.out::println);

        System.out.println("ROLLING (full windows only):");
        rolling(observations, 3)
                .forEach(System.out::println);
    }
}
~~~

### 7.1. Kết quả kỳ vọng

Phần tumbling:

~~~text
WindowResult[key=Key[tenantId=A, sensorId=S1], windowIndex=0, firstSequence=1, lastSequence=3, sum=60, count=3, complete=true]
WindowResult[key=Key[tenantId=B, sensorId=S2], windowIndex=0, firstSequence=1, lastSequence=3, sum=24, count=3, complete=true]
WindowResult[key=Key[tenantId=A, sensorId=S1], windowIndex=1, firstSequence=4, lastSequence=5, sum=90, count=2, complete=false]
~~~

Phần rolling:

~~~text
WindowResult[key=Key[tenantId=A, sensorId=S1], windowIndex=0, firstSequence=1, lastSequence=3, sum=60, count=3, complete=true]
WindowResult[key=Key[tenantId=B, sensorId=S2], windowIndex=0, firstSequence=1, lastSequence=3, sum=24, count=3, complete=true]
WindowResult[key=Key[tenantId=A, sensorId=S1], windowIndex=1, firstSequence=2, lastSequence=4, sum=90, count=3, complete=true]
WindowResult[key=Key[tenantId=A, sensorId=S1], windowIndex=2, firstSequence=3, lastSequence=5, sum=120, count=3, complete=true]
~~~

Với `tumbling(observations,3,false)`, **cửa sổ dở dang của A/S1 chưa xuất hiện** ở danh sách kết quả; trong một stream liên tục, trạng thái đó phải được giữ lại để nhận mẫu tiếp theo. Ở ví dụ hữu hạn, hàm trả về danh sách kết quả mà không trả state nên không hỗ trợ tiếp tục từ một lời gọi mới. Muốn xử lý theo micro-batch, cần đóng gói `TumbleState`/`RollingState` thành operator sống qua các lần gọi hoặc sử dụng keyed state backend.

### 7.2. Vì sao không dùng trực tiếp `Stream.sorted()` rồi nhóm theo ba?

`Stream.sorted()` sắp xếp tập đã có; trong luồng vô hạn, nó không tự biết lúc nào đã đủ dữ liệu để trả kết quả theo thứ tự toàn cục. Để tạo count window **theo khóa**, cần một thứ tự nguồn được định nghĩa từ trước và cách phân phối đảm bảo mọi phần tử liên quan đến cùng một khóa được xử lý đúng thứ tự.

Trong ví dụ, `sequence` chỉ là **chứng cứ thứ tự đã được nguồn chốt**; cửa sổ dựa trên **ordinal của mẫu đã chấp nhận**, không dựa vào `floor(sequence/3)`. Nếu sequence có gap do các mẫu bị lọc hoặc được phát cho khóa khác, chia trực tiếp sequence cho 3 sẽ tạo sai nhóm.

### 7.3. Vì sao dùng `Math.addExact` và `Math.subtractExact`?

`long` có giới hạn miền giá trị. Nếu cộng nhiều mẫu lớn rồi tràn, kết quả có thể vòng về số âm hoặc một giá trị sai mà không báo lỗi. `Math.addExact` giúp phát hiện tràn để pipeline dừng/đưa vào nhánh lỗi theo chính sách. Với giá trị thập phân tài chính, có thể dùng **BigDecimal** hoặc số nguyên đơn vị nhỏ nhất với chính sách rounding rõ ràng; việc chọn kiểu số **độc lập** với việc chọn dạng cửa sổ.

Trong một hệ thống production, trạng thái và đầu ra phải được commit nhất quán: phát kết quả hoàn chỉnh rồi crash trước khi checkpoint có thể khiến cùng window được phát lại. Tính chất idempotent của sink và khóa kết quả là phần riêng không được đoạn Java mô phỏng bảo đảm.

## 8. Thứ tự có thẩm quyền là giới hạn quan trọng nhất

Một count window luôn đòi một cách định nghĩa **mẫu thứ i**. Trong hệ thống thật, có ít nhất ba thứ tự có thể khác nhau:

1. **Thứ tự sự kiện xảy ra** theo `eventTime`, có thể có timestamp trùng.
2. **Thứ tự nguồn công bố** theo sequence, log position hoặc offset của partition.
3. **Thứ tự worker nhận/xử lý** sau network, queue, retry và rebalance.

### 8.1. Cùng tập giá trị, thứ tự khác có thể làm đổi kết quả

Với N=3 và hai chuỗi có cùng tập 6 giá trị:

~~~text
Thứ tự A:  10 20 30 | 40 50 60 -> sums: 60, 150
Thứ tự B:  10 20 40 | 30 50 60 -> sums: 70, 140
~~~

**Tổng toàn bộ vẫn bằng 210**, nhưng từng cửa sổ khác nhau. Vì vậy, kết quả count window **không hoán vị bất biến**: khi thứ tự đầu vào đổi, cửa sổ có thể đổi dù không thêm/bớt bản ghi.

Với tổng trượt N=3, thứ tự thay đổi làm đổi *cửa sổ gần nhất*; đó là bản chất thuật toán, không phải lỗi số học.

### 8.2. Timestamp không tạo thứ tự duy nhất

Hai event có cùng `eventTime` cần tie-breaker ổn định nếu định nghĩa “N sự kiện xảy ra trước nhất”. Có thể dùng `(eventTime, sourceSequence, eventId)` khi các trường có tính duy nhất và ngữ nghĩa phù hợp. Nhưng **timestamp muộn đến** có thể cần chèn vào giữa các event đã xử lý, làm đổi ranh giới của hàng loạt cửa sổ.

Một count window vận hành theo **thứ tự nhận từ partition có thẩm quyền** có thể bỏ qua việc sắp xếp lại theo event time; khi đó nghiệp vụ phải chấp nhận rằng “N mẫu gần nhất” nghĩa là **N mẫu được đọc/được chấp nhận gần nhất trong thứ tự nguồn**, không nhất thiết là N sự kiện xảy ra gần nhất.

### 8.3. Offset, sequence và ordinal không phải một

Giả sử các event của sensor A có Kafka offsets `101, 105, 109` vì các offset khác thuộc sensor B. Với N=3, chúng **là một cửa sổ đếm của A**, dù offsets không liên tiếp. Window index dựa trên số event hợp lệ đã đi vào operator theo khóa, không dựa trực tiếp vào `offset / 3`.

Nếu nguồn nhiều partition nhưng muốn một count window **toàn cục**, bạn phải cung cấp một **thứ tự toàn cục có thẩm quyền** hoặc một tầng gộp/sắp xếp trước khi đếm. “Worker nào nhận trước” không phải thứ tự ổn định khi thay số worker hoặc network delay.

## 9. Dữ liệu đến muộn, duplicate và sửa đổi

### 9.1. Late event thay đổi ý nghĩa count window

Với cửa sổ 3 bản ghi đã phát:

~~~text
Event time theo thứ tự mong muốn: A B C | D E F
Bản ghi X xảy ra giữa B và C nhưng chỉ đến sau khi F đã được xử lý.
~~~

Nếu hợp đồng dùng **thứ tự event time**, chèn X vào giữa có thể biến các nhóm thành:

~~~text
A B X | C D E | F...
~~~

Không chỉ cửa sổ chứa X thay đổi mà **mọi ranh giới sau vị trí chèn có thể bị dịch**. Điều này khác một time window có biên thời gian cố định; sự kiện muộn trong time window thường chỉ làm thay đổi các nhóm thời gian nó thuộc về, không tự dời tất cả biên cửa sổ khác.

Do đó, một count window không tự giải quyết late-event bằng watermark. Watermark ước lượng tiến độ event time, nhưng **không cung cấp một thứ tự chèn an toàn cho count window đã công bố**, trừ khi hệ thống có thêm chính sách đệm/sắp thứ tự và tiêu chí hoàn tất rõ.

Các lựa chọn thiết kế:

- **Theo thứ tự nguồn:** chấp nhận late event như một phần tử mới khi nó xuất hiện; không sửa các cửa sổ cũ, nhưng ngữ nghĩa không phải “N event time gần nhất”.
- **Sắp theo event time trước khi windowing:** đệm đủ để sắp theo quy tắc watermark/lateness; có thể chấp nhận độ trễ và giới hạn giữ dữ liệu. Event ngoài ngưỡng được xử lý qua chính sách lỗi/đính chính.
- **Recompute/backfill:** khi thứ tự lịch sử cần sửa, tính lại những cửa sổ bị ảnh hưởng từ một snapshot có thứ tự ổn định và công bố phiên bản mới.
- **Chuyển sang time window:** nếu mục tiêu thực sự là KPI theo phút/giờ, dùng cửa sổ thời gian thay vì cố ép cửa sổ đếm.

### 9.2. Bản gửi lại không nên tiêu thụ vị trí đếm khi không có chủ đích

Nếu E02 được phát lại do retry:

~~~text
Nguồn thô: E01 E02 E02 E03 E04
Sau dedup: E01 E02 E03 E04
~~~

Với `N=3`, cửa sổ đầu đúng khi đếm sự kiện duy nhất là `[E01,E02,E03]`. Nếu đếm bản sao E02 như bản riêng, cửa sổ đầu trở thành `[E01,E02,E02]`, làm `E03` bị đẩy sang cửa sổ sau. **Sai lệch không chỉ ở số lượng hoặc tổng; nó còn thay đổi ranh giới.**

Ngược lại, nếu nghiệp vụ yêu cầu đo số **lần truyền thông điệp vật lý** thì mỗi lần nhận có thể được đếm; phải nêu rõ mục đích từ đầu.

### 9.3. Sửa/xóa dữ liệu đã tham gia cửa sổ

Giả sử sự kiện có khóa thực thể DH01, revision mới sửa amount sau khi một count window đã được công bố. Với chỉ số “trạng thái đơn hiện hành của N đơn gần nhất”, cần xác định:

- DH01 có **giữ vị trí cũ** khi revision đổi, hay revision mới được tính là một **phần tử mới**?
- Nếu xóa DH01, cửa sổ có **bị co lại và kéo phần tử tiếp theo vào** không?
- Nếu một phần tử đã hết retention, còn đủ dữ liệu để sửa kết quả cửa sổ cũ không?

Nếu không thể trả lời các câu hỏi này, count window trên **changelog cập nhật** là một lựa chọn rủi ro. Có thể cần dựng **bảng trạng thái thực thể** trước rồi chọn N thực thể gần nhất theo một thứ tự ổn định, hoặc dùng một phép tổng hợp khác phù hợp.

## 10. Phát kết quả: đầy, dở dang, chờ quá lâu

Một thiết kế thường có hai lớp riêng:

- **Ranh giới cửa sổ nghiệp vụ:** “mỗi 100 bản ghi hợp lệ theo khóa”.
- **Chính sách phát kết quả:** “phát khi đủ 100, khi kết thúc nguồn hoặc theo timer”.

### 10.1. Cửa sổ không đầy phải xử lý thế nào?

| Tình huống | Lựa chọn hợp lệ | Lưu ý |
| --- | --- | --- |
| Tập batch hữu hạn đã hết | Phát partial hoặc chỉ giữ đầy đủ N | Phải nói rõ có loại phần dư không |
| Stream liên tục chưa có mẫu mới | Giữ state chờ hoặc phát snapshot tạm | Không nói cửa sổ hoàn chỉnh khi count chưa đủ |
| Stream đã kết thúc partition chính thức | Flush partial theo chính sách end-of-stream | Cần xác nhận nguồn thật sự kết thúc |
| Thiết bị ngắt lâu | Timer/timeout có thể phát partial và mở cửa sổ mới | Đây là **hybrid count-or-time window** |
| Một micro-batch đọc 50 mẫu | Giữ state qua các micro-batch | **Micro-batch không phải** ranh giới nghiệp vụ |

Nếu hệ thống yêu cầu “100 mẫu **hoặc** tối đa 10 giây”, một cửa sổ có thể phát chỉ 17 mẫu sau timeout. Khi đó không thể nói mọi cửa sổ đều có đúng 100 mẫu. Hãy ghi rõ `emitReason=COUNT_REACHED/TIMEOUT/END_OF_INPUT` và `complete` hoặc `partial` trong đầu ra.

### 10.2. Cách đánh số cửa sổ ảnh hưởng retry

Một khóa kết quả có thể là `(streamId, sourceGeneration, partitionKey, windowIndex, ruleVersion)`. Nếu window index được đếm từ đầu và gắn với một nguồn có thứ tự ổn định, retry cùng tập input có thể sinh cùng khóa output. Tuy nhiên, khi thay quy tắc lọc/dedup hoặc chèn sự kiện lịch sử, các index sau đó có thể **dịch hàng loạt**.

Không dùng `attemptId` ngẫu nhiên làm khóa duy nhất của kết quả nghiệp vụ nếu retry phải thay thế cùng một window. Nếu cần công bố lại sau backfill, nên **version hóa kết quả** và định nghĩa bản nào thay thế bản nào.

### 10.3. Đừng mặc định timer là event time

Một timer “sau 10 giây không nhận event thì flush partial” thường đo **processing/ingestion time**, không bảo đảm khoảng event time 10 giây. Các nguồn bị gián đoạn mạng có thể đưa một đợt event cũ đến trong vài mili giây; timer theo nhận dữ liệu không nói gì về thời điểm các sự kiện đã xảy ra.

Nếu yêu cầu báo cáo theo **thời gian sự kiện**, nên dùng event-time windows, watermark và allowed lateness phù hợp thay vì cố ghép timer vào count window.

## 11. Batch, micro-batch và streaming: giữ state qua ranh giới vật lý

### 11.1. Batch hữu hạn

Với danh sách 8 bản ghi, chọn `N=3`, ta có 2 cửa sổ đầy và 1 cửa sổ dư. Nếu chia đầu vào thành hai file:

~~~text
File 1: A B C D
File 2: E F G H
~~~

Không được tính độc lập từng file thành `[A B C]` và `[D]`, rồi `[E F G]` và `[H]`, nếu **cửa sổ nghiệp vụ chạy xuyên qua ranh giới file**. Đúng phải là `[A B C]`, `[D E F]` và `[G H]` khi kết thúc toàn bộ input.

Nếu mỗi file **thực sự** là một phiên nguồn riêng và contract quy định reset cửa sổ, có thể tính riêng; phải ghi việc reset trong định nghĩa bài toán. Không dùng ranh giới file tình cờ như ranh giới count window mà không thỏa thuận.

### 11.2. Micro-batch

Một operator có thể xử lý 40 bản ghi ở micro-batch thứ nhất, 70 bản ghi ở micro-batch thứ hai, với cửa sổ N=100:

- Sau micro-batch 1: state đang có 40 mẫu.
- Trong micro-batch 2, nhận thêm 60 mẫu đầu thì đóng cửa sổ thứ nhất (100 mẫu).
- 10 mẫu còn lại thuộc cửa sổ thứ hai và phải được giữ cho micro-batch tiếp theo.

Nếu job tái tạo state từ 0 ở mỗi lần chạy, nó sẽ cho những cửa sổ 40 và 70 hoặc bỏ phần dư, **không tương đương** với count window 100 toàn luồng.

### 11.3. Streaming liên tục

Một nguồn streaming có thể không có kết thúc. State của từng khóa cần sống qua các lần nhận, bảo toàn `windowIndex`, `count`, `sum` và với rolling còn có ring buffer. Cần chính sách cụ thể cho các khóa không còn hoạt động.

**Watermark** thường điều khiển hoàn tất theo **event time** trong time windows; nó không tự biết bao giờ một sensor sẽ gửi đủ 100 mẫu. Nếu cần phát đúng hạn khi sensor im lặng, thiết kế phải có timer/partial/hybrid hoặc đổi yêu cầu.

## 12. Phân tán: đếm theo khóa khác đếm toàn cục

### 12.1. Mỗi khóa cần một trật tự xử lý ổn định

Khi chia pipeline ra nhiều worker, có thể partition theo `(tenantId,sensorId)` để tất cả sự kiện liên quan tới một sensor được một **owner có state** xử lý. Nếu hai worker cùng đếm ordinal từ 1 cho một sensor mà không có cơ chế hợp nhất thứ tự, chúng có thể tạo hai cửa sổ số 0 trùng nhau.

Trong nhiều nền tảng stream, operator keyed state đi cùng partition và có cơ chế checkpoint/rebalance. Nhưng **kết quả đúng vẫn phụ thuộc** thứ tự nguồn, chống retry và khả năng chuyển ownership nhất quán.

### 12.2. Count window toàn cục đòi điều kiện mạnh hơn

Với nhiều partition độc lập, không tồn tại một thứ tự bản ghi toàn cục chỉ từ các offset riêng. Muốn “mỗi 100 bản ghi của **toàn hệ thống**”, cần:

1. Một nguồn/sự kiện có **global sequence** được cấp theo thứ tự có thẩm quyền, hoặc
2. Một tầng tập trung đặt thứ tự trước khi phân cửa sổ, hoặc
3. Một hợp đồng khác chấp nhận grouping dựa trên thời điểm arrival/processing và kết quả không tái lập tuyệt đối.

Một tầng đặt thứ tự toàn cục có thể thành **nút nghẽn**; phải cân nhắc chi phí với lợi ích. Không nên coi `parallelStream().forEach(...)` hoặc kết quả về từ nhiều worker là một thứ tự toàn cục ổn định.

### 12.3. Thay số worker và key ownership

Khi rebalance, state gồm **ordinal hiện tại, sum/count, các phần tử rolling và trạng thái dedup liên quan** phải chuyển đúng đến owner mới. Nếu chỉ chuyển sum mà mất count, cửa sổ kế tiếp có thể đóng sai sau N mẫu. Nếu giữ count nhưng không chuyển ring buffer, rolling sum không còn biết giá trị cũ nhất để trừ.

Một checkpoint có thể chứa:

~~~yaml
source:
  stream: sensor-readings
  generation: v2
  next_offsets:
    partition_0: 210
    partition_1: 175
keyed_state:
  key: "(A,S1)"
  count_window_size: 3
  completed_windows: 1
  open_count: 2
  open_sum: 90
  rolling_values: [30, 40, 50]
  rolling_sum: 120
  last_accepted_sequence: 5
rule_version: count-windows-v1
~~~

Đây là **minh họa cấu trúc metadata**, không phải checkpoint thực của một engine. Các thành phần phải cùng thuộc **một lát cắt nhất quán**; đoạn ví dụ gộp state của hai phép tính độc lập cho dễ hình dung. Trong hệ thật, rolling buffer và open tumbling state phải khớp đúng với các sự kiện đã commit tại offset tương ứng.

## 13. Checkpoint, replay và idempotent output

Giả sử cửa sổ 0 của sensor A đã có 3 mẫu và kết quả `sum=60` đã ghi sink; nhưng job chết **trước khi checkpoint mới được chốt**. Khi khởi động lại, reader có thể phát lại mẫu thứ 3.

Nếu operator đếm mẫu đó như mẫu thứ 4, nó sẽ đóng sai cửa sổ hoặc phát trùng cửa sổ 0. Vì vậy cần bảo đảm:

- Nguồn phát lại từ **vị trí đã commit**, không phải chỉ vị trí đã đọc.
- State và source position được snapshot **cùng ranh giới**.
- Event trùng được nhận diện theo source position/eventId, hoặc operator và sink có cơ chế xử lý lại an toàn.
- Output window có **khóa ổn định**; sink thực hiện upsert/transaction hoặc xử lý idempotent tùy mục tiêu.
- Khi lỗi giữa ghi sink và checkpoint, replay không tạo kết quả kinh tế trùng.

### 13.1. Kiểm thử tại điểm lỗi

Các ca cần mô phỏng:

~~~text
A. Crash trước khi nhận mẫu thứ N.
B. Crash sau khi cập nhật count=N nhưng trước khi phát output.
C. Crash sau khi phát output nhưng trước khi commit checkpoint.
D. Crash khi worker cũ mất quyền partition và worker mới bắt đầu.
E. Crash khi micro-batch đang giữ cửa sổ dở dang N-1 mẫu.
~~~

Không được tự tuyên bố **exactly-once end-to-end** chỉ vì code dùng `HashMap` và `ArrayDeque` hoặc vì nguồn giữ offset. Bảo đảm phụ thuộc toàn đường đi: connector, state backend, checkpoint và sink.

### 13.2. Trạng thái cuối không phải chỉ là sum

Hai luồng có cùng sum=60 nhưng khác số phần tử:

~~~text
Trường hợp A: [10,20,30] -> sum=60, count=3
Trường hợp B: [60]       -> sum=60, count=1
~~~

Nếu khôi phục chỉ `sum=60`, không thể biết cửa sổ đã đủ 3 mẫu hay chưa. Phải lưu **count/ordinal** và trạng thái cần thiết để tiếp tục. Với sliding window, cần các phần tử còn trong cửa sổ hoặc cấu trúc thay thế đủ thông tin.

## 14. Tài nguyên và backpressure: số lượng cửa sổ không là giới hạn bộ nhớ toàn cục

### 14.1. Số khóa cũng cần được giới hạn

Tumbling sum/count thường chỉ cần vài trường theo mỗi khóa, nhưng nếu hệ thống có hàng triệu khóa sensor không hoạt động, state vẫn có thể rất lớn. Rolling N=1000 và 100.000 khóa có thể cần giữ tới **100 triệu mẫu**, chưa tính overhead object, index, queue và snapshot.

Cần đo:

| Metric | Ý nghĩa |
| --- | --- |
| `active_key_count` | Số khóa đang có state |
| `open_window_count` | Số cửa sổ chưa đủ điều kiện phát |
| `open_window_age` | Cửa sổ đã chờ bao lâu, dù count chưa đủ |
| `records_in_open_windows` | Bao nhiêu phần tử/state chưa được đóng |
| `rolling_buffer_elements` | Tổng phần tử còn trong deque của các khóa |
| `windows_emitted` / `partial_windows` | Số kết quả đầy và dở dang đã phát |
| `duplicate_dropped` / `out_of_order_rejected` | Vấn đề thứ tự/khử trùng |
| `state_bytes` / `checkpoint_duration` | Chi phí lưu và khôi phục state |
| `queue_depth` / `input_lag` | Áp lực xử lý so với nguồn |
| `sink_retry_count` | Kết quả cần phát lại |
| `late_event_count` | Sự kiện đến muộn theo quy tắc thời gian |

Count window chỉ giới hạn **số mẫu của một cửa sổ** nếu triển khai đúng; nó **không** mặc định giới hạn số khóa, số cửa sổ hoạt động, độ dài lịch sử dedup hoặc số output đang chờ trong queue.

### 14.2. State TTL có thể đổi kết quả

Nếu sau 30 phút không nhận thêm mẫu, hệ thống tự xóa `open_count=2` của sensor S1, mẫu thứ 3 đến sau đó sẽ bắt đầu từ 1 thay vì hoàn tất cửa sổ cũ. Đây là **thay đổi hợp đồng**, không chỉ tối ưu RAM.

Các lựa chọn:

- Giữ state đến khi đủ N nếu có thể đáp ứng giới hạn tài nguyên.
- Khi TTL hết, **phát partial có dấu vết** và bắt đầu cửa sổ mới.
- Đưa state sang kho bền vững và khôi phục khi khóa hoạt động lại.
- Định nghĩa **session reset** sau khoảng im lặng nếu nghiệp vụ thực sự muốn cửa sổ theo phiên.

Không dùng eviction tự động không ghi nhận rồi tiếp tục tuyên bố “mỗi N mẫu liên tiếp của toàn lịch sử”.

### 14.3. Backpressure và burst

Nếu nguồn phát nhanh hơn phép tổng hợp/sink, queue backlog sẽ tăng. Với nguồn 1.000 bản ghi/giây, khả năng xử lý 700 bản ghi/giây, backlog lý tưởng tăng 300 bản ghi/giây khi tốc độ ổn định; queue 3.000 bản ghi ban đầu rỗng sẽ đầy sau khoảng **10 giây**.

Hàng đợi có giới hạn và chính sách giảm tốc nguồn giúp bảo vệ RAM, nhưng **không cho phép bỏ mẫu hợp lệ** nếu điều đó làm dịch cửa sổ và sai chỉ số. Nếu buộc phải bỏ, phải có chính sách sampling hoặc loss-tolerant rõ ràng; khi ấy `N` là N mẫu **sau sampling**, không phải N thông điệp đã phát từ nguồn.

## 15. Khi nào nên và không nên dùng count window?

| Yêu cầu | Count window có phù hợp? | Lý do |
| --- | --- | --- |
| Trung bình 20 mẫu đo mới nhất mỗi thiết bị | **Có**, nếu thứ tự theo thiết bị rõ và retention đáp ứng | Rolling last-N đúng ý nghĩa |
| Cứ đủ 500 giao dịch hợp lệ thì tạo một kết quả lô | **Có điều kiện** | Cần chốt xử lý partial/retry và sink |
| Báo cáo doanh thu theo giờ lịch | **Không nên thay time window** | 500 giao dịch có thể trải nhiều giờ |
| P99 độ trễ trong 1 phút | **Time window phù hợp hơn** | Count N chỉ lấy N mẫu, không bảo đảm 1 phút |
| Giám sát 5 lần thất bại liên tiếp | **Có**, nếu có thứ tự ổn định và định nghĩa “liên tiếp” | Có thể dùng rolling N hoặc state của chuỗi |
| Tính toàn bộ sự kiện theo thứ tự toàn cục từ nhiều partition | **Không tự đủ** | Cần global ordering hoặc đổi contract |
| Dữ liệu thường xuyên đến muộn nhưng báo cáo phải sắp theo event time | **Rủi ro cao** | Chèn lịch sử làm dịch ranh giới các cửa sổ |
| Đếm event duy nhất khi nguồn at-least-once | **Có điều kiện** | Dedup trước điểm đếm, checkpoint/sink idempotent |
| Cần trả kết quả ít nhất mỗi 10 giây | **Không đủ một mình** | Cửa sổ có thể không đầy khi nguồn im lặng |
| Cần kết quả xác định sau đổi số worker | **Có điều kiện** | Partition, thứ tự, state/replay phải nhất quán |

**Quy tắc lựa chọn:** dùng count window khi câu hỏi nghiệp vụ có dạng **“N đơn vị quan sát theo một thứ tự đã chốt”**. Dùng time window khi câu hỏi thực sự là **“mọi quan sát thuộc một khoảng thời gian”**. Dùng batch-size nếu chỉ cần giảm chi phí I/O. Kết hợp cả hai khi doanh nghiệp cần đồng thời giới hạn số lượng và thời gian chờ, nhưng phải chấp nhận và mô tả kết quả partial.

## 16. Các lỗi thiết kế thường gặp

**1. Lấy offset chia cho N để suy ra cửa sổ theo khóa.** Offset chứa sự kiện của nhiều khóa hoặc dòng bị lọc; ordinal theo khóa không đồng nghĩa offset.

**2. Khử trùng sau khi đã đếm.** Bản gửi lại đẩy các phần tử sau sang cửa sổ khác. Dedup theo đơn vị nghiệp vụ phải đặt đúng trước điểm đếm.

**3. Quên partition key.** Cửa sổ theo sensor bị trộn giữa tenant hoặc thiết bị khác.

**4. Dùng `parallelStream().forEach` và tin vào thứ tự callback.** Các worker có thể hoàn tất không theo thứ tự; phải thiết kế thứ tự và quyền sở hữu state.

**5. Mặc định đóng partial khi mỗi micro-batch kết thúc.** Ranh giới vật lý không phải ranh giới cửa sổ nghiệp vụ.

**6. Dùng count window cho “mỗi 5 phút”.** Tốc độ nguồn biến đổi nên khoảng thời gian của N phần tử không cố định.

**7. Không lưu deque cho rolling sum nhưng vẫn muốn rút phần tử cũ.** Nếu không còn giá trị cũ hoặc cấu trúc tương đương, phép tính trượt không thể cập nhật đúng.

**8. TTL xóa open window lặng lẽ.** Thứ tự đếm bị đặt lại, làm mất sự tương đương khi replay.

**9. Dùng watermark như tín hiệu “đủ N bản ghi”.** Watermark nói về tiến độ event time, không tự đảm bảo đủ số lượng theo khóa.

**10. Coi kết quả cửa sổ đã emit là đã commit.** Retry sau crash có thể phát trùng; cần output key và ranh giới checkpoint/sink.

**11. Cộng các tổng của những sliding windows để tính tổng sự kiện duy nhất.** Mẫu xuất hiện trong nhiều cửa sổ, gây double count nếu không hiểu overlap.

**12. Bỏ qua việc sửa hoặc xóa bản ghi.** Với dữ liệu cập nhật, cần chốt bản sửa chiếm vị trí cũ hay tạo sự kiện mới; không thể mặc nhiên dùng logic append-only.

## 17. Kiểm thử cửa sổ theo số lượng

### 17.1. Ma trận kiểm thử

| Trường hợp | Kết quả cần xác minh |
| --- | --- |
| `N <= 0` | Từ chối tham số |
| Không có bản ghi | Không phát cửa sổ |
| Số bản ghi bằng N | Phát đúng một cửa sổ đầy |
| Số bản ghi là bội số của N | Không có partial cuối |
| Số bản ghi N+2 với `N=3` | Một cửa sổ đầy và phần dư 2 bản ghi |
| Hai khóa xen kẽ | Mỗi khóa đếm ordinal riêng |
| Đơn số tiền 0 hợp lệ | Count tăng, sum không tăng |
| Giá trị âm trong số đo được phép | Sum cộng đúng, không bị loại vô cớ |
| Bản retry cùng eventId | Không làm dịch ranh giới nếu contract dedup |
| Sequence cũ hoặc trùng | Báo lỗi hoặc xử lý reorder theo chính sách, không âm thầm coi là mẫu mới |
| Rolling N=3 với 5 mẫu | Phát 3 cửa sổ đầy, với tổng đúng |
| N=1 | Mỗi bản ghi được xem là một cửa sổ đầy |
| N lớn hơn tổng số mẫu | Chỉ partial nếu được cho phép |
| Chunk/file/micro-batch chia khác | Cùng kết quả nếu operator giữ state xuyên chunk |
| Worker rebalance | Giữ ordinal, deque và source progress nhất quán |
| TTL hết trước khi đủ N | Theo đúng chính sách partial/reset/restore |
| Overflow `long` | Phát hiện bằng exact arithmetic |
| Late event chèn theo event time | Có chính sách không sửa hoặc recompute/version |
| Crash trước/sau output và checkpoint | Không bỏ/nhân đôi cửa sổ đã commit |
| Queue đầy/backpressure | Không bỏ mẫu hợp lệ ngoài chính sách |
| So sánh time vs count window | Không nhầm ranh giới đếm với ranh giới thời gian |

### 17.2. Các bất biến quan trọng

Với **tumbling count** trên một luồng hữu hạn đã chốt, không trùng và được sắp đúng:

1. Mỗi phần tử được chấp nhận thuộc **đúng một** cửa sổ, nếu bao gồm cả phần dư.
2. Mọi cửa sổ đầy có `count=N`; chỉ cửa sổ dư cuối có count từ 1 tới N−1.
3. Tổng các count của mọi cửa sổ (gồm partial được công bố) bằng số phần tử hợp lệ được chấp nhận.
4. Tổng sum của các cửa sổ bằng tổng giá trị đầu vào được chấp nhận nếu dùng số học không tràn và không bỏ phần dư.
5. Với cùng tập đầu vào và cùng thứ tự theo khóa, đổi batch size hay số worker **không được làm đổi nội dung cửa sổ**.
6. Nếu không phát partial, tổng count ở kết quả chỉ bao gồm các cửa sổ đầy; **phần dư vẫn phải tồn tại trong state** nếu luồng tiếp tục.

Với **rolling last-N**:

1. Cửa sổ đầy đầu tiên xuất hiện khi nhận **mẫu thứ N** của khóa.
2. Mỗi mẫu sau đó tạo một cửa sổ mới, nếu thiết kế bước trượt 1.
3. Mỗi cửa sổ đầy có đúng N phần tử cuối theo thứ tự đã chốt.
4. Phần tử cũ nhất bị loại một lần và phần tử mới được thêm một lần.
5. Tổng các cửa sổ **không** được coi là tổng các mẫu duy nhất vì có chồng lặp.

### 17.3. Kiểm thử Java nhỏ

~~~java
// Đặt trong phương thức test hoặc JShell phù hợp với
// class CountWindowExample ở phần 7.
var key = new CountWindowExample.Key("T", "S");
var input = java.util.List.of(
        new CountWindowExample.Observation(key, 1, 10),
        new CountWindowExample.Observation(key, 2, 20),
        new CountWindowExample.Observation(key, 3, 30),
        new CountWindowExample.Observation(key, 4, 40),
        new CountWindowExample.Observation(key, 5, 50));

var tumbling = CountWindowExample.tumbling(input, 3, true);
if (tumbling.size() != 2
        || tumbling.get(0).sum() != 60L
        || tumbling.get(0).count() != 3L
        || !tumbling.get(0).complete()
        || tumbling.get(1).sum() != 90L
        || tumbling.get(1).count() != 2L
        || tumbling.get(1).complete()) {
    throw new AssertionError("Wrong tumbling count windows");
}

var rolling = CountWindowExample.rolling(input, 3);
if (rolling.size() != 3
        || rolling.get(0).sum() != 60L
        || rolling.get(1).sum() != 90L
        || rolling.get(2).sum() != 120L) {
    throw new AssertionError("Wrong rolling last-N windows");
}
~~~

Trong triển khai thực nên dùng JUnit và thử thêm ca **nhiều tenant**, event ID trùng, sequence cũ, pause worker, thay số partition, checkpoint thiếu state, partial sau EOF, timeout, và đối soát với cách tính tham chiếu từ một snapshot đã sắp thứ tự. Ví dụ Java trong bài phục vụ minh họa thuật toán; **không** thay thế kiểm thử tích hợp hoặc vòng Content QA chuyên môn sau đó.

## 18. Bài thực hành có đáp án

Một hệ thống nhận các số đo đã được chấp nhận của thiết bị A theo thứ tự:

~~~text
Giá trị: 5, 10, 0, 20, 15, 30, 40
Ordinal: 1,  2, 3,  4,  5,  6,  7
~~~

**Câu hỏi 1.** Với tumbling `N=3`, các cửa sổ đầy có tổng và count nào?

**Đáp án:** `[5,10,0] -> (sum=15,count=3)` và `[20,15,30] -> (sum=65,count=3)`. Giá trị 0 vẫn là một mẫu hợp lệ nên chiếm một vị trí đếm.

**Câu hỏi 2.** Mẫu thứ 7 được xử lý ra sao?

**Đáp án:** Nó mở cửa sổ thứ ba, hiện `(sum=40,count=1)`. Nếu stream còn chạy, phải giữ state chờ. Nếu batch thật sự hết và được phép công bố partial, phát `complete=false`; không được gọi đó là cửa sổ ba mẫu hoàn chỉnh.

**Câu hỏi 3.** Với rolling last-3 và chỉ phát khi đủ ba mẫu, các tổng là gì?

**Đáp án:** `15` (mẫu 1–3), `30` (2–4: 10+0+20), `35` (3–5: 0+20+15), `65` (4–6: 20+15+30), `85` (5–7: 15+30+40). Có **5** kết quả đầy, bằng `7-3+1`.

**Câu hỏi 4.** Nếu một bản retry trùng mẫu có giá trị 10 xuất hiện trước khi đếm, nó có được chiếm ordinal thứ ba không?

**Đáp án:** Không, nếu bài toán là N **phép đo hợp lệ duy nhất**. Dedup theo khóa sự kiện có thẩm quyền trước bước đếm. Nếu mục tiêu là N lần nhận thông điệp thô thì cần nêu rõ một hợp đồng khác.

**Câu hỏi 5.** Nếu mẫu thứ 4 có event time cũ hơn mẫu thứ 2 nhưng đến sau, cửa sổ được xác định theo thứ tự nào?

**Đáp án:** Phụ thuộc hợp đồng. Nếu theo **thứ tự nguồn/chấp nhận**, mẫu thứ 4 vẫn là ordinal 4. Nếu theo **event time**, phải có thứ tự toàn phần, đệm/reorder và chính sách dữ liệu muộn; không thể gắn nó vào một cửa sổ đã phát mà không tính đến dịch ranh giới.

**Câu hỏi 6.** Thiết bị A gửi 100 mẫu mỗi phút còn thiết bị B gửi một mẫu mỗi giờ. Với `N=100`, có thể cam kết cả hai đều ra kết quả mỗi phút không?

**Đáp án:** Không. Count window phụ thuộc tốc độ event. Muốn deadline thời gian, dùng time window hoặc hybrid có kết quả partial và timer được định nghĩa.

**Câu hỏi 7.** Hai worker xử lý cùng thiết bị và mỗi worker bắt đầu đếm từ ordinal 1. Kết quả có đảm bảo đúng không?

**Đáp án:** Không. Cần một thứ tự/owner theo khóa, chuyển state/checkpoint đúng khi rebalance hoặc tầng ordering/gộp có thẩm quyền; chỉ chia đều số mẫu không đủ bảo toàn ranh giới.

**Câu hỏi 8.** Vì sao lưu mỗi `sum` trong checkpoint không đủ để khôi phục tumbling count window?

**Đáp án:** Không biết đã có bao nhiêu mẫu, chỉ số cửa sổ và vị trí nguồn nào đã được chấp nhận. Cần ít nhất count/ordinal cùng trạng thái và cursor phù hợp; rolling còn cần giá trị mẫu cũ để trượt.

**Câu hỏi 9.** Với hopping `N=4,H=2`, mẫu thứ 3 có thể thuộc mấy cửa sổ?

**Đáp án:** Nó thuộc `[1,2,3,4]` và `[3,4,5,6]`, tức **hai** cửa sổ theo quy tắc này. Vì có chồng lặp, tổng của các cửa sổ không là tổng event duy nhất.

## 19. Checklist chọn cửa sổ và xác minh giới hạn

Trước khi đưa count window vào sản xuất, hãy trả lời rõ:

- **Đơn vị đếm:** thông điệp vật lý, event đã dedup, phép đo hợp lệ, hay bản trạng thái thực thể?
- **Khóa:** cửa sổ theo tenant, thiết bị, tài khoản hay trên toàn nguồn?
- **Thứ tự:** dùng source sequence, partition offset hay event-time order? Xử lý tie/reorder ra sao?
- **Cấu hình:** N, H, tumbling/rolling/hopping và điều kiện phát kết quả đầy/partial?
- **Ranh giới:** reset khi EOF, phiên, session timeout hay không bao giờ reset?
- **Dữ liệu muộn:** nhận ở cuối theo thứ tự nguồn, reorder có giới hạn, hay backfill/version?
- **Bản cập nhật:** sửa/xóa có thay vị trí mẫu cũ, thêm phần tử mới, hay không được phép?
- **State:** cần `sum/count`, deque N mẫu, dedup ID, TTL và hạn mức số khóa?
- **Khôi phục:** checkpoint có đủ count, ordinal, buffer, source positions và sink commit?
- **Phân tán:** ownership theo khóa, rebalance và global ordering có được chốt?
- **Tài nguyên:** queue/backpressure, hot key, memory và dữ liệu không đến đủ N được quan sát ra sao?
- **Đối soát:** có test đổi batch size/worker count, replay, duplicate, out-of-order và partial không?

**Kết luận:** **Cửa sổ theo số lượng bản ghi** có ý nghĩa khi cần phân tích **N mẫu theo một thứ tự đã xác định**, không phải khi cần đại diện cho một khoảng thời gian. Tumbling dùng các nhóm N phần tử không chồng, rolling luôn xét N phần tử gần nhất, và hopping tách kích thước khỏi bước nhảy. Trong pipeline DATA_PROCESSING, tính đúng phụ thuộc việc chốt **bản ghi nào được đếm, khóa nào sở hữu thứ tự, xử lý phần dư, retry, late event, state và checkpoint**. Khi hiểu giới hạn đó, ta mới chọn count window phù hợp và bảo toàn kết quả qua Java Collections/Stream API, batch, streaming hoặc xử lý phân tán.
