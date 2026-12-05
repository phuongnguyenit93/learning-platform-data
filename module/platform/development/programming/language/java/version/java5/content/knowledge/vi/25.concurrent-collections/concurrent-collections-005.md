# Quy tắc null của ConcurrentHashMap

## 1. Vì sao ConcurrentHashMap không nhận null?

`ConcurrentHashMap` là một collection đồng thời trong `java.util.concurrent`. Nó cho phép nhiều luồng đọc và cập nhật map cùng lúc với các bảo đảm đồng bộ được định nghĩa trong API. Một quy tắc quan trọng của lớp này là **không chấp nhận `null` làm key hoặc value**.

Quy tắc này áp dụng cho cả hai vị trí:

- Không thể thêm mapping có key là `null`.
- Không thể thêm mapping có value là `null`.
- Các thao tác tra cứu hoặc cập nhật dùng key `null` cũng bị từ chối.
- Các thao tác nhận value không được phép dùng `null` làm giá trị cần so sánh hoặc ghi vào map.

Ví dụ:

~~~java
ConcurrentHashMap<String, String> map =
    new ConcurrentHashMap<String, String>();

map.put("user-1", "An");

String name = map.get("user-1"); // "An"
String missing = map.get("user-2"); // null: không có mapping
~~~

Nếu key không tồn tại, `get(key)` trả về `null`. Vì map không bao giờ lưu value `null`, kết quả này có ý nghĩa rõ ràng: tại thời điểm đọc, map không có mapping cho key đó.

Quy tắc này vẫn được giữ trong Java hiện đại. Nó là một phần của hợp đồng sử dụng `ConcurrentHashMap`, không phải chi tiết triển khai có thể tùy ý thay đổi.

Bài thuộc chương **Collection đồng thời** của module **JAVA_VERSION_JAVA5**. Trọng tâm là lý do cấm null, cách diễn giải kết quả tra cứu, những API bị ảnh hưởng và cách biểu diễn trạng thái “chưa có dữ liệu”, “đã tìm nhưng không có kết quả” hoặc “có kết quả” mà không đưa null vào map.

## 2. Những thao tác nào từ chối null?

Các thao tác chính của `ConcurrentHashMap` không chấp nhận null key hoặc null value:

| Thao tác | Hành vi với null |
|---|---|
| `put(null, value)` | Ném `NullPointerException` |
| `put(key, null)` | Ném `NullPointerException` |
| `putIfAbsent(null, value)` | Ném `NullPointerException` |
| `putIfAbsent(key, null)` | Ném `NullPointerException` |
| `get(null)` | Ném `NullPointerException` |
| `containsKey(null)` | Ném `NullPointerException` |
| `containsValue(null)` | Ném `NullPointerException` |
| `remove(null)` | Ném `NullPointerException` |
| `replace(key, null)` | Ném `NullPointerException` |
| `replace(key, oldValue, null)` | Ném `NullPointerException` |

Các overload có đối số key hoặc value cũng tuân theo quy tắc không-null. Khi dùng một API cụ thể, hãy kiểm tra hợp đồng của phương thức đó; nguyên tắc thiết kế vẫn là không truyền null vào vị trí key/value của map.

Ví dụ:

~~~java
ConcurrentHashMap<String, String> map =
    new ConcurrentHashMap<String, String>();

map.put("theme", "dark");

// Mỗi dòng sau đều ném NullPointerException:
map.put(null, "value");
map.put("theme", null);
map.get(null);
map.containsKey(null);
map.containsValue(null);
~~~

Không dùng `NullPointerException` làm nhánh điều khiển thông thường. Hãy kiểm tra dữ liệu đầu vào tại ranh giới nhận dữ liệu và trả lỗi có ý nghĩa cho tầng gọi.

### Null key khác key không tồn tại

Hai trường hợp sau không giống nhau:

- `map.get("unknown")`: key hợp lệ nhưng chưa có mapping, kết quả là null.
- `map.get(null)`: đối số key không hợp lệ, phương thức ném `NullPointerException`.

Đừng gộp hai trường hợp thành cùng một trạng thái “không tìm thấy”. Key null thường là lỗi dữ liệu đầu vào hoặc lỗi lập trình cần được phát hiện sớm.

## 3. Ý nghĩa của get(key) khi value không thể null

Ở một map cho phép lưu value null, kết quả null từ `get(key)` có thể có hai nghĩa:

1. Key không có trong map.
2. Key có trong map nhưng value được lưu là null.

Caller phải gọi thêm `containsKey(key)` mới phân biệt được hai trường hợp.

`ConcurrentHashMap` loại bỏ sự mơ hồ này bằng cách không cho lưu null value:

~~~java
String value = map.get(key);

if (value == null) {
    // Không có mapping cho key tại thời điểm get được thực hiện.
} else {
    // Có mapping và value khác null.
}
~~~

Đây là lợi ích trực tiếp của quy tắc null: một lần tra cứu có thể phân biệt “không có mapping” với “có mapping mang dữ liệu” mà không cần đọc thêm bằng `containsKey`.

Tuy nhiên, cần hiểu chính xác giới hạn thời gian: kết quả null chỉ nói rằng lần đọc đó không quan sát thấy mapping. Một luồng khác vẫn có thể thêm key ngay sau khi `get` trả về. Nó không bảo đảm key sẽ tiếp tục vắng mặt trong tương lai.

## 4. Vì sao quy tắc này hữu ích trong môi trường đồng thời?

Trong một map thông thường, caller đôi khi phải kết hợp hai thao tác:

~~~java
if (map.containsKey(key)) {
    return map.get(key);
}
return loadValue();
~~~

Nếu map cho phép null value, hai thao tác giúp phân biệt mapping null và key vắng mặt. Nhưng trong môi trường nhiều luồng, giữa hai lần gọi có thể có luồng khác cập nhật hoặc xóa mapping. Kết quả của hai thao tác không tạo thành một giao dịch nguyên tử.

Với `ConcurrentHashMap`, value null bị cấm nên `get(key)` trả null đã biểu thị key vắng mặt tại thời điểm đọc. Điều này đơn giản hóa đường đọc và tránh phải dùng cặp `containsKey` rồi `get` chỉ để phân biệt mapping null.

Ví dụ:

~~~java
String cached = cache.get(userId);

if (cached != null) {
    return cached;
}

// Không có mapping được quan sát ở lần get.
// Có thể cần tải dữ liệu và cập nhật cache.
~~~

Đoạn code này chỉ minh họa cách diễn giải kết quả đọc. Nếu nhiều luồng cùng tải dữ liệu cho một key, chúng vẫn có thể cùng thấy cache miss và cùng thực hiện việc tải. Quy tắc null không tự bảo đảm chỉ một luồng làm công việc đó. Cần dùng thao tác nguyên tử hoặc một cơ chế phối hợp riêng nếu muốn tránh tải trùng.

## 5. Không dùng containsKey rồi put như một thao tác nguyên tử

Mẫu sau có race condition:

~~~java
if (!map.containsKey(key)) {
    map.put(key, value);
}
~~~

Hai luồng có thể cùng thực hiện:

1. Luồng A kiểm tra và thấy key chưa có.
2. Luồng B cũng kiểm tra và thấy key chưa có.
3. Cả hai cùng gọi put.
4. Giá trị của luồng ghi sau có thể thay thế giá trị trước.

Nếu mục tiêu là chỉ cài đặt giá trị khi key chưa tồn tại, hãy dùng `putIfAbsent`:

~~~java
String previous = map.putIfAbsent(key, value);

if (previous == null) {
    // Lời gọi này đã cài đặt mapping.
} else {
    // Một mapping đã tồn tại; previous là value hiện có.
}
~~~

Do value null bị cấm, kết quả null từ `putIfAbsent` biểu thị thao tác đã thêm mapping. Đây là một thao tác nguyên tử cho một key theo hợp đồng `ConcurrentMap`.

Đầu vào key và value vẫn phải khác null. `putIfAbsent` không phải cách chuyển null thành giá trị mặc định; nó từ chối null như các thao tác cập nhật khác.

## 6. Các thao tác nguyên tử liên quan đến mapping

Quy tắc null giúp kết quả của các thao tác có điều kiện dễ diễn giải hơn. Những phương thức quan trọng đã có từ Java 5 gồm:

| Phương thức | Ý nghĩa | Kết quả |
|---|---|---|
| `putIfAbsent(key, value)` | Thêm nếu chưa có mapping | Trả null nếu vừa thêm; nếu đã có thì trả value cũ |
| `remove(key, value)` | Xóa nếu key đang ánh xạ đúng value được chỉ định | Trả boolean |
| `replace(key, value)` | Thay value nếu key đang tồn tại | Trả value cũ hoặc null nếu không có |
| `replace(key, oldValue, newValue)` | Thay nếu mapping hiện tại khớp oldValue | Trả boolean |

Ví dụ cập nhật có điều kiện:

~~~java
ConcurrentHashMap<String, Integer> counters =
    new ConcurrentHashMap<String, Integer>();

counters.put("login", Integer.valueOf(3));

boolean replaced = counters.replace(
    "login",
    Integer.valueOf(3),
    Integer.valueOf(4)
);
~~~

`replace(key, oldValue, newValue)` chỉ thay khi mapping hiện tại vẫn có value bằng `oldValue`. Nếu một luồng khác đã đổi value, thao tác trả false thay vì ghi đè một cách mù quáng.

Ví dụ xóa có điều kiện:

~~~java
boolean removed = counters.remove(
    "login",
    Integer.valueOf(4)
);
~~~

Thao tác chỉ xóa nếu mapping tại thời điểm thực hiện vẫn khớp cặp key/value chỉ định. Các đối số key và value không được null.

Những thao tác này hữu ích hơn chuỗi `get` rồi `put` hoặc `containsKey` rồi `remove` khi cần cập nhật một mapping dựa trên trạng thái hiện tại của chính key đó.

## 7. Phân biệt key vắng mặt với dữ liệu nghiệp vụ không tìm thấy

Một cache thường có ít nhất ba trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Chưa có entry | Chưa tra cứu hoặc entry đã hết hạn/bị xóa |
| Có entry biểu thị không tìm thấy | Đã tra cứu và xác nhận không có dữ liệu |
| Có entry chứa dữ liệu | Đã tra cứu và tìm thấy dữ liệu |

Không thể biểu diễn cả ba trạng thái bằng cách dùng null làm value trong `ConcurrentHashMap`. Thay vào đó, hãy lưu một đối tượng kết quả không-null.

Ví dụ:

~~~java
final class LookupResult<V> {
    private final boolean found;
    private final V value;

    private LookupResult(boolean found, V value) {
        this.found = found;
        this.value = value;
    }

    static <V> LookupResult<V> found(V value) {
        if (value == null) {
            throw new IllegalArgumentException(
                "Giá trị tìm thấy không được null"
            );
        }
        return new LookupResult<V>(true, value);
    }

    static <V> LookupResult<V> notFound() {
        return new LookupResult<V>(false, null);
    }

    boolean isFound() {
        return found;
    }

    V getValue() {
        if (!found) {
            throw new IllegalStateException("Không có giá trị");
        }
        return value;
    }
}
~~~

Dùng trong cache:

~~~java
ConcurrentHashMap<String, LookupResult<User>> users =
    new ConcurrentHashMap<String, LookupResult<User>>();

users.put("u-100", LookupResult.found(user));
users.put("u-404", LookupResult.<User>notFound());
~~~

Ở đây value của map luôn là một đối tượng `LookupResult` khác null. Trường `value` bên trong kết quả `notFound` có thể là null vì đó là trạng thái nội bộ của đối tượng, không phải value null được đưa trực tiếp vào `ConcurrentHashMap`.

Khi đọc:

~~~java
LookupResult<User> result = users.get(userId);

if (result == null) {
    // Chưa có cache entry.
} else if (!result.isFound()) {
    // Đã tra cứu và xác nhận không tìm thấy user.
} else {
    User user = result.getValue();
    // Đã tìm thấy user.
}
~~~

Cách biểu diễn này phân biệt rõ cache miss với negative cache. Trong hệ thống thật, negative entry thường cần thời hạn sống (TTL) để dữ liệu mới được tạo sau đó có thể xuất hiện; `ConcurrentHashMap` không tự cung cấp TTL.

## 8. Dùng Optional trong Java hiện đại

Từ Java 8, có thể dùng `Optional` để biểu diễn một kết quả có hoặc không có giá trị:

~~~java
ConcurrentHashMap<String, Optional<User>> users =
    new ConcurrentHashMap<String, Optional<User>>();

users.put("u-100", Optional.of(user));
users.put("u-404", Optional.<User>empty());
~~~

Ý nghĩa:

- `users.get("u-999") == null`: cache chưa có entry.
- `users.get("u-404")` trả một `Optional.empty()`: đã lưu kết quả tra cứu âm.
- `users.get("u-100")` trả `Optional.of(user)`: đã lưu kết quả tìm thấy.

`Optional.empty()` là một object không-null, nên có thể được lưu làm value. Không được gọi `Optional.of(null)`; phương thức này ném `NullPointerException`. Nếu nguồn dữ liệu có thể null và muốn chuyển thành Optional rỗng, `Optional.ofNullable(value)` là một lựa chọn, nhưng phải xác định rõ null nguồn có thật sự mang nghĩa “không tìm thấy” hay không.

`Optional` thuộc Java 8 trở lên. Trong code cần tương thích Java 5, dùng một lớp kết quả riêng như `LookupResult` ở phần trước hoặc một sentinel object có kiểu và ý nghĩa rõ ràng.

Không lạm dụng `Optional` cho mọi field hoặc mọi tham số. Nó hữu ích khi biểu diễn kết quả có thể vắng mặt tại API, nhưng không làm cho `ConcurrentHashMap` chấp nhận null.

## 9. Quy tắc null của computeIfAbsent và các API tính toán mapping

Từ Java 8, `ConcurrentHashMap` có các phương thức tính toán mapping như `computeIfAbsent`, `computeIfPresent`, `compute` và `merge`. Chúng vẫn tuân thủ quy tắc không-null đối với key/value được truyền vào.

### computeIfAbsent

~~~java
ConcurrentHashMap<String, User> users =
    new ConcurrentHashMap<String, User>();

User user = users.computeIfAbsent(
    userId,
    new java.util.function.Function<String, User>() {
        public User apply(String id) {
            return loadUser(id);
        }
    }
);
~~~

Hành vi:

- Key null hoặc function null: ném `NullPointerException`.
- Function trả về một user khác null: mapping được cài đặt nếu key chưa có.
- Function trả về null: không tạo mapping; key vẫn vắng mặt.

Điểm cuối rất quan trọng: trả null từ mapping function không phải cách lưu một negative cache entry. Nếu muốn cache kết quả “không tìm thấy”, function phải trả về một đối tượng kết quả khác null, chẳng hạn `LookupResult.notFound()` hoặc `Optional.empty()`.

### computeIfPresent

`computeIfPresent` chỉ gọi remapping function khi key đang có mapping. Nếu function trả null, mapping hiện tại bị xóa.

### compute

`compute` gọi remapping function với value hiện tại (hoặc null nếu chưa có mapping). Nếu function trả null, mapping bị xóa hoặc không được tạo. Đối số key và function không được null.

### merge

`merge` yêu cầu key, value được cung cấp và remapping function khác null. Nếu key chưa có mapping, value được cung cấp được gắn vào. Nếu đã có mapping, function kết hợp value cũ với value mới. Nếu kết quả function là null, mapping bị xóa.

| API | Đầu vào null | Khi function trả null |
|---|---|---|
| `computeIfAbsent` | Key/function null bị từ chối | Không tạo mapping |
| `computeIfPresent` | Key/function null bị từ chối | Xóa mapping hiện có |
| `compute` | Key/function null bị từ chối | Xóa mapping hoặc giữ trạng thái vắng mặt |
| `merge` | Key/value/function null bị từ chối | Xóa mapping nếu remapping được gọi và trả null |

Các API tính toán mapping là thao tác nguyên tử theo hợp đồng của `ConcurrentHashMap` cho key được xử lý. Mapping function nên ngắn và đơn giản. Không thực hiện I/O lâu, chờ khóa bên ngoài hoặc cập nhật đệ quy các mapping khác trong cùng map bên trong function; những thao tác như vậy có thể làm các cập nhật khác bị chặn hoặc dẫn đến lỗi cập nhật đệ quy.

## 10. Null không phải tín hiệu để xóa mapping trong put

Không thể gọi `put(key, null)` để yêu cầu xóa mapping. Thao tác đó ném `NullPointerException`.

Muốn xóa, dùng API xóa:

~~~java
map.remove(key);
~~~

Nếu chỉ xóa khi value vẫn bằng giá trị đã đọc, dùng dạng có điều kiện:

~~~java
map.remove(key, expectedValue);
~~~

Tương tự, không dùng `replace(key, null)` để biểu diễn “đã xóa” hoặc “không có giá trị”. Hãy gọi `remove` hoặc lưu một trạng thái nghiệp vụ rõ ràng nếu key vẫn cần tồn tại.

Phân biệt:

- **Không có mapping:** dùng `remove` hoặc chưa từng thêm key.
- **Có mapping nhưng kết quả nghiệp vụ là không tìm thấy:** lưu một object trạng thái không-null.
- **Muốn cập nhật mapping:** dùng `put`, `replace`, `putIfAbsent` hoặc API compute phù hợp.

## 11. Kiểm tra null tại ranh giới dữ liệu

Trong ứng dụng thực tế, null có thể đến từ request, file cấu hình, dữ liệu giải mã, database hoặc API bên ngoài. Hãy xác thực trước khi truy cập map:

~~~java
public User findCachedUser(
        ConcurrentHashMap<String, User> cache,
        String userId) {

    if (userId == null) {
        throw new IllegalArgumentException(
            "userId không được null"
        );
    }

    return cache.get(userId);
}
~~~

Ví dụ chuyển lỗi đầu vào thành `IllegalArgumentException` ở API nghiệp vụ. Nếu phương thức là API nội bộ và hợp đồng quy định null là lập trình sai, có thể dùng `NullPointerException` có thông điệp rõ ràng hoặc một cơ chế kiểm tra tham số thống nhất trong dự án.

Không nên âm thầm đổi key null thành chuỗi rỗng:

~~~java
// Tránh nếu chuỗi rỗng không phải một key nghiệp vụ hợp lệ.
String safeKey = userId == null ? "" : userId;
~~~

Cách này có thể làm nhiều request lỗi cùng ghi vào một key và gây lẫn dữ liệu. Chỉ chuẩn hóa null thành một key thay thế nếu đó là quy tắc nghiệp vụ được định nghĩa rõ ràng, không phải cách né ngoại lệ.

## 12. Những thao tác ghép vẫn cần thiết kế đồng thời

Quy tắc null làm cho một lần `get` dễ diễn giải, nhưng không khiến chuỗi nhiều thao tác trở thành nguyên tử.

Ví dụ:

~~~java
User user = cache.get(userId);

if (user == null) {
    user = loadUser(userId);
    cache.putIfAbsent(userId, user);
}
~~~

Nếu `loadUser` trả null, `putIfAbsent` ném `NullPointerException`. Nếu hai luồng cùng thấy cache miss, cả hai có thể cùng gọi `loadUser`. `putIfAbsent` chỉ bảo đảm một mapping thắng khi cập nhật; nó không ngăn việc tải trùng đã xảy ra trước đó.

Có thể xử lý giá trị null từ nguồn theo hợp đồng nghiệp vụ:

~~~java
User loaded = loadUser(userId);

if (loaded != null) {
    User previous = cache.putIfAbsent(userId, loaded);
    if (previous != null) {
        loaded = previous;
    }
} else {
    // Không tìm thấy: quyết định không cache hoặc cache
    // một LookupResult.notFound() khác null.
}
~~~

Nếu cần chỉ một luồng thực hiện việc tải cho mỗi key, cần một cơ chế phối hợp bổ sung. Với Java 8+, `computeIfAbsent` có thể tính mapping nguyên tử cho key, nhưng function cần ngắn và đơn giản. Với tải I/O dài, cân nhắc lưu một future/task đại diện cho việc tải hoặc dùng cơ chế cache chuyên dụng có kiểm soát thời gian chờ và lỗi.

Không đặt một `Future` hoặc kết quả placeholder null vào map. Placeholder phải là object không-null, và vòng đời hoàn tất, lỗi, timeout, retry phải được định nghĩa.

## 13. Phân biệt quy tắc của ConcurrentHashMap với HashMap

`HashMap` và `ConcurrentHashMap` có hợp đồng null khác nhau:

| Đặc điểm | HashMap | ConcurrentHashMap |
|---|---|---|
| Null key | Cho phép một key null | Không cho phép |
| Null value | Cho phép nhiều mapping có value null | Không cho phép |
| `get(key)` trả null | Có thể là key vắng mặt hoặc value được lưu null | Biểu thị không có mapping tại thời điểm đọc |
| An toàn khi nhiều luồng cập nhật đồng thời | Không | Có theo hợp đồng concurrent map |
| Cập nhật nguyên tử theo key | Không cung cấp các bảo đảm tương đương ConcurrentMap | Có các thao tác như `putIfAbsent`, `replace`, `remove(key,value)` |

Không chuyển code từ `HashMap` sang `ConcurrentHashMap` mà bỏ qua các vị trí đang ghi null. Một ứng dụng có thể chạy bình thường với `HashMap` nhưng bắt đầu ném `NullPointerException` sau khi đổi sang `ConcurrentHashMap`.

Trước khi chuyển đổi, hãy kiểm tra:

- Có key nào có thể null không?
- Có value nào có thể null không?
- Null đang mang nghĩa “không tìm thấy”, “chưa tải”, “đã xóa” hay “không áp dụng”?
- Có đoạn code dùng `containsKey` để phân biệt mapping null không?
- Có API cập nhật nào đang truyền null với ý định xóa không?

Chuyển đổi cấu trúc dữ liệu đồng thời cũng là cơ hội làm rõ mô hình trạng thái của ứng dụng.

## 14. Lỗi thường gặp và cách xử lý

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Đưa null key vào map | `NullPointerException` | Xác thực key trước khi cập nhật |
| Đưa null value vào map | `NullPointerException` | Dùng kiểu kết quả hoặc sentinel không-null |
| Nghĩ `get` trả null có nghĩa key chắc chắn không xuất hiện sau đó | Bỏ qua khả năng luồng khác thêm mapping ngay sau lần đọc | Chỉ diễn giải kết quả tại thời điểm đọc; dùng thao tác nguyên tử khi cần |
| Dùng `containsKey` rồi `put` | Race condition giữa các lời gọi | Dùng `putIfAbsent` |
| Dùng null để xóa | `NullPointerException` | Dùng `remove` |
| Dùng `computeIfAbsent` trả null để cache negative result | Không có mapping được tạo; lần sau function có thể được gọi lại | Trả object trạng thái không-null |
| Nghĩ `compute` trả null sẽ lưu value null | Mapping bị xóa hoặc không được tạo | Trả object trạng thái không-null nếu cần giữ entry |
| Lưu Optional bằng `Optional.of(null)` | `NullPointerException` | Dùng `Optional.empty()` hoặc xác thực dữ liệu |
| Dùng một key thay thế cho mọi null đầu vào | Có thể trộn các request không hợp lệ vào cùng entry | Từ chối null hoặc chuẩn hóa theo nghiệp vụ |
| Cho mapping function làm I/O lâu hoặc cập nhật map đệ quy | Có thể làm các cập nhật khác bị chặn hoặc gây lỗi cập nhật đệ quy | Giữ function ngắn, đơn giản; điều phối I/O riêng |

## 15. Ví dụ hoàn chỉnh: cache phân biệt miss, not found và found

Ví dụ sau dùng cú pháp tương thích Java 5. Cache lưu `LookupResult<User>` để phân biệt ba trạng thái mà không lưu null value:

~~~java
import java.util.concurrent.ConcurrentHashMap;

public class UserCacheDemo {

    static final class User {
        final String id;
        final String name;

        User(String id, String name) {
            this.id = id;
            this.name = name;
        }
    }

    static final class LookupResult<V> {
        private final boolean found;
        private final V value;

        private LookupResult(boolean found, V value) {
            this.found = found;
            this.value = value;
        }

        static <V> LookupResult<V> found(V value) {
            if (value == null) {
                throw new IllegalArgumentException(
                    "value không được null"
                );
            }
            return new LookupResult<V>(true, value);
        }

        static <V> LookupResult<V> notFound() {
            return new LookupResult<V>(false, null);
        }

        boolean isFound() {
            return found;
        }

        V getValue() {
            if (!found) {
                throw new IllegalStateException("Không tìm thấy");
            }
            return value;
        }
    }

    private final ConcurrentHashMap<String, LookupResult<User>> cache =
        new ConcurrentHashMap<String, LookupResult<User>>();

    LookupResult<User> find(String userId) {
        if (userId == null) {
            throw new IllegalArgumentException("userId không được null");
        }

        LookupResult<User> result = cache.get(userId);

        if (result == null) {
            User loaded = loadUser(userId);

            LookupResult<User> candidate;
            if (loaded == null) {
                candidate = LookupResult.<User>notFound();
            } else {
                candidate = LookupResult.found(loaded);
            }

            LookupResult<User> previous =
                cache.putIfAbsent(userId, candidate);

            result = previous == null ? candidate : previous;
        }

        return result;
    }

    private User loadUser(String userId) {
        if ("u-100".equals(userId)) {
            return new User("u-100", "An");
        }
        return null;
    }
}
~~~

Diễn giải:

- `cache.get(userId) == null`: chưa có cache entry.
- `LookupResult.notFound()`: đã tra cứu và xác nhận không tìm thấy.
- `LookupResult.found(user)`: đã tìm thấy user.
- Map luôn nhận một `LookupResult` không-null.
- `putIfAbsent` quyết định atomically entry nào được giữ nếu nhiều luồng cùng tải.

Ví dụ vẫn có thể tải cùng một user nhiều lần khi nhiều luồng cùng thấy cache miss. `putIfAbsent` ngăn việc ghi đè mapping đã được cài đặt, nhưng không đảm bảo chỉ một lần gọi `loadUser`. Nếu chi phí tải lớn, cần thêm cơ chế single-flight hoặc dùng API tính toán phù hợp ở Java 8+.

Trong cache thật, cần xác định thời hạn cho kết quả `notFound`, cách xóa hoặc refresh entry và cách xử lý lỗi nguồn dữ liệu. Không nên biến lỗi kết nối hoặc timeout thành `notFound`, vì hai trạng thái đó có ý nghĩa nghiệp vụ khác nhau.

## 16. Bài tập tự kiểm tra

### Bài 1 — Tra cứu key vắng mặt

Một map được tạo bằng `new ConcurrentHashMap<String, String>()` và chưa có mapping cho `"missing"`. Kết quả của `map.get("missing")` là gì?

**Đáp án:** `null`, vì key không có mapping tại thời điểm đọc. Đây không phải value null được lưu trong map.

### Bài 2 — Null key

Điều gì xảy ra khi gọi `map.get(null)`?

**Đáp án:** `NullPointerException`. Key null không được phép; nó khác với một key hợp lệ nhưng chưa tồn tại.

### Bài 3 — Null value

Có thể gọi `map.put("user-1", null)` để biểu diễn rằng user chưa được tải không?

**Đáp án:** Không. `ConcurrentHashMap` từ chối null value. Hãy không tạo entry khi chưa tải hoặc lưu một object trạng thái không-null.

### Bài 4 — Kết quả putIfAbsent

`putIfAbsent(key, value)` trả null có ý nghĩa gì khi các đối số hợp lệ?

**Đáp án:** Lời gọi đã cài đặt mapping vì trước đó key chưa có mapping. Nếu key đã có, phương thức trả value hiện tại. Value null không thể tồn tại nên kết quả không mơ hồ.

### Bài 5 — Cache kết quả không tìm thấy

Một hệ thống muốn ghi nhớ rằng mã sản phẩm đã được tra cứu nhưng không tồn tại. Có nên dùng null làm value không?

**Đáp án:** Không. Hãy lưu một sentinel hoặc đối tượng kết quả không-null như `LookupResult.notFound()`; Java 8+ có thể dùng `Optional.empty()`.

### Bài 6 — computeIfAbsent trả null

Nếu mapping function của `computeIfAbsent` trả null, điều gì được lưu?

**Đáp án:** Không có mapping nào được tạo. Lần gọi sau vẫn có thể chạy mapping function nếu key vẫn vắng mặt. Muốn cache negative result, hãy trả object không-null biểu diễn kết quả đó.

### Bài 7 — Race condition

Hai luồng cùng chạy `if (!map.containsKey(key)) map.put(key, value)`. Có bảo đảm chỉ một luồng thực hiện phần cập nhật không?

**Đáp án:** Không. Hai thao tác riêng biệt không tạo thành một thao tác nguyên tử. Dùng `putIfAbsent` nếu mục tiêu là thêm chỉ khi key chưa có.

### Bài 8 — Xóa mapping

Muốn xóa key khỏi `ConcurrentHashMap`, có thể gọi `put(key, null)` không?

**Đáp án:** Không. Dùng `remove(key)` hoặc `remove(key, expectedValue)` nếu cần xóa có điều kiện.

## 17. Ghi nhớ khi áp dụng trong Java hiện đại

**`ConcurrentHashMap` không cho phép null key hoặc null value.** Vì vậy, `get(key)` trả null có nghĩa là lần đọc không thấy mapping cho key đó; không có trường hợp key đang được ánh xạ tới null. Quy tắc này làm kết quả tra cứu rõ ràng và hỗ trợ các thao tác đồng thời như `putIfAbsent`, `replace` và `remove(key, value)`.

Không dùng null để biểu diễn cache miss đã được xác nhận, không tìm thấy dữ liệu, lỗi tải hoặc yêu cầu xóa. Hãy phân biệt các trạng thái bằng object kết quả không-null, sentinel có kiểu rõ ràng hoặc `Optional` trong Java 8+. Dùng `remove` để xóa, `putIfAbsent` để thêm có điều kiện và các API compute khi cần cập nhật nguyên tử theo key.

Null không phải một giao thức đồng bộ. Một lần `get` trả null không ngăn luồng khác thêm mapping ngay sau đó; các chuỗi nhiều lời gọi như `containsKey` rồi `put` vẫn có race condition. Xác thực key/value ở ranh giới dữ liệu, giữ mapping function ngắn và thiết kế rõ vòng đời cache để quy tắc null tiếp tục giúp hệ thống dễ hiểu, an toàn trong môi trường nhiều luồng.
