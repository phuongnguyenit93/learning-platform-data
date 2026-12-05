# Tính an toàn của đối tượng phần tử bên trong collection

## 1. Collection thread-safe không đồng nghĩa phần tử thread-safe

Một collection đồng thời như `ConcurrentHashMap`, `CopyOnWriteArrayList` hoặc `BlockingQueue` giúp nhiều luồng truy cập cấu trúc collection theo hợp đồng an toàn luồng của nó. Tuy nhiên, **đối tượng được lưu bên trong collection vẫn có thể mutable và không an toàn khi nhiều luồng cùng sửa**.

Ví dụ, một `ConcurrentHashMap<String, UserProfile>` có thể bảo vệ việc thêm, thay thế hoặc lấy mapping theo khóa. Nó không tự đồng bộ các lời gọi `profile.setDisplayName(...)` trên cùng một object `UserProfile` sau khi lấy ra.

Cần phân biệt hai lớp bảo đảm:

- **An toàn cấu trúc collection:** thao tác trên map/list/queue được phối hợp để không làm hỏng cấu trúc nội bộ khi có truy cập đồng thời.
- **An toàn của phần tử (element thread-safety):** các trường và hành vi bên trong object được chia sẻ có được bảo vệ khi nhiều luồng đọc/ghi hay không.

Ví dụ:

```java
final class UserProfile {
    private final String userId;
    private String displayName;
    private int level;

    UserProfile(String userId, String displayName, int level) {
        this.userId = userId;
        this.displayName = displayName;
        this.level = level;
    }

    String getDisplayName() {
        return displayName;
    }

    void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}

ConcurrentMap<String, UserProfile> profiles =
        new ConcurrentHashMap<String, UserProfile>();

UserProfile profile = profiles.get("user-1");

// Map an toàn luồng không tự đồng bộ lời gọi này:
profile.setDisplayName("An Nguyen");
```

Nếu một luồng khác đồng thời gọi `getDisplayName()` hoặc cập nhật cùng object, tính đúng đắn phụ thuộc vào cách `UserProfile` được thiết kế.

**Quy tắc quan trọng:** kiểm tra riêng hợp đồng của collection và hợp đồng thread-safety của từng loại phần tử. Không suy ra rằng mọi object lấy từ concurrent collection đều an toàn để sửa đồng thời.

## 2. Collection bảo vệ điều gì?

Mỗi implementation có hợp đồng riêng, nhưng concurrent collection thường bảo vệ các thao tác cấu trúc và cung cấp quy tắc phối hợp bộ nhớ khi phần tử được đưa vào hoặc lấy ra.

Ví dụ với `ConcurrentHashMap`:

- Nhiều luồng có thể gọi `get`, `put`, `remove` và các thao tác có điều kiện theo hợp đồng của map.
- Mapping của một khóa được cập nhật bằng các thao tác nguyên tử phù hợp như `putIfAbsent`, `replace` hoặc `compute`.
- Một lần lấy mapping sau khi luồng khác đưa giá trị vào có bảo đảm hiển thị các hành động khởi tạo xảy ra trước khi đưa giá trị vào map.
- Map không tự khóa các phương thức của object value sau khi trả tham chiếu cho caller.

Ví dụ với list đồng thời:

```java
List<UserProfile> profiles =
        new CopyOnWriteArrayList<UserProfile>();

profiles.add(new UserProfile("u-1", "An", 3));
UserProfile first = profiles.get(0);
first.setDisplayName("An Nguyen");
```

`CopyOnWriteArrayList` bảo vệ cấu trúc danh sách bằng cơ chế copy-on-write; iterator của nó quan sát snapshot cấu trúc tại thời điểm tạo. Nhưng `first` vẫn là tham chiếu đến object `UserProfile` có thể mutable. Sửa object đó không tạo ra một bản sao mới của phần tử và không được list tự đồng bộ.

Tương tự, một `BlockingQueue<UserProfile>` bảo vệ thao tác bàn giao phần tử giữa producer và consumer; nó không biến các trường mutable của `UserProfile` thành atomic.

## 3. Safe publication: công bố object đã khởi tạo

Trước khi bàn đến việc nhiều luồng sửa một object, cần bảo đảm object được **công bố an toàn (safe publication)**. Luồng nhận phải nhìn thấy tham chiếu và trạng thái đã khởi tạo theo quy tắc Java Memory Model.

Concurrent collections cung cấp quan hệ memory consistency cho việc chuyển giao phần tử. Chẳng hạn, với `ConcurrentMap`, hành động trong một luồng trước khi đặt object vào map happens-before hành động truy cập hoặc xóa mapping tương ứng ở luồng khác.

Ví dụ:

```java
final class PublishedProfile {
    private final String userId;
    private final String displayName;

    PublishedProfile(String userId, String displayName) {
        this.userId = userId;
        this.displayName = displayName;
    }

    String getUserId() {
        return userId;
    }

    String getDisplayName() {
        return displayName;
    }
}

ConcurrentMap<String, PublishedProfile> profiles =
        new ConcurrentHashMap<String, PublishedProfile>();

PublishedProfile profile = new PublishedProfile("u-1", "An");
profiles.put(profile.getUserId(), profile);

// Luồng khác lấy mapping bằng profiles.get("u-1").
```

Các thao tác khởi tạo trước `put` được công bố cho luồng đọc lấy mapping tương ứng. Các trường `final` cũng giúp biểu diễn trạng thái khởi tạo không thay đổi.

Tuy nhiên, safe publication chỉ bảo đảm trạng thái đã được thiết lập trước điểm công bố được nhìn thấy theo hợp đồng bộ nhớ. Nó **không tự bảo vệ các lần sửa object sau khi đã đưa vào collection**.

## 4. Thiết kế phần tử bất biến là lựa chọn đơn giản nhất

Nếu dữ liệu không cần thay đổi sau khi tạo, hãy ưu tiên object bất biến (immutable object). Object bất biến không cho phép sửa trạng thái sau constructor; nhiều luồng có thể đọc cùng instance mà không cần khóa cho từng getter.

```java
public final class ImmutableUserProfile {
    private final String userId;
    private final String displayName;
    private final int level;

    public ImmutableUserProfile(String userId, String displayName, int level) {
        this.userId = userId;
        this.displayName = displayName;
        this.level = level;
    }

    public String getUserId() {
        return userId;
    }

    public String getDisplayName() {
        return displayName;
    }

    public int getLevel() {
        return level;
    }
}
```

Có thể lưu các instance bất biến trong `ConcurrentHashMap`:

```java
ConcurrentMap<String, ImmutableUserProfile> profiles =
        new ConcurrentHashMap<String, ImmutableUserProfile>();

profiles.put("u-1", new ImmutableUserProfile("u-1", "An", 3));
```

Khi cần thay đổi hồ sơ, tạo object mới rồi thay mapping bằng thao tác thích hợp:

```java
ImmutableUserProfile oldProfile = profiles.get("u-1");
ImmutableUserProfile newProfile =
        new ImmutableUserProfile("u-1", "An Nguyen", 4);

if (oldProfile != null) {
    profiles.replace("u-1", oldProfile, newProfile);
}
```

Overload ba tham số giúp chỉ thay thế nếu mapping vẫn chứa object cũ theo quy tắc equality. Nếu nhiều luồng cùng cập nhật, caller cần kiểm tra kết quả boolean và có chiến lược thử lại hoặc báo xung đột phù hợp.

**Bất biến phải là bất biến sâu:** nếu object giữ một list mutable rồi trả trực tiếp list đó qua getter, trạng thái vẫn có thể bị sửa từ bên ngoài. Cần dùng phần tử bất biến, defensive copy hoặc collection không cho sửa với quyền sở hữu được kiểm soát.

## 5. Nếu phần tử mutable, đồng bộ ngay bên trong object

Có trường hợp object cần thay đổi sau khi đưa vào collection. Khi đó, hãy làm cho chính object chịu trách nhiệm bảo vệ trạng thái của nó.

Một cách là dùng phương thức `synchronized`:

```java
public final class AccountSnapshot {
    private long balance;

    public AccountSnapshot(long initialBalance) {
        this.balance = initialBalance;
    }

    public synchronized long getBalance() {
        return balance;
    }

    public synchronized void deposit(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("amount must be >= 0");
        }
        balance += amount;
    }

    public synchronized boolean withdraw(long amount) {
        if (amount < 0 || balance < amount) {
            return false;
        }
        balance -= amount;
        return true;
    }
}
```

Khi object được lưu trong concurrent collection, nhiều luồng có thể lấy cùng tham chiếu:

```java
ConcurrentMap<String, AccountSnapshot> accounts =
        new ConcurrentHashMap<String, AccountSnapshot>();

accounts.put("account-1", new AccountSnapshot(1000));

// Các luồng lấy cùng object và gọi phương thức đồng bộ của nó.
AccountSnapshot account = accounts.get("account-1");
account.deposit(100);
```

Monitor của object bảo vệ các thao tác trên `balance`. Điều này tách biệt với cơ chế bảo vệ mapping của map.

Các nguyên tắc:

- Mọi đường đọc/ghi liên quan đến invariant phải dùng cùng cơ chế đồng bộ.
- Không để một getter đọc trường mutable trực tiếp trong khi setter ghi qua synchronized method.
- Giữ vùng synchronized đủ nhỏ; tránh gọi callback hoặc thực hiện I/O lâu khi đang giữ khóa.
- Nếu một nghiệp vụ cập nhật nhiều object, khóa từng object riêng lẻ chưa chắc bảo vệ được invariant toàn cục.

## 6. Dùng atomic field cho trạng thái đơn giản

Với bộ đếm hoặc một giá trị đơn lẻ cần cập nhật nguyên tử, có thể dùng các lớp trong `java.util.concurrent.atomic` như `AtomicInteger`, `AtomicLong` hoặc `AtomicReference`.

Ví dụ:

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class RequestStats {
    private final AtomicInteger requestCount = new AtomicInteger();

    public int recordRequest() {
        return requestCount.incrementAndGet();
    }

    public int getRequestCount() {
        return requestCount.get();
    }
}
```

Đưa object thống kê vào map:

```java
ConcurrentMap<String, RequestStats> stats =
        new ConcurrentHashMap<String, RequestStats>();

stats.putIfAbsent("service-A", new RequestStats());

RequestStats serviceStats = stats.get("service-A");
serviceStats.recordRequest();
```

Nếu nhiều luồng lấy cùng `RequestStats`, `incrementAndGet()` cập nhật bộ đếm nguyên tử.

Nhưng atomic field không tự làm toàn bộ object thread-safe. Nếu object có nhiều trường phải thay đổi cùng nhau, một `AtomicInteger` chỉ bảo vệ phép toán trên chính số nguyên đó; nó không tạo transaction giữa các trường.

Ví dụ, nếu cần giữ invariant `available + reserved = total`, cập nhật hai `AtomicInteger` riêng rẽ vẫn có thể để luồng đọc quan sát trạng thái trung gian. Dùng một lock chung, một trạng thái bất biến được thay bằng `AtomicReference`, hoặc một thiết kế nguyên tử phù hợp với toàn bộ invariant.

## 7. ConcurrentHashMap không đồng bộ phương thức của value

Một lỗi thường gặp là cho rằng vì map thread-safe nên object value cũng được khóa khi truy cập thông qua map.

```java
ConcurrentMap<String, List<String>> tags =
        new ConcurrentHashMap<String, List<String>>();

tags.put("u-1", new ArrayList<String>());

// Hai luồng cùng lấy đúng một ArrayList:
List<String> userTags = tags.get("u-1");
userTags.add("java");
```

`ConcurrentHashMap.get` an toàn; nhưng `ArrayList.add` không được bảo vệ khi nhiều luồng sửa cùng list. Có thể xảy ra race condition, mất cập nhật hoặc quan sát trạng thái không nhất quán.

Các cách giải quyết tùy nhu cầu:

1. Dùng collection đồng thời bên trong map, ví dụ `CopyOnWriteArrayList` khi số lần đọc nhiều và cập nhật ít.
2. Bọc list bằng `Collections.synchronizedList` và tuân thủ quy tắc khóa khi duyệt.
3. Lưu value bất biến; khi cập nhật, tạo bản sao mới rồi thay mapping có điều kiện.
4. Đặt một lock riêng cho từng value hoặc cho nhóm trạng thái cần phối hợp.

Ví dụ dùng collection bên trong cũng an toàn luồng:

```java
ConcurrentMap<String, List<String>> tags =
        new ConcurrentHashMap<String, List<String>>();

tags.putIfAbsent(
        "u-1",
        new CopyOnWriteArrayList<String>()
);

List<String> userTags = tags.get("u-1");
userTags.add("java");
```

Ở đây cả map và list đều có cơ chế phối hợp riêng. Tuy nhiên, `CopyOnWriteArrayList` phù hợp khi đọc nhiều, ghi ít; mỗi lần sửa cấu trúc tạo bản sao mảng mới, nên không phù hợp với danh sách cập nhật liên tục hoặc rất lớn.

## 8. Collection lồng nhau cần bảo vệ từng tầng

Một cấu trúc như `ConcurrentMap<String, List<Order>>` có ít nhất hai tầng trạng thái:

- Map ngoài: ánh xạ customer ID đến list.
- List trong: tập các order của một customer.

ConcurrentMap chỉ bảo vệ tầng mapping. Nó không làm list bên trong thread-safe. Ngược lại, dùng list đồng bộ cũng không tự bảo vệ việc thay thế mapping ngoài.

Ví dụ thiết kế bằng synchronized list:

```java
ConcurrentMap<String, List<String>> labels =
        new ConcurrentHashMap<String, List<String>>();

List<String> candidate =
        Collections.synchronizedList(new ArrayList<String>());

List<String> existing = labels.putIfAbsent("customer-1", candidate);
List<String> actual = existing == null ? candidate : existing;

actual.add("priority");
```

Cách này bảo vệ các thao tác đơn lẻ của list thông qua wrapper. Khi duyệt, vẫn phải đồng bộ trên chính list:

```java
synchronized (actual) {
    for (String label : actual) {
        System.out.println(label);
    }
}
```

Không duyệt một synchronized collection mà bỏ qua khóa ngoài theo hướng dẫn của API. Iterator không tự giữ khóa cho toàn bộ vòng lặp.

Một lựa chọn khác là dùng collection đồng thời ở tầng trong nếu semantics phù hợp, hoặc tránh chia sẻ list mutable bằng cách lưu immutable snapshot.

## 9. Snapshot của collection không phải snapshot sâu của phần tử

Một số collection tạo snapshot cấu trúc. Ví dụ iterator của `CopyOnWriteArrayList` giữ một mảng tham chiếu được chụp tại thời điểm iterator được tạo.

```java
CopyOnWriteArrayList<UserProfile> profiles =
        new CopyOnWriteArrayList<UserProfile>();

UserProfile profile = new UserProfile("u-1", "An", 3);
profiles.add(profile);

Iterator<UserProfile> iterator = profiles.iterator();
```

Iterator không phản ánh các lần thêm/xóa cấu trúc xảy ra sau khi được tạo. Nhưng nó vẫn chứa **tham chiếu đến chính object UserProfile**. Nếu object mutable và bị sửa, iterator có thể đọc cùng object đã thay đổi.

Tương tự, `new ArrayList<>(source)` tạo bản sao cấu trúc nông: danh sách mới giữ các tham chiếu phần tử cũ. Nó không clone từng phần tử.

Muốn snapshot sâu, phải xác định cách sao chép từng loại phần tử và các object lồng bên trong. Không có thao tác copy collection tổng quát nào tự biết cách sao chép đúng đồ thị object nghiệp vụ.

## 10. Unmodifiable view cũng không làm phần tử bất biến

`Collections.unmodifiableList(source)` chặn caller thay đổi cấu trúc thông qua view. Nó không biến source thành immutable và cũng không đóng băng các object phần tử.

```java
List<UserProfile> source = new ArrayList<UserProfile>();
UserProfile profile = new UserProfile("u-1", "An", 3);
source.add(profile);

List<UserProfile> readOnly =
        Collections.unmodifiableList(source);

// Không thể readOnly.add(...), nhưng vẫn có thể:
profile.setDisplayName("An Nguyen");
```

Người giữ tham chiếu `profile` vẫn có thể sửa object. Nếu getter của phần tử không đồng bộ, người đọc qua `readOnly` vẫn có thể gặp vấn đề visibility hoặc race.

Nếu cần công khai dữ liệu chỉ đọc:

- Không để lộ alias mutable của collection nguồn.
- Tạo defensive copy cấu trúc nếu cần snapshot.
- Dùng object phần tử bất biến hoặc trả về DTO/value immutable.
- Nếu phần tử phải mutable, cung cấp API cập nhật được đồng bộ thay vì trả trực tiếp object cho caller.

## 11. Dùng ConcurrentMap để thay thế object bất biến theo phiên bản

Một mẫu thường dễ kiểm soát là giữ value bất biến và thay toàn bộ mapping khi có phiên bản mới. Thao tác conditional replace giúp tránh ghi đè một cập nhật mới hơn.

```java
final class ProfileVersion {
    final String name;
    final long version;

    ProfileVersion(String name, long version) {
        this.name = name;
        this.version = version;
    }
}

ConcurrentMap<String, ProfileVersion> profiles =
        new ConcurrentHashMap<String, ProfileVersion>();

ProfileVersion oldValue = profiles.get("u-1");

if (oldValue != null) {
    ProfileVersion newValue = new ProfileVersion(
            "An Nguyen",
            oldValue.version + 1
    );

    boolean updated =
            profiles.replace("u-1", oldValue, newValue);

    if (!updated) {
        // Một luồng khác đã thay mapping; cần đọc lại hoặc xử lý conflict.
    }
}
```

Trong ví dụ, `ProfileVersion` là immutable về mặt thiết kế nếu chỉ giữ các trường immutable. Việc thay thế mapping là nguyên tử theo hợp đồng map; caller không sửa object cũ mà tạo phiên bản mới.

Nếu nhiều luồng cập nhật liên tục, có thể cần vòng lặp compare-and-set có giới hạn, xử lý conflict hoặc API `compute` trên Java 8+. Không retry vô hạn khi tải cao.

## 12. Khóa object và khóa collection là hai phạm vi khác nhau

Một collection có thể dùng cơ chế nội bộ để bảo vệ cấu trúc của nó; object phần tử có thể dùng monitor hoặc lock riêng. Hai khóa này không tự thay thế nhau.

Ví dụ:

```java
ConcurrentMap<String, Account> accounts =
        new ConcurrentHashMap<String, Account>();

Account account = accounts.get("a-1");

synchronized (account) {
    account.applyMonthlyFee();
}
```

Khối synchronized trên bảo vệ trạng thái mà `Account` quy ước dùng cùng monitor. Nó không khóa mapping trong map và cũng không ngăn luồng khác thay thế mapping của khóa `a-1`.

Ngược lại, thao tác `accounts.replace(...)` không tự khóa các trường bên trong object cũ hoặc object mới.

Cần tránh thiết kế mà một luồng khóa collection rồi khóa phần tử, trong khi luồng khác khóa phần tử rồi khóa collection; thứ tự khóa ngược nhau có thể gây deadlock. Xác định thứ tự khóa nhất quán và giữ vùng khóa ngắn.

## 13. Chọn chiến lược theo loại phần tử

| Đặc điểm phần tử | Chiến lược nên cân nhắc | Giới hạn cần nhớ |
| --- | --- | --- |
| Dữ liệu chỉ đọc sau khi tạo | Immutable object + safe publication | Phải bảo đảm bất biến sâu |
| Trạng thái đơn giản như counter | AtomicInteger/AtomicLong | Chỉ bảo vệ biến atomic, không bảo vệ invariant nhiều trường |
| Nhiều trường cập nhật cùng nhau | synchronized hoặc Lock bên trong object | Mọi đường truy cập phải tuân thủ cùng khóa |
| Value thay đổi theo phiên bản | Immutable value + conditional replace | Caller phải xử lý conflict khi replace thất bại |
| Map chứa list cập nhật thường xuyên | Concurrent collection ở tầng trong hoặc lock riêng | Bảo vệ cả map ngoài và list trong |
| Đọc rất nhiều, cập nhật list ít | CopyOnWriteArrayList | Chi phí copy mỗi lần sửa |
| Chỉ cần snapshot cấu trúc | Defensive copy hoặc snapshot iterator phù hợp | Phần tử mutable vẫn được chia sẻ |
| Cần nhiều object thay đổi như một giao dịch | Lock chung hoặc transaction ở tầng persistence | Atomic map operation không phải transaction nhiều object |

Không có một wrapper nào tự động biến mọi đồ thị object thành thread-safe. Chọn cách bảo vệ theo quyền sở hữu, tần suất đọc/ghi, invariant và thời gian sống của phần tử.

## 14. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ ConcurrentHashMap làm value thread-safe | Nhiều luồng sửa cùng object value có thể race | Thiết kế value immutable hoặc đồng bộ bên trong |
| Nghĩ CopyOnWriteArrayList sao chép sâu phần tử | Iterator snapshot vẫn giữ cùng object references | Phân biệt snapshot cấu trúc và snapshot sâu |
| Đưa ArrayList vào ConcurrentHashMap rồi cập nhật đồng thời | List bên trong không được bảo vệ | Dùng list đồng bộ/concurrent hoặc immutable snapshot |
| Dùng AtomicInteger và cho rằng cả object an toàn | Các trường khác vẫn có thể race; invariant nhiều trường không nguyên tử | Dùng lock chung hoặc atomic state phù hợp |
| Công bố object trước khi constructor hoàn tất | Luồng khác có thể quan sát trạng thái chưa khởi tạo | Không để this escape; công bố sau constructor |
| Dùng unmodifiable view như bằng chứng bất biến | Alias khác vẫn sửa collection và phần tử vẫn mutable | Quản lý ownership, copy và immutable element |
| Duyệt synchronized list mà không khóa list | Iterator có thể cạnh tranh với thao tác sửa | Đồng bộ trên chính wrapper trong suốt vòng lặp |
| Chỉ khóa thao tác cập nhật nhưng đọc trường ngoài khóa | Reader có thể không thấy cập nhật theo quy tắc bộ nhớ | Mọi đường đọc/ghi phải dùng cùng cơ chế |
| Thay object value rồi sửa object cũ như thể map đã cập nhật | Caller khác có thể vẫn giữ tham chiếu cũ | Dùng immutable version và xác định rõ ownership |
| Khóa map và phần tử theo thứ tự không nhất quán | Có nguy cơ deadlock | Quy định thứ tự khóa toàn hệ thống |
| Nghĩ put vào queue nghĩa là xử lý đã xong | Queue chỉ bàn giao object; consumer có thể lỗi sau đó | Dùng acknowledgement/Future/trạng thái nghiệp vụ |

## 15. Bài tập thực hành

**Bài tập 1 — Phân biệt hai lớp an toàn.** Tạo `ConcurrentHashMap<String, ArrayList<String>>`. Cho hai luồng cùng lấy list theo một khóa rồi thêm phần tử. Quan sát vấn đề và giải thích vì sao map an toàn nhưng list không an toàn.

**Bài tập 2 — Immutable element.** Thiết kế `UserProfile` chỉ có trường final. Khi cập nhật tên, tạo object mới và dùng `replace(key, oldValue, newValue)`. Cho hai luồng cùng cập nhật và xử lý trường hợp một replace thất bại.

**Bài tập 3 — Mutable element với synchronized.** Viết `Account` có balance và các phương thức deposit/withdraw đồng bộ. Lưu nhiều account trong ConcurrentHashMap rồi cho nhiều luồng thao tác cùng account. Kiểm tra invariant balance không âm.

**Bài tập 4 — Atomic field.** Tạo `RequestStats` có `AtomicLong` đếm request. Chia sẻ object trong ConcurrentHashMap và tăng counter từ nhiều luồng. Bổ sung một trường khác để thấy atomic counter không bảo vệ invariant giữa hai trường.

**Bài tập 5 — Collection lồng nhau.** So sánh map chứa ArrayList, synchronizedList và CopyOnWriteArrayList. Kiểm thử thêm/xóa/duyệt đồng thời, đồng thời đánh giá chi phí ghi của từng cách.

**Bài tập 6 — Snapshot nông và sâu.** Tạo list chứa các object mutable, sao chép bằng `new ArrayList<>(source)`, rồi sửa object qua tham chiếu gốc. Quan sát bản sao vẫn thấy object thay đổi. Thiết kế một phép copy từng phần tử để tạo snapshot sâu phù hợp miền dữ liệu.

**Bài tập 7 — Publication.** Tạo một object có trường final và mutable, công bố qua ConcurrentHashMap. Phân biệt các thao tác trước `put` với các lần sửa sau `put`; xác định thao tác nào được bảo đảm hiển thị và thao tác nào cần đồng bộ riêng.

## 16. Ghi nhớ

- Concurrent collection bảo vệ **cấu trúc và thao tác collection theo hợp đồng**, không tự làm các object được lưu bên trong thread-safe.
- Safe publication qua ConcurrentMap/BlockingQueue giúp luồng nhận nhìn thấy trạng thái được khởi tạo trước khi bàn giao; nó không đồng bộ mọi lần sửa sau đó.
- Ưu tiên phần tử immutable và công bố an toàn. Khi cần cập nhật, tạo phiên bản mới rồi thay mapping có điều kiện.
- Nếu phần tử mutable, đồng bộ bên trong object bằng monitor/Lock hoặc dùng atomic field đúng phạm vi; mọi đường đọc/ghi liên quan phải tuân thủ cùng cơ chế.
- Collection lồng nhau cần bảo vệ từng tầng: map ngoài an toàn không làm list bên trong an toàn.
- Snapshot iterator, defensive copy và unmodifiable view thường chỉ bảo vệ cấu trúc; các phần tử mutable vẫn có thể được chia sẻ.
- Atomic field không tạo transaction nhiều trường; thao tác nguyên tử trên một mapping không bảo vệ invariant qua nhiều object.
- Thiết kế quyền sở hữu, vòng đời và giao thức cập nhật rõ ràng; đừng dựa vào tên “concurrent” của collection để suy ra tính bất biến của toàn bộ object graph.

