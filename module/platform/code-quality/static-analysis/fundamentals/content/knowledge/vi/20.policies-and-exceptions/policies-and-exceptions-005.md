# Ẩn cảnh báo (suppression) tại vị trí với phạm vi nhỏ và đúng luật

## 1. Một cảnh báo biến mất chưa chứng minh lỗi đã biến mất

Giả sử một nhóm Java đang xử lý cảnh báo `unchecked cast` trong mã tương tác với thư viện cũ. Một người thêm annotation:

```java
// Ví dụ minh họa lựa chọn quá rộng — KHÔNG khuyến khích.
@SuppressWarnings({"unchecked", "rawtypes"})
final class WholeLegacyModule {
    // Nhiều phương thức hoàn toàn không liên quan.
}
```

Sau khi biên dịch, số warning có thể giảm. Nhưng **rủi ro của từng phép ép kiểu không thay đổi**. Annotation đặt ở cấp class có thể che cả những phép ép kiểu nguy hiểm được thêm trong tương lai. Nếu người viết dùng một khóa không được công cụ hỗ trợ, annotation thậm chí **không có tác dụng với analyzer mà họ tưởng đã cấu hình**.

Trong quy trình phân tích tĩnh, cần tách hai mệnh đề:

1. **“Công cụ không hiển thị cảnh báo X ở lần quét này.”** Đây là kết quả báo cáo, phụ thuộc rule, filter, suppression và scope.
2. **“Thuộc tính chương trình liên quan X được thỏa.”** Đây là kết luận kỹ thuật, cần bằng chứng về mã, đường đi, kiểu, thư viện và điều kiện thực thi.

Hai mệnh đề **không tương đương**. Hành động suppression chỉ tác động tới cách **công cụ báo hoặc xử lý một finding**, không tự thay đổi ngữ nghĩa Java/JVM, dữ liệu đầu vào, kiểu runtime hay hành vi của thư viện.

Đây là bài **“Ẩn cảnh báo (suppression) tại vị trí với phạm vi nhỏ và đúng luật”**, thuộc chương **Chính sách và ngoại lệ** của học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Học phần đào sâu nguyên lý phân tích tĩnh mã nguồn và bytecode Java, CFG, luồng dữ liệu, diễn giải trừu tượng, phát hiện lỗi và nguy cơ bảo mật, cách đọc cảnh báo/false positive và tích hợp analyzer vào IDE, build, CI. Bài này tập trung vào **quản trị một ngoại lệ có bằng chứng**, không biến suppression thành cách dọn sạch dashboard.

**Mục tiêu học tập:**

1. Phân biệt sửa lỗi, xác minh false positive, suppression, rule exclusion, baseline, thay đổi severity và chấp nhận rủi ro.
2. Chọn **cú pháp suppression đúng với đúng công cụ, phiên bản và rule identifier**.
3. Áp dụng **phạm vi nhỏ nhất** vẫn chặn được finding cụ thể, không làm mất các cảnh báo khác.
4. Viết lý do suppression có dữ kiện kỹ thuật, người chịu trách nhiệm và điều kiện xem xét lại.
5. Xác minh kết quả với ca cảnh báo dương/âm và báo cáo analyzer trước–sau, không chỉ đếm tổng warning.
6. Xử lý riêng vấn đề bảo mật, hiệu năng, tài nguyên và những cảnh báo mức độ nghiêm trọng cao.
7. Giữ quy trình IDE/build/CI tái lập và không che mất kết quả khi dependency hoặc mô hình công cụ thay đổi.

## 2. Chính xác suppression là gì?

**Suppression** là cách thông báo cho một công cụ phân tích hoặc compiler **không báo hoặc không tính một diagnostic nhất định** trong phạm vi xác định. Tùy công cụ, cơ chế này có thể nằm trong:

- Annotation trên declaration Java.
- Chỉ thị comment nằm sát một dòng hoặc vùng mã.
- File cấu hình quy tắc hoặc bộ lọc finding.
- Cơ sở dữ liệu/baseline/đánh dấu issue trên máy chủ phân tích.
- Bộ lọc sinh báo cáo ở pipeline CI.

Việc đó **không**:

- Chèn `if` để kiểm tra `null`.
- Chuyển ghép chuỗi SQL thành `PreparedStatement`.
- Đóng tài nguyên bị rò rỉ.
- Biến `value++` thành phép tăng nguyên tử.
- Chứng minh một đường CFG không thể xảy ra.
- Thay đổi contract thật của một thư viện.

Vì vậy, suppression phải là một **quyết định có lý do, giới hạn và có thể đảo ngược**. Không nên dùng nó làm giải pháp mặc định cho mọi cảnh báo khó hiểu.

### Đơn vị được suppression

Một finding có nhiều thuộc tính:

```text
Finding = {
    analyzer,
    analyzer_version,
    rule_id,
    file_or_symbol,
    reported_location,
    evidence_path,
    severity,
    analysis_configuration
}
```

Không phải tool nào cũng dùng đầy đủ các thuộc tính trong cơ chế suppression. Một annotation ở cấp class có thể tác động tất cả finding của rule dưới class, còn server-side issue resolution có thể gắn với **fingerprint của một finding**. Cần biết **phạm vi thực của cú pháp cụ thể** trước khi chọn.

## 3. Sáu hành động thường bị nhầm là một

| Hành động | Mục đích | Mức ảnh hưởng | Có sửa hành vi lỗi? |
| --- | --- | --- | --- |
| **Sửa code/contract** | Loại nguyên nhân gây lỗi | Đường thực thi cụ thể | **Có thể có**, cần test |
| **Tăng độ chính xác/mô hình analyzer** | Loại cảnh báo thừa do phân tích | Rule/summary/analysis config | Không đổi runtime |
| **Suppression tại vị trí** | Ẩn một loại cảnh báo ở vùng mã nhỏ | Local/line/method tùy công cụ | **Không** |
| **Disable/exclude rule** | Không chạy hoặc bỏ báo cáo một rule/nhóm file | Project/module/toàn bộ profile | **Không** |
| **Baseline/mark existing** | Quản lý vấn đề cũ, tập trung issue mới | Một tập finding đã ghi nhận | **Không** |
| **Risk acceptance/exception** | Ghi nhận quyết định chịu rủi ro trong thời hạn | Quy trình phê duyệt | **Không** |

Một **risk acceptance record** là quyết định quản trị; nó có thể đi cùng một suppression được chấp nhận, nhưng không tự động trao quyền vô hiệu hóa quy tắc trong code. Một finding bị chấp nhận rủi ro vẫn là vấn đề tồn tại, cho tới khi có bằng chứng sửa được nguyên nhân.

### Ví dụ dễ phân biệt

Một nullness checker báo `obj.name().length()` có thể ném NPE.

- **Fix:** thêm xử lý null hợp lý theo contract hoặc sửa `name()` để thực sự luôn trả non-null.
- **False positive có chứng minh:** chỉ ra một guard/domination hoặc bất biến dữ liệu mà analyzer mất tại join; cân nhắc bổ sung annotation/model chính xác.
- **Suppression hợp lệ:** nếu không thể làm tool hiểu invariant và đã có bằng chứng đường lỗi bất khả thi, áp suppression **đúng vị trí** cho **đúng rule**.
- **Chấp nhận rủi ro:** nếu lỗi là thật nhưng chưa sửa được, cần owner/mitigation/hạn xem lại theo chính sách; **không gọi đó là false positive**.

## 4. Trình tự xử lý trước khi nghĩ tới suppression

```text
Cảnh báo được phát hiện
          |
          v
Xác định tool, rule ID, vị trí, đường dữ liệu
          |
          v
Tái hiện với cùng mã và cấu hình
          |
          v
Có lỗi thật hoặc nguy cơ hợp lý?
    /                  \
   Có                  Chưa rõ
   |                      |
   v                      v
Ưu tiên sửa          Kiểm tra CFG, caller,
code/contract        thư viện, alias, scope
   |                      |
   |               Cảnh báo thừa được
   |                 chứng minh?
   |                    /       \
   |                   Có       Chưa
   |                    |        |
   |                    v        v
   |              Sửa model   Ghi unknown/
   |              hoặc cân    điều tra thêm
   |              nhắc local
   |              suppression
   |
   v
Test + quét lại + hồ sơ quyết định
```

Quy trình này ngăn một lỗi phổ biến: **suppress khi chưa biết cảnh báo đang chứng minh gì**. Một quy tắc có thể kiểm tra độ an toàn của null dereference, một quy tắc khác kiểm tra hợp đồng giá trị trả về, và một quy tắc khác kiểm tra source-to-sink taint. Cùng một dòng Java có thể gây nhiều finding nhưng cần cách xử lý khác nhau.

## 5. Nguyên tắc “phạm vi nhỏ nhất” cần hiểu chính xác

Giả sử analyzer hỗ trợ các mức suppression:

```text
Dòng / biểu thức hoặc khai báo local
              ⊂
          Phương thức
              ⊂
           Lớp Java
              ⊂
       File / package / module
              ⊂
          Toàn dự án
```

Sơ đồ là **thứ tự bao phủ khái niệm**, không phải mọi tool đều có đầy đủ các mức hoặc cùng ngữ nghĩa annotation.

**Nguyên tắc:** dùng mức nhỏ nhất mà công cụ thực sự hỗ trợ và mức đó **bao phủ chính finding cần xử lý**, không mở rộng vô cớ sang đoạn mã khác.

Ví dụ, nếu warning nằm ở phép cast trong phép gán:

```java
@SuppressWarnings("unchecked")
List<String> values = (List<String>) legacyValue;
```

Trong Java, `@SuppressWarnings` trên khai báo biến local có thể áp dụng cho warning compiler tương ứng ở declaration/initializer. Nhưng:

- Chỉ hợp lý nếu **đã có bằng chứng** vì sao phép cast an toàn theo hợp đồng thực tế.
- Việc dùng key `"unchecked"` chỉ có ý nghĩa với diagnostic checker hỗ trợ key ấy.
- Nếu warning thực sự ở một lời gọi **khác**, annotation ở biến này có thể không xử lý được.
- Nếu analyzer không hỗ trợ suppression trên local variable, phải tìm mức gần nhất đúng theo tài liệu của công cụ, **không tự suy diễn**.

### Chọn scope theo rủi ro tương lai

Một suppression cấp class có thể che finding mới được thêm vào sau sáu tháng. Một suppression cấp local thường chỉ tác động một đoạn nhỏ và dễ review trong diff. Với cùng khả năng xử lý chính xác finding, **scope nhỏ hơn làm giảm xác suất che lỗi mới**.

## 6. `@SuppressWarnings` chuẩn Java: ý nghĩa và giới hạn

Java định nghĩa annotation `java.lang.SuppressWarnings`. Compiler Java và một số công cụ có thể nhận những **tên cảnh báo** nhất định:

```java
@SuppressWarnings("unchecked")
static void callLegacyApi() {
    // Các thao tác gây unchecked warning phù hợp với compiler.
}
```

Khóa `"unchecked"` chủ yếu liên quan các thao tác kiểu generic không được compiler kiểm tra đầy đủ tại runtime. Một ví dụ khác là `"deprecation"` cho lời gọi API deprecated theo quy tắc compiler tương ứng. Những khóa như `"rawtypes"`, `"serial"` hoặc `"removal"` có khả năng được compiler/công cụ hỗ trợ tùy phiên bản; **xem danh sách warning và cú pháp của JDK đang dùng**.

### Những điều không thể suy diễn

1. `@SuppressWarnings` **không biến phép cast unchecked thành an toàn**.
2. Một key do compiler hiểu **không tự tắt tất cả detector của SpotBugs, PMD, Error Prone, Sonar hoặc plugin khác**.
3. Một key do plugin hiểu có thể **không có tác dụng gì** khi plugin không được bật.
4. Việc một annotation xuất hiện trong source không chứng minh analyzer **đọc được** annotation ở giai đoạn nó chạy.
5. Suppression không có ý nghĩa bảo đảm khi compilation/scan chưa chạy hoặc bị bỏ qua.

Đối với `@SuppressWarnings` của Java, retention là `SOURCE`. Công cụ chỉ đọc bytecode sau biên dịch **không thể tự đọc annotation này từ class file đã biên dịch** nếu không có kênh thông tin khác. Một số analyzer có cơ chế suppression riêng ở bytecode hoặc trong cấu hình.

### Phạm vi trên declaration

```java
// Phạm vi rộng: có thể ảnh hưởng nhiều warning bên trong method.
@SuppressWarnings("unchecked")
static void wideMethod() {
    // ...
}

static void narrowMethod() {
    // Phạm vi local: tránh ảnh hưởng các lời gọi không liên quan.
    @SuppressWarnings("unchecked")
    java.util.List<String> one =
        (java.util.List<String>) obtainLegacyList();
}
```

`obtainLegacyList()` ở đây đại diện một API giả định, vì vậy code chỉ minh họa phạm vi annotation, không phải file tự biên dịch. Nếu analyzer đòi annotation ở method thay vì variable, hãy ghi lý do giới hạn công cụ đó và giữ **method thật ngắn, một mục đích**.

## 7. Ví dụ có thể chấp nhận: một ép kiểu generic array trong phạm vi đóng

Java không cho tạo trực tiếp một array của kiểu generic cụ thể như `new List<String>[2]`. Trong một trường hợp tương tác API yêu cầu array, code có thể dùng một phép cast mà compiler không xác minh được đầy đủ:

```java
static int sumBuckets() {
    // Tất cả phần tử được tạo và sử dụng trong đúng phương thức này.
    @SuppressWarnings("unchecked")
    java.util.List<Integer>[] buckets =
        (java.util.List<Integer>[]) new java.util.List<?>[2];

    buckets[0] = new java.util.ArrayList<>();
    buckets[1] = new java.util.ArrayList<>();
    buckets[0].add(3);
    buckets[1].add(4);
    return buckets[0].get(0) + buckets[1].get(0);
}
```

Ở ví dụ:

- Mảng runtime có component type tương ứng `List`, không kiểm tra kiểu generic của phần tử list.
- Phép cast mang tính **unchecked** theo generic type safety, dù chỉ có đúng hai list do code tạo và kiểm soát.
- Đối tượng mảng không được trả ra hoặc chia sẻ với caller; không có code nào gán `List<String>` vào cùng mảng qua một alias `Object[]`.
- Giả định an toàn ở đây dựa trên **phạm vi truy cập hẹp**, không chỉ dựa vào annotation.
- Suppression được đặt ở **một khai báo local** thay vì cả phương thức hoặc lớp.

Nếu không bắt buộc dùng array, giải pháp tốt hơn về kiểu thường là cấu trúc generic an toàn:

```java
static int sumWithoutUncheckedCast() {
    java.util.List<java.util.List<Integer>> buckets =
        new java.util.ArrayList<>();
    buckets.add(new java.util.ArrayList<>());
    buckets.add(new java.util.ArrayList<>());
    buckets.get(0).add(3);
    buckets.get(1).add(4);
    return buckets.get(0).get(0) + buckets.get(1).get(0);
}
```

**Ưu tiên thay thiết kế để không cần suppress** khi có thể. Nếu thư viện yêu cầu generic array và không có cách tránh, code review phải giữ phạm vi/giả định đồng bộ với sự phát triển của chương trình.

## 8. Java lab độc lập: suppression cục bộ không thay đổi hành vi

Tạo `SuppressionPolicyLab.java`, chạy với JDK 11+:

```java
import java.util.ArrayList;
import java.util.List;

public final class SuppressionPolicyLab {
    private SuppressionPolicyLab() {}

    static int sumWithLocalSuppression() {
        // Phạm vi nhỏ: chỉ phép cast tạo generic array.
        @SuppressWarnings("unchecked")
        List<Integer>[] buckets = (List<Integer>[]) new List<?>[2];

        buckets[0] = new ArrayList<>();
        buckets[1] = new ArrayList<>();
        buckets[0].add(3);
        buckets[1].add(4);
        return buckets[0].get(0) + buckets[1].get(0);
    }

    static int sumWithoutSuppression() {
        List<List<Integer>> buckets = new ArrayList<>();
        buckets.add(new ArrayList<>());
        buckets.add(new ArrayList<>());
        buckets.get(0).add(3);
        buckets.get(1).add(4);
        return buckets.get(0).get(0) + buckets.get(1).get(0);
    }

    static List<String> verifiedCopy(List<?> values) {
        List<String> result = new ArrayList<>();
        for (Object value : values) {
            if (!(value instanceof String)) {
                throw new IllegalArgumentException("Not a String");
            }
            result.add((String) value);
        }
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        System.out.println(sumWithLocalSuppression());
        System.out.println(sumWithoutSuppression());
        System.out.println(verifiedCopy(List.of("A", "B")));

        try {
            verifiedCopy(List.of("A", 1));
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid element rejected");
        }
    }
}
```

Biên dịch/chạy:

```bash
javac -Xlint:unchecked SuppressionPolicyLab.java
java SuppressionPolicyLab
```

Đầu ra mong đợi:

```text
7
7
[A, B]
Invalid element rejected
```

Lệnh `javac -Xlint:unchecked` cho compiler kiểm tra nhóm diagnostic này; annotation chỉ yêu cầu suppress warning thích hợp ở khai báo local. **Không có nghĩa tất cả analyzer khác cũng đã chạy.**

### Bài học từ mã mẫu

1. Hai phương thức cộng trả cùng kết quả; một phương thức có unchecked cast được giới hạn rõ, phương thức kia tránh cast.
2. `verifiedCopy` kiểm tra kiểu thật của từng phần tử và tạo một bản sao có kiểu `List<String>`, **không dùng unchecked cast**.
3. Việc suppress một warning không thay đổi kết quả JVM `7` hay điều kiện lỗi của các method.
4. Nếu sau này array ở ví dụ đầu thoát ra khỏi phương thức hoặc có alias bị ghi sai kiểu, lập luận an toàn **cần được xem xét lại**.

Lưu ý: đoạn `verifiedCopy` giả định `values` khác null. Khi `values == null`, vòng lặp sẽ ném NPE; nếu hợp đồng muốn hỗ trợ null, phải bổ sung guard riêng. Tính an toàn kiểu generic không tương đương với nullness.

## 9. Ví dụ phản diện: suppression không thể sửa null dereference

```java
@SuppressWarnings("unchecked")
static int badNullCode(String input) {
    return input.length();
}
```

Khóa `"unchecked"` không liên quan tới `NullPointerException`, vì đây không phải phép ép generic unchecked. Nếu input null thì hành vi runtime vẫn ném NPE. Một công cụ nullness có thể vẫn báo vì suppression không đúng rule; hoặc một plugin có cơ chế khác có thể bỏ qua thông tin annotation ấy.

**Sai lầm kép:**

- Chọn **rule key không phù hợp**, nên không có tác dụng như mong muốn.
- Nếu dùng một directive “suppress all” thay thế để xóa warning, lỗi runtime vẫn còn và thông tin hữu ích bị che.

Sửa theo hợp đồng mới là biện pháp kỹ thuật:

```java
static int lengthOrZero(String input) {
    return input == null ? 0 : input.length();
}
```

Hoặc nếu `null` không được chấp nhận:

```java
static int nonNullLength(String input) {
    java.util.Objects.requireNonNull(input, "input");
    return input.length();
}
```

Hai phiên bản có **hợp đồng khác nhau**: một chấp nhận null và trả 0, một từ chối null sớm. Không thêm guard máy móc nếu yêu cầu nghiệp vụ chưa xác định.

## 10. Mỗi analyzer có cơ chế suppression khác nhau

| Công cụ/nhóm | Cơ chế có thể gặp | Cần xác minh trước khi dùng |
| --- | --- | --- |
| **javac** | `@SuppressWarnings("unchecked")` và các key compiler hỗ trợ | JDK, phạm vi declaration, diagnostic thực |
| **Error Prone** | Một số checker hỗ trợ `@SuppressWarnings("CheckerName")` hoặc cơ chế riêng | Tên checker đúng, có được phép suppress không, phiên bản |
| **NullAway/Checker Framework** | Annotation hoặc suppression theo quy tắc của checker | Nullness contract và cú pháp/khả năng hỗ trợ cụ thể |
| **SpotBugs** | Có thể dùng `@SuppressFBWarnings` qua dependency annotation tương ứng, hoặc file bộ lọc | Bug pattern ID, classfile metadata, plugin |
| **PMD** | Cơ chế suppression theo rule, annotation hoặc comment `NOPMD` khi được hỗ trợ | Rule ID chính xác, phạm vi comment, cấu hình PMD |
| **Sonar analyzers** | Issue management, cấu hình quality profile và các suppression convention được hỗ trợ | Analyzer language/version, rule key và quyền/phạm vi |
| **IDE inspections** | Có thể hỗ trợ `//noinspection ...` hoặc suppression riêng | Không giả định có hiệu lực tại CI/CLI |

**Không dùng bảng này như một bảo đảm cú pháp cho mọi version.** Hãy tra cứu rule documentation **của công cụ đã cài trong dự án** và xác minh bằng một lần quét trước–sau với đúng cảnh báo cần suppress.

### Annotation trong một tool không nhất thiết dùng được trong tool khác

Một lời gọi:

```java
@SuppressWarnings("unchecked")
void local() {
    // ...
}
```

không thể được dùng làm bằng chứng rằng mọi finding `NP_...` của SpotBugs hoặc `java:S...` của Sonar đều bị tắt. Ngược lại, một annotation SpotBugs chuyên dụng có thể không ảnh hưởng javac. **Giữ chính xác danh tính analyzer** trong quyết định suppression.

## 11. Ví dụ cú pháp SpotBugs và giới hạn cần ghi

Trong dự án dùng SpotBugs, một cơ chế có thể là annotation `edu.umd.cs.findbugs.annotations.SuppressFBWarnings` từ dependency annotation tương ứng:

```java
// Ví dụ minh họa: cần dependency và detector ID chính xác
// với phiên bản SpotBugs đang dùng.
import edu.umd.cs.findbugs.annotations.SuppressFBWarnings;

final class LegacyAdapter {
    @SuppressFBWarnings(
        value = "NP_NULL_ON_SOME_PATH",
        justification = "Đã chứng minh guard ở caller; xem test liên quan"
    )
    String translate(String value) {
        // Thân phương thức ở đây chỉ minh họa nơi đặt annotation.
        return value;
    }
}
```

Đừng sao chép detector ID trên như lựa chọn mặc định cho mọi cảnh báo nullness. **Phải đọc bug pattern ID từ kết quả quét của phiên bản thực tế**, xem annotation có áp dụng đúng declaration và compiler có dependency cần thiết không. Nếu finding là lỗi thật, việc có `justification` không làm nó thành false positive.

Khi suppression ở mức method buộc phải bao phủ nhiều dòng, nên cân nhắc tách một đoạn nhỏ ra helper có **tên diễn đạt lý do ngoại lệ**, nhưng chỉ tách nếu việc đổi cấu trúc **không che lỗi bằng cách làm thay đổi dataflow/call graph**.

### Chỉ đặt annotation ở nơi công cụ thực sự đọc được

SpotBugs thường phân tích bytecode. Cơ chế suppression bằng annotation riêng của nó có metadata/cách diễn giải phù hợp qua quá trình biên dịch. Việc dùng `@SuppressWarnings` chuẩn Java ở SOURCE retention không đảm bảo bytecode analyzer nhìn thấy. Cần xác minh **tài liệu tool và artifact .class được quét**.

## 12. Comment suppression: tiện nhưng dễ làm mất nhiều cảnh báo

Một số công cụ hỗ trợ comment trên cùng dòng hoặc ngay trước dòng cần suppress, ví dụ:

```java
// Minh họa một style riêng của PMD nếu phiên bản cấu hình hỗ trợ:
legacyApi(); // NOPMD - Lý do và tham chiếu bằng chứng ở đây
```

Ví dụ không phải lời khuyên tự động dùng `NOPMD`: tùy version/configuration, nó có thể suppress **mọi vi phạm PMD ở dòng đó**, không phải chỉ một rule. Nếu dòng có thêm lỗi bảo mật hoặc chất lượng mã khác, chúng có nguy cơ cùng bị che.

Một số IDE cho phép:

```java
//noinspection InspectionId
legacyApi();
```

`InspectionId` ở đây là **placeholder**, không phải tên inspection thực; comment trên có thể chỉ được IDE hỗ trợ. Không giả định plugin CI cũng hiểu chỉ thị này.

### Nên làm gì nếu công cụ chỉ hỗ trợ comment broad?

1. Kiểm tra có **cú pháp rule-specific** hoặc suppression annotation chính xác hơn không.
2. Nếu không, giảm số thao tác trên dòng, để dòng chỉ chứa **một operation** có warning được kiểm chứng.
3. Đặt **comment lý do có thông tin**; nếu cú pháp directive không cho lý do, đặt comment kế cận.
4. Bổ sung test và kiểm tra báo cáo trước–sau để không che finding khác.
5. Lưu việc sử dụng cơ chế broad như một ngoại lệ cần review định kỳ.

## 13. Tại sao `// NOSONAR` và “suppress all” cần đặc biệt thận trọng?

Một số analyzer/nền tảng có directive kiểu **bỏ qua các issue trên một dòng**. Với Sonar Java, `//NOSONAR` là ví dụ thường được nhắc đến. Nó có thể ảnh hưởng **nhiều issue cùng dòng** thay vì chỉ một rule được xác minh. Hành vi/giới hạn chính xác cần kiểm tra theo analyzer/version.

Những vấn đề dễ xảy ra:

- Một warning nhỏ được suppress, đồng thời vô tình ẩn finding nghiêm trọng hơn.
- Người review chỉ thấy comment mà không có căn cứ vì sao từng loại issue được chấp nhận.
- Quy tắc mới sau upgrade có thể bị ẩn từ khi xuất hiện.
- Số lượng “new issues” giảm nhưng **độ bao phủ kiểm tra không tăng**.

Chính sách nên ưu tiên **cơ chế suppression định danh rule cụ thể**, review được và có bằng chứng. Nếu buộc phải dùng directive broad theo hạn chế công cụ, cần ghi rõ phạm vi thực tế và kiểm tra không che các finding khác; một số tổ chức có thể cấm hẳn kiểu này.

**Không được** dùng suppression broad để “làm xanh” quality gate cho một lỗi bảo mật chưa được đánh giá.

## 14. Phân biệt warning key, rule ID, tag và severity

Các công cụ có thể đặt tên thông tin khác nhau:

| Trường | Thường dùng để làm gì? | Có thay thế rule ID không? |
| --- | --- | --- |
| **Rule ID / bug pattern ID** | Định danh quy tắc/detector | Thường là đối tượng cần nhắm khi suppress |
| **Warning category/tag** | Nhóm quy tắc (style, security, correctness...) | Không nhất thiết; quá rộng |
| **Severity/priority** | Sắp xếp xử lý và ngưỡng gate | Không xác định ngữ nghĩa một rule |
| **File path/location** | Nơi finding được báo | Có thể dịch chuyển khi refactor |
| **Issue fingerprint** | Theo dõi một finding qua các lần scan | Phụ thuộc cơ chế nhận diện và thay đổi mã |
| **Message text** | Diễn giải cảnh báo | Có thể đổi sau nâng cấp/localization |

Nếu tool yêu cầu tên checker `X` mà người viết điền **nhãn category** `security`, suppression có thể không hoạt động, hoặc vô tình tác động rộng hơn dự tính trong một bộ lọc cấu hình khác.

### Quy trình lấy ID đúng

1. Mở **finding cụ thể** trong report.
2. Ghi **tool + analyzer plugin + version**.
3. Lấy **rule key** từ metadata hoặc trang chi tiết rule, không tự suy từ tên mô tả.
4. Xác minh key hợp lệ cho **cơ chế suppression định dùng** (một số công cụ dùng tên khác cho annotation).
5. Thực hiện **quét lại đúng finding** để xác nhận nó bị ẩn, trong khi finding khác cùng vùng mã vẫn được báo.

Nếu công cụ thay đổi rule IDs khi nâng cấp, cần kiểm tra lại suppression và chuyển đổi có chủ đích.

## 15. Chứng minh false positive trước khi suppress

Ví dụ:

```java
static int guardedLength(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

Theo ngữ nghĩa Java thông thường, nếu luồng đi tới `input.length()` trong đoạn mã này thì `input != null`, và `input` là tham số local không được gán lại giữa guard và dereference. Nếu một analyzer báo NPE ở đó, có thể nó thiếu precision hoặc dùng model sai.

Đường đi cần:

```text
PC_error =
    input == null       // Điều kiện để NPE
    ∧ input != null     // Điều kiện đi tới dereference
```

Ràng buộc mâu thuẫn; **trong mô hình được xét**, đường null dereference không khả thi. Tuy nhiên, không nên dùng ví dụ đơn giản này làm lý do suppress tất cả warning có vẻ tương tự.

Với heap và concurrency:

```java
if (holder.value != null) {
    use(holder.value);
}
```

Nếu object `holder` được nhiều thread dùng chung mà không có đồng bộ, một thread khác có thể sửa `holder.value` giữa hai lần đọc. Hoặc `use` làm điều gì khác với giả định. Vì vậy lập luận bất biến cần xét **đọc trường, alias và Java Memory Model**, không chỉ “trước đó có if”.

### Bằng chứng tối thiểu cho false positive

- Có rule và một trace/path tái hiện.
- Có giải thích **nguyên nhân xấp xỉ** của analyzer.
- Có bất biến/guard/hợp đồng loại trừ đường lỗi.
- Có MRE hoặc test xác minh những trường hợp liên quan.
- Có xác nhận scope/classpath không bỏ sót một implementation nguy hiểm.
- Có người review và thời điểm cần xem lại nếu mô hình thay đổi.

Nếu thiếu chứng cứ, dùng trạng thái **needs investigation**, không gắn nhãn false positive để đóng finding.

## 16. Không suppress một cảnh báo đúng chỉ vì chưa tái hiện được

Ví dụ:

```java
static String read(java.util.Map<String, String> values, String key) {
    return values.get(key).toUpperCase();
}
```

`Map.get` có thể trả `null` khi không có mapping (và tùy implementation/trạng thái còn có thể có các trường hợp khác). Một test chỉ dùng `key` có tồn tại sẽ pass; nó không loại trừ NPE với key không tồn tại.

Đây là **nguy cơ thực theo contract `Map.get`**, trừ khi caller hay bất biến của map đảm bảo key phù hợp trong mọi đường cần xét. Nếu chưa chứng minh được điều đó, đừng suppress.

Một cách sửa:

```java
static String readOrDefault(
        java.util.Map<String, String> values, String key) {
    String value = values.get(key);
    return value == null ? "" : value.toUpperCase(
        java.util.Locale.ROOT);
}
```

Nếu hợp đồng muốn từ chối key thiếu, ném ngoại lệ có thông báo hoặc dùng kiểu kết quả thể hiện thiếu dữ liệu là phương án khác. **Chọn theo yêu cầu nghiệp vụ**; mục tiêu không chỉ là tắt warning.

## 17. Cảnh báo về bảo mật cần tiêu chuẩn ngoại lệ nghiêm ngặt

Một rule chỉ ra dữ liệu HTTP không tin cậy được ghép trực tiếp vào SQL:

```java
// Ví dụ có nguy cơ: không sử dụng trong ứng dụng thật.
String name = request.getParameter("name");
String sql = "SELECT id FROM users WHERE name = '" + name + "'";
statement.executeQuery(sql);
```

Không nên suppress vì:

- “Request đã đăng nhập” — authentication không làm dữ liệu do client gửi tự an toàn cho SQL.
- “Đã trim/regex đơn giản” — validation phải đúng hợp đồng; không thay cơ chế query parameterization.
- “Chưa thấy tấn công production” — thiếu sự cố quan sát được không chứng minh nguy cơ không tồn tại.
- “Deadline gấp” — việc hoãn sửa cần phê duyệt rủi ro, không đổi nhãn thành false positive.

Cách phòng vệ cho **giá trị dữ liệu SQL** là dùng `PreparedStatement` và bind parameters theo API tương ứng:

```java
static void findUser(java.sql.Connection connection, String name)
        throws java.sql.SQLException {
    try (java.sql.PreparedStatement statement =
             connection.prepareStatement(
                 "SELECT id FROM users WHERE name = ?")) {
        statement.setString(1, name);
        try (java.sql.ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                System.out.println(result.getLong(1));
            }
        }
    }
}
```

PreparedStatement không tự chứng minh authorization, schema hoặc logic truy cập dữ liệu đã đúng. Nhưng nó giải quyết một cơ chế quan trọng: **tách cấu trúc truy vấn và giá trị đầu vào**.

### Nếu có yêu cầu chấp nhận rủi ro bảo mật

Chính sách có thể yêu cầu owner bảo mật, người phê duyệt độc lập, phân tích ảnh hưởng, mitigation, hạn xử lý, hạn xem lại và theo dõi ticket. **Không nên nhúng thông tin mật vào suppression comment**; liên kết đến hồ sơ có quyền truy cập phù hợp.

Không gọi một **true positive** đã được chấp nhận rủi ro là “false positive”. Nhãn phân loại và quyết định quản trị là hai trục khác nhau.

## 18. Quy tắc cho suppression “đúng luật” trong dự án

“Đúng luật” ở đây có ít nhất **hai lớp**:

1. **Đúng cú pháp và semantics của tool:** key hợp lệ, annotation/comment được analyzer hỗ trợ, vị trí đặt đúng, scope đúng.
2. **Đúng chính sách kỹ thuật của team/tổ chức:** có bằng chứng, reviewer, owner, hồ sơ lý do, thời hạn và giới hạn quyền phê duyệt.

Đừng nhầm “compiler cho qua” với “ngoại lệ được phê duyệt”.

### Bộ nguyên tắc đề xuất

| Mã nguyên tắc | Nội dung | Bằng chứng |
| --- | --- | --- |
| P01 | Mặc định sửa lỗi thật thay vì suppress | Diff và regression test |
| P02 | Suppress một rule đã xác định | Tool version + rule ID |
| P03 | Scope nhỏ nhất công cụ hỗ trợ | Dòng/biến/khai báo cụ thể |
| P04 | Có giải thích cụ thể tại sao cảnh báo không hành động được | Guard, contract, MRE, test |
| P05 | Không bỏ qua finding khác trong cùng phạm vi | So sánh report trước–sau |
| P06 | Có owner/reviewer rõ | Code review hoặc issue record |
| P07 | Ngoại lệ rủi ro cao cần quy trình phê duyệt riêng | Risk record, mitigation, due date |
| P08 | Có điều kiện xem lại hoặc hủy suppression | Trigger/expiry/test |
| P09 | Không chứa bí mật/PII trong comment | Sanitized rationale |
| P10 | Pipeline vẫn chạy đầy đủ rule khác | Scan completion và scope |

Đây là **mẫu chính sách giáo dục**, không phải tuyên bố mọi tổ chức đã áp dụng các mã P01–P10. Khi triển khai, điều chỉnh với quy định nội bộ/chuẩn pháp lý áp dụng và khả năng thực tế của tool.

## 19. Lý do suppression nên viết thế nào?

So sánh:

```java
// Lý do quá yếu:
// False positive, ignore it.

// Lý do mạnh hơn, ở đúng vị trí:
// Rule <RULE_ID>: kiểu phần tử được kiểm tra tại Adapter.load;
// danh sách được tạo mới, không chia sẻ mutable alias; xem test
// AdapterContractTest và review ticket CODE-123.
```

`<RULE_ID>` và `CODE-123` là **placeholder minh họa**, không phải rule ID/ticket có thật. Trong dự án, thay bằng dữ liệu đã xác minh hoặc không tạo ID giả.

Một phần giải thích tốt trả lời:

1. **Cảnh báo nào?** Analyzer và rule ID.
2. **Tại sao kết luận thừa hoặc tại sao buộc phải dùng pattern bị báo?** Bất biến, contract hoặc hạn chế interoperability.
3. **Điều gì có thể làm lý do không còn đúng?** Dependency upgrade, thay đổi caller, mở quyền ghi heap, code generation…
4. **Kiểm tra nào bảo vệ giả định?** Test tên cụ thể, static check khác, assertion hoặc code review.
5. **Ai chịu trách nhiệm và khi nào xem lại?** Owner, issue/expiry nếu chính sách yêu cầu.

### Tránh lý do rỗng

Những comment như `"tool bug"`, `"legacy"`, `"works on my machine"`, `"temporary"` hoặc `"no time"` **không đủ** để loại một cảnh báo. Chúng không mô tả thuộc tính đã được xác minh.

## 20. Khi nào nên sửa mô hình thay vì suppress từng nơi?

Giả sử một thư viện có API:

```java
static String requireNonNullName(String input) {
    if (input == null) {
        throw new IllegalArgumentException("missing name");
    }
    return input;
}
```

Nếu checker không nhận ra hậu điều kiện “trên mọi đường hoàn thành bình thường, return non-null”, nó có thể phát warning ở nhiều caller. Khi đó có thể:

- Refactor code sao cho analyzer tự chứng minh.
- Thêm annotation/contract đúng **mà checker thực sự hỗ trợ**.
- Cung cấp method summary hoặc model thư viện có bằng chứng.
- Nâng cấp/cấu hình analyzer để hiểu rule đầy đủ.
- Nếu không khả thi, suppress tại **những điểm nhỏ đã được đánh giá**, thay vì tắt rule trên toàn module.

**Cẩn trọng:** một contract sai có thể gây false negative hàng loạt. Trước khi tuyên bố `@NonNull` cho thư viện, phải xác minh **mọi đường hoàn thành bình thường** trả non-null theo điều kiện hợp đồng. Nếu kết quả phụ thuộc input, summary quan hệ đôi khi chính xác hơn nhãn non-null chung.

### Giảm suppression bằng cải thiện precision

Phân tích luồng dữ liệu liên thủ tục, path sensitivity, context sensitivity hoặc alias/heap summaries có thể loại những cảnh báo do gộp trạng thái quá thô. Nhưng không phải tool nào cũng có các lựa chọn ấy, và tăng precision có thể tăng chi phí phân tích. Quyết định nên dựa trên **rule thực sự gây vấn đề**, không phải bật bừa “deep analysis” mà không đo kết quả.

## 21. Phạm vi nhỏ không phải lúc nào cũng là một dòng

Ví dụ công cụ báo một resource leak tại điểm thoát phương thức:

```java
static byte[] read(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.InputStream in =
        java.nio.file.Files.newInputStream(path);
    return in.readAllBytes();
}
```

Lỗi không nằm riêng ở một phép gán; nó là quan hệ **open → use → exit without close**. Một suppression trên dòng `return` (nếu tool hỗ trợ) có thể ẩn finding, nhưng code thật vẫn có nguy cơ leak. Hướng sửa là try-with-resources:

```java
static byte[] readSafely(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.InputStream in =
             java.nio.file.Files.newInputStream(path)) {
        return in.readAllBytes();
    }
}
```

Nếu finding thật sự false positive do resource được chuyển ownership tới caller hoặc framework, phạm vi hợp lý có thể là **method** vì invariant trải qua nhiều dòng. Khi ấy:

- Giữ phương thức gọn, một nhiệm vụ.
- Mô tả ownership contract rõ ràng.
- Ghi test đóng/không đóng và exceptional exits.
- Tránh mở rộng annotation lên class/package chỉ để tiện.

**Scope tối thiểu là phạm vi công cụ cần để suppression đúng**, không có quy tắc tuyệt đối rằng mọi suppression phải nằm trên một dòng.

## 22. Suppression, Java exceptions và exception policy là ba khái niệm khác nhau

Từ “ngoại lệ” có thể gây nhầm:

1. **Exception của chương trình Java:** `NullPointerException`, `IOException`, `SQLException`... là sự kiện điều khiển luồng khi chạy.
2. **Ngoại lệ đối với quy tắc chất lượng:** một quyết định được phê duyệt cho phép không tuân một yêu cầu ở phạm vi nhất định.
3. **Suppression:** thao tác để không hiển thị/tính một diagnostic theo cơ chế công cụ.

Ví dụ:

```java
try {
    riskyCall();
} catch (RuntimeException ignored) {
    // Không được dùng catch-all chỉ để làm dashboard im lặng.
}
```

Việc bắt và bỏ qua runtime exception **không phải suppression của static analyzer**. Nó có thể còn làm hành vi hệ thống khó quan sát và khiến một số rule báo “swallowed exception” hoặc empty catch block. Phải xử lý exception theo hợp đồng/tình huống nghiệp vụ, không gọi việc “nuốt lỗi” là hợp lệ hóa cảnh báo tĩnh.

## 23. Quy trình đề xuất để xin ngoại lệ có kiểm soát

Một quy trình kỹ thuật:

```text
Developer tạo hồ sơ finding
              |
              v
Reviewer xác minh rule và đường lỗi
              |
              v
Kết luận:
  - True positive -> fix, hoặc risk acceptance riêng
  - False positive -> model/fix explanation
  - Unknown -> điều tra bổ sung
              |
              v
Nếu suppression được phép:
  rule-specific + smallest scope
  + rationale + owner + review trigger
              |
              v
Review độc lập + chạy test + scan trước/sau
              |
              v
Merge + theo dõi quyết định
              |
              v
Tái đánh giá sau upgrade/refactor/expiry
```

### Trạng thái của một đề xuất

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| `OPEN` | Chưa hiểu hoặc chưa quyết định | Triage và thu evidence |
| `REPRODUCED` | Finding/hành vi đã tái hiện theo cấu hình | Phân loại tiếp |
| `FALSE_POSITIVE_VERIFIED` | Có lập luận/kiểm tra cho thấy cảnh báo thừa | Ưu tiên fix model hoặc local suppression có lý do |
| `TRUE_POSITIVE_PENDING_FIX` | Lỗi thật đã nhận diện | Fix và regression test |
| `RISK_ACCEPTED` | Có phê duyệt ngoại lệ cho rủi ro chưa sửa | Mitigation, due date và owner |
| `SUPPRESSED_APPROVED` | Suppression được duyệt và có phạm vi cụ thể | Theo dõi, review lại |
| `REOPENED` | Điều kiện/contract thay đổi hoặc suppression hết hạn | Tái kiểm tra và sửa |
| `RESOLVED_BY_FIX` | Code đã khắc phục và có evidence | Xóa suppression thừa |

Đây là các tên trạng thái **đề xuất**, không phải tên có sẵn trong mọi nền tảng. Có thể dùng hệ thống issue tracker đang có mà vẫn giữ được ý nghĩa quản trị.

## 24. Baseline cho mã cũ: không đồng nghĩa với suppression cục bộ

Với hệ thống lớn mới đưa static analyzer vào, có thể tồn tại hàng nghìn finding. Một số tổ chức dùng **baseline**:

```text
Existing issues (baseline) -> theo dõi riêng
New issues                -> quality gate có thể chặn
```

Ưu điểm: tập trung ngăn lỗi **mới** trong khi lập kế hoạch xử lý tồn đọng. Nhưng baseline cũng có rủi ro:

- Một issue cũ có thể vẫn nghiêm trọng hoặc có thể bị khai thác.
- File di chuyển, refactor, rule change hoặc fingerprint thay đổi có thể làm issue được phân loại “mới/cũ” khác trước.
- Một issue tương tự xuất hiện cạnh code cũ có thể bị đối xử không đúng nếu baseline quá rộng.
- Dashboard “không có new issues” không đồng nghĩa “không còn issue”.

### Chính sách baseline nên ghi

- Ngày/commit tạo baseline và tool/rule versions.
- Cách xác định issue fingerprint.
- Đối tượng được loại trừ khỏi baseline nếu rủi ro cao.
- Owner xử lý từng nhóm tồn đọng và lịch rà soát.
- Hành động khi code cũ bị sửa, đổi người phụ trách hoặc rule nâng cấp.

**Khi có thể**, xử lý warning có phạm vi nhỏ ngay trong code vẫn tốt hơn biến baseline thành danh sách miễn trừ vô hạn định. Tuy vậy, quyết định nên dựa trên rủi ro và khả năng triage chứ không phải số lượng issue đơn thuần.

## 25. Không dùng suppression để đánh lừa quality gate

Một quality gate có thể dựa vào số new issues, severity, coverage hoặc ruleset. Nếu dùng suppression, người quản lý cần hỏi:

1. Pipeline có thực sự chạy analyzer và **hoàn thành** không?
2. Rule ID có bị tắt toàn cục không?
3. Các source sets, test/generated code, dependencies cần thiết có nằm trong scope không?
4. Báo cáo có phân biệt **số issue mới**, **issue bị suppression**, **issue được chấp nhận rủi ro** và **issue đã sửa** không?
5. Suppression mới có được review khác với code thay đổi thông thường không?
6. Dù gate xanh, có lỗ hổng mức nghiêm trọng cao đang được miễn trừ mà owner chưa xem không?

**Tổng warning giảm** có thể do fix; cũng có thể do thay rule profile, exclusion path, timeout hoặc annotation. Vì vậy nếu một PR thêm suppression, báo cáo nên so sánh **đúng rule và finding cụ thể**, không chỉ trước–sau tổng số.

### Thay đổi severity cũng không phải sửa lỗi

Chuyển một rule từ “blocker” sang “minor” có thể làm quality gate pass nhưng **hành vi chương trình không đổi**. Đây là thay đổi chính sách kiểm soát, thường cần phê duyệt và lý do ở mức phù hợp, không thể xem là kết quả fix code.

## 26. Cách kiểm chứng suppression có tác dụng đúng phạm vi

Hãy thiết kế **bài kiểm tra dương/âm cho cấu hình suppression**:

```text
A. Mã có finding X tại vị trí A, chưa suppress
   -> Analyzer báo X tại A

B. Cùng mã, thêm suppression rule X đúng vị trí A
   -> Analyzer không báo X tại A

C. Tạo finding X tương tự tại vị trí B không được suppress
   -> Analyzer VẪN báo X tại B

D. Đặt một finding Y khác ở cùng scope
   -> Analyzer VẪN báo Y nếu không thuộc suppression

E. Loại bỏ suppression A (trong test fixture)
   -> Analyzer báo lại X tại A
```

**Điểm D đặc biệt quan trọng.** Một suppression broad có thể làm B pass nhưng D fail vì che luôn rule khác.

### Điều cần lưu trong log

| Thông tin | Lý do |
| --- | --- |
| Tool và version | Cú pháp/hành vi suppression có thể đổi |
| Rule ID X và Y | Chứng minh đúng rule được nhắm |
| Vị trí A và B | Chứng minh scope nhỏ |
| Commit và diff | Biết code nào được kiểm tra |
| Analysis classpath/ruleset | Tránh hiện tượng biến mất do thiếu đầu vào |
| Finding count theo rule | Dễ so sánh đúng loại |
| Scan completion status | Không coi bị bỏ qua là pass |

Lý tưởng là lưu một **fixture test của checker** khi xây công cụ/rule nội bộ. Trong dự án thông thường, có thể kiểm tra qua PR diff và build report nếu quy trình không hỗ trợ fixture tự động.

## 27. Một thí nghiệm riêng với `javac`: warning và suppression

Tạo một class nhỏ:

```java
import java.util.List;

public final class UncheckedExample {
    private UncheckedExample() {}

    static List<String> unverified(Object raw) {
        return (List<String>) raw;
    }
}
```

Biên dịch với:

```bash
javac -Xlint:unchecked UncheckedExample.java
```

Compiler Java có thể báo **unchecked cast** cho phép cast từ `Object` sang `List<String>`. Thêm:

```java
static List<String> unverified(Object raw) {
    @SuppressWarnings("unchecked")
    List<String> result = (List<String>) raw;
    return result;
}
```

Khi compiler hỗ trợ key `unchecked`, warning tương ứng có thể biến mất. Nhưng:

```java
List<Integer> numbers = java.util.List.of(1);
List<String> wronglyTyped = UncheckedExample.unverified(numbers);
String item = wronglyTyped.get(0); // Có thể ném ClassCastException.
```

Runtime vẫn không thể kiểm tra đầy đủ generic element type tại phép cast. Ví dụ `unverified` **cố ý không an toàn**, chỉ dùng để chứng minh sự khác biệt giữa **ẩn diagnostic** và **an toàn kiểu**. Không sao chép phương thức này vào production chỉ vì warning đã hết.

### Khi có thể, sửa bằng kiểm tra/copy kiểu

```java
static java.util.List<String> verifiedCopy(Object raw) {
    if (!(raw instanceof java.util.List<?>)) {
        throw new IllegalArgumentException("Not a list");
    }
    java.util.List<?> values = (java.util.List<?>) raw;
    java.util.List<String> result = new java.util.ArrayList<>();
    for (Object value : values) {
        if (!(value instanceof String)) {
            throw new IllegalArgumentException("Not String element");
        }
        result.add((String) value);
    }
    return java.util.List.copyOf(result);
}
```

Hàm này **không cần unchecked cast**, kiểm tra từng phần tử và tạo một bản sao. Nó từ chối `null` element (vì `instanceof String` là false) và cần ràng buộc đầu vào khác null/đúng kiểu. Nếu danh sách đang bị thread khác sửa đồng thời, cần contract đồng bộ/ownership phù hợp; kiểm tra kiểu không tự giải quyết data race.

## 28. Bổ sung ca kiểm thử hồi quy khi có suppression

Nếu suppression được duyệt vì một bất biến chưa được tool hiểu, phải có test **đặt áp lực lên bất biến đó**.

Ví dụ contract: adapter chỉ chấp nhận list chứa `String` và trả bản sao không chứa phần tử sai kiểu.

```java
// Mẫu test JUnit Jupiter: cần dependency và test runner phù hợp.
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class AdapterContractTest {
    @Test
    void validStringsProduceTypedCopy() {
        assertEquals(
            java.util.List.of("a", "b"),
            SuppressionPolicyLab.verifiedCopy(
                java.util.List.of("a", "b"))
        );
    }

    @Test
    void invalidElementIsRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> SuppressionPolicyLab.verifiedCopy(
                java.util.List.of("a", 3))
        );
    }
}
```

Đây là **mẫu test trong cùng package với class lab** để truy cập method package-private; nếu di chuyển qua package, điều chỉnh visibility và code thực tế. Một test pass trên vài input **không tự chứng minh** một unchecked cast khác là an toàn trên mọi input; nó là bằng chứng bổ sung cho phạm vi đang kiểm tra.

Nếu đang suppress **false positive của nullness**, test nên có đường gây nghi ngờ và đường đối chứng; với resource ownership, test đường exception/close; với taint, test cơ chế bind parameter hoặc encoding đúng sink; với concurrency, cần các điều kiện happens-before/alias và test tương ứng.

## 29. CI cần phân biệt suppression mới với suppression đã tồn tại

Một số dự án đặt yêu cầu:

- Không được thêm suppression **không có lý do**.
- Không được thêm suppression rộng cấp class/package mà không có phê duyệt đặc biệt.
- Các rule bảo mật/chất lượng lõi có thể bị **cấm suppression tự do**.
- Mọi suppression mới phải có reviewer và issue/expiry khi áp dụng.
- Suppression không còn cần thiết phải được xóa.

Có thể triển khai bằng review checklist, policy-as-code, hook kiểm tra diff hoặc công cụ quản lý findings; phương pháp cụ thể tùy tổ chức. Đừng khẳng định mọi CI mặc định có bộ kiểm tra comment suppression.

### Ví dụ chính sách dạng mô tả, không phải cấu hình plugin thật

```yaml
# PSEUDOCONFIG: minh họa các trường cần quản lý,
# KHÔNG phải cú pháp cấu hình chính thức của tool nào.
suppression_policy:
  require_rule_id: true
  prefer_smallest_scope: true
  require_justification: true
  require_reviewer: true
  security_requires_separate_approval: true
  require_review_trigger: true
```

Không đưa file minh họa này vào CI rồi giả định nó có hiệu lực; phải **chọn công cụ thực sự thực thi policy**.

## 30. Suppression có vòng đời: tạo, xác minh, tái đánh giá, xóa

Một suppression hợp lệ hôm nay có thể **không còn hợp lệ** khi code thay đổi:

- Caller mới có thể truyền `null` dù caller cũ không bao giờ làm vậy.
- Một thư viện thay đổi hợp đồng, annotations hoặc return values.
- Tham số mutable có thêm alias được sửa bởi thread khác.
- Trường hợp runtime plugin/DI mới làm xuất hiện call target khác.
- Tool version mới có khả năng phân tích tốt hơn, không cần suppression.
- Quy tắc bảo mật phát hiện thêm đường nguy hiểm nhờ mô hình mới.

### Trigger xem lại đề xuất

| Sự kiện | Kiểm tra suppression |
| --- | --- |
| Refactor phương thức đang suppress | Invariant và scope còn đúng không? |
| Nâng cấp JDK/compiler/analyzer | Rule ID/key và semantics có đổi không? |
| Nâng cấp dependency | Contract thư viện/side effect có đổi không? |
| Thêm caller hoặc implementation | Giả định về input/target còn đúng không? |
| Thay đổi ranh giới tin cậy | Source/sink/permission có khác không? |
| Đến hạn review hoặc risk acceptance expiry | Có thể xóa, sửa hoặc gia hạn theo quy trình không? |
| Test bảo vệ invariant thất bại | Mở lại issue và xử lý nguyên nhân |

**Không để suppression vĩnh viễn chỉ vì không ai nhớ ai đã thêm.** Điều kiện review cần được gắn với owner hay issue đã được quản lý, hoặc trigger kiểm tra trong CI khi thực hiện nâng cấp liên quan.

## 31. Một quyết định risk acceptance không thay thế nghĩa vụ bảo vệ người dùng

Nếu finding được xác nhận là **true positive** nhưng không thể sửa ngay, cần phân loại **tác động thực** và người chịu trách nhiệm:

```text
Finding:
Risk classification: confirmed / possible / unknown
Reason cannot fix now:
Exposure / affected component:
Compensating controls:
Owner:
Independent approval (if required):
Deadline:
Review trigger:
Tracking issue:
Technical suppression:
  absent / requested / approved
```

Đây là hồ sơ **quản trị rủi ro**, không phải đoạn code Java. Chính sách của tổ chức có thể yêu cầu những cấp phê duyệt khác nhau theo severity, data sensitivity và external exposure. **Không ngầm cho phép developer tự phê duyệt lỗ hổng nghiêm trọng** chỉ bằng cách viết comment.

Khi tài liệu nêu “đúng luật”, phải lưu ý pháp luật/tiêu chuẩn chuyên ngành nếu tổ chức có nghĩa vụ tuân thủ. Bài học không xác nhận một điều luật cụ thể nào; quy trình thực tế cần đối chiếu chính sách và quy định áp dụng, không tự coi annotation là bằng chứng compliance.

## 32. Tình huống nâng cao: suppression che lỗi khác sau refactor

Giả sử:

```java
@SuppressWarnings("unchecked")
static void processLegacy(Object raw) {
    java.util.List<String> items = (java.util.List<String>) raw;
    System.out.println(items.size());
}
```

Trong review ban đầu, nhóm có thể chỉ chấp nhận một unchecked cast theo hợp đồng legacy. Vài tháng sau, developer thêm:

```java
@SuppressWarnings("unchecked")
static void processLegacy(Object raw, Object other) {
    java.util.List<String> items = (java.util.List<String>) raw;
    java.util.List<Integer> extra = (java.util.List<Integer>) other;
    System.out.println(items.size() + extra.size());
}
```

Annotation cấp method giờ suppress **hai phép cast**, trong khi quyết định ban đầu chỉ xét `items`. Đây là ví dụ điển hình của **scope creep**.

Một cách tốt hơn nếu buộc phải giữ cả hai:

```java
static void processLegacy(Object raw, Object other) {
    @SuppressWarnings("unchecked")
    java.util.List<String> items = (java.util.List<String>) raw;

    // Cast thứ hai chưa được xác minh: để compiler/analyzer báo.
    java.util.List<Integer> extra =
        (java.util.List<Integer>) other;

    System.out.println(items.size() + extra.size());
}
```

Nếu lý do suppression đầu tiên không còn đúng sau refactor, hãy **xóa nó** thay vì đặt lại ở mức rộng hơn. Phạm vi suppression phải được xem như một phần của **API/contract đang bảo trì**, không phải comment bất biến.

## 33. Cảnh báo trùng nhau từ nhiều công cụ

Một đoạn mã có thể bị nhiều tool báo:

```text
javac: unchecked cast
Analyzer A: possible unsafe generic use
Analyzer B: possible ClassCastException
```

Một annotation `@SuppressWarnings("unchecked")` có thể xử lý diagnostic của compiler nhưng **không tự xử lý** hai finding từ analyzer A và B. Cần xem chúng đánh giá:

- Cùng một hành vi hay các rủi ro khác nhau?
- Có cùng điều kiện đường đi không?
- Cần hai suppression khác nhau theo hai rule IDs, hay nên sửa code?
- Nếu suppression ở tool A không ảnh hưởng tool B, quality gate còn thấy finding nào?

**Không thêm nhiều suppression đồng thời chỉ để đạt số warning bằng 0**. Trước hết hãy xác minh root cause và quyết định xử lý duy nhất; nếu thực sự nhiều tool báo trùng một false positive đã chứng minh, ghi liên kết bằng chứng chung, còn directive phải **đúng cú pháp từng tool**.

## 34. Một ma trận quyết định thực tế

| Điều tra cho thấy | Hành động nên ưu tiên | Có nên suppress? |
| --- | --- | --- |
| NPE thực sự có input tái hiện | Sửa null handling theo contract, thêm regression test | Không, trừ ngoại lệ quản trị riêng chưa sửa |
| SQL injection khả thi | Parameterized query và kiểm soát source/sink | Không dùng suppression làm giải pháp |
| Resource leak do thiếu close | Try-with-resources hoặc ownership đúng | Không |
| Unchecked cast có thay thế typed API | Sửa kiểu, copy/validate dữ liệu | Không cần |
| Unchecked cast bắt buộc do interop, invariant chứng minh | Giữ cast trong phạm vi đóng, test, local annotation | Có thể, rule-specific |
| Warning do analyzer mất quan hệ ở CFG | Chứng minh false positive; sửa model/refactor | Có thể nếu không khắc phục model |
| Warning do dependency missing | Sửa classpath/module path, chạy lại scan | Chưa, phải xác minh scope |
| Rule không áp dụng cho loại code đó theo policy | Điều chỉnh cấu hình rule có kiểm soát | Chỉ theo policy, không suppress tùy tiện |
| Lỗi thật chưa sửa do deadline | Risk acceptance có owner, mitigation và hạn xử lý | Chỉ nếu chính sách cho phép và có phê duyệt |
| Không đủ dữ kiện đánh giá | Tiếp tục điều tra | Chưa đủ cơ sở |

Một decision matrix là **hướng dẫn ưu tiên**, không thể thay quyết định chuyên môn cho các hệ thống có yêu cầu tuân thủ riêng.

## 35. Quy trình triage một suppression trong pull request

### Bước 1 — Nhìn đúng diff

Hỏi: annotation/comment mới thêm vào **đúng dòng nào**, có che warning khác hoặc cả class không? Có đặt lại tên method để giấu một đường gọi khỏi analyzer không?

### Bước 2 — Lấy finding gốc

Yêu cầu rule ID, tool/version, message, trace, đường gọi, input và vị trí. Nếu chỉ có một comment “false positive” không có report, chưa thể đánh giá.

### Bước 3 — Xác minh nguyên nhân

Kiểm tra CFG, preconditions, method summaries, type resolution, nullness, alias, concurrency, exceptional exits và những điều kiện môi trường. Nếu cần, tạo **minimal reproducible example (MRE)**.

### Bước 4 — Tìm fix trước

Có thể tránh generic raw type, dùng `Objects.requireNonNull` đúng contract, đóng resource, parameterize SQL, giảm sharing mutable state hoặc sửa annotation contract không?

### Bước 5 — Nếu vẫn cần suppress, kiểm tra luật công cụ

Rule key có đúng không? Syntax được tool hỗ trợ không? Suppression được đặt ở **phạm vi nhỏ nhất** chưa? Có tác dụng ở CI sau build không?

### Bước 6 — So sánh scan trước–sau

Không chỉ xem tổng số warning. Kiểm tra **finding X bị suppress**, **finding Y cùng vùng mã vẫn còn**, **các rule khác vẫn chạy** và **analysis completed**.

### Bước 7 — Ghi trách nhiệm và trigger

Rationale, owner, test, issue/reviewer, hạn xem lại hoặc thay đổi bắt buộc review. Với security risk còn tồn tại, xin phê duyệt riêng.

### Bước 8 — Có đường quay lại

Nếu sau nâng cấp analyzer warning vốn thừa được loại bỏ, xóa annotation/suppression thừa và test lại. **Suppression chỉ nên tồn tại trong thời gian nó còn được biện minh**.

## 36. Checklist dành cho reviewer

| Câu hỏi | Đạt khi |
| --- | --- |
| Analyzer/rule là gì? | Có tool, version, rule ID thật |
| Finding gốc có tái hiện? | Có bằng chứng từ mã và cấu hình tương ứng |
| Lỗi thật hay false positive? | Có điều tra và verdict không tự suy đoán |
| Đã cân nhắc sửa code/model? | Có lý do không chọn fix dễ hơn |
| Scope nhỏ nhất? | Không suppress cả class/module nếu chỉ cần local |
| Syntax đúng tool? | Compiler/analyzer thực sự nhận suppression |
| Có che rule khác không? | Report trước–sau xác minh |
| Có rationale kỹ thuật? | Nêu invariant, đường gọi, contract và giới hạn |
| Có test liên quan? | Test/mô hình bảo vệ giả định hoặc regression |
| Có approval hợp lệ? | Reviewer/owner/risk team tùy mức |
| Có thời điểm/điều kiện xem lại? | Trigger hoặc hạn rõ |
| Có giữ bí mật an toàn? | Không gắn credentials/PII trong comment |
| Scan toàn bộ đã hoàn thành? | Không có timeout/scope omission bị hiểu nhầm |

**Một ô chưa đạt** không nhất thiết buộc từ chối PR trong mọi trường hợp, nhưng cần được giải quyết hoặc ghi rõ thiếu bằng chứng theo mức rủi ro. Không tự chuyển trạng thái “unknown” thành “false positive”.

## 37. Bài tập thực hành

### Bài A — Thu hẹp phạm vi

Cho:

```java
@SuppressWarnings("unchecked")
final class Adapter {
    void first(Object raw) {
        java.util.List<String> values =
            (java.util.List<String>) raw;
    }

    void second(Object raw) {
        java.util.List<Integer> numbers =
            (java.util.List<Integer>) raw;
    }
}
```

Giả sử chỉ cast tại `first` được phê duyệt sau khi xác minh invariant. Hãy:

1. Di chuyển suppression về phạm vi nhỏ nhất mà javac hỗ trợ.
2. Chỉ rõ warning ở `second` phải còn được phát hiện.
3. Viết rationale cụ thể cho `first`.
4. Đề xuất cách thay cast bằng API typed hoặc copy kiểm tra kiểu.

**Đối chiếu:** annotation có thể đặt trên **local variable declaration** trong `first`; không giữ ở cấp class. Nếu không chứng minh được cast an toàn, không nên suppress ngay cả tại dòng local.

### Bài B — Chọn đúng key

Một static analyzer báo possible NPE, nhưng developer thêm `@SuppressWarnings("unchecked")`. Hãy giải thích:

1. Vì sao key này không phù hợp với cảnh báo NPE?
2. Tại sao compiler vẫn có thể compile?
3. Phải xác minh rule ID và cơ chế suppression ở đâu?
4. Nếu NPE thật sự khả thi thì hành động đúng là gì?

### Bài C — Rà soát bảo mật

Một request parameter được ghép vào SQL rồi developer thêm comment “false positive, client đã đăng nhập”. Hãy phân biệt:

- Authentication.
- Dữ liệu không tin cậy.
- SQL sink và bind parameter.
- Authorization.
- Trường hợp nào mới có bằng chứng false positive?

Đề xuất sửa code và test để không dùng suppression như biện pháp che vấn đề.

### Bài D — Cảnh báo resource leak

Một method mở `InputStream` rồi thoát mà không đóng trên đường exceptional exit. Vì sao suppression trên dòng `return` không sửa được leak? Hãy đề xuất try-with-resources và test resource lifecycle trong ca đọc thành công/có `IOException`.

### Bài E — Bài kiểm tra scope A–E

Thiết kế hai finding cùng rule ở hai method khác nhau và một finding rule khác ở cùng class. Áp suppression cho method A; mô tả kết quả mong đợi của analyzer ở ba vị trí. Nếu rule khác biến mất, suy luận gì về phạm vi directive?

### Bài F — Context sensitivity

Một method `identity` được gọi từ caller truyền `null` và caller truyền `"ready"`. Analyzer context-insensitive báo `MAYBE_NULL` cho caller an toàn. Hãy:

1. Vẽ hai call sites và điểm dữ liệu bị join.
2. Chứng minh caller an toàn ở runtime.
3. Đề xuất summary hoặc refactor giúp checker chính xác hơn.
4. Nếu bắt buộc suppress, chọn phạm vi nào và cần giữ những gì trong MRE?

### Bài G — Quản trị risk acceptance

Một finding true positive có severity cao nhưng bị trì hoãn sửa. Hãy tạo hồ sơ gồm: owner, impact, exposure, mitigation, deadline, người phê duyệt và review trigger. Giải thích tại sao ghi `"false positive"` và thêm `// NOSONAR` không tương đương với risk acceptance.

### Bài H — Xóa suppression hết hiệu lực

Một dependency mới đã bổ sung contract khiến analyzer không còn phát warning dù annotation suppression bị xóa. Hãy xây kế hoạch:

1. Đối chiếu tool/versions/classpath và commit.
2. Bỏ suppression tại nhánh thử nghiệm.
3. Chạy lại test và analysis.
4. Chứng minh rule không bị disable/excluded.
5. Xóa comment/issue đã hết hiệu lực theo quy trình.

### Bài I — Biên soạn policy cho team

Từ P01–P10, tạo một checklist cho một dự án Java đang dùng analyzer trong CI. Chỉ định:

- Quy tắc nào cấm suppression mặc định.
- Quy tắc nào có thể được suppress với MRE/test.
- Phạm vi tối đa mà reviewer thường chấp nhận.
- Hệ thống lưu rationale/approval/expiry.
- Cách báo cáo số suppression mới, cũ, đã xóa và đã hết hạn.

Lưu ý: không giả định team đã có hệ thống phê duyệt hoặc rule IDs; ghi rõ phần nào là **đề xuất** cần triển khai.

## 38. Những ngộ nhận thường gặp

1. **“Không có warning tức là không có lỗi.”** Có thể warning đã bị suppress, rule tắt hoặc analysis thiếu.
2. **“Annotation suppression sửa runtime.”** Nó chỉ tác động diagnostic theo công cụ.
3. **“Key `unchecked` dùng để che mọi lỗi Java.”** Đây là một nhóm warning cụ thể.
4. **“Một `@SuppressWarnings` sẽ tắt tất cả analyzers.”** Mỗi công cụ có cơ chế riêng.
5. **“Suppression cấp class tiện nên tốt hơn local.”** Nó có thể che lỗi mới về sau.
6. **“False positive chỉ cần developer ghi comment là được.”** Cần chứng minh đường nguy hiểm bất khả thi hoặc model sai.
7. **“Không tái hiện được bug thì chắc false positive.”** Có thể thiếu input, đường gọi, classpath hoặc điều kiện runtime.
8. **“Risk accepted nghĩa là bug đã fixed.”** Rủi ro vẫn tồn tại.
9. **“Đổi severity thành minor là remediation.”** Đó là thay đổi chính sách.
10. **“`// NOPMD` hay `// NOSONAR` luôn chỉ tắt đúng một rule.”** Phạm vi có thể rộng hơn.
11. **“Cứ có `justification` là annotation hợp lệ.”** Lý do phải có bằng chứng và đúng policy.
12. **“SpotBugs đọc tất cả annotation có trong source.”** Bytecode analyzer có giới hạn metadata.
13. **“Một suppression cũ luôn còn đúng sau dependency upgrade.”** Contract và rule có thể thay đổi.
14. **“Số warning giảm sau PR chứng minh cải thiện chất lượng.”** Cần xem diff/scan scope/rule.
15. **“Chỉ cần suppress ở CI, IDE khác thì không sao.”** Phải hiểu sự khác biệt về kết quả và cấu hình.
16. **“Một test pass đã chứng minh mọi input an toàn.”** Test chỉ cung cấp bằng chứng trên tập ca chạy.
17. **“Mọi lỗi security đều có thể được suppress nếu đang gấp.”** Cần xử lý rủi ro và phê duyệt theo policy; không dùng suppression để thay sửa lỗi.
18. **“Suppress all là cách giảm chi phí lâu dài.”** Có thể làm mất giá trị của analyzer.
19. **“Bỏ qua runtime exception giống ẩn diagnostic.”** Đây là hai cơ chế khác nhau.
20. **“Suppression không cần owner hoặc ngày xem lại.”** Thiếu quản trị tạo nợ chất lượng khó trả.

## 39. Câu hỏi tự kiểm tra cuối bài

1. Vì sao suppression không thay đổi hành vi Java/JVM?
2. Phân biệt suppression, rule exclusion, baseline, severity change và risk acceptance.
3. Nguyên tắc “smallest scope” có nghĩa gì khi tool không hỗ trợ comment trên từng dòng?
4. `@SuppressWarnings("unchecked")` giải quyết diagnostic nào, và có sửa được `ClassCastException` ở runtime không?
5. Vì sao retention của `@SuppressWarnings` là điều quan trọng với analyzer bytecode?
6. Khi dùng SpotBugs, tại sao phải dùng detector ID/thông tin version thật thay vì sao chép một ID ví dụ?
7. Trong những điều kiện nào `// NOPMD` hoặc `// NOSONAR` có thể che finding không liên quan?
8. Phạm vi class khác phạm vi local ra sao khi có developer thêm method mới sau vài tháng?
9. Một lý do suppression đáng tin cần những dữ liệu và bằng chứng nào?
10. Khi nào sửa method summary/contract có lợi hơn suppress hàng loạt caller?
11. Để kết luận false positive, vì sao test pass chưa đủ?
12. Vì sao một guard trên local variable không hoàn toàn tương đương guard trên shared mutable field trong môi trường đa luồng?
13. Nếu một finding SQL injection là true positive, cần sửa gì ở sink và xử lý thế nào khi chưa sửa kịp?
14. Làm sao kiểm tra suppression chỉ ảnh hưởng rule X tại điểm A nhưng không làm mất X ở B và Y tại A?
15. Tại sao suppression có thể làm chất lượng báo cáo trông tăng trong khi coverage giảm?
16. Khi nào phải review lại suppression sau nâng cấp JDK, dependency hoặc analyzer?
17. Một baseline giúp triển khai static analysis trên legacy code thế nào và có rủi ro gì?
18. Mối quan hệ giữa Java runtime exceptions và policy exceptions là gì?
19. Reviewer nên kiểm tra gì trong PR thêm một suppression mới?
20. Kết quả “không có issue mới” cho phép kết luận điều gì, và không cho phép kết luận điều gì?

**Ghi nhớ:** **Suppression là công cụ quản lý diagnostic, không phải kỹ thuật sửa lỗi.** Chỉ xem xét nó sau khi hiểu cảnh báo, xác định đúng rule/công cụ, kiểm tra đường CFG/luồng dữ liệu, contract và những giả định runtime. Khi thật sự cần, dùng **phạm vi nhỏ nhất công cụ hỗ trợ**, lý do có bằng chứng, test/scan đối chứng, owner và điều kiện xem lại. Với lỗi đúng — đặc biệt là bảo mật, tài nguyên và concurrency — ưu tiên sửa nguyên nhân; nếu cần trì hoãn phải có quyết định chấp nhận rủi ro độc lập, không giả làm false positive. Một quy trình suppression đúng luật giữ nguyên giá trị của phân tích tĩnh Java trong **IDE, build và CI**, đồng thời bảo đảm lỗi mới không bị che bởi ngoại lệ cũ.
