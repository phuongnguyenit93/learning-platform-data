# So sánh sao chép collection với dùng view hoặc tham chiếu chung

## 1. Vì sao cùng một collection có thể tạo ra hai kết quả xử lý khác nhau?

Trong **DATA_PROCESSING**, ta thiết kế pipeline đọc, chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp với **Java Collections và Stream API**. Một dữ liệu đầu vào thường đi qua nhiều bước: reader tạo `List<Order>`, normalizer đọc và làm sạch, filter chọn đơn phù hợp, aggregator tạo `Map<GroupKey, Totals>`, cuối cùng publisher chuyển dữ liệu cho sink.

Nếu nhiều bước cùng giữ một tham chiếu đến một collection có thể thay đổi, kết quả phụ thuộc vào **ai cập nhật trước, ai đọc sau**. Ví dụ:

~~~java
List<String> orders = new ArrayList<>(List.of("O01", "O02"));
List<String> anotherName = orders;
anotherName.add("O03");

System.out.println(orders); // [O01, O02, O03]
~~~

`anotherName` không chứa dữ liệu sao chép. Nó chỉ là **một tên khác của cùng đối tượng List**. Nếu reader tái sử dụng hoặc dọn danh sách trong khi aggregator vẫn dùng tham chiếu, aggregator có thể tính trên tập đầu vào đã đổi ngoài ý muốn.

Ngược lại, nếu cứ sao chép mọi collection tại mọi bước, pipeline có thể tiêu tốn rất nhiều **RAM, allocation, thời gian copy và GC**. View có thể tránh copy, nhưng phải hiểu nó **còn liên hệ với backing collection** đến mức nào.

Bài học phân biệt ba cơ chế gốc:

1. **Dùng chung tham chiếu (alias/shared reference):** nhiều biến hoặc thành phần chỉ đến cùng đối tượng.
2. **Sao chép (copy/snapshot của cấu trúc):** tạo một container độc lập ở thời điểm nhất định; **phần tử có thể vẫn dùng chung tham chiếu**.
3. **View/backed wrapper:** tạo một đối tượng biểu diễn hoặc giới hạn thao tác trên **dữ liệu được giữ ở nơi khác**, thường phản ánh thay đổi của backing collection.

Đây là kiến thức thiết kế **ownership, state, batch, streaming, phân tán và tính đúng kết quả**, không chỉ là lựa chọn cú pháp giữa `new ArrayList<>(...)` với `List.copyOf(...)`.

### 1.1. Tình huống nghiệp vụ

Một batch phải tính doanh thu theo vùng từ snapshot đơn hàng tại một source cut. Giả sử reader phát `List<Order>`, sau đó sử dụng lại list này để nạp lô tiếp theo:

~~~text
Reader tạo List lô A
        |
        +--> Aggregator nhận tham chiếu
        |
        +--> Reader.clear() rồi addAll(lô B)
                  |
                  +--> Aggregator còn giữ list cũ
~~~

Nếu aggregator chưa sử dụng xong lô A, lúc truy cập nó có thể thấy dữ liệu lô B hoặc danh sách rỗng. Lỗi này khác với lỗi lọc/nhóm: **đầu vào bị biến đổi vì chia sẻ container**.

**Mục tiêu:** chốt rõ ai sở hữu collection, khi nào cần snapshot độc lập, khi nào view là hữu ích và điều kiện để đọc/ghi an toàn.

## 2. Bốn khái niệm cần tách bạch

### 2.1. Đối tượng, biến tham chiếu và identity

Với Java:

~~~java
List<String> a = new ArrayList<>(List.of("X", "Y"));
List<String> b = a;
List<String> c = new ArrayList<>(a);

System.out.println(a == b);      // true: cùng đối tượng
System.out.println(a == c);      // false: container khác
System.out.println(a.equals(c)); // true: nội dung hiện tại bằng nhau
~~~

`==` so identity của object reference. `equals` trên các `List` thông dụng so nội dung theo thứ tự. Hai container **có cùng nội dung** không có nghĩa chúng **cùng chủ sở hữu** hay bị ảnh hưởng giống nhau khi mutation xảy ra.

### 2.2. Mutable và unmodifiable

- **Mutable collection:** cung cấp thao tác sửa container được phép, chẳng hạn `ArrayList.add`, `HashMap.put`.
- **Unmodifiable collection/view:** không cho client sửa qua tham chiếu đó; phương thức sửa thường ném `UnsupportedOperationException`.
- **Immutable dữ liệu theo nghĩa sâu:** cả container, các phần tử lẫn object lồng nhau đều không thể quan sát thấy thay đổi sau khi công bố.

**Unmodifiable không đồng nghĩa immutable sâu.** Một view chỉ đọc vẫn có thể phản ánh cập nhật từ chủ sở hữu backing list, và một snapshot của list có thể chứa **các phần tử mutable**.

### 2.3. Shallow copy và deep copy

**Shallow copy (sao chép nông)** tạo một container mới nhưng sao chép **tham chiếu phần tử**, không nhân bản toàn bộ đồ thị object.

~~~java
List<StringBuilder> source = new ArrayList<>();
source.add(new StringBuilder("A"));

List<StringBuilder> copy = new ArrayList<>(source);
copy.add(new StringBuilder("B")); // Không làm source có B.
copy.get(0).append("!");          // Làm phần tử source[0] đổi.
~~~

Ở đây cấu trúc `source` độc lập với `copy`, nhưng `source.get(0) == copy.get(0)` là `true`. **Deep copy** là tạo bản sao các giá trị lồng nhau theo một chính sách cụ thể, thường đòi copy constructor, ánh xạ dữ liệu bất biến, serialization có kiểm soát hoặc clone chuyên biệt.

`new ArrayList<>(source)`, `List.copyOf(source)`, `new HashMap<>(source)` và `Map.copyOf(source)` đều **không tự deep-copy phần tử/value**.

### 2.4. Backed view khác snapshot

Ví dụ:

~~~java
List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);

source.set(0, "X");

System.out.println(view);     // [X, B]: phản ánh backing list
System.out.println(snapshot); // [A, B]: tách cấu trúc
~~~

`view.set(0,"Y")` bị chặn, nhưng chủ sở hữu `source` vẫn có thể thay nội dung mà view nhìn thấy. `snapshot` là **một ảnh riêng của cấu trúc và các tham chiếu phần tử tại lúc tạo**. Nếu phần tử là object mutable được chia sẻ, ảnh đó không bất biến sâu.

## 3. Bảng so sánh API phổ biến trong Java 17

| Cách dùng | Có copy container? | Đọc thấy mutation của source? | Có sửa qua kết quả? | Điểm cần nhớ |
| --- | --- | --- | --- | --- |
| `List<T> alias = source` | Không | Có, vì cùng object | Tùy source | Hai biến một collection |
| `new ArrayList<>(source)` | Có, shallow | **Không** với thay đổi cấu trúc nguồn sau copy | Có | Các phần tử mutable vẫn có thể dùng chung |
| `List.copyOf(source)` | Tạo kết quả unmodifiable độc lập với mutation cấu trúc nguồn mutable | Không cho thay đổi cấu trúc sau khi copy | Không | Reject `null`; không copy sâu; có thể reuse input unmodifiable |
| `Collections.unmodifiableList(source)` | Không snapshot cấu trúc, tạo wrapper | **Có** | Không qua wrapper | Live backed read-only view |
| `source.subList(from,to)` | Không, backed view | Có trong các thay đổi hợp lệ | Có nếu backing list hỗ trợ | Structural modifications ngoài view có thể vô hiệu view |
| `Arrays.asList(array)` | Không copy array | Có: thay array phản ánh trong list | `set` được; `add/remove` không | Fixed-size list backed by array |
| `List.of(elements...)` | Tạo unmodifiable list theo các elements | Không có một mutable List backing | Không | Reject `null`, phần tử vẫn có thể mutable |
| `stream.toList()` (Java 16+) | Tạo kết quả list theo terminal operation | Không là view sống của collection nguồn | Không | Unmodifiable; không đòi hỏi list mutable |
| `Collectors.toList()` | Tạo list theo collector | Không là view sống của collection nguồn | **Không được API đảm bảo** | Không phụ thuộc cụ thể `ArrayList` |
| `Map<K,V> alias = source` | Không | Có | Tùy source | Dùng chung map |
| `new HashMap<>(source)` | Có, shallow | Không với thay đổi mapping sau copy | Có | Value mutable vẫn dùng chung |
| `Map.copyOf(source)` | Tạo unmodifiable result tách mapping với mutable source | Không với mapping sau copy | Không | Reject `null` key/value, không giữ order theo cam kết |
| `Collections.unmodifiableMap(source)` | Wrapper | Có | Không qua wrapper | Mapping hiện hành thay theo source |
| `source.keySet()/values()/entrySet()` | Không, backed views | Có | Một số thao tác có thể sửa map | Xóa từ `keySet` hoặc `entrySet` có thể xóa entry khỏi map |
| `Collections.unmodifiableMap(new HashMap<>(source))` | Có một bản copy rồi wrapper | Không với mutation mapping trên source cũ | Không | Snapshot cấu trúc, nhưng vẫn shallow |
| `Set.copyOf(source)` | Tạo unmodifiable set kết quả | Không với mutation structure của source mutable | Không | Reject `null`, thứ tự không được hứa |

**Về identity:** `List.copyOf` hoặc `Map.copyOf` có thể **tái sử dụng** một collection đầu vào đã unmodifiable. Không dựa vào `copy == source` hoặc `copy != source` như hợp đồng. Điều quan trọng là **ngữ nghĩa mutation và ownership**.

**Về null:** `new ArrayList<>(...)` có thể chứa `null` nếu source chứa; `List.copyOf` và `List.of` không cho `null`. `Map.copyOf` không cho key hoặc value `null`. Thay API copy có thể làm pipeline đang chấp nhận null bắt đầu ném lỗi, nên đây cũng là **thay đổi contract dữ liệu**.

## 4. Dùng chung tham chiếu: nhanh nhưng buộc có quyền sở hữu rõ

### 4.1. Chi phí nhỏ nhất

~~~java
List<Order> ordersForFilter = inputOrders;
List<Order> ordersForAudit = inputOrders;
~~~

Không tạo bản sao các phần tử hoặc container. Lợi ích là ít allocation, không có chi phí quét một lần `O(n)` chỉ để copy. Nhưng filter và audit cùng thấy mọi mutation của `inputOrders`.

### 4.2. Tại sao contract sở hữu quan trọng?

Nếu một bước trong pipeline được phép gọi `sort`, `removeIf` hoặc `clear`:

~~~java
List<String> source = new ArrayList<>(
        List.of("O03", "O01", "O02"));
List<String> alias = source;

alias.sort(String::compareTo);
System.out.println(source); // [O01, O02, O03]
~~~

Bước sau có thể tưởng thứ tự đầu vào vẫn là thứ tự nguồn. Trong xử lý **first/last** theo source order, điều đó có thể làm chọn bản ghi sai. Nếu `removeIf` chạy in-place, bước audit đã bị mất cơ hội xem các dòng bị lọc.

### 4.3. Khi nào shared reference hợp lý?

- Có **một chủ sở hữu** duy nhất, không ai giữ dữ liệu qua ranh giới ownership.
- Collection được tạo một lần rồi **không còn mutation nào có thể quan sát**.
- Pipeline chạy tuần tự, các bước có hợp đồng cho phép thay đổi tại chỗ.
- Tập dữ liệu được coi là read-only và được công bố an toàn tới người đọc khác.
- Tối ưu đã đo chứng minh copy gây chi phí đáng kể và tính đúng vẫn được bảo vệ.

**Không suy ra thread-safety chỉ vì nhiều thread “chỉ đọc”.** Nếu một thread vẫn mutate collection mà không có đồng bộ đúng, reader có thể thấy kết quả không nhất quán. Unmodifiable wrapper cũng không tạo synchronization.

## 5. Sao chép cấu trúc: tạo vùng trách nhiệm riêng

### 5.1. Mutable copy để xử lý độc lập

~~~java
List<Order> privateWork = new ArrayList<>(sourceOrders);
privateWork.sort(Comparator.comparing(Order::id));
privateWork.removeIf(o -> o.amountCents() == 0L);
~~~

Nếu `sourceOrders` không bị mutate đồng thời trong lúc copy, việc sort/filter `privateWork` không làm thay đổi cấu trúc `sourceOrders`. Tuy nhiên, hai list vẫn cùng tham chiếu đến từng `Order`.

**Với phần tử là Java `record` chỉ chứa giá trị immutable** như `String`, `long`, `Instant`, một shallow copy thường đã đủ để bảo vệ giá trị quan sát được của phần tử. Nếu record chứa `List` hoặc `byte[]` mutable, cần defensive copy cho trường đó.

### 5.2. Unmodifiable snapshot để bàn giao giữa stages

~~~java
List<Order> handoff = List.copyOf(sourceOrders);
// producer có thể thay đổi cấu trúc sourceOrders về sau;
// handoff không phản ánh các thêm/xóa/thay phần tử của source.
~~~

Đây là lựa chọn tốt khi worker xuất một **batch đã đóng** cho stage sau, cần ngăn stage sau thêm/xóa và không muốn producer làm thay đổi danh sách đã trao. Điều kiện: phần tử hoặc data transfer object **không có mutable state chia sẻ**, nếu cần bất biến sâu.

`List.copyOf` không phải transaction chụp state dưới **concurrent mutation**. Nếu một thread vừa mutate list vừa copy mà không đồng bộ, kết quả/exception có thể không xác định theo hợp đồng thread-safety. Phải chốt **cut/lock/immutable handoff** trước khi sao chép.

### 5.3. Mutable shallow copy có thể rẻ và thuận tiện hơn

Nếu stage sau cần sort, add, remove:

~~~java
List<Order> mutableBatch = new ArrayList<>(sourceOrders);
mutableBatch.sort(Comparator.comparing(Order::region));
~~~

`List.copyOf(sourceOrders)` không cho `sort`; nó ném `UnsupportedOperationException` khi thuật toán cố sửa. Đừng biến unmodifiable list trở lại mutable bằng copy liên tục qua mỗi bước nếu thiết kế ownership có thể bàn giao một mutable working collection duy nhất.

### 5.4. Map copy không giữ thứ tự hay mapping lồng nhau tự động

~~~java
Map<GroupKey, Totals> copy = new HashMap<>(currentTotals);
Map<GroupKey, Totals> readonlySnapshot =
        Map.copyOf(currentTotals);
~~~

Hai map độc lập về mapping so với việc mutate `currentTotals` sau khi tạo. Nhưng `Map.copyOf` **không cam kết iteration order**. Nếu đầu ra cần thứ tự ổn định, hãy dùng comparator/sorted output, hoặc sao chép bằng `LinkedHashMap` rồi bọc:

~~~java
Map<String, Long> ordered =
        Collections.unmodifiableMap(
                new LinkedHashMap<>(sourceMap));
~~~

Đây vẫn là **shallow copy**. Nếu `sourceMap` chứa `List<Order>` mutable làm value, phải sao chép các value theo chính sách cần thiết.

## 6. View: hiệu quả bộ nhớ, liên hệ chặt với backing

### 6.1. `Collections.unmodifiableList` là backed read-only view

~~~java
List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view =
        Collections.unmodifiableList(source);

source.add("C");
System.out.println(view); // [A, B, C]

view.add("D"); // UnsupportedOperationException
~~~

Wrapper bảo vệ API phía **view**, không chặn chủ sở hữu `source`. Nếu muốn đóng băng nội dung đã công bố, hãy copy trước:

~~~java
List<String> snapshot =
        Collections.unmodifiableList(
                new ArrayList<>(source));
~~~

Hoặc `List.copyOf(source)` khi phù hợp với chính sách null và phần tử.

### 6.2. `subList` là một cửa sổ nhìn vào list gốc

~~~java
List<String> source =
        new ArrayList<>(List.of("A", "B", "C", "D"));
List<String> middle = source.subList(1, 3);

middle.set(0, "X");
System.out.println(source); // [A, X, C, D]

middle.remove(1);
System.out.println(source); // [A, X, D]
~~~

`middle` không sao chép hai phần tử `B,C`. Thay đổi hợp lệ **qua chính subList** được phản ánh ở source, kể cả thay đổi cấu trúc.

**Cảnh báo quan trọng:** nếu backing list bị **structural modification bên ngoài view** sau khi tạo subList, ngữ nghĩa của view có thể **không xác định**; với `ArrayList` thường gặp `ConcurrentModificationException` nhưng không được dựa vào exception này như cơ chế đồng bộ hay phát hiện lỗi đầy đủ.

Nếu cần giữ một lát dữ liệu ổn định sau khi reader sẽ tái sử dụng list:

~~~java
List<String> detached =
        List.copyOf(source.subList(1, 3));
~~~

`detached` có cấu trúc độc lập (khi source mutable và không có concurrent mutation) và không giữ tham chiếu backing container cũ để truy cập lát đó. Nhưng các **phần tử mutable** vẫn chia sẻ nếu không deep copy.

### 6.3. Memory retention của view

Một `subList` nhỏ có thể giữ backing `ArrayList` rất lớn còn sống. Ví dụ giữ 10 phần tử từ một list chứa hàng triệu phần tử rồi loại tham chiếu tới list lớn; nếu `subList` còn giữ backing list, JVM có thể vẫn chưa thu hồi được toàn bộ mảng backing.

Khi chỉ cần một lát nhỏ sống lâu, **copy lát nhỏ** thường tốt hơn về memory retention:

~~~java
List<Order> tenRows =
        new ArrayList<>(largeBatch.subList(from, to));
~~~

Chi phí copy chỉ tỉ lệ với số phần tử trong lát, không phải số phần tử trong list gốc. Cần đo heap thực tế với workload và implementation đang dùng.

### 6.4. `Arrays.asList` là fixed-size view

~~~java
String[] array = {"A", "B"};
List<String> fixed = Arrays.asList(array);

array[0] = "X";
System.out.println(fixed.get(0)); // X

fixed.set(1, "Y");
System.out.println(array[1]); // Y

fixed.add("C"); // UnsupportedOperationException
~~~

`Arrays.asList` **không copy mảng** và **không phải fully immutable list**: được phép `set` nhưng không `add/remove` (thay đổi kích thước). Cần chú ý khi truyền một array do thư viện khác tái sử dụng.

### 6.5. `Map.keySet()`, `values()`, `entrySet()` là live views

~~~java
Map<String, Long> totals = new HashMap<>();
totals.put("HCM", 100L);
totals.put("HN", 200L);

Set<String> keys = totals.keySet();
totals.put("DN", 300L);
// keys giờ chứa DN.

keys.remove("HN");
// totals cũng mất mapping HN.
~~~

`keySet()` không phải bản copy tập khóa. Xóa qua view thường **xóa mapping gốc**; `values()` và `entrySet()` cũng liên hệ trực tiếp với map và có những thao tác sửa tùy implementation. Nếu chỉ muốn một tập keys tách biệt:

~~~java
Set<String> stableKeys = Set.copyOf(totals.keySet());
~~~

Với `Set.copyOf`, thứ tự iteration không được đảm bảo. Nếu cần thứ tự đã chốt, dùng `TreeSet` với comparator hoặc tạo snapshot có trật tự được định nghĩa rõ.

### 6.6. Iterator fail-fast không là cơ chế khóa

Một iterator trên `ArrayList`/`HashMap` có thể phát hiện structural modification ngoài iterator bằng `ConcurrentModificationException`, nhưng hành vi phát hiện **best-effort** và không được dùng làm điều kiện bảo đảm thread-safety. Khi cần đọc snapshot, hãy copy dưới đồng bộ phù hợp; khi cần cập nhật song song, chọn cấu trúc và protocol ownership tương ứng.


## 7. Sao chép nông, phần tử mutable và tính bất biến theo nhiều cấp

### 7.1. List đã khóa thao tác thêm/xóa nhưng phần tử vẫn đổi

~~~java
List<StringBuilder> source =
        new ArrayList<>(List.of(new StringBuilder("HCM")));
List<StringBuilder> snapshot = List.copyOf(source);

source.get(0).append("-UPDATED");
System.out.println(snapshot.get(0)); // HCM-UPDATED
~~~

`List.copyOf` không sao chép `StringBuilder`. Nó giữ một **tham chiếu tới chính đối tượng phần tử**. Vì vậy có hai khái niệm độc lập:

- **Structural snapshot:** danh sách phần tử và thứ tự của các **tham chiếu** không thay đổi do mutate backing container sau copy.
- **Value snapshot:** mọi giá trị nghiệp vụ được quan sát qua phần tử cũng không thay đổi.

Muốn bảo vệ doanh thu theo đơn, chỉ copy `List<MutableOrder>` chưa đủ nếu `MutableOrder.amount` còn có setter.

### 7.2. Record không tự biến graph lồng nhau thành immutable

~~~java
record Batch(List<String> orderIds) {}

List<String> ids = new ArrayList<>(List.of("O01"));
Batch unsafe = new Batch(ids);

ids.add("O02");
System.out.println(unsafe.orderIds()); // [O01, O02]
~~~

`Batch` là `record`, nhưng trường `orderIds` vẫn giữ reference mutable. Viết defensive copy trong compact constructor:

~~~java
record Batch(List<String> orderIds) {
    public Batch {
        orderIds = List.copyOf(orderIds);
    }
}

List<String> ids = new ArrayList<>(List.of("O01"));
Batch safe = new Batch(ids);
ids.add("O02");

System.out.println(safe.orderIds()); // [O01]
~~~

Ở đây `String` immutable, nên copy cấu trúc là đủ cho danh sách ID. Nếu là `List<MutableOrder>`, cần chuyển sang immutable DTO/record đã chốt hoặc sao chép từng phần tử.

### 7.3. Nested collections: một lớp copy là chưa đủ

~~~java
List<List<String>> source = new ArrayList<>();
List<String> inner = new ArrayList<>(List.of("O01"));
source.add(inner);

List<List<String>> shallow = List.copyOf(source);
List<List<String>> detached = source.stream()
        .map(List::copyOf)
        .toList();

inner.add("O02");

System.out.println(shallow.get(0));  // [O01, O02]
System.out.println(detached.get(0)); // [O01]
~~~

`shallow` chỉ cố định **list ngoài**. `detached` tạo bản unmodifiable của mỗi list trong, rồi terminal `toList()` tạo list ngoài unmodifiable. Cách đó đủ cho cấu trúc `List<List<String>>` khi mọi `String` immutable. Nếu có object mutable sâu hơn, phải xác định mức copy cần thiết.

### 7.4. Chính sách deep copy phải xuất phát từ business semantics

Không có một phương thức `deepCopy()` chung cho mọi object graph Java. Với dữ liệu xử lý:

1. **Xác định trường có quyền thay đổi:** `amountCents`, `region`, metadata revision, timestamp...
2. **Xác định trường không cần chia sẻ:** collections, arrays, mutable builder, map values.
3. **Chuyển sang kiểu value bất biến khi có thể:** Java records với primitive/String/Instant/BigDecimal bất biến.
4. **Copy các cấu trúc lồng nhau tại ranh giới ownership.**
5. **Giữ identity có chủ đích** nếu semantics thật sự yêu cầu một đối tượng chung; đừng copy những state handles có giao thức cập nhật riêng.

Sao chép không đầy đủ có thể tạo lỗi tinh vi hơn không sao chép: reviewer thấy `List.copyOf` và tưởng mọi dữ liệu “đã khóa”, trong khi `MutableOrder` bên trong vẫn bị worker khác sửa.

## 8. Phân biệt snapshot dữ liệu, view dữ liệu và stream pipeline

### 8.1. `stream().toList()` là kết quả terminal, không phải live view

~~~java
List<Integer> source =
        new ArrayList<>(List.of(1, 2, 3));

List<Integer> even = source.stream()
        .filter(x -> x % 2 == 0)
        .toList();

source.add(4);
System.out.println(even); // [2]
~~~

Khi đã chạy terminal `toList()`, `even` là **danh sách unmodifiable đã materialize** trong tình huống này, không theo dõi các lần `add` về sau ở `source`. `toList()` không deep-copy phần tử nếu là object mutable.

`Collectors.toList()` không có cam kết API rằng kết quả là mutable, serializable hay một implementation cụ thể. Nếu muốn một `ArrayList` mutable có chủ đích:

~~~java
List<Integer> working = source.stream()
        .filter(x -> x % 2 == 0)
        .collect(Collectors.toCollection(ArrayList::new));
~~~

Trong Java 17 cần import `java.util.stream.Collectors` cho ví dụ `collect(...)`.

### 8.2. Stream là lazy, không dùng mutation làm biến số ẩn

~~~java
Stream<Order> pending = orders.stream()
        .filter(order -> order.amountCents() > 0);
// Chưa có terminal operation ở đây.
~~~

Nếu một thread hoặc stage khác mutate collection khi stream chưa bắt đầu/đang chạy, không được giả định pipeline sẽ xử lý cùng một snapshot. Phải chốt dữ liệu đầu vào hoặc dùng nguồn có hợp đồng concurrency rõ.

Thực hiện side effect từ `peek()`, `map()` hoặc `forEach()` làm đổi chính collection nguồn có thể phá giả định non-interference của Stream API. Đặc biệt `parallelStream()` không tạo snapshot và **không** biến `ArrayList` thành thread-safe.

### 8.3. Stream output order và reproducibility

Một `List.copyOf` không bảo đảm comparator hoặc business order; nó giữ thứ tự collection đầu vào tại lúc tạo đối với `List`, nhưng thứ tự đầu vào có thể đã bị `sort` hoặc merge khác thay đổi.

Với các phép **first/last**, top-K khi bằng điểm, window boundaries hoặc xuất file deterministic, phải chốt **comparator/tie-breaker**. Copy cấu trúc chỉ giữ một thứ tự **đã có**, không làm thứ tự đó đúng về nghiệp vụ.

### 8.4. Map views trong Stream

~~~java
Map<String, Long> totals = new HashMap<>();
totals.put("HCM", 100L);
totals.put("HN", 200L);

Set<String> liveKeys = totals.keySet();
List<String> namesNow = totals.keySet().stream()
        .sorted()
        .toList();
~~~

- `liveKeys` vẫn là view có liên kết với map.
- `namesNow` đã materialize thành một list unmodifiable theo thứ tự sort hiện tại.
- Nếu map được mutate đồng thời lúc terminal operation đang đọc, không có bảo đảm snapshot nhất quán từ `HashMap`.

Sử dụng `new HashMap<>(totals)`/`Map.copyOf(totals)` **khi đã có ranh giới nhất quán**, không dùng chúng để “cứu” một nguồn map đang thay đổi mà không đồng bộ.

## 9. Java 17 hoàn chỉnh: kiểm chứng alias, shallow copy, view và snapshot

Chương trình sau không dùng thư viện ngoài. Nó mô phỏng việc reader tạo một batch đơn hàng, nhiều consumer nhận reference, rồi reader sửa list. Ví dụ cũng có `subList`, `Map.keySet`, `Arrays.asList` và nested mutable values.

**Ràng buộc ví dụ:** `Order` là một record chứa `String` và `long`, không chứa phần tử mutable. Do đó khi một `List<Order>` được sao chép theo cấu trúc, các giá trị `Order` không bị thay đổi nội tại sau copy. Chương trình minh họa **trên một JVM và một thread**; không chứng minh tính đúng của snapshot đồng thời hoặc distributed checkpoint.

### 9.1. Mã có thể chạy độc lập

~~~java
import java.util.*;
import java.util.concurrent.atomic.AtomicReference;

public final class CollectionOwnershipExample {
    private CollectionOwnershipExample() {}

    public record Order(
            String orderId, String region, long amountCents) {
        public Order {
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(region, "region");
            if (amountCents < 0) {
                throw new IllegalArgumentException("Negative amount");
            }
        }
    }

    public record OrderBatch(
            String sourceCut, List<Order> rows) {
        public OrderBatch {
            Objects.requireNonNull(sourceCut, "sourceCut");
            rows = List.copyOf(
                    Objects.requireNonNull(rows, "rows"));
        }
    }

    private static void check(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        ArrayList<Order> source = new ArrayList<>(List.of(
                new Order("O01", "HCM", 100),
                new Order("O02", "HN", 200),
                new Order("O03", "HCM", 300)));

        List<Order> alias = source;
        List<Order> shallow = new ArrayList<>(source);
        List<Order> snapshot = List.copyOf(source);
        List<Order> readOnlyView =
                Collections.unmodifiableList(source);
        List<Order> slice = source.subList(0, 2);

        // Thay một phần tử trong backing collection.
        source.set(0, new Order("O01", "DN", 150));

        check(alias.get(0).amountCents() == 150,
                "Alias did not see mutation");
        check(readOnlyView.get(0).amountCents() == 150,
                "Unmodifiable view did not see mutation");
        check(slice.get(0).amountCents() == 150,
                "SubList did not see backing set()");
        check(shallow.get(0).amountCents() == 100,
                "Shallow list copy changed unexpectedly");
        check(snapshot.get(0).amountCents() == 100,
                "Immutable list snapshot changed");

        // Ghi qua subList sửa thẳng backing list.
        slice.set(1, new Order("O02", "HCM", 220));
        check(source.get(1).amountCents() == 220,
                "subList set() did not update parent");

        List<Order> detachedSlice = List.copyOf(slice);

        // Chỉ dùng slice trước khi thay đổi cấu trúc nguồn.
        source.add(new Order("O04", "DN", 400));
        check(detachedSlice.size() == 2
                        && detachedSlice.get(1)
                                .amountCents() == 220,
                "Detached subList did not stay stable");
        check(readOnlyView.size() == 4,
                "Backed view did not reflect add");

        boolean readOnlyRejected = false;
        try {
            readOnlyView.add(new Order("INVALID", "HN", 1));
        } catch (UnsupportedOperationException expected) {
            readOnlyRejected = true;
        }
        check(readOnlyRejected,
                "Unmodifiable view allowed add");

        // Compact record defensive copy: reader có thể clear
        // source, nhưng batch đã bàn giao không mất rows.
        OrderBatch handoff = new OrderBatch("cut-001", source);
        AtomicReference<OrderBatch> published =
                new AtomicReference<>(handoff);
        source.clear();

        check(readOnlyView.isEmpty(),
                "View did not reflect source.clear()");
        check(published.get().rows().size() == 4,
                "Handoff lost rows after source.clear()");

        Map<String, Long> byRegion = new TreeMap<>();
        for (Order order : published.get().rows()) {
            byRegion.merge(
                    order.region(),
                    order.amountCents(),
                    Math::addExact);
        }
        check(byRegion.equals(Map.of(
                "DN", 550L,
                "HCM", 520L)), "Unexpected regional sum");

        // Map views liên kết với backing map.
        Map<String, Long> totals = new LinkedHashMap<>();
        totals.put("HCM", 100L);
        totals.put("HN", 200L);

        Map<String, Long> mapCopy =
                new LinkedHashMap<>(totals);
        Map<String, Long> mapSnapshot =
                Map.copyOf(totals);
        Map<String, Long> mapReadOnlyView =
                Collections.unmodifiableMap(totals);
        Set<String> keyView = totals.keySet();

        totals.put("DN", 300L);
        check(mapReadOnlyView.containsKey("DN"),
                "UnmodifiableMap did not reflect backing put");
        check(!mapCopy.containsKey("DN")
                        && !mapSnapshot.containsKey("DN"),
                "Map copies changed after source mutation");

        keyView.remove("HN");
        check(!totals.containsKey("HN")
                        && mapCopy.containsKey("HN")
                        && mapSnapshot.containsKey("HN"),
                "keySet() did not behave as backed view");

        // Arrays.asList là fixed-size backed list, không
        // phải snapshot của array.
        String[] rawArray = {"A", "B"};
        List<String> fixed = Arrays.asList(rawArray);
        fixed.set(0, "X");
        check("X".equals(rawArray[0]),
                "Arrays.asList did not write to array");

        boolean addRejected = false;
        try {
            fixed.add("C");
        } catch (UnsupportedOperationException expected) {
            addRejected = true;
        }
        check(addRejected,
                "Arrays.asList allowed size change");

        // Outer List.copyOf vẫn chia sẻ mutable inner list.
        List<List<String>> nested = new ArrayList<>();
        nested.add(new ArrayList<>(List.of("v1")));

        List<List<String>> shallowOuter = List.copyOf(nested);
        List<List<String>> detachedNested = nested.stream()
                .map(List::copyOf)
                .toList();

        nested.get(0).add("v2");
        check(shallowOuter.get(0).size() == 2,
                "Shallow snapshot did not share child");
        check(detachedNested.get(0).size() == 1,
                "Nested copy still shared mutable child");

        boolean nullRejected = false;
        try {
            List.copyOf(Arrays.asList("ok", null));
        } catch (NullPointerException expected) {
            nullRejected = true;
        }
        check(nullRejected, "List.copyOf accepted null");

        System.out.println("ALIAS_UPDATED=true");
        System.out.println("BACKED_VIEW_UPDATED=true");
        System.out.println("SHALLOW_COPY_STABLE=true");
        System.out.println("LIST_SNAPSHOT_STABLE=true");
        System.out.println("SUBLIST_WRITES_PARENT=true");
        System.out.println("DETACHED_SUBLIST_STABLE=true");
        System.out.println("VIEW_FOLLOWS_CLEAR=true");
        System.out.println("BATCH_SURVIVES_CLEAR=true");
        System.out.println("MAP_KEY_VIEW_REMOVES_PARENT=true");
        System.out.println("MAP_COPIES_STABLE=true");
        System.out.println("ARRAY_VIEW_WRITES_ARRAY=true");
        System.out.println("NESTED_SHALLOW_SHARES_CHILD=true");
        System.out.println("NESTED_COPY_STABLE=true");
        System.out.println("UNMODIFIABLE_REJECTS_ADD=true");
        System.out.println("NULL_REJECTED_BY_COPYOF=true");
        System.out.println("BATCH_SUM_BY_REGION=" + byRegion);
        System.out.println("CHECKS=PASS");
    }
}
~~~

### 9.2. Kết quả kỳ vọng

~~~text
ALIAS_UPDATED=true
BACKED_VIEW_UPDATED=true
SHALLOW_COPY_STABLE=true
LIST_SNAPSHOT_STABLE=true
SUBLIST_WRITES_PARENT=true
DETACHED_SUBLIST_STABLE=true
VIEW_FOLLOWS_CLEAR=true
BATCH_SURVIVES_CLEAR=true
MAP_KEY_VIEW_REMOVES_PARENT=true
MAP_COPIES_STABLE=true
ARRAY_VIEW_WRITES_ARRAY=true
NESTED_SHALLOW_SHARES_CHILD=true
NESTED_COPY_STABLE=true
UNMODIFIABLE_REJECTS_ADD=true
NULL_REJECTED_BY_COPYOF=true
BATCH_SUM_BY_REGION={DN=550, HCM=520}
CHECKS=PASS
~~~

### 9.3. Vì sao thứ tự thao tác trong ví dụ rất quan trọng?

1. Đầu tiên ta dùng `source.set`, tức **không thay đổi kích thước**. `subList` còn có backing hợp lệ để quan sát `set`.
2. `slice.set` sửa phần tử thứ hai, phản ánh ngay vào `source`.
3. Ta tạo `detachedSlice` **trước** khi `source.add`. Sau structural modification bên ngoài subList, chương trình **không dùng slice nữa** vì không có ngữ nghĩa ổn định để dựa vào.
4. `readOnlyView` vẫn liên kết với source nên phản ánh `add` và `clear`.
5. `OrderBatch` dùng `List.copyOf` trong constructor; cùng các record `Order` bất biến theo trường, nó bảo vệ cả cấu trúc lẫn giá trị nghiệp vụ của batch trong ví dụ.
6. `AtomicReference<OrderBatch>` minh họa cách công bố **một tham chiếu tới batch đã đóng** trong JVM. Không nên suy ra nó là checkpoint hoặc distributed commit.
7. Với map, `keySet.remove("HN")` làm map gốc mất mapping HN, nhưng hai map được copy trước đó vẫn giữ HN.
8. List ngoài được copy nhưng list con còn mutable sẽ vẫn thay đổi; phải sao chép ở đúng cấp dữ liệu cần bảo vệ.

### 9.4. Các giới hạn chưa được code giải quyết

- Không có concurrent mutation trong lúc copy; nếu có phải đồng bộ hoặc dùng cơ chế snapshot nhất quán.
- Không có heap benchmark, network serialization, source offset hay sink commit.
- `OrderBatch` chụp những record đã có, không chứng minh input source cut đủ partition/không trùng event.
- `AtomicReference` chỉ là atomic get/set một reference, không làm các side effects khác xảy ra atomically cùng nó.
- Các trường trong `Order` là immutable trong ví dụ. Đổi `String region` thành `StringBuilder region` mà không copy sẽ làm giả định này không còn đúng.
- `Map.copyOf` không cam kết thứ tự iteration; muốn output deterministic phải sắp theo comparator.
- `Math.addExact` bảo vệ sum `long` khỏi overflow; phép tính thực tế còn phải bảo đảm currency/scale và source/dedup/revision đúng.


## 10. Ranh giới ownership trong pipeline DATA_PROCESSING

**Ownership** trả lời: thành phần nào được phép thay đổi một collection và quyền đó chuyển cho thành phần khác vào lúc nào? Nếu không rõ ownership, một list “đầu vào” có thể trở thành state ẩn được chia sẻ qua các operator.

### 10.1. Handoff an toàn

~~~mermaid
flowchart LR
    A["Reader sở hữu mutable batch"] --> B["Validate/normalize"]
    B --> C["Chốt source cut và dữ liệu hợp lệ"]
    C --> D["Defensive copy hoặc chuyển ownership"]
    D --> E["Immutable batch DTO"]
    E --> F["Filter/aggregate"]
    F --> G["Snapshot group totals"]
    G --> H["Quality gate / publication"]
~~~

Có hai chiến lược:

**Chuyển ownership không copy:** reader trao một mutable list cho consumer và **cam kết không thay đổi nó nữa**. Consumer thành owner mới; phù hợp khi data buffer được chuyển hẳn, không bị pool tái sử dụng. Giao thức quản lý quyền phải rõ ràng, nhất là khi asynchronous.

**Copy khi handoff:** reader giữ quyền tái sử dụng list, consumer nhận một bản `List.copyOf` hoặc `new ArrayList<>` độc lập. Chọn unmodifiable list nếu chỉ đọc; chọn mutable list nếu consumer cần sort/remove tại chỗ.

### 10.2. View có lifetime ngắn

`subList` hợp lý cho xử lý đồng bộ trong một scope chỉ có một owner:

~~~java
List<Order> part =
        batch.subList(fromInclusive, toExclusive);
processImmediately(part);
// Không mutate cấu trúc batch từ bên ngoài part.
~~~

Nếu `processImmediately` giữ tham chiếu để xử lý bất đồng bộ, phải kiểm soát backing lifetime. Khi bàn giao sang queue thường chọn:

~~~java
List<Order> detached = List.copyOf(
        batch.subList(fromInclusive, toExclusive));
boundedQueue.put(detached);
~~~

`detached` độc lập về cấu trúc khi copy từ nguồn mutable ổn định. `Order` phải bất biến về các trường được xử lý, và queue phải có capacity/backpressure phù hợp.

### 10.3. Viết hợp đồng API rõ ràng

| API | Điều cần mô tả |
| --- | --- |
| `readBatch()` | Snapshot bất biến hay buffer được tái sử dụng? |
| `filter(records)` | Trả list mới hay view? Có mutate source không? |
| `group(records)` | Có giữ tham chiếu phần tử sau khi return? |
| `getCurrentState()` | Trả backed view, mutable map hay consistent snapshot? |
| `publish(batch)` | Caller được mutate batch sau khi gọi không? |
| `getKeys()` | Tập keys tách biệt hay live keySet view? |

Tên `getOrders()` không cho biết ownership. Nếu một public API trả list mutable nội bộ, caller có thể gọi `clear` và xóa state của component. Nếu trả backed unmodifiable view nhưng tài liệu gọi đó là snapshot, người dùng có thể đọc hai giá trị từ **hai thời điểm khác nhau** mà không biết.

### 10.4. Defensive copy cả khi nhận lẫn khi trả mảng

~~~java
record BinaryValue(byte[] payload) {
    public BinaryValue {
        payload = payload.clone();
    }

    @Override
    public byte[] payload() {
        return payload.clone();
    }
}
~~~

Copy trong constructor ngăn caller sửa input array sau construction; copy trong accessor ngăn caller sửa array nội bộ. Chỉ copy một chiều vẫn để hở alias. Cơ chế tương tự với `Date`, mutable DTO, nested maps/lists hoặc mảng trong record.

Không copy mọi thứ một cách mù quáng: những value objects đã immutable và quyền sở hữu rõ có thể được chia sẻ an toàn mà không tạo allocation mới.

## 11. Batch: copy tại đúng ranh giới, không mỗi operator

Một batch job có thể xử lý hàng triệu dòng. Mỗi lần `new ArrayList<>(source)` sao chép n references. Nếu tám stages cùng copy một list lớn mà không cần thiết, chi phí allocation và GC tăng dù business data không đổi.

### 11.1. Mô hình pipeline

~~~text
File reader
  -> mutable parsing buffer [owner: reader]
  -> normalized immutable record batch [handoff]
  -> filter/map/summarize [owner: processing stage]
  -> group totals snapshot [handoff]
  -> sink staging + manifest
~~~

Ở ranh giới reader → processor, nếu reader sẽ tái sử dụng buffer, cần snapshot hoặc chuyển ownership độc quyền. Giữa những operator **tuần tự trong cùng owner**, có thể giữ một working list hoặc dùng Stream API để không materialize list sau mỗi `filter`/`map`:

~~~java
Map<String, Long> totals = immutableBatch.stream()
        .filter(o -> o.amountCents() > 0)
        .collect(Collectors.groupingBy(
                Order::region,
                Collectors.summingLong(Order::amountCents)));
~~~

Ví dụ này chỉ nêu cách xây pipeline. Với doanh thu có thể vượt giới hạn `long`, `Collectors.summingLong` không tự cung cấp overflow guard; cần số học kiểm soát tràn/scale/currency và đối soát nguồn.

### 11.2. Partition slicing và memory retention

Giả sử một batch có 1 triệu phần tử nhưng chỉ cần giữ 100 phần tử để retry:

- `subList(0,100)` có thể giữ backing array rất lớn còn sống.
- `new ArrayList<>(batch.subList(0,100))` chỉ copy khoảng 100 references, không cần giữ backing container lớn cho lát dữ liệu đó.
- Nếu phần tử chứa payload mutable, phải copy/serialize payload theo contract để giá trị cũng không thay đổi.

View thường tiết kiệm allocation khi tạo, nhưng có thể làm tăng **retained heap trong lifetime dài**. Đo memory retention thay vì chỉ nhìn số lượng object view.

### 11.3. Retry cần source snapshot bền vững

Nếu batch đã checkpoint `sourceCut=42` nhưng một alias bị reader chuyển sang dữ liệu `sourceCut=43`, retry có thể tính trên tập sai. Một immutable batch trong JVM giúp chống lỗi alias nhưng **không tạo snapshot bền vững trên database/object storage**. End-to-end replay còn phải dựa trên manifest, source offsets và dữ liệu có thể đọc lại.

## 12. Streaming: keyed state, watermark và snapshot theo cut

Một streaming operator có thể giữ:

~~~java
Map<GroupKey, Totals> currentTotals =
        new HashMap<>();
Set<GroupKey> currentKeys = currentTotals.keySet();
~~~

Nếu `currentKeys` được đưa cho checkpoint/audit thread và state tiếp tục mutate, thread đó có thể thấy key set thay đổi. Nó không phải một snapshot nhất quán của checkpoint.

### 12.1. Copy map không tự chốt một transaction

Giả sử chuyển đóng góp từ HCM sang DN:

~~~text
t0: HCM=(10000,2), DN=(0,0)
t1: retract old HCM -> HCM=(6000,1)
t2: apply new DN -> DN=(4000,1)
~~~

Nếu một stage chụp HCM ở t1 và DN ở t2, kết quả có thể pha trộn các trạng thái. Việc gọi `Map.copyOf(currentTotals)` **trong lúc operator đang cập nhật nhiều khóa** không tự tạo transaction xuyên các cập nhật đó.

Cần một ranh giới nhất quán:

1. Chốt checkpoint/barrier có thẩm quyền của engine.
2. Dừng mutation trong lúc snapshot toàn state cần chốt dưới lock/owner độc quyền.
3. Dùng MVCC/consistent snapshot được state backend hỗ trợ.
4. Tái dựng từ event log theo `sourceCut` và state/revision version rõ ràng.

Trong JVM đơn luồng có thể chụp snapshot **giữa hai logical events** khi state đã ổn định. Với nhiều workers, chụp map ở các thời điểm bất kỳ **không** bảo đảm consistent cut toàn cục.

### 12.2. Bounded queue và immutable handoff

Nếu producer nhanh hơn consumer, sao chép batch rồi đưa vào một queue vô hạn chỉ làm tăng heap. Cần:

- Bounded queue, backpressure/rate limiting.
- Batch bất biến sau bàn giao.
- Offset commit phù hợp với state/sink durability.
- Dedup/revision guard cho replay.
- Retention, watermark, timer/window state chính xác.

**Immutable collection không bảo đảm exactly-once.** Nó ngăn một lớp lỗi alias trong bộ nhớ, còn delivery semantics phụ thuộc source/checkpoint/sink.

### 12.3. Window state và live map view

`Map<WindowKey,List<Event>>` có thể giữ các cửa sổ đang mở. Khi watermark tiến, operator xóa state cửa sổ đã đóng. Một backed `entrySet` được một thread khác duyệt lúc đó có thể thay đổi, mất tính ổn định. Nếu muốn công bố kết quả tại thời điểm window hoàn tất, hãy dùng **result value đã chốt** hoặc cơ chế checkpoint/snapshot của engine.

Nếu window có nhiều event, sao chép mọi raw event mỗi lần emit cũng đắt. Với những phép hỗ trợ, giữ **incremental accumulator** như `(sum,count)`, đồng thời bảo vệ khả năng retraction/correction theo hợp đồng.

## 13. Đồng thời: unmodifiable không có nghĩa thread-safe

### 13.1. Wrapper không khóa backing source

~~~java
List<Order> backing = new ArrayList<>();
List<Order> view =
        Collections.unmodifiableList(backing);
~~~

Dù reader chỉ dùng `view.get()`, nếu writer gọi `backing.add()` mà không đồng bộ, view **không** có bảo đảm snapshot nhất quán hoặc memory visibility. Wrapper chỉ từ chối mutate qua interface view.

### 13.2. Copy dưới đồng bộ được tất cả writers tuân thủ

~~~java
List<Order> snapshot;
synchronized (guard) {
    snapshot = List.copyOf(sharedMutableOrders);
}
~~~

Mọi writer phải mutate `sharedMutableOrders` dưới **cùng `guard`** hoặc một giao thức tương đương. Nếu writer bỏ qua lock, copy vẫn có data race. Kể cả khi list snapshot ổn định, phần tử mutable bên trong cần một chính sách riêng.

`Collections.synchronizedList` bảo vệ một số phương thức qua wrapper, nhưng khi **duyệt toàn list bằng iterator/stream**, phải tuân thủ đồng bộ ngoài theo hướng dẫn của wrapper. Các lời gọi `get` riêng lẻ an toàn không đồng nghĩa đọc cả tập như một transaction.

### 13.3. Atomic publication của immutable list

~~~java
AtomicReference<List<Order>> published =
        new AtomicReference<>(List.of());

// Writer đã hoàn tất candidate thuộc quyền sở hữu của mình.
List<Order> next = List.copyOf(candidate);
published.set(next);

// Reader lấy một reference đã được công bố.
List<Order> current = published.get();
long size = current.size();
~~~

Khi phần tử là immutable records và candidate không mutate đồng thời lúc copy, reader có thể đọc một batch ổn định trong một JVM. `AtomicReference` bảo đảm atomic get/set reference và safe publication nhưng **không** làm những dữ liệu khác/sink write được commit trong cùng transaction.

### 13.4. `CopyOnWriteArrayList`

`CopyOnWriteArrayList` thích hợp cho **read-heavy, write-rare** như danh sách listeners nhỏ. Iterator duyệt snapshot của backing array tại lúc tạo; mutation sau đó không được iterator ấy nhìn thấy. Nhưng mỗi mutation thường copy cả backing array, nên cập nhật liên tục trên list hàng triệu record là rất tốn `O(n)`/write.

Nó cũng không deep-copy element. Nếu element mutable, iterator dù giữ snapshot cấu trúc vẫn có thể quan sát thay đổi bên trong element.

### 13.5. `ConcurrentHashMap` không tự cho global snapshot

`ConcurrentHashMap.keySet()`, `values()`, `entrySet()` hỗ trợ truy cập đồng thời theo hợp đồng, nhưng iterator **weakly consistent**: có thể thấy một phần thay đổi và **không đại diện một lát cắt atomic của toàn map**.

~~~java
Map<Key, Value> copy =
        Map.copyOf(concurrentMap);
~~~

Lệnh trên cũng **không tự biến các cập nhật đồng thời thành transaction snapshot**. Với báo cáo tài chính/consistent checkpoint, cần ranh giới commit/epoch, MVCC hoặc versioned state phù hợp. `ConcurrentHashMap` không chấp nhận null key/value, cũng làm thay đổi hợp đồng dữ liệu so với `HashMap`.


## 14. Phân tán: object identity không đi qua mạng

Trong hệ nhiều JVM, mỗi worker thường deserialize bytes thành **các Java object riêng**. Một `List` trong worker A không tự là cùng object với `List` trong worker B, dù các record có cùng `orderId`. Tuy nhiên, **alias bên trong từng worker** vẫn có thể gây lỗi:

- Parser tái sử dụng buffer nhưng accumulator giữ tham chiếu tới payload cũ.
- Partial map được bàn giao cho thread gửi network nhưng task còn mutate nó.
- Một view state được đưa cho auditor trong lúc operator sửa state.
- Hai asynchronous callbacks cùng giữ `List<MutableEvent>` và có thể sửa nó.

### 14.1. Serialization không đảm bảo source cut đúng

Network serialization có thể tạo đối tượng mới ở máy nhận, nhưng nếu máy gửi serialize state **xen giữa các thao tác cập nhật**, object mới vẫn chỉ là **ảnh không nhất quán**. Cần xác minh:

1. Source snapshot/offset range hoặc checkpoint đúng mốc.
2. Partition ownership và không tính trùng cùng entity.
3. Key serializer, schema, rule version, currency đồng nhất.
4. State checkpoint và sink commit cùng một ranh giới logic.
5. Retry/rebalance không gửi lại contribution như một đóng góp mới.

**Copy object khác với chốt một distributed snapshot.**

### 14.2. Đóng partial map trước khi gửi

~~~java
Map<GroupKey, Totals> partial =
        Map.copyOf(mutableAccumulator);

sender.submit(new PartialResult(
        sourceCutId, partitionId, ruleVersion, partial));
~~~

Đoạn **mã ý tưởng** trên giả định map đã hoàn tất và không bị mutate đồng thời. Nếu `Totals` là mutable accumulator, `Map.copyOf` vẫn dùng chung value. Nên chuyển sang `record Totals(long sumCents,long count)` hoặc copy value theo policy trước khi gửi.

Để reducer không tính trùng, partial còn cần `sourceCutId`, `partitionId`, `ruleVersion` và commit/idempotency metadata. Hai partial của cùng partition do retry **không được cộng cả hai**. Snapshot cấu trúc đúng không tự giải quyết duplicate contribution.

### 14.3. Rebalance cần owner fencing

Khi shard chuyển worker A → B, local copy chỉ bảo vệ object graph trong một worker. Nếu A vẫn phát side effects sau khi B tiếp quản, cần **owner epoch/fencing token và conditional commit**. Không sửa được giao thức distributed state bằng cách thay `new HashMap<>(...)` thành `Map.copyOf(...)`.

## 15. Chi phí: cân bằng copy, view và lifetime

| Lựa chọn | Thời gian tạo gần đúng | Bộ nhớ thêm | Đánh đổi |
| --- | --- | --- | --- |
| Gán alias | `O(1)` | Reference mới rất nhỏ | Chia sẻ mutation |
| `new ArrayList<>(n elements)` | `O(n)` copy references | Mảng n references + overhead | Shallow |
| `List.copyOf(mutable n elements)` | Thường `O(n)` | Unmodifiable container mới | Reject null, shallow |
| `Collections.unmodifiableList(source)` | Thường `O(1)` | Wrapper nhỏ | Live backing |
| `source.subList(a,b)` | Thường `O(1)` | View nhỏ | Backing retention/invalidation |
| Copy lát `k` phần tử | `O(k)` | Container cho k references | Element mutable cần copy riêng |
| `Arrays.asList(array)` | Không copy array | Wrapper nhỏ | Fixed-size backed array |
| Deep copy object graph | Phụ thuộc graph/bytes | Có thể lớn | Đòi hỏi policy |
| `CopyOnWriteArrayList.add` | Thường `O(n)` mỗi write | Copy mảng backing | Hợp read-heavy/write-rare |
| `Map.copyOf(mutableMap)` | Thường `O(n)` entries | Mapping container | Shallow, không bảo đảm iteration order |

Đây là **độ phức tạp khái quát**, không phải benchmark/cam kết triển khai. `List.copyOf` có thể reuse collection đầu vào đã unmodifiable; runtime có thể dùng representation tối ưu.

### 15.1. Ví dụ memory budget minh họa

Một list có một triệu references có thể cần **vài MiB** riêng cho backing array, tùy compressed references, object alignment và JVM. Copy list năm lần có thể tạo năm arrays bổ sung, nhưng **không mặc nhiên nhân bản năm lần mọi object `Order`**.

Ngược lại, chỉ giữ `subList` 20 phần tử có thể giữ backing array của list một triệu phần tử. Copy 20 phần tử tốn ít thời gian hơn việc giữ cả backing array trong suốt lifetime dài của kết quả.

### 15.2. Đo điều gì để quyết định?

- Allocation rate, bytes phân bổ theo batch.
- Peak heap, GC pause, object lifetime.
- Retained heap của `subList`/view.
- Thời gian copy, serialize, deserialize.
- Latency p95/p99, throughput, backpressure, queue depth.
- Dung lượng batch/shard và số phần tử mutable lồng nhau.
- Kết quả sum/count/keys có tái lập khi retry/repartition không.

Tối ưu phải giữ **tính đúng và chi phí toàn pipeline**, không chỉ giảm allocations trong một method. Một bản copy thêm vài MiB có thể hợp lý nếu loại lỗi mutable-state sharing; copy cả list lớn chỉ để gọi `size()` có thể không cần.

## 16. Bảng lựa chọn theo tình huống

| Bối cảnh | Ưu tiên cân nhắc | Vì sao |
| --- | --- | --- |
| Một method chỉ đọc source ổn định | Alias/reference | Không cần copy |
| Consumer độc quyền mutable working list | Chuyển ownership hoặc `new ArrayList<>(...)` | Cho phép sort/remove |
| Reader sẽ tái sử dụng buffer | `List.copyOf` immutable DTOs | Handoff tách backing |
| API read-only nhưng muốn phản ánh state hiện hành | `Collections.unmodifiableList` | Live view có chủ đích |
| Cần snapshot ở một thời điểm | Copy dưới consistent cut + immutable elements | Ổn định khi input đổi |
| Xử lý ngay một đoạn list trong cùng owner | `subList` | Tránh allocation |
| Giữ một đoạn nhỏ lâu, source lớn | Copy đoạn nhỏ | Tránh retained memory |
| Có mảng cần dùng fixed-size list | `Arrays.asList` | Backed array, `set` hai chiều |
| Cần chỉnh sửa map độc lập | `new HashMap<>(source)` | Tách mapping |
| Trả tập keys không cho sửa map | `Set.copyOf(map.keySet())` | Không rò live view |
| Cần thứ tự output ổn định | `TreeMap`/sort comparator | HashMap/Map.copyOf không hứa order |
| Read-heavy/write-rare listener list | `CopyOnWriteArrayList` | Iterator snapshot structure |
| Concurrent mutable keyed state | `ConcurrentHashMap`/state backend | Truy cập đồng thời, không global snapshot |
| Nested mutable values | Immutable DTO/deep copy theo cấp | Shallow copy chưa đủ |
| Distributed source-cut report | Checkpoint/versioned manifest | Java copy không đủ consistency |

### 16.1. Một quy trình quyết định

1. **Ai có thể mutate source trong lifetime của result?** Nếu không ai, reference hoặc view có thể đủ.
2. **Consumer có cần sort/add/remove?** Nếu có, chuyển ownership hoặc copy mutable.
3. **Consumer có cần giá trị chốt theo mốc?** Nếu có, tạo snapshot dưới ranh giới nhất quán.
4. **Element có mutable state không?** Nếu có, structural copy không đủ.
5. **Result được giữ lâu hoặc gửi sang thread/node khác?** Xét backing retention, safe publication, serialization.
6. **Có requirement source cut/checkpoint toàn cụm?** Cần protocol state/commit.
7. **Chi phí copy có cao không?** Đo allocation, GC, retained heap, latency rồi chọn ranh giới phù hợp.


## 17. Ma trận kiểm thử quyền sở hữu collection

| Tình huống | Tiêu chí PASS |
| --- | --- |
| `b=a` với `ArrayList` | `a==b` và mutation qua b phản ánh ở a |
| `new ArrayList<>(a)` | Thay đổi cấu trúc của a sau copy không đổi cấu trúc b |
| Element mutable | Thay đổi nội tại element có thể phản ánh ở shallow copy |
| `List.copyOf` từ mutable list | Thay đổi cấu trúc nguồn sau copy không đổi list kết quả |
| `List.copyOf` với null element | Ném `NullPointerException` |
| `List.copyOf` với immutable DTOs | Snapshot ổn định theo fields bất biến |
| `Collections.unmodifiableList(a)` | Chặn sửa qua wrapper nhưng phản ánh sửa qua a |
| `subList.set` | Sửa backing parent |
| External structural modification của backing khi giữ `subList` | Không dựa vào view sau khi bị invalidated |
| `subList` giữ lâu trên list lớn | Kiểm tra retained heap và lựa chọn copy lát nhỏ |
| `List.copyOf(source.subList(...))` | Kết quả không phụ thuộc backing structure sau copy |
| `Arrays.asList(array).set` | Thay đổi mảng nguồn |
| `Arrays.asList(...).add` | Ném `UnsupportedOperationException` |
| `Map.keySet().remove(k)` | Xóa mapping của map backing |
| `Map.copyOf(map)` | Tách mapping, không giả định iteration order |
| `Map.copyOf` có null key/value | Ném `NullPointerException` |
| Map value là list mutable | `Map.copyOf` vẫn dùng chung value object |
| `stream().toList()` | Danh sách kết quả unmodifiable và đã materialize |
| `Collectors.toList()` | Code không phụ thuộc cụ thể kiểu list/mutability |
| Concurrent writer trong lúc `List.copyOf` | Phải đồng bộ, không tự có consistent snapshot |
| `AtomicReference` publish immutable batch | Reader thấy reference đã được publish an toàn |
| `CopyOnWriteArrayList` iterator | Duyệt snapshot của backing array tại lúc tạo iterator |
| `ConcurrentHashMap` iterator | Không mặc định toàn map cùng một cut |
| Reader `clear` buffer sau handoff | Batch snapshot không mất rows |
| Source manifest thiếu partition | List copy không thể chứng minh completeness |
| Window state được mutate lúc checkpoint | Cần cut/epoch nhất quán, không chỉ view |
| Retry gửi partial thứ hai | Không merge cả hai attempts |
| Sort order khác nhau sau parallelism | Có comparator và tie-breaker rõ |
| Tràn tổng `long` | Kiểm tra `Math.addExact`/kiểu số thích hợp |
| Đơn amount=0 | Count vẫn tăng nếu đơn hợp lệ |

### 17.1. Property-based tests

Có thể sinh ngẫu nhiên danh sách đầu vào cùng chuỗi mutation rồi kiểm tra:

1. **Container separation:** sau `copy = new ArrayList<>(source)`, việc `source.add/remove/set` không đổi cấu trúc `copy`.
2. **View reflection:** các thay đổi hợp lệ ở backing list được view phản ánh; không suy ra điều này cho `subList` đã bị external structural modification.
3. **Shallow sharing:** nếu element mutable, mutation element có thể phản ánh qua bản sao nông.
4. **Snapshot với immutable values:** sau handoff, producer mutate cấu trúc source không đổi batch được công bố.
5. **Map views:** xóa key qua `keySet` ảnh hưởng backing map nhưng không ảnh hưởng map đã copy.
6. **Null policy:** đổi API từ `new ArrayList` sang `List.copyOf` không âm thầm đổi contract null.
7. **Ordering:** output dùng comparator/tie-breaker khi cần deterministic.
8. **No state exposure:** API không vô tình trả collection mutable nội bộ cho caller không được phép mutate.
9. **Retry equivalence:** hai lần xử lý cùng source cut trên snapshot hợp lệ cho cùng sum/count/group.
10. **Safe handoff:** reader không thấy partial data trước khi snapshot publish.
11. **No double contribution:** retry partition trong hệ phân tán không bị cộng hai lần.
12. **Memory lifetime:** giữ slice nhỏ không kéo theo giữ backing array cực lớn ngoài dự kiến.

Property-based tests vẫn cần **test tích hợp** cho queue, checkpoint, sink transaction và coordinator trong engine thực.

## 18. Bài tập thực hành có đáp án

### 18.1. Một biến mới có phải bản copy?

~~~java
List<String> a = new ArrayList<>(List.of("A"));
List<String> b = a;
b.add("B");
~~~

**Hỏi:** `a` chứa gì? **Đáp án:** `[A, B]`. Hai biến trỏ cùng ArrayList.

### 18.2. Shallow copy với mutable element

~~~java
StringBuilder item = new StringBuilder("HCM");
List<StringBuilder> a = new ArrayList<>(List.of(item));
List<StringBuilder> b = new ArrayList<>(a);
item.append("-UPDATED");
~~~

**Hỏi:** `b.get(0)` chứa gì? **Đáp án:** `HCM-UPDATED` vì phần tử `StringBuilder` vẫn được chia sẻ.

### 18.3. View có phải ảnh snapshot?

~~~java
List<String> a = new ArrayList<>(List.of("A", "B"));
List<String> b = Collections.unmodifiableList(a);
a.set(0, "X");
~~~

**Đáp án:** `b.get(0)` là `X`. Wrapper không cho mutate qua b nhưng phản ánh mutate qua a.

### 18.4. Nên giữ `subList` nhỏ lâu không?

Một reader giữ list có một triệu elements; audit stage cần 20 elements trong một giờ.

**Đáp án:** Cân nhắc `List.copyOf(source.subList(from,to))` hoặc `new ArrayList<>(...)` sau khi đã bảo đảm copy theo source cut nhất quán. Giữ `subList` có thể giữ cả backing array lớn suốt một giờ.

### 18.5. `Arrays.asList` sửa được gì?

~~~java
String[] array = {"A", "B"};
List<String> fixed = Arrays.asList(array);
fixed.set(0, "X");
fixed.add("C");
~~~

**Đáp án:** `set` làm `array[0]` thành X, còn `add` ném `UnsupportedOperationException` vì fixed-size list.

### 18.6. Tại sao không trả `Map.keySet` trực tiếp?

~~~java
Set<String> keys = internalMap.keySet();
keys.remove("HN");
~~~

**Đáp án:** Nếu map hỗ trợ, lệnh này xóa mapping HN trong `internalMap`. API cần read-only keys snapshot nên trả `Set.copyOf(internalMap.keySet())` dưới một ranh giới nhất quán; nếu muốn live view, hợp đồng phải nêu rõ và không để caller sửa backing state.

### 18.7. `List.copyOf` có làm mọi Order bất biến?

Một `List<MutableOrder>` được `List.copyOf`, sau đó worker sửa `order.amountCents`.

**Đáp án:** Không. Snapshot chỉ tách cấu trúc, vẫn giữ reference phần tử. Dùng immutable Order DTO hoặc deep copy theo trường.

### 18.8. `Collections.unmodifiableMap` đủ để checkpoint?

Map state của cửa sổ đang cập nhật HCM và DN theo hai thao tác liên tiếp.

**Đáp án:** Không. Wrapper là live view. Ngay cả `Map.copyOf` xen giữa hai thao tác vẫn không tự bảo đảm một transaction snapshot. Cần checkpoint/epoch consistent cut.

### 18.9. `CopyOnWriteArrayList` cho hàng triệu write/giây?

**Đáp án:** Thường không hợp lý: mỗi mutation có thể copy mảng backing. Nó ưu tiên đọc/duyệt nhiều và sửa hiếm.

### 18.10. Khi nào shared reference là lựa chọn tốt?

Một phương thức chỉ đọc một `List<Order>` immutable trong thời gian gọi, không giữ reference và không thread nào mutate.

**Đáp án:** Có thể dùng trực tiếp, không cần copy chỉ để phòng một mutation không thể xảy ra theo ownership contract.

### 18.11. Bản copy local có chứng minh kết quả phân tán đầy đủ?

Worker giữ snapshot đúng của P0 nhưng source manifest còn P1 chưa xử lý.

**Đáp án:** Không. Copy bảo vệ dữ liệu local, còn completeness cần source cut/manifest/partition coverage và commit registry.

### 18.12. `stream().toList()` có tự theo dõi source không?

Reader đã chạy terminal `stream().filter(...).toList()` rồi thêm một record phù hợp vào source.

**Đáp án:** Kết quả đã materialize nên không tự thêm record mới. Tuy vậy phần tử mutable đã có trong kết quả vẫn có thể thay đổi nội tại.

## 19. Checklist thiết kế handoff

- **Identity:** Alias mới hay container khác? `==` khác `equals` như thế nào?
- **Owner:** Ai được mutate source/result và chuyển quyền lúc nào?
- **Lifetime:** Reader có tái sử dụng hoặc clear buffer sau handoff?
- **Structure:** Cần tách `add/remove/set/sort` khỏi source?
- **Elements:** Phần tử và nested values có mutable state?
- **Null:** `List.copyOf/Map.copyOf` reject null có đúng contract?
- **Order:** Có cần preserve source order hoặc tie-breaker deterministic?
- **Views:** `subList,Arrays.asList,Map.keySet` có backing behavior được ghi rõ?
- **Retention:** View nhỏ có giữ backing collection lớn lâu hơn cần?
- **Concurrency:** Có writer đồng thời; copy được chốt dưới lock/epoch?
- **Publication:** Immutable snapshot đã safe-published tới reader?
- **Streaming:** Window, timer, keyed state có source cut/checkpoint và late policy?
- **Distributed:** Có đủ partitions, chống retry double-count, fencing?
- **Performance:** Copy allocation/GC và retained heap có được đo?
- **Testing:** Đã thử mutation sau handoff, nested element, subList, null, Map view và retry?
- **Documentation:** API mô tả live view, mutable copy hay immutable snapshot chưa?

## 20. Tổng kết: chọn theo hợp đồng dữ liệu

**Tham chiếu chung** nhẹ nhất khi các stage tôn trọng một ownership contract và không có mutation ngoài ý muốn. **Copy** tạo container độc lập tại ranh giới bàn giao, nhưng là **shallow copy** trừ khi bạn chủ động sao chép phần tử/nested state. **View** như `subList`, `Arrays.asList` và `Map.keySet` rẻ nhưng liên kết với backing; `Collections.unmodifiableList` chỉ chặn mutate qua wrapper, không ngăn backing owner thay đổi dữ liệu.

Trong **DATA_PROCESSING**, quyết định copy/view/reference có thể ảnh hưởng trực tiếp tới **lọc, sắp xếp, gom nhóm, join, tổng hợp và publication**. Với batch, chốt source cut và copy đúng nơi handoff; với streaming, dùng snapshot consistent cùng keyed state/timers/checkpoint; với phân tán, bổ sung partition ownership, retry idempotency và sink commit. Mục tiêu không phải copy nhiều nhất hay ít nhất, mà là **giữ dữ liệu đúng theo thời điểm và grain đã định, chi phí RAM/GC hợp lý và kết quả có thể tái lập**.
