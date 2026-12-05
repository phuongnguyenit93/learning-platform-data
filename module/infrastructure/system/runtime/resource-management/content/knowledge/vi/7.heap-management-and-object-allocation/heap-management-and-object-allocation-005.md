# Ảnh hưởng của collection, boxing và chuỗi đến dung lượng heap

Một cấu trúc dữ liệu có thể chứa ít dữ liệu nghiệp vụ nhưng chiếm nhiều heap hơn dự kiến. Một `ArrayList<Integer>` không lưu các giá trị `int` liền nhau như một mảng số nguyên; nó giữ một mảng tham chiếu và thường tham chiếu đến nhiều object wrapper. Một `HashMap` cần thêm bảng bucket và node cho từng entry. Một chuỗi có thể gồm object `String`, vùng lưu byte hoặc ký tự và các tham chiếu khác trong object graph. Khi các cấu trúc này được tạo cho từng request hoặc được giữ trong cache lâu dài, chi phí có thể tăng đáng kể.

Để quản lý heap hiệu quả, cần nhìn vào cả dữ liệu logic lẫn cách Java biểu diễn dữ liệu đó. Collection ảnh hưởng đến số object, dung lượng backing storage và capacity dư. Boxing chuyển primitive thành wrapper object và có thể tạo nhiều allocation. String bất biến giúp chia sẻ an toàn nhưng thao tác ghép, tách và chuyển đổi có thể tạo nhiều chuỗi hoặc mảng tạm. Cách tối ưu đúng phải dựa trên kích thước object graph, vòng đời và số liệu đo được.

## 1. Hiểu dung lượng heap của một cấu trúc dữ liệu

Heap chứa object và array được cấp phát trong runtime. Một object thường có phần header do JVM quản lý, các field của object và phần đệm để đáp ứng alignment. Một array có header cùng vùng chứa phần tử. Kích thước thực tế phụ thuộc JVM, kiến trúc, cờ runtime, compressed references, alignment và loại dữ liệu.

Vì vậy, không nên ghi nhớ một con số byte cố định cho mọi object Java. Hai máy chạy cùng mã nguồn có thể có layout khác nhau nếu JVM hoặc cấu hình khác nhau. Khi ước lượng, trước hết hãy xác định thành phần tạo nên object graph; sau đó đo trên đúng JDK và cấu hình production.

### 1.1. Shallow size và retained size

Hai khái niệm thường dùng khi phân tích heap:

- **Shallow size:** dung lượng của chính object hoặc array, không tính các object được tham chiếu từ nó.
- **Retained size:** lượng heap có thể được thu hồi nếu object đó và các object chỉ còn được giữ sống thông qua nó không còn reachable.

Ví dụ, một `ArrayList` có shallow size tương đối nhỏ, nhưng nó tham chiếu đến backing array; các phần tử trong array lại có thể tham chiếu đến hàng nghìn object khác. Retained size của danh sách có thể lớn hơn nhiều shallow size.

```text
ArrayList
   |
   v
Object[] backing array
   |       |       |
   v       v       v
  Item    Item    Item
   |               |
   v               v
 detail          detail
```

Khi điều tra heap, không chỉ nhìn kích thước object gốc. Hãy xem đường tham chiếu, số lượng object cùng loại và object nào đang giữ chúng sống.

### 1.2. Số lượng object cũng quan trọng

Một triệu object nhỏ có thể tạo nhiều overhead hơn một số ít array lớn có cùng lượng dữ liệu payload. Mỗi object riêng có header, tham chiếu và chi phí quản lý. Số lượng object lớn cũng làm GC phải duyệt và xử lý nhiều node trong object graph.

Ngược lại, gộp mọi dữ liệu vào một array khổng lồ không phải lúc nào cũng tốt. Array lớn có thể làm tăng peak allocation, giữ vùng nhớ lớn lâu hơn và khó phân chia vòng đời. Cần cân bằng số object, locality, khả năng cập nhật và cách thu hồi.

## 2. Collection lưu dữ liệu như thế nào?

Các collection trong Java thường lưu tham chiếu đến object, không nhúng trực tiếp payload của object vào cấu trúc collection. Với collection generic như `List<E>` hoặc `Map<K,V>`, phần tử là reference đến object. Điều này có ý nghĩa lớn khi phần tử là wrapper, String hoặc object nghiệp vụ.

### 2.1. `ArrayList`: backing array và capacity dư

`ArrayList` quản lý một mảng backing chứa tham chiếu đến phần tử. `size` là số phần tử đang có; `capacity` là số slot mà backing array có thể chứa trước khi cần tăng kích thước.

```java
List<String> names = new ArrayList<>();
names.add("An");
names.add("Binh");
names.add("Chi");
```

Với ba phần tử, danh sách giữ một backing array có ít nhất ba slot, nhưng capacity có thể lớn hơn size. Các slot chưa dùng thường là `null`, vẫn chiếm chỗ trong array vì array được cấp phát theo capacity.

Khi thêm phần tử vượt capacity, implementation cần cấp một backing array lớn hơn và sao chép các reference sang array mới. Trong thời gian tăng kích thước, array cũ và mới có thể cùng tồn tại cho đến khi array cũ không còn reachable và được GC thu hồi. Điều này tạo peak memory và allocation traffic.

Trong các bản OpenJDK phổ biến, `ArrayList` thường tăng capacity theo một hệ số tăng trưởng, nhưng chi tiết tăng trưởng là implementation detail và có thể thay đổi. Không nên phụ thuộc vào một tỷ lệ cố định trong logic ứng dụng.

Nếu biết trước số phần tử dự kiến, có thể cấp capacity ban đầu phù hợp:

```java
int expectedItems = 500;
List<String> names = new ArrayList<>(expectedItems);
```

Việc này giảm số lần resize và sao chép. Tuy nhiên, cấp capacity quá lớn cho danh sách thường chỉ chứa ít phần tử sẽ giữ nhiều slot tham chiếu không cần thiết. Cần chọn theo phân bố thực tế của size, không chỉ theo mức tối đa hiếm gặp.

### 2.2. `LinkedList`: node và reference overhead

`LinkedList` thường biểu diễn mỗi phần tử bằng một node riêng. Node giữ reference đến phần tử, node trước và node sau. Danh sách còn giữ reference đến đầu và cuối.

```text
LinkedList
  first ------------------------------+
                                      v
                                  Node A
                              item | prev | next
                                             |
                                             v
                                          Node B
                                      item | prev | next
                                                 |
                                                 v
                                              Node C
```

Với mỗi phần tử, ngoài object payload còn có một node và các reference liên kết. Nhiều object nhỏ nằm rải rác cũng làm locality kém hơn so với một backing array liên tục. Duyệt danh sách có thể gây nhiều pointer chasing và cache miss.

`LinkedList` có thể phù hợp với một số thao tác đầu/cuối khi đã có vị trí node, nhưng không nên chọn chỉ vì nghĩ chèn/xóa luôn rẻ hơn `ArrayList`. Tìm phần tử theo index vẫn cần duyệt node; cấp phát node cho mỗi phần tử cũng có chi phí heap. Với workload chủ yếu duyệt và truy cập theo index, array-based collection thường có locality tốt hơn.

### 2.3. `HashMap`: table, node và load factor

Một `HashMap` thường gồm một bảng bucket và các node entry. Mỗi entry cần lưu hash, key reference, value reference và liên kết đến entry tiếp theo trong bucket khi có collision. Ở một số trường hợp collision cao, implementation có thể chuyển bucket thành cấu trúc cây.

```text
HashMap
  table
   |
   +--> bucket 0 --> Node(hash, key, value, next)
   +--> bucket 1 --> null
   +--> bucket 2 --> Node --> Node
   +--> bucket 3 --> null
   +--> ...
```

Do đó, một mapping không chỉ tốn dung lượng của key và value. Nó còn có chi phí entry node và phần table. Nếu key là String và value là Integer, object graph còn có các object tương ứng.

`load factor` điều khiển mức đầy của bảng trước khi resize. Load factor thấp thường tạo nhiều bucket trống hơn nhưng giảm collision; load factor cao giảm dung lượng table nhưng có thể làm collision và chi phí tra cứu tăng. Khi resize, table mới được cấp và các entry được phân bố lại. Trong quá trình chuyển đổi, peak heap có thể cao hơn mức ổn định.

Nếu biết số mapping dự kiến, chọn initial capacity phù hợp có thể giảm resize. Tuy nhiên, capacity đầu vào của constructor không nhất thiết bằng chính xác số bucket cuối cùng vì implementation có thể làm tròn theo kích thước bảng nội bộ. Hãy dùng API theo tài liệu của JDK và đo trên phiên bản đang chạy.

Trong các triển khai JDK phổ biến, `HashSet` dùng một `HashMap` nội bộ để lưu phần tử, nên mỗi phần tử cũng chịu chi phí của cấu trúc map. Đây là chi tiết triển khai, không phải cam kết về cách lưu của mọi implementation. `LinkedHashMap` giữ thêm liên kết thứ tự giữa các entry. `TreeMap` dùng node cây có các reference đến cha/con và cân bằng cây. Những cấu trúc này có chi phí khác nhau; chọn theo yêu cầu truy cập và thứ tự, không chỉ theo tên API.

### 2.4. So sánh một số collection

| Collection | Cách lưu thường gặp | Chi phí heap đáng chú ý |
| --- | --- | --- |
| `ArrayList<E>` | Mảng các reference | Capacity dư, backing array, resize và copy |
| `LinkedList<E>` | Node liên kết hai chiều | Một node riêng cho mỗi phần tử và nhiều reference |
| `HashMap<K,V>` | Table bucket và entry node | Table, node, key/value object, capacity và resize |
| `HashSet<E>` | Map nội bộ để lưu phần tử | Entry node và table dù chỉ cần lưu tập giá trị |
| `LinkedHashMap<K,V>` | Hash table cộng liên kết thứ tự | Reference liên kết trước/sau cho mỗi entry |
| `TreeMap<K,V>` | Cây tìm kiếm cân bằng | Node cây và reference liên kết |
| `ArrayDeque<E>` | Mảng vòng các reference | Capacity dư và resize; tránh node riêng cho mỗi phần tử |

Không có collection tiết kiệm nhất cho mọi workload. Cần xét số phần tử, cách truy cập, tần suất thêm/xóa, yêu cầu thứ tự và vòng đời dữ liệu.

## 3. Boxing: khi primitive trở thành object

Java có kiểu primitive như `int`, `long`, `double` và kiểu wrapper tương ứng như `Integer`, `Long`, `Double`. Boxing chuyển primitive thành wrapper object; unboxing lấy giá trị primitive từ wrapper.

```java
int count = 42;
Integer boxed = count; // boxing
int again = boxed;     // unboxing
```

Primitive có thể được lưu trực tiếp trong field hoặc array primitive. Wrapper là object nên có header, field chứa giá trị và có thể cần alignment. Khi dùng collection generic, primitive thường phải được boxing vì generic type parameter không nhận primitive.

### 3.1. `int[]` và `Integer[]`

So sánh hai cách lưu cùng một dãy giá trị:

```java
int[] primitiveValues = new int[1_000_000];
Integer[] boxedValues = new Integer[1_000_000];
```

`int[]` chứa trực tiếp các giá trị int liên tiếp trong vùng array. `Integer[]` chứa một triệu reference. Nếu các slot được điền bằng wrapper object riêng biệt, heap còn chứa các object `Integer` tương ứng.

| Cách lưu | Phần chính trong heap | Đặc điểm |
| --- | --- | --- |
| `int[]` | Một array chứa các giá trị primitive | Dữ liệu liên tục, không có wrapper object cho từng phần tử |
| `Integer[]` rỗng | Một array chứa reference | Các slot ban đầu là `null` |
| `Integer[]` đã điền | Array reference và các wrapper được tham chiếu | Nhiều object hơn, có thể chia sẻ một số wrapper được cache |
| `List<Integer>` | Collection, backing array và wrapper object | Thêm overhead của collection và boxing |

Nếu ứng dụng lưu hàng triệu số nguyên, chênh lệch giữa array primitive và collection wrapper có thể lớn. Tuy nhiên, primitive array không cung cấp mọi tính năng của collection và không biểu diễn được `null` như một trạng thái riêng. Cần chọn dựa trên semantics của dữ liệu.

### 3.2. Autoboxing có thể ẩn allocation

Compiler tự chèn boxing trong nhiều biểu thức:

```java
List<Integer> values = new ArrayList<>();
for (int i = 0; i < 1_000_000; i++) {
    values.add(i); // int được boxing thành Integer
}
```

Mã nguồn không có từ khóa `new Integer`, nhưng vẫn có thể tạo wrapper object. JIT đôi khi loại bỏ allocation nếu object không thoát khỏi phạm vi hoặc có thể tối ưu bằng escape analysis, nhưng không nên giả định mọi boxing đều được loại bỏ. Khi wrapper được lưu vào collection hoặc trả ra ngoài, object thường escape và phải tồn tại đủ lâu.

### 3.3. Wrapper cache và giới hạn của nó

Java có cache cho một số wrapper value. Chẳng hạn, `Integer.valueOf()` bảo đảm cache các giá trị từ -128 đến 127; implementation có thể cache thêm giá trị khác. Một số wrapper khác cũng có cache theo hợp đồng hoặc implementation của chúng.

Vì vậy, không phải mỗi lần boxing đều chắc chắn tạo object mới. Nhưng cũng không nên dựa vào cache để lập ngân sách heap cho dữ liệu lớn hoặc giá trị tùy ý. Các phần tử ngoài cache có thể tạo wrapper riêng, còn những phần tử dùng chung cache sẽ giữ tham chiếu đến object cache thay vì object mới.

Không so sánh wrapper bằng `==` để kiểm tra giá trị. `==` so sánh identity của object; dùng `equals()` hoặc unbox khi semantics phù hợp.

### 3.4. Boxing trong map và phép tính

Một mẫu phổ biến là đếm tần suất:

```java
Map<String, Integer> counts = new HashMap<>();
for (String word : words) {
    counts.put(word, counts.getOrDefault(word, 0) + 1);
}
```

Ở mỗi lần cập nhật, giá trị `int` được unbox từ `Integer`, cộng một, rồi boxing lại để lưu. Với lượng dữ liệu lớn, wrapper allocation có thể tạo churn. `getOrDefault` cũng trả về `Integer`, nên có cả thao tác boxing/unboxing trong biểu thức.

Nếu workload đếm rất lớn, có thể cân nhắc primitive-specialized map từ thư viện phù hợp hoặc thiết kế lưu trữ chuyên biệt. Thư viện chuyên dụng thường có API và trade-off riêng; cần đánh giá dependency, semantics, khả năng bảo trì và benchmark trước khi thay collection chuẩn.

### 3.5. Boxing trong Stream API

Các pipeline dùng `Stream<Integer>` có thể tạo wrapper khi chuyển từ primitive stream:

```java
int total = values.stream()
        .mapToInt(Integer::intValue)
        .sum();
```

Nếu nguồn dữ liệu là primitive, dùng `IntStream`, `LongStream` hoặc `DoubleStream` để tránh boxing không cần thiết:

```java
int total = IntStream.range(0, 1_000_000)
        .filter(value -> value % 2 == 0)
        .sum();
```

Các thao tác `mapToInt`, `mapToLong` và `mapToDouble` giúp chuyển sang primitive stream. Ngược lại, `boxed()` tạo pipeline wrapper và có thể tăng allocation nếu phần tử được materialize hoặc escape.

## 4. String và dung lượng heap

`String` là object bất biến. Trong các JDK hiện đại, một String thường giữ metadata và tham chiếu đến vùng lưu nội dung dạng byte array; cách lưu cụ thể phụ thuộc phiên bản JDK. Trước Java 9, triển khai phổ biến dùng `char[]`. Từ Java 9, Compact Strings có thể dùng một byte cho mỗi ký tự nếu nội dung phù hợp Latin-1, hoặc hai byte cho mỗi đơn vị UTF-16 khi cần.

Không nên ước lượng mọi String bằng một số byte cố định cho mỗi ký tự. Kích thước còn gồm object header, array header, alignment, coder/metadata và nội dung. Ký tự ngoài Latin-1 có thể cần biểu diễn UTF-16; một số ký tự Unicode còn được biểu diễn bằng surrogate pair.

### 4.1. Nhiều chuỗi giống nhau

Nếu ứng dụng tạo nhiều String có cùng nội dung, mỗi String object có thể tạo thêm overhead. Tùy cách tạo và JDK, vùng lưu nội dung có thể được chia sẻ hoặc sao chép; không nên giả định mọi chuỗi giống nhau tự động dùng chung toàn bộ storage.

Ví dụ:

```java
List<String> statuses = new ArrayList<>();
for (int i = 0; i < 100_000; i++) {
    statuses.add(new String("ACTIVE"));
}
```

Mẫu này cố ý tạo nhiều String object cùng nội dung và không nên dùng khi không cần identity riêng. Trong mã ứng dụng, tránh tạo object mới chỉ để biểu diễn một literal đã có thể tái sử dụng. Tuy nhiên, cũng không nên tự động intern mọi chuỗi đầu vào: chuỗi do người dùng gửi có cardinality lớn có thể làm tăng chi phí tra cứu và số canonical string đang được ứng dụng tham chiếu. Một chuỗi intern vẫn có thể được thu hồi khi không còn strong reference trong các implementation JVM phù hợp; không nên xem pool là kho lưu trữ vĩnh viễn.

### 4.2. `substring()` và vùng lưu nội dung

Các JDK cũ từng có implementation `substring()` chia sẻ mảng ký tự của String gốc. Cách này có thể khiến một chuỗi con rất nhỏ giữ cả mảng lớn của chuỗi gốc sống lâu. Từ Java 7 update 6, implementation chuẩn đã chuyển sang sao chép phần nội dung của substring; các JDK hiện đại tiếp tục có implementation dựa trên byte array và Compact Strings.

Điều quan trọng là không suy luận memory behavior của substring từ những JDK rất cũ. Hãy kiểm tra phiên bản runtime thực tế. Với dữ liệu lớn, việc tạo nhiều substring vẫn có thể tạo nhiều String object và vùng lưu nội dung riêng, gây allocation và retained heap nếu được giữ lại.

### 4.3. Nối chuỗi trong vòng lặp

String bất biến: mỗi lần nối tạo kết quả mới về mặt ngữ nghĩa. Mẫu sau có thể tạo nhiều String trung gian và sao chép nội dung lặp đi lặp lại:

```java
String result = "";
for (String part : parts) {
    result += part;
}
```

Nếu số phần tử lớn, tổng lượng ký tự được sao chép có thể tăng theo cấp số lớn hơn độ dài kết quả cuối. Compiler có thể tối ưu biểu thức nối trong một số ngữ cảnh, nhưng không nên dựa vào việc tối ưu một chuỗi `+=` lặp trong vòng lặp.

Dùng `StringBuilder` để gom nội dung:

```java
StringBuilder builder = new StringBuilder();
for (String part : parts) {
    builder.append(part);
}
String result = builder.toString();
```

`StringBuilder` giữ một vùng buffer có thể tăng capacity. Khi buffer đầy, nó cần cấp vùng lớn hơn và copy dữ liệu. Nếu ước lượng được kích thước kết quả, có thể chọn capacity ban đầu phù hợp để giảm resize. Nhưng capacity quá lớn cũng giữ bộ nhớ dư trong suốt vòng đời builder.

Với một biểu thức nối đơn giản, compiler thường có thể dùng cơ chế tối ưu phù hợp của JDK. Vấn đề đáng chú ý nhất là nối lặp trong vòng lặp hoặc pipeline tạo nhiều chuỗi tạm; hãy đo allocation thay vì thay mọi phép `+` một cách máy móc.

### 4.4. `split`, `format` và chuyển đổi dữ liệu

Các API tiện dụng có thể tạo nhiều object:

- `String.split()` dùng biểu thức chính quy và trả về một mảng String; việc biên dịch/áp dụng regex cũng có chi phí.
- `String.format()` tạo formatter và các object trung gian để định dạng.
- Chuyển object sang String có thể tạo chuỗi mới và buffer tạm.
- Parse rồi serialize lặp lại có thể tạo nhiều String dù dữ liệu logic không thay đổi.

Nếu xử lý lượng lớn dữ liệu, có thể cân nhắc parser theo vùng, tokenizer có thể tái sử dụng hoặc thao tác trực tiếp trên buffer. Cách này phức tạp hơn và cần bảo đảm không giữ view đến buffer đã được tái sử dụng.

### 4.5. String pool, `intern()` và String deduplication

String literal được JVM quản lý qua string pool. `String.intern()` trả về tham chiếu canonical cho nội dung chuỗi theo semantics của pool. Điều này có thể giảm số bản sao nội dung trong một số workload có nhiều giá trị lặp lại.

Tuy nhiên, gọi `intern()` cho mọi chuỗi tùy ý không phải giải pháp miễn phí. Việc tra cứu pool có chi phí; các chuỗi có cardinality cao vẫn cần được quản lý và có thể tạo áp lực bộ nhớ. Chỉ cân nhắc interning khi dữ liệu có tập giá trị lặp lại tương đối nhỏ, vòng đời và lợi ích đã được đo.

Một số collector, chẳng hạn G1, hỗ trợ String deduplication để chia sẻ vùng lưu nội dung giữa các String bằng nhau. Tính năng này không gộp mọi String object thành một object duy nhất; nó nhắm đến việc giảm bản sao backing storage. Có chi phí CPU và hành vi phụ thuộc collector/JDK, vì vậy cần benchmark và quan sát trước khi bật.

## 5. Khi collection, boxing và String kết hợp

Chi phí thường xuất hiện ở object graph hoàn chỉnh chứ không nằm riêng trong một lớp.

Ví dụ `Map<String, Integer>` có thể chứa:

- Table array của `HashMap`.
- Entry node cho mỗi mapping.
- String object cho key và backing storage của key.
- Integer wrapper cho value nếu không dùng chung wrapper cache.
- Các object nghiệp vụ hoặc chuỗi được giữ bởi key/value.

Nếu map có 500.000 mapping, số object có thể lớn hơn nhiều 500.000. Nếu mỗi key được tạo từ parsing request và giữ trong cache lâu dài, retained heap tăng. Nếu value được cập nhật liên tục bằng boxing, allocation rate cũng có thể tăng dù số mapping không đổi.

### 5.1. Ví dụ: đếm từ trong văn bản

```java
Map<String, Integer> counts = new HashMap<>();

for (String word : text.split("\\s+")) {
    counts.merge(word, 1, Integer::sum);
}
```

Đoạn mã ngắn gọn nhưng có thể tạo:

1. Regex processing và array kết quả của `split()`.
2. String object cho từng token, tùy implementation và thao tác.
3. Entry node và table capacity của `HashMap`.
4. Wrapper `Integer` cho các giá trị đếm được cập nhật.
5. Các object tạm trong pipeline xử lý.

Với văn bản lớn, có thể giảm allocation bằng tokenizer theo vùng, tránh giữ token không cần thiết, chọn capacity dựa trên số từ duy nhất dự kiến và dùng primitive-specialized counter map nếu profiling chứng minh boxing là nút thắt. Không nên tối ưu trước khi biết phần nào chiếm heap hoặc CPU nhiều nhất.

### 5.2. Ví dụ: cache dữ liệu request

Một cache `Map<String, List<Integer>>` có thể giữ một graph gồm key String, map entry, list object, backing array và nhiều Integer wrapper. Nếu mỗi request thêm một list mới mà không có eviction hoặc giới hạn, retained heap sẽ tăng theo thời gian.

Đối với cache, cần theo dõi:

- Số entry và số phần tử trung bình/mỗi entry.
- Tổng capacity của backing arrays so với size thực tế.
- Tỷ lệ key/value trùng lặp và kích thước payload.
- Retained size theo dominator tree.
- TTL, eviction và tốc độ tăng trưởng theo thời gian.

Cache hit rate cao không chứng minh cache có kích thước hợp lý. Một cache có thể tăng hit rate bằng cách giữ gần như mọi dữ liệu nhưng làm heap vượt giới hạn. Cần cân bằng hit rate, memory budget và chi phí tái tạo dữ liệu.

## 6. Ước lượng footprint bằng mô hình thành phần

Không có một công thức duy nhất cho mọi collection vì object layout phụ thuộc JVM và implementation. Tuy nhiên, có thể lập mô hình thành phần để biết cần đo gì.

Với một `ArrayList<Integer>` có `N` phần tử, footprint gần đúng gồm:

\[
M \approx M_{list} + M_{referenceArray}(capacity) + M_{wrappers} + M_{otherGraph}
\]

Trong đó:

- `M_list`: object danh sách và các field quản lý.
- `M_referenceArray`: backing array theo capacity, không phải size.
- `M_wrappers`: các Integer object thực sự được tham chiếu và không dùng chung.
- `M_otherGraph`: object được phần tử tham chiếu thêm, nếu có.

Với `HashMap<String,Integer>`:

\[
M \approx M_{map} + M_{table} + N \times M_{entry} + M_{keys} + M_{values} + M_{otherGraph}
\]

Các công thức này dùng để chia thành phần, không phải phép tính byte chính xác. Nếu key hoặc value được chia sẻ, không cộng cùng object nhiều lần khi tính retained heap. Nếu nhiều object cùng reachable từ nhiều root, retained size cần được phân tích bằng heap graph thay vì cộng shallow size một cách máy móc.

### 6.1. Ví dụ so sánh định tính

Giả sử cần lưu một triệu số nguyên:

| Cách lưu | Số cấu trúc chính | Thành phần gây overhead |
| --- | --- | --- |
| `int[]` | Một primitive array | Header và alignment của array |
| `Integer[]` | Một reference array và các wrapper được tham chiếu | Reference slot và wrapper object |
| `ArrayList<Integer>` | List object, backing reference array và wrapper | Toàn bộ overhead của `Integer[]` cộng list và capacity dư |
| Primitive int list chuyên dụng | Cấu trúc list và primitive backing array | Capacity dư nhưng không cần wrapper cho từng giá trị |

Trong workload chỉ cần lưu và duyệt số nguyên, `int[]` hoặc primitive collection thường tiết kiệm heap và cải thiện locality. Nếu cần semantics của collection generic, nullability hoặc tương thích API, wrapper collection có thể vẫn phù hợp. Quyết định phải tính cả chi phí chuyển đổi và độ phức tạp mã nguồn.

## 7. Allocation churn khác với retained heap

Một cấu trúc có thể không giữ heap lâu nhưng vẫn tạo rất nhiều allocation. Ví dụ, nối chuỗi hoặc boxing trong vòng lặp có thể tạo object tạm rồi trở nên unreachable ngay. GC có thể thu hồi chúng, nhưng vẫn phải tiêu tốn CPU để xử lý allocation và collection.

Ngược lại, một cache hoặc static collection có thể chỉ tạo object một lần nhưng giữ chúng sống trong thời gian dài. Đây là vấn đề retained heap chứ không nhất thiết allocation rate cao.

| Dấu hiệu | Nguyên nhân có thể có | Cần xem |
| --- | --- | --- |
| Allocation rate cao, heap sau GC ổn định | Nhiều object tạm từ boxing, String hoặc collection resize | Allocation profile và bytes/request |
| Heap sau GC tăng dần | Collection/cache giữ dữ liệu lâu, tham chiếu không được loại bỏ | Heap dump, dominator tree và GC roots |
| Peak heap tăng khi tải spike | Resize backing array/table hoặc nhiều request tạo cấu trúc đồng thời | Capacity, concurrency và allocation timeline |
| GC CPU tăng nhưng live set không đổi nhiều | Churn cao từ object ngắn hạn | JFR allocation, GC logs và hot allocation sites |
| Một collection giữ phần lớn heap | Cache hoặc graph lớn được root giữ | Retained size, key/value cardinality và eviction |

Không nên kết luận “rò rỉ” chỉ vì heap committed không giảm ngay sau GC. JVM có thể giữ vùng heap đã commit để tái sử dụng. Cần quan sát live set sau collection, đường tham chiếu và xu hướng qua nhiều chu kỳ.

## 8. Đo lường dung lượng collection và object graph

### 8.1. Java Object Layout (JOL)

JOL giúp xem object layout và footprint trên JVM đang chạy. Nó hữu ích để kiểm tra shallow size của class, array và graph trong cấu hình cụ thể.

Ví dụ minh họa:

```java
System.out.println(ClassLayout.parseInstance(new ArrayList<>()).toPrintable());
System.out.println(GraphLayout.parseInstance(values).toFootprint());
```

`ClassLayout` tập trung vào layout của một instance; `GraphLayout` duyệt graph có thể truy cập từ root. Kết quả phụ thuộc JDK, VM options và object graph hiện tại. Khi đo collection, cần điền dữ liệu đại diện và ghi lại size/capacity, không chỉ đo collection rỗng.

### 8.2. Heap dump và Eclipse MAT

Heap dump cho phép phân tích object graph sau khi ứng dụng đã chạy. Trong Eclipse Memory Analyzer Tool (MAT), có thể dùng:

- Histogram để xem số lượng và shallow heap theo class.
- Dominator Tree để tìm object giữ retained heap lớn.
- Paths to GC Roots để tìm lý do object còn reachable.
- Group by class/package để tìm collection, wrapper hoặc String xuất hiện nhiều.

Khi thấy hàng triệu `Integer`, `String`, `HashMap$Node` hoặc array, hãy truy ngược đến collection hoặc request tạo chúng. Một class có số lượng lớn chưa chắc là vấn đề nếu object sống ngắn và heap ổn định; cần kết hợp allocation và retained size.

### 8.3. Java Flight Recorder và GC logs

Java Flight Recorder (JFR) có thể ghi nhận allocation theo class và call site trong khoảng thời gian quan sát. Nó hữu ích để tìm boxing, String creation, array copy hoặc collection resize phát sinh từ code nào.

GC logs cho biết tần suất collection, pause, heap occupancy và xu hướng live data. Đối chiếu các sự kiện GC với throughput, request rate và allocation profile để xác định liệu collection/string churn có làm tăng chi phí GC hay không.

### 8.4. Đo đúng tải và vòng đời

Phép đo cần dùng dữ liệu gần production:

1. Số phần tử và kích thước key/value đại diện.
2. Phân bố size của collection, không chỉ giá trị trung bình.
3. Tỷ lệ dữ liệu trùng lặp và số giá trị khác nhau.
4. Số request đồng thời và số collection được tạo mỗi request.
5. Thời gian giữ collection trong heap.
6. Hành vi khi tải tăng rồi giảm.

Đo cả trạng thái ổn định và peak. Một `ArrayList` có capacity rất lớn có thể không đáng lo nếu chỉ tồn tại trong một batch ngắn và có giới hạn; cùng cấu trúc đó nếu được lưu vào static cache sẽ ảnh hưởng footprint lâu dài.

## 9. Kỹ thuật giảm heap khi dùng collection

### 9.1. Chọn collection theo thao tác thực tế

- Dùng `ArrayList` cho dữ liệu chủ yếu duyệt hoặc truy cập theo index.
- Dùng `ArrayDeque` cho queue/stack cần thao tác ở hai đầu, thay vì tạo node cho từng phần tử.
- Dùng `HashMap` khi cần tra cứu theo key và không yêu cầu thứ tự.
- Dùng `LinkedHashMap` khi cần duy trì thứ tự hoặc triển khai cache theo thứ tự truy cập, nhưng tính thêm chi phí liên kết.
- Dùng `TreeMap` khi cần thứ tự theo key hoặc range query; chấp nhận overhead node cây.
- Dùng primitive collection khi dữ liệu số lượng lớn và boxing được chứng minh là đáng kể.

### 9.2. Chọn initial capacity hợp lý

Nếu biết số phần tử dự kiến, cấp capacity phù hợp giúp giảm resize. Với `HashMap`, capacity cần tính theo load factor và cách implementation làm tròn kích thước bảng. Không đặt initial capacity bằng một giá trị cực đại chỉ để tránh mọi lần resize nếu phần lớn instance nhỏ.

Với `ArrayList`, capacity nên gần với số phần tử thường gặp. Nếu phân bố có đuôi dài, có thể chọn mức phổ biến rồi cho phép tăng dần ở trường hợp hiếm.

### 9.3. Giảm bản sao collection không cần thiết

Các thao tác như `new ArrayList<>(source)`, `toList()` hoặc `toArray()` có thể tạo thêm collection hay array. Constructor `new ArrayList<>(source)` sao chép các reference, không clone object phần tử. Một số API trả view, một số trả copy; cần đọc semantics thay vì đoán từ tên. Chẳng hạn, `subList()` trả về view của danh sách gốc; giữ view nhỏ có thể tiếp tục giữ danh sách lớn và backing array của nó sống lâu. `Arrays.asList()` cũng tạo list view gắn với array được truyền vào.

Tránh tạo một collection trung gian chỉ để truyền dữ liệu sang phương thức kế tiếp nếu có thể dùng iterator, callback hoặc xử lý theo batch. Tuy nhiên, không chia sẻ một mutable collection giữa nhiều thành phần chỉ để tiết kiệm một lần copy nếu điều đó làm ownership và concurrency không an toàn.

### 9.4. Giới hạn collection tăng theo tải

Cache, queue và danh sách kết quả cần có giới hạn theo số phần tử hoặc tổng byte. Một queue không giới hạn có thể giữ request, String, wrapper và object nghiệp vụ sống lâu khi consumer chậm.

Với cache, đặt TTL, eviction và maximum size. Với queue, đặt capacity, deadline và chính sách khi đầy. Nếu kích thước payload thay đổi lớn, giới hạn theo số phần tử có thể chưa đủ; cần xem tổng dung lượng dữ liệu đang giữ.

## 10. Kỹ thuật giảm boxing

- Dùng primitive array khi cần lưu lượng lớn giá trị số và không cần null.
- Dùng `IntStream`, `LongStream`, `DoubleStream` cho pipeline số primitive.
- Tránh chuyển qua lại primitive-wrapper trong vòng lặp nóng.
- Kiểm tra API generic buộc boxing; cân nhắc primitive-specialized API nếu profiling chứng minh có lợi.
- Tránh lưu wrapper object trong map/list khi có cấu trúc chuyên dụng phù hợp.
- Dùng `equals()` thay vì `==` khi so sánh giá trị wrapper.
- Đừng dựa vào wrapper cache để bảo đảm không allocation.

Một số API cần wrapper vì muốn biểu diễn `null`, dùng generic hoặc tương thích với framework. Không nên ép mọi trường hợp về primitive nếu semantics yêu cầu phân biệt “không có giá trị” và giá trị mặc định. Có thể dùng `OptionalInt`, `OptionalLong` hoặc kiểu miền dữ liệu phù hợp, nhưng cũng cần đánh giá allocation và API ergonomics.

## 11. Kỹ thuật giảm allocation từ String

- Tránh tạo String mới nếu có thể tái sử dụng literal hoặc dữ liệu bất biến đã có.
- Dùng `StringBuilder` cho nối lặp trong vòng lặp hoặc khi tạo kết quả nhiều phần.
- Chọn capacity ban đầu hợp lý cho builder khi có ước lượng.
- Tránh `split()` hoặc `String.format()` trong đường xử lý nóng nếu có cách parse đơn giản hơn.
- Không gọi `intern()` đại trà cho chuỗi đầu vào có cardinality lớn.
- Chỉ bật String deduplication khi đã đo lợi ích và chi phí trên đúng collector/JDK.
- Giới hạn kích thước và thời gian giữ các String trong cache hoặc request context.
- Tránh giữ toàn bộ payload text nếu chỉ cần một phần; xử lý theo stream hoặc buffer khi phù hợp.

String immutable có lợi cho chia sẻ an toàn và giảm lỗi đồng thời. Tối ưu nên nhắm vào các bản sao và chuỗi tạm không cần thiết, không làm mất tính rõ ràng hoặc khiến code quản lý buffer thủ công quá phức tạp.

## 12. Ví dụ tổng hợp: tối ưu pipeline xử lý số và văn bản

Giả sử một service đọc các dòng văn bản, đếm số lần xuất hiện của mã và trả về tổng số lượng. Cách viết trực tiếp có thể dùng `split`, `HashMap<String,Integer>` và nối String nhiều lần:

```java
Map<String, Integer> counts = new HashMap<>();
String output = "";

for (String line : lines) {
    for (String token : line.split(",")) {
        counts.put(token, counts.getOrDefault(token, 0) + 1);
        output += token;
    }
}
```

Trong workload lớn, code có thể tạo nhiều token String, array từ `split`, wrapper Integer khi cập nhật count, entry node trong map và String trung gian khi nối output.

Một hướng cải thiện có thể là:

```java
String[] lines = {"A,B,A", "C,A"};
int expectedDistinctCodes = 3;
int initialCapacity = (int) Math.ceil(expectedDistinctCodes / 0.75d);
Map<String, Integer> counts = new HashMap<>(initialCapacity);
StringBuilder output = new StringBuilder();

for (String line : lines) {
    int start = 0;
    for (int i = 0; i <= line.length(); i++) {
        if (i == line.length() || line.charAt(i) == ',') {
            String token = line.substring(start, i);
            counts.merge(token, 1, Integer::sum);
            output.append(token);
            start = i + 1;
        }
    }
}
```

Phiên bản này tránh mảng String do `split()` và tránh nối kết quả lặp bằng `+`. Nó vẫn tạo String cho token, vẫn boxing count và vẫn cần map entry. Nếu profiling cho thấy các phần đó chiếm đáng kể, có thể chuyển sang tokenizer theo vùng hoặc primitive counter map.

Trong ví dụ, `initialCapacity` được ước lượng từ số mapping dự kiến và load factor mặc định 0,75. `HashMap` có thể làm tròn kích thước bảng nội bộ lên mức phù hợp; đây là cách giảm khả năng resize chứ không cam kết số bucket bằng đúng `initialCapacity`. Với số lượng cực lớn, cần kiểm tra giới hạn kiểu số và giới hạn bộ nhớ trước khi cấp phát.

Không nên tuyên bố phiên bản sau luôn nhanh hoặc ít heap hơn cho mọi input. `substring()` vẫn tạo kết quả theo implementation hiện đại; nếu token rất nhiều và ngắn, allocation của token vẫn có thể đáng kể. Cần benchmark với phân bố dữ liệu thật và so sánh bytes allocated/request, peak heap, retained heap, CPU và latency.

## 13. Quy trình điều tra heap do collection, boxing và String

Khi heap tăng hoặc GC chạy dày, có thể điều tra theo trình tự:

1. **Xác định triệu chứng:** heap sau GC tăng, allocation rate cao, peak heap tăng hay p95/p99 bị ảnh hưởng.
2. **Lấy dữ liệu:** JFR allocation profile, GC logs hoặc heap dump trong điều kiện đại diện.
3. **Tìm class nổi bật:** `Object[]`, `HashMap$Node`, wrapper class, `String`, `byte[]` hoặc `char[]`.
4. **Tìm owner:** dùng dominator tree và paths to GC roots để xác định collection/cache/request nào giữ object.
5. **Kiểm tra capacity và cardinality:** so sánh size với capacity, số key duy nhất, số wrapper và tỷ lệ chuỗi trùng lặp.
6. **Kiểm tra call site:** tìm `add`, `put`, boxing, `split`, nối String, format và copy collection tạo allocation.
7. **Thử một thay đổi có mục tiêu:** primitive storage, capacity phù hợp, giảm bản sao hoặc giới hạn cache/queue.
8. **Đo lại cùng workload:** so sánh allocation bytes/request, retained heap, GC CPU/pause, throughput và p95/p99.

Phân biệt nguyên nhân tăng heap với nơi heap được giữ. Một vòng lặp có thể tạo hàng triệu object tạm, trong khi một cache nhỏ về số entry lại giữ payload lớn. Heap dump trả lời object nào còn sống; JFR allocation profile giúp tìm nơi tạo object. Hai loại dữ liệu bổ trợ cho nhau.

## 14. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
| --- | --- |
| `ArrayList` chỉ tốn bộ nhớ cho phần tử đang có | Backing array theo capacity, có thể lớn hơn size |
| `List<Integer>` tương đương `int[]` | List giữ reference và wrapper object, cộng overhead collection |
| Autoboxing luôn được JIT loại bỏ | Object được lưu hoặc escape thường vẫn cần tồn tại |
| Mỗi lần boxing luôn tạo object mới | Một số wrapper value có cache; không nên dựa vào cache cho sizing |
| `HashMap` chỉ lưu key và value | Còn table, entry node, liên kết và capacity dư |
| `LinkedList` luôn tiết kiệm hơn khi thêm/xóa | Mỗi phần tử cần node và reference; locality thường kém |
| String chỉ tốn số byte bằng độ dài ký tự | Còn object/array header, coder, alignment và encoding |
| String giống nhau tự động dùng chung toàn bộ object | String object có thể riêng; deduplication chỉ chia sẻ storage trong điều kiện hỗ trợ |
| `substring()` luôn giữ mảng của chuỗi gốc | Hành vi đã thay đổi từ JDK cũ; kiểm tra runtime hiện tại |
| Heap không giảm sau GC nghĩa là leak | JVM, allocator và pool có thể giữ vùng nhớ; cần xem live set và references |

## 15. Nguyên tắc thực hành

- Ước lượng object graph thay vì chỉ nhìn kích thước dữ liệu logic.
- Phân biệt shallow size, retained size, allocation rate và peak heap.
- Chọn collection theo thao tác, locality, size và vòng đời dữ liệu.
- Cấp initial capacity hợp lý để giảm resize nhưng tránh giữ capacity dư quá lớn.
- Ưu tiên primitive storage cho lượng lớn số liệu khi semantics cho phép.
- Nhận diện autoboxing trong generic collection, map update và Stream API.
- Dùng `StringBuilder` cho nối lặp; tránh tạo mảng và chuỗi trung gian không cần thiết.
- Quản lý cache và queue bằng giới hạn dung lượng, TTL và eviction.
- Dùng JOL, heap dump/MAT, JFR và GC logs để đo trên đúng JDK và cấu hình.
- Sau mỗi tối ưu, chạy lại cùng workload và so sánh heap, GC, throughput cùng latency.

Collection, boxing và String là những thành phần quen thuộc nhưng có thể tạo ra object graph lớn hơn nhiều so với dữ liệu nghiệp vụ. Collection thêm backing storage và node; boxing thêm wrapper object và reference; thao tác String có thể tạo buffer hoặc chuỗi trung gian. Hiểu cách biểu diễn, kiểm soát capacity và vòng đời, rồi xác minh bằng profiling giúp giảm heap và GC mà vẫn giữ API dễ dùng, đúng semantics và dễ bảo trì.
