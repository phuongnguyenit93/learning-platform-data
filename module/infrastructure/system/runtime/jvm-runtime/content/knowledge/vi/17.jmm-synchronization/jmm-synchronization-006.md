# `final` field, tính bất biến và xuất bản đối tượng an toàn

Từ khóa `final` giúp Java biểu diễn những giá trị không được gán lại sau khi đã khởi tạo. Với field, `final` còn có ý nghĩa đặc biệt trong Java Memory Model (JMM): nếu object được xây dựng đúng cách, thread khác có thể nhìn thấy giá trị đã thiết lập cho các `final` fields ngay cả trong một số tình huống reference được chia sẻ mà không có cơ chế đồng bộ thông thường.

Tuy nhiên, `final` không tự biến toàn bộ object graph thành bất biến và cũng không thay thế mọi quy tắc safe publication. Một reference `final` có thể trỏ đến một `List` vẫn bị sửa; các field không-final vẫn cần được công bố và đồng bộ đúng cách; và nếu `this` thoát khỏi constructor quá sớm, bảo đảm đặc biệt của final fields có thể bị phá vỡ.

Bài học này thuộc chương **JMM và đồng bộ** của module RUNTIME_JVM_RUNTIME. Module khám phá cách JVM thực thi bytecode, quản lý bộ nhớ và luồng; ở bài này, trọng tâm là mối liên hệ giữa constructor, final-field semantics, tính bất biến, happens-before và cách công bố object cho thread khác.

Sau bài học, bạn có thể:

- Giải thích `final` field được gán thế nào và JMM bảo đảm gì khi đọc nó.
- Phân biệt final-field semantics với safe publication thông qua happens-before.
- Nhận diện shallow immutability, mutable object được giữ bởi final reference và nhu cầu defensive copy.
- Phát hiện các trường hợp `this` escape trong constructor.
- Chọn `volatile`, `synchronized`, class initialization, thread lifecycle hoặc concurrent utilities để công bố object.
- Giải thích vì sao safe publication không tự bảo vệ các mutation xảy ra sau khi công bố.
- Phân tích double-checked locking và các lỗi visibility thường gặp.
- Thiết kế và kiểm thử object immutable hoặc shared state theo JMM.

## 1. `final` field có hai vai trò

Ở cấp ngôn ngữ, `final` hạn chế việc gán lại biến hoặc field. Ở cấp JMM, final instance fields còn có quy tắc visibility đặc biệt gắn với quá trình xây dựng object.

```java
final class Endpoint {
    private final String host;
    private final int port;

    Endpoint(String host, int port) {
        this.host = host;
        this.port = port;
    }

    String host() {
        return host;
    }

    int port() {
        return port;
    }
}
```

Sau khi constructor gán `host` và `port`, code bên ngoài không thể gán lại hai field này thông qua Java source thông thường. Nếu object được xây dựng đúng cách, JMM còn bảo đảm thread đọc các final fields sẽ thấy giá trị đã được thiết lập trong constructor theo final-field semantics.

Hai khía cạnh cần tách biệt:

- **Quy tắc ngôn ngữ:** field `final` phải được gán đúng theo definite-assignment rules và không được gán lại sau khi đã hoàn tất khởi tạo hợp lệ.
- **Quy tắc bộ nhớ:** JMM định nghĩa một *freeze action* cho final fields khi constructor thiết lập chúng kết thúc; việc đọc final field sau đó có bảo đảm visibility đặc biệt nếu object được xây dựng đúng cách.

## 2. Final-field semantics trong JMM

JMM định nghĩa bảo đảm đặc biệt cho final fields để hỗ trợ object được xây dựng xong rồi chia sẻ. Khi constructor thiết lập final field kết thúc, JVM áp dụng ngữ nghĩa freeze cho field đó. Nếu `this` không thoát ra ngoài trong quá trình xây dựng, thread đọc object đã được tạo đúng cách sẽ thấy giá trị final field đã được constructor gán, ngay cả khi reference được công bố bằng một phép ghi không volatile.

Ví dụ:

```java
final class Snapshot {
    final int version;
    int checksum;

    Snapshot() {
        version = 7;
        checksum = 700;
    }
}

class Holder {
    static Snapshot shared; // Không volatile, không synchronized
}
```

Giả sử thread A thực hiện:

```java
Holder.shared = new Snapshot();
```

và thread B đọc:

```java
Snapshot current = Holder.shared;
if (current != null) {
    System.out.println(current.version);
    System.out.println(current.checksum);
}
```

Nếu thread B quan sát được reference `current`, final-field semantics bảo đảm nó thấy `version == 7`, với điều kiện object được xây dựng đúng cách. Nhưng không có bảo đảm tương tự cho `checksum`, vì đây là field không-final và việc ghi/đọc `Holder.shared` đang có data race.

Ngoài ra, thread B không được bảo đảm sẽ nhìn thấy reference mới ngay lập tức. Final-field semantics không biến phép ghi `Holder.shared` thành volatile và không bảo đảm thời điểm reference được truyền sang thread B.

### 2.1. Hình dung freeze và final-field read

```mermaid
sequenceDiagram
    participant A as Thread A: constructor
    participant H as Shared reference
    participant B as Thread B: reader
    A->>A: Gán final version = 7
    A->>A: Gán non-final checksum = 700
    A->>A: Constructor kết thúc, final-field freeze
    A->>H: Ghi reference (không đồng bộ)
    B->>H: Đọc reference nếu quan sát được
    B->>B: Đọc final version: thấy giá trị đã khởi tạo
    B->>B: Đọc non-final checksum: không có bảo đảm tương tự
```

Sơ đồ mô tả điểm khác nhau giữa final-field semantics và publication thông thường. Nó không phải lịch chạy duy nhất của CPU; JMM định nghĩa kết quả hợp lệ thông qua các quy tắc memory ordering.

### 2.2. Điều kiện: object phải được xây dựng đúng cách

Bảo đảm final fields dựa trên việc constructor không để reference `this` thoát ra ngoài trước khi object hoàn tất. Nếu một thread khác lấy được object trong khi constructor còn chạy, thread đó có thể quan sát trạng thái chưa hoàn chỉnh và final-field guarantee không còn áp dụng theo cách mong đợi.

Một object được xây dựng đúng cách thường cần:

1. Khởi tạo các field bắt buộc trong constructor.
2. Không công bố `this` ra ngoài trước khi constructor hoàn tất.
3. Không để callback hoặc thread khác truy cập object khi trạng thái còn đang được thiết lập.
4. Không sửa final field bằng các cơ chế ngoài quy tắc Java thông thường sau khi construction.

Tránh dùng final-field semantics như lý do để công bố object tùy tiện. Safe publication bằng happens-before vẫn là lựa chọn rõ ràng và tổng quát hơn.

## 3. Final reference không đồng nghĩa object bất biến

`final` trên reference chỉ ngăn gán reference sang object khác. Nó không làm object được tham chiếu trở thành immutable.

```java
final class Team {
    private final List<String> members;

    Team(List<String> members) {
        this.members = members;
    }

    List<String> members() {
        return members;
    }
}
```

Field `members` không thể được gán lại sau constructor, nhưng caller vẫn có thể sửa list ban đầu:

```java
List<String> input = new ArrayList<>();
input.add("An");

Team team = new Team(input);
input.add("Binh");

System.out.println(team.members()); // Có thể thấy cả An và Binh
```

Caller cũng có thể gọi `team.members().clear()` vì accessor trả về reference mutable. `final` không bảo vệ nội dung collection.

### 3.1. Shallow immutability và deep immutability

- **Shallow immutability:** các field reference không thể bị thay thế, nhưng object được tham chiếu vẫn có thể thay đổi.
- **Deep immutability:** trạng thái mà object công khai hoặc phụ thuộc vào không thể bị thay đổi thông qua bất kỳ đường truy cập nào được phép.

Deep immutability khó đạt hơn vì cần xét cả object graph, collection lồng nhau, array, mutable date/time objects, callback và reference được trả về.

### 3.2. Defensive copy khi nhận dữ liệu

Nếu constructor giữ một collection từ caller, hãy tạo bản sao phù hợp:

```java
final class Team {
    private final List<String> members;

    Team(List<String> members) {
        this.members = List.copyOf(members);
    }

    List<String> members() {
        return members;
    }
}
```

`List.copyOf()` tạo list không sửa được thông qua API collection thông thường và tách cấu trúc list khỏi collection đầu vào. Nó không deep-copy từng phần tử. Nếu phần tử là object mutable, caller vẫn có thể thay đổi trạng thái bên trong phần tử đó.

Với array:

```java
final class Digest {
    private final byte[] bytes;

    Digest(byte[] bytes) {
        this.bytes = bytes.clone();
    }

    byte[] bytes() {
        return bytes.clone();
    }
}
```

Sao chép khi nhận ngăn caller sửa array nội bộ qua reference đầu vào; sao chép khi trả về ngăn caller sửa trực tiếp array nội bộ. Với array chứa object mutable, `clone()` chỉ sao chép nông các reference phần tử.

### 3.3. Không trả về mutable internal state

Một class có field `private final` vẫn có thể bị thay đổi từ bên ngoài nếu accessor trả về reference mutable:

```java
final class Settings {
    private final Map<String, String> values;

    Settings(Map<String, String> values) {
        this.values = new HashMap<>(values);
    }

    Map<String, String> values() {
        return values; // Lộ mutable state
    }
}
```

Có thể trả về view không sửa được hoặc bản sao:

```java
Map<String, String> values() {
    return Map.copyOf(values);
}
```

`Map.copyOf()` cũng là bản sao nông. Nếu map chứa value mutable, cần cân nhắc copy từng value hoặc thiết kế value type bất biến.

## 4. Các điều kiện thực tế để thiết kế immutable object

Một immutable value object thường tuân theo các nguyên tắc:

1. Khai báo class `final` hoặc bảo vệ thiết kế kế thừa bằng cách phù hợp để subclass không thay đổi semantics.
2. Khai báo state fields là `private final`.
3. Gán mọi field bắt buộc trong constructor và kiểm tra invariant trước khi constructor kết thúc.
4. Không cung cấp setter hoặc method thay đổi state.
5. Defensive-copy dữ liệu mutable khi nhận vào và khi trả ra.
6. Không để `this` escape trong constructor.
7. Không lưu callback hoặc object ngoài có thể thay đổi trạng thái nội bộ mà không kiểm soát.
8. Dùng kiểu bất biến cho các giá trị lồng nhau khi có thể.

Ví dụ:

```java
public final class ServerConfig {
    private final String host;
    private final int port;
    private final List<String> protocols;

    public ServerConfig(String host, int port, List<String> protocols) {
        this.host = Objects.requireNonNull(host, "host");
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid port");
        }
        this.port = port;
        this.protocols = List.copyOf(protocols);
    }

    public String host() {
        return host;
    }

    public int port() {
        return port;
    }

    public List<String> protocols() {
        return protocols;
    }
}
```

Class này có state được gán một lần, không cung cấp mutation API và sao chép cấu trúc list đầu vào. Nếu phần tử trong `protocols` là `String`, chúng cũng bất biến, nên object graph này dễ duy trì tính bất biến hơn.

### 4.1. Record cũng chỉ bất biến nông

Record components được biểu diễn bằng private final fields, nhưng record không tự deep-copy các giá trị mutable:

```java
record UserProfile(String name, List<String> roles) {}
```

Caller vẫn có thể thay đổi list truyền vào nếu record giữ nguyên reference đó. Có thể dùng compact constructor để sao chép:

```java
record UserProfile(String name, List<String> roles) {
    UserProfile {
        roles = List.copyOf(roles);
    }
}
```

Record phù hợp với data carrier có semantics rõ ràng; việc immutable đến mức nào vẫn phụ thuộc kiểu của từng component và cách constructor/accessor xử lý chúng.

## 5. `this` escape: cách phá vỡ construction safety

`this` escape xảy ra khi constructor đưa reference của object ra ngoài trước khi hoàn tất việc thiết lập state. Một thread khác hoặc callback có thể truy cập object trong lúc một số field vẫn ở giá trị mặc định hoặc trạng thái chưa hợp lệ.

### 5.1. Đưa `this` vào static field

```java
final class RegistryEntry {
    static RegistryEntry latest;

    final int id;
    int state;

    RegistryEntry(int id) {
        latest = this; // Escape quá sớm
        this.id = id;
        this.state = 1;
    }
}
```

Thread khác có thể đọc `RegistryEntry.latest` trước khi constructor hoàn tất. Nó có thể quan sát object chưa hoàn chỉnh. Final-field guarantee cho `id` bị ảnh hưởng vì `this` đã thoát trước khi final field được gán và constructor hoàn tất.

### 5.2. Đăng ký listener trong constructor

```java
final class Subscriber {
    final String name;
    int processed;

    Subscriber(EventBus bus, String name) {
        bus.register(this); // Callback có thể chạy ngay
        this.name = name;
        this.processed = 0;
    }

    void onEvent(Event event) {
        System.out.println(name + " " + processed);
    }
}
```

Nếu `EventBus` gọi callback ngay trong hoặc sau `register`, method `onEvent()` có thể chạy trước khi `name` được gán. Dù `name` là final, việc `this` đã escape trước khi constructor hoàn tất khiến object không được xây dựng đúng cách.

### 5.3. Khởi chạy thread từ constructor

```java
final class Worker {
    final int id;
    int state;

    Worker() {
        id = 10;
        new Thread(() -> System.out.println(id + " " + state)).start();
        state = 1;
    }
}
```

Thread mới có thể chạy trước khi constructor hoàn tất và đọc `state` ở giá trị mặc định `0`; nó cũng có thể đọc `1` nếu constructor đã thực hiện phép gán trước khi thread đọc. `id` được gán trước `Thread.start()`, nên quan hệ happens-before của `start()` công bố phép gán đó cho thread mới. Dù vậy, khởi chạy thread trước khi constructor hoàn tất vẫn làm `this` escape; nếu còn field hoặc invariant được thiết lập sau `start()`, thread có thể quan sát trạng thái chưa hoàn chỉnh.

### 5.4. Gọi method có thể override từ constructor

```java
class Base {
    Base() {
        initialize();
    }

    void initialize() {}
}

class Child extends Base {
    final String label = "ready";

    @Override
    void initialize() {
        System.out.println(label);
    }
}
```

Constructor của `Base` dispatch đến `Child.initialize()` trước khi field initializer của `Child` chạy. Khi đó `label` vẫn mang giá trị mặc định `null`. Đây là vấn đề thứ tự xây dựng object; nếu method còn đưa `this` ra ngoài, nó cũng có thể tạo `this` escape.

### 5.5. Cách tránh `this` escape

- Chỉ thiết lập state và kiểm tra invariant trong constructor.
- Hoàn tất việc tạo object rồi mới đăng ký listener/callback.
- Không khởi chạy thread/task tham chiếu đến `this` trong constructor.
- Không ghi `this` vào static registry hoặc shared collection trong constructor.
- Tránh gọi method có thể override từ constructor.
- Dùng factory method nếu cần tạo object rồi thực hiện bước publish/subscribe sau đó.

Ví dụ:

```java
final class Subscriber {
    private final String name;

    private Subscriber(String name) {
        this.name = Objects.requireNonNull(name);
    }

    static Subscriber create(EventBus bus, String name) {
        Subscriber subscriber = new Subscriber(name);
        bus.register(subscriber); // Constructor đã hoàn tất
        return subscriber;
    }
}
```

Factory này ngăn callback thấy object trước khi constructor hoàn tất. Nếu `EventBus` chia sẻ subscriber cho thread khác, bản thân `register()` vẫn phải có memory consistency guarantee phù hợp.

## 6. Safe publication và happens-before

Safe publication là cách đưa reference đến object từ thread tạo sang thread sử dụng sao cho các thao tác khởi tạo trước đó được công bố đúng theo JMM.

Một quan hệ happens-before bảo đảm các hiệu ứng của thao tác trước có thể được quan sát theo quy tắc bộ nhớ tại thao tác sau. Nó được tạo bởi các cơ chế đồng bộ cụ thể, không phải chỉ bởi thời gian trôi qua hoặc việc một thread “đã chạy trước”.

Các cơ chế thường dùng:

| Cơ chế | Quan hệ liên quan |
|---|---|
| `volatile` | Ghi volatile vào một field happens-before lần đọc volatile tiếp theo của cùng field theo thứ tự đồng bộ. |
| `synchronized` | Unlock monitor happens-before lần lock tiếp theo trên cùng monitor. |
| Class initialization | Hoàn tất khởi tạo class happens-before các lần active use tiếp theo theo JLS. |
| `Thread.start()` | Các thao tác trước khi gọi `start()` happens-before các thao tác trong thread được start. |
| `Thread.join()` | Các thao tác trong thread happens-before thread khác hoàn tất `join()` thành công trên thread đó. |
| Concurrent utilities | Các API như queue, concurrent map, executor và future có memory consistency effects được tài liệu hóa. |

Safe publication bảo đảm trạng thái đã được ghi trước điểm publish được nhìn thấy ở phía nhận theo quan hệ đồng bộ. Nó không tự làm cho các mutation xảy ra sau đó an toàn nếu nhiều thread cùng đọc/ghi state mutable.

## 7. Công bố qua `volatile` reference

Một volatile reference là cách trực tiếp để publish một snapshot object:

```java
final class Config {
    final String host;
    final int port;

    Config(String host, int port) {
        this.host = Objects.requireNonNull(host);
        this.port = port;
    }
}

final class ConfigStore {
    private static volatile Config current;

    static void publish(Config next) {
        current = next;
    }

    static Config read() {
        return current;
    }
}
```

Thread ghi hoàn tất constructor rồi ghi `current` (volatile). Thread đọc `current` (volatile) sẽ quan sát các thao tác khởi tạo trước volatile write. Nếu object bất biến, các thread có thể dùng chung snapshot mà không cần khóa cho mỗi lần đọc.

### 7.1. Volatile reference không bảo vệ mutation bên trong

```java
final class MutableState {
    int count;
}

private static volatile MutableState state;
```

Volatile bảo vệ việc đọc/ghi reference `state`. Nó không biến `state.count` thành volatile. Nếu một thread sửa `count` trong khi thread khác đọc `count`, cần một cơ chế đồng bộ riêng hoặc thay object bằng snapshot bất biến mới.

Một mẫu tốt là xây object mới hoàn chỉnh rồi publish qua volatile reference:

```java
Config next = loadConfig();
ConfigStore.publish(next);
```

Reader lấy snapshot một lần và chỉ đọc trạng thái bất biến của snapshot đó.

## 8. Công bố qua `synchronized`

Nếu writer và reader cùng sử dụng một monitor, unlock/lock tạo happens-before:

```java
final class SynchronizedStore {
    private Config current;

    synchronized void publish(Config next) {
        current = next;
    }

    synchronized Config read() {
        return current;
    }
}
```

Khi writer thoát khỏi `publish()`, monitor được unlock. Reader sau đó vào `read()` và lock cùng monitor; các thao tác trước unlock được công bố cho reader.

Điều kiện quan trọng là hai phía phải khóa **cùng một monitor**. Nếu writer khóa `this` nhưng reader khóa một object khác, không có quan hệ unlock/lock tương ứng.

Synchronized phù hợp khi cần bảo vệ một invariant gồm nhiều field hoặc nhiều thao tác. Nó cũng giúp phối hợp mutation sau publication nếu mọi đường đọc/ghi tuân thủ cùng lock.

## 9. Công bố qua class initialization

JVM đồng bộ quá trình khởi tạo class. Holder idiom dùng đặc tính này để tạo singleton lazy và publish an toàn:

```java
public final class ServiceRegistry {
    private ServiceRegistry() {}

    private static class Holder {
        static final ServiceRegistry INSTANCE = new ServiceRegistry();
    }

    public static ServiceRegistry instance() {
        return Holder.INSTANCE;
    }
}
```

`Holder` chỉ được initialize khi `instance()` truy cập `Holder.INSTANCE` lần đầu. JVM bảo đảm các thread khác không tiếp tục active use class đó trước khi initialization hoàn tất. Vì vậy, không cần tự viết khóa cho lần khởi tạo này.

Static initializer có thể thất bại; nếu thất bại, class có trạng thái initialization error và các lần dùng sau có thể nhận `NoClassDefFoundError`. Giữ initializer đơn giản, tránh I/O hoặc cấu hình dễ lỗi trong static initialization.

## 10. Công bố qua thread lifecycle và concurrent utilities

### 10.1. `Thread.start()`

Các thao tác trước khi gọi `start()` happens-before các thao tác trong thread mới:

```java
Config config = new Config("api.example", 8443);

Thread worker = new Thread(() -> {
    System.out.println(config.host + ":" + config.port);
});

worker.start();
```

Object được xây dựng trước khi thread bắt đầu và reference được truyền qua closure. Thread mới quan sát các thao tác khởi tạo trước `start()`.

Không áp dụng bảo đảm này nếu thread được start trước khi object hoàn tất hoặc object tiếp tục bị mutate đồng thời mà không đồng bộ.

### 10.2. `BlockingQueue`

Các thao tác trước khi đưa một object vào `BlockingQueue` happens-before các thao tác sau khi thread khác lấy hoặc truy cập object đó theo memory consistency contract của queue:

```java
BlockingQueue<Config> queue = new LinkedBlockingQueue<>();

// Writer
Config config = new Config("api.example", 8443);
queue.put(config);

// Reader
Config received = queue.take();
System.out.println(received.host);
```

Queue vừa truyền dữ liệu vừa tạo cơ chế phối hợp thread. Tuy vậy, nếu `Config` mutable và tiếp tục bị sửa sau `put`, các mutation đó cần được đồng bộ riêng.

### 10.3. `ConcurrentHashMap`

Concurrent collections định nghĩa memory consistency effects. Với `ConcurrentHashMap`, một update cho một key happens-before các retrieval không-null liên quan sau đó quan sát giá trị đã cập nhật theo hợp đồng của class.

```java
ConcurrentMap<String, Config> configs = new ConcurrentHashMap<>();

// Writer
configs.put("primary", new Config("api.example", 8443));

// Reader
Config config = configs.get("primary");
```

Map bảo vệ việc publish mapping và reference theo hợp đồng concurrent map. Nó không tự bảo vệ mutation bên trong `Config` sau khi đã put.

### 10.4. Executor và Future

Executor framework cũng có memory consistency guarantees: các thao tác trước khi submit task happen-before task bắt đầu; các thao tác trong task happen-before kết quả được lấy qua `Future.get()`.

```java
Config config = new Config("api.example", 8443);

Future<String> result = executor.submit(() -> config.host);
String host = result.get();
```

Khi dùng concurrent APIs, hãy dựa trên memory consistency effects được tài liệu hóa của API cụ thể. Không suy rộng rằng mọi collection hoặc callback đều tự động thread-safe.

## 11. Final-field semantics không thay thế safe publication

Một object được xây dựng đúng cách có thể giữ final-field guarantee ngay cả khi reference được publish không đồng bộ. Nhưng safe publication qua happens-before có phạm vi rõ ràng và rộng hơn: nó công bố cả những thao tác khởi tạo không-final trước điểm đồng bộ.

| Tình huống | Final fields | Non-final fields được ghi trong constructor | Reference mới có được bảo đảm nhìn thấy? |
|---|---|---|---|
| Constructor đúng, publish bằng plain shared field có data race | Có final-field guarantee nếu reader thấy object | Không có bảo đảm visibility tương ứng | Không |
| Constructor đúng, publish bằng volatile reference | Được công bố | Được công bố qua volatile happens-before | Reader volatile read sau write quan sát publication theo thứ tự đồng bộ |
| Constructor đúng, publish qua cùng synchronized monitor | Được công bố | Được công bố qua unlock/lock | Có, nếu hai phía dùng cùng monitor và đúng thứ tự |
| `this` escape trước khi constructor hoàn tất | Final-field guarantee có thể không áp dụng như mong đợi | Không được bảo đảm | Có thể quan sát object chưa hoàn chỉnh |

Đừng dùng final fields như một cách hợp thức hóa data race trên shared reference. Nếu object được chia sẻ giữa các thread, hãy chọn một publication mechanism có happens-before rõ ràng.

## 12. Double-checked locking và `volatile`

Double-checked locking (DCL) là mẫu lazy initialization. Nếu shared singleton reference không phải volatile, việc chỉ khóa trong nhánh khởi tạo không đủ để bảo đảm thread đọc nhanh ở nhánh ngoài thấy object đã được xây dựng hoàn chỉnh.

### 12.1. DCL sai khi thiếu volatile

```java
final class LazyService {
    private static LazyService instance;

    static LazyService getInstance() {
        if (instance == null) {
            synchronized (LazyService.class) {
                if (instance == null) {
                    instance = new LazyService();
                }
            }
        }
        return instance;
    }
}
```

Reader đi qua lần kiểm tra ngoài mà không lock. Nếu reference được quan sát nhưng các thao tác khởi tạo không được công bố bằng happens-before đến reader, code có thể vi phạm kỳ vọng visibility. Final fields trong `LazyService` nếu có và được xây dựng đúng cách có final-field guarantee riêng, nhưng các non-final fields vẫn có thể không được quan sát đúng; reference cũng không có publication guarantee tổng quát.

### 12.2. DCL đúng với volatile

```java
final class LazyService {
    private static volatile LazyService instance;

    static LazyService getInstance() {
        LazyService result = instance;
        if (result == null) {
            synchronized (LazyService.class) {
                result = instance;
                if (result == null) {
                    result = new LazyService();
                    instance = result;
                }
            }
        }
        return result;
    }
}
```

Volatile write khi gán `instance` công bố các thao tác khởi tạo trước đó. Volatile read ở nhánh ngoài bảo đảm thread đọc nhận publication theo JMM. Việc đọc vào local `result` cũng tránh đọc volatile field nhiều lần trong cùng đường thực thi.

Trong code mới, holder idiom thường đơn giản hơn và ít rủi ro hơn DCL. Chỉ dùng DCL khi có lý do cụ thể và hiểu rõ memory ordering.

## 13. Final reference đến object graph: bảo đảm có giới hạn

JMM có quy tắc bổ sung cho final reference fields. Khi thread đọc final reference được khởi tạo đúng cách, các giá trị trong object hoặc array được tham chiếu mà đã được thiết lập trước freeze có thể được nhìn thấy qua chuỗi dereference tương ứng.

Ví dụ:

```java
final class Catalog {
    final Item item;

    Catalog() {
        item = new Item("SKU-1");
    }
}

final class Item {
    final String code;

    Item(String code) {
        this.code = code;
    }
}
```

Nếu `Catalog` được xây dựng đúng cách và `item` được gán trước freeze, final-field semantics hỗ trợ quan sát trạng thái đã khởi tạo của object được tham chiếu tại thời điểm đó.

Điều này không có nghĩa toàn bộ object graph trở nên bất biến hoặc mọi mutation về sau được công bố. Nếu một thread sửa `item.description` sau khi `Catalog` được publish trong khi thread khác đọc, mutation đó vẫn cần synchronization. Final reference bảo vệ quan hệ khởi tạo theo quy tắc JMM, không tạo khóa cho object con.

## 14. Các lỗi thiết kế thường gặp

| Mẫu code | Vấn đề | Cách sửa |
|---|---|---|
| Gán `this` vào static field trong constructor | Thread khác có thể thấy object trước khi hoàn tất. | Tạo object xong rồi publish bằng volatile/synchronized/concurrent utility. |
| Đăng ký listener bằng `this` trong constructor | Callback có thể chạy trước khi field được gán. | Đăng ký sau constructor qua factory hoặc lifecycle method. |
| Final field trỏ đến `ArrayList` được trả trực tiếp | Caller có thể mutate state nội bộ. | Copy khi nhận và trả về unmodifiable copy/view phù hợp. |
| Plain shared reference giữa writer và reader | Data race, không có publication guarantee tổng quát. | Dùng volatile, cùng monitor hoặc concurrent utility. |
| Volatile reference nhưng object tiếp tục mutable | Volatile chỉ publish reference; mutation sau đó chưa được bảo vệ. | Dùng immutable snapshot hoặc đồng bộ state mutable riêng. |
| DCL không volatile | Fast path không có publication guarantee phù hợp. | Dùng volatile reference hoặc holder idiom. |
| Gọi overridable method trong constructor | Subclass method có thể chạy trước subclass initialization. | Không gọi method có thể override; dùng factory/lifecycle step. |
| Cho rằng record tự deep immutable | Component có thể trỏ đến collection/array mutable. | Defensive-copy trong compact constructor và accessor. |

## 15. Quy trình thiết kế object immutable và safe publication

Khi xây dựng một object được nhiều thread chia sẻ, hãy đi theo trình tự:

1. **Xác định invariant.** Những field nào bắt buộc có giá trị hợp lệ trước khi object được dùng?
2. **Chọn state model.** Có thể dùng immutable object không? Field nào phải là final? Object con có mutable không?
3. **Xây constructor an toàn.** Kiểm tra null/range, defensive-copy input và gán mọi final field.
4. **Ngăn `this` escape.** Không đăng ký callback, start thread hoặc ghi reference ra shared state trong constructor.
5. **Chọn publication mechanism.** Dùng volatile, cùng monitor, class initialization, thread start hoặc concurrent utility có memory consistency contract.
6. **Xử lý mutation sau publication.** Nếu object mutable, xác định lock/volatile/atomic/message passing bảo vệ từng thao tác.
7. **Giữ API không lộ state.** Không trả về array/collection mutable nội bộ nếu caller không được phép sửa.
8. **Kiểm thử JMM.** Dùng stress test hoặc jcstress cho các interleaving quan trọng; không dựa vào một lần chạy thành công.

## 16. Kiểm thử và công cụ quan sát

Lỗi memory visibility có thể hiếm khi tái hiện trên một máy cụ thể. Việc test không nhìn thấy giá trị stale không chứng minh code có happens-before.

### 16.1. jcstress

OpenJDK jcstress là harness chuyên kiểm tra hành vi concurrency và JMM. Nó chạy nhiều lần với các lịch thực thi khác nhau để phân loại kết quả quan sát được. Đây là công cụ phù hợp để kiểm tra các mẫu như:

- Publish plain reference rồi đọc final/non-final fields.
- Publish volatile reference rồi đọc object state.
- Race giữa writer và reader trên mutable fields.
- Final-field semantics khi object được xây dựng đúng cách và khi constructor để `this` escape.

Khi viết test jcstress, cần xác định trước kết quả nào được phép theo JMM và kết quả nào bị cấm; không chỉ kiểm tra output “thường thấy”.

### 16.2. JFR và thread dump

JFR có thể giúp quan sát thread scheduling, monitor contention, park, allocation và runtime events. Thread dump cho biết stack/state của thread tại thời điểm chụp. Hai công cụ này hỗ trợ tìm lock contention hoặc đường code gây chia sẻ state, nhưng không tự chứng minh một phép ghi đã happens-before một phép đọc.

### 16.3. Stress test không thay thế lập luận JMM

Các kỹ thuật sau không tạo happens-before:

- `Thread.sleep()`.
- `Thread.yield()`.
- Ghi log hoặc gọi `System.out.println()` như một cách “đợi” thread khác.
- Gọi `System.gc()`.
- Chạy test nhiều lần mà không có cơ chế đồng bộ.

Một test thực nghiệm có thể tìm ra bug, nhưng không thể chứng minh mọi interleaving đều an toàn. Hãy đọc code và xác định quan hệ đồng bộ theo JMM.

## 17. Bài thực hành: final fields và safe publication

Mục tiêu là so sánh final-field semantics với publication bằng volatile và quan sát rủi ro `this` escape.

### 17.1. Tạo object có cả final và non-final field

```java
final class Data {
    final int finalValue;
    int normalValue;

    Data() {
        finalValue = 42;
        normalValue = 99;
    }
}

final class UnsafeStore {
    static Data shared;

    static void write() {
        shared = new Data();
    }

    static void read() {
        Data value = shared;
        if (value != null) {
            System.out.println(value.finalValue);
            System.out.println(value.normalValue);
        }
    }
}
```

Phân tích theo JMM:

- `shared` là plain static field; writer và reader truy cập đồng thời không đồng bộ, nên có data race.
- Reader có thể không thấy reference mới.
- Nếu reader thấy object được xây dựng đúng cách, final-field semantics bảo đảm `finalValue == 42`.
- Không có bảo đảm visibility tương tự cho `normalValue`.

Không yêu cầu test phải tái hiện `normalValue == 0`; kết quả đó không được bảo đảm nhưng có thể không xuất hiện trên một lần chạy hoặc một kiến trúc cụ thể.

### 17.2. Publish bằng volatile

Đổi field:

```java
static volatile Data shared;
```

Giữ nguyên writer/reader. Volatile write/read tạo happens-before; nếu reader quan sát reference đã publish qua volatile read sau write tương ứng, nó sẽ thấy cả `finalValue == 42` và `normalValue == 99` theo trạng thái trước publication.

### 17.3. Thử `this` escape

```java
final class EscapingData {
    static EscapingData shared;
    final int id;

    EscapingData() {
        shared = this;
        id = 42;
    }
}
```

Phân tích vì sao `this` được publish trước khi final field `id` được gán. Sửa bằng cách gán field trước, để constructor hoàn tất rồi mới ghi object vào shared field thông qua volatile/synchronized.

### 17.4. Thử immutable snapshot

Tạo `Config` với toàn bộ field final, dùng `List.copyOf()` cho collection đầu vào, không có setter và publish snapshot qua volatile reference. Sau đó thay toàn bộ snapshot khi cấu hình thay đổi thay vì mutate object đã publish.

### 17.5. Bảng kết quả cần ghi

| Trường hợp | Reference visibility | Final field | Non-final field | Kết luận |
|---|---|---|---|---|
| Plain shared reference, constructor đúng | Không được bảo đảm | Có final-field guarantee nếu reader thấy object | Không có publication guarantee | Không dùng làm mẫu chia sẻ tổng quát. |
| Volatile reference, constructor đúng | Có quan hệ đồng bộ qua volatile | Được công bố | Được công bố nếu ghi trước volatile write | Safe publication cho trạng thái trước write. |
| Cùng synchronized monitor | Có quan hệ unlock/lock | Được công bố | Được công bố | Safe publication nếu mọi phía dùng cùng monitor. |
| `this` escape trước khi final field gán | Có thể bị lộ sớm | Guarantee bị phá vỡ/không còn áp dụng như mong đợi | Có thể thấy trạng thái chưa hoàn chỉnh | Sửa thứ tự construction và publication. |

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `final` field tự làm toàn bộ object thread-safe. | Nó có final-field semantics; mutation và các field khác vẫn cần quy tắc đồng bộ phù hợp. |
| Final reference làm object được tham chiếu immutable. | Reference không thể gán lại; object bên trong vẫn có thể mutable. |
| Final-field semantics đồng nghĩa safe publication. | Final fields có bảo đảm visibility đặc biệt; safe publication qua happens-before công bố trạng thái tổng quát hơn. |
| Nếu thấy reference thì mọi field constructor đều chắc chắn đúng. | Final fields có guarantee riêng; non-final fields cần publication hợp lệ. |
| `this` escape không ảnh hưởng final fields vì constructor vẫn tiếp tục. | Escape trước freeze có thể phá vỡ final-field guarantee. |
| `volatile` reference làm mọi field con thành volatile. | Volatile áp dụng cho chính reference; mutation bên trong sau publication vẫn cần đồng bộ. |
| `List.copyOf()` deep-copy mọi phần tử. | Nó tạo collection không sửa được và tách cấu trúc collection; phần tử mutable không được deep-copy. |
| Record tự động immutable sâu. | Record components là final, nhưng component có thể tham chiếu đến object mutable. |
| `Thread.sleep()` sau khi ghi giúp reader thấy dữ liệu. | Sleep không tạo happens-before. |
| DCL chỉ cần `synchronized` ở nhánh khởi tạo. | Fast path cần publication guarantee; dùng volatile reference hoặc holder idiom. |
| Test chạy nhiều lần không thấy lỗi chứng minh code đúng. | Cần chứng minh happens-before hoặc dùng công cụ concurrency chuyên biệt; stress test chỉ hỗ trợ phát hiện lỗi. |

## 19. Checklist review code

Khi review một class được chia sẻ giữa nhiều thread, hãy kiểm tra:

- Field nào là invariant và có được khai báo `final` khi phù hợp không?
- Constructor có gán đủ field và kiểm tra input không?
- Có reference input mutable nào cần defensive copy không?
- Accessor có trả về mutable internal state không?
- Có `this` escape qua listener, callback, thread, static field hoặc method override không?
- Object được publish bằng volatile, cùng monitor, class initialization, thread start hay concurrent utility nào?
- Reader và writer có thực sự dùng đúng cùng cơ chế tạo happens-before không?
- Object có bị mutate sau publication không? Nếu có, mutation được bảo vệ thế nào?
- Nếu dùng double-checked locking, shared reference có volatile không?
- Nếu dùng record hoặc final collection field, object graph có thực sự immutable không?
- Kết luận có dựa trên JMM thay vì chỉ dựa vào test timing không?

## 20. Tự kiểm tra

**Tình huống 1:** Một object có `final int id = 10` được xây dựng đúng cách rồi publish qua plain static field. Reader thấy reference. Giá trị `id` được bảo đảm là bao nhiêu?

**Gợi ý:** `10`, theo final-field semantics, với điều kiện `this` không escape trước khi constructor hoàn tất và reader thực sự thấy object.

**Tình huống 2:** Cùng object có `int status = 1` không-final. Reader có được bảo đảm thấy `1` qua plain shared reference không?

**Gợi ý:** Không. Plain reference có data race; final-field semantics không tự mở rộng thành publication guarantee cho non-final field.

**Tình huống 3:** Một class có `private final List<String> values`. Có thể kết luận class immutable không?

**Gợi ý:** Chưa. List có thể mutable, constructor có thể giữ reference caller, và accessor có thể lộ internal state. Cần defensive copy và API không cho mutation.

**Tình huống 4:** Constructor đăng ký `this` với event bus trước khi gán final field. Điều gì xảy ra?

**Gợi ý:** `this` escape trước khi constructor hoàn tất; callback có thể thấy object chưa hoàn chỉnh và final-field guarantee bị ảnh hưởng.

**Tình huống 5:** Một volatile reference trỏ đến object mutable. Writer sửa field thường sau khi publish; reader đọc field đó. Volatile reference có đủ không?

**Gợi ý:** Không. Volatile công bố trạng thái trước write; mutation sau đó cần volatile field, lock, atomic hoặc cơ chế đồng bộ khác.

**Tình huống 6:** Vì sao holder idiom công bố singleton an toàn?

**Gợi ý:** JVM đồng bộ class initialization; các active use sau khi initialization hoàn tất quan sát trạng thái đã khởi tạo.

**Tình huống 7:** Vì sao DCL cần volatile cho singleton reference?

**Gợi ý:** Volatile tạo publication happens-before cho nhánh đọc nhanh; nếu thiếu, reader có thể thấy reference mà không có bảo đảm visibility cho toàn bộ constructor writes.

**Tình huống 8:** `List.copyOf()` có bảo vệ các object mutable nằm trong list không?

**Gợi ý:** Không. Nó không deep-copy phần tử; cần dùng immutable element hoặc copy từng phần tử khi cần.

## Kết luận

`final` fields hỗ trợ xây dựng object có trạng thái khởi tạo đáng tin cậy: khi constructor thiết lập chúng kết thúc và `this` không escape trong quá trình xây dựng, JMM cung cấp final-field semantics cho thread đọc object. Nhưng `final` không làm reference tự được truyền đến thread khác, không làm object con bất biến và không bảo vệ mutation sau publication. Hãy xây constructor hoàn chỉnh, defensive-copy dữ liệu mutable, tránh `this` escape và công bố object qua một cơ chế happens-before rõ ràng như volatile, cùng monitor, class initialization, thread start hoặc concurrent utilities. Với object immutable, các thread có thể chia sẻ snapshot đơn giản hơn; với object mutable, mọi mutation sau đó vẫn cần một chiến lược đồng bộ riêng.
