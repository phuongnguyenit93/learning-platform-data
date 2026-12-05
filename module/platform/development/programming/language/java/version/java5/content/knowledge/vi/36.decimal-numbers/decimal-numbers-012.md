# Phân biệt equals với compareTo của BigDecimal

BigDecimal có hai cách phổ biến để so sánh: equals() và compareTo(). Chúng không trả lời cùng một câu hỏi. equals() kiểm tra cả giá trị số lẫn scale, còn compareTo() so sánh giá trị số và bỏ qua khác biệt scale.

Vì vậy, hai đối tượng new BigDecimal("2.0") và new BigDecimal("2.00") có cùng giá trị số nhưng equals() trả về false, trong khi compareTo() trả về 0. Khác biệt này ảnh hưởng trực tiếp tới HashSet/HashMap và TreeSet/TreeMap: nhóm collection dựa trên equals/hashCode có thể giữ cả hai, còn nhóm collection sắp xếp theo thứ tự tự nhiên của BigDecimal xem chúng là cùng một khóa hoặc phần tử.

Khi xử lý số thập phân nghiệp vụ, cần xác định “bằng nhau” nghĩa là cùng giá trị số hay cùng cả cách biểu diễn. Chọn phép so sánh và cách chuẩn hóa theo đúng ý nghĩa đó để tránh lỗi tra cứu, loại trùng hoặc ghi đè dữ liệu.

## 1. BigDecimal lưu giá trị số cùng scale

Có thể hiểu giá trị của BigDecimal qua hai thành phần:

- Unscaled value: số nguyên không có dấu thập phân.
- Scale: số chữ số thập phân, theo công thức giá trị = unscaled value × 10 mũ âm scale.

Ví dụ:

| Cách tạo | Unscaled value | Scale | Giá trị số |
| --- | ---: | ---: | ---: |
| `new BigDecimal("2.0")` | 20 | 1 | 2 |
| `new BigDecimal("2.00")` | 200 | 2 | 2 |
| `new BigDecimal("200")` | 200 | 0 | 200 |

Hai giá trị đầu biểu diễn cùng một số nhưng khác scale. Scale có thể mang ý nghĩa trong một số domain: số chữ số thập phân đã công bố, độ chính xác của phép đo hoặc định dạng tiền tệ. Tuy nhiên, ở domain khác, scale chỉ là chi tiết biểu diễn và hai giá trị có cùng số học cần được xem là tương đương.

BigDecimal immutable. Các phép toán trả về BigDecimal mới, vì vậy so sánh không làm thay đổi hai toán hạng.

## 2. equals(): so sánh giá trị và scale

equals(Object) của BigDecimal trả về true khi hai đối tượng có cùng giá trị số và cùng scale. Khác scale thì không bằng nhau theo equals, kể cả khi compareTo cho kết quả 0:

```java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");
BigDecimal c = new BigDecimal("2.0");

System.out.println(a.equals(b)); // false
System.out.println(a.equals(c)); // true
```

equals() phù hợp khi cách biểu diễn là một phần của identity cần so sánh. Ví dụ, nếu ứng dụng chủ ý phân biệt giá trị được ghi với một hay hai chữ số thập phân, scale là một phần của hợp đồng dữ liệu.

Với BigDecimal, không nên suy luận rằng hai số có cùng giá trị toán học thì equals phải true. Quy tắc của lớp này cố ý giữ scale trong phép so sánh equals.

## 3. compareTo(): so sánh giá trị số

compareTo(BigDecimal) so sánh thứ tự số học. Nó bỏ qua khác biệt scale nếu giá trị số bằng nhau:

```java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");
BigDecimal c = new BigDecimal("2.01");

System.out.println(a.compareTo(b)); // 0
System.out.println(a.compareTo(c)); // số âm
System.out.println(c.compareTo(a)); // số dương
```

Kết quả compareTo có ba ý nghĩa:

- Số âm: giá trị bên trái nhỏ hơn giá trị bên phải.
- Số 0: hai giá trị bằng nhau về mặt số học.
- Số dương: giá trị bên trái lớn hơn giá trị bên phải.

Không cần giả định kết quả luôn chính xác là -1 hoặc 1. Hãy kiểm tra nhỏ hơn 0, bằng 0 hoặc lớn hơn 0, hay dùng trực tiếp trong điều kiện.

compareTo() phù hợp khi cần kiểm tra số tiền có bằng nhau về số học, so sánh ngưỡng, sắp xếp hoặc xác định thứ tự giữa các giá trị thập phân.

## 4. Ví dụ đối chiếu trực tiếp

| Biểu thức | Kết quả | Lý do |
| --- | --- | --- |
| `new BigDecimal("2.0").equals(new BigDecimal("2.00"))` | false | Scale 1 khác scale 2 |
| `new BigDecimal("2.0").compareTo(new BigDecimal("2.00"))` | 0 | Cùng giá trị số 2 |
| `new BigDecimal("2.00").compareTo(new BigDecimal("2.01"))` | Số âm | 2 nhỏ hơn 2.01 |
| `new BigDecimal("-2.0").compareTo(new BigDecimal("-2.00"))` | 0 | Cùng giá trị số âm 2 |
| `new BigDecimal("0.0").equals(new BigDecimal("0.00"))` | false | Scale khác nhau |
| `new BigDecimal("0.0").compareTo(new BigDecimal("0.00"))` | 0 | Cả hai đều có giá trị số 0 |

Ví dụ với số âm cũng tuân theo so sánh số học thông thường. Scale khác nhau không làm thay đổi dấu hoặc thứ tự số học.

## 5. hashCode() đi cùng equals()

Hợp đồng của Object.hashCode() yêu cầu hai object bằng nhau theo equals() phải có cùng hash code. BigDecimal thực hiện hợp đồng đó và hash code của nó có xét đến scale.

Do đó:

```java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.equals(b)); // false
System.out.println(a.hashCode() == b.hashCode()); // false với hai giá trị này
```

Không dùng hash code để kiểm tra hai BigDecimal có cùng giá trị số. Hash code chỉ phục vụ cấu trúc hash; hai object khác nhau vẫn có thể trùng hash code, và hai BigDecimal cùng giá trị số nhưng khác scale có thể có hash code khác nhau.

Nếu equals trả về true thì hashCode phải giống nhau. Chiều ngược lại không được bảo đảm: hash code giống nhau không chứng minh equals true.

## 6. Tác động trong HashSet và HashMap

HashSet và HashMap xác định khóa/phần tử bằng hợp đồng hashCode() và equals(). Vì BigDecimal có equals phân biệt scale, hai giá trị 2.0 và 2.00 là hai phần tử/khóa khác nhau:

```java
Set<BigDecimal> values = new HashSet<BigDecimal>();
values.add(new BigDecimal("2.0"));
values.add(new BigDecimal("2.00"));

System.out.println(values.size()); // 2
System.out.println(values.contains(new BigDecimal("2.0"))); // true
System.out.println(values.contains(new BigDecimal("2.000"))); // false
```

Phần tử 2.000 không được tìm thấy vì equals của nó khác scale so với cả 2.0 và 2.00.

Tương tự với HashMap:

```java
Map<BigDecimal, String> labels = new HashMap<BigDecimal, String>();
labels.put(new BigDecimal("2.0"), "one decimal");
labels.put(new BigDecimal("2.00"), "two decimals");

System.out.println(labels.size()); // 2
System.out.println(labels.get(new BigDecimal("2.0"))); // one decimal
System.out.println(labels.get(new BigDecimal("2.000"))); // null
```

Nếu nghiệp vụ xem các scale khác nhau là cùng một khóa số học, cách dùng trực tiếp BigDecimal làm hash key sẽ không thể hiện đúng quy tắc đó. Cần chuẩn hóa khóa trước khi đưa vào map hoặc thiết kế key riêng theo domain.

## 7. Tác động trong TreeSet và TreeMap

TreeSet và TreeMap dựa trên comparator hoặc thứ tự tự nhiên của phần tử/khóa. Thứ tự tự nhiên của BigDecimal dùng compareTo(). Khi compareTo trả về 0, collection sắp xếp xem hai giá trị tương đương về mặt thứ tự:

```java
Set<BigDecimal> values = new TreeSet<BigDecimal>();
values.add(new BigDecimal("2.0"));
values.add(new BigDecimal("2.00"));

System.out.println(values.size()); // 1
System.out.println(values.contains(new BigDecimal("2.000"))); // true
```

TreeSet chỉ giữ một phần tử trong nhóm có compareTo bằng 0. Vì vậy kết quả khác HashSet: HashSet giữ cả 2.0 và 2.00, còn TreeSet xem chúng là một phần tử theo thứ tự tự nhiên.

Với TreeMap, việc put một khóa mới có compareTo bằng 0 cập nhật giá trị gắn với khóa tương đương đã có:

```java
Map<BigDecimal, String> labels = new TreeMap<BigDecimal, String>();
labels.put(new BigDecimal("2.0"), "first");
labels.put(new BigDecimal("2.00"), "second");

System.out.println(labels.size()); // 1
System.out.println(labels.get(new BigDecimal("2.000"))); // second
```

Đây là hành vi đúng theo quy tắc comparator của sorted map. Nếu ứng dụng cần phân biệt scale, TreeMap/TreeSet với thứ tự tự nhiên của BigDecimal không phù hợp để biểu diễn sự phân biệt đó.

## 8. BigDecimal có natural ordering không nhất quán với equals

Trong Java, Comparable khuyến nghị thứ tự tự nhiên nên nhất quán với equals: x.compareTo(y) == 0 nên tương đương x.equals(y). Tuy nhiên, đây là khuyến nghị mạnh, không phải điều kiện bắt buộc cho mọi lớp.

BigDecimal là trường hợp được tài liệu API nêu rõ là thứ tự tự nhiên không nhất quán với equals:

- equals phân biệt scale.
- compareTo so sánh giá trị số và bỏ qua scale.

Điều này không phải lỗi của HashSet hay TreeSet. Mỗi collection tuân theo hợp đồng so sánh của nó:

| Collection | Cơ chế xác định trùng | BigDecimal 2.0 và 2.00 |
| --- | --- | --- |
| HashSet | hashCode + equals | Hai phần tử |
| HashMap | hashCode + equals của key | Hai khóa |
| TreeSet tự nhiên | compareTo | Một phần tử |
| TreeMap tự nhiên | compareTo | Một khóa |
| List | Không tự loại trùng khi thêm | Có thể chứa cả hai |

Khi dùng một BigDecimal trong nhiều loại collection, phải giữ nhất quán kỳ vọng về equality. Nếu một cấu trúc xem hai giá trị là một còn cấu trúc khác xem là hai, luồng dữ liệu có thể gây bất ngờ.

## 9. Số 0 và scale khác nhau

Số 0 cũng có khác biệt scale:

```java
BigDecimal zero1 = new BigDecimal("0");
BigDecimal zero2 = new BigDecimal("0.00");

System.out.println(zero1.equals(zero2)); // false
System.out.println(zero1.compareTo(zero2)); // 0
```

Điều này có thể xuất hiện trong phép tính tổng, kết quả chia hoặc dữ liệu nhận từ nhiều nguồn. Nếu dùng số 0 làm key hoặc kiểm tra sentinel, hãy quyết định scale có ý nghĩa không.

BigDecimal không giữ một giá trị âm 0 riêng biệt theo nghĩa số học. Chuỗi đầu vào như "-0.00" vẫn biểu diễn giá trị zero; scale có thể được giữ lại trong biểu diễn.

## 10. stripTrailingZeros() để chuẩn hóa biểu diễn

Nếu nghiệp vụ coi các giá trị cùng số học là tương đương và scale không có ý nghĩa, stripTrailingZeros() có thể tạo biểu diễn chuẩn hóa bằng cách bỏ các số 0 thập phân không cần thiết:

```java
BigDecimal a = new BigDecimal("2.0").stripTrailingZeros();
BigDecimal b = new BigDecimal("2.00").stripTrailingZeros();

System.out.println(a.equals(b)); // true
System.out.println(a); // 2
System.out.println(b); // 2
```

Khi chuẩn hóa theo cách này, hai giá trị có cùng số học thường trở thành BigDecimal có cùng unscaled value và scale, nên equals/hashCode nhất quán cho mục đích làm khóa.

### 10.1. Lưu ý về scale âm

stripTrailingZeros() có thể tạo BigDecimal với scale âm. Ví dụ:

```java
BigDecimal value = new BigDecimal("1000");
BigDecimal normalized = value.stripTrailingZeros();

System.out.println(normalized); // 1E+3
System.out.println(normalized.scale()); // -3
System.out.println(normalized.compareTo(value)); // 0
```

Giá trị số vẫn là 1000, nhưng biểu diễn đã chuyển thành dạng mũ với scale -3. Vì vậy:

- Chỉ dùng chuẩn hóa này khi scale không phải dữ liệu nghiệp vụ cần giữ.
- Không dùng biểu diễn đã chuẩn hóa trực tiếp làm nội dung hiển thị nếu yêu cầu cần số chữ số thập phân cố định.
- Nếu cần hiển thị hai chữ số, áp dụng scale hiển thị ở bước format riêng.
- Nếu cần scale cố định trong domain, chuẩn hóa bằng scale domain đã quy định thay vì strip trailing zeros.

Với zero, stripTrailingZeros() trả về biểu diễn zero chuẩn có scale 0. Điều này cũng có nghĩa 0.00 không giữ scale 2 sau chuẩn hóa.

## 11. Chuẩn hóa theo scale cố định của nghiệp vụ

Một số domain quy định mọi giá trị có cùng scale, chẳng hạn số tiền được lưu ở hai chữ số thập phân. Khi đó có thể chuẩn hóa về scale cố định trước khi so sánh hoặc làm khóa:

```java
static BigDecimal normalizeMoney(BigDecimal amount) {
    return amount.setScale(2, RoundingMode.UNNECESSARY);
}

BigDecimal a = normalizeMoney(new BigDecimal("2.0"));
BigDecimal b = normalizeMoney(new BigDecimal("2.00"));

System.out.println(a.equals(b)); // true
```

UNNECESSARY bảo đảm việc đưa về scale 2 không phải bỏ chữ số khác 0. Giá trị 2.001 sẽ ném ArithmeticException thay vì âm thầm làm tròn.

Nếu nghiệp vụ cho phép làm tròn, hãy dùng RoundingMode được quy định rõ. Không chọn rounding mode tùy tiện chỉ để ép các giá trị về cùng scale; thao tác chuẩn hóa có thể thay đổi giá trị số.

Scale cố định chỉ phù hợp khi domain thật sự định nghĩa scale đó. Đừng ép mọi BigDecimal trong hệ thống về hai chữ số nếu có đại lượng cần độ chính xác khác, chẳng hạn tỷ giá, lãi suất hoặc số đo khoa học.

## 12. Chọn cách so sánh theo mục đích

| Câu hỏi nghiệp vụ | Cách kiểm tra phù hợp |
| --- | --- |
| Hai biểu diễn có cùng giá trị và cùng scale không? | `a.equals(b)` |
| Hai số có cùng giá trị số không, bất kể scale? | `a.compareTo(b) == 0` |
| a có nhỏ hơn b về số học không? | `a.compareTo(b) < 0` |
| a có lớn hơn b về số học không? | `a.compareTo(b) > 0` |
| Hai giá trị có cần làm key hash theo số học không? | Chuẩn hóa cùng biểu diễn trước khi dùng equals/hashCode |
| Cần lưu khác biệt scale như một phần dữ liệu? | Giữ scale và dùng equals/hashCode |
| Cần tập hợp sắp xếp và coi giá trị cùng số học là một? | TreeSet/TreeMap theo natural ordering có thể phù hợp |
| Cần tập hợp sắp xếp nhưng vẫn phân biệt scale? | Dùng comparator có tie-break theo scale hoặc một key domain rõ ràng |

Không viết helper tên isEqual() mà không ghi rõ equality theo biểu diễn hay theo số học. Tên như sameNumericValue() hoặc sameRepresentation() thể hiện chính xác hơn hợp đồng.

## 13. Comparator khi cần thứ tự có phân biệt scale

Nếu cần sắp xếp theo giá trị số nhưng vẫn phân biệt 2.0 và 2.00 trong sorted collection, comparator có thể so sánh số học trước, rồi dùng scale làm tiêu chí phụ:

```java
Comparator<BigDecimal> numericThenScale =
        new Comparator<BigDecimal>() {
            @Override
            public int compare(BigDecimal left, BigDecimal right) {
                int byValue = left.compareTo(right);
                if (byValue != 0) {
                    return byValue;
                }
                if (left.scale() < right.scale()) {
                    return -1;
                }
                if (left.scale() > right.scale()) {
                    return 1;
                }
                return 0;
            }
        };

Set<BigDecimal> values = new TreeSet<BigDecimal>(numericThenScale);
values.add(new BigDecimal("2.0"));
values.add(new BigDecimal("2.00"));

System.out.println(values.size()); // 2
```

Comparator này giữ thứ tự số học làm tiêu chí chính và dùng scale để phân biệt biểu diễn khi giá trị số bằng nhau. Với BigDecimal, nếu compareTo trả về 0 và scale bằng nhau thì equals cũng trả về true. Vì thế comparator này nhất quán với equals.

Nếu có thêm thuộc tính khác cần phân biệt, phải đưa chúng vào tiêu chí phụ để comparator phản ánh đúng identity của key. Comparator dùng cho TreeSet/TreeMap phải có thứ tự nhất quán và có tính bắc cầu.

## 14. Stream distinct và sorted từ Java 8

Khi dùng Stream API, distinct() loại trùng dựa trên equals/hashCode, còn sorted() không tự loại phần tử có compareTo bằng 0:

```java
List<BigDecimal> values = Arrays.asList(
        new BigDecimal("2.0"),
        new BigDecimal("2.00"));

System.out.println(values.stream().distinct().count()); // 2
System.out.println(values.stream().sorted().count());   // 2
```

distinct() giữ cả hai vì equals trả về false. sorted() chỉ sắp xếp; nó không biến List thành Set. Nếu thu kết quả vào TreeSet, quy tắc compareTo của TreeSet mới quyết định hai giá trị có được giữ riêng hay không.

Stream API có từ Java 8; phần equals/compareTo và collection semantics nêu trên vẫn áp dụng cho code Java 5. Với baseline Java 5, dùng vòng lặp và collection tương ứng thay cho Stream.

## 15. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng equals để so sánh giá trị tiền | 2.0 và 2.00 bị xem là khác | Dùng compareTo == 0 nếu scale không quan trọng |
| Dùng compareTo khi scale là dữ liệu cần phân biệt | Hai biểu diễn khác scale bị xem là tương đương | Dùng equals hoặc key domain |
| Nghĩ HashSet và TreeSet có cùng quy tắc trùng | Kích thước collection khác nhau | Hiểu HashSet dùng equals/hashCode, TreeSet dùng comparator |
| Dùng BigDecimal làm HashMap key nhưng lookup với scale khác | Không tìm thấy khóa đã lưu | Chuẩn hóa key theo một quy tắc duy nhất |
| Nghĩ hashCode giống nhau chứng minh hai số bằng nhau | Có thể gặp hash collision | Dùng equals hoặc compareTo theo mục đích |
| Gọi stripTrailingZeros() mà quên scale âm | Output có thể thành dạng mũ | Tách normalization key khỏi formatting |
| Chuẩn hóa bằng setScale với rounding tùy tiện | Có thể thay đổi giá trị nghiệp vụ | Dùng scale và rounding mode được đặc tả |
| Dùng == cho hai BigDecimal | So sánh identity tham chiếu | Dùng equals hoặc compareTo |
| Nghĩ sorted List tự loại giá trị compareTo bằng 0 | List vẫn chứa cả hai phần tử | Chỉ Set/Map mới áp dụng quy tắc uniqueness của collection |
| Comparator trả 0 cho hai key cần phân biệt | TreeSet/TreeMap gộp chúng | Thêm tiêu chí phụ như scale hoặc domain ID |

## 16. Bài tập thực hành

### Bài 1 — Cùng giá trị số

Với a = new BigDecimal("5.0") và b = new BigDecimal("5.00"), kết quả của equals và compareTo là gì?

**Đáp án:** a.equals(b) là false vì scale khác nhau; a.compareTo(b) là 0 vì giá trị số bằng nhau.

### Bài 2 — HashSet

Thêm 5.0 và 5.00 vào HashSet. Set có bao nhiêu phần tử?

**Đáp án:** hai phần tử, vì HashSet dùng hashCode/equals và BigDecimal.equals phân biệt scale.

### Bài 3 — TreeSet

Thêm 5.0 và 5.00 vào TreeSet tự nhiên. Set có bao nhiêu phần tử?

**Đáp án:** một phần tử, vì compareTo trả về 0 và TreeSet dùng thứ tự tự nhiên để xác định phần tử tương đương.

### Bài 4 — Lookup HashMap

Đưa khóa 10.00 vào HashMap rồi gọi get bằng khóa 10.0. Vì sao có thể nhận null?

**Đáp án:** hai khóa khác nhau theo equals do scale khác nhau; cần chuẩn hóa key hoặc lookup với cùng biểu diễn.

### Bài 5 — Chuẩn hóa

Khi scale không có ý nghĩa và cần dùng BigDecimal làm hash key theo giá trị số, có thể dùng cách nào?

**Đáp án:** chuẩn hóa nhất quán bằng stripTrailingZeros() trước khi đưa vào HashMap/HashSet. Cần nhớ kết quả có thể có scale âm và không dùng trực tiếp làm chuỗi hiển thị.

### Bài 6 — Scale cố định

Domain yêu cầu mọi giá trị có scale 2 và từ chối mọi thao tác phải làm tròn. Dùng API nào?

**Đáp án:** setScale(2, RoundingMode.UNNECESSARY); giá trị như 2.001 sẽ ném ArithmeticException.

### Bài 7 — Sorted collection cần phân biệt scale

Muốn TreeSet sắp xếp theo giá trị số nhưng vẫn giữ cả 3.0 và 3.00, cần làm gì?

**Đáp án:** truyền Comparator so sánh bằng compareTo trước, rồi dùng scale làm tiêu chí phụ khi compareTo trả về 0.

## Ghi nhớ

- BigDecimal.equals() so sánh cả giá trị số và scale; compareTo() chỉ so sánh giá trị số.
- 2.0 và 2.00: equals là false, compareTo là 0.
- hashCode() tuân theo equals; không dùng hash code để kiểm tra bằng nhau về số học.
- HashSet/HashMap dùng equals/hashCode; TreeSet/TreeMap tự nhiên dùng compareTo và có thể gộp các giá trị khác scale.
- Thứ tự tự nhiên BigDecimal không nhất quán với equals; đây là hành vi được API tài liệu hóa.
- stripTrailingZeros() có thể chuẩn hóa biểu diễn nhưng tạo scale âm; tách chuẩn hóa key khỏi định dạng hiển thị.
- Nếu domain quy định scale cố định, chuẩn hóa bằng setScale() và rounding mode rõ ràng.
- Dùng compareTo() cho so sánh số học, equals() khi scale là một phần identity; không dùng == để so sánh giá trị BigDecimal.
- Khi dùng sorted collection và cần phân biệt scale, thêm tiêu chí phụ vào Comparator.
