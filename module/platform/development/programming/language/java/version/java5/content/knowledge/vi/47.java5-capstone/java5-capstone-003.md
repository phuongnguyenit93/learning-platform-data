# Mô hình hóa trạng thái nghiệp vụ bằng enum và EnumMap

## 1. Bài toán: trạng thái đơn hàng có quy tắc

Một đơn hàng thường đi qua các trạng thái như mới tạo, đã xác nhận, đang xử lý, đã giao cho đơn vị vận chuyển và đã giao thành công. Một số đơn hàng có thể bị hủy trước khi xử lý. Trạng thái hiện tại quyết định hành động nào được phép tiếp theo.

Nếu lưu trạng thái bằng chuỗi tùy ý, code dễ gặp lỗi chính tả, so sánh không nhất quán và điều kiện chuyển trạng thái rải rác ở nhiều nơi. Nếu dùng số nguyên tự quy ước, ý nghĩa của từng giá trị khó đọc và có nguy cơ nhầm lẫn khi thay đổi thứ tự.

Java 5 đưa vào enum, EnumSet và EnumMap. Đây là các công cụ phù hợp để mô hình hóa một tập trạng thái hữu hạn:

- **enum** xác định các trạng thái hợp lệ của domain.
- **EnumSet** biểu diễn tập trạng thái có thể chuyển tới.
- **EnumMap** ánh xạ trạng thái sang dữ liệu liên quan, chẳng hạn tập chuyển tiếp hoặc số lượng đơn hàng.

Bài thực hành xây dựng một workflow đơn hàng nhỏ. Mục tiêu là giữ quy tắc chuyển trạng thái tập trung, kiểm tra mọi chuyển đổi, cập nhật thống kê nhất quán và cung cấp snapshot an toàn cho thành phần đọc.

## 2. Xác định vòng đời và quy tắc chuyển trạng thái

Trước khi viết enum, cần xác định rõ vòng đời nghiệp vụ. Ví dụ trong bài:

| Trạng thái hiện tại | Trạng thái tiếp theo hợp lệ | Ý nghĩa |
| --- | --- | --- |
| CREATED | CONFIRMED, CANCELLED | Đơn hàng vừa được tạo; có thể xác nhận hoặc hủy |
| CONFIRMED | PROCESSING, CANCELLED | Đã xác nhận; bắt đầu xử lý hoặc hủy trước khi xử lý |
| PROCESSING | SHIPPED | Đang chuẩn bị; chuyển sang vận chuyển |
| SHIPPED | DELIVERED | Đơn vị vận chuyển đã nhận hàng; chờ giao thành công |
| DELIVERED | Không có | Trạng thái kết thúc |
| CANCELLED | Không có | Trạng thái kết thúc |

Quy tắc nghiệp vụ được thể hiện bằng sơ đồ:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> CONFIRMED
    CREATED --> CANCELLED
    CONFIRMED --> PROCESSING
    CONFIRMED --> CANCELLED
    PROCESSING --> SHIPPED
    SHIPPED --> DELIVERED
    DELIVERED --> [*]
    CANCELLED --> [*]
```

Đây là một workflow minh họa. Hệ thống thực tế có thể có thêm trạng thái chờ thanh toán, hoàn tiền, giao thất bại hoặc trả hàng. Mỗi trạng thái mới cần có định nghĩa, điều kiện vào/ra và quy tắc chuyển tiếp được nghiệp vụ xác nhận.

Không cho phép chuyển từ DELIVERED về PROCESSING hoặc từ CANCELLED sang CONFIRMED chỉ vì một API kỹ thuật có thể gán enum bất kỳ. State machine phải bảo vệ invariant của domain.

## 3. Khai báo enum cho trạng thái nghiệp vụ

Enum biểu diễn tập giá trị cố định tại thời điểm biên dịch. Mỗi hằng enum là một instance duy nhất của enum type trong class loader đã định nghĩa type đó và có thể chứa field, constructor, method như một kiểu Java bình thường.

```java
public enum OrderState {
    CREATED("created", false),
    CONFIRMED("confirmed", false),
    PROCESSING("processing", false),
    SHIPPED("shipped", false),
    DELIVERED("delivered", true),
    CANCELLED("cancelled", true);

    private final String code;
    private final boolean terminal;

    OrderState(String code, boolean terminal) {
        this.code = code;
        this.terminal = terminal;
    }

    public String getCode() {
        return code;
    }

    public boolean isTerminal() {
        return terminal;
    }

    public static OrderState fromCode(String code) {
        if (code == null) {
            throw new IllegalArgumentException(
                    "Order state code must not be null");
        }

        for (OrderState state : values()) {
            if (state.code.equals(code)) {
                return state;
            }
        }

        throw new IllegalArgumentException(
                "Unknown order state code: " + code);
    }
}
```

Enum ở đây cung cấp ba thông tin:

- Tên hằng như CREATED hoặc SHIPPED dùng trong code.
- Mã nghiệp vụ ổn định như created hoặc shipped để trao đổi với hệ thống lưu trữ.
- Cờ terminal cho biết trạng thái đã kết thúc vòng đời hay chưa.

Constructor của enum không được gọi trực tiếp từ bên ngoài. Các hằng được tạo khi enum được khởi tạo và được dùng lại trong mọi nơi tham chiếu tới cùng enum type trong defining class loader.

### 3.1. Vì sao không dùng ordinal làm mã lưu trữ?

Mỗi enum có phương thức ordinal() trả về vị trí khai báo bắt đầu từ 0. Giá trị này hữu ích cho một số thao tác nội bộ nhưng không phải mã nghiệp vụ ổn định.

Nếu lưu ordinal vào database, việc chèn một hằng mới vào giữa danh sách có thể khiến các bản ghi cũ được diễn giải thành trạng thái khác. Thứ tự khai báo cũng không nên trở thành hợp đồng dữ liệu.

Hãy lưu mã rõ ràng như created, confirmed hoặc shipped. Mã này có thể được giữ ổn định ngay cả khi tên hằng Java được đổi trong một lần refactor.

### 3.2. Enum phù hợp với tập giá trị đóng

Enum phù hợp khi các giá trị được xác định bởi domain và thay đổi có kiểm soát qua phiên bản phần mềm. Nó không phù hợp để biểu diễn dữ liệu có thể được người dùng tự thêm tùy ý trong runtime, ví dụ tên nhãn do quản trị viên tạo.

Nếu hệ thống nhận một mã trạng thái mới từ dịch vụ bên ngoài mà phiên bản ứng dụng chưa biết, cần có chính sách tương thích: từ chối, cách ly bản ghi, giữ mã thô để xử lý sau hoặc nâng cấp ứng dụng. Không âm thầm ép mã lạ thành một trạng thái khác.

## 4. EnumSet: tập hợp các trạng thái có thể chuyển tới

EnumSet là một Set chuyên biệt cho enum. Nó chỉ chứa hằng thuộc cùng một enum type và phù hợp với tập nhỏ, hữu hạn như các cạnh chuyển trạng thái.

Các factory thường dùng:

| Factory | Mục đích |
| --- | --- |
| noneOf(OrderState.class) | Tạo tập rỗng |
| allOf(OrderState.class) | Tạo tập chứa mọi hằng |
| of(CREATED, CONFIRMED) | Tạo tập từ các hằng cụ thể |
| complementOf(set) | Tạo tập phần bù |
| copyOf(set) | Tạo bản sao từ tập enum |

Ví dụ:

```java
EnumSet<OrderState> cancellableFrom =
        EnumSet.of(
                OrderState.CREATED,
                OrderState.CONFIRMED);

if (cancellableFrom.contains(OrderState.PROCESSING)) {
    System.out.println("Cancellation is allowed");
}
```

EnumSet không nhận null làm phần tử. Nó được tối ưu cho enum và có cách biểu diễn gọn hơn một HashSet tổng quát trong các trường hợp thông thường. Không cần tự xây một tập số nguyên để mô phỏng các trạng thái enum.

Không trả trực tiếp EnumSet nội bộ cho caller nếu caller có thể sửa nó. Nếu cần công bố tập trạng thái, trả bản sao hoặc một view không cho sửa.

## 5. EnumMap: ánh xạ từ trạng thái sang dữ liệu

EnumMap là Map chuyên biệt có key thuộc một enum type. Trong workflow, có thể dùng nó cho hai mục đích:

1. Ánh xạ trạng thái hiện tại sang tập trạng thái tiếp theo được phép.
2. Ánh xạ trạng thái sang số lượng đơn hàng hiện đang ở trạng thái đó.

Khởi tạo bằng class token:

```java
EnumMap<OrderState, Integer> counts =
        new EnumMap<OrderState, Integer>(OrderState.class);

for (OrderState state : OrderState.values()) {
    counts.put(state, Integer.valueOf(0));
}
```

Truyền OrderState.class giúp EnumMap biết key type ngay cả khi map đang rỗng. Constructor nhận một Map khác không thể tự suy ra enum type nếu map nguồn rỗng và không phải EnumMap.

EnumMap không chấp nhận null key. Nó cho phép giá trị null theo hợp đồng Map, nhưng với bộ đếm hoặc bảng chuyển trạng thái nên khởi tạo đầy đủ và tránh dùng null để biểu thị một trạng thái đặc biệt.

Các phần tử được duyệt theo thứ tự tự nhiên của enum, tức thứ tự khai báo hằng. Đây là đặc tính hữu ích khi hiển thị thống kê có thứ tự ổn định.

## 6. Tập trung hóa bảng chuyển trạng thái

Không nên rải các điều kiện if/else về chuyển trạng thái ở mọi controller hoặc service. Bảng chuyển tiếp nên được khởi tạo một lần và chỉ đọc trong quá trình vận hành.

```java
private static final EnumMap<OrderState, EnumSet<OrderState>>
        ALLOWED_TRANSITIONS = createTransitionTable();

private static EnumMap<OrderState, EnumSet<OrderState>>
        createTransitionTable() {
    EnumMap<OrderState, EnumSet<OrderState>> table =
            new EnumMap<OrderState, EnumSet<OrderState>>(
                    OrderState.class);

    for (OrderState state : OrderState.values()) {
        table.put(
                state,
                EnumSet.noneOf(OrderState.class));
    }

    allow(table,
            OrderState.CREATED,
            OrderState.CONFIRMED,
            OrderState.CANCELLED);

    allow(table,
            OrderState.CONFIRMED,
            OrderState.PROCESSING,
            OrderState.CANCELLED);

    allow(table,
            OrderState.PROCESSING,
            OrderState.SHIPPED);

    allow(table,
            OrderState.SHIPPED,
            OrderState.DELIVERED);

    return table;
}

private static void allow(
        EnumMap<OrderState, EnumSet<OrderState>> table,
        OrderState from,
        OrderState... targets) {
    EnumSet<OrderState> allowed = table.get(from);

    for (int i = 0; i < targets.length; i++) {
        allowed.add(targets[i]);
    }
}
```

Mỗi trạng thái đều có một tập đích, kể cả trạng thái kết thúc. DELIVERED và CANCELLED có tập rỗng, nên không có chuyển tiếp hợp lệ.

Varargs được dùng để khai báo một hoặc nhiều đích trong một lời gọi. Đây là cú pháp Java 5. Bảng chỉ được giữ private; không trả EnumSet nội bộ ra bên ngoài vì caller có thể sửa quy tắc workflow.

### 6.1. Kiểm tra chuyển trạng thái

Quy tắc kiểm tra rất ngắn:

```java
private static boolean canTransition(
        OrderState current,
        OrderState target) {
    if (current == null || target == null) {
        return false;
    }

    EnumSet<OrderState> allowed =
            ALLOWED_TRANSITIONS.get(current);
    return allowed.contains(target);
}
```

Phương thức này chỉ kiểm tra cạnh chuyển trạng thái. Các điều kiện nghiệp vụ khác như đã thanh toán, đủ tồn kho hoặc có địa chỉ giao hàng cần được xác minh tại domain/service trước khi thực hiện transition.

Không nhầm việc chuyển trạng thái hợp lệ về mặt đồ thị với việc một lệnh nghiệp vụ đã đủ điều kiện thực hiện. Ví dụ CONFIRMED có thể chuyển sang PROCESSING theo state machine, nhưng service vẫn phải kiểm tra tồn kho và các điều kiện fulfillment.

## 7. Thiết kế aggregate Order

Một Order giữ định danh, trạng thái hiện tại và phiên bản thay đổi. Trạng thái chỉ được thay đổi thông qua workflow service để bảo vệ các quy tắc chuyển tiếp và bộ đếm.

Ví dụ mô hình:

```java
private static final class Order {
    private final String id;
    private OrderState state;
    private long version;

    private Order(String id) {
        this.id = id;
        this.state = OrderState.CREATED;
        this.version = 0L;
    }
}
```

Các field không được công bố trực tiếp. Order là aggregate nội bộ của ví dụ; code bên ngoài không thể tự gán trạng thái để bỏ qua workflow.

Version tăng sau mỗi chuyển trạng thái thành công. Trong ứng dụng lưu trữ lâu dài, version có thể được dùng làm optimistic locking token. Ví dụ cập nhật database có điều kiện theo id và version hiện tại; nếu không cập nhật được dòng nào thì một transaction khác đã thay đổi đơn hàng.

## 8. Snapshot bất biến để đọc trạng thái

Không nên trả trực tiếp object Order mutable hoặc map đếm nội bộ cho caller. Một snapshot chỉ chứa dữ liệu cần hiển thị:

```java
public static final class OrderSnapshot {
    private final String id;
    private final OrderState state;
    private final long version;

    private OrderSnapshot(
            String id,
            OrderState state,
            long version) {
        this.id = id;
        this.state = state;
        this.version = version;
    }

    public String getId() {
        return id;
    }

    public OrderState getState() {
        return state;
    }

    public String getStateCode() {
        return state.getCode();
    }

    public long getVersion() {
        return version;
    }
}
```

Snapshot dùng field final và không cung cấp setter. Caller có thể giữ snapshot mà không làm thay đổi aggregate.

Khi trả thống kê, workflow service cũng tạo một EnumMap mới rồi bọc bằng Collections.unmodifiableMap. View không sửa được và không trỏ vào map nội bộ đang được service cập nhật.

## 9. Xây dựng OrderWorkflow bằng EnumMap

Ví dụ hoàn chỉnh dưới đây dùng Java 5 syntax. Workflow service quản lý đơn hàng trong bộ nhớ, bảng chuyển tiếp và số lượng đơn theo từng trạng thái.

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.HashMap;
import java.util.Map;

public final class OrderWorkflow {

    public enum OrderState {
        CREATED("created", false),
        CONFIRMED("confirmed", false),
        PROCESSING("processing", false),
        SHIPPED("shipped", false),
        DELIVERED("delivered", true),
        CANCELLED("cancelled", true);

        private final String code;
        private final boolean terminal;

        OrderState(String code, boolean terminal) {
            this.code = code;
            this.terminal = terminal;
        }

        public String getCode() {
            return code;
        }

        public boolean isTerminal() {
            return terminal;
        }

        public static OrderState fromCode(String code) {
            if (code == null) {
                throw new IllegalArgumentException(
                        "State code must not be null");
            }
            for (OrderState state : values()) {
                if (state.code.equals(code)) {
                    return state;
                }
            }
            throw new IllegalArgumentException(
                    "Unknown state code: " + code);
        }
    }

    public static final class OrderSnapshot {
        private final String id;
        private final OrderState state;
        private final long version;

        private OrderSnapshot(
                String id,
                OrderState state,
                long version) {
            this.id = id;
            this.state = state;
            this.version = version;
        }

        public String getId() {
            return id;
        }

        public OrderState getState() {
            return state;
        }

        public String getStateCode() {
            return state.getCode();
        }

        public long getVersion() {
            return version;
        }
    }

    private static final class Order {
        private final String id;
        private OrderState state;
        private long version;

        private Order(String id) {
            this.id = id;
            this.state = OrderState.CREATED;
            this.version = 0L;
        }
    }

    private static final EnumMap<OrderState, EnumSet<OrderState>>
            ALLOWED_TRANSITIONS = createTransitionTable();

    private final Map<String, Order> orders =
            new HashMap<String, Order>();

    private final EnumMap<OrderState, Long> counts =
            new EnumMap<OrderState, Long>(OrderState.class);

    public OrderWorkflow() {
        for (OrderState state : OrderState.values()) {
            counts.put(state, Long.valueOf(0L));
        }
    }

    private static EnumMap<OrderState, EnumSet<OrderState>>
            createTransitionTable() {
        EnumMap<OrderState, EnumSet<OrderState>> table =
                new EnumMap<OrderState, EnumSet<OrderState>>(
                        OrderState.class);

        for (OrderState state : OrderState.values()) {
            table.put(
                    state,
                    EnumSet.noneOf(OrderState.class));
        }

        allow(table, OrderState.CREATED,
                OrderState.CONFIRMED, OrderState.CANCELLED);
        allow(table, OrderState.CONFIRMED,
                OrderState.PROCESSING, OrderState.CANCELLED);
        allow(table, OrderState.PROCESSING,
                OrderState.SHIPPED);
        allow(table, OrderState.SHIPPED,
                OrderState.DELIVERED);

        return table;
    }

    private static void allow(
            EnumMap<OrderState, EnumSet<OrderState>> table,
            OrderState from,
            OrderState... targets) {
        EnumSet<OrderState> allowed = table.get(from);
        for (int i = 0; i < targets.length; i++) {
            allowed.add(targets[i]);
        }
    }

    public synchronized void createOrder(String rawId) {
        if (rawId == null || rawId.trim().length() == 0) {
            throw new IllegalArgumentException(
                    "Order id must not be empty");
        }

        String id = rawId.trim();
        if (orders.containsKey(id)) {
            throw new IllegalArgumentException(
                    "Order already exists: " + id);
        }

        Order order = new Order(id);
        orders.put(id, order);
        increment(OrderState.CREATED);
        verifyCounts();
    }

    public synchronized boolean transitionOrder(
            String id,
            OrderState target) {
        if (target == null) {
            throw new IllegalArgumentException(
                    "Target state must not be null");
        }

        Order order = orders.get(id);
        if (order == null) {
            throw new IllegalArgumentException(
                    "Order not found: " + id);
        }

        OrderState current = order.state;

        // Lệnh lặp lại cùng trạng thái là no-op để hỗ trợ retry an toàn.
        if (current == target) {
            return false;
        }

        EnumSet<OrderState> allowed =
                ALLOWED_TRANSITIONS.get(current);
        if (!allowed.contains(target)) {
            throw new IllegalStateException(
                    "Transition is not allowed: "
                    + current + " -> " + target);
        }

        decrement(current);
        increment(target);
        order.state = target;
        order.version++;

        verifyCounts();
        return true;
    }

    public synchronized OrderSnapshot getOrderSnapshot(String id) {
        Order order = orders.get(id);
        if (order == null) {
            throw new IllegalArgumentException(
                    "Order not found: " + id);
        }

        return new OrderSnapshot(
                order.id,
                order.state,
                order.version);
    }

    public synchronized Map<OrderState, Long> getCountsSnapshot() {
        EnumMap<OrderState, Long> copy =
                new EnumMap<OrderState, Long>(OrderState.class);
        copy.putAll(counts);
        return Collections.unmodifiableMap(copy);
    }

    private void increment(OrderState state) {
        Long current = counts.get(state);
        counts.put(
                state,
                Long.valueOf(current.longValue() + 1L));
    }

    private void decrement(OrderState state) {
        Long current = counts.get(state);
        if (current == null || current.longValue() <= 0L) {
            throw new IllegalStateException(
                    "Invalid state count for " + state);
        }
        counts.put(
                state,
                Long.valueOf(current.longValue() - 1L));
    }

    private void verifyCounts() {
        long total = 0L;
        for (OrderState state : OrderState.values()) {
            Long count = counts.get(state);
            if (count == null || count.longValue() < 0L) {
                throw new IllegalStateException(
                        "Invalid count for " + state);
            }
            total += count.longValue();
        }

        if (total != orders.size()) {
            throw new IllegalStateException(
                    "State counts do not match order registry");
        }
    }

    public static void main(String[] args) {
        OrderWorkflow workflow = new OrderWorkflow();

        workflow.createOrder("ORD-1001");
        workflow.createOrder("ORD-1002");

        workflow.transitionOrder(
                "ORD-1001", OrderState.CONFIRMED);
        workflow.transitionOrder(
                "ORD-1001", OrderState.PROCESSING);
        workflow.transitionOrder(
                "ORD-1001", OrderState.SHIPPED);

        workflow.transitionOrder(
                "ORD-1002", OrderState.CANCELLED);

        OrderSnapshot order =
                workflow.getOrderSnapshot("ORD-1001");
        System.out.println(
                order.getId() + " -> "
                + order.getStateCode()
                + ", version=" + order.getVersion());

        Map<OrderState, Long> counts =
                workflow.getCountsSnapshot();
        for (OrderState state : OrderState.values()) {
            System.out.println(
                    state + ": " + counts.get(state));
        }
    }
}
```

Ví dụ gom enum, state machine, aggregate, snapshot và thống kê vào một class để dễ chạy thử. Trong ứng dụng thực tế, có thể tách OrderState, Order, OrderWorkflow và OrderSnapshot thành các file riêng theo cấu trúc package.

## 10. Phân tích cách EnumMap phối hợp với state machine

Workflow có hai EnumMap với vai trò khác nhau:

| Map | Key | Value | Mục đích |
| --- | --- | --- | --- |
| ALLOWED_TRANSITIONS | OrderState | EnumSet<OrderState> | Các trạng thái được phép chuyển tới |
| counts | OrderState | Long | Số đơn hàng hiện có ở trạng thái đó |

Bảng chuyển trạng thái là cấu hình chỉ đọc sau khi khởi tạo. Map counts là dữ liệu thay đổi theo từng đơn hàng.

Khi chuyển trạng thái thành công, service thực hiện trong cùng vùng đồng bộ:

1. Đọc trạng thái hiện tại.
2. Kiểm tra trạng thái đích có nằm trong EnumSet cho phép hay không.
3. Giảm số lượng của trạng thái cũ.
4. Tăng số lượng của trạng thái mới.
5. Cập nhật trạng thái và version của Order.
6. Kiểm tra invariant tổng số đơn hàng.

Các bước này nằm trong method synchronized để thread khác không quan sát một nửa cập nhật. Trong ví dụ in-memory, cùng một monitor bảo vệ registry, trạng thái đơn hàng và counts.

## 11. Vì sao EnumMap phù hợp hơn HashMap ở đây?

HashMap có thể dùng enum làm key, nhưng EnumMap thể hiện rõ ý định rằng key thuộc một enum type cố định.

| Tiêu chí | EnumMap | HashMap |
| --- | --- | --- |
| Key | Một enum type duy nhất | Nhiều kiểu key tùy generic |
| Thứ tự duyệt | Theo thứ tự khai báo enum | Không cam kết thứ tự |
| Null key | Không cho phép | Cho phép một null key |
| Cách biểu diễn | Tối ưu riêng cho enum | Cấu trúc hash tổng quát |
| Khởi tạo map rỗng | Truyền enum class token | Không cần class token |

Với bảng chuyển trạng thái và thống kê theo enum, EnumMap giúp code tự mô tả và dễ đọc hơn. HashMap vẫn phù hợp cho registry đơn hàng theo ID vì ID là chuỗi động, không phải enum.

Không dùng EnumMap cho mọi Map trong ứng dụng. Hãy chọn theo kiểu key và ngữ nghĩa dữ liệu.

## 12. EnumSet so với List hoặc Set tổng quát

EnumSet phù hợp cho tập trạng thái vì:

- Mọi phần tử đều thuộc cùng một enum.
- Không có phần tử trùng.
- Kiểm tra contains diễn đạt trực tiếp câu hỏi một transition có được phép không.
- Không cần so sánh chuỗi hoặc số nguyên tự quy ước.

Không dùng List<OrderState> cho bảng transition nếu nghiệp vụ cần tập hợp không trùng. List có thể chứa cùng một đích nhiều lần và không diễn đạt rõ ngữ nghĩa membership.

Nếu cần thứ tự nghiệp vụ riêng, hãy mô hình hóa thứ tự đó thành quy tắc tường minh. Thứ tự enum declaration chỉ là thứ tự khai báo, không tự động là thứ tự workflow.

## 13. Đồng bộ và an toàn khi nhiều thread truy cập

EnumMap và EnumSet không được đồng bộ hóa tự động. Nếu nhiều thread cùng sửa một map, ứng dụng phải tự bảo vệ truy cập.

Trong ví dụ:

- Các method public đọc/ghi trạng thái của OrderWorkflow đều synchronized.
- Order là class private, không bị thay đổi trực tiếp từ bên ngoài.
- Bảng ALLOWED_TRANSITIONS là cấu hình private, chỉ đọc sau static initialization.
- Snapshot thống kê được sao chép trong lock rồi trả về dạng unmodifiable.

Không trả EnumMap nội bộ cho caller. Nếu caller giữ reference đó, caller có thể quan sát dữ liệu đang thay đổi hoặc sửa counts ngoài ý muốn.

Với workload lớn, một lock duy nhất có thể làm giảm throughput. Khi đó, có thể phân vùng theo aggregate hoặc dùng transaction/database để bảo vệ invariant. Không bỏ synchronized khỏi ví dụ nếu chưa thay thế bằng một cơ chế đồng bộ có chứng minh rõ ràng.

### 13.1. Ranh giới của ví dụ in-memory

Synchronized chỉ phối hợp các thread trong cùng một instance và cùng JVM. Nó không bảo vệ hai application instance chạy ở hai process hoặc hai node khác nhau.

Trong hệ thống phân tán:

- Đọc trạng thái từ nguồn dữ liệu có thẩm quyền.
- Kiểm tra transition và cập nhật trong một transaction.
- Dùng optimistic locking/version hoặc cơ chế khóa phù hợp.
- Cập nhật trạng thái và bản ghi lịch sử trong cùng transaction.
- Phát domain event qua transactional outbox nếu cần chuyển sự kiện ra broker.

Không xem EnumMap trong một JVM là kho trạng thái phân tán hoặc nguồn dữ liệu bền vững.

## 14. Idempotency và xử lý lệnh gửi lặp

Ví dụ trả về false khi target giống trạng thái hiện tại. Đây là cách xử lý lệnh lặp đơn giản: yêu cầu chuyển CREATED sang CREATED không làm tăng version hoặc thay đổi counts.

Tuy nhiên, cùng trạng thái đích không đủ để nhận diện mọi request trùng. Trong API thực tế, một command có thể cần idempotency key, request ID hoặc event ID. Nếu cùng một lệnh được gửi lại sau timeout, service cần biết đó là retry của thao tác cũ hay một yêu cầu nghiệp vụ mới.

Không tự động coi mọi transition lặp là thành công trong mọi domain. Có hệ thống cần trả lỗi khi client gửi lệnh không hợp lệ; chính sách no-op trong ví dụ là một lựa chọn thiết kế cần được ghi rõ.

## 15. Lưu trạng thái enum vào database hoặc message

Khi lưu trữ, dùng mã ổn định được định nghĩa trong enum:

```java
String stateCode = orderSnapshot.getStateCode();

OrderWorkflow.OrderState restored =
        OrderWorkflow.OrderState.fromCode(stateCode);
```

Tránh lưu ordinal. Tránh phụ thuộc vào toString() nếu chưa override và chưa coi nó là hợp đồng dữ liệu; mặc định toString() thường trả tên hằng nhưng không nên dùng như mã tích hợp ổn định.

Nếu database hoặc message chứa mã chưa được phiên bản ứng dụng nhận biết, fromCode sẽ từ chối. Ở production, cần quy trình migration và tương thích phiên bản rõ ràng:

- Triển khai consumer hiểu mã mới trước khi producer phát mã mới.
- Giữ mapping cho mã cũ trong giai đoạn chuyển đổi.
- Không gộp mã không nhận biết vào một trạng thái hợp lệ tùy tiện.
- Ghi nhận bản ghi không tương thích để xử lý và khôi phục.

## 16. Tách state, command và event

Ba khái niệm thường bị trộn:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| State | Trạng thái hiện tại của aggregate | SHIPPED |
| Command | Yêu cầu thực hiện hành động | ShipOrder |
| Event | Điều đã xảy ra | OrderShipped |

Enum OrderState mô hình hóa state. Nó không nên chứa tất cả command hoặc event chỉ vì các tên đó có liên quan đến vòng đời đơn hàng.

Ví dụ, ShipOrder là yêu cầu; OrderShipped là sự kiện sau khi việc chuyển trạng thái đã thành công; SHIPPED là trạng thái hiện tại mà aggregate đang giữ.

Tách ba khái niệm giúp xử lý retry, audit, message delivery và lịch sử trạng thái rõ ràng hơn.

## 17. Mở rộng quy tắc bằng guard nghiệp vụ

Bảng EnumMap/EnumSet chỉ mô tả các cạnh chuyển trạng thái. Một số transition cần thêm điều kiện:

| Transition | Guard có thể cần |
| --- | --- |
| CREATED -> CONFIRMED | Địa chỉ hợp lệ, giỏ hàng còn hiệu lực |
| CONFIRMED -> PROCESSING | Thanh toán đã được xác nhận, đủ tồn kho |
| PROCESSING -> SHIPPED | Đóng gói xong, có mã vận đơn |
| SHIPPED -> DELIVERED | Có xác nhận giao hàng từ đơn vị vận chuyển |

Nên tách kiểm tra guard khỏi cấu trúc tập trạng thái. Một cách triển khai là service kiểm tra dữ liệu và quyền, sau đó mới yêu cầu aggregate transition. Không nhét truy vấn database, gọi payment gateway hoặc gọi mạng vào EnumMap hay enum constructor.

Khi guard thất bại, trạng thái không được thay đổi và counts phải giữ nguyên. Nếu thao tác gồm nhiều hệ thống bên ngoài, cần quy trình orchestration hoặc saga phù hợp; cập nhật một enum trong bộ nhớ không thể tạo transaction phân tán.

## 18. Kiểm thử state machine và EnumMap

Kiểm thử cần xác minh cả transition hợp lệ, transition bị từ chối và invariant thống kê:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Tạo đơn mới | State là CREATED, counts.CREATED tăng 1 |
| CREATED -> CONFIRMED | Thành công, counts hai trạng thái cập nhật đúng |
| CONFIRMED -> PROCESSING | Thành công |
| PROCESSING -> SHIPPED | Thành công |
| SHIPPED -> DELIVERED | Thành công, trạng thái terminal |
| CREATED -> SHIPPED | Bị từ chối |
| DELIVERED -> PROCESSING | Bị từ chối |
| CANCELLED -> CONFIRMED | Bị từ chối |
| Lặp lại target đang có | No-op theo chính sách của ví dụ |
| ID trùng | Bị từ chối |
| ID rỗng hoặc target null | Bị từ chối |
| Snapshot counts bị caller sửa | UnsupportedOperationException |

Một số invariant nên kiểm tra:

- Mọi Order luôn có đúng một trạng thái.
- Không có count âm.
- Tổng counts bằng tổng số Order được quản lý.
- Transition không hợp lệ không làm thay đổi state, version hoặc counts.
- Trạng thái terminal không có đích chuyển tiếp.
- Bảng chuyển trạng thái không bị sửa bởi code bên ngoài.

Với test đồng thời, nhiều thread có thể gửi transition cho cùng một order. Kết quả phải tương ứng với một thứ tự tuần tự hợp lệ; không được làm mất hoặc nhân đôi counts. Trong hệ thống dùng database, cần test transaction và optimistic locking ở tầng persistence nữa.

## 19. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Lưu trạng thái bằng chuỗi tùy ý | Lỗi chính tả và giá trị không hợp lệ | Dùng enum cho tập trạng thái đóng |
| Lưu ordinal vào database | Đổi thứ tự enum có thể làm sai dữ liệu cũ | Dùng mã ổn định tường minh |
| Rải if/else transition khắp code | Quy tắc không nhất quán | Tập trung bảng chuyển trạng thái |
| Dùng HashMap dù key luôn là enum | Ý định domain kém rõ và thứ tự không ổn định | Dùng EnumMap |
| Dùng List cho tập đích | Có thể chứa phần tử trùng | Dùng EnumSet |
| Quên khởi tạo entry cho trạng thái kết thúc | get() có thể trả null | Khởi tạo EnumSet rỗng cho mọi enum constant |
| Trả EnumSet nội bộ ra ngoài | Caller có thể sửa state machine | Giữ private hoặc trả bản sao |
| Trả EnumMap counts nội bộ | Caller có thể sửa số liệu | Trả defensive copy không sửa được |
| Coi EnumMap thread-safe | Race condition khi cập nhật đồng thời | Đồng bộ hoặc dùng cơ chế concurrency phù hợp |
| Chỉ kiểm tra transition mà bỏ guard nghiệp vụ | Có thể chuyển trạng thái khi chưa đủ điều kiện | Kiểm tra guard trước khi cập nhật |
| Coi synchronized là khóa phân tán | Hai JVM vẫn có thể cập nhật cạnh tranh | Dùng transaction/version ở persistence |
| Coi notification là event bền vững | Có thể mất sự kiện khi tiến trình dừng | Dùng outbox/event broker khi cần delivery bền vững |
| Thêm enum constant mà không migration dữ liệu | Consumer cũ có thể không hiểu mã mới | Quản lý schema và compatibility theo phiên bản |

## 20. Bài tập thực hành

1. Bổ sung trạng thái RETURN_REQUESTED và RETURNED. Xác định rõ transition từ DELIVERED và điều kiện kết thúc.
2. Thêm trạng thái PAYMENT_PENDING trước CONFIRMED. Cập nhật bảng chuyển tiếp và test các cạnh mới.
3. Viết method trả về danh sách trạng thái tiếp theo được phép dưới dạng defensive copy.
4. Thêm trường thời điểm chuyển trạng thái gần nhất vào OrderSnapshot.
5. Thêm command ID để phân biệt retry với yêu cầu mới.
6. Viết test bảo đảm transition bị từ chối không làm thay đổi counts hoặc version.
7. Lưu state code vào database giả lập rồi khôi phục bằng fromCode.
8. Mô tả cách dùng optimistic locking nếu hai node cùng cập nhật một đơn hàng.
9. Thêm guard thanh toán trước transition CONFIRMED -> PROCESSING.
10. Thiết kế event OrderShipped sau khi transaction chuyển trạng thái commit thành công.

## 21. Nguyên tắc áp dụng trong Java hiện đại

- Dùng enum cho tập trạng thái nghiệp vụ hữu hạn và có tên rõ nghĩa.
- Dùng EnumSet để mô tả các trạng thái đích hợp lệ.
- Dùng EnumMap để ánh xạ enum sang quy tắc hoặc số liệu theo trạng thái.
- Khởi tạo EnumMap rỗng bằng enum class token và khởi tạo entry cho mọi trạng thái.
- Không dùng ordinal làm mã lưu trữ hoặc giao tiếp.
- Giữ bảng chuyển tiếp private; không cho caller sửa tập EnumSet nội bộ.
- Bảo vệ cập nhật state và counts trong cùng một vùng đồng bộ hoặc transaction.
- Trả snapshot bất biến hoặc defensive copy cho thành phần đọc.
- Phân biệt state, command, event và guard nghiệp vụ.
- Dùng transaction/version ở persistence khi có nhiều process hoặc node.
- Quản lý mã enum và migration để tương thích dữ liệu qua các phiên bản.
- Chỉ dùng API Java 5 còn hữu ích trong JDK hiện đại; không đưa cơ chế lỗi thời vào thiết kế.

## Tài liệu tham khảo

- [Java SE 25 API – Enum](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Enum.html) — nền tảng của enum.
- [Java SE 25 API – EnumSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html) — tập hợp chuyên biệt cho enum.
- [Java SE 25 API – EnumMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html) — ánh xạ key enum sang value.
- [Java SE 25 API – Collections.unmodifiableMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html) — tạo view map không cho sửa.
- [Java Language Specification – Enum Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9) — quy tắc khai báo và sử dụng enum.
