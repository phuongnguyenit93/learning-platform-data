# Kiểm thử tập rỗng, null, giá trị biên và bản ghi sai

## Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định những điểm dễ hỏng trong pipeline khi nhận **tập dữ liệu rỗng**, giá trị **`null`**, **giá trị sát ngưỡng** hoặc **bản ghi sai hợp đồng**.
- Thiết kế ca kiểm thử cho từng công đoạn đọc, chuẩn hóa, lọc, biến đổi, khử trùng, join, gom nhóm, tổng hợp và xuất bản.
- Phân biệt dữ liệu đầu vào rỗng với đầu vào không hợp lệ; phân biệt bản ghi bị lọc hợp lệ với bản ghi lỗi phải báo cáo.
- Viết kiểm thử có kết quả xác định cho Java Collections và Stream API, gồm cả ví dụ Java 17 chạy độc lập.
- Kiểm tra các bất biến về số lượng, tổng giá trị, tính duy nhất và truy vết trong batch, streaming và xử lý phân tán.

## 1. Vì sao phải kiểm thử bốn nhóm dữ liệu này?

Trong module **DATA_PROCESSING**, pipeline thường đọc dữ liệu từ nguồn, chuẩn hóa, lọc, biến đổi, join, gom nhóm rồi xuất bản kết quả. Đường đi với dữ liệu “đẹp” thường dễ cài đặt hơn các trường hợp thực tế:

1. Lô dữ liệu không có bản ghi nào.
2. Danh sách đầu vào hoặc một trường trong bản ghi có giá trị `null`.
3. Giá trị nằm ngay tại ranh giới cho phép hoặc ngay bên ngoài ranh giới.
4. Bản ghi sai định dạng, sai ý nghĩa nghiệp vụ, trùng khóa hoặc mâu thuẫn với dữ liệu tham chiếu.

Những trường hợp này có thể làm pipeline ném ngoại lệ, âm thầm bỏ dữ liệu, cộng sai tổng, sinh kết quả rỗng khó hiểu, hoặc ghi trùng khi xử lý lại. Vì vậy, kiểm thử phải xác minh **hành vi được quy định tại ranh giới dữ liệu**, chứ không chỉ kiểm tra chương trình “không bị crash”.

Xét luồng đơn hàng:

```text
Dữ liệu nguồn
    |
    v
Đọc/giải mã -- lỗi cấu trúc? null bản ghi?
    |
    v
Chuẩn hóa ---- chuỗi rỗng? số tiền sai? timestamp sai?
    |
    v
Lọc ---------- không còn bản ghi nào?
    |
    v
Khử trùng ---- trùng id? xung đột cùng phiên bản?
    |
    v
Join ---------- thiếu khóa tham chiếu? nảy sinh join 1-n?
    |
    v
Gom nhóm ----- không có nhóm? khóa nhóm null?
    |
    v
Tổng hợp ----- không có tổng? tổng bằng 0? tràn số?
    |
    v
Xuất bản ----- batch rỗng? ghi lặp sau retry? schema đích?
```

**Nguyên tắc cốt lõi:** với mỗi đầu vào đặc biệt, phải biết đầu ra mong đợi, lý do loại/từ chối, chỉ số đối soát và hành vi khi chạy lại.

## 2. Viết hợp đồng trước khi viết ca kiểm thử

Không có một hành vi “đúng” duy nhất cho mọi hệ thống. Chẳng hạn, `process(null)` có thể bị từ chối ngay vì lời gọi API sai, còn `process(emptyList())` có thể là một lô hợp lệ và trả về kết quả rỗng. Tương tự, bản ghi chứa `null` có thể được cách ly thay vì làm hỏng cả lô.

Một hợp đồng minh họa cho pipeline tổng hợp đơn hàng:

| Đầu vào hoặc tình huống | Hành vi đã thỏa thuận | Dấu hiệu cần kiểm chứng |
| --- | --- | --- |
| Danh sách đầu vào là `null` | Từ chối lời gọi bằng `IllegalArgumentException`. | Không chạy một phần pipeline và không xuất bản. |
| Danh sách đầu vào rỗng | Trả báo cáo rỗng hợp lệ. | `accepted=0`, `rejected=0`, bản đồ tổng hợp rỗng. |
| Một phần tử danh sách là `null` | Cách ly phần tử đó. | Có mã lỗi `NULL_RECORD` và vị trí nguồn. |
| Trường định danh bắt buộc thiếu hoặc rỗng | Từ chối bản ghi. | Mã lỗi riêng cho định danh thiếu. |
| Số tiền nằm trong khoảng hợp lệ | Chấp nhận nếu đúng định dạng. | Giá trị `BigDecimal` giữ chính xác số thập phân. |
| Số tiền ở ngoài khoảng hợp lệ | Từ chối bản ghi. | Mã lỗi về miền giá trị. |
| Timestamp không có định dạng được chấp nhận | Từ chối bản ghi. | Mã lỗi thời gian; không suy ra múi giờ máy chủ. |
| Join không tìm được bản ghi tham chiếu | Xử lý theo chính sách được công bố. | Không âm thầm gán tham chiếu tùy ý. |
| Không còn bản ghi sau lọc | Không tạo nhóm giả. | Tổng hợp không phát sinh khách hàng giả. |
| Chạy lại một batch đã công bố | Theo chính sách idempotency của sink. | Không tăng tổng giá trị do ghi lặp. |

Các kết quả trên là **lựa chọn thiết kế của ví dụ**, không phải quy tắc bắt buộc cho mọi ứng dụng. Khi viết test, cần đóng đinh lựa chọn của hệ thống mình trong tên ca kiểm thử và điều kiện xác nhận.

### Phân loại ba khái niệm dễ lẫn

- **Empty (rỗng):** tập kết quả chứa 0 phần tử. Đây có thể là kết quả đúng của một phép lọc hoặc một cửa sổ không có sự kiện.
- **Null (không có giá trị được biểu diễn):** đối tượng/tham chiếu Java không tồn tại. `null` ở mức danh sách, phần tử và trường có thể mang ý nghĩa khác nhau.
- **Invalid (không hợp lệ):** dữ liệu có thể vẫn tồn tại và phân tích được nhưng vi phạm một quy tắc. Ví dụ `amount = -1.00` là số hợp lệ về cú pháp nhưng trái hợp đồng số tiền dương.

Đừng gộp cả ba thành giá trị mặc định `0`, chuỗi `""`, hoặc một danh sách rỗng nếu điều đó làm mất thông tin.

## 3. Kiểm thử tập rỗng theo từng toán tử

### 3.1. Tính chất của Stream khi đầu vào rỗng

Với Java Stream API, mỗi toán tử có quy tắc riêng. Test phải kiểm tra quy tắc đó trước khi suy diễn ý nghĩa nghiệp vụ.

| Biểu thức với `Stream.empty()` | Kết quả Java | Cần lưu ý khi kiểm thử |
| --- | --- | --- |
| `.count()` | `0` | Số bản ghi là 0, không có nghĩa là bản ghi bị mất. |
| `.toList()` | Danh sách rỗng | Đầu ra `Stream.toList()` không hỗ trợ sửa đổi. |
| `.anyMatch(p)` | `false` | Không có phần tử nào thỏa `p`. |
| `.allMatch(p)` | `true` | Đúng theo logic “mọi phần tử”; **không chứng minh tập có dữ liệu**. |
| `.noneMatch(p)` | `true` | Không có phần tử vi phạm `p`. |
| `.findFirst()` / `.findAny()` | `Optional.empty()` | Gọi `.get()` mà không kiểm tra sẽ ném `NoSuchElementException`. |
| `.min(c)` / `.max(c)` | `Optional.empty()` | Không tồn tại phần tử nhỏ nhất/lớn nhất. |
| `.reduce(identity, op)` | `identity` | Phân biệt kết quả trung tính và “không có quan sát”. |
| `.reduce(op)` | `Optional.empty()` | Không có identity được cung cấp. |
| `.mapToInt(...).average()` | `OptionalDouble.empty()` | Trung bình của tập rỗng không phải tự động bằng 0. |
| `.collect(groupingBy(key))` | `Map` rỗng | Không phát sinh nhóm giả. |

Ví dụ:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;
import java.util.stream.Stream;

List<BigDecimal> amounts = List.of();
BigDecimal sum = amounts.stream()
        .reduce(BigDecimal.ZERO, BigDecimal::add); // 0

Optional<BigDecimal> max = amounts.stream()
        .max(BigDecimal::compareTo);              // empty

boolean allPositive = amounts.stream()
        .allMatch(x -> x.signum() > 0);            // true

boolean anyPositive = amounts.stream()
        .anyMatch(x -> x.signum() > 0);            // false
```

**Sai lầm thường gặp:** dùng `allMatch` làm bằng chứng “đã có ít nhất một bản ghi hợp lệ”. Với tập rỗng, biểu thức vẫn trả `true`. Nếu nghiệp vụ bắt buộc có dữ liệu, kiểm tra thêm điều kiện `count > 0` hoặc `!isEmpty()`.

### 3.2. Các trường hợp rỗng khác nhau trong pipeline

Phải có ca kiểm thử riêng cho từng nguồn gốc của kết quả rỗng:

1. **Nguồn rỗng:** không đọc được bản ghi nào trong khoảng xử lý; có thể là trạng thái bình thường hoặc lỗi nguồn tùy SLA.
2. **Lọc hết:** nguồn có dữ liệu nhưng mọi bản ghi bị loại theo quy tắc nghiệp vụ. Kiểm tra `read > 0`, `filtered = read` và `accepted = 0`.
3. **Cách ly hết:** tất cả bản ghi đều sai hợp đồng. Không được báo đơn giản là “không có dữ liệu”; cần giữ số lượng cùng mã lỗi.
4. **Join không khớp:** đầu vào có dữ liệu nhưng inner join trả 0 dòng. Kiểm tra khóa, phạm vi thời gian và bảng tham chiếu.
5. **Một nhóm/cửa sổ không có sự kiện:** cân nhắc **không xuất bản hàng tổng hợp** hay **xuất bản giá trị 0**; hai lựa chọn này mang ý nghĩa khác nhau.
6. **Đích xuất bản nhận lô rỗng:** theo hợp đồng, có thể ghi metadata “đã xử lý lô rỗng” nhưng không tạo bản ghi nghiệp vụ.

Đừng viết một test `empty input -> empty output` rồi cho rằng đã bao phủ cả sáu trường hợp.

### 3.3. Identity của phép tổng hợp và sự vắng mặt dữ liệu

Trong toán học, tổng các phần tử của tập rỗng thường được định nghĩa là phần tử trung tính `0`. Nhưng ở báo cáo kinh doanh, **doanh thu bằng 0** và **chưa có dữ liệu để báo cáo** có thể cần hiển thị khác nhau.

Ví dụ:

```java
var numbers = List.<Integer>of();

int sum = numbers.stream().mapToInt(Integer::intValue).sum(); // 0
var average = numbers.stream().mapToInt(Integer::intValue)
        .average();                                           // OptionalDouble.empty()
```

Nếu biểu đồ cần phân biệt “chưa nhận sự kiện” với “đã nhận các giao dịch có tổng bằng 0”, hãy lưu cả `count` và `sum`, hoặc biểu diễn một kết quả tổng hợp dạng `Optional`. Không lấy `sum == 0` để suy ra `count == 0`.

## 4. Kiểm thử `null` đúng tầng dữ liệu

### 4.1. Danh sách `null` khác phần tử `null`

Ba trường hợp sau khác nhau:

```java
List<String> a = null;                    // Toàn bộ collection không tồn tại
List<String> b = List.of();               // Collection hợp lệ và rỗng
List<String> c = new java.util.ArrayList<>();
c.add(null);                              // Collection có một phần tử null
```

Các factory như `List.of(...)`, `Set.of(...)`, `Map.of(...)` **không chấp nhận phần tử/key/value `null`**. Vì vậy, `List.of((String) null)` ném `NullPointerException` ngay khi dựng fixture; lỗi đó xảy ra trước khi hàm đang kiểm thử được gọi.

Để kiểm thử phần tử `null`, dùng `ArrayList` và `add(null)`, hoặc một collection được phép chứa `null`. Cần giữ nguyên lỗi nếu đó là chủ đích kiểm thử hành vi của API.

### 4.2. `null` trong trường bắt buộc và trường tùy chọn

Ví dụ `customerId = null` phải được xử lý theo hợp đồng. Với trường tùy chọn như `couponCode`, có thể quy định `null` nghĩa là không sử dụng mã giảm giá. Đừng áp dụng quy tắc “tất cả trường null đều sai” cho mọi mô hình dữ liệu.

| Trường | Có được `null`? | Hành vi ví dụ |
| --- | --- | --- |
| `eventId` | Không | Từ chối, mã `MISSING_ID`. |
| `customerId` | Không | Từ chối, mã `MISSING_CUSTOMER`. |
| `amountText` | Không | Từ chối, mã `INVALID_AMOUNT_FORMAT`. |
| `occurredAtText` | Không | Từ chối, mã `INVALID_TIMESTAMP`. |
| `couponCode` (nếu có) | Có | Không áp dụng khuyến mãi. |

Cần kiểm thử riêng `null`, chuỗi rỗng `""`, chuỗi chỉ gồm khoảng trắng `"  "`, chuỗi `"null"` và trường vắng mặt trong JSON. Chúng không nhất thiết có cùng ngữ nghĩa. Quy tắc dùng `trim()` chỉ loại khoảng trắng theo cách Java định nghĩa; nếu hỗ trợ Unicode whitespace, hợp đồng phải nêu rõ.

### 4.3. Những API Java dễ gây bất ngờ

- `Stream.ofNullable(x)` trong Java 9+ tạo stream 0 hoặc 1 phần tử tùy `x`; hữu ích khi chủ động bỏ giá trị tùy chọn, nhưng **không nên dùng để lặng lẽ bỏ bản ghi lỗi**.
- `Optional.of(null)` ném `NullPointerException`, còn `Optional.ofNullable(null)` trả `Optional.empty()`.
- `Collectors.groupingBy(classifier)` trong Java Collections thường từ chối khóa phân nhóm `null`; nếu dữ liệu có thể thiếu khóa, hãy kiểm tra trước khi grouping.
- `Collectors.toMap` với khóa trùng sẽ ném `IllegalStateException` nếu không có merge function; chọn cách hợp nhất phải phản ánh hợp đồng.
- `List.copyOf` và `Map.copyOf` không cho chứa phần tử hoặc giá trị `null`; một thao tác tạo bản sao có thể làm lộ dữ liệu sai ở rất muộn trong pipeline.

Test nên chỉ ra **ranh giới phát hiện lỗi nào chịu trách nhiệm**, thay vì đợi collector ném ngoại lệ khó truy vết.

## 5. Kiểm thử giá trị biên của số và tiền

Giả sử hợp đồng minh họa quy định `amount` là chuỗi thập phân không có dấu phân tách hàng nghìn, nhiều nhất hai chữ số sau dấu chấm, với:

\[
0 < amount \le 1{,}000{,}000.00
\]

Giá trị nhỏ nhất biểu diễn được trong hợp đồng này là `0.01`; giá trị lớn nhất là `1000000.00`.

### 5.1. Bảng kiểm thử ranh giới

| Đầu vào | Mong đợi | Vì sao cần test |
| --- | --- | --- |
| `"0.01"` | Chấp nhận | Giá trị dương nhỏ nhất có hai chữ số thập phân. |
| `"0.00"` | Từ chối, ngoài miền | Cú pháp hợp lệ nhưng không thỏa `> 0`. |
| `"-0.01"` | Từ chối, ngoài miền | Biên âm ngay dưới 0. |
| `"1000000.00"` | Chấp nhận | Chính xác tại cận trên bao gồm. |
| `"1000000.01"` | Từ chối, ngoài miền | Vượt cận trên một đơn vị nhỏ nhất. |
| `"999999.99"` | Chấp nhận | Ngay dưới cận trên. |
| `"1.23"` | Chấp nhận | Hai chữ số thập phân. |
| `"1.234"` | Từ chối, sai định dạng | Ba chữ số thập phân vượt quy định. |
| `"1e3"` | Từ chối, sai định dạng | Ký pháp khoa học không thuộc grammar của hợp đồng này. |
| `"1,23"` | Từ chối, sai định dạng | Dấu phẩy không được chấp nhận trong grammar ví dụ. |
| `"0001.00"` | Từ chối, sai định dạng | Hợp đồng ví dụ không cho số 0 dẫn đầu. |
| `"NaN"`, `""`, `null` | Từ chối | Không phải số thập phân theo grammar. |
| `" 1.20 "` | Chấp nhận thành `1.20` | Vì ví dụ có quy định `trim()` đầu/cuối. |

Trong hợp đồng khác, dấu phẩy, số 0 dẫn đầu hoặc ký pháp khoa học có thể hợp lệ. Test là hiện thực của **quy tắc đã chọn**, không phải định nghĩa chung về tất cả biểu diễn số.

### 5.2. Vì sao dùng `BigDecimal` và `compareTo`?

Tiền không nên tính bằng `double` khi cần kết quả thập phân chính xác. Dùng:

```java
BigDecimal value = new BigDecimal("0.10");
BigDecimal total = value.add(new BigDecimal("0.20"));

boolean equalByValue = total.compareTo(new BigDecimal("0.30")) == 0;
```

`BigDecimal.equals` còn so sánh *scale*. Ví dụ `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` là `false`, nhưng `compareTo(...) == 0` là `true`. Nếu test quan tâm giá trị tiền, dùng `compareTo`; nếu test quan tâm cả cách biểu diễn thập phân (scale), kiểm tra riêng scale.

Để kiểm tra ranh giới số nguyên, bổ sung các trường hợp `Integer.MAX_VALUE`, `Long.MAX_VALUE` và tổng vượt giới hạn. Với số nguyên phải dùng quy tắc tràn số rõ ràng, ví dụ `Math.addExact` ném `ArithmeticException` thay vì trả giá trị bị wraparound. Với `BigDecimal`, vẫn cần giới hạn độ dài đầu vào và miền nghiệp vụ để tránh xử lý số cực lớn ngoài dự kiến.

## 6. Kiểm thử biên thời gian và cửa sổ

Khi gom nhóm theo thời gian, nhiều lỗi xảy ra ngay tại điểm bắt đầu/kết thúc cửa sổ. Giả sử cửa sổ có dạng **nửa mở**:

\[
[start, end)
\]

Một sự kiện được tính vào cửa sổ nếu `!eventTime.isBefore(start) && eventTime.isBefore(end)`.

```java
import java.time.Instant;

Instant start = Instant.parse("2026-01-01T10:00:00Z");
Instant end   = Instant.parse("2026-01-01T11:00:00Z");

boolean atStart = !start.isBefore(start) && start.isBefore(end); // true
boolean atEnd   = !end.isBefore(start) && end.isBefore(end);     // false
```

Cần kiểm thử ít nhất: trước `start` một đơn vị thời gian, đúng `start`, ngay sau `start`, ngay trước `end`, đúng `end`, ngay sau `end`. Chọn độ phân giải phù hợp (`Instant` có thể lưu nanosecond), không ngầm lấy một giây làm đơn vị nhỏ nhất nếu dữ liệu có mili/nanosecond.

### Múi giờ, thời gian sự kiện và thời gian xử lý

- `2026-01-01T10:00:00Z` và `2026-01-01T17:00:00+07:00` diễn tả cùng một `Instant`. Test phải phản ánh cách diễn giải đã chọn.
- Timestamp không có offset, như `2026-01-01T10:00:00`, không đủ để suy ra một mốc thời gian toàn cục nếu chưa có múi giờ.
- `eventTime` là thời gian sự kiện xảy ra; `processingTime` là thời gian hệ thống xử lý. Chúng có thể khác nhau, nhất là khi sự kiện đến trễ.
- Với streaming, watermark và chính sách dữ liệu trễ quyết định một sự kiện sát ranh giới có được nhận, cập nhật lại cửa sổ hay chuyển sang nhánh trễ.
- Với lịch địa phương, có thể cần kiểm thử chuyển đổi giờ mùa hè (DST), giờ không tồn tại hoặc bị lặp. Không dùng múi giờ mặc định của máy khi test cần tính tái lập.

Nếu test dùng “thời điểm hiện tại”, nên tiêm `Clock.fixed(...)` hoặc truyền mốc thời gian cố định. Test phụ thuộc `Instant.now()` trực tiếp có thể chạy đúng hôm nay nhưng hỏng ngày khác.

## 7. Kiểm thử bản ghi sai ở những cấp độ khác nhau

Bản ghi sai không chỉ là chuỗi không phân tích được.

| Cấp độ | Ví dụ | Kiểm tra và hành động phù hợp |
| --- | --- | --- |
| Cú pháp | JSON bị cắt, CSV sai số cột. | Parser báo lỗi có mã nguồn/bản ghi; tránh dữ liệu bị bỏ âm thầm. |
| Schema | Thiếu trường bắt buộc, sai kiểu trường. | Validator báo field và phiên bản schema. |
| Ngữ nghĩa | Số tiền âm, trạng thái giao dịch không thuộc tập cho phép. | Từ chối với mã lỗi nghiệp vụ. |
| Định danh | Thiếu `eventId`, ID không đúng format. | Từ chối; giữ metadata nguồn. |
| Trùng lặp | Hai sự kiện có cùng khóa xử lý. | Xác định trùng chính xác hay phiên bản cập nhật. |
| Xung đột | Cùng khóa/cùng phiên bản nhưng payload khác. | Cách ly hoặc chặn công bố theo chính sách, không tự chọn bản ghi tùy ý. |
| Quan hệ | Join không khớp hoặc một khóa tham chiếu có nhiều dòng. | Kiểm tra cardinality và chính sách unmatched. |
| Thời gian | Event quá trễ, timestamp không rõ múi giờ. | Định tuyến theo hợp đồng cửa sổ và lateness. |
| Vận hành | Timeout khi tra bảng tham chiếu. | Phân biệt retry lỗi tạm thời với lỗi dữ liệu cố định. |

Kiểm thử phải xác minh không chỉ *có lỗi* mà còn **lỗi được nhận diện đúng**, ví dụ `INVALID_AMOUNT_FORMAT` khác `AMOUNT_OUT_OF_RANGE`. Trong hệ thống lớn, nên có `sourceId`, `sourceOffset` hoặc số dòng và `contractVersion` để tái hiện dữ liệu lỗi.

### Bản ghi bị lọc khác bản ghi không hợp lệ

Nếu pipeline giữ đơn hàng `status = PAID`, thì đơn `status = CANCELLED` với schema đúng là bản ghi **bị lọc theo nghiệp vụ**, không phải bản ghi lỗi. Ngược lại, `status = "???"` là trạng thái không hợp lệ nếu hợp đồng chỉ cho `PAID` hoặc `CANCELLED`.

Một phân loại hữu ích:

```text
input
  +-- invalid contract --------> rejected / quarantine
  |
  +-- valid but excluded ------> filtered
  |
  +-- valid and included ------> accepted / downstream
```

Khi mỗi bản ghi đi đúng một nhánh, bất biến là:

\[
N_{input} = N_{rejected} + N_{filtered} + N_{accepted}
\]

Nếu pipeline chưa có nhánh `filtered`, phương trình có thể rút thành `input = rejected + accepted`. Khi có fan-out hoặc join 1–n, không được áp dụng phương trình trực tiếp cho số dòng đầu ra của công đoạn đó.

## 8. Ví dụ Java 17: kiểm thử bốn nhóm lỗi trong cùng pipeline

Ví dụ này áp dụng hợp đồng:

- Danh sách `null` là lỗi gọi API và bị từ chối trước khi xử lý.
- Danh sách rỗng trả về báo cáo rỗng hợp lệ.
- Phần tử `null` và trường bắt buộc thiếu bị đưa vào `rejected`.
- `amountText` sau `trim()` phải theo grammar `-?(0|[1-9][0-9]*)(\.[0-9]{1,2})?` và nằm trong `(0, 1000000.00]`.
- `occurredAtText` phải phân tích được bằng `Instant.parse`, nghĩa là có đủ thông tin offset để quy về một `Instant`.
- Mỗi đầu vào sinh **đúng một** kết quả được nhận hoặc bị từ chối. Dữ liệu được nhận được gom tổng theo khách hàng bằng Java Stream API.

Lưu đoạn sau thành `BoundaryTestingDemo.java`. Đoạn minh họa chỉ dùng Java 17 chuẩn, không yêu cầu JUnit hay thư viện ngoài.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

public class BoundaryTestingDemo {
    private static final BigDecimal MAX = new BigDecimal("1000000.00");
    private static final Pattern AMOUNT_PATTERN = Pattern.compile(
            "-?(?:0|[1-9][0-9]*)(?:\\.[0-9]{1,2})?"
    );

    record RawOrder(
            String id,
            String customerId,
            String amountText,
            String occurredAtText
    ) {}

    record Order(
            String id,
            String customerId,
            BigDecimal amount,
            Instant occurredAt
    ) {}

    enum IssueCode {
        NULL_RECORD,
        MISSING_ID,
        MISSING_CUSTOMER,
        INVALID_AMOUNT_FORMAT,
        AMOUNT_OUT_OF_RANGE,
        INVALID_TIMESTAMP
    }

    record Rejected(int inputIndex, String rawId, List<IssueCode> reasons) {
        Rejected {
            reasons = List.copyOf(reasons);
            if (reasons.isEmpty()) {
                throw new IllegalArgumentException("rejection needs a reason");
            }
        }
    }

    record Report(
            List<Order> accepted,
            List<Rejected> rejected,
            Map<String, BigDecimal> totals
    ) {
        Report {
            accepted = List.copyOf(accepted);
            rejected = List.copyOf(rejected);
            totals = Collections.unmodifiableMap(new TreeMap<>(totals));
        }
    }

    private static String clean(String text) {
        return text == null ? "" : text.trim();
    }

    static Report process(List<RawOrder> source) {
        if (source == null) {
            throw new IllegalArgumentException("source list must not be null");
        }

        List<Order> accepted = new ArrayList<>();
        List<Rejected> rejected = new ArrayList<>();

        for (int index = 0; index < source.size(); index++) {
            RawOrder raw = source.get(index);
            if (raw == null) {
                rejected.add(new Rejected(
                        index, null, List.of(IssueCode.NULL_RECORD)
                ));
                continue;
            }

            List<IssueCode> reasons = new ArrayList<>();
            String id = clean(raw.id());
            String customer = clean(raw.customerId());

            if (id.isEmpty()) {
                reasons.add(IssueCode.MISSING_ID);
            }
            if (customer.isEmpty()) {
                reasons.add(IssueCode.MISSING_CUSTOMER);
            }

            String amountText = clean(raw.amountText());
            BigDecimal amount = null;

            if (!AMOUNT_PATTERN.matcher(amountText).matches()) {
                reasons.add(IssueCode.INVALID_AMOUNT_FORMAT);
            } else {
                amount = new BigDecimal(amountText);
                if (amount.signum() <= 0 || amount.compareTo(MAX) > 0) {
                    reasons.add(IssueCode.AMOUNT_OUT_OF_RANGE);
                }
            }

            Instant occurredAt = null;
            try {
                occurredAt = Instant.parse(clean(raw.occurredAtText()));
            } catch (DateTimeParseException exception) {
                reasons.add(IssueCode.INVALID_TIMESTAMP);
            }

            if (reasons.isEmpty()) {
                accepted.add(new Order(id, customer, amount, occurredAt));
            } else {
                rejected.add(new Rejected(index, raw.id(), reasons));
            }
        }

        Map<String, BigDecimal> totals = accepted.stream()
                .collect(Collectors.groupingBy(
                        Order::customerId,
                        TreeMap::new,
                        Collectors.mapping(
                                Order::amount,
                                Collectors.reducing(
                                        BigDecimal.ZERO, BigDecimal::add
                                )
                        )
                ));

        return new Report(accepted, rejected, totals);
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static boolean hasReason(
            Report report, int inputIndex, IssueCode code
    ) {
        return report.rejected().stream().anyMatch(r ->
                r.inputIndex() == inputIndex && r.reasons().contains(code)
        );
    }

    public static void main(String[] args) {
        // 1. Tập rỗng phải hợp lệ.
        Report empty = process(List.of());
        check(empty.accepted().isEmpty(), "empty accepted");
        check(empty.rejected().isEmpty(), "empty rejected");
        check(empty.totals().isEmpty(), "empty totals");

        // 2. Danh sách null phải bị từ chối ngay.
        boolean nullInputRejected = false;
        try {
            process(null);
        } catch (IllegalArgumentException expected) {
            nullInputRejected = true;
        }
        check(nullInputRejected, "null source must fail fast");

        // 3. Bộ dữ liệu biên: 2 hợp lệ và 6 bị từ chối.
        List<RawOrder> rows = new ArrayList<>();
        rows.add(new RawOrder("o-1", " C-01 ", "0.01",
                "2026-01-01T00:00:00Z"));
        rows.add(new RawOrder("o-2", "C-01", "1000000.00",
                "2026-01-01T00:01:00Z"));
        rows.add(new RawOrder("o-3", "C-02", "0.00",
                "2026-01-01T00:02:00Z"));
        rows.add(new RawOrder("o-4", "C-02", "abc",
                "2026-01-01T00:03:00Z"));
        rows.add(null); // Không dùng List.of(null): factory sẽ ném lỗi.
        rows.add(new RawOrder("o-6", null, "12.00",
                "2026-01-01T00:05:00Z"));
        rows.add(new RawOrder("o-7", "C-03", "1.234",
                "2026-01-01T00:06:00Z"));
        rows.add(new RawOrder("o-8", "C-03", "1.00",
                "bad-timestamp"));

        Report report = process(rows);

        check(report.accepted().size() == 2, "accepted count");
        check(report.rejected().size() == 6, "rejected count");
        check(report.accepted().size() + report.rejected().size()
                == rows.size(), "conservation count");

        check(hasReason(report, 2, IssueCode.AMOUNT_OUT_OF_RANGE),
                "zero amount rejected");
        check(hasReason(report, 3, IssueCode.INVALID_AMOUNT_FORMAT),
                "malformed amount rejected");
        check(hasReason(report, 4, IssueCode.NULL_RECORD),
                "null row rejected");
        check(hasReason(report, 5, IssueCode.MISSING_CUSTOMER),
                "missing customer rejected");
        check(hasReason(report, 6, IssueCode.INVALID_AMOUNT_FORMAT),
                "scale violation rejected");
        check(hasReason(report, 7, IssueCode.INVALID_TIMESTAMP),
                "bad timestamp rejected");

        check(report.totals().size() == 1, "single group");
        check(report.totals().get("C-01")
                .compareTo(new BigDecimal("1000000.01")) == 0,
                "exact decimal sum");

        System.out.printf(
                "empty -> accepted=%d, rejected=%d, totals=%s%n",
                empty.accepted().size(),
                empty.rejected().size(),
                empty.totals()
        );
        System.out.printf(
                "mixed -> accepted=%d, rejected=%d, totals=%s%n",
                report.accepted().size(),
                report.rejected().size(),
                report.totals()
        );
        System.out.println("checks -> PASS");
    }
}
```

Kết quả dự kiến:

```text
empty -> accepted=0, rejected=0, totals={}
mixed -> accepted=2, rejected=6, totals={C-01=1000000.01}
checks -> PASS
```

**Điều ví dụ chứng minh:** `null` được xử lý theo từng tầng; hai mốc tiền đúng biên được nhận; sáu dữ liệu sai được giữ dưới dạng kết quả từ chối có vị trí và mã lỗi; phép cộng `BigDecimal` giữ đúng `1000000.01`; kết quả tập rỗng không sinh nhóm giả.

**Giới hạn cố ý của ví dụ:** `process` chưa khử trùng `id`, chưa join với danh mục khách hàng, chưa thực hiện watermark hay xuất bản tới sink. Từng tính chất đó cần hợp đồng và ca kiểm thử bổ sung. Cận `1000000.00` áp dụng **cho từng đơn hàng**, nên tổng của nhiều đơn hàng được phép lớn hơn cận này.

## 9. Chuyển bộ ví dụ thành kiểm thử tự động

Một bộ test hiệu quả nên kết hợp:

- **Unit test theo bảng dữ liệu**: mỗi dòng đầu vào kiểm tra một quy tắc, trả mã lỗi chính xác.
- **Integration test**: thử qua parser, validator, phép join, lưu trữ và lối ra lỗi; xác minh metadata không mất.
- **Property-based test**: sinh nhiều đầu vào có kiểm soát để kiểm chứng bất biến, tránh chỉ bao phủ vài ví dụ quen thuộc.
- **Metamorphic test**: biến đổi đầu vào theo cách dự đoán được kết quả, chẳng hạn hoán vị thứ tự trong phép tổng giao hoán.
- **Fault/replay test**: mô phỏng timeout, phát lại, bản ghi đến muộn và việc ghi lại sau commit.

### 9.1. Ma trận ca kiểm thử mẫu

| ID | Loại | Đầu vào / thay đổi | Khẳng định quan trọng |
| --- | --- | --- | --- |
| T01 | Tập rỗng | `[]` | Kết quả rỗng, cả hai số đếm bằng 0. |
| T02 | Null nguồn | `process(null)` | Ném đúng `IllegalArgumentException`. |
| T03 | Null phần tử | `[null]` trong `ArrayList` | 1 rejected, `NULL_RECORD`, index 0. |
| T04 | Null trường | `id = null` | `MISSING_ID`. |
| T05 | Rỗng trường | `id = ""` | `MISSING_ID`. |
| T06 | Chỉ khoảng trắng | `id = "   "` | `MISSING_ID` sau `trim()`. |
| T07 | Trường quan hệ thiếu | `customerId = null` | `MISSING_CUSTOMER`. |
| T08 | Giá trị nhỏ nhất hợp lệ | `amount = "0.01"` | Accepted. |
| T09 | Đúng ngưỡng dưới bị loại | `amount = "0.00"` | `AMOUNT_OUT_OF_RANGE`. |
| T10 | Âm sát ngưỡng | `amount = "-0.01"` | `AMOUNT_OUT_OF_RANGE`. |
| T11 | Ngay dưới ngưỡng trên | `amount = "999999.99"` | Accepted. |
| T12 | Đúng ngưỡng trên | `amount = "1000000.00"` | Accepted. |
| T13 | Vượt ngưỡng trên | `amount = "1000000.01"` | `AMOUNT_OUT_OF_RANGE`. |
| T14 | Sai số chữ số thập phân | `amount = "1.234"` | `INVALID_AMOUNT_FORMAT`. |
| T15 | Chuỗi không phải số | `amount = "abc"` | `INVALID_AMOUNT_FORMAT`. |
| T16 | Số định dạng khác | `amount = "1e3"` hoặc `"1,23"` | Từ chối theo grammar đã công bố. |
| T17 | Null số tiền | `amountText = null` | `INVALID_AMOUNT_FORMAT`. |
| T18 | Timestamp sai | `"bad-timestamp"` | `INVALID_TIMESTAMP`. |
| T19 | Timestamp thiếu offset | `"2026-01-01T10:00:00"` | `INVALID_TIMESTAMP`. |
| T20 | Timestamp tương đương | `10:00Z` và `17:00+07:00` cùng ngày | Hai giá trị `Instant` bằng nhau. |
| T21 | Biên cửa sổ bắt đầu | `eventTime == start` | Thuộc cửa sổ `[start,end)`. |
| T22 | Biên cửa sổ kết thúc | `eventTime == end` | Không thuộc cửa sổ `[start,end)`. |
| T23 | Tất cả bản ghi sai | Toàn bộ rơi vào rejected | `accepted=0`, rejected bằng kích thước nguồn. |
| T24 | Bị lọc hết | Toàn bộ hợp lệ nhưng predicate loại | `filtered=input`, không có nhóm kết quả. |
| T25 | Trùng khóa | Hai bản ghi cùng event ID | Chính sách dedup được thực thi tại bước sở hữu trạng thái. |
| T26 | Join sai lực lượng | Một mã tham chiếu có hai dòng | Không âm thầm nhân đôi số tiền. |
| T27 | Retry | Gửi lại bản ghi đã commit | Không ghi lặp nếu sink cam kết idempotent. |
| T28 | Tập dữ liệu đủ lớn | Đầu vào vượt kích thước chunk hoặc giới hạn bộ nhớ | Không mất dữ liệu ở ranh giới chunk và không tràn tài nguyên. |

Các test T25–T28 thuộc công đoạn mở rộng, **không có trong phương thức `process` minh họa**. Chúng cần được triển khai khi pipeline bổ sung khử trùng, join, sink và điều tiết tải.

### 9.2. Không nhầm “bắt được exception” với “test thành công”

Một ca kiểm thử cần xác minh ngoại lệ **đúng loại, đúng nguồn và đúng thời điểm**. Chẳng hạn:

```java
// Không phải test tốt: có thể lỗi xảy ra trong khâu tạo fixture.
List<String> invalid = List.of((String) null);

// Fixture đúng để kiểm thử hàm xử lý phần tử null.
List<String> withNullRow = new java.util.ArrayList<>();
withNullRow.add(null);
```

Với JUnit 5, `assertThrows(IllegalArgumentException.class, () -> process(null))` phù hợp để kiểm tra API contract. Với bản ghi sai dự kiến được cách ly, test nên đọc `rejected` và mã lỗi, **không** dùng `assertThrows` nếu chức năng được thiết kế để xử lý lỗi ở cấp bản ghi.

Đối với test chạy độc lập, ví dụ `main` với `check(...)` phía trên cho phép phát hiện sai lệch bằng `AssertionError` ngay khi một bất biến bị phá vỡ. Kỹ thuật này không thay thế bộ JUnit khi dự án cần quản lý nhiều suite, báo cáo và tích hợp CI.

## 10. Bất biến: kiểm thử tính đúng đắn của cả tập dữ liệu

Một số lỗi không lộ ra khi chỉ quan sát từng bản ghi. Hãy viết kiểm thử về quan hệ giữa các con số.

### 10.1. Đối soát số lượng

Nếu mỗi bản ghi đi đúng một nhánh `accepted` hoặc `rejected`, ta có:

\[
|input| = |accepted| + |rejected|
\]

Nếu pipeline còn nhánh `filtered`, công thức thành:

\[
|input| = |accepted| + |filtered| + |rejected|
\]

Cả hai đều giả định mỗi bản ghi nguồn được phân loại đúng **một lần** và các tập số liệu dùng cùng phạm vi/chạy cùng một lô. Đừng so sánh đếm số **lượt xử lý** sau retry với đếm số **bản ghi logic** rồi kết luận dữ liệu bị nhân đôi.

### 10.2. Đối soát tổng

Khi tất cả bản ghi có cùng đơn vị tiền tệ, mỗi bản ghi đóng góp đúng một lần, và nhóm là phân hoạch của tập accepted:

\[
\sum_{o \in accepted} o.amount
=
\sum_{g \in groups} total(g)
\]

Nên dùng `BigDecimal.compareTo` thay cho so sánh chuỗi để kiểm tra số tiền. Với dữ liệu khác đơn vị, phải phân nhóm theo tiền tệ hoặc chuyển đổi có quy tắc và tỷ giá được kiểm soát; không cộng trực tiếp USD với VND.

### 10.3. Kiểm thử biến hình (*metamorphic*)

Không phải lúc nào cũng biết trước toàn bộ đáp án cho dataset lớn. Có thể kiểm tra những phép biến đổi không làm thay đổi bản chất kết quả:

- **Hoán vị:** nếu gom nhóm và cộng chính xác theo khóa, hoán vị thứ tự input không thay tổng mỗi nhóm.
- **Chia lô:** nếu phép tổng hợp có phần tử trung tính và kết hợp đúng, tổng trên toàn tập bằng phép gộp các tổng theo partition.
- **Thêm bản ghi hợp lệ:** tăng `accepted` thêm một; tổng nhóm tăng đúng bằng `amount` của bản ghi mới, với giả định không có khử trùng hoặc quy tắc loại khác.
- **Thêm bản ghi sai:** tăng `rejected` thêm một; tổng từ các bản ghi hợp lệ giữ nguyên.
- **Lọc theo predicate bất biến:** thêm bản ghi không thỏa điều kiện lọc không làm thay tập accepted.

Lưu ý: việc đảo thứ tự **không** bảo toàn kết quả với thuật toán cố ý chọn “bản ghi đầu tiên”, hoặc với `findFirst`, các phép xử lý window phụ thuộc thứ tự, merge không giao hoán, hay quy tắc giữ sự kiện mới nhất dựa trên thứ tự nhận. Test phải dựa trên cam kết của phép toán cụ thể.

### 10.4. Kiểm tra giữ được thông tin lỗi

Ngoài số đếm, cần khẳng định mỗi rejected record có:

- Mã lỗi ổn định, đủ phân biệt sai cú pháp và sai nghiệp vụ.
- ID nguồn, số dòng hoặc partition/offset để tìm lại dữ liệu nếu sẵn có.
- Phiên bản hợp đồng và phiên bản bước xử lý trong hệ thống có thay đổi schema.
- Payload lỗi được xử lý theo chính sách bảo mật, không tự ghi dữ liệu nhạy cảm ra log.
- Cơ chế tái xử lý để dữ liệu đã sửa không bị mất hay vô tình xuất bản nhiều lần.

Kiểm tra nguồn gốc dữ liệu (*lineage*) giúp hiểu tại sao một chỉ số thay đổi sau khi sửa dữ liệu hoặc nâng cấp hợp đồng.

## 11. Các ca biên đặc thù của lọc, khử trùng, join và nhóm

### 11.1. Lọc và phân tuyến

Với `filter`, cần kiểm tra ba tình huống: mọi bản ghi được giữ, mọi bản ghi bị loại, một phần được giữ. Nếu điều kiện phụ thuộc các trường có thể `null`, hãy kiểm tra tại ranh giới trước `filter`, hoặc định nghĩa rõ predicate xử lý `null` thế nào. Tránh bỏ bản ghi lỗi trong `.filter(x -> x != null)` rồi không có thống kê/lineage.

### 11.2. Khử trùng và cập nhật theo khóa

Định nghĩa “trùng” phải chỉ ra khóa so sánh và phạm vi:

- Cùng `eventId` và payload như nhau: có thể là replay hoàn toàn.
- Cùng `eventId` nhưng phiên bản mới hơn: có thể là cập nhật hợp lệ.
- Cùng khóa và cùng phiên bản nhưng nội dung khác nhau: có thể là xung đột, không thể tự “last wins” nếu không có quy tắc.
- Cùng khóa nhưng ngoài phạm vi thời gian giữ trạng thái: có thể không còn thông tin để xác định trùng.

Ca biên cần có nhiều bản ghi cùng khóa, khóa trống, khóa khác hoa/thường, khóa sau chuẩn hóa, cùng timestamp, cùng version và dữ liệu đến đảo thứ tự. Test riêng tác động của retry, TTL state và checkpoint.

### 11.3. Join

Kiểm thử cả bảng trái/phải rỗng, khóa không khớp, khóa `null`, khóa tham chiếu trùng và quan hệ 1–1/1–n/n–n. Một **inner join** giữa tập trái có một bản ghi và bảng phải có hai dòng trùng khóa sẽ tạo hai dòng; nếu nghiệp vụ kỳ vọng 1–1, đó là lỗi cần bị phát hiện.

Phải kiểm tra không chỉ số dòng trước/sau join mà cả **tổng sau join**, vì số lượng có thể tăng mà bản ghi trông vẫn hợp lệ khi nhìn riêng lẻ. `left join` cần có quy tắc rõ cho trường tham chiếu thiếu; null có thể được dùng làm dấu hiệu “không tìm thấy”, nhưng downstream phải phân biệt với dữ liệu tham chiếu sai.

### 11.4. Gom nhóm và tổng hợp

Các ca cần thiết: nhóm rỗng, một phần tử, nhiều phần tử cùng khóa, nhiều khóa, tất cả bản ghi bị từ chối, khóa nhóm `null`, tổng bằng 0, tổng vượt giới hạn kiểu số, đồng đơn vị và khác đơn vị. 

Nếu dùng `Collectors.toMap`, kiểm tra merge khi khóa trùng. Nếu dùng `groupingBy`, xử lý khóa `null` trước. Nếu chạy `parallelStream()`, kiểm tra toán tử cộng/merge có tính kết hợp đúng và accumulator không chia sẻ mutable state trái quy tắc; với số tiền `BigDecimal` và cộng chính xác, phép chia partition có thể kiểm chứng bằng đối soát.

## 12. Mở rộng kiểm thử cho batch, streaming và xử lý phân tán

| Mô hình | Ca đặc biệt cần có | Bằng chứng kỳ vọng |
| --- | --- | --- |
| Batch | File rỗng; file chỉ có header; dòng thiếu cột; batch bị cắt ngang; lô có 100% bản ghi sai; chia chunk tại điểm biên. | Đúng số dòng đọc/loại/cách ly; checkpoint và đầu ra nhất quán. |
| Streaming | Sự kiện đến muộn; sự kiện đúng `windowEnd`; không có sự kiện trong một cửa sổ; duplicate delivery; watermark tiến; nguồn tạm ngưng. | Chính sách late-event rõ; trạng thái cửa sổ đúng; không phát sinh/thiếu kết quả ngoài hợp đồng. |
| Phân tán | Partition rỗng; rebalance; retry và phát lại; trùng khóa qua nhiều partition; hợp nhất partial aggregate; lỗi sau khi ghi một phần. | Tổng sau gộp bằng tổng tham chiếu; idempotency và checkpoint/commit đúng. |
| Xử lý song song | Dữ liệu rỗng; lỗi trong một task; hủy; timeout; race condition; vượt giới hạn hàng đợi. | Không treo vô hạn; lỗi không mất; không dùng sai mutable state; số bản ghi được ghi phù hợp. |

### 12.1. Không trộn các loại thời gian

Test streaming nên tách:

- **Event time**: thời gian nằm trong payload, quyết định cửa sổ sự kiện.
- **Processing time**: thời điểm worker nhận và xử lý.
- **Ingestion time**: thời điểm nguồn được hệ thống ghi nhận, nếu có.
- **Watermark**: mốc ước lượng tiến độ sự kiện theo framework/chính sách.
- **Lateness allowance**: khoảng trễ được chấp nhận sau mốc đóng cửa sổ nếu framework hỗ trợ.

Với các framework khác nhau, watermark và việc phát lại kết quả có thể khác nhau. Test phải ghi rõ engine, chính sách cửa sổ, cách kích hoạt timer và kỳ vọng phát emission/update; không suy ra một chính sách chung cho mọi hệ thống.

### 12.2. Một bản ghi xử lý nhiều lần nhưng chỉ được công bố một lần

Retry có thể làm tăng `attempts` mà không làm tăng `committed`. Nên kiểm tra riêng:

\[
attempts \ge unique\_processed \ge committed
\]

Quan hệ thứ hai chỉ đúng nếu `unique_processed` định nghĩa bao gồm mọi bản ghi logic được đưa ra quyết định xử lý, còn `committed` đếm các bản ghi logic đã ghi thành công và không có cơ chế tạo thêm bản ghi đầu ra; với fan-out hoặc aggregate, không dùng bất đẳng thức này trực tiếp. Test phải công bố **đơn vị đếm** và **phạm vi commit**.

Một kịch bản lỗi có ích: một lô được xử lý, sink ghi thành công nhưng worker mất phản hồi rồi retry. Kết quả mong đợi phụ thuộc vào thiết kế idempotency key, giao dịch và checkpoint; đừng chỉ kiểm tra hàm xử lý chạy lại “không ném lỗi”.

## 13. Thiết kế fixture và oracle đáng tin cậy

Một **fixture** tốt có kích thước nhỏ nhưng tách được nguyên nhân sai. Ví dụ muốn kiểm tra `amount = "1.234"`, mọi trường khác nên hợp lệ; nếu cùng lúc timestamp sai, test phải chủ động khẳng định **cả hai** lỗi nếu validator thu thập tất cả vi phạm.

**Test oracle** là cơ sở xác định kết quả đúng. Đối với pipeline dữ liệu, oracle có thể là:

1. Bảng đầu vào/đầu ra được tính thủ công cho dataset nhỏ.
2. Cài đặt tham chiếu đơn giản bằng vòng lặp tuần tự để so sánh với phiên bản Stream/parallel.
3. Các bất biến về số đếm, phép cộng, nguồn gốc, khóa duy nhất.
4. Một phiên bản hợp đồng cố định được cả producer và consumer xác nhận.

Không nên tạo “kết quả mong đợi” bằng cùng thuật toán và cùng code path với hàm đang test; khi đó lỗi có thể xuất hiện ở cả hai phía và kiểm thử vẫn báo PASS.

### 13.1. Kiểm thử ở đầu vào và đầu ra

Tại mỗi stage, lưu bảng:

| Thành phần | Cần biết |
| --- | --- |
| Input precondition | Kiểu dữ liệu, nullability, schema/version, nguồn và thứ tự. |
| Expected behavior | Accepted, filtered, rejected, retry hay fail-fast. |
| Output postcondition | Kiểu chuẩn hóa, khóa, giá trị, thời gian, số lượng. |
| Error evidence | Mã lỗi, lý do, offset, contract version. |
| Reconciliation | Đếm và tổng trước/sau, scope của phép so sánh. |
| State/replay | Khóa chống trùng, checkpoint, ngưỡng giữ trạng thái. |

Thiết kế này giúp phát hiện lỗi ngay tại ranh giới phát sinh, thay vì chỉ nhận ra khi tổng hợp cuối cùng sai.

### 13.2. Test cần tính xác định

- Dùng timestamp cố định, timezone rõ ràng và seed cố định cho dữ liệu sinh ngẫu nhiên.
- Sắp xếp theo comparator có tie-breaker khi kết quả yêu cầu thứ tự cố định.
- Không phụ thuộc thứ tự duyệt của `HashMap` khi so sánh chuỗi output.
- Dùng `BigDecimal.compareTo` nếu chỉ quan tâm giá trị; xác minh scale riêng khi hợp đồng yêu cầu.
- Kiểm tra cả trường hợp lỗi/nhánh cách ly, thay vì chỉ assert các dòng thành công.
- Với parallel/distributed, kiểm tra nội dung theo khóa và bất biến; chỉ kiểm tra thứ tự khi API có cam kết thứ tự.

## 14. Quan sát và cảnh báo chất lượng trong khi chạy

Các test trước khi triển khai cần đi cùng chỉ số vận hành để tìm những loại dữ liệu bất thường chưa xuất hiện trong fixture.

| Metric / thông tin | Dùng để phát hiện | Cần tránh |
| --- | --- | --- |
| `input_records_total` | Lô trống bất thường hoặc lưu lượng giảm. | Coi mọi lô rỗng là lỗi. |
| `accepted_records_total` | Thiếu đầu ra hợp lệ. | Không trừ bản ghi filtered/rejected. |
| `filtered_records_total` | Predicate lọc thay đổi hành vi. | Gộp filtered với invalid. |
| `rejected_records_total` | Tăng số bản ghi sai. | Bỏ qua nguyên nhân từ chối. |
| `contract_violation_total{code,stage,version}` | Một loại vi phạm tăng đột biến. | Gắn `eventId` làm nhãn metric gây cardinality cao. |
| `duplicate_records_total` | Replay hoặc thiếu dedup. | Coi mọi update là trùng vô nghĩa. |
| `late_events_total` | Sự kiện đến trễ hoặc watermark lệch. | Không định nghĩa độ trễ theo event time. |
| `publish_retries_total` / `committed_outputs_total` | Retry và rủi ro ghi lặp. | Dùng attempts thay cho số kết quả đã commit. |

Một cảnh báo tỷ lệ sai cần mẫu số rõ ràng. Ví dụ:

\[
rejectionRate = \frac{rejected}{accepted + filtered + rejected}
\]

Công thức này chỉ dùng khi mỗi bản ghi được phân loại đúng một nhánh và mẫu số khác 0. **Với batch rỗng, tỷ lệ lỗi là không xác định**, không nên tự gán 0% rồi kết luận chất lượng tốt.

Đối với dữ liệu sai, log nên đủ truy vết nhưng cần tránh lộ thông tin nhạy cảm; dùng định danh nguồn và mã lỗi thay vì mặc định ghi toàn bộ payload.

## 15. Những lỗi thiết kế kiểm thử thường gặp

1. **Kiểm thử đường thành công với 10 bản ghi, bỏ qua đầu vào rỗng.** Hệ quả: `findFirst().get()` hoặc `average().getAsDouble()` có thể ném lỗi khi không có dữ liệu.
2. **Dùng `List.of(null)` để thử bản ghi null.** Hệ quả: fixture bị lỗi trước khi code cần test chạy.
3. **Thay `null` bằng `0` hoặc `""` không có hợp đồng.** Hệ quả: số tổng có vẻ hợp lệ nhưng dữ liệu lỗi bị che khuất.
4. **Chỉ assert có exception.** Hệ quả: một lỗi hoàn toàn khác vẫn làm test PASS.
5. **Chỉ test điểm giữa khoảng hợp lệ.** Hệ quả: không phân biệt `<` với `<=`, hoặc sai một đơn vị nhỏ nhất ở ranh giới.
6. **So sánh `BigDecimal` bằng `equals` khi chỉ cần so sánh giá trị.** Hệ quả: `1.0` bị coi khác `1.00` dù nghiệp vụ có thể xem là cùng số tiền.
7. **Đếm bản ghi đầu ra sau join như thể join luôn 1–1.** Hệ quả: bỏ qua lỗi nhân đôi tổng.
8. **Cho dữ liệu malformed đi vào `filter` và biến mất.** Hệ quả: không có dấu vết lỗi hoặc tỷ lệ chất lượng.
9. **Dùng `Instant.now()` trong expected results.** Hệ quả: test phụ thuộc thời điểm thực thi và khó tái hiện.
10. **Chỉ test một partition hoặc một thứ tự bản ghi.** Hệ quả: bỏ qua lỗi merge, dedup và race condition.
11. **Coi số lượt retry là số bản ghi duy nhất.** Hệ quả: số đếm và dashboard sai trong lúc có sự cố.
12. **Test kết quả bằng chính thuật toán được triển khai.** Hệ quả: lỗi tính toán có thể bị sao chép sang oracle.

## 16. Bài tập thực hành

### Bài tập 1: Ma trận `null` và rỗng

Từ ví dụ `BoundaryTestingDemo`, thêm test riêng cho: danh sách rỗng, danh sách một phần tử null, `id=null`, `id=""`, `id="   "`, `amountText=null` và `occurredAtText=null`. Với mỗi ca, ghi rõ kết quả accepted/rejected và mã lỗi. Giải thích vì sao danh sách rỗng hợp lệ nhưng danh sách `null` bị từ chối trong hợp đồng đã chọn.

### Bài tập 2: Chính xác tại ngưỡng

Thêm test cho `0.00`, `0.01`, `999999.99`, `1000000.00`, `1000000.01`, `1.234`, `1e3`, `1,23`. Xác minh kết quả theo bảng ở mục 5. Sau đó đổi hợp đồng thành `amount >= 0` và liệt kê chính xác những test phải cập nhật cùng ý nghĩa nghiệp vụ mới.

### Bài tập 3: Rỗng sau lọc

Thêm trường `status` với giá trị hợp lệ `PAID` hoặc `CANCELLED`. Chỉ tổng hợp `PAID`. Viết test trong đó tất cả bản ghi đều là `CANCELLED`, nhưng không có bản ghi invalid. Kết quả phải chứng minh `filtered == input`, `rejected == 0`, `accepted == 0`; không tự nhận `CANCELLED` là lỗi dữ liệu.

### Bài tập 4: Join sai cardinality

Tạo danh sách đơn hàng đã chuẩn hóa và danh mục khách hàng theo ID. Thiết kế ca dữ liệu tham chiếu có hai dòng cùng `customerId` và chứng minh một phép join ngây thơ làm nhân đôi số tiền. Bổ sung kiểm tra unique key trước join và khẳng định pipeline chặn kết quả sai.

### Bài tập 5: Biên cửa sổ và replay

Dùng cửa sổ `[10:00Z,11:00Z)` và các sự kiện tại `09:59:59.999Z`, `10:00:00Z`, `10:59:59.999Z`, `11:00:00Z`. Xác minh quy tắc thuộc cửa sổ. Sau đó phát lại sự kiện hợp lệ và kiểm tra chính sách khử trùng/idempotency của một sink giả lập.

### Bài tập 6: Property-based testing

Sinh ngẫu nhiên nhiều danh sách gồm bản ghi hợp lệ, bản ghi null, trường null và số tiền không hợp lệ (đặt seed cố định). Kiểm chứng `input.size() == accepted.size() + rejected.size()` và không có bản ghi rejected bị đưa vào tổng. Bổ sung phép hoán vị danh sách và kiểm tra bản đồ doanh thu không đổi nếu không có quy tắc phụ thuộc thứ tự.

## 17. Checklist trước khi hoàn thành kiểm thử một pipeline

- [ ] Ghi rõ hợp đồng cho `null` ở mức collection, phần tử và trường.
- [ ] Có test cho input rỗng, output rỗng sau lọc, all-invalid và join không khớp.
- [ ] Có test ngay dưới, đúng và ngay trên từng ngưỡng số, thời gian và giới hạn kích thước.
- [ ] Phân biệt lỗi cú pháp, lỗi schema, lỗi nghiệp vụ, thiếu tham chiếu và lỗi vận hành.
- [ ] Mỗi bản ghi sai có quyết định từ chối/cách ly rõ, không bị lọc mất âm thầm.
- [ ] Kết quả tổng hợp và đếm được đối soát theo cùng phạm vi và cùng đơn vị.
- [ ] Có test trùng, xung đột, retry, phát lại và cách phục hồi sau checkpoint khi công đoạn liên quan tồn tại.
- [ ] Có test dữ liệu trễ, điểm bắt đầu/kết thúc cửa sổ và múi giờ nếu có logic thời gian.
- [ ] Test không phụ thuộc thứ tự `HashMap`, đồng hồ thực, múi giờ máy hay seed ngẫu nhiên.
- [ ] Fixture và oracle độc lập, dễ giải thích; mã lỗi và lineage có thể kiểm tra được.
- [ ] Khi thêm parallel/distributed, có test nhiều partition, merge và giới hạn tài nguyên.
- [ ] Chỉ số chất lượng phân biệt accepted, filtered, rejected, attempts và committed.

## Kết luận

Kiểm thử **tập rỗng, `null`, giá trị biên và bản ghi sai** là một phần của hợp đồng dữ liệu ở mỗi ranh giới công đoạn. Với Java Collections và Stream API, cần hiểu đúng kết quả trên tập rỗng và cách các API xử lý `null`; với số, thời gian và join, phải kiểm tra chính xác các giới hạn và bất biến. Khi mở rộng sang batch, streaming hay phân tán, còn phải xác minh trạng thái, watermark, retry, checkpoint và công bố kết quả. Một bộ test tốt giữ được cả **kết quả hợp lệ**, **nguyên nhân bị loại** và **khả năng đối soát**, để pipeline xử lý dữ liệu có thể giải thích được hành vi trong các trường hợp khó nhất.
