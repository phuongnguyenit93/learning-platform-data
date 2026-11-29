# Quy tắc dominance, exhaustiveness và nhãn case hợp lệ với primitive patterns

## 1. Mục tiêu và tình trạng hiện hành

Sau bài học, bạn có thể:

1. Phân biệt **nhãn `case` hằng**, **nhãn mẫu (pattern)**, **nhãn có `when`**, `case null` và `default`.
2. Giải thích **dominance**: vì sao trình biên dịch từ chối một nhãn mà mọi giá trị phù hợp đã bị nhãn trước đó bao phủ.
3. Giải thích **exhaustiveness**: khi nào một `switch` cần bao phủ mọi giá trị và cách chứng minh điều đó bằng mẫu nguyên thủy hay hằng số.
4. Áp dụng quy tắc tương thích kiểu hằng `case` với `long`, `float`, `double`, `boolean` và các kiểu boxed.
5. Viết, chạy và sửa các ví dụ trên **JDK 24**, đồng thời nhận biết những thay đổi khi kiểm thử hoặc nâng cấp lên JDK mới hơn.

> **Thông tin phiên bản, tháng 11/2026:** Chủ đề này thuộc **JEP 488 — Primitive Types in Patterns, instanceof, and switch (Second Preview)** của Java 24. Đây **chưa phải tính năng chuẩn**: Java 25 tiếp tục với JEP 507 (third preview), Java 26 với JEP 530 (fourth preview), và **Java 27 với JEP 532 (fifth preview)**. Bản Java 26 mở rộng cách định nghĩa *unconditional exactness* và siết thêm phép kiểm dominance; Java 27 tiếp tục preview mà không thay đổi đáng kể so với Java 26. Hãy chọn JDK còn được hỗ trợ cho dự án mới và kiểm thử theo **đúng đặc tả phiên bản**; JDK 24 non-LTS đã qua chu kỳ cập nhật thông thường.

Trong module học tập `JAVA_VERSION_JAVA24`, kiến thức về kiểm tra tính đầy đủ và khả năng đến được mỗi nhánh `switch` là nền tảng áp dụng được khi xử lý giá trị số, record, API trả về primitive và khi phát triển với Stream Gatherers hay Class-File API. Nó độc lập với các cơ chế runtime như virtual threads, AOT và mật mã hậu lượng tử. Những ví dụ **primitive patterns** bên dưới phải bật preview trên JDK 24; đừng suy ra chúng đã dùng được như một tính năng chuẩn chỉ vì pattern matching cho reference types đã được chuẩn hóa từ Java 21.

## 2. Ba câu hỏi phải trả lời khi viết switch

| Kiểm tra | Ý nghĩa | Ví dụ tình huống |
|---|---|---|
| **Nhãn có hợp lệ không?** | `case` có đúng cú pháp, kiểu hằng/mẫu tương thích với selector, không trùng hằng và không vi phạm quy tắc tên biến hay `null`? | `switch (float f)` dùng `case 0f` thay vì `case 0`. |
| **Nhãn có bị dominance không?** | Nếu một nhãn trước đã luôn bắt tất cả giá trị của nhãn sau, nhãn sau trở nên không thể được chọn; trình biên dịch báo lỗi. | `case float f` trước `case 1f`. |
| **Switch có exhaustive không?** | Có một đường xử lý cho mọi giá trị có thể xảy ra theo **kiểu của selector** và quy tắc coverage? | `case true` và `case false` bao phủ kiểu `boolean`. |

**Dominance** chủ yếu so sánh quan hệ giữa nhãn **theo thứ tự**, còn **exhaustiveness** xét **toàn bộ tập nhãn** có bao phủ miền kiểu đầu vào hay không. Một `switch` có thể không có nhãn bị dominance nhưng vẫn **không exhaustive**, chẳng hạn chỉ có `case float f when f > 0f` và không có nhánh còn lại.

## 3. Các dạng nhãn case hợp lệ trong Java 24

Cú pháp khái quát (rút gọn theo JLS preview, không phải một đoạn Java hoàn chỉnh):

```text
case HANG_1, HANG_2 -> ...
case KIEU bien when dieuKien -> ...
case KIEU bien -> ...
case null -> ...                  // selector kiểu tham chiếu
case null, default -> ...         // nhãn gộp đặc biệt cho tham chiếu
default -> ...
```

Ngoài `->`, `switch` còn có dạng nhãn `case ...:` và statement group. Để tránh rơi qua nhánh ngoài ý muốn (*fall-through*), bài này dùng `->` trong các ví dụ chạy được. `switch expression` có thể trả giá trị qua `-> expression` hoặc khối `yield`.

### 3.1. Hằng case phải phù hợp **kiểu selector**

Ở Java 24 preview, `switch` tiếp nhận thêm **`boolean`, `long`, `float`, `double`** và các boxed types tương ứng, bên cạnh `byte`, `short`, `char`, `int`, enum, String và các reference selectors hỗ trợ pattern.

| Kiểu selector | Nhãn hằng hợp lệ minh họa | Nhãn hằng sai ví dụ | Nguyên tắc |
|---|---|---|---|
| `long` | `case 5L` | `case 5` | Hằng nguyên ở nhánh `long` phải mang kiểu `long`. |
| `float` | `case 0f`, `case 2.5f` | `case 0`, `case 2.5` | Hằng phải là `float`; `2.5` mặc định là `double`. |
| `double` | `case 0d`, `case 2.5d` | `case 0`, `case 2.5f` | Hằng phải là `double`. |
| `boolean` | `case true`, `case false` | `case 0`, `case 1` | Java không dùng số nguyên thay cho boolean. |
| `Long`, `Float`, `Double`, `Boolean` | Các hằng primitive tương ứng ở trên | Hằng không tương thích | Có thể có thêm `case null` vì selector là tham chiếu. |

Ví dụ `long` với hằng và mẫu:

```java
static String classifyId(long id) {
    return switch (id) {
        case 0L, 1L -> "Dac biet";
        case long n when n < 0L -> "Khong hop le";
        case long n -> "Thong thuong";
    };
}
```

Ví dụ `float`:

```java
static String classifyScore(float score) {
    return switch (score) {
        case 0f -> "Chua co diem";
        case float s when s > 0f && s <= 10f -> "Trong thang 0..10";
        case float s -> "Ngoai thang hoac gia tri dac biet";
    };
}
```

Cả hai ví dụ đều exhaustive nhờ mẫu không có guard ở cuối. Trong ví dụ `float`, nhánh cuối còn nhận những trường hợp mà điều kiện `when` không thỏa, bao gồm các giá trị đặc biệt có thể xảy ra của floating point.

**Không coi `case` là phép so sánh tùy ý:** hằng phải là *constant expression* hợp lệ (hoặc enum constant), không được dùng biểu thức đọc dữ liệu ở runtime như `case input()`. Các hằng trùng giá trị gây lỗi; với `float`/`double`, so trùng nhãn dựa trên **representation equivalence**. Ví dụ `1.0f` và `0.999999999f` được biểu diễn thành cùng giá trị `float`, nên không thể dùng cả hai làm nhãn riêng.

### 3.2. Nhãn có pattern và guard

Mẫu nguyên thủy có dạng `case int x`, `case float f`, `case double d`... và có thể dùng `when` để giới hạn phạm vi giá trị phù hợp:

```java
static String grade(double mark) {
    return switch (mark) {
        case double d when d >= 9d && d <= 10d -> "Xuat sac";
        case double d when d >= 5d && d < 9d  -> "Dat";
        default -> "Khong dat hoac ngoai mien";
    };
}
```

Trong trường hợp này, `d` chỉ nằm trong phạm vi guard và biểu thức/khối của nhánh được chọn. `when` phải là biểu thức kiểu `boolean` (hoặc `Boolean` hợp lệ) và được gắn **sau một pattern**.

Các cách viết sau **không hợp lệ**:

```java
// Minh hoa LOI CU PHAP / NGU NGHIA, khong dua vao file build.
case 5 when score > 0 -> "Sai";       // 'when' khong gan sau hang
case double -> "Sai";                 // thieu bien pattern (hoac '_')
case float f, double d -> "Sai";      // nhieu pattern khai bao bien
```

Khi muốn gộp nhiều hằng, dùng `case 1L, 2L`. JDK 24 cũng hỗ trợ gộp nhiều pattern **không khai báo biến tên** (ví dụ dùng unnamed pattern `_`), nhưng không cho gộp các pattern mà nhánh phải chọn giữa các biến tên không xác định. Để code dễ đọc và ít phụ thuộc chi tiết preview, hãy viết các nhánh riêng cho từng pattern có biến.

### 3.3. `case null` chỉ dành cho kiểu tham chiếu

Kiểu `boolean`, `long` hay `double` nguyên thủy không có giá trị `null`; `case null` với primitive selector là không hợp lệ.

Với wrapper `Boolean`, `Long`, `Float`, `Double` hoặc các reference types khác, có thể xử lý `null` riêng:

```java
static String describe(Boolean flag) {
    return switch (flag) {
        case null -> "Chua biet";
        case true -> "Bat";
        case false -> "Tat";
    };
}
```

Cú pháp `case null, default` là một dạng gộp đặc biệt và hợp lệ cho selector tham chiếu, nhưng không được ghép `null` tùy tiện với những hằng khác, ví dụ `case null, true`. Mỗi `switch` chỉ có tối đa **một nhãn `null` và một nhãn `default`**. `default` không tự động là cách biểu diễn `null`; nếu muốn xử lý `null` có chủ đích, hãy viết `case null` tường minh.

## 4. Dominance: nhãn đến sau không thể tới được

Nếu **mọi** giá trị mà nhãn sau có thể nhận **đều** đã bị nhãn trước không có guard bao phủ, nhãn sau bị **dominated** và gây lỗi biên dịch. Trình biên dịch dùng quan hệ kiểu và quy tắc exact conversion; nó không cần chạy chương trình hay duyệt mọi giá trị của biến.

### 4.1. Mẫu tổng quát phải đứng sau hằng và mẫu hẹp

**Sai — pattern tổng quát đứng trước hằng:**

```java
static String wrong(float f) {
    return switch (f) {
        case float x -> "Bat ky float nao";
        case 0f -> "Zero"; // Loi: case 0f bi dominated
    };
}
```

**Đúng — hằng trước, pattern tổng quát sau:**

```java
static String correct(float f) {
    return switch (f) {
        case 0f -> "Zero";
        case float x -> "So khac";
    };
}
```

Tương tự, `case Integer i` không được đứng trước `case 42` khi selector là `Integer`, vì mẫu `Integer i` nhận toàn bộ các giá trị `Integer` khác `null`. Với reference selector `Object`, `case Object o` phải đứng **sau** `case String s` và `case Integer i` nếu các nhánh đó tồn tại.

### 4.2. Primitive patterns và chuyển đổi *unconditionally exact*

Một phép chuyển đổi **unconditionally exact** đảm bảo không mất thông tin cho **mọi** giá trị của kiểu nguồn. Ví dụ `byte -> int`, `int -> long`, `float -> double` (giữ đúng giá trị biểu diễn nhị phân của float) là những phép chuyển đổi được xem là unconditionally exact trong quy tắc kiểu của Java 24.

Ví dụ **sai** từ tình huống `switch (float)`:

```java
static String wrongDominance(float value) {
    return switch (value) {
        case int i -> "Gia tri co the bieu dien bang int";
        case byte b -> "Gia tri byte"; // LOI: bi 'case int i' dominated
        default -> "Con lai";
    };
}
```

Bất kỳ giá trị `float` nào khớp `byte b` cũng khớp `int i`, vì mọi `byte` đều chuyển sang `int` mà không mất thông tin. Thêm `when` sau `case byte b` **không sửa được** lỗi này, vì giá trị của nó vẫn là tập con của nhánh trước.

Một ví dụ khác:

```java
static String wrongWide(float value) {
    return switch (value) {
        case double d -> "Bat ky float nao";
        case float f -> "Khong bao gio toi duoc"; // LOI
    };
}
```

Mẫu `double d` bao phủ toàn bộ giá trị `float`, nên không thể có nhánh `float f` phía sau. Từ góc độ exhaustiveness, **một mình `case double d` đã đủ** cho selector `float` ở JDK 24.

**Lưu ý về phiên bản:** Bản preview Java 26 (JEP 530) tinh chỉnh khái niệm unconditional exactness (cả trường hợp có thể chứng minh dựa trên giá trị hằng) và kiểm tra dominance chặt hơn; Java 27 tiếp tục theo đặc tả đó. Những ví dụ minh họa trên dùng quan hệ kiểu rõ ràng, còn với dự án nâng cấp hãy biên dịch lại trên đúng JDK mục tiêu, thay vì kết luận rằng mọi tổ hợp case preview đều nhận cùng một chẩn đoán giữa JDK 24 và 27.

### 4.3. Guarded pattern không tự động dominate mẫu không guard

**Đúng:**

```java
static String classify(long n) {
    return switch (n) {
        case long x when x < 0L -> "Am";
        case long x when x == 0L -> "Khong";
        case long x -> "Duong";
    };
}
```

Hai guard đứng trước không tự động bao phủ tất cả giá trị, nên mẫu `case long x` cuối vẫn tới được và làm cho switch exhaustive.

**Sai — bỏ nhánh không guard xuống dưới guard:**

```java
static String wrongGuard(long n) {
    return switch (n) {
        case long x -> "Moi gia tri";
        case long x when x < 0L -> "Am"; // LOI: bi nhan truoc dominate
    };
}
```

`when true` là guard hằng đúng và được coi như **không guard** khi xét dominance; các guard tổng quát còn lại không được xem là bao phủ toàn bộ chỉ vì người viết cho rằng biểu thức điều kiện luôn đúng. Vì vậy, thứ tự thực hành dễ hiểu nhất là **hằng cụ thể → mẫu có guard → mẫu không guard**, đặt `default` ở cuối nếu còn cần.

## 5. Exhaustiveness: bao phủ tất cả giá trị của selector

### 5.1. Khi nào switch bắt buộc exhaustive?

- **Mọi `switch expression`** phải exhaustive để luôn tạo được kết quả.
- **Enhanced `switch statement`** cũng phải exhaustive. Đây là switch dùng pattern hoặc `case null`, hoặc có selector thuộc loại mới mở rộng như `long`, `float`, `double`, `boolean` (cùng các wrapper mới trong đặc tả preview).
- **Switch statement kiểu cổ điển** chỉ dùng `int`/`char`/enum/String với các hằng tương thích và không dùng pattern hay null có thể không exhaustive vì lý do tương thích ngược. Điều đó không làm nó thành lựa chọn an toàn hơn.

Ví dụ **không exhaustive** trên JDK 24:

```java
static String wrongCoverage(float f) {
    return switch (f) {
        case 0f -> "Khong";
        case float x when x > 0f -> "Duong";
        // LOI: cac gia tri am va mot so gia tri dac biet chua duoc xu ly
    };
}
```

Sửa bằng `default` hoặc mẫu cuối không guard:

```java
static String complete(float f) {
    return switch (f) {
        case 0f -> "Khong";
        case float x when x > 0f -> "Duong";
        case float x -> "Con lai";
    };
}
```

**Một guard riêng lẻ không chứng minh được exhaustiveness.** Ngay cả `case float x when x < 0f` ghép với `case float x when x >= 0f` cũng không chứng minh được mọi giá trị, và cả hai điều kiện trên đều không nhận `NaN`.

### 5.2. Miền hữu hạn: boolean và Boolean

Kiểu `boolean` chỉ có hai giá trị nên chỉ cần hai nhãn hằng:

```java
static String onOff(boolean enabled) {
    return switch (enabled) {
        case true -> "ON";
        case false -> "OFF";
    };
}
```

Không cần `default`; ngược lại, **trong đặc tả Java 24**, thêm `default` khi đã có cả `case true` lẫn `case false` là lỗi biên dịch. Với `Boolean` có thể nhận `null`, viết `case null` như phần 3.3 để chủ động xử lý giá trị này.

### 5.3. Miền rộng: primitive pattern bao phủ toàn bộ

Đối với `long`, không thể thực tế liệt kê mọi hằng; `case long n` không guard bao phủ mọi `long`.

Tương tự, đối với selector `float`, `case float f` hoặc `case double d` không guard bao phủ tất cả do khả năng chuyển đổi không mất thông tin. Nhưng **`case int i` trên `float` không exhaustive**, bởi nhiều `float` có phần thập phân hoặc vượt phạm vi có thể biểu diễn chính xác bằng `int`.

Ví dụ **sai**:

```java
static String wrongFloat(float value) {
    return switch (value) {
        case int i -> "Co the luu chinh xac vao int";
        // LOI: switch expression khong exhaustive
    };
}
```

Ví dụ **đúng**:

```java
static String exactOrOther(float value) {
    return switch (value) {
        case int i -> "Int chinh xac: " + i;
        default -> "Khong chuyen duoc sang int ma giu nguyen gia tri";
    };
}
```

Phép match `case int i` chỉ thành công khi chuyển giá trị selector sang `int` **an toàn/không mất thông tin cho giá trị thực tế**. Đây là lý do không nên xem mọi phép ép kiểu nguyên thủy như một pattern luôn khớp.

### 5.4. Record pattern không mặc nhiên bao phủ mọi thành phần

Giả sử record chứa `int`, một pattern trích thành phần `byte` chỉ nhận các giá trị `int` chuyển chính xác được sang byte:

```java
record Reading(int raw) {}

static String reading(Reading r) {
    return switch (r) {
        case null -> "Khong co ban ghi";
        case Reading(byte b) -> "Gia tri nho: " + b;
        default -> "Gia tri vuot khoang byte";
    };
}
```

`Reading(byte b)` không exhaustive: `Reading(1_000)` không khớp vì 1.000 không thể biểu diễn bằng `byte`. Nhánh `default` xử lý trường hợp còn lại. Cách suy luận tương tự áp dụng cho primitive patterns lồng nhau trong nhiều record, nhưng hãy kiểm tra phiên bản preview vì JLS tiếp tục làm rõ các quy tắc exactness và dominance.

## 6. Tránh kết luận sai về null, default và kiểu bao đóng

| Trường hợp | Kết luận cần nhớ |
|---|---|
| Selector là primitive (`int`, `float`, `boolean`, ...) | Không bao giờ `null`, do đó **không viết `case null`**. |
| Selector là wrapper (`Integer`, `Float`, `Boolean`, ...) | Có thể là `null`; nếu cần phân nhánh rõ ràng, dùng `case null`. |
| Có một type pattern bao phủ mọi giá trị **không null** | Không nên coi đó là hành vi xử lý `null`; dựa vào quy tắc runtime của `switch` và `case null` tường minh. |
| Có `default` | Đây là nhánh dự phòng của switch, **không thay thế** `case null` để xử lý null theo chủ đích. |
| `case null, default` | Dạng nhãn gộp đặc biệt hợp lệ cho reference selector; không có dạng gộp `case null, 0`. |

Với đầu vào nullable từ DB, JSON hoặc API, xử lý `null` rõ ràng đặc biệt cần thiết để tránh suy diễn sai từ phép bao phủ kiểu ở thời điểm biên dịch.

## 7. Chương trình thực hành đầy đủ trên JDK 24

Lưu thành **`PrimitiveSwitchRules.java`**:

```java
public class PrimitiveSwitchRules {

    static String longStatus(long value) {
        return switch (value) {
            case 0L -> "zero";
            case long n when n < 0L -> "negative";
            case long n -> "positive";
        };
    }

    static String floatStatus(float value) {
        return switch (value) {
            case 0f -> "zero";
            case int i -> "exact int: " + i;
            case float f when f > 0f -> "positive float";
            case float f -> "other float";
        };
    }

    static String boolStatus(boolean value) {
        return switch (value) {
            case true -> "enabled";
            case false -> "disabled";
        };
    }

    static String boxedStatus(Boolean value) {
        return switch (value) {
            case null -> "unknown";
            case true -> "yes";
            case false -> "no";
        };
    }

    public static void main(String[] args) {
        System.out.println(longStatus(-7L));
        System.out.println(floatStatus(3.5f));
        System.out.println(floatStatus(12f));
        System.out.println(boolStatus(true));
        System.out.println(boxedStatus(null));
    }
}
```

Khi đọc `floatStatus`, hãy chú ý thứ tự: `0f` trước, đến mẫu `int i` chỉ nhận giá trị chính xác dưới dạng int, tiếp theo guard dương, cuối cùng là `case float f` cho phần còn lại. Mẫu cuối cùng làm switch exhaustive.

Xác nhận `java --version` **và** `javac --version` cùng báo 24, rồi chạy:

```bash
javac --enable-preview --release 24 PrimitiveSwitchRules.java
java --enable-preview PrimitiveSwitchRules
```

Kết quả mong đợi:

```text
negative
positive float
exact int: 12
enabled
unknown
```

Có thể dùng chế độ chạy trực tiếp:

```bash
java --enable-preview --source 24 PrimitiveSwitchRules.java
```

Trong các ví dụ `wrong...` ở phần trước, bình luận `LOI` chỉ dùng để **giải thích lỗi**; không ghép những đoạn sai đó vào file chương trình chạy.

**Lưu ý build:** Trên JDK 24, cả `javac` lẫn `java` dùng preview phải nhận `--enable-preview` với đúng phiên bản. Không dùng `javac` JDK 27 với `--release 24 --enable-preview` để “bật lại” JEP 488 của Java 24; preview chỉ được hỗ trợ cho **chính bản JDK đang biên dịch**.

## 8. Bảng chẩn đoán nhanh

| Thông báo hoặc triệu chứng | Nguyên nhân thường gặp | Cách sửa |
|---|---|---|
| `case label is dominated by a preceding case label` | Mẫu tổng quát hoặc mẫu có quan hệ exact conversion đứng trước mẫu/hằng hẹp hơn. | Sắp theo thứ tự **hằng → guard → mẫu không guard**; kiểm tra quy tắc type-based dominance. |
| `switch expression does not cover all possible input values` | Thiếu nhánh cho một phần miền kiểu; guard không đủ để chứng minh bao phủ. | Thêm mẫu không guard phù hợp hoặc `default`, hay bổ sung đầy đủ tập hằng như boolean. |
| `constant label ... not compatible with switch selector type float` | Dùng `case 0` thay cho `case 0f` hoặc sai kiểu literal. | Chọn hậu tố hằng đúng: `L`, `f`, `d`; boolean dùng `true/false`. |
| `duplicate case label` | Hai hằng bằng nhau hoặc hai hằng float biểu diễn thành cùng giá trị. | Giữ một nhãn; dùng pattern/guard cho phân loại theo khoảng nếu cần. |
| `case null` bị từ chối | Selector primitive hoặc gộp `null` sai quy tắc. | Chỉ dùng với reference selector; xử lý null bằng nhãn riêng hoặc `case null, default`. |
| `when` bị báo sai | Gắn guard vào hằng hoặc viết biểu thức guard không phải boolean. | Dùng `case T t when dieuKienBoolean`. |
| Có đủ `true`, `false` mà thêm `default` gây lỗi | Toàn bộ miền `boolean` đã được bao phủ bằng hai hằng. | Bỏ `default`; với wrapper `Boolean` cần kiểm soát `null` riêng. |
| Cùng mã preview Java 24 biên dịch khác trên Java 26/27 | Unconditional exactness và kiểm dominance đã được làm chặt hơn ở JEP 530. | Biên dịch lại theo **đặc tả bản JDK đích**, rà các nhánh nhập nhằng và bổ sung test giá trị biên. |
| Preview feature disabled | Chưa bật preview hoặc compiler không thuộc phiên bản mong muốn. | JDK 24: `javac --enable-preview --release 24`; chạy: `java --enable-preview`. |

## 9. Kiểm thử giá trị biên và nguyên tắc thiết kế

Đối với `switch` dựa trên primitive patterns, bộ test nên bao gồm:

1. **Biên của các khoảng**: số ở đầu/cuối khoảng guard; `Byte.MIN_VALUE`, `Byte.MAX_VALUE`, giá trị ngay ngoài miền byte khi dùng `case byte b`.
2. **Giá trị số đặc biệt**: `0.0f`, `-0.0f`, `Float.NaN`, `Float.POSITIVE_INFINITY`, `Float.NEGATIVE_INFINITY`; tương tự với `double`.
3. **Miền hữu hạn**: cả `true` lẫn `false`; thêm `null` đối với `Boolean`.
4. **Các pattern lồng nhau**: record chứa số nằm trong và ngoài miền chuyển đổi hẹp.
5. **Kiểm thử build giữa phiên bản**: biên dịch/lint/CI bằng đúng JDK mà dự án hỗ trợ; các JEP preview có thể đổi luật kiểm tra giữa các bản.

Lưu ý thêm: cả `switch` và `instanceof` primitive patterns đều dùng phép chuyển đổi kiểm tra **giữ nguyên giá trị** (*exact testing conversion*), khác với ép kiểu nguyên thủy trực tiếp có thể cắt bớt thông tin. Mặt khác, quy tắc **dominance/exhaustiveness** là chứng minh **tại lúc biên dịch**, thường cần dạng **unconditionally exact**, mạnh hơn việc chỉ một vài giá trị thực tế chuyển đổi thành công. Đây là lý do `case int i` có thể match một số giá trị `float` cụ thể nhưng không đủ để kết luận mọi `float` sẽ match.

Đối với sản phẩm cần tương thích Java 21 LTS hoặc baseline thấp hơn, giữ logic kiểm tra phạm vi bằng `if` và pattern matching reference đã chuẩn hóa, thay vì yêu cầu các primitive patterns preview. Không đưa mã dựa trên preview vào thư viện công khai nếu chưa kiểm soát phiên bản compiler, runtime và chính sách nâng cấp.

## 10. Câu hỏi tự kiểm tra

1. Tại sao `case float f` đứng trước `case 0f` bị lỗi? Đảo thứ tự có làm switch exhaustive không?
2. Với selector kiểu `float`, vì sao `case double d` có thể exhaustive còn `case int i` thì không?
3. Vì sao `case byte b` đứng sau `case int i` trên selector `float` bị dominance? Sự khác nhau giữa chuyển đổi `byte -> int` và `float -> int` là gì?
4. Liệt kê các literal hợp lệ cho `switch (long)`, `switch (float)`, `switch (double)` và `switch (boolean)`.
5. `switch (Boolean)` có thể gặp `null` như thế nào, và vì sao không nên dựa vào `default` để xử lý `null` ngầm?
6. Vì sao Java 26/27 có thể chẩn đoán dominance nghiêm hơn Java 24, dù đều gọi là primitive patterns?

### Checklist hoàn thành

- [ ] Hiểu và phân biệt **legal case label**, **dominance**, **exhaustiveness**.
- [ ] Viết được pattern/guard hợp lệ và sắp thứ tự từ hằng đến mẫu tổng quát.
- [ ] Nhớ hậu tố literal `L`, `f`, `d`; nhận biết quy tắc riêng của `boolean`.
- [ ] Biết miền exact conversion và lý do pattern chỉ khớp một phần giá trị có thể không exhaustive.
- [ ] Xử lý `null` rõ ràng khi selector là wrapper.
- [ ] Biên dịch/chạy được ví dụ trên **JDK 24 với preview**.
- [ ] Biết đến **Java 27 tính năng vẫn là preview**, cần xem lại đặc tả dominance của JEP 530/532 khi nâng cấp.

## Tài liệu tham khảo chính thức

1. [Oracle JDK 24 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/24/language/java-language-changes-release.html): xác nhận JEP 488 là second preview.
2. [Oracle JDK 24 — Primitive Types in Patterns, instanceof, and switch (JLS preview)](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): quy tắc case label, dominance, exhaustiveness và exactness.
3. [Oracle JDK 24 — Pattern Matching with switch](https://docs.oracle.com/en/java/javase/24/language/pattern-matching-switch.html): pattern, `when`, dominance, null.
4. [Oracle JDK 24 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/24/language/switch-expressions-and-statements.html): hằng cho long/float/double/boolean và exhaustive switch.
5. [Oracle JDK 24 — Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/24/language/safe-casting-instanceof-and-switch.html): ví dụ exact conversion và các pattern có thể/không thể exhaustive.
6. [Oracle JDK 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): JEP 507 (Java 25), JEP 530 (Java 26) và JEP 532 (Java 27).
7. [Oracle JDK 27 — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html): trạng thái fifth preview hiện hành.
8. [JLS Java SE 27 — Fifth Preview](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html): thay đổi và phạm vi đặc tả preview mới nhất.
