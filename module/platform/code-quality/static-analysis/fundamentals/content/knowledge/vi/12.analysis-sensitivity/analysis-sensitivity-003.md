# Độ nhạy theo ngữ cảnh gọi (context sensitivity)

## 1. Một phương thức Java, nhiều tình huống gọi khác nhau

Xét một phương thức rất đơn giản:

```java
static String identity(String input) {
    return input;
}

static void example() {
    String first = identity("ready");
    String second = identity(null);
    System.out.println(first.length());   // An toàn về null
    // System.out.println(second.length()); // Nếu chạy: NullPointerException
}
```

Hai lời gọi cùng sử dụng `identity`, nhưng **đầu vào hoàn toàn khác nhau**. Tại lời gọi thứ nhất, kết quả chắc chắn khác `null`. Tại lời gọi thứ hai, kết quả chắc chắn là `null`. Nếu bộ phân tích gộp mọi lời gọi `identity` vào một trạng thái chung:

```text
input của identity = NON_NULL ⊔ NULL = MAYBE_NULL
output của identity = MAYBE_NULL
```

thì cả `first` lẫn `second` có thể bị mô tả là `MAYBE_NULL`. Điều đó vẫn là một **xấp xỉ an toàn** trong mô hình nullness, nhưng không đủ chính xác để loại trừ nguy cơ tại `first.length()`. Một bộ phân tích phù hợp có thể báo cảnh báo thừa ở đó.

Nếu công cụ giữ **hai ngữ cảnh gọi riêng biệt**, nó có thể ghi:

```text
Ngữ cảnh C1: identity("ready") -> NON_NULL
Ngữ cảnh C2: identity(null)    -> NULL
```

Khi ấy kết quả trả về từng lời gọi chính xác hơn, và `first.length()` có thể được chứng minh an toàn về null. Khả năng **phân biệt việc phân tích cùng một phương thức trong những ngữ cảnh gọi khác nhau** được gọi là **context sensitivity** — độ nhạy theo ngữ cảnh gọi.

Bài học này thuộc chương **Độ nhạy phân tích** của học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Học phần hướng đến việc hiểu nguyên lý phân tích tĩnh mã nguồn và bytecode Java, đồ thị luồng điều khiển, phân tích luồng dữ liệu, diễn giải trừu tượng, các quy tắc phát hiện lỗi và nguy cơ bảo mật, cách nhận diện false positive và cách tích hợp công cụ vào IDE, build, CI. **Context sensitivity** là một quyết định thiết kế có ảnh hưởng trực tiếp đến độ chính xác và chi phí của những phân tích liên thủ tục đó.

Sau bài này, bạn cần:

1. Phân biệt **caller**, **callee**, **call site**, **call context** và **method summary**.
2. Giải thích vì sao **context-insensitive analysis** có thể trộn thông tin giữa các lời gọi.
3. Theo dõi ví dụ bằng **0-CFA**, **1-call-site sensitivity** và **2-call-site sensitivity** ở mức trực quan.
4. Hiểu **call-string context**, **object sensitivity**, **type sensitivity** và sự khác nhau giữa các phương án.
5. Mô tả cách truyền dữ liệu và kết quả trả về liên thủ tục mà không ghép nhầm các cặp gọi–trả.
6. Phân biệt context sensitivity với flow, path, field và heap sensitivity.
7. Giải thích vì sao ngữ cảnh càng chi tiết có thể giảm false positive nhưng tăng bộ nhớ, thời gian và số trạng thái cần xử lý.
8. Áp dụng khi đọc cảnh báo nullness, taint, tài nguyên, alias trong dự án Java.

## 2. Thuật ngữ nền tảng

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Caller** | Phương thức chứa lời gọi | `example()` gọi `identity(...)` |
| **Callee** | Phương thức được gọi | `identity(String)` |
| **Call site** | Vị trí/lệnh gọi cụ thể trong chương trình hoặc IR | `identity("ready")` và `identity(null)` là hai call site |
| **Call context** | Thông tin đại diện cho tình huống gọi, dùng để phân biệt các lần phân tích callee | Chuỗi call site, đối tượng receiver, kiểu receiver… |
| **Interprocedural analysis** | Phân tích truyền thông tin qua ranh giới các phương thức | Từ đầu vào caller qua callee rồi trở về |
| **Context-insensitive** | Thường dùng một biểu diễn trạng thái/summary chung cho một phương thức, không phân biệt các tình huống gọi | Gộp hai lời gọi `identity` |
| **Context-sensitive** | Giữ một số phân biệt ngữ cảnh giữa các lời gọi | Summary riêng cho call site C1 và C2 |
| **Method summary** | Mô tả trừu tượng tác động hoặc quan hệ đầu vào–đầu ra của phương thức | “Trả nguyên đối số thứ nhất”, “có thể sửa trường x” |
| **Call graph** | Đồ thị thể hiện những phương thức nào có thể gọi phương thức nào | `example → identity` |
| **ICFG** | *Interprocedural Control-Flow Graph*: CFG liên kết các phương thức bằng cạnh gọi và trở về | Cạnh `call → entry` và `exit → return site` |

**Call site** thường là một vị trí trong mã/IR, **không phải một lần gọi lúc chạy**. Một call site trong vòng lặp có thể được thực thi nhiều lần với các đầu vào khác nhau. Context sensitivity theo call site không tự động phân biệt mọi lần gọi runtime đó.

**Context** cũng không nhất thiết chứa toàn bộ call stack thật. Để giữ chi phí hữu hạn, công cụ thường dùng một **abstraction of context**: ví dụ chỉ nhớ call site gần nhất hoặc một chuỗi ngắn những call site gần nhất.

## 3. Context-insensitive: tại sao kết quả bị trộn?

Trở lại mã:

```java
static String identity(String input) {
    return input;
}

static void example() {
    String first = identity("ready"); // Call site A
    String second = identity(null);   // Call site B
    System.out.println(first.length());
}
```

Giả sử ta thiết kế bộ phân tích nullness **liên thủ tục** đơn giản, với miền:

```text
                  MAYBE_NULL
                  /        \
               NULL       NON_NULL
                  \        /
                       ⊥
```

Quy ước `a ⊑ b` nghĩa là `a` chính xác ít nhất bằng `b`; `⊔` là phép hợp nhất để bao phủ các đường/đầu vào khả thi.

### Khi mọi call site dùng chung một trạng thái callee

```text
Call site A: actual input = NON_NULL ---+
                                       |
                                       v
                             identity.input
                                       |
                                  join ⊔
                                       |
                                       v
                                  MAYBE_NULL
                                       |
                                  return input
                                       |
                                       v
                              shared result = MAYBE_NULL
                                       |
             +-------------------------+------------------------+
             v                                                  v
      first = MAYBE_NULL                                second = MAYBE_NULL

Call site B: actual input = NULL ------------------------^
```

Trong mô hình **một summary đầu ra chung chỉ giữ trạng thái nullness**, kết quả từng lời gọi cùng bị hạ xuống `MAYBE_NULL`. Bộ phân tích có thể không loại bỏ được cảnh báo tại `first.length()` dù lời gọi A luôn nhận chuỗi literal.

Đây là **ví dụ minh họa giới hạn của một lựa chọn thiết kế cụ thể**, không phải khẳng định mọi analyzer context-insensitive nhất định sẽ báo. Một summary **quan hệ** đủ mạnh có thể lưu `returnValue == argument0`, áp dụng cho từng actual argument và vẫn suy ra kết quả riêng. Constant propagation nội thủ tục hoặc inlining cũng có thể chứng minh một số trường hợp mà không cần tạo hai bản phân tích callee.

### Khi nào kết quả không an toàn nếu gộp sai?

Một analyzer bảo thủ nên lấy `join` khi trộn các trạng thái có thể xảy ra. Nếu nó **chọn ngẫu nhiên** trạng thái từ call site A rồi dùng cho call site B:

```text
Kết luận sai: identity luôn trả NON_NULL.
Thực tế:      identity(null) trả null.
```

thì nó có thể bỏ sót `NullPointerException`. Khác với mất chính xác gây false positive, việc loại bỏ một khả năng thực tế là lỗi **không vững (unsound)** đối với thuộc tính đang phân tích. Ngữ cảnh có thể được gộp để giảm chi phí, nhưng phép gộp phải giữ tất cả hành vi liên quan theo mô hình bảo đảm.

## 4. Context-sensitive: giữ trạng thái theo từng tình huống gọi

Một cách tổ chức cơ bản là sử dụng khóa:

```text
AnalysisKey = (method, context)
```

Với hai call site:

```text
(identity, A):
    IN.input  = NON_NULL
    OUT.value = NON_NULL

(identity, B):
    IN.input  = NULL
    OUT.value = NULL
```

Thay vì một kết quả chung cho `identity`, mỗi cặp `(method, context)` có **môi trường và summary phân tích riêng**. Lời gọi A nhận kết quả của ngữ cảnh A, lời gọi B nhận kết quả của ngữ cảnh B.

| Vị trí | Context-insensitive, summary nullness đơn giản | Context-sensitive theo call site |
| --- | --- | --- |
| `IN(identity)` từ A | Gộp `NON_NULL` và `NULL` thành `MAYBE_NULL` | A: `NON_NULL` |
| `IN(identity)` từ B | Cũng trạng thái chung trên | B: `NULL` |
| `OUT(identity)` | `MAYBE_NULL` | A: `NON_NULL`; B: `NULL` |
| `first` ở caller | Có thể `MAYBE_NULL` | `NON_NULL` |
| `second` ở caller | Có thể `MAYBE_NULL` | `NULL` |

**Được lợi:** bớt trộn các dữ kiện từ những nơi gọi khác nhau; giảm khả năng cảnh báo giả và giúp truy vết nguồn dữ liệu.

**Trả giá:** phải lưu và tính nhiều phiên bản trừu tượng của cùng một phương thức; một phương thức chung được gọi ở hàng trăm nơi có thể tạo nhiều ngữ cảnh. Phân tích không tự động chính xác tuyệt đối: trong **cùng** một ngữ cảnh vẫn có thể có nhánh, alias, vòng lặp và nhiều giá trị cần hợp nhất.

## 5. Call-string sensitivity: ngữ cảnh dựa vào chuỗi lời gọi

Một cách xây ngữ cảnh là ghi nhớ **dãy call site gần đây** trên đường gọi từ entry tới phương thức hiện tại. Giả sử đường gọi:

```text
main --(site A)--> service --(site B)--> helper --(site C)--> identity
```

Một *call string* đầy đủ có thể là `[A, B, C]`. Để tránh sinh vô số ngữ cảnh, ta chỉ giữ tối đa `k` call site cuối:

```text
k = 0: []
k = 1: [C]
k = 2: [B,C]
k = 3: [A,B,C]
```

### Quy tắc khái niệm

```text
push_k(context, callSite):
    return take_last_k(context + [callSite])
```

Ở entry callee, context mới được tính từ context của caller và vị trí gọi. Tại return, analyzer phải đưa kết quả về **đúng điểm sau lời gọi** trong caller hoặc thực hiện một phép hợp nhất an toàn nếu nó đã trừu tượng hóa thông tin call stack.

| Tên gọi | Ngữ cảnh lưu | Điều phân biệt được |
| --- | --- | --- |
| **0-call-site-sensitive** | Chuỗi rỗng | Không phân biệt lịch sử call site |
| **1-call-site-sensitive** | Call site gần nhất | Hai lời gọi trực tiếp ở hai vị trí khác nhau |
| **2-call-site-sensitive** | Hai call site gần nhất | Một số tình huống có chung lời gọi gần nhất nhưng khác nơi gọi phía trên |
| **k-call-site-sensitive** | Tối đa `k` call site | Phần hậu tố call-chain dài `k` |

Trong văn liệu phân tích chương trình, **`k`-CFA** thường được dùng cho những thiết kế context sensitivity dựa vào chuỗi lời gọi độ dài `k`, nhưng những thuật ngữ và biến thể kỹ thuật cụ thể có thể khác nhau. Khi đọc tài liệu công cụ, hãy kiểm tra **ngữ cảnh thực sự chứa gì**, không chỉ tên viết tắt.

### Ví dụ trực quan: 1 call site chưa đủ khi có wrapper

```java
static String identity(String x) {
    return x;
}

static String wrapper(String x) {
    return identity(x);          // Call site I
}

static void run() {
    String safe = wrapper("ok"); // Call site W1
    String risky = wrapper(null);// Call site W2
}
```

Đường gọi là:

```text
run -(W1)-> wrapper -(I)-> identity
run -(W2)-> wrapper -(I)-> identity
```

Nếu lưu **chỉ call site gần nhất**:

```text
Context của wrapper:
  W1 và W2 khác nhau.

Context của identity:
  Đều chỉ là [I].
```

Như vậy, một phân tích 1-call-site-sensitive có thể phân biệt hai trạng thái `wrapper` nhưng lại **gộp chúng ở `identity`**, vì cả hai đều đi qua call site `I` trong wrapper. Nếu analyzer chỉ có summary nullness chung cho `identity` tại `[I]`, thông tin `NON_NULL` và `NULL` có thể bị trộn ở tầng sâu đó.

Với 2-call-site-sensitive:

```text
identity từ W1: context [W1,I] -> NON_NULL
identity từ W2: context [W2,I] -> NULL
```

Hai đường được phân biệt tốt hơn. Nhưng nếu thêm nhiều tầng wrapper, `k = 2` cũng có thể bỏ mất call site phía trên; **tăng `k` không đồng nghĩa phân biệt được mọi tình huống**. Một bộ phân tích dùng summary quan hệ (ví dụ “trả về đối số”) có thể giữ độ chính xác ngay cả với `k` nhỏ, nên kết quả phụ thuộc cả miền dữ liệu và cách tóm tắt hàm.

### Một call site có thể được thực thi nhiều lần

```java
for (String item : inputs) {
    String result = identity(item); // Chỉ một call site ở đây
    consume(result);
}
```

Dù vòng lặp gọi `identity` nhiều lần, ngữ cảnh call-site của các lần đó vẫn có thể **giống nhau**. Nếu `inputs` chứa cả `null` và chuỗi khác `null`, trạng thái ở ngữ cảnh ấy có thể là `MAYBE_NULL`. Muốn phân biệt từng phần tử, cần thêm thông tin khác như phân tích nhạy theo đường đi, theo giá trị, đối tượng, hoặc một bất biến về collection.

## 6. ICFG và vấn đề ghép đúng cạnh gọi–trả

Phân tích chỉ **trong một phương thức** thường dùng CFG nội thủ tục. Phân tích **liên thủ tục** phải xử lý các đường gọi và trả:

```text
Caller:
   A0
    |
    v
 A1: y = identity(x) --call--> C0: identity entry
    |                            |
    |                       C1: return x
    |                            |
    +<--------return------------+
    |
    v
 A2: use(y)
```

Khi có **hai** nơi gọi `identity`, ICFG có thể nối cả hai nơi gọi tới cùng entry của callee và từ exit callee về cả hai return site. Một phép duyệt ngây thơ đi qua đồ thị phẳng có nguy cơ sinh đường:

```text
Đi vào identity từ call site A
trở về call site B
```

Đây là một đường gọi–trả **không hợp lệ (unrealizable path)** trong mô hình chạy tuần tự thông thường: return phải tiếp tục sau **lời gọi đang hoạt động**, không được ngẫu nhiên trở về điểm khác.

**Context sensitivity** hỗ trợ giữ thông tin để phân biệt những đường như vậy; một số phương pháp dùng mô hình stack/call-return matching hoặc summary tương đương để bảo toàn quan hệ ghép cặp. Tuy nhiên, **có context sensitivity chưa tự động bảo đảm call-return matching hoàn hảo** nếu ngữ cảnh bị giới hạn hay cách xây ICFG/summary chưa chính xác.

### Điều gì xảy ra với ngoại lệ?

Lời gọi Java có thể:

- Hoàn thành bình thường và trả về sau call site.
- Ném ngoại lệ, truyền tới handler phù hợp hoặc rời phương thức.
- Gây tác dụng phụ trên heap trước khi trả về hoặc trước khi ném.

Vì vậy summary không chỉ lưu **giá trị trả về**, mà tùy bài toán còn phải mô hình hóa **trạng thái heap, ngoại lệ và lối ra tương ứng**. Một công cụ chỉ ghép cạnh trở về bình thường mà bỏ cạnh ngoại lệ có thể bỏ sót đường lỗi.

## 7. Context sensitivity dựa vào đối tượng nhận (object sensitivity)

Trong Java hướng đối tượng, một phương thức instance có thể được gọi trên nhiều receiver:

```java
final class Reader {
    private final String label;

    Reader(String label) {
        this.label = label;
    }

    String read() {
        return label;
    }
}

static void inspect() {
    Reader one = new Reader("ok");
    Reader two = new Reader(null);
    String a = one.read();
    String b = two.read();
}
```

Cùng phương thức `Reader.read()` nhưng receiver `one` và `two` trỏ tới **hai đối tượng khác nhau**, với nội dung trường `label` khác nhau. Nếu phân tích gộp tất cả receiver vào một abstract receiver, nó có thể trả `MAYBE_NULL` ở cả hai lời gọi.

**Object-sensitive analysis** dùng thông tin về **đối tượng nhận lời gọi** hoặc chuỗi các đối tượng nhận qua các tầng gọi để tách ngữ cảnh. Một mô hình minh họa:

```text
Context(read trên one) = receiver @R1
Context(read trên two) = receiver @R2

@R1.label = NON_NULL
@R2.label = NULL
```

Nếu `@R1` và `@R2` được tách trong heap abstraction, có thể giữ kết quả `read()` theo từng receiver.

### Object sensitivity không nhất thiết phân biệt mọi instance runtime

Một static analyzer thường dùng **abstract objects**, không lưu mọi đối tượng runtime. Nếu hai đối tượng được tạo tại **cùng một allocation site trong vòng lặp**, một object-sensitive analysis dựa đơn thuần vào allocation site vẫn có thể gộp chúng.

```java
Reader[] readers = new Reader[2];
for (int i = 0; i < readers.length; i++) {
    readers[i] = new Reader(i == 0 ? "ok" : null);
}
```

Trong lần chạy thực, có hai `Reader` khác nhau. Nhưng nếu cùng vị trí `new Reader(...)` được trừu tượng hóa thành một abstract object, ngữ cảnh theo abstract receiver có thể chưa tách được chúng. Độ chính xác phụ thuộc cả **heap abstraction, allocation-site strategy, context depth và phân tích điều kiện**.

### Object sensitivity và call-site sensitivity khác nhau ở đâu?

| Tình huống | Call-site sensitivity | Object sensitivity |
| --- | --- | --- |
| Hai lời gọi tại hai vị trí khác nhau nhưng receiver giống nhau | Có thể tách vì vị trí gọi khác | Có thể gộp nếu receiver context giống |
| Một call site gọi trên nhiều receiver | Có thể gộp vì cùng call site | Có thể tách nếu abstract receivers khác |
| Phương thức `static` không có receiver | Tự nhiên dùng call site/call chain | Cần biến thể/ngữ cảnh khác vì không có `this` |
| Factory tạo nhiều đối tượng trong vòng lặp | Không tự tách từng runtime object | Phụ thuộc cách abstraction các đối tượng |

Không thể nói object sensitivity luôn tốt hơn call-site sensitivity hay ngược lại. Chúng **phân biệt theo những trục khác nhau**; kết quả tùy dạng ứng dụng (thư viện tiện ích static, domain model hướng đối tượng, mã framework, callback…) và thiết kế bộ phân tích.

## 8. Type sensitivity và những biến thể ngữ cảnh khác

Một số phân tích dùng thông tin **kiểu của receiver**, hoặc một chuỗi các kiểu liên quan đến receiver/call chain, thay vì định danh từng abstract object. Ví dụ:

```java
interface Formatter {
    String format(String text);
}

final class UpperFormatter implements Formatter {
    public String format(String text) {
        return text.toUpperCase();
    }
}

final class NullFormatter implements Formatter {
    public String format(String text) {
        return null;
    }
}
```

Nếu callee/receiver có thể thuộc hai lớp khác nhau, phân tích dựa vào kiểu có thể tách một số ngữ cảnh. Tuy nhiên **dynamic dispatch** đã có thể phân biệt `UpperFormatter.format` và `NullFormatter.format` thành hai method target khác nhau, ngay cả trong một phân tích context-insensitive. Vì vậy khi đánh giá lợi ích của **type-sensitive context**, phải tách hiệu quả của **call graph resolution** khỏi hiệu quả của việc lưu thêm context.

Các biến thể thường gặp:

- **Call-site/call-string sensitivity:** ngữ cảnh dựa vào vị trí gọi gần đây.
- **Object sensitivity:** ngữ cảnh dựa vào receiver object hoặc chuỗi receiver.
- **Type sensitivity:** ngữ cảnh dựa vào kiểu của receiver hoặc chuỗi kiểu.
- **Hybrid sensitivity:** kết hợp call site, object, type hoặc thông tin khác.
- **Selective/adaptive context sensitivity:** chỉ tách ngữ cảnh tại các phương thức hoặc trường hợp mang lại lợi ích đủ lớn.

Đây là các **họ chiến lược**, không phải một chuẩn duy nhất. Hai công cụ cùng dùng tên “object-sensitive” có thể khác nhau về độ sâu, abstraction và các trường hợp ngoại lệ; luôn tham khảo định nghĩa cụ thể trong tài liệu của công cụ.

## 9. Bảng so sánh: context sensitivity và các chiều độ nhạy khác

Một bộ phân tích có thể mạnh ở chiều này nhưng yếu ở chiều khác.

| Chiều độ nhạy | Phân biệt điều gì? | Ví dụ câu hỏi |
| --- | --- | --- |
| **Flow-sensitive** | Trạng thái **trước và sau từng lệnh** | `x = null; x = "ok";` thì tại cuối `x` là gì? |
| **Path-sensitive** | Các **đường rẽ nhánh** khác nhau | Sau `if (x != null)`, ở nhánh true có điều kiện gì? |
| **Context-sensitive** | Những **tình huống gọi cùng callee** | `identity("ok")` và `identity(null)` có bị trộn không? |
| **Field-sensitive** | Các **trường khác nhau** của đối tượng | `user.name` và `user.token` có bị gộp không? |
| **Object/heap-sensitive** | Các **đối tượng/vị trí heap** khác nhau | Hai `Reader` có được phân biệt không? |
| **Interprocedural** | Truyền thông tin qua **lời gọi phương thức** | Biết `sanitize(input)` làm gì không? |
| **Concurrency-sensitive** | Một phần tương tác giữa các **thread/happens-before** | Giá trị có thể bị thread khác thay đổi không? |

**Context-sensitive không đồng nghĩa path-sensitive.** Một phân tích có thể tạo summary riêng cho call site A và B, nhưng bên trong từng summary vẫn gộp hai nhánh `if/else` vào một trạng thái. Ngược lại, một phân tích rất path-sensitive trong một phương thức vẫn có thể gộp mọi caller khi phân tích liên thủ tục.

**Context-sensitive không đồng nghĩa flow-sensitive.** Một points-to analysis có thể lưu context theo call site nhưng không lưu thứ tự các lệnh trong từng phương thức; hoặc phân tích có thể flow-sensitive nhưng context-insensitive.

**Interprocedural cũng không tự động context-sensitive.** Bộ phân tích có thể theo lời gọi vào `identity` nhưng chỉ dùng một summary chung cho mọi caller.

### Ví dụ khi chỉ một chiều độ nhạy là chưa đủ

```java
final class Account {
    String userName;
    String token;
}

static void update(Account a, String value) {
    a.userName = value;
}
```

Dù tạo ngữ cảnh riêng cho mọi nơi gọi `update`, nếu mô hình **field-insensitive** gộp `userName` và `token` thành một vùng nhớ, nó có thể suy luận rằng ghi `userName` cũng có thể ảnh hưởng `token`. Để hiểu kết quả, phải xem cả **field sensitivity** và **alias model**, không chỉ context sensitivity.

## 10. Method summaries, cache và phép truyền liên thủ tục

Một analyzer không nhất thiết phải chạy lại toàn bộ lệnh của callee mỗi lần có lời gọi. Nó có thể tính **summary**:

```text
Summary(method, context):
  precondition / abstract input
  possible return values
  possible heap effects
  possible exceptional outcomes
  taint/nullness/resource effects (nếu theo dõi)
```

Ví dụ:

```java
static String trimOrEmpty(String input) {
    return input == null ? "" : input.trim();
}
```

Một summary liên hệ đầu vào–đầu ra có thể cho biết **kết quả luôn khác `null`** nếu hai nhánh hoạt động đúng như mã và các phương thức thư viện được mô hình hóa thích hợp. Summary này có thể được áp dụng ở nhiều call site mà không cần tạo bản sao ngữ cảnh chỉ để chứng minh nullness.

Ngược lại, với:

```java
static String preserve(String input) {
    return input;
}
```

summary chỉ lưu “return có thể null” có thể quá thô; summary **quan hệ** `result == argument0` giúp sử dụng chính xác ở caller. Vì thế có hai cách cải thiện độ chính xác:

1. Tách ngữ cảnh để tính kết quả riêng cho từng kiểu lời gọi.
2. Tăng khả năng biểu diễn summary (ví dụ quan hệ tham số–kết quả).

Có thể kết hợp cả hai, nhưng cả hai đều có chi phí.

### Worklist gắn với ngữ cảnh

Một dạng giải thuật *khái niệm*:

```text
StateKey = (method, context, basicBlock)

worklist = [(entryMethod, emptyContext, entryBlock)]

while worklist không rỗng:
    (m, ctx, block) = pop(worklist)

    input  = join trạng thái từ các dependency hợp lệ
    output = transfer(block, input)

    nếu output thay đổi:
        lưu output cho (m, ctx, block)

        nếu block chứa lời gọi tại site s:
            với mỗi target m2 có thể được gọi:
                ctx2 = selectContext(ctx, s, receiver, m2)
                truyền actual arguments sang formal parameters
                cập nhật (m2, ctx2, entry)

        cập nhật các successor CFG và return dependencies
        thêm các khóa bị ảnh hưởng vào worklist
```

Đây chỉ là **phác thảo luồng phụ thuộc**. Một triển khai đầy đủ cần xử lý call edges, return matching, exceptional exits, recursion, heap effects, thay đổi call graph và cache invalidation. Đặc biệt, khi callee có kết quả mới, phải thông báo **đúng các call site chờ kết quả** và áp dụng summary theo ngữ cảnh của caller.

### Khóa cache phải đủ thông tin

Nếu cache chỉ dùng khóa `methodName` trong khi cùng method được phân tích với hai context khác nhau, nó có thể trả **summary sai context**.

Một khóa cache lý tưởng tùy kiến trúc có thể bao gồm:

```text
(method identity,
 context abstraction,
 abstract input hoặc context-independent summary arguments,
 analyzer/rule version,
 relevant classpath/model configuration)
```

Nhưng cách thiết kế chính xác thay đổi giữa công cụ: một số summary là tổng quát và áp dụng với nhiều input khác nhau; một số phải tái tính khi input hoặc heap abstraction đổi. **Không mặc định** rằng mọi cache đều cần toàn bộ tuple trên; điều kiện bắt buộc là **kết quả tái sử dụng vẫn hợp lệ với lời gọi hiện tại**.

## 11. Vòng lặp, đệ quy và số lượng ngữ cảnh

Mã Java có thể gọi đệ quy:

```java
static int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
```

Nếu dùng **call string không giới hạn**, đệ quy có thể tạo lịch sử:

```text
[R]
[R,R]
[R,R,R]
...
```

Với một `k` hữu hạn, các lịch sử dài hơn `k` được **gộp theo hậu tố**; số ngữ cảnh theo call site được chặn bởi tổng số call site có thể tạo chuỗi dài tối đa `k` trong mô hình cố định. Điều đó giúp không phải tạo ngữ cảnh mới mãi vì độ sâu đệ quy, nhưng có thể làm mất thông tin phân biệt các tầng gọi.

Phân tích còn phải giải các phương trình phụ thuộc vòng giữa những summary đệ quy. Cơ chế **fixed point** trên miền trừu tượng, worklist, SCC và khi cần **widening** giúp tính một xấp xỉ ổn định.

### Đừng suy diễn giá trị thực tế từ ví dụ đệ quy

Hàm `factorial` ở trên có thể **tràn `int`** với đầu vào đủ lớn. Phân tích giá trị nếu dùng số nguyên toán học mà bỏ qua phép quấn vòng 32 bit của Java có thể đưa kết luận không vững. Context sensitivity phân biệt ngữ cảnh gọi nhưng **không tự động giải quyết overflow**, exception hay vấn đề dừng.

### Chi phí tăng khi nào?

Một phương thức gọi ở nhiều site có thể được phân tích nhiều lần; các ngữ cảnh cũng có thể nhân với nhau qua những tầng gọi. Số lượng context thực tế còn phụ thuộc độ sâu `k`, số call site, call graph, độ nhạy theo heap, thư viện và chiến lược giới hạn.

Trong tình huống xấu, số ngữ cảnh có thể tăng rất nhanh theo `k`. Không nên dùng một độ phức tạp tổng quát cố định như `O(n^k)` cho **mọi** analyzer: chi phí còn phụ thuộc miền trừu tượng, quá trình hội tụ, số lượng biến, heap, solver và cách cache summary.

Các chiến lược tiết kiệm:

- Giới hạn call-string depth hoặc object-context depth.
- Dùng summary liên hệ đầu vào–đầu ra thay vì sao chép toàn bộ phương thức.
- Phân biệt context chỉ cho phương thức liên quan thuộc tính cần kiểm tra.
- Hợp nhất những context có trạng thái tương đương theo miền trừu tượng.
- Dùng SCC/worklist để lặp ở đúng vùng phụ thuộc.
- Dùng ngân sách phân tích; khi hết ngân sách cần **xấp xỉ bảo thủ hoặc báo giới hạn**, không tự coi đường chưa phân tích là an toàn.

## 12. Dynamic dispatch, overload và call graph

Trong Java, gọi phương thức instance có thể có nhiều đích:

```java
interface Provider {
    String get();
}

final class FixedProvider implements Provider {
    @Override
    public String get() {
        return "fixed";
    }
}

final class EmptyProvider implements Provider {
    @Override
    public String get() {
        return null;
    }
}

static String load(Provider provider) {
    return provider.get();
}
```

Đối với `load(provider)`, phương thức đích của `provider.get()` có thể phụ thuộc **kiểu runtime** của receiver. Một phân tích call graph thô có thể đưa vào cả hai đích; một phân tích chính xác hơn có thể chứng minh ở một ngữ cảnh receiver chắc chắn là `FixedProvider` và loại `EmptyProvider.get()` khỏi lời gọi đó.

**Nhưng cần phân biệt hai nguồn độ chính xác:**

1. **Call graph/points-to precision:** xác định các target có thể xảy ra.
2. **Context sensitivity:** phân biệt trạng thái và target dựa trên những tình huống gọi khác nhau.

Hai yếu tố có liên hệ, nhưng không đồng nhất. Một call graph đã phân giải chính xác phương thức đích vẫn có thể có summary context-insensitive quá thô; một phân tích context-sensitive với tập target sai cũng có thể đưa kết luận sai.

Trong Java, **overload resolution** chủ yếu được quyết định theo kiểu tĩnh và chữ ký lúc biên dịch, còn **override/dynamic dispatch** có thể chọn implementation theo đối tượng runtime. Khi phân tích bytecode, các opcode như `invokestatic`, `invokespecial`, `invokevirtual`, `invokeinterface` và `invokedynamic` có ngữ nghĩa gọi khác nhau; analyzer phải dựng call graph theo loại lời gọi thực tế.

### Reflection, proxy, dependency injection và callback

Mã ứng dụng Java thường phụ thuộc framework:

- Reflection có thể tạo object/gọi method bằng tên hoặc metadata runtime.
- Proxy/dynamic proxy có thể chuyển lời gọi qua handler.
- Dependency injection có thể cung cấp implementation từ cấu hình bên ngoài.
- Callback, lambda và scheduler có thể tạo đường gọi khó nhận thấy khi chỉ nhìn AST.
- JNI/native methods có thể thay đổi trạng thái mà analyzer không nhìn được nội dung.

Context sensitivity không thể tự bù đắp thiếu sót trong mô hình những cơ chế này. Nếu call graph bỏ qua một target thực, phân tích có nguy cơ **false negative**. Nếu thêm quá nhiều target không thực sự khả thi, có thể có **false positive** do gộp thông tin quá rộng.

## 13. Context sensitivity và alias/heap

Ví dụ:

```java
final class Counter {
    int value;
}

static void write(Counter counter, int value) {
    counter.value = value;
}

static void example(boolean same) {
    Counter left = new Counter();
    Counter right = same ? left : new Counter();
    write(left, 10);
    write(right, 20);
    System.out.println(left.value);
}
```

Nếu `same == true`, `right` alias `left`, nên giá trị `left.value` sau hai lần gọi là 20. Nếu `same == false`, hai object khác nhau và `left.value` là 10.

Để suy luận đúng, analyzer cần kết hợp:

- **Control-flow/path information** về `same`.
- **Points-to/may-alias** giữa `left` và `right`.
- **Heap effects** của `write` (nó ghi trường `value` của tham số thứ nhất).
- **Context sensitivity** nếu cần tách thông tin của hai lời gọi `write(left,10)` và `write(right,20)`.

Một analyzer context-sensitive nhưng **không phân biệt field hoặc object** vẫn có thể gộp mọi `Counter.value`. Một analyzer context-insensitive có summary quan hệ “ghi `counter.value = value`” có thể lại đủ để theo dõi tác động ở caller nếu points-to đủ chính xác. Một lần nữa, chỉ tên gọi “context-sensitive” không xác định toàn bộ năng lực phân tích.

### Strong update và weak update liên quan gì?

Khi có bằng chứng một phép ghi chắc chắn tác động tới **một vị trí heap phân biệt**, analyzer có thể làm **strong update**: thay thông tin cũ bằng giá trị mới. Nếu receiver có thể chỉ nhiều object hoặc một abstract object đại diện nhiều instance, cần **weak update** để giữ khả năng cũ.

Context sensitivity có thể làm points-to sets nhỏ hơn bằng cách tách các lời gọi, từ đó giúp thực hiện strong update trong nhiều tình huống hơn. Nhưng **không phải cứ có context riêng là strong update hợp lệ**; điều kiện còn phụ thuộc tính duy nhất của vị trí heap được ghi.

## 14. Taint và phân tích bảo mật: vì sao ngữ cảnh gọi hữu ích?

Một helper có thể được gọi với dữ liệu không tin cậy từ HTTP request hoặc với chuỗi hằng an toàn:

```java
static String passThrough(String text) {
    return text;
}

static void example(String requestValue) {
    String trusted = passThrough("constant");
    String untrusted = passThrough(requestValue);

    System.out.println(trusted);
    System.out.println(untrusted);
}
```

Trong một bài toán taint, `requestValue` được đánh dấu **tainted** nếu thật sự đến từ nguồn không tin cậy của hệ thống; `"constant"` không mang taint. Nếu summary `passThrough` chỉ lưu một trạng thái chung `MAYBE_TAINTED`, cả hai kết quả có thể bị đánh dấu “có thể taint”.

Với context theo call site:

```text
Call site trusted:   input = CLEAN   -> output = CLEAN
Call site untrusted: input = TAINTED -> output = TAINTED
```

Điều này giúp tránh cảnh báo nhầm tại thao tác tiêu thụ `trusted`. Tuy nhiên, một summary **quan hệ** “taint của return bằng taint của argument0” cũng có thể chính xác mà không cần nhân đôi callee. Do đó lựa chọn giữa context và relational summaries tùy kiến trúc.

### Đừng nhầm taint với lỗ hổng

`System.out.println` trong ví dụ không phải lúc nào cũng là một **security sink**. Để phát hiện SQL injection, command injection hay XSS, công cụ cần mô hình hóa **nguồn dữ liệu, đường truyền, sanitizer và sink theo ngữ cảnh sử dụng**.

Ví dụ dữ liệu truyền tới câu truy vấn SQL:

```java
static void findUser(java.sql.Connection conn, String name)
        throws java.sql.SQLException {
    try (java.sql.PreparedStatement statement =
             conn.prepareStatement(
                 "SELECT id FROM users WHERE name = ?")) {
        statement.setString(1, name);
        try (java.sql.ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                System.out.println(result.getInt("id"));
            }
        }
    }
}
```

Tham số hóa câu truy vấn bảo vệ **giá trị dữ liệu** khỏi bị xử lý như cấu trúc SQL trong tình huống tương ứng. Chỉ phân biệt call context không tự kiểm tra được đúng/sai của một API bảo mật; vẫn cần kiểm chứng cách truyền tham số, quyền truy cập, validator, thư viện và chính sách sink.

### Mỗi cảnh báo vẫn cần đường đi thực tế

Nếu kết quả được gắn `TAINTED` tại sink, hãy hỏi: nó đến từ **ngữ cảnh caller nào**, có bị gộp với nguồn khác không, đường gọi có thực sự khả thi không, có kiểm tra/sanitizer đúng ngữ cảnh hay không? Câu trả lời thường quan trọng hơn việc biết công cụ có nhãn “context-sensitive”.

## 15. Ví dụ Java có thể biên dịch và chạy

Tạo file `ContextSensitivityLab.java` để quan sát hành vi Java **đúng trong runtime**, rồi dùng nó làm đối tượng luyện suy luận trừu tượng.

```java
public final class ContextSensitivityLab {
    private ContextSensitivityLab() {}

    static String identity(String value) {
        return value;
    }

    static String wrapper(String value) {
        return identity(value);
    }

    static final class Box {
        int number;

        Box(int number) {
            this.number = number;
        }

        int read() {
            return number;
        }
    }

    static int read(Box receiver) {
        return receiver.read();
    }

    static void write(Box target, int value) {
        target.number = value;
    }

    static void run(boolean same) {
        String safe = wrapper("hello");  // Site W1
        String risky = wrapper(null);   // Site W2
        System.out.println(safe.length()); // 5
        System.out.println(risky == null);  // true

        Box first = new Box(10);
        Box second = same ? first : new Box(20);

        write(first, 30);
        write(second, 40);

        System.out.println(read(first));  // same: 40; khác: 30
        System.out.println(read(second)); // 40 trong cả hai trường hợp
    }

    public static void main(String[] args) {
        run(true);
        run(false);
    }
}
```

Biên dịch và chạy:

```bash
javac ContextSensitivityLab.java
java ContextSensitivityLab
```

Đầu ra dự kiến:

```text
5
true
40
40
5
true
30
40
```

Nếu muốn quan sát các lời gọi Java ở mức bytecode:

```bash
javac -g ContextSensitivityLab.java
javap -c -p ContextSensitivityLab
```

Lệnh `javap` chỉ hiện chỉ thị JVM, **không tự thực hiện phân tích context-sensitive**. Người học có thể xác định những vị trí `invokestatic` để gọi `wrapper`/`write` và `invokevirtual` cho `receiver.read()`, sau đó dựng ICFG bằng tay.

### Bảng cần tự điền trước khi chạy

| Phần chương trình | Ngữ cảnh 1 | Ngữ cảnh 2 |
| --- | --- | --- |
| `wrapper` | W1 với input `"hello"` | W2 với input `null` |
| `identity` trong `wrapper` | `[W1,I]` nếu giữ hai call site | `[W2,I]` nếu giữ hai call site |
| `run` | `same = true` | `same = false` |
| `second` | Alias `first` | Đối tượng khác `first` |
| Giá trị `first.number` cuối | 40 | 30 |

Khi thực hiện phân tích trên CFG/ICFG, đầu vào `same` có thể chưa biết; muốn suy ra hai cột riêng trong **cùng call site `run`**, còn cần giữ thêm thông tin path/call context hoặc phân tích phân nhánh phù hợp. Ngữ cảnh gọi chỉ theo **call site** không tự phân biệt `run(true)` và `run(false)` ở mức bên trong `run` nếu chúng cùng một call site và dùng summary thô.

## 16. Phân tích cảnh báo: mức chứng cứ nào là đủ?

Giả sử công cụ báo **possible null dereference** tại `safe.length()` trong ví dụ:

| Câu hỏi | Cách kiểm tra |
| --- | --- |
| `safe` nhận kết quả từ lời gọi nào? | `wrapper("hello")` tại W1 |
| `wrapper` có gọi helper khác không? | Có, `identity(value)` tại site I |
| Hai caller W1, W2 có bị gộp ở `identity` không? | Có thể trong summary 1-call-site hoặc context-insensitive kiểu thô |
| Summary có giữ quan hệ result/argument không? | Nếu có, có thể chứng minh `safe != null` ngay cả khi context gộp |
| Có đường gán lại `safe` hoặc side effect không? | Trong ví dụ này không |
| Có bằng chứng lỗi thật ở dòng `safe.length()` không? | Không: `safe` luôn là `"hello"` trong chương trình mẫu |

Nếu công cụ thật sự báo trong phạm vi ngữ nghĩa đúng của ví dụ, đó có thể là một **false positive** từ phân tích thiếu chính xác; nhưng không được gán ngay lỗi cho “thiếu context sensitivity” nếu chưa xác minh **rule thực tế, bytecode, classpath và cách summary hoạt động**. Nếu nó không báo, cũng không chứng minh công cụ đang dùng 2-CFA: có nhiều cách để đạt cùng kết luận.

### Cảnh báo “có thể null” và “chắc chắn null” khác nhau

Tại `risky.length()` nếu bỏ comment và gọi dòng này, phép giải tham chiếu chắc chắn gây NPE trong ví dụ Java; tại `safe.length()` thì không. Trong một analyzer có hai ngữ cảnh, ta có thể giữ `NULL` và `NON_NULL` riêng. Trong analyzer gộp thành `MAYBE_NULL`, **cùng một mức cảnh báo “có thể”** có thể xuất hiện ở cả hai nơi dù mức nguy hiểm thực tế khác nhau.

Đây là lý do người review cần phân biệt:

- **May report:** phân tích không loại trừ được đường nguy hiểm.
- **Must report:** phân tích chứng minh nguy cơ xảy ra trên mọi đường hợp lệ thuộc phạm vi đang xét, khi rule/mô hình cho phép kết luận ấy.
- **Concrete reproduction:** có đầu vào và test tái hiện được lỗi trên Java/JVM thực tế.

Tên và phân loại severity của từng công cụ có thể khác các thuật ngữ này; không suy luận mức bảo đảm chỉ từ màu/độ ưu tiên trên dashboard.

## 17. Context sensitivity không giải quyết mọi false positive

Những tình huống khác có thể làm phân tích cảnh báo thừa hoặc bỏ sót:

| Nguyên nhân | Ví dụ | Context sensitivity giúp đến đâu? |
| --- | --- | --- |
| Gộp caller không liên quan | Hai lời gọi `identity` với nullness khác nhau | Có thể giúp trực tiếp |
| Thiếu path sensitivity | Một call site có điều kiện `if` loại trừ null | Chưa chắc giúp |
| Heap/alias quá thô | Hai đối tượng ở cùng allocation site bị gộp | Chỉ giúp nếu object/heap abstraction cũng được cải thiện |
| Thiếu field sensitivity | Ghi `user.name` bị coi là ghi `user.token` | Không giải quyết trực tiếp |
| Call graph thừa target | Interface bị coi có nhiều implementation không thể xảy ra | Có thể giúp khi context/points-to lọc target; không phải lúc nào |
| Call graph thiếu target | Reflection hoặc native call không được mô hình hóa | Không tự sửa tính không đầy đủ |
| Java overflow hoặc ngoại lệ | Mô hình số nguyên toán học thay `int` 32 bit | Không giải quyết vấn đề ngữ nghĩa |
| Vòng lặp/đệ quy bị giới hạn | Bỏ đường chạy sâu hoặc summary chưa hội tụ | Cần thêm fixed point/invariant và kiểm soát độ vững |
| Lỗi cache/baseline | Dùng kết quả từ commit/rule set cũ | Cần invalidation và khả năng tái lập |

**Soundness và precision là hai tiêu chí khác nhau.** Một phân tích context-insensitive có thể **sound nhưng thiếu chính xác** khi gộp trạng thái bằng `join`. Một phân tích context-sensitive vẫn có thể **unsound** nếu bỏ qua target, exception, alias hoặc dùng summary không bao phủ mọi hành vi.

Trong các công cụ thực tế, thiếu cảnh báo có thể còn do một rule **không được bật**, loại code không được quét, tài nguyên đã hết hoặc lỗi không thuộc phạm vi của analyzer. “Không thấy cảnh báo” không đồng nghĩa “đã chứng minh an toàn”.

## 18. Đánh đổi độ chính xác, hiệu năng và khả năng tái lập

### Tại sao không đặt `k` thật lớn?

Giữ nhiều call site trong context làm tăng số khả năng phân biệt, nhưng cũng có thể:

1. Nhân số bản trạng thái/summaries cần lưu cho cùng một phương thức.
2. Làm bảng points-to, call graph và data-flow lớn hơn.
3. Tăng số vòng lặp của worklist, đặc biệt với recursion và vòng lặp liên thủ tục.
4. Làm cache invalidation sau sửa mã phức tạp hơn.
5. Đẩy thời gian phản hồi IDE/CI vượt ngân sách, dù báo cáo có thể chính xác hơn.

Với phương thức nhỏ được gọi ở hàng nghìn nơi, việc phân tích sâu cho mọi context có thể tốn hơn lợi ích thu được. Ngược lại, với một hàm helper bảo mật được gọi bằng dữ liệu tin cậy và không tin cậy từ nhiều nguồn, phân biệt context có thể cải thiện mạnh chất lượng cảnh báo.

### Cần đo những gì?

| Chỉ số | Ý nghĩa |
| --- | --- |
| Số ngữ cảnh trên mỗi phương thức | Đo mức nở của không gian trạng thái |
| Số trạng thái/worklist iterations | Ước lượng công tính toán |
| Thời gian và bộ nhớ | Khả năng dùng trong IDE/build/CI |
| Số cảnh báo mới hoặc biến mất | Quan sát ảnh hưởng của thay đổi cấu hình |
| Tỷ lệ cảnh báo xác minh được | Chất lượng thực tế, không chỉ số lượng cảnh báo |
| Kết quả trên bug fixture/test | Kiểm tra false positive và false negative đối với tập mẫu đã biết |

Không nên chỉ đếm “ít cảnh báo hơn” để tuyên bố analyzer tốt hơn: cảnh báo giảm có thể do **phân tích chính xác hơn**, hoặc do **bỏ sót đường đi/giới hạn phạm vi**. Muốn đánh giá cần test, bằng chứng và cấu hình tương đương.

## 19. Đưa kiến thức vào IDE, build, CI

Các công cụ phân tích Java có phạm vi và kiến trúc khác nhau:

- **Error Prone:** kiểm tra các mẫu lỗi trong quá trình biên dịch Java; không được mặc định mọi checker đều có phân tích liên thủ tục context-sensitive.
- **PMD:** nhiều quy tắc trên mã nguồn/AST và khả năng phân giải kiểu; độ sâu dữ liệu phụ thuộc quy tắc và phiên bản.
- **SpotBugs:** phân tích bytecode để tìm mẫu lỗi; các detector không nhất thiết chia sẻ cùng miền trừu tượng hoặc mức context sensitivity.
- **Nền tảng tổng hợp như SonarQube:** cung cấp quy tắc, dashboard và quality gate; cần xem analyzer cụ thể và cấu hình để biết mức suy luận.

Khi một cảnh báo chỉ xuất hiện ở CI hoặc biến mất sau nâng cấp plugin, nên ghi:

| Trường cần lưu | Ví dụ thông tin |
| --- | --- |
| Commit/branch | Revision mà báo cáo thực sự quét |
| JDK và compiler | Version dùng để build mã nguồn/bytecode |
| Phân tích mã nguồn hay bytecode | Source, bytecode và debug metadata đi kèm |
| Classpath và dependency | Những lớp và implementation analyzer có thể thấy |
| Tool, plugin và rule version | Rule ID, mức severity, scope |
| Thiết lập phân tích | Giới hạn ngữ cảnh/timeout nếu có cấu hình và tài liệu xác nhận |
| Bộ test/đường tái hiện | Input và call chain liên quan |
| Cache, generated code, baseline | Kết quả cũ có được vô hiệu hóa đúng không? |

Nếu không có tài liệu công cụ chứng minh “đang chạy 1-CFA”, **đừng khẳng định** nó dùng 1-CFA chỉ vì cảnh báo trông giống ví dụ. Trong báo cáo, có thể viết: “Giả thuyết: thông tin hai lời gọi đã bị hợp nhất ở callee; cần đối chiếu trace, quy tắc và tài liệu analyzer.”

Khi nghi ngờ cache phân tích tăng dần không nhất quán, so một lần quét sạch toàn bộ phạm vi với cùng commit, rule set và dependency — nếu công cụ hỗ trợ. Đừng tự kết luận việc thay đổi số cảnh báo đến từ code nếu cấu hình đồng thời thay đổi.

## 20. Thực hành tính tay theo nhiều ngữ cảnh

### Bài A — Nhận diện caller, callee và call site

Với:

```java
static int inc(int n) { return n + 1; }

static int twice(int n) {
    return inc(inc(n));
}

static void run() {
    int a = twice(4);
    int b = twice(8);
}
```

1. Chỉ ra phương thức nào là caller/callee trong mỗi quan hệ.
2. Đếm các **call site** của `twice` trong `run` và của `inc` trong `twice`.
3. Với `twice(4)` và `twice(8)`, hãy ghi call string dài tối đa 1 và 2 cho lời gọi `inc` bên trong.
4. Giải thích vì sao hai biểu thức `inc(n)` xuất hiện **ở hai vị trí cú pháp khác nhau** trong `inc(inc(n))`, dù gọi cùng một phương thức.

### Bài B — Nullness ở hai lời gọi

Cho:

```java
static String identity(String x) { return x; }

static void run() {
    String a = identity("ok");
    String b = identity(null);
}
```

1. Tính `IN`/`OUT` của `identity` nếu chỉ dùng một summary nullness gộp cả hai lời gọi.
2. Tính lại nếu summary được chia theo hai call site.
3. Cho biết một summary **quan hệ** nào có thể giúp giữ chính xác ngay cả khi không tách context.

**Đối chiếu:** summary nullness chung cho `MAYBE_NULL`; hai context cho `NON_NULL` và `NULL`; một summary quan hệ có thể mô tả `return == argument0`.

### Bài C — 1-call-site khác 2-call-site

Với `wrapper` ở mục 5:

1. Đặt tên W1, W2 và I cho ba call site.
2. Viết ngữ cảnh của `wrapper` và `identity` khi `k = 1`.
3. Viết ngữ cảnh của `identity` khi `k = 2`.
4. Giải thích tại sao thay đổi từ `k=1` sang `k=2` có thể giảm sự hợp nhất ở tầng helper.
5. Nêu một lý do summary quan hệ vẫn có thể không cần `k=2`.

**Đối chiếu:** khi `k=1`, hai lời gọi `identity` từ wrapper có cùng context `[I]`; khi `k=2` là `[W1,I]` và `[W2,I]`.

### Bài D — Object sensitivity và points-to

Cho:

```java
Reader first = new Reader("ok");
Reader second = new Reader(null);
String a = first.read();
String b = second.read();
```

1. Gán nhãn hai abstract receivers `@R1` và `@R2` cho hai allocation site.
2. Tính trạng thái trường `label` theo từng receiver.
3. Chỉ ra tại sao gộp receiver có thể cho `MAYBE_NULL` ở cả hai lời gọi.
4. Đổi mã để cả hai đối tượng được tạo tại một allocation site trong vòng lặp; giải thích vì sao receiver context có thể lại bị gộp.

### Bài E — So sánh flow, path và context

Với:

```java
static String choose(String x, boolean useDefault) {
    if (useDefault) {
        return "default";
    }
    return x;
}

static void run() {
    String a = choose(null, true);
    String b = choose(null, false);
}
```

1. Chỉ ra **hai call site** của `choose`.
2. Giải thích cách context sensitivity giúp tách dữ liệu đầu vào `useDefault` của hai lời gọi.
3. Vì sao một phân tích bên trong `choose` vẫn cần mô hình **nhánh true/false**?
4. Viết kết quả runtime của `a` và `b`.
5. Nếu bộ phân tích gộp context nhưng giữ summary quan hệ theo `useDefault`, kết quả có thể vẫn chính xác không?

**Đối chiếu:** `a = "default"`, `b = null`; độ chính xác tùy cách biểu diễn điều kiện và summary.

### Bài F — Kiểm chứng một cảnh báo trong dự án

Chọn **một cảnh báo thực sự xuất hiện** trong dự án Java (nullness, taint, resource, alias hoặc kết quả trả về từ helper). Không cần chọn tool mới nếu dự án đã có analyzer phù hợp.

Điền bảng:

| Bằng chứng | Nội dung cần ghi |
| --- | --- |
| Cảnh báo | Công cụ, phiên bản, rule ID, dòng mã và commit |
| Chuỗi gọi | Caller → call site → callee → nơi trả về |
| Context giả định | Những call site/receiver nào có thể bị gộp? |
| Trạng thái | Nullness/taint/points-to tại nơi dùng |
| Kiểm chứng | Test tái hiện, điều kiện bảo vệ, API contract hoặc lời gọi khác |
| Kết luận | True positive, false positive hoặc needs investigation |

Đừng bịa rule ID hoặc khẳng định tool có 1-CFA/object sensitivity nếu chưa có bằng chứng tài liệu. Nếu báo cáo không có cảnh báo liên quan, ghi nhận điều đó và các giới hạn của lần quét.

### Phiếu tự đánh giá

| Năng lực | Đạt khi |
| --- | --- |
| Nhận biết call site | Phân biệt vị trí gọi và lần gọi runtime |
| 0/1/2 call context | Tự tạo được hậu tố call string theo `k` |
| Data-flow liên thủ tục | Giải thích được vì sao gộp input có thể làm mất precision |
| Return matching | Không ghép return từ lời gọi A về site B |
| Object sensitivity | Phân biệt receiver runtime và abstract receiver |
| Độ nhạy độc lập | Không nhầm context với path/flow/field |
| Cảnh báo | Có đường gọi và bằng chứng cho kết luận |
| Hiệu năng | Giải thích được lợi ích và chi phí khi tăng context depth |

## 21. Những ngộ nhận thường gặp

1. **“Context-sensitive nghĩa là phân tích theo mọi đường chạy.”** Không; path sensitivity là một chiều khác.
2. **“Context-insensitive luôn báo sai.”** Không; summary quan hệ hoặc rule cục bộ có thể đủ chính xác.
3. **“Một call site tương đương một lần gọi runtime.”** Sai; call site trong vòng lặp có thể chạy nhiều lần.
4. **“`k=1` luôn phân biệt mọi caller.”** Không; hai caller khác nhau có thể đến helper qua cùng một call site bên trong wrapper.
5. **“Tăng `k` càng lớn thì không bao giờ có giá phải trả.”** Sai; số trạng thái, summary và chi phí xử lý có thể tăng mạnh.
6. **“Object-sensitive nghĩa là mỗi object runtime được phân biệt.”** Không; abstract receiver có thể đại diện nhiều object.
7. **“Có call graph là đã context-sensitive.”** Không; việc biết các method target không tự tạo ngữ cảnh.
8. **“Không có receiver thì object sensitivity vẫn hoạt động y hệt.”** Phương thức static không có `this`, cần quy tắc/context khác.
9. **“Một summary duy nhất luôn làm mất quan hệ input–output.”** Không; relational summary có thể biểu diễn tác động theo tham số.
10. **“Context sensitivity tự chữa alias, field, overflow và reflection.”** Không; những thành phần này cần mô hình bổ sung.
11. **“Mỗi công cụ phân tích Java đều dùng 1-CFA hoặc 2-CFA.”** Không; chiến lược khác nhau giữa công cụ, rule và version.
12. **“Cảnh báo biến mất sau khi tăng độ nhạy nghĩa là chắc chắn mã không lỗi.”** Không; cần kiểm chứng coverage và tính đúng của mô hình.

## 22. Câu hỏi tự kiểm tra cuối bài

1. Context sensitivity phân biệt điều gì mà một phân tích interprocedural context-insensitive thường gộp lại?
2. Hai lời gọi tới cùng callee ở hai dòng mã khác nhau có bao nhiêu call site? Nếu cùng một dòng gọi trong vòng lặp thì sao?
3. Vì sao `identity("ready")` và `identity(null)` có thể tạo `MAYBE_NULL` khi dùng summary nullness chung?
4. Một summary `return == argument0` giúp khắc phục hạn chế trên theo cách nào?
5. Viết call strings tương ứng `k=0,1,2` cho đường `main → wrapper → identity`.
6. Vì sao `k=1` có thể không phân biệt `identity` được gọi qua hai context khác nhau của `wrapper`?
7. Object sensitivity chọn ngữ cảnh dựa trên thông tin nào? Vì sao allocation-site abstraction ảnh hưởng kết quả?
8. Cho ví dụ context-sensitive nhưng path-insensitive; cho ví dụ flow-sensitive nhưng context-insensitive.
9. Vì sao trong ICFG cần ghép đúng đường call/return? Điều gì sai nếu return của A đi tới B?
10. Khi có đệ quy, vì sao không thể lưu call string vô hạn mà vẫn bảo đảm ngân sách phân tích hữu hạn?
11. Trong một chương trình Java có dynamic dispatch, tại sao context sensitivity không thay thế được call graph resolution?
12. Khi cảnh báo taint phát sinh ở helper dùng chung, cần xét những caller nào và vì sao?
13. Khi số cảnh báo giảm sau thay đổi cấu hình, bạn cần đo và xác minh điều gì trước khi tuyên bố chất lượng cải thiện?
14. Nếu IDE và CI cho kết quả khác nhau, các yếu tố JDK, classpath, rule, bytecode và cache có vai trò gì?

**Ghi nhớ:** **Độ nhạy theo ngữ cảnh gọi** cho phép phân tích tĩnh phân biệt **cùng một phương thức trong nhiều tình huống gọi khác nhau**, thay vì luôn trộn mọi đầu vào, heap effect và kết quả vào một summary chung. Call-site sensitivity ghi nhớ vị trí gọi; object/type sensitivity dùng thông tin về receiver hoặc kiểu. Tách context có thể cải thiện độ chính xác của suy luận null, taint, alias và tài nguyên, nhưng có chi phí và **không thay thế** flow, path, field sensitivity hay mô hình Java/JVM đúng. Khi đọc cảnh báo, hãy đối chiếu **ngữ cảnh nào đã dẫn đến trạng thái nguy hiểm**, bằng chứng đường đi và giới hạn thực tế của công cụ, thay vì suy đoán từ tên thuật toán.
