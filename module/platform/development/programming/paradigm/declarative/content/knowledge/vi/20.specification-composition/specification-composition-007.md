# Giá trị rỗng, phần tử đơn vị và đặc tả không làm thay đổi kết quả

Trong **Declarative Programming (lập trình khai báo)**, đặc tả mô tả điều kiện mà một đối tượng hoặc kết quả cần thỏa mãn. Thay vì viết từng bước lọc, ta tạo các đặc tả nhỏ rồi kết hợp chúng bằng những phép toán như AND, OR và NOT. Cách làm này tạo ra cấu trúc có thể tái sử dụng, kiểm thử và mở rộng theo yêu cầu.

Khi hợp thành đặc tả, một câu hỏi tưởng như nhỏ lại có ảnh hưởng lớn: điều gì xảy ra khi không có điều kiện nào? Một giá trị rỗng, danh sách bộ lọc rỗng hoặc đặc tả không làm thay đổi kết quả có thể mang nhiều ý nghĩa:

- Không thêm điều kiện, vì người gọi không yêu cầu lọc.
- Không có lựa chọn hợp lệ, vì tập được phép thực sự rỗng.
- Điều kiện luôn đúng, nên mọi đối tượng đều thỏa.
- Điều kiện luôn sai, nên không đối tượng nào thỏa.

Các ý nghĩa này không thể thay thế cho nhau. Muốn hợp thành đặc tả an toàn, cần xác định phép toán, phần tử đơn vị và ý nghĩa của giá trị rỗng ngay từ đầu.

## 1. Đặc tả là điều kiện có thể hợp thành

Có thể xem một đặc tả trên kiểu T là một hàm quyết định một giá trị có thỏa điều kiện hay không:

~~~java
@FunctionalInterface
public interface Rule<T> {
    boolean isSatisfiedBy(T candidate);

    default Rule<T> and(Rule<T> other) {
        Objects.requireNonNull(other);
        return candidate ->
            this.isSatisfiedBy(candidate) && other.isSatisfiedBy(candidate);
    }

    default Rule<T> or(Rule<T> other) {
        Objects.requireNonNull(other);
        return candidate ->
            this.isSatisfiedBy(candidate) || other.isSatisfiedBy(candidate);
    }

    default Rule<T> not() {
        return candidate -> !this.isSatisfiedBy(candidate);
    }
}
~~~

Đoạn interface cần import `java.util.Objects`. Đây là abstraction nhỏ để giải thích logic Boolean; Spring Data JPA có interface Specification riêng và contract bổ sung cho query predicate. Hai toán tử AND và OR trong Rule dùng short-circuit của Java: vế phải chỉ được đánh giá khi cần. Đây là đặc điểm của implementation imperative; khi đặc tả được chuyển thành SQL, không nên dựa vào thứ tự đánh giá từng predicate.

Ví dụ với khách hàng:

~~~java
Rule<Customer> active =
    customer -> customer.isActive();

Rule<Customer> inVietnam =
    customer -> "VN".equals(customer.getCountryCode());

Rule<Customer> hasVerifiedEmail =
    customer -> customer.getEmailVerifiedAt() != null;
~~~

Mỗi đặc tả chỉ mô tả một điều kiện. Ta có thể ghép chúng:

~~~java
Rule<Customer> eligible =
    active.and(inVietnam).and(hasVerifiedEmail);
~~~

Đặc tả eligible đúng khi khách hàng đồng thời thỏa cả ba điều kiện. Người đọc nhìn thấy chính sách cần thỏa mà không cần quan tâm bộ lọc được thực thi bằng vòng lặp, SQL hay một query engine.

### Các phép toán logic

Với hai đặc tả A và B:

| Phép toán | Ý nghĩa | Kết quả đúng khi |
|---|---|---|
| A AND B | Cả hai điều kiện đều phải đúng | A đúng và B đúng |
| A OR B | Ít nhất một điều kiện đúng | A đúng hoặc B đúng |
| NOT A | Phủ định điều kiện | A sai |

Ví dụ:

~~~java
Rule<Customer> activeOrVip =
    active.or(customer -> customer.isVip());

Rule<Customer> notBlocked =
    customer -> !customer.isBlocked();

Rule<Customer> searchable =
    activeOrVip.and(notBlocked);
~~~

Các phép toán tạo ra đặc tả mới. Chúng không cần biết đặc tả con được viết bằng cách nào, miễn là mỗi đặc tả tuân theo cùng hợp đồng.

## 2. Phần tử đơn vị là gì?

Trong một phép toán, **phần tử đơn vị (identity element)** là giá trị khi kết hợp với một phần tử bất kỳ sẽ giữ nguyên phần tử đó. Với logic Boolean, AND và OR có hai phần tử đơn vị khác nhau:

- TRUE là phần tử đơn vị của AND: A AND TRUE = A.
- FALSE là phần tử đơn vị của OR: A OR FALSE = A.

Có thể kiểm tra bằng bảng:

| A | A AND TRUE | A OR FALSE |
|---|---|---|
| TRUE | TRUE | TRUE |
| FALSE | FALSE | FALSE |

Ngược lại, hai giá trị còn lại là phần tử hấp thụ (absorbing element):

- FALSE hấp thụ AND: A AND FALSE = FALSE.
- TRUE hấp thụ OR: A OR TRUE = TRUE.

| A | A AND FALSE | A OR TRUE |
|---|---|---|
| TRUE | FALSE | TRUE |
| FALSE | FALSE | TRUE |

Điểm quan trọng: không có một giá trị Boolean duy nhất vừa là identity của AND vừa là identity của OR. Nếu một thư viện gọi một đối tượng là “no-op specification”, cần hiểu chính xác nó định nghĩa phép hợp thành như thế nào.

### Đặc tả luôn đúng và đặc tả luôn sai

Ta có thể tạo hai đặc tả cơ bản:

~~~java
static <T> Rule<T> alwaysTrue() {
    return candidate -> true;
}

static <T> Rule<T> alwaysFalse() {
    return candidate -> false;
}
~~~

Chúng có vai trò khác nhau:

- alwaysTrue() không làm thay đổi kết quả khi kết hợp bằng AND.
- alwaysFalse() không làm thay đổi kết quả khi kết hợp bằng OR.
- alwaysFalse().and(A) luôn sai.
- alwaysTrue().or(A) luôn đúng.

Không nên gọi cả hai là một “đặc tả rỗng” mà không nói rõ ý nghĩa. Một điều kiện luôn đúng là một predicate có giá trị Boolean cụ thể; một điều kiện luôn sai cũng vậy.

## 3. Hợp thành danh sách rỗng

Một trường hợp phổ biến là xây dựng đặc tả từ danh sách bộ lọc do người dùng hoặc cấu hình cung cấp. Ví dụ:

~~~java
List<Rule<Customer>> filters = new ArrayList<>();
~~~

Danh sách rỗng có nghĩa là không có phần tử để hợp thành. Kết quả nên phụ thuộc phép toán:

- Hợp thành bằng AND: không có điều kiện nào bị vi phạm, nên kết quả là TRUE.
- Hợp thành bằng OR: không có điều kiện nào có thể làm biểu thức đúng, nên kết quả là FALSE.

Đây là quy ước của phép hợp thành logic, còn gọi là chân lý rỗng (vacuous truth) trong trường hợp AND. Nó không có nghĩa mọi yêu cầu nghiệp vụ với danh sách rỗng đều phải trả về tất cả hoặc không có bản ghi; người thiết kế phải xác định danh sách đó đại diện cho điều gì.

### allOf và anyOf

Hai helper có thể được định nghĩa theo identity tương ứng:

~~~java
static <T> Rule<T> allOf(
        Collection<Rule<T>> specifications) {
    Objects.requireNonNull(specifications);
    Rule<T> result = alwaysTrue();
    for (Rule<T> specification : specifications) {
        result = result.and(Objects.requireNonNull(specification));
    }
    return result;
}

static <T> Rule<T> anyOf(
        Collection<Rule<T>> specifications) {
    Objects.requireNonNull(specifications);
    Rule<T> result = alwaysFalse();
    for (Rule<T> specification : specifications) {
        result = result.or(Objects.requireNonNull(specification));
    }
    return result;
}
~~~

Khi collection rỗng, vòng lặp không chạy:

- allOf(empty) trả về đặc tả luôn đúng.
- anyOf(empty) trả về đặc tả luôn sai.

Khi collection có phần tử, kết quả là phép AND hoặc OR của tất cả phần tử. Đây là hành vi có thể dự đoán và không cần nhánh if (isEmpty) riêng.

### Ví dụ với Java Stream

Java Stream cũng thể hiện cùng quy tắc:

Giả sử `rules` là một collection các `Predicate<Input>`:

~~~java
boolean everyRulePasses =
    rules.stream().allMatch(rule -> rule.test(input));

boolean atLeastOneRulePasses =
    rules.stream().anyMatch(rule -> rule.test(input));
~~~

Với stream rỗng:

- allMatch trả true.
- anyMatch trả false.

Đó là hệ quả của identity logic, không phải lỗi của Stream API. Nếu nghiệp vụ muốn “không chọn bộ lọc nào thì không trả dữ liệu”, hãy biểu diễn ý nghĩa đó riêng thay vì vô tình dựa vào allMatch.

## 4. Đặc tả không ràng buộc và giá trị không có điều kiện

Trong nhiều API truy vấn, người gọi có thể bỏ qua một tiêu chí. Ví dụ, màn hình tìm kiếm khách hàng có các trường country, status và keyword. Nếu country không được gửi, query không nên lọc theo country.

Có thể mô hình hóa điều này bằng một đặc tả **không ràng buộc (unrestricted specification)**: nó biểu thị “không thêm điều kiện truy vấn”. Đây là khái niệm về sự vắng mặt của một điều kiện trong query builder.

Tuy nhiên, unrestricted specification không nhất thiết tương đương với predicate Boolean TRUE trong mọi phép toán:

| Giá trị | Ý nghĩa | AND với A | OR với A |
|---|---|---|---|
| Predicate TRUE | Điều kiện luôn đúng | A | TRUE |
| Predicate FALSE | Điều kiện luôn sai | FALSE | A |
| Unrestricted/không có predicate | Bỏ qua điều kiện khi dựng query | Thường giữ A | Tùy contract của thư viện |

Nếu query builder coi unrestricted như “không có mệnh đề để ghép”, nó có thể bỏ qua nó cả trong AND và OR. Đó là semantics riêng của API, không phải phép OR Boolean thông thường. Nếu cần logic Boolean chính xác, hãy dùng alwaysTrue hoặc alwaysFalse.

### Null không phải lúc nào cũng là đặc tả rỗng

Một tham chiếu null có thể có nhiều ý nghĩa:

- Caller chưa cung cấp filter.
- Một lỗi lập trình khiến chưa tạo được specification.
- Giá trị nghiệp vụ thực sự là null.
- Thư viện dùng null predicate để biểu diễn unrestricted.

Không nên mặc định mọi null đều có thể bỏ qua. Hãy định nghĩa contract ở biên hệ thống và chuyển dữ liệu đầu vào thành một giá trị rõ nghĩa trước khi hợp thành.

Trong Spring Data JPA, Specification có thể trả về null từ toPredicate để biểu thị không đóng góp predicate trong một số cách dùng. Các phiên bản mới còn có API unrestricted riêng. Hành vi combinator và API sẵn có phụ thuộc phiên bản Spring Data JPA; khi dùng thư viện, cần kiểm tra contract của phiên bản dự án. Không nên dùng null như một quy ước nội bộ không được tài liệu hóa.

## 5. Phân biệt absent, null, empty và giá trị cụ thể

Một request lọc dữ liệu có thể có nhiều trạng thái khác nhau. Ví dụ trường country:

| Trạng thái đầu vào | Có thể mang ý nghĩa | Cách xử lý cần chọn |
|---|---|---|
| Absent | Người gọi không yêu cầu lọc theo quốc gia | Bỏ qua điều kiện |
| Explicit null | Tìm bản ghi không có quốc gia | Tạo điều kiện IS NULL |
| Empty string | Chuỗi rỗng được gửi rõ ràng | Chuẩn hóa, từ chối hoặc tìm chuỗi rỗng theo contract |
| Value "VN" | Chỉ lấy bản ghi có country là VN | Tạo điều kiện equality |

Với danh sách status:

| Trạng thái | Cách hiểu có thể có |
|---|---|
| Absent | Không giới hạn theo status |
| [] | Người gọi không chọn status nào; có thể là không giới hạn hoặc không kết quả tùy API |
| ["ACTIVE"] | Chỉ lấy ACTIVE |
| ["ACTIVE", "PENDING"] | Lấy ACTIVE hoặc PENDING |

Đừng để tầng repository tự đoán những semantics này. Hãy quyết định tại boundary DTO/API, chuẩn hóa thành mô hình filter tường minh rồi mới tạo specification.

### Ví dụ mô hình hóa filter

~~~java
sealed interface FilterValue<T>
    permits Absent, ExplicitNull, Present {}

record Absent<T>() implements FilterValue<T> {}
record ExplicitNull<T>() implements FilterValue<T> {}
record Present<T>(T value) implements FilterValue<T> {}
~~~

Mô hình này phân biệt không gửi trường, gửi null và gửi một giá trị. Với API có semantics empty riêng, có thể biểu diễn thêm Present(emptyList()) hoặc một trạng thái EmptySelection rõ ràng.

Đoạn sealed interface và record yêu cầu Java 17 trở lên. Với phiên bản cũ hơn, có thể dùng các lớp immutable hoặc một wrapper có trường presence riêng. Optional đơn lẻ thường không đủ nếu bộ giải mã request gộp absent và explicit null thành cùng một trạng thái.

## 6. Ý nghĩa nghiệp vụ của danh sách rỗng

Danh sách rỗng không có một semantics chung cho mọi trường hợp. Cần xem danh sách đang đại diện cho điều kiện gì:

### Danh sách điều kiện bắt buộc đồng thời

Ví dụ một sản phẩm phải thỏa tất cả tiêu chí được chọn. Không có tiêu chí nào nghĩa là chưa đặt giới hạn, do đó allOf(empty) thường là TRUE.

### Danh sách lựa chọn thay thế

Ví dụ một báo cáo phải thuộc một trong các phòng ban được chọn. Không có phòng ban nào được chọn có thể nghĩa là không có kết quả, do đó anyOf(empty) thường là FALSE.

### Danh sách phạm vi được phép

Đây là trường hợp nhạy cảm. Nếu người dùng không có tenant hoặc resource ID nào được cấp quyền, danh sách rỗng phải dẫn tới từ chối truy cập. Không được diễn giải nó thành unrestricted để trả về toàn bộ dữ liệu.

### Danh sách bộ lọc tùy chọn

Một giao diện tìm kiếm có thể gửi danh sách rỗng khi người dùng chưa chọn bộ lọc. Nếu contract nói “rỗng tương đương không lọc”, cần chuyển nó thành unrestricted trước khi dựng query.

Một cách phân loại:

| Ngữ cảnh | Danh sách rỗng thường có nghĩa |
|---|---|
| AND của các điều kiện tùy chọn | TRUE / không hạn chế |
| OR của các lựa chọn thay thế | FALSE / không có phần tử khớp |
| Danh sách ID được phép | Không có quyền trên bản ghi nào |
| Danh sách filter trên màn hình tìm kiếm | Có thể là không lọc, nếu API quy định |
| Danh sách ID bị cấm | Không có ID nào bị loại trừ |

Hãy viết rõ semantics vào contract thay vì dựa vào việc collection rỗng tình cờ đi qua một helper.

## 7. Đại số hợp thành và các quy tắc hữu ích

Các phép AND và OR có những tính chất giúp đơn giản hóa đặc tả:

| Tính chất | AND | OR |
|---|---|---|
| Giao hoán | A AND B = B AND A | A OR B = B OR A |
| Kết hợp | (A AND B) AND C = A AND (B AND C) | (A OR B) OR C = A OR (B OR C) |
| Lũy đẳng | A AND A = A | A OR A = A |
| Identity | TRUE | FALSE |
| Absorbing | FALSE | TRUE |

Nhờ tính kết hợp, có thể nhóm đặc tả theo từng phần của use case rồi ghép các nhóm lại mà không đổi ý nghĩa logic:

~~~java
Rule<Customer> identity =
    active.and(inVietnam);

Rule<Customer> contactable =
    hasVerifiedEmail.or(customer -> customer.hasVerifiedPhone());

Rule<Customer> target =
    identity.and(contactable);
~~~

### Phân phối

AND phân phối qua OR và OR phân phối qua AND:

- A AND (B OR C) tương đương (A AND B) OR (A AND C).
- A OR (B AND C) tương đương (A OR B) AND (A OR C).

Quy tắc phân phối giúp biến đổi biểu thức để đọc dễ hơn hoặc để query builder tạo cấu trúc phù hợp. Tuy nhiên, không phải mọi biểu thức tương đương về logic đều có cùng chi phí thực thi. Database optimizer có thể chọn plan khác nhau tùy cấu trúc, thống kê và index.

### De Morgan

Phủ định của AND và OR có thể chuyển đổi:

- NOT (A AND B) tương đương (NOT A) OR (NOT B).
- NOT (A OR B) tương đương (NOT A) AND (NOT B).

Các quy tắc này hữu ích khi chuyển một đặc tả phủ định thành các điều kiện tích cực dễ diễn đạt hơn. De Morgan vẫn đúng trong logic ba giá trị của SQL, nhưng biểu thức có thể cho kết quả UNKNOWN. Chẳng hạn, khi A là UNKNOWN thì A OR NOT A vẫn là UNKNOWN; không thể áp dụng luật bài trung (excluded middle) của Boolean hai giá trị một cách máy móc.

## 8. SQL, NULL và ba giá trị logic

Trong Java predicate đơn giản, một điều kiện thường trả về TRUE hoặc FALSE. SQL còn có giá trị UNKNOWN, thường xuất hiện khi so sánh với NULL:

~~~sql
NULL = 'VN'       -- UNKNOWN
NULL <> 'VN'      -- UNKNOWN
NOT (NULL = 'VN') -- UNKNOWN
~~~

Mệnh đề WHERE chỉ giữ hàng mà biểu thức điều kiện là TRUE. Hàng có kết quả FALSE hoặc UNKNOWN đều không được chọn.

Điều này quan trọng khi chuyển đặc tả sang SQL:

- Muốn tìm giá trị null, dùng IS NULL thay vì = NULL.
- Muốn loại trừ một giá trị nhưng vẫn giữ hàng có NULL, phải diễn đạt rõ điều kiện cho NULL.
- NOT của một điều kiện không tự động bao gồm các hàng có giá trị NULL.

Ví dụ:

~~~sql
-- Chỉ lấy khách hàng có quốc gia khác VN, NULL bị loại.
WHERE country_code <> 'VN'

-- Lấy khách hàng có quốc gia khác VN hoặc chưa khai báo quốc gia.
WHERE country_code <> 'VN'
   OR country_code IS NULL
~~~

Vì thế, khi hợp thành specification trên JPA/SQL, không nên giả định dữ liệu luôn chỉ có hai giá trị logic. Hãy kiểm thử các cột nullable và viết rõ semantics mong muốn.

### Predicate TRUE/FALSE trong CriteriaBuilder

JPA Criteria API cung cấp hai cách tạo predicate hằng:

~~~java
Specification<Customer> matchAll =
    (root, query, cb) -> cb.conjunction();

Specification<Customer> matchNone =
    (root, query, cb) -> cb.disjunction();
~~~

`conjunction()` là phép AND rỗng, có giá trị TRUE. `disjunction()` là phép OR rỗng, có giá trị FALSE. Chúng hữu ích khi muốn một Predicate thực sự trong câu query.

Điều này khác với `toPredicate` trả null để nói rằng specification không đóng góp predicate. Một cái là predicate Boolean có nghĩa rõ ràng; cái kia là một quy ước của Specification API về việc bỏ qua điều kiện.

## 9. Hợp thành Spring Data JPA Specification

Spring Data JPA định nghĩa Specification để mô tả điều kiện trên entity bằng Criteria API. Một specification thường tạo Predicate từ root, query và CriteriaBuilder:

~~~java
static Specification<Customer> active() {
    return (root, query, cb) ->
        cb.isTrue(root.get("active"));
}

static Specification<Customer> inCountry(String countryCode) {
    return (root, query, cb) ->
        cb.equal(root.get("countryCode"), countryCode);
}

Specification<Customer> activeInVietnam =
    active().and(inCountry("VN"));
~~~

Có thể xây dựng các hằng predicate:

~~~java
Specification<Customer> matchAll =
    (root, query, cb) -> cb.conjunction();

Specification<Customer> matchNone =
    (root, query, cb) -> cb.disjunction();
~~~

Ví dụ, nếu một tập ID biểu diễn “được phép xem”, semantics an toàn của tập rỗng là không có bản ghi nào được phép:

~~~java
Specification<Customer> hasAllowedId(Collection<Long> ids) {
    if (ids.isEmpty()) {
        return matchNone;
    }

    return (root, query, cb) ->
        root.get("id").in(ids);
}
~~~

Nếu danh sách ID chỉ là một bộ lọc tìm kiếm tùy chọn và empty có nghĩa “không lọc”, hãy trả về một unrestricted specification theo contract của thư viện hoặc không thêm specification vào danh sách. Không dùng matchNone cho trường hợp đó.

### Kết hợp điều kiện tùy chọn

Một builder có thể chỉ thêm những điều kiện mà người dùng thực sự cung cấp:

~~~java
List<Specification<Customer>> filters = new ArrayList<>();

if (filter.status() != null) {
    filters.add(hasStatus(filter.status()));
}

if (filter.countryCode() != null) {
    filters.add(inCountry(filter.countryCode()));
}

Specification<Customer> criteria =
    filters.stream().reduce(
        matchAll,
        Specification::and
    );
~~~

Ở đây matchAll là identity của AND, nên danh sách không có filter sẽ không giới hạn kết quả. Nếu cần hợp thành OR, identity phải là matchNone:

~~~java
Specification<Customer> anySelectedStatus =
    selectedStatuses.stream()
        .map(this::hasStatus)
        .reduce(matchNone, Specification::or);
~~~

Hãy phân biệt việc không thêm filter với việc tạo một điều kiện so sánh với null. Ví dụ countryCode == null trong DTO có thể có nghĩa absent; nếu API cho phép tìm các bản ghi có country_code NULL, cần một cờ hoặc kiểu dữ liệu để thể hiện explicit null.

## 10. Empty IN và NOT IN

Một lỗi phổ biến khi tạo query động là truyền danh sách rỗng vào IN hoặc NOT IN. Cú pháp IN () không được hỗ trợ nhất quán giữa các database và provider; một số hệ thống có thể phát sinh lỗi hoặc xử lý khác nhau.

Hãy quyết định semantics trước khi tạo predicate:

| Điều kiện nghiệp vụ | Danh sách rỗng nên trở thành |
|---|---|
| ID phải thuộc một trong các ID được chọn | FALSE / matchNone |
| ID không thuộc danh sách ID bị loại | TRUE / matchAll |
| Bộ lọc ID tùy chọn, empty nghĩa là bỏ qua | Unrestricted / không thêm predicate |
| Danh sách ID được cấp quyền | FALSE / từ chối tất cả |

Ví dụ với Criteria API:

~~~java
Predicate selectedIds;
if (ids.isEmpty()) {
    selectedIds = cb.disjunction();
} else {
    selectedIds = root.get("id").in(ids);
}
~~~

Với NOT IN, danh sách loại trừ rỗng thường có nghĩa không loại trừ bản ghi nào, tức predicate TRUE. Tuy nhiên, nếu danh sách chứa NULL, biểu thức NOT IN có thể tạo UNKNOWN cho các hàng không khớp; cần loại null khỏi danh sách hoặc xử lý rõ ràng.

Không nên phụ thuộc vào provider để đoán ý nghĩa của IN rỗng. Tạo predicate hằng hoặc bỏ qua predicate theo contract sẽ giúp hành vi rõ ràng giữa các database.

## 11. No-op specification trong Spring Data JPA

Trong query builder, một specification không đóng góp predicate có thể được dùng làm giá trị trung tính để ghép các filter tùy chọn. Spring Data JPA có contract cho phép `toPredicate` trả null để biểu thị rằng specification đó không thêm điều kiện. Các API unrestricted ở những phiên bản hỗ trợ cũng diễn đạt ý nghĩa này tường minh hơn.

Ở các phiên bản Spring Data JPA có hỗ trợ, có thể viết trực tiếp:

~~~java
Specification<Customer> noConstraint =
    Specification.unrestricted();
~~~

Hãy kiểm tra version dependency trước khi dùng API này. Nếu dự án chưa hỗ trợ, có thể bỏ qua filter không được cung cấp ở builder thay vì tự tạo một quy ước null không được tài liệu hóa.

Ví dụ khái niệm:

~~~java
Specification<Customer> noConstraint =
    (root, query, cb) -> null;

Specification<Customer> active =
    (root, query, cb) -> cb.isTrue(root.get("active"));

Specification<Customer> result =
    noConstraint.and(active);
~~~

Trong contract của Spring Data JPA, predicate null được bỏ qua khi composition; do đó noConstraint có thể đóng vai trò no-op trong AND và OR. Nó không phải Boolean TRUE: nếu dùng một predicate TRUE thật rồi OR với active, kết quả logic phải là TRUE và sẽ khớp mọi hàng.

Đặc tả không ràng buộc cũng có thể vẫn không ràng buộc sau NOT trong contract đó, vì không có predicate để phủ định. Điều này khác với NOT TRUE = FALSE trong logic Boolean. Vì vậy, chỉ dùng unrestricted khi ý định là “không thêm điều kiện”, không dùng nó thay cho alwaysTrue trong một biểu thức logic tổng quát.

### Chọn một trong ba cách biểu diễn

| Ý định | Biểu diễn phù hợp |
|---|---|
| Không có điều kiện truy vấn | Unrestricted / không thêm specification |
| Predicate logic luôn đúng | Predicate TRUE, ví dụ CriteriaBuilder.conjunction() |
| Predicate logic luôn sai | Predicate FALSE, ví dụ CriteriaBuilder.disjunction() |

Khi cần ghép các điều kiện nghiệp vụ bằng Boolean algebra, dùng predicate TRUE/FALSE. Khi xây dựng query động từ các trường tùy chọn, có thể bỏ qua các specification không được cung cấp hoặc dùng API unrestricted đã được phiên bản thư viện hỗ trợ.

### Tránh lạm dụng null

Không nên để mọi hàm tạo specification tùy ý trả null mà không ghi rõ hợp đồng. Điều đó khiến người gọi không phân biệt được “không có filter” với lỗi lập trình. Có thể:

- Tạo helper tên rõ như unrestrictedCustomer().
- Dùng API unrestricted chính thức nếu phiên bản hỗ trợ.
- Chuẩn hóa input trước khi gọi repository.
- Dùng Objects.requireNonNull cho specification bắt buộc.
- Viết test composition để khóa semantics.

Nếu đang dùng phiên bản Spring Data JPA cũ không có API unrestricted, hãy kiểm tra tài liệu của đúng phiên bản trước khi dựa vào null predicate hoặc combinator. Không sao chép hành vi của phiên bản mới sang ứng dụng cũ mà chưa xác minh.

## 12. Cùng một ý niệm trong SQL và query builder

Trong SQL, một bộ lọc tùy chọn có thể được thêm hoặc bỏ khỏi WHERE. Nếu không có điều kiện, có thể bỏ hẳn WHERE. Một số query builder dùng điều kiện hằng:

~~~sql
-- Không thêm giới hạn
SELECT * FROM customer;

-- Predicate luôn đúng
SELECT * FROM customer WHERE 1 = 1;

-- Predicate luôn sai
SELECT * FROM customer WHERE 1 = 0;
~~~

Ba câu lệnh có kết quả tương đương về tập hàng trong ngữ cảnh đơn giản, nhưng cách diễn đạt có ý nghĩa khác nhau:

- Bỏ WHERE thể hiện không có điều kiện lọc.
- 1 = 1 thể hiện một predicate luôn đúng.
- 1 = 0 thể hiện một predicate luôn sai.

Query builder có thể dùng điều kiện hằng để tránh sinh cú pháp động phức tạp. Database optimizer thường đơn giản hóa các điều kiện hằng, nhưng không nên thêm chúng vô cớ nếu việc bỏ predicate thể hiện ý định rõ hơn.

### Tránh biến input thành SQL string

Không nối chuỗi input để tạo SQL:

~~~java
String sql = "SELECT * FROM customer WHERE " + userInput;
~~~

Thay vào đó, xây dựng predicate qua Criteria API, parameter binding hoặc query DSL. Điều này vừa giữ composition rõ ràng, vừa giảm nguy cơ SQL injection.

## 13. Thiết kế API hợp thành đặc tả

Một API composition tốt nên làm rõ:

1. Phép toán được dùng là AND hay OR.
2. Identity của phép toán là gì.
3. Collection null có được phép không.
4. Phần tử null trong collection có hợp lệ không.
5. Collection rỗng mang ý nghĩa gì theo use case.
6. Đặc tả có được phép có side effect hay không.

Ví dụ helper tổng quát có thể từ chối null để lỗi được phát hiện sớm:

~~~java
static <T> Specification<T> allOf(
        Collection<? extends Specification<T>> specifications) {
    Objects.requireNonNull(specifications, "specifications");

    Specification<T> result =
        (root, query, cb) -> cb.conjunction();
    for (Specification<T> specification : specifications) {
        result = result.and(
            Objects.requireNonNull(specification, "specification item")
        );
    }
    return result;
}
~~~

Ở đây:

- Collection null là lỗi gọi API.
- Collection rỗng là hợp thành AND rỗng, trả về TRUE.
- Một phần tử null là lỗi dữ liệu, không tự động bị bỏ qua.
- Muốn bỏ qua điều kiện không được cung cấp, caller phải không thêm phần tử hoặc dùng unrestricted theo contract.

Một số thư viện có chủ đích coi phần tử null là no-op. Nếu chọn cách đó, cần tài liệu hóa vì nó khác với việc từ chối null và có thể che giấu lỗi tạo đặc tả.

### Composition nên giữ tính thuần

Đặc tả thường được đánh giá nhiều lần, có thể được ghép lại hoặc chuyển thành query. Vì vậy, specification nên mô tả điều kiện và tránh side effect:

- Không gửi email hoặc ghi database khi gọi isSatisfiedBy.
- Không thay đổi trạng thái candidate.
- Không phụ thuộc vào thời điểm hoặc thứ tự đánh giá nếu không được khai báo.
- Không thực hiện truy vấn tốn kém lặp lại mà caller không biết.

Một predicate có side effect khiến việc tái nhóm (A AND B) AND C thành A AND (B AND C) có thể thay đổi hành vi quan sát được, dù hai biểu thức tương đương về logic. Tính thuần giúp composition có thể dự đoán.

## 14. Ranh giới giữa điều kiện tùy chọn và điều kiện bắt buộc

Đặc tả không ràng buộc rất hữu ích cho tìm kiếm, nhưng có thể nguy hiểm khi dùng nhầm trong bảo mật hoặc quy tắc bắt buộc.

Ví dụ:

- Country filter trên màn hình tìm kiếm có thể được bỏ qua khi absent.
- Danh sách tenant mà người dùng được phép truy cập không được bỏ qua khi rỗng.
- Bộ lọc ngày do người dùng tùy chọn có thể unrestricted.
- Điều kiện tài khoản phải thuộc người đang đăng nhập là bắt buộc và không được biến thành unrestricted khi thiếu owner ID.

### Ví dụ lỗi mở rộng phạm vi truy cập

~~~java
Specification<Document> visibleTo(Set<Long> allowedTenantIds) {
    if (allowedTenantIds.isEmpty()) {
        return unrestrictedDocument();
    }
    return tenantIdIn(allowedTenantIds);
}
~~~

Đoạn code trên có thể trả mọi tài liệu khi tập tenant rỗng. Nếu tập đó đến từ authorization, đây là lỗi fail-open. Cách an toàn hơn:

~~~java
Specification<Document> visibleTo(Set<Long> allowedTenantIds) {
    if (allowedTenantIds.isEmpty()) {
        return matchNoneDocument();
    }
    return tenantIdIn(allowedTenantIds);
}
~~~

Không phải mọi empty list đều có cùng semantics. Cần biết nó đến từ tìm kiếm tùy chọn hay từ phạm vi quyền được cấp. Nếu không xác định được nguồn gốc, không được mặc định mở rộng kết quả.

### Đặc tả bắt buộc nên fail fast

Nếu một điều kiện bắt buộc không thể được tạo do thiếu input, hãy từ chối request hoặc trả lỗi cấu hình thay vì silently bỏ qua. Điều này đặc biệt quan trọng với:

- Tenant ID và owner ID.
- Giới hạn dữ liệu theo tổ chức.
- Điều kiện trạng thái khi phê duyệt.
- Phạm vi tài nguyên được cấp quyền.
- Điều kiện chống truy cập chéo khách hàng.

Unrestricted là công cụ biểu đạt “không cần điều kiện này”, không phải cách chữa mọi giá trị null hoặc collection rỗng.

## 15. Kiểm thử các trường hợp rỗng và phép hợp thành

Đặc tả composition rất dễ sai ở những trường hợp không có phần tử. Test chỉ với hai hoặc ba điều kiện cụ thể sẽ không phát hiện được lỗi identity. Hãy kiểm thử bảng chân trị và các đầu vào biên.

### Test cho Rule Boolean

~~~java
@Test
void emptyAndIsAlwaysTrue() {
    Rule<Customer> result = allOf(List.of());
    assertTrue(result.isSatisfiedBy(anyCustomer()));
}

@Test
void emptyOrIsAlwaysFalse() {
    Rule<Customer> result = anyOf(List.of());
    assertFalse(result.isSatisfiedBy(anyCustomer()));
}

@Test
void trueIsIdentityForAnd() {
    Rule<Customer> active = customer -> customer.isActive();
    Rule<Customer> result = alwaysTrue().and(active);

    assertEquals(
        active.isSatisfiedBy(anyCustomer()),
        result.isSatisfiedBy(anyCustomer())
    );
}

@Test
void falseIsIdentityForOr() {
    Rule<Customer> active = customer -> customer.isActive();
    Rule<Customer> result = alwaysFalse().or(active);

    assertEquals(
        active.isSatisfiedBy(anyCustomer()),
        result.isSatisfiedBy(anyCustomer())
    );
}
~~~

Các helper như `anyCustomer()` chỉ là fixture minh họa. Test thực tế nên dùng object có trạng thái được kiểm soát, bao gồm cả trường hợp predicate đúng và sai.

### Test cho SQL/JPA

Với repository dùng Spring Data JPA, nên kiểm tra tập ID trả về chứ không chỉ kiểm tra specification object được tạo:

- Match-all trả về mọi hàng trong fixture.
- Match-none trả về tập rỗng.
- Unrestricted không thêm giới hạn khi ghép với một filter khác.
- Unrestricted OR filter theo đúng contract của Spring Data JPA version đang dùng.
- NOT của unrestricted được hiểu theo contract của thư viện, không nhầm với NOT TRUE.
- Empty IN được chuyển thành predicate đã chọn, không phát sinh SQL không hợp lệ.
- Giá trị NULL của cột được xử lý theo semantics mong đợi.

### Test ngữ nghĩa của API

Tạo test cho absent, explicit null, empty collection và giá trị cụ thể. Ví dụ:

| Đầu vào | Kỳ vọng |
|---|---|
| Không gửi country | Không thêm country predicate |
| Gửi country = null theo chế độ explicit null | Tìm country IS NULL |
| Gửi country = VN | Chỉ lấy VN |
| Gửi allowed IDs = [] | Không trả bản ghi nào |
| Gửi optional status list = [] theo contract “không lọc” | Không thêm status predicate |

Các test này bảo vệ semantics của hợp đồng API khi DTO, controller hoặc query builder được refactor.

## 16. Tối ưu và khả năng đọc của query

Composition giúp tạo query linh hoạt, nhưng một biểu thức đúng về logic vẫn có thể sinh query tốn kém:

- Quá nhiều OR có thể làm optimizer khó chọn index.
- NOT trên biểu thức hoặc cột có thể làm điều kiện khó tận dụng index tùy database.
- Join được thêm từ specification có thể làm nhân số hàng hoặc ảnh hưởng pagination.
- Một specification gọi subquery hoặc function trên cột có thể tốn chi phí.
- Ghép trùng một điều kiện có thể làm query dài dù về logic A AND A = A.

Một số thực hành tốt:

1. Chỉ thêm predicate khi điều kiện thực sự được cung cấp.
2. Tránh join hoặc fetch join trong specification dùng chung nếu query có thể được gọi với count/pagination.
3. Đo query bằng execution plan và dữ liệu thực tế.
4. Tránh dùng một no-op predicate để che giấu việc builder đang tạo quá nhiều điều kiện.
5. Tách specification theo mục đích khi query có join hoặc fetch đặc biệt.

Không nên tối ưu bằng cách tự ý đổi AND thành OR hoặc bỏ điều kiện chỉ vì query chậm. Đó là thay đổi semantics, có thể mở rộng tập kết quả hoặc quyền truy cập.

## 17. So sánh các cách biểu diễn giá trị không ràng buộc

| Mô hình | Không có điều kiện | AND identity | OR identity | Empty collection |
|---|---|---|---|---|
| Boolean predicate | TRUE hoặc FALSE phải được chọn rõ | TRUE | FALSE | Theo phép reduce |
| Java Stream | Không có predicate để đánh giá | allMatch rỗng = true | anyMatch rỗng = false | Quy tắc đã định nghĩa |
| SQL query builder | Bỏ WHERE hoặc thêm hằng | TRUE predicate | FALSE predicate | Tự xử lý trước IN/NOT IN |
| Spring Data JPA unrestricted | Không đóng góp predicate | Được bỏ qua theo contract | Được bỏ qua theo contract | Phụ thuộc API/builder |
| Authorization scope | Không được mặc định là unrestricted | Tùy chính sách | Tùy chính sách | Tập quyền rỗng thường deny |

Một cách tiếp cận khai báo tốt không chỉ tạo ra biểu thức ngắn. Nó làm cho semantics của “không có điều kiện” có thể đọc được và không phụ thuộc vào những giả định ngầm của thư viện.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Đặc tả rỗng luôn có nghĩa TRUE | Có thể là unrestricted, TRUE, FALSE hoặc lỗi input tùy contract |
| TRUE là identity cho cả AND và OR | TRUE chỉ là identity của AND |
| FALSE là identity cho cả AND và OR | FALSE chỉ là identity của OR |
| allOf(empty) và anyOf(empty) có cùng kết quả | allOf là TRUE, anyOf là FALSE theo Boolean composition |
| Null tương đương predicate TRUE | Null có thể là absent, lỗi, giá trị dữ liệu hoặc no-predicate marker |
| No-op specification giống Boolean TRUE | No-op có thể bị bỏ qua trong cả AND và OR theo contract của query builder |
| NOT của unrestricted phải là FALSE | Không nhất thiết; API có thể giữ unrestricted vì không có predicate để phủ định |
| Danh sách ID rỗng luôn có nghĩa không lọc | Nếu là allow-list, rỗng phải từ chối tất cả |
| Empty IN được database xử lý giống nhau | Cú pháp và hành vi phụ thuộc provider/database; nên tạo predicate rõ ràng |
| Boolean algebra áp dụng nguyên xi cho SQL | SQL có UNKNOWN do NULL |
| Có thể bỏ mọi specification null | Chỉ khi contract cho phép; nếu không, null có thể là lỗi lập trình |
| Có thể đặt side effect trong predicate | Composition có thể đánh giá lại hoặc đổi thứ tự; specification nên thuần |

## 19. Liên hệ với lập trình khai báo

Hợp thành đặc tả là cách mô tả chính sách bằng các điều kiện nhỏ. Người viết nêu rõ kết quả cần thỏa, phép toán kết hợp và ý nghĩa của trường hợp không có điều kiện; engine hoặc query builder chịu trách nhiệm chuyển đặc tả thành cách đánh giá phù hợp.

| Cách tiếp cận | Điều được mô tả | Thành phần đánh giá |
|---|---|---|
| Predicate Java | Điều kiện đúng/sai của đối tượng | Java code |
| Java Stream | Tất cả hoặc một điều kiện trong tập | Stream pipeline |
| Spring Data JPA Specification | Điều kiện truy vấn trên entity | Criteria API và database |
| SQL WHERE | Predicate lọc hàng | Database engine |
| Authorization policy | Phạm vi tài nguyên được phép | Security/policy engine |

Phần tử đơn vị giúp hợp thành danh sách rỗng có kết quả xác định. Đặc tả unrestricted giúp query builder biểu diễn việc không thêm điều kiện. Hai khái niệm này gần nhau nhưng không đồng nhất: một bên thuộc đại số logic, bên kia thuộc contract của API xây dựng query.

## 20. Câu hỏi tự kiểm tra

Một màn hình tìm kiếm khách hàng có các filter status, country và emailVerified. Một service khác tạo danh sách tenant ID mà người dùng được phép xem. Hãy thiết kế:

- Đặc tả cơ bản cho từng filter.
- Phép AND cho các filter tùy chọn.
- Phép OR cho nhóm trạng thái được chọn.
- Identity phù hợp khi danh sách filter rỗng.
- Semantics của absent, explicit null, empty string và empty list.
- Predicate match-all và match-none bằng CriteriaBuilder.
- Cách biểu diễn unrestricted trong Spring Data JPA và sự khác biệt với predicate TRUE.
- Cách xử lý empty IN cho danh sách tenant ID được phép.
- Test cho các trường hợp empty, null, unrestricted và SQL NULL.

Sau đó giải thích:

- Vì sao TRUE là identity của AND nhưng không phải OR?
- Vì sao FALSE là identity của OR nhưng không phải AND?
- Vì sao allOf(empty) trả TRUE còn anyOf(empty) trả FALSE?
- Vì sao unrestricted OR với một specification có thể khác TRUE OR một predicate?
- Vì sao không được biến danh sách tenant ID rỗng thành unrestricted?
- Khi nào nên bỏ predicate khỏi query, khi nào nên tạo predicate TRUE/FALSE?
- SQL UNKNOWN ảnh hưởng thế nào đến phép phủ định điều kiện có NULL?

Khi semantics của giá trị rỗng và phần tử đơn vị được xác định rõ, các đặc tả có thể được hợp thành theo quy tắc ổn định. Người đọc hiểu được điều kiện nào thực sự được áp dụng, query builder biết khi nào bỏ qua predicate, và các trường hợp rỗng không vô tình làm thay đổi phạm vi kết quả hoặc quyền truy cập.
